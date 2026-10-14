"""Mide en LUFS cada opción renderizada por medir.js y calcula cuánto bajar cada una para igualar su ficha.

Cada ficha se lleva a la mediana de sus opciones, sin subir ninguna más de 6 dB (el compresor del
motor las aplastaría). Como el compresor no es lineal, se corre dos o tres vueltas: cada vuelta
renderiza con la ganancia anterior (medir.js la aplica) y la corrige.
Uso: herramientas/venv/bin/python -I medir.py crudo.json lufs.json
"""

import base64
import json
import sys

import numpy as np
import pyloudnorm as pyln

crudo = json.load(open(sys.argv[1]))
med = pyln.Meter(48000)
lufs, pico = {}, {}
for k, b64 in crudo.items():
    x = np.frombuffer(base64.b64decode(b64), dtype=np.float32).reshape(-1, 2).astype(np.float64)
    lufs[k] = float(med.integrated_loudness(x))
    pico[k] = float(20 * np.log10(np.max(np.abs(x)) + 1e-12))
fichas = {}
for k, v in lufs.items():
    fichas.setdefault(k.split("|")[0], {})[k] = v
try:
    previa = json.load(open(sys.argv[2]))["ganancia"]
except (OSError, ValueError, KeyError):
    previa = {}
gan = {}
for fid, ops in fichas.items():
    objetivo = float(np.median(list(ops.values())))
    for k, v in ops.items():
        g = previa.get(k, 1) * 10 ** ((objetivo - v) / 20)
        gan[k] = round(min(g, 10 ** (6 / 20)), 4)
for k in sorted(lufs):
    print(
        f"{k:22s} {lufs[k]:7.1f} LUFS  pico {pico[k]:6.1f} dBFS  -> x{gan[k]:.3f} ({20 * np.log10(gan[k]):+.1f} dB)"
    )
json.dump({"lufs": lufs, "pico": pico, "ganancia": gan}, open(sys.argv[2], "w"), indent=1)
