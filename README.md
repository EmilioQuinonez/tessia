# Tessia

Asistente de voz personal en **español mexicano**, para la casa y la familia: como Alexa, pero con un cerebro
más inteligente, voz natural y la privacidad bajo control. Responde al instante, se puede interrumpir con el
wake word y, mientras duerme, el audio no sale de la computadora.

> **Estado:** `v0.1.0`, fase 1 de 5. Hoy corre como agente de voz en la consola de una Mac con Apple Silicon.
> Detalle en el [roadmap](docs/06-ROADMAP.md) y en el [CHANGELOG](CHANGELOG.md).

## Qué puede hacer hoy

- Conversar por voz sobre cualquier tema, con respuestas cortas que empiezan a sonar en ~3 s.
- Despertar con su wake word, **"Oye Tessia"** (modelo propio), y seguir escuchando 6 s sin repetirlo.
- Callarse a media respuesta cuando dices el wake word, sin que un estornudo o una plática de fondo la corten.
- Decir la hora y la fecha, y manejar timers con nombre y avisos que se repiten hasta que los paras.
- Avisar con una frase grabada cuando no hay internet.

Lo que sigue (fase 3, MVP para el 2027-01-31): clima, búsqueda web, Apple Music, calendario, recordatorios y un foco Matter.

## Por qué una v2

La [v1](https://github.com/EmilioQuinonez/orion) funcionaba de punta a punta, pero llegó a un tope de arquitectura:
dos llamadas al LLM por turno, sin streaming real, sin poder interrumpirla y con los comandos amarrados a la Mac.
La v2 se rehizo con todo en streaming, un LLM en la nube y herramientas desacopladas. La historia completa y las
decisiones están en la [visión](docs/01-VISION.md) y la [arquitectura](docs/03-ARQUITECTURA.md).

## Cómo funciona

```
micrófono → wake word (openWakeWord) → VAD + detector de turnos → STT → LLM + herramientas → TTS → bocina
```

| Pieza | Elección |
|---|---|
| Orquestación de voz | [LiveKit Agents](https://github.com/livekit/agents) (Python) |
| Wake word | openWakeWord, como filtro de la entrada de audio |
| VAD y turnos | Silero VAD + detector de turnos multilingüe |
| STT | mlx-whisper large-v3-turbo (local, Apple Silicon) |
| LLM | Claude Haiku 5.5 con thinking adaptativo y caché de prompts |
| TTS | Kokoro (local) para desarrollar; ElevenLabs para la voz final, con Kokoro de respaldo |

Las latencias medidas, los costos y por qué se eligió cada pieza están en el
[experimento 01](docs/experimentos/01-latencia-voz.md) y en los ADR de la arquitectura.

## Probarla

Necesitas una Mac con Apple Silicon, audífonos (sin cancelación de eco, Tessia se oiría a sí misma por las bocinas)
y una API key de Anthropic.

```bash
brew install uv espeak-ng
git clone https://github.com/EmilioQuinonez/tessia.git
cd tessia
cp .env.example .env          # llena ANTHROPIC_API_KEY

cd agent
uv sync
uv run tessia download-files  # una vez: modelos del detector de turnos
uv run tessia-setup           # una vez: modelos base del wake word y frases grabadas
uv run tessia console         # di "Oye Tessia" y pregúntale algo
```

Guía completa, variables del `.env` y problemas comunes: [`docs/05-SETUP.md`](docs/05-SETUP.md).

## Documentación

| Documento | De qué trata |
|---|---|
| [Visión](docs/01-VISION.md) | Qué es Tessia, para quién y qué queda fuera por ahora |
| [Requisitos (SRS)](docs/02-SRS.md) | Requisitos funcionales y no funcionales del MVP |
| [Arquitectura](docs/03-ARQUITECTURA.md) | Diseño y decisiones (ADR) |
| [Plan de calidad](docs/04-PLAN-CALIDAD.md) | Cómo se prueba cada requisito y qué métricas se registran |
| [Setup](docs/05-SETUP.md) | Instalación y uso |
| [Roadmap](docs/06-ROADMAP.md) | Fases, fechas y estado |
| [Experimentos](docs/experimentos/) | Pruebas con plan, método, resultados y conclusiones |

## Estructura

```
agent/        agente de voz en Python (LiveKit Agents, uv)
docs/         documentación y experimentos
experiments/  código de los experimentos (congelado al terminar)
```

## Licencia

[Apache 2.0](LICENSE). Excepción: el modelo del wake word "Oye Tessia" (`agent/src/tessia/assets/`) es
[CC BY-NC-SA 4.0](agent/src/tessia/assets/LICENSE-wakeword_tessia.md) por los datos con que se entrenó.
