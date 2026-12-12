import numpy as np

from tessia.sounds import FRAME_MS, SAMPLE_RATE, TIMER_CHIME, play, to_frames, tone_sequence


def test_tone_starts_and_ends_silent():
    """Las entradas y salidas suaves evitan clics al reproducir."""
    audio = tone_sequence([440.0])

    assert abs(audio[0]) < 1e-3 and abs(audio[-1]) < 1e-3
    assert np.max(np.abs(audio)) <= 0.35 + 1e-6


def test_frames_are_20ms_and_padded():
    samples_per_frame = SAMPLE_RATE * FRAME_MS // 1000
    frames = to_frames(np.zeros(samples_per_frame + 10, dtype=np.float32))

    assert len(frames) == 2
    assert all(f.samples_per_channel == samples_per_frame and f.sample_rate == SAMPLE_RATE for f in frames)


def test_timer_chime_is_short():
    duration_s = sum(f.duration for f in TIMER_CHIME)

    assert 0.3 < duration_s < 1.0


async def test_play_yields_all_frames():
    assert [f async for f in play(TIMER_CHIME)] == TIMER_CHIME
