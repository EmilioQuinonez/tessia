"""Prueba de pronunciación (experimento 02, §6 paso 2).

Genera una muestra de "Tessia" y "Oye, Tessia" por cada voz (Piper y Kokoro) y cada grafía,
y arma `salidas/pronunciacion/escuchar.html` para escucharlas y marcar las que suenan mal.
Imprime también los fonemas que usa Piper (espeak) para cada grafía.

Uso:
    .venv/bin/python pronunciation_test.py
    open salidas/pronunciacion/escuchar.html
"""

from __future__ import annotations

import html
import json
from pathlib import Path

import numpy as np
import soundfile as sf

RAIZ_REPO = Path(__file__).resolve().parents[2]
PIPER_DIR = RAIZ_REPO / "models" / "piper" / "es"
SALIDA = Path(__file__).parent / "salidas" / "pronunciacion"

GRAFIAS = ["Tessia", "Tesia", "Tésia"]
FRASES = {"sola": "{g}.", "oye": "Oye, {g}."}

# (nombre, archivo .onnx relativo a PIPER_DIR, speaker_id)
VOCES_PIPER = [
    ("piper es_MX-claude", "es_MX/claude/high/es_MX-claude-high.onnx", None),
    ("piper es_MX-ald", "es_MX-ald-medium.onnx", None),
    ("piper es_AR-daniela", "es_AR-daniela-high.onnx", None),
    ("piper es_ES-carlfm", "es_ES-carlfm-x_low.onnx", None),
    ("piper es_ES-davefx", "es_ES-davefx-medium.onnx", None),
    ("piper es_ES-mls_10246", "es_ES-mls_10246-low.onnx", None),
    ("piper es_ES-mls_9972", "es_ES-mls_9972-low.onnx", None),
    ("piper es_ES-sharvard #0", "es_ES-sharvard-medium.onnx", 0),
    ("piper es_ES-sharvard #1", "es_ES-sharvard-medium.onnx", 1),
]

# Kokoro promedia las voces separadas por coma (mezclas)
VOCES_KOKORO = ["ef_dora", "em_alex", "em_santa", "ef_dora,em_alex", "em_alex,em_santa"]


def archivo(voz: str, grafia: str, frase: str) -> str:
    limpio = voz.replace(" ", "_").replace("#", "").replace(",", "+")
    return f"{limpio}__{grafia}__{frase}.wav"


def generar_piper(filas: dict[str, dict[str, str]]) -> None:
    from piper_tts import PiperVoice, SynthesisConfig

    cargadas: dict[str, PiperVoice] = {}
    for nombre, ruta, speaker in VOCES_PIPER:
        if ruta not in cargadas:
            cargadas[ruta] = PiperVoice.load(str(PIPER_DIR / ruta))
        voz = cargadas[ruta]
        config = SynthesisConfig(speaker_id=speaker)
        for g in GRAFIAS:
            for clave, plantilla in FRASES.items():
                chunks = list(voz.synthesize(plantilla.format(g=g), syn_config=config))
                audio = np.concatenate([c.audio_float_array for c in chunks])
                nombre_wav = archivo(nombre, g, clave)
                sf.write(SALIDA / nombre_wav, audio, chunks[0].sample_rate)
                filas.setdefault(nombre, {})[f"{g}|{clave}"] = nombre_wav
                if clave == "sola" and nombre == VOCES_PIPER[0][0]:
                    print(f"  fonemas Piper de {g!r}: {''.join(chunks[0].phonemes)}")
        print(f"listo {nombre}")


def generar_kokoro(filas: dict[str, dict[str, str]]) -> None:
    from kokoro import KPipeline

    pipe = KPipeline(lang_code="e", repo_id="hexgrad/Kokoro-82M")
    for voz in VOCES_KOKORO:
        nombre = f"kokoro {voz}"
        for g in GRAFIAS:
            for clave, plantilla in FRASES.items():
                partes = [np.asarray(a, dtype=np.float32) for _, _, a in pipe(plantilla.format(g=g), voice=voz)]
                nombre_wav = archivo(nombre, g, clave)
                sf.write(SALIDA / nombre_wav, np.concatenate(partes), 24_000)
                filas.setdefault(nombre, {})[f"{g}|{clave}"] = nombre_wav
        print(f"listo {nombre}")


def escribir_html(filas: dict[str, dict[str, str]]) -> None:
    encabezado = "".join(f"<th>{html.escape(g)}</th>" for g in GRAFIAS)
    cuerpo = []
    for voz, celdas in filas.items():
        tds = []
        for g in GRAFIAS:
            partes = []
            for clave in FRASES:
                wav = celdas[f"{g}|{clave}"]
                partes.append(
                    f'<div><audio controls preload="none" src="{wav}"></audio>'
                    f'<label><input type="checkbox" data-id="{html.escape(voz)} · {g} · {clave}"> mal</label></div>'
                )
            tds.append(f"<td>{''.join(partes)}</td>")
        cuerpo.append(f"<tr><th>{html.escape(voz)}</th>{''.join(tds)}</tr>")
    pagina = f"""<!DOCTYPE html>
<html lang="es"><meta charset="utf-8"><title>Pronunciación de Tessia</title>
<style>body{{font-family:system-ui;margin:2rem}}td,th{{border:1px solid #ccc;padding:.4rem;vertical-align:top}}
table{{border-collapse:collapse}}audio{{height:28px;width:180px}}div{{display:flex;gap:.4rem;align-items:center}}</style>
<h1>¿Cómo pronuncia cada voz "Tessia"?</h1>
<p>En cada celda: arriba la palabra sola, abajo "Oye, …". Marca <b>mal</b> lo que no suene a "Tessia".</p>
<table><tr><th>Voz</th>{encabezado}</tr>{"".join(cuerpo)}</table>
<p><button onclick="copiar()">Copiar lo marcado</button> <span id="ok"></span></p>
<script>
function copiar(){{
  const t=[...document.querySelectorAll('input:checked')].map(e=>e.dataset.id).join('\\n')||'(nada marcado)';
  navigator.clipboard.writeText(t); document.getElementById('ok').textContent='Copiado: pégalo en el chat';
}}
</script></html>"""
    (SALIDA / "escuchar.html").write_text(pagina, encoding="utf-8")


def main() -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    filas: dict[str, dict[str, str]] = {}
    generar_piper(filas)
    generar_kokoro(filas)
    (SALIDA / "muestras.json").write_text(json.dumps(filas, ensure_ascii=False, indent=2), encoding="utf-8")
    escribir_html(filas)
    print(f"\n{sum(len(c) for c in filas.values())} muestras en {SALIDA}")


if __name__ == "__main__":
    main()
