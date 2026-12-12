"""Registro de métricas por turno y log de desarrollo (plan de calidad §7; RI-02, RI-07).

- Métricas: una línea JSON por turno en `data/metrics/AAAA-MM-DD.jsonl`, **sin texto** de la conversación.
  Se conservan 90 días.
- Log de desarrollo (solo con `TESSIA_DEV_LOG=1`): transcripciones en `data/dev_logs/`, 7 días.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

METRICS_RETENTION_DAYS = 90
DEV_LOG_RETENTION_DAYS = 7

_DAILY_FILE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.jsonl$")


def prune_old_files(directory: Path, retention_days: int, today: date | None = None) -> list[Path]:
    """Borra los archivos diarios (`AAAA-MM-DD.jsonl`) con más de `retention_days` días. Regresa los borrados."""
    if not directory.exists():
        return []
    today = today or date.today()
    limit = today - timedelta(days=retention_days)
    removed = []
    for path in directory.iterdir():
        match = _DAILY_FILE_RE.match(path.name)
        if match and date.fromisoformat(match.group(1)) < limit:
            path.unlink()
            removed.append(path)
    return removed


def _append_line(directory: Path, day: date, record: dict[str, Any]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    with open(directory / f"{day.isoformat()}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


@dataclass
class TurnMetrics:
    ts: str
    stt_provider: str
    tts_provider: str
    eou_ms: int | None = None
    stt_ms: int | None = None
    llm_ttft_ms: int | None = None
    tts_ttfb_ms: int | None = None
    total_ms: int | None = None
    tools: list[str] = field(default_factory=list)
    tts_chars: int = 0
    llm_in_tokens: int = 0
    llm_out_tokens: int = 0
    searches: int = 0
    interrupted: bool = False


class MetricsRecorder:
    """Junta las métricas de LiveKit de un turno y lo escribe al empezar el siguiente.

    `total_ms` es lo que mide RNF-01: desde la última palabra del usuario hasta que Tessia empieza a hablar.
    LiveKit avisa cuando el VAD detecta el fin del habla, que ocurre `vad_silence_s` después de la última palabra,
    así que ese silencio se suma.

    Lo que Tessia dice por su cuenta con `session.say` (avisos de timers) no es la respuesta al turno:
    no cuenta para `total_ms` ni `tts_ttfb_ms`, ni marca interrupciones. Sus caracteres sí cuentan para el costo.
    """

    def __init__(
        self,
        directory: Path,
        *,
        stt_provider: str,
        tts_provider: str,
        vad_silence_s: float,
        perf_counter: Callable[[], float] = time.perf_counter,
        now: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._dir = directory
        self._stt_provider = stt_provider
        self._tts_provider = tts_provider
        self._vad_silence_s = vad_silence_s
        self._perf = perf_counter
        self._now = now
        self._turn: TurnMetrics | None = None
        self._user_stopped_at: float | None = None
        self._agent_speaking = False
        self._non_reply_speech: set[str] = set()
        prune_old_files(directory, METRICS_RETENTION_DAYS, today=now().date())

    @property
    def current(self) -> TurnMetrics | None:
        return self._turn

    # --- Eventos de la sesión ---------------------------------------------------

    def user_started_speaking(self) -> None:
        if self._agent_speaking and self._turn is not None:
            self._turn.interrupted = True

    def user_stopped_speaking(self) -> None:
        """Empieza un turno nuevo; el anterior se guarda."""
        self.flush()
        self._turn = TurnMetrics(
            ts=self._now().isoformat(timespec="seconds"),
            stt_provider=self._stt_provider,
            tts_provider=self._tts_provider,
        )
        self._user_stopped_at = self._perf()

    def speech_created(self, speech_id: str, *, is_reply: bool) -> None:
        """Registra si una voz es respuesta del LLM o algo que Tessia dice por su cuenta (`say`)."""
        if not is_reply:
            self._non_reply_speech.add(speech_id)

    def _is_reply(self, speech_id: str | None) -> bool:
        return speech_id is None or speech_id not in self._non_reply_speech

    def agent_started_speaking(self, speech_id: str | None = None) -> None:
        if not self._is_reply(speech_id):
            return  # un aviso, no la respuesta al turno
        self._agent_speaking = True
        if self._turn is None or self._user_stopped_at is None:
            return  # habla sin turno del usuario (p. ej. un aviso)
        if self._turn.total_ms is None:
            elapsed = self._perf() - self._user_stopped_at
            self._turn.total_ms = round((elapsed + self._vad_silence_s) * 1000)

    def agent_stopped_speaking(self) -> None:
        self._agent_speaking = False

    def tool_called(self, name: str) -> None:
        if self._turn is not None:
            self._turn.tools.append(name)

    def add(self, metric: Any) -> None:
        """Agrega una métrica de LiveKit (`EOUMetrics`, `LLMMetrics`, `TTSMetrics`); las demás se ignoran."""
        turn = self._turn
        if turn is None:
            return
        kind = getattr(metric, "type", None)
        if kind == "eou_metrics":
            turn.eou_ms = round(metric.end_of_utterance_delay * 1000)
            turn.stt_ms = round(metric.transcription_delay * 1000)
        elif kind == "llm_metrics":
            if turn.llm_ttft_ms is None:  # con herramientas hay varias llamadas; cuenta la primera
                turn.llm_ttft_ms = round(metric.ttft * 1000)
            turn.llm_in_tokens += metric.prompt_tokens
            turn.llm_out_tokens += metric.completion_tokens
        elif kind == "tts_metrics":
            if turn.tts_ttfb_ms is None and self._is_reply(
                getattr(metric, "speech_id", None)
            ):  # la TTS se llama por oración; cuenta la primera
                turn.tts_ttfb_ms = round(metric.ttfb * 1000)
            turn.tts_chars += metric.characters_count

    def flush(self) -> None:
        """Escribe el turno en curso (si hay) y lo cierra."""
        if self._turn is None:
            return
        try:
            _append_line(self._dir, self._now().date(), asdict(self._turn))
        except OSError:
            logger.exception("No se pudo guardar la métrica del turno")
        self._turn = None
        self._user_stopped_at = None


class DevLog:
    """Transcripciones para depurar. Solo se usa en desarrollo (RI-02) y se borra a los 7 días."""

    def __init__(self, directory: Path, now: Callable[[], datetime] = datetime.now) -> None:
        self._dir = directory
        self._now = now
        prune_old_files(directory, DEV_LOG_RETENTION_DAYS, today=now().date())

    def write(self, role: str, text: str) -> None:
        moment = self._now()
        try:
            record = {"ts": moment.isoformat(timespec="seconds"), "role": role, "text": text}
            _append_line(self._dir, moment.date(), record)
        except OSError:
            logger.exception("No se pudo escribir el log de desarrollo")
