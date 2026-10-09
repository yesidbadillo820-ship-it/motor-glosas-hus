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
# N16 de la batería: NUEVA EPS, cuyo contrato venció el 31-03-2026.
N16 = (
    "TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR PACTADO - SE FACTURAN $ 57.300, "
    "SE RECONOCEN $ 45.000 Y SE OBJETAN $ 12.300 - CUPS 890202 - CONSULTA DE PRIMERA VEZ POR "
    "ESPECIALISTA - Valor objetado: $ 12.300"
)


def _servidas(Sesion, *, con_cuenta: bool, eps: str = "NUEVA EPS") -> list[str]:
    from datetime import date

    from app.services.few_shot_gold import obtener_ejemplos_gold

    db = Sesion()
    try:
        ejemplos = obtener_ejemplos_gold(
            db,
            eps,
            "TA0201",
            texto_glosa=N16,
            fecha_hecho=date(2026, 9, 15),
            max_ejemplos=20,
            el_motor_pone_la_cuenta=con_cuenta,
        )
    finally:
        db.close()
    return [e["argumento"][:80] for e in ejemplos]


@pytest.mark.parametrize("codigo", ["TA-G02", "TA-G09", "TA-G10", "TA-G11"])
def test_el_freno_bloquea_esas_cuatro_plantillas_tal_como_estan(codigo):
    """La razón de la regla, comprobada sobre el texto del banco."""
    from app.services.glosa_service import _glosa_de_tarifa_sin_una_cifra

    assert _glosa_de_tarifa_sin_una_cifra(_BANCO[codigo], "TA0201")


def test_sin_la_cuenta_del_motor_no_se_sirve_la_ta_g02(banco_hus):
    servidas = _servidas(banco_hus, con_cuenta=False)
    assert _BANCO["TA-G02"][:80] not in servidas
    assert servidas, "las plantillas que el freno no bloquea siguen"


def test_con_la_cuenta_del_motor_si_se_sirve(banco_hus):
    """El párrafo del motor le pone la cifra al escrito: la plantilla ya no queda bloqueada."""
    assert _BANCO["TA-G02"][:80] in _servidas(banco_hus, con_cuenta=True)


def test_ninguna_servida_queda_bloqueada_por_el_freno(banco_hus):
    from app.services.glosa_service import _glosa_de_tarifa_sin_una_cifra

    db = banco_hus()
    try:
        from datetime import date

        from app.services.few_shot_gold import obtener_ejemplos_gold

        ejemplos = obtener_ejemplos_gold(
            db,
            "NUEVA EPS",
            "TA0201",
            texto_glosa=N16,
            fecha_hecho=date(2026, 9, 15),
            max_ejemplos=20,
        )
    finally:
        db.close()
    assert not [e for e in ejemplos if _glosa_de_tarifa_sin_una_cifra(e["argumento"], "TA0201")]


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
