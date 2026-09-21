# -*- coding: utf-8 -*-
"""Pega los Oid del DGH en un archivo de cargue masivo de respuestas a objeciones.

Uso:
    python pegar_oid_masivo.py  <masivo.xlsx>  <export1.xlsx>  [export2.xlsx ...]

El orden da igual: el bot reconoce solo cuál archivo es el masivo (el que trae
las columnas FECHA DE CARGUE / CODIGO RESPUESTA / VALOR ACEPTADO / OBSERVACION)
y trata los demas como exports del DGH.

Por que hace falta.  El archivo de recepcion de objeciones por tramitar no trae
el Oid, que es el numero con el que Dinamica Gerencial identifica cada objecion:
sin el, el cargue no sabe a que objecion pegarle la respuesta.  Son dos numeros
distintos y se necesitan los dos:

  * 'Oid'                  -> el del tramite, uno por factura;
  * 'ListadoConceptos.Oid' -> el del renglon, uno por objecion.

Ojo con el reporte.  El de RECEPCION DE OBJECIONES (hoja CRRPRECEPCIONOBJECION,
26 columnas) trae solo el primero.  El que sirve es el de SEGUIMIENTO RECEPCION
DE OBJECIONES (hoja CRRPSEGUIMIENTORECEPCIONOBJECIO, 34 columnas), el mismo de
donde salen los archivos de glosas de cada mes.

El bot aguanta las mañas de esos archivos: el encabezado puede no estar en la
primera fila (las hojas de trabajo suelen llevar titulo arriba) y las columnas
pueden venir renombradas a mano ('FACTURA', 'Consecutivo - NO GLOSA', el valor
del renglon como 'ValorObjecion' a secas).

El masivo se sobreescribe ya listo para cargar y al final se informa que
renglones no cruzaron, para revisarlos a mano.
"""

import sys
import openpyxl
from collections import defaultdict, deque
from openpyxl.styles import PatternFill

# Las cuatro columnas de respuesta: lo que distingue al masivo de un export.
MARCA_MASIVO = ("FECHA DE CARGUE", "CODIGO RESPUESTA", "VALOR ACEPTADO", "OBSERVACION")

# Columnas del masivo (1 = A), segun el formato CRRPSEGUIMIENTORECEPCIONOBJECIO.
COL_SALDO = 5  # E
COL_CONF_DESC = 6  # F
COL_CONF_NOM = 7  # G
COL_OID = 23  # W
COL_CONSEC = 14  # N
COL_CAUSAL = 27  # AA
COL_LOID = 28  # AB
COL_CUPS = 30  # AD
COL_VALOR = 32  # AF

# Los auditores renombran columnas en sus hojas de trabajo; estos son los
# nombres vistos en los archivos reales del Dispensario.
ALIAS = {
    "Consecutivo": (
        "Consecutivo",
        "Consecutivo - NO GLOSA",
        "Consecutivo NO GLOSA",
        "Consecutivo- NO GLOSA",
    ),
    "Oid": ("Oid",),
    "ListadoConceptos.Oid": ("ListadoConceptos.Oid",),
    "ListadoConceptos.ConceptoObjecion.Codigo": ("ListadoConceptos.ConceptoObjecion.Codigo",),
    "ListadoConceptos.ServicioProductoFactura.Codigo": (
        "ListadoConceptos.ServicioProductoFactura.Codigo",
    ),
    "ListadoConceptos.ValorObjecion": ("ListadoConceptos.ValorObjecion",),
    "FacturaCartera.Saldo": ("FacturaCartera.Saldo",),
    "UsuarioConfirmacion.Descripcion": ("UsuarioConfirmacion.Descripcion",),
    "UsuarioConfirmacion.Nombre": ("UsuarioConfirmacion.Nombre",),
}

# Sin estas no se puede emparejar nada.
NEC = (
    "Consecutivo",
    "Oid",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ValorObjecion",
)

MAX_FILAS_TITULO = 30  # hasta donde se busca el encabezado


