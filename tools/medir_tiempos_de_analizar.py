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
   - los tramos de análisis seguidos de varias facturas, como el lote de una recepción.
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
    factura: str  # solo para juntar los lotes: no se imprime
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
            f"codigo_glosa, llamadas, entradas FROM glosa_grabada {donde}ORDER BY creado_en, id",
            valores,
        )
        for numero, creado, factura, entidad, modelo, segundos, codigo, llamadas, entradas in filas:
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
                    con_mapa=_llevo_el_mapa(entradas),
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


def _llevo_el_mapa(entradas: Optional[bytes]) -> Optional[bool]:
    """Si lo que recibió la IA traía el mapa de folios. None si no se puede leer."""
    try:
        contexto = json.loads(zlib.decompress(entradas).decode("utf-8")).get("contexto_pdf")
    except (ValueError, zlib.error, TypeError, AttributeError):
        return None  # adorno: una grabación dañada queda sin ese dato, y no se cuenta
    return MARCA_DEL_MAPA in str(contexto or "")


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
