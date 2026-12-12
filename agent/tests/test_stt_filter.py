"""RF-04: si no entiende, Tessia no inventa ni ejecuta nada."""

import numpy as np
import pytest

from tessia.config import STT_VOCABULARY_PROMPT
from tessia.stt_filter import audio_rms, clean_transcript, is_too_quiet, normalize


@pytest.mark.parametrize(
    "text",
    [
        "¿Qué hora es?",
        "Pon un timer de diez minutos para la pasta",
        "Sí",  # confirmaciones cortas no deben perderse (RN-01)
        "No",
        "Tessia, ya",
    ],
)
def test_keeps_real_requests(text):
    assert clean_transcript(text, STT_VOCABULARY_PROMPT) == text


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "...",
        "¡",
        "a",
        "Gracias por ver el video.",
        "¡Suscríbete al canal!",
        "Subtítulos realizados por la comunidad de Amara.org",
    ],
)
def test_drops_empty_and_hallucinations(text):
    assert clean_transcript(text, STT_VOCABULARY_PROMPT) == ""


def test_drops_echo_of_vocabulary_prompt():
    assert clean_transcript("Apple Music, HomePod, AirPlay.", STT_VOCABULARY_PROMPT) == ""


def test_single_word_from_prompt_is_kept():
    """Una sola palabra del prompt puede ser una petición real ("Tessia")."""
    assert clean_transcript("Tessia", STT_VOCABULARY_PROMPT) == "Tessia"


def test_normalize_removes_accents_and_punctuation():
    assert normalize("  ¿Qué   HORA es?  ") == "que hora es"


def test_silence_is_too_quiet():
    assert is_too_quiet(np.zeros(16_000, dtype=np.float32))
    assert audio_rms(np.zeros(0, dtype=np.float32)) == 0.0


def test_normal_voice_is_not_too_quiet():
    t = np.linspace(0, 1, 16_000, dtype=np.float32)
    voice = 0.1 * np.sin(2 * np.pi * 220 * t)
    assert not is_too_quiet(voice)
