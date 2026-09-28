"""La observación de la entidad es la pregunta, y los frenos leen el argumento.

Corrida de la tarde de la HUS0000538275 (GL-4660 a GL-4662, 28-09-2026). Los tres
escritos contestaron otra cosa que lo que el Dispensario objetó en la
observación de cada renglón:

- AU0601: la entidad dice que el drenaje no siempre es obligatorio ni rutinario
  en cirugías primarias simples; el escrito habla de la autorización.
- AU0602: la entidad dice que la sutura está incluida en los materiales del
  procedimiento; el escrito dice que la autorización es un trámite.
- CL0101: la entidad dice que la internación no era pertinente porque el
  procedimiento era ambulatorio; el escrito defiende la cirugía.

El AU0602 y el CL0101 salieron con «VALIDADO», «ENVIAR» y «Confianza alta». El
freno del 15-09 («EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ») existía,
pero solo reconocía reclamos por un documento que falta. Y los frenos del
escrito leían el dictamen entero, con la tabla de soportes y el renglón de la
tarifa: el aviso de la razón clínica no salió en el CL0101 porque la relación de
soportes dice «Historia clínica … 14-05-2026».

Los textos de la entidad y de los escritos son los de la pantalla de esa
corrida. No llevan datos del paciente.
"""

from __future__ import annotations

import re

import pytest

from app.services.lo_que_pide_la_entidad import (
    el_escrito_contesta,
    instruccion_para_la_ia,
    lo_que_echa_de_menos,
    observacion_de_la_entidad,
    por_que_no_contesta,
)

# ── Los tres renglones de la factura, como los arma la caja de conceptos ──
# El valor lo escribe Intl.NumberFormat('es-CO'): «$» + espacio duro.
AU0601 = (
    "AU0601 - El número de dispositivos médicos que vienen relacionados en la factura de "
    "venta en salud presenta diferencia con lo autorizado, sin la debida justificación - "
    "CUPS FMQ943 - DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230 - Valor objetado: "
    "$ 804.000 - DRENAJE DE SILICONA NO SIEMPRE ES OBLIGATORIO NI RUTINARIO EN CIRUGÍAS "
    "PRIMARIAS SIMPLES"
)
AU0602 = (
    "AU0602 - Los dispositivos médicos que vienen relacionados o justificados en los "
    "soportes de la factura de venta en salud no corresponden a los autorizados, sin la "
    "debida justificación - CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE "
    "PS-1 REF PDP683G - Valor objetado: $ 85.000 - POLICLIOXANONA INCLUIDA DENTRO DE "
    "LOS MATERIALES DEL PROCEDIMIENTO LA SUTURA"
)
CL0101 = (
    "CL0101 - El cargo por estancia sea en observación de urgencias o habitación, que "
    "viene relacionado en los soportes de la factura de venta en salud no es pertinente - "
    "CUPS 129A02H - INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE - Valor "
    "objetado: $ 438.400 - INTERNACIÓN ADULTOS COMPLEJIDAD ALTA HABITACION MÚLTIPLE NO "
    "PERTIENENTE LA INTERNACION PROCEDIMIENTO AMBULATORIO"
)

