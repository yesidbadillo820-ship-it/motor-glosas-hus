"""PDF radicable de la respuesta de glosa (documento formal).

Varias EPS exigen subir un PDF con la respuesta del hospital para
radicar la objeción en sus portales. Este servicio convierte el
dictamen (que se guarda como HTML) en un documento formal:

  - Encabezado institucional: ESE HOSPITAL UNIVERSITARIO DE SANTANDER
    + "RESPUESTA A GLOSA / OBJECIÓN" + fecha en hora de Colombia
    (America/Bogota — nunca datetime.now() naive).
  - Bloque de datos: entidad, factura, código glosa, valor objetado
    (formato COP), código respuesta, paciente si existe.
  - Cuerpo: la tabla de cabecera del dictamen se reconstruye como
    Table de reportlab; el resto del HTML pasa a párrafos limpios vía
    app/utils/html_a_texto (sin tags crudos).
  - Pie: aviso "Generado por IA GLOSAS SINAC SC — verificar antes de
    radicar" + espacio para firma y sello.

Distinto de app/api/routers/dictamen_pdf.py (PDF interno con hash de
integridad): este es el documento que se RADICA ante la entidad.
"""

import re
from io import BytesIO
from xml.sax.saxutils import escape as _xml_escape

from app.core.tz import ahora_bogota
from app.services.detector_requiere_soportes import sin_dictamen_real
from app.services.pagador_normalizer import nombre_visible
from app.utils.html_a_texto import (
    dictamen_a_texto_plano,
    extraer_tabla_cabecera,
    quitar_cuadros_de_trabajo,
)

_MESES_ES = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]


# ─── «OTRA / SIN DEFINIR» NO ES UNA ENTIDAD (08-09-2026, movida acá el 21-09) ──
#
# Es el marcador del desplegable cuando el auditor no eligió pagador. En el
# documento impreso salía como si fuera el nombre de la entidad a la que se
# radica. La regla vivía en el JavaScript que armaba el papel; al pasar el
# documento al servidor (Fase 1) se habría quedado atrás — lo cazó la prueba
# del 08-09 que la custodiaba. Ahora vive donde se arma el documento, así que
# vale para el dictamen individual Y para el consolidado.
# El marcador viaja con varias caras: el desplegable guarda «OTRA / SIN
# DEFINIR», y `resolver_entidad_mostrar` lo devuelve recortado a «SIN DEFINIR».
# Las dos son el mismo «el auditor no eligió pagador», y ninguna es el nombre de
# una entidad. La primera versión de esta regla sólo cazaba la primera cara y el
# documento individual seguía saliendo con «EPS / Entidad: SIN DEFINIR».
_MARCADOR_SIN_ELEGIR = re.compile(
    r"^\s*(OTRA(\s*[/\-]\s*SIN\s+DEFINIR)?|SIN\s+DEFINIR|SIN\s+IDENTIFICAR|N/?A)\s*$",
    re.IGNORECASE,
)
SIN_IDENTIFICAR = "ENTIDAD PAGADORA SIN IDENTIFICAR"


def entidad_para_el_papel(nombre) -> str:
    """El nombre de la entidad como debe salir impreso."""
    texto = str(nombre or "").strip()
    if not texto or texto == "—" or _MARCADOR_SIN_ELEGIR.match(texto):
        return SIN_IDENTIFICAR
    # P-116: la clave interna del Dispensario sale con su nombre completo, también
    # en las glosas viejas («DISPENSARIO MEDICO», «DMBUG»).
    return nombre_visible(texto)


def _fecha_larga_bogota() -> str:
    """'Bucaramanga, 10 de junio de 2026' en hora de Colombia."""
    hoy = ahora_bogota()
    return f"Bucaramanga, {hoy.day} de {_MESES_ES[hoy.month - 1]} de {hoy.year}"


