"""Los soportes que se radicaron con cada factura: el índice y sus rutas.

  GET  /soportes-auto/healthz          → sin sesión: solo si está bien o con problemas
  GET  /soportes-auto/stats            → el estado completo del índice (con sesión)
  GET  /soportes-auto/factura/{numero} → los soportes de una factura (deja registro)
  GET  /soportes-auto/buscar           → por factura, envío, entidad o nombre de archivo
  GET  /soportes-auto/archivo          → abre UN soporte (deja registro)
  POST /soportes-auto/reindex          → volver a armar el índice (gestor o superior)
  POST /soportes-auto/upload-zip       → subir un .zip de soportes (gestor o superior)
  POST /soportes-auto/upload-bulk, GET /manifest, GET /facturas-objetivo
                                       → del agente que copiaba el servidor al motor

Cada consulta de los soportes de una factura queda en el registro de auditoría:
saber qué historias clínicas existen de un paciente ya es dato reservado.

DÓNDE SE ESCRIBE (11-11-2026). El motor LEE los soportes de la carpeta del
hospital (`raiz_de_soportes`) y solo ESCRIBE en la suya (`carpeta_de_lo_subido`).
Lo que se sube por aquí —el .zip de la pantalla y los lotes del agente— nunca va
al servidor de radicación. El índice lee las dos carpetas.
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Optional

from fastapi import (
    BackgroundTasks,
    APIRouter,
    Depends,
    HTTPException,
    Request,
    UploadFile,
    File,
    Form,
)
from sqlalchemy.orm import Session

from app.api.deps import get_usuario_actual, get_auditor_o_superior
from app.core import carpetas_del_servidor
from app.core.errores_para_el_auditor import CODIGO_SIN_SERVIDOR
from app.database import get_db
from app.models.db import ROL_AUDITOR, ROL_COORDINADOR, ROL_SUPER_ADMIN, UsuarioRecord
from app.repositories.audit_repository import AuditRepository
from app.services.soportes_autodiscovery_service import get_indexer

router = APIRouter(prefix="/soportes-auto", tags=["soportes-auto"])

#: 09-12-2026 (P-159, G-73: «B: confirmo todas»). Los soportes de la factura (la historia
#: clínica, la epicrisis) los abre quien trabaja la glosa: el gestor, coordinación y
#: administración. El usuario de consulta no. Cada apertura sigue quedando en el «Registro de
#: actividad» (VER_SOPORTE_FACTURA).
NO_LOS_ABRE_CONSULTA = (
    "Los soportes de la factura (la historia clínica, la epicrisis) no los abre el usuario "
    "de consulta (P-159). Los abren el gestor, coordinación y administración."
)


def quien_abre_soportes(
    current_user: UsuarioRecord = Depends(get_usuario_actual),
) -> UsuarioRecord:
    """El gestor, coordinación y administración; el usuario de consulta no (P-159)."""
    if (current_user.rol or "").upper() not in (ROL_SUPER_ADMIN, ROL_COORDINADOR, ROL_AUDITOR):
        raise HTTPException(status_code=403, detail=NO_LOS_ABRE_CONSULTA)
    return current_user


# Si el último build fue hace más de este umbral, el healthz reporta degradado.
_UMBRAL_BUILD_OBSOLETO_SEG = 25 * 3600  # 25 horas (1 ciclo + margen)


@router.get("/healthz")
def healthz():
    """Sin sesión: solo si el índice de soportes está bien o con problemas.

    11-11-2026 (prueba y error de «Soportes»). Esta dirección contesta sin
    haber entrado, y el motor se ve desde afuera por el túnel. Le decía a
    cualquiera la ruta del servidor de radicación del hospital y cuántas
    facturas y archivos tiene el índice. Ahora dice el estado y el motivo, sin
    rutas ni cuentas; el detalle está en `/soportes-auto/stats`, que sí pide
    sesión.

      200 + {status: "ok"}                → el índice está armado y al día
      503 + {status: "degraded", ...}     → no alcanza la carpeta, o está viejo
    """
    s = get_indexer().stats()
    razones = []
    if not s["raiz_existe"]:
        razones.append("carpeta_no_accesible")
    if s["ultimo_error"]:
        razones.append("error_al_armar_el_indice")
    if s["construido_en_epoch"] == 0:
        razones.append("indice_nunca_construido")
    elif (
        s["construido_hace_seg"] is not None
        and s["construido_hace_seg"] > _UMBRAL_BUILD_OBSOLETO_SEG
    ):
        razones.append(f"indice_viejo:{s['construido_hace_seg'] / 3600:.1f}h")

    body = {
        "status": "ok" if not razones else "degraded",
        "razones_degradacion": razones,
    }
    if razones:
        # 503 hace que el balanceador / monitor lo detecte como caído
        raise HTTPException(status_code=503, detail=body)
    return body


@router.get("/stats")
def stats(
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Estado detallado del indexador. Requiere auth."""
    return get_indexer().stats()


