"""Compara la base del motor con el modelo, sin tocarla (Fase 4.1, 08-12-2026).

Desde el 08-12-2026 la estructura de la base la lleva Alembic (`alembic/README`).
Al arrancar, el motor sella la base del PC en la migración base (`base_08122026`):
anota que ya tiene todo lo del modelo de ese día. Esta herramienta comprueba esa
afirmación con la base real, tabla por tabla, columna por columna e índice por
índice, para que no se crea a ciegas.

La base se abre en SOLO LECTURA: no escribe, no sella, no migra.

Dice:
  · dónde está la base, si Alembic ya la selló y en qué migración;
  · lo que FALTA en la base y el modelo tiene (eso sí importa: una pantalla que
    lo use revienta con «no such column»);
  · lo que SOBRA en la base y el modelo no tiene (columnas viejas: no estorban);
  · los tipos distintos (en SQLite no impiden nada; se anotan para saberlo).

Termina con 0 si no falta nada, 1 si falta algo y 2 si no pudo leer la base.

Uso (en el PC, sesión normal, sin administrador):
    .\\tools\\COMPARAR_LA_BASE.cmd
    .\\tools\\COMPARAR_LA_BASE.cmd --base "D:\\ruta\\otra_copia.db"
"""

from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
for _ruta in (RAIZ, RAIZ / "tools"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

# Los índices armados sobre una expresión: Alembic no los puede leer en SQLite,
# así que se buscan por nombre.
INDICES_DE_EXPRESION = ("ix_historial_factura_norm", "ix_glosa_orden_bandeja")


def motor_de_solo_lectura(url_o_ruta: str):
    """Un motor que no puede escribir: el mismo de las demás herramientas del PC
    (`tools/linea_base_glosas.py`, SQLite con «mode=ro»). Si la base no existe, no
    la crea. Acepta la dirección de la base o la ruta del archivo."""
    import linea_base_glosas as lb

    texto = url_o_ruta.strip()
    url = texto if "://" in texto else f"sqlite:///{Path(texto).resolve().as_posix()}"
    return lb.abrir_en_lectura(url)


def _nombre(objeto: Any) -> str:
    return getattr(objeto, "name", None) or str(objeto)


def comparar(motor) -> dict[str, Any]:
    """Lo que la base tiene distinto del modelo, en tres listas y en claro."""
    from alembic.autogenerate import compare_metadata
    from alembic.runtime.migration import MigrationContext
    from sqlalchemy import inspect

    from app.arranque.esquema_alembic import revision_mas_nueva
    from app.database import Base
    import app.models.db  # noqa: F401 — registra las tablas del modelo

    faltan: list[str] = []
    sobran: list[str] = []
    tipos: list[str] = []
    with motor.connect() as conexion:
        contexto = MigrationContext.configure(conexion, opts={"compare_type": True})
        revision = contexto.get_current_revision()
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message=".*expression-based index.*")
            diferencias = compare_metadata(contexto, Base.metadata)
        for d in diferencias:
            for cambio in d if isinstance(d, list) else [d]:
                accion = cambio[0]
                if accion == "add_table":
                    faltan.append(f"la tabla {cambio[1].name}")
                elif accion == "remove_table":
                    if cambio[1].name != "alembic_version":
                        sobran.append(f"la tabla {cambio[1].name}")
                elif accion == "add_column":
                    faltan.append(f"la columna {cambio[2]}.{cambio[3].name}")
                elif accion == "remove_column":
                    sobran.append(f"la columna {cambio[2]}.{cambio[3].name}")
                elif accion == "add_index":
                    faltan.append(f"el índice {cambio[1].name} ({cambio[1].table.name})")
                elif accion == "remove_index":
                    sobran.append(f"el índice {cambio[1].name} ({cambio[1].table.name})")
                elif accion == "modify_type":
                    tipos.append(
                        f"{cambio[2]}.{cambio[3]}: en la base {cambio[5]}, en el modelo {cambio[6]}"
                    )
                elif accion in ("modify_nullable", "modify_default", "modify_comment"):
                    continue  # en SQLite no se puede leer bien; no cambia lo que se guarda
                else:
                    tipos.append(f"{accion}: " + ", ".join(_nombre(x) for x in cambio[1:] if x))
        if motor.dialect.name == "sqlite":
            from sqlalchemy import text

            presentes = {
                fila[0]
                for fila in conexion.execute(
                    text("SELECT name FROM sqlite_master WHERE type = 'index'")
                )
            }
            for nombre in INDICES_DE_EXPRESION:
                if nombre not in presentes:
                    faltan.append(f"el índice {nombre} (historial)")
        tablas = len(inspect(conexion).get_table_names())
    return {
        "revision": revision,
        "la_mas_nueva": revision_mas_nueva(),
        "tablas_en_la_base": tablas,
        "tablas_en_el_modelo": len(Base.metadata.tables),
        "faltan": sorted(set(faltan)),
        "sobran": sorted(set(sobran)),
        "tipos_distintos": sorted(set(tipos)),
    }


