"""Pasa a escogidas.json las viñetas ya escogidas en ../../decisiones_vinetas.json.

decisiones_vinetas.json es la fuente: ahí queda qué versiones se vieron, cuál se escogió y por qué
(lo escribe ../../decidir.py). Este programa solo traduce cada escogida a la ruta de su imagen, para
que componer.py la ponga en la página:
  "s3121"    ->  ../arte/c04_p1.2/c04_p1.2_s3121_gris.png
  "r s3374"  ->  ../arte/c04_p10.1/c04_p10.1r_s3374_gris.png     (versión de un reintento: misma
                                                                    carpeta, nombre con «r»)
  "r2 s3198" ->  ../arte/c04_p4.1/c04_p4.1r2_s3198_gris.png      (segundo reintento)
Si la decisión lleva "acabado": "noche", se usa la versión con el tono de noche (..._noche.png); con
"acabado": "retoque", la retocada (..._retoque.png; ver ../../acabado/).

Lo que ya se haya ajustado a mano en escogidas.json (foco, zoom) se conserva; solo cambia la ruta.
Avisa si falta una imagen. No toca las viñetas sin escoger (salen con el marcador gris).

Uso:  python3 sincronizar_escogidas.py
"""

import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
PAG = os.path.dirname(AQUI)
CAP = os.path.dirname(PAG)
DEC = os.path.join(CAP, "decisiones_vinetas.json")
ESC = os.path.join(PAG, "escogidas.json")

dec = json.load(open(DEC, encoding="utf-8"))
esc = json.load(open(ESC, encoding="utf-8")) if os.path.exists(ESC) else {}
nuevo = {
    "_nota": 'Qué imagen va en cada viñeta del capítulo 4 (ruta relativa a esta carpeta). La escribe taller/sincronizar_escogidas.py desde ../decisiones_vinetas.json; a mano solo se ajustan foco y zoom ({"ruta": ..., "foco": [x, y], "zoom": 1.0}).'
}
faltan = []
for vid, d in dec.items():
    if vid.startswith("_") or d.get("estado") != "escogida" or not d.get("escogida"):
        continue
    e = d["escogida"].strip()
    pref = e.split()[0] if len(e.split()) > 1 else ""  # "", "r" o "r2"
    nombre = f"c04_{vid}{pref}"
    semilla = e.split()[-1]
    sufijo = {"noche": "_noche", "retoque": "_retoque"}.get(d.get("acabado"), "_gris")
    ruta = f"../arte/c04_{vid}/{nombre}_{semilla}{sufijo}.png"
    if not os.path.exists(os.path.normpath(os.path.join(PAG, ruta))):
        faltan.append(f"{vid}: {ruta}")
    antes = esc.get(vid)
    nuevo[vid] = {**antes, "ruta": ruta} if isinstance(antes, dict) else ruta

orden = ["_nota"] + sorted(
    [k for k in nuevo if k != "_nota"], key=lambda k: [int(n) for n in k[1:].split(".")]
)
open(ESC, "w", encoding="utf-8").write(
    json.dumps({k: nuevo[k] for k in orden}, ensure_ascii=False, indent=2) + "\n"
)
print(f"{len(nuevo) - 1} viñeta(s) en escogidas.json")
if faltan:
    print("FALTAN imágenes:\n  " + "\n  ".join(faltan))
    sys.exit(1)
