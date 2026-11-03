"""Las glosas del Excel de recepción se leen enteras: servicio y observación.

Yesid, 03-11-2026, con la pantalla de la glosa #5119 (COMPAÑIA MUNDIAL DE
SEGUROS S.A. SOAT UVB, factura HUS0000555686, SO0201 por $ 79.100). Pegó la
pantalla sin más palabras. Lo que mostraba, con el código de hoy:

* «Servicio objetado: CONSULTA EXTERNA ESPECIALIZADA CÓDIGO 731101». Ese 731101
  es el CENTRO DE COSTO; el servicio glosado es el 39143, «CONSULTA DE CONTROL O
  DE SEGUIMIENTO POR ESPECIALISTA EN NEUROCIRUGIA».
* «EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ», citando la causal del
  catálogo («soportes de cobro que evidencian la realización de la consulta…
  domiciliaria»). La entidad, en su observación, objeta la «orden y/o fórmula
  médica», y de eso sí hablaba el escrito.
* «LA ORDEN MÉDICA SE ENCUENTRA INCORPORADA EN LA HISTORIA CLÍNICA APORTADA,
  FUE SUSCRITA POR EL MÉDICO TRATANTE…» sin que la orden ni la historia
  estuvieran en el expediente, y el freno no lo vio.
* «REVISE EL CÓDIGO… 39143… Busque el CUPS real del servicio y cámbielo». El
  39143 es el código con que la entidad glosó el renglón (código SOAT, Decreto
  2423 de 1996, art. 48: consulta ambulatoria de medicina especializada).

La causa de las dos primeras es una sola: la importación arma el texto en
varias líneas (`recepcion_service.componer_texto_desde_conceptos`: «Servicio/
CUPS:», «Centro de costo:», «Valor objetado:», «Observación EPS:»), y los dos
lectores solo conocían el renglón de una línea de la pantalla («CÓDIGO - causal
- CUPS x - servicio - Valor objetado: $ N - observación»). Sin el renglón, el
extractor se quedó con el primer número de seis cifras del texto, que era el
centro de costo; sin la observación, el motor tomó la causal del catálogo como
lo que pedía la entidad.

Textos de la pantalla, sin datos del paciente.
"""

from __future__ import annotations

from app.services import lo_que_pide_la_entidad as lp
from app.services.recepcion_service import MARCA_TEXTO_CONCEPTOS, _fmt_cop

CAUSAL = (
    "Existe ausencia total, parcial o inconsistencia en los soportes de cobro que evidencian "
    "la realización de la consulta interconsulta o atención (visita) domiciliaria"
)
OBSERVACION = (
    "3372 >> Los cargos reclamados presentan ausencia total o parcial, inconsistencia, "
    "enmendaduras o ilegibilidad en la orden y/o fórmula médica. Sujeto a nueva auditoría. "
    ">> SE APLICA OBJECION PARCIAL 39143 consulta ambulatoria medicina especializada"
)
SERVICIO = "CONSULTA DE CONTROL O DE SEGUIMIENTO POR ESPECIALISTA EN NEUROCIRUGIA"


def _bloque(i: int, causal: str, codigo: str, servicio: str, valor: int, obs: str) -> str:
    lineas = [f"CONCEPTO {i}: {causal} — {CAUSAL}"]
    if codigo or servicio:
        lineas.append("Servicio/CUPS: " + " — ".join(x for x in (codigo, servicio) if x))
    lineas.append("Centro de costo: 731101 - CONSULTA EXTERNA ESPECIALIZADA")
    lineas.append(f"Valor objetado: {_fmt_cop(valor)}")
    lineas.append(f"Observación EPS: {obs}")
    return "\n".join(lineas)


def _lote(*bloques: str) -> str:
    """El texto de `componer_texto_desde_conceptos`, como lo guarda la importación."""
    cabeza = (
        f"{MARCA_TEXTO_CONCEPTOS} — DETALLE DGH] Factura HUS0000555686 — "
        f"{len(bloques)} concepto(s) objetado(s) por la EPS:"
    )
    return "\n\n".join([cabeza, *bloques])


