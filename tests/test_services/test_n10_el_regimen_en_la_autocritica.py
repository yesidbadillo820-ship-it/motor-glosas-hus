"""09-10-2026 (batería 71cab92a, #938): la autocrítica le cambió el régimen a N10-1.

Policía Nacional, régimen propio. El escrito de la primera llamada no llevó
segundo intento («no se pidió»). La autocrítica (calificación menor de 70) lo
reescribió sin el bloque de régimen, sin el valor, sin el CUPS y sin el texto
de las normas, y su guarda solo contaba las citas graves (0 → 0): se quedó la
versión con «PLAN DE BENEFICIOS…», Ley 100, Decreto 780 y Resolución 3100, sin
el Decreto 1795. El freno del final la dejó NO LISTO, cuando ya no había vuelta
atrás.

Lo que se arregla, sin una red nueva sobre el texto:

- Una sola función dice si un escrito le contesta a un régimen propio con el
  plan de las EPS (`_plan_de_las_eps_a_un_regimen_propio`). La usan el freno
  del final, el segundo intento y la guarda de la autocrítica.
- El segundo intento le devuelve a la IA ese defecto (N10-1-B), como se hizo el
  08-10 con la tarifa sin cifra, el hecho clínico y la objeción sin contestar.
- La guarda de la autocrítica se queda con el escrito anterior si la
  reescritura mete el plan de las EPS, quita una norma que el escrito citaba
  («No cambies el fondo legal»), o pierde el valor objetado o el CUPS de la
  glosa (C03: la autocrítica no tiene esos datos y los cambia por frases
  neutras).
- La autocrítica califica con el CUPS verificado (antes le pedía a la IA borrar
  el CUPS real de la glosa: «Posible CUPS inventado: CUPS 883101»).
- La invitación a conciliar y el argumento que «anticipa la réplica» siguen en
  la calificación, pero no se le piden a la IA salvo en la ratificación o la
  extemporánea: la REGLA DURA del prompt prohíbe invitar a conciliar en la
  respuesta inicial, y el segundo punto hacía que la IA inventara objeciones
  que la entidad no hizo («ANTICIPAMOS QUE LA ENTIDAD PODRÍA ARGUMENTAR…»).

Textos de la batería: inventados, sin pacientes.
"""

from __future__ import annotations

import logging

import pytest

GLOSA_N10 = (
    "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - EL ESTUDIO NO ESTA INCLUIDO "
    "EN EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL - CUPS 883101 - RESONANCIA "
    "MAGNETICA DE CEREBRO - Valor objetado: $ 640.000"
)
# b938 N10-3, recortado (calificación menor de 70 aun con el CUPS verificado:
# corre la autocrítica). Contesta con el régimen de la Policía.
PRIMERA = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE COBERTURA, INTERPUESTA POR LA POLICÍA "
    "NACIONAL, RESPECTO DE LA FACTURA HUS9951003000, CON UN VALOR OBJETADO DE $ 640.000. EL "
    "SERVICIO PRESTADO CORRESPONDE A RESONANCIA MAGNÉTICA DE CEREBRO, CUPS 883101. DE "
    "CONFORMIDAD CON EL DECRETO 1795 DE 2000, QUE REGULA EL SUBSISTEMA DE SALUD DE LAS FUERZAS "
    "MILITARES Y DE LA POLICÍA NACIONAL, Y CON EL ACUERDO 002 DE 2001 DEL CONSEJO SUPERIOR DE "
    "SALUD, EL ESTUDIO DE RESONANCIA MAGNÉTICA ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD "
    "DE LA POLICÍA, POR LO QUE NO RESULTA EXCLUIDO DE LA COBERTURA. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)
