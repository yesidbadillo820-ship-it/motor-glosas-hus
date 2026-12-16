"""medir_bandeja.py — Lo que tarda la bandeja de glosas, medido (bloque 4, encargo del 23-11).

Para qué: tener números de verdad, no corazonadas, de lo que tarda la bandeja. Mide el
resumen (las cifras de las pestañas y de Inicio) y la lista, y cuánto ayuda el índice
`ix_glosa_orden_bandeja` (T4.2). El 23-11 se midió en la nube con 8.000 glosas
inventadas. Ese mismo día Yesid autorizó medir la base real, siempre sobre una COPIA
(P-246: «tienes luz verde para empezar y analisar y corregir todo»).

Se corre desde la raíz del repositorio. En el PC de cartera, en sesión normal y sin
administrador:

    cd C:\\motor-glosas\\repo
    py tools\\medir_bandeja.py --copiar-de "C:\\motor-glosas\\repo\\data\\motorglosas.db" ^
        --carpeta "D:\\USUARIO CARTERA\\Documents\\medicion_bandeja"

Hay tres maneras:
- `--copiar-de RUTA` hace la COPIA él mismo, con la copia de seguridad de SQLite. Abre la
  base viva solo para leer: no la bloquea ni le cambia nada. Mide la copia y al final la
  borra, porque tiene datos de pacientes. Con `--dejar-copia` la deja.
- `--base RUTA` mide una copia que ya existe. No acepta la base que usa el motor.
- `--glosas N` arma una base nueva con N glosas inventadas, siempre las mismas.

Lo que NO hace:
- no escribe en la base viva;
- no muestra nombres, documentos ni valores de pacientes: solo tiempos, cuántas glosas
  hay y el plan de la consulta;
- no deja nada dentro del repositorio: la carpeta tiene que estar por fuera.

Lo que entrega, en pantalla y en `medicion_bandeja_<AAAAMMDD_HHMMSS>.json`:
- cada consulta, pedida al motor una vez en frío y N veces más, con la mediana;
- desde el 15-12-2026 (4.2 de la auditoría de Yesid: «filas, tiempos de bandeja,
  dashboard y búsqueda»), también el tablero de Inicio, el tablero en vivo, el historial
  y la búsqueda sobre todas las glosas, y cuántas filas tiene cada tabla (solo el
  número). Con esos números se aplica la regla de SQLite o PostgreSQL (G-75): más de
  2 segundos en la bandeja, el tablero o la búsqueda, o «database is locked», y se pasa;
- la consulta de la lista sola, 50 veces sin el índice y 50 con él, con su EXPLAIN. El
  índice se quita y se vuelve a poner solo en la copia.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import platform
import random
import sqlite3
import statistics
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.request import pathname2url

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

ENTIDADES = [
    "COOSALUD",
    "SANITAS",
    "NUEVA EPS",
    "FAMISANAR",
    "DISPENSARIO MEDICO",
    "ADRES",
    "MUTUAL SER",
    "SALUD TOTAL",
    "COMPENSAR",
    "FOMAG",
    "POSITIVA",
    "LA PREVISORA",
]
CODIGOS = ["TA0201", "TA0801", "SO0101", "FA0101", "CL0201", "AU0101", "CO0401", "SO3401"]
GESTORES = [f"gestor{i}@medicion.local" for i in range(1, 7)]
COORD = "coordinador@medicion.local"

CONSULTAS = {
    "resumen": "/bandeja-glosas/resumen?alcance=todas",
    "lista, página 1": "/bandeja-glosas?alcance=todas&vista=abiertas&pagina=1&por_pagina=30",
    "lista con q=HUS": "/bandeja-glosas?alcance=todas&vista=abiertas&pagina=1&por_pagina=30&q=HUS",
    "lista, página 20": "/bandeja-glosas?alcance=todas&vista=abiertas&pagina=20&por_pagina=30",
}
# 15-12-2026 (4.2 de la auditoría de Yesid: «medir con datos reales: filas, tiempos de
# bandeja, dashboard y búsqueda»). Lo que más se abre fuera de la bandeja: el tablero de
# Inicio (página nueva), el tablero en vivo y el historial (página vieja), y la búsqueda
# de la bandeja sobre todas las glosas, también las cerradas. Si una contesta con error,
# se anota y se sigue: la medición de las demás no se pierde.
TABLERO_Y_BUSQUEDA = {
    "Inicio: cifras del mes": "/inicio/cifras-del-mes",
    "tablero en vivo": "/dashboard-ejecutivo/vivo",
    "historial, 200 glosas": "/glosas/historial?limit=200",
    "búsqueda en todas, q=HUS": "/bandeja-glosas?alcance=todas&vista=todas&pagina=1&por_pagina=30&q=HUS",
}
LISTAS_SOLAS = {
    "abiertas, página 1": dict(vista="abiertas", pagina=1),
    "abiertas, página 20": dict(vista="abiertas", pagina=20),
    "todas, página 1": dict(vista="todas", pagina=1),
    "todas, página 100": dict(vista="todas", pagina=100),
}


def _ruta_de_url(url: str) -> Path | None:
    if url.startswith("sqlite:///") and ":memory:" not in url:
        return Path(url[len("sqlite:///") :]).resolve()
    return None


def base_del_motor() -> Path | None:
    """La base que usa el motor (la de su configuración), para no medir sobre ella.
    Lee la configuración y limpia su caché: así, al apuntar el motor a la copia, no
    queda nada con la dirección de la base viva."""
    from app.core.config import get_settings

    try:
        return _ruta_de_url(get_settings().database_url)
    finally:
        get_settings.cache_clear()


def apuntar_el_motor_a(url: str) -> None:
    """Antes de cargar el motor: que toda conexión vaya a `url` y no a la base viva."""
    if "app.database" in sys.modules:
        raise RuntimeError("El motor ya se cargó con otra base: no se puede medir así.")
    os.environ["DATABASE_URL"] = url
    from app.core.config import get_settings

    get_settings.cache_clear()


def copiar_con_respaldo(origen: Path, destino: Path) -> None:
    """La copia de seguridad de SQLite, con la base viva abierta SOLO para leer."""
    if destino.exists():
        raise SystemExit(f"Ya existe {destino}: no se pisa.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    viva = sqlite3.connect(f"file:{pathname2url(str(origen))}?mode=ro", uri=True)
    try:
        copia = sqlite3.connect(str(destino))
        try:
            viva.backup(copia)
        finally:
            copia.close()
    finally:
        viva.close()


def armar_base(url: str, n: int, semilla: int = 23112026) -> None:
    """N glosas inventadas (pacientes «PACIENTE DE PRUEBA»), siempre las mismas."""
    from sqlalchemy import create_engine, insert
    from sqlalchemy.orm import sessionmaker

    from app.database import Base
    from app.models.db import GlosaRecord, UsuarioRecord

    eng = create_engine(url)
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    s.add(UsuarioRecord(email=COORD, nombre="COORDINACION DE PRUEBA", rol="COORDINADOR", activo=1))
    for i, g in enumerate(GESTORES, 1):
        s.add(UsuarioRecord(email=g, nombre=f"GESTOR DE PRUEBA {i}", rol="AUDITOR", activo=1))
    s.commit()

    azar = random.Random(semilla)
    hoy = datetime(2026, 11, 23, 12, 0)
    filas = []
    for _ in range(n):
        r = azar.random()
        if r < 0.62:
            estado, wf = "PENDIENTE", None
        elif r < 0.72:
            estado, wf = "PENDIENTE", "RESPONDIDA"
        elif r < 0.86:
            estado, wf = "LEVANTADA", None
        elif r < 0.92:
            estado, wf = "RATIFICADA", None
        elif r < 0.97:
            estado, wf = "ACEPTADA", None
        else:
            estado, wf = "CONCILIADA", None
        recep = hoy - timedelta(days=azar.randint(0, 420), hours=azar.randint(0, 23))
        radic = recep - timedelta(days=azar.randint(5, 60))
        q = azar.random()
        if q < 0.05:
            recep = None
        elif q < 0.07:
            recep, radic = None, None
        v = azar.random()
        filas.append(
            dict(
                eps=azar.choice(ENTIDADES),
                paciente="PACIENTE DE PRUEBA",
                factura=f"HUS{azar.randint(400000, 590000):010d}",
                codigo_glosa=azar.choice(CODIGOS),
                etapa="RESPUESTA",
                valor_objetado=float(azar.randint(5, 900) * 1000),
                valor_aceptado=0.0,
                estado=estado,
                workflow_state=wf,
                creado_en=hoy - timedelta(days=azar.randint(0, 30)),
                auditor_email=azar.choice(GESTORES),
                fecha_recepcion=recep,
                fecha_radicacion_factura=radic,
                veredicto_radicar="LISTO" if v < 0.3 else ("NO_LISTO" if v < 0.5 else None),
                dictamen=("ESCRITO DE PRUEBA " * 40) if azar.random() < 0.55 else None,
            )
        )
    for i in range(0, len(filas), 1000):
        s.execute(insert(GlosaRecord), filas[i : i + 1000])
    s.commit()
    s.close()
    eng.dispose()


def contar_filas(conexion) -> dict[str, int]:
    """Cuántas filas tiene cada tabla de la copia, de la más grande a la más chica.

    Es la «filas» de la 4.2: solo el número, nunca lo que hay adentro. Los nombres de las
    tablas salen de la misma base (`sqlite_master`), y se citan para leerlos tal cual.
    """
    tablas = [
        fila[0]
        for fila in conexion.exec_driver_sql(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    ]
    filas = {t: conexion.exec_driver_sql(f'SELECT count(*) FROM "{t}"').scalar() for t in tablas}
    return dict(sorted(filas.items(), key=lambda par: (-par[1], par[0])))


def _quien_mide(sesion):
    """Una cuenta que ve todas las glosas: la de coordinación inventada o, en una copia
    real, la primera de coordinación o superadministración activa. No se muestra."""
    from app.models.db import ROL_COORDINADOR, ROL_SUPER_ADMIN, UsuarioRecord

    u = sesion.query(UsuarioRecord).filter(UsuarioRecord.email == COORD).first()
    if u is None:
        u = (
            sesion.query(UsuarioRecord)
            .filter(UsuarioRecord.rol.in_([ROL_SUPER_ADMIN, ROL_COORDINADOR]))
            .filter(UsuarioRecord.activo == 1)
            .order_by(UsuarioRecord.id)
            .first()
        )
    if u is None:
        raise SystemExit("La base no tiene ninguna cuenta de coordinación activa.")
    sesion.expunge(u)
    return u


def medir(url: str, repeticiones: int = 5, veces_sola: int = 50) -> dict:
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker

    from app.api.deps import get_usuario_actual
    from app.database import get_db
    from app.main import SQL_INDICE_ORDEN_BANDEJA, app
    from app.services import bandeja_glosas as svc

    logging.getLogger("httpx").setLevel(logging.WARNING)
    eng = create_engine(url, connect_args={"check_same_thread": False})
    Sesion = sessionmaker(bind=eng)

    def db_de_la_copia():
        s = Sesion()
        try:
            yield s
        finally:
            s.close()

    s0 = Sesion()
    quien = _quien_mide(s0)
    s0.close()

    resultado: dict = {"consultas": {}, "tablero_y_busqueda": {}, "lista_sola": {}}
    app.dependency_overrides[get_db] = db_de_la_copia
    app.dependency_overrides[get_usuario_actual] = lambda: quien
    try:
        cliente = TestClient(app)

        def tiempos_de(ruta: str) -> dict:
            t0 = time.perf_counter()
            r = cliente.get(ruta)  # en frío: no entra en la mediana, pero se anota
            frio = (time.perf_counter() - t0) * 1000
            if r.status_code != 200:
                return {"estado": r.status_code}
            tiempos = []
            for _ in range(repeticiones):
                t0 = time.perf_counter()
                cliente.get(ruta)
                tiempos.append((time.perf_counter() - t0) * 1000)
            return {
                "estado": 200,
                "mediana_ms": round(statistics.median(tiempos), 1),
                "en_frio_ms": round(frio, 1),
                "ms": [round(t, 1) for t in tiempos],
            }

        for nombre, ruta in CONSULTAS.items():
            medido = tiempos_de(ruta)
            if medido["estado"] != 200:
                raise SystemExit(f"{ruta} contestó {medido['estado']}")
            del medido["estado"]
            resultado["consultas"][nombre] = medido
        for nombre, ruta in TABLERO_Y_BUSQUEDA.items():
            resultado["tablero_y_busqueda"][nombre] = tiempos_de(ruta)
    finally:
        app.dependency_overrides.clear()

    # La consulta de la lista sola, tal como la arma lista(), sin y con el índice.
    sentencias: dict[str, tuple[str, object]] = {}
    s = Sesion()
    try:
        for nombre, f in LISTAS_SOLAS.items():
            capturadas: list = []

            def anotar(conn, cursor, sql, params, context, executemany, _c=capturadas):
                if "ORDER BY" in sql and "LIMIT" in sql and "historial" in sql:
                    _c.append((sql, params))

            event.listen(eng, "before_cursor_execute", anotar)
            try:
                svc.lista(s, quien, alcance="todas", por_pagina=30, **f)
            finally:
                event.remove(eng, "before_cursor_execute", anotar)
            sentencias[nombre] = capturadas[0]
    finally:
        s.close()

    def correr(etiqueta: str) -> None:
        with eng.connect() as c:
            for nombre, (sql, params) in sentencias.items():
                c.exec_driver_sql(sql, params).fetchall()  # en frío
                tiempos = []
                for _ in range(veces_sola):
                    t0 = time.perf_counter()
                    c.exec_driver_sql(sql, params).fetchall()
                    tiempos.append((time.perf_counter() - t0) * 1000)
                plan = [str(p[-1]) for p in c.exec_driver_sql("EXPLAIN QUERY PLAN " + sql, params)]
                resultado["lista_sola"].setdefault(nombre, {})[etiqueta] = {
                    "mediana_ms": round(statistics.median(tiempos), 2),
                    "plan": plan,
                }

    with eng.begin() as c:
        tenia_indice = bool(
            c.exec_driver_sql(
                "SELECT 1 FROM sqlite_master WHERE type='index' AND name='ix_glosa_orden_bandeja'"
            ).first()
        )
        c.exec_driver_sql("DROP INDEX IF EXISTS ix_glosa_orden_bandeja")
    correr("sin_indice")
    with eng.begin() as c:
        c.exec_driver_sql(SQL_INDICE_ORDEN_BANDEJA)
    correr("con_indice")
    with eng.connect() as c:
        resultado["glosas_en_la_base"] = c.exec_driver_sql(
            "SELECT count(*) FROM historial"
        ).scalar()
        resultado["filas"] = contar_filas(c)
    resultado["la_base_ya_tenia_el_indice"] = tenia_indice
    eng.dispose()
    return resultado


def _soltar_el_motor() -> None:
    """Cierra las conexiones que el motor haya abierto, para poder borrar la copia."""
    m = sys.modules.get("app.database")
    if m is not None and hasattr(m, "engine"):
        m.engine.dispose()


def _borrar(ruta: Path) -> list[Path]:
    quedaron = []
    for p in (
        ruta,
        Path(str(ruta) + "-wal"),
        Path(str(ruta) + "-shm"),
        Path(str(ruta) + "-journal"),
    ):
        for _ in range(5):
            try:
                if p.exists():
                    p.unlink()
                break
            except OSError:
                time.sleep(0.5)
        else:
            quedaron.append(p)
    return quedaron


def imprimir(r: dict) -> None:
    print(f"\n{r['glosas_en_la_base']} glosas · {r['datos']} · {r['cuando']} · {r['equipo']}")
    print(f"\n{'Consulta al motor':<26}{'Mediana':>12}{'En frío':>12}")
    for nombre, c in r["consultas"].items():
        print(f"{nombre:<26}{c['mediana_ms']:>9.1f} ms{c['en_frio_ms']:>9.1f} ms")
    print(f"\n{'El tablero y la búsqueda':<26}{'Mediana':>12}{'En frío':>12}")
    for nombre, c in r.get("tablero_y_busqueda", {}).items():
        if c["estado"] != 200:
            print(f"{nombre:<26}  contestó {c['estado']}: no se midió")
        else:
            print(f"{nombre:<26}{c['mediana_ms']:>9.1f} ms{c['en_frio_ms']:>9.1f} ms")
    filas = r.get("filas", {})
    if filas:
        print(f"\nLas tablas con más filas ({len(filas)} tablas en total):")
        for tabla, n in list(filas.items())[:10]:
            print(f"  {tabla:<40}{n:>12,}".replace(",", "."))
    print(f"\n{'La lista sola':<22}{'Sin índice':>14}{'Con índice':>14}")
    for nombre, c in r["lista_sola"].items():
        print(
            f"{nombre:<22}{c['sin_indice']['mediana_ms']:>11.2f} ms"
            f"{c['con_indice']['mediana_ms']:>11.2f} ms"
        )
    primera = next(iter(r["lista_sola"].values()))
    print("\nEl plan de la lista, sin el índice: " + " | ".join(primera["sin_indice"]["plan"]))
    print("El plan de la lista, con el índice: " + " | ".join(primera["con_indice"]["plan"]))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    fuente = ap.add_mutually_exclusive_group(required=True)
    fuente.add_argument("--copiar-de", type=Path, help="la base viva: se copia y se mide la copia")
    fuente.add_argument("--base", type=Path, help="una copia que ya existe")
    fuente.add_argument("--glosas", type=int, help="arma una base con N glosas inventadas")
    ap.add_argument("--carpeta", type=Path, required=True, help="por fuera del repositorio")
    ap.add_argument("--repeticiones", type=int, default=5)
    ap.add_argument("--dejar-copia", action="store_true", help="no borrar la copia al final")
    a = ap.parse_args(argv)

    carpeta = a.carpeta.resolve()
    if carpeta == RAIZ or RAIZ in carpeta.parents:
        print(
            f"La carpeta tiene que estar por fuera del repositorio ({RAIZ}): el "
            "autodespliegue la borraría, y una copia de la base no va en el repositorio.",
            file=sys.stderr,
        )
        return 2
    viva = base_del_motor()
    sello = datetime.now().strftime("%Y%m%d_%H%M%S")
    copia_temporal: Path | None = None

    if a.copiar_de:
        origen = a.copiar_de.resolve()
        if not origen.is_file():
            print(f"No existe {origen}", file=sys.stderr)
            return 2
        base = carpeta / f"copia_{origen.stem}_{sello}.db"
        print(f"Copiando {origen.name} (la base se abre solo para leer)...", flush=True)
        copiar_con_respaldo(origen, base)
        copia_temporal = None if a.dejar_copia else base
        datos = "copia de la base real"
    elif a.base:
        base = a.base.resolve()
        if viva is not None and base == viva:
            print(
                f"{base} es la base que usa el motor. Para medirla, use --copiar-de: "
                "se hace una copia y se mide la copia.",
                file=sys.stderr,
            )
            return 2
        if not base.is_file():
            print(f"No existe {base}", file=sys.stderr)
            return 2
        datos = "copia dada con --base"
    else:
        carpeta.mkdir(parents=True, exist_ok=True)
        base = carpeta / f"bandeja_inventada_{sello}.db"
        datos = f"{a.glosas} glosas inventadas"

    url = f"sqlite:///{base.as_posix()}"
    apuntar_el_motor_a(url)
    try:
        if a.glosas:
            print(f"Armando {a.glosas} glosas inventadas...", flush=True)
            armar_base(url, a.glosas)
        print("Midiendo (unos minutos)...", flush=True)
        r = medir(url, a.repeticiones)
    finally:
        _soltar_el_motor()
        if copia_temporal is not None:
            quedaron = _borrar(copia_temporal)
            if quedaron:
                print(
                    "No se pudo borrar la copia; bórrela usted: "
                    + ", ".join(str(p) for p in quedaron),
                    file=sys.stderr,
                )
            else:
                print("La copia se borró (tenía datos de pacientes).", flush=True)
    r["cuando"] = datetime.now().isoformat(timespec="seconds")
    r["equipo"] = f"{platform.node()} · {platform.machine()} · {os.cpu_count()} núcleos"
    r["datos"] = datos
    salida = carpeta / f"medicion_bandeja_{sello}.json"
    salida.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    imprimir(r)
    print(f"\nQuedó en {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
