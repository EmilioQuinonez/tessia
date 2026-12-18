"""Ronda 4 del experimento 02 con Fish Audio S3 Pro gratis (§11.15).

Paso 1 (este script por ahora): 50 voces genéricas nuevas de la biblioteca pública de Fish, elegidas a mano entre
~11,500 voces en español (descripción con acento mexicano o latino; sin personajes, personas reales ni voces
animadas), más las 15 que Emilio aprobó en la prueba chica (§11.14). Cada voz nueva dice "Oye, Tessia." y
"Oye, Tesia."; Whisper las transcribe y una página de escucha permite marcar las que hay que quitar.

Paso 3: ~3,000 negativas con las mismas voces y la misma separación: ~60 % la familia "oye, te…" (las 40 de la
ronda 2 más "oye, te decía", "oye, te sirvo" y "oye, Tesla", §11.13) y ~40 % nombres y palabras parecidas (las de la
ronda 1). Las frases del anexo A siguen fuera: solo miden. El filtro tira las negativas que Whisper oye como
"Oye Tessia".

Paso 2: ~3,500 positivas con las 65 voces: "Oye Tessia" con puntuación variada, grafías Tessia/Tesia, velocidad
0.85–1.2 y algunas con `<soft>`/`<fast>`. 10 voces completas (5 y 5, semilla fija) quedan solo para la prueba interna.
Cada llamada da un audio distinto aunque la petición sea igual, así que repetir voz y texto sí aporta variedad.

Usa `pedir()` de `fish_test.py`: siempre con el modelo `s3-pro-free` ($0) y se detiene ante un 402.

Uso (desde experiments/wakeword/):
    python3 generate_fish.py muestras                     # paso 1: 2 clips por voz nueva → salidas/fish_r4/muestras/
    ../voz/.venv/bin/python generate_fish.py filtrar muestras  # mlx-whisper → <carpeta>/filtro.tsv
    python3 generate_fish.py html                         # → salidas/fish_r4/escuchar.html
    python3 generate_fish.py positivas --n 3500           # paso 2 → salidas/fish_r4/positivas/{train,test}/
    ../voz/.venv/bin/python generate_fish.py filtrar positivas
    ../voz/.venv/bin/python generate_fish.py negativas --n 3000  # paso 3 (importa las listas de generate_clips.py)
    ../voz/.venv/bin/python generate_fish.py filtrar negativas
    ../voz/.venv/bin/python generate_fish.py armar        # paso 4 → salidas/clips/{oye_tessia_r4a,oye_tessia_r4b,negativos_r4}
    POS=oye_tessia_r4a NEG=negativos_r4 ./train.sh oye_tessia_r4a   # y r4a_2, r4b, r4b_2

Paso 4: se convierten a 16 kHz sin silencios (como generate_clips.py) solo las que pasaron el filtro.
- `oye_tessia_r4a`: solo Fish.
- `oye_tessia_r4b`: todas las de Fish más la ronda 1 (Piper/Kokoro) hasta 5,000 en train, como la r3; test: Fish + 500.
- `negativos_r4`: las de la ronda 2 (`negativos_r2`) más las de Fish.
"""

from __future__ import annotations

import argparse
import html
import random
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

VOCES = VOCES_PRUEBA + VOCES_NUEVAS
SEMILLA = 2026
VOCES_TEST_POR_GENERO = 5

# Paso 2. El wake word va al final del clip: openWakeWord aprende a dispararse cuando termina.
# La coma final imita "Oye Tessia, …" dicho de corrido antes de la petición.
PLANTILLAS_POS = ["Oye, {g}.", "Oye {g}.", "¡Oye, {g}!", "¡Oye {g}!", "¿Oye, {g}?", "Oye, {g}...", "Oye, {g},"]
GRAFIAS_POS = [("Tessia", 0.6), ("Tesia", 0.4)]
VELOCIDAD = (0.85, 1.2)
ETIQUETAS = [("soft", 0.15), ("fast", 0.10)]  # el resto (75 %) sin etiqueta

