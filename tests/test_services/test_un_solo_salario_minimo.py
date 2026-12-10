"""P-100 y P-104: un solo salario mínimo en el motor, con su decreto (G-73, 09-12-2026).

Yesid: «R: de acuerdo con las 54. Hágalas con su prueba y en PR en borrador».
- P-100: «Claude coteja el SMLV 2026 con el decreto que lo fijó y deja una sola cifra en
  todo el motor, con su fuente; las de $47.450 y $1.423.500 quedan como de 2025».
- P-104: «Que el escrito diga que el valor sale de la Res. 124/2026, sin mostrar la
  multiplicación».

Cotejado el 09-12-2026 en el normograma oficial de la Supersalud: el SMLMV 2026 es
$1.750.905 (Decreto 1469 de 2025; el Decreto 0159 de 2026 lo fijó transitoriamente en el
mismo valor). El de 2025, $1.423.500 (Decreto 1572 de 2024). El decreto no fija el
diario: es el mensual entre 30. 1.750.905 / 30 = 58.363,50, que al peso es $58.364. El
motor le enseñaba a la IA $58.375, sacado de los ejemplos redondeados de la Res. 124/2026.
"""

from __future__ import annotations

from app.services import uvb


class TestLaCifraDelDecreto:
    def test_el_mensual_de_cada_anio(self):
        assert uvb.SMLMV_POR_VIGENCIA == {2025: 1_423_500, 2026: 1_750_905}

    def test_cada_anio_con_su_decreto(self):
        assert "Decreto 1572 de 2024" in uvb.FUENTE_SMLMV_POR_VIGENCIA[2025]
        assert "Decreto 1469 de 2025" in uvb.FUENTE_SMLMV_POR_VIGENCIA[2026]
        assert "0159 de 2026" in uvb.FUENTE_SMLMV_POR_VIGENCIA[2026]

    def test_el_diario_es_el_mensual_entre_30_al_peso(self):
        assert uvb.SMDLV_2026 == 58_364  # 58.363,50 → con el medio hacia arriba
        assert uvb.SMDLV_2025 == 47_450  # exacto
        assert uvb.valor_smdlv_vigente(2026) == 58_364

    def test_las_tarifas_propias_siguen_siendo_solo_de_2026(self):
        # Las resoluciones del HUS que tiene el motor son de 2026 (054 y 124).
        assert uvb.SMDLV_POR_VIGENCIA == {2026: 58_364}

    def test_quemados_lee_la_misma_cifra(self):
        from app.services import soat_pleno_reconocido

        assert soat_pleno_reconocido.SMLMV is uvb.SMLMV_POR_VIGENCIA


class TestLaListaDeCifras:
    def test_las_de_2025_ya_no_dicen_2026(self):
        import inspect

        import app.services.glosa_service as gs

        fuente = inspect.getsource(gs)
        i = fuente.index("_DIGITOS_CONSTANTES_LEGITIMOS: frozenset[str] = frozenset(")
        lista = fuente[i : fuente.index("\n)\n", i)]
        assert '"1423500",  # SMLV 2026' not in lista
        assert '"47450",  # 2026' not in lista

    def test_la_red_respeta_el_salario_de_cada_anio(self):
        from app.services.glosa_service import _DIGITOS_CONSTANTES_LEGITIMOS as D

        assert {"1423500", "1750905", "47450", "58364", "5836350"} <= D
        assert "58375" not in D


class TestElEscritoCitaLaResolucion:
    def test_el_prompt_no_ensena_la_multiplicacion(self):
        from app.services.glosa_ia_prompts import SYSTEM_BASE

        assert "SMDLV 2026 ≈" not in SYSTEM_BASE
        assert "NO escribas la multiplicación del factor por el SMDLV" in SYSTEM_BASE
        assert "di que el valor sale de la resolución" in SYSTEM_BASE

    def test_el_agente_tarifario_tampoco(self):
        from app.services.multi_agente import agente_tarifario

        r = agente_tarifario("PROPIA HUS", valor_pactado=500_000.0, valor_facturado=500_000.0)
        texto = str(r)
        assert "FACTOR × SMDLV" not in texto
        assert "sin escribir la multiplicación por el SMDLV" in texto

    def test_el_marco_de_las_tarifas_propias(self):
        assert "FACTOR × SMDLV" not in uvb.MARCO_TARIFAS_PROPIAS_HUS
        assert "sin escribir la multiplicación" in uvb.MARCO_TARIFAS_PROPIAS_HUS


class TestLaFraseSinVerificarDelConsejoDeEstado:
    """P-49 (G-73, 09-12-2026). Yesid: «R: de acuerdo con las 54». Quedó: «Quitar la frase
    literal de las dos hasta tener el texto; se puede seguir nombrando la sentencia sin
    comillas». La del Consejo de Estado (Rad. 2018-00154) no sale en ninguna búsqueda
    pública: la IA la recibía entre comillas y el revisor de citas la daba por buena."""

    FRASE = "configura un levantamiento tácito de la glosa"

    def test_el_corpus_ya_no_trae_la_frase(self):
        from app.services.normativa_completa import JURISPRUDENCIA

        ce = JURISPRUDENCIA["CONSEJO_ESTADO_2018_00154"]
        assert "ratio_literal" not in ce
        assert ce["verificada"] is False
        assert ce["nombre"] == "Consejo de Estado, Sec. Tercera, Rad. 2018-00154"
        t313 = JURISPRUDENCIA["SENTENCIA T-313 DE 2007"]
        assert "ratio_literal" not in t313 and t313["verificada"] is False

    def test_el_revisor_de_citas_ya_no_la_tiene_como_fuente(self):
        from app.services.citation_verifier import _fuentes_del_corpus
        from app.services.normativa_completa import JURISPRUDENCIA

        fuentes = _fuentes_del_corpus(JURISPRUDENCIA, None)
        assert not any(self.FRASE in texto for _, _, texto in fuentes)
