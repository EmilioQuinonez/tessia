"""Muestras sintéticas para entrenar el wake word (experimento 02, §6 paso 3).

Cada muestra usa una voz al azar (Piper o una mezcla al azar de las voces de Kokoro), un texto al azar
y una velocidad/entonación al azar. Se guardan a 16 kHz, mono, sin silencios largos al inicio ni al final,
en la estructura que espera `openwakeword.train`:

    salidas/clips/<conjunto>/{train,test}/*.wav   (índice de voz y texto en <conjunto>/{train,test}.tsv)

Voces elegidas en la prueba de pronunciación (2026-12-14): las dos `mls` de Piper se descartaron y
`es_AR-daniela` no usa la grafía "Tessia" (la s doble le suena mal).

Uso:
    .venv/bin/python generate_clips.py tessia --n 5000 --split train
    .venv/bin/python generate_clips.py negativos --n 5000 --split train --workers 8
"""

from __future__ import annotations

import argparse
import os
import random
import time
import uuid
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

RAIZ_REPO = Path(__file__).resolve().parents[2]
PIPER_DIR = RAIZ_REPO / "models" / "piper" / "es"
SALIDA = Path(__file__).parent / "salidas" / "clips"
SAMPLE_RATE = 16_000

GRAFIAS = ["Tessia", "Tesia", "Tésia"]

# (archivo .onnx relativo a PIPER_DIR, speaker_id, grafías que pronuncia bien)
VOCES_PIPER = [
    ("es_MX/claude/high/es_MX-claude-high.onnx", None, GRAFIAS),
    ("es_MX-ald-medium.onnx", None, GRAFIAS),
    ("es_AR-daniela-high.onnx", None, ["Tesia", "Tésia"]),
    ("es_ES-carlfm-x_low.onnx", None, GRAFIAS),
    ("es_ES-davefx-medium.onnx", None, GRAFIAS),
    ("es_ES-sharvard-medium.onnx", 0, GRAFIAS),
    ("es_ES-sharvard-medium.onnx", 1, GRAFIAS),
]
VOCES_KOKORO = ["ef_dora", "em_alex", "em_santa"]
PROB_KOKORO = 0.4  # Kokoro tiene 3 voces base, pero las mezclas dan muchas intermedias

# Plantillas con {g} = grafía del nombre. El wake word va al final: openWakeWord aprende a dispararse
# cuando termina la frase.
TEXTOS = {
    "tessia": ["{g}.", "¡{g}!", "¿{g}?", "{g}...", "Oye, {g}.", "Hola, {g}.", "Bueno, {g}.", "A ver, {g}."],
    "oye_tessia": ["Oye, {g}.", "¡Oye, {g}!", "Oye {g}.", "¿Oye, {g}?", "Oye, {g}..."],
    # Negativas parecidas para entrenar. NO repetir las frases trampa del anexo A (esas solo miden).
    "negativos": [
        "Vanesa.", "Melisa.", "Clarisa.", "Marisa.", "Larisa.", "Teresita.", "Tere.", "Tita.", "Nerea.",
        "Andrea.", "Tomasa.", "Estefanía.", "Esteban.", "Vanessa ya llegó.", "Marisa, ven.",
        "La terapia es mañana.", "Una tercia de ases.", "El teclado no sirve.", "Se mojó el techo.",
        "Compré tela azul.", "Cambia de tema.", "Temía llegar tarde.", "Venía cansado.", "Ya decidía.",
        "Qué dicha.", "Estaba tenso.", "Voy con prisa.", "Me dio risa.", "Ponte la camisa.",
        "La mesa está puesta.", "Una fresa.", "Qué sorpresa.", "La princesa duerme.", "Una cerveza fría.",
        "Qué pereza.", "Te siento lejos.", "Te sigo.", "Te cito a las tres.", "Es su tía.", "Este día.",
        "La estación de tren.", "El desierto.", "Con tesón.", "La estancia.", "Tecnología.",
        "Oye.", "¡Oye!", "Oye, oye.", "Oye, mira.", "Oye, tú.", "Oye, sí.", "Oye, Vanesa.", "Oye, Melisa.",
        "Oye, Tere.", "Oye, la mesa.", "Oye, ¿tienes tiempo?", "Hoy es día de pago.",
    ],
    # Ronda 2 (2026-12-15): en la prueba en vivo "Oye Tessia" despertó con "oye, te decía", "oye, Tesla"
    # y "oye, te sirvo". Se agrega la familia "oye, te…". NO incluye esas 3 frases, ni las de la lista de
    # prueba en vivo, ni las del anexo A, para poder volver a probarlas sin trampa.
    "negativos_oye_te": [
        "Oye, te digo una cosa.", "Oye, te paso la sal.", "Oye, te llamo al rato.", "Oye, te encargo las llaves.",
        "Oye, te quiero preguntar algo.", "Oye, te ves cansado.", "Oye, te traje pan.", "Oye, te toca lavar los trastes.",
        "Oye, te mandé un mensaje.", "Oye, te espero abajo.", "Oye, te lo dejo en la mesa.", "Oye, te busca tu mamá.",
        "Oye, te hablan por teléfono.", "Oye, te quedó muy rico.", "Oye, te presto mi cargador.", "Oye, te veo mañana.",
        "Oye, te dejé la comida.", "Oye, te estaba buscando.", "Oye, te estás tardando.", "Oye, te cuento algo.",
        "Oye, te lo juro.", "Oye, te pregunto una cosa.", "Oye, te salió bien.", "Oye, te sentaste en mi lugar.",
        "Oye, ¿te sabes la canción?", "Oye, te sale caro.", "Oye, te escuché.", "Oye, te equivocaste.",
        "Oye, te está sonando el celular.", "Oye, te estoy hablando.", "Oye, te seguí.", "Oye, te sacaste un diez.",
        "Oye, te cité a las cinco.", "Oye, te secaste el pelo.", "Hoy te ves bien.", "Hoy te toca a ti.",
        "Hoy te llamo.", "O sea, te digo.", "Oiga, ¿te ayudo?", "Oye, te estás riendo.",
    ],
}

