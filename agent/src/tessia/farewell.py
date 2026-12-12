"""Despedidas pregrabadas (RF-40): frases cortas y variadas que no gastan voz en la nube.

Haiku decide que el usuario se despidió y llama a `end_conversation`; la voz sale de un WAV generado una vez con
ElevenLabs (`uv run tessia-setup`) y guardado en `data/sounds/`, fuera de git por la licencia (ADR-19).
Si falta algún archivo, esa frase se dice con la TTS configurada.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path

from livekit import rtc

from tessia.offline import load_wav_frames

FAREWELL_PHRASES = (
    "Va, aquí ando si me necesitas.",
    "¡Nos vemos!",
    "Cuando quieras.",
    "Con gusto, aquí estoy.",
    "Sale, que te vaya bien.",
    "Listo, me avisas.",
)


def farewell_audio_path(data_dir: Path, index: int) -> Path:
    return data_dir / "sounds" / f"despedida_{index + 1}.wav"


@dataclass(frozen=True)
class Farewell:
    text: str
    frames: list[rtc.AudioFrame] | None  # None: no está grabada; se dice con la TTS


class Farewells:
    def __init__(self, data_dir: Path, rng: random.Random | None = None) -> None:
        self._items = [
            Farewell(text, load_wav_frames(farewell_audio_path(data_dir, i))) for i, text in enumerate(FAREWELL_PHRASES)
        ]
        self._rng = rng or random.Random()
        self._last: Farewell | None = None

    @property
    def missing(self) -> int:
        """Cuántas despedidas no están grabadas."""
        return sum(item.frames is None for item in self._items)

    def pick(self) -> Farewell:
        """Una despedida al azar, distinta de la anterior para que no suene repetitiva."""
        options = [item for item in self._items if item is not self._last] or self._items
        self._last = self._rng.choice(options)
        return self._last
