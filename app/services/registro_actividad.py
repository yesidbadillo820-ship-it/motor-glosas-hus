"""El registro de actividad: lo que muestra y descarga su pantalla.

El botón se llamó «Auditoría» hasta el 09-12-2026, cuando Yesid confirmó el nombre
«Registro de actividad» (P-198, G-73): el otro se confundía con la auditoría de
cuentas médicas.

12-11-2026, prueba y error de «Auditoría»
(`bitacora/2026-11-12_0959_prueba-y-error-de-auditoria.md`) y lo que mostró el
PC ese mismo día (`bitacora/2026-11-12_1116_…`). Yesid: «dale, arregle todos y
siga con el siguiente botón» (PN-34).

Lo que se vio:

- **Los filtros casi no encontraban nada.** La pantalla ofrecía 5 acciones y el
  registro del PC tenía 49: con la lista se llegaba a 62 de 5.553 renglones.
  La tabla «glosas» dejaba por fuera 3.915 renglones guardados como
  «historial», y el usuario había que escribirlo con el correo exacto.
- **La descarga no era lo que se veía:** filtraba con otra regla.
- **Siete de cada diez renglones eran una sola cosa:** la constancia del
  contrato que el motor deja en cada análisis tapaba lo que hacen las personas.
- **La hora salía en hora universal** (cinco horas adelante) y todo en clave:
  `SUPER_ADMIN`, `LISTAR_SOPORTES_FACTURA`, `historial`, «ID 7913».

Aquí vive la única regla: `consulta()` filtra para la lista **y** para las dos
descargas, y `renglones()` dice en claro quién, qué y sobre qué factura. El
router (`app/api/routers/audit.py`) solo recibe, valida y responde.
"""

from __future__ import annotations

import io
import json
import math
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Iterable, Optional

from sqlalchemy import and_, func, not_, or_
from sqlalchemy.orm import Query, Session

from app.core.tz import TZ_BOGOTA, a_utc, ahora_bogota
from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord
from app.services.cuentas import NOMBRE_DEL_ROL

# ─── Lo de las glosas se anota con dos nombres ─────────────────────────────
#: 12 sitios del motor escriben «glosas» y 18, «historial», que es como se
#: llama la tabla. Para quien mira el registro son lo mismo.
TABLAS_DE_GLOSAS = ("glosas", "historial")
#: El valor que la pantalla manda cuando escoge «Glosa».
TABLA_GLOSAS = "glosas"

# ─── Las clases de renglones ───────────────────────────────────────────────
CLASE_CAMBIOS = "cambios"
CLASE_CONSULTAS = "consultas"
CLASE_ENTRADAS = "entradas"
CLASE_CONSTANCIAS = "constancias"
CLASE_ROBOTS = "robots"
CLASE_TODO = "todo"
#: Lo que la pantalla ofrece en «Qué mostrar», en ese orden.
CLASES: dict[str, str] = {
    CLASE_CAMBIOS: "Cambios y acciones",
    CLASE_CONSULTAS: "Quién miró documentos",
    CLASE_ENTRADAS: "Entradas al motor",
    CLASE_CONSTANCIAS: "Constancias de contrato",
    CLASE_ROBOTS: "Robots",
    CLASE_TODO: "Todo",
}

#: Solo mirar: abrir o listar documentos de una factura o de un paciente.
ACCIONES_DE_CONSULTA = frozenset(
    {
        "LISTAR_SOPORTES_FACTURA",
        "VER_SOPORTE_FACTURA",
        "BUSCAR_SOPORTES",
        "CONSULTA_SOPORTES",
        "VER_RESPUESTA_GLOSA_ENVIADA",
        "VER_PACIENTE_FEV",
        "VER_DOCUMENTO_PACIENTE",
        "VER_RESOLUCION_HUS",
    }
)
#: P-198 (Yesid, 09-12-2026, G-73): «se anotan las entradas». Quién entra al motor
#: y los intentos que fallan van aparte: con 24 cuentas entrando cada día taparían
#: los cambios.
ACCION_ENTRO = "ENTRO_AL_MOTOR"
ACCION_ENTRADA_FALLIDA = "ENTRADA_FALLIDA"
ACCIONES_DE_ENTRADA = frozenset({ACCION_ENTRO, ACCION_ENTRADA_FALLIDA})
#: La constancia que `/analizar` deja en cada análisis, con el contrato que
#: regía ese día. Otras pantallas la leen; en esta lista tapaba todo lo demás.
ACCIONES_DE_CONSTANCIA = frozenset({"VERIFICACION_CONTRACTUAL"})
#: Lo que anotan la cola de robots y el agente del PC.
PREFIJO_DE_ROBOT = "BOT_"
ROLES_DE_ROBOT = frozenset({"AGENTE_PC"})

