"""El esquema de la base lo lleva Alembic (Fase 4.1 de la auditoría, 08-12-2026).

La auditoría del 07-12-2026 (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, hallazgo 4.5)
encontró que el esquema se construía a mano en el arranque (`create_all` y una
retahíla de `ALTER TABLE` en `app/arranque/ciclo.py`), con una sola migración de
Alembic que reventaba sobre una base vacía. Dos bases podían terminar distintas
sin que nada lo notara. El criterio de la fase: «una migración reproduce la base
desde cero y una prueba compara esquemas». Esta es esa prueba, y lo que cuida es:

  · una base vacía se construye entera con `alembic upgrade head`, y queda igual
    al modelo (`app/models/db.py`): ni una tabla, columna o índice de más o de
    menos. Si alguien cambia el modelo sin escribir su migración, falla aquí y
    dice qué falta;
  · el arranque de verdad deja una base nueva igual al modelo y sellada en la
    última migración;
  · los `ALTER` del arranque quedan congelados: no se agrega ninguno, y ninguno
    agrega una columna que el modelo no tiene;
  · una migración nueva aguanta una base que ya tiene sus cambios (la crea el
    arranque con `create_all` antes de que Alembic llegue);
  · la migración base no se deshace (borraría las 65 tablas);
  · Alembic desde la consola usa la base del motor, no un `glosas.db` suelto en
    la carpeta desde la que se corre (el error de las dos bases del 20-08-2026);
  · si Alembic falla al arrancar, el motor arranca igual y coordinación lo ve en
    «Alertas críticas».

Todo corre sobre bases temporales propias: nunca sobre la base de las pruebas ni
la del motor.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import warnings
from pathlib import Path

import pytest
from fastapi import FastAPI
from sqlalchemy import Column, MetaData, Table, create_engine, event, inspect
from sqlalchemy.orm import sessionmaker

RAIZ = Path(__file__).resolve().parents[2]
CONGELADOS = RAIZ / "tests" / "golden" / "alter_del_arranque.json"


# ── ayudas ────────────────────────────────────────────────────────────────────


def _motor(tmp_path: Path, nombre: str = "base.db"):
    return create_engine(f"sqlite:///{(tmp_path / nombre).as_posix()}")


def _modelo():
    from app.database import Base
    import app.models.db  # noqa: F401 — registra las tablas

    return Base.metadata


def _config(conexion):
    from app.arranque.esquema_alembic import _configuracion

    return _configuracion(conexion)


def _diferencias(conexion) -> list:
    """Lo que Alembic ve distinto entre la base y el modelo (vacío = iguales)."""
    from alembic.autogenerate import compare_metadata
    from alembic.runtime.migration import MigrationContext

    contexto = MigrationContext.configure(conexion, opts={"compare_type": True})
    with warnings.catch_warnings():
        # Los dos índices armados sobre una expresión no se pueden leer en SQLite:
        # Alembic avisa que los salta. Los compara, por su texto, la prueba
        # «sentencia por sentencia».
        warnings.filterwarnings("ignore", message=".*expression-based index.*")
        return compare_metadata(contexto, _modelo())


def _legible(diferencias: list) -> str:
    renglones = []
    for d in diferencias:
        cambios = d if isinstance(d, list) else [d]
        for c in cambios:
            accion = c[0]
            resto = ", ".join(
                getattr(x, "name", None) or str(x) for x in c[1:] if x is not None and x != ""
            )
            renglones.append(f"  · {accion}: {resto}")
    return "\n".join(renglones)


def _revisiones(conexion) -> tuple[str | None, str]:
    from app.arranque.esquema_alembic import revision_de_la_base, revision_mas_nueva

    return revision_de_la_base(conexion), revision_mas_nueva()


class _Alto(Exception):
    """Detiene el arranque justo después del esquema (no siembra ni programa nada)."""


def _arrancar_hasta_el_esquema(monkeypatch, motor, *, dejar_alembic: bool) -> dict:
    """Corre el arranque de verdad (`app/arranque/ciclo.py`) sobre `motor` y lo
    detiene donde Alembic pone la base al día. Con `dejar_alembic`, Alembic corre
    antes de detenerse; sin él, la base queda como la dejaron los ALTER."""
    from app.arranque import ciclo, esquema_alembic

    monkeypatch.setattr(ciclo, "engine", motor)
    monkeypatch.setattr(
        ciclo, "SessionLocal", sessionmaker(bind=motor, autocommit=False, autoflush=False)
    )
    monkeypatch.setattr(esquema_alembic, "ultimo_resultado", {"estado": esquema_alembic.NO_CORRIO})
    real = esquema_alembic.poner_al_dia_al_arrancar
    visto: dict = {}

    def _alembic_y_alto(engine, logger):
        visto["motor"] = engine
        if dejar_alembic:
            visto["resultado"] = real(engine, logger)
        raise _Alto

    monkeypatch.setattr(esquema_alembic, "poner_al_dia_al_arrancar", _alembic_y_alto)

    async def _correr():
        async with ciclo.lifespan(FastAPI()):
            pass  # pragma: no cover — el arranque se detiene antes

    with pytest.raises(_Alto):
        asyncio.run(_correr())
    return visto


def _base_esqueleto(motor) -> None:
    """Cada tabla del modelo, con solo su llave: así los ALTER del arranque
    agregan todas las columnas que saben agregar."""
    esqueleto = MetaData()
    for tabla in _modelo().sorted_tables:
        llave = [Column(c.name, c.type, primary_key=True) for c in tabla.primary_key.columns]
        Table(tabla.name, esqueleto, *llave)
    esqueleto.create_all(motor)


def _alter_del_arranque(monkeypatch, tmp_path) -> set[tuple[str, str]]:
    """Las columnas (tabla, columna) que los ALTER del arranque saben agregar."""
    motor = _motor(tmp_path, "esqueleto.db")
    _base_esqueleto(motor)
    vistos: set[tuple[str, str]] = set()
    patron = re.compile(r"\s*ALTER\s+TABLE\s+(\w+)\s+ADD\s+COLUMN\s+(\w+)", re.IGNORECASE)

    @event.listens_for(motor, "before_cursor_execute")
    def _anotar(conn, cursor, sentencia, parametros, contexto, varias):
        m = patron.match(sentencia)
        if m:
            vistos.add((m.group(1), m.group(2)))

    _arrancar_hasta_el_esquema(monkeypatch, motor, dejar_alembic=False)
    return vistos


# ── una base vacía, con Alembic ───────────────────────────────────────────────


def test_una_base_vacia_se_construye_entera_y_queda_igual_al_modelo(tmp_path):
    from alembic import command

    motor = _motor(tmp_path)
    with motor.begin() as conexion:
        command.upgrade(_config(conexion), "head")
    with motor.connect() as conexion:
        diferencias = _diferencias(conexion)
        tablas = set(inspect(conexion).get_table_names()) - {"alembic_version"}
        antes, punta = _revisiones(conexion)
    assert not diferencias, (
        "La base que construyen las migraciones no es igual al modelo. Si se cambió "
        "app/models/db.py, falta la migración (ver alembic/README):\n" + _legible(diferencias)
    )
    assert tablas == set(_modelo().tables)
    assert antes == punta


_RESTRICCION = re.compile(r"^(FOREIGN KEY|PRIMARY KEY|UNIQUE|CHECK|CONSTRAINT)\b", re.IGNORECASE)


def _por_comas_de_afuera(texto: str) -> list[str]:
    partes, nivel, actual = [], 0, ""
    for letra in texto:
        nivel += (letra == "(") - (letra == ")")
        if letra == "," and nivel == 0:
            partes.append(actual.strip())
            actual = ""
        else:
            actual += letra
    return partes + [actual.strip()]


def _sentencias(motor) -> dict[tuple[str, str], str]:
    """Cada tabla e índice de la base, con la sentencia que lo creó. En las
    tablas, las columnas van en su orden y las restricciones se ordenan (Alembic
    escribe las llaves foráneas en otro orden que create_all, y es lo mismo)."""
    from sqlalchemy import text

    salida = {}
    with motor.connect() as conexion:
        filas = conexion.execute(
            text(
                "SELECT type, name, sql FROM sqlite_master "
                "WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' AND name != 'alembic_version'"
            )
        )
        for tipo, nombre, sql in filas:
            sql = re.sub(r"\s+", " ", sql).strip()
            if tipo == "table":
                cabeza, cuerpo = sql.split("(", 1)
                partes = _por_comas_de_afuera(cuerpo.rsplit(")", 1)[0])
                columnas = [p for p in partes if not _RESTRICCION.match(p)]
                restricciones = sorted(p for p in partes if _RESTRICCION.match(p))
                sql = cabeza.strip() + " (" + ", ".join(columnas + restricciones) + ")"
            salida[(tipo, nombre)] = sql
    return salida


def test_la_base_de_alembic_es_igual_a_la_de_create_all_sentencia_por_sentencia(tmp_path):
    """La comparación de Alembic no ve los índices armados sobre una expresión (en
    SQLite no los puede leer). Esta mira el texto de cada tabla y cada índice: la
    base de las migraciones tiene que salir igual a la que arma create_all con el
    modelo, sin una tabla, columna, tipo, valor por defecto ni índice distinto."""
    from alembic import command

    con_alembic = _motor(tmp_path, "con_alembic.db")
    with con_alembic.begin() as conexion:
        command.upgrade(_config(conexion), "head")
    con_el_modelo = _motor(tmp_path, "con_el_modelo.db")
    _modelo().create_all(con_el_modelo)

    a, b = _sentencias(con_alembic), _sentencias(con_el_modelo)
    faltan = sorted(f"{t} {n}" for t, n in set(b) - set(a))
    sobran = sorted(f"{t} {n}" for t, n in set(a) - set(b))
    distintas = sorted(f"{t} {n}" for (t, n) in set(a) & set(b) if a[(t, n)] != b[(t, n)])
    assert not faltan, "Las migraciones no crean: " + ", ".join(faltan)
    assert not sobran, "Las migraciones crean de más: " + ", ".join(sobran)
    assert not distintas, "Quedan distintas del modelo: " + ", ".join(distintas)
    assert len(a) > 300  # 65 tablas y 271 índices el 08-12-2026


def test_hay_una_sola_punta_de_migraciones():
    """Dos migraciones que salen de la misma dejan dos puntas, y el arranque no
    sabría cuál aplicar: se unen con `alembic merge`."""
    from app.arranque.esquema_alembic import REVISION_BASE, revision_mas_nueva

    revision_mas_nueva.cache_clear()
    assert revision_mas_nueva()  # lanza si hay dos puntas
    from alembic.script import ScriptDirectory

    guion = ScriptDirectory.from_config(_config(None))
    assert REVISION_BASE in {r.revision for r in guion.walk_revisions()}


# ── el arranque de verdad ─────────────────────────────────────────────────────


def test_el_arranque_deja_una_base_nueva_igual_al_modelo_y_sellada(monkeypatch, tmp_path):
    motor = _motor(tmp_path)
    visto = _arrancar_hasta_el_esquema(monkeypatch, motor, dejar_alembic=True)
    assert visto["motor"] is motor
    from app.arranque.esquema_alembic import AL_DIA, REVISION_BASE

    resultado = visto["resultado"]
    assert resultado["estado"] == AL_DIA, resultado
    assert resultado["sellada"] is True and resultado["antes"] is None
    with motor.connect() as conexion:
        diferencias = _diferencias(conexion)
        antes, punta = _revisiones(conexion)
    assert not diferencias, (
        "El arranque deja una base nueva distinta del modelo (¿un ALTER que agrega una "
        "columna que el modelo no tiene?):\n" + _legible(diferencias)
    )
    assert antes == punta
    if punta == REVISION_BASE:
        assert resultado["migro"] is False


def test_los_alter_del_arranque_estan_congelados(monkeypatch, tmp_path):
    vistos = _alter_del_arranque(monkeypatch, tmp_path)
    congelados = {tuple(x.split(".", 1)) for x in json.loads(CONGELADOS.read_text("utf-8"))}
    nuevos = sorted(f"{t}.{c}" for t, c in vistos - congelados)
    assert not nuevos, (
        "El arranque (app/arranque/ciclo.py) tiene ALTER nuevos: "
        + ", ".join(nuevos)
        + ". Desde el 08-12-2026 un cambio de esquema va en una migración de "
        "alembic/versions/ (ver alembic/README), no en el arranque."
    )
    quitados = sorted(f"{t}.{c}" for t, c in congelados - vistos)
    assert not quitados, (
        "Ya no están en el arranque: " + ", ".join(quitados) + ". Si se quitaron a "
        "propósito, se borran también de tests/golden/alter_del_arranque.json."
    )


def test_ningun_alter_del_arranque_agrega_una_columna_que_el_modelo_no_tiene(monkeypatch, tmp_path):
    """Así se colaron `usuarios.workload` y `usuarios.nota_workflow`: el modelo las
    quitó, la migración de mayo las borra, y el arranque las volvía a poner."""
    modelo = _modelo()
    vistos = _alter_del_arranque(monkeypatch, tmp_path)
    sobran = sorted(
        f"{t}.{c}" for t, c in vistos if t not in modelo.tables or c not in modelo.tables[t].c
    )
    assert not sobran, "El arranque agrega columnas que el modelo no tiene: " + ", ".join(sobran)


# ── las migraciones nuevas ────────────────────────────────────────────────────


def test_una_migracion_nueva_aguanta_una_base_que_ya_tiene_sus_cambios(tmp_path):
    """El arranque corre `create_all` antes que Alembic: una tabla o columna nueva
    del modelo ya puede estar en la base cuando llega su migración. Toda migración
    encima de la base tiene que mirar antes de crear (ver alembic/README)."""
    from alembic import command

    from app.arranque.esquema_alembic import REVISION_BASE

    motor = _motor(tmp_path)
    _modelo().create_all(motor)
    with motor.begin() as conexion:
        cfg = _config(conexion)
        command.stamp(cfg, REVISION_BASE)
        command.upgrade(cfg, "head")
    with motor.connect() as conexion:
        diferencias = _diferencias(conexion)
        antes, punta = _revisiones(conexion)
    assert not diferencias, _legible(diferencias)
    assert antes == punta


def test_poner_la_base_al_dia_dos_veces_no_hace_nada_la_segunda(tmp_path):
    from app.arranque.esquema_alembic import poner_la_base_al_dia, revision_mas_nueva

    motor = _motor(tmp_path)
    _modelo().create_all(motor)
    primera = poner_la_base_al_dia(motor)
    segunda = poner_la_base_al_dia(motor)
    assert primera["sellada"] is True
    assert segunda == {
        "antes": revision_mas_nueva(),
        "ahora": revision_mas_nueva(),
        "sellada": False,
        "migro": False,
    }


def test_una_base_que_se_quedo_en_la_migracion_de_mayo_se_sella_sin_recrear(tmp_path):
    """Si alguien corrió `alembic upgrade` a mano cuando solo existía la migración de
    mayo, la base dice estar en ella aunque tenga todas las tablas. Correrle la
    migración base encima intentaría crearlas otra vez y fallaría: se sella."""
    from alembic import command

    from app.arranque.esquema_alembic import (
        poner_la_base_al_dia,
        revision_mas_nueva,
        revisiones_antes_de_la_base,
    )

    assert revisiones_antes_de_la_base() == {"ca03329c3e5b"}
    motor = _motor(tmp_path)
    _modelo().create_all(motor)
    with motor.begin() as conexion:
        command.stamp(_config(conexion), "ca03329c3e5b")
    resultado = poner_la_base_al_dia(motor)
    assert resultado["antes"] == "ca03329c3e5b"
    assert resultado["sellada"] is True
    with motor.connect() as conexion:
        # Sellada en la base y llevada por las migraciones de encima hasta la más nueva
        # (desde el 09-12-2026 hay una: indices_pc_09122026).
        assert _revisiones(conexion)[0] == revision_mas_nueva()
        assert not _diferencias(conexion)


#: Los cuatro índices que la base del PC nunca tuvo (COMPARAR_LA_BASE.cmd, 09-12-2026).
_LOS_QUE_LE_FALTABAN_AL_PC = (
    "ix_glosas_adres_cuenta_valor",
    "ix_glosas_adres_glosa_total",
    "ix_glosas_adres_requiere_asignacion",
    "ix_mesa_conciliacion_lineas_glosa_id",
)


def _indices(conexion) -> set[str]:
    from sqlalchemy import text

    return {
        f[0] for f in conexion.execute(text("SELECT name FROM sqlite_master WHERE type='index'"))
    }


def test_la_base_del_pc_recibe_al_arrancar_los_indices_que_nunca_tuvo(monkeypatch, tmp_path):
    """09-12-2026, en el PC: COMPARAR_LA_BASE.cmd dio «FALTAN» cuatro índices del
    modelo. create_all no le agrega un índice a una tabla que ya existe, ningún ALTER
    los creaba, y el sello en base_08122026 los daba por hechos: después del sello
    habrían seguido faltando. La migración indices_pc_09122026 los crea. Aquí corre
    el arranque de verdad sobre una base como la del PC (con todo, menos esos cuatro
    y sin Alembic), y se mira con la misma herramienta que se corre allá."""
    import importlib.util
    import sys

    from sqlalchemy import text

    motor = _motor(tmp_path)
    _modelo().create_all(motor)
    with motor.begin() as conexion:
        for nombre in _LOS_QUE_LE_FALTABAN_AL_PC:
            conexion.execute(text(f"DROP INDEX {nombre}"))
    with motor.connect() as conexion:
        assert not set(_LOS_QUE_LE_FALTABAN_AL_PC) & _indices(conexion)
        assert _revisiones(conexion)[0] is None

    visto = _arrancar_hasta_el_esquema(monkeypatch, motor, dejar_alembic=True)

    resultado = visto["resultado"]
    assert resultado["sellada"] is True and resultado["antes"] is None, resultado
    assert resultado["migro"] is True, resultado
    with motor.connect() as conexion:
        assert set(_LOS_QUE_LE_FALTABAN_AL_PC) <= _indices(conexion)
        diferencias = _diferencias(conexion)
        antes, punta = _revisiones(conexion)
    assert not diferencias, _legible(diferencias)
    assert antes == punta

    ruta = RAIZ / "tools" / "comparar_la_base_con_el_modelo.py"
    spec = importlib.util.spec_from_file_location("comparar_la_base_con_el_modelo", ruta)
    herramienta = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = herramienta
    spec.loader.exec_module(herramienta)
    assert herramienta.comparar(motor)["faltan"] == []


def test_los_indices_del_pc_no_se_duplican_en_una_base_que_ya_los_tiene(tmp_path):
    """En una base nueva los cuatro ya los creó base_08122026: la migración no hace
    nada, y bajar de ella no los quita (son parte de la base)."""
    from alembic import command

    from app.arranque.esquema_alembic import REVISION_BASE

    motor = _motor(tmp_path)
    with motor.begin() as conexion:
        command.upgrade(_config(conexion), "head")
    with motor.connect() as conexion:
        assert set(_LOS_QUE_LE_FALTABAN_AL_PC) <= _indices(conexion)
        assert not _diferencias(conexion)
    with motor.begin() as conexion:
        command.downgrade(_config(conexion), REVISION_BASE)
    with motor.connect() as conexion:
        assert set(_LOS_QUE_LE_FALTABAN_AL_PC) <= _indices(conexion)
        assert _revisiones(conexion)[0] == REVISION_BASE
        assert not _diferencias(conexion)


def test_la_migracion_base_no_se_deshace(tmp_path):
    from alembic import command

    motor = _motor(tmp_path)
    with motor.begin() as conexion:
        command.upgrade(_config(conexion), "head")
    with pytest.raises(RuntimeError, match="no se deshace"):
        with motor.begin() as conexion:
            command.downgrade(_config(conexion), "ca03329c3e5b")
    with motor.connect() as conexion:
        assert set(_modelo().tables) <= set(inspect(conexion).get_table_names())


def test_la_migracion_de_mayo_ya_no_revienta_en_una_base_vacia(tmp_path):
    from alembic import command

    motor = _motor(tmp_path)
    with motor.begin() as conexion:
        command.upgrade(_config(conexion), "ca03329c3e5b")
    with motor.connect() as conexion:
        assert _revisiones(conexion)[0] == "ca03329c3e5b"


# ── Alembic desde la consola ──────────────────────────────────────────────────


def test_desde_la_consola_alembic_usa_la_base_del_motor(monkeypatch, tmp_path):
    """Con `alembic.ini` (la consola) la base es la de `app/database.py`: ni el
    `sqlite:///./glosas.db` de antes ni otra relativa a la carpeta desde la que se
    corre el comando. Y la sección de registros de alembic.ini solo se lee ahí."""
    import logging.config

    from alembic import command
    from alembic.config import Config

    import app.database

    motor = _motor(tmp_path, "la_del_motor.db")
    monkeypatch.setattr(app.database, "engine", motor)
    leidos: list = []
    monkeypatch.setattr(logging.config, "fileConfig", lambda *a, **k: leidos.append(a))
    carpeta = tmp_path / "otra_carpeta"
    carpeta.mkdir()
    monkeypatch.chdir(carpeta)

    command.upgrade(Config(str(RAIZ / "alembic.ini")), "head")

    assert list(carpeta.iterdir()) == []  # ningún glosas.db suelto
    with motor.connect() as conexion:
        assert set(_modelo().tables) <= set(inspect(conexion).get_table_names())
    assert leidos, "desde la consola sí se configuran los registros con alembic.ini"
    assert not Config(str(RAIZ / "alembic.ini")).get_main_option("sqlalchemy.url")


def test_desde_el_arranque_alembic_no_toca_los_registros_del_motor(tmp_path):
    """`fileConfig` apaga los registros que ya existen: desde el arranque no se llama."""
    from app.arranque.esquema_alembic import poner_la_base_al_dia

    registro = logging.getLogger("motor_glosas")
    motor = _motor(tmp_path)
    _modelo().create_all(motor)
    poner_la_base_al_dia(motor)
    assert registro.disabled is False


# ── si falla ──────────────────────────────────────────────────────────────────


def _sesion(motor):
    return sessionmaker(bind=motor)()


def test_si_alembic_falla_el_motor_arranca_igual_y_diagnostico_lo_muestra_en_rojo(
    monkeypatch, tmp_path, caplog
):
    from app.arranque import esquema_alembic

    def _revienta(_engine):
        raise RuntimeError("la base está bloqueada")

    monkeypatch.setattr(esquema_alembic, "ultimo_resultado", {"estado": esquema_alembic.NO_CORRIO})
    monkeypatch.setattr(esquema_alembic, "poner_la_base_al_dia", _revienta)
    with caplog.at_level(logging.ERROR, logger="prueba"):
        resultado = esquema_alembic.poner_al_dia_al_arrancar(object(), logging.getLogger("prueba"))
    assert resultado["estado"] == esquema_alembic.FALLO
    assert "la base está bloqueada" in resultado["error"]
    assert "[ESQUEMA]" in caplog.text and "la base está bloqueada" in caplog.text

    motor = _motor(tmp_path)
    _modelo().create_all(motor)
    tarjeta = esquema_alembic.estado_para_el_diagnostico(_sesion(motor))
    assert tarjeta["estado"] == "error"
    assert "la base está bloqueada" in tarjeta["mensaje"]
    assert "[ESQUEMA]" in tarjeta["mensaje"]


def test_con_la_base_al_dia_la_tarjeta_sale_en_verde(monkeypatch, tmp_path):
    from app.arranque import esquema_alembic

    monkeypatch.setattr(esquema_alembic, "ultimo_resultado", {"estado": esquema_alembic.NO_CORRIO})
    motor = _motor(tmp_path)
    _modelo().create_all(motor)
    resultado = esquema_alembic.poner_al_dia_al_arrancar(motor, logging.getLogger("prueba"))
    assert resultado["estado"] == esquema_alembic.AL_DIA
    tarjeta = esquema_alembic.estado_para_el_diagnostico(_sesion(motor))
    assert tarjeta["estado"] == "ok", tarjeta
    assert tarjeta["mensaje"].startswith("Al día:")
    assert tarjeta["data"]["revision"] == esquema_alembic.revision_mas_nueva()


def test_una_base_sin_sellar_sale_en_amarillo_y_dice_que_se_sella_sola(monkeypatch, tmp_path):
    from app.arranque import esquema_alembic

    monkeypatch.setattr(esquema_alembic, "ultimo_resultado", {"estado": esquema_alembic.NO_CORRIO})
    motor = _motor(tmp_path)
    _modelo().create_all(motor)
    tarjeta = esquema_alembic.estado_para_el_diagnostico(_sesion(motor))
    assert tarjeta["estado"] == "warning"
    assert "se sella sola" in tarjeta["mensaje"].lower()


def test_una_base_que_no_se_deja_leer_no_tumba_la_pantalla(monkeypatch):
    from app.arranque import esquema_alembic

    class _SinBase:
        def connection(self):
            raise RuntimeError("sin base")

    monkeypatch.setattr(esquema_alembic, "ultimo_resultado", {"estado": esquema_alembic.NO_CORRIO})
    tarjeta = esquema_alembic.estado_para_el_diagnostico(_SinBase())
    assert tarjeta["estado"] == "warning"
    assert "sin base" in tarjeta["mensaje"]


def test_la_pantalla_diagnostico_trae_la_tarjeta_con_su_nombre(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from app.api.deps import get_admin
    from app.api.routers import diagnostico
    from app.arranque import esquema_alembic
    from app.database import get_db
    from app.models.db import UsuarioRecord
    from app.services import soportes_autodiscovery_service as svc

    class _Indice:
        def stats(self):
            return {"facturas_indexadas": 0, "archivos_indexados": 0, "construyendo": False}

    monkeypatch.setattr(svc, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(esquema_alembic, "ultimo_resultado", {"estado": esquema_alembic.NO_CORRIO})
    diagnostico._PING_CACHE.clear()
    motor = _motor(tmp_path)
    _modelo().create_all(motor)
    esquema_alembic.poner_la_base_al_dia(motor)
    sesion = _sesion(motor)

    app = FastAPI()
    app.include_router(diagnostico.router)
    app.dependency_overrides[get_admin] = lambda: UsuarioRecord(
        id=1, email="a@ejemplo.test", nombre="Admin", rol="SUPER_ADMIN", activo=1
    )
    app.dependency_overrides[get_db] = lambda: sesion
    with TestClient(app) as c:
        r = c.get("/admin/diagnostico")
    sesion.close()
    assert r.status_code == 200, r.text
    tarjeta = r.json()["secciones"]["esquema_de_la_base"]
    assert tarjeta["estado"] == "ok", tarjeta
    pagina = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
    assert "'esquema_de_la_base': 'Estructura de la base (Alembic)'," in pagina