# ── Lo que escribió la IA en esa corrida (GL-4660, GL-4661, GL-4662) ──
GL4660 = (
    "ESE HUS NO ACEPTA LA GLOSA AU0601 POR CONCEPTO DE AUTORIZACIÓN, INTERPUESTA POR "
    "DISPENSARIO MEDICO, RESPECTO DEL SERVICIO QUIRÚRGICO FACTURADO CON CÓDIGO FMQ943 POR "
    "VALOR OBJETADO DE $ 804.000, SEGÚN LA TARIFA PACTADA SOAT/SMLV -20 % EN EL CONTRATO NO. "
    "440-DIGSA/DMBUG-2025. LA AFIRMACION DE LA AUDITORIA DE QUE EL NÚMERO DE DISPOSITIVOS "
    "MÉDICOS PRESENTA DIFERENCIA CON LO AUTORIZADO NO SE AJUSTA A LA REALIDAD CLÍNICA NI "
    "CONTRACTUAL. PRIMERO, EL DRENAJE DE SILICONA X 19 FR SE ENCUENTRA DOCUMENTADO EN EL "
    "REGISTRO DE PROCEDIMIENTO QUIRÚRGICO (FOLIO 17) COMO PARTE INTEGRAL DE LA MAMOPLASTIA "
    "DE REDUCCIÓN BILATERAL, CON INDICACIÓN CLÍNICA DE PREVENIR ACÚMULO DE SEROSIDAD "
    "POST-QUIRÚRGICA. SEGUNDO, EL ANEXO TARIFARIO DEL CONTRATO INCLUYE EXPRESAMENTE ESTE "
    "DISPOSITIVO COMO ELEMENTO NECESARIO PARA EL PROCEDIMIENTO, POR LO QUE NO EXISTE "
    "DESVIACIÓN RESPECTO A LO AUTORIZADO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
GL4661 = (
    "ESE HUS NO ACEPTA LA GLOSA AU0602 POR CONCEPTO DE DISPOSITIVOS MÉDICOS NO AUTORIZADOS, "
    "INTERPUESTA POR DISPENSARIO MEDICO, RESPECTO DE LA FACTURA HUS0000538275 POR VALOR "
    "OBJETADO DE $85.000. EL SERVICIO PRESTADO ES MAMOPLASTIA DE REDUCCIÓN BILATERAL, CÓDIGO "
    "FMQ0429, FACTURADO CON LA TARIFA SOAT/SMLV -20 % SEGÚN EL CONTRATO NO. "
    "440-DIGSA/DMBUG-2025 VIGENTE HASTA 30 DE JULIO DE 2026. EL MATERIAL POLICLIOXANONA 3.0 "
    "CON AGUJA CURVA CORTANTE PS-1 REF PDP683G FIGURA EN LA FACTURA ELECTRÓNICA "
    "(FEV_900006037_HUS538275.PDF) Y CUMPLE EL ANEXO TARIFARIO CONTRACTUAL. DE CONFORMIDAD "
    "CON LA LEY 1438/2011 ART. 56, LA RESOLUCIÓN 2284/2023 Y EL DECRETO 1795 DE 2000, SE "
    "REAFIRMA QUE LA AUTORIZACIÓN ES UN TRÁMITE DE LA ENTIDAD Y NO UNA CONDICIÓN DE "
    "PRESTACIÓN, EN VIRTUD DEL PRINCIPIO PACTA SUNT SERVANDA. SE SOLICITA EL LEVANTAMIENTO "
    "DE LA GLOSA."
)
PARRAFO_GL4662 = (
    " FRENTE A LA GLOSA CL0101 POR VALOR OBJETADO $438.400, RESPECTO DEL PROCEDIMIENTO "
    "FACTURADO CON CUPS 129A02H, LA HISTORIA CLÍNICA (HEV_900006037_HUS538275.PDF) Y LA "
    "EPICRISIS (EPI_900006037_HUS538275.PDF) DEMUESTRAN QUE LA INTERVENCIÓN QUIRÚRGICA DE "
    "MAMOPLASTIA DE REDUCCIÓN BILATERAL, CON DIAGNÓSTICO N648, FUE CLÍNICAMENTE PERTINENTE "
    "Y NECESARIA PARA TRATAR LA HIPERTROFIA MAMARIA, POR LO QUE NO EXISTE IMPERIO DE "
    "INPERTINENCIA."
)


def _gl4662() -> str:
    from tests.test_services.test_la_plantilla_cl_con_la_razon_clinica import CL0101_GL4653

    return CL0101_GL4653.replace(
        " SE SOLICITA EL LEVANTAMIENTO", PARRAFO_GL4662 + " SE SOLICITA EL LEVANTAMIENTO"
    )


class TestLaObservacionEsUnDato:
    def test_sale_del_final_del_renglon(self):
        obs, cabeza = observacion_de_la_entidad(AU0602)
        assert obs == "POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES DEL PROCEDIMIENTO LA SUTURA"
        assert cabeza.startswith("AU0602 - Los dispositivos médicos")
        assert "Valor objetado" not in cabeza

    def test_un_texto_pegado_a_mano_no_se_parte(self):
        """Sin el orden de la pantalla no se sabe dónde empieza la entidad."""
        assert observacion_de_la_entidad(
            "SO4201 Existe ausencia total de la lista de precios - SE OBJETA TRASLADO"
        ) == ("", "")

    def test_sin_observacion_el_renglon_termina_en_el_valor(self):
        assert observacion_de_la_entidad("AU0602 - CUPS FMQ0429 - Valor objetado: $ 85.000") == (
            "",
            "",
        )

    def test_dos_conceptos_pegados_no_son_una_observacion(self):
        dos = AU0602 + " - AU0601 - CUPS FMQ943 - Valor objetado: $ 804.000 - OTRA COSA"
        assert observacion_de_la_entidad(dos) == ("", "")

    def test_las_palabras_de_la_causal_y_del_servicio_no_cuentan(self):
        """Están en cualquier escrito sobre ese renglón. «PERTIENENTE», con la
        ortografía de la entidad, es la «pertinente» de la causal."""
        r = lo_que_echa_de_menos(CL0101)
        assert r["origen"] == "observacion"
        assert r["claves"] == ["AMBULATORIO"]
        assert r["minimo"] == 1

    def test_la_sutura(self):
        r = lo_que_echa_de_menos(AU0602)
        assert r["claves"] == ["INCLUIDA", "DENTRO", "MATERIALES", "SUTURA"]
        assert r["minimo"] == 2

    def test_con_tres_basta(self):
        """Una observación larga no exige que el escrito la copie entera."""
        r = lo_que_echa_de_menos(AU0601)
        assert len(r["claves"]) == 6
        assert r["minimo"] == 3

    def test_si_la_observacion_trae_una_formula_manda_la_formula(self):
        r = lo_que_echa_de_menos(
            "SO4201 - CUPS FMQ6276 - Valor objetado: $ 6.390.700 - SE OBJETA MATERIAL DE "
            "PROCEDIMIENTO NO SE EVIDENCIA FRA DE COMPRA Y COTIZACION AVALADA POR SANIDAD "
            "MILITAR PARA SU RESPECTIVO COBRO."
        )
        assert r["formula"] == "no se evidencia"
        assert "origen" not in r

    def test_la_causal_del_catalogo_no_es_lo_que_objeta_la_entidad(self):
        """Antes la fórmula «ausencia de…» se enganchaba en la causal del
        catálogo, que es la misma para todas las glosas del código."""
        r = lo_que_echa_de_menos(
            "SO0601 - Existe ausencia total, parcial o inconsistencia en los soportes de cobro "
            "que evidencian los dispositivos médicos empleados en procedimientos quirúrgicos "
            "ó intervencionistas que sean motivo de cobro adicional - FMO01718 - PUNTA DE "
            "RADIOFRECUENCIA - Valor objetado: $ 333.700 - SE GLOSA EL 25 PORCIENTO "
            "DISPOSITIVO MEDICO  NO SOPORTADO CON FACTURA DE COMPRA"
        )
        assert r["origen"] == "observacion"
        assert r["objeto"].startswith("SE GLOSA EL 25 PORCIENTO")
        assert "COMPRA" in r["claves"]


class TestLosTresEscritosDeLaCorridaDeLaTarde:
    @pytest.mark.parametrize(
        "glosa,escrito,faltan",
        [
            (AU0601, GL4660, "SIEMPRE, OBLIGATORIO, RUTINARIO, CIRUGIAS, PRIMARIAS, SIMPLES"),
            (AU0602, GL4661, "INCLUIDA, DENTRO, SUTURA"),
            (CL0101, PARRAFO_GL4662, "AMBULATORIO"),
        ],
        ids=["GL-4660 AU0601", "GL-4661 AU0602", "GL-4662 CL0101"],
    )
    def test_ninguno_contesta_lo_que_objeto_la_entidad(self, glosa, escrito, faltan):
        r = lo_que_echa_de_menos(glosa)
        assert not el_escrito_contesta(escrito, r)
        assert f"(faltan {faltan})" in por_que_no_contesta(escrito, r)

    def test_la_palabra_material_sola_no_contesta_la_sutura(self):
        """Con el listón de una palabra, «EL MATERIAL POLICLIOXANONA» bastaba."""
        r = lo_que_echa_de_menos(AU0602)
        assert "nombra 1 de 4" in por_que_no_contesta(GL4661, r)


class TestLasRespuestasQueSiContestanPasan:
    def test_el_parrafo_que_se_radico_del_contraste(self):
        """Respuesta real radicada (tests/test_services/test_medidas_que_nadie_conto.py):
        repite la objeción con las palabras de la entidad y la contesta."""
        from tests.test_services.test_medidas_que_nadie_conto import (
            GLOSA_REAL,
            PARRAFO_QUE_SE_RADICO,
        )

        assert el_escrito_contesta(PARRAFO_QUE_SE_RADICO, lo_que_echa_de_menos(GLOSA_REAL))

    def test_la_sutura_contestada(self):
        bueno = (
            "ESE HUS NO ACEPTA LA GLOSA AU0602. LA ENTIDAD AFIRMA QUE LA SUTURA ESTÁ INCLUIDA "
            "DENTRO DE LOS MATERIALES DEL PROCEDIMIENTO; EL CONTRATO LA LIQUIDA APARTE."
        )
        assert el_escrito_contesta(bueno, lo_que_echa_de_menos(AU0602))

    def test_la_estancia_contestada(self):
        bueno = PARRAFO_GL4662.replace(
            "DEMUESTRAN QUE",
            "DEMUESTRAN QUE LA INTERNACIÓN NO ERA AMBULATORIA: DESPUÉS DE",
        )
        assert el_escrito_contesta(bueno, lo_que_echa_de_menos(CL0101))

    def test_femenino_y_plural_son_la_misma_palabra(self):
        r = lo_que_echa_de_menos(AU0601)
        bueno = (
            "EL DRENAJE NO ES OBLIGATORIO EN TODA CIRUGÍA, PERO ESTA NO FUE UNA CIRUGÍA "
            "PRIMARIA SIMPLE."
        )
        assert el_escrito_contesta(bueno, r)

    def test_interna_no_esta_dentro_de_internacion(self):
        """Se compara palabra por palabra, no por pedazos."""
        r = {"objeto": "RESOLUCION INTERNA", "claves": ["INTERNA"]}
        assert not el_escrito_contesta("LA INTERNACION FUE PERTINENTE.", r)
        assert el_escrito_contesta("LA RESOLUCION INTERNA SE APORTA.", r)


class TestLoQueLeeLaIA:
    def test_la_observacion_va_como_la_pregunta(self):
        instr = instruccion_para_la_ia(lo_que_echa_de_menos(CL0101))
        assert "LO QUE LA ENTIDAD OBJETA EN ESTE SERVICIO" in instr
        assert "PROCEDIMIENTO AMBULATORIO" in instr
        # Con la plantilla del banco, dónde va la respuesta, para que las dos
        # órdenes no se contradigan.
        assert "párrafo de la razón clínica" in instr

    def test_el_reclamo_por_formula_sigue_como_antes(self):
        from tests.test_services.test_el_motor_contesta_lo_que_le_preguntan import (
            GLOSA_AMBULANCIA,
        )

        instr = instruccion_para_la_ia(lo_que_echa_de_menos(GLOSA_AMBULANCIA))
        assert instr.startswith("═══ LO QUE LA ENTIDAD ESTÁ RECLAMANDO")

    def test_la_plantilla_de_otras_familias_deja_contestarla(self):
        from app.services.few_shot_gold import bloque_few_shot_para_prompt

        bloque = bloque_few_shot_para_prompt(
            [{"argumento": "ESE HUS NO ACEPTA GLOSA.", "fuente": "BANCO_HUS", "id": 1}], "TA0201"
        )
        assert "LO QUE LA ENTIDAD OBJETA EN ESTE SERVICIO" in bloque


# ── El dictamen entero, como lo arma el motor ────────────────────────
SOPORTES_538275 = [
    ("factura_electronica", "FEV_900006037_HUS538275.pdf"),
    ("historia_clinica", "HEV_900006037_HUS538275.pdf"),
    ("rips", "RIPS_900006037_HUS538275.json"),
    ("comprobante_recibido_cobro", "CRC_900006037_HUS538275.pdf"),
    ("xml_cufe", "XML_900006037_HUS538275.xml"),
    ("cuv", "CUV_900006037_HUS538275.json"),
    ("otro", "DQX_900006037_HUS538275.pdf"),
    ("epicrisis", "EPI_900006037_HUS538275.pdf"),
    ("hoja_administracion_medicamentos", "HAM_900006037_HUS538275.pdf"),
    ("otros_procedimientos", "OPF_900006037_HUS538275.pdf"),
    ("pde", "PDE_900006037_HUS538275.pdf"),
    ("pdx", "PDX_900006037_HUS538275.pdf"),
    ("otro", "RAN_900006037_HUS538275.pdf"),
]


class _IndiceDeLa538275:
    """Los 13 soportes que el índice del servidor tiene para la factura."""

    def lookup(self, numero_factura):
        return [{"tipo": t, "nombre_archivo": n} for t, n in SOPORTES_538275]

    def stats(self):
        return {}


def _dictamen_entero(monkeypatch, argumento: str) -> str:
    import app.services.soportes_autodiscovery_service as sas
    from app.services.glosa_service import GlosaService

    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceDeLa538275())
    return GlosaService.__new__(GlosaService)._generar_dictamen_html(
        "CL0101",
        "$ 438.400",
        "RE9901",
        "GLOSA NO ACEPTADA",
        argumento,
        "DISPENSARIO MEDICO",
        "CL",
        numero_factura="HUS0000538275",
        normas_clave="ART. 17 LEY 1751 DE 2015",
        servicio="INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE (CUPS 129A02H)",
        contrato="CONTRATO NO. 440-DIGSA/DMBUG-2025",
        tarifa="SOAT/SMLV -20 %",
    )