# ─── En claro ──────────────────────────────────────────────────────────────
#: Los roles que no son de una persona.
NOMBRE_DE_OTROS_ROLES = {
    "AGENTE_PC": "Robot del PC",
    "SISTEMA": "El motor",
    "ADMIN": "Administración",
}

#: Qué quiere decir cada acción. Lo que no esté aquí sale con su código en
#: minúsculas y sin rayas (`_como_se_lee`): nada se queda sin nombre.
NOMBRE_DE_LA_ACCION: dict[str, str] = {
    # Cuentas
    "CREAR": "Creó",
    "ACTUALIZAR": "Cambió",
    "ELIMINAR": "Eliminó",
    "VACACIONES_SET": "Anotó vacaciones",
    "VACACIONES_LIMPIAR": "Quitó las vacaciones",
    "2FA_SETUP": "Empezó a configurar la doble clave",
    "2FA_ACTIVAR": "Activó la doble clave",
    "2FA_DESACTIVAR": "Quitó la doble clave",
    "2FA_RESET_ADMIN": "Le quitó la doble clave a otra cuenta",
    "LLAVE_DE_INTEGRACION": "Generó una llave de larga duración",
    ACCION_ENTRO: "Entró al motor",
    ACCION_ENTRADA_FALLIDA: "Intento de entrada fallido",
    "RUSTDESK_CONNECT": "Abrió el escritorio remoto",
    "RESET_DATOS": "Usó «Borrar todo»",
    # Glosas
    "VERIFICACION_CONTRACTUAL": "Constancia del contrato, al analizar",
    "ASIGNAR": "Asignó la glosa",
    "BULK_ASIGNAR": "Asignó varias glosas",
    "ASIGNACION_AUTO": "Asignación automática",
    "AUTO_ASIGNAR": "Repartió glosas con «Auto-balancear»",
    "CORREGIR_AUTO_ASIGNAR": "Corrigió el reparto de «Auto-balancear»",
    "REASIGNAR_DE_GESTOR": "Pasó glosas de un gestor a otro",
    "DECISION_EPS": "Anotó la decisión de la entidad",
    "DECISION_EPS_LOTE": "Anotó la decisión de la entidad en varias glosas",
    "NOTA_CREDITO": "Anotó la nota crédito",
    "BULK_UPDATE_ESTADO": "Cambió el estado de varias glosas",
    "WORKFLOW": "Cambió el estado del escrito",
    "MARCAR_RADICADA": "Marcó la glosa como radicada",
    "REANALIZAR_GLOSA": "Volvió a analizar la glosa",
    "REFINAR_IA": "Refinó el escrito con IA",
    "CLONAR_GLOSA": "Copió la glosa",
    "RESTAURAR_DICTAMEN": "Volvió a una versión anterior del escrito",
    "REABRIR_PARA_CORREGIR": "Reabrió la glosa para corregirla",
    "ELIMINAR_GLOSA": "Borró la glosa",
    "RESTAURAR_GLOSA": "Restauró la glosa desde la papelera",
    "PURGAR_PAPELERA": "Sacó la glosa de la papelera para siempre",
    "TEXTO_FIJO_LOTE": "Puso el texto fijo con «Preparar el día»",
    "UNIFICAR_EPS": "Unificó el nombre de la entidad (herramienta)",
    "COMENTARIO_CREAR": "Escribió un comentario",
    "IMPORTAR_RECEPCION": "Importó un Excel de recepción",
    "REHACER_IA_RECEPCION": "Rehízo con IA una importación",
    "RETOMAR_IA_RECEPCION": "Retomó la IA de una importación",
    # Descargas
    "EXPORTAR_XLSX": "Descargó glosas en Excel",
    "EXPORT_DGH": "Descargó el Formato DGH",
    "INFORME_EJECUTIVO": "Descargó el informe ejecutivo",
    "INFORME_GESTION_EXCEL": "Descargó el informe de gestión",
    "DESCARGAR_REGISTRO": "Descargó este registro",
    "DESCARGAR_DATOS": "Descargó los datos del motor (JSON)",
    "DESCARGAR_PDF_RADICABLE": "Descargó el PDF radicable",
    # Solo mirar
    "LISTAR_SOPORTES_FACTURA": "Vio la lista de soportes de una factura",
    "VER_SOPORTE_FACTURA": "Abrió un soporte",
    "BUSCAR_SOPORTES": "Buscó soportes",
    "CONSULTA_SOPORTES": "Le preguntó a los PDF",
    "VER_RESPUESTA_GLOSA_ENVIADA": "Abrió una respuesta ya enviada",
    "VER_PACIENTE_FEV": "Vio el paciente en la factura electrónica",
    "VER_DOCUMENTO_PACIENTE": "Abrió un documento del paciente",
    "VER_RESOLUCION_HUS": "Abrió una resolución del HUS",
    # Soportes, contratos y tarifas
    "REINDEX_SOPORTES": "Volvió a leer la carpeta de soportes",
    "UPLOAD_ZIP_SOPORTES": "Subió soportes en un ZIP",
    "UPLOAD_BULK_SOPORTES": "Subió varios soportes",
    "UPLOAD_CONTRATO_PDF": "Subió el PDF de un contrato",
    "UPDATE_CONTRATO_METADATOS": "Cambió los datos de un contrato",
    "CONFIRMAR_DOCUMENTO_SHARE": "Confirmó un documento de contrato",
    "QUITAR_DOCUMENTO_SHARE": "Quitó la confirmación de un documento",
    "IMPORTAR_TARIFAS": "Importó tarifas",
    "IMPORTAR_TARIFAS_EXCEL": "Importó tarifas de un Excel",
    "ELIMINAR_TARIFA": "Borró una tarifa",
    "HERRAMIENTA_PDF": "Usó una herramienta de PDF",
    # Conciliación
    "ACTA_EXCEL_PDF": "Armó el acta (Excel y PDF)",
    "ACTA_EXCEL_OPTIMIZADA": "Armó el acta optimizada",
    "MESA_ELIMINAR": "Eliminó una mesa de conciliación",
    "CONCILIADA_EN_MESA": "Cerró la mesa de conciliación: la glosa quedó conciliada",
    "FECHA_RECEPCION_DEL_LIBRO": "Le puso a la glosa la fecha de recepción de su libro",
    "FACTURA_DEL_CONCEPTO_DGH": "Le puso a la glosa la factura del concepto del DGH que nombra su texto",
    "CONCEPTO_EN_SU_GLOSA_DEL_LIBRO": (
        "Pasó la glosa del concepto a su glosa del libro: deja de contarse aparte"
    ),
    "CONCEPTO_EN_SU_GLOSA_DEL_LIBRO_DESHECHO": (
        "Deshizo el paso de la glosa del concepto a su glosa del libro"
    ),
    # 23-11-2026 (PN-82): Analizar deja la respuesta en su concepto.
    "RESPUESTA_DEL_CONCEPTO": (
        "Dejó la respuesta en su concepto, en la glosa del libro: esta no se cuenta aparte"
    ),
    # 24-11-2026 (MG-24): «Analizar todos» contesta una vez cada glosa igual.
    "RESPUESTA_DEL_GRUPO": (
        "Le pasó a este renglón la respuesta de otro renglón con la misma glosa, sin otro análisis"
    ),
    "ASEGURADORA_GUARDADA_COMO_EPS": (
        "Le devolvió a la aseguradora su nombre: estaba guardada como «SURA EPS»"
    ),
    "ASEGURADORA_GUARDADA_COMO_EPS_DESHECHO": (
        "Deshizo el nombre de la aseguradora: vuelve a «SURA EPS»"
    ),
    # Solo las del 19-11 al 09-12-2026: desde entonces el archivo se baja sin
    # marcar nada (DGH-20), y esta nota ya no se escribe.
    "OBJECIONES_ACLARADAS": (
        "Bajó OBJECIONES con renglones negativos o en cero que dijo haber aclarado con la entidad"
    ),
    "MESA_RESTAURAR": "Restauró una mesa de conciliación",
    "MESA_BORRAR_SOPORTE": "Borró un soporte de la mesa",
    "ADJUNTO_CONCILIACION": "Adjuntó un archivo a la conciliación",
    "CONCILIACION_ACTA": "Anotó el acta de la conciliación",
    "CONCILIACION_CONTRA_EPS": "Anotó la respuesta de la entidad",
    "CONCILIACION_POSTURA_HUS": "Anotó la postura del HUS",
    "AGENDA_ANOTAR": "Agenda: anotó una cita",
    "AGENDA_CAMBIAR": "Agenda: cambió una cita",
    "AGENDA_QUITAR": "Agenda: quitó una cita",
    "AGENDA_RECUPERAR": "Agenda: recuperó una cita",
    "AGENDA_IMPORTAR_EXCEL": "Agenda: importó un Excel",
    "AGENDA_NOTA_MES": "Agenda: anotó la nota del mes",
    # Robots y herramientas
    "RADICACION_ENCOLADA": "Mandó la respuesta a radicación (libro de radicación)",
    "ASIGNACION_DEL_LIBRO": "El libro de recepción le asignó la glosa a un gestor",
    "BOT_ENCOLADO": "Robot: quedó en la cola",
    "BOT_TERMINADO": "Robot: terminó",
    "BOT_ERROR": "Robot: terminó con error",
    "BOT_REINTENTADO": "Robot: se volvió a lanzar",
    "BOT_CANCELADO": "Robot: se canceló",
    "MESA_DE_PRUEBAS": "Mesa de pruebas (herramienta)",
    "MESA_DE_PRUEBAS_DESHACER": "Deshizo la mesa de pruebas (herramienta)",
}

