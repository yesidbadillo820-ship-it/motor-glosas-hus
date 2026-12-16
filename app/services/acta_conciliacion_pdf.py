"""El acta de conciliación en PDF, con la cara del acta N° 868 (06-10-2026).

Pedido de Yesid, con el PDF del acta N° 868 de COLMENA ARL en la mano: «el
PDF que se debe descargar es así como el que le envío». Hasta ese día el
«Acta firmable (PDF)» era una página web que el auditor imprimía con
Ctrl+P, con otra cara: sin logos, con otras columnas y sin los datos del
encabezado del acta.

Este PDF repite la hoja del modelo 2026 (`plantillas/ACTA_SINAC_2026.xlsx`):

  · los dos logos (SINAC a la izquierda, el HUS a la derecha), sacados del
    mismo modelo, y el título en la franja azul;
  · el encabezado: NIT, razón social, fecha, número de acta, periodo,
    cantidad de facturas y los cinco valores;
  · la tabla de 21 columnas, con sus títulos repetidos en cada página;
  · la fila TOTAL, las observaciones, la cláusula de mérito ejecutivo y las
    firmas, con la entidad de cada una encima.

Se arma con lo que el acta DICE (`leer_acta`), no con un cálculo aparte:
así el PDF y el Excel de la misma mesa traen las mismas cifras. Un texto
largo se ve completo: la celda crece, no se corta como en la hoja impresa.
"""

from __future__ import annotations

import io
from datetime import date, datetime
from typing import Any, Optional

from app.services.acta_conciliacion_excel import (
    Acta,
    LineaActa,
    _fecha_de,
    numero_de_acta_limpio,
)
from app.services.tabla_pdf_entre_hojas import alto_de_la_hoja, tabla_entre_hojas
from app.services.tramos import _NO_EXISTE

AZUL = "#033783"  # el azul de las franjas del modelo 2026
TITULO = (
    "FORMATO DE ACTA DE CONCILIACION DE CUENTAS MÉDICAS SINAC S.C - "
    "ESE HOSPITAL UNIVERSITARIO DE SANTANDER"
)
MERITO_EJECUTIVO = (
    "Esta acta presta merito ejecutivo para todos los efectos civiles, en el sentido "
    "de garantizar el cumplimiento de las obligaciones aquí contenidas."
)
ENTIDAD_HOSPITAL = "SINAC S.C - ESE HOSPITAL UNIVERSITARIO DE SANTANDER"

# Las 21 columnas, con los títulos del acta N° 868. El ancho va en puntos,
# medido para que la palabra más larga de cada una quepa entera con la letra
# del PDF («ADMINISTRATIVA», «$ 258.179.967», «HUS0000353483»). Las tres
# columnas de texto (0 acá) se reparten lo que sobra de la hoja.
COLUMNAS: tuple[tuple[str, float], ...] = (
    ("ITEM", 18),
    ("ACTA", 29),
    ("NUMERO FACTURA", 39),
    ("FECHA FACTURA", 30),
    ("TIPO DE GLOSA ADM - MIX - MED", 47),
    ("TIPIFICACION", 42),
    ("COD GLOSA", 25),
    ("DESCRIPCION GLOSA", 0),
    ("VALOR FACTURA", 35),
    ("VALOR GLOSA INICIAL", 35),
    ("VALOR PENDIENTE POR CONCILIAR", 35),
    ("VALOR ACEPTA IPS", 35),
    ("VALOR LEVANTA ENTIDAD", 35),
    ("VALOR RATIFICADO", 35),
    ("DESCRIPCION DE CONCILIACION", 0),
    ("OBSERVACION NOTA CREDITO", 0),
    ("ABOGADO ASIGNADO", 31),
    ("VALOR ACEPTADO EN GLOSA INICIAL", 35),
    ("CENTRO DE COSTO", 26),
    ("CUENTA CONTABLE", 31),
    ("VALOR REFACTURAR", 35),
)
# Las columnas de texto: descripción de la glosa, de la conciliación y
# observación de la nota crédito.
_TEXTO = (7, 14, 15)
_MINIMO_TEXTO = 0.2  # de lo que sobra, lo mínimo que se lleva cada una


