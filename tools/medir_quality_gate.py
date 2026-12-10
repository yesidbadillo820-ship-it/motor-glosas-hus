"""Lo que cuesta y lo que hace el quality gate: la semana con la bandera frente a la de antes (F6).

El plan único (F6 · gate-encendido): «encender QUALITY_GATE_ENABLED con red: primero en
el PC, una semana, con el costo medido. Ningún dictamen puede quedar peor; si el
refinamiento falla, sale NO LISTO con el motivo.» PU-10: «se miran los números antes de
dejarlo fijo».

Pone lado a lado dos tramos de días: por defecto, los últimos 7 y los 7 de antes.
  · Lo que costó la IA (tabla `ai_calls`): llamadas, tokens y dólares.
  · Las corridas del quality gate (`quality_gate_runs`): aprobadas y no aprobadas, el
    puntaje, los intentos, quién las pidió (el análisis o una sección de varios códigos)
    y lo que más falla. Desde F6 se guarda cada corrida; antes no la guardaba nadie.
  · Los análisis grabados (`data/grabaciones_glosas.db`): cuántos, con la bandera o sin
    ella, cuántos salieron NO LISTO y cuántos por el quality gate, y el costo por
    análisis.

No decide nada: los números son para que Yesid decida si la bandera se queda (P-295).
Solo lee: la base del motor se abre en modo de solo lectura, y las grabaciones se leen
con las mismas funciones de la repetición. No saca nombres ni textos.

09-12-2026 (P-295, G-73). Yesid: «Que la medición diga en qué glosa salió cada cita
frenada». Por cada cita que el gate dio por inválida, la medición dice la factura, el
código y la entidad de las glosas donde salió, con el número de su grabación, para poder
revisarlas. Sale de las grabaciones de los análisis: las de desde ese día traen lo que el
gate frenó en cada intento (`grabadora_glosas.anotar_corrida_del_gate`); las de antes,
solo las citas que dejaron el escrito NO LISTO, que el recuadro del freno nombra.

10-12-2026 (la corrida del PC del 02-12 al 07-12). Tres cosas que confundían:
  · las citas que frenan («GRAVE(s) inválida(s)») van aparte de las que el gate solo avisó
    («con problemas medios»): las tres primeras de esa lista eran avisos de norma derogada;
  · los códigos que el escrito llamaba CUPS sin estar en el catálogo también frenan, y no
    salían en ninguna lista: ahora tienen la suya;
  · una cita, un grupo: sin la cola «. Revísela antes de radicar» de la nota de la sección,
    y con el «código 730102» que dejó la red de los CUPS en el recuadro vuelto a «CUPS
    730102», como lo frenó el gate. Y dice cuántos NO LISTO lo fueron solo por un código que
    el motor ya había corregido (desde ese día el freno se mira sobre el texto final).

Uso, en el PC del motor, PowerShell normal, sin administrador:
    cd C:\\motor-glosas\\repo
    .\\tools\\MEDIR_QUALITY_GATE.cmd --desde 2026-12-03 --hasta 2026-12-09
"""

from __future__ import annotations

import argparse
import collections
import csv
import io
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

