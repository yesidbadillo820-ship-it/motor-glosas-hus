# -*- coding: utf-8 -*-
"""Pega los Oid del DGH en un archivo de cargue masivo de respuestas a objeciones.

Uso:
    python pegar_oid_masivo.py  <export_crudo_DGH.xlsx>  <masivo.xlsx>

El archivo de recepcion de objeciones por tramitar NO trae el Oid, que es el
numero con el que el DGH identifica cada objecion: sin el, el cargue no sabe a
que objecion pegarle la respuesta.  Este bot lo toma del export crudo de
Dinamica Gerencial (el de las 34 columnas, la hoja que trae 'Oid' y
'ListadoConceptos.Oid') y lo pega en el masivo, emparejando por consecutivo +
codigo de glosa + codigo de servicio + valor objetado.  De paso rellena el
saldo de la factura y el usuario que confirmo la objecion.

El masivo se sobreescribe ya listo para cargar y al final se informa que
renglones no cruzaron, para revisarlos a mano.
"""

import sys
import openpyxl
from collections import defaultdict, deque

if len(sys.argv) < 3:
    sys.exit(
        "Faltan archivos.\n\n"
        "  python pegar_oid_masivo.py  <export_crudo_DGH.xlsx>  <masivo.xlsx>\n\n"
        "El primero es el export de Dinamica Gerencial con las 34 columnas\n"
        "(el que trae las columnas Oid y ListadoConceptos.Oid).\n"
        "El segundo es el archivo de cargue masivo, que se completa y se guarda."
    )

EXPORT = sys.argv[1]
MASIVO = sys.argv[2]

# Lo minimo que debe traer el export para poder emparejar.  El
# 'ListadoConceptos.Oid' es opcional: el reporte CRRPRECEPCIONOBJECION no lo
# trae (solo el Oid del tramite) y el de las 34 columnas si.
NEC = [
    "Consecutivo",
    "Oid",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ValorObjecion",
]


def limpia(v):
    s = str(v).strip() if v is not None else ""
    return s[:-2] if s.endswith(".0") else s


def num(v):
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return None


# ── 1. leer el export crudo y armar la cola de Oid por clave ──────────
wb = openpyxl.load_workbook(EXPORT, read_only=True, data_only=True)
hoja = None
for sn in wb.sheetnames:
    h = [c for c in next(wb[sn].iter_rows(values_only=True))]
    if all(n in h for n in NEC):
        hoja = sn
        break
if hoja is None:
    sys.exit(
        "ERROR: ninguna hoja del export trae las columnas necesarias:\n  "
        + "\n  ".join(NEC)
        + "\nHojas encontradas: "
        + ", ".join(wb.sheetnames)
    )
ws = wb[hoja]
it = ws.iter_rows(values_only=True)
H = list(next(it))
I = {h: i for i, h in enumerate(H)}
tieneSaldo = "FacturaCartera.Saldo" in I
tieneConf = "UsuarioConfirmacion.Descripcion" in I
tieneDetalle = "ListadoConceptos.Oid" in I

cola = defaultdict(deque)
extra = {}
n = 0
for r in it:
    c = limpia(r[I["Consecutivo"]])
    if not c:
        continue
    n += 1
    k = (
        c,
        limpia(r[I["ListadoConceptos.ConceptoObjecion.Codigo"]])[:6],
        limpia(r[I["ListadoConceptos.ServicioProductoFactura.Codigo"]]),
        num(r[I["ListadoConceptos.ValorObjecion"]]),
    )
    cola[k].append((r[I["Oid"]], r[I["ListadoConceptos.Oid"]] if tieneDetalle else None))
    if c not in extra:
        extra[c] = (
            r[I["FacturaCartera.Saldo"]] if tieneSaldo else None,
            r[I["UsuarioConfirmacion.Descripcion"]] if tieneConf else None,
            r[I["UsuarioConfirmacion.Nombre"]] if "UsuarioConfirmacion.Nombre" in I else None,
        )
wb.close()
print("export: hoja '%s', %d renglones" % (hoja, n))
if not tieneDetalle:
    print(
        "AVISO: este export no trae la columna 'ListadoConceptos.Oid'.\n"
        "       Se pega el Oid del tramite; el del renglon queda pendiente."
    )

# ── 2. pegar en el masivo ─────────────────────────────────────────────
wm = openpyxl.load_workbook(MASIVO)
om = wm["CRRPSEGUIMIENTORECEPCIONOBJECIO"]
puestos = 0
faltan = []
for fila in range(2, om.max_row + 1):
    cons = limpia(om.cell(row=fila, column=14).value)  # N  Consecutivo
    k = (
        cons,
        limpia(om.cell(row=fila, column=27).value)[:6],  # AA causal
        limpia(om.cell(row=fila, column=30).value),  # AD codigo servicio
        num(om.cell(row=fila, column=32).value),
    )  # AF valor objecion
    if cola.get(k):
        oid, loid = cola[k].popleft()
        om.cell(row=fila, column=23).value = oid  # W  Oid
        om.cell(row=fila, column=23).fill = openpyxl.styles.PatternFill(fill_type=None)
        if loid is not None:
            om.cell(row=fila, column=28).value = loid  # AB ListadoConceptos.Oid
            om.cell(row=fila, column=28).fill = openpyxl.styles.PatternFill(fill_type=None)
        if cons in extra:
            saldo, conf, confn = extra[cons]
            if saldo is not None:
                om.cell(row=fila, column=5).value = saldo  # E  Saldo
            if conf is not None:
                om.cell(row=fila, column=6).value = conf  # F  UsuarioConfirmacion.Descripcion
            if confn is not None:
                om.cell(row=fila, column=7).value = confn  # G  UsuarioConfirmacion.Nombre
        puestos += 1
    else:
        faltan.append((fila, cons, k[1], k[2], k[3]))
wm.save(MASIVO)

print("Oid pegados : %d de %d" % (puestos, om.max_row - 1))
if not tieneDetalle:
    print("Falta todavia la columna 'ListadoConceptos.Oid' (AB) en los %d renglones." % puestos)
if faltan:
    print("\nSIN OID (%d) - revisar a mano:" % len(faltan))
    for f in faltan:
        print("  fila %d  consecutivo %s  %s  %s  $%s" % f)
elif tieneDetalle:
    print("\nLISTO: el archivo quedo completo y se puede cargar.")
else:
    print(
        "\nCruzaron todos los renglones, pero el archivo AUN NO se puede cargar:\n"
        "hace falta un export que traiga 'ListadoConceptos.Oid' (el de las 34\n"
        "columnas, el mismo de los archivos GLOSAS_<fecha>.xlsx)."
    )