def formatear_cop(valor) -> str:
    """Float/None → '$ 36.402' (separador de miles colombiano)."""
    try:
        n = float(valor or 0)
    except (TypeError, ValueError):
        n = 0.0
    return "$ " + f"{n:,.0f}".replace(",", ".")


def _esc(texto) -> str:
    """Escapa texto para el mini-markup XML de Paragraph de reportlab."""
    return _xml_escape(str(texto or ""))


def _parrafo_multilinea(texto: str) -> str:
    """Texto plano con \\n → markup de Paragraph con <br/>."""
    return _esc(texto).replace("\n", "<br/>")


def generar_pdf_dictamen(glosa) -> bytes:
    """Genera el PDF radicable de la respuesta de UNA glosa.

    Args:
        glosa: GlosaRecord con dictamen no vacío.

    Returns:
        bytes del PDF (empiezan con %PDF).

    Raises:
        ValueError: si la glosa no tiene dictamen registrado (o solo tiene el
            letrero de «pendiente de análisis», que cuenta igual: 14-10-2026).
    """
    if sin_dictamen_real(getattr(glosa, "dictamen", None)):
        raise ValueError("La glosa no tiene dictamen registrado — nada que radicar")

    from reportlab.lib import colors
    from reportlab.lib.colors import HexColor
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    NAVY = HexColor("#0b3d91")
    INK = HexColor("#0b1220")
    GRAY = HexColor("#334155")
    GRAY_LIGHT = HexColor("#94a3b8")
    BG = HexColor("#f5f7fa")

    styles = getSampleStyleSheet()
    st_titulo = ParagraphStyle(
        "TituloHUS",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=14,
        leading=18,
        textColor=INK,
        alignment=TA_CENTER,
        spaceAfter=2,
    )
    st_subtitulo = ParagraphStyle(
        "SubtituloHUS",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=NAVY,
        alignment=TA_CENTER,
        spaceBefore=4,
        spaceAfter=2,
    )
    st_fecha = ParagraphStyle(
        "FechaHUS",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=GRAY,
        alignment=TA_CENTER,
    )
    st_seccion = ParagraphStyle(
        "SeccionHUS",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=NAVY,
        spaceBefore=12,
        spaceAfter=4,
    )
    st_cuerpo = ParagraphStyle(
        "CuerpoHUS",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=14,
        textColor=GRAY,
        alignment=TA_JUSTIFY,
        spaceAfter=6,
    )
    st_celda = ParagraphStyle(
        "CeldaHUS",
        parent=st_cuerpo,
        fontSize=9,
        leading=12,
        alignment=TA_CENTER,
        spaceAfter=0,
    )
    st_pie = ParagraphStyle(
        "PieHUS",
        parent=styles["BodyText"],
        fontName="Helvetica-Oblique",
        fontSize=7.5,
        leading=10,
        textColor=GRAY_LIGHT,
        alignment=TA_CENTER,
    )

    factura = getattr(glosa, "factura", None) or f"#{getattr(glosa, 'id', '')}"
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=2.2 * cm,
        rightMargin=2.2 * cm,
        topMargin=2.2 * cm,
        bottomMargin=2.0 * cm,
        title=f"Respuesta a glosa — Factura {factura}",
        author="ESE Hospital Universitario de Santander",
    )

    linea = Table([[""]], colWidths=[doc.width])
    linea.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 0), (-1, 0), 1.2, NAVY),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    story: list = []

    # ── Encabezado institucional ────────────────────────────────────
    story.append(Paragraph("ESE HOSPITAL UNIVERSITARIO DE SANTANDER", st_titulo))
    story.append(Paragraph("NIT 900.006.037-4 · Bucaramanga, Santander", st_fecha))
    story.append(Paragraph("RESPUESTA A GLOSA / OBJECIÓN", st_subtitulo))
    story.append(Paragraph(_esc(_fecha_larga_bogota()), st_fecha))
    story.append(Spacer(1, 8))
    story.append(linea)
    story.append(Spacer(1, 12))

    # ── Bloque de datos de la glosa ─────────────────────────────────
    try:
        from app.services.resolver_entidad import resolver_entidad_mostrar

        entidad = resolver_entidad_mostrar(
            eps=getattr(glosa, "eps", None),
            tercero_nombre=getattr(glosa, "tercero_nombre", None),
            eps_codigo=getattr(glosa, "eps_codigo", None),
        )
    except Exception:
        entidad = getattr(glosa, "eps", None) or "—"
    entidad = entidad_para_el_papel(entidad)

    datos = [
        ["EPS / Entidad", entidad[:90]],
        ["Factura", factura],
        ["Código glosa", getattr(glosa, "codigo_glosa", None) or "—"],
        ["Valor objetado", formatear_cop(getattr(glosa, "valor_objetado", 0))],
        ["Código respuesta", getattr(glosa, "codigo_respuesta", None) or "—"],
    ]
    paciente = getattr(glosa, "paciente", None)
    if paciente:
        datos.append(["Paciente", str(paciente)[:90]])
    numero_radicado = getattr(glosa, "numero_radicado", None)
    if numero_radicado:
        datos.append(["N° Radicado", str(numero_radicado)[:50]])

    t_datos = Table(
        [[k, _esc(v)] for k, v in datos],
        colWidths=[4.2 * cm, doc.width - 4.2 * cm],
    )
    t_datos.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, -1), GRAY),
                ("BACKGROUND", (0, 0), (0, -1), BG),
                ("GRID", (0, 0), (-1, -1), 0.4, GRAY_LIGHT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t_datos)
    story.append(Spacer(1, 14))

    # ── Cuerpo: dictamen (HTML → tabla reportlab + párrafos) ────────
    # 21-09-2026 — LOS AVISOS INTERNOS NO VAN EN EL PAPEL QUE SE RADICA.
    # El dictamen guardado trae antepuestos los recuadros de trabajo (el cruce
    # de la tarifa, «conceptos sin responder», «cláusulas sin responder»,
    # «defensa clínica débil», «entidad pagadora corregida»). En pantalla son
    # justo lo que el auditor tiene que ver; impresos, le entregan al pagador
    # nuestra deliberación interna —y, en dos de ellos, una confesión—.
    # Se quitan ACÁ y no en el conversor: el conversor también alimenta la
    # pantalla, donde los avisos sí deben salir.
    _html_dictamen = quitar_cuadros_de_trabajo(glosa.dictamen or "")
    filas_cabecera, html_resto = extraer_tabla_cabecera(_html_dictamen)
    if filas_cabecera:
        n_cols = max(len(f) for f in filas_cabecera)

        def _fila_pdf(fila: list, es_encabezado: bool) -> list:
            celdas = [
                Paragraph(
                    f"<font color='white'><b>{_esc(c)}</b></font>" if es_encabezado else _esc(c),
                    st_celda,
                )
                for c in fila
            ]
            # Filas con menos celdas (trazabilidad colspan=3) → rellenar
            celdas += [Paragraph("", st_celda)] * (n_cols - len(celdas))
            return celdas

        filas_pdf = [_fila_pdf(f, es_encabezado=(i == 0)) for i, f in enumerate(filas_cabecera)]
        t_cab = Table(filas_pdf, colWidths=[doc.width / n_cols] * n_cols)
        t_cab.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.4, GRAY_LIGHT),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ]
            )
        )
        story.append(t_cab)
        story.append(Spacer(1, 10))

    story.append(Paragraph("RESPUESTA DEL HOSPITAL", st_seccion))
    texto_dictamen = dictamen_a_texto_plano(html_resto)
    if not texto_dictamen:
        texto_dictamen = dictamen_a_texto_plano(_html_dictamen)
    for parrafo in texto_dictamen.split("\n\n"):
        if parrafo.strip():
            story.append(Paragraph(_parrafo_multilinea(parrafo.strip()), st_cuerpo))

    # ── Espacio de firma y sello ────────────────────────────────────
    story.append(Spacer(1, 34))
    t_firma = Table(
        [
            ["", ""],
            ["Firma y sello — ESE HUS", "Fecha de radicación ante la entidad"],
        ],
        colWidths=[doc.width / 2.0] * 2,
    )
    t_firma.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 1), (0, 1), 0.7, colors.black),
                ("LINEABOVE", (1, 1), (1, 1), 0.7, colors.black),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, 1), 8),
                ("TEXTCOLOR", (0, 1), (-1, 1), GRAY),
                ("TOPPADDING", (0, 0), (-1, 0), 24),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 24),
            ]
        )
    )
    story.append(t_firma)

    # ── Pie ─────────────────────────────────────────────────────────
    story.append(Spacer(1, 16))
    story.append(linea)
    story.append(Spacer(1, 5))
    story.append(
        Paragraph(
            "Generado por IA GLOSAS SINAC SC — verificar antes de radicar.",
            st_pie,
        )
    )
    story.append(
        Paragraph(
            f"Glosa interna #{getattr(glosa, 'id', '—')} · Documento generado el "
            f"{ahora_bogota().strftime('%d/%m/%Y %H:%M')} hora Colombia.",
            st_pie,
        )
    )
    # 21-09-2026 (Fase 1) — LOS CORREOS DONDE LA ENTIDAD CONTESTA.
    # Único campo que el papel del navegador traía y este no. Se comparó campo
    # por campo contra los 22 escritos reales que el motor ya había producido,
    # y salió éste: sin los correos, la entidad no sabe a dónde responder la
    # glosa ni a dónde mandar el soporte que falte.
    story.append(
        Paragraph(
            "Cualquier información sobre esta respuesta a los correos "
            "institucionales: cartera@hus.gov.co · glosasydevoluciones@hus.gov.co",
            st_pie,
        )
    )

    doc.build(story)
    return buf.getvalue()