RAIZ = Path(__file__).resolve().parents[1]
for _ruta in (RAIZ, RAIZ / "tools"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

import linea_base_glosas as lb  # noqa: E402 — la base en solo lectura y las fechas de F0

DIAS_POR_DEFECTO = 7
CARPETA_POR_DEFECTO = RAIZ / "data" / "medicion_quality_gate"
_ENCENDIDA = ("1", "true", "yes", "on")
_CHECK = re.compile(r"^\[([^\]]+)\]")
# 07-12-2026. Para saber si los NO LISTO que pone el gate tenían razón (P-295), hay que
# ver qué citas dio por inválidas: una norma o un artículo inventado (el gate acierta) o
# una norma de verdad que le falta al corpus (frena un escrito bueno). El motivo de la
# falla «citas» las nombra («[citas] 2 cita(s) GRAVE(s) inválida(s): Ley 9999 de 2030, Art.
# 999 LEY 1438/2011»; `post_validator.check_citas_verificadas`, hasta tres por motivo). De
# ahí sale solo lo que tiene forma de norma: nada del escrito ni del paciente.
_ES_UNA_NORMA = re.compile(
    r"^(?:(?:Ley|Decreto|Resoluci[oó]n|Circular|Acuerdo|Sentencia|C[oó]digo|Art[ií]culo)\b"
    r"|Art\.)",
    re.IGNORECASE,
)
# 10-12-2026 (la corrida del PC del 02-12 al 07-12). El revisor de citas también frena un
# código que el escrito llama CUPS y no está en el catálogo, y lo nombra «CUPS 730102».
# No tiene forma de norma, así que la medición no lo contaba: ninguno de los 23 frenos
# así salía en la lista de las citas. Va aparte, porque no es una norma.
_ES_UN_CUPS = re.compile(r"^CUPS\s+\S+$", re.IGNORECASE)
# La red de los CUPS (`glosa_service._neutralizar_cups_sin_respaldo`) corría después del
# gate y le cambiaba el texto al recuadro: «CUPS 730102» quedaba «código 730102» o
# «CÓDIGO FMQ5413». Ningún hallazgo del revisor empieza por «código» más un solo
# número, así que en el recuadro eso es un CUPS que la red ya había rotulado.
_ROTULADO_POR_LA_RED = re.compile(r"^c[oó]digo\s+(\S+)$", re.IGNORECASE)
# La nota de una sección de varios códigos termina en «Revísela antes de radicar.»: si
# la revisión de citas es la última, la cola quedaba pegada a la cita y la misma cita
# salía en dos grupos («código 734106» y «código 734106. Revísela antes de radicar»).
_COLA_DE_LA_NOTA = re.compile(r"\.?\s*Rev[ií]sel[ao]\s+antes\s+de\s+radicar\.?\s*$", re.I)
_LARGO_MAXIMO_DE_UNA_CITA = 80
CITAS_QUE_SE_NOMBRAN = 8
#: Cuántas glosas se nombran por cita en pantalla; con --guardar, el JSON las trae todas.
GLOSAS_POR_CITA_EN_PANTALLA = 10
# El recuadro del freno (`quality_gate_adapter.recuadro_no_aprobado`) y el aviso de una
# sección de varios códigos copian el motivo de la revisión de citas sin la etiqueta
# «[citas]»: «2 cita(s) GRAVE(s) inválida(s): Ley 9999 de 2030, Art. 57 Ley 1438/2011».
_CITAS_DEL_RECUADRO = re.compile(r"cita\(s\) GRAVE\(s\) inv[aá]lida\(s\):\s*([^<;\n]+)")
# 10-12-2026: en el motivo de una corrida van juntas las citas que frenan («GRAVE(s)
# inválida(s)», severidad ERROR) y las que solo bajan el puntaje («con problemas medios»,
# WARN). La medición las sumaba como si todas frenaran: en el PC, las tres primeras de
# la lista (la 2275 de 2023, la 3047 de 2008 y la 4331 de 2012: 34 veces) eran avisos de
# norma derogada, y ninguna dejó un escrito NO LISTO.
_GRAVES_DEL_MOTIVO = re.compile(r"cita\(s\) GRAVE\(s\) inv[aá]lida\(s\):\s*(.+)$", re.S)
_MEDIAS_DEL_MOTIVO = re.compile(r"cita\(s\) con problemas medios:\s*(.+)$", re.S)


def clave_de_la_cita(cita: str) -> str:
    """Una cita, una clave: sin la cola de la nota de la sección y con el código que la red
    ya había rotulado («código 730102») vuelto a como lo frenó el gate («CUPS 730102»)."""
    c = re.sub(r"\s+", " ", _COLA_DE_LA_NOTA.sub("", str(cita or ""))).strip()
    c = c.rstrip(".").strip()
    rotulado = _ROTULADO_POR_LA_RED.match(c)
    return f"CUPS {rotulado.group(1).upper()}" if rotulado else c


def _es_una_cita(c: str) -> bool:
    """Con forma de norma (Ley, Decreto, Resolución, Art. …) o de CUPS, y corta."""
    return bool(_ES_UNA_NORMA.match(c) or _ES_UN_CUPS.match(c)) and (
        len(c) <= _LARGO_MAXIMO_DE_UNA_CITA
    )


def _citas_tras(patron: "re.Pattern[str]", razon: str) -> list[str]:
    hallado = _CHECK.match(str(razon or ""))
    if not hallado or hallado.group(1) != "citas":
        return []
    lista = patron.search(razon)
    if not lista:
        return []
    citas = [clave_de_la_cita(c) for c in lista.group(1).split(", ")]
    return [c for c in citas if _es_una_cita(c)]


def citas_del_motivo(razon: str) -> list[str]:
    """Las citas que FRENARON en una falla «citas» del gate (las «GRAVE(s) inválida(s)»).
    Solo las que tienen forma de norma o de CUPS y no pasan de 80 letras."""
    return _citas_tras(_GRAVES_DEL_MOTIVO, razon)


def avisos_del_motivo(razon: str) -> list[str]:
    """Las citas que el gate solo avisó («con problemas medios»): bajan el puntaje, no
    frenan. Por ejemplo, una norma que el corpus da por derogada."""
    return _citas_tras(_MEDIAS_DEL_MOTIVO, razon)


def es_un_cups(cita: str) -> bool:
    return bool(_ES_UN_CUPS.match(cita or ""))


def citas_del_recuadro(dictamen: str) -> list[str]:
    """Las citas que nombra el recuadro del freno del gate en un escrito NO LISTO.

    Sirve para las grabaciones de antes del 09-12-2026, que no traen las corridas del gate:
    ahí solo queda lo que el escrito entregado no pasó.
    """
    from html import unescape

    from app.services.marcas_de_bloqueo import MARCA_QUALITY_GATE_NO_APROBO

    texto = unescape(str(dictamen or ""))
    if MARCA_QUALITY_GATE_NO_APROBO not in texto:
        return []
    citas: list[str] = []
    for hallado in _CITAS_DEL_RECUADRO.finditer(texto):
        for cita in hallado.group(1).split(", "):
            cita = clave_de_la_cita(cita)
            if _es_una_cita(cita):
                citas.append(cita)
    return citas


# Lo que no pasó, en el recuadro («Lo que no pasó:<br/>• …<br/>• …») y en la nota de la
# sección («Lo que no pasó: …; ….»), hasta el «Revíselo/Revísela antes de radicar».
_LO_QUE_NO_PASO = re.compile(
    r"Lo que no pasó:(.*?)(?:<b>\s*Rev[ií]sel|Rev[ií]sel[oa]\s+antes\s+de\s+radicar|</div>)",
    re.S,
)
_N_CITAS_GRAVES = re.compile(r"^(\d+) cita\(s\) GRAVE\(s\) inv[aá]lida\(s\):\s*(.+)$")


def solo_por_codigos_ya_corregidos(dictamen: str) -> bool:
    """Si todo lo que el freno del gate dice que no pasó son códigos que la red de los CUPS
    ya había rotulado («código 730102»). Desde el 10-12-2026 el freno se vuelve a mirar
    sobre el texto final (`quality_gate_adapter.frenos_sobre_el_texto_final`), y ese escrito
    habría salido sin el freno. Si un freno no dice qué no pasó, o nombra menos citas de las
    que cuenta, no se sabe: False."""
    from html import unescape

    from app.services.marcas_de_bloqueo import MARCA_QUALITY_GATE_NO_APROBO

    texto = unescape(str(dictamen or ""))
    frenos = texto.count(MARCA_QUALITY_GATE_NO_APROBO)
    hallados = list(_LO_QUE_NO_PASO.finditer(texto))
    if not frenos or len(hallados) < frenos:
        return False
    for hallado in hallados:
        cuerpo = re.sub(r"<br\s*/?>", "\n", hallado.group(1))
        partes = [
            re.sub(r"<[^>]+>", "", p).strip().strip("•").strip().rstrip(".").strip()
            for p in re.split(r"\n\s*•|;", cuerpo)
        ]
        partes = [p for p in partes if p]
        if not partes:
            return False
        for parte in partes:
            graves = _N_CITAS_GRAVES.match(parte)
            citas = [c.strip() for c in graves.group(2).split(", ")] if graves else []
            if not graves or int(graves.group(1)) != len(citas):
                return False
            if not all(_ROTULADO_POR_LA_RED.match(clave_sin_cambio(c)) for c in citas):
                return False
    return True


def clave_sin_cambio(cita: str) -> str:
    """La cita sin la cola de la nota, pero sin volverla CUPS: para ver si la red la rotuló."""
    return re.sub(r"\s+", " ", _COLA_DE_LA_NOTA.sub("", str(cita or ""))).strip().rstrip(".")


def citas_frenadas_de(grabada: Any) -> set[str]:
    """Las citas que el gate frenó en un análisis grabado: las de sus corridas (desde el
    09-12-2026) y las que nombra el recuadro del freno, si el escrito quedó NO LISTO."""
    citas: set[str] = set()
    for corrida in (grabada.entradas or {}).get("quality_gate") or []:
        for razon in corrida.get("razones") or []:
            citas.update(citas_del_motivo(str(razon)))
    res = grabada.resultado if isinstance(grabada.resultado, dict) else {}
    citas.update(citas_del_recuadro(res.get("dictamen") or ""))
    return citas


def la_glosa(grabada: Any) -> str:
    """Cómo se nombra la glosa: factura, código y entidad, y el número de la grabación
    (`tools/repetir_glosas_grabadas.py` la vuelve a pasar con ese número)."""
    partes = [p for p in (grabada.codigo_glosa, grabada.eps) if p]
    detalle = f" ({', '.join(partes)})" if partes else ""
    return f"{grabada.factura or 'sin factura'}{detalle}, grabación {grabada.id}"


@dataclass
class Tramo:
    desde: date
    hasta: date

    def en_utc(self) -> tuple[datetime, datetime]:
        """Del primer minuto de `desde` al último de `hasta`, en hora de Bogotá, en UTC."""
        from app.core.tz import TZ_BOGOTA

        ini = datetime.combine(self.desde, time.min, tzinfo=TZ_BOGOTA)
        fin = datetime.combine(self.hasta + timedelta(days=1), time.min, tzinfo=TZ_BOGOTA)
        return ini.astimezone(timezone.utc), fin.astimezone(timezone.utc)

    def para_sql(self) -> dict:
        """Como guarda la base las fechas de carga (`func.now()`: UTC y sin zona)."""
        ini, fin = self.en_utc()
        return {"ini": ini.strftime("%Y-%m-%d %H:%M:%S"), "fin": fin.strftime("%Y-%m-%d %H:%M:%S")}

    def __str__(self) -> str:
        return f"del {self.desde.isoformat()} al {self.hasta.isoformat()}"


@dataclass
class Medicion:
    tramo: str
    llamadas_ia: int = 0
    tokens_entrada: int = 0
    tokens_salida: int = 0
    dolares: float = 0.0
    corridas_gate: int = 0
    gate_por_estado: dict = field(default_factory=dict)
    gate_por_origen: dict = field(default_factory=dict)
    puntaje_promedio: Optional[float] = None
    intentos_promedio: Optional[float] = None
    lo_que_mas_falla: list = field(default_factory=list)
    #: Las citas que el gate dio por inválidas (las que frenan), de la que más sale:
    #: [(cita, veces)]. Solo normas; los CUPS van en `cups_frenados`.
    citas_invalidas: list = field(default_factory=list)
    #: 10-12-2026: los códigos que el escrito llamaba CUPS y frenaron: [(«CUPS X», veces)].
    cups_frenados: list = field(default_factory=list)
    #: 10-12-2026: las citas que el gate solo avisó, sin frenar: [(cita, veces)].
    citas_avisadas: list = field(default_factory=list)
    #: 09-12-2026 (P-295): en qué glosa salió cada cita frenada, según las grabaciones.
    glosas_por_cita: dict = field(default_factory=dict)
    analisis: int = 0
    analisis_con_bandera: int = 0
    no_listo: int = 0
    no_listo_por_el_gate: int = 0
    #: 10-12-2026: NO LISTO solo por el gate, y el gate solo por códigos que la red ya
    #: había corregido. Con el arreglo de ese día habrían salido sin el freno.
    no_listo_solo_por_codigos_corregidos: int = 0
    llamadas_grabadas: int = 0
    segundos_promedio: Optional[float] = None
    grabaciones: bool = True
    grabaciones_sin_fecha: int = 0  # de todo el archivo: no se sabe de qué tramo son

    @property
    def dolares_por_analisis(self) -> Optional[float]:
        """Todo lo que costó la IA en el tramo, dividido por los análisis grabados."""
        return self.dolares / self.analisis if self.analisis else None

    @property
    def llamadas_por_analisis(self) -> Optional[float]:
        """Las llamadas a la IA de cada análisis, según sus grabaciones."""
        return self.llamadas_grabadas / self.analisis if self.analisis else None

    @property
    def pct_no_listo(self) -> Optional[float]:
        return self.no_listo / self.analisis * 100 if self.analisis else None


def costo_de_la_ia(db, tramo: Tramo, m: Medicion) -> None:
    from sqlalchemy import text

    fila = db.execute(
        text(
            "SELECT COUNT(*), COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0), "
            "COALESCE(SUM(cost_usd),0) FROM ai_calls "
            "WHERE datetime(creado_en) >= datetime(:ini) AND datetime(creado_en) < datetime(:fin)"
        ),
        tramo.para_sql(),
    ).fetchone()
    m.llamadas_ia, m.tokens_entrada, m.tokens_salida = int(fila[0]), int(fila[1]), int(fila[2])
    m.dolares = round(float(fila[3] or 0.0), 4)


def corridas_del_gate(db, tramo: Tramo, m: Medicion) -> None:
    from sqlalchemy import text

    filas = db.execute(
        text(
            "SELECT estado, COALESCE(creado_por,''), score_final, n_intentos, razones_rechazo "
            "FROM quality_gate_runs "
            "WHERE datetime(creado_en) >= datetime(:ini) AND datetime(creado_en) < datetime(:fin)"
        ),
        tramo.para_sql(),
    ).fetchall()
    m.corridas_gate = len(filas)
    m.gate_por_estado = dict(collections.Counter(str(f[0]) for f in filas))
    m.gate_por_origen = dict(collections.Counter(str(f[1]) or "sin dato" for f in filas))
    if filas:
        m.puntaje_promedio = round(sum(int(f[2] or 0) for f in filas) / len(filas), 1)
        m.intentos_promedio = round(sum(int(f[3] or 0) for f in filas) / len(filas), 2)
    fallas: collections.Counter = collections.Counter()
    citas: collections.Counter = collections.Counter()
    cups: collections.Counter = collections.Counter()
    avisadas: collections.Counter = collections.Counter()
    for f in filas:
        try:
            razones = json.loads(f[4]) if f[4] else []
        except (TypeError, ValueError):
            razones = []
        for r in razones:
            hallado = _CHECK.match(str(r))
            fallas[hallado.group(1) if hallado else "otra"] += 1
            for cita in citas_del_motivo(str(r)):
                (cups if es_un_cups(cita) else citas)[cita] += 1
            avisadas.update(avisos_del_motivo(str(r)))
    m.lo_que_mas_falla = fallas.most_common(5)
    m.citas_invalidas = citas.most_common(CITAS_QUE_SE_NOMBRAN)
    m.cups_frenados = cups.most_common(CITAS_QUE_SE_NOMBRAN)
    m.citas_avisadas = avisadas.most_common(CITAS_QUE_SE_NOMBRAN)


def _grabadas_del_tramo(ruta: Path, tramo: Tramo) -> list[tuple[int, float]]:
    """(número, segundos) de los análisis grabados del tramo, con el archivo en solo lectura."""
    import sqlite3

    ini, fin = tramo.en_utc()
    con = sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)
    try:
        filas = con.execute(
            "SELECT id, creado_en, COALESCE(segundos, 0) FROM glosa_grabada ORDER BY id"
        ).fetchall()
    finally:
        con.close()
    del_tramo, ilegibles = [], 0
    for gid, creado, segundos in filas:
        try:
            cuando = datetime.fromisoformat(str(creado))
        except ValueError:
            # Sin fecha legible no se sabe de qué tramo es: se cuenta y se dice en pantalla.
            ilegibles += 1
            continue
        if cuando.tzinfo is None:
            cuando = cuando.replace(tzinfo=timezone.utc)
        if ini <= cuando < fin:
            del_tramo.append((int(gid), float(segundos or 0.0)))
    return del_tramo, ilegibles


