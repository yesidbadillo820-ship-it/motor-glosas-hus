"""La factura de compra en los lotes del Excel de recepción, y en todas las entidades.

Yesid, 03-11-2026: «en las glosas de todas las entidades no solo de una vamos a
ser definidos en una ley muy clara, cuando a nosotros nos glosan por este causal
«SE GLOSA EL 25 PORCIENTO INSUMOS Y O MATERIAL DE OSTEOSINTESIS NO SOPORTADO CON
FACTURA DE COMPRA.»».

El texto del 17-09 (`factura_de_compra`) solo se usaba con el renglón de la caja
de «Analizar glosa», con un solo código y con el Dispensario. Las glosas que
llegan del Excel de recepción traen el texto que arma la importación
(`recepcion_service.componer_texto_desde_conceptos`), y ahí no se usaba nunca.

Caso real: el lote del 03-11 («GLOSAS Y DEVOLUCIONES 03 NOVIEMBRE.xlsx», hoja I).
La HUS0000570417 trae 6 renglones SO4201 del Dispensario y la HUS0000569605
trae 7, todos con esta observación (sin datos del paciente).
"""

from __future__ import annotations

import pytest

from app.services import factura_de_compra as fc


def _obs(valor: int) -> str:
    return (
        "SO4201 SOPORTES-LISTA DE PRECIOS - EXISTE AUSENCIA TOTAL PARCIAL O INCONSISTENCIA "
        "DE LA LISTA DE PRECIOS: SE OBJETA INSUMOS DE MOT SIN SOPORTE DE FACTURA DE COMPRA "
        "NO SE RECONOCE PRECIO INSTITUCIONAL EN ATENCION SIN CONTRATO SE RECONOCERA VALOR "
        "FACTURA OBJETANDO EL 30% DEL VALOR PRESENTADO QUE DE NO PRESENTARSE SERA "
        f"OBJECCION TOTAL${valor}"
    )


def _lote(*renglones: tuple[str, str, str, int, str]) -> str:
    """El texto de `componer_texto_desde_conceptos`, con los renglones dados."""
    from app.services.recepcion_service import MARCA_TEXTO_CONCEPTOS, _fmt_cop

    bloques = [
        f"{MARCA_TEXTO_CONCEPTOS} — DETALLE DGH] Factura HUS0000570417 — "
        f"{len(renglones)} concepto(s) objetado(s) por la EPS:"
    ]
    for i, (causal, codigo, descripcion, valor, obs) in enumerate(renglones, start=1):
        bloques.append(
            f"CONCEPTO {i}: {causal} — Ausencia/inconsistencia de lista de precios\n"
            f"Servicio/CUPS: {codigo} — {descripcion}\n"
            f"Valor objetado: {_fmt_cop(valor)}\n"
            f"Observación EPS: {obs}"
        )
    return "\n\n".join(bloques)


INSERTO = ("SO4201", "FMO01645", "INSERTO TIBIAL", 390420, _obs(390420))
BASE = ("SO4201", "FMO01644", "BASE TIBIAL", 844800, _obs(844800))
FEMORAL = ("SO4201", "FMO01643", "COMPONENTE FEMORAL", 1095570, _obs(1095570))
CAMPO = (
    "SO4201",
    "FMQ1535",
    "CAMPO CON ABERTURA EN U 225*280 CM- ADHE",
    153780,
    _obs(153780).replace("INSUMOS DE MOT", "INSUMOS DE QUIURGICO"),
)
SERVICIO = "2026-09-20"  # la HUS0000570417 es una factura del 30-09-2026


class TestElTextoDelLote:
    def test_se_leen_todos_los_renglones(self):
        renglones = fc.renglones_de_la_glosa(_lote(INSERTO, BASE, FEMORAL))
        assert [r["codigo"] for r in renglones] == ["FMO01645", "FMO01644", "FMO01643"]
        assert [r["objetado"] for r in renglones] == [390420, 844800, 1095570]
        assert all(r["causal"] == "SO4201" for r in renglones)

    def test_le_toca(self):
        assert fc.le_toca(_lote(INSERTO, BASE, FEMORAL))

    def test_un_renglon_de_otra_causal_no_deja_usar_el_texto(self):
        otro = ("CL0101", "129A02H", "INTERNACION", 1315200, "NO SE RECONOCE ESTANCIA")
        assert not fc.le_toca(_lote(INSERTO, otro))

    def test_en_mayusculas_como_lo_lee_el_motor(self):
        assert fc.le_toca(_lote(INSERTO, BASE).upper())

    def test_un_texto_cortado_no_se_adivina(self):
        assert fc.renglones_de_la_glosa(_lote(INSERTO, BASE) + "\n[... truncado]") == []


