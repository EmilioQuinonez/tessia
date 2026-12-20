# Experimento 04 — ElevenLabs Scribe como STT en tiempo real (spike)

| Campo | Valor |
|---|---|
| Estado | ✅ Completado (2026-12-19): **con Scribe el turno baja ~0.9 s (p50) y entendió bien**; queda como STT para el servidor en la Pi. En la Mac sigue mlx-whisper. **Sin mandar el silencio del wake word, dormida no cobra** (§11.4) |
| Rama | `docs/experimento04Scribe` (documento y código; el código viene de `experiment/scribeStt`) |
| Código | Proveedor `scribe` en `agent/`, **integrado a `develop`** como opción (`STT_PROVIDER=scribe`; por defecto sigue `whisper`) |
| Equipo de pruebas | MacBook Pro M3 Pro, 18 GB, macOS — Python 3.11 — LiveKit Agents 1.9.2 — micrófono: AirPods Pro |
| Fecha de inicio | 2026-12-19 (plan) · cierre: 2026-12-19 |

## 1. Objetivo

Una **primera impresión en vivo** de ElevenLabs Scribe en tiempo real como STT de Tessia: cuánto delay quita
contra mlx-whisper y si entiende bien los comandos. Scribe transcribe mientras el usuario habla, así que el texto
podría estar listo casi al terminar el turno, en lugar de los ~700 ms que tarda Whisper después.
Es el STT previsto si el servidor 24/7 es una Raspberry Pi ([experimento 01 §12](01-latencia-voz.md)).

### Preguntas que debe responder

- ¿Cuánto baja el tiempo total del turno en el agente?
- ¿Entiende bien los comandos y el nombre "Tessia"?

### Fuera de alcance

Se dejan para cuando se decida el servidor 24/7 (decisión de Emilio, 2026-12-19: por ahora solo la prueba en vivo):

- **Banco con grabaciones** (WER con las 24 grabaciones del experimento 01, varias corridas y variantes).
- **Costo con Tessia dormida**: ya se sabe que ElevenLabs cobra el silencio (§9). Probar estrategias para no pagarlo
  (no mandar audio dormida, conectar al despertar) solo tiene sentido si se decide adoptar Scribe.
  *Al final sí se probó la primera, a petición de Emilio (§11.4).*
- **`scribe_v2_realtime`, keyterms y `turn_prediction`**: se prueba solo un modelo con la detección de turnos de siempre.
- **El agente en la Raspberry Pi** y **otras voces de la familia**.

## 2. Hipótesis

El texto llega casi al terminar el turno y el total del turno baja **~0.4–0.5 s** (de ~3.6 s a ~3.1–3.2 s, p50).

## 3. Candidatos

