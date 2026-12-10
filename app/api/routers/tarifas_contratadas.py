"""Tarifas contratadas por EPS: endpoints admin para cargar/consultar
el catálogo de tarifas pactadas por contrato.

Flujo típico:
  1. COORDINADOR/SUPER_ADMIN sube CSV en /tarifas-contratadas/import-csv.
  2. El sistema parsea las filas y upsert-ea en tarifas_contratadas.
  3. Al analizar una glosa TA, el motor consulta buscar_tarifa(eps, cups)
     y decide si el valor facturado coincide con el pactado.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_coordinador_o_admin, get_usuario_actual
from app.models.schemas import TarifaContratadaOut, TarifasStatsOut
from app.core.logging_utils import logger
from app.database import get_db
from app.models.db import TarifaContratadaRecord, UsuarioRecord
from app.repositories.audit_repository import AuditRepository
from app.services.tarifas_excel_parser import parsear_excel_tarifas

router = APIRouter(prefix="/tarifas-contratadas", tags=["Tarifas Contratadas"])


# ─── Helpers ─────────────────────────────────────────────────────────────────


def _normalizar_valor(v: str) -> float:
    """Parsea un string con formato COP (puntos/comas/signo peso) a float.

    E01 — Principio N.º 1 (SINAC CORE primero): delega en el parser único del
    núcleo (`app.utils.moneda.parse_valor_cop`). Era una copia literal de la de
    `tarifas_excel_parser`, con el mismo par de puntos ciegos: el separador de
    miles con apóstrofo (`1'500.000`) y las cifras en palabras (`850 millones`)
    se leían como CERO.
    """
    from app.utils.moneda import parse_valor_cop

    return parse_valor_cop(v)


def _parsear_fecha_opcional(v: str) -> Optional[datetime]:
    if not v or not v.strip():
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(v.strip(), fmt)
        except (
            ValueError
        ):  # adorno: se prueba el formato de fecha siguiente; si ninguno sirve, devuelve None
            continue
    return None


# 24-10-2026. Los avisos le pedían al auditor «Pase eps_override=NOMBRE como
# query param», que es como se llama el dato por dentro. Él no ve eso: ve una
# casilla en la pantalla de Tarifas. Estos son los nombres de esas casillas,
# copiados de static/index.html (la prueba comprueba que sigan siendo iguales).
_CASILLA_EPS_EXCEL = "EPS (opcional, solo si el Excel no la trae clara)"
_CASILLA_EPS_CSV = "EPS por defecto (si el CSV no trae columna eps)"


def _aviso_no_se_guardo(eps: str) -> str:
    """Lo que ve el auditor cuando la base de datos no acepta el guardado.

    24-10-2026. Antes salía «Error al guardar: …» con la consulta SQL en
    inglés pegada: no decía qué pasó ni qué hacer. La traza sigue yendo al
    registro del servidor, para quien la tenga que revisar.
    """
    return (
        f"No se guardaron las tarifas nuevas de {eps}: la base de datos no aceptó "
        "el cambio. Las tarifas que ya había siguen como estaban. Vuelva a importar "
        "el archivo; si se repite, mande un pantallazo de este aviso."
    )


# ─── Endpoints ───────────────────────────────────────────────────────────────


@router.get("", response_model=list[TarifaContratadaOut])
def listar_tarifas(
    eps: Optional[str] = Query(None, description="Filtrar por EPS (contains, case-insensitive)"),
    cups: Optional[str] = Query(None, description="Filtrar por código CUPS exacto"),
    solo_activas: bool = Query(True),
    limite: int = Query(200, ge=1, le=2000),
    response: Response = None,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Lista tarifas contratadas con filtros.

    11-11-2026. La lista viene recortada a `limite` y nadie lo decía: con
    22.002 tarifas cargadas la pantalla mostraba 500 como si fueran todas. El
    encabezado `X-Total-Count` lleva cuántas coinciden de verdad, para que la
    pantalla diga «500 de 22.002». El cuerpo sigue siendo la misma lista.
    """
    q = db.query(TarifaContratadaRecord)
    if solo_activas:
        q = q.filter(TarifaContratadaRecord.activa == 1)
    if eps:
        q = q.filter(TarifaContratadaRecord.eps.ilike(f"%{eps.strip()}%"))
    if cups:
        q = q.filter(TarifaContratadaRecord.codigo_cups == cups.strip())
    if response is not None:
        response.headers["X-Total-Count"] = str(q.count())
    registros = (
        q.order_by(TarifaContratadaRecord.eps, TarifaContratadaRecord.codigo_cups)
        .limit(limite)
        .all()
    )
    return [
        {
            "id": r.id,
            "eps": r.eps,
            "contrato_numero": r.contrato_numero,
            "codigo_cups": r.codigo_cups,
            "descripcion": r.descripcion,
            "valor_pactado": r.valor_pactado,
            "modalidad": r.modalidad,
            "tipo_tarifa": r.tipo_tarifa or "VALOR_FIJO",
            "factor_ajuste": r.factor_ajuste or 0.0,
            "fuente_archivo": r.fuente_archivo,
            "vigencia_desde": r.vigencia_desde.isoformat() if r.vigencia_desde else None,
            "vigencia_hasta": r.vigencia_hasta.isoformat() if r.vigencia_hasta else None,
            "creado_en": r.creado_en.isoformat() if r.creado_en else None,
            "creado_por": r.creado_por,
            "activa": bool(r.activa),
        }
        for r in registros
    ]


