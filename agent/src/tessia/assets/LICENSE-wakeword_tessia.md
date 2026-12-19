# Licencia del modelo `wakeword_tessia.onnx`

El modelo del wake word "Oye Tessia" se distribuye con la licencia
**[Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0)](https://creativecommons.org/licenses/by-nc-sa/4.0/)**,
**no** con la licencia Apache 2.0 del resto del repositorio.

El motivo es que sus negativos de entrenamiento (las features precalculadas de ACAV100M de openWakeWord)
tienen esa licencia. Por la misma razón, los modelos preentrenados de openWakeWord también la usan.

Autor: Emilio Santiago López Quiñonez, 2026. En el experimento 02 se llama `oye_tessia_r4b_2` (umbral 0.7). Cómo se entrenó y cómo se midió: [`docs/experimentos/02-wake-word-tessia.md`](../../../../docs/experimentos/02-wake-word-tessia.md).

## Qué se usó para entrenarlo

| Pieza | Fuente | Licencia |
|---|---|---|
| Código de entrenamiento y modelos base | [openWakeWord](https://github.com/dscripka/openWakeWord) (David Scripka) | Apache 2.0 |
| Negativos y conjunto de validación (features precalculadas de ACAV100M) | [davidscripka/openwakeword_features](https://huggingface.co/datasets/davidscripka/openwakeword_features) | CC BY-NC-SA 4.0 |
| Voces sintéticas | [Fish Audio](https://fish.audio) (voces públicas, modelo `s3-pro-free`) | Términos de uso de Fish Audio |
| Voces sintéticas | [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | Apache 2.0 |
| Voces sintéticas | [Piper](https://huggingface.co/rhasspy/piper-voices): `es_MX-claude` (Apache 2.0), `es_MX-ald` (Unlicense), `es_ES-carlfm` (dominio público), `es_ES-davefx` (CC0) | Según cada voz |
| Voces sintéticas | Piper `es_ES-sharvard` (Sharvard Corpus, Aubanel et al., 2014) | CC BY 3.0 |
| Voces sintéticas | Piper `es_AR-daniela` ([OpenSLR 61](https://www.openslr.org/61/)) | CC BY-SA 4.0 |
| Ruido de fondo | [AudioSet](https://research.google.com/audioset/) (Google) | CC BY 4.0 |
| Reverberación | [MIT Acoustical Reverberation Scene Statistics Survey](https://mcdermottlab.mit.edu/Reverb/IR_Survey.html) (Traer y McDermott, 2016) | CC BY 4.0 |

Las voces son sintéticas. Ni el modelo ni este repositorio contienen el audio de entrenamiento, y del modelo no se
puede reconstruir ninguna voz.
