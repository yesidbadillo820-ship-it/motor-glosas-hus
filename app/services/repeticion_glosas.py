"""Repetir las glosas grabadas con el código de hoy, sin llamar a la IA.

POR QUÉ EXISTE (28-09-2026)
---------------------------
Para saber si un arreglo mejora los escritos, hasta hoy había que volver a
correr el lote con la IA de verdad y leer el PDF. Con la grabadora
(`grabadora_glosas.py`) cada glosa queda guardada con lo que la IA contestó.
Aquí se vuelve a pasar cada una por el motor de hoy, devolviéndole a cada
llamada la respuesta grabada: lo único que cambia es el código. Sale gratis,
se repite cuantas veces haga falta y no hay que pedirle nada al auditor.

QUÉ DICE DE CADA GLOSA
----------------------
  · IGUAL: el escrito, sus avisos y sus decisiones salieron idénticos.
  · CAMBIÓ: algo cambió, sin bloqueos ni avisos nuevos. El detalle dice qué:
    las frases, los avisos que se fueron, la acción o la plata que decidió.
  · PEOR: apareció un bloqueo para radicar, un hallazgo del verificador de
    citas o un hallazgo grave de más. Esto es lo primero que hay que mirar.
  · NO SE PUDO: el análisis reventó, o el código de hoy le pidió a la IA algo
    que la corrida grabada no le pidió (esa glosa hay que correrla de verdad).

No hay «MEJOR». Que se vaya un bloqueo puede ser el arreglo… o un control que
se rompió y dejó de avisar: la repetición no los distingue, así que lo dice
en el detalle de CAMBIÓ y lo decide una persona (revisión del 28-09).

LO QUE NO PRUEBA
----------------
La respuesta de la IA es la de la primera vez. Si el arreglo cambia lo que se
le pide a la IA (el prompt), la repetición no dice qué contestaría ahora: eso
solo lo dice una corrida real. El informe cuenta en cuántas glosas el prompt de
hoy ya no es el que se grabó. Los contratos, las tarifas y los soportes del
share se leen como están hoy, no como estaban el día de la grabación.
"""

from __future__ import annotations

import asyncio
import collections
import contextlib
import difflib
import html
import json
import os
import re
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Iterator, Optional

from app.core.logging_utils import logger
from app.services import grabadora_glosas as grab

# En la repetición nada sale del PC: ni la IA de verdad ni la analítica. El
# auditor pre-IA (MULTI_AGENT_HABILITADO) llama a Anthropic por su cuenta, por
# fuera de las funciones que se interceptan, así que va apagado.
_APAGADO_EN_LA_REPETICION = {
    "MULTI_AGENT_HABILITADO": "0",
    "POSTHOG_API_KEY": "",
    "GLOSA_GRABAR_GLOSAS": "0",
}

#: Cómo empiezan los avisos que pone la pantalla de «Analizar glosa»
#: (`app/api/routers/analizar.py`) antes y después del análisis: los de los soportes
#: del servidor y del auditor forense, y el de lo que subió el gestor y no se leyó.
#: La repetición corre solo el análisis, así que nunca salen. Hasta el 02-12-2026 la
#: grabadora a veces los alcanzaba a guardar (`grabadora_glosas.foto_del_resultado`), y
#: la repetición los daba por «ya no sale el aviso». Una prueba comprueba que cada uno
#: sigue escrito así en la pantalla.
AVISOS_DE_LA_PANTALLA = (
    r"Glosa de tarifas o de cobertura: no se leyeron los folios de los soportes",
    r"El mapa de folios lo armó Groq con el texto de los PDF",
    r"El auditor forense no pudo leer los folios de los soportes",
    r"Del servidor de radicación no se pudo leer «",
    r"El motor no pudo abrir .+ en el servidor de radicación: no lo alcanza",
    r"No se leyó «.+», que usted subió",
)
_DE_LA_PANTALLA = re.compile("|".join(f"(?:{a})" for a in AVISOS_DE_LA_PANTALLA))


def es_de_la_pantalla(aviso: Any) -> bool:
    """¿Este aviso lo pone la pantalla de «Analizar» y no el análisis?"""
    return bool(_DE_LA_PANTALLA.match(str(aviso or "")))


