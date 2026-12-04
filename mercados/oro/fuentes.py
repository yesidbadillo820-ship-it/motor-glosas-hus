"""De dónde salen los datos, cómo se bajan y qué se hace cuando fallan.

Todas las fuentes son públicas y gratuitas, sin clave:

=================  ===============================  ==========================
Qué                Fuente                           Código
=================  ===============================  ==========================
Oro (precio)       Yahoo — futuro COMEX continuo    ``GC=F``
Dólar (DXY)        Yahoo — índice ICE del dólar     ``DX-Y.NYB``
Tasa real 10 años  FRED (Reserva Federal de St.     ``DFII10``
                   Louis) — bonos TIPS
Inflación esperada FRED                             ``T10YIE``
Tasa 10 años       FRED                             ``DGS10``
Tasa de la Fed     FRED                             ``DFF``
VIX (miedo)        FRED                             ``VIXCLS``
S&P 500            FRED (últimos 10 años)           ``SP500``
Inflación (IPC)    FRED — mensual                   ``CPIAUCSL``
Especuladores      CFTC — informe semanal (COT)     ``088691``
=================  ===============================  ==========================

Tres reglas, cada una con su porqué:

1. **Cada descarga se guarda** (fuera del repositorio). Si mañana la red se
   cae, el bot trabaja con la última copia **y dice de qué fecha es**, en vez
   de fallar o, peor, de mostrar datos viejos como si fueran de hoy.
2. **Nada se arregla a escondidas.** Una sesión sin precio se descarta; una
   cuyo cierre quedó fuera del máximo-mínimo publicado se ajusta solo con los
   precios que la misma fuente publicó. En los dos casos el informe dice
   cuántas sesiones fueron y por qué. (Con el histórico real del oro: el 27 %
   de las sesiones de 2003 a 2008 traen ese desfase, y desde 2009 menos del
   1 %. Por eso lo que depende del máximo-mínimo se mide desde 2009.)
3. **La sesión de hoy, si el mercado no ha cerrado, no entra en las cuentas.**
   Sus precios todavía se están moviendo; se muestra aparte como «en curso».

Sobre cómo se presenta el programa ante cada servidor (comprobado el
19-11-2026): Yahoo contesta «429, demasiadas solicitudes» si no se presenta
como navegador; FRED, al revés, cuelga la conexión 30 segundos y la corta si se
presenta como navegador o con un nombre propio, y contesta en 0,1 segundos con
la identificación normal de Python. Por eso cada fuente lleva la suya.
"""

from __future__ import annotations

import csv
import io
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta, timezone, tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ..datos import ArchivoIlegible, leer_texto
from ..dominio import Vela
from .series import Serie, ordenar

#: Yahoo exige que el programa se presente como navegador.
AGENTE_YAHOO = "Mozilla/5.0"

#: El histórico se pide desde el 1 de enero de 2000 (el futuro del oro en
#: Yahoo arranca en agosto de 2000).
DESDE_YAHOO = 946684800

#: Cuántas semanas del informe de la CFTC se piden (unos 11 años).
SEMANAS_CFTC = 600

#: Una copia guardada vale este tiempo; después se vuelve a bajar.
HORAS_DE_VIGENCIA = 12

#: La sesión diaria del oro (CME) y la del índice dólar (ICE) terminan a las
#: 5 p. m. de Nueva York. Antes de esa hora, la vela del día no ha cerrado.
HORA_DE_CIERRE = 17

ESPERA_SEGUNDOS = 30
INTENTOS = 2


def _es(x: float) -> str:
    """Un precio a la colombiana: 3.629,00."""
    return f"{x:,.2f}".replace(",", "§").replace(".", ",").replace("§", ".")


class FuenteCaida(Exception):
    """Una fuente no contestó y no había copia guardada. El mensaje dice cuál."""


