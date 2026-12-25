"""Herramientas del agente (RF-10–RF-15) y lista de herramientas permitidas (RNF-06)."""

import asyncio
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from livekit.agents import StopResponse, llm

from tessia import agent as agent_module
from tessia.agent import Tessia
from tessia.tools.clock import Clock
from tessia.tools.timers import AlarmManager, TimerManager
from tessia.tools.weather import WeatherError

# RNF-06 / RN-03: Tessia solo ejecuta herramientas de esta lista. Agregar una herramienta nueva
# exige agregarla aquí a propósito; ninguna puede ejecutar comandos del sistema ni tocar archivos.
ALLOWED_TOOLS = {
    "get_current_datetime",
    "get_weather",
    "set_timer",
    "get_timers",
    "cancel_timer",
    "stop_alarm",
    "end_conversation",
}


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


class FakeWeather:
    """El clima de verdad se prueba en test_weather.py; aquí solo lo que hace el agente con él."""

    def __init__(self, error: WeatherError | None = None) -> None:
        self.places: list[str | None] = []
        self._error = error

    async def report(self, place: str | None = None) -> str:
        self.places.append(place)
        if self._error:
            raise self._error
        return "Ahora: 19 °C, nublado."


@pytest.fixture
def mono() -> FakeClock:
    return FakeClock()


@pytest.fixture
def tessia(mono: FakeClock) -> Tessia:
    clock = Clock(ZoneInfo("America/Mexico_City"), now=lambda tz: datetime(2026, 12, 12, 16, 5, tzinfo=tz))
    return Tessia(clock=clock, weather=FakeWeather(), timers=TimerManager(clock=mono), alarms=AlarmManager(clock=mono))


def test_only_allowed_tools_are_registered(tessia: Tessia):
    assert {tool.info.name for tool in tessia.tools} == ALLOWED_TOOLS


def test_every_tool_has_a_description(tessia: Tessia):
    for tool in tessia.tools:
        assert tool.info.description, f"{tool.info.name} no tiene descripción para el LLM"


async def test_get_current_datetime(tessia: Tessia):
    assert await tessia.get_current_datetime() == (
        "Hoy es sábado 12 de diciembre de 2026. Son las 4:05 de la tarde (16:05)."
    )


async def test_get_weather_of_home_and_of_another_city():
    weather = FakeWeather()
    tessia = Tessia(clock=Clock(None), weather=weather)

    assert await tessia.get_weather() == "Ahora: 19 °C, nublado."
    await tessia.get_weather("Mérida, Yucatán")

    assert weather.places == [None, "Mérida, Yucatán"]


async def test_weather_errors_are_returned_to_the_llm():
    tessia = Tessia(clock=Clock(None), weather=FakeWeather(WeatherError("El servicio no respondió.")))

    assert await tessia.get_weather() == "No hay datos del clima: El servicio no respondió."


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

    assert await tessia.stop_alarm() == "Aviso detenido: el timer del huevo."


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

    assert await tessia.stop_alarm() == "Aviso detenido: el timer de la pasta."
    assert all(s.interrupted for s in queued)

    session.finish_all()
    mono.t = 30
    await run_watcher(tessia)
    assert session.messages == ["Se acabó el timer de la pasta."]  # no volvió a sonar


# --- El usuario habla mientras suena un aviso ---------------------------------------------


async def ring(tessia: Tessia, mono: FakeClock, session: FakeSession, *timers: tuple[int, str]) -> None:
    """Crea timers, los deja vencer y deja que suene (y termine de sonar) el primer aviso."""
    for seconds, name in timers:
        await tessia.set_timer(seconds, name)
    mono.t = max(seconds for seconds, _ in timers)
    await run_watcher(tessia)
    session.finish_all()


async def user_turn(tessia: Tessia, text: str) -> llm.ChatContext:
    ctx = llm.ChatContext.empty()
    await tessia.on_user_turn_completed(ctx, llm.ChatMessage(role="user", content=[text]))
    return ctx


def reply_finished(tessia: Tessia) -> None:
    tessia._on_agent_state(SimpleNamespace(old_state="speaking", new_state="listening"))


def system_notes(ctx: llm.ChatContext) -> list[str]:
    return [m.text_content for m in ctx.messages() if m.role == "system"]


async def test_haiku_is_told_about_the_ringing_alarm(tessia: Tessia, mono: FakeClock, session: FakeSession):
    await ring(tessia, mono, session, (5, "la pasta"))

    [note] = system_notes(await user_turn(tessia, "¿Qué hora es?"))

    assert "está sonando el aviso de que terminó el timer de la pasta" in note
    assert "stop_alarm" in note


async def test_no_note_without_alarm(tessia: Tessia, session: FakeSession):
    assert system_notes(await user_turn(tessia, "¿Qué hora es?")) == []


