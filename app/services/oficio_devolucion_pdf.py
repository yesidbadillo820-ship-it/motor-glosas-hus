"""PDF del oficio de devolución de pre-auditoría (DEV-PRE-AUD-####-AAAA).

Replica el formato del Excel de oficios que maneja el equipo:
encabezado con logo SINAC y consecutivo, tabla de facturas devueltas
(No., ENVÍO, FACTURA, F. FACTURA, VALOR, NIT, ENTIDAD, OFICIO, MOTIVO),
fila de TOTAL, nota de cierre y bloque de firmas (quien entrega por
Cartera/Pre-auditoría y quien recibe por Facturación).

Si existe `static/firma_preauditoria.png` se inserta como imagen de
firma sobre el nombre de quien entrega; si no, queda la línea para
firma manuscrita.
"""

from __future__ import annotations

import os
import re
from io import BytesIO
from xml.sax.saxutils import escape as _xml_escape

from app.core.logging_utils import logger
from app.core.tz import ahora_bogota, dias_completos
from app.services.tabla_pdf_entre_hojas import alto_de_la_hoja, tabla_entre_hojas
from app.services.tramos import _NO_EXISTE

# Regla del área (08-09-2026): cuando una factura tiene varias observaciones,
# el gestor las escribe en un solo motivo separándolas con «//». El PDF y la
# pantalla las muestran numeradas («1- …», «2- …») y una por renglón; el «//»
# no se imprime, solo marca dónde va el corte.
SEPARADOR_OBSERVACIONES = "//"

RUTA_LOGO = os.path.join("static", "LOGO SINAC.png")
RUTA_FIRMA = os.path.join("static", "firma_preauditoria.png")

FIRMANTE_NOMBRE = "YUDY ALEXANDRA AMAYA GUTIERREZ"
FIRMANTE_CARGO = "Directora del proceso - Cartera"
FIRMANTE_EMPRESA = "Sinac Sc Sas - ESE Hospital Universitario de Santander"

RECIBE_NOMBRE = "ANGELICA LORENA POVEDA"
RECIBE_CARGO = "Coordinadora de Facturacion - Encargada"
RECIBE_EMPRESA = "Administracion en Salud CTA - ESE Hospital Universitario de Santander"

# Ancho de la columna F_FACTURA, en centímetros (por qué mide esto: ver la
# tabla de anchos en `generar_pdf_oficio_devolucion`).
ANCHO_F_FACTURA_CM = 1.95

TITULO = "ENTREGA DE NO ACEPTACIONES PARA CORRECCION POR PARTE DE FACTURACION HUS"
SUBTITULO = "OBSERVACIONES DE PREAUDITORÍA PARA SUBSANACIÓN"

NOTA = (
    "NOTA: Se procedió a realizar la preauditoría de soportes de las facturas "
    "relacionadas, con el fin de contar con una facturación más viable para su "
    "pago. Agradecemos revisar las observaciones y realizar las respectivas "
    "correcciones para poder proceder con la radicación."
)


# Tope de letras de las observaciones de UNA factura, solo contra un dato
# absurdo: 20.000 letras en mayúsculas son unas once hojas de una sola factura
# (medido el 21-10-2026). Hasta ese día el tope era 1.200 y se repartía por
# partes iguales entre las observaciones; con cinco, cada una tenía 240 letras
# y el oficio de la HUS0000423724 salió con «[texto recortado: 84 letras más en
# el sistema]». Yesid: «la idea es que salga todo». Ya no hace falta cortar
# para que el PDF se pueda armar: la fila de una factura que no cabe en una
# hoja sigue en la siguiente (ver `tabla_pdf_entre_hojas.py`).
MAX_LETRAS_MOTIVO = 20000


def _formatear_cop(valor: float) -> str:
    entero = f"{int(round(valor or 0)):,}".replace(",", ".")
    return f"$ {entero}"