#: Sobre qué fue. Igual que arriba: lo que falte sale con su nombre de tabla.
NOMBRE_DE_LA_TABLA: dict[str, str] = {
    "glosas": "Glosa",
    "historial": "Glosa",
    "usuarios": "Cuenta",
    "soportes_share": "Soportes",
    "respuestas_glosa_share": "Respuesta enviada",
    "resoluciones_hus_share": "Resolución del HUS",
    "contratos": "Contrato",
    "contratos_share_confirmados": "Documento de contrato",
    "tarifas_contratadas": "Tarifas",
    "conciliaciones": "Conciliación",
    "mesas_conciliacion": "Mesa de conciliación",
    "soportes_mesa": "Soporte de la mesa",
    "agenda_conciliaciones": "Agenda de conciliaciones",
    "plantillas_gold": "Plantilla Gold",
    "glosas_eliminadas": "Papelera",
    "comentarios_glosa": "Comentario",
    "procesos_entrada": "Subir Excel",
    "importaciones_recepcion": "Importación de recepción",
    "trabajos_bot": "Robot",
    "radicaciones_eps": "Libro de radicación",
    "agentes": "Agente de los robots",
    "herramientas_pdf": "Herramientas PDF",
    "rutas_factura": "Rutas de facturas",
    "automatizacion": "Automatización",
    "audit_log": "Registro de actividad",
    "multiple": "Varias",
    "varias": "Varias",
}

