"""RF-11–RF-15 y RN-06: timers con reloj falso, sin esperar."""

import pytest

from tessia.tools.timers import (
    MAX_TIMERS,
    AlarmManager,
    AmbiguousTimerError,
    TimerError,
    TimerManager,
    describe_timers,
    format_duration,
)


class FakeClock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def timers(clock: FakeClock) -> TimerManager:
    return TimerManager(clock=clock)


# --- RF-11: crear --------------------------------------------------------------


def test_create_with_and_without_name(timers: TimerManager):
    pasta = timers.create(600, "la pasta")
    unnamed = timers.create(90)

    assert pasta.label == "el timer de la pasta"
    assert unnamed.label == "el timer de 1 minuto y 30 segundos"
    assert len(timers.active()) == 2


def test_label_contracts_de_el(timers: TimerManager):
    assert timers.create(60, "el arroz").label == "el timer del arroz"
    assert timers.create(60, "Elena").label == "el timer de Elena"


def test_name_without_redundant_prefix(timers: TimerManager):
    assert timers.create(60, "timer de la pasta").name == "la pasta"


@pytest.mark.parametrize("seconds", [0, 0.4, -5])
def test_rejects_too_short(timers: TimerManager, seconds):
    with pytest.raises(TimerError, match="al menos 1 segundo"):
        timers.create(seconds)


def test_accepts_limits(timers: TimerManager):
    timers.create(1)
    timers.create(24 * 3600)


def test_rejects_over_24h(timers: TimerManager):
    with pytest.raises(TimerError, match="24 horas"):
        timers.create(24 * 3600 + 1)


def test_rejects_eleventh_timer(timers: TimerManager):
    for i in range(MAX_TIMERS):
        timers.create(60 + i)

    with pytest.raises(TimerError, match="máximo"):
        timers.create(60)


def test_rejects_duplicate_name_ignoring_accents(timers: TimerManager):
    timers.create(60, "el café")

    with pytest.raises(TimerError, match="Ya hay un timer"):
        timers.create(120, "El Cafe")


# --- RF-13: cuánto falta ----------------------------------------------------------


def test_remaining_time_is_exact(timers: TimerManager, clock: FakeClock):
    pasta = timers.create(600, "la pasta")
    clock.advance(125.4)

    assert timers.remaining(pasta) == pytest.approx(474.6)


def test_describe_timers_sorted_by_deadline(timers: TimerManager, clock: FakeClock):
    timers.create(600, "la pasta")
    timers.create(60, "el huevo")
    clock.advance(30)

    assert describe_timers(timers) == (
        "Al timer del huevo le faltan 30 segundos. Al timer de la pasta le faltan 9 minutos y 30 segundos."
    )


def test_describe_without_timers(timers: TimerManager):
    assert describe_timers(timers) == "No hay ningún timer activo."


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (0, "0 segundos"),
        (1, "1 segundo"),
        (60, "1 minuto"),
        (61, "1 minuto y 1 segundo"),
        (3600, "1 hora"),
        (3725, "1 hora, 2 minutos y 5 segundos"),
        (7200, "2 horas"),
        (59.6, "1 minuto"),
    ],
)
def test_format_duration(seconds, text):
    assert format_duration(seconds) == text


# --- RF-14: cancelar ---------------------------------------------------------------


def test_cancel_by_name(timers: TimerManager):
    timers.create(600, "la pasta")
    timers.create(60, "el huevo")

    [cancelled] = timers.cancel("pasta")

    assert cancelled.name == "la pasta"
    assert [t.name for t in timers.active()] == ["el huevo"]


def test_cancel_only_timer_without_name(timers: TimerManager):
    timers.create(600)

    assert len(timers.cancel()) == 1
    assert timers.active() == []


def test_cancel_ambiguous_asks(timers: TimerManager):
    timers.create(600, "la pasta")
    timers.create(60, "el huevo")

    with pytest.raises(AmbiguousTimerError, match="¿Cuál?"):
        timers.cancel()
    assert len(timers.active()) == 2


def test_cancel_ambiguous_name(timers: TimerManager):
    timers.create(600, "la pasta corta")
    timers.create(700, "la pasta larga")

    with pytest.raises(AmbiguousTimerError):
        timers.cancel("pasta")


def test_cancel_all(timers: TimerManager):
    timers.create(600, "la pasta")
    timers.create(60, "el huevo")

    assert len(timers.cancel(cancel_all=True)) == 2
    assert timers.active() == []


def test_cancel_unknown_name_lists_active(timers: TimerManager):
    timers.create(600, "la pasta")

    with pytest.raises(TimerError, match="Los activos son: el timer de la pasta"):
        timers.cancel("el arroz")


def test_cancel_without_timers(timers: TimerManager):
    with pytest.raises(TimerError, match="No hay ningún timer"):
        timers.cancel()
    with pytest.raises(TimerError, match="No hay ningún timer"):
        timers.cancel(cancel_all=True)


# --- RF-15: vencimiento y avisos -----------------------------------------------------


def test_pop_expired_only_returns_due_timers(timers: TimerManager, clock: FakeClock):
    timers.create(60, "el huevo")
    timers.create(600, "la pasta")

    clock.advance(59.9)
    assert timers.pop_expired() == []

    clock.advance(0.1)
    [expired] = timers.pop_expired()
    assert expired.name == "el huevo"
    assert [t.name for t in timers.active()] == ["la pasta"]
    assert timers.pop_expired() == []  # no se avisa dos veces


def test_alarm_repeats_until_one_minute(clock: FakeClock, timers: TimerManager):
    alarms = AlarmManager(clock=clock, repeat_s=10, max_s=60)
    alarms.start([timers.create(5, "la pasta")])

    announcements = 0
    for _ in range(70):  # 70 s en pasos de 1 s
        announcements += len(alarms.due())
        clock.advance(1)

    assert announcements == 6  # en 0, 10, 20, 30, 40 y 50 s
    assert not alarms.ringing


def test_alarm_stops_on_request(clock: FakeClock, timers: TimerManager):
    alarms = AlarmManager(clock=clock)
    alarms.start([timers.create(5, "la pasta")])
    alarms.due()

    assert len(alarms.stop()) == 1
    clock.advance(10)
    assert alarms.due() == []
    assert not alarms.ringing


def test_timers_ending_together_share_one_message(clock: FakeClock, timers: TimerManager):
    timers.create(60, "la pasta")
    timers.create(60, "el arroz")
    clock.advance(60)

    alarms = AlarmManager(clock=clock)
    alarm = alarms.start(timers.pop_expired())

    assert alarm is not None
    assert alarm.message == "Se acabaron el timer de la pasta y el timer del arroz."


def test_single_timer_message(clock: FakeClock, timers: TimerManager):
    alarm = AlarmManager(clock=clock).start([timers.create(60, "la pasta")])

    assert alarm is not None and alarm.message == "Se acabó el timer de la pasta."


def test_start_without_timers_does_nothing(clock: FakeClock):
    alarms = AlarmManager(clock=clock)

    assert alarms.start([]) is None
    assert not alarms.ringing
