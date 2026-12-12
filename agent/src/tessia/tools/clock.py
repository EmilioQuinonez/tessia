"""Fecha y hora en español (RF-10).

Los nombres de días y meses están escritos aquí para no depender del locale del sistema.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, tzinfo

WEEKDAYS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MONTHS = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]


def _period(hour: int) -> str:
    if hour < 6:
        return "de la madrugada"
    if hour < 12:
        return "de la mañana"
    if hour < 19:
        return "de la tarde"
    return "de la noche"


def describe_datetime(moment: datetime) -> str:
    """Texto para el LLM: "Hoy es viernes 12 de diciembre de 2026. Son las 4:05 de la tarde (16:05)."."""
    weekday = WEEKDAYS[moment.weekday()]
    month = MONTHS[moment.month - 1]
    hour_12 = moment.hour % 12 or 12
    return (
        f"Hoy es {weekday} {moment.day} de {month} de {moment.year}. "
        f"Son las {hour_12}:{moment.minute:02d} {_period(moment.hour)} ({moment.hour}:{moment.minute:02d})."
    )


class Clock:
    """Hora actual en la zona horaria de la casa. `now` se inyecta para probar sin depender del reloj real."""

    def __init__(self, timezone: tzinfo | None, now: Callable[[tzinfo | None], datetime] = datetime.now) -> None:
        self._timezone = timezone
        self._now = now

    def now(self) -> datetime:
        moment = self._now(self._timezone)
        # Sin zona configurada se usa la del sistema
        return moment if moment.tzinfo else moment.astimezone()

    def describe_now(self) -> str:
        return describe_datetime(self.now())