def anchos_de_texto(acta: Acta, sobra: float) -> dict[int, float]:
    """Lo que sobra de la hoja se reparte según cuánto texto trae cada
    columna EN ESTA acta. En la de S.O.S. las descripciones son largas y la
    observación va vacía; en la de FAMISANAR es al revés. Con un reparto
    fijo, el acta de FAMISANAR salía de 37 páginas."""
    largo = {i: 1 + sum(len(str(_celdas(ln, 0)[i] or "")) for ln in acta.lineas) for i in _TEXTO}
    total = sum(largo.values())
    libre = 1 - _MINIMO_TEXTO * len(_TEXTO)
    return {i: sobra * (_MINIMO_TEXTO + libre * largo[i] / total) for i in _TEXTO}


def pesos(valor: float) -> str:
    """«$ 8.201.884», y «$ -» para el cero, como el formato contable del acta."""
    v = round(float(valor or 0))
    if v == 0:
        return "$ -"
    texto = f"{abs(v):,}".replace(",", ".")
    return f"$ -{texto}" if v < 0 else f"$ {texto}"


def _fecha(valor: Any) -> str:
    if isinstance(valor, (date, datetime)):
        f = valor.date() if isinstance(valor, datetime) else valor
    else:
        f = _fecha_de(valor)
        if f is None:
            return str(valor or "").strip()
    return f.strftime("%d/%m/%Y")


