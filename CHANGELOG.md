# Cambios

Todos los cambios importantes de Tessia. Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/);
versiones según [SemVer](https://semver.org/lang/es/) (reglas en [convenciones §9](docs/00-CONVENCIONES.md#9-versiones)).

## [Sin publicar]

### Agregado

- **Clima** (RF-16) con Open-Meteo: cómo está ahorita, lo que queda del día, mañana y la semana, con la hora en que es más
  probable que llueva. Para la casa (`TESSIA_LOCATION` en el `.env`) o cualquier ciudad que se mencione.
- **STT en la nube opcional: ElevenLabs Scribe** (`STT_PROVIDER=scribe`, experimento 04). El turno baja ~0.9 s contra
  mlx-whisper. No se le manda el silencio del filtro del wake word, así que con Tessia dormida no cobra.
  Por defecto sigue mlx-whisper.

### Cambiado

- **Wake word propio: "Oye Tessia"** (experimento 02), en lugar de "hey jarvis". Umbral 0.7: 0.8 falsos despertares
  por cada 10 h y 88 % de detección en uso real. El modelo viene en el repo con licencia CC BY-NC-SA 4.0;
  `tessia-setup` ya solo descarga los modelos base de openWakeWord.
- Si después del wake word nadie habla, la bienvenida espera **2 s** en lugar de 1.5 s (RF-41).

## [0.1.0] — 2026-12-14

Primera versión: **fase 1 del roadmap**, un agente de voz que corre en la consola de la Mac.

### Agregado

- **Conversación por voz en español mexicano** con LiveKit Agents: Silero VAD y detector de turnos,
  mlx-whisper large-v3-turbo como STT local, Claude Haiku 5.5 con thinking adaptativo y caché de prompts,
  y Kokoro como voz local (ElevenLabs opcional, con Kokoro de respaldo).
- **Wake word** con openWakeWord (temporal: "hey jarvis", pronunciado en inglés). Mientras Tessia duerme,
  el audio no sale de la Mac. Ventana de seguimiento de 6 s para seguir hablando sin repetirlo.
- **Interrupción con el wake word**: a media respuesta, el wake word la calla; estornudos, tos o pláticas de fondo no.
- **Hora, fecha y timers** con nombre: consultar, cancelar, avisos que se repiten hasta que los paras
  ("páralo" funciona sin wake word) y un "por cierto" si sonaron mientras pedías otra cosa.
- **Frases grabadas** (`uv run tessia-setup`): bienvenida, despedidas y aviso sin internet. Los saludos y
  despedidas solos se contestan sin llamar al LLM.
- **Sonidos de estado** tipo marimba: despertar, frase enviada y dejar de escuchar.
- **Filtro de transcripciones**: descarta audio demasiado bajo y alucinaciones típicas de Whisper.
- **Métricas por turno sin texto** en `data/metrics/` (latencias de cada etapa, tokens y caracteres para el costo).
- Configuración en un solo `.env` (`.env.example` en la raíz); guía de instalación en `docs/05-SETUP.md`.
- Documentación: visión, SRS, arquitectura (20 ADR), plan de calidad, roadmap y experimento 01 (latencia de voz).
- CI en GitHub Actions (macOS) con ruff y pytest en cada PR.

### Mediciones

- Latencia desde la última palabra hasta que Tessia habla: ~3.3–3.9 s (mediana) con Kokoro en desarrollo.
  STT ~0.7 s, Haiku ~1.5 s al primer token.
- Sonido de despertar: 13–99 ms después de detectar el wake word (meta ≤ 300 ms).

[Sin publicar]: https://github.com/EmilioQuinonez/tessia/compare/v0.1.0...develop
[0.1.0]: https://github.com/EmilioQuinonez/tessia/releases/tag/v0.1.0