@router.get("/buscar")
def buscar_tarifa(
    eps: str = Query(..., min_length=2),
    cups: str = Query(..., min_length=2),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Busca una tarifa específica por EPS + CUPS. Usado por el motor de glosas.

    Retorna la tarifa activa más reciente si hay múltiples. Si no encuentra,
    retorna 404 para que el caller sepa que no hay dato pactado y caiga al
    flujo por defecto (tarifa IA / SOAT pleno).
    """
    q = (
        db.query(TarifaContratadaRecord)
        .filter(TarifaContratadaRecord.activa == 1)
        .filter(TarifaContratadaRecord.eps.ilike(f"%{eps.strip()}%"))
        .filter(TarifaContratadaRecord.codigo_cups == cups.strip())
        .order_by(TarifaContratadaRecord.creado_en.desc())
    )
    r = q.first()
    if not r:
        raise HTTPException(
            status_code=404, detail="Sin tarifa pactada para esa combinación EPS + CUPS"
        )
    return {
        "id": r.id,
        "eps": r.eps,
        "contrato_numero": r.contrato_numero,
        "codigo_cups": r.codigo_cups,
        "descripcion": r.descripcion,
        "valor_pactado": r.valor_pactado,
        "modalidad": r.modalidad,
        "tipo_tarifa": r.tipo_tarifa or "VALOR_FIJO",
        "factor_ajuste": r.factor_ajuste or 0.0,
        "fuente_archivo": r.fuente_archivo,
    }


@router.post("/import-csv")
async def importar_csv(
    archivo: UploadFile = File(...),
    eps_default: Optional[str] = Query(
        None, description="EPS a asignar si la columna EPS no viene en el CSV"
    ),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Importa un CSV con tarifas pactadas. Columnas esperadas (case-insensitive,
    en cualquier orden):
        eps, contrato, cups, descripcion, valor, modalidad,
        vigencia_desde, vigencia_hasta

    Mínimo obligatorio: cups + valor (+ eps si no viene eps_default).
    Upsert: si ya existe (eps + cups + contrato) → actualiza; si no → crea.
    """
    if not archivo.filename.lower().endswith((".csv", ".txt")):
        raise HTTPException(400, "Ese archivo no es un CSV: se recibe .csv o .txt.")
    contenido = await archivo.read()
    if len(contenido) > 5_000_000:
        raise HTTPException(413, "El CSV pesa más de 5 MB. Pártalo en dos archivos.")

    # Auto-detectar encoding: utf-8-sig (con BOM), utf-8, latin-1
    texto = None
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            texto = contenido.decode(enc)
            break
        except (
            UnicodeDecodeError
        ):  # adorno: se prueba la codificación siguiente; si ninguna sirve, abajo se dice
            continue
    if texto is None:
        texto = contenido.decode("utf-8", errors="ignore")

    # Auto-detectar separador: coma, punto y coma, tab
    primera = texto.split("\n", 1)[0] if texto else ""
    sep = ";" if primera.count(";") > primera.count(",") else ","
    if "\t" in primera and primera.count("\t") > primera.count(sep):
        sep = "\t"

    reader = csv.DictReader(io.StringIO(texto), delimiter=sep)
    if not reader.fieldnames:
        raise HTTPException(400, "El CSV está vacío o no trae la fila de títulos.")

    # Mapa de nombres de columna → campo interno (case-insensitive)
    alias_map = {
        "eps": ["eps", "entidad", "pagador"],
        "contrato": ["contrato", "contrato_numero", "numero_contrato", "no. contrato"],
        "cups": ["cups", "codigo_cups", "codigo cups", "cups_cum", "cum"],
        "descripcion": ["descripcion", "descripción", "servicio", "nombre_servicio"],
        "valor": ["valor", "valor_pactado", "valor pactado", "precio", "tarifa"],
        "modalidad": ["modalidad", "tipo_tarifa", "metodo", "observacion", "observación"],
        "vigencia_desde": ["vigencia_desde", "desde", "fecha_desde", "inicio"],
        "vigencia_hasta": ["vigencia_hasta", "hasta", "fecha_hasta", "fin"],
    }
    # Normalizar headers del CSV
    headers_norm = {h.strip().lower(): h for h in (reader.fieldnames or []) if h}
    col_map = {}
    for campo, aliases in alias_map.items():
        for a in aliases:
            if a in headers_norm:
                col_map[campo] = headers_norm[a]
                break

    # Validar que tengamos al menos cups + valor
    if "cups" not in col_map or "valor" not in col_map:
        raise HTTPException(
            400,
            "El CSV debe traer al menos las columnas «cups» y «valor». "
            f"Las que trae: {', '.join(headers_norm.keys()) or 'ninguna'}.",
        )
    if "eps" not in col_map and not eps_default:
        raise HTTPException(
            400,
            f"El CSV no trae la columna 'eps'. Escriba el nombre de la EPS en la casilla "
            f"«{_CASILLA_EPS_CSV}» y vuelva a importar el archivo.",
        )

    fuente = archivo.filename[:300]
    creadas = 0
    actualizadas = 0
    errores: list[str] = []
    # Para decirle en el aviso de qué EPS no se guardaron las tarifas.
    eps_del_archivo: set[str] = set()
    for idx, fila in enumerate(reader, start=2):  # start=2 porque fila 1 = encabezados
        try:
            cups_val = (fila.get(col_map["cups"]) or "").strip()
            if not cups_val:
                continue
            valor_raw = fila.get(col_map["valor"]) or ""
            valor = _normalizar_valor(valor_raw)
            if valor <= 0:
                errores.append(
                    f"Fila {idx}: el valor «{valor_raw}» del CUPS {cups_val} no es una cifra "
                    "mayor que cero. No se cargó."
                )
                continue

            eps_val = (
                (fila.get(col_map["eps"]) if "eps" in col_map else "") or eps_default or ""
            ).strip()
            if not eps_val:
                errores.append(
                    f"Fila {idx}: no dice la EPS y la casilla «{_CASILLA_EPS_CSV}» está vacía. "
                    "No se cargó."
                )
                continue
            eps_del_archivo.add(eps_val)

            contrato_val = (
                (fila.get(col_map.get("contrato", "")) or "").strip()
                if "contrato" in col_map
                else ""
            )
            descripcion = (
                (fila.get(col_map.get("descripcion", "")) or "").strip()
                if "descripcion" in col_map
                else ""
            )
            modalidad = (
                (fila.get(col_map.get("modalidad", "")) or "").strip()
                if "modalidad" in col_map
                else ""
            )
            vig_desde = (
                _parsear_fecha_opcional(fila.get(col_map.get("vigencia_desde", "")) or "")
                if "vigencia_desde" in col_map
                else None
            )
            vig_hasta = (
                _parsear_fecha_opcional(fila.get(col_map.get("vigencia_hasta", "")) or "")
                if "vigencia_hasta" in col_map
                else None
            )
            # 11-11-2026. El Excel ya rechazaba la vigencia al revés; el CSV la
            # guardaba (desde el 31-12 hasta el 01-01), y esa tarifa no aplica
            # nunca: el liquidador la marcaba después, cuando ya estaba cargada.
            if vig_desde and vig_hasta and vig_hasta < vig_desde:
                errores.append(
                    f"Fila {idx}: la vigencia del CUPS {cups_val} está al revés "
                    f"(termina el {vig_hasta:%d-%m-%Y}, antes de empezar el "
                    f"{vig_desde:%d-%m-%Y}). No se cargó."
                )
                continue

            # Upsert: buscar tarifa existente con (eps, cups, contrato)
            existente = (
                db.query(TarifaContratadaRecord)
                .filter(TarifaContratadaRecord.eps == eps_val)
                .filter(TarifaContratadaRecord.codigo_cups == cups_val)
                .filter(TarifaContratadaRecord.contrato_numero == (contrato_val or None))
                .first()
            )
            campos = dict(
                eps=eps_val,
                contrato_numero=contrato_val or None,
                codigo_cups=cups_val,
                descripcion=descripcion or None,
                valor_pactado=valor,
                modalidad=modalidad or None,
                tipo_tarifa="VALOR_FIJO",
                factor_ajuste=0.0,
                fuente_archivo=fuente,
                vigencia_desde=vig_desde,
                vigencia_hasta=vig_hasta,
                creado_por=current_user.email,
                activa=1,
            )
            if existente:
                for k, v in campos.items():
                    setattr(existente, k, v)
                actualizadas += 1
            else:
                db.add(TarifaContratadaRecord(**campos))
                creadas += 1
        except Exception as e:
            logger.warning(f"[TARIFAS] CSV '{fuente}', fila {idx}: {type(e).__name__}: {e}")
            errores.append(f"Fila {idx}: no se pudo leer. No se cargó.")
            continue

    try:
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(
            f"[TARIFAS] No se guardó el import CSV '{fuente}' de {current_user.email}: "
            f"{type(e).__name__}: {e}"
        )
        eps_aviso = (
            next(iter(eps_del_archivo)) if len(eps_del_archivo) == 1 else "las EPS de este archivo"
        )
        raise HTTPException(500, _aviso_no_se_guardo(eps_aviso))

    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="IMPORTAR_TARIFAS",
        tabla="tarifas_contratadas",
        detalle=f"archivo={fuente} creadas={creadas} actualizadas={actualizadas} errores={len(errores)}",
    )

    logger.info(
        f"[TARIFAS] Import CSV '{fuente}' por {current_user.email}: "
        f"creadas={creadas} actualizadas={actualizadas} errores={len(errores)}"
    )
    return {
        "archivo": fuente,
        "creadas": creadas,
        "actualizadas": actualizadas,
        "errores": errores[:30],  # primeras 30 filas con error
        "total_errores": len(errores),
    }


