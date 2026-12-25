"""Configuración de Tessia: lee el `.env` de la raíz del repo y valida qué proveedores usar."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import tzinfo
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import dotenv_values

# agent/src/tessia/config.py → parents[3] es la raíz del repo
REPO_ROOT = Path(__file__).resolve().parents[3]

TtsProvider = Literal["kokoro", "elevenlabs"]
TTS_PROVIDERS: tuple[TtsProvider, ...] = ("kokoro", "elevenlabs")

SttProvider = Literal["whisper", "scribe"]
STT_PROVIDERS: tuple[SttProvider, ...] = ("whisper", "scribe")

LlmThinking = Literal["adaptive", "disabled"]
LLM_THINKING_MODES: tuple[LlmThinking, ...] = ("adaptive", "disabled")

DEFAULT_LLM_MODEL = "claude-haiku-5-5"
DEFAULT_ELEVENLABS_VOICE_ID = "EXAVITQu4vr4xnSDxMaL"
STT_MODEL = "mlx-community/whisper-large-v3-turbo"
# ElevenLabs Scribe en tiempo real (experimento 04, rama experiment/scribeStt); cobra $0.22 USD/h, incluido el silencio
STT_MODEL_SCRIBE = "scribe_v3_live"
TTS_MODEL_ELEVENLABS = "eleven_v4_turbo"
KOKORO_VOICE = "ef_dora"

# Wake word "Oye Tessia": es `oye_tessia_r4b_2` del experimento 02 (§12). Vive en el repo con licencia CC BY-NC-SA 4.0
# (assets/LICENSE-wakeword_tessia.md); los modelos base de openWakeWord los descarga `tessia-setup`.
WAKE_WORD_MODEL_PATH = Path(__file__).resolve().parent / "assets" / "wakeword_tessia.onnx"
WAKE_WORD_FEATURES_DIR = REPO_ROOT / "models" / "openwakeword"
WAKE_WORD_THRESHOLD = 0.7  # de 0.5 a 0.7 la detección no cambia y los falsos despertares bajan de 3.1 a 0.8 por 10 h

# Silencio mínimo del VAD antes de cerrar el turno (ADR-13)
VAD_MIN_SILENCE_S = 0.55

# Palabras que Whisper suele escribir mal; se le pasan como contexto
STT_VOCABULARY_PROMPT = "Tessia, Apple Music, HomePod, AirPlay, Wi-Fi, timer."


class ConfigError(ValueError):
    """La configuración del `.env` no es válida."""


@dataclass(frozen=True)
class Settings:
    anthropic_api_key: str
    stt_provider: SttProvider
    tts_provider: TtsProvider
    elevenlabs_api_key: str | None
    elevenlabs_voice_id: str
    llm_model: str
    llm_thinking: LlmThinking
    llm_cache: bool
    dev_log: bool
    data_dir: Path
    timezone: tzinfo | None  # None = la zona del sistema
    location: str | None  # "Ciudad, Estado" de la casa; None = Tessia pregunta la ciudad (RI-04)

    @property
    def metrics_dir(self) -> Path:
        return self.data_dir / "metrics"

    @property
    def dev_log_dir(self) -> Path:
        return self.data_dir / "dev_logs"


def _flag(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "si", "sí"}


def _flag_on_by_default(value: str | None) -> bool:
    """Activado salvo que digan explícitamente que no (vacío cuenta como sí)."""
    return (value or "").strip().lower() not in {"0", "false", "no"}


def load_settings(env: Mapping[str, str | None] | None = None) -> Settings:
    """Construye la configuración.

    Sin `env`, combina el `.env` de la raíz con las variables del sistema (estas ganan).
    Falla con un mensaje claro si falta algo, en lugar de fallar a media conversación.
    """
    if env is None:
        env = {**dotenv_values(REPO_ROOT / ".env"), **os.environ}

    anthropic_key = (env.get("ANTHROPIC_API_KEY") or "").strip()
    if not anthropic_key:
        raise ConfigError("Falta ANTHROPIC_API_KEY en el .env de la raíz.")

    stt_provider = (env.get("STT_PROVIDER") or "whisper").strip().lower()
    if stt_provider not in STT_PROVIDERS:
        raise ConfigError(f"STT_PROVIDER inválido: {stt_provider!r}. Opciones: {', '.join(STT_PROVIDERS)}.")

    tts_provider = (env.get("TTS_PROVIDER") or "kokoro").strip().lower()
    if tts_provider not in TTS_PROVIDERS:
        raise ConfigError(f"TTS_PROVIDER inválido: {tts_provider!r}. Opciones: {', '.join(TTS_PROVIDERS)}.")

    elevenlabs_key = (env.get("ELEVENLABS_API_KEY") or "").strip() or None
    # RN-07: un servicio de pago solo se usa si está configurado explícitamente
    if tts_provider == "elevenlabs" and not elevenlabs_key:
        raise ConfigError("TTS_PROVIDER=elevenlabs necesita ELEVENLABS_API_KEY.")
    if stt_provider == "scribe" and not elevenlabs_key:
        raise ConfigError("STT_PROVIDER=scribe necesita ELEVENLABS_API_KEY.")

    llm_thinking = (env.get("LLM_THINKING") or "adaptive").strip().lower()
    if llm_thinking not in LLM_THINKING_MODES:
        raise ConfigError(f"LLM_THINKING inválido: {llm_thinking!r}. Opciones: {', '.join(LLM_THINKING_MODES)}.")

    tz_name = (env.get("TESSIA_TIMEZONE") or "").strip()
    try:
        timezone = ZoneInfo(tz_name) if tz_name else None
    except (ZoneInfoNotFoundError, ValueError) as e:
        raise ConfigError(f"TESSIA_TIMEZONE inválida: {tz_name!r}. Ejemplo: America/Mexico_City.") from e

    return Settings(
        anthropic_api_key=anthropic_key,
        stt_provider=stt_provider,  # type: ignore[arg-type]  # validado arriba
        tts_provider=tts_provider,  # type: ignore[arg-type]  # validado arriba
        elevenlabs_api_key=elevenlabs_key,
        elevenlabs_voice_id=(env.get("ELEVENLABS_VOICE_ID") or "").strip() or DEFAULT_ELEVENLABS_VOICE_ID,
        llm_model=(env.get("LLM_MODEL") or "").strip() or DEFAULT_LLM_MODEL,
        llm_thinking=llm_thinking,  # type: ignore[arg-type]  # validado arriba
        llm_cache=_flag_on_by_default(env.get("LLM_CACHE")),
        dev_log=_flag(env.get("TESSIA_DEV_LOG")),
        data_dir=Path(env.get("TESSIA_DATA_DIR") or REPO_ROOT / "data"),
        timezone=timezone,
        location=(env.get("TESSIA_LOCATION") or "").strip() or None,
    )
