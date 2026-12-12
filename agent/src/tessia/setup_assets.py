"""`uv run tessia-setup`: descarga y genera lo que el agente necesita y no vive en git.

1. Modelos de openWakeWord ("hey jarvis") en `models/openwakeword/` ($0).
2. Aviso sin internet con la voz de ElevenLabs en `data/sounds/` (gasta caracteres: pide confirmación).
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

from openwakeword import utils as oww_utils

from tessia.config import (
    REPO_ROOT,
    TTS_MODEL_ELEVENLABS,
    WAKE_WORD_MODELS_DIR,
    ConfigError,
    load_settings,
)
from tessia.offline import OFFLINE_TEXT, offline_audio_path, write_wav

# Nombre con el que openWakeWord publica el modelo preentrenado
OWW_DOWNLOAD_NAME = "hey_jarvis"

ELEVENLABS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=pcm_24000"
ELEVENLABS_SAMPLE_RATE = 24_000
# ElevenLabs v4 Turbo: $0.04 USD por 1,000 caracteres (https://elevenlabs.io/pricing/api, consultado 2026-11-25).
# En el plan gratuito entra en los 20,000 caracteres del mes.
ELEVENLABS_USD_PER_1K_CHARS = 0.04


def _show(path: Path) -> str:
    """Ruta relativa al repo si está dentro (más corta de leer); si no, la absoluta."""
    return str(path.relative_to(REPO_ROOT)) if path.is_relative_to(REPO_ROOT) else str(path)


def download_wake_word_models() -> None:
    print(f"Modelos del wake word → {_show(WAKE_WORD_MODELS_DIR)}/")
    oww_utils.download_models([OWW_DOWNLOAD_NAME], target_directory=str(WAKE_WORD_MODELS_DIR))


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


def generate_offline_audio(*, assume_yes: bool, force: bool) -> None:
    settings = load_settings()
    path = offline_audio_path(settings.data_dir)
    if path.exists() and not force:
        print(f"Aviso sin internet: ya existe ({_show(path)}); usa --force para regenerarlo.")
        return
    if not settings.elevenlabs_api_key:
        print("Aviso sin internet: falta ELEVENLABS_API_KEY; Tessia usará la voz local para ese aviso.")
        return

    chars = len(OFFLINE_TEXT)
    cost = chars / 1000 * ELEVENLABS_USD_PER_1K_CHARS
    print(f"Aviso sin internet con ElevenLabs: 1 llamada, {chars} caracteres, ≈ ${cost:.4f} USD")
    print(f"  Texto: «{OFFLINE_TEXT}»")
    if not assume_yes and input("¿Generarlo? [s/N] ").strip().lower() not in {"s", "si", "sí", "y", "yes"}:
        print("  Cancelado; Tessia usará la voz local para ese aviso.")
        return

    try:
        pcm = synthesize_elevenlabs(OFFLINE_TEXT, settings.elevenlabs_api_key, settings.elevenlabs_voice_id)
    except urllib.error.HTTPError as e:
        print(f"  ElevenLabs respondió {e.code}: {e.read().decode(errors='replace')[:300]}", file=sys.stderr)
        raise SystemExit(1) from e
    write_wav(path, pcm, ELEVENLABS_SAMPLE_RATE)
    print(f"  Guardado en {_show(path)} ({len(pcm) / 2 / ELEVENLABS_SAMPLE_RATE:.1f} s de audio)")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Descarga y genera los recursos locales de Tessia.")
    parser.add_argument("--yes", action="store_true", help="no pedir confirmación antes de gastar")
    parser.add_argument("--force", action="store_true", help="regenerar el aviso sin internet aunque exista")
    args = parser.parse_args(argv)

    try:
        download_wake_word_models()
        generate_offline_audio(assume_yes=args.yes, force=args.force)
    except ConfigError as e:
        print(f"Error de configuración: {e}", file=sys.stderr)
        raise SystemExit(1) from e


if __name__ == "__main__":
    main()
