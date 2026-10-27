from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import or_
from sqlalchemy.orm import Session
from sqlalchemy.sql import func
from app.models.db import GlosaRecord
from app.models.schemas import AnalyticsResult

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
                GlosaRecord.estado.in_(ESTADOS_RESPONDIDOS),
                GlosaRecord.workflow_state.in_(ESTADOS_RESPONDIDOS),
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

# Lo que «Mis glosas» cuenta como ya respondido (la pestaña «Respondidas» y el
# deduplicado de app/api/routers/glosas.py usan los mismos tres).
ESTADOS_RESPONDIDOS = ("RESPONDIDA", "CONCILIADA", "LEVANTADA")


def _inicio_del_dia_en_utc(dia):
    """Las 00:00 de ese día en Bogotá, en UTC y sin zona (como se guarda
    creado_en en SQLite). 00:00 de Bogotá son las 05:00 UTC."""
    from datetime import datetime as _dt, timezone as _tz

    from app.core.tz import TZ_BOGOTA

    return (
        _dt(dia.year, dia.month, dia.day, tzinfo=TZ_BOGOTA).astimezone(_tz.utc).replace(tzinfo=None)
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
                pass
        if fecha_hasta:
            try:
                # Ronda 30: inclusive del día completo (antes excluía 'hasta').
                d = _dt.strptime(fecha_hasta, "%Y-%m-%d") + _td(days=1)
                q = q.filter(GlosaRecord.creado_en < _inicio_del_dia_en_utc(d))
            except ValueError:
                pass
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
        """Analítica agregada últimos N días:
        - top EPS por valor y cantidad
        - tasa de éxito por código de glosa
        - tasa de éxito por tipo
        - distribución por día de la semana
        - recomendaciones automáticas
        """
        from datetime import datetime, timedelta
        from sqlalchemy import case

        desde = datetime.now() - timedelta(days=ventana_dias)

        # Top EPS glosadoras
        top_eps = (
            self.db.query(
                GlosaRecord.eps,
                func.count(GlosaRecord.id).label("cnt"),
                func.sum(GlosaRecord.valor_objetado).label("obj"),
                func.sum(GlosaRecord.valor_aceptado).label("acept"),
            )
            .filter(GlosaRecord.creado_en >= desde)
            .group_by(GlosaRecord.eps)
            .order_by(func.sum(GlosaRecord.valor_objetado).desc())
            .limit(10)
            .all()
        )
        top_eps_data = []
        for r in top_eps:
            obj = float(r.obj or 0)
            ace = float(r.acept or 0)
            recuperado = obj - ace
            exito = (recuperado / obj * 100) if obj > 0 else 0
            top_eps_data.append(
                {
                    "eps": r.eps or "—",
                    "glosas": int(r.cnt or 0),
                    "objetado": obj,
                    "aceptado": ace,
                    "recuperado": recuperado,
                    "tasa_exito": round(exito, 1),
                }
            )

        # Tasa de éxito por código de glosa (top 15 por volumen)
        por_codigo = (
            self.db.query(
                GlosaRecord.codigo_glosa,
                func.count(GlosaRecord.id).label("cnt"),
                func.sum(GlosaRecord.valor_objetado).label("obj"),
                func.sum(GlosaRecord.valor_aceptado).label("acept"),
            )
            .filter(GlosaRecord.creado_en >= desde)
            .filter(GlosaRecord.codigo_glosa.isnot(None))
            .group_by(GlosaRecord.codigo_glosa)
            .order_by(func.count(GlosaRecord.id).desc())
            .limit(15)
            .all()
        )
        codigos_data = []
        for r in por_codigo:
            obj = float(r.obj or 0)
            ace = float(r.acept or 0)
            rec = obj - ace
            exito = (rec / obj * 100) if obj > 0 else 0
            codigos_data.append(
                {
                    "codigo": r.codigo_glosa,
                    "glosas": int(r.cnt or 0),
                    "objetado": obj,
                    "recuperado": rec,
                    "tasa_exito": round(exito, 1),
                }
            )

        # Éxito por tipo (prefijo 2 letras)
        tipo_case = case(
            (GlosaRecord.codigo_glosa.like("TA%"), "TARIFAS"),
            (GlosaRecord.codigo_glosa.like("SO%"), "SOPORTES"),
            (GlosaRecord.codigo_glosa.like("AU%"), "AUTORIZACIÓN"),
            (GlosaRecord.codigo_glosa.like("CO%"), "COBERTURA"),
            (GlosaRecord.codigo_glosa.like("PE%"), "PERTINENCIA"),
            (GlosaRecord.codigo_glosa.like("FA%"), "FACTURACIÓN"),
            (GlosaRecord.codigo_glosa.like("IN%"), "INSUMOS"),
            (GlosaRecord.codigo_glosa.like("ME%"), "MEDICAMENTOS"),
            (GlosaRecord.codigo_glosa.like("CL%"), "CLÍNICO"),
            else_="OTROS",
        )
        por_tipo = (
            self.db.query(
                tipo_case.label("tipo"),
                func.count(GlosaRecord.id).label("cnt"),
                func.sum(GlosaRecord.valor_objetado).label("obj"),
                func.sum(GlosaRecord.valor_aceptado).label("acept"),
            )
            .filter(GlosaRecord.creado_en >= desde)
            .group_by(tipo_case)
            .all()
        )
        tipos_data = []
        for r in por_tipo:
            obj = float(r.obj or 0)
            ace = float(r.acept or 0)
            rec = obj - ace
            exito = (rec / obj * 100) if obj > 0 else 0
            tipos_data.append(
                {
                    "tipo": r.tipo,
                    "glosas": int(r.cnt or 0),
                    "objetado": obj,
                    "recuperado": rec,
                    "tasa_exito": round(exito, 1),
                }
            )
        tipos_data.sort(key=lambda x: x["objetado"], reverse=True)

        # Totales de la ventana
        totales_q = (
            self.db.query(
                func.count(GlosaRecord.id),
                func.sum(GlosaRecord.valor_objetado),
                func.sum(GlosaRecord.valor_aceptado),
            )
            .filter(GlosaRecord.creado_en >= desde)
            .first()
        )
        total_cnt = int(totales_q[0] or 0)
        total_obj = float(totales_q[1] or 0)
        total_ace = float(totales_q[2] or 0)
        total_rec = total_obj - total_ace
        tasa_global = round((total_rec / total_obj * 100) if total_obj > 0 else 0, 1)

        # Recomendaciones automáticas (simples)
        recomendaciones = []
        if top_eps_data:
            peor = min(top_eps_data, key=lambda x: x["tasa_exito"])
            if peor["tasa_exito"] < 50 and peor["glosas"] >= 3:
                recomendaciones.append(
                    f"Baja tasa de éxito con {peor['eps']} ({peor['tasa_exito']}%). "
                    "Revisar plantillas y contrato vigente."
                )
            mayor = top_eps_data[0]
            recomendaciones.append(
                f"{mayor['eps']} concentra ${mayor['objetado']:,.0f} objetados "
                f"({mayor['glosas']} glosas). Priorizar gestor senior."
            )
        if codigos_data:
            codigo_critico = min(
                [c for c in codigos_data if c["glosas"] >= 3] or codigos_data,
                key=lambda x: x["tasa_exito"],
            )
            if codigo_critico["tasa_exito"] < 50:
                recomendaciones.append(
                    f"Código {codigo_critico['codigo']}: tasa {codigo_critico['tasa_exito']}% "
                    f"en {codigo_critico['glosas']} casos. Reforzar argumentación."
                )
        if tipos_data:
            mejor_tipo = max(tipos_data, key=lambda x: x["tasa_exito"])
            if mejor_tipo["tasa_exito"] > 70 and mejor_tipo["glosas"] >= 3:
                recomendaciones.append(
                    f"Tipo {mejor_tipo['tipo']}: excelente tasa ({mejor_tipo['tasa_exito']}%). "
                    "Mantener flujo actual."
                )
        if total_cnt == 0:
            recomendaciones.append(
                "Sin datos suficientes en la ventana seleccionada. "
                "Amplía el rango o importa más glosas."
            )

        # Distribución día de la semana (0=lunes). SQLite y PostgreSQL
        # no comparten función — iteramos en Python sobre las fechas.
        dias_labels = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
        dias_counts = [0] * 7
        try:
            fechas = (
                self.db.query(GlosaRecord.creado_en).filter(GlosaRecord.creado_en >= desde).all()
            )
            for (f,) in fechas:
                if f:
                    # Python weekday: 0=Monday, 6=Sunday — coincide con dias_labels
                    dias_counts[f.weekday()] += 1
        except Exception:  # nosec - mejor zeros que romper el endpoint
            pass

        return {
            "ventana_dias": ventana_dias,
            "totales": {
                "glosas": total_cnt,
                "objetado": total_obj,
                "aceptado": total_ace,
                "recuperado": total_rec,
                "tasa_exito": tasa_global,
            },
            "top_eps": top_eps_data,
            "por_codigo": codigos_data,
            "por_tipo": tipos_data,
            "por_dia_semana": {"labels": dias_labels, "counts": dias_counts},
            "recomendaciones": recomendaciones,
        }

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

        Lo vencido va **primero**: `dias_restantes` ascendente pone los
        números negativos arriba, que es donde tienen que estar.
        """
        from app.services.motor_vencimientos import ESTADOS_CERRADOS

        return (
            self.db.query(GlosaRecord)
            .filter(
                GlosaRecord.dias_restantes.isnot(None),
                GlosaRecord.dias_restantes <= dias_limite,
                # Antes solo excluía LEVANTADA; una glosa ACEPTADA o
                # CONCILIADA tampoco compite contra el reloj, y alertar
                # sobre ella es el ruido que hace ignorar las que sí importan.
                GlosaRecord.estado.notin_(ESTADOS_CERRADOS),
            )
            .order_by(GlosaRecord.dias_restantes.asc())
            .all()
        )

    def analytics(self) -> AnalyticsResult:
        from datetime import date

        from app.core.tz import ahora_bogota

        # 24-10-2026, inventario con evidencia: el mes se filtraba con
        # extract(year/month) sobre creado_en. Con la función sobre la columna
        # el índice de fecha no sirve, y cada pantalla abierta recorría todas
        # las glosas cada 30 s. Ahora es un rango, que sí usa el índice, y es
        # el mes de Colombia: una glosa de las 8 p. m. del último día ya no
        # cuenta para el mes siguiente (creado_en se guarda en hora universal).
        hoy = ahora_bogota().date()
        primero = date(hoy.year, hoy.month, 1)
        siguiente = date(hoy.year + (hoy.month == 12), hoy.month % 12 + 1, 1)

        stats = (
            self.db.query(
                func.count(GlosaRecord.id),
                func.sum(GlosaRecord.valor_objetado),
                func.sum(GlosaRecord.valor_aceptado),
            )
            .filter(
                GlosaRecord.creado_en >= _inicio_del_dia_en_utc(primero),
                GlosaRecord.creado_en < _inicio_del_dia_en_utc(siguiente),
            )
            .first()
        )

        total = stats[0] or 0
        v_objetado = float(stats[1] or 0)
        v_aceptado = float(stats[2] or 0)
        v_recuperado = v_objetado - v_aceptado

        return AnalyticsResult(
            glosas_mes=total,
            valor_objetado_mes=v_objetado,
            valor_recuperado_mes=v_recuperado,
            tasa_exito_pct=round((v_recuperado / v_objetado * 100) if v_objetado > 0 else 0, 1),
        )

    def metrics(self) -> dict:
        by_eps = (
            self.db.query(
                GlosaRecord.eps,
                func.count(GlosaRecord.id),
                func.sum(GlosaRecord.valor_objetado),
                func.sum(GlosaRecord.valor_aceptado),
            )
            .group_by(GlosaRecord.eps)
            .all()
        )

        by_estado = (
            self.db.query(
                GlosaRecord.estado,
                func.count(GlosaRecord.id),
            )
            .group_by(GlosaRecord.estado)
            .all()
        )

        # Métricas por tipo de glosa (basado en prefijo del código)
        from sqlalchemy import case

        tipo_cases = case(
            (GlosaRecord.codigo_glosa.like("TA%"), "TARIFA"),
            (GlosaRecord.codigo_glosa.like("SO%"), "SOPORTES"),
            (GlosaRecord.codigo_glosa.like("AU%"), "AUTORIZACION"),
            (GlosaRecord.codigo_glosa.like("CO%"), "COBERTURA"),
            (GlosaRecord.codigo_glosa.like("PE%"), "PERTINENCIA"),
            (GlosaRecord.codigo_glosa.like("FA%"), "FACTURACION"),
            (GlosaRecord.codigo_glosa.like("IN%"), "INSUMOS"),
            (GlosaRecord.codigo_glosa.like("ME%"), "MEDICAMENTOS"),
            else_="OTROS",
        )

        by_tipo = (
            self.db.query(
                tipo_cases.label("tipo"),
                func.count(GlosaRecord.id),
                func.sum(GlosaRecord.valor_objetado),
            )
            .group_by(tipo_cases)
            .all()
        )

        return {
            "by_eps": [
                {"eps": r[0], "count": r[1], "obj": float(r[2] or 0), "acept": float(r[3] or 0)}
                for r in by_eps
            ],
            "by_estado": [{"estado": r[0], "count": r[1]} for r in by_estado],
            "by_tipo": [{"tipo": r[0], "count": r[1], "obj": float(r[2] or 0)} for r in by_tipo],
        }

    def tendencias_mensuales(self, meses: int = 6) -> list:
        """Obtiene tendencias de los últimos N meses"""
        from datetime import datetime, timedelta

        from app.core.tz import TZ_BOGOTA, a_utc

        desde = datetime.now() - timedelta(days=meses * 30)

        # Revisión en contra del 24-10-2026: el mes es el de Colombia, como en
        # la tarjeta del mes (analytics). Con extract() sobre creado_en, que se
        # guarda en hora universal, una glosa de las 10 p. m. del último día
        # caía en el mes siguiente y la gráfica no cuadraba con la tarjeta. Se
        # agrupa aquí y no en la base para que sirva igual en SQLite y en
        # PostgreSQL; son tres columnas de los últimos meses.
        filas = (
            self.db.query(
                GlosaRecord.creado_en, GlosaRecord.valor_objetado, GlosaRecord.valor_aceptado
            )
            .filter(GlosaRecord.creado_en >= desde)
            .all()
        )
        por_mes: dict[str, list[float]] = {}
        for creado, obj, acept in filas:
            if creado is None:
                continue
            mes = a_utc(creado).astimezone(TZ_BOGOTA).strftime("%Y-%m")
            suma = por_mes.setdefault(mes, [0, 0.0, 0.0])
            suma[0] += 1
            suma[1] += float(obj or 0)
            suma[2] += float(acept or 0)

        return [
            {
                "mes": mes,
                "count": n,
                "objetado": obj,
                "aceptado": acept,
                "recuperado": obj - acept,
            }
            for mes, (n, obj, acept) in sorted(por_mes.items())
        ]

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

        Matches, en orden:
        - glosa.auditor_email == gestor_email (o cualquiera de emails_equipo)
        - glosa.gestor_nombre ILIKE '%<nombre del usuario>%'
        - glosa.gestor_nombre ILIKE '%<prefijo-email>%' (fallback para cada email)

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

        def es_cerrada(g: GlosaRecord) -> bool:
            return (g.estado or "").upper() in ESTADOS_RESPONDIDOS or (
                g.workflow_state or ""
            ).upper() in ESTADOS_RESPONDIDOS

        abiertas = [g for g in glosas if not es_cerrada(g) and g.factura]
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
                    GlosaRecord.estado.in_(ESTADOS_RESPONDIDOS),
                    GlosaRecord.workflow_state.in_(ESTADOS_RESPONDIDOS),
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

    @staticmethod
    def _condiciones_de_gestor(
        gestor_email: str, gestor_nombre: Optional[str], emails_equipo: Optional[list[str]]
    ) -> list:
        condiciones = []
        # Incluir el email del usuario + todos los emails del equipo
        emails_a_incluir = [gestor_email]
        if emails_equipo:
            for e in emails_equipo:
                if e and e != gestor_email:
                    emails_a_incluir.append(e)
        condiciones.append(GlosaRecord.auditor_email.in_(emails_a_incluir))
        if gestor_nombre:
            condiciones.append(GlosaRecord.gestor_nombre.ilike(f"%{gestor_nombre.strip()}%"))
        # Fallback: prefijo de cada email del equipo
        for e in emails_a_incluir:
            prefijo = e.split("@")[0] if "@" in e else e
            condiciones.append(GlosaRecord.gestor_nombre.ilike(f"%{prefijo}%"))
        return condiciones

    def emails_del_mismo_equipo(self, equipo: Optional[str]) -> list[str]:
        """Retorna la lista de emails de todos los usuarios de un equipo dado."""
        if not equipo:
            return []
        from app.models.db import UsuarioRecord as _UR

        usuarios = self.db.query(_UR).filter(_UR.equipo == equipo).all()
        return [u.email for u in usuarios if u.email]
