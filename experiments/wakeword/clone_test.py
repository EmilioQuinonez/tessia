"""Prueba de pronunciación con TTS que clona voces en español (experimento 02, ronda 3, opción A).

Toma hablantes reales de OpenSLR (español de Colombia y Venezuela, CC BY-SA 4.0), y cada modelo los clona
diciendo "Tesia"/"Tessia", sola y con "Oye". Emilio escucha y marca lo que no suene a "Tessia".

Cada modelo corre en su propio entorno (sus dependencias chocan):

    # 1. Elegir hablantes y clips de referencia (cualquier entorno con numpy y soundfile)
    .venv-tts/bin/python clone_test.py preparar
    # 2. Generar (Chatterbox usa el entorno del experimento 01, que ya lo tiene instalado)
    ../voz/.venv/bin/python clone_test.py generar --motor chatterbox
    .venv-tts/bin/python clone_test.py generar --motor f5
    .venv-tts/bin/python clone_test.py generar --motor xtts
    # 3. Página de escucha
    .venv-tts/bin/python clone_test.py html
    open salidas/clonacion/escuchar.html

Licencias (consultadas 2026-12-15): F5-Spanish CC BY-NC 4.0, XTTS-v2 CPML (no comercial), Chatterbox MIT.
Lo que se entrene con estas voces es de uso personal.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import random
import time
from pathlib import Path

import numpy as np
import soundfile as sf

RAIZ_REPO = Path(__file__).resolve().parents[2]
OPENSLR = Path(__file__).parent / "salidas" / "datos" / "openslr"
SALIDA = Path(__file__).parent / "salidas" / "clonacion"
REFERENCIAS = SALIDA / "referencias"

# Antes de importar librerías de Hugging Face: modelos dentro del repo (ignorado en git)
os.environ.setdefault("HF_HOME", str(RAIZ_REPO / "models" / "huggingface"))
os.environ.setdefault("TTS_HOME", str(RAIZ_REPO / "models" / "coqui"))
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

HABLANTES_POR_CARPETA = 3  # 4 carpetas (Colombia/Venezuela × mujer/hombre) → 12 hablantes
DURACION_REF = (4.0, 9.0)  # segundos del clip de referencia
SEMILLA = 2026

GRAFIAS = ["Tesia", "Tessia"]
FRASES = {"sola": "{g}.", "oye": "Oye, {g}."}
MOTORES = ["chatterbox", "f5", "xtts"]


# ---------- 1. Referencias ----------


def leer_indice(carpeta: Path) -> list[tuple[str, str, str]]:
    """(hablante, ruta wav, transcripción) de un conjunto de OpenSLR."""
    wavs = {p.stem: p for p in carpeta.rglob("*.wav")}
    filas = []
    for indice in carpeta.rglob("line_index.tsv"):
        for linea in indice.read_text(encoding="utf-8").splitlines():
            if "\t" not in linea:
                continue
            clip, texto = (parte.strip() for parte in linea.split("\t", 1))
            if clip in wavs:
                # Nombres tipo "cof_02121_01234567890": el segundo campo es el hablante
                filas.append((clip.split("_")[1], str(wavs[clip]), texto))
    return filas


def preparar() -> None:
    rng = random.Random(SEMILLA)
    REFERENCIAS.mkdir(parents=True, exist_ok=True)
    referencias = {}
    for carpeta in sorted(p for p in OPENSLR.iterdir() if p.is_dir()):
        filas = leer_indice(carpeta)
        por_hablante: dict[str, list[tuple[str, str]]] = {}
        for hablante, wav, texto in filas:
            por_hablante.setdefault(hablante, []).append((wav, texto))
        hablantes = sorted(por_hablante)
        rng.shuffle(hablantes)
        elegidos = 0
        for hablante in hablantes:
            candidatos = por_hablante[hablante]
            rng.shuffle(candidatos)
            for wav, texto in candidatos:
                info = sf.info(wav)
                if DURACION_REF[0] <= info.duration <= DURACION_REF[1]:
                    clave = f"{carpeta.name.removeprefix('es_')}_{hablante}"
                    audio, sr = sf.read(wav, dtype="float32")
                    sf.write(REFERENCIAS / f"{clave}.wav", audio, sr)
                    referencias[clave] = {"wav": f"referencias/{clave}.wav", "texto": texto}
                    elegidos += 1
                    break
            if elegidos == HABLANTES_POR_CARPETA:
                break
        print(f"{carpeta.name}: {len(hablantes)} hablantes, {elegidos} elegidos")
    (SALIDA / "referencias.json").write_text(json.dumps(referencias, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(referencias)} referencias en {REFERENCIAS}")


# ---------- 2. Motores ----------
# Cada cargador regresa sintetizar(texto, ruta_ref, texto_ref) -> (audio, sample_rate)


def cargar_chatterbox():
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS

    dispositivo = "mps" if torch.backends.mps.is_available() else "cpu"
    modelo = ChatterboxMultilingualTTS.from_pretrained(device=dispositivo)

    def sintetizar(texto, ref, _texto_ref):
        wav = modelo.generate(texto, language_id="es", audio_prompt_path=ref, exaggeration=0.5, cfg_weight=0.5)
        return wav.squeeze(0).detach().cpu().numpy(), modelo.sr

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

    def sintetizar(texto, ref, texto_ref):
        # F5 estima la duración en proporción al texto de referencia y con frases tan cortas las corta
        # (~0.5 s para "Oye, Tesia."). fix_duration es el total: referencia + lo generado, y la referencia
        # cuenta ya preprocesada (F5 le recorta los silencios; el resultado queda en caché por hash).
        ref_lista, _ = preprocess_ref_audio_text(ref, texto_ref, show_info=lambda *_: None)
        objetivo = 1.15 if texto.startswith("Oye") else 0.75
        wav, sr, _ = modelo.infer(
            ref, texto_ref, texto, show_info=lambda *_: None, seed=SEMILLA,
            fix_duration=sf.info(ref_lista).duration + objetivo,
        )
        return np.asarray(wav), sr

    return sintetizar


def cargar_xtts():
    os.environ.setdefault("COQUI_TOS_AGREED", "1")  # acepta la CPML (uso no comercial)
    from TTS.api import TTS

    tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cpu")  # en MPS falla con algunas operaciones

    def sintetizar(texto, ref, _texto_ref):
        wav = tts.tts(text=texto, speaker_wav=ref, language="es")
        return np.asarray(wav, dtype=np.float32), tts.synthesizer.output_sample_rate

    return sintetizar


def generar(motor: str) -> None:
    referencias = json.loads((SALIDA / "referencias.json").read_text(encoding="utf-8"))
    sintetizar = {"chatterbox": cargar_chatterbox, "f5": cargar_f5, "xtts": cargar_xtts}[motor]()
    carpeta = SALIDA / motor
    carpeta.mkdir(parents=True, exist_ok=True)
    inicio = time.perf_counter()
    total_audio = 0.0
    for clave, ref in referencias.items():
        for g in GRAFIAS:
            for nombre_frase, plantilla in FRASES.items():
                audio, sr = sintetizar(plantilla.format(g=g), str(SALIDA / ref["wav"]), ref["texto"])
                audio = np.asarray(audio, dtype=np.float32).reshape(-1)
                audio = audio / max(float(np.abs(audio).max()), 1e-6) * 0.9
                sf.write(carpeta / f"{clave}__{g}__{nombre_frase}.wav", audio, sr)
                total_audio += len(audio) / sr
        print(f"listo {motor} {clave}")
    segundos = time.perf_counter() - inicio
    print(f"{motor}: {segundos:.0f} s para {total_audio:.0f} s de audio ({total_audio / segundos:.2f}× tiempo real)")


# ---------- 3. Página ----------


def escribir_html() -> None:
    referencias = json.loads((SALIDA / "referencias.json").read_text(encoding="utf-8"))
    secciones = []
    for motor in MOTORES:
        if not (SALIDA / motor).exists():
            continue
        encabezado = "<th>Hablante</th><th>Voz original</th>" + "".join(f"<th>{g}</th>" for g in GRAFIAS)
        filas = []
        for clave, ref in referencias.items():
            celdas = [f"<th>{clave}</th>", f'<td><audio controls preload="none" src="{ref["wav"]}"></audio></td>']
            for g in GRAFIAS:
                partes = []
                for nombre_frase in FRASES:
                    wav = f"{motor}/{clave}__{g}__{nombre_frase}.wav"
                    partes.append(
                        f'<div><audio controls preload="none" src="{wav}"></audio>'
                        f'<label><input type="checkbox" data-id="{motor} · {clave} · {g} · {nombre_frase}"> mal</label></div>'
                    )
                celdas.append(f"<td>{''.join(partes)}</td>")
            filas.append(f"<tr>{''.join(celdas)}</tr>")
        secciones.append(f"<h2>{motor}</h2><table><tr>{encabezado}</tr>{''.join(filas)}</table>")
    pagina = f"""<!DOCTYPE html>
