"""«No exigir soportes adicionales» es del Decreto 4747, no de la Ley 1438.

QUÉ PASÓ (14-09-2026, mesa de pruebas, tanda 1). La glosa #2694 del Dispensario
de Bucaramanga, por $6.390.700, apoyó TODO su argumento en esta frase:

    «LA LEY 1438/2011, ARTÍCULO 56, QUE ESTABLECE QUE LA ENTIDAD PAGADORA NO
     PUEDE EXIGIR DOCUMENTOS ADICIONALES NO PREVISTOS EN EL MANUAL ÚNICO DE
     GLOSAS»

El Art. 56 real se llama «Pagos a los prestadores de servicios de salud»:
plazos, intereses de mora y prohibición de auditoría previa. No menciona ni una
vez los documentos adicionales ni el Manual Único.

Lo que duele es que la regla SÍ existe y el dictamen la tenía al lado: es el
Art. 21 del Decreto 4747 de 2007 —«no podrá exigir soportes adicionales a los
definidos para el efecto por el Ministerio»—, que ganaba el caso. El escrito
salió con el sello «la revisión automática de citas no encontró nada» porque la
tabla de doctrinas miraba ocho temas y este no era uno.

QUÉ CUIDA ESTA PRUEBA. Que la frase real se marque; que la MISMA idea colgada
del artículo correcto NO se marque; y que una cita correcta de otra norma sobre
otro tema tampoco se marque. Una alarma en falso sobre un documento que se
radica ante la EPS es peor que no revisar.
"""

from app.services.citation_verifier import verificar_citas


def _atribuciones(texto: str) -> list[dict]:
    reporte = verificar_citas(texto)
    return [i for i in reporte["issues"] if i["tipo"] == "ATRIBUCION_FALSA"]


class TestElCorpusNoTieneLaCulpa:
    """La invención pasa al redactar: lo guardado está bien."""

    def test_el_articulo_56_guardado_no_habla_de_documentos_adicionales(self):
        from app.services.normativa_completa import _TODAS_LAS_NORMAS

        art56 = _TODAS_LAS_NORMAS["LEY 1438 DE 2011"]["articulos"]["56"]
        texto = (art56["titulo"] + " " + art56["texto"]).lower()
        assert "pagos a los prestadores" in texto
        for frase in ("documentos adicionales", "soportes adicionales", "manual único"):
            assert frase not in texto, f"el Art. 56 no dice «{frase}»"

    def test_el_decreto_4747_articulo_21_si_es_el_que_lo_dice(self):
        from app.services.normativa_completa import _TODAS_LAS_NORMAS

        clave = next(k for k in _TODAS_LAS_NORMAS if k.startswith("DECRETO 4747"))
        art21 = _TODAS_LAS_NORMAS[clave]["articulos"]["21"]
        assert "soportes adicionales" in art21["texto"].lower()


class TestLaFraseRealSeMarca:
    def test_la_glosa_2694_tal_como_se_radico(self):
        issues = _atribuciones(
            "EL FUNDAMENTO LEGAL SE BASA EN LA LEY 1438/2011, ARTICULO 56, QUE "
            "ESTABLECE QUE LA ENTIDAD PAGADORA NO PUEDE EXIGIR DOCUMENTOS "
            "ADICIONALES NO PREVISTOS EN EL MANUAL UNICO DE GLOSAS; POR LO TANTO "
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert len(issues) == 1, issues
        assert "Art. 56" in issues[0]["cita"]
        assert "soportes o documentos adicionales" in issues[0]["detalle"]
        assert issues[0]["severidad"] == "ALTA"

    def test_tambien_si_dice_soportes_en_vez_de_documentos(self):
        issues = _atribuciones(
            "LA LEY 1438 DE 2011, ARTICULO 56, DISPONE QUE LA ENTIDAD NO PODRA "
            "EXIGIR SOPORTES ADICIONALES A LOS DEL MANUAL UNICO."
        )
        assert len(issues) == 1, issues


class TestNoSeAcusaEnFalso:
    def test_la_misma_idea_con_el_articulo_correcto_no_se_marca(self):
        """Decreto 4747 art. 21: es exactamente lo que ese artículo dice."""
        assert (
            _atribuciones(
                "EL DECRETO 4747 DE 2007, ARTICULO 21, ESTABLECE QUE LA ENTIDAD "
                "RESPONSABLE DEL PAGO NO PODRA EXIGIR SOPORTES ADICIONALES A LOS "
                "DEFINIDOS POR EL MINISTERIO; POR ESO LA GLOSA NO PROCEDE."
            )
            == []
        )

    def test_la_resolucion_2284_citada_por_su_tema_real_no_se_marca(self):
        """Su Art. 5 sí prohíbe exigir auditoría previa para radicar. Que la
        cita sea correcta no la vuelve pertinente, pero no es atribución falsa."""
        assert (
            _atribuciones(
                "LA RESOLUCION 2284 DE 2023, ARTICULO 5, ESTABLECE QUE LAS "
                "ENTIDADES RESPONSABLES DE PAGO NO PODRAN EXIGIR QUE PARA RADICAR "
                "LAS FACTURAS SE HAYA SURTIDO UN PROCESO DE AUDITORIA PREVIO."
            )
            == []
        )

    def test_un_dictamen_sin_atribuciones_no_dispara_nada(self):
        assert (
            _atribuciones(
                "ESE HUS NO ACEPTA LA GLOSA. SE APORTAN LOS SOPORTES RELACIONADOS "
                "EN EL EXPEDIENTE Y SE SOLICITA EL PAGO INTEGRO DE LO FACTURADO."
            )
            == []
        )


class TestNoLeQuitaNadaALasOchoDoctrinasQueYaExistian:
    def test_la_carga_de_la_prueba_en_el_articulo_57_sigue_marcandose(self):
        issues = _atribuciones(
            "LA LEY 1438 DE 2011, ARTICULO 57, ESTABLECE QUE LA CARGA DE LA "
            "PRUEBA CORRESPONDE A LA ENTIDAD QUE IMPONE LA GLOSA."
        )
        assert len(issues) == 1, issues
        assert "carga de la prueba" in issues[0]["detalle"]


class TestLoQueTodaviaSEESCAPA:
    """Hueco conocido, escrito a propósito para que se vea.

    La glosa gemela #1715 cometió el MISMO error —le colgó a la Resolución 2284
    art. 5 la prohibición de exigir documentos adicionales— pero lo escribió sin
    ninguno de los verbos de atribución que la malla reconoce: dijo «EN LOS
    TÉRMINOS DE». La malla no engancha la frase y el defecto pasa.

    No se amplió la lista de conectores en este cambio: «en los términos de»
    también se usa para simplemente REMITIR a una norma, y ensancharlo afecta a
    las nueve doctrinas a la vez. Se deja anotado con evidencia y se decide con
    la siguiente tanda — acusar en falso es peor que no revisar.
    """

    def test_la_forma_de_la_glosa_1715_todavia_pasa(self):
        assert (
            _atribuciones(
                "EN LA RESOLUCION 2284 DE 2023, ARTICULO 5, EN LOS TERMINOS DE LAS "
                "ENTIDADES RESPONSABLES DE PAGO NO PODRAN EXIGIR DOCUMENTOS "
                "ADICIONALES NO PREVISTOS EN EL MANUAL UNICO."
            )
            == []
        ), "si esto empieza a fallar, el hueco se cerró: actualizá la prueba y la bitácora"