IGUAL = "IGUAL"
CAMBIO = "CAMBIÓ"
PEOR = "PEOR"
NO_SE_PUDO = "NO SE PUDO"
ESTADOS = (IGUAL, CAMBIO, PEOR, NO_SE_PUDO)

# Lo que el motor decide y la pantalla muestra, aparte del texto del escrito.
_CAMPOS_DE_DECISION = (
    "codigo_glosa",
    "valor_objetado",
    "accion_ia",
    "valor_aceptar_ia",
    "valor_defender_ia",
    "auto_pilot",
)


class LlamadaBloqueada(RuntimeError):
    """Algo intentó llegar a la IA de verdad durante la repetición."""


@dataclass
class Repeticion:
    glosa_id: int
    factura: str
    codigo: str
    eps: str
    grabada_el: str
    version_grabada: str
    estado: str
    detalle: str = ""
    bloqueos_nuevos: list[str] = field(default_factory=list)
    bloqueos_que_se_fueron: list[str] = field(default_factory=list)
    graves_antes: int = 0
    graves_ahora: int = 0
    hallazgos_nuevos: list[str] = field(default_factory=list)
    # El porqué de cada hallazgo nuevo, en el mismo orden (07-10-2026: sin él,
    # una cita marcada no decía si era inventada o tenía una palabra cambiada).
    por_que_de_los_nuevos: list[str] = field(default_factory=list)
    hallazgos_que_se_fueron: list[str] = field(default_factory=list)
    decisiones: list[str] = field(default_factory=list)
    correcciones_nuevas: list[str] = field(default_factory=list)
    correcciones_que_ya_no: list[str] = field(default_factory=list)
    diferencias: list[str] = field(default_factory=list)
    faltaron: list[str] = field(default_factory=list)
    sobraron: list[str] = field(default_factory=list)
    prompts_distintos: int = 0
    segundos: float = 0.0
    # F2 (02-12-2026, PU-32): el sello de la evidencia del escrito grabado y el del
    # escrito de hoy, con la misma regla (`veredicto_guardado.sello_de_la_evidencia`).
    sello_antes: str = ""
    sello_ahora: str = ""
    motivo_del_sello: str = ""


class _ClienteBloqueado:
    """Un cliente de Gemini que existe (el camino no cambia) pero no responde."""

    def __init__(self, nombre: str, contador: Optional[list]):
        self._nombre = nombre
        self._contador = contador

    def __bool__(self) -> bool:
        return True

    def __getattr__(self, metodo: str):
        async def _no(*_a, **_k):
            if self._contador is not None:
                self._contador.append(f"{self._nombre}.{metodo}")
            raise LlamadaBloqueada(
                f"{self._nombre}: en la repetición no se llama a la IA de verdad"
            )

        return _no


def bloquear_la_ia(servicio: Any, contador: Optional[list] = None) -> None:
    """Ningún proveedor responde en la repetición: si alguien llega, revienta.

    Las funciones que llaman a la IA ya devuelven lo grabado antes de tocar a
    un proveedor. Esto es la red de abajo: si algún camino llama a un
    proveedor directo, la repetición lo dice en vez de gastar plata. Los
    clientes de Gemini se cambian por uno que existe pero no responde, para que
    el motor siga por el mismo camino que en el PC.
    """

    def _bloqueada(nombre: str):
        async def _no(*_a, **_k):
            if contador is not None:
                contador.append(nombre)
            raise LlamadaBloqueada(f"{nombre}: en la repetición no se llama a la IA de verdad")

        return _no

    for nombre in ("_llamar_anthropic", "_llamar_groq_con_retry", "_llamar_gemini_con_retry"):
        setattr(servicio, nombre, _bloqueada(nombre))
    for nombre in ("gemini", "gemini_dictamen"):
        if getattr(servicio, nombre, None) is not None:
            setattr(servicio, nombre, _ClienteBloqueado(nombre, contador))


@contextlib.contextmanager
def _entorno(valores: dict[str, str]) -> Iterator[None]:
    antes = {k: os.environ.get(k) for k in valores}
    try:
        for k, v in valores.items():
            os.environ[k] = v
        yield
    finally:
        for k, v in antes.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


