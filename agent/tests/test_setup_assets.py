"""`tessia-setup`: no gasta en ElevenLabs sin confirmación (convenciones §6)."""

from pathlib import Path

import pytest

from tessia import setup_assets
from tessia.offline import OFFLINE_TEXT, offline_audio_path
from tessia.phrases import FAREWELLS, GREETINGS

ALL_TEXTS = [OFFLINE_TEXT, *FAREWELLS.texts, *GREETINGS.texts]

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

    setup_assets.generate_voice_assets(assume_yes=False, force=False)

    out = capsys.readouterr().out
    total = sum(len(text) for text in ALL_TEXTS)
    assert f"{len(ALL_TEXTS)} llamadas, {total} caracteres" in out and "USD" in out
    assert calls == []
    assert not offline_audio_path(data_dir).exists()


def test_generates_after_confirmation(data_dir, calls, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "sí")

    setup_assets.generate_voice_assets(assume_yes=False, force=False)

    assert calls == ALL_TEXTS
    assert offline_audio_path(data_dir).exists()
    for phrases in (FAREWELLS, GREETINGS):
        assert all(phrases.audio_path(data_dir, i).exists() for i in range(len(phrases.texts)))


def test_does_not_regenerate_existing_audio(data_dir, calls):
    setup_assets.generate_voice_assets(assume_yes=True, force=False)
    setup_assets.generate_voice_assets(assume_yes=True, force=False)

    assert len(calls) == len(ALL_TEXTS)


def test_only_generates_missing_phrases(data_dir, calls):
    setup_assets.generate_voice_assets(assume_yes=True, force=False)
    GREETINGS.audio_path(data_dir, 2).unlink()
    calls.clear()

    setup_assets.generate_voice_assets(assume_yes=True, force=False)

    assert calls == [GREETINGS.texts[2]]


def test_without_elevenlabs_key_does_not_call(data_dir, calls, monkeypatch, capsys):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "")

    setup_assets.generate_voice_assets(assume_yes=True, force=False)

    assert calls == []
    assert "voz local" in capsys.readouterr().out


def test_wake_word_setup_downloads_only_the_base_models(tmp_path, monkeypatch):
    """`download_models([])` de openWakeWord bajaría todos los modelos preentrenados; solo hacen falta dos."""
    monkeypatch.setattr(setup_assets, "WAKE_WORD_FEATURES_DIR", tmp_path)
    downloaded: list[str] = []
    monkeypatch.setattr(setup_assets.oww_utils, "download_file", lambda url, target: downloaded.append(url))

    setup_assets.download_wake_word_models()

    assert sorted(u.rsplit("/", 1)[-1] for u in downloaded) == ["embedding_model.onnx", "melspectrogram.onnx"]


def test_wake_word_setup_skips_models_already_there(tmp_path, monkeypatch):
    monkeypatch.setattr(setup_assets, "WAKE_WORD_FEATURES_DIR", tmp_path)
    for name in ("embedding_model.onnx", "melspectrogram.onnx"):
        (tmp_path / name).touch()
    monkeypatch.setattr(setup_assets.oww_utils, "download_file", lambda url, target: pytest.fail(f"descargó {url}"))

    setup_assets.download_wake_word_models()
