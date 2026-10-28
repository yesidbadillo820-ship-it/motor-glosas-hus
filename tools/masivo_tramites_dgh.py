"""masivo_tramites_dgh.py — MASIVO de trámites para el Ing. de DGH cuando todo el paquete lleva la misma respuesta.

28-10-2026. Lo pidió Yesid con el export de CLINICA CHICAMOCHA: «trabajemos este
excel como se han trabajado los archivos de tramite de objeciones que le enviamos
al ing como los de coosalud, que la fecha de objeccion quede del 02/10/2026 codigo
de la glosa RE9901 y motivo de la glosa es pues que ESE HUS NO ACEPTA GLOSA.... Y
LE COLOCAS EL CAUSAL».

El bot de COOSALUD (`respuesta_tramites_dgh.py`) decide la respuesta de cada
concepto con las glosas del portal VCO. Aquí no hay portal: la respuesta es una
sola para todo el paquete, y la dicta el auditor. El archivo sale igual que el
MASIVO de COOSALUD (CO-26):

  - la misma hoja (`CRRPSEGUIMIENTORECEPCIONOBJECIO`);
  - las 34 columnas del export de SEGUIMIENTO, tal cual vienen;
  - más las cuatro del cargue, con los mismos nombres (dos con un espacio al final):
        FECHA DE CARGUE    la fecha que da el auditor (--fecha-cargue)
        CODIGO RESPUESTA   RE9901 (no se acepta) o RE9502 (extemporánea)
        VALOR ACEPTADO     0: con esos dos códigos no se acepta nada
        OBSERVACION        el texto del auditor y la causal de ese concepto
                           («ESE HUS NO ACEPTA GLOSA TA0801 - LOS CARGOS POR…»);
  - máximo 400 facturas por archivo (CO-27), sin partir ninguna factura.

Lo que no va: la objeción ANULADA en DGH (igual que en COOSALUD). Queda en
«… - REVISAR (no se sube).xlsx».

Al terminar, vuelve a leer lo que escribió y comprueba que las 34 columnas sean
iguales a las del export, que ninguna de las cuatro nuevas quede vacía y que la
plata cuadre. También deja el correo para el Ing. Nelson (CO-30).

USO (PowerShell, sesión normal, desde C:\\motor-glosas\\repo):
    py tools\\masivo_tramites_dgh.py --export "<export de SEGUIMIENTO.xlsx>" ^
        --entidad "CLINICA CHICAMOCHA" --fecha-cargue 02/10/2026 ^
        [--codigo RE9901] [--texto "ESE HUS NO ACEPTA GLOSA"] [--salida <carpeta>]
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from respuesta_tramites_dgh import COLS_NUEVAS, MAX_FACTURAS_LOTE  # noqa: E402

HOJA = "CRRPSEGUIMIENTORECEPCIONOBJECIO"
TEXTO_POR_DEFECTO = "ESE HUS NO ACEPTA GLOSA"
# Con estos dos códigos el hospital no acepta nada: el valor aceptado es 0.
CODIGOS_SIN_ACEPTAR = ("RE9901", "RE9502")
REQUERIDAS = (
    "FacturaCartera.Factura",
    "EstadoActual",
    "ListadoConceptos.Oid",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.ConceptoObjecion.Nombre",
    "ListadoConceptos.ValorObjecion",
)
COLS_REVISAR = ["FACTURA", "ListadoConceptos.Oid", "CONCEPTO", "VALOR OBJETADO", "MOTIVO"]


def leer_export(ruta: Path) -> tuple[str, list, list[tuple]]:
    """La hoja, el encabezado y los renglones con datos del export de SEGUIMIENTO."""
    wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    try:
        nombre = HOJA if HOJA in wb.sheetnames else wb.sheetnames[0]
        filas = list(wb[nombre].iter_rows(values_only=True))
    finally:
        wb.close()
    if not filas:
        raise ValueError(f"«{ruta.name}» está vacío.")
    encabezado = list(filas[0])
    while encabezado and encabezado[-1] is None:
        encabezado.pop()
    nombres = [str(h or "").strip() for h in encabezado]
    faltan = [c for c in REQUERIDAS if c not in nombres]
    if faltan:
        raise ValueError(
            f"«{ruta.name}» no es el export de SEGUIMIENTO de DGH: le faltan {', '.join(faltan)}. "
            "El de RECEPCIÓN (26 columnas) no sirve, porque no trae el Oid de cada concepto (CO-26)."
        )
    nuevas = {c.strip().upper() for c in COLS_NUEVAS}
    if any(n.upper() in nuevas for n in nombres):
        raise ValueError(
            f"«{ruta.name}» ya trae las columnas del cargue: es un MASIVO, no el export de DGH."
        )
    ancho = len(encabezado)
    datos = [
        tuple(r[:ancho]) + (None,) * (ancho - len(r))
        for r in filas[1:]
        if r and any(c not in (None, "") for c in r)
    ]
    return nombre, encabezado, datos


def observacion(texto: str, codigo: object, nombre: object) -> str:
    """«ESE HUS NO ACEPTA GLOSA» + la causal del concepto: «TA0801 - LOS CARGOS…»."""
    causal = " - ".join(str(p).strip() for p in (codigo, nombre) if str(p or "").strip())
    return f"{texto.strip()} {causal}".strip().upper()


def armar(
    encabezado: list,
    datos: list[tuple],
    fecha_cargue: date,
    codigo: str,
    texto: str,
) -> tuple[dict[str, list[list]], list[list]]:
    """Los renglones del MASIVO, agrupados por factura (en el orden del export), y
    los que no van."""
    if codigo not in CODIGOS_SIN_ACEPTAR:
        raise ValueError(
            f"El código {codigo} acepta plata: este bot solo sirve para RE9901 o RE9502."
        )
    i = {str(h or "").strip(): n for n, h in enumerate(encabezado)}
    por_factura: dict[str, list[list]] = {}
    no_van: list[list] = []
    for r in datos:
        factura = str(r[i["FacturaCartera.Factura"]] or "").strip()
        concepto = r[i["ListadoConceptos.ConceptoObjecion.Codigo"]]
        if str(r[i["EstadoActual"]] or "").strip().upper().startswith("ANULAD"):
            no_van.append(
                [
                    factura,
                    r[i["ListadoConceptos.Oid"]],
                    concepto,
                    r[i["ListadoConceptos.ValorObjecion"]],
                    "Objeción anulada en DGH",
                ]
            )
            continue
        obs = observacion(texto, concepto, r[i["ListadoConceptos.ConceptoObjecion.Nombre"]])
        por_factura.setdefault(factura, []).append(list(r) + [fecha_cargue, codigo, 0, obs])
    return por_factura, no_van


def lotes(facturas: list[str], maximo: int = MAX_FACTURAS_LOTE) -> list[list[str]]:
    """Máximo `maximo` facturas por archivo (CO-27); una factura nunca se parte."""
    return [facturas[n : n + maximo] for n in range(0, len(facturas), maximo)]


def escribir(ruta: Path, hoja: str, encabezado: list, filas: list[list]) -> None:
    """Igual que el MASIVO de COOSALUD (`respuesta_tramites_dgh.procesar`)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = hoja
    cabeza = list(encabezado) + COLS_NUEVAS
    ws.append(cabeza)
    for f in filas:
        ws.append(f)
    columna_fecha = len(encabezado) + 1
    for n in range(2, len(filas) + 2):
        ws.cell(row=n, column=columna_fecha).number_format = "DD/MM/YYYY"
    for n, h in enumerate(cabeza, start=1):
        ws.column_dimensions[get_column_letter(n)].width = max(12, min(42, len(str(h)) + 4))
    wb.save(ruta)


