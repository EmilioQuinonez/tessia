"""Scribe no debe recibir el silencio digital del wake word (experimento 04)."""

import aiohttp
import numpy as np
from livekit import rtc

from tessia.providers import scribe_stt
from tessia.providers.scribe_stt import SilenceSkipper, SilenceSkippingScribeSTT, is_digital_silence
from tessia.wake_word import silence_like

SAMPLE_RATE = 16000
SAMPLES = 320  # 20 ms


def voice_frame() -> rtc.AudioFrame:
    data = (np.sin(np.arange(SAMPLES) / 5) * 3000).astype(np.int16)
    return rtc.AudioFrame(data.tobytes(), SAMPLE_RATE, 1, SAMPLES)


def quiet_mic_frame() -> rtc.AudioFrame:
    """Micrófono en un cuarto callado: casi cero, pero nunca ceros exactos."""
    data = np.zeros(SAMPLES, dtype=np.int16)
    data[::7] = 1
    return rtc.AudioFrame(data.tobytes(), SAMPLE_RATE, 1, SAMPLES)


def test_gate_silence_is_digital_silence():
    assert is_digital_silence(silence_like(voice_frame()))


def test_voice_and_quiet_mic_are_not_digital_silence():
    assert not is_digital_silence(voice_frame())
    assert not is_digital_silence(quiet_mic_frame())


def test_skipper_counts_sent_and_skipped_seconds():
    skipper = SilenceSkipper()

    assert skipper.should_send(voice_frame())
    assert not skipper.should_send(silence_like(voice_frame()))
    assert not skipper.should_send(silence_like(voice_frame()))

    assert skipper.sent_s == 0.02
    assert skipper.skipped_s == 0.04


def test_skipper_logs_totals_periodically(caplog):
    skipper = SilenceSkipper(report_interval_s=0)

    with caplog.at_level("INFO", logger=scribe_stt.__name__):
        skipper.should_send(silence_like(voice_frame()))

    assert "silencio omitidos" in caplog.text


async def test_stream_only_forwards_audible_frames():
    async with aiohttp.ClientSession() as session:
        stt = SilenceSkippingScribeSTT(api_key="clave-falsa", model="scribe_v3_live", http_session=session)
        stream = stt.stream()
        forwarded = []
        # Se reemplaza la cola de entrada para ver qué llegaría a Scribe sin conectarse
        stream._input_ch.send_nowait = forwarded.append

        try:
            stream.push_frame(silence_like(voice_frame()))
            stream.push_frame(voice_frame())
            stream.push_frame(silence_like(voice_frame()))
        finally:
            await stream.aclose()

    assert len(forwarded) == 1
    assert not is_digital_silence(forwarded[0])
