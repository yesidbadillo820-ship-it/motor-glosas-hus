"""Grabadora de glosas: cada glosa que pasa por el motor queda guardada en el PC.

POR QUÉ EXISTE (28-09-2026)
---------------------------
Yesid preguntó cómo lograr que salgan bien las ~20.000 objeciones de cada mes
sin fusionar un PR por cada defecto. Hasta hoy, la única forma de probar un
arreglo contra una glosa real era volver a correr el lote con la IA de verdad:
cuesta plata, tarda y hay que pedírselo al auditor (la 538275 se corrió siete
veces). La caché de la IA no sirve para repetir: guarda la respuesta, pero no
lo que entró ni a qué glosa pertenece, y la borra a los 30 días.

Decisión de Yesid del 28-09 («Sí, arranque ya»): el motor guarda en el PC, por
cada glosa, lo que recibió, lo que le mandó a la IA, lo que la IA contestó y el
escrito que salió. Con eso, `tools/repetir_glosas_grabadas.py` vuelve a pasar
las glosas grabadas por el código de hoy SIN llamar a la IA: a cada llamada le
devuelve lo que la IA contestó la primera vez. Así se ve, gratis y en minutos,
qué escritos cambia un arreglo y cuáles salen peor.

QUÉ SE GUARDA
-------------
  · Lo que recibió el análisis: los datos de la glosa, el texto de los
    soportes, los contratos, los ejemplos, la tarifa y los PDF subidos.
  · Cada llamada a la IA, en orden: qué papel cumplía (la principal, el
    reintento por defectos o el refinamiento), qué se le mandó, qué contestó y
    con qué modelo, o el error si falló.
  · El resultado completo: el escrito, las correcciones y el verificador.

DÓNDE, Y POR QUÉ NO SALE DEL PC
-------------------------------
En `data/grabaciones_glosas.db`, un archivo SQLite aparte de la base del motor
(`GLOSA_GRABACIONES_DB` cambia la ruta). Lleva texto clínico y el nombre del
paciente, así que vive solo en el PC: `data/*` y `*.db` están en `.gitignore`,
y el autodespliegue (`git reset --hard`) no toca lo que git no versiona. Queda
fuera de los respaldos de la base a propósito: es material de prueba, no
información del hospital.

CUÁNTO OCUPA
------------
Va comprimido. Se borra solo lo de más de 120 días (`GLOSA_GRABACIONES_DIAS`)
y, si pasa de 2 GB (`GLOSA_GRABACIONES_MAX_MB`), lo más viejo primero. Un PDF
de más de 20 MB no se guarda: queda anotado su nombre, su tamaño y su huella.

CÓMO SE APAGA
-------------
`GLOSA_GRABAR_GLOSAS=0`. Las pruebas la apagan en `tests/conftest.py`.

NUNCA TUMBA UN ANÁLISIS
-----------------------
Si la grabación falla (disco lleno, archivo bloqueado), queda en el log y el
escrito sale igual. Y el análisis no la espera: se escribe en un hilo aparte,
en fila, para que un corte de tiempo no se lleve un escrito ya terminado.
"""

from __future__ import annotations

import base64
import concurrent.futures
import contextlib
import copy
import contextvars
import functools
import hashlib
import inspect
import json
import os
import re
import sqlite3
import threading
import time
import zlib
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Iterator, Optional

from app.core.logging_utils import logger

_RAIZ = Path(__file__).resolve().parents[2]
RUTA_POR_DEFECTO = _RAIZ / "data" / "grabaciones_glosas.db"
DIAS_POR_DEFECTO = 120
TOPE_MB_POR_DEFECTO = 2048
TOPE_PDF_MB = 20