@dataclass(frozen=True)
class Fuente:
    clave: str
    nombre: str
    unidad: str
    tipo: str  # "yahoo" | "fred" | "cftc"
    codigo: str
    que_es: str

    @property
    def etiqueta(self) -> str:
        return f"{self.tipo.upper() if self.tipo != 'yahoo' else 'Yahoo'} {self.codigo}"

    def url(self, ahora: datetime) -> str:
        if self.tipo == "yahoo":
            simbolo = urllib.parse.quote(self.codigo, safe="")
            return (
                f"https://query2.finance.yahoo.com/v8/finance/chart/{simbolo}"
                f"?period1={DESDE_YAHOO}&period2={int(ahora.timestamp())}&interval=1d"
            )
        if self.tipo == "fred":
            return f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={self.codigo}"
        if self.tipo == "cftc":
            consulta = urllib.parse.urlencode(
                {
                    "cftc_contract_market_code": self.codigo,
                    "$order": "report_date_as_yyyy_mm_dd DESC",
                    "$limit": str(SEMANAS_CFTC),
                }
            )
            return f"https://publicreporting.cftc.gov/resource/72hh-3qpy.json?{consulta}"
        raise ValueError(f"tipo de fuente desconocido: {self.tipo}")

    @property
    def agente(self) -> str | None:
        return AGENTE_YAHOO if self.tipo == "yahoo" else None


CATALOGO: tuple[Fuente, ...] = (
    Fuente(
        "oro",
        "Oro (futuro COMEX)",
        "USD/onza",
        "yahoo",
        "GC=F",
        "El contrato de futuros del oro más cercano, en la bolsa COMEX de Nueva "
        "York. Se mueve casi igual que el XAU/USD de las plataformas.",
    ),
    Fuente(
        "dolar",
        "Índice dólar (DXY)",
        "puntos",
        "yahoo",
        "DX-Y.NYB",
        "El dólar contra seis monedas grandes (euro, yen, libra…). Si sube, el "
        "dólar está más fuerte.",
    ),
    Fuente(
        "tasa_real",
        "Tasa real a 10 años",
        "%",
        "fred",
        "DFII10",
        "Lo que paga un bono del Tesoro protegido contra la inflación (TIPS). Es "
        "el «costo de oportunidad» del oro, que no paga intereses.",
    ),
    Fuente(
        "inflacion_esperada",
        "Inflación esperada a 10 años",
        "%",
        "fred",
        "T10YIE",
        "La inflación que el mercado de bonos espera para los próximos 10 años.",
    ),
    Fuente(
        "tasa_10a",
        "Tasa del Tesoro a 10 años",
        "%",
        "fred",
        "DGS10",
        "Lo que paga el bono del Tesoro de EE. UU. a 10 años (tasa nominal).",
    ),
    Fuente(
        "tasa_fed",
        "Tasa de la Reserva Federal",
        "%",
        "fred",
        "DFF",
        "La tasa de interés de un día que fija la Reserva Federal.",
    ),
    Fuente(
        "vix",
        "VIX (miedo en la bolsa)",
        "puntos",
        "fred",
        "VIXCLS",
        "Cuánto movimiento espera el mercado en el S&P 500. Por encima de 30 se habla de pánico.",
    ),
    Fuente(
        "sp500",
        "S&P 500 (bolsa de EE. UU.)",
        "puntos",
        "fred",
        "SP500",
        "Las 500 empresas más grandes de EE. UU. FRED publica solo los últimos 10 años.",
    ),
    Fuente(
        "ipc",
        "Inflación de EE. UU. (IPC)",
        "índice",
        "fred",
        "CPIAUCSL",
        "El índice de precios al consumidor, mensual. Sirve para pasar el precio "
        "del oro a dólares de hoy.",
    ),
    Fuente(
        "cftc",
        "Fondos especulativos en el oro (CFTC)",
        "contratos",
        "cftc",
        "088691",
        "El informe semanal de la CFTC: cuántos contratos de oro tienen los "
        "fondos (managed money) comprados y vendidos.",
    ),
)

POR_CLAVE = {f.clave: f for f in CATALOGO}


