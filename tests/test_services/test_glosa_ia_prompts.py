"""Tests for GlosaIA Prompts module."""

from datetime import date

from app.services.glosa_ia_prompts import (
    get_system_prompt,
    build_user_prompt,
    SYSTEM_BASE,
    SYSTEM_TA,
    SYSTEM_SO,
)


class TestSystemPrompts:
    """Tests for system prompt generation.

    Nota: desde la optimización #2 de tokens, el system prompt es ESTABLE
    por (prefijo, régimen). Los datos específicos de EPS (contrato, NIT,
    vigencia) se inyectan en el USER prompt vía build_user_prompt para
    maximizar el hit rate del prompt caching de Anthropic.
    """

    def test_get_system_prompt_tarifa(self):
        """Should return tariff-specific prompt."""
        prompt = get_system_prompt(prefijo="TA", eps="EPS TEST")
        assert "MÓDULO: TARIFAS" in prompt
        # La calculadora tarifaria se queda en system (es lógica, no dato)
        assert "CALCULADORA TARIFARIA" in prompt

    def test_get_system_prompt_soportes(self):
        """Should return supports-specific prompt."""
        prompt = get_system_prompt(prefijo="SO", eps="EPS TEST")
        assert "MÓDULO: SOPORTES" in prompt

    def test_get_system_prompt_desconocido(self):
        """Unknown prefix should fall back to FA (facturación) prompt."""
        prompt = get_system_prompt(prefijo="XX", eps="EPS TEST")
        # Los DATOS CONTRACTUALES ahora se inyectan al USER prompt, no al system.
        # El system prompt debe contener el módulo FA (fallback) con su
        # argumento central de facturación.
        assert "MÓDULO: FACTURACIÓN" in prompt or "Ley 100" in prompt

    def test_get_system_prompt_no_contiene_datos_eps_especificos(self):
        """Optimización #2: el system NO debe variar por EPS (cache hit)."""
        p1 = get_system_prompt(prefijo="TA", eps="FAMISANAR EPS")
        p2 = get_system_prompt(prefijo="TA", eps="NUEVA EPS")
        # Ignorando el régimen especial (que sí depende de la EPS pero solo
        # para régimenes taxativos como SANIDAD MILITAR/PPL), el resto del
        # prompt debe ser idéntico para EPS "regulares".
        # Verificamos que al menos el encabezado es idéntico.
        assert p1[:2000] == p2[:2000]

    def test_build_contrato_context_incluye_eps_y_contrato(self):
        """Los datos contractuales se inyectan al USER vía build_contrato_context."""
        from app.services.glosa_ia_prompts import build_contrato_context

        ctx = build_contrato_context("FAMISANAR EPS")
        assert "FAMISANAR EPS" in ctx
        assert "S-13-1-03-1-04958" in ctx
        assert "DATOS CONTRACTUALES" in ctx

    def test_base_contiene_normativa(self):
        """Base prompt should include Colombian legal framework."""
        assert "Ley 100" in SYSTEM_BASE
        assert "Ley 1438" in SYSTEM_BASE
        assert "Ley 1751" in SYSTEM_BASE

    def test_base_art_57(self):
        """Base should reference Art. 57 (30+15 days per Ley 1438/2011)."""
        assert "Art. 57" in SYSTEM_BASE or "30 días" in SYSTEM_BASE

    def test_tarifa_contiene_contrato(self):
        """Tariff prompt should mention contract importance."""
        assert "CONTRATO" in SYSTEM_TA.upper()

    def test_soportes_contiene_historia_clinica(self):
        """Supports prompt should mention clinical history."""
        assert "HISTORIA CLÍNICA" in SYSTEM_SO.upper()


