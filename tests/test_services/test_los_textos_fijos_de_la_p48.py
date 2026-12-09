"""P-48: los textos fijos y los cierres que Yesid aprobó cambiar (09-12-2026, G-73).

Yesid: «E: de acuerdo con la propuesta de cada una». Lo que quedó en el registro:

- Extemporánea: decía «SIN QUE NUESTRA INSTITUCIÓN RECIBIERA NOTIFICACIÓN
  FORMAL» y dos renglones antes daba la fecha en que se notificó la glosa (N21).
  Ahora: «SIN QUE DENTRO DE ESE PLAZO NUESTRA INSTITUCIÓN RECIBIERA…».
- La ratificación cerraba con «la ESE HUS se reserva el derecho de acudir ante
  las autoridades competentes». Ahora cierra con la frase de MG-07.
- Salud Total: las notas de TARIFA y de SOPORTE terminaban con «SE DARÁ POR
  LEVANTADA LA… OBJECIÓN», el levantamiento tácito que MG-07 prohíbe.
- Dispensario: el texto fijo de tarifa ya no dice «A FALTA DE CONTRATO» (DS-09).
  En las demás entidades sin contrato se queda (MG-06).
"""

from __future__ import annotations

from datetime import date

FRASE_MG07 = (
    "SE ACUDIRÁ A LA CONCILIACIÓN Y, DE SER NECESARIO, A LA SUPERINTENDENCIA NACIONAL DE SALUD"
)


class TestLaExtemporanea:
    def test_no_niega_la_notificacion_que_ella_misma_fecha(self):
        from app.services.glosa_service import generar_texto_extemporanea

        t = generar_texto_extemporanea(31, "01/09/2026", "15/10/2026")
        assert "LA NOTIFICACIÓN DE LA GLOSA (15/10/2026)" in t
        assert "SIN QUE DENTRO DE ESE PLAZO NUESTRA INSTITUCIÓN RECIBIERA" in t
        assert "SIN QUE NUESTRA INSTITUCIÓN RECIBIERA" not in t

    def test_sin_fechas_tambien(self):
        from app.services.glosa_service import generar_texto_extemporanea

        t = generar_texto_extemporanea(25)
        assert "(HAN TRANSCURRIDO 25 DÍAS HÁBILES) SIN QUE DENTRO DE ESE PLAZO" in t
        assert "NOTIFICACIÓN FORMAL DE LAS OBJECIONES" in t


class TestElCierreDeLaRatificacion:
    def test_el_prompt_de_tono_firme(self):
        from app.services.glosa_ia_prompts import build_user_prompt

        p = build_user_prompt(
            texto_glosa="SE RATIFICA LA GLOSA TA0201 POR MAYOR VALOR COBRADO",
            contexto_pdf="",
            codigo="TA0201",
            eps="NUEVA EPS",
            tono="firme",
        )
        assert "[AJUSTE DE TONO — FIRME" in p
        plano = " ".join(p.split())
        assert "de no hacerlo, se acudirá a la conciliación y, de ser necesario, a la" in plano
        assert "Superintendencia Nacional de Salud" in plano
        assert "se reserva el derecho" not in plano
        assert "autoridades competentes" not in plano

    def test_el_agente_conciliador(self):
        from app.services.multi_agente import agente_conciliador

        r = agente_conciliador("conciliador", "RATIFICADA")
        juntos = " ".join(r["lineamientos"]).upper()
        assert FRASE_MG07 in juntos
        assert "SE RESERVA EL DERECHO" not in juntos

    def test_la_inicial_no_lleva_el_cierre_de_la_ratificacion(self):
        from app.services.multi_agente import agente_conciliador

        r = agente_conciliador("conciliador", "INICIAL")
        assert "GLOSA RATIFICADA" not in " ".join(r["lineamientos"]).upper()