def comprobar(ruta: Path, encabezado: list, esperadas: list[list]) -> list[str]:
    """Relee el archivo escrito. Lista vacía = todo bien."""
    hoja, cabeza, filas = leer_export_masivo(ruta)
    quejas = []
    if cabeza != [*encabezado, *COLS_NUEVAS]:
        quejas.append("el encabezado no es el del export más las cuatro columnas del cargue")
    if len(filas) != len(esperadas):
        quejas.append(f"tiene {len(filas)} renglones y debían ser {len(esperadas)}")
    ancho = len(encabezado)
    distintas = sum(
        1
        for leida, esperada in zip(filas, esperadas)
        for a, b in zip(leida[:ancho], esperada[:ancho])
        if not _igual(a, b)
    )
    if distintas:
        quejas.append(f"{distintas} celdas de las 34 columnas del export cambiaron")
    vacias = sum(1 for f in filas for c in f[ancho : ancho + 4] if c in (None, ""))
    if vacias:
        quejas.append(f"{vacias} celdas vacías en las cuatro columnas del cargue")
    return quejas


def leer_export_masivo(ruta: Path) -> tuple[str, list, list[tuple]]:
    wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    try:
        hoja = wb.sheetnames[0]
        filas = list(wb[hoja].iter_rows(values_only=True))
    finally:
        wb.close()
    return hoja, list(filas[0]), [tuple(f) for f in filas[1:]]


