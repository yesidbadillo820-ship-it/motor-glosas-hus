from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field, StrictFloat, StrictInt, StrictStr
from typing import Literal, Optional, Union
from datetime import date, datetime, timezone

from app.core.tz import a_utc, ahora_utc
from app.models.schemas import ConciliacionesPagina
from app.database import get_db
from app.models.db import UsuarioRecord, GlosaRecord
from app.repositories.conciliacion_repository import ConciliacionRepository
from app.repositories.audit_repository import AuditRepository
from app.api.deps import get_auditor_o_superior, get_coordinador_o_admin, get_usuario_actual
from app.services.errores_de_archivo import mensaje_al_leer_excel
from app.core.rate_limit import tope_por_minuto

router = APIRouter(prefix="/conciliaciones", tags=["conciliacion"])


class ConciliacionCreate(BaseModel):
    glosa_id: int
    fecha_audiencia: str
    lugar: Optional[str] = ""
    participantes_hus: Optional[str] = ""
    participantes_eps: Optional[str] = ""
    observaciones: Optional[str] = ""
    acta_numero: Optional[str] = ""


class ResultadoUpdate(BaseModel):
    resultado: str
    valor_conciliado: float = 0.0
    observaciones: Optional[str] = ""
    siguiente_paso: Optional[str] = ""
    acta_numero: Optional[str] = ""


class ContraRespuestaEPSInput(BaseModel):
    texto: str
    fecha: Optional[str] = None  # ISO; default = now


class PosturaHUSInput(BaseModel):
    texto: str
    valor_ratificado: Optional[float] = None


class CerrarActaInput(BaseModel):
    acta_numero: str
    fecha_acta: str  # ISO date
    valor_conciliado: float = 0.0
    resultado: str  # ACUERDO_TOTAL | ACUERDO_PARCIAL | SIN_ACUERDO
    observaciones: Optional[str] = ""


class ActaSinacFilaInput(BaseModel):
    glosa_id: Optional[int] = None
    radicado_acta_entidad: Optional[str] = "-"
    numero_factura: str
    fecha_factura: Optional[str] = None  # ISO o "DD/MM/YYYY"
    tipo_glosa: str = "ADMINISTRATIVA"  # ADM | MIX | MED
    tipificacion: Optional[str] = ""  # SOPORTES / TARIFAS / COBERTURA / ...
    cod_glosa: Optional[str] = ""
    descripcion_glosa: Optional[str] = ""
    valor_factura: float = 0.0
    valor_glosa_inicial: float = 0.0
    valor_pendiente_conciliar: float = 0.0
    valor_acepta_ips: float = 0.0


class ActaSinacInput(BaseModel):
    acta_numero: str
    nit: str
    razon_social: str
    periodo: str  # "2026-06" o "JUNIO 2026"
    filas: list[ActaSinacFilaInput]
    observaciones: Optional[str] = ""
    firmante_eps_nombre: Optional[str] = ""
    firmante_eps_cargo: Optional[str] = ""
    firmante_eps_correo: Optional[str] = ""
    firmante_hus_nombre: Optional[str] = ""
    firmante_hus_cargo: Optional[str] = ""
    firmante_hus_correo: Optional[str] = ""
    fecha_acta: Optional[str] = None  # ISO; default = now


@router.post("/", status_code=201)
def crear_conciliacion(
    data: ConciliacionCreate,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    glosa = db.query(GlosaRecord).filter(GlosaRecord.id == data.glosa_id).first()
    if not glosa:
        raise HTTPException(status_code=404, detail="Glosa no encontrada")
    try:
        fecha = a_utc(datetime.fromisoformat(data.fecha_audiencia))
    except ValueError:
        raise HTTPException(
            status_code=400, detail="Formato de fecha inválido. Use ISO: 2026-05-10T10:00:00"
        )
    c = ConciliacionRepository(db).crear(
        glosa_id=data.glosa_id,
        creado_por=current_user.email,
        fecha_audiencia=fecha,
        lugar=data.lugar or "",
        participantes_hus=data.participantes_hus or "",
        participantes_eps=data.participantes_eps or "",
        observaciones=data.observaciones or "",
        acta_numero=data.acta_numero or "",
    )
    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="CREAR",
        tabla="conciliaciones",
        registro_id=c.id,
        detalle=f"Conciliación programada para glosa #{data.glosa_id} — fecha: {fecha.date()}",
    )
    return {
        "message": "Conciliación programada correctamente",
        "id": c.id,
        "glosa_id": c.glosa_id,
        "fecha_audiencia": c.fecha_audiencia.isoformat() if c.fecha_audiencia else None,
    }