def partes_del_motivo(texto) -> list[str]:
    """Las observaciones que el gestor separó con «//», limpias y en orden.

    Un «//» al inicio o al final no cuenta (parte vacía). Si el gestor ya las
    había numerado a mano («1- …»), se le quita ese número para no duplicarlo
    al numerar. Con una sola observación no se le cambia ni una palabra.
    """
    if texto is None:
        return []
    partes = [p.strip() for p in str(texto).split(SEPARADOR_OBSERVACIONES)]
    partes = [p for p in partes if p]
    if len(partes) <= 1:
        return partes
    sin_numero = [re.sub(r"^\d+\s*-\s*", "", p).strip() for p in partes]
    return [s or p for s, p in zip(sin_numero, partes, strict=True)]


def _texto_celda(valor) -> str:
    """Lo que va en una celda del cuadro, sin que el PDF lo lea como etiqueta."""
    texto = str(valor if valor is not None else "").strip()
    return _xml_escape(texto) if texto else "—"


def _recortar(texto: str, cupo: int) -> str:
    """Recorta a `cupo` letras **diciendo** que recortó y cuánto falta, y lo
    devuelve listo para el PDF (escapado).

    Un documento que se entrega no puede esconder que le falta texto. La
    observación completa sigue entera en el sistema. Se cuenta y se corta el
    texto como lo escribió el auditor, y se escapa después: al revés, un «&»
    contaba como cinco letras y el corte podía caer dentro de un «&amp;».
    """
    if len(texto) <= cupo:
        return _xml_escape(texto)
    sobran = len(texto) - cupo
    corto = _xml_escape(texto[:cupo].rstrip())
    return f"{corto}… [texto recortado: {sobran} letras más en el sistema]"