async def repetir_una(
    servicio: Any,
    grabada: grab.GlosaGrabada,
    *,
    ruta=None,
    limite_segundos: float = 180.0,
) -> Repeticion:
    """Pasa una glosa grabada por el motor de hoy y la compara con la grabada."""
    inicio = time.monotonic()
    base = Repeticion(
        glosa_id=grabada.id,
        factura=grabada.factura,
        codigo=grabada.codigo_glosa,
        eps=grabada.eps,
        grabada_el=grabada.creado_en,
        version_grabada=grabada.version_motor,
        estado=NO_SE_PUDO,
    )
    nombres = [grabada.resultado.get("paciente")]
    try:
        pdfs_meta = grabada.entradas.get("pdfs") or []
        pdfs = grab.pdfs_de(grabada.id, ruta) if any(p.get("guardado") for p in pdfs_meta) else []
        if len(pdfs) < len(pdfs_meta):
            base.detalle = "Faltó un PDF que por su tamaño no se guardó. "
        argumentos = grab.argumentos_para_repetir(grabada, pdfs)
        banderas = grabada.entradas.get("banderas") or {}
        # El camino de la corrida grabada, no el de hoy: así lo único que
        # cambia es el código.
        entorno = {b: str(banderas.get(b) or "") for b in grab.BANDERAS}
        entorno.update(_APAGADO_EN_LA_REPETICION)
        with _entorno(entorno), grab.repitiendo(grabada.llamadas) as sesion:
            nuevo = await asyncio.wait_for(servicio.analizar(**argumentos), limite_segundos)
    except Exception as e:  # noqa: BLE001 - cada glosa se informa, ninguna tumba la corrida
        base.detalle = sin_paciente(base.detalle + f"{type(e).__name__}: {e}"[:500], nombres)
        base.segundos = round(time.monotonic() - inicio, 1)
        return base
    base.faltaron = [rol for rol, _tipo in sesion.faltaron]
    base.sobraron = [ll.rol for ll in sesion.sobrantes()]
    base.prompts_distintos = sesion.prompts_distintos
    base.segundos = round(time.monotonic() - inicio, 1)
    nuevo_dict = nuevo.model_dump(mode="json") if hasattr(nuevo, "model_dump") else dict(nuevo)
    return comparar(grabada.resultado, nuevo_dict, base)


