# Experimento 02 — Wake word propio "Tessia" (spike)

| Campo | Valor |
|---|---|
| Estado | ✅ Completado (2026-12-18): se elige **"Oye Tessia"**, modelo `oye_tessia_r4b_2` con umbral 0.7 |
| Rama | `feature/wakeWordTessia` (el plan va en `docs/experimento02WakeWord`) |
| Código | `experiments/wakeword/` |
| Equipo de pruebas | MacBook Pro M3 Pro, 18 GB, macOS — Python 3.11 — micrófono: AirPods Max |
| Fecha de inicio | 2026-12-14 (plan) · cierre: 2026-12-18 |

## 1. Objetivo

Entrenar un modelo de openWakeWord para que Tessia despierte con **su nombre** y no con el preentrenado
"hey jarvis" de la fase 1, que solo funciona pronunciado en inglés. Debe cumplir
[OBJ-02](../02-SRS.md#2-objetivos-smart) / RNF-03: **≥ 90 % de detección** (también con música a volumen normal)
y **≤ 1 falso despertar por cada 10 h** de audio de casa.

### Preguntas que debe responder

- ¿Un modelo entrenado solo con voces sintéticas en español (Piper + Kokoro) reconoce la voz real de Emilio?
- ¿"Tessia" sola (2–3 sílabas) se confunde demasiado con palabras comunes? ¿"Oye Tessia" se confunde menos?
- ¿Qué umbral da el mejor equilibrio entre detección y falsos despertares?
- ¿Cuánto tarda entrenar en la Mac y cuánto espacio en disco hace falta?
- ¿El modelo nuevo cuesta lo mismo que "hey jarvis" en el agente (~1.5 ms por pedazo de 80 ms)?

### Fuera de alcance

- **Voces de otras personas de la familia**: la detección se mide solo con la voz de Emilio (decisión del 2026-12-14).
  El resultado no garantiza el mismo desempeño con otras voces; se revisará en la fase 4 (perfiles de familia).
- **Micrófono lejano** (bocina o satélite a varios metros): los AirPods Max captan de cerca. Se probará con los satélites (fase 2).
- **Prueba en vivo de 10 h en casa**: se sustituye por audio público procesado más rápido que el tiempo real (§4.3).
- **Speaker ID** y el modelo verificador por persona de openWakeWord: solo se usan si hace falta (§7).
- **Picovoice Porcupine** u otros motores: se mencionan como alternativa si openWakeWord no cumple, pero no se evalúan aquí.

## 2. Hipótesis

- La detección con voz real llegará al 90 % si las muestras sintéticas tienen suficiente variedad
  (varias voces, velocidades y entonaciones, con ruido y reverberación agregados).
- El riesgo principal son los **falsos despertares**: la documentación de openWakeWord recomienda frases de 3–4 sílabas.
  Esperamos que **"Oye Tessia" tenga menos falsos despertares** que "Tessia" sola, con una detección parecida.
- Entrenar en la Mac es viable: el modelo es pequeño y se entrena sobre embeddings ya calculados.
  Generar las muestras y aumentarlas (agregarles ruido y reverberación) será lo que más tarde.

## 3. Candidatos

| Modelo | Tipo | Notas |
|---|---|---|
| **"Tessia"** | Local, entrenado aquí | La opción preferida si cumple: más corta y natural |
| **"Oye Tessia"** | Local, entrenado aquí | Respaldo: más larga, debería confundirse menos |
| "hey jarvis" (preentrenado) | Local, referencia | Solo para comparar falsos despertares con el mismo audio; su detección no es comparable |

Los dos modelos nuevos se entrenan con el mismo proceso, los mismos datos negativos y la misma configuración.

### 3.1 Generación de muestras sintéticas (positivas)

| Motor | Voces | Variación |
|---|---|---|
| Piper (local) | Las voces en español disponibles (`es_MX`, `es_ES`, `es_AR`; se listan al empezar). Ya está descargada `es_MX-claude-high` | `length_scale` (velocidad), `noise_scale` y `noise_w` (entonación) |
| Kokoro (local) | `ef_dora`, `em_alex`, `em_santa` y **mezclas** de sus embeddings de voz (comprobar que suenan bien) | Velocidad |

- Se prueban varias **grafías** ("Tessia", "Tesia", "Tésia") y se escuchan unas cuantas antes de generar en volumen,
  para descartar las que el TTS pronuncia mal.
- Se generan **frases que contienen el wake word** además de la palabra sola ("Tessia, ¿qué hora es?"),
  porque así se usa.
- **ElevenLabs no se usa** (costo y licencia del plan Free). Solo se consideraría si falta variedad, con aviso de costo y permiso previo.

## 4. Datos de prueba

Todo el audio se queda en la Mac. Las grabaciones de Emilio van en `recordings/exp02/` (fuera de git) y
**nunca se usan para entrenar**, solo para medir. Así la detección mide qué tan bien generaliza el modelo
y no si se memorizó la voz de Emilio.

### 4.1 Detección (positivas reales)

Emilio graba con los AirPods Max, con un script que muestra qué decir y corta cada toma:

| Conjunto | "Tessia" | "Oye Tessia" |
|---|---|---|
| Sin música, la palabra sola | 20 | 20 |
| Sin música, dentro de una petición ("Tessia, pon un timer…") | 20 | 20 |
| Con música a volumen normal en una bocina | 20 | 20 |
| **Total** | **60** | **60** |

Variar el tono (normal, cansado, apurado, en voz baja) y la velocidad entre tomas.

### 4.2 Frases trampa (negativas reales)

Emilio lee una vez cada frase del [anexo A](#anexo-a--frases-trampa) (50 frases con palabras que suenan parecido,
nombres de otros asistentes y frases que causaron falsos positivos en la v1). Se cuenta cuántas despiertan a cada modelo.
Esta lista **no se usa para entrenar**; las negativas parecidas del entrenamiento se generan aparte (§6, paso 3).

### 4.3 Falsos despertares por hora (negativas largas)

**Al menos 10 h** de audio en español que se procesa como archivo, no en vivo. A ~1.5 ms por cada pedazo de 80 ms,
la Mac analiza 10 h en ~10–15 min.

| Fuente | Horas | Para qué |
|---|---|---|
| Podcasts y programas de TV en español mexicano (descargados solo en local) | ~6 h | Conversación y TV, lo más parecido a la casa |
| Common Voice o MLS en español (licencias abiertas) | ~3 h | Muchas voces distintas; se puede repetir la prueba |
| Música con letra en español | ~1 h | RNF-03 pide aguantar música |

Las fuentes exactas (con enlace y fecha de consulta) se anotan en los resultados. Si se usa el conjunto de validación
precalculado de openWakeWord, se reporta aparte (es audio mayormente en inglés).

## 5. Métricas

| Métrica | Definición |
|---|---|
| Detección | % de las grabaciones de §4.1 en que el modelo pasa el umbral, por conjunto (sin música / en petición / con música) |
| Falsos despertares por 10 h | Despertares en el audio de §4.3, normalizados a 10 h. Después de una detección, el detector se reinicia igual que en el agente (`WakeWordDetector.reset`) |
| Frases trampa | Número de frases del anexo A (de 50) que despiertan al modelo |
| Curva de umbral | Detección y falsos despertares por 10 h para umbrales de 0.3 a 0.9 (pasos de 0.05) |
| Costo en el agente | ms por pedazo de 80 ms, mediana (p50) y p90 sobre 1,000 pedazos |
| Costo de entrenar | Tiempo de cada paso (generar, aumentar, entrenar) y GB en disco |

El umbral se elige con la curva y todas las métricas se reportan con ese mismo umbral (el agente usa 0.5 hoy).

## 6. Procedimiento

1. **Entorno**: venv de Python 3.11 en `experiments/wakeword/` con openWakeWord y sus dependencias de entrenamiento,
   Piper y Kokoro. Revisar el espacio en disco (hay ~65 GB libres el 2026-12-14) y descargar los negativos
   precalculados, el ruido de fondo y las respuestas al impulso de cuartos (para simular reverberación) que pide
   el proceso de entrenamiento de openWakeWord. Anotar los tamaños.
2. **Prueba de pronunciación**: generar ~10 muestras por voz y grafía, escucharlas y quedarse con las que suenan bien.
3. **Generar muestras**: positivas por frase (empezar con ~5,000 para iterar rápido; subir si hace falta) y
   negativas parecidas con las mismas voces (palabras como las del anexo A, pero **otra lista**).
4. **Entrenar** "Tessia" y "Oye Tessia" con la misma configuración. Medir tiempos.
5. **Grabar** las positivas reales (§4.1) y las frases trampa (§4.2) con los AirPods Max. Toma ~20 min.
6. **Evaluar** los dos modelos y "hey jarvis" con §4.1–§4.3 y sacar la curva de umbral.
7. **Iterar** si no se cumple (§7), una variable a la vez, anotando cada ronda en los resultados.
8. **Prueba corta en el agente**: copiar el mejor modelo a `models/openwakeword/` y usarlo un rato en la consola.

## 7. Criterios de éxito

| Criterio | Umbral | Tipo |
|---|---|---|
| Detección sin música (§4.1, ambos conjuntos) | ≥ 90 % | Obligatorio (OBJ-02) |
| Detección con música | ≥ 90 % | Obligatorio (RNF-03) |
| Falsos despertares (§4.3) | ≤ 1 por 10 h | Obligatorio (OBJ-02) |
| Frases trampa | ≤ 2 de 50 | Informativo: sirve para comparar los modelos |
| Costo en el agente | ≤ 5 ms por pedazo (p90) | Informativo |

**Elección**: si los dos cumplen, se queda **"Tessia"**. Si solo cumple "Oye Tessia", se elige ese y se actualizan
el SRS (RF-06, RNF-03) y la arquitectura.

**Si ninguno cumple**, en este orden:

1. Más variedad de muestras (más voces o mezclas, más aumentos de ruido y música) y más negativas parecidas.
2. Modelo verificador de openWakeWord con la voz de Emilio. Baja los falsos despertares, pero **solo funciona con
   su voz**: rompe el uso familiar y habría que decidirlo con Emilio.
3. Según el [roadmap](../06-ROADMAP.md#4-riesgos-del-calendario), el MVP cierra con "hey jarvis" y OBJ-02 se reporta
   como no cumplido, con su análisis y la alternativa siguiente (por ejemplo, evaluar Porcupine en otro experimento).

## 8. Organización del código

```
experiments/wakeword/
├── README.md
├── requirements.txt
├── generate_clips.py    # muestras sintéticas con Piper y Kokoro
├── train_config/        # configuración de entrenamiento de cada modelo
├── record.py            # graba positivas y frases trampa (muestra qué decir)
├── evaluate.py          # detección, falsos despertares por hora, frases trampa y curva de umbral
└── salidas/             # muestras, modelos y resultados (ignorado en git)
```

No hace falta `.env.example`: el experimento no usa APIs de pago. El audio de §4.3 y los datos de entrenamiento
se guardan en `salidas/`, fuera de git.

## 9. Privacidad y costos

- **Nada sale de la Mac.** Solo se descargan datos públicos (negativos precalculados, ruido de fondo, audio de §4.3).
- Las grabaciones de Emilio se quedan en `recordings/exp02/`, no se usan para entrenar y se pueden borrar al terminar.
- **Costo: $0** (Piper y Kokoro son locales; ElevenLabs no se usa).
- **Licencias**: revisar la licencia de los datos de entrenamiento (en especial los negativos precalculados) antes
  de publicar el modelo entrenado. Mientras tanto vive en `models/`, que está fuera de git.

## 10. Qué pasa con el experimento al terminar

- Este documento se queda como registro de la decisión.
- El código de `experiments/wakeword/` se congela.
- Si cumple: el modelo sustituye a "hey jarvis" en el agente (`tessia-setup` y la configuración del wake word),
  en un PR aparte con sus tests, y se actualizan el SRS, la arquitectura (ADR-18) y `CLAUDE.md`.

## 11. Resultados

### 11.1 Entorno (2026-12-14)

- venv con Python 3.11: openWakeWord 0.6.0, Kokoro 0.9.4, Piper 1.9.1, torch 2.15 (MPS disponible).
- El extra `full` de openWakeWord fija TensorFlow 2.8 y ONNX 1.14, que no existen para Python 3.11 en ARM.
  No hacen falta: el script de entrenamiento exporta a ONNX con `torch.onnx`, y TFLite no se usa.
  Se instalan a mano solo las dependencias de entrenamiento (`requirements.txt`).
- `acoustics` usa `scipy.special.sph_harm`, que ya no existe en SciPy reciente → se fija `scipy<1.15`.
- Datos descargados en `salidas/datos/`: negativos precalculados ACAV100M (**17.3 GB**, ~2,000 h),
  conjunto de validación (0.18 GB) y respuestas al impulso del MIT.

### 11.2 Prueba de pronunciación (2026-12-14)

`pronunciation_test.py`: 84 muestras (14 voces × 3 grafías × "sola"/"Oye, …") en ~30 s; Emilio las escuchó.
Piper (espeak) transcribe "Tessia" con s doble (`tˈessja`) y "Tesia"/"Tésia" igual (`tˈesja`).

| Voz | Resultado |
|---|---|
| Piper `es_ES-mls_10246`, `es_ES-mls_9972` | ❌ Mal en las 3 grafías → **descartadas** |
| Piper `es_AR-daniela` | ❌ Mal con "Tessia" (s doble); bien con "Tesia" y "Tésia" → se usa sin "Tessia" |
| Piper `es_MX-claude`, `es_MX-ald`, `es_ES-carlfm`, `es_ES-davefx`, `es_ES-sharvard` (2 hablantes) | ✅ Bien en las 3 grafías |
| Kokoro `ef_dora`, `em_alex`, `em_santa` y mezclas | ✅ Bien en las 3 grafías |

Quedan **7 hablantes de Piper** y Kokoro con **mezclas al azar** de sus 3 voces (pesos de una distribución de Dirichlet),
para tener muchas voces intermedias.

Emilio escuchó además 40 muestras con velocidad, entonación y mezclas de Kokoro al azar: **todas bien**.

### 11.3 Datos y entrenamiento (2026-12-14 y 2026-12-15)

| Pieza | Resultado |
|---|---|
| Muestras sintéticas (`generate_clips.py`, 8 procesos) | 18,000 en ~40 min: "Tessia", "Oye Tessia" y negativas, 5,000 + 1,000 cada una (~9 por segundo) |
| Ruido de fondo (`prepare_background.py`) | AudioSet partes 00 y 01: 1,000 clips, **2.76 h**, 306 MB |
| Aumento de datos y features | ~2 min por modelo |
| Entrenamiento (50,000 pasos, CPU) | ~4–4.5 min por modelo. **Mucho más rápido de lo estimado** (se calculaban 30–60 min) |
| Modelo resultante | 205 KB en ONNX |

Revisión rápida de "Tessia" con 300 muestras sintéticas de prueba (sin aumento): detecta el 95.7 % y se activa
con el 1.3 % de las negativas (umbral 0.5). Es una cota optimista: son voces parecidas a las del entrenamiento.

### 11.4 Ronda 1: grabaciones de Emilio (2026-12-15)

`record.py` con los AirPods Max: 60 tomas por modelo y las 50 frases trampa. La música sonó en una bocina.
Umbral 0.5:

| Modelo | Sola | En petición | Con música | Frases trampa |
|---|---|---|---|---|
| "Tessia" | 45 % | 60 % | 60 % | 0 de 50 |
| "Oye Tessia" | 75 % | 80 % | 65 % | 0 de 50 |
| "hey jarvis" (referencia) | — | — | — | 1 de 50 (la #44, "Hey Jarvis, prende la luz") |

Observaciones:

- Los puntajes son **de todo o nada** (~0.95 o ~0.01): los fallos no están cerca del umbral y moverlo no ayuda.
- **En voz baja, "Tessia" falla siempre** (0.00–0.01 en las 4 tomas): ninguna voz sintética susurra.
- "Oye Tessia" es claramente más robusto que "Tessia" sola, como decía la hipótesis.

### 11.5 Falsos despertares en audio largo (2026-12-15)

`prepare_eval_audio.py`. **Desviación del plan (§4.3)**: no se usaron podcasts ni TV mexicana (habría que descargarlos
de YouTube). En su lugar, 12.77 h de fuentes públicas: MLS español `9_hours` (audiolibros, 9.18 h), FLEURS `es_419`
de prueba (español latinoamericano leído, 3.17 h) y clips de música de la parte 05 de AudioSet (0.43 h, distinta de
las de entrenamiento). Las tres con CC BY 4.0 (consultado 2026-12-15). Es habla leída: probablemente **subestima**
lo que pasa en una casa.

| Modelo | Umbral 0.5 | Umbral 0.7 | Umbral 0.9 |
|---|---|---|---|
| "Tessia" | 15.7 por 10 h | 11.7 | 5.5 |
| "Oye Tessia" | 7.8 | 3.9 | 2.3 |
| "hey jarvis" | 0.0 | — | — |

Casi todos los despertares vinieron de MLS. Costo en el detector: ~1.8–2.1 ms por pedazo de 80 ms, igual que "hey jarvis".

### 11.6 Prueba en vivo en el agente (2026-12-15)

"Oye Tessia" se probó en `tessia console` cambiando temporalmente `WAKE_WORD_MODEL` (sin commit). Con frases sugeridas
por Claude que no se usaron para entrenar, **despertó con "oye, te decía", "oye, Tesla" y "oye, te sirvo"**.
La familia "oye, te…" es muy común en el español de México, y "te decía" ya era un falso positivo de la v1.

### 11.7 Ronda 2: negativas "oye, te…" (2026-12-15)

Se agregaron 40 frases de la familia "oye, te…" a las negativas (3,000 + 600 muestras). No se incluyeron las 3 frases
de la prueba en vivo, ni las del anexo A, para poder volver a probarlas sin trampa. Mismas positivas y configuración
(`oye_tessia_r2.yml`).

| Modelo | Sola | Petición | Música | Trampa | Falsos por 10 h (0.5) | (0.8) |
|---|---|---|---|---|---|---|
| "Oye Tessia" r1 | 75 % | 80 % | 65 % | 0 | 7.8 | 2.3 |
| "Oye Tessia" r2 | 75 % | 90 % | 70 % | 1 (#38, 0.58) | 10.2 | 4.7 |

En vivo, con la r2: las 3 frases **ya no la despiertan si se dicen articulando bien, pero sí si se dicen bajo y sin
vocalizar** (dicho así, "oye te decía" suena casi igual que "oye tesia"). Además **despertó dos veces sin que nadie
hablara**. El agente no guarda audio (RI-01) ni el puntaje, así que no se sabe qué la activó. La primera vez la
evaluación del audio largo estaba corriendo en la Mac; no reproduce sonido, pero no se descartó del todo.

Observaciones:

- **Ningún modelo cumple con ningún umbral**: lo mejor es la r1 a 0.8 (68 % de detección y 2.3 falsos por 10 h) o la r2
  a 0.5 (78 % y 10.2). Las metas son ≥ 90 % y ≤ 1.
- La r2 arregló la familia "oye, te…" dicha normal, pero no el problema de fondo: los falsos despertares no bajaron.
- **Hipótesis principal: falta variedad de voces.** Hay unas 10 voces "reales" (7 de Piper y 3 de Kokoro, más sus mezclas);
  los modelos oficiales de openWakeWord usan ~900 hablantes. "hey jarvis" no se despertó ni una vez en 12.8 h.

### 11.8 Siguientes pasos propuestos (por decidir con Emilio)

1. **Ronda 3 con mucha más variedad de voces**: el modelo de Piper en inglés con ~900 hablantes (LibriTTS),
   alimentado con fonemas en español. Antes, una prueba de pronunciación como la §11.2. Chatterbox se descartó para
   esto porque alucinaba en el experimento 01.
2. **Doble verificación**: al detectar el wake word, Whisper (local) transcribe los últimos ~1.5 s y, si no dice
   "Tessia", Tessia se vuelve a dormir. Ataca los falsos despertares por frases parecidas y por ruidos, pero agrega
   ~300–700 ms antes del sonido (RF-07 pide ≤ 300 ms). Es un cambio de arquitectura: necesitaría un ADR.
3. **Registrar el puntaje** de cada despertar en el agente (solo el número, sin audio), para diagnosticar los
   despertares de la prueba en vivo.

Emilio eligió empezar por la ronda 3. El registro del puntaje queda para después, en su propia rama, porque
toca `agent/` y no el experimento. La doble verificación se deja para el final, solo si la ronda 3 no basta.

### 11.9 Ronda 3: más voces con Piper LibriTTS (plan, 2026-12-15)

**Voz**: `en_US-libritts_r-medium` (904 hablantes, ~75 MB, en `models/piper/en/`). Es un modelo en inglés, pero
Piper trabaja con fonemas IPA de espeak: se fonemiza el texto **en español** (`es-419`) y se le pasan esos fonemas.
"Tesia" y "Tessia" solo usan fonemas que también existen en inglés (`tˈesja`, `tˈessja`). En "Oye" aparece `ʝ`, que el
inglés no tiene; se cambia por `j` (la "y" de *yes*), que suena casi igual.

**Riesgo**: que todas las voces suenen con acento gringo y el modelo aprenda un "Tessia" que nadie en casa dice.
Por eso las voces de LibriTTS se **suman** a las de la ronda 1 (Piper en español y Kokoro), no las reemplazan.

**Pasos**:

1. **Prueba de pronunciación** (`pronunciation_test.py --libritts`): 40 hablantes al azar (semilla fija), "Tesia" y
   "Tessia", sola y con "Oye". Emilio las escucha y marca las que no suenan a "Tessia". **Si se descartan más de la
   mitad, la ronda 3 no sigue** y se pasa a la siguiente alternativa.
2. Si pasa: generar positivas con una mezcla de voces (proporción por decidir según el paso 1) y las mismas negativas
   de la ronda 2; entrenar `oye_tessia_r3` y evaluar igual que las rondas 1 y 2 (grabaciones, audio largo y en vivo).

**Resultado del paso 1 (2026-12-15)**: 164 muestras (40 hablantes + referencia `es_MX-claude`) en ~3 s. Emilio las
escuchó: **todas suenan muy gringas**. Los fonemas en español no bastan: el acento viene de la voz, no del texto.
Se cumple el criterio de corte → **la ronda 3 con LibriTTS no sigue**. El modelo se queda en `models/piper/en/`
por si sirve para negativas.

### 11.10 Ronda 3, opción A: TTS que clonan voces en español (2026-12-15)

En lugar de LibriTTS, tres TTS que clonan una voz a partir de un clip: **Chatterbox multilingüe** (MIT, ya instalado
desde el experimento 01), **F5-TTS en español** (`jpgallegoar/F5-Spanish`, CC BY-NC 4.0) y **XTTS-v2** (`coqui-tts` 0.28,
CPML no comercial). Las licencias no comerciales no son problema: el modelo que se entrene es de **uso personal**.

**Voces de referencia**: OpenSLR 72 (Colombia) y 75 (Venezuela), voluntarios leyendo, CC BY-SA 4.0, ~4 GB.
Tienen **56 hablantes** en total (16 + 17 + 11 + 12), no 900. No se usan MLS ni FLEURS porque son el audio de evaluación.
Common Voice en español (26,896 hablantes, CC0, con acento mexicano) queda como siguiente fuente si hace falta; pesa
~48 GB y se descarga desde Mozilla Data Collective con cuenta.

**Ajustes**: F5 calcula la duración en proporción al texto de referencia y cortaba "Oye, Tesia" a ~0.5 s; se fija en
0.75 s (sola) y 1.15 s (con "Oye"). XTTS necesita `transformers<5` y `datasets<4.5`. Cada motor corre en su entorno:
Chatterbox en `experiments/voz/.venv` y los otros dos en `experiments/wakeword/.venv-tts`.

**Prueba de pronunciación** (`clone_test.py`): 12 hablantes (3 por carpeta) × "Tesia"/"Tessia" × sola/"Oye", con la voz
original al lado. Emilio marcó lo que no sonaba a "Tessia":

| Motor | Mal (de 48) | Mal con "Oye" (de 24) | Tiempo por muestra (M3 Pro) | Muestras de más de 3 s |
|---|---|---|---|---|
| **XTTS-v2** (CPU) | **6 (13 %)** | **2 (8 %)** | ~1.5 s | 5 |
| F5-TTS español (MPS) | 15 (31 %) | 6 (25 %) | ~4.2 s | 0 (duración fija) |
| Chatterbox multilingüe (MPS) | 25 (52 %) | 11 (46 %) | ~10 s | 17 |

- Chatterbox no pasa el criterio de corte (más de la mitad mal) y además alucina: alarga un tercio de las muestras.
- **Los errores se concentran en 3 hablantes** (`ve_male_03397`, `ve_female_06136`, `co_female_07508`), que fallan en los
  tres motores: el problema parece estar en sus clips de referencia, no en el motor.
- **XTTS-v2 es el que menos falla y el más rápido.**
- **Las muestras buenas de F5 suenan muy bien**, mejor que las de XTTS según Emilio. Sus fallos se concentran en los
  3 hablantes de arriba, así que con un filtro automático (Whisper) puede aportar calidad y variedad de entonación.

### 11.11 Ronda 3, prueba chica: `oye_tessia_r3` (2026-12-15)

`generate_cloned.py`: cada muestra usa un hablante de OpenSLR al azar, uno de sus clips como referencia, un texto de
"Oye Tessia" y una velocidad al azar. 8 de los 56 hablantes (2 por carpeta) quedan solo para test. XTTS (CPU) y F5 (MPS)
corrieron a la vez: **85 min** para 2,200 + 1,100 muestras.

**Filtro con Whisper** large-v3-turbo (~40 min): se queda una muestra si su transcripción, sin espacios ni puntuación,
contiene "oye" + "tesia" (con variantes como "O yetesia" u "Oye, texia") y dura ≤ 2.5 s.

| Motor | Buenas (train) | Buenas (test) | Rechazos típicos |
|---|---|---|---|
| XTTS | 1,265 de 1,900 (67 %) | 212 de 300 | **"Oye (te) decía" (~350 de 635)** y muestras de más de 2.5 s (160) |
| F5 | 656 de 950 (69 %) | 95 de 150 | "Gracias." o "¡Suscríbete al canal!" (audio roto: Whisper alucina) y **"Oye, te decía" (28)** |

La primera versión del filtro exigía "oye" y "tesia" como palabras separadas y rechazó ~100 buenas; se corrigió
(`rescatar`, sin volver a transcribir).

**Conjunto**: train = 1,265 XTTS + 656 F5 + 3,079 de la ronda 1 (5,000, como antes); test = 212 + 95 + 500.
Mismas negativas y configuración que la r2 (`oye_tessia_r3.yml`). Entrenamiento: 7 min.

| Modelo (umbral 0.5) | Sola | Petición | Música | Trampa | Falsos por 10 h |
|---|---|---|---|---|---|
| "Oye Tessia" r2 | 75 % | **90 %** | 70 % | 1 | 10.2 |
| "Oye Tessia" r3 | 75 % | **25 %** | 45 % | 0 | 6.3 |

**La r3 es peor.** Con tus grabaciones de "Oye Tessia, <petición>" la detección se desploma. Los falsos despertares bajan,
pero no llegan a la meta y no compensan. Ningún umbral la salva: a 0.3 detecta el 55 %.

Diagnóstico (sin cambiar nada):

- La r3 se activa **en el mismo instante** que la r2, pero con mucho menos puntaje: se volvió más estricta, no más lenta.
- Con sus **propias muestras de test va muy bien**: 96 % de XTTS, 100 % de F5 y 99 % de la ronda 1.
  Falla solo con la voz real de Emilio.
- **Descartado: falta de agudos en el micrófono.** Energía por encima de 4 kHz: grabaciones de Emilio 1.5 %,
  clonadas 2.0–2.1 %, ronda 1 4.0 %. Las clonadas se parecen *más* a sus grabaciones que la ronda 1.
- **Descartado: "aprendió a esperar silencio después del nombre".** Al pegar otra frase justo después de las muestras
  sintéticas de test, la r3 las detecta igual que antes (96 %, 100 % y 99 %).
- **Hipótesis principal (sin probar): las positivas clonadas que pasaron están demasiado cerca del límite.**
  Los dos motores pronuncian "Oye, Tesia" muchas veces como "oye, te decía" (~18 % de lo que generó XTTS). Lo que pasó
  el filtro probablemente incluye muchas pronunciaciones "límite" que Whisper todavía entiende como "Tesia". Junto con
  las negativas "oye, te…" de la r2, el modelo aprende una frontera muy angosta. Esto cuadra con que sea más estricto
  y tenga menos falsos despertares. Un "Oye Tessia, prende…" real, dicho de corrido, quedaría del lado de "te decía".
- **Sin medir: la variación entre entrenamientos.** Cada ronda es un solo entrenamiento y cada categoría tiene 20 grabaciones.
  No se sabe cuánto cambiaría la r2 o la r3 con solo volver a entrenarla.

### 11.12 Variación entre entrenamientos y ensambles (2026-12-16)

`openwakeword.train` no fija semilla: la inicialización y el aumento de datos cambian en cada corrida. La r2 y la r3 se
volvieron a entrenar con los mismos datos y la misma configuración (`oye_tessia_r2b`, `oye_tessia_r3b`; ~7 min cada una).

| Modelo (umbral 0.5) | Sola | Petición | Música | Total | Trampa | Falsos por 10 h |
|---|---|---|---|---|---|---|
| r2 | 75 % | 90 % | 70 % | 78 % | 1 | 10.2 |
| r2b | 75 % | 65 % | 55 % | 65 % | 0 | 6.3 |
| r3 | 75 % | 25 % | 45 % | 48 % | 0 | 6.3 |
| r3b | 75 % | 40 % | 45 % | 53 % | 0 | 5.5 |

- **La variación es grande**: con los mismos datos, la detección total cambia 13 puntos y "petición" 25. Las diferencias
  entre rondas de §11.4–§11.7 están en buena parte dentro de ese ruido.
- **La r3 es peor que la r2 en las dos corridas** (48–53 % contra 65–78 %): las voces clonadas no ayudaron.
- **"Sola" se queda en 75 % en todas**: las mismas 5 tomas (voz baja) fallan siempre. Ningún dato sintético lo arregla.

**Ensambles** (promedio de los puntajes de varios modelos; cada uno cuesta ~1.8 ms por pedazo, así que 3 caben en el
límite de 5 ms). Calculado con los puntajes guardados, sin entrenar:

| Ensamble | Umbral | Detección | Trampa | Falsos por 10 h |
|---|---|---|---|---|
| r2 solo | 0.5 | 78 % | 1 | 10.2 |
| r1 + r2 + r2b | 0.4 | 78 % | 0 | 6.3 |
| r1 + r2 + r2b | 0.5 | 70 % | 0 | 3.9 |
| r1 + r2 + r2b | 0.7 | 61 % | 0 | 1.6 |
| r2 + r2b + r3 + r3b | 0.4 | 65 % | 0 | 4.7 |

El ensamble mejora el balance (misma detección con ~40 % menos falsos despertares), pero **ninguna combinación se acerca
a ≥ 90 % y ≤ 1 a la vez**. Con datos sintéticos el experimento parece haber tocado techo: lo que falla (voz baja, petición
dicha de corrido, música) es justo lo que ninguna voz sintética reproduce.

### 11.13 Ronda 4: grabaciones reales para entrenar (plan, 2026-12-16)

Emilio quiere quedarse con "Oye Tessia", así que la ronda 4 entrena con su voz real (opción C). **Las 170 tomas de
`recordings/exp02/` siguen sin usarse para entrenar**: las nuevas van en otra carpeta y la evaluación no cambia.

`record_train.py` guarda en `recordings/exp02_entrenamiento/<persona>/` (fuera de git; nunca sale de la Mac):

| Conjunto | Tomas (Emilio) | Para qué |
|---|---|---|
| `positivas/sola` | 40 | Tonos variados; **voz baja en 1 de cada 4** (las 5 tomas que siempre fallan) |
| `positivas/peticion` | 50 | "Oye Tessia" pegado a la petición, de corrido. Peticiones distintas a las de la evaluación |
| `positivas/musica` | 30 | Con música en una bocina |
| `positivas/ruido` | 20 | Con otro ruido: tele, ventilador, agua, cocina |
| `negativas/oye_te` | 40 | La familia "oye, te…" dicha **bajo y sin articular**, como en la prueba en vivo |
| `negativas/parecidas` | 20 | Nombres y palabras parecidas que no están en el anexo A |
| `negativas/platica` | 10 | Frases comunes de la casa |
| **Total** | **210** | ~30–40 min |

Para la familia hay una lista corta (`--corta`: 15 sola, 15 petición y 10 "oye, te…"; ~6 min por persona).

Decisiones y riesgos:

- **"Oye, te decía", "oye, te sirvo" y "oye, Tesla" sí se graban como negativas.** En §11.7 se dejaron fuera para
  volver a probarlas en vivo, pero son la causa principal de los falsos despertares. A cambio, la prueba en vivo de
  esas 3 ya no es limpia; las 50 frases trampa del anexo A siguen intactas.
- **Corte de las peticiones**: openWakeWord espera que la palabra termine al final del clip. Al preparar los datos,
  Whisper (con marcas de tiempo por palabra) corta cada toma justo después de "Tessia", y se conserva cómo suena
  pegada a la siguiente palabra.
- **Proporción**: 140 positivas reales contra ~5,000 sintéticas. Se repiten (con el aumento de datos de siempre:
  ruido y reverberación) hasta ser ~30 % de las positivas, y se apartan ~15 % de las tomas como prueba interna.
- **Se ajusta a la voz de Emilio** (y de quien grabe): una visita podría tener que repetirlo. Para la casa es aceptable.
- **Mismo micrófono** (AirPods Max) en la evaluación y en el entrenamiento: el resultado puede salir optimista para
  otros micrófonos (cliente web, satélites). Se anota como limitación.
- Por la variación de §11.12, se entrenan 3 modelos y se mide cada uno y su ensamble.

**Uso real (Emilio, 2026-12-16)**: casi nunca le hablará en voz baja, normalmente la despierta primero y luego pide,
y la música saldrá de la misma bocina que escucha (la cancelación de eco la quita). Por eso, además del total, se
reporta un resultado de **uso real**: tomas "sola" sin las de voz baja. El total sigue reportándose igual.

### 11.14 Prueba chica con Fish Audio S3 Pro gratis (2026-12-16)

Emilio consiguió una llave de Fish Audio. El modelo `s3-pro-free` cuesta $0 bajo "uso justo", sin límite publicado ni
fecha de fin en la documentación (consultada el 2026-12-16). Los términos permiten uso personal no comercial y prohíben
usar el audio para entrenar modelos que compitan con Fish (un wake word no compite). Sin el encabezado
`model: s3-pro-free` la API usa `s3-pro`, que es de pago: `fish_test.py` lo manda siempre y se detiene con un 402.

Su biblioteca pública tiene ~160 voces en español latino, la mayoría personajes y personas reales. **Se usaron solo
voces genéricas** (sin personajes ni personas reales): 16 voces × "Oye, Tessia." / "Oye, Tesia." = 32 clips en ~1 s cada uno.

| Motor | Pasan el filtro de Whisper (§11.11) |
|---|---|
| XTTS-v2 (r3) | 67 % |
| F5-Spanish (r3) | 69 % |
| **Fish S3 Pro gratis** | **31/32 (97 %)** |

El acento es mexicano o latino neutro, a diferencia de las voces colombianas y venezolanas de OpenSLR.

**Escucha de Emilio**: 15 de 16 voces suenan bien. "Pibble" se entiende pero suena a caricatura; se descarta y se
evitan las voces animadas o de personaje. **Emilio decidió hacer la ronda 4 con la API de Fish.**

### 11.15 Ronda 4 con Fish Audio (plan aprobado, 2026-12-16)

Reemplaza el uso de `record_train.py` por ahora: las grabaciones reales para entrenar (§11.13) quedan como opción si
Fish no basta. Pasos, en orden:

1. **Más voces** (~100 llamadas): buscar ~50 voces genéricas (mitad mujeres; sin personajes, personas reales ni voces
   animadas) y armar una página de escucha corta para que Emilio quite las que suenen raro.
2. **Positivas** (~3,500): "Oye Tessia" con puntuación variada, grafías Tessia/Tesia, velocidad 0.85–1.2 y algunas con
   etiquetas `<soft>`/`<fast>`. Filtro de Whisper (§11.11). Prueba interna con voces completas apartadas.
3. **Negativas** (~3,000): familia "oye, te…" (las 40 de la r2, más "oye, te decía", "oye, te sirvo" y "oye, Tesla")
   y nombres parecidos. El anexo A sigue fuera.
4. **Entrenar** 2 corridas de cada versión: **r4a** (solo Fish) y **r4b** (Fish + ronda 1). Medir cada modelo y el
   ensamble; reportar total y uso real (§11.13).

Generación: ~6,600 llamadas en serie (~2 h), siempre con `s3-pro-free`. Si se repiten los 429 se detiene y se avisa;
se puede repartir en dos días.

### 11.16 Ronda 4, paso 1: voces (2026-12-17)

`generate_fish.py`. La búsqueda de la biblioteca pública de Fish con ~37 términos ("narradora", "señora", "abuelo",
"mexicana", "locutor"…) dio ~11,500 voces en español. Se filtraron las que, según su descripción, tienen acento mexicano
o latino, y se eligieron a mano **50 nuevas: 25 de mujer y 25 de hombre**, de varias edades (incluye "Abuela",
"ANCIANO" y "señora mexicana"). Se dejaron fuera personajes, personas reales, youtubers y voces de terror o de
caricatura. Con las 15 de la prueba chica son **65 voces** (35 de mujer, 30 de hombre).

Cada voz nueva dijo "Oye, Tessia." y "Oye, Tesia." (100 llamadas, $0):

| | Clips |
|---|---|
| Pasan el filtro de Whisper | 89/100 |
| Whisper escribe "Oye, te decía" | 7 |
| Whisper escribe "Oye, te sea" u "Ollete ya" | 4 |

Los rechazos son clips muy cortos (~0.6–0.9 s). **Escucha de Emilio**: ninguna voz suena mal; las rechazadas no dicen
"Oye Tessia" de corrido y por eso Whisper no lo reconoce. **Se quedan las 50**: el filtro decide clip por clip en el
paso 2, así que los clips cortados se tiran y el resto de la voz se usa. Las que dicen "te decía" se siguen tirando:
como positivas confundirían al modelo con la frase trampa.

Una llamada tardó más de 120 s y se cortó; para la generación grande se reintenta también al vencer el tiempo.

### 11.17 Ronda 4, pasos 2 a 4: datos, entrenamiento y evaluación (2026-12-17 y 2026-12-18)

**Datos** (`generate_fish.py`, todo con `s3-pro-free`, $0; ~6,600 llamadas en ~2 h, sin 429 ni 402; ~20 llamadas se
quedaron colgadas y se reintentaron). 10 voces completas (5 y 5, al azar con semilla fija) quedaron solo para la prueba
interna.

| Conjunto | Generadas | Pasan el filtro de Whisper | Train | Test |
|---|---|---|---|---|
| Positivas | 3,500 | 3,252 (93 %) | 2,791 | 461 |
| Negativas | 3,000 | 3,000 (100 %) | 2,538 | 462 |

- En las positivas, la etiqueta (`<soft>`, `<fast>`), la grafía y la velocidad no cambian la tasa (92–93 %). La
  puntuación sí: "¡Oye, Tessia!" pasa 97–98 % y "Oye, Tessia," / "Oye, Tessia..." / "¿Oye, Tessia?" 89–90 %.
- El rechazo más común es "Oye, te decía" (111 clips). Cuatro voces fallan mucho ("femenino 2" 26 %, "mujer 30 anoss"
  54 %, "Mujer" 56 %, "señora mexicana" 67 %); solo entran sus clips buenos. Emilio decidió dejarlas.
- Ninguna negativa suena a "Oye Tessia" para Whisper, ni "Oye, Tesla" ni las `<soft>`.

**Conjuntos**: `oye_tessia_r4a` (solo Fish), `oye_tessia_r4b` (Fish + ronda 1 hasta 5,000; test 461 + 500) y
`negativos_r4` (2,538 de Fish + 8,000 de la ronda 2). Dos corridas de cada versión (`_2` es la segunda: en esta ronda
la "b" ya significa "Fish + ronda 1"); ~7 min cada una.

**Evaluación** (`eval-20261218-010331`). "Uso real" = las 16 tomas "sola" que no son en voz baja (03, 08, 13 y 18),
§11.13. Falsos despertares en las 12.8 h.

| Modelo | Umbral | Sola | Petición | Música | Total | Uso real | Trampa | Falsos por 10 h |
|---|---|---|---|---|---|---|---|---|
| r1 | 0.5 | 75 % | 80 % | 65 % | 73 % | 81 % | 0 | 7.8 |
| r2 | 0.5 | 75 % | 90 % | 70 % | 78 % | 81 % | 1 | 10.2 |
| r4a | 0.5 | 75 % | 25 % | 40 % | 47 % | 75 % | 0 | 3.1 |
| r4a_2 | 0.5 | 80 % | 30 % | 50 % | 53 % | 81 % | 0 | 3.9 |
| r4b | 0.5 | 80 % | 35 % | 50 % | 55 % | 88 % | 0 | 7.0 |
| r4b_2 | 0.5 | 85 % | 50 % | 60 % | 65 % | 88 % | 0 | 3.1 |
| **r4b_2** | **0.7** | 85 % | 35 % | 60 % | 60 % | **88 %** | **0** | **0.8** |
| Ensamble r4a + r4a_2 + r4b + r4b_2 | 0.5 | — | — | — | 58 % | 88 % | 0 | 0.8 |
| Ensamble r4b + r4b_2 | 0.7 | — | — | — | 53 % | 88 % | 0 | 0.8 |

- **"Sola" sube por primera vez** (80–85 %; antes 75 % en todas las rondas) y el **uso real llega a 88 % (14/16)**:
  a una toma de la meta (≥ 90 % pide 15/16). Ningún modelo anterior pasó de 81 %.
- **r4b_2 con umbral 0.7 cumple los falsos despertares** (0.8 por 10 h, ≤ 1) sin frases trampa. Es la primera vez que
  un modelo cumple esa meta con la detección de uso real arriba de 81 %.
- **"Petición" se cae** (25–50 % contra 80–90 % de r1 y r2), como con las voces clonadas de la r3. Hipótesis: los clips
  de Fish son "Oye Tessia" aislado con silencio al final, y dicho de corrido con la petición ya no se parece. Mezclar
  con la ronda 1 lo mejora un poco. "Música" también baja (40–60 %).
- **La variación entre corridas sigue grande**: r4b y r4b_2 (mismos datos) difieren 10 puntos en total y 4 falsos
  por 10 h. Con 16 tomas, cada toma vale 6 puntos y 0.8 por 10 h es un solo despertar en 12.8 h: los resultados que
  cumplen están en el borde.

### 11.18 Prueba en vivo de r4b_2 (2026-12-18)

`tessia console` con `oye_tessia_r4b_2` y umbral 0.7 (cambio temporal en `config.py` y `main.py`, sin commit), con
AirPods. **Escucha de Emilio**:

- **"Oye Tessia" sola responde perfecto.**
- **Dicho de corrido con el comando también despierta**, pero el comando llega cortado: se pierde el principio.
- **Falsos despertares**: solo "oye, te decía" **dicho rápido**. Dicho normal lo ignora, igual que "oye, te sirvo",
  "oye, Tesla" y las demás. Emilio lo considera aceptable. En la ronda 1 las tres despertaban (§11.6).

**Por qué se corta el comando** (diagnóstico, sin cambiar código). `WakeWordGate` manda silencio a LiveKit hasta que el
detector avisa, y desde ahí deja pasar el audio. openWakeWord avisa un poco **después** de que termina "Tessia". Medido
con las 20 grabaciones "petición" (fin de "Tessia" según las marcas de tiempo de Whisper contra el primer pedazo con
puntaje ≥ 0.7): de las 8 que detecta, avisa **100–200 ms tarde**, y en 5 la primera palabra del comando ("pon",
"apaga", "para", "cuánto") ya empezó y se pierde. A eso se suma lo que tarda el VAD en reconocer que alguien habla.

## 12. Conclusiones y recomendación

**Decisión (Emilio, 2026-12-18): el wake word de Tessia es "Oye Tessia", con el modelo `oye_tessia_r4b_2` (ronda 4:
voces de Fish Audio + ronda 1) y umbral 0.7.** Sustituye a "hey jarvis".

### Contra los criterios (§7)

| Criterio | Umbral | `oye_tessia_r4b_2` (0.7) | ¿Cumple? |
|---|---|---|---|
| Falsos despertares (§4.3) | ≤ 1 por 10 h | **0.8 por 10 h** (12.8 h) | ✅ |
| Detección sin música | ≥ 90 % | **88 % en uso real** (14/16 tomas "sola" sin voz baja); 85 % "sola", 35 % "petición" | ❌ por una toma (uso real) |
| Detección con música | ≥ 90 % | 60 % | ❌ |
| Frases trampa | ≤ 2 de 50 | 0 de 50 | ✅ |
| Costo en el agente | ≤ 5 ms (p90) | 1.78 ms, igual que "hey jarvis" | ✅ |

**Se acepta sin cumplir la detección.** Para Emilio, lo que más importaba eran los falsos despertares, y ese objetivo
se cumple de sobra: 0.8 por 10 h, ninguna frase trampa y, en vivo (§11.18), solo "oye, te decía" dicho rápido la
despierta. El **88 % en uso real sirve para el día a día**: así la usará (la despierta y luego pide, casi nunca en voz
baja), y en la prueba en vivo "Oye Tessia" respondió perfecto. La música saldrá de la misma bocina que escucha y la
cancelación de eco la quitará, así que el 60 % con música de una bocina aparte pesa menos de lo que parece.
OBJ-02 se reporta como **cumplido en falsos despertares y aceptado con 88 % en detección** (decisión de Emilio).

### Respuestas a las preguntas (§1)

- **¿Voces sintéticas reconocen la voz real de Emilio?** En parte. Con Piper y Kokoro se llegó a 73–78 % y "sola" se
  quedó fija en 75 %. Las voces de Fish Audio (65 voces con acento mexicano o latino) subieron "sola" a 85 % y el uso
  real a 88 %. Ninguna voz sintética reproduce la voz baja (las 4 tomas fallan con todos los modelos).
- **¿"Tessia" sola o "Oye Tessia"?** "Oye Tessia": en la ronda 1 detectó 73 % contra 55 % y tuvo la mitad de falsos
  despertares (7.8 contra 15.7 por 10 h). Como decía la hipótesis, la frase más larga se confunde menos.
- **¿Qué umbral?** 0.7 para `r4b_2`: de 0.5 a 0.7 la detección en uso real no cambia (88 %) y los falsos despertares
  bajan de 3.1 a 0.8 por 10 h. Los puntajes son casi de todo o nada (§11.4).
- **¿Cuánto tarda entrenar?** ~7 min por modelo en la Mac (aumento, features y 50,000 pasos en CPU), muy por debajo de
  los 30–60 min estimados. Lo que más tarda son los datos: ~2 h de llamadas a Fish para 6,500 muestras. El modelo pesa
  205 KB; `salidas/` ocupa ~25 GB (sobre todo los negativos precalculados de openWakeWord).
- **¿Cuesta lo mismo que "hey jarvis"?** Sí: 1.77–1.78 ms por pedazo de 80 ms.

### Lo que se aprendió

- **La variación entre entrenamientos es grande** (§11.12): con los mismos datos, la detección total cambia 10–13
  puntos. Hay que entrenar más de una vez y medir cada modelo; una sola corrida no basta para comparar rondas.
- **Lo que más ayudó fue la variedad de voces reales de TTS comercial** (Fish), no el clonado local (XTTS/F5, peor)
  ni Piper LibriTTS (no pronuncia bien el español).
- **Las negativas "oye, te…" fueron clave** (ronda 2) para los falsos despertares en vivo.
- **Los datos sintéticos aislados ("Oye Tessia." con silencio al final) bajan la detección dicha de corrido** con la
  petición (35 % contra 90 % de la r2).

### Desviaciones del plan

- La ronda 4 usó **Fish Audio** (nube), no previsto en §9: solo salió el texto de las frases, nunca la voz de Emilio,
  con el modelo gratis (`s3-pro-free`, $0). Sus términos permiten uso personal no comercial y prohíben entrenar modelos
  que compitan con Fish; un wake word no compite. **Antes de publicar el modelo** (por ejemplo, en un release del repo)
  hay que revisar esos términos junto con la licencia de los negativos precalculados (§9).
  **Revisión (2026-12-18)**: los negativos de ACAV100M y el conjunto de validación de openWakeWord son **CC BY-NC-SA 4.0**
  (el autor publica sus propios modelos con esa licencia por la misma razón); las voces de Piper son Apache 2.0, Unlicense,
  dominio público, CC0, CC BY 3.0 (sharvard) y CC BY-SA 4.0 (daniela); Kokoro, Apache 2.0; AudioSet y las respuestas al
  impulso del MIT, CC BY 4.0. Los términos de Fish (18 de agosto de 2024) piden uso "internal, personal, non-commercial"
  y no dicen si publicar un modelo entrenado con su audio cuenta como distribuirlo: zona gris de riesgo bajo, porque
  el modelo no contiene ni permite reconstruir ninguna voz. **Decisión de Emilio**: el modelo se sube al repo con licencia
  CC BY-NC-SA 4.0 y atribuciones (`agent/src/tessia/assets/LICENSE-wakeword_tessia.md`; el archivo del modelo se llama `wakeword_tessia.onnx`), separada del Apache 2.0 del código.
- El audio largo fue habla leída pública en vez de podcasts y TV (§11.5): probablemente subestima lo que pasa en casa.

### Pendientes para la integración (fuera del experimento)

1. ✅ **PR de integración** (§10, 2026-12-18): `oye_tessia_r4b_2` y umbral 0.7 en el agente, cómo lo obtiene `tessia-setup` (`models/`
   está fuera de git), tests, y actualizar el SRS (RF-06, RNF-03, OBJ-02), la arquitectura (ADR-18) y `CLAUDE.md`.
2. **El comando dicho de corrido llega cortado** (§11.18): guardar los últimos ~300 ms de audio y mandarlos al
   despertar. Es un cambio del agente: va en su propia rama, con un prototipo para escuchar antes de decidir los ms.
3. Revisar la detección con las voces de la familia en la fase 4 (fuera de alcance, §1).

## Anexo A — Frases trampa

Se leen con naturalidad, como en una plática. No llevan el wake word: **ninguna debería despertar a Tessia**.
Las frases que hablan *de* Tessia ("le pregunté a Tessia") no se incluyen: ahí despertar no sería un error del modelo.

### A.1 Palabras que suenan parecido a "Tessia"

| # | Frase | Parecido |
|---|---|---|
| 1 | Mañana entrego la tesis. | tesis |
| 2 | Teresa ya llegó a la casa. | Teresa |
| 3 | Leticia me marcó en la mañana. | Leticia |
| 4 | ¿Te sirve esta silla? | te sirve |
| 5 | Pásame esa, la de la izquierda. | esa |
| 6 | Vi un Tesla estacionado afuera. | Tesla |
| 7 | Jessica no va a venir hoy. | Jessica |
| 8 | Alicia trajo pastel. | Alicia |
| 9 | Este sí me gusta más. | este sí |
| 10 | Aprieta la tecla de enter. | tecla |
| 11 | La planta necesita agua. | necesita |
| 12 | Está muy tensa la situación. | tensa |
| 13 | Hola, tesoro, ¿cómo te fue? | tesoro |
| 14 | Se cayeron unas tejas del techo. | tejas |
| 15 | Tenía mucho sueño ayer. | tenía |
| 16 | Dice que sí, que mañana viene. | dice sí |
| 17 | Patricia vive en Puebla. | Patricia |
| 18 | Felicia cumple años el sábado. | Felicia |
| 19 | Celia ya se fue a dormir. | Celia |
| 20 | Viajaron a Asia en verano. | Asia |
| 21 | Quiero conocer Venecia. | Venecia |
| 22 | Pásame la taza azul. | taza |
| 23 | Los sábados juega tenis. | tenis |
| 24 | Fue testigo del choque. | testigo |
| 25 | Mi hermana detesta el cilantro. | detesta |
| 26 | Lucía hizo la tarea. | Lucía |
| 27 | Ten, sí te lo presto. | ten, sí |
| 28 | Es tesorera de la escuela. | tesorera |
| 29 | Grecia tiene islas bonitas. | Grecia |
| 30 | Ese sí es el bueno. | ese sí |

### A.2 Con "oye" (para el modelo "Oye Tessia")

| # | Frase | Parecido |
|---|---|---|
| 31 | Oye, Teresa, ¿ya comiste? | oye Teresa |
| 32 | Oye, Leticia, ven tantito. | oye Leticia |
| 33 | Oye, ¿te sirve el cargador? | oye, te sirve |
| 34 | Oye, esa película estuvo buena. | oye, esa |
| 35 | Oye, Jessica, ¿a qué hora sales? | oye Jessica |
| 36 | Oye, tía, ¿quieres café? | oye tía |
| 37 | Oye, este sí está bonito. | oye, este sí |
| 38 | Oye, Alicia, pásame la sal. | oye Alicia |
| 39 | Oye, tesoro, ya llegué. | oye tesoro |
| 40 | Oye, ¿tienes sed? | oye, tienes sed |

### A.3 Otros asistentes

| # | Frase |
|---|---|
| 41 | Alexa, pon música. |
| 42 | Oye Siri, ¿qué hora es? |
| 43 | Ok Google, ¿va a llover? |
| 44 | Hey Jarvis, prende la luz. |

### A.4 Falsos positivos de la v1 y frases comunes

| # | Frase | Origen |
|---|---|---|
| 45 | Te decía que no fueras. | Falso positivo de la v1 ("te decía") |
| 46 | Eso decía mi abuela. | Falso positivo de la v1 ("decía") |
| 47 | ¿Qué estás diciendo? | Frase común |
| 48 | Esta sí es la última vez. | esta sí |
| 49 | Tessa y Sofía fueron al cine. | Tessa |
| 50 | Gracias, sí, ya terminé. | Frase común al final de una plática |

## Historial de cambios

| Fecha | Cambio |
|---|---|
| 2026-12-14 | Plan inicial: dos modelos ("Tessia" y "Oye Tessia"), muestras con Piper y Kokoro, entrenamiento en la Mac, detección solo con la voz de Emilio (AirPods Max), frases trampa y 10 h de audio público procesado sin tiempo real. |
| 2026-12-15 | Rondas 1 y 2: entorno, datos, entrenamiento, grabaciones, audio largo y prueba en vivo. Ninguna cumple; se proponen la ronda 3 (más voces) y la doble verificación. |
| 2026-12-16 | Ronda 3 (voces clonadas), variación entre entrenamientos, prueba chica con Fish Audio y plan de la ronda 4. |
| 2026-12-17 | Ronda 4, paso 1: 50 voces nuevas de Fish; se quedan todas. |
| 2026-12-18 | **Cierre**: se elige "Oye Tessia" con `oye_tessia_r4b_2` (umbral 0.7). Cumple los falsos despertares (0.8 por 10 h); la detección en uso real (88 %) se acepta para el día a día. |
| 2026-12-18 | Prueba en vivo de r4b_2: despierta bien y solo falla con "oye, te decía" rápido; el comando de corrido llega cortado (100–200 ms de retraso del detector). |
| 2026-12-18 | Ronda 4, pasos 2 a 4: datos de Fish, 4 modelos y evaluación. r4b_2 (umbral 0.7): uso real 88 %, 0.8 falsos por 10 h; petición se cae. |
| 2026-12-18 | Revisión de licencias para publicar el modelo: se sube al repo con CC BY-NC-SA 4.0. |