# b938 N10-1, el escrito final (lo que devolvió la autocrítica), recortado.
REFINADA_N10_1 = (
    "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE APOYOS DIAGNÓSTICOS, INTERPUESTA POR LA "
    "POLICÍA NACIONAL, RESPECTO DEL PROCEDIMIENTO FACTURADO POR VALOR OBJETADO DE $640.000, DADO "
    "QUE EL SERVICIO SE ENCUENTRA INTEGRADO EN EL PLAN DE BENEFICIOS DE SALUD DE LA POLICÍA "
    "NACIONAL Y CUMPLE CON LOS REQUISITOS DE COBERTURA VIGENTES. POR LO TANTO, SE INVITA A LA "
    "ENTIDAD A PARTICIPAR EN UNA MESA DE CONCILIACIÓN. EL FUNDAMENTO LEGAL SE BASA EN LA LEY 100 "
    "DE 1993, ARTÍCULO 48, QUE ESTABLECE EL DERECHO A LA PRESTACIÓN DE SERVICIOS DE SALUD; EN EL "
    "DECRETO 780 DE 2016, ARTÍCULO 5, QUE REGLAMENTA LA COBERTURA DE PROCEDIMIENTOS DE "
    "IMAGENOLOGÍA EN EL RÉGIMEN ESPECIAL; Y EN LA RESOLUCIÓN 3100 DE 2019, ARTÍCULO 12. SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# Cada reescritura cambia UNA sola cosa de PRIMERA.
_REGIMEN_DE_LA_POLICIA = (
    "EL DECRETO 1795 DE 2000, QUE REGULA EL SUBSISTEMA DE SALUD DE LAS FUERZAS MILITARES Y DE LA "
    "POLICÍA NACIONAL, Y CON EL ACUERDO 002 DE 2001 DEL CONSEJO SUPERIOR DE SALUD"
)
assert _REGIMEN_DE_LA_POLICIA in PRIMERA
# (a) Mete el plan de las EPS y conserva todo lo demás.
CON_EL_POS = PRIMERA.replace(
    " SE SOLICITA EL",
    " EL SERVICIO ESTÁ INCLUIDO EN EL PLAN OBLIGATORIO DE SALUD. SE SOLICITA EL",
)
# (b) El contraejemplo de la verificación: conserva «PLAN DE SERVICIOS DE
# SANIDAD», cambia el Decreto 1795 por la Ley 100 y el Decreto 780, y ni la
# guarda de la frase ni el freno del final lo ven (la Ley 100 se excluye a
# propósito, por el art. 168 en urgencias).
CON_OTRAS_NORMAS = PRIMERA.replace(
    _REGIMEN_DE_LA_POLICIA,
    "LA LEY 100 DE 1993, ARTÍCULO 48, Y CON EL DECRETO 780 DE 2016, ARTÍCULO 5",
)
# (c) La frase neutra del encabezado de Groq en lugar de la cifra o del CUPS.
SIN_LA_CIFRA = PRIMERA.replace(
    "CON UN VALOR OBJETADO DE $ 640.000",
    "CON EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE",
)
SIN_EL_CUPS = PRIMERA.replace(
    "RESONANCIA MAGNÉTICA DE CEREBRO, CUPS 883101",
    "RESONANCIA MAGNÉTICA DE CEREBRO SEGÚN EL CÓDIGO DEL PROCEDIMIENTO FACTURADO",
)
# Una reescritura que no toca el fondo: ordena el argumento y conserva todo.
ORDENADA = PRIMERA.replace(
    " DE CONFORMIDAD CON EL DECRETO 1795",
    " EN PRIMER LUGAR, EL ESTUDIO FUE ORDENADO Y REALIZADO. EN SEGUNDO LUGAR, DE CONFORMIDAD "
    "CON EL DECRETO 1795",
)
REGIMEN = "LE CONTESTA A UN RÉGIMEN PROPIO CON EL PLAN DE LAS EPS"
MARCA_AUTOCRITICA = "El dictamen que generaste tiene un score de calidad"


class _Indice:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


def _xml(argumento: str) -> str:
    return f"<paciente>N/A</paciente><argumento>{argumento}</argumento>"


async def _motor(monkeypatch, *, respuestas: list[str], refinada: str | None = None):
    """Las llamadas normales devuelven `respuestas` en orden (la última se repite);
    la de la autocrítica devuelve `refinada`. Devuelve el resultado, todos los
    pedidos y los de la autocrítica."""
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    pedidos: list[str] = []
    a_la_autocritica: list[str] = []
    cola = list(respuestas)

    async def fake(self, system, user, eps="", codigo="", **k):
        pedidos.append(user)
        if MARCA_AUTOCRITICA in user:
            a_la_autocritica.append(user)
            return _xml(refinada if refinada is not None else cola[-1]), "stub"
        if k.get("llamada_corta"):
            return ("PUEDE_RADICAR: SI\nCALIDAD: 80\nRESUMEN: x\nHALLAZGOS:\n", "stub")
        return _xml(cola.pop(0) if len(cola) > 1 else cola[0]), "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    servicio = gs.GlosaService(groq_api_key=None)
    servicio.groq = object()  # como en el PC: hay IA, la autocrítica corre
    data = GlosaInput(
        eps="POLICIA NACIONAL",
        etapa="INICIAL",
        tabla_excel=GLOSA_N10,
        valor_aceptado="0",
        numero_factura="HUS9951001000",
    )
    r = await servicio.analizar(data, contratos_db={})
    return r, pedidos, a_la_autocritica


def _avisos(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if "[AUTO-CRITICA]" in r.getMessage()]


# ── 1. Una sola función para el freno, el reintento y la guarda ───────────
def test_la_funcion_del_regimen_propio_dice_el_regimen_y_la_frase():
    from app.services.glosa_service import _plan_de_las_eps_a_un_regimen_propio

    regimen, frase = _plan_de_las_eps_a_un_regimen_propio("POLICIA NACIONAL", GLOSA_N10, CON_EL_POS)
    assert "POLIC" in regimen.upper()
    assert "PLAN OBLIGATORIO DE SALUD" in frase
    # El escrito con el régimen de la Policía no tiene nada que marcar.
    assert _plan_de_las_eps_a_un_regimen_propio("POLICIA NACIONAL", GLOSA_N10, PRIMERA) == (
        "",
        "",
    )
    # Una EPS del régimen de salud no tiene régimen propio.
    assert _plan_de_las_eps_a_un_regimen_propio("SANITAS", "CO0801", CON_EL_POS) == ("", "")


def test_la_funcion_del_regimen_propio_deja_por_fuera_a_la_arl():
    """En la ARL el contraste «no está en el PBS, pero la ARL cubre todo» es el
    argumento correcto (caso 5, 05-10)."""
    from app.services.glosa_service import _plan_de_las_eps_a_un_regimen_propio

    assert _plan_de_las_eps_a_un_regimen_propio(
        "POSITIVA COMPAÑIA DE SEGUROS ARL", "CO0801 - ACCIDENTE DE TRABAJO", CON_EL_POS
    ) == ("", "")


# ── 2. La guarda de la autocrítica ────────────────────────────────────────
@pytest.mark.asyncio
async def test_la_autocritica_no_le_cambia_el_regimen_al_escrito(monkeypatch, caplog):
    """El caso de la batería: la reescritura de N10-1."""
    caplog.set_level(logging.WARNING, logger="motor_glosas")
    r, _, a_la_autocritica = await _motor(
        monkeypatch, respuestas=[PRIMERA], refinada=REFINADA_N10_1
    )
    assert a_la_autocritica  # la autocrítica corrió
    dictamen = (r.dictamen or "").upper()
    assert REGIMEN not in dictamen
    assert "DECRETO 1795 DE 2000" in dictamen  # se quedó el escrito anterior
    assert "DECRETO 780 DE 2016" not in dictamen
    assert any("se queda el escrito anterior" in a for a in _avisos(caplog))


@pytest.mark.asyncio
async def test_la_autocritica_no_mete_el_plan_de_las_eps(monkeypatch, caplog):
    caplog.set_level(logging.WARNING, logger="motor_glosas")
    r, _, a_la_autocritica = await _motor(monkeypatch, respuestas=[PRIMERA], refinada=CON_EL_POS)
    assert a_la_autocritica
    dictamen = (r.dictamen or "").upper()
    assert "PLAN OBLIGATORIO DE SALUD" not in dictamen
    assert REGIMEN not in dictamen
    avisos = _avisos(caplog)
    assert any("metió el plan de las EPS a un régimen propio" in a for a in avisos), avisos


@pytest.mark.asyncio
async def test_la_autocritica_no_cambia_las_normas_que_el_escrito_citaba(monkeypatch, caplog):
    """El contraejemplo de la verificación: la Ley 100 y el Decreto 780 en lugar
    del Decreto 1795 pasaban la guarda de la frase y el freno del final."""
    caplog.set_level(logging.WARNING, logger="motor_glosas")
    r, _, a_la_autocritica = await _motor(
        monkeypatch, respuestas=[PRIMERA], refinada=CON_OTRAS_NORMAS
    )
    assert a_la_autocritica
    dictamen = (r.dictamen or "").upper()
    assert "DECRETO 1795 DE 2000" in dictamen
    assert "DECRETO 780 DE 2016" not in dictamen
    avisos = _avisos(caplog)
    assert any("quitó normas que el escrito citaba" in a and "1795" in a for a in avisos), avisos


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "refinada, lo_que_se_va, aviso",
    [
        (SIN_LA_CIFRA, "VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE", "quitó la cifra"),
        (SIN_EL_CUPS, "SEGÚN EL CÓDIGO DEL PROCEDIMIENTO FACTURADO", "quitó el CUPS 883101"),
    ],
    ids=["sin_la_cifra", "sin_el_cups"],
)
async def test_la_autocritica_no_borra_la_cifra_ni_el_cups(
    monkeypatch, caplog, refinada, lo_que_se_va, aviso
):
    """C03: la autocrítica no recibe el valor ni el CUPS, y los cambiaba por la
    frase neutra del encabezado de Groq."""
    caplog.set_level(logging.WARNING, logger="motor_glosas")
    r, _, a_la_autocritica = await _motor(monkeypatch, respuestas=[PRIMERA], refinada=refinada)
    assert a_la_autocritica
    assert lo_que_se_va not in (r.dictamen or "").upper()
    avisos = _avisos(caplog)
    assert any(aviso in a for a in avisos), avisos


