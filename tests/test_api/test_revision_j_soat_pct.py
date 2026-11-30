"""El −X % del contrato sobre la liquidación SOAT de la cirugía (décima revisión, 20-10-2026).

En una glosa de tarifa de una cirugía, el motor le da a la IA la liquidación
SOAT del CUPS (bloque «LA CUENTA YA ESTÁ HECHA — ÚSALA») y le pide: «si el
contrato pactó SOAT −X %, aplica el descuento sobre este total y muestra la
operación». Pero no le daba esa cifra. En la cesárea 740001 de FAMISANAR
(contrato S13103104958, SOAT UVB −5 %) la IA la calculaba bien, $2.072.200, y la
red de la Ronda 13 la cambiaba: el papel decía «CON EL −5 % PACTADO SON EL VALOR
OBJETADO CONSIGNADO EN EL EXPEDIENTE», que es falso, y salía LISTO.

Dos arreglos, sin red nueva:

1. Un DATO. Si la ficha del contrato que regía ese día trae un porcentaje SOAT
   claro y único, el total del bloque con ese porcentaje (la regla de Yesid del
   05-10, `uvb.aplicar_porcentaje`, a la centena) entra en las cifras legítimas
   de las dos limpiezas. Si no es claro o único —COOSALUD con sus dos contratos
   a la vez, FOMAG con el −15 % de la malla y el −20 % del catálogo (P-44),
   contrato vencido, sin fecha, SOAT en salarios mínimos— no se agrega nada.
2. Un FRENO, del lado seguro. Si hubo bloque SOAT y, aun así, una de las dos
   limpiezas cambió una cifra del escrito, el escrito queda NO LISTO con su
   motivo. Solo en ese caso: sin bloque SOAT, todo sigue como antes.

Revisión del arreglo (20-10-2026), dos hallazgos del revisor en contra:

- El prompt no pedía el pactado a la centena: la IA hacía 2.181.300 × 0,95 =
  $2.072.235 al peso, y con otro facturado la cifra se cambiaba y el escrito
  salía NO LISTO. Ahora el prompt pide la regla de Yesid del 05-10 (sección 6).
- Un −X % falso que la limpieza deja pasar por el parecido con otra cifra
  («$2.000.000» por el 200000 del auxilio de transporte) salía LISTO. Ahora el
  mismo freno lo ve (sección 7).

Corre el motor de verdad, con la IA reemplazada por un texto fijo (el arnés de
test_revision_b_plata.py).
"""

from __future__ import annotations

import datetime as dt
import re
from html import unescape

import pytest

from app.models.db import GlosaRecord
from app.services.glosa_service import GlosaService
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)
from tests.test_api.test_revision_i_listas import (
    CESAREA,
    CIEN_MIL_INVENTADOS,
    COMPONENTES,
    LA_CUENTA_DEL_BLOQUE,
    TRAMADOL,
)

NEUTRA = "EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE"
MOTIVO = "Una cifra de la cuenta SOAT que escribió la IA no salió de la glosa ni del motor"


def _plano(html: str | None) -> str:
    t = unescape(re.sub(r"<[^>]+>", " ", html or ""))
    return re.sub(r"\s+", " ", t).strip().upper()


def _analizar(client, db_session, monkeypatch, argumento: str, **datos):  # noqa: F811
    """El papel (sin los recuadros del motor no cambia nada: se lee entero) y la respuesta."""

    async def _ia(self, system, user, eps="", codigo="", **kw):
        return (f"<argumento>{argumento}</argumento>", "prueba/fija")

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    base = dict(etapa="RESPUESTA", valor_aceptado="0", modo_respuesta="defender")
    base.update(datos)
    # P-45 (29-10-2026): la fecha del servicio sale del RIPS, no de la radicación.
    import app.services.glosa_service as _gs
    from tests.test_services.rips_de_prueba import rips_de

    _rips = rips_de(base.get("fecha_radicacion"))
    monkeypatch.setattr(_gs, "_fechas_del_rips", lambda data: _rips)
    r = client.post("/analizar", data=base)
    assert r.status_code == 200, r.text[:300]
    g = db_session.query(GlosaRecord).order_by(GlosaRecord.id.desc()).first()
    db_session.refresh(g)
    from app.utils.html_a_texto import quitar_cuadros_de_trabajo

    j = r.json()
    return dict(
        papel=_plano(quitar_cuadros_de_trabajo(g.dictamen)),
        pantalla=_plano(g.dictamen),
        bloqueado=bool(j.get("bloqueado_para_radicar")),
        motivos=list(j.get("motivos_bloqueo") or []),
    )