def comparar(viejo: dict, nuevo: dict, r: Repeticion) -> Repeticion:
    """Lo que cambió entre el escrito grabado y el de hoy."""
    nombres = [viejo.get("paciente"), nuevo.get("paciente")]
    limpiar = lambda t: sin_paciente(str(t), nombres)  # noqa: E731
    _poner_los_sellos(viejo, nuevo, r, limpiar)

    b_antes, b_ahora = _bloqueos(viejo), _bloqueos(nuevo)
    r.bloqueos_nuevos = [b for b in b_ahora if b not in b_antes]
    r.bloqueos_que_se_fueron = [b for b in b_antes if b not in b_ahora]
    r.graves_antes = _graves(viejo.get("verificacion_citas"))
    r.graves_ahora = _graves(nuevo.get("verificacion_citas"))
    h_antes = _hallazgos(viejo.get("verificacion_citas"))
    h_ahora = _hallazgos(nuevo.get("verificacion_citas"))
    nuevos = list((h_ahora - h_antes).elements())
    r.hallazgos_nuevos = [limpiar(h) for h in nuevos]

    # El porqué de las apariciones que de verdad sobran: se resta por (llave,
    # detalle), no solo por llave. La cita va recortada a 140 letras, y dos
    # hallazgos distintos pueden compartir la llave (revisión del 07-10).
    def _con_detalle(v: Any) -> collections.Counter:
        return collections.Counter(
            (_clave_del_hallazgo(i), str(i.get("detalle") or ""))
            for i in _issues(v)
            if str(i.get("severidad", "")).upper() in ("ALTA", "MEDIA")
        )

    sobran = list(
        (
            _con_detalle(nuevo.get("verificacion_citas"))
            - _con_detalle(viejo.get("verificacion_citas"))
        ).elements()
    )
    por_que: list[str] = []
    for h in nuevos:
        d = next((x for x in sobran if x[0] == h), None)
        if d is not None:
            sobran.remove(d)
        por_que.append(limpiar(d[1]) if d else "")
    r.por_que_de_los_nuevos = por_que
    r.hallazgos_que_se_fueron = [limpiar(h) for h in (h_antes - h_ahora).elements()]
    for campo in _CAMPOS_DE_DECISION:
        antes, ahora = _valor(viejo.get(campo)), _valor(nuevo.get(campo))
        if campo == "auto_pilot":
            # Lo que decide es el estado. El diccionario entero, con sus
            # razones y su diagnóstico, llenaba el informe de un renglón ilegible.
            antes, ahora = (
                _valor(v.get("estado") if isinstance(v, dict) else v)
                for v in (viejo.get(campo), nuevo.get(campo))
            )
        if antes != ahora:
            r.decisiones.append(limpiar(f"{campo}: {antes or '—'} → {ahora or '—'}"))
    # 02-12-2026: los avisos que pone la pantalla de «Analizar» no los produce el
    # análisis que se repite: no se comparan (ver `AVISOS_DE_LA_PANTALLA`).
    corr_antes = [str(c) for c in (viejo.get("correcciones") or []) if not es_de_la_pantalla(c)]
    corr_ahora = [str(c) for c in (nuevo.get("correcciones") or []) if not es_de_la_pantalla(c)]
    r.correcciones_nuevas = [limpiar(c) for c in corr_ahora if c not in corr_antes]
    r.correcciones_que_ya_no = [limpiar(c) for c in corr_antes if c not in corr_ahora]
    frases_antes = _frases(viejo.get("dictamen") or "")
    frases_ahora = _frases(nuevo.get("dictamen") or "")
    r.diferencias = [
        limpiar(linea)
        for linea in difflib.unified_diff(frases_antes, frases_ahora, lineterm="", n=0)
        if linea[:1] in "+-" and not linea.startswith(("+++", "---"))
    ]

    if r.faltaron:
        r.estado = NO_SE_PUDO
        r.detalle += (
            "El código de hoy le pidió a la IA algo que la corrida grabada no le pidió "
            f"({', '.join(r.faltaron)}): esta glosa hay que correrla de verdad."
        )
    elif r.bloqueos_nuevos or r.hallazgos_nuevos or r.graves_ahora > r.graves_antes:
        r.estado = PEOR
    elif (
        frases_antes != frases_ahora
        or r.bloqueos_que_se_fueron
        or r.hallazgos_que_se_fueron
        or r.graves_ahora != r.graves_antes
        or r.decisiones
        or r.correcciones_nuevas
        or r.correcciones_que_ya_no
    ):
        r.estado = CAMBIO
    else:
        r.estado = IGUAL
    return r


def sello_del_resultado(resultado: dict, codigo: str) -> dict:
    """El sello de la evidencia (F2, PU-32) de un resultado del análisis, grabado
    o de hoy, con la misma regla con que lo guarda el motor."""
    from app.services.veredicto_guardado import sello_de_la_evidencia

    return sello_de_la_evidencia(
        str(resultado.get("dictamen") or ""),
        [codigo],
        resultado.get("verificacion_citas"),
        resultado.get("soportes_citados"),
    )


def _poner_los_sellos(viejo: dict, nuevo: dict, r: Repeticion, limpiar) -> None:
    """El sello del escrito grabado y el del de hoy. No cambia el IGUAL, el CAMBIÓ
    ni el PEOR: se cuenta aparte, en el resumen."""
    try:
        antes = sello_del_resultado(viejo, r.codigo)
        ahora = sello_del_resultado(nuevo, r.codigo)
    except Exception:
        logger.exception(f"[REPETICION] glosa {r.glosa_id}: no se pudo armar el sello")
        r.sello_antes = r.sello_ahora = ""
        return
    r.sello_antes, r.sello_ahora = antes["estado"], ahora["estado"]
    r.motivo_del_sello = limpiar(ahora.get("motivo") or "")


# El bloqueo de las citas lleva la cuenta en el texto («2 hallazgo(s)
# GRAVE(S)…» / «Un hallazgo GRAVE…»): comparado como texto, bajar de 2 a 1
# parecía un bloqueo nuevo. Se compara aparte, como número.
_BLOQUEO_DE_CITAS = re.compile(r"hallazgo.{0,6}GRAVE", re.IGNORECASE)