# ------------------------------------------------------------------ descarga
Bajador = Callable[[str, "str | None"], bytes]


def bajar(
    url: str, agente: str | None = None, dormir: Callable[[float], None] = time.sleep
) -> bytes:
    """Baja una URL con reintentos. Si no puede, lanza FuenteCaida con el motivo."""
    cabeceras = {"Accept": "*/*"}
    if agente:
        cabeceras["User-Agent"] = agente
    motivo = "sin respuesta"
    for intento in range(1, INTENTOS + 1):
        try:
            peticion = urllib.request.Request(url, headers=cabeceras)
            with urllib.request.urlopen(peticion, timeout=ESPERA_SEGUNDOS) as respuesta:
                return respuesta.read()
        except urllib.error.HTTPError as error:
            motivo = f"contestó {error.code}"
            if error.code not in (429, 500, 502, 503, 504):
                break
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            motivo = f"no contestó ({type(error).__name__})"
        if intento < INTENTOS:
            dormir(2.0 * intento)
    raise FuenteCaida(motivo)


def carpeta_cache() -> Path:
    """Dónde se guardan las copias. Fuera del repositorio, a propósito.

    El autodespliegue del PC de cartera deja el repositorio igual a GitHub
    (``git reset --hard``): lo que se guarde ahí no está a salvo.
    """
    elegida = os.environ.get("MERCADOS_ORO_CACHE")
    if elegida:
        return Path(elegida)
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return base / "MercadosOro" / "cache"
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "mercados-oro"


@dataclass
class Descarga:
    fuente: Fuente
    contenido: bytes
    origen: str  # "red" | "copia guardada"
    fecha: datetime
    url: str
    aviso: str | None = None


def obtener(
    fuente: Fuente,
    ahora: datetime,
    cache: Path | None = None,
    forzar: bool = False,
    sin_red: bool = False,
    bajador: Callable[..., bytes] = bajar,
) -> Descarga:
    """La copia guardada si está vigente; si no, la red; si la red falla, la copia.

    Si no hay ni red ni copia, lanza FuenteCaida con un mensaje que dice qué
    fuente fue y qué contestó.
    """
    cache = cache or carpeta_cache()
    archivo = cache / f"{fuente.clave}.dat"
    meta = cache / f"{fuente.clave}.json"
    guardada = _leer_copia(archivo, meta)

    if guardada and not forzar:
        contenido, cuando, url = guardada
        if sin_red or ahora - cuando < timedelta(hours=HORAS_DE_VIGENCIA):
            aviso = (
                f"{fuente.nombre}: sin red, se usó la copia guardada del {cuando.astimezone():%d-%m-%Y %H:%M}."
                if sin_red and ahora - cuando >= timedelta(hours=HORAS_DE_VIGENCIA)
                else None
            )
            return Descarga(fuente, contenido, "copia guardada", cuando, url, aviso)
    if sin_red:
        raise FuenteCaida(f"{fuente.nombre}: se pidió trabajar sin red y no hay copia guardada.")

    url = fuente.url(ahora)
    try:
        contenido = bajador(url, fuente.agente)
    except FuenteCaida as error:
        if guardada:
            contenido, cuando, url_vieja = guardada
            return Descarga(
                fuente,
                contenido,
                "copia guardada",
                cuando,
                url_vieja,
                f"{fuente.nombre} ({fuente.etiqueta}) {error}; se usó la copia guardada "
                f"del {cuando.astimezone():%d-%m-%Y %H:%M}.",
            )
        raise FuenteCaida(
            f"{fuente.nombre} ({fuente.etiqueta}) {error} y no hay copia guardada.\n"
            f"Dirección: {url}"
        ) from error

    cache.mkdir(parents=True, exist_ok=True)
    archivo.write_bytes(contenido)
    meta.write_text(
        json.dumps({"fecha": ahora.isoformat(), "url": url}, ensure_ascii=False), encoding="utf-8"
    )
    return Descarga(fuente, contenido, "red", ahora, url)


