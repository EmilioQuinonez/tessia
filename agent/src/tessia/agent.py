"""El agente Tessia: personalidad + herramientas internas (ADR-07).

Las herramientas regresan texto para el LLM; él decide cómo decírselo al usuario.
Nombres de herramientas en inglés y descripciones en español (plan de calidad §3.1).

Avisos de timers (RF-15):
- Al terminar un timer suenan un sonido y "Se acabó el timer de…", cada 10 s hasta 1 min o hasta que lo paren.
- Si el usuario habla mientras suena, Haiku recibe una nota de que hay un aviso sonando (para que entienda "páralo").
  Si preguntó otra cosa, Tessia contesta y al terminar dice "Por cierto, se acabó el timer de…" (lo dice el código,
  no el LLM, para que siempre pase). Las repeticiones siguen 10 s después.
- `stop_alarm` y también `cancel_timer` paran el aviso: así no importa cuál herramienta elija Haiku.

Bienvenida (RF-41): si la frase completa es solo un saludo («hola», «oye, Tessia»), `on_greeting` pone una
bienvenida grabada y el turno se corta con `StopResponse`: Haiku no responde.

Respuesta vacía: si Haiku no genera ni texto ni herramientas (p. ej. el thinking se acabó `max_tokens`),
Tessia dice «Perdón, me perdí. ¿Me lo repites?» en lugar de quedarse callada. No aplica después de una
herramienta, donde no decir nada puede ser correcto.

Despedida (RF-40): «nada», «ya nada» o «eso es todo» solos se detectan sin LLM, como los saludos.
Con frases más largas decide Haiku: `end_conversation` no regresa nada, así que Haiku no genera otra respuesta;
la despedida grabada y el volver a dormir los hace quien pasa `on_goodbye` (el WakeController).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterable, AsyncIterator, Callable

from livekit.agents import Agent, ModelSettings, StopResponse, function_tool, llm
from livekit.agents.voice import SpeechHandle
from livekit.agents.voice.events import AgentStateChangedEvent

from tessia.phrases import is_farewell, is_greeting
from tessia.prompts import INSTRUCTIONS
from tessia.sounds import SENT_SOUND, TIMER_CHIME, play
from tessia.tools.clock import Clock
from tessia.tools.timers import (
    AlarmManager,
    TimerError,
    TimerManager,
    describe_timers,
    format_duration,
)
from tessia.tools.weather import Weather, WeatherError

logger = logging.getLogger(__name__)

# Cada cuánto se revisan los timers: el aviso suena ≤ 1 s después del vencimiento (RF-15)
TIMER_CHECK_INTERVAL_S = 0.25

# Nota para Haiku cuando el usuario habla mientras suena un aviso (solo para ese turno; no queda en el historial)
ALARM_NOTE = (
    "Nota interna: en este momento está sonando el aviso de que terminó {timers}. "
    "Si el usuario quiere pararlo (por ejemplo «ya», «páralo», «detenlo», «apágalo», «cállate»), usa stop_alarm. "
    "Si pregunta o pide otra cosa, respóndele normal y no menciones el aviso: "
    "se lo recordarás automáticamente al terminar."
)


EMPTY_REPLY_FALLBACK = "Perdón, me perdí. ¿Me lo repites?"


async def fallback_if_empty(
    chunks: AsyncIterable[llm.ChatChunk | str], fallback: str
) -> AsyncIterator[llm.ChatChunk | str]:
    """Pasa la respuesta del LLM tal cual; si terminó sin texto ni herramientas, agrega `fallback`."""
    produced = False
    async for chunk in chunks:
        if isinstance(chunk, str):
            produced = produced or bool(chunk.strip())
        elif chunk.delta is not None:
            produced = produced or bool((chunk.delta.content or "").strip()) or bool(chunk.delta.tool_calls)
        yield chunk
    if not produced:
        logger.warning("El LLM no generó texto ni herramientas: respuesta de respaldo")
        yield fallback


def _after_tool_output(chat_ctx: llm.ChatContext) -> bool:
    return bool(chat_ctx.items) and chat_ctx.items[-1].type == "function_call_output"


class Tessia(Agent):
    def __init__(
        self,
        clock: Clock,
        weather: Weather,
        timers: TimerManager | None = None,
        alarms: AlarmManager | None = None,
        on_goodbye: Callable[[], None] | None = None,
        on_greeting: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(instructions=INSTRUCTIONS)
        self._on_goodbye = on_goodbye
        self._on_greeting = on_greeting
        self._clock = clock
        self._weather = weather
        self._timers = timers or TimerManager()
        self._alarms = alarms or AlarmManager()
        self._watcher: asyncio.Task[None] | None = None
        # Voces de avisos encoladas en LiveKit que quizá no han sonado; se cancelan al parar el aviso
        self._alarm_speech: list[SpeechHandle] = []
        # El usuario habló mientras sonaba un aviso: al terminar la respuesta toca el "por cierto"
        self._reminder_pending = False

    # --- Ciclo de vida -----------------------------------------------------------

    async def on_enter(self) -> None:
        self.session.on("agent_state_changed", self._on_agent_state)
        self._watcher = asyncio.create_task(self._watch_timers(), name="tessia-timers")

    async def on_exit(self) -> None:
        self.session.off("agent_state_changed", self._on_agent_state)
        if self._watcher:
            self._watcher.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._watcher

    @property
    def alarm_ringing(self) -> bool:
        return self._alarms.ringing

    async def on_user_turn_completed(self, turn_ctx: llm.ChatContext, new_message: llm.ChatMessage) -> None:
        # Frases que no necesitan LLM. Con un aviso sonando, Haiku decide (puede ser "ya", "páralo").
        text = new_message.text_content or ""
        if not self._alarms.ringing:
            # Solo saludó: bienvenida grabada (RF-41)
            if self._on_greeting and is_greeting(text):
                logger.info("Solo un saludo: bienvenida grabada, sin LLM")
                self._on_greeting()
                raise StopResponse()
            # Solo cerró («nada», «ya nada»): despedida grabada y a dormir (RF-40)
            if self._on_goodbye and is_farewell(text):
                logger.info("Solo una despedida: despedida grabada, sin LLM")
                self._on_goodbye()
                raise StopResponse()
        # Indicador de "frase enviada": Tessia ya tiene tu frase y está pensando la respuesta
        self.session.say("", audio=play(SENT_SOUND), add_to_chat_ctx=False)
        if self._alarms.ringing:
            turn_ctx.add_message(role="system", content=ALARM_NOTE.format(timers=self._alarms.describe_ringing()))
            self._reminder_pending = True

    def llm_node(self, chat_ctx: llm.ChatContext, tools: list[llm.Tool], model_settings: ModelSettings):
        stream = Agent.default.llm_node(self, chat_ctx, tools, model_settings)
        if _after_tool_output(chat_ctx):
            return stream
        return fallback_if_empty(stream, EMPTY_REPLY_FALLBACK)

    def _on_agent_state(self, ev: AgentStateChangedEvent) -> None:
        # Tessia terminó de responder: si el usuario habló durante un aviso, toca el "por cierto"
        if ev.old_state == "speaking" and ev.new_state == "listening" and self._reminder_pending:
            self._remind()

    # --- Avisos ----------------------------------------------------------------------

    async def _watch_timers(self) -> None:
        while True:
            await asyncio.sleep(TIMER_CHECK_INTERVAL_S)
            try:
                self._alarms.start(self._timers.pop_expired())
                # Mientras espera el "por cierto", las repeticiones normales no suenan
                if self._alarms.ringing and not self._reminder_pending and not self._busy():
                    for alarm in self._alarms.due():
                        self._announce(alarm.message, first=alarm.times_announced == 1)
            except Exception:
                logger.exception("Error al revisar los timers")

    def _busy(self) -> bool:
        """¿Hay que esperar para avisar? Así los avisos no se amontonan en la cola de LiveKit.

        Se espera si el aviso anterior no ha terminado de sonar, si el usuario está hablando
        o si Tessia está pensando una respuesta. El aviso no se pierde: suena en cuanto se libera (RN-06).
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

    def _remind(self) -> None:
        """ "Por cierto, se acabó el timer de…", sin sonido, justo después de la respuesta de Tessia."""
        if self.session.user_state == "speaking":
            return  # el usuario volvió a hablar; se recuerda al terminar la siguiente respuesta
        self._reminder_pending = False
        if not self._alarms.ringing:
            return  # lo pararon en este turno
        message = f"Por cierto, se acabó {self._alarms.describe_ringing()}."
        logger.info("Recordatorio de aviso: %s", message)
        self._alarm_speech.append(self.session.say(message, add_to_chat_ctx=False))
        self._alarms.postpone()

    def _stop_alarm(self) -> str | None:
        """Para el aviso y cancela lo que ya estaba encolado. Regresa qué se paró, o None si no sonaba nada."""
        ringing = self._alarms.describe_ringing()
        self._alarms.stop()
        self._reminder_pending = False
        for handle in self._alarm_speech:
            if not handle.done():
                handle.interrupt(force=True)
        self._alarm_speech.clear()
        return ringing or None

    def _still_running(self) -> str:
        timers = self._timers.active()
        if not timers:
            return ""
        return " Siguen corriendo: " + ", ".join(t.label for t in timers) + "."

    def _targets_alarm(self, name: str | None) -> bool:
        """¿"Cancela/detén (nombre)" se refiere al aviso que suena y no a un timer que sigue corriendo?"""
        if name is None:
            return True
        if any(t.matches(name) for t in self._alarms.ringing_timers()):
            return True
        return not self._timers.find(name)

    # --- Herramientas --------------------------------------------------------------

    @function_tool
    async def get_current_datetime(self) -> str:
        """Da la fecha y la hora actuales en la casa. Úsala siempre que pregunten la hora, el día o la fecha."""
        return self._clock.describe_now()

    @function_tool
    async def get_weather(self, place: str | None = None) -> str:
        """Da el clima actual, lo que queda de hoy y el pronóstico de 7 días, con probabilidad de lluvia. Úsala para
        cualquier pregunta del clima, también «¿llevo paraguas?» o «¿va a hacer frío?».

        Args:
            place: Solo si mencionan un lugar; si no, omítelo y se usa el de la casa. Siempre la ciudad con su estado o
                país completos, sin abreviaturas («La Paz, Baja California Sur»; «CDMX» es «Ciudad de México, México»).
                Si hay duda, la de México.
        """
        try:
            return await self._weather.report(place)
        except WeatherError as e:
            return f"No hay datos del clima: {e}"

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
        """Dice cuánto le falta a cada timer activo y si está sonando el aviso de alguno que ya terminó.
        Úsala para "¿cuánto le falta?" o "¿qué timers hay?"."""
        status = describe_timers(self._timers)
        if self._alarms.ringing:
            return f"Está sonando el aviso de que terminó {self._alarms.describe_ringing()}. {status}"
        return status

    @function_tool
    async def cancel_timer(self, name: str | None = None, cancel_all: bool = False) -> str:
        """Cancela un timer por nombre, o todos. Si está sonando un aviso, también lo para.
        Si hay varios timers y no queda claro cuál, el resultado lo dice: pregunta.

        Args:
            name: Nombre del timer a cancelar ("la pasta"). Omítelo si solo hay uno.
            cancel_all: True solo si el usuario pidió cancelar todos.
        """
        if self._alarms.ringing and (cancel_all or self._targets_alarm(name)):
            stopped = self._stop_alarm()
            result = f"Aviso detenido: {stopped}."
            if cancel_all and self._timers.active():
                cancelled = self._timers.cancel(cancel_all=True)
                return f"{result} También se cancelaron: {', '.join(t.label for t in cancelled)}."
            return result + self._still_running()

        try:
            cancelled = self._timers.cancel(name, cancel_all=cancel_all)
        except TimerError as e:
            return f"No se canceló nada: {e}"
        return f"Cancelado: {', '.join(t.label for t in cancelled)}."

    @function_tool
    async def stop_alarm(self) -> str:
        """Para el aviso de un timer que ya terminó. Úsala cuando digan "ya", "páralo", "detenlo", "apágalo"
        o "cállate" mientras suena un aviso."""
        stopped = self._stop_alarm()
        if stopped is None:
            return "No había ningún aviso sonando."
        return f"Aviso detenido: {stopped}." + self._still_running()

    @function_tool
    async def end_conversation(self) -> None:
        """El usuario se despide o dice que ya terminó: «gracias, eso es todo», «nada», «ya nada», «nos vemos», «adiós»,
        «bye». Llámala sin escribir nada antes ni después: Tessia se despide con una frase grabada y deja de escuchar.
        No la uses si en la misma frase pide algo más; primero atiende lo que pidió."""
        logger.info("El usuario se despidió")
        if self._on_goodbye is not None:
            self._on_goodbye()
