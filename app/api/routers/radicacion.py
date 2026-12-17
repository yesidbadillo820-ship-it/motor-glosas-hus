"""Despacho de la radicación autónoma en portales (V3, Pilar 1).

Dos públicos, dos puertas:

  · EL AUDITOR (sesión normal) encola, mira la cola y resuelve las dudosas.
  · EL AGENTE DEL PC (token de agente) reclama filas y reporta lo que pasó
    en el portal. Nunca recibe credenciales: solo QUÉ radicar.

La decisión vive en `app/services/radicacion_eps.py`; aquí solo se recibe,
se valida y se responde. Arquitectura: docs/ARQUITECTURA_V3_PILAR1_RPA.md
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_auditor_o_superior
from app.api.routers.lotes import verificar_token_agente
from app.core.tz import a_utc
from app.database import get_db
from app.models.db import RAD_ESTADOS_VIVOS, GlosaRecord, RadicacionEpsRecord, UsuarioRecord
from app.services import asignacion_de_facturas as asignacion
from app.services import radicacion_eps as svc
from app.core.rate_limit import tope_por_minuto

router = APIRouter(prefix="/radicacion", tags=["radicacion-eps"])


# ── Lo que entra ────────────────────────────────────────────────────────
class EncolarIn(BaseModel):
    glosa_ids: list[int] = Field(..., min_length=1, max_length=500)
    trabajo_bot_id: Optional[int] = None


class ReclamarIn(BaseModel):
    portal: str = Field(..., min_length=2, max_length=60)
    equipo: str = Field(..., min_length=2, max_length=200)
    trabajo_bot_id: Optional[int] = None


class RadicadaIn(BaseModel):
    radicado_numero: str = Field(..., min_length=1, max_length=120)
    comprobante_ruta: str = Field(default="", max_length=500)
    comprobante_sha256: str = Field(default="", max_length=64)


class ErrorIn(BaseModel):
    error: str = Field(..., min_length=1, max_length=4000)


class VerificacionIn(BaseModel):
    quedo_radicada: bool
    radicado_numero: str = Field(default="", max_length=120)


class EnviarElCorreoIn(BaseModel):
    """PN-87: las facturas del correo (en el orden de la pantalla), el GI, si es la
    prueba al mismo buzón y si se confirmó el reenvío de algo que ya salió."""

    glosa_ids: list[int] = Field(..., min_length=1, max_length=500)
    consecutivo: str = Field(..., min_length=1, max_length=40)
    prueba: bool = False
    reenviar: bool = False
    #: 27-11-2026: las direcciones que el gestor dejó marcadas (sin ellas, todas), y
    #: que revisó las de un correo armado con la ficha de Cartera.
    para: Optional[list[str]] = Field(default=None, max_length=30)
    confirmo_direcciones: bool = False


# ── Lo que sale ─────────────────────────────────────────────────────────
class FilaDTO(BaseModel):
    id: int
    glosa_id: int
    eps: str = ""
    portal: str = ""
    estado: str = ""
    intentos: int = 0
    radicado_numero: str = ""
    comprobante_sha256: str = ""
    ultimo_error: str = ""
    creado_en: Optional[str] = None
    radicado_en: Optional[str] = None
    actor: str = ""


def _dto(f: RadicacionEpsRecord) -> FilaDTO:
    return FilaDTO(
        id=f.id,
        glosa_id=f.glosa_id,
        eps=f.eps or "",
        portal=f.portal or "",
        estado=f.estado or "",
        intentos=f.intentos or 0,
        radicado_numero=f.radicado_numero or "",
        comprobante_sha256=f.comprobante_sha256 or "",
        ultimo_error=(f.ultimo_error or "")[:400],
        # Con la zona (+00:00), para que el navegador no las corra 5 horas.
        creado_en=a_utc(f.creado_en).isoformat() if f.creado_en else None,
        radicado_en=a_utc(f.radicado_en).isoformat() if f.radicado_en else None,
        actor=f.actor or "",
    )


# ══ Puerta del auditor ══════════════════════════════════════════════════


@router.post("/encolar", summary="Mandar glosas al libro de radicación")
def encolar(
    body: EncolarIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """No abre ningún navegador: solo apunta qué hay que radicar.

    Lo que no pasa los escudos se devuelve rechazado CON SU MOTIVO — nada se
    cae en silencio. Los portales con captcha o token nacen en
    HUMANO_REQUERIDO: los hace una persona.

    20-11-2026 (PN-65/PN-66), Yesid: el gestor tiene que poder «enviar a
    radicación» sus respuestas. Antes era solo de coordinación; ahora el
    gestor manda las SUYAS (las que el libro de recepción le asignó) y las de
    otro gestor se le devuelven rechazadas con el motivo. Consulta no encola.
    """
    ids = list(dict.fromkeys(body.glosa_ids))
    suyas = asignacion.ids_suyos(db, current_user, ids)
    ajenas = [{"glosa_id": gid, "motivo": asignacion.NO_ES_SUYA} for gid in ids if gid not in suyas]
    parte = svc.encolar(
        db,
        [gid for gid in ids if gid in suyas],
        trabajo_bot_id=body.trabajo_bot_id,
        pedido_por=str(getattr(current_user, "email", "") or ""),
        rol=str(getattr(current_user, "rol", "") or ""),
    )
    parte["rechazadas"] = ajenas + parte["rechazadas"]
    return parte


@router.get("/cola", summary="Estado del libro de radicación")
def cola(
    estado: Optional[str] = Query(None),
    portal: Optional[str] = Query(None),
    limite: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    q = db.query(RadicacionEpsRecord)
    if not asignacion.ve_todo(current_user):
        # PN-65: el gestor ve en el libro solo las glosas que le asignaron.
        q = q.join(GlosaRecord, GlosaRecord.id == RadicacionEpsRecord.glosa_id)
        q = asignacion.filtrar(q, current_user)
    if estado:
        q = q.filter(RadicacionEpsRecord.estado == estado.upper())
    if portal:
        q = q.filter(RadicacionEpsRecord.portal == portal.upper())
    filas = q.order_by(RadicacionEpsRecord.id.desc()).limit(limite).all()
    conteo: dict[str, int] = {}
    for f in filas:
        conteo[f.estado or "?"] = conteo.get(f.estado or "?", 0) + 1
    return {
        "total": len(filas),
        "por_estado": conteo,
        "vivas": sum(1 for f in filas if f.estado in RAD_ESTADOS_VIVOS),
        "filas": [_dto(f).model_dump() for f in filas],
    }


@router.get("/listas", summary="Glosas respondidas que todavía no pasan por el libro")
def listas(
    portal: Optional[str] = Query(None),
    limite: int = Query(300, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Lo que la pantalla «Radicar en portales» ofrece para mandar al libro.

    Los escudos completos corren al encolar: aquí se ve, allá se decide.
    El gestor ve solo las suyas (PN-65).
    """
    return svc.listas_para_radicar(db, portal=portal, limite=limite, usuario=current_user)


