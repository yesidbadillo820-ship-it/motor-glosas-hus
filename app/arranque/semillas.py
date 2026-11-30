"""Las semillas del arranque: los contratos que se siembran si faltan, y la huella de
la plantilla que ya trae la norma vigente.

Salió de `app/main.py` el 28-11-2026 (F1), tal cual. `app/main.py` los sigue
entregando: `from app.main import CONTRATOS_DEFAULT` sigue sirviendo.
"""

from app.core.logging_utils import logger
from app.models.db import ContratoRecord

CONTRATOS_DEFAULT = {
    "FAMISANAR EPS": "CONTRATO S-13-1-03-1-04958 (vig. 15/04/2026 — 14/04/2027). TARIFA: SOAT UVB VIGENTE -5% para servicios CUPS (Anexo 3) / VALOR FIJO para medicamentos (Anexo 3.1) y suministros (Anexo 3.2). Catálogo completo cargado en panel Tarifas.",
    "NUEVA EPS": "ACTA DE NEGOCIACIÓN No. 1388 DE 2024 / ACTA 2025. TARIFA: SOAT -20%.",
    "COOSALUD": "68001C00060340-24 / 68001S00060339-24. TARIFA: SOAT -15%.",
    "COMPENSAR": "ACUERDO TARIFARIO ESE HUS — EPS COMPENSAR 2025. TARIFA: SOAT -10%.",
    "POSITIVA": "CONTRATO No. 0525 DE 2017 + OTROSÍ No. 03. TARIFA: SOAT -15%.",
    "PPL": "CONTRATO IPS-001B-2022 — OTROSÍ No. 26. TARIFA: SOAT -15%.",
    "FOMAG": "CONTRATO No. 12076-359-2025 (FIDUPREVISORA – Acta 012). TARIFA: SOAT -20%.",
    "POLICIA NACIONAL": "CONTRATO No. 068-5-200004-26 (SFI 004). TARIFA: UVB – 8%.",
    "SUMIMEDICAL": "TARIFARIO ESE HUS 2025 — SUMIMEDICAL. TARIFA: SOAT -15%.",
    "DISPENSARIO MEDICO": "CONTRATO No. 440-DIGSA/DMBUG-2025. TARIFA: SOAT/SMLV -20%.",
    "SALUD MIA": "CONTRATO CSA2025EVE3A005. TARIFA: SOAT -15%.",
    "AURORA": "CONTRATO GID-ARL-0090 — ARL + VIDA AP (2024). TARIFA: PROPIAS HUS / SOAT -3% SUBSIDIARIA.",
    "OTRA / SIN DEFINIR": "SIN CONTRATO PACTADO. TARIFA: SOAT PLENO.",
}


def _sembrar_contratos_default(db, *, force_reseed: bool = False) -> None:
    """Siembra los contratos default SOLO cuando faltan en la BD.

    La BD es la fuente de verdad: los textos editados por la coordinación
    desde la UI (POST /contratos) NO se sobrescriben en cada arranque.
    Antes este seed hacía `existente.detalles = v` en cada boot (revirtiendo
    las ediciones de las 14 EPS default) y además BORRABA cualquier contrato
    cuyo EPS no estuviera en CONTRATOS_DEFAULT — perdiendo contratos creados
    por el equipo. Auditoría jun-2026, P1 #4.

    FORCE_RESEED_CONTRATOS=1 restaura la re-sincronización masiva
    (sobrescribe textos con el default y elimina los no-default), espejo
    del toggle FORCE_RESEED_USERS para usuarios.
    """
    for k, v in CONTRATOS_DEFAULT.items():
        existente = db.query(ContratoRecord).filter(ContratoRecord.eps == k).first()
        if not existente:
            db.add(ContratoRecord(eps=k, detalles=v))
            logger.info(f"Contrato default sembrado: {k}")
        elif force_reseed and existente.detalles != v:
            logger.warning(f"[FORCE_RESEED_CONTRATOS] {k}: detalles re-sincronizados al default")
            existente.detalles = v

    if force_reseed:
        eps_default = set(CONTRATOS_DEFAULT.keys())
        for contrato in db.query(ContratoRecord).all():
            if contrato.eps not in eps_default:
                logger.warning(
                    f"[FORCE_RESEED_CONTRATOS] ELIMINANDO contrato no-default: {contrato.eps}"
                )
                db.delete(contrato)


# Huella de la plantilla ya corregida: la que pone adelante la norma vigente
# (Res. 2284/2023) y deja la 3047/2008 como antecedente. Sirve para saber si
# una plantilla sembrada en la base todavía trae el texto viejo, sin
# reescribir a ciegas las que el auditor ya aprobó.
_MARCAS_NORMA_VIGENTE = (
    "SUSTITUYÓ EL ANEXO",
    "EN REEMPLAZO DEL ANEXO",
    "(RESOLUCIÓN 2284 DE 2023).",
)
