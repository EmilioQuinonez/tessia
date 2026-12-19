"""Frases pregrabadas: despedidas (RF-40) y bienvenidas (RF-41)."""

import random
from pathlib import Path

import pytest

from tessia.offline import write_wav
from tessia.phrases import FAREWELLS, GREETINGS, RecordedPhrases, is_farewell, is_greeting


@pytest.mark.parametrize("phrases", [FAREWELLS, GREETINGS])
def test_phrases_are_short_and_distinct(phrases):
    assert len(phrases.texts) >= 5
    assert len(set(phrases.texts)) == len(phrases.texts)
    assert all(len(text) <= 40 for text in phrases.texts)  # frases cortas (RF-02)


def test_loads_recorded_and_marks_missing(tmp_path: Path):
    write_wav(FAREWELLS.audio_path(tmp_path, 0), b"\x00\x00" * 2400, 24_000)

    farewells = RecordedPhrases(tmp_path, FAREWELLS)

    assert farewells.missing == len(FAREWELLS.texts) - 1
    recorded = [f for f in farewells._items if f.frames is not None]
    assert [f.text for f in recorded] == [FAREWELLS.texts[0]]


def test_never_repeats_the_previous_one(tmp_path: Path):
    greetings = RecordedPhrases(tmp_path, GREETINGS, rng=random.Random(0))

    picks = [greetings.pick().text for _ in range(50)]

    assert all(a != b for a, b in zip(picks, picks[1:], strict=False))
    assert len(set(picks)) > 1


def test_files_live_in_data_sounds(tmp_path: Path):
    assert FAREWELLS.audio_path(tmp_path, 0) == tmp_path / "sounds" / "despedida_1.wav"
    assert GREETINGS.audio_path(tmp_path, 2) == tmp_path / "sounds" / "bienvenida_3.wav"


@pytest.mark.parametrize(
    "text", ["Hola.", "¡Hola, Tessia!", "Oye.", "Tessia", "Hey, Tessia.", "¿Qué onda?", "Oye Tessia", "Oye, Tesia."]
)
def test_greetings_alone_are_detected(text):
    assert is_greeting(text)


@pytest.mark.parametrize(
    "text", ["Hola, ¿qué hora es?", "Oye, pon un timer", "Hola Tessia, ¿cómo estás?", "Ya", "", "Gracias, eso es todo"]
)
def test_greetings_with_a_request_go_to_the_llm(text):
    assert not is_greeting(text)


@pytest.mark.parametrize(
    "text", ["Nada.", "Ya, nada.", "No, nada.", "Nada más.", "Eso es todo.", "No, gracias.", "Nada, Tessia."]
)
def test_short_farewells_are_detected(text):
    assert is_farewell(text)


@pytest.mark.parametrize("text", ["Ya", "Nada de eso, pon un timer", "¿No hay nada nuevo?", "Hola", ""])
def test_other_phrases_are_not_farewells(text):
    assert not is_farewell(text)