class TestLosFrenosLeenElArgumento:
    def test_el_dictamen_trae_la_tabla_que_engañaba(self, monkeypatch):
        doc = _dictamen_entero(monkeypatch, _gl4662())
        assert "RELACIÓN DE SOPORTES APORTADOS" in doc
        assert "14-05-2026" in doc and "Historia clínica" in doc

    def test_solo_el_argumento(self, monkeypatch):
        from app.services.glosa_service import _solo_texto_argumento

        texto = _solo_texto_argumento(_dictamen_entero(monkeypatch, _gl4662()))
        assert texto.startswith("ESE HUS NO ACEPTA GLOSA")
        assert texto.endswith("PAGO ÍNTEGRO DE LO FACTURADO.")
        for de_alrededor in ("RELACIÓN DE SOPORTES", "Tarifa pactada", "FUNDAMENTO NORMATIVO"):
            assert de_alrededor not in texto

    def test_el_aviso_de_la_razon_clinica_ya_no_se_engaña(self, monkeypatch):
        """El párrafo del GL-4662 no trae página ni fecha. Con el dictamen entero,
        la tabla de soportes decía que sí."""
        from app.services.few_shot_gold import tiene_razon_clinica
        from app.services.glosa_service import _solo_texto_argumento

        doc = _dictamen_entero(monkeypatch, _gl4662())
        assert tiene_razon_clinica(re.sub(r"<[^>]+>", " ", doc)), "la trampa ya no está"
        assert not tiene_razon_clinica(_solo_texto_argumento(doc))

    def test_con_el_parrafo_de_la_regla_4_si(self, monkeypatch):
        from app.services.few_shot_gold import tiene_razon_clinica
        from app.services.glosa_service import _solo_texto_argumento
        from tests.test_services.test_la_plantilla_cl_con_la_razon_clinica import CON_PARRAFO

        assert tiene_razon_clinica(
            _solo_texto_argumento(_dictamen_entero(monkeypatch, CON_PARRAFO))
        )

    def test_un_argumento_suelto_queda_igual(self):
        from app.services.glosa_service import _solo_texto_argumento

        assert _solo_texto_argumento("  ESE HUS <b>NO</b> ACEPTA&nbsp;LA GLOSA.  ") == (
            "ESE HUS NO ACEPTA LA GLOSA."
        )