def _leer_copia(archivo: Path, meta: Path) -> tuple[bytes, datetime, str] | None:
    try:
        datos = json.loads(meta.read_text(encoding="utf-8"))
        cuando = datetime.fromisoformat(datos["fecha"])
        if cuando.tzinfo is None:
            cuando = cuando.replace(tzinfo=UTC)
        return archivo.read_bytes(), cuando, datos.get("url", "")
    except (OSError, ValueError, KeyError):
        return None


# ------------------------------------------------------------------ lectura
@dataclass
class Velas:
    """Lo que salió de una fuente de precios, con lo que se descartó y por qué.

    `en_curso` es (fecha, último precio) de la sesión que todavía no cierra.
    """

    velas: list[Vela]
    en_curso: tuple[date, float] | None = None
    avisos: list[str] = field(default_factory=list)


def zona_de_la_bolsa(meta: dict) -> tuple[tzinfo, str | None]:
    """La hora de la bolsa con su horario de verano, y un aviso si no se pudo usar.

    Yahoo marca cada vela diaria a la medianoche de Nueva York: 05:00 UTC en
    invierno y 04:00 UTC en verano. ``gmtoffset`` es el desfase de HOY, no el
    de cada fecha: con el de invierno (−5 h), las marcas de verano caían a las
    11 de la noche del día anterior. Así, de marzo a noviembre cada vela salía
    con la fecha del día anterior y la sesión abierta entraba a las cuentas
    como si hubiera cerrado (comprobado el 23-11-2026: 800 sesiones del oro con
    fecha de domingo desde el año 2000, unas 30 por año).
    """
    nombre = meta.get("exchangeTimezoneName")
    fija = timezone(timedelta(seconds=int(meta.get("gmtoffset") or 0)))
    if not nombre:
        return fija, None
    try:
        return ZoneInfo(nombre), None
    except (ZoneInfoNotFoundError, ValueError):
        return fija, (
            f"no se encontró la zona horaria «{nombre}»; en horario de verano las fechas pueden "
            "quedar corridas un día"
        )


