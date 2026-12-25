# 06 — Roadmap

| Campo | Valor |
|---|---|
| Estado | 📝 Borrador |
| Última actualización | 2026-12-24 |
| Relacionados | [Visión](01-VISION.md) · [SRS](02-SRS.md) · [Arquitectura](03-ARQUITECTURA.md) · [Plan de calidad](04-PLAN-CALIDAD.md) |

Fases de Tessia v2: qué entrega cada una, cuándo se considera terminada y en qué estado va.
Se actualiza al empezar o terminar una fase ([convenciones §5](00-CONVENCIONES.md#5-cuándo-se-actualiza-cada-cosa)).

Fechas acordadas el 2026-12-11 con una dedicación de **≥ 10 h por semana** ([SRS §2](02-SRS.md#2-objetivos-smart)).
**MVP: 2027-01-31.**

## 1. Resumen

| Fase | Objetivo | Fecha | Estado |
|---|---|---|---|
| **0** | Bases: repo, experimento de voz y documentos | 2026-11-25 → 2026-12-12 | ✅ Completado |
| **1** | Agente en consola: conversación, wake word preentrenado, hora y timers | 2026-12-12 (meta: 2026-12-31) | ✅ Completado |
| Exp. 02 | Wake word propio "Tessia" (en paralelo a la fase 1) | 2027-01-15 | ✅ Completado (2026-12-18): "Oye Tessia" (`oye_tessia_r4b_2`), integrado al agente |
| **2** | *(Opcional, fuera del MVP)* Un satélite en un cuarto | 3 semanas después de comprar el hardware | 📝 Planeado (sujeto a compra) |
| **3** | Integraciones: clima, búsqueda, música, calendario, recordatorios y luces | 2027-01-31 | 🚧 En curso (desde 2026-12-19): clima hecho; sigue la búsqueda |
| **4** | Memoria, speaker ID y perfiles de la familia | Después del MVP | 📝 Planeado |
| **5** | App del teléfono y proactividad | Después del MVP | 📝 Planeado |

La fase 2 se numeró antes de volverse opcional; se conserva el número para no romper las referencias del SRS.

```mermaid
gantt
    title Tessia v2 — camino al MVP
    dateFormat YYYY-MM-DD
    axisFormat %d %b
    section Fases
    Fase 0 · Bases                  :done,    f0, 2026-11-25, 2026-12-12
    Fase 1 · Agente en consola      :done,    f1, 2026-12-12, 1d
    Experimento 02 · Wake word      :done,    e2, 2026-12-14, 2026-12-18
    Experimento 03 · TTS Fish       :done,    e3, 2026-12-19, 1d
    Experimento 04 · STT Scribe     :done,    e4, 2026-12-19, 1d
    Fase 3 · Integraciones          :active,  f3, 2026-12-19, 2027-01-31
    section Hitos
    OBJ-01                          :milestone, 2026-12-31, 0d
    OBJ-02                          :milestone, 2027-01-15, 0d
    MVP (OBJ-03, OBJ-04, OBJ-05)    :milestone, 2027-01-31, 0d
```

## 2. Fases

### Fase 0 — Bases ✅

| Campo | Contenido |
|---|---|
| Objetivo | Validar el stack de voz y documentar qué se va a construir y por qué |
| Entregables | Repo v2 con plantilla de PR · [experimento 01](experimentos/01-latencia-voz.md) · convenciones, visión, SRS, arquitectura, plan de calidad y este roadmap |
| Terminado cuando | El stack está medido (~2.0–2.5 s de latencia) y los documentos 00–04 y 06 existen |
| PR | #1, #2 (repo) · #3 (experimento 01) · #4 (convenciones) · #5 (arquitectura) · #6, #7 (visión y SRS) · #8 (plan de calidad y roadmap) |

### Fase 1 — Agente en consola ✅

| Campo | Contenido |
|---|---|
| Objetivo | [OBJ-01](02-SRS.md#2-objetivos-smart): Tessia funciona en la consola de la Mac con wake word preentrenado, conversación, hora y timers |
| Requisitos | RF-01–RF-15, RF-27, RF-40, RF-41 · RNF-05–RNF-07, RNF-10–RNF-12 |
| Entregables | `agent/` con uv ([estructura propuesta](03-ARQUITECTURA.md#43-estructura-del-agente-propuesta)) · wake word preentrenado ("hey jarvis") · herramientas de hora y timers · filtro de transcripciones · aviso sin internet · registro de métricas por turno ([plan de calidad §7](04-PLAN-CALIDAD.md#7-métricas)) · tests y hooks de pre-commit · `05-SETUP.md` · `.env.example` en la raíz |
| Terminado cuando | Todos los Must de la fase pasan su verificación ([plan de calidad §6](04-PLAN-CALIDAD.md#6-verificación-por-requisito)) y el guion de voz está en el PR de cierre |
| Entrega | 3 PR: #9 base y conversación · #10 hora y timers · #11 wake word, ventana de seguimiento, sonidos de estado, aviso sin internet y frases grabadas |
| Resultado | Funciona de punta a punta en la consola; Emilio hizo la prueba manual del guion en cada PR. Se agregaron, a partir de esas pruebas, frases equivalentes y el "por cierto" de los avisos (RF-15), la despedida (RF-40) y la bienvenida (RF-41), todas grabadas. 187 tests; cobertura de `tessia/tools/` 98 % |
| Mediciones | Del [plan de calidad §6](04-PLAN-CALIDAD.md#6-verificación-por-requisito), 2026-12-14, consola con AirPods: **RF-03** ✅ el wake word la calla a media respuesta y toser, estornudar o hablar sin wake word no la cortan ([ADR-20](03-ARQUITECTURA.md#adr-20--solo-el-wake-word-interrumpe)). **RF-04** ✅ sin acciones equivocadas; con los AirPods algunos susurros se entendieron bien y se ejecutaron, lo cual es correcto (criterio aclarado en el SRS). **RF-06** ✅ 10 min de plática sin wake word: no se despertó. **RF-07** ✅ sonido de despertar 13–99 ms después de la detección (4 mediciones; meta ≤ 300 ms). Resultados reportados por Emilio, salvo RF-07, que sale de las métricas |
| Revisado | **Latencia del STT (2026-12-14): no hay regresión.** Los ~1.25 s eran el `transcription_delay` de LiveKit, que se mide desde la última palabra e incluye los 0.55 s de silencio del VAD: 1.25 − 0.55 ≈ 0.70 s de Whisper, igual que en la etapa A del experimento 01. El fin de turno + STT (mediana 1,311 ms) también coincide con la etapa B (1,275–1,408 ms). Para no volver a confundirlos, las métricas separan `transcript_ms` y `stt_request_ms` ([plan de calidad §7](04-PLAN-CALIDAD.md#7-métricas)) |
| Hallazgo | En 3 de 74 turnos del 2026-12-12 el LLM usó los 400 tokens de `max_tokens` sin generar texto y Tessia no contestó: el thinking cuenta dentro de `max_tokens` y se los acabó. **Resuelto** (2026-12-14): `max_tokens` a 2,048 y respuesta de respaldo ([ADR-06](03-ARQUITECTURA.md#adr-06--llm-claude-haiku-55)) |
| Hallazgo | Confirmado con 6 turnos el 2026-12-14: Whisper solo tarda 698 ms (mediana). El cuello de botella real es el **TTFT del LLM: ~1.4 s** (≈ 0.5 s en el experimento 01), que deja el total en ~4 s. Con las métricas: los turnos con mucho thinking (≥ 100 tokens) tardan ~1.85 s y los de poco ~1.05 s; además la caché de prompts estaba apagada con prompts de 2,000–4,000 tokens. Se activó la caché y se agregó `LLM_THINKING`. Medido el 2026-12-14 (17 turnos por ronda): con thinking y caché, TTFT 1,507 ms; sin thinking ni caché, 1,221 ms. La caché acierta (~95 % de la entrada) pero no cambia la latencia con prompts de este tamaño; solo baja el costo. Emilio prefirió las respuestas con thinking: se quedan `adaptive` y caché activada. Un turno con Whisper en 1,991 ms justo después de una interrupción (¿Kokoro sintetizando a la vez?); un solo caso |

### Experimento 02 — Wake word "Tessia"

| Campo | Contenido |
|---|---|
| Objetivo | [OBJ-02](02-SRS.md#2-objetivos-smart) / RNF-03: ≥ 90 % de detección y ≤ 1 falso despertar por cada 10 h |
| Entregables | [`docs/experimentos/02-wake-word-tessia.md`](experimentos/02-wake-word-tessia.md) (plan escrito el 2026-12-14) · modelos de openWakeWord "Tessia" y "Oye Tessia" (respaldo) entrenados con muestras sintéticas de Piper y Kokoro |
| Terminado cuando | Cumple las métricas, o se documenta por qué no y qué sigue. Si cumple, sustituye al preentrenado en el agente |

### Experimento 03 — Fish Audio como TTS

| Campo | Contenido |
|---|---|
| Objetivo | Medir la latencia de Fish Audio (modelo gratuito) contra ElevenLabs y Kokoro |
| Entregables | [`docs/experimentos/03-tts-fish.md`](experimentos/03-tts-fish.md) · proveedor `fish` en la rama `experiment/fishTts` (no se integra) |
| Resultado | Descartado (2026-12-19): primer audio ~1,060 ms (p50) contra ~240 ms de ElevenLabs, con picos de 2.5 s |

### Experimento 04 — Scribe como STT

| Campo | Contenido |
|---|---|
| Objetivo | Primera impresión en vivo de ElevenLabs Scribe (`scribe_v3_live`) contra mlx-whisper |
| Entregables | [`docs/experimentos/04-stt-scribe.md`](experimentos/04-stt-scribe.md) · proveedor `scribe`, integrado a `develop` como opción (`STT_PROVIDER=scribe`) |
| Resultado | 2026-12-19: el turno baja ~0.9 s (p50) y entendió bien; queda como STT para la Pi. En la Mac sigue mlx-whisper. Sin mandar el silencio del wake word, dormida no cobra. Banco y keyterms, pendientes |

### Fase 2 — Satélite *(opcional, fuera del MVP)*

| Campo | Contenido |
|---|---|
| Objetivo | OBJ-09: un satélite en un cuarto, conectado al mismo cerebro |
| Requisitos | RF-24–RF-26 (Could) |
| Condición | Comprar el hardware (**por definir**; recomendado: Raspberry Pi con micrófono con cancelación de eco) |

### Fase 3 — Integraciones

| Campo | Contenido |
|---|---|
| Objetivo | OBJ-04 (y OBJ-06 si se compra el foco) |
| Requisitos | RF-16–RF-23, RF-39 · RNF-02 |
| Orden propuesto | 1. Clima ([diseño](03-ARQUITECTURA.md#44-clima-rf-16), 2026-12-19) y búsqueda (herramientas internas, las más simples) · 2. Calendario (servidor MCP con CalDAV) · 3. Agente de la Mac: Apple Music, Recordatorios y RF-39 · 4. Foco Matter, si ya se compró |
| Terminado cuando | Todos los Must de la fase pasan su verificación |

### Cierre del MVP — 2027-01-31

OBJ-03 (latencia en 50 turnos), OBJ-04 (integraciones) y OBJ-05 (50 peticiones con ≥ 3 personas),
verificados según el [plan de calidad §6](04-PLAN-CALIDAD.md#cierre-del-mvp-obj-03-obj-05).

### Fases 4 y 5 — Después del MVP

Se detallan al llegar. Fase 4: RF-28–RF-30 (memoria, speaker ID, permisos por persona).
Fase 5: RF-31 y RF-32 (detalle al teléfono, brief matutino, avisos y rutinas).

## 3. En pausa

Sin número hasta que se hagan ([convenciones §2](00-CONVENCIONES.md#2-nombres-de-archivo)):

| Experimento por definir | Se retoma cuando |
|---|---|
| Scribe a fondo: más turnos, keyterms, WER y créditos por minuto ([experimento 04 §12](experimentos/04-stt-scribe.md)) | Se decida el servidor 24/7 |
| Agente en una Raspberry Pi | Se decida comprar el servidor |

## 4. Riesgos del calendario

| Riesgo | Mitigación |
|---|---|
| La fase 1 cae en vacaciones de fin de año (2026-12-13 → 2026-12-31) | Las piezas de voz ya están validadas en el experimento 01; el trabajo nuevo es la estructura del agente y los timers |
| La fase 3 tiene 6 integraciones en un mes | Orden de menor a mayor riesgo; el foco depende de una compra y no bloquea el MVP |
| El experimento 02 no alcanza las métricas | El MVP puede cerrar con el wake word preentrenado; OBJ-02 se reporta como no cumplido con su análisis |

## 5. Historial de cambios

| Fecha | Cambio |
|---|---|
| 2026-12-12 | Primera versión (borrador). |
| 2026-12-12 | Fase 1 completada (PR #9–#11), con mediciones formales pendientes; RF-40 y RF-41 agregados en las pruebas manuales. |
| 2026-12-14 | Mediciones formales de la fase 1 (RF-03, RF-04, RF-06, RF-07): fase 1 cerrada sin pendientes. |
| 2026-12-14 | Latencia del STT revisada (no hay regresión); hallazgo de respuestas vacías del LLM. |
| 2026-12-14 | Plan del experimento 02: se entrenan "Tessia" y "Oye Tessia"; detección medida solo con la voz de Emilio. |
| 2026-12-15 | Experimento 02 en curso: rondas 1 y 2 entrenadas y medidas; ninguna cumple OBJ-02. |
| 2026-12-18 | Experimento 02 cerrado: "Oye Tessia" (`oye_tessia_r4b_2`, umbral 0.7); cumple los falsos despertares y la detección en uso real (88 %) se acepta. Falta integrarlo al agente. |
| 2026-12-18 | "Oye Tessia" integrado al agente; el modelo vive en el repo con licencia CC BY-NC-SA 4.0. |
| 2026-12-19 | Experimento 03 (Fish Audio como TTS) cerrado: se descarta; ElevenLabs sigue como voz principal. |
| 2026-12-19 | Experimento 04 (Scribe en vivo) cerrado: el turno baja ~0.9 s con Scribe; queda para el servidor en la Pi. Sin mandar el silencio, dormida no cobra. |
| 2026-12-19 | Empieza la fase 3, adelantada: diseño del clima. El código de Scribe se integró a `develop` como opción. |
| 2026-12-24 | Clima (RF-16) programado y probado en vivo. |