@pytest.mark.asyncio
async def test_si_la_autocritica_no_toca_el_fondo_se_queda_la_nueva(monkeypatch, caplog):
    caplog.set_level(logging.WARNING, logger="motor_glosas")
    r, _, a_la_autocritica = await _motor(monkeypatch, respuestas=[PRIMERA], refinada=ORDENADA)
    assert a_la_autocritica
    assert "EN PRIMER LUGAR, EL ESTUDIO FUE ORDENADO Y REALIZADO" in (r.dictamen or "").upper()
    assert not any("se queda el escrito anterior" in a for a in _avisos(caplog))


# ── 3. Lo que la autocrítica le pide a la IA ──────────────────────────────
@pytest.mark.asyncio
async def test_la_autocritica_no_le_pide_borrar_el_cups_de_la_glosa(monkeypatch):
    """N10-1-D: se calificaba sin el CUPS verificado, y el CUPS real salía como
    «Posible CUPS inventado»."""
    _, _, a_la_autocritica = await _motor(monkeypatch, respuestas=[PRIMERA], refinada=PRIMERA)
    (pedido,) = a_la_autocritica
    assert "CUPS inventado" not in pedido
    assert "883101" not in pedido.split("Dictamen actual:")[0]


@pytest.mark.asyncio
async def test_la_autocritica_no_le_pide_conciliar_en_una_glosa_inicial(monkeypatch):
    """La REGLA DURA del prompt prohíbe invitar a conciliar; el validador lo
    pedía. Y «anticipa la réplica» hacía que la IA inventara objeciones."""
    _, _, a_la_autocritica = await _motor(monkeypatch, respuestas=[PRIMERA], refinada=PRIMERA)
    (pedido,) = a_la_autocritica
    problemas = pedido.split("Dictamen actual:")[0]
    assert "conciliación" not in problemas.lower()
    assert "réplica" not in problemas.lower()
    # Lo demás sí se le pide.
    assert "Al menos 3 normas" in problemas


