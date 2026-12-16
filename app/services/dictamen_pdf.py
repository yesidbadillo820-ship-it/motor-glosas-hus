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
  - Detalle como el trámite de objeción del DGH, la respuesta, los datos
    del servicio, el fundamento y los soportes (24-11-2026,
    `_contenido_del_papel`).
  - Pie: espacio para firma y sello y los correos institucionales. Sin los
    avisos para el gestor («verificar antes de radicar», «Glosa interna»).

Distinto de app/api/routers/dictamen_pdf.py (PDF interno con hash de
integridad): este es el documento que se RADICA ante la entidad.
"""

import re
from io import BytesIO
from typing import Any, Optional
from xml.sax.saxutils import escape as _xml_escape

from app.core.tz import ahora_bogota
from app.services.detector_requiere_soportes import sin_dictamen_real
from app.services.pagador_normalizer import nombre_visible
from app.utils.html_a_texto import (
    dictamen_a_texto_plano,
    extraer_tabla_cabecera,
    quitar_cuadros_de_trabajo,
)
from app.services.tramos import _NO_EXISTE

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


# ── El papel que se radica, limpio como el del DGH (24-11-2026) ─────────────
#
# Yesid, con el PDF de la HUS0000574344 (PROTEGER) y, como modelo, el trámite
# de objeción que saca el DGH (HUS550157): «cosas que no pueden salir porque
# debe salir un texto limpio tipo como el que saca DGH pero mas optimizado mejor
# preparado visualemente». Al papel llegaban:
#   - la nota del gestor («Texto fijo del área, sin IA. Verificar antes de
#     radicar ante la EPS»; `nota_del_pie`);
#   - el «Marco legal» de cada soporte, con las condiciones que el motor se
#     anota a sí mismo («… si el servicio es anterior al 01-04-2026, cuando la
#     derogó la Res. 2335/2023»);
#   - las etiquetas de la pantalla (la entidad, «TA TARIFA») y el título
#     «ARGUMENTACIÓN JURÍDICA», sueltos encima del escrito;
#   - la tabla del código, el valor y la respuesta, repetida con la ficha;
#   - en el pie, «Generado por IA… verificar antes de radicar» y «Glosa interna
#     #… Documento generado el…».
# En pantalla todo eso se sigue viendo: es para el gestor. El papel lleva la
# ficha, el detalle como el del DGH (concepto de la objeción, concepto de la
# respuesta, servicio, valor objetado, valor aceptado), la respuesta, los datos
# del servicio, el fundamento, los soportes, la firma y los correos.
_ETIQUETAS_DE_LA_PANTALLA = re.compile(
    r'<div style="display:flex;gap:10px;margin-bottom:15px;">\s*'
    r"(?:<span[^>]*>[^<]*</span>\s*){1,3}</div>",
    re.IGNORECASE,
)
_TITULO_ARGUMENTACION = re.compile(
    r"<h4[^>]*>\s*ARGUMENTACI[ÓO]N\s+JUR[ÍI]DICA\s*</h4>", re.IGNORECASE
)
# Un emoji o una marca suelta al comienzo del renglón («📎 RELACIÓN DE…»): la
# letra del PDF no los tiene y salían como «I».
_MARCA_AL_COMIENZO = re.compile(r"^[^\w$#(¿¡\"«'.,:;—–-]+", re.UNICODE)
_DATO_DEL_SERVICIO = re.compile(
    r"^(Servicio objetado|Contrato|Tarifa aplicada|Tarifa pactada):\s*(.+)$", re.IGNORECASE
)
_TITULO_NORMAS = re.compile(r"^FUNDAMENTO\s+NORMATIVO\b", re.IGNORECASE)
_TITULO_SOPORTES = re.compile(
    r"^(?:RELACI[ÓO]N\s+DE\s+)?SOPORTES\s+(?:APORTADOS|ANEXOS)\b", re.IGNORECASE
)
# Un renglón de la tabla de soportes en texto: «#: 1 | Documento: X | Marco legal: Y».
_FILA_DE_SOPORTE = re.compile(
    r"^#\s*:\s*\d+\s*\|\s*Documento\s*:\s*(?P<doc>.+?)(?:\s*\|\s*Marco legal\s*:.*)?$",
    re.IGNORECASE,
)
_ARCHIVO_AL_FINAL = re.compile(
    r"^(?P<que>.*\S)\s+(?P<archivo>\S+\.(?:pdf|json|xml|zip|xlsx?|docx?|txt|jpe?g|png|tiff?))$",
    re.IGNORECASE,
)


def _el_soporte(documento: str) -> str:
    """«Historia clínica HEV_….pdf» → «Historia clínica (HEV_….pdf)»; sin el
    nombre repetido («x.zip x.zip» → «x.zip»)."""
    d = re.sub(r"^(\S+)\s+\1$", r"\1", documento.strip())
    m = _ARCHIVO_AL_FINAL.match(d)
    if m and m.group("que").strip() != m.group("archivo"):
        return f"{m.group('que').strip()} ({m.group('archivo')})"
    return d


def _contenido_del_papel(html: str) -> tuple[list[list[str]] | None, dict]:
    """La cabecera del dictamen y lo que va al papel, por partes.

    Devuelve (filas de la cabecera, {respuesta, servicio, datos, normas,
    soportes}). Un renglón que no es de ninguna parte conocida queda en la
    respuesta, tal cual: no se pierde nada del escrito."""
    from app.services import nota_del_pie

    limpio = quitar_cuadros_de_trabajo(html or "")
    limpio = _ETIQUETAS_DE_LA_PANTALLA.sub("", limpio)
    limpio = _TITULO_ARGUMENTACION.sub("", limpio)
    filas, resto = extraer_tabla_cabecera(limpio)
    texto = dictamen_a_texto_plano(resto) or dictamen_a_texto_plano(limpio)
    texto = nota_del_pie.quitar(texto)

    papel: dict = {"respuesta": [], "servicio": "", "datos": [], "normas": [], "soportes": []}
    parrafo: list[str] = []
    seccion = "respuesta"

    def _cerrar() -> None:
        if parrafo:
            papel["respuesta"].append("\n".join(parrafo))
            parrafo.clear()

    for crudo in texto.split("\n"):
        linea = _MARCA_AL_COMIENZO.sub("", crudo.strip()).strip()
        if not linea:
            _cerrar()
            # Una lista termina en el primer renglón en blanco después de su
            # primer elemento.
            if seccion == "normas" and papel["normas"]:
                seccion = "respuesta"
            if seccion == "soportes" and papel["soportes"]:
                seccion = "respuesta"
            continue
        m = _DATO_DEL_SERVICIO.match(linea)
        if m:
            _cerrar()
            etiqueta, valor = m.group(1).strip(), m.group(2).strip()
            if etiqueta.lower().startswith("servicio"):
                papel["servicio"] = valor
            else:
                papel["datos"].append((etiqueta[0].upper() + etiqueta[1:].lower(), valor))
            continue
        if _TITULO_NORMAS.match(linea):
            _cerrar()
            seccion = "normas"
            continue
        if _TITULO_SOPORTES.match(linea):
            _cerrar()
            seccion = "soportes"
            continue
        if seccion == "normas":
            papel["normas"].append(linea)
            continue
        if seccion == "soportes":
            m = _FILA_DE_SOPORTE.match(linea)
            if m:
                papel["soportes"].append(_el_soporte(m.group("doc")))
                continue
            seccion = "respuesta"
        parrafo.append(linea)
    _cerrar()
    return filas, papel


def _filas_del_detalle(
    filas_cabecera: list[list[str]] | None, glosa, servicio: str
) -> tuple[list[list[str]], list[str] | None]:
    """Los renglones del detalle, como los del trámite de objeción del DGH:
    concepto de la objeción, concepto de la respuesta, servicio, valor objetado
    y valor aceptado. Con varias causales, el total va en su propio renglón."""
    from app.services.catalogo_glosas import CATALOGO_COMPLETO

    def _concepto(codigo: str) -> str:
        codigo = (codigo or "").strip()
        resumen = CATALOGO_COMPLETO.get(codigo.upper(), "")
        return f"{codigo} — {resumen}" if codigo and resumen else (codigo or "—")

    def _respuesta(texto: str) -> str:
        return re.sub(r"^(RE\d{4})\s+", r"\1 — ", (texto or "").strip()) or "—"

    aceptado = formatear_cop(getattr(glosa, "valor_aceptado", 0))
    encab = [c.upper() for c in (filas_cabecera or [[]])[0]]
    datos = [f for f in (filas_cabecera or [])[1:] if len(f) >= 3]
    if encab and "GLOSA" in encab[0] and datos:
        if len(datos) == 1:
            f = datos[0]
            # El valor de la glosa, con el formato del resto del papel ($ 36.402).
            objetado = (
                formatear_cop(glosa.valor_objetado)
                if getattr(glosa, "valor_objetado", None)
                else f[1].strip()
            )
            return [[_concepto(f[0]), _respuesta(f[2]), servicio or "—", objetado, aceptado]], None
        filas = [[_concepto(f[0]), _respuesta(f[2]), "—", f[1].strip(), "—"] for f in datos]
        total = ["TOTAL", "", "", formatear_cop(getattr(glosa, "valor_objetado", 0)), aceptado]
        return filas, total
    # Sin la tabla del dictamen (escritos viejos en texto): con los datos de la glosa.
    return [
        [
            _concepto(getattr(glosa, "codigo_glosa", "") or ""),
            _respuesta(getattr(glosa, "codigo_respuesta", "") or ""),
            servicio or "—",
            formatear_cop(getattr(glosa, "valor_objetado", 0)),
            aceptado,
        ]
    ], None


def _con_su_cierre(
    story: list, cierre: list, ancho: float, alto: float, titulos: tuple[str, ...] = ()
) -> None:
    """Pone `cierre` al final de `story` sin que quede solo en una hoja.

    POR QUÉ (28-11-2026). El PDF de FAMISANAR HUS0000576192 que se envió el 27-11 tenía
    seis hojas casi en blanco, con solo el renglón de los correos. Se midió con 60
    escritos de largo distinto: 12 terminaban en una hoja sin nada del escrito, con
    solo los correos o con la firma y los correos.

    El cierre va junto, y con lo último de arriba: la última sección entera con su
    título (un `Paragraph` con un estilo de `titulos`) si cabe en un tercio de hoja, o
    los últimos bloques de ella que quepan. Así la última hoja trae algo del escrito, la
    firma queda con lo que firma y el título no se queda solo al pie de la hoja de
    antes. Un bloque más largo que un tercio de hoja no se arrastra, porque dejaría ese
    hueco atrás; partirlo tampoco, porque el renglón partido se estira y queda un
    espacio de más en medio del párrafo (se probó). En ese caso, que es el del escrito
    largo sin fundamento ni soportes después, la firma y los correos van juntos: el
    renglón de los correos nunca queda solo.
    """
    from reportlab.platypus import KeepTogether

    cola: list = []
    alto_cola = 0.0
    while story:
        _, alto_bloque = story[-1].wrap(ancho, alto)
        if alto_cola + alto_bloque > alto / 3:
            break
        bloque = story.pop()
        cola.insert(0, bloque)
        alto_cola += alto_bloque
        if getattr(getattr(bloque, "style", None), "name", None) in titulos:
            break  # la sección con su título: lo de más arriba se queda
    story.append(KeepTogether(cola + list(cierre)))


#: Lo que `_pdf_dictamen_respuesta_firma_y_pie` le devuelve a `generar_pdf_dictamen`.
_SALIDAS_DE_PDF_DICTAMEN_2 = ()


def _pdf_dictamen_respuesta_firma_y_pie(
    *,
    BG,
    GRAY,
    GRAY_LIGHT,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    cm,
    colors,
    doc,
    linea,
    papel,
    st_celda_izq,
    st_cuerpo,
    st_lista,
    st_pie,
    st_seccion,
    story,
) -> dict:
    """El PDF radicable de una glosa, 2 de 2: la respuesta del hospital (con sus datos, normas y
    soportes), el espacio de firma y sello, y el pie con los correos.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `generar_pdf_dictamen`, con sus comentarios y
    en el mismo orden. Agrega al mismo `story` de la función.

    Devuelve, con los mismos nombres, lo que `generar_pdf_dictamen` lee después.
    """
    # ── La respuesta del hospital ───────────────────────────────────
    story.append(Paragraph("RESPUESTA DEL HOSPITAL", st_seccion))
    for parrafo in papel["respuesta"]:
        story.append(Paragraph(_parrafo_multilinea(parrafo), st_cuerpo))

    if papel["datos"]:
        t_srv = Table(
            [[k, Paragraph(_esc(v), st_celda_izq)] for k, v in papel["datos"]],
            colWidths=[3.6 * cm, doc.width - 3.6 * cm],
        )
        t_srv.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("TEXTCOLOR", (0, 0), (-1, -1), GRAY),
                    ("BACKGROUND", (0, 0), (0, -1), BG),
                    ("GRID", (0, 0), (-1, -1), 0.4, GRAY_LIGHT),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(Spacer(1, 4))
        story.append(t_srv)

    if papel["normas"]:
        story.append(Paragraph("FUNDAMENTO NORMATIVO", st_seccion))
        for i, norma in enumerate(papel["normas"], 1):
            story.append(Paragraph(f"{i}. {_esc(norma)}", st_lista))

    if papel["soportes"]:
        story.append(Paragraph("RELACIÓN DE SOPORTES APORTADOS", st_seccion))
        t_sop = Table(
            [["#", "Documento"]]
            + [
                [str(i), Paragraph(_esc(s), st_celda_izq)]
                for i, s in enumerate(papel["soportes"], 1)
            ],
            colWidths=[1.0 * cm, doc.width - 1.0 * cm],
            repeatRows=1,
        )
        t_sop.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("TEXTCOLOR", (0, 0), (-1, -1), GRAY),
                    ("BACKGROUND", (0, 0), (-1, 0), BG),
                    ("GRID", (0, 0), (-1, -1), 0.4, GRAY_LIGHT),
                    ("ALIGN", (0, 0), (0, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(t_sop)

    # ── Espacio de firma y sello ────────────────────────────────────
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
    # ── Pie ─────────────────────────────────────────────────────────
    # 24-11-2026 — sin «Generado por IA… verificar antes de radicar» ni
    # «Glosa interna #… Documento generado el…»: son para el gestor, y el papel
    # es de la entidad (`_contenido_del_papel`). El consecutivo va en la ficha.
    # 21-09-2026 (Fase 1) — LOS CORREOS DONDE LA ENTIDAD CONTESTA.
    # Único campo que el papel del navegador traía y este no. Se comparó campo
    # por campo contra los 22 escritos reales que el motor ya había producido,
    # y salió éste: sin los correos, la entidad no sabe a dónde responder la
    # glosa ni a dónde mandar el soporte que falte.
    correos = Paragraph(
        "Cualquier información sobre esta respuesta a los correos "
        "institucionales: cartera@hus.gov.co · glosasydevoluciones@hus.gov.co",
        st_pie,
    )
    # 28-11-2026: la firma y los correos no quedan solos en la última hoja.
    _con_su_cierre(
        story,
        [Spacer(1, 34), t_firma, Spacer(1, 16), linea, Spacer(1, 5), correos],
        doc.width,
        doc.height,
        titulos=(st_seccion.name,),
    )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_PDF_DICTAMEN_2}


#: Lo que `_pdf_dictamen_encabezado_ficha_y_detalle` le devuelve a `generar_pdf_dictamen`.
_SALIDAS_DE_PDF_DICTAMEN_1 = ("papel",)


def _pdf_dictamen_encabezado_ficha_y_detalle(
    *,
    BG,
    GRAY,
    GRAY_LIGHT,
    NAVY,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    cm,
    doc,
    factura,
    glosa,
    linea,
    paciente_visible,
    st_celda,
    st_celda_der,
    st_celda_izq,
    st_fecha,
    st_subtitulo,
    st_titulo,
    story,
) -> dict:
    """El PDF radicable de una glosa, 1 de 2: el encabezado, la ficha de la glosa y el detalle
    de lo objetado.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `generar_pdf_dictamen`, con sus comentarios y
    en el mismo orden. Agrega al mismo `story` de la función.

    Devuelve, con los mismos nombres, lo que `generar_pdf_dictamen` lee después.
    """
    # ── Encabezado institucional ────────────────────────────────────
    story.append(Paragraph("ESE HOSPITAL UNIVERSITARIO DE SANTANDER", st_titulo))
    story.append(Paragraph("NIT 900.006.037-4 · Bucaramanga, Santander", st_fecha))
    story.append(Paragraph("RESPUESTA A GLOSA / OBJECIÓN", st_subtitulo))
    story.append(Paragraph(_esc(_fecha_larga_bogota()), st_fecha))
    story.append(Spacer(1, 8))
    story.append(linea)
    story.append(Spacer(1, 12))

    # ── Lo que va al papel ──────────────────────────────────────────
    # 21-09-2026 — LOS AVISOS INTERNOS NO VAN EN EL PAPEL QUE SE RADICA.
    # El dictamen guardado trae antepuestos los recuadros de trabajo (el cruce
    # de la tarifa, «conceptos sin responder», «cláusulas sin responder»,
    # «defensa clínica débil», «entidad pagadora corregida»). En pantalla son
    # justo lo que el auditor tiene que ver; impresos, le entregan al pagador
    # nuestra deliberación interna —y, en dos de ellos, una confesión—.
    # Se quitan ACÁ y no en el conversor: el conversor también alimenta la
    # pantalla, donde los avisos sí deben salir.
    # 24-11-2026 — Y EL PAPEL SALE LIMPIO, COMO EL DEL DGH (`_contenido_del_papel`).
    filas_cabecera, papel = _contenido_del_papel(glosa.dictamen or "")

    # ── La ficha ────────────────────────────────────────────────────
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

    # 26-11-2026 (HUS0000577566): el corte a 90 caracteres dejaba «…BAJO LA MEDIDA
    # DE TOMA DE POSESIO» en todas las hojas que recibe FAMISANAR. La celda es un
    # Paragraph y el nombre largo baja de renglón; el tope solo frena un dato roto.
    datos = [
        ["Entidad", entidad[:200]],
        ["Factura", factura],
    ]
    paciente = getattr(glosa, "paciente", None) if paciente_visible is None else paciente_visible
    if paciente:
        datos.append(["Paciente", str(paciente)[:90]])
    numero_radicado = getattr(glosa, "numero_radicado", None)
    if numero_radicado:
        datos.append(["N° Radicado", str(numero_radicado)[:50]])
    if getattr(glosa, "id", None):
        datos.append(["Consecutivo", f"GL-{glosa.id}"])

    t_datos = Table(
        [[k, Paragraph(_esc(v), st_celda_izq)] for k, v in datos],
        colWidths=[3.6 * cm, doc.width - 3.6 * cm],
    )
    t_datos.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, -1), GRAY),
                ("BACKGROUND", (0, 0), (0, -1), BG),
                ("GRID", (0, 0), (-1, -1), 0.4, GRAY_LIGHT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t_datos)
    story.append(Spacer(1, 12))

    # ── El detalle, como el trámite de objeción del DGH ─────────────
    detalle, total = _filas_del_detalle(filas_cabecera, glosa, papel["servicio"])
    encab = [
        "Concepto de la objeción",
        "Concepto de la respuesta",
        "Servicio",
        "Valor objetado",
        "Valor aceptado",
    ]
    filas_pdf = [[Paragraph(f"<font color='white'><b>{c}</b></font>", st_celda) for c in encab]]
    for fila in detalle + ([total] if total else []):
        filas_pdf.append(
            [Paragraph(_esc(c), st_celda_izq) for c in fila[:3]]
            + [Paragraph(_esc(c), st_celda_der) for c in fila[3:]]
        )
    t_det = Table(
        filas_pdf, colWidths=[4.6 * cm, 4.2 * cm, 3.9 * cm, 2.25 * cm, 2.25 * cm], repeatRows=1
    )
    estilo_det = [
        ("GRID", (0, 0), (-1, -1), 0.4, GRAY_LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if total:
        estilo_det += [("BACKGROUND", (0, -1), (-1, -1), BG), ("SPAN", (0, -1), (2, -1))]
    t_det.setStyle(TableStyle(estilo_det))
    story.append(t_det)
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_PDF_DICTAMEN_1}


def generar_pdf_dictamen(glosa, paciente_visible: Optional[str] = None) -> bytes:
    """Genera el PDF radicable de la respuesta de UNA glosa.

    Args:
        glosa: GlosaRecord con dictamen no vacío.
        paciente_visible: lo que se imprime en «Paciente» en vez del nombre
            guardado. P-158 (09-12-2026): quien no ve al paciente baja el PDF
            con sus iniciales. None imprime el nombre guardado, como siempre (lo
            que se envía a la entidad).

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
    st_celda_izq = ParagraphStyle("CeldaIzqHUS", parent=st_celda, alignment=0, fontSize=8.5)
    st_celda_der = ParagraphStyle("CeldaDerHUS", parent=st_celda, alignment=2, fontSize=8.5)
    st_lista = ParagraphStyle(
        "ListaHUS", parent=st_cuerpo, leftIndent=12, firstLineIndent=-12, spaceAfter=2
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

    # Fase 2b: movido tal cual a `_pdf_dictamen_encabezado_ficha_y_detalle`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _pdf_dictamen_1 = _pdf_dictamen_encabezado_ficha_y_detalle(
        BG=BG,
        GRAY=GRAY,
        GRAY_LIGHT=GRAY_LIGHT,
        NAVY=NAVY,
        Paragraph=Paragraph,
        Spacer=Spacer,
        Table=Table,
        TableStyle=TableStyle,
        cm=cm,
        doc=doc,
        factura=factura,
        glosa=glosa,
        linea=linea,
        paciente_visible=paciente_visible,
        st_celda=st_celda,
        st_celda_der=st_celda_der,
        st_celda_izq=st_celda_izq,
        st_fecha=st_fecha,
        st_subtitulo=st_subtitulo,
        st_titulo=st_titulo,
        story=story,
    )
    papel = _pdf_dictamen_1["papel"]

    # Fase 2b: movido tal cual a `_pdf_dictamen_respuesta_firma_y_pie`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _pdf_dictamen_2 = _pdf_dictamen_respuesta_firma_y_pie(
        BG=BG,
        GRAY=GRAY,
        GRAY_LIGHT=GRAY_LIGHT,
        Paragraph=Paragraph,
        Spacer=Spacer,
        Table=Table,
        TableStyle=TableStyle,
        cm=cm,
        colors=colors,
        doc=doc,
        linea=linea,
        papel=papel,
        st_celda_izq=st_celda_izq,
        st_cuerpo=st_cuerpo,
        st_lista=st_lista,
        st_pie=st_pie,
        st_seccion=st_seccion,
        story=story,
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


