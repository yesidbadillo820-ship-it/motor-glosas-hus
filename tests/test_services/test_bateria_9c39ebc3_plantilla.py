"""Lo que mostró la batería 9c39ebc3 (13-10-2026): la plantilla copiada sin el producto.

QUÉ PASÓ. N01-3, N02-2 y N02-3 salieron NO LISTO, «Responde a otra cosa». La IA
copió la plantilla CO-G01 del banco HUS al pie de la letra («…EL ÍTEM FACTURADO
CORRESPONDE A UN SERVICIO INCLUIDO EN EL PLAN DE BENEFICIOS…») y nunca nombró lo
que la entidad objetaba: la CÁNULA NASAL PARA OXÍGENO NEONATAL (N01) y la DEXTROSA
(N02). El freno, con razón, no lo dio por contestado.

POR QUÉ. El prompt le daba órdenes que chocaban:
- «② COPIA TODO EL CUERPO LEGAL VERBATIM»;
- «ÚNICA PERSONALIZACIÓN… si la plantilla deja huecos», y la CO-G01 no tiene;
- «TERMINA EXACTAMENTE DONDE TERMINA LA PLANTILLA», con una «única excepción»
  que no decía cómo escribir el párrafo ni qué nombrar en él;
- el encabezado de Groq: «PROHIBIDO copia-pega… redactarse desde cero» y un molde
  de 4 párrafos, que la IA lee antes que todo lo demás;
- el analizador del motivo, al final: «Tu párrafo 2 DEBE contestar…», en una
  plantilla de un solo párrafo.
Y el segundo intento solo decía «Contesta esa objeción», debajo del mismo bloque
que manda copiar la plantilla. La IA volvió a copiarla igual (BA-21: además,
como la plantilla nunca trae el código ni el valor de la glosa, el segundo
intento se pide siempre y no sirve).

LO QUE SE ESPERA AHORA (datos del prompt, sin redes nuevas):
- Con la observación de la entidad, la regla ⑤ del bloque de la plantilla pide
  UN párrafo corto justo antes del cierre que empieza «FRENTE A LA GLOSA
  <código> POR <valor objetado>, …» y nombra lo objetado; si es el producto del
  renglón, con su nombre. La plantilla no se cambia.
- El bloque de la observación le dice a la IA cuál es el producto.
- El segundo intento pide esa misma forma.
- El encabezado de Groq cede ante la plantilla del banco.
- El analizador no habla de un «párrafo 2» cuando hay plantilla con ese párrafo.

Los escritos N01-3 y N02-2 son los de la batería, tal cual. Los textos de glosa
son los de la batería (casos inventados, sin pacientes).
"""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
CASOS: dict[str, dict] = {
    c["id"]: c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_2.json").read_text(encoding="utf-8"))[
        "casos"
    ]
}
CO_G01 = next(
    p["argumento"]
    for p in json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))[
        "plantillas"
    ]
    if p["codigo_glosa"] == "CO-G01"
)
CIERRE = "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."

# Los escritos de la batería 9c39ebc3: la CO-G01 copiada, con el pagador.
N01_3 = CO_G01.replace("LA ENTIDAD PAGADORA", "FAMISANAR EPS")
N02_2 = CO_G01.replace("LA ENTIDAD PAGADORA", "NUEVA EPS")
# El párrafo de la regla ⑤, como lo armó el diagnóstico (N01-hip y N02-hip).
PARRAFO = {
    "N01": (
        "FRENTE A LA GLOSA CO0601 POR $ 5.900, LA CÁNULA NASAL PARA OXÍGENO NEONATAL FACTURADA "
        "ES UN DISPOSITIVO MÉDICO DEL PLAN DE BENEFICIOS, Y LA ENTIDAD NO SEÑALA LA EXCLUSIÓN "
        "EXPRESA QUE LA DEJARÍA POR FUERA."
    ),
    "N02": (
        "FRENTE A LA GLOSA CO0701 POR $ 5.100, LA DEXTROSA AL 10% FACTURADA ES UN MEDICAMENTO "
        "DEL PLAN DE BENEFICIOS, Y LA ENTIDAD NO SEÑALA LA EXCLUSIÓN EXPRESA QUE LA DEJARÍA POR "
        "FUERA."
    ),
}
REAL = {"N01": N01_3, "N02": N02_2}
PRODUCTO = {
    "N01": "CANULA NASAL PARA OXIGENO NEONATAL",
    "N02": "DEXTROSA A.D. AL 10% BOLSA X 500ML",
}
FORMA = "«FRENTE A LA GLOSA <código de la glosa> POR <valor objetado>, …»"


def _con_parrafo(caso: str) -> str:
    return REAL[caso].replace(CIERRE, PARRAFO[caso] + " " + CIERRE)