def nombre_archivo_pdf(glosa) -> str:
    """`respuesta_glosa_{factura}_{id}.pdf` saneado para Content-Disposition."""
    import re

    factura = str(getattr(glosa, "factura", "") or "SIN-FACTURA")
    factura = re.sub(r"[^A-Za-z0-9_\-]", "-", factura).strip("-") or "SIN-FACTURA"
    return f"respuesta_glosa_{factura}_{getattr(glosa, 'id', 0)}.pdf"


# ─── EL CONSOLIDADO DE LA FACTURA (Fase 1, 21-09-2026) ─────────────────────
#
# El PDF consolidado lo armaba el NAVEGADOR, y por eso tenía tres defectos que
# se vieron al regenerar la factura HUS0000549506:
#
#   1. PERDÍA CONCEPTOS EN SILENCIO. Salió con 21 de 22. El que faltó era el
#      más caro de la factura: SO0101, internación en cuidado intermedio
#      neonatal, $4.638.000 —el 75 % de la plata—. La portada declaraba
#      «Valor total objetado: $1.531.368» como si esa fuera la factura entera, y
#      la pantalla decía «✓ Lote completado» con visto bueno. Lo que no se
#      contesta se ratifica: se radicaba regalando esa plata.
#   2. Imprimía «about:blank» en las 23 páginas.
#   3. Perdía los mismos cinco bloques que el dictamen individual —la relación
#      de soportes, el fundamento normativo, el servicio con su CUPS—.
#
# Acá se arma en el servidor y NO se reescribe el generador que ya funciona:
# cada concepto se produce con `generar_pdf_dictamen` —la misma página que el
# auditor ya validó, con sus cinco bloques— y las páginas se unen. Así el
# consolidado hereda gratis cada arreglo del individual, que es justamente lo
# que no pasaba con tres generadores distintos.
#
# La portada dice LA VERDAD: cuántos conceptos tiene la factura, cuántos trae
# este documento, y —nombrados, con su valor— los que NO. Si falta uno, se ve
# antes de radicar.


