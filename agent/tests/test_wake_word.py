"""RF-06, RF-09: el filtro del wake word."""

from pathlib import Path

import numpy as np
import pytest
from livekit import rtc
from livekit.agents.voice.io import AudioInput

from tessia.config import WAKE_WORD_FEATURES_DIR, WAKE_WORD_MODEL_PATH, WAKE_WORD_THRESHOLD
from tessia.wake_word import FEATURE_MODEL_FILES, OWW_CHUNK_SAMPLES, WakeWordDetector, WakeWordGate, load_model


def voice_frame(sample_rate: int = 48_000, ms: int = 10, value: int = 1000) -> rtc.AudioFrame:
    samples = sample_rate * ms // 1000
    data = np.full(samples, value, dtype=np.int16)
    return rtc.AudioFrame(data.tobytes(), sample_rate, 1, samples)


class FakeModel:
    def __init__(self, detect_on_chunk: int | None = None) -> None:
        self.chunks: list[np.ndarray] = []
        self.detect_on_chunk = detect_on_chunk
        self.resets = 0

    def predict(self, x: np.ndarray) -> dict[str, float]:
        self.chunks.append(x)
        hit = self.detect_on_chunk is not None and len(self.chunks) == self.detect_on_chunk
        return {"wakeword_tessia": 0.9 if hit else 0.01}

    def reset(self) -> None:
        self.resets += 1


class FakeSource(AudioInput):
    def __init__(self, frames: list[rtc.AudioFrame]) -> None:
        super().__init__(label="fake")
        self._frames = iter(frames)

    async def __anext__(self) -> rtc.AudioFrame:
        try:
            return next(self._frames)
        except StopIteration:
            raise StopAsyncIteration from None


def is_silent(frame: rtc.AudioFrame) -> bool:
    return not np.frombuffer(frame.data, dtype=np.int16).any()


def test_detector_feeds_16k_chunks_of_80ms():
    model = FakeModel()
    detector = WakeWordDetector(model)

    for _ in range(20):  # 200 ms a 48 kHz
        detector.process(voice_frame())

    assert len(model.chunks) >= 2
    assert all(len(c) == OWW_CHUNK_SAMPLES and c.dtype == np.int16 for c in model.chunks)


def test_detector_accepts_16k_directly():
    model = FakeModel()
    detector = WakeWordDetector(model)

    detector.process(voice_frame(sample_rate=16_000, ms=80))

    assert len(model.chunks) == 1


def test_detection_resets_the_model():
    model = FakeModel(detect_on_chunk=1)
    detector = WakeWordDetector(model)

    assert detector.process(voice_frame(sample_rate=16_000, ms=80)) is True
    assert model.resets == 1


async def test_gate_sends_silence_while_asleep():
    """RF-09: sin wake word, a LiveKit nunca le llega audio real."""
    frames = [voice_frame() for _ in range(30)]
    gate = WakeWordGate(
        source=FakeSource(frames),
        detector=WakeWordDetector(FakeModel()),
        is_listening=lambda: False,
        on_wake=lambda: pytest.fail("no debió despertar"),
    )

    out = [f async for f in gate]

    assert len(out) == len(frames)
    assert all(is_silent(f) for f in out)
    assert all(f.sample_rate == 48_000 and f.samples_per_channel == 480 for f in out)


async def test_gate_wakes_and_then_passes_audio():
    listening = [False]
    woke = []

    def on_wake() -> None:
        woke.append(True)
        listening[0] = True

    gate = WakeWordGate(
        source=FakeSource([voice_frame(sample_rate=16_000, ms=80) for _ in range(5)]),
        detector=WakeWordDetector(FakeModel(detect_on_chunk=2)),
        is_listening=lambda: listening[0],
        on_wake=on_wake,
    )

    out = [f async for f in gate]

    assert woke == [True]
    assert [is_silent(f) for f in out] == [True, True, False, False, False]  # el wake word mismo no pasa


async def test_gate_does_not_run_detector_while_listening():
    model = FakeModel()
    gate = WakeWordGate(
        source=FakeSource([voice_frame(sample_rate=16_000, ms=80) for _ in range(3)]),
        detector=WakeWordDetector(model),
        is_listening=lambda: True,
        on_wake=lambda: None,
    )

    out = [f async for f in gate]

    assert model.chunks == []
    assert not any(is_silent(f) for f in out)


def test_oye_tessia_model_ships_with_the_repo():
    """El modelo vive en git (no lo descarga `tessia-setup`); si `.gitignore` lo excluyera, CI lo notaría."""
    assert WAKE_WORD_MODEL_PATH.name == "wakeword_tessia.onnx"
    assert WAKE_WORD_MODEL_PATH.stat().st_size > 100_000
    assert (WAKE_WORD_MODEL_PATH.parent / "LICENSE-wakeword_tessia.md").exists()


def test_threshold_is_the_one_chosen_in_experiment_02():
    assert WAKE_WORD_THRESHOLD == 0.7


def test_missing_feature_models_explain_how_to_get_them(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="tessia-setup"):
        load_model(WAKE_WORD_MODEL_PATH, tmp_path)


def test_missing_wake_word_model_is_reported(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="wake word"):
        load_model(tmp_path / "no_existe.onnx", WAKE_WORD_FEATURES_DIR)


@pytest.mark.skipif(
    not all((WAKE_WORD_FEATURES_DIR / name).exists() for name in FEATURE_MODEL_FILES),
    reason="modelos base de openWakeWord no descargados (uv run tessia-setup)",
)
def test_real_model_ignores_silence():
    detector = WakeWordDetector(load_model(WAKE_WORD_MODEL_PATH, WAKE_WORD_FEATURES_DIR), threshold=WAKE_WORD_THRESHOLD)

    detections = [detector.process(rtc.AudioFrame.create(16_000, 1, 1280)) for _ in range(25)]

    assert not any(detections)


async def test_gate_resets_detector_when_it_stops_passing_audio():
    """RF-03: al empezar a responder Tessia, el detector arranca sin audio viejo."""
    model = FakeModel()
    listening = iter([True, True, False, False])
    gate = WakeWordGate(
        source=FakeSource([voice_frame(sample_rate=16_000, ms=80) for _ in range(4)]),
        detector=WakeWordDetector(model),
        is_listening=lambda: next(listening),
        on_wake=lambda: None,
    )

    out = [f async for f in gate]

    assert model.resets == 1
    assert len(model.chunks) == 2
    assert [is_silent(f) for f in out] == [False, False, True, True]
