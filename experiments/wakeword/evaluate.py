"""Evaluación de los modelos del experimento 02 (§5 del documento).

Mide, para "Tessia", "Oye Tessia" y la referencia "hey jarvis":

1. Detección con las grabaciones de Emilio (`recordings/exp02/<modelo>/{sola,peticion,musica}`).
2. Frases trampa (`recordings/exp02/trampa`): cuántas de las 50 despiertan a cada modelo.
3. Falsos despertares por 10 h con el audio largo de `salidas/datos/eval/*.wav`.
4. Curva de umbral (0.30 a 0.90) y costo por pedazo de 80 ms.

El audio se procesa en pedazos de 80 ms, igual que en el agente. En una grabación corta cuenta el puntaje
máximo. En el audio largo, un despertar es cuando el puntaje cruza el umbral; después se ignoran 2 s
(en el agente, el detector se reinicia tras detectar y Tessia se queda escuchando).
Los puntajes del audio largo se guardan en caché (`salidas/resultados/cache/`) para no recalcularlos.

Uso:
    .venv/bin/python evaluate.py                 # todo
    .venv/bin/python evaluate.py --sin-largo     # solo grabaciones (rápido)
"""

from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import soundfile as sf
from openwakeword.model import Model

AQUI = Path(__file__).parent
RAIZ_REPO = AQUI.parents[1]
OWW = RAIZ_REPO / "models" / "openwakeword"
GRABACIONES = RAIZ_REPO / "recordings" / "exp02"
LARGO = AQUI / "salidas" / "datos" / "eval"
RESULTADOS = AQUI / "salidas" / "resultados"

CHUNK = 1280  # 80 ms a 16 kHz
SAMPLE_RATE = 16_000
REFRACTARIO_S = 2.0
UMBRALES = [round(u, 2) for u in np.arange(0.30, 0.901, 0.05)]

MODELOS = {
    "tessia": AQUI / "salidas" / "entrenamiento" / "tessia.onnx",
    "oye_tessia": AQUI / "salidas" / "entrenamiento" / "oye_tessia.onnx",
    "oye_tessia_r2": AQUI / "salidas" / "entrenamiento" / "oye_tessia_r2.onnx",
    "oye_tessia_r3": AQUI / "salidas" / "entrenamiento" / "oye_tessia_r3.onnx",
    "oye_tessia_r2b": AQUI / "salidas" / "entrenamiento" / "oye_tessia_r2b.onnx",
    "oye_tessia_r3b": AQUI / "salidas" / "entrenamiento" / "oye_tessia_r3b.onnx",
    **{m: AQUI / "salidas" / "entrenamiento" / f"{m}.onnx"
       for m in ("oye_tessia_r4a", "oye_tessia_r4a_2", "oye_tessia_r4b", "oye_tessia_r4b_2")},
    "hey_jarvis": OWW / "hey_jarvis_v0.1.onnx",
}
MODELOS = {k: v for k, v in MODELOS.items() if v.exists()}  # una ronda aún sin entrenar se omite
DETECTAN = [k for k in MODELOS if k != "hey_jarvis"]
CONJUNTOS = ["sola", "peticion", "musica"]


def cargar(rutas: list[Path]) -> Model:
    return Model(
        wakeword_models=[str(r) for r in rutas],
        inference_framework="onnx",
        melspec_model_path=str(OWW / "melspectrogram.onnx"),
        embedding_model_path=str(OWW / "embedding_model.onnx"),
    )


def nombre_de(clave: str, modelo: Model) -> str:
    """openWakeWord nombra cada modelo por su archivo; lo traducimos a nuestra clave."""
    stem = MODELOS[clave].stem
    return next(n for n in modelo.models if n == stem)


def puntajes(modelo: Model, audio: np.ndarray) -> dict[str, np.ndarray]:
    """Puntaje de cada modelo en cada pedazo de 80 ms."""
    modelo.reset()
    salida: dict[str, list[float]] = {n: [] for n in modelo.models}
    for i in range(0, len(audio) - CHUNK + 1, CHUNK):
        for n, s in modelo.predict(audio[i : i + CHUNK]).items():
            salida[n].append(s)
    return {n: np.asarray(v) for n, v in salida.items()}