# Interruptores que cambian el camino del análisis y se leen del entorno en el
# momento. Se guardan con cada glosa para repetirla por el mismo camino.
BANDERAS = (
    "QUALITY_GATE_ENABLED",
    "QUALITY_GATE_ROLLOUT_PCT",
    "TOOL_USE_HABILITADO",
    "MULTI_AGENT_HABILITADO",
    "MULTI_CODIGO_DICTAMENES",
    "MAX_CODIGOS_DICTAMEN_OVERRIDE",
    "GLOSA_MULTIMODAL_AUTO",
    "ROUTING_VALOR_SOLO_MIN",
    "ANTHROPIC_MODEL_OPUS",
    # 27-10-2026 (MP-13): si se leen los PDF de Y: para nombrar el soporte con
    # su archivo y su página. La repetición vuelve a leer el share, como la
    # fecha del RIPS.
    "GLOSA_NOMBRAR_SOPORTES",
)

# Papeles de las llamadas a la IA dentro de un análisis. El de la llamada
# principal es el que rige por defecto; el reintento y el refinamiento se
# marcan donde se hacen (glosa_service.analizar).
ROL_PRINCIPAL = "principal"
ROL_REINTENTO = "reintento"
ROL_REFINAMIENTO = "refinamiento"


def grabacion_activa() -> bool:
    valor = (os.getenv("GLOSA_GRABAR_GLOSAS") or "1").strip().lower()
    return valor not in ("0", "false", "no", "off")


def ruta_grabaciones() -> Path:
    return Path(os.getenv("GLOSA_GRABACIONES_DB") or RUTA_POR_DEFECTO)


def _entero_del_entorno(nombre: str, defecto: int) -> int:
    try:
        return max(1, int(os.getenv(nombre) or defecto))
    except ValueError:
        return defecto


# ─── Lo que pasa durante un análisis ─────────────────────────────────────────


@dataclass
class Llamada:
    """Una llamada a la IA dentro de un análisis."""

    rol: str
    tipo: str  # "texto", "pdf" o "herramientas": la función que se llamó
    system: str
    user: str
    respuesta: str = ""
    modelo: str = ""
    error: str = ""
    segundos: float = 0.0


class SinRespuestaGrabada(RuntimeError):
    """El código de hoy le pidió a la IA algo que la corrida grabada no le pidió."""


class RespuestaGrabadaConError(RuntimeError):
    """En la corrida grabada esta llamada falló; en la repetición falla igual."""


@dataclass
class Sesion:
    """Lo que se va anotando (al grabar) o lo que se va devolviendo (al repetir)."""

    modo: str  # "grabar" o "repetir"
    llamadas: list[Llamada] = field(default_factory=list)
    usadas: list[int] = field(default_factory=list)
    faltaron: list[tuple[str, str]] = field(default_factory=list)
    prompts_distintos: int = 0
    #: 09-12-2026 (P-295): lo que el quality gate no dejó pasar en este análisis.
    corridas_del_gate: list[dict] = field(default_factory=list)

    def responder(self, rol: str, tipo: str, system: str, user: str) -> tuple[str, str]:
        """La respuesta grabada para esta llamada, sin llamar a la IA.

        Se busca por papel, no por turno: si el código de hoy ya no hace el
        reintento, la respuesta del reintento no puede terminar contestando el
        refinamiento. Dentro del papel manda, en este orden:
          1. la llamada con el MISMO prompt: en una factura con varios códigos,
             cada sección se pide con el papel principal, y la respuesta de la
             sección 2 no puede terminar contestando la principal (revisión
             del 28-09);
          2. la misma función, en el orden en que se hicieron;
          3. la primera respuesta buena de ese papel (la principal que se grabó
             con los PDF sirve para la principal de texto).
        """
        pendientes = [
            (i, ll) for i, ll in enumerate(self.llamadas) if i not in self.usadas and ll.rol == rol
        ]
        elegida = next((i for i, ll in pendientes if ll.system == system and ll.user == user), None)
        if elegida is None:
            elegida = next((i for i, ll in pendientes if ll.tipo == tipo), None)
        if elegida is None:
            elegida = next((i for i, ll in pendientes if not ll.error), None)
        if elegida is None:
            self.faltaron.append((rol, tipo))
            raise SinRespuestaGrabada(
                f"la corrida grabada no tiene respuesta de la IA para la llamada «{rol}»"
            )
        self.usadas.append(elegida)
        grabada = self.llamadas[elegida]
        if grabada.system != system or grabada.user != user:
            self.prompts_distintos += 1
        if grabada.error:
            raise RespuestaGrabadaConError(grabada.error)
        return grabada.respuesta, grabada.modelo

    def sobrantes(self) -> list[Llamada]:
        return [ll for i, ll in enumerate(self.llamadas) if i not in self.usadas]