def _bloqueos(resultado: dict) -> list[str]:
    """Los defectos que dejan el escrito NO LISTO, sin los datos que faltan.

    08-10-2026: desde el 07-10 un dato que completa el auditor (el soporte, la
    fecha, la cifra de la tarifa) no es NO LISTO (`marcas_de_bloqueo`). Contado
    como bloqueo, un escrito que pasó de NO LISTO a «listo con un dato» salía
    PEOR en la repetición.
    """
    from app.services.glosa_service import _bloqueos_para_radicar
    from app.services.marcas_de_bloqueo import separar_datos_y_defectos

    defectos, _datos = separar_datos_y_defectos(
        _bloqueos_para_radicar(resultado.get("dictamen") or "", resultado.get("verificacion_citas"))
    )
    return [b for b in defectos if not _BLOQUEO_DE_CITAS.search(b)]


def _issues(verificacion: Any) -> list[dict]:
    """Un hallazgo por cada aparición en el escrito.

    Desde el 30-09-2026 el revisor de citas junta los avisos repetidos en uno
    con `veces`. Aquí se vuelven a contar uno por uno, como en las glosas
    grabadas antes de esa fecha: si no, el mismo escrito repetido saldría
    «cambió», y una cita inventada que ahora aparece dos veces no saldría peor.
    """
    if not isinstance(verificacion, dict):
        return []
    return [
        i
        for i in verificacion.get("issues") or []
        if isinstance(i, dict)
        for _ in range(max(1, int(i.get("veces") or 1)))
    ]


def _graves(verificacion: Any) -> int:
    return sum(1 for i in _issues(verificacion) if str(i.get("severidad", "")).upper() == "ALTA")


def _hallazgos(verificacion: Any) -> collections.Counter:
    """Los hallazgos ALTA y MEDIA, uno por uno (los BAJA no bloquean).

    Se comparan uno por uno y no por cantidad: cambiar un hallazgo por otro
    distinto deja la misma cuenta y es un hallazgo nuevo (revisión del 28-09).
    """
    return collections.Counter(
        _clave_del_hallazgo(i)
        for i in _issues(verificacion)
        if str(i.get("severidad", "")).upper() in ("ALTA", "MEDIA")
    )


def _clave_del_hallazgo(i: dict) -> str:
    return f"{str(i.get('severidad', '')).upper()} · {i.get('tipo', '')} · {i.get('cita', '')}"


def _valor(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False, sort_keys=True)
    return str(v)


_ETIQUETA = re.compile(r"<[^>]+>")
_BLOQUE = re.compile(r"</?(?:p|div|li|br|h\d|tr|td|table|ul|ol)\b[^>]*>", re.IGNORECASE)
_FIN_DE_FRASE = re.compile(r"(?<=[.;:])\s+(?=[A-ZÁÉÍÓÚÑ«\"(0-9])")


def _frases(dictamen_html: str) -> list[str]:
    """El escrito en frases, para que la diferencia se lea frase por frase."""
    texto = _BLOQUE.sub("\n", dictamen_html or "")
    texto = html.unescape(_ETIQUETA.sub(" ", texto))
    frases: list[str] = []
    for bloque in texto.split("\n"):
        bloque = re.sub(r"\s+", " ", bloque).strip()
        if bloque:
            frases.extend(f.strip() for f in _FIN_DE_FRASE.split(bloque) if f.strip())
    return frases


# ─── Sin datos del paciente ──────────────────────────────────────────────────
# El informe se pega en el chat. Se quita el nombre que el motor reconoció
# —palabra por palabra, con o sin tildes y en cualquier orden, porque el
# escrito lo puede traer como «ANA MARÍA PÉREZ» y el campo como «PEREZ GOMEZ
# ANA MARIA»— y todo número de 6 cifras o más (cédula, historia clínica),
# salvo la plata y las fechas. Lo que el motor no reconoció como nombre no se
# puede quitar: por eso el informe pide revisarlo antes de pegarlo.

