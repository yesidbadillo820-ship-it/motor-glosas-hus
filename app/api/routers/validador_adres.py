"""El validador ADRES/FURIPS y el buscador de autorizaciones, en el portal.

Hasta el 13-08-2026 estas dos herramientas vivían fuera de la página: el
validador como una aplicación aparte en el puerto 8010 que hay que levantar
con un doble clic, y el buscador de autorizaciones como un bot de escritorio.
Yesid pidió que las dos vivan DENTRO del portal, que es donde el equipo ya
está trabajando y donde ya hay sesión, roles y registro de auditoría.

  POST /validador-adres/validar              sube soportes → arranca el trabajo
  GET  /validador-adres/estado/{id}          cómo va (el navegador consulta)
  GET  /validador-adres/excel/{id}           descarga el informe
  POST /validador-adres/autorizaciones       RIPS JSON → informe de autorizaciones
  POST /validador-adres/fur                  el Excel del FUR y del FUR de servicios →
                                             lo que hay que corregir antes de subirlos

La validación tarda minutos con un paquete grande, así que corre en segundo
plano y el navegador pregunta por su identificador. La lógica es la MISMA que
usa la aplicación aparte (`app/services/validador_adres_service.py`): un solo
código, para que una corrección no haya que hacerla dos veces.

Roles: auditor o superior. Por acá entran soportes con historia clínica.
"""

from __future__ import annotations

import logging
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from app.api.deps import get_auditor_o_superior
from app.models.schemas import (
    RevisionFurOut,
    ValidacionAdresEstadoOut,
    ValidacionAdresIniciadaOut,
)
from app.models.db import UsuarioRecord
from app.services import prevalidador_fur as pf
from app.services import validador_adres_service as vas
from app.core.rate_limit import tope_por_minuto

logger = logging.getLogger("motor_glosas")

router = APIRouter(prefix="/validador-adres", tags=["Validador ADRES"])


def _guardar(archivo: UploadFile, destino: Path, con_carpetas: bool = False) -> Path:
    """Escribe la subida en disco respetando el tope de tamaño.

    El nombre lo pone el cliente: dónde queda lo decide
    `vas.ruta_para_guardar`, que no deja salir de la carpeta del trabajo ni
    pisar otro archivo con el mismo nombre.
    """
    ruta = vas.ruta_para_guardar(destino, archivo.filename or "archivo", con_carpetas)
    nombre = ruta.name
    limite = vas.MAX_MB_ARCHIVO * 1024 * 1024
    escrito = 0
    with open(ruta, "wb") as fh:
        while trozo := archivo.file.read(1024 * 1024):
            escrito += len(trozo)
            if escrito > limite:
                fh.close()
                ruta.unlink(missing_ok=True)
                raise HTTPException(
                    413,
                    f"«{nombre}» supera los {vas.MAX_MB_ARCHIVO} MB permitidos por archivo.",
                )
            fh.write(trozo)
    return ruta


