"""El Excel del consolidado de PRE-AUDITORÍA, hecho para leerse.

POR QUÉ EXISTE (26-08-2026). El botón «Exportar Excel» sacaba una sola hoja de
15 columnas: los datos estaban, pero no decían nada. Yesid, textual: «quisiera
que el botón de exportar Excel me genere el Excel pero así como este, bien
detallado, bien definido, algo pulido».

Este módulo arma el libro completo: una fila por factura con **lo que escribió
el gestor**, las devoluciones agrupadas por causa —que es la pregunta que de
verdad importa: por qué se están devolviendo— y los resúmenes por gestor y por
entidad. Los totales son FÓRMULAS sobre la hoja de datos: si el auditor corrige
una fila, el resto se recalcula solo.

Vive en services/ y no en el router porque es lógica del negocio: qué se
muestra, cómo se agrupa y qué recomendación lleva cada causa.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from copy import copy
from datetime import date, datetime
from io import BytesIO
from typing import Optional

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties
from sqlalchemy.orm import Session

from app.core.tz import TZ_BOGOTA, a_utc
from app.models.db import (
    DgReportRecord,
    EnvioCargadoRecord,
    FacturaEventoRecord,
    FacturaPreauditoriaRecord,
    OficioDevolucionRecord,
    OficioRecepcionRecord,
    RadicacionCuentaRecord,
)
from app.core.logging_utils import logger
from app.services.egreso_rips_service import NOTA_SIN_MEMORIA, egresos_de
from app.services.plazo_envio_facturacion import (
    ACUERDO_CON_FACTURACION,
    PLAZO_DIAS_HABILES_FACTURACION,
    dictamen_envio,
)
from app.services.plazo_radicacion import PLAZO_DIAS_HABILES, dictamen_plazo
from app.services.preauditoria_service import ESTADO_EN_PALABRAS, MARCA_IMPORTACION_HISTORICA
from app.services.tramos import _NO_EXISTE

FUENTE = "Arial"
AZUL = "1F3864"
AZUL_CLARO = "D9E2F3"
GRIS = "F2F2F2"
AMBAR = "FFF2CC"
ROJO = "F8CECC"
VERDE = "E2EFDA"

# ------------------------------------------------------------------
# ¿Por qué se devolvió? Se deduce de lo que escribió el gestor.
# El orden importa: primero lo más específico. Los patrones salen de los
# textos reales del equipo (se revisaron 1.085 devoluciones el 25-08-2026).
# ------------------------------------------------------------------
CAUSAS_DEVOLUCION: list[tuple[str, str, str]] = [
    (
        "Falta el comprobante de recibido del usuario",
        r"COMPROBANTE DE RECIBIDO|RECIBIDO DEL USUARIO",
        "Anexar el comprobante de recibido firmado por el usuario en el archivo de epicrisis.",
    ),
    (
        "Falta la certificación de paciente por servicios prestados",
        r"CERTIFICACION DE PACIENTE|CERTIFICACION DEL PACIENTE",
        "Adjuntar la certificación de servicios prestados, firmada.",
    ),
    (
        "Sin soporte de envío de la factura electrónica",
        r"CORREO.*(FACTURACION|F\.?E)|NO SE EVIDENCIA CORREO|SOPORTE DE ENVIO DE LA FACTURACION"
        r"|FACTURACION ELECTRONICA",
        "Facturación debe enviar la factura desde el correo oficial y anexar el soporte.",
    ),
    (
        "Falta FURIPS o SIRAS",
        r"FURIPS|SIRAS|\bFUR\b",
        "Adjuntar el FURIPS y el reporte SIRAS en PDF, con la nomenclatura que exige ADRES.",
    ),
    (
        "Errores de fechas (ingreso, egreso, terapias)",
        r"ERROR EN LA[S]? FECHA|FECHA DE EGRESO|FECHA DE INGRESO"
        r"|FECHAS? .*(NO COINCIDE|NO CORRESPONDE)|INCONSISTENCIA EN LA FECHA",
        "Cuadrar las fechas entre la factura de venta, la historia y la certificación.",
    ),
    (
        "Falta la representación gráfica de la factura",
        r"REPRESENTACION GRAFICA",
        "Anexar la representación gráfica de la factura electrónica.",
    ),
    (
        "Falta orden médica o solicitud de servicios",
        r"ORDEN MEDICA|ORDEN DE SOLICITUD|SOLICITUD DE SERVICIO",
        "Anexar la orden médica que soporta el servicio facturado.",
    ),
    (
        "Falta historia clínica o epicrisis",
        r"HISTORIA CLINICA|EPICRISIS|\bHC\b|ARCHIVO EPI",
        "Completar el expediente clínico antes de entregar el paquete.",
    ),
    (
        "Certificado médico / tipo de evento",
        r"CERTIFICADO MEDICO|EVENTO TERRORISTA|ACCIDENTE DE TRANSITO",
        "Corregir el certificado: el tipo de evento debe coincidir con la atención.",
    ),
    (
        "Falta factura de compra / MAOS",
        r"FACTURA DE COMPRA|MAOS|OSTEOSINTESIS|MATERIAL",
        "Anexar la factura de compra del material de osteosíntesis.",
    ),
    (
        "Datos del FURIPS mal diligenciados (placa, campos)",
        r"CAMPO \d|PLACA|DILIGENCIAD",
        "Corregir en el FURIPS los campos que no coinciden con el evento.",
    ),
    (
        "Soportes ilegibles, con tachones o mal separados",
        r"TACHON|ILEGIBLE|SEPARAR LOS SOPORTE|INFOPOL",
        "Rehacer los soportes: legibles, sin tachones y separados como exige el proceso.",
    ),
    (
        "Falta RIPS o archivo JSON",
        r"\bRIPS\b|JSON",
        "Generar y anexar el RIPS en JSON para poder radicar.",
    ),
    (
        "Firmas o registro médico",
        r"FIRMA|REGISTRO MEDICO",
        "Firmar y sellar con registro médico los soportes que lo exigen.",
    ),
    (
        "Autorización, póliza o SOAT",
        r"AUTORIZACION|POLIZA|SOAT|AMPARO",
        "Verificar amparo y autorización antes de radicar.",
    ),
    (
        "Datos del paciente o documento",
        r"DOCUMENTO DE IDENTIDAD|NOMBRE DEL PACIENTE|CEDULA|NO CORRESPONDE AL PACIENTE",
        "Corregir la identificación del paciente en los soportes.",
    ),
    (
        "Validación con sistemas / facturación",
        r"VALIDACION|SISTEMAS|NO CUMPLE",
        "Revisar con sistemas la validación que está fallando.",
    ),
]
SIN_TEXTO = "Sin motivo escrito"
OTROS = "Otros motivos"
ACCIONES = {nombre: accion for nombre, _, accion in CAUSAS_DEVOLUCION}
ACCIONES[OTROS] = "Revisar caso por caso en la hoja DEVUELTAS AL DETALLE."
ACCIONES[SIN_TEXTO] = (
    "OJO: se devolvió sin dejar por escrito el motivo. Así no se puede sustentar ante la entidad."
)


def _sin_tildes(texto: str) -> str:
    t = unicodedata.normalize("NFD", (texto or "").upper())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def causa_de(texto: str) -> str:
    """La causa de la devolución, deducida de lo que escribió el gestor."""
    t = _sin_tildes(texto)
    if not t.strip():
        return SIN_TEXTO
    for nombre, patron, _ in CAUSAS_DEVOLUCION:
        if re.search(patron, t):
            return nombre
    return OTROS


# Los dos eventos de devolución del historial (ver preauditoria_service).
DEVOLUCION = ("DEVUELTA", "NUEVAMENTE_DEVUELTA")
# Excel no guarda más de 32.767 letras en una celda.
TOPE_CELDA = 32000


def _encabezado_devolucion(d: dict) -> str:
    """«R1 · 23/11/2026 · VANESA OSPINA · DEV-PRE-AUD-0330-2026»."""
    partes = [f"R{d['ronda']}"]
    if d.get("cuando"):
        partes.append(d["cuando"].strftime("%d/%m/%Y"))
    partes += [x for x in (d.get("auditor"), d.get("oficio_devolucion")) if x]
    return " · ".join(partes)


def devoluciones_en_texto(historial: list[dict]) -> str:
    """Las devoluciones que tuvo la factura, de la primera a la última."""
    texto = "\n\n".join(
        f"{_encabezado_devolucion(d)}\n{d['motivo'] or '(sin motivo escrito)'}" for d in historial
    )
    if len(texto) > TOPE_CELDA:
        texto = texto[:TOPE_CELDA] + "\n[…sigue en la hoja HISTORIAL DE DEVOLUCIONES]"
    return texto


def conceptos_en_texto(historial: list[dict]) -> str:
    """El concepto (la causa) de cada devolución, con su ronda."""
    return "\n".join(f"R{d['ronda']}: {causa_de(d['motivo'])}" for d in historial)


def _fecha(v) -> Optional[datetime]:
    if isinstance(v, datetime):
        return v.astimezone(TZ_BOGOTA).replace(tzinfo=None) if v.tzinfo else v
    return v if isinstance(v, date) else None


def _hora_de_colombia(v) -> Optional[datetime]:
    """Una hora que guardó la PÁGINA, en hora de Colombia.

    La página guarda en UTC cuándo se recibió el oficio y cuándo se escribió
    el envío, y en la base del PC (SQLite) esas horas vuelven sin zona. `_fecha`
    las dejaba tal cual: 5 horas adelantadas. La celda solo muestra el día, así
    que lo registrado después de las 7:00 p. m. salía con la fecha del día
    siguiente (prueba del 10-11-2026).

    OJO: NO sirve para lo que trajo la importación del consolidado histórico,
    que guardó la fecha del Excel tal cual, sin zona: pasarla por aquí le
    quitaría un día. Para eso está `_del_proceso`.
    """
    if isinstance(v, datetime):
        return a_utc(v).astimezone(TZ_BOGOTA).replace(tzinfo=None)
    return v if isinstance(v, date) else None


def _del_proceso(v, historico: bool) -> Optional[datetime]:
    """La fecha de algo que pasó en el proceso, según quién la guardó."""
    return _fecha(v) if historico else _hora_de_colombia(v)


def _vestir(celda, moldes: dict, clave, como) -> None:
    """Le pone a la celda su formato: el de cada `clave` se arma UNA sola vez.

    `como(celda)` la viste como siempre (letra, alineación, relleno, formato
    de número). La primera celda de cada `clave` pasa por ahí; las demás copian
    el resultado. Antes cada celda armaba su propia letra y su alineación: con
    36.000 facturas eran un millón de celdas y «Exportar Excel» tardaba 75 s,
    casi todo en eso (medido el 10-11-2026). El libro sale igual.
    """
    molde = moldes.get(clave)
    if molde is None:
        como(celda)
        moldes[clave] = copy(celda._style)
    else:
        celda._style = copy(molde)


def _texto(v) -> str:
    return (str(v).strip() if v is not None else "") or ""


# ------------------------------------------------------------------
# Ayudas de formato (que el libro se vea como un informe, no como un volcado)
# ------------------------------------------------------------------
def _titulo(ws, texto: str, sub: str, ancho: int, sub_desde: int = 1) -> None:
    """El título y, debajo, la explicación. `sub_desde` deja libres las primeras
    columnas de la fila 2 (en FACTURAS, para lo que se ve con el filtro)."""
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ancho)
    c = ws.cell(1, 1, texto)
    c.font = Font(name=FUENTE, size=15, bold=True, color="FFFFFF")
    c.fill = PatternFill("solid", fgColor=AZUL)
    c.alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[1].height = 30
    ws.merge_cells(start_row=2, start_column=sub_desde, end_row=2, end_column=ancho)
    c = ws.cell(2, sub_desde, sub)
    c.font = Font(name=FUENTE, size=9.5, italic=True, color="404040")
    c.alignment = Alignment(indent=1, vertical="center", wrap_text=True)
    ws.row_dimensions[2].height = 30


def _encabezado(ws, fila: int, cols: list[str], anchos: list[int]) -> None:
    borde = Border(bottom=Side(style="medium", color=AZUL))
    for i, v in enumerate(cols, 1):
        c = ws.cell(fila, i, v)
        c.font = Font(name=FUENTE, size=10, bold=True, color=AZUL)
        c.fill = PatternFill("solid", fgColor=AZUL_CLARO)
        c.border = borde
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[fila].height = 30
    for i, a in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = a


def _celda(
    ws, fila, col, valor, *, negrita=False, fmt=None, ajuste=False, centro=False, relleno=None
):
    c = ws.cell(fila, col, valor)
    c.font = Font(name=FUENTE, size=10, bold=negrita)
    c.alignment = Alignment(
        vertical="center" if not ajuste else "top",
        wrap_text=ajuste,
        horizontal="center" if centro else "general",
    )
    if fmt:
        c.number_format = fmt
    if relleno:
        c.fill = PatternFill("solid", fgColor=relleno)
    return c


# ------------------------------------------------------------------
# Los datos, en pocas consultas (nunca una por factura)
# ------------------------------------------------------------------
def _reunir(db: Session) -> list[dict]:
    filas = (
        db.query(FacturaPreauditoriaRecord, RadicacionCuentaRecord, DgReportRecord)
        .outerjoin(
            RadicacionCuentaRecord,
            RadicacionCuentaRecord.factura == FacturaPreauditoriaRecord.factura,
        )
        .outerjoin(DgReportRecord, DgReportRecord.factura == FacturaPreauditoriaRecord.factura)
        .order_by(FacturaPreauditoriaRecord.envio_actual, FacturaPreauditoriaRecord.factura)
        .all()
    )
    escribio: dict[str, tuple] = {}
    audito: dict[str, tuple] = {}
    motivo: dict[str, str] = {}
    decision = {"RADICADA", "DEVUELTA", "SUBSANADA", "NUEVAMENTE_DEVUELTA"}
    # Las devoluciones que tuvo cada factura, aunque hoy ya esté radicada.
    # Pedido del 30-11-2026: «necesito que en excel tambien me salga los motivos
    # de devolcion que tuvo su concepto». Al subsanar, la observación de la
    # factura se reescribe («SOPORTES OK») y el motivo de la devolución solo
    # quedaba en el historial de la página.
    devoluciones: dict[str, list[dict]] = {}
    ultima: dict[str, Optional[dict]] = {}  # la última decisión, si fue devolución
    for ev in (
        db.query(FacturaEventoRecord)
        .order_by(FacturaEventoRecord.creado_en, FacturaEventoRecord.id)
        .all()
    ):
        # Lo de la importación histórica trae la fecha del Excel, sin zona; lo
        # que guardó la página va en UTC (ver `_hora_de_colombia`).
        cuando = _del_proceso(ev.creado_en, ev.creado_por == MARCA_IMPORTACION_HISTORICA)
        if ev.tipo_evento == "ESCRITA" and ev.factura not in escribio:
            escribio[ev.factura] = (_texto(ev.auditor), cuando)
        if ev.tipo_evento in decision:
            audito[ev.factura] = (_texto(ev.auditor), cuando, ev.tipo_evento)
            if ev.motivo or ev.observaciones:
                motivo[ev.factura] = _texto(ev.motivo) or _texto(ev.observaciones)
            ultima[ev.factura] = None
            if ev.tipo_evento in DEVOLUCION:
                dev = {
                    "ronda": ev.ronda or 1,
                    "cuando": cuando,
                    "auditor": _texto(ev.auditor),
                    "oficio": _texto(ev.oficio_fhus),
                    "envio": _texto(ev.envio),
                    "oficio_devolucion_id": ev.oficio_devolucion_id,
                    "motivo": _texto(ev.motivo) or _texto(ev.observaciones),
                }
                devoluciones.setdefault(ev.factura, []).append(dev)
                ultima[ev.factura] = dev
        elif ev.tipo_evento == "REVERTIDA":
            # «Dejar pendiente» deshace la última decisión. Si fue una
            # devolución, el contador de la factura la descuenta, y aquí
            # tampoco cuenta: el historial de la página la sigue mostrando.
            dev = ultima.pop(ev.factura, None)
            if dev is not None:
                lista = devoluciones[ev.factura]
                lista.pop(next(i for i, x in enumerate(lista) if x is dev))
    consecutivos = {d.id: d.consecutivo for d in db.query(OficioDevolucionRecord).all()}

    # En qué OTROS oficios ya venía cada envío (pedido del 22-09-2026: «que me
    # diga si el número del envío ya venía asociado a otro oficio»). Un solo
    # mapa para todas las filas — nunca una consulta por factura.
    oficios_de_envio: dict[str, set[int]] = {}
    for envio, oficio_id in db.query(EnvioCargadoRecord.envio, EnvioCargadoRecord.oficio_id):
        if envio and oficio_id is not None:
            oficios_de_envio.setdefault(envio, set()).add(oficio_id)
    oficios = db.query(OficioRecepcionRecord).all()
    radicados = {o.id: _texto(o.numero_radicado) for o in oficios}
    # El recibido de una factura es el de su oficio. Los oficios que registró
    # la página lo guardan en UTC; los de la importación histórica, no. Si la
    # factura no está en ningún oficio, la fecha se deja como viene.
    de_la_pagina = {o.id for o in oficios if o.creado_por != MARCA_IMPORTACION_HISTORICA}

    datos = []
    for f, rad, dg in filas:
        esc = escribio.get(f.factura, ("", None))
        aud = audito.get(f.factura, ("", None, ""))
        observado = _texto(f.motivo_ultima_devolucion) or motivo.get(f.factura, "")
        devuelta = f.resultado_actual == "DEVUELTA"
        envio = f.envio_actual or (rad.envio if rad else "")
        otros_oficios = sorted(
            radicados.get(oid) or f"oficio #{oid}"
            for oid in oficios_de_envio.get(envio, ())
            if oid != f.oficio_actual_id
        )
        # SUBSANADA también está radicada (tras subsanar), igual que en la
        # vista previa del envío.
        plazo = dictamen_plazo(
            _fecha(rad.f_factura if rad else None),
            ya_radicada=(f.estado in ("RADICADA", "SUBSANADA")),
        )
        # 23-09-2026, reunión con Facturación: 12 días hábiles desde que se
        # genera la factura hasta que le llega a Pre-auditoría. Se cuenta con
        # el f_recibido CANÓNICO (del oficio que la trajo), nunca el de la
        # fuente de Radicación — son fechas de dos hitos distintos.
        recibido = _del_proceso(f.f_recibido, f.oficio_actual_id not in de_la_pagina)
        envio_fact = dictamen_envio(rad.f_factura if rad else None, f_recibido=recibido)
        datos.append(
            {
                "envio": envio,
                "oficio": _texto(f.oficio_fhus),
                "factura": f.factura,
                "f_recibido": recibido or _fecha(rad.f_recibido if rad else None),
                "f_factura": _fecha(rad.f_factura if rad else None),
                "entidad": _texto(rad.entidad if rad else ""),
                "nit": _texto(rad.nit if rad else ""),
                "valor": (rad.valor if rad else 0) or 0,
                "correo_fe": (dg.correo_fe if dg else "NO"),
                "estado": _texto(f.estado),
                "resultado": _texto(f.resultado_actual),
                "causa": causa_de(observado) if devuelta else "",
                "observado": observado,
                "observaciones": _texto(f.observaciones),
                "ronda": f.ronda_actual or 1,
                "subsanaciones": f.num_subsanacion or 0,
                "devoluciones": f.num_devoluciones or 0,
                "escribio": esc[0],
                "f_escribio": esc[1],
                "audito": _texto(f.auditor) or aud[0],
                "f_audito": _hora_de_colombia(f.fecha_auditoria) or aud[1],
                "oficio_devolucion": consecutivos.get(f.oficio_devolucion_id, ""),
                "plazo_dias": plazo["dias_habiles"],
                "plazo_vencida": plazo["vencida"],
                "plazo_texto": plazo["texto"],
                "envio_en_otros_oficios": ", ".join(otros_oficios),
                "envio_fact_dias": envio_fact["dias_habiles"],
                "envio_fact_vencido": envio_fact["vencida"],
                "envio_fact_texto": envio_fact["texto"],
                "historial_dev": [
                    {**dv, "oficio_devolucion": consecutivos.get(dv["oficio_devolucion_id"], "")}
                    for dv in devoluciones.get(f.factura, [])
                ],
            }
        )

    # Los meses desde el egreso del RIPS (pedido del 22-09-2026: «solo meses,
    # nada de 9 meses y 22 días»). Memoria primero; lo que no alcance a leerse
    # queda anotado y sale en el próximo export. Y pase lo que pase con esa
    # memoria, el Excel SALE: la columna es un agregado, no puede tumbar el
    # informe entero (lección del 22-09: el export contestó error 500).
    try:
        egresos = egresos_de(db, [(d["factura"], d["f_factura"]) for d in datos])
    except Exception:
        logger.exception("El Excel del consolidado no pudo leer la memoria de egresos")
        egresos = {}
    for d in datos:
        e = egresos.get(d["factura"])
        d["meses_egreso"] = e.get("meses") if e else None
        d["meses_egreso_nota"] = e.get("nota", "") if e else NOTA_SIN_MEMORIA
    return datos


# ------------------------------------------------------------------
# El consolidado ordenado (P-270, Yesid, 09-12-2026, G-73: «B: confirmo
# todas»; el P-270 pedía «Sí»). El 27-11 Yesid pidió el consolidado de ese día
# «mas entendible y facil de leer sin quitar numeros o datos importantes», y se
# le entregó ordenado, armado fuera del motor. Desde el 09-12 el botón lo saca
# así:
#   · FACTURAS va en seis bloques de colores, con la factura, la entidad y el
#     valor fijos a la izquierda; arriba dice cuántas facturas y cuánta plata se
#     ven con el filtro puesto;
#   · una sola columna de observación, los plazos con el estado y los días en
#     columnas aparte, y el nombre corto de la entidad;
#   · RESUMEN con los plazos y las devueltas al menos una vez; POR GESTOR y POR
#     ENTIDAD con pendientes y total, para que cuadren con el RESUMEN;
#   · CÓMO LEER explica las hojas, los bloques, los colores, los estados y lo
#     que no cuadra en los datos.
# Esto cambia de puesto las columnas de FACTURAS, que no se movían desde el
# 22-09 «para no descuadrar a nadie»: lo decidió Yesid con el P-270. Por eso
# las otras hojas y las pruebas buscan cada columna por su título (`columna`).
# ------------------------------------------------------------------
#: (nombre, color fuerte, color claro, qué trae)
BLOQUES_FACTURAS: tuple[tuple[str, str, str, str], ...] = (
    (
        "LA FACTURA",
        "1F3864",
        "D9E2F3",
        "El número, la entidad (el nombre corto, la razón social y el NIT), el valor, la "
        "fecha y si la factura electrónica se envió por correo.",
    ),
    (
        "EL RESULTADO",
        "375623",
        "E2EFDA",
        "Qué se decidió (RADICAR, DEVUELTA o PENDIENTE), el estado en el sistema, la causa "
        "de la devolución y cuántas rondas, subsanaciones y devoluciones lleva.",
    ),
    (
        "DE DÓNDE VIENE",
        "44546A",
        "D6DCE4",
        "El envío, el oficio con que llegó, cuándo se recibió y si el envío ya venía en otro "
        "oficio.",
    ),
    (
        "QUIÉN LA TRABAJÓ",
        "5B2C6F",
        "E4DFEC",
        "Quién escribió el envío y cuándo, quién auditó y el oficio de devolución.",
    ),
    (
        "LOS PLAZOS",
        "833C0B",
        "FCE4D6",
        f"Los dos plazos, cada uno con su estado y sus días hábiles: los {PLAZO_DIAS_HABILES} "
        "para radicar desde la factura y los "
        f"{PLAZO_DIAS_HABILES_FACTURACION} que tiene Facturación para enviarla a "
        "Pre-auditoría. Y los meses desde el egreso, que salen del RIPS.",
    ),
    (
        "LO QUE ESCRIBIÓ EL GESTOR",
        "1F5F5B",
        "DDEBEA",
        "La observación del gestor y los motivos de todas las devoluciones que tuvo la "
        "factura, con su concepto.",
    ),
)
PLAZO_RAD = f"Radicación: estado del plazo ({PLAZO_DIAS_HABILES} háb.)"
PLAZO_FAC = f"Facturación: estado del envío ({PLAZO_DIAS_HABILES_FACTURACION} háb.)"
OBSERVACION = "Lo que escribió el gestor"
#: Las columnas de FACTURAS, en su orden: (título, ancho, bloque).
COLUMNAS_FACTURAS: tuple[tuple[str, int, int], ...] = (
    ("Factura", 17, 0),
    ("Entidad", 24, 0),
    ("Valor", 14, 0),
    ("Razón social", 32, 0),
    ("NIT", 13, 0),
    ("Fecha factura", 13, 0),
    ("Correo F.E.", 11, 0),
    ("Resultado", 13, 1),
    ("Estado", 24, 1),
    ("Por qué se devolvió (causa)", 32, 1),
    ("Ronda", 8, 1),
    ("Subsanaciones", 14, 1),
    ("Devoluciones", 14, 1),
    ("Envío", 10, 2),
    ("Oficio", 20, 2),
    ("Recibido", 12, 2),
    ("El envío ya venía en otro oficio", 24, 2),
    ("Escribió el envío", 22, 3),
    ("Fecha en que se escribió", 15, 3),
    ("Auditó", 22, 3),
    ("Oficio de devolución", 20, 3),
    (PLAZO_RAD, 16, 4),
    ("Días hábiles desde la factura", 12, 4),
    (PLAZO_FAC, 17, 4),
    ("Días hábiles que tardó Facturación en enviarla", 14, 4),
    ("Meses desde el egreso (RIPS)", 15, 4),
    (OBSERVACION, 62, 5),
    ("Motivos de las devoluciones que tuvo", 60, 5),
    ("Concepto (causa) de esas devoluciones", 32, 5),
)
_MONEDA = {"Valor"}
_FECHAS = {"Fecha factura", "Recibido", "Fecha en que se escribió"}
_AJUSTE = {
    "Entidad",
    "Razón social",
    "Por qué se devolvió (causa)",
    "El envío ya venía en otro oficio",
    "Meses desde el egreso (RIPS)",
    OBSERVACION,
    "Motivos de las devoluciones que tuvo",
    "Concepto (causa) de esas devoluciones",
}
_CENTRO = {
    "Ronda",
    "Subsanaciones",
    "Devoluciones",
    PLAZO_RAD,
    "Días hábiles desde la factura",
    PLAZO_FAC,
    "Días hábiles que tardó Facturación en enviarla",
}
#: Los estados del plazo que van en rojo.
_PLAZO_EN_ROJO = {PLAZO_RAD: {"VENCIDA"}, PLAZO_FAC: {"VENCIDA", "TARDÍA"}}


def columna(titulo: str) -> int:
    """El número de la columna de FACTURAS que lleva ese título (A = 1).

    Las otras hojas y las pruebas la buscan por el título: si un día cambia el
    orden, no hay que volver a contar columnas."""
    for i, (t, _, _) in enumerate(COLUMNAS_FACTURAS, 1):
        if t == titulo:
            return i
    raise KeyError(titulo)


def _letra(titulo: str) -> str:
    return get_column_letter(columna(titulo))


def estado_del_plazo(texto: str) -> str:
    """«VIGENTE (quedan 3 háb.)» → «VIGENTE»; «TARDÍA (tardó 15 háb., 3 de más)» →
    «TARDÍA»; «ya radicada» → «YA RADICADA». Los días van en su propia columna, y
    con los dos se rearma la frase: así se filtra con un clic."""
    return re.sub(r"\s*\(.*\)\s*$", "", texto or "").strip().upper()


def una_sola_observacion(escrito: str, observaciones: str) -> str:
    """«Lo que escribió el gestor» y «Observaciones» traían casi siempre el mismo
    texto. Queda uno: el del gestor y, si viene vacío, el de las observaciones. En
    el consolidado del 27-11 fueron 578 facturas, casi todas con «SOPORTES OK».
    Si los dos dicen cosas distintas, van los dos: no se pierde ningún dato."""
    a, b = (escrito or "").strip(), (observaciones or "").strip()
    if not a:
        return b
    if not b or _sin_tildes(b) in _sin_tildes(a):
        return a
    return f"{a}\n\nObservaciones: {b}"


def nombre_corto_de_la_entidad(razon_social: str) -> str:
    """El nombre para leer: la razón social sin la forma legal («LA PREVISORA S A
    COMPAÑIA DE SEGUROS» → «LA PREVISORA COMPAÑIA DE SEGUROS»). Es la regla de
    `nombre_corto_sugerido`, que no adivina más: la razón social completa y el
    NIT van al lado, en el mismo bloque."""
    from app.services.mesa_conciliacion import nombre_corto_sugerido

    return nombre_corto_sugerido(razon_social) or (razon_social or "").strip()


def _a_lo_ancho(ws) -> None:
    """Al imprimir, la hoja cabe a lo ancho de la página y sigue hacia abajo: así la
    explicación no se va a otra hoja, lejos de su título."""
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0


def _alto_para(texto: str, ancho: int, minimo: float = 30) -> float:
    """El alto de una fila para que se lea todo el texto de una celda de ese ancho.

    Excel no lo calcula solo al abrir el archivo: se estima por renglones, a unas
    1,15 letras por unidad de ancho con la letra de 9 puntos. Tope de Excel: 409."""
    por_renglon = max(10, int(ancho * 1.15))
    renglones = sum(max(1, -(-len(parte) // por_renglon)) for parte in (texto or "").split("\n"))
    return min(409.0, max(minimo, 12.5 * renglones))


def lo_que_no_cuadra(datos: list[dict]) -> list[str]:
    """Lo que el motor ve raro en los datos, para la hoja CÓMO LEER. Se avisa y no
    se corrige: cada cosa se arregla en la página, donde nació."""
    avisos = []
    sin_gestor = sum(1 for d in datos if not d["audito"])
    if sin_gestor:
        avisos.append(
            f"{sin_gestor} factura(s) no tienen gestor en «Auditó». En POR GESTOR van en la "
            "fila «(sin gestor en «Auditó»)», para que el total cuadre."
        )
    sin_entidad = sum(1 for d in datos if not d["entidad"])
    if sin_entidad:
        avisos.append(
            f"{sin_entidad} factura(s) no tienen entidad. En POR ENTIDAD van en la fila "
            "«(sin entidad)»."
        )
    nombres: dict[str, set[str]] = {}
    for d in datos:
        nit = re.sub(r"\D", "", d["nit"] or "")
        if nit and d["entidad"]:
            nombres.setdefault(nit, set()).add(d["entidad"])
    dobles = sorted((nit, sorted(n)) for nit, n in nombres.items() if len(n) > 1)
    for nit, n in dobles[:10]:
        avisos.append(
            f"El NIT {nit} aparece con {len(n)} nombres: " + " y ".join(f"«{x}»" for x in n) + "."
        )
    if len(dobles) > 10:
        avisos.append(f"…y {len(dobles) - 10} NIT más con más de un nombre.")
    return avisos


# ------------------------------------------------------------------
# El libro
# ------------------------------------------------------------------
#: Lo que `_consolidado_las_devoluciones_por_gestor_y_entidad` le devuelve a `construir_consolidado_excel`.
_SALIDAS_DE_CONSOLIDADO_4 = ()


def _consolidado_las_devoluciones_por_gestor_y_entidad(
    *,
    AUD,
    CAU,
    ENT,
    RES,
    VAL,
    c,
    causas,
    color,
    datos,
    devueltas,
    entidades,
    f,
    gestores,
    wb,
    causa=_NO_EXISTE,
    d=_NO_EXISTE,
    j=_NO_EXISTE,
    n=_NO_EXISTE,
    v=_NO_EXISTE,
    variante=_NO_EXISTE,
) -> dict:
    """El consolidado de la pre-auditoría, 4 de 4: las devoluciones, por gestor y por entidad.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `construir_consolidado_excel`, con sus
    comentarios y en el mismo orden: las hojas «POR QUÉ SE DEVUELVEN», «DEVUELTAS AL DETALLE»,
    «POR GESTOR», «POR ENTIDAD» y el «HISTORIAL DE DEVOLUCIONES».

    Devuelve, con los mismos nombres, lo que `construir_consolidado_excel` lee después.
    """
    # Lo que no existía en `construir_consolidado_excel` tampoco existe aquí.
    if causa is _NO_EXISTE:
        del causa
    if d is _NO_EXISTE:
        del d
    if j is _NO_EXISTE:
        del j
    if n is _NO_EXISTE:
        del n
    if v is _NO_EXISTE:
        del v
    if variante is _NO_EXISTE:
        del variante
    # ── POR QUÉ SE DEVUELVEN ──
    pq = wb.create_sheet("POR QUÉ SE DEVUELVEN", 2)
    _titulo(
        pq,
        "POR QUÉ SE DEVUELVEN LAS FACTURAS",
        "Agrupadas por causa, deducida de lo que escribió el gestor. Fórmulas sobre la hoja FACTURAS.",
        6,
    )
    _encabezado(
        pq,
        4,
        [
            "Causa",
            "Facturas devueltas",
            "% de las devueltas",
            "Valor devuelto",
            "% del valor",
            "Qué hacer",
        ],
        [36, 16, 16, 18, 13, 56],
    )
    for n, causa in enumerate(causas):
        f = 5 + n
        c = _celda(pq, f, 1, causa, negrita=(causa == SIN_TEXTO), ajuste=True)
        if causa in (SIN_TEXTO, OTROS):
            c.fill = PatternFill("solid", fgColor=AMBAR)
        _celda(pq, f, 2, f"=COUNTIF({CAU},$A{f})", fmt="#,##0", centro=True)
        _celda(pq, f, 3, f"=IFERROR(B{f}/$B${5 + len(causas)},0)", fmt="0.0%", centro=True)
        _celda(pq, f, 4, f"=SUMIF({CAU},$A{f},{VAL})", fmt='"$"#,##0')
        _celda(pq, f, 5, f"=IFERROR(D{f}/$D${5 + len(causas)},0)", fmt="0.0%", centro=True)
        _celda(pq, f, 6, ACCIONES.get(causa, ""), ajuste=True)
        pq.row_dimensions[f].height = 32
    t = 5 + len(causas)
    _celda(pq, t, 1, "TOTAL DEVUELTAS", negrita=True, relleno=AZUL_CLARO)
    _celda(
        pq,
        t,
        2,
        f'=COUNTIF({RES},"DEVUELTA")',
        negrita=True,
        fmt="#,##0",
        centro=True,
        relleno=AZUL_CLARO,
    )
    _celda(pq, t, 3, "", relleno=AZUL_CLARO)
    _celda(
        pq,
        t,
        4,
        f'=SUMIF({RES},"DEVUELTA",{VAL})',
        negrita=True,
        fmt='"$"#,##0',
        relleno=AZUL_CLARO,
    )
    _celda(pq, t, 5, "", relleno=AZUL_CLARO)
    _celda(pq, t, 6, "", relleno=AZUL_CLARO)
    if causas:
        g = BarChart()
        g.type = "bar"
        g.title = "Facturas devueltas por causa"
        g.height, g.width = 11, 22
        g.add_data(Reference(pq, min_col=2, min_row=4, max_row=t - 1), titles_from_data=True)
        g.set_categories(Reference(pq, min_col=1, min_row=5, max_row=t - 1))
        pq.add_chart(g, f"A{t + 3}")

    # ── DEVUELTAS AL DETALLE ──
    dd = wb.create_sheet("DEVUELTAS AL DETALLE", 3)
    _titulo(
        dd,
        "DEVUELTAS: QUÉ HAY QUE CORREGIR, FACTURA POR FACTURA",
        "El texto completo de lo que observó el gestor. Esta es la hoja que se le pasa a Facturación.",
        9,
    )
    _encabezado(
        dd,
        4,
        [
            "Causa",
            "Oficio",
            "Envío",
            "Factura",
            "Entidad",
            "Valor",
            "Lo que escribió el gestor",
            "Quién la auditó",
            "Oficio de devolución",
        ],
        [32, 20, 10, 17, 28, 14, 66, 22, 20],
    )
    moldes_dd: dict = {}
    for n, d in enumerate(
        sorted(devueltas, key=lambda x: (x["causa"], x["entidad"], x["factura"]))
    ):
        f = 5 + n
        for j, v in enumerate(
            [
                d["causa"],
                d["oficio"],
                d["envio"],
                d["factura"],
                d["entidad"],
                d["valor"],
                d["observado"],
                d["audito"],
                d["oficio_devolucion"],
            ],
            1,
        ):
            c = dd.cell(f, j, v)

            def como_devuelta(c, j=j):
                c.font = Font(name=FUENTE, size=9)
                c.alignment = Alignment(vertical="top", wrap_text=(j in (1, 5, 7)))
                if j == 6:
                    c.number_format = '"$"#,##0'

            _vestir(c, moldes_dd, j, como_devuelta)
        # P-270: cada fila con el alto de su texto, para leerlo sin abrir la celda.
        dd.row_dimensions[f].height = max(
            _alto_para(d["observado"], 66), _alto_para(d["causa"], 32), _alto_para(d["entidad"], 28)
        )
    dd.freeze_panes = "A5"
    if devueltas:
        dd.auto_filter.ref = f"A4:I{4 + len(devueltas)}"

    # ── POR GESTOR ──
    pg = wb.create_sheet("POR GESTOR", 4)
    _titulo(
        pg,
        "QUÉ AUDITÓ CADA GESTOR",
        "Fórmulas sobre la hoja FACTURAS. El total cuadra con el RESUMEN.",
        7,
    )
    filas_g = [(g_, None) for g_ in gestores]
    if any(not d["audito"] for d in datos):
        filas_g.append(("(sin gestor en «Auditó»)", '""'))
    _por_grupo(pg, "Gestor", "Facturas auditadas", filas_g, AUD, RES, VAL, 30)

    # ── POR ENTIDAD ──
    pe = wb.create_sheet("POR ENTIDAD", 5)
    _titulo(
        pe,
        "QUÉ PASA CON CADA ENTIDAD",
        f"Las {len(entidades)} entidad(es), de la que más facturas tiene a la que menos, con su "
        "tasa de devolución. El total cuadra con el RESUMEN.",
        7,
    )
    filas_e = [(e_, None) for e_ in entidades]
    if any(not d["entidad"] for d in datos):
        filas_e.append(("(sin entidad)", '""'))
    _por_grupo(pe, "Entidad", "Facturas", filas_e, ENT, RES, VAL, 40)

    # ── HISTORIAL DE DEVOLUCIONES (30-11-2026) ──
    # Una fila por devolución, como el historial de la página, para filtrar
    # por concepto, entidad o gestor aunque la factura ya se haya radicado.
    hd = wb.create_sheet("HISTORIAL DE DEVOLUCIONES", 4)
    _titulo(
        hd,
        "HISTORIAL DE DEVOLUCIONES: TODAS LAS QUE HA TENIDO CADA FACTURA",
        "Una fila por devolución, aunque la factura ya esté radicada o subsanada: cuándo, quién "
        "la devolvió, el motivo y su concepto. Las devoluciones que se deshicieron con «Dejar "
        "pendiente» no salen, igual que en la columna Devoluciones.",
        13,
    )
    _encabezado(
        hd,
        4,
        [
            "Factura",
            "Entidad",
            "Valor",
            "Ronda",
            "Fecha de la devolución",
            "Quién la devolvió",
            "Oficio",
            "Envío",
            "Oficio de devolución",
            "Motivo de la devolución",
            "Concepto (causa)",
            "Resultado hoy",
            "Estado hoy",
        ],
        [17, 30, 14, 8, 13, 22, 20, 10, 22, 70, 32, 13, 26],
    )
    moldes_hd: dict = {}
    n_hd = 0
    for d in datos:
        for dv in d["historial_dev"]:
            f = 5 + n_hd
            n_hd += 1
            for j, v in enumerate(
                [
                    d["factura"],
                    d["entidad"],
                    d["valor"],
                    f"R{dv['ronda']}",
                    dv["cuando"],
                    dv["auditor"],
                    dv["oficio"],
                    dv["envio"],
                    dv["oficio_devolucion"],
                    dv["motivo"] or "(sin motivo escrito)",
                    causa_de(dv["motivo"]),
                    d["resultado"],
                    d["estado"],
                ],
                1,
            ):
                c = hd.cell(f, j, v)

                def como_historial(c, j=j, v=v):
                    c.font = Font(name=FUENTE, size=9, bold=(j == 12))
                    c.alignment = Alignment(
                        vertical="top",
                        wrap_text=j in (2, 10, 11),
                        horizontal="center" if j in (4, 5, 12) else "general",
                    )
                    if j == 3:
                        c.number_format = '"$"#,##0'
                    if j == 5:
                        c.number_format = "DD/MM/YYYY"
                    if j == 12:
                        c.fill = PatternFill("solid", fgColor=color.get(v, GRIS))

                variante = color.get(v, GRIS) if j == 12 else None
                _vestir(
                    c, moldes_hd, (j, variante, isinstance(v, (datetime, date))), como_historial
                )
            hd.row_dimensions[f].height = 30
    hd.freeze_panes = "B5"
    if n_hd:
        hd.auto_filter.ref = f"A4:M{4 + n_hd}"
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_CONSOLIDADO_4}


#: Lo que `_consolidado_el_resumen` le devuelve a `construir_consolidado_excel`.
_SALIDAS_DE_CONSOLIDADO_3 = (
    "f",
    "causa",
    "n",
)


def _consolidado_el_resumen(
    *,
    CAU,
    DEV,
    PLF,
    PLR,
    REC,
    RES,
    VAL,
    causas,
    datos,
    hoy,
    wb,
    f=_NO_EXISTE,
    n=_NO_EXISTE,
) -> dict:
    """El consolidado de la pre-auditoría, 3 de 4: la hoja «RESUMEN».

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `construir_consolidado_excel`, con sus
    comentarios y en el mismo orden: los indicadores, los plazos y las devoluciones, las tres
    causas que más devuelven y la gráfica del resultado de las facturas.

    Devuelve, con los mismos nombres, lo que `construir_consolidado_excel` lee después.
    """
    # Lo que no existía en `construir_consolidado_excel` tampoco existe aquí.
    if f is _NO_EXISTE:
        del f
    if n is _NO_EXISTE:
        del n
    # ── RESUMEN ──
    rs = wb.create_sheet("RESUMEN", 1)
    _titulo(
        rs,
        "PRE-AUDITORÍA SINAC — RESUMEN",
        f"{len(datos)} factura(s) en el consolidado · generado el {hoy}"
        " · todos los números son fórmulas sobre la hoja FACTURAS",
        5,
    )
    rs.column_dimensions["A"].width = 3
    _a_lo_ancho(rs)
    _encabezado(rs, 4, ["", "Indicador", "Facturas", "Valor", "Qué significa"], [3, 48, 16, 18, 60])
    desde = (
        f"DATE({ACUERDO_CON_FACTURACION.year},{ACUERDO_CON_FACTURACION.month},"
        f"{ACUERDO_CON_FACTURACION.day})"
    )
    # (indicador, facturas, valor, qué significa, ¿es un porcentaje?, ¿va con sangría?)
    kpis = [
        (
            "Facturas en el consolidado",
            f"=COUNTA({RES})",
            f"=SUM({VAL})",
            "Todo lo que ha pasado por pre-auditoría.",
        ),
        (
            "Listas para radicar",
            f'=COUNTIF({RES},"RADICAR")',
            f'=SUMIF({RES},"RADICAR",{VAL})',
            "Pasaron la revisión y siguen su camino.",
        ),
        (
            "Devueltas a facturación",
            f'=COUNTIF({RES},"DEVUELTA")',
            f'=SUMIF({RES},"DEVUELTA",{VAL})',
            "Se frenaron por un soporte incompleto o un dato que no cuadra.",
        ),
        (
            "Pendientes de auditar",
            f'=COUNTIF({RES},"PENDIENTE")',
            f'=SUMIF({RES},"PENDIENTE",{VAL})',
            "Todavía no tienen respuesta.",
        ),
        (
            "Tasa de devolución",
            "=IFERROR(C7/(C6+C7),0)",
            "",
            "De cada 100 facturas revisadas (listas para radicar o devueltas), cuántas se "
            "devolvieron. Las pendientes no cuentan: todavía no tienen respuesta.",
        ),
        (
            "Devueltas sin motivo escrito",
            f'=COUNTIF({CAU},"{SIN_TEXTO}")',
            f'=SUMIF({CAU},"{SIN_TEXTO}",{VAL})',
            "Si este número sube, son devoluciones que no se pueden sustentar ante la entidad.",
        ),
    ]
    for n, (et, c2, c3, nota) in enumerate(kpis):
        f = 5 + n
        _fila_del_resumen(rs, f, et, c2, c3, nota, porcentaje="Tasa" in et)
    f = 12
    _celda(rs, f, 2, "LOS PLAZOS Y LAS DEVOLUCIONES", negrita=True).font = Font(
        name=FUENTE, size=12, bold=True, color=AZUL
    )
    plazos = [
        (
            f"Vencidas para radicar (más de {PLAZO_DIAS_HABILES} días hábiles)",
            f'=COUNTIF({PLR},"VENCIDA")',
            f'=SUMIF({PLR},"VENCIDA",{VAL})',
            f"Siguen sin radicar y ya pasaron {PLAZO_DIAS_HABILES} días hábiles desde la fecha "
            "de la factura.",
            False,
        ),
        (
            "   de ellas, devueltas",
            f'=COUNTIFS({PLR},"VENCIDA",{RES},"DEVUELTA")',
            f'=SUMIFS({VAL},{PLR},"VENCIDA",{RES},"DEVUELTA")',
            "Están en Facturación y el plazo ya se cumplió.",
            False,
        ),
        (
            "   de ellas, pendientes de auditar",
            f'=COUNTIFS({PLR},"VENCIDA",{RES},"PENDIENTE")',
            f'=SUMIFS({VAL},{PLR},"VENCIDA",{RES},"PENDIENTE")',
            "Todavía no tienen respuesta de pre-auditoría.",
            False,
        ),
        (
            f"Llegaron tarde de Facturación (más de {PLAZO_DIAS_HABILES_FACTURACION} días hábiles)",
            f'=COUNTIF({PLF},"TARDÍA")',
            f'=SUMIF({PLF},"TARDÍA",{VAL})',
            f"Facturación tiene {PLAZO_DIAS_HABILES_FACTURACION} días hábiles desde la factura "
            "para enviarla a Pre-auditoría.",
            False,
        ),
        (
            f"Recibidas desde el {ACUERDO_CON_FACTURACION:%d-%m-%Y}",
            f'=COUNTIFS({REC},">="&{desde})',
            f'=SUMIFS({VAL},{REC},">="&{desde})',
            "Ese día se acordó con Facturación el plazo: lo de antes no lo tenía.",
            False,
        ),
        (
            "   de ellas, llegaron tarde",
            f'=COUNTIFS({PLF},"TARDÍA",{REC},">="&{desde})',
            f'=SUMIFS({VAL},{PLF},"TARDÍA",{REC},">="&{desde})',
            "Las tardías, contadas solo desde que rige el plazo.",
            False,
        ),
        (
            "   % que llegó tarde desde ese día",
            "=IFERROR(C18/C17,0)",
            "",
            "De cada 100 recibidas desde el acuerdo, cuántas llegaron tarde.",
            True,
        ),
        (
            "Devueltas al menos una vez",
            f'=COUNTIF({DEV},">0")',
            f'=SUMIF({DEV},">0",{VAL})',
            "Cuentan también las que hoy ya están radicadas: sale de la columna Devoluciones.",
            False,
        ),
        (
            "   % del consolidado",
            "=IFERROR(C20/C5,0)",
            "",
            "De cada 100 facturas del consolidado, cuántas se devolvieron alguna vez.",
            True,
        ),
    ]
    for n, (et, c2, c3, nota, porcentaje) in enumerate(plazos):
        _fila_del_resumen(rs, 13 + n, et, c2, c3, nota, porcentaje=porcentaje)
    f = 13 + len(plazos) + 1
    _celda(rs, f, 2, "LAS TRES CAUSAS QUE MÁS DEVUELVEN", negrita=True).font = Font(
        name=FUENTE, size=12, bold=True, color=AZUL
    )
    for n, causa in enumerate(causas[:3]):
        f += 1
        _celda(rs, f, 2, causa, negrita=True)
        _celda(rs, f, 3, f"='POR QUÉ SE DEVUELVEN'!B{5 + n}", fmt="#,##0", centro=True)
        _celda(rs, f, 4, f"='POR QUÉ SE DEVUELVEN'!D{5 + n}", fmt='"$"#,##0')
        _celda(rs, f, 5, ACCIONES.get(causa, ""), ajuste=True)
        rs.row_dimensions[f].height = 30
    base = f + 3
    for n, (etiqueta, formula) in enumerate(
        (
            ("Listas para radicar", f'=COUNTIF({RES},"RADICAR")'),
            ("Devueltas", f'=COUNTIF({RES},"DEVUELTA")'),
            ("Pendientes", f'=COUNTIF({RES},"PENDIENTE")'),
        )
    ):
        _celda(rs, base + n, 2, etiqueta)
        _celda(rs, base + n, 3, formula, fmt="#,##0")
    barras = BarChart()
    barras.type = "col"
    barras.title = "Resultado de las facturas"
    barras.legend = None
    # El eje arranca en 0: si arranca en otro número, las diferencias se ven más
    # grandes de lo que son.
    barras.y_axis.scaling.min = 0
    barras.height, barras.width = 9, 15
    barras.add_data(
        Reference(rs, min_col=3, min_row=base, max_row=base + 2), titles_from_data=False
    )
    barras.set_categories(Reference(rs, min_col=2, min_row=base, max_row=base + 2))
    rs.add_chart(barras, f"B{base + 4}")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_CONSOLIDADO_3}


#: Lo que `_consolidado_como_leer` le devuelve a `construir_consolidado_excel`.
_SALIDAS_DE_CONSOLIDADO_2 = ("c",)


def _consolidado_como_leer(
    *,
    datos,
    generado_por,
    hoy,
    wb,
    fila=_NO_EXISTE,
    fuerte=_NO_EXISTE,
    nombre=_NO_EXISTE,
) -> dict:
    """El consolidado de la pre-auditoría, 2 de 4: la hoja «CÓMO LEER».

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `construir_consolidado_excel`, con sus
    comentarios y en el mismo orden: las hojas, los bloques, los colores, los estados, los
    plazos, el nombre de la entidad, lo que no cuadra en los datos y lo que cambió el 09-12.

    Devuelve, con los mismos nombres, lo que `construir_consolidado_excel` lee después.
    """
    # Lo que no existía en `construir_consolidado_excel` tampoco existe aquí.
    if fila is _NO_EXISTE:
        del fila
    if fuerte is _NO_EXISTE:
        del fuerte
    if nombre is _NO_EXISTE:
        del nombre
    # ── CÓMO LEER ──
    cl = wb.create_sheet("CÓMO LEER", 0)
    _titulo(cl, "CÓMO LEER ESTE INFORME", "Cada hoja responde una pregunta.", 4)
    cl.column_dimensions["A"].width = 3
    cl.column_dimensions["B"].width = 33
    cl.column_dimensions["C"].width = 90
    _a_lo_ancho(cl)

    def seccion(fila: int, texto: str, color_letra: str = AZUL) -> None:
        _celda(cl, fila, 2, texto, negrita=True).font = Font(
            name=FUENTE, size=12, bold=True, color=color_letra
        )

    def renglon(fila: int, rotulo: str, texto: str, relleno: str = AZUL_CLARO, letra: str = AZUL):
        c = _celda(cl, fila, 2, rotulo, negrita=True, relleno=relleno, ajuste=True)
        c.font = Font(name=FUENTE, size=10.5, bold=True, color=letra)
        _celda(cl, fila, 3, texto, ajuste=True)
        cl.row_dimensions[fila].height = _alto_para(texto, 90, minimo=30)

    guia = [
        (
            "RESUMEN",
            "Los números gruesos: cuántas facturas, cuántas se radicaron, cuántas se "
            "devolvieron, los plazos y las que se devolvieron al menos una vez. La primera "
            "página para presentar.",
        ),
        (
            "POR QUÉ SE DEVUELVEN",
            "Las devoluciones agrupadas por causa, con cuántas facturas, cuánta "
            "plata y qué hacer en cada una.",
        ),
        (
            "DEVUELTAS AL DETALLE",
            "Solo las devueltas, con el texto completo de lo observado. Es la "
            "hoja que se le pasa a Facturación.",
        ),
        (
            "HISTORIAL DE DEVOLUCIONES",
            "Todas las devoluciones que ha tenido cada factura, aunque hoy ya esté radicada: "
            "una fila por devolución, con cuándo, quién la devolvió, el motivo y su concepto.",
        ),
        (
            "POR GESTOR",
            "Cuántas auditó cada gestor, cuántas radicó, cuántas devolvió, cuántas siguen "
            "pendientes y su tasa. El total cuadra con el RESUMEN.",
        ),
        (
            "POR ENTIDAD",
            "Lo mismo por aseguradora: quién nos frena más facturas y por cuánto. El total "
            "cuadra con el RESUMEN.",
        ),
        (
            "FACTURAS",
            "Una fila por factura con TODO, en los seis bloques de abajo. Arriba dice cuántas "
            "facturas y cuánta plata se ven con el filtro puesto.",
        ),
    ]
    seccion(4, "LAS HOJAS")
    fila = 4
    for hoja, desc in guia:
        fila += 1
        renglon(fila, hoja, desc)
    fila += 2
    seccion(fila, "LOS BLOQUES DE LA HOJA FACTURAS")
    for nombre, fuerte, _, desc in BLOQUES_FACTURAS:
        fila += 1
        renglon(fila, nombre, desc, relleno=fuerte, letra="FFFFFF")
    fila += 2
    seccion(fila, "LOS COLORES")
    for rotulo, relleno, desc in (
        ("RADICAR", VERDE, "En «Resultado»: pasó la revisión y sigue su camino."),
        ("DEVUELTA", ROJO, "En «Resultado»: se frenó y volvió a Facturación."),
        ("PENDIENTE", AMBAR, "En «Resultado»: todavía no tiene respuesta."),
        (
            "VENCIDA / TARDÍA",
            ROJO,
            "En los plazos: pasó el plazo para radicar, o Facturación la envió tarde.",
        ),
        (
            "Envío en otro oficio",
            AMBAR,
            "El número del envío ya venía en otro oficio: hay que mirar si es el mismo.",
        ),
        (
            "Otros motivos / Sin motivo",
            AMBAR,
            "En POR QUÉ SE DEVUELVEN: lo que no se pudo clasificar, y lo que se devolvió sin "
            "escribir el motivo.",
        ),
    ):
        fila += 1
        renglon(fila, rotulo, desc, relleno=relleno, letra="000000")
    fila += 2
    seccion(fila, "LOS ESTADOS DEL SISTEMA")
    for estado, palabras in ESTADO_EN_PALABRAS.items():
        fila += 1
        renglon(fila, estado, f"Quiere decir: {palabras}.")
    fila += 2
    seccion(fila, "LOS PLAZOS")
    for rotulo, desc in (
        (
            "VENCIDA (radicación)",
            f"Pasaron más de {PLAZO_DIAS_HABILES} días hábiles desde la factura y sigue sin "
            "radicar.",
        ),
        ("VIGENTE", "Todavía alcanza. Los días que lleva van en la columna de al lado."),
        ("YA RADICADA", "El plazo dejó de correr: la factura ya se radicó."),
        ("SIN FECHA DE FACTURA", "La fuente no trajo la fecha: no hay desde cuándo contar."),
        (
            "A TIEMPO / TARDÍA",
            "Si Facturación la envió dentro de sus "
            f"{PLAZO_DIAS_HABILES_FACTURACION} días hábiles o después. Si todavía no llega, "
            "dice VIGENTE o VENCIDA. El plazo se acordó con Facturación el "
            f"{ACUERDO_CON_FACTURACION:%d-%m-%Y}.",
        ),
    ):
        fila += 1
        renglon(fila, rotulo, desc)
    fila += 2
    seccion(fila, "EL NOMBRE DE LA ENTIDAD")
    fila += 1
    renglon(
        fila,
        "Entidad",
        "Es la razón social sin la forma legal (S.A., S.A.S., LTDA). El motor no adivina "
        "nombres cortos: la razón social completa y el NIT van al lado, en el mismo bloque.",
    )
    fila += 2
    seccion(fila, "LO QUE NO CUADRA EN LOS DATOS", "9C0006")
    avisos = lo_que_no_cuadra(datos) or [
        "Nada de lo que el motor revisa: todas tienen gestor y entidad, y ningún NIT aparece "
        "con dos nombres."
    ]
    for aviso in avisos:
        fila += 1
        renglon(fila, "Se avisa, no se corrige", aviso, relleno=AMBAR, letra="9C0006")
    fila += 2
    seccion(fila, "QUÉ CAMBIÓ EL 09-12-2026")
    for rotulo, desc in (
        (
            "FACTURAS",
            "Las columnas van en seis bloques. «Lo que escribió el gestor» y «Observaciones» "
            "son una sola columna (si dicen cosas distintas, van las dos). Los plazos traen el "
            "estado y los días en columnas aparte. Se agregó el nombre corto de la entidad.",
        ),
        (
            "RESUMEN",
            "Trae los plazos y las devueltas al menos una vez. La tasa de devolución cuenta "
            "solo las revisadas: antes contaba también las pendientes. El gráfico es de "
            "barras.",
        ),
        (
            "POR GESTOR y POR ENTIDAD",
            "Traen las pendientes y la fila de total. POR ENTIDAD trae todas las entidades: "
            "antes decía «las 25 con más facturas» aunque fueran menos.",
        ),
        ("DEVUELTAS AL DETALLE", "Cada fila tiene el alto de su texto."),
    ):
        fila += 1
        renglon(fila, rotulo, desc)
    fila += 2
    _celda(cl, fila, 2, "OJO", negrita=True).font = Font(
        name=FUENTE, size=10, bold=True, color="9C0006"
    )
    _celda(
        cl,
        fila,
        3,
        "La causa de devolución se deduce del texto que escribió el gestor. Lo que no se puede "
        "clasificar queda como «Otros motivos», y lo que se devolvió sin escribir nada, como «Sin "
        "motivo escrito»: esas dos filas son en sí mismas un hallazgo.",
        ajuste=True,
    )
    cl.row_dimensions[fila].height = 46
    fila += 2
    _celda(cl, fila, 2, "Generado", negrita=True)
    _celda(cl, fila, 3, f"{hoy}" + (f" · por {generado_por}" if generado_por else ""))
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_CONSOLIDADO_2}


#: Lo que `_consolidado_la_hoja_facturas` le devuelve a `construir_consolidado_excel`.
_SALIDAS_DE_CONSOLIDADO_1 = (
    "c",
    "color",
    "fin",
    "d",
    "f",
    "fila",
    "fuerte",
    "j",
    "n",
    "nombre",
    "titulo",
    "v",
    "variante",
)


def _consolidado_la_hoja_facturas(
    *,
    datos,
    wb,
    d=_NO_EXISTE,
) -> dict:
    """El consolidado de la pre-auditoría, 1 de 4: la hoja FACTURAS, de la que salen las fórmulas.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `construir_consolidado_excel`, con sus
    comentarios y en el mismo orden: el título, lo que se ve con el filtro puesto, los bloques
    con su color, los encabezados y un renglón por factura.

    Devuelve, con los mismos nombres, lo que `construir_consolidado_excel` lee después.
    """
    # Lo que no existía en `construir_consolidado_excel` tampoco existe aquí.
    if d is _NO_EXISTE:
        del d
    # ── FACTURAS: la hoja base, de la que salen todas las fórmulas ──
    fa = wb.active
    fa.title = "FACTURAS"
    ncols = len(COLUMNAS_FACTURAS)
    _titulo(
        fa,
        "PRE-AUDITORÍA SINAC — UNA FILA POR FACTURA",
        "Todo lo que se sabe de cada factura, en seis bloques de colores: la hoja CÓMO LEER "
        "dice qué trae cada uno. La factura, la entidad y el valor quedan fijos a la "
        "izquierda. Use los filtros del encabezado para buscar por entidad, gestor, causa, "
        "resultado o plazo.",
        ncols,
        sub_desde=4,
    )
    ult = 4 + len(datos)
    fin = max(ult, 5)
    # Lo que se ve con el filtro puesto: SUBTOTAL no cuenta las filas ocultas.
    c = fa.cell(2, 1, "Con el filtro puesto se ven")
    c.font = Font(name=FUENTE, size=9.5, bold=True, color=AZUL)
    c.alignment = Alignment(vertical="center", wrap_text=True)
    c = fa.cell(2, 2, f"=SUBTOTAL(103,{_letra('Factura')}5:{_letra('Factura')}{fin})")
    c.number_format = '#,##0" facturas"'
    c.font = Font(name=FUENTE, size=11, bold=True, color=AZUL)
    c.alignment = Alignment(horizontal="center", vertical="center")
    c = fa.cell(2, 3, f"=SUBTOTAL(109,{_letra('Valor')}5:{_letra('Valor')}{fin})")
    c.number_format = '"$"#,##0'
    c.font = Font(name=FUENTE, size=11, bold=True, color=AZUL)
    c.alignment = Alignment(horizontal="right", vertical="center")
    # Fila 3: el nombre de cada bloque, con su color. Fila 4: los títulos.
    for b, (nombre, fuerte, _, _) in enumerate(BLOQUES_FACTURAS):
        suyas = [i for i, (_, _, bb) in enumerate(COLUMNAS_FACTURAS, 1) if bb == b]
        if len(suyas) > 1:
            fa.merge_cells(start_row=3, start_column=suyas[0], end_row=3, end_column=suyas[-1])
        c = fa.cell(3, suyas[0], nombre)
        c.font = Font(name=FUENTE, size=10, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=fuerte)
        c.alignment = Alignment(horizontal="center", vertical="center")
    fa.row_dimensions[3].height = 20
    for i, (titulo, ancho, b) in enumerate(COLUMNAS_FACTURAS, 1):
        _, fuerte, claro, _ = BLOQUES_FACTURAS[b]
        c = fa.cell(4, i, titulo)
        c.font = Font(name=FUENTE, size=10, bold=True, color=fuerte)
        c.fill = PatternFill("solid", fgColor=claro)
        c.border = Border(bottom=Side(style="medium", color=fuerte))
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        fa.column_dimensions[get_column_letter(i)].width = ancho
    fa.row_dimensions[4].height = 44
    color = {"DEVUELTA": ROJO, "RADICAR": VERDE, "PENDIENTE": AMBAR}
    moldes: dict = {}
    for n, d in enumerate(datos):
        f = 5 + n
        fila = {
            "Factura": d["factura"],
            "Entidad": d["entidad_corta"],
            "Valor": d["valor"],
            "Razón social": d["entidad"],
            "NIT": d["nit"],
            "Fecha factura": d["f_factura"],
            "Correo F.E.": d["correo_fe"],
            "Resultado": d["resultado"],
            "Estado": d["estado"],
            "Por qué se devolvió (causa)": d["causa"],
            "Ronda": d["ronda"],
            "Subsanaciones": d["subsanaciones"],
            "Devoluciones": d["devoluciones"],
            "Envío": d["envio"],
            "Oficio": d["oficio"],
            "Recibido": d["f_recibido"],
            "El envío ya venía en otro oficio": d["envio_en_otros_oficios"],
            "Escribió el envío": d["escribio"],
            "Fecha en que se escribió": d["f_escribio"],
            "Auditó": d["audito"],
            "Oficio de devolución": d["oficio_devolucion"],
            PLAZO_RAD: estado_del_plazo(d["plazo_texto"]),
            "Días hábiles desde la factura": "" if d["plazo_dias"] is None else d["plazo_dias"],
            PLAZO_FAC: estado_del_plazo(d["envio_fact_texto"]),
            "Días hábiles que tardó Facturación en enviarla": (
                "" if d["envio_fact_dias"] is None else d["envio_fact_dias"]
            ),
            "Meses desde el egreso (RIPS)": (
                d["meses_egreso"] if d["meses_egreso"] is not None else d["meses_egreso_nota"]
            ),
            OBSERVACION: una_sola_observacion(d["observado"], d["observaciones"]),
            "Motivos de las devoluciones que tuvo": devoluciones_en_texto(d["historial_dev"]),
            "Concepto (causa) de esas devoluciones": conceptos_en_texto(d["historial_dev"]),
        }
        for j, (titulo, _, _) in enumerate(COLUMNAS_FACTURAS, 1):
            v = fila[titulo]
            c = fa.cell(f, j, v)
            en_rojo = v in _PLAZO_EN_ROJO.get(titulo, ())

            def como(c, titulo=titulo, v=v, en_rojo=en_rojo):
                c.font = Font(name=FUENTE, size=9, bold=(titulo == "Resultado" or en_rojo))
                c.alignment = Alignment(
                    vertical="top",
                    wrap_text=titulo in _AJUSTE,
                    horizontal="center" if titulo in _CENTRO else None,
                )
                if titulo in _MONEDA:
                    c.number_format = '"$"#,##0'
                if titulo in _FECHAS:
                    c.number_format = "DD/MM/YYYY"
                if titulo == "Resultado":
                    c.fill = PatternFill("solid", fgColor=color.get(v, GRIS))
                if en_rojo:
                    c.fill = PatternFill("solid", fgColor=ROJO)
                if titulo == "El envío ya venía en otro oficio" and v:
                    c.fill = PatternFill("solid", fgColor=AMBAR)

            # De qué depende el formato además de la columna: el color del
            # resultado, si el plazo va en rojo, si la celda trae algo. Y si el
            # valor es una fecha, porque a esas la librería les pone su formato
            # al escribirlas.
            if titulo == "Resultado":
                variante = color.get(v, GRIS)
            elif titulo in _PLAZO_EN_ROJO:
                variante = en_rojo
            elif titulo == "El envío ya venía en otro oficio":
                variante = bool(v)
            else:
                variante = None
            _vestir(c, moldes, (titulo, variante, isinstance(v, (datetime, date))), como)
        fa.row_dimensions[f].height = 28
    fa.freeze_panes = "D5"
    if datos:
        fa.auto_filter.ref = f"A4:{get_column_letter(ncols)}{ult}"
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_CONSOLIDADO_1}


def construir_consolidado_excel(db: Session, generado_por: str = "") -> bytes:
    datos = _reunir(db)
    corto: dict[str, str] = {}
    for d in datos:
        if d["entidad"] not in corto:
            corto[d["entidad"]] = nombre_corto_de_la_entidad(d["entidad"])
        d["entidad_corta"] = corto[d["entidad"]]
    hoy = datetime.now(TZ_BOGOTA).strftime("%d/%m/%Y %H:%M")
    wb = Workbook()

    # Fase 2b: movido tal cual a `_consolidado_la_hoja_facturas`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _consolidado_1 = _consolidado_la_hoja_facturas(
        datos=datos,
        wb=wb,
        d=locals().get("d", _NO_EXISTE),
    )
    c = _consolidado_1["c"]
    color = _consolidado_1["color"]
    fin = _consolidado_1["fin"]
    if _consolidado_1["d"] is not _NO_EXISTE:
        d = _consolidado_1["d"]
    if _consolidado_1["f"] is not _NO_EXISTE:
        f = _consolidado_1["f"]
    if _consolidado_1["fila"] is not _NO_EXISTE:
        fila = _consolidado_1["fila"]
    if _consolidado_1["fuerte"] is not _NO_EXISTE:
        fuerte = _consolidado_1["fuerte"]
    if _consolidado_1["j"] is not _NO_EXISTE:
        j = _consolidado_1["j"]
    if _consolidado_1["n"] is not _NO_EXISTE:
        n = _consolidado_1["n"]
    if _consolidado_1["nombre"] is not _NO_EXISTE:
        nombre = _consolidado_1["nombre"]
    if _consolidado_1["titulo"] is not _NO_EXISTE:
        titulo = _consolidado_1["titulo"]
    if _consolidado_1["v"] is not _NO_EXISTE:
        v = _consolidado_1["v"]
    if _consolidado_1["variante"] is not _NO_EXISTE:
        variante = _consolidado_1["variante"]

    def rango(titulo: str) -> str:
        letra = _letra(titulo)
        return f"FACTURAS!${letra}$5:${letra}${fin}"

    RES = rango("Resultado")
    CAU = rango("Por qué se devolvió (causa)")
    VAL = rango("Valor")
    ENT = rango("Entidad")
    AUD = rango("Auditó")
    DEV = rango("Devoluciones")
    PLR = rango(PLAZO_RAD)
    PLF = rango(PLAZO_FAC)
    REC = rango("Recibido")

    devueltas = [d for d in datos if d["resultado"] == "DEVUELTA"]
    causas = [c for c, _ in Counter(d["causa"] for d in devueltas).most_common()]
    gestores = sorted({d["audito"] for d in datos if d["audito"]})
    entidades = [
        e for e, _ in Counter(d["entidad_corta"] for d in datos if d["entidad"]).most_common()
    ]

    # Fase 2b: movido tal cual a `_consolidado_como_leer`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _consolidado_2 = _consolidado_como_leer(
        datos=datos,
        generado_por=generado_por,
        hoy=hoy,
        wb=wb,
        fila=locals().get("fila", _NO_EXISTE),
        fuerte=locals().get("fuerte", _NO_EXISTE),
        nombre=locals().get("nombre", _NO_EXISTE),
    )
    if _consolidado_2["c"] is not _NO_EXISTE:
        c = _consolidado_2["c"]

    # Fase 2b: movido tal cual a `_consolidado_el_resumen`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _consolidado_3 = _consolidado_el_resumen(
        CAU=CAU,
        DEV=DEV,
        PLF=PLF,
        PLR=PLR,
        REC=REC,
        RES=RES,
        VAL=VAL,
        causas=causas,
        datos=datos,
        hoy=hoy,
        wb=wb,
        f=locals().get("f", _NO_EXISTE),
        n=locals().get("n", _NO_EXISTE),
    )
    f = _consolidado_3["f"]
    if _consolidado_3["causa"] is not _NO_EXISTE:
        causa = _consolidado_3["causa"]
    if _consolidado_3["n"] is not _NO_EXISTE:
        n = _consolidado_3["n"]

    # Fase 2b: movido tal cual a `_consolidado_las_devoluciones_por_gestor_y_entidad`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _consolidado_4 = _consolidado_las_devoluciones_por_gestor_y_entidad(
        AUD=AUD,
        CAU=CAU,
        ENT=ENT,
        RES=RES,
        VAL=VAL,
        c=c,
        causas=causas,
        color=color,
        datos=datos,
        devueltas=devueltas,
        entidades=entidades,
        f=f,
        gestores=gestores,
        wb=wb,
        causa=locals().get("causa", _NO_EXISTE),
        d=locals().get("d", _NO_EXISTE),
        j=locals().get("j", _NO_EXISTE),
        n=locals().get("n", _NO_EXISTE),
        v=locals().get("v", _NO_EXISTE),
        variante=locals().get("variante", _NO_EXISTE),
    )

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _fila_del_resumen(rs, f, et, c2, c3, nota, *, porcentaje: bool) -> None:
    """Un renglón del RESUMEN: el indicador, las facturas, el valor y qué significa."""
    _celda(rs, f, 2, et, negrita=not et.startswith(" "))
    c = _celda(
        rs, f, 3, c2, negrita=True, centro=True, relleno=GRIS, fmt="0.0%" if porcentaje else "#,##0"
    )
    c.font = Font(name=FUENTE, size=11, bold=True)
    if c3:
        _celda(rs, f, 4, c3, fmt='"$"#,##0', relleno=GRIS).alignment = Alignment(
            horizontal="right", vertical="center"
        )
    _celda(rs, f, 5, nota, ajuste=True)
    rs.row_dimensions[f].height = 30


def _por_grupo(ws, quien, cuantas, filas, rango_quien, RES, VAL, ancho) -> None:
    """POR GESTOR y POR ENTIDAD: las mismas columnas, con pendientes y total.

    `filas` es [(nombre, criterio)]: el criterio None busca el nombre de la fila;
    '""' busca las celdas vacías («sin gestor», «sin entidad»), para que el total
    cuadre con el RESUMEN."""
    _a_lo_ancho(ws)
    _encabezado(
        ws,
        4,
        [
            quien,
            cuantas,
            "Listas para radicar",
            "Devueltas",
            "Pendientes",
            "% devolución (de las revisadas)",
            "Valor",
        ],
        [ancho, 14, 16, 13, 13, 16, 18],
    )
    for n, (nombre, criterio) in enumerate(filas):
        f = 5 + n
        crit = criterio or f"$A{f}"
        _celda(ws, f, 1, nombre, ajuste=True, relleno=AMBAR if criterio else None)
        _celda(ws, f, 2, f"=COUNTIF({rango_quien},{crit})", fmt="#,##0", centro=True)
        for col, resultado in ((3, "RADICAR"), (4, "DEVUELTA"), (5, "PENDIENTE")):
            _celda(
                ws,
                f,
                col,
                f'=COUNTIFS({rango_quien},{crit},{RES},"{resultado}")',
                fmt="#,##0",
                centro=True,
            )
        _celda(ws, f, 6, f"=IFERROR(D{f}/(C{f}+D{f}),0)", fmt="0.0%", centro=True)
        _celda(ws, f, 7, f"=SUMIF({rango_quien},{crit},{VAL})", fmt='"$"#,##0')
    t = 5 + len(filas)
    _celda(ws, t, 1, "TOTAL", negrita=True, relleno=AZUL_CLARO)
    for col in (2, 3, 4, 5, 7):
        letra = get_column_letter(col)
        _celda(
            ws,
            t,
            col,
            f"=SUM({letra}5:{letra}{t - 1})" if filas else 0,
            negrita=True,
            centro=col != 7,
            fmt='"$"#,##0' if col == 7 else "#,##0",
            relleno=AZUL_CLARO,
        )
    _celda(
        ws,
        t,
        6,
        f"=IFERROR(D{t}/(C{t}+D{t}),0)",
        negrita=True,
        fmt="0.0%",
        centro=True,
        relleno=AZUL_CLARO,
    )
    if filas:
        g = BarChart()
        g.type = "col"
        g.grouping = "stacked"
        g.overlap = 100
        g.title = f"Listas para radicar, devueltas y pendientes, por {quien.lower()}"
        g.y_axis.scaling.min = 0
        g.height, g.width = 10, 22
        g.add_data(
            Reference(ws, min_col=3, max_col=5, min_row=4, max_row=t - 1), titles_from_data=True
        )
        g.set_categories(Reference(ws, min_col=1, min_row=5, max_row=t - 1))
        ws.add_chart(g, f"A{t + 3}")
