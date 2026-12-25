"""Clima (RF-16) con respuestas simuladas de Open-Meteo: mismo formato que las reales, datos inventados."""

import asyncio
import logging
from collections.abc import Iterator
from datetime import datetime, timedelta

import httpx
import pytest
import respx

from tessia.tools.weather import (
    CACHE_TTL_S,
    FORECAST_URL,
    GEOCODING_URL,
    HomeLocation,
    OpenMeteo,
    Weather,
    WeatherError,
    build_client,
    describe_forecast,
)

PUEBLA = {
    "name": "Puebla",
    "latitude": 19.0,
    "longitude": -98.2,
    "population": 1_500_000,
    "admin1": "Puebla",
    "country": "México",
}


def forecast(now: str = "2026-12-19T16:25", rain: dict[str, int] | None = None, **changes) -> dict:
    """Pronóstico inventado. `rain` da la probabilidad por hora con la clave de Open-Meteo ("2026-12-19T18:00")."""
    moment = datetime.fromisoformat(now)
    first = moment.replace(minute=0)
    times = [(first + timedelta(hours=i)).isoformat(timespec="minutes") for i in range(48)]
    days = [(moment.date() + timedelta(days=i)).isoformat() for i in range(7)]
    data = {
        "current": {
            "time": now,
            "temperature_2m": 19.4,
            "apparent_temperature": 17.0,
            "weather_code": 3,
            "wind_speed_10m": 8.2,
            "relative_humidity_2m": 60,
        },
        "hourly": {
            "time": times,
            "temperature_2m": [18.0] * 48,
            "precipitation_probability": [(rain or {}).get(t, 0) for t in times],
            "weather_code": [2] * 48,
        },
        "daily": {
            "time": days,
            "temperature_2m_max": [26.0, 24.0, 25.0, 25.0, 25.0, 25.0, 25.0],
            "temperature_2m_min": [11.0, 12.0, 12.0, 12.0, 12.0, 12.0, 12.0],
            "precipitation_probability_max": [90, 10, 0, 0, 0, 0, 0],
            "weather_code": [95, 0, 0, 0, 0, 0, 0],
        },
    }
    for section, values in changes.items():
        data[section].update(values)
    return data


def today(data: dict) -> str:
    return describe_forecast(data).splitlines()[1]


# --- Texto para el LLM ------------------------------------------------------------


def test_text_for_the_llm():
    rain = {"2026-12-19T18:00": 50, "2026-12-19T19:00": 68, "2026-12-19T20:00": 40}

    lines = describe_forecast(forecast(rain=rain)).splitlines()

    assert lines[:4] == [
        "Ahora (16:25): 19 °C, nublado; sensación 17 °C; viento 8 km/h; humedad 60 %.",
        "Lo que queda de hoy, sábado 19: de 18 a 19 °C, parcialmente nublado; lluvia 70 %, más probable de 17 a 20 h.",
        "Mañana, domingo 20: de 12 a 24 °C, despejado; lluvia 10 %.",
        "Lunes 21: de 12 a 25 °C, despejado; lluvia 0 %.",
    ]
    assert len(lines) == 8  # ahora + 7 días


def test_today_ignores_the_hours_that_already_passed():
    """Llovió en la mañana y a mediodía hubo 26 °C: en la noche ya no cuentan."""
    line = today(forecast("2026-12-19T22:30", rain={"2026-12-19T22:00": 90}))

    assert line == "Lo que queda de hoy, sábado 19: de 18 a 19 °C, parcialmente nublado; lluvia 0 %."


def test_rain_belongs_to_the_previous_hour():
    """El dato de las 00:00 es la lluvia de 23 a 24 h de hoy, no de mañana."""
    lines = describe_forecast(forecast(rain={"2026-12-20T00:00": 80})).splitlines()

    assert "lluvia 80 %, más probable de 23 a 24 h" in lines[1]
    assert "más probable" not in lines[2]


def test_separate_rainy_ranges_and_tomorrow():
    rain = {
        "2026-12-19T17:00": 40,
        "2026-12-19T18:00": 39,
        "2026-12-19T21:00": 60,
        "2026-12-20T15:00": 50,
        "2026-12-20T16:00": 50,
    }

    lines = describe_forecast(forecast(rain=rain)).splitlines()

    assert "más probable de 16 a 17 h y de 20 a 21 h." in lines[1]
    assert "más probable de 14 a 16 h." in lines[2]


def test_just_before_midnight_and_across_the_month():
    lines = describe_forecast(forecast("2026-12-31T23:50")).splitlines()

    assert lines[1].startswith("Lo que queda de hoy, jueves 31: de 18 a 19 °C")
    assert lines[2].startswith("Mañana, viernes 1:")


def test_missing_data_does_not_break_the_text():
    data = forecast(
        hourly={"precipitation_probability": [None] * 48, "weather_code": [None] * 48, "temperature_2m": [None] * 48},
        daily={"precipitation_probability_max": [None] * 7, "weather_code": [12345] * 7},
    )

    lines = describe_forecast(data).splitlines()

    assert lines[1] == "Lo que queda de hoy, sábado 19: de 19 a 19 °C, nublado; lluvia sin dato."
    assert lines[2] == "Mañana, domingo 20: de 12 a 24 °C, sin dato del cielo; lluvia sin dato."


