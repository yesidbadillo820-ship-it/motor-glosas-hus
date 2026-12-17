"""El servidor de radicación tiene 822.164 archivos y el motor no los miraba.

15-09-2026 (mesa de pruebas, tanda 5). Los seis dictámenes de las tandas
anteriores salieron afirmando que los soportes «obran en el expediente» sin
haber abierto ninguno, y quedaron bloqueados por eso. La causa no era el
indexador —que funciona y tiene el expediente de 103.252 facturas—: era que
TODO ese circuito arranca con el número de factura, y ese campo vivía en un
acordeón «Facturación (opcional)» cerrado por defecto. El gestor no lo veía.

Acá se prueban las tres piezas del arreglo: el número se rescata del texto de
la glosa cuando el campo viene vacío, el campo salió del acordeón, y cuando
igual no hay número el aviso dice qué hacer en vez de mandar a buscar folios.
"""

from pathlib import Path

from app.api.routers.analizar import _factura_que_reconoce_el_servidor
from app.services.glosa_service import (
    _COMO_VER_LOS_SOPORTES,
    _avisar_si_afirma_soportes_sin_probarlos,
    _la_liquidacion_calculada_no_aparece,
)

GLOSA_CESAREA = (
    "TA5801 1440278 Los cargos por procedimientos quirúrgicos o intervencionistas "
    "presentan diferencias con los valores pactados por la norma 740001 CESAREA "
    "SEGMENTARIA TRANSPERITONEAL $ 1.980.300 733101 - SALA DE PARTOS"
)


