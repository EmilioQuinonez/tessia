# Tessia — Contexto del proyecto (v2)

Asistente de voz personal tipo Jarvis/Alexa en **español mexicano**, para uso en casa y familia.
Autor: Emilio. Toda la documentación se escribe en español. Proyecto también pensado como **portafolio**.

## Visión

Un solo asistente ("Tessia") con un **cerebro central** que **sigue al usuario entre dispositivos**
(Mac, iPhone, PC, bocinas/satélites por cuarto) y se adapta a lo que cada uno puede hacer.
Debe hacer lo que hace Alexa (foco/IoT, música, agenda, correo, recordatorios), con **voz natural**
e interacción tan fluida como Alexa (respuesta inmediata, se puede interrumpir).

Ecosistema del usuario: **Apple/iCloud** principalmente (Google ocasional), **Apple Music**, sin IoT todavía
(comprará un foco **Matter**), sin Home Assistant todavía. Uso fuera de casa: **futuro**, no en el MVP.

## Historia: por qué existe la v2

La v1 (repo `orion`, archivado con tag `v1.0-mvp1`) funcionaba de punta a punta:
cliente Python (WebRTC VAD → Vosk wake word → faster-whisper → ElevenLabs/Kokoro) +
backend Express/TypeScript (Ollama qwen3.5:9b, luego qwen2.5:3b por ser más ligero, 29 comandos macOS vía osascript, Prisma/Postgres, 72 tests).

Llegó a un tope de **arquitectura**, no de calidad de código:

1. **Dos llamadas al LLM por turno** (`detectIntent` en JSON + `generateResponse`) → el doble de latencia y JSON frágil.
2. **El streaming no se aprovechaba**: el backend mandaba tokens, pero el cliente esperaba la respuesta completa y el TTS sintetizaba todo antes de reproducir.
3. **Wake word con Vosk como ASR completo + matching difuso** ("decía", "te decía") → falsos positivos.
4. **Half-duplex**: reproducción bloqueante, sin barge-in (no se puede interrumpir).
5. **Comandos amarrados a la Mac** (osascript) y hardcodeados en prompt + whitelist + switch → no escala.
6. **Inteligencia limitada**: modelo local de 9B, 10 mensajes de historial, un solo usuario, sin memoria.
7. **Dos lenguajes sin beneficio**: la voz ya vivía en Python; el backend TS era solo un proxy.

## Decisiones de la v2

- **Ya no es 100% local ni solo TypeScript.** Prioridades: que sea **inteligente** y que la **voz suene natural**.
- **Local-first, nube cuando vale la pena.** Wake word, VAD, memoria y control de casa → local.
  Razonamiento → LLM en la nube. **Voz (TTS) → nube** (ElevenLabs; ver experimento 01).
  STT → local o nube según el servidor. La privacidad es *controlada*, no absoluta.
- **Núcleo en Python** con **LiveKit Agents** (self-hosted). Resuelve streaming, VAD, turnos, barge-in y
  cancelación de eco, y permite conectar satélites/teléfono/web al mismo "cuarto".
- **Todo en streaming de punta a punta**; respuestas habladas de 1–2 oraciones que empiezan con una frase corta.
- **TypeScript** solo donde aporte: dashboard y, opcionalmente, servidores MCP.
- **Proveedores intercambiables** detrás de interfaces (validado: adaptador propio de mlx-whisper como `stt.STT` de LiveKit).
- **Herramientas**: internas y simples (timers, hora) como funciones nativas del agente; integraciones externas vía **MCP** (no un switch gigante).
- **Cada dispositivo expone sus capacidades**: un **agente en la Mac** (cuando está prendida) ofrece Apple Music y Atajos.
  Lo esencial no depende de la Mac: foco vía Home Assistant (Matter), calendario iCloud vía CalDAV, correo vía IMAP.
  **Recordatorios en la app de Apple vía la Mac por ahora** (no hay CalDAV/API para Recordatorios desde iOS 13; ADR-15);
  **timers propios de Tessia**. El iPhone es cliente, no ejecutor (iOS no permite agentes en segundo plano).