def velas_de_yahoo(contenido: bytes, nombre: str, ahora: datetime) -> Velas:
    """Convierte la respuesta de Yahoo en velas diarias, descartando lo dañado.

    La sesión de hoy, mientras el mercado está abierto, Yahoo la manda a medio
    armar: el 19-11-2026 traía la apertura del día anterior (3.855,2) por
    encima del máximo del día (3.759,5). No es un error del archivo, es una
    vela que no ha terminado: se aparta como «en curso» y solo se muestra su
    último precio.

    La fecha de cada vela es la de la bolsa, con su horario de verano
    (``zona_de_la_bolsa``).

    Antes de las 5 p. m. de Nueva York (``HORA_DE_CIERRE``) la vela del día
    siempre va aparte, diga lo que diga Yahoo de su horario. El 26-11-2026
    (Acción de Gracias, feriado en EE. UU.) Yahoo dejó como sesión vigente la
    del día anterior, que terminaba a las 23:59 del 25. Así, a las 10:17 de la
    mañana, la vela del 26 entró a las cuentas como si hubiera cerrado, con
    3.601,50 de «cierre».
    """
    try:
        datos = json.loads(contenido)
        resultado = datos["chart"]["result"][0]
        marcas = resultado.get("timestamp") or []
        precios = resultado["indicators"]["quote"][0]
        meta = resultado.get("meta", {})
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise FuenteCaida(f"{nombre}: Yahoo devolvió algo que no se entiende ({error}).") from error

    zona, aviso_zona = zona_de_la_bolsa(meta)
    ahora_bolsa = ahora.astimezone(zona)
    hoy_local = ahora_bolsa.date()
    fin_sesion = ((meta.get("currentTradingPeriod") or {}).get("regular") or {}).get("end")
    abierta = (
        fin_sesion is None
        or ahora.timestamp() < float(fin_sesion)
        or ahora_bolsa.hour < HORA_DE_CIERRE
    )

    vacio = [None] * len(marcas)
    por_fecha: dict[date, Vela] = {}
    sin_precio = 0
    ampliadas: dict[int, int] = {}
    en_curso: tuple[date, float] | None = None
    for i, marca in enumerate(marcas):
        fila = [(precios.get(k) or vacio)[i] for k in ("open", "high", "low", "close")]
        fecha = datetime.fromtimestamp(marca, tz=zona).date()
        if fecha == hoy_local and abierta:
            cierre = fila[3]
            if cierre is not None and cierre > 0:
                en_curso = (fecha, float(cierre))
            continue
        if any(v is None or v <= 0 for v in fila):
            sin_precio += 1
            continue
        apertura, maximo, minimo, cierre = (float(v) for v in fila)
        if not (minimo <= min(apertura, cierre) and max(apertura, cierre) <= maximo):
            # El cierre del futuro es el precio de liquidación de la bolsa y el
            # máximo-mínimo de Yahoo sale de otro horario: a veces no lo
            # contiene. Se amplía el rango hasta los precios publicados (nada
            # inventado) y se cuenta, para decirlo en el informe.
            maximo, minimo = max(maximo, apertura, cierre), min(minimo, apertura, cierre)
            ampliadas[fecha.year] = ampliadas.get(fecha.year, 0) + 1
        por_fecha[fecha] = Vela(
            fecha, apertura, maximo, minimo, cierre, volumen=(precios.get("volume") or vacio)[i]
        )

    avisos = [f"{nombre}: {aviso_zona}."] if aviso_zona else []
    if sin_precio:
        avisos.append(
            f"{nombre}: {sin_precio} "
            + (
                "sesión vino sin precio y se descartó."
                if sin_precio == 1
                else "sesiones vinieron sin precio y se descartaron."
            )
        )
    if ampliadas:
        total = sum(ampliadas.values())
        anios = ", ".join(f"{a}: {n}" for a, n in sorted(ampliadas.items()))
        avisos.append(
            f"{nombre}: en {total} sesiones el cierre quedó fuera del máximo-mínimo que "
            f"publica Yahoo; se amplió el rango hasta el cierre (por año: {anios})."
        )
    if en_curso:
        avisos.append(
            f"{nombre}: la sesión del {en_curso[0]:%d-%m-%Y} sigue abierta; su último precio "
            f"({_es(en_curso[1])}) se muestra aparte y no entra en las cuentas."
        )
    return Velas(sorted(por_fecha.values(), key=lambda v: v.fecha), en_curso, avisos)


def puntos_de_fred(contenido: bytes, nombre: str) -> list[tuple[date, float]]:
    """Lee el CSV de FRED. Los días sin dato vienen con «.» o vacíos y se saltan."""
    texto = contenido.decode("utf-8-sig", errors="replace")
    filas = list(csv.reader(io.StringIO(texto)))
    if len(filas) < 2 or len(filas[0]) < 2:
        raise FuenteCaida(f"{nombre}: FRED devolvió un archivo vacío o sin columnas.")
    puntos = []
    for fila in filas[1:]:
        if len(fila) < 2 or not fila[1].strip() or fila[1].strip() == ".":
            continue
        try:
            puntos.append((date.fromisoformat(fila[0].strip()), float(fila[1])))
        except ValueError:
            continue
    if not puntos:
        raise FuenteCaida(f"{nombre}: FRED no trajo ningún dato.")
    return list(ordenar(puntos))


@dataclass(frozen=True)
class SemanaCOT:
    """Una semana del informe de la CFTC para el oro de COMEX."""

    fecha: date
    interes_abierto: int
    fondos_largos: int
    fondos_cortos: int
    productores_largos: int
    productores_cortos: int

    @property
    def fondos_neto(self) -> int:
        return self.fondos_largos - self.fondos_cortos

    @property
    def fondos_neto_pct(self) -> float:
        return 100.0 * self.fondos_neto / self.interes_abierto if self.interes_abierto else 0.0


