"""Coordina el wake word con la sesión de LiveKit: filtro de audio, ventana de escucha, sonidos e internet.

Flujo (CU-01):
1. Dormida: el audio solo va al detector del wake word; a LiveKit le llega silencio (RF-09).
2. Wake word → sonido de despertar (RF-07) y, en paralelo, se revisa si hay internet (RF-27).
3. El usuario habla; al cerrarse su turno suena "frase enviada" (lo pone el agente) y Tessia responde.
4. Ventana de seguimiento de 6 s (RF-08); si nadie habla, sonido de "deja de escuchar" y vuelve a dormir.
5. Si el usuario se despide (RF-40), despedida grabada, sonido de "deja de escuchar" y a dormir sin esperar.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Callable
from pathlib import Path

from livekit.agents import AgentSession

from tessia.farewell import Farewells
from tessia.listening import ListeningWindow
from tessia.offline import OFFLINE_TEXT, has_internet, load_wav_frames, offline_audio_path
from tessia.sounds import SLEEP_SOUND, WAKE_SOUND, play
from tessia.wake_word import WakeWordDetector, WakeWordGate

logger = logging.getLogger(__name__)

TICK_INTERVAL_S = 0.1


class WakeController:
    def __init__(
        self,
        session: AgentSession,
        detector: WakeWordDetector,
        *,
        data_dir: Path,
        alarm_ringing: Callable[[], bool],
        internet_check: Callable[[], bool] = has_internet,
    ) -> None:
        self._session = session
        self._detector = detector
        self._window = ListeningWindow(alarm_ringing=alarm_ringing)
        self._internet_check = internet_check
        self._offline_frames = load_wav_frames(offline_audio_path(data_dir))
        if self._offline_frames is None:
            logger.warning("No existe el aviso sin internet grabado; se usará la voz local (uv run tessia-setup)")
        self._farewells = Farewells(data_dir)
        if self._farewells.missing:
            logger.warning(
                "Faltan %d despedidas grabadas; esas se dirán con la voz configurada (uv run tessia-setup)",
                self._farewells.missing,
            )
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
        logger.info("Esperando el wake word («hey jarvis», pronunciado en inglés)")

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
        if self._ticker:
            self._ticker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._ticker

    # --- Eventos ---------------------------------------------------------------------

    def _on_wake(self) -> None:
        self._window.wake()
        self._play(WAKE_SOUND)
        asyncio.get_running_loop().create_task(self._check_internet())

    def say_goodbye(self) -> None:
        """El usuario se despidió: a dormir ya (sin ventana de seguimiento), despedida y sonido de dormir.

        Se duerme antes de hablar para que el micrófono no recoja la despedida ni lo que se diga después.
        """
        self._window.sleep()
        self._detector.reset()
        farewell = self._farewells.pick()
        audio = play(farewell.frames) if farewell.frames is not None else None
        self._session.say(farewell.text, audio=audio)
        self._play(SLEEP_SOUND)

    def _on_user_state(self, ev) -> None:
        if ev.new_state == "speaking":
            self._window.user_started_speaking()
        elif ev.old_state == "speaking":
            self._window.user_stopped_speaking()

    def _on_agent_state(self, ev) -> None:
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

    async def _check_internet(self) -> None:
        online = await asyncio.get_running_loop().run_in_executor(None, self._internet_check)
        if online:
            return
        logger.warning("Sin internet: se reproduce el aviso y Tessia vuelve a dormir")
        self._window.sleep()
        self._detector.reset()
        if self._offline_frames is not None:
            self._play(self._offline_frames)
        else:
            self._session.say(OFFLINE_TEXT, add_to_chat_ctx=False)

    def _play(self, frames) -> None:
        self._session.say("", audio=play(frames), add_to_chat_ctx=False)