<html lang="es"><meta charset="utf-8"><title>Clonación de voces: Tessia</title>
<style>body{{font-family:system-ui;margin:2rem}}td,th{{border:1px solid #ccc;padding:.4rem;vertical-align:top}}
table{{border-collapse:collapse;margin-bottom:2rem}}audio{{height:28px;width:180px}}
div{{display:flex;gap:.4rem;align-items:center}}</style>
<h1>¿Suena a "Tessia" en español?</h1>
<p>Cada fila es un hablante real (OpenSLR, Colombia y Venezuela); "Voz original" es el clip que se clonó.
En cada celda: arriba la palabra sola, abajo "Oye, …". Marca <b>mal</b> lo que no suene a "Tessia"
(acento raro, palabra cortada, ruido o que diga otra cosa).</p>
{"".join(secciones)}
<p><button onclick="copiar()">Copiar lo marcado</button> <span id="ok"></span></p>
<script>
function copiar(){{
  const t=[...document.querySelectorAll('input:checked')].map(e=>e.dataset.id).join('\\n')||'(nada marcado)';
  navigator.clipboard.writeText(t); document.getElementById('ok').textContent='Copiado: pégalo en el chat';
}}
</script></html>"""
    (SALIDA / "escuchar.html").write_text(pagina, encoding="utf-8")
    print(f"página en {SALIDA / 'escuchar.html'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="paso", required=True)
    sub.add_parser("preparar", help="elige hablantes y clips de referencia de OpenSLR")
    g = sub.add_parser("generar", help="clona las voces con un motor")
    g.add_argument("--motor", choices=MOTORES, required=True)
    sub.add_parser("html", help="arma la página de escucha")
    args = parser.parse_args()
    if args.paso == "preparar":
        preparar()
    elif args.paso == "generar":
        generar(args.motor)
    else:
        escribir_html()


if __name__ == "__main__":
    main()
