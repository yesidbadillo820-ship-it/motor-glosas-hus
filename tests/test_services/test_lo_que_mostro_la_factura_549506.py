"""Lo que mostró la prueba real de la factura HUS0000549506 (05-10-2026).

Yesid corrió «Analizar todos» sobre los 22 conceptos de FAMISANAR y mandó la
pantalla. Salieron dos dictámenes (GL-4917 y GL-4918) y después, aparte, el de
las bilirrubinas (GL-4919). Cada clase de abajo es un defecto que se vio ahí,
con el texto real del escrito.
"""

from __future__ import annotations

from app.services.glosa_service import _neutralizar_cups_sin_respaldo

# El renglón tal como lo arma la pantalla del concepto: el código del material
# va rotulado «CUPS» aunque no lo sea, y la IA lo copia así.
GLOSA_JERINGA = (
    "CO0601 - Los dispositivos médicos que vienen relacionados o justificados en "
    "los soportes de cobro no están incluidos en la respectiva cobertura - CUPS "
    "FMQ0178-5 - JERINGA DESECHABLE 10 ML - Valor objetado: $ 2.000 - CO0601 Los "
    "dispositivos médicos que vienen relacionados o justificados en los soportes "
    "de cobro no están incluidos en la respectiva cobertura SERVICIO SIN COBERTURA "
    "FMQ0178-5 JERINGA DESECHABLE 10 ML CÓDIGO VALOR UNITARIO FACTURADO POR IPS"
)
GLOSA_DEXTROSA = (
    "CO0701 - Los medicamentos o APME relacionados en los soportes de cobro no "
    "están incluidos en la respectiva cobertura - CUPS 1982214-2 - DEXTROSA A.D. "
    "AL 10% BOLSA X 500ML - Valor objetado: $ 5.100 - CO0701 Los medicamentos o "
    "APME relacionados en los soportes de cobro no están incluidos en la "
    "respectiva cobertura SERVICIO SIN COBERTURA DEXTROSA AL 10% (BXT) SOLUCION "
    "INYECTABLE BOLSA POR 500ML CÓDIGO P1982214-02"
)


class TestElCodigoDelRenglonNoSeBorra:
    """GL-4917: «EL ÍTEM FACTURADO CORRESPONDE AL Y EL VALOR OBJETADO ES $ 2.000».

    La red de los CUPS borraba todo código con un «-N» al final, pensando que
    era una póliza o un radicado. El FMQ0178-5 es el código del material que la
    entidad glosó; borrarlo dejó la frase rota en el documento que se radica.
    """

    def test_el_material_del_renglon_queda_como_codigo(self):
        escrito = (
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE SERVICIO PRESUNTAMENTE NO "
            "COBIJADO POR EL PLAN DE BENEFICIOS, DADO QUE EL ÍTEM FACTURADO "
            "CORRESPONDE AL CUPS FMQ0178-5 Y EL VALOR OBJETADO ES $ 2.000, EL "
            "SERVICIO ESTÁ INCLUIDO EN EL PLAN DE BENEFICIOS."
        )
        r = _neutralizar_cups_sin_respaldo(escrito, GLOSA_JERINGA, "CO0601", [])
        assert "CORRESPONDE AL CÓDIGO FMQ0178-5 Y EL VALOR OBJETADO" in r
        assert "AL Y EL" not in r
        assert "CUPS FMQ0178-5" not in r, "sigue sin llamarse CUPS"

    def test_y_no_se_le_pide_al_gestor_un_cups_que_no_existe(self):
        escrito = "EL ÍTEM FACTURADO CORRESPONDE AL CUPS FMQ0178-5 Y EL VALOR."
        r = _neutralizar_cups_sin_respaldo(escrito, GLOSA_JERINGA, "CO0601", [])
        assert "REVISE EL CÓDIGO" not in r

    def test_el_medicamento_del_renglon_tampoco_se_borra(self):
        escrito = "EL ÍTEM CORRESPONDE A LA DEXTROSA CON CUPS 1982214-2 Y VALOR UNITARIO $ 5.100."
        r = _neutralizar_cups_sin_respaldo(escrito, GLOSA_DEXTROSA, "CO0701", [])
        assert "CON CÓDIGO 1982214-2 Y VALOR UNITARIO" in r
        assert "REVISE EL CÓDIGO" not in r, "un medicamento no tiene CUPS que buscar"

    def test_la_red_de_la_causal_sabe_que_ese_codigo_nombra_el_servicio(self):
        rotulados: list[str] = []
        _neutralizar_cups_sin_respaldo(
            "CORRESPONDE AL CUPS FMQ0178-5 Y EL VALOR.", GLOSA_JERINGA, "CO0601", rotulados
        )
        assert rotulados == ["FMQ0178-5"]

    def test_un_numero_con_guion_que_no_es_del_renglon_se_sigue_retirando(self):
        """La regla del 02-09 sigue para lo que de verdad es basura."""
        escrito = "EL SERVICIO SE AUTORIZÓ CON CUPS 2026114-7 SEGÚN LA ENTIDAD."
        r = _neutralizar_cups_sin_respaldo(escrito, GLOSA_JERINGA, "CO0601", [])
        assert "2026114-7" not in r


