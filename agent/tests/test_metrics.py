import json
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

from tessia.metrics import DevLog, MetricsRecorder, prune_old_files

NOW = datetime(2026, 12, 12, 10, 30, 0)


class FakeClock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def make_recorder(tmp_path: Path, clock: FakeClock) -> MetricsRecorder:
    return MetricsRecorder(
        tmp_path,
        stt_provider="mlx-whisper",
        tts_provider="kokoro",
        vad_silence_s=0.55,
        perf_counter=clock,
        now=lambda: NOW,
    )


def read_lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def eou(delay: float, stt: float):
    return SimpleNamespace(type="eou_metrics", end_of_utterance_delay=delay, transcription_delay=stt)


def stt_request(duration: float, streamed: bool = False):
    return SimpleNamespace(type="stt_metrics", duration=duration, streamed=streamed)


def llm(ttft: float, tokens_in: int, tokens_out: int, cancelled: bool = False, cached: int = 0):
    return SimpleNamespace(
        type="llm_metrics",
        ttft=ttft,
        prompt_tokens=tokens_in,
        completion_tokens=tokens_out,
        cancelled=cancelled,
        prompt_cached_tokens=cached,
    )


def tts(ttfb: float, chars: int, speech_id: str | None = None):
    return SimpleNamespace(type="tts_metrics", ttfb=ttfb, characters_count=chars, speech_id=speech_id)


def test_records_a_full_turn(tmp_path: Path):
    clock = FakeClock()
    rec = make_recorder(tmp_path, clock)

    rec.user_stopped_speaking()
    rec.add(stt_request(0.45))
    rec.add(eou(0.7, 0.6))
    rec.add(llm(0.5, 1200, 30, cached=1000))
    rec.add(llm(0.4, 1300, 20, cached=1200))  # segunda llamada (después de una herramienta)
    rec.tool_called("get_time")
    rec.add(tts(0.2, 40))
    rec.add(tts(0.3, 25))  # segunda oración
    clock.t += 1.5
    rec.agent_started_speaking()
    rec.flush()

    [line] = read_lines(tmp_path / "2026-12-12.jsonl")
    assert line["total_ms"] == 2050  # 1.5 s + 0.55 s de silencio del VAD
    assert line["eou_ms"] == 700
    assert line["transcript_ms"] == 600  # incluye el silencio del VAD
    assert line["stt_request_ms"] == 450  # solo la llamada al STT
    assert line["llm_ttft_ms"] == 500  # solo la primera llamada
    assert line["llm_in_tokens"] == 2500
    assert line["llm_out_tokens"] == 50
    assert line["llm_cached_tokens"] == 2200  # leídos de la caché de prompts
    assert line["tts_ttfb_ms"] == 200  # solo la primera oración
    assert line["tts_chars"] == 65
    assert line["tools"] == ["get_time"]
    assert line["tts_provider"] == "kokoro"
    assert line["interrupted"] is False


def test_metrics_never_contain_conversation_text(tmp_path: Path):
    """RI-07: las métricas no guardan texto."""
    rec = make_recorder(tmp_path, FakeClock())
    rec.user_stopped_speaking()
    rec.flush()

    [line] = read_lines(tmp_path / "2026-12-12.jsonl")
    assert not {"text", "user", "assistant", "transcript"} & line.keys()


def test_next_turn_flushes_previous(tmp_path: Path):
    rec = make_recorder(tmp_path, FakeClock())
    rec.user_stopped_speaking()
    rec.user_stopped_speaking()
    rec.flush()

    assert len(read_lines(tmp_path / "2026-12-12.jsonl")) == 2


def test_interruption_is_marked(tmp_path: Path):
    rec = make_recorder(tmp_path, FakeClock())
    rec.user_stopped_speaking()
    rec.agent_started_speaking()
    rec.user_started_speaking()  # barge-in

    assert rec.current is not None and rec.current.interrupted


def test_speaking_after_turn_does_not_count_as_interruption(tmp_path: Path):
    rec = make_recorder(tmp_path, FakeClock())
    rec.user_stopped_speaking()
    rec.agent_started_speaking()
    rec.agent_stopped_speaking()
    rec.user_started_speaking()

    assert rec.current is not None and not rec.current.interrupted


def test_agent_speech_without_user_turn_is_ignored(tmp_path: Path):
    rec = make_recorder(tmp_path, FakeClock())
    rec.agent_started_speaking()
    rec.add(tts(0.2, 40))
    rec.flush()

    assert not (tmp_path / "2026-12-12.jsonl").exists()


def test_prune_removes_only_old_daily_files(tmp_path: Path):
    old = tmp_path / "2026-09-01.jsonl"
    recent = tmp_path / "2026-12-01.jsonl"
    other = tmp_path / "notas.txt"
    for path in (old, recent, other):
        path.write_text("x")

    removed = prune_old_files(tmp_path, retention_days=90, today=date(2026, 12, 12))

    assert removed == [old]
    assert recent.exists() and other.exists()


