from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import or_
from sqlalchemy.orm import Session
from sqlalchemy.sql import func
from app.models.db import GlosaRecord
from app.models.schemas import AnalyticsResult
from app.services.motor_vencimientos import ESTADOS_CERRADOS

# Los cuatro estados en que la EPS ya dijo su última palabra. Son los mismos
# que ya usan `diagnostico_calidad.py` y `scripts/diagnostico_calidad_ia.py`.
ESTADOS_CON_VEREDICTO_EPS = frozenset({"LEVANTADA", "RATIFICADA", "ACEPTADA", "CONCILIADA"})


def sellar_veredicto_eps(glosa: GlosaRecord, estado: str) -> None:
    """Deja constancia del veredicto en los DOS campos, no en uno solo.

    El motor está partido en dos mitades que preguntan lo mismo de distinta
    forma. Unas leen `estado` (el precedente interno del puntaje de confianza,
    el banco de argumentos ganadores, el conciliador). Otras leen
    `decision_eps` y `fecha_decision_eps` (la plata recuperada, el tablero de
    gerencia, el ranking de gestores, el modelo que predice ratificaciones,
    la búsqueda de precedentes del RAG).

    Marcar el veredicto solo escribía `estado`. O sea: el auditor marcaba cien
    glosas como LEVANTADAS y la pantalla de plata recuperada seguía en cero,
    sin que nada avisara. Esto escribe los dos de una vez.

    La fecha se pone solo si no había: si la EPS decidió hace tres semanas y
    se está registrando hoy, esa fecha es la del registro, pero si alguien ya
    anotó la de verdad no se le pisa.

    `valor_recuperado` NO se toca acá a propósito: `plata_recuperada.py` avisa
    cuando una LEVANTADA no tiene valor, y suponer que es el objetado sería
    inventarse plata que nadie confirmó.
    """
    estado_norm = (estado or "").strip().upper()
    if estado_norm not in ESTADOS_CON_VEREDICTO_EPS:
        return
    glosa.decision_eps = estado_norm
    if not getattr(glosa, "fecha_decision_eps", None):
        glosa.fecha_decision_eps = datetime.now(timezone.utc)


def buscar_duplicados_factura(
    db: Session,
    numero_factura: str,
    eps: Optional[str] = None,
    limite: int = 5,
) -> list[GlosaRecord]:
    """R58 P1: busca glosas previamente registradas con la misma factura.

    Útil para detectar uploads duplicados (caso típico: dos gestores
    cargando la misma factura, o el mismo gestor recargando). El match
    es exacto sobre numero_factura tras strip+upper. Si se pasa eps,
    filtra solo coincidencias dentro de esa EPS.

    Retorna lista ordenada por creado_en DESC (más reciente primero),
    limitada a `limite` resultados. Lista vacía si no hay duplicados.
    """
    factura_norm = (numero_factura or "").strip().upper()
    if not factura_norm or len(factura_norm) < 3:
        # Inputs vacíos o demasiado cortos no se consideran (riesgo de
        # falsos positivos al match con cadenas genéricas tipo "N/A").
        return []
    q = db.query(GlosaRecord).filter(
        func.upper(func.trim(GlosaRecord.factura)) == factura_norm,
    )
    if eps:
        q = q.filter(GlosaRecord.eps == eps.strip().upper())
    return q.order_by(GlosaRecord.creado_en.desc()).limit(max(1, int(limite))).all()


def orden_abiertas_primero() -> tuple:
    """El orden de «Mis glosas»: primero las abiertas, cada grupo por días.

    24-10-2026: antes se ordenaba solo por la columna de días, sin separar: con
    más asignadas que el tope, las respondidas de pocos días llenaban la lista
    y glosas SIN RESPONDER quedaban por fuera de la bandeja, sin aviso
    (inventario del 24-10: con 231 asignadas faltaban 15 abiertas). Lo usan la
    lista del gestor y la de «Ver todas» (revisión en contra del 24-10).
    """
    from sqlalchemy import case

    cerrada = case(
        (
            or_(
                GlosaRecord.estado.in_(ESTADOS_YA_NO_PENDIENTES),
                GlosaRecord.workflow_state.in_(ESTADOS_YA_NO_PENDIENTES),
            ),
            1,
        ),
        else_=0,
    )
    return (cerrada.asc(), GlosaRecord.dias_restantes.asc())