# Paso 3. Se dejaron fuera en la ronda 2 para volver a probarlas en vivo; ahora son negativas (§11.13).
NEG_NUEVAS = ["Oye, te decía.", "Oye, te decía que no.", "Oye, te sirvo más.", "Oye, ¿te sirvo?", "Oye, Tesla.",
              "Oye, mi Tesla."]
PROP_OYE_TE = 0.6

# Mismo criterio que la ronda 3 (§11.11): "Oye, Tesia" como lo puede escribir Whisper, sin espacios ni puntuación.
RE_OYE_TESIA = re.compile(r"(o[iyj]e|olle)te{1,2}[szcx]{1,2}[ií]a")
DURACION_MAX = 2.5  # segundos, ya sin silencios


def acepta(texto: str, duracion: float) -> bool:
    normal = re.sub(r"[^a-záéíóúñ]", "", texto.lower())
    return duracion <= DURACION_MAX and bool(RE_OYE_TESIA.search(normal))


def acepta_negativa(texto: str) -> bool:
    """Una negativa que Whisper oye como "Oye Tessia" confundiría al modelo: se tira."""
    return not RE_OYE_TESIA.search(re.sub(r"[^a-záéíóúñ]", "", texto.lower()))


def voces_test() -> set[str]:
    """10 voces completas (5 de mujer y 5 de hombre) que solo se usan en la prueba interna."""
    rng = random.Random(SEMILLA)
    test = set()
    for genero in ("mujer", "hombre"):
        ids = sorted(v[0] for v in VOCES if v[1] == genero)
        test.update(rng.sample(ids, VOCES_TEST_POR_GENERO))
    return test


def tts(vid: str, texto: str, velocidad: float | None = None) -> bytes:
    cuerpo = {"text": texto, "reference_id": vid, "format": "wav", "sample_rate": 44100, "language": "es-MX",
              "latency": "normal"}
    if velocidad is not None:
        cuerpo["prosody"] = {"speed": round(velocidad, 3)}
    return pedir("POST", "/v1/tts", cuerpo)


def elegir(rng: random.Random, opciones: list[tuple[str, float]]) -> str | None:
    x = rng.random()
    for valor, p in opciones:
        if x < p:
            return valor
        x -= p
    return None


def plan_positivas(n: int) -> list[tuple[str, str, str, float, str]]:
    """[(split, archivo, id de voz, velocidad, texto)], el mismo para la misma n (se puede reanudar)."""
    rng = random.Random(SEMILLA)
    test = voces_test()
    plan = []
    for i in range(n):
        vid = VOCES[i % len(VOCES)][0]
        texto = rng.choice(PLANTILLAS_POS).format(g=elegir(rng, GRAFIAS_POS))
        etiqueta = elegir(rng, ETIQUETAS)
        if etiqueta:
            texto = f"<{etiqueta}>{texto}</{etiqueta}>"
        velocidad = rng.uniform(*VELOCIDAD)
        split = "test" if vid in test else "train"
        plan.append((split, f"{i:05d}_{vid[:8]}.wav", vid, velocidad, texto))
    return plan


def frases_negativas() -> tuple[list[str], list[str]]:
    from generate_clips import TEXTOS as TEXTOS_R1  # necesita scipy: correr con ../voz/.venv

    oye_te = TEXTOS_R1["negativos_oye_te"] + NEG_NUEVAS
    parecidas = TEXTOS_R1["negativos"]
    doc = (AQUI.parents[1] / "docs" / "experimentos" / "02-wake-word-tessia.md").read_text(encoding="utf-8")
    anexo = doc.split("## Anexo A", 1)[1].split("## Historial", 1)[0]
    trampa = {re.sub(r"[^a-záéíóúñ ]", "", f.lower()).strip() for f in re.findall(r"^\| \d+ \| (.+?) \|", anexo, re.MULTILINE)}
    repetidas = [f for f in oye_te + parecidas if re.sub(r"[^a-záéíóúñ ]", "", f.lower()).strip() in trampa]
    if repetidas:
        sys.exit(f"Estas negativas están en el anexo A (solo miden): {repetidas}")
    return oye_te, parecidas


