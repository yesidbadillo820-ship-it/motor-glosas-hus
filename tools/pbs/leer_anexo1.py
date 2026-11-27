"""Lee el Anexo 1 de la Resolución 2765 de 2025 del escaneo firmado (24-11-2026, G-60).

El Anexo 1 («Medicamentos y productos nutricionales financiados con recursos de la
UPC») viene escaneado: el texto sale del reconocimiento de caracteres que trae el
PDF. Esto lo pasa a filas (número, principio activo, financiación, aclaración) y
corrige lo que se puede corregir con reglas. Lo que no, se corrige en
`armar_datos.py` mirando la imagen de la página (y queda anotado).

PARA REHACERLO (por ejemplo, con el plan de beneficios de 2027), en Linux:

    curl -L -o R.pdf https://normograma.com/documentospdf/PDF/R_MSPS_2765_2025.pdf
    pdftotext -bbox-layout -f 35 -l 76 R.pdf anexo1_bbox.html
    python -I tools/pbs/leer_anexo1.py anexo1_bbox.html anexo1_crudo.json
    python -I tools/pbs/leer_anexo1.py --limpiar anexo1_crudo.json anexo1_limpio.json

Las páginas (35 a 76) son las del Anexo 1 en ese PDF; en otra resolución hay que
mirarlas. Después, `tools/pbs/armar_datos.py`.

CÓMO SE LEE UNA FILA. Cada palabra va a la fila cuyo número está más cerca en la
vertical (las celdas vienen centradas). Una celda alta puede soltar un renglón a la
fila vecina:
- la financiación de la sección A1 empieza siempre por «INCLUYE», y lo que quede
  antes se le devuelve a la fila anterior;
- la aclaración se lee por celda entera (25-11-2026, `_aclaraciones_por_celda`):
  los renglones seguidos (a menos de 9,5 puntos) forman una celda, y la celda va a
  la fila más cercana a su centro.

El motor solo afirma filas sin condiciones, así que un renglón suelto en la vecina
la vuelve «con condiciones» (no se afirma), nunca al revés.
"""

from __future__ import annotations

import html
import json
import re
import sys
import unicodedata

PRIMERA_PAGINA = 35
RANGOS = {"A1": (1, 1132), "A2": (1133, 1211), "A3": (1212, 1221), "B": (1222, 1225)}


def palabras_por_pagina(ruta: str) -> list[list[tuple[float, float, float, float, str]]]:
    t = open(ruta, encoding="utf-8").read()
    paginas = re.split(r"<page ", t)[1:]
    salida = []
    for p in paginas:
        ws = [
            (float(a), float(b), float(c), float(d), html.unescape(w))
            for a, b, c, d, w in re.findall(
                r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>',
                p,
            )
        ]
        salida.append(ws)
    return salida