_SESION: contextvars.ContextVar[Optional[Sesion]] = contextvars.ContextVar(
    "grabadora_sesion", default=None
)
_ROL: contextvars.ContextVar[str] = contextvars.ContextVar("grabadora_rol", default=ROL_PRINCIPAL)
# Una llamada que se hace desde dentro de otra (el reintento interno de la de
# los PDF) no se anota aparte: la que cuenta es la que pidió el análisis.
_DENTRO: contextvars.ContextVar[bool] = contextvars.ContextVar("grabadora_dentro", default=False)


@contextlib.contextmanager
def rol_de_llamada(rol: str) -> Iterator[None]:
    """Marca el papel de las llamadas a la IA que se hagan dentro del bloque."""
    token = _ROL.set(rol)
    try:
        yield
    finally:
        _ROL.reset(token)


def llamada_grabable(tipo: str) -> Callable:
    """Decorador de las tres funciones de GlosaService que llaman a la IA."""

    def decorar(fn: Callable) -> Callable:
        @functools.wraps(fn)
        async def envoltura(servicio, *args, **kwargs):
            sesion = _SESION.get()
            if sesion is None or _DENTRO.get():
                return await fn(servicio, *args, **kwargs)
            system = str(kwargs.get("system", args[0] if args else "") or "")
            user = str(kwargs.get("user", args[1] if len(args) > 1 else "") or "")
            rol = _ROL.get()
            if sesion.modo == "repetir":
                return sesion.responder(rol, tipo, system, user)
            token = _DENTRO.set(True)
            inicio = time.monotonic()
            try:
                respuesta, modelo = await fn(servicio, *args, **kwargs)
            except Exception as e:
                sesion.llamadas.append(
                    Llamada(
                        rol,
                        tipo,
                        system,
                        user,
                        error=f"{type(e).__name__}: {e}"[:4000],
                        segundos=round(time.monotonic() - inicio, 2),
                    )
                )
                raise
            finally:
                _DENTRO.reset(token)
            sesion.llamadas.append(
                Llamada(
                    rol,
                    tipo,
                    system,
                    user,
                    respuesta=str(respuesta or ""),
                    modelo=str(modelo or ""),
                    segundos=round(time.monotonic() - inicio, 2),
                )
            )
            return respuesta, modelo

        return envoltura

    return decorar


def anotar_corrida_del_gate(estado: str, razones: list[str]) -> None:
    """Anota en la grabación de este análisis lo que el quality gate no dejó pasar.

    09-12-2026 (P-295, G-73). Yesid: «Que la medición diga en qué glosa salió cada cita
    frenada». La base del motor guarda cada corrida del gate (`quality_gate_runs`), pero
    sin la factura: el análisis corre antes de que la glosa se guarde. La grabación sí la
    tiene, así que aquí queda el estado y los motivos de cada corrida, y
    `tools/medir_quality_gate.py` los lee con la factura, el código y la entidad.
    Solo al grabar: una repetición no es una corrida de verdad.
    """
    sesion = _SESION.get()
    if sesion is None or sesion.modo != "grabar":
        return
    sesion.corridas_del_gate.append(
        {"estado": str(estado or ""), "razones": [str(r) for r in (razones or [])][:10]}
    )