class TestLoQueRepiteElDispensario:
    """El nombre de la causal y el valor del final no son otra objeción."""

    def test_un_renglon_del_lote_sale_listo_para_radicar(self):
        r = fc.respuesta_para_el_motor(_lote(INSERTO), fecha=SERVICIO)
        assert r["argumento"].startswith("SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA.")
        assert "EL 30 % DEL VALOR DE INSERTO TIBIAL (FMO01645)" in r["argumento"]
        assert r["no_contesta"] == []
        assert r["confirmar"] == []
        assert r["faltan"] == []

    def test_el_lote_y_la_caja_dicen_lo_mismo(self):
        caja = (
            "SO4201 - Ausencia/inconsistencia de lista de precios - CUPS FMO01645 - "
            f"INSERTO TIBIAL - Valor objetado: $ 390.420 - {_obs(390420)}"
        )
        del_lote = fc.respuesta_para_el_motor(_lote(INSERTO), fecha=SERVICIO)
        de_la_caja = fc.respuesta_para_el_motor(caja, fecha=SERVICIO)
        assert del_lote["argumento"] == de_la_caja["argumento"]

    def test_otra_objecion_en_la_misma_observacion_se_sigue_viendo(self):
        con_orden = (
            "SO4201",
            "FMO01645",
            "INSERTO TIBIAL",
            390420,
            _obs(390420).replace("SIN CONTRATO", "SIN CONTRATO NI ORDEN MEDICA"),
        )
        r = fc.respuesta_para_el_motor(_lote(con_orden), fecha=SERVICIO)
        assert any("ORDEN MEDICA" in x for x in r["no_contesta"])


class TestVariosCodigosEnUnSoloEscrito:
    def _r(self, *renglones):
        return fc.respuesta_para_el_motor(_lote(*renglones), fecha=SERVICIO)

    def test_cada_codigo_con_su_precio_y_el_sustento_una_vez(self):
        r = self._r(INSERTO, BASE, FEMORAL)
        arg = r["argumento"]
        for codigo in ("FMO01645", "FMO01644", "FMO01643"):
            assert codigo in arg
        assert arg.count("EL NUMERAL 2.8 DEL LISTADO DE SOPORTES DE COBRO") == 1
        assert arg.count("SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA") == 1
        assert arg.endswith("SE SOLICITA LA CONCILIACIÓN Y EL PAGO DE $2.330.790 RETENIDOS.")
        assert r["no_contesta"] == []
        assert r["no_exigibles"] == [fc.NO_EXIGIBLE_FACTURA]

    def test_el_insumo_fuera_del_anexo_lleva_su_espacio_para_el_acto_de_costos(self):
        r = self._r(INSERTO, CAMPO)
        assert r["argumento"].count("[ANEXAR EL ACTO ADMINISTRATIVO DEL ÁREA DE COSTOS") == 1
        assert "FMQ1535" in r["argumento"] and "FMO01645" in r["argumento"]
        # El «sin contrato» del insumo lo contesta el párrafo de Cartera.
        from app.services import acuerdo_de_voluntades

        assert acuerdo_de_voluntades.parrafo().upper() in r["argumento"]
        assert r["no_contesta"] == []

    def test_con_varias_unidades_no_se_afirma_exactamente(self):
        """HUS0000569605: $223.860 es el 30 % de 7 tornillos FMO00488 de $106.600."""
        siete = ("SO4201", "FMO00488", "TORNILLO CORTICAL AUTORROSCANTE", 223860, _obs(223860))
        r = self._r(INSERTO, siete)
        arg = r["argumento"]
        assert "FMO00488): EL VALOR FACTURADO" not in arg
        assert "ES EL 30 % DE $746.200, ESTO ES, 7 UNIDADES A ESE PRECIO" in arg
        assert any(x.startswith("FMO00488:") and "cantidad" in x for x in r["confirmar"])

    def test_mas_renglones_de_los_que_caben_no_se_escriben(self):
        assert self._r(*([INSERTO] * (fc.MAX_RENGLONES + 1))) is None