def _xml(escrito: str) -> str:
    return (
        "<paciente>N/A</paciente><servicio>N/A</servicio><contrato>N/A</contrato>"
        "<tarifa>N/A</tarifa><normas_clave>Ley 1751 de 2015</normas_clave>"
        f"<accion>DEFENDER_TOTAL</accion><argumento>{escrito}</argumento>"
    )


class _SinSoportes:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _motor(monkeypatch, Sesion, caso: str, respuestas: list[str]):
    """El motor completo con el banco real, como lo corrió la batería; la IA, falsa.

    Devuelve (resultado, [(system, user)]). Las mismas condiciones del arnés del
    diagnóstico (`volcar.py`): sin soportes a la vista y sin RIPS.
    """
    import app.database as database
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(database, "SessionLocal", Sesion)
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinSoportes())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    recibido: list[tuple[str, str]] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        recibido.append((system, user))
        return _xml(respuestas[min(len(recibido) - 1, len(respuestas) - 1)]), "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    x = CASOS[caso]
    data = GlosaInput(
        eps=x["eps"],
        etapa=x.get("etapa", "INICIAL"),
        tabla_excel=x["glosa"],
        valor_aceptado="0",
        numero_factura="HUS0000999901",
        fecha_radicacion=x.get("fecha_radicacion"),
        tono="conciliador",
        modo_respuesta="defender",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, recibido


def _regla_5(user: str) -> str:
    """El texto de la regla ⑤ dentro del bloque de la plantilla (vacío si no está)."""
    m = re.search(r"  ⑤ .*?(?=\n\nÚNICA PERSONALIZACIÓN)", user, re.DOTALL)
    return m.group(0) if m else ""


# ── 1. El prompt de N01 y N02 pide el párrafo y nombra el producto ──────────


@pytest.mark.parametrize("caso", ["N01", "N02"])
def test_el_prompt_pide_el_parrafo_frente_a_la_glosa(monkeypatch, banco_hus, caso):
    _r, recibido = _motor(monkeypatch, banco_hus, caso, [_con_parrafo(caso)])
    system, user = recibido[0]
    regla = _regla_5(user)
    assert regla, "el bloque de la plantilla no trae la regla ⑤"
    assert FORMA in regla
    assert "justo ANTES del cierre" in regla
    # La advertencia de la regla ④, repetida: «CÓDIGO» delante del código de la
    # glosa lo borra el motor.
    assert "No escribas «CÓDIGO» delante del código de la glosa" in regla
    # Con las palabras del producto, no con una descripción genérica.
    assert f"«{PRODUCTO[caso]}»" in regla
    # Y está en la lista de lo único que se puede agregar.
    personalizacion = user.split("ÚNICA PERSONALIZACIÓN PERMITIDA", 1)[1].split("--- PLANTILLA")[0]
    assert "«FRENTE A LA GLOSA…» de la regla ⑤" in personalizacion
    # El cierre de la plantilla ya no habla de una «única excepción» vaga.
    assert "Lo único que va antes del cierre es el párrafo «FRENTE A LA GLOSA…»" in user
    # La plantilla se manda tal cual (no se le abre un hueco).
    assert CO_G01 in user


@pytest.mark.parametrize("caso", ["N01", "N02"])
def test_el_bloque_de_la_observacion_dice_cual_es_el_producto(monkeypatch, banco_hus, caso):
    _r, recibido = _motor(monkeypatch, banco_hus, caso, [_con_parrafo(caso)])
    system, _user = recibido[0]
    bloque = system.split("LO QUE LA ENTIDAD OBJETA EN ESTE SERVICIO", 1)[1]
    assert f"LO QUE OBJETA ES EL PRODUCTO DE ESTE RENGLÓN: «{PRODUCTO[caso]}»" in bloque
    assert FORMA.replace("<código de la glosa>", "<código>") in bloque


@pytest.mark.parametrize("caso", ["N01", "N02"])
def test_el_analizador_no_pide_un_parrafo_2_que_la_plantilla_no_tiene(monkeypatch, banco_hus, caso):
    _r, recibido = _motor(monkeypatch, banco_hus, caso, [_con_parrafo(caso)])
    _system, user = recibido[0]
    final = user.split("LO QUE LA EPS OBJETA (texto literal de la glosa)", 1)[1]
    assert "Tu párrafo 2" not in final
    assert "el párrafo corto «FRENTE A LA GLOSA…» justo antes del cierre" in final


# ── 2. Los escritos reales siguen NO LISTO, y el segundo intento pide la forma ──


@pytest.mark.parametrize("caso", ["N01", "N02"])
def test_el_escrito_real_sigue_no_listo(monkeypatch, banco_hus, caso):
    r, recibido = _motor(monkeypatch, banco_hus, caso, [REAL[caso]])
    assert r.bloqueado_para_radicar
    assert any("Responde a otra cosa" in m for m in (r.motivos_bloqueo or []))
    assert len(recibido) == 2


@pytest.mark.parametrize("caso", ["N01", "N02"])
def test_el_segundo_intento_dice_donde_y_como_nombrarlo(monkeypatch, banco_hus, caso):
    _r, recibido = _motor(monkeypatch, banco_hus, caso, [REAL[caso]])
    pedido = recibido[1][1].split("TU RESPUESTA ANTERIOR TUVO DEFECTOS CRÍTICOS", 1)[1]
    assert "Contesta esa objeción: nómbrala" not in pedido
    assert "Justo ANTES del cierre («SE SOLICITA EL LEVANTAMIENTO…»)" in pedido
    assert "«FRENTE A LA GLOSA <código> POR <valor objetado>, …»" in pedido
    assert "No escribas «CÓDIGO» delante del código de la glosa" in pedido
    assert "sin cambiarla" in pedido


# ── 3. El escrito con el párrafo queda LISTO en una sola llamada ────────────


@pytest.mark.parametrize("caso", ["N01", "N02"])
def test_el_escrito_con_el_parrafo_queda_listo_en_una_llamada(monkeypatch, banco_hus, caso):
    r, recibido = _motor(monkeypatch, banco_hus, caso, [_con_parrafo(caso)])
    assert len(recibido) == 1
    assert not r.bloqueado_para_radicar, r.motivos_bloqueo
    # El párrafo llega entero al papel, justo antes del cierre.
    assert PARRAFO[caso] + " " + CIERRE in r.dictamen


# ── 4. Controles: lo que no tiene la observación sigue como estaba ─────────


def test_sin_la_observacion_no_va_la_regla_5(monkeypatch, banco_hus):
    """N03 (CO0801): la glosa no trae observación de la entidad. La regla ⑤ no
    va, y el analizador sigue con su texto: agregar el párrafo en toda plantilla
    es decisión del auditor (BA-21, pendiente)."""
    texto_n03 = (
        "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRUEBA. SE SOLICITA EL LEVANTAMIENTO DE LA "
        "GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
    )
    _r, recibido = _motor(monkeypatch, banco_hus, "N03", [texto_n03])
    _system, user = recibido[0]
    assert "PLANTILLA BASE #1 (fuente: BANCO_HUS)" in user
    assert not _regla_5(user)
    assert "Tu párrafo 2 DEBE contestar ESA afirmación" in user


def test_la_regla_5_no_entra_en_cl_ni_sin_plantilla():
    from app.services.few_shot_gold import bloque_few_shot_para_prompt
    from app.services.lo_que_pide_la_entidad import lo_que_echa_de_menos

    objecion = lo_que_echa_de_menos(CASOS["N01"]["glosa"])
    banco = [{"argumento": CO_G01, "fuente": "BANCO_HUS"}]
    # CL: el párrafo es el de la regla ④, no uno más.
    cl = bloque_few_shot_para_prompt(banco, codigo="CL0101", objecion=objecion)
    assert "④" in cl and "⑤" not in cl
    # Sin la observación, el bloque queda como estaba.
    sin = bloque_few_shot_para_prompt(banco, codigo="CO0601")
    assert "⑤" not in sin
    assert "Única excepción: si más arriba viene «LO QUE LA ENTIDAD OBJETA EN" in sin
    # Con ejemplos ganadores (no del banco) no hay plantilla que copiar.
    gold = bloque_few_shot_para_prompt(
        [{"argumento": "TEXTO GANADOR", "fuente": "GOLD"}], codigo="CO0601", objecion=objecion
    )
    assert "FRENTE A LA GLOSA" not in gold


def test_sin_soportes_el_parrafo_no_dice_que_algo_esta_en_el_expediente():
    from app.services.few_shot_gold import bloque_few_shot_para_prompt
    from app.services.lo_que_pide_la_entidad import lo_que_echa_de_menos

    objecion = lo_que_echa_de_menos(CASOS["N01"]["glosa"])
    banco = [{"argumento": CO_G01, "fuente": "BANCO_HUS"}]
    con = _regla_5(bloque_few_shot_para_prompt(banco, "CO0601", True, objecion=objecion) + "\n\n")
    assert "no tiene soportes a la vista" in con
    normal = bloque_few_shot_para_prompt(banco, "CO0601", False, objecion=objecion)
    assert "no tiene soportes a la vista" not in normal


def test_una_observacion_que_no_es_el_producto_no_se_marca_como_producto():
    """La de la policlioxanona (GL-4661, el texto de `test_la_observacion_de_la_entidad`)
    alega que va dentro de los materiales de la sutura: lo objetado no es el
    producto, y no lleva la línea del producto."""
    from app.services.lo_que_pide_la_entidad import instruccion_para_la_ia, lo_que_echa_de_menos

    glosa = (
        "AU0602 - Los dispositivos médicos que vienen relacionados o justificados en los "
        "soportes de la factura de venta en salud no corresponden a los autorizados, sin la "
        "debida justificación - CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE "
        "PS-1 REF PDP683G - Valor objetado: $ 85.000 - POLICLIOXANONA INCLUIDA DENTRO DE "
        "LOS MATERIALES DEL PROCEDIMIENTO LA SUTURA"
    )
    reclamo = lo_que_echa_de_menos(glosa)
    assert reclamo.get("origen") == "observacion"
    assert "SUTURA" in reclamo["claves"]
    assert not reclamo.get("producto")
    assert "PRODUCTO DE ESTE RENGLÓN" not in instruccion_para_la_ia(reclamo)


@pytest.mark.parametrize("caso", ["N01", "N02"])
def test_el_freno_y_la_instruccion_piden_lo_mismo(caso):
    """La instrucción nombra el producto; un escrito que lo nombra pasa el freno."""
    from app.services.lo_que_pide_la_entidad import el_escrito_contesta, lo_que_echa_de_menos

    reclamo = lo_que_echa_de_menos(CASOS[caso]["glosa"])
    assert reclamo["producto"] == PRODUCTO[caso]
    assert el_escrito_contesta(f"FRENTE A LA GLOSA, {reclamo['producto']}.", reclamo)
    assert not el_escrito_contesta(REAL[caso], reclamo)


# ── 5. El analizador del motivo ───────────────────────────────────────────


@pytest.mark.parametrize(
    "glosa",
    [
        CASOS["N03"]["glosa"],  # «LO QUE LA EPS OBJETA (texto literal de la glosa)»
        CASOS["N06"]["glosa"],  # «PUNTOS DE LA EPS A REFUTAR»
    ],
    ids=["N03", "N06"],
)
def test_el_analizador_con_el_parrafo_de_la_plantilla(glosa):
    from app.services.analizador_motivo_eps import construir_bloque_motivo_eps

    normal = construir_bloque_motivo_eps(glosa)
    assert "Tu párrafo 2" in normal  # control: sin plantilla, como antes
    con = construir_bloque_motivo_eps(glosa, parrafo_frente=True)
    assert con
    assert "Tu párrafo 2" not in con
    assert "el párrafo corto «FRENTE A LA GLOSA…» justo antes del cierre" in con
    assert "EN PRIMER LUGAR / EN SEGUNDO LUGAR" not in con


# ── 6. El encabezado de Groq ──────────────────────────────────────────────


class _Completions:
    def __init__(self):
        self.mensajes: list[list[dict]] = []

    async def create(self, **kwargs):
        self.mensajes.append(kwargs["messages"])

        class _Msg:
            content = "<argumento>OK</argumento>"

        class _Choice:
            message = _Msg()
            finish_reason = "stop"

        class _Resp:
            choices = [_Choice()]

        return _Resp()


def test_el_encabezado_de_groq_cede_ante_la_plantilla_y_respeta_el_aviso(monkeypatch):
    from app.services.anexos_soportes import TITULO_SIN_SOPORTES
    from app.services.glosa_service import GlosaService

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    svc = GlosaService(groq_api_key="gsk_prueba", anthropic_api_key=None, primary_ai="groq")
    comp = _Completions()
    svc.groq = type("G", (), {"chat": type("C", (), {"completions": comp})()})()
    asyncio.run(svc._llamar_groq_con_retry("SYSTEM DEL CASO", "USER"))
    system = comp.mensajes[0][0]["content"]
    assert system.endswith("SYSTEM DEL CASO")
    assert "PLANTILLA(S) JURÍDICA(S) BASE — BANCO HUS" in system
    assert "la plantilla manda sobre este punto y sobre el molde del punto 5" in system
    assert TITULO_SIN_SOPORTES in system
    assert "no autoriza a decir que un documento esta, reposa o consta en el expediente" in system
    # Lo que ya cedía, sigue. 13-10-2026 (revisión en contra, R1-16): con el
    # rótulo entero de la regla del cobro doble o de las cantidades, porque
    # «REGLA DE ESTE CASO» a secas es también el del aviso sin soportes.
    assert (
        "Si el caso trae la 'REGLA DE ESTE CASO, POR ENCIMA DEL MOLDE DE REFUTACIÓN' "
        "(cobro doble o diferencia de cantidades), esa manda sobre este molde." in system
    )