class TestElArticuloNoSeLePegaALaNormaDeAbajo:
    """GL-4918: «[BAJA] ARTICULO_NO_VERIFICABLE — Art. 2 RESOLUCIÓN 2284/2023».

    La lista «FUNDAMENTO NORMATIVO» va una norma por renglón: «LEY 1751 DE 2015
    ART. 2» y debajo «RESOLUCIÓN 2284 DE 2023». El revisor juntaba los
    renglones y le atribuía el art. 2 a la resolución de abajo.
    """

    LISTA = (
        '<div style="color:#1e3a8a;line-height:1.8;">'
        "LEY 1751 DE 2015 ART. 2<br>RESOLUCIÓN 2284 DE 2023</div>"
    )

    def test_el_articulo_queda_con_la_norma_de_su_renglon(self):
        from app.services.citation_verifier import _citas_de_articulo, _quitar_html

        citas = [c for c in _citas_de_articulo(_quitar_html(self.LISTA)) if c[1]]
        assert [(c[0], c[1].upper(), c[2]) for c in citas] == [("2", "LEY", "1751")]

    def test_y_el_sello_no_avisa_de_un_articulo_de_la_resolucion(self):
        from app.services.citation_verifier import verificar_citas

        r = verificar_citas(self.LISTA)
        assert not [i for i in r["issues"] if "2284" in i["cita"]]

    def test_un_articulo_que_no_existe_en_la_norma_de_abajo_no_se_inventa(self):
        """El mismo cruce podía decir «el art. 57 no existe en la Ley 1751»."""
        from app.services.citation_verifier import verificar_citas

        r = verificar_citas("<div>LEY 1438 DE 2011 ART. 57<br>LEY 1751 DE 2015</div>")
        assert not [i for i in r["issues"] if "1751" in i["cita"]]

    def test_el_salto_que_la_ia_deja_dentro_de_un_parrafo_no_parte_la_cita(self):
        from app.services.citation_verifier import _citas_de_articulo, _quitar_html

        texto = _quitar_html(
            "<div>CONFORME AL ARTÍCULO 57 DE LA\nLEY 1438 DE 2011, LA ENTIDAD</div>"
        )
        assert ("57", "LEY", "1438") in [
            (c[0], (c[1] or "").upper(), c[2]) for c in _citas_de_articulo(texto)
        ]