- **Respuesta hablada corta + detalle en pantalla/teléfono** para respuestas largas (mejor UX y menor costo).
- **Acciones sensibles** (correo, etc.) requieren confirmación y, a futuro, speaker ID.

## Stack (validado en `docs/experimentos/01-latencia-voz.md`)

| Pieza | Elección | Notas |
|---|---|---|
| Orquestación de voz | LiveKit Agents 1.9 (Python) | Self-hosted. El plugin de Anthropic exige SDK `anthropic` 1.x |
| VAD + turnos | Silero VAD (silencio mínimo 0.55 s) + detector de turnos multilingüe | Emilio prefiere no ser interrumpido sobre ganar ~250 ms |
| Wake word | openWakeWord ("Tessia") | Entrenar modelo propio (muestras sintéticas en español) |
| STT | **mlx-whisper large-v3-turbo + prompt de vocabulario** (Apple Silicon) o **ElevenLabs Scribe Realtime** (nube, si el servidor es una Raspberry Pi) | Whisper alucina con audio muy bajo → filtrar |
| LLM | **Claude Haiku 5.5** (`claude-haiku-5-5`), thinking adaptativo, effort `low` | ~580 ms a la primera oración |
| TTS principal | **ElevenLabs v4 Turbo** (`eleven_v4_turbo`), voz `EXAVITQu4vr4xnSDxMaL` | ~240 ms, emociones, etiquetas de audio |
| TTS respaldo | Kokoro `ef_dora` (local) | Modo sin internet; Chatterbox y Piper descartados |
| Herramientas | MCP: Home Assistant, calendario, recordatorios, búsqueda, música, "mándame esto al teléfono" | |
| Memoria | Postgres + pgvector | Memoria por persona + resumen diario |
| Speaker ID | Embeddings de voz (ECAPA / pyannote) | Base para permisos (ABAC) |
| Dashboard | TypeScript (Next.js o similar) | Después |

Latencia medida (etapa B): **~2.0–2.5 s** desde la última palabra; se percibe inmediata. Cuello de botella: fin de turno + STT.

## Hardware

- **Servidor 24/7 (pendiente de comprar)**: recomendado **Raspberry Pi 5 + SSD NVMe** con STT en la nube.
  Alternativa futura: **Mac mini M6** (desde $19,999 MXN) con STT local y acceso nativo a Apple. La Mac mini hoy no es opción por presupuesto.
- **PC de escritorio**: Ryzen 5 5600X, 32 GB, RTX 3070 Ti (8 GB VRAM). **No puede estar prendida 24/7.**
- **Desarrollo**: MacBook Pro M3 Pro (18 GB), normalmente **cerrada en un dock** con monitor externo
  → su micrófono interno está apagado; para audio se usan **AirPods Pro**.
- **Satélites** (opcionales, fuera del MVP): recomendado Raspberry Pi + micrófono con cancelación de eco; ESP32-S3 para escalar.
  HomePod solo como bocina/centro Matter (Apple no permite usar su micrófono). iPhone/Watch como clientes.

## Costos estimados (precios consultados el 2026-11-25; detalle en experimento 01 §12.5)

- La **voz es ~85 % del costo**. ElevenLabs: todos los planes incluyen API; v4 Turbo a $0.04 por 1,000 caracteres.
  Free (20k caracteres v4 Turbo/mes, sin licencia comercial) para desarrollar → **Starter $6/mes** (150k, licencia comercial) para uso diario.
- Claude Haiku 5.5: $0.10 / $0.50 por millón de tokens; caché a $0.01 → centavos al mes.
- Total: **~$0 en desarrollo · ~$6/mes uso ligero · ~$25/mes familia intensa.**
- Claude Pro (suscripción) **no** incluye API; la API se paga aparte por uso.

