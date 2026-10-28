"""Diagnóstico de los soportes de un lote del Dispensario (P-117). SOLO LECTURA.

Uso (en el equipo de cartera, sesión normal, sin permisos de administrador):

    cd C:\\motor-glosas\\repo
    py tools\\glosas_dispensario\\diagnosticar_soportes.py --gi-carpeta "D:\\USUARIO CARTERA\\Documents\\GI-33-5400-2026"
    py tools\\glosas_dispensario\\diagnosticar_soportes.py --gi-carpeta "D:\\...\\GI-..." --facturas HUS0000561312

Para qué sirve: el paso 3b del bot del lote (`bot_lote_dispensario.py`) busca en
los PDF radicados de cada factura los soportes que nombra la respuesta (la orden
médica, la descripción quirúrgica, la hoja de gasto…). El 27-10-2026, con el lote
del 26-10, no halló ninguno, y no se sabía por qué. Esta herramienta lo MIDE, sin
cambiar nada:

- qué PDF tiene cada factura, de qué tipo es (el prefijo del nombre: FEV, HEV,
  EPI…, Res. 2284/2023), cuántas páginas trae y cuántas tienen texto (una hoja
  escaneada no tiene texto y sin OCR no se puede buscar en ella);
- en qué páginas aparece cada título que se busca, y con qué término;
- en qué páginas aparece el CUPS de cada glosa (el soporte genérico lo exige en
  la misma página);
- cuántas páginas traen ciertas palabras sueltas (DESCRIPCION, KARDEX,
  EPICRISIS…), por si los PDF del HUS titulan los documentos de otra forma;
- qué halla HOY la búsqueda del bot en cada glosa y, si no halla, por qué.

Lee dos archivos de la carpeta del GI, los dos los escribe el bot del lote:
`dump_<GI>.json` (las glosas) y `soportes_por_factura_<GI>.json` (los PDF que el
bot encontró en Y: para cada factura). No vuelve a recorrer Y:. Lo único que
escribe es `DIAGNOSTICO_SOPORTES_<GI>.xlsx`, en esa misma carpeta.

PRIVACIDAD: las páginas traen nombres y datos de pacientes. Nada del texto de
una página se escribe ni se imprime: solo nombres de archivo, códigos, números
de página, los términos que se buscan y conteos.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

from bot_lote_dispensario import (  # noqa: E402
    _tipo_de_la_plantilla,
    asegurar_dependencias,
    factura_corta,
)
from glosa_motor import (  # noqa: E402
    DOCUMENTOS_QUE_INVOCA,
    EXIGE_EL_SERVICIO,
    PREFIJOS_DE_LOS_DOCUMENTOS,
    TERMINOS_DE_LOS_DOCUMENTOS,
)
from ubicar_pruebas import (  # noqa: E402
    como_se_hallo,
    leer_pdfs,
    prefijo_del_archivo,
    ubicar_pruebas,
)

# La misma normalización con que el paso 3b compara el CUPS con la página.
from app.services.ubicacion_soportes import _sin_tildes  # noqa: E402

# Copia del catálogo de `tools/radicar_facturacion.py` (CODIGOS_SOPORTE). Se copia
# y no se importa porque importar ese módulo mete `tools/adres` al frente de
# sys.path y carga sus lectores de RIPS. Una prueba comprueba que las dos copias
# digan lo mismo.
CODIGOS_SOPORTE: dict[str, str] = {
    "FEV": "Factura electrónica de venta (XML DIAN)",
    "FAC": "Factura de venta (PDF)",
    "FAT": "Factura / detalle de cobro",
    "RIP": "RIPS — registro individual de prestación de servicios",
    "CUV": "Resultado de validación RIPS (MSPS / FEVRIPS)",
    "EPI": "Epicrisis",
    "HEV": "Resumen de atención u hoja de evolución (historia clínica)",
    "HAU": "Hoja de atención de urgencias",
    "HAO": "Hoja de atención odontológica",
    "HAM": "Hoja de administración de medicamentos",
    "OPF": "Orden o prescripción facultativa",
    "PDX": "Resultado de procedimientos de apoyo diagnóstico",
    "PDE": "Resultado de procedimientos / evolución",
    "DQX": "Descripción quirúrgica",
    "RAN": "Registro de anestesia",
    "CRC": "Comprobante de recibido del usuario / a cobro",
    "TAP": "Hoja de traslado asistencial de pacientes",
    "FMO": "Factura de material de osteosíntesis e insumos",
    "LDP": "Lista de precios",
    "FUR": "Formato Único de Reclamación (SOAT / ADRES)",
    "SER": "FUR Servicios (detalle de servicios reclamados)",
    "IPO": "Informe policial de accidente / aviso a autoridad",
    "CRA": "Constancia de atención / certificación",
    "ADM": "Documento administrativo / otros soportes",
}

# Palabras sueltas para ver si los PDF titulan los documentos de otra forma.
PALABRAS_CANDIDATAS = (
    "DESCRIPCION",
    "QUIRURG",
    "OPERATORI",
    "GASTO",
    "CONSUMO",
    "INSUMO",
    "MATERIAL",
    "ADMINISTRACION",
    "MEDICAMENTO",
    "KARDEX",
    "RESULTADO",
    "LABORATORIO",
    "REPORTE",
    "INFORME",
    "ENFERMERIA",
    "EVOLUCION",
    "INGRESO",
    "EPICRISIS",
    "ORDEN",
    "PRESCRIP",
    "FORMULA",
    "AUTORIZACION",
    "RIPS",
)
HASTA = 5  # páginas que se muestran por documento o por CUPS

HOJAS_DE_DATOS = ("ARCHIVOS", "DOCUMENTOS", "LINEAS", "PALABRAS")
# Hoja → (encabezados, anchos de columna).
ENCABEZADOS: dict[str, tuple[list[str], list[int]]] = {
    "RESUMEN": (
        [
            "Factura",
            "# Objeción",
            "Cód.",
            "Plantilla",
            "CUPS",
            "Documentos que nombra",
            "¿Exige el CUPS en la página?",
            "PDF de la factura",
            "PDF con texto",
            "Lo que halla hoy el paso 3b",
            "Por qué no lo halla",
        ],
        [16, 10, 9, 20, 12, 44, 12, 10, 10, 60, 90],
    ),
    "ARCHIVOS": (
        [
            "Factura",
            "N.º en el índice",
            "Archivo",
            "Código del prefijo",
            "Qué es (Res. 2284/2023)",
            "Estado",
            "Páginas",
            "Páginas con texto",
        ],
        [16, 10, 48, 10, 44, 40, 9, 11],
    ),
    "DOCUMENTOS": (
        [
            "Factura",
            "Archivo",
            "Documento",
            f"Páginas (hasta {HASTA})",
            "Término hallado",
            "Páginas en total",
        ],
        [16, 48, 32, 16, 40, 10],
    ),
    "LINEAS": (
        [
            "Factura",
            "# Objeción",
            "Cód.",
            "Plantilla",
            "CUPS",
            "Archivo",
            f"Páginas con el CUPS (hasta {HASTA})",
            "Cuántas",
            "Solo los dígitos iniciales",
            f"Páginas con esos dígitos (hasta {HASTA})",
            "Cuántas (dígitos)",
        ],
        [16, 10, 9, 20, 14, 48, 16, 9, 12, 16, 10],
    ),
    "PALABRAS": (
        ["Factura", "Archivo", "Palabra", "Páginas que la traen"],
        [16, 48, 18, 12],
    ),
}


# Una página con menos letras que esto es casi seguro un escaneo con un pie o un
# sello (el mismo umbral de extraer_factura_pdf._texto_util).
MINIMO_DE_TEXTO = 30
CON_TEXTO = "CON TEXTO"
SIN_TEXTO = "SIN TEXTO (escaneado: sin OCR no se lee)"
NO_ESTA = "NO SE ENCONTRÓ EL ARCHIVO (¿está conectada la unidad Y:?)"
NO_ABRE = "NO SE PUDO ABRIR COMO PDF"


def codigo_del_prefijo(nombre: str) -> str:
    """El código de soporte del nombre del archivo («HEV_900006037_HUS1.pdf» →
    «HEV»), si es uno del catálogo; si no, vacío."""
    prefijo = prefijo_del_archivo(nombre)
    return prefijo if prefijo in CODIGOS_SOPORTE else ""


def paginas_con(planas: list[str], textos: tuple[str, ...]) -> list[tuple[int, str]]:
    """[(página contada desde 1, el primero de `textos` que esa página trae)]."""
    buscados = [(t, _sin_tildes(t)) for t in textos if _sin_tildes(t)]
    hallados = []
    for i, pagina in enumerate(planas):
        for original, t in buscados:
            if t in pagina:
                hallados.append((i + 1, original))
                break
    return hallados


def digitos_iniciales(cups: str) -> str:
    """«890275H» → «890275»; vacío si el CUPS ya es solo esos dígitos."""
    m = re.match(r"\d{4,}", str(cups or "").strip())
    return m.group(0) if m and m.group(0) != str(cups).strip() else ""


def leer_pdf(ruta: str) -> dict:
    """{archivo, estado, planas}. Lee con el mismo lector del paso 3b; las
    páginas (`planas`) se quedan en memoria y nunca se escriben."""
    p = Path(ruta)
    if not p.is_file():
        return {"archivo": p.name, "estado": NO_ESTA, "planas": []}
    leido = leer_pdfs([p])
    if not leido:
        return {"archivo": p.name, "estado": NO_ABRE, "planas": []}
    planas = leido[0][1]
    estado = CON_TEXTO if any(_con_texto(x) for x in planas) else SIN_TEXTO
    return {"archivo": p.name, "estado": estado, "planas": planas}


def _con_texto(pagina: str) -> bool:
    return len("".join(pagina.split())) >= MINIMO_DE_TEXTO


def _lista(paginas: list[tuple[int, str]]) -> str:
    return ", ".join(str(n) for n, _ in paginas[:HASTA]) + (" …" if len(paginas) > HASTA else "")


def _halla_hoy(hallazgos: dict) -> str:
    if not hallazgos:
        return "nada"
    return "; ".join(
        f"{doc}: {h['archivo']} p. {h['pagina']} ({como_se_hallo(h)})"
        for doc, h in hallazgos.items()
    )


OTRA_CORRIDA = (
    "La factura no está en soportes_por_factura_<GI>.json: ese archivo es de otra corrida del "
    "bot. Vuelva a correr el bot del lote y después este diagnóstico."
)


def por_que_no(
    plantilla: str, cups: str, pdfs: list[dict], hallazgos: dict, en_el_json: bool = True
) -> str:
    """Por qué la búsqueda de hoy no halla un documento, con lo medido."""
    if not en_el_json:
        return OTRA_CORRIDA
    if not pdfs:
        return "La factura no tiene PDF en las carpetas que recorrió el bot."
    con_texto = [p for p in pdfs if p["estado"] == CON_TEXTO]
    if not con_texto:
        if all(p["estado"] == SIN_TEXTO for p in pdfs):
            return "Ningún PDF tiene texto: son escaneados y sin OCR no se lee la página."
        return "Ningún PDF se pudo leer con texto (ver hoja ARCHIVOS)."
    documentos, alternativos = DOCUMENTOS_QUE_INVOCA[plantilla]
    exige = plantilla in EXIGE_EL_SERVICIO
    if alternativos and hallazgos:
        return ""
    # Revisión en contra del 27-10: con páginas escaneadas, «ningún PDF trae el
    # título» culpaba a los títulos cuando nadie pudo leer esas páginas.
    total = sum(len(p["planas"]) for p in pdfs if p["planas"])
    sin_texto = sum(1 for p in pdfs if p["planas"] for x in p["planas"] if not _con_texto(x))
    sin_leer = sum(1 for p in pdfs if p["estado"] in (NO_ESTA, NO_ABRE))
    motivos = []
    for doc in documentos:
        if doc in hallazgos:
            continue
        antes = len(motivos)
        terminos = TERMINOS_DE_LOS_DOCUMENTOS[doc]
        con_titulo = [(p, paginas_con(p["planas"], terminos)) for p in con_texto]
        con_titulo = [(p, pags) for p, pags in con_titulo if pags]
        if not con_titulo and (sin_texto or sin_leer):
            partes = []
            if sin_texto:
                partes.append(f"{sin_texto} de {total} páginas no tienen texto (escaneadas)")
            if sin_leer:
                partes.append(f"{sin_leer} PDF no se pudo leer (ver hoja ARCHIVOS)")
            motivos.append(
                f"{doc}: ningún PDF con texto trae «{'», «'.join(terminos)}»; "
                f"{' y '.join(partes)}, y el documento puede estar ahí"
            )
        elif not con_titulo:
            motivos.append(f"{doc}: ningún PDF trae «{'», «'.join(terminos)}»")
        elif exige and not str(cups or "").strip():
            motivos.append(f"{doc}: el título está, pero la glosa no trae CUPS y SOPORTE lo exige")
        elif exige:
            donde = "; ".join(f"{p['archivo']} p. {_lista(pags)}" for p, pags in con_titulo)
            motivos.append(
                f"{doc}: el título está ({donde}), pero ninguna de esas páginas nombra el "
                f"CUPS {cups}, y SOPORTE lo exige en la misma página"
            )
        else:
            motivos.append(f"{doc}: revisar (el título está y la búsqueda no lo tomó)")
        if len(motivos) > antes:
            motivos[-1] += _ni_en_su_archivo(doc, pdfs, cups)
    return " | ".join(motivos)


def _ni_en_su_archivo(doc: str, pdfs: list[dict], cups: str) -> str:
    """Lo que dice el archivo de ese documento según la Res. 2284 (DQX, PDX…),
    donde la búsqueda también mira: si nombra el CUPS y por qué esa página no
    valió, y cuántas de sus páginas no se pudieron leer (revisión del 27-10:
    sin eso se culpaba al archivo de lo que nadie leyó)."""
    prefijos = PREFIJOS_DE_LOS_DOCUMENTOS.get(doc, ())
    junto = _sin_tildes(cups)
    if not prefijos or not junto:
        return ""
    partes = []
    for p in pdfs:
        if prefijo_del_archivo(p["archivo"]) not in prefijos or not p["planas"]:
            continue
        con_el_cups = [(i + 1, junto) for i, x in enumerate(p["planas"]) if junto in x]
        if con_el_cups:
            parte = (
                f"{p['archivo']} lo nombra en p. {_lista(con_el_cups)}, pero con el título "
                "de otro documento o dentro de la hoja de gasto"
            )
        else:
            parte = f"{p['archivo']} no nombra el CUPS"
        sin = sum(1 for x in p["planas"] if not _con_texto(x))
        if sin:
            verbo = "no tiene" if sin == 1 else "no tienen"
            parte += f" ({sin} de sus {len(p['planas'])} páginas {verbo} texto: puede estar ahí)"
        partes.append(parte)
    return "".join(f"; {parte}" for parte in partes)


def diagnosticar_factura(
    factura: str, rutas: list[str], lineas: list[dict], en_el_json: bool = True
) -> dict:
    """Las filas de cada hoja para una factura, y lo que se dice en pantalla."""
    pdfs = [leer_pdf(r) for r in rutas]
    # Lo mismo que le llega a `ubicar_pruebas` en el paso 3b (`leer_pdfs(rutas)`).
    leidos = [(p["archivo"], p["planas"]) for p in pdfs if p["planas"]]
    filas: dict[str, list[list]] = {k: [] for k in ("RESUMEN", *HOJAS_DE_DATOS)}

    for n, p in enumerate(pdfs, 1):
        codigo = codigo_del_prefijo(p["archivo"])
        filas["ARCHIVOS"].append(
            [
                factura,
                n,
                p["archivo"],
                codigo,
                CODIGOS_SOPORTE.get(codigo, ""),
                p["estado"],
                len(p["planas"]) if p["planas"] else None,
                sum(1 for x in p["planas"] if _con_texto(x)) if p["planas"] else None,
            ]
        )
    con_texto = [p for p in pdfs if p["estado"] == CON_TEXTO]
    titulos = set()
    for p in con_texto:
        for doc, terminos in TERMINOS_DE_LOS_DOCUMENTOS.items():
            pags = paginas_con(p["planas"], terminos)
            if pags:
                titulos.add(doc)
                usados = list(dict.fromkeys(t for _, t in pags))
                filas["DOCUMENTOS"].append(
                    [factura, p["archivo"], doc, _lista(pags), ", ".join(usados), len(pags)]
                )
        for palabra in PALABRAS_CANDIDATAS:
            filas["PALABRAS"].append(
                [factura, p["archivo"], palabra, sum(1 for x in p["planas"] if palabra in x)]
            )

    resueltas = invocan = 0
    for d in sorted(lineas, key=lambda x: int(x.get("num") or 0)):
        plantilla = _tipo_de_la_plantilla(d.get("tipo"))
        cups = str(d.get("cups") or "").strip()
        cortos = digitos_iniciales(cups)
        for p in con_texto:
            pags = paginas_con(p["planas"], (cups,)) if cups else []
            pags_cortos = paginas_con(p["planas"], (cortos,)) if cortos else []
            filas["LINEAS"].append(
                [
                    factura,
                    d.get("num"),
                    d.get("code"),
                    plantilla,
                    cups or "(la glosa no trae CUPS)",
                    p["archivo"],
                    _lista(pags),
                    len(pags),
                    cortos,
                    _lista(pags_cortos) if cortos else "",
                    len(pags_cortos) if cortos else None,
                ]
            )
        if plantilla not in DOCUMENTOS_QUE_INVOCA:
            continue
        invocan += 1
        hallazgos = ubicar_pruebas(plantilla, leidos, cups)
        resueltas += 1 if hallazgos else 0
        documentos, alternativos = DOCUMENTOS_QUE_INVOCA[plantilla]
        filas["RESUMEN"].append(
            [
                factura,
                d.get("num"),
                d.get("code"),
                plantilla,
                cups,
                (" o " if alternativos else " y ").join(documentos),
                "SÍ" if plantilla in EXIGE_EL_SERVICIO else "NO",
                len(pdfs) if en_el_json else None,
                len(con_texto) if en_el_json else None,
                _halla_hoy(hallazgos),
                por_que_no(plantilla, cups, pdfs, hallazgos, en_el_json),
            ]
        )
    return {
        "filas": filas,
        "pdfs": len(pdfs),
        "con_texto": len(con_texto),
        "titulos": sorted(titulos),
        "invocan": invocan,
        "resueltas": resueltas,
    }


def _leame(gi: str, soportes: dict, facturas: list[str]) -> list[str]:
    """La hoja que explica el archivo a quien lo abra sin este chat."""
    recorridas = soportes.get("rutas_recorridas", []) or ["(ninguna)"]
    no_existen = soportes.get("rutas_que_no_existen", []) or ["(ninguna)"]
    return [
        f"Diagnóstico de los soportes del paquete {gi}",
        f"Generado el {datetime.now():%d-%m-%Y %H:%M} con "
        "tools\\glosas_dispensario\\diagnosticar_soportes.py (solo lectura).",
        "",
        "De dónde sale: dump_<GI>.json (las glosas del lote) y soportes_por_factura_<GI>.json "
        "(los PDF que el bot del lote halló en Y: para cada factura). No se recorrió Y: de nuevo.",
        "Para qué: saber por qué el paso 3b (P-117) no halló en los PDF los soportes que nombra "
        "la respuesta: si la factura no tenía PDF, si los PDF son escaneados sin texto, si los "
        "títulos que se buscan no son los que usan los PDF, o si la página no nombra el CUPS.",
        "Privacidad: no trae texto de las páginas (tienen datos de pacientes): solo nombres de "
        "archivo, códigos, números de página, los términos buscados y conteos.",
        "",
        "RESUMEN: una fila por glosa que nombra soportes: qué halla hoy la búsqueda y por qué no.",
        "ARCHIVOS: una fila por PDF de la factura, en el orden en que el bot los lee.",
        "DOCUMENTOS: en qué páginas aparece cada título que se busca, y con qué término.",
        "LINEAS: en qué páginas aparece el CUPS de cada glosa.",
        "PALABRAS: cuántas páginas de cada PDF traen cada palabra suelta.",
        "",
        f"Facturas revisadas ({len(facturas)}): {', '.join(facturas)}",
        "Carpetas que recorrió el bot:",
        *(f"    {r}" for r in recorridas),
        "Carpetas de la lista que NO existían cuando corrió el bot:",
        *(f"    {r}" for r in no_existen),
        "Carpetas que el bot no pudo recorrer (la red se cayó a mitad de camino):",
        *(f"    {r}" for r in (soportes.get("rutas_que_no_se_pudieron_recorrer") or ["(ninguna)"])),
        "Carpetas de radicación que había en Y: y el bot no recorrió (no estaban en su lista):",
        *(f"    {r}" for r in (soportes.get("carpetas_fuera_de_la_lista") or ["(ninguna)"])),
    ]


def escribir_excel(destino: Path, gi: str, soportes: dict, facturas: list[str], filas: dict):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    leame = wb.active
    leame.title = "LEAME"
    for renglon in _leame(gi, soportes, facturas):
        leame.append([renglon])
    leame["A1"].font = Font(bold=True, size=13)
    leame.column_dimensions["A"].width = 130
    for nombre in ("RESUMEN", *HOJAS_DE_DATOS):
        hoja = wb.create_sheet(nombre)
        columnas, anchos = ENCABEZADOS[nombre]
        hoja.append(columnas)
        for celda in hoja[1]:
            celda.font = Font(bold=True, color="FFFFFF")
            celda.fill = PatternFill("solid", fgColor="1F4E78")
            celda.alignment = Alignment(vertical="center", wrap_text=True)
        for fila in filas[nombre]:
            hoja.append(fila)
        for i, ancho in enumerate(anchos, 1):
            hoja.column_dimensions[get_column_letter(i)].width = ancho
        hoja.freeze_panes = "A2"
        if hoja.max_row > 1:
            hoja.auto_filter.ref = hoja.dimensions
    wb.save(destino)


def _cargar(ruta: Path):
    return json.loads(ruta.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        "--gi-carpeta",
        type=Path,
        required=True,
        help="La carpeta del paquete GI (la que creó el bot del lote)",
    )
    parser.add_argument(
        "--facturas",
        nargs="*",
        default=None,
        help="Solo estas facturas (por defecto, las que tienen glosas que nombran soportes)",
    )
    args = parser.parse_args(argv)
    # PowerShell 5.1 entrega «"D:\...\GI\"» con la comilla pegada al final.
    crudo = str(args.gi_carpeta).strip()
    ruta_txt, _comilla, resto = crudo.partition('"')
    if resto.strip():
        print(
            f"  Ojo: lo que venía después de la ruta («{resto.strip()}») se ignoró. Quite la "
            "barra del final de la ruta y vuelva a escribirlo."
        )
    carpeta = Path(ruta_txt.strip() or crudo).expanduser().resolve()
    gi = carpeta.name
    if not carpeta.is_dir():
        print(
            f"No encuentro la carpeta del paquete: {carpeta}\n"
            "Revise la ruta y póngala entre comillas, sin la barra al final."
        )
        return 1
    dump = carpeta / f"dump_{gi}.json"
    json_soportes = carpeta / f"soportes_por_factura_{gi}.json"
    if not dump.is_file():
        print(
            f"No está {dump.name} en {carpeta}.\n"
            "Ese archivo lo escribe el bot del lote (bot_lote_dispensario.py). Revise que la "
            "carpeta sea la del paquete GI y que el nombre de la carpeta sea el código GI."
        )
        return 1
    if not json_soportes.is_file():
        print(
            f"No está {json_soportes.name} en {carpeta}.\n"
            "Ese archivo lo escribe el bot del lote desde el 27-10-2026, y este lote se corrió "
            "antes. Vuelva a correr el bot del lote con --sin-cargue (no sube nada al portal) y "
            "después este diagnóstico. Este diagnóstico no recorre Y: por su cuenta.\n"
            "Ojo: el bot reescribe el Excel de respuestas de la carpeta del GI, y tarda varios "
            "minutos (recorre Y:). Si ese Excel ya tiene correcciones suyas, corra el bot con el "
            "mismo --gi y con --base apuntando a otra carpeta (por ejemplo "
            '--base "D:\\USUARIO CARTERA\\Documents\\DIAGNOSTICOS"), y pase aquí la carpeta '
            "<base>\\<GI> que crea el bot."
        )
        return 1
    try:
        lineas = _cargar(dump)
        soportes = _cargar(json_soportes)
    except (OSError, ValueError) as e:
        print(f"No pude leer los archivos del paquete ({type(e).__name__}): {e}")
        return 1

    asegurar_dependencias()
    pdfs_por_factura: dict[str, list[str]] = soportes.get("facturas", {})
    conocidas = {factura_corta(f): f for f in [*pdfs_por_factura, *(d["factura"] for d in lineas)]}
    if args.facturas:
        facturas = []
        pedidas = [x for v in args.facturas for x in v.split(",") if x.strip()]
        for pedida in pedidas:
            fac = conocidas.get(factura_corta(pedida.strip().upper()))
            if fac is None:
                print(f"  ({pedida} no está en el lote de {gi}: se salta)")
            elif fac not in facturas:
                facturas.append(fac)
    else:
        facturas = sorted(
            {
                d["factura"]
                for d in lineas
                if _tipo_de_la_plantilla(d.get("tipo")) in DOCUMENTOS_QUE_INVOCA
            }
        )
    if not facturas and args.facturas:
        print(f"Ninguna de las facturas pedidas está en el lote de {gi}: revise el número.")
        return 1
    if not facturas:
        print("No hay facturas que revisar: ninguna glosa del lote nombra soportes.")
        return 1

    print(f"Diagnóstico de soportes de {gi}: {len(facturas)} factura(s). Solo lectura.")
    for ruta in soportes.get("rutas_que_no_existen", []):
        print(f"  (cuando corrió el bot, no existía: {ruta})")
    for ruta in soportes.get("rutas_que_no_se_pudieron_recorrer", []):
        print(f"  (cuando corrió el bot, no se pudo recorrer: {ruta})")
    for ruta in soportes.get("carpetas_fuera_de_la_lista", []):
        print(f"  (en Y: había y el bot no la recorrió: {ruta})")
    otra_corrida = [f for f in facturas if f not in pdfs_por_factura]
    if otra_corrida:
        print(
            f"  OJO: {len(otra_corrida)} factura(s) del lote no están en {json_soportes.name}: "
            "ese archivo es de otra corrida del bot. Vuelva a correr el bot del lote."
        )
    filas: dict[str, list[list]] = {k: [] for k in ("RESUMEN", *HOJAS_DE_DATOS)}
    total = {"sin_pdf": 0, "otra": 0, "pdfs": 0, "con_texto": 0, "invocan": 0, "resueltas": 0}
    for n, fac in enumerate(facturas, 1):
        rutas = pdfs_por_factura.get(fac, [])
        print(f"  {n}/{len(facturas)} {fac}: ", end="", flush=True)
        en_el_json = fac in pdfs_por_factura
        r = diagnosticar_factura(fac, rutas, [d for d in lineas if d["factura"] == fac], en_el_json)
        print(f"{r['pdfs']} PDF, {r['con_texto']} con texto", flush=True)
        if not en_el_json:
            print(f"      no está en {json_soportes.name}: es de otra corrida del bot")
        elif not rutas:
            print("      sin PDF en las carpetas que recorrió el bot")
        elif r["invocan"]:
            titulos = ", ".join(t.lower() for t in r["titulos"]) or "ninguno"
            print(
                f"      títulos hallados: {titulos} | glosas con soporte hallado hoy: "
                f"{r['resueltas']} de {r['invocan']}"
            )
        for k in filas:
            filas[k].extend(r["filas"][k])
        if not en_el_json:
            total["otra"] += 1
        elif not rutas:
            total["sin_pdf"] += 1
        for k in ("pdfs", "con_texto", "invocan", "resueltas"):
            total[k] += r[k]

    destino = carpeta / f"DIAGNOSTICO_SOPORTES_{gi}.xlsx"
    try:
        escribir_excel(destino, gi, soportes, facturas, filas)
    except PermissionError:
        print(f"\nNo pude guardar {destino}: ¿está abierto en Excel? Ciérrelo y vuelva a correr.")
        return 1
    print(
        f"\nFacturas sin PDF: {total['sin_pdf']} de {len(facturas)}"
        + (f" (y de otra corrida: {total['otra']})" if total["otra"] else "")
        + ". "
        f"PDF de esas facturas: {total['pdfs']}, con texto: {total['con_texto']}.\n"
        f"Glosas que nombran soportes: {total['invocan']}; la búsqueda de hoy halla soporte en "
        f"{total['resueltas']}.\n"
        f"El detalle quedó en: {destino}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