_DEFENSA_TECNICA = re.compile(r"(DEFENSA\s+T[ÉE]CNICA:\s*)([^$\n]+)", re.IGNORECASE)
_NO_ES_NOMBRE = {
    "N/A",
    "NA",
    "NO IDENTIFICADO",
    "NO IDENTIFICADA",
    "NO REGISTRA",
    "DESCONOCIDO",
    "SIN NOMBRE",
    "PACIENTE",
}
_PALABRAS_QUE_NO_SON_NOMBRE = {"DE", "DEL", "LA", "LAS", "LOS", "Y", "SAN", "SANTA"}
# 07-10-2026: cuando el campo del paciente dice «VER SOPORTES», la repetición
# tapaba «soportes» en todo el informe («entre los <PACIENTE>»,
# «LISTA_DE_<PACIENTE>_SIN_RESPALDO»).
_PALABRAS_QUE_NO_SON_NOMBRE |= {
    "VER",
    "SEGUN",
    "SOPORTE",
    "SOPORTES",
    "ANEXO",
    "ANEXOS",
    "ADJUNTO",
    "ADJUNTOS",
}
_VARIANTES = {
    "A": "AÁÀÄ",
    "E": "EÉÈË",
    "I": "IÍÌÏ",
    "O": "OÓÒÖ",
    "U": "UÚÙÜ",
    "N": "NÑ",
}
_NUMERO_O_PLATA = re.compile(r"(\$\s?[\d.,]+)|(\d[\d.\-/ ]*\d)")
_FECHA = re.compile(r"\d{1,4}[-/]\d{1,2}[-/]\d{1,4}")
# El número de un artículo del Decreto 780 («2.5.3.4.3.3») no es un documento:
# tapado, el informe decía «ARTÍCULO <NÚMERO> DEL DECRETO 780» (07-10-2026).
_NUMERAL_DE_NORMA = re.compile(r"\d{1,2}(?:\.\d{1,2}){2,}")


def _sin_tildes(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )


def _patron_de_palabra(palabra: str) -> str:
    return "".join(
        f"[{_VARIANTES[c]}]" if c in _VARIANTES else re.escape(c) for c in palabra.upper()
    )


def _sin_numeros_largos(texto: str) -> str:
    def reemplazo(m: re.Match) -> str:
        if m.group(1):  # plata: se queda
            return m.group(1)
        trozo = m.group(2)
        if _FECHA.fullmatch(trozo.strip()) or _NUMERAL_DE_NORMA.fullmatch(trozo.strip()):
            return trozo
        return "<NÚMERO>" if len(re.sub(r"\D", "", trozo)) >= 6 else trozo

    return _NUMERO_O_PLATA.sub(reemplazo, texto)


def sin_paciente(texto: str, nombres: list[Any]) -> str:
    """El texto sin el nombre del paciente que reconoció el motor ni documentos."""
    salida = _DEFENSA_TECNICA.sub(r"\1<PACIENTE>", texto or "")
    palabras: set[str] = set()
    for nombre in nombres:
        nombre = _sin_tildes(str(nombre or "")).strip().upper()
        if not nombre or nombre in _NO_ES_NOMBRE:
            continue
        palabras.update(
            p
            for p in re.findall(r"[A-Z]+", nombre)
            if len(p) >= 3 and p not in _PALABRAS_QUE_NO_SON_NOMBRE
        )
    for palabra in sorted(palabras, key=len, reverse=True):
        salida = re.sub(
            rf"(?<![A-ZÁÉÍÓÚÑÀÈÌÒÙÄËÏÖÜ]){_patron_de_palabra(palabra)}(?![A-ZÁÉÍÓÚÑÀÈÌÒÙÄËÏÖÜ])",
            "<PACIENTE>",
            salida,
            flags=re.IGNORECASE,
        )
    return _sin_numeros_largos(salida)


def resumen(repeticiones: list[Repeticion], version_hoy: str) -> str:
    """El informe en español llano."""
    cuenta = {e: sum(1 for r in repeticiones if r.estado == e) for e in ESTADOS}
    prompts = sum(1 for r in repeticiones if r.prompts_distintos)
    renglones = [
        f"Repetí {len(repeticiones)} glosa(s) grabada(s) con el código de hoy "
        f"({version_hoy or 'versión desconocida'}), sin llamar a la IA.",
        f"  · Iguales: {cuenta[IGUAL]}",
        f"  · Cambiaron sin bloqueos ni avisos nuevos: {cuenta[CAMBIO]}",
        f"  · PEORES (bloqueo o aviso nuevo): {cuenta[PEOR]}",
        f"  · No se pudieron repetir: {cuenta[NO_SE_PUDO]}",
    ]
    if cuenta[PEOR]:
        # 28-09-2026 — el primer arreglo repetido con la grabadora fue justamente
        # uno que bloquea lo que antes salía en verde: ahí «PEOR» es lo buscado.
        renglones.append(
            "  PEOR quiere decir que el motor de hoy le pone a ese escrito un bloqueo o un aviso "
            "que antes no tenía. Si el arreglo era para bloquear eso, es lo esperado: lea el "
            "motivo de cada una abajo."
        )
    if prompts:
        renglones.append(
            f"  En {prompts} el prompt de hoy ya no es el grabado: esas usan la respuesta vieja "
            "de la IA, y lo que contestaría hoy solo lo dice una corrida real."
        )
    renglones += _los_sellos(repeticiones)
    renglones.append(
        "  Se quitó el nombre del paciente que reconoció el motor y los números de documento; "
        "revise el texto antes de pegarlo en el chat."
    )
    for estado in (PEOR, NO_SE_PUDO, CAMBIO):
        grupo = [r for r in repeticiones if r.estado == estado]
        if not grupo:
            continue
        renglones += ["", f"── {estado} ──"]
        for r in grupo:
            renglones += _detalle(r)
    return "\n".join(renglones)


