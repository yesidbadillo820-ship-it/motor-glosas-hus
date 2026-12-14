"""La entrada única (06-11-2026): subir el libro de Cartera y ver qué encontró el motor.

POST /entrada-unica/procesos                 — subir el libro (contesta enseguida, 202)
GET  /entrada-unica/procesos                 — los procesos (los propios; coordinación, todos)
GET  /entrada-unica/procesos/{id}            — cómo va, el resultado y el historial
POST /entrada-unica/procesos/{id}/decisiones — anotar una autorización (quién y cuándo)
GET  /entrada-unica/procesos/{id}/reporte    — el reporte en Excel
GET  /entrada-unica/procesos/{id}/avance     — cómo va cada entidad del libro, contado ahora
GET  /entrada-unica/control-de-envios.xlsx   — lo enviado a las entidades, en un Excel

El paquete de COOSALUD (03-12-2026, CO-32, `app/services/paquete_coosalud.py`): el
mismo POST /entrada-unica/procesos recibe el ZIP que se baja del portal VCO y lo arma por
detrás (consolidados, planilla de VCO, plazos, listas, calidad y LEEME).
POST /entrada-unica/procesos/{id}/paquete            — volver a armarlo (otra hoja o fecha)
GET  /entrada-unica/procesos/{id}/paquete/zip        — la entrega completa, en un ZIP
GET  /entrada-unica/procesos/{id}/paquete/archivo    — un archivo de la entrega (?ruta=…)
POST /entrada-unica/procesos/{id}/paquete/vco        — el piloto a la cola de VCO (Lotes),
                                                        o el resto con {"resto": true}
Los OBJECIONES para DGH del paquete (CO-32, Parte 3; CO-16 a CO-24):
POST /entrada-unica/procesos/{id}/paquete/base-dgh/buscar — el robot del PC busca la base
POST /entrada-unica/procesos/{id}/paquete/objeciones      — armarlos (con base, errores de
                                                            DGH, ya objetadas u orden DGH-01)
GET  /entrada-unica/procesos/{id}/paquete/objeciones/zip     — todos, sin los de un lote ROJO
GET  /entrada-unica/procesos/{id}/paquete/objeciones/archivo — uno (?ruta=…)
El MASIVO para el Ing. desde el paquete (CO-32, Parte 4; CO-25 a CO-30):
POST /entrada-unica/procesos/{id}/paquete/masivo          — armarlo, con el export de SEGUIMIENTO
GET  /entrada-unica/procesos/{id}/paquete/masivo/zip      — todo, sin un MASIVO en ROJO
GET  /entrada-unica/procesos/{id}/paquete/masivo/archivo  — uno (?ruta=…)
El GI y su carpeta (CO-32, Parte 5; CO-31):
POST /entrada-unica/procesos/{id}/paquete/gi              — el GI: Excel de entrada y robot del PC
GET  /entrada-unica/procesos/{id}/paquete/gi/archivo      — el Excel, el control (?ruta=…)
La copia del paquete en el PC (CO-02):
POST /entrada-unica/procesos/{id}/paquete/al-pc           — «Guardar en el PC» (robot del PC)
La respuesta del paquete en la bandeja (P-300):
GET  /entrada-unica/procesos/{id}/paquete/bandeja         — qué se anotaría (no cambia nada)
POST /entrada-unica/procesos/{id}/paquete/bandeja         — anotarlo, y radicar con el GI

Las dos últimas son del 01-12-2026 (Yesid: «dale, arranque con la 1 y la 2»). Su
lógica está en `app/services/avance_del_libro.py` y `app/services/control_de_envios.py`.

El MASIVO para el Ing. Nelson (01-12-2026, `app/services/masivo_del_ing.py`):
POST /entrada-unica/procesos/{id}/masivo-del-ing — el ZIP con lo listo de ese libro
POST /entrada-unica/masivo-del-ing               — lo mismo, con un export de SEGUIMIENTO
                                                    que se sube aparte

El robot de la entidad desde el proceso (06-11-2026, entrega 2):
GET  /entrada-unica/procesos/{id}/envios          — cada factura con su estado en el portal
POST /entrada-unica/procesos/{id}/revision-previa — encolar la revisión previa (no escribe nada)
POST /entrada-unica/procesos/{id}/enviar          — encolar el envío autorizado de UNA factura
GET  /entrada-unica/envios/{id}                   — una factura, con su historia
GET  /entrada-unica/envios/{id}/evidencia         — el PDF del aviso del portal

Las del agente del PC (con su llave, `X-Agente-Token`), que usa el robot:
GET  /entrada-unica/agente/procesos/{id}/libro — el libro del proceso
POST /entrada-unica/agente/evidencias          — el PDF del aviso de un envío
POST /entrada-unica/agente/resultados          — cómo quedó cada factura de la corrida
GET  /entrada-unica/agente/procesos/{id}/facturas — las facturas de un paquete de COOSALUD
POST /entrada-unica/agente/procesos/{id}/base-dgh — la base de DGH que armó el robot
GET  /entrada-unica/agente/procesos/{id}/excel-gi — el Excel de entrada del robot del GI
POST /entrada-unica/agente/procesos/{id}/gi       — el control que devolvió el robot del GI
GET  /entrada-unica/agente/procesos/{id}/al-pc    — todo el paquete, para dejarlo en el PC

La lógica está en `app/services/entrada_unica.py` (la revisión),
`app/services/procesos_entrada.py` (el proceso y su historial) y
`app/services/envios_factura.py` (el estado de cada factura). La pantalla es
`static/v2/v2-entrada.js`.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_coordinador_o_admin_no_gestor
from app.api.routers.lotes import verificar_token_agente
from app.core.tz import TZ_BOGOTA, ahora_utc
from app.database import get_db
from app.models.db import EnvioFacturaRecord, ProcesoEntradaRecord, UsuarioRecord
from app.models.schemas import AvanceDelLibroOut
from app.services import (
    avance_del_libro,
    control_de_envios,
    envios_factura,
    masivo_del_ing,
    paquete_coosalud,
    procesos_entrada,
)
from app.services.entrada_unica import TIPO_LIBRO_CARTERA
from app.core.rate_limit import tope_por_minuto

router = APIRouter(prefix="/entrada-unica", tags=["entrada-unica"])

# El libro real del 20-10 pesa unos 2 MB; el tope deja margen sin dejar pasar
# cualquier cosa.
MAX_BYTES = 40 * 1024 * 1024
# El ZIP de COOSALUD de 808 facturas (09-11-2026) se subió al chat, que no deja pasar
# más de 30 MB. Cloudflare corta en 100 MB: el tope queda por debajo.
MAX_BYTES_ZIP = 90 * 1024 * 1024


class DecisionIn(BaseModel):
    accion: str = Field(..., description="IMPORTAR_BANDEJA")
    nota: Optional[str] = Field(None, max_length=500)
    datos: Optional[dict[str, Any]] = None


class QuitarIn(BaseModel):
    motivo: Optional[str] = Field(None, max_length=300)


class RevisionPreviaIn(BaseModel):
    facturas: list[str] = Field(..., min_length=1, max_length=200)
    # Vacío: el robot baja el libro de este proceso (sin los textos).
    excel: Optional[str] = Field(None, max_length=500)


class EnviarIn(BaseModel):
    factura: str = Field(..., min_length=3, max_length=40)
    autorizo: bool = False
    excel: str = Field("", max_length=500)
    sin_nota_de_ajuste: bool = False
    soportes: Optional[str] = Field(None, max_length=500)
    codigo: Optional[str] = Field(None, max_length=20)


def _proceso(db: Session, proceso_id: int, usuario: UsuarioRecord) -> ProcesoEntradaRecord:
    p = db.get(ProcesoEntradaRecord, proceso_id)
    if p is None:
        raise HTTPException(404, "Ese proceso no existe.")
    # Lo actualiza el hilo que lo revisa, con su propia sesión: se lee lo de
    # ahora, no la copia que esta sesión pudiera tener en memoria.
    db.refresh(p)
    if not procesos_entrada.puede_ver(usuario, p):
        raise HTTPException(403, "Ese proceso es de otra persona.")
    return p


def _fecha_del_cargue(texto: Optional[str]) -> date:
    """«03/12/2026», «2026-12-03» o vacío (hoy, en Bogotá)."""
    from datetime import datetime as _dt

    texto = (texto or "").strip()
    if not texto:
        return _hoy()
    for formato in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return _dt.strptime(texto, formato).date()
        except ValueError:
            continue  # adorno: se prueba el formato siguiente; si ninguno sirve, sale el 400
    raise HTTPException(400, f"La fecha del cargue «{texto}» no se entiende: escríbala DD/MM/AAAA.")


async def _hojas_de_radicacion(hojas: Optional[list[UploadFile]]) -> list[tuple[str, bytes]]:
    """Las hojas de radicación que se suben con el paquete (el libro de Cartera del día
    o la hoja de la BD de radicación, CO-04)."""
    salida = []
    for h in hojas or []:
        if h is None or not (h.filename or "").strip():
            continue
        if not h.filename.lower().endswith((".xlsx", ".xlsm")):
            raise HTTPException(
                400,
                f"«{h.filename}»: la hoja de radicación va en Excel (.xlsx), como la manda Cartera.",
            )
        contenido = await h.read()
        if contenido:
            if len(contenido) > MAX_BYTES:
                raise HTTPException(413, f"«{h.filename}» pasa de 40 MB.")
            salida.append((h.filename, contenido))
    return salida


@router.post("/procesos", status_code=202)
async def subir_libro(
    archivo: UploadFile = File(...),
    fecha_cargue: Optional[str] = Form(None),
    hojas: Optional[list[UploadFile]] = File(None),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """El libro de Cartera (.xlsx) o el ZIP de COOSALUD como sale del portal VCO (CO-32).

    Con el ZIP van, si se quiere, la fecha del cargue (sin ella, hoy) y las hojas de
    radicación del paquete (`hojas`); sin hojas, la radicación sale de los libros de
    Cartera que ya se subieron aquí (CO-04)."""
    nombre = archivo.filename or "archivo.xlsx"
    es_zip = nombre.lower().endswith(".zip")
    if not es_zip and not nombre.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(
            400,
            "Suba el libro en Excel (.xlsx), como lo manda Cartera (GLOSAS_Y_DEVOLUCIONES), o "
            "el ZIP de COOSALUD tal como lo baja del portal VCO.",
        )
    contenido = await archivo.read()
    if not contenido:
        raise HTTPException(400, "El archivo llegó vacío. Vuelva a escogerlo.")
    if es_zip:
        if len(contenido) > MAX_BYTES_ZIP:
            raise HTTPException(
                413, "El ZIP pasa de 90 MB: súbalo por partes (cada ZIP de adentro por aparte)."
            )
        try:
            paquete_coosalud.revisar_zip(contenido)
        except paquete_coosalud.PaqueteInvalido as e:
            raise HTTPException(400, f"«{nombre}»: {e}") from e
        fecha = _fecha_del_cargue(fecha_cargue)
        subidas = await _hojas_de_radicacion(hojas)
        proceso = procesos_entrada.crear(
            db,
            usuario=usuario,
            archivo_nombre=nombre,
            contenido=contenido,
            tipo_archivo=paquete_coosalud.TIPO,
        )
        paquete_coosalud.guardar_zip(proceso.codigo, contenido)
        paquete_coosalud.lanzar(proceso.id, fecha_cargue=fecha, hojas=subidas)
        return procesos_entrada.detalle(db, proceso)
    if len(contenido) > MAX_BYTES:
        raise HTTPException(413, "El archivo pasa de 40 MB: revise que sea el libro de Cartera.")
    proceso = procesos_entrada.crear(
        db, usuario=usuario, archivo_nombre=nombre, contenido=contenido
    )
    procesos_entrada.lanzar(proceso.id, contenido)
    return procesos_entrada.detalle(db, proceso)


def _es_paquete(p: ProcesoEntradaRecord) -> bool:
    return p.tipo_archivo == paquete_coosalud.TIPO


def _solo_libros(p: ProcesoEntradaRecord) -> None:
    if _es_paquete(p):
        raise HTTPException(
            409,
            "Este proceso es un paquete de COOSALUD, no un libro de Cartera: lo suyo se baja "
            "con «Bajar todo» y sus archivos.",
        )


@router.post("/procesos/{proceso_id}/paquete", status_code=202)
async def volver_a_armar_el_paquete(
    proceso_id: int,
    fecha_cargue: Optional[str] = Form(None),
    hojas: Optional[list[UploadFile]] = File(None),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """Vuelve a armar el paquete con el ZIP guardado: con la hoja de Cartera que faltaba,
    o con otra fecha de cargue. Lo anterior se reemplaza; el historial lo dice."""
    p = _proceso(db, proceso_id, usuario)
    if not _es_paquete(p):
        raise HTTPException(409, "Ese proceso no es un paquete de COOSALUD.")
    if procesos_entrada._estado_visible(p) == procesos_entrada.EN_CURSO:
        raise HTTPException(409, "El paquete todavía se está armando: espere a que termine.")
    if paquete_coosalud._armando(p.id):
        raise HTTPException(
            409, "Se están armando los OBJECIONES de este paquete: espere a que terminen."
        )
    if paquete_coosalud.zip_guardado(p.codigo) is None:
        raise HTTPException(
            409, "El ZIP de este paquete ya no está guardado en el motor: súbalo otra vez."
        )
    fecha = _fecha_del_cargue(fecha_cargue)
    subidas = await _hojas_de_radicacion(hojas)
    p.estado = procesos_entrada.EN_CURSO
    p.paso_actual = "Volviendo a armar el paquete…"
    p.error = None
    p.terminado_en = None
    procesos_entrada._evento(
        db,
        p,
        "PASO",
        f"Se vuelve a armar, con fecha de cargue {fecha:%d/%m/%Y}"
        + (
            f" y {len(subidas)} hoja(s) de radicación nueva(s): " + ", ".join(n for n, _ in subidas)
            if subidas
            else ""
        )
        + ".",
        email=usuario.email,
        rol=usuario.rol,
    )
    db.commit()
    paquete_coosalud.lanzar(p.id, fecha_cargue=fecha, hojas=subidas)
    return procesos_entrada.detalle(db, p)


class VcoIn(BaseModel):
    resto: bool = False


@router.post("/procesos/{proceso_id}/paquete/vco", status_code=201)
def mandar_el_paquete_a_vco(
    proceso_id: int,
    body: Optional[VcoIn] = None,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """El piloto del paquete a la cola de VCO (Lotes), o, ya revisado el piloto en el
    portal, el resto. El robot corre en el PC con su piloto (G-31, CO-10)."""
    body = body or VcoIn()
    p = _proceso(db, proceso_id, usuario)
    try:
        lote = paquete_coosalud.mandar_a_vco(db, p, usuario, resto=body.resto)
    except paquete_coosalud.NoSePuedeMandar as e:
        raise HTTPException(409, str(e)) from e
    return {"lote": lote.id, "piloto": lote.solo_factura, "facturas": lote.total_facturas}


def _paquete_terminado(p: ProcesoEntradaRecord) -> dict[str, Any]:
    if not _es_paquete(p) or p.estado != procesos_entrada.TERMINADO:
        raise HTTPException(409, "Los archivos salen cuando el paquete de COOSALUD está armado.")
    import json as _json

    return _json.loads(p.resumen_json or "{}")


@router.get("/procesos/{proceso_id}/paquete/zip")
def bajar_el_paquete(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    p = _proceso(db, proceso_id, usuario)
    r = _paquete_terminado(p)
    ruta = paquete_coosalud.zip_de_la_entrega(p.codigo, r.get("zip") or "")
    if ruta is None:
        raise HTTPException(
            410, "La entrega ya no está guardada en el motor: vuelva a armar el paquete."
        )
    return FileResponse(ruta, media_type="application/zip", filename=ruta.name)


@router.get("/procesos/{proceso_id}/paquete/archivo")
def bajar_un_archivo_del_paquete(
    proceso_id: int,
    ruta: str = Query(..., min_length=1, max_length=400),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    p = _proceso(db, proceso_id, usuario)
    r = _paquete_terminado(p)
    if ruta not in {a.get("ruta") for a in r.get("archivos") or []}:
        raise HTTPException(404, "Ese archivo no es de este paquete.")
    destino = paquete_coosalud.archivo_de_la_entrega(p.codigo, ruta)
    if destino is None:
        raise HTTPException(
            410, "El archivo ya no está guardado en el motor: vuelva a armar el paquete."
        )
    return FileResponse(destino, filename=destino.name)


# ── Parte 3: los OBJECIONES para DGH del paquete (CO-16 a CO-24) ───────────


async def _subido(archivo: Optional[UploadFile], tope: int) -> Optional[tuple[str, bytes]]:
    """(nombre, bytes) de un archivo opcional del formulario. Se lee hasta un byte más
    del tope, para que el servicio diga que pesa demasiado."""
    if archivo is None or not archivo.filename:
        return None
    return archivo.filename, await archivo.read(tope + 1)


@router.post("/procesos/{proceso_id}/paquete/objeciones", status_code=202)
async def armar_los_objeciones(
    proceso_id: int,
    base: Optional[UploadFile] = File(None),
    errores: Optional[UploadFile] = File(None),
    lote: Optional[str] = Form(None, max_length=40),
    ya_objetadas: Optional[UploadFile] = File(None),
    sacar_no_seleccionables: bool = Form(False),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """Arma (o vuelve a armar) los OBJECIONES para DGH del paquete, por detrás: con la
    base de DGH que ya tiene o con la que se suba (CO-16); con el Excel de errores que
    devolvió DGH y el lote al que corresponde (CO-24, DGH-01); con las facturas ya
    objetadas (CO-22), y con la orden de sacar las «no seleccionables» (DGH-01)."""
    p = _proceso(db, proceso_id, usuario)
    if not _es_paquete(p):
        raise HTTPException(409, "Ese proceso no es un paquete de COOSALUD.")
    b = await _subido(base, paquete_coosalud.MAX_BYTES_BASE)
    e = await _subido(errores, paquete_coosalud.MAX_BYTES_ERRORES)
    y = await _subido(ya_objetadas, 1024 * 1024)
    try:
        paquete_coosalud.pedir_objeciones(
            db,
            p,
            usuario,
            base=b,
            errores=(lote or "", e[0], e[1]) if e else None,
            ya_objetadas=y[1] if y else None,
            sacar_no_seleccionables=sacar_no_seleccionables,
        )
    except paquete_coosalud.NoSePuedeObjetar as ex:
        raise HTTPException(409, str(ex)) from ex
    return ver_proceso(proceso_id, db, usuario)


@router.post("/procesos/{proceso_id}/paquete/base-dgh/buscar", status_code=201)
def buscar_la_base_en_el_pc(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """Le pide al robot del PC la base de DGH de las facturas del paquete (cola de
    Robots, ficha «coosalud-base-dgh»). Cuando la sube, los OBJECIONES se arman solos."""
    p = _proceso(db, proceso_id, usuario)
    if not _es_paquete(p):
        raise HTTPException(409, "Ese proceso no es un paquete de COOSALUD.")
    try:
        t = paquete_coosalud.pedir_base_al_pc(db, p, usuario)
    except paquete_coosalud.NoSePuedeObjetar as ex:
        raise HTTPException(409, str(ex)) from ex
    return {"trabajo": t.id, "estado": t.estado}


@router.get("/procesos/{proceso_id}/paquete/objeciones/zip")
def bajar_los_objeciones(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    p = _proceso(db, proceso_id, usuario)
    if not _es_paquete(p):
        raise HTTPException(409, "Ese proceso no es un paquete de COOSALUD.")
    try:
        ruta = paquete_coosalud.zip_de_objeciones(p)
    except paquete_coosalud.NoSePuedeObjetar as ex:
        raise HTTPException(409, str(ex)) from ex
    except LookupError:
        raise HTTPException(410, "Los OBJECIONES ya no están guardados: vuelva a armarlos.")
    return FileResponse(ruta, media_type="application/zip", filename=ruta.name)


@router.get("/procesos/{proceso_id}/paquete/objeciones/archivo")
def bajar_un_archivo_de_los_objeciones(
    proceso_id: int,
    ruta: str = Query(..., min_length=1, max_length=400),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    p = _proceso(db, proceso_id, usuario)
    if not _es_paquete(p):
        raise HTTPException(409, "Ese proceso no es un paquete de COOSALUD.")
    try:
        destino = paquete_coosalud.archivo_de_objeciones(p, ruta)
    except paquete_coosalud.NoSePuedeObjetar as ex:
        raise HTTPException(409, str(ex)) from ex
    except LookupError:
        raise HTTPException(404, "Ese archivo no es de los OBJECIONES de este paquete.")
    return FileResponse(destino, filename=destino.name)


@router.post("/procesos/{proceso_id}/paquete/masivo", status_code=202)
async def armar_el_masivo(
    proceso_id: int,
    export: Optional[UploadFile] = File(None),
    fecha_cargue: Optional[str] = Form(None),
    texto_calidad: Optional[str] = Form(None, max_length=20000),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """Arma el MASIVO para el Ing. del paquete, por detrás (CO-25 a CO-30): con el export
    de SEGUIMIENTO de DGH que se suba (o el que ya tiene), la fecha del cargue y, si el
    auditor lo da, el texto para la calidad a tiempo (P-10)."""
    p = _proceso(db, proceso_id, usuario)
    if not _es_paquete(p):
        raise HTTPException(409, "Ese proceso no es un paquete de COOSALUD.")
    x = await _subido(export, paquete_coosalud.MAX_BYTES_EXPORT)
    try:
        paquete_coosalud.pedir_masivo(
            db,
            p,
            usuario,
            export=x,
            fecha_cargue=_fecha_del_cargue(fecha_cargue),
            texto_calidad=texto_calidad,
        )
    except paquete_coosalud.NoSePuedeObjetar as ex:
        raise HTTPException(409, str(ex)) from ex
    return ver_proceso(proceso_id, db, usuario)


@router.get("/procesos/{proceso_id}/paquete/masivo/zip")
def bajar_el_masivo(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    p = _proceso(db, proceso_id, usuario)
    if not _es_paquete(p):
        raise HTTPException(409, "Ese proceso no es un paquete de COOSALUD.")
    try:
        ruta = paquete_coosalud.zip_del_masivo(p)
    except paquete_coosalud.NoSePuedeObjetar as ex:
        raise HTTPException(409, str(ex)) from ex
    except LookupError:
        raise HTTPException(410, "El MASIVO ya no está guardado: vuelva a armarlo.")
    return FileResponse(ruta, media_type="application/zip", filename=ruta.name)


@router.get("/procesos/{proceso_id}/paquete/masivo/archivo")
def bajar_un_archivo_del_masivo(
    proceso_id: int,
    ruta: str = Query(..., min_length=1, max_length=400),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    p = _proceso(db, proceso_id, usuario)
    if not _es_paquete(p):
        raise HTTPException(409, "Ese proceso no es un paquete de COOSALUD.")
    try:
        destino = paquete_coosalud.archivo_del_masivo(p, ruta)
    except paquete_coosalud.NoSePuedeObjetar as ex:
        raise HTTPException(409, str(ex)) from ex
    except LookupError:
        raise HTTPException(404, "Ese archivo no es del MASIVO de este paquete.")
    return FileResponse(destino, filename=destino.name)


class GiIn(BaseModel):
    gi: str = Field(..., min_length=4, max_length=40)


@router.post("/procesos/{proceso_id}/paquete/gi", status_code=201)
def pedir_la_carpeta_del_gi(
    proceso_id: int,
    body: GiIn,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """El GI del paquete (CO-31, G-19: el que da el auditor). El motor arma el Excel de
    entrada y le pide al robot del PC la carpeta: SOPORTES con los pantallazos de cierre de
    VCO y el PDF, en Documentos."""
    p = _proceso(db, proceso_id, usuario)
    if not _es_paquete(p):
        raise HTTPException(409, "Ese proceso no es un paquete de COOSALUD.")
    try:
        paquete_coosalud.pedir_gi(db, p, usuario, body.gi)
    except paquete_coosalud.NoSePuedeObjetar as ex:
        raise HTTPException(409, str(ex)) from ex
    return ver_proceso(proceso_id, db, usuario)


@router.post("/procesos/{proceso_id}/paquete/al-pc", status_code=201)
def guardar_el_paquete_en_el_pc(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """«Guardar en el PC» (CO-02): el robot del PC deja todo el paquete junto en
    Documentos, en «COOSALUD <fecha del cargue>»."""
    p = _proceso(db, proceso_id, usuario)
    if not _es_paquete(p):
        raise HTTPException(409, "Ese proceso no es un paquete de COOSALUD.")
    try:
        paquete_coosalud.pedir_copia_al_pc(db, p, usuario)
    except paquete_coosalud.NoSePuedeObjetar as ex:
        raise HTTPException(409, str(ex)) from ex
    return ver_proceso(proceso_id, db, usuario)


@router.get("/procesos/{proceso_id}/paquete/bandeja")
def lo_que_se_anotaria_en_la_bandeja(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """P-300: cuántos conceptos de la bandeja recibirían la respuesta del paquete, cuántos
    no se tocan y cuántas glosas quedarían radicadas con el GI. No cambia nada."""
    p = _proceso(db, proceso_id, usuario)
    if not _es_paquete(p):
        raise HTTPException(409, "Ese proceso no es un paquete de COOSALUD.")
    try:
        return paquete_coosalud.anotar_en_la_bandeja(db, p, usuario, aplicar=False)
    except paquete_coosalud.NoSePuedeObjetar as ex:
        raise HTTPException(409, str(ex)) from ex


@router.post("/procesos/{proceso_id}/paquete/bandeja", status_code=201)
def anotar_en_la_bandeja(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """P-300: cada concepto del MASIVO que está en la bandeja recibe el código y el texto
    que fueron a VCO, sin tocar lo ya escrito ni la calidad a tiempo; con el GI y el
    pantallazo de cierre, la glosa queda radicada ante la entidad. Corre por detrás: la
    página dice cómo va."""
    p = _proceso(db, proceso_id, usuario)
    if not _es_paquete(p):
        raise HTTPException(409, "Ese proceso no es un paquete de COOSALUD.")
    if paquete_coosalud._armando(p.id):
        raise HTTPException(409, "El motor está trabajando en este paquete: espere a que termine.")
    try:
        paquete_coosalud.pedir_anotar_en_la_bandeja(db, p, usuario)
    except paquete_coosalud.NoSePuedeObjetar as ex:
        raise HTTPException(409, str(ex)) from ex
    return ver_proceso(proceso_id, db, usuario)


@router.get("/procesos/{proceso_id}/paquete/gi/archivo")
def bajar_un_archivo_del_gi(
    proceso_id: int,
    ruta: str = Query(..., min_length=1, max_length=400),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    p = _proceso(db, proceso_id, usuario)
    if not _es_paquete(p):
        raise HTTPException(409, "Ese proceso no es un paquete de COOSALUD.")
    try:
        destino = paquete_coosalud.archivo_del_gi(p, ruta)
    except LookupError:
        raise HTTPException(404, "Ese archivo no es del GI de este paquete.")
    return FileResponse(destino, filename=destino.name)


@router.get("/procesos")
def listar_procesos(
    limite: int = 20,
    quitados: bool = False,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """Los procesos de «Subir Excel». `quitados`: los que coordinación quitó de la
    lista (17-11-2026); eso solo lo ven coordinación y administración."""
    puede = procesos_entrada.puede_quitar(usuario)
    if quitados and not puede:
        raise HTTPException(403, "Los procesos quitados solo los ve coordinación.")
    return {
        "procesos": procesos_entrada.listar(db, usuario, limite, quitados=quitados),
        # El gestor no ve la opción de quitar ni cuántos se quitaron.
        "puede_quitar": puede,
        "quitados": procesos_entrada.cuantos_quitados(db) if puede else None,
    }


@router.get("/procesos/{proceso_id}")
def ver_proceso(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    p = _proceso(db, proceso_id, usuario)
    d = procesos_entrada.detalle(db, p)
    if p.tipo_archivo == paquete_coosalud.TIPO and d.get("resultado"):
        # Cómo va en VCO cada lote que salió del paquete, contado ahora (CO-32).
        d["resultado"]["lotes_vco_vivos"] = paquete_coosalud.lotes_vivos(db, p, d["resultado"])
        # Los OBJECIONES para DGH, con la base, el robot del PC y los errores de DGH.
        d["resultado"]["objeciones"] = paquete_coosalud.vista_de_objeciones(db, p, d["resultado"])
        # El MASIVO para el Ing. (CO-25 a CO-30).
        d["resultado"]["masivo"] = paquete_coosalud.vista_del_masivo(p, d["resultado"])
        # El GI y su carpeta (CO-31).
        d["resultado"]["gi"] = paquete_coosalud.vista_del_gi(db, p, d["resultado"])
        # La copia en Documentos del PC (CO-02).
        d["resultado"]["al_pc"] = paquete_coosalud.vista_al_pc(db, p, d["resultado"])
        # La respuesta del paquete en la bandeja del motor (P-300).
        d["resultado"]["anotar_bandeja"] = paquete_coosalud.vista_de_la_bandeja(p, d["resultado"])
    return d


@router.post("/procesos/{proceso_id}/quitar")
def quitar_proceso(
    proceso_id: int,
    body: QuitarIn,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """Quita un proceso de la lista (no lo borra). Yesid, 17-11-2026: «quiero aca
    colocar la opcion de poder quitar lo que se ha subido y que los gestores no
    puedan ver esta opcion»."""
    p = _proceso(db, proceso_id, usuario)
    try:
        procesos_entrada.quitar(db, p, usuario, body.motivo)
    except procesos_entrada.NoSePuede as e:
        raise HTTPException(409, str(e)) from e
    return {"ok": True, "codigo": p.codigo, "quitados": procesos_entrada.cuantos_quitados(db)}


@router.post("/procesos/{proceso_id}/devolver")
def devolver_proceso(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """Devuelve a la lista un proceso que se había quitado."""
    p = _proceso(db, proceso_id, usuario)
    try:
        procesos_entrada.devolver(db, p, usuario)
    except procesos_entrada.NoSePuede as e:
        raise HTTPException(409, str(e)) from e
    return {"ok": True, "codigo": p.codigo, "quitados": procesos_entrada.cuantos_quitados(db)}


@router.post("/procesos/{proceso_id}/decisiones")
def anotar_decision(
    proceso_id: int,
    body: DecisionIn,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    p = _proceso(db, proceso_id, usuario)
    _solo_libros(p)
    try:
        procesos_entrada.registrar_decision(
            db, p, usuario, body.accion.upper(), body.nota or "", body.datos
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    return procesos_entrada.detalle(db, p)


@router.get("/procesos/{proceso_id}/reporte", dependencies=[Depends(tope_por_minuto("60/minute"))])
def bajar_reporte(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    p = _proceso(db, proceso_id, usuario)
    _solo_libros(p)
    if p.estado != procesos_entrada.TERMINADO:
        raise HTTPException(409, "El reporte sale cuando el proceso termina.")
    return Response(
        content=procesos_entrada.reporte_xlsx(p, procesos_entrada.envios(db, p)),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="REPORTE {p.codigo}.xlsx"'},
    )


# ── Cómo va cada entidad y lo enviado (01-12-2026) ─────────────────────────


@router.get("/procesos/{proceso_id}/avance", response_model=AvanceDelLibroOut)
def como_va_cada_entidad(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """Cuántas glosas de cada entidad del libro van sin importar, sin analizar, sin
    calificar, NO LISTO, LISTO, respondidas, radicadas y cerradas, contado en la base en
    el momento. No cambia ninguna glosa."""
    p = _proceso(db, proceso_id, usuario)
    if p.estado != procesos_entrada.TERMINADO or p.tipo_archivo != TIPO_LIBRO_CARTERA:
        raise HTTPException(
            409, "Cómo va cada entidad sale cuando el motor termina de revisar un libro de Cartera."
        )
    return avance_del_libro.avance(db, p)


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/control-de-envios.xlsx", dependencies=[Depends(tope_por_minuto("10/minute"))])
def bajar_control_de_envios(
    desde: Optional[date] = None,
    hasta: Optional[date] = None,
    entidad: str = Query("", max_length=120),
    proceso: Optional[int] = None,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """Lo enviado a las entidades en un solo Excel: entidad, factura, valor, GI, canal,
    fecha, radicado de la entidad y la evidencia. `proceso`: solo las facturas de ese
    libro de «Subir Excel». La descarga queda en la auditoría."""
    from app.repositories.audit_repository import AuditRepository

    facturas: Optional[list[str]] = None
    origen = ""
    p: Optional[ProcesoEntradaRecord] = None
    if proceso is not None:
        p = _proceso(db, proceso, usuario)
        try:
            por_entidad = avance_del_libro.glosas_del_proceso(db, p)
        except avance_del_libro.SinElLibro as e:
            raise HTTPException(409, str(e)) from e
        facturas = [str(f) for lista in por_entidad.values() for f, _c, _v in lista]
        origen = f"el libro del proceso {p.codigo}"
    try:
        control = control_de_envios.armar(
            db, desde=desde, hasta=hasta, entidad=entidad, facturas=facturas
        )
    except control_de_envios.FechasAlReves as e:
        raise HTTPException(400, str(e)) from e
    quien = getattr(usuario, "nombre", None) or usuario.email
    contenido = control_de_envios.a_excel(
        control, generado_por=f"{quien} <{usuario.email}>", origen=origen
    )
    AuditRepository(db).registrar(
        usuario_email=usuario.email,
        usuario_rol=usuario.rol,
        accion="CONTROL_DE_ENVIOS_EXCEL",
        tabla="historial",
        detalle=(
            f"Control de envíos: {len(control.envios)} envío(s)"
            + (f", {origen}" if origen else "")
            + (f", desde {desde:%d/%m/%Y}" if desde else "")
            + (f", hasta {hasta:%d/%m/%Y}" if hasta else "")
            + (f", entidad «{entidad.strip()}»" if entidad.strip() else "")
        ),
    )
    dia = ahora_utc().astimezone(TZ_BOGOTA).strftime("%d%m%Y")
    nombre = f"CONTROL_DE_ENVIOS_{p.codigo}_{dia}.xlsx" if p else f"CONTROL_DE_ENVIOS_{dia}.xlsx"
    return Response(
        content=contenido,
        media_type=XLSX,
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


# ── El MASIVO para el Ing. Nelson (01-12-2026) ─────────────────────────────


class MasivoIn(BaseModel):
    #: La FECHA DE CARGUE. Sin ella, hoy en Bogotá.
    fecha_cargue: Optional[date] = None
    #: True: van otra vez las facturas que ya salieron en un MASIVO de este libro.
    incluir_ya_salieron: bool = False


def _hoy() -> date:
    return ahora_utc().astimezone(TZ_BOGOTA).date()


def _el_zip_del_masivo(masivo: masivo_del_ing.Masivo, nombre: str) -> Response:
    """El ZIP, con lo que trae en las cabeceras: la pantalla lo dice al bajarlo."""
    return Response(
        content=masivo.zip,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}"',
            "X-Masivo-Facturas": str(len(masivo.facturas)),
            "X-Masivo-Renglones": str(masivo.renglones),
            "X-Masivo-Archivos": str(len(masivo.archivos)),
            "X-Masivo-Entidades": str(len(masivo.entidades)),
            "X-Masivo-Por-Revisar": str(len(masivo.revisar)),
            "X-Masivo-Facturas-Por-Revisar": str(len({r.renglon.factura for r in masivo.revisar})),
            "X-Masivo-Ya-Salieron": str(masivo.ya_salieron),
            "X-Masivo-Quejas": str(len(masivo.quejas)),
        },
    )


@router.post("/procesos/{proceso_id}/masivo-del-ing")
def bajar_masivo_del_ing(
    proceso_id: int,
    body: Optional[MasivoIn] = None,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """El MASIVO para el Ing. Nelson con lo que el motor tiene listo de este libro (CO-26 a
    CO-30): un MASIVO por entidad, su correo, el REVISAR y el LEAME, en un ZIP. No envía
    nada; queda anotado en el proceso qué facturas salieron, para no repetirlas."""
    body = body or MasivoIn()
    p = _proceso(db, proceso_id, usuario)
    if p.estado != procesos_entrada.TERMINADO or p.tipo_archivo != TIPO_LIBRO_CARTERA:
        raise HTTPException(
            409, "El MASIVO sale cuando el motor termina de revisar un libro de Cartera."
        )
    try:
        masivo = masivo_del_ing.del_proceso(
            db,
            p,
            fecha_cargue=body.fecha_cargue or _hoy(),
            incluir_ya_salieron=body.incluir_ya_salieron,
            usuario=usuario,
        )
    except (avance_del_libro.SinElLibro, masivo_del_ing.SinElExport) as e:
        raise HTTPException(409, str(e)) from e
    return _el_zip_del_masivo(masivo, f"MASIVO ING {p.codigo} {masivo.fecha_cargue:%d%m%Y}.zip")


@router.post("/masivo-del-ing")
async def masivo_con_un_export(
    archivo: UploadFile = File(...),
    fecha_cargue: Optional[date] = Form(None),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    """El MASIVO con un export de SEGUIMIENTO de DGH que se sube aparte, para las glosas que
    no entraron por «Subir Excel». La respuesta de cada renglón es la del motor para su Oid.
    La descarga queda en la auditoría."""
    from app.repositories.audit_repository import AuditRepository

    nombre = archivo.filename or "export.xlsx"
    if not nombre.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(
            400, "Suba el export de SEGUIMIENTO de DGH en Excel (.xlsx), con ListadoConceptos.Oid."
        )
    contenido = await archivo.read()
    if not contenido:
        raise HTTPException(400, "El archivo llegó vacío. Vuelva a escogerlo.")
    if len(contenido) > MAX_BYTES:
        raise HTTPException(413, "El archivo pasa de 40 MB: revise que sea el export de DGH.")
    try:
        masivo = masivo_del_ing.de_un_export(
            db, contenido, nombre=nombre, fecha_cargue=fecha_cargue or _hoy(), usuario=usuario
        )
    except masivo_del_ing.SinElExport as e:
        raise HTTPException(400, f"«{nombre}»: {e}") from e
    AuditRepository(db).registrar(
        usuario_email=usuario.email,
        usuario_rol=usuario.rol,
        accion=masivo_del_ing.ACCION,
        tabla="historial",
        detalle=f"{masivo_del_ing.resumen(masivo)} · con el export «{nombre}»"[:1000],
    )
    return _el_zip_del_masivo(masivo, f"MASIVO ING {masivo.fecha_cargue:%d%m%Y}.zip")


# ── El robot de la entidad, desde el proceso (entrega 2) ───────────────────


@router.get("/procesos/{proceso_id}/envios")
def envios_del_proceso(
    proceso_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    p = _proceso(db, proceso_id, usuario)
    _solo_libros(p)
    return procesos_entrada.envios(db, p)


@router.post("/procesos/{proceso_id}/revision-previa", status_code=202)
def pedir_revision_previa(
    proceso_id: int,
    body: RevisionPreviaIn,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    p = _proceso(db, proceso_id, usuario)
    _solo_libros(p)
    try:
        hecho = procesos_entrada.pedir_revision_previa(
            db, p, usuario, body.facturas, body.excel or ""
        )
    except procesos_entrada.NoSePuede as e:
        raise HTTPException(422, str(e))
    return {**hecho, **procesos_entrada.envios(db, p)}


@router.post("/procesos/{proceso_id}/enviar", status_code=202)
def autorizar_envio(
    proceso_id: int,
    body: EnviarIn,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    p = _proceso(db, proceso_id, usuario)
    _solo_libros(p)
    try:
        hecho = procesos_entrada.autorizar_envio(
            db,
            p,
            usuario,
            factura=body.factura,
            autorizo=body.autorizo,
            excel=body.excel,
            sin_nota_de_ajuste=body.sin_nota_de_ajuste,
            soportes=body.soportes or "",
            codigo=body.codigo or procesos_entrada.CODIGO_SUGERIDO,
        )
    except procesos_entrada.NoSePuede as e:
        raise HTTPException(422, str(e))
    return {**hecho, **procesos_entrada.envios(db, p)}


def _envio(db: Session, envio_id: int) -> EnvioFacturaRecord:
    fila = db.get(EnvioFacturaRecord, envio_id)
    if fila is None:
        raise HTTPException(404, "Esa factura no tiene envíos anotados.")
    return fila


@router.get("/envios/{envio_id}")
def ver_envio(
    envio_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    fila = _envio(db, envio_id)
    abiertos = envios_factura.trabajos_abiertos(db, [fila.trabajo_id])
    return {
        **envios_factura.como_dict(fila, abiertos),
        "historial": envios_factura.historial(db, fila),
    }


@router.get("/envios/{envio_id}/evidencia")
def bajar_evidencia(
    envio_id: int,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin_no_gestor),
):
    fila = _envio(db, envio_id)
    ruta = Path(fila.evidencia_archivo) if fila.evidencia_archivo else None
    if ruta is None or not ruta.is_file():
        raise HTTPException(
            404,
            "La evidencia de esa factura no está en el motor: búsquela en el PC, en la carpeta "
            "EVIDENCIA del día.",
        )
    return FileResponse(
        ruta, media_type="application/pdf", filename=f"{fila.factura}_aviso_del_portal.pdf"
    )


# ── Lo que usa el robot, con la llave del agente ───────────────────────────


@router.get("/agente/procesos/{proceso_id}/libro")
def libro_para_el_robot(
    proceso_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    p = db.get(ProcesoEntradaRecord, proceso_id)
    ruta = procesos_entrada.ruta_del_libro(p) if p is not None else None
    if ruta is None:
        raise HTTPException(404, "El libro de ese proceso no está guardado en el motor.")
    return FileResponse(
        ruta,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"{p.codigo}.xlsx",
    )


@router.post("/agente/evidencias")
async def evidencia_del_robot(
    factura: str = Form(..., max_length=40),
    archivo: UploadFile = File(...),
    bot: str = Form("mutual-responder", max_length=80),
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    contenido = await archivo.read(envios_factura.MAX_EVIDENCIA_BYTES + 1)
    try:
        fila = envios_factura.guardar_evidencia(
            db,
            factura=factura,
            nombre=archivo.filename or "evidencia.pdf",
            contenido=contenido,
            bot=bot,
        )
    except envios_factura.ResultadoInvalido as e:
        raise HTTPException(422, str(e))
    db.commit()
    return {"ok": True, "factura": fila.factura}


@router.get("/agente/procesos/{proceso_id}/facturas", response_class=PlainTextResponse)
def facturas_para_el_robot(
    proceso_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    """Las facturas de un paquete de COOSALUD, una por renglón, con el número largo de
    DGH: con ellas el robot del PC busca la base (`filtrar_base_dgh.py --proceso`)."""
    p = db.get(ProcesoEntradaRecord, proceso_id)
    if p is None or not _es_paquete(p):
        raise HTTPException(404, "Ese proceso no es un paquete de COOSALUD.")
    facturas = paquete_coosalud.facturas_del_paquete(p)
    if not facturas:
        raise HTTPException(404, "Ese paquete no tiene la lista de facturas: vuelva a armarlo.")
    return PlainTextResponse("\r\n".join(facturas) + "\r\n")


@router.post("/agente/procesos/{proceso_id}/base-dgh", status_code=202)
async def base_del_robot(
    proceso_id: int,
    archivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    """La base de DGH que armó el robot del PC para un paquete. Si el paquete está
    quieto, los OBJECIONES se arman de una vez."""
    contenido = await archivo.read(paquete_coosalud.MAX_BYTES_BASE + 1)
    try:
        hecho = paquete_coosalud.recibir_base_del_robot(
            db, proceso_id, nombre=archivo.filename or "BASE DGH.xlsx", contenido=contenido
        )
    except LookupError as ex:
        raise HTTPException(404, str(ex)) from ex
    except paquete_coosalud.NoSePuedeObjetar as ex:
        raise HTTPException(422, str(ex)) from ex
    return {"ok": True, **hecho}


@router.get("/agente/procesos/{proceso_id}/excel-gi")
def excel_del_gi_para_el_robot(
    proceso_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    """El Excel de entrada del robot del GI de un paquete (`armar_gi_notificacion.py
    --proceso`)."""
    p = db.get(ProcesoEntradaRecord, proceso_id)
    ruta = paquete_coosalud.ruta_del_excel_del_gi(p) if p is not None and _es_paquete(p) else None
    if ruta is None:
        raise HTTPException(404, "Ese paquete no tiene el Excel del GI: pídalo en su página.")
    return FileResponse(
        ruta,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=ruta.name,
    )


@router.get(
    "/agente/procesos/{proceso_id}/al-pc", dependencies=[Depends(tope_por_minuto("30/minute"))]
)
def paquete_para_el_pc(
    proceso_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    """Todo el paquete, como queda en Documentos del PC (`paquete_coosalud_al_pc.py`)."""
    from starlette.background import BackgroundTask

    p = db.get(ProcesoEntradaRecord, proceso_id)
    if p is None or not _es_paquete(p):
        raise HTTPException(404, "Ese proceso no es un paquete de COOSALUD.")
    try:
        ruta = paquete_coosalud.zip_para_el_pc(p)
    except LookupError:
        raise HTTPException(404, "El motor ya no tiene los archivos de ese paquete.")
    return FileResponse(
        ruta,
        media_type="application/zip",
        filename=f"{paquete_coosalud.carpeta_en_el_pc(p)}.zip",
        background=BackgroundTask(ruta.unlink, missing_ok=True),
    )


@router.post("/agente/procesos/{proceso_id}/gi")
async def gi_del_robot(
    proceso_id: int,
    control: UploadFile = File(...),
    excel: Optional[UploadFile] = File(None),
    gi: str = Form(..., max_length=40),
    carpeta: str = Form("", max_length=400),
    pdf: str = Form("", max_length=200),
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    """Lo que devolvió el robot del GI: el control (con y sin pantallazo) y el Excel con
    el GI puesto. La carpeta queda en el PC; aquí solo se anota dónde."""
    c = await _subido(control, 15 * 1024 * 1024)
    e = await _subido(excel, 40 * 1024 * 1024)
    try:
        hecho = paquete_coosalud.recibir_gi_del_robot(
            db, proceso_id, gi=gi, carpeta_pc=carpeta, pdf=pdf, control=c, excel=e
        )
    except LookupError as ex:
        raise HTTPException(404, str(ex)) from ex
    except paquete_coosalud.NoSePuedeObjetar as ex:
        raise HTTPException(422, str(ex)) from ex
    return {"ok": True, "con": hecho["con"], "sin": hecho["sin"]}


@router.post("/agente/resultados")
def resultado_del_robot(
    payload: dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
    _: None = Depends(verificar_token_agente),
):
    try:
        hecho = envios_factura.aplicar_resultado(db, payload)
    except envios_factura.ResultadoInvalido as e:
        raise HTTPException(422, str(e))
    db.commit()
    return {"ok": True, **hecho}
