"""Punto de entrada del agente de voz.

Uso (desde `agent/`):
    uv run tessia download-files   # una vez: modelos del detector de turnos y de Silero
    uv run tessia console          # conversar con el micrófono y las bocinas de la Mac
"""

from __future__ import annotations

import os

from tessia.config import REPO_ROOT

# Los modelos de Hugging Face (Whisper, Kokoro, detector de turnos) se guardan en models/, ignorado en git
os.environ.setdefault("HF_HOME", str(REPO_ROOT / "models" / "huggingface"))

import asyncio  # noqa: E402
import logging  # noqa: E402

from livekit.agents import (  # noqa: E402
    AgentServer,
    AgentSession,
    JobContext,
    JobProcess,
    MetricsCollectedEvent,
    cli,
)
from livekit.plugins import silero  # noqa: E402

# El detector de turnos debe importarse en el hilo principal
from livekit.plugins.turn_detector.multilingual import MultilingualModel  # noqa: E402

from tessia import providers  # noqa: E402
from tessia.agent import Tessia  # noqa: E402
from tessia.config import (  # noqa: E402
    VAD_MIN_SILENCE_S,
    WAKE_WORD_FEATURES_DIR,
    WAKE_WORD_MODEL_PATH,
    WAKE_WORD_THRESHOLD,
    load_settings,
)
from tessia.metrics import DevLog, MetricsRecorder  # noqa: E402
from tessia.tools.clock import Clock  # noqa: E402
from tessia.tools.weather import HomeLocation, OpenMeteo, Weather, build_client  # noqa: E402
from tessia.wake_controller import WakeController  # noqa: E402
from tessia.wake_word import WakeWordDetector, load_model  # noqa: E402

logger = logging.getLogger("tessia")


def prewarm(proc: JobProcess) -> None:
    """Carga los modelos locales una vez, antes de la primera conversación."""
    settings = load_settings()
    proc.userdata["settings"] = settings
    proc.userdata["vad"] = silero.VAD.load(min_silence_duration=VAD_MIN_SILENCE_S)
    proc.userdata["stt"] = providers.build_stt(settings)
    proc.userdata["tts"] = providers.build_tts(settings)
    proc.userdata["wake_detector"] = WakeWordDetector(
        load_model(WAKE_WORD_MODEL_PATH, WAKE_WORD_FEATURES_DIR), threshold=WAKE_WORD_THRESHOLD
    )


server = AgentServer(setup_fnc=prewarm)


@server.rtc_session()
async def entrypoint(ctx: JobContext) -> None:
    settings = ctx.proc.userdata["settings"]
    stt_engine = ctx.proc.userdata["stt"]
    tts_engine = ctx.proc.userdata["tts"]

    recorder = MetricsRecorder(
        settings.metrics_dir,
        stt_provider=stt_engine.provider,
        tts_provider=settings.tts_provider,
        vad_silence_s=VAD_MIN_SILENCE_S,
    )
    dev_log = DevLog(settings.dev_log_dir) if settings.dev_log else None

    session = AgentSession(
        vad=ctx.proc.userdata["vad"],
        stt=stt_engine,
        llm=providers.build_llm(settings),
        tts=tts_engine,
        turn_handling={
            "turn_detection": MultilingualModel(),
            "preemptive_generation": {"enabled": True},
        },
    )

    @session.on("user_state_changed")
    def _on_user_state(ev) -> None:
        if ev.new_state == "speaking":
            recorder.user_started_speaking()
        elif ev.old_state == "speaking" and ev.new_state == "listening":
            recorder.user_stopped_speaking()

    @session.on("speech_created")
    def _on_speech_created(ev) -> None:
        recorder.speech_created(ev.speech_handle.id, is_reply=ev.source == "generate_reply")

    @session.on("agent_state_changed")
    def _on_agent_state(ev) -> None:
        if ev.new_state == "speaking":
            speech = session.current_speech
            recorder.agent_started_speaking(speech.id if speech else None)
        elif ev.old_state == "speaking":
            recorder.agent_stopped_speaking()

    @session.on("metrics_collected")
    def _on_metrics(ev: MetricsCollectedEvent) -> None:
        recorder.add(ev.metrics)

    @session.on("function_tools_executed")
    def _on_tools(ev) -> None:
        for call in ev.function_calls:
            recorder.tool_called(call.name)

    @session.on("conversation_item_added")
    def _on_item(ev) -> None:
        item = ev.item
        role = getattr(item, "role", None)
        text = getattr(item, "text_content", None)
        if dev_log is not None and role in ("user", "assistant") and text:
            dev_log.write(role, text)

    weather_client = build_client()
    open_meteo = OpenMeteo(weather_client)
    weather = Weather(open_meteo, HomeLocation(settings.location, open_meteo))

    tessia = Tessia(
        clock=Clock(settings.timezone),
        weather=weather,
        on_goodbye=lambda: wake.say_goodbye(),
        on_greeting=lambda: wake.greet(),
    )
    wake = WakeController(
        session,
        ctx.proc.userdata["wake_detector"],
        data_dir=settings.data_dir,
        alarm_ringing=lambda: tessia.alarm_ringing,
        on_wake_sound=recorder.wake_sound_played,
        on_interrupt=recorder.reply_interrupted,
    )

    async def _on_shutdown() -> None:
        recorder.flush()
        weather_warm_up.cancel()
        await weather_client.aclose()
        await wake.aclose()

    # En segundo plano: Tessia no espera a internet para arrancar
    weather_warm_up = asyncio.create_task(weather.warm_up(), name="tessia-weather-warm-up")
    ctx.add_shutdown_callback(_on_shutdown)

    await session.start(agent=tessia, room=ctx.room)
    wake.attach()
    logger.info("Tessia lista (voz: %s)", settings.tts_provider)


def run() -> None:
    cli.run_app(server)


if __name__ == "__main__":
    run()