def analisis_grabados(ruta: Path, tramo: Tramo, m: Medicion) -> None:
    """Los análisis del tramo, con la bandera y su veredicto. Solo cuentas: nada del texto."""
    from app.services import grabadora_glosas as grab
    from app.services.glosa_service import _bloqueos_para_radicar
    from app.services.marcas_de_bloqueo import (
        MOTIVO_QUALITY_GATE_NO_APROBO,
        separar_datos_y_defectos,
    )

    if not ruta.is_file():
        m.grabaciones = False
        return
    segundos: list[float] = []
    del_tramo, m.grabaciones_sin_fecha = _grabadas_del_tramo(ruta, tramo)
    for gid, seg in del_tramo:
        g = grab.cargar(gid, ruta)  # una a la vez: cada grabación pesa cientos de KB
        if g is None:
            continue
        m.analisis += 1
        banderas = g.entradas.get("banderas") or {}
        if str(banderas.get("QUALITY_GATE_ENABLED") or "").strip().lower() in _ENCENDIDA:
            m.analisis_con_bandera += 1
        res = g.resultado if isinstance(g.resultado, dict) else {}
        defectos, _datos = separar_datos_y_defectos(
            _bloqueos_para_radicar(res.get("dictamen") or "", res.get("verificacion_citas"))
        )
        if defectos:
            m.no_listo += 1
        if MOTIVO_QUALITY_GATE_NO_APROBO in defectos:
            m.no_listo_por_el_gate += 1
            if defectos == [MOTIVO_QUALITY_GATE_NO_APROBO] and solo_por_codigos_ya_corregidos(
                res.get("dictamen") or ""
            ):
                m.no_listo_solo_por_codigos_corregidos += 1
        for cita in sorted(citas_frenadas_de(g)):
            m.glosas_por_cita.setdefault(cita, []).append(la_glosa(g))
        m.llamadas_grabadas += len(g.llamadas)
        segundos.append(seg)
    if segundos:
        m.segundos_promedio = round(sum(segundos) / len(segundos), 1)


