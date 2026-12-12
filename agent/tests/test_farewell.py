"""Despedidas pregrabadas (RF-40)."""

import random
from pathlib import Path

from tessia.farewell import FAREWELL_PHRASES, Farewells, farewell_audio_path
from tessia.offline import write_wav


def test_phrases_are_short_and_distinct():
    assert len(FAREWELL_PHRASES) >= 5
    assert len(set(FAREWELL_PHRASES)) == len(FAREWELL_PHRASES)
    assert all(len(text) <= 40 for text in FAREWELL_PHRASES)  # despedidas cortas (RF-02)


def test_loads_recorded_and_marks_missing(tmp_path: Path):
    write_wav(farewell_audio_path(tmp_path, 0), b"\x00\x00" * 2400, 24_000)

    farewells = Farewells(tmp_path)

    assert farewells.missing == len(FAREWELL_PHRASES) - 1
    recorded = [f for f in farewells._items if f.frames is not None]
    assert [f.text for f in recorded] == [FAREWELL_PHRASES[0]]


def test_never_repeats_the_previous_one(tmp_path: Path):
    farewells = Farewells(tmp_path, rng=random.Random(0))

    picks = [farewells.pick().text for _ in range(50)]

    assert all(a != b for a, b in zip(picks, picks[1:], strict=False))
    assert len(set(picks)) > 1


def test_files_live_in_data_sounds(tmp_path: Path):
    assert farewell_audio_path(tmp_path, 0) == tmp_path / "sounds" / "despedida_1.wav"