# Lo que /admin/dedup-historial escondió por duplicado no cuenta ni ocupa cupo
# en «Mis glosas» (revisión en contra del 24-10-2026).
_NO_OCULTA_POR_DUPLICADA = or_(
    GlosaRecord.estado.is_(None), GlosaRecord.estado != "DUPLICADA_OCULTA"
)


def _textos_largos() -> list:
    """Las columnas de texto sin límite de la glosa (el dictamen, la glosa original, las
    observaciones, los motivos del veredicto…). Una lista que solo cuenta días o plata
    no las necesita, y son casi todo el peso de la fila."""
    from sqlalchemy import Text

    return [
        getattr(GlosaRecord, columna.key)
        for columna in GlosaRecord.__table__.columns
        if isinstance(columna.type, Text)
    ]


# Lo que «Mis glosas» cuenta como ya respondido.
ESTADOS_RESPONDIDOS = ("RESPONDIDA", "CONCILIADA", "LEVANTADA")
# 03-12-2026 (visto el 25-11-2026 y dejado sin tocar): y lo que ya no compite contra el
# reloj del hospital (`motor_vencimientos.ESTADOS_CERRADOS`: radicada en la entidad,
# aceptada, anulada, archivada…). Con solo los tres de arriba, una glosa ya radicada
# seguía en la pestaña «Pendientes», salía de primera con «VENCIDA» y, con el tope de la
# lista, le quitaba el cupo a una sin contestar. La pestaña, el orden, el deduplicado
# de app/api/routers/glosas.py y el letrero de urgencia usan esta misma lista.
ESTADOS_YA_NO_PENDIENTES = tuple(sorted(set(ESTADOS_RESPONDIDOS) | set(ESTADOS_CERRADOS)))


def le_falta_contestar(glosa) -> bool:
    """«Pendiente» en «Mis glosas»: ni respondida ni cerrada para el reloj, se mire el
    estado o el flujo de trabajo."""
    estado = (getattr(glosa, "estado", None) or "").strip().upper()
    flujo = (getattr(glosa, "workflow_state", None) or "").strip().upper()
    return estado not in ESTADOS_YA_NO_PENDIENTES and flujo not in ESTADOS_YA_NO_PENDIENTES


def por_que_ya_no_falta_contestar(glosa) -> str:
    """El estado que la saca de pendientes («RADICADA_EN_EPS»), o "" si todavía le falta
    contestar. Mira el estado y después el flujo de trabajo, como `le_falta_contestar`:
    una glosa radicada en la entidad sigue con el estado «RADICADA» (recibida), y lo
    que la cierra está en el flujo."""
    for campo in ("estado", "workflow_state"):
        valor = (getattr(glosa, campo, None) or "").strip().upper()
        if valor in ESTADOS_YA_NO_PENDIENTES:
            return valor
    return ""


def _inicio_del_dia_en_utc(dia):
    """Las 00:00 de ese día en Bogotá, en UTC y sin zona (como se guarda
    creado_en en SQLite). 00:00 de Bogotá son las 05:00 UTC."""
    from datetime import datetime as _dt, timezone as _tz

    from app.core.tz import TZ_BOGOTA

    return (
        _dt(dia.year, dia.month, dia.day, tzinfo=TZ_BOGOTA).astimezone(_tz.utc).replace(tzinfo=None)
    )


def _aviso_de_fecha(cual: str, valor: object) -> None:
    """Una fecha del filtro que no se deja leer: la lista sale sin ese filtro, y se dice.
    Antes se callaba (28-11-2026), también en el Excel que va a radicación."""
    from app.core.logging_utils import logger

    logger.warning(
        f"[HISTORIAL] la fecha «{cual}» ({valor!r}) no es una fecha: la lista sale sin ese filtro"
    )


