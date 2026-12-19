"""Coordinación del wake word con la sesión: sonidos, internet y protección del filtro."""

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from tessia import wake_controller as wc
from tessia.offline import OFFLINE_TEXT, offline_audio_path, write_wav
from tessia.phrases import FAREWELLS, GREETINGS
from tessia.sounds import SLEEP_SOUND, WAKE_SOUND
from tessia.wake_controller import WakeController
from tessia.wake_word import WakeWordDetector, WakeWordGate


class FakeModel:
    def predict(self, x):
        return {"oye_tessia_r4b_2": 0.0}

    def reset(self):
        pass


class FakeSession:
    def __init__(self) -> None:
        self.input = SimpleNamespace(audio=object())
        self.played: list = []
        self.said: list[str] = []
        self.handlers: dict[str, object] = {}
        self.interrupts = 0

    def on(self, event, handler):
        self.handlers[event] = handler

    def interrupt(self, *, force=False):
        self.interrupts += 1

    def say(self, text, *, audio=None, add_to_chat_ctx=True):
        if audio is not None:
            self.played.append(audio)
        if text:
            self.said.append(text)


@pytest.fixture
def played_frames(monkeypatch: pytest.MonkeyPatch) -> list:
    """Registra qué sonidos se reproducen (play() regresa un generador; aquí, la lista de frames)."""
    monkeypatch.setattr(wc, "play", lambda frames: frames)
    return []


def make(tmp_path: Path, online: bool = True, session: FakeSession | None = None) -> tuple[WakeController, FakeSession]:
    session = session or FakeSession()
    controller = WakeController(
        session,
        WakeWordDetector(FakeModel()),
        data_dir=tmp_path,
        alarm_ringing=lambda: False,
        internet_check=lambda: online,
    )
    return controller, session


async def test_attach_wraps_audio_input_once(tmp_path: Path, played_frames):
    controller, session = make(tmp_path)

    controller.attach()
    gate = session.input.audio
    controller._ensure_gate()

    assert isinstance(gate, WakeWordGate)
    assert session.input.audio is gate
    await controller.aclose()


async def test_rewraps_if_console_replaces_input(tmp_path: Path, played_frames):
    """RF-09: si LiveKit cambia la entrada, el filtro se vuelve a poner."""
    controller, session = make(tmp_path)
    controller.attach()

    session.input.audio = object()  # el modo consola puso otra entrada
    controller._ensure_gate()

    assert isinstance(session.input.audio, WakeWordGate)
    await controller.aclose()


async def test_wake_plays_sound_and_listens(tmp_path: Path, played_frames):
    controller, session = make(tmp_path)

    controller._on_wake()
    await asyncio.sleep(0.05)

    assert session.played == [WAKE_SOUND]
    assert controller.window.is_listening()


async def test_wake_without_internet_plays_recorded_notice_and_sleeps(tmp_path: Path, played_frames):
    write_wav(offline_audio_path(tmp_path), b"\x00\x00" * 2400, 24_000)
    controller, session = make(tmp_path, online=False)

    controller._on_wake()
    await asyncio.sleep(0.05)

    assert len(session.played) == 2  # despertar + aviso grabado
    assert session.played[0] == WAKE_SOUND
    assert not controller.window.is_listening()


async def test_without_recorded_notice_uses_local_voice(tmp_path: Path, played_frames):
    controller, session = make(tmp_path, online=False)

    controller._on_wake()
    await asyncio.sleep(0.05)

    assert session.said == [OFFLINE_TEXT]