async def test_by_the_way_after_answering_something_else(tessia: Tessia, mono: FakeClock, session: FakeSession):
    """El caso que pidió Emilio: responde lo que le preguntaron y después "por cierto"."""
    await ring(tessia, mono, session, (5, "la pasta"))
    await user_turn(tessia, "¿Qué hora es?")

    mono.t = 16  # ya tocaba repetir, pero mientras espera el "por cierto" no hay repeticiones
    await run_watcher(tessia)
    assert session.messages == ["Se acabó el timer de la pasta."]

    reply_finished(tessia)
    assert session.messages[-1] == "Por cierto, se acabó el timer de la pasta."
    assert session.calls[-1]["has_audio"] is False  # sin sonido, pegado a la respuesta

    session.finish_all()
    mono.t = 20  # la repetición normal espera 10 s después del "por cierto"
    await run_watcher(tessia)
    assert session.messages[-1].startswith("Por cierto")
    mono.t = 26
    await run_watcher(tessia)
    assert session.messages[-1] == "Se acabó el timer de la pasta."


async def test_no_by_the_way_if_stopped_in_that_turn(tessia: Tessia, mono: FakeClock, session: FakeSession):
    await ring(tessia, mono, session, (5, "la pasta"))
    await user_turn(tessia, "Páralo")
    await tessia.stop_alarm()

    reply_finished(tessia)

    assert not any(m.startswith("Por cierto") for m in session.messages)


async def test_by_the_way_waits_if_user_speaks_again(tessia: Tessia, mono: FakeClock, session: FakeSession):
    await ring(tessia, mono, session, (5, "la pasta"))
    await user_turn(tessia, "¿Qué hora es?")

    session.user_state = "speaking"
    reply_finished(tessia)
    assert not any(m.startswith("Por cierto") for m in session.messages)

    session.user_state = "listening"
    reply_finished(tessia)
    assert session.messages[-1] == "Por cierto, se acabó el timer de la pasta."


async def test_cancel_timer_stops_the_alarm(tessia: Tessia, mono: FakeClock, session: FakeSession):
    """Si Haiku elige cancel_timer para "páralo", también se para el aviso."""
    await ring(tessia, mono, session, (5, "la pasta"))

    assert await tessia.cancel_timer() == "Aviso detenido: el timer de la pasta."
    assert not tessia._alarms.ringing


async def test_stopping_alarm_keeps_other_timers(tessia: Tessia, mono: FakeClock, session: FakeSession):
    await tessia.set_timer(600, "el arroz")
    await ring(tessia, mono, session, (5, "la pasta"))

    result = await tessia.cancel_timer("la pasta")

    assert result == "Aviso detenido: el timer de la pasta. Siguen corriendo: el timer del arroz."
    assert [t.name for t in tessia._timers.active()] == ["el arroz"]


async def test_cancel_other_named_timer_keeps_alarm(tessia: Tessia, mono: FakeClock, session: FakeSession):
    """ "Cancela el del arroz" mientras suena la pasta cancela el arroz; el aviso sigue."""
    await tessia.set_timer(600, "el arroz")
    await ring(tessia, mono, session, (5, "la pasta"))

    assert await tessia.cancel_timer("arroz") == "Cancelado: el timer del arroz."
    assert tessia._alarms.ringing


async def test_cancel_all_while_ringing(tessia: Tessia, mono: FakeClock, session: FakeSession):
    await tessia.set_timer(600, "el arroz")
    await ring(tessia, mono, session, (5, "la pasta"))

    result = await tessia.cancel_timer(cancel_all=True)

    assert result == "Aviso detenido: el timer de la pasta. También se cancelaron: el timer del arroz."
    assert not tessia._alarms.ringing and tessia._timers.active() == []


async def test_get_timers_mentions_ringing_alarm(tessia: Tessia, mono: FakeClock, session: FakeSession):
    await ring(tessia, mono, session, (5, "la pasta"))

    assert await tessia.get_timers() == (
        "Está sonando el aviso de que terminó el timer de la pasta. No hay ningún timer activo."
    )


async def test_end_conversation_calls_goodbye_and_asks_no_reply(mono: FakeClock):
    """RF-40: sin texto de regreso, LiveKit no le pide a Haiku otra respuesta; la despedida es grabada."""
    goodbyes: list[bool] = []
    tessia = Tessia(
        clock=Clock(ZoneInfo("America/Mexico_City")), weather=FakeWeather(), on_goodbye=lambda: goodbyes.append(True)
    )

    assert await tessia.end_conversation() is None
    assert goodbyes == [True]


class GreetingSession:
    def __init__(self) -> None:
        self.said: list = []

    def say(self, text, *, audio=None, add_to_chat_ctx=True):
        self.said.append(text)


