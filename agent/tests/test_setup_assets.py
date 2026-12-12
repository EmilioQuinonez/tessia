"""`tessia-setup`: no gasta en ElevenLabs sin confirmación (convenciones §6)."""

from pathlib import Path

import pytest

from tessia import setup_assets
from tessia.offline import OFFLINE_TEXT, offline_audio_path

ENV = {"ANTHROPIC_API_KEY": "sk-test", "ELEVENLABS_API_KEY": "el-test"}


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for key, value in {**ENV, "TESSIA_DATA_DIR": str(tmp_path)}.items():
        monkeypatch.setenv(key, value)
    return tmp_path


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    made: list[str] = []

    def fake_synthesize(text: str, api_key: str, voice_id: str) -> bytes:
        made.append(text)
        return b"\x00\x00" * 2400

    monkeypatch.setattr(setup_assets, "synthesize_elevenlabs", fake_synthesize)
    return made


def test_shows_cost_and_does_not_spend_if_user_says_no(data_dir, calls, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda prompt: "n")

    setup_assets.generate_offline_audio(assume_yes=False, force=False)

    out = capsys.readouterr().out
    assert f"{len(OFFLINE_TEXT)} caracteres" in out and "USD" in out
    assert calls == []
    assert not offline_audio_path(data_dir).exists()


def test_generates_after_confirmation(data_dir, calls, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "sí")

    setup_assets.generate_offline_audio(assume_yes=False, force=False)

    assert calls == [OFFLINE_TEXT]
    assert offline_audio_path(data_dir).exists()


def test_does_not_regenerate_existing_audio(data_dir, calls):
    setup_assets.generate_offline_audio(assume_yes=True, force=False)
    setup_assets.generate_offline_audio(assume_yes=True, force=False)

    assert len(calls) == 1


def test_without_elevenlabs_key_does_not_call(data_dir, calls, monkeypatch, capsys):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "")

    setup_assets.generate_offline_audio(assume_yes=True, force=False)

    assert calls == []
    assert "voz local" in capsys.readouterr().out
