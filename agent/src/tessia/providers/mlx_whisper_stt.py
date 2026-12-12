"""mlx-whisper como STT de LiveKit (validado en el experimento 01).

Solo funciona en Apple Silicon. El modelo corre en un hilo dedicado para no bloquear el audio.
"""

from __future__ import annotations

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from math import gcd

import numpy as np
from livekit import rtc
from livekit.agents import APIConnectOptions, stt
from livekit.agents.types import NOT_GIVEN, NotGivenOr
from livekit.agents.utils import AudioBuffer

from tessia.stt_filter import clean_transcript, is_too_quiet

logger = logging.getLogger(__name__)

WHISPER_SAMPLE_RATE = 16_000


def to_whisper_audio(frame: rtc.AudioFrame) -> np.ndarray:
    """Convierte un frame de LiveKit (int16) a float32 mono a 16 kHz, el formato de Whisper."""
    audio = np.frombuffer(frame.data, dtype=np.int16).astype(np.float32) / 32768.0
    if frame.num_channels > 1:
        audio = audio.reshape(-1, frame.num_channels).mean(axis=1)
    if frame.sample_rate != WHISPER_SAMPLE_RATE:
        from scipy.signal import resample_poly

        g = gcd(WHISPER_SAMPLE_RATE, frame.sample_rate)
        audio = resample_poly(audio, WHISPER_SAMPLE_RATE // g, frame.sample_rate // g).astype(np.float32)
    return audio


class MlxWhisperSTT(stt.STT):
    def __init__(self, repo: str, vocabulary_prompt: str = "") -> None:
        super().__init__(capabilities=stt.STTCapabilities(streaming=False, interim_results=False))
        self._repo = repo
        self._prompt = vocabulary_prompt
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="mlx-whisper")
        # Precarga el modelo en el mismo hilo donde va a correr (MLX lo necesita así)
        self._executor.submit(self._transcribe, np.zeros(WHISPER_SAMPLE_RATE, dtype=np.float32)).result()

    @property
    def model(self) -> str:
        return self._repo

    @property
    def provider(self) -> str:
        return "mlx-whisper"

    def _transcribe(self, audio: np.ndarray) -> str:
        import mlx_whisper

        result = mlx_whisper.transcribe(
            audio, path_or_hf_repo=self._repo, language="es", initial_prompt=self._prompt or None, verbose=None
        )
        return result["text"].strip()

    async def _recognize_impl(
        self,
        buffer: AudioBuffer,
        *,
        language: NotGivenOr[str] = NOT_GIVEN,
        conn_options: APIConnectOptions,
    ) -> stt.SpeechEvent:
        audio = to_whisper_audio(rtc.combine_audio_frames(buffer))
        if is_too_quiet(audio):
            logger.info("Audio descartado por estar demasiado bajo")
            text = ""
        else:
            raw = await asyncio.get_running_loop().run_in_executor(self._executor, self._transcribe, audio)
            text = clean_transcript(raw, self._prompt)
            if raw and not text:
                logger.info("Transcripción descartada por parecer alucinación: %r", raw)
        return stt.SpeechEvent(
            type=stt.SpeechEventType.FINAL_TRANSCRIPT,
            alternatives=[stt.SpeechData(language="es", text=text)],
        )