class TestLasBilirrubinasEranTresUnidades:
    """GL-4919 (aprobado por Yesid el 05-10: «"Unitario" y pedir lo objetado»).

    Tres renglones de $ 4.500 ($ 13.500). El texto fijo decía «EL VALOR
    FACTURADO ($ 19.600)» y pedía «EL RECONOCIMIENTO ÍNTEGRO DEL VALOR
    FACTURADO ($ 19.600)»: lo de una sola unidad, como si fuera todo.
    """

    INFO = {
        "tarifa": {
            "codigo_cups": "903809",
            "descripcion": "BILIRRUBINAS TOTAL Y DIRECTA",
            "contrato_numero": "S-13-1-03-1-04958",
            "eps": "FAMISANAR",
            "modalidad": "UVB POR GRUPOS",
            "fuente_archivo": "PROPUESTA_2026_BASE_FINAL_FAMISANAR.xlsx",
        },
        "valor_pactado_calc": 19600.0,
        "valor_facturado": 19600.0,
    }

    def _texto(self, objetado: float) -> str:
        from app.services.glosa_service import generar_texto_tarifa_match

        return generar_texto_tarifa_match("TA0801", objetado, self.INFO)

    def test_la_cifra_que_coincide_con_el_contrato_es_la_de_una_unidad(self):
        assert "EL VALOR UNITARIO FACTURADO ($ 19.600) COINCIDE EXACTAMENTE" in self._texto(13500.0)

    def test_lo_que_se_pide_es_lo_que_la_entidad_objeto(self):
        t = self._texto(13500.0)
        assert "EL LEVANTAMIENTO INMEDIATO DE LA GLOSA Y EL PAGO DE LOS $ 13.500 OBJETADOS." in t
        assert "RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO ($ 19.600)" not in t

    def test_sin_la_cifra_objetada_no_pide_cero_pesos(self):
        t = self._texto(0.0)
        assert "$ 0 OBJETADOS" not in t
        assert "EL PAGO DEL VALOR OBJETADO." in t


class TestElPlanDeBeneficiosDelAnioDelServicio:
    """GL-4917 y GL-4918 (aprobado por Yesid: «Sí, según el año del servicio»).

    Las plantillas CO-G01, CO-G09 y CL-G05 decían que el plan de beneficios lo
    regula la Res. 2641 de 2024. Esa es la CUPS de 2025 —no el plan de
    beneficios— y no rige desde el 1-1-2026. Comprobado en el texto de la Res.
    2765 de 2025: es el plan de beneficios de 2026 y su art. 113 deroga la
    2718 de 2024, que fue el de 2025.
    """

    VIEJA = (
        "INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD CON CARGO A LA UPC, EXPRESAMENTE "
        "REGULADO POR LA RESOLUCIÓN 2641 DE 2024 DEL MINISTERIO DE SALUD Y PROTECCIÓN SOCIAL."
    )

    def test_servicio_de_2026(self):
        from app.services.few_shot_gold import con_el_plan_de_beneficios_del_anio

        r = con_el_plan_de_beneficios_del_anio(self.VIEJA, 2026)
        assert "REGULADO POR LA RESOLUCIÓN 2765 DE 2025 DEL MINISTERIO" in r
        assert "2641" not in r and "2718" not in r

    def test_servicio_de_2025(self):
        from app.services.few_shot_gold import con_el_plan_de_beneficios_del_anio

        r = con_el_plan_de_beneficios_del_anio(self.VIEJA, 2025)
        assert "REGULADO POR LA RESOLUCIÓN 2718 DE 2024 DEL MINISTERIO" in r

    def test_sin_fecha_van_las_dos_cada_una_con_su_anio(self):
        from app.services.few_shot_gold import con_el_plan_de_beneficios_del_anio

        r = con_el_plan_de_beneficios_del_anio(self.VIEJA, None)
        assert "RESOLUCIÓN 2765 DE 2025 (RESOLUCIÓN 2718 DE 2024 SI EL SERVICIO ES DE 2025)" in r

    def test_de_un_anio_sin_norma_verificada_no_se_escribe_un_numero(self):
        from app.services.few_shot_gold import con_el_plan_de_beneficios_del_anio

        r = con_el_plan_de_beneficios_del_anio(self.VIEJA, 2024)
        assert "2641" not in r and "2765" not in r and "2718" not in r
        assert "PLAN DE BENEFICIOS VIGENTE EN LA FECHA DEL SERVICIO" in r

    def test_el_banco_ya_no_trae_la_2641(self):
        import json

        from tests.test_services.conftest import RAIZ

        banco = json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))
        por_codigo = {p["codigo_glosa"]: p["argumento"] for p in banco["plantillas"]}
        for codigo in ("CO-G01", "CO-G09", "CL-G05"):
            assert "2641" not in por_codigo[codigo], codigo
            assert "RESOLUCIÓN 2765 DE 2025" in por_codigo[codigo], codigo

    def test_la_ia_recibe_la_del_anio(self, banco_hus):
        """El ejemplo que llega al prompt, de la base, con el año de la atención."""
        from app.services.few_shot_gold import obtener_ejemplos_gold

        db = banco_hus()
        try:
            ejemplos = obtener_ejemplos_gold(
                db, "FAMISANAR EPS", "CO0601", texto_glosa=GLOSA_JERINGA, anio_del_servicio=2026
            )
        finally:
            db.close()
        textos = " ".join(e["argumento"] for e in ejemplos if e["fuente"] == "BANCO_HUS")
        assert "PLAN DE BENEFICIOS" in textos
        assert "2641" not in textos
        assert "SI EL SERVICIO ES DE 2025" not in textos, "con el año probado, una sola norma"