def _esc(texto: Any) -> str:
    return (
        str(texto or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", "<br/>")
    )


def logos_del_modelo(modelo: Optional[bytes]) -> tuple[Optional[bytes], Optional[bytes]]:
    """Los dos logos del modelo: (el de la izquierda, el de la derecha).

    En el modelo 2026 el de SINAC está anclado en la columna D y el del HUS
    en la T. Se ordenan por columna, no por nombre: si el área cambia un
    logo en el modelo, el PDF lo toma solo.
    """
    if not modelo:
        return None, None
    try:
        import openpyxl

        ws = openpyxl.load_workbook(io.BytesIO(modelo))["ACTA"]
        imagenes = sorted(ws._images, key=lambda i: i.anchor._from.col)
        datos = [i._data() for i in imagenes]
    except Exception:  # noqa: BLE001 - sin logos el acta igual sale
        return None, None
    if len(datos) < 2:
        return (datos[0] if datos else None), None
    return datos[0], datos[-1]


def totales(acta: Acta) -> dict[str, float]:
    """Las sumas del acta. El valor de cada factura se cuenta UNA vez,
    aunque traiga varias glosas (en la 868: $8.201.884 + $417.300)."""
    por_factura: dict[str, float] = {}
    suma = {
        k: 0.0
        for k in (
            "glosa_inicial",
            "pendiente",
            "acepta_ips",
            "levanta_entidad",
            "ratificado",
            "valor_aceptado_tramite",
            "valor_refacturar",
        )
    }
    for ln in acta.lineas:
        por_factura[ln.factura] = max(por_factura.get(ln.factura, 0.0), ln.valor_factura)
        for k in suma:
            suma[k] += getattr(ln, k) or 0.0
    suma["valor_factura"] = sum(por_factura.values())
    suma["facturas"] = len(por_factura)
    return suma


def _celdas(ln: LineaActa, n: int) -> list[Any]:
    return [
        ln.item or str(n),
        ln.radicado,
        ln.factura,
        _fecha(ln.fecha_factura),
        ln.tipo_glosa,
        ln.tipificacion,
        ln.cod_glosa,
        ln.descripcion,
        pesos(ln.valor_factura),
        pesos(ln.glosa_inicial),
        pesos(ln.pendiente),
        pesos(ln.acepta_ips),
        pesos(ln.levanta_entidad),
        pesos(ln.ratificado),
        ln.texto_conciliacion,
        ln.observacion_nc,
        ln.abogado,
        pesos(ln.valor_aceptado_tramite),
        ln.centro_costo,
        ln.cuenta_contable,
        pesos(ln.valor_refacturar),
    ]


# Las columnas de plata: van a la derecha.
_DINERO = {8, 9, 10, 11, 12, 13, 17, 20}


#: Lo que `_pdf_acta_observaciones_y_firmas` le devuelve a `pdf_acta`.
_SALIDAS_DE_PDF_ACTA_2 = (
    "cuadro_firmas",
    "pie",
)


def _pdf_acta_observaciones_y_firmas(
    *,
    Spacer,
    Table,
    TableStyle,
    acta,
    ancho,
    e_firma_correo,
    e_firma_dato,
    e_firma_ent,
    e_firma_nombre,
    e_firma_rot,
    e_merito,
    e_obs,
    linea,
    p,
    i=_NO_EXISTE,
) -> dict:
    """El acta en PDF, 2 de 2: las observaciones, el mérito ejecutivo y las firmas, de a dos por
    renglón.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `pdf_acta`, con sus comentarios y en el mismo
    orden.

    Devuelve, con los mismos nombres, lo que `pdf_acta` lee después.
    """
    # Lo que no existía en `pdf_acta` tampoco existe aquí.
    if i is _NO_EXISTE:
        del i
    # ── 5. Observaciones y mérito ejecutivo ──
    propias = [o for o in acta.observaciones if "MERITO EJECUTIVO" not in o.upper()]
    merito = next(
        (o for o in acta.observaciones if "MERITO EJECUTIVO" in o.upper()), MERITO_EJECUTIVO
    )
    pie = Table(
        [
            [p("Observaciones:", e_obs)],
            [p("<br/>".join(_esc(o) for o in propias), e_firma_dato)],
            [p(_esc(merito), e_merito)],
        ],
        colWidths=[ancho],
    )
    pie.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.6, linea),
                ("LINEABOVE", (0, 2), (-1, 2), 0.6, linea),
                ("LINEBELOW", (0, 2), (-1, 2), 0.6, linea),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )

    # ── 6. Las firmas, de a dos por renglón ──
    def bloque(firma: dict[str, str]) -> Table:
        entidad = firma.get("entidad") or ENTIDAD_HOSPITAL
        datos = Table(
            [
                [p("NOMBRE:", e_firma_rot), p(_esc(firma.get("nombre")), e_firma_nombre)],
                [p("CARGO:", e_firma_rot), p(_esc(firma.get("cargo")), e_firma_dato)],
                [p("CORREO", e_firma_rot), p(_esc(firma.get("correo")), e_firma_correo)],
            ],
            colWidths=[38, ancho / 2 - 90],
        )
        datos.setStyle(
            TableStyle(
                [
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0.5),
                ]
            )
        )
        caja = Table(
            [[Spacer(1, 34)], [p(_esc(entidad), e_firma_ent)], [datos]],
            colWidths=[ancho / 2 - 40],
        )
        caja.setStyle(
            TableStyle(
                [
                    ("LINEABOVE", (0, 1), (-1, 1), 0.6, linea),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        return caja

    firmas = [f for f in acta.firmas if (f or {}).get("nombre")]
    filas_firma = []
    for i in range(0, len(firmas), 2):
        par = firmas[i : i + 2]
        filas_firma.append([bloque(f) for f in par] + ([""] if len(par) == 1 else []))
    if not filas_firma:
        # Sin firmas escritas: dos espacios para firmar a mano.
        filas_firma = [[bloque({"nombre": ""}), bloque({"nombre": ""})]]
    cuadro_firmas = Table(filas_firma, colWidths=[ancho / 2, ancho / 2])
    cuadro_firmas.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_PDF_ACTA_2}


#: Lo que `_pdf_acta_el_encabezado_y_la_tabla` le devuelve a `pdf_acta`.
_SALIDAS_DE_PDF_ACTA_1 = (
    "fila1",
    "fila2",
    "tabla",
    "titulo",
    "i",
)


def _pdf_acta_el_encabezado_y_la_tabla(
    *,
    Image,
    ParagraphStyle,
    Table,
    TableStyle,
    acta,
    ancho,
    azul,
    e_cab,
    e_celda,
    e_celda_c,
    e_celda_d,
    e_dato,
    e_dato_der,
    e_rot,
    e_titulo,
    e_total,
    e_total_c,
    linea,
    margen,
    modelo,
    p,
    pagina,
    total,
) -> dict:
    """El acta en PDF, 1 de 2: los logos y el título, el NIT y la razón social, el periodo con
    los cinco valores y la tabla de las glosas, que puede seguir en la hoja siguiente.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `pdf_acta`, con sus comentarios y en el mismo
    orden.

    Devuelve, con los mismos nombres, lo que `pdf_acta` lee después.
    """
    # ── 1. Logos y título ──
    izq, der = logos_del_modelo(modelo)

    def logo(datos: Optional[bytes], alto: float, ancho_max: float) -> Any:
        if not datos:
            return ""
        try:
            from reportlab.lib.utils import ImageReader

            w, h = ImageReader(io.BytesIO(datos)).getSize()
            escala = min(alto / h, ancho_max / w)
            return Image(io.BytesIO(datos), width=w * escala, height=h * escala)
        except Exception:  # noqa: BLE001
            return ""

    a_logo = ancho * 0.19
    titulo = Table(
        [[logo(izq, 46, a_logo - 10), p(TITULO, e_titulo), logo(der, 46, a_logo - 10)]],
        colWidths=[a_logo, ancho - 2 * a_logo, a_logo],
        rowHeights=[56],
    )
    titulo.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (1, 0), (1, 0), azul),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("BOX", (0, 0), (-1, -1), 0.6, linea),
                ("INNERGRID", (0, 0), (-1, -1), 0.6, linea),
            ]
        )
    )

    # ── 2. NIT, razón social, fecha y número de acta ──
    fecha = _fecha(acta.fecha_conciliacion) if acta.fecha_conciliacion else ""
    fila1 = Table(
        [
            [
                p("NIT:", e_rot),
                p(_esc(acta.nit), e_dato),
                p("Razon Social :", e_rot),
                p(_esc(acta.razon_social), e_dato),
                p("FECHA CONCILIACION", e_rot),
                p(_esc(fecha), e_dato),
                p("NUMERO ACTA", e_rot),
                p(_esc(acta.numero_acta), e_dato),
            ]
        ],
        colWidths=[w * ancho for w in (0.05, 0.13, 0.08, 0.34, 0.13, 0.13, 0.07, 0.07)],
    )
    fila1.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), azul),
                ("BACKGROUND", (2, 0), (2, 0), azul),
                ("BACKGROUND", (4, 0), (4, 0), azul),
                ("BACKGROUND", (6, 0), (6, 0), azul),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOX", (0, 0), (-1, -1), 0.6, linea),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, linea),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )

    # ── 3. Periodo, cantidad de facturas y los cinco valores ──
    pares = (
        ("PERIODO DE CONCILIACION", acta.periodo, 0.12, 0.12, False),
        ("CANTIDAD FACTURAS", str(int(total["facturas"])), 0.08, 0.04, False),
        ("VALOR A CONCILIAR", pesos(total["pendiente"]), 0.07, 0.08, True),
        ("VALOR ACEPTA IPS", pesos(total["acepta_ips"]), 0.07, 0.08, True),
        ("VALOR LEVANTA EPS", pesos(total["levanta_entidad"]), 0.07, 0.08, True),
        ("VALOR RATIFICADO", pesos(total["ratificado"]), 0.08, 0.08, True),
        ("VALOR REFACTURAR", pesos(total["valor_refacturar"]), 0.08, 0.08, True),
    )
    celdas2, anchos2, estilos2 = [], [], []
    for n, (rotulo, valor, a_rot, a_val, plata) in enumerate(pares):
        celdas2 += [p(rotulo, e_rot), p(_esc(valor), e_dato_der if plata else e_dato)]
        anchos2 += [a_rot, a_val]
        estilos2.append(("BACKGROUND", (2 * n, 0), (2 * n, 0), azul))
    escala = ancho / sum(anchos2)
    fila2 = Table([celdas2], colWidths=[a * escala for a in anchos2])
    fila2.setStyle(
        TableStyle(
            estilos2
            + [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOX", (0, 0), (-1, -1), 0.6, linea),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, linea),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )

    # ── 4. La tabla del acta, con su fila TOTAL ──
    de_texto = anchos_de_texto(acta, ancho - sum(a for _, a in COLUMNAS))
    anchos = [a or de_texto[i] for i, (_, a) in enumerate(COLUMNAS)]
    filas: list[list[Any]] = [[p(t, e_cab) for t, _ in COLUMNAS]]
    for n, ln in enumerate(acta.lineas, start=1):
        fila = []
        for i, valor in enumerate(_celdas(ln, n)):
            if i in _DINERO:
                fila.append(p(_esc(valor), e_celda_d))
            elif i in (0, 1, 2, 3, 4, 6, 16, 18, 19):
                fila.append(p(_esc(valor), e_celda_c))
            else:
                fila.append(p(_esc(valor), e_celda))
        filas.append(fila)
    fila_total = [""] * len(COLUMNAS)
    # «TOTAL» va centrado sobre dos columnas (COD GLOSA y DESCRIPCION) sin
    # combinar celdas (ver la nota de la tabla, abajo): el párrafo se estira
    # por la derecha sobre la columna vecina, con sangría negativa, y entre
    # las dos no se dibuja raya (ver `rejilla`).
    fila_total[6] = p(
        "TOTAL", ParagraphStyle("total_doble", parent=e_total_c, rightIndent=-anchos[7])
    )
    for i, clave in (
        (8, "valor_factura"),
        (9, "glosa_inicial"),
        (10, "pendiente"),
        (11, "acepta_ips"),
        (12, "levanta_entidad"),
        (13, "ratificado"),
        (17, "valor_aceptado_tramite"),
        (20, "valor_refacturar"),
    ):
        fila_total[i] = p(pesos(total[clave]), e_total)
    filas.append(fila_total)
    ultima = len(filas) - 1
    rejilla = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOX", (0, 0), (-1, -1), 0.6, linea),
        # La rejilla de adentro llega hasta el último renglón; en la fila
        # TOTAL van las mismas rayas que dibujaba la celda combinada: todas,
        # menos la que partiría «TOTAL» en dos.
        ("INNERGRID", (0, 0), (-1, ultima - 1), 0.3, linea),
        ("LINEABOVE", (0, ultima), (-1, ultima), 0.3, linea),
        ("LINEAFTER", (0, ultima), (5, ultima), 0.3, linea),
        ("LINEAFTER", (7, ultima), (len(COLUMNAS) - 2, ultima), 0.3, linea),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    # Un renglón puede ser más alto que una hoja (en el acta NUEVA_1 hay
    # descripciones de 570 puntos): se parte entre dos páginas en vez de
    # tumbar el PDF entero.
    #
    # 23-10-2026: el acta de la mesa del 22-10 (11.239 renglones) no terminaba
    # el PDF ni en 14 minutos, y pasaba de 3 GB. Cada vez que la tabla se parte
    # en una página, reportlab vuelve a calcular las celdas combinadas de TODO
    # lo que falta, y la única era «TOTAL», en la última fila: con mil páginas,
    # mil veces la tabla entera. Ahora la tabla no tiene celdas combinadas (ver
    # «TOTAL» arriba) y es una LongTable, que deja de medir cuando la hoja se
    # llena. La fila TOTAL sigue dentro de la tabla: si cae sola en una página
    # nueva, lleva encima la fila de títulos, como siempre.
    #
    # Los renglones más altos que media hoja van con el texto arriba y no al
    # centro. Centrados, al partirlos entre páginas reportlab dejaba páginas
    # con solo la fila de títulos repetida (12 de 19 con seis descripciones
    # reales de la hoja del 22-10) y podía perder una línea de texto. Los
    # demás renglones se ven igual que siempre.
    alto_media_hoja = (pagina[1] - 2 * margen) / 2
    altos = []
    for n in range(1, ultima):
        alto = max(
            (celda.wrap(anchos[i] - 4, 10**7)[1] for i, celda in enumerate(filas[n]) if celda),
            default=0,
        )
        if alto > alto_media_hoja:
            altos.append(("VALIGN", (0, n), (-1, n), "TOP"))
    #
    # 22-10-2026, acta Nº 899 («que cuando descargue un pdf no me salgan
    # montados»): con la tabla de reportlab tal cual, el encabezado salía otra
    # vez a mitad de hoja y la glosa siguiente quedaba partida. Ahora un
    # renglón que cabe en una hoja pasa entero a la siguiente y solo se parte
    # el más alto que una hoja (ver `tabla_pdf_entre_hojas.py`). Sigue siendo
    # una LongTable (`larga=True`).
    tabla = tabla_entre_hojas(
        filas, alto_de_la_hoja(pagina[1], margen, margen), larga=True, colWidths=anchos
    )
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), azul),
                ("BACKGROUND", (0, ultima), (-1, ultima), azul),
            ]
            + rejilla
            + altos
        )
    )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_PDF_ACTA_1}


