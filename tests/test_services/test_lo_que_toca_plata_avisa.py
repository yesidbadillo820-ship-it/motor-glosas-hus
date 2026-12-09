"""Lo que toca plata o lo que se radica ya no se calla cuando falla (28-11-2026).

POR QUÉ EXISTE. De los errores callados que quedaban en la lista de la guardia
(`tests/test_calidad/test_sin_errores_tragados.py`), estos podían cambiar un valor o lo
que se manda sin que nadie se enterara:

- la búsqueda de la tarifa pactada por el CUPS homologado: si fallaba, el motor seguía
  como si la EPS no tuviera tarifa pactada;
- el «valor en riesgo» de Vencimientos: un valor objetado que no es número se saltaba y el
  total salía más bajo;
- el texto fijo que va a DGH (ratificada): si no estaba, iba el escrito convertido;
- el total de la factura en el XML de NET22;
- el renglón de OBJECIONES con un valor que no es número (fuera de «por aclarar»);
- la pista del predictor de glosas.

Cada uno sigue haciendo lo mismo que antes, pero deja su línea de aviso en el registro.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.services import motor_vencimientos as mv


@pytest.fixture
def db():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.database import Base
    from app.services import tarifa_lookup_service  # noqa: F401  (registra sus tablas)

    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    yield s
    s.close()


def test_la_tarifa_pactada_que_no_se_pudo_buscar_avisa(db, monkeypatch, caplog):
    from app.services import homologador_cups, tarifa_lookup_service

    def _falla(*a, **k):
        raise RuntimeError("la tabla de homologación no respondió")

    monkeypatch.setattr(homologador_cups, "homologar_cups", _falla)
    caplog.set_level("WARNING")
    assert tarifa_lookup_service._buscar(db, "FAMISANAR", "890282") is None
    assert "[TARIFA] FAMISANAR / 890282: no pude buscar la tarifa pactada" in caplog.text
    assert "la tabla de homologación no respondió" in caplog.text


def test_el_valor_en_riesgo_dice_el_valor_que_no_suma(monkeypatch, caplog):
    monkeypatch.setattr(mv, "_VALORES_RAROS", set())
    raro = SimpleNamespace(id=7, valor_objetado="ciento mil")
    bueno = SimpleNamespace(id=8, valor_objetado=250000)
    urg = next(u for u in mv.Urgencia if u is not mv.Urgencia.SIN_RIESGO)
    resumen = mv.ResumenVencimientos(
        en_riesgo=[
            mv.GlosaEnRiesgo(glosa=raro, urgencia=urg, dias_restantes=1),
            mv.GlosaEnRiesgo(glosa=bueno, urgencia=urg, dias_restantes=1),
        ]
    )
    caplog.set_level("WARNING")
    assert resumen.valor_en_riesgo == 250000
    assert resumen.valor_por_urgencia[urg.value] == 250000
    avisos = [r for r in caplog.records if "[VENCIMIENTOS] Glosa 7" in r.getMessage()]
    assert len(avisos) == 1, "se dice una vez por glosa, no en cada suma"


def test_dgh_dice_si_no_pudo_usar_el_texto_fijo(monkeypatch, caplog):
    from app.services import exportar_dgh, glosa_service

    monkeypatch.delattr(glosa_service, "TEXTO_RATIFICADA")
    glosa = SimpleNamespace(id=31, modelo_ia="texto_fijo/ratificada", dias_radicacion_dgh=0)
    caplog.set_level("WARNING")
    texto = exportar_dgh.limpiar_dictamen_para_dgh("<p>ESE HUS NO ACEPTA LA GLOSA.</p>", glosa)
    assert "NO ACEPTA" in texto, "sin el texto fijo, va el escrito convertido, como antes"
    assert "[DGH] Glosa 31: no pude usar el texto fijo de ratificada" in caplog.text


def test_el_total_de_la_factura_que_no_es_numero_avisa(tmp_path, caplog):
    from app.services import net22_facturas

    xml = tmp_path / "HUS0000123456.xml"
    xml.write_text(
        "<Invoice><cac:LegalMonetaryTotal><cbc:PayableAmount currencyID='COP'>1.234.567"
        "</cbc:PayableAmount></cac:LegalMonetaryTotal></Invoice>",
        encoding="utf-8",
    )
    caplog.set_level("WARNING")
    cab = net22_facturas.cabecera_de_la_factura(xml)
    assert "valor" not in cab or cab.get("valor") in (None, "")
    assert "[NET22] HUS0000123456.xml: el total «1.234.567» no es un número" in caplog.text


def test_el_renglon_con_valor_que_no_es_numero_entra_por_aclarar():
    """28-11-2026: se callaba. 09-12-2026 (P-266, G-73: «B: confirmo todas»): entra en la
    lista «por aclarar», como los de $0, con su texto tal cual."""
    from app.services.objeciones_dgh_service import (
        _avisos_de_valor_no_positivo,
        renglones_por_aclarar,
    )

    revision = [
        {"factura": "HUS0000000001", "valor": "abc", "codigo_glosa": "TA0201"},
        {"factura": "HUS0000000002", "valor": -5800, "codigo_glosa": "TA0201"},
        {"factura": "HUS0000000003", "valor": 1000, "codigo_glosa": "TA0201"},
    ]
    por_aclarar = renglones_por_aclarar(revision)
    assert [r["factura"] for r in por_aclarar] == ["HUS0000000001", "HUS0000000002"]
    assert por_aclarar[0]["valor"] is None and por_aclarar[0]["valor_texto"] == "abc"
    assert por_aclarar[1]["valor"] == -5800
    assert _avisos_de_valor_no_positivo(revision) == [
        "2 renglones con valor negativo, en cero o que no es un número (facturas "
        "HUS0000000001, HUS0000000002): aclárelos con la entidad antes de subir el archivo "
        "a DGH."
    ]


def test_la_pista_del_predictor_dice_si_no_pudo_consultar(monkeypatch, caplog):
    from app.services import predictor_glosas, tarifa_lookup_service

    def _falla(*a, **k):
        raise RuntimeError("sin base")

    monkeypatch.setattr(tarifa_lookup_service, "evaluar_glosa_tarifa", _falla)
    caplog.set_level("WARNING")
    assert predictor_glosas._buscar_tarifa_pactada(None, "FOMAG", "890282") is None
    assert "[TARIFA] No pude consultar la tarifa pactada de FOMAG / 890282" in caplog.text