#: Cuántos renglones lleva una descarga, como mucho.
TOPE_DE_DESCARGA = 50_000
#: Cuántas glosas se miran al buscar por factura.
TOPE_DE_GLOSAS_POR_FACTURA = 1_000
POR_PAGINA = 50
POR_PAGINA_MAXIMO = 200


class FiltroQueNoCuadra(ValueError):
    """Un filtro que no se puede aplicar; el mensaje va tal cual a la pantalla."""


@dataclass(frozen=True)
class Filtros:
    """Lo que la persona escogió. Vacío quiere decir «sin ese filtro»."""

    clase: str = CLASE_TODO
    accion: str = ""
    tabla: str = ""
    usuario: str = ""
    factura: str = ""
    desde: Optional[date] = None
    hasta: Optional[date] = None

    def en_palabras(self) -> str:
        """Los filtros puestos, para el encabezado de la descarga y el rastro."""
        partes = []
        if self.clase != CLASE_TODO:
            partes.append(CLASES[self.clase])
        if self.accion:
            partes.append("acción: " + nombre_de_la_accion(self.accion))
        if self.tabla:
            partes.append("sobre: " + nombre_de_la_tabla(self.tabla))
        if self.usuario:
            partes.append("quién: " + self.usuario)
        if self.factura:
            partes.append("factura: " + self.factura)
        if self.desde:
            partes.append("desde el " + self.desde.strftime("%d/%m/%Y"))
        if self.hasta:
            partes.append("hasta el " + self.hasta.strftime("%d/%m/%Y"))
        return "; ".join(partes) if partes else "sin filtros (todo el registro)"


