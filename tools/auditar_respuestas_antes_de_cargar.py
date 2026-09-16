"""auditar_respuestas_antes_de_cargar.py — Leer el archivo COMO LO LEERÍA LA EPS.

POR QUÉ EXISTE (16-09-2026). El auditor lo dijo sin rodeos: «y muchas otras que
ya le he pasado muchas veces estos documentos». Tenía razón. Cada vez que
entregaba un archivo con las respuestas del motor, alguien lo revisaba a mano,
encontraba los defectos de ESE archivo, y al siguiente lote se empezaba de cero.
Este bot convierte esa revisión en algo que el auditor corre él mismo, en un
minuto, antes de cargar nada.

QUÉ MIRA. Los defectos que ya costaron plata de verdad, medidos sobre archivos
reales del hospital:

  · NOTA INTERNA RADICADA. El escrito le habla al auditor del HUS en vez de a la
    entidad («valor a confirmar antes de radicar», «pendiente de análisis»,
    «regla del coordinador»). La entidad lo lee como una confesión.
    → 3.620 renglones del cargue del 16-09, $352 millones.

  · GLOSA DE TARIFA SIN UNA SOLA CIFRA. La entidad objeta un valor y el escrito
    contesta con normas sin tocar el valor. Del acta de conciliación del 2 y 3
    de septiembre: 146 renglones, $211.374.401, CERO levantados, y el motivo más
    repetido del auditor de la EPS fue «NO SE ANEXA TARIFA INSTITUCIONAL».

  · CONTRADICCIÓN ENTRE RENGLONES DEL MISMO PAGADOR. En el cargue del 16-09 al
    Dispensario le salieron 26 renglones diciendo que el contrato 440-DIGSA está
    vigente y 11 diciendo que no existe contrato. El que sea falso tumba al otro.

  · FRASE ROTA. Nombre de la entidad mutilado, preposición colgando, oración sin
    verbo. No pierde la glosa sola, pero le quita credibilidad a lo que sí está
    bien.

QUÉ NO HACE. No inventa un veredicto donde no hay defecto: un renglón sin
defectos sale como «LEVANTAMIENTO POSIBLE», no como «ganada». Si el escrito está
bien redactado y aun así el fondo no convence, eso lo decide el auditor.

USO
    :: Sobre el export del DGH, o cualquier Excel con una columna de respuesta
    venv\\Scripts\\python.exe tools\\auditar_respuestas_antes_de_cargar.py ^
        "D:\\USUARIO CARTERA\\glosas_dgh_20260916.xlsx"

    :: Si la columna de la respuesta no se detecta sola
    ... --columna "OBSERVACION"  --hoja "Glosas_DGH"

Deja al lado del archivo original:
    AUDITORIA_<nombre>.xlsx   con el veredicto y el motivo de cada renglón,
                              más una hoja Resumen con la plata por veredicto.

Permisos: sesión normal del auditor, sin «Ejecutar como administrador».
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

# Los avisos del motor que NO deben salir radicados. Viven acá y no en una
# lista suelta porque son los que ya se vieron en archivos reales.
_NOTAS_INTERNAS = (
    "ANTES DE RADICAR",
    "A CONFIRMAR",
    "PENDIENTE DE AN",
    "REGLA DEL COORDINADOR",
    "REQUIERE SOPORTES —",
    "GLOSA IMPORTADA DESDE RECEPCI",
    "PENDIENTE DE ANÁLISIS",
)
_RE_MONTO = re.compile(r"\$\s?[\d][\d\.,]{2,}")
_RE_FRASE_ROTA = (
    re.compile(r"\b(?:SOBRE|BAJO|PARA|CON|DE|EN|POR)\s*[,.;]"),
    re.compile(r"OBJECIÓN DE [A-ZÁÉÍÓÚÑ ]{3,30} UNA "),
    re.compile(r"\b[A-ZÁÉÍÓÚÑ]+ [A-ZÁÉÍÓÚÑ]*\s+(?:BAJO|SOBRE),"),
)
_ENCABEZADOS_DE_RESPUESTA = (
    "OBSERVACION",
    "OBSERVACIÓN",
    "RESPUESTA IA",
    "RESPUESTA",
    "DICTAMEN",
    "ARGUMENTO",
)
_ENCABEZADOS_DE_VALOR = ("VALOROBJECION", "VALOR OBJETADO", "VALOROBJETADO")
_ENCABEZADOS_DE_CODIGO = ("CONCEPTOOBJECION.CODIGO", "CODIGO CONCEPTO", "CODIGO GLOSA")
_ENCABEZADOS_DE_ENTIDAD = ("NOMBRECOMPLETO", "ENTIDAD", "EPS", "TERCERO")

VEREDICTOS = (
    "RATIFICADA SEGURA",
    "RATIFICADA MUY PROBABLE",
    "RIESGO ALTO",
    "LEVANTAMIENTO POSIBLE",
)


def _norm(v) -> str:
    return " ".join(str(v or "").split()).upper()


def _num(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _columna(encabezados: list[str], pistas: tuple[str, ...], largo_minimo=0, filas=None):
    """La columna cuyo encabezado contiene alguna pista. None si ninguna."""
    for pista in pistas:
        for i, e in enumerate(encabezados):
            if pista in _norm(e).replace(" ", "") or pista in _norm(e):
                if largo_minimo and filas is not None:
                    largos = [len(str(f[i] or "")) for f in filas[:60]]
                    if largos and max(largos) < largo_minimo:
                        continue
                return i
    return None


def _columna_de_la_respuesta(encabezados: list[str], filas) -> int | None:
    """La columna con el dictamen, escogida por CONTENIDO y no por nombre.

    El export del DGH trae tres columnas que se llaman casi igual —
    «Observaciones» (lo que anotó cartera), «ListadoConceptos.Observaciones»
    (lo que objetó la entidad) y «OBSERVACION» (la respuesta del motor)—. Elegir
    por el nombre agarra la primera y el bot audita el texto equivocado: la
    primera versión de este bot dijo «0 renglones con nota interna» sobre un
    archivo que tenía 3.620.

    Se escoge entre las candidatas la de textos más largos: un dictamen mide
    cientos de caracteres y una anotación de cartera, unas pocas decenas.
    """
    muestra = filas[:200]
    mejor, largo_mejor = None, 0
    for i, e in enumerate(encabezados):
        cabeza = _norm(e)
        if not any(p in cabeza for p in _ENCABEZADOS_DE_RESPUESTA):
            continue
        largos = sorted(len(str(f[i] or "")) for f in muestra)
        if not largos:
            continue
        mediana = largos[len(largos) // 2]
        if mediana > largo_mejor:
            mejor, largo_mejor = i, mediana
    return mejor if largo_mejor >= 200 else None


def veredicto(respuesta: str, codigo: str) -> tuple[str, str]:
    """(veredicto, por qué). El orden importa: gana el defecto más caro."""
    T = _norm(respuesta)
    if not T:
        return ("RATIFICADA SEGURA", "El renglón va sin respuesta")
    for marca in _NOTAS_INTERNAS:
        if marca in T:
            return (
                "RATIFICADA SEGURA",
                f"Nota interna del motor radicada a la entidad («{marca.title()}»)",
            )
    if _norm(codigo).startswith("TA") and len(set(_RE_MONTO.findall(respuesta))) < 2:
        return (
            "RATIFICADA MUY PROBABLE",
            "Glosa de tarifa sin una sola cifra: no refuta el valor objetado",
        )
    for patron in _RE_FRASE_ROTA:
        if patron.search(respuesta):
            return ("RIESGO ALTO", "Frase rota en el escrito: resta credibilidad")
    return ("LEVANTAMIENTO POSIBLE", "Sin defectos de forma: depende del fondo")


def contradicciones_de_contrato(filas, i_resp, i_ent) -> dict:
    """Pagadores que reciben «hay contrato» y «no hay contrato» en el mismo lote."""
    por_pagador = defaultdict(lambda: {"si": 0, "no": 0})
    for f in filas:
        T = _norm(f[i_resp] if i_resp is not None else "")
        ent = _norm(f[i_ent]) if i_ent is not None else "?"
        if "SE SUSCRIBIÓ EL CONTRATO" in T or "INEXISTENCIA DE CONTRATO ES INEXACTA" in T:
            por_pagador[ent]["si"] += 1
        if "NO EXISTE CONTRATO" in T or "AUSENCIA DE CONTRATO" in T:
            por_pagador[ent]["no"] += 1
    return {k: v for k, v in por_pagador.items() if v["si"] and v["no"]}


def auditar(ruta: Path, hoja: str | None, columna: str | None) -> Path:
    import openpyxl
    from openpyxl.styles import Font, PatternFill

    wb = openpyxl.load_workbook(ruta, data_only=True)
    ws = wb[hoja] if hoja else wb.worksheets[0]
    encabezados = [str(c.value or "") for c in ws[1]]
    filas = list(ws.iter_rows(min_row=2, values_only=True))
    if not filas:
        raise SystemExit(f"La hoja «{ws.title}» no tiene renglones.")

    i_resp = (
        encabezados.index(columna)
        if columna and columna in encabezados
        else _columna_de_la_respuesta(encabezados, filas)
    )
    if i_resp is None:
        raise SystemExit(
            "No encontré la columna con la respuesta del motor. "
            "Pásela con --columna. Encabezados: " + ", ".join(encabezados[:25])
        )
    i_val = _columna(encabezados, _ENCABEZADOS_DE_VALOR)
    i_cod = _columna(encabezados, _ENCABEZADOS_DE_CODIGO)
    i_ent = _columna(encabezados, _ENCABEZADOS_DE_ENTIDAD)

    COLOR = {
        "RATIFICADA SEGURA": "F8CBAD",
        "RATIFICADA MUY PROBABLE": "FFE699",
        "RIESGO ALTO": "FFF2CC",
        "LEVANTAMIENTO POSIBLE": "C6E0B4",
    }
    sal = openpyxl.Workbook()
    det = sal.active
    det.title = "Renglon por renglon"
    det.append(
        [
            "#",
            "Codigo glosa",
            "Entidad",
            "Valor objetado",
            "VEREDICTO",
            "POR QUE",
            "Respuesta del motor",
        ]
    )
    for c in det[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E79")

    cuenta, plata = Counter(), Counter()
    for n, f in enumerate(filas, start=2):
        cod = str(f[i_cod] or "") if i_cod is not None else ""
        v, pq = veredicto(str(f[i_resp] or ""), cod)
        val = _num(f[i_val]) if i_val is not None else 0.0
        cuenta[v] += 1
        plata[v] += val
        det.append(
            [
                n,
                cod,
                str(f[i_ent] or "")[:40] if i_ent is not None else "",
                val,
                v,
                pq,
                str(f[i_resp] or "")[:600],
            ]
        )
        det.cell(det.max_row, 5).fill = PatternFill("solid", fgColor=COLOR[v])
        det.cell(det.max_row, 4).number_format = '"$"#,##0'
    for col, an in zip("ABCDEFG", (7, 14, 34, 16, 25, 52, 70)):
        det.column_dimensions[col].width = an
    det.freeze_panes = "A2"
    det.auto_filter.ref = det.dimensions

    res = sal.create_sheet("Resumen")
    res.append(["VEREDICTO", "Renglones", "Valor objetado"])
    for c in res[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E79")
    for v in VEREDICTOS:
        res.append([v, cuenta[v], plata[v]])
        res.cell(res.max_row, 1).fill = PatternFill("solid", fgColor=COLOR[v])
        res.cell(res.max_row, 3).number_format = '"$"#,##0'
    res.append(["TOTAL", sum(cuenta.values()), sum(plata.values())])
    res.cell(res.max_row, 1).font = Font(bold=True)
    res.cell(res.max_row, 3).number_format = '"$"#,##0'

    contra = contradicciones_de_contrato(filas, i_resp, i_ent)
    if contra:
        res.append([])
        res.append(["⛔ EL MISMO PAGADOR RECIBE VERSIONES CONTRARIAS SOBRE EL CONTRATO"])
        res.cell(res.max_row, 1).font = Font(bold=True, color="C00000")
        for ent, d in contra.items():
            res.append([ent[:46], f"«sí hay contrato»: {d['si']}", f"«no hay contrato»: {d['no']}"])
    for c in ("A", "B", "C"):
        res.column_dimensions[c].width = 30

    destino = ruta.with_name("AUDITORIA_" + ruta.stem + ".xlsx")
    sal.save(destino)

    print(f"\n  {'VEREDICTO':28s} {'RENGLONES':>10s} {'VALOR OBJETADO':>18s}")
    print("  " + "-" * 58)
    for v in VEREDICTOS:
        pl = ("$" + format(plata[v], ",.0f")).replace(",", ".")
        print(f"  {v:28s} {cuenta[v]:>10d} {pl:>18s}")
    print("  " + "-" * 58)
    tot = ("$" + format(sum(plata.values()), ",.0f")).replace(",", ".")
    print(f"  {'TOTAL':28s} {sum(cuenta.values()):>10d} {tot:>18s}")
    if contra:
        print("\n  ⛔ Versiones contrarias sobre el contrato, al mismo pagador:")
        for ent, d in contra.items():
            print(f"     {ent[:46]}: «sí hay» {d['si']} · «no hay» {d['no']}")
    perdido = plata["RATIFICADA SEGURA"] + plata["RATIFICADA MUY PROBABLE"]
    if perdido:
        print(
            f"\n  Si carga este archivo tal como está, "
            f"{('$' + format(perdido, ',.0f')).replace(',', '.')} se pierden sin discusión."
        )
    print(f"\n  Detalle: {destino}\n")
    return destino


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Revisa las respuestas del motor como las leería la EPS, antes de cargarlas."
    )
    ap.add_argument("archivo", help="Excel con las respuestas (export del DGH u otro)")
    ap.add_argument("--hoja", default=None, help="Nombre de la hoja (por defecto, la primera)")
    ap.add_argument("--columna", default=None, help="Encabezado de la columna con la respuesta")
    a = ap.parse_args(argv)
    ruta = Path(a.archivo)
    if not ruta.exists():
        print(f"No existe el archivo: {ruta}")
        return 2
    auditar(ruta, a.hoja, a.columna)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