class TestLaArgumentacionDeVariosCodigos:
    def test_se_juntan_las_secciones_de_cada_codigo(self):
        """Lo contestado en la sección de otro código también es argumento."""
        from app.services.dictamen_secciones import argumentacion_html
        from app.services.multi_codigo import _wrap_seccion_html

        doc = (
            '<h4 style="x">ARGUMENTACIÓN JURÍDICA</h4>\n'
            '<div style="y">PRINCIPAL <div>ADENTRO</div> SIGUE</div>'
            "<div>📎 RELACIÓN DE SOPORTES APORTADOS</div>"
            + _wrap_seccion_html("TA0201", "LA TARIFA PACTADA ES SOAT -20 %")
        )
        html = argumentacion_html(doc)
        assert "PRINCIPAL" in html and "ADENTRO" in html and "SIGUE" in html
        assert "LA TARIFA PACTADA ES SOAT -20 %" in html
        assert "RELACIÓN DE SOPORTES" not in html

    def test_sin_cierre_no_se_adivina_donde_termina(self):
        from app.services.dictamen_secciones import argumentacion_html

        assert argumentacion_html("<h4>ARGUMENTACIÓN JURÍDICA</h4><div>SIN CIERRE") == ""

    def test_sin_el_bloque_no_hay_argumentacion(self):
        from app.services.dictamen_secciones import argumentacion_html

        assert argumentacion_html("ESE HUS NO ACEPTA LA GLOSA.") == ""
        assert argumentacion_html(None) == ""