def test_prune_missing_directory(tmp_path: Path):
    assert prune_old_files(tmp_path / "no-existe", 7) == []


def test_dev_log_writes_and_keeps_seven_days(tmp_path: Path):
    (tmp_path / "2026-12-01.jsonl").write_text("viejo\n")
    log = DevLog(tmp_path, now=lambda: NOW)

    log.write("user", "¿Qué hora es?")

    assert not (tmp_path / "2026-12-01.jsonl").exists()
    [line] = read_lines(tmp_path / "2026-12-12.jsonl")
    assert line == {"ts": "2026-12-12T10:30:00", "role": "user", "text": "¿Qué hora es?"}


def test_alarm_speech_is_not_the_turn_reply(tmp_path: Path):
    """Un aviso de timer que suena durante el turno no cuenta como la respuesta (ni su latencia)."""
    clock = FakeClock()
    rec = make_recorder(tmp_path, clock)

    rec.user_stopped_speaking()
    rec.speech_created("alarma", is_reply=False)
    clock.t += 0.3
    rec.agent_started_speaking("alarma")
    rec.add(tts(0.1, 30, speech_id="alarma"))
    rec.user_started_speaking()  # hablar sobre el aviso no es interrumpir la respuesta

    rec.speech_created("respuesta", is_reply=True)
    clock.t += 1.7
    rec.agent_started_speaking("respuesta")
    rec.add(tts(0.4, 20, speech_id="respuesta"))
    rec.flush()

    [line] = read_lines(tmp_path / "2026-12-12.jsonl")
    assert line["total_ms"] == 2550  # 2.0 s hasta la respuesta + 0.55 s, no 0.3 s del aviso
    assert line["tts_ttfb_ms"] == 400
    assert line["tts_chars"] == 50  # los caracteres del aviso sí cuentan para el costo
    assert line["interrupted"] is False


def test_clamped_zero_delays_are_not_measurements(tmp_path: Path):
    """LiveKit recorta a 0 cuando sus anclas están desordenadas: se guarda nulo, no 0 ms."""
    rec = make_recorder(tmp_path, FakeClock())
    rec.user_stopped_speaking()
    rec.add(eou(0.0, 0.0))
    rec.flush()

    [line] = read_lines(tmp_path / "2026-12-12.jsonl")
    assert line["eou_ms"] is None
    assert line["transcript_ms"] is None


def test_llm_reply_without_text_is_counted_not_timed(tmp_path: Path):
    """`ttft` = -1 (p. ej. el thinking agotó `max_tokens`) no es una latencia; se cuenta como respuesta vacía."""
    rec = make_recorder(tmp_path, FakeClock())
    rec.user_stopped_speaking()
    rec.add(llm(-1.0, 1500, 400))
    rec.add(llm(-1.0, 1500, 20, cancelled=True))  # generación anticipada cancelada: no cuenta como vacía
    rec.add(llm(0.6, 1500, 30))
    rec.flush()

    [line] = read_lines(tmp_path / "2026-12-12.jsonl")
    assert line["llm_ttft_ms"] == 600
    assert line["llm_empty_replies"] == 1
    assert line["llm_out_tokens"] == 450  # los tokens sí cuentan para el costo


def test_streaming_stt_request_is_ignored(tmp_path: Path):
    """En un STT en streaming `duration` es 0 y no dice nada de la latencia."""
    rec = make_recorder(tmp_path, FakeClock())
    rec.user_stopped_speaking()
    rec.add(stt_request(0.0, streamed=True))
    rec.flush()

    [line] = read_lines(tmp_path / "2026-12-12.jsonl")
    assert line["stt_request_ms"] is None


def test_wake_sound_delay_goes_to_the_next_turn(tmp_path: Path):
    """RF-07: el tiempo del sonido de despertar se guarda en el turno que sigue."""
    rec = make_recorder(tmp_path, FakeClock())
    rec.wake_sound_played(120)
    rec.user_stopped_speaking()
    rec.user_stopped_speaking()  # el siguiente turno ya no lo lleva
    rec.flush()

    first, second = read_lines(tmp_path / "2026-12-12.jsonl")
    assert first["wake_sound_ms"] == 120
    assert second["wake_sound_ms"] is None


def test_wake_word_interruption_is_marked(tmp_path: Path):
    """ADR-20: el VAD no oye al usuario mientras Tessia responde; la interrupción la avisa el wake word."""
    rec = make_recorder(tmp_path, FakeClock())
    rec.user_stopped_speaking()
    rec.agent_started_speaking()
    rec.reply_interrupted()

    assert rec.current is not None and rec.current.interrupted