def limpia(v):
    s = str(v).strip() if v is not None else ""
    return s[:-2] if s.endswith(".0") else s


def num(v):
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return None


def indices(H):
    """Ubica cada columna necesaria en el encabezado, aguantando renombres.

    Devuelve None si a la hoja le falta alguna, para poder seguir buscando en
    las demas hojas del archivo.
    """
    pos = {}
    for campo, nombres in ALIAS.items():
        for i, h in enumerate(H):
            if h in nombres:
                pos[campo] = i
                break
    # El valor del renglon a veces viene como 'ValorObjecion' a secas, igual que
    # el del tramite.  Se toma por posicion: va justo despues de la descripcion
    # del servicio, nunca al lado del concepto de la objecion.
    if "ListadoConceptos.ValorObjecion" not in pos:
        etiqueta = "ListadoConceptos.ServicioProductoFactura.Descripcion"
        if etiqueta in H:
            i = H.index(etiqueta) + 1
            if i < len(H) and H[i] in ("ValorObjecion", "ListadoConceptos.ValorObjecion"):
                pos["ListadoConceptos.ValorObjecion"] = i
    return pos if all(c in pos for c in NEC) else None


def encabezado(ws):
    """Encuentra la fila de encabezados; puede no ser la primera."""
    for n, fila in enumerate(ws.iter_rows(values_only=True), start=1):
        H = [str(x).strip() if x is not None else None for x in fila]
        pos = indices(H)
        if pos is not None:
            return n, pos
        if n >= MAX_FILAS_TITULO:
            break
    return None, None


def clasifica(rutas):
    """Separa el masivo de los exports mirando lo que trae cada archivo."""
    masivos, exports = [], []
    for ruta in rutas:
        try:
            wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
        except Exception as e:
            sys.exit("ERROR: no se pudo abrir %s\n  %s" % (ruta, e))
        es_masivo = False
        for sn in wb.sheetnames:
            H = [
                str(x).strip() if x is not None else ""
                for x in next(wb[sn].iter_rows(values_only=True))
            ]
            if all(m in H for m in MARCA_MASIVO):
                es_masivo = True
                break
        wb.close()
        (masivos if es_masivo else exports).append(ruta)
    return masivos, exports