def _sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def unir(ws: list[tuple[float, float, float, float, str]]) -> str:
    """Las palabras de una celda, en orden de lectura (renglón, luego x)."""
    if not ws:
        return ""
    ws = sorted(ws, key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    renglones: list[list] = []
    for w in ws:
        yc = (w[1] + w[3]) / 2
        if renglones and abs(renglones[-1][0] - yc) <= 3.5:
            renglones[-1][1].append(w)
        else:
            renglones.append([yc, [w]])
    partes = []
    for _, r in renglones:
        partes.append(" ".join(x[4] for x in sorted(r, key=lambda w: w[0])))
    return re.sub(r"\s+", " ", " ".join(partes)).strip()


_BANDA: list = []


def encabezado(ws, *nombres):
    """La palabra del encabezado de la tabla (el renglón de «No.») con ese texto."""
    for w in sorted(_BANDA or ws, key=lambda w: (w[1], w[0])):
        if _sin_tildes(w[4]).upper().strip(".:") in nombres:
            return w
    return None


def main() -> None:
    paginas = palabras_por_pagina(sys.argv[1])
    filas: list[dict] = []
    seccion = None
    for i, ws in enumerate(paginas):
        pag = PRIMERA_PAGINA + i
        if not ws:
            continue
        # Las secciones cambian dentro de una página: se parte en tramos por la y
        # del título «SECCIÓN A2/A3/B».
        cortes = []
        for w in ws:
            s = _sin_tildes(w[4]).upper()
            if s in ("SECCION", "SECCIÓN"):
                # la palabra siguiente en el renglón dice cuál
                mismo = sorted(
                    [
                        v
                        for v in ws
                        if abs(((v[1] + v[3]) / 2) - ((w[1] + w[3]) / 2)) < 3 and v[0] > w[0]
                    ],
                    key=lambda v: v[0],
                )
                if mismo:
                    cual = mismo[0][4].strip(".").upper()
                    if cual in ("A1", "A2", "A3", "B"):
                        cortes.append((w[1], cual))
        cortes.sort()
        tramos = []
        y_ini = 0.0
        sec_actual = seccion
        for y, cual in cortes:
            tramos.append((y_ini, y, sec_actual))
            y_ini, sec_actual = y, cual
        tramos.append((y_ini, 10_000.0, sec_actual))
        seccion = sec_actual
        for y0, y1, sec in tramos:
            tramo = [w for w in ws if y0 <= w[1] < y1]
            if sec not in ("A1", "A2", "A3", "B"):
                continue
            nuevas, arriba = leer_tramo(tramo, sec, pag)
            if arriba:
                previas = [f for f in filas if f["seccion"] == sec]
                if previas:
                    ult = max(previas, key=lambda f: f["n"])
                    for k, v in arriba.items():
                        ult[k] = (ult.get(k, "") + " " + v).strip()
                    ult.setdefault("sigue_en_la_pagina", pag)
            filas.extend(nuevas)
    filas.sort(key=lambda f: f["n"])
    json.dump(filas, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(filas), "filas")


# Dentro de una celda de la aclaración, los renglones van a 7-8 puntos; entre una
# celda y la siguiente, a 28 o más (medido en las 33 páginas de la sección A1).
SALTO_ENTRE_CELDAS = 9.5


def _aclaraciones_por_celda(celdas: dict, centros: list[float]) -> None:
    """La aclaración se asigna por celda entera, no renglón por renglón.

    25-11-2026 (P-253): una aclaración alta, centrada en su fila, soltaba sus
    primeros o últimos renglones a la fila vecina. La 348 (DIACEREÍNA), que no
    tiene aclaración, salía con «ADMINISTRATIVO EXCLUIDO DE LA FINANCIACIÓN CON»:
    la cola de la 347 y la cabeza de la 349 (página 46). Aquí los renglones
    seguidos forman una celda, y la celda va a la fila más cercana a su centro.
    """
    palabras = [w for i in celdas for w in celdas[i]["aclaracion"]]
    for i in celdas:
        celdas[i]["aclaracion"] = []
    renglones: list[list] = []
    for w in sorted(palabras, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        yc = (w[1] + w[3]) / 2
        if renglones and abs(renglones[-1][0] - yc) <= 3.5:
            renglones[-1][1].append(w)
        else:
            renglones.append([yc, [w]])
    grupos: list[list] = []
    for yc, ws_ in renglones:
        if grupos and yc - grupos[-1][-1][0] <= SALTO_ENTRE_CELDAS:
            grupos[-1].append((yc, ws_))
        else:
            grupos.append([(yc, ws_)])

    # Dos celdas altas, una encima de la otra, pueden quedar a menos del salto (la
    # 23 y la 24 de la página 36). Una celda está dentro de su fila: un grupo que
    # abarca el centro de dos filas son dos celdas, y se parte en su mayor salto.
    def _partir(g: list) -> list[list]:
        dentro = [c for c in centros if g[0][0] - 2 <= c <= g[-1][0] + 2]
        if len(dentro) < 2 or len(g) < 2:
            return [g]
        saltos = [g[k + 1][0] - g[k][0] for k in range(len(g) - 1)]
        k = max(range(len(saltos)), key=lambda j: saltos[j])
        return _partir(g[: k + 1]) + _partir(g[k + 1 :])

    grupos = [parte for g in grupos for parte in _partir(g)]
    for g in grupos:
        centro = (g[0][0] + g[-1][0]) / 2
        i = min(range(len(centros)), key=lambda k: abs(centros[k] - centro))
        for _, ws_ in g:
            celdas[i]["aclaracion"].extend(ws_)


def leer_tramo(ws, sec: str, pag: int) -> list[dict]:
    if not ws:
        return [], {}
    # El número de la fila: entero solo, en la columna de la izquierda.
    nums = [
        w for w in ws if re.fullmatch(r"\d{1,4}", w[4]) and w[0] < 120 and 1 <= int(w[4]) <= 1300
    ]
    if not nums:
        return [], {}
    # El renglón del encabezado: el «No.» de la izquierda, arriba de la primera fila.
    y_primera = min(n[1] for n in nums)
    noes = [w for w in ws if w[4] in ("No.", "No", "N°", "No:") and w[0] < 120 and w[1] < y_primera]
    _BANDA.clear()
    if noes:
        no = max(noes, key=lambda w: w[1])
        yc_no = (no[1] + no[3]) / 2
        _BANDA.extend(w for w in ws if abs((w[1] + w[3]) / 2 - yc_no) <= 14)
    # Encabezados para las columnas.
    if sec == "A1":
        h_fin = encabezado(ws, "FINANCIACION")
        h_acl = encabezado(ws, "ACLARACION")
        if not h_fin or not h_acl:
            return [], {}
        incluye = [w[0] for w in ws if w[4] == "INCLUYE"]
        x_fin = min([h_fin[0] - 12] + [x - 2 for x in incluye if x > h_fin[0] - 40])
        x_acl = h_acl[0] - 25
        cols = {
            "principio_activo": (0, x_fin),
            "financiacion": (x_fin, x_acl),
            "aclaracion": (x_acl, 10_000),
        }
    elif sec == "A2":
        h_pa = encabezado(ws, "PRINCIPIOS")
        h_fin = encabezado(ws, "FINANCIACION")
        if not h_pa or not h_fin:
            return [], {}
        x_atc_fin = h_pa[0] - 10
        x_fin = h_fin[0] - 15
        cols = {
            "atc": (0, x_atc_fin),
            "subgrupo": (x_atc_fin, x_fin),
            "financiacion": (x_fin, 10_000),
        }
    elif sec == "A3":
        h_fin = encabezado(ws, "FINANCIACION")
        h_cri = encabezado(ws, "CRITERIO")
        if not h_fin or not h_cri:
            return [], {}
        x_fin = h_fin[0] - 12
        x_cri = h_cri[0] - 15
        cols = {"grupo": (0, x_fin), "financiacion": (x_fin, x_cri), "criterio": (x_cri, 10_000)}
    else:  # B
        h_pa = encabezado(ws, "PRINCIPIO")
        h_fin = encabezado(ws, "FINANCIACION")
        h_acl = encabezado(ws, "ACLARACION")
        if not h_pa or not h_fin or not h_acl:
            return [], {}
        cols = {
            "codigo": (0, h_pa[0] - 10),
            "principio_activo": (h_pa[0] - 10, h_fin[0] - 12),
            "financiacion": (h_fin[0] - 12, h_acl[0] - 25),
            "aclaracion": (h_acl[0] - 25, 10_000),
        }
    y_num = min(n[1] for n in nums)
    vocab = (
        "FINANCIACION",
        "UPC",
        "ACLARACION",
        "SUBGRUPO",
        "REFERENCIA",
        "ACTIVO",
        "ACTIVOS",
        "CRITERIO",
        "NO",
    )
    cab = [w for w in ws if _sin_tildes(w[4]).upper().strip(".") in vocab and w[1] < y_num - 1]
    y_cab = max((w[3] for w in cab), default=0)
    cuerpo = [w for w in ws if w[1] > y_cab + 1 and w not in nums]
    nums = sorted(nums, key=lambda w: w[1])
    lo, hi = RANGOS[sec]
    fuera = [n[4] for n in nums if not (lo <= int(n[4]) <= hi)]
    if fuera:
        print(f"p.{pag} {sec}: números fuera del rango de la sección: {fuera}", file=sys.stderr)
    nums = [n for n in nums if lo <= int(n[4]) <= hi]
    if not nums:
        return [], {}
    centros = [((n[1] + n[3]) / 2) for n in nums]
    celdas: dict[int, dict[str, list]] = {i: {k: [] for k in cols} for i in range(len(nums))}
    arriba: dict[str, list] = {k: [] for k in cols}
    for w in cuerpo:
        yc = (w[1] + w[3]) / 2
        xc = (w[0] + w[2]) / 2
        col = next((k for k, (a, b) in cols.items() if a <= xc < b), None)
        if col is None:
            continue
        if yc < centros[0] - 40:
            arriba[col].append(w)
            continue
        i = min(range(len(nums)), key=lambda k: abs(centros[k] - yc))
        celdas[i][col].append(w)
    if "aclaracion" in cols:
        _aclaraciones_por_celda(celdas, centros)
    salida = []
    for i, n in enumerate(nums):
        fila = {"n": int(n[4]), "seccion": sec, "pagina": pag}
        for k in cols:
            fila[k] = unir(celdas[i][k])
        salida.append(fila)
    arriba_txt = {k: unir(v) for k, v in arriba.items() if v}
    if arriba_txt:
        print(
            f"p.{pag} {sec}: arriba de la primera fila (sigue de la página anterior): {arriba_txt}",
            file=sys.stderr,
        )
    return salida, arriba_txt


if __name__ == "__main__" and sys.argv[1] != "--limpiar":
    main()


# ── Limpieza (se corre aparte: python -I leer_anexo1.py --limpiar crudo.json limpio.json) ──

_SIMBOLOS_MAS = re.compile(r"(?<=\s)[♦■•*◆](?=\s)")


def limpiar_texto(s: str) -> str:
    s = re.sub(r"_+", " ", s or "")
    s = s.replace("“", '"').replace("”", '"').replace("’", "'")
    s = _SIMBOLOS_MAS.sub("+", f" {s} ").strip()
    # El «+» de las combinaciones, mal leído: «-i-», «t-», «4-», «4» suelto, «*» pegado.
    s = re.sub(r"(?<=[A-ZÁÉÍÓÚÑ])\s*-i-\s*(?=[A-ZÁÉÍÓÚÑ])", " + ", s)
    s = re.sub(r"(?<=\s)(?:t-|4-|4)(?=\s+[A-ZÁÉÍÓÚÑ]{3})", "+", s)
    s = re.sub(r"(?<=[A-ZÁÉÍÓÚÑ)])\*(?=\s)", " +", s)

    # Errores de lectura dentro de una palabra en mayúsculas: l→I, 8→B, 0→O.
    def _palabra(m: re.Match) -> str:
        w = m.group(0)
        letras = sum(c.isalpha() for c in w)
        if letras < 3 or not any(c.isupper() for c in w):
            return w
        w2 = re.sub(r"(?<=[A-ZÁÉÍÓÚÑ])[ltfi1](?=[A-ZÁÉÍÓÚÑ])", "I", w)
        w2 = re.sub(r"^l(?=[A-ZÁÉÍÓÚÑ]{2})", "I", w2)
        w2 = re.sub(r"(?<=[A-ZÁÉÍÓÚÑ])[li]+$", lambda m: "I" * len(m.group(0)), w2)
        w2 = re.sub(r"(?<=[A-ZÁÉÍÓÚÑ])8(?=[A-ZÁÉÍÓÚÑ])", "B", w2)
        w2 = re.sub(r"(?<=[A-ZÁÉÍÓÚÑ])0(?=[A-ZÁÉÍÓÚÑ])", "O", w2)
        return w2

    s = re.sub(r"\S+", _palabra, s)
    return re.sub(r"\s+", " ", s).strip()


def limpiar(crudo: list[dict]) -> list[dict]:
    filas = {f["n"]: dict(f) for f in crudo}
    # La financiación de A1 empieza siempre por «INCLUYE»: lo que va antes es el
    # final de la fila anterior (celda de varios renglones centrada).
    for n in sorted(filas):
        f = filas[n]
        if f["seccion"] != "A1":
            continue
        fin = limpiar_texto(f.get("financiacion", ""))
        i = fin.find("INCLUYE")
        if i > 0 and (n - 1) in filas:
            previa = filas[n - 1]
            previa["financiacion"] = (
                limpiar_texto(previa.get("financiacion", "")) + " " + fin[:i]
            ).strip()
            f["financiacion"] = fin[i:]
    salida = []
    for n in sorted(filas):
        f = filas[n]
        g = {"n": n, "seccion": f["seccion"], "pagina": f["pagina"]}
        for k, v in f.items():
            if k in ("n", "seccion", "pagina"):
                continue
            g[k] = limpiar_texto(v) if isinstance(v, str) else v
        salida.append(g)
    return salida


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "--limpiar":
    _filas = limpiar(json.load(open(sys.argv[2], encoding="utf-8")))
    json.dump(_filas, open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(_filas), "filas limpias")
