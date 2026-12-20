"""Creación de STT, LLM y TTS según la configuración (ADR-04, ADR-05, RNF-11).

Los imports van al inicio del módulo (plan de calidad §3.1): LiveKit exige registrar sus plugins
en el hilo principal, y las funciones `build_*` corren en el hilo del proceso del agente.
Los modelos (Whisper, Kokoro) se cargan hasta que se crean los adaptadores.
"""

from __future__ import annotations

from livekit.agents import llm, stt, tts
from livekit.plugins import elevenlabs

from tessia.config import (
    KOKORO_VOICE,
    STT_MODEL,
    STT_MODEL_SCRIBE,
    STT_VOCABULARY_PROMPT,
    TTS_MODEL_ELEVENLABS,
    Settings,
)
from tessia.providers.haiku_llm import HaikuLLM
from tessia.providers.kokoro_tts import KokoroTTS
from tessia.providers.mlx_whisper_stt import MlxWhisperSTT
from tessia.providers.scribe_stt import SilenceSkippingScribeSTT


def build_stt(settings: Settings) -> stt.STT:
    """mlx-whisper (local) o Scribe en tiempo real (nube, experimento 04)."""
    if settings.stt_provider == "scribe":
        # Commit manual: el turno lo cierran el VAD y el detector de turnos de siempre.
        # El silencio del wake word no se manda, para que no se cobre.
        return SilenceSkippingScribeSTT(
            model=STT_MODEL_SCRIBE,
            language_code="es",
            tag_audio_events=False,
            api_key=settings.elevenlabs_api_key,
        )
    return MlxWhisperSTT(STT_MODEL, STT_VOCABULARY_PROMPT)


def build_llm(settings: Settings) -> llm.LLM:
    return HaikuLLM(
        model=settings.llm_model,
        api_key=settings.anthropic_api_key,
        thinking=settings.llm_thinking,
        cache=settings.llm_cache,
    )


def build_tts(settings: Settings) -> tts.TTS:
    """Kokoro solo, o ElevenLabs con Kokoro de respaldo si ElevenLabs falla."""
    kokoro = KokoroTTS(voice=KOKORO_VOICE)
    if settings.tts_provider == "kokoro":
        return kokoro

    eleven = elevenlabs.TTS(
        voice_id=settings.elevenlabs_voice_id,
        model=TTS_MODEL_ELEVENLABS,
        language="es",
        api_key=settings.elevenlabs_api_key,
    )
    return tts.FallbackAdapter([eleven, kokoro])
