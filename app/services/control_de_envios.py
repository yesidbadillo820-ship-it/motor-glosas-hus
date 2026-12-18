"""Un solo Excel con lo que se envió a las entidades: qué, cómo, cuándo y la evidencia.

Es la segunda pieza que pidió Yesid el 01-12-2026 («dale, arranque con la 1 y la 2»):
«Un solo Excel de control de envíos, con entidad, factura, valor, GI, canal, fecha,
número de radicado y dónde está la evidencia». Los datos ya estaban en el motor,
repartidos: cada «Marcar radicada», el libro de radicación de los robots y los envíos
del robot de «Subir Excel». Aquí se juntan. Nada se inventa: lo que no está escrito
sale vacío.

DE DÓNDE SALE CADA RENGLÓN
1. Cada glosa radicada ante la entidad, en el estado de trabajo RADICADA_EN_EPS
   (`radicacion_eps.esta_radicada_ante_la_entidad`). De su radicación salen el
   número (`numero_radicado`), la fecha (`radicado_en`), quién (`radicado_por`) y la
   observación (`radicado_observacion`). Las duplicadas ocultas no salen, como en la
   Bandeja.
   - EL CANAL. Cada camino del motor empieza la observación con su frase
     (`FRASES_DEL_MOTOR`): el correo, el FTP de Salud Total y el robot desde la
     ventana. Si un robot del libro de radicación la confirmó (`RadicacionEpsRecord`
     RADICADA), es el robot de ese portal. Si no es ninguna, la marcó una persona con
     «Marcar radicada».
   - EL GI. El primer GI o GR del número o de la observación, escrito como lo valida la
     carpeta del GI (`carpeta_del_gi.consecutivo_valido`). Los caminos del motor ponen
     el GI como número de radicado, y «Marcar radicada» lo agrega a la observación al
     armar la carpeta.
   - EL RADICADO DE LA ENTIDAD. El que dio el portal al robot. Si no hubo robot, el
     número de la radicación cuando no es un GI.
2. Cada factura que el robot de su portal envió desde «Subir Excel» (MUTUAL SER,
   `EnvioFacturaRecord`, ENVIADA o ENVIADA_PARCIALMENTE). Ese robot no marca las
   glosas; por eso va aparte. Si alguna glosa de esa factura ya salió en la parte 1,
   no se repite.

LA EVIDENCIA. La carpeta del GI (`carpeta_del_gi.raiz_de_las_carpetas`), con el
`<GI>.pdf`, el comprobante del portal y la copia del aviso que guarda el motor. Al
armar el Excel, el motor mira en el disco si cada archivo está.

LO QUE NO TRAE. Lo que se envió por fuera del motor y nadie marcó radicado, las
devoluciones y el nombre del paciente.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Iterable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session, load_only

from app.core.tz import TZ_BOGOTA, a_utc, ahora_utc
from app.models.db import RAD_RADICADA, EnvioFacturaRecord, GlosaRecord, RadicacionEpsRecord
from app.services import envios_factura
from app.services.radicacion_eps import ESTADO_GLOSA_RADICADA

#: La frase con que cada camino del motor empieza la observación de la radicación,
#: el canal que se escribe en el Excel, su familia y el archivo de donde sale. Si
#: alguien cambia la frase en su archivo, la prueba
#: `test_cada_frase_sigue_en_su_archivo` falla y dice cuál.
FRASES_DEL_MOTOR: tuple[tuple[str, str, str, str], ...] = (
    (
        "Enviado por el motor desde ",
        "Correo, desde el motor",
        "correo",
        "app/services/envio_de_la_respuesta.py",
    ),
    (
        "Subido por el motor a Salud Total",
        "FTP de Salud Total, desde el motor",
        "ftp",
        "app/services/salud_total_ftps.py",
    ),
    (
        "Radicada por el robot en ",
        "Robot del portal, desde «Marcar radicada»",
        "robot",
        "app/services/robot_desde_la_ventana.py",
    ),
    (
        "Quedó radicada en ",
        "Robot del portal; lo confirmó una persona",
        "robot",
        "app/services/robot_desde_la_ventana.py",
    ),
)
A_MANO = "A mano, con «Marcar radicada»"
ROBOT_DE_SUBIR_EXCEL = "Robot del portal, desde «Subir Excel»"

#: Las familias del canal, en el orden de la hoja POR ENTIDAD.
FAMILIAS: tuple[tuple[str, str], ...] = (
    ("correo", "CORREO"),
    ("ftp", "FTP"),
    ("robot", "ROBOT"),
    ("a_mano", "A MANO"),
)

#: Un GI o un GR dentro de un texto, aunque venga con espacios o en minúsculas.
_GI_EN_EL_TEXTO = re.compile(r"\b(?:GI|GR)[\s_–—-]+\d{1,3}[\s_–—-]+\d{3,6}[\s_–—-]+20\d{2}\b", re.I)

#: Los encabezados de la hoja ENVIOS, con su ancho.
COLUMNAS: tuple[tuple[str, int], ...] = (
    ("FECHA", 12),
    ("ENTIDAD", 34),
    ("FACTURA", 16),
    ("GLOSA N.°", 10),
    ("CONSECUTIVO DGH", 13),
    ("CÓDIGO", 10),
    ("VALOR GLOSADO", 15),
    ("VALOR ACEPTADO", 15),
    ("GI", 18),
    ("CANAL", 34),
    ("RADICADO DE LA ENTIDAD", 20),
    ("QUIÉN", 28),
    ("EVIDENCIA", 60),
    ("¿ESTÁ EN EL DISCO?", 18),
    ("OBSERVACIÓN", 70),
    ("DE DÓNDE SALE", 30),
)


class FechasAlReves(ValueError):
    """«desde» es después de «hasta»."""


@dataclass
class Envio:
    fecha: Optional[date]
    entidad: str
    factura: str
    glosa: Optional[int]
    consecutivo: str
    codigo: str
    valor_glosado: float
    valor_aceptado: float
    gi: str
    canal: str
    familia: str
    radicado_de_la_entidad: str
    quien: str
    evidencia: list[str] = field(default_factory=list)
    faltan: list[str] = field(default_factory=list)
    observacion: str = ""
    fuente: str = ""

    def esta_en_el_disco(self) -> str:
        if not self.evidencia:
            return "—"
        if not self.faltan:
            return "SÍ"
        return "NO: " + ", ".join(Path(f.replace("\\", "/")).name for f in self.faltan)


@dataclass
class Control:
    envios: list[Envio]
    desde: Optional[date] = None
    hasta: Optional[date] = None
    entidad: str = ""
    facturas: Optional[int] = None  # cuántas facturas pidió el filtro, si hubo
    sin_fecha_fuera: int = 0  # radicadas sin fecha que el filtro de fechas dejó fuera
    raiz: str = ""


def gi_del_texto(*textos: Any) -> str:
    """El primer GI o GR de los textos, escrito como lo valida la carpeta del GI.
    Vacío si ninguno trae uno que pase."""
    from app.services.carpeta_del_gi import DatoMalo, consecutivo_valido

    for texto in textos:
        for m in _GI_EN_EL_TEXTO.finditer(str(texto or "")):
            try:
                return consecutivo_valido(m.group(0))
            except (
                DatoMalo
            ):  # adorno: lo que parece un GI y no valida no es un GI; se mira el siguiente
                continue
    return ""


def canal_de(observacion: Any, robot: Optional[RadicacionEpsRecord]) -> tuple[str, str]:
    """(canal, familia) de una radicación. Ver el encabezado."""
    texto = str(observacion or "").strip()
    for frase, canal, familia, _archivo in FRASES_DEL_MOTOR:
        if texto.startswith(frase):
            return canal, familia
    if robot is not None:
        from app.services.radicacion_asistente import NOMBRE_DEL_PORTAL

        portal = NOMBRE_DEL_PORTAL.get(robot.portal or "", robot.portal or "")
        return (f"Robot del portal ({portal})" if portal else "Robot del portal"), "robot"
    return A_MANO, "a_mano"


def _fecha_en_bogota(d: Optional[datetime]) -> Optional[date]:
    return a_utc(d).astimezone(TZ_BOGOTA).date() if d else None


def _faltan(rutas: Iterable[str], vistos: dict[str, bool]) -> list[str]:
    """Las rutas que no están en el disco. `vistos` recuerda lo ya mirado en este
    Excel: varias facturas del mismo GI comparten el PDF, y se mira una vez."""
    faltan = []
    for r in rutas:
        if r not in vistos:
            vistos[r] = Path(r).is_file()
        if not vistos[r]:
            faltan.append(r)
    return faltan


def _en_rango(fecha: Optional[date], desde: Optional[date], hasta: Optional[date]) -> bool:
    if fecha is None:
        return desde is None and hasta is None
    return (desde is None or fecha >= desde) and (hasta is None or fecha <= hasta)


def _robots(db: Session, ids: list[int]) -> dict[int, RadicacionEpsRecord]:
    """La última radicación confirmada de cada glosa en el libro de los robots."""
    robots: dict[int, RadicacionEpsRecord] = {}
    for i in range(0, len(ids), 500):
        for fila in (
            db.query(RadicacionEpsRecord)
            .filter(
                RadicacionEpsRecord.glosa_id.in_(ids[i : i + 500]),
                RadicacionEpsRecord.estado == RAD_RADICADA,
            )
            .order_by(RadicacionEpsRecord.id.asc())
        ):
            robots[fila.glosa_id] = fila
    return robots


def _de_las_glosas(
    db: Session,
    *,
    desde: Optional[date],
    hasta: Optional[date],
    entidad: str,
    facturas: Optional[set[str]],
    raiz: Path,
    vistos: dict[str, bool],
) -> tuple[list[Envio], int]:
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services.bandeja_glosas import _de_la_entidad, _entidad

    query = (
        db.query(GlosaRecord)
        .options(
            load_only(
                GlosaRecord.id,
                GlosaRecord.eps,
                GlosaRecord.tercero_nombre,
                GlosaRecord.eps_codigo,
                GlosaRecord.factura,
                GlosaRecord.consecutivo_dgh,
                GlosaRecord.codigo_glosa,
                GlosaRecord.valor_objetado,
                GlosaRecord.valor_aceptado,
                GlosaRecord.numero_radicado,
                GlosaRecord.radicado_en,
                GlosaRecord.radicado_por,
                GlosaRecord.radicado_observacion,
            )
        )
        .filter(
            func.upper(func.trim(GlosaRecord.workflow_state)) == ESTADO_GLOSA_RADICADA,
            _NO_OCULTA_POR_DUPLICADA,
        )
    )
    glosas = _de_la_entidad(query, entidad).order_by(GlosaRecord.id.asc()).all()
    if facturas is not None:
        glosas = [g for g in glosas if envios_factura.factura_canonica(g.factura or "") in facturas]
    robots = _robots(db, [g.id for g in glosas])
    nombres: dict[tuple, str] = {}
    salida: list[Envio] = []
    sin_fecha_fuera = 0
    # 18-12-2026 (HUS0000576726): la ficha que quedó radicada junto con otra de la misma
    # glosa (`fichas_de_la_misma_glosa`) es el mismo envío. Si la otra sale en la lista, no
    # se repite; si no, sale con el canal y el GI de la radicación de la otra.
    from app.services.fichas_de_la_misma_glosa import con_cual

    listadas = {g.id for g in glosas}
    for g in glosas:
        junto = con_cual(g.radicado_observacion)
        if junto is not None and junto[0] in listadas:
            continue
        observacion_del_envio = junto[1] if junto is not None else g.radicado_observacion
        robot = robots.get(g.id)
        fecha = _fecha_en_bogota(g.radicado_en or (robot.radicado_en if robot else None))
        if not _en_rango(fecha, desde, hasta):
            if fecha is None:
                sin_fecha_fuera += 1
            continue
        llave = (g.eps, g.tercero_nombre, g.eps_codigo)
        if llave not in nombres:
            nombres[llave] = _entidad(g)
        canal, familia = canal_de(observacion_del_envio, robot)
        gi = gi_del_texto(g.numero_radicado, observacion_del_envio)
        numero = (g.numero_radicado or "").strip()
        if robot is not None and (robot.radicado_numero or "").strip():
            radicado = robot.radicado_numero.strip()
        else:
            radicado = "" if gi_del_texto(numero) else numero
        evidencia = [str(raiz / gi / f"{gi}.pdf")] if gi else []
        if robot is not None and robot.comprobante_ruta:
            evidencia.append(robot.comprobante_ruta)
        quien = (g.radicado_por or "").strip()
        if not quien and robot is not None:
            quien = (robot.verificado_por or robot.actor or "").strip()
        salida.append(
            Envio(
                fecha=fecha,
                entidad=nombres[llave] or (g.eps or ""),
                factura=g.factura or "",
                glosa=g.id,
                consecutivo=g.consecutivo_dgh or "",
                codigo=g.codigo_glosa or "",
                valor_glosado=float(g.valor_objetado or 0),
                valor_aceptado=float(g.valor_aceptado or 0),
                gi=gi,
                canal=canal,
                familia=familia,
                radicado_de_la_entidad=radicado,
                quien=quien,
                evidencia=evidencia,
                faltan=_faltan(evidencia, vistos),
                observacion=(g.radicado_observacion or "").strip(),
                fuente=f"Glosa #{g.id}"
                + (f" y libro de radicación #{robot.id}" if robot is not None else ""),
            )
        )
    return salida, sin_fecha_fuera


def _del_robot_de_subir_excel(
    db: Session,
    *,
    desde: Optional[date],
    hasta: Optional[date],
    entidad: str,
    facturas: Optional[set[str]],
    ya_salieron: set[str],
    vistos: dict[str, bool],
) -> tuple[list[Envio], int]:
    salida: list[Envio] = []
    sin_fecha_fuera = 0
    buscada = entidad.strip().upper()
    for fila in (
        db.query(EnvioFacturaRecord)
        .filter(EnvioFacturaRecord.estado.in_(envios_factura.ENVIADAS))
        .order_by(EnvioFacturaRecord.id.asc())
    ):
        canonica = envios_factura.factura_canonica(fila.factura or "")
        if canonica in ya_salieron:
            continue
        if facturas is not None and canonica not in facturas:
            continue
        if buscada and buscada not in (fila.entidad or "").upper():
            continue
        fecha = _fecha_en_bogota(fila.enviada_en)
        if not _en_rango(fecha, desde, hasta):
            if fecha is None:
                sin_fecha_fuera += 1
            continue
        try:
            del_pc = [str(e) for e in json.loads(fila.evidencia_json or "[]") if e]
        except ValueError:
            del_pc = []
        evidencia = ([fila.evidencia_archivo] if fila.evidencia_archivo else []) + del_pc
        partes = fila.estado == "ENVIADA_PARCIALMENTE"
        salida.append(
            Envio(
                fecha=fecha,
                entidad=fila.entidad or "",
                factura=fila.factura or "",
                glosa=None,
                consecutivo="",
                codigo="",
                valor_glosado=float(fila.valor or 0),
                valor_aceptado=0.0,
                gi="",
                canal=ROBOT_DE_SUBIR_EXCEL + (" (enviada a medias)" if partes else ""),
                familia="robot",
                radicado_de_la_entidad="",
                quien=f"Lo autorizó {fila.autorizado_por}" if fila.autorizado_por else "",
                evidencia=evidencia,
                # Las rutas del PC solo se pueden mirar en el PC: el motor mira la copia
                # que guardó él (la primera).
                faltan=_faltan(evidencia[:1], vistos),
                observacion=(fila.explicacion or "").strip(),
                fuente=f"Envío de factura #{fila.id} («Subir Excel»)",
            )
        )
    return salida, sin_fecha_fuera


def armar(
    db: Session,
    *,
    desde: Optional[date] = None,
    hasta: Optional[date] = None,
    entidad: str = "",
    facturas: Optional[Iterable[str]] = None,
    raiz: Optional[Path] = None,
) -> Control:
    """Todo lo enviado con esos filtros, del más nuevo al más viejo. `facturas`: solo
    esas (las de un libro de «Subir Excel»). Con fechas al revés: `FechasAlReves`."""
    if desde and hasta and desde > hasta:
        raise FechasAlReves(
            f"La fecha «desde» ({desde:%d/%m/%Y}) es después de «hasta» ({hasta:%d/%m/%Y})."
        )
    if raiz is None:
        from app.services.carpeta_del_gi import raiz_de_las_carpetas

        raiz = raiz_de_las_carpetas()
    canonicas = (
        {envios_factura.factura_canonica(f) for f in facturas if f}
        if facturas is not None
        else None
    )
    vistos: dict[str, bool] = {}
    de_glosas, fuera_1 = _de_las_glosas(
        db, desde=desde, hasta=hasta, entidad=entidad, facturas=canonicas, raiz=raiz, vistos=vistos
    )
    ya = {envios_factura.factura_canonica(e.factura) for e in de_glosas}
    del_robot, fuera_2 = _del_robot_de_subir_excel(
        db,
        desde=desde,
        hasta=hasta,
        entidad=entidad,
        facturas=canonicas,
        ya_salieron=ya,
        vistos=vistos,
    )
    envios = de_glosas + del_robot
    envios.sort(
        key=lambda e: (
            e.fecha is None,
            -(e.fecha.toordinal() if e.fecha else 0),
            e.entidad,
            e.factura,
        )
    )
    return Control(
        envios=envios,
        desde=desde,
        hasta=hasta,
        entidad=entidad.strip(),
        facturas=len(canonicas) if canonicas is not None else None,
        sin_fecha_fuera=fuera_1 + fuera_2,
        raiz=str(raiz),
    )


# ── El Excel ───────────────────────────────────────────────────────────────


def _hora_de_bogota(d: datetime) -> str:
    return a_utc(d).astimezone(TZ_BOGOTA).strftime("%d/%m/%Y %H:%M")


def a_excel(control: Control, *, generado_por: str = "", origen: str = "") -> bytes:
    """El libro: ENVIOS (un renglón por envío), POR ENTIDAD y COMO SE ARMO."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    negrita = Font(bold=True)
    relleno = PatternFill("solid", fgColor="DCE6F1")
    plata = '"$" #,##0'

    def cabeza(ws, columnas: Iterable[tuple[str, int]]) -> None:
        columnas = list(columnas)
        ws.append([c for c, _ in columnas])
        for i, (_, ancho) in enumerate(columnas, start=1):
            celda = ws.cell(1, i)
            celda.font = negrita
            celda.fill = relleno
            celda.alignment = Alignment(wrap_text=True, vertical="top")
            ws.column_dimensions[get_column_letter(i)].width = ancho
        ws.freeze_panes = "A2"

    wb = Workbook()
    ws = wb.active
    ws.title = "ENVIOS"
    cabeza(ws, COLUMNAS)
    for e in control.envios:
        ws.append(
            [
                e.fecha,
                e.entidad,
                e.factura,
                e.glosa,
                e.consecutivo,
                e.codigo,
                e.valor_glosado,
                e.valor_aceptado,
                e.gi,
                e.canal,
                e.radicado_de_la_entidad,
                e.quien,
                " · ".join(e.evidencia),
                e.esta_en_el_disco(),
                e.observacion,
                e.fuente,
            ]
        )
        fila = ws.max_row
        ws.cell(fila, 1).number_format = "DD/MM/YYYY"
        ws.cell(fila, 7).number_format = plata
        ws.cell(fila, 8).number_format = plata
    if control.envios:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNAS))}{ws.max_row}"
    else:
        ws.append(["No hay envíos con estos filtros."])

    ws = wb.create_sheet("POR ENTIDAD")
    cabeza(
        ws,
        [
            ("ENTIDAD", 36),
            ("ENVÍOS", 9),
            ("FACTURAS", 10),
            ("VALOR GLOSADO", 16),
            *((nombre, 9) for _, nombre in FAMILIAS),
            ("SIN GI", 9),
            ("EVIDENCIA QUE NO ESTÁ", 14),
        ],
    )
    por: dict[str, list[Envio]] = {}
    for e in control.envios:
        por.setdefault(e.entidad or "Sin entidad", []).append(e)
    for nombre in sorted(por, key=lambda n: (-len(por[n]), n)):
        lista = por[nombre]
        familias = Counter(e.familia for e in lista)
        ws.append(
            [
                nombre,
                len(lista),
                len({envios_factura.factura_canonica(e.factura) for e in lista}),
                round(sum(e.valor_glosado for e in lista), 2),
                *(familias.get(clave, 0) for clave, _ in FAMILIAS),
                sum(1 for e in lista if not e.gi and e.glosa is not None),
                sum(1 for e in lista if e.faltan),
            ]
        )
        ws.cell(ws.max_row, 4).number_format = plata

    ws = wb.create_sheet("COMO SE ARMO")
    cabeza(ws, [("DATO", 34), ("VALOR", 110)])
    filtros = []
    if control.desde or control.hasta:
        filtros.append(
            "radicadas "
            + (f"desde el {control.desde:%d/%m/%Y} " if control.desde else "")
            + (f"hasta el {control.hasta:%d/%m/%Y}" if control.hasta else "")
        )
    if control.entidad:
        filtros.append(f"entidad que contenga «{control.entidad}»")
    if control.facturas is not None:
        filtros.append(f"solo las {control.facturas} factura(s) de {origen or 'un libro'}")
    filas = [
        ("Qué es", "Lo que se envió a las entidades: qué, cómo, cuándo y dónde está la evidencia."),
        ("Armado el (hora de Bogotá)", _hora_de_bogota(ahora_utc())),
        ("Armado por", generado_por or "—"),
        ("Filtros", "; ".join(filtros) if filtros else "ninguno: todo lo enviado"),
        ("Envíos", len(control.envios)),
        (
            "De dónde sale cada renglón",
            "1) Cada glosa radicada ante la entidad (estado de trabajo RADICADA_EN_EPS), con su "
            "número, fecha, quién y observación. 2) Cada factura que el robot de su portal envió "
            "desde «Subir Excel» (MUTUAL SER), si ninguna glosa suya salió ya en 1.",
        ),
        (
            "El canal",
            "Sale de la frase con que el motor empieza la observación: el correo, el FTP de Salud "
            "Total o el robot desde la ventana. Si un robot del libro de radicación la confirmó, es "
            "el robot de ese portal. Si no es ninguna, la marcó una persona con «Marcar radicada».",
        ),
        (
            "El GI",
            "El primer GI o GR que aparece en el número o en la observación de la radicación. "
            "Vacío si no hay.",
        ),
        (
            "La evidencia",
            f"La carpeta del GI ({Path(control.raiz) / '<GI>' / '<GI>.pdf'}), el comprobante del "
            "portal y la copia del aviso que guarda el motor. «¿Está en el disco?» lo miró el "
            "motor al armar este Excel.",
        ),
        (
            "Lo que no trae",
            "Lo que se envió por fuera del motor y nadie marcó radicado, las devoluciones y el "
            "nombre del paciente.",
        ),
    ]
    if control.sin_fecha_fuera:
        filas.append(
            (
                "Sin fecha",
                f"{control.sin_fecha_fuera} envío(s) sin fecha de radicación no entraron, porque "
                "el filtro es de fechas.",
            )
        )
    for dato, valor in filas:
        ws.append([dato, valor])
        ws.cell(ws.max_row, 2).alignment = Alignment(wrap_text=True, vertical="top")

    salida = BytesIO()
    wb.save(salida)
    return salida.getvalue()
