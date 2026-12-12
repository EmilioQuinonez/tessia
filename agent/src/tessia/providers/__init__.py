"""Creación de STT, LLM y TTS según la configuración (ADR-04, ADR-05, RNF-11).

Los imports pesados (mlx, torch) van dentro de las funciones para que importar `tessia` sea rápido
y para que los tests no carguen modelos.
"""

from __future__ import annotations

from livekit.agents import llm, stt, tts

from tessia.config import (
    KOKORO_VOICE,
    STT_MODEL,
    STT_VOCABULARY_PROMPT,
    TTS_MODEL_ELEVENLABS,
    Settings,
)


def build_stt() -> stt.STT:
    from tessia.providers.mlx_whisper_stt import MlxWhisperSTT

    return MlxWhisperSTT(STT_MODEL, STT_VOCABULARY_PROMPT)


def build_llm(settings: Settings) -> llm.LLM:
    from tessia.providers.haiku_llm import HaikuLLM

    return HaikuLLM(model=settings.llm_model, api_key=settings.anthropic_api_key)


def build_tts(settings: Settings) -> tts.TTS:
    """Kokoro solo, o ElevenLabs con Kokoro de respaldo si ElevenLabs falla."""
    from tessia.providers.kokoro_tts import KokoroTTS

    kokoro = KokoroTTS(voice=KOKORO_VOICE)
    if settings.tts_provider == "kokoro":
        return kokoro

    from livekit.plugins import elevenlabs

    eleven = elevenlabs.TTS(
        voice_id=settings.elevenlabs_voice_id,
        model=TTS_MODEL_ELEVENLABS,
        language="es",
        api_key=settings.elevenlabs_api_key,
    )
    return tts.FallbackAdapter([eleven, kokoro])