class TestSaludTotal:
    def test_las_notas_cierran_con_la_frase_de_mg07(self):
        from app.services.salud_total_service import MOTIVOS_SALUD_TOTAL

        for clave in ("TARIFA", "SOPORTE"):
            texto = MOTIVOS_SALUD_TOTAL[clave]
            assert "POR LEVANTADA" not in texto, clave
            assert texto.endswith(FRASE_MG07 + "."), clave
            assert "ARTÍCULO 57 DE LA LEY 1438 DE 2011" in texto, clave

    def test_caben_en_los_500_caracteres_del_txt(self):
        from app.services.salud_total_service import MOTIVOS_SALUD_TOTAL, OBS_MAX_CARACTERES

        for clave, texto in MOTIVOS_SALUD_TOTAL.items():
            assert len(texto) <= OBS_MAX_CARACTERES, (clave, len(texto))

    def test_lo_de_antes_de_la_nota_no_cambia(self):
        from app.services.salud_total_service import MOTIVOS_SALUD_TOTAL

        assert MOTIVOS_SALUD_TOTAL["TARIFA"].startswith(
            "ESE HUS NO ACEPTA GLOSA INJUSTIFICADA POR MVC EN TARIFAS, ENTIDAD SALUD TOTAL SIN "
            "CONTRATO VIGENTE ENTRE LAS PARTES AL MOMENTO DE LA ATENCION, POR LO TANTO, SE "
            "FACTURA A SOAT VIGENTE Y LOS INSUMOS Y O MEDICAMENTOS SE FACTURAN A TARIFAS "
            "INSTITUCIONALES. NOTA: "
        )
        assert MOTIVOS_SALUD_TOTAL["SOPORTE"].startswith(
            "ESE HUS NO ACEPTA GLOSA SE REVISA Y SE EVIDENCIA SOPORTES ADJUNTOS A LA FACTURA "
            "RADICADA A LA ENTIDAD SE SOPORTA NUEVAMENTE PARA LA SUBSANACION DE LA GLOSA. NOTA: "
        )


class TestElDispensario:
    def _texto(self, eps: str) -> str:
        from app.services.glosa_service import generar_texto_injustificada

        return generar_texto_injustificada(
            eps, "TA0201", "$ 30.000", "TA0201 MAYOR VALOR COBRADO", fecha_hecho=date(2026, 9, 15)
        )

    def test_el_dispensario_no_dice_a_falta_de_contrato(self):
        t = self._texto("DISPENSARIO MEDICO BUCARAMANGA")
        assert "A FALTA DE CONTRATO" not in t
        assert "EL MANUAL TARIFARIO SOAT RIGE SUPLETORIAMENTE." in t

    def test_con_el_nombre_que_trae_el_dgh(self):
        t = self._texto("U220311 - DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANG")
        assert "A FALTA DE CONTRATO" not in t

    def test_una_entidad_sin_contrato_lo_sigue_diciendo(self):
        # MG-06: el SOAT supletorio a falta de contrato se queda.
        t = self._texto("SANITAS")
        assert "RIGE SUPLETORIAMENTE A FALTA DE CONTRATO." in t

    def test_con_tilde_tambien_es_el_dispensario(self):
        # Visto con P-48: «DISPENSARIO MÉDICO» no se reconocía, y se contestaba como
        # una entidad sin contrato.
        from app.services.glosa_service import _es_dispensario_medico

        assert _es_dispensario_medico("DISPENSARIO MÉDICO BUCARAMANGA")
        assert _es_dispensario_medico("Dispensario Médico")
        assert not _es_dispensario_medico("DISPENSARIO MÉDICO NIVEL II BOGOTÁ")
        assert "A FALTA DE CONTRATO" not in self._texto("DISPENSARIO MÉDICO BUCARAMANGA")

    def test_otro_dispensario_no_es_el_de_bucaramanga(self):
        # P-116: a otro dispensario no le cae lo del de Bucaramanga.
        t = self._texto("DISPENSARIO MEDICO BOGOTA")
        assert "A FALTA DE CONTRATO" in t
