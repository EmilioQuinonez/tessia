"""Prueba chica de Fish Audio S3 Pro (modelo gratis) para "Oye Tessia" (experimento 02, §11.14).

Siempre manda el encabezado `model: s3-pro-free`: sin él la API usa `s3-pro`, que es de pago.
Si la API responde 402 (pago requerido), se detiene. La llave se lee de `FISH_API_KEY` en el `.env` de la raíz.

Uso (solo biblioteca estándar; cualquier Python 3.11):
    python fish_test.py voces --n 12          # busca voces públicas en español → salidas/fish/voces.json
    python fish_test.py generar               # 2 clips por voz → salidas/fish/clips/
    python fish_test.py html                  # → salidas/fish/escuchar.html
"""

from __future__ import annotations

import argparse
import html
import json
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

RAIZ_REPO = Path(__file__).resolve().parents[2]
SALIDA = Path(__file__).resolve().parent / "salidas" / "fish"
API = "https://api.fish.audio"
MODELO_GRATIS = "s3-pro-free"
TEXTOS = {"tessia": "Oye, Tessia.", "tesia": "Oye, Tesia."}
BUSQUEDAS = ["mexicano", "mexicana", "México", "latino", ""]


def llave() -> str:
    for linea in (RAIZ_REPO / ".env").read_text(encoding="utf-8").splitlines():
        if linea.startswith("FISH_API_KEY="):
            valor = linea.split("=", 1)[1].strip()
            if valor:
                return valor
    sys.exit("Falta FISH_API_KEY en .env")


def pedir(metodo: str, ruta: str, cuerpo: dict | None = None) -> bytes:
    encabezados = {"Authorization": f"Bearer {llave()}", "model": MODELO_GRATIS}
    datos = None
    if cuerpo is not None:
        encabezados["Content-Type"] = "application/json"
        datos = json.dumps(cuerpo).encode()
    for intento in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + ruta, datos, encabezados, method=metodo), timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 402:
                sys.exit("402: la API pide pago. Me detengo para no gastar.")
            if e.code == 429 and intento < 4:
                time.sleep(2 ** (intento + 1))
                continue
            sys.exit(f"HTTP {e.code}: {e.read()[:300]!r}")
        except (TimeoutError, socket.timeout, urllib.error.URLError) as e:  # a veces una llamada se queda colgada
            if intento < 4:
                print(f"  sin respuesta ({e}); reintento")
                continue
            raise
    raise RuntimeError("sin respuesta")


def voces(n: int) -> None:
    vistas: dict[str, dict] = {}
    for termino in BUSQUEDAS:
        params = {"page_size": 50, "language": "es", "sort_by": "task_count"}
        if termino:
            params["title"] = termino
        datos = json.loads(pedir("GET", "/model?" + urllib.parse.urlencode(params)))
        for m in datos["items"]:
            if m.get("type") == "tts" and not m.get("dmca_taken_down") and m["_id"] not in vistas:
                vistas[m["_id"]] = {"id": m["_id"], "titulo": m["title"], "idiomas": m.get("languages"),
                                   "usos": m.get("task_count"), "busqueda": termino or "(todas)",
                                   "descripcion": (m.get("description") or "")[:120]}
    lista = sorted(vistas.values(), key=lambda v: (v["busqueda"] == "(todas)", -(v["usos"] or 0)))
    for v in lista[:40]:
        print(f"{v['id']}  {v['usos']:>8}  [{v['busqueda']}]  {v['titulo']}")
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "candidatas.json").write_text(json.dumps(lista, ensure_ascii=False, indent=1), encoding="utf-8")
    (SALIDA / "voces.json").write_text(json.dumps(lista[:n], ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{len(lista)} candidatas; las primeras {n} quedan en voces.json (edítalo para cambiar la selección).")


def generar() -> None:
    lista = json.loads((SALIDA / "voces.json").read_text(encoding="utf-8"))
    total = len(lista) * len(TEXTOS)
    caracteres = sum(len(t.encode()) for t in TEXTOS.values()) * len(lista)
    print(f"{total} llamadas, {caracteres} bytes de texto, modelo {MODELO_GRATIS}: costo $0 (uso justo).")
    (SALIDA / "clips").mkdir(parents=True, exist_ok=True)
    for v in lista:
        for clave, texto in TEXTOS.items():
            destino = SALIDA / "clips" / f"{v['id']}_{clave}.wav"
            if destino.exists():
                continue
            inicio = time.time()
            audio = pedir("POST", "/v1/tts", {"text": texto, "reference_id": v["id"], "format": "wav",
                                             "sample_rate": 44100, "language": "es-MX", "latency": "normal"})
            destino.write_bytes(audio)
            print(f"  {destino.name}  {time.time() - inicio:.1f} s")


def pagina() -> None:
    lista = json.loads((SALIDA / "voces.json").read_text(encoding="utf-8"))
    filas = []
    for i, v in enumerate(lista):
        celdas = "".join(f'<td><audio controls preload="none" src="clips/{v["id"]}_{c}.wav"></audio></td>' for c in TEXTOS)
        filas.append(f"<tr><td>{i:02d}</td><td>{html.escape(v['titulo'])}</td>{celdas}</tr>")
    cabeza = "".join(f"<th>{html.escape(t)}</th>" for t in TEXTOS.values())
    (SALIDA / "escuchar.html").write_text(
        "<!DOCTYPE html><meta charset=utf-8><title>Fish S3 Pro · Oye Tessia</title>"
        "<style>body{font-family:system-ui;margin:2rem}td,th{padding:.3rem .6rem;border-bottom:1px solid #ddd}</style>"
        f"<h1>Fish Audio S3 Pro (gratis) · «Oye Tessia»</h1><table><tr><th>#</th><th>Voz</th>{cabeza}</tr>"
        + "".join(filas) + "</table>", encoding="utf-8")
    print(SALIDA / "escuchar.html")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("voces").add_argument("--n", type=int, default=12)
    sub.add_parser("generar")
    sub.add_parser("html")
    args = parser.parse_args()
    {"voces": lambda: voces(args.n), "generar": generar, "html": pagina}[args.cmd]()


if __name__ == "__main__":
    main()