def medir(db, ruta_grabaciones: Path, tramo: Tramo) -> Medicion:
    m = Medicion(tramo=str(tramo))
    costo_de_la_ia(db, tramo, m)
    corridas_del_gate(db, tramo, m)
    analisis_grabados(ruta_grabaciones, tramo, m)
    return m


def _num(v: Any, dec: int = 0, sufijo: str = "") -> str:
    if v is None:
        return "—"
    if isinstance(v, float) and dec:
        return f"{v:,.{dec}f}".replace(",", "§").replace(".", ",").replace("§", ".") + sufijo
    return f"{int(round(v)):,}".replace(",", ".") + sufijo


def _dif(a: Any, b: Any, dec: int = 0, sufijo: str = "") -> str:
    if a is None or b is None:
        return "—"
    d = b - a
    signo = "+" if d > 0 else ""
    return signo + _num(float(d) if dec else d, dec, sufijo)


def renglones(antes: Medicion, durante: Medicion) -> list[tuple[str, str, str, str]]:
    def fila(nombre, attr, dec=0, sufijo=""):
        a, b = getattr(antes, attr), getattr(durante, attr)
        return (nombre, _num(a, dec, sufijo), _num(b, dec, sufijo), _dif(a, b, dec, sufijo))

    def estado(m: Medicion, e: str) -> int:
        return int(m.gate_por_estado.get(e, 0))

    return [
        fila("Análisis grabados", "analisis"),
        fila("  con la bandera encendida", "analisis_con_bandera"),
        fila("  NO LISTO", "no_listo"),
        fila("  NO LISTO (% de los análisis)", "pct_no_listo", 1, " %"),
        fila("  NO LISTO por el quality gate", "no_listo_por_el_gate"),
        fila(
            "    solo por un código que el motor ya corrigió",
            "no_listo_solo_por_codigos_corregidos",
        ),
        fila("  llamadas a la IA por análisis", "llamadas_por_analisis", 2),
        # 07-12-2026: decía «Llamadas a la IA (todas)», y la tabla de costos (`ai_calls`)
        # solo anota a Claude: Groq es gratis y no queda ahí (`_log_metricas_anthropic`).
        fila("Llamadas a Claude (la IA de pago)", "llamadas_ia"),
        fila("Dólares de Claude", "dolares", 2, " US$"),
        fila("  divididos por los análisis", "dolares_por_analisis", 4, " US$"),
        fila("Corridas del quality gate", "corridas_gate"),
        (
            "  aprobadas / no aprobadas",
            f"{estado(antes, 'APROBADO')} / {estado(antes, 'ESCALAR_HUMANO')}",
            f"{estado(durante, 'APROBADO')} / {estado(durante, 'ESCALAR_HUMANO')}",
            "",
        ),
        fila("  puntaje promedio (de 100)", "puntaje_promedio", 1),
        fila("  intentos promedio", "intentos_promedio", 2),
        fila("Segundos por análisis", "segundos_promedio", 1),
    ]