# --- Consultas ----------------------------------------------------------------------


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def api() -> Iterator[respx.MockRouter]:
    with respx.mock(assert_all_called=False) as router:
        router.get(GEOCODING_URL, name="search").respond(json={"results": [PUEBLA]})
        router.get(FORECAST_URL, name="forecast").respond(json=forecast())
        yield router


def build(home: str | None = "Puebla, Puebla", **kwargs) -> Weather:
    open_meteo = OpenMeteo(build_client())
    return Weather(open_meteo, HomeLocation(home, open_meteo), **kwargs)


async def test_home_is_looked_up_once_at_startup(api: respx.MockRouter):
    weather = build()
    await weather.warm_up()
    assert api["search"].call_count == 1
    assert api["forecast"].call_count == 0

    text = await weather.report()

    assert text.startswith("Lugar: Puebla, México (ubicación de la casa).\nAhora (16:25): 19 °C")
    assert api["search"].call_count == 1
    params = api["forecast"].calls.last.request.url.params
    assert (params["latitude"], params["longitude"], params["timezone"]) == ("19.0", "-98.2", "auto")


async def test_home_lookup_is_retried_if_startup_failed(api: respx.MockRouter):
    api["search"].side_effect = [httpx.ConnectError("sin internet"), httpx.Response(200, json={"results": [PUEBLA]})]
    weather = build()
    await weather.warm_up()  # no lanza: Tessia arranca igual

    assert "ubicación de la casa" in await weather.report()


async def test_other_city_keeps_the_name_the_person_said(api: respx.MockRouter):
    airport = {**PUEBLA, "name": "Aeropuerto Intercontinental de Querétaro", "admin1": "Querétaro"}
    api["search"].respond(json={"results": [airport]})

    text = await build().report("Querétaro, Querétaro")

    assert "Aeropuerto Intercontinental de Querétaro, Querétaro, México" in text
    assert "la persona pidió «Querétaro, Querétaro»" in text
    params = api["search"].calls.last.request.url.params
    assert (params["name"], params["language"]) == ("Querétaro, Querétaro", "es")


async def test_most_populated_result_wins(api: respx.MockRouter):
    small = {**PUEBLA, "name": "La Paz", "admin1": "Estado de México", "population": None}
    big = {**PUEBLA, "name": "La Paz", "admin1": "Baja California Sur", "population": 250_000}
    api["search"].respond(json={"results": [small, big]})

    assert "La Paz, Baja California Sur, México" in await build().report("La Paz, México")


async def test_forecast_is_cached_for_ten_minutes(api: respx.MockRouter):
    clock = FakeClock()
    weather = build(clock=clock)

    await weather.report()
    clock.t = CACHE_TTL_S - 1
    await weather.report()
    assert api["forecast"].call_count == 1

    clock.t = CACHE_TTL_S
    await weather.report()
    assert api["forecast"].call_count == 2


async def test_city_not_found(api: respx.MockRouter):
    api["search"].respond(json={"generationtime_ms": 0.5})  # así contesta Open-Meteo: sin "results"

    with pytest.raises(WeatherError, match="No se encontró «Ciudad Gótica»"):
        await build().report("Ciudad Gótica")


@pytest.mark.parametrize("place", [None, "", "  "])
async def test_without_home_location_asks_for_the_city(api: respx.MockRouter, place: str | None):
    weather = build(home=None)
    await weather.warm_up()

    with pytest.raises(WeatherError, match="Pregúntale de qué ciudad"):
        await weather.report(place)
    assert api["search"].call_count == 0


async def test_misspelled_home_asks_for_the_city(api: respx.MockRouter):
    api["search"].respond(json={})

    with pytest.raises(WeatherError, match="Pregúntale de qué ciudad"):
        await build(home="Pueblaa").report()


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(500),
        httpx.Response(429, json={"error": True, "reason": "limit"}),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json={"current": {}}),
    ],
    ids=["caído", "límite", "no es JSON", "formato distinto"],
)
async def test_service_failures(api: respx.MockRouter, response: httpx.Response):
    api["forecast"].mock(return_value=response)
    weather = build()

    with pytest.raises(WeatherError, match="No pude consultar el clima ahorita"):
        await weather.report()

    # Un error no se guarda en el caché
    api["forecast"].respond(json=forecast())
    assert "Ahora" in await weather.report()


async def test_gives_up_when_the_service_is_slow(api: respx.MockRouter):
    async def slow(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(5)
        return httpx.Response(200, json=forecast())

    api["forecast"].mock(side_effect=slow)

    with pytest.raises(WeatherError, match="No pude consultar el clima ahorita"):
        await build(timeout_s=0.01).report()


async def test_logs_do_not_say_the_place(api: respx.MockRouter, caplog: pytest.LogCaptureFixture):
    api["forecast"].respond(500)
    caplog.set_level(logging.DEBUG, logger="tessia")

    with pytest.raises(WeatherError):
        await build().report("Mérida, Yucatán")

    assert caplog.records
    assert "Mérida" not in caplog.text
    assert "19.0" not in caplog.text
