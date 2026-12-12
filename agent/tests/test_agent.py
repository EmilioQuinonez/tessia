"""Herramientas del agente (RF-10–RF-15) y lista de herramientas permitidas (RNF-06)."""

import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from tessia import agent as agent_module
from tessia.agent import Tessia
from tessia.tools.clock import Clock
from tessia.tools.timers import AlarmManager, TimerManager

# RNF-06 / RN-03: Tessia solo ejecuta herramientas de esta lista. Agregar una herramienta nueva
# exige agregarla aquí a propósito; ninguna puede ejecutar comandos del sistema ni tocar archivos.
ALLOWED_TOOLS = {"get_current_datetime", "set_timer", "get_timers", "cancel_timer", "stop_alarm"}


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def mono() -> FakeClock:
    return FakeClock()


@pytest.fixture
def tessia(mono: FakeClock) -> Tessia:
    clock = Clock(ZoneInfo("America/Mexico_City"), now=lambda tz: datetime(2026, 12, 12, 16, 5, tzinfo=tz))
    return Tessia(clock=clock, timers=TimerManager(clock=mono), alarms=AlarmManager(clock=mono))


def test_only_allowed_tools_are_registered(tessia: Tessia):
    assert {tool.info.name for tool in tessia.tools} == ALLOWED_TOOLS


def test_every_tool_has_a_description(tessia: Tessia):
    for tool in tessia.tools:
        assert tool.info.description, f"{tool.info.name} no tiene descripción para el LLM"


async def test_get_current_datetime(tessia: Tessia):
    assert await tessia.get_current_datetime() == (
        "Hoy es sábado 12 de diciembre de 2026. Son las 4:05 de la tarde (16:05)."
    )


async def test_set_and_query_timer(tessia: Tessia, mono: FakeClock):
    assert await tessia.set_timer(600, "la pasta") == "Listo: el timer de la pasta, de 10 minutos."
    mono.t = 60

    assert await tessia.get_timers() == "Al timer de la pasta le faltan 9 minutos."


async def test_set_timer_errors_are_returned_to_the_llm(tessia: Tessia):
    result = await tessia.set_timer(25 * 3600)

    assert result.startswith("No se creó el timer:")
    assert "24 horas" in result


async def test_cancel_timer(tessia: Tessia):
    await tessia.set_timer(600, "la pasta")
    await tessia.set_timer(60, "el huevo")

    assert "¿Cuál?" in await tessia.cancel_timer()
    assert await tessia.cancel_timer("pasta") == "Cancelado: el timer de la pasta."
    assert await tessia.cancel_timer(cancel_all=True) == "Cancelado: el timer del huevo."


async def test_stop_alarm(tessia: Tessia, mono: FakeClock):
    assert await tessia.stop_alarm() == "No había ningún aviso sonando."

    await tessia.set_timer(1, "el huevo")
    mono.t = 1
    tessia._alarms.start(tessia._timers.pop_expired())

    assert await tessia.stop_alarm() == "Aviso detenido."


class FakeSpeech:
    def __init__(self, text: str) -> None:
        self.text = text
        self.finished = False
        self.interrupted = False

    def done(self) -> bool:
        return self.finished or self.interrupted

    def interrupt(self, *, force: bool = False) -> "FakeSpeech":
        self.interrupted = True
        return self


class FakeSession:
    """Lo mínimo de AgentSession que usa Tessia: estados y una cola de voces."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.speeches: list[FakeSpeech] = []
        self.user_state = "listening"
        self.agent_state = "listening"

    def say(self, text, *, audio=None, add_to_chat_ctx=True):
        self.calls.append({"text": text, "has_audio": audio is not None, "add_to_chat_ctx": add_to_chat_ctx})
        speech = FakeSpeech(text)
        self.speeches.append(speech)
        return speech

    def finish_all(self) -> None:
        """Simula que LiveKit ya reprodujo todo lo encolado."""
        for speech in self.speeches:
            speech.finished = True

    @property
    def messages(self) -> list[str]:
        return [c["text"] for c in self.calls if c["text"]]


@pytest.fixture
def session(tessia: Tessia, monkeypatch: pytest.MonkeyPatch) -> FakeSession:
    fake = FakeSession()
    monkeypatch.setattr(Tessia, "session", property(lambda self: fake))
    monkeypatch.setattr(agent_module, "TIMER_CHECK_INTERVAL_S", 0.001)
    return fake


async def run_watcher(tessia: Tessia, seconds: float = 0.02) -> None:
    task = asyncio.create_task(tessia._watch_timers())
    await asyncio.sleep(seconds)
    task.cancel()


async def test_watcher_announces_expired_timer_and_repeats(tessia: Tessia, mono: FakeClock, session: FakeSession):
    await tessia.set_timer(5, "la pasta")
    await run_watcher(tessia)
    assert session.calls == []  # todavía no vence

    mono.t = 5
    await run_watcher(tessia)
    session.finish_all()
    mono.t = 15  # siguiente repetición
    await run_watcher(tessia)

    assert session.messages == ["Se acabó el timer de la pasta.", "Se acabó el timer de la pasta."]
    assert [c["add_to_chat_ctx"] for c in session.calls if c["text"]] == [True, False]


async def test_announce_plays_chime_then_message(tessia: Tessia, session: FakeSession):
    tessia._announce("Se acabó el timer de la pasta.", first=True)

    assert session.calls == [
        {"text": "", "has_audio": True, "add_to_chat_ctx": False},
        {"text": "Se acabó el timer de la pasta.", "has_audio": False, "add_to_chat_ctx": True},
    ]


async def test_repeats_do_not_pile_up_while_previous_is_queued(tessia: Tessia, mono: FakeClock, session: FakeSession):
    """Si el aviso anterior sigue en la cola, la repetición espera en lugar de encolarse detrás."""
    await tessia.set_timer(5, "la pasta")
    mono.t = 5
    await run_watcher(tessia)
    mono.t = 15  # ya toca repetir, pero el primer aviso no ha terminado de sonar
    await run_watcher(tessia)

    assert session.messages == ["Se acabó el timer de la pasta."]


async def test_waits_while_user_speaks_or_tessia_thinks(tessia: Tessia, mono: FakeClock, session: FakeSession):
    await tessia.set_timer(5, "la pasta")
    mono.t = 5

    session.user_state = "speaking"
    await run_watcher(tessia)
    session.user_state = "listening"
    session.agent_state = "thinking"
    await run_watcher(tessia)
    assert session.calls == []

    session.agent_state = "listening"
    await run_watcher(tessia)
    assert session.messages == ["Se acabó el timer de la pasta."]  # no se perdió (RN-06)


async def test_stop_alarm_cancels_queued_announcements(tessia: Tessia, mono: FakeClock, session: FakeSession):
    """El bug de la prueba manual: al decir "páralo", un aviso ya encolado sonaba de todos modos."""
    await tessia.set_timer(5, "la pasta")
    mono.t = 5
    await run_watcher(tessia)
    queued = list(session.speeches)

    assert await tessia.stop_alarm() == "Aviso detenido."
    assert all(s.interrupted for s in queued)

    session.finish_all()
    mono.t = 30
    await run_watcher(tessia)
    assert session.messages == ["Se acabó el timer de la pasta."]  # no volvió a sonar