def make_greeting_tessia(mono: FakeClock, monkeypatch: pytest.MonkeyPatch) -> tuple[Tessia, list[bool]]:
    greetings: list[bool] = []
    tessia = Tessia(
        clock=Clock(ZoneInfo("America/Mexico_City")),
        weather=FakeWeather(),
        alarms=AlarmManager(clock=mono),
        on_greeting=lambda: greetings.append(True),
    )
    fake = GreetingSession()
    monkeypatch.setattr(Tessia, "session", property(lambda self: fake))
    return tessia, greetings


async def test_greeting_alone_is_answered_without_llm(mono: FakeClock, monkeypatch: pytest.MonkeyPatch):
    """RF-41: «hola» → bienvenida grabada; StopResponse corta el turno y Haiku no responde."""
    tessia, greetings = make_greeting_tessia(mono, monkeypatch)
    message = llm.ChatMessage(role="user", content=["Hola, Tessia."])

    with pytest.raises(StopResponse):
        await tessia.on_user_turn_completed(llm.ChatContext(), message)

    assert greetings == [True]


async def test_greeting_with_a_question_goes_to_the_llm(mono: FakeClock, monkeypatch: pytest.MonkeyPatch):
    tessia, greetings = make_greeting_tessia(mono, monkeypatch)
    message = llm.ChatMessage(role="user", content=["Hola, ¿qué hora es?"])

    await tessia.on_user_turn_completed(llm.ChatContext(), message)

    assert greetings == []


async def test_short_farewell_says_goodbye_without_llm(mono: FakeClock, monkeypatch: pytest.MonkeyPatch):
    """RF-40: «ya nada» → despedida grabada; StopResponse corta el turno y Haiku no responde."""
    goodbyes: list[bool] = []
    tessia = Tessia(
        clock=Clock(ZoneInfo("America/Mexico_City")),
        weather=FakeWeather(),
        alarms=AlarmManager(clock=mono),
        on_goodbye=lambda: goodbyes.append(True),
    )
    fake = GreetingSession()
    monkeypatch.setattr(Tessia, "session", property(lambda self: fake))

    with pytest.raises(StopResponse):
        await tessia.on_user_turn_completed(llm.ChatContext(), llm.ChatMessage(role="user", content=["Ya, nada."]))

    assert goodbyes == [True]


async def test_short_farewell_while_alarm_rings_goes_to_the_llm(mono: FakeClock, monkeypatch: pytest.MonkeyPatch):
    """Con un aviso sonando, «ya nada» puede ser «páralo»: decide Haiku."""
    goodbyes: list[bool] = []
    alarms = AlarmManager(clock=mono)
    tessia = Tessia(
        clock=Clock(ZoneInfo("America/Mexico_City")),
        weather=FakeWeather(),
        alarms=alarms,
        on_goodbye=lambda: goodbyes.append(True),
    )
    fake = GreetingSession()
    monkeypatch.setattr(Tessia, "session", property(lambda self: fake))
    monkeypatch.setattr(AlarmManager, "ringing", property(lambda self: True))
    monkeypatch.setattr(AlarmManager, "describe_ringing", lambda self: "el timer")

    await tessia.on_user_turn_completed(llm.ChatContext(), llm.ChatMessage(role="user", content=["Ya, nada."]))

    assert goodbyes == []


def text_chunk(text: str) -> llm.ChatChunk:
    return llm.ChatChunk(id="1", delta=llm.ChoiceDelta(role="assistant", content=text))


async def collect(chunks) -> list:
    async def gen():
        for c in chunks:
            yield c

    return [c async for c in agent_module.fallback_if_empty(gen(), "respaldo")]


async def test_empty_llm_reply_gets_a_fallback():
    """Si el thinking se acaba max_tokens y no hay texto, Tessia no se queda callada."""
    out = await collect([llm.ChatChunk(id="1", delta=None)])

    assert out[-1] == "respaldo"


async def test_reply_with_text_is_left_alone():
    out = await collect([text_chunk("Claro."), text_chunk(" Son las tres.")])

    assert "respaldo" not in out and len(out) == 2


async def test_reply_with_only_a_tool_call_is_left_alone():
    call = llm.FunctionToolCall(name="end_conversation", arguments="{}", call_id="c1")
    out = await collect([llm.ChatChunk(id="1", delta=llm.ChoiceDelta(role="assistant", tool_calls=[call]))])

    assert "respaldo" not in out


def test_no_fallback_right_after_a_tool_output():
    ctx = llm.ChatContext()
    ctx.add_message(role="user", content="ya")
    assert not agent_module._after_tool_output(ctx)

    ctx.insert(llm.FunctionCallOutput(call_id="c1", name="stop_alarm", output="", is_error=False))
    assert agent_module._after_tool_output(ctx)
