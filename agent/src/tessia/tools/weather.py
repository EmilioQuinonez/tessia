"""Clima con Open-Meteo (RF-16, ADR-17; diseño en la arquitectura §4.4).

La herramienta no decide qué decir: regresa un texto corto con el clima actual, lo que queda de hoy y el pronóstico
de 7 días, y el LLM elige según la pregunta.

Lo de hoy se calcula con las horas que faltan, no con el dato diario: ese incluye las horas que ya pasaron
(en la noche seguiría diciendo la lluvia de la mañana y la máxima de la tarde).

La ubicación de quien pregunta la da un `LocationProvider`; hoy solo existe la del `.env` (`HomeLocation`).
Los logs no dicen qué lugar se buscó: es parte de lo que dijo el usuario.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Protocol

import httpx

from tessia.stt_filter import normalize
from tessia.tools.clock import WEEKDAYS

logger = logging.getLogger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

REQUEST_TIMEOUT_S = 5.0  # máximo para toda la consulta, incluida la búsqueda de la ciudad
CACHE_TTL_S = 10 * 60
KEEPALIVE_S = 5 * 60  # httpx cierra las conexiones a los 5 s; abiertas, una consulta tarda menos

FORECAST_DAYS = 7
FORECAST_HOURS = 48  # cubre lo que queda de hoy y todo mañana
RAIN_LIKELY_PERCENT = 40

UNKNOWN_CONDITION = "sin dato del cielo"

# Códigos WMO que usa Open-Meteo (https://open-meteo.com/en/docs); un número mayor es un clima más severo
WEATHER_CODES = {
    0: "despejado",
    1: "mayormente despejado",
    2: "parcialmente nublado",
    3: "nublado",
    45: "niebla",
    48: "niebla con escarcha",
    51: "llovizna ligera",
    53: "llovizna",
    55: "llovizna intensa",
    56: "llovizna helada ligera",
    57: "llovizna helada",
    61: "lluvia ligera",
    63: "lluvia",
    65: "lluvia fuerte",
    66: "lluvia helada ligera",
    67: "lluvia helada",
    71: "nevada ligera",
    73: "nevada",
    75: "nevada fuerte",
    77: "granos de nieve",
    80: "chubascos ligeros",
    81: "chubascos",
    82: "chubascos fuertes",
    85: "chubascos de nieve",
    86: "chubascos de nieve fuertes",
    95: "tormenta",
    96: "tormenta con granizo",
    97: "tormenta fuerte",
    99: "tormenta con granizo fuerte",
}


class WeatherError(Exception):
    """No se pudo dar el clima. El mensaje es para que el LLM se lo explique al usuario."""


@dataclass(frozen=True)
class Location:
    name: str
    latitude: float
    longitude: float


class LocationProvider(Protocol):
    async def locate(self) -> Location | None:
        """Dónde está quien pregunta; None si no se sabe."""
        ...


class OpenMeteo:
    """Las dos llamadas a Open-Meteo. Con el mismo cliente HTTP para reutilizar la conexión."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client
        self._places: dict[str, Location] = {}  # las ciudades no se mueven: se guardan mientras Tessia corre

    async def find_place(self, place: str) -> Location:
        """Busca "ciudad, estado o país". Si hay varios resultados, gana el de mayor población."""
        key = normalize(place)
        if key in self._places:
            return self._places[key]
        data = await self._get(GEOCODING_URL, {"name": place, "count": 10, "language": "es"})
        results = data.get("results") or []
        if not results:
            raise WeatherError(
                f"No se encontró «{place}». Dile que no encontraste esa ciudad "
                "y pídele que la repita con su estado o país."
            )
        best = max(results, key=lambda r: r.get("population") or 0)
        # Sin repetir: Ciudad de México es ciudad y estado
        parts = dict.fromkeys(p for p in (best["name"], best.get("admin1"), best.get("country")) if p)
        location = Location(", ".join(parts), best["latitude"], best["longitude"])
        self._places[key] = location
        return location

    async def forecast(self, location: Location) -> dict[str, Any]:
        return await self._get(
            FORECAST_URL,
            {
                "latitude": location.latitude,
                "longitude": location.longitude,
                "timezone": "auto",
                "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m,relative_humidity_2m",
                "hourly": "temperature_2m,precipitation_probability,weather_code",
                "forecast_hours": FORECAST_HOURS,
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
                "forecast_days": FORECAST_DAYS,
            },
        )

    async def _get(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        response = await self._client.get(url, params=params)
        response.raise_for_status()
        return response.json()


class HomeLocation:
    """La casa (`TESSIA_LOCATION`). Se busca una vez; si falla, se reintenta en la siguiente pregunta."""

    def __init__(self, place: str | None, open_meteo: OpenMeteo) -> None:
        self._place = place
        self._open_meteo = open_meteo

    async def locate(self) -> Location | None:
        if self._place is None:
            return None
        try:
            # OpenMeteo guarda los lugares que ya encontró: solo la primera vez hay una llamada
            return await self._open_meteo.find_place(self._place)
        except WeatherError:
            logger.warning('No se encontró la ciudad de TESSIA_LOCATION; revisa el .env ("Ciudad, Estado")')
            return None


class Weather:
    """Lo que usa el agente: texto con el clima de un lugar, o de donde está quien pregunta."""

    def __init__(
        self,
        open_meteo: OpenMeteo,
        location: LocationProvider,
        clock: Callable[[], float] = time.monotonic,
        timeout_s: float = REQUEST_TIMEOUT_S,
    ) -> None:
        self._open_meteo = open_meteo
        self._location = location
        self._clock = clock
        self._timeout_s = timeout_s
        self._cache: dict[Location, tuple[float, str]] = {}

    async def warm_up(self) -> None:
        """Al arrancar: deja lista la ubicación de la casa. Si falla, solo avisa en el log."""
        try:
            async with asyncio.timeout(self._timeout_s):
                if await self._location.locate() is None:
                    logger.info("Sin ubicación de la casa: Tessia preguntará la ciudad cuando le pidan el clima")
        except (httpx.HTTPError, TimeoutError, ValueError, KeyError, TypeError) as e:
            logger.warning(
                "No se pudo buscar la ubicación de la casa (%s); se reintenta al preguntar", type(e).__name__
            )

    async def report(self, place: str | None = None) -> str:
        """Texto para el LLM. Lanza `WeatherError` si no se puede dar el clima."""
        place = (place or "").strip() or None
        try:
            async with asyncio.timeout(self._timeout_s):
                location = await self._open_meteo.find_place(place) if place else await self._location.locate()
                if location is None:
                    raise WeatherError("No se sabe la ubicación de la casa. Pregúntale de qué ciudad quiere el clima.")
                body = await self._forecast_text(location)
        except (httpx.HTTPError, TimeoutError, ValueError, KeyError, TypeError, IndexError) as e:
            # Sin el mensaje del error: trae la URL, con el lugar que se buscó
            logger.warning("No se pudo consultar el clima: %s", type(e).__name__)
            raise WeatherError("El servicio del clima no respondió. Di «No pude consultar el clima ahorita».") from e
        origin = f"la persona pidió «{place}»" if place else "ubicación de la casa"
        return f"Lugar: {location.name} ({origin}).\n{body}"

    async def _forecast_text(self, location: Location) -> str:
        now = self._clock()
        self._cache = {k: v for k, v in self._cache.items() if now - v[0] < CACHE_TTL_S}
        if location not in self._cache:
            self._cache[location] = (now, describe_forecast(await self._open_meteo.forecast(location)))
        return self._cache[location][1]


@dataclass(frozen=True)
class _Hour:
    """Un dato por hora. La lluvia y su código son de la hora anterior: el de las 18:00 cubre de 17 a 18 h."""

    end: datetime
    temperature: float | None
    rain: int | None
    code: int | None

    @property
    def start(self) -> datetime:
        return self.end - timedelta(hours=1)


def describe_forecast(data: dict[str, Any]) -> str:
    """Convierte la respuesta de Open-Meteo en el texto para el LLM (ejemplo en la arquitectura §4.4)."""
    current, daily = data["current"], data["daily"]
    now = datetime.fromisoformat(current["time"])  # hora local del lugar
    hourly = data["hourly"]
    hours = [
        _Hour(datetime.fromisoformat(t), temperature, rain, code)
        for t, temperature, rain, code in zip(
            hourly["time"],
            hourly["temperature_2m"],
            hourly["precipitation_probability"],
            hourly["weather_code"],
            strict=True,
        )
    ]
    upcoming = [h for h in hours if h.end > now]

    lines = [
        f"Ahora ({now.hour}:{now.minute:02d}): {_degrees(current['temperature_2m'])} °C, "
        f"{_condition(current['weather_code'])}; sensación {_degrees(current['apparent_temperature'])} °C; "
        f"viento {round(current['wind_speed_10m'])} km/h; humedad {round(current['relative_humidity_2m'])} %.",
        _describe_rest_of_today(now, current, [h for h in upcoming if h.start.date() == now.date()]),
    ]
    for i, iso_day in enumerate(daily["time"]):
        day = date.fromisoformat(iso_day)
        if day <= now.date():
            continue
        is_tomorrow = day == now.date() + timedelta(days=1)
        label = f"Mañana, {_day_name(day)}" if is_tomorrow else _day_name(day).capitalize()
        rainy = _rainy_ranges([h for h in upcoming if h.start.date() == day]) if is_tomorrow else ""
        low, high = _degrees(daily["temperature_2m_min"][i]), _degrees(daily["temperature_2m_max"][i])
        rain = _percent(daily["precipitation_probability_max"][i])
        lines.append(f"{label}: de {low} a {high} °C, {_condition(daily['weather_code'][i])}; lluvia {rain}{rainy}.")
    return "\n".join(lines)


def _describe_rest_of_today(now: datetime, current: dict[str, Any], hours: list[_Hour]) -> str:
    temperatures = [current["temperature_2m"], *(h.temperature for h in hours if h.temperature is not None)]
    codes = [h.code for h in hours if h.code is not None] or [current["weather_code"]]
    rain = max((h.rain for h in hours if h.rain is not None), default=None)
    return (
        f"Lo que queda de hoy, {_day_name(now.date())}: de {_degrees(min(temperatures))} a "
        f"{_degrees(max(temperatures))} °C, {_condition(max(codes))}; lluvia {_percent(rain)}{_rainy_ranges(hours)}."
    )


def _rainy_ranges(hours: list[_Hour]) -> str:
    """ ", más probable de 17 a 21 h": junta las horas seguidas con lluvia probable. Vacío si no hay."""
    ranges: list[tuple[datetime, datetime]] = []
    for hour in hours:
        if (hour.rain or 0) < RAIN_LIKELY_PERCENT:
            continue
        if ranges and ranges[-1][1] == hour.start:
            ranges[-1] = (ranges[-1][0], hour.end)
        else:
            ranges.append((hour.start, hour.end))
    if not ranges:
        return ""
    # La medianoche del final se dice 24, no 0
    return ", más probable " + " y ".join(f"de {start.hour} a {end.hour or 24} h" for start, end in ranges)


def _day_name(day: date) -> str:
    return f"{WEEKDAYS[day.weekday()]} {day.day}"


def _condition(code: int | None) -> str:
    return WEATHER_CODES.get(code, UNKNOWN_CONDITION) if code is not None else UNKNOWN_CONDITION


def _degrees(value: float | None) -> str:
    return "?" if value is None else str(round(value))


def _percent(value: float | None) -> str:
    """Redondeada a decenas: 65 % y 67 % se dicen igual, y suena más natural."""
    return "sin dato" if value is None else f"{int((value + 5) // 10 * 10)} %"


def build_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=REQUEST_TIMEOUT_S, limits=httpx.Limits(keepalive_expiry=KEEPALIVE_S))
