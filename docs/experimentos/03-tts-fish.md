# Experimento 03 — Fish Audio como TTS (spike)

| Campo | Valor |
|---|---|
| Estado | ✅ Completado (2026-12-19): **se descarta**. ElevenLabs v4 Turbo sigue como voz principal |
| Rama | `experiment/fishTts` (código, no se integra) · `docs/experimento03FishTts` (este documento) |
| Código | Proveedor `fish` en `agent/` dentro de la rama `experiment/fishTts`; scripts de medición desechables, no guardados |
| Equipo de pruebas | MacBook Pro M3 Pro, 18 GB, macOS — Python 3.11 — LiveKit Agents 1.9.6 — micrófono: AirPods |
| Fecha de inicio | 2026-12-19 · cierre: 2026-12-19 |

> **Nota de método.** Fue una prueba rápida pedida en el momento: el plan no se escribió antes del código, como pide
> [convenciones §6](../00-CONVENCIONES.md#6-experimentos). Este documento se escribe al cerrar, con lo que se hizo y se midió.

## 1. Objetivo

Medir cuánto tarda **Fish Audio** en empezar a hablar dentro del agente, comparado con ElevenLabs v4 Turbo (la voz
elegida en el [experimento 01](01-latencia-voz.md)) y con Kokoro (la voz local por defecto). Fish tiene un modelo
gratuito (`s3-pro-free`) y una biblioteca grande de voces en español, así que podría bajar el costo de la voz, que es
~85 % del costo de Tessia.

### Preguntas que debe responder

- ¿Cuánto tarda el primer audio de Fish dentro del agente, contra ElevenLabs y Kokoro?
- ¿El modo de latencia `low` de Fish ayuda?
- ¿Hay una voz en español que se parezca a la de ElevenLabs?
- ¿El STT de Fish (en la nube) conviene para bajar el tiempo de Whisper?

### Fuera de alcance

- Los modelos de pago de Fish (`s3-pro`): solo se usó el modelo gratuito.
- Una evaluación formal de calidad de voz: las voces se eligieron escuchándolas.
- Clonar la voz de ElevenLabs en Fish: se descartó desde el inicio. La voz `EXAVITQu4vr4xnSDxMaL` es de una actriz real
  que dio permiso a ElevenLabs, no a Fish, y los términos de ambos servicios exigen derechos sobre la voz que se clona.

## 2. Hipótesis

Por el websocket y la síntesis frase por frase, Fish tardaría algo más que ElevenLabs (~240 ms) pero menos que Kokoro
(~510 ms en el agente). No se fijó un número antes de medir.

## 3. Candidatos

| Opción | Tipo | Notas |
|---|---|---|
| Fish Audio `s3-pro-free` | Nube | Gratis con uso justo; el encabezado `model: s3-pro-free` es obligatorio (sin él la API usa `s3-pro`, de pago, y responde 402). Plan gratuito: uso "interno, personal y no comercial" |
| ElevenLabs v4 Turbo | Nube (referencia) | Voz principal desde el experimento 01; $0.04 USD por 1,000 caracteres |
| Kokoro `ef_dora` | Local (referencia) | Voz por defecto del agente; $0 |

**Integración**: plugin `livekit-plugins-fishaudio` 1.9.6 (websocket `/v1/tts/live`). Exige LiveKit Agents 1.9.6,
así que la rama subió `livekit-*` de 1.9.2 a 1.9.6 (el SDK `anthropic` se quedó en 1.17.0) y agregó
`livekit-plugins-openai`, `msgpack` y `pillow` como dependencias. Los 221 tests pasaron con la versión nueva.

## 4. Datos de prueba

- **Frase fija** (86 caracteres): "¡Claro! Son las ocho y media de la noche. ¿Quieres que te ponga un timer para la cena?"
- **Frases grabadas** del agente (bienvenidas y despedidas en `data/sounds/`, voz de ElevenLabs) para comparar el tono.
- **Conversación real** en la consola: 7 turnos con Fish (hora, timers, alarma, despedida).

## 5. Métricas

| Métrica | Definición |
|---|---|
| Primer audio (TTFB) | Desde que se manda el texto hasta el primer fragmento de audio. En el agente es `tts_ttfb_ms` ([plan de calidad §7](../04-PLAN-CALIDAD.md#7-métricas)) |
| Total del turno | `total_ms`: desde que el usuario termina de hablar hasta que Tessia empieza a hablar |
| Tono | Mediana de la frecuencia fundamental (autocorrelación sobre tramos con voz), en Hz |

Con pocos turnos se reporta mediana, mínimo y máximo en lugar de p90.

## 6. Procedimiento

1. **Voces**: búsqueda en la biblioteca de Fish (voces en español, femeninas) y muestras por HTTP (`/v1/tts`).
2. **Tono**: se midió el tono de 45 voces femeninas con sus ejemplos públicos, para encontrar las cercanas a
   ElevenLabs. Se dejaron fuera las que imitan a personas o personajes reales.
3. **Proveedor `fish`** en el agente (`TTS_PROVIDER=fish`, `FISH_API_KEY`, `FISH_VOICE_ID`), con Kokoro de respaldo
   si Fish falla, igual que ElevenLabs.
4. **Prueba en vivo** con la voz elegida a su velocidad de fábrica y latencia `balanced` (por defecto).
5. **`balanced` contra `low`** por websocket con el plugin de LiveKit, fuera del agente: 8 intentos por modo,
   alternando los modos (4 corridas de 2 intentos cada una).

## 7. Criterios de éxito

| Criterio | Umbral |
|---|---|
| Primer audio en el agente | Parecido a ElevenLabs (≤ ~300 ms, p50) |
| Estabilidad | Sin picos que se noten en la conversación |
| Costo | $0 o menor que ElevenLabs |

Si no los cumple, ElevenLabs sigue como voz principal.

## 8. Organización del código

```
rama experiment/fishTts (no se integra a develop)
├── agent/pyproject.toml, uv.lock          # LiveKit 1.9.6 + livekit-plugins-fishaudio
├── agent/src/tessia/config.py             # TTS_PROVIDER=fish, FISH_API_KEY, FISH_VOICE_ID, TTS_MODEL_FISH
├── agent/src/tessia/providers/__init__.py # fishaudio.TTS con Kokoro de respaldo, latency_mode="low"
└── agent/tests/test_config.py             # 2 tests del proveedor fish
```

## 9. Privacidad y costos

- **Datos que salen**: solo el texto de las respuestas de Tessia hacia Fish (igual que con ElevenLabs). El audio del
  micrófono no salió de la Mac: el STT siguió siendo mlx-whisper.
- **Costo de las pruebas**: $0. Todas las llamadas usaron `s3-pro-free` (~35 llamadas de muestras y mediciones más
  los 7 turnos en vivo).

## 10. Qué pasa con el experimento al terminar

- Este documento queda como registro de la decisión.
- La rama `experiment/fishTts` se conserva sin integrar: el proveedor funciona, pero agregaría dependencias y código
  que nadie usaría. Si algún día se quiere probar el modelo de pago de Fish, se parte de ahí.

## 11. Resultados

### 11.1 Voces (2026-12-19)

Muestras por HTTP con la frase fija, latencia `balanced`. Un intento por voz.

| Voz (Fish) | Primer audio | Tono del ejemplo |
|---|---|---|
| Mauro | 501 ms | ~304 Hz |
| Nagi | 643 ms | ~148 Hz |
| Mujer | 645 ms | ~229 Hz |
| Chica | 684 ms | ~273 Hz |
| Verity | 1,092 ms | ~291 Hz |
| **Asistente Robótica** (`462c8b8aef0543d7b2fba8af5fc9e9fb`) | 457–536 ms | ~195 Hz |

Comparación de tono con las mismas frases:

| Frase | Asistente Robótica | ElevenLabs | Duración (Fish / ElevenLabs) |
|---|---|---|---|
| "Aquí estoy, ¿en qué te ayudo?" | 220 Hz | 250 Hz | 1.8 s / 2.1 s |
| "Va, aquí ando si me necesitas." | 167 Hz | 208 Hz | 2.2 s / 2.5 s |

Observaciones:

- Asistente Robótica suena ~3–4 semitonos más grave y ~10–15 % más rápida que la voz de ElevenLabs.
- Con `speed` 0.9 la duración se iguala; el tono no cambia. Otras voces con tono de 214–235 Hz (Colombiana IA,
  Mujer profesional, Venezolana, Mujer real) dieron el primer audio en 500–820 ms.
- Emilio eligió **Asistente Robótica a su velocidad de fábrica** para la prueba en vivo.

### 11.2 Prueba en vivo en el agente (2026-12-19)

Métricas de `data/metrics/`. Para ElevenLabs y Kokoro se usan los turnos registrados del 2026-12-12 al 2026-12-18.

| | ElevenLabs | **Fish (`balanced`)** | Kokoro |
|---|---|---|---|
| Turnos (con dato de voz) | 4 (2) | 7 (6) | 180 (131) |
| **Primer audio** p50 | **238 ms** (152–323) | **1,064 ms** (694–2,492) | 513 ms |
| **Total del turno** p50 | 3,614 ms | **4,209 ms** (3,636–4,833) | 3,633 ms |
| LLM, primera palabra p50 | 1,224 ms | 1,318 ms | 1,256 ms |
| STT (mlx-whisper) p50 | — | 697 ms | 683 ms |

Observaciones:

- Fin de turno, STT y LLM quedaron igual; la diferencia de ~0.6 s en el total viene solo de la voz.
- De ElevenLabs hay solo 2 mediciones de voz en el agente, pero coinciden con los 240 ms del experimento 01 (§11.2).
- Un turno tardó 2.5 s en dar el primer audio. Las respuestas que a veces arrancan en 0.7 s y a veces en 2.5 s se
  notan más que una espera fija.

### 11.3 `balanced` contra `low` (2026-12-19)

Websocket con el plugin de LiveKit, frase fija, 8 intentos por modo alternados.

| Modo | Primer audio p50 | Rango |
|---|---|---|
| `balanced` | 1,614 ms | 531–1,992 ms |
| `low` | 1,490 ms | 632–1,832 ms |

Observaciones:

- La diferencia (~120 ms) es menor que la variación de un mismo modo entre intentos.
- Fish estuvo más lento en esta corrida que una hora antes (580 ms en una prueba directa, ~1,060 ms en vivo):
  el modelo gratuito parece depender de la carga de sus servidores.

### 11.4 STT de Fish (2026-12-19, sin probar)

Se revisó el precio antes de conectarlo y se decidió **no probarlo**.

| Concepto | Valor |
|---|---|
| Modelo | `transcribe-stream-2` (websocket `/v1/asr/realtime`, transcribe mientras se habla) |
| Precio | $0.12 USD por hora de sesión hasta 2026-12-31 (promoción); **$0.26 USD por hora** desde 2027-01-01 ([fuente](https://docs.fish.audio/developer-guide/models-pricing/pricing-and-rate-limits), consultado 2026-12-19) |
| Cómo cobra | Todo el tiempo que la conexión está abierta, **incluido el silencio** |

Tessia mantiene el STT abierto y le manda silencio mientras duerme ([ADR-18](../03-ARQUITECTURA.md)). Con Fish eso
costaría ~$62 USD al mes con 8 h diarias y ~$187 USD al mes 24/7 (precio de 2027), contra ~$6 USD al mes estimados para
todo el proyecto. Usarlo exigiría abrir el STT solo al despertar, que es un cambio de arquitectura.

## 12. Conclusiones y recomendación

- **Veredicto: Fish (modelo gratuito) se descarta como voz de Tessia.** ElevenLabs v4 Turbo sigue como principal y
  Kokoro como voz local por defecto.
- **Respuestas a §1**:
  - Primer audio en el agente: ~1,060 ms (p50), ~4 veces ElevenLabs y ~2 veces Kokoro.
  - `low` no mejora de forma medible (~120 ms, dentro del ruido).
  - "Asistente Robótica" gustó, pero suena más grave que la voz de ElevenLabs; no se encontró una igual sin clonar.
  - El STT de Fish cobra por tiempo conectado y no conviene con la arquitectura actual.
- **Criterios de éxito**:
  - ❌ Primer audio parecido a ElevenLabs (1,064 ms contra ≤ ~300 ms).
  - ❌ Estabilidad (de 531 a 2,492 ms).
  - ✅ Costo ($0 con el modelo gratuito, para uso personal).
- **Alternativas descartadas**: clonar la voz de ElevenLabs (consentimiento y términos de uso), subir el tono de Fish
  en el agente (agrega latencia y suena artificial) y el STT de Fish (costo por tiempo conectado).
- **Impacto**: ninguno en la arquitectura; el stack de `CLAUDE.md` no cambia.
- **Pendiente, si se retoma**: medir el modelo de pago de Fish (`s3-pro`) desde la rama `experiment/fishTts`,
  revisando antes su precio.
