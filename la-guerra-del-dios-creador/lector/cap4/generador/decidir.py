"""(Capítulo 4.) Anota en decisiones_vinetas.json qué versiones se vieron de una viñeta, cuál se escogió y por qué.

Uso:  python3 decidir.py ID "VISTAS" ESCOGIDA ESTADO "RAZÓN"
  ID        p1.1
  VISTAS    las versiones vistas, separadas por coma: "s3121,s3122,s3123" (las de un reintento con r: "r s3121")
  ESCOGIDA  la escogida ("s2112", "r s3121") o "-" si ninguna
  ESTADO    escogida | reintento | pendiente
  RAZÓN     por qué (se AGREGA a la razón anterior, separada por « | »)
El formato es el mismo de cap1-piloto/decisiones_vinetas.json.
"""

import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(AQUI, "decisiones_vinetas.json")
d = (
    json.load(open(P, encoding="utf-8"))
    if os.path.exists(P)
    else {
        "_nota": "Por cada viñeta del capítulo 4: qué versiones se vieron, cuál se escogió y por qué. Las escogió Claude con la delegación del autor (06-10-2026: «confío en ti y que escogerás las mejores»); el autor puede cambiar cualquiera."
    }
)
vid, vistas, escogida, estado, razon = sys.argv[1:6]
v = d.setdefault(vid, {"vistas": [], "escogida": None, "estado": "pendiente", "razon": ""})
for x in [s.strip() for s in vistas.split(",") if s.strip()]:
    if x not in v["vistas"]:
        v["vistas"].append(x)
if escogida != "-":
    if v.get("escogida") and v["escogida"] != escogida:
        v["escogida_antes"] = v["escogida"]
    v["escogida"] = escogida
v["estado"] = estado
v["razon"] = (v["razon"] + " | " if v["razon"] else "") + razon
orden = ["_nota"] + sorted(
    [k for k in d if k != "_nota"], key=lambda k: [int(n) for n in k[1:].split(".")]
)
open(P, "w", encoding="utf-8").write(
    json.dumps({k: d[k] for k in orden}, ensure_ascii=False, indent=1)
)
print(vid, v["estado"], v.get("escogida"))
