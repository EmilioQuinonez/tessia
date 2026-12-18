"""Graba tomas reales PARA ENTRENAR "Oye Tessia" (experimento 02, ronda 4, §11.13).

Distinto de `record.py`: aquellas tomas solo miden y nunca se usan para entrenar. Estas van en otra carpeta,
`recordings/exp02_entrenamiento/<persona>/` (fuera de git; nunca sale de la Mac).

Igual que `record.py`: Enter para empezar, Enter para terminar. Si se interrumpe, sigue donde se quedó.
En cada toma: 's' salta, 'r' vuelve a grabar la toma anterior.

Uso:
    .venv/bin/python record_train.py                         # Emilio, lista completa (210 tomas, ~30–40 min)
    .venv/bin/python record_train.py --persona mama --corta  # familia, lista corta (40 tomas, ~6 min)
    .venv/bin/python record_train.py --mic 3
"""

from __future__ import annotations

import argparse
import re
import unicodedata

import soundfile as sf

from record import RAIZ_REPO, SAMPLE_RATE, elegir_mic, grabar

DESTINO_BASE = RAIZ_REPO / "recordings" / "exp02_entrenamiento"

# La voz baja va en 1 de cada 4: son las tomas que fallan siempre (§11.12).
TONOS_SOLA = [
    "normal", "en voz baja, casi sin abrir la boca", "cansado", "rápido, de pasada",
    "fuerte, como llamándola desde lejos", "en voz baja, casi susurro", "alargando: «Oyeee, Tessia»",
    "como pregunta: «¿Oye, Tessia?»", "distraído, como mientras haces otra cosa", "en voz baja y rápido",
    "con la voz ronca o recién levantado", "amable, sonriendo",
]
TONOS_PETICION = ["normal", "de corrido, sin pausa después de «Tessia»", "en voz baja", "rápido"]

# Distintas de PETICIONES en record.py para no repetir lo que se usa al medir.
PETICIONES = [
    "¿va a llover mañana?", "sube el volumen", "apaga todo", "¿qué tengo hoy en el calendario?",
    "pausa la música", "ponme una alarma a las siete", "¿cuánto es veinte por quince?",
    "busca una receta de pozole", "siguiente canción", "¿cuánto se hace a Puebla?", "baja la luz",
    "gracias", "¿quién ganó el partido?", "agrega leche a la lista", "¿a qué hora amanece?",
    "pon algo tranquilo", "¿cuánto le queda a la alarma?", "cancela eso", "¿qué temperatura hace?",
    "repite lo último", "ponle pausa", "¿cómo se dice ventana en inglés?", "despiértame a las seis",
    "¿qué es un ornitorrinco?", "prende la luz de la sala",
]

RUIDOS = ["con la tele prendida", "con el ventilador cerca", "con agua corriendo", "con ruido de cocina o trastes"]

# Familia "oye, te…": incluye las 3 de la prueba en vivo (§11.13). NO repetir el anexo A.
NEG_OYE_TE = [
    "Oye, te decía que no.", "Oye, te decía algo.", "Oye, ¿te sirvo?", "Oye, te sirvo más.",
    "Oye, Tesla.", "Oye, te sigo.", "Oye, te cito.", "Oye, te dije.", "Oye, te digo una cosa.",
    "Oye, te llamo al rato.", "Oye, te estaba buscando.", "Oye, ¿te acuerdas?", "Oye, te está sonando el cel.",
    "Oye, te ves cansado.", "Oye, te quiero preguntar algo.", "Oye, te toca a ti.", "Oye, te sale caro.",
    "Oye, te escuché.", "Oye, te seco los trastes.", "Oye, te dejé la comida.",
]
NEG_PARECIDAS = [
    "Oye, Tere.", "Oye, Vanesa.", "Oye, Melisa.", "Oye, Marisa.", "Oye, Clarisa.", "Oye, Tita.",
    "Oye, Estefanía.", "Oye, Teo.", "Oye, ¿tú sí?", "Oye, este día.", "Oye, Esteban.", "Oye, ¿y Sofía?",
    "Hoy es día de pago.", "Oye, ¿qué decías?", "Oye, Tessa.", "Oye, Lety.", "Oye, ¿tienes tiempo?",
    "Oye, Andrea.", "Oye, Nerea.", "Oye, mesera.",
]
NEG_PLATICA = [
    "Oye, ¿ya comiste?", "Oye, ¿dónde dejaste las llaves?", "Oye, ven tantito.", "Oye, mira esto.",
    "¿Qué vamos a cenar?", "Ya me voy a dormir.", "Oye, ¿me pasas el control?", "No sé, tú dime.",
    "Oye, ¿quién llamó?", "Oye, ya llegué.",
]


