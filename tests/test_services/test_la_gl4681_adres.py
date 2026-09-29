"""GL-4681, 29-09-2026: el CL0601 del equipo de bomba de infusión (ADRES).

HUS0000411355, ADRES-ACCIDENTES DE TRANSITO, 259 conceptos. El primero:
CL0601, FMQ0158 «EQUIPO DE BOMBA DE INFUSION (ESTANDAR) REF 14001», $72.000.
Lo que objeta el ADRES: el material no está justificado, «SE GLOSA CANTIDAD
(10), DE ACUERDO A DIAS DE ESTANCIA Y PROTOCOLO DE RECAMBIO».

Dos fallas del motor en esa pantalla:

1. **La observación llegó copiada seis veces** (1.715 letras): el export del
   DGH le pone a cada renglón del FMQ0158 la observación de los seis. Pasaba el
   tope de 600, el motor no la reconocía, la IA no recibió que se glosa la
   CANTIDAD y el freno de «el escrito no habla de lo que la entidad pidió» no
   la miró. El escrito salió hablando de la autonomía médica.
2. **«Busque el CUPS real del servicio»** para el FMQ0158, que es un código
   de material: los materiales no tienen CUPS, y con ese código lo glosó el
   ADRES.

Los textos son los de la pantalla. No llevan datos del paciente.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.services.lo_que_pide_la_entidad import (
    _una_sola_copia,
    instruccion_para_la_ia,
    lo_que_echa_de_menos,
    observacion_de_la_entidad,
)

RAIZ = Path(__file__).resolve().parents[2]

UNA = (
    "3206- El material no esta justificado-MATERIAL (EQUIPO DE BOMBA DE INFUSION (ESTANDAR) REF "
    "14001) NO ESTÁ JUSTIFICADO, SE GLOSA CANTIDAD (10), DE ACUERDO A DIAS DE ESTANCIA Y "
    "PROTOCOLO DE RECAMBIO. -EQUIPO DE BOMBA DE INFUSION (ESTANDAR) REF 14001--Dispositivos "
    "Médicos--2017DM-0017403"
)
GLOSA = (
    "CL0601 - Los cargos por dispositivos médicos que vienen relacionados en los soportes de "
    "cobro no son pertinentes - CUPS FMQ0158 - EQUIPO DE BOMBA DE INFUSION (ESTANDAR) REF 14001 "
    "- Valor objetado: $ 72.000 - " + " ".join([UNA] * 6)
)

# El escrito de la pantalla: la plantilla de autonomía médica y un párrafo que
# no dice nada de la cantidad ni del recambio.
ESCRITO = (
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTA NO PERTINENCIA CLÍNICA DEL SERVICIO "
    "PRESTADO, DADO QUE LA PRESCRIPCIÓN Y EJECUCIÓN DEL SERVICIO OBEDECIÓ AL CRITERIO DEL "
    "MÉDICO TRATANTE EN EJERCICIO DE SU AUTONOMÍA PROFESIONAL. FRENTE A LA GLOSA CL0601 POR "
    "VALOR OBJETADO $ 72.000, EL EQUIPO DE BOMBA DE INFUSIÓN (ESTÁNDAR) REF 14001, CUPS "
    "FMQ0158, FUE INDICADO POR EL MÉDICO TRATANTE EN EL MARCO DE LA ATENCIÓN DE URGENCIA POR "
    "ACCIDENTE DE TRÁNSITO, CONFORME A LOS PROTOCOLOS INSTITUCIONALES Y A LA NECESIDAD DE "
    "ADMINISTRAR FLUIDOS Y MEDICAMENTOS DE MANERA CONTINUA DURANTE LA ESTANCIA HOSPITALARIA. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)


# ── 1. La observación copiada seis veces ──────────────────────────────
class TestUnaSolaCopia:
    @pytest.mark.parametrize("veces", [1, 2, 3, 4, 5, 6, 7, 12])
    def test_la_observacion_repetida_queda_en_una(self, veces):
        assert _una_sola_copia(" ".join([UNA] * veces)) == UNA

    def test_si_cambia_una_letra_no_es_la_misma(self):
        """Dos renglones con cantidades distintas no son una copia: se dejan."""
        otra = UNA.replace("CANTIDAD (10)", "CANTIDAD (5)")
        texto = f"{UNA} {otra}"
        assert _una_sola_copia(texto) == texto

    def test_dos_observaciones_distintas_no_se_tocan(self):
        texto = (
            "NO SE EVIDENCIA ORDEN MEDICA DEL PROCEDIMIENTO. "
            "NO SE EVIDENCIA AUTORIZACION DEL PROCEDIMIENTO."
        )
        assert _una_sola_copia(texto) == texto

    def test_lo_muy_corto_no_se_junta(self):
        assert _una_sola_copia("NO NO NO NO") == "NO NO NO NO"


class TestLaObservacionDelAdres:
    def test_se_reconoce(self):
        obs, cabeza = observacion_de_la_entidad(GLOSA)
        assert obs == UNA
        assert cabeza.startswith("CL0601 - Los cargos por dispositivos médicos")

    def test_el_dato_que_la_tumbaba(self):
        """1.715 letras contra un tope de 600; una sola copia cabe."""
        from app.services.lo_que_pide_la_entidad import _TOPE_OBSERVACION

        assert len(" ".join([UNA] * 6)) > _TOPE_OBSERVACION >= len(UNA)

    def test_la_ia_recibe_lo_que_objeta(self):
        bloque = instruccion_para_la_ia(lo_que_echa_de_menos(GLOSA))
        assert bloque.startswith("═══ LO QUE LA ENTIDAD OBJETA EN ESTE SERVICIO")
        assert "SE GLOSA CANTIDAD (10), DE ACUERDO A DIAS DE ESTANCIA Y PROTOCOLO DE RECAMBIO" in (
            bloque
        )
        assert bloque.count("3206-") == 1, "la observación va una vez, no seis"


# ── 2. El código de material ──────────────────────────────────────────
class TestUnMaterialNoTieneCups:
    def test_queda_como_codigo_y_sin_mandar_a_buscar_un_cups(self):
        from app.services.glosa_service import _neutralizar_cups_sin_respaldo

        salida = _neutralizar_cups_sin_respaldo(ESCRITO, GLOSA, "CL0601")
        assert "CÓDIGO FMQ0158" in salida
        assert "CUPS FMQ0158" not in salida
        assert "REVISE EL CÓDIGO" not in salida

    @pytest.mark.parametrize("codigo", ["FMO01143", "QX0070", "FMQ0038"])
    def test_tampoco_los_demas_materiales_de_la_factura(self, codigo):
        from app.services.glosa_service import _neutralizar_cups_sin_respaldo

        texto = f"EL MATERIAL FACTURADO CON CUPS {codigo} FUE UTILIZADO EN LA CIRUGÍA."
        salida = _neutralizar_cups_sin_respaldo(texto, f"CUPS {codigo} - MATERIAL", "SO6101")
        assert f"CÓDIGO {codigo}" in salida
        assert "REVISE EL CÓDIGO" not in salida

    def test_otro_material_que_no_es_el_del_renglon_si_avisa(self):
        """La revisión del 29-09: el material equivocado es justo lo que hay que ver."""
        from app.services.glosa_service import _neutralizar_cups_sin_respaldo

        evidencia = GLOSA + " FMQ0159 BOLSA RECOLECTORA DE ORINA ADULTO"
        texto = ESCRITO.replace("CUPS FMQ0158", "CUPS FMQ0159")
        salida = _neutralizar_cups_sin_respaldo(texto, evidencia, "CL0601")
        assert "CÓDIGO FMQ0159" in salida
        assert "REVISE EL CÓDIGO ANTES DE RADICAR: FMQ0159 es un código de material" in salida
        assert "(FMQ0158)" in salida
        assert "Busque el CUPS real" not in salida

    def test_material_y_procedimiento_juntos(self):
        from app.services.glosa_service import _neutralizar_cups_sin_respaldo

        evidencia = GLOSA + " CUPS 380125 - PROCEDIMIENTO"
        texto = ESCRITO.replace(", FUE INDICADO", ", COLOCADO EN EL CUPS 380125, FUE INDICADO")
        salida = _neutralizar_cups_sin_respaldo(texto, evidencia, "CL0601")
        assert "REVISE EL CÓDIGO ANTES DE RADICAR: 380125 " in salida
        assert "FMQ0158" not in salida.split("REVISE EL CÓDIGO", 1)[1]

    def test_una_protesis_tampoco_tiene_cups(self):
        from app.services.glosa_service import _neutralizar_cups_sin_respaldo

        texto = "SE FACTURÓ EL SOCKET, CUPS AGMO102T, CONFORME A LA ORDEN."
        salida = _neutralizar_cups_sin_respaldo(
            texto, "CUPS AGMO102T - SOCKET - Valor objetado: $ 1 - X", "CL0601"
        )
        assert "CÓDIGO AGMO102T" in salida
        assert "REVISE EL CÓDIGO" not in salida

    def test_un_codigo_de_procedimiento_que_no_esta_en_el_catalogo_sigue_avisando(self):
        """El caso que originó el aviso (GL-134): el 380125 venía del DGH."""
        from app.services.glosa_service import _neutralizar_cups_sin_respaldo

        texto = "EL PROCEDIMIENTO FACTURADO CON CUPS 380125 SE REALIZÓ."
        salida = _neutralizar_cups_sin_respaldo(texto, "CUPS 380125 - PROCEDIMIENTO", "CL0101")
        assert "REVISE EL CÓDIGO ANTES DE RADICAR: 380125" in salida


# ── 3. El motor completo ──────────────────────────────────────────────
class _SinExpediente:
    def lookup(self, numero_factura):
        return []

    def stats(self):
        return {}


async def _motor(monkeypatch, glosa: str = GLOSA, escrito: str = ESCRITO):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    banco = json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))
    (plantilla,) = [
        p["argumento"]
        for p in banco["plantillas"]
        if p["argumento"].startswith(
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTA NO PERTINENCIA CLÍNICA"
        )
    ]
    monkeypatch.setattr(
        fsg,
        "obtener_ejemplos_gold",
        lambda *a, **k: [{"fuente": "BANCO_HUS", "argumento": plantilla, "id": 40}],
    )
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    sistemas: list[str] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        sistemas.append(system)
        return f"<paciente>N/A</paciente><argumento>{escrito}</argumento>", "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="ADRES-ACCIDENTES DE TRANSITO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000411355",
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return resultado, sistemas


@pytest.mark.asyncio
async def test_la_ia_recibe_la_objecion_y_el_freno_la_mira(monkeypatch):
    resultado, sistemas = await _motor(monkeypatch)
    assert sistemas and "LO QUE LA ENTIDAD OBJETA EN ESTE SERVICIO" in sistemas[0]
    assert "PROTOCOLO DE RECAMBIO" in sistemas[0]
    assert "Responde a otra cosa: no contesta lo que la entidad objeta" in (
        resultado.motivos_bloqueo or []
    )
    texto = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", resultado.dictamen or ""))
    assert "CANTIDAD" in texto[texto.find("EL ESCRITO NO HABLA") :]


@pytest.mark.asyncio
async def test_el_dictamen_no_manda_a_buscar_un_cups_para_el_material(monkeypatch):
    resultado, _ = await _motor(monkeypatch)
    assert "REVISE EL CÓDIGO ANTES DE RADICAR" not in (resultado.dictamen or "")