def grabar_analisis(fn: Callable) -> Callable:
    """Decorador de GlosaService.analizar: graba la glosa al terminar bien.

    Lo que entró se copia ANTES de analizar, porque el análisis cambia `data`
    por el camino (la EPS que corrige el texto de la glosa, por ejemplo) y la
    repetición necesita lo que llegó, no lo que quedó. Un análisis que falla
    no se graba: no dejó escrito que repetir.
    """
    firma = inspect.signature(fn)

    @functools.wraps(fn)
    async def envoltura(servicio, *args, **kwargs):
        if _SESION.get() is not None or not grabacion_activa():
            return await fn(servicio, *args, **kwargs)
        try:
            entradas = _entradas_de(firma, servicio, args, kwargs)
        except Exception as e:  # noqa: BLE001 - la grabación nunca tumba el análisis
            logger.warning(f"[GRABADORA] no se pudo copiar lo que entró: {type(e).__name__}: {e}")
            return await fn(servicio, *args, **kwargs)
        sesion = Sesion(modo="grabar")
        token = _SESION.set(sesion)
        inicio = time.monotonic()
        try:
            resultado = await fn(servicio, *args, **kwargs)
        finally:
            _SESION.reset(token)
        if sesion.corridas_del_gate:
            # La repetición no lo lee (`argumentos_para_repetir` toma solo lo que entró).
            entradas["quality_gate"] = list(sesion.corridas_del_gate)
        _encolar(
            entradas, sesion.llamadas, foto_del_resultado(resultado), time.monotonic() - inicio
        )
        return resultado

    return envoltura


def foto_del_resultado(resultado: Any) -> Any:
    """El resultado tal como lo devolvió el análisis, aparte del que sigue su camino.

    02-12-2026. La grabación se escribe en un hilo aparte, y mientras tanto la pantalla
    de «Analizar glosa» le pone al mismo resultado sus avisos de los soportes («no se
    leyeron los folios de los soportes», lo que no se pudo leer del servidor…). Unas
    veces la grabación los alcanzaba y otras no, y la repetición, que corre solo el
    análisis, los daba por «ya no sale el aviso»: 7 de las 10 glosas del 02-12 salieron
    «CAMBIÓ» con el mismo escrito. La copia se toma aquí, al terminar el análisis."""
    try:
        if hasattr(resultado, "model_copy"):
            return resultado.model_copy(deep=True)
        return copy.deepcopy(resultado)
    except Exception as e:  # noqa: BLE001 - la grabación nunca tumba el análisis
        logger.warning(f"[GRABADORA] no se pudo copiar el resultado: {type(e).__name__}: {e}")
        return resultado


# La grabación se escribe en un hilo aparte y el análisis no la espera. Si la
# esperara, un corte de tiempo que llegue justo mientras se escribe (el lote de
# Salud Total le da 120 s a cada glosa) se llevaría un escrito ya terminado
# (revisión del 28-09). Un solo hilo: las escrituras van en fila y SQLite no se
# pelea consigo mismo. Al cerrar el motor, Python espera a que termine la fila.
_ESCRITOR = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="grabadora")
_PENDIENTES: set[concurrent.futures.Future] = set()
_CANDADO_PENDIENTES = threading.Lock()


def _encolar(entradas: dict, llamadas: list[Llamada], resultado: Any, segundos: float) -> None:
    try:
        futuro = _ESCRITOR.submit(guardar, entradas, list(llamadas), resultado, segundos)
    except Exception as e:  # noqa: BLE001 - la grabación nunca tumba el análisis
        logger.warning(f"[GRABADORA] la glosa no quedó grabada: {type(e).__name__}: {e}")
        return
    with _CANDADO_PENDIENTES:
        _PENDIENTES.add(futuro)

    def _listo(f: concurrent.futures.Future) -> None:
        with _CANDADO_PENDIENTES:
            _PENDIENTES.discard(f)

    futuro.add_done_callback(_listo)


def esperar_grabaciones(limite_segundos: float = 30.0) -> None:
    """Espera a que se escriban las grabaciones en fila (pruebas y herramientas)."""
    with _CANDADO_PENDIENTES:
        pendientes = list(_PENDIENTES)
    concurrent.futures.wait(pendientes, timeout=limite_segundos)


