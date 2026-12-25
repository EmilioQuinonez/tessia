# 04 — Plan de calidad

| Campo | Valor |
|---|---|
| Estado | 📝 Borrador |
| Última actualización | 2026-12-24 |
| Relacionados | [SRS](02-SRS.md) · [Arquitectura](03-ARQUITECTURA.md) · [Roadmap](06-ROADMAP.md) · [Convenciones](00-CONVENCIONES.md) · [Experimento 01](experimentos/01-latencia-voz.md) |

Cómo se verifica que Tessia cumple el [SRS](02-SRS.md): qué se prueba, con qué herramientas, cuándo se corre
cada prueba y cómo se reportan los resultados. Cada criterio de aceptación del SRS tiene aquí su forma de verificarse (§6).

## 1. Principios

1. **Lo que se puede automatizar, se automatiza**: herramientas internas, configuración, filtros y reglas de seguridad.
2. **La voz se prueba con voz**: conversación, wake word, interrupciones y tono se prueban a mano, con un guion (§5).
3. **Las métricas se registran solas**: latencia y costo se guardan en cada turno, sin pasos manuales (§7).
4. **Ningún test automático gasta dinero**: los servicios de pago se simulan. Lo que use APIs reales es opcional,
   muestra el costo estimado y pide confirmación ([convenciones §6](00-CONVENCIONES.md#6-experimentos)).
5. **Ningún test usa datos personales**: ni grabaciones, ni el calendario real, ni la ubicación de la casa.

## 2. Niveles de prueba

| Nivel | Qué cubre | Herramienta | Cuándo corre | Costo |
|---|---|---|---|---|
| **Unitarias** | Timers, hora y fecha, filtro de transcripciones (RF-04), configuración, lista de herramientas permitidas (RNF-06) | pytest | En cada PR (§4) | $0 |
| **Integración simulada** | Herramientas que llaman servicios externos (clima, búsqueda, calendario, servidores MCP) contra respuestas grabadas o servidores falsos | pytest + `respx` (HTTP simulado) | En cada PR (§4) | $0 |
| **Comportamiento del LLM** *(propuesta)* | Que Haiku elija la herramienta correcta y responda corto, con texto (sin voz): "pon un timer" → pregunta la duración | pytest con la marca `llm` | A mano, al cambiar el prompt o las herramientas | Centavos por corrida; se mide al implementarla |
| **Pruebas de voz** | Conversación, wake word, interrupciones, avisos de timers, tono | Guion manual (§5) | Al cerrar una fase o al cambiar el pipeline de voz | $0 en voz: TTS local con Kokoro (§5.1) |
| **Mediciones** | Latencia (RNF-01), WER (RNF-04), costo (RNF-13) | Registro automático por turno + script de reporte (§7) | Siempre que el agente corre | $0 extra |
| **Experimentos** | Wake word propio (RNF-03) | Documento y código propios | Experimento 02 | Según su documento |

### Por qué estos niveles

- **LiveKit Agents se trata como dependencia, no se prueba**: no se escriben tests del VAD, del detector de turnos ni del barge-in;
  se verifican con las pruebas de voz. Los tests se concentran en el código propio (`agent/src/tessia/`).
- **El reloj se inyecta**: los timers reciben el reloj como parámetro en lugar de llamar a `time.time()` directamente,
  para probar vencimientos y tiempos restantes (RF-13, RF-15) sin esperar minutos reales.
- **La marca `llm` es una propuesta**: da una red de seguridad barata para cambios al prompt, pero sus resultados varían
  entre corridas. Se decide al implementarla si vale la pena; mientras, esos criterios se prueban a mano.

## 3. Herramientas

Todas son dependencias de desarrollo de `agent/` (`uv add --dev`), así que quedan fijadas en `uv.lock` (RNF-12).

| Herramienta | Para qué |
|---|---|
| **pytest** | Correr los tests |
| **pytest-asyncio** | Tests de código asíncrono (el agente y los timers son `async`) |
| **pytest-cov** | Cobertura (RNF-10: ≥ 80 % en las herramientas internas) |
| **respx** | Simular llamadas HTTP (Open-Meteo, Tavily) sin red |
| **ruff** | Lint y formato (sustituye a flake8, isort y black) |
| **pre-commit** | Correr ruff automáticamente antes de cada commit (§4) |
| **GitHub Actions** | Correr ruff y pytest en cada PR (§4) |

Marcas de pytest:

| Marca | Significado | ¿Corre por defecto? |
|---|---|---|
| *(sin marca)* | Unitarias e integración simulada | Sí |
| `llm` | Llama a la API real de Anthropic | **No**: `uv run pytest -m llm` |
| `macos` | Necesita macOS (p. ej. mlx-whisper, osascript) | Solo en macOS; en Linux se salta sola |

### 3.1 Idioma y estilo del código

**Decisión (Emilio, 2026-12-12)**: el código en inglés y los comentarios en español.

| Qué | Idioma | Ejemplo |
|---|---|---|
| Identificadores: módulos, clases, funciones, variables, nombres de tests | Inglés, PEP 8 (`snake_case`, `PascalCase` en clases) | `class TimerManager`, `def cancel_timer(name: str)`, `test_rejects_timer_over_24h` |
| Comentarios y docstrings | Español | `"""Cancela el timer por nombre; si hay varios parecidos, pide aclarar."""` |
| Lo que dice o lee Tessia: prompts, frases, mensajes al usuario | Español mexicano | `"Listo, 10 minutos para la pasta."` |
| Mensajes de log y de error internos | Español | `logger.info("Timer vencido: %s", name)` |
| Variables de entorno | Inglés, `UPPER_SNAKE_CASE` | `TTS_PROVIDER=kokoro` |

- **Por qué**: las librerías (LiveKit, el SDK de Anthropic) están en inglés; mezclar idiomas en los identificadores
  hace el código más difícil de leer. Las explicaciones en español siguen al resto del proyecto.
- **Alternativas descartadas**: todo en español (choca con las librerías y con PEP 8 en la práctica) y todo en inglés
  (rompe con la documentación del proyecto, que es en español).
- ruff revisa el formato y la convención de nombres (reglas `N` de PEP 8), no el idioma: eso se revisa en el PR.

**Imports siempre al inicio del módulo, nunca dentro de funciones** (decisión de Emilio, 2026-12-12).

- **Por qué**: LiveKit exige registrar sus plugins (`livekit.plugins.anthropic`, `elevenlabs`) en el hilo principal.
  En la primera prueba manual el agente tronó al arrancar porque esos imports estaban dentro de funciones que corren
  en otro hilo ("Plugins must be registered on the main thread"). Además, con los imports arriba, un error de
  dependencias aparece al arrancar y no a media conversación.
- **Cómo se asegura**: ruff con la regla `PLC0415` (*import-outside-toplevel*); el hook de `git commit` lo bloquea.
  Un test revisa que los plugins queden registrados al importar `tessia.providers`.
- **Costo aceptado**: importar `tessia` carga PyTorch (lo usa Kokoro), así que los tests tardan unos segundos más.
- **Excepciones**: solo con `# noqa: PLC0415` y un comentario que explique por qué. La primera previsible:
  cuando el agente corra en Linux (RNF-11), mlx-whisper no existe ahí y tendrá que importarse según la plataforma.
- Las **descripciones de las herramientas** que recibe el LLM van en español, porque el LLM conversa en español;
  el nombre de la herramienta va en inglés (`set_timer`).

## 4. Ejecución: GitHub Actions en cada PR

**Decisión (Emilio, 2026-12-12)**: los tests y el lint corren en **GitHub Actions** en cada PR hacia `develop` o `main`,
en un runner de **macOS** (Apple Silicon). En la Mac solo queda el hook de ruff al hacer commit.
Reemplaza a la decisión anterior del mismo día ("solo local, con pytest en cada `git push`").

| Opción | A favor | En contra |
|---|---|---|
| Solo local (pytest en cada `git push`) | Nada en la nube | Corre en cada push aunque no haya PR; se puede saltar con `--no-verify`; el portafolio no muestra CI |
| GitHub Actions en Linux | Arranca más rápido | Hay que separar mlx-whisper, que solo existe en macOS |
| **GitHub Actions en macOS** ✅ | Corre solo al abrir o actualizar un PR; instala todo tal cual (mlx-whisper incluido); ✅ visible en cada PR | Un poco más lento al arrancar; depende de la imagen del runner |

**Costo: $0.** El runner estándar de GitHub, también el de macOS, es gratis e ilimitado en repos públicos
([referencia de runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), consultado 2026-12-12).
Los *larger runners* sí se cobran, aun en repos públicos, y no se usan. Si el repo se hiciera privado, cada minuto de macOS
costaría $0.062 USD ([precios](https://docs.github.com/en/billing/reference/actions-runner-pricing), consultado 2026-12-12)
y habría que revisar esta decisión. Ningún test llama APIs de pago (§1).

| Momento | Dónde | Qué corre | Si falla |
|---|---|---|---|
| `git commit` | Mac (hook de pre-commit) | `ruff check --fix` y `ruff format` sobre los archivos cambiados | No se hace el commit |
| Abrir o actualizar un PR | GitHub Actions ([`ci.yml`](../.github/workflows/ci.yml)) | `uv sync --locked`, `ruff check`, `ruff format --check`, `uv run pytest` (sin la marca `llm`) y cobertura ≥ 80 % en `tessia/tools/` (RNF-10) | El PR muestra ❌; no se hace merge hasta corregir |

Para correr los tests antes de abrir el PR: `uv run pytest` en `agent/` ([setup §5](05-SETUP.md#5-tests-y-lint)).

## 5. Pruebas de voz (manuales)

Se hacen con el agente real, AirPods Pro y la Mac en el dock, con un **guion** por fase:
una tabla con cada caso, la frase exacta que se dice, el resultado esperado y el obtenido.

- El guion de cada fase se escribe **antes** de cerrarla, a partir de los criterios de aceptación (§6).
- Los resultados se pegan en el PR que cierra la fase (sección "Cómo se ha probado") y el resumen va al [roadmap](06-ROADMAP.md).
- **No se graba audio** de las pruebas (RI-01). Si se necesita un conjunto de audio (WER, wake word),
  vive en `recordings/` (ignorado en git) y se documenta en su experimento.
- Las pruebas con la familia (OBJ-05, OBJ-07) se hacen con su consentimiento y sin guardar audio.

### 5.1 La voz de las pruebas: Kokoro, no ElevenLabs

**Decisión (Emilio, 2026-12-12)**: las pruebas de voz usan **Kokoro `ef_dora`** (TTS local, el respaldo de [ADR-05](03-ARQUITECTURA.md#adr-05--voz-en-la-nube-elevenlabs-v4-turbo-kokoro-de-respaldo))
para no gastar los caracteres de ElevenLabs. Se elige en el `.env` (`TTS_PROVIDER=kokoro`), sin cambiar código (RNF-11).

| Con Kokoro se verifica | Con Kokoro **no** se verifica |
|---|---|
| Wake word, conversación, interrupciones (RF-01–RF-09) | Qué tan natural suena la voz final |
| Timers, hora y avisos (RF-10–RF-15) | La latencia real del MVP (RNF-01): Kokoro tarda distinto que ElevenLabs |
| Tono y longitud de las respuestas (RF-02, RF-05): dependen del texto, no de la voz | |

- **STT y LLM no cambian**: mlx-whisper es local ($0) y Haiku cuesta centavos por sesión de pruebas.
- **Única excepción, con permiso previo**: la medición final de **OBJ-03** (latencia en 50 turnos) necesita ElevenLabs,
  porque es la voz que se va a usar. Se estima en ~6,000 caracteres (50 turnos × ~120 caracteres por respuesta),
  dentro del plan gratuito (20,000 caracteres al mes). Antes de hacerla se confirman los precios vigentes y se pide confirmación.
- Las métricas guardan `tts_provider` (§7), así que las latencias medidas con Kokoro no se mezclan con las del MVP.

## 6. Verificación por requisito

**Auto** = pytest · **LLM** = marca `llm` (propuesta; mientras, Manual) · **Manual** = guion de voz · **Medición** = §7 · **Revisión** = revisión de código o de red.

### Fase 1 — Agente en consola ([OBJ-01](02-SRS.md#2-objetivos-smart))

| Requisito | Cómo se verifica | Tipo |
|---|---|---|
| RF-01 | 20 preguntas generales con palabras propias; ≥ 18 con sentido | Manual |
| RF-02 | Las mismas 20 respuestas: ≥ 18 con ≤ 2 oraciones, sin listas ni símbolos de formato | LLM / Manual |
| RF-03 | Decir el wake word durante 5 respuestas; Tessia se calla en ≤ 1 s | Manual |
|  | Toser, estornudar y hablar sin el wake word durante 5 respuestas: ninguna se corta | Manual |
|  | Mientras piensa o habla, el filtro solo deja pasar silencio (salvo un aviso de timer) y el wake word la interrumpe | Auto |
| RF-04 | Filtro: transcripciones vacías, de una sílaba o alucinaciones típicas de Whisper ("Gracias por ver el video") se descartan | Auto |
|  | 10 frases dichas muy bajo: ninguna ejecuta una acción distinta de la pedida | Manual |
| RF-05 | Emilio revisa el tono de 20 respuestas | Manual |
| RF-06 | 10 min de conversación cerca del micrófono sin wake word: Tessia no responde | Manual |
|  | Ventana de escucha (despertar, seguimiento, aviso de timer) y filtro del wake word | Auto |
| RF-07 | El sonido de despertar suena en ≤ 300 ms (marca de tiempo en el registro) | Medición |
| RF-08 | Seguimiento a los 4 s se atiende; a los 8 s, no | Manual |
|  | La ventana de 6 s se abre y se cierra en el estado del agente | Auto |
| RF-09 | Dormida, el filtro solo deja pasar silencio y se vuelve a poner si LiveKit cambia la entrada | Auto |
|  | Sin wake word no hay llamadas a STT en la nube, LLM ni TTS (registro de red durante 10 min) | Revisión |
| RF-10 | Hora y fecha en la zona horaria configurada, con un reloj fijo | Auto |
| RF-11 | Crear con y sin nombre; rechazar el 11.º y uno de más de 24 h | Auto |
| RF-12 | "Pon un timer" → pregunta "¿De cuánto tiempo?" | LLM / Manual |
| RF-13 | Tiempo restante con error ≤ 1 s, con reloj inyectado | Auto |
| RF-14 | Cancelar por nombre, todos, y el caso ambiguo | Auto (lógica) + Manual (diálogo) |
| RF-15 | Aviso en ≤ 1 s del vencimiento; se repite hasta 1 min; no interrumpe a media frase (RN-06) | Auto (vencimiento y repetición) + Manual |
| RF-40 | Despedida: se reproduce una frase grabada (o la voz local si falta), Tessia se duerme sin esperar la ventana y el LLM no agrega respuesta; «nada» y «ya nada» solos se detectan sin LLM, salvo con un aviso sonando | Auto |
|  | 10 despedidas dichas con palabras propias: ≥ 9 terminan con la despedida grabada | Manual |
| RF-41 | Silencio tras el wake word → bienvenida; no se encima si el usuario ya habla; «hola» solo corta el turno sin LLM y «hola, ¿qué hora es?» no | Auto |
| RF-27 | Sin conexión: aviso grabado o, si falta, voz local; `tessia-setup` no gasta sin confirmación | Auto |
|  | Con el Wi-Fi apagado, tras el wake word se oye el aviso pregrabado | Manual |
| RNF-05 | Revisión de que ningún módulo escribe audio a disco | Revisión |
| RNF-06 | Test que compara las herramientas registradas contra la lista permitida; falla si aparece una nueva sin agregarla a propósito | Auto |
| RNF-07 | `git grep` de patrones de API keys antes de cada PR; el `.env` está en `.gitignore` | Revisión |
| RNF-10 | `pytest --cov` ≥ 80 % en `tessia/tools/`; `ruff check` sin errores | Auto |
| RNF-11 | Cambiar STT/TTS en el `.env` y repetir 3 casos del guion | Manual |
| RNF-12 | `uv sync` en un clon limpio instala y los tests pasan | Manual |

### Fase 3 — Integraciones (OBJ-04, OBJ-06)

Se detalla al empezar la fase. Línea base:

| Requisitos | Cómo se verifica | Tipo |
|---|---|---|
| RF-16 | Respuestas grabadas de Open-Meteo (con datos inventados) con `respx`: texto para el LLM, horas de lluvia, hoy (temperaturas, cielo y lluvia) sin contar las horas que ya pasaron, ciudad con estado o país, varios resultados (mayor población), ciudad no encontrada, sin `TESSIA_LOCATION`, error y más de 5 s sin respuesta, caché de 10 min | Auto |
|  | Clima de la casa y 3 ciudades (una con nombre repetido, como La Paz) contra un servicio de referencia (por ejemplo, la app del clima del iPhone); "¿cómo está el clima?", "¿va a llover hoy?", "¿mañana?", "¿y la semana?" en 1–2 oraciones | Manual |
| RF-17 | Respuestas grabadas de Tavily (con datos inventados); errores y tiempos de espera del servicio | Auto |
|  | 10 preguntas de la semana | Manual |
| RF-18, RF-21, RF-22 | Servidor MCP de la Mac con osascript simulado; el caso "Mac apagada" | Auto + Manual |
| RF-19, RF-20 | Servidor CalDAV falso; el evento solo se crea tras el "sí" (RN-01) | Auto + Manual (en un calendario de pruebas, no el real) |
| RF-23 | Con el foco Matter, si se compra | Manual |
| RF-39 | Pausar y reanudar con música sonando; "para la música" no reanuda | Manual |
| RNF-02 | Latencia de la frase inicial con búsqueda | Medición |

### Cierre del MVP (OBJ-03, OBJ-05)

| Objetivo | Cómo se verifica |
|---|---|
| OBJ-03 / RNF-01 | Reporte de latencia de 50 turnos reales sin búsqueda: p50 ≤ 2.5 s, p90 ≤ 3.5 s |
| OBJ-05 | Conjunto de 50 peticiones típicas, escrito antes de la prueba, dichas por ≥ 3 personas: ≥ 90 % al primer intento |
| RNF-04 | WER sobre un conjunto de frases de la casa (experimento por definir, con grabaciones locales) |

## 7. Métricas

El agente escribe **una línea JSON por turno** (formato JSON Lines) usando los eventos de métricas de LiveKit Agents.

| Campo | Qué es |
|---|---|
| `ts` | Fecha y hora del turno |
| `eou_ms` | Fin de turno: última palabra → el agente decide que terminaste |
| `transcript_ms` | Última palabra → texto final. **Incluye el silencio del VAD** (~0.55 s); no es lo que tarda el STT |
| `stt_request_ms` | Lo que tarda solo la llamada al STT (en mlx-whisper, la inferencia); comparable con la etapa A del experimento 01 |
| `llm_ttft_ms` | LLM: hasta el primer token (si hay varias llamadas, la primera que generó algo) |
| `tts_ttfb_ms` | TTS: hasta el primer audio |
| `total_ms` | Última palabra → empieza a sonar Tessia (la métrica de RNF-01) |
| `wake_sound_ms` | RF-07: de la detección del wake word a que empieza el sonido de despertar (en el turno que sigue al despertar; no incluye lo que tarda openWakeWord en detectarlo) |
| `tools` | Nombres de las herramientas usadas (sin argumentos) |
| `tts_chars`, `llm_in_tokens`, `llm_out_tokens`, `searches` | Para el costo (RNF-13) |
| `llm_cached_tokens` | Tokens de entrada leídos de la caché de prompts (si es 0 en turnos seguidos, la caché no está funcionando) |
| `llm_empty_replies` | Llamadas al LLM que terminaron sin texto ni herramientas (p. ej. el thinking agotó `max_tokens`); sin contar las anticipadas canceladas |
| `interrupted` | Si el usuario interrumpió (desde ADR-20, con el wake word) |
| `stt_provider`, `tts_provider` | Proveedores usados, para no mezclar mediciones (p. ej. Kokoro en pruebas vs. ElevenLabs) |

- **Valores que no son mediciones se guardan como nulos**: LiveKit recorta a 0 los retrasos de fin de turno cuando sus
  anclas de tiempo quedan desordenadas, y reporta `ttft` = -1 cuando el LLM no generó nada.
- **Turnos sin `eou_ms`**: el VAD detectó el fin del habla, pero LiveKit no cerró el turno (p. ej. el detector de turnos
  esperó a que siguieras hablando, o el audio se descartó por bajo). Hipótesis sin confirmar; no cuentan para RNF-01.
- **Sin texto de la conversación** en estas métricas (RI-07). Las transcripciones solo van al log de desarrollo (RI-02).
- **Dónde**: `data/metrics/AAAA-MM-DD.jsonl` en la Mac (`/data/` ya está en `.gitignore`).
- **Retención propuesta**: métricas sin texto, **90 días** (alcanza para OBJ-07, que mide 4 semanas, y para comparar fases);
  log de desarrollo con texto, 7 días (RI-02).
- **Reporte**: un script en `agent/` calcula p50 y p90 por etapa y el costo estimado por día, con los precios escritos
  en el propio script junto con la fecha en que se consultaron.

## 8. Definición de terminado

Un PR está terminado cuando:

1. El hook de pre-commit (ruff) y el CI del PR (ruff y pytest) pasan.
2. El código nuevo de `tessia/tools/` tiene tests y la cobertura sigue en ≥ 80 %.
3. Los criterios de aceptación de los requisitos que toca se verificaron según la §6, y el PR dice cómo.
4. Los documentos afectados están actualizados ([convenciones §5](00-CONVENCIONES.md#5-cuándo-se-actualiza-cada-cosa)).
5. No incluye secretos, `.env`, modelos ni audio.

Una **fase** está terminada cuando todos sus requisitos Must pasan su verificación y el guion de voz está en el PR de cierre.

## 9. Historial de cambios

| Fecha | Cambio |
|---|---|
| 2026-12-12 | Primera versión (borrador). Decisiones: pruebas solo locales, sin CI; código en inglés y comentarios en español (§3.1); pruebas de voz con Kokoro (§5.1). |
| 2026-12-12 | Imports siempre al inicio del módulo, con la regla `PLC0415` de ruff (§3.1). |
| 2026-12-12 | Los tests pasan de cada `git push` a GitHub Actions en cada PR, en macOS (§4). |
| 2026-12-12 | Verificación de RF-40 (despedida) en §6. |
| 2026-12-19 | Fase 3 en §6: verificación de RF-16 (clima) separada de RF-17. |
| 2026-12-12 | Verificación de RF-41 (bienvenida) en §6. |
| 2026-12-14 | Métricas (§7): `stt_ms` se divide en `transcript_ms` (incluye el silencio del VAD) y `stt_request_ms` (solo el STT); nuevo `llm_empty_replies`; los valores inválidos de LiveKit se guardan como nulos. |
| 2026-12-14 | Verificación de RF-03 en §6: interrumpir con el wake word y que los ruidos no corten la respuesta. |
| 2026-12-14 | Métricas (§7): nuevo `llm_cached_tokens`. |
| 2026-12-14 | Métricas (§7): `wake_sound_ms` (RF-07) e `interrupted` marcado por el wake word. RF-04 en §6: no ejecutar acciones equivocadas. |
| 2026-12-24 | RF-16 en §6: las horas que ya pasaron tampoco cuentan para las temperaturas y el cielo de hoy. |