_NOMBRE_DEL_SELLO = {
    "VERIFICADO": "verificado con soporte",
    "NO_VERIFICADO": "no verificado",
    "REFUTADO": "refutado",
}


def _los_sellos(repeticiones: list[Repeticion]) -> list[str]:
    """El antes y el después del sello de la evidencia (F2): el del escrito grabado
    y el del escrito de hoy, con la misma regla. Antes del 02-12-2026 el motor no
    guardaba ningún sello."""
    con_sello = [r for r in repeticiones if r.sello_ahora]
    if not con_sello:
        return []
    renglones = ["", "Sello de la evidencia (F2), con la misma regla sobre los dos escritos:"]
    for clave, nombre in _NOMBRE_DEL_SELLO.items():
        antes = sum(1 for r in con_sello if r.sello_antes == clave)
        ahora = sum(1 for r in con_sello if r.sello_ahora == clave)
        renglones.append(f"  · {nombre}: grabado {antes} → hoy {ahora}")
    renglones.append(
        "  El sello no llama a la IA ni cambia el escrito: se arma con la revisión de citas y "
        "los soportes hallados que ya trae el análisis."
    )
    for r in con_sello:
        if r.sello_ahora != "VERIFICADO" or r.sello_antes != r.sello_ahora:
            renglones.append(
                f"  #{r.glosa_id} · {r.codigo or 's/código'}: "
                f"{_NOMBRE_DEL_SELLO.get(r.sello_antes, 'sin sello')} → "
                f"{_NOMBRE_DEL_SELLO.get(r.sello_ahora, 'sin sello')}"
                + (f" · {' '.join(r.motivo_del_sello.split())[:300]}" if r.motivo_del_sello else "")
            )
    return renglones


def _detalle(r: Repeticion) -> list[str]:
    renglones = [
        f"#{r.glosa_id} · factura {r.factura or 's/n'} · {r.codigo or 's/código'} · "
        f"{r.eps or 's/EPS'} · grabada {r.grabada_el[:10]}"
    ]
    if r.detalle:
        renglones.append(f"    {r.detalle}")
    renglones += [f"    + bloqueo nuevo: {b}" for b in r.bloqueos_nuevos]
    renglones += [f"    - se fue el bloqueo: {b}" for b in r.bloqueos_que_se_fueron]
    if r.graves_antes != r.graves_ahora:
        renglones.append(
            f"    hallazgos GRAVES del verificador: {r.graves_antes} → {r.graves_ahora}"
        )
    for n, h in enumerate(r.hallazgos_nuevos):
        renglones.append(f"    + hallazgo nuevo del verificador: {h}")
        por_que = r.por_que_de_los_nuevos[n] if n < len(r.por_que_de_los_nuevos) else ""
        if por_que:
            renglones.append(f"        por qué: {' '.join(por_que.split())[:400]}")
    renglones += [f"    - se fue el hallazgo: {h}" for h in r.hallazgos_que_se_fueron]
    renglones += [f"    decisión: {d}" for d in r.decisiones]
    renglones += [f"    + aviso nuevo en pantalla: {c}" for c in r.correcciones_nuevas]
    renglones += [f"    - ya no sale el aviso: {c}" for c in r.correcciones_que_ya_no]
    renglones += [f"    {linea[:300]}" for linea in r.diferencias[:12]]
    if len(r.diferencias) > 12:
        renglones.append(f"    … y {len(r.diferencias) - 12} diferencia(s) más")
    return renglones