@router.get("/factura/{numero}")
def soportes_de_factura(
    numero: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(quien_abre_soportes),
):
    """Devuelve los soportes detectados en disco para una factura.

    Acepta el número en cualquier formato (`HUS487523`, `HUS0000495050`,
    `495050`) — internamente se normaliza por la parte numérica.

    Auditoría PHI: cada llamada registra `LISTAR_SOPORTES_FACTURA` con
    factura, cantidad de archivos y usuario. Es obligatorio porque
    saber qué historias clínicas existen para un paciente ya es PHI.
    """
    if not numero or len(numero) < 3:
        raise HTTPException(400, "Número de factura inválido")
    indexer = get_indexer()
    soportes = indexer.lookup(numero)

    # Auditoría PHI
    try:
        ip = request.client.host if request.client else None
        AuditRepository(db).registrar(
            usuario_email=current_user.email,
            usuario_rol=getattr(current_user, "rol", "") or "",
            accion="LISTAR_SOPORTES_FACTURA",
            tabla="soportes_share",
            detalle=(
                f"factura={numero[:50]} encontrados={len(soportes)} "
                f"tipos={sorted({s['tipo_codigo'] for s in soportes})}"
            ),
            ip=ip,
        )
    except Exception as e_aud:  # nunca tumbar la respuesta por fallo de audit
        # Antes se callaba (28-11-2026): quién abrió los soportes quedaba sin registro.
        logging.getLogger("motor_glosas.soportes").warning(
            f"[AUDITORIA] No quedó el registro de la consulta de soportes: {e_aud}"
        )

    # Si el índice se está construyendo, la pantalla tiene que poder decirlo:
    # «no encontré nada» y «todavía no he terminado de mirar» son cosas muy
    # distintas para el auditor. 18-08-2026.
    estado_idx = indexer.stats()
    return {
        "factura": numero,
        "soportes": soportes,
        "total": len(soportes),
        "tipos_detectados": sorted({s["tipo_codigo"] for s in soportes}),
        "construyendo": bool(estado_idx.get("construyendo")),
        "facturas_indexadas": estado_idx.get("facturas_indexadas", 0),
    }


@router.get("/archivo")
def descargar_soporte(
    factura: str,
    nombre: str,
    request: Request,
    env: Optional[str] = None,
    mes: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(quien_abre_soportes),
):
    """Sirve UN soporte para el visor de la pantalla dividida (03-09-2026).

    Seguridad: la ruta del disco NUNCA viene del cliente. Se recibe la
    factura y el NOMBRE del archivo, y solo se sirve si ese nombre está en
    lo que el indexador ya conoce para esa factura — cualquier otro nombre
    (incluidos ../ o rutas) es 404/400. Auditoría PHI obligatoria: abrir una
    historia clínica queda registrado igual que listarla.
    """
    from fastapi.responses import FileResponse

    if not factura or len(factura) < 3:
        raise HTTPException(400, "Número de factura inválido")
    nombre = (nombre or "").strip()
    if not nombre or "/" in nombre or "\\" in nombre or ".." in nombre:
        raise HTTPException(400, "Nombre de archivo inválido")

    indexer = get_indexer()
    soportes = indexer.lookup(factura)
    # 11-11-2026: una factura que se radicó en dos envíos trae dos archivos con
    # el mismo nombre. Con el envío (y el mes) se abre el que se pidió; sin
    # ellos, el primero, como antes. La ruta sigue sin venir de afuera: se
    # escoge entre lo que el índice ya conoce de esa factura.
    del_nombre = [s for s in soportes if s.get("nombre_archivo") == nombre]
    exactos = [
        s
        for s in del_nombre
        if (env is None or (s.get("env") or "") == env)
        and (mes is None or (s.get("mes") or "") == mes)
    ]
    coincide = (exactos or ([] if (env is not None or mes is not None) else del_nombre) or [None])[
        0
    ]
    if coincide is None:
        detalle = "Ese archivo no está en el índice de soportes de esa factura."
        try:
            if indexer.stats().get("construyendo"):
                detalle += " El índice se está reconstruyendo: intente de nuevo en un momento."
        except (
            Exception
        ):  # adorno: solo agrega una pista al mensaje del 404; sin ella, el 404 sale igual
            pass
        raise HTTPException(404, detalle)

    ruta = Path(str(coincide.get("ruta") or ""))
    # 18-11-2026: «no alcanzo el servidor» no es «el archivo ya no está». Con el
    # PC del motor sin entrada al servidor, `Path.is_file()` lanzaba y esto salía
    # como «error inesperado». Ahora se dice, con lo que contestó Windows.
    mirada = carpetas_del_servidor.mirar(ruta)
    if not mirada.es_archivo:
        if mirada.motivo:
            raise HTTPException(
                CODIGO_SIN_SERVIDOR,
                "El motor no alcanza el servidor de soportes en este momento, así que no "
                f"puede abrir el archivo. {mirada.motivo}",
            )
        raise HTTPException(404, "El archivo ya no está en la ruta que conocía el índice.")

    try:
        ip = request.client.host if request.client else None
        AuditRepository(db).registrar(
            usuario_email=current_user.email,
            usuario_rol=getattr(current_user, "rol", "") or "",
            accion="VER_SOPORTE_FACTURA",
            tabla="soportes_share",
            detalle=f"factura={factura[:50]} archivo={nombre[:120]}",
            ip=ip,
        )
    except Exception as e_aud:  # nunca tumbar la respuesta por fallo de audit
        # Antes se callaba (28-11-2026): quién abrió los soportes quedaba sin registro.
        logging.getLogger("motor_glosas.soportes").warning(
            f"[AUDITORIA] No quedó el registro de la consulta de soportes: {e_aud}"
        )

    sufijo = ruta.suffix.lower()
    media = {
        ".pdf": "application/pdf",
        ".json": "application/json",
        ".xml": "application/xml",
        ".txt": "text/plain; charset=utf-8",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
    }.get(sufijo, "application/octet-stream")
    return FileResponse(
        ruta,
        media_type=media,
        filename=nombre,
        content_disposition_type="inline",
        headers={"Cache-Control": "private, max-age=300"},
    )