def leer_corta(ruta: Path) -> np.ndarray:
    audio, sr = sf.read(ruta, dtype="int16")
    assert sr == SAMPLE_RATE, ruta
    silencio = np.zeros(SAMPLE_RATE, dtype=np.int16)
    return np.concatenate([silencio, audio, silencio[: SAMPLE_RATE // 2]])


def maximos(modelo: Model, carpeta: Path) -> dict[str, np.ndarray]:
    archivos = sorted(carpeta.glob("*.wav"))
    res: dict[str, list[float]] = {n: [] for n in modelo.models}
    for f in archivos:
        for n, s in puntajes(modelo, leer_corta(f)).items():
            res[n].append(float(s.max()))
    return {n: np.asarray(v) for n, v in res.items()}


def despertares(s: np.ndarray, umbral: float) -> int:
    """Cruces del umbral con un periodo refractario de 2 s."""
    refractario = int(REFRACTARIO_S * SAMPLE_RATE / CHUNK)
    cuenta, siguiente = 0, 0
    for i in np.flatnonzero(s >= umbral):
        if i >= siguiente:
            cuenta += 1
            siguiente = i + refractario
    return cuenta


def cuando(s: np.ndarray, umbral: float) -> list[float]:
    """Segundos en que hubo un despertar (mismas reglas que `despertares`)."""
    refractario = int(REFRACTARIO_S * SAMPLE_RATE / CHUNK)
    tiempos, siguiente = [], 0
    for i in np.flatnonzero(s >= umbral):
        if i >= siguiente:
            tiempos.append(round(i * CHUNK / SAMPLE_RATE, 2))
            siguiente = i + refractario
    return tiempos


def puntajes_largos(ruta: Path) -> tuple[dict[str, np.ndarray], float]:
    """Puntajes de cada modelo en un audio largo. Caché por (audio, modelo): solo se calcula lo que falta."""
    horas = sf.info(ruta).frames / SAMPLE_RATE / 3600
    caches = {k: RESULTADOS / "cache" / f"{ruta.stem}__{k}.npy" for k in MODELOS}
    faltan = [
        k for k, c in caches.items()
        if not c.exists() or c.stat().st_mtime < max(ruta.stat().st_mtime, MODELOS[k].stat().st_mtime)
    ]
    if faltan:
        inicio = time.time()
        modelo = cargar([MODELOS[k] for k in faltan])
        res: dict[str, list[float]] = {n: [] for n in modelo.models}
        with sf.SoundFile(ruta) as f:
            for bloque in f.blocks(blocksize=CHUNK * 750, dtype="int16"):  # 60 s por bloque
                for i in range(0, len(bloque) - CHUNK + 1, CHUNK):
                    for n, sc in modelo.predict(bloque[i : i + CHUNK]).items():
                        res[n].append(sc)
        caches[faltan[0]].parent.mkdir(parents=True, exist_ok=True)
        for k in faltan:
            np.save(caches[k], np.asarray(res[MODELOS[k].stem], dtype=np.float32))
        print(f"  {ruta.name}: {horas:.2f} h procesadas en {time.time() - inicio:.0f} s ({', '.join(faltan)})")
    return {k: np.load(c) for k, c in caches.items()}, horas


def costo_ms(clave: str) -> tuple[float, float]:
    modelo = cargar([MODELOS[clave]])
    audio = (np.random.default_rng(0).standard_normal(CHUNK * 1100) * 1000).astype(np.int16)
    tiempos = []
    for i in range(1100):
        t = time.perf_counter()
        modelo.predict(audio[i * CHUNK : (i + 1) * CHUNK])
        tiempos.append((time.perf_counter() - t) * 1000)
    tiempos = np.asarray(tiempos[100:])  # descarta calentamiento
    return float(np.percentile(tiempos, 50)), float(np.percentile(tiempos, 90))


def pct(x: np.ndarray, u: float) -> str:
    return f"{np.mean(x >= u) * 100:.0f} % ({int(np.sum(x >= u))}/{len(x)})" if len(x) else "—"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--umbral", type=float, default=0.5, help="umbral para las tablas principales")
    parser.add_argument("--sin-largo", action="store_true", help="omitir el audio largo")
    args = parser.parse_args()

    modelo = cargar(list(MODELOS.values()))
    nombres = {clave: nombre_de(clave, modelo) for clave in MODELOS}
    u = args.umbral
    reporte: dict = {"fecha": datetime.now().isoformat(timespec="seconds"), "umbral": u}
    lineas = [f"# Evaluación del experimento 02 — {reporte['fecha']} (umbral {u})", ""]

    # 1. Detección
    lineas += ["## Detección (grabaciones de Emilio)", "", "| Modelo | " + " | ".join(CONJUNTOS) + " |",
               "|---|" + "---|" * len(CONJUNTOS)]
    deteccion: dict[str, dict[str, list[float]]] = {}
    for clave in DETECTAN:
        celdas = []
        for c in CONJUNTOS:
            carpeta = GRABACIONES / re.sub(r"_r\d+[ab]?(_\d)?$", "", clave) / c  # las rondas usan las mismas grabaciones
            m = maximos(modelo, carpeta)[nombres[clave]] if carpeta.exists() else np.zeros(0)
            deteccion.setdefault(clave, {})[c] = m.tolist()
            celdas.append(pct(m, u))
        lineas.append(f"| {clave} | " + " | ".join(celdas) + " |")
    reporte["deteccion"] = deteccion

    # 2. Frases trampa
    trampa = maximos(modelo, GRABACIONES / "trampa") if (GRABACIONES / "trampa").exists() else {}
    lineas += ["", "## Frases trampa (de 50)", "", "| Modelo | Despiertan | Cuáles (#) |", "|---|---|---|"]
    reporte["trampa"] = {}
    archivos_trampa = sorted((GRABACIONES / "trampa").glob("*.wav")) if trampa else []
    for clave in MODELOS:
        s = trampa.get(nombres[clave], np.zeros(0))
        cuales = [archivos_trampa[i].stem for i in np.flatnonzero(s >= u)]
        reporte["trampa"][clave] = s.tolist()
        lineas.append(f"| {clave} | {int(np.sum(s >= u))}/{len(s)} | {', '.join(cuales) or '—'} |")

    # 3. Falsos despertares en audio largo
    largos = sorted(LARGO.glob("*.wav")) if not args.sin_largo else []
    if largos:
        total_h = 0.0
        acumulado: dict[str, np.ndarray] = {}
        lineas += ["", "## Falsos despertares (audio largo)", "", "| Fuente | Horas | " + " | ".join(MODELOS) + " |",
                   "|---|---|" + "---|" * len(MODELOS)]
        reporte["largo"] = {}
        for ruta in largos:
            s, horas = puntajes_largos(ruta)
            total_h += horas
            fila = [str(despertares(s[k], u)) for k in MODELOS]
            lineas.append(f"| {ruta.stem} | {horas:.2f} | " + " | ".join(fila) + " |")
            reporte["largo"][ruta.stem] = {"horas": horas, **{k: despertares(s[k], u) for k in MODELOS}}
            reporte.setdefault("cuando", {})[ruta.stem] = {k: cuando(s[k], u) for k in MODELOS}
            for k in MODELOS:
                acumulado[k] = np.concatenate([acumulado.get(k, np.zeros(0)), s[k]])
        por10 = {k: sum(v[k] for v in reporte["largo"].values()) / total_h * 10 for k in MODELOS}
        lineas.append(f"| **Por 10 h** | {total_h:.2f} | " + " | ".join(f"**{por10[k]:.1f}**" for k in MODELOS) + " |")

    # 4. Curva de umbral
    lineas += ["", "## Curva de umbral", "", "| Umbral | Modelo | Detección (todas) | Trampa | Falsos por 10 h |",
               "|---|---|---|---|---|"]
    curva = []
    for umbral in UMBRALES:
        for clave in DETECTAN:
            todas = np.concatenate([np.asarray(deteccion[clave][c]) for c in CONJUNTOS])
            t = trampa.get(nombres[clave], np.zeros(0))
            fp = despertares(acumulado[clave], umbral) / total_h * 10 if largos else float("nan")
            curva.append({"umbral": umbral, "modelo": clave, "deteccion": float(np.mean(todas >= umbral)) if len(todas) else None,
                          "trampa": int(np.sum(t >= umbral)), "fp_10h": fp})
            lineas.append(f"| {umbral:.2f} | {clave} | {pct(todas, umbral)} | {int(np.sum(t >= umbral))} | {fp:.1f} |")
    reporte["curva"] = curva

    # 5. Costo
    lineas += ["", "## Costo por pedazo de 80 ms (un modelo, ms)", "", "| Modelo | p50 | p90 |", "|---|---|---|"]
    reporte["costo_ms"] = {}
    for clave in MODELOS:
        p50, p90 = costo_ms(clave)
        reporte["costo_ms"][clave] = {"p50": p50, "p90": p90}
        lineas.append(f"| {clave} | {p50:.2f} | {p90:.2f} |")

    RESULTADOS.mkdir(parents=True, exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d-%H%M%S")
    (RESULTADOS / f"eval-{marca}.json").write_text(json.dumps(reporte, indent=1), encoding="utf-8")
    (RESULTADOS / f"eval-{marca}.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))


if __name__ == "__main__":
    main()