def _dia(texto: Any) -> Optional[date]:
    """«2026-11-12» → fecha. Lo que no se entienda no filtra."""
    if isinstance(texto, date) and not isinstance(texto, datetime):
        return texto
    try:
        return datetime.strptime(str(texto or "").strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def leer(
    *,
    clase: Any = None,
    accion: Any = None,
    tabla: Any = None,
    usuario: Any = None,
    factura: Any = None,
    desde: Any = None,
    hasta: Any = None,
) -> Filtros:
    """De lo que llega en la dirección a un filtro en regla.

    Una clase que no existe se toma como «todo» y una fecha mal escrita no
    filtra. «Desde» después de «hasta» sí se rechaza: es una pregunta que no
    tiene respuesta, y devolver «sin registros» haría creer que no pasó nada.
    """
    f = Filtros(
        clase=str(clase or "").strip().lower()
        if str(clase or "").strip().lower() in CLASES
        else CLASE_TODO,
        accion=str(accion or "").strip().upper()[:100],
        tabla=str(tabla or "").strip().lower()[:100],
        usuario=str(usuario or "").strip()[:200],
        factura=str(factura or "").strip()[:60],
        desde=_dia(desde),
        hasta=_dia(hasta),
    )
    if f.desde and f.hasta and f.desde > f.hasta:
        raise FiltroQueNoCuadra(
            "La fecha «desde» es posterior a la fecha «hasta». Corrija una de las dos."
        )
    return f


# ─── En claro ──────────────────────────────────────────────────────────────


def _como_se_lee(codigo: str) -> str:
    """`REINDEX_SOPORTES` → «Reindex soportes»."""
    limpio = str(codigo or "").replace("_", " ").strip().lower()
    return limpio[:1].upper() + limpio[1:] if limpio else "—"


def nombre_de_la_accion(accion: Optional[str]) -> str:
    return NOMBRE_DE_LA_ACCION.get(str(accion or "").upper()) or _como_se_lee(accion or "")


def nombre_de_la_tabla(tabla: Optional[str]) -> str:
    return NOMBRE_DE_LA_TABLA.get(str(tabla or "").lower()) or _como_se_lee(tabla or "")


def nombre_del_rol(rol: Optional[str]) -> str:
    codigo = str(rol or "").upper()
    return (
        NOMBRE_DEL_ROL.get(codigo) or NOMBRE_DE_OTROS_ROLES.get(codigo) or _como_se_lee(rol or "")
    )


def clase_de(accion: Optional[str], rol: Optional[str] = None) -> str:
    """A qué clase pertenece un renglón. Es la misma regla de `_de_la_clase`."""
    a = str(accion or "").upper()
    if a in ACCIONES_DE_CONSULTA:
        return CLASE_CONSULTAS
    if a in ACCIONES_DE_ENTRADA:
        return CLASE_ENTRADAS
    if a in ACCIONES_DE_CONSTANCIA:
        return CLASE_CONSTANCIAS
    if a.startswith(PREFIJO_DE_ROBOT) or str(rol or "").upper() in ROLES_DE_ROBOT:
        return CLASE_ROBOTS
    return CLASE_CAMBIOS


def cuando_en_bogota(momento: Optional[datetime]) -> str:
    """La hora como la ve quien trabaja en Bucaramanga: «12/11/2026 09:31:26»."""
    if not momento:
        return "—"
    return a_utc(momento).astimezone(TZ_BOGOTA).strftime("%d/%m/%Y %H:%M:%S")


def _detalle_en_claro(detalle: Optional[str]) -> str:
    """La constancia del contrato se guarda como JSON: se muestra su resumen."""
    texto = str(detalle or "").strip()
    if texto.startswith("{"):
        try:
            resumen = json.loads(texto).get("resumen")
            if resumen:
                return str(resumen)
        except (ValueError, AttributeError):
            pass  # adorno: si no es el JSON de la constancia, se muestra el texto tal cual
    return texto


# ─── La única regla de filtros ─────────────────────────────────────────────


def _escapar(texto: str) -> str:
    """Para que «%» y «_» escritos por la persona se busquen como letras."""
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _accion() -> Any:
    return func.coalesce(AuditLogRecord.accion, "")


def _es_robot() -> Any:
    return or_(
        _accion().like(_escapar(PREFIJO_DE_ROBOT) + "%", escape="\\"),
        func.coalesce(AuditLogRecord.usuario_rol, "").in_(ROLES_DE_ROBOT),
    )


def _de_la_clase(clase: str) -> Any:
    """La condición de cada clase. `clase_de` dice lo mismo, renglón por renglón."""
    consulta_ = _accion().in_(ACCIONES_DE_CONSULTA)
    entrada = _accion().in_(ACCIONES_DE_ENTRADA)
    constancia = _accion().in_(ACCIONES_DE_CONSTANCIA)
    if clase == CLASE_CONSULTAS:
        return consulta_
    if clase == CLASE_ENTRADAS:
        return entrada
    if clase == CLASE_CONSTANCIAS:
        return constancia
    if clase == CLASE_ROBOTS:
        return and_(_es_robot(), not_(consulta_), not_(entrada), not_(constancia))
    return not_(or_(consulta_, entrada, constancia, _es_robot()))


def _inicio_del_dia(dia: date) -> datetime:
    """La medianoche de Bogotá de ese día, en hora universal (así se guarda)."""
    return datetime.combine(dia, time.min, tzinfo=TZ_BOGOTA).astimezone(timezone.utc)


def _tablas(tabla: str) -> tuple[str, ...]:
    return TABLAS_DE_GLOSAS if tabla in TABLAS_DE_GLOSAS else (tabla,)


def consulta(db: Session, f: Filtros) -> Query:
    """Los renglones que cumplen los filtros. La usan la lista y las descargas."""
    q = db.query(AuditLogRecord)
    if f.clase != CLASE_TODO:
        q = q.filter(_de_la_clase(f.clase))
    if f.accion:
        q = q.filter(AuditLogRecord.accion == f.accion)
    if f.tabla:
        q = q.filter(func.lower(func.coalesce(AuditLogRecord.tabla, "")).in_(_tablas(f.tabla)))
    if f.usuario:
        patron = f"%{_escapar(f.usuario)}%"
        # Por una parte del correo, o del nombre de la cuenta.
        correos = [
            str(correo).lower()
            for (correo,) in db.query(UsuarioRecord.email).filter(
                UsuarioRecord.nombre.ilike(patron, escape="\\")
            )
            if correo
        ]
        por_correo = AuditLogRecord.usuario_email.ilike(patron, escape="\\")
        q = q.filter(
            or_(por_correo, func.lower(AuditLogRecord.usuario_email).in_(correos))
            if correos
            else por_correo
        )
    if f.factura:
        patron = f"%{_escapar(f.factura)}%"
        ids = [
            i
            for (i,) in db.query(GlosaRecord.id)
            .filter(GlosaRecord.factura.ilike(patron, escape="\\"))
            .limit(TOPE_DE_GLOSAS_POR_FACTURA)
        ]
        # La glosa de esa factura, o un renglón que la nombre en su detalle
        # (una glosa borrada ya no está en la tabla: queda su renglón).
        en_el_detalle = AuditLogRecord.detalle.ilike(patron, escape="\\")
        de_la_glosa = and_(
            func.lower(func.coalesce(AuditLogRecord.tabla, "")).in_(TABLAS_DE_GLOSAS),
            AuditLogRecord.registro_id.in_(ids),
        )
        q = q.filter(or_(en_el_detalle, de_la_glosa) if ids else en_el_detalle)
    if f.desde:
        q = q.filter(AuditLogRecord.timestamp >= _inicio_del_dia(f.desde))
    if f.hasta:
        q = q.filter(AuditLogRecord.timestamp < _inicio_del_dia(f.hasta + timedelta(days=1)))
    return q


def _en_orden(q: Query) -> Query:
    """Lo más nuevo primero; con la misma hora, el que se anotó después."""
    return q.order_by(AuditLogRecord.timestamp.desc(), AuditLogRecord.id.desc())


# ─── Los renglones, en claro ───────────────────────────────────────────────


def renglones(db: Session, filas: Iterable[AuditLogRecord]) -> list[dict[str, Any]]:
    """Cada renglón con quién, qué y sobre qué factura, sin consultar por fila."""
    filas = list(filas)
    ids_de_glosa = {
        r.registro_id
        for r in filas
        if r.registro_id is not None and str(r.tabla or "").lower() in TABLAS_DE_GLOSAS
    }
    glosas: dict[int, tuple[str, str]] = {}
    if ids_de_glosa:
        for gid, factura, eps in db.query(
            GlosaRecord.id, GlosaRecord.factura, GlosaRecord.eps
        ).filter(GlosaRecord.id.in_(ids_de_glosa)):
            glosas[gid] = (factura or "", eps or "")
    correos = {str(r.usuario_email).lower() for r in filas if r.usuario_email}
    nombres: dict[str, str] = {}
    if correos:
        for correo, nombre in db.query(UsuarioRecord.email, UsuarioRecord.nombre).filter(
            func.lower(UsuarioRecord.email).in_(correos)
        ):
            nombres[str(correo).lower()] = nombre or ""
    salida = []
    for r in filas:
        de_glosa = str(r.tabla or "").lower() in TABLAS_DE_GLOSAS
        factura, entidad = glosas.get(r.registro_id, ("", "")) if de_glosa else ("", "")
        salida.append(
            {
                "id": r.id,
                "timestamp": a_utc(r.timestamp).isoformat() if r.timestamp else None,
                "cuando": cuando_en_bogota(r.timestamp),
                "usuario_email": r.usuario_email,
                "usuario_nombre": nombres.get(str(r.usuario_email or "").lower(), ""),
                "usuario_rol": r.usuario_rol,
                "rol": nombre_del_rol(r.usuario_rol),
                "accion": r.accion,
                "que_hizo": nombre_de_la_accion(r.accion),
                "clase": clase_de(r.accion, r.usuario_rol),
                "tabla": r.tabla,
                "sobre_que": nombre_de_la_tabla(r.tabla),
                "registro_id": r.registro_id,
                "factura": factura,
                "entidad": entidad,
                "campo": r.campo,
                "valor_anterior": r.valor_anterior,
                "valor_nuevo": r.valor_nuevo,
                "detalle": r.detalle,
                "detalle_en_claro": _detalle_en_claro(r.detalle),
                "ip": r.ip,
            }
        )
    return salida


def pagina(db: Session, f: Filtros, page: int = 1, per_page: int = POR_PAGINA) -> dict[str, Any]:
    """Una página de la lista, con lo que hace falta para pintar el paginador."""
    per_page = max(1, min(int(per_page or POR_PAGINA), POR_PAGINA_MAXIMO))
    q = consulta(db, f)
    total = q.count()
    paginas = max(1, math.ceil(total / per_page))
    # Una página que ya no existe (se filtró y quedaron menos) es la última.
    page = max(1, min(int(page or 1), paginas))
    filas = _en_orden(q).offset((page - 1) * per_page).limit(per_page).all()
    salida: dict[str, Any] = {
        "items": renglones(db, filas),
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": paginas,
        "filtros": f.en_palabras(),
        "total_en_todo": None,
    }
    if total == 0 and f.clase != CLASE_TODO:
        # «Sin registros» aquí puede ser solo que está en otra clase.
        salida["total_en_todo"] = consulta(db, replace(f, clase=CLASE_TODO)).count()
    return salida


def lo_que_hay(db: Session) -> dict[str, Any]:
    """Lo que la pantalla ofrece en sus listas: lo que de verdad está anotado."""
    por_accion: dict[tuple[str, str], int] = {}
    por_clase: dict[str, int] = {c: 0 for c in CLASES}
    for accion, rol, n in (
        db.query(AuditLogRecord.accion, AuditLogRecord.usuario_rol, func.count(AuditLogRecord.id))
        .group_by(AuditLogRecord.accion, AuditLogRecord.usuario_rol)
        .all()
    ):
        clase = clase_de(accion, rol)
        por_clase[clase] += n
        por_clase[CLASE_TODO] += n
        if accion:
            por_accion[(str(accion), clase)] = por_accion.get((str(accion), clase), 0) + n
    por_tabla: dict[str, int] = {}
    for tabla, n in (
        db.query(AuditLogRecord.tabla, func.count(AuditLogRecord.id))
        .group_by(AuditLogRecord.tabla)
        .all()
    ):
        if not tabla:
            continue
        valor = TABLA_GLOSAS if str(tabla).lower() in TABLAS_DE_GLOSAS else str(tabla).lower()
        por_tabla[valor] = por_tabla.get(valor, 0) + n
    primero, ultimo = db.query(
        func.min(AuditLogRecord.timestamp), func.max(AuditLogRecord.timestamp)
    ).one()
    return {
        "clases": [{"valor": c, "nombre": CLASES[c], "renglones": por_clase[c]} for c in CLASES],
        "acciones": sorted(
            (
                {"valor": a, "nombre": nombre_de_la_accion(a), "clase": c, "renglones": n}
                for (a, c), n in por_accion.items()
            ),
            key=lambda x: (x["nombre"].lower(), x["valor"]),
        ),
        "tablas": sorted(
            (
                {"valor": t, "nombre": nombre_de_la_tabla(t), "renglones": n}
                for t, n in por_tabla.items()
            ),
            key=lambda x: (x["nombre"].lower(), x["valor"]),
        ),
        "total": por_clase[CLASE_TODO],
        "desde": cuando_en_bogota(primero) if primero else None,
        "hasta": cuando_en_bogota(ultimo) if ultimo else None,
        "tope_de_descarga": TOPE_DE_DESCARGA,
    }


# ─── La descarga en Excel ──────────────────────────────────────────────────

_COLUMNAS = (
    ("Fecha y hora (Bogotá)", 20),
    ("Quién", 26),
    ("Correo", 30),
    ("Rol", 16),
    ("Qué hizo", 38),
    ("Sobre qué", 22),
    ("Factura", 18),
    ("Entidad", 26),
    ("Campo", 20),
    ("Antes", 28),
    ("Después", 28),
    ("Detalle", 60),
    ("Equipo (IP)", 16),
    ("Acción (código)", 28),
    ("Número interno", 14),
)
#: Con qué empieza una celda que Excel leería como fórmula.
_EMPIEZA_FORMULA = ("=", "+", "-", "@")


def _poner_fila(hoja: Any, valores: list[Any]) -> None:
    """Agrega la fila y deja como TEXTO lo que Excel tomaría por una fórmula."""
    hoja.append(valores)
    fila = hoja.max_row
    for columna, valor in enumerate(valores, start=1):
        if isinstance(valor, str) and valor[:1] in _EMPIEZA_FORMULA:
            celda = hoja.cell(row=fila, column=columna)
            celda.value = valor
            celda.data_type = "s"


def a_excel(db: Session, f: Filtros, quien: str = "") -> tuple[bytes, int, int]:
    """El registro filtrado, en un Excel que se explica solo.

    Devuelve el archivo, cuántos renglones lleva y cuántos cumplían el filtro:
    si son más que el tope, el archivo y la pantalla lo dicen.
    """
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    q = consulta(db, f)
    total = q.count()
    filas = _en_orden(q).limit(TOPE_DE_DESCARGA).all()
    van = len(filas)

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Registro de actividad"
    negrita = Font(bold=True)
    encabezado = [
        ("Registro de actividad del Motor de Glosas — E.S.E. HUS", True),
        ("Quién hizo qué y cuándo. Sale de la pantalla «Registro de actividad» del motor.", False),
        (
            f"Descargado el {ahora_bogota().strftime('%d/%m/%Y a las %H:%M')} (hora de Bogotá)"
            + (f" por {quien}" if quien else "")
            + ".",
            False,
        ),
        (f"Filtros: {f.en_palabras()}.", False),
        (
            f"Renglones: {van:,}".replace(",", ".")
            + (
                f" de {total:,}".replace(",", ".")
                + ". El archivo lleva los más nuevos; para los demás, descargue por fechas."
                if total > van
                else " (todos los que cumplen el filtro)."
            ),
            total > van,
        ),
        ("", False),
    ]
    for texto, resaltado in encabezado:
        _poner_fila(hoja, [texto])
        if resaltado:
            hoja.cell(row=hoja.max_row, column=1).font = negrita
    _poner_fila(hoja, [titulo for titulo, _ in _COLUMNAS])
    fila_de_titulos = hoja.max_row
    for columna, (_, ancho) in enumerate(_COLUMNAS, start=1):
        hoja.cell(row=fila_de_titulos, column=columna).font = negrita
        hoja.column_dimensions[get_column_letter(columna)].width = ancho
    # Con el nombre de la celda: pedirla con `hoja.cell` la crearía y dejaría un renglón vacío.
    hoja.freeze_panes = f"A{fila_de_titulos + 1}"

    for r in renglones(db, filas):
        _poner_fila(
            hoja,
            [
                r["cuando"],
                r["usuario_nombre"] or "",
                r["usuario_email"] or "",
                r["rol"],
                r["que_hizo"],
                r["sobre_que"],
                r["factura"] or "",
                r["entidad"] or "",
                r["campo"] or "",
                (r["valor_anterior"] or "")[:1000],
                (r["valor_nuevo"] or "")[:1000],
                (r["detalle_en_claro"] or "")[:2000],
                r["ip"] or "",
                r["accion"] or "",
                r["registro_id"] if r["registro_id"] is not None else "",
            ],
        )
    for fila in hoja.iter_rows(min_row=fila_de_titulos + 1, min_col=10, max_col=12):
        for celda in fila:
            celda.alignment = Alignment(wrap_text=True, vertical="top")
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue(), van, total


def nombre_del_archivo(extension: str) -> str:
    """Con la fecha de Bogotá: bajado a las 7 p. m., no sale con la de mañana."""
    return f"registro-de-actividad-{ahora_bogota().strftime('%Y%m%d-%H%M')}.{extension}"
