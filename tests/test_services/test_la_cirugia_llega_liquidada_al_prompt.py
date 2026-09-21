"""En una glosa de tarifa gana quien hace la cuenta.

15-09-2026, mesa de pruebas, tanda 2. Los cinco dictámenes de TARIFAS se
ratificaron y el defecto era el mismo en los cinco: **ni una sola cifra**.
Ninguno decía cuánto vale la UVB, ni cuántas UVB vale el procedimiento, ni la
multiplicación. Los cinco afirmaban que el valor «se ajusta» o «corresponde
exactamente», y ninguno lo demostraba.

Se midió por qué, en vez de suponerlo: para un CUPS quirúrgico el contexto de
tarifa que se le inyecta a la IA salía **VACÍO —cero caracteres—**, porque el
tarifario SOAT está indexado por código SOAT y una cirugía no tiene uno solo:
tiene CINCO componentes de su grupo quirúrgico. La IA se sentaba a escribir sin
un número, y escribía retórica.

Lo más duro: el hospital YA tenía la calculadora (`liquidador_cirugias`). Su
único usuario en todo el programa era la pantalla manual de liquidación — el
análisis de glosas no la llamaba nunca.
"""

from __future__ import annotations

import pytest

from app.services.liquidador_cirugias import es_cirugia_por_grupo, liquidar_cirugia
from app.services.tarifas_oficiales import buscar_tarifa_soat_2026, contexto_tarifa_oficial

# Los dos CUPS de la tanda que se ratificó.
CESAREA = "740001"
PARTO = "735301"


class TestElHuecoQueSeTapo:
    def test_una_cirugia_no_tiene_tarifa_soat_por_cups(self):
        """La causa raíz: por eso el contexto salía vacío."""
        assert buscar_tarifa_soat_2026(PARTO) is None
        assert buscar_tarifa_soat_2026(CESAREA) is None

    def test_pero_si_se_reconocen_como_cirugia_por_grupo(self):
        assert es_cirugia_por_grupo(PARTO)
        assert es_cirugia_por_grupo(CESAREA)


class TestLaIaYaRecibeLaCuentaHecha:
    @pytest.mark.parametrize("cups", [PARTO, CESAREA])
    def test_el_contexto_ya_no_llega_vacio(self, cups):
        assert contexto_tarifa_oficial(cups).strip(), f"la IA sigue sin números para {cups}"

    @pytest.mark.parametrize("cups", [PARTO, CESAREA])
    def test_trae_el_grupo_las_uvb_y_el_total(self, cups):
        ctx = contexto_tarifa_oficial(cups)
        liq = liquidar_cirugia(cups)
        assert "grupo quirúrgico" in ctx
        assert str(liq["grupo"]) in ctx
        assert str(liq["total_uvb"]) in ctx, "falta el total en UVB"
        assert f"{liq['total_pesos']:,.0f}".replace(",", ".") in ctx, "falta el total en pesos"

    @pytest.mark.parametrize("cups", [PARTO, CESAREA])
    def test_trae_los_cinco_componentes_con_su_codigo_soat(self, cups):
        ctx = contexto_tarifa_oficial(cups)
        for linea in liquidar_cirugia(cups)["lineas"]:
            assert linea["codigo_soat"] in ctx, linea["concepto"]

    def test_liquida_a_soat_pleno_que_es_lo_que_rige_sin_contrato(self):
        ctx = contexto_tarifa_oficial(PARTO)
        assert "SOAT PLENO" in ctx
        pleno = liquidar_cirugia(PARTO, pct=0)["total_pesos"]
        assert f"{pleno:,.0f}".replace(",", ".") in ctx

    def test_le_dice_a_la_ia_que_use_las_cifras_y_no_la_retorica(self):
        """La frase «corresponde exactamente» sin cuenta es lo que tumbó los
        cinco dictámenes de la tanda 2."""
        ctx = contexto_tarifa_oficial(PARTO)
        assert "USA ESTAS CIFRAS" in ctx
        assert "corresponde exactamente" in ctx  # va como prohibición expresa


class TestNoSeRompeLoQueYaFuncionaba:
    def test_un_examen_de_laboratorio_sigue_igual(self):
        """903866 sí está en la tarifa propia del HUS: ese camino no se toca."""
        ctx = contexto_tarifa_oficial("903866")
        assert "TARIFA PROPIA HUS" in ctx
        assert "LIQUIDACIÓN SOAT DE LA CIRUGÍA" not in ctx

    def test_un_cups_que_no_existe_no_rompe_ni_inventa(self):
        assert contexto_tarifa_oficial("000000") == ""
        assert contexto_tarifa_oficial("") == ""

    def test_si_hay_tarifa_soat_directa_no_se_liquida_como_cirugia(self):
        """El bloque de cirugía es un respaldo, no un atajo: solo entra cuando
        el CUPS no tiene tarifa SOAT propia."""
        for cups in ("735301", "740001"):
            if buscar_tarifa_soat_2026(cups):
                pytest.skip("este CUPS ya tiene tarifa directa")
        ctx = contexto_tarifa_oficial(PARTO)
        assert ctx.count("LIQUIDACIÓN SOAT DE LA CIRUGÍA") == 1