def lista_completa() -> list[tuple[str, str]]:
    """(conjunto, qué decir) en el orden en que se graban: lo que necesita música o ruido va al final."""
    lista: list[tuple[str, str]] = []
    lista += [("positivas/sola", f"«Oye, Tessia»  — {TONOS_SOLA[i % len(TONOS_SOLA)]}") for i in range(40)]
    lista += [
        ("positivas/peticion", f"«Oye, Tessia, {PETICIONES[i % len(PETICIONES)]}»  — {TONOS_PETICION[i % 4]}")
        for i in range(50)
    ]
    # Cada frase dos veces: una bajito y otra natural.
    lista += [("negativas/oye_te", _negativa(f, i + i // len(NEG_OYE_TE))) for i, f in enumerate(NEG_OYE_TE * 2)]
    lista += [("negativas/parecidas", _negativa(f, i)) for i, f in enumerate(NEG_PARECIDAS)]
    lista += [("negativas/platica", _negativa(f, i)) for i, f in enumerate(NEG_PLATICA)]
    lista += [("positivas/musica", _con_extra(i, "CON MÚSICA en la bocina")) for i in range(30)]
    lista += [("positivas/ruido", _con_extra(i, RUIDOS[(i // 5) % len(RUIDOS)].upper())) for i in range(20)]
    return lista


def lista_corta() -> list[tuple[str, str]]:
    lista: list[tuple[str, str]] = []
    lista += [("positivas/sola", f"«Oye, Tessia»  — {TONOS_SOLA[i % len(TONOS_SOLA)]}") for i in range(15)]
    lista += [
        ("positivas/peticion", f"«Oye, Tessia, {PETICIONES[i % len(PETICIONES)]}»  — {TONOS_PETICION[i % 4]}")
        for i in range(15)
    ]
    lista += [("negativas/oye_te", _negativa(f, i)) for i, f in enumerate(NEG_OYE_TE[:10])]
    return lista


def _negativa(frase: str, i: int) -> str:
    # La mitad bajo y sin articular: así se confundió en la prueba en vivo (§11.7).
    modo = "bajito, rápido y sin articular" if i % 2 == 0 else "natural, como en una plática"
    return f"«{frase}»  — {modo}"


def _con_extra(i: int, condicion: str) -> str:
    extra = "" if i % 2 else f", {PETICIONES[(i * 3) % len(PETICIONES)]}"
    return f"«Oye, Tessia{extra}»  — {condicion}"


def con_nombres(lista: list[tuple[str, str]]) -> list[tuple[str, str, str]]:
    """Numera cada toma dentro de su conjunto: (conjunto, nombre de archivo, qué decir)."""
    cuenta: dict[str, int] = {}
    salida = []
    for conjunto, decir in lista:
        n = cuenta.get(conjunto, 0)
        cuenta[conjunto] = n + 1
        salida.append((conjunto, f"{n:02d}", decir))
    return salida


def nombre_seguro(persona: str) -> str:
    sin_acentos = unicodedata.normalize("NFKD", persona).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9_]", "_", sin_acentos.lower()).strip("_") or "anonimo"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--persona", default="emilio", help="carpeta de quien graba (sin datos personales)")
    parser.add_argument("--corta", action="store_true", help="lista corta para la familia (40 tomas)")
    parser.add_argument("--mic", type=int, default=None)
    args = parser.parse_args()

    destino = DESTINO_BASE / nombre_seguro(args.persona)
    mic = elegir_mic(args.mic)
    import sounddevice as sd

    sr = int(sd.query_devices(mic)["default_samplerate"])
    lista = con_nombres(lista_corta() if args.corta else lista_completa())
    pendientes = [t for t in lista if not (destino / t[0] / f"{t[1]}.wav").exists()]
    print(f"Micrófono: {sd.query_devices(mic)['name']} ({sr} Hz) · destino: {destino}")
    print(f"{len(lista) - len(pendientes)} de {len(lista)} tomas ya grabadas. Ctrl+C para salir cuando quieras.")
    print("Di solo la frase; no importa si te equivocas en el tono, lo que cuenta es la variedad.\n")

    avisos = {"positivas/musica": "🎵 Pon música con letra a volumen normal en una bocina (no en los AirPods).",
              "positivas/ruido": "🔊 Ahora con ruido de la casa: cada 5 tomas te digo cuál (tele, ventilador, agua, cocina)."}
    avisado: set[str] = set()
    anterior: tuple[str, str, str] | None = None
    n = 0
    cola = list(pendientes)
    while cola:
        conjunto, nombre, decir = cola[0]
        if conjunto in avisos and conjunto not in avisado:
            input(f"\n{avisos[conjunto]} Enter cuando esté listo.")
            avisado.add(conjunto)
        print(f"[{n + 1}/{len(pendientes)}] {conjunto}  ·  di: {decir}")
        respuesta = input("   Enter para grabar ('s' salta, 'r' repite la anterior): ").strip().lower()
        if respuesta == "s":
            cola.pop(0)
            n += 1
            continue
        if respuesta == "r" and anterior is not None:
            (destino / anterior[0] / f"{anterior[1]}.wav").unlink(missing_ok=True)
            cola.insert(0, anterior)
            anterior = None
            n -= 1
            continue
        audio = grabar(mic, sr)
        if audio.size < SAMPLE_RATE * 0.3:
            print("   Muy corta, otra vez.")
            continue
        (destino / conjunto).mkdir(parents=True, exist_ok=True)
        sf.write(destino / conjunto / f"{nombre}.wav", audio, SAMPLE_RATE, subtype="PCM_16")
        with open(destino / "tomas.tsv", "a", encoding="utf-8") as indice:
            indice.write(f"{conjunto}/{nombre}.wav\t{decir}\n")
        anterior = cola.pop(0)
        n += 1
    print(f"\nListo. Grabaciones en {destino}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nPausado. Vuelve a correrlo para seguir donde te quedaste.")
