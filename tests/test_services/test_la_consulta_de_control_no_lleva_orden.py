"""La consulta de control no lleva orden médica aparte: basta el plan de manejo (MG-19).

Yesid, 04-11-2026, a la pregunta que dejó la glosa #5119 (COMPAÑIA MUNDIAL
SOAT, SO0201: «ausencia… en la orden y/o fórmula médica» de una CONSULTA DE
CONTROL O DE SEGUIMIENTO POR ESPECIALISTA EN NEUROCIRUGIA): «basta con el plan
de manejo de la consulta anterior».

El escrito de la IA había defendido una orden médica aparte y dicho lo que
contenía —«FUE SUSCRITA POR EL MÉDICO TRATANTE… Y CONTIENE LA IDENTIFICACIÓN…»—
sin haberla leído. Ahora la IA recibe el argumento del hospital: el control lo
dejó indicado el especialista en el plan de manejo de la consulta anterior.
"""

from __future__ import annotations

import pytest

from app.services import lo_que_pide_la_entidad as lp
from app.services.recepcion_service import MARCA_TEXTO_CONCEPTOS, _fmt_cop

OBS_ORDEN = (
    "3372 >> Los cargos reclamados presentan ausencia total o parcial, inconsistencia, "
    "enmendaduras o ilegibilidad en la orden y/o fórmula médica. Sujeto a nueva auditoría."
)
CONTROL = "CONSULTA DE CONTROL O DE SEGUIMIENTO POR ESPECIALISTA EN NEUROCIRUGIA"


def _lote(codigo: str, servicio: str, obs: str) -> str:
    return (
        f"{MARCA_TEXTO_CONCEPTOS} — DETALLE DGH] Factura HUS0000555686 — 1 concepto(s) "
        "objetado(s) por la EPS:\n\n"
        "CONCEPTO 1: SO0201 — Existe ausencia total, parcial o inconsistencia en los soportes "
        "de cobro que evidencian la realización de la consulta\n"
        f"Servicio/CUPS: {codigo} — {servicio}\n"
        "Centro de costo: 731101 - CONSULTA EXTERNA ESPECIALIZADA\n"
        f"Valor objetado: {_fmt_cop(79100)}\n"
        f"Observación EPS: {obs}"
    ).upper()


def _instruccion(texto: str) -> str:
    return lp.instruccion_para_la_ia(lp.lo_que_echa_de_menos(texto), texto)


class TestLaConsultaDeControl:
    def test_la_ia_recibe_el_plan_de_manejo(self):
        ins = _instruccion(_lote("39143", CONTROL, OBS_ORDEN))
        assert "PLAN DE MANEJO DE LA CONSULTA ANTERIOR" in ins
        assert "MG-19" in ins

    def test_no_se_le_pide_afirmar_lo_que_no_leyo(self):
        ins = _instruccion(_lote("39143", CONTROL, OBS_ORDEN))
        assert "SOLO SI" in ins.upper()
        assert "NO DIGAS QUE EXISTE UNA ORDEN MÉDICA APARTE" in ins.upper()

    def test_tambien_con_el_cups_de_control(self):
        servicio = "CONSULTA DE CONTROL O DE SEGUIMIENTO POR OTRAS ESPECIALIDADES MEDICAS"
        assert "PLAN DE MANEJO" in _instruccion(_lote("890302", servicio, OBS_ORDEN))

    def test_la_instruccion_de_siempre_sigue_ahi(self):
        ins = _instruccion(_lote("39143", CONTROL, OBS_ORDEN))
        assert "CONTESTÁ ESTO" in ins


class TestCuandoNoAplica:
    def test_un_procedimiento_no_es_una_consulta_de_control(self):
        ins = _instruccion(_lote("891509", "ELECTROENCEFALOGRAMA CONVENCIONAL", OBS_ORDEN))
        assert "PLAN DE MANEJO" not in ins

    def test_una_consulta_de_primera_vez_tampoco(self):
        servicio = "CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN NEUROCIRUGIA"
        assert "PLAN DE MANEJO" not in _instruccion(_lote("890272", servicio, OBS_ORDEN))

    def test_si_lo_que_objeta_no_es_la_orden_tampoco(self):
        obs = "NO SE EVIDENCIA LA EPICRISIS DE LA ATENCION"
        assert "PLAN DE MANEJO" not in _instruccion(_lote("39143", CONTROL, obs))

    def test_sin_el_texto_de_la_glosa_queda_como_antes(self):
        reclamo = lp.lo_que_echa_de_menos(_lote("39143", CONTROL, OBS_ORDEN))
        assert "PLAN DE MANEJO" not in lp.instruccion_para_la_ia(reclamo)