@router.get("/buscar")
def buscar_soportes(
    q: str,
    request: Request,
    limite: int = 30,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Búsqueda flexible sobre el indice de soportes.

    Acepta:
      - Numero de factura: "HUS245200", "245200" (con o sin prefijo)
      - Numero ENV: "ENV-189840", "189840"
      - Nombre EPS: "ALIANZA MEDELLIN", "FAMISANAR"
      - Combinaciones: "FAMISANAR ENV-189840"
      - Substring de archivo: "factura.pdf"

    Devuelve grupos por factura, cada uno con sus archivos detectados,
    EPS, ENV, año/mes, y la ruta absoluta de la carpeta para que el
    gestor pueda copiarla y pegarla en el explorador.

    Auditoria PHI: cada llamada se loggea (saber que historias clinicas
    consulta cada usuario es PHI segun politica HUS).
    """
    if not q or len(q.strip()) < 2:
        raise HTTPException(400, "Query debe tener al menos 2 caracteres")
    if limite < 1 or limite > 100:
        limite = 30

    indexer = get_indexer()
    resultados = indexer.buscar(q.strip(), limite=limite)

    # Audit log
    try:
        ip = request.client.host if request.client else None
        AuditRepository(db).registrar(
            usuario_email=current_user.email,
            usuario_rol=getattr(current_user, "rol", "") or "",
            accion="BUSCAR_SOPORTES",
            tabla="soportes_share",
            detalle=f"q={q[:100]} encontrados={len(resultados)}",
            ip=ip,
        )
    except Exception:
        pass  # adorno: AuditRepository.registrar ya avisa si no pudo anotar ([REGISTRO])

    return {
        "query": q,
        "total": len(resultados),
        "limite": limite,
        "resultados": resultados,
    }


def _reindexar_y_registrar(usuario_email: str, usuario_rol: str, ip: str | None) -> None:
    """Reconstruye el índice y deja constancia. Corre en segundo plano."""
    from app.database import SessionLocal

    inicio = time.time()
    stats_resultado = get_indexer().rebuild()
    duracion = round(time.time() - inicio, 2)
    db = SessionLocal()
    try:
        AuditRepository(db).registrar(
            usuario_email=usuario_email,
            usuario_rol=usuario_rol,
            accion="REINDEX_SOPORTES",
            tabla="soportes_share",
            detalle=(
                f"archivos={stats_resultado['archivos_indexados']} "
                f"facturas={stats_resultado['facturas_indexadas']} "
                f"duracion_s={duracion} "
                f"error={stats_resultado.get('ultimo_error') or 'ninguno'}"
            ),
            ip=ip,
        )
    except Exception:
        pass  # adorno: AuditRepository.registrar ya avisa si no pudo anotar ([REGISTRO])
    finally:
        db.close()


@router.post("/reindex")
def reindex(
    request: Request,
    tareas: BackgroundTasks,
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Arranca la reconstrucción del índice. Auditor+ por costo de I/O.

    18-08-2026 — Antes reconstruía DENTRO de la petición. Con el servidor
    real (miles de archivos por red) eso dura minutos: el navegador se
    quedaba colgado y el proxy cortaba con «Error 524», aunque el trabajo
    siguiera corriendo por dentro. Ahora se arranca en segundo plano y la
    pantalla consulta el avance con «Actualizar».
    """
    indexer = get_indexer()
    if indexer.stats().get("construyendo"):
        return {"arrancado": False, "mensaje": "Ya hay una indexación en curso.", **indexer.stats()}
    tareas.add_task(
        _reindexar_y_registrar,
        current_user.email,
        getattr(current_user, "rol", "") or "",
        request.client.host if request.client else None,
    )
    return {
        "arrancado": True,
        "mensaje": "Indexación arrancada. Use «Actualizar» para ver el avance.",
        **indexer.stats(),
    }


# ─── Jump-box agent (Plan B sin mount CIFS) ──────────────────────────
#
# Cuando Infra no puede montar el share en el server, una PC Windows
# que ya ve `Y:\` corre tools/jumpbox_sync.py y empuja los archivos
# vía POST. Los archivos se guardan bajo SOPORTES_LOCAL_ROOT preservando
# la estructura de carpetas del share. El indexador apunta al mismo
# directorio (SOPORTES_ROOT == SOPORTES_LOCAL_ROOT en este modo) y no
# nota la diferencia.

_EXT_PERMITIDAS = {".pdf", ".json", ".xml", ".txt", ".csv"}
_MAX_BYTES_POR_ARCHIVO = 50 * 1024 * 1024  # 50 MB
_MAX_BYTES_POR_LOTE = 200 * 1024 * 1024  # 200 MB total por request
_MAX_ARCHIVOS_POR_LOTE = 50


def _local_root() -> Path:
    """La carpeta donde el motor guarda lo que se le sube a mano.

    20-08-2026. Acá se resolvía la carpeta por cuenta propia, en un ORDEN
    DISTINTO al del indexador, y los PDF del .zip quedaban en una carpeta que
    el índice nunca recorría. Se arregló haciendo que las dos cosas usaran la
    misma carpeta.

    11-11-2026. Esa misma carpeta, en el PC, es el servidor de radicación del
    hospital: la pantalla quedó escribiendo en la carpeta oficial. Ahora lo
    subido va a la carpeta PROPIA del motor y el índice lee las dos. La regla
    sigue en UN solo sitio, el servicio
    (`soportes_autodiscovery_service.carpeta_de_lo_subido`); aquí no se
    resuelve nada a mano.
    """
    from app.services.soportes_autodiscovery_service import carpeta_de_lo_subido

    p = Path(carpeta_de_lo_subido())
    # Crear si no existe (idempotente). Sin esto el primer upload
    # falla con FileNotFoundError.
    try:
        p.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass  # adorno: si no se puede crear, el primer archivo que se suba dice por qué
    return p


def _safe_join(base: Path, rel_path: str) -> Optional[Path]:
    """Une `rel_path` (recibido del cliente) bajo `base` con validación
    estricta. Devuelve `None` si el path es inseguro.

    Bloquea: rutas absolutas, drive letters Windows, segmentos `..`,
    bytes nulos, paths que después de `.resolve()` salen de `base`.
    """
    if not rel_path or len(rel_path) > 500 or "\x00" in rel_path:
        return None
    # Normalizar separadores Windows → POSIX
    rel = rel_path.replace("\\", "/").lstrip("/")
    # Drive letter al inicio (Y:/foo, C:/foo)
    if len(rel) >= 2 and rel[1] == ":":
        return None
    # Segmentos peligrosos
    partes = [p for p in rel.split("/") if p]
    if any(p in {"..", "."} or not p.strip() for p in partes):
        return None
    candidato = (base / "/".join(partes)).resolve()
    base_resuelto = base.resolve()
    try:
        candidato.relative_to(base_resuelto)
    except ValueError:
        return None
    return candidato


@router.get("/facturas-objetivo")
def facturas_objetivo(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Devuelve la lista de facturas con glosas PENDIENTES de respuesta.

    Pensado para que el jump-box agent corra en modo `--solo-pendientes`
    y solo sincronice los PDFs de las facturas que el gestor realmente
    necesita responder ahora — en vez de los 144k archivos del share
    completo.

    Criterio "pendiente":
      • estado NO IN (LEVANTADA, CONCILIADA, ACEPTADA, RATIFICADA,
        ARCHIVADA, DUPLICADA_OCULTA)
      • workflow_state NO IN (RESPONDIDA, CONCILIADA, LEVANTADA)

    Devuelve facturas únicas + el conteo. La normalización (quitar
    ceros a la izquierda, quitar prefijo HUS) la hace el agente al
    matchear vs nombres de archivo del share.
    """
    from app.models.db import GlosaRecord

    estados_terminales = (
        "LEVANTADA",
        "CONCILIADA",
        "ACEPTADA",
        "RATIFICADA",
        "ARCHIVADA",
        "DUPLICADA_OCULTA",
    )
    workflow_terminales = ("RESPONDIDA", "CONCILIADA", "LEVANTADA")
    rows = (
        db.query(GlosaRecord.factura)
        .filter(GlosaRecord.factura.isnot(None))
        .filter(GlosaRecord.factura != "")
        .filter(~GlosaRecord.estado.in_(estados_terminales))
        .filter(
            (GlosaRecord.workflow_state.is_(None))
            | (~GlosaRecord.workflow_state.in_(workflow_terminales))
        )
        .distinct()
        .limit(5000)
        .all()
    )
    facturas = sorted({r[0].strip().upper() for r in rows if r[0]})
    return {
        "total": len(facturas),
        "facturas": facturas,
    }


@router.get("/manifest")
def manifest(
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Resumen del mirror local — lo usa el agente para saber qué
    archivos ya subió y evitar transferencias redundantes.

    Devuelve `{rel_path: {tamaño, mtime}}` para todos los archivos
    bajo SOPORTES_LOCAL_ROOT. El agente compara con su lado y solo
    sube los que cambiaron.
    """
    raiz = _local_root()
    if not raiz.exists():
        return {"raiz": str(raiz), "raiz_existe": False, "archivos": {}}
    archivos = {}
    for p in raiz.rglob("*"):
        if not p.is_file():
            continue
        try:
            rel = str(p.relative_to(raiz)).replace(os.sep, "/")
            st = p.stat()
            archivos[rel] = {"size": st.st_size, "mtime": int(st.st_mtime)}
        except OSError:
            continue  # adorno: un archivo que no se deja mirar no entra al manifiesto: la sincronización lo vuelve a mandar
    return {
        "raiz": str(raiz),
        "raiz_existe": True,
        "total_archivos": len(archivos),
        "archivos": archivos,
    }


@router.post("/upload-bulk")
async def upload_bulk(
    request: Request,
    files: list[UploadFile] = File(...),
    rel_paths: list[str] = Form(...),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Recibe un lote de archivos del agente jump-box y los guarda en
    `SOPORTES_LOCAL_ROOT` preservando la estructura indicada en
    `rel_paths`.

    Args:
        files: lista de archivos (multipart). Máx 50 archivos / 200 MB.
        rel_paths: ruta relativa para cada archivo, en el mismo orden.
                   Ej. ["ABRIL 2026 - SOPORTES RADICACION/.../FEV_X.pdf", ...]

    Validaciones:
        - Path traversal bloqueado (`_safe_join`).
        - Solo extensiones de soporte (.pdf .json .xml .txt .csv).
        - Tamaño por archivo y por lote.

    Tras escribir, NO dispara reindex automático para no recalcular en
    cada batch del agente. El agente debe llamar a `/reindex` cuando
    termine su pasada.
    """
    if len(files) != len(rel_paths):
        raise HTTPException(400, "Cantidad de files y rel_paths no coincide")
    if len(files) > _MAX_ARCHIVOS_POR_LOTE:
        raise HTTPException(400, f"Máx {_MAX_ARCHIVOS_POR_LOTE} archivos por lote")

    raiz = _local_root()
    raiz.mkdir(parents=True, exist_ok=True)

    resumen = {
        "guardados": 0,
        "ignorados_iguales": 0,
        "rechazados": [],
        "bytes_escritos": 0,
    }
    total_bytes = 0

    for upload, rel in zip(files, rel_paths):
        # Validación de path
        destino = _safe_join(raiz, rel)
        if destino is None:
            resumen["rechazados"].append({"rel": rel[:200], "motivo": "path_invalido"})
            continue
        # Validación de extensión
        if destino.suffix.lower() not in _EXT_PERMITIDAS:
            resumen["rechazados"].append({"rel": rel[:200], "motivo": "extension_no_permitida"})
            continue
        # Leer en memoria con tope de tamaño
        contenido = await upload.read(_MAX_BYTES_POR_ARCHIVO + 1)
        if len(contenido) > _MAX_BYTES_POR_ARCHIVO:
            resumen["rechazados"].append({"rel": rel[:200], "motivo": "demasiado_grande"})
            continue
        total_bytes += len(contenido)
        if total_bytes > _MAX_BYTES_POR_LOTE:
            resumen["rechazados"].append({"rel": rel[:200], "motivo": "lote_excede_total"})
            continue
        # Skip si ya existe con mismo tamaño (rápido — no compara hash)
        if destino.exists() and destino.stat().st_size == len(contenido):
            resumen["ignorados_iguales"] += 1
            continue
        # Escribir atómico (tmp → rename)
        try:
            destino.parent.mkdir(parents=True, exist_ok=True)
            tmp = destino.with_suffix(destino.suffix + ".tmp")
            tmp.write_bytes(contenido)
            tmp.replace(destino)
            resumen["guardados"] += 1
            resumen["bytes_escritos"] += len(contenido)
        except OSError as e:
            resumen["rechazados"].append({"rel": rel[:200], "motivo": f"io:{e}"})
        finally:
            # Liberar bytes en memoria explícitamente — Python no siempre
            # libera buffers grandes ad-hoc, y en Render Free 512 MB cada
            # batch de 50 PDFs acumula 50-200 MB que no se devuelven al
            # heap hasta el próximo GC. Forzamos del + recolectado.
            try:
                del contenido
            except NameError:
                pass  # adorno: liberar memoria: si no alcanzó a leerse, no hay qué liberar

    # Audit
    try:
        AuditRepository(db).registrar(
            usuario_email=current_user.email,
            usuario_rol=getattr(current_user, "rol", "") or "",
            accion="UPLOAD_BULK_SOPORTES",
            tabla="soportes_share",
            detalle=(
                f"guardados={resumen['guardados']} "
                f"ignorados={resumen['ignorados_iguales']} "
                f"rechazados={len(resumen['rechazados'])} "
                f"bytes={resumen['bytes_escritos']}"
            ),
            ip=request.client.host if request.client else None,
        )
    except Exception as _e:
        import logging as _l

        _l.getLogger("motor_glosas").debug(f"audit upload-bulk falló: {_e}")

    # Forzar GC después de procesar el batch — Render Free 512 MB
    # acumula bytes de PDFs sin liberar entre requests si no.
    try:
        import gc as _gc

        _gc.collect()
    except Exception:
        pass  # adorno: liberar memoria es un extra: el lote ya se guardó

    return resumen


# ─── F3: Importacion masiva via ZIP ────────────────────────────────────
# Permite subir un .zip con la estructura:
#   <FACTURA_HUS>/<archivo1.pdf>
#   <FACTURA_HUS>/<archivo2.pdf>
#   <FACTURA_HUS_2>/<...>
# El servidor extrae preservando la estructura (factura/archivo) bajo la
# carpeta propia del motor (`_local_root`). Cada archivo pasa por las mismas
# validaciones que upload-bulk: extension permitida, tamaño individual y
# total, y path traversal bloqueado.
_MAX_BYTES_ZIP = 250 * 1024 * 1024  # 250 MB el .zip comprimido
_MAX_BYTES_DESCOMPRIMIDO = 800 * 1024 * 1024  # 800 MB descomprimido (anti-bomb)
_MAX_ARCHIVOS_EN_ZIP = 500

# 11-11-2026 (prueba y error de «Soportes»). Los rechazos salían en pantalla
# como «extension_no_permitida» y «path_invalido». La clave se conserva para
# quien la lea desde un programa; a la persona se le dice `por_que`.
_POR_QUE_NO = {
    "path_invalido": "la ruta que trae dentro del ZIP no es válida",
    "extension_no_permitida": "ese tipo de archivo no se guarda: solo PDF, JSON, XML, TXT y CSV",
    "demasiado_grande": "pesa más de 50 MB",
    "demasiado_grande_real": "pesa más de 50 MB",
    "lote_excede_total": "el ZIP pasa de 800 MB al descomprimirlo",
    "sin_factura": "ni el archivo ni su carpeta dicen de qué factura es (HUS y el número)",
}


def _rechazo(rel: str, motivo: str) -> dict:
    clave = motivo.split(":")[0]
    return {
        "rel": rel[:200],
        "motivo": motivo,
        "por_que": _POR_QUE_NO.get(clave, "no se pudo guardar en el disco del motor"),
    }


def _con_la_factura_en_el_nombre(rel: str) -> Optional[str]:
    """La ruta del archivo dentro del ZIP, con la factura en el NOMBRE.

    El índice reconoce de qué factura es un soporte por el nombre del archivo
    (`FEV_900006037_HUS487233.pdf`). La propia pantalla recomendaba armar el
    ZIP como `FACTURA_HUS487233/FEV.pdf`: así el motor decía «guardado» y el
    archivo no aparecía nunca al buscar, porque el número estaba solo en la
    carpeta. Si el nombre no lo trae y una carpeta sí, se le agrega:
    `FACTURA_HUS487233/FEV_HUS487233.pdf`. Si no lo trae nadie, `None`.
    """
    from app.services.soportes_autodiscovery_service import _RE_FACTURA

    partes = [x for x in rel.replace("\\", "/").split("/") if x]
    if not partes:
        return None
    nombre = partes[-1]
    if _RE_FACTURA.search(nombre):
        return rel
    for carpeta in reversed(partes[:-1]):
        m = _RE_FACTURA.search(carpeta)
        if m:
            tallo, punto, extension = nombre.rpartition(".")
            nuevo = (
                f"{tallo}_{m.group(1).upper()}.{extension}"
                if punto
                else f"{nombre}_{m.group(1).upper()}"
            )
            return "/".join(partes[:-1] + [nuevo])
    return None


@router.post("/upload-zip")
async def upload_zip(
    request: Request,
    file: UploadFile = File(...),
    subcarpeta: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Sube un .zip con soportes y los guarda en la carpeta propia del motor.

    Args:
        file: archivo .zip (max 250 MB comprimido, 800 MB descomprimido).
        subcarpeta: carpetas opcionales donde dejarlo, DENTRO de la carpeta
            del motor (ej. "ABRIL 2026 - SOPORTES RADICACION/COMPENSAR": de
            ahí saca el índice el mes y la entidad).

    Validaciones:
        - Solo extension .zip aceptada en `file`.
        - Anti-zip-bomb: limite de bytes descomprimido total y por archivo.
        - Cada archivo extraido pasa por _safe_join + _EXT_PERMITIDAS.
        - Max 500 archivos dentro del zip.
        - Cada archivo tiene que decir de qué factura es, en su nombre o en
          su carpeta (`_con_la_factura_en_el_nombre`).

    Lo guardado queda a la vista del buscador de una vez
    (`SoportesIndexer.indexar_subidos`): no hace falta rehacer el índice.
    """
    import zipfile
    import io

    nombre_zip = (file.filename or "").lower()
    if not nombre_zip.endswith(".zip"):
        raise HTTPException(400, "El archivo tiene que ser un .zip.")

    # Leer en memoria con tope
    blob = await file.read(_MAX_BYTES_ZIP + 1)
    if len(blob) > _MAX_BYTES_ZIP:
        raise HTTPException(400, f"El ZIP pasa de {_MAX_BYTES_ZIP // (1024 * 1024)} MB.")
    if len(blob) < 22:
        raise HTTPException(400, "El ZIP está vacío o dañado.")

    raiz = _local_root()
    raiz.mkdir(parents=True, exist_ok=True)

    # Si hay subcarpeta, validar que sea segura tambien
    if subcarpeta:
        prefijo = _safe_join(raiz, subcarpeta)
        if prefijo is None:
            raise HTTPException(
                400,
                "La subcarpeta no es válida: escriba solo nombres de carpeta, "
                "por ejemplo «ABRIL 2026 - SOPORTES RADICACION/COMPENSAR».",
            )
    else:
        prefijo = raiz

    resumen = {
        "guardados": 0,
        "ignorados_iguales": 0,
        "rechazados": [],
        "bytes_escritos": 0,
        "subcarpeta": subcarpeta or "",
        # A cuáles se les agregó la factura al nombre, y de qué facturas quedó algo.
        "renombrados": [],
        "facturas": [],
        "a_la_vista": 0,
    }
    total_descomprimido = 0

    try:
        zf = zipfile.ZipFile(io.BytesIO(blob))
    except zipfile.BadZipFile:
        raise HTTPException(400, "Ese archivo no es un ZIP, o está dañado.")

    miembros = [m for m in zf.infolist() if not m.is_dir()]
    if not miembros:
        raise HTTPException(400, "El ZIP no trae ningún archivo.")
    if len(miembros) > _MAX_ARCHIVOS_EN_ZIP:
        raise HTTPException(
            400,
            f"El ZIP trae {len(miembros)} archivos y el tope es {_MAX_ARCHIVOS_EN_ZIP}. "
            "Pártalo en varios.",
        )

    from app.services.soportes_autodiscovery_service import _RE_FACTURA

    if subcarpeta:
        prefijo.mkdir(parents=True, exist_ok=True)
    quedaron: list[Path] = []
    facturas: set[str] = set()

    for info in miembros:
        rel = info.filename
        # Anti-zip-slip: rel no debe escapar
        if _safe_join(prefijo, rel) is None:
            resumen["rechazados"].append(_rechazo(rel, "path_invalido"))
            continue
        # Solo extensiones permitidas
        if Path(rel).suffix.lower() not in _EXT_PERMITIDAS:
            resumen["rechazados"].append(_rechazo(rel, "extension_no_permitida"))
            continue
        con_factura = _con_la_factura_en_el_nombre(rel)
        if con_factura is None:
            resumen["rechazados"].append(_rechazo(rel, "sin_factura"))
            continue
        destino = _safe_join(prefijo, con_factura)
        if destino is None:
            resumen["rechazados"].append(_rechazo(rel, "path_invalido"))
            continue
        # Tamaño descomprimido por archivo
        if info.file_size > _MAX_BYTES_POR_ARCHIVO:
            resumen["rechazados"].append(_rechazo(rel, "demasiado_grande"))
            continue
        if total_descomprimido + info.file_size > _MAX_BYTES_DESCOMPRIMIDO:
            resumen["rechazados"].append(_rechazo(rel, "lote_excede_total"))
            continue
        m = _RE_FACTURA.search(destino.name)
        # Skip si ya existe con mismo tamaño
        if destino.exists() and destino.stat().st_size == info.file_size:
            resumen["ignorados_iguales"] += 1
            total_descomprimido += info.file_size
            quedaron.append(destino)
            if m:
                facturas.add(m.group(1).upper())
            continue
        try:
            with zf.open(info) as src:
                contenido = src.read(_MAX_BYTES_POR_ARCHIVO + 1)
            if len(contenido) > _MAX_BYTES_POR_ARCHIVO:
                resumen["rechazados"].append(_rechazo(rel, "demasiado_grande_real"))
                continue
            destino.parent.mkdir(parents=True, exist_ok=True)
            tmp = destino.with_suffix(destino.suffix + ".tmp")
            tmp.write_bytes(contenido)
            tmp.replace(destino)
            resumen["guardados"] += 1
            resumen["bytes_escritos"] += len(contenido)
            total_descomprimido += len(contenido)
            quedaron.append(destino)
            if m:
                facturas.add(m.group(1).upper())
            if con_factura != rel:
                resumen["renombrados"].append({"rel": rel[:200], "quedo": destino.name[:200]})
        except Exception as e:
            resumen["rechazados"].append(_rechazo(rel, f"io:{str(e)[:60]}"))
        finally:
            try:
                del contenido
            except Exception:
                pass  # adorno: liberar memoria es un extra

    try:
        zf.close()
    except Exception:
        pass  # adorno: cerrar el ZIP: lo que traía ya se guardó

    resumen["facturas"] = sorted(facturas)
    # Lo guardado queda a la vista del buscador sin recorrer nada.
    try:
        resumen["a_la_vista"] = get_indexer().indexar_subidos(quedaron)
    except Exception as e:  # noqa: BLE001 — el archivo ya quedó; el índice lo toma al rehacerse
        import logging as _l

        _l.getLogger("motor_glosas").warning(f"[SOPORTES] lo subido no entró al índice: {e}")

    # Audit
    try:
        AuditRepository(db).registrar(
            usuario_email=current_user.email,
            usuario_rol=getattr(current_user, "rol", "") or "",
            accion="UPLOAD_ZIP_SOPORTES",
            tabla="soportes_share",
            detalle=(
                f"zip={file.filename} guardados={resumen['guardados']} "
                f"ignorados={resumen['ignorados_iguales']} "
                f"rechazados={len(resumen['rechazados'])} "
                f"bytes={resumen['bytes_escritos']} "
                f"subcarpeta={subcarpeta or '/'}"
            ),
            ip=request.client.host if request.client else None,
        )
    except Exception:
        pass  # adorno: AuditRepository.registrar ya avisa si no pudo anotar ([REGISTRO])

    try:
        del blob
        import gc as _gc

        _gc.collect()
    except Exception:
        pass  # adorno: liberar memoria es un extra: el ZIP ya se guardó

    return resumen
