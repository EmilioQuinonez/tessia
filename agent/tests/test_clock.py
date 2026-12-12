"""RF-10: fecha y hora en la zona horaria de la casa."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from tessia.tools.clock import Clock, describe_datetime

MX = ZoneInfo("America/Mexico_City")


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (datetime(2026, 12, 12, 16, 5), "Hoy es sábado 12 de diciembre de 2026. Son las 4:05 de la tarde (16:05)."),
        (datetime(2027, 1, 4, 0, 30), "Hoy es lunes 4 de enero de 2027. Son las 12:30 de la madrugada (0:30)."),
        (datetime(2027, 3, 1, 9, 0), "Hoy es lunes 1 de marzo de 2027. Son las 9:00 de la mañana (9:00)."),
        (datetime(2027, 3, 3, 12, 0), "Hoy es miércoles 3 de marzo de 2027. Son las 12:00 de la tarde (12:00)."),
        (datetime(2027, 3, 3, 21, 45), "Hoy es miércoles 3 de marzo de 2027. Son las 9:45 de la noche (21:45)."),
    ],
)
def test_describe_datetime(moment, expected):
    assert describe_datetime(moment) == expected


def test_clock_uses_configured_timezone():
    seen = []

    def fake_now(tz):
        seen.append(tz)
        return datetime(2026, 12, 12, 16, 5, tzinfo=tz)

    clock = Clock(MX, now=fake_now)

    assert clock.describe_now().startswith("Hoy es sábado 12 de diciembre")
    assert seen == [MX]


def test_clock_without_timezone_uses_system_zone():
    clock = Clock(None, now=lambda tz: datetime(2026, 12, 12, 16, 5))

    assert clock.now().tzinfo is not None
