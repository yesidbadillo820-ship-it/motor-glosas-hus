"""En qué se va el tiempo de «Analizar» y de «⚡ Analizar todos» (solo lee).

El 01-12-2026 «⚡ Analizar todos» iba a 1,6 minutos por análisis en la factura de POSITIVA
(163 análisis para 330 renglones) y no alcanzó a terminar antes de las 5. Para arreglarlo
bien hay que saber en qué se va ese tiempo. Eso está en dos sitios del PC del motor.

1. LAS GRABACIONES (`data\\grabaciones_glosas.db`). Desde el 28-09-2026 el motor guarda
   cada análisis, 120 días: cuánto tardó escribir el escrito y cada llamada a la IA, con
   su papel (la principal, el reintento por defectos o el refinamiento), el modelo que
   contestó y lo que tardó. De ahí sale el bloque «C)»: lo de los lotes de verdad, como
   el de POSITIVA del 01-12. De cada grabación salen solo cuentas y nombres de reglas del
   motor: el texto de la glosa, el del paciente y lo que se le mandó a la IA no se
   imprimen ni se guardan. Desde el 04-12-2026 dice además:
   - por qué se le pidió a la IA escribir otra vez: el pedido de reintento trae lo que el
     motor mandó corregir, y cada frase se reconoce por la regla del motor que la escribe
     (`reglas_del_motor`, sacadas del código de esta misma carpeta);
   - en cada lote, cuánto de lo que no es escribir va con cada tipo de glosa y con el mapa
     de folios (las de tarifas y de cobertura no lo llevan);
   - los tramos de análisis seguidos de varias facturas, como el lote de una recepción;
   - cómo quedaron los que se escribieron otra vez (LISTO o NO LISTO), y en qué facturas
     faltó la fecha del servicio, que es la del RIPS de la carpeta de la factura. Sin esa
     fecha el escrito no puede afirmar el contrato ni su tarifa (P-45): el 01-12 esa fue
     la regla por la que más se escribió dos veces (154 de 239 análisis).
2. EL REGISTRO (`data\\servidor.log`):
   - los renglones `[TIEMPOS] …` que cada análisis deja desde el 03-12-2026
     (`app/services/tiempos_del_analisis.py`): lo que tardó cada parte, exacto;
   - los análisis de antes, reconstruidos con los renglones que el motor ya escribía
     («Análisis solicitado», «Soportes auto-detectados inyectados», «Auditor forense»,
     «Análisis completado»), mientras el registro viejo siga ahí: el arranque del motor
     lo borra cuando pasa de 5 MB (04-12-2026: en el PC solo quedaban 2 análisis).

3. CON `--rips`, EL RIPS DE LAS FACTURAS A LAS QUE LES FALTÓ LA FECHA (bloque «D)»). Busca
   cada factura en el índice de soportes del motor (`data\\soportes_indice.json`) y abre
   sus RIPS con el lector del motor, para decir por qué faltó la fecha: la factura no
   tiene RIPS en la carpeta, el archivo no es un RIPS, no trae la fecha, es de otra
   factura o el servidor tarda más de lo que el motor espera. Y la busca también en el
   servidor de facturación electrónica, donde vive el RIPS de cada factura
   (`rips_localizador`). Hasta el 04-12-2026 el análisis de glosas no lo buscaba allá, y
   del expediente de radicación abría solo el primer RIPS; el bloque dice si con la
   versión de hoy esa factura ya tendría su fecha.

Qué NO hace: no abre la base del motor, no llama a la IA, no cambia nada. Las grabaciones
se abren en solo lectura, y solo se leen las de los días pedidos. No saca pacientes ni
correos: segundos, cuentas, el nombre de la entidad, el tipo de glosa (TA, SO…) y el
número de la glosa (GL-…) de las más lentas. El número de la factura sale solo donde
hace falta para ir a buscar su RIPS: en el renglón de la fecha del servicio y en el
bloque «D)», con el nombre de sus archivos de RIPS.

Uso, en el PC del motor, PowerShell normal, sin administrador:
    cd C:\\motor-glosas\\repo
    .\\tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd
    .\\tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --desde 2026-12-01 --hasta 2026-12-01
    .\\tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --dias 2
    .\\tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --desde 2026-12-01 --hasta 2026-12-01 --rips
    .\\tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --salida "D:\\USUARIO CARTERA\\Documents\\tiempos.txt"
"""

from __future__ import annotations

import argparse
import ast
import functools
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
#: El índice de soportes que el motor guarda en el disco (`soportes_autodiscovery_service`).
INDICE_POR_DEFECTO = RAIZ / "data" / "soportes_indice.json"
DIAS_POR_DEFECTO = 7
BOGOTA = timezone(timedelta(hours=-5))
# Dos análisis seguidos de la misma factura con menos de este rato entre uno y otro son
# del mismo lote de «Analizar todos».
PAUSA_QUE_PARTE_UN_LOTE = timedelta(minutes=20)
#: Y esto, un tramo de análisis seguidos de varias facturas. Más corto: entre una factura
#: y otra una persona se demora, y ese rato no es del motor.
PAUSA_QUE_PARTE_UN_TRAMO = timedelta(minutes=3)
#: Un tramo con menos análisis que estos no dice nada.
TRAMO_MINIMO = 10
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
    factura: str  # sus dígitos: para juntar los lotes y los análisis de una factura
    entidad: str
    modelo: str
    segundos: float
    llamadas: list[LlamadaGrabada] = field(default_factory=list)
    codigo: str = ""  # el código de la glosa (TA0801): de ahí sale el tipo
    ilegible: bool = False  # la grabación está dañada: cuenta, sin sus llamadas
    #: Las reglas del motor que el primer escrito no pasó, por las que se pidió otro.
    reglas: tuple[str, ...] = ()
    #: El escrito se armó con el mapa de folios a la vista. None: no se pudo saber.
    con_mapa: Optional[bool] = None
    #: El número de la factura como se escribió: solo sale en el renglón de la fecha.
    como_se_escribio: str = ""
    #: La fecha del servicio salió del RIPS de la carpeta. None: la grabación no lo dice.
    con_fecha_del_rips: Optional[bool] = None
    #: El escrito quedó NO LISTO. None: la grabación no lo dice.
    no_listo: Optional[bool] = None
    #: Quedó NO LISTO por afirmar el contrato o su tarifa sin la fecha del servicio.
    por_el_contrato: bool = False
    #: Las fechas del formulario: la de radicación de la factura y la de recepción de la
    #: glosa. Con ellas se busca la carpeta de la factura en el servidor de facturación
    #: electrónica.
    fecha_de_radicacion: Optional[date] = None
    fecha_de_recepcion: Optional[date] = None
    #: Si el análisis llegó sin número de factura: las facturas que nombra el texto de
    #: la glosa (07-12-2026). Vacío si el texto no nombra ninguna, o si llegó con número.
    facturas_del_texto: tuple[str, ...] = ()
    #: Con la bandera del quality gate encendida (`QUALITY_GATE_ENABLED`, F6). None: la
    #: grabación no lo dice.
    con_gate: Optional[bool] = None
    #: Por dónde llegó, por la etapa y la forma del texto (`por_donde_llego`). Vacío: la
    #: grabación no se dejó leer.
    por_donde: str = ""

    @property
    def fecha_del_formulario(self) -> Optional[date]:
        """La de radicación o, sin ella, la de recepción: como la toma el motor."""
        return self.fecha_de_radicacion or self.fecha_de_recepcion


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


# ── Por qué se pidió escribir otra vez ────────────────────────────────────
#
# El pedido de reintento que el motor le manda a la IA trae la lista de lo que hay que
# corregir (`validador_dictamen.construir_instruccion_retry`): «1. ❌ <mensaje>». Ese
# mensaje puede llevar datos de la glosa, así que no se imprime. Se reconoce por las
# palabras fijas con que empieza, y se dice el NOMBRE de la regla que lo escribe. Las
# palabras fijas de cada regla salen del código del motor que está en esta carpeta.

