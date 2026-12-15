# Experimento 02 — Wake word propio "Tessia" (spike)

| Campo | Valor |
|---|---|
| Estado | 📝 Planeado |
| Rama | `feature/wakeWordTessia` (el plan va en `docs/experimento02WakeWord`) |
| Código | `experiments/wakeword/` |
| Equipo de pruebas | MacBook Pro M3 Pro, 18 GB, macOS — Python 3.11 — micrófono: AirPods Max |
| Fecha de inicio | 2026-12-14 (plan) |

## 1. Objetivo

Entrenar un modelo de openWakeWord para que Tessia despierte con **su nombre** y no con el preentrenado
"hey jarvis" de la fase 1, que solo funciona pronunciado en inglés. Debe cumplir
[OBJ-02](../02-SRS.md#2-objetivos-smart) / RNF-03: **≥ 90 % de detección** (también con música a volumen normal)
y **≤ 1 falso despertar por cada 10 h** de audio de casa.

### Preguntas que debe responder

- ¿Un modelo entrenado solo con voces sintéticas en español (Piper + Kokoro) reconoce la voz real de Emilio?
- ¿"Tessia" sola (2–3 sílabas) se confunde demasiado con palabras comunes? ¿"Oye Tessia" se confunde menos?
- ¿Qué umbral da el mejor equilibrio entre detección y falsos despertares?
- ¿Cuánto tarda entrenar en la Mac y cuánto espacio en disco hace falta?
- ¿El modelo nuevo cuesta lo mismo que "hey jarvis" en el agente (~1.5 ms por pedazo de 80 ms)?

### Fuera de alcance

- **Voces de otras personas de la familia**: la detección se mide solo con la voz de Emilio (decisión del 2026-12-14).
  El resultado no garantiza el mismo desempeño con otras voces; se revisará en la fase 4 (perfiles de familia).
- **Micrófono lejano** (bocina o satélite a varios metros): los AirPods Max captan de cerca. Se probará con los satélites (fase 2).
- **Prueba en vivo de 10 h en casa**: se sustituye por audio público procesado más rápido que el tiempo real (§4.3).
- **Speaker ID** y el modelo verificador por persona de openWakeWord: solo se usan si hace falta (§7).
- **Picovoice Porcupine** u otros motores: se mencionan como alternativa si openWakeWord no cumple, pero no se evalúan aquí.

## 2. Hipótesis

- La detección con voz real llegará al 90 % si las muestras sintéticas tienen suficiente variedad
  (varias voces, velocidades y entonaciones, con ruido y reverberación agregados).
- El riesgo principal son los **falsos despertares**: la documentación de openWakeWord recomienda frases de 3–4 sílabas.
  Esperamos que **"Oye Tessia" tenga menos falsos despertares** que "Tessia" sola, con una detección parecida.
- Entrenar en la Mac es viable: el modelo es pequeño y se entrena sobre embeddings ya calculados.
  Generar las muestras y aumentarlas (agregarles ruido y reverberación) será lo que más tarde.

## 3. Candidatos

| Modelo | Tipo | Notas |
|---|---|---|
| **"Tessia"** | Local, entrenado aquí | La opción preferida si cumple: más corta y natural |
| **"Oye Tessia"** | Local, entrenado aquí | Respaldo: más larga, debería confundirse menos |
| "hey jarvis" (preentrenado) | Local, referencia | Solo para comparar falsos despertares con el mismo audio; su detección no es comparable |

Los dos modelos nuevos se entrenan con el mismo proceso, los mismos datos negativos y la misma configuración.

### 3.1 Generación de muestras sintéticas (positivas)

| Motor | Voces | Variación |
|---|---|---|
| Piper (local) | Las voces en español disponibles (`es_MX`, `es_ES`, `es_AR`; se listan al empezar). Ya está descargada `es_MX-claude-high` | `length_scale` (velocidad), `noise_scale` y `noise_w` (entonación) |
| Kokoro (local) | `ef_dora`, `em_alex`, `em_santa` y **mezclas** de sus embeddings de voz (comprobar que suenan bien) | Velocidad |

- Se prueban varias **grafías** ("Tessia", "Tesia", "Tésia") y se escuchan unas cuantas antes de generar en volumen,
  para descartar las que el TTS pronuncia mal.
- Se generan **frases que contienen el wake word** además de la palabra sola ("Tessia, ¿qué hora es?"),
  porque así se usa.
- **ElevenLabs no se usa** (costo y licencia del plan Free). Solo se consideraría si falta variedad, con aviso de costo y permiso previo.

## 4. Datos de prueba

Todo el audio se queda en la Mac. Las grabaciones de Emilio van en `recordings/exp02/` (fuera de git) y
**nunca se usan para entrenar**, solo para medir. Así la detección mide qué tan bien generaliza el modelo
y no si se memorizó la voz de Emilio.

### 4.1 Detección (positivas reales)

Emilio graba con los AirPods Max, con un script que muestra qué decir y corta cada toma:

| Conjunto | "Tessia" | "Oye Tessia" |
|---|---|---|
| Sin música, la palabra sola | 20 | 20 |
| Sin música, dentro de una petición ("Tessia, pon un timer…") | 20 | 20 |
| Con música a volumen normal en una bocina | 20 | 20 |
| **Total** | **60** | **60** |

Variar el tono (normal, cansado, apurado, en voz baja) y la velocidad entre tomas.

### 4.2 Frases trampa (negativas reales)

Emilio lee una vez cada frase del [anexo A](#anexo-a--frases-trampa) (50 frases con palabras que suenan parecido,
nombres de otros asistentes y frases que causaron falsos positivos en la v1). Se cuenta cuántas despiertan a cada modelo.
Esta lista **no se usa para entrenar**; las negativas parecidas del entrenamiento se generan aparte (§6, paso 3).

### 4.3 Falsos despertares por hora (negativas largas)

**Al menos 10 h** de audio en español que se procesa como archivo, no en vivo. A ~1.5 ms por cada pedazo de 80 ms,
la Mac analiza 10 h en ~10–15 min.

| Fuente | Horas | Para qué |
|---|---|---|
| Podcasts y programas de TV en español mexicano (descargados solo en local) | ~6 h | Conversación y TV, lo más parecido a la casa |
| Common Voice o MLS en español (licencias abiertas) | ~3 h | Muchas voces distintas; se puede repetir la prueba |
| Música con letra en español | ~1 h | RNF-03 pide aguantar música |

Las fuentes exactas (con enlace y fecha de consulta) se anotan en los resultados. Si se usa el conjunto de validación
precalculado de openWakeWord, se reporta aparte (es audio mayormente en inglés).

## 5. Métricas

| Métrica | Definición |
|---|---|
| Detección | % de las grabaciones de §4.1 en que el modelo pasa el umbral, por conjunto (sin música / en petición / con música) |
| Falsos despertares por 10 h | Despertares en el audio de §4.3, normalizados a 10 h. Después de una detección, el detector se reinicia igual que en el agente (`WakeWordDetector.reset`) |
| Frases trampa | Número de frases del anexo A (de 50) que despiertan al modelo |
| Curva de umbral | Detección y falsos despertares por 10 h para umbrales de 0.3 a 0.9 (pasos de 0.05) |
| Costo en el agente | ms por pedazo de 80 ms, mediana (p50) y p90 sobre 1,000 pedazos |
| Costo de entrenar | Tiempo de cada paso (generar, aumentar, entrenar) y GB en disco |

El umbral se elige con la curva y todas las métricas se reportan con ese mismo umbral (el agente usa 0.5 hoy).

## 6. Procedimiento

1. **Entorno**: venv de Python 3.11 en `experiments/wakeword/` con openWakeWord y sus dependencias de entrenamiento,
   Piper y Kokoro. Revisar el espacio en disco (hay ~65 GB libres el 2026-12-14) y descargar los negativos
   precalculados, el ruido de fondo y las respuestas al impulso de cuartos (para simular reverberación) que pide
   el proceso de entrenamiento de openWakeWord. Anotar los tamaños.
2. **Prueba de pronunciación**: generar ~10 muestras por voz y grafía, escucharlas y quedarse con las que suenan bien.
3. **Generar muestras**: positivas por frase (empezar con ~5,000 para iterar rápido; subir si hace falta) y
   negativas parecidas con las mismas voces (palabras como las del anexo A, pero **otra lista**).
4. **Entrenar** "Tessia" y "Oye Tessia" con la misma configuración. Medir tiempos.
5. **Grabar** las positivas reales (§4.1) y las frases trampa (§4.2) con los AirPods Max. Toma ~20 min.
6. **Evaluar** los dos modelos y "hey jarvis" con §4.1–§4.3 y sacar la curva de umbral.
7. **Iterar** si no se cumple (§7), una variable a la vez, anotando cada ronda en los resultados.
8. **Prueba corta en el agente**: copiar el mejor modelo a `models/openwakeword/` y usarlo un rato en la consola.

## 7. Criterios de éxito

| Criterio | Umbral | Tipo |
|---|---|---|
| Detección sin música (§4.1, ambos conjuntos) | ≥ 90 % | Obligatorio (OBJ-02) |
| Detección con música | ≥ 90 % | Obligatorio (RNF-03) |
| Falsos despertares (§4.3) | ≤ 1 por 10 h | Obligatorio (OBJ-02) |
| Frases trampa | ≤ 2 de 50 | Informativo: sirve para comparar los modelos |
| Costo en el agente | ≤ 5 ms por pedazo (p90) | Informativo |

**Elección**: si los dos cumplen, se queda **"Tessia"**. Si solo cumple "Oye Tessia", se elige ese y se actualizan
el SRS (RF-06, RNF-03) y la arquitectura.

**Si ninguno cumple**, en este orden:

1. Más variedad de muestras (más voces o mezclas, más aumentos de ruido y música) y más negativas parecidas.
2. Modelo verificador de openWakeWord con la voz de Emilio. Baja los falsos despertares, pero **solo funciona con
   su voz**: rompe el uso familiar y habría que decidirlo con Emilio.
3. Según el [roadmap](../06-ROADMAP.md#4-riesgos-del-calendario), el MVP cierra con "hey jarvis" y OBJ-02 se reporta
   como no cumplido, con su análisis y la alternativa siguiente (por ejemplo, evaluar Porcupine en otro experimento).

## 8. Organización del código

```
experiments/wakeword/
├── README.md
├── requirements.txt
├── generate_clips.py    # muestras sintéticas con Piper y Kokoro
├── train_config/        # configuración de entrenamiento de cada modelo
├── record.py            # graba positivas y frases trampa (muestra qué decir)
├── evaluate.py          # detección, falsos despertares por hora, frases trampa y curva de umbral
└── salidas/             # muestras, modelos y resultados (ignorado en git)
```

No hace falta `.env.example`: el experimento no usa APIs de pago. El audio de §4.3 y los datos de entrenamiento
se guardan en `salidas/`, fuera de git.

## 9. Privacidad y costos

- **Nada sale de la Mac.** Solo se descargan datos públicos (negativos precalculados, ruido de fondo, audio de §4.3).
- Las grabaciones de Emilio se quedan en `recordings/exp02/`, no se usan para entrenar y se pueden borrar al terminar.
- **Costo: $0** (Piper y Kokoro son locales; ElevenLabs no se usa).
- **Licencias**: revisar la licencia de los datos de entrenamiento (en especial los negativos precalculados) antes
  de publicar el modelo entrenado. Mientras tanto vive en `models/`, que está fuera de git.

## 10. Qué pasa con el experimento al terminar

- Este documento se queda como registro de la decisión.
- El código de `experiments/wakeword/` se congela.
- Si cumple: el modelo sustituye a "hey jarvis" en el agente (`tessia-setup` y la configuración del wake word),
  en un PR aparte con sus tests, y se actualizan el SRS, la arquitectura (ADR-18) y `CLAUDE.md`.

## 11. Resultados

*Pendiente.*

## 12. Conclusiones y recomendación

*Pendiente.*

## Anexo A — Frases trampa

Se leen con naturalidad, como en una plática. No llevan el wake word: **ninguna debería despertar a Tessia**.
Las frases que hablan *de* Tessia ("le pregunté a Tessia") no se incluyen: ahí despertar no sería un error del modelo.

### A.1 Palabras que suenan parecido a "Tessia"

| # | Frase | Parecido |
|---|---|---|
| 1 | Mañana entrego la tesis. | tesis |
| 2 | Teresa ya llegó a la casa. | Teresa |
| 3 | Leticia me marcó en la mañana. | Leticia |
| 4 | ¿Te sirve esta silla? | te sirve |
| 5 | Pásame esa, la de la izquierda. | esa |
| 6 | Vi un Tesla estacionado afuera. | Tesla |
| 7 | Jessica no va a venir hoy. | Jessica |
| 8 | Alicia trajo pastel. | Alicia |
| 9 | Este sí me gusta más. | este sí |
| 10 | Aprieta la tecla de enter. | tecla |
| 11 | La planta necesita agua. | necesita |
| 12 | Está muy tensa la situación. | tensa |
| 13 | Hola, tesoro, ¿cómo te fue? | tesoro |
| 14 | Se cayeron unas tejas del techo. | tejas |
| 15 | Tenía mucho sueño ayer. | tenía |
| 16 | Dice que sí, que mañana viene. | dice sí |
| 17 | Patricia vive en Puebla. | Patricia |
| 18 | Felicia cumple años el sábado. | Felicia |
| 19 | Celia ya se fue a dormir. | Celia |
| 20 | Viajaron a Asia en verano. | Asia |
| 21 | Quiero conocer Venecia. | Venecia |
| 22 | Pásame la taza azul. | taza |
| 23 | Los sábados juega tenis. | tenis |
| 24 | Fue testigo del choque. | testigo |
| 25 | Mi hermana detesta el cilantro. | detesta |
| 26 | Lucía hizo la tarea. | Lucía |
| 27 | Ten, sí te lo presto. | ten, sí |
| 28 | Es tesorera de la escuela. | tesorera |
| 29 | Grecia tiene islas bonitas. | Grecia |
| 30 | Ese sí es el bueno. | ese sí |

### A.2 Con "oye" (para el modelo "Oye Tessia")

| # | Frase | Parecido |
|---|---|---|
| 31 | Oye, Teresa, ¿ya comiste? | oye Teresa |
| 32 | Oye, Leticia, ven tantito. | oye Leticia |
| 33 | Oye, ¿te sirve el cargador? | oye, te sirve |
| 34 | Oye, esa película estuvo buena. | oye, esa |
| 35 | Oye, Jessica, ¿a qué hora sales? | oye Jessica |
| 36 | Oye, tía, ¿quieres café? | oye tía |
| 37 | Oye, este sí está bonito. | oye, este sí |
| 38 | Oye, Alicia, pásame la sal. | oye Alicia |
| 39 | Oye, tesoro, ya llegué. | oye tesoro |
| 40 | Oye, ¿tienes sed? | oye, tienes sed |

### A.3 Otros asistentes

| # | Frase |
|---|---|
| 41 | Alexa, pon música. |
| 42 | Oye Siri, ¿qué hora es? |
| 43 | Ok Google, ¿va a llover? |
| 44 | Hey Jarvis, prende la luz. |

### A.4 Falsos positivos de la v1 y frases comunes

| # | Frase | Origen |
|---|---|---|
| 45 | Te decía que no fueras. | Falso positivo de la v1 ("te decía") |
| 46 | Eso decía mi abuela. | Falso positivo de la v1 ("decía") |
| 47 | ¿Qué estás diciendo? | Frase común |
| 48 | Esta sí es la última vez. | esta sí |
| 49 | Tessa y Sofía fueron al cine. | Tessa |
| 50 | Gracias, sí, ya terminé. | Frase común al final de una plática |

## Historial de cambios

| Fecha | Cambio |
|---|---|
| 2026-12-14 | Plan inicial: dos modelos ("Tessia" y "Oye Tessia"), muestras con Piper y Kokoro, entrenamiento en la Mac, detección solo con la voz de Emilio (AirPods Max), frases trampa y 10 h de audio público procesado sin tiempo real. |
