"""El agente Tessia: personalidad + herramientas internas (ADR-07).

Las herramientas regresan texto para el LLM; él decide cómo decírselo al usuario.
Nombres de herramientas en inglés y descripciones en español (plan de calidad §3.1).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging

from livekit.agents import Agent, function_tool
from livekit.agents.voice import SpeechHandle

from tessia.prompts import INSTRUCTIONS
from tessia.sounds import TIMER_CHIME, play
from tessia.tools.clock import Clock
from tessia.tools.timers import AlarmManager, TimerError, TimerManager, describe_timers, format_duration

logger = logging.getLogger(__name__)

# Cada cuánto se revisan los timers: el aviso suena ≤ 1 s después del vencimiento (RF-15)
TIMER_CHECK_INTERVAL_S = 0.25


class Tessia(Agent):
    def __init__(self, clock: Clock, timers: TimerManager | None = None, alarms: AlarmManager | None = None) -> None:
        super().__init__(instructions=INSTRUCTIONS)
        self._clock = clock
        self._timers = timers or TimerManager()
        self._alarms = alarms or AlarmManager()
        self._watcher: asyncio.Task[None] | None = None
        # Voces de avisos encoladas en LiveKit que quizá no han sonado; se cancelan al parar el aviso
        self._alarm_speech: list[SpeechHandle] = []

    # --- Ciclo de vida -----------------------------------------------------------

    async def on_enter(self) -> None:
        self._watcher = asyncio.create_task(self._watch_timers(), name="tessia-timers")

    async def on_exit(self) -> None:
        if self._watcher:
            self._watcher.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._watcher

    async def _watch_timers(self) -> None:
        while True:
            await asyncio.sleep(TIMER_CHECK_INTERVAL_S)
            try:
                self._alarms.start(self._timers.pop_expired())
                if self._alarms.ringing and not self._busy():
                    for alarm in self._alarms.due():
                        self._announce(alarm.message, first=alarm.times_announced == 1)
            except Exception:
                logger.exception("Error al revisar los timers")

    def _busy(self) -> bool:
        """¿Hay que esperar para avisar? Así los avisos no se amontonan en la cola de LiveKit.

        Se espera si el aviso anterior no ha terminado de sonar, si el usuario está hablando
        (quizá está diciendo "ya") o si Tessia está pensando una respuesta. El aviso no se pierde:
        suena en cuanto se libera (RN-06).
        """
        self._alarm_speech = [h for h in self._alarm_speech if not h.done()]
        if self._alarm_speech:
            return True
        return self.session.user_state == "speaking" or self.session.agent_state == "thinking"

    def _announce(self, message: str, *, first: bool) -> None:
        """Sonido + mensaje. `say` se encola: si Tessia está hablando, avisa al terminar su frase (RN-06)."""
        logger.info("Aviso de timer: %s", message)
        chime = self.session.say("", audio=play(TIMER_CHIME), add_to_chat_ctx=False)
        # Solo el primer aviso entra al historial, para que el LLM sepa que sonó sin llenarlo de repeticiones
        speech = self.session.say(message, add_to_chat_ctx=first)
        self._alarm_speech.extend([chime, speech])

    def _cancel_alarm_speech(self) -> None:
        """Cancela los avisos que ya estaban en la cola de LiveKit, hayan empezado a sonar o no."""
        for handle in self._alarm_speech:
            if not handle.done():
                handle.interrupt(force=True)
        self._alarm_speech.clear()

    # --- Herramientas --------------------------------------------------------------

    @function_tool
    async def get_current_datetime(self) -> str:
        """Da la fecha y la hora actuales en la casa. Úsala siempre que pregunten la hora, el día o la fecha."""
        return self._clock.describe_now()

    @function_tool
    async def set_timer(self, duration_seconds: int, name: str | None = None) -> str:
        """Pone un timer. Úsala solo si el usuario dijo la duración; si no la dijo, pregúntale "¿De cuánto tiempo?".

        Args:
            duration_seconds: Duración total en segundos (por ejemplo, "10 minutos" son 600).
            name: Para qué es el timer, con artículo, como lo dijo el usuario ("la pasta", "el arroz"). Opcional.
        """
        try:
            timer = self._timers.create(duration_seconds, name)
        except TimerError as e:
            return f"No se creó el timer: {e}"
        return f"Listo: {timer.label}, de {format_duration(timer.duration_s)}."

    @function_tool
    async def get_timers(self) -> str:
        """Dice cuánto le falta a cada timer activo. Úsala para "¿cuánto le falta?" o "¿qué timers hay?"."""
        return describe_timers(self._timers)

    @function_tool
    async def cancel_timer(self, name: str | None = None, cancel_all: bool = False) -> str:
        """Cancela un timer por nombre, o todos. Si hay varios y no queda claro cuál, el resultado lo dice: pregunta.

        Args:
            name: Nombre del timer a cancelar ("la pasta"). Omítelo si solo hay uno.
            cancel_all: True solo si el usuario pidió cancelar todos.
        """
        try:
            cancelled = self._timers.cancel(name, cancel_all=cancel_all)
        except TimerError as e:
            return f"No se canceló nada: {e}"
        labels = ", ".join(t.label for t in cancelled)
        return f"Cancelado: {labels}."

    @function_tool
    async def stop_alarm(self) -> str:
        """Para el aviso de un timer que ya terminó. Úsala cuando digan "ya", "Tessia, ya", "apágalo" o "gracias"
        mientras suena un aviso."""
        stopped = self._alarms.stop()
        self._cancel_alarm_speech()
        if not stopped:
            return "No había ningún aviso sonando."
        return "Aviso detenido."
