"""Scribe en tiempo real sin mandarle el silencio del wake word (experimento 04).

Scribe cobra por segundo de audio enviado, silencio incluido. Mientras Tessia duerme, piensa o
habla, `WakeWordGate` entrega silencio digital (puros ceros, `silence_like`) para que los
temporizadores de LiveKit sigan corriendo. Ese silencio no se le manda a Scribe: así no se cobra.
El VAD de LiveKit lo sigue recibiendo, porque lee el audio por su lado.

La conexión no se cae mientras no llega audio: el plugin manda cada 10 s un mensaje sin audio
para mantenerla viva. Un micrófono real nunca entrega ceros exactos, así que la voz no se pierde.
"""

from __future__ import annotations

import logging
import time
from typing import Any

import numpy as np
from livekit import rtc
from livekit.plugins import elevenlabs

logger = logging.getLogger(__name__)

# Cada cuánto se reporta en el log lo enviado y lo omitido
REPORT_INTERVAL_S = 60.0


def is_digital_silence(frame: rtc.AudioFrame) -> bool:
    """True si el frame son puros ceros (el silencio que genera `WakeWordGate`)."""
    return not np.frombuffer(frame.data, dtype=np.int16).any()


class SilenceSkipper:
    """Decide qué frames llegan a Scribe y lleva la cuenta de segundos enviados y omitidos."""

    def __init__(self, report_interval_s: float = REPORT_INTERVAL_S) -> None:
        self.sent_s = 0.0
        self.skipped_s = 0.0
        self._report_interval_s = report_interval_s
        self._last_report = time.monotonic()

    def should_send(self, frame: rtc.AudioFrame) -> bool:
        skip = is_digital_silence(frame)
        if skip:
            self.skipped_s += frame.duration
        else:
            self.sent_s += frame.duration
        self._maybe_report()
        return not skip

    def _maybe_report(self) -> None:
        now = time.monotonic()
        if now - self._last_report >= self._report_interval_s:
            self._last_report = now
            logger.info(
                "Scribe: %.1f s de audio enviados, %.1f s de silencio omitidos",
                self.sent_s,
                self.skipped_s,
            )


class SilenceSkippingScribeSTT(elevenlabs.STT):
    """`elevenlabs.STT` que no le manda a Scribe los frames de silencio digital."""

    def stream(self, **kwargs: Any) -> elevenlabs.stt.SpeechStream:
        stream = super().stream(**kwargs)
        skipper = SilenceSkipper()
        push_frame = stream.push_frame

        def push_audible_frame(frame: rtc.AudioFrame) -> None:
            if skipper.should_send(frame):
                push_frame(frame)

        stream.push_frame = push_audible_frame  # type: ignore[method-assign]
        return stream