class TestLaNormaDerogadaConLaFechaDelServicio:
    """GL-4917 (aprobado por Yesid: «NO LISTO para radicar»).

    El revisor avisaba la Res. 2641 de 2024 en MEDIA —«si el servicio se prestó
    mientras regía…»— aunque el RIPS fechaba la atención el 31-07-2026. Con la
    primera atención después de la derogatoria no hay duda que dejarle al gestor.
    """

    ESCRITO = (
        "<div>EL SERVICIO ESTÁ INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD CON CARGO A LA UPC, "
        "EXPRESAMENTE REGULADO POR LA RESOLUCIÓN 2641 DE 2024 DEL MINISTERIO DE SALUD.</div>"
    )

    def _derogadas(self, primer_dia):
        from app.services.citation_verifier import verificar_citas

        r = verificar_citas(self.ESCRITO, primer_dia_del_servicio=primer_dia)
        return [i for i in r["issues"] if i["tipo"] == "NORMA_DEROGADA"], r

    def test_atencion_despues_de_la_derogatoria_es_grave(self):
        from datetime import date

        derogadas, r = self._derogadas(date(2026, 7, 31))
        assert [i["severidad"] for i in derogadas] == ["ALTA"]
        assert "31-07-2026" in derogadas[0]["detalle"]
        assert r["tiene_problemas_graves"] is True

    def test_la_fecha_del_rips_llega_con_hora_y_sirve_igual(self):
        from datetime import datetime

        derogadas, _ = self._derogadas(datetime(2026, 7, 31, 8, 30))
        assert [i["severidad"] for i in derogadas] == ["ALTA"]

    def test_sin_fecha_sigue_siendo_aviso(self):
        derogadas, r = self._derogadas(None)
        assert [i["severidad"] for i in derogadas] == ["MEDIA"]
        assert r["tiene_problemas_graves"] is False

    def test_atencion_que_empezo_mientras_regia_sigue_siendo_aviso(self):
        """Una estancia de diciembre a enero: la primera fecha no lo resuelve."""
        from datetime import date

        derogadas, _ = self._derogadas(date(2025, 12, 20))
        assert [i["severidad"] for i in derogadas] == ["MEDIA"]

    def test_y_queda_no_listo_para_radicar(self):
        from datetime import date

        from app.services.glosa_service import _bloqueos_para_radicar

        _, r = self._derogadas(date(2026, 7, 31))
        motivos = _bloqueos_para_radicar(self.ESCRITO, r)
        assert any("GRAVE" in m.upper() for m in motivos), motivos