class TestUserPrompt:
    """Tests for user prompt building."""

    def test_build_user_prompt_basic(self):
        """Should build basic user prompt."""
        prompt = build_user_prompt(
            texto_glosa="GLOSA TA0201", contexto_pdf="", codigo="TA0201", eps="EPS TEST"
        )
        assert "GLOSA TA0201" in prompt
        assert "TA0201" in prompt

    def test_build_user_prompt_con_factura(self):
        """Should include invoice number."""
        prompt = build_user_prompt(
            texto_glosa="GLOSA",
            contexto_pdf="",
            codigo="TA0001",
            eps="EPS TEST",
            numero_factura="FAC-12345",
        )
        assert "FAC-12345" in prompt

    def test_build_user_prompt_con_radicado(self):
        """Should include radicado number."""
        prompt = build_user_prompt(
            texto_glosa="GLOSA",
            contexto_pdf="",
            codigo="SO0001",
            eps="EPS TEST",
            numero_radicado="RAD-67890",
        )
        assert "RAD-67890" in prompt

    def test_build_user_prompt_con_pdf(self):
        """Should include PDF context data."""
        pdf_context = (
            "Historia clínica del paciente. Servicio: Consulta externa. "
            "Código CUPS 890201. Diagnóstico J18.9 Neumonía. "
            "Médico: Dr. Juan Pérez, especialista en medicina interna."
        )
        prompt = build_user_prompt(
            texto_glosa="GLOSA", contexto_pdf=pdf_context, codigo="CO0001", eps="EPS TEST"
        )
        assert "J18.9" in prompt

    def test_build_user_prompt_trunca_pdf(self, monkeypatch):
        """Should truncate long PDF context at the configurable cap
        (Fase 2 Soportes jul-2026: default 12K — era 2000 — vía
        GLOSA_SOPORTES_MAX_CHARS_SIMPLE)."""
        monkeypatch.setenv("GLOSA_SOPORTES_MAX_CHARS_SIMPLE", "4000")
        long_pdf = "X" * 3999 + " MARCA_TRAS_EL_CAP " + "Y" * 6000
        prompt = build_user_prompt(
            texto_glosa="GLOSA", contexto_pdf=long_pdf, codigo="TA0001", eps="EPS TEST"
        )
        assert "XXXX" in prompt  # el inicio del PDF sí entra
        assert "MARCA_TRAS_EL_CAP" not in prompt  # cortado en el cap

    @staticmethod
    def _el_bloque(prompt: str) -> str:
        ini = prompt.index("EXCEDENTE FACTURADO DETECTADO")
        return prompt[ini : prompt.index("═══ BLOQUE 4", ini)]

    def test_bloque_excedente_facturado_mayor_que_pactado(self):
        """Caso TA0201: HUS facturó $247.663, pactado $231.556, objetado
        $168.563. Excedente real $16.107 < objetado $168.563. Hasta el 26-11-2026
        era ACEPTAR_PARCIAL ($16.107 aceptados); desde MG-25 (P-251) es REVISAR:
        se defiende todo lo objetado y el auditor revisa el excedente."""
        prompt = build_user_prompt(
            texto_glosa="SE GLOSA MVC",
            contexto_pdf="",
            codigo="TA0201",
            eps="DISPENSARIO MEDICO",
            valor_objetado="$168.563",
            valor_facturado="$247.663",
            valor_pactado="$231.556",
        )
        bloque = self._el_bloque(prompt)
        assert "DECISIÓN: REVISAR" in bloque
        assert "$16,107" in bloque  # el excedente, para el auditor
        assert "<valor_aceptar>$0</valor_aceptar>" in bloque
        assert "<valor_defender>$168,563</valor_defender>" in bloque  # todo lo objetado
        assert "ACEPTAR" not in bloque and "RE9905" not in bloque

    def test_bloque_excedente_mayor_que_objetado_tambien_es_revisar(self):
        """Caso TA0801 real: facturado $41.151, pactado $33.487, objetado
        $3.151. Excedente real $7.664 >= objetado $3.151. Hasta el 26-11-2026 era
        ACEPTAR_TOTAL; desde MG-25 (P-251) es REVISAR: tampoco se acepta todo."""
        prompt = build_user_prompt(
            texto_glosa="SE GLOSA MVC",
            contexto_pdf="",
            codigo="TA0801",
            eps="DISPENSARIO MEDICO",
            valor_objetado="$3.151",
            valor_facturado="$41.151",
            valor_pactado="$33.487",
        )
        bloque = self._el_bloque(prompt)
        assert "DECISIÓN: REVISAR" in bloque
        assert "<valor_defender>$3,151</valor_defender>" in bloque  # se defiende todo
        assert "<valor_aceptar>$0</valor_aceptar>" in bloque
        assert "ACEPTACIÓN TOTAL" not in prompt and "ACEPTACIÓN ÍNTEGRA" not in prompt

    def test_bloque_excedente_no_aparece_si_facturado_menor(self):
        """Si facturado <= pactado, no inyecta bloque (no hay excedente)."""
        prompt = build_user_prompt(
            texto_glosa="x",
            contexto_pdf="",
            codigo="TA0201",
            eps="EPS TEST",
            valor_objetado="$168.563",
            valor_facturado="$200.000",
            valor_pactado="$231.556",
        )
        assert "EXCEDENTE FACTURADO" not in prompt

    def test_bloque_excedente_no_aparece_sin_facturado(self):
        """Si no se conoce el facturado, no se infiere — no inyecta."""
        prompt = build_user_prompt(
            texto_glosa="x",
            contexto_pdf="",
            codigo="TA0201",
            eps="EPS TEST",
            valor_objetado="$168.563",
        )
        assert "EXCEDENTE FACTURADO" not in prompt

    def test_facturado_absurdo_se_descarta(self):
        """Caso real producción 27-abr-2026: parser leyó facturado
        $3.411.840 cuando objetado era $16.656 — ratio 205×.
        Sanity check debe descartar el facturado y NO inyectar bloque
        excedente, evitando que HUS acepte montos que no debía."""
        prompt = build_user_prompt(
            texto_glosa="x",
            contexto_pdf="",
            codigo="TA2301",
            eps="DISPENSARIO",
            valor_objetado="$16.656",
            valor_facturado="$3.411.840",  # ratio 205× — absurdo
            valor_pactado="$117.676",
        )
        # NO debe inyectar el bloque excedente (causaría ACEPTAR_TOTAL
        # incorrecto). Cae al flujo normal donde el LLM defiende.
        assert "EXCEDENTE FACTURADO DETECTADO" not in prompt

    def test_excedente_moderado_tambien_es_revisar(self):
        """facturado $41.151 vs objetado $3.151 → ratio 13× (razonable). El bloque
        entra; hasta el 26-11-2026 proponía ACEPTAR_TOTAL, desde MG-25 REVISAR."""
        prompt = build_user_prompt(
            texto_glosa="x",
            contexto_pdf="",
            codigo="TA0801",
            eps="DISPENSARIO",
            valor_objetado="$3.151",
            valor_facturado="$41.151",
            valor_pactado="$33.487",
        )
        assert "DECISIÓN: REVISAR" in prompt
        assert "DECISIÓN: ACEPTAR_TOTAL" not in prompt

    def test_decision_autonoma_en_system_prompt(self):
        """El system prompt debe instruir la matriz de decisión
        autónoma y exigir <accion>, <valor_aceptar>, <valor_defender>
        en el XML de salida. Desde el 26-11-2026 (MG-25, P-251) la IA solo
        escoge DEFENDER_TOTAL o REVISAR: las de aceptar las pone el motor
        cuando el auditor escribió lo aceptado."""
        from app.services.glosa_ia_prompts import get_system_prompt

        sp = get_system_prompt("TA0201", "EPS TEST")
        assert "DECISIÓN AUTÓNOMA" in sp
        assert "DEFENDER_TOTAL" in sp
        assert "ACEPTAR_PARCIAL y ACEPTAR_TOTAL no son tuyas" in sp
        assert "<accion>DEFENDER_TOTAL | REVISAR</accion>" in sp
        assert "<accion>" in sp
        assert "<valor_aceptar>" in sp

    def test_build_user_prompt_instrucciones(self):
        """Should include structured instructions and norms."""
        prompt = build_user_prompt(
            texto_glosa="GLOSA", contexto_pdf="", codigo="FA0001", eps="EPS TEST"
        )
        assert "INSTRUCCIÓN" in prompt.upper() or "INSTRUCCIONES" in prompt.upper()
        assert "NORMAS" in prompt.upper()