def _entradas_de(firma: inspect.Signature, servicio, args: tuple, kwargs: dict) -> dict:
    ligados = firma.bind(servicio, *args, **kwargs)
    ligados.apply_defaults()
    a = dict(ligados.arguments)
    data = a.get("data")
    if hasattr(data, "model_dump"):
        datos = data.model_dump(mode="json")
    else:
        datos = _a_json(dict(vars(data)))
    return {
        "data": datos,
        "clase_data": type(data).__name__,
        "contexto_pdf": str(a.get("contexto_pdf") or ""),
        "contratos_db": _a_json(a.get("contratos_db")),
        "few_shots": _a_json(list(a.get("few_shots") or [])),
        "info_tarifa": _a_json(a.get("info_tarifa")),
        "hint_gestor": str(a.get("hint_gestor") or ""),
        "pdfs": [(str(n), bytes(b)) for n, b in (a.get("pdfs_raw_para_multimodal") or [])],
        "banderas": {b: os.getenv(b, "") for b in BANDERAS},
    }


# ─── JSON que no pierde fechas ni decimales ──────────────────────────────────
# El contrato y la tarifa pueden traer fechas y decimales. Un JSON corriente los
# volvería texto y la repetición arrancaría con datos distintos a los que tuvo
# el análisis. Se marcan y se devuelven a su tipo al leer.