def _igual(a: object, b: object) -> bool:
    if isinstance(a, datetime) and isinstance(b, datetime):
        return abs((a - b).total_seconds()) < 0.001
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < 1e-6
    return (a if a is not None else "") == (b if b is not None else "")


def pesos(valor: float) -> str:
    entero = f"{int(valor):,}".replace(",", ".")
    centavos = round(abs(valor) * 100) % 100
    return f"${entero},{centavos:02d}" if centavos else f"${entero}"


def correo(entidad: str, archivos: list[tuple[Path, int, int, float]]) -> str:
    """El correo para el Ing. Nelson (CO-30)."""
    lineas = [
        f"Asunto: Cargue masivo trámite de objeciones - {entidad}",
        "",
        "Buen día Ing. Nelson",
        "",
        f"Adjunto el archivo para el cargue masivo del trámite de objeciones de {entidad}:",
        "",
    ]
    for ruta, facturas, items, valor in archivos:
        lineas.append(f"- {ruta.name}: {facturas} facturas, {items} ítems, valor {pesos(valor)}")
    lineas += [
        "",
        "Todas las glosas van con valor aceptado en 0.",
        "",
        "Quedo atento, gracias",
        "",
        "(Recuerde adjuntar el archivo antes de enviar.)",
    ]
    return "\n".join(lineas)


def _fecha(texto: str) -> date:
    return datetime.strptime(texto.strip(), "%d/%m/%Y").date()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--export", required=True, help="export de SEGUIMIENTO de DGH (.xlsx)")
    p.add_argument("--entidad", required=True, help="nombre corto para el archivo y el correo")
    p.add_argument("--fecha-cargue", required=True, type=_fecha, help="DD/MM/AAAA")
    p.add_argument("--codigo", default="RE9901", choices=CODIGOS_SIN_ACEPTAR)
    p.add_argument("--texto", default=TEXTO_POR_DEFECTO, help="lo que va antes de la causal")
    p.add_argument("--salida", default="", help="carpeta (por defecto, la del export)")
    a = p.parse_args(argv)

    export = Path(a.export)
    carpeta = Path(a.salida) if a.salida else export.parent
    carpeta.mkdir(parents=True, exist_ok=True)
    hoja, encabezado, datos = leer_export(export)
    por_factura, no_van = armar(encabezado, datos, a.fecha_cargue, a.codigo, a.texto)
    i_valor = [str(h or "").strip() for h in encabezado].index("ListadoConceptos.ValorObjecion")

    base = f"MASIVO {a.entidad.strip().upper()} {a.fecha_cargue:%d%m%Y}"
    grupos = lotes(list(por_factura))
    archivos = []
    quejas = []
    for n, facturas in enumerate(grupos, 1):
        nombre = f"{base}.xlsx" if len(grupos) == 1 else f"{base} LOTE {n:02d}.xlsx"
        ruta = carpeta / nombre
        filas = [f for fac in facturas for f in por_factura[fac]]
        escribir(ruta, hoja, encabezado, filas)
        quejas += [f"{nombre}: {q}" for q in comprobar(ruta, encabezado, filas)]
        valor = sum(float(f[i_valor] or 0) for f in filas)
        archivos.append((ruta, len(facturas), len(filas), valor))

    if no_van:
        revisar = carpeta / f"{base} - REVISAR (no se sube).xlsx"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "NO_VAN_EN_EL_MASIVO"
        ws.append(COLS_REVISAR)
        for f in no_van:
            ws.append(f)
        wb.save(revisar)

    texto_correo = correo(a.entidad.strip().upper(), archivos)
    (carpeta / f"{base} - CORREO ING NELSON.txt").write_text(texto_correo, encoding="utf-8")

    print("\n===== LISTO =====")
    for ruta, facturas, items, valor in archivos:
        print(f"  {ruta.name}: {facturas} facturas · {items} conceptos · {pesos(valor)}")
    print(
        f"  FECHA DE CARGUE {a.fecha_cargue:%d/%m/%Y} · CÓDIGO {a.codigo} · VALOR ACEPTADO 0 en todos"
    )
    if no_van:
        print(f"  NO VAN (anuladas en DGH): {len(no_van)} conceptos, en el REVISAR")
    if quejas:
        print("  OJO, la comprobación encontró:")
        for q in quejas:
            print(f"    - {q}")
        return 1
    print("  Comprobado: las 34 columnas son las del export y las cuatro del cargue están llenas.")
    print("\n" + texto_correo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
