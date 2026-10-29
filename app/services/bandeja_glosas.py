"""La bandeja de glosas de la página nueva (29-10-2026).

Yesid, 29-10-2026, sobre la bandeja de las maquetas: «no es solo rediseño
visual […] esto es un esquema totalmente diferente mas completo ya que trae
hasta el nombre del usuario el tipo de procedimiento y hasta el pdf de soporte
para volver a subirlo a la entidad». Plan: `docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`,
etapa 3.

* `lista`: la lista de la izquierda, por páginas, con una consulta para las
  glosas y otra para sus conceptos (sin consultas dentro de bucles). No carga
  el escrito de cada glosa; solo el de las que tienen veredicto, para comprobar
  su huella.
* `ficha`: todo lo de una glosa para el panel de la derecha. Nada aquí llama
  a la IA: se muestra lo que el motor ya escribió y calificó.
* `documento_del_paciente`: el documento, leído del RIPS de la factura en Y:
  al abrir la ficha, sin guardarlo (P-151, lo propuso Claude).

Lo que no se sabe se dice: el facturado solo existe para la factura completa
y solo si vino en las hojas I/R; nunca se pinta lo objetado como facturado
(lección del 17-09-2026, `test_el_panel_dice_cuando_el_facturado_es_supuesto`).
"""

from __future__ import annotations

import re
import threading
from html import unescape
from typing import Any, Optional

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session, load_only

from app.models.db import (
    ROL_COORDINADOR,
    ROL_SUPER_ADMIN,
    ROL_VIEWER,
    ConceptoGlosaRecord,
    GlosaRecord,
    UsuarioRecord,
)
from app.services import veredicto_guardado

#: Qué es trabajo abierto: la MISMA regla de «Mi día» (app/services/mi_dia.py,
#: `_cerrada`), para que las dos pantallas no digan cosas distintas. Una glosa
#: analizada pero sin radicar sigue abierta: el gestor todavía tiene que
#: revisar el escrito y subirlo, y ahí es donde importa el LISTO / NO LISTO.
from app.services.mi_dia import ESTADOS_CERRADOS, WORKFLOW_CERRADOS  # noqa: E402

POR_PAGINA_MAX = 100

_COLUMNAS_LISTA = (
    GlosaRecord.id,
    GlosaRecord.factura,
    GlosaRecord.numero_radicado,
    GlosaRecord.consecutivo_dgh,
    GlosaRecord.eps,
    GlosaRecord.tercero_nombre,
    GlosaRecord.eps_codigo,
    GlosaRecord.tercero_nit,
    GlosaRecord.paciente,
    GlosaRecord.codigo_glosa,
    GlosaRecord.cups_servicio,
    GlosaRecord.servicio_descripcion,
    GlosaRecord.valor_objetado,
    GlosaRecord.valor_aceptado,
    GlosaRecord.estado,
    GlosaRecord.workflow_state,
    GlosaRecord.etapa,
    GlosaRecord.dias_restantes,
    GlosaRecord.fecha_vencimiento,
    GlosaRecord.fecha_recepcion,
    GlosaRecord.fecha_radicacion_factura,
    GlosaRecord.fecha_documento_dgh,
    GlosaRecord.creado_en,
    GlosaRecord.gestor_nombre,
    GlosaRecord.responsable,
    GlosaRecord.auditor_email,
    GlosaRecord.veredicto_radicar,
    GlosaRecord.confianza_score,
    GlosaRecord.confianza_nivel,
)


class GlosaNoEncontrada(LookupError):
    pass


def es_coordinacion(usuario: UsuarioRecord) -> bool:
    return (usuario.rol or "") in (ROL_SUPER_ADMIN, ROL_COORDINADOR)


def _paciente(usuario: UsuarioRecord, glosa) -> tuple[Optional[str], bool]:
    """El nombre del paciente con la regla de hoy (E00, Ley 1581/2012):
    coordinación ve todo, el VIEWER nunca, el gestor lo suyo y lo sin asignar.
    Devuelve (lo que se muestra, si se ve completo)."""
    from app.api.routers.glosas import _paciente_visible, _puede_ver_paciente

    return _paciente_visible(usuario, glosa), _puede_ver_paciente(usuario, glosa)


