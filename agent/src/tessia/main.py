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

import logging  # noqa: E402

from livekit.agents import (  # noqa: E402
    Agent,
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
from tessia.config import VAD_MIN_SILENCE_S, load_settings  # noqa: E402
from tessia.metrics import DevLog, MetricsRecorder  # noqa: E402
from tessia.prompts import INSTRUCTIONS  # noqa: E402

logger = logging.getLogger("tessia")


class Tessia(Agent):
    def __init__(self) -> None:
        super().__init__(instructions=INSTRUCTIONS)


def prewarm(proc: JobProcess) -> None:
    """Carga los modelos locales una vez, antes de la primera conversación."""
    settings = load_settings()
    proc.userdata["settings"] = settings
    proc.userdata["vad"] = silero.VAD.load(min_silence_duration=VAD_MIN_SILENCE_S)
    proc.userdata["stt"] = providers.build_stt()
    proc.userdata["tts"] = providers.build_tts(settings)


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

    @session.on("agent_state_changed")
    def _on_agent_state(ev) -> None:
        if ev.new_state == "speaking":
            recorder.agent_started_speaking()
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

    async def _on_shutdown() -> None:
        recorder.flush()

    ctx.add_shutdown_callback(_on_shutdown)

    await session.start(agent=Tessia(), room=ctx.room)
    logger.info("Tessia lista (voz: %s)", settings.tts_provider)


def run() -> None:
    cli.run_app(server)


if __name__ == "__main__":
    run()