class TestConUnBloqueoNingunIndicadorDiceListo:
    CONFIANZA = {
        "score": 0.85,
        "nivel": "alto",
        "color": "#16a34a",
        "recomendacion": "ENVIAR",
        "breakdown": [],
        "faltantes": ["Precedente interno"],
    }
    MOTIVOS = ["Responde a otra cosa: no nombra ni una vez lo que la entidad reclama"]

    def test_la_confianza_no_pasa_de_revisar(self):
        from app.services.confidence_scorer import bajar_por_bloqueo

        c = bajar_por_bloqueo(dict(self.CONFIANZA), self.MOTIVOS)
        assert c["recomendacion"] == "REVISAR"
        assert c["score"] == 0.69
        assert c["nivel"] == "medio"
        assert any("Responde a otra cosa" in f for f in c["faltantes"])
        assert any("no deja radicar" in b["factor"] for b in c["breakdown"])

    def test_sin_bloqueo_no_toca_nada(self):
        from app.services.confidence_scorer import bajar_por_bloqueo

        original = dict(self.CONFIANZA)
        assert bajar_por_bloqueo(original, []) is original
        assert bajar_por_bloqueo(None, self.MOTIVOS) is None

    def test_el_auto_pilot_pide_intervenir(self):
        from app.services.auto_pilot_decision import decidir_auto_envio, frenar_por_bloqueo

        ap = decidir_auto_envio(confianza_score=0.95, valor_objetado_raw="$ 85.000")
        assert ap["auto_enviable"], "el caso tiene que partir de «enviable»"
        frenado = frenar_por_bloqueo(ap, self.MOTIVOS)
        assert not frenado["auto_enviable"]
        assert frenado["estado"] == "INTERVENIR"
        assert any("Responde a otra cosa" in r for r in frenado["razones_contra_envio_auto"])
        assert frenar_por_bloqueo(ap, []) is ap

    def test_el_letrero_no_dice_confianza_alta(self, monkeypatch):
        """Las tres tarjetas de esa corrida decían «🟢 Confianza alta»."""
        from app.services.confianza_dictamen import analizar_confianza

        doc = _dictamen_entero(monkeypatch, _gl4662())
        assert analizar_confianza(doc, numero_contrato="440-DIGSA/DMBUG-2025")["nivel"] == "alta"
        bloqueado = analizar_confianza(doc, numero_contrato="440-DIGSA/DMBUG-2025", bloqueado=True)
        assert bloqueado["nivel"] == "baja"
        assert "NO LISTO" in bloqueado["resumen"]

    def test_el_bloqueo_escrito_en_el_dictamen_tambien_cuenta(self, monkeypatch):
        """Desde Historial la pantalla no sabe del bloqueo: se lee del dictamen."""
        from app.services.confianza_dictamen import analizar_confianza

        doc = _dictamen_entero(monkeypatch, _gl4662()) + (
            "<div><h4>EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ</h4></div>"
        )
        assert analizar_confianza(doc)["nivel"] == "baja"

    def test_el_letrero_lee_el_argumento_y_no_la_tabla(self, monkeypatch):
        """Un argumento sin soportes ni contrato ya no se apoya en la tabla."""
        from app.services.confianza_dictamen import analizar_confianza

        doc = _dictamen_entero(
            monkeypatch,
            "ESE HUS NO ACEPTA LA GLOSA POR LA AUTONOMÍA DEL MÉDICO. SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO.",
        )
        fuentes = analizar_confianza(doc, numero_contrato="440-DIGSA/DMBUG-2025")["fuentes"]
        assert "Soportes clínicos (folios/HC)" not in fuentes
        assert "Contrato real de la EPS" not in fuentes