def informe(resultado: dict[str, Any], donde: str) -> str:
    renglones = [
        "COMPARAR LA BASE CON EL MODELO (solo lectura: no se cambió nada)",
        f"Base: {donde}",
        f"Tablas: {resultado['tablas_en_la_base']} en la base, "
        f"{resultado['tablas_en_el_modelo']} en el modelo.",
    ]
    if resultado["revision"] is None:
        renglones.append(
            "Alembic: la base todavía NO está sellada. El motor la sella solo al arrancar "
            "(en base_08122026) y le aplica lo que haya encima, hasta "
            f"{resultado['la_mas_nueva']}."
        )
        # 09-12-2026, en el PC: corrida justo después de «autodeploy_motor_local.cmd YA»,
        # la base salió sin sellar; unos minutos después, sellada. El «YA» sí reinició el
        # motor (8:20, data\autodeploy.log), pero el autodespliegue lo da por arriba apenas
        # ve el proceso, y el motor nuevo todavía estaba arrancando: el sello lo pone el
        # arranque. Si de verdad no se reinició (el «YA» no lo reinicia cuando el código
        # del disco ya estaba al día, la trampa del 16-09-2026, G-09),
        # ACTUALIZAR_PAGINA.cmd le pregunta al motor desde cuándo corre.
        renglones.append(
            "   Si se acaba de actualizar, espere a que la página vuelva a abrir (el motor "
            "tarda en arrancar) y corra esto otra vez. Si sigue igual y el motor ya se "
            "reinició con la versión del 09-12-2026 o una más nueva, mire la tarjeta "
            "«Estructura de la base (Alembic)» de «Diagnóstico». Si no se ha reiniciado (el "
            "«YA» del autodespliegue no lo reinicia cuando el código del disco ya estaba al "
            "día), corra tools\\ACTUALIZAR_PAGINA.cmd: le pregunta al motor desde cuándo "
            "corre y lo reinicia si es más viejo que el código."
        )
    elif resultado["revision"] == resultado["la_mas_nueva"]:
        renglones.append(f"Alembic: sellada y al día ({resultado['revision']}).")
    else:
        renglones.append(
            f"Alembic: la base está en {resultado['revision']} y la más nueva es "
            f"{resultado['la_mas_nueva']}. Se pone al día sola en el próximo arranque."
        )
    renglones.append("")
    if resultado["faltan"]:
        renglones.append(f"FALTAN {len(resultado['faltan'])} (el modelo los tiene y la base no):")
        renglones += [f"  - {x}" for x in resultado["faltan"]]
    else:
        renglones.append("No falta nada: la base tiene todo lo que pide el modelo.")
    if resultado["sobran"]:
        renglones.append("")
        renglones.append(
            f"Sobran {len(resultado['sobran'])} (están en la base y el modelo ya no los usa; "
            "no estorban):"
        )
        renglones += [f"  - {x}" for x in resultado["sobran"]]
    if resultado["tipos_distintos"]:
        renglones.append("")
        renglones.append(
            f"Tipos distintos: {len(resultado['tipos_distintos'])} (en SQLite no impiden "
            "guardar ni leer; se anotan para saberlo):"
        )
        renglones += [f"  - {x}" for x in resultado["tipos_distintos"]]
    renglones.append("")
    renglones.append(
        "VEREDICTO: " + ("FALTAN COSAS EN LA BASE" if resultado["faltan"] else "IGUAL AL MODELO")
    )
    return "\n".join(renglones)


def _url_del_motor() -> str:
    import linea_base_glosas as lb

    return lb.url_de_la_base()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument(
        "--base",
        help="La base a comparar (ruta del archivo o dirección). Sin esto, la del motor.",
    )
    args = parser.parse_args(argv)
    donde = args.base or _url_del_motor()
    try:
        motor = motor_de_solo_lectura(donde)
        resultado = comparar(motor)
    except Exception as e:  # se dice y se sale con 2; no hay nada que deshacer
        print(f"[ERROR] No se pudo leer la base {donde}: {type(e).__name__}: {e}")
        return 2
    print(informe(resultado, donde))
    return 1 if resultado["faltan"] else 0


if __name__ == "__main__":
    sys.exit(main())