class TestLaPlantillaDeLaOrdenMedica:
    """04-11-2026, «Re-analizar con IA» en la #5119: el escrito salió palabra por
    palabra igual al del 14-10. Era la SO-G05 del banco («ÓRDENES MÉDICAS Y
    PRESCRIPCIÓN FACULTATIVA»), que la IA copia sin cambiarla y que defiende una
    orden médica aparte: lo contrario de MG-19. La plantilla que el motor
    corregiría no se sirve (regla del 30-09)."""

    def _no_aplica(self, texto: str) -> str:
        from app.services.few_shot_gold import por_que_la_plantilla_no_aplica

        return por_que_la_plantilla_no_aplica("SO-G05", "SO0201", texto, "MUNDIAL", "")

    def test_en_la_consulta_de_control_no_se_sirve(self):
        assert "MG-19" in self._no_aplica(_lote("39143", CONTROL, OBS_ORDEN))

    def test_con_el_renglon_de_una_linea_tampoco(self):
        """El texto del re-análisis: el renglón en una sola línea, con « — »."""
        texto = (
            "SO0201 — Existe ausencia de soportes de la consulta — CUPS 39143 — "
            + CONTROL
            + " — Valor objetado: $ 79.100 — "
            + OBS_ORDEN
        ).upper()
        assert "MG-19" in self._no_aplica(texto)

    def test_en_un_procedimiento_se_sigue_sirviendo(self):
        texto = _lote("891509", "ELECTROENCEFALOGRAMA CONVENCIONAL", OBS_ORDEN)
        assert self._no_aplica(texto) == ""


# ── MG-20 (04-11-2026): la SO-G05 solo con la orden leída ─────────────────
# Yesid, a la pregunta de qué hacer con la SO-G05, que afirma que la orden
# «FUE SUSCRITA POR EL MÉDICO TRATANTE… Y CONTIENE LA IDENTIFICACIÓN DEL
# PACIENTE…» aunque nadie la haya leído: «Solo con la orden leída». La orden
# está leída si el expediente trae su archivo (OPF) o la historia clínica.
EEG = _lote("891509", "ELECTROENCEFALOGRAMA CONVENCIONAL", OBS_ORDEN)


class TestLaSoG05SoloConLaOrdenLeida:
    def _no_aplica(self, tipos, plantilla: str = "SO-G05") -> str:
        from app.services.few_shot_gold import por_que_la_plantilla_no_aplica

        return por_que_la_plantilla_no_aplica(
            plantilla, "SO0201", EEG, "MUNDIAL", "", tipos_del_expediente=tipos
        )

    def test_sin_la_orden_ni_la_historia_no_se_sirve(self):
        assert "MG-20" in self._no_aplica({"rips", "furips", "factura_electronica"})

    def test_con_la_historia_clinica_se_sirve(self):
        assert self._no_aplica({"historia_clinica", "rips"}) == ""

    def test_con_el_archivo_de_la_orden_se_sirve(self):
        assert self._no_aplica({"otros_procedimientos"}) == ""

    def test_si_no_se_sabe_que_hay_queda_como_antes(self):
        assert self._no_aplica(None) == ""

    def test_las_demas_plantillas_no_cambian(self):
        assert "MG-20" not in self._no_aplica({"rips"}, "SO-G04")

    @pytest.mark.parametrize("eps", ["NUEVA EPS", "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB"])
    def test_la_seleccion_del_banco_la_aparta(self, banco_hus, eps):
        from app.services.few_shot_gold import obtener_ejemplos_gold

        db = banco_hus()
        try:
            # «MUNDIAL» a secas se toma por la ARL, que no lleva plantillas.
            sin = obtener_ejemplos_gold(
                db, eps, "SO0201", texto_glosa=EEG, tipos_del_expediente={"rips"}
            )
            con = obtener_ejemplos_gold(
                db,
                eps,
                "SO0201",
                texto_glosa=EEG,
                tipos_del_expediente={"historia_clinica"},
            )
        finally:
            db.close()
        orden = "PRESUNTA AUSENCIA DE ORDEN MÉDICA O PRESCRIPCIÓN FACULTATIVA"
        assert not any(orden in e["argumento"] for e in sin)
        assert any(orden in e["argumento"] for e in con)