@router.post("/import-excel")
async def importar_excel(
    archivo: UploadFile = File(...),
    eps_override: Optional[str] = Query(None, description="Nombre EPS (si Excel no lo trae claro)"),
    reemplazar: bool = Query(
        False,
        description=(
            "Si es true, elimina TODAS las tarifas activas existentes de la "
            "EPS antes de insertar las nuevas. Útil para renovaciones anuales "
            "de contrato o cuando el Excel anterior quedó mal."
        ),
    ),
    contrato_override: Optional[str] = Query(
        None, description="Número del contrato, si el Excel no lo trae (ej. S-13-1-03-1-04958)"
    ),
    vigencia_desde_override: Optional[str] = Query(
        None, description="Desde cuándo rigen estas tarifas (AAAA-MM-DD o DD/MM/AAAA)"
    ),
    vigencia_hasta_override: Optional[str] = Query(
        None, description="Hasta cuándo rigen estas tarifas (AAAA-MM-DD o DD/MM/AAAA)"
    ),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Importa un Excel de tarifas contratadas. Formatos soportados:

    **Famisanar (3 hojas):**
    - Anexo 3 — Servicios CUPS con fórmula SOAT ± % (tipo_tarifa=SOAT_PORCENTAJE)
    - Anexo 3.1 — Medicamentos, valor fijo
    - Anexo 3.2 — Suministros, valor fijo, con IVA opcional

    **FOMAG (5 hojas, Acta No. 012 FIDUPREVISORA):**
    - ANEXO TARIFARIO + ANEXO TARIFARIO AMBULATORIOS — pactadas a valor
      PROPUESTA IPS (SOAT-20% o tarifas propias). modalidad="SOAT -20% FOMAG".
    - EXCLUIDOS + EXCLUIDOS AMBULATORIOS — propuesta IPS por encima del techo
      FOMAG; se cargan con valor=TECHO y modalidad="EXCLUIDO POR TECHO FOMAG"
      para que la IA pueda argumentar con el dato real.
    - PAQUETES — bundles (gastroenterología, columna, IVE, rehabilitación,
      domiciliaria, urología) con codigo_ips=CODIGO institucional + CUPS oficial.
    EPS se detecta automáticamente como "FOMAG" cuando aparece la firma del Acta.

    **Genéricos (Dispensario, Nueva EPS, etc.):** hoja plana con CUPS + valor.

    Auto-detecta EPS, nº de contrato y vigencia desde el encabezado de cada hoja.
    Upsert por (eps + cups + contrato). Si `reemplazar=true`, hace hard-delete
    de las existentes para la EPS y carga las nuevas en un solo guardado: si la
    base no lo acepta, quedan las que había.
    """
    if not archivo.filename.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(400, "Ese archivo no es un Excel: se recibe .xlsx.")
    contenido = await archivo.read()
    if len(contenido) > 20_000_000:
        raise HTTPException(413, "El Excel pesa más de 20 MB. Deje solo las hojas de tarifas.")

    resultado = parsear_excel_tarifas(contenido, archivo.filename or "")
    if not resultado["filas"]:
        hojas_info = ", ".join(resultado.get("hojas_detectadas", [])) or "ninguna"
        # Si el archivo ni siquiera abrió, eso es lo único que hay que decir.
        if resultado["errores"] and not resultado.get("hojas_detectadas"):
            raise HTTPException(400, " ".join(resultado["errores"][:2]))
        err_info = ""
        if resultado["errores"]:
            err_info = f" Además: {'; '.join(resultado['errores'][:2])}"
        raise HTTPException(
            400,
            f"El motor no encontró tarifas en el Excel. Hojas que reconoció: {hojas_info}. "
            "Verifique que las columnas incluyan el CUPS y una de valor "
            f"(PRECIO DE REFERENCIA, TARIFA UNITARIA, CODIGO DEL PRESTADOR…).{err_info}",
        )

    eps_val = eps_override or resultado.get("eps") or ""
    eps_val = eps_val.strip()
    if not eps_val:
        raise HTTPException(
            400,
            f"No se pudo saber de qué EPS es este Excel. Escriba el nombre de la EPS en la "
            f"casilla «{_CASILLA_EPS_EXCEL}» y vuelva a importar el archivo.",
        )

    # 13-08-2026. Hay anexos tarifarios que no dicen a qué contrato pertenecen
    # ni desde cuándo rigen: la propuesta 2026 de FAMISANAR, sin ir más lejos,
    # son cinco hojas de códigos y valores y nada más. Cargadas así quedaban
    # sin vigencia, y una tarifa de 2026 sirve entonces para defender una
    # factura de 2024. Por eso el que carga puede escribir el número del
    # contrato y las fechas; lo que venga en el archivo manda sobre esto.
    contrato_val = resultado.get("contrato") or (contrato_override or "").strip() or None
    vig_desde = resultado.get("vigencia_desde") or _parsear_fecha_opcional(
        vigencia_desde_override or ""
    )
    vig_hasta = resultado.get("vigencia_hasta") or _parsear_fecha_opcional(
        vigencia_hasta_override or ""
    )
    if vig_desde and vig_hasta and vig_hasta < vig_desde:
        raise HTTPException(
            400,
            "La vigencia queda al revés: la fecha final es anterior a la inicial.",
        )
    fuente = (archivo.filename or "famisanar.xlsx")[:300]

    # Reemplazar: hard-delete de todas las tarifas de la EPS antes de insertar.
    # Usa la misma comparación case-insensitive que la búsqueda del motor.
    # 24-10-2026. El borrado se guardaba solo, aquí mismo, antes de insertar
    # las nuevas. Si después la base no aceptaba el guardado final, el
    # rollback solo deshacía lo nuevo y la EPS quedaba SIN tarifas pactadas.
    # Ahora borrado e inserción van en el mismo guardado (el de más abajo):
    # o entra el archivo nuevo completo, o queda lo que había.
    eliminadas = 0
    if reemplazar:
        try:
            eliminadas = (
                db.query(TarifaContratadaRecord)
                .filter(TarifaContratadaRecord.eps.ilike(eps_val))
                .delete(synchronize_session=False)
            )
        except Exception as e:
            db.rollback()
            logger.error(
                f"[TARIFAS] No se pudieron borrar las tarifas de eps='{eps_val}' "
                f"para reemplazarlas: {type(e).__name__}: {e}"
            )
            raise HTTPException(500, _aviso_no_se_guardo(eps_val))

    creadas = 0
    actualizadas = 0
    errores: list[str] = list(resultado.get("errores", []))

    for fila in resultado["filas"]:
        try:
            cups_val = (fila.get("codigo_cups") or "").strip()
            if not cups_val:
                continue
            # 09-12-2026 (P-211): el precio de una resolución trae la vigencia de su
            # resolución (el lector la saca del año de su hoja) y manda sobre la del
            # archivo. Cada resolución es su propio renglón: la de 2025 no pisa la de 2022.
            vigencia_propia = fila.get("vigencia_desde") is not None
            existente_q = (
                db.query(TarifaContratadaRecord)
                .filter(TarifaContratadaRecord.eps == eps_val)
                .filter(TarifaContratadaRecord.codigo_cups == cups_val)
                .filter(TarifaContratadaRecord.contrato_numero == (contrato_val or None))
            )
            if vigencia_propia:
                existente_q = existente_q.filter(
                    TarifaContratadaRecord.vigencia_desde == fila["vigencia_desde"]
                )
            existente = existente_q.first()
            campos = dict(
                eps=eps_val,
                contrato_numero=contrato_val,
                codigo_cups=cups_val,
                codigo_ips=(fila.get("codigo_ips") or None),
                descripcion=fila.get("descripcion"),
                valor_pactado=float(fila.get("valor_pactado") or 0.0),
                modalidad=fila.get("modalidad"),
                tipo_tarifa=fila.get("tipo_tarifa") or "VALOR_FIJO",
                factor_ajuste=float(fila.get("factor_ajuste") or 0.0),
                fuente_archivo=fuente,
                vigencia_desde=fila["vigencia_desde"] if vigencia_propia else vig_desde,
                vigencia_hasta=fila.get("vigencia_hasta") if vigencia_propia else vig_hasta,
                creado_por=current_user.email,
                activa=1,
            )
            if existente:
                for k, v in campos.items():
                    setattr(existente, k, v)
                actualizadas += 1
            else:
                db.add(TarifaContratadaRecord(**campos))
                creadas += 1
        except Exception as e:
            logger.warning(
                f"[TARIFAS] Excel '{fuente}', CUPS {fila.get('codigo_cups')}: "
                f"{type(e).__name__}: {e}"
            )
            errores.append(f"CUPS {fila.get('codigo_cups')}: no se pudo leer. No se cargó.")
            continue

    try:
        db.commit()
    except Exception as e:
        # El rollback deshace también el borrado de «Reemplazar»: las
        # tarifas que ya había siguen ahí.
        db.rollback()
        logger.error(
            f"[TARIFAS] No se guardó el import Excel '{fuente}' eps={eps_val} "
            f"de {current_user.email} (reemplazar={reemplazar}): {type(e).__name__}: {e}"
        )
        raise HTTPException(500, _aviso_no_se_guardo(eps_val))

    # Se avisa del borrado solo cuando de verdad quedó guardado.
    if reemplazar:
        logger.warning(
            f"[TARIFAS] Reemplazar=true · eliminadas {eliminadas} tarifas "
            f"de eps='{eps_val}' por {current_user.email}"
        )

    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="IMPORTAR_TARIFAS_EXCEL",
        tabla="tarifas_contratadas",
        detalle=(
            f"archivo={fuente} eps={eps_val} contrato={contrato_val} "
            f"hojas={','.join(resultado.get('hojas_detectadas', []))} "
            f"reemplazar={reemplazar} eliminadas={eliminadas} "
            f"creadas={creadas} actualizadas={actualizadas} errores={len(errores)}"
        ),
    )

    logger.info(
        f"[TARIFAS] Import Excel '{fuente}' eps={eps_val} por {current_user.email}: "
        f"reemplazar={reemplazar} eliminadas={eliminadas} hojas={resultado.get('hojas_detectadas')} "
        f"creadas={creadas} actualizadas={actualizadas} errores={len(errores)}"
    )
    return {
        "archivo": fuente,
        "eps_detectada": resultado.get("eps"),
        "eps_usada": eps_val,
        "contrato": contrato_val,
        "vigencia_desde": vig_desde.isoformat() if vig_desde else None,
        "vigencia_hasta": vig_hasta.isoformat() if vig_hasta else None,
        "hojas_detectadas": resultado.get("hojas_detectadas", []),
        "total_filas_leidas": len(resultado["filas"]),
        "reemplazar": reemplazar,
        "eliminadas": eliminadas,
        "creadas": creadas,
        "actualizadas": actualizadas,
        "errores": errores[:30],
        "total_errores": len(errores),
    }


@router.delete("/{tarifa_id}")
def eliminar_tarifa(
    tarifa_id: int,
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Archiva la tarifa: deja de usarse (activa=0), pero no se borra."""
    r = db.query(TarifaContratadaRecord).filter(TarifaContratadaRecord.id == tarifa_id).first()
    if not r:
        raise HTTPException(404, "Esa tarifa ya no existe.")
    r.activa = 0
    db.commit()
    AuditRepository(db).registrar(
        usuario_email=current_user.email,
        usuario_rol=current_user.rol,
        accion="ELIMINAR_TARIFA",
        tabla="tarifas_contratadas",
        registro_id=tarifa_id,
        detalle=f"eps={r.eps} cups={r.codigo_cups} valor={r.valor_pactado}",
    )
    return {"message": "Tarifa archivada", "id": tarifa_id}


@router.get("/cobertura-eps")
def cobertura_eps(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """R168 P1: cobertura del catálogo de tarifas por EPS.

    Diferente a /tarifas/stats (totales globales): aquí cuenta
    cuántas tarifas hay cargadas por cada EPS, ordenadas DESC.

    Útil para detectar:
      - EPS con catálogo robusto (>500 entradas)
      - EPS con catálogo magro
      - EPS sin tarifas cargadas (pero con contrato)

    Devuelve por EPS:
      - eps
      - tarifas_count
      - contratos_distintos (DISTINCT contrato_numero)
    """
    from app.models.db import TarifaContratadaRecord

    tarifas = db.query(TarifaContratadaRecord).all()

    por_eps: dict[str, dict] = {}
    for t in tarifas:
        eps = (t.eps or "").strip()
        if not eps:
            continue
        if eps not in por_eps:
            por_eps[eps] = {"count": 0, "contratos": set()}
        por_eps[eps]["count"] += 1
        if t.contrato_numero:
            por_eps[eps]["contratos"].add(t.contrato_numero)

    items = []
    for eps, b in por_eps.items():
        items.append(
            {
                "eps": eps,
                "tarifas_count": b["count"],
                "contratos_distintos": len(b["contratos"]),
            }
        )
    items.sort(key=lambda x: x["tarifas_count"], reverse=True)

    return {
        "total_eps_con_tarifas": len(items),
        "total_tarifas_cargadas": len(tarifas),
        "items": items,
    }


@router.get("/stats", response_model=TarifasStatsOut)
def stats_tarifas(
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Resumen: total activas, por EPS."""
    from sqlalchemy import func as _func

    total = db.query(TarifaContratadaRecord).filter(TarifaContratadaRecord.activa == 1).count()
    por_eps = (
        db.query(TarifaContratadaRecord.eps, _func.count(TarifaContratadaRecord.id).label("n"))
        .filter(TarifaContratadaRecord.activa == 1)
        .group_by(TarifaContratadaRecord.eps)
        .order_by(_func.count(TarifaContratadaRecord.id).desc())
        .all()
    )
    return {
        "total_activas": total,
        "por_eps": [{"eps": e, "cantidad": n} for e, n in por_eps],
    }
