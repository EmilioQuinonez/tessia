# 00 — Convenciones de documentación

| Campo | Valor |
|---|---|
| Estado | 📝 Borrador |
| Última actualización | 2026-12-14 |
| Relacionados | [`CLAUDE.md`](../CLAUDE.md) · [plantilla de experimento](experimentos/_plantilla.md) |

Reglas para que todos los documentos de Tessia se vean y se lean igual. Son pocas a propósito:
si una regla estorba más de lo que ayuda, se cambia aquí.

## 1. Qué documentos hay

| Documento | Para qué sirve |
|---|---|
| `00-CONVENCIONES.md` | Este archivo: cómo se escriben los docs |
| `01-VISION.md` | Qué es Tessia, para quién y qué problema resuelve |
| `02-SRS.md` | Objetivos SMART, requisitos, reglas de negocio y de información (ver §8) |
| `03-ARQUITECTURA.md` | Componentes, flujos y decisiones técnicas |
| `04-PLAN-CALIDAD.md` | Cómo se prueba y se mide la calidad |
| `05-SETUP.md` | Cómo instalar y correr el proyecto |
| `06-ROADMAP.md` | Fases y estado |
| `experimentos/NN-nombre.md` | Un experimento (spike): plan, método, resultados y conclusiones |

Además: `CLAUDE.md` (raíz) es el **resumen vivo** del proyecto: visión, stack, estado actual y convenciones.

## 2. Nombres de archivo

- **Documentos principales**: `NN-NOMBRE.md` en mayúsculas, con número de dos dígitos (`03-ARQUITECTURA.md`).
- **Experimentos**: `docs/experimentos/NN-nombre-corto.md` en minúsculas y con guiones (`01-latencia-voz.md`).
  El número se asigna **cuando el experimento empieza**, en el orden en que se hacen, y no se reutiliza aunque se cancele.
  Un experimento solo planeado se menciona por su nombre como "experimento por definir", sin número.
- Archivos auxiliares (plantillas) empiezan con `_` (`_plantilla.md`).

## 3. Encabezado de cada documento

Todo documento empieza con su título y una tabla de metadatos:

```markdown
# NN — Título

| Campo | Valor |
|---|---|
| Estado | 📝 Borrador |
| Última actualización | AAAA-MM-DD |
| Relacionados | enlaces a otros docs, PR o rama |
```

Estados posibles:

| Estado | Significado |
|---|---|
| 📝 Borrador / Planeado | En escritura o aún no empieza |
| 🔬 En curso | Se está trabajando (experimentos) |
| ✅ Vigente / Completado | Refleja la realidad actual |
| 🗄️ Obsoleto | Ya no aplica; indicar qué lo reemplaza |

Los experimentos agregan los campos `Rama`, `Código` y `Equipo de pruebas` (ver la plantilla).

## 4. Cómo se escribe

- **Español**, frases cortas, voz activa. Un término técnico se explica la primera vez que aparece.
- **Fechas absolutas** en formato `AAAA-MM-DD`. Nunca "ayer", "la semana pasada" o "hace poco".
- **Datos externos con fuente y fecha de consulta** (precios, límites, versiones):
  "ElevenLabs v4 Turbo: $0.04 por 1,000 caracteres ([fuente](https://elevenlabs.io/pricing/api), consultado 2026-11-25)".
- **Números con unidad** (`716 ms`, `$6 USD/mes`, `16 GB`). Latencias como mediana (p50) y p90 cuando haya varias mediciones.
- **Tablas para comparar** opciones; listas para pasos; párrafos solo para explicar.
- **Cada decisión con su porqué y las alternativas descartadas.** Un "elegimos X" sin razón no es una decisión documentada.
- **Separar hechos de opiniones**: lo medido va en Resultados; la interpretación, en Observaciones o Conclusiones.
- **Diagramas en Mermaid** dentro del Markdown (GitHub los muestra) o en ASCII si son simples.
- **Bloques de código con lenguaje** (` ```python `, ` ```bash `).
- **El repo es público**: nada de API keys, correos, contraseñas, rutas con datos personales ni grabaciones.

## 5. Cuándo se actualiza cada cosa

| Qué | Cuándo |
|---|---|
| Doc del componente que cambia | En el **mismo PR** que el código (documentation-first: idealmente antes) |
| `CLAUDE.md` | Al cerrar cada tarea grande (experimento, fase, decisión de arquitectura) |
| Campo "Última actualización" | Cada vez que cambia el contenido del documento |
| `06-ROADMAP.md` | Al empezar o terminar una fase |
| `CHANGELOG.md` | En cada PR que cambie lo que Tessia hace (sección «Sin publicar»); al publicar, pasa a la versión nueva |

## 6. Experimentos

1. **Primero el documento**, a partir de [`experimentos/_plantilla.md`](experimentos/_plantilla.md):
   objetivo, candidatos, método, métricas y criterios de éxito. Se revisa antes de escribir código.
2. **Código en `experiments/<nombre>/`** con su README, `.env.example` y `requirements`.
   Es desechable: no se importa desde `agent/` ni se le da mantenimiento.
3. **Gasto controlado**: los scripts que usan APIs de pago muestran llamadas/caracteres y costo estimado, y piden confirmación.
4. **Resultados y conclusiones en el mismo documento**, con la fecha de cada medición.
5. **Al terminar**: estado ✅, código congelado, lo reutilizable se reescribe bien en `agent/` con tests,
   y se actualiza `CLAUDE.md`. Salidas, audios y modelos nunca se suben.

