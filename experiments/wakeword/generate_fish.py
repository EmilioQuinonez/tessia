"""Ronda 4 del experimento 02 con Fish Audio S3 Pro gratis (§11.15).

Paso 1 (este script por ahora): 50 voces genéricas nuevas de la biblioteca pública de Fish, elegidas a mano entre
~11,500 voces en español (descripción con acento mexicano o latino; sin personajes, personas reales ni voces
animadas), más las 15 que Emilio aprobó en la prueba chica (§11.14). Cada voz nueva dice "Oye, Tessia." y
"Oye, Tesia."; Whisper las transcribe y una página de escucha permite marcar las que hay que quitar.

Usa `pedir()` de `fish_test.py`: siempre con el modelo `s3-pro-free` ($0) y se detiene ante un 402.

Uso (desde experiments/wakeword/):
    python3 generate_fish.py muestras             # 2 clips por voz nueva → salidas/fish_r4/muestras/
    ../voz/.venv/bin/python generate_fish.py filtrar   # mlx-whisper → salidas/fish_r4/muestras/filtro.tsv
    python3 generate_fish.py html                 # → salidas/fish_r4/escuchar.html
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
from pathlib import Path

from fish_test import MODELO_GRATIS, pedir

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI / "salidas" / "fish_r4"
MUESTRAS = SALIDA / "muestras"
TEXTOS = {"tessia": "Oye, Tessia.", "tesia": "Oye, Tesia."}

# Aprobadas en la prueba chica (§11.14); "Pibble" se descartó por sonar a caricatura.
VOCES_PRUEBA = [
    ("5e816f5a0658460b960881a24733c418", "mujer", "Mujer"),
    ("3fac402a4a284b33a2cbf8bb927ff2e4", "mujer", "Martha"),
    ("8ab964fc63cd49a498f862333cb5b18f", "mujer", "Mauro"),
    ("2f9812acd7b345cd8f9f61cafe5a2806", "mujer", "Ale Happy"),
    ("b66bbf8b186d41e4a2cdeacb89172b1e", "mujer", "Marin"),
    ("c54f744dd06c4aeda7839a2e899a9738", "mujer", "Diamante azul"),
    ("fe7a224769154666989f465fc2259784", "mujer", "Martha especial"),
    ("b806a84350454df0af0b86f930f36915", "mujer", "Mexicana"),
    ("692eb1e1023242219dc8caae8c56fb12", "mujer", "Verity"),
    ("35929683c49c4ec0bf779dc07d22620b", "mujer", "Chica"),
    ("1505e291ec504760a285fd163a78b5eb", "hombre", "voz narrador de tiktok"),
    ("ecd1527d79cd40fdbdeb493d6e8279c6", "hombre", "Charles Chevalier"),
    ("ee219b2fca994270ba1b1c2b1c1d9b9b", "hombre", "narrador de viajes ox prueba"),
    ("739479e4687f49e1bb4d09c8c8a9941e", "hombre", "That mob"),
    ("fc67d827e8384a2a9ca13bf0b0162b2a", "hombre", "locutora"),  # el título dice "locutora", pero es hombre
]

# Nuevas (2026-12-17): 25 mujeres y 25 hombres de distintas edades, la mayoría con acento mexicano.
VOCES_NUEVAS = [
    ("a1070fc5bc824bb79dfa0007c00dfd0f", "mujer", "Locutora mujer"),
    ("d272dfaf84ba4bdd912920be4eb4991a", "mujer", "Jane doe"),
    ("208ca17083eb4ddd8e3c8a5a34edac43", "mujer", "Aimep3"),
    ("795ec40a01914c95b2b1b5c93d646d6e", "mujer", "Mujer de buena pasta"),
    ("b08746cb224a4277a14b901c3591c3b9", "mujer", "voz publicidad"),
    ("760e3c96136c4d71abd7f5ffb287aaa3", "mujer", "Francis"),
    ("b9f9c96c99e64061895acacce7c60e67", "mujer", "Mujer"),
    ("71740620f611445c88a4c5607df106a2", "mujer", "Chica"),
    ("0d86377dff964a2fac1d494fb71fd821", "mujer", "MIGUEL VOZ MUJER MEXICO"),
    ("adde5b3c2b5e47f5b5601fe35856d3ba", "mujer", "Locutora"),
    ("3a9640fc008140d39972c4f09f7c428a", "mujer", "nueva locutora spot"),
    ("31515961d8504756afb968f9a08ed413", "mujer", "girl"),
    ("b9fb494573f84212b75247592f80b6b4", "mujer", "Anne"),
    ("dc3f2174d4b849a5a7d2f76976e1ded7", "mujer", "墨西哥女"),
    ("c741967a3e0c4a48833dfb713c28b952", "mujer", "mujer 30 anoss"),
    ("342108f3d8c4482fa24badc14e318785", "mujer", "femenino 2"),
    ("91f9450dcae04bfc8fa2d0d3c661bd35", "mujer", "Mujer"),
    ("577a4dc8fb714509a055f6b59768e84e", "mujer", "Locutora"),
    ("48f493020dd64a159f07bb5d6ef69b78", "mujer", "Tono"),
    ("7475e3c9ea0342859633920cd939b0e6", "mujer", "señora mexicana"),
    ("f09086f52e8a4da6b8d832f0a8b9025f", "mujer", "Marisol"),
    ("51bf743dda97467d8fa73e9e962b1531", "mujer", "Mujer 2"),
    ("168e88a44f6241719c80ccb343812f02", "mujer", "mexicana"),
    ("0576b79cc6c548b08a168376bc9f7d9c", "mujer", "Noticia"),
    ("cf785cdf76924e7d84b1b9f0b15db014", "mujer", "Abuela"),
    ("93dc4e3a1a494d58ad0f50f712b8b152", "hombre", "Marcus español"),
    ("785d81f7fff943849fc0f077212f7cbd", "hombre", "Adam"),
    ("286d076a6477415b8658499110a3ae13", "hombre", "Ale Happy"),
    ("d909678dc2fa48a5ae78924ea2c541a7", "hombre", "VOZ VIDEO LARGOS DE RELIGION"),
    ("261001c3d3324d69b27dc94323f21cef", "hombre", "Voz Hombre MX"),
    ("76a00155732c46c38477ee4e2a7668f5", "hombre", "VALENTINO"),
    ("b625b5d09d834becb5ccfa0b20c9bc4a", "hombre", "narrador 2 viejo 48h"),
    ("08cf264130f24b6ca0975b481f51801a", "hombre", "joven"),
    ("aad8750e819d49ed957ea1d1706bc04d", "hombre", "homosapiens"),
    ("dc75c98418e643e3a7e141db583f8806", "hombre", "hombre"),
    ("0e52f4cfe97746ccb16626e759fe62af", "hombre", "el sonido"),
    ("06113c9a98f94f3ca63f55cd4a10abf7", "hombre", "Hombre joven"),
    ("b0e04de04f6e4ace8deee82fa6d121e5", "hombre", "mexicano"),
    ("b4d8bd2285c14e0ea91cbed317c37aa1", "hombre", "locutor"),
    ("f38870651fb6446b9c84013ee3ecb97b", "hombre", "Chico 1"),
    ("64442e2752c2426382fed81d2611ba37", "hombre", "Mexicano"),
    ("5a20243e5b7f45878008dc0f05cec59a", "hombre", "brian"),
    ("bd5f6753c53c4e5fb8ee66cf942e280c", "hombre", "JUAN"),
    ("515f8778344a472aa86dbef70f86a70c", "hombre", "voz grave"),
    ("92efe9b91dc64ce6800081ea49af1e2a", "hombre", "ANCIANO"),
    ("512658e47c4547e6b161c6ef7c2dc708", "hombre", "Joven"),
    ("3f75cd856e764838a4f2345f643c0773", "hombre", "MASCULINO ESP"),
    ("e250bde6753040baacccd386554dc002", "hombre", "señor"),
    ("40c06437950a4521a6ea1355c04b99c0", "hombre", "voz chico mexico"),
    ("f65337a3d7914d8889e5c7f64c8bbb6f", "hombre", "Hombre regio"),
]

# Mismo criterio que la ronda 3 (§11.11): "Oye, Tesia" como lo puede escribir Whisper, sin espacios ni puntuación.
RE_OYE_TESIA = re.compile(r"(o[iyj]e|olle)te{1,2}[szcx]{1,2}[ií]a")
DURACION_MAX = 2.5  # segundos, ya sin silencios


def acepta(texto: str, duracion: float) -> bool:
    normal = re.sub(r"[^a-záéíóúñ]", "", texto.lower())
    return duracion <= DURACION_MAX and bool(RE_OYE_TESIA.search(normal))


def muestras(si: bool) -> None:
    pendientes = [(v, c) for v in VOCES_NUEVAS for c in TEXTOS if not (MUESTRAS / f"{v[0]}_{c}.wav").exists()]
    caracteres = sum(len(TEXTOS[c]) for _, c in pendientes)
    print(f"{len(pendientes)} llamadas ({caracteres} caracteres) con {MODELO_GRATIS}: costo $0 (uso justo).")
    if not pendientes:
        return
    if not si and input("¿Continuar? [s/N] ").strip().lower() != "s":
        sys.exit("Cancelado.")
    MUESTRAS.mkdir(parents=True, exist_ok=True)
    for (vid, _, titulo), clave in pendientes:
        inicio = time.time()
        audio = pedir("POST", "/v1/tts", {"text": TEXTOS[clave], "reference_id": vid, "format": "wav",
                                         "sample_rate": 44100, "language": "es-MX", "latency": "normal"})
        (MUESTRAS / f"{vid}_{clave}.wav").write_bytes(audio)
        print(f"  {titulo} · {clave}  {time.time() - inicio:.1f} s")


def filtrar() -> None:
    import mlx_whisper
    import numpy as np
    import soundfile as sf

    modelo = "mlx-community/whisper-large-v3-turbo"
    filas = []
    for wav in sorted(MUESTRAS.glob("*.wav")):
        audio, sr = sf.read(wav, dtype="float32", always_2d=True)
        audio = audio.mean(axis=1)
        umbral = np.abs(audio).max() * 10 ** (-35 / 20)  # como recortar_silencio de generate_clips.py
        sonido = np.flatnonzero(np.abs(audio) > umbral)
        duracion = (sonido[-1] - sonido[0]) / sr if sonido.size else 0.0
        texto = mlx_whisper.transcribe(str(wav), path_or_hf_repo=modelo, language="es")["text"].strip()
        filas.append(f"{wav.name}\t{'ok' if acepta(texto, duracion) else 'mal'}\t{duracion:.2f}\t{texto}")
    (MUESTRAS / "filtro.tsv").write_text("\n".join(filas) + "\n", encoding="utf-8")
    buenas = sum("\tok\t" in f for f in filas)
    print(f"{buenas}/{len(filas)} pasan el filtro → {MUESTRAS / 'filtro.tsv'}")


def pagina() -> None:
    filtro = {}
    if (MUESTRAS / "filtro.tsv").exists():
        for linea in (MUESTRAS / "filtro.tsv").read_text(encoding="utf-8").splitlines():
            nombre, estado, duracion, texto = linea.split("\t")
            filtro[nombre] = (estado, duracion, texto)
    filas = []
    for i, (vid, genero, titulo) in enumerate(VOCES_NUEVAS, 1):
        celdas = []
        for clave in TEXTOS:
            nombre = f"{vid}_{clave}.wav"
            estado, duracion, texto = filtro.get(nombre, ("?", "", ""))
            marca = {"ok": "✅", "mal": "❌"}.get(estado, "·")
            celdas.append(f'<td><audio controls preload="none" src="muestras/{nombre}"></audio>'
                          f'<div class=w>{marca} {html.escape(texto)} <span>{duracion} s</span></div></td>')
        filas.append(f'<tr><td><input type=checkbox data-n="{i:02d} {html.escape(titulo)}"></td><td>{i:02d}</td>'
                     f'<td>{html.escape(titulo)}</td><td>{genero}</td>{"".join(celdas)}</tr>')
    cabeza = "".join(f"<th>{html.escape(t)}</th>" for t in TEXTOS.values())
    (SALIDA / "escuchar.html").write_text(f"""<!DOCTYPE html><html lang=es><meta charset=utf-8>