MARCA_DEL_REINTENTO = "TU RESPUESTA ANTERIOR TUVO DEFECTOS CRÍTICOS"
_LO_QUE_SE_PIDIO = re.compile(r"^\s*\d+\.\s*❌\s*(.+?)\s*$", re.M)
OTRO_MOTIVO = "otro motivo"
CARPETA_DE_LAS_REGLAS = RAIZ / "app" / "services"
#: Un comienzo más corto que esto no distingue una regla de otra.
COMIENZO_MINIMO = 12
#: Con esto empieza el mapa de folios dentro de lo que recibe la IA (`auditor_forense`).
MARCA_DEL_MAPA = "═══ EVIDENCIA FORENSE"
#: El campo del resultado con la fecha que el motor tomó del RIPS (`schemas.GlosaResult`):
#: va vacío cuando la fecha no salió del RIPS.
CAMPO_DE_LA_FECHA_DEL_RIPS = "fecha_servicio_rips"
#: La regla que pide escribir otra vez cuando el escrito afirma el contrato sin esa fecha,
#: y el motivo con que el escrito queda NO LISTO si insiste (`marcas_de_bloqueo`).
REGLA_DEL_CONTRATO_SIN_FECHA = "afirma_el_contrato_sin_fecha"
MOTIVO_DEL_CONTRATO_SIN_FECHA = (
    "Afirma la vigencia o la tarifa del contrato sin la fecha del servicio"
)
#: De cuántas facturas se dice el número en el renglón de la fecha, y de cuántas se abre
#: el RIPS con `--rips`.
FACTURAS_QUE_SE_NOMBRAN = 8
#: Lo que el motor espera el RIPS antes de seguir sin la fecha
#: (`rips_fechas_atencion.ESPERA_MAXIMA_S`), y lo que espera este comando, que no tiene afán.
ESPERA_DEL_MOTOR_S = 3.0
ESPERA_DE_ESTE_COMANDO_S = 30.0
#: En el servidor de facturación electrónica la factura está en la carpeta de su mes. De
#: la factura la grabación solo trae la fecha de radicación o de recepción de la glosa,
#: que es de meses después: se miran estos meses hacia cada lado de esa fecha.
MESES_ALREDEDOR = 6


def lo_que_se_pidio_corregir(pedido: str) -> list[str]:
    """Los mensajes de la lista de un pedido de reintento. Sin la marca, ninguno."""
    donde = (pedido or "").rfind(MARCA_DEL_REINTENTO)
    return _LO_QUE_SE_PIDIO.findall(pedido[donde:]) if donde >= 0 else []


