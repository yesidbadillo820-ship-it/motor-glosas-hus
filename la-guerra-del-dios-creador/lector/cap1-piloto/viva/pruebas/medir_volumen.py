#!/usr/bin/env python3
"""Mide cuánta ganancia necesita cada grabación para sonar igual de fuerte que el sonido del motor
al que reemplaza en la versión viva.

Para cada onomatopeya con grabación (y para el viento de fondo):
  1. renderiza el sonido del motor y la grabación por la misma cadena del lector, con
     medir_volumen.js (Chromium, OfflineAudioContext);
  2. mide los dos en LUFS (pyloudnorm);
  3. corrige la ganancia de la grabación y repite, porque el compresor del motor no es lineal.

Al final escribe pruebas/volumen_grabaciones.json e imprime las ganancias que van en
GRABACIONES y AMBIENTE, dentro de puesta_en_escena.py.

Necesita Playwright con Chromium (el de la máquina de la sesión) y: pip install numpy pyloudnorm
Uso:  python3 pruebas/medir_volumen.py      (desde la carpeta viva/; tarda unos 2 minutos)
"""

import base64
import json
import os
import subprocess
import sys
import time

import numpy as np
import pyloudnorm as pyln

AQUI = os.path.dirname(os.path.abspath(__file__))
VIVA = os.path.dirname(AQUI)
PUERTO = "8767"
NODE_PATH = os.environ.get("NODE_PATH", "/opt/node22/lib/node_modules")

# El sonido del motor que suena hoy para cada onomatopeya (familia e intensidad de datos.json).
MOTOR = {
    "fwooom": {"golpes": [["llamarada", 3, "FWOOOM"]]},
    "golpe_sordo": {"golpes": [["golpe", 4, "GRAAAAH"]]},
    "vmmmmm": {"golpes": [["zumbido", 4, "VMMMMM"]]},
    "kachik": {"golpes": [["clic", 4, "KACHIK"]]},
    "zsh": {
        "golpes": [["marcha", 2, "ZSH"], ["marcha", 2, "ZSH"], ["marcha", 3, "ZSH"]],
        "separacion": 0.44,
    },
    # el lector toca el ambiente con nivel 0,55 en un bus de 0,5
    "viento": {"ambiente": "desierto", "nivel": 0.275},
}
ARCHIVOS = {
    "fwooom": ["sonidos/fwooom_2.mp3"],
    "golpe_sordo": ["sonidos/golpe_sordo_1.mp3"],
    "vmmmmm": ["sonidos/vmmmmm_2.mp3"],
    "kachik": ["sonidos/kachik_3.mp3"],
    "zsh": ["sonidos/zsh_3_a.mp3", "sonidos/zsh_3_b.mp3", "sonidos/zsh_3_c.mp3"],
    "viento": ["sonidos/viento_1.mp3"],
}


def medir(gan):
    fichas = []
    for k, m in MOTOR.items():
        bucle = k == "viento"
        fichas.append(
            {
                "id": k,
                "bucle": bucle,
                "opciones": [
                    {"clave": "motor", "sintetico": m},
                    {
                        "clave": "grabacion",
                        "archivos": ARCHIVOS[k],
                        "bucle": bucle,
                        "separacion": m.get("separacion", 0),
                        "ganancia": gan[k],
                    },
                ],
            }
        )
    fj, cj = os.path.join(AQUI, "_fichas.json"), os.path.join(AQUI, "_crudo.json")
    json.dump(fichas, open(fj, "w"))
    subprocess.run(
        [
            "node",
            os.path.join(AQUI, "medir_volumen.js"),
            fj,
            os.path.join(VIVA, "src", "sfx.min.js"),
            cj,
            PUERTO,
        ],
        check=True,
        env=dict(os.environ, NODE_PATH=NODE_PATH),
        stderr=subprocess.DEVNULL,
    )
    crudo = json.load(open(cj))
    os.remove(fj)
    os.remove(cj)
    med = pyln.Meter(48000)
    out = {}
    for clave, b64 in crudo.items():
        x = np.frombuffer(base64.b64decode(b64), dtype=np.float32).reshape(-1, 2).astype(np.float64)
        out[clave] = float(med.integrated_loudness(x))
    return out


def main():
    servidor = subprocess.Popen(
        [sys.executable, "-m", "http.server", PUERTO, "--bind", "127.0.0.1"],
        cwd=VIVA,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(1)
        gan = {k: 1.0 for k in MOTOR}
        for vuelta in range(1, 5):
            L = medir(gan)
            print(f"vuelta {vuelta}:")
            for k in MOTOR:
                motor, grab = L[k + "|motor"], L[k + "|grabacion"]
                print(
                    f"  {k:12s} motor {motor:6.1f} LUFS · grabación {grab:6.1f} LUFS con x{gan[k]:.3f}"
                )
                gan[k] = round(gan[k] * 10 ** ((motor - grab) / 20), 3)
        json.dump(
            {"ganancia": gan, "lufs_ultima_vuelta": L, "fecha": time.strftime("%Y-%m-%d")},
            open(os.path.join(AQUI, "volumen_grabaciones.json"), "w"),
            indent=1,
        )
        print("ganancias para construir.py:", json.dumps(gan))
    finally:
        servidor.terminate()


if __name__ == "__main__":
    main()
