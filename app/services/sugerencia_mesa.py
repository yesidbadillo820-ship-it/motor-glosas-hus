"""La sugerencia de la mesa: ¿aceptar o no aceptar esta glosa? (06-10-2026)

POR QUÉ EXISTE. Pedido de Yesid, con la mesa de S.O.S. abierta: «ya que el
motor tiene contratos y soportes, que le sugiera al gestor si debe aceptar
o no debe aceptar; que sea también una ayuda, ya que este apartado es súper
importante». La mesa mostraba los valores para repartir, pero no lo que el
motor YA SABE de cada glosa. Eso estaba en otra pantalla, y la EPS esperando.

QUÉ ES Y QUÉ NO ES. Es una SUGERENCIA con sus razones a la vista. **No
decide** (mandamiento 9): no llena ningún valor y no cambia el acta. Lo que
se acepta, levanta o ratifica lo escribe el gestor. Y cada razón dice de
dónde salió (el código de respuesta del trámite, la glosa GL-…, el conteo de
soportes, las mesas anteriores), para que se pueda comprobar sin fe ciega
(mandamiento 10).

LAS REGLAS, en orden. La primera que aplica fija la sugerencia; las demás
solo agregan razones:

1. **Lo que el hospital ya respondió en el trámite de esa glosa**, si la
   glosa está en el motor. Es la posición que el hospital ya sostuvo por
   escrito ante la EPS:
     - RE9502 o estado EXTEMPORANEA → no aceptar: la glosa fue extemporánea
       (art. 57 de la Ley 1438 de 2011, aceptación tácita de la factura);
     - RE9702 / RE9701, estado ACEPTADA o nota crédito → revisar: en el
       trámite ya se aceptó;
     - RE9801, estado PARCIALMENTE_ACEPTADA o un valor aceptado menor que
       lo objetado → revisar: en el trámite se aceptó una parte.
     Hasta el 09-12-2026 esas dos decían «Aceptar» y «Aceptar solo $X». P-260
     (Yesid, G-73: «E: de acuerdo con la propuesta de cada una»; lo propuesto:
     «la sugerencia dice REVISAR en vez de aceptar. Para que el motor diga lo
     mismo en todas partes; la cifra la pone el gestor»), como MG-25 en la
     respuesta a la glosa. Lo que se aceptó en el trámite va en las razones y
     en `aceptado_en_el_tramite`, que no es una cifra sugerida;
     - RE9901 / RE9602 / RE9501 / RE9601 → no aceptar: el hospital ya la
       defendió;
     - sin código de respuesta, pero con su escrito, sin nada aceptado y
       RESPONDIDA o RATIFICADA → no aceptar: el hospital ya la defendió. Así
       quedan las que el motor contesta solo: su escrito no guarda el código
       (PN-54, 19-11-2026). A la glosa no se le escribe ningún código. Desde el
       04-12-2026 el escrito se reconoce por su texto, no por su fecha: el
       letrero de «pendiente» no cuenta, y el escrito sin fecha sí.
2. **Si no hay trámite, la posición del motor según el tipo de glosa**:
     - pertinencia (CL) → la decide el médico auditor;
     - cobertura (CO) → no aceptar, que es lo que el motor responde por
       defecto: el servicio está en el Plan de Beneficios salvo exclusión
       expresa (art. 15 de la Ley 1751 de 2015). La excepción es CO4601,
       los topes SOAT/ADRES: se pide el certificado de agotamiento del tope;
     - soportes (SO) → no aceptar si la factura tiene soportes en el
       archivo; revisar si no los tiene o si todavía no se sabe;
     - tarifas (TA) y lo demás → revisar.
3. **Siempre, como razones**: los soportes de la factura y lo que pasó con
   el mismo código en las mesas cerradas con la misma EPS.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional

from app.services import acta_conciliacion_armar as armador

NO_ACEPTAR = "NO_ACEPTAR"
ACEPTAR = "ACEPTAR"
ACEPTAR_PARCIAL = "ACEPTAR_PARCIAL"
DECIDE_EL_MEDICO = "DECIDE_EL_MEDICO"
REVISAR = "REVISAR"

TITULOS = {
    NO_ACEPTAR: "No aceptar: pedir que la EPS levante",
    ACEPTAR: "Aceptar",
    ACEPTAR_PARCIAL: "Aceptar en parte",
    DECIDE_EL_MEDICO: "La decide el médico auditor",
    REVISAR: "Revisar antes de decidir",
}

#: P-260: lo que dice la mesa cuando en el trámite ya se aceptó la glosa, o una
#: parte. Sigue siendo REVISAR: lo que se acepte en la mesa lo escribe el gestor.
TITULO_YA_ACEPTADA = "Revisar: en el trámite ya se aceptó"
TITULO_ACEPTADA_EN_PARTE = "Revisar: en el trámite se aceptó una parte"

# Los códigos de respuesta, del catálogo oficial (catalogo_glosas.py y
# salud_total_service.py).
_RE_EXTEMPORANEA = {"RE9502", "RE9501"}
_RE_NO_ACEPTADA = {"RE9901", "RE9602", "RE9601"}
_RE_ACEPTADA = {"RE9702", "RE9701"}
_RE_PARCIAL = {"RE9801"}
# PN-54: los estados de una glosa contestada (antes y después de que la entidad
# ratifique). La que pide soportes o espera a una persona no se contestó.
_CONTESTADA = {"RESPONDIDA", "RATIFICADA"}

_TOL = 0.5


@dataclass
class Sugerencia:
    accion: str
    titulo: str
    razones: list[str] = field(default_factory=list)
    # Cuánto aceptar. Desde P-260 (09-12-2026) la mesa no sugiere cifras: queda en
    # 0, y el campo se conserva para quien lo lea.
    valor_aceptado: float = 0.0
    # Lo que el hospital ya aceptó en el trámite de la glosa: un dato, no una
    # sugerencia. Lo usa la radiografía de cartera para contar lo ya aceptado.
    aceptado_en_el_tramite: float = 0.0

    def a_dict(self) -> dict:
        return asdict(self)


def _cop(valor: float) -> str:
    return "$" + f"{round(valor or 0):,.0f}".replace(",", ".")


def _desde_el_tramite(glosa: dict, objetado: float) -> Optional[Sugerencia]:
    """La regla 1: lo que el hospital ya respondió por escrito."""
    codigo = (glosa.get("codigo_respuesta") or "").strip().upper()
    estado = (glosa.get("estado") or "").strip().upper()
    aceptado = float(glosa.get("valor_aceptado") or 0.0)
    nota = (glosa.get("numero_nota_credito") or "").strip()
    gl = f"GL-{glosa['id']}"
    con_codigo = f" ({codigo})" if codigo else ""

    if codigo in _RE_EXTEMPORANEA or estado == "EXTEMPORANEA":
        return Sugerencia(
            NO_ACEPTAR,
            TITULOS[NO_ACEPTAR],
            [
                f"En el trámite, el hospital respondió que la glosa fue EXTEMPORÁNEA{con_codigo}, "
                f"{gl}: la EPS la formuló fuera de los 20 días hábiles del art. 57 de la "
                "Ley 1438 de 2011, y eso es aceptación tácita de la factura."
            ],
        )
    if (
        nota
        or codigo in _RE_ACEPTADA
        or estado == "ACEPTADA"
        or (objetado > 0 and aceptado >= objetado - _TOL)
    ):
        detalle = f", con la nota crédito {nota}" if nota else ""
        return Sugerencia(
            REVISAR,
            TITULO_YA_ACEPTADA,
            [
                f"En el trámite, el hospital YA ACEPTÓ esta glosa{con_codigo}{detalle}, {gl}. "
                "Lo que se acepte en la mesa lo escribe usted."
            ],
            aceptado_en_el_tramite=aceptado or objetado,
        )
    if codigo in _RE_PARCIAL or estado == "PARCIALMENTE_ACEPTADA" or 0 < aceptado < objetado:
        return Sugerencia(
            REVISAR,
            TITULO_ACEPTADA_EN_PARTE,
            [
                f"En el trámite, el hospital aceptó una parte{con_codigo}: {_cop(aceptado)} de "
                f"{_cop(objetado)}, {gl}. El resto lo defendió. Lo que se acepte en la mesa "
                "lo escribe usted."
            ],
            aceptado_en_el_tramite=aceptado,
        )
    if codigo in _RE_NO_ACEPTADA:
        return Sugerencia(
            NO_ACEPTAR,
            TITULOS[NO_ACEPTAR],
            [
                f"En el trámite, el hospital NO aceptó esta glosa ({codigo}), {gl}: "
                "la defendió por escrito. En la mesa se sostiene esa respuesta."
            ],
        )
    # PN-54 (Yesid, 19-11-2026): «La sugerencia de la mesa también mira lo que el
    # motor contestó solo. No se le pone a la glosa un código que nadie
    # escribió». El contestado automático solo defiende y no guarda el código.
    #
    # 04-12-2026 (Radiografía de cartera, primera corrida en el PC; lo propuso
    # Claude): la regla sabía que había escrito solo por su FECHA, y 5.314 glosas
    # en disputa tenían el escrito sin ella (lo escrito antes de P-194, el
    # 11-11-2026, y los caminos que no la anotan). Salían por el tipo de glosa:
    # $15.131 millones en «Revisar antes de decidir». Ahora manda el texto: hay
    # escrito si no es el letrero de «pendiente» (`con_escrito`, con
    # `detector_requiere_soportes.sin_dictamen_real`). La fecha queda en la razón.
    escrito_del = str(glosa.get("escrito_en") or "")[:10]
    con_escrito = glosa.get("con_escrito")
    if con_escrito is None:  # quien no lo dice: como antes, por la fecha
        con_escrito = bool(escrito_del)
    if not codigo and con_escrito and estado in _CONTESTADA and aceptado <= _TOL:
        cuando = (
            f"escrito del {escrito_del}"
            if escrito_del
            else "el motor no guardó la fecha del escrito"
        )
        return Sugerencia(
            NO_ACEPTAR,
            TITULOS[NO_ACEPTAR],
            [
                f"En el trámite, el hospital contestó esta glosa sin aceptar nada "
                f"({cuando}), {gl}: la defendió por escrito. El escrito no quedó con "
                "código de respuesta, como pasa cuando el motor la contesta solo. En la mesa "
                "se sostiene esa respuesta."
            ],
        )
    return None


def _desde_el_tipo_de_glosa(cod: str, soportes: dict) -> Sugerencia:
    """La regla 2: la posición del motor según el tipo de glosa."""
    familia = armador.familia_de(cod)
    if familia == "CL":
        return Sugerencia(
            DECIDE_EL_MEDICO,
            TITULOS[DECIDE_EL_MEDICO],
            [
                "Es una glosa de pertinencia médica: la decide el médico auditor con la "
                "historia clínica. El motor no la sugiere."
            ],
        )
    if familia == "CO":
        if cod.startswith("CO46"):
            return Sugerencia(
                REVISAR,
                TITULOS[REVISAR],
                [
                    "Glosa de topes SOAT/ADRES (CO46): pida el certificado de agotamiento del "
                    "tope. Si la EPS demuestra con cifras que el tope NO se agotó, el cobro va "
                    "a la aseguradora; si no lo demuestra, no se acepta."
                ],
            )
        return Sugerencia(
            NO_ACEPTAR,
            TITULOS[NO_ACEPTAR],
            [
                "Glosa de cobertura: el motor no la acepta por defecto. El servicio está en "
                "el Plan de Beneficios salvo exclusión expresa (art. 15 de la Ley 1751 de "
                "2015). Antes de sostenerlo, verifique que el servicio no esté en la lista "
                "de exclusiones."
            ],
        )
    if familia == "SO":
        if soportes.get("estado") == "CON_SOPORTES":
            return Sugerencia(
                NO_ACEPTAR,
                TITULOS[NO_ACEPTAR],
                [
                    "Glosa de soportes, y la factura SÍ tiene soportes en el archivo del "
                    "hospital: muéstrelos en la mesa (botón «Gestionar»)."
                ],
            )
        return Sugerencia(
            REVISAR,
            TITULOS[REVISAR],
            [
                "Glosa de soportes: hay que encontrar el soporte que pide la EPS. Sin él, "
                "es difícil de sostener."
            ],
        )
    if familia == "TA":
        return Sugerencia(
            REVISAR,
            TITULOS[REVISAR],
            [
                "Glosa de tarifa: compare el valor facturado con la tarifa pactada en el "
                "contrato (pantalla «Contratos»). Si se facturó por encima de lo pactado, "
                "lo que se acepte lo decide usted; si no, se defiende."
            ],
        )
    return Sugerencia(
        REVISAR,
        TITULOS[REVISAR],
        [f"El motor no tiene una posición fija para las glosas {familia or 'de este tipo'}."],
    )


def _razon_de_soportes(soportes: dict) -> str:
    estado = soportes.get("estado")
    if estado == "CON_SOPORTES":
        tipos = sorted(
            {
                (a.get("tipo_codigo") or "").upper()
                for a in soportes.get("archivos") or []
                if a and a.get("tipo_codigo")
            }
        )
        cuales = f" ({', '.join(tipos[:6])})" if tipos else ""
        return f"La factura tiene {soportes.get('cuantos', 0)} soporte(s) en el archivo{cuales}."
    if estado == "SIN_SOPORTES":
        return "No se encontraron soportes de esta factura en el archivo del hospital."
    # INDEXANDO, SIN_INDICE, DATOS_INVALIDOS: nunca «no tiene».
    return "Todavía no se puede saber si la factura tiene soportes: " + (
        soportes.get("detalle") or "el buscador de soportes no está listo."
    )


def _razon_del_historial(veces: dict) -> str:
    total = sum(veces.values())
    if not total:
        return ""
    partes = [
        f"{nombre} {n}"
        for nombre, n in (
            ("levantada", veces.get("LEVANTADA", 0)),
            ("aceptada", veces.get("ACEPTADA", 0)),
            ("ratificada", veces.get("RATIFICADA", 0)),
            ("repartida", veces.get("REPARTIDA", 0)),
        )
        if n
    ]
    return (
        f"En {total} mesa(s) anterior(es) con esta EPS, este mismo código salió: "
        + ", ".join(partes)
        + "."
    )


def sugerir(
    cod_glosa: str,
    glosa_inicial: float,
    glosa: Optional[dict],
    soportes: dict,
    historial: Optional[dict] = None,
) -> Sugerencia:
    """La sugerencia de UN renglón. Ver las reglas en el encabezado."""
    cod = (cod_glosa or "").strip().upper()
    sug = (glosa and _desde_el_tramite(glosa, glosa_inicial)) or _desde_el_tipo_de_glosa(
        cod, soportes or {}
    )
    sug.razones.append(_razon_de_soportes(soportes or {}))
    razon = _razon_del_historial(historial or {})
    if razon:
        sug.razones.append(razon)
    return sug


# ─── Toda la mesa, con una consulta por fuente ─────────────────────────────


def _resultado_de(linea: Any) -> str:
    glosado = linea.glosa_inicial or 0.0
    acepta, levanta, ratif = (
        linea.acepta_ips or 0.0,
        linea.levanta_entidad or 0.0,
        linea.ratificado or 0.0,
    )
    if glosado <= 0 or acepta + levanta + ratif <= _TOL:
        return ""
    for nombre, valor in (("LEVANTADA", levanta), ("ACEPTADA", acepta), ("RATIFICADA", ratif)):
        if abs(valor - glosado) <= _TOL:
            return nombre
    return "REPARTIDA"


def _historial(db: Any, mesa: Any, codigos: set[str]) -> dict[str, dict]:
    """Cómo terminó cada código en las mesas CERRADAS con la misma EPS."""
    from sqlalchemy import or_

    from app.models.db import MesaConciliacionRecord, MesaLineaRecord

    if not codigos or not (mesa.nit or mesa.razon_social):
        return {}
    misma_eps = []
    if mesa.nit:
        misma_eps.append(MesaConciliacionRecord.nit == mesa.nit)
    if mesa.razon_social:
        misma_eps.append(MesaConciliacionRecord.razon_social == mesa.razon_social)
    filas = (
        db.query(MesaLineaRecord)
        .join(MesaConciliacionRecord, MesaConciliacionRecord.id == MesaLineaRecord.mesa_id)
        .filter(MesaConciliacionRecord.estado == "CERRADA")
        .filter(MesaConciliacionRecord.id != mesa.id)
        .filter(or_(*misma_eps))
        .filter(MesaLineaRecord.cod_glosa.in_(sorted(codigos)))
        .all()
    )
    salida: dict[str, dict] = {}
    for x in filas:
        resultado = _resultado_de(x)
        if resultado:
            veces = salida.setdefault(x.cod_glosa, {})
            veces[resultado] = veces.get(resultado, 0) + 1
    return salida


def historial_de_la_entidad(
    db: Any, nit: str, razon_social: str, codigos: set[str]
) -> dict[str, dict]:
    """El mismo historial, sin una mesa abierta: lo pide la Radiografía de cartera
    (04-12-2026) para preparar la próxima mesa con cada entidad. La entidad es la de
    las mesas cerradas con ese NIT o con ese nombre."""
    from types import SimpleNamespace

    entidad = SimpleNamespace(
        id=0, nit=(nit or "").strip(), razon_social=(razon_social or "").strip()
    )
    return _historial(db, entidad, codigos)


def _dia_del_escrito(momento: Any) -> str:
    """El día en Bogotá en que se hizo el escrito (AAAA-MM-DD), o vacío."""
    from app.services.inicio_del_mes import dia_bogota

    try:
        dia = dia_bogota(momento)
    except Exception:  # noqa: BLE001 — una fecha rara no tumba la mesa
        dia = None
    return dia.isoformat() if dia else ""


def _glosas_del_tramite(db: Any, lineas: list) -> dict[int, dict]:
    """Las glosas del motor enlazadas, de una sola consulta. Se descarta el
    enlace si la factura de la glosa NO es la del renglón: el enlace viejo
    buscaba por «parecido» y la 51588 podía caer en la 515888."""
    from app.models.db import GlosaRecord

    ids = {x.glosa_id for x in lineas if x.glosa_id}
    if not ids:
        return {}
    return {
        g.id: datos_de_la_glosa(g)
        for g in db.query(GlosaRecord).filter(GlosaRecord.id.in_(sorted(ids))).all()
    }


def datos_de_la_glosa(g: Any) -> dict:
    """Lo que la regla 1 lee de una glosa del motor. Lo usan la mesa y la Radiografía
    de cartera (04-12-2026), para que las dos sugieran con los mismos datos."""
    return {
        "id": g.id,
        "factura": g.factura or "",
        "codigo_glosa": g.codigo_glosa or "",
        "codigo_respuesta": getattr(g, "codigo_respuesta", "") or "",
        "estado": g.estado or "",
        "valor_objetado": g.valor_objetado or 0.0,
        "valor_aceptado": g.valor_aceptado or 0.0,
        "numero_nota_credito": getattr(g, "numero_nota_credito", "") or "",
        # PN-54: de qué día es el escrito de la respuesta. La regla solo
        # necesita saber que existe; el texto no viaja en la sugerencia.
        "escrito_en": _dia_del_escrito(getattr(g, "dictamen_generado_en", None)),
        # Si existe lo dice el texto, no la fecha (04-12-2026): el letrero de
        # «pendiente de análisis» o «requiere soportes» no es un escrito.
        "con_escrito": _hay_escrito(getattr(g, "dictamen", None)),
    }


def _hay_escrito(dictamen: Any) -> bool:
    """El criterio del motor para todo lo que se radica (14-10-2026): vacío o con el
    letrero, la glosa sigue sin respuesta."""
    from app.services.detector_requiere_soportes import sin_dictamen_real

    return not sin_dictamen_real(str(dictamen or ""))


def _sugerir_linea(x: Any, glosas: dict, historial: dict, soportes: dict) -> dict:
    glosa = glosas.get(x.glosa_id) if x.glosa_id else None
    if glosa and armador.clave_factura(glosa["factura"]) != x.factura_clave:
        glosa = None
    # 17-11-2026: el renglón puede estar enlazado por un CONCEPTO de la glosa
    # (`mesa_conciliacion.glosa_del_motor`). Lo aceptado y el estado son de la
    # glosa entera, y con varios conceptos no se sabe a cuál le tocan: la
    # sugerencia «desde el trámite» se sigue dando solo cuando el código es el
    # de la glosa misma, como hasta hoy. En el otro caso el panel muestra el
    # dictamen, y la sugerencia sale del tipo de glosa.
    if glosa and (glosa.get("codigo_glosa") or "") != (x.cod_glosa or ""):
        glosa = None
    return sugerir(
        x.cod_glosa or "",
        x.glosa_inicial or 0.0,
        glosa,
        soportes,
        historial.get(x.cod_glosa or ""),
    ).a_dict()


def sugerencias_de_la_mesa(db: Any, mesa: Any, soportes_por_factura: dict) -> dict[int, dict]:
    """La sugerencia de cada renglón de la mesa: `{linea_id: sugerencia}`.

    Tres consultas para toda la mesa, no tres por renglón: una mesa de 146
    renglones no puede hacer 438 consultas cada vez que se abre.
    """
    from app.services.mesa_conciliacion import lineas_de

    lineas = lineas_de(db, mesa.id)
    glosas = _glosas_del_tramite(db, lineas)
    historial = _historial(db, mesa, {x.cod_glosa for x in lineas if x.cod_glosa})
    return {
        x.id: _sugerir_linea(x, glosas, historial, soportes_por_factura.get(x.factura or "", {}))
        for x in lineas
    }


def sugerencia_de_la_linea(db: Any, mesa: Any, linea: Any, soportes: dict) -> dict:
    """La de un solo renglón, para el panel «Gestionar»."""
    glosas = _glosas_del_tramite(db, [linea])
    historial = _historial(db, mesa, {linea.cod_glosa} if linea.cod_glosa else set())
    return _sugerir_linea(linea, glosas, historial, soportes)