<title>Ronda 4 · voces de Fish</title>
<style>body{{font-family:system-ui;margin:2rem;max-width:72rem}}td,th{{padding:.3rem .6rem;border-bottom:1px solid #ddd;
text-align:left;vertical-align:top}}.w{{font-size:.8rem;color:#555}}.w span{{color:#999}}
button{{font-size:1rem;padding:.4rem .8rem;margin:1rem 0}}</style>
<h1>Ronda 4 · 50 voces nuevas de Fish S3 Pro (gratis)</h1>
<p>Marca las voces que hay que <b>quitar</b> (suenan raro, a caricatura, robóticas, con otro acento o no dicen
«Oye Tessia»). Debajo de cada clip está lo que entendió Whisper (✅ pasa el filtro, ❌ no pasa).</p>
<table><tr><th>Quitar</th><th>#</th><th>Voz</th><th>Género</th>{cabeza}</tr>{"".join(filas)}</table>
<button onclick="copiar()">Copiar las marcadas</button> <span id=ok></span>
<script>
function copiar(){{
  const m=[...document.querySelectorAll('input:checked')].map(c=>c.dataset.n);
  const t=m.length?'Quitar: '+m.join(', '):'No quitar ninguna';
  navigator.clipboard.writeText(t); document.getElementById('ok').textContent='Copiado: pégalo en el chat';
}}
</script></html>""", encoding="utf-8")
    print(SALIDA / "escuchar.html")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("muestras").add_argument("--si", action="store_true", help="no pedir confirmación")
    sub.add_parser("filtrar")
    sub.add_parser("html")
    args = parser.parse_args()
    {"muestras": lambda: muestras(args.si), "filtrar": filtrar, "html": pagina}[args.cmd]()


if __name__ == "__main__":
    main()
