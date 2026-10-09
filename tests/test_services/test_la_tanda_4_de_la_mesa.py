"""Los dos defectos que sacó la cuarta tanda de la mesa de pruebas.

15-09-2026. Se repitieron las tres glosas de la tanda anterior y salieron dos
defectos de raíz, los dos caros:

  1. La cesárea volvió a salir sin una sola cifra aunque el liquidador de
     cirugías ya existía y funcionaba. El motor le preguntaba al tarifario por
     el número equivocado: tomaba el PRIMER número del texto, que en el formato
     de FAMISANAR es el radicado de la entidad, no el CUPS.

  2. Las seis respuestas de las dos tandas salieron con un «SOBRE» colgado
     («...EN LA EPICRISIS SOBRE, IMPUTADA POR FAMISANAR EPS...»). El esqueleto
     del prompt pedía «SOBRE EL CÓDIGO [CÓDIGO]» y la red que saca la causal del
     cuerpo borraba el código dejando la preposición sola.
"""

from app.services.glosa_service import _quitar_causal_propia_del_cuerpo
from app.services.tarifas_oficiales import (
    contexto_de_los_cups_del_texto,
    contexto_tarifa_oficial,
)

GLOSA_CESAREA = (
    "TA5801 1440278 Los cargos por procedimientos quirúrgicos o intervencionistas "
    "que vienen relacionados o justificados en los soportes de cobro presentan "
    "diferencias con los valores pactados o establecidos por la norma 740001 "
    "CESAREA SEGMENTARIA TRANSPERITONEAL $ 1.980.300 733101 - SALA DE PARTOS"
)


class TestElTarifarioSeConsultaConElCupsYNoConElRadicado:
    def test_el_radicado_no_existe_en_el_catalogo(self):
        """1440278 es el radicado de FAMISANAR: preguntarle al tarifario por él
        devuelve vacío, y por eso la IA se quedaba sin cifras."""
        assert not contexto_tarifa_oficial("1440278")

    def test_el_cups_de_la_cesarea_si_existe(self):
        assert contexto_tarifa_oficial("740001")

    def test_ahora_la_liquidacion_llega_igual(self):
        ctx = contexto_de_los_cups_del_texto(GLOSA_CESAREA)
        assert "740001" in ctx
        assert "grupo quirúrgico 8" in ctx
        assert "180.12 UVB" in ctx
        assert "$2.181.300" in ctx

    def test_no_se_inventa_nada_cuando_ningun_codigo_existe(self):
        texto = "SO0101 1418936 falta la epicrisis 105M01 INTERNACION NEONATAL $ 4.638.000"
        assert contexto_de_los_cups_del_texto(texto) == ""

    def test_si_hay_varios_codigos_reconocidos_van_todos(self):
        """Elegir por la IA sería adivinar (regla 6): se le dan los dos datos."""
        ctx = contexto_de_los_cups_del_texto("740001 CESAREA y tambien 735301 PARTO")
        assert "740001" in ctx and "735301" in ctx
        assert "CÓDIGOS QUE EL CATÁLOGO RECONOCE" in ctx

    def test_esta_enchufado_en_el_prompt_de_tarifas(self):
        from pathlib import Path

        fuente = Path("app/services/glosa_service.py").read_text(encoding="utf-8")
        # 09-10-2026: `texto_ia` es la glosa entera, o el tramo del código
        # principal cuando los demás códigos tienen su propia sección.
        assert "contexto_de_los_cups_del_texto(texto_ia)" in fuente
        assert 'm_cups = _re_ta.search(r"\\b(\\d{4,7}[A-Z]?\\d*)\\b", texto_base)' not in fuente


class TestLaPreposicionSeVaConElCodigo:
    def test_el_caso_de_la_epicrisis(self):
        salio = (
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN "
            "LA EPICRISIS SOBRE EL CÓDIGO SO0101, IMPUTADA POR FAMISANAR EPS."
        )
        assert _quitar_causal_propia_del_cuerpo(salio, "SO0101") == (
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN "
            "LA EPICRISIS, IMPUTADA POR FAMISANAR EPS."
        )

    def test_el_caso_de_la_microguia(self):
        salio = (
            "ESE HUS NO ACEPTA LA GLOSA POR CONCEPTO DE FALTA DE LISTA DE PRECIOS "
            "SOBRE EL CÓDIGO SO4201 INTERPUESTA POR DISPENSARIO MEDICO."
        )
        assert "SOBRE" not in _quitar_causal_propia_del_cuerpo(salio, "SO4201")

    def test_tambien_sin_la_palabra_codigo(self):
        salio = "ESE HUS NO ACEPTA LA GLOSA POR DIFERENCIA TARIFARIA SOBRE TA5801, APLICADA POR."
        assert "SOBRE" not in _quitar_causal_propia_del_cuerpo(salio, "TA5801")

    def test_las_otras_preposiciones_de_presentacion(self):
        for prep in ("RESPECTO DEL CÓDIGO", "EN RELACIÓN CON EL CÓDIGO", "FRENTE A"):
            salio = f"NO SE ACEPTA LA GLOSA POR TARIFA {prep} TA5801, APLICADA POR LA EPS."
            limpio = _quitar_causal_propia_del_cuerpo(salio, "TA5801")
            assert "TA5801" not in limpio, prep
            assert limpio.startswith("NO SE ACEPTA LA GLOSA POR TARIFA,"), limpio

    def test_el_codigo_pegado_a_la_palabra_glosa_se_respeta(self):
        """Ahí el código está bien usado: es la forma que pide el prompt nuevo."""
        bueno = "ESE HUS NO ACEPTA LA GLOSA TA5801 POR CONCEPTO DE DIFERENCIA TARIFARIA."
        assert _quitar_causal_propia_del_cuerpo(bueno, "TA5801") == bueno

    def test_sigue_sacando_la_causal_disfrazada_de_procedimiento(self):
        """El defecto original de agosto no se puede ablandar."""
        salio = "EL PROCEDIMIENTO OSTEOSÍNTESIS DE FÉMUR (código CL4506) SE PRESTÓ."
        assert _quitar_causal_propia_del_cuerpo(salio, "CL4506") == (
            "EL PROCEDIMIENTO OSTEOSÍNTESIS DE FÉMUR SE PRESTÓ."
        )


class TestElPromptYaNoPideLaFormaQueSeBorra:
    def test_el_esqueleto_pone_el_codigo_pegado_a_glosa(self):
        from pathlib import Path

        fuente = Path("app/services/glosa_ia_prompts.py").read_text(encoding="utf-8")
        assert "ESE HUS NO ACEPTA LA GLOSA [CÓDIGO] POR CONCEPTO DE [TIPO]," in fuente

    def test_ya_no_se_pide_sobre_el_codigo(self):
        from pathlib import Path

        fuente = Path("app/services/glosa_ia_prompts.py").read_text(encoding="utf-8")
        assert "POR CONCEPTO DE [TIPO] SOBRE EL CÓDIGO" not in fuente
        assert "POR CONCEPTO DE [TIPO] SOBRE EL CODIGO" not in fuente