class _Modulo:
    """Un archivo del motor, leído como código: sus textos fijos y sus funciones."""

    def __init__(self, ruta: Path):
        self.arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        self.constantes: dict[str, str] = {}
        self.alias: dict[str, str] = {}
        self.funciones: dict[str, list[ast.AST]] = {}
        self._padre: dict[int, ast.AST] = {}
        for nodo in ast.walk(self.arbol):
            for hijo in ast.iter_child_nodes(nodo):
                self._padre[id(hijo)] = nodo
            if isinstance(nodo, ast.ImportFrom):
                for a in nodo.names:
                    self.alias[a.asname or a.name] = a.name
            elif isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.funciones.setdefault(nodo.name, []).append(nodo)
        for nodo in self.arbol.body:
            if (
                isinstance(nodo, ast.Assign)
                and len(nodo.targets) == 1
                and isinstance(nodo.targets[0], ast.Name)
                and isinstance(nodo.value, ast.Constant)
                and isinstance(nodo.value.value, str)
            ):
                self.constantes[nodo.targets[0].id] = nodo.value.value

    def funcion_de(self, nodo: ast.AST) -> Optional[ast.AST]:
        """La función dentro de la cual está escrito ese pedazo de código."""
        actual = self._padre.get(id(nodo))
        while actual is not None and not isinstance(
            actual, (ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            actual = self._padre.get(id(actual))
        return actual


class _Codigo:
    """Los archivos de una carpeta del motor, leídos a medida que hacen falta."""

    def __init__(self, carpeta: Path):
        self.carpeta = carpeta
        self._modulos: dict[Path, _Modulo] = {}
        self._textos: dict[Path, str] = {}

    def archivos(self) -> list[Path]:
        return sorted(self.carpeta.glob("*.py"))

    def texto(self, ruta: Path) -> str:
        if ruta not in self._textos:
            self._textos[ruta] = ruta.read_text(encoding="utf-8")
        return self._textos[ruta]

    def modulo(self, ruta: Path) -> _Modulo:
        if ruta not in self._modulos:
            self._modulos[ruta] = _Modulo(ruta)
        return self._modulos[ruta]

    def _donde_esta(self, nombre: str) -> list[_Modulo]:
        marca = f"def {nombre}("
        return [
            self.modulo(ruta)
            for ruta in self.archivos()
            if marca in self.texto(ruta) and nombre in self.modulo(ruta).funciones
        ]

    def comienzos(
        self, nodo: ast.AST, m: _Modulo, parte: Optional[int] = None, hondo: int = 0
    ) -> list[tuple[str, bool]]:
        """Con qué palabras fijas puede empezar un texto, y si es fijo entero.

        Sigue lo que el código hace para armarlo: un texto con datos adentro (se queda con
        lo de antes del primer dato), dos textos pegados, un «esto o aquello», una variable
        de la misma función y lo que devuelve una función del motor."""
        if hondo > 4:
            return []
        if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
            return [(nodo.value, True)]
        if isinstance(nodo, ast.JoinedStr):
            fijo = []
            for v in nodo.values:
                if not (isinstance(v, ast.Constant) and isinstance(v.value, str)):
                    return [("".join(fijo), False)]
                fijo.append(v.value)
            return [("".join(fijo), True)]
        if isinstance(nodo, ast.BinOp) and isinstance(nodo.op, ast.Add):
            salida = []
            for izquierdo, entero in self.comienzos(nodo.left, m, parte, hondo):
                if not entero:
                    salida.append((izquierdo, False))
                    continue
                derechos = self.comienzos(nodo.right, m, parte, hondo) or [("", False)]
                salida += [(izquierdo + derecho, e) for derecho, e in derechos]
            return salida
        if isinstance(nodo, ast.IfExp):
            return self.comienzos(nodo.body, m, parte, hondo) + self.comienzos(
                nodo.orelse, m, parte, hondo
            )
        if isinstance(nodo, ast.Tuple) and parte is not None and parte < len(nodo.elts):
            return self.comienzos(nodo.elts[parte], m, None, hondo)
        if isinstance(nodo, ast.Name):
            if nodo.id in m.constantes:
                return [(m.constantes[nodo.id], True)]
            funcion = m.funcion_de(nodo)
            salida = []
            for otro in ast.walk(funcion) if funcion is not None else ():
                if not isinstance(otro, ast.Assign):
                    continue
                for destino in otro.targets:
                    if isinstance(destino, ast.Name) and destino.id == nodo.id:
                        salida += self.comienzos(otro.value, m, None, hondo + 1)
                    elif isinstance(destino, ast.Tuple):
                        for i, d in enumerate(destino.elts):
                            if isinstance(d, ast.Name) and d.id == nodo.id:
                                salida += self.comienzos(otro.value, m, i, hondo + 1)
            return salida
        if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name):
            nombre = m.alias.get(nodo.func.id, nodo.func.id)
            salida = []
            for otro in [m] if nombre in m.funciones else self._donde_esta(nombre):
                for funcion in otro.funciones[nombre]:
                    for r in ast.walk(funcion):
                        if isinstance(r, ast.Return) and r.value is not None:
                            salida += self.comienzos(r.value, otro, parte, hondo + 1)
            return salida
        return []


@functools.lru_cache(maxsize=4)
def reglas_del_motor(carpeta: Path = CARPETA_DE_LAS_REGLAS) -> tuple[tuple[str, str], ...]:
    """(palabras fijas con que empieza el mensaje, nombre de la regla) de cada cosa que el
    motor le sabe pedir corregir a la IA, del comienzo más largo al más corto.

    Sale de los `{"regla": …, "mensaje": …}` del código de esa carpeta. Una regla cuyo
    nombre lleva un dato («frase_prohibida_<frase>») sale con «…» en ese sitio. Si dos
    reglas empiezan su mensaje igual, ese comienzo no sirve para distinguirlas y no entra.
    Si el código no se deja leer, vuelve vacío: todo queda como «otro motivo»."""
    de_cada_comienzo: dict[str, set[str]] = {}
    try:
        codigo = _Codigo(Path(carpeta))
        for ruta in codigo.archivos():
            texto = codigo.texto(ruta)
            if '"regla"' not in texto or '"mensaje"' not in texto:
                continue
            m = codigo.modulo(ruta)
            for nodo in ast.walk(m.arbol):
                if not isinstance(nodo, ast.Dict):
                    continue
                claves = {
                    k.value: v
                    for k, v in zip(nodo.keys, nodo.values, strict=True)
                    if isinstance(k, ast.Constant)
                }
                if "regla" not in claves or "mensaje" not in claves:
                    continue
                nombres = codigo.comienzos(claves["regla"], m)
                if len(nombres) != 1 or not nombres[0][0]:
                    continue
                nombre = nombres[0][0] + ("" if nombres[0][1] else "…")
                for comienzo, _ in codigo.comienzos(claves["mensaje"], m):
                    if len(comienzo) >= COMIENZO_MINIMO:
                        de_cada_comienzo.setdefault(comienzo, set()).add(nombre)
    except (OSError, SyntaxError, ValueError, RecursionError) as e:
        print(f"No se pudieron leer las reglas del motor: {type(e).__name__}", file=sys.stderr)
        return ()
    unicos = [(c, next(iter(n))) for c, n in de_cada_comienzo.items() if len(n) == 1]
    return tuple(sorted(unicos, key=lambda par: (-len(par[0]), par[0])))


def regla_de(mensaje: str, reglas: Iterable[tuple[str, str]]) -> str:
    """El nombre de la regla del motor que escribe ese mensaje, o «otro motivo»."""
    mensaje = (mensaje or "").strip()
    for comienzo, regla in reglas:
        if mensaje.startswith(comienzo):
            return regla
    return OTRO_MOTIVO


def _como_la_escribe_el_motor(momento: datetime) -> str:
    """La hora como la guarda la grabadora en `creado_en`: en UTC y hasta el segundo."""
    return momento.astimezone(timezone.utc).isoformat(timespec="seconds")


def leer_grabaciones(
    ruta: Path, desde: Optional[datetime] = None, hasta: Optional[datetime] = None
) -> list[Grabado]:
    """Los análisis grabados de ese tramo, del más viejo al más nuevo.

    El archivo se abre en SOLO LECTURA, y de él se leen solo las grabaciones de esos días
    (puede pesar 2 GB). De cada una se toman las cuentas. De lo que se le mandó a la IA se
    miran dos cosas y se suelta el resto: el pedido del primer reintento, para decir el
    nombre de las reglas que el primer escrito no pasó, y si llevaba el mapa de folios.
    Del resultado, tres: si la fecha del servicio salió del RIPS, si quedó NO LISTO y si
    fue por afirmar el contrato sin esa fecha. El escrito no se lee.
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
            "codigo_glosa, llamadas, entradas, factura, resultado "
            f"FROM glosa_grabada {donde}ORDER BY creado_en, id",
            valores,
        )
        for (
            numero,
            creado,
            factura,
            entidad,
            modelo,
            segundos,
            codigo,
            llamadas,
            entradas,
            escrita,
            resultado,
        ) in filas:
            cuando = _momento(creado or "")
            if cuando is None or (desde and cuando < desde) or (hasta and cuando >= hasta):
                continue
            ilegible = False
            try:
                crudas = json.loads(zlib.decompress(llamadas).decode("utf-8"))
            except (ValueError, zlib.error, TypeError):
                # adorno: una grabación dañada cuenta como análisis, y el informe dice cuántas
                crudas, ilegible = [], True
            crudas = [
                ll for ll in (crudas if isinstance(crudas, list) else []) if isinstance(ll, dict)
            ]
            con_fecha, no_listo, por_el_contrato = _del_resultado(resultado)
            entro = _de_las_entradas(entradas)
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
                        for ll in crudas
                    ],
                    codigo=str(codigo or "").strip().upper(),
                    ilegible=ilegible,
                    reglas=_reglas_del_primer_reintento(crudas),
                    con_mapa=entro.con_mapa,
                    como_se_escribio=str(escrita or "").strip().upper(),
                    con_fecha_del_rips=con_fecha,
                    no_listo=no_listo,
                    por_el_contrato=por_el_contrato,
                    fecha_de_radicacion=entro.de_radicacion,
                    fecha_de_recepcion=entro.de_recepcion,
                    facturas_del_texto=entro.del_texto,
                    con_gate=entro.con_gate,
                    por_donde=entro.por_donde,
                )
            )
    finally:
        con.close()
    return grabados


def _reglas_del_primer_reintento(llamadas: list[dict]) -> tuple[str, ...]:
    """Las reglas que el primer escrito no pasó: las del primer pedido de reintento. Los
    que siguen repiten esa lista y le suman lo nuevo."""
    for ll in llamadas:
        if ll.get("rol") != "reintento":
            continue
        pedido = lo_que_se_pidio_corregir(str(ll.get("user") or ""))
        if pedido:
            reglas = reglas_del_motor()
            return tuple(sorted({regla_de(mensaje, reglas) for mensaje in pedido}))
    return ()


@dataclass(frozen=True)
class LoQueEntro:
    """Lo que se mira de lo que entró a un análisis grabado. Lo que no se puede leer va
    en None (o vacío)."""

    #: Lo que recibió la IA traía el mapa de folios.
    con_mapa: Optional[bool] = None
    #: La fecha de radicación de la factura y la de recepción de la glosa del formulario.
    de_radicacion: Optional[date] = None
    de_recepcion: Optional[date] = None
    #: Si llegó sin número de factura, las que nombra el texto de la glosa.
    del_texto: tuple[str, ...] = ()
    #: Con la bandera del quality gate encendida.
    con_gate: Optional[bool] = None
    #: Por dónde llegó (`por_donde_llego`).
    por_donde: str = ""


def _de_las_entradas(entradas: Optional[bytes]) -> LoQueEntro:
    """Lo que se mira de lo que entró al análisis (`LoQueEntro`). Del texto de la glosa
    solo salen las facturas que nombra y su forma: ni nombres ni observaciones."""
    try:
        leido = json.loads(zlib.decompress(entradas).decode("utf-8"))
        contexto = leido.get("contexto_pdf")
    except (ValueError, zlib.error, TypeError, AttributeError):
        return LoQueEntro()  # adorno: una grabación dañada queda sin esos datos
    data = leido.get("data")
    data = data if isinstance(data, dict) else {}
    fechas: list[Optional[date]] = []
    for campo in ("fecha_radicacion", "fecha_recepcion"):
        try:
            fechas.append(date.fromisoformat(str(data.get(campo) or "")[:10]))
        except ValueError:
            fechas.append(None)  # adorno: el formulario no traía esa fecha
    texto = str(data.get("tabla_excel") or "")
    con_numero = any(c.isdigit() for c in str(data.get("numero_factura") or ""))
    banderas = leido.get("banderas")
    con_gate = None
    if isinstance(banderas, dict) and "QUALITY_GATE_ENABLED" in banderas:
        con_gate = str(banderas.get("QUALITY_GATE_ENABLED") or "").strip().lower() in (
            "1",
            "true",
            "yes",
            "on",
        )
    return LoQueEntro(
        con_mapa=MARCA_DEL_MAPA in str(contexto or ""),
        de_radicacion=fechas[0],
        de_recepcion=fechas[1],
        del_texto=() if con_numero else facturas_que_nombra(texto),
        con_gate=con_gate,
        por_donde=por_donde_llego(str(data.get("etapa") or ""), texto),
    )


# 07-12-2026. El 01-12, 148 análisis del Dispensario llegaron sin número de factura, y
# sin él el motor no busca el RIPS. Para saber si el texto de la glosa la traía: las
# HUS que nombra y, si no nombra ninguna, el número rotulado como factura o el que va
# solo en la primera celda. Son las formas que reconoce el rescate de la ruta
# (`_facturas_candidatas` en app/api/routers/analizar.py), menos su lector de CUPS:
# aquí solo se descarta el número que el texto rotula como CUPS o escribe como plata.
# Una prueba compara las dos con los mismos textos. Del texto no sale nada más: ni
# nombres ni observaciones.
_HUS_EN_EL_TEXTO = re.compile(r"\bHUS[\s-]?0*(\d{4,12})\b", re.IGNORECASE)
_ROTULADA_EN_EL_TEXTO = re.compile(
    r"\b(?:FACTURA|FACT|FV)(?![A-ZÁÉÍÓÚÑ])\.?\s*"
    r"(?:(?:N[°ºO]|NRO|NUM(?:ERO)?)\.?\s*|[#:\-]\s*)*0*(\d{5,9})\b",
    re.IGNORECASE,
)
# 07-12-2026 (segunda corrida en el PC). La fila pegada de un Excel cuya primera columna
# es la factura sin «HUS» («576726<tab>CO0701…»): el rescate de la ruta la cuenta, y
# esta medición decía que el texto no nombraba ninguna.
_SOLA_EN_LA_PRIMERA_CELDA = re.compile(r"\s*0*(\d{5,9})[ ]*(?:[\t\r\n]|$)")
_CUPS_ROTULADO = re.compile(r"\bCUPS\b\W{0,3}0*(\d{4,9})\b", re.IGNORECASE)
_EN_PESOS = re.compile(r"\$\s*(\d[\d.,]*)")


def facturas_que_nombra(texto: str) -> tuple[str, ...]:
    """Las facturas que nombra el texto de una glosa, sin repetir y como las escribe el
    HUS (HUS0000582761): las HUS y, si no hay ninguna, los números rotulados como
    factura («FACTURA 582761», «FV: 582761») y el que va solo en la primera celda
    («582761<tab>TA0201…»). No cuenta el número que el texto da como CUPS o como plata."""
    texto = texto or ""
    numeros = [m.group(1) for m in _HUS_EN_EL_TEXTO.finditer(texto)]
    if not numeros:
        otra_cosa = {int(m.group(1)) for m in _CUPS_ROTULADO.finditer(texto)}
        otra_cosa |= {int(re.sub(r"\D", "", m.group(1)) or 0) for m in _EN_PESOS.finditer(texto)}
        primera = _SOLA_EN_LA_PRIMERA_CELDA.match(texto)
        candidatos = ([primera.group(1)] if primera else []) + [
            m.group(1) for m in _ROTULADA_EN_EL_TEXTO.finditer(texto)
        ]
        numeros = [n for n in candidatos if int(n) not in otra_cosa]
    return tuple(dict.fromkeys(f"HUS{int(n):010d}" for n in numeros))


# 07-12-2026. Por dónde llegó un análisis, por la etapa con que llegó y la forma de su
# texto. Sirve para saber de dónde debía salir la factura de los que llegaron sin ella.
# La grabación no guarda la ruta: esto se deduce, y el informe lo dice así.
#: La página «Analizar glosa» manda una de estas etapas (sus botones).
ETAPAS_DE_LA_PAGINA = frozenset({"INICIAL", "RATIFICACION", "RESPUESTA"})
POR_LA_LISTA = "«Analizar glosa», con el texto que arma la lista de conceptos de la factura"
POR_UNA_FILA_DEL_DGH = (
    "«Analizar glosa», con una fila del DGH pegada (el código de glosa y el número del concepto)"
)
POR_UNA_FILA = "«Analizar glosa», con una fila de Excel pegada"
POR_UN_TEXTO = "«Analizar glosa», con un texto pegado o escrito"
POR_EL_LIBRO = "una glosa guardada en el motor («Responder en Analizar», «Re-analizar» o «Rehacer»)"
POR_LA_IMPORTACION = "la importación masiva de un Excel"
POR_SALUD_TOTAL = "el robot de Salud Total"
#: De dónde debía salir la factura en cada camino.
DE_DONDE_SALE_LA_FACTURA: dict[str, str] = {
    POR_LA_LISTA: "del campo «N° Factura», que se llena al buscar la factura",
    # El número del concepto también da la factura (PN-61). Antes del arreglo del
    # 07-12-2026 el motor lo miraba solo al guardar el escrito (`_persistir_y_responder`);
    # con él, también antes de buscar los soportes y el RIPS
    # (`_factura_del_concepto_del_libro`). El arreglo se fusionó el 09-12-2026 (#1444):
    # lo analizado antes de que el motor del PC se reiniciara con esa versión va sin él
    # (09-12-2026, el informe decía «desde el 07-12» y los 52 de ese día no lo tenían).
    POR_UNA_FILA_DEL_DGH: (
        "del campo «N° Factura» o del concepto guardado con ese número. Antes del "
        "arreglo del 07-12-2026, que se fusionó el 09-12-2026 (#1444), el motor miraba "
        "ese número solo al guardar el escrito; con él, también antes de buscar los "
        "soportes y el RIPS. Lo analizado antes de que el motor se reiniciara con esa "
        "versión va sin el arreglo. Si uno de después llegó sin factura, el concepto no "
        "estaba en el motor, era de varias facturas o de otro código"
    ),
    POR_UNA_FILA: "del campo «N° Factura» o de la fila pegada",
    POR_UN_TEXTO: "del campo «N° Factura» o del texto pegado",
    POR_EL_LIBRO: "de la glosa guardada en el motor",
    POR_LA_IMPORTACION: "de la segunda columna del Excel",
    POR_SALUD_TOTAL: "del archivo de Salud Total",
}
_IMPORTACION_MASIVA = re.compile(r"\s*\S+\s+VALOR GLOSADO\s")
# El texto que arma la página con la lista de conceptos (`cargarConceptoDeFactura` y
# `_textoDelGrupo` en static/index.html): sus partes van unidas con « - ».
_DE_LA_LISTA = re.compile(r" - (?:Valor objetado: \$|LA MISMA GLOSA EN \d+ RENGLONES)")


def es_una_fila_del_dgh(texto: str) -> bool:
    """La fila del DGH pegada: el código de glosa en la primera columna y el número del
    concepto (5 a 12 cifras) en la segunda. Es la forma que reconoce el motor
    (`factura_del_concepto_dgh.numero_del_concepto` y `codigo_de_la_fila`); una prueba
    compara las dos."""
    celdas = [c.strip() for c in (texto or "").split("\t")]
    return (
        len(celdas) >= 2
        and bool(re.fullmatch(r"\d{5,12}", celdas[1]))
        and bool(re.sub(r"[^A-Z0-9]", "", celdas[0].upper()))
    )


def por_donde_llego(etapa: str, texto: str) -> str:
    """Por dónde llegó el análisis, por la etapa y la forma del texto. La importación
    masiva arma «<código> VALOR GLOSADO <valor> …», y el robot de Salud Total manda la
    etapa «RESPUESTA GLOSA». La página manda una de sus tres etapas; lo que se rehace de
    una glosa guardada va con la etapa guardada («RESPUESTA A GLOSA» en lo importado)."""
    etapa = " ".join((etapa or "").upper().split())
    if etapa == "RESPUESTA GLOSA":
        return POR_SALUD_TOTAL
    if _IMPORTACION_MASIVA.match(texto or ""):
        return POR_LA_IMPORTACION
    if etapa not in ETAPAS_DE_LA_PAGINA:
        return POR_EL_LIBRO
    if _DE_LA_LISTA.search(texto or ""):
        return POR_LA_LISTA
    if es_una_fila_del_dgh(texto):
        return POR_UNA_FILA_DEL_DGH
    if "\t" in (texto or ""):
        return POR_UNA_FILA
    return POR_UN_TEXTO


def _llevo_el_mapa(entradas: Optional[bytes]) -> Optional[bool]:
    """Si lo que recibió la IA traía el mapa de folios. None si no se puede leer."""
    return _de_las_entradas(entradas).con_mapa


def _del_resultado(resultado: Optional[bytes]) -> tuple[Optional[bool], Optional[bool], bool]:
    """(la fecha salió del RIPS, quedó NO LISTO, fue por afirmar el contrato sin la fecha).

    Lo que la grabación no dice va en None: una grabación dañada o de antes de que el
    motor guardara ese dato no cuenta ni para un lado ni para el otro."""
    try:
        leido = json.loads(zlib.decompress(resultado).decode("utf-8"))
    except (ValueError, zlib.error, TypeError):
        return None, None, False  # adorno: sin el resultado, esos datos quedan sin saberse
    if not isinstance(leido, dict):
        return None, None, False
    con_fecha = (
        bool(leido[CAMPO_DE_LA_FECHA_DEL_RIPS]) if CAMPO_DE_LA_FECHA_DEL_RIPS in leido else None
    )
    no_listo = bool(leido["bloqueado_para_radicar"]) if "bloqueado_para_radicar" in leido else None
    motivos = leido.get("motivos_bloqueo")
    por_el_contrato = any(
        MOTIVO_DEL_CONTRATO_SIN_FECHA in m
        for m in (motivos if isinstance(motivos, list) else [])
        if isinstance(m, str)
    )
    return con_fecha, no_listo, por_el_contrato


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

    salida = [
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
    # Lo que no fue escribir, de cada análisis: desde que terminó el anterior hasta que
    # este empezó a escribirse. Ahí van sus soportes y su mapa de folios, y guardar el
    # anterior.
    fuera = [
        (g, max((g.cuando - anterior.cuando).total_seconds() - g.segundos, 0.0))
        for anterior, g in zip(lote, lote[1:], strict=False)
    ]
    por_tipo: dict[str, list[float]] = {}
    for g, segundos in fuera:
        por_tipo.setdefault(_tipo_de_glosa(g.codigo), []).append(segundos)
    salida.append(
        "        lo demás, por tipo de glosa: "
        + " · ".join(
            f"{tipo}: {_duracion(statistics.mean(suyos))} ({len(suyos)})"
            for tipo, suyos in sorted(por_tipo.items(), key=lambda par: -len(par[1]))[:6]
        )
    )
    con_mapa = [segundos for g, segundos in fuera if g.con_mapa]
    sin_mapa = [segundos for g, segundos in fuera if g.con_mapa is False]
    if con_mapa or sin_mapa:
        partes = []
        if con_mapa:
            partes.append(
                f"con el mapa de folios: {_duracion(statistics.mean(con_mapa))} ({len(con_mapa)})"
            )
        if sin_mapa:
            partes.append(f"sin el mapa: {_duracion(statistics.mean(sin_mapa))} ({len(sin_mapa)})")
        salida.append("        lo demás, " + " · ".join(partes))
    return salida


def tramos_seguidos(grabados: list[Grabado]) -> list[list[Grabado]]:
    """Los análisis que van uno tras otro con poco rato entre ellos, de cualquier factura:
    el lote de una recepción, un robot que vuelve a analizar, o una persona de a uno."""
    tramos: list[list[Grabado]] = []
    for g in grabados:
        if tramos and g.cuando - tramos[-1][-1].cuando <= PAUSA_QUE_PARTE_UN_TRAMO:
            tramos[-1].append(g)
        else:
            tramos.append([g])
    return tramos


def _de_un_tramo(tramo: list[Grabado]) -> str:
    reloj = (tramo[-1].cuando - tramo[0].cuando).total_seconds()
    con_anterior = tramo[1:]
    escribir = sum(g.segundos for g in con_anterior)
    entidades = Counter(g.entidad for g in tramo)
    facturas = len({g.factura for g in tramo if g.factura})
    return (
        f"     {len(tramo)} análisis el {_hora(tramo[0].cuando)} ("
        + ", ".join(f"{e}: {n}" for e, n in entidades.most_common(2))
        + f"; {facturas} facturas): {_duracion(reloj)} de reloj, "
        f"{_duracion(reloj / len(con_anterior))} por análisis · escribir, "
        f"{_duracion(escribir / len(con_anterior))} · lo demás, "
        f"{_duracion(max(reloj - escribir, 0.0) / len(con_anterior))}"
    )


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


def _como_quedaron(reescritos: list[Grabado]) -> list[str]:
    """Cómo quedaron los análisis en que se pidió escribir otra vez: LISTO o NO LISTO. Y
    de los que se reescribieron por afirmar el contrato sin la fecha, cuántos insistieron."""
    sabidos = [g for g in reescritos if g.no_listo is not None]
    if not sabidos:
        return []
    no_listos = sum(1 for g in sabidos if g.no_listo)
    salida = [
        f"     Cómo quedaron esos {len(sabidos)} después de escribirse otra vez: LISTO, "
        f"{len(sabidos) - no_listos} · NO LISTO, {no_listos}."
    ]
    del_contrato = [g for g in sabidos if REGLA_DEL_CONTRATO_SIN_FECHA in g.reglas]
    if del_contrato:
        insistieron = sum(1 for g in del_contrato if g.por_el_contrato)
        salida.append(
            f"     De los {len(del_contrato)} de «{REGLA_DEL_CONTRATO_SIN_FECHA}», quedaron NO "
            f"LISTO por lo mismo {insistieron}: ahí la IA volvió a afirmar el contrato."
        )
    return salida


def facturas_sin_la_fecha(
    grabados: list[Grabado],
) -> list[tuple[str, str, int, int, tuple[Optional[date], Optional[date]]]]:
    """(factura, entidad, análisis sin la fecha del RIPS, análisis en total, las dos
    fechas del formulario) de cada factura en que a algún análisis le faltó la fecha, de
    la que más tiene a la que menos. Las fechas: (radicación, recepción).

    Solo cuentan los análisis en que la grabación dice si la fecha salió del RIPS."""
    por_factura: dict[str, list[Grabado]] = {}
    for g in grabados:
        if g.factura and g.con_fecha_del_rips is not None:
            por_factura.setdefault(g.factura, []).append(g)
    filas = []
    for suyos in por_factura.values():
        sin_fecha = sum(1 for g in suyos if not g.con_fecha_del_rips)
        if sin_fecha:
            nombre = next(
                (g.como_se_escribio for g in suyos if g.como_se_escribio), suyos[0].factura
            )
            con_fechas = next((g for g in suyos if g.fecha_del_formulario), suyos[0])
            del_formulario = (con_fechas.fecha_de_radicacion, con_fechas.fecha_de_recepcion)
            filas.append((nombre, suyos[0].entidad, sin_fecha, len(suyos), del_formulario))
    return sorted(filas, key=lambda f: (-f[2], f[0]))


def _nombradas(filas: list[tuple], como) -> str:
    """Las primeras facturas de la lista, y cuántas más hay."""
    dichas = " · ".join(como(f) for f in filas[:FACTURAS_QUE_SE_NOMBRAN])
    resto = len(filas) - FACTURAS_QUE_SE_NOMBRAN
    return dichas + (f" · y {resto} más" if resto > 0 else "")


def _los_sin_numero(sin_fecha: list[Grabado]) -> list[str]:
    """Los renglones de los análisis que llegaron sin número de factura: de qué entidad,
    si el texto de la glosa nombraba la factura y por dónde llegaron (07-12-2026)."""
    sueltos = [g for g in sin_fecha if not g.factura]
    entidades = Counter(g.entidad for g in sueltos)
    una = [g for g in sueltos if len(g.facturas_del_texto) == 1]
    varias = sum(1 for g in sueltos if len(g.facturas_del_texto) > 1)
    ninguna = len(sueltos) - len(una) - varias
    nombradas = {g.facturas_del_texto[0] for g in una}
    if not una and not varias:
        que_nombraba = (
            "El texto de la glosa no nombraba la factura."
            if len(sueltos) == 1
            else f"En ninguno de los {len(sueltos)} el texto de la glosa nombraba la factura."
        )
    else:
        partes = []
        if una:
            partes.append(
                f"una sola factura en {len(una)} (de {len(nombradas)} "
                + ("factura" if len(nombradas) == 1 else "facturas")
                + ")"
            )
        if varias:
            partes.append(f"varias en {varias}")
        que_nombraba = (
            "El texto de la glosa nombraba "
            + " y ".join(partes)
            + (f"; en {ninguna}, ninguna." if ninguna else ".")
        )
    salida = [
        f"     Sin número de factura {'llegó' if len(sueltos) == 1 else 'llegaron'} "
        f"{len(sueltos)} ("
        + ", ".join(f"{e}: {n}" for e, n in entidades.most_common(4))
        + "): sin el número, el motor no busca el RIPS. "
        + que_nombraba,
        "     Por dónde llegaron (se deduce de la etapa y de la forma del texto: la grabación "
        "no guarda el camino):",
    ]
    caminos = Counter(g.por_donde or "no se sabe (la grabación no se dejó leer)" for g in sueltos)
    for camino, n in caminos.most_common():
        donde = DE_DONDE_SALE_LA_FACTURA.get(camino)
        salida.append(
            f"       {n} por {camino}" + (f": ahí la factura sale {donde}." if donde else ".")
        )
    return salida


#: Las entidades que el quality gate mandaba siempre a Claude, por ser de una «familia
#: crítica» (`ia_router.enrutar`), hasta el arreglo de P-295 (09-12-2026). Una prueba
#: comprueba que el gate ya no las manda.
ENTIDADES_QUE_EL_GATE_MANDABA_A_CLAUDE = (
    "FAMISANAR, POSITIVA, FOMAG, SUMIMEDICAL, la PPL, la Policía, el Dispensario y las "
    "demás de las Fuerzas Militares"
)


def _escribio_claude(g: Grabado) -> bool:
    modelo = (g.modelo or "").lower()
    return modelo.startswith("anthropic/") or "claude" in modelo


def _con_el_gate(grabados: list[Grabado]) -> list[str]:
    """Cuántos análisis pasaron con la bandera del quality gate encendida y quién los
    escribió (07-12-2026). Hasta el arreglo de P-295 (09-12-2026), con el gate la glosa
    «compleja» iba primero a Claude, que es la IA de pago; lo mide `MEDIR_QUALITY_GATE.cmd`."""
    con = [g for g in grabados if g.con_gate]
    if not con:
        return []

    def de_claude(lista: list[Grabado]) -> tuple[int, int]:
        con_ia = [g for g in lista if g.llamadas]
        return sum(1 for g in con_ia if _escribio_claude(g)), len(con_ia)

    claude, con_ia = de_claude(con)
    renglon = (
        "   Con la bandera del quality gate encendida (QUALITY_GATE_ENABLED): "
        f"{len(con)} de {len(grabados)} análisis."
    )
    if con_ia:
        renglon += (
            f" De los que escribió la IA con ella, Claude (la IA de pago) escribió {claude} "
            f"de {con_ia}"
        )
        sin_claude, sin_con_ia = de_claude([g for g in grabados if g.con_gate is False])
        renglon += f"; sin ella, {sin_claude} de {sin_con_ia}." if sin_con_ia else "."
    return [
        renglon,
        "     Hasta el arreglo de P-295 (09-12-2026), con el gate la glosa «compleja» iba "
        f"primero a Claude: toda la de {ENTIDADES_QUE_EL_GATE_MANDABA_A_CLAUDE}, y la de "
        "las demás desde $ 1 millón, ratificada o extemporánea, con dos códigos o más, sin "
        "código o de más de 800 letras. Desde ese arreglo, a Claude va solo lo que iba sin "
        "el gate: el caso que el análisis marca como difícil y lo que el administrador pide "
        "con «IA de pago». Cuánto cuesta lo dice MEDIR_QUALITY_GATE.cmd.",
    ]


def _la_fecha_del_servicio(grabados: list[Grabado]) -> list[str]:
    """A cuántos análisis les faltó la fecha del servicio (la del RIPS), y de qué facturas."""
    sabidos = [g for g in grabados if g.con_fecha_del_rips is not None]
    if not sabidos:
        return []
    sin_fecha = [g for g in sabidos if not g.con_fecha_del_rips]
    renglon = (
        "   La fecha del servicio (sale del RIPS que está en la carpeta de la factura): la "
        f"tuvieron {len(sabidos) - len(sin_fecha)} análisis"
    )
    if not sin_fecha:
        return [renglon + ", y no le faltó a ninguno."]
    filas = facturas_sin_la_fecha(grabados)
    sueltos = sum(1 for g in sin_fecha if not g.factura)
    salida = [
        renglon
        + f" · les faltó a {len(sin_fecha)}"
        + (f", de {len(filas)} facturas" if filas else "")
        + (
            (f" (y {sueltos} sin número de factura)" if filas else ", todos sin número de factura")
            if sueltos
            else ""
        )
        + "."
    ]
    if sueltos:
        salida += _los_sin_numero(sin_fecha)
    en_ninguno = [f for f in filas if f[2] == f[3]]
    en_algunos = [f for f in filas if f[2] != f[3]]
    if en_ninguno:
        salida.append(
            f"     Sin la fecha en ninguno de sus análisis, {len(en_ninguno)}: "
            + _nombradas(en_ninguno, lambda f: f"{f[0]} ({f[1]}, {f[2]})")
        )
    if en_algunos:
        salida.append(
            f"     Con la fecha en unos análisis y en otros no, {len(en_algunos)}: "
            + _nombradas(en_algunos, lambda f: f"{f[0]} ({f[1]}, sin la fecha {f[2]} de {f[3]})")
        )
    por_afirmar = sum(1 for g in sin_fecha if REGLA_DEL_CONTRATO_SIN_FECHA in g.reglas)
    salida.append(
        "     Sin esa fecha el escrito no puede afirmar el contrato ni su tarifa. De esos "
        f"{len(sin_fecha)}, a {por_afirmar} se les pidió escribir otra vez por afirmarlo."
    )
    salida.append(
        "     Para saber por qué faltó (si la factura tiene RIPS en la carpeta y qué dice), "
        "corra este mismo comando con --rips al final."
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
    con_reglas = [g for g in grabados if g.reglas]
    if con_reglas:
        reglas = Counter(regla for g in con_reglas for regla in g.reglas)
        salida.append(
            f"   Por qué se le pidió escribir otra vez, en {len(con_reglas)} análisis: la regla "
            "del motor que no pasó el primer escrito, y en cuántos."
        )
        salida.append("     " + " · ".join(f"{r}: {n}" for r, n in reglas.most_common(12)))
        solas = Counter(g.reglas[0] for g in con_reglas if len(g.reglas) == 1)
        if solas:
            salida.append(
                f"     Por una sola regla, {sum(solas.values())}: "
                + " · ".join(f"{r}: {n}" for r, n in solas.most_common(6))
            )
        if reglas.get(OTRO_MOTIVO):
            salida.append(
                f"     «{OTRO_MOTIVO}» es una frase que el motor de hoy no escribe con esas palabras."
            )
        salida += _como_quedaron(con_reglas)
    salida += _la_fecha_del_servicio(grabados)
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
    salida += _con_el_gate(grabados)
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
    tramos = sorted(
        (
            t
            for t in tramos_seguidos(grabados)
            if len(t) >= TRAMO_MINIMO and len({g.factura for g in t}) > 1
        ),
        key=len,
        reverse=True,
    )
    if tramos:
        minutos = int(PAUSA_QUE_PARTE_UN_TRAMO.total_seconds() // 60)
        salida.append(
            "   Los tramos seguidos más largos (análisis de varias facturas, con menos de "
            f"{minutos} min entre uno y el siguiente):"
        )
        salida += [_de_un_tramo(t) for t in tramos[:4]]
        salida.append(
            "     Si los analizó una persona de a uno, en «lo demás» va también lo que tardó "
            "en pasar al siguiente."
        )
    return salida


# ── Por qué faltó la fecha del RIPS (--rips) ──────────────────────────────
# 04-12-2026. El 01-12 a 154 de 239 análisis les faltó la fecha del servicio, y por eso el
# escrito se pidió dos veces. Las grabaciones dicen en qué facturas faltó, y no por qué.
# Eso está en la carpeta de la factura: si tiene RIPS, cuál lee el motor y qué trae. El
# motor guarda en el disco la lista de los archivos de cada factura (su índice de
# soportes), así que no hay que recorrer el servidor: se abre solo el RIPS de esas
# facturas, con el mismo lector del motor.


def _llave_del_indice(factura: str) -> str:
    """El número con que el índice guarda la factura (`normalizar_factura` del motor)."""
    numero = re.search(r"\d+", factura or "")
    return (numero.group(0).lstrip("0") or "0") if numero else ""


def archivos_en_el_indice(
    ruta: Path, facturas: Iterable[str]
) -> tuple[dict[str, Optional[list[dict]]], Optional[datetime]]:
    """(los archivos que el índice tiene de cada factura, cuándo se armó el índice).

    De una factura que no está en el índice va None. El índice de verdad pesa más de
    100 MB: no se arma entero en la memoria, se busca cada factura en el archivo y se
    lee solo su lista."""
    crudo = ruta.read_bytes()
    comienzo = re.search(rb'"indice"\s*:\s*\{', crudo)
    if not comienzo:
        raise ValueError("el archivo no tiene la forma del índice de soportes del motor")
    armado = re.search(rb'"construido_en"\s*:\s*(\d+(?:\.\d+)?)', crudo)
    cuando = (
        datetime.fromtimestamp(float(armado.group(1)), timezone.utc)
        if armado and float(armado.group(1)) > 0
        else None
    )
    salida: dict[str, Optional[list[dict]]] = {}
    for factura in facturas:
        llave = _llave_del_indice(factura)
        donde = (
            re.compile(rb'"' + llave.encode("ascii") + rb'"\s*:\s*\[').search(crudo, comienzo.end())
            if llave
            else None
        )
        salida[factura] = _la_lista(crudo, donde.end() - 1) if donde else None
    return salida, cuando


def _la_lista(crudo: bytes, desde: int) -> Optional[list[dict]]:
    """La lista que empieza en ese corchete. Se lee por pedazos cada vez más grandes: la
    de una factura ocupa pocos KB, y el archivo entero, más de 100 MB."""
    tamano = 256 * 1024
    while True:
        pedazo = crudo[desde : desde + tamano].decode("utf-8", errors="ignore")
        try:
            filas, _ = json.JSONDecoder().raw_decode(pedazo)
        except ValueError:
            if desde + tamano >= len(crudo):
                return None  # adorno: una lista cortada o dañada se da por no encontrada
            tamano *= 8
            continue
        return [f for f in filas if isinstance(f, dict)] if isinstance(filas, list) else None


def los_rips_que_lee_el_motor(archivos: list[dict]) -> list[dict]:
    """Los archivos que el índice tiene como RIPS, en el orden en que los ve el motor
    (por nombre). El motor abre solo el primero (`rips_fechas_atencion`)."""
    return sorted(
        (a for a in archivos if a.get("tipo") == "rips" and a.get("ruta")),
        key=lambda a: str(a.get("nombre_archivo") or ""),
    )


def _lector_del_motor():
    """El lector de RIPS del motor. Carga sus librerías: por eso solo con `--rips`."""
    if str(RAIZ) not in sys.path:
        sys.path.insert(0, str(RAIZ))
    from app.services.rips_fechas_atencion import fechas_de_archivo

    return fechas_de_archivo


def leer_un_rips(ruta: str, lector, espera: float = ESPERA_DE_ESTE_COMANDO_S):
    """(lo que leyó el lector, los segundos que tardó). Si el servidor no responde en
    `espera` segundos, (None, espera): un servidor colgado no deja el comando esperando."""
    import threading
    import time as reloj

    leido: list = []

    def en_el_hilo() -> None:
        try:
            leido.append(lector(ruta))
        except Exception as e:  # noqa: BLE001 - lo que falle se dice en el informe
            leido.append(e)

    inicio = reloj.monotonic()
    hilo = threading.Thread(target=en_el_hilo, name="medir-rips", daemon=True)
    hilo.start()
    hilo.join(espera)
    tardo = reloj.monotonic() - inicio
    return (leido[0] if leido else None), tardo


#: Los nombres de los campos de un RIPS (Res. 2275 de 2023). De un error de estructura se
#: dice solo el campo: el resto del mensaje puede traer el valor, que es del paciente.
_CAMPO_DEL_RIPS = re.compile(
    r"\b(?:usuarios|servicios|consultas|procedimientos|urgencias|hospitalizacion|"
    r"medicamentos|otrosServicios|recienNacidos)(?:\.\w+)*"
)
_PROBLEMA_DE_ESTRUCTURA = "el RIPS no cumple la estructura de la Resolución 2275"


def que_dice_el_rips(leido, factura: str, tardo: float) -> tuple[str, bool]:
    """(lo que se dice de ese archivo, si da la fecha del servicio de esa factura)."""
    if leido is None:
        return f"el servidor no respondió en {_duracion(tardo)}", False
    if isinstance(leido, Exception):
        return f"no se pudo leer ({type(leido).__name__})", False
    espera = f" · se leyó en {_coma(f'{tardo:.1f}')} s"
    if tardo > ESPERA_DEL_MOTOR_S:
        espera += f": el motor espera {_coma(f'{ESPERA_DEL_MOTOR_S:.0f}')} s y sigue sin la fecha"
    suya = _llave_del_indice(str(getattr(leido, "factura", "") or ""))
    if suya and suya != _llave_del_indice(factura):
        return f"es el RIPS de otra factura ({leido.factura}){espera}", False
    ingreso = getattr(leido, "fecha_ingreso", None)
    if ingreso is not None:
        tipo = str(getattr(leido, "tipo_atencion", "") or "").lower()
        return (
            f"da la fecha: ingreso el {ingreso.strftime('%d/%m/%Y')}"
            + (f" ({tipo})" if tipo else "")
            + espera,
            True,
        )
    problema = str(getattr(leido, "problema", "") or "no dice por qué")
    if problema.startswith(_PROBLEMA_DE_ESTRUCTURA):
        campo = _CAMPO_DEL_RIPS.search(problema)
        problema = _PROBLEMA_DE_ESTRUCTURA + (f" (campo {campo.group(0)})" if campo else "")
    return f"no da la fecha: {problema}{espera}", False


def _de_mas_a_menos(par: tuple[str, int]) -> tuple[int, str]:
    """Para ordenar una cuenta: primero lo que más hay, y lo empatado por nombre."""
    return -par[1], par[0]


def _fecha_del_archivo(archivo: dict) -> str:
    try:
        momento = datetime.fromtimestamp(float(archivo.get("fecha_mod") or 0), timezone.utc)
    except (ValueError, OverflowError, OSError, TypeError):
        return ""  # adorno: sin la fecha del archivo, el renglón sale sin ella
    return f", del {_hora(momento)}" if momento.year > 2000 else ""


def _en_la_carpeta_de_radicacion(
    factura: str, archivos: Optional[list[dict]], lector, espera: float
) -> tuple[list[str], Optional[int], int]:
    """(lo que hay hoy de esa factura en el índice, cuál de sus RIPS da la fecha, cuántos
    RIPS tiene). El segundo va en None si ninguno la da."""
    if archivos is None:
        return ["      El índice del motor no tiene ningún archivo de esa factura."], None, 0
    candidatos = los_rips_que_lee_el_motor(archivos)
    if not candidatos:
        tipos = Counter(str(a.get("tipo_codigo") or "otro") for a in archivos)
        return (
            [
                f"      El índice tiene {len(archivos)} archivos de esa factura y ninguno es un "
                "RIPS ("
                + ", ".join(
                    f"{tipo}: {n}" for tipo, n in sorted(tipos.items(), key=_de_mas_a_menos)[:8]
                )
                + ")."
            ],
            None,
            0,
        )
    salida = [
        f"      RIPS en el índice: {len(candidatos)}, en el orden en que los prueba el motor."
    ]
    primero_que_la_da: Optional[int] = None
    for n, archivo in enumerate(candidatos):
        print(f"   …abriendo {archivo.get('nombre_archivo')}", file=sys.stderr, flush=True)
        leido, tardo = leer_un_rips(str(archivo["ruta"]), lector, espera)
        dicho, da_la_fecha = que_dice_el_rips(leido, factura, tardo)
        if da_la_fecha and primero_que_la_da is None:
            primero_que_la_da = n
        salida.append(
            f"        {n + 1}. {archivo.get('nombre_archivo')} "
            f"({archivo.get('tamano_kb') or 0} KB{_fecha_del_archivo(archivo)}): {dicho}"
        )
    return salida, primero_que_la_da, len(candidatos)


def _localizador_del_motor():
    """(dónde está el servidor de facturación electrónica, cómo se busca allá un RIPS, en
    qué meses lo busca el análisis de glosas), los tres del motor (`rips_localizador`)."""
    if str(RAIZ) not in sys.path:
        sys.path.insert(0, str(RAIZ))
    from app.services import rips_localizador

    return (
        rips_localizador.raiz_facturacion_electronica(),
        functools.partial(rips_localizador.localizar, meses_alrededor=MESES_ALREDEDOR),
        rips_localizador.periodos_donde_buscar,
    )


_SERVIDOR_FE = "      En el servidor de facturación electrónica: "


def _en_facturacion_electronica(
    factura: str, del_formulario: Optional[date], localizar, lector, espera: float
) -> tuple[str, bool, str]:
    """(lo que hay de esa factura en el servidor de facturación electrónica, si da la
    fecha del servicio, la carpeta del mes donde está)."""
    if del_formulario is None:
        return (
            _SERVIDOR_FE + "no se buscó: la grabación no trae la fecha de radicación ni la "
            "de recepción, y sin ella no se sabe en qué mes buscar.",
            False,
            "",
        )
    print(f"   …buscando {factura} en facturación electrónica", file=sys.stderr, flush=True)
    ubicado, tardo = leer_un_rips(factura, lambda f: localizar(f, del_formulario), espera)
    if ubicado is None:
        return _SERVIDOR_FE + f"no respondió en {_duracion(tardo)}.", False, ""
    if isinstance(ubicado, Exception):
        return _SERVIDOR_FE + f"no se pudo buscar ({type(ubicado).__name__}).", False, ""
    donde = str(getattr(ubicado, "ruta", "") or "")
    if not donde:
        problema = str(getattr(ubicado, "problema", "") or "")
        meses = sorted(set(re.findall(r"\b20\d{4}\b", problema)))
        if "No se encontró" in problema and meses:
            return _SERVIDOR_FE + f"no está (se miró de {meses[0]} a {meses[-1]}).", False, ""
        return _SERVIDOR_FE + (problema or "no se encontró."), False, ""
    archivo = Path(donde)
    # La carpeta del mes: <servidor>/<AAAAMM>/FACTURAS_SALUD/<factura>/[RIPS/]Rips_….json
    mes = next((p for p in reversed(archivo.parts) if re.fullmatch(r"20\d{4}", p)), "")
    leido, tardo = leer_un_rips(donde, lector, espera)
    dicho, da_la_fecha = que_dice_el_rips(leido, factura, tardo)
    return (
        _SERVIDOR_FE + archivo.name + (f" (carpeta del mes {mes})" if mes else "") + f": {dicho}",
        da_la_fecha,
        mes,
    )


def _de_una_factura(
    factura: str,
    archivos: Optional[list[dict]],
    lector,
    espera: float,
    del_formulario: tuple[Optional[date], Optional[date]] = (None, None),
    localizar=None,
    meses_del_motor=None,
) -> list[str]:
    """Lo que hay hoy de esa factura en la carpeta de radicación (el índice del motor) y,
    si se da `localizar`, en el servidor de facturación electrónica. Y qué se saca de ahí:
    si con la versión de hoy del motor esa factura ya tendría su fecha.

    `del_formulario`: (radicación de la factura, recepción de la glosa).
    `meses_del_motor`: en qué meses busca el análisis con esas dos fechas."""
    salida, da_en_radicacion, cuantos = _en_la_carpeta_de_radicacion(
        factura, archivos, lector, espera
    )
    da_en_facturacion, mes = False, ""
    if localizar is not None and da_en_radicacion != 0:
        dicho, da_en_facturacion, mes = _en_facturacion_electronica(
            factura, del_formulario[0] or del_formulario[1], localizar, lector, espera
        )
        salida.append(dicho)
    if da_en_radicacion == 0:
        salida.append(
            "      → Hoy el motor sí saca la fecha. El día del análisis no la tuvo: o el "
            "archivo llegó después, o el servidor no respondió a tiempo."
        )
    elif da_en_radicacion is not None:
        salida.append(
            f"      → El primero no da la fecha y el {da_en_radicacion + 1} sí. Hasta el "
            "04-12-2026 el motor abría solo el primero; desde esa versión los prueba todos, y "
            "saca la fecha."
        )
    elif da_en_facturacion:
        donde_busca = list(meses_del_motor(*del_formulario)) if meses_del_motor else []
        if mes and mes in donde_busca:
            salida.append(
                "      → El RIPS que sirve está en el servidor de facturación electrónica. "
                "Hasta el 04-12-2026 el análisis no lo buscaba allá; desde esa versión sí, y "
                "saca la fecha."
            )
        else:
            salida.append(
                "      → El RIPS que sirve está en el servidor de facturación electrónica, en un "
                "mes donde el análisis no busca"
                + (f" (busca en {', '.join(donde_busca)})" if donde_busca else "")
                + ": hay que ampliar esos meses. Es un arreglo del motor."
            )
    elif cuantos:
        salida.append("      → Ninguno da la fecha: el motor no tiene de dónde sacarla.")
    else:
        salida.append("      → No hay RIPS de esa factura: el motor no tiene de dónde sacarla.")
    return salida


def sueltas_por_factura(grabados: list[Grabado]) -> list[tuple]:
    """Los análisis sin la fecha que llegaron sin número de factura y cuyo texto nombraba
    UNA, juntados por esa factura: (factura, entidad, cuántos, (radicación, recepción)),
    de la que más tiene a la que menos (07-12-2026)."""
    por_factura: dict[str, list[Grabado]] = {}
    for g in grabados:
        if g.con_fecha_del_rips is False and not g.factura and len(g.facturas_del_texto) == 1:
            por_factura.setdefault(g.facturas_del_texto[0], []).append(g)
    filas = []
    for factura, suyos in por_factura.items():
        con_fechas = next((g for g in suyos if g.fecha_del_formulario), suyos[0])
        del_formulario = (con_fechas.fecha_de_radicacion, con_fechas.fecha_de_recepcion)
        filas.append((factura, suyos[0].entidad, len(suyos), del_formulario))
    return sorted(filas, key=lambda f: (-f[2], f[0]))


def _de_una_factura_sin_numero(
    factura: str,
    archivos: Optional[list[dict]],
    lector,
    espera: float,
    del_formulario: tuple[Optional[date], Optional[date]],
    localizar=None,
) -> list[str]:
    """Lo que hay hoy de la factura que nombraba el texto de un análisis sin número, y si
    con ese número el motor habría sacado la fecha (07-12-2026)."""
    salida, da_en_radicacion, _cuantos = _en_la_carpeta_de_radicacion(
        factura, archivos, lector, espera
    )
    da_en_facturacion = False
    if localizar is not None and da_en_radicacion != 0:
        dicho, da_en_facturacion, _mes = _en_facturacion_electronica(
            factura, del_formulario[0] or del_formulario[1], localizar, lector, espera
        )
        salida.append(dicho)
    if archivos is None:
        salida.append(
            "      → El servidor de radicación no la tiene, y por eso el motor no la tomó del "
            "texto: solo la toma si ese servidor tiene archivos de ella."
            + (
                " Su RIPS sí está en facturación electrónica: con el número, el motor "
                "sacaría la fecha."
                if da_en_facturacion
                else ""
            )
        )
        return salida
    if da_en_radicacion is not None:
        con_el_numero = "con el número, el motor sacaría la fecha de ese RIPS"
    elif da_en_facturacion:
        con_el_numero = "con el número, el motor sacaría la fecha de facturación electrónica"
    else:
        con_el_numero = "ni ahí ni en facturación electrónica hay un RIPS que dé la fecha"
    salida.append(
        "      → Hoy el servidor de radicación sí la tiene, y "
        + con_el_numero
        + ". El día del análisis el motor no la tomó del texto: o el texto no la daba como "
        "la de la fila, o los archivos llegaron después."
    )
    return salida


def bloque_de_los_rips(
    grabados: list[Grabado],
    indice: Path,
    lector=None,
    espera: float = ESPERA_DE_ESTE_COMANDO_S,
    servidor_fe=None,
) -> list[str]:
    """El bloque «D)»: por qué faltó la fecha del RIPS en las facturas que más la echaron
    de menos.

    `lector`: el de RIPS del motor, si no se da otro (las pruebas dan el suyo).
    `servidor_fe`: (dónde está el servidor de facturación electrónica, cómo se busca allá
    un RIPS, en qué meses lo busca el análisis); si no se da, los del motor."""
    titulo = "D) POR QUÉ FALTÓ LA FECHA DEL RIPS"
    filas = facturas_sin_la_fecha(grabados)
    sueltas = sueltas_por_factura(grabados)
    if not filas and not sueltas:
        # 07-12-2026: el 07-12 a 35 análisis les faltó la fecha, todos sin número de
        # factura y sin una factura en el texto, y aquí decía «no le faltó a ninguna».
        sin_que_buscar = sum(1 for g in grabados if g.con_fecha_del_rips is False and not g.factura)
        if sin_que_buscar == 1:
            return [
                f"{titulo}: le faltó a 1 análisis, que llegó sin número de factura y con un "
                "texto que no nombraba una sola factura: no hay factura que buscar. Por "
                "dónde llegó está en el bloque C."
            ]
        if sin_que_buscar:
            return [
                f"{titulo}: les faltó a {sin_que_buscar} análisis, que llegaron sin número "
                "de factura y con un texto que no nombraba una sola factura: no hay factura "
                "que buscar. Por dónde llegaron está en el bloque C."
            ]
        return [f"{titulo}: en esos días no le faltó a ninguna factura."]
    if not indice.exists():
        return [
            f"{titulo}: no se encontró el índice de soportes del motor ({indice}).",
            '   Si está en otra parte:  --indice "D:\\...\\soportes_indice.json"',
        ]
    miradas = filas[:FACTURAS_QUE_SE_NOMBRAN]
    sueltas_miradas = sueltas[:FACTURAS_QUE_SE_NOMBRAN]
    try:
        archivos, armado = archivos_en_el_indice(
            indice, [f[0] for f in miradas] + [s[0] for s in sueltas_miradas]
        )
    except (OSError, ValueError) as e:
        return [f"{titulo}: el índice de soportes no se dejó leer ({type(e).__name__}: {e})."]
    try:
        lector = lector or _lector_del_motor()
        raiz_fe, localizar, meses_del_motor = servidor_fe or _localizador_del_motor()
    except Exception as e:  # noqa: BLE001 - sin las librerías del motor se dice, y ya
        return [
            f"{titulo}: no se pudo cargar el lector de RIPS del motor "
            f"({type(e).__name__}). Corra el comando en el PC del motor, desde "
            "C:\\motor-glosas\\repo.",
        ]
    salida = [
        f"{titulo} (lo que hay hoy de cada factura, según el índice de soportes del motor"
        + (f", armado el {_hora(armado)}" if armado else "")
        + ")",
    ]
    if raiz_fe:
        salida.append(
            f"   Se busca también en el servidor de facturación electrónica ({raiz_fe}), "
            f"{MESES_ALREDEDOR} meses a cada lado de la fecha del formulario. El análisis de "
            "glosas busca allá desde el 04-12-2026, en menos meses."
        )
    else:
        localizar = None
        salida.append(
            "   En el servidor de facturación electrónica no se buscó: este PC no lo tiene "
            "configurado (config\\facturacion_electronica_root.txt)."
        )
    if miradas:
        salida.append(
            f"   Las {len(miradas)} facturas con más análisis sin la fecha"
            + (f", de {len(filas)}" if len(filas) > len(miradas) else "")
            + ":"
        )
    for factura, entidad, sin_fecha, total, del_formulario in miradas:
        salida.append(f"   {factura} · {entidad} · sin la fecha en {sin_fecha} de {total} análisis")
        salida += _de_una_factura(
            factura,
            archivos.get(factura),
            lector,
            espera,
            del_formulario,
            localizar,
            meses_del_motor,
        )
    if sueltas_miradas:
        salida.append(
            "   Los análisis que llegaron SIN número de factura, por la factura que nombraba "
            "el texto de la glosa"
            + (
                f" (las {len(sueltas_miradas)} con más, de {len(sueltas)})"
                if len(sueltas) > len(sueltas_miradas)
                else ""
            )
            + ":"
        )
    for factura, entidad, cuantos, del_formulario in sueltas_miradas:
        salida.append(
            f"   {factura} · {entidad} · la nombraba el texto de {cuantos} análisis sin número"
        )
        salida += _de_una_factura_sin_numero(
            factura, archivos.get(factura), lector, espera, del_formulario, localizar
        )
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
    de_los_rips: Optional[list[str]] = None,
) -> str:
    """El informe completo, en renglones para leer o pegar en el chat.

    `grabados`: los análisis de las grabaciones, o None si no se encontró el archivo.
    `visto`: la hora del primer renglón del registro y la del último (`leer_registro`).
    `no_se_leyeron`: el error, si el archivo de grabaciones está pero no se dejó leer.
    `de_los_rips`: el bloque «D)» ya armado (`bloque_de_los_rips`), si se pidió `--rips`."""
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
    if de_los_rips:
        salida += ["", *de_los_rips]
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
    p.add_argument(
        "--rips",
        action="store_true",
        help="de las facturas a las que les faltó la fecha del servicio, abre su RIPS y dice "
        "por qué (lee el índice de soportes del motor y los RIPS del servidor)",
    )
    p.add_argument(
        "--indice",
        type=Path,
        help="el índice de soportes del motor (por defecto, data\\soportes_indice.json)",
    )
    args = p.parse_args(argv)

    for ruta in [
        *(args.registro or []),
        *([args.grabaciones] if args.grabaciones else []),
        *([args.indice] if args.indice else []),
    ]:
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
    de_los_rips: Optional[list[str]] = None
    if args.rips:
        if grabados:
            print(
                "Buscando el RIPS de las facturas sin la fecha (se abre uno por uno)…",
                file=sys.stderr,
                flush=True,
            )
            de_los_rips = bloque_de_los_rips(grabados, args.indice or INDICE_POR_DEFECTO)
        else:
            de_los_rips = [
                "D) POR QUÉ FALTÓ LA FECHA DEL RIPS: sin las grabaciones de esos días no se "
                "sabe a qué facturas les faltó."
            ]
    texto = informe(
        analisis,
        " · ".join(str(r) for r in registros),
        grabados,
        str(grabaciones) if grabaciones else "",
        visto,
        no_se_leyeron,
        de_los_rips,
    )
    print(texto)
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(texto + "\n", encoding="utf-8")
        print(f"\nQuedó en: {args.salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
