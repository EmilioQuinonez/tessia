from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from tessia.config import DEFAULT_ELEVENLABS_VOICE_ID, DEFAULT_LLM_MODEL, ConfigError, load_settings

BASE_ENV = {"ANTHROPIC_API_KEY": "sk-test"}


def test_defaults_to_kokoro_without_paid_tts():
    settings = load_settings(BASE_ENV)

    assert settings.tts_provider == "kokoro"
    assert settings.elevenlabs_api_key is None
    assert settings.elevenlabs_voice_id == DEFAULT_ELEVENLABS_VOICE_ID
    assert settings.llm_model == DEFAULT_LLM_MODEL
    assert settings.dev_log is False
    assert settings.timezone is None  # la del sistema


def test_missing_anthropic_key_fails_early():
    with pytest.raises(ConfigError, match="ANTHROPIC_API_KEY"):
        load_settings({"ANTHROPIC_API_KEY": "  "})


def test_elevenlabs_requires_its_key():
    """RN-07: un servicio de pago solo se usa si está configurado."""
    with pytest.raises(ConfigError, match="ELEVENLABS_API_KEY"):
        load_settings({**BASE_ENV, "TTS_PROVIDER": "elevenlabs"})


def test_elevenlabs_with_key():
    settings = load_settings({**BASE_ENV, "TTS_PROVIDER": "ElevenLabs", "ELEVENLABS_API_KEY": "el-test"})

    assert settings.tts_provider == "elevenlabs"
    assert settings.elevenlabs_api_key == "el-test"


def test_stt_defaults_to_whisper():
    assert load_settings(BASE_ENV).stt_provider == "whisper"


def test_scribe_requires_elevenlabs_key():
    with pytest.raises(ConfigError, match="ELEVENLABS_API_KEY"):
        load_settings({**BASE_ENV, "STT_PROVIDER": "scribe"})


def test_scribe_with_key():
    settings = load_settings({**BASE_ENV, "STT_PROVIDER": "Scribe", "ELEVENLABS_API_KEY": "el-test"})

    assert settings.stt_provider == "scribe"


def test_unknown_stt_provider_is_rejected():
    with pytest.raises(ConfigError, match="STT_PROVIDER"):
        load_settings({**BASE_ENV, "STT_PROVIDER": "deepgram"})


def test_unknown_tts_provider_is_rejected():
    with pytest.raises(ConfigError, match="TTS_PROVIDER"):
        load_settings({**BASE_ENV, "TTS_PROVIDER": "piper"})


@pytest.mark.parametrize("value", ["1", "true", "sí", "SI"])
def test_dev_log_flag(value):
    assert load_settings({**BASE_ENV, "TESSIA_DEV_LOG": value}).dev_log is True


def test_data_dirs_follow_data_dir(tmp_path: Path):
    settings = load_settings({**BASE_ENV, "TESSIA_DATA_DIR": str(tmp_path)})

    assert settings.metrics_dir == tmp_path / "metrics"
    assert settings.dev_log_dir == tmp_path / "dev_logs"


def test_timezone_from_env():
    settings = load_settings({**BASE_ENV, "TESSIA_TIMEZONE": "America/Mexico_City"})

    assert settings.timezone == ZoneInfo("America/Mexico_City")


def test_invalid_timezone_fails_early():
    with pytest.raises(ConfigError, match="TESSIA_TIMEZONE"):
        load_settings({**BASE_ENV, "TESSIA_TIMEZONE": "Mexico/Ciudad_Inventada"})


def test_llm_defaults_think_and_cache():
    settings = load_settings(BASE_ENV)

    assert settings.llm_thinking == "adaptive"
    assert settings.llm_cache is True


def test_llm_thinking_can_be_disabled():
    assert load_settings({**BASE_ENV, "LLM_THINKING": "Disabled"}).llm_thinking == "disabled"


def test_invalid_llm_thinking_fails_early():
    with pytest.raises(ConfigError, match="LLM_THINKING"):
        load_settings({**BASE_ENV, "LLM_THINKING": "mucho"})


@pytest.mark.parametrize(("value", "expected"), [("0", False), ("no", False), ("1", True), ("", True)])
def test_llm_cache_flag(value, expected):
    assert load_settings({**BASE_ENV, "LLM_CACHE": value}).llm_cache is expected


def test_location_is_optional():
    """RI-04: sin ubicación Tessia arranca igual y pregunta la ciudad."""
    assert load_settings(BASE_ENV).location is None
    assert load_settings({**BASE_ENV, "TESSIA_LOCATION": "  "}).location is None
    assert load_settings({**BASE_ENV, "TESSIA_LOCATION": " Puebla, Puebla "}).location == "Puebla, Puebla"
