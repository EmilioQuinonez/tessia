# 03 — Arquitectura v2

| Campo | Valor |
|---|---|
| Estado | 📝 Borrador |
| Última actualización | 2026-12-24 |
| Relacionados | [`CLAUDE.md`](../CLAUDE.md) · [Experimento 01](experimentos/01-latencia-voz.md) · [Convenciones](00-CONVENCIONES.md) |

Cómo está construida Tessia v2: sus piezas, cómo fluye una conversación, qué corre en cada dispositivo
y por qué se tomó cada decisión.

**Alcance de este documento.** Lo que se construye ahora (**agente de voz en consola**, con herramientas internas)
se describe a detalle. Lo que viene después (cliente web, satélites, memoria, speaker ID, app del teléfono)
se describe en alto nivel y se detallará cuando le toque, para no diseñar sobre supuestos.

> Este documento se escribió antes que `01-VISION.md` y `02-SRS.md` porque las decisiones técnicas del
> experimento 01 estaban frescas y son las que desbloquean el código. Cuando exista el SRS, los ADR se
> enlazarán con sus requisitos (`RF-xx`, `RNF-xx`).

## 1. Vista general

Tessia es **un solo cerebro** (el *agente*) al que se conectan distintos **clientes** (dispositivos con micrófono
y bocina). El agente escucha, entiende, decide, actúa con **herramientas** y responde con voz.

```mermaid
flowchart LR
    subgraph Clientes
        C1[Consola de la Mac<br/>AirPods]
        C2[Navegador / iPhone<br/>futuro]
        C3[Satélites por cuarto<br/>futuro]
    end

    subgraph Agente["Agente Tessia (Python · LiveKit Agents)"]
        V[VAD + detector de turnos]
        S[STT]
        L[LLM]
        T[TTS]
        HI[Herramientas internas<br/>timers, hora]
    end

    subgraph Integraciones["Servidores MCP (futuro)"]
        M1[Home Assistant<br/>foco Matter]
        M2[Calendario iCloud<br/>CalDAV]
        M3[Agente en la Mac<br/>Apple Music, Recordatorios, Atajos]
    end

    subgraph Nube
        N1[Claude Haiku 5.5]
        N2[ElevenLabs v4 Turbo]
        N3[Tavily<br/>búsqueda web]
        N4[Open-Meteo<br/>clima]
    end

    subgraph Infra["Infraestructura (Docker, futuro)"]
        I1[Servidor LiveKit]
        I2[Postgres + pgvector]
    end

    C1 --- Agente
    C2 --- I1 --- Agente
    C3 --- I1
    L --> N1
    T --> N2
    L --> HI
    HI --> N3
    HI --> N4
    L --> Integraciones
    Agente -.-> I2
```

| Componente | Qué hace | Estado |
|---|---|---|
| **Agente** (`agent/`) | Orquesta la conversación: audio → texto → razonamiento → acciones → voz | Por construir (siguiente paso) |
| **Clientes** | Capturan el micrófono y reproducen la voz | Consola ✅ validada en el experimento 01; web y satélites después |
| **Herramientas internas** | Acciones propias de Tessia, sin dependencias externas | Por construir |
| **Servidores MCP** (`tools/`) | Integraciones con otros sistemas, cada una en su propio proceso | Fase 3 del roadmap |
| **Infraestructura** (`infra/`) | Servidor LiveKit (para clientes remotos) y base de datos (memoria) | Cuando llegue el cliente web / la memoria |
| **Servicios en la nube** | LLM y voz | Validados en el experimento 01 |

## 2. Flujo de un turno de voz

Todo el flujo funciona **en streaming**: cada etapa empieza a trabajar con lo primero que recibe,
sin esperar a que la anterior termine. Así Tessia empieza a hablar mientras el LLM todavía está generando.

```mermaid
sequenceDiagram
    actor U as Usuario
    participant VAD as VAD + turnos
    participant STT
    participant LLM as Claude Haiku
    participant H as Herramientas
    participant TTS as ElevenLabs

    U->>VAD: habla
    Note over VAD: 0.55 s de silencio<br/>+ detector de turnos
    VAD->>STT: fin de turno (audio)
    STT->>LLM: texto
    opt Si necesita actuar
        LLM->>H: llamada a herramienta
        H-->>LLM: resultado
    end
    LLM-->>TTS: tokens (streaming)
    TTS-->>U: audio (streaming)
    U-)VAD: wake word (interrumpe)
    VAD-)TTS: cancelar reproducción
```

### Presupuesto de latencia (medido en el experimento 01, 2026-11-25)