# ── El motor completo, con lo que contestó la IA en la corrida ────────
async def _motor(monkeypatch, glosa: str, respuesta: str, ejemplos=None, codigo_cl=False):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: list(ejemplos or []))
    # Solo la relación de soportes del dictamen: el resto del motor sigue sin
    # índice, como en las demás pruebas.
    _real = GlosaService._soportes_reales

    def _con_indice(self, numero_factura):
        with monkeypatch.context() as m:
            m.setattr(sas, "get_indexer", lambda: _IndiceDeLa538275())
            return _real(self, numero_factura)

    monkeypatch.setattr(GlosaService, "_soportes_reales", _con_indice)
    sistemas: list[str] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        sistemas.append(system)
        return f"<paciente>N/A</paciente><argumento>{respuesta}</argumento>", "stub"

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="DISPENSARIO MEDICO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000538275",
    )
    resultado = await GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return resultado, sistemas


@pytest.mark.asyncio
async def test_el_motor_bloquea_el_gl4662_y_lo_dice(monkeypatch):
    from tests.test_services.test_la_plantilla_cl_con_la_razon_clinica import BANCO_HUS

    resultado, sistemas = await _motor(monkeypatch, CL0101, _gl4662(), ejemplos=BANCO_HUS)
    assert sistemas, "no se llamó a la IA"
    assert "LO QUE LA ENTIDAD OBJETA EN ESTE SERVICIO" in sistemas[0]
    assert resultado.bloqueado_para_radicar
    assert any("Responde a otra cosa" in m for m in resultado.motivos_bloqueo or [])
    correcciones = resultado.correcciones or []
    # Las dos piden actuar: van a la caja «Revise» (dicen «antes de radicar»).
    no_contesta = [c for c in correcciones if "AMBULATORIO" in c]
    razon = [c for c in correcciones if "no trae la razón clínica" in c]
    assert no_contesta and "antes de radicar" in no_contesta[0].lower()
    assert razon and "antes de radicar" in razon[0].lower()
    if resultado.confianza:
        assert resultado.confianza["recomendacion"] != "ENVIAR"
    if resultado.auto_pilot:
        assert not resultado.auto_pilot["auto_enviable"]