## Roadmap v2

1. **Agente básico** — ✅ agente en consola en `agent/` (fase 1). Falta: cliente web/navegador.
2. *(Opcional, fuera del MVP)* Un satélite en un cuarto. El wake word pasó a la fase 1.
3. Herramientas MCP: Home Assistant, timers, calendario.
4. Memoria + speaker ID + perfiles de familia.
5. App de teléfono + proactividad (brief matutino, avisos, rutinas).

## Estado actual (actualizar al cerrar cada tarea grande)

- **Experimento 01 (voz) completado** e integrado a `develop` (PR #3). Resultados en `docs/experimentos/01-latencia-voz.md`.
- **Convenciones de documentación** en `docs/00-CONVENCIONES.md` (PR #4).
- **Visión** en `docs/01-VISION.md` y **SRS** en `docs/02-SRS.md` (borradores, 2026-12-12): MVP para el **2027-01-31**
  (fase 1 el 2026-12-31), ≥ 10 h/semana; satélites opcionales; búsqueda con Tavily (ADR-16), clima con Open-Meteo (ADR-17);
  la música se pausa al despertar y se reanuda al terminar (RF-39).
- **Arquitectura v2** en `docs/03-ARQUITECTURA.md` (borrador, 20 ADR). Decisiones clave del 2026-12-11:
  - **Sin compra de hardware por ahora**: se desarrolla en la MacBook; el servidor 24/7 se pospone (AWS Free plan solo temporal).
  - **Docker solo para infraestructura** (LiveKit server, Postgres) cuando haga falta; el agente corre nativo en la Mac.
  - **Primer cliente: consola**; el cliente web después.
  - **uv** para gestionar Python en `agent/` (`pyproject.toml` + `uv.lock`); carpetas y módulos en inglés.
  - **Sin modo offline en el MVP**; después, modo degradado con Ollama (`qwen2.5:3b`) solo para comandos básicos.
- **Plan de calidad** en `docs/04-PLAN-CALIDAD.md` y **roadmap** en `docs/06-ROADMAP.md` (borradores, 2026-12-12):
  **CI en GitHub Actions** (macOS, gratis en repo público) con ruff y pytest en cada PR; en la Mac solo ruff en `git commit`;
  ningún test automático gasta dinero (marca `llm` opcional); métricas por turno en `data/metrics/` (JSON Lines, sin texto).
  **Pruebas de voz con Kokoro, no ElevenLabs** (solo la medición final de OBJ-03 usa ElevenLabs, con permiso previo).
- **Fase 1 completada** (2026-12-12, PR #9–#11): agente en consola en `agent/` con uv, mlx-whisper, Haiku y Kokoro por defecto;
  hora y timers (con "por cierto" si suena un aviso mientras se pide otra cosa); wake word envolviendo el `AudioInput`
  de LiveKit (ADR-18) con ventana de 6 s que empieza al terminar Tessia de hablar; sonidos de estado tipo marimba
  generados con numpy; frases grabadas con ElevenLabs en `tessia-setup` (aviso sin internet, despedidas RF-40 y
  bienvenidas RF-41), fuera de git por licencia (ADR-19). Saludos solos y "nada"/"ya nada" se contestan sin LLM.
  Wake word temporal "hey jarvis": solo se activa pronunciado en inglés.
  **Solo el wake word interrumpe** a Tessia mientras piensa o habla (RF-03, ADR-20, 2026-12-14): los ruidos ya no la cortan.
  **Mediciones formales de la fase 1 hechas** (2026-12-14): RF-03, RF-04, RF-06 y RF-07 cumplen; fase 1 cerrada sin pendientes.
  El TTFT de Haiku (~1.5 s con thinking) se midió: se queda thinking adaptativo + caché. La latencia del STT no tenía regresión.
- **Siguientes pasos** (en orden):
  1. **Experimento 02 (wake word) cerrado** e integrado a `develop` (PR #20, 2026-12-18; §12 del doc): el wake word es
     **"Oye Tessia"**, modelo `oye_tessia_r4b_2` (voces de Fish Audio + Piper/Kokoro) con **umbral 0.7**. Falsos despertares
     0.8 por 10 h (cumple, era lo que más importaba); detección en uso real 88 % (meta 90 %), aceptada por Emilio para el
     día a día. En vivo solo "oye, te decía" dicho rápido la despierta.
     **Integración al agente** (2026-12-18, rama `feature/wakeWordOyeTessia`): el modelo vive en el repo como
     `agent/src/tessia/assets/wakeword_tessia.onnx` con licencia **CC BY-NC-SA 4.0** (por los negativos de openWakeWord; Fish es zona gris
     de riesgo bajo, decisión de Emilio), separada del Apache 2.0; `tessia-setup` solo baja los modelos base.
     Pendiente, **discutirlo antes de hacerlo**: **el comando dicho de corrido llega cortado** (el detector avisa
     100–200 ms tarde; idea: guardar ~300 ms de audio y mandarlos al despertar, con prototipo para escuchar).
     Datos del experimento respaldados en la USB "ESLQ" (`Tessia/LEEME.md`, paquetes `.tar`) y borrados de la Mac;
     los negativos de ACAV100M, OpenSLR, Piper y los entornos de `experiments/` se vuelven a descargar si hay que reentrenar.
  **Experimento 03 (Fish Audio como TTS) cerrado** (2026-12-19, `docs/experimentos/03-tts-fish.md`): **descartado**.
  Con el modelo gratuito `s3-pro-free` el primer audio tarda ~1,060 ms (p50, picos de 2.5 s) contra ~240 ms de ElevenLabs;
  `latency_mode="low"` no ayuda. Su STT cobra por tiempo conectado (incluido el silencio), así que no conviene.
  El código vive solo en la rama `experiment/fishTts` (no se integra). La bienvenida ahora espera 2 s (PR #22).
  **Experimento 04 (Scribe en vivo) cerrado** (2026-12-19, `docs/experimentos/04-stt-scribe.md`): `scribe_v3_live`
  entrega el texto ~100 ms después del silencio del VAD (Whisper ~700 ms); en el agente, el turno bajó ~0.9 s (p50) y ~1.1 s con ElevenLabs.
  Entendió bien los comandos, pero escribe mal "Tessia" sin keyterms. Queda como STT para la Pi; en la Mac sigue Whisper.
  **El silencio no cuesta** si no se le manda a Scribe el silencio del wake word (puros ceros): 0 créditos en 23 min dormida,
  comandos completos (§11.4). El STT gasta de los mismos créditos que la voz. **Integrado a `develop` como opción** (`STT_PROVIDER=scribe`; por defecto `whisper`).
  La API key de ElevenLabs ya tiene `user_read`: el gasto por producto sale de `/v1/usage/character-stats`.
  2. **Fase 3 en curso** (adelantada, desde 2026-12-19): clima y búsqueda primero (herramientas internas), luego calendario,
     agente de la Mac y foco. **Diseño del clima** acordado (arquitectura §4.4, ADR-17, RF-16): una herramienta `get_weather`
     que le pasa al LLM clima actual, horas con lluvia y 7 días; responde cómo está y cómo sigue el día, la semana en resumen.
     **La ubicación sale del dispositivo que pregunta**: en la Mac, `TESSIA_LOCATION` del `.env` (por ejemplo "Puebla, Puebla");
     en el teléfono (fase 5), la del teléfono. **Sin geolocalización por IP** (decisión de Emilio).
     **Clima programado** (2026-12-24, rama `feature/weatherTool`, `tools/weather.py`): lo de hoy se calcula solo con las horas
     que faltan. En vivo con Whisper y Kokoro, 5 consultas: p50 5.4 s (4.6 s sin la primera); Emilio lo aceptó por ahora.
     **Pendiente en otra rama, cuando Emilio diga**: (a) el caché del clima usa `time.monotonic`, que en macOS se detiene
     con la Mac dormida (puede dar un clima viejo al despertarla); (b) el historial de la conversación nunca se borra:
     propuesta, empezar de cero tras 30 min sin hablarle. Mientras tanto, reiniciar Tessia cada día.
     Sigue: búsqueda con Tavily (RF-17), que incluye platicar cómo suena "Déjame ver…".
- **En pausa** (sin número hasta que se hagan): Scribe a fondo (keyterms, WER, créditos por minuto) y experimento del agente en Raspberry Pi.
- Aún no existen: `tools/`, `dashboard/` ni `infra/`.

## Estructura del repo

```
tessia/
├── agent/        # Python: LiveKit Agents (voz + cerebro)
├── tools/        # servidores MCP (Python o TS) — por crear
├── dashboard/    # TypeScript (después)
├── experiments/  # spikes desechables (código congelado al terminar; no se importa desde agent/)
├── docs/         # 01-VISION, 02-SRS, 03-ARQUITECTURA, 04-PLAN-CALIDAD, 05-SETUP, 06-ROADMAP
│   └── experimentos/   # NN-nombre.md: plan, método, resultados y conclusiones de cada experimento
├── models/       # modelos descargados (ignorado en git)
├── recordings/   # grabaciones de voz (ignorado en git; nunca salen de la máquina)
└── infra/        # docker-compose: LiveKit, Postgres, etc. — por crear
```

## Convenciones

- **Documentation-first**: escribir/actualizar docs antes o junto con el código.
  Formato y reglas de los documentos: **[`docs/00-CONVENCIONES.md`](docs/00-CONVENCIONES.md)**;
  experimentos nuevos a partir de `docs/experimentos/_plantilla.md`.
- **Experimentos**: primero el documento (objetivo, método, métricas, criterios), luego el código en `experiments/`;
  resultados y conclusiones van al mismo documento. Lo reutilizable se reescribe bien en `agent/` con tests.
- **Git**: Conventional Commits (`feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `style`);
  ramas `main` ← `develop` ← `feature/…` / `fix/…` / `chore/…` (nombres en camelCase, ej. `feature/wakeWordTessia`).
- **Integración siempre por Pull Request** (nunca merge directo), llenando `.github/pull_request_template.md`.
  Emilio hace el merge.
- **Versiones** (SemVer `0.x`, convenciones §9): cada fase cerrada sube el *minor* (fase 1 = `v0.1.0`), el MVP será `v1.0.0`;
  `main` solo recibe versiones (PR `develop` → `main`, tag y release); `CHANGELOG.md` en la raíz.
- **Idioma del código** (decidido 2026-12-12): identificadores en inglés; comentarios, docstrings, logs y lo que dice Tessia en español.
- **Python**: PEP 8 (`snake_case`), type hints, tests con pytest. Entornos con Python 3.11 de Homebrew.
- **TypeScript**: `camelCase`; tablas y columnas de BD en `snake_case`.
- **`.env`**: variables en `UPPER_SNAKE_CASE`, sin comillas; nunca subir `.env`, API keys, modelos ni grabaciones de audio.
- **Gasto en APIs**: los scripts muestran número de llamadas/caracteres y costo estimado y piden confirmación antes de gastar.
- Licencia Apache 2.0.

## Cómo trabajar conmigo (Emilio)

- Prefiero dialogar las decisiones de arquitectura antes de aceptarlas; señala trade-offs y no asumas.
- No empezar a implementar sin mi confirmación cuando todavía estamos definiendo.
- Antes de escribir conclusiones con costos, avisarme para investigar precios a detalle.
