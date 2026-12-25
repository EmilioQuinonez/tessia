# 02 — Especificación de requisitos de software (SRS)

| Campo | Valor |
|---|---|
| Estado | 📝 Borrador |
| Última actualización | 2026-12-22 |
| Relacionados | [Visión](01-VISION.md) · [Arquitectura](03-ARQUITECTURA.md) · [Convenciones](00-CONVENCIONES.md) · [Experimento 01](experimentos/01-latencia-voz.md) |

## 1. Introducción

### 1.1 Propósito

Define **qué** debe hacer Tessia y **cómo se verifica** que lo hace bien. El **cómo se construye** está en la
[arquitectura](03-ARQUITECTURA.md). Los tests y las pruebas manuales se derivan de los criterios de aceptación de este documento.

Es un **documento vivo**: se revisa al empezar cada fase. Los cambios se registran en la §10.

### 1.2 Alcance

Cubre todo el sistema. El nivel de detalle depende de la fase:

| Parte | Detalle |
|---|---|
| **MVP** (fases 1–3) | Requisitos completos con criterio de aceptación |
| **Después del MVP** | Requisito con prioridad y descripción corta; se detalla al llegar a su fase |
| **Fuera de alcance** | Marcado como **Won't**, con la razón |

Lo que todavía no se sabe se marca **"por definir"** y se resuelve en su fase.

### 1.3 Definiciones y acrónimos

| Término | Significado |
|---|---|
| **Wake word** | Palabra que despierta a Tessia ("Tessia"). Se detecta en el dispositivo, sin enviar audio. |
| **Turno** | Una intervención del usuario seguida de la respuesta de Tessia |
| **VAD** | *Voice Activity Detection*: detecta cuándo alguien habla y cuándo deja de hablar |
| **STT** | *Speech-to-Text*: convierte voz en texto |
| **TTS** | *Text-to-Speech*: convierte texto en voz |
| **LLM** | Modelo de lenguaje que razona y responde (Claude Haiku 5.5) |
| **Herramienta** | Acción que el LLM puede ejecutar (poner un timer, prender una luz) |
| **MCP** | *Model Context Protocol*: estándar para conectar herramientas externas a un LLM |
| **Barge-in** | Interrumpir a Tessia mientras habla |
| **Satélite** | Dispositivo con micrófono y bocina en un cuarto, conectado al cerebro |
| **Ventana de seguimiento** | Tiempo después de una respuesta en que Tessia sigue escuchando sin necesitar el wake word |
| **p50 / p90** | Mediana / percentil 90 de una medición |
| **WER** | *Word Error Rate*: % de palabras mal transcritas |
| **MoSCoW** | Prioridad: **M**ust (obligatorio), **S**hould (importante), **C**ould (deseable), **W**on't (no se hará por ahora) |

### 1.4 Referencias

- [01-VISION](01-VISION.md): usuarios, alcance y principios.
- [03-ARQUITECTURA](03-ARQUITECTURA.md): componentes y decisiones (`ADR-xx`).
- [Experimento 01](experimentos/01-latencia-voz.md): mediciones de latencia y calidad de voz.

## 2. Objetivos SMART

Fechas acordadas con Emilio el 2026-12-11, con una dedicación de **≥ 10 h por semana**.
Los objetivos que dependen de comprar hardware son **tentativos**: su fecha se recalcula a partir de la compra.