def plan_negativas(n: int) -> list[tuple[str, str, str, float, str]]:
    rng = random.Random(SEMILLA + 1)
    test = voces_test()
    oye_te, parecidas = frases_negativas()
    plan = []
    for i in range(n):
        vid = VOCES[i % len(VOCES)][0]
        texto = rng.choice(oye_te if rng.random() < PROP_OYE_TE else parecidas)
        etiqueta = elegir(rng, ETIQUETAS)
        if etiqueta:
            texto = f"<{etiqueta}>{texto}</{etiqueta}>"
        split = "test" if vid in test else "train"
        plan.append((split, f"{i:05d}_{vid[:8]}.wav", vid, rng.uniform(*VELOCIDAD), texto))
    return plan


def generar(conjunto: str, n: int, si: bool) -> None:
    carpeta = SALIDA / conjunto
    plan = (plan_positivas if conjunto == "positivas" else plan_negativas)(n)
    filas = [f"{s}/{a}\t{vid}\t{v:.3f}\t{tx}" for s, a, vid, v, tx in plan]
    pendientes = [p for p in plan if not (carpeta / p[0] / p[1]).exists()]
    entrenamiento = sum(p[0] == "train" for p in plan)
    caracteres = sum(len(p[4]) for p in pendientes)
    print(f"{n} {conjunto}: {entrenamiento} de entrenamiento y {n - entrenamiento} de prueba interna "
          f"({len(voces_test())} voces apartadas).")
    print(f"{len(pendientes)} llamadas pendientes ({caracteres} caracteres) con {MODELO_GRATIS}: costo $0 (uso justo).")
    if not pendientes:
        return
    if not si and input("¿Continuar? [s/N] ").strip().lower() != "s":
        sys.exit("Cancelado.")
    for split in ("train", "test"):
        (carpeta / split).mkdir(parents=True, exist_ok=True)
    (carpeta / "plan.tsv").write_text("\n".join(filas) + "\n", encoding="utf-8")
    inicio = time.time()
    for k, (split, archivo, vid, velocidad, texto) in enumerate(pendientes, 1):
        (carpeta / split / archivo).write_bytes(tts(vid, texto, velocidad))
        if k % 50 == 0 or k == len(pendientes):
            ritmo = (time.time() - inicio) / k
            print(f"  {k}/{len(pendientes)}  {ritmo:.1f} s por llamada, faltan ~{ritmo * (len(pendientes) - k) / 60:.0f} min",
                  flush=True)


def enlazar(origenes: list[Path], destino: Path) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    for wav in origenes:
        (destino / wav.name).symlink_to(wav.resolve())


def convertir(conjunto: str) -> dict[str, list[Path]]:
    """Las que pasaron el filtro → salidas/clips/fish_<conjunto>/{train,test}/ a 16 kHz, sin silencios."""
    import numpy as np
    import soundfile as sf

    from generate_clips import SAMPLE_RATE, a_16k, recortar_silencio

    rng = random.Random(SEMILLA + 2)
    origen = SALIDA / conjunto
    destino = AQUI / "salidas" / "clips" / f"fish_{conjunto}"
    buenas = [ln.split("\t")[0] for ln in (origen / "filtro.tsv").read_text(encoding="utf-8").splitlines()
              if ln.split("\t")[1] == "ok"]
    resultado: dict[str, list[Path]] = {"train": [], "test": []}
    for nombre in buenas:
        split = nombre.split("/")[0]
        salida = destino / nombre
        if not salida.exists():
            salida.parent.mkdir(parents=True, exist_ok=True)
            audio, sr = sf.read(origen / nombre, dtype="float32", always_2d=True)
            audio = recortar_silencio(a_16k(audio.mean(axis=1), sr))
            audio = audio / max(float(np.abs(audio).max()), 1e-6) * rng.uniform(0.3, 0.9)  # volumen variado
            sf.write(salida, audio, SAMPLE_RATE, subtype="PCM_16")
        resultado[split].append(salida)
    print(f"fish_{conjunto}: {len(resultado['train'])} train, {len(resultado['test'])} test")
    return resultado