def _con_el_frenito(motivos: list[str]) -> bool:
    return any(MOTIVO in m for m in motivos)


def _cesarea(client, db_session, monkeypatch, argumento, eps="FAMISANAR EPS", **extra):  # noqa: F811
    datos = dict(
        eps=eps,
        tabla_excel=CESAREA,
        numero_factura="HUS0000549506",
        fecha_radicacion="2026-09-15",
    )
    datos.update(extra)
    return _analizar(client, db_session, monkeypatch, argumento, **datos)


def _con_el_menos(cifra: str, pct: str = "5") -> str:
    """La cuenta del bloque más la del contrato, como la escribiría la IA."""
    return LA_CUENTA_DEL_BLOQUE.replace(
        "LO FACTURADO", f"CON EL −{pct} % PACTADO EN EL CONTRATO SON {cifra}. LO FACTURADO"
    )


# ── 1. FAMISANAR −5 %: la cifra bien hecha se queda y el escrito sale LISTO ──
def test_el_menos_5_bien_hecho_se_queda_y_sale_listo(client, db_session, monkeypatch):  # noqa: F811
    """2.181.300 × 0,95 = 2.072.235 → a la centena, $2.072.200 (la regla del 05-10,
    la misma cifra de la base del PC de cartera)."""
    r = _cesarea(client, db_session, monkeypatch, _con_el_menos("$2.072.200"))
    assert "SON $2.072.200" in r["papel"]
    assert "$2.181.300" in r["papel"]
    assert NEUTRA not in r["papel"]
    assert not _con_el_frenito(r["motivos"]), r["motivos"]
    assert r["bloqueado"] is False, r["motivos"]


