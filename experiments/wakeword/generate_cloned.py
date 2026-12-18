"""Muestras de "Oye Tessia" con voces clonadas en español (experimento 02, ronda 3, §11.10).

Cada muestra: un hablante de OpenSLR al azar (Colombia o Venezuela), uno de sus clips como referencia,
un texto de "Oye Tessia" al azar y una velocidad al azar. Motores: XTTS-v2 (CPU) y F5-TTS en español (MPS),
que pueden correr a la vez. Después se filtran con Whisper y se arma el conjunto `oye_tessia_r3`
(mitad clonadas, mitad de la ronda 1) para `train.sh`.

Hablantes de test: 2 por carpeta (8 de 56) quedan fuera del entrenamiento.

Uso (desde experiments/wakeword/):
    .venv-tts/bin/python generate_cloned.py generar --motor xtts --n 1900 --split train
    .venv-tts/bin/python generate_cloned.py generar --motor f5 --n 950 --split train
    (y lo mismo con --split test)
    ../voz/.venv/bin/python generate_cloned.py filtrar      # mlx-whisper
    .venv-tts/bin/python generate_cloned.py rescatar        # si cambia la regla de `acepta`
    .venv-tts/bin/python generate_cloned.py armar
    POS=oye_tessia_r3 NEG=negativos_r2 ./train.sh oye_tessia_r3
"""

from __future__ import annotations

import argparse
import os
import random
import re
import shutil
import time
import uuid
from pathlib import Path

import numpy as np
import soundfile as sf

from clone_test import OPENSLR, leer_indice  # también fija HF_HOME, TTS_HOME y el respaldo de MPS
from generate_clips import SAMPLE_RATE, TEXTOS, a_16k, recortar_silencio

AQUI = Path(__file__).parent
CLIPS = AQUI / "salidas" / "clips"
SEMILLA = 2026
HABLANTES_TEST_POR_CARPETA = 2
DURACION_REF = (3.0, 10.0)
GRAFIAS = ["Tesia", "Tessia"]  # las dos que se probaron en clone_test.py
DURACION_MAX = 2.5  # segundos, ya recortada: más es casi seguro una alucinación

# "Oye, Tesia" como lo puede escribir Whisper, comparado sin espacios ni puntuación: a veces junta las palabras
# ("O yetesia", "Ojetesia", "Olletesia") o cambia la s ("Oye, texia"). "Oye, te decía" NO pasa: si suena así,
# como positiva confundiría al modelo con la frase trampa.
RE_OYE_TESIA = re.compile(r"(o[iyj]e|olle)te{1,2}[szcx]{1,2}[ií]a")


def acepta(texto: str, duracion: float) -> bool:
    normal = re.sub(r"[^a-záéíóúñ]", "", texto.lower())
    return duracion <= DURACION_MAX and bool(RE_OYE_TESIA.search(normal))


def hablantes() -> dict[str, dict[str, list[tuple[str, str]]]]:
    """{split: {hablante: [(wav, texto), ...]}} con clips de duración útil como referencia."""
    rng = random.Random(SEMILLA)
    resultado: dict[str, dict[str, list[tuple[str, str]]]] = {"train": {}, "test": {}}
    for carpeta in sorted(p for p in OPENSLR.iterdir() if p.is_dir()):
        por_hablante: dict[str, list[tuple[str, str]]] = {}
        for hablante, wav, texto in leer_indice(carpeta):
            por_hablante.setdefault(f"{carpeta.name.removeprefix('es_')}_{hablante}", []).append((wav, texto))
        claves = sorted(por_hablante)
        rng.shuffle(claves)
        for i, clave in enumerate(claves):
            split = "test" if i < HABLANTES_TEST_POR_CARPETA else "train"
            resultado[split][clave] = por_hablante[clave]
    return resultado


# ---------- generar ----------


def cargar_xtts():
    os.environ.setdefault("COQUI_TOS_AGREED", "1")  # acepta la CPML (uso no comercial)
    from TTS.api import TTS

    tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cpu")

    def sintetizar(texto, ref, _texto_ref, rng):
        wav = tts.tts(text=texto, speaker_wav=ref, language="es", speed=rng.uniform(0.85, 1.15))
        return np.asarray(wav, dtype=np.float32), tts.synthesizer.output_sample_rate

    return sintetizar