def en_pantalla(antes: Medicion, durante: Medicion) -> str:
    filas = renglones(antes, durante)
    ancho = max(len(f[0]) for f in filas) + 2
    lineas = [
        "Quality gate (F6): la semana de prueba frente a la de antes.",
        f"  Antes:   {antes.tramo}",
        f"  Durante: {durante.tramo}",
        "",
        f"{'':<{ancho}}{'antes':>14}{'durante':>14}{'diferencia':>14}",
    ]
    lineas += [f"{n:<{ancho}}{a:>14}{b:>14}{d:>14}" for n, a, b, d in filas]
    lineas.append(
        "\nLas llamadas a Claude y sus dólares salen de la tabla de costos del motor, donde "
        "solo queda Claude: Groq es gratis y no se anota ahí. Las llamadas de todas las IA "
        "salen arriba, por análisis, de las grabaciones."
    )
    for titulo, m in (("antes", antes), ("durante", durante)):
        if m.gate_por_origen:
            quien = ", ".join(f"{k}: {v}" for k, v in sorted(m.gate_por_origen.items()))
            lineas.append(f"\nQuién pidió las corridas ({titulo}): {quien}.")
        if m.lo_que_mas_falla:
            falla = ", ".join(f"{k} ({v})" for k, v in m.lo_que_mas_falla)
            lineas.append(f"Lo que más falla en el gate ({titulo}): {falla}.")
        if m.citas_invalidas:
            citas = " · ".join(f"{c} ({n})" for c, n in m.citas_invalidas)
            lineas.append(
                f"Las citas que el gate dio por inválidas ({titulo}), de la que más sale: "
                f"{citas}. Son las que frenan. El gate nombra hasta tres por motivo; ver si son "
                "normas de verdad que le faltan al corpus o normas inventadas."
            )
        if m.cups_frenados:
            cups = " · ".join(f"{c} ({n})" for c, n in m.cups_frenados)
            lineas.append(
                f"Los códigos que el escrito llamaba CUPS y no están en el catálogo ({titulo}): "
                f"{cups}. La red de los CUPS les quita esa palabra después del gate; desde el "
                "10-12-2026 el freno se vuelve a mirar sobre el texto final, y un código que la "
                "red ya corrigió no deja el escrito NO LISTO."
            )
        if m.citas_avisadas:
            avisadas = " · ".join(f"{c} ({n})" for c, n in m.citas_avisadas)
            lineas.append(
                f"Las citas que el gate solo avisó, sin frenar ({titulo}): {avisadas}. Bajan el "
                "puntaje y no dejan el escrito NO LISTO (por ejemplo, una norma que el corpus "
                "da por derogada)."
            )
        if m.no_listo_solo_por_codigos_corregidos:
            lineas.append(
                f"De los {m.no_listo_por_el_gate} NO LISTO por el quality gate ({titulo}), "
                f"{m.no_listo_solo_por_codigos_corregidos} lo fueron solo por un código que el "
                "motor ya había corregido: con el arreglo del 10-12-2026 habrían salido sin "
                "ese freno."
            )
        if m.glosas_por_cita:
            lineas.append(
                f"\nEn qué glosa salió cada cita frenada ({titulo}), según las grabaciones "
                "de los análisis:"
            )
            for cita, glosas in sorted(m.glosas_por_cita.items(), key=lambda x: (-len(x[1]), x[0])):
                vistas = "; ".join(glosas[:GLOSAS_POR_CITA_EN_PANTALLA])
                resto = len(glosas) - GLOSAS_POR_CITA_EN_PANTALLA
                mas = f"; y {resto} más (todas en el JSON, con --guardar)" if resto > 0 else ""
                lineas.append(f"  · {cita} ({len(glosas)}): {vistas}{mas}.")
            lineas.append(
                "  Las grabaciones de antes del 09-12-2026 solo traen las citas que dejaron el "
                "escrito NO LISTO; las de después, también las que la IA corrigió al reescribir."
            )
        if not m.grabaciones:
            lineas.append(
                f"\nSin grabaciones de los análisis ({titulo}): no se puede contar el NO LISTO "
                "ni el costo por análisis."
            )
    sin_fecha = max(antes.grabaciones_sin_fecha, durante.grabaciones_sin_fecha)
    if sin_fecha == 1:
        lineas.append(
            "\n1 grabación del archivo no tiene una fecha legible y no se contó en ningún tramo."
        )
    elif sin_fecha:
        lineas.append(
            f"\n{sin_fecha} grabaciones del archivo no tienen una fecha legible y no se "
            "contaron en ningún tramo."
        )
    lineas.append(
        "\nNo se decide nada aquí: si la bandera se queda lo decide Yesid con estos números "
        "(P-295). Si algo se pone rojo sin motivo, se apaga con el archivo de la reversa "
        "(docs/QUALITY_GATE_F6.md)."
    )
    return "\n".join(lineas)


