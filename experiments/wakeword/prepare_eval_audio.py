"""Audio largo en español para medir falsos despertares por hora (experimento 02, §4.3).

Descarga fuentes públicas y las une en archivos WAV de 16 kHz (uno por fuente) en `salidas/datos/eval/`:

- MLS español, subconjunto `9_hours` (audiolibros; CC BY 4.0).
- FLEURS `es_419`, partición de prueba (español latinoamericano leído; CC BY 4.0).
- AudioSet, una parte que NO se usó para entrenar (`prepare_background.py` usa las 00 y 01),
  solo los clips etiquetados como música.

Uso:
    .venv/bin/python prepare_eval_audio.py
"""

from __future__ import annotations

import io
import tarfile
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import soundfile as sf
from huggingface_hub import hf_hub_download
from scipy.signal import resample_poly

DATOS = Path(__file__).parent / "salidas" / "datos"
DESTINO = DATOS / "eval"
SAMPLE_RATE = 16_000
PARTE_AUDIOSET = 5  # distinta de las de entrenamiento (00 y 01)
MUSICA = "/m/04rlf"  # etiqueta "Music" de la ontología de AudioSet


def a_16k_mono(audio: np.ndarray, sr: int) -> np.ndarray:
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if sr != SAMPLE_RATE:
        g = np.gcd(sr, SAMPLE_RATE)
        audio = resample_poly(audio, SAMPLE_RATE // g, sr // g)
    return audio.astype(np.float32)


class Escritor:
    """Va agregando audio a un WAV largo, con 0.3 s de silencio entre clips."""

    def __init__(self, nombre: str) -> None:
        self.archivo = sf.SoundFile(DESTINO / f"{nombre}.wav", "w", SAMPLE_RATE, 1, "PCM_16")
        self.segundos = 0.0
        self.pausa = np.zeros(int(0.3 * SAMPLE_RATE), dtype=np.float32)

    def agregar(self, audio: np.ndarray, sr: int) -> None:
        mono = a_16k_mono(audio, sr)
        self.archivo.write(mono)
        self.archivo.write(self.pausa)
        self.segundos += (mono.size + self.pausa.size) / SAMPLE_RATE

    def cerrar(self) -> float:
        self.archivo.close()
        return self.segundos / 3600


def desde_parquet(ruta: str, columna_audio: str, escritor: Escritor, filtro=None) -> None:
    tabla = pq.read_table(ruta)
    filas = tabla.to_pylist()
    for fila in filas:
        if filtro and not filtro(fila):
            continue
        datos, sr = sf.read(io.BytesIO(fila[columna_audio]["bytes"]), dtype="float32")
        escritor.agregar(datos, sr)


def main() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    tmp = DATOS / "descargas_eval"

    mls = Escritor("mls_es_9h")
    ruta = hf_hub_download("facebook/multilingual_librispeech", "spanish/9_hours-00000-of-00001.parquet",
                           repo_type="dataset", local_dir=tmp)
    desde_parquet(ruta, "audio", mls)
    print(f"MLS: {mls.cerrar():.2f} h")

    fleurs = Escritor("fleurs_es_419_test")
    ruta = hf_hub_download("google/fleurs", "data/es_419/audio/test.tar.gz", repo_type="dataset", local_dir=tmp)
    with tarfile.open(ruta) as tar:
        for miembro in tar:
            if miembro.isfile() and miembro.name.endswith(".wav"):
                datos, sr = sf.read(io.BytesIO(tar.extractfile(miembro).read()), dtype="float32")
                fleurs.agregar(datos, sr)
    print(f"FLEURS: {fleurs.cerrar():.2f} h")

    musica = Escritor("audioset_musica")
    ruta = hf_hub_download("agkphysics/AudioSet", f"data/bal_train/{PARTE_AUDIOSET:02d}.parquet",
                           repo_type="dataset", local_dir=tmp)
    columnas = pq.read_schema(ruta).names
    etiquetas = "labels" if "labels" in columnas else columnas[-1]
    desde_parquet(ruta, "audio", musica, filtro=lambda fila: MUSICA in (fila.get(etiquetas) or []))
    print(f"AudioSet música: {musica.cerrar():.2f} h")


if __name__ == "__main__":
    main()