# Hasta este número de conceptos, la carátula los lista uno por uno; con más, los
# agrupa por código de glosa (MG-27: «una factura con 1000 items»).
LIMITE_DEL_INDICE = 25


def _aceptado(g: Any) -> float:
    return float(getattr(g, "valor_aceptado", 0) or 0)


def _renglones(g: Any) -> int:
    """Cuántos renglones de la factura responde esa hoja (MG-24 los suma)."""
    return int(getattr(g, "renglones", 1) or 1)


def _miles(n: int) -> str:
    """1328 → «1.328»."""
    return f"{n:,}".replace(",", ".")


def _por_codigo(incluidos: list) -> list[tuple[str, list]]:
    """Los conceptos agrupados por código de glosa, en el orden en que aparecen."""
    grupos: dict[str, list] = {}
    for g in incluidos:
        grupos.setdefault((getattr(g, "codigo_glosa", "") or "—").strip() or "—", []).append(g)
    return list(grupos.items())


#: Lo que `_portada_lo_que_no_trae` le devuelve a `_portada_del_consolidado`.
_SALIDAS_DE_PORTADA_1 = ("filas",)


def _portada_lo_que_no_trae(
    *,
    GRAY,
    HexColor,
    Paragraph,
    ROJO,
    Spacer,
    Table,
    TableStyle,
    cm,
    colors,
    faltantes,
    st_alerta,
    st_h,
    story,
) -> dict:
    """La portada del PDF consolidado: lo que NO trae este documento.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: la función más grande,
    de menos de 300 renglones). `_portada_del_consolidado` tenía exactamente 300, y la auditoría
    pide menos. Movido tal cual, con sus comentarios: el aviso y la tabla de las glosas que no
    salen en el documento, antes del índice.

    Devuelve, con los mismos nombres, lo que `_portada_del_consolidado` lee después.
    """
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
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_PORTADA_1}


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
    from reportlab.platypus import (
        CondPageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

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
    # MG-27 (25-11-2026): «al principio de la respuesta llevar como una caratula con
    # los valores aceptados y no». Lo aceptado sale de cada concepto; lo no aceptado
    # es lo que queda en discusión.
    total_aceptado = sum(_aceptado(g) for g in incluidos)
    total_no_aceptado = max(total_contestado - total_aceptado, 0.0)
    renglones = sum(_renglones(g) for g in incluidos)

    # 26-11-2026 (HUS0000577566): el nombre de la entidad iba como texto suelto y
    # el de FAMISANAR («… EN INTERVENCION BAJO LA MEDIDA DE TOMA DE POSESION») se
    # salía del cuadro de la carátula. Como Paragraph, baja de renglón.
    st_ficha = ParagraphStyle("cf", parent=st_b, fontSize=9, leading=11.5)
    ficha = [
        ["N° Factura", _esc(factura or "—")],
        ["Entidad pagadora", Paragraph(_esc(entidad or "—"), st_ficha)],
        ["Conceptos de la factura", _miles(len(incluidos) + len(faltantes))],
        ["Conceptos en este documento", _miles(len(incluidos))],
    ]
    if renglones != len(incluidos):
        # MG-24: los renglones con la misma respuesta van en una sola hoja.
        ficha.append(["Renglones que responde", _miles(renglones)])
    ficha += [
        ["Valor que este documento responde", formatear_cop(total_contestado)],
        ["Valor aceptado", formatear_cop(total_aceptado)],
        ["Valor no aceptado", formatear_cop(total_no_aceptado)],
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

    # Fase 2b: movido tal cual a `_portada_lo_que_no_trae`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _portada_1 = _portada_lo_que_no_trae(
        GRAY=GRAY,
        HexColor=HexColor,
        Paragraph=Paragraph,
        ROJO=ROJO,
        Spacer=Spacer,
        Table=Table,
        TableStyle=TableStyle,
        cm=cm,
        colors=colors,
        faltantes=faltantes,
        st_alerta=st_alerta,
        st_h=st_h,
        story=story,
    )
    if _portada_1["filas"] is not _NO_EXISTE:
        filas = _portada_1["filas"]

    # ── El resumen contable de lo que sí trae (MG-27). Con pocos conceptos, uno
    # por renglón; con muchos («una factura con 1000 items»), agrupado por código
    # de glosa, para que quepa en la carátula.
    st_celda = ParagraphStyle(
        "cc", parent=st_b, fontSize=7.5, leading=9, textColor=GRAY, spaceBefore=0
    )
    totales = [
        formatear_cop(total_contestado),
        formatear_cop(total_aceptado),
        formatear_cop(total_no_aceptado),
    ]
    story.append(Spacer(1, 14))
    if len(incluidos) <= LIMITE_DEL_INDICE:
        titulo = Paragraph("CONCEPTOS RESPONDIDOS EN ESTE DOCUMENTO", st_h)
        filas = [["#", "Código", "Objetado", "Aceptado", "No aceptado", "Respuesta", "Consecutivo"]]
        for i, g in enumerate(incluidos, 1):
            objetado = float(getattr(g, "valor_objetado", 0) or 0)
            filas.append(
                [
                    str(i),
                    getattr(g, "codigo_glosa", "") or "—",
                    formatear_cop(objetado),
                    formatear_cop(_aceptado(g)),
                    formatear_cop(max(objetado - _aceptado(g), 0.0)),
                    getattr(g, "codigo_respuesta", "") or "—",
                    f"GL-{getattr(g, 'id', '—')}",
                ]
            )
        filas.append(["TOTAL", "", *totales, "", ""])
        anchos = [0.8, 2.0, 2.9, 2.9, 2.9, 1.9, 2.4]
        estilo_extra = [("SPAN", (0, -1), (1, -1))]
        nota = (
            "Cada concepto va en su propia página, con su respuesta, su fundamento "
            "normativo y los soportes aportados."
        )
    else:
        titulo = Paragraph("RESUMEN POR CÓDIGO DE GLOSA", st_h)
        filas = [["Código", "Renglones", "Objetado", "Aceptado", "No aceptado", "Respuesta"]]
        for codigo, grupo in _por_codigo(incluidos):
            objetado = sum(float(getattr(g, "valor_objetado", 0) or 0) for g in grupo)
            aceptado = sum(_aceptado(g) for g in grupo)
            respuestas = sorted({(getattr(g, "codigo_respuesta", "") or "—") for g in grupo})
            filas.append(
                [
                    codigo,
                    _miles(sum(_renglones(g) for g in grupo)),
                    formatear_cop(objetado),
                    formatear_cop(aceptado),
                    formatear_cop(max(objetado - aceptado, 0.0)),
                    # Varias respuestas en un código: el renglón crece, no se sale.
                    Paragraph(_esc(", ".join(respuestas)), st_celda),
                ]
            )
        filas.append(["TOTAL", _miles(renglones), *totales, ""])
        anchos = [2.2, 2.0, 3.0, 3.0, 3.0, 2.6]
        estilo_extra = [("ALIGN", (1, 1), (1, -1), "RIGHT")]
        nota = f"Son {_miles(len(incluidos))} hojas de respuesta, en las páginas siguientes."
        if renglones != len(incluidos):
            nota += (
                " Los renglones con la misma respuesta van en una sola hoja, con su valor sumado."
            )
    # Las columnas 2 a 4 son plata en las dos tablas: van a la derecha.
    numeros_desde = 2
    ti = Table(filas, colWidths=[a * cm for a in anchos], repeatRows=1)
    ti.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (-1, 0), BG),
                ("BACKGROUND", (0, -1), (-1, -1), BG),
                ("TEXTCOLOR", (0, 0), (-1, -1), GRAY),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("ALIGN", (numeros_desde, 1), (4, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                # 28-11-2026: si la tabla se parte, el TOTAL no pasa solo a la otra
                # hoja: van con él los dos últimos renglones.
                ("NOSPLIT", (0, -3), (-1, -1)),
                *estilo_extra,
            ]
        )
    )
    # 28-11-2026 (FAMISANAR HUS0000576192, 26 y 27-11): la nota con los correos iba
    # debajo de la tabla, y cuando la tabla llegaba al final de la hoja, la nota se
    # pasaba sola a una segunda hoja. Va arriba de la tabla: así la carátula termina en
    # la tabla, que se parte por renglones y con su encabezado.
    nota_p = Paragraph(
        # 24-11-2026: sin «Generado por IA… verificar y firmar antes de
        # radicar», que es para el gestor (`_contenido_del_papel`).
        f"{nota} Información: cartera@hus.gov.co · glosasydevoluciones@hus.gov.co",
        st_b,
    )
    # El título y la nota no se quedan solos al pie de la hoja: si con ellos no caben
    # el encabezado de la tabla y sus tres primeros renglones, empiezan en la siguiente.
    ti.wrap(doc.width, doc.height)
    alto_del_comienzo = (
        st_h.spaceBefore
        + titulo.wrap(doc.width, doc.height)[1]
        + st_h.spaceAfter
        + nota_p.wrap(doc.width, doc.height)[1]
        + 6
        + sum(ti._rowHeights[:4])
    )
    story.append(CondPageBreak(alto_del_comienzo))
    story += [titulo, nota_p, Spacer(1, 6), ti]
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
    """El nombre del PDF de la factura: su número (`HUS0000577566.pdf`).

    25-11-2026: decía `respuesta-consolidada-HUS…pdf`, y había que cambiarlo a mano
    antes de mandarlo. FAMISANAR lo recibe con el número de la factura (P-160, el
    correo del 06-11-2026 que mostró Yesid), y así va también en la carpeta del GI
    (OT-10, `HUS<n>.pdf`).
    """
    limpio = re.sub(r"[^A-Za-z0-9_-]", "", str(factura or ""))
    return f"{limpio}.pdf" if limpio else "respuesta-consolidada-sin-factura.pdf"
