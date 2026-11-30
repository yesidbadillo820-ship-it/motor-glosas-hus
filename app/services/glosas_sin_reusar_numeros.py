"""El número de una glosa borrada no lo vuelve a tomar otra.

12-11-2026 (PN-35), punto 4 de la prueba y error de «Papelera». Yesid: «dale,
arregle todos y siga con el siguiente botón».

QUÉ PASA. La tabla de las glosas (`historial`) le da a cada glosa nueva «el
número más alto que haya, más uno». Si se borra la última que entró, la que
llegue después toma ese mismo número. Y por el número nombran a la glosa, sin
llave que las ate, las notas privadas, los hilos de comentarios, las tareas,
las sugerencias, las llamadas a la IA y el registro de actividad: todo eso
quedaría apuntando a la glosa nueva. Además, la borrada ya no podría volver de
la papelera con su número.

CÓMO SE ARREGLA. SQLite tiene para esto `AUTOINCREMENT`: la base recuerda el
número más alto que dio alguna vez y nunca baja de ahí. No se le puede poner a
una tabla que ya existe: hay que rehacerla, que es el procedimiento que da la
propia documentación de SQLite (crear la nueva, copiar, borrar la vieja y
renombrar), todo dentro de una sola transacción. Si algo no cuadra, se deshace
y la base queda exactamente como estaba.

POR QUÉ NO LO HACE EL MOTOR SOLO AL ARRANCAR. Es la tabla principal de la base
de verdad. Se hace a mano, cuando Yesid lo ordene, con tres pasos que él ve:

  1. `mirar`   — solo lee: dice cómo está la tabla y si se puede convertir;
  2. `ensayar` — hace todo sobre una COPIA y la revisa; la base no se toca;
  3. `aplicar` — deja primero una copia de seguridad y convierte la de verdad.

Las bases nuevas (y las de las pruebas) ya nacen sin reusar números: el modelo
lo declara (`sqlite_autoincrement` en `GlosaRecord`).

CON EL MOTOR ABIERTO (12-11-2026, por la tarde). La primera versión se probó
solo con el motor apagado y pedía «motor cerrado». En el PC eso casi no existe:
al motor lo revive su vigilante. Probada con el motor escribiendo, la copia no
terminaba nunca y no decía nada. Por eso ahora:

  - la copia es de UN SOLO PASO, de una foto fija de la base (ver `_copiar`);
  - la base entera se revisa ANTES de tomarla, no adentro: mientras está
    tomada el motor no puede guardar, y ese rato tiene que ser corto;
  - lo que se sabe de la tabla se lee con la base YA TOMADA, para que nada
    cambie entre leerlo y usarlo;
  - si no se convirtió, la copia de seguridad no se deja tirada en el disco;
  - al terminar, el diario de la base queda en cero, y se dice cuánto creció
    la base: la tabla se escribe entera de nuevo.

El motor guarda esperando hasta 30 segundos a que la base se desocupe
(`busy_timeout` en `app/database.py`). `Resultado.segundos_ocupada` dice cuánto
la tuvo tomada la conversión: el ensayo lo mide antes de hacerlo de verdad.

LO QUE ESTA PIEZA NO SABE COPIAR, Y POR ESO SE NIEGA. Arma la tabla nueva con
lo que la base dice de cada columna (nombre, tipo, si es obligatoria y su valor
por defecto) y vuelve a crear los índices tal como están guardados. Si la tabla
tuviera algo más —una restricción CHECK o UNIQUE, una llave hacia otra tabla,
una columna calculada, una vista o un disparador que la nombre— no lo toca y
dice qué encontró. Hoy `historial` no tiene nada de eso.

Solo sirve para SQLite. En PostgreSQL los números ya no se reusan.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import sqlite3
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

TABLA = "historial"
NUEVA = "historial__sin_reusar"
#: De dónde sale «el número más alto que ya se nombró»: (tabla, columna, filtro).
_QUIEN_NOMBRA = (
    ("glosas_eliminadas", "glosa_id_original", ""),
    (
        "audit_log",
        "registro_id",
        "accion IN ('ELIMINAR_GLOSA', 'RESTAURAR_GLOSA') AND lower(tabla) IN ('historial', 'glosas')",
    ),
)
#: Lo que, si aparece en la definición de la tabla, esta pieza no sabe copiar.
_NO_SE_COPIAR = (
    (r"\bCHECK\b", "una restricción CHECK"),
    (r"\bUNIQUE\b", "una restricción UNIQUE"),
    (r"\bCOLLATE\b", "una columna con COLLATE"),
    (r"\bGENERATED\b", "una columna calculada"),
    (r"\bREFERENCES\b", "una llave hacia otra tabla"),
    (r"WITHOUT\s+ROWID", "la opción WITHOUT ROWID"),
    (r"\)\s*STRICT\b", "la opción STRICT"),
)
MB = 1024 * 1024
#: Cada cuántos segundos dice que sigue vivo algo largo y de un solo golpe.
CADA_CUANTO_AVISA = 10.0

Avisar = Callable[[str], None]


class NoSePuede(RuntimeError):
    """No se pudo o no se debe convertir. El mensaje es para quien corre la herramienta."""


@dataclass
class Estado:
    """Lo que dice «mirar». No lleva ningún dato de las glosas: solo cuentas."""

    ruta: str
    ya_no_reusa: bool = False
    glosas: int = 0
    numero_mas_alto: int = 0
    #: El más alto que la papelera o el registro ya nombran.
    marca: int = 0
    #: El número que hoy tomaría la próxima glosa.
    siguiente: int = 1
    pesa_mb: float = 0.0
    libre_mb: float = 0.0
    impedimentos: list[str] = field(default_factory=list)

    @property
    def tomaria_uno_usado(self) -> bool:
        """Si hoy una glosa nueva tomaría un número que ya fue de otra."""
        return not self.ya_no_reusa and self.siguiente <= self.marca

    @property
    def cabe_la_copia(self) -> bool:
        return self.libre_mb >= self.pesa_mb * 1.2 + 50


@dataclass
class Resultado:
    """Lo que pasó al ensayar o al aplicar."""

    hecho: bool
    ya_estaba: bool = False
    glosas: int = 0
    numero_mas_alto: int = 0
    siguiente: int = 0
    segundos: float = 0.0
    #: Cuánto tuvo tomada la base: en ese rato el motor espera para guardar.
    segundos_ocupada: float = 0.0
    #: Cuánto creció la base en el disco. La tabla se escribe entera de nuevo y
    #: el espacio de la vieja queda libre ADENTRO: se vuelve a usar, no se devuelve.
    crece_mb: float = 0.0
    #: Lo que quedó en el diario de la base (el archivo `-wal`) sin poder pasarse,
    #: porque alguien estaba leyendo. Se borra solo cuando el motor se reinicia.
    diario_mb: float = 0.0
    copia: Optional[str] = None


# ─── Leer la base ──────────────────────────────────────────────────────────


def ruta_de_la_base(url: str) -> Path:
    """De `sqlite:///C:/…/motor.db` a la ruta. Si no es SQLite, se niega."""
    texto = str(url or "")
    if not texto.startswith("sqlite"):
        raise NoSePuede(
            "La base no es SQLite: esta herramienta no hace falta. En PostgreSQL los "
            "números de las glosas ya no se reusan."
        )
    ruta = texto.split("///", 1)[1] if "///" in texto else ""
    if not ruta or ruta == ":memory:":
        raise NoSePuede("La base está en memoria: no hay archivo que convertir.")
    return Path(ruta)


def _abrir(ruta: Path, *, solo_leer: bool = False, espera: float = 5.0) -> sqlite3.Connection:
    if not Path(ruta).is_file():
        raise NoSePuede(f"No encuentro el archivo de la base: {ruta}")
    if solo_leer:
        con = sqlite3.connect(
            "file:" + str(ruta).replace("\\", "/") + "?mode=ro", uri=True, timeout=espera
        )
    else:
        con = sqlite3.connect(str(ruta), timeout=espera)
    con.isolation_level = None  # las transacciones se abren y se cierran a mano
    con.row_factory = sqlite3.Row
    return con


def _hay(con: sqlite3.Connection, tabla: str) -> bool:
    return (
        con.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (tabla,)
        ).fetchone()
        is not None
    )


@contextmanager
def _diciendo_que_sigue(avisar: Avisar, que: str, detalle: str = ""):
    """Mientras dura algo largo y de un solo golpe, dice cada tanto cuánto lleva.

    Copiar la base o revisarla entera son una sola orden que en el PC tarda
    minutos. Una pantalla muda parece una pantalla colgada.
    """
    termino = threading.Event()
    empezo = time.time()

    def _latido() -> None:
        while not termino.wait(CADA_CUANTO_AVISA):
            avisar(f"    sigue {que}… van {int(time.time() - empezo)} s{detalle}")

    hilo = threading.Thread(target=_latido, name="sigue-vivo", daemon=True)
    hilo.start()
    try:
        yield
    finally:
        termino.set()
        hilo.join(timeout=5)


def _sql_de(con: sqlite3.Connection, tabla: str = TABLA) -> str:
    fila = con.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (tabla,)
    ).fetchone()
    return str(fila["sql"] or "") if fila else ""


def ya_no_reusa(con: sqlite3.Connection) -> bool:
    return bool(re.search(r"\bAUTOINCREMENT\b", _sql_de(con), re.IGNORECASE))


def _columnas(con: sqlite3.Connection, tabla: str = TABLA) -> list[sqlite3.Row]:
    return list(con.execute(f'PRAGMA table_xinfo("{tabla}")'))


def _sin_parentesis(texto: Any) -> str:
    """«(CURRENT_TIMESTAMP)» y «CURRENT_TIMESTAMP» son el mismo valor por defecto."""
    limpio = str(texto).strip()
    while limpio.startswith("(") and limpio.endswith(")"):
        limpio = limpio[1:-1].strip()
    return limpio


def _forma(con: sqlite3.Connection, tabla: str = TABLA) -> list[tuple]:
    """Las columnas como se comparan: nombre, tipo, obligatoria, por defecto y llave."""
    return [
        (
            c["name"],
            str(c["type"] or "").upper(),
            # La llave siempre es obligatoria, lo diga la definición o no.
            1 if c["pk"] else int(c["notnull"]),
            None if c["dflt_value"] is None else _sin_parentesis(c["dflt_value"]),
            int(c["pk"]),
        )
        for c in _columnas(con, tabla)
    ]


def _indices(con: sqlite3.Connection, tabla: str = TABLA) -> dict[str, Optional[str]]:
    return {
        f["name"]: f["sql"]
        for f in con.execute(
            "SELECT name, sql FROM sqlite_master WHERE type = 'index' AND tbl_name = ? "
            "ORDER BY name",
            (tabla,),
        )
    }


def _disparadores(con: sqlite3.Connection, tabla: str = TABLA) -> dict[str, str]:
    return {
        f["name"]: f["sql"]
        for f in con.execute(
            "SELECT name, sql FROM sqlite_master WHERE type = 'trigger' AND tbl_name = ? "
            "ORDER BY name",
            (tabla,),
        )
    }


def impedimentos(con: sqlite3.Connection) -> list[str]:
    """Lo que tiene la tabla y esta pieza no sabe copiar. Vacío si se puede."""
    if not _hay(con, TABLA):
        return [f"La base no tiene la tabla «{TABLA}»."]
    mal: list[str] = []
    sql = _sql_de(con)
    for patron, que in _NO_SE_COPIAR:
        if re.search(patron, sql, re.IGNORECASE):
            mal.append(f"La tabla tiene {que}.")
    columnas = _columnas(con)
    llaves = [c for c in columnas if c["pk"]]
    if len(llaves) != 1 or str(llaves[0]["type"] or "").upper() != "INTEGER":
        mal.append("La llave de la tabla no es una sola columna de número entero.")
    if any(c["hidden"] for c in columnas):
        mal.append("La tabla tiene columnas ocultas o calculadas.")
    if list(con.execute(f'PRAGMA foreign_key_list("{TABLA}")')):
        mal.append("La tabla tiene una llave hacia otra tabla.")
    for nombre, definicion in _indices(con).items():
        if not definicion:
            mal.append(f"El índice «{nombre}» lo creó la base sola (UNIQUE o llave).")
    nombran = con.execute(
        "SELECT type, name FROM sqlite_master WHERE type IN ('view', 'trigger') "
        "AND tbl_name != ? AND sql LIKE ?",
        (TABLA, f"%{TABLA}%"),
    ).fetchall()
    for f in nombran:
        clase = "La vista" if f["type"] == "view" else "El disparador"
        mal.append(f"{clase} «{f['name']}» nombra a la tabla.")
    virtuales = con.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name != ? "
        "AND sql LIKE 'CREATE VIRTUAL TABLE%' AND sql LIKE ?",
        (TABLA, f"%{TABLA}%"),
    ).fetchall()
    for f in virtuales:
        mal.append(f"La tabla de búsqueda «{f['name']}» se alimenta de ella.")
    if _hay(con, NUEVA):
        mal.append(f"Quedó una tabla «{NUEVA}» de un intento anterior.")
    return mal


def marca_mas_alta(con: sqlite3.Connection) -> int:
    """El número más alto de una glosa que la papelera o el registro ya nombran."""
    marca = 0
    for tabla, columna, filtro in _QUIEN_NOMBRA:
        if not _hay(con, tabla):
            continue
        donde = f" WHERE {filtro}" if filtro else ""
        fila = con.execute(f'SELECT max("{columna}") FROM "{tabla}"{donde}').fetchone()
        marca = max(marca, int(fila[0] or 0))
    return marca


def _siguiente(con: sqlite3.Connection) -> int:
    """El número que la base le daría hoy a la próxima glosa."""
    mas_alto = int(con.execute(f'SELECT max(id) FROM "{TABLA}"').fetchone()[0] or 0)
    if ya_no_reusa(con) and _hay(con, "sqlite_sequence"):
        fila = con.execute("SELECT seq FROM sqlite_sequence WHERE name = ?", (TABLA,)).fetchone()
        return max(mas_alto, int(fila[0] if fila else 0)) + 1
    return mas_alto + 1


def mirar(ruta: Path) -> Estado:
    """Cómo está la tabla. Solo lee."""
    ruta = Path(ruta)
    con = _abrir(ruta, solo_leer=True)
    try:
        estado = Estado(ruta=str(ruta))
        estado.pesa_mb = round(ruta.stat().st_size / MB, 1)
        estado.libre_mb = round(shutil.disk_usage(ruta.parent).free / MB, 1)
        estado.impedimentos = impedimentos(con)
        if not _hay(con, TABLA):
            return estado
        estado.ya_no_reusa = ya_no_reusa(con)
        cuenta = con.execute(f'SELECT count(*), max(id) FROM "{TABLA}"').fetchone()
        estado.glosas, estado.numero_mas_alto = int(cuenta[0]), int(cuenta[1] or 0)
        estado.marca = marca_mas_alta(con)
        estado.siguiente = _siguiente(con)
        if estado.ya_no_reusa:
            estado.impedimentos = []
        return estado
    finally:
        con.close()


# ─── Convertir ─────────────────────────────────────────────────────────────


def _huella(con: sqlite3.Connection, tabla: str, columnas: list[str]) -> tuple[int, str]:
    """Cuántos renglones hay y la huella de todo su contenido, en orden."""
    lista = ", ".join(f'"{c}"' for c in columnas)
    resumen = hashlib.sha256()
    cuantos = 0
    cursor = con.execute(f'SELECT {lista} FROM "{tabla}" ORDER BY id')
    while True:
        tanda = cursor.fetchmany(500)
        if not tanda:
            break
        for fila in tanda:
            resumen.update(repr(tuple(fila)).encode("utf-8", "replace"))
            cuantos += 1
    return cuantos, resumen.hexdigest()


def _definicion_nueva(columnas: list[sqlite3.Row]) -> str:
    partes = []
    for c in columnas:
        if c["pk"]:
            partes.append(f'"{c["name"]}" INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL')
            continue
        definicion = f'"{c["name"]}" {c["type"] or ""}'.rstrip()
        if c["notnull"]:
            definicion += " NOT NULL"
        if c["dflt_value"] is not None:
            definicion += f" DEFAULT ({_sin_parentesis(c['dflt_value'])})"
        partes.append(definicion)
    return f'CREATE TABLE "{NUEVA}" (\n  ' + ",\n  ".join(partes) + "\n)"


def _llaves_rotas(con: sqlite3.Connection) -> list[tuple]:
    return sorted(tuple(f) for f in con.execute("PRAGMA foreign_key_check"))


def convertir(con: sqlite3.Connection, avisar: Avisar = print) -> Resultado:
    """Rehace la tabla de las glosas para que no reuse números.

    Todo va en una transacción: si un paso falla o una comprobación no cuadra,
    se deshace y la base queda como estaba. Antes de confirmar comprueba que
    los renglones son los mismos (cuántos y su contenido entero), que las
    columnas y los índices quedaron iguales, que no se rompió ninguna llave y
    que la tabla nueva está sana. La base entera se revisa antes de empezar.
    """
    empezo = time.time()
    if ya_no_reusa(con):
        cuenta = con.execute(f'SELECT count(*), max(id) FROM "{TABLA}"').fetchone()
        return Resultado(
            hecho=False,
            ya_estaba=True,
            glosas=int(cuenta[0]),
            numero_mas_alto=int(cuenta[1] or 0),
            siguiente=_siguiente(con),
        )
    mal = impedimentos(con)
    if mal:
        raise NoSePuede("No se convierte, porque: " + " ".join(mal))

    # La base entera se revisa ANTES de tomarla, y no adentro. Con la base
    # tomada el motor no puede guardar; revisar 870 MB tarda más que los 30
    # segundos que el motor espera, y a quien guardara en ese rato le saldría
    # un error. Aquí solo se lee: el motor sigue trabajando.
    avisar("  Revisando la base entera (puede tardar unos minutos)…")
    with _diciendo_que_sigue(avisar, "revisando"):
        sana = [f[0] for f in con.execute("PRAGMA integrity_check")]
    if sana != ["ok"]:
        raise NoSePuede(
            "La base no está sana, y así no se convierte. La revisión dijo: "
            + "; ".join(map(str, sana[:3]))
        )

    con.execute("PRAGMA foreign_keys = OFF")  # fuera de la transacción: adentro no vale
    try:
        con.execute("BEGIN IMMEDIATE")
    except sqlite3.OperationalError as e:
        con.execute("PRAGMA foreign_keys = ON")
        raise NoSePuede(
            "La base está ocupada: el motor está guardando algo. Espere a un rato "
            "quieto y vuelva a correr la herramienta."
        ) from e
    tomada = time.time()
    try:
        # Desde aquí nadie más escribe en la base. Lo que se sabe de la tabla se
        # lee AHORA, y no antes de tomarla: si el motor le agregara una columna
        # entre leer y tomar (lo hace al arrancar con una versión nueva), la
        # tabla rehecha saldría sin esa columna y ninguna comprobación lo vería,
        # porque todas comparan contra la lista vieja.
        if ya_no_reusa(con):
            raise NoSePuede("La tabla ya la convirtió otra corrida. No se cambió nada.")
        mal = impedimentos(con)
        if mal:
            raise NoSePuede("No se convierte, porque: " + " ".join(mal))
        columnas = _columnas(con)
        nombres = [c["name"] for c in columnas]
        forma, indices, disparadores = _forma(con), _indices(con), _disparadores(con)
        marca = marca_mas_alta(con)
        rotas_antes = _llaves_rotas(con)
        avisar("  Leyendo las glosas…")
        antes = _huella(con, TABLA, nombres)
        avisar(f"  Copiando {antes[0]} glosas a la tabla nueva…")
        con.execute(_definicion_nueva(columnas))
        lista = ", ".join(f'"{c}"' for c in nombres)
        con.execute(f'INSERT INTO "{NUEVA}" ({lista}) SELECT {lista} FROM "{TABLA}"')
        if _huella(con, NUEVA, nombres) != antes:
            raise NoSePuede("La copia no quedó igual a la tabla. No se cambió nada.")
        con.execute(f'DROP TABLE "{TABLA}"')
        con.execute(f'ALTER TABLE "{NUEVA}" RENAME TO "{TABLA}"')
        for definicion in indices.values():
            con.execute(str(definicion))
        for definicion in disparadores.values():
            con.execute(definicion)
        # Que tampoco tome un número que la papelera o el registro ya nombran.
        mas_alto = int(con.execute(f'SELECT max(id) FROM "{TABLA}"').fetchone()[0] or 0)
        piso = max(marca, mas_alto)
        if con.execute("SELECT 1 FROM sqlite_sequence WHERE name = ?", (TABLA,)).fetchone():
            con.execute(
                "UPDATE sqlite_sequence SET seq = ? WHERE name = ? AND seq < ?",
                (piso, TABLA, piso),
            )
        elif piso:
            con.execute("INSERT INTO sqlite_sequence (name, seq) VALUES (?, ?)", (TABLA, piso))

        avisar("  Comprobando que todo quedó igual…")
        if not ya_no_reusa(con):
            raise NoSePuede("La tabla nueva no quedó con AUTOINCREMENT. No se cambió nada.")
        if _forma(con) != forma:
            raise NoSePuede("Las columnas no quedaron iguales. No se cambió nada.")
        if _indices(con) != indices or _disparadores(con) != disparadores:
            raise NoSePuede("Los índices no quedaron iguales. No se cambió nada.")
        if _huella(con, TABLA, nombres) != antes:
            raise NoSePuede("Las glosas no quedaron iguales. No se cambió nada.")
        if _llaves_rotas(con) != rotas_antes:
            raise NoSePuede("Alguna llave entre tablas quedó rota. No se cambió nada.")
        # Adentro se revisa solo lo que se rehízo: la tabla y sus índices. La
        # base entera ya se revisó antes de tomarla.
        sana = [f[0] for f in con.execute(f'PRAGMA integrity_check("{TABLA}")')]
        if sana != ["ok"]:
            raise NoSePuede(
                "La tabla nueva no pasó la revisión: "
                + "; ".join(map(str, sana[:3]))
                + ". No se cambió nada."
            )
        con.execute("COMMIT")
        ocupada = time.time() - tomada
    except BaseException:
        con.execute("ROLLBACK")
        raise
    finally:
        con.execute("PRAGMA foreign_keys = ON")
    return Resultado(
        hecho=True,
        glosas=antes[0],
        numero_mas_alto=mas_alto,
        siguiente=_siguiente(con),
        segundos=round(time.time() - empezo, 1),
        segundos_ocupada=round(ocupada, 1),
    )


# ─── La copia, el ensayo y la de verdad ────────────────────────────────────


def _copiar(ruta: Path, destino: Path, avisar: Avisar) -> None:
    """Una copia entera y coherente de la base, aunque el motor esté escribiendo.

    DE UN SOLO PASO. Hasta el 12-11-2026 iba por pasos de 5.000 páginas, para
    ir diciendo el porcentaje. Pero SQLite vuelve a empezar la copia cada vez
    que otro programa escribe en la base entre un paso y el siguiente: con el
    motor trabajando no terminaba nunca, y sin decir nada (se probó ese día: 60
    segundos dando vueltas en el 27 %). De un solo paso la copia sale de una
    foto fija de la base, el motor sigue guardando mientras tanto, y no hay
    paso siguiente en el que volver a empezar. Así saca también el motor su
    respaldo de cada noche (`backup_sqlite.crear_backup`).

    Como de un solo paso no hay porcentaje, mientras copia dice cada tanto
    cuánto lleva: una pantalla muda parece una pantalla colgada.
    """
    origen = _abrir(ruta, solo_leer=True, espera=30.0)
    copia = sqlite3.connect(str(destino))
    pesa = f"{Path(ruta).stat().st_size / MB:,.0f}".replace(",", ".")
    try:
        with _diciendo_que_sigue(avisar, "copiando", f" (la base pesa {pesa} MB)"):
            origen.backup(copia, pages=-1)
    finally:
        copia.close()
        origen.close()
    avisar("    copiando… 100 %")


def _borrar_copia(copia: Path) -> None:
    """La copia y lo que SQLite deja a su lado.

    Si una corrida se corta a la mitad queda, junto a la copia, su diario. Con
    solo borrar la copia, la siguiente —que se llama igual— se encontraría ese
    diario viejo y SQLite trataría de «deshacer» con él la copia nueva.
    """
    for cola in ("", "-journal", "-wal", "-shm"):
        sobra = Path(str(copia) + cola)
        if sobra.exists():
            sobra.unlink()


def _quedo_convertida(ruta: Path) -> bool:
    """Si la base ya no reusa números. Si no se puede saber, dice que sí."""
    try:
        con = _abrir(ruta, solo_leer=True)
        try:
            return ya_no_reusa(con)
        finally:
            con.close()
    except Exception:  # noqa: BLE001 — ante la duda, la copia de seguridad se queda
        return True


def _pesa(ruta: Path) -> int:
    """Lo que ocupa la base en el disco, contando su diario."""
    total = 0
    for cola in ("", "-wal"):
        try:
            total += Path(str(ruta) + cola).stat().st_size
        except OSError:
            pass  # adorno: el diario puede no existir: no pesa
    return total


def _vaciar_diario(con: sqlite3.Connection) -> None:
    """Pasa a la base lo que quedó en su diario y deja el diario en cero.

    La conversión escribe la tabla entera de nuevo, y eso queda primero en el
    diario (el archivo `-wal`): cientos de MB al lado de la base, en un disco
    que anda justo. El motor lo iría pasando a la base, pero el archivo no se
    achica solo. Si en ese momento alguien está leyendo, SQLite pasa lo que
    puede y lo demás lo termina el motor.
    """
    try:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
    except sqlite3.Error:
        pass  # adorno: si alguien está leyendo, SQLite pasa lo que puede y lo demás lo termina el motor


def _terminar(con: sqlite3.Connection, ruta: Path, pesaba: int, resultado: Resultado) -> None:
    """Después de convertir: el diario en cero, y cuánto creció la base."""
    if not resultado.hecho:
        return
    _vaciar_diario(con)
    resultado.crece_mb = round(max(0, _pesa(ruta) - pesaba) / MB, 1)
    resultado.diario_mb = round(max(0, _pesa(ruta) - Path(ruta).stat().st_size) / MB, 1)


def _que_quepa(ruta: Path, carpeta: Path) -> None:
    pesa = ruta.stat().st_size
    libre = shutil.disk_usage(carpeta).free
    if libre < pesa * 1.2 + 50 * MB:
        raise NoSePuede(
            f"No cabe la copia: la base pesa {pesa / MB:,.0f} MB y en {carpeta} quedan "
            f"{libre / MB:,.0f} MB libres. Libere espacio o dé otra carpeta."
        )


def ensayar(ruta: Path, avisar: Avisar = print, carpeta: Optional[Path] = None) -> Resultado:
    """Hace la conversión sobre una COPIA y la revisa. La base no se toca."""
    ruta = Path(ruta)
    carpeta = Path(carpeta) if carpeta else ruta.parent
    _que_quepa(ruta, carpeta)
    copia = carpeta / f"{ruta.stem}.ensayo-no-reusar-numeros{ruta.suffix or '.db'}"
    _borrar_copia(copia)  # la de un ensayo que se cortó, con su diario
    try:
        avisar(f"  Copiando la base a {copia} …")
        _copiar(ruta, copia, avisar)
        pesaba = _pesa(copia)
        con = _abrir(copia)
        try:
            resultado = convertir(con, avisar)
            _terminar(con, copia, pesaba, resultado)
            return resultado
        finally:
            con.close()
    finally:
        _borrar_copia(copia)


def aplicar(
    ruta: Path,
    avisar: Avisar = print,
    carpeta: Optional[Path] = None,
    *,
    antes_de_convertir: Optional[Callable[[], None]] = None,
    espera: float = 5.0,
) -> Resultado:
    """Convierte la base de verdad. Antes deja una copia de seguridad entera.

    `antes_de_convertir` se llama con la copia ya hecha y justo antes de tomar
    la base: la herramienta le vuelve a preguntar ahí al motor si sigue quieto,
    porque copiar 870 MB tarda y en ese rato pudo entrar alguien a trabajar. Si
    lanza `NoSePuede`, no se convierte.

    Si la base no llegó a convertirse, la copia de seguridad se borra: la base
    quedó como estaba, y son cientos de MB en un disco que anda justo.
    """
    ruta = Path(ruta)
    carpeta = Path(carpeta) if carpeta else ruta.parent
    con = _abrir(ruta, espera=espera)
    try:
        if ya_no_reusa(con):
            return convertir(con, avisar)
        mal = impedimentos(con)
        if mal:
            raise NoSePuede("No se convierte, porque: " + " ".join(mal))
    finally:
        con.close()
    _que_quepa(ruta, carpeta)
    sello = datetime.now().strftime("%Y%m%d-%H%M%S")
    copia = carpeta / f"{ruta.stem}.antes-de-no-reusar-numeros-{sello}{ruta.suffix or '.db'}"
    avisar(f"  Copia de seguridad en {copia} …")
    try:
        _copiar(ruta, copia, avisar)
        if antes_de_convertir is not None:
            antes_de_convertir()
        pesaba = _pesa(ruta)
        con = _abrir(ruta, espera=espera)
        try:
            resultado = convertir(con, avisar)
            _terminar(con, ruta, pesaba, resultado)
        finally:
            con.close()
    except BaseException:
        if not _quedo_convertida(ruta):
            _borrar_copia(copia)
        raise
    resultado.copia = str(copia)
    return resultado
