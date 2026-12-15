"""Sonidos cortos generados con numpy (sin archivos de audio en el repo).

Timbre tipo marimba, elegido por Emilio entre tres opciones: cada nota es un golpe suave que se apaga solo
(fundamental + un parcial de madera muy breve), las notas se encadenan, se filtra el brillo agudo y se agrega
un eco corto. Así no suenan a tono de prueba de una senoidal plana.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import numpy as np
from livekit import rtc
from scipy.signal import lfilter

SAMPLE_RATE = 24_000
FRAME_MS = 20

# Parciales de marimba: (múltiplo de la frecuencia, volumen, qué tan rápido se apaga respecto a la fundamental)
MARIMBA_PARTIALS = ((1.0, 1.0, 1.0), (4.0, 0.12, 0.15))
LOWPASS_HZ = 2200  # quita el brillo que hace que chirríe
REVERB_MIX = 0.15
ATTACK_S = 0.008
TAIL_S = 0.35  # espacio al final para que el eco se apague
FADE_OUT_S = 0.05
SILENCE_LEVEL = 0.01  # -40 dB respecto al pico: de ahí en adelante ya no se oye


def _marimba_note(freq_hz: float, decay_s: float) -> np.ndarray:
    t = np.arange(int(SAMPLE_RATE * decay_s * 5)) / SAMPLE_RATE
    note = sum(
        volume * np.exp(-t / (decay_s * decay)) * np.sin(2 * np.pi * freq_hz * ratio * t)
        for ratio, volume, decay in MARIMBA_PARTIALS
    )
    attack = int(SAMPLE_RATE * ATTACK_S)
    note[:attack] *= np.sin(np.linspace(0, np.pi / 2, attack)) ** 2  # entrada suave, sin clic
    return note


def _reverb_response(seconds: float = 0.5, decay: float = 8.0) -> np.ndarray:
    """Respuesta de un cuarto pequeño: ruido que se apaga, suavizado para que no sisee. Siempre igual (semilla)."""
    n = int(SAMPLE_RATE * seconds)
    noise = np.random.default_rng(7).standard_normal(n) * np.exp(-decay * np.arange(n) / SAMPLE_RATE)
    smooth = np.convolve(noise, np.ones(40) / 40, mode="same")
    return smooth / np.sqrt(np.sum(smooth**2))


def chime(
    frequencies_hz: list[float], spacing_s: float = 0.09, decay_s: float = 0.14, volume: float = 0.3
) -> np.ndarray:
    """Notas de marimba encadenadas: cada una empieza `spacing_s` después de la anterior.

    Regresa float32 con pico igual a `volume`, y empieza y termina en silencio (sin clics).
    """
    total = int(SAMPLE_RATE * (spacing_s * (len(frequencies_hz) - 1) + decay_s * 5 + TAIL_S))
    audio = np.zeros(total)
    for i, freq in enumerate(frequencies_hz):
        note = _marimba_note(freq, decay_s)
        start = int(SAMPLE_RATE * spacing_s * i)
        audio[start : start + len(note)] += note[: total - start]

    a = np.exp(-2 * np.pi * LOWPASS_HZ / SAMPLE_RATE)
    audio = lfilter([1 - a], [1, -a], audio)
    audio = audio + REVERB_MIX * np.convolve(audio, _reverb_response())[:total]
    audio = audio / np.max(np.abs(audio))

    # Corta la cola que ya no se oye: "frase enviada" retrasaría la respuesta lo que dure el sonido
    audible = np.nonzero(np.abs(audio) > SILENCE_LEVEL)[0]
    audio = audio[: audible[-1] + 1]
    fade = min(int(SAMPLE_RATE * FADE_OUT_S), len(audio))
    audio[-fade:] *= np.linspace(1, 0, fade)
    return (volume * audio).astype(np.float32)


def to_frames(audio: np.ndarray, sample_rate: int = SAMPLE_RATE) -> list[rtc.AudioFrame]:
    """Parte el audio en frames de 20 ms de PCM 16 bits mono, lo que reproduce LiveKit."""
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
    per_frame = sample_rate * FRAME_MS // 1000
    frames = []
    for start in range(0, len(pcm), per_frame):
        chunk = pcm[start : start + per_frame]
        if len(chunk) < per_frame:
            chunk = np.pad(chunk, (0, per_frame - len(chunk)))
        frames.append(rtc.AudioFrame(chunk.tobytes(), sample_rate, 1, per_frame))
    return frames


# Notas (Hz)
A4, C5, E5, G5 = 440.0, 523.25, 659.25, 783.99

# Aviso de timer: cuatro notas subiendo (do, mi, sol, do agudo), más largas que los indicadores
TIMER_CHIME = to_frames(chime([C5, E5, G5, 2 * C5], spacing_s=0.14, decay_s=0.25, volume=0.35))

# Indicadores de estado, cortos y distintos al aviso (RF-07)
# Despertar: dos notas subiendo (la → mi)
WAKE_SOUND = to_frames(chime([A4, E5], volume=0.32))
# Frase enviada: un golpe corto y suave (mi)
SENT_SOUND = to_frames(chime([E5], decay_s=0.08, volume=0.2))
# Deja de escuchar: dos notas bajando (mi → la)
SLEEP_SOUND = to_frames(chime([E5, A4], volume=0.28))


async def play(frames: list[rtc.AudioFrame]) -> AsyncIterator[rtc.AudioFrame]:
    """Iterador asíncrono para `session.say(audio=...)`."""
    for frame in frames:
        yield frame
