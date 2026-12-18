"""Sustituto vacío de piper-sample-generator.

`openwakeword.train` importa `generate_samples` siempre, aunque no se use `--generate_clips`.
Aquí las muestras se generan con `generate_clips.py` (voces en español), así que nunca se llama.
"""


def generate_samples(*args, **kwargs):
    raise RuntimeError("Las muestras se generan con generate_clips.py, no con --generate_clips")
