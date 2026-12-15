import numpy as np

from tessia.providers.kokoro_tts import to_pcm16


def test_to_pcm16_scales_and_clips():
    audio = np.array([0.0, 1.0, -1.0, 2.0, -2.0], dtype=np.float32)

    pcm = np.frombuffer(to_pcm16(audio), dtype="<i2")

    assert pcm.tolist() == [0, 32767, -32767, 32767, -32767]


def test_to_pcm16_empty():
    assert to_pcm16(np.zeros(0, dtype=np.float32)) == b""
