"""El anexo de soportes tiene que llegarle a la IA, no sólo a la guarda.

15-09-2026 (mesa de pruebas, tanda 3). El Anexo 1 de la Resolución 1885 de 2024
entró al motor el día anterior, pero sólo lo consultaba la red que marca el
dictamen cuando la IA jura cumplir una lista que nadie puede leer. La IA nunca
veía la lista.

Lo que eso costó: en la glosa #2694 el Dispensario exigía «factura de compra y
cotización avalada por Sanidad Militar» para una microguía de $6.390.700. Ese
documento NO está en el anexo —no está para ningún tipo de servicio—, así que
es un soporte adicional y exigirlo lo prohíbe el artículo 21 del Decreto 4747
de 2007. Ese era el argumento que ganaba la glosa.
"""

from app.services.anexos_soportes import (
    anexo_cargado,
    contexto_para_la_ia,
    soportes_exigidos,
    tipo_de_servicio,
    todos_los_soportes_del_anexo,
)

GLOSA_EPICRISIS = (
    "SO0101 1418936 Existe ausencia total, parcial o inconsistencia en la "
    "epicrisis que soporta la estancia u observación de urgencias 105M01 "
    "INTERNACION EN UNIDAD DE CUIDADO INTERMEDIO NEONATAL $ 4.638.000"
)
GLOSA_MICROGUIA = (
    "SO4201 - Existe ausencia total, parcial o inconsistencia de la lista de "
    "precios - CUPS FMQ6276 - MICROGUIA CON PUNTA 0,10 - Valor objetado: "
    "$ 6.390.700 - SE OBJETA MATERIAL DE PROCEDIMIENTO NO SE EVIDENCIA FRA DE "
    "COMPRA Y COTIZACION AVALADA POR SANIDAD MILITAR PARA SU RESPECTIVO COBRO."
)


class TestSeReconoceElServicioSoloCuandoElTextoLoDice:
    def test_una_internacion_se_reconoce(self):
        assert tipo_de_servicio(GLOSA_EPICRISIS) == (
            "Servicios de internación o procedimientos quirúrgicos"
        )

    def test_una_cirugia_se_reconoce(self):
        assert tipo_de_servicio("740001 CESAREA SEGMENTARIA - SALA DE PARTOS") == (
            "Servicios de internación o procedimientos quirúrgicos"
        )

    def test_sin_senal_clara_no_se_adivina(self):
        """Regla 6 del proyecto: antes que una lista equivocada, ninguna."""
        assert tipo_de_servicio("SO4201 no se evidencia el documento solicitado") == ""
        assert tipo_de_servicio("") == ""


class TestLaListaDelServicioLlegaAlPrompt:
    def test_el_anexo_esta_cargado(self):
        assert anexo_cargado(), "sin anexo cargado el resto de las pruebas no dice nada"

    def test_la_epicrisis_le_llega_a_la_ia(self):
        ctx = contexto_para_la_ia(GLOSA_EPICRISIS)
        assert "Copia de la epicrisis" in ctx
        assert "RESOLUCIÓN 1885 DE 2024" in ctx

    def test_le_llega_que_hay_soportes_condicionados(self):
        """Los «si aplica» son la mitad del argumento en una estancia neonatal."""
        ctx = contexto_para_la_ia(GLOSA_EPICRISIS)
        assert "Copia de la descripción quirúrgica, si aplica" in ctx
        assert "si aplica" in ctx.lower()

    def test_le_llega_la_regla_del_soporte_adicional(self):
        ctx = contexto_para_la_ia(GLOSA_EPICRISIS)
        assert "SOPORTE ADICIONAL" in ctx
        assert "Decreto 4747 de 2007" in ctx


class TestSinSaberElServicioSigueSirviendoParaLoQueMasPlataMueve:
    def test_llega_el_universo_del_anexo(self):
        ctx = contexto_para_la_ia(GLOSA_MICROGUIA)
        assert "Factura de venta en salud" in ctx
        assert "SOPORTE ADICIONAL" in ctx

    def test_se_advierte_que_no_es_la_lista_de_este_servicio(self):
        ctx = contexto_para_la_ia(GLOSA_MICROGUIA)
        assert "NO es la lista de este servicio" in ctx

    def test_lo_que_pide_el_dispensario_no_esta_en_ninguna_lista(self):
        """El argumento que ganaba la glosa #2694, comprobado contra el anexo."""
        universo = " ".join(todos_los_soportes_del_anexo()).lower()
        assert "factura de compra" not in universo
        assert "cotización" not in universo
        assert "sanidad militar" not in universo

    def test_la_lista_de_precios_si_esta_pero_condicionada(self):
        """Sólo se exige para lo que NO está en el anexo del contrato."""
        exigidos = soportes_exigidos("Servicios de internación o procedimientos quirúrgicos")
        precios = [x for x in exigidos if "lista de precios" in x.lower()]
        assert precios
        assert "no incluidos" in precios[0].lower()
        assert "no haya contrato" in precios[0].lower()


class TestLaProhibicionDeAfirmarLoQueNadieAbrio:
    def test_sin_adjuntos_se_le_prohibe_afirmar(self):
        ctx = contexto_para_la_ia(GLOSA_EPICRISIS, hay_soportes_adjuntos=False)
        assert "PROHIBIDO" in ctx
        assert "obran" in ctx

    def test_con_adjuntos_no_se_le_prohibe(self):
        ctx = contexto_para_la_ia(GLOSA_EPICRISIS, hay_soportes_adjuntos=True)
        assert "PROHIBIDO" not in ctx
        assert "Copia de la epicrisis" in ctx


class TestEstaEnchufadoDeVerdad:
    def test_el_prompt_de_soportes_lo_inyecta(self):
        from pathlib import Path

        fuente = Path("app/services/glosa_service.py").read_text(encoding="utf-8")
        assert 'if prefijo == "SO":' in fuente
        assert "from app.services.anexos_soportes import contexto_para_la_ia" in fuente
        assert "QUÉ SOPORTES EXIGE LA NORMA" in fuente

    def test_se_le_pasa_si_hubo_adjuntos_o_no(self):
        from pathlib import Path

        fuente = Path("app/services/glosa_service.py").read_text(encoding="utf-8")
        assert 'hay_soportes_adjuntos=bool((contexto_pdf or "").strip())' in fuente
