"""Frases pregrabadas: despedidas (RF-40) y bienvenidas (RF-41). Cortas, variadas y sin gastar voz en la nube.

La voz sale de WAV generados una vez con ElevenLabs (`uv run tessia-setup`) y guardados en `data/sounds/`,
fuera de git por la licencia (ADR-19). Si falta algún archivo, esa frase se dice con la TTS configurada.

- Despedida: si la frase completa solo cierra («nada», «ya nada», «eso es todo»), la detecta el código sin LLM;
  si no, Haiku decide que el usuario se despidió y llama a `end_conversation`.
- Bienvenida: la decide el código, sin LLM: cuando despiertan a Tessia y no dicen nada, o cuando la frase
  completa es solo un saludo («hola», «oye, Tessia»). Si el saludo trae algo más, responde Haiku normal.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path

from livekit import rtc

from tessia.offline import load_wav_frames
from tessia.stt_filter import normalize


@dataclass(frozen=True)
class PhraseSet:
    file_prefix: str  # data/sounds/<prefijo>_<n>.wav
    texts: tuple[str, ...]

    def audio_path(self, data_dir: Path, index: int) -> Path:
        return data_dir / "sounds" / f"{self.file_prefix}_{index + 1}.wav"


FAREWELLS = PhraseSet(
    "despedida",
    (
        "Va, aquí ando si me necesitas.",
        "¡Nos vemos!",
        "Cuando quieras.",
        "Con gusto, aquí estoy.",
        "Sale, que te vaya bien.",
        "Listo, me avisas.",
    ),
)

# Sirven igual si solo dijeron el wake word o si saludaron
GREETINGS = PhraseSet(
    "bienvenida",
    (
        "Hola, dime.",
        "¿Sí? Te escucho.",
        "Aquí estoy, ¿en qué te ayudo?",
        "¡Hola! ¿Qué se te ofrece?",
        "Dime, ¿qué necesitas?",
        "¿Qué pasó? Aquí ando.",
    ),
)

# Nombres con los que llaman a Tessia (el wake word temporal incluido) y saludos que no piden nada
_NAMES = {"tessia", "tesia", "jarvis", "hey jarvis", "hey tessia"}
_GREETING_WORDS = {
    "hola", "oye", "hey", "ey", "buenas", "que onda", "que tal", "hola que tal", "hola que onda", "hola hola",
}  # fmt: skip


def is_greeting(text: str) -> bool:
    """¿La frase completa es solo un saludo o el nombre? «hola, ¿qué hora es?» no lo es."""
    words = normalize(text)
    if words in _NAMES or words in _GREETING_WORDS:
        return True
    for name in _NAMES:
        for greeting in _GREETING_WORDS:
            if words in (f"{greeting} {name}", f"{name} {greeting}"):
                return True
    return False


# Frases completas que solo cierran la conversación: se detectan sin LLM (RF-40).
# «ya» solo no está: con un aviso sonando significa «páralo», y fuera de eso es ambiguo; lo decide Haiku.
_FAREWELL_UTTERANCES = {
    "nada", "ya nada", "no nada", "nada mas", "no nada mas", "ya nada mas", "nada gracias", "ya nada gracias",
    "no gracias", "no ya nada", "es todo", "eso es todo", "ya es todo", "seria todo", "eso seria todo",
    "eso es todo gracias", "es todo gracias", "ya no", "ninguna", "ninguna gracias",
}  # fmt: skip


def is_farewell(text: str) -> bool:
    """¿La frase completa solo cierra la conversación («nada», «ya nada», «eso es todo»)?"""
    words = normalize(text)
    for name in _NAMES:
        words = words.removesuffix(f" {name}")
    return words in _FAREWELL_UTTERANCES


@dataclass(frozen=True)
class RecordedPhrase:
    text: str
    frames: list[rtc.AudioFrame] | None  # None: no está grabada; se dice con la TTS


class RecordedPhrases:
    """Las frases de un `PhraseSet`, cargadas de disco, para elegir una al azar."""

    def __init__(self, data_dir: Path, phrases: PhraseSet, rng: random.Random | None = None) -> None:
        self._items = [
            RecordedPhrase(text, load_wav_frames(phrases.audio_path(data_dir, i)))
            for i, text in enumerate(phrases.texts)
        ]
        self._rng = rng or random.Random()
        self._last: RecordedPhrase | None = None

    @property
    def missing(self) -> int:
        """Cuántas frases no están grabadas."""
        return sum(item.frames is None for item in self._items)

    def pick(self) -> RecordedPhrase:
        """Una frase al azar, distinta de la anterior para que no suene repetitiva."""
        options = [item for item in self._items if item is not self._last] or self._items
        self._last = self._rng.choice(options)
        return self._last
