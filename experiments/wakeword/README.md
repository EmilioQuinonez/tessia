# Experimento 02 — Wake word "Tessia" (spike)

> ⚠️ **Código experimental y desechable.** No se mantiene ni se importa desde `agent/`.
> Plan, método y resultados: [`docs/experimentos/02-wake-word-tessia.md`](../../docs/experimentos/02-wake-word-tessia.md).

Entrena modelos de [openWakeWord](https://github.com/dscripka/openWakeWord) para "Tessia" y "Oye Tessia"
con muestras sintéticas en español (Piper + Kokoro) y los mide con grabaciones reales y audio público.

## Requisitos (macOS, Apple Silicon)

```bash
brew install ffmpeg portaudio espeak-ng
```

Python 3.11 (Homebrew: `/opt/homebrew/bin/python3.11`). Espacio en disco: **~25 GB** (sobre todo los negativos precalculados).

## Instalación

Desde esta carpeta (`experiments/wakeword/`):

```bash
/opt/homebrew/bin/python3.11 -m venv .venv
.venv/bin/pip install -r requirements.lock.txt   # versiones exactas probadas
```

No usa APIs de pago. Fish Audio (ronda 4) se usa con su modelo gratis y lee `FISH_API_KEY` del `.env` de la raíz.

### Detalles de compatibilidad (2026-12-14)

| Problema | Solución |
|---|---|
| El extra `full` de openWakeWord fija TensorFlow 2.8 (no existe para Python 3.11/ARM) | Se instalan a mano solo las dependencias de entrenamiento; el modelo se exporta a ONNX |
| `acoustics` usa `scipy.special.sph_harm` (quitada en SciPy reciente) | `scipy<1.15` |
| torchaudio ≥ 2.9 quitó `torchaudio.info` | `torch==2.8.0`, `torchaudio==2.8.0` |
| openWakeWord busca sus modelos base dentro del paquete y pip no los instala | `train.sh` los copia de `models/openwakeword/` |
| macOS crea procesos con *spawn* y el script oficial pasa una `lambda` | `run_train.py` fuerza *fork* |
| La conversión final a TFLite necesita TensorFlow | `run_train.py` la omite; el agente usa ONNX |

## Uso (en orden)

| Paso | Comando | Tiempo (M3 Pro) |
|---|---|---|
| Voces de Piper en español | `.venv/bin/python -m piper.download_voices --download-dir ../../models/piper/es <voz> …` | ~1 min |
| Prueba de pronunciación | `.venv/bin/python pronunciation_test.py` → `salidas/pronunciacion/escuchar.html` | ~30 s |
| Ruido de fondo (AudioSet) | `.venv/bin/python prepare_background.py --partes 2` | ~5 min |
| Negativos precalculados y reverberación | ver §11.1 del documento (`hf_hub_download`) | ~10 min (17.3 GB) |
| Muestras sintéticas | `.venv/bin/python generate_clips.py <conjunto> --n 5000 --split train` (y `--n 1000 --split test`) | ~10 min por 6,000 |
| Entrenar | `./train.sh tessia` · `./train.sh oye_tessia` · `POS=oye_tessia NEG=negativos_r2 ./train.sh oye_tessia_r2` | ~6–7 min |
| Grabar pruebas con voz real | `.venv/bin/python record.py` (170 tomas en `recordings/exp02/`) | ~25 min |
| Grabar tomas para entrenar (ronda 4) | `.venv/bin/python record_train.py` (210 tomas en `recordings/exp02_entrenamiento/emilio/`; familia: `--persona <nombre> --corta`, 40 tomas) | ~30–40 min (familia ~6) |
| Voces de Fish (ronda 4, paso 1) | `python3 generate_fish.py muestras` → `../voz/.venv/bin/python generate_fish.py filtrar` → `python3 generate_fish.py html` (llave `FISH_API_KEY` en el `.env` de la raíz; modelo gratis) | ~5 min |
| Audio largo para falsos despertares | `.venv/bin/python prepare_eval_audio.py` (12.8 h) | ~5 min |
| Evaluar | `.venv/bin/python evaluate.py` (`--sin-largo` para solo grabaciones) | ~25 min la primera vez; luego usa caché |

Conjuntos de `generate_clips.py`: `tessia`, `oye_tessia`, `negativos` y `negativos_oye_te` (ronda 2).
Para la ronda 2, `salidas/clips/negativos_r2/` junta con enlaces `negativos` + `negativos_oye_te`.

## Probar un modelo en el agente

Copiar `salidas/entrenamiento/<modelo>.onnx` a `models/openwakeword/` y cambiar `WAKE_WORD_MODEL`
en `agent/src/tessia/config.py` **sin hacer commit** (hoy no se puede elegir por variable de entorno).

## Salidas (ignoradas en git)

```
salidas/
├── datos/            # negativos precalculados, validación, reverberación, ruido de fondo, audio largo
├── clips/            # muestras sintéticas por conjunto (+ índice .tsv con voz y texto)
├── entrenamiento/    # features, logs y modelos .onnx
├── pronunciacion/    # prueba de pronunciación
└── resultados/       # eval-*.md / eval-*.json y caché de puntajes del audio largo
```

Las grabaciones de Emilio están en `recordings/exp02/` (raíz del repo, ignorada en git).
