"""Graba las pruebas con voz real (experimento 02, §4.1 y §4.2).

Muestra qué decir, graba mientras se mantiene la toma (Enter para empezar, Enter para terminar) y guarda
cada toma a 16 kHz en `recordings/exp02/` (fuera de git; nunca sale de la Mac ni se usa para entrenar).
Si se interrumpe, al volver a correrlo sigue donde se quedó.

Orden: primero todo lo que va sin música; al final pide poner música en una bocina.

Uso:
    .venv/bin/python record.py --dispositivos     # lista micrófonos
    .venv/bin/python record.py                    # usa el que tenga "AirPods" en el nombre
    .venv/bin/python record.py --mic 3
"""

from __future__ import annotations

import argparse
import queue
import re
import sys
from pathlib import Path

import numpy as np
import sounddevice as sd
import soundfile as sf
from scipy.signal import resample_poly

RAIZ_REPO = Path(__file__).resolve().parents[2]
DESTINO = RAIZ_REPO / "recordings" / "exp02"
DOC = RAIZ_REPO / "docs" / "experimentos" / "02-wake-word-tessia.md"
SAMPLE_RATE = 16_000

TONOS = ["normal", "cansado", "apurado", "en voz baja", "como si estuvieras en otro cuarto (más fuerte)"]
PETICIONES = [
    "¿qué hora es?", "pon un timer de cinco minutos", "¿cómo va a estar el clima?", "apaga la luz",
    "¿cuánto falta del timer?", "pon música", "recuérdame sacar la basura", "¿qué día es hoy?",
    "para el timer", "cuéntame un chiste",
]


def frases_trampa() -> list[str]:
    """Lee las 50 frases del anexo A del documento del experimento (una sola fuente de verdad)."""
    anexo = DOC.read_text(encoding="utf-8").split("## Anexo A", 1)[1].split("## Historial", 1)[0]
    frases = re.findall(r"^\| (\d+) \| ([^|]+?) \|", anexo, flags=re.MULTILINE)
    assert len(frases) == 50, f"Se esperaban 50 frases trampa y hay {len(frases)}"
    return [f.strip() for _, f in frases]


def tomas() -> list[tuple[str, str, str]]:
    """(conjunto, nombre de archivo, qué decir) en el orden en que se graban."""
    lista: list[tuple[str, str, str]] = []
    for clave, palabra in [("tessia", "Tessia"), ("oye_tessia", "Oye Tessia")]:
        for i in range(20):
            lista.append((f"{clave}/sola", f"{i:02d}", f"«{palabra}»  — tono: {TONOS[i % len(TONOS)]}"))
    for clave, palabra in [("tessia", "Tessia"), ("oye_tessia", "Oye Tessia")]:
        for i in range(20):
            lista.append((f"{clave}/peticion", f"{i:02d}", f"«{palabra}, {PETICIONES[i % len(PETICIONES)]}»"))
    for i, frase in enumerate(frases_trampa(), start=1):
        lista.append(("trampa", f"{i:02d}", f"«{frase}»  (natural, como en una plática)"))
    for clave, palabra in [("tessia", "Tessia"), ("oye_tessia", "Oye Tessia")]:
        for i in range(20):
            extra = "" if i % 2 else f", {PETICIONES[i % len(PETICIONES)]}"
            lista.append((f"{clave}/musica", f"{i:02d}", f"«{palabra}{extra}»  — CON MÚSICA en la bocina"))
    return lista


def elegir_mic(indice: int | None) -> int:
    if indice is not None:
        return indice
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0 and "airpods" in d["name"].lower():
            return i
    sys.exit("No encontré los AirPods. Corre con --dispositivos y luego --mic N.")


def grabar(mic: int, sr: int) -> np.ndarray:
    cola: queue.Queue[np.ndarray] = queue.Queue()
    with sd.InputStream(device=mic, channels=1, samplerate=sr, dtype="float32", callback=lambda d, *_: cola.put(d.copy())):
        input("   🔴 grabando… (Enter para terminar)")
    partes = []
    while not cola.empty():
        partes.append(cola.get())
    audio = np.concatenate(partes)[:, 0] if partes else np.zeros(0, dtype=np.float32)
    if sr != SAMPLE_RATE:
        g = np.gcd(sr, SAMPLE_RATE)
        audio = resample_poly(audio, SAMPLE_RATE // g, sr // g)
    return audio.astype(np.float32)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dispositivos", action="store_true")
    parser.add_argument("--mic", type=int, default=None)
    args = parser.parse_args()
    if args.dispositivos:
        print(sd.query_devices())
        return

    mic = elegir_mic(args.mic)
    sr = int(sd.query_devices(mic)["default_samplerate"])
    lista = tomas()
    pendientes = [t for t in lista if not (DESTINO / t[0] / f"{t[1]}.wav").exists()]
    print(f"Micrófono: {sd.query_devices(mic)['name']} ({sr} Hz)")
    print(f"{len(lista) - len(pendientes)} de {len(lista)} tomas ya grabadas. Ctrl+C para salir cuando quieras.\n")

    aviso_musica = False
    for n, (conjunto, nombre, decir) in enumerate(pendientes, start=1):
        if conjunto.endswith("/musica") and not aviso_musica:
            input("\n🎵 Ahora pon música con letra a volumen normal en una bocina (no en los AirPods) y presiona Enter.")
            aviso_musica = True
        print(f"[{n}/{len(pendientes)}] {conjunto}  ·  di: {decir}")
        while True:
            respuesta = input("   Enter para grabar (o 's' para saltar): ").strip().lower()
            if respuesta == "s":
                break
            audio = grabar(mic, sr)
            if audio.size < SAMPLE_RATE * 0.3:
                print("   Muy corta, otra vez.")
                continue
            (DESTINO / conjunto).mkdir(parents=True, exist_ok=True)
            sf.write(DESTINO / conjunto / f"{nombre}.wav", audio, SAMPLE_RATE, subtype="PCM_16")
            with open(DESTINO / "tomas.tsv", "a", encoding="utf-8") as indice:
                indice.write(f"{conjunto}/{nombre}.wav\t{decir}\n")
            break
    print(f"\nListo. Grabaciones en {DESTINO}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nPausado. Vuelve a correrlo para seguir donde te quedaste.")
