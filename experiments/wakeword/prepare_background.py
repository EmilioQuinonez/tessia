"""Ruido de fondo para el aumento de datos (experimento 02, §6 paso 1).

Descarga partes del conjunto balanceado de AudioSet (clips de 10 s de YouTube con ruidos, voces y música;
metadatos CC BY 4.0) y las guarda como WAV de 16 kHz mono en `salidas/datos/fondo/`.
Es la misma fuente que usa el cuaderno de entrenamiento de openWakeWord.

Uso:
    .venv/bin/python prepare_background.py --partes 2
"""

from __future__ import annotations

import argparse
import io
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import soundfile as sf
from huggingface_hub import hf_hub_download
from scipy.signal import resample_poly

DATOS = Path(__file__).parent / "salidas" / "datos"
DESTINO = DATOS / "fondo"
SAMPLE_RATE = 16_000


def a_16k_mono(audio: np.ndarray, sr: int) -> np.ndarray:
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if sr != SAMPLE_RATE:
        g = np.gcd(sr, SAMPLE_RATE)
        audio = resample_poly(audio, SAMPLE_RATE // g, sr // g)
    return audio.astype(np.float32)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--partes", type=int, default=2)
    args = parser.parse_args()
    DESTINO.mkdir(parents=True, exist_ok=True)

    total_s = 0.0
    errores = 0
    for i in range(args.partes):
        ruta = hf_hub_download(
            "agkphysics/AudioSet", f"data/bal_train/{i:02d}.parquet", repo_type="dataset", local_dir=DATOS / "audioset"
        )
        tabla = pq.read_table(ruta, columns=["video_id", "audio"])
        for video_id, audio in zip(tabla.column("video_id").to_pylist(), tabla.column("audio").to_pylist(), strict=True):
            try:
                datos, sr = sf.read(io.BytesIO(audio["bytes"]), dtype="float32")
            except Exception:  # algunos clips vienen dañados o vacíos
                errores += 1
                continue
            mono = a_16k_mono(datos, sr)
            if mono.size < SAMPLE_RATE:  # menos de 1 s no sirve
                continue
            sf.write(DESTINO / f"{video_id}.wav", mono, SAMPLE_RATE, subtype="PCM_16")
            total_s += mono.size / SAMPLE_RATE
        Path(ruta).unlink()  # el parquet ya no hace falta
        print(f"parte {i:02d} lista: {total_s / 3600:.2f} h acumuladas, {errores} clips con error")


if __name__ == "__main__":
    main()