def test_un_menos_x_equivocado_queda_no_listo_con_el_motivo(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    """$2.050.400 (el −6 %, no el −5 % del contrato) no sale de nada: se sigue
    cambiando, y ahora el escrito no sale LISTO diciendo que eso es lo objetado.
    (El $2.000.000, que la limpieza deja pasar por el parecido con el 200000 de
    las constantes del prompt, lo prueba
    `test_un_menos_x_que_se_salva_por_el_parecido_queda_no_listo`.)"""
    r = _cesarea(client, db_session, monkeypatch, _con_el_menos("$2.050.400"))
    assert "$2.050.400" not in r["papel"]
    assert "$2.181.300" in r["papel"]
    assert r["bloqueado"] is True
    assert _con_el_frenito(r["motivos"]), r["motivos"]
    # El aviso para el gestor sale en pantalla y no viaja en el papel que se radica.
    # No repite la cifra inventada: no queda en ninguna parte del dictamen guardado.
    assert "UNA CIFRA DE LA CUENTA SOAT" in r["pantalla"]
    assert "UNA CIFRA DE LA CUENTA SOAT" not in r["papel"]
    assert "$2.050.400" not in r["pantalla"]


def test_solo_la_liquidacion_del_bloque_sale_listo(client, db_session, monkeypatch):  # noqa: F811
    r = _cesarea(client, db_session, monkeypatch, LA_CUENTA_DEL_BLOQUE)
    assert "180,12 UVB × $12.110 = $2.181.300" in r["papel"]
    for cifra in COMPONENTES:
        assert cifra in r["papel"], cifra
    assert NEUTRA not in r["papel"]
    assert not _con_el_frenito(r["motivos"]), r["motivos"]
    assert r["bloqueado"] is False, r["motivos"]


def test_con_el_bloque_la_red_de_la_ronda_11_tambien_frena(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    """El $1.000.000 lo cambia la otra limpieza (la de la Ronda 11): también frena."""
    r = _cesarea(
        client,
        db_session,
        monkeypatch,
        LA_CUENTA_DEL_BLOQUE.replace("LO FACTURADO", "EL TOPE ES DE $1.000.000. LO FACTURADO"),
    )
    assert "$1.000.000" not in r["papel"]
    assert _con_el_frenito(r["motivos"]), r["motivos"]
    assert r["bloqueado"] is True


# ── 2. Sin un porcentaje claro y único no se agrega nada: lado seguro ──────
@pytest.mark.parametrize(
    "eps,cifra,pct,extra",
    [
        # Dos contratos a la vez (subsidiado y contributivo); P-06 y P-44.
        pytest.param("COOSALUD EPS", "$1.854.100", "15", {}, id="coosalud-dos-contratos"),
        # −15 % en la malla y −20 % en el catálogo y el Acta 012 (P-44).
        pytest.param("FOMAG", "$1.854.100", "15", {}, id="fomag-15-o-20"),
        # El contrato pacta el SOAT en salarios mínimos (SMLV), y el bloque es en UVB.
        pytest.param("POSITIVA", "$1.854.100", "15", {}, id="positiva-soat-en-smlv"),
        # Sin la fecha o con el contrato vencido (NUEVA EPS) la glosa de tarifa sale
        # por el texto fijo, sin la IA: esos dos los prueba `test_el_porcentaje_claro_y_unico`.
    ],
)
def test_sin_un_porcentaje_claro_la_cifra_se_cambia_y_queda_no_listo(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    eps,
    cifra,
    pct,
    extra,
):
    r = _cesarea(client, db_session, monkeypatch, _con_el_menos(cifra, pct), eps=eps, **extra)
    assert cifra not in r["papel"]
    assert _con_el_frenito(r["motivos"]), r["motivos"]
    assert r["bloqueado"] is True


# ── 3. Sin bloque SOAT, todo sigue como antes (sin este freno) ─────────────
def test_sin_bloque_soat_una_cifra_inventada_sigue_como_hoy(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    r = _analizar(
        client,
        db_session,
        monkeypatch,
        CIEN_MIL_INVENTADOS,
        eps="FAMISANAR EPS",
        tabla_excel=TRAMADOL.format(c=""),
        numero_factura="HUS0000549506",
        fecha_radicacion="2026-09-15",
    )
    assert "$100.000" not in r["papel"]
    assert "FACTURADO POR " + NEUTRA in r["papel"]
    assert not _con_el_frenito(r["motivos"]), r["motivos"]


def test_con_la_tarifa_propia_del_hus_no_entra_este_freno(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    """El bloque del Holter (895001) es la tarifa propia del HUS, no una cuenta
    SOAT: este freno no le toca (el SMDLV es otro frente)."""
    r = _analizar(
        client,
        db_session,
        monkeypatch,
        "ESE HUS NO ACEPTA LA GLOSA TA0201. EL HOLTER (CUPS 895001) TIENE TARIFA PROPIA DEL "
        "HUS DE $500.000 Y UNA CONSULTA PREVIA DE $77.700. POR LO ANTERIOR SE SOLICITA EL "
        "LEVANTAMIENTO TOTAL DE LA GLOSA.",
        eps="FAMISANAR EPS",
        tabla_excel=(
            "TA0201 - DIFERENCIA EN TARIFA - CUPS 895001 - MONITOREO ELECTROCARDIOGRAFICO "
            "CONTINUO (HOLTER) - VALOR FACTURADO $ 500.000 - Valor objetado: $ 60.000"
        ),
        numero_factura="HUS0000549507",
        fecha_radicacion="2026-09-15",
    )
    assert "$77.700" not in r["papel"]
    assert not _con_el_frenito(r["motivos"]), r["motivos"]


# ── 4. El bloque de la tarifa SOAT 2026 de un código SOAT directo ──────────
SOAT_DIRECTO = (
    "TA0201 - DIFERENCIA EN TARIFA - CODIGO SOAT 39145 - CONSULTA DE URGENCIAS - "
    "VALOR FACTURADO $ 90.100 - Valor objetado: $ 9.000"
)


@pytest.mark.parametrize(
    "cifra,se_queda",
    [pytest.param("$85.600", True, id="bien-hecho"), pytest.param("$80.000", False, id="mal")],
)
def test_el_menos_5_sobre_la_tarifa_soat_2026_directa(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    cifra,
    se_queda,
):
    """$90.100 × 0,95 = 85.595 → $85.600. (Lo objetado no es $4.500: 90.100 − 4.500
    daría 85.600 y la cifra se salvaría por la cuenta, no por el contrato.)"""
    r = _analizar(
        client,
        db_session,
        monkeypatch,
        "ESE HUS NO ACEPTA LA GLOSA TA0201. LA CONSULTA DE URGENCIAS (CÓDIGO SOAT 39145) "
        "VALE 7,44 UVB × $12.110 = $90.100 EN EL MANUAL SOAT 2026, Y CON EL −5 % PACTADO "
        f"EN EL CONTRATO SON {cifra}. POR LO ANTERIOR SE SOLICITA EL LEVANTAMIENTO TOTAL DE "
        "LA GLOSA.",
        eps="FAMISANAR EPS",
        tabla_excel=SOAT_DIRECTO,
        numero_factura="HUS0000549508",
        fecha_radicacion="2026-09-15",
    )
    assert "$90.100" in r["papel"]
    assert (cifra in r["papel"]) is se_queda
    assert _con_el_frenito(r["motivos"]) is (not se_queda), r["motivos"]


# ── 5. Las piezas, una por una ─────────────────────────────────────────────
def test_los_totales_soat_del_bloque():
    from app.services.tarifas_oficiales import (
        contexto_de_los_cups_del_texto,
        totales_soat_del_bloque,
    )

    assert totales_soat_del_bloque(contexto_de_los_cups_del_texto(CESAREA)) == [2_181_300]
    assert totales_soat_del_bloque(contexto_de_los_cups_del_texto(SOAT_DIRECTO)) == [90_100]
    # La tarifa propia del HUS no es SOAT.
    assert totales_soat_del_bloque(contexto_de_los_cups_del_texto("CUPS 895001")) == []
    assert totales_soat_del_bloque("") == []


def test_que_bloques_son_cuenta_soat():
    from app.services.tarifas_oficiales import contexto_de_los_cups_del_texto, trae_cuenta_soat

    assert trae_cuenta_soat(contexto_de_los_cups_del_texto(CESAREA))
    assert trae_cuenta_soat(contexto_de_los_cups_del_texto(SOAT_DIRECTO))
    assert not trae_cuenta_soat(contexto_de_los_cups_del_texto("CUPS 895001"))
    assert not trae_cuenta_soat("")


def test_un_total_parcial_no_cuenta():
    """El total parcial no se usa para el −X %, pero sí es cuenta SOAT (el freno vale)."""
    from app.services.tarifas_oficiales import totales_soat_del_bloque, trae_cuenta_soat

    parcial = (
        "[LIQUIDACIÓN SOAT DE LA CIRUGÍA - CUPS 999999 · grupo quirúrgico 8]\n"
        "  TOTAL: 100.0 UVB × $12.110 = $1.211.000 a SOAT PLENO.\n"
        "OJO: no se pudo liquidar 1 componente(s) (39303): el total de abajo es PARCIAL "
        "y no puede presentarse como la liquidación completa."
    )
    assert totales_soat_del_bloque(parcial) == []
    assert trae_cuenta_soat(parcial)


DIA = dt.date(2026, 9, 15)


@pytest.mark.parametrize(
    "eps,dia,esperado",
    [
        pytest.param("FAMISANAR EPS", DIA, -5, id="famisanar"),
        pytest.param("COOSALUD EPS", DIA, None, id="coosalud-dos-contratos"),
        pytest.param("FOMAG", DIA, None, id="fomag-malla-y-catalogo-distintos"),
        # 30-11-2026, la malla del 18-11-2026: el contrato de NUEVA EPS (SOAT −20 %)
        # se prorrogó hasta el 31-03-2027 y rige el 15-09-2026. El vencido es ahora
        # SUMIMEDICAL (FPS23-050, terminó el 31-07-2026).
        pytest.param("NUEVA EPS", DIA, -20, id="nueva-eps-vigente"),
        pytest.param("SUMIMEDICAL", DIA, None, id="sumimedical-vencido"),
        pytest.param("POSITIVA", DIA, None, id="positiva-soat-en-smlv"),
        pytest.param("SANITAS EPS", DIA, None, id="sin-contrato"),
        pytest.param("FAMISANAR EPS", None, None, id="sin-fecha"),
        pytest.param("FAMISANAR EPS", dt.date(2026, 3, 1), None, id="antes-del-contrato"),
        # 30-11-2026: con la malla del 18-11 el contrato del PPL va hasta el
        # 30-11-2026 y su otrosí 26 desde el 01-01-2026: se cruzan, como los dos de
        # COOSALUD, y el porcentaje deja de ser único (P-274 pregunta esas fechas).
        pytest.param("PPL", dt.date(2026, 5, 1), None, id="ppl-contrato-y-otrosi-se-cruzan"),
    ],
)
def test_el_porcentaje_claro_y_unico(eps, dia, esperado):
    from app.services.generador.tarifas import porcentaje_soat_claro
    from app.services.glosa_ia_prompts import get_contrato

    ficha = get_contrato(eps, dia)
    assert porcentaje_soat_claro(eps, dia, ficha) == esperado


def test_la_ficha_tiene_que_decir_lo_mismo_que_la_malla():
    from app.services.generador.tarifas import porcentaje_soat_claro
    from app.services.glosa_ia_prompts import get_contrato

    ficha = dict(get_contrato("FAMISANAR EPS", DIA))
    assert porcentaje_soat_claro("FAMISANAR EPS", DIA, ficha) == -5
    ficha["tarifa"] = "SOAT UVB VIGENTE -8 %"
    assert porcentaje_soat_claro("FAMISANAR EPS", DIA, ficha) is None
    ficha = dict(get_contrato("FAMISANAR EPS", DIA), _vigencia_vencida=True)
    assert porcentaje_soat_claro("FAMISANAR EPS", DIA, ficha) is None
    assert porcentaje_soat_claro("FAMISANAR EPS", DIA, None) is None


# ═══════════════════════════════════════════════════════════════════════
#  Revisión del arreglo (20-10-2026): lo que encontró el revisor en contra
# ═══════════════════════════════════════════════════════════════════════
# La misma cesárea, pero con otro facturado: así la cifra de la IA no se salva
# por coincidir con lo facturado ($2.072.235 es justo 2.181.300 × 0,95 al peso).
CESAREA_OTRO_FACTURADO = CESAREA.replace("2.072.235", "2.150.000")


def _con_el_menos_otro_facturado(cifra: str) -> str:
    return _con_el_menos(cifra).replace("($2.072.235)", "($2.150.000)")


def _lo_que_recibe_la_ia(client, db_session, monkeypatch, **datos):  # noqa: F811
    """El prompt de sistema y el del usuario de la primera llamada a la IA."""
    recibido: dict[str, str] = {}

    async def _ia(self, system, user, eps="", codigo="", **kw):
        recibido.setdefault("system", system)
        recibido.setdefault("user", user)
        return (f"<argumento>{LA_CUENTA_DEL_BLOQUE}</argumento>", "prueba/fija")

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    base = dict(etapa="RESPUESTA", valor_aceptado="0", modo_respuesta="defender")
    base.update(datos)
    # P-45 (29-10-2026): la fecha del servicio sale del RIPS, no de la radicación.
    import app.services.glosa_service as _gs
    from tests.test_services.rips_de_prueba import rips_de

    _rips = rips_de(base.get("fecha_radicacion"))
    monkeypatch.setattr(_gs, "_fechas_del_rips", lambda data: _rips)
    r = client.post("/analizar", data=base)
    assert r.status_code == 200, r.text[:300]
    return recibido


# ── 6. El dato: el prompt pide el pactado a la centena (la regla del 05-10) ──
def test_el_prompt_pide_el_pactado_a_la_centena(client, db_session, monkeypatch):  # noqa: F811
    """La IA hacía la cuenta como se la pedían: 2.181.300 × 0,95 = $2.072.235, al
    peso. El motor la compara con la regla de Yesid del 05-10 (a la centena,
    $2.072.200) y, con otro facturado, la cambiaba y el escrito salía NO LISTO.
    Ahora el prompt pide lo mismo que hace el motor, en los tres lugares donde le
    pide el pactado: la calculadora del sistema, el bloque de la cirugía y el
    cálculo opcional del caso."""
    recibido = _lo_que_recibe_la_ia(
        client,
        db_session,
        monkeypatch,
        eps="FAMISANAR EPS",
        tabla_excel=CESAREA_OTRO_FACTURADO,
        numero_factura="HUS0000549506",
        fecha_radicacion="2026-09-15",
    )
    sistema, usuario = recibido["system"], recibido["user"]
    renglon = next(r for r in sistema.splitlines() if r.lstrip("- ").startswith("Valor pactado"))
    assert "centena más próxima" in renglon, renglon
    assert "aplica el descuento sobre este total y lleva el resultado a la centena más próxima" in (
        sistema
    )
    i = usuario.index("[CÁLCULO TARIFARIO OPCIONAL")
    assert "centena más próxima" in usuario[i : i + 900]


def test_el_bloque_soat_directo_pide_el_pactado_a_la_centena():
    from app.services.tarifas_oficiales import contexto_de_los_cups_del_texto

    bloque = contexto_de_los_cups_del_texto(SOAT_DIRECTO)
    assert "$90.100 × (1 - X/100)" in bloque
    assert "centena más próxima" in bloque


@pytest.mark.parametrize(
    "cifra,se_queda",
    [
        # 2.181.300 × 0,95 = 2.072.235 → $2.072.200 (la regla del 05-10).
        pytest.param("$2.072.200", True, id="a-la-centena-listo"),
        # Al peso: no es la regla de Yesid. Si la IA no redondea aun con el
        # prompt nuevo, el freno sigue frenando (lado seguro).
        pytest.param("$2.072.235", False, id="al-peso-sigue-no-listo"),
    ],
)
def test_el_menos_5_con_otro_facturado(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    cifra,
    se_queda,
):
    r = _cesarea(
        client,
        db_session,
        monkeypatch,
        _con_el_menos_otro_facturado(cifra),
        tabla_excel=CESAREA_OTRO_FACTURADO,
    )
    assert (f"SON {cifra}" in r["papel"]) is se_queda
    assert _con_el_frenito(r["motivos"]) is (not se_queda), r["motivos"]
    if se_queda:
        assert r["bloqueado"] is False, r["motivos"]
    else:
        assert r["bloqueado"] is True


# ── 7. El freno también ve la cifra que la limpieza dejó por el parecido ────
# La Ronda 13 conserva una cifra que empieza o termina como otra legítima: el
# $2.000.000 por el 200000 (auxilio de transporte), el $3.000.000 por el
# 300.000 objetado, el $1.050.000 por el 10500 (UVB de 2023), el $1.801.200 por
# las 180,12 UVB. El escrito salía LISTO con un −5 % falso.
@pytest.mark.parametrize(
    "cifra",
    [
        pytest.param("$2.000.000", id="2M-por-el-auxilio-de-transporte"),
        pytest.param("$3.000.000", id="3M-por-lo-objetado"),
        pytest.param("$1.050.000", id="por-la-uvb-de-2023"),
        pytest.param("$1.801.200", id="por-las-uvb-del-total"),
    ],
)
def test_un_menos_x_que_se_salva_por_el_parecido_queda_no_listo(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    cifra,
):
    r = _cesarea(client, db_session, monkeypatch, _con_el_menos(cifra))
    assert _con_el_frenito(r["motivos"]), r["motivos"]
    assert r["bloqueado"] is True
    # El aviso sale en pantalla y no viaja en el papel que se radica.
    assert "UNA CIFRA DE LA CUENTA SOAT" in r["pantalla"]
    assert "UNA CIFRA DE LA CUENTA SOAT" not in r["papel"]


@pytest.mark.parametrize(
    "argumento",
    [
        pytest.param(_con_el_menos("$2.072.200,00"), id="con-centavos"),
        pytest.param(_con_el_menos("$ 2.072.200"), id="con-espacio"),
        pytest.param(
            LA_CUENTA_DEL_BLOQUE.replace(
                "LO FACTURADO",
                "EL DESCUENTO DEL −5 % ES DE $109.100 Y DEJA $2.072.200. LO FACTURADO",
            ),
            id="con-la-resta",
        ),
    ],
)
def test_las_cifras_que_salen_de_la_cuenta_siguen_listo(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    argumento,
):
    r = _cesarea(client, db_session, monkeypatch, argumento)
    assert "2.072.200" in r["papel"]
    assert NEUTRA not in r["papel"]
    assert not _con_el_frenito(r["motivos"]), r["motivos"]
    assert r["bloqueado"] is False, r["motivos"]


def test_la_parcial_con_el_menos_5_sigue_listo(client, db_session, monkeypatch):  # noqa: F811
    """Lo aceptado ($100.000) y la diferencia ($200.000) son del motor."""
    r = _cesarea(
        client,
        db_session,
        monkeypatch,
        "ESE HUS ACEPTA PARCIALMENTE LA GLOSA TA5801 POR LA SUMA DE $100.000 Y LA "
        "DIFERENCIA DE $200.000 NO ES ACEPTADA. "
        + _con_el_menos("$2.072.200").replace("ESE HUS NO ACEPTA LA GLOSA TA5801. ", ""),
        valor_aceptado="100000",
    )
    assert "SON $2.072.200" in r["papel"]
    assert not _con_el_frenito(r["motivos"]), r["motivos"]


def test_varios_codigos_con_su_menos_5_sigue_listo(client, db_session, monkeypatch):  # noqa: F811
    """La cesárea y la consulta SOAT 39145 en la misma glosa, cada una con su −5 %."""
    r = _cesarea(
        client,
        db_session,
        monkeypatch,
        _con_el_menos("$2.072.200").replace(
            "POR LO ANTERIOR",
            "LA CONSULTA (CÓDIGO SOAT 39145) VALE $90.100 Y CON EL −5 % SON $85.600. "
            "POR LO ANTERIOR",
        ),
        tabla_excel=(
            "TA5801 - CUPS 740001 - CESAREA SEGMENTARIA TRANSPERITONEAL - VALOR FACTURADO "
            "$ 2.072.235 - Valor objetado: $ 300.000 / TA0201 - CODIGO SOAT 39145 - "
            "CONSULTA DE URGENCIAS - VALOR FACTURADO $ 90.100 - Valor objetado: $ 9.000"
        ),
    )
    assert "SON $2.072.200" in r["papel"] and "SON $85.600" in r["papel"]
    assert not _con_el_frenito(r["motivos"]), r["motivos"]


def test_sin_bloque_soat_la_cifra_salvada_por_el_parecido_sigue_como_hoy(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    """Control: el freno es solo para la cuenta SOAT. Sin ese bloque, el
    $2.000.000 sigue como hoy (lo conserva el parecido con el 200000)."""
    r = _analizar(
        client,
        db_session,
        monkeypatch,
        CIEN_MIL_INVENTADOS.replace("$100.000", "$2.000.000"),
        eps="FAMISANAR EPS",
        tabla_excel=TRAMADOL.format(c=""),
        numero_factura="HUS0000549506",
        fecha_radicacion="2026-09-15",
    )
    assert "$2.000.000" in r["papel"]
    assert not _con_el_frenito(r["motivos"]), r["motivos"]