def pdf_acta(acta: Acta, modelo: Optional[bytes] = None) -> bytes:
    """El acta en PDF, hoja horizontal, como el acta N° 868."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import (
        Image,
        KeepTogether,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    azul = colors.HexColor(AZUL)
    blanco = colors.white
    linea = colors.HexColor("#000000")

    def estilo(nombre: str, tam: float, negrita: bool = False, **extra) -> ParagraphStyle:
        return ParagraphStyle(
            nombre,
            fontName="Times-Bold" if negrita else "Times-Roman",
            fontSize=tam,
            leading=tam * 1.18,
            **extra,
        )

    e_titulo = estilo("titulo", 11, True, alignment=TA_CENTER, textColor=blanco)
    e_rot = estilo("rotulo", 5.6, True, alignment=TA_CENTER, textColor=blanco)
    e_dato = estilo("dato", 7, True, alignment=TA_CENTER)
    e_dato_der = estilo("dato_der", 6.4, True, alignment=TA_RIGHT)
    e_cab = estilo("cabecera", 4.6, True, alignment=TA_CENTER, textColor=blanco)
    e_celda = estilo("celda", 4.8, False, alignment=TA_LEFT)
    e_celda_c = estilo("celda_c", 4.8, False, alignment=TA_CENTER)
    e_celda_d = estilo("celda_d", 4.8, False, alignment=TA_RIGHT)
    e_total = estilo("total", 5.2, True, alignment=TA_RIGHT, textColor=blanco)
    e_total_c = estilo("total_c", 5.6, True, alignment=TA_CENTER, textColor=blanco)
    e_obs = estilo("obs", 6, True, alignment=TA_LEFT)
    e_merito = estilo("merito", 8.5, True, alignment=TA_LEFT)
    e_firma_ent = estilo("firma_ent", 5.6, True, alignment=TA_CENTER)
    e_firma_rot = estilo("firma_rot", 5.4, True, alignment=TA_LEFT)
    e_firma_dato = estilo("firma_dato", 5.6, False, alignment=TA_LEFT)
    e_firma_nombre = estilo("firma_nombre", 5.6, True, alignment=TA_LEFT)
    e_firma_correo = estilo(
        "firma_correo", 5.4, False, alignment=TA_LEFT, textColor=colors.HexColor("#1D4ED8")
    )

    pagina = landscape(A4)
    margen = 22
    ancho = pagina[0] - 2 * margen
    total = totales(acta)

    class _ParrafoQueRecuerda(Paragraph):
        """Un párrafo que no vuelve a medirse si el ancho no cambió.

        23-10-2026: al partir la tabla en páginas, reportlab mide cada celda
        unas 13 veces, y con las descripciones de la hoja del 22-10 (1.239 de
        más de 5.000 letras) era lo que más tardaba. La medida solo depende
        del ancho (`Paragraph.wrap` no usa el alto): con el mismo ancho, la
        misma respuesta. Con 200 renglones reales: de 13,0 s a 6,3 s, con el
        mismo PDF.
        """

        def wrap(self, availWidth, availHeight):
            medida = self.__dict__.get("_medida")
            if medida is not None and medida[0] == availWidth:
                _, self.width, self._wrapWidths, self.blPara, self.height = medida
                return self.width, self.height
            resultado = Paragraph.wrap(self, availWidth, availHeight)
            # Con ancho casi cero Paragraph contesta «no cabe» sin medir: no
            # hay medida nueva que guardar.
            if availWidth > 0.001 and hasattr(self, "blPara"):
                self._medida = (availWidth, self.width, self._wrapWidths, self.blPara, self.height)
            return resultado

    p = _ParrafoQueRecuerda

    # Fase 2b: movido tal cual a `_pdf_acta_el_encabezado_y_la_tabla`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _pdf_acta_1 = _pdf_acta_el_encabezado_y_la_tabla(
        Image=Image,
        ParagraphStyle=ParagraphStyle,
        Table=Table,
        TableStyle=TableStyle,
        acta=acta,
        ancho=ancho,
        azul=azul,
        e_cab=e_cab,
        e_celda=e_celda,
        e_celda_c=e_celda_c,
        e_celda_d=e_celda_d,
        e_dato=e_dato,
        e_dato_der=e_dato_der,
        e_rot=e_rot,
        e_titulo=e_titulo,
        e_total=e_total,
        e_total_c=e_total_c,
        linea=linea,
        margen=margen,
        modelo=modelo,
        p=p,
        pagina=pagina,
        total=total,
    )
    fila1 = _pdf_acta_1["fila1"]
    fila2 = _pdf_acta_1["fila2"]
    tabla = _pdf_acta_1["tabla"]
    titulo = _pdf_acta_1["titulo"]
    if _pdf_acta_1["i"] is not _NO_EXISTE:
        i = _pdf_acta_1["i"]

    # Fase 2b: movido tal cual a `_pdf_acta_observaciones_y_firmas`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _pdf_acta_2 = _pdf_acta_observaciones_y_firmas(
        Spacer=Spacer,
        Table=Table,
        TableStyle=TableStyle,
        acta=acta,
        ancho=ancho,
        e_firma_correo=e_firma_correo,
        e_firma_dato=e_firma_dato,
        e_firma_ent=e_firma_ent,
        e_firma_nombre=e_firma_nombre,
        e_firma_rot=e_firma_rot,
        e_merito=e_merito,
        e_obs=e_obs,
        linea=linea,
        p=p,
        i=locals().get("i", _NO_EXISTE),
    )
    cuadro_firmas = _pdf_acta_2["cuadro_firmas"]
    pie = _pdf_acta_2["pie"]

    # ── El marco de la hoja y el pie de página ──
    # «Nº» lo pone el pie: un «N° 899» escrito en la mesa no sale doble.
    numero = numero_de_acta_limpio(acta.numero_acta)

    def decorar(lienzo, doc) -> None:
        lienzo.saveState()
        lienzo.setLineWidth(0.8)
        lienzo.rect(margen - 6, margen - 6, ancho + 12, pagina[1] - 2 * margen + 12)
        lienzo.setFont("Times-Roman", 6)
        lienzo.setFillColor(colors.HexColor("#555555"))
        lienzo.drawRightString(
            margen + ancho,
            margen - 15,
            f"Acta Nº {numero} · página {doc.page}" if numero else f"Página {doc.page}",
        )
        lienzo.restoreState()

    salida = io.BytesIO()
    doc = SimpleDocTemplate(
        salida,
        pagesize=pagina,
        leftMargin=margen,
        rightMargin=margen,
        topMargin=margen,
        bottomMargin=margen,
        title=f"Acta de conciliación Nº {numero} · {acta.razon_social}".strip(" ·"),
        author=ENTIDAD_HOSPITAL,
    )
    doc.build(
        [
            titulo,
            fila1,
            fila2,
            Spacer(1, 4),
            tabla,
            Spacer(1, 2),
            KeepTogether([pie, Spacer(1, 6), cuadro_firmas]),
        ],
        onFirstPage=decorar,
        onLaterPages=decorar,
    )
    return salida.getvalue()