def motivo_para_pdf(texto) -> str:
    """El motivo listo para el párrafo del PDF.

    Varias observaciones → numeradas y con un renglón en blanco entre ellas
    (el «doble salto» que pidió el área). Una sola → tal cual. Siempre
    escapado: antes un «<» o un «&» dentro del motivo rompía el PDF.

    Completo. 16-09-2026, reportado por Yesid: un oficio —y solo ese— no abría
    el PDF, y la pantalla únicamente decía «No se pudo descargar». Era una
    observación larguísima: pasando unas 1.800 letras, la fila de esa factura
    quedaba más alta que la hoja y el documento entero no se podía armar. Ese
    día se arregló recortando, y el 21-10 se vio que recortaba observaciones
    normales. Desde ese día la fila se parte entre hojas y el texto sale
    entero; solo una factura cuyas observaciones juntas pasan de
    `MAX_LETRAS_MOTIVO` se recorta, y lo dice.
    """
    partes = partes_del_motivo(texto)
    if not partes:
        return "—"
    if len(partes) == 1:
        return _recortar(partes[0], MAX_LETRAS_MOTIVO)
    # El tope es para la factura entera: mientras las observaciones juntas
    # quepan, ninguna se toca. Solo si se pasan se reparte por partes iguales
    # (con un mínimo decente), observación por observación y no sobre el texto
    # ya armado, que partiría una etiqueta «<br/>» por la mitad.
    if sum(len(p) for p in partes) <= MAX_LETRAS_MOTIVO:
        cupo = MAX_LETRAS_MOTIVO
    else:
        cupo = max(MAX_LETRAS_MOTIVO // len(partes), 120)
    return "<br/><br/>".join(f"{n}- {_recortar(p, cupo)}" for n, p in enumerate(partes, 1))


#: Lo que `_pdf_oficio_firmas_y_pie` le devuelve a `generar_pdf_oficio_devolucion`.
_SALIDAS_DE_PDF_OFICIO_2 = ()


def _pdf_oficio_firmas_y_pie(
    *,
    Image,
    ImageReader,
    Paragraph,
    ParagraphStyle,
    Spacer,
    TA_CENTER,
    Table,
    TableStyle,
    ancho_util,
    cm,
    colors,
    generado_por,
    gris,
    st_firma,
    story,
) -> dict:
    """El oficio de devolución en PDF, 2 de 2: el bloque de firmas (quien entrega y quien
    recibe) y el pie con la hora en que se generó.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `generar_pdf_oficio_devolucion`, con sus
    comentarios y en el mismo orden. Agrega al mismo `story` de la función.

    Devuelve, con los mismos nombres, lo que `generar_pdf_oficio_devolucion` lee después.
    """

    # --- Bloque de firmas ------------------------------------------
    def _bloque_firma(encima, nombre, cargo, empresa):
        """Tablita de un firmante: espacio/imagen de firma, línea y datos."""
        filas_firma = [
            [encima],
            [Paragraph(f"<b>{nombre}</b>", st_firma)],
            [Paragraph(cargo, st_firma)],
            [Paragraph(empresa, st_firma)],
        ]
        t = Table(filas_firma, colWidths=[9.5 * cm])
        t.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    # Línea de firma: solo sobre la fila del nombre.
                    ("LINEABOVE", (0, 1), (0, 1), 0.7, colors.black),
                    ("TOPPADDING", (0, 1), (0, 1), 5),
                    ("TOPPADDING", (0, 2), (0, -1), 1),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                ]
            )
        )
        return t

    if os.path.exists(RUTA_FIRMA):
        # Conservar la proporción real de la firma escaneada.
        from reportlab.lib.utils import ImageReader

        iw, ih = ImageReader(RUTA_FIRMA).getSize()
        ancho_firma = 6.0 * cm
        alto_firma = ancho_firma * ih / iw if iw else 1.3 * cm
        firma_entrega = Image(RUTA_FIRMA, width=ancho_firma, height=alto_firma)
    else:
        firma_entrega = Spacer(1, 1.3 * cm)
    bloque_izq = _bloque_firma(firma_entrega, FIRMANTE_NOMBRE, FIRMANTE_CARGO, FIRMANTE_EMPRESA)
    bloque_der = [
        Paragraph("<b>RECIBIDO:</b>", st_firma),
        _bloque_firma(Spacer(1, 1.3 * cm), RECIBE_NOMBRE, RECIBE_CARGO, RECIBE_EMPRESA),
    ]
    t_firmas = Table(
        [[bloque_izq, bloque_der]],
        colWidths=[ancho_util / 2.0, ancho_util / 2.0],
    )
    t_firmas.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    story.append(t_firmas)

    st_pie = ParagraphStyle(
        "pie",
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        alignment=TA_CENTER,
        textColor=gris,
    )
    generado = ahora_bogota().strftime("%d/%m/%Y %H:%M")
    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            f"Documento generado por el módulo de Pre-auditoría SINAC el {generado}"
            + (f" · Elaborado por: {generado_por}" if generado_por else ""),
            st_pie,
        )
    )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_PDF_OFICIO_2}


#: Lo que `_pdf_oficio_encabezado_y_facturas` le devuelve a `generar_pdf_oficio_devolucion`.
_SALIDAS_DE_PDF_OFICIO_1 = ()


