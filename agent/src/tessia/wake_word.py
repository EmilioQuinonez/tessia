"""Wake word con openWakeWord, como filtro entre el micrófono y LiveKit (RF-06, RF-09, RN-04).

`WakeWordGate` envuelve la entrada de audio de la sesión. Mientras Tessia duerme, cada frame
se analiza aquí mismo para buscar el wake word y a LiveKit le llega **silencio**: el VAD, el STT
y los servicios en la nube nunca reciben ese audio. Se manda silencio en lugar de no mandar nada
para que los tiempos internos de LiveKit sigan corriendo normal.

El wake word es "Oye Tessia", entrenado en el experimento 02 (antes, en la fase 1, "hey jarvis").
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

import numpy as np
from livekit import rtc
from livekit.agents.voice.io import AudioInput
from openwakeword.model import Model

logger = logging.getLogger(__name__)

OWW_SAMPLE_RATE = 16_000
OWW_CHUNK_SAMPLES = 1280  # openWakeWord analiza pedazos de 80 ms
DEFAULT_THRESHOLD = 0.5


class WakeWordModel(Protocol):
    """Lo que usamos de `openwakeword.Model` (permite un modelo falso en los tests)."""

    def predict(self, x: np.ndarray) -> dict[str, float]: ...

    def reset(self) -> None: ...


FEATURE_MODEL_FILES = ("melspectrogram.onnx", "embedding_model.onnx")


def load_model(model_path: Path, features_dir: Path) -> Model:
    """Carga el wake word (ONNX) y los modelos base de openWakeWord (los descarga `uv run tessia-setup`)."""
    if not model_path.exists():
        raise FileNotFoundError(f"No está el modelo del wake word ({model_path})")
    missing = [name for name in FEATURE_MODEL_FILES if not (features_dir / name).exists()]
    if missing:
        names = ", ".join(missing)
        raise FileNotFoundError(f"Faltan modelos base de openWakeWord ({names}). Corre: uv run tessia-setup")
    return Model(
        wakeword_models=[str(model_path)],
        inference_framework="onnx",
        melspec_model_path=str(features_dir / "melspectrogram.onnx"),
        embedding_model_path=str(features_dir / "embedding_model.onnx"),
    )


class WakeWordDetector:
    """Convierte los frames de LiveKit al formato de openWakeWord y avisa cuando oye el wake word."""

    def __init__(self, model: WakeWordModel, threshold: float = DEFAULT_THRESHOLD) -> None:
        self._model = model
        self._threshold = threshold
        self._resampler: rtc.AudioResampler | None = None
        self._resampler_key: tuple[int, int] | None = None
        self._buffer = np.zeros(0, dtype=np.int16)

    def _to_16k_mono(self, frame: rtc.AudioFrame) -> np.ndarray:
        key = (frame.sample_rate, frame.num_channels)
        if frame.sample_rate == OWW_SAMPLE_RATE and frame.num_channels == 1:
            return np.frombuffer(frame.data, dtype=np.int16)
        if self._resampler_key != key:
            self._resampler = rtc.AudioResampler(frame.sample_rate, OWW_SAMPLE_RATE, num_channels=frame.num_channels)
            self._resampler_key = key
        assert self._resampler is not None
        out = [np.frombuffer(f.data, dtype=np.int16) for f in self._resampler.push(frame)]
        audio = np.concatenate(out) if out else np.zeros(0, dtype=np.int16)
        if frame.num_channels > 1:
            audio = audio.reshape(-1, frame.num_channels).mean(axis=1).astype(np.int16)
        return audio

    def process(self, frame: rtc.AudioFrame) -> bool:
        """Agrega el frame; regresa True si en este pedazo se detectó el wake word."""
        self._buffer = np.concatenate([self._buffer, self._to_16k_mono(frame)])
        detected = False
        while len(self._buffer) >= OWW_CHUNK_SAMPLES:
            chunk, self._buffer = self._buffer[:OWW_CHUNK_SAMPLES], self._buffer[OWW_CHUNK_SAMPLES:]
            scores = self._model.predict(chunk)
            if max(scores.values(), default=0.0) >= self._threshold:
                detected = True
        if detected:
            self.reset()  # para que el mismo "Oye Tessia" no vuelva a detectarse
        return detected

    def reset(self) -> None:
        self._model.reset()
        self._buffer = np.zeros(0, dtype=np.int16)


def silence_like(frame: rtc.AudioFrame) -> rtc.AudioFrame:
    return rtc.AudioFrame.create(frame.sample_rate, frame.num_channels, frame.samples_per_channel)


class WakeWordGate(AudioInput):
    """Entrada de audio que solo deja pasar el micrófono cuando Tessia está escuchando.

    Si no lo deja pasar (dormida, o pensando o respondiendo: RF-03), lo analiza en busca del wake word.
    """

    def __init__(
        self,
        *,
        source: AudioInput,
        detector: WakeWordDetector,
        is_listening: Callable[[], bool],
        on_wake: Callable[[], None],
    ) -> None:
        super().__init__(label="WakeWordGate", source=source)
        self._detector = detector
        self._is_listening = is_listening
        self._on_wake = on_wake
        self._was_listening = False

    async def __anext__(self) -> rtc.AudioFrame:
        frame = await super().__anext__()
        if self._is_listening():
            self._was_listening = True
            return frame
        if self._was_listening:
            # Empieza a buscar el wake word de nuevo: sin audio viejo en el detector
            self._was_listening = False
            self._detector.reset()
        if self._detector.process(frame):
            logger.info("Wake word detectado")
            self._on_wake()
        return silence_like(frame)  # RF-09: sin wake word, a LiveKit no le llega el audio real