@router.get("/asistente", summary="Qué tiene que hacer el usuario y cómo está el robot")
def asistente(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """La pantalla «Radicar respuestas a glosas» como asistente por tareas
    (20-11-2026, PN-66): lo pendiente en orden, el estado real del servicio y de
    cada robot en palabras, y lo técnico aparte, solo para coordinación y
    administración. El gestor, solo con sus facturas (PN-65). No cambia nada:
    las acciones son las rutas de siempre. Ver `app/services/radicacion_asistente.py`."""
    from app.api.routers.bots import _estado_agentes
    from app.services import radicacion_asistente

    return radicacion_asistente.armar(db, current_user, _estado_agentes(db))


#: Lo más largo que puede llegar la lista pegada en la Bandeja (E3 del lote): 300
#: facturas de «HUS0000585496,», como en /bandeja-glosas.
_LARGO_DE_LA_LISTA = 300 * 15


@router.get("/entidades", summary="Por entidad: qué está listo y por dónde se radica")
def por_entidad(
    alcance: str = Query("todas", pattern="^(todas|mias)$"),
    facturas: str = Query("", max_length=_LARGO_DE_LA_LISTA),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """R1 de la radicación ante entidades (03-11-2026): no envía nada. Ver
    `app/services/radicacion_entidades.py`. `facturas`: la lista pegada en la
    Bandeja (E3 del lote, 16-12-2026); con ella, solo lo de esas facturas."""
    from app.services import radicacion_entidades

    return {"entidades": radicacion_entidades.resumen(db, current_user, alcance, facturas)}


@router.get("/entidades/lote", summary="Las glosas abiertas de una entidad")
def lote_de_la_entidad(
    entidad: str = Query(..., min_length=2, max_length=200),
    alcance: str = Query("todas", pattern="^(todas|mias)$"),
    facturas: str = Query("", max_length=_LARGO_DE_LA_LISTA),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    from app.services import radicacion_entidades

    return radicacion_entidades.lote(db, current_user, entidad, alcance, facturas)


@router.post("/entidades/enviar-correo", summary="Un solo correo con las facturas del GI")
def enviar_el_correo_de_la_entidad(
    body: EnviarElCorreoIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """PN-87 (26-11-2026). Yesid: «cuando son de la misma entidad y las respondo el mismo
    dia les coloco el mismo GI», y «haga las dos mejoras». El motor manda desde el buzón
    del hospital UN correo con las facturas calificadas LISTO y un PDF por factura, como
    el del 06-11 (GI-33-5678-2026). Cada una queda radicada con el GI.

    El gestor solo envía las suyas (PN-65). La lógica vive en
    `app/services/envio_de_la_respuesta.py` (`enviar_el_paquete`). Devuelve la constancia
    (la prueba) o la carpeta del GI en un ZIP, con lo que pasó en `X-Correo-*`."""
    from fastapi.responses import Response

    from app.services import carpeta_del_gi as cg
    from app.services import envio_de_la_respuesta as er

    ids = list(dict.fromkeys(body.glosa_ids))
    por_id = {g.id: g for g in db.query(GlosaRecord).filter(GlosaRecord.id.in_(ids)).all()}
    faltan = [i for i in ids if i not in por_id]
    if faltan:
        raise HTTPException(
            404, f"No se encontraron {len(faltan)} de esas glosas: vuelva a abrir la entidad."
        )
    suyas = asignacion.ids_suyos(db, current_user, ids)
    ajenas = [por_id[i].factura or f"glosa {i}" for i in ids if i not in suyas]
    if ajenas:
        raise HTTPException(
            403,
            {
                "mensaje": f"{asignacion.NO_ES_SUYA} ({er.las_facturas(ajenas)}). No salió nada.",
                "motivo": "NO_ES_SUYA",
            },
        )
    try:
        r = er.enviar_el_paquete(
            db,
            [por_id[i] for i in ids],
            current_user,
            body.consecutivo,
            prueba=body.prueba,
            reenviar=body.reenviar,
            para=body.para,
            confirmo_direcciones=body.confirmo_direcciones,
        )
    except cg.DatoMalo as e:
        raise HTTPException(400, str(e))
    except er.NoSeEnvia as e:
        raise HTTPException(e.codigo_http, {"mensaje": e.mensaje, "motivo": e.motivo})
    contenido, _, tipo, cabeceras = er.lo_que_baja(r)
    return Response(content=contenido, media_type=tipo, headers=cabeceras)


@router.post(
    "/entidades/marcar-radicadas",
    summary="Marcar radicadas, con un GI, las facturas LISTO de una entidad",
    dependencies=[Depends(tope_por_minuto("30/minute"))],
)
async def marcar_radicadas_de_la_entidad(
    entidad: str = Form(..., min_length=2, max_length=200),
    glosa_ids: str = Form(..., max_length=4000),
    consecutivo: str = Form(..., min_length=1, max_length=40),
    fecha: Optional[date] = Form(None),
    observacion: str = Form("", max_length=1000),
    confirmo: bool = Form(False),
    archivos: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """«La 3» del 01-12-2026 (Yesid: «dale, hágalo primero y después la 3»). El gestor ya
    radicó ante la entidad las respuestas de esas facturas —en el portal sin robot, en
    físico o con un correo que mandó él— y el motor las marca radicadas de una vez con el
    GI, y arma la carpeta del GI con el PDF de cada una y la evidencia. No envía nada.

    `glosa_ids` va separado por comas. El gestor marca solo las suyas (PN-65). La lógica
    vive en `app/services/radicar_por_entidad.py`. Devuelve la carpeta del GI en un ZIP,
    con lo que pasó en `X-Radicadas-*`."""
    import io
    import zipfile
    from urllib.parse import quote

    from fastapi.responses import Response

    from app.services import carpeta_del_gi as cg
    from app.services import radicar_por_entidad as rpe
    from app.services.envio_de_la_respuesta import las_facturas

    if not confirmo:
        raise HTTPException(
            400,
            "Confirme que ya radicó esas facturas ante la entidad: el motor solo lo anota, no "
            "envía nada.",
        )
    try:
        ids = list(dict.fromkeys(int(x) for x in glosa_ids.split(",") if x.strip()))
    except ValueError:
        raise HTTPException(400, "Los números de las glosas van separados por comas.")
    if not ids:
        raise HTTPException(400, "Escoja las facturas que ya radicó.")
    por_id = {g.id: g for g in db.query(GlosaRecord).filter(GlosaRecord.id.in_(ids)).all()}
    faltan = [i for i in ids if i not in por_id]
    if faltan:
        raise HTTPException(
            404, f"No se encontraron {len(faltan)} de esas glosas: vuelva a abrir la entidad."
        )
    suyas = asignacion.ids_suyos(db, current_user, ids)
    ajenas = [por_id[i].factura or f"glosa {i}" for i in ids if i not in suyas]
    if ajenas:
        raise HTTPException(
            403,
            {
                "mensaje": f"{asignacion.NO_ES_SUYA} ({las_facturas(ajenas)}). No se marcó ninguna.",
                "motivo": "NO_ES_SUYA",
            },
        )
    evidencias = [(a.filename or "evidencia", await a.read()) for a in archivos]
    try:
        r = rpe.marcar_radicadas(
            db,
            [por_id[i] for i in ids],
            current_user,
            consecutivo,
            entidad=entidad,
            evidencias=evidencias,
            fecha=fecha,
            observacion=observacion,
        )
    except cg.DatoMalo as e:
        raise HTTPException(400, str(e))
    except rpe.NoSeMarca as e:
        raise HTTPException(e.codigo_http, {"mensaje": e.mensaje, "motivo": e.motivo})
    contenido = r.zip
    if not contenido:
        # La carpeta no se armó, pero quedaron radicadas: el ZIP dice qué pasó.
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(
                "LEAME.txt",
                f"{r.aviso_carpeta}\n\nQuedaron radicadas con el {r.gi}: "
                + ", ".join(r.radicadas)
                + "\n",
            )
        contenido = buf.getvalue()
    return Response(
        content=contenido,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{r.gi}.zip"',
            "X-Radicadas": str(len(r.radicadas)),
            "X-Radicadas-Gi": r.gi,
            # Codificado: un encabezado HTTP no admite cualquier carácter.
            "X-Radicadas-Aviso": quote(r.aviso_carpeta, safe=""),
        },
    )


@router.post("/{radicacion_id}/verificar", summary="Resolver una radicación dudosa")
def verificar(
    radicacion_id: int,
    body: VerificacionIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """La ÚNICA salida de «no sé si quedó radicada»: una persona mira el
    portal y dice qué pasó. El bot nunca decide esto solo.

    El gestor resuelve solo las de sus facturas (PN-65)."""
    if not asignacion.ve_todo(current_user):
        fila = db.get(RadicacionEpsRecord, radicacion_id)
        if fila is None:
            raise HTTPException(404, "No existe esa radicación.")
        glosa = db.get(GlosaRecord, fila.glosa_id)
        if not asignacion.es_suya(current_user, glosa):
            raise HTTPException(403, asignacion.NO_ES_SUYA)
    r = svc.resolver_verificacion(
        db,
        radicacion_id,
        body.quedo_radicada,
        str(getattr(current_user, "email", "") or "humano"),
        body.radicado_numero,
    )
    if r.get("estado") == "no_existe":
        raise HTTPException(404, "No existe esa radicación.")
    if r.get("estado") == "no_requiere_verificacion":
        raise HTTPException(
            409, f"Esa radicación está en {r.get('actual')}, no requiere verificación."
        )
    return r


# ══ Puerta del agente del PC (token, no sesión) ═════════════════════════


@router.post("/reclamar", summary="El bot pide UNA glosa para radicar")
def reclamar(
    body: ReclamarIn,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    """Reclamo atómico: dos agentes no pueden llevarse la misma fila.

    Devuelve 204 cuando no hay nada pendiente para ese portal.
    """
    from fastapi import Response

    fila = svc.reclamar_una(
        db, body.portal.upper(), body.equipo, trabajo_bot_id=body.trabajo_bot_id
    )
    if fila is None:
        return Response(status_code=204)
    return fila


@router.get("/portal/ensayo", summary="Lo que el robot escribiría, sin tocar el libro")
def datos_del_ensayo(
    factura: str = Query(..., min_length=3, max_length=50),
    portal: str = Query(..., min_length=2, max_length=60),
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    """El ensayo del robot de FOMAG (27-11-2026, G-59): llena el formulario de Horus
    con esto y NO guarda. No reclama la fila ni cuenta un intento. `motivo` dice si
    hoy se podría radicar."""
    datos = svc.para_el_ensayo(db, factura, portal.upper())
    if datos is None:
        raise HTTPException(
            404, f"El motor no tiene una glosa de {portal.upper()} con la factura {factura}."
        )
    return datos


@router.get(
    "/portal/{glosa_id}/pdf",
    summary="El PDF radicable que el robot sube al portal",
    dependencies=[Depends(tope_por_minuto("60/minute"))],
)
def pdf_para_el_portal(
    glosa_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    """El mismo PDF del botón «PDF radicable» de la Bandeja (`pdf_radicable`). El
    robot de FOMAG lo sube en la columna «Archivo» de cada renglón."""
    from fastapi import Response

    from app.services.pdf_radicable import pdf_radicable

    glosa = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if glosa is None:
        raise HTTPException(404, "No existe esa glosa.")
    papel = pdf_radicable(db, glosa)
    if papel is None:
        raise HTTPException(409, "Esa glosa no tiene escrito: no hay PDF que subir.")
    contenido, nombre = papel
    return Response(
        content=contenido,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.post("/{radicacion_id}/en-portal", summary="Se va a pulsar radicar AHORA")
def en_portal(
    radicacion_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    """Se marca ANTES de pulsar. Si el bot muere en el siguiente instante, la
    fila ya quedó como dudosa y nadie la reintentará a ciegas."""
    r = svc.marcar_en_portal(db, radicacion_id)
    if r.get("estado") == "no_existe":
        raise HTTPException(404, "No existe esa radicación.")
    return r


@router.post("/{radicacion_id}/radicada", summary="El portal devolvió el comprobante")
def radicada(
    radicacion_id: int,
    body: RadicadaIn,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    r = svc.confirmar_radicada(
        db,
        radicacion_id,
        body.radicado_numero,
        body.comprobante_ruta,
        body.comprobante_sha256,
    )
    if r.get("estado") == "no_existe":
        raise HTTPException(404, "No existe esa radicación.")
    if r.get("estado") == "sin_radicado":
        raise HTTPException(422, r.get("detalle", "Falta el número de radicado."))
    return r


@router.post("/{radicacion_id}/fallida", summary="Falló sin alcanzar a enviar")
def fallida(
    radicacion_id: int,
    body: ErrorIn,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    """Si la fila venía de «no sé si quedó», NO cae a fallida: pasa a
    verificación manual. Reintentar desde la duda es lo que duplica."""
    r = svc.marcar_fallida(db, radicacion_id, body.error)
    if r.get("estado") == "no_existe":
        raise HTTPException(404, "No existe esa radicación.")
    return r


@router.post("/{radicacion_id}/rescatar", summary="El bot se cayó con la fila en la mano")
def rescatar(
    radicacion_id: int,
    body: ErrorIn,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    """Devuelve a la cola una fila que quedó RECLAMADA por una caída temprana
    del bot (playwright sin instalar, Chrome sin abrir, el navegador que no
    arranca), para que otro equipo sano la tome.

    A los 3 intentos deja de rebotar y pasa a HUMANO_REQUERIDO. Una fila que
    ya salió de RECLAMADA no se toca: responde `no_rescatable` y dice en qué
    estado está — nunca se trae de vuelta algo que ya se pulsó en el portal.
    """
    r = svc.rescatar_reclamada(db, radicacion_id, body.error)
    if r.get("estado") == "no_existe":
        raise HTTPException(404, "No existe esa radicación.")
    return r


@router.post("/{radicacion_id}/humano-requerido", summary="No es automatizable")
def humano_requerido(
    radicacion_id: int,
    body: ErrorIn,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    r = svc.marcar_humano_requerido(db, radicacion_id, body.error)
    if r.get("estado") == "no_existe":
        raise HTTPException(404, "No existe esa radicación.")
    return r