## 7. Variables de entorno

- **Un solo `.env` en la raíz del repo** para todo el proyecto (las API keys son las mismas para todos los componentes),
  con su `.env.example` en la raíz documentando cada variable y qué componente la usa.
- `docker compose` lo lee automáticamente; el código lo carga desde la raíz.
- **Excepción**: los experimentos (`experiments/<nombre>/`) son autocontenidos y desechables, así que llevan su propio
  `.env.example` (al borrarlos no quedan variables huérfanas).
- Variables en `UPPER_SNAKE_CASE`, sin comillas ni espacios alrededor del `=`. El `.env` real nunca se sube.

## 8. Contenido mínimo de cada documento

Identificadores con prefijo y número de dos dígitos para poder referenciarlos y trazarlos entre documentos:
`OBJ-01` (objetivos), `RF-01` (requisitos funcionales), `RNF-01` (no funcionales), `RN-01` (reglas de negocio),
`RI-01` (reglas de información), `CU-01` (casos de uso), `ADR-01` (decisiones de arquitectura).
Un identificador nunca se reutiliza; si algo se elimina, se marca como ~~descartado~~ con la razón.

### 01-VISION

Problema y contexto (incluida la historia de la v1), propuesta de valor, usuarios (personas de la familia),
alcance y fuera de alcance, principios de diseño, riesgos principales y métricas de éxito del producto.

### 02-SRS — Especificación de requisitos de software

1. **Introducción**: propósito del documento, alcance del sistema, definiciones y acrónimos, referencias.
2. **Objetivos SMART** (`OBJ-xx`): cada uno **E**specífico, **M**edible, **A**lcanzable, **R**elevante y con **T**iempo definido.
   Ejemplo: "OBJ-01: Para el 2027-03-31, Tessia responde por voz en ≤ 2.5 s (p50) desde la última palabra del usuario,
   medido en 50 turnos reales en casa."
3. **Descripción general**: perspectiva del producto (diagrama de contexto), funciones principales, tipos de usuario y
   sus características, entorno de operación (dispositivos), restricciones, supuestos y dependencias (servicios externos).
4. **Requisitos funcionales** (`RF-xx`): qué hace el sistema. Cada uno con descripción, prioridad **MoSCoW**
   (Must / Should / Could / Won't), criterio de aceptación verificable y origen (objetivo o caso de uso).
5. **Requisitos no funcionales** (`RNF-xx`): rendimiento (latencia), disponibilidad, seguridad y privacidad,
   usabilidad (voz, español mexicano), mantenibilidad, portabilidad (multi-dispositivo) y costo. Siempre medibles.
6. **Reglas de negocio** (`RN-xx`): políticas que el sistema debe respetar independientemente de la tecnología.
   Ej.: "RN-01: Las acciones que envían información fuera de casa (correo, mensajes) requieren confirmación verbal."
7. **Reglas de información** (`RI-xx`): qué datos se manejan, su origen, formato, validaciones, quién puede verlos,
   retención y borrado. Ej.: "RI-01: Las grabaciones de voz no se almacenan; solo la transcripción, por 30 días."
8. **Casos de uso / historias de usuario** (`CU-xx`): actor, precondiciones, flujo principal, flujos alternos y postcondiciones.
9. **Matriz de trazabilidad**: objetivo → requisito → caso de uso → prueba.

### 03-ARQUITECTURA

Vista general (diagrama de componentes), flujo de un turno de voz, despliegue (qué corre en cada dispositivo),
interfaces entre componentes (proveedores, MCP), datos y almacenamiento, seguridad,
y **decisiones de arquitectura** (`ADR-xx`: contexto, decisión, alternativas, consecuencias), enlazando a los experimentos que las respaldan.

### 04-PLAN-CALIDAD

Estrategia de pruebas (unitarias, integración, de voz/latencia, manuales), herramientas, criterios de aceptación
por requisito (enlazados a `RF`/`RNF`), métricas de calidad y cómo se reportan.

### 05-SETUP

Requisitos de hardware y software, instalación paso a paso, variables de entorno (`.env.example`),
cómo correr cada componente y solución de problemas comunes.

### 06-ROADMAP

Fases con objetivo, entregables, criterio de terminado y estado; enlaces a los PR y experimentos de cada fase.

## 9. Versiones

Se sigue [SemVer](https://semver.org/lang/es/) en la etapa `0.x`, mientras no existe el MVP:

| Cuándo | Versión | Ejemplo |
|---|---|---|
| Se cierra una fase del roadmap | Sube el *minor* | Fase 1 → `v0.1.0`, fase 3 → `v0.2.0` |
| Arreglos publicados entre fases | Sube el *patch* | `v0.1.1` |
| MVP terminado (OBJ del SRS cumplidos) | `v1.0.0` | — |

- **`main` solo recibe versiones**: un PR de `develop` → `main` por versión, con la plantilla. Emilio hace el merge.
- Después del merge: tag `vX.Y.Z` sobre `main` y *release* de GitHub con las notas del `CHANGELOG.md`.
- El [`CHANGELOG.md`](../CHANGELOG.md) se escribe para quien usa o revisa Tessia: qué puede hacer y qué cambió,
  no la lista de commits.
- La v1 (repo `orion`, tag `v1.0-mvp1`) es otro proyecto; esta numeración empieza de nuevo.
