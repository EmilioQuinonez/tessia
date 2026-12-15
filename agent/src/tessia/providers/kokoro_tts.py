"""Kokoro como TTS de LiveKit: voz local de desarrollo y respaldo de ElevenLabs (ADR-05).

Kokoro no hace streaming; LiveKit lo envuelve solo en un `StreamAdapter`, que le manda
una oración a la vez, así que la primera oración empieza a sonar sin esperar al resto.
"""

from __future__ import annotations

import asyncio
import uuid
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from kokoro import KPipeline
from livekit.agents import DEFAULT_API_CONNECT_OPTIONS, APIConnectOptions, tts

KOKORO_SAMPLE_RATE = 24_000


def to_pcm16(audio: np.ndarray) -> bytes:
    """Convierte float32 en [-1, 1] a PCM de 16 bits (lo que espera LiveKit)."""
    clipped = np.clip(audio, -1.0, 1.0)
    return (clipped * 32767).astype("<i2").tobytes()


class KokoroTTS(tts.TTS):
    def __init__(self, voice: str = "ef_dora", lang_code: str = "e") -> None:
        super().__init__(
            capabilities=tts.TTSCapabilities(streaming=False),
            sample_rate=KOKORO_SAMPLE_RATE,
            num_channels=1,
        )
        self._voice = voice
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="kokoro")
        self._pipeline = self._executor.submit(self._load, lang_code).result()

    @staticmethod
    def _load(lang_code: str) -> KPipeline:
        return KPipeline(lang_code=lang_code, repo_id="hexgrad/Kokoro-82M")

    @property
    def model(self) -> str:
        return "kokoro-82m"

    @property
    def provider(self) -> str:
        return "kokoro"

    def _synthesize_blocking(self, text: str) -> np.ndarray:
        parts = [np.asarray(audio, dtype=np.float32) for _, _, audio in self._pipeline(text, voice=self._voice)]
        return np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)

    def synthesize(
        self, text: str, *, conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS
    ) -> tts.ChunkedStream:
        return _KokoroStream(tts=self, input_text=text, conn_options=conn_options)


class _KokoroStream(tts.ChunkedStream):
    def __init__(self, *, tts: KokoroTTS, input_text: str, conn_options: APIConnectOptions) -> None:
        super().__init__(tts=tts, input_text=input_text, conn_options=conn_options)
        self._kokoro = tts

    async def _run(self, output_emitter: tts.AudioEmitter) -> None:
        loop = asyncio.get_running_loop()
        audio = await loop.run_in_executor(self._kokoro._executor, self._kokoro._synthesize_blocking, self.input_text)
        output_emitter.initialize(
            request_id=uuid.uuid4().hex,
            sample_rate=KOKORO_SAMPLE_RATE,
            num_channels=1,
            mime_type="audio/pcm",
        )
        output_emitter.push(to_pcm16(audio))
        output_emitter.flush()