| ID | Objetivo | Fecha |
|---|---|---|
| **OBJ-01** | Tessia funciona en la consola de la Mac con wake word preentrenado, conversación, hora y timers, y cumple los criterios de aceptación de todos los `RF` de la fase 1. | 2026-12-31 |
| **OBJ-02** | El wake word "Tessia" propio detecta ≥ 90 % de las llamadas y tiene ≤ 1 falso despertar por cada 10 h de audio de casa (TV, conversación), medido en el experimento 02. **Resultado (2026-12-18)**: "Oye Tessia" cumple los falsos despertares (0.8 por 10 h) y detecta el 88 % en uso real; Emilio lo acepta así para el día a día. | 2027-01-15 |
| **OBJ-03** | Tessia responde en ≤ 2.5 s (p50) desde la última palabra del usuario, en 50 turnos reales sin búsqueda web. | 2027-01-31 |
| **OBJ-04** | Clima, búsqueda web, música, calendario y recordatorios funcionan y cumplen sus criterios de aceptación. | 2027-01-31 |
| **OBJ-05** | Tessia resuelve correctamente al primer intento ≥ 90 % de un conjunto de 50 peticiones típicas del MVP, dichas por al menos 3 personas de la casa. | 2027-01-31 |
| **OBJ-06** | *(Tentativo, sujeto a compra)* El foco Matter funciona y cumple sus criterios de aceptación. | 3 semanas después de comprar el foco |
| **OBJ-09** | *(Opcional, fuera del MVP)* Un satélite en un cuarto funciona y cumple los criterios de RF-24–RF-26. | 3 semanas después de comprar el hardware |
| **OBJ-07** | *(Opcional, depende de OBJ-09)* Los papás usan Tessia ≥ 3 días por semana sin ayuda, durante 4 semanas seguidas. | 4 semanas después de OBJ-06 |
| **OBJ-08** | El costo mensual en APIs se mantiene dentro del presupuesto. | Presupuesto **por definir** (referencia: ~$6–25 USD/mes, ver [experimento 01 §12.5](experimentos/01-latencia-voz.md#125-costos-estimados-precios-consultados-el-2026-11-25)) |

## 3. Descripción general

### 3.1 Perspectiva del producto

```mermaid
flowchart LR
    U((Familia)) -- voz --> T[Tessia]
    T -- voz --> U
    T -- texto --> A[Anthropic<br/>Claude Haiku]
    T -- texto --> E[ElevenLabs<br/>voz]
    T -- consulta --> B[Búsqueda web]
    T -- ubicación --> C[Servicio de clima]
    T --> M[Mac<br/>Apple Music, Recordatorios]
    T --> I[iCloud<br/>Calendario]
    T --> H[Home Assistant<br/>foco Matter]
```

### 3.2 Funciones principales

1. Conversar por voz en español mexicano, con respuestas cortas y la posibilidad de interrumpirla.
2. Despertar solo con su nombre.
3. Hora, fecha y timers.
4. Clima y búsqueda de información actual.
5. Música, calendario y recordatorios.
6. Control de luces.

### 3.3 Usuarios

Detalle en la [visión §4](01-VISION.md#4-usuarios). En el MVP **todas las personas de la casa tienen los mismos permisos** (RN-05).

| Usuario | Características relevantes para los requisitos |
|---|---|
| Emilio | Administrador; configura Tessia |
| Jóvenes (2) | Cómodos con la tecnología |
| Papás (2) | Mayores; necesitan frases naturales, voz clara y no aprender comandos |
| Visitantes | Ocasionales (poco frecuentes); mismos permisos que la familia en el MVP |

### 3.4 Entorno de operación

| Fase | Entorno |
|---|---|
| MVP (hoy) | MacBook Pro M3 Pro con macOS, AirPods Pro como micrófono y bocina. Funciona mientras la Mac esté encendida. |
| Con hardware (tentativo) | Foco Matter. **Opcional**: satélite en un cuarto (**por definir** cuál); recomendado: Raspberry Pi con micrófono con cancelación de eco ([arquitectura §3](03-ARQUITECTURA.md#3-despliegue-qué-corre-dónde)) |
| Futuro | Servidor 24/7 (**por definir**, ver [ADR-08](03-ARQUITECTURA.md#adr-08--el-agente-no-depende-de-un-hardware-específico)) |

### 3.5 Restricciones

- No hay presupuesto para comprar hardware por ahora (2026-12-11).
- Recordatorios y música solo se controlan desde la Mac (limitación de Apple, [ADR-15](03-ARQUITECTURA.md#adr-15--recordatorios-en-la-app-de-apple-por-ahora)).
- Una sola persona desarrolla el proyecto, con ≥ 10 h por semana.
- El repositorio es público: ningún dato personal en el código ni en los documentos.

### 3.6 Supuestos y dependencias

| Dependencia | Para qué | Si falla |
|---|---|---|
| Internet | LLM, voz, clima, búsqueda | Aviso pregrabado (RF-27) |
| Anthropic (Claude Haiku 5.5) | Razonamiento | Sin respuesta inteligente |
| ElevenLabs (v4 Turbo) | Voz | Kokoro local como respaldo |
| Servicio de clima | RF-16 | Tessia dice que no pudo consultar el clima. Proveedor: Open-Meteo (ADR-17). |
| Servicio de búsqueda web | RF-17 | Tessia responde con lo que sabe y aclara que no pudo buscar. Proveedor: Tavily (ADR-16). |
| Mac encendida | Música, recordatorios | Tessia avisa que la función no está disponible (RF-22) |
| iCloud (CalDAV) | Calendario | Tessia avisa que no pudo consultar el calendario |
| Home Assistant + foco Matter | Luces | Sujeto a compra |

## 4. Requisitos funcionales

Fase: **1** = agente en consola · **2** = satélite (**opcional**, fuera del MVP) · **3** = integraciones · **Post** = después del MVP.

### 4.1 Conversación

| ID | Requisito | Prioridad | Fase | Criterio de aceptación | Origen |
|---|---|---|---|---|---|
| **RF-01** | Tessia conversa por voz en español mexicano y entiende frases naturales, sin comandos exactos. | Must | 1 | Ante 20 preguntas generales dichas con palabras propias, responde con sentido en ≥ 18. | OBJ-01, OBJ-05 |
| **RF-02** | Las respuestas habladas son de 1–2 oraciones y empiezan con una frase corta. Si la respuesta necesita más, resume. | Must | 1 | En 20 respuestas, ≥ 18 tienen ≤ 2 oraciones; ninguna lee listas ni símbolos de formato. | OBJ-03 |
| **RF-03** | El usuario interrumpe a Tessia **diciendo el wake word** mientras ella piensa o responde. Otros sonidos y voces (estornudos, tos, pláticas de fondo) no la interrumpen. Excepción: mientras suena un aviso de timer, "páralo" funciona sin wake word (RF-15). | Must | 1 | Al decir el wake word durante una respuesta, Tessia se calla en ≤ 1 s y atiende lo nuevo; toser, estornudar o hablar sin el wake word durante 5 respuestas no las corta. | OBJ-01 |
| **RF-04** | Si no entiende (audio débil, transcripción sin sentido), pide repetir en lugar de inventar una respuesta. | Must | 1 | Con 10 frases dichas muy bajo, ninguna ejecuta una acción distinta de la pedida (por transcripción equivocada o alucinación de Whisper); si no la entiende, pide repetir o no responde. Entender bien un susurro y hacer lo pedido es correcto. | OBJ-05 |
| **RF-05** | Tessia tiene personalidad: cálida y seria, con humor y sarcasmo ocasional, sin pasarse. El trato al usuario (apodo) es configurable; por ahora sin apodo. | Should | 1 | Revisión de Emilio de 20 respuestas: el tono es el esperado. | Visión §6 |

### 4.2 Wake word

| ID | Requisito | Prioridad | Fase | Criterio de aceptación | Origen |
|---|---|---|---|---|---|
| **RF-06** | Tessia solo atiende después de oír su wake word, **"Oye Tessia"** (modelo propio del experimento 02; en la fase 1 se usó el preentrenado "hey jarvis"). | Must | 1 | Con 10 min de conversación cerca del micrófono sin decir el wake word, Tessia no responde ni envía nada. | OBJ-01, OBJ-02 |
| **RF-07** | Al despertar, Tessia emite un sonido corto. | Must | 1 | El sonido se oye en ≤ 300 ms después del wake word. | Visión §8 |
| **RF-08** | Después de responder, Tessia sigue escuchando **6 s** sin necesitar el wake word (ventana de seguimiento). Si nadie habla, vuelve a dormir. | Should | 1 | Una pregunta de seguimiento dentro de los 6 s se atiende; pasados los 6 s, no. | Visión §8 |
| **RF-09** | El audio que se oye sin el wake word se descarta en el dispositivo: no se transcribe, no se guarda y no se envía. | Must | 1 | Revisión de código y de tráfico de red: sin wake word no hay llamadas a STT en la nube, LLM ni TTS. | RN-04 |
| **RF-40** | Si el usuario se despide o dice que es todo («gracias, eso es todo», «nos vemos», «ya nada»), Tessia contesta con una despedida corta y vuelve a dormir sin esperar la ventana de seguimiento. Las despedidas son frases variadas pregrabadas: no gastan voz en la nube. Si la frase completa solo cierra («nada», «ya nada», «eso es todo»), se detecta sin LLM. | Should | 1 | En 10 despedidas dichas con palabras propias, ≥ 9 terminan con una despedida grabada y el sonido de dormir, sin respuesta extra del LLM. | Pedido de Emilio (prueba manual) |
| **RF-41** | Si despiertan a Tessia y nadie habla en 2 s, o si la frase completa es solo un saludo («hola», «oye, Tessia»), Tessia contesta con una bienvenida pregrabada, sin LLM, y sigue escuchando. Si el saludo trae una petición, responde normal. | Should | 1 | «Oye Tessia» solo → bienvenida; «hola» → bienvenida sin llamada al LLM; «hola, ¿qué hora es?» → responde la hora; «Oye Tessia, ¿qué hora es?» de corrido no se encima con la bienvenida. | Pedido de Emilio (prueba manual) |

### 4.3 Hora y timers

| ID | Requisito | Prioridad | Fase | Criterio de aceptación | Origen |
|---|---|---|---|---|---|
| **RF-10** | Tessia dice la fecha y la hora en la zona horaria de la casa. | Must | 1 | "¿Qué hora es?" y "¿qué día es hoy?" responden correctamente. | OBJ-01 |
| **RF-11** | Tessia crea timers con duración y nombre opcional ("pon un timer de 10 minutos para la pasta"). Máximo 10 a la vez, de 1 s a 24 h cada uno. | Must | 1 | Se crean timers con y sin nombre; el 11.º y uno de más de 24 h se rechazan con una explicación. | OBJ-01 |
| **RF-12** | Si falta la duración, Tessia la pregunta. | Must | 1 | "Pon un timer" → Tessia pregunta "¿De cuánto tiempo?". | OBJ-05 |
| **RF-13** | Tessia dice cuánto le falta a uno o a todos los timers. | Must | 1 | "¿Cuánto le falta a la pasta?" responde el tiempo restante con error ≤ 1 s. | OBJ-01 |
| **RF-14** | Tessia cancela un timer por nombre, o todos. Si hay varios y no queda claro cuál, pregunta. | Must | 1 | Cancelar por nombre, cancelar todos y el caso ambiguo funcionan. | OBJ-01 |
| **RF-15** | Al terminar un timer, Tessia emite un sonido y dice cuál terminó ("Se acabó el timer de la pasta"). Repite el aviso hasta 1 min o hasta que el usuario diga "Tessia, ya" (o algo equivalente: "páralo", "detenlo"). Si Tessia está hablando, avisa al terminar su frase. Si el usuario le pide otra cosa mientras suena, Tessia responde y después lo recuerda: "Por cierto, se acabó el timer de la pasta". | Must | 1 | El aviso suena en ≤ 1 s del vencimiento; se detiene por voz; no interrumpe a media frase; si le preguntan otra cosa, responde y después dice "por cierto…". | OBJ-01 |

### 4.4 Clima y búsqueda

| ID | Requisito | Prioridad | Fase | Criterio de aceptación | Origen |
|---|---|---|---|---|---|
| **RF-16** | Tessia da el clima actual, el resto del día, mañana y un resumen de la semana, con probabilidad de lluvia y a qué hora es más probable, para el lugar de quien pregunta o para cualquier ciudad que se mencione. La ubicación sale del dispositivo desde el que se habla: en la Mac o el servidor, la configurada en el `.env`; en el teléfono (fase 5), la del teléfono. Si no hay ubicación, pide la ciudad. Diseño en [arquitectura §4.4](03-ARQUITECTURA.md#44-clima-rf-16). | Must | 3 | Clima de la casa y de 3 ciudades distintas coincide con un servicio de referencia, en 1–2 oraciones; de otra ciudad, menciona su estado. | OBJ-04 |
| **RF-17** | Tessia busca en internet cuando la pregunta requiere información actual (noticias, resultados, horarios). Mientras busca, dice una frase corta ("Déjame ver…"). | Must | 3 | 10 preguntas sobre hechos de la semana se responden correctamente; las preguntas generales no disparan búsquedas. Proveedor: Tavily ([ADR-16](03-ARQUITECTURA.md#adr-16--búsqueda-web-con-tavily)). | OBJ-04 |

### 4.5 Música, calendario y recordatorios

| ID | Requisito | Prioridad | Fase | Criterio de aceptación | Origen |
|---|---|---|---|---|---|
| **RF-18** | Tessia reproduce en Apple Music una canción, artista, álbum o playlist; pausa, reanuda, pasa a la siguiente, cambia el volumen y dice qué está sonando. Suena en la Mac (sus bocinas o los AirPods conectados); otras bocinas o AirPlay, después del MVP. | Must | 3 | Las 6 acciones funcionan con la Mac encendida. | OBJ-04 |
| **RF-19** | Tessia consulta los eventos del calendario de hoy, de mañana o de la semana. | Must | 3 | La respuesta coincide con el calendario de iCloud. | OBJ-04 |
| **RF-20** | Tessia crea eventos en el calendario, **con confirmación** antes de guardarlos. | Must | 3 | El evento solo se crea tras un "sí"; aparece en el iPhone. | OBJ-04, RN-01 |
| **RF-21** | Tessia crea, consulta y marca como hechos recordatorios en la app Recordatorios de Apple. | Must | 3 | Los recordatorios creados aparecen y avisan en el iPhone. | OBJ-04 |
| **RF-22** | Si una función necesita la Mac y está apagada o no responde, Tessia lo dice en lugar de fallar en silencio. | Must | 3 | Con el servicio de la Mac detenido, "pon música" → aviso claro. | OBJ-05 |
| **RF-39** | Al despertar, Tessia **pausa** la música que esté sonando; la **reanuda** al cerrarse la ventana de seguimiento (RF-08). No la reanuda si el comando fue pararla o poner otra música. | Must | 3 | Con música sonando, 10 peticiones se transcriben sin texto de la canción y la música se reanuda donde iba; "para la música" y "pon otra canción" no reanudan la anterior. | OBJ-05 |

### 4.6 Luces *(tentativo, sujeto a compra)* y satélite *(opcional)*

| ID | Requisito | Prioridad | Fase | Criterio de aceptación | Origen |
|---|---|---|---|---|---|
| **RF-23** | Tessia prende y apaga luces, cambia brillo y color, por nombre de cuarto, y "apaga todo". | Must | 3 | Las 4 acciones funcionan con el foco Matter en ≤ 1 s después de la respuesta. | OBJ-06 |
| **RF-24** | Un satélite en un cuarto (**por definir** cuál) escucha y responde como la consola, conectado al mismo cerebro. | Could | 2 | Los criterios de la fase 1 se cumplen desde el satélite. | OBJ-09 |
| **RF-25** | Si dos dispositivos oyen el wake word al mismo tiempo, responde solo el que la oyó más fuerte. | Could | 2 | Con dos dispositivos, en 10 llamadas responde uno solo cada vez. | OBJ-09 |
| **RF-26** | Un timer suena en el dispositivo donde se pidió. | Could | 2 | Timer pedido en el satélite suena en el satélite. | OBJ-09 |

### 4.7 Fallas

| ID | Requisito | Prioridad | Fase | Criterio de aceptación | Origen |
|---|---|---|---|---|---|
| **RF-27** | Sin internet, Tessia avisa con un audio pregrabado que no tiene conexión. | Must | 1 | Con el Wi-Fi apagado, tras el wake word se oye el aviso. | Visión §9 |

### 4.8 Después del MVP y fuera de alcance

| ID | Requisito | Prioridad | Fase |
|---|---|---|---|
| **RF-28** | Memoria por persona: Tessia recuerda preferencias y datos que se le piden recordar. | Should | Post (4) |
| **RF-29** | Reconocimiento de quién habla (speaker ID). | Should | Post (4) |
| **RF-30** | Trato y permisos distintos por persona (sin sarcasmo con los papás; visitantes sin datos personales). | Should | Post (4) |
| **RF-31** | Mandar el detalle de una respuesta larga al teléfono. | Should | Post (5) |
| **RF-32** | Proactividad: brief matutino, avisos y rutinas. | Could | Post (5) |
| **RF-33** | Leer y enviar correo, con confirmación. | Could | Post |
| **RF-34** | Modo degradado sin internet con un LLM local, solo para comandos básicos ([ADR-11](03-ARQUITECTURA.md#adr-11--sin-modo-offline-en-el-mvp-respaldo-con-ollama-después)). | Could | Post |
| **RF-35** | Mover y borrar eventos del calendario. | Could | Post |
| **RF-36** | Uso fuera de casa. | Won't | — Visión: futuro |
| **RF-37** | Compras de cualquier tipo. | Won't | — RN-02 |
| **RF-38** | Manejar archivos o ejecutar comandos del sistema. | Won't | — RN-03 |

## 5. Requisitos no funcionales

| ID | Categoría | Requisito | Medición | Origen |
|---|---|---|---|---|
| **RNF-01** | Rendimiento | Latencia desde la última palabra hasta que Tessia empieza a hablar: **p50 ≤ 2.5 s, p90 ≤ 3.5 s** (sin búsqueda web). | Registro por turno en 50 turnos | OBJ-03 |
| **RNF-02** | Rendimiento | Con búsqueda web, la frase inicial suena en ≤ 2.5 s (p50). La respuesta completa: meta **por definir** tras medir. | Registro por turno | RF-17 |
| **RNF-03** | Rendimiento | Wake word "Oye Tessia": detección ≥ 90 % (también con música a volumen normal), ≤ 1 falso despertar por cada 10 h. Resultado del experimento 02 (umbral 0.7): 0.8 falsos por 10 h ✅; detección 88 % en uso real y 60 % con música, aceptada por Emilio (ver OBJ-02). | Experimento 02 | OBJ-02 |
| **RNF-04** | Calidad | WER del STT ≤ 10 % en frases de la casa, incluidas voces de los papás. | Conjunto de grabaciones locales | OBJ-05 |
| **RNF-05** | Privacidad | Sin wake word no sale ni se guarda nada (RF-09). El audio nunca se almacena. | Revisión de código y de red | RN-04, RI-01 |
| **RNF-06** | Seguridad | Tessia solo ejecuta acciones de una lista explícita de herramientas; ninguna ejecuta comandos del sistema ni toca archivos. | Revisión de código; test de la lista de herramientas | RN-03 |
| **RNF-07** | Seguridad | Las claves de API viven solo en el `.env` (fuera del repo). | Revisión del repo | RI-08 |
| **RNF-08** | Disponibilidad | MVP: Tessia funciona mientras la Mac esté encendida y arranca con un comando. 24/7 cuando exista el servidor. | Prueba manual | ADR-08 |
| **RNF-09** | Usabilidad | Español mexicano; no requiere comandos exactos; respuestas claras para los papás. | OBJ-05 y OBJ-07 | Visión §8 |
| **RNF-10** | Mantenibilidad | Tests automatizados de las herramientas internas con cobertura ≥ 80 %; ruff sin errores. | `pytest --cov`, `ruff check` | Visión §8 |
| **RNF-11** | Portabilidad | STT, LLM y TTS se cambian por configuración. El agente corre en macOS y en Linux (en Linux, sin mlx-whisper). | Prueba con proveedores alternos | ADR-04, ADR-08 |
| **RNF-12** | Reproducibilidad | Dependencias fijadas con `uv.lock`. | `uv sync` en limpio | ADR-12 |
| **RNF-13** | Costo | Tessia registra caracteres de TTS, tokens del LLM y búsquedas por día. Desarrollo: ~$0 (planes gratuitos). Presupuesto de uso diario: **por definir**. | Reporte diario | OBJ-08 |

## 6. Reglas de negocio

| ID | Regla |
|---|---|
| **RN-01** | Las acciones que **crean o envían** información en nombre del usuario (crear eventos; a futuro, correo) requieren **confirmación verbal** antes de ejecutarse. |
| **RN-02** | Tessia **nunca compra** nada. Si en el futuro se permite, requerirá autorización explícita en cada compra. |
| **RN-03** | Tessia **nunca borra archivos ni ejecuta comandos** del sistema. |
| **RN-04** | Tessia **solo escucha después de su wake word**; lo demás se descarta en el dispositivo. |
| **RN-05** | En el MVP, **cualquier persona en la casa** puede usar todas las funciones, incluidas calendario y recordatorios. Riesgo aceptado por Emilio el 2026-12-11 (visitantes poco frecuentes); se revisa con speaker ID (RF-29, RF-30). |
| **RN-06** | Un aviso de timer **nunca se pierde**: si Tessia está hablando, espera a terminar su frase y avisa. |
| **RN-07** | Tessia **no usa servicios de pago** que no estén configurados explícitamente en el `.env`. |

## 7. Reglas de información

| ID | Dato | Origen | Almacenamiento y retención | Quién lo ve |
|---|---|---|---|---|
| **RI-01** | Audio del micrófono | Micrófono | Solo en memoria mientras se procesa. **Nunca se guarda.** El audio sin wake word se descarta de inmediato. | Nadie |
| **RI-02** | Transcripciones y respuestas | STT / LLM | En memoria durante la sesión. En los logs **solo en modo desarrollo**, en la Mac, con borrado automático a los **7 días**. | Emilio (logs de desarrollo) |
| **RI-03** | Texto enviado a terceros | Tessia | Anthropic recibe el texto del turno; ElevenLabs, el texto de la respuesta; el servicio de búsqueda, solo la consulta; el servicio de clima, solo el nombre de la ciudad o sus coordenadas, sin datos de la persona. Todos ven la IP de la conexión, como cualquier servidor; no se usa para ubicar a nadie. | Esos proveedores, según sus políticas |
| **RI-04** | Ubicación de la casa | `.env` (`TESSIA_LOCATION`) | Solo en el `.env`, **nunca en el repo**. La del teléfono (fase 5) se pide al momento y no se guarda. | Tessia |
| **RI-05** | Timers | Usuario | En memoria del agente; se pierden si el agente se reinicia. | Cualquiera en casa (RN-05) |
| **RI-06** | Calendario y recordatorios | iCloud | Viven en iCloud; Tessia no guarda copia. | Cualquiera en casa (RN-05) |
| **RI-07** | Métricas de latencia y costo | Tessia | Locales. En producción, sin texto de la conversación. | Emilio |
| **RI-08** | Claves de API | Emilio | Solo en el `.env` de la raíz. | Tessia |

## 8. Casos de uso

### CU-01 — Hacer una pregunta

| Campo | Contenido |
|---|---|
| Actor | Cualquier persona en casa |
| Precondiciones | Tessia encendida, con internet |
| Flujo principal | 1. El usuario dice el wake word. 2. Tessia emite el sonido de despertar. 3. El usuario pregunta. 4. Tessia responde en 1–2 oraciones. 5. Tessia escucha 6 s por si hay seguimiento y vuelve a dormir. |
| Flujos alternos | **4a.** Requiere información actual → dice "Déjame ver…", busca y responde (CU-04). **4b.** No entendió → pide repetir. **4c.** El usuario la interrumpe → se calla y atiende lo nuevo. **4d.** Sin internet → aviso pregrabado. **3a.** El usuario no dice nada o solo saluda → bienvenida grabada y sigue escuchando (RF-41). **5a.** El usuario se despide → despedida grabada y vuelve a dormir (RF-40). |
| Postcondiciones | Nada queda guardado fuera de la sesión (RI-02). |
| Requisitos | RF-01–RF-09, RF-27, RF-40, RF-41 |

### CU-02 — Poner un timer

| Campo | Contenido |
|---|---|
| Actor | Cualquier persona en casa |
| Precondiciones | Tessia despierta |
| Flujo principal | 1. "Pon un timer de 10 minutos para la pasta". 2. Tessia confirma: "Listo, 10 minutos para la pasta". |
| Flujos alternos | **1a.** Sin duración → Tessia pregunta "¿De cuánto tiempo?". **1b.** Ya hay 10 timers o más de 24 h → explica que no puede. |
| Postcondiciones | El timer corre en el agente. |
| Requisitos | RF-11, RF-12 |

### CU-03 — Aviso de un timer

| Campo | Contenido |
|---|---|
| Actor | Tessia (iniciado por el sistema) |
| Precondiciones | Un timer llega a cero |
| Flujo principal | 1. Tessia emite un sonido y dice "Se acabó el timer de la pasta". 2. Repite hasta que el usuario dice "Tessia, ya" o pasa 1 min. |
| Flujos alternos | **1a.** Tessia está hablando → termina su frase y avisa. **1b.** Terminan dos timers a la vez → los menciona juntos. |
| Postcondiciones | El timer se elimina. |
| Requisitos | RF-15, RN-06 |

### CU-04 — Consultar el clima o información actual

Actor: cualquier persona. "¿Va a llover mañana?" → Tessia responde con el clima del lugar de quien pregunta (en la Mac, la casa). "¿Qué clima hace en Monterrey?" → clima de esa ciudad.
"¿Cómo quedó el partido?" → "Déjame ver…" y responde tras buscar. Alterno: el servicio no responde → lo dice. Requisitos: RF-16, RF-17.

### CU-05 — Poner música

Actor: cualquier persona. Precondición: Mac encendida. "Pon música de Natalia Lafourcade" → reproduce. "Pausa", "siguiente", "súbele", "¿qué canción es?".
Alterno: la Mac no responde → aviso (RF-22). Requisitos: RF-18, RF-22.

### CU-06 — Crear un evento o un recordatorio

Actor: cualquier persona. "Agéndame dentista el martes a las 5" → Tessia repite los datos y pregunta "¿Lo agendo?" → "Sí" → lo crea.
"Recuérdame comprar leche mañana a las 9" → lo crea en Recordatorios de Apple. Alterno: el usuario dice "no" → no se crea nada.
Requisitos: RF-20, RF-21, RN-01.

### CU-07 — Controlar las luces *(tentativo)*

Actor: cualquier persona. "Apaga la luz del cuarto", "ponla más tenue", "apaga todo". Requisitos: RF-23.

## 9. Matriz de trazabilidad

Cómo se verifica cada requisito: [`04-PLAN-CALIDAD.md`](04-PLAN-CALIDAD.md#6-verificación-por-requisito). **Auto** = test automatizado (pytest) · **Manual** = prueba manual con voz.

| Objetivo | Requisitos | Casos de uso | Prueba |
|---|---|---|---|
| OBJ-01 | RF-01–RF-15, RF-27, RF-40, RF-41 | CU-01, CU-02, CU-03 | Auto (timers, hora, filtro de STT) + Manual (conversación, wake word) |
| OBJ-02 | RF-06, RNF-03 | CU-01 | Experimento 02 |
| OBJ-03 | RF-02, RNF-01 | CU-01 | Registro de latencia por turno |
| OBJ-04 | RF-16–RF-22, RF-39 | CU-04, CU-05, CU-06 | Auto (herramientas con servicios simulados) + Manual |
| OBJ-05 | RF-01, RF-04, RF-12, RNF-04 | CU-01–CU-06 | Conjunto de 50 peticiones con 3 personas |
| OBJ-06 | RF-23 | CU-07 | Manual |
| OBJ-09 | RF-24–RF-26 | — | Manual |
| OBJ-07 | RNF-09 | Todos | Observación durante 4 semanas |
| OBJ-08 | RNF-13 | — | Reporte de costo diario |

## 10. Historial de cambios

| Fecha | Cambio |
|---|---|
| 2026-12-11 | Primera versión (borrador). |
| 2026-12-12 | Satélites opcionales (fuera del MVP): RF-24–RF-26 pasan a Could; nuevo OBJ-09; OBJ-06 solo el foco. RF-39: pausar la música al despertar y reanudarla al terminar. Tavily (ADR-16) y Open-Meteo (ADR-17) como proveedores; la música suena en la Mac. |
| 2026-12-12 | RF-15: frases equivalentes a "ya" y el recordatorio "por cierto" cuando el usuario pide otra cosa mientras suena un aviso (pedido de Emilio en la prueba manual). |
| 2026-12-12 | RF-40: despedida grabada y volver a dormir al despedirse (pedido de Emilio en la prueba manual). |
| 2026-12-12 | RF-41: bienvenida grabada cuando solo dicen el wake word o solo saludan (pedido de Emilio). |
| 2026-12-12 | RF-40: «nada» y «ya nada» cuentan como despedida y se detectan sin LLM (prueba manual de Emilio). |
| 2026-12-14 | RF-03: solo el wake word interrumpe a Tessia mientras piensa o habla; los ruidos (un estornudo) la cortaban (prueba manual de Emilio, [ADR-20](03-ARQUITECTURA.md#adr-20--solo-el-wake-word-interrumpe)). |
| 2026-12-14 | RF-04: el criterio es no ejecutar acciones *equivocadas*; con los AirPods los susurros se entienden bien y ejecutarlos es correcto (mediciones de Emilio). |
| 2026-12-18 | RF-06, RF-41, RNF-03 y OBJ-02: el wake word es "Oye Tessia" (experimento 02); OBJ-02 cumple los falsos despertares y se acepta con 88 % de detección. |
| 2026-12-18 | RF-41: la bienvenida espera 2 s en lugar de 1.5 s (pedido de Emilio). |
| 2026-12-19 | RF-16, RI-03, RI-04 y CU-04: diseño del clima con Emilio. Resto del día por defecto, resumen de la semana y hora de la lluvia; la ubicación sale del dispositivo que pregunta (en la Mac, el `.env`) y ya no se deduce por IP. |