def _entidad(glosa) -> str:
    try:
        from app.services.resolver_entidad import resolver_entidad_mostrar

        return resolver_entidad_mostrar(glosa.eps, glosa.tercero_nombre, glosa.eps_codigo) or (
            glosa.eps or ""
        )
    except Exception:  # noqa: BLE001 — sin el resolvedor, el nombre guardado
        return glosa.eps or ""


def _dias(glosa) -> Optional[int]:
    from app.services.vencimiento_dinamico import dias_vivos

    return dias_vivos(glosa)


def _iso(v) -> Optional[str]:
    return v.isoformat() if v is not None and hasattr(v, "isoformat") else (str(v) if v else None)


def _filtro_de_quien(db: Session, usuario: UsuarioRecord):
    """Las glosas del gestor (o de su equipo), con la misma regla de «Mis
    glosas» (`GlosaRepository._condiciones_de_gestor`)."""
    from app.repositories.glosa_repository import GlosaRepository

    repo = GlosaRepository(db)
    equipo = repo.emails_del_mismo_equipo(getattr(usuario, "equipo", None))
    return or_(
        *repo._condiciones_de_gestor(usuario.email, getattr(usuario, "nombre", None), equipo)
    )


def lista(
    db: Session,
    usuario: UsuarioRecord,
    *,
    alcance: str = "mias",
    vista: str = "abiertas",
    entidad: str = "",
    estado: str = "",
    veredicto: str = "",
    q: str = "",
    pagina: int = 1,
    por_pagina: int = 30,
) -> dict:
    """La lista de la bandeja (P-149, lo propuso Claude): el gestor ve lo suyo
    abierto, ordenado por vencimiento; coordinación puede ver todo. El VIEWER
    ve todas, sin el nombre de los pacientes."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA

    por_pagina = max(5, min(int(por_pagina or 30), POR_PAGINA_MAX))
    pagina = max(1, int(pagina or 1))
    query = (
        db.query(GlosaRecord).options(load_only(*_COLUMNAS_LISTA)).filter(_NO_OCULTA_POR_DUPLICADA)
    )

    ve_todas = es_coordinacion(usuario) or usuario.rol == ROL_VIEWER
    if alcance != "todas" or not ve_todas:
        if usuario.rol != ROL_VIEWER:
            query = query.filter(_filtro_de_quien(db, usuario))
        alcance = "mias" if usuario.rol != ROL_VIEWER else "todas"

    # Un estado vacío NO es cerrado (como en Mi día). En SQL, «vacío IN (…)» no
    # da ni sí ni no, y con el NOT de «abiertas» la glosa se perdía: por eso
    # cada lado exige que el campo tenga valor.
    cerrada = or_(
        and_(GlosaRecord.estado.isnot(None), GlosaRecord.estado.in_(sorted(ESTADOS_CERRADOS))),
        and_(
            GlosaRecord.workflow_state.isnot(None),
            GlosaRecord.workflow_state.in_(sorted(WORKFLOW_CERRADOS)),
        ),
    )
    if vista == "abiertas":
        query = query.filter(~cerrada)
    elif vista == "cerradas":
        query = query.filter(cerrada)
    if entidad.strip():
        patron = f"%{entidad.strip()}%"
        query = query.filter(
            or_(GlosaRecord.eps.ilike(patron), GlosaRecord.tercero_nombre.ilike(patron))
        )
    if estado.strip():
        query = query.filter(GlosaRecord.estado == estado.strip().upper())
    if veredicto in (veredicto_guardado.LISTO, veredicto_guardado.NO_LISTO):
        query = query.filter(GlosaRecord.veredicto_radicar == veredicto)
    elif veredicto == "SIN":
        query = query.filter(GlosaRecord.veredicto_radicar.is_(None))
    if q.strip():
        patron = f"%{q.strip()}%"
        condiciones = [
            GlosaRecord.factura.ilike(patron),
            GlosaRecord.numero_radicado.ilike(patron),
            GlosaRecord.consecutivo_dgh.ilike(patron),
        ]
        # Buscar por paciente no se le deja al VIEWER: el nombre no lo ve.
        if usuario.rol != ROL_VIEWER:
            condiciones.append(GlosaRecord.paciente.ilike(patron))
        query = query.filter(or_(*condiciones))

    total = query.count()
    filas = (
        # Lo que más pronto vence, arriba: el plazo corre desde la recepción
        # de la glosa (o, sin ella, desde la radicación de la factura), como
        # lo cuenta `vencimiento_dinamico.dias_vivos`.
        query.order_by(
            GlosaRecord.fecha_recepcion.is_(None),
            GlosaRecord.fecha_recepcion.asc(),
            GlosaRecord.fecha_radicacion_factura.is_(None),
            GlosaRecord.fecha_radicacion_factura.asc(),
            GlosaRecord.id.desc(),
        )
        .offset((pagina - 1) * por_pagina)
        .limit(por_pagina)
        .all()
    )
    ids = [g.id for g in filas]

    # Los conceptos de la página, en UNA consulta.
    conceptos: dict[int, list[ConceptoGlosaRecord]] = {}
    if ids:
        for c in (
            db.query(ConceptoGlosaRecord)
            .options(
                load_only(
                    ConceptoGlosaRecord.glosa_id,
                    ConceptoGlosaRecord.codigo_glosa,
                    ConceptoGlosaRecord.cups_codigo,
                    ConceptoGlosaRecord.cups_descripcion,
                    ConceptoGlosaRecord.valor_objetado,
                )
            )
            .filter(ConceptoGlosaRecord.glosa_id.in_(ids))
            .order_by(ConceptoGlosaRecord.id)
            .all()
        ):
            conceptos.setdefault(c.glosa_id, []).append(c)

    # La huella del escrito, solo de las que tienen veredicto, en UNA consulta.
    con_veredicto = [g.id for g in filas if g.veredicto_radicar]
    huellas: dict[int, str] = {}
    escritos: dict[int, str] = {}
    if con_veredicto:
        for gid, dictamen, h in db.query(
            GlosaRecord.id, GlosaRecord.dictamen, GlosaRecord.veredicto_huella
        ).filter(GlosaRecord.id.in_(con_veredicto)):
            escritos[gid] = dictamen
            huellas[gid] = h

    items = []
    for g in filas:
        cs = conceptos.get(g.id, [])
        primero = cs[0] if cs else None
        nombre, completo = _paciente(usuario, g)
        ver = g.veredicto_radicar
        if ver and huellas.get(g.id) != veredicto_guardado.huella(escritos.get(g.id)):
            ver = veredicto_guardado.ESCRITO_CAMBIO
        items.append(
            {
                "id": g.id,
                "factura": g.factura,
                "radicado": g.numero_radicado,
                "consecutivo_dgh": g.consecutivo_dgh,
                "entidad": _entidad(g),
                "nit": g.tercero_nit,
                "paciente": nombre,
                "paciente_completo": completo,
                "codigo": (g.codigo_glosa or (primero.codigo_glosa if primero else None)),
                "conceptos": len(cs),
                "cups": g.cups_servicio or (primero.cups_codigo if primero else None),
                "servicio": g.servicio_descripcion
                or (primero.cups_descripcion if primero else None),
                "valor_objetado": float(g.valor_objetado or 0),
                "valor_aceptado": float(g.valor_aceptado or 0),
                "estado": g.estado,
                "etapa": g.etapa,
                "dias": _dias(g),
                "fecha_vencimiento": _iso(g.fecha_vencimiento),
                "responsable": g.gestor_nombre or g.responsable or g.auditor_email,
                "veredicto": ver or veredicto_guardado.SIN_CALIFICAR,
                "confianza": g.confianza_score,
            }
        )
    return {
        "items": items,
        "total": total,
        "pagina": pagina,
        "por_pagina": por_pagina,
        "alcance": alcance,
        "vista": vista,
        "puede_ver_todas": ve_todas,
    }


def _texto_plano(html: str) -> str:
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html or "")
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", unescape(t)).strip()


def ficha(db: Session, usuario: UsuarioRecord, glosa_id: int) -> dict:
    """Todo lo de una glosa para el panel de la derecha."""
    g = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if g is None or (g.estado or "") == "DUPLICADA_OCULTA":
        raise GlosaNoEncontrada("Esa glosa no existe.")
    nombre, completo = _paciente(usuario, g)
    cs = (
        db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == g.id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )
    if cs:
        conceptos = [
            {
                "codigo": c.codigo_glosa,
                "nombre": c.nombre_glosa,
                "cups": c.cups_codigo,
                "servicio": c.cups_descripcion,
                "valor_objetado": float(c.valor_objetado or 0),
                "motivo_entidad": c.observacion_eps,
            }
            for c in cs
        ]
    else:
        from app.utils.parsers_glosa import _extraer_motivo_glosa

        motivo = (
            _extraer_motivo_glosa(g.texto_glosa_original or "") if g.texto_glosa_original else None
        )
        conceptos = [
            {
                "codigo": g.codigo_glosa,
                "nombre": g.concepto_glosa,
                "cups": g.cups_servicio,
                "servicio": g.servicio_descripcion,
                "valor_objetado": float(g.valor_objetado or 0),
                "motivo_entidad": motivo,
            }
        ]
    if g.fecha_objecion_eps:
        fecha_glosa, fuente_fecha = _iso(g.fecha_objecion_eps), "fecha de la objeción (hoja I/R)"
    elif g.fecha_recepcion:
        fecha_glosa, fuente_fecha = _iso(g.fecha_recepcion), "fecha de recepción de la glosa"
    else:
        fecha_glosa, fuente_fecha = None, None
    objetado = float(g.valor_objetado or 0)
    aceptado = float(g.valor_aceptado or 0)
    facturado = float(g.valor_factura or 0)
    texto = _texto_plano(g.dictamen or "")
    try:
        from app.services.normativa import extraer_citas

        normas = extraer_citas(texto) if texto else []
    except Exception:  # noqa: BLE001 — sin el extractor, sin etiquetas
        normas = []
    return {
        "id": g.id,
        "caso": {
            "factura": g.factura,
            "radicado": g.numero_radicado,
            "consecutivo_dgh": g.consecutivo_dgh,
            "entidad": _entidad(g),
            "entidad_completa": g.eps,
            "nit": g.tercero_nit,
            "paciente": nombre,
            "paciente_completo": completo,
            "etapa": g.etapa,
            "estado": g.estado,
            "codigo_respuesta": g.codigo_respuesta,
            "fecha_glosa": fecha_glosa,
            "fuente_fecha_glosa": fuente_fecha,
            "fecha_recepcion": _iso(g.fecha_recepcion),
            "fecha_radicacion_factura": _iso(g.fecha_radicacion_factura),
            "fecha_vencimiento": _iso(g.fecha_vencimiento),
            "dias": _dias(g),
            "responsable": g.gestor_nombre or g.responsable or g.auditor_email,
        },
        "valores": {
            "facturado": facturado if facturado > 0 else None,
            "fuente_facturado": "la factura completa, de la hoja I/R" if facturado > 0 else None,
            "objetado": objetado,
            "aceptado": aceptado,
            "en_disputa": round(max(objetado - aceptado, 0), 2),
            "recuperado": float(g.valor_recuperado or 0),
        },
        "conceptos": conceptos,
        "escrito": {
            "html": g.dictamen or "",
            "texto": texto,
            "generado_en": _iso(g.dictamen_generado_en),
            "normas": normas[:40],
        },
        "veredicto": dict(
            veredicto_guardado.leer(g),
            confianza=g.confianza_score,
            confianza_nivel=g.confianza_nivel,
        ),
    }


def soportes_de(factura: Optional[str]) -> dict:
    """Los PDF de la factura en Y:, del índice de soportes, sin reconstruirlo
    mientras el gestor espera y sin la ruta del disco (la pantalla abre cada
    uno con /soportes-auto/archivo, que ya pone sus candados)."""
    if not factura or len(factura.strip()) < 3:
        return {"soportes": [], "construyendo": False, "motivo": "La glosa no tiene factura."}
    try:
        from app.services.soportes_autodiscovery_service import get_indexer

        indexer = get_indexer()
        filas = indexer.lookup(factura, auto_rebuild=False) or []
        construyendo = bool(indexer.stats().get("construyendo"))
    except Exception as exc:  # noqa: BLE001 — sin índice, se dice
        return {
            "soportes": [],
            "construyendo": False,
            "motivo": f"No se pudo consultar el índice de soportes: {exc}",
        }
    return {
        "soportes": [
            {
                "nombre": s.get("nombre_archivo"),
                "tipo": s.get("tipo"),
                "tipo_codigo": s.get("tipo_codigo"),
                "kb": s.get("tamano_kb"),
                "mes": s.get("mes"),
                "anio": s.get("anio"),
            }
            for s in filas
        ],
        "construyendo": construyendo,
        "motivo": None
        if filas
        else (
            "El índice de soportes se está armando: todavía no se sabe."
            if construyendo
            else "No hay soportes de esta factura en el servidor de radicación (Y:)."
        ),
    }


#: Lo que se espera al RIPS en el share antes de decir que no respondió.
ESPERA_RIPS_S = 3.0


def documento_del_paciente(factura: Optional[str]) -> dict:
    """El documento del paciente, leído del RIPS de la factura en Y: (no se
    guarda). Si el RIPS es de otra factura, o no está, o no responde, lo dice."""
    from app.services.rips_fechas_atencion import cargar_json
    from app.services.soportes_autodiscovery_service import get_indexer, normalizar_factura

    if not factura:
        return {"documento": None, "problema": "La glosa no tiene factura."}
    try:
        filas = get_indexer().lookup(factura, auto_rebuild=False) or []
    except Exception:  # noqa: BLE001
        filas = []
    rips = next((s for s in filas if s.get("tipo") == "rips" and s.get("ruta")), None)
    if rips is None:
        return {
            "documento": None,
            "problema": "No hay RIPS de esta factura en el servidor de radicación.",
        }
    leido: list = []

    def _leer() -> None:
        leido.append(cargar_json(rips["ruta"]))

    hilo = threading.Thread(target=_leer, name="rips-documento", daemon=True)
    hilo.start()
    hilo.join(ESPERA_RIPS_S)
    if not leido:
        return {"documento": None, "problema": "El servidor de radicación no respondió a tiempo."}
    datos, problema = leido[0]
    if datos is None:
        return {"documento": None, "problema": problema}
    num = str(datos.get("numFactura") or "")
    if num and normalizar_factura(num) != normalizar_factura(factura):
        return {
            "documento": None,
            "problema": f"El RIPS que hay es de la factura {num}, no de esta.",
        }
    usuarios = datos.get("usuarios") or []
    documentos = []
    for u in usuarios if isinstance(usuarios, list) else []:
        if not isinstance(u, dict):
            continue
        numero = str(u.get("numDocumentoIdentificacion") or "").strip()
        if numero:
            documentos.append(
                f"{str(u.get('tipoDocumentoIdentificacion') or '').strip()} {numero}".strip()
            )
    if not documentos:
        return {"documento": None, "problema": "El RIPS no trae el documento del usuario."}
    return {
        "documento": ", ".join(dict.fromkeys(documentos)),
        "problema": None,
        "fuente": rips.get("nombre_archivo"),
    }


def puede_ver_paciente(usuario: UsuarioRecord, glosa: Any) -> bool:
    from app.api.routers.glosas import _puede_ver_paciente

    return bool(_puede_ver_paciente(usuario, glosa))


def glosa_o_error(db: Session, glosa_id: int) -> GlosaRecord:
    g = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if g is None or (g.estado or "") == "DUPLICADA_OCULTA":
        raise GlosaNoEncontrada("Esa glosa no existe.")
    return g