class TestLoQueEncontroLaRevision:
    """La revisión adversarial del 05-10 corrió el motor completo con la IA
    simulada y encontró estos casos. Cada prueba es uno."""

    def test_el_codigo_con_guion_sobrevive_a_la_red_de_la_causal(self):
        """«CON CÓDIGO 1982214-2» se leía «1982214», se cambiaba por la causal y
        la última milla la borraba: «DEXTROSA AL 10%-2»."""
        from app.services.glosa_service import _normalizar_codigo_dictamen

        rotulados: list[str] = []
        escrito = "EL ÍTEM ES LA DEXTROSA AL 10% CON CUPS 1982214-2, ADMINISTRADA AL PACIENTE."
        r = _neutralizar_cups_sin_respaldo(
            escrito, GLOSA_DEXTROSA, "CO0701", rotulados, codigo_del_renglon="1982214-2"
        )
        r = _normalizar_codigo_dictamen(r, "CO0701", rotulados=rotulados)
        assert "DEXTROSA AL 10% CON CÓDIGO 1982214-2, ADMINISTRADA" in r

    def test_un_codigo_de_material_con_guion_no_se_vuelve_la_causal(self):
        from app.services.glosa_service import _normalizar_codigo_dictamen

        r = _normalizar_codigo_dictamen("EL MATERIAL CON CÓDIGO QX1234-1 SE USÓ.", "CO0601")
        assert "QX1234-1" in r and "CO0601-1" not in r

    def test_la_poliza_de_un_texto_que_no_es_del_lote_se_sigue_borrando(self):
        """Caso 6: el extractor general devolvía la póliza como «renglón» y la
        rescataba; ahora el renglón sale solo del renglón del concepto."""
        evidencia = "CO4601 ACCIDENTE DE TRANSITO POLIZA SOAT 7745120-3 HISTORIA CLINICA"
        r = _neutralizar_cups_sin_respaldo(
            "EL SERVICIO CON CUPS 7745120-3 SE PRESTÓ.", evidencia, "CO4601", []
        )
        assert "7745120-3" not in r

    def test_el_escrito_que_rebate_la_norma_derogada_no_queda_bloqueado(self):
        from datetime import date

        from app.services.citation_verifier import verificar_citas

        rebate = (
            "<div>EL SERVICIO ESTÁ CUBIERTO POR LA RESOLUCIÓN 2765 DE 2025. LA RESOLUCIÓN "
            "2641 DE 2024 QUE INVOCA LA ENTIDAD NO ES EL PLAN DE BENEFICIOS SINO LA CUPS DE "
            "2025.</div>"
        )
        r = verificar_citas(rebate, primer_dia_del_servicio=date(2026, 7, 31))
        assert [i["severidad"] for i in r["issues"] if i["tipo"] == "NORMA_DEROGADA"] == ["MEDIA"]
        assert r["tiene_problemas_graves"] is False

    def test_la_marca_de_otra_oracion_no_salva_la_cita(self):
        from datetime import date

        from app.services.citation_verifier import verificar_citas

        t = (
            "<div>LA ENTIDAD CITA UNA NORMA DEROGADA. EL SERVICIO ESTÁ REGULADO POR LA "
            "RESOLUCIÓN 2641 DE 2024.</div>"
        )
        r = verificar_citas(t, primer_dia_del_servicio=date(2026, 7, 31))
        assert [i["severidad"] for i in r["issues"] if i["tipo"] == "NORMA_DEROGADA"] == ["ALTA"]

    def test_la_circular_externa_047_cuenta_como_la_que_reemplazo_a_la_025(self):
        from datetime import date

        from app.services.citation_verifier import verificar_citas

        t = (
            "<div>LA TARIFA SE LIQUIDA CON LA CIRCULAR 025 DE 2024 Y LA CIRCULAR EXTERNA 047 "
            "DE 2025 DEL MINISTERIO.</div>"
        )
        r = verificar_citas(t, primer_dia_del_servicio=date(2026, 7, 31))
        assert not [i for i in r["issues"] if i["tipo"] == "NORMA_DEROGADA"]

    def test_el_articulo_tras_una_coma_cruza_el_renglon(self):
        from app.services.citation_verifier import _citas_de_articulo, _quitar_html

        t = _quitar_html("<div>LEY 1438 DE 2011,<br/>ARTÍCULO 57</div>")
        assert ("57", "LEY", "1438") in [
            (c[0], (c[1] or "").upper(), c[2]) for c in _citas_de_articulo(t)
        ]

    def test_los_titulos_del_banco_ya_no_nombran_la_2641(self):
        import json

        from tests.test_services.conftest import RAIZ

        banco = json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))
        assert not [p["titulo"] for p in banco["plantillas"] if "2641" in p["titulo"]]
