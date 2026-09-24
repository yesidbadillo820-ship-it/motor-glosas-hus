#!/usr/bin/env python3
"""siifa_armar_subsanacion.py — El archivo para subsanar lo que la EPS reiteró.

CUÁNDO SE USA. El hospital respondió la glosa, la EPS la miró y NO la levantó:
la reiteró. Ahí arranca la etapa 4 del trámite y el hospital tiene SIETE días
hábiles para subsanar. Vencido ese plazo sin subsanar, la glosa queda en firme
y el valor se pierde.

QUÉ HACE. Toma el informe de seguimientos, busca lo que está reiterado y
todavía sin subsanar, y arma el Excel que carga `responder_glosas_siifa.py`
con `--accion reiteracion-respuesta`.

EN QUÉ SE DIFERENCIA DE LA PRIMERA RESPUESTA. Por defecto la subsanación no
repite el mismo texto: la EPS ya lo leyó y no lo aceptó. (Con
`--repetir-respuesta` sí lo repite, cuando el prestador decide sostener el
mismo argumento; con `--texto` sale la plantilla institucional.) Este escrito (a) deja constancia
de que el hospital ya había respondido y en qué fecha, (b) señala que la
reiteración no desvirtúa lo sustentado, y (c) insiste en la posición
institucional. El argumento de fondo de la causal se conserva, porque sigue
siendo el que corresponde.

USO:
    py siifa_armar_subsanacion.py ^
        --informe "D:\\...\\SIIFA\\informe_13AGO.xlsx" ^
        --salida  "D:\\...\\SIIFA\\SUBSANACION.xlsx"

    REM Después, el piloto de 1 (regla del repo) y el cargue:
    py responder_glosas_siifa.py --excel "D:\\...\\SUBSANACION.xlsx" ^
        --accion reiteracion-respuesta --piloto 1 --reporte "piloto_sub.csv"

OJO CON LAS DEVOLUCIONES REITERADAS. La subsanación existe sólo para GLOSAS
(`PUT /api/SeguimientoFacturaGlosa/ReiteracionRespuesta`). Para las
DEVOLUCIONES quedó CONFIRMADO con el Manual de Interoperabilidad del Módulo 3
v1.0.2 y la API v1.0.6 (14-09-2026) que la puerta NO EXISTE: el art. 6 de la
Res. 2284/2023 termina el trámite en la reiteración de la EPS, y lo que sigue
—refacturar, nota crédito o conciliación— va por fuera de SIIFA. Por eso
salen en una hoja aparte, marcadas, y el bot de cargue las bloquea.

INSTALACIÓN (una vez):
    py -m pip install openpyxl
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _dinero import a_entero  # noqa: E402
import siifa_perfiles as perfiles  # noqa: E402
from siifa_estado_tramite import DEV_REITERADA, POR_SUBSANAR, clasificar  # noqa: E402
from siifa_redactar_respuestas import LIMITE_OBSERVACION, argumento_para  # noqa: E402

# El mismo código con el que se respondió que no se acepta la glosa. La
# subsanación sostiene la posición: si el hospital fuera a aceptar ahora, el
# camino no es este sino la nota crédito (ver docs/CONTEXTO_SIIFA.md).
CODIGO_SUBSANACION = "RE9901"


def cierre_de(ips=None) -> str:
    quien = getattr(ips, "nombre_legal", None) or "ESE HOSPITAL UNIVERSITARIO DE SANTANDER"
    return (
        f"POR LO ANTERIOR, {quien} SUBSANA LA GLOSA REITERADA Y SOLICITA SU "
        "LEVANTAMIENTO Y EL PAGO DEL VALOR OBJETADO"
    )


COLS = [
    "ID_SEGUIMIENTO_FACTURA_GLOSA",
    "ID_SEGUIMIENTO_FACTURA_DEVOLUCION",
    "NUMERO_FACTURA",
    "TIPO",
    "CODIGO_GLOSA",
    "DESCRIPCION_GLOSA",
    "VALOR_GLOSA",
    "QUE_DECIDIO_LA_EPS",
    "FECHA_RESPUESTA_ANTERIOR",
    "REVISAR",
    "CODIGO_RESPUESTA",
    "FECHA_RESPUESTA",
    "OBSERVACION_RESPUESTA",
]


def _limpiar(valor: object) -> str:
    texto = "" if valor is None else str(valor)
    return " ".join(texto.split()).strip()


def _pesos(valor: object) -> str:
    return f"${a_entero(valor):,}".replace(",", ".")


def _fecha_corta(valor: object) -> str:
    texto = _limpiar(valor)[:10]
    try:
        return datetime.strptime(texto, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return texto


def redactar_subsanacion(linea: dict, limite: int = LIMITE_OBSERVACION, ips=None) -> dict[str, str]:
    """El escrito de subsanación de UNA glosa reiterada."""
    codigo = _limpiar(linea.get("codigo_glosa")).upper()
    banco = argumento_para(codigo)
    fecha_anterior = _fecha_corta(linea.get("fecha_respuesta"))
    quien = getattr(ips, "nombre_legal", None) or "ESE HOSPITAL UNIVERSITARIO DE SANTANDER"
    CIERRE = cierre_de(ips)

    encabezado = (
        f"{quien} SUBSANA LA GLOSA REITERADA SOBRE LA "
        f"FACTURA {_limpiar(linea.get('numero_factura')).upper()} POR VALOR DE "
        f"{_pesos(linea.get('valor_glosa'))} BAJO EL CÓDIGO {codigo}"
    )
    if fecha_anterior:
        encabezado += f", RESPONDIDA POR ESTA INSTITUCIÓN EL {fecha_anterior}"

    reiteracion = _limpiar(linea.get("descripcion_reiteracion"))
    if reiteracion:
        constancia = (
            f". LA ENTIDAD RESPONSABLE DE PAGO REGISTRÓ COMO DECISIÓN INICIAL: "
            f"{reiteracion.upper().rstrip('.')}"
        )
    else:
        constancia = ". LA ENTIDAD REITERÓ LA GLOSA SIN REGISTRAR DECISIÓN MOTIVADA"

    insistencia = (
        ". LA REITERACIÓN NO APORTA ELEMENTO NUEVO ALGUNO QUE DESVIRTÚE LO YA SUSTENTADO "
        "POR ESTA INSTITUCIÓN, NI CONTROVIERTE LOS SOPORTES DE LA ATENCIÓN, POR LO QUE "
        "LA OBJECIÓN CARECE DE FUNDAMENTO Y SE MANTIENE ÍNTEGRAMENTE LA POSICIÓN "
        "INSTITUCIONAL"
    )

    argumento = banco["argumento"].replace("{IPS}", quien)
    texto = f"{encabezado}{constancia}{insistencia}. {argumento}. {CIERRE}"
    if len(texto) > limite:
        # Se recorta la cita de la EPS: el sustento propio y el cierre no se
        # pueden perder, que es lo mismo que hace la primera respuesta.
        sobra = len(texto) - limite
        recorte = max(0, len(constancia) - sobra - 5)
        texto = (
            f"{encabezado}{constancia[:recorte].rstrip()}...{insistencia}. {argumento}. {CIERRE}"
        )
    return {
        "CODIGO_RESPUESTA": CODIGO_SUBSANACION,
        "OBSERVACION_RESPUESTA": texto,
        "REVISAR": banco["revisar"],
    }


def es_devolucion(fila: dict) -> bool:
    return _limpiar(fila.get("tipo_seguimiento")).upper().startswith("DEVOL")


def repetir_respuesta_anterior(linea: dict) -> dict[str, str]:
    """Vuelve a radicar la respuesta que el prestador ya había dado.

    Es una decisión del prestador, no del motor: ante la ratificación
    sostiene el mismo argumento con el mismo código. Sin respuesta anterior
    registrada no hay nada que repetir, y la línea sale marcada en vez de
    inventarle un texto.
    """
    texto = " ".join(str(linea.get("observacion_respuesta") or "").split())
    codigo = str(linea.get("codigo_respuesta") or "").strip().upper()
    if not texto:
        return {
            "CODIGO_RESPUESTA": "",
            "OBSERVACION_RESPUESTA": "",
            "REVISAR": (
                "SIN RESPUESTA ANTERIOR EN EL INFORME: no hay texto que repetir. "
                "Escribir la subsanación a mano o usar --texto."
            ),
        }
    return {
        "CODIGO_RESPUESTA": codigo or CODIGO_SUBSANACION,
        "OBSERVACION_RESPUESTA": texto[:LIMITE_OBSERVACION],
        "REVISAR": "Repite la respuesta anterior, tal cual se radicó.",
    }


def armar(
    filas: list[dict],
    hoy: str,
    ips=None,
    texto_fijo: str | None = None,
    repetir: bool = False,
) -> tuple[list[dict], list[dict]]:
    """Separa lo que se puede subsanar por API de lo que no.

    Las devoluciones reiteradas van aparte a propósito: su puerta de
    subsanación no está confirmada y mandarlas por la de glosas escribiría
    sobre otro registro de la plataforma, con un OK falso en el reporte.

    Hay tres formas de escribir la subsanación, y las elige el prestador:

    - `texto_fijo`: todas las glosas salen con ESE texto —la plantilla
      institucional—. Es lo que el HUS radica ante la glosa ratificada.
    - `repetir`: cada glosa vuelve a radicar SU PROPIA respuesta anterior,
      con el mismo código, porque el prestador sostiene el mismo argumento
      ante la ratificación. Si una línea no trae respuesta anterior, sale
      marcada en REVISAR y sin texto: el bot de cargue la deja fuera.
    - sin ninguna de las dos: el motor redacta una subsanación por línea.
    """
    if texto_fijo and repetir:
        raise SystemExit(
            "\n--texto y --repetir-respuesta piden cosas distintas para el mismo "
            "campo.\nElegí una sola.\n"
        )
    if texto_fijo and len(texto_fijo) > LIMITE_OBSERVACION:
        raise SystemExit(
            f"\nEl texto de la plantilla tiene {len(texto_fijo)} caracteres y SIIFA "
            f"acepta máximo {LIMITE_OBSERVACION}.\nHay que acortarlo.\n"
        )
    glosas, devoluciones = [], []
    for f in filas:
        if clasificar(f) not in (POR_SUBSANAR, DEV_REITERADA):
            continue
        fila = {
            "ID_SEGUIMIENTO_FACTURA_GLOSA": f.get("id_seguimiento_factura_glosa", ""),
            "ID_SEGUIMIENTO_FACTURA_DEVOLUCION": f.get("id_seguimiento_factura_devolucion", ""),
            "NUMERO_FACTURA": f.get("numero_factura", ""),
            "TIPO": f.get("tipo_seguimiento", ""),
            "CODIGO_GLOSA": f.get("codigo_glosa", ""),
            "DESCRIPCION_GLOSA": f.get("descripcion_glosa", ""),
            "VALOR_GLOSA": a_entero(f.get("valor_glosa")),
            "QUE_DECIDIO_LA_EPS": f.get("descripcion_reiteracion", ""),
            "FECHA_RESPUESTA_ANTERIOR": _fecha_corta(f.get("fecha_respuesta")),
            "FECHA_RESPUESTA": hoy,
        }
        if es_devolucion(f):
            fila["CODIGO_RESPUESTA"] = ""
            fila["OBSERVACION_RESPUESTA"] = ""
            fila["REVISAR"] = (
                "DEVOLUCIÓN REITERADA: NO cargar. La API de SIIFA no tiene "
                "subsanación de devoluciones (Manual de Interoperabilidad del "
                "Módulo 3 v1.0.2 y API v1.0.6) y el art. 6 de la Res. 2284/2023 "
                "termina ahí el trámite: sigue refacturar, nota crédito o "
                "conciliación, por fuera de SIIFA."
            )
            devoluciones.append(fila)
        elif texto_fijo:
            fila["CODIGO_RESPUESTA"] = CODIGO_SUBSANACION
            fila["OBSERVACION_RESPUESTA"] = texto_fijo
            fila["REVISAR"] = "Texto de la plantilla institucional, igual para todas."
            glosas.append(fila)
        elif repetir:
            fila.update(repetir_respuesta_anterior(f))
            glosas.append(fila)
        else:
            fila.update(redactar_subsanacion(f, ips=ips))
            glosas.append(fila)
    return glosas, devoluciones


def escribir(glosas: list[dict], devoluciones: list[dict], ruta: Path) -> None:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise SystemExit("ERROR: falta openpyxl. py -m pip install openpyxl") from None

    azul = PatternFill("solid", fgColor="1F4E78")
    blanco = Font(bold=True, color="FFFFFF")
    ambar = PatternFill("solid", fgColor="FFF2CC")

    wb = Workbook()

    def hoja(nombre: str, filas: list[dict], marcar: bool):
        ws = wb.create_sheet(nombre) if wb.sheetnames != ["Sheet"] else wb.active
        ws.title = nombre
        for i, h in enumerate(COLS, 1):
            c = ws.cell(row=1, column=i, value=h)
            c.fill = azul
            c.font = blanco
        for r, f in enumerate(filas, start=2):
            for i, h in enumerate(COLS, 1):
                c = ws.cell(row=r, column=i, value=f.get(h, ""))
                c.alignment = Alignment(
                    vertical="top",
                    wrap_text=h in ("OBSERVACION_RESPUESTA", "DESCRIPCION_GLOSA", "REVISAR"),
                )
                if h == "VALOR_GLOSA":
                    c.number_format = '"$"#,##0'
            if marcar:
                ws.cell(row=r, column=COLS.index("REVISAR") + 1).fill = ambar
        anchos = {
            "OBSERVACION_RESPUESTA": 90,
            "DESCRIPCION_GLOSA": 40,
            "REVISAR": 40,
            "QUE_DECIDIO_LA_EPS": 24,
            "NUMERO_FACTURA": 14,
        }
        for i, h in enumerate(COLS, 1):
            ws.column_dimensions[get_column_letter(i)].width = anchos.get(h, 16)
        ws.freeze_panes = "A2"

    hoja("RESPUESTAS", glosas, marcar=False)
    if devoluciones:
        hoja("DEVOLUCIONES_NO_CARGAR", devoluciones, marcar=True)

    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(ruta))


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--informe", required=True, help="Informe de siifa_reporte_seguimientos.py.")
    ap.add_argument("--salida", required=True, help="Excel de subsanación a generar.")
    ap.add_argument("--fecha", help="Fecha de la subsanación (AAAA-MM-DD). Por defecto, hoy.")
    ap.add_argument(
        "--texto",
        help="Archivo .txt con el texto institucional que llevan TODAS las "
        "subsanaciones (ej. tools/plantillas/subsanacion_HUS.txt). Sin esta "
        "opción, el motor redacta una por una.",
    )
    ap.add_argument(
        "--repetir-respuesta",
        action="store_true",
        help="La subsanación repite, línea por línea, la MISMA respuesta que "
        "el prestador ya había radicado (mismo texto y mismo código).",
    )
    perfiles.agregar_argumento(ap)
    args = ap.parse_args()
    ips = perfiles.buscar(args.ips)
    perfiles.anunciar(ips)

    from siifa_novedades import leer_informe

    filas = leer_informe(Path(args.informe))
    perfiles.verificar_informe(ips, filas)
    hoy = args.fecha or datetime.now().strftime("%Y-%m-%d")
    texto_fijo = None
    if args.texto:
        ruta_texto = Path(args.texto)
        if not ruta_texto.exists():
            raise SystemExit(f"\nNo encuentro el archivo de la plantilla:\n  {ruta_texto}\n")
        texto_fijo = " ".join(ruta_texto.read_text(encoding="utf-8").split())
    glosas, devoluciones = armar(
        filas, hoy, ips=ips, texto_fijo=texto_fijo, repetir=args.repetir_respuesta
    )

    if not glosas and not devoluciones:
        print("\nNo hay nada reiterado pendiente de subsanar. Nada que hacer.\n")
        return

    salida = Path(args.salida)
    escribir(glosas, devoluciones, salida)

    print()
    print("=" * 74)
    print("SUBSANACIÓN DE GLOSAS REITERADAS")
    print("=" * 74)
    print(
        f"  Glosas listas para subsanar : {len(glosas):>4}   {_pesos(sum(g['VALOR_GLOSA'] for g in glosas))}"
    )
    if devoluciones:
        valor_dev = sum(
            max(
                (d["VALOR_GLOSA"] for d in devoluciones if d["NUMERO_FACTURA"] == f),
                default=0,
            )
            for f in {d["NUMERO_FACTURA"] for d in devoluciones}
        )
        print(f"  Devoluciones reiteradas     : {len(devoluciones):>4}   {_pesos(valor_dev)}")
        print()
        print("  Las devoluciones NO se cargan: la API no tiene subsanación de")
        print("  devoluciones (confirmado en el manual oficial). Su trámite sigue")
        print("  por fuera de SIIFA. Quedan en la hoja DEVOLUCIONES_NO_CARGAR.")
    print()
    print(f"  Archivo: {salida}")
    print()
    print("  Revisar la columna REVISAR y después, el PILOTO DE 1 (regla del repo):")
    print(f'     py tools\\responder_glosas_siifa.py --excel "{salida}" \\')
    print('        --accion reiteracion-respuesta --piloto 1 --reporte "piloto_subsanacion.csv"')
    print()


if __name__ == "__main__":
    main()