def _pdf_oficio_encabezado_y_facturas(
    *,
    HexColor,
    Image,
    ImageReader,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    ancho_util,
    cm,
    colors,
    consecutivo,
    doc,
    facturas,
    fecha_generado,
    fecha_recibido,
    navy,
    numero_radicado,
    st_celda,
    st_celda_b,
    st_meta,
    st_nota,
    st_sub,
    st_titulo,
    story,
) -> dict:
    """El oficio de devolución en PDF, 1 de 2: el encabezado (logo, título, consecutivo y los
    días que se tardó la respuesta) y la tabla de las facturas devueltas, con la nota.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `generar_pdf_oficio_devolucion`, con sus
    comentarios y en el mismo orden. Agrega al mismo `story` de la función.

    Devuelve, con los mismos nombres, lo que `generar_pdf_oficio_devolucion` lee después.
    """
    # --- Encabezado: logo + título + consecutivo/fecha -------------
    # El logo es un adorno: si el archivo está dañado o quedó a medias —cosa
    # que pasa cuando el autodespliegue se cae a mitad de la bajada—, el oficio
    # sale igual con el nombre escrito. Antes no: reventaba el PDF entero y el
    # auditor solo veía «No se pudo descargar», sin manera de saber por qué.
    logo = Paragraph("<b>SINAC SC SAS</b>", st_meta)
    if os.path.exists(RUTA_LOGO):
        try:
            # `Image` no abre el archivo hasta que se arma el documento, así
            # que se lee AQUÍ entero para que un archivo dañado falle ahora
            # —donde se puede seguir sin él— y no al final, cuando ya no hay
            # manera de salvar el oficio. Se leen los píxeles y no solo el
            # tamaño: un archivo bajado a medias conserva la cabecera buena y
            # solo revienta cuando se llega a la parte que falta.
            ImageReader(RUTA_LOGO).getRGBData()
            logo = Image(RUTA_LOGO, width=5.2 * cm, height=0.92 * cm)  # relación ~5.67:1
        except Exception:  # noqa: BLE001 - un logo ilegible no tumba el oficio
            logger.warning("El logo %s no se pudo leer: el oficio sale sin él.", RUTA_LOGO)
    fecha_txt = ""
    if fecha_generado is not None:
        fecha_txt = fecha_generado.strftime("%d/%m/%Y")
    meta = [Paragraph(f"Consecutivo: <b>{consecutivo}</b>", st_meta)]
    # Trazabilidad del tiempo de respuesta: cuándo llegó el oficio, cuándo se
    # generó este documento y cuántos días completos pasaron entre lo uno y lo
    # otro (un día solo cuenta pasadas 24 horas enteras).
    if fecha_recibido is not None:
        meta.append(
            Paragraph(f"Oficio recibido: {fecha_recibido.strftime('%d/%m/%Y %H:%M')}", st_meta)
        )
    if fecha_generado is not None:
        meta.append(Paragraph(f"Generado: {fecha_generado.strftime('%d/%m/%Y %H:%M')}", st_meta))
    else:
        meta.append(Paragraph(f"Fecha: {fecha_txt}", st_meta))
    dias = dias_completos(fecha_recibido, fecha_generado)
    if dias is not None:
        unidad = "día" if dias == 1 else "días"
        meta.append(Paragraph(f"Transcurridos: <b>{dias} {unidad}</b>", st_meta))
    cab = Table(
        [[logo, [Paragraph(TITULO, st_titulo), Spacer(1, 2), Paragraph(SUBTITULO, st_sub)], meta]],
        colWidths=[5.6 * cm, ancho_util - 5.6 * cm - 6.2 * cm, 6.2 * cm],
    )
    cab.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOX", (0, 0), (-1, -1), 0.8, navy),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, navy),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(cab)
    story.append(Spacer(1, 10))

    # --- Tabla de facturas devueltas (formato de la guía) ----------
    encabezados = [
        "No.",
        "ENVIO",
        "FACTURA",
        "F_FACTURA",
        "VALOR",
        "NIT",
        "ENTIDAD",
        "OFICIO",
        "AUDITOR",
        "MOTIVO",
    ]
    filas = [[Paragraph(f"<b>{h}</b>", st_celda_b) for h in encabezados]]
    total = 0.0
    for i, f in enumerate(facturas, start=1):
        total += float(f.get("valor") or 0)
        ff = f.get("fecha_factura")
        ff_txt = ff.strftime("%d/%m/%Y") if ff else "—"
        # TODAS las celdas van escapadas. El PDF lee el texto como si fueran
        # etiquetas, así que un nombre de entidad como «IPS <NUEVA> SAS» —o un
        # «&» suelto— tumbaba el oficio entero. El motivo ya se escapaba; los
        # demás campos no, y vienen del archivo que manda la entidad.
        filas.append(
            [
                Paragraph(str(i), st_celda),
                Paragraph(_texto_celda(f.get("envio")), st_celda),
                Paragraph(_texto_celda(f.get("factura")), st_celda),
                Paragraph(ff_txt, st_celda),
                Paragraph(_formatear_cop(f.get("valor") or 0), st_celda),
                Paragraph(_texto_celda(f.get("nit")), st_celda),
                Paragraph(_texto_celda(f.get("entidad")), st_celda),
                Paragraph(_texto_celda(f.get("oficio") or numero_radicado), st_celda),
                Paragraph(_texto_celda(f.get("auditor_codigo")), st_celda),
                Paragraph(motivo_para_pdf(f.get("motivo_devolucion")), st_celda),
            ]
        )
    filas.append(
        [
            Paragraph(f"<b>TOTAL — {len(facturas)} factura(s)</b>", st_celda_b),
            "",
            "",
            "",
            Paragraph(f"<b>{_formatear_cop(total)}</b>", st_celda_b),
            "",
            "",
            "",
            "",
            "",
        ]
    )
    # Desde el 21-10-2026 el ancho de MOTIVO (el resto de la hoja) ya no decide
    # si el PDF se puede armar (una factura más alta que la hoja sigue en la
    # siguiente, ver `tabla_pdf_entre_hojas.py`): solo cuántas hojas ocupa una
    # observación larga. Los anchos de las demás se calcularon con
    # `stringWidth` (Helvetica 7.5pt) sobre los valores reales más largos que
    # se ven en producción — no a ojo—, para que códigos como
    # `radicadevoluciones` (el más largo de los reales, ver `usuarios`) no se
    # partan a media palabra.
    #
    # F_FACTURA: su título en negrita mide 45 pt y la columna de 1,75 cm le
    # dejaba 41,6: salía partido en dos renglones, «F_FACTUR» y «A» (prueba
    # del 10-11-2026). Con 1,95 cm cabe; esos 2 mm salen de MOTIVO.
    anchos = [
        0.8 * cm,  # No.
        1.3 * cm,  # ENVIO
        2.5 * cm,  # FACTURA
        ANCHO_F_FACTURA_CM * cm,  # F_FACTURA
        2.0 * cm,  # VALOR
        1.75 * cm,  # NIT
        3.0 * cm,  # ENTIDAD
        2.85 * cm,  # OFICIO
        2.85 * cm,  # AUDITOR
    ]
    anchos.append(ancho_util - sum(anchos))  # MOTIVO
    # Una factura más alta que la hoja sigue en la siguiente, en vez de tumbar
    # el PDF (LayoutError) o de obligar a recortar; las demás no se parten
    # (21-10-2026, ver `tabla_pdf_entre_hojas.py`).
    tabla = tabla_entre_hojas(
        filas,
        alto_de_la_hoja(doc.pagesize[1], doc.topMargin, doc.bottomMargin),
        colWidths=anchos,
    )
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("SPAN", (0, -1), (3, -1)),
                ("SPAN", (5, -1), (9, -1)),
                ("GRID", (0, 0), (-1, -1), 0.4, HexColor("#9db3d6")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                # Una factura sí y otra no, en azul claro. Fila por fila y no con
                # ROWBACKGROUNDS: ese vuelve a empezar en cada hoja, y una
                # factura partida salía azul en una hoja y blanca en la otra.
                *[
                    ("BACKGROUND", (0, r), (-1, r), HexColor("#eef3fb"))
                    for r in range(2, len(filas) - 1, 2)
                ],
                # El pedazo de arriba de una factura partida se cierra con su
                # raya: sin ella la tabla parecía cortada por un error.
                (
                    "LINEBELOW",
                    (0, "inrowsplitstart"),
                    (-1, "inrowsplitstart"),
                    0.4,
                    HexColor("#9db3d6"),
                ),
                ("BACKGROUND", (0, -1), (-1, -1), HexColor("#dce6f5")),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(tabla)
    story.append(Spacer(1, 10))

    story.append(Paragraph(NOTA, st_nota))
    story.append(Spacer(1, 26))
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_PDF_OFICIO_1}


