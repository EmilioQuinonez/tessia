"""Creación de STT, LLM y TTS según la configuración (ADR-04, ADR-05, RNF-11).

Los imports van al inicio del módulo (plan de calidad §3.1): LiveKit exige registrar sus plugins
en el hilo principal, y las funciones `build_*` corren en el hilo del proceso del agente.
Los modelos (Whisper, Kokoro) se cargan hasta que se crean los adaptadores.
"""

from __future__ import annotations

from livekit.agents import llm, stt, tts
from livekit.plugins import elevenlabs, fishaudio

from tessia.config import (
    KOKORO_VOICE,
    STT_MODEL,
    STT_VOCABULARY_PROMPT,
    TTS_MODEL_ELEVENLABS,
    TTS_MODEL_FISH,
    Settings,
)
from tessia.providers.haiku_llm import HaikuLLM
from tessia.providers.kokoro_tts import KokoroTTS
from tessia.providers.mlx_whisper_stt import MlxWhisperSTT


def build_stt() -> stt.STT:
    return MlxWhisperSTT(STT_MODEL, STT_VOCABULARY_PROMPT)


def build_llm(settings: Settings) -> llm.LLM:
    return HaikuLLM(
        model=settings.llm_model,
        api_key=settings.anthropic_api_key,
        thinking=settings.llm_thinking,
        cache=settings.llm_cache,
    )


def build_tts(settings: Settings) -> tts.TTS:
    """Kokoro solo, o ElevenLabs/Fish con Kokoro de respaldo si la nube falla."""
    kokoro = KokoroTTS(voice=KOKORO_VOICE)
    if settings.tts_provider == "kokoro":
        return kokoro

    if settings.tts_provider == "fish":
        # Velocidad por defecto de Fish; latencia "low" (con "balanced" el primer audio tardó ~1.06 s, 2026-12-19)
        cloud: tts.TTS = fishaudio.TTS(
            api_key=settings.fish_api_key,
            model=TTS_MODEL_FISH,
            voice_id=settings.fish_voice_id,
            language="es-MX",
            latency_mode="low",
        )
    else:
        cloud = elevenlabs.TTS(
            voice_id=settings.elevenlabs_voice_id,
            model=TTS_MODEL_ELEVENLABS,
            language="es",
            api_key=settings.elevenlabs_api_key,
        )
    return tts.FallbackAdapter([cloud, kokoro])