def armar() -> None:
    import shutil

    clips = AQUI / "salidas" / "clips"
    rng = random.Random(SEMILLA + 3)
    pos, neg = convertir("positivas"), convertir("negativas")
    for nombre in ("oye_tessia_r4a", "oye_tessia_r4b", "negativos_r4"):
        if (clips / nombre).exists():
            shutil.rmtree(clips / nombre)
    for split in ("train", "test"):
        enlazar(pos[split], clips / "oye_tessia_r4a" / split)
        r1 = sorted((clips / "oye_tessia" / split).glob("*.wav"))
        rng.shuffle(r1)
        r1 = r1[: max(0, 5000 - len(pos[split]))] if split == "train" else r1[:500]
        enlazar(pos[split] + r1, clips / "oye_tessia_r4b" / split)
        r2 = sorted((clips / "negativos_r2" / split).glob("*.wav"))
        enlazar(neg[split] + r2, clips / "negativos_r4" / split)
        print(f"{split}: r4a {len(pos[split])} · r4b {len(pos[split])} + {len(r1)} ronda 1 · "
              f"negativos_r4 {len(neg[split])} Fish + {len(r2)} ronda 2")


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
        audio = tts(vid, TEXTOS[clave])
        (MUESTRAS / f"{vid}_{clave}.wav").write_bytes(audio)
        print(f"  {titulo} · {clave}  {time.time() - inicio:.1f} s")


def filtrar(conjunto: str) -> None:
    import mlx_whisper
    import numpy as np
    import soundfile as sf

    carpeta = SALIDA / conjunto
    modelo = "mlx-community/whisper-large-v3-turbo"
    filas = []
    wavs = sorted(carpeta.rglob("*.wav"))
    for k, wav in enumerate(wavs, 1):
        if k % 250 == 0:
            print(f"  {k}/{len(wavs)}", flush=True)
        audio, sr = sf.read(wav, dtype="float32", always_2d=True)
        audio = audio.mean(axis=1)
        umbral = np.abs(audio).max() * 10 ** (-35 / 20)  # como recortar_silencio de generate_clips.py
        sonido = np.flatnonzero(np.abs(audio) > umbral)
        duracion = (sonido[-1] - sonido[0]) / sr if sonido.size else 0.0
        texto = mlx_whisper.transcribe(str(wav), path_or_hf_repo=modelo, language="es")["text"].strip()
        nombre = wav.relative_to(carpeta).as_posix()
        ok = acepta_negativa(texto) if conjunto == "negativas" else acepta(texto, duracion)
        filas.append(f"{nombre}\t{'ok' if ok else 'mal'}\t{duracion:.2f}\t{texto}")
    (carpeta / "filtro.tsv").write_text("\n".join(filas) + "\n", encoding="utf-8")
    buenas = sum("\tok\t" in f for f in filas)
    print(f"{buenas}/{len(filas)} pasan el filtro → {carpeta / 'filtro.tsv'}")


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
    sub.add_parser("filtrar").add_argument("conjunto", choices=["muestras", "positivas", "negativas"])
    sub.add_parser("html")
    sub.add_parser("armar")
    for conjunto, n in (("positivas", 3500), ("negativas", 3000)):
        gen = sub.add_parser(conjunto)
        gen.add_argument("--n", type=int, default=n)
        gen.add_argument("--si", action="store_true", help="no pedir confirmación")
    args = parser.parse_args()
    acciones = {"muestras": lambda: muestras(args.si), "filtrar": lambda: filtrar(args.conjunto), "html": pagina, "armar": armar,
                "positivas": lambda: generar("positivas", args.n, args.si),
                "negativas": lambda: generar("negativas", args.n, args.si)}
    acciones[args.cmd]()


if __name__ == "__main__":
    main()