# ─── El freno: una glosa de tarifa sin una sola cifra no se radica ───────────


class TestLaGlosaDeTarifaSinCuentaNoSale:
    """El motor ya sabía frenar un dictamen (`_MARCAS_DE_BLOQUEO`). Lo que
    faltaba era la marca para el defecto que mató los cinco de la tanda 2:
    afirmar que el valor «se ajusta» sin escribir un número.

    La red es estrecha a propósito, porque esta marca BLOQUEA y una alarma en
    falso sobre un papel que se radica ante la EPS es peor que no revisar.
    """

    def test_la_marca_esta_en_la_lista_que_bloquea(self):
        from app.services.glosa_service import _MARCAS_DE_BLOQUEO

        assert any("NO TRAE UNA SOLA CIFRA" in marca for marca, _ in _MARCAS_DE_BLOQUEO)

    def test_el_peor_dictamen_de_la_tanda_2_habria_quedado_frenado(self):
        """La #2959: decía «SOAT UVB VIGENTE» —que es el NOMBRE de la tarifa,
        no una cuenta— y salió sin un solo aviso."""
        from app.services.glosa_service import _glosa_de_tarifa_sin_una_cifra

        assert _glosa_de_tarifa_sin_una_cifra(
            "ESE HUS NO ACEPTA GLOSA TA5801 POR DIFERENCIA TARIFARIA, RESPECTO DEL "
            "PROCEDIMIENTO FACTURADO POR UN VALOR OBJETADO DE $ 1.042.000, EL CUAL SE "
            "AJUSTA A LA TARIFA SOAT UVB VIGENTE MENOS EL CINCO POR CIENTO.",
            "TA5801",
        )

    def test_con_la_cuenta_hecha_pasa(self):
        from app.services.glosa_service import _glosa_de_tarifa_sin_una_cifra

        assert not _glosa_de_tarifa_sin_una_cifra(
            "EL CUPS 735301 ES GRUPO QUIRÚRGICO 7: 163,87 UVB QUE A $12.110 ARROJAN "
            "$1.984.500 A SOAT PLENO. SE FACTURARON $1.510.500, POR DEBAJO DEL MANUAL.",
            "TA5801",
        )

    def test_comparar_dos_montos_tambien_es_hacer_la_cuenta(self):
        from app.services.glosa_service import _glosa_de_tarifa_sin_una_cifra

        assert not _glosa_de_tarifa_sin_una_cifra(
            "EL VALOR FACTURADO DE $418.400 POR DÍA CORRESPONDE A LA TARIFA DEL CÓDIGO "
            "38133, FRENTE A LOS $376.900 QUE RECONOCE LA ENTIDAD.",
            "TA0101",
        )

    @pytest.mark.parametrize(
        "texto,codigo",
        [
            # No afirma tarifa: discute el término. No es asunto de esta red.
            (
                "LA GLOSA SE FORMULÓ DE MANERA EXTEMPORÁNEA POR FUERA DE LOS 30 DÍAS "
                "HÁBILES DEL ARTÍCULO 23 DEL DECRETO 4747 DE 2007.",
                "TA5801",
            ),
            # Misma frase, pero la causal no es de tarifa.
            ("EL VALOR LIQUIDADO CORRESPONDE A LA TARIFA DEL MANUAL SOAT VIGENTE.", "SO0601"),
            ("EL VALOR LIQUIDADO CORRESPONDE A LA TARIFA DEL MANUAL SOAT VIGENTE.", "FA5701"),
            # Sin código y sin texto.
            ("EL VALOR CORRESPONDE A LA TARIFA PACTADA.", ""),
            ("", "TA5801"),
        ],
    )
    def test_no_frena_lo_que_no_le_toca(self, texto, codigo):
        from app.services.glosa_service import _glosa_de_tarifa_sin_una_cifra

        assert not _glosa_de_tarifa_sin_una_cifra(texto, codigo)

    def test_el_motivo_le_dice_al_gestor_que_hacer(self):
        from app.services.glosa_service import _glosa_de_tarifa_sin_una_cifra

        motivo = _glosa_de_tarifa_sin_una_cifra(
            "EL VALOR LIQUIDADO CORRESPONDE A LA TARIFA DEL MANUAL SOAT VIGENTE.",
            "TA5801",
        )
        assert "UVB" in motivo and "Agregue la cuenta" in motivo
