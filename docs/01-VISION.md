# 01 — Visión

| Campo | Valor |
|---|---|
| Estado | 📝 Borrador |
| Última actualización | 2026-12-12 |
| Relacionados | [`CLAUDE.md`](../CLAUDE.md) · [Arquitectura](03-ARQUITECTURA.md) · [Experimento 01](experimentos/01-latencia-voz.md) |

## 1. En una frase

**Tessia es una asistente de voz para la casa, en español mexicano, que es privada, inteligente y se siente
como alguien de la familia.** Hace lo que hace Alexa (luces, música, clima, timers, preguntas), pero la casa
controla lo que escucha y lo que guarda, y razona con un LLM moderno.

## 2. Problema y contexto

### Lo que no funciona de los asistentes comerciales

- **Poco inteligentes.** Alexa y Siri resuelven comandos fijos, pero fallan con preguntas abiertas,
  con frases naturales o con peticiones de varios pasos.
- **Poco personales y poco privados.** El asistente pertenece a la empresa: no se adapta a cada persona de la casa
  y no se sabe con claridad qué se graba ni a dónde va.

### Historia: de Orion (v1) a Tessia (v2)

La v1 (repo `orion`, tag `v1.0-mvp1`) funcionó de punta a punta, con un cliente de voz en Python, un backend en TypeScript
y un LLM local (Ollama `qwen3.5:9b` y luego `qwen2.5:3b`) con 29 comandos de macOS. Llegó a un tope de **arquitectura**:
dos llamadas al LLM por turno, sin streaming real, sin poder interrumpirla, falsos positivos del wake word,
comandos amarrados a la Mac y poca inteligencia. El detalle está en [`CLAUDE.md`](../CLAUDE.md#historia-por-qué-existe-la-v2).

La v2 se rediseñó desde cero. El [experimento 01](experimentos/01-latencia-voz.md) validó que con streaming de punta a punta,
Claude Haiku y ElevenLabs, Tessia responde en ~2.0–2.5 s desde la última palabra y **se percibe inmediata**.

## 3. Propuesta de valor

| Frente a Alexa / Siri | Tessia |
|---|---|
| Comandos rígidos, respuestas limitadas | **Entiende lenguaje natural** y razona (Claude) |
| La empresa decide qué se graba y se guarda | **Privada por diseño**: solo escucha cuando se le habla; lo que no se le dice a ella no se guarda ni sale de casa |
| Igual para todos | **Personal**: personalidad propia y, a futuro, reconoce quién habla y lo recuerda |
| Atada a su ecosistema | **Se adapta a los dispositivos de la casa** (Mac, iPhone, bocinas por cuarto) |
| Voz genérica | **Voz natural** con emociones, en español mexicano |

## 4. Usuarios

La casa tiene **4 personas** más los **visitantes**.

| Usuario | Perfil | Qué necesita de Tessia |
|---|---|---|
| **Emilio** (administrador) | Desarrollador; cómodo con la tecnología | Productividad durante todo el día, control total, configurar a los demás |
| **Jóvenes de la casa** (2) | Cómodos con la tecnología | Música, preguntas, domótica, timers |
| **Papás** (2) | Mayores; menos familiarizados con la tecnología | Usarla **sin que nadie les explique**, como a Alexa: frases naturales, voz clara, respuestas sencillas, tolerancia a errores al hablar |
| **Visitantes** | Ocasionales, desconocidos para Tessia | Cosas básicas (luces, música, clima, preguntas) **sin acceso a datos personales** de la familia |

## 5. Usos principales

En orden de importancia según Emilio (2026-12-11):

1. **Domótica**: prender y apagar luces (primer dispositivo: un foco Matter).
2. **Preguntas generales**: cualquier duda, conversación breve, e información actual (noticias, resultados) con búsqueda web.
3. **Clima**.
4. **Música** (Apple Music).
5. **Timers, recordatorios y agenda**: planeados desde la arquitectura ([ADR-15](03-ARQUITECTURA.md#adr-15--recordatorios-en-la-app-de-apple-por-ahora)).

## 6. Personalidad

- **Cálida y seria, con humor**, y **un poco sarcástica a veces**, sin pasarse.
- Habla español mexicano natural, en respuestas cortas (1–2 oraciones).
- **Pendiente**: cómo se dirige a cada persona ("jefe", "señor", por su nombre…). Como la usa toda la familia, el trato debería
  poder ser **distinto para cada persona** (por ejemplo, sin sarcasmo con los papás o con visitantes). Depende del speaker ID.

## 7. Alcance

### MVP: "usarla todo el día en casa como a una Alexa"

| Incluido | Fase del roadmap |
|---|---|
| Agente de voz con conversación natural e interrupciones | 1 |
| Hora, fecha y timers | 1 |
| Wake word "Tessia" (desde el modo consola) | 1 |
| Clima, búsqueda de información actual, música, calendario y recordatorios | 3 |
| Luces (Home Assistant + foco Matter), sujeto a compra | 3 |

### Después del MVP

- **Satélites por cuarto (opcionales)**: en hardware no se compite con Alexa o HomePod; el valor de Tessia está en
  la inteligencia, la privacidad y el uso personal en la Mac y el iPhone. Si se compran, el recomendado es una Raspberry Pi
  con micrófono con cancelación de eco ([arquitectura §3](03-ARQUITECTURA.md#3-despliegue-qué-corre-dónde)).
  Un HomePod serviría como bocina (música por AirPlay) y como centro Matter, no como satélite: Apple no permite usar su micrófono.
- Memoria por persona, speaker ID y perfiles de la familia (fase 4).
- App del teléfono, avisos y proactividad (brief matutino, rutinas) (fase 5).
- Correo (leer y enviar, con confirmación).
- Modo degradado sin internet con un LLM local ([ADR-11](03-ARQUITECTURA.md#adr-11--sin-modo-offline-en-el-mvp-respaldo-con-ollama-después)).

### Fuera de alcance (por ahora)

- **Uso fuera de casa.**
- **Compras** de cualquier tipo.
- **Control de archivos o comandos del sistema** en la computadora (borrar, mover, ejecutar).
- Uso comercial o para otras casas.

## 8. Principios de diseño

1. **Privacidad por defecto.** Solo escucha después de su nombre (wake word, que se detecta en el dispositivo).
   Lo que se dice sin llamarla **no se guarda ni se envía** a ningún lado. El audio nunca se almacena.
2. **Segura por diseño.** Nunca compra sin una autorización explícita, nunca borra archivos ni ejecuta comandos peligrosos.
   Las acciones sensibles piden confirmación verbal. Las herramientas solo permiten lo que está explícitamente permitido.
3. **Para toda la familia.** Si los papás necesitan que alguien les explique cómo usarla, es un defecto de diseño.
4. **Inmediata.** Respuestas cortas, que empiezan a sonar en ~2 s, y se puede interrumpir.
5. **Producto primero, portafolio después.** La prioridad es que funcione todos los días en casa.
   Documentación, tests y orden del repo sirven a eso y, de paso, al portafolio.
6. **Portable.** No depende de un hardware ni de un proveedor: STT, LLM y TTS son intercambiables.

## 9. Riesgos principales

| Riesgo | Impacto | Mitigación |
|---|---|---|
| **El wake word "Tessia" no existe como modelo listo**: hay que entrenarlo, y en español | Falsos positivos (como en la v1) o que no despierte | Experimento propio antes de integrarlo; mientras, un modelo preentrenado como sustituto temporal |
| **Visitantes con acceso a datos personales** (calendario, recordatorios) antes del speaker ID | Fuga de información de la familia | Hasta tener speaker ID, las funciones personales solo en dispositivos de Emilio o con confirmación |
| **El STT entiende peor a los papás** (voces mayores, forma de hablar) | No la usan | Probar el STT con sus voces; prompt de vocabulario; pedir repetir con amabilidad |
| **No hay servidor 24/7** todavía | No puede usarse "todo el día" | Agente portable ([ADR-08](03-ARQUITECTURA.md#adr-08--el-agente-no-depende-de-un-hardware-específico)); decidir el servidor antes de la fase 2 |
| **El costo de la voz crece** con 4 personas usándola | Más de lo presupuestado | Respuestas cortas, métrica de caracteres por día, plan de ElevenLabs acorde al uso |
| **Errores del LLM al ejecutar acciones** | Acciones no deseadas | Herramientas con permisos mínimos, confirmación en acciones sensibles |
| **Dependencia de internet** | Sin LLM ni voz | Aviso pregrabado; modo degradado después del MVP |
| **Proyecto de una sola persona** | Avance lento, mantenimiento | Alcance acotado por fases, documentación al día |

## 10. Métricas de éxito del producto

Lo que significa "Tessia funcionó", según Emilio: **usarla todo el día, que atienda bien las peticiones
y que la familia la use como a una Alexa.** Medido así (los valores exactos y las fechas se fijan como objetivos SMART en el SRS):

| Métrica | Qué mide |
|---|---|
| **Uso diario** | Días a la semana que cada persona de la casa la usa |
| **Peticiones resueltas** | % de peticiones que Tessia atiende correctamente al primer intento |
| **Adopción sin ayuda** | Los papás la usan para lo básico sin que nadie les explique |
| **Latencia** | Tiempo desde la última palabra hasta que Tessia empieza a hablar (p50) |
| **Falsos despertares** | Veces al día que se activa sin que la llamen |
| **Costo mensual** | USD/mes en APIs, dentro del presupuesto |
