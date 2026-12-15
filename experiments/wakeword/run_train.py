"""Ejecuta `openwakeword.train` en macOS.

El script oficial reparte el cálculo de features entre procesos y les pasa una `lambda`. En Linux funciona
porque los procesos se crean con *fork*; macOS usa *spawn*, que necesita serializar la función y falla.
Aquí se fuerza *fork* y se ejecuta el script tal cual, con los mismos argumentos.

Al final el script convierte el ONNX a TFLite con TensorFlow, que no se instala (no hay versión para
Python 3.11 en ARM y el agente usa ONNX): si falla solo por eso, el ONNX ya quedó guardado y se ignora.

Uso: .venv/bin/python run_train.py --training_config train_config/tessia.yml --augment_clips
"""

import multiprocessing
import runpy

if __name__ == "__main__":
    multiprocessing.set_start_method("fork", force=True)
    try:
        runpy.run_module("openwakeword.train", run_name="__main__", alter_sys=True)
    except ModuleNotFoundError as error:
        if error.name not in ("onnx_tf", "tensorflow"):
            raise
        print("Conversión a TFLite omitida (sin TensorFlow); el modelo ONNX ya está guardado.")