def test_la_conciliacion_sigue_en_la_calificacion_y_se_pide_en_la_ratificacion():
    from app.services.glosa_service import _fallas_que_se_le_piden_a_la_autocritica
    from app.services.validador_dictamen import evaluar_dictamen

    r = evaluar_dictamen(argumento_html=PRIMERA, codigo_glosa="CO0801", cups_esperado="883101")
    fallas = [c for c in r["checks"] if not c["aprobado"]]
    assert {"conciliacion", "anti_rebatimiento"} <= {c["id"] for c in fallas}  # cuentan
    inicial = _fallas_que_se_le_piden_a_la_autocritica(
        fallas, es_ratificacion=False, es_extemporanea=False
    )
    assert {c["id"] for c in inicial}.isdisjoint({"conciliacion", "anti_rebatimiento"})
    assert "normas" in {c["id"] for c in inicial}
    for ratificacion, extemporanea in ((True, False), (False, True)):
        assert (
            _fallas_que_se_le_piden_a_la_autocritica(
                fallas, es_ratificacion=ratificacion, es_extemporanea=extemporanea
            )
            == fallas
        )


# ── 4. El segundo intento (N10-1-B) ───────────────────────────────────────
@pytest.mark.asyncio
async def test_el_segundo_intento_le_pide_a_la_ia_el_regimen_propio(monkeypatch):
    """Si ya la primera respuesta contesta con el plan de las EPS, el reintento
    se lo devuelve a la IA (antes el freno lo marcaba al final y nadie lo pedía)."""
    r, pedidos, _ = await _motor(monkeypatch, respuestas=[CON_EL_POS, PRIMERA], refinada=PRIMERA)
    reintentos = [
        p for p in pedidos if "régimen propio" in p.lower() and MARCA_AUTOCRITICA not in p
    ]
    assert reintentos, "el segundo intento no le pidió a la IA quitar el plan de las EPS"
    assert "bloque RÉGIMEN ESPECIAL" in reintentos[0]
    assert REGIMEN not in (r.dictamen or "").upper()


# ── 5. La batería dice por qué se descartó la reescritura ─────────────────
def test_la_bateria_reconoce_los_descartes_nuevos_de_la_autocritica():
    import inspect
    import re
    import sys
    from pathlib import Path

    import app.services.glosa_service as gs

    herramientas = str(Path(__file__).resolve().parents[2] / "tools")
    if herramientas not in sys.path:
        sys.path.insert(0, herramientas)
    import probar_ia

    fuente = re.sub(r'"\s*\n\s*f?"', "", inspect.getsource(gs))
    assert "[AUTO-CRITICA] el refinamiento quitó" in fuente
    assert "[AUTO-CRITICA] el refinamiento quitó" in probar_ia.AVISOS_DEL_REINTENTO
