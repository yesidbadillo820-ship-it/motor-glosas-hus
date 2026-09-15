"""La limpieza de placeholders se estaba comiendo el «DE» de todo «DE LA».

15-09-2026 (lote de 22 conceptos de la factura HUS0000549506). Varios dictámenes
salieron sin la preposición:

    «SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO LA GLOSA»
    «LA AFIRMACION LA AUDITORIA DE QUE EL VALOR FACTURADO ES SUPERIOR»
    «EL VALOR LA TARIFA SE DETERMINA CON BASE EN EL SALARIO MINIMO»
    «EN EL ART. 10 LA RESOLUCION 3100 DE 2019»
    «el anexo 1 la resolucion 1885 de 2024»   ← hasta en la tabla de soportes

La causa: la limpieza que quita el artículo sobrante después de un conector
(«CUYO X» → «CUYO el código» → «el código») corría con IGNORECASE, así que
«DE LA» entraba como conector «DE» + artículo «LA» y el reemplazo dejaba «LA».

El arreglo es la firma real del defecto: el conector viene del esqueleto en
MAYÚSCULA y el artículo lo inyecta la red en minúscula. Se exige esa
combinación, así que ni «DE LA GLOSA» (todo mayúscula, de la IA) ni «de la
resolución» (todo minúscula, de la tabla de soportes) se tocan.
"""

import re
from pathlib import Path

from app.services.glosa_service import _neutralizar_placeholders_template

FUENTE = Path("app/services/glosa_service.py").read_text(encoding="utf-8")
_PAT = re.compile(
    r"\b(CUYO|CUYA|EN\s+EL|EN\s+LA|AL|A\s+LA|DEL?|DE\s+LA|PARA\s+EL|"
    r"PARA\s+LA|CON\s+EL|CON\s+LA)\s+(el|la|del|de\s+la)\s+"
)


def _limpiar(texto: str) -> str:
    """La regla tal como quedó en el código, aislada para poder probarla sola."""
    return _PAT.sub(r"\2 ", texto)


class TestElDeDelEscritoNoSeToca:
    def test_los_cuatro_casos_reales_del_lote(self):
        for frase in (
            "SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO.",
            "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL VALOR FACTURADO ES SUPERIOR NO SE AJUSTA.",
            "EL VALOR DE LA TARIFA SE DETERMINA CON BASE EN EL SALARIO MÍNIMO LEGAL VIGENTE.",
            "EN EL ART. 10 DE LA RESOLUCIÓN 3100 DE 2019 SE SEÑALA LA TABLA DE EQUIVALENCIAS.",
        ):
            assert _limpiar(frase) == frase, frase

    def test_tampoco_en_minuscula(self):
        """La tabla de soportes va en minúscula y también salió mutilada."""
        frase = "Res. 2284/2023 Anexo 1 (sust. Res. 1885/2024); el anexo 1 de la resolución 1885 de 2024"
        assert _limpiar(frase) == frase

    def test_ni_el_marco_legal_de_los_soportes(self):
        frase = "Res. 3047/2008 Anexo 5 si el servicio es anterior al 01-04-2026"
        assert _limpiar(frase) == frase


class TestLoQueLaRedSiTieneQueLimpiar:
    """El remiendo de la propia red: conector en MAYÚSCULA + artículo en minúscula."""

    def test_el_caso_original_cuyo(self):
        assert _limpiar("RESPECTO DEL PROCEDIMIENTO CUYO el código facturado SEGÚN HC") == (
            "RESPECTO DEL PROCEDIMIENTO el código facturado SEGÚN HC"
        )

    def test_para_el_el(self):
        assert _limpiar("PARA EL el procedimiento facturado") == "el procedimiento facturado"

    def test_al_el(self):
        assert _limpiar("AL el medicamento facturado") == "el medicamento facturado"


class TestLaRedSigueEnchufada:
    def test_la_funcion_no_revienta_con_texto_normal(self):
        texto = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        assert _neutralizar_placeholders_template(texto) == texto

    def test_ya_no_corre_con_ignorecase(self):
        """Si alguien le devuelve el IGNORECASE, el «DE» vuelve a desaparecer."""
        i = FUENTE.index('r"\\2 ",\n            resultado,\n        )')
        bloque = FUENTE[i - 700 : i + 60]
        assert "PARA\\s+LA|CON\\s+EL|CON\\s+LA)" in bloque
        assert "flags=re.IGNORECASE" not in bloque.split("PARA\\s+LA")[-1]