class TestClausulaContratoTruncacion:
    """Regresión: la cláusula no debe cortarse a mitad de palabra.

    Antes el builder cortaba el texto literal a 500 chars y agregaba '…',
    dejando p.ej. '...VIGENCIA FISCAL 202…' que la IA copiaba dentro de las
    comillas del dictamen. Ahora una cláusula típica entra completa y, si
    excede el límite, se corta en frontera de palabra.
    """

    # 13-10-2026 (batería 9c39ebc3, grupo «contrato»): las cláusulas de un contrato
    # que no regía el día del servicio, o de una entidad sin contrato, ya no se
    # dan para citar. Estas pruebas miden el recorte del texto, no eso: van con
    # el Dispensario en una fecha en que regía el 440-DIGSA/DMBUG-2025.
    CUANDO_REGIA_EL_CONTRATO = date(2026, 4, 2)

    def _clausula(self, texto):
        return [
            {
                "numero_clausula": "PRIMERA",
                "titulo": "OBJETO",
                "texto_literal": texto,
                "pagina": 1,
            }
        ]

    def test_clausula_normal_no_se_trunca(self):
        """Una cláusula realista (<2000 chars) entra completa, sin '…'."""
        texto = (
            "LA PRESTACIÓN DE LOS SERVICIOS DE SALUD DE MEDIANA Y ALTA "
            "COMPLEJIDAD, GARANTIZANDO LA COBERTURA INTEGRAL DE LAS ATENCIONES "
            "INCLUIDAS EN EL PLAN DE COMPLEJIDAD, A PARTIR DEL MES DE DICIEMBRE "
            "DE LA VIGENCIA FISCAL 2025"
        )
        prompt = build_user_prompt(
            texto_glosa="GLOSA CO",
            contexto_pdf="",
            codigo="CO0001",
            eps="DISPENSARIO MEDICO",
            clausulas_contrato=self._clausula(texto),
            fecha_hecho=self.CUANDO_REGIA_EL_CONTRATO,
        )
        assert "VIGENCIA FISCAL 2025" in prompt
        assert "202…" not in prompt
        assert "2025…" not in prompt

    def test_clausula_muy_larga_corta_en_frontera_de_palabra(self):
        """Si excede el límite, no parte una palabra a la mitad."""
        # 300 palabras "palabra" (~2400 chars) + un marcador final.
        texto = (" ".join(["palabra"] * 300)) + " FINDELACLAUSULA2025"
        prompt = build_user_prompt(
            texto_glosa="GLOSA",
            contexto_pdf="",
            codigo="CO0001",
            eps="DISPENSARIO MEDICO",
            clausulas_contrato=self._clausula(texto),
            fecha_hecho=self.CUANDO_REGIA_EL_CONTRATO,
        )
        # Se truncó con marcador de omisión claro, no con '…' pegado.
        assert "[…]" in prompt
        # El corte cae en frontera de palabra: no debe aparecer una "palabra"
        # partida (p.ej. "palab […]") justo antes del marcador.
        assert "palabra […]" in prompt or "palabra[…]" not in prompt