_piper: dict[str, object] = {}
_kokoro = None


def piper(ruta: str):
    from piper_tts import PiperVoice

    if ruta not in _piper:
        _piper[ruta] = PiperVoice.load(str(PIPER_DIR / ruta))
    return _piper[ruta]


def kokoro():
    global _kokoro
    if _kokoro is None:
        import torch
        from kokoro import KPipeline

        torch.set_num_threads(1)
        _kokoro = KPipeline(lang_code="e", repo_id="hexgrad/Kokoro-82M")
    return _kokoro


def recortar_silencio(audio: np.ndarray, margen_ms: int = 60, umbral_db: float = -35.0) -> np.ndarray:
    """Quita el silencio del inicio y del final (relativo al pico), dejando un margen corto."""
    if audio.size == 0:
        return audio
    umbral = np.abs(audio).max() * 10 ** (umbral_db / 20)
    sonido = np.flatnonzero(np.abs(audio) > umbral)
    if sonido.size == 0:
        return audio
    margen = int(SAMPLE_RATE * margen_ms / 1000)
    return audio[max(0, sonido[0] - margen) : sonido[-1] + margen]


def a_16k(audio: np.ndarray, sr: int) -> np.ndarray:
    if sr == SAMPLE_RATE:
        return audio
    g = np.gcd(sr, SAMPLE_RATE)
    return resample_poly(audio, SAMPLE_RATE // g, sr // g).astype(np.float32)


def texto_para(conjunto: str, grafias: list[str], rng: random.Random) -> str:
    return rng.choice(TEXTOS[conjunto]).format(g=rng.choice(grafias))


def sintetizar(conjunto: str, rng: random.Random) -> tuple[np.ndarray, str, str]:
    if rng.random() < PROB_KOKORO:
        import torch

        pipe = kokoro()
        pesos = np.random.default_rng(rng.getrandbits(32)).dirichlet([0.7] * len(VOCES_KOKORO))
        voz = sum(float(w) * pipe.load_voice(v) for w, v in zip(pesos, VOCES_KOKORO, strict=True))
        texto = texto_para(conjunto, GRAFIAS, rng)
        with torch.no_grad():
            partes = [np.asarray(a, dtype=np.float32) for _, _, a in pipe(texto, voice=voz, speed=rng.uniform(0.8, 1.2))]
        etiqueta = "kokoro " + "+".join(f"{v}:{w:.2f}" for v, w in zip(VOCES_KOKORO, pesos, strict=True))
        return a_16k(np.concatenate(partes), 24_000), texto, etiqueta

    from piper_tts import SynthesisConfig

    ruta, speaker, grafias = rng.choice(VOCES_PIPER)
    texto = texto_para(conjunto, grafias, rng)
    config = SynthesisConfig(
        speaker_id=speaker,
        length_scale=rng.uniform(0.8, 1.3),
        noise_scale=rng.uniform(0.4, 0.9),
        noise_w_scale=rng.uniform(0.5, 1.0),
    )
    chunks = list(piper(ruta).synthesize(texto, syn_config=config))
    audio = np.concatenate([c.audio_float_array for c in chunks])
    return a_16k(audio, chunks[0].sample_rate), texto, f"piper {Path(ruta).stem}#{speaker}"


def trabajador(args: tuple[str, Path, int, int]) -> list[str]:
    conjunto, destino, n, semilla = args
    rng = random.Random(semilla)
    filas = []
    for _ in range(n):
        audio, texto, voz = sintetizar(conjunto, rng)
        audio = recortar_silencio(audio)
        audio = audio / max(np.abs(audio).max(), 1e-6) * rng.uniform(0.3, 0.9)
        nombre = f"{uuid.uuid4().hex}.wav"
        sf.write(destino / nombre, audio, SAMPLE_RATE, subtype="PCM_16")
        filas.append(f"{nombre}\t{voz}\t{texto}")
    return filas


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("conjunto", choices=list(TEXTOS))
    parser.add_argument("--n", type=int, required=True, help="número de muestras")
    parser.add_argument("--split", choices=["train", "test"], required=True)
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 3))
    parser.add_argument("--semilla", type=int, default=None)
    args = parser.parse_args()

    destino = SALIDA / args.conjunto / args.split
    destino.mkdir(parents=True, exist_ok=True)
    base = args.semilla if args.semilla is not None else random.randrange(2**31)
    porciones = [args.n // args.workers + (1 if i < args.n % args.workers else 0) for i in range(args.workers)]
    tareas = [(args.conjunto, destino, n, base + i) for i, n in enumerate(porciones) if n]

    inicio = time.time()
    with Pool(len(tareas)) as pool:
        filas = [f for parte in pool.map(trabajador, tareas) for f in parte]
    # El índice va fuera de la carpeta de WAV: openwakeword.train cuenta las muestras con os.listdir
    with open(destino.parent / f"{args.split}.tsv", "a", encoding="utf-8") as indice:
        indice.write("\n".join(filas) + "\n")
    print(f"{len(filas)} muestras de '{args.conjunto}' ({args.split}) en {time.time() - inicio:.0f} s → {destino}")


if __name__ == "__main__":
    main()