@pytest.mark.asyncio
async def test_el_motor_bloquea_el_gl4661(monkeypatch):
    resultado, _ = await _motor(monkeypatch, AU0602, GL4661)
    assert resultado.bloqueado_para_radicar
    assert any("SUTURA" in c for c in resultado.correcciones or [])


@pytest.mark.asyncio
async def test_si_contesta_la_observacion_no_la_bloquea_por_eso(monkeypatch):
    bueno = GL4661.replace(
        "Y CUMPLE EL ANEXO TARIFARIO CONTRACTUAL.",
        "Y NO ESTÁ INCLUIDA DENTRO DE LOS MATERIALES DEL PROCEDIMIENTO: LA SUTURA SE "
        "LIQUIDA APARTE.",
    )
    resultado, _ = await _motor(monkeypatch, AU0602, bueno)
    assert not any("Responde a otra cosa" in m for m in resultado.motivos_bloqueo or [])


def test_el_informe_de_la_repeticion_explica_el_peor():
    """Con este arreglo, las glosas grabadas de la tarde salen PEOR en la
    repetición: el motor ahora las bloquea. El informe tiene que decir que eso
    puede ser lo buscado, no un daño."""
    from app.services import repeticion_glosas as rep

    peor = rep.Repeticion(
        glosa_id=1,
        factura="HUS0000538275",
        codigo="CL0101",
        eps="DISPENSARIO MEDICO",
        grabada_el="2026-09-28",
        version_grabada="abc",
        estado=rep.PEOR,
        bloqueos_nuevos=["Responde a otra cosa: no nombra ni una vez lo que la entidad reclama"],
    )
    texto = rep.resumen([peor], "def")
    assert "PEOR quiere decir" in texto
    assert "Responde a otra cosa" in texto
    igual = rep.Repeticion(
        glosa_id=2,
        factura="HUS1",
        codigo="TA0201",
        eps="X",
        grabada_el="2026-09-28",
        version_grabada="abc",
        estado=rep.IGUAL,
    )
    assert "PEOR quiere decir" not in rep.resumen([igual], "def")
