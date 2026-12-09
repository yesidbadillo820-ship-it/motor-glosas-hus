"""La ratificada de una aseguradora: quién la contesta y con qué (P-254 y P-275).

La regla del área (DS-13, 25-08-2026): la ratificada lleva su texto fijo, salvo
con las aseguradoras y las ARL, donde el motor analiza el motivo para refutarlo.
Yesid las confirmó el 09-12-2026 al contestar el informe de decisiones (G-73):
«B: confirmo todas».

- P-275: la importación del libro y «⚡ Preparar el día» le escribían la plantilla
  de ratificada sin mirar la entidad. Ahora la dejan para el motor, como la
  extemporánea desde MG-30.
- P-254: POSITIVA ratifica con una fórmula que no dice ningún motivo («…ha sido
  ratificado… entra al PROCESO DE CONCILIACIÓN»). En el libro del 17-11 fueron 12
  grupos ($ 4.687.471) que iban a la IA sin nada que refutar. Sin motivo, va el
  texto fijo de ratificada.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.services.glosa_ratificada import ratificacion_sin_motivo
from app.services.texto_fijo_detector import (
    aplicar_texto_fijo_si_corresponde,
    clasificar_texto_fijo,
    la_ratificada_la_contesta_el_motor,
)

FORMULA = (
    "De manera atenta se informa que el valor glosado de la factura del asunto ha sido "
    "ratificado, si requiere información adicional por favor comuníquese directamente con "
    "el auditor médico ya que esta factura entra al PROCESO DE CONCILIACIÓN"
)
POSITIVA = "C900226715 - POSITIVA COMPAÑIA DE SEGUROS S.A."


def _ratificada(eps: str, **otros) -> SimpleNamespace:
    datos = dict(
        id=1,
        eps=eps,
        tercero_nombre="",
        factura="HUS0000573099",
        estado="RATIFICADA",
        workflow_state="RATIFICADA",
        etapa_recepcion="RATIFICADA",
        decision_eps="",
        radicado_info="",
        referencia="",
        nota_workflow="",
        tipo_glosa_excel="",
        observacion_tecnico="",
        dictamen="",
        modelo_ia="importacion_recepcion",
        codigo_respuesta="",
        radicado_en=None,
        dias_radicacion_dgh=0,
        fecha_radicacion_factura=None,
        fecha_documento_dgh=None,
    )
    datos.update(otros)
    return SimpleNamespace(**datos)


class TestElLoteYPrepararElDiaLaDejanParaElMotor:
    """P-275: `clasificar_texto_fijo` es la regla del lote y de «⚡ Preparar el día»."""

    def test_la_de_una_aseguradora_no_lleva_la_plantilla(self):
        g = _ratificada(POSITIVA)
        assert la_ratificada_la_contesta_el_motor(g)
        assert clasificar_texto_fijo(g) is None

    def test_la_de_una_arl_guardada_con_otro_nombre_tampoco(self):
        """Una ARL importada antes del 17-11 pudo quedar como «SURA EPS»: se mira
        también el tercero de la factura, como en MG-30."""
        g = _ratificada("SURA EPS", tercero_nombre="SEGUROS DE VIDA SURAMERICANA ARL")
        assert clasificar_texto_fijo(g) is None

    def test_el_lote_no_le_escribe_nada(self):
        g = _ratificada(POSITIVA)
        assert aplicar_texto_fijo_si_corresponde(g) is None
        assert g.dictamen == "" and g.codigo_respuesta == ""
        assert g.workflow_state == "RATIFICADA", "sigue esperando su respuesta"

    def test_la_de_una_eps_sigue_con_la_plantilla(self):
        clase = clasificar_texto_fijo(_ratificada("COOSALUD EPS"))
        assert clase is not None and clase["tipo"] == "RATIFICADA"

    def test_la_extemporaneidad_tampoco_se_le_mira(self):
        """La ratificada gana siempre sobre la extemporánea; a la aseguradora no se le
        alega ninguna de las dos desde aquí."""
        g = _ratificada(POSITIVA, dias_radicacion_dgh=40)
        assert clasificar_texto_fijo(g) is None


class TestLaRatificacionSinMotivo:
    """P-254: se reconoce solo la fórmula, escrita completa."""

    def test_la_formula_sola(self):
        assert ratificacion_sin_motivo(FORMULA)
        assert ratificacion_sin_motivo(FORMULA.upper() + ". Gracias.")

    def test_el_codigo_y_las_cifras_no_son_un_motivo(self):
        """Así se pega en «Analizar»: el código, el valor y la observación."""
        assert ratificacion_sin_motivo(f"TA0201 $1.500.000 {FORMULA}")
        assert not ratificacion_sin_motivo(f"TA0201 $1.500.000 TARIFA NO PACTADA {FORMULA}")

    def test_con_un_motivo_no(self):
        assert not ratificacion_sin_motivo(FORMULA + ". La tarifa no corresponde al SOAT.")
        assert not ratificacion_sin_motivo("SE RATIFICA GLOSA POR ESTANCIA NO AUTORIZADA")

    def test_vacia_o_recortada_no(self):
        """Ante la duda hay motivo: va al análisis, como antes."""
        assert not ratificacion_sin_motivo("")
        assert not ratificacion_sin_motivo(FORMULA[:120] + " [observación recortada]")

    def _del_libro(self, *observaciones: str) -> str:
        bloques = [
            f"CONCEPTO {i}: TA0201 — TARIFAS\nServicio/CUPS: 890202 — CONSULTA\n"
            f"Valor objetado: $ 10.000\nObservación EPS: {obs}"
            for i, obs in enumerate(observaciones, start=1)
        ]
        cabeza = "[CONCEPTOS GLOSADOS — DETALLE DGH] Factura HUS0000573099 — 2 concepto(s):"
        return cabeza + "\n" + "\n\n".join(bloques)

    def test_en_el_texto_de_la_importacion_mira_cada_observacion(self):
        assert ratificacion_sin_motivo(self._del_libro(FORMULA, FORMULA.upper()))
        assert not ratificacion_sin_motivo(self._del_libro(FORMULA, "FALTA LA EPICRISIS"))


class TestElMotor:
    """P-254 en «Analizar»: sin motivo, la plantilla y sin la IA."""

    @staticmethod
    def _entorno(monkeypatch):
        for v in (
            "QUALITY_GATE_ENABLED",
            "QUALITY_GATE_ROLLOUT_PCT",
            "TOOL_USE_HABILITADO",
            "MULTI_AGENT_HABILITADO",
            "ANTHROPIC_API_KEY",
            "MULTI_CODIGO_DICTAMENES",
        ):
            monkeypatch.delenv(v, raising=False)
        import app.services.dictamen_directo as dd
        import app.services.glosa_service as gs
        import app.services.validador_dictamen as vd

        monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
        monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
        plantillas = []
        la_de_verdad = gs._ratificacion_con_la_cuenta

        def plantilla(*a, **k):
            plantillas.append(a)
            return la_de_verdad(*a, **k)

        monkeypatch.setattr(gs, "_ratificacion_con_la_cuenta", plantilla)
        return plantillas

    @staticmethod
    def _glosa(texto: str):
        from app.models.schemas import GlosaInput

        return GlosaInput(
            eps="POSITIVA COMPAÑIA DE SEGUROS S.A.",
            etapa="RATIFICACION",
            numero_factura="HUS0000573099",
            tabla_excel=f"TA0201 $1.500.000 {texto}",
            valor_aceptado="0",
        )

    @pytest.mark.asyncio
    async def test_sin_motivo_va_la_plantilla(self, monkeypatch):
        from app.services.glosa_service import GlosaService

        plantillas = self._entorno(monkeypatch)
        r = await GlosaService(groq_api_key=None).analizar(self._glosa(FORMULA), contratos_db={})
        assert plantillas, "la ratificación sin motivo no tomó el texto fijo"
        assert "NO ACEPTA GLOSA RATIFICADA" in r.dictamen.upper()
        assert "no trae un motivo que refutar" in " ".join(r.correcciones or [])

    @pytest.mark.asyncio
    async def test_con_motivo_no_va_la_plantilla(self, monkeypatch):
        from app.services.glosa_service import GlosaService

        plantillas = self._entorno(monkeypatch)
        try:
            await GlosaService(groq_api_key=None).analizar(
                self._glosa("SE RATIFICA GLOSA, LA TARIFA PACTADA ES EL SOAT MENOS 20 %"),
                contratos_db={},
            )
        except Exception:  # noqa: BLE001 — sin IA en la prueba; lo que se mira es la plantilla
            pass
        assert not plantillas, "con un motivo que refutar, la aseguradora va al análisis (DS-13)"
