"""Sonidos cortos generados con numpy (sin archivos de audio en el repo)."""

from __future__ import annotations

from collections.abc import AsyncIterator

import numpy as np
from livekit import rtc

SAMPLE_RATE = 24_000
FRAME_MS = 20


def tone_sequence(frequencies_hz: list[float], note_s: float = 0.18, volume: float = 0.35) -> np.ndarray:
    """Notas seguidas con entrada y salida suaves (sin clics). Regresa float32 en [-1, 1]."""
    samples = int(SAMPLE_RATE * note_s)
    t = np.arange(samples, dtype=np.float32) / SAMPLE_RATE
    fade = min(samples // 4, int(SAMPLE_RATE * 0.02))
    envelope = np.ones(samples, dtype=np.float32)
    envelope[:fade] = np.linspace(0, 1, fade, dtype=np.float32)
    envelope[-fade:] = np.linspace(1, 0, fade, dtype=np.float32)
    notes = [volume * envelope * np.sin(2 * np.pi * f * t) for f in frequencies_hz]
    return np.concatenate(notes).astype(np.float32)


def to_frames(audio: np.ndarray) -> list[rtc.AudioFrame]:
    """Parte el audio en frames de 20 ms de PCM 16 bits mono, lo que reproduce LiveKit."""
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
    per_frame = SAMPLE_RATE * FRAME_MS // 1000
    frames = []
    for start in range(0, len(pcm), per_frame):
        chunk = pcm[start : start + per_frame]
        if len(chunk) < per_frame:
            chunk = np.pad(chunk, (0, per_frame - len(chunk)))
        frames.append(rtc.AudioFrame(chunk.tobytes(), SAMPLE_RATE, 1, per_frame))
    return frames


# Aviso de timer: tres notas ascendentes (do, mi, sol)
TIMER_CHIME = to_frames(tone_sequence([523.25, 659.25, 783.99]))


async def play(frames: list[rtc.AudioFrame]) -> AsyncIterator[rtc.AudioFrame]:
    """Iterador asíncrono para `session.say(audio=...)`."""
    for frame in frames:
        yield frame