def _a_marcado(o: Any) -> Any:
    if isinstance(o, datetime):
        return {"__fechahora__": o.isoformat()}
    if isinstance(o, date):
        return {"__fecha__": o.isoformat()}
    if isinstance(o, Decimal):
        return {"__decimal__": str(o)}
    if isinstance(o, (bytes, bytearray)):
        return {"__bytes__": base64.b64encode(bytes(o)).decode("ascii")}
    if isinstance(o, tuple):
        return {"__tupla__": [_a_marcado(x) for x in o]}
    if isinstance(o, (set, frozenset)):
        return {"__conjunto__": [_a_marcado(x) for x in o]}
    if isinstance(o, dict):
        return {str(k): _a_marcado(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_a_marcado(x) for x in o]
    if o is None or isinstance(o, (str, int, float, bool)):
        return o
    if hasattr(o, "model_dump"):
        return _a_marcado(o.model_dump(mode="json"))
    return {"__texto__": str(o)}


def _de_marcado(o: Any) -> Any:
    if isinstance(o, list):
        return [_de_marcado(x) for x in o]
    if not isinstance(o, dict):
        return o
    if len(o) == 1:
        ((clave, valor),) = o.items()
        if clave == "__fechahora__":
            return datetime.fromisoformat(valor)
        if clave == "__fecha__":
            return date.fromisoformat(valor)
        if clave == "__decimal__":
            return Decimal(valor)
        if clave == "__bytes__":
            return base64.b64decode(valor)
        if clave == "__tupla__":
            return tuple(_de_marcado(x) for x in valor)
        if clave == "__conjunto__":
            return {_de_marcado(x) for x in valor}
        if clave == "__texto__":
            return valor
    return {k: _de_marcado(v) for k, v in o.items()}


def _a_json(o: Any) -> Any:
    """Copia desligada del objeto original, lista para guardar."""
    return None if o is None else _a_marcado(o)


def _comprimir(o: Any) -> bytes:
    return zlib.compress(json.dumps(o, ensure_ascii=False).encode("utf-8"), 6)


def _descomprimir(b: bytes) -> Any:
    return json.loads(zlib.decompress(b).decode("utf-8"))


# ─── El archivo ──────────────────────────────────────────────────────────────

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS glosa_grabada (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    creado_en TEXT NOT NULL,
    version_motor TEXT,
    factura TEXT,
    factura_digitos TEXT,
    codigo_glosa TEXT,
    eps TEXT,
    modelo_ia TEXT,
    segundos REAL,
    entradas BLOB NOT NULL,
    llamadas BLOB NOT NULL,
    resultado BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_glosa_grabada_creado ON glosa_grabada (creado_en);
CREATE INDEX IF NOT EXISTS ix_glosa_grabada_factura ON glosa_grabada (factura_digitos);
CREATE TABLE IF NOT EXISTS pdf_grabado (
    sha256 TEXT PRIMARY KEY,
    nombre TEXT,
    tamano INTEGER,
    datos BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS glosa_pdf (
    glosa_id INTEGER NOT NULL,
    orden INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    nombre TEXT,
    PRIMARY KEY (glosa_id, orden)
);
"""


@contextlib.contextmanager
def _conexion(ruta: Path) -> Iterator[sqlite3.Connection]:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(ruta), timeout=30)
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript(_ESQUEMA)
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def _version_del_motor() -> str:
    from app.core.version import commit_del_repo

    return (os.getenv("RENDER_GIT_COMMIT") or os.getenv("GIT_COMMIT") or commit_del_repo())[:12]


def guardar(
    entradas: dict,
    llamadas: list[Llamada],
    resultado: Any,
    segundos: float = 0.0,
    ruta: Optional[Path] = None,
) -> Optional[int]:
    """Guarda una glosa analizada. Devuelve su número, o None si no se pudo.

    Nunca lanza: una grabación que falla no puede quitarle el escrito a nadie.
    """
    try:
        ruta = ruta or ruta_grabaciones()
        if hasattr(resultado, "model_dump"):
            res = resultado.model_dump(mode="json")
        else:
            res = _a_json(resultado)
        tope_pdf = TOPE_PDF_MB * 1024 * 1024
        pdfs = entradas.get("pdfs") or []
        ent = {k: v for k, v in entradas.items() if k != "pdfs"}
        ent["pdfs"] = [
            {
                "nombre": nombre,
                "tamano": len(datos),
                "sha256": hashlib.sha256(datos).hexdigest(),
                "guardado": len(datos) <= tope_pdf,
            }
            for nombre, datos in pdfs
        ]
        data = ent.get("data") or {}
        with _conexion(ruta) as con:
            cur = con.execute(
                "INSERT INTO glosa_grabada (creado_en, version_motor, factura, factura_digitos, "
                "codigo_glosa, eps, modelo_ia, segundos, entradas, llamadas, resultado) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    _version_del_motor(),
                    str(data.get("numero_factura") or ""),
                    digitos_de_factura(str(data.get("numero_factura") or "")),
                    str(res.get("codigo_glosa") or "") if isinstance(res, dict) else "",
                    str(data.get("eps") or ""),
                    str(res.get("modelo_ia") or "") if isinstance(res, dict) else "",
                    round(float(segundos or 0.0), 2),
                    _comprimir(ent),
                    _comprimir([asdict(ll) for ll in llamadas]),
                    _comprimir(res),
                ),
            )
            glosa_id = int(cur.lastrowid)
            for orden, ((nombre, datos), meta) in enumerate(zip(pdfs, ent["pdfs"], strict=True)):
                if not meta["guardado"]:
                    continue
                con.execute(
                    "INSERT OR IGNORE INTO pdf_grabado (sha256, nombre, tamano, datos) "
                    "VALUES (?, ?, ?, ?)",
                    (meta["sha256"], nombre, len(datos), zlib.compress(datos, 6)),
                )
                con.execute(
                    "INSERT INTO glosa_pdf (glosa_id, orden, sha256, nombre) VALUES (?, ?, ?, ?)",
                    (glosa_id, orden, meta["sha256"], nombre),
                )
            _purgar_si_toca(con)
        return glosa_id
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[GRABADORA] no se pudo grabar la glosa: {type(e).__name__}: {e}")
        return None


_ULTIMA_PURGA: Optional[float] = None
_CANDADO_PURGA = threading.Lock()


def _purgar_si_toca(con: sqlite3.Connection, forzar: bool = False) -> None:
    """Lo viejo se va; y si el archivo pasa del tope, lo más viejo primero.

    Corre como mucho cada 10 minutos por proceso: con decenas de glosas por
    lote no tiene sentido barrer el archivo en cada una.
    """
    global _ULTIMA_PURGA
    with _CANDADO_PURGA:
        if not forzar and _ULTIMA_PURGA is not None and time.monotonic() - _ULTIMA_PURGA < 600:
            return
        _ULTIMA_PURGA = time.monotonic()
    dias = _entero_del_entorno("GLOSA_GRABACIONES_DIAS", DIAS_POR_DEFECTO)
    limite = (datetime.now(timezone.utc) - timedelta(days=dias)).isoformat(timespec="seconds")
    con.execute("DELETE FROM glosa_grabada WHERE creado_en < ?", (limite,))
    tope = _entero_del_entorno("GLOSA_GRABACIONES_MAX_MB", TOPE_MB_POR_DEFECTO) * 1024 * 1024
    while _bytes_guardados(con) > tope:
        total = con.execute("SELECT COUNT(*) FROM glosa_grabada").fetchone()[0]
        if total <= 1:
            break
        con.execute(
            "DELETE FROM glosa_grabada WHERE id IN "
            "(SELECT id FROM glosa_grabada ORDER BY id LIMIT ?)",
            (max(1, total // 20),),
        )
        con.execute("DELETE FROM glosa_pdf WHERE glosa_id NOT IN (SELECT id FROM glosa_grabada)")
        con.execute("DELETE FROM pdf_grabado WHERE sha256 NOT IN (SELECT sha256 FROM glosa_pdf)")
    con.execute("DELETE FROM glosa_pdf WHERE glosa_id NOT IN (SELECT id FROM glosa_grabada)")
    con.execute("DELETE FROM pdf_grabado WHERE sha256 NOT IN (SELECT sha256 FROM glosa_pdf)")


def _bytes_guardados(con: sqlite3.Connection) -> int:
    glosas = con.execute(
        "SELECT COALESCE(SUM(LENGTH(entradas) + LENGTH(llamadas) + LENGTH(resultado)), 0) "
        "FROM glosa_grabada"
    ).fetchone()[0]
    pdfs = con.execute("SELECT COALESCE(SUM(LENGTH(datos)), 0) FROM pdf_grabado").fetchone()[0]
    return int(glosas) + int(pdfs)


# ─── Leer lo grabado ─────────────────────────────────────────────────────────


@dataclass
class GlosaGrabada:
    id: int
    creado_en: str
    version_motor: str
    factura: str
    codigo_glosa: str
    eps: str
    modelo_ia: str
    entradas: dict
    llamadas: list[Llamada]
    resultado: dict


def digitos_de_factura(factura: str) -> str:
    """HUS0000538275, HUS538275 y 538275 son la misma factura."""
    return re.sub(r"\D", "", factura or "").lstrip("0") or (factura or "").strip().upper()


def buscar(
    ruta: Optional[Path] = None,
    *,
    factura: str = "",
    codigo: str = "",
    desde: str = "",
    ultimas: int = 0,
) -> list[int]:
    """Los números de las glosas grabadas que cumplen el filtro, de la más vieja a la más nueva.

    Se devuelven solo los números y cada una se carga aparte (`cargar`): una
    glosa grabada pesa cientos de KB sin comprimir, y cargar mil de una vez se
    comería la memoria del PC que atiende a los auditores.
    """
    ruta = ruta or ruta_grabaciones()
    if not ruta.is_file():
        return []
    condiciones, valores = [], []
    if factura:
        # Igual, no «contiene»: la 538275 no puede traer también la 1538275.
        condiciones.append("factura_digitos = ?")
        valores.append(digitos_de_factura(factura))
    if codigo:
        condiciones.append("UPPER(codigo_glosa) = ?")
        valores.append(codigo.strip().upper())
    if desde:
        condiciones.append("creado_en >= ?")
        valores.append(desde)
    donde = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
    with _conexion(ruta) as con:
        ids = [
            f[0] for f in con.execute(f"SELECT id FROM glosa_grabada {donde} ORDER BY id", valores)
        ]
    return ids[-ultimas:] if ultimas else ids


def cargar(glosa_id: int, ruta: Optional[Path] = None) -> Optional[GlosaGrabada]:
    """Una glosa grabada completa, o None si ya no está (la purga se la llevó)."""
    ruta = ruta or ruta_grabaciones()
    with _conexion(ruta) as con:
        f = con.execute(
            "SELECT id, creado_en, version_motor, factura, codigo_glosa, eps, modelo_ia, "
            "entradas, llamadas, resultado FROM glosa_grabada WHERE id = ?",
            (glosa_id,),
        ).fetchone()
    if f is None:
        return None
    return GlosaGrabada(
        id=f[0],
        creado_en=f[1] or "",
        version_motor=f[2] or "",
        factura=f[3] or "",
        codigo_glosa=f[4] or "",
        eps=f[5] or "",
        modelo_ia=f[6] or "",
        entradas=_de_marcado(_descomprimir(f[7])),
        llamadas=[Llamada(**ll) for ll in _descomprimir(f[8])],
        resultado=_descomprimir(f[9]),
    )


def pdfs_de(glosa_id: int, ruta: Optional[Path] = None) -> list[tuple[str, bytes]]:
    """Los PDF subidos con esa glosa, en el orden y con el nombre con que llegaron.

    El contenido se guarda una sola vez aunque llegue con varias glosas, pero
    el nombre es el de cada glosa: el escrito puede citar el archivo por su
    nombre, y con el de otra glosa la repetición diría que cambió.
    """
    ruta = ruta or ruta_grabaciones()
    with _conexion(ruta) as con:
        filas = con.execute(
            "SELECT g.nombre, p.datos FROM glosa_pdf g JOIN pdf_grabado p ON p.sha256 = g.sha256 "
            "WHERE g.glosa_id = ? ORDER BY g.orden",
            (glosa_id,),
        ).fetchall()
    return [(nombre, zlib.decompress(datos)) for nombre, datos in filas]


def contar(ruta: Optional[Path] = None) -> dict:
    """Cuántas glosas hay grabadas, desde cuándo y cuánto pesan."""
    ruta = ruta or ruta_grabaciones()
    if not ruta.is_file():
        return {"glosas": 0, "desde": "", "hasta": "", "megas": 0.0}
    with _conexion(ruta) as con:
        n, desde, hasta = con.execute(
            "SELECT COUNT(*), MIN(creado_en), MAX(creado_en) FROM glosa_grabada"
        ).fetchone()
        megas = _bytes_guardados(con) / (1024 * 1024)
    return {"glosas": n, "desde": desde or "", "hasta": hasta or "", "megas": round(megas, 1)}


# ─── Repetir ─────────────────────────────────────────────────────────────────


def argumentos_para_repetir(grabada: GlosaGrabada, pdfs: list[tuple[str, bytes]]) -> dict:
    """Los argumentos de GlosaService.analizar, como llegaron la primera vez."""
    e = grabada.entradas
    if e.get("clase_data") == "GlosaInput":
        from app.models.schemas import GlosaInput

        data: Any = GlosaInput.model_validate(e.get("data") or {})
    else:
        data = SimpleNamespace(**(e.get("data") or {}))
    return {
        "data": data,
        "contexto_pdf": e.get("contexto_pdf") or "",
        "contratos_db": e.get("contratos_db"),
        "few_shots": e.get("few_shots"),
        "info_tarifa": e.get("info_tarifa"),
        "hint_gestor": e.get("hint_gestor") or "",
        "pdfs_raw_para_multimodal": pdfs or None,
    }


def repitiendo_una_grabada() -> bool:
    """¿Este análisis es la repetición de una glosa grabada, sin la IA de verdad?

    02-12-2026 (F6): las corridas del quality gate se guardan en la base del motor
    para medir la semana de prueba, y una repetición no es una corrida de verdad.
    """
    sesion = _SESION.get()
    return sesion is not None and sesion.modo == "repetir"


@contextlib.contextmanager
def repitiendo(llamadas: list[Llamada]) -> Iterator[Sesion]:
    """Dentro del bloque, toda llamada a la IA recibe la respuesta grabada."""
    sesion = Sesion(modo="repetir", llamadas=list(llamadas))
    token = _SESION.set(sesion)
    try:
        yield sesion
    finally:
        _SESION.reset(token)