class GlosaRepository:
    def __init__(self, db: Session):
        self.db = db

    def crear(
        self,
        eps: str,
        paciente: str,
        codigo_glosa: str,
        valor_objetado: float,
        valor_aceptado: float,
        etapa: str,
        estado: str,
        dictamen: str,
        dias_restantes: int,
        modelo_ia: Optional[str] = None,
        request_id: Optional[str] = None,
        workflow_state: Optional[str] = "RADICADA",
        score: Optional[float] = 0.0,
        # La Confianza que ve el auditor (0-100) y su nivel. Distinta de
        # `score`, que es la fórmula vieja de probabilidad de éxito.
        confianza_score: Optional[float] = None,
        confianza_nivel: Optional[str] = None,
        prioridad: Optional[str] = "BAJA",
        numero_radicado: Optional[str] = None,
        factura: Optional[str] = None,
        texto_glosa_original: Optional[str] = None,
        codigo_respuesta: Optional[str] = None,
        cups_servicio: Optional[str] = None,
        servicio_descripcion: Optional[str] = None,
        concepto_glosa: Optional[str] = None,
        fecha_recepcion=None,
        fecha_entrega=None,
        # La fecha de radicación de la factura («F. Radicación» del formulario).
        # Sin ella, «Re-analizar» y el lote no ven la extemporaneidad (séptima
        # revisión en contra, 20-10-2026).
        fecha_radicacion_factura=None,
        # IM F2: si se setea, la glosa queda asignada al gestor (su
        # email se guarda en gestor_nombre y auditor_email para que la
        # vista "Mis glosas" la encuentre por ambos caminos).
        asignado_a_email: Optional[str] = None,
        # 23-11-2026 (PN-82): el concepto de la glosa del libro que contesta. Con
        # él, la glosa nace oculta y su escrito pasa al concepto
        # (`app/services/respuesta_del_concepto.py`).
        responde_concepto_id: Optional[int] = None,
    ) -> GlosaRecord:
        from datetime import datetime, timezone as _tz

        record = GlosaRecord(
            eps=eps,
            paciente=paciente,
            codigo_glosa=codigo_glosa,
            valor_objetado=valor_objetado,
            valor_aceptado=valor_aceptado,
            etapa=etapa,
            estado=estado,
            dictamen=dictamen,
            dictamen_generado_en=(datetime.now(_tz.utc) if dictamen else None),
            dias_restantes=dias_restantes,
            modelo_ia=modelo_ia,
            request_id=request_id,
            workflow_state=workflow_state,
            score=score,
            confianza_score=confianza_score,
            confianza_nivel=confianza_nivel,
            prioridad=prioridad,
            numero_radicado=numero_radicado,
            factura=factura,
            texto_glosa_original=texto_glosa_original,
            codigo_respuesta=codigo_respuesta,
            cups_servicio=cups_servicio,
            servicio_descripcion=servicio_descripcion,
            concepto_glosa=concepto_glosa,
            fecha_recepcion=fecha_recepcion,
            fecha_entrega=fecha_entrega,
            fecha_radicacion_factura=fecha_radicacion_factura,
            gestor_nombre=asignado_a_email,
            auditor_email=asignado_a_email,
            responde_concepto_id=responde_concepto_id,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def listar(self, limit: int = 50, eps: Optional[str] = None) -> list[GlosaRecord]:
        q = self.db.query(GlosaRecord).order_by(GlosaRecord.creado_en.desc())
        if eps:
            q = q.filter(GlosaRecord.eps == eps.upper())
        return q.limit(limit).all()

    def listar_paginado(
        self,
        page: int = 1,
        per_page: int = 20,
        eps: Optional[str] = None,
        estado: Optional[str] = None,
        search: Optional[str] = None,
        fecha_desde: Optional[str] = None,
        fecha_hasta: Optional[str] = None,
        valor_min: Optional[float] = None,
        valor_max: Optional[float] = None,
        tipo: Optional[str] = None,
        semaforo: Optional[str] = None,
        workflow: Optional[str] = None,
    ) -> dict:
        """Lista glosas con paginación y filtros avanzados."""
        # Clamp de parámetros para evitar full table scans accidentales
        # (ej. per_page=999999 → timeout) o páginas negativas que invertirían
        # el offset. Máximo 1000 por página, mínimo 1.
        try:
            per_page = max(1, min(int(per_page), 1000))
            page = max(1, int(page))
        except (TypeError, ValueError):
            per_page, page = 20, 1

        q = self._query_con_filtros(
            eps=eps,
            estado=estado,
            search=search,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            valor_min=valor_min,
            valor_max=valor_max,
            tipo=tipo,
            semaforo=semaforo,
            workflow=workflow,
        )

        total = q.count()
        offset = (page - 1) * per_page
        items = q.offset(offset).limit(per_page).all()

        return {
            "items": items,
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": (total + per_page - 1) // per_page,
        }

    def _query_con_filtros(
        self,
        eps: Optional[str] = None,
        estado: Optional[str] = None,
        search: Optional[str] = None,
        fecha_desde: Optional[str] = None,
        fecha_hasta: Optional[str] = None,
        valor_min: Optional[float] = None,
        valor_max: Optional[float] = None,
        tipo: Optional[str] = None,
        semaforo: Optional[str] = None,
        workflow: Optional[str] = None,
    ):
        from datetime import datetime as _dt, timedelta as _td

        q = self.db.query(GlosaRecord).order_by(GlosaRecord.creado_en.desc())
        # 01-12-2026 (Yesid, con la foto de «Historial» del Dispensario): las copias
        # que «Analizar» deja ocultas cuando contesta un concepto (PN-82,
        # DUPLICADA_OCULTA) salían de primeras, sin factura, en «Historial» y en el
        # Excel radicable. La que cuenta es la glosa del libro, como en la Bandeja.
        # Solo salen si se piden por su estado.
        if (estado or "").strip().upper() != "DUPLICADA_OCULTA":
            q = q.filter(_NO_OCULTA_POR_DUPLICADA)

        if eps:
            # Soporta múltiples EPS separadas por coma
            eps_list = [e.strip().upper() for e in eps.split(",") if e.strip()]
            if len(eps_list) == 1:
                q = q.filter(GlosaRecord.eps == eps_list[0])
            elif eps_list:
                q = q.filter(GlosaRecord.eps.in_(eps_list))
        if estado:
            q = q.filter(GlosaRecord.estado == estado.upper())
        if semaforo:
            q = q.filter(GlosaRecord.prioridad == semaforo.upper())
        if workflow:
            q = q.filter(GlosaRecord.workflow_state == workflow.upper())
        if tipo:
            # TA, SO, AU, CO, PE, FA, IN, ME, CL
            q = q.filter(GlosaRecord.codigo_glosa.ilike(f"{tipo.upper()}%"))
        if valor_min is not None:
            q = q.filter(GlosaRecord.valor_objetado >= valor_min)
        if valor_max is not None:
            q = q.filter(GlosaRecord.valor_objetado <= valor_max)
        # 24-10-2026: el día que escribe el auditor es un día de Bogotá, y
        # creado_en se guarda en UTC (sin zona, en SQLite). Antes se comparaban
        # tal cual y lo trabajado después de las 7 p. m. caía en el día
        # siguiente, también en el Excel que va a radicación.
        if fecha_desde:
            try:
                d = _dt.fromisoformat(fecha_desde)
                q = q.filter(GlosaRecord.creado_en >= _inicio_del_dia_en_utc(d))
            except ValueError:
                _aviso_de_fecha("desde", fecha_desde)
        if fecha_hasta:
            try:
                # Ronda 30: inclusive del día completo (antes excluía 'hasta').
                d = _dt.strptime(fecha_hasta, "%Y-%m-%d") + _td(days=1)
                q = q.filter(GlosaRecord.creado_en < _inicio_del_dia_en_utc(d))
            except ValueError:
                _aviso_de_fecha("hasta", fecha_hasta)
        if search:
            # R66 P1: búsqueda full-text amplia. Match en cualquiera de:
            # paciente, eps, código de glosa/respuesta, factura, radicado,
            # CUPS, descripción de servicio, texto original de la glosa
            # y dictamen. Cubre el 95% de búsquedas que un gestor hace
            # ("¿dónde quedó esa glosa de hemograma?", "buscar 168563",
            # "ese argumento sobre Art. 57 que escribimos…").
            patron = f"%{search}%"
            q = q.filter(
                (GlosaRecord.paciente.ilike(patron))
                | (GlosaRecord.eps.ilike(patron))
                | (GlosaRecord.codigo_glosa.ilike(patron))
                | (GlosaRecord.numero_radicado.ilike(patron))
                | (GlosaRecord.factura.ilike(patron))
                | (GlosaRecord.cups_servicio.ilike(patron))
                | (GlosaRecord.servicio_descripcion.ilike(patron))
                | (GlosaRecord.texto_glosa_original.ilike(patron))
                | (GlosaRecord.dictamen.ilike(patron))
            )
        return q

    def listar_para_export(self, **filtros) -> list[GlosaRecord]:
        """Lista sin paginación, aplicando los mismos filtros que listar_paginado."""
        return self._query_con_filtros(**filtros).limit(5000).all()

    def analitica_predictiva(self, ventana_dias: int = 180) -> dict:
        """Lo que pasó con las glosas que llegaron en los últimos N días: por
        entidad, por código, por familia y por día de la semana.

        11-11-2026: la cuenta está en `app/services/tablero.py`, con las reglas
        de la pantalla Gestión. Lo de antes llamaba «recuperado» a lo glosado
        menos lo aceptado y traía recomendaciones fijas («Priorizar gestor
        senior», «Mantener flujo actual») que nadie escribió."""
        from app.services import tablero

        return tablero.ultimos_dias(self.db, ventana_dias)

    def obtener_por_id(self, glosa_id: int) -> Optional[GlosaRecord]:
        return self.db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()

    def alertas_proximas(self, dias_limite: int = 5) -> list[GlosaRecord]:
        """Lo que está contra el reloj: por vencer **y ya vencido**.

        Tenía `dias_restantes > 0`, y eso escondía justo lo que más urge. En
        la pantalla de inicio se veía así: el tablero nuevo de Vencimientos
        contaba 1, y al mismo tiempo la tarjeta decía «Próximas a vencer: 0»
        y el saludo remataba con «sin glosas próximas a vencer». Una glosa
        con el plazo cumplido desaparecía de la única pantalla que el gestor
        mira al entrar.

        Es el modo de falla que costó $20.054.751: tres facturas de junio
        descubiertas 45 días tarde. El mismo arreglo ya se hizo en el saludo
        (`api/routers/vida.py`); este sitio quedó vivo.

        Lo vencido va **primero**: los días, de menor a mayor, ponen los
        números negativos arriba, que es donde tienen que estar.

        03-12-2026: los días son los de HOY, con la misma regla de la Bandeja y de
        Vencimientos (`bandeja_glosas.con_plazo_hasta`): en juego, sin las duplicadas
        ocultas, y con el plazo vivo. Antes se escogía con la columna guardada, que se
        escribe al analizar o al importar y no se vuelve a contar: una glosa guardada
        con «10» no entraba nunca a este aviso, aunque ya estuviera vencida, y una
        guardada con «1» seguía saliendo con 12 días por delante. De aquí salen el
        panel de alertas, la cifra «pendientes» de la cabecera y el correo de alertas.
        Cada glosa se muestra con `vencimiento_dinamico.dias_para_mostrar`.

        Los textos largos (el dictamen, la glosa original…) no se traen: aquí solo se
        cuentan días, y la lista puede tener miles de glosas. Si alguien los lee, la
        base los entrega en ese momento.
        """
        from sqlalchemy.orm import defer

        from app.services import bandeja_glosas
        from app.services.vencimiento_dinamico import dias_vivos

        glosas = (
            self.db.query(GlosaRecord)
            .options(*(defer(columna) for columna in _textos_largos()))
            .filter(_NO_OCULTA_POR_DUPLICADA, bandeja_glosas.con_plazo_hasta(dias_limite))
            .all()
        )

        def _orden(g: GlosaRecord) -> tuple:
            dias = dias_vivos(g)
            return (dias if dias is not None else 0, g.id or 0)

        return sorted(glosas, key=_orden)

    def analytics(self) -> AnalyticsResult:
        """Las cifras del mes del encabezado y del Tablero.

        Es el mes de Colombia y va por rango, para que la base use los índices
        de fecha: lo pide cada pantalla abierta cada 30 s (24-10-2026).

        11-11-2026 (prueba en vivo de «7 · Informes»): la cuenta es la de la
        pantalla Gestión (`informe_gestion.cifras_del_mes_de_todo_el_hospital`).
        Antes «valor recuperado» era lo glosado menos lo aceptado, también de
        las glosas que nadie había contestado, y la «tasa de éxito» daba 100 %
        sin que se hubiera recuperado un peso. Además sumaba las duplicadas
        ocultas y las anuladas, y el mes era el de la carga al motor: ahora es
        el de la llegada de la glosa (sin ella, el de la carga)."""
        from app.services import informe_gestion as gestion

        c = gestion.cifras_del_mes_de_todo_el_hospital(self.db)
        return AnalyticsResult(
            glosas_mes=c["glosas"],
            valor_objetado_mes=c["glosado"],
            valor_recuperado_mes=c["recuperado"],
            valor_aceptado_mes=c["aceptado"],
            efectividad_pct=c["efectividad_pct"],
            tasa_exito_pct=c["efectividad_pct"] or 0.0,
        )

    def metrics(self) -> dict:
        """Todas las glosas por entidad, por estado y por familia
        (`tablero.reparto`, 11-11-2026): sin las duplicadas ocultas ni las
        anuladas, con el nombre de cada familia del catálogo de la Res. 2284 y
        con las que faltan por contestar."""
        from app.services import tablero

        return tablero.reparto(self.db)

    def tendencias_mensuales(self, meses: int = 6) -> list:
        """Lo glosado y lo recuperado de los últimos N meses, por el mes de
        Colombia en que llegó cada glosa (`tablero.por_mes`, 11-11-2026).
        «Recuperado» es lo que las entidades levantaron."""
        from app.services import tablero

        return tablero.por_mes(self.db, meses)

    def top_glosas(self, limit: int = 10) -> list:
        """Top glosas por valor objetado"""
        resultados = (
            self.db.query(GlosaRecord)
            .order_by(GlosaRecord.valor_objetado.desc())
            .limit(limit)
            .all()
        )

        return [
            {
                "id": r.id,
                "eps": r.eps,
                "paciente": r.paciente,
                "codigo": r.codigo_glosa,
                "valor": r.valor_objetado,
                "estado": r.estado,
                "creado": r.creado_en.isoformat() if r.creado_en else None,
            }
            for r in resultados
        ]

    def actualizar_estado(
        self, glosa_id: int, nuevo_estado: str, responsable: str = None
    ) -> Optional[GlosaRecord]:
        glosa = self.obtener_por_id(glosa_id)
        if glosa:
            glosa.estado = nuevo_estado
            # Si es un veredicto final de la EPS, queda en los dos campos:
            # media plataforma lee `estado` y la otra media `decision_eps`.
            sellar_veredicto_eps(glosa, nuevo_estado)
            if responsable:
                glosa.responsable = responsable
            self.db.commit()
            self.db.refresh(glosa)
        return glosa

    def listar_todos(self) -> list[GlosaRecord]:
        return self.db.query(GlosaRecord).order_by(GlosaRecord.creado_en.desc()).all()

    def semaforo_counts(self) -> dict:
        """Cuenta glosas agrupadas por color de semáforo (columna prioridad)."""
        resultados = (
            self.db.query(
                GlosaRecord.prioridad,
                func.count(GlosaRecord.id),
            )
            .filter(GlosaRecord.estado.notin_(["LEVANTADA", "CONCILIADA", "ACEPTADA"]))
            .group_by(GlosaRecord.prioridad)
            .all()
        )
        base = {"VERDE": 0, "AMARILLO": 0, "ROJO": 0, "NEGRO": 0}
        for color, cnt in resultados:
            if color in base:
                base[color] = int(cnt or 0)
        return base

    def listar_por_gestor(
        self,
        gestor_email: str,
        gestor_nombre: Optional[str] = None,
        limit: int = 200,
        emails_equipo: Optional[list[str]] = None,
    ) -> list[GlosaRecord]:
        """Glosas asignadas a un gestor o a su equipo completo.

        De quién son: `_condiciones_de_gestor` (la regla estricta, con el
        equipo, PN-70).

        Cuando emails_equipo se pasa (ej. EQUIPO_ASEGURADORAS con 4 correos),
        la consulta agrupa las asignaciones de todos esos correos en una
        sola vista compartida.
        """
        from sqlalchemy import or_

        condiciones = self._condiciones_de_gestor(gestor_email, gestor_nombre, emails_equipo)
        return (
            self.db.query(GlosaRecord)
            .filter(or_(*condiciones), _NO_OCULTA_POR_DUPLICADA)
            .order_by(*orden_abiertas_primero())
            .limit(limit)
            .all()
        )

    def gemelas_cerradas_de(self, glosas: list[GlosaRecord], *filtros) -> list[GlosaRecord]:
        """Las gemelas ya cerradas de las abiertas de la lista, que no vinieron en ella.

        Revisión en contra del 24-10-2026. «Mis glosas» deduplica por (factura,
        código, CUPS, etapa) y deja la versión cerrada, para que una fila vieja
        de antes del arreglo contra duplicados no salga en Pendientes. Con las
        abiertas primero y el tope, la gemela cerrada podía quedar por fuera del
        corte y el deduplicado no tenía con qué compararla. Una sola consulta
        por las facturas de las abiertas; `filtros` son los de la lista (de
        quién son), para no traer glosas de otro gestor.
        """
        from sqlalchemy import or_

        def clave(g: GlosaRecord) -> tuple[str, str, str, str]:
            return (
                (g.factura or "").strip().upper(),
                (g.codigo_glosa or "").strip().upper(),
                (getattr(g, "cups_servicio", None) or "").strip().upper(),
                (g.etapa or "").strip().upper(),
            )

        abiertas = [g for g in glosas if le_falta_contestar(g) and g.factura]
        if not abiertas:
            return []
        claves = {clave(g) for g in abiertas}
        ya = {g.id for g in glosas}
        facturas = sorted({g.factura for g in abiertas})
        extra: list[GlosaRecord] = []
        for i in range(0, len(facturas), 500):
            q = self.db.query(GlosaRecord).filter(
                GlosaRecord.factura.in_(facturas[i : i + 500]),
                or_(
                    GlosaRecord.estado.in_(ESTADOS_YA_NO_PENDIENTES),
                    GlosaRecord.workflow_state.in_(ESTADOS_YA_NO_PENDIENTES),
                ),
                *filtros,
            )
            extra += [g for g in q.all() if g.id not in ya and clave(g) in claves]
        return extra

    def contar_por_gestor(
        self,
        gestor_email: str,
        gestor_nombre: Optional[str] = None,
        emails_equipo: Optional[list[str]] = None,
    ) -> int:
        """Cuántas glosas tiene asignadas en total (sin el tope de la lista),
        para que la pantalla diga si le falta mostrar algunas."""
        from sqlalchemy import or_

        condiciones = self._condiciones_de_gestor(gestor_email, gestor_nombre, emails_equipo)
        return (
            self.db.query(GlosaRecord).filter(or_(*condiciones), _NO_OCULTA_POR_DUPLICADA).count()
        )

    def _condiciones_de_gestor(
        self,
        gestor_email: str,
        gestor_nombre: Optional[str],
        emails_equipo: Optional[list[str]],
    ) -> list:
        """De quién son las glosas en «Mis glosas», «Mi día» y la Bandeja.

        PN-70 (Yesid, 20-11-2026, a P-237: «Estricta, con el equipo»): la regla
        estricta de «Radicar respuestas» (PN-65, `asignacion_de_facturas`), con
        el equipo. La glosa es del usuario si su correo es el de él o el de
        alguien de su equipo; o, si no tiene correo, si su gestor es exactamente
        el nombre de él o el de alguien de su equipo (sin mayúsculas ni espacios
        de más).

        Antes contaban también los parecidos: el gestor que «contenía» el nombre
        del usuario o el comienzo de su correo. Con un comienzo corto o común,
        eso le traía glosas de otra persona: en la prueba de F0 del 20-11,
        «gestor@…» veía las de «OTRA GESTORA DE PRUEBA»."""
        from app.models.db import UsuarioRecord
        from app.services.asignacion_de_facturas import condicion_de

        propio = (gestor_email or "").strip().lower()
        correos = [propio] + [(e or "").strip().lower() for e in (emails_equipo or [])]
        del_equipo = sorted({c for c in correos if c and c != propio})
        nombres = [gestor_nombre]
        if del_equipo:
            nombres += [
                n
                for (n,) in self.db.query(UsuarioRecord.nombre).filter(
                    func.lower(func.trim(UsuarioRecord.email)).in_(del_equipo)
                )
            ]
        return [condicion_de(self.db, correos, nombres)]

    def emails_del_mismo_equipo(self, equipo: Optional[str]) -> list[str]:
        """Retorna la lista de emails de todos los usuarios de un equipo dado."""
        if not equipo:
            return []
        from app.models.db import UsuarioRecord as _UR

        usuarios = self.db.query(_UR).filter(_UR.equipo == equipo).all()
        return [u.email for u in usuarios if u.email]
