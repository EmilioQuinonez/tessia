"""Aviso sin internet (RF-27): revisar la conexión y reproducir un audio pregrabado.

El audio se genera una vez con ElevenLabs (`uv run tessia-setup`) y vive en `data/sounds/`, fuera de git:
el plan gratuito de ElevenLabs exige atribución y no permite uso comercial, y el repo es Apache 2.0.
Si el archivo no existe, Tessia dice el mismo texto con la TTS local.
"""

from __future__ import annotations

import socket
import wave
from pathlib import Path

import numpy as np
from livekit import rtc

from tessia.sounds import to_frames

OFFLINE_TEXT = "Lo siento, no tengo conexión a internet. Revisa el wifi y vuelve a intentarlo."
OFFLINE_AUDIO_FILE = "sin_internet.wav"

# Servicio que Tessia necesita para pensar; si no responde, no tiene caso escuchar
CONNECTIVITY_HOST = "api.anthropic.com"
CONNECTIVITY_PORT = 443
CONNECTIVITY_TIMEOUT_S = 1.5


def offline_audio_path(data_dir: Path) -> Path:
    return data_dir / "sounds" / OFFLINE_AUDIO_FILE


def has_internet(
    host: str = CONNECTIVITY_HOST, port: int = CONNECTIVITY_PORT, timeout: float = CONNECTIVITY_TIMEOUT_S
) -> bool:
    """¿Se puede abrir una conexión con el LLM? Bloquea hasta `timeout`: llamarla en un hilo aparte."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def write_wav(path: Path, pcm16: bytes, sample_rate: int) -> None:
    """Guarda PCM de 16 bits mono como WAV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sample_rate)
        f.writeframes(pcm16)


def load_wav_frames(path: Path) -> list[rtc.AudioFrame] | None:
    """Lee un WAV mono de 16 bits como frames de LiveKit; None si no existe."""
    if not path.exists():
        return None
    with wave.open(str(path), "rb") as f:
        if f.getnchannels() != 1 or f.getsampwidth() != 2:
            raise ValueError(f"{path} debe ser WAV mono de 16 bits")
        sample_rate = f.getframerate()
        pcm = np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16)
    audio = pcm.astype(np.float32) / 32767
    return to_frames(audio, sample_rate=sample_rate)