def _portada_del_consolidado(
    factura: str,
    entidad: str,
    incluidos: list,
    faltantes: list[dict],
    elaborado: str,
) -> bytes:
    """La hoja que dice qué trae este documento y qué NO trae."""
    from reportlab.lib import colors
    from reportlab.lib.colors import HexColor
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    NAVY = HexColor("#0b3d91")
    INK = HexColor("#0b1220")
    GRAY = HexColor("#334155")
    ROJO = HexColor("#b91c1c")
    BG = HexColor("#f5f7fa")

    e = getSampleStyleSheet()
    st_t = ParagraphStyle(
        "ct",
        parent=e["Title"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=19,
        textColor=INK,
        alignment=TA_CENTER,
        spaceAfter=2,
    )
    st_s = ParagraphStyle(
        "cs",
        parent=e["BodyText"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13,
        textColor=GRAY,
        alignment=TA_CENTER,
    )
    st_h = ParagraphStyle(
        "ch",
        parent=e["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=NAVY,
        spaceBefore=12,
        spaceAfter=5,
    )
    st_b = ParagraphStyle(
        "cb",
        parent=e["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=GRAY,
    )
    st_alerta = ParagraphStyle(
        "ca",
        parent=e["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=13.5,
        textColor=ROJO,
    )

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=2.2 * cm,
        rightMargin=2.2 * cm,
        topMargin=2.2 * cm,
        bottomMargin=2.0 * cm,
        title=f"Respuesta consolidada {factura}",
        author="ESE HUS",
    )
    story: list = []
    story.append(Paragraph("<b>ESE HOSPITAL UNIVERSITARIO DE SANTANDER</b>", st_t))
    story.append(Paragraph("NIT 900.006.037-4 · Bucaramanga, Santander", st_s))
    story.append(Spacer(1, 10))
    story.append(Paragraph("<b>RESPUESTA CONSOLIDADA A GLOSAS</b>", st_t))
    story.append(Paragraph(_fecha_larga_bogota(), st_s))
    story.append(Spacer(1, 16))

    total_contestado = sum(float(getattr(g, "valor_objetado", 0) or 0) for g in incluidos)
    total_sin = sum(float(f.get("valor_objetado") or 0) for f in faltantes)

    ficha = [
        ["N° Factura", _esc(factura or "—")],
        ["Entidad pagadora", _esc(entidad or "—")],
        ["Conceptos de la factura", str(len(incluidos) + len(faltantes))],
        ["Conceptos en este documento", str(len(incluidos))],
        ["Valor que este documento responde", formatear_cop(total_contestado)],
    ]
    if faltantes:
        ficha.append(["Valor SIN responder", formatear_cop(total_sin)])
    ficha.append(["Elaboró", _esc(elaborado or "—")])

    t = Table(ficha, colWidths=[6.6 * cm, 9.4 * cm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, -1), GRAY),
                ("BACKGROUND", (0, 0), (0, -1), BG),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t)

    # ── Lo que NO trae este documento. Va antes del índice, a propósito.
    if faltantes:
        story.append(Spacer(1, 14))
        story.append(Paragraph("CONCEPTOS QUE ESTE DOCUMENTO NO RESPONDE", st_h))
        story.append(
            Paragraph(
                "Los conceptos de abajo pertenecen a esta factura y <b>no llevan "
                "respuesta en este documento</b>. Lo que no se contesta la entidad "
                "lo da por aceptado. Complételos antes de radicar o radíquelos "
                "aparte.",
                st_alerta,
            )
        )
        story.append(Spacer(1, 6))
        filas = [["Código", "Servicio / CUPS", "Valor objetado"]]
        for f in faltantes:
            filas.append(
                [
                    _esc(f.get("codigo_glosa") or "—"),
                    _esc((f.get("descripcion") or f.get("cups") or "—"))[:58],
                    formatear_cop(f.get("valor_objetado") or 0),
                ]
            )
        tf = Table(filas, colWidths=[2.6 * cm, 9.4 * cm, 4.0 * cm])
        tf.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("BACKGROUND", (0, 0), (-1, 0), HexColor("#fee2e2")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), ROJO),
                    ("TEXTCOLOR", (0, 1), (-1, -1), GRAY),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#fca5a5")),
                    ("ALIGN", (2, 1), (2, -1), "RIGHT"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(tf)

    # ── El índice de lo que sí trae
    story.append(Spacer(1, 14))
    story.append(Paragraph("CONCEPTOS RESPONDIDOS EN ESTE DOCUMENTO", st_h))
    filas = [["#", "Código", "Valor objetado", "Respuesta", "Consecutivo"]]
    for i, g in enumerate(incluidos, 1):
        filas.append(
            [
                str(i),
                _esc(getattr(g, "codigo_glosa", "") or "—"),
                formatear_cop(getattr(g, "valor_objetado", 0)),
                _esc(getattr(g, "codigo_respuesta", "") or "—"),
                f"GL-{getattr(g, 'id', '—')}",
            ]
        )
    ti = Table(filas, colWidths=[1.1 * cm, 2.8 * cm, 4.0 * cm, 3.0 * cm, 5.1 * cm])
    ti.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BACKGROUND", (0, 0), (-1, 0), BG),
                ("TEXTCOLOR", (0, 0), (-1, -1), GRAY),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("ALIGN", (2, 1), (2, -1), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(ti)
    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "Cada concepto va en su propia página, con su argumentación, su "
            "fundamento normativo y la relación de soportes aportados. "
            "Generado por IA GLOSAS SINAC SC — verificar y firmar antes de radicar. "
            "Información: cartera@hus.gov.co · glosasydevoluciones@hus.gov.co",
            st_b,
        )
    )
    doc.build(story)
    return buf.getvalue()


def generar_pdf_consolidado(
    glosas: list,
    faltantes: list[dict] | None = None,
    elaborado: str = "",
) -> bytes:
    """Un solo PDF con todos los conceptos de la factura, y una portada honesta.

    Args:
        glosas: las glosas CON dictamen, en el orden en que van.
        faltantes: los conceptos de la misma factura que NO llevan respuesta,
            como `{codigo_glosa, cups, descripcion, valor_objetado}`. Van
            nombrados en la portada: es lo que el consolidado del navegador
            perdía en silencio.
        elaborado: quién arma el documento.

    Raises:
        ValueError: si ninguna glosa tiene dictamen —no se arma un documento
            vacío con portada bonita.
    """
    import pymupdf

    con_escrito = [g for g in glosas if not sin_dictamen_real(getattr(g, "dictamen", None))]
    if not con_escrito:
        raise ValueError("Ninguna de las glosas tiene dictamen — nada que radicar")

    primera = con_escrito[0]
    factura = getattr(primera, "factura", "") or ""
    entidad = entidad_para_el_papel(
        getattr(primera, "tercero_nombre", None) or getattr(primera, "eps", "")
    )

    salida = pymupdf.open()
    portada = pymupdf.open(
        "pdf",
        _portada_del_consolidado(factura, entidad, con_escrito, list(faltantes or []), elaborado),
    )
    salida.insert_pdf(portada)
    portada.close()

    for g in con_escrito:
        # La MISMA página que produce el botón individual: el consolidado hereda
        # cada arreglo del generador único sin copiar una línea.
        una = pymupdf.open("pdf", generar_pdf_dictamen(g))
        salida.insert_pdf(una)
        una.close()

    datos = salida.tobytes()
    salida.close()
    return datos


def nombre_archivo_consolidado(factura: str) -> str:
    limpio = re.sub(r"[^A-Za-z0-9_-]", "", str(factura or "")) or "sin-factura"
    return f"respuesta-consolidada-{limpio}.pdf"