Precios de [ElevenLabs API](https://elevenlabs.io/pricing/api) y
[documentación de Speech to Text](https://elevenlabs.io/docs/capabilities/speech-to-text), consultados el 2026-12-19.

| Opción | Tipo | Notas |
|---|---|---|
| **`scribe_v3_live`** | Nube | El más nuevo (2026-11-09); $0.22 USD por hora de audio, cobrado por segundo; 90+ idiomas |
| mlx-whisper large-v3-turbo + prompt (referencia) | Local | $0; los turnos ya guardados en `data/metrics/` |

**Integración**: el plugin `livekit-plugins-elevenlabs` 1.9.2, que ya está en el agente, soporta `scribe_v3_live`.
No hace falta actualizar LiveKit.

## 4. Datos de prueba

Conversación real en la consola con el guion de la fase 1: hora, timers, alarma y despedida, ~15 turnos.

## 5. Métricas

Las del agente ([plan de calidad §7](../04-PLAN-CALIDAD.md#7-métricas)): `eou_ms`, `transcript_ms` y `total_ms`
(mediana, mínimo y máximo), más los errores de transcripción que se noten en la conversación.

## 6. Procedimiento

1. Proveedor `STT_PROVIDER=scribe` en la rama `experiment/scribeStt` (con mlx-whisper como opción por defecto).
2. Leer el uso de la cuenta de ElevenLabs antes y después, para confirmar el costo real.
3. Prueba en vivo de ~10–15 minutos.
4. Comparar contra los turnos de mlx-whisper y escribir resultados aquí.

## 7. Criterios de éxito

| Criterio | Umbral |
|---|---|
| Total del turno | ≥ 400 ms menos que con mlx-whisper (p50) |
| Transcripción | Sin errores que cambien lo que se pidió; "Tessia" bien escrito |

Si cumple, el experimento completo (banco y costo dormida) se retoma al decidir el servidor 24/7.
Si no, mlx-whisper se queda y el servidor en la Pi necesita otro STT.

## 8. Organización del código

```
se integra a develop como opción (por defecto sigue mlx-whisper)
├── agent/src/tessia/config.py             # STT_PROVIDER=scribe
├── agent/src/tessia/providers/__init__.py # Scribe con scribe_v3_live
├── agent/src/tessia/providers/scribe_stt.py # no le manda el silencio del wake word (§11.4)
├── agent/tests/test_config.py
└── agent/tests/test_scribe_stt.py
```

## 9. Privacidad y costos

- **Datos que salen**: por primera vez, **la voz de Emilio sale de la Mac** hacia ElevenLabs, solo con Tessia despierta.
  Dormida, el filtro del wake word manda silencio ([ADR-18](../03-ARQUITECTURA.md)).
- **Cómo cobra**: cada segundo de audio enviado, **incluido el silencio**. Con el filtro actual, Tessia dormida pagaría
  igual que despierta: ~$53 USD al mes con 8 h diarias, ~$160 USD al mes 24/7 (solo hablando, ~10 min al día,
  serían ~$1.10 USD al mes).
- **Costo de la prueba**: ~15 min de sesión ≈ **$0.06 USD**. El plan Free incluye horas de STT en tiempo real
  (la página dice 2.5 h en un lado y 4 h 30 min en otro), así que se espera **$0**. Tope: **$0.25 USD**.
- No se encontró si el STT descuenta caracteres de la voz; se revisa con el uso de la cuenta (§6).
  *Resultado: sí, el STT gasta de los mismos créditos que la voz (§11.4).*

## 10. Qué pasa con el experimento al terminar

- Este documento se queda como registro.
- La rama `experiment/scribeStt` se conserva sin integrar, como la de Fish. Si Scribe se adopta después, el proveedor
  se reescribe en `agent/` con tests en una rama `feature/…`.
- *Cambio al cerrar (decisión de Emilio, 2026-12-19)*: el código sí se integra a `develop`, porque ya está en `agent/`
  con tests, no cambia nada si no se elige (`STT_PROVIDER=whisper` por defecto) y deja a Scribe listo para la Pi.

## 11. Resultados

### 11.1 Conexión con grabaciones (2026-12-19)

Antes de la prueba en vivo se mandaron 4 peticiones del experimento 02 (`recordings/exp02/*/peticion/`) por el
websocket con el plugin de LiveKit, en pedazos de 50 ms y en tiempo real, con commit al terminar el audio.

| Se dijo | Scribe escribió | Texto final después del audio |
|---|---|---|
| "Tessia, ¿qué hora es?" | "**Grecia**, ¿qué hora es?" | 97 ms |
| "Tessia, pon un timer de cinco minutos" | "**Te decía**, pon un timer de cinco minutos." | 88 ms |
| "Tessia, ¿cómo va a estar el clima?" | "**Eh, ya**, ¿cómo va a estar el clima?" | 95 ms |
| "Oye Tessia, ¿qué hora es?" | "Oye, **Tania**, ¿qué hora es?" | 87 ms |

Observaciones:

- El primer intento falló con `auth_error`: la API key no tenía el permiso de Speech to Text. Emilio lo activó en el
  panel de ElevenLabs. La key tampoco tiene `user_read`, así que no se pudo leer el uso de la cuenta (§6, paso 2).
- El texto final llega en ~90 ms (Whisper: 716 ms en el experimento 01). Los comandos salen bien; **el nombre "Tessia"
  sale mal las 4 veces**. Whisper lo escribe bien por el prompt de vocabulario; en Scribe el equivalente son los
  keyterms (+$0.05 USD/h), que no se probaron.

### 11.2 Prueba en vivo en el agente (2026-12-19)

5 turnos con `STT_PROVIDER=scribe` y Kokoro como voz (4 con respuesta hablada; el quinto fue la despedida).
Referencia: los 180 turnos de mlx-whisper con Kokoro del 2026-12-12 al 2026-12-18 en `data/metrics/`.

| Métrica (p50) | mlx-whisper | **Scribe** | Diferencia |
|---|---|---|---|
| Fin de turno (`eou_ms`) | 1,321 ms | **718 ms** (653–758) | **−603 ms** |
| Texto listo desde la última palabra (`transcript_ms`) | 1,262 ms | **653 ms** (556–674) | **−609 ms** |
| LLM, primera palabra | 1,265 ms | 1,345 ms (551–1,798) | ≈ |
| Voz, primer audio | 515 ms | 551 ms | ≈ |
| **Total del turno** | 3,633 ms | **3,484 ms** (2,497–4,999) | −149 ms |

Observaciones:

- `transcript_ms` incluye los 0.55 s de silencio del VAD: Scribe entrega el texto ~100 ms después, igual que en §11.1.
- La ganancia de ~600 ms no se ve en el total porque el LLM varió de 0.55 a 1.8 s y 3 de los turnos usaron herramientas
  (una segunda vuelta al LLM). Con 4 turnos completos esa variación la tapa. Como nada más cambió, la ganancia
  esperada en el total es **~600 ms**, pero es una deducción, no una medición.
- Emilio reporta que **entendió bien todos los comandos**.
- No se pudo confirmar el costo con el uso de la cuenta (falta `user_read`); por la duración de la sesión, menos de $0.06 USD.

### 11.3 Segunda ronda en vivo, con Kokoro y con ElevenLabs (2026-12-19)

Emilio pidió seguir probando antes de cerrar: 3 turnos más con Kokoro y 7 con ElevenLabs v4 Turbo como voz.
Se suman a los de §11.2. Turnos con respuesta hablada (el total no existe en las despedidas).

| Combinación (p50) | Turnos | Fin de turno | LLM, primera palabra | Voz, primer audio | **Total** |
|---|---|---|---|---|---|
| mlx-whisper + Kokoro (referencia) | 131 | 1,321 ms | 1,265 ms | 515 ms | **3,633 ms** |
| mlx-whisper + ElevenLabs (2026-12-12) | 3 | 1,284 ms | 1,224 ms | 238 ms | 3,614 ms |
| **Scribe + Kokoro** | 7 | 724 ms (653–760) | 1,356 ms | 543 ms | **2,698 ms** (1,698–4,999) |
| **Scribe + ElevenLabs** | 6 | 763 ms (750–784) | 1,253 ms | **162 ms** (153–191) | **2,498 ms** (1,604–5,708) |

Observaciones:

- Con 13 turnos completos, la ganancia sí se ve en el total: **−935 ms** con Kokoro y **−1,135 ms** con ElevenLabs.
- El fin de turno con Scribe es muy estable (653–784 ms); el LLM sigue siendo lo más variable (de 432 ms a 4.1 s en un
  turno con herramienta).
- ElevenLabs dio el primer audio en 162 ms, menos que los 240 ms del experimento 01.
- Límites: los turnos de Whisper son de otros días y con otras preguntas, y de Whisper + ElevenLabs solo hay 3.
- Gasto de la ronda: ~717 caracteres de ElevenLabs (de los 20,000 al mes del plan Free) y unos minutos de Scribe.

### 11.4 Que el silencio no cueste (2026-12-19)

**Idea.** Scribe cobra por audio enviado, no por tiempo conectado. Mientras Tessia duerme, piensa o habla,
`WakeWordGate` entrega silencio digital (puros ceros) para que los temporizadores de LiveKit sigan corriendo
([ADR-18](../03-ARQUITECTURA.md)). Una capa delgada sobre el STT de ElevenLabs (`SilenceSkippingScribeSTT`) **no le manda
a Scribe los frames que son puros ceros**. El VAD de LiveKit los sigue recibiendo, así que los turnos no cambian.
Un micrófono real nunca da ceros exactos, así que la voz no se pierde. La conexión no se cae: el plugin manda cada
10 s un mensaje sin audio para mantenerla viva. Cada minuto se registra en el log cuánto se envió y cuánto se omitió.

**Medición.** Con el permiso **User → Read** en la API key, `/v1/usage/character-stats` da el gasto del día por producto
(`STT` y `TTS`, en créditos). Se leyó antes y después de cada prueba.

| Prueba | Duración | Audio enviado | Créditos de STT |
|---|---|---|---|
| Tessia dormida, sin hablarle (micrófono de la Mac) | 23 min | 0 s (1,380 s omitidos) | **0** (385 → 385) |
| Emilio en vivo con AirPods, Scribe + Kokoro | 8 turnos | solo con Tessia despierta | **22** (385 → 407) |

Observaciones:

- **Dormida no cobra nada**, ni con la conexión abierta: en 23 minutos la sesión con Scribe se abrió una sola vez y
  nunca se reconectó. El uso se volvió a leer 4 minutos después de apagarla y siguió igual.
- **El inicio del comando no se pierde**: Emilio probó comandos después de que Tessia estuvo dormida (hora, timer,
  apagar la alarma, preguntas) y los entendió completos.
- Los tiempos no cambian: fin de turno 752 ms y total **2,695 ms** (p50, 8 turnos, 1,698–4,597), parecido a §11.3.
- **El STT gasta de los mismos créditos que la voz**: el total del mes subió lo mismo que el STT (3,693 → 3,715).
  Los 10,000 créditos del plan Free se reparten entre las dos.
- También se omite el silencio mientras Tessia piensa o habla, así que se cobra solo lo que se dice después de
  "Oye Tessia" y en la ventana de seguimiento. Con ~10 min de plática al día serían ~$1.10 USD al mes (§9).

## 12. Conclusiones y recomendación

- **Veredicto: Scribe (`scribe_v3_live`) es mucho más rápido que mlx-whisper y entendió bien.** Queda como el STT para
  el servidor 24/7 en una Raspberry Pi. En la Mac **sigue mlx-whisper** por ahora: es gratis y la voz no sale de casa.
- **El silencio ya no cuesta**: sin mandarle a Scribe el silencio del wake word, Tessia dormida gastó 0 créditos en
  23 minutos y los comandos llegaron completos (§11.4). Así, el costo depende solo de cuánto se habla con ella.
- **Respuestas a §1**:
  - El STT deja de ser cuello de botella: el texto llega ~600 ms antes y el total baja **~0.9 s** con Kokoro
    (−935 ms, p50, 7 turnos) y **~1.1 s** con ElevenLabs (−1,135 ms, 6 turnos). Con solo 4 turnos (§11.2) no se veía.
  - Entiende bien los comandos; el nombre "Tessia" no, sin keyterms.
- **Criterios de éxito**:
  - ✅ Total del turno ≥ 400 ms menos: −935 ms con Kokoro y −1,135 ms con ElevenLabs (§11.3).
  - ✅ Transcripción sin errores que cambien lo pedido. ❌ "Tessia" bien escrito.
- **Impacto**: el proveedor `scribe` (con la capa que omite el silencio) se integra a `develop` como opción
  (`STT_PROVIDER=scribe`); por defecto sigue mlx-whisper. No hace falta cambiar el filtro del wake word (ADR-18).
  El stack de `CLAUDE.md` ya preveía Scribe para la Pi; se actualiza ADR-04.
- **Pendiente, al decidir el servidor 24/7** (la parte del experimento que quedó fuera de alcance):
  - Medir el total con más turnos y las mismas preguntas para los dos STT.
  - Keyterms para "Tessia" y banco de WER con las grabaciones del experimento 01.
  - Cuántos créditos cobra Scribe por minuto de audio, para estimar el plan que haría falta con la familia.