LOTE = _lote(_bloque(1, "SO0201", "39143", SERVICIO, 79100, OBSERVACION))
# El motor pasa el texto en mayúsculas (`texto_base`).
LOTE_MAYUS = LOTE.upper()

ESCRITO = (
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTA AUSENCIA DE ORDEN MÉDICA O PRESCRIPCIÓN "
    "FACULTATIVA, DADO QUE LA ORDEN MÉDICA SE ENCUENTRA INCORPORADA EN LA HISTORIA CLÍNICA "
    "APORTADA, FUE SUSCRITA POR EL MÉDICO TRATANTE CON SU REGISTRO MÉDICO VIGENTE EN LA FECHA "
    "Y HORA PRECEDENTES A LA EJECUCIÓN DEL PROCEDIMIENTO, Y CONTIENE LA IDENTIFICACIÓN DEL "
    "PACIENTE, FECHA Y HORA, DESCRIPCIÓN DEL PROCEDIMIENTO PRESCRITO, JUSTIFICACIÓN CLÍNICA Y "
    "FIRMA-REGISTRO PROFESIONAL, CONFORME AL ARTÍCULO 7° DE LA RESOLUCIÓN 1995 DE 1999 Y A LA "
    "RESOLUCIÓN 839 DE 2017. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA ORDEN MÉDICA. SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)


class TestElServicioDelRenglonDelLote:
    def test_se_lee_el_renglon_del_servicio(self):
        from app.utils.parsers_glosa import _servicio_del_renglon_del_concepto

        for texto in (LOTE, LOTE_MAYUS):
            codigo, descripcion = _servicio_del_renglon_del_concepto(texto)
            assert codigo == "39143"
            assert descripcion.upper() == SERVICIO

    def test_el_centro_de_costo_no_es_el_servicio(self):
        from app.utils.parsers_glosa import _extraer_cups_servicio

        assert _extraer_cups_servicio(LOTE_MAYUS, "")[0] == "39143"

    def test_sin_codigo_en_el_renglon_tampoco_se_toma_el_centro_de_costo(self):
        from app.utils.parsers_glosa import _extraer_cups_servicio

        texto = _lote(_bloque(1, "SO0201", "", SERVICIO, 79100, OBSERVACION)).upper()
        assert _extraer_cups_servicio(texto, "")[0] != "731101"

    def test_la_linea_del_servicio_objetado(self):
        from app.services.glosa_service import _linea_servicio_determinista
        from app.utils.parsers_glosa import _extraer_cups_servicio

        cups = _extraer_cups_servicio(LOTE_MAYUS, "")[0]
        linea = _linea_servicio_determinista(
            cups, "CONSULTA EXTERNA ESPECIALIZADA CÓDIGO 731101", LOTE_MAYUS, "SO0201"
        )
        assert linea.upper() == SERVICIO
        assert "731101" not in linea

    def test_con_dos_conceptos_no_se_adivina_cual(self):
        from app.utils.parsers_glosa import _servicio_del_renglon_del_concepto

        texto = _lote(
            _bloque(1, "SO0201", "39143", SERVICIO, 79100, OBSERVACION),
            _bloque(2, "SO0201", "39145", "CONSULTA DE PRIMERA VEZ", 85000, OBSERVACION),
        )
        assert _servicio_del_renglon_del_concepto(texto) is None
        assert _servicio_del_renglon_del_concepto(texto, "39145")[0] == "39145"

    def test_el_renglon_de_la_pantalla_sigue_igual(self):
        from app.utils.parsers_glosa import _servicio_del_renglon_del_concepto

        pantalla = (
            "SO0201 - "
            + CAUSAL
            + " - CUPS 39143 - "
            + SERVICIO
            + " - Valor objetado: $ 79.100 - "
            + OBSERVACION
        )
        assert _servicio_del_renglon_del_concepto(pantalla) == ("39143", SERVICIO)


class TestLaObservacionDelLote:
    def test_se_lee_la_observacion(self):
        for texto in (LOTE, LOTE_MAYUS):
            obs, cabeza = lp.observacion_de_la_entidad(texto)
            assert "ORDEN Y/O FÓRMULA MÉDICA" in obs.upper()
            assert "OBSERVACIÓN EPS" not in obs.upper()
            assert "VALOR OBJETADO" not in obs.upper()

    def test_lo_que_pide_es_la_orden_y_no_la_causal_del_catalogo(self):
        reclamo = lp.lo_que_echa_de_menos(LOTE_MAYUS)
        assert reclamo["objeto"].upper() == "ORDEN Y/O FÓRMULA MÉDICA"
        assert "DOMICILIARIA" not in reclamo["claves"]
        assert "CENTRO" not in reclamo["claves"]

    def test_el_escrito_que_habla_de_la_orden_contesta(self):
        assert lp.el_escrito_contesta(ESCRITO, lp.lo_que_echa_de_menos(LOTE_MAYUS))

    def test_el_escrito_que_habla_de_otra_cosa_no_contesta(self):
        otro = (
            "ESE HUS NO ACEPTA LA GLOSA. LA TARIFA APLICADA CORRESPONDE AL MANUAL VIGENTE. "
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert not lp.el_escrito_contesta(otro, lp.lo_que_echa_de_menos(LOTE_MAYUS))

    def test_con_dos_conceptos_no_se_adivina_cual(self):
        texto = _lote(
            _bloque(1, "SO0201", "39143", SERVICIO, 79100, OBSERVACION),
            _bloque(2, "SO0201", "39145", "CONSULTA DE PRIMERA VEZ", 85000, "OTRA OBSERVACION"),
        )
        assert lp.observacion_de_la_entidad(texto) == ("", "")

    def test_la_formula_de_la_pantalla_sigue_igual(self):
        reclamo = lp.lo_que_echa_de_menos(
            "SO0101 - EXISTE AUSENCIA TOTAL, PARCIAL O INCONSISTENCIA EN LA EPICRISIS QUE SOPORTA "
            "LA ESTANCIA"
        )
        assert reclamo["objeto"] == "EPICRISIS QUE SOPORTA LA ESTANCIA"


class TestLaOrdenMedicaSinLeerla:
    def _familias(self, soportes: str = "") -> list[str]:
        from app.services.glosa_service import _familias_afirmadas_sin_respaldo

        return _familias_afirmadas_sin_respaldo(ESCRITO, soportes, LOTE_MAYUS)

    def test_decir_lo_que_dice_la_orden_sin_leerla_se_frena(self):
        assert "orden médica" in self._familias()

    def test_con_la_orden_y_la_historia_leidas_no_se_frena(self):
        leidas = "HISTORIA CLINICA  MOTIVO DE CONSULTA ... ORDEN MEDICA  CONTROL POR NEUROCIRUGIA"
        assert self._familias(leidas) == []

    def test_poner_la_orden_a_disposicion_no_es_afirmar_lo_que_dice(self):
        from app.services.glosa_service import _familias_afirmadas_sin_respaldo

        texto = (
            "ESE HUS NO ACEPTA LA GLOSA. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA ORDEN "
            "MÉDICA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert "orden médica" not in _familias_afirmadas_sin_respaldo(texto, "", LOTE_MAYUS)


class TestElCodigoConQueGlosoLaEntidad:
    def test_al_codigo_del_renglon_no_se_le_pide_el_cups_real(self):
        from app.services.glosa_service import _neutralizar_cups_sin_respaldo

        texto = "SE ATENDIÓ LA CONSULTA DE CONTROL CUPS 39143. SE SOLICITA EL LEVANTAMIENTO."
        salida = _neutralizar_cups_sin_respaldo(texto, LOTE_MAYUS, "SO0201")
        assert "39143" in salida
        assert "CUPS 39143" not in salida  # no es un CUPS: queda como «código»
        assert "BUSQUE EL CUPS REAL" not in salida.upper()

    def test_el_centro_de_costo_escrito_como_cups_sigue_avisado(self):
        from app.services.glosa_service import _neutralizar_cups_sin_respaldo

        texto = "SE ATENDIÓ LA CONSULTA EXTERNA CUPS 731101. SE SOLICITA EL LEVANTAMIENTO."
        salida = _neutralizar_cups_sin_respaldo(texto, LOTE_MAYUS, "SO0201")
        assert "REVISE EL CÓDIGO ANTES DE RADICAR: 731101" in salida
