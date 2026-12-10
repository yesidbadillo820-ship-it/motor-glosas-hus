"""La Radiografía de cartera: cinco miradas sobre todas las glosas a la vez (04-12-2026).

POR QUÉ EXISTE. Yesid le preguntó a Claude qué es «lo más pro» que puede hacer y que poca
gente le pide. Claude propuso cinco trabajos y él contestó: «arranca de una vez con todas
estas 5 y para mañana ya entregame todo listo no pares ni un segundo yo te apruebo hacer lo
que necesites». Cada uno es una hoja del Excel:

1. LA EPS LEE PRIMERO. Los escritos listos que todavía no han salido, leídos como los leería
   la entidad: por dónde los tumbaría y cuánta plata queda en riesgo.
2. PLATA ESCONDIDA. Lo que se puede recuperar o corregir:
   - glosas extemporáneas que el HUS aceptó, o contestó sin alegarlo;
   - plazos del HUS vencidos;
   - la misma glosa dos veces;
   - glosas por encima del valor de la factura;
   - notas crédito que no cuadran.
3. CONTRATOS. Por entidad: qué dice la malla, qué tiene cargado el motor (PDF, cláusulas y
   tarifas pactadas) y qué falta para defender las glosas de tarifa.
4. LA MESA, POR ENTIDAD. Para preparar la próxima conciliación: qué se defiende, qué ya se
   aceptó, qué decide el médico y cuánto se podría recuperar.
5. LOS TIEMPOS. Por entidad y por gestor: quién cumple sus plazos, el HUS y la entidad.

NO INVENTA REGLAS. Cada mirada es una regla que el motor ya tiene, aplicada a todas las
glosas a la vez:
- el riesgo de ratificación (`riesgo_ratificacion.calcular_riesgo`, subido a ALTO con
  `elevar_por_bloqueo` cuando el veredicto guardado es NO LISTO);
- la extemporaneidad con la que el motor contesta (`texto_fijo_detector._es_extemporanea`):
  más de 20 días hábiles, y no se les alega a las aseguradoras ni a las ARL;
- la sugerencia de la mesa (`sugerencia_mesa.sugerir`) y lo que pasó en las mesas cerradas;
- el reloj de los cinco hitos (`motor_vencimientos.linea_de_tiempo`);
- la malla de contratación (`malla_contractual`).

Aquí solo está la lógica, sin base de datos ni Excel: la consulta y el archivo los hace
`tools/radiografia_de_cartera.py`, que abre la base en solo lectura. Lo que se sugiere no
decide nada (mandamiento 9): lo clínico, lo legal y la plata los decide el auditor. Las
cifras que son estimaciones lo dicen en el título de su columna.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from types import SimpleNamespace
from typing import Any, Callable, Iterable, Optional

from app.services import motor_vencimientos as mv

#: Medio peso: por debajo de esto dos valores son el mismo (igual que la mesa).
_TOL = 0.5

#: Los estados en que la disputa con la entidad ya terminó: los cerrados del reloj
#: (`motor_vencimientos.ESTADOS_CERRADOS`) menos dos que siguen en disputa: la respuesta
#: radicada que espera a la entidad, y la aceptada en parte, cuyo resto se defiende.
DEFINITIVOS = frozenset(mv.ESTADOS_CERRADOS - {"RADICADA_EN_EPS", "PARCIALMENTE_ACEPTADA"})

#: Los códigos de respuesta que dejan plata aceptada (catálogo oficial, como la mesa).
_RE_ACEPTA = {"RE9702", "RE9701", "RE9801"}
_RE_EXTEMPORANEA = {"RE9502", "RE9501"}
_ACEPTADA = {"ACEPTADA", "PARCIALMENTE_ACEPTADA", "CONCILIADA"}

# ─── Las columnas de cada hoja ─────────────────────────────────────────────


@dataclass(frozen=True)
class Columna:
    """Una columna del Excel: el dato, su título y cómo se escribe."""

    campo: str
    titulo: str
    tipo: str = "texto"  # texto | pesos | entero | decimal | porcentaje | fecha
    ancho: int = 14


# ─── Lo que se lee de cada glosa, una sola vez ─────────────────────────────


def _texto(valor: Any) -> str:
    return "" if valor is None else str(valor).strip()


def _pesos(valor: Any) -> float:
    try:
        return round(float(valor or 0), 2)
    except (TypeError, ValueError):
        return 0.0


def _cop(valor: float) -> str:
    from app.services.formula_tarifa import cop

    return cop(round(valor))


def referencia(glosa: Any) -> str:
    """Cómo se nombra una glosa en el motor y en la bitácora: GL-1855."""
    return f"GL-{getattr(glosa, 'id', '')}"


def _lista_json(texto: Any) -> list[str]:
    if not texto:
        return []
    try:
        datos = json.loads(texto) if isinstance(texto, str) else texto
    except (TypeError, ValueError):
        return [str(texto)]
    if isinstance(datos, list):
        return [str(x).strip() for x in datos if str(x).strip()]
    return [str(datos).strip()] if datos else []


def _dict_json(texto: Any) -> dict:
    if not texto:
        return {}
    try:
        datos = json.loads(texto) if isinstance(texto, str) else texto
    except (TypeError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def _estado(glosa: Any) -> str:
    return _texto(getattr(glosa, "estado", "")).upper()


def tiene_escrito(glosa: Any) -> bool:
    """¿La glosa tiene una respuesta escrita de verdad? Es EL criterio del motor para
    todo lo que se radica (`detector_requiere_soportes.sin_dictamen_real`, 14-10-2026):
    el letrero de «pendiente de análisis» o «requiere soportes» no es un escrito.

    04-12-2026: la Radiografía miraba solo que el campo no estuviera vacío, y contaba
    esos letreros como escritos. La glosa del libro trae aquí el escrito de sus
    conceptos: la herramienta se la pasa vista como la lee el control de calidad
    (`respuesta_del_concepto.vistas_para_radicar`)."""
    from app.services.detector_requiere_soportes import sin_dictamen_real

    return not sin_dictamen_real(_texto(getattr(glosa, "dictamen", "")))


def _flujo(glosa: Any) -> str:
    return _texto(getattr(glosa, "workflow_state", "")).upper()


def en_disputa(glosa: Any) -> bool:
    """¿La entidad y el HUS todavía no se han puesto de acuerdo sobre esta glosa?"""
    return _estado(glosa) not in DEFINITIVOS and _flujo(glosa) not in DEFINITIVOS


def pagador_simple(glosa: Any) -> str:
    """El nombre de la entidad tal como quedó guardado. La herramienta pasa el de la
    Bandeja (`aging_por_pagador.nombre_del_pagador`), que también corrige los genéricos."""
    return _texto(getattr(glosa, "eps", "")).upper() or "SIN ENTIDAD"


def _gestor(glosa: Any) -> str:
    for campo in ("gestor_nombre", "responsable", "auditor_email"):
        valor = _texto(getattr(glosa, campo, ""))
        if valor:
            return valor
    return "SIN GESTOR"


@dataclass
class Lectura:
    """Una glosa con lo que el motor dice de ella. Se calcula una sola vez."""

    g: Any
    pagador: str
    valor: float
    aceptado: float
    extemporanea: bool
    dias_extemporanea: int
    ratificada: bool
    riesgo: dict
    veredicto: str  # «LISTO», «NO LISTO» o «Sin calificar»
    formular: Any  # mv.EstadoHito
    responder: Any
    decidir: Any
    # Solo de los escritos por radicar: el plazo del HUS como lo dice la Bandeja.
    vence_hus: Optional[date] = None
    dias_hus: Optional[int] = None

    @property
    def ref(self) -> str:
        return referencia(self.g)

    @property
    def factura(self) -> str:
        return _texto(getattr(self.g, "factura", ""))

    @property
    def codigo(self) -> str:
        return _texto(getattr(self.g, "codigo_glosa", "")).upper()

    @property
    def defendido(self) -> float:
        """Lo que el HUS no ha aceptado: lo que sigue en juego."""
        return max(0.0, round(self.valor - self.aceptado, 2))


def leer(glosa: Any, pagador: str, tiene_contrato: bool, hoy: date) -> Lectura:
    """Lo que dice el motor de una glosa, con sus propias reglas."""
    from app.services.glosa_ratificada import es_ratificada
    from app.services.riesgo_ratificacion import calcular_riesgo, elevar_por_bloqueo
    from app.services.texto_fijo_detector import _es_extemporanea

    extemporanea, dias = _es_extemporanea(glosa)
    ratificada = es_ratificada(glosa)
    score = _pesos(getattr(glosa, "score", 0))
    soportes = _dict_json(getattr(glosa, "veredicto_soportes", None))
    riesgo = calcular_riesgo(
        codigo_glosa=_texto(getattr(glosa, "codigo_glosa", "")),
        eps=_texto(getattr(glosa, "eps", "")),
        tiene_contrato=bool(tiene_contrato),
        tiene_pdf_soportes=int(soportes.get("pdf_leidos") or 0) > 0,
        texto_glosa=_texto(getattr(glosa, "texto_glosa_original", "")),
        es_extemporanea=extemporanea,
        es_ratificacion=ratificada,
        score_dictamen=score if score > 0 else None,
    )
    crudo = _texto(getattr(glosa, "veredicto_radicar", "")).upper()
    if crudo == "NO_LISTO":
        motivos = _lista_json(getattr(glosa, "veredicto_motivos", None))
        riesgo = elevar_por_bloqueo(riesgo, motivos or ["el veredicto guardado es NO LISTO"])
    veredicto = {"LISTO": "LISTO", "NO_LISTO": "NO LISTO"}.get(crudo, "Sin calificar")
    vence_hus = dias_hus = None
    if esta_por_radicar(glosa):
        # La misma fecha y los mismos días de la Bandeja y de Vencimientos
        # (`vencimiento_dinamico`): lo que se le dice a una persona sale de ahí.
        from app.services.vencimiento_dinamico import dias_para_mostrar, fecha_limite_de

        vence_hus, dias_hus = fecha_limite_de(glosa), dias_para_mostrar(glosa, hoy)
    linea = mv.linea_de_tiempo([glosa], factura=_texto(getattr(glosa, "factura", "")), hoy=hoy)
    _radicar, formular, responder, decidir, _pagar = linea.hitos
    return Lectura(
        g=glosa,
        pagador=pagador,
        valor=_pesos(getattr(glosa, "valor_objetado", 0)),
        aceptado=_pesos(getattr(glosa, "valor_aceptado", 0)),
        extemporanea=extemporanea,
        dias_extemporanea=int(dias or 0),
        ratificada=ratificada,
        riesgo=riesgo,
        veredicto=veredicto,
        formular=formular,
        responder=responder,
        decidir=decidir,
        vence_hus=vence_hus,
        dias_hus=dias_hus,
    )


#: Lo que las cinco miradas leen de una glosa después de `leer`. El escrito entero y el
#: texto de la glosa no se guardan: con decenas de miles de glosas no caben en la memoria
#: del PC. Del escrito basta saber si existe y si alega la extemporaneidad.
_CAMPOS_QUE_SE_USAN = (
    "id",
    "factura",
    "codigo_glosa",
    "eps",
    "estado",
    "workflow_state",
    "radicado_en",
    "veredicto_faltan",
    "gestor_nombre",
    "responsable",
    "auditor_email",
    "codigo_respuesta",
    "modelo_ia",
    "numero_nota_credito",
    "valor_nota_credito",
    "es_devolucion",
    "fecha_recepcion",
    "consecutivo_dgh",
    "cups_servicio",
    "servicio_descripcion",
    "valor_factura",
    "tercero_nit",
    "valor_objetado",
    "valor_aceptado",
    "dictamen_generado_en",
)


def aligerar(glosa: Any) -> SimpleNamespace:
    """La glosa con solo lo que se usa después de leerla."""
    datos = {campo: getattr(glosa, campo, None) for campo in _CAMPOS_QUE_SE_USAN}
    escrito = _texto(getattr(glosa, "dictamen", ""))
    datos["dictamen"] = (
        ("EXTEMPOR" if "EXTEMPOR" in escrito.upper() else "(escrito)")
        if tiene_escrito(glosa)
        else ""
    )
    return SimpleNamespace(**datos)


# ─── 1 · La EPS lee primero ────────────────────────────────────────────────


@dataclass
class EscritoPorRadicar:
    glosa: str
    factura: str
    pagador: str
    codigo: str
    valor: float
    veredicto: str
    estado: str
    riesgo: int
    nivel: str
    plata_en_riesgo: float
    por_donde: str
    antes_de_radicar: str
    vence: Optional[date]
    dias_que_quedan: Optional[int]
    gestor: str


COLUMNAS_POR_RADICAR = (
    Columna("glosa", "Glosa", ancho=11),
    Columna("factura", "Factura", ancho=16),
    Columna("pagador", "Entidad", ancho=26),
    Columna("codigo", "Código", ancho=10),
    Columna("valor", "Valor objetado", "pesos"),
    Columna("veredicto", "Veredicto del motor", ancho=13),
    Columna("estado", "Estado en el motor", ancho=16),
    Columna("riesgo", "Riesgo de ratificación (0 a 100)", "entero", 12),
    Columna("nivel", "Nivel", ancho=9),
    Columna("plata_en_riesgo", "Plata en riesgo (estimada)", "pesos", 16),
    Columna("por_donde", "Por dónde la tumbaría la entidad", ancho=60),
    Columna("antes_de_radicar", "Antes de radicar, complete", ancho=45),
    Columna("vence", "Vence el plazo del HUS", "fecha", 13),
    Columna("dias_que_quedan", "Días hábiles que quedan", "entero", 11),
    Columna("gestor", "Gestor", ancho=24),
)


def esta_por_radicar(glosa: Any) -> bool:
    """El escrito está hecho y todavía no ha salido: la entidad no lo ha leído."""
    from app.services.informe_gestion import _CONTESTADAS

    return (
        mv.esta_en_juego(glosa)
        and tiene_escrito(glosa)
        and getattr(glosa, "radicado_en", None) is None
        and _estado(glosa) not in _CONTESTADAS
        and _flujo(glosa) not in _CONTESTADAS
    )


def _por_donde(riesgo: dict) -> str:
    """Lo que sube el riesgo: lo que la entidad va a encontrar."""
    return "; ".join(
        f
        for f in riesgo.get("factores") or []
        if "(+" in f or f.startswith("El motor no deja radicar")
    )


def escritos_por_radicar(lecturas: Iterable[Lectura]) -> list[EscritoPorRadicar]:
    filas = []
    for x in lecturas:
        if not esta_por_radicar(x.g):
            continue
        score = int(x.riesgo.get("score") or 0)
        filas.append(
            EscritoPorRadicar(
                glosa=x.ref,
                factura=x.factura,
                pagador=x.pagador,
                codigo=x.codigo,
                valor=x.valor,
                veredicto=x.veredicto,
                estado=_estado(x.g) or "sin estado",
                riesgo=score,
                nivel=str(x.riesgo.get("nivel") or ""),
                plata_en_riesgo=round(x.defendido * score / 100, 2),
                por_donde=_por_donde(x.riesgo),
                antes_de_radicar="; ".join(_lista_json(getattr(x.g, "veredicto_faltan", None))),
                vence=x.vence_hus,
                dias_que_quedan=x.dias_hus,
                gestor=_gestor(x.g),
            )
        )
    filas.sort(key=lambda f: (-f.plata_en_riesgo, -f.valor, f.glosa))
    return filas


# ─── 2 · Plata escondida ───────────────────────────────────────────────────

EXT_ACEPTADA = "Extemporánea, y el HUS aceptó plata"
EXT_SIN_ALEGAR = "Extemporánea, y el escrito no lo alega"
#: Las vencidas van en tres, porque piden cosas distintas (primera corrida en el PC,
#: 04-12-2026: de 6.330 vencidas, 192 estaban en «requiere soportes» y casi todas las
#: demás tenían respuesta, sin la fecha en que se radicó ante la entidad).
VENCIDA = "Plazo del HUS vencido y sin escrito"
VENCIDA_SIN_SOPORTES = "Plazo del HUS vencido: espera soportes"
VENCIDA_SIN_RADICAR = "Plazo del HUS vencido: escrito hecho, sin fecha de radicación"
DOBLE = "Posible doble glosa"
POR_ENCIMA = "Glosado por encima del valor de la factura"
SIN_NOTA = "Aceptada sin nota crédito en el motor"
NOTA_DISTINTA = "Nota crédito distinta a lo aceptado"

#: El orden en que salen los hallazgos en el resumen.
TIPOS_DE_HALLAZGO = (
    EXT_ACEPTADA,
    EXT_SIN_ALEGAR,
    VENCIDA,
    VENCIDA_SIN_SOPORTES,
    VENCIDA_SIN_RADICAR,
    DOBLE,
    POR_ENCIMA,
    SIN_NOTA,
    NOTA_DISTINTA,
)


@dataclass
class Hallazgo:
    tipo: str
    glosa: str
    factura: str
    pagador: str
    codigo: str
    valor: float
    plata: float
    que_se_ve: str
    que_hacer: str
    regla: str


COLUMNAS_HALLAZGOS = (
    Columna("tipo", "Hallazgo", ancho=30),
    Columna("glosa", "Glosa", ancho=11),
    Columna("factura", "Factura", ancho=16),
    Columna("pagador", "Entidad", ancho=26),
    Columna("codigo", "Código", ancho=10),
    Columna("valor", "Valor objetado", "pesos"),
    Columna("plata", "Plata en juego", "pesos", 15),
    Columna("que_se_ve", "Qué se ve", ancho=55),
    Columna("que_hacer", "Qué hacer (lo decide el auditor)", ancho=50),
    Columna("regla", "De dónde sale", ancho=45),
)


def _regla_extemporanea() -> str:
    from app.services.texto_fijo_detector import DIAS_HABILES_LIMITE

    return (
        "La extemporaneidad con la que el motor contesta: más de "
        f"{DIAS_HABILES_LIMITE} días hábiles entre la radicación de la factura y la glosa "
        "(art. 57 de la Ley 1438 de 2011). No se les alega a las aseguradoras ni a las ARL."
    )


def _alega_extemporaneidad(glosa: Any) -> bool:
    codigo = _texto(getattr(glosa, "codigo_respuesta", "")).upper()
    return (
        codigo in _RE_EXTEMPORANEA
        or _estado(glosa) == "EXTEMPORANEA"
        or "extempor" in _texto(getattr(glosa, "modelo_ia", "")).lower()
        or "EXTEMPOR" in _texto(getattr(glosa, "dictamen", "")).upper()
    )


def _ya_salio(glosa: Any) -> bool:
    from app.services.informe_gestion import _CONTESTADAS

    return (
        getattr(glosa, "radicado_en", None) is not None
        or _estado(glosa) in _CONTESTADAS
        or _flujo(glosa) in _CONTESTADAS
    )


def _hallazgo(x: Lectura, tipo: str, plata: float, que_se_ve: str, que_hacer: str, regla: str):
    return Hallazgo(
        tipo=tipo,
        glosa=x.ref,
        factura=x.factura,
        pagador=x.pagador,
        codigo=x.codigo,
        valor=x.valor,
        plata=round(plata, 2),
        que_se_ve=que_se_ve,
        que_hacer=que_hacer,
        regla=regla,
    )


def _de_cada_glosa(x: Lectura) -> list[Hallazgo]:
    from app.services.texto_fijo_detector import DIAS_HABILES_LIMITE

    salida = []
    g = x.g
    if x.extemporanea and x.aceptado > _TOL:
        salida.append(
            _hallazgo(
                x,
                EXT_ACEPTADA,
                x.aceptado,
                f"La entidad la formuló {x.dias_extemporanea} días hábiles después de la "
                f"radicación (el límite es {DIAS_HABILES_LIMITE}) y el HUS aceptó "
                f"{_cop(x.aceptado)}.",
                "Revisar por qué se aceptó. Si fue un error y ya hay nota crédito, verlo con "
                "Cartera.",
                _regla_extemporanea(),
            )
        )
    elif x.extemporanea and en_disputa(g) and tiene_escrito(g) and not _alega_extemporaneidad(g):
        salida.append(
            _hallazgo(
                x,
                EXT_SIN_ALEGAR,
                x.defendido,
                f"La entidad la formuló {x.dias_extemporanea} días hábiles después de la "
                f"radicación (el límite es {DIAS_HABILES_LIMITE}) y el escrito no alega la "
                "extemporaneidad.",
                "Ya se contestó sin alegarla: llevarla así a la mesa."
                if _ya_salio(g)
                else "Volver a analizarla antes de radicar: el motor la contesta como "
                "extemporánea (RE9502).",
                _regla_extemporanea(),
            )
        )
    if x.responder.estado == mv.VENCIDO and mv.esta_en_juego(g):
        salida.append(_vencida(x))
    nota = _texto(getattr(g, "numero_nota_credito", ""))
    valor_nota = _pesos(getattr(g, "valor_nota_credito", 0))
    codigo_respuesta = _texto(getattr(g, "codigo_respuesta", "")).upper()
    aceptada = _estado(g) in _ACEPTADA or codigo_respuesta in _RE_ACEPTA
    if x.aceptado > _TOL and aceptada and not nota:
        salida.append(
            _hallazgo(
                x,
                SIN_NOTA,
                x.aceptado,
                f"El HUS aceptó {_cop(x.aceptado)} y el motor no tiene anotada la nota crédito.",
                "Confirmar con Cartera que la nota crédito exista y anotarla en el motor. Sin "
                "ella, esa plata sigue apareciendo por cobrar.",
                "La plata aceptada y el número de la nota crédito guardados en el motor.",
            )
        )
    if valor_nota > _TOL and x.aceptado > _TOL and abs(valor_nota - x.aceptado) > _TOL:
        salida.append(
            _hallazgo(
                x,
                NOTA_DISTINTA,
                abs(valor_nota - x.aceptado),
                f"La nota crédito {nota or '(sin número)'} es por {_cop(valor_nota)} y el HUS "
                f"aceptó {_cop(x.aceptado)}.",
                "Revisar cuál de los dos valores es el correcto y corregir el otro.",
                "La plata aceptada y el valor de la nota crédito guardados en el motor.",
            )
        )
    return salida


def _vencida(x: Lectura) -> Hallazgo:
    """El plazo del HUS se venció. El reloj lo da por cumplido solo con la fecha en que la
    respuesta se radicó ante la entidad (PU-30.2), así que se dice cuál de las tres es."""
    g, hito = x.g, x.responder.hito
    regla = (
        f"El reloj de los plazos del motor: {hito.dias_habiles} días hábiles desde "
        f"{hito.desde} hasta {hito.hasta} ({hito.fuente})."
    )
    if "REQUIERE_SOPORTES" in (_estado(g), _flujo(g)):
        return _hallazgo(
            x,
            VENCIDA_SIN_SOPORTES,
            x.defendido,
            f"{x.responder.texto} El motor la dejó en «requiere soportes».",
            "Conseguir los soportes que pide la glosa y responderla ya: el plazo del HUS pasó.",
            regla,
        )
    if not tiene_escrito(g):
        return _hallazgo(
            x,
            VENCIDA,
            x.defendido,
            f"{x.responder.texto} No tiene respuesta escrita en el motor: el campo está "
            "vacío o tiene el letrero de «pendiente de análisis».",
            "Analizarla y responderla ya, y avisarle a jurídica: el plazo del HUS para "
            "contestar pasó.",
            regla,
        )
    return _hallazgo(
        x,
        VENCIDA_SIN_RADICAR,
        x.defendido,
        f"{x.responder.texto} El escrito está hecho (estado {_estado(g) or 'sin estado'}), "
        "pero el motor no tiene la fecha en que se radicó ante la entidad.",
        "Si ya se radicó por fuera del motor, anotarla radicada con su fecha: «Marcar "
        "radicada» una por una, o «Radicar respuestas por entidad» varias con el mismo GI. "
        "Así sale de aquí y el plazo queda probado. Si no se ha radicado, radicarla ya.",
        regla,
    )


def _clave_factura(factura: str) -> str:
    from app.services.acta_conciliacion_armar import clave_factura

    return clave_factura(factura) or factura.strip().upper()


def _cuenta_para_la_factura(x: Lectura) -> bool:
    """Las glosas de la primera vuelta: sin ratificaciones (repiten la glosa) ni
    devoluciones (son la factura entera)."""
    return (
        not x.ratificada
        and _texto(getattr(x.g, "es_devolucion", "")) != "1"
        and x.valor > _TOL
        and bool(x.factura)
    )


def _documento(x: Lectura) -> tuple[str, str]:
    """En qué documento llegó la glosa: su consecutivo de DGH y el día que llegó."""
    llegada = getattr(x.g, "fecha_recepcion", None)
    dia = llegada.date().isoformat() if hasattr(llegada, "date") else _texto(llegada)[:10]
    return (_texto(getattr(x.g, "consecutivo_dgh", "")), dia)


def _dobles(lecturas: list[Lectura]) -> list[Hallazgo]:
    """La misma glosa —entidad, factura, código, servicio y valor— en dos documentos o
    llegadas distintas. Dentro del mismo documento no se marca: ahí pueden ser dos
    renglones de verdad (el mismo examen hecho dos veces)."""
    grupos: dict[tuple, list[Lectura]] = defaultdict(list)
    for x in lecturas:
        if not _cuenta_para_la_factura(x) or not x.codigo:
            continue
        servicio = (
            _texto(getattr(x.g, "cups_servicio", "")).upper()
            or _texto(getattr(x.g, "servicio_descripcion", "")).upper()
        )
        if not servicio:
            continue
        codigo = re.sub(r"[^A-Z0-9]", "", x.codigo)[:6]
        grupos[(x.pagador, _clave_factura(x.factura), codigo, servicio, round(x.valor))].append(x)
    salida = []
    for (_p, _f, codigo, servicio, _v), xs in grupos.items():
        documentos = [_documento(x) for x in xs]
        # Si a una le falta de qué documento vino, no se puede saber si son dos: no se marca.
        if len(xs) < 2 or ("", "") in documentos or len(set(documentos)) < 2:
            continue
        xs = sorted(xs, key=lambda x: (_documento(x)[1] or "9999", getattr(x.g, "id", 0)))
        primera = xs[0]
        for x in xs[1:]:
            salida.append(
                _hallazgo(
                    x,
                    DOBLE,
                    x.valor,
                    f"La misma factura, el mismo código ({codigo}), el mismo servicio "
                    f"({servicio[:60]}) y el mismo valor ({_cop(x.valor)}) ya estaban en "
                    f"{primera.ref}, de otro documento o de otra llegada.",
                    "Revisar si la entidad glosó dos veces lo mismo: la segunda no procede. Si "
                    "es una copia que entró dos veces al motor, se marca como duplicada.",
                    "Misma entidad, factura, código, servicio y valor, en dos documentos o "
                    "llegadas distintas.",
                )
            )
    return salida


def _por_encima(lecturas: list[Lectura]) -> list[Hallazgo]:
    """Lo que la entidad objetó en una factura, sumado, contra lo que vale la factura."""
    grupos: dict[tuple, list[Lectura]] = defaultdict(list)
    for x in lecturas:
        if _cuenta_para_la_factura(x):
            grupos[(x.pagador, _clave_factura(x.factura))].append(x)
    salida = []
    for xs in grupos.values():
        vale = max(_pesos(getattr(x.g, "valor_factura", 0)) for x in xs)
        objetado = round(sum(x.valor for x in xs), 2)
        if vale <= _TOL or objetado <= vale + _TOL:
            continue
        xs = sorted(xs, key=lambda x: getattr(x.g, "id", 0))
        primera = xs[0]
        otras = f" y {len(xs) - 1} más" if len(xs) > 1 else ""
        hallazgo = _hallazgo(
            primera,
            POR_ENCIMA,
            objetado - vale,
            f"La entidad objetó {_cop(objetado)} en {len(xs)} glosa(s) de una factura que "
            f"vale {_cop(vale)}.",
            "Lo que pasa del valor de la factura no procede: pedirle a la entidad que lo corrija.",
            "La suma de lo objetado (sin ratificaciones ni devoluciones) contra el valor de "
            "la factura guardado en el motor.",
        )
        hallazgo.glosa = f"{primera.ref}{otras}"
        hallazgo.valor = objetado
        salida.append(hallazgo)
    return salida


def plata_escondida(lecturas: Iterable[Lectura]) -> list[Hallazgo]:
    lecturas = list(lecturas)
    salida = [h for x in lecturas for h in _de_cada_glosa(x)]
    salida += _dobles(lecturas)
    salida += _por_encima(lecturas)
    salida.sort(key=lambda h: (-h.plata, h.tipo, h.glosa))
    return salida


# ─── 3 · Contratos ─────────────────────────────────────────────────────────


@dataclass
class ContratoDelPagador:
    pagador: str
    glosas: int
    plata: float
    glosas_tarifa: int
    plata_tarifa: float
    malla_estado: str
    malla_contrato: str
    malla_dice: str
    base_tarifaria: str
    pdf: str
    clausulas: int
    tarifas: int
    confirmados: int
    que_falta: str


COLUMNAS_CONTRATOS = (
    Columna("pagador", "Entidad", ancho=28),
    Columna("glosas", "Glosas en disputa", "entero", 11),
    Columna("plata", "Plata en disputa", "pesos", 16),
    Columna("glosas_tarifa", "De tarifa (TA)", "entero", 10),
    Columna("plata_tarifa", "Plata de tarifa", "pesos", 15),
    Columna("malla_estado", "La malla", ancho=13),
    Columna("malla_contrato", "Contrato en la malla", ancho=22),
    Columna("malla_dice", "Qué dice la malla", ancho=36),
    Columna("base_tarifaria", "Tarifa pactada (malla)", ancho=30),
    Columna("pdf", "PDF del contrato en el motor", ancho=12),
    Columna("clausulas", "Cláusulas extraídas", "entero", 11),
    Columna("tarifas", "Tarifas pactadas cargadas", "entero", 12),
    Columna("confirmados", "Documentos confirmados del share", "entero", 13),
    Columna("que_falta", "Qué falta", ancho=70),
)

_MALLA_ESTADO = {
    "vigente": "Vigente",
    "vencido": "Vencido",
    "por_confirmar": "Por confirmar",
    "no_empieza": "No ha empezado",
    "no_esta": "No está",
}


def _base_de(contrato: Any) -> str:
    if contrato is None:
        return ""
    texto = _texto(getattr(contrato, "tarifa_texto", ""))
    return texto or _texto(getattr(contrato, "base", ""))


def _que_falta(fila: ContratoDelPagador, estado: str, base: str, aseguradora: bool = False) -> str:
    from app.services.malla_contractual import FECHA_MALLA

    faltas = []
    # A una aseguradora o una ARL no se le busca contrato en la malla: el motor las trata
    # como pagadores sin contrato pactado (`es_aseguradora_o_arl`).
    if estado == "no_esta" and not aseguradora:
        faltas.append(
            "No aparece en la malla de contratación"
            + (
                ": sus glosas de tarifa se defienden sin un contrato pactado. Confirmar con "
                "Contratación si hay uno."
                if fila.plata_tarifa > _TOL
                else "."
            )
        )
    elif estado in ("vencido", "no_empieza"):
        faltas.append(
            f"La malla del {FECHA_MALLA.strftime('%d/%m/%Y')} dice que {fila.malla_dice}. "
            "Confirmar con Contratación si hubo prórroga o uno nuevo."
        )
    elif estado == "por_confirmar":
        faltas.append(f"La malla dice que {fila.malla_dice}.")
    if estado != "no_esta" and fila.pdf != "Sí":
        faltas.append(
            "Cargar el PDF del contrato en «Contratos»: sin él, el escrito no puede citar "
            "sus cláusulas."
        )
    elif fila.pdf == "Sí" and fila.clausulas == 0:
        faltas.append("El PDF está cargado, pero el motor no tiene sus cláusulas extraídas.")
    if fila.glosas_tarifa and not fila.tarifas and base.upper() in ("PACTADA", "PROPIA", "MIXTA"):
        faltas.append(
            "Cargar el tarifario pactado en «Tarifas»: sin él, el motor no compara lo "
            "facturado con lo pactado."
        )
    return " ".join(faltas)


def contratos_por_pagador(
    lecturas: Iterable[Lectura],
    *,
    en_el_motor_de: Callable[[str], dict],
    hoy: date,
) -> list[ContratoDelPagador]:
    """Por entidad con glosas en disputa: la malla, lo cargado en el motor y lo que falta.

    `en_el_motor_de(pagador)` dice qué tiene el motor de esa entidad:
    {"pdf": bool, "clausulas": int, "tarifas": int, "confirmados": int}."""
    from app.services.acta_conciliacion_armar import familia_de
    from app.services.malla_contractual import lo_que_dice_de, vigente
    from app.services.glosa_service import es_aseguradora_o_arl

    por_pagador: dict[str, list[Lectura]] = defaultdict(list)
    for x in lecturas:
        if en_disputa(x.g):
            por_pagador[x.pagador].append(x)
    filas = []
    for pagador, xs in por_pagador.items():
        tarifa = [x for x in xs if familia_de(x.codigo) == "TA"]
        malla = lo_que_dice_de(pagador, hoy)
        contrato = vigente(pagador, hoy)
        base_codigo = _texto(getattr(contrato, "base", "")) if contrato else ""
        motor = en_el_motor_de(pagador) or {}
        fila = ContratoDelPagador(
            pagador=pagador,
            glosas=len(xs),
            plata=round(sum(x.valor for x in xs), 2),
            glosas_tarifa=len(tarifa),
            plata_tarifa=round(sum(x.valor for x in tarifa), 2),
            malla_estado=_MALLA_ESTADO.get(malla["estado"], malla["estado"]),
            malla_contrato=_texto(malla.get("numero")),
            malla_dice=_texto(malla.get("texto")),
            base_tarifaria=_base_de(contrato),
            pdf="Sí" if motor.get("pdf") else "No",
            clausulas=int(motor.get("clausulas") or 0),
            tarifas=int(motor.get("tarifas") or 0),
            confirmados=int(motor.get("confirmados") or 0),
            que_falta="",
        )
        fila.que_falta = _que_falta(
            fila, malla["estado"], base_codigo, es_aseguradora_o_arl(pagador)
        )
        filas.append(fila)
    filas.sort(key=lambda f: (not f.que_falta, -f.plata_tarifa, -f.plata, f.pagador))
    return filas


@dataclass
class ContratoPorVencer:
    pagador: str
    numero: str
    desde: Optional[date]
    hasta: Optional[date]
    dias: int
    situacion: str


COLUMNAS_POR_VENCER = (
    Columna("pagador", "Entidad", ancho=30),
    Columna("numero", "Contrato", ancho=24),
    Columna("desde", "Desde", "fecha", 12),
    Columna("hasta", "Hasta", "fecha", 12),
    Columna("dias", "Días", "entero", 8),
    Columna("situacion", "Situación", ancho=60),
)


def contratos_por_vencer(hoy: date) -> list[ContratoPorVencer]:
    """Los contratos de la malla que se acaban pronto, y los que vencieron después de la
    fecha de la malla (puede que se hayan prorrogado y la malla no lo sepa)."""
    from app.services.malla_contractual import estado_vigencia

    estado = estado_vigencia(hoy)
    filas = []
    for c in estado["por_vencer"]:
        filas.append(
            ContratoPorVencer(
                pagador=c["pagador"],
                numero=c["numero"],
                desde=date.fromisoformat(c["desde"]),
                hasta=date.fromisoformat(c["hasta"]) if c["hasta"] else None,
                dias=int(c["dias"]),
                situacion=f"Se acaba en {c['dias']} días: empezar a renegociar.",
            )
        )
    for c in estado["vencidos"]:
        if not c.get("vencio_despues_de_la_malla"):
            continue
        filas.append(
            ContratoPorVencer(
                pagador=c["pagador"],
                numero=c["numero"],
                desde=date.fromisoformat(c["desde"]),
                hasta=date.fromisoformat(c["hasta"]) if c["hasta"] else None,
                dias=int(c["dias"]),
                situacion=(
                    f"Venció hace {-int(c['dias'])} días, después de la fecha de la malla: "
                    "confirmar con Contratación si hubo prórroga."
                ),
            )
        )
    filas.sort(key=lambda f: f.dias)
    return filas


# ─── 4 · La mesa, por entidad ──────────────────────────────────────────────


@dataclass
class MesaDelPagador:
    pagador: str
    glosas: int
    plata: float
    defender: int
    plata_defender: float
    aceptadas: int
    plata_aceptada: float
    medico: int
    plata_medico: float
    revisar: int
    plata_revisar: float
    recuperable: float
    historial: str


COLUMNAS_MESA = (
    Columna("pagador", "Entidad", ancho=28),
    Columna("glosas", "Glosas en disputa", "entero", 11),
    Columna("plata", "Plata en disputa", "pesos", 16),
    Columna("defender", "Defender: glosas", "entero", 10),
    Columna("plata_defender", "Defender: plata", "pesos", 15),
    Columna("aceptadas", "Ya aceptadas: glosas", "entero", 10),
    Columna("plata_aceptada", "Ya aceptado: plata", "pesos", 15),
    Columna("medico", "Decide el médico: glosas", "entero", 10),
    Columna("plata_medico", "Decide el médico: plata", "pesos", 15),
    Columna("revisar", "Revisar: glosas", "entero", 10),
    Columna("plata_revisar", "Revisar: plata", "pesos", 15),
    Columna("recuperable", "Recuperación posible (estimada)", "pesos", 16),
    Columna("historial", "En las mesas cerradas con esta entidad", ancho=50),
)


@dataclass
class GlosaDeLaMesa:
    pagador: str
    glosa: str
    factura: str
    codigo: str
    valor: float
    aceptado: float
    sugerencia: str
    por_que: str
    riesgo: int
    nivel: str
    gestor: str


COLUMNAS_GLOSAS_MESA = (
    Columna("pagador", "Entidad", ancho=26),
    Columna("glosa", "Glosa", ancho=11),
    Columna("factura", "Factura", ancho=16),
    Columna("codigo", "Código", ancho=10),
    Columna("valor", "Valor objetado", "pesos"),
    Columna("aceptado", "Ya aceptado", "pesos"),
    Columna("sugerencia", "Sugerencia (decide el auditor)", ancho=30),
    Columna("por_que", "Por qué", ancho=70),
    Columna("riesgo", "Riesgo de ratificación (0 a 100)", "entero", 12),
    Columna("nivel", "Nivel", ancho=9),
    Columna("gestor", "Gestor", ancho=24),
)


def _texto_del_historial(veces: Counter) -> str:
    total = sum(veces.values())
    if not total:
        return "Sin mesas cerradas con esta entidad en el motor."
    partes = [
        f"{n} {nombre}"
        for nombre, n in (
            ("levantadas", veces.get("LEVANTADA", 0)),
            ("aceptadas", veces.get("ACEPTADA", 0)),
            ("ratificadas", veces.get("RATIFICADA", 0)),
            ("repartidas", veces.get("REPARTIDA", 0)),
        )
        if n
    ]
    return f"{total} renglones de los mismos códigos: " + ", ".join(partes) + "."


def mesa_por_pagador(
    lecturas: Iterable[Lectura],
    *,
    historial_de: Optional[Callable[[str, str, set], dict]] = None,
) -> tuple[list[MesaDelPagador], list[GlosaDeLaMesa]]:
    """Lo que la mesa sugeriría con cada glosa en disputa, y la cuenta por entidad.

    `historial_de(pagador, nit, códigos)` dice cómo terminaron esos códigos en las mesas
    cerradas con la entidad ({código: {resultado: veces}}), como la mesa."""
    from app.services import sugerencia_mesa as sm

    # La razón de los soportes sale igual en todas, porque aquí no se busca en el archivo
    # de soportes (la mesa sí lo hace): no se repite en cada renglón.
    sin_soportes = sm._razon_de_soportes({})
    por_pagador: dict[str, list[Lectura]] = defaultdict(list)
    for x in lecturas:
        if en_disputa(x.g):
            por_pagador[x.pagador].append(x)
    resumen, detalle = [], []
    for pagador, xs in por_pagador.items():
        nit = next(
            (
                _texto(getattr(x.g, "tercero_nit", ""))
                for x in xs
                if getattr(x.g, "tercero_nit", None)
            ),
            "",
        )
        codigos = {x.codigo for x in xs if x.codigo}
        historial = (historial_de(pagador, nit, codigos) if historial_de else None) or {}
        fila = MesaDelPagador(pagador, len(xs), 0.0, 0, 0.0, 0, 0.0, 0, 0.0, 0, 0.0, 0.0, "")
        veces: Counter = Counter()
        for cod in codigos:
            veces.update(historial.get(cod) or {})
        for x in xs:
            sug = sm.sugerir(
                x.codigo, x.valor, sm.datos_de_la_glosa(x.g), {}, historial.get(x.codigo)
            )
            score = int(x.riesgo.get("score") or 0)
            fila.plata += x.valor
            # Cada peso objetado va a un solo montón, así los montones suman lo que está
            # en disputa. La aceptada en parte cuenta como glosa en «ya aceptadas», y el
            # resto de su plata, que el HUS defendió, va a «defender».
            aceptada = 0.0
            if sug.aceptado_en_el_tramite > 0 or sug.accion in (sm.ACEPTAR, sm.ACEPTAR_PARCIAL):
                # Lo que el HUS de verdad aceptó en el trámite. Desde P-260 (09-12-2026)
                # la mesa dice «Revisar» y no sugiere cifras: el dato viene aparte. Con
                # una nota crédito por menos de lo objetado, el resto no se aceptó.
                fila.aceptadas += 1
                aceptada = min(
                    sug.aceptado_en_el_tramite or sug.valor_aceptado or x.aceptado or x.valor,
                    x.valor,
                )
                fila.plata_defender += x.valor - aceptada
            elif sug.accion == sm.NO_ACEPTAR:
                fila.defender += 1
                fila.plata_defender += x.valor
            elif sug.accion == sm.DECIDE_EL_MEDICO:
                fila.medico += 1
                fila.plata_medico += x.valor
            else:
                fila.revisar += 1
                fila.plata_revisar += x.valor
            fila.plata_aceptada += aceptada
            fila.recuperable += (x.valor - aceptada) * (100 - score) / 100
            detalle.append(
                GlosaDeLaMesa(
                    pagador=pagador,
                    glosa=x.ref,
                    factura=x.factura,
                    codigo=x.codigo,
                    valor=x.valor,
                    aceptado=x.aceptado,
                    sugerencia=sug.titulo,
                    por_que=" ".join(r for r in sug.razones if r and r != sin_soportes),
                    riesgo=score,
                    nivel=str(x.riesgo.get("nivel") or ""),
                    gestor=_gestor(x.g),
                )
            )
        for campo in (
            "plata",
            "plata_defender",
            "plata_aceptada",
            "plata_medico",
            "plata_revisar",
            "recuperable",
        ):
            setattr(fila, campo, round(getattr(fila, campo), 2))
        fila.historial = _texto_del_historial(veces)
        resumen.append(fila)
    resumen.sort(key=lambda f: (-f.plata, f.pagador))
    detalle.sort(key=lambda d: (d.pagador, -d.valor, d.glosa))
    return resumen, detalle


# ─── 5 · Los tiempos ───────────────────────────────────────────────────────


@dataclass
class Tiempos:
    """Cómo se cumplieron los plazos en un grupo de glosas (una entidad o un gestor)."""

    nombre: str
    glosas: int = 0
    hus_a_tiempo: int = 0
    hus_tarde: int = 0
    hus_vencidas: int = 0
    hus_vencidas_sin_escrito: int = 0
    hus_plata_vencida: float = 0.0
    hus_corriendo: int = 0
    hus_promedio: Optional[float] = None
    hus_porcentaje: Optional[float] = None
    eps_formulo_tarde: int = 0
    eps_formulo_tarde_regla: int = 0
    eps_plata_formulo_tarde: float = 0.0
    eps_decidio_a_tiempo: int = 0
    eps_decidio_tarde: int = 0
    eps_sin_decidir: int = 0
    eps_plata_sin_decidir: float = 0.0
    eps_promedio: Optional[float] = None
    _dias_hus: list = field(default_factory=list, repr=False)
    _dias_eps: list = field(default_factory=list, repr=False)

    def sumar(self, x: Lectura, *, con_la_entidad: bool = True) -> None:
        self.glosas += 1
        r = x.responder
        if r.estado == mv.A_TIEMPO:
            self.hus_a_tiempo += 1
        elif r.estado == mv.TARDE:
            self.hus_tarde += 1
        elif r.estado == mv.VENCIDO:
            self.hus_vencidas += 1
            self.hus_plata_vencida += x.defendido
            if not tiene_escrito(x.g):
                self.hus_vencidas_sin_escrito += 1
        elif r.estado == mv.CORRIENDO:
            self.hus_corriendo += 1
        if r.dias_usados is not None:
            self._dias_hus.append(r.dias_usados)
        if not con_la_entidad:
            return
        if x.formular.estado == mv.TARDE:
            self.eps_formulo_tarde += 1
            self.eps_plata_formulo_tarde += x.valor
            # La que el motor contesta como extemporánea, con los días de Cartera (CO-04).
            if x.extemporanea:
                self.eps_formulo_tarde_regla += 1
        d = x.decidir
        if d.estado == mv.A_TIEMPO:
            self.eps_decidio_a_tiempo += 1
        elif d.estado == mv.TARDE:
            self.eps_decidio_tarde += 1
        elif d.estado == mv.VENCIDO:
            self.eps_sin_decidir += 1
            self.eps_plata_sin_decidir += x.defendido
        if d.dias_usados is not None:
            self._dias_eps.append(d.dias_usados)

    def cerrar(self) -> "Tiempos":
        if self._dias_hus:
            self.hus_promedio = round(sum(self._dias_hus) / len(self._dias_hus), 1)
        if self._dias_eps:
            self.eps_promedio = round(sum(self._dias_eps) / len(self._dias_eps), 1)
        cumplidas = self.hus_a_tiempo + self.hus_tarde
        if cumplidas:
            self.hus_porcentaje = round(self.hus_a_tiempo / cumplidas * 100, 1)
        self.hus_plata_vencida = round(self.hus_plata_vencida, 2)
        self.eps_plata_formulo_tarde = round(self.eps_plata_formulo_tarde, 2)
        self.eps_plata_sin_decidir = round(self.eps_plata_sin_decidir, 2)
        return self


COLUMNAS_TIEMPOS_PAGADOR = (
    Columna("nombre", "Entidad", ancho=28),
    Columna("glosas", "Glosas", "entero", 9),
    Columna("hus_a_tiempo", "HUS: respondidas a tiempo", "entero", 11),
    Columna("hus_tarde", "HUS: respondidas tarde", "entero", 11),
    Columna("hus_porcentaje", "HUS: % a tiempo", "porcentaje", 10),
    Columna("hus_vencidas", "HUS: plazo vencido sin fecha de radicación", "entero", 12),
    Columna("hus_vencidas_sin_escrito", "HUS: de esas, sin escrito", "entero", 11),
    Columna("hus_plata_vencida", "HUS: plata con el plazo vencido", "pesos", 15),
    Columna("hus_corriendo", "HUS: con plazo corriendo", "entero", 11),
    Columna("hus_promedio", "HUS: días hábiles en responder (promedio)", "decimal", 13),
    Columna("eps_formulo_tarde", "Entidad: glosó después de los 20 días (reloj)", "entero", 13),
    Columna(
        "eps_formulo_tarde_regla",
        "Entidad: de esas, extemporáneas por los días de Cartera",
        "entero",
        14,
    ),
    Columna("eps_plata_formulo_tarde", "Entidad: plata glosada tarde", "pesos", 15),
    Columna("eps_decidio_a_tiempo", "Entidad: decidió a tiempo", "entero", 11),
    Columna("eps_decidio_tarde", "Entidad: decidió tarde", "entero", 11),
    Columna("eps_sin_decidir", "Entidad: se pasó sin decidir", "entero", 11),
    Columna("eps_plata_sin_decidir", "Entidad: plata sin decidir", "pesos", 15),
    Columna("eps_promedio", "Entidad: días hábiles en decidir (promedio)", "decimal", 13),
)

COLUMNAS_TIEMPOS_GESTOR = (
    Columna("nombre", "Gestor", ancho=28),
    Columna("glosas", "Glosas", "entero", 9),
    Columna("hus_a_tiempo", "Respondidas a tiempo", "entero", 11),
    Columna("hus_tarde", "Respondidas tarde", "entero", 11),
    Columna("hus_porcentaje", "% a tiempo", "porcentaje", 10),
    Columna("hus_vencidas", "Plazo vencido sin fecha de radicación", "entero", 12),
    Columna("hus_vencidas_sin_escrito", "De esas, sin escrito", "entero", 11),
    Columna("hus_plata_vencida", "Plata con el plazo vencido", "pesos", 15),
    Columna("hus_corriendo", "Con plazo corriendo", "entero", 11),
    Columna("hus_promedio", "Días hábiles en responder (promedio)", "decimal", 13),
)


def tiempos(lecturas: Iterable[Lectura]) -> tuple[list[Tiempos], list[Tiempos]]:
    """Los plazos del reloj del motor, contados por entidad y por gestor."""
    por_pagador: dict[str, Tiempos] = {}
    por_gestor: dict[str, Tiempos] = {}
    for x in lecturas:
        por_pagador.setdefault(x.pagador, Tiempos(x.pagador)).sumar(x)
        gestor = _gestor(x.g)
        por_gestor.setdefault(gestor, Tiempos(gestor)).sumar(x, con_la_entidad=False)
    pagadores = sorted(
        (t.cerrar() for t in por_pagador.values()), key=lambda t: (-t.glosas, t.nombre)
    )
    gestores = sorted(
        (t.cerrar() for t in por_gestor.values()), key=lambda t: (-t.glosas, t.nombre)
    )
    return pagadores, gestores


# ─── Todo junto ────────────────────────────────────────────────────────────


@dataclass
class Radiografia:
    hoy: date
    glosas: int
    por_radicar: list[EscritoPorRadicar]
    hallazgos: list[Hallazgo]
    contratos: list[ContratoDelPagador]
    por_vencer: list[ContratoPorVencer]
    mesa: list[MesaDelPagador]
    glosas_mesa: list[GlosaDeLaMesa]
    tiempos_pagador: list[Tiempos]
    tiempos_gestor: list[Tiempos]

    def resumen(self) -> list[tuple[str, str, Any]]:
        """Las cifras de la primera hoja: (mirada, qué, cuánto)."""
        filas: list[tuple[str, str, Any]] = []
        altos = [f for f in self.por_radicar if f.nivel == "ALTO"]
        filas += [
            (
                "1 · La EPS lee primero",
                "Escritos listos que todavía no han salido",
                len(self.por_radicar),
            ),
            ("1 · La EPS lee primero", "De esos, con riesgo ALTO de ratificación", len(altos)),
            (
                "1 · La EPS lee primero",
                "Plata en riesgo en esos escritos (estimada)",
                round(sum(f.plata_en_riesgo for f in self.por_radicar), 2),
            ),
        ]
        por_tipo: dict[str, list[Hallazgo]] = defaultdict(list)
        for h in self.hallazgos:
            por_tipo[h.tipo].append(h)
        for tipo in TIPOS_DE_HALLAZGO:
            hs = por_tipo.get(tipo, [])
            filas.append(("2 · Plata escondida", f"{tipo}: casos", len(hs)))
            filas.append(
                ("2 · Plata escondida", f"{tipo}: plata", round(sum(h.plata for h in hs), 2))
            )
        con_faltas = [c for c in self.contratos if c.que_falta]
        filas += [
            ("3 · Contratos", "Entidades con glosas en disputa", len(self.contratos)),
            ("3 · Contratos", "De esas, con algo por resolver en el contrato", len(con_faltas)),
            (
                "3 · Contratos",
                "Plata de tarifa en esas entidades",
                round(sum(c.plata_tarifa for c in con_faltas), 2),
            ),
            (
                "3 · Contratos",
                "Contratos que se acaban pronto o por confirmar",
                len(self.por_vencer),
            ),
        ]
        filas += [
            ("4 · La mesa", "Plata en disputa", round(sum(m.plata for m in self.mesa), 2)),
            (
                "4 · La mesa",
                "Se defiende (no aceptar)",
                round(sum(m.plata_defender for m in self.mesa), 2),
            ),
            (
                "4 · La mesa",
                "Ya aceptado en el trámite",
                round(sum(m.plata_aceptada for m in self.mesa), 2),
            ),
            (
                "4 · La mesa",
                "La decide el médico",
                round(sum(m.plata_medico for m in self.mesa), 2),
            ),
            (
                "4 · La mesa",
                "Por revisar antes de decidir",
                round(sum(m.plata_revisar for m in self.mesa), 2),
            ),
            (
                "4 · La mesa",
                "Recuperación posible (estimada)",
                round(sum(m.recuperable for m in self.mesa), 2),
            ),
        ]
        a_tiempo = sum(t.hus_a_tiempo for t in self.tiempos_pagador)
        tarde = sum(t.hus_tarde for t in self.tiempos_pagador)
        filas += [
            (
                "5 · Los tiempos",
                "HUS: % de respuestas a tiempo",
                round(a_tiempo / (a_tiempo + tarde) * 100, 1) if a_tiempo + tarde else "sin dato",
            ),
            # El % sale solo de las que tienen la fecha de radicación: se dice de cuántas.
            (
                "5 · Los tiempos",
                "HUS: respuestas con fecha de radicación (la base del %)",
                a_tiempo + tarde,
            ),
            (
                "5 · Los tiempos",
                "HUS: plazo vencido sin fecha de radicación",
                sum(t.hus_vencidas for t in self.tiempos_pagador),
            ),
            (
                "5 · Los tiempos",
                "HUS: de esas, sin escrito",
                sum(t.hus_vencidas_sin_escrito for t in self.tiempos_pagador),
            ),
            (
                "5 · Los tiempos",
                "HUS: plata con el plazo vencido",
                round(sum(t.hus_plata_vencida for t in self.tiempos_pagador), 2),
            ),
            (
                "5 · Los tiempos",
                "Entidades: glosas formuladas después de los 20 días (reloj)",
                sum(t.eps_formulo_tarde for t in self.tiempos_pagador),
            ),
            (
                "5 · Los tiempos",
                "Entidades: de esas, extemporáneas por los días de Cartera",
                sum(t.eps_formulo_tarde_regla for t in self.tiempos_pagador),
            ),
            (
                "5 · Los tiempos",
                "Entidades: respuestas sin decidir con el plazo vencido",
                sum(t.eps_sin_decidir for t in self.tiempos_pagador),
            ),
            (
                "5 · Los tiempos",
                "Entidades: plata esperando decisión con el plazo vencido",
                round(sum(t.eps_plata_sin_decidir for t in self.tiempos_pagador), 2),
            ),
        ]
        return filas


def armar(
    glosas: Iterable[Any],
    *,
    hoy: date,
    pagador_de: Callable[[Any], str] = pagador_simple,
    tiene_contrato: Optional[Callable[[str], bool]] = None,
    en_el_motor_de: Optional[Callable[[str], dict]] = None,
    historial_de: Optional[Callable[[str, str, set], dict]] = None,
    al_avanzar: Optional[Callable[[int], None]] = None,
) -> Radiografia:
    """Las cinco miradas sobre las glosas que se le pasan (las que cuentan en el motor).

    `tiene_contrato(pagador)`: si no se pasa, se mira solo la malla de contratación.
    `al_avanzar(n)`: para que la herramienta diga que sigue viva (mandamiento 6)."""
    from app.services.malla_contractual import contratos_de

    revisar_contrato = tiene_contrato or (lambda pagador: bool(contratos_de(pagador)))
    contrato_de: dict[str, bool] = {}
    lecturas = []
    for n, g in enumerate(glosas, 1):
        pagador = pagador_de(g)
        if pagador not in contrato_de:
            contrato_de[pagador] = bool(revisar_contrato(pagador))
        lectura = leer(g, pagador, contrato_de[pagador], hoy)
        lectura.g = aligerar(g)
        lecturas.append(lectura)
        if al_avanzar and n % 500 == 0:
            al_avanzar(n)
    mesa, glosas_mesa = mesa_por_pagador(lecturas, historial_de=historial_de)
    tiempos_pagador, tiempos_gestor = tiempos(lecturas)
    return Radiografia(
        hoy=hoy,
        glosas=len(lecturas),
        por_radicar=escritos_por_radicar(lecturas),
        hallazgos=plata_escondida(lecturas),
        contratos=contratos_por_pagador(
            lecturas, en_el_motor_de=en_el_motor_de or (lambda _p: {}), hoy=hoy
        ),
        por_vencer=contratos_por_vencer(hoy),
        mesa=mesa,
        glosas_mesa=glosas_mesa,
        tiempos_pagador=tiempos_pagador,
        tiempos_gestor=tiempos_gestor,
    )
