# 05 — Setup

| Campo | Valor |
|---|---|
| Estado | 📝 Borrador |
| Última actualización | 2026-12-24 |
| Relacionados | [Arquitectura](03-ARQUITECTURA.md) · [Plan de calidad](04-PLAN-CALIDAD.md) · [Roadmap](06-ROADMAP.md) |

Cómo instalar y correr Tessia en la Mac de desarrollo. Hoy solo existe el **agente de voz en consola** (`agent/`);
este documento crece con cada componente.

## 1. Requisitos

| Qué | Versión / detalle | Para qué |
|---|---|---|
| Mac con Apple Silicon | Probado en MacBook Pro M3 Pro, 18 GB | mlx-whisper solo funciona en Apple Silicon |
| Micrófono y bocina | AirPods Pro (la Mac está cerrada en el dock) | Sin cancelación de eco, unas bocinas abiertas harían que Tessia se oiga a sí misma |
| Homebrew | — | Instalar uv y espeak-ng |
| uv | 0.13 o más reciente | Python 3.11 y dependencias ([ADR-12](03-ARQUITECTURA.md#adr-12--uv-para-gestionar-python)) |
| espeak-ng | — | Kokoro lo usa para pronunciar el español |
| Espacio en disco | ~6 GB | Modelos de Whisper, Kokoro y el detector de turnos, más PyTorch |
| Cuenta de Anthropic | Con saldo en la API (no la incluye Claude Pro) | LLM |
| Cuenta de ElevenLabs | Opcional; el plan gratuito basta para desarrollar | Voz final |

## 2. Instalación

```bash
brew install uv espeak-ng

git clone https://github.com/EmilioQuinonez/tessia.git
cd tessia
cp .env.example .env          # y llenar ANTHROPIC_API_KEY (ver §3)

cd agent
uv sync                       # crea agent/.venv con Python 3.11 y todas las dependencias
uv run pre-commit install     # hook: ruff en cada commit
uv run tessia download-files  # una vez: modelos del detector de turnos
uv run tessia-setup           # una vez: modelos base del wake word y frases grabadas (ver abajo)
```

`tessia-setup` descarga los modelos base de openWakeWord a `models/openwakeword/` (el de "Oye Tessia" ya viene en el repo) y genera con ElevenLabs el aviso sin internet,
las despedidas y las bienvenidas en `data/sounds/` (~320 caracteres; solo las que falten; muestra el costo y pide confirmación). Sin `ELEVENLABS_API_KEY`,
Tessia dice esas frases con la voz local. Esos audios no se suben al repo por la licencia del plan gratuito ([ADR-19](03-ARQUITECTURA.md#adr-19--audio-de-elevenlabs-generado-en-la-instalación-fuera-del-repo)).

La primera vez que arranca, el agente descarga también Whisper large-v3-turbo y Kokoro a `models/huggingface/`
(ignorado en git). La descarga solo pasa una vez.

## 3. Variables de entorno

Un solo `.env` en la raíz ([convenciones §7](00-CONVENCIONES.md#7-variables-de-entorno)); la plantilla es [`.env.example`](../.env.example).

| Variable | Obligatoria | Por defecto | Qué hace |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | Sí | — | Clave de la API de Anthropic |
| `LLM_MODEL` | No | `claude-haiku-5-5` | Modelo del LLM |
| `LLM_THINKING` | No | `adaptive` | `adaptive`: Haiku piensa cuando lo necesita · `disabled`: sin thinking (más rápido; para comparar) |
| `LLM_CACHE` | No | `1` | `1`: caché de prompts de 5 min (menos latencia y costo) · `0`: sin caché |
| `STT_PROVIDER` | No | `whisper` | `whisper` (mlx-whisper local, $0) o `scribe` (ElevenLabs Scribe en la nube, ~0.9 s más rápido; solo cobra con Tessia despierta) |
| `TTS_PROVIDER` | No | `kokoro` | `kokoro` (local, $0) o `elevenlabs` (nube, con Kokoro de respaldo) |
| `ELEVENLABS_API_KEY` | Solo con `elevenlabs` o `scribe` | — | Clave de ElevenLabs (con permisos de texto a voz y voz a texto) |
| `ELEVENLABS_VOICE_ID` | No | `EXAVITQu4vr4xnSDxMaL` | Voz de ElevenLabs |
| `TESSIA_TIMEZONE` | No | La del sistema | Zona horaria de la casa para la hora y la fecha (ej. `America/Mexico_City`) |
| `TESSIA_LOCATION` | No | — | Ciudad de la casa para el clima, con el estado completo (ej. `Puebla, Puebla`). Sin ella, Tessia pregunta la ciudad |
| `TESSIA_DEV_LOG` | No | `0` | `1` guarda las transcripciones en `data/dev_logs/` por 7 días (RI-02) |
| `TESSIA_DATA_DIR` | No | `data/` en la raíz | Dónde van las métricas y los logs |

Si falta algo obligatorio, el agente no arranca y dice qué falta.

**Gasto**: con `TTS_PROVIDER=kokoro` la voz es gratis; el LLM cuesta centavos por sesión.
Con `scribe` se gastan créditos de ElevenLabs por lo que se habla con Tessia despierta (dormida no se le manda audio).
Con `elevenlabs` cada respuesta gasta caracteres del plan ([plan de calidad §5.1](04-PLAN-CALIDAD.md#51-la-voz-de-las-pruebas-kokoro-no-elevenlabs)).

## 4. Correr el agente

```bash
cd agent
uv run tessia console
```

- **Despiértala con "Oye Tessia"**. Funciona mejor si primero la despiertas y luego pides, en voz normal (no baja).
  Mientras duerme, nada de lo que se dice sale de la Mac.
- Después de responder, Tessia sigue escuchando **6 s** por si preguntas algo más, sin repetir el wake word.
  Mientras suena el aviso de un timer también escucha: basta con "ya" o "páralo".
- Si solo dices "Oye Tessia" y esperas, o solo saludas ("hola"), Tessia contesta con una bienvenida corta
  y sigue escuchando.
- Para terminar antes, despídete ("gracias, eso es todo", "nos vemos", "ya nada"): Tessia contesta con una despedida corta
  y se duerme de inmediato.
- Habla normalmente; Tessia responde cuando terminas la frase. Puedes interrumpirla hablando.
- Sonidos de estado:

  | Sonido | Significa |
  |---|---|
  | Dos notas subiendo | Te escuchó: despertó |
  | Un golpe corto y suave | Recibió tu frase y está pensando |
  | Dos notas bajando | Dejó de escuchar; hay que volver a decir el wake word |
  | Cuatro notas subiendo | Terminó un timer |
- Qué puedes pedirle hoy: conversar, la hora y la fecha, el clima de la casa o de otra ciudad ("¿va a llover hoy?",
  "¿qué clima hace en Monterrey?"), y timers ("pon un timer de 10 minutos para la pasta",
  "¿cuánto le falta a la pasta?", "cancela todos los timers"). Cuando suena un aviso, "ya" lo detiene.
- `Ctrl+C` para salir.
- Cada turno se registra en `data/metrics/AAAA-MM-DD.jsonl` ([plan de calidad §7](04-PLAN-CALIDAD.md#7-métricas)).

## 5. Tests y lint

```bash
cd agent
uv run pytest            # tests (sin los que gastan dinero) con cobertura
uv run ruff check .      # lint
uv run ruff format .     # formato
```

El hook de pre-commit corre ruff solo en cada commit, y GitHub Actions corre ruff y los tests en cada PR
([plan de calidad §4](04-PLAN-CALIDAD.md#4-ejecución-github-actions-en-cada-pr)).

## 6. Problemas comunes

| Síntoma | Causa probable | Solución |
|---|---|---|
| `ConfigError: Falta ANTHROPIC_API_KEY` | No hay `.env` en la raíz o está vacío | `cp .env.example .env` y llenarlo |
| El primer arranque tarda ~30 s | Kokoro y Whisper se cargan en memoria | Normal; los arranques siguientes son más rápidos |
| Kokoro falla con un error de espeak | Falta espeak-ng | `brew install espeak-ng` |
| Tessia no oye nada | macOS no le dio permiso de micrófono a la terminal | Ajustes del Sistema → Privacidad y seguridad → Micrófono |
| Tessia se oye a sí misma y se interrumpe | Se usan las bocinas de la Mac o de un monitor | Usar AirPods (sin cancelación de eco por ahora) |
| Error con `turn_detector` al arrancar | Faltan los modelos del detector de turnos | `uv run tessia download-files` |
| `Faltan modelos base de openWakeWord` | No se corrió `tessia-setup` | `uv run tessia-setup` |
| No despierta con "Oye Tessia" | Voz baja o dicho muy de corrido con la petición | Decirlo en voz normal y hacer una pausa corta antes de pedir |

## 7. Créditos de datos

- **Clima**: [Open-Meteo](https://open-meteo.com/), con licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  Tessia redondea los datos y los resume. Gratis solo para uso no comercial ([ADR-17](03-ARQUITECTURA.md#adr-17--clima-con-open-meteo)).
- **Ciudades**: [GeoNames](https://www.geonames.org/), a través de Open-Meteo.

## 8. Historial de cambios

| Fecha | Cambio |
|---|---|
| 2026-12-12 | Primera versión: agente en consola. |
| 2026-12-12 | Hora y timers; variable `TESSIA_TIMEZONE`. |
| 2026-12-12 | Wake word, ventana de seguimiento, sonidos de estado y `tessia-setup`. |
| 2026-12-12 | Despedidas pregrabadas en `tessia-setup` (RF-40). |
| 2026-12-12 | Bienvenidas pregrabadas (RF-41). |
| 2026-12-14 | Variables `LLM_THINKING` y `LLM_CACHE`. |
| 2026-12-18 | Wake word "Oye Tessia"; `tessia-setup` solo descarga los modelos base de openWakeWord. |
| 2026-12-19 | Variable `STT_PROVIDER` (Scribe, experimento 04). |
| 2026-12-24 | Clima: variable `TESSIA_LOCATION` y créditos de Open-Meteo y GeoNames (§7). |
