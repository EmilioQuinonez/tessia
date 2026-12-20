# Experimento 04 — ElevenLabs Scribe como STT en tiempo real (spike)

| Campo | Valor |
|---|---|
| Estado | 📝 Planeado |
| Rama | `docs/experimento04Scribe` (este documento) · `experiment/scribeStt` (código, no se integra) |
| Código | Proveedor `scribe` en `agent/` dentro de la rama `experiment/scribeStt` |
| Equipo de pruebas | MacBook Pro M3 Pro, 18 GB, macOS — Python 3.11 — LiveKit Agents 1.9.2 — micrófono: AirPods Pro |
| Fecha de inicio | 2026-12-19 (plan) |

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
rama experiment/scribeStt (no se integra a develop)
├── agent/src/tessia/config.py             # STT_PROVIDER=scribe
├── agent/src/tessia/providers/__init__.py # elevenlabs.STT con scribe_v3_live
└── agent/tests/test_config.py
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

## 10. Qué pasa con el experimento al terminar

- Este documento se queda como registro.
- La rama `experiment/scribeStt` se conserva sin integrar, como la de Fish. Si Scribe se adopta después, el proveedor
  se reescribe en `agent/` con tests en una rama `feature/…`.

## 11. Resultados

*(Pendiente.)*

## 12. Conclusiones y recomendación

*(Pendiente.)*