async def test_window_closing_plays_sleep_sound(tmp_path: Path, played_frames, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(wc, "TICK_INTERVAL_S", 0.001)
    controller, session = make(tmp_path)
    controller.window.wake()
    controller.window._deadline = 0  # ventana ya vencida

    task = asyncio.create_task(controller._tick_loop())
    await asyncio.sleep(0.02)
    task.cancel()

    assert session.played == [SLEEP_SOUND]


async def test_session_events_drive_the_window(tmp_path: Path, played_frames):
    controller, session = make(tmp_path)
    controller.attach()
    controller.window.wake()

    session.handlers["user_state_changed"](SimpleNamespace(old_state="listening", new_state="speaking"))
    session.handlers["agent_state_changed"](SimpleNamespace(old_state="listening", new_state="thinking"))
    controller.window._deadline = 0

    assert controller.window.tick() is False  # hablando y pensando: no se duerme
    await controller.aclose()


async def test_speaking_state_counts_as_busy(tmp_path: Path, played_frames):
    controller, session = make(tmp_path)
    controller.attach()
    controller.window.wake()

    session.handlers["agent_state_changed"](SimpleNamespace(old_state="listening", new_state="speaking"))
    controller.window._deadline = 0

    assert controller.window.tick() is False
    await controller.aclose()


async def test_goodbye_plays_recorded_farewell_and_sleeps_at_once(tmp_path: Path, played_frames):
    """RF-40: despedida grabada + sonido de dormir, sin esperar la ventana de seguimiento."""
    for i in range(len(FAREWELLS.texts)):
        write_wav(FAREWELLS.audio_path(tmp_path, i), b"\x00\x00" * 2400, 24_000)
    controller, session = make(tmp_path)
    controller.window.wake()

    controller.say_goodbye()

    assert not controller.window.is_listening()
    assert len(session.played) == 2 and session.played[1] == SLEEP_SOUND
    assert session.said and session.said[0] in FAREWELLS.texts  # el texto queda en el historial
    assert controller.window.tick() is False  # ya dormida: no suena otra vez el sonido de dormir


async def test_goodbye_without_recordings_uses_configured_voice(tmp_path: Path, played_frames):
    controller, session = make(tmp_path)
    controller.window.wake()

    controller.say_goodbye()

    assert session.played == [SLEEP_SOUND]  # la frase la sintetiza la TTS
    assert session.said[0] in FAREWELLS.texts
    assert not controller.window.is_listening()


async def test_goodbye_reply_does_not_reopen_the_window(tmp_path: Path, played_frames):
    """Los eventos de Tessia diciendo la despedida no deben abrir la ventana de 6 s."""
    controller, session = make(tmp_path)
    controller.attach()
    controller.window.wake()

    controller.say_goodbye()
    session.handlers["agent_state_changed"](SimpleNamespace(old_state="listening", new_state="speaking"))
    session.handlers["agent_state_changed"](SimpleNamespace(old_state="speaking", new_state="listening"))

    assert not controller.window.is_listening()
    await controller.aclose()


@pytest.fixture
def quick_greeting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(wc, "GREETING_DELAY_S", 0.02)


async def test_silence_after_wake_word_gets_a_recorded_greeting(tmp_path: Path, played_frames, quick_greeting):
    """RF-41: «Oye Tessia» y nada más → bienvenida grabada, sin LLM."""
    write_wav(GREETINGS.audio_path(tmp_path, 0), b"\x00\x00" * 2400, 24_000)
    controller, session = make(tmp_path)

    controller._on_wake()
    await asyncio.sleep(0.08)

    assert session.played[0] == WAKE_SOUND
    assert session.said and session.said[0] in GREETINGS.texts
    assert controller.window.is_listening()  # sigue escuchando la pregunta


async def test_no_greeting_if_user_starts_talking(tmp_path: Path, played_frames, quick_greeting):
    """«Oye Tessia, ¿qué hora es?» de corrido: no se encima el saludo."""
    controller, session = make(tmp_path)
    controller.attach()

    controller._on_wake()
    session.handlers["user_state_changed"](SimpleNamespace(old_state="listening", new_state="speaking"))
    session.handlers["user_state_changed"](SimpleNamespace(old_state="speaking", new_state="listening"))
    await asyncio.sleep(0.08)

    assert session.said == []
    await controller.aclose()


async def test_no_greeting_without_internet(tmp_path: Path, played_frames, quick_greeting):
    controller, session = make(tmp_path, online=False)

    controller._on_wake()
    await asyncio.sleep(0.08)

    assert session.said == [OFFLINE_TEXT]


async def test_wake_word_during_reply_interrupts_it(tmp_path: Path, played_frames):
    """RF-03: el wake word mientras Tessia responde la calla y vuelve a escuchar."""
    controller, session = make(tmp_path)
    controller.attach()
    controller._on_wake()
    session.handlers["user_state_changed"](SimpleNamespace(old_state="listening", new_state="speaking"))
    session.handlers["user_state_changed"](SimpleNamespace(old_state="speaking", new_state="listening"))
    session.handlers["agent_state_changed"](SimpleNamespace(old_state="thinking", new_state="speaking"))
    assert not controller.window.is_listening()

    controller._on_wake()
    await asyncio.sleep(0.05)

    assert session.interrupts == 1
    assert session.played == [WAKE_SOUND, WAKE_SOUND]
    assert controller.window.is_listening()
    await controller.aclose()


async def test_wake_word_while_asleep_does_not_interrupt(tmp_path: Path, played_frames):
    controller, session = make(tmp_path)

    controller._on_wake()
    await asyncio.sleep(0.05)

    assert session.interrupts == 0


async def test_measures_wake_sound_delay(tmp_path: Path, played_frames):
    """RF-07: del wake word a que empieza a sonar el despertar."""
    t = [10.0]
    measured: list[int] = []
    session = FakeSession()
    controller = WakeController(
        session,
        WakeWordDetector(FakeModel()),
        data_dir=tmp_path,
        alarm_ringing=lambda: False,
        internet_check=lambda: True,
        on_wake_sound=measured.append,
        perf_counter=lambda: t[0],
    )
    controller.attach()

    controller._on_wake()
    t[0] += 0.08
    session.handlers["agent_state_changed"](SimpleNamespace(old_state="listening", new_state="speaking"))
    session.handlers["agent_state_changed"](SimpleNamespace(old_state="listening", new_state="speaking"))

    assert measured == [80]  # solo lo primero que suena después del wake word
    await controller.aclose()


async def test_wake_word_interruption_is_reported(tmp_path: Path, played_frames):
    reported: list[bool] = []
    session = FakeSession()
    controller = WakeController(
        session,
        WakeWordDetector(FakeModel()),
        data_dir=tmp_path,
        alarm_ringing=lambda: False,
        internet_check=lambda: True,
        on_interrupt=lambda: reported.append(True),
    )
    controller.attach()
    controller._on_wake()
    session.handlers["user_state_changed"](SimpleNamespace(old_state="listening", new_state="speaking"))
    session.handlers["user_state_changed"](SimpleNamespace(old_state="speaking", new_state="listening"))
    session.handlers["agent_state_changed"](SimpleNamespace(old_state="thinking", new_state="speaking"))

    controller._on_wake()

    assert reported == [True]
    await controller.aclose()