def main():
    rutas = sys.argv[1:]
    if len(rutas) < 2:
        sys.exit(
            "Faltan archivos.\n\n"
            "  python pegar_oid_masivo.py  <masivo.xlsx>  <export1.xlsx>  [export2.xlsx ...]\n\n"
            "El masivo es el archivo de cargue (el de las columnas FECHA DE CARGUE,\n"
            "CODIGO RESPUESTA, VALOR ACEPTADO y OBSERVACION).\n"
            "Los exports son los del DGH: sirve el de SEGUIMIENTO RECEPCION DE\n"
            "OBJECIONES, que trae el Oid del tramite y el del renglon."
        )

    masivos, exports = clasifica(rutas)
    if len(masivos) != 1 or not exports:
        sys.exit(
            "ERROR: no se distingue cual archivo es el masivo.\n"
            "  parecen masivo : %s\n"
            "  parecen export : %s\n"
            "El masivo es el unico que trae las columnas FECHA DE CARGUE,\n"
            "CODIGO RESPUESTA, VALOR ACEPTADO y OBSERVACION."
            % (masivos or "ninguno", exports or "ninguno")
        )
    MASIVO = masivos[0]
    print("masivo  :", MASIVO)

    # ── 1. leer los exports y armar la cola de Oid por clave ──────────
    cola = defaultdict(deque)
    extra = {}
    for ruta in exports:
        wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
        hoja = fila = pos = None
        for sn in wb.sheetnames:
            n, p = encabezado(wb[sn])
            if p is not None:
                hoja, fila, pos = sn, n, p
                break
        if pos is None:
            print("  AVISO: %s no trae las columnas necesarias; se omite." % ruta)
            wb.close()
            continue
        detalle = "ListadoConceptos.Oid" in pos
        it = wb[hoja].iter_rows(values_only=True)
        for _ in range(fila):
            next(it)
        n = 0
        for r in it:
            c = limpia(r[pos["Consecutivo"]])
            if not c:
                continue
            n += 1
            k = (
                c,
                limpia(r[pos["ListadoConceptos.ConceptoObjecion.Codigo"]])[:6],
                limpia(r[pos["ListadoConceptos.ServicioProductoFactura.Codigo"]]),
                num(r[pos["ListadoConceptos.ValorObjecion"]]),
            )
            cola[k].append((r[pos["Oid"]], r[pos["ListadoConceptos.Oid"]] if detalle else None))
            if c not in extra:
                extra[c] = (
                    r[pos["FacturaCartera.Saldo"]] if "FacturaCartera.Saldo" in pos else None,
                    r[pos["UsuarioConfirmacion.Descripcion"]]
                    if "UsuarioConfirmacion.Descripcion" in pos
                    else None,
                    r[pos["UsuarioConfirmacion.Nombre"]]
                    if "UsuarioConfirmacion.Nombre" in pos
                    else None,
                )
        print(
            "export  : %s  hoja '%s', encabezado en la fila %d, %d renglones%s"
            % (ruta, hoja, fila, n, "" if detalle else "  (SIN el Oid del renglon)")
        )
        wb.close()

    if not cola:
        sys.exit("ERROR: ningun export aporto renglones.")

    # ── 2. pegar en el masivo ─────────────────────────────────────────
    wm = openpyxl.load_workbook(MASIVO)
    om = wm[[s for s in wm.sheetnames if "RECEPCIONOBJECIO" in s.upper()][0]]
    sin_relleno = PatternFill(fill_type=None)
    puestos = con_detalle = 0
    faltan = []
    for fila in range(2, om.max_row + 1):
        cons = limpia(om.cell(row=fila, column=COL_CONSEC).value)
        k = (
            cons,
            limpia(om.cell(row=fila, column=COL_CAUSAL).value)[:6],
            limpia(om.cell(row=fila, column=COL_CUPS).value),
            num(om.cell(row=fila, column=COL_VALOR).value),
        )
        if cola.get(k):
            oid, loid = cola[k].popleft()
            om.cell(row=fila, column=COL_OID).value = oid
            om.cell(row=fila, column=COL_OID).fill = sin_relleno
            if loid is not None:
                om.cell(row=fila, column=COL_LOID).value = loid
                om.cell(row=fila, column=COL_LOID).fill = sin_relleno
                con_detalle += 1
            saldo, conf, confn = extra.get(cons, (None, None, None))
            if saldo is not None:
                om.cell(row=fila, column=COL_SALDO).value = saldo
            if conf is not None:
                om.cell(row=fila, column=COL_CONF_DESC).value = conf
            if confn is not None:
                om.cell(row=fila, column=COL_CONF_NOM).value = confn
            puestos += 1
        else:
            faltan.append((fila, cons, k[1], k[2], k[3]))
    wm.save(MASIVO)

    total = om.max_row - 1
    print()
    print("Oid del tramite : %d de %d" % (puestos, total))
    print("Oid del renglon : %d de %d" % (con_detalle, total))
    if faltan:
        print("\nSIN CRUZAR (%d) - revisar a mano:" % len(faltan))
        for f in faltan:
            print("  fila %d  consecutivo %s  %s  %s  $%s" % f)
    elif con_detalle == total:
        print("\nLISTO: el archivo quedo completo y se puede cargar.")
    else:
        print(
            "\nCruzaron todos los renglones, pero el archivo AUN NO se puede cargar:\n"
            "falta el Oid del renglon.  Hace falta el export de SEGUIMIENTO RECEPCION\n"
            "DE OBJECIONES, que es el que trae la columna 'ListadoConceptos.Oid'."
        )


if __name__ == "__main__":
    main()