def cargar_f5():
    import torch
    from f5_tts.api import F5TTS
    from f5_tts.infer.utils_infer import preprocess_ref_audio_text
    from huggingface_hub import hf_hub_download

    ckpt = hf_hub_download("jpgallegoar/F5-Spanish", "model_1250000.safetensors")
    vocab = hf_hub_download("jpgallegoar/F5-Spanish", "vocab.txt")
    dispositivo = "mps" if torch.backends.mps.is_available() else "cpu"
    modelo = F5TTS(model="F5TTS_Base", ckpt_file=ckpt, vocab_file=vocab, device=dispositivo)
    callar = lambda *_: None  # noqa: E731

    def sintetizar(texto, ref, texto_ref, rng):
        # Duración fija (ver clone_test.py): referencia preprocesada + ~1.15 s con variación de velocidad
        ref_lista, _ = preprocess_ref_audio_text(ref, texto_ref, show_info=callar)
        objetivo = 1.15 * rng.uniform(0.85, 1.2)
        wav, sr, _ = modelo.infer(
            ref, texto_ref, texto, show_info=callar, seed=rng.randrange(2**31),
            fix_duration=sf.info(ref_lista).duration + objetivo,
        )
        return np.asarray(wav, dtype=np.float32), sr

    return sintetizar


def generar(motor: str, n: int, split: str, semilla: int | None) -> None:
    rng = random.Random(semilla if semilla is not None else random.randrange(2**31))
    pool = hablantes()[split]
    # Solo clips con duración útil de referencia (se mide una vez por clip elegido)
    sintetizar = {"xtts": cargar_xtts, "f5": cargar_f5}[motor]()
    destino = CLIPS / f"clonadas_{motor}" / split
    destino.mkdir(parents=True, exist_ok=True)
    indice = open(destino.parent / f"{split}.tsv", "a", encoding="utf-8")  # noqa: SIM115
    claves = sorted(pool)
    inicio = time.time()
    hechas = 0
    while hechas < n:
        hablante = rng.choice(claves)
        wav_ref, texto_ref = rng.choice(pool[hablante])
        if not DURACION_REF[0] <= sf.info(wav_ref).duration <= DURACION_REF[1]:
            continue
        texto = rng.choice(TEXTOS["oye_tessia"]).format(g=rng.choice(GRAFIAS))
        try:
            audio, sr = sintetizar(texto, wav_ref, texto_ref, rng)
        except Exception as e:  # una referencia rara no debe tumbar una corrida de una hora
            print(f"  error con {hablante} ({Path(wav_ref).name}): {e}")
            continue
        audio = recortar_silencio(a_16k(audio.reshape(-1), sr))
        audio = audio / max(float(np.abs(audio).max()), 1e-6) * rng.uniform(0.3, 0.9)
        nombre = f"{uuid.uuid4().hex}.wav"
        sf.write(destino / nombre, audio, SAMPLE_RATE, subtype="PCM_16")
        indice.write(f"{nombre}\t{motor} {hablante} {Path(wav_ref).stem}\t{texto}\n")
        indice.flush()
        hechas += 1
        if hechas % 100 == 0:
            ritmo = (time.time() - inicio) / hechas
            print(f"{motor} {split}: {hechas}/{n} ({ritmo:.1f} s por muestra, faltan ~{ritmo * (n - hechas) / 60:.0f} min)")
    indice.close()
    print(f"{motor} {split}: {n} muestras en {(time.time() - inicio) / 60:.0f} min → {destino}")


# ---------- filtrar ----------


def filtrar() -> None:
    import mlx_whisper

    modelo = "mlx-community/whisper-large-v3-turbo"
    for carpeta in sorted(CLIPS.glob("clonadas_*/*")):
        if not carpeta.is_dir() or carpeta.name not in ("train", "test"):
            continue
        rechazadas = carpeta.parent / f"rechazadas_{carpeta.name}"
        rechazadas.mkdir(exist_ok=True)
        registro = open(carpeta.parent / f"filtro_{carpeta.name}.tsv", "a", encoding="utf-8")  # noqa: SIM115
        wavs = sorted(carpeta.glob("*.wav"))
        malas = 0
        for wav in wavs:
            duracion = sf.info(wav).duration
            texto = mlx_whisper.transcribe(str(wav), path_or_hf_repo=modelo, language="es")["text"].strip()
            ok = acepta(texto, duracion)
            registro.write(f"{wav.name}\t{'ok' if ok else 'mal'}\t{duracion:.2f}\t{texto}\n")
            if not ok:
                shutil.move(wav, rechazadas / wav.name)
                malas += 1
        registro.close()
        print(f"{carpeta.relative_to(CLIPS)}: {len(wavs) - malas} buenas, {malas} rechazadas de {len(wavs)}")


