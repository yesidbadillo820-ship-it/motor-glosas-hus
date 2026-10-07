"""Cuenta piezas (tokens) de prompt y negativo de un trabajo, con el mismo partidor que bloques_p4.3.py.

Uso: venv/bin/python contar.py archivo_trabajo.json
Imprime, por trabajo, cuántos bloques de 75 ocupan el prompt (con la cola de calidad) y el
negativo. Si el negativo ocupa MÁS bloques que el prompt, el lector rellena el prompt con un
bloque vacío y el resumen global del texto sale de ese bloque vacío (ver la nota de p12.2h).
"""

import importlib.util
import json
import os
import sys

spec = importlib.util.spec_from_file_location(
    "bloques", os.path.join(os.path.dirname(os.path.abspath(__file__)), "mapas", "bloques_p4.3.py")
)
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
t = b.tokenizador()
for tr in json.load(open(sys.argv[1], encoding="utf-8")):
    bp = b.bloques(tr["prompt"])
    neg = sum(
        len(t.encode(txt, add_special_tokens=False).tokens)
        for txt, _ in b.partes_con_peso(tr["negative"])
    )
    nbn = -(-neg // 75)
    print(
        f"{tr['id']}: prompt {sum(len(x) for x in bp)} piezas en {len(bp)} bloques · negativo {neg} piezas en {nbn} bloques"
        + ("  <-- ¡el negativo ocupa más bloques!" if nbn > len(bp) else "")
    )
