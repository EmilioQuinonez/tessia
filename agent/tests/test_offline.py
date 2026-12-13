"""RF-27: aviso sin internet."""

import socket
from pathlib import Path

import numpy as np

from tessia.offline import has_internet, load_wav_frames, offline_audio_path, write_wav


def test_wav_round_trip(tmp_path: Path):
    pcm = (np.sin(np.linspace(0, 100, 24_000)) * 10_000).astype(np.int16)
    path = offline_audio_path(tmp_path)

    write_wav(path, pcm.tobytes(), 24_000)
    frames = load_wav_frames(path)

    assert path == tmp_path / "sounds" / "sin_internet.wav"
    assert frames is not None
    assert all(f.sample_rate == 24_000 for f in frames)
    assert abs(sum(f.duration for f in frames) - 1.0) < 0.03


def test_missing_wav_returns_none(tmp_path: Path):
    assert load_wav_frames(tmp_path / "no-existe.wav") is None


def test_has_internet_with_local_server():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        port = server.getsockname()[1]

        assert has_internet("127.0.0.1", port, timeout=1) is True


def test_no_internet_when_nothing_answers():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]  # puerto libre: nadie escucha

    assert has_internet("127.0.0.1", port, timeout=0.5) is False
