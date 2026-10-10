"""Lo que encontraron las dos revisiones adversariales de la batería (30-09-2026).

Después de las seis mejoras que Yesid aprobó sobre la batería de 32 casos
inventados (`tools/PROBAR_IA.cmd`), dos revisores independientes buscaron
dónde fallaban. Estas pruebas fijan cada hallazgo corregido, para que no
vuelva:

1. La definición legal de la historia clínica se quitaba hasta el punto y se
   llevaba la afirmación que viniera detrás en la misma oración.
2. La cifra de otra causal se perdonaba aunque el código se nombrara en otra
   oración.
3. Los regímenes propios: «POLICÍA» con tilde, los otros nombres del
   Dispensario, y LA PREVISORA como aseguradora del SOAT (no el Magisterio).
4. Las plantillas que afirman soportes, dichas con otras palabras («CONSTA
   EN», «OBRA EN», «SE ANEXA»), y las que usan esas palabras sin hablar de un
   documento del caso.
5. La plantilla FA: «CANTIDAD: 1» y «DOBLE LUMEN» no son objeciones de
   cantidades; «YA COBRADO» sí es cobro doble; «RADICADA» es de forma.
6. Las plantillas que niegan un contrato que la malla sí tiene (la TA-G08,
   «ACUERDO TÁCITO»), y las de cobertura del banco a un régimen propio en la
   pantalla y el lote.
7. La premisa del contrato cuando el servicio es ANTERIOR al plazo.
8. El párrafo de tarifa: dónde va (antes de la petición, también con listas,
   «ETC.», citas y paréntesis), sin «$ 0.00», y el tope solo si es de verdad
   en las causales que no son de tarifa.
9. La red de contratos inventados: no borra uno real de la malla ni repite el
   artículo («EL EL CONTRATO…»).

Las glosas y los escritos son inventados, sin pacientes.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
_BANCO = {
    p["codigo_glosa"]: p["argumento"]
    for p in json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))[
        "plantillas"
    ]
}


# ═══════════════════════════════════════════════════════════════════════
#  1 · La definición legal se quita sola, sin lo que viene detrás
# ═══════════════════════════════════════════════════════════════════════


class TestLaDefinicionLegalSolaSeQuita:
    @pytest.mark.parametrize(
        "escrito",
        [
            # Lo que dijo el revisor: la afirmación va en la misma oración.
            "LA HISTORIA CLÍNICA, QUE ES UN DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A "
            "RESERVA, REGISTRA QUE EL HEMOGRAMA FUE ORDENADO POR EL MÉDICO TRATANTE.",
            "LA HISTORIA CLÍNICA ES UN DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A RESERVA; EN "
            "ESTE CASO LA HISTORIA CLÍNICA REGISTRA LA LECTURA DEL ESTUDIO.",
        ],
    )
    def test_lo_que_se_afirma_en_la_misma_oracion_si_cuenta(self, escrito):
        from app.services.glosa_service import (
            _afirma_hechos_clinicos_sin_soporte,
            _familias_afirmadas_sin_respaldo,
        )

        assert _afirma_hechos_clinicos_sin_soporte(escrito, False) is True
        assert _familias_afirmadas_sin_respaldo(escrito, "KARDEX") == ["historia clínica"]

    def test_la_definicion_completa_de_la_resolucion_no_cuenta(self):
        """El art. 1 de la Res. 1995 de 1999, entero: dice qué es el documento."""
        from app.services.glosa_service import (
            _afirma_hechos_clinicos_sin_soporte,
            _familias_afirmadas_sin_respaldo,
        )

        escrito = (
            "LA HISTORIA CLÍNICA ES UN DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A RESERVA, EN "
            "EL CUAL SE REGISTRAN CRONOLÓGICAMENTE LAS CONDICIONES DE SALUD DEL PACIENTE, LOS "
            "ACTOS MÉDICOS Y LOS DEMÁS PROCEDIMIENTOS EJECUTADOS POR EL EQUIPO DE SALUD QUE "
            "INTERVIENE EN SU ATENCIÓN."
        )
        assert _afirma_hechos_clinicos_sin_soporte(escrito, False) is False
        assert _familias_afirmadas_sin_respaldo(escrito, "KARDEX") == []


# ═══════════════════════════════════════════════════════════════════════
#  2 · La cifra de otra causal: el código en la misma oración
# ═══════════════════════════════════════════════════════════════════════


def _dictamen(principal: str, *secciones: tuple[str, str]) -> str:
    from app.services.multi_codigo import _wrap_seccion_html

    return (
        '<div style="background:#f8fafc"><h4 style="color:#0f172a">ARGUMENTACIÓN JURÍDICA</h4>'
        f'<div style="font-size:12px">{principal}</div></div>'
        + "".join(_wrap_seccion_html(c, t) for c, t in secciones)
    )


def _cifra(dictamen: str) -> list[str]:
    from app.services.glosa_service import _cifra_del_escrito_no_es_la_de_la_glosa

    return _cifra_del_escrito_no_es_la_de_la_glosa(
        dictamen, "$ 120.000", {"TA0801": "$ 120.000", "SO0801": "$ 480.000"}
    )


class TestLaCifraDeOtraCausal:
    def test_el_codigo_nombrado_en_otra_oracion_no_dice_de_quien_es(self):
        d = _dictamen(
            "ESE HUS NO ACEPTA LA GLOSA TA0801. LA CAUSAL SO0801 SE CONTESTA APARTE. LA "
            "ENTIDAD LA OBJETÓ POR UN VALOR OBJETADO DE $ 480.000.",
            ("SO0801", "POR VALOR OBJETADO DE $ 480.000."),
        )
        assert _cifra(d) == ["el escrito dice $480.000 y lo objetado es $120.000"]

    def test_en_la_misma_oracion_si(self):
        d = _dictamen(
            "ESE HUS NO ACEPTA LA GLOSA TA0801 POR $120.000. LA CAUSAL SO0801, POR VALOR "
            "OBJETADO DE $ 480.000, SE CONTESTA APARTE.",
            ("SO0801", "POR VALOR OBJETADO DE $ 480.000."),
        )
        assert _cifra(d) == []


# ═══════════════════════════════════════════════════════════════════════
#  3 · Los regímenes propios, con todos sus nombres
# ═══════════════════════════════════════════════════════════════════════

ACCIDENTE = "AU0101 - ATENCION DE URGENCIAS POR ACCIDENTE DE TRANSITO - COBERTURA SOAT"


class TestLosNombresDelRegimen:
    @pytest.mark.parametrize(
        "eps, regimen",
        [
            # Con tilde, como la manda la pantalla: antes quedaba sin régimen.
            ("POLICÍA NACIONAL", "POLICÍA NACIONAL"),
            ("POLICIA NACIONAL", "POLICÍA NACIONAL"),
            # Los otros nombres del Dispensario, que el agente jurídico ya
            # trataba como Fuerzas Militares y el bloque de régimen no.
            ("DMBUG", "DISPENSARIO"),
            ("SANIDAD MILITAR", "DISPENSARIO"),
            ("EJÉRCITO NACIONAL", "DISPENSARIO"),
        ],
    )
    def test_se_reconoce(self, eps, regimen):
        from app.services.glosa_ia_prompts import regimen_propio

        assert regimen in regimen_propio(eps, "")

    def test_la_previsora_con_un_accidente_de_transito_es_el_soat(self):
        """La aseguradora del SOAT no es el Magisterio: sin la Ley 91/1989."""
        from app.services.glosa_ia_prompts import regimen_propio

        assert regimen_propio("LA PREVISORA S.A.", ACCIDENTE) == ""

    @pytest.mark.parametrize(
        "eps, glosa",
        [
            # Sin accidente de tránsito, la malla la sigue llevando al FOMAG.
            ("LA PREVISORA S.A.", "CO0801 - EL SERVICIO NO ESTA CUBIERTO"),
            # La fiduciaria del FOMAG es el Magisterio, con accidente o sin él.
            ("FIDUPREVISORA FOMAG", ACCIDENTE),
        ],
    )
    def test_el_magisterio_sigue_siendo_el_magisterio(self, eps, glosa):
        from app.services.glosa_ia_prompts import regimen_propio

        assert "MAGISTERIO" in regimen_propio(eps, glosa)

    def test_una_eps_no_tiene_regimen_propio(self):
        from app.services.glosa_ia_prompts import regimen_propio

        assert regimen_propio("NUEVA EPS", "") == ""


# ═══════════════════════════════════════════════════════════════════════
#  4 · Las plantillas que afirman soportes, con otras palabras
# ═══════════════════════════════════════════════════════════════════════


class TestAfirmaSoportes:
    @pytest.mark.parametrize(
        "texto",
        [
            "LA LECTURA CONSTA EN LA HISTORIA CLÍNICA DEL PACIENTE.",
            "LOS SOPORTES OBRAN EN EL EXPEDIENTE.",
            "LA ORDEN REPOSA EN EL ARCHIVO DEL HOSPITAL.",
            "SE ANEXAN LOS REGISTROS DE ENFERMERÍA.",
            "SE ADJUNTA LA EPICRISIS.",
        ],
    )
    def test_lo_que_prohibe_el_aviso_de_expediente_vacio(self, texto):
        from app.services.few_shot_gold import afirma_soportes

        assert afirma_soportes(texto) is True

    @pytest.mark.parametrize(
        "texto",
        [
            # El paciente remitido, no un documento.
            "EL PACIENTE FUE REMITIDO DESDE EL HOSPITAL DE BARRANCABERMEJA.",
            # Algo incorporado en el contrato o en la norma, no en el expediente.
            "EL VALOR ESTÁ INCORPORADO EN EL ANEXO TARIFARIO DEL CONTRATO.",
            "EL SERVICIO ESTÁ REGISTRADO EN LA RESOLUCIÓN 2641.",
            "CONSTA EN EL CONTRATO LA TARIFA.",
            "LA ENTIDAD NO PRECISA LA CUENTA.",
        ],
    )
    def test_lo_que_no_habla_de_un_documento_del_caso(self, texto):
        from app.services.few_shot_gold import afirma_soportes

        assert afirma_soportes(texto) is False


# ═══════════════════════════════════════════════════════════════════════
#  5 · La plantilla FA según lo que objeta la entidad
# ═══════════════════════════════════════════════════════════════════════

VALOR = " - Valor objetado: $ 10.000"


@pytest.mark.parametrize(
    "codigo, texto, no_es_de_forma",
    [
        # Cobro doble dicho de otra manera.
        ("FA2702", "FA2702 - SERVICIO YA COBRADO EN LA FACTURA ANTERIOR" + VALOR, True),
        ("FA0101", "FA0101 - DOBLE FACTURACION DEL MISMO SERVICIO" + VALOR, True),
        ("FA1905", "FA1905 - EL SERVICIO ESTA INCLUIDO EN LA ESTANCIA" + VALOR, True),
        # «CANTIDAD: 1» es un campo de la tabla; «DOBLE LUMEN», el nombre del insumo.
        ("FA0401", "FA0401 - CANTIDAD: 1 - LA FACTURA ELECTRONICA NO TIENE EL CUFE" + VALOR, False),
        ("FA0401", "FA0401 - CATETER DOBLE LUMEN - LA FACTURA NO TIENE EL CUFE" + VALOR, False),
        # «INCLUIDO EN LA BASE DE DATOS» no es un servicio incluido en otro.
        ("FA0401", "FA0401 - USUARIO NO INCLUIDO EN LA BASE DE DATOS" + VALOR, False),
        # Radicación y notificación son de forma.
        ("FA0401", "FA0401 - LA FACTURA FUE RADICADA FUERA DE TERMINOS" + VALOR, False),
        ("FA0401", "FA0401 - FACTURA NOTIFICADA EXTEMPORANEAMENTE" + VALOR, False),
    ],
)
def test_que_objeta_la_entidad(codigo, texto, no_es_de_forma):
    from app.services.few_shot_gold import objecion_fa_que_no_es_de_forma

    assert objecion_fa_que_no_es_de_forma(codigo, texto) is no_es_de_forma


# ═══════════════════════════════════════════════════════════════════════
#  6 · Las plantillas que no le sirven al caso
# ═══════════════════════════════════════════════════════════════════════


class TestLasPlantillasQueNoSirven:
    @pytest.mark.parametrize("eps", ["COOSALUD", "DISPENSARIO MEDICO", "NUEVA EPS"])
    def test_la_ta_g08_niega_el_contrato_que_la_malla_tiene(self, eps):
        """«ACUERDO TÁCITO… AUSENCIA DE PACTO»: la malla tiene el contrato,
        vigente o con el plazo vencido. Lo vencido es el plazo, no el vínculo."""
        from app.services.glosa_service import niega_un_contrato_de_la_malla

        assert niega_un_contrato_de_la_malla(_BANCO["TA-G08"], eps) is True
        assert niega_un_contrato_de_la_malla(_BANCO["TA-G01"], eps) is True

    @pytest.mark.parametrize("eps", ["SANITAS", ""])
    def test_sin_contrato_en_la_malla_no_niega_nada(self, eps):
        from app.services.glosa_service import niega_un_contrato_de_la_malla

        assert niega_un_contrato_de_la_malla(_BANCO["TA-G08"], eps) is False

    def test_el_dispensario_no_recibe_la_que_niega_el_contrato(self, banco_hus):
        from app.services.few_shot_gold import obtener_ejemplos_gold

        glosa = "TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL PACTADO" + VALOR
        # 09-10-2026 (batería 71cab92a): se mide el filtro del contrato. La TA-G01
        # afirma «CORRESPONDE EXACTAMENTE A LA TARIFA» sin cifra, y sin la cuenta
        # del motor el freno de la tarifa también la aparta: aquí el motor la pone.
        db = banco_hus()
        try:
            dispensario = obtener_ejemplos_gold(
                db,
                "DISPENSARIO MEDICO",
                "TA0201",
                texto_glosa=glosa,
                el_motor_pone_la_cuenta=True,
            )
            sin_contrato = obtener_ejemplos_gold(
                db, "SANITAS", "TA0201", texto_glosa=glosa, el_motor_pone_la_cuenta=True
            )
        finally:
            db.close()
        assert dispensario, "quedan las que no niegan el contrato"
        inicios = [e["argumento"][:80] for e in dispensario]
        assert _BANCO["TA-G01"][:80] not in inicios and _BANCO["TA-G08"][:80] not in inicios
        assert _BANCO["TA-G01"][:80] in [e["argumento"][:80] for e in sin_contrato]

    @pytest.mark.parametrize("eps", ["FOMAG", "POLICÍA NACIONAL"])
    def test_la_pantalla_y_el_lote_sin_las_de_cobertura_de_las_eps(self, banco_hus, eps):
        """`obtener_few_shot` (pantalla y lote) hace lo mismo que el banco del motor."""
        from app.api.routers.plantillas_gold import obtener_few_shot

        glosa = "CO0801 - EL SERVICIO NO ESTA CUBIERTO POR EL PLAN" + VALOR
        db = banco_hus()
        try:
            propio = obtener_few_shot(db, eps=eps, codigo_glosa="CO0801", texto_glosa=glosa)
            de_una_eps = obtener_few_shot(
                db, eps="NUEVA EPS", codigo_glosa="CO0801", texto_glosa=glosa
            )
            # `/sugerencias` (la lista para el gestor) no manda texto: sigue igual.
            sin_texto = obtener_few_shot(db, eps=eps, codigo_glosa="CO0801")
        finally:
            db.close()
        assert propio == []
        assert de_una_eps and all(p.codigo_glosa.startswith("CO-G") for p in de_una_eps)
        assert sin_texto


# ═══════════════════════════════════════════════════════════════════════
#  7 · La premisa cuando el servicio es anterior al plazo
# ═══════════════════════════════════════════════════════════════════════


class TestLaPremisaAntesDelPlazo:
    def test_no_dice_que_el_plazo_corrio(self):
        """FAMISANAR el 01-03-2026, con el contrato que empieza el 15-04-2026."""
        from app.services.malla_contractual import premisa_contractual

        p = premisa_contractual("FAMISANAR EPS", date(2026, 3, 1))
        assert "CUYO PLAZO INICIÓ EL 15/04/2026, DESPUÉS DE LA FECHA DE PRESTACIÓN" in p
        assert "NO SE NIEGA EL VÍNCULO CONTRACTUAL" in p
        assert "CORRIÓ" not in p and "ADICIÓN" not in p

    def test_dentro_del_plazo_sigue_como_antes(self):
        from app.services.malla_contractual import premisa_contractual

        p = premisa_contractual("FAMISANAR EPS", date(2026, 9, 15))
        assert "INICIÓ" not in p and "S13103104958" in p


# ═══════════════════════════════════════════════════════════════════════
#  8 · El párrafo de tarifa
# ═══════════════════════════════════════════════════════════════════════

PARRAFO = "EN CUANTO A LA OBJECIÓN TARIFARIA: X."


class TestDondeVaElParrafo:
    @pytest.mark.parametrize(
        "escrito, esperado",
        [
            # Una petición con otra forma.
            (
                "ESE HUS NO ACEPTA LA GLOSA. LA ENTIDAD NO SUSTENTA. SE SOLICITA A COOSALUD EL "
                "RETIRO DE LA GLOSA Y EL PAGO.",
                "LA ENTIDAD NO SUSTENTA. {P} SE SOLICITA A COOSALUD",
            ),
            # Una lista numerada: el «2.» es de la petición.
            (
                "ESE HUS NO ACEPTA LA GLOSA. 1. LO PRIMERO. 2. SE SOLICITA EL LEVANTAMIENTO DE LA "
                "GLOSA Y EL PAGO ÍNTEGRO.",
                "1. LO PRIMERO. {P} 2. SE SOLICITA",
            ),
            # El número de un artículo sí cierra la oración.
            (
                "ESE HUS NO ACEPTA LA GLOSA CONFORME AL ARTÍCULO 12. SE SOLICITA EL "
                "LEVANTAMIENTO DE LA GLOSA.",
                "ARTÍCULO 12. {P} SE SOLICITA",
            ),
            # «ETC.» justo antes de la petición la cierra.
            (
                "ESE HUS NO ACEPTA LA GLOSA POR LOS MOTIVOS EXPUESTOS, ETC. SE SOLICITA EL "
                "LEVANTAMIENTO DE LA GLOSA.",
                "EXPUESTOS, ETC. {P} SE SOLICITA",
            ),
            # «ETC.» a mitad de oración no la cierra.
            (
                "ESE HUS NO ACEPTA LA GLOSA. SE COBRARON INSUMOS (GASAS, ETC.) Y SE SOLICITA EL "
                "LEVANTAMIENTO DE LA GLOSA.",
                "NO ACEPTA LA GLOSA. {P} SE COBRARON INSUMOS (GASAS, ETC.) Y SE SOLICITA",
            ),
            # Después de la comilla o el paréntesis que cierra, no dentro.
            (
                "ESE HUS NO ACEPTA LA GLOSA, PUES LA NORMA DICE «EL PAGO ES INTEGRAL.» SE "
                "SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
                "«EL PAGO ES INTEGRAL.» {P} SE SOLICITA",
            ),
            (
                "ESE HUS NO ACEPTA LA GLOSA (VER ANEXO 1.) SE SOLICITA EL LEVANTAMIENTO DE LA "
                "GLOSA.",
                "(VER ANEXO 1.) {P} SE SOLICITA",
            ),
            # El conector va con la petición.
            (
                "ESE HUS NO ACEPTA LA GLOSA. EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO "
                "DE LA GLOSA.",
                "NO ACEPTA LA GLOSA. {P} EN ESE ORDEN DE IDEAS, SE SOLICITA",
            ),
        ],
    )
    def test_antes_de_la_peticion(self, escrito, esperado):
        from app.services.glosa_service import _antes_de_la_peticion

        assert esperado.format(P=PARRAFO) in _antes_de_la_peticion(escrito, PARRAFO)

    def test_la_peticion_en_la_primera_oracion(self):
        """No puede quedar antes de «ESE HUS NO ACEPTA…»: va al final."""
        from app.services.glosa_service import _antes_de_la_peticion

        escrito = "ESE HUS NO ACEPTA LA GLOSA Y SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        assert _antes_de_la_peticion(escrito, PARRAFO) == escrito + " " + PARRAFO


def _parrafo(glosa: str, eps: str, valor: str, codigo: str, fecha=date(2026, 9, 15)) -> str:
    from app.services.glosa_ia_prompts import get_contrato
    from app.services.glosa_service import _parrafo_tarifario_determinista

    return _parrafo_tarifario_determinista(
        glosa, get_contrato(eps, fecha), valor, eps=eps, fecha_hecho=fecha, codigo=codigo
    )


class TestElParrafoDeTarifa:
    def test_sin_cifra_no_pide_el_desglose_de_cero_pesos(self):
        p = _parrafo(
            "TA0201 - DIFERENCIA CON EL VALOR PACTADO - VALOR OBJETADO: $ 0.00",
            "COOSALUD",
            "$ 0.00",
            "TA0201",
        )
        assert p.startswith("EN CUANTO A LA OBJECIÓN TARIFARIA:")
        assert "DESGLOSE" not in p and "$ 0.00" not in p

    def test_otra_causal_con_un_valor_unitario_no_recibe_el_tope(self):
        """FA0701 «VALOR UNITARIO $ 38.000» es de cantidades, no de un tope."""
        p = _parrafo(
            "FA0701 - SE FACTURAN 3 UNIDADES, VALOR UNITARIO $ 38.000, EL RIPS REGISTRA 2",
            "COOSALUD",
            "$ 38.000",
            "FA0701",
        )
        assert p == ""

    def test_otra_causal_con_un_tope_de_verdad_si(self):
        p = _parrafo(
            "FA0701 - EL VALOR UNITARIO SUPERA EL TOPE CONTRACTUAL",
            "COOSALUD",
            "$ 38.000",
            "FA0701",
        )
        assert "EL TOPE QUE ALEGA" in p

    @pytest.mark.parametrize(
        "eps, fecha",
        [
            # El 440-DIGSA venció el 30-07-2026: ese día no había tarifa pactada.
            ("DISPENSARIO MEDICO", date(2026, 9, 15)),
            # Sin la fecha del servicio no se sabe cuál contrato regía.
            ("COOSALUD", None),
        ],
    )
    def test_sin_contrato_que_rija_ese_dia_no_afirma_la_tarifa(self, eps, fecha):
        p = _parrafo(
            "TA0201 - DIFERENCIA CON EL VALOR PACTADO - VALOR OBJETADO: $ 6.300",
            eps,
            "$ 6.300",
            "TA0201",
            fecha=fecha,
        )
        assert p == ""


# ═══════════════════════════════════════════════════════════════════════
#  9 · La red de los contratos inventados
# ═══════════════════════════════════════════════════════════════════════


class TestLaRedDeContratos:
    @pytest.mark.parametrize(
        "escrito, queda",
        [
            ("EXISTE EL CONTRATO 999-2026 CON LA ENTIDAD.", "EXISTE EL CONTRATO VIGENTE"),
            ("CONFORME AL CONTRATO 999-2026, SE PAGA.", "CONFORME AL CONTRATO VIGENTE"),
            ("SEGÚN CONTRATO 999-2026 SE PAGA.", "SEGÚN EL CONTRATO VIGENTE"),
        ],
    )
    def test_sin_repetir_el_articulo(self, escrito, queda):
        from app.services.glosa_service import _neutralizar_contratos_inventados

        limpio = _neutralizar_contratos_inventados(escrito, eps="NUEVA EPS")
        assert queda in limpio and "999-2026" not in limpio
        assert "EL EL" not in limpio and "AL EL" not in limpio

    def test_un_contrato_de_la_malla_no_es_inventado(self):
        """El de NUEVA EPS, con el plazo vencido, sale en la premisa del 16-09."""
        from app.services.glosa_service import _neutralizar_contratos_inventados

        escrito = "EL CONTRATO 02-01-06-00077-2017 SE SUSCRIBIÓ CON LA ENTIDAD."
        assert _neutralizar_contratos_inventados(escrito, eps="NUEVA EPS") == escrito
