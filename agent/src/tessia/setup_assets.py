"""`uv run tessia-setup`: descarga y genera lo que el agente necesita y no vive en git.

1. Modelos base de openWakeWord (melspectrogram y embedding) en `models/openwakeword/` ($0).
   El modelo de "Oye Tessia" ya viene en el repo (`src/tessia/assets/`).
2. Aviso sin internet, despedidas y bienvenidas con la voz de ElevenLabs en `data/sounds/`
   (gasta caracteres: pide confirmación).
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import openwakeword
from openwakeword import utils as oww_utils

from tessia.config import (
    REPO_ROOT,
    TTS_MODEL_ELEVENLABS,
    WAKE_WORD_FEATURES_DIR,
    ConfigError,
    load_settings,
)
from tessia.offline import OFFLINE_TEXT, offline_audio_path, write_wav
from tessia.phrases import FAREWELLS, GREETINGS

ELEVENLABS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=pcm_24000"
ELEVENLABS_SAMPLE_RATE = 24_000
# ElevenLabs v4 Turbo: $0.04 USD por 1,000 caracteres (https://elevenlabs.io/pricing/api, consultado 2026-11-25).
# En el plan gratuito entra en los 20,000 caracteres del mes.
ELEVENLABS_USD_PER_1K_CHARS = 0.04


def _show(path: Path) -> str:
    """Ruta relativa al repo si está dentro (más corta de leer); si no, la absoluta."""
    return str(path.relative_to(REPO_ROOT)) if path.is_relative_to(REPO_ROOT) else str(path)


def feature_model_urls() -> list[str]:
    """URLs ONNX de los modelos base de openWakeWord (la librería las publica en formato TFLite)."""
    return [m["download_url"].replace(".tflite", ".onnx") for m in openwakeword.FEATURE_MODELS.values()]


def download_wake_word_models() -> None:
    """Solo los modelos base: `oww_utils.download_models([])` bajaría todos los preentrenados."""
    print(f"Modelos base del wake word → {_show(WAKE_WORD_FEATURES_DIR)}/")
    WAKE_WORD_FEATURES_DIR.mkdir(parents=True, exist_ok=True)
    for url in feature_model_urls():
        if not (WAKE_WORD_FEATURES_DIR / url.rsplit("/", 1)[-1]).exists():
            oww_utils.download_file(url, str(WAKE_WORD_FEATURES_DIR))


def synthesize_elevenlabs(text: str, api_key: str, voice_id: str) -> bytes:
    """PCM de 16 bits mono a 24 kHz."""
    request = urllib.request.Request(
        ELEVENLABS_URL.format(voice_id=voice_id),
        data=json.dumps({"text": text, "model_id": TTS_MODEL_ELEVENLABS, "language_code": "es"}).encode(),
        headers={"xi-api-key": api_key, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def voice_assets(data_dir: Path) -> list[tuple[str, Path]]:
    """Frases que se graban con ElevenLabs: (texto, archivo). Aviso sin internet, despedidas y bienvenidas."""
    assets = [(OFFLINE_TEXT, offline_audio_path(data_dir))]
    for phrases in (FAREWELLS, GREETINGS):
        assets += [(text, phrases.audio_path(data_dir, i)) for i, text in enumerate(phrases.texts)]
    return assets


def generate_voice_assets(*, assume_yes: bool, force: bool) -> None:
    """Graba las frases que falten, con una sola confirmación para todo."""
    settings = load_settings()
    pending = [(text, path) for text, path in voice_assets(settings.data_dir) if force or not path.exists()]
    if not pending:
        print(f"Frases grabadas: ya existen en {_show(settings.data_dir / 'sounds')}/; usa --force para regenerarlas.")
        return
    if not settings.elevenlabs_api_key:
        print("Frases grabadas: falta ELEVENLABS_API_KEY; Tessia las dirá con la voz local.")
        return

    chars = sum(len(text) for text, _ in pending)
    cost = chars / 1000 * ELEVENLABS_USD_PER_1K_CHARS
    print(f"Frases con ElevenLabs: {len(pending)} llamadas, {chars} caracteres, ≈ ${cost:.4f} USD")
    for text, _ in pending:
        print(f"  «{text}»")
    if not assume_yes and input("¿Generarlas? [s/N] ").strip().lower() not in {"s", "si", "sí", "y", "yes"}:
        print("  Cancelado; Tessia dirá esas frases con la voz local.")
        return

    for text, path in pending:
        try:
            pcm = synthesize_elevenlabs(text, settings.elevenlabs_api_key, settings.elevenlabs_voice_id)
        except urllib.error.HTTPError as e:
            print(f"  ElevenLabs respondió {e.code}: {e.read().decode(errors='replace')[:300]}", file=sys.stderr)
            raise SystemExit(1) from e
        write_wav(path, pcm, ELEVENLABS_SAMPLE_RATE)
        print(f"  {_show(path)} ({len(pcm) / 2 / ELEVENLABS_SAMPLE_RATE:.1f} s)")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Descarga y genera los recursos locales de Tessia.")
    parser.add_argument("--yes", action="store_true", help="no pedir confirmación antes de gastar")
    parser.add_argument("--force", action="store_true", help="regenerar las frases grabadas aunque existan")
    args = parser.parse_args(argv)

    try:
        download_wake_word_models()
        generate_voice_assets(assume_yes=args.yes, force=args.force)
    except ConfigError as e:
        print(f"Error de configuración: {e}", file=sys.stderr)
        raise SystemExit(1) from e


if __name__ == "__main__":
    main()
