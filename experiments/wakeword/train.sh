#!/usr/bin/env bash
# Entrena un modelo del experimento 02: ./train.sh tessia | oye_tessia
# Otra ronda: POS=oye_tessia NEG=negativos_r2 ./train.sh oye_tessia_r2
# Enlaza las muestras de salidas/clips/ en la estructura que espera openwakeword.train,
# aumenta los datos (ruido + reverberación), calcula los features y entrena. Mide el tiempo de cada paso.
set -euo pipefail
cd "$(dirname "$0")"
# openwakeword.train busca los modelos base dentro del paquete y pip no los instala: se copian de models/
mkdir -p .venv/lib/python3.11/site-packages/openwakeword/resources/models
cp -n ../../models/openwakeword/{melspectrogram,embedding_model}.onnx .venv/lib/python3.11/site-packages/openwakeword/resources/models/ 2>/dev/null || true
modelo="$1"
dir="salidas/entrenamiento/$modelo"
mkdir -p "$dir"
# POS y NEG permiten reutilizar muestras en otra ronda (por defecto: positivas = nombre del modelo)
pos="${POS:-$modelo}"
neg="${NEG:-negativos}"
ln -sfn "$PWD/salidas/clips/$pos/train"   "$dir/positive_train"
ln -sfn "$PWD/salidas/clips/$pos/test"    "$dir/positive_test"
ln -sfn "$PWD/salidas/clips/$neg/train"   "$dir/negative_train"
ln -sfn "$PWD/salidas/clips/$neg/test"    "$dir/negative_test"

paso() { echo "== $1 ($(date +%H:%M:%S))"; local t=$SECONDS; shift; "$@"; echo "== listo en $((SECONDS - t)) s"; }
# Los features solo cuentan si están los 4; si una corrida falló a medias, se borran y se rehacen
# (openwakeword.train se salta el aumento si ya existe el primero, aunque esté incompleto).
if [ ! -f "$dir/negative_features_test.npy" ]; then rm -f "$dir"/*_features_*.npy; fi
paso "aumento de datos y features" .venv/bin/python -W ignore run_train.py --training_config "train_config/$modelo.yml" --augment_clips
paso "entrenamiento" .venv/bin/python -W ignore run_train.py --training_config "train_config/$modelo.yml" --train_model
ls -la "salidas/entrenamiento/$modelo.onnx"
