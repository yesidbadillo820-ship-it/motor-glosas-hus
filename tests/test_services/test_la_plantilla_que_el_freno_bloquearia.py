"""09-10-2026 — No se sirve la plantilla TA que el freno de la tarifa bloquearía.

Batería 20261009_b2: de los 6 NO LISTO reales, 5 eran de tarifa (N16, N17 y
N25 ×3), y los 5 escritos copiaban al pie de la letra la plantilla TA-G02 del
banco HUS: «EL VALOR LIQUIDADO COINCIDE CON LA TARIFA SOAT PLENO», sin una sola
cifra. El freno de la tarifa sin cifras la bloqueaba. El segundo intento le
pedía a la IA quitar la afirmación y el prompt le ordenaba copiar la plantilla
tal cual: ganaba la plantilla.

Decisión de Yesid («No servir esa plantilla»): la misma regla del 30-09 —no se
sirve la plantilla que el propio freno bloquearía—, con el freno de la tarifa,
y solo cuando el motor no tiene una cuenta que pegarle al escrito. El texto del
banco no se toca. Las glosas son de la batería: casos inventados.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
_BANCO = {
    p["codigo_glosa"]: p["argumento"]
    for p in json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))[
        "plantillas"
    ]
}
# N16 de la batería: NUEVA EPS, cuyo contrato venció el 31-03-2026. 30-11-2026: la malla
# del 18-11-2026 lo prorrogó hasta 2027; el pagador con el contrato terminado el
# 15-09-2026 es SUMIMEDICAL (FPS23-050, terminó el 31-07-2026).
N16 = (
    "TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR PACTADO - SE FACTURAN $ 57.300, "
    "SE RECONOCEN $ 45.000 Y SE OBJETAN $ 12.300 - CUPS 890202 - CONSULTA DE PRIMERA VEZ POR "
    "ESPECIALISTA - Valor objetado: $ 12.300"
)


def _servidas(Sesion, *, con_cuenta: bool, eps: str = "SUMIMEDICAL", glosa: str = N16) -> list[str]:
    from datetime import date

    from app.services.few_shot_gold import obtener_ejemplos_gold

    db = Sesion()
    try:
        ejemplos = obtener_ejemplos_gold(
            db,
            eps,
            "TA0201",
            texto_glosa=glosa,
            fecha_hecho=date(2026, 9, 15),
            max_ejemplos=20,
            el_motor_pone_la_cuenta=con_cuenta,
        )
    finally:
        db.close()
    return [e["argumento"][:80] for e in ejemplos]


# 09-10-2026 (batería 71cab92a): la lista es FIJA a propósito. Antes la prueba
# de abajo comparaba lo que sirve el selector con lo que bloquea el freno, y como
# el selector le pregunta a ese mismo freno, nunca podía encontrar un hueco de
# vocabulario: la TA-G06 se servía sin una cifra (N22-2) y la prueba seguía
# verde. Una plantilla que entre o salga de esta lista tiene que verse aquí.
# La TA-G03 y la TA-G07 también dicen «CORRESPONDE EXACTAMENTE AL…» sin cifras,
# pero no nombran la TARIFA cerca del verbo: quedan por fuera hasta que Yesid
# marque en el banco cuáles afirman conformidad tarifaria.
_LAS_QUE_EL_FRENO_BLOQUEA = ("TA-G01", "TA-G02", "TA-G06", "TA-G09", "TA-G10", "TA-G11")
_LAS_QUE_EL_FRENO_DEJA = ("TA-G03", "TA-G04", "TA-G05", "TA-G07", "TA-G08")


@pytest.mark.parametrize("codigo", _LAS_QUE_EL_FRENO_BLOQUEA)
def test_el_freno_bloquea_esas_plantillas_tal_como_estan(codigo):
    """La razón de la regla, comprobada sobre el texto del banco."""
    from app.services.glosa_service import _glosa_de_tarifa_sin_una_cifra

    assert _glosa_de_tarifa_sin_una_cifra(_BANCO[codigo], "TA0201")


def test_sin_la_cuenta_del_motor_no_se_sirve_la_ta_g02(banco_hus):
    servidas = _servidas(banco_hus, con_cuenta=False)
    assert _BANCO["TA-G02"][:80] not in servidas
    # 13-10-2026 (batería 9c39ebc3, BB-1): a N16, una consulta, ya no le queda
    # ninguna. Las que quedaban eran la TA-G03 (osteosíntesis), la G04
    # (medicamentos), la G05 (SOAT y neurocirugía) y la G07 (paquete), y los
    # escritos las copiaban. Lo que se mide aquí es que el freno no bloquee las
    # demás: en una glosa del paquete, la TA-G07 sigue.
    paquete = _servidas(
        banco_hus, con_cuenta=False, glosa=N16.replace("VALOR PACTADO", "VALOR DEL PAQUETE PACTADO")
    )
    assert _BANCO["TA-G07"][:80] in paquete, "las plantillas que el freno no bloquea siguen"


def test_con_la_cuenta_del_motor_si_se_sirve(banco_hus):
    """El párrafo del motor le pone la cifra al escrito: la plantilla ya no queda bloqueada."""
    assert _BANCO["TA-G02"][:80] in _servidas(banco_hus, con_cuenta=True)


@pytest.mark.parametrize("codigo", _LAS_QUE_EL_FRENO_DEJA)
def test_el_freno_no_bloquea_las_demas(codigo):
    from app.services.glosa_service import _glosa_de_tarifa_sin_una_cifra

    assert not _glosa_de_tarifa_sin_una_cifra(_BANCO[codigo], "TA0201")


def test_las_listas_cubren_todo_el_grupo_ta():
    """Una plantilla TA nueva en el banco tiene que quedar en una de las dos."""
    assert sorted(_LAS_QUE_EL_FRENO_BLOQUEA + _LAS_QUE_EL_FRENO_DEJA) == sorted(
        c for c in _BANCO if c.startswith("TA-")
    )


def test_sin_la_cuenta_del_motor_no_se_sirve_ninguna_de_la_lista(banco_hus):
    """Con una entidad sin contrato en la malla, para que ningún otro filtro las
    aparte: con la cuenta del motor se sirven todas; sin ella, ninguna."""
    from app.services.few_shot_gold import la_plantilla_aplica_a_la_glosa

    sin_cuenta = _servidas(banco_hus, con_cuenta=False, eps="OTRA / SIN DEFINIR")
    con_cuenta = _servidas(banco_hus, con_cuenta=True, eps="OTRA / SIN DEFINIR")
    assert [c for c in _LAS_QUE_EL_FRENO_BLOQUEA if _BANCO[c][:80] in sin_cuenta] == []
    # 13-10-2026 (batería 9c39ebc3, BB-1): «todas» son las que contestan lo que
    # objeta N16. La TA-G06 (vigencia), la G09 (estancia), la G10 (derechos de
    # sala) y la G11 (sin acuerdo) contestan otra cosa y ya no van, con cuenta o
    # sin ella; la TA-G01 y la TA-G02 son genéricas y siguen.
    para_n16 = [
        c for c in _LAS_QUE_EL_FRENO_BLOQUEA if la_plantilla_aplica_a_la_glosa(c, "TA0201", N16)
    ]
    assert para_n16 == ["TA-G01", "TA-G02"]
    assert [c for c in para_n16 if _BANCO[c][:80] not in con_cuenta] == []


class _Indice:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "parrafo, esperado",
    [
        ("", False),
        ("LA TARIFA CONSTA EN EL ANEXO: $ 109.000. EL VALOR FACTURADO, $ 57.300.", True),
    ],
)
async def test_el_motor_le_dice_al_selector_si_tiene_la_cuenta(monkeypatch, parrafo, esperado):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "_parrafo_de_tarifa_del_motor", lambda *a, **k: (parrafo, None))
    pedidos: list[dict] = []

    def selector(*a, **k):
        pedidos.append(k)
        return []

    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", selector)

    async def fake(self, system, user, eps="", codigo="", **k):
        return (
            "<argumento>ESE HUS NO ACEPTA LA GLOSA TA0201 POR $ 12.300. LA ENTIDAD NO EXHIBE LA "
            "LIQUIDACIÓN CON QUE CALCULA SU OBJECIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA "
            "GLOSA.</argumento>",
            "stub",
        )

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="NUEVA EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=N16,
        valor_aceptado="0",
        numero_factura="HUS9951601000",
    )
    # Con el contrato en la base, como en la batería: sin él, una glosa de tarifa
    # se contesta con texto fijo y no pasa por la IA ni por las plantillas.
    await gs.GlosaService(groq_api_key=None).analizar(
        data, contratos_db={"NUEVA EPS": "CONTRATO 02-01-06-00077-2017"}
    )
    assert pedidos and pedidos[0].get("el_motor_pone_la_cuenta") is esperado