def semanas_de_cftc(contenido: bytes) -> list[SemanaCOT]:
    try:
        filas = json.loads(contenido)
    except ValueError as error:
        raise FuenteCaida(f"CFTC devolvió algo que no se entiende ({error}).") from error
    if not isinstance(filas, list):
        raise FuenteCaida("CFTC devolvió algo que no es la lista de semanas.")
    semanas = []
    for f in filas:
        try:
            semanas.append(
                SemanaCOT(
                    fecha=date.fromisoformat(str(f["report_date_as_yyyy_mm_dd"])[:10]),
                    interes_abierto=int(float(f["open_interest_all"])),
                    fondos_largos=int(float(f["m_money_positions_long_all"])),
                    fondos_cortos=int(float(f["m_money_positions_short_all"])),
                    productores_largos=int(float(f.get("prod_merc_positions_long", 0))),
                    productores_cortos=int(float(f.get("prod_merc_positions_short", 0))),
                )
            )
        except (KeyError, ValueError, TypeError):
            continue
    if not semanas:
        raise FuenteCaida("CFTC no trajo ninguna semana del oro (código 088691).")
    return sorted({s.fecha: s for s in semanas}.values(), key=lambda s: s.fecha)


# ------------------------------------------------------- el CSV del bróker
def velas_de_csv(ruta: str | Path) -> Velas:
    """El histórico que el auditor exporta de su plataforma (MetaTrader, TradingView…).

    Además de lo que ya lee el módulo de velas, entiende el CSV de MetaTrader 4,
    que viene **sin cabecera** («2026.11.19,00:00,3855.2,…»), y junta en una
    vela diaria un histórico por horas: el bot trabaja con sesiones diarias.
    """
    ruta = Path(ruta)
    try:
        texto = ruta.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as error:
        raise ArchivoIlegible(f"No se pudo abrir {ruta}: {error}") from error
    avisos = []
    try:
        velas = leer_texto(texto, origen=str(ruta))
    except ArchivoIlegible as original:
        if not _es_metatrader_4(texto):
            # El error que se muestra es el del lector, que dice qué columna
            # faltó; no el de este segundo intento.
            raise original from None
        velas = leer_texto("Date,Time,Open,High,Low,Close,Volume\n" + texto, origen=str(ruta))
        avisos.append(f"{ruta.name}: se leyó como CSV de MetaTrader 4 (sin cabecera).")
    diarias, juntadas = a_diario(velas)
    if juntadas:
        avisos.append(
            f"{ruta.name}: el archivo trae varias velas por día; se juntaron en "
            f"{len(diarias)} sesiones diarias."
        )
    return Velas(diarias, None, avisos)


def _es_metatrader_4(texto: str) -> bool:
    """¿La primera fila es «2026.11.19,00:00,precio,…» (MetaTrader 4, sin cabecera)?"""
    primera = texto.strip().splitlines()[0] if texto.strip() else ""
    campos = primera.split(",") if primera.count(",") >= 5 else primera.split("\t")
    if len(campos) < 6:
        return False
    try:
        datetime.strptime(campos[0].strip(), "%Y.%m.%d")
    except ValueError:
        return False
    return True


def a_diario(velas: Sequence[Vela]) -> tuple[list[Vela], bool]:
    """Junta las velas de un mismo día (en el orden del archivo) en una diaria."""
    grupos: dict[date, list[Vela]] = {}
    for v in velas:
        grupos.setdefault(v.fecha, []).append(v)
    if all(len(g) == 1 for g in grupos.values()):
        return list(velas), False
    diarias = []
    for fecha in sorted(grupos):
        g = grupos[fecha]
        volumenes = [v.volumen for v in g if v.volumen is not None]
        diarias.append(
            Vela(
                fecha,
                g[0].apertura,
                max(v.maximo for v in g),
                min(v.minimo for v in g),
                g[-1].cierre,
                sum(volumenes) if len(volumenes) == len(g) else None,
            )
        )
    return diarias, True