# ── El motor completo: todas las entidades ───────────────────────────────
@pytest.mark.asyncio
@pytest.mark.parametrize("eps", ["DISPENSARIO MEDICO", "NUEVA EPS"])
async def test_el_lote_lo_escribe_el_motor_sin_la_ia(monkeypatch, eps):
    from tests.test_services.test_la_factura_de_compra_del_17_09 import _motor

    resultado, llamadas = await _motor(
        monkeypatch, _lote(INSERTO, BASE, FEMORAL), eps=eps, fecha=None
    )
    assert not llamadas, "el texto está aprobado: la IA no tiene nada que escribir"
    assert resultado.modelo_ia == "texto_fijo"
    dictamen = resultado.dictamen or ""
    assert "FMO01643" in dictamen and "EL NUMERAL 2.8" in dictamen
    assert resultado.no_exigibles_contestados == [fc.NO_EXIGIBLE_FACTURA]


# ── Con otras causales en la misma glosa (03-11-2026, en el PC) ───────────
# Las dos facturas reales traen además un renglón TA0301 (la HUS0000570417, una
# terapia física). Con eso `le_toca` era falso y la sección SO4201 la escribía
# la IA: citó la Res. 194 en vez de la 100, «SOAT PLENO» y una interconsulta.
TERAPIA = (
    "TA0301",
    "931001H1",
    "TERAPIA FISICA INTEGRAL",
    90813,
    "TA0301 TARIFAS-HONORARIOS PROFESIONALES EN PROCEDIMIENTOS - LOS CARGOS POR HONORARIOS: "
    "SE OBJETA MVC EN PROCEDIMIENTO DE APOYO TERAPEUTICO TERAPIA FISICA FACTURADO A TARIFAS "
    "PROPIAS NO ACEPTADO EN ATENCION SIN CONTRATO$90813",
)


class TestConOtrasCausales:
    def test_la_glosa_entera_no_le_toca(self):
        assert not fc.le_toca(_lote(TERAPIA, INSERTO, BASE))

    def test_la_seccion_del_so4201_si(self):
        r = fc.respuesta_para_el_codigo(_lote(TERAPIA, INSERTO, BASE).upper(), "SO4201", SERVICIO)
        assert r and "FMO01645" in r["argumento"] and "FMO01644" in r["argumento"]
        assert "931001H1" not in r["argumento"] and "TERAPIA" not in r["argumento"]
        assert r["argumento"].endswith(
            "SE SOLICITA LA CONCILIACIÓN Y EL PAGO DE $1.235.220 RETENIDOS."
        )

    def test_la_del_ta0301_no(self):
        assert fc.respuesta_para_el_codigo(_lote(TERAPIA, INSERTO), "TA0301", SERVICIO) is None

    def test_lo_que_hay_que_confirmar_va_dentro_de_la_seccion(self):
        siete = ("SO4201", "FMO00488", "TORNILLO CORTICAL AUTORROSCANTE", 223860, _obs(223860))
        r = fc.respuesta_para_el_codigo(_lote(TERAPIA, siete), "SO4201", SERVICIO)
        assert "⛔ CONFIRME ESTE DATO ANTES DE RADICAR" in fc.avisos_del_texto(r)


@pytest.mark.asyncio
async def test_la_seccion_adicional_la_escribe_el_motor(monkeypatch):
    from app.services import multi_codigo as mc

    async def no_la_ia(**kw):
        raise AssertionError("la sección SO4201 no se le pide a la IA")

    monkeypatch.setattr(mc, "_generar_seccion_codigo", no_la_ia)
    secciones, fallidos = await mc.generar_secciones_adicionales(
        servicio=None,
        codigos=["SO4201"],
        codigo_principal="TA0301",
        todos_los_codigos=["TA0301", "SO4201"],
        texto_glosa=_lote(TERAPIA, INSERTO, BASE).upper(),
        eps="DISPENSARIO MEDICO",
        valor_objetado="1326033",
        contexto_pdf="",
        numero_factura="HUS0000570417",
        numero_radicado=None,
        dias_habiles=None,
        es_extemporanea=False,
        es_ratificacion=False,
        tono="conciliador",
        fecha_hecho=None,
        fecha_del_anexo=SERVICIO,
    )
    assert not fallidos
    assert "FMO01644" in secciones and "EL NUMERAL 2.8" in secciones
