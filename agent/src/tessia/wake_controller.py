"""Coordina el wake word con la sesión de LiveKit: filtro de audio, ventana de escucha, sonidos e internet.

Flujo (CU-01):
1. Dormida: el audio solo va al detector del wake word; a LiveKit le llega silencio (RF-09).
2. Wake word → sonido de despertar (RF-07) y, en paralelo, se revisa si hay internet (RF-27).
   Si en 2 s nadie habla, Tessia saluda con una frase grabada (RF-41).
3. El usuario habla; al cerrarse su turno suena "frase enviada" (lo pone el agente) y Tessia responde.
   Mientras piensa o responde, solo el wake word la interrumpe (RF-03, ADR-20).
4. Ventana de seguimiento de 6 s (RF-08); si nadie habla, sonido de "deja de escuchar" y vuelve a dormir.
5. Si el usuario se despide (RF-40), despedida grabada, sonido de "deja de escuchar" y a dormir sin esperar.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import Callable
from pathlib import Path

from livekit.agents import AgentSession

from tessia.listening import ListeningWindow
from tessia.offline import OFFLINE_TEXT, has_internet, load_wav_frames, offline_audio_path
from tessia.phrases import FAREWELLS, GREETINGS, RecordedPhrase, RecordedPhrases
from tessia.sounds import SLEEP_SOUND, WAKE_SOUND, play
from tessia.wake_word import WakeWordDetector, WakeWordGate

logger = logging.getLogger(__name__)

TICK_INTERVAL_S = 0.1
# Si después del wake word nadie habla en este tiempo, Tessia saluda (RF-41).
# Antes se encimaría con «Oye Tessia, ¿qué hora es?», que se dice de corrido.
GREETING_DELAY_S = 2.0  # antes 1.5 s; pedido de Emilio (2026-12-18)


class WakeController:
    def __init__(
        self,
        session: AgentSession,
        detector: WakeWordDetector,
        *,
        data_dir: Path,
        alarm_ringing: Callable[[], bool],
        internet_check: Callable[[], bool] = has_internet,
        on_wake_sound: Callable[[int], None] | None = None,
        on_interrupt: Callable[[], None] | None = None,
        perf_counter: Callable[[], float] = time.perf_counter,
    ) -> None:
        self._session = session
        self._detector = detector
        self._window = ListeningWindow(alarm_ringing=alarm_ringing)
        self._internet_check = internet_check
        self._offline_frames = load_wav_frames(offline_audio_path(data_dir))
        if self._offline_frames is None:
            logger.warning("No existe el aviso sin internet grabado; se usará la voz local (uv run tessia-setup)")
        self._alarm_ringing = alarm_ringing
        self._farewells = RecordedPhrases(data_dir, FAREWELLS)
        self._greetings = RecordedPhrases(data_dir, GREETINGS)
        missing = self._farewells.missing + self._greetings.missing
        if missing:
            logger.warning(
                "Faltan %d frases grabadas; esas se dirán con la voz configurada (uv run tessia-setup)", missing
            )
        self._on_wake_sound = on_wake_sound
        self._on_interrupt = on_interrupt
        self._perf = perf_counter
        self._woke_at: float | None = None  # para medir cuánto tarda en sonar el despertar (RF-07)
        self._spoke_since_wake = False
        self._after_wake: asyncio.Task[None] | None = None
        self._ticker: asyncio.Task[None] | None = None

    @property
    def window(self) -> ListeningWindow:
        return self._window

    def attach(self) -> None:
        """Pone el filtro entre el micrófono y la sesión, y escucha los eventos. Llamar después de `start`."""
        if not self._ensure_gate():
            raise RuntimeError("La sesión no tiene entrada de audio")
        self._session.on("user_state_changed", self._on_user_state)
        self._session.on("agent_state_changed", self._on_agent_state)
        self._ticker = asyncio.create_task(self._tick_loop(), name="tessia-wake-window")
        logger.info("Esperando el wake word («Oye Tessia»)")

    def _ensure_gate(self) -> bool:
        """Pone el filtro si la entrada de audio no lo tiene. Regresa False si no hay entrada de audio.

        El modo consola de LiveKit puede reemplazar la entrada (p. ej., al cambiar entre texto y voz);
        sin esta revisión el micrófono quedaría conectado directo y Tessia escucharía todo (RF-09).
        """
        source = self._session.input.audio
        if source is None:
            return False
        if not isinstance(source, WakeWordGate):
            self._session.input.audio = WakeWordGate(
                source=source,
                detector=self._detector,
                is_listening=self._window.is_listening,
                on_wake=self._on_wake,
            )
            logger.info("Filtro de wake word conectado a la entrada de audio (%s)", type(source).__name__)
        return True

    async def aclose(self) -> None:
        if self._after_wake:
            self._after_wake.cancel()
        if self._ticker:
            self._ticker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._ticker

    # --- Eventos ---------------------------------------------------------------------

    def _on_wake(self) -> None:
        if self._window.protecting_reply:
            self._interrupt_reply()
        self._window.wake()
        self._woke_at = self._perf()
        self._play(WAKE_SOUND)
        self._spoke_since_wake = False
        if self._after_wake:
            self._after_wake.cancel()
        self._after_wake = asyncio.get_running_loop().create_task(self._check_internet_then_greet())

    def _interrupt_reply(self) -> None:
        """El wake word durante una respuesta: Tessia se calla y atiende lo nuevo (RF-03)."""
        logger.info("Wake word durante la respuesta: interrumpiendo")
        try:
            self._session.interrupt()
        except RuntimeError:
            logger.warning("No se pudo interrumpir la respuesta", exc_info=True)
            return
        if self._on_interrupt:
            self._on_interrupt()

    def greet(self) -> None:
        """Bienvenida grabada (RF-41). No entra al historial: no aporta nada a la conversación."""
        self._say_recorded(self._greetings.pick(), add_to_chat_ctx=False)

    def say_goodbye(self) -> None:
        """El usuario se despidió: a dormir ya (sin ventana de seguimiento), despedida y sonido de dormir.

        Se duerme antes de hablar para que el micrófono no recoja la despedida ni lo que se diga después.
        """
        self._window.sleep()
        self._detector.reset()
        self._say_recorded(self._farewells.pick(), add_to_chat_ctx=True)
        self._play(SLEEP_SOUND)

    def _on_user_state(self, ev) -> None:
        if ev.new_state == "speaking":
            self._spoke_since_wake = True
            self._window.user_started_speaking()
        elif ev.old_state == "speaking":
            self._window.user_stopped_speaking()

    def _on_agent_state(self, ev) -> None:
        if ev.new_state == "speaking" and self._woke_at is not None:
            # Lo primero que suena después del wake word es el sonido de despertar (RF-07)
            delay_ms = round((self._perf() - self._woke_at) * 1000)
            self._woke_at = None
            logger.info("Sonido de despertar: %d ms después del wake word", delay_ms)
            if self._on_wake_sound:
                self._on_wake_sound(delay_ms)
        if ev.new_state in ("thinking", "speaking"):
            self._window.agent_busy()
        elif ev.new_state == "listening":
            self._window.agent_listening()

    async def _tick_loop(self) -> None:
        while True:
            await asyncio.sleep(TICK_INTERVAL_S)
            try:
                self._ensure_gate()
                if self._window.tick():
                    logger.info("Ventana de escucha cerrada; esperando el wake word")
                    self._detector.reset()
                    self._play(SLEEP_SOUND)
            except Exception:
                logger.exception("Error al revisar la ventana de escucha")

    async def _check_internet_then_greet(self) -> None:
        loop = asyncio.get_running_loop()
        started = loop.time()
        online = await loop.run_in_executor(None, self._internet_check)
        if not online:
            self._go_offline()
            return
        await asyncio.sleep(max(0.0, GREETING_DELAY_S - (loop.time() - started)))
        if self._window.idle and not self._spoke_since_wake and not self._alarm_ringing():
            logger.info("Nadie habló después del wake word: bienvenida")
            self.greet()

    def _go_offline(self) -> None:
        logger.warning("Sin internet: se reproduce el aviso y Tessia vuelve a dormir")
        self._window.sleep()
        self._detector.reset()
        if self._offline_frames is not None:
            self._play(self._offline_frames)
        else:
            self._session.say(OFFLINE_TEXT, add_to_chat_ctx=False)

    def _say_recorded(self, phrase: RecordedPhrase, *, add_to_chat_ctx: bool) -> None:
        audio = play(phrase.frames) if phrase.frames is not None else None
        self._session.say(phrase.text, audio=audio, add_to_chat_ctx=add_to_chat_ctx)

    def _play(self, frames) -> None:
        self._session.say("", audio=play(frames), add_to_chat_ctx=False)