def generar_pdf_oficio_devolucion(
    consecutivo: str,
    fecha_generado,
    numero_radicado: str,
    facturas: list[dict],
    generado_por: str = "",
    fecha_recibido=None,
) -> bytes:
    """Arma el PDF del oficio de devolución y devuelve los bytes.

    `facturas`: lista de dicts con envio, factura, fecha_factura, valor,
    nit, entidad, motivo_devolucion y auditor_codigo.

    `auditor_codigo` (23-09-2026): quién auditó/gestionó ESA factura en
    particular — distinto de `generado_por`, que es quien generó el oficio
    completo (un documento puede juntar facturas devueltas por auditores
    distintos). Ya viene resuelto por quien llama (código si se encontró,
    si no el nombre tal cual): este módulo solo lo imprime.

    `fecha_recibido`: cuándo se recibió el oficio de recepción (con hora).
    Junto con `fecha_generado` permite imprimir los días que la cuenta estuvo
    en pre-auditoría. Ambas se toman de lo guardado, no del momento de
    imprimir: reimprimir el mismo oficio meses después da el mismo documento.
    """
    from reportlab.lib import colors
    from reportlab.lib.colors import HexColor
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
    from reportlab.lib.pagesizes import landscape, letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.utils import ImageReader
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        Image,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    navy = HexColor("#0b3d91")
    gris = HexColor("#555555")

    st_titulo = ParagraphStyle(
        "titulo",
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=13,
        alignment=TA_CENTER,
        textColor=navy,
    )
    st_sub = ParagraphStyle(
        "sub",
        fontName="Helvetica",
        fontSize=9,
        leading=11,
        alignment=TA_CENTER,
        textColor=gris,
    )
    st_meta = ParagraphStyle(
        "meta",
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=12,
    )
    st_celda = ParagraphStyle("celda", fontName="Helvetica", fontSize=7.5, leading=9)
    st_celda_b = ParagraphStyle("celda_b", fontName="Helvetica-Bold", fontSize=7.5, leading=9)
    st_nota = ParagraphStyle(
        "nota",
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        alignment=TA_JUSTIFY,
    )
    st_firma = ParagraphStyle(
        "firma",
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        alignment=TA_CENTER,
    )

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(letter),
        leftMargin=1.4 * cm,
        rightMargin=1.4 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
        title=f"Oficio de devolución {consecutivo}",
        author="SINAC SC SAS - ESE Hospital Universitario de Santander",
    )
    ancho_util = doc.width
    story = []

    # Fase 2b: movido tal cual a `_pdf_oficio_encabezado_y_facturas`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _pdf_oficio_1 = _pdf_oficio_encabezado_y_facturas(
        HexColor=HexColor,
        Image=Image,
        ImageReader=ImageReader,
        Paragraph=Paragraph,
        Spacer=Spacer,
        Table=Table,
        TableStyle=TableStyle,
        ancho_util=ancho_util,
        cm=cm,
        colors=colors,
        consecutivo=consecutivo,
        doc=doc,
        facturas=facturas,
        fecha_generado=fecha_generado,
        fecha_recibido=fecha_recibido,
        navy=navy,
        numero_radicado=numero_radicado,
        st_celda=st_celda,
        st_celda_b=st_celda_b,
        st_meta=st_meta,
        st_nota=st_nota,
        st_sub=st_sub,
        st_titulo=st_titulo,
        story=story,
    )

    # Fase 2b: movido tal cual a `_pdf_oficio_firmas_y_pie`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _pdf_oficio_2 = _pdf_oficio_firmas_y_pie(
        Image=Image,
        ImageReader=ImageReader,
        Paragraph=Paragraph,
        ParagraphStyle=ParagraphStyle,
        Spacer=Spacer,
        TA_CENTER=TA_CENTER,
        Table=Table,
        TableStyle=TableStyle,
        ancho_util=ancho_util,
        cm=cm,
        colors=colors,
        generado_por=generado_por,
        gris=gris,
        st_firma=st_firma,
        story=story,
    )

    doc.build(story)
    return buf.getvalue()