class TestElNumeroDeFacturaSeRescataDelTexto:
    def test_sin_indice_no_revienta_y_no_inventa(self, monkeypatch):
        """En el servidor de pruebas no hay share montado: tiene que dar vacío."""
        assert _factura_que_reconoce_el_servidor("factura HUS0000487175", "test") == ""

    def test_se_queda_con_el_unico_que_el_servidor_reconoce(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as auto

        class _Indice:
            def lookup(self, numero):
                return [{"nombre_archivo": "FEV.pdf"}] if "487175" in numero else []

        monkeypatch.setattr(auto, "get_indexer", lambda: _Indice())
        texto = "HUS0000487175\tGlosa de la factura con el radicado 1440278."
        assert _factura_que_reconoce_el_servidor(texto, "test") == "HUS0000487175"

    def test_la_hus_que_nombra_la_observacion_no_cuenta(self, monkeypatch):
        """20-10 (cuarta revisión en contra, p75): con prefijo HUS solo cuenta
        la de la fila. Hasta el 19-10 esta prueba esperaba la HUS0000487175."""
        import app.services.soportes_autodiscovery_service as auto

        class _Indice:
            def lookup(self, numero):
                return [{"nombre_archivo": "FEV.pdf"}] if "487175" in numero else []

        monkeypatch.setattr(auto, "get_indexer", lambda: _Indice())
        texto = "Glosa de la factura HUS0000487175 y el radicado 1440278."
        assert _factura_que_reconoce_el_servidor(texto, "test") == ""

    def test_si_dos_facturas_responden_no_se_elige_ninguna(self, monkeypatch):
        """Mirar el expediente de otro paciente es peor que no mirar ninguno."""
        import app.services.soportes_autodiscovery_service as auto

        class _IndiceQueDiceQueSiATodo:
            def lookup(self, numero):
                return [{"nombre_archivo": "FEV.pdf"}]

        monkeypatch.setattr(auto, "get_indexer", lambda: _IndiceQueDiceQueSiATodo())
        texto = "HUS0000487175\tHUS0000487176\tFacturas en la misma glosa."
        assert _factura_que_reconoce_el_servidor(texto, "test") == ""

    def test_sin_texto_no_hace_nada(self):
        assert _factura_que_reconoce_el_servidor("", "test") == ""

    def test_esta_enganchado_antes_del_circuito_de_soportes(self):
        """19-11-2026: la lectura de los soportes pasó a
        `_sumar_los_soportes_del_servidor`, porque «Re-analizar» también la
        usa. Lo que se vigila sigue igual: dentro del análisis, la factura se
        rescata antes de leer los soportes, y la rescatada es la que se lee."""
        fuente = Path("app/api/routers/analizar.py").read_text(encoding="utf-8")
        from tests.el_analisis import fuente_con_sus_tramos

        # Desde la Fase 2b (parte 4, 11-12-2026) `_analizar_impl` está partida en tramos.
        analizar = fuente_con_sus_tramos("app.api.routers.analizar._analizar_impl")
        i_rescate = analizar.index("_factura_del_texto = _factura_que_reconoce_el_servidor")
        i_uso = analizar.index("await _sumar_los_soportes_del_servidor(")
        assert i_rescate < i_uso
        assert "numero_factura=numero_factura," in analizar[i_uso : i_uso + 200]
        sumar = fuente[
            fuente.index("async def _sumar_los_soportes_del_servidor(") : fuente.index(
                "async def _analizar_impl("
            )
        ]
        i_lee = sumar.index("contexto_soportes_auto = await _extraer_soportes_del_servidor(")
        assert "numero_factura=numero_factura," in sumar[i_lee : i_lee + 200]


class TestElCampoDeFacturaSalioDelAcordeon:
    def test_esta_en_el_bloque_principal_junto_a_la_eps(self):
        html = Path("static/index.html").read_text(encoding="utf-8")
        i_eps = html.index('id="eps-sel"')
        i_factura = html.index('id="f-factura"')
        i_acordeon = html.index("BLOQUE 2 · FACTURACION")
        assert i_eps < i_factura < i_acordeon

    def test_el_rotulo_dice_para_que_sirve(self):
        html = Path("static/index.html").read_text(encoding="utf-8")
        assert "enciende los soportes" in html

    def test_el_guiado_explica_lo_que_se_pierde_sin_el_numero(self):
        """19-10: decía «no puede mirar el servidor», y no es cierto: el servidor
        rescata la factura del texto (la clase de arriba). Ahora dice cuándo sí
        la mira y qué se pierde cuando no la reconoce."""
        html = Path("static/index.html").read_text(encoding="utf-8")
        assert "solo mira el servidor de radicación si el texto trae una factura" in html
        assert "el dictamen no va a poder nombrar ni un soporte" in html


class TestElAvisoDiceQueHacer:
    GLOSA = "SO0101 Existe ausencia total o parcial de la epicrisis que soporta la estancia"
    DICTAMEN = (
        "ESE HUS NO ACEPTA LA GLOSA, DADO QUE LA FACTURA FUE RADICADA ACOMPAÑADA DE "
        "LA TOTALIDAD DE LOS SOPORTES EXIGIDOS POR LA NORMA."
    )

    def test_sin_numero_de_factura_el_aviso_dice_como_verlos(self):
        salida = _avisar_si_afirma_soportes_sin_probarlos(
            self.DICTAMEN, "SO0101", self.GLOSA, "", sin_numero_de_factura=True
        )
        assert "N° de factura" in salida
        assert "servidor de radicación" in salida

    def test_con_numero_de_factura_no_se_repite_el_consejo(self):
        salida = _avisar_si_afirma_soportes_sin_probarlos(
            self.DICTAMEN, "SO0101", self.GLOSA, "", sin_numero_de_factura=False
        )
        assert _COMO_VER_LOS_SOPORTES not in salida

    def test_el_aviso_de_fondo_sigue_saliendo(self):
        salida = _avisar_si_afirma_soportes_sin_probarlos(
            self.DICTAMEN, "SO0101", self.GLOSA, "", sin_numero_de_factura=True
        )
        assert "AFIRMA SIN PROBAR" in salida


class TestSiElMotorHizoLaCuentaElEscritoLaMuestra:
    def test_el_caso_real_de_la_cesarea_queda_bloqueado(self):
        salio = (
            "ESE HUS NO ACEPTA LA GLOSA TA5801 IMPUESTA POR FAMISANAR, POR UN VALOR "
            "OBJETADO DE $ 1.980.300, DADO QUE LOS CARGOS POR PROCEDIMIENTOS "
            "QUIRÚRGICOS CORRESPONDEN A LO ESTABLECIDO EN EL ANEXO TARIFARIO."
        )
        assert _la_liquidacion_calculada_no_aparece(salio, GLOSA_CESAREA, "TA5801")

    def test_el_dictamen_que_exhibe_la_cuenta_pasa(self):
        bueno = (
            "EL CUPS 740001 ES GRUPO QUIRÚRGICO 8: 180,12 UVB × $12.110 = $2.181.300 A "
            "SOAT PLENO. CON EL −5% PACTADO SON $2.072.200 Y SE FACTURARON $1.980.300."
        )
        assert not _la_liquidacion_calculada_no_aparece(bueno, GLOSA_CESAREA, "TA5801")

    def test_dos_montos_distintos_ya_son_una_comparacion(self):
        bueno = "LA TARIFA PACTADA ARROJA $2.072.200 Y SE FACTURARON $1.980.300."
        assert not _la_liquidacion_calculada_no_aparece(bueno, GLOSA_CESAREA, "TA5801")

    def test_repetir_el_valor_objetado_no_es_hacer_la_cuenta(self):
        salio = "EL VALOR DE $ 1.980.300 ESTÁ CONFORME A LO PACTADO CON LA ENTIDAD."
        assert _la_liquidacion_calculada_no_aparece(salio, GLOSA_CESAREA, "TA5801")

    def test_si_el_catalogo_no_reconoce_ningun_codigo_no_se_exige_nada(self):
        """Sin liquidación no hay cuenta que exigir: exigirla sería inventarla."""
        salio = "EL VALOR FACTURADO ESTÁ CONFORME A LO PACTADO."
        assert not _la_liquidacion_calculada_no_aparece(salio, "SO0101 falta epicrisis", "TA5801")

    def test_solo_aplica_a_glosas_de_tarifa(self):
        salio = "EL VALOR FACTURADO ESTÁ CONFORME A LO PACTADO."
        assert not _la_liquidacion_calculada_no_aparece(salio, GLOSA_CESAREA, "SO0101")

    def test_es_una_marca_que_el_motor_lee(self):
        """Dos títulos desde el 07-10, con la revisión del 08-10:

        - «COMPLETE LA CUENTA DE TARIFA ANTES DE RADICAR»: el motor no pudo hacer
          la cuenta con el contrato que regía; es un dato que falta.
        - «EL MOTOR HIZO LA CUENTA Y EL ESCRITO NO LA MUESTRA»: la hizo, le da la
          razón a la entidad, y el escrito pide el 100 %; es un defecto (y es el
          título de los dictámenes guardados antes del 07-10).
        """
        from app.services.glosa_service import _MARCAS_DE_BLOQUEO
        from app.services.marcas_de_bloqueo import MOTIVOS_QUE_SON_DATOS

        marcas = dict(_MARCAS_DE_BLOQUEO)
        assert marcas["COMPLETE LA CUENTA DE TARIFA ANTES DE RADICAR"] in MOTIVOS_QUE_SON_DATOS
        assert (
            marcas["EL MOTOR HIZO LA CUENTA Y EL ESCRITO NO LA MUESTRA"]
            not in MOTIVOS_QUE_SON_DATOS
        )

    def test_el_prompt_avisa_que_no_usarla_bloquea(self):
        fuente = Path("app/services/glosa_service.py").read_text(encoding="utf-8")
        assert "LA CUENTA YA ESTÁ HECHA — ÚSALA" in fuente
        assert "Repetir el " in fuente and "valor objetado NO es hacer la cuenta" in fuente
