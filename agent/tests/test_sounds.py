import numpy as np

from tessia.sounds import FRAME_MS, SAMPLE_RATE, SLEEP_SOUND, TIMER_CHIME, WAKE_SOUND, chime, play, to_frames


def test_tone_starts_and_ends_silent():
    """Las entradas y salidas suaves evitan clics al reproducir."""
    audio = chime([440.0, 659.25], volume=0.3)

    assert abs(audio[0]) < 1e-3 and abs(audio[-1]) < 1e-3
    assert np.max(np.abs(audio)) <= 0.3 + 1e-6


def test_frames_are_20ms_and_padded():
    samples_per_frame = SAMPLE_RATE * FRAME_MS // 1000
    frames = to_frames(np.zeros(samples_per_frame + 10, dtype=np.float32))

    assert len(frames) == 2
    assert all(f.samples_per_channel == samples_per_frame and f.sample_rate == SAMPLE_RATE for f in frames)


def test_timer_chime_is_short():
    duration_s = sum(f.duration for f in TIMER_CHIME)

    assert 0.3 < duration_s < 2.0


def test_status_sounds_are_brief():
    """Los indicadores no deben estorbar: menos de 1.5 s, contando el eco."""
    for frames in (WAKE_SOUND, SLEEP_SOUND):
        assert sum(f.duration for f in frames) < 1.5


def test_chime_is_not_shrill():
    """El filtro deja la energía en notas medias: casi nada por encima de 3 kHz."""
    audio = chime([440.0, 659.25])
    spectrum = np.abs(np.fft.rfft(audio)) ** 2
    freqs = np.fft.rfftfreq(len(audio), 1 / SAMPLE_RATE)

    assert spectrum[freqs > 3000].sum() / spectrum.sum() < 0.01


async def test_play_yields_all_frames():
    assert [f async for f in play(TIMER_CHIME)] == TIMER_CHIME
