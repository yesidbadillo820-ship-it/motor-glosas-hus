"""El retrato de la glosa antes de tocarla, y la comprobación de que nadie la cambió
mientras corría la IA (hallazgos A1 y A2 de la auditoría del piloto, 17-12-2026).

A1. Si el motor no deja un escrito real (SIN_RESPUESTA) o el análisis falla, la glosa
queda EXACTAMENTE como estaba: todos los campos que el re-análisis puede escribir, no
solo el estado. El re-análisis corre en modo borrador (no guarda nada) y el agente
descarta el borrador con un rollback; el retrato sirve para comprobarlo campo por campo.

A2. Entre que el agente valida la glosa y que guarda el borrador pasan minutos de IA. Si
en ese tiempo una persona escribió a mano, aceptó o radicó, el agente no la pisa: con el
borrador ya fuera de la sesión, toma la fila para escribir (`bloquear_y_comparar`), la
vuelve a leer y la compara con el retrato. Solo si es igual pone el borrador y guarda.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from typing import Any

from app.models.db import GlosaRecord

#: Los campos de `historial` que el re-análisis, el veredicto o una persona pueden cambiar
#: mientras el agente trabaja: el estado y el flujo, el escrito y su calificación, la plata
#: y la decisión de la entidad.
CAMPOS = tuple(
    c
    for c in (
        "estado",
        "workflow_state",
        "nota_workflow",
        "dictamen",
        "dictamen_generado_en",
        "modelo_ia",
        "score",
        "confianza_score",
        "codigo_respuesta",
        "valor_aceptado",
        "valor_objetado",
        "decision_eps",
        "radicado_en",
        "numero_radicado",
        "numero_nota_credito",
        "valor_nota_credito",
        "veredicto_radicar",
        "veredicto_motivos",
        "veredicto_faltan",
        "veredicto_soportes",
        "veredicto_en",
        "veredicto_huella",
        "veredicto_origen",
        "veredicto_sello",
    )
    if c in GlosaRecord.__table__.columns
)


def tomar_retrato(glosa: GlosaRecord) -> dict[str, Any]:
    """Los valores de `CAMPOS` tal como están ahora en la glosa."""
    return {c: getattr(glosa, c, None) for c in CAMPOS}


def poner(glosa: GlosaRecord, valores: dict[str, Any]) -> list[str]:
    """Deja en la glosa los valores dados (un retrato: el de antes, o el borrador del
    re-análisis). Devuelve los campos que cambió. No guarda."""
    cambiados = []
    for campo, valor in valores.items():
        if _igual(getattr(glosa, campo, None), valor):
            continue
        setattr(glosa, campo, valor)
        cambiados.append(campo)
    return cambiados


def comparar(glosa: GlosaRecord, retrato: dict[str, Any]) -> list[str]:
    """Los campos de `CAMPOS` en que la glosa ya no es igual al retrato."""
    return [c for c in CAMPOS if not _igual(getattr(glosa, c, None), retrato.get(c))]


def huella(retrato: dict[str, Any]) -> str:
    """El sha256 del retrato, para comparar sin guardar el escrito (que puede traer
    datos del paciente) en la tabla de trabajos."""
    canonico = json.dumps(
        {c: _canonico(v) for c, v in sorted(retrato.items())},
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


#: Lo que se aprueba (Fase 4): el escrito y lo que lo identifica. Si cualquiera de estos
#: campos cambia, una aprobación ya no sirve, y en las métricas (Fase 5) se sabe si la persona
#: corrigió el borrador del agente antes de aprobarlo.
CAMPOS_DEL_CONTENIDO = (
    "id",
    "factura",
    "codigo_glosa",
    "valor_objetado",
    "dictamen",
    "codigo_respuesta",
    "valor_aceptado",
)


def del_contenido(glosa: Any) -> str:
    """El SHA-256 del contenido que se aprueba, comparado como el retrato (números y vacíos
    iguales aunque vengan escritos distinto)."""
    return huella({c: getattr(glosa, c, None) for c in CAMPOS_DEL_CONTENIDO})


def bloquear_y_comparar(db, glosa: GlosaRecord, retrato: dict[str, Any]) -> list[str]:
    """Los campos que alguien más guardó en la glosa después del retrato, con la fila ya
    tomada para escribir: entre esta comparación y el commit del agente nadie más puede
    guardar en ella.

    Se llama con el borrador ya fuera de la sesión (`db.rollback()`), así lo que se lee es
    lo guardado. El candado es un UPDATE que no cambia nada: en SQLite toma la escritura
    de la base y en Postgres la de la fila, hasta el commit o el rollback de la sesión.
    Si no se puede leer, devuelve `["no_se_pudo_leer"]`: ante la duda, el agente no
    guarda (falla cerrada)."""
    from sqlalchemy import inspect as _inspect

    tabla = GlosaRecord.__table__
    try:
        glosa_id = _inspect(glosa).identity[0]
        tomada = db.execute(tabla.update().where(tabla.c.id == glosa_id).values(id=tabla.c.id))
        if not tomada.rowcount:
            return ["la_glosa_ya_no_existe"]
        db.refresh(glosa)
    except Exception:  # noqa: BLE001 — sin poder comparar no se guarda nada
        return ["no_se_pudo_leer"]
    return comparar(glosa, retrato)


def _comparable(valor: Any) -> Any:
    """El valor como se compara: las fechas sin zona y en texto, los números como
    número, el resto en texto sin espacios de los lados."""
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.replace(tzinfo=None).isoformat(timespec="seconds")
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return round(float(valor), 4)
    texto = str(valor).strip()
    # SQLite devuelve las fechas guardadas como texto «2026-12-17 10:00:00.000000».
    for formato in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(texto[:26], formato).isoformat(timespec="seconds")
        except ValueError:
            continue  # adorno: no es una fecha con ese formato; se prueba el siguiente
    try:
        return round(float(texto), 4)
    except ValueError:
        return texto


def _canonico(valor: Any) -> Any:
    """El valor comparable, con lo vacío (None, «», espacios) como None: un campo en blanco
    y uno sin dato son lo mismo, en la comparación y en la huella."""
    c = _comparable(valor)
    return None if c in (None, "") else c


def _igual(a: Any, b: Any) -> bool:
    return _canonico(a) == _canonico(b)