def rescatar() -> None:
    """Vuelve a aplicar `acepta` a las transcripciones guardadas, sin correr Whisper otra vez."""
    for registro in sorted(CLIPS.glob("clonadas_*/filtro_*.tsv")):
        split = registro.stem.removeprefix("filtro_")
        buenas, rechazadas = registro.parent / split, registro.parent / f"rechazadas_{split}"
        filas, movidas = [], 0
        for linea in registro.read_text(encoding="utf-8").splitlines():
            nombre, veredicto, duracion, texto = linea.split("\t", 3)
            nuevo = "ok" if acepta(texto, float(duracion)) else "mal"
            if nuevo != veredicto:
                origen, destino = (rechazadas, buenas) if nuevo == "ok" else (buenas, rechazadas)
                shutil.move(origen / nombre, destino / nombre)
                movidas += 1
            filas.append(f"{nombre}\t{nuevo}\t{duracion}\t{texto}")
        registro.write_text("\n".join(filas) + "\n", encoding="utf-8")
        ok = sum(f.split("\t")[1] == "ok" for f in filas)
        print(f"{registro.parent.name}/{split}: {ok} buenas de {len(filas)} ({movidas} cambiaron)")


# ---------- armar ----------


def enlazar(origenes: list[Path], destino: Path) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    for wav in origenes:
        (destino / wav.name).symlink_to(wav.resolve())


def armar(n_total: int, n_xtts: int, n_f5: int, n_test_r1: int) -> None:
    rng = random.Random(SEMILLA)
    salida = CLIPS / "oye_tessia_r3"
    if salida.exists():
        shutil.rmtree(salida)
    resumen = []
    for split in ("train", "test"):
        xtts = sorted((CLIPS / "clonadas_xtts" / split).glob("*.wav"))
        f5 = sorted((CLIPS / "clonadas_f5" / split).glob("*.wav"))
        r1 = sorted((CLIPS / "oye_tessia" / split).glob("*.wav"))
        for lista in (xtts, f5, r1):
            rng.shuffle(lista)
        if split == "train":
            xtts, f5 = xtts[:n_xtts], f5[:n_f5]
            r1 = r1[: n_total - len(xtts) - len(f5)]  # si el filtro dejó menos, se completa con la ronda 1
        else:
            r1 = r1[:n_test_r1]
        enlazar(xtts + f5 + r1, salida / split)
        resumen.append(f"{split}: {len(xtts)} XTTS + {len(f5)} F5 + {len(r1)} ronda 1 = {len(xtts) + len(f5) + len(r1)}")
    print("\n".join(resumen))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="paso", required=True)
    g = sub.add_parser("generar")
    g.add_argument("--motor", choices=["xtts", "f5"], required=True)
    g.add_argument("--n", type=int, required=True)
    g.add_argument("--split", choices=["train", "test"], required=True)
    g.add_argument("--semilla", type=int, default=None)
    sub.add_parser("filtrar")
    sub.add_parser("rescatar", help="reaplica el filtro a las transcripciones guardadas")
    a = sub.add_parser("armar")
    a.add_argument("--n-total", type=int, default=5000)
    a.add_argument("--n-xtts", type=int, default=1700)
    a.add_argument("--n-f5", type=int, default=800)
    a.add_argument("--n-test-r1", type=int, default=500)
    args = parser.parse_args()
    if args.paso == "generar":
        generar(args.motor, args.n, args.split, args.semilla)
    elif args.paso == "filtrar":
        filtrar()
    elif args.paso == "rescatar":
        rescatar()
    else:
        armar(args.n_total, args.n_xtts, args.n_f5, args.n_test_r1)


if __name__ == "__main__":
    main()