# ------------------------------------------------------------ todo junto
@dataclass
class DatosOro:
    """Todo lo que el bot necesita, ya leído, con la traza de cada fuente."""

    oro: list[Vela]
    oro_en_curso: tuple[date, float] | None
    series: dict[str, Serie]
    cot: list[SemanaCOT]
    origen_oro: str
    trazas: list[dict]
    avisos: list[str]
    faltantes: list[str]


def cargar(
    ahora: datetime,
    csv_oro: str | Path | None = None,
    cache: Path | None = None,
    forzar: bool = False,
    sin_red: bool = False,
    bajador: Callable[..., bytes] = bajar,
    decir: Callable[[str], None] = lambda _texto: None,
) -> DatosOro:
    """Baja (o toma de la copia) todas las fuentes. Una que falle no tumba el resto.

    Solo el precio del oro es indispensable: sin él no hay nada que analizar.
    Si falta otra fuente, el informe sale sin esa parte y dice cuál faltó.
    """
    trazas: list[dict] = []
    avisos: list[str] = []
    faltantes: list[str] = []
    series: dict[str, Serie] = {}
    cot: list[SemanaCOT] = []
    oro: list[Vela] = []
    en_curso = None
    origen_oro = ""

    if csv_oro:
        decir(f"Leyendo su archivo {Path(csv_oro).name}…")
        leidas = velas_de_csv(csv_oro)
        oro, avisos_csv = leidas.velas, leidas.avisos
        avisos.extend(avisos_csv)
        origen_oro = f"su archivo {Path(csv_oro).name}"
        trazas.append(
            {
                "clave": "oro",
                "nombre": "Oro (su archivo)",
                "fuente": str(csv_oro),
                "origen": "archivo",
                "fecha": ahora.isoformat(),
            }
        )

    for fuente in CATALOGO:
        if fuente.clave == "oro" and csv_oro:
            continue
        decir(f"  {fuente.nombre} ({fuente.etiqueta})…")
        try:
            descarga = obtener(fuente, ahora, cache, forzar, sin_red, bajador)
        except FuenteCaida as error:
            faltantes.append(str(error))
            decir(f"    ✗ {str(error).splitlines()[0]}")
            if fuente.clave == "oro":
                raise
            continue
        if descarga.aviso:
            avisos.append(descarga.aviso)
        trazas.append(
            {
                "clave": fuente.clave,
                "nombre": fuente.nombre,
                "fuente": fuente.etiqueta,
                "url": descarga.url,
                "origen": descarga.origen,
                "fecha": descarga.fecha.isoformat(),
            }
        )
        try:
            if fuente.tipo == "yahoo":
                leidas = velas_de_yahoo(descarga.contenido, fuente.nombre, ahora)
                avisos.extend(leidas.avisos)
                puntos = [(v.fecha, v.cierre) for v in leidas.velas]
                if fuente.clave == "oro":
                    oro, en_curso = leidas.velas, leidas.en_curso
                    origen_oro = f"Yahoo {fuente.codigo}"
            elif fuente.tipo == "fred":
                puntos = puntos_de_fred(descarga.contenido, fuente.nombre)
            else:
                cot = semanas_de_cftc(descarga.contenido)
                decir(f"    ✓ {len(cot)} semanas")
                continue
        except FuenteCaida as error:
            faltantes.append(str(error))
            if fuente.clave == "oro":
                raise
            continue
        series[fuente.clave] = Serie(
            fuente.clave, fuente.nombre, fuente.unidad, fuente.etiqueta, ordenar(puntos)
        )
        decir(f"    ✓ {len(puntos)} datos, el último del {puntos[-1][0]:%d-%m-%Y}")

    if len(oro) < 260:
        raise FuenteCaida(
            f"El precio del oro trae solo {len(oro)} sesiones; hacen falta al menos 260 "
            "(un año) para que el análisis diga algo."
        )
    return DatosOro(oro, en_curso, series, cot, origen_oro, trazas, avisos, faltantes)
