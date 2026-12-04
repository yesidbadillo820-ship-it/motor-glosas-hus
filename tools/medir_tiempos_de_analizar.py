"""En qué se va el tiempo de «Analizar» y de «⚡ Analizar todos» (solo lee).

El 01-12-2026 «⚡ Analizar todos» iba a 1,6 minutos por análisis en la factura de POSITIVA
(163 análisis para 330 renglones) y no alcanzó a terminar antes de las 5. Para arreglarlo
bien hay que saber en qué se va ese tiempo. Eso está en dos sitios del PC del motor.

1. LAS GRABACIONES (`data\\grabaciones_glosas.db`). Desde el 28-09-2026 el motor guarda
   cada análisis, 120 días: cuánto tardó escribir el escrito y cada llamada a la IA, con
   su papel (la principal, el reintento por defectos o el refinamiento), el modelo que
   contestó y lo que tardó. De ahí sale el bloque «C)»: lo de los lotes de verdad, como
   el de POSITIVA del 01-12. De cada grabación se leen solo esas cuentas: el texto de la
   glosa, el del paciente y lo que se le mandó a la IA no se imprimen ni se guardan.
2. EL REGISTRO (`data\\servidor.log`):
   - los renglones `[TIEMPOS] …` que cada análisis deja desde el 03-12-2026
     (`app/services/tiempos_del_analisis.py`): lo que tardó cada parte, exacto;
   - los análisis de antes, reconstruidos con los renglones que el motor ya escribía
     («Análisis solicitado», «Soportes auto-detectados inyectados», «Auditor forense»,
     «Análisis completado»), mientras el registro viejo siga ahí: el arranque del motor
     lo borra cuando pasa de 5 MB (04-12-2026: en el PC solo quedaban 2 análisis).

Qué NO hace: no abre la base del motor, no llama a la IA, no cambia nada. Las grabaciones
se abren en solo lectura, y solo se leen las de los días pedidos. No saca facturas,
pacientes ni correos: segundos, cuentas, el nombre de la entidad, el tipo de glosa (TA,
SO…) y el número de la glosa (GL-…) de las más lentas.

Uso, en el PC del motor, PowerShell normal, sin administrador:
    cd C:\\motor-glosas\\repo
    .\\tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd
    .\\tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --desde 2026-12-01 --hasta 2026-12-01
    .\\tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --dias 2
    .\\tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --salida "D:\\USUARIO CARTERA\\Documents\\tiempos.txt"
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import statistics
import sys
import zlib
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Iterable, Optional

RAIZ = Path(__file__).resolve().parents[1]
REGISTROS_POR_DEFECTO = (
    RAIZ / "data" / "servidor.log",
    RAIZ / "data" / "servidor.alterno.log",
)
GRABACIONES_POR_DEFECTO = RAIZ / "data" / "grabaciones_glosas.db"
DIAS_POR_DEFECTO = 7
BOGOTA = timezone(timedelta(hours=-5))
# Dos análisis seguidos de la misma factura con menos de este rato entre uno y otro son
# del mismo lote de «Analizar todos».
PAUSA_QUE_PARTE_UN_LOTE = timedelta(minutes=20)
# El motor guarda la respuesta de la IA para una glosa idéntica (una hora en memoria y 30
# días en la base). Esa llamada queda grabada igual, pero contesta al instante: una que
# tardó menos que esto no se le volvió a pedir a la IA.
AL_INSTANTE = 0.5
# Los papeles de las llamadas a la IA (`grabadora_glosas.ROL_…`), como se dicen.
ROLES: dict[str, str] = {
    "principal": "la principal",
    "reintento": "el reintento por defectos",
    "refinamiento": "el refinamiento",
}

MARCA = "[TIEMPOS]"
# Las mismas partes de `app/services/tiempos_del_analisis.py`, con lo que significan. Se
# repiten aquí para que la herramienta corra sola, sin las librerías del motor; una
# prueba comprueba que las dos listas digan lo mismo.
TRAMOS: dict[str, str] = {
    "revisar": "revisar la glosa antes de leer nada",
    "subidos": "leer los PDF que subió el gestor",
    "indice": "esperar el índice de los soportes",
    "soportes": "leer los soportes de la factura en el servidor",
    "folios": "el mapa de folios (otra llamada a la IA)",
    "tarifa": "buscar el contrato, los ejemplos y la tarifa",
    "ia": "escribir el escrito (la IA y los frenos del motor)",
    "guardar": "guardar la glosa y armar la respuesta",
}
_PAR = re.compile(r"\b([a-zñ_]+)=(\d+(?:\.\d+)?)s\b")
_LLAMADA = re.compile(r"\[(GROQ|ANTHROPIC)-CALL\] model=(\S+) latency_ms=(\d+)")
_MODELO = re.compile(r"Análisis completado \| modelo=(.+?) \| ")
# «[VALIDACION-IA] Defectos detectados en primera respuesta: {'total': 2, 'reglas': [...]}»:
# las reglas del motor que el primer escrito no pasó, y por las que se le pidió a la IA
# escribir otra vez. Son nombres de reglas: no traen nada de la glosa.
_REGLAS = re.compile(r"Defectos detectados en primera respuesta: .*?'reglas': \[([^\]]*)\]")
_UNA_REGLA = re.compile(r"'([^']+)'")
# Lo que pasó con el mapa de folios (el «auditor forense»): quién lo hizo, si ya estaba
# guardado, o por qué no salió. El motivo solo se repite cuando es la lista de
# proveedores que el motor arma con palabras fijas («Anthropic: sin conexión; Gemini: sin
# saldo»): cualquier otro error podría traer texto de fuera, y queda en «otro motivo».
_MOTIVO_CON_PALABRAS_FIJAS = re.compile(
    r"^Anthropic: [a-záéíóúñ ,]+; Gemini: [a-záéíóúñ ,]+(?:; Groq: [a-záéíóúñ ,]+)?$"
)
_FOLIOS_OK = re.compile(r"Auditor forense pre-pass OK \(cache_hit=(\w+), \d+ chars, (.*)\)")
_FOLIOS_SIN_MAPA = re.compile(r"Auditor forense pre-pass sin mapa: (.*?) \|")
_FOLIOS_NO_HACIAN_FALTA = "Tarifa o cobertura: sin el mapa de folios del forense"
# El renglón de tiempos de «Re-analizar» (`app/api/routers/glosas.py`).
MARCA_DE_REANALIZAR = "Re-análisis " + MARCA


@dataclass
class Analisis:
    """Un análisis, como quedó en el registro."""

    pedido: str
    inicio: Optional[datetime] = None
    soportes_listos: Optional[datetime] = None
    folios_listos: Optional[datetime] = None
    ia_lista: Optional[datetime] = None
    glosa: Optional[int] = None
    exactos: Optional[dict[str, float]] = None
    llamadas: list[tuple[str, int]] = field(default_factory=list)
    modelo: str = ""
    reanalisis: bool = False  # lo pidió el botón «Re-analizar», no «Analizar»
    folios: str = ""  # qué pasó con el mapa de folios, si el registro lo dice
    reglas: list[str] = field(default_factory=list)  # por qué se pidió escribir otra vez

    @property
    def tiempos(self) -> Optional[dict[str, float]]:
        """Lo que tardó cada parte: lo del renglón `[TIEMPOS]` o, en los de antes, lo que
        se puede reconstruir (sin «guardar», que no dejaba renglón)."""
        if self.exactos:
            return self.exactos
        if not (self.inicio and self.ia_lista) or self.ia_lista < self.inicio:
            return None
        partes: dict[str, float] = {}
        ultima = self.inicio
        if self.soportes_listos and self.soportes_listos >= ultima:
            partes["soportes"] = (self.soportes_listos - ultima).total_seconds()
            ultima = self.soportes_listos
        if self.folios_listos and self.folios_listos >= ultima:
            partes["folios"] = (self.folios_listos - ultima).total_seconds()
            ultima = self.folios_listos
        partes["ia"] = (self.ia_lista - ultima).total_seconds()
        partes["total"] = (self.ia_lista - self.inicio).total_seconds()
        return partes


def _momento(texto: str) -> Optional[datetime]:
    try:
        momento = datetime.fromisoformat(str(texto))
    except ValueError:
        return None
    return momento if momento.tzinfo else momento.replace(tzinfo=timezone.utc)


def leer_registro(
    renglones: Iterable[str],
    desde: Optional[datetime] = None,
    visto: Optional[dict[str, datetime]] = None,
) -> list[Analisis]:
    """Los análisis que hay en esos renglones del registro, en el orden en que empezaron.

    Lo que no es un renglón del motor (un aviso de Windows, un renglón cortado) se salta.
    `visto`: si se pasa, queda con la hora del primer renglón y la del último del
    registro entero («primero», «ultimo»), para decir hasta dónde alcanza.
    """
    por_pedido: dict[str, Analisis] = {}
    for renglon in renglones:
        renglon = renglon.strip()
        if not renglon.startswith("{"):
            continue
        try:
            dato = json.loads(renglon)
        except ValueError:
            continue  # adorno: un renglón cortado no es de un análisis; el informe sale con los demás
        if not isinstance(dato, dict):
            continue
        pedido = str(dato.get("request_id") or "").strip()
        mensaje = str(dato.get("message") or "")
        momento = _momento(dato.get("timestamp") or "")
        if momento is not None and visto is not None:
            visto["primero"] = min(visto.get("primero", momento), momento)
            visto["ultimo"] = max(visto.get("ultimo", momento), momento)
        if not pedido or momento is None or (desde and momento < desde):
            continue
        a = por_pedido.setdefault(pedido, Analisis(pedido=pedido))
        if isinstance(dato.get("glosa_id"), int):
            a.glosa = dato["glosa_id"]
        if "Análisis solicitado por" in mensaje:
            a.inicio = a.inicio or momento
        elif "Soportes auto-detectados inyectados" in mensaje:
            a.soportes_listos = momento
        elif "Auditor forense pre-pass" in mensaje:
            a.folios_listos = momento
            hecho = _FOLIOS_OK.search(mensaje)
            sin_mapa = _FOLIOS_SIN_MAPA.search(mensaje)
            if hecho:
                guardado = hecho.group(1) == "True"
                a.folios = "ya estaba guardado" if guardado else f"lo hizo {hecho.group(2)}"
            elif sin_mapa:
                motivo = sin_mapa.group(1).strip()
                if not _MOTIVO_CON_PALABRAS_FIJAS.match(motivo):
                    motivo = "otro motivo"
                a.folios = f"no salió ({motivo})"
            else:
                a.folios = "no salió"
        elif _FOLIOS_NO_HACIAN_FALTA in mensaje:
            a.folios = "no hacía falta (tarifa o cobertura)"
        elif "Análisis completado" in mensaje:
            a.ia_lista = momento
            escribio = _MODELO.search(mensaje + " | ")
            a.modelo = escribio.group(1).strip() if escribio else a.modelo
        elif MARCA in mensaje:
            pares = {n: float(v) for n, v in _PAR.findall(mensaje.split(MARCA, 1)[1])}
            if "total" in pares:
                a.exactos = pares
                a.inicio = a.inicio or momento - timedelta(seconds=pares["total"])
                a.reanalisis = MARCA_DE_REANALIZAR in mensaje
        reglas = _REGLAS.search(mensaje)
        if reglas:
            a.reglas += _UNA_REGLA.findall(reglas.group(1))
        llamada = _LLAMADA.search(mensaje)
        if llamada:
            a.llamadas.append(
                (f"{llamada.group(1).lower()}/{llamada.group(2)}", int(llamada.group(3)))
            )
    con_tiempos = [a for a in por_pedido.values() if a.tiempos]
    return sorted(con_tiempos, key=lambda a: a.inicio or datetime.min.replace(tzinfo=timezone.utc))


# ── Las grabaciones ───────────────────────────────────────────────────────


@dataclass
class LlamadaGrabada:
    """Una llamada a la IA de un análisis grabado: solo las cuentas."""

    rol: str
    modelo: str
    segundos: float
    fallo: str = ""  # el motivo, en pocas palabras, si no contestó


@dataclass
class Grabado:
    """Un análisis grabado: cuándo terminó de escribirse, cuánto tardó y sus llamadas."""

    numero: int
    cuando: datetime
    factura: str  # solo para juntar los lotes: no se imprime
    entidad: str
    modelo: str
    segundos: float
    llamadas: list[LlamadaGrabada] = field(default_factory=list)
    codigo: str = ""  # el código de la glosa (TA0801): de ahí sale el tipo
    ilegible: bool = False  # la grabación está dañada: cuenta, sin sus llamadas


_MOTIVOS = (
    ("límite de uso", re.compile(r"429|rate.?limit|quota|resource_exhausted", re.I)),
    ("sin saldo", re.compile(r"\b402\b|credit balance|prepayment|insufficient", re.I)),
    ("clave rechazada", re.compile(r"\b40[13]\b|api.?key|authentication|unauthorized", re.I)),
    (
        "sin conexión",
        re.compile(r"connect|timeout|timed out|winerror|getaddrinfo|reset|network", re.I),
    ),
)


def motivo_del_fallo(error: str) -> str:
    """El error de una llamada, en pocas palabras. El texto del error no se guarda."""
    if not (error or "").strip():
        return ""
    for motivo, patron in _MOTIVOS:
        if patron.search(error):
            return motivo
    return "otro error"


def _como_la_escribe_el_motor(momento: datetime) -> str:
    """La hora como la guarda la grabadora en `creado_en`: en UTC y hasta el segundo."""
    return momento.astimezone(timezone.utc).isoformat(timespec="seconds")


def leer_grabaciones(
    ruta: Path, desde: Optional[datetime] = None, hasta: Optional[datetime] = None
) -> list[Grabado]:
    """Los análisis grabados de ese tramo, del más viejo al más nuevo.

    El archivo se abre en SOLO LECTURA, y de él se leen solo las grabaciones de esos días
    (puede pesar 2 GB). De cada una se toman las cuentas; lo que se le mandó a la IA y lo
    que contestó se sueltan sin mirarlos.
    """
    condiciones, valores = [], []
    if desde:
        condiciones.append("creado_en >= ?")
        valores.append(_como_la_escribe_el_motor(desde))
    if hasta:
        # Con un segundo de más: la hora exacta la decide la comparación de abajo.
        condiciones.append("creado_en < ?")
        valores.append(_como_la_escribe_el_motor(hasta + timedelta(seconds=1)))
    donde = f"WHERE {' AND '.join(condiciones)} " if condiciones else ""
    con = sqlite3.connect(ruta.resolve().as_uri() + "?mode=ro", uri=True, timeout=30)
    grabados: list[Grabado] = []
    try:
        filas = con.execute(
            "SELECT id, creado_en, factura_digitos, eps, modelo_ia, COALESCE(segundos, 0), "
            f"codigo_glosa, llamadas FROM glosa_grabada {donde}ORDER BY creado_en, id",
            valores,
        )
        for numero, creado, factura, entidad, modelo, segundos, codigo, llamadas in filas:
            cuando = _momento(creado or "")
            if cuando is None or (desde and cuando < desde) or (hasta and cuando >= hasta):
                continue
            ilegible = False
            try:
                crudas = json.loads(zlib.decompress(llamadas).decode("utf-8"))
            except (ValueError, zlib.error, TypeError):
                # adorno: una grabación dañada cuenta como análisis, y el informe dice cuántas
                crudas, ilegible = [], True
            grabados.append(
                Grabado(
                    numero=int(numero),
                    cuando=cuando,
                    factura=str(factura or ""),
                    entidad=str(entidad or "").strip().upper() or "SIN ENTIDAD",
                    modelo=str(modelo or "").strip(),
                    segundos=float(segundos or 0.0),
                    llamadas=[
                        LlamadaGrabada(
                            rol=str(ll.get("rol") or "principal"),
                            modelo=str(ll.get("modelo") or "").strip(),
                            segundos=float(ll.get("segundos") or 0.0),
                            fallo=motivo_del_fallo(str(ll.get("error") or "")),
                        )
                        for ll in (crudas if isinstance(crudas, list) else [])
                        if isinstance(ll, dict)
                    ],
                    codigo=str(codigo or "").strip().upper(),
                    ilegible=ilegible,
                )
            )
    finally:
        con.close()
    return grabados


def lotes_de(grabados: list[Grabado]) -> list[list[Grabado]]:
    """Las tandas de «Analizar todos»: los análisis de una misma factura con poco rato
    entre uno y el siguiente, aunque otro gestor haya analizado otra factura en medio.

    Los análisis llegan del más viejo al más nuevo, y los lotes salen en el orden en que
    empezaron."""
    lotes: list[list[Grabado]] = []
    abiertos: dict[str, list[Grabado]] = {}
    for g in grabados:
        lote = abiertos.get(g.factura) if g.factura else None
        if lote is not None and g.cuando - lote[-1].cuando <= PAUSA_QUE_PARTE_UN_LOTE:
            lote.append(g)
            continue
        lote = [g]
        lotes.append(lote)
        if g.factura:
            abiertos[g.factura] = lote
    return lotes


def _de_un_lote(lote: list[Grabado]) -> list[str]:
    """Cuánto duró un lote y cuánto de eso fue escribir. Lo demás es lo que pasa entre un
    escrito y el siguiente: leer los soportes, el mapa de folios, guardar y la página."""
    reloj = (lote[-1].cuando - lote[0].cuando).total_seconds()
    # Del primero no se sabe cuándo empezó: se cuentan los que tienen uno delante.
    con_anterior = lote[1:]
    escribir = sum(g.segundos for g in con_anterior)
    lo_demas = max(reloj - escribir, 0.0)
    por_analisis = reloj / len(con_anterior)
    parte = 100 * lo_demas / reloj if reloj else 0.0
    llamadas = sum(len(g.llamadas) for g in lote)

    def con(rol: str) -> int:
        return sum(1 for g in lote if any(ll.rol == rol for ll in g.llamadas))

    return [
        f"     {len(lote)} análisis de {lote[0].entidad} el {_hora(lote[0].cuando)}: "
        f"{_duracion(reloj)} de reloj, {_duracion(por_analisis)} por análisis.",
        f"        escribir el escrito: {_duracion(escribir / len(con_anterior))} por análisis"
        f" · lo demás (soportes, folios, guardar y la página): "
        f"{_duracion(lo_demas / len(con_anterior))} ({_coma(f'{parte:.0f}')} %)",
        "        llamadas a la IA: "
        + _coma(f"{llamadas / len(lote):.1f}")
        + f" por análisis · con reintento por defectos: {con('reintento')}"
        + f" · con refinamiento: {con('refinamiento')}",
    ]


def _fue_a_la_ia(llamada: LlamadaGrabada) -> bool:
    """La llamada se le pidió de verdad a la IA y contestó: ni falló ni estaba guardada."""
    return not llamada.fallo and llamada.segundos >= AL_INSTANTE


def _tipo_de_glosa(codigo: str) -> str:
    """Las dos letras del código: «TA0801» es de tarifas (TA). Lo que no tiene forma de
    código («N/A», un texto suelto) no es un tipo."""
    letras = re.match(r"[A-Z]{2}(?=\d)", codigo)
    return letras.group(0) if letras else "sin código"


def _por_tipo_de_glosa(grabados: list[Grabado]) -> list[str]:
    """Cuánto pesa cada tipo de glosa, del que más tiempo se llevó al que menos."""
    por_tipo: dict[str, list[Grabado]] = {}
    for g in grabados:
        por_tipo.setdefault(_tipo_de_glosa(g.codigo), []).append(g)
    salida = ["   Por tipo de glosa (las dos letras del código), del que más tiempo se llevó:"]
    for tipo, suyos in sorted(por_tipo.items(), key=lambda par: -sum(g.segundos for g in par[1]))[
        :8
    ]:
        llamadas = sum(len(g.llamadas) for g in suyos)
        salida.append(
            f"     {tipo}: {len(suyos)} análisis · escribir, "
            f"{_duracion(statistics.mean(g.segundos for g in suyos))} cada uno · "
            + _coma(f"{llamadas / len(suyos):.1f}")
            + " llamadas a la IA por análisis"
        )
    return salida


def bloque_de_grabaciones(grabados: list[Grabado]) -> list[str]:
    """El bloque «C)» del informe: lo que el motor grabó de cada análisis."""
    titulo = "C) LO QUE GRABÓ EL MOTOR DE CADA ANÁLISIS"
    if not grabados:
        return [f"{titulo}: ninguno en esos días."]
    segundos = [g.segundos for g in grabados]
    salida = [
        f"{titulo}: {len(grabados)} análisis, del {_hora(grabados[0].cuando)} al "
        f"{_hora(grabados[-1].cuando)}",
        f"   Escribir cada escrito tardó {_duracion(statistics.mean(segundos))} en promedio. "
        f"La mitad tardó menos de {_duracion(statistics.median(segundos))}, y el más largo, "
        f"{_duracion(max(segundos))}. Entre todos: {_duracion(sum(segundos))}.",
    ]
    llamadas = [ll for g in grabados for ll in g.llamadas]
    sin_ia = sum(1 for g in grabados if not g.llamadas and not g.ilegible)
    salida.append(
        "   Llamadas a la IA: "
        + _coma(f"{len(llamadas) / len(grabados):.1f}")
        + f" por análisis ({len(llamadas)} en total). Sin IA, con el texto del motor: {sin_ia}."
    )
    ilegibles = sum(1 for g in grabados if g.ilegible)
    if ilegibles:
        salida.append(
            f"     Grabaciones que no se pudieron leer: {ilegibles} (cuentan como análisis, "
            "sin sus llamadas)."
        )
    for rol in (*ROLES, *sorted({ll.rol for ll in llamadas} - set(ROLES))):
        del_rol = [ll for ll in llamadas if ll.rol == rol]
        if not del_rol:
            continue
        analisis_con = sum(1 for g in grabados if any(ll.rol == rol for ll in g.llamadas))
        parte = _coma(f"{100 * analisis_con / len(grabados):.0f}")
        renglon = (
            f"     {ROLES.get(rol, rol)}: {len(del_rol)} llamadas, en {analisis_con} análisis "
            f"({parte} %)"
        )
        contestaron = [ll.segundos for ll in del_rol if _fue_a_la_ia(ll)]
        if contestaron:
            renglon += (
                f"; {_duracion(statistics.mean(contestaron))} cada una, "
                f"y la más larga {_duracion(max(contestaron))}"
            )
        salida.append(renglon + ".")
    guardadas = sum(1 for ll in llamadas if not ll.fallo and ll.segundos < AL_INSTANTE)
    if guardadas:
        salida.append(
            f"     Respuestas que el motor ya tenía guardadas: {guardadas} (menos de "
            f"{_duracion(AL_INSTANTE)}, sin volver a pedirle a la IA). No entran en esos promedios."
        )
    fallos = Counter(ll.fallo for ll in llamadas if ll.fallo)
    if fallos:
        perdido = sum(ll.segundos for ll in llamadas if ll.fallo)
        salida.append(
            f"     No contestaron {sum(fallos.values())} ("
            + ", ".join(f"{motivo}: {n}" for motivo, n in fallos.most_common())
            + f"); en esperarlas se fueron {_duracion(perdido)}."
        )
    contesto = Counter(ll.modelo or "sin modelo anotado" for ll in llamadas if not ll.fallo)
    if contesto:
        salida.append(
            "   Quién contestó cada llamada: "
            + " · ".join(f"{m}: {n}" for m, n in contesto.most_common(6))
        )
    modelos = Counter(g.modelo or "sin modelo anotado" for g in grabados)
    salida.append(
        "   Quién escribió: " + " · ".join(f"{m}: {n}" for m, n in modelos.most_common(6))
    )
    por_entidad = Counter(g.entidad for g in grabados)
    salida.append(
        "   Por entidad: " + " · ".join(f"{e}: {n}" for e, n in por_entidad.most_common(8))
    )
    salida += _por_tipo_de_glosa(grabados)
    lotes = sorted((x for x in lotes_de(grabados) if len(x) >= 3), key=len, reverse=True)
    if lotes:
        salida.append("   Los lotes más grandes (análisis de una misma factura, uno tras otro):")
        for lote in lotes[:5]:
            salida += _de_un_lote(lote)
    else:
        salida.append("   No hay lotes de tres o más análisis de una misma factura.")
    return salida


# ── Cómo se dice ──────────────────────────────────────────────────────────


def _coma(numero: str) -> str:
    return numero.replace(".", ",")


def _duracion(segundos: float) -> str:
    """«38,2 s», «2 min 10 s», «1 h 5 min»."""
    if segundos < 60:
        return _coma(f"{segundos:.1f} s")
    minutos, resto = divmod(int(round(segundos)), 60)
    if minutos < 60:
        return f"{minutos} min {resto} s"
    horas, minutos = divmod(minutos, 60)
    return f"{horas} h {minutos} min"


def _hora(momento: Optional[datetime]) -> str:
    return momento.astimezone(BOGOTA).strftime("%d/%m/%Y %H:%M") if momento else "sin hora"


def _bloque(titulo: str, analisis: list[Analisis], nota: str = "") -> list[str]:
    if not analisis:
        return [f"{titulo}: ninguno en el registro."]
    totales = [a.tiempos["total"] for a in analisis]
    suma = sum(totales)
    salida = [
        f"{titulo}: {len(analisis)} análisis, del {_hora(analisis[0].inicio)} al "
        f"{_hora(analisis[-1].inicio)}" + (f" ({nota})" if nota else ""),
        f"   Cada análisis tardó {_duracion(statistics.mean(totales))} en promedio. La mitad "
        f"tardó menos de {_duracion(statistics.median(totales))}, y el más largo, "
        f"{_duracion(max(totales))}. Entre todos: {_duracion(suma)}.",
        "   En qué se fue el tiempo:",
    ]
    por_tramo = Counter()
    for a in analisis:
        for nombre, segundos in a.tiempos.items():
            if nombre != "total":
                por_tramo[nombre] += segundos
    for nombre, segundos in por_tramo.most_common():
        parte = _coma(f"{100 * segundos / suma if suma else 0:5.1f}")
        salida.append(
            f"     {parte} %  {_duracion(segundos / len(analisis)):>12} por análisis  "
            f"· {TRAMOS.get(nombre, nombre)}"
        )
    llamadas = [x for a in analisis for x in a.llamadas]
    if llamadas:
        modelos = Counter(modelo for modelo, _ms in llamadas)
        salida.append(
            "   Llamadas a la IA para escribir: "
            + _coma(f"{len(llamadas) / len(analisis):.1f}")
            + " por análisis"
            f"; cada una tardó {_duracion(statistics.mean(ms for _m, ms in llamadas) / 1000)} "
            "en promedio."
        )
        salida.append("     " + " · ".join(f"{m}: {n}" for m, n in modelos.most_common(6)))
    else:
        salida.append(
            "   Llamadas a la IA: el registro no trae ninguna con su duración para estos análisis."
        )
    escribieron = Counter(a.modelo for a in analisis if a.modelo)
    if escribieron:
        salida.append(
            "   Quién escribió: " + " · ".join(f"{m}: {n}" for m, n in escribieron.most_common(6))
        )
    folios = Counter(a.folios for a in analisis if a.folios)
    if folios:
        salida.append(
            "   El mapa de folios: " + " · ".join(f"{q}: {n}" for q, n in folios.most_common(8))
        )
    de_reanalizar = sum(1 for a in analisis if a.reanalisis)
    if de_reanalizar:
        salida.append(f"   De estos, {de_reanalizar} son de «Re-analizar».")
    con_reglas = [a for a in analisis if a.reglas]
    if con_reglas:
        # Cada regla cuenta una vez por análisis, aunque el registro la repita.
        reglas = Counter(regla for a in con_reglas for regla in set(a.reglas))
        salida.append(
            f"   Se le pidió a la IA escribir otra vez en {len(con_reglas)} análisis. "
            "La regla del motor que no pasó el primer escrito:"
        )
        salida.append("     " + " · ".join(f"{r}: {n}" for r, n in reglas.most_common(10)))
    lentos = sorted(analisis, key=lambda a: a.tiempos["total"], reverse=True)[:5]
    salida.append("   Los más lentos:")
    for a in lentos:
        partes = ", ".join(
            f"{n} {_duracion(s)}"
            for n, s in sorted(a.tiempos.items(), key=lambda par: -par[1])
            if n != "total" and s >= 1
        )
        glosa = f"GL-{a.glosa}" if a.glosa else "sin número"
        salida.append(
            f"     {_duracion(a.tiempos['total']):>12}  {glosa:<10} {_hora(a.inicio)}"
            + (f"  ({partes})" if partes else "")
        )
    return salida


def informe(
    analisis: list[Analisis],
    de_donde: str = "",
    grabados: Optional[list[Grabado]] = None,
    de_las_grabaciones: str = "",
    visto: Optional[dict[str, datetime]] = None,
    no_se_leyeron: str = "",
) -> str:
    """El informe completo, en renglones para leer o pegar en el chat.

    `grabados`: los análisis de las grabaciones, o None si no se encontró el archivo.
    `visto`: la hora del primer renglón del registro y la del último (`leer_registro`).
    `no_se_leyeron`: el error, si el archivo de grabaciones está pero no se dejó leer."""
    exactos = [a for a in analisis if a.exactos]
    de_antes = [a for a in analisis if not a.exactos]
    salida = ["EN QUÉ SE VA EL TIEMPO DE «ANALIZAR» (horas de Bogotá)"]
    if de_donde:
        salida.append(f"Registro: {de_donde}")
    if visto and visto.get("primero"):
        salida.append(
            f"   El registro va del {_hora(visto['primero'])} al {_hora(visto.get('ultimo'))}: "
            "lo de antes ya no está ahí."
        )
    if de_las_grabaciones:
        salida.append(f"Grabaciones: {de_las_grabaciones}")
    salida.append("")
    if not analisis:
        salida += [
            "A) y B) No hay ningún análisis en el registro para esos días.",
            "   El arranque del motor borra el registro cuando pasa de 5 MB. Lo de antes está",
            "   en las grabaciones (bloque C).",
        ]
    else:
        salida += _bloque("A) CON EL RENGLÓN DE TIEMPOS (desde el cambio del 03-12-2026)", exactos)
        salida.append("")
        salida += _bloque(
            "B) DE ANTES, reconstruidos del registro",
            de_antes,
            nota="sin lo que tarda guardar, que no dejaba renglón",
        )
        if exactos and de_antes:
            antes = statistics.mean(a.tiempos["total"] for a in de_antes)
            ahora = statistics.mean(a.tiempos["total"] for a in exactos)
            salida += [
                "",
                f"ANTES Y DESPUÉS: {_duracion(antes)} por análisis antes, {_duracion(ahora)} ahora.",
                "   Ojo: no son las mismas glosas. Sirve de guía, no de prueba.",
            ]
    salida.append("")
    if no_se_leyeron:
        salida += [
            "C) LO QUE GRABÓ EL MOTOR DE CADA ANÁLISIS: el archivo de grabaciones está, pero "
            "no se dejó leer.",
            f"   El error: {no_se_leyeron}",
            "   Vuelva a correr el comando. Si sale igual, pegue estos renglones en el chat.",
        ]
    elif grabados is None:
        salida += [
            "C) LO QUE GRABÓ EL MOTOR DE CADA ANÁLISIS: no se encontró el archivo de grabaciones",
            "   (data\\grabaciones_glosas.db). Si está en otra parte:",
            '   --grabaciones "D:\\...\\grabaciones_glosas.db"',
        ]
    else:
        salida += bloque_de_grabaciones(grabados)
    return "\n".join(salida)


def _dia(texto: str) -> date:
    """«2026-12-01» o «01-12-2026»."""
    texto = texto.strip()
    for forma in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto, forma).date()
        except ValueError:
            continue  # adorno: si no es esta forma de escribir la fecha, se prueba la siguiente
    raise argparse.ArgumentTypeError(f"No entiendo la fecha «{texto}»: escríbala 2026-12-01")


def tramo(
    desde: Optional[date], hasta: Optional[date], dias: int, ahora: Optional[datetime] = None
) -> tuple[datetime, Optional[datetime]]:
    """De cuándo a cuándo se mira, en UTC. Los días son los de Bogotá: `--desde` empieza
    a las 00:00 y `--hasta` incluye su día entero."""
    ahora = ahora or datetime.now(timezone.utc)
    fin = None
    if hasta:
        fin = datetime.combine(hasta + timedelta(days=1), time.min, BOGOTA).astimezone(timezone.utc)
    if desde:
        inicio = datetime.combine(desde, time.min, BOGOTA).astimezone(timezone.utc)
    else:
        inicio = (fin or ahora) - timedelta(days=max(dias, 1))
    return inicio, fin


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(
        description="En qué se va el tiempo de «Analizar»: solo lee el registro y las grabaciones."
    )
    p.add_argument(
        "--registro",
        action="append",
        type=Path,
        help="el registro del motor (por defecto, data\\servidor.log del repositorio)",
    )
    p.add_argument(
        "--grabaciones",
        type=Path,
        help="el archivo de grabaciones (por defecto, data\\grabaciones_glosas.db)",
    )
    p.add_argument("--dias", type=int, default=DIAS_POR_DEFECTO, help="cuántos días hacia atrás")
    p.add_argument("--desde", type=_dia, help="desde qué día (2026-12-01); manda sobre --dias")
    p.add_argument("--hasta", type=_dia, help="hasta qué día, con ese día incluido")
    p.add_argument("--salida", type=Path, help="un archivo de texto donde dejar el informe")
    args = p.parse_args(argv)

    for ruta in [*(args.registro or []), *([args.grabaciones] if args.grabaciones else [])]:
        if not ruta.exists():
            print(f"No existe: {ruta}")
            return 2
    registros = args.registro or [r for r in REGISTROS_POR_DEFECTO if r.exists()]
    grabaciones = args.grabaciones or (
        GRABACIONES_POR_DEFECTO if GRABACIONES_POR_DEFECTO.exists() else None
    )
    if not registros and grabaciones is None:
        print("No se encuentran el registro del motor (data\\servidor.log) ni las grabaciones")
        print("(data\\grabaciones_glosas.db). Corra este comando en el PC del motor, desde")
        print('C:\\motor-glosas\\repo, o dígale dónde están:  --registro "D:\\...\\servidor.log"')
        return 2
    desde, hasta = tramo(args.desde, args.hasta, args.dias)
    analisis: list[Analisis] = []
    visto: dict[str, datetime] = {}
    for ruta in registros:
        with ruta.open("r", encoding="utf-8", errors="replace") as archivo:
            analisis += [
                a
                for a in leer_registro(archivo, desde, visto)
                if not (hasta and a.inicio and a.inicio >= hasta)
            ]
    analisis.sort(key=lambda a: a.inicio or datetime.min.replace(tzinfo=timezone.utc))
    grabados: Optional[list[Grabado]] = None
    no_se_leyeron = ""
    if grabaciones:
        # Con muchos días puede tardar: que la pantalla no se quede muda. Va por la salida
        # de errores para que no se mezcle con el informe.
        print("Leyendo las grabaciones del motor…", file=sys.stderr, flush=True)
        try:
            grabados = leer_grabaciones(grabaciones, desde, hasta)
        except sqlite3.Error as e:
            # El archivo ocupado, dañado o sin su tabla: el informe sale con lo del
            # registro y dice el error, en vez de caerse con un texto técnico.
            no_se_leyeron = f"{type(e).__name__}: {e}"
    texto = informe(
        analisis,
        " · ".join(str(r) for r in registros),
        grabados,
        str(grabaciones) if grabaciones else "",
        visto,
        no_se_leyeron,
    )
    print(texto)
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(texto + "\n", encoding="utf-8")
        print(f"\nQuedó en: {args.salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