def a_csv(antes: Medicion, durante: Medicion) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["medida", "antes", "durante", "diferencia"])
    for fila in renglones(antes, durante):
        w.writerow([fila[0].strip(), *fila[1:]])
    return buf.getvalue().encode("utf-8-sig")


def _fecha(texto: str) -> date:
    return lb._fecha(texto)


def main(
    argv: Optional[list[str]] = None,
    *,
    url: Optional[str] = None,
    grabaciones: Optional[Path] = None,
) -> int:
    from app.core.tz import ahora_bogota

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--desde", type=_fecha, help="primer día con la bandera (AAAA-MM-DD)")
    parser.add_argument("--hasta", type=_fecha, help="último día con la bandera (hoy)")
    parser.add_argument("--antes-desde", type=_fecha, help="primer día de la comparación")
    parser.add_argument("--antes-hasta", type=_fecha, help="último día de la comparación")
    parser.add_argument("--guardar", action="store_true", help="deja el CSV y el JSON")
    parser.add_argument("--salida", type=Path, default=CARPETA_POR_DEFECTO, help="carpeta")
    args = parser.parse_args(argv)

    hasta = args.hasta or ahora_bogota().date()
    desde = args.desde or hasta - timedelta(days=DIAS_POR_DEFECTO - 1)
    if hasta < desde:
        print(f"La fecha --hasta ({hasta}) va antes de --desde ({desde}).")
        return lb.SALE_SIN_BASE
    dias = (hasta - desde).days + 1
    antes_hasta = args.antes_hasta or desde - timedelta(days=1)
    antes_desde = args.antes_desde or antes_hasta - timedelta(days=dias - 1)
    if antes_hasta < antes_desde:
        print(f"La fecha --antes-hasta ({antes_hasta}) va antes de --antes-desde ({antes_desde}).")
        return lb.SALE_SIN_BASE
    durante_t, antes_t = Tramo(desde, hasta), Tramo(antes_desde, antes_hasta)

    from app.services import grabadora_glosas as grab

    ruta_grab = grabaciones or grab.ruta_grabaciones()
    try:
        url = url or lb.url_de_la_base()
        print(f"Leyendo en solo lectura: {lb.describir_base(url)}…", flush=True)
        motor = lb.abrir_en_lectura(url)
        from sqlalchemy.orm import Session

        try:
            with Session(motor) as db:
                antes = medir(db, ruta_grab, antes_t)
                durante = medir(db, ruta_grab, durante_t)
        finally:
            motor.dispose()
    except lb.SinBase as e:
        print(f"\n{e}")
        return lb.SALE_SIN_BASE
    except Exception as e:  # noqa: BLE001 — la base caída o ilegible se dice en claro
        print(f"\nNo se pudo leer la base: {type(e).__name__}: {e}")
        return lb.SALE_SIN_BASE

    print(en_pantalla(antes, durante))
    if not args.guardar:
        print("\nNo se guardó nada. Para dejar el CSV y el JSON: --guardar --salida <carpeta>.")
        return lb.SALE_BIEN
    args.salida.mkdir(parents=True, exist_ok=True)
    nombre = f"medicion_quality_gate_{desde.isoformat()}_a_{hasta.isoformat()}"
    (args.salida / f"{nombre}.csv").write_bytes(a_csv(antes, durante))
    datos = {"antes": asdict(antes), "durante": asdict(durante)}
    (args.salida / f"{nombre}.json").write_text(
        json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nGuardado en {args.salida}:\n  {nombre}.csv\n  {nombre}.json")
    return lb.SALE_BIEN


if __name__ == "__main__":
    raise SystemExit(main())
