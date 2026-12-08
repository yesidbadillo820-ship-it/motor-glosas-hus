"""Alembic pone la base al día cada vez que el motor arranca.

08-12-2026 (Fase 4.1 de la auditoría, `docs/AUDITORIA_DEL_MOTOR_07122026.md`,
hallazgo 4.5): el esquema de la base se construía a mano en el arranque
(`create_all` y una retahíla de `ALTER TABLE` en `app/arranque/ciclo.py`), y
Alembic tenía una sola migración que nadie corría. Dos bases podían terminar
con esquemas distintos sin que nada lo notara.

Desde hoy el esquema lo lleva Alembic:

- Una base vacía se construye entera con las migraciones
  (`alembic/versions/`), y una prueba compara lo que queda con el modelo
  (`tests/test_models/test_el_esquema_lo_lleva_alembic.py`).
- La base que ya existe (la del PC de cartera) no se reconstruye: después de
  los `ALTER` de siempre, que quedan congelados, se **sella** en la migración
  base (`base_08122026`). Sellar es anotar en la tabla `alembic_version` en
  qué punto está la base: no se toca ninguna tabla ni ningún dato.
- Después se aplican las migraciones que vengan encima de la base. Una
  columna nueva ya no se agrega con un `ALTER` en `ciclo.py`: va en una
  migración (`alembic/README`), y llega sola a la base al arrancar.

Si algo falla aquí, el motor arranca igual (como con los `ALTER` de siempre),
el error queda en el registro del servidor ([ESQUEMA]) y la tarjeta «Estructura
de la base (Alembic)» de la pantalla «Diagnóstico» se pone en rojo
(`estado_para_el_diagnostico`, que lee `app/api/routers/diagnostico.py`).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

# La migración base: la foto del esquema del 08-12-2026. Una base que ya existe y
# no tiene Alembic se sella aquí.
REVISION_BASE = "base_08122026"

# Lo que pasó en el último arranque. Lo lee la tarjeta de «Diagnóstico».
NO_CORRIO = "no corrió"
AL_DIA = "al día"
FALLO = "falló"
ultimo_resultado: dict[str, Any] = {"estado": NO_CORRIO}


def carpeta_alembic() -> Path:
    # La raíz del motor sale de un solo lugar (tests/test_api/test_el_arranque_partido.py).
    from app.arranque.ciclo import _RAIZ_DEL_MOTOR

    return _RAIZ_DEL_MOTOR / "alembic"


def _configuracion(conexion=None):
    from alembic.config import Config

    # Sin alembic.ini: así Alembic no reconfigura los registros del motor
    # (ver alembic/env.py).
    cfg = Config()
    cfg.set_main_option("script_location", str(carpeta_alembic()))
    if conexion is not None:
        cfg.attributes["connection"] = conexion
    return cfg


@lru_cache(maxsize=1)
def revision_mas_nueva() -> str:
    """La última migración. Si hay dos «puntas», dos migraciones salieron de la
    misma: hay que unirlas (`alembic merge`) antes de que el motor las aplique."""
    from alembic.script import ScriptDirectory

    puntas = ScriptDirectory.from_config(_configuracion()).get_heads()
    if len(puntas) != 1:
        raise RuntimeError(
            f"Alembic tiene {len(puntas)} puntas ({', '.join(sorted(puntas))}): dos "
            "migraciones salen de la misma. Se unen con `alembic merge` antes de arrancar."
        )
    return puntas[0]


@lru_cache(maxsize=1)
def revisiones_antes_de_la_base() -> frozenset[str]:
    """Las migraciones anteriores a la base (hoy, solo la de mayo, `ca03329c3e5b`)."""
    from alembic.script import ScriptDirectory

    guion = ScriptDirectory.from_config(_configuracion())
    return frozenset(r.revision for r in guion.iterate_revisions(REVISION_BASE, "base")) - {
        REVISION_BASE
    }


def revision_de_la_base(conexion) -> str | None:
    """En qué migración está la base, o None si nunca la ha tocado Alembic."""
    from alembic.runtime.migration import MigrationContext

    return MigrationContext.configure(conexion).get_current_revision()


def poner_la_base_al_dia(engine) -> dict[str, Any]:
    """Sella la base que todavía no tiene Alembic y aplica las migraciones nuevas.

    Corre después de `create_all` y de los `ALTER` congelados de `ciclo.py`, que
    dejan una base vieja en el punto de la migración base. Devuelve en qué punto
    estaba la base (`antes`), en cuál quedó (`ahora`), si se selló y si se aplicó
    alguna migración. Si algo falla, lanza el error: quien llama decide.
    """
    from alembic import command

    punta = revision_mas_nueva()
    with engine.begin() as conexion:
        antes = revision_de_la_base(conexion)
        if antes == punta:
            return {"antes": antes, "ahora": antes, "sellada": False, "migro": False}
        cfg = _configuracion(conexion)
        # Una base que nunca tuvo Alembic, o que se quedó en una migración anterior a
        # la base (alguien corrió `alembic upgrade` a mano cuando solo existía la de
        # mayo), ya tiene todo lo de la base: lo pusieron create_all y los ALTER de
        # arriba. Se sella en la base. Correrle la base encima intentaría crear otra
        # vez las 65 tablas y fallaría.
        sellada = antes is None or antes in revisiones_antes_de_la_base()
        if sellada:
            command.stamp(cfg, REVISION_BASE)
        command.upgrade(cfg, "head")
        ahora = revision_de_la_base(conexion)
    desde = REVISION_BASE if sellada else antes
    return {"antes": antes, "ahora": ahora, "sellada": sellada, "migro": ahora != desde}


def poner_al_dia_al_arrancar(engine, logger) -> dict[str, Any]:
    """Lo que llama el arranque: pone la base al día, anota el resultado para
    la pantalla «Diagnóstico» y nunca tumba el arranque."""
    global ultimo_resultado
    try:
        resultado = poner_la_base_al_dia(engine)
    except Exception as e:  # el motor arranca igual; queda el aviso
        ultimo_resultado = {"estado": FALLO, "error": f"{type(e).__name__}: {e}"}
        logger.error(
            "[ESQUEMA] Alembic no pudo poner la base al día: %s: %s. El motor arranca "
            "igual, pero lo que dependa de una migración nueva puede fallar. La pantalla "
            "«Diagnóstico» lo muestra en rojo.",
            type(e).__name__,
            e,
        )
        return ultimo_resultado
    ultimo_resultado = {"estado": AL_DIA, **resultado}
    if resultado["sellada"]:
        logger.info(
            "[ESQUEMA] La base no tenía Alembic: quedó sellada en la migración base "
            "(%s), sin tocar ninguna tabla.",
            REVISION_BASE,
        )
    if resultado["migro"]:
        logger.warning(
            "[ESQUEMA] Alembic aplicó migraciones nuevas: la base pasó de %s a %s.",
            REVISION_BASE if resultado["sellada"] else resultado["antes"],
            resultado["ahora"],
        )
    return ultimo_resultado


def estado_para_el_diagnostico(db) -> dict[str, Any]:
    """La tarjeta «Estructura de la base (Alembic)» de la pantalla «Diagnóstico».

    Rojo si Alembic falló al arrancar; verde si la base está en la última
    migración; amarillo si todavía no la tiene (se pone al día sola en el próximo
    arranque) o si no se pudo leer.
    """
    datos: dict[str, Any] = {"ultimo_arranque": ultimo_resultado.get("estado")}
    if ultimo_resultado.get("estado") == FALLO:
        return {
            "estado": "error",
            "mensaje": (
                "Al arrancar, Alembic no pudo poner la base al día "
                f"({ultimo_resultado.get('error', 'sin detalle')}). El motor funciona, pero "
                "lo que dependa de un cambio de estructura nuevo puede fallar. El detalle "
                "está en el registro del servidor ([ESQUEMA])."
            ),
            "data": datos,
        }
    try:
        punta = revision_mas_nueva()
        actual = revision_de_la_base(db.connection())
    except Exception as e:  # una base que no se deja leer no tumba la pantalla
        return {
            "estado": "warning",
            "mensaje": f"No se pudo leer en qué punto está la estructura de la base: {e}",
            "data": datos,
        }
    datos.update({"revision": actual, "la_mas_nueva": punta})
    if actual == punta:
        return {
            "estado": "ok",
            "mensaje": (
                "Al día: la base tiene todos los cambios de estructura del motor "
                f"(última migración: {punta})."
            ),
            "data": datos,
        }
    if actual is None:
        return {
            "estado": "warning",
            "mensaje": (
                "La base todavía no está sellada por Alembic. Se sella sola, sin tocar "
                "ninguna tabla, la próxima vez que arranque el motor."
            ),
            "data": datos,
        }
    return {
        "estado": "warning",
        "mensaje": (
            f"La base está en la migración {actual} y la más nueva es {punta}. Se pone al "
            "día sola la próxima vez que arranque el motor."
        ),
        "data": datos,
    }
