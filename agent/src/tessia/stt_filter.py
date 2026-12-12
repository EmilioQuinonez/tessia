"""Filtro de transcripciones dudosas (RF-04).

Whisper "alucina" con audio muy bajo o con silencio: escribe frases de subtítulos de YouTube
o repite el prompt de vocabulario. Es mejor no responder que ejecutar algo que nadie pidió.
"""

from __future__ import annotations

import re
import unicodedata

import numpy as np

# Por debajo de este nivel (RMS de la señal en [-1, 1]) el audio se considera casi silencio.
# Valor inicial; se ajusta con las pruebas de voz.
MIN_AUDIO_RMS = 0.005

# Frases típicas de alucinación de Whisper en español (ya normalizadas: sin acentos ni signos)
_HALLUCINATION_PATTERNS = [
    r"gracias por ver( el video)?",
    r"subtitulos (realizados|hechos) por",
    r"amara org",
    r"suscribete",
    r"dale like",
    r"nos vemos en el (proximo|siguiente) video",
]
_HALLUCINATION_RE = re.compile("|".join(_HALLUCINATION_PATTERNS))


def normalize(text: str) -> str:
    """Minúsculas, sin acentos, sin signos y con un solo espacio entre palabras."""
    without_accents = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^\w\s]", " ", without_accents).split())


def audio_rms(audio: np.ndarray) -> float:
    """Nivel promedio de la señal (audio float32 en [-1, 1])."""
    if audio.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(audio, dtype=np.float64))))


def is_too_quiet(audio: np.ndarray, threshold: float = MIN_AUDIO_RMS) -> bool:
    return audio_rms(audio) < threshold


def _echoes_prompt(normalized: str, vocabulary_prompt: str) -> bool:
    """¿La transcripción es un pedazo de 2 o más palabras seguidas del prompt de vocabulario?

    Se compara por palabras completas: "sí" no debe descartarse por estar dentro de "Tessia".
    """
    if len(normalized.split()) < 2:
        return False
    return f" {normalized} " in f" {normalize(vocabulary_prompt)} "


def clean_transcript(text: str, vocabulary_prompt: str = "") -> str:
    """Regresa la transcripción, o `""` si parece alucinación o no tiene contenido.

    Una transcripción vacía hace que LiveKit ignore el turno: Tessia no responde.
    """
    stripped = text.strip()
    normalized = normalize(stripped)

    if len(normalized.replace(" ", "")) < 2:  # vacía, solo signos o una sola letra
        return ""
    if _HALLUCINATION_RE.search(normalized):
        return ""
    if vocabulary_prompt and _echoes_prompt(normalized, vocabulary_prompt):
        return ""  # Whisper repitió su prompt de vocabulario
    return stripped