| Etapa | Tiempo | Notas |
|---|---|---|
| Silencio mínimo del VAD | 550 ms | Decisión de Emilio: preferir no ser interrumpido ([ADR-13](#adr-13--silencio-mínimo-del-vad-de-055-s)) |
| Fin de turno + STT (mlx-whisper turbo) | ~700–850 ms | **Cuello de botella** junto con el VAD |
| LLM a la primera oración | ~450–550 ms | Haiku 5.5, effort `low` |
| TTS al primer audio | ~200–250 ms | ElevenLabs v4 Turbo |
| **Total desde la última palabra** | **~2.0–2.5 s** | Se percibe inmediata |

### Interrupción (barge-in)

Mientras Tessia piensa o habla, **solo el wake word la interrumpe** ([ADR-20](#adr-20--solo-el-wake-word-interrumpe)):
el filtro del wake word le manda silencio a LiveKit y analiza el micrófono. Al oír el wake word, LiveKit **cancela**
la reproducción y la generación pendiente, y el audio vuelve a pasar para el nuevo turno. Así un estornudo o una
plática de fondo no cortan la respuesta. Excepción: mientras suena un aviso de timer el micrófono pasa directo,
para que "páralo" funcione sin wake word (RF-15). La interrupción por voz (VAD) se validó en el experimento 01.

### Estilo de las respuestas

Respuestas habladas de **1–2 oraciones** que **empiezan con una frase corta** ("Claro.", "Con gusto.").
La frase corta llega rápido a la TTS y hace que la respuesta se sienta inmediata. Si la respuesta es larga
(una receta, una lista), Tessia resume en voz y, a futuro, manda el detalle a la pantalla o al teléfono.

## 3. Despliegue: qué corre dónde

### Hoy (desarrollo)

Todo corre en la **MacBook Pro M3 Pro** (18 GB). No se necesita comprar hardware ni levantar Docker.

| Pieza | Dónde | Cómo |
|---|---|---|
| Agente | MacBook, **nativo** | `uv run` en modo consola |
| Audio | AirPods Pro | La Mac está cerrada en el dock: su micrófono interno está apagado |
| VAD, detector de turnos, STT | MacBook (local) | Silero, detector multilingüe de LiveKit, mlx-whisper (GPU de Apple Silicon) |
| LLM y TTS | Nube | Anthropic y ElevenLabs |

### Futuro (servidor 24/7)

El servidor que estará siempre encendido **no está decidido** (no hay presupuesto para comprarlo por ahora;
ver [ADR-08](#adr-08--el-agente-no-depende-de-un-hardware-específico)). El agente se diseña para moverse sin reescribirse:

| Opción | STT | Ventajas | Desventajas |
|---|---|---|---|
| **Raspberry Pi 5 + SSD** (recomendada) | Nube (Scribe Realtime) | Barata, bajo consumo, 24/7 | La voz del usuario sale de casa; requiere validar (experimentos por definir: Scribe Realtime y agente en la Pi) |
| **Mac mini M6** | Local (mlx-whisper) | Todo local, acceso nativo a Apple | Desde $19,999 MXN ([fuente](https://www.apple.com/mx/shop/buy-mac/mac-mini), consultado 2026-11-25) |
| **PC de escritorio** | Local (Whisper en GPU NVIDIA) | Ya existe | No puede estar prendida 24/7 |
| **Nube (p. ej. AWS)** | Nube | Sin comprar hardware | Ver [ADR-08](#adr-08--el-agente-no-depende-de-un-hardware-específico) |

En cualquier opción hace falta **algo dentro de la casa** para controlar dispositivos locales (Home Assistant, Matter).

### Música y micrófono (nota para la fase 2)

Para que el wake word y el STT no confundan la música con la voz del usuario se combinan tres mecanismos:

| Mecanismo | Qué hace | Funciona si la música sale de… |
|---|---|---|
| **Pausar al despertar** (RF-39) | Tras el wake word, Tessia pausa la música y la reanuda al terminar | Cualquier dispositivo que Tessia controle (Mac, AirPlay) |
| **Wake word robusto** | El modelo se entrena con música de fondo (experimento 02) | Cualquier dispositivo |
| **Cancelación de eco (AEC)** | El dispositivo resta de su micrófono lo que él mismo reproduce | **Solo el mismo dispositivo que escucha** |

Por eso, **lo ideal es que el satélite también sea la bocina de la música**. Si la música sale de otro aparato
(por ejemplo, un HomePod por AirPlay, con ~2 s de retraso), no hay cancelación de eco: el wake word tiene que oír
al usuario por encima de la música. Se mitiga con un micrófono de varios elementos y ubicando el satélite lejos de la bocina.

### Satélite recomendado (opcional, pendiente de cotizar)

Los satélites quedan **fuera del MVP** (2026-12-12). Si se compran:

| Opción | Veredicto |
|---|---|
| **Raspberry Pi + micrófono USB con cancelación de eco + bocina conectada a él** | **Recomendada**: es otro cliente de LiveKit (mismo streaming e interrupción); la Pi puede ser receptor AirPlay para que la música salga del satélite y se cancele su eco. Una Pi 5 podría además ser el servidor 24/7. |
| Home Assistant Voice Preview Edition | Buen hardware, pero usa la cadena de voz de Home Assistant (sin streaming) o requiere firmware propio |
| ESP32-S3 | Más barata por cuarto; bocina pobre para música y firmware propio. Para escalar después |
| Celular o tablet viejo con el cliente web | $0; útil para probar, no definitivo |
| HomePod | **No puede ser satélite** (Apple no permite usar su micrófono). Sí como bocina por AirPlay (~2 s de retraso) y como controlador Matter/Thread |

## 4. Interfaces entre componentes

### 4.1 Proveedores intercambiables

STT, LLM y TTS se usan **a través de las interfaces de LiveKit Agents** (`stt.STT`, `llm.LLM`, `tts.TTS`).
Cambiar de proveedor es cambiar la configuración, no el agente. El experimento 01 validó que un proveedor propio
(el adaptador de mlx-whisper) funciona detrás de esa interfaz.

| Pieza | Principal | Alternativa / respaldo | Cómo se elige |
|---|---|---|---|
| STT | mlx-whisper large-v3-turbo + prompt de vocabulario | ElevenLabs Scribe Realtime | Variable de entorno, según el servidor |
| LLM | Claude Haiku 5.5 | Ollama `qwen2.5:3b` sin internet (futuro, [ADR-11](#adr-11--sin-modo-offline-en-el-mvp-respaldo-con-ollama-después)) | `FallbackAdapter` de LiveKit |
| TTS | ElevenLabs v4 Turbo | Kokoro `ef_dora` (local) | `FallbackAdapter` de LiveKit |

### 4.2 Herramientas

Una **herramienta** es una acción que el LLM puede decidir ejecutar ("pon un timer de 5 minutos" → `set_timer(minutes=5)`).
El LLM recibe la lista de herramientas disponibles y elige cuál usar **en la misma llamada** en la que genera la respuesta
(una sola llamada por turno, a diferencia de la v1). Hay dos tipos ([ADR-07](#adr-07--herramientas-internas-nativas-y-mcp-para-integraciones)):

| Tipo | Ejemplos | Dónde vive | Cómo se conecta |
|---|---|---|---|
| **Interna** | Timers, hora y fecha; clima y búsqueda web (consultas simples a una API) | Dentro del agente (`agent/`) | Funciones de Python con `@function_tool` |
| **Integración (MCP)** | Foco (Home Assistant), calendario (CalDAV), Apple Music y Recordatorios (Mac) | Proceso aparte (`tools/` o de terceros) | Protocolo MCP; el agente descubre sus herramientas al conectarse |

Para el LLM ambos tipos son iguales: herramientas con nombre, descripción y parámetros.

### 4.3 Estructura del agente

```
agent/
├── pyproject.toml          # dependencias (uv)
├── uv.lock                 # versiones exactas
├── src/tessia/
│   ├── main.py             # punto de entrada: crea la sesión de LiveKit
│   ├── agent.py            # el agente Tessia: personalidad + herramientas + revisión de timers
│   ├── config.py           # lee el .env de la raíz y elige proveedores
│   ├── prompts.py          # personalidad e instrucciones de Tessia
│   ├── stt_filter.py       # descarta transcripciones dudosas (RF-04)
│   ├── metrics.py          # métricas por turno y log de desarrollo
│   ├── sounds.py           # sonidos tipo marimba generados con numpy (aviso de timer, despertar, frase enviada, dormir)
│   ├── listening.py        # cuándo escucha Tessia: wake word y ventana de seguimiento
│   ├── wake_word.py        # detector de openWakeWord y filtro de la entrada de audio (ADR-18)
│   ├── assets/             # modelo del wake word "Oye Tessia" (CC BY-NC-SA 4.0, con su LICENSE)
│   ├── wake_controller.py  # conecta el wake word con la sesión: sonidos e internet
│   ├── offline.py          # aviso sin internet (RF-27)
│   ├── phrases.py          # frases pregrabadas: despedidas (RF-40) y bienvenidas (RF-41)
│   ├── setup_assets.py     # `tessia-setup`: modelos base del wake word, aviso sin internet, despedidas y bienvenidas (ADR-19)
│   ├── providers/          # crea STT/LLM/TTS; adaptadores propios de mlx-whisper y Kokoro; Scribe sin silencio
│   └── tools/              # herramientas internas: clock.py (hora), timers.py, weather.py (clima, §4.4); no confundir con tools/ de la raíz (MCP)
└── tests/                  # pytest
```

### 4.4 Clima (RF-16)

Diseño acordado con Emilio el 2026-12-19, antes de programar. Proveedor: Open-Meteo ([ADR-17](#adr-17--clima-con-open-meteo)).

**Una sola herramienta**, `get_weather(place)`, en `tools/weather.py`. `place` es opcional: si no se dice un lugar,
se usa la ubicación de quien pregunta. La herramienta no decide qué decir: le pasa al LLM, en texto corto, el clima
actual, las horas con lluvia y el pronóstico de 7 días, y el LLM elige qué responder según la pregunta
("¿va a llover el sábado?", "¿llevo chamarra?"). Cuesta ~300 tokens más por consulta y evita programar cada caso.

**De dónde sale la ubicación.** De la petición, no del servidor:

| La petición viene de | Ubicación |
|---|---|
| La Mac o el servidor (consola, hoy) | `TESSIA_LOCATION` del `.env`, por ejemplo `Puebla, Puebla` (RI-04) |
| El teléfono (fase 5) | La del teléfono: el agente se la pide al momento por RPC de LiveKit; no se rastrea |

- La herramienta pide la ubicación a una pieza aparte (`LocationProvider`); hoy solo existe la del `.env`. El teléfono
  se agrega en la fase 5 sin tocar la herramienta. Sin permiso de ubicación en el teléfono: **por definir** en la fase 5.
- No se adivina por IP: evita depender de un servicio de geolocalización y sus errores (la IP puede caer en otra
  ciudad). Si la laptop sale de viaje, se cambia el `.env` o se pregunta con lugar ("¿qué clima hace en Guadalajara?").
- Sin `TESSIA_LOCATION`, Tessia arranca igual; si piden el clima sin lugar, dice que no tiene la ubicación de la casa
  y pregunta la ciudad.

**Llamadas a Open-Meteo** (gratis para uso no comercial, sin clave):

1. **Buscar el lugar** (`geocoding-api.open-meteo.com/v1/search`, `language=es`, `count=10`). Acepta "ciudad, estado" si
   el estado va completo ("Puebla, Puebla"). **El LLM manda siempre la ciudad con su estado o país**
   ("La Paz, Baja California Sur"; "CDMX" → "Ciudad de México, México") y, si hay duda, prefiere México. Si aun así hay
   varios resultados, se toma el de mayor población (el orden no está documentado). La población sola no basta: "La Paz"
   daba Bolivia y "Córdoba", Argentina. Con estado o país, 13 de 13 búsquedas dieron el lugar correcto (2026-12-22).
   La ubicación del `.env` se busca una vez, al arrancar, y se guarda; si falla, se reintenta en la primera pregunta.
2. **Pronóstico** (`api.open-meteo.com/v1/forecast`, `timezone=auto`), en una sola llamada:
   - `current`: temperatura, sensación térmica, código del clima, viento y humedad.
   - `hourly`: temperatura, código del clima y probabilidad de lluvia de las próximas 48 h, para decir **a qué hora** va
     a llover hoy y mañana (horas seguidas con ≥ 40 % se juntan: "de 17 a 21 h"). Cada dato de lluvia cubre la hora
     **anterior**: el de las 18:00 es de 17 a 18 h.
   - `daily` (7 días): máxima, mínima, probabilidad de lluvia máxima y código del clima.
   - Lo de **hoy** (temperaturas, cielo y lluvia) se calcula solo con las horas que faltan del día (`hourly`): el dato
     diario incluye las que ya pasaron. Ejemplo real (2026-12-24, 22:30): el diario decía "llovizna, de 12 a 23 °C" y lo
     que quedaba del día era "parcialmente nublado, de 13 a 14 °C".

   Se guarda 10 min por lugar: una segunda pregunta sobre el clima no vuelve a llamar.

**Texto para el LLM** (ejemplo; números con cifras, el LLM los dice en palabras):

```
Lugar: Puebla de Zaragoza, Estado de Puebla, México (ubicación de la casa).
Ahora (11:30): 19 °C, nublado; sensación 17 °C; viento 8 km/h; humedad 60 %.
Lo que queda de hoy, sábado 19: de 14 a 23 °C, nublado; lluvia 70 %, más probable de 17 a 21 h.
Mañana, domingo 20: de 12 a 24 °C, despejado; lluvia 10 %.
Lunes 21: de 12 a 25 °C, despejado; lluvia 0 %. (… hasta 7 días)
```

- Los códigos del clima (WMO) se traducen a palabras en español en la herramienta ("despejado", "llovizna", "tormenta").
- La probabilidad de lluvia se redondea a decenas y las temperaturas a enteros, en la herramienta.

**Cómo responde** (reglas en `prompts.py`; 1–2 oraciones, [ADR-03](#adr-03--streaming-de-punta-a-punta-y-respuestas-cortas)):

| Pregunta | Qué dice |
|---|---|
| "¿Cómo está el clima?" | Cómo está ahorita y cómo sigue el día: "Ahorita hace diecinueve grados y está nublado; en la tarde sube a veintitrés y no se ve lluvia." |
| "¿Va a llover hoy?" | Probabilidad y a qué hora: "Sí, setenta por ciento, sobre todo después de las cinco de la tarde." |
| "¿Cómo va a estar mañana?" | Mínima, máxima, cielo y lluvia |
| "¿Y la semana?" | **Resumen** con lo que destaca (días con lluvia, de calor), no día por día |
| "¿Qué clima hace en Monterrey?" | Dice también el estado ("En Monterrey, Nuevo León, …"), para que se note si encontró otra ciudad. Usa el nombre que dijo la persona, no el del servicio ("Querétaro", aunque regrese "Aeropuerto Intercontinental de Querétaro") |

- Viento, humedad y sensación térmica solo si los preguntan o si destacan (viento fuerte, sensación ≥ 3 °C distinta).
- La ciudad de la casa no se menciona: siempre es la misma.
- Ciudad no encontrada: lo dice y pide que la repitan. Servicio caído o más de 5 s sin respuesta: "No pude consultar el
  clima ahorita" ([SRS §3.6](02-SRS.md#36-supuestos-y-dependencias)).
- Sin frase de espera ("Déjame ver…") por ahora; se revisa con las métricas. Medido el 2026-12-22 desde la Mac (pocas
  llamadas): pronóstico ~0.4 s; buscar una ciudad, ~0.9 s la primera vez y ~0.2 s con la conexión ya abierta. Por eso se
  reutiliza la conexión: la casa cuesta ~0.4 s y otra ciudad, hasta ~1.3 s.

## 5. Datos y almacenamiento

| Dato | Dónde | Retención | Estado |
|---|---|---|---|
| Audio del micrófono | Solo en memoria mientras se procesa | **No se guarda** | Desde el inicio |
| Transcripciones y respuestas | Historial en memoria de la sesión | Se pierde al cerrar la sesión | Desde el inicio |
| Métricas de latencia y costo | `data/metrics/` en la Mac, sin texto ([plan de calidad §7](04-PLAN-CALIDAD.md#7-métricas)) | 90 días (propuesta) | Desde el inicio |
| Timers | Memoria del agente (se pierden si el agente se reinicia) | Hasta que suenan | Con las herramientas internas |
| Recordatorios | Recordatorios de Apple (iCloud), vía la Mac | Los maneja el usuario en su app | Con el servidor MCP de la Mac ([ADR-15](#adr-15--recordatorios-en-la-app-de-apple-por-ahora)) |
| Memoria por persona, resumen diario | Postgres + pgvector | Por definir en el SRS (`RI-xx`) | Fase 4 |

## 6. Seguridad y privacidad

- **Qué sale de casa hoy**: el **texto** de cada turno va a Anthropic (LLM) y a ElevenLabs (TTS).
  El **audio** no sale mientras el STT sea local. Con Scribe (servidor en la Pi), el audio sí saldría, y solo mientras se habla.
- **Claves de API** en un solo `.env` en la raíz, nunca en el repo ([convenciones §7](00-CONVENCIONES.md#7-variables-de-entorno)).
- **Acciones sensibles** (enviar correo o mensajes, comprar) requieren **confirmación verbal**; a futuro, también speaker ID.
- **Gasto controlado**: el agente registra caracteres de TTS y tokens del LLM para estimar el costo.

## 7. Decisiones de arquitectura (ADR)

Formato: contexto → decisión → alternativas descartadas → consecuencias.

### ADR-01 — Núcleo en Python con LiveKit Agents

- **Contexto**: la v1 tenía cliente de voz en Python y backend en TypeScript que solo hacía de proxy; resolvía a mano
  VAD, turnos y reproducción, sin streaming real ni interrupciones.
- **Decisión**: un solo núcleo en **Python con LiveKit Agents 1.9** (self-hosted).
- **Alternativas**: seguir con Python + TypeScript (dos lenguajes sin beneficio); Pipecat (similar, menos soporte
  para conectar varios dispositivos a un mismo "cuarto"); orquestación propia (rehacer lo que LiveKit ya resuelve).
- **Consecuencias**: streaming, VAD, turnos, barge-in y cancelación de eco ya resueltos; dependencia de las versiones
  de LiveKit (en 1.9 hay APIs obsoletas que migrar: modo `console` → `lk agent console`, `turn_detector` → `inference.TurnDetector`).
  TypeScript queda para el dashboard. Respaldo: [experimento 01](experimentos/01-latencia-voz.md).

### ADR-02 — Una sola llamada al LLM por turno

- **Contexto**: la v1 hacía dos llamadas (detectar intención en JSON + generar respuesta): doble latencia y JSON frágil.
- **Decisión**: una sola llamada por turno; las acciones se resuelven con **herramientas** (tool use) del LLM.
- **Alternativas**: clasificar la intención primero (más lento y frágil).
- **Consecuencias**: menor latencia; la lógica de "qué hacer" vive en las descripciones de las herramientas.

### ADR-03 — Streaming de punta a punta y respuestas cortas

- **Contexto**: en la v1 el cliente esperaba la respuesta completa y la TTS sintetizaba todo antes de reproducir.
- **Decisión**: todas las etapas en streaming; respuestas de 1–2 oraciones que empiezan con una frase corta.
- **Consecuencias**: ~2.0–2.5 s desde la última palabra, percibido como inmediato. Respuestas largas → resumen en voz.

### ADR-04 — STT intercambiable según el servidor

- **Contexto**: el STT es la pieza más pesada que queda en local y la más sensible al hardware.
- **Decisión**: **mlx-whisper large-v3-turbo + prompt de vocabulario** en Apple Silicon (4.9 % WER, ~716 ms);
  **ElevenLabs Scribe Realtime** (`scribe_v3_live`) si el servidor no tiene potencia (Raspberry Pi). Se elige con `STT_PROVIDER`.
  El [experimento 04](experimentos/04-stt-scribe.md) (2026-12-19) midió el turno ~0.9 s más rápido con Scribe; para que
  no cobre mientras Tessia duerme, no se le manda el silencio digital del filtro del wake word (ADR-18).
- **Alternativas**: Whisper small (rápido, pero no entiende "Tessia"); Vosk (falsos positivos en la v1).
- **Consecuencias**: hay que filtrar alucinaciones de Whisper con audio muy bajo (probabilidad de "no voz").

### ADR-05 — Voz en la nube: ElevenLabs v4 Turbo, Kokoro de respaldo

- **Contexto**: la prioridad es que la voz suene natural y con emociones.
- **Decisión**: **ElevenLabs v4 Turbo** (`eleven_v4_turbo`, ~240 ms); **Kokoro `ef_dora`** local como respaldo.
- **Alternativas**: Chatterbox (≈4× más lento que tiempo real en la Mac, ruidos); Piper (calidad baja); ninguna local maneja emociones.
- **Consecuencias**: la voz es ~85 % del costo (~$6 USD/mes en uso ligero; ver experimento 01 §12.5).

### ADR-06 — LLM: Claude Haiku 5.5

- **Decisión**: `claude-haiku-5-5`, thinking adaptativo, effort `low` (~580 ms a la primera oración).
- **Alternativas**: modelo local de 9B como principal (la inteligencia fue un tope de la v1).
- **Consecuencias**: costo de centavos al mes con caché del prompt; requiere internet (ver ADR-11).
  El plugin de Anthropic de LiveKit exige el SDK `anthropic` 1.x y no expone `thinking`/`effort`: se pasan con `extra_kwargs`.
  **El thinking cuenta dentro de `max_tokens`**: con 400 a veces no quedaba espacio para el texto y Tessia no contestaba;
  se subió a 2,048 (solo se pagan los tokens usados) y, si aun así no hay texto, Tessia pide que le repitan.
  Caché de prompts activada (5 min; `LLM_CACHE=0` la apaga): escribir cuesta 1.25× la entrada y leer 0.1×,
  así que con dos turnos seguidos ya es más barata. La caché está aislada por workspace y expira; el texto se envía igual.
  `LLM_THINKING=disabled` apaga el thinking (Haiku 5.5 lo acepta con effort `low`) para comparar latencia contra calidad (2026-12-14).
  Medido: sin thinking el TTFT baja ~0.3 s, pero Emilio prefirió las respuestas con thinking; la caché no cambió la latencia.
  El prompt dice que Tessia es asistente **personal** y responde cualquier tema: con "asistente de una casa" rechazaba preguntas generales.

### ADR-07 — Herramientas internas nativas y MCP para integraciones

- **Contexto**: en la v1 cada comando estaba repetido en el prompt, en una lista permitida y en un `switch`: no escalaba.
  MCP (Model Context Protocol) es un estándar para conectar herramientas a un LLM como procesos independientes.
- **Decisión**: herramientas **propias y simples** (timers, hora) y **consultas simples a APIs web** (clima, búsqueda)
  como **funciones nativas del agente**; integraciones que **controlan otros sistemas o viven en otra máquina**
  (Home Assistant, calendario, Apple Music) como **servidores MCP**.
- **Alternativas**: todo por MCP (un proceso y un salto extra incluso para "¿qué hora es?"); todo nativo
  (el agente se acopla a cada integración y no se aprovechan servidores MCP existentes).
- **Consecuencias**: lo frecuente es rápido; agregar una integración no toca el agente; un servidor MCP puede correr
  en otra máquina (p. ej. Apple Music en la Mac).

### ADR-08 — El agente no depende de un hardware específico

- **Contexto**: no hay presupuesto para comprar el servidor 24/7 por ahora (2026-12-11). La PC no puede estar prendida
  todo el día. AWS ofrece un plan Free para cuentas nuevas: hasta $200 USD en créditos por un máximo de 6 meses
  ([fuente](https://www.techplained.com/aws-free-tier-guide), consultado 2026-12-11).
- **Decisión**: desarrollar en la MacBook; el agente se configura por variables de entorno (proveedores) para poder
  moverlo a la Pi, una Mac mini o la nube sin reescribirlo. La elección del servidor se pospone.
- **Alternativas**: AWS como servidor definitivo (descartado: es temporal, la voz en tiempo real necesita una instancia
  siempre encendida que después se paga, y el control de la casa necesita algo dentro de la red local).
  AWS queda como opción para **pruebas temporales** o servicios auxiliares (avisos push, respaldos).
- **Consecuencias**: mientras no haya servidor, Tessia solo funciona con la Mac encendida. Los experimentos de Scribe Realtime y de la Raspberry Pi (aún sin número) se retoman
  cuando se vaya a decidir el servidor.

### ADR-09 — Docker solo para infraestructura

- **Contexto**: en Mac, Docker corre dentro de una máquina virtual Linux sin acceso a la GPU de Apple Silicon
  ni al micrófono y las bocinas.
- **Decisión**: el agente corre **nativo** en desarrollo; **LiveKit server y Postgres** irán en `infra/docker-compose.yml`
  cuando se necesiten (cliente web, memoria). El agente tendrá un `Dockerfile` para servidores Linux.
- **Alternativas**: agente en Docker también en la Mac (sin mlx-whisper ni audio local).
- **Consecuencias**: por ahora no hace falta instalar Docker. Recomendado en Mac: OrbStack (más ligero que Docker Desktop).

### ADR-10 — Primer cliente: consola

- **Decisión**: el agente arranca en **modo consola** (micrófono y bocinas de la Mac), como en el experimento 01.
- **Alternativas**: empezar con el cliente web (requiere LiveKit server en Docker desde el día uno).
- **Consecuencias**: arranque más simple; el cliente web será el siguiente entregable y permitirá usar Tessia desde el iPhone en la red local.

### ADR-11 — Sin modo offline en el MVP; respaldo con Ollama después

- **Contexto**: sin internet no hay Claude ni ElevenLabs. Kokoro (TTS) y mlx-whisper (STT) ya funcionan sin internet.
- **Decisión**: el MVP **no** tiene modo offline: sin conexión, Tessia avisa con un audio pregrabado.
  **Después** del agente base se agregará un **modo degradado** con Ollama (`qwen2.5:3b`, el modelo de la v1)
  mediante el `FallbackAdapter` de LiveKit, limitado a **comandos básicos** (luz, timers, hora).
  El modelo exacto se elige al implementarlo: se parte de `qwen2.5:3b` y se compara con modelos pequeños más recientes.
- **Alternativas**: offline completo desde el inicio (más trabajo antes de tener un agente funcional).
- **Consecuencias**: un modelo de 3B ocupa ~2–3 GB de RAM: cabe en la Mac y la PC, y quizá en una Raspberry Pi 5 (lento; sin medir).
  Con 3B el uso de herramientas es menos confiable: hay que probarlo con los comandos básicos.
  Su valor principal: controlar la casa (Home Assistant es local) aunque se caiga el internet.

### ADR-12 — uv para gestionar Python

- **Contexto**: en el experimento 01 se usó venv + `requirements.txt` y hubo conflictos de versiones (p. ej. el SDK `anthropic` 1.x).
- **Decisión**: **uv** (Astral) con `pyproject.toml` + `uv.lock` en `agent/`. Python 3.11, instalado por uv.
- **Alternativas**: venv + pip (ya conocido, pero sin lockfile nativo y más lento); Poetry (más lento, menos estándar hoy).
- **Consecuencias**: instalaciones idénticas en la Mac, la PC y el futuro servidor (facilita migrar); se usan
  `uv add`, `uv sync` y `uv run`. El experimento 01 queda con venv (código congelado).

### ADR-13 — Silencio mínimo del VAD de 0.55 s

- **Decisión**: se mantiene en 0.55 s junto con el detector de turnos multilingüe.
- **Alternativas**: ~0.3 s (ahorra ~250 ms, pero Tessia interrumpiría en pausas a media frase).
- **Consecuencias**: Emilio prefiere no ser interrumpido; se puede ajustar si en el uso diario se percibe lenta.

### ADR-14 — Funciones de Apple a través de un agente en la Mac

- **Contexto**: Apple Music y Atajos solo se controlan desde un dispositivo Apple; iOS no permite agentes permanentes en segundo plano.
- **Decisión**: un **servidor MCP en la Mac** ofrece Apple Music, Recordatorios y Atajos cuando la Mac está encendida.
  Lo esencial no depende de ella: foco vía Home Assistant (Matter), calendario vía CalDAV y correo vía IMAP.
  El iPhone es cliente, no ejecutor.
- **Consecuencias**: música y recordatorios solo están disponibles con la Mac encendida (o con una Mac mini como servidor).

### ADR-15 — Recordatorios en la app de Apple, por ahora

- **Contexto**: desde iOS 13 los Recordatorios de iCloud ya no se exponen por CalDAV y no hay API pública en la nube;
  solo se accede desde un dispositivo Apple (EventKit)
  ([fuente](https://www.busymac.com/docs/faqs/112990-reminders-in-ios-13-and-macos-catalina-drops-support-for-caldav), consultado 2026-12-11).
  Los timers de la app Reloj tampoco tienen API.
- **Decisión**: los **recordatorios** se crean y leen en la app **Recordatorios de Apple** a través del servidor MCP de la Mac (ADR-14).
  Los **timers** son siempre propios de Tessia y suenan en el dispositivo donde está el usuario.
- **Alternativas**: recordatorios propios de Tessia (funcionan sin la Mac, pero no aparecen en la app y requieren construir
  avisos push al iPhone); híbrido propios + copia en Apple (sincronización en dos sentidos, más compleja).
- **Consecuencias**: los avisos llegan al iPhone de forma nativa vía iCloud, sin construir notificaciones. Mientras Tessia
  dependa de la Mac (ADR-08) no hay desventaja; cuando exista el servidor 24/7 se evaluará migrar al esquema híbrido.

### ADR-16 — Búsqueda web con Tavily

- **Contexto**: Claude no conoce hechos posteriores a su entrenamiento (noticias, resultados). La búsqueda integrada de
  Claude cuesta $10 USD por 1,000 búsquedas ([fuente](https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool), consultado 2026-12-11).
- **Decisión**: **Tavily** como herramienta interna de búsqueda: plan gratuito de 1,000 búsquedas al mes, sin tarjeta
  ([fuente](https://exa.ai/blog/best-free-web-search-apis), consultado 2026-12-11; verificar en la página oficial al implementar).
- **Alternativas**: búsqueda integrada de Claude (sin código, pero la más cara); Brave Search API (~$5 por 1,000, pide tarjeta);
  SearXNG propio (gratis, pero frágil y otro servicio que mantener).
- **Consecuencias**: ~$0 para el uso de la casa (~33 búsquedas al día). La herramienta queda detrás de una interfaz:
  si se agota el plan, se cambia de proveedor sin tocar el agente. Requiere `TAVILY_API_KEY`.

### ADR-17 — Clima con Open-Meteo

- **Contexto**: RF-16 pide el clima de la casa y de cualquier ciudad.
- **Decisión**: **Open-Meteo** (pronóstico y geocodificación de ciudades): gratuito para uso no comercial, sin clave,
  hasta 10,000 llamadas al día; requiere atribución CC BY 4.0 ([fuente](https://open-meteo.com/en/terms), consultado 2026-12-11).
- **Alternativas**: OpenWeatherMap y similares (piden clave y tienen límites más bajos en el plan gratuito); búsqueda web
  (más lenta y con costo).
- **Consecuencias**: sin costo ni registro. Si Tessia se usara de forma comercial habría que pasar a un plan de pago.
  Hay que dar crédito: datos de Open-Meteo con licencia CC BY 4.0 y ciudades de GeoNames (en `05-SETUP.md`, junto con el código).
  Límites del plan gratuito (verificados el 2026-12-19 en la [página oficial](https://open-meteo.com/en/terms)):
  menos de 10,000 llamadas al día, 5,000 por hora y 600 por minuto.
- **Ubicación** (2026-12-19, decisión de Emilio): sale del dispositivo desde el que se habla. En la Mac o el servidor,
  la del `.env` (`TESSIA_LOCATION`, RI-04); en el teléfono (fase 5), la del teléfono. **No se deduce por IP**: más
  simple y sin un servicio de geolocalización (Open-Meteo ve la IP, como cualquier servidor al que se conecta la Mac,
  pero no se usa para ubicar a nadie). Diseño completo en [§4.4](#44-clima-rf-16).

### ADR-18 — Wake word como filtro de la entrada de audio

- **Contexto**: RF-06 y RF-09 piden que Tessia solo atienda después del wake word y que lo demás no salga del dispositivo.
  En el modo consola, LiveKit lee el micrófono por su cuenta.
- **Decisión**: un filtro (`WakeWordGate`) envuelve la entrada de audio de la sesión (`AudioInput` de LiveKit, que admite
  encadenar fuentes). Mientras Tessia duerme, cada frame va solo a openWakeWord y a LiveKit le llega **silencio**:
  el VAD, el STT y los servicios en la nube nunca ven ese audio. Al detectar el wake word el filtro deja pasar el audio
  hasta que se cierra la ventana de escucha (`ListeningWindow`). Si LiveKit reemplaza la entrada, el filtro se vuelve a poner.
- **Alternativas**: un proceso aparte que escuche el micrófono y despierte al agente (dos lectores del mismo micrófono
  que hay que coordinar); bloquear después del STT (el audio ya se habría transcrito, contra RF-09).
- **Consecuencias**: un solo flujo de micrófono; la regla de privacidad se prueba con tests (el filtro nunca deja pasar
  audio real dormido). openWakeWord tarda ~1.5 ms por pedazo de 80 ms en la Mac (medido el 2026-12-12).
  El wake word es **"Oye Tessia"** (`oye_tessia_r4b_2`, umbral 0.7; experimento 02), que sustituyó al preentrenado "hey jarvis"
  de la fase 1. El modelo (205 KB) vive en el repo como `agent/src/tessia/assets/wakeword_tessia.onnx`, con su propia licencia **CC BY-NC-SA 4.0**
  (la de los negativos de openWakeWord con que se entrenó), no Apache 2.0; `tessia-setup` solo descarga los modelos base
  de openWakeWord (melspectrogram y embedding).

### ADR-19 — Audio de ElevenLabs generado en la instalación, fuera del repo

- **Contexto**: el aviso sin internet (RF-27) no puede generarse en el momento, y las despedidas y bienvenidas (RF-40, RF-41) se repiten
  tanto que no vale la pena sintetizarlas cada vez. El plan gratuito de ElevenLabs no permite
  uso comercial y exige atribución al publicar ([fuente](https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform),
  consultado 2026-12-12); el repo es público con Apache 2.0, que sí permite uso comercial.
- **Decisión**: `uv run tessia-setup` los genera una vez con la cuenta de quien instala (muestra caracteres y costo y pide
  confirmación) y lo guarda en `data/sounds/`, ignorado en git. Si falta alguno, Tessia dice el mismo texto con la voz local.
  Los sonidos de estado (despertar, frase enviada, dejar de escuchar, aviso de timer) se generan con numpy en el código.
- **Alternativas**: subirlo con atribución y una excepción de licencia (mezcla licencias en el repo); grabarlo con Kokoro
  (suena distinto a la voz final).
- **Consecuencias**: cada instalación hace 13 llamadas a ElevenLabs (~320 caracteres, ≈ 1.3 centavos de dólar). Con un plan de pago (licencia comercial)
  se podría regenerar y subir.

### ADR-20 — Solo el wake word interrumpe

- **Contexto**: con la interrupción por voz de LiveKit (RF-03 original), basta ~0.5 s de "voz" para cortar a Tessia.
  En la prueba manual del 2026-12-14 un estornudo la cortaba; si Whisper "transcribe" el ruido, LiveKit no reanuda la respuesta.
- **Decisión**: mientras Tessia piensa o habla, `WakeWordGate` trata el audio como cuando está dormida: lo analiza con
  openWakeWord y a LiveKit le manda silencio. Al detectar el wake word llama a `session.interrupt()`, suena el sonido
  de despertar y el audio vuelve a pasar. Mientras suena un aviso de timer el micrófono pasa directo (RF-15).
  Al usuario hablando y en la ventana de seguimiento no cambia nada.
- **Alternativas**: subir el mínimo de voz para interrumpir a ~1–1.5 s (una línea; la tos larga o una plática de fondo
  la seguirían cortando); híbrido wake word + voz larga (más reglas, mismo problema con las pláticas).
- **Consecuencias**: ya no se puede interrumpir con un "no, espera" natural; hay que decir "Oye Tessia". Menos audio al STT (ruido mientras habla). Con bocinas en lugar de AirPods, el detector oye
  la voz de Tessia: hará falta cancelación de eco (satélites) para que el wake word se detecte encima de ella.