@router.get("/", response_model=ConciliacionesPagina)
def listar_conciliaciones(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    resultado: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    res = ConciliacionRepository(db).listar(page=page, per_page=per_page, resultado=resultado)
    return {
        "items": [_serializar(c) for c in res["items"]],
        "total": res["total"],
        "page": res["page"],
        "per_page": res["per_page"],
        "pages": res["pages"],
    }


@router.get("/estadisticas")
def estadisticas_conciliaciones(
    db: Session = Depends(get_db), current_user: UsuarioRecord = Depends(get_usuario_actual)
):
    return ConciliacionRepository(db).estadisticas()


@router.get("/glosa/{glosa_id}")
def conciliaciones_por_glosa(
    glosa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    return [_serializar(c) for c in ConciliacionRepository(db).listar_por_glosa(glosa_id)]


@router.patch("/{conciliacion_id}/resultado")
def registrar_resultado(
    conciliacion_id: int,
    data: ResultadoUpdate,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    RESULTADOS_VALIDOS = {"ACUERDO_TOTAL", "ACUERDO_PARCIAL", "SIN_ACUERDO"}
    if data.resultado.upper() not in RESULTADOS_VALIDOS:
        raise HTTPException(
            status_code=400, detail=f"Resultado inválido. Use: {', '.join(RESULTADOS_VALIDOS)}"
        )
    c = ConciliacionRepository(db).actualizar_resultado(
        conciliacion_id=conciliacion_id,
        resultado=data.resultado.upper(),
        valor_conciliado=data.valor_conciliado,
        observaciones=data.observaciones or "",
        siguiente_paso=data.siguiente_paso or "",
        acta_numero=data.acta_numero or "",
    )
    if not c:
        raise HTTPException(status_code=404, detail="Conciliación no encontrada")
    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="ACTUALIZAR",
        tabla="conciliaciones",
        registro_id=conciliacion_id,
        campo="resultado",
        valor_nuevo=data.resultado,
        detalle=f"Resultado conciliación #{conciliacion_id}: {data.resultado} — valor: ${data.valor_conciliado:,.0f}",
    )
    return {"message": "Resultado registrado", "conciliacion": _serializar(c)}


def _serializar(c) -> dict:
    return {
        "id": c.id,
        "glosa_id": c.glosa_id,
        "creado_por": c.creado_por,
        "creado_en": c.creado_en.isoformat() if c.creado_en else None,
        "fecha_audiencia": c.fecha_audiencia.isoformat() if c.fecha_audiencia else None,
        "lugar": c.lugar,
        "participantes_hus": c.participantes_hus,
        "participantes_eps": c.participantes_eps,
        "resultado": c.resultado,
        "valor_conciliado": c.valor_conciliado,
        "observaciones": c.observaciones,
        "siguiente_paso": c.siguiente_paso,
        "acta_numero": c.acta_numero,
        # bilateral
        "contra_respuesta_eps": getattr(c, "contra_respuesta_eps", None),
        "fecha_contra_respuesta_eps": c.fecha_contra_respuesta_eps.isoformat()
        if getattr(c, "fecha_contra_respuesta_eps", None)
        else None,
        "postura_hus": getattr(c, "postura_hus", None),
        "fecha_acta": c.fecha_acta.isoformat() if getattr(c, "fecha_acta", None) else None,
        "valor_ratificado_hus": float(getattr(c, "valor_ratificado_hus", 0) or 0),
        "estado_bilateral": getattr(c, "estado_bilateral", None) or "PROGRAMADA",
    }


def _obtener_o_404(db: Session, conciliacion_id: int):
    from app.models.db import ConciliacionRecord

    c = db.query(ConciliacionRecord).filter(ConciliacionRecord.id == conciliacion_id).first()
    if not c:
        raise HTTPException(404, "Conciliación no encontrada")
    return c


@router.patch("/{conciliacion_id}/contra-respuesta-eps")
def registrar_contra_respuesta(
    conciliacion_id: int,
    data: ContraRespuestaEPSInput,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Registra la respuesta que la EPS dio tras la radicación inicial y
    antes de la audiencia de conciliación."""
    if not data.texto or len(data.texto.strip()) < 20:
        raise HTTPException(400, "La contra-respuesta debe tener al menos 20 caracteres")
    c = _obtener_o_404(db, conciliacion_id)
    fecha = ahora_utc()
    if data.fecha:
        try:
            fecha = a_utc(datetime.fromisoformat(data.fecha))
        except ValueError:
            raise HTTPException(400, "Fecha inválida, use ISO")
    c.contra_respuesta_eps = data.texto.strip()
    c.fecha_contra_respuesta_eps = fecha
    if (c.estado_bilateral or "PROGRAMADA") == "PROGRAMADA":
        c.estado_bilateral = "EPS_RESPONDIO"
    db.commit()
    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="CONCILIACION_CONTRA_EPS",
        tabla="conciliaciones",
        registro_id=conciliacion_id,
        detalle=f"EPS respondió {fecha.date()} — {len(data.texto)} chars",
    )
    return {"message": "Contra-respuesta registrada", "conciliacion": _serializar(c)}


@router.patch("/{conciliacion_id}/postura-hus")
def registrar_postura_hus(
    conciliacion_id: int,
    data: PosturaHUSInput,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Registra la postura final de HUS para llevar a la audiencia."""
    if not data.texto or len(data.texto.strip()) < 20:
        raise HTTPException(400, "La postura debe tener al menos 20 caracteres")
    c = _obtener_o_404(db, conciliacion_id)
    c.postura_hus = data.texto.strip()
    if data.valor_ratificado is not None:
        c.valor_ratificado_hus = float(data.valor_ratificado)
    db.commit()
    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="CONCILIACION_POSTURA_HUS",
        tabla="conciliaciones",
        registro_id=conciliacion_id,
        detalle=f"Postura HUS registrada · ${c.valor_ratificado_hus or 0:,.0f}",
    )
    return {"message": "Postura HUS registrada", "conciliacion": _serializar(c)}


@router.patch("/{conciliacion_id}/cerrar-acta")
def cerrar_acta(
    conciliacion_id: int,
    data: CerrarActaInput,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Cierra la conciliación firmando el acta final."""
    RES_VALIDOS = {"ACUERDO_TOTAL", "ACUERDO_PARCIAL", "SIN_ACUERDO"}
    if data.resultado.upper() not in RES_VALIDOS:
        raise HTTPException(400, f"Resultado inválido. Use: {', '.join(RES_VALIDOS)}")
    try:
        fecha_acta = a_utc(datetime.fromisoformat(data.fecha_acta))
    except ValueError:
        raise HTTPException(400, "fecha_acta inválida, use ISO")
    c = _obtener_o_404(db, conciliacion_id)
    c.acta_numero = data.acta_numero.strip()
    c.fecha_acta = fecha_acta
    c.valor_conciliado = float(data.valor_conciliado)
    c.resultado = data.resultado.upper()
    if data.observaciones:
        c.observaciones = (c.observaciones or "") + "\n\n[ACTA] " + data.observaciones
    c.estado_bilateral = "ACTA_FIRMADA"
    db.commit()
    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="CONCILIACION_ACTA",
        tabla="conciliaciones",
        registro_id=conciliacion_id,
        campo="acta_numero",
        valor_nuevo=c.acta_numero,
        detalle=f"Acta {c.acta_numero} · {c.resultado} · ${c.valor_conciliado:,.0f}",
    )
    return {"message": "Acta firmada", "conciliacion": _serializar(c)}


@router.get("/acta-desacuerdo/{glosa_id}/pdf", dependencies=[Depends(tope_por_minuto("60/minute"))])
def pdf_acta_desacuerdo(
    glosa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Acta de Desacuerdo (V2, Pilar 5): la constancia que exige la mesa de
    conciliación y sirve para escalar a la Supersalud (Arts. 57 y 126, Ley
    1438/2011). Se estructura sola con los datos REALES del registro, y SOLO
    para glosas en etapa de ratificación o conciliación: a una glosa inicial
    no se le fabrica un desacuerdo que todavía no existe (409)."""
    from fastapi import Response

    from app.services.acta_desacuerdo import (
        datos_acta_desacuerdo,
        exige_mesa,
        generar_pdf_acta_desacuerdo,
    )

    glosa = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if glosa is None:
        raise HTTPException(status_code=404, detail="No existe una glosa con ese id.")
    if not exige_mesa(glosa):
        raise HTTPException(
            status_code=409,
            detail=(
                "Esta glosa está en etapa inicial: no hay ratificación ni "
                "conciliación que documentar. El acta de desacuerdo se genera "
                "cuando la entidad ratifica y la IPS sostiene su respuesta."
            ),
        )
    datos = datos_acta_desacuerdo(glosa)
    pdf = generar_pdf_acta_desacuerdo(datos)
    nombre = f"acta_desacuerdo_{datos.get('factura') or glosa_id}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.get("/{conciliacion_id}/pdf")
def pdf_acta(
    conciliacion_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Genera un HTML imprimible del acta de conciliación (servido como
    text/html; el navegador puede imprimirlo como PDF con Ctrl+P → Guardar
    como PDF). Evita dependencias de wkhtmltopdf/weasyprint."""
    from fastapi.responses import HTMLResponse

    c = _obtener_o_404(db, conciliacion_id)
    glosa = db.query(GlosaRecord).filter(GlosaRecord.id == c.glosa_id).first()

    def _fmt_dt(d):
        return d.strftime("%d/%m/%Y %H:%M") if d else "—"

    def _fmt_d(d):
        return d.strftime("%d/%m/%Y") if d else "—"

    def _cop(v):
        try:
            return "$" + f"{float(v or 0):,.0f}".replace(",", ".")
        except Exception:
            return str(v or "—")

    html = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<title>Acta Conciliación {c.acta_numero or c.id}</title>
<style>
  @page {{ size: Letter; margin: 2cm 2cm 2cm 2cm; }}
  body {{ font-family: Georgia, 'Times New Roman', serif; color: #1f2937; font-size: 11pt; line-height: 1.55; }}
  .hdr {{ text-align: center; border-bottom: 3px double #0b5d8a; padding-bottom: 14px; margin-bottom: 22px; }}
  .hdr h1 {{ margin: 4px 0; color: #0b5d8a; font-size: 15pt; letter-spacing: .3px; }}
  .hdr .meta {{ font-size: 9.5pt; color: #475569; }}
  h2 {{ font-size: 12pt; color: #0b5d8a; border-bottom: 1px solid #cbd5e1; padding-bottom: 4px; margin-top: 22px; }}
  .row {{ display: flex; gap: 18px; margin: 6px 0; }}
  .row b {{ min-width: 160px; display: inline-block; color: #334155; }}
  .box {{ border: 1px solid #cbd5e1; background: #f8fafc; padding: 10px 14px; border-radius: 5px; margin: 6px 0 10px; white-space: pre-wrap; }}
  .firmas {{ display: flex; gap: 40px; margin-top: 60px; }}
  .firma {{ flex: 1; text-align: center; border-top: 1px solid #334155; padding-top: 6px; font-size: 10pt; }}
  .watermark {{ position: fixed; bottom: 1cm; right: 1cm; font-size: 8pt; color: #94a3b8; }}
  .resumen {{ border: 2px solid #0b5d8a; background: #ecfeff; padding: 12px 16px; border-radius: 6px; margin: 14px 0; }}
  .resumen .row b {{ color: #0b5d8a; }}
  button.noprint {{ position: fixed; top: 10px; right: 10px; padding: 8px 14px; background: #0b5d8a; color: white; border: 0; border-radius: 6px; cursor: pointer; z-index: 10; }}
  @media print {{ button.noprint {{ display: none; }} }}
</style>
</head><body>
<button class="noprint" onclick="window.print()">Imprimir / Guardar PDF</button>
<div class="hdr">
  <div style="font-size:9pt;color:#64748b">ESE HOSPITAL UNIVERSITARIO DE SANTANDER — NIT 900.006.037-4</div>
  <h1>ACTA DE CONCILIACIÓN DE GLOSAS</h1>
  <div class="meta">Acta N° <b>{c.acta_numero or "—"}</b> · Expediente Glosa #{c.glosa_id}</div>
</div>

<h2>1. Partes intervinientes</h2>
<div class="row"><b>Por la IPS:</b> <span>{(c.participantes_hus or "ESE HUS — Cartera / Glosas").strip()}</span></div>
<div class="row"><b>Por la EPS:</b> <span>{(c.participantes_eps or (glosa.eps if glosa else "—")).strip()}</span></div>
<div class="row"><b>Lugar de audiencia:</b> <span>{c.lugar or "—"}</span></div>
<div class="row"><b>Fecha audiencia:</b> <span>{_fmt_dt(c.fecha_audiencia)}</span></div>

<h2>2. Glosa objeto de conciliación</h2>
<div class="row"><b>EPS:</b> <span>{glosa.eps if glosa else "—"}</span></div>
<div class="row"><b>Paciente:</b> <span>{glosa.paciente if glosa else "—"}</span></div>
<div class="row"><b>Factura:</b> <span>{glosa.factura if glosa else "—"}</span></div>
<div class="row"><b>Código glosa:</b> <span>{glosa.codigo_glosa if glosa else "—"}</span></div>
<div class="row"><b>Valor objetado:</b> <span>{_cop(glosa.valor_objetado if glosa else 0)}</span></div>

<h2>3. Contra-respuesta de la EPS</h2>
<div class="box">{(c.contra_respuesta_eps or "No registrada").strip()}</div>
<div class="row"><b>Fecha contra-respuesta:</b> <span>{_fmt_d(c.fecha_contra_respuesta_eps)}</span></div>

<h2>4. Postura de la IPS</h2>
<div class="box">{(c.postura_hus or "No registrada").strip()}</div>
<div class="row"><b>Valor ratificado por la IPS:</b> <span>{_cop(c.valor_ratificado_hus)}</span></div>

<h2>5. Resolución de la conciliación</h2>
<div class="resumen">
  <div class="row"><b>Resultado:</b> <span><b>{(c.resultado or "PENDIENTE").replace("_", " ")}</b></span></div>
  <div class="row"><b>Valor conciliado final:</b> <span><b>{_cop(c.valor_conciliado)}</b></span></div>
  <div class="row"><b>Siguiente paso:</b> <span>{c.siguiente_paso or "—"}</span></div>
  <div class="row"><b>Fecha firma del acta:</b> <span>{_fmt_d(c.fecha_acta)}</span></div>
</div>

<h2>6. Observaciones y acuerdos</h2>
<div class="box">{(c.observaciones or "—").strip()}</div>

<p style="margin-top:30px;font-size:10pt;color:#475569">
El presente documento se suscribe en cumplimiento del artículo 57 de la Ley 1438 de 2011
(trámite de glosas), el Decreto 4747 de 2007 (artículo 23, trámite de glosas) y la
Resolución 2284 de 2023, Anexo Técnico 3 — Manual Único de Devoluciones, Glosas y
Respuestas. De no lograrse acuerdo, las partes podrán elevar el conflicto ante la
Superintendencia Nacional de Salud según el artículo 126 de la Ley 1438 de 2011
(función jurisdiccional).
</p>

<div class="firmas">
  <div class="firma">
    <div><b>Representante ESE HUS</b></div>
    <div>{(c.participantes_hus or "—").split(",")[0].strip()[:60]}</div>
  </div>
  <div class="firma">
    <div><b>Representante EPS</b></div>
    <div>{(c.participantes_eps or "—").split(",")[0].strip()[:60]}</div>
  </div>
</div>

<div class="watermark">Generado {ahora_utc().strftime("%Y-%m-%d %H:%M UTC")} · {current_user.email}</div>
</body></html>"""
    return HTMLResponse(content=html)


@router.post("/acta-sinac/pdf")
def pdf_acta_sinac(
    payload: ActaSinacInput,
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Genera el acta de conciliación en formato SINAC (multi-glosa) como
    HTML imprimible. Replica la estructura del Excel ACTA_SINAC_N_XXX que
    el equipo de cartera diligencia en cada audiencia: encabezado NIT +
    Razón Social, tabla de N glosas con tipo/tipificación/cod/descripción/
    valores y firmas HUS-EPS al pie. El navegador puede imprimirlo a PDF
    con Ctrl+P.
    """
    from fastapi.responses import HTMLResponse

    def _cop(v: float) -> str:
        try:
            return "$" + f"{float(v or 0):,.0f}".replace(",", ".")
        except Exception:
            return "$0"

    def _fmt_fecha(s: Optional[str]) -> str:
        if not s:
            return "—"
        try:
            d = datetime.fromisoformat(s.replace("Z", ""))
            return d.strftime("%d/%m/%Y")
        except Exception:
            return str(s)

    fecha_acta_str = (
        _fmt_fecha(payload.fecha_acta) if payload.fecha_acta else ahora_utc().strftime("%d/%m/%Y")
    )

    total_factura = sum((f.valor_factura or 0.0) for f in payload.filas)
    total_glosa_inicial = sum((f.valor_glosa_inicial or 0.0) for f in payload.filas)
    total_pendiente = sum((f.valor_pendiente_conciliar or 0.0) for f in payload.filas)
    total_acepta_ips = sum((f.valor_acepta_ips or 0.0) for f in payload.filas)

    filas_html = ""
    for i, f in enumerate(payload.filas, start=1):
        desc = (f.descripcion_glosa or "").replace("\n", " ").strip()
        filas_html += (
            "<tr>"
            f"<td class='c'>{i}</td>"
            f"<td>{(f.radicado_acta_entidad or '-')}</td>"
            f"<td>{f.numero_factura or '—'}</td>"
            f"<td>{_fmt_fecha(f.fecha_factura)}</td>"
            f"<td>{f.tipo_glosa or 'ADMINISTRATIVA'}</td>"
            f"<td>{f.tipificacion or '—'}</td>"
            f"<td>{f.cod_glosa or '—'}</td>"
            f"<td class='desc'>{desc}</td>"
            f"<td class='r'>{_cop(f.valor_factura)}</td>"
            f"<td class='r'>{_cop(f.valor_glosa_inicial)}</td>"
            f"<td class='r'>{_cop(f.valor_pendiente_conciliar)}</td>"
            f"<td class='r'>{_cop(f.valor_acepta_ips)}</td>"
            "</tr>"
        )

    html = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<title>Acta SINAC N° {payload.acta_numero}</title>
<style>
  @page {{ size: Letter landscape; margin: 1.2cm 1cm 1.2cm 1cm; }}
  body {{ font-family: Arial, sans-serif; color: #0f172a; font-size: 9pt; line-height: 1.35; }}
  .hdr {{ text-align: center; margin-bottom: 14px; padding-bottom: 10px; border-bottom: 2px solid #0b5d8a; }}
  .hdr .marca {{ color: #64748b; font-size: 8pt; letter-spacing: .4px; }}
  .hdr h1 {{ margin: 6px 0 2px; font-size: 13pt; color: #0b5d8a; }}
  .hdr .acta {{ font-weight: 700; color: #b91c1c; font-size: 10pt; margin-top: 2px; }}
  .info {{ width: 100%; border-collapse: collapse; margin: 8px 0 12px; font-size: 9pt; }}
  .info td {{ padding: 4px 8px; border: 1px solid #cbd5e1; }}
  .info .lbl {{ background: #f1f5f9; font-weight: 700; color: #334155; width: 14%; }}
  .info .resumen {{ background: #ecfeff; }}
  .tabla {{ width: 100%; border-collapse: collapse; font-size: 8pt; margin: 4px 0 12px; }}
  .tabla th {{ background: #0b5d8a; color: white; padding: 5px 4px; border: 1px solid #0b5d8a; font-size: 7.5pt; text-transform: uppercase; }}
  .tabla td {{ padding: 4px 5px; border: 1px solid #cbd5e1; vertical-align: top; }}
  .tabla td.c {{ text-align: center; font-weight: 700; }}
  .tabla td.r {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .tabla td.desc {{ font-size: 7.5pt; max-width: 280px; }}
  .total {{ background: #fef3c7; font-weight: 700; }}
  .obs {{ border: 1px solid #cbd5e1; padding: 10px 12px; min-height: 60px; margin: 6px 0 14px; background: #f8fafc; white-space: pre-wrap; }}
  .clausula {{ font-size: 8pt; color: #475569; margin: 14px 0 20px; text-align: justify; padding: 8px 12px; background: #fef2f2; border-left: 3px solid #b91c1c; }}
  .firmas {{ display: flex; gap: 30px; margin-top: 30px; }}
  .firma {{ flex: 1; }}
  .firma .titulo {{ background: #0b5d8a; color: white; padding: 5px 8px; font-weight: 700; font-size: 9pt; text-align: center; }}
  .firma .campo {{ border: 1px solid #cbd5e1; padding: 5px 8px; font-size: 9pt; }}
  .firma .lbl {{ font-weight: 700; color: #334155; display: inline-block; min-width: 70px; }}
  button.noprint {{ position: fixed; top: 10px; right: 10px; padding: 8px 14px; background: #0b5d8a; color: white; border: 0; border-radius: 6px; cursor: pointer; z-index: 10; }}
  @media print {{ button.noprint {{ display: none; }} }}
</style>
</head><body>
<button class="noprint" onclick="window.print()">Imprimir / Guardar PDF</button>

<div class="hdr">
  <div class="marca">SINAC S.C — ESE HOSPITAL UNIVERSITARIO DE SANTANDER · NIT 900.006.037-4</div>
  <h1>FORMATO DE ACTA DE CONCILIACIÓN DE CUENTAS MÉDICAS</h1>
  <div class="acta">ACTA SINAC N° {payload.acta_numero} · Fecha: {fecha_acta_str}</div>
</div>

<table class="info">
  <tr>
    <td class="lbl">NIT:</td><td>{payload.nit}</td>
    <td class="lbl">Razón Social:</td><td colspan="3">{payload.razon_social}</td>
  </tr>
  <tr>
    <td class="lbl">Período:</td><td>{payload.periodo}</td>
    <td class="lbl">Cantidad facturas:</td><td>{len(payload.filas)}</td>
    <td class="lbl resumen">Valor a conciliar:</td><td class="resumen"><b>{_cop(total_pendiente)}</b></td>
  </tr>
  <tr>
    <td class="lbl resumen">Valor acepta IPS:</td><td class="resumen"><b>{_cop(total_acepta_ips)}</b></td>
    <td class="lbl">Valor facturas:</td><td>{_cop(total_factura)}</td>
    <td class="lbl">Valor glosado inicial:</td><td>{_cop(total_glosa_inicial)}</td>
  </tr>
</table>

<table class="tabla">
  <thead>
    <tr>
      <th>Ítem</th>
      <th>Radicado/Acta entidad</th>
      <th>N° Factura</th>
      <th>Fecha factura</th>
      <th>Tipo glosa</th>
      <th>Tipificación</th>
      <th>Cód. glosa</th>
      <th>Descripción glosa</th>
      <th>Valor factura</th>
      <th>Valor glosa inicial</th>
      <th>Valor pendiente conciliar</th>
      <th>Valor acepta IPS</th>
    </tr>
  </thead>
  <tbody>
    {filas_html}
    <tr class="total">
      <td colspan="8" class="r">TOTAL</td>
      <td class="r">{_cop(total_factura)}</td>
      <td class="r">{_cop(total_glosa_inicial)}</td>
      <td class="r">{_cop(total_pendiente)}</td>
      <td class="r">{_cop(total_acepta_ips)}</td>
    </tr>
  </tbody>
</table>

<div><b>Observaciones:</b></div>
<div class="obs">{(payload.observaciones or "—").strip()}</div>

<div class="clausula">
  Esta acta presta mérito ejecutivo para todos los efectos civiles, en el sentido del Art. 422 del Código General del
  Proceso (Ley 1564 de 2012) y el Art. 56 de la Ley 1438 de 2011. Las partes reconocen el contenido aquí consignado
  como una expresión consensuada y definitiva sobre los conceptos conciliados. De no lograrse acuerdo en alguno de los
  ítems, las partes podrán elevar el conflicto ante la Superintendencia Nacional de Salud (Art. 126 Ley 1438/2011).
</div>

<div class="firmas">
  <div class="firma">
    <div class="titulo">POR LA ENTIDAD PAGADORA (EPS)</div>
    <div class="campo"><span class="lbl">Nombre:</span> {payload.firmante_eps_nombre or "____________________"}</div>
    <div class="campo"><span class="lbl">Cargo:</span> {payload.firmante_eps_cargo or "____________________"}</div>
    <div class="campo"><span class="lbl">Correo:</span> {payload.firmante_eps_correo or "____________________"}</div>
    <div class="campo" style="margin-top:30px;text-align:center;border-top:1px solid #334155;padding-top:6px"><b>FIRMA</b></div>
  </div>
  <div class="firma">
    <div class="titulo">POR LA IPS (SINAC S.C — ESE HUS)</div>
    <div class="campo"><span class="lbl">Nombre:</span> {payload.firmante_hus_nombre or current_user.nombre or "____________________"}</div>
    <div class="campo"><span class="lbl">Cargo:</span> {payload.firmante_hus_cargo or "TÉCNICO DE GLOSAS Y DEVOLUCIONES"}</div>
    <div class="campo"><span class="lbl">Correo:</span> {payload.firmante_hus_correo or current_user.email or "____________________"}</div>
    <div class="campo" style="margin-top:30px;text-align:center;border-top:1px solid #334155;padding-top:6px"><b>FIRMA</b></div>
  </div>
</div>

</body></html>"""
    return HTMLResponse(content=html)


# ─── El acta que se trabaja en Excel: revisar, optimizar e imprimir ──────
# La mesa diligencia un Excel (formato ACTA SINAC). Estos tres endpoints lo
# reciben tal cual: «revisar» dice qué no cuadra, «optimizar» devuelve el
# mismo libro con resultado por línea + hoja REVISION + indicadores, y
# «pdf» arma el acta firmable. Lo escrito por el auditor nunca se toca.

_MAX_BYTES_ACTA = 30_000_000


async def _leer_upload_acta(archivo: UploadFile) -> tuple[bytes, bool]:
    nombre = (archivo.filename or "").lower()
    if not nombre.endswith((".xlsm", ".xlsx")):
        raise HTTPException(400, "El acta debe ser el Excel de la mesa (.xlsm o .xlsx)")
    contenido = await archivo.read()
    if not contenido:
        raise HTTPException(400, "El archivo llegó vacío")
    if len(contenido) > _MAX_BYTES_ACTA:
        raise HTTPException(413, "El archivo supera los 30 MB")
    return contenido, nombre.endswith(".xlsm")


def _acta_o_400(contenido: bytes):
    from app.services import acta_conciliacion_excel as acta_x

    try:
        return acta_x.leer_acta(contenido)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception:
        raise HTTPException(400, "No se pudo leer el Excel: ¿es el formato del acta de la mesa?")


def _avisos_agrupados(avisos) -> list[dict]:
    """La lista de avisos SIN repetir el mismo mensaje de la misma factura.

    Cada renglón que necesita a una persona genera su aviso, y eso está bien
    por dentro: la mesa marca cada renglón. Pero al leer el resumen, una
    factura con tres glosas CO4601 mostraba tres veces la misma frase y
    parecía un error del sistema.

    Caso real (07-09-2026): en la primera corrida con archivos de verdad,
    HUS0000453962 apareció tres veces seguidas con el mismo texto y ocupó la
    mitad de la lista, tapando los avisos distintos que venían detrás.

    Se agrupa por factura y motivo, y se dice cuántos renglones son. El
    conteo total NO cambia: sigue siendo el de renglones, que es el trabajo
    que hay por delante.
    """
    vistos: dict[tuple[str, str], dict] = {}
    for a in avisos:
        clave = (a.factura, a.motivo)
        if clave in vistos:
            vistos[clave]["renglones"] += 1
            continue
        vistos[clave] = {
            "factura": a.factura,
            "motivo": a.motivo,
            "fila_eps": a.fila_excel,
            "renglones": 1,
        }
    return list(vistos.values())


async def _preparar_entrada(db, facturas, archivo_eps, encabezado):
    """El acta armada con lo que subió el auditor, en cualquiera de sus formas.

    · DOS archivos distintos: la lista de facturas y el consolidado de la EPS,
      como siempre.
    · UN solo archivo (o el mismo en las dos casillas, que fue lo que hizo
      Yesid el 05-10-2026): la hoja de trabajo de la mesa, o un acta ya
      empezada. Ver `acta_conciliacion_armar.preparar_un_archivo`.

    Lo usan los tres caminos —ver qué sale, bajar el Excel y abrir la mesa—,
    así que un mensaje de error cambia para los tres a la vez.
    """
    import asyncio

    from app.services import acta_conciliacion_armar as armador

    principal = facturas if facturas is not None else archivo_eps
    otro = archivo_eps if facturas is not None else None
    if principal is None:
        raise HTTPException(
            422,
            "Suba la hoja de trabajo de la mesa (o un acta ya empezada). Si la EPS "
            "mandó su propio consolidado, súbalo en la segunda casilla.",
        )
    crudo = await principal.read()
    crudo_eps = await otro.read() if otro is not None else b""
    if not crudo:
        raise HTTPException(400, "El archivo llegó vacío.")

    # Leer el libro y armar el acta es trabajo pesado (con la hoja de trabajo
    # de 11.239 renglones, varios segundos): se hace en otro hilo para que la
    # página siga atendiendo a los demás mientras tanto (23-10-2026).
    if crudo_eps and crudo_eps != crudo:
        lista, filas_eps = await asyncio.to_thread(
            _lista_y_eps,
            crudo,
            crudo_eps,
            nombre_facturas=principal.filename or "",
            nombre_eps=otro.filename or "",
        )
        resultado = await asyncio.to_thread(
            lambda: armador.armar(
                lista, filas_eps, encabezado, memoria=armador.memoria_de(db, lista)
            )
        )
        return armador.Entrada(
            resultado=resultado,
            encabezado=encabezado,
            facturas=lista,
            forma=armador.FORMA_LISTA_Y_EPS,
        )

    try:
        return await asyncio.to_thread(
            armador.preparar_un_archivo,
            crudo,
            encabezado,
            memoria_de=lambda fs: armador.memoria_de(db, fs),
        )
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    except Exception as e:  # noqa: BLE001 - un libro dañado: se dice cuál fue el motivo
        # 24-10-2026: con contraseña o en .xls el motivo era «File is not a
        # zip file»; ahora se dice qué hacer (ver `errores_de_archivo`).
        raise HTTPException(
            400,
            mensaje_al_leer_excel(e, principal.filename, f"No se pudo leer el archivo: {e}"),
        ) from e


def _entrada_json(entrada) -> dict:
    """De dónde salió el acta, dicho para la pantalla."""
    resultado = entrada.resultado
    return {
        "forma": entrada.forma,
        "hoja": entrada.hoja,
        "otras_hojas": entrada.otras_hojas[:20],
        "facturas": len(entrada.facturas),
        "lineas": len(resultado.acta.lineas),
        "avisos": _avisos_agrupados(resultado.avisos)[:100],
        "total_avisos": len(resultado.avisos),
    }


def _lista_y_eps(
    crudo_facturas: bytes,
    crudo_eps: bytes,
    *,
    nombre_facturas: str = "",
    nombre_eps: str = "",
) -> tuple[list[str], list[dict]]:
    """La lista de facturas y el consolidado de la EPS, ya leídos y validados.

    Los errores dicen QUÉ hacer, porque un 422 pelado deja al auditor
    mirando la pantalla sin saber cuál de los dos archivos estaba mal. Por
    eso llegan los nombres (24-10-2026): el aviso de un Excel que no abre
    dice cuál de los dos es.
    """
    from app.services import acta_conciliacion_armar as armador

    try:
        lista = armador.leer_lista_facturas(crudo_facturas)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(
            400,
            mensaje_al_leer_excel(e, nombre_facturas, f"No se pudo leer la lista de facturas: {e}"),
        ) from e
    if not lista:
        raise HTTPException(
            422,
            "La lista no trae ninguna factura reconocible. Se espera una columna "
            "con los números (HUS0000542497, 542497 o HUS542497).",
        )

    try:
        filas_eps, _ = armador.leer_archivo_eps(crudo_eps)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(
            400,
            mensaje_al_leer_excel(e, nombre_eps, f"No se pudo leer el archivo de la EPS: {e}"),
        ) from e
    if not filas_eps:
        raise HTTPException(
            422,
            "En el archivo de la EPS no se encontró la fila de encabezados. Se "
            "buscan las columnas FACTURA y VALOR OBJETADO (o VALOR GLOSA INICIAL).",
        )
    return lista, filas_eps


# ══ La mesa: el acta vive en el motor mientras se trabaja ═══════════════


def _descarga(nombre: str) -> str:
    """La cabecera de descarga con el nombre tal cual («ACTA Nº 899 …»), y uno
    en ASCII para el navegador que no lea `filename*`."""
    import unicodedata
    from urllib.parse import quote as _urlquote

    ascii_ = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    ascii_ = ascii_.replace('"', "").replace("\\", "") or "acta"
    return f"attachment; filename=\"{ascii_}\"; filename*=UTF-8''{_urlquote(nombre)}"


def _mesa_o_404(db, mesa_id: int):
    from app.models.db import MESA_ELIMINADA, MesaConciliacionRecord

    mesa = db.query(MesaConciliacionRecord).filter(MesaConciliacionRecord.id == mesa_id).first()
    if mesa is None:
        raise HTTPException(404, "Esa mesa de conciliación no existe.")
    if mesa.estado == MESA_ELIMINADA:
        raise HTTPException(
            404, "Esa mesa se eliminó. Se recupera en «Mesas eliminadas», junto a la lista."
        )
    return mesa


def _mesa_json(db, mesa) -> dict:
    from app.services import agenda_conciliaciones as agenda_svc
    from app.services import mesa_conciliacion as svc_mesa
    from app.services.acta_conciliacion_excel import sin_retornos_de_excel

    lineas = svc_mesa.lineas_de(db, mesa.id)
    quien = svc_mesa.tipo_de_entidad(mesa)
    cerrada = mesa.estado == svc_mesa.MESA_CERRADA
    # Lo demás de la hoja de trabajo, solo para consulta (MC-20/MC-21).
    consulta_titulos, consulta = svc_mesa.consulta_para_la_pantalla(lineas)
    return {
        "id": mesa.id,
        "estado": mesa.estado,
        "nit": mesa.nit or "",
        "razon_social": mesa.razon_social or "",
        "numero_acta": mesa.numero_acta or "",
        "periodo": mesa.periodo or "",
        "nombre_corto": mesa.nombre_corto or "",
        "nombre_corto_sugerido": svc_mesa.nombre_corto_sugerido(mesa.razon_social or ""),
        "nombre_del_archivo": svc_mesa.nombre_del_archivo(mesa),
        **svc_mesa.datos_del_tipo_de_entidad(mesa),
        "fecha_conciliacion": (
            mesa.fecha_conciliacion.date().isoformat() if mesa.fecha_conciliacion else None
        ),
        "creado_en": mesa.creado_en.isoformat() if mesa.creado_en else None,
        "creado_por": mesa.creado_por or "",
        "facturas_en_lista": mesa.facturas_en_lista or 0,
        "faltan_en_el_acta": svc_mesa.faltan_en_el_acta(mesa),
        # PN-48 (19-11-2026): la mesa agendada que quedó unida, o el aviso si
        # hay varias de esa entidad ese día y hay que escoger a mano.
        "agenda": agenda_svc.de_la_mesa(db, mesa),
        "firmas": svc_mesa.firmas_de(mesa),
        "casillas_de_firma": list(svc_mesa.CASILLAS_DE_FIRMA),
        "resumen": svc_mesa.resumen(db, mesa.id),
        "consulta_titulos": consulta_titulos,
        "lineas": [
            {
                "id": x.id,
                "orden": x.orden,
                "item": x.item or "",
                "radicado": x.radicado or "",
                "factura": x.factura or "",
                "fecha_factura": x.fecha_factura or "",
                "cod_glosa": x.cod_glosa or "",
                # Sin el «_x000D_» de Excel (mesas abiertas antes del 14-10-2026).
                "descripcion": sin_retornos_de_excel(x.descripcion or ""),
                "tipificacion": x.tipificacion or "",
                "tipo_glosa": x.tipo_glosa or "",
                "aviso": x.aviso or "",
                "valor_factura": x.valor_factura or 0.0,
                "glosa_inicial": x.glosa_inicial or 0.0,
                "valor_aceptado_tramite": x.valor_aceptado_tramite or 0.0,
                "por_conciliar": x.por_conciliar,
                "por_conciliar_a_mano": bool(x.por_conciliar_a_mano),
                "abogado": x.abogado or "",
                "acepta_ips": x.acepta_ips or 0.0,
                "levanta_entidad": x.levanta_entidad or 0.0,
                "ratificado": x.ratificado or 0.0,
                "pendiente": x.pendiente,
                "valor_refacturar": x.valor_refacturar or 0.0,
                # Lo que sale en el acta (ver `texto_del_acta`).
                "texto_conciliacion": svc_mesa.texto_del_acta(x, quien, cerrada),
                "frase_armada": svc_mesa.es_frase_armada(
                    svc_mesa.texto_del_acta(x, quien, cerrada)
                ),
                "concepto_conciliacion": x.concepto_conciliacion or "",
                **svc_mesa.estado_del_texto(x),
                # La nota crédito que la factura ya tiene (13-10-2026).
                "nota_credito_previa": x.nota_credito_previa or "",
                "valor_nc_previa": x.valor_nc_previa or 0.0,
                "centro_costo": x.centro_costo or "",
                "cuenta_contable": x.cuenta_contable or "",
                "concepto_nota": x.concepto_nota or "",
                # Valores en el orden de `consulta_titulos`, o null.
                "consulta": consulta.get(x.id),
            }
            for x in lineas
        ],
    }


def _encabezado_de_la_pantalla(nit, razon_social, numero_acta, periodo, fecha_conciliacion):
    """Las casillas que el auditor escribió arriba del acta, ya validadas."""
    from datetime import date as _date

    from app.services import acta_conciliacion_armar as armador

    fecha = None
    if fecha_conciliacion.strip():
        try:
            fecha = _date.fromisoformat(fecha_conciliacion.strip()[:10])
        except ValueError:
            raise HTTPException(422, "La fecha de conciliación va como AAAA-MM-DD.") from None
    return armador.Encabezado(
        nit=nit.strip(),
        razon_social=razon_social.strip(),
        fecha_conciliacion=fecha,
        numero_acta=numero_acta.strip(),
        periodo=periodo.strip(),
    )


_SIN_CRUCE = (
    "Ninguna de las facturas de la lista tiene glosas en el archivo de la "
    "EPS. Revise que los dos archivos sean de la misma tanda."
)


def _hay_archivos(mallas: Optional[list[UploadFile]]) -> bool:
    return any(m is not None and (m.filename or "") for m in (mallas or []))


async def _leer_mallas_subidas(mallas: Optional[list[UploadFile]]):
    """Las mallas de la entidad que subió el auditor (varios Excel y/o .zip),
    ya leídas. Ver `mallas_conciliacion_entidad.leer_mallas`."""
    import asyncio

    from app.services import mallas_conciliacion_entidad as mallas_svc

    if not _hay_archivos(mallas):
        raise HTTPException(
            422,
            "No llegó ningún archivo de la entidad. Suba las mallas (.xlsx), la carpeta "
            "que las tiene o el .zip.",
        )
    archivos = []
    total = 0
    for m in mallas or []:
        if m is None or not (m.filename or ""):
            continue
        # Se lee con tope: lo que pasa del límite ya no hace falta leerlo. Y
        # un solo tope para todo el envío: diez .zip grandes no caben juntos.
        datos = await m.read(mallas_svc.tope_de_lectura(m.filename) + 1)
        total += len(datos)
        if total > mallas_svc.MAX_TOTAL_ENVIO:
            raise HTTPException(413, mallas_svc.mensaje_envio_muy_grande())
        archivos.append((m.filename, datos))
    try:
        # Abrir cien libros con openpyxl tarda: en otro hilo, para que el
        # motor siga atendiendo las demás pantallas mientras tanto.
        lectura = await asyncio.to_thread(mallas_svc.leer_mallas, archivos)
    except mallas_svc.ArchivoMuyGrande as e:
        raise HTTPException(413, str(e)) from e
    except mallas_svc.MallasRechazadas as e:
        raise HTTPException(422, str(e)) from e
    if not lectura.archivos_leidos:
        raise HTTPException(422, mallas_svc.mensaje_ninguna_malla(lectura))
    return lectura


@router.post("/mesa/abrir", status_code=201)
async def mesa_abrir(
    facturas: Optional[UploadFile] = File(default=None),
    archivo_eps: Optional[UploadFile] = File(default=None),
    # El trabajo de conciliación de la entidad (19-10-2026): si viene, la mesa
    # se abre ya llena con lo que la entidad concilió en sus mallas.
    mallas: Optional[list[UploadFile]] = File(default=None),
    nit: str = Form(default=""),
    razon_social: str = Form(default=""),
    numero_acta: str = Form(default=""),
    periodo: str = Form(default=""),
    fecha_conciliacion: str = Form(default=""),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Arma el acta y la deja EN EL MOTOR, lista para trabajar en pantalla.

    A diferencia de `/acta-excel/armar`, que devuelve el Excel y se olvida,
    acá el acta se guarda: la audiencia dura horas y el trabajo no puede
    depender de que no se cierre una pestaña.

    Acepta un solo archivo —la hoja de trabajo o un acta ya empezada— o los
    dos de siempre (lista + consolidado de la EPS). Ver `_preparar_entrada`.
    Si además llegan las mallas de la entidad (`mallas`), la mesa se abre ya
    llena con lo que la entidad concilió, y el parte va en `mallas`.
    """
    from app.services import mesa_conciliacion as svc_mesa

    encabezado = _encabezado_de_la_pantalla(
        nit, razon_social, numero_acta, periodo, fecha_conciliacion
    )
    entrada = await _preparar_entrada(db, facturas, archivo_eps, encabezado)
    # Se revisa ANTES de crear la mesa: antes se creaba vacía y después se
    # avisaba el error, y la mesa vacía quedaba en la lista de «Retomar».
    if not entrada.resultado.acta.lineas:
        raise HTTPException(422, _SIN_CRUCE)
    # Las mallas se leen ANTES de crear la mesa: si no sirven, no queda una
    # mesa a medias en la lista de «Retomar».
    lectura = await _leer_mallas_subidas(mallas) if _hay_archivos(mallas) else None
    usuario = str(getattr(current_user, "email", "") or "")

    def _guardar_mesa() -> dict:
        # Guardar miles de renglones y devolverlos es trabajo pesado: va en
        # otro hilo para que la página siga atendiendo (23-10-2026).
        mesa = svc_mesa.abrir_con(
            db,
            entrada.resultado,
            entrada.encabezado,
            usuario=usuario,
            facturas_en_lista=len(entrada.facturas),
        )
        if lectura is None:
            return {**_mesa_json(db, mesa), "entrada": _entrada_json(entrada)}
        from app.services import mallas_conciliacion_entidad as mallas_svc

        parte = mallas_svc.aplicar_a_mesa(db, mesa.id, lectura, usuario=usuario)
        return {**_mesa_json(db, mesa), "entrada": _entrada_json(entrada), "mallas": parte}

    import asyncio

    return await asyncio.to_thread(_guardar_mesa)


@router.get("/mesa")
def mesa_listar(
    estado: str = Query(default=""),
    limite: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Las mesas, de la más nueva a la más vieja. Sin los renglones."""
    from app.models.db import MesaConciliacionRecord
    from app.services import mesa_conciliacion as svc_mesa

    from app.models.db import MESA_ELIMINADA

    q = db.query(MesaConciliacionRecord)
    if estado:
        q = q.filter(MesaConciliacionRecord.estado == estado.strip().upper())
    else:
        # Las eliminadas no salen en la lista: se piden con estado=ELIMINADA.
        q = q.filter(MesaConciliacionRecord.estado != MESA_ELIMINADA)
    filas = q.order_by(MesaConciliacionRecord.id.desc()).limit(limite).all()
    # Las cifras de todas las mesas con una sola consulta, no una por mesa (Fase 4.3 de la
    # auditoría, 08-12-2026).
    cifras = svc_mesa.resumenes(db, [m.id for m in filas])
    return [
        {
            "id": m.id,
            "estado": m.estado,
            "numero_acta": m.numero_acta or "",
            "razon_social": m.razon_social or "",
            "creado_en": m.creado_en.isoformat() if m.creado_en else None,
            "creado_por": m.creado_por or "",
            # En UTC y dicho: SQLite la devuelve sin zona, y el navegador la
            # leería como hora de Colombia (después de las 7 p. m., otro día).
            "eliminada_en": (
                m.eliminada_en.replace(tzinfo=m.eliminada_en.tzinfo or timezone.utc).isoformat()
                if m.eliminada_en
                else None
            ),
            "eliminada_por": m.eliminada_por or "",
            "resumen": cifras[m.id],
        }
        for m in filas
    ]


@router.get("/mesa/firmantes")
def mesa_firmantes(
    nit: str = Query(default=""),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Quién ha firmado actas antes, para escogerlo en vez de escribirlo.
    Va antes de `/mesa/{mesa_id}`: si no, «firmantes» se leería como un id."""
    from app.services import mesa_conciliacion as svc_mesa

    return svc_mesa.firmantes_usados(db, nit)


class FirmaIn(BaseModel):
    nombre: str = Field(default="", max_length=200)
    cargo: str = Field(default="", max_length=200)
    correo: str = Field(default="", max_length=200)


class FirmasIn(BaseModel):
    """Las cuatro firmas del acta, en el orden de sus casillas: técnico de
    glosas, auditor médico y dos por la entidad."""

    firmas: list[FirmaIn] = Field(default_factory=list, max_length=4)


@router.put("/mesa/{mesa_id}/firmas")
def mesa_guardar_firmas(
    mesa_id: int,
    body: FirmasIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Quién firma el acta (06-10-2026). Salen en el Excel y en el PDF."""
    from app.services import mesa_conciliacion as svc_mesa

    _mesa_o_404(db, mesa_id)  # una eliminada dice que se eliminó

    r = svc_mesa.guardar_firmas(
        db,
        mesa_id,
        [f.model_dump() for f in body.firmas],
        usuario=str(getattr(current_user, "email", "") or ""),
    )
    if r.get("estado") == "no_existe":
        raise HTTPException(404, "Esa mesa no existe.")
    return r


class EncabezadoMesaIn(BaseModel):
    """Los datos del acta que se escriben en la mesa. Solo se cambian los
    que vienen; un texto vacío deja la casilla en blanco."""

    nit: Optional[str] = Field(default=None, max_length=30)
    razon_social: Optional[str] = Field(default=None, max_length=300)
    numero_acta: Optional[str] = Field(default=None, max_length=60)
    periodo: Optional[str] = Field(default=None, max_length=60)
    fecha_conciliacion: Optional[date] = None
    # La entidad en el nombre del archivo (14-10-2026).
    nombre_corto: Optional[str] = Field(default=None, max_length=80)
    # EPS o ASEGURADORA en la frase del acta (19-10-2026, MC-15). Vacío: la
    # que sugiere la razón social.
    tipo_entidad: Optional[Literal["EPS", "ASEGURADORA", ""]] = None


@router.put("/mesa/{mesa_id}/encabezado")
def mesa_guardar_encabezado(
    mesa_id: int,
    body: EncabezadoMesaIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """NIT, razón social, número de acta, fecha y periodo (06-10-2026: el
    acta 14 salió con todo el encabezado en blanco y no había dónde
    escribirlo después de abrir la mesa)."""
    from app.services import mesa_conciliacion as svc_mesa

    _mesa_o_404(db, mesa_id)  # una eliminada dice que se eliminó

    r = svc_mesa.guardar_encabezado(
        db,
        mesa_id,
        body.model_dump(exclude_unset=True),
        usuario=str(getattr(current_user, "email", "") or ""),
    )
    if r.get("estado") == "no_existe":
        raise HTTPException(404, "Esa mesa no existe.")
    return r


@router.get("/mesa/{mesa_id}")
def mesa_ver(
    mesa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """La mesa con todos sus renglones, para pintarla en pantalla."""
    return _mesa_json(db, _mesa_o_404(db, mesa_id))


class LineaMesaIn(BaseModel):
    """Lo que la pantalla manda al guardar un renglón de la mesa.

    Los valores llegan como número («todo L») o como TEXTO, tal cual lo
    escribió el auditor. Con `Optional[float]` a secas, el texto «25.100» se
    convertía en 25,1 antes de llegar al lector de pesos (caso real,
    05-10-2026). `str` va primero: así el texto llega intacto y lo lee
    `mesa_conciliacion._dinero`, en pesos colombianos.
    """

    tipo_glosa: Optional[str] = None
    acepta_ips: Optional[Union[str, float]] = None
    levanta_entidad: Optional[Union[str, float]] = None
    ratificado: Optional[Union[str, float]] = None
    texto_conciliacion: Optional[str] = None
    centro_costo: Optional[str] = None
    cuenta_contable: Optional[str] = None
    concepto_nota: Optional[str] = None
    valor_refacturar: Optional[Union[str, float]] = None
    # Lo que entra a la mesa (13-10-2026): de $0 a lo glosado. Estricto: un
    # `true` no se vuelve $1 (el servicio valida el resto).
    por_conciliar: Optional[Union[StrictStr, StrictInt, StrictFloat]] = None


@router.patch("/mesa/{mesa_id}/linea/{linea_id}")
def mesa_guardar_linea(
    mesa_id: int,
    linea_id: int,
    body: LineaMesaIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Guarda un renglón mientras se negocia. Se llama a cada cambio."""
    from app.services import mesa_conciliacion as svc_mesa

    _mesa_o_404(db, mesa_id)  # una eliminada dice que se eliminó

    r = svc_mesa.guardar_linea(
        db,
        mesa_id,
        linea_id,
        body.model_dump(exclude_none=True),
        usuario=str(getattr(current_user, "email", "") or ""),
    )
    if r.get("estado") == "no_existe":
        raise HTTPException(404, "Esa mesa no existe.")
    if r.get("estado") == "no_existe_linea":
        raise HTTPException(404, "Ese renglón no es de esta mesa.")
    if r.get("estado") == "cerrada":
        raise HTTPException(409, r.get("detalle", "La mesa está cerrada."))
    if r.get("estado") == "invalido":
        raise HTTPException(422, r.get("detalle", "Ese valor no se puede guardar."))
    r["resumen"] = svc_mesa.resumen(db, mesa_id)
    return r


@router.post("/mesa/{mesa_id}/completar-con-hoja")
async def mesa_completar_con_hoja(
    mesa_id: int,
    archivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Completa una mesa ya abierta con la hoja de trabajo: lo aceptado en la
    glosa inicial y la nota crédito que cada factura ya tiene. Lo decidido en
    la mesa no se borra (ver `mesa_conciliacion.completar_con_hoja`)."""
    from app.services import acta_conciliacion_armar as armador
    from app.services import mesa_conciliacion as svc_mesa

    _mesa_o_404(db, mesa_id)
    crudo, _con_macros = await _leer_upload_acta(archivo)

    def _completar() -> dict:
        # Leer la hoja (la del 22-10-2026 tiene 11.239 renglones), emparejar y
        # devolver la mesa es trabajo pesado: va en otro hilo para que la
        # página siga atendiendo a los demás (23-10-2026).
        try:
            entrada = armador.preparar_un_archivo(crudo, armador.Encabezado())
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        except Exception as e:  # noqa: BLE001 - un libro dañado: se dice cuál fue el motivo
            raise HTTPException(
                400,
                mensaje_al_leer_excel(e, archivo.filename, f"No se pudo leer el archivo: {e}"),
            ) from e
        if entrada.forma != armador.FORMA_HOJA_DE_TRABAJO:
            # El acta que descarga la mesa no trae la nota crédito de la factura:
            # completar con ella la dejaría en blanco en toda la mesa.
            raise HTTPException(
                422,
                f"Ese archivo es un acta (hoja «{entrada.hoja}»), no la hoja de trabajo de la "
                "EPS. Para completar la mesa se sube la hoja de trabajo con la que se abrió.",
            )
        r = svc_mesa.completar_con_hoja(db, mesa_id, entrada.resultado.acta.lineas)
        if r.get("estado") == "cerrada":
            raise HTTPException(409, r.get("detalle", "La mesa está cerrada."))
        r["hoja"] = entrada.hoja
        return {**r, "mesa": _mesa_json(db, _mesa_o_404(db, mesa_id))}

    import asyncio

    return await asyncio.to_thread(_completar)


@router.post("/mesa/{mesa_id}/completar-con-mallas")
async def mesa_completar_con_mallas(
    mesa_id: int,
    mallas: Optional[list[UploadFile]] = File(default=None),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Llena una mesa ya abierta con el trabajo de conciliación que mandó la
    entidad (las mallas de la Secretaría de Salud, un Excel por radicado, o
    el .zip con sus carpetas). Lo decidido en la mesa no se pisa y lo que no
    cuadra queda para revisar (ver `mallas_conciliacion_entidad`)."""
    from app.services import mallas_conciliacion_entidad as mallas_svc
    from app.services import mesa_conciliacion as svc_mesa

    if _mesa_o_404(db, mesa_id).estado == svc_mesa.MESA_CERRADA:
        raise HTTPException(409, "Esta mesa ya se cerró: no admite cambios.")
    lectura = await _leer_mallas_subidas(mallas)
    r = mallas_svc.aplicar_a_mesa(
        db, mesa_id, lectura, usuario=str(getattr(current_user, "email", "") or "")
    )
    if r.get("estado") == "no_existe":
        raise HTTPException(404, "Esa mesa de conciliación no existe.")
    if r.get("estado") == "cerrada":
        raise HTTPException(409, r.get("detalle", "La mesa está cerrada."))
    return {**r, "mesa": _mesa_json(db, _mesa_o_404(db, mesa_id))}


@router.post("/mesa/{mesa_id}/cerrar")
def mesa_cerrar(
    mesa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Congela la mesa y aprende la tipificación que decidió una persona."""
    from app.services import mesa_conciliacion as svc_mesa

    _mesa_o_404(db, mesa_id)
    return svc_mesa.cerrar(db, mesa_id, usuario=str(getattr(current_user, "email", "") or ""))


@router.post("/mesa/{mesa_id}/reabrir")
def mesa_reabrir(
    mesa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Vuelve a abrir una mesa: la audiencia se reanudó, o se cerró antes de
    tiempo. Lo aprendido no se borra."""
    from app.services import mesa_conciliacion as svc_mesa

    _mesa_o_404(db, mesa_id)
    return svc_mesa.reabrir(db, mesa_id, usuario=str(getattr(current_user, "email", "") or ""))


@router.delete("/mesa/{mesa_id}")
def mesa_eliminar(
    mesa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Quita la mesa de la lista sin borrar nada: se recupera con
    `/restaurar` (ver `mesa_conciliacion.eliminar`)."""
    from app.services import mesa_conciliacion as svc_mesa

    mesa = _mesa_o_404(db, mesa_id)
    acta = f"Acta {mesa.numero_acta or '—'} · {mesa.razon_social or ''} · estaba {mesa.estado}"
    r = svc_mesa.eliminar(db, mesa_id, usuario=str(getattr(current_user, "email", "") or ""))
    # Queda en la auditoría, como quitar un soporte: un acta cerrada no sale
    # de la lista sin rastro.
    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="MESA_ELIMINAR",
        tabla="mesas_conciliacion",
        registro_id=mesa_id,
        detalle=acta,
    )
    return r


@router.post("/mesa/{mesa_id}/restaurar")
def mesa_restaurar(
    mesa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Devuelve a la lista una mesa eliminada, como estaba."""
    from app.services import mesa_conciliacion as svc_mesa

    r = svc_mesa.restaurar(db, mesa_id, usuario=str(getattr(current_user, "email", "") or ""))
    if r.get("estado") == "no_existe":
        raise HTTPException(404, "Esa mesa de conciliación no existe.")
    if not r.get("restaurada"):
        return r  # no estaba eliminada: nada cambió, nada que auditar
    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="MESA_RESTAURAR",
        tabla="mesas_conciliacion",
        registro_id=mesa_id,
        detalle=f"Volvió como {r.get('estado')}",
    )
    return r


@router.get("/mesa/{mesa_id}/soportes")
def mesa_soportes(
    mesa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Qué soportes tiene cada factura de la mesa.

    Va aparte de `/mesa/{id}` a propósito: consultar el índice de soportes
    puede tardar, y la tabla tiene que pintarse ya. Las insignias llegan
    después y se colocan solas.
    """
    from app.services import mesa_conciliacion as svc_mesa

    _mesa_o_404(db, mesa_id)
    return svc_mesa.soportes_de_la_mesa(db, mesa_id)


@router.get("/mesa/{mesa_id}/respuesta-glosa/archivo")
def mesa_archivo_de_la_respuesta(
    mesa_id: int,
    factura: str = Query(..., min_length=3, max_length=60),
    # El número estable del archivo (sale de su ruta): no cambia si el índice
    # se rehace con el renglón abierto.
    archivo: str = Query(..., pattern="^[0-9a-f]{16}$"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Abre un archivo de la respuesta de glosa que ya se envió (19-10-2026,
    MC-16), en el mismo visor de los soportes.

    La ruta del disco nunca viene de la pantalla: se recibe la factura y el
    número del archivo, y solo se sirve si la factura está en esta mesa, el
    archivo es de esa factura y está dentro de RESPUESTA GLOSAS (GI-GR-DEV).
    Abrirlo queda en la auditoría, como un soporte de radicación.
    """
    from pathlib import Path

    from fastapi.responses import FileResponse

    from app.services import mesa_conciliacion as svc_mesa
    from app.services import respuestas_glosa_enviadas as enviadas

    _mesa_o_404(db, mesa_id)
    if not any((x.factura or "") == factura for x in svc_mesa.lineas_de(db, mesa_id)):
        raise HTTPException(404, "Esa factura no está en esta mesa.")
    ruta = enviadas.ruta_del_archivo(factura, archivo)
    if ruta is None:
        raise HTTPException(
            404,
            "Ese archivo no está entre lo enviado de esa factura, o ya no está en la carpeta.",
        )
    try:
        AuditRepository(db).registrar(
            usuario_email=current_user.email,
            usuario_rol=getattr(current_user, "rol", "") or "",
            accion="VER_RESPUESTA_GLOSA_ENVIADA",
            tabla="respuestas_glosa_share",
            detalle=f"mesa={mesa_id} factura={factura[:50]} archivo={Path(ruta).name[:120]}",
        )
    except Exception:
        pass  # adorno: AuditRepository.registrar ya avisa si no pudo anotar ([REGISTRO])
    media = {
        ".pdf": "application/pdf",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".xml": "application/xml",
        ".json": "application/json",
        ".txt": "text/plain; charset=utf-8",
    }.get(Path(ruta).suffix.lower(), "application/octet-stream")
    return FileResponse(
        ruta,
        media_type=media,
        filename=Path(ruta).name,
        content_disposition_type="inline",
        headers={"Cache-Control": "private, no-store"},
    )


class SugerenciaOut(BaseModel):
    """Lo que el motor sugiere para un renglón. Sugiere, no decide."""

    accion: str  # NO_ACEPTAR, DECIDE_EL_MEDICO o REVISAR (ACEPTAR y ACEPTAR_PARCIAL: hasta P-260)
    titulo: str
    razones: list[str]
    valor_aceptado: float = 0.0
    # P-260: lo que el hospital ya aceptó en el trámite (un dato, no una cifra sugerida).
    aceptado_en_el_tramite: float = 0.0


@router.get("/mesa/{mesa_id}/sugerencias", response_model=dict[int, SugerenciaOut])
def mesa_sugerencias(
    mesa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """¿Aceptar o no aceptar? La sugerencia de cada renglón, con sus razones.

    Pedido de Yesid (06-10-2026). Va aparte, como los soportes, porque
    consulta el índice de soportes y el historial: la tabla se pinta ya y
    las sugerencias llegan después. Ver `app/services/sugerencia_mesa.py`.
    """
    from app.services import mesa_conciliacion as svc_mesa
    from app.services import sugerencia_mesa

    mesa = _mesa_o_404(db, mesa_id)
    return sugerencia_mesa.sugerencias_de_la_mesa(
        db, mesa, svc_mesa.soportes_de_la_mesa(db, mesa_id, con_enviadas=False)
    )


@router.get("/mesa/{mesa_id}/linea/{linea_id}")
def mesa_ver_linea(
    mesa_id: int,
    linea_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """El detalle de un renglón: dictamen, soportes y comentarios del equipo.

    Es lo que se abre en la audiencia cuando la EPS sostiene una glosa y hay
    que responder «¿qué tenemos para refutar esto?» sin salir de la mesa.
    """
    from app.services import mesa_conciliacion as svc_mesa

    _mesa_o_404(db, mesa_id)
    r = svc_mesa.detalle_linea(db, mesa_id, linea_id)
    if r.get("estado") == "no_existe":
        raise HTTPException(404, "Ese renglón no es de esta mesa.")
    return r


@router.get("/mesa/{mesa_id}/soportes-subidos")
def mesa_soportes_subidos(
    mesa_id: int,
    factura: str = Query("", max_length=50),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Los soportes que se subieron EN esta mesa (no los del archivo)."""
    from app.services import mesa_conciliacion as svc_mesa

    _mesa_o_404(db, mesa_id)
    return svc_mesa.soportes_subidos(db, mesa_id, factura)


@router.post("/mesa/{mesa_id}/soportes-subidos", status_code=201)
async def mesa_subir_soporte(
    mesa_id: int,
    factura: str = Form(..., max_length=50),
    nota: str = Form("", max_length=500),
    archivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Sube un soporte en plena audiencia (PDF o imagen).

    Una mesa cerrada no recibe archivos: el acta ya se firmó y meterle
    evidencia después la haría dejar de cuadrar con lo que se acordó.
    """
    from app.services import mesa_conciliacion as svc_mesa

    mesa = _mesa_o_404(db, mesa_id)
    if (mesa.estado or "").upper() == "CERRADA":
        raise HTTPException(
            409,
            "Esta mesa ya está cerrada. Para agregarle soportes hay que "
            "reabrirla, y eso lo autoriza un coordinador.",
        )

    factura = (factura or "").strip()
    if not factura:
        raise HTTPException(422, "No se indicó a qué factura pertenece el soporte.")
    nombre = archivo.filename or "archivo"
    # 24-10-2026, inventario con evidencia: la ruta hacía archivo.read() y
    # tenía el archivo entero en memoria antes de mirar el tope. Ahora se
    # escribe por pedazos de 1 MB y se corta a los 50 MB mientras llega, que
    # es lo que guardar_soporte_en_disco ya hacía y nadie llamaba.
    try:
        mime, relativa, tamano, sha256 = await svc_mesa.guardar_soporte_en_disco(
            archivo, nombre, archivo.content_type or ""
        )
    except svc_mesa.SoporteRechazado as e:
        # 422 y no 500: el archivo está mal, el motor no. El texto del
        # motivo es el que ve el auditor en pantalla.
        raise HTTPException(422, str(e))
    try:
        return svc_mesa.registrar_soporte(
            db,
            mesa_id=mesa_id,
            factura=factura,
            nombre=nombre,
            mime=mime,
            ruta_relativa=relativa,
            tamano=tamano,
            sha256=sha256,
            autor=current_user.email,
            nota=nota,
        )
    except Exception:
        # Sin su renglón en la base, el archivo no lo encuentra nadie. Pero si
        # el error llegó después de guardar el renglón, el archivo se queda:
        # borrarlo dejaba un soporte listado que ya no se puede bajar
        # (revisión en contra del 24-10-2026).
        from app.models.db import SoporteMesaRecord

        try:
            db.rollback()
            guardado = (
                db.query(SoporteMesaRecord.id)
                .filter(SoporteMesaRecord.ruta_relativa == relativa)
                .first()
            )
        except Exception:  # noqa: BLE001 — sin poder mirar, el archivo se queda
            guardado = True
        if not guardado:
            (svc_mesa.carpeta_de_soportes() / relativa).unlink(missing_ok=True)
        raise


@router.get("/mesa/{mesa_id}/soportes-subidos/{soporte_id}")
def mesa_bajar_soporte(
    mesa_id: int,
    soporte_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Baja un soporte subido en la mesa."""
    from urllib.parse import quote as _urlquote

    from fastapi.responses import FileResponse, Response

    from app.services import mesa_conciliacion as svc_mesa

    _mesa_o_404(db, mesa_id)
    encontrado = svc_mesa.ruta_del_soporte(db, mesa_id, soporte_id)
    if encontrado is None:
        raise HTTPException(404, "Ese soporte no es de esta mesa.")
    reg, ruta = encontrado

    # El nombre lo puso quien subió el archivo. Sin sanear, unas comillas o
    # un salto de línea rompen la cabecera o inyectan otra.
    seguro = "".join(c for c in (reg.nombre or "soporte") if c.isalnum() or c in "._- ")[:120]
    seguro = seguro.strip() or "soporte"
    cabeceras = {
        "Content-Disposition": "attachment; filename=\"%s\"; filename*=UTF-8''%s"
        % (seguro, _urlquote(reg.nombre or "soporte"))
    }
    tipo = reg.mime_type or "application/octet-stream"

    if ruta is not None:
        # FileResponse lo manda por pedazos: un escaneo de 40 MB no pasa
        # entero por la memoria del contenedor.
        return FileResponse(path=str(ruta), media_type=tipo, headers=cabeceras)

    # Los soportes subidos antes del 08-09-2026 viven en la base.
    datos = svc_mesa.contenido_del_soporte(reg)
    if datos is None:
        raise HTTPException(
            404,
            "El archivo de este soporte ya no está. Quedó su registro (quién lo "
            "subió y cuándo), pero hay que volver a cargarlo.",
        )
    return Response(content=datos, media_type=tipo, headers=cabeceras)


@router.delete("/mesa/{mesa_id}/soportes-subidos/{soporte_id}")
def mesa_borrar_soporte(
    mesa_id: int,
    soporte_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Quita un soporte subido por error."""
    from app.services import mesa_conciliacion as svc_mesa

    mesa = _mesa_o_404(db, mesa_id)
    if (mesa.estado or "").upper() == "CERRADA":
        raise HTTPException(409, "Esta mesa ya está cerrada: sus soportes no se tocan.")
    if not svc_mesa.borrar_soporte_subido(db, mesa_id, soporte_id):
        raise HTTPException(404, "Ese soporte no es de esta mesa.")
    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="MESA_BORRAR_SOPORTE",
        tabla="soportes_mesa",
        registro_id=soporte_id,
        detalle=f"Mesa {mesa_id}",
    )
    return {"ok": True}


class ComentarioMesaIn(BaseModel):
    texto: str = Field(..., min_length=1, max_length=4000)


@router.post("/mesa/{mesa_id}/linea/{linea_id}/comentario", status_code=201)
def mesa_comentar_linea(
    mesa_id: int,
    linea_id: int,
    body: ComentarioMesaIn,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Un comentario del equipo sobre la glosa de este renglón.

    Se guarda contra la GLOSA, no contra la mesa: la misma glosa puede
    volver a otra audiencia, y lo que anotó un compañero sirve las dos veces.
    Por eso reusa `comentarios_glosa` en vez de una tabla nueva.
    """
    from app.models.db import ComentarioGlosaRecord, MesaLineaRecord

    _mesa_o_404(db, mesa_id)
    linea = (
        db.query(MesaLineaRecord)
        .filter(MesaLineaRecord.id == linea_id)
        .filter(MesaLineaRecord.mesa_id == mesa_id)
        .first()
    )
    if linea is None:
        raise HTTPException(404, "Ese renglón no es de esta mesa.")
    if not linea.glosa_id:
        raise HTTPException(
            409,
            "Este renglón no está enlazado a una glosa del motor: vino en el "
            "archivo de la EPS y no se recibió por el flujo normal, así que no "
            "hay dónde guardar el comentario.",
        )

    comentario = ComentarioGlosaRecord(
        glosa_id=linea.glosa_id,
        autor_email=str(getattr(current_user, "email", "") or "")[:200],
        autor_nombre=str(getattr(current_user, "nombre", "") or "")[:200] or None,
        autor_rol=str(getattr(current_user, "rol", "") or "")[:40] or None,
        texto=body.texto.strip(),
    )
    db.add(comentario)
    db.commit()
    db.refresh(comentario)
    return {"id": comentario.id, "glosa_id": linea.glosa_id}


# El acta que sale del motor es .xlsx desde el 06-10-2026 (pedido de Yesid;
# ver `acta_conciliacion_armar.escribir_en_modelo`). La ruta vieja .xlsm se
# deja viva para una pantalla que haya quedado abierta con el código de antes.
_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# El modelo del acta: el MODELO_ACTA_2026 que pasó Yesid el 06-10-2026,
# guardado en .xlsx (él lo pidió así: «que no sea en xlsm sino en xlsx»).
RUTA_MODELO_ACTA = "plantillas/ACTA_SINAC_2026.xlsx"


@router.get("/mesa/{mesa_id}/acta.xlsx", dependencies=[Depends(tope_por_minuto("60/minute"))])
@router.get(
    "/mesa/{mesa_id}/acta.xlsm",
    include_in_schema=False,
    dependencies=[Depends(tope_por_minuto("60/minute"))],
)
def mesa_descargar(
    mesa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """El acta del formato oficial con lo que se concilió en la mesa."""
    import io as _io
    from pathlib import Path as _Path

    from fastapi.responses import StreamingResponse

    from app.services import mesa_conciliacion as svc_mesa

    mesa = _mesa_o_404(db, mesa_id)
    modelo = _Path(RUTA_MODELO_ACTA)
    if not modelo.is_file():
        raise HTTPException(503, f"Falta el modelo del acta en el servidor ({RUTA_MODELO_ACTA}).")
    try:
        libro = svc_mesa.a_excel(db, mesa, modelo.read_bytes())
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"No se pudo generar el acta: {e}") from e

    return StreamingResponse(
        _io.BytesIO(libro),
        media_type=_XLSX,
        headers={"Content-Disposition": _descarga(svc_mesa.nombre_del_archivo(mesa) + ".xlsx")},
    )


_PDF = "application/pdf"


@router.get("/mesa/{mesa_id}/acta.pdf", dependencies=[Depends(tope_por_minuto("60/minute"))])
def mesa_descargar_pdf(
    mesa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """El acta para firmar, en PDF, con la cara del acta N° 868 (pedido de
    Yesid, 06-10-2026: «el PDF que se debe descargar es así como el que le
    envío»). Trae lo mismo que el Excel de la mesa."""
    import io as _io
    from pathlib import Path as _Path

    from fastapi.responses import StreamingResponse

    from app.services import mesa_conciliacion as svc_mesa

    mesa = _mesa_o_404(db, mesa_id)
    modelo = _Path(RUTA_MODELO_ACTA)
    if not modelo.is_file():
        raise HTTPException(503, f"Falta el modelo del acta en el servidor ({RUTA_MODELO_ACTA}).")
    try:
        pdf = svc_mesa.a_pdf(db, mesa, modelo.read_bytes())
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"No se pudo generar el PDF del acta: {e}") from e

    return StreamingResponse(
        _io.BytesIO(pdf),
        media_type=_PDF,
        headers={"Content-Disposition": _descarga(svc_mesa.nombre_del_archivo(mesa) + ".pdf")},
    )


@router.get(
    "/mesa/{mesa_id}/acta-optimizada.xlsx", dependencies=[Depends(tope_por_minuto("60/minute"))]
)
@router.get(
    "/mesa/{mesa_id}/acta-optimizada.xlsm",
    include_in_schema=False,
    dependencies=[Depends(tope_por_minuto("60/minute"))],
)
def mesa_descargar_optimizada(
    mesa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """La misma acta de la mesa, ya optimizada: con el resultado de cada
    renglón y la hoja REVISION con lo que falta antes de firmar.

    Pedido de Yesid (05-10-2026): al terminar la mesa, bajar también el Excel
    «como el de FAMISANAR optimizado», sin tener que descargar el acta y
    volverla a subir en «Acta de la mesa (Excel)». Es el mismo optimizador.
    """
    import io as _io
    from pathlib import Path as _Path

    from fastapi.responses import StreamingResponse

    from app.services import acta_conciliacion_excel as acta_x
    from app.services import mesa_conciliacion as svc_mesa

    mesa = _mesa_o_404(db, mesa_id)
    modelo = _Path(RUTA_MODELO_ACTA)
    if not modelo.is_file():
        raise HTTPException(503, f"Falta el modelo del acta en el servidor ({RUTA_MODELO_ACTA}).")
    try:
        libro = svc_mesa.a_excel(db, mesa, modelo.read_bytes())
        optimizado, resumen = acta_x.optimizar(libro, es_xlsm=False)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"No se pudo generar el acta optimizada: {e}") from e

    nombre = svc_mesa.nombre_del_archivo(mesa, sufijo="OPTIMIZADA") + ".xlsx"
    return StreamingResponse(
        _io.BytesIO(optimizado),
        media_type=_XLSX,
        headers={
            "Content-Disposition": _descarga(nombre),
            "X-Hallazgos": str(len(resumen["hallazgos"])),
            "X-Lista-Para-Firmar": "1" if resumen["lista_para_firmar"] else "0",
            # «Lista para firmar» quiere decir que el acta CUADRA, no que
            # todo esté repartido: los pendientes se dicen aparte para que la
            # pantalla no los dé por terminados.
            "X-Renglones-Pendientes": str(resumen["lineas_pendientes"]),
        },
    )


@router.post("/acta-excel/armar", dependencies=[Depends(tope_por_minuto("60/minute"))])
async def acta_excel_armar(
    facturas: Optional[UploadFile] = File(
        default=None, description="La hoja de trabajo, un acta empezada o la lista de facturas"
    ),
    archivo_eps: Optional[UploadFile] = File(
        default=None, description="Consolidado que manda la EPS (opcional)"
    ),
    nit: str = Form(default=""),
    razon_social: str = Form(default=""),
    numero_acta: str = Form(default=""),
    periodo: str = Form(default=""),
    fecha_conciliacion: str = Form(default=""),
    solo_revisar: bool = Form(default=False),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Arma el ACTA SINAC desde la hoja de trabajo, desde un acta empezada, o
    desde la lista de facturas con el archivo de la EPS.

    Reemplaza el copiado a mano de renglón por renglón. Con `solo_revisar`
    devuelve el parte sin generar el archivo: cuántas líneas salen, cuánto
    hay para conciliar y qué casillas quedan para una persona.

    Sale el formato oficial en .xlsx (desde el 06-10-2026), del tamaño
    exacto del acta y con la fila de TOTALES llena.
    """
    import io as _io
    from pathlib import Path as _Path

    from fastapi.responses import StreamingResponse

    from app.services import acta_conciliacion_armar as armador

    encabezado = _encabezado_de_la_pantalla(
        nit, razon_social, numero_acta, periodo, fecha_conciliacion
    )
    entrada = await _preparar_entrada(db, facturas, archivo_eps, encabezado)
    resultado = entrada.resultado
    encabezado = entrada.encabezado

    parte = {
        "lineas": len(resultado.acta.lineas),
        "facturas_con_glosa": resultado.acta.cantidad_facturas_declarada,
        "valor_a_conciliar": resultado.acta.valor_a_conciliar_declarado,
        "facturas_en_lista": len(entrada.facturas),
        "sin_glosas": resultado.sin_glosas[:100],
        "fuera_de_lista": resultado.fuera_de_lista[:100],
        "avisos": _avisos_agrupados(resultado.avisos)[:100],
        "total_avisos": len(resultado.avisos),
        "forma": entrada.forma,
        "hoja": entrada.hoja,
        "otras_hojas": entrada.otras_hojas[:20],
    }
    if solo_revisar:
        return parte

    if not resultado.acta.lineas:
        raise HTTPException(422, _SIN_CRUCE)

    modelo = _Path(RUTA_MODELO_ACTA)
    if not modelo.is_file():
        raise HTTPException(
            503,
            f"Falta el modelo del acta en el servidor ({RUTA_MODELO_ACTA}).",
        )

    import asyncio

    try:
        # En otro hilo: con 11.239 renglones son unos 25 s, y la página no
        # puede quedarse quieta para los demás mientras tanto.
        libro = await asyncio.to_thread(
            armador.escribir_en_modelo, resultado, modelo.read_bytes(), encabezado
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"No se pudo escribir el acta sobre el modelo: {e}") from e

    from app.services import mesa_conciliacion as svc_mesa

    # El nombre de la gestión documental de SINAC, como en la mesa (14-10-2026).
    nombre = (
        svc_mesa.nombre_de_archivo_del_acta(
            encabezado.numero_acta or "", encabezado.razon_social or ""
        )
        + ".xlsx"
    )
    import json as _json

    return StreamingResponse(
        _io.BytesIO(libro),
        media_type=_XLSX,
        headers={
            "Content-Disposition": _descarga(nombre),
            "X-Acta-Parte": _json.dumps(
                {k: parte[k] for k in ("lineas", "facturas_con_glosa", "total_avisos")}
            ),
        },
    )


@router.post("/acta-excel/aprender")
async def acta_excel_aprender(
    archivo: UploadFile = File(...),
    numero_acta: str = Form(default=""),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Guarda la tipificación que decidió una persona en el acta trabajada.

    Lo que se aprende acá es lo que el armador no puede deducir: si una glosa
    de pertinencia es MIXTA o MÉDICO. La próxima vez que esa factura y ese
    código aparezcan, salen llenos.
    """
    from app.services import acta_conciliacion_armar as armador

    contenido, _ = await _leer_upload_acta(archivo)
    acta = _acta_o_400(contenido)
    parte = armador.aprender(
        db,
        acta.lineas,
        numero_acta=numero_acta.strip(),
        usuario=str(getattr(current_user, "email", "") or ""),
    )
    return {"aprendido": parte, "lineas_del_acta": len(acta.lineas)}


@router.post("/acta-excel/revisar")
async def acta_excel_revisar(
    archivo: UploadFile = File(...),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Cuadra el acta sin producir archivos: qué reparte de más, qué
    pendiente no coincide, qué línea quedó conciliada sin texto. Es el
    «ver qué sale» antes de descargar nada."""
    from app.services import acta_conciliacion_excel as acta_x

    contenido, _ = await _leer_upload_acta(archivo)
    acta = _acta_o_400(contenido)
    resumen = acta_x.revisar(acta)
    return {
        "entidad": acta.razon_social,
        "nit": acta.nit,
        "periodo": acta.periodo,
        **resumen,
        # Los primeros hallazgos alcanzan para saber por dónde empezar;
        # el detalle completo va en la hoja REVISION del Excel optimizado.
        "hallazgos": resumen["hallazgos"][:60],
        "sin_decidir": resumen["sin_decidir"][:60],
    }


@router.post("/acta-excel/optimizar", dependencies=[Depends(tope_por_minuto("60/minute"))])
async def acta_excel_optimizar(
    archivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Devuelve el MISMO libro (macros, logos y hojas intactas) con el
    resultado de cada línea, la hoja REVISION con los hallazgos y los
    indicadores recalculados."""
    import io as _io
    import json as _json

    from fastapi.responses import StreamingResponse

    from app.services import acta_conciliacion_excel as acta_x

    contenido, es_xlsm = await _leer_upload_acta(archivo)
    _acta_o_400(contenido)  # valida formato antes de trabajar
    try:
        salida, resumen = acta_x.optimizar(contenido, es_xlsm=es_xlsm)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "No se pudo optimizar el acta: revisar el formato del libro.")

    # Expediente: queda constancia de quién pasó el acta y cómo cuadró.
    try:
        AuditRepository(db).registrar(
            usuario_email=current_user.email,
            usuario_rol=current_user.rol,
            accion="ACTA_EXCEL_OPTIMIZADA",
            tabla="conciliaciones",
            campo="LISTA" if resumen["lista_para_firmar"] else "CON_HALLAZGOS",
            valor_nuevo=(archivo.filename or "acta")[:200],
            detalle=_json.dumps(
                {
                    "resumen": {
                        "facturas": resumen["facturas"],
                        "lineas": resumen["lineas"],
                        "glosado": resumen["glosado"],
                        "levanta_entidad": resumen["levanta_entidad"],
                        "ratificado": resumen["ratificado"],
                        "pendiente": resumen["pendiente_calculado"],
                        "hallazgos": len(resumen["hallazgos"]),
                    }
                },
                ensure_ascii=False,
            )[:1900],
        )
        db.commit()
    except Exception:
        pass  # adorno: AuditRepository.registrar ya avisa si no pudo anotar ([REGISTRO])

    ext = "xlsm" if es_xlsm else "xlsx"
    media = (
        "application/vnd.ms-excel.sheet.macroEnabled.12"
        if es_xlsm
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    from app.api.routers.automatizaciones import _nombre_para_header

    base = _nombre_para_header((archivo.filename or "acta").rsplit(".", 1)[0][:80])
    return StreamingResponse(
        _io.BytesIO(salida),
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="{base}_OPTIMIZADA.{ext}"',
            "X-Hallazgos": str(len(resumen["hallazgos"])),
            "X-Lista-Para-Firmar": "1" if resumen["lista_para_firmar"] else "0",
            # Lo que sigue sin decidir: el acta lo firma ratificado (10-11-2026).
            "X-Sin-Decidir": acta_x.cabecera_sin_decidir(resumen),
        },
    )


@router.post("/acta-excel/pdf", dependencies=[Depends(tope_por_minuto("60/minute"))])
async def acta_excel_pdf(
    archivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """El acta para firmar, en PDF, desde el Excel de la mesa: con la cara
    del acta N° 868 (logos, encabezado, las 21 columnas, TOTAL, mérito
    ejecutivo y las firmas leídas del propio libro).

    Hasta el 06-10-2026 devolvía una página web para imprimir con Ctrl+P.
    Los hallazgos de cuadre no se imprimen en el acta: van en el encabezado
    `X-Hallazgos` y la pantalla los avisa antes de firmar."""
    import io as _io
    import json as _json
    from pathlib import Path as _Path

    from fastapi.responses import StreamingResponse

    from app.services import acta_conciliacion_excel as acta_x
    from app.services.acta_conciliacion_pdf import pdf_acta

    contenido, _ = await _leer_upload_acta(archivo)
    acta = _acta_o_400(contenido)
    resumen = acta_x.revisar(acta)
    modelo = _Path(RUTA_MODELO_ACTA)
    try:
        pdf = pdf_acta(acta, modelo.read_bytes() if modelo.is_file() else None)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"No se pudo generar el PDF del acta: {e}") from e

    try:
        AuditRepository(db).registrar(
            usuario_email=current_user.email,
            usuario_rol=current_user.rol,
            accion="ACTA_EXCEL_PDF",
            tabla="conciliaciones",
            campo="LISTA" if resumen["lista_para_firmar"] else "CON_HALLAZGOS",
            valor_nuevo=(archivo.filename or "acta")[:200],
            detalle=_json.dumps(
                {
                    "entidad": acta.razon_social,
                    "facturas": resumen["facturas"],
                    "glosado": resumen["glosado"],
                    "hallazgos": len(resumen["hallazgos"]),
                },
                ensure_ascii=False,
            )[:1900],
        )
        db.commit()
    except Exception:
        pass  # adorno: AuditRepository.registrar ya avisa si no pudo anotar ([REGISTRO])

    base = (archivo.filename or "ACTA").rsplit(".", 1)[0].replace(" ", "_")[:80]
    return StreamingResponse(
        _io.BytesIO(pdf),
        media_type=_PDF,
        headers={
            "Content-Disposition": f'attachment; filename="{base}.pdf"',
            "X-Hallazgos": str(len(resumen["hallazgos"])),
            "X-Sin-Decidir": acta_x.cabecera_sin_decidir(resumen),
        },
    )


class SimuladorConciliacionInput(BaseModel):
    postura_hus: str


@router.post("/{conciliacion_id}/simulador/")
def simular_conciliacion(
    conciliacion_id: int,
    datos: SimuladorConciliacionInput,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Qué le va a contestar la EPS en la audiencia, y con qué responderle.

    20-08-2026. El botón «Simular» del panel de conciliaciones existía en
    pantalla desde hacía tiempo y llamaba a esta ruta, que NUNCA se
    implementó: el auditor escribía su postura, esperaba, y le salía «No se
    pudo simular». La función que hace el trabajo —`preparar_audiencia`— sí
    estaba hecha y ya se usaba en otra pantalla; solo faltaba conectarla acá y
    devolver los campos con los nombres que este panel espera.

    Nada de esto lo inventa una IA: los contraargumentos salen del catálogo por
    tipo de glosa y la probabilidad es la tasa REAL de levantamiento de esa EPS
    en audiencias anteriores. Si no hay historia con esa EPS, la probabilidad
    va vacía y en pantalla sale «—»: es preferible a poner un número inventado
    del que después alguien tome una decisión de plata.
    """
    from app.services.conciliador_ia import preparar_audiencia

    conc = ConciliacionRepository(db).obtener_por_id(conciliacion_id)
    if not conc:
        raise HTTPException(status_code=404, detail="La conciliación no existe.")

    postura = (datos.postura_hus or "").strip()
    if len(postura) < 20:
        raise HTTPException(
            status_code=400,
            detail="Escriba la postura del HUS con al menos 20 caracteres.",
        )

    if not conc.glosa_id:
        raise HTTPException(
            status_code=400,
            detail="Esta conciliación no está ligada a una glosa, así que no hay "
            "historia con la cual compararla.",
        )

    material = preparar_audiencia(db, conc.glosa_id)
    if not material:
        raise HTTPException(status_code=404, detail="No se encontró la glosa de esta conciliación.")

    stats = material.get("estadistica_eps") or {}
    tasa = stats.get("tasa_levantamiento_pct")
    n_previas = stats.get("n_audiencias_previas") or 0

    contras = []
    for ca in material.get("contraargumentos") or []:
        contras.append(
            {
                "titulo": ca.get("titulo", ""),
                # El panel muestra `texto` como el argumento de la EPS y
                # `respuesta_sugerida_hus` como la réplica del hospital.
                "texto": ca.get("texto") or ca.get("titulo", ""),
                "respuesta_sugerida_hus": ca.get("respuesta_sugerida", ""),
                "frecuencia_estimada": ca.get("frecuencia_estimada", ""),
            }
        )

    if n_previas:
        origen = (
            f"Histórico real: {n_previas} audiencia(s) previa(s) con esta EPS "
            f"(no es una estimación de IA)."
        )
    else:
        origen = (
            "Sin audiencias previas registradas con esta EPS: no hay base para "
            "estimar una probabilidad, y no se inventa una."
        )

    consejo = material.get("recomendacion_tactica") or ""
    valor_min = material.get("valor_minimo_aceptable") or 0
    if valor_min:
        consejo = f"{consejo}\n\nValor mínimo aceptable sugerido: ${int(valor_min):,}".replace(
            ",", "."
        )
    normas = material.get("normas_clave") or []
    if normas:
        consejo = f"{consejo}\n\nNormas clave: " + " · ".join(normas)

    return {
        "conciliacion_id": conciliacion_id,
        "glosa_id": conc.glosa_id,
        "probabilidad_exito_hus": tasa,
        "_modelo": origen,
        "contraargumentos": contras,
        "consejo_estrategico": consejo.strip(),
        "postura_hus_evaluada": postura[:2000],
        "estadistica_eps": stats,
    }