@router.post("/validar", response_model=ValidacionAdresIniciadaOut)
async def validar_soportes(
    tareas: BackgroundTasks,
    archivos: list[UploadFile] = File(...),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Recibe los soportes del ADRES y arranca la validación.

    Acepta los TXT del FURIPS sueltos o todo dentro de un ZIP, que es como
    llegan del servidor de facturación.
    """
    if not archivos:
        raise HTTPException(400, "No se subió ningún archivo.")

    trabajo_id, carpeta = vas.crear_trabajo(quien=current_user.email or "")
    guardados = 0
    descartados: list[str] = []
    try:
        for archivo in archivos:
            if not vas.extension_permitida(archivo.filename or ""):
                descartados.append(Path(archivo.filename or "archivo").name)
                continue
            ruta = _guardar(archivo, carpeta)
            if ruta.suffix.lower() == ".zip":
                try:
                    guardados += vas.extraer_zip_seguro(ruta, carpeta)
                except Exception as e:
                    raise HTTPException(400, f"El ZIP «{ruta.name}» no se pudo abrir: {e}") from e
            else:
                guardados += 1
    except HTTPException:
        # Un archivo que pasa del tope o un ZIP dañado: el trabajo no arranca,
        # así que su carpeta —con lo que ya se había guardado— no se queda.
        shutil.rmtree(carpeta, ignore_errors=True)
        vas.descartar_trabajo(trabajo_id)
        raise

    if not guardados:
        shutil.rmtree(carpeta, ignore_errors=True)
        vas.descartar_trabajo(trabajo_id)
        excel = any(Path(d).suffix.lower() == ".xlsx" for d in descartados)
        raise HTTPException(
            400,
            "Ninguno de los archivos sirve para validar. Se aceptan "
            + ", ".join(sorted(vas.EXT_PERMITIDAS))
            + (
                ". El Excel del FUR y del FUR de servicios se revisa en el cuadro «Revisar "
                "el FUR y el FUR de servicios», más abajo."
                if excel
                else ""
            ),
        )

    logger.info(
        f"[VALIDADOR-ADRES] trabajo {trabajo_id} creado por {current_user.email} "
        f"con {guardados} archivo(s)"
    )
    tareas.add_task(vas.correr_validacion, trabajo_id, carpeta)
    return {
        "trabajo_id": trabajo_id,
        "archivos": guardados,
        "estado": "EN_COLA",
        "descartados": descartados[:50],
    }


@router.get("/estado/{trabajo_id}", response_model=ValidacionAdresEstadoOut)
def estado_validacion(
    trabajo_id: str,
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Cómo va el trabajo. El navegador consulta cada pocos segundos."""
    tr = vas.estado(trabajo_id)
    if not tr:
        raise HTTPException(404, vas.MENSAJE_YA_NO_ESTA)
    return {
        "estado": tr["estado"],
        "mensaje": tr["mensaje"],
        "progreso": tr["progreso"],
        "total": tr["total"],
        "facturas": len(tr.get("resultados") or []),
    }


@router.get("/excel/{trabajo_id}")
def descargar_informe(
    trabajo_id: str,
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Descarga el informe de la validación en Excel."""
    tr = vas.estado(trabajo_id)
    if not tr:
        raise HTTPException(404, vas.MENSAJE_YA_NO_ESTA)
    if tr["estado"] != "LISTO":
        raise HTTPException(409, f"La validación todavía no termina ({tr['estado']}).")
    salida = vas.generar_informe(trabajo_id)
    if not salida:
        raise HTTPException(
            409,
            "El Excel de esa validación no está. Vuelva a subir los archivos y valide otra vez.",
        )
    fecha = datetime.now().strftime("%Y%m%d")
    return FileResponse(
        salida,
        filename=f"INFORME_VALIDACION_FURIPS_{fecha}.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@router.post("/autorizaciones", dependencies=[Depends(tope_por_minuto("30/minute"))])
async def buscar_autorizaciones(
    archivos: list[UploadFile] = File(...),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Busca los números de autorización en los RIPS JSON y devuelve el Excel.

    Acepta los JSON sueltos, el ZIP de la carpeta de facturación o una carpeta
    completa: si el nombre de cada archivo trae sus carpetas, se conservan, y
    el buscador recorre todas las subcarpetas.

    A diferencia de la validación FURIPS, esto es rápido: se responde con el
    archivo en la misma petición, sin trabajo en segundo plano.

    Si nada de lo subido es un RIPS, responde 400 diciendo qué era cada cosa.
    Las cabeceras `X-Rips-Leidos` y `X-Rips-No-Leidos` dicen cuántos se leyeron
    y cuántos no, para que la pantalla lo cuente.
    """
    if not archivos:
        raise HTTPException(400, "No se subió ningún archivo.")

    carpeta = Path(tempfile.mkdtemp(prefix="autoriz_rips_"))
    # Lo subido va en su subcarpeta; el Excel, al lado. Así el buscador no se
    # encuentra con su propio informe ni la ruta relativa lleva tramos de más.
    subido = carpeta / "subido"
    subido.mkdir()
    try:
        entradas = 0
        for archivo in archivos:
            nombre = Path(archivo.filename or "archivo").name
            if Path(nombre).suffix.lower() not in {".json", ".zip"}:
                continue
            ruta = _guardar(archivo, subido, con_carpetas=True)
            entradas += 1
            if ruta.suffix.lower() == ".zip":
                try:
                    vas.extraer_zip_seguro(ruta, ruta.parent)
                except Exception as e:
                    raise HTTPException(400, f"El ZIP «{ruta.name}» no se pudo abrir: {e}") from e
                ruta.unlink(missing_ok=True)

        if not entradas:
            raise HTTPException(400, "Suba los RIPS en .json o el .zip de la carpeta.")

        salida = carpeta / "INFORME_AUTORIZACIONES_RIPS.xlsx"
        try:
            hecho = vas.informe_de_autorizaciones(subido, salida)
        except vas.SinRips as e:
            raise HTTPException(400, str(e)) from e
        logger.info(
            f"[AUTORIZACIONES-RIPS] informe generado por {current_user.email} "
            f"desde {entradas} entrada(s): {hecho['leidos']} RIPS leídos, "
            f"{len(hecho['no_leidos'])} no"
        )
        fecha = datetime.now().strftime("%Y%m%d")
        # La carpeta temporal se borra DESPUÉS de enviar el archivo (tarea de
        # fondo de la respuesta). Antes no se borraba en el camino de éxito:
        # cada búsqueda dejaba en el disco los JSON subidos y el Excel, y en
        # el PC de cartera eso terminaba llenando el disco.
        return FileResponse(
            salida,
            filename=f"INFORME_AUTORIZACIONES_RIPS_{fecha}.xlsx",
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "X-Rips-Leidos": str(hecho["leidos"]),
                "X-Rips-No-Leidos": str(len(hecho["no_leidos"])),
            },
            background=BackgroundTask(shutil.rmtree, carpeta, ignore_errors=True),
        )
    except HTTPException:
        shutil.rmtree(carpeta, ignore_errors=True)
        raise
    except Exception as e:
        shutil.rmtree(carpeta, ignore_errors=True)
        logger.exception("[AUTORIZACIONES-RIPS] falló la búsqueda")
        raise HTTPException(500, f"No se pudo generar el informe: {e}") from e


def _leer_excel(archivo: Optional[UploadFile]) -> tuple[Optional[bytes], str]:
    """El contenido del Excel subido y su nombre, o (None, "") si no se subió."""
    if archivo is None or not (archivo.filename or ""):
        return None, ""
    nombre = Path(archivo.filename or "archivo").name
    if Path(nombre).suffix.lower() != ".xlsx":
        raise HTTPException(400, f"«{nombre}» no es un Excel .xlsx.")
    contenido = archivo.file.read(pf.MAX_MB * 1024 * 1024 + 1)
    if len(contenido) > pf.MAX_MB * 1024 * 1024:
        raise HTTPException(
            413, f"«{nombre}» pasa de {pf.MAX_MB} MB: no parece el FUR de una factura."
        )
    return contenido, nombre


@router.post("/fur", response_model=RevisionFurOut)
def revisar_fur(
    fur: Optional[UploadFile] = File(None),
    ser: Optional[UploadFile] = File(None),
    cruzar_rips: bool = Form(True),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Revisa el Excel del FUR (plantilla «Prevalidador») y el del FUR de servicios
    (plantilla «Hoja») antes de subirlos al ADRES (Yesid, 09-12-2026: «no encontre esa
    pantalla de prevalidador»). Responde en la misma petición: son archivos pequeños.

    Si `cruzar_rips`, busca el RIPS de la factura en el servidor de facturación
    electrónica y compara lo facturado. La lógica está en `prevalidador_fur`."""
    contenido_fur, nombre_fur = _leer_excel(fur)
    contenido_ser, nombre_ser = _leer_excel(ser)
    if contenido_fur is None and contenido_ser is None:
        raise HTTPException(400, "Suba el FUR, el FUR de servicios o los dos, en Excel (.xlsx).")
    try:
        r = pf.revisar(
            contenido_fur,
            contenido_ser,
            nombre_fur=nombre_fur or "FUR",
            nombre_ser=nombre_ser or "FUR de servicios",
            cruzar_rips=cruzar_rips,
        )
    except pf.ArchivoMalo as e:
        raise HTTPException(400, str(e)) from e
    logger.info(
        f"[VALIDADOR-ADRES] FUR revisado por {current_user.email}: factura {r.factura or '—'}, "
        f"{r.errores} error(es) y {r.avisos} aviso(s)"
    )
    return r.a_dict()
