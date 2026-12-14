"""Glosas ADRES — el paquete de glosas dentro del sistema.

Reemplaza el Excel con macro que el equipo llenaba a mano. El coordinador carga
una vez el `ReporteGlosasReclamPAQUETE` (y, si la tiene, la bitácora del
ajustador de detallados) y a partir de ahí **el gestor solo escribe el número
de factura**: la pantalla le trae las glosas ya clasificadas, el centro de
costos, la sugerencia de respuesta con su motivo, el detallado cruzado y el
texto consolidado para el ADRES.

Rutas:
    POST /glosas-adres/importar            carga el reporte (coordinador/admin)
    POST /glosas-adres/importar-bitacora   agrega el detallado cruzado
    POST /glosas-adres/importar-cifra-oficial  la glosa del ADRES por factura
    GET  /glosas-adres/paquetes            qué paquetes hay cargados
    GET  /glosas-adres/informe.xlsx        el paquete completo, como informe
    GET  /glosas-adres/facturas            la lista de facturas a auditar
    GET  /glosas-adres/buscar              autocompletado de facturas
    GET  /glosas-adres/factura/{numero}    TODO lo de esa factura
    GET  /glosas-adres/factura/{n}/paquetes  en qué paquete(s) está esa factura
    GET  /glosas-adres/factura/{n}/respuesta  el texto consolidado
    POST /glosas-adres/factura/{n}/estado  cierra la factura o la reabre
    GET  /glosas-adres/factura/{n}/evidencia.pdf   el PDF de evidencia
    POST /glosas-adres/glosa/{id}          guarda la decisión del gestor
    POST /glosas-adres/aplicar-sugerencias aplica las sugerencias en bloque
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import (
    get_auditor_o_superior,
    get_coordinador_o_admin,
    get_usuario_actual,
)
from app.core.logging_utils import logger
from app.database import get_db
from app.models.db import GlosaAdresRecord, PaqueteAdresRecord, UsuarioRecord
from app.services import preauditoria_adres as svc
from app.services.errores_de_archivo import mensaje_al_leer_excel, no_abre_como_excel
from app.services.evidencia_adres_pdf import (
    generar_pdf_evidencia,
    generar_zip_evidencias,
    nombre_archivo_evidencia,
    nombre_archivo_zip,
)
from app.services.glosas_adres_excel import construir_informe_paquete, nombre_informe
from app.core.rate_limit import tope_por_minuto

router = APIRouter(prefix="/glosas-adres", tags=["Glosas ADRES"])

MAX_BYTES = 40_000_000  # el reporte del 31068 pesa ~2 MB; damos margen de sobra


# ─── Cargue ──────────────────────────────────────────────────────────────────


def _el_que_no_abre(*archivos: tuple[str | None, bytes | None]) -> str:
    """El nombre del archivo que no es un .xlsx por dentro (un .xlsx es un .zip).

    El cargue lee el reporte y después la macro: si los dos llegaron, el aviso
    tiene que nombrar el que de verdad no abre (24-10-2026). Si no se sabe,
    va el primero, que es el que se lee primero.
    """
    import io
    import zipfile

    for nombre, datos in archivos:
        if datos and not zipfile.is_zipfile(io.BytesIO(datos)):
            return nombre or ""
    return archivos[0][0] or ""


@router.post("/importar")
async def importar(
    archivo: UploadFile = File(..., description="ReporteGlosasReclamPAQUETE NNNNN.xlsx"),
    paquete: str | None = Form(None, description="Número de paquete, si el reporte trae varios"),
    macro: UploadFile | None = File(
        None, description="Excel de la macro con la que venía trabajando el equipo (opcional)"
    ),
    facturas: UploadFile | None = File(
        None,
        description=(
            "FACTURAS PAQUETE NNNNN_NN FACTURAS.xlsx — trae la cifra oficial de glosa por "
            "factura, que es la única buena: el reporte por ítem repite renglones"
        ),
    ),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Carga el reporte del ADRES y lo deja pre-auditado.

    Volver a cargar el mismo paquete lo reemplaza, pero **las decisiones que el
    equipo ya tomó se conservan** y se vuelven a aplicar sobre las filas nuevas.
    """
    contenido = await archivo.read()
    if not contenido:
        raise HTTPException(400, "El archivo llegó vacío.")
    if len(contenido) > MAX_BYTES:
        raise HTTPException(413, "El archivo supera el tamaño máximo permitido.")
    contenido_macro = await macro.read() if macro is not None else None
    if contenido_macro and len(contenido_macro) > MAX_BYTES:
        raise HTTPException(413, "El Excel de la macro supera el tamaño máximo permitido.")
    contenido_facturas = await facturas.read() if facturas is not None else None
    if contenido_facturas and len(contenido_facturas) > MAX_BYTES:
        raise HTTPException(413, "El archivo de facturas supera el tamaño máximo permitido.")
    try:
        registro = svc.importar_reporte(
            db,
            contenido,
            nombre_archivo=archivo.filename or "reporte.xlsx",
            importado_por=usuario.email,
            paquete=paquete,
            macro=contenido_macro,
            facturas=contenido_facturas,
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:  # noqa: BLE001 - el detalle va al log
        logger.exception("Fallo importando el paquete ADRES")
        if no_abre_como_excel(e):
            # 24-10-2026: un reporte con contraseña o en .xls decía «No se pudo
            # leer el reporte: File is not a zip file», con un 500 como si el
            # motor se hubiera caído. Es el archivo, y el auditor lo arregla.
            nombre = _el_que_no_abre(
                (archivo.filename, contenido), (macro.filename if macro else "", contenido_macro)
            )
            raise HTTPException(
                400, mensaje_al_leer_excel(e, nombre, f"No se pudo leer el reporte: {e}")
            ) from e
        raise HTTPException(500, f"No se pudo leer el reporte: {e}") from e
    return {
        "ok": True,
        "paquete_id": registro.id,
        "numero_paquete": registro.numero_paquete,
        "filas": registro.total_filas,
        "facturas": registro.total_facturas,
        "valor_glosado": registro.valor_glosado,
    }


@router.post("/importar-bitacora")
async def importar_bitacora(
    paquete_id: int = Form(...),
    archivo: UploadFile = File(..., description="Bitácora CSV del ajustador de detallados"),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Agrega el detallado ya cruzado: qué pagó el ADRES y qué sigue glosado."""
    if db.get(PaqueteAdresRecord, paquete_id) is None:
        raise HTTPException(404, f"No existe el paquete {paquete_id}")
    contenido = await archivo.read()
    if not contenido:
        raise HTTPException(400, "El archivo llegó vacío.")
    if len(contenido) > MAX_BYTES:
        raise HTTPException(413, "El archivo supera el tamaño máximo permitido.")
    try:
        n = svc.importar_bitacora(db, contenido, paquete_id=paquete_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"ok": True, "items": n}


@router.post("/importar-reparto")
async def importar_reparto(
    paquete_id: int = Form(...),
    archivo: UploadFile = File(..., description="Tabla FACTURA / PROFESIONAL / TECNICO"),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Sube el reparto del área: quién audita cada factura del paquete.

    Lo pidió Yesid el 02-09-2026: la columna GESTOR del informe sale de la
    macro y en estos paquetes viene vacía, pero el área sí tiene el reparto
    hecho en su propia tabla de FACTURA / PROFESIONAL / TÉCNICO. El técnico es
    el gestor y el profesional la médica auditora. La lógica vive en el
    servicio; acá solo se recibe, se valida y se responde.
    """
    if db.get(PaqueteAdresRecord, paquete_id) is None:
        raise HTTPException(404, f"No existe el paquete {paquete_id}")
    contenido = await archivo.read()
    if not contenido:
        raise HTTPException(400, "El archivo llegó vacío.")
    if len(contenido) > MAX_BYTES:
        raise HTTPException(413, "El archivo supera el tamaño máximo permitido.")
    try:
        resumen = svc.importar_reparto(
            db, contenido, paquete_id=paquete_id, nombre_archivo=archivo.filename or ""
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        # 24-10-2026: un reparto con contraseña o en .xls no lo atajaba nadie:
        # salía «Internal Server Error» pelado y la pantalla decía «Error:
        # Unexpected token…». Cualquier otro error sigue como hoy.
        if not no_abre_como_excel(e):
            raise
        raise HTTPException(400, mensaje_al_leer_excel(e, archivo.filename, str(e))) from e
    return {"ok": True, **resumen}


@router.post("/importar-cifra-oficial")
async def importar_cifra_oficial(
    paquete_id: int = Form(...),
    archivo: UploadFile = File(
        ...,
        description=(
            "Reporte detalle reclamaciones del ADRES (Reclamaciones → Reportes Lupa al giro) "
            "o el archivo de facturas del paquete: la glosa del ADRES por factura"
        ),
    ),
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Pone la cifra oficial del ADRES en un paquete ya cargado, sin recargarlo.

    25-11-2026, paquete 31142: la cifra que entró con el paquete era la suma del
    mismo reporte, con los renglones repetidos. Recargar el paquete para
    cambiarla borra el detallado y le cambia el número al paquete; esto solo
    toca la cifra. La lógica vive en el servicio.
    """
    if db.get(PaqueteAdresRecord, paquete_id) is None:
        raise HTTPException(404, f"No existe el paquete {paquete_id}")
    contenido = await archivo.read()
    if not contenido:
        raise HTTPException(400, "El archivo llegó vacío.")
    if len(contenido) > MAX_BYTES:
        raise HTTPException(413, "El archivo supera el tamaño máximo permitido.")
    try:
        resumen = svc.importar_cifras_oficiales(db, contenido, paquete_id=paquete_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        # Un Excel con contraseña o en .xls: lo arregla el auditor, no es un 500.
        if not no_abre_como_excel(e):
            raise
        raise HTTPException(400, mensaje_al_leer_excel(e, archivo.filename, str(e))) from e
    return {"ok": True, **resumen}


@router.get("/paquetes")
def paquetes(
    db: Session = Depends(get_db),
    _usuario: UsuarioRecord = Depends(get_usuario_actual),
):
    """Los paquetes cargados, del más nuevo al más viejo."""
    filas = db.query(PaqueteAdresRecord).order_by(PaqueteAdresRecord.id.desc()).limit(50).all()
    return [
        {
            "id": p.id,
            "numero": p.numero_paquete,
            "archivo": p.archivo,
            "importado_en": p.importado_en.isoformat() if p.importado_en else None,
            "importado_por": p.importado_por,
            "filas": p.total_filas,
            "facturas": p.total_facturas,
            "valor_glosado": p.valor_glosado,
        }
        for p in filas
    ]


@router.get("/informe.xlsx", dependencies=[Depends(tope_por_minuto("10/minute"))])
def informe_xlsx(
    paquete_id: int | None = Query(None, description="Por defecto, el último paquete cargado"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """El paquete completo en un Excel que se puede leer, no un volcado.

    Lo pidió el área el 31-08-2026: el mismo tipo de informe que ya sale en
    Pre-auditoría. Trae las glosas agrupadas por causal, el reparto por área y
    centro de costos, el avance de cada gestor y el estado de cada factura, con
    fórmulas vivas sobre la hoja de datos. El armado vive en el servicio.
    """
    paquete = (
        db.get(PaqueteAdresRecord, paquete_id)
        if paquete_id
        else db.query(PaqueteAdresRecord).order_by(PaqueteAdresRecord.id.desc()).first()
    )
    if paquete is None:
        raise HTTPException(404, "No hay ningún paquete del ADRES cargado todavía.")
    contenido = construir_informe_paquete(
        db, paquete.id, generado_por=current_user.nombre or current_user.email
    )
    return Response(
        content=contenido,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{nombre_informe(paquete.numero_paquete)}"'
            )
        },
    )


# ─── Consulta ────────────────────────────────────────────────────────────────


@router.get("/buscar")
def buscar(
    q: str = Query("", description="Parte del número de factura"),
    paquete_id: int | None = None,
    limite: int = Query(15, ge=1, le=50),
    db: Session = Depends(get_db),
    _usuario: UsuarioRecord = Depends(get_usuario_actual),
):
    """Autocompletado: facturas del paquete que contienen ese texto."""
    consulta = db.query(GlosaAdresRecord.factura).distinct()
    if paquete_id:
        consulta = consulta.filter(GlosaAdresRecord.paquete_id == paquete_id)
    texto = (q or "").strip()
    if texto:
        consulta = consulta.filter(GlosaAdresRecord.factura.ilike(f"%{texto}%"))
    return [f[0] for f in consulta.order_by(GlosaAdresRecord.factura).limit(limite).all()]


@router.get("/facturas")
def facturas(
    paquete_id: int | None = None,
    estado: str | None = Query(None, description="PENDIENTE | EN PROCESO | CERRADA"),
    gestor: str | None = None,
    buscar: str = "",
    limite: int = Query(400, ge=1, le=1000),
    db: Session = Depends(get_db),
    _usuario: UsuarioRecord = Depends(get_usuario_actual),
):
    """La lista de facturas a auditar, con el avance de cada una.

    Es lo primero que sale al cargar el archivo del ADRES: el gestor ve de una
    vez qué facturas tiene por delante y hace clic en la que va a trabajar.
    """
    return svc.listar_facturas(
        db, paquete_id=paquete_id, estado=estado, gestor=gestor, buscar=buscar, limite=limite
    )


@router.get("/factura/{numero}")
def factura(
    numero: str,
    paquete_id: int | None = None,
    incluir_totales: bool = Query(
        False, description="Mostrar también los renglones de glosa total (normalmente se ocultan)"
    ),
    db: Session = Depends(get_db),
    _usuario: UsuarioRecord = Depends(get_usuario_actual),
):
    """Todo lo que el sistema sabe de esa factura, en una sola llamada."""
    datos = svc.consultar_factura(
        db, numero, paquete_id=paquete_id, incluir_totales=incluir_totales
    )
    if not datos["encontrada"]:
        # No basta con decir «no está»: el ADRES glosa la misma factura en
        # varios paquetes y la pantalla trabaja sobre el que está escogido
        # arriba. Si está en otro, se dice en cuál (31-08-2026).
        donde = svc.paquetes_de_factura(db, numero)
        if donde:
            lugares = ", ".join(f"el paquete {p['paquete'] or p['paquete_id']}" for p in donde)
            raise HTTPException(
                404,
                f"La factura {numero} no está en el paquete que tiene escogido, "
                f"pero sí está en {lugares}.",
            )
        raise HTTPException(404, f"La factura {numero} no está en ningún paquete cargado.")
    return datos


@router.get("/factura/{numero}/paquetes")
def paquetes_de_la_factura(
    numero: str,
    db: Session = Depends(get_db),
    _usuario: UsuarioRecord = Depends(get_usuario_actual),
):
    """En qué paquete(s) está esa factura, con sus glosas y su plata.

    Sirve para dos cosas de la pantalla: cuando el auditor busca una factura
    que no está en el paquete escogido, poder llevarlo al paquete donde sí
    está; y avisar cuando la misma factura viene glosada en dos paquetes.
    """
    return svc.paquetes_de_factura(db, numero)


class EstadoIn(BaseModel):
    estado: str  # PENDIENTE | EN PROCESO | CERRADA
    paquete_id: int | None = None
    nota: str | None = None


@router.post("/factura/{numero}/estado")
def estado_factura(
    numero: str,
    cuerpo: EstadoIn,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Cierra la factura cuando el gestor termina, o la vuelve a abrir."""
    try:
        return svc.cambiar_estado_factura(
            db,
            numero,
            estado=cuerpo.estado,
            paquete_id=cuerpo.paquete_id,
            usuario=usuario.email,
            nota=cuerpo.nota,
        )
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.get("/factura/{numero}/evidencia.pdf", dependencies=[Depends(tope_por_minuto("60/minute"))])
def evidencia_pdf(
    numero: str,
    paquete_id: int | None = None,
    db: Session = Depends(get_db),
    _usuario: UsuarioRecord = Depends(get_usuario_actual),
):
    """El PDF de evidencia de la factura auditada, para archivar y enviar."""
    datos = svc.consultar_factura(db, numero, paquete_id=paquete_id)
    if not datos["encontrada"]:
        raise HTTPException(404, f"La factura {numero} no está en ningún paquete cargado.")
    try:
        pdf = generar_pdf_evidencia(datos)
    except ImportError as e:  # pragma: no cover - reportlab va en requirements
        raise HTTPException(500, "Falta la librería para generar PDF (reportlab).") from e
    except Exception as e:  # noqa: BLE001
        # 02-09-2026. Antes cualquier tropiezo acá salía como un error pelado
        # del servidor y el gestor solo veía «HTTP 502». Ahora queda en el log
        # con el número de factura y en pantalla se dice qué pasó.
        logger.exception("PDF de evidencia de %s: no se pudo armar", numero)
        raise HTTPException(
            500, f"No se pudo armar el PDF de {numero}: {type(e).__name__}: {e}"
        ) from e
    nombre = nombre_archivo_evidencia(datos.get("factura") or numero)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.get(
    "/paquete/{paquete_id}/evidencias.zip", dependencies=[Depends(tope_por_minuto("30/minute"))]
)
def evidencias_zip(
    paquete_id: int,
    estado: str | None = Query(None, description="PENDIENTE | EN PROCESO | CERRADA"),
    db: Session = Depends(get_db),
    _usuario: UsuarioRecord = Depends(get_usuario_actual),
):
    """Un ZIP con el PDF de evidencia de cada factura del paquete.

    Lo pidió Yesid el 02-09-2026: «que salga una opción de descargar el PDF
    también de forma masiva y me quede en un zip con todas las facturas, un pdf
    por factura». Con 81 facturas, bajarlos de a uno es un día de trabajo.

    Si una factura no se puede armar, el ZIP igual sale y esa queda anotada en
    `NOVEDADES.txt`: un error en una no deja sin evidencia a las demás.
    """
    paquete = db.get(PaqueteAdresRecord, paquete_id)
    if paquete is None:
        raise HTTPException(404, f"No existe el paquete {paquete_id}")
    facturas = svc.datos_evidencia_del_paquete(db, paquete_id, estado=estado)
    if not facturas:
        raise HTTPException(
            404,
            "Ese paquete no tiene facturas con glosas para armar evidencia"
            + (f" en estado {estado}." if estado else "."),
        )
    try:
        contenido, novedades = generar_zip_evidencias(facturas)
    except ImportError as e:  # pragma: no cover - reportlab va en requirements
        raise HTTPException(500, "Falta la librería para generar PDF (reportlab).") from e
    if novedades:
        logger.warning(
            "ZIP de evidencias del paquete %s: %d factura(s) con novedad",
            paquete_id,
            len(novedades),
        )
    return Response(
        content=contenido,
        media_type="application/zip",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{nombre_archivo_zip(paquete.numero_paquete)}"'
            ),
            # Para que la pantalla pueda avisar sin abrir el ZIP.
            "X-Facturas": str(len(facturas)),
            "X-Novedades": str(len(novedades)),
            "Access-Control-Expose-Headers": "X-Facturas, X-Novedades",
        },
    )


@router.get("/factura/{numero}/respuesta")
def respuesta(
    numero: str,
    paquete_id: int | None = None,
    db: Session = Depends(get_db),
    _usuario: UsuarioRecord = Depends(get_usuario_actual),
):
    """El texto de respuesta consolidado, igual al que armaba la macro."""
    texto = svc.texto_respuesta_factura(db, numero, paquete_id=paquete_id)
    return {"factura": numero, "texto": texto}


# ─── Decisión del gestor ─────────────────────────────────────────────────────


class DecisionIn(BaseModel):
    decision: str | None = None  # SE ACEPTA | SE OBJETA | SE SUBSANA | "" para limpiar
    observacion_tecnico: str | None = None
    cantidad_aceptada: str | None = None
    valor_aceptado: float | None = None
    centro_costos: str | None = None
    medico: str | None = None


@router.post("/glosa/{glosa_id}")
def decidir(
    glosa_id: int,
    cuerpo: DecisionIn,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Guarda lo que el gestor decidió para una glosa."""
    try:
        glosa = svc.guardar_decision(
            db,
            glosa_id,
            decision=cuerpo.decision,
            observacion_tecnico=cuerpo.observacion_tecnico,
            cantidad_aceptada=cuerpo.cantidad_aceptada,
            valor_aceptado=cuerpo.valor_aceptado,
            centro_costos=cuerpo.centro_costos,
            medico=cuerpo.medico,
            usuario=usuario.email,
        )
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return svc.glosa_dict(glosa)


# ─── Reparto de áreas (solo SUPER ADMIN) ─────────────────────────────────────


@router.get("/centros-costos")
def centros_costos(
    paquete_id: int | None = None,
    db: Session = Depends(get_db),
    _usuario: UsuarioRecord = Depends(get_usuario_actual),
):
    """El catálogo oficial de centros de costos del hospital, para el desplegable."""
    return svc.catalogo_centros(db, paquete_id)


@router.get("/por-asignar")
def por_asignar(
    paquete_id: int | None = None,
    db: Session = Depends(get_db),
    _usuario: UsuarioRecord = Depends(get_usuario_actual),
):
    """Glosas esperando que un super admin les reparta el área."""
    return svc.pendientes_de_asignar(db, paquete_id=paquete_id)


class AreaIn(BaseModel):
    area: str  # FACTURACION (gestores) | PERTINENCIA (médicas)
    centro_costos: str | None = None
    medico: str | None = None


@router.post("/glosa/{glosa_id}/area")
def asignar_area(
    glosa_id: int,
    cuerpo: AreaIn,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Reparte una glosa de causal compartida entre gestores y médicas.

    ABIERTA A LOS GESTORES EL 31-08-2026, a pedido del área. Antes era solo de
    SUPER ADMIN y con eso las glosas de causal compartida se quedaban quietas
    esperando a una sola persona.

    Lo que NO cambia, y es lo que hacía prudente la restricción: quién toma la
    causal 4506 depende del procedimiento — el material de osteosíntesis y el
    de alto costo los revisa el médico auditor, no facturación. Por eso el
    reparto sigue siendo:

    - acotado: solo se puede asignar en las causales que de verdad trabajan dos
      áreas (hoy la 4506); en cualquier otra el motor responde con un error;
    - con testigo: queda grabado quién la asignó y cuándo
      (`area_asignada_por`, `area_asignada_en`);
    - reversible: se puede volver a asignar, no borra el trabajo de nadie.

    El motor además ya trae su propia sugerencia de área con el motivo
    (`area_sugerida`, `motivo_area`), que es lo que el gestor debe mirar antes
    de mandar a facturación algo que le corresponde al médico.
    """
    try:
        glosa = svc.asignar_area(
            db,
            glosa_id,
            area=cuerpo.area,
            usuario=usuario.email,
            centro_costos=cuerpo.centro_costos,
            medico=cuerpo.medico,
        )
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return svc.glosa_dict(glosa)


class AplicarIn(BaseModel):
    paquete_id: int
    factura: str | None = None
    solo_confianza: str | None = None  # APRENDIDA para aplicar solo el criterio del equipo


@router.post("/aplicar-sugerencias")
def aplicar(
    cuerpo: AplicarIn,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Copia las sugerencias del bot a la decisión, sin pisar lo ya decidido."""
    n = svc.aplicar_sugerencias(
        db,
        paquete_id=cuerpo.paquete_id,
        factura=cuerpo.factura,
        usuario=usuario.email,
        solo_confianza=cuerpo.solo_confianza,
    )
    return {"ok": True, "aplicadas": n}


# ─── Responder varias glosas de la misma causal de una sola vez ──────────────
#
# 21-08-2026, pedido de Yesid: «hay glosas que vienen por 7 ítems y a esos 7 se
# les da la misma respuesta, y hoy por hoy lo hacen uno a uno».


class RespuestaEnLoteIn(BaseModel):
    """Lo que el gestor marcó en pantalla, con su testigo.

    `causal_codigo` y `clasificacion` no son adorno: viajan como constancia de
    lo que la persona TENÍA a la vista. El servicio comprueba que cada glosa
    del lote sea de esa causal y esa clasificación, así una pantalla vieja o
    una petición armada a mano no puede escribir sobre glosas ajenas.

    No hay valor ni cantidad a propósito: la respuesta técnica se comparte, la
    plata no.
    """

    glosa_ids: list[int] = Field(..., min_length=1, max_length=200)
    observacion_tecnico: str = Field(..., max_length=4000)
    decision: str | None = None
    causal_codigo: str = ""
    clasificacion: str = ""


@router.post("/glosas/respuesta-en-lote")
def responder_en_lote(
    cuerpo: RespuestaEnLoteIn,
    db: Session = Depends(get_db),
    usuario: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Aplica UNA misma observación técnica —y opcionalmente una decisión— a
    varias glosas de la misma causal.

    Nunca falla entera por una fila mala: aplica lo que puede y devuelve por
    qué omitió cada una de las demás.
    """
    try:
        return svc.responder_en_lote(
            db,
            glosa_ids=cuerpo.glosa_ids,
            observacion_tecnico=cuerpo.observacion_tecnico,
            decision=cuerpo.decision,
            causal_codigo=cuerpo.causal_codigo,
            clasificacion=cuerpo.clasificacion,
            usuario=usuario.email,
        )
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
