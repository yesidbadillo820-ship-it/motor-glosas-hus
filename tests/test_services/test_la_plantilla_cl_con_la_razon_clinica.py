"""En pertinencia (CL), la plantilla del banco HUS y además la razón clínica.

28-09-2026, sexta corrida de la HUS0000538275. El CL0101 (GL-4653) salió por
tercera vez con la plantilla CL-G01 («AUTONOMÍA MÉDICA») palabra por palabra,
con «LA ENTIDAD PAGADORA» cambiado por «DISPENSARIO MEDICO». La IA ya recibía
la epicrisis desde el #823, pero el bloque del banco HUS le ordena copiar el
cuerpo legal VERBATIM y solo le deja cambiar el pagador, los valores, el
servicio, el paciente y las fechas. La plantilla no dice por qué hacía falta
la estancia, que es lo que la entidad objeta.

Decisión de Yesid: el cuerpo legal verificado de la plantilla se queda, y en
CL la IA agrega un párrafo con la razón clínica sacada de los soportes, con
el documento, la página y la fecha; si los soportes no la traen, lo dice sin
inventar.

Y un choque que salió al revisarlo: el detector de copia castigaba justo la
copia que el bloque ordena, y pedía un reintento con «reformula con
vocabulario propio». El CL0101 de la sexta corrida se parece 0,91 a su
plantilla; el umbral es 0,55.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services.detector_copia import detectar_copia_gold, similitud_jaccard
from app.services.few_shot_gold import (
    bloque_few_shot_para_prompt,
    es_modo_plantilla,
    tiene_razon_clinica,
)

_BANCO = json.loads(
    (Path(__file__).resolve().parents[2] / "data" / "plantillas_hus_base.json").read_text(
        encoding="utf-8"
    )
)["plantillas"]
CL_G01 = next(p for p in _BANCO if p["codigo_glosa"] == "CL-G01")["argumento"]
# Lo que salió en la sexta corrida (GL-4653): la plantilla con el pagador.
CL0101_GL4653 = CL_G01.replace("LA ENTIDAD PAGADORA", "DISPENSARIO MEDICO")

BANCO_HUS = [{"argumento": CL_G01, "fuente": "BANCO_HUS", "id": 1}]


class TestElBloqueDelBanco:
    def test_en_cl_pide_la_razon_clinica(self):
        bloque = bloque_few_shot_para_prompt(BANCO_HUS, codigo="CL0101")
        assert "④" in bloque
        assert "LA RAZÓN CLÍNICA" in bloque
        assert "ANTES del cierre" in bloque
        assert "NO la inventes" in bloque
        assert "NO cita normas" in bloque
        # La apertura literal que sobrevive a la limpieza de códigos
        # (revisión del 28-09), y sin «CÓDIGO» delante.
        assert "«FRENTE A LA GLOSA <código de la glosa> POR <valor objetado>, …»" in bloque
        assert "No escribas «CÓDIGO» delante del código de la glosa" in bloque
        # La salida de respaldo no nombra documentos que pueden no estar
        # (regla 2.ter del prompt; revisión del 28-09).
        assert "la historia clínica y la epicrisis se aportan" not in bloque
        assert "nombrando solo los documentos del bloque" in bloque
        # No choca con «un párrafo por objeción».
        assert "si la glosa trae varias objeciones" in bloque
        assert "el único párrafo que agregas" not in bloque
        # El cuerpo legal sigue siendo el de la plantilla, palabra por palabra.
        assert "COPIA TODO EL CUERPO LEGAL VERBATIM" in bloque
        assert CL_G01 in bloque

    @pytest.mark.parametrize("codigo", ["TA0201", "SO0101", "FA0101", "", "cl"])
    def test_las_otras_familias_quedan_igual(self, codigo):
        """Solo cambia CL; «cl» en minúscula también es CL."""
        bloque = bloque_few_shot_para_prompt(BANCO_HUS, codigo=codigo)
        sin_codigo = bloque_few_shot_para_prompt(BANCO_HUS)
        if codigo == "cl":
            assert "④" in bloque
        else:
            assert bloque == sin_codigo
            assert "④" not in bloque and "RAZÓN CLÍNICA" not in bloque

    def test_con_ejemplos_mezclados_no_hay_plantilla(self):
        """Mezclado con un histórico, el bloque es de inspiración y no pide
        copiar nada: ahí la regla ④ no aplica."""
        mezcla = BANCO_HUS + [{"argumento": "DICTAMEN GANADOR", "fuente": "GOLD", "id": 2}]
        bloque = bloque_few_shot_para_prompt(mezcla, codigo="CL0101")
        assert "NO copies textualmente" in bloque
        assert "④" not in bloque


class TestElDetectorDeCopia:
    def test_la_sexta_corrida_era_copia_de_la_plantilla(self):
        assert similitud_jaccard(CL0101_GL4653, CL_G01, n=5) > 0.9

    def test_copiar_la_plantilla_del_banco_no_es_defecto(self):
        assert es_modo_plantilla(BANCO_HUS)
        assert detectar_copia_gold(CL0101_GL4653, BANCO_HUS, umbral=0.55) is None

    def test_con_ejemplos_mezclados_la_copia_se_sigue_marcando(self):
        mezcla = BANCO_HUS + [{"argumento": "OTRO TEXTO", "fuente": "GOLD", "id": 2}]
        assert not es_modo_plantilla(mezcla)
        copia = detectar_copia_gold(CL0101_GL4653, mezcla, umbral=0.55)
        assert copia is not None and copia["fuente"] == "BANCO_HUS"


class TestElValidadorDelMotor:
    """El registro del PC (28-09) mostró por qué la plantilla sola pedía otro
    intento a la IA aunque no se castigara la copia: «codigo_glosa_no_mencionado»
    y «valor_no_textual». La plantilla no trae ni el código ni el valor; por eso
    la regla ④ pide empezar el párrafo clínico con los dos."""

    def _reglas(self, argumento: str) -> set[str]:
        from app.services.validador_dictamen import detectar_defectos_criticos

        return {
            d["regla"]
            for d in detectar_defectos_criticos(
                f"<argumento>{argumento}</argumento>",
                codigo_glosa="CL0101",
                valor_objetado="$ 438.400",
            )
        }

    def test_la_plantilla_sola_no_nombra_codigo_ni_valor(self):
        assert {"codigo_glosa_no_mencionado", "valor_no_textual"} <= self._reglas(CL0101_GL4653)

    def test_con_el_parrafo_clinico_ya_no(self):
        parrafo = (
            " FRENTE A LA GLOSA CL0101 POR $ 438.400, SEGÚN LA EPICRISIS, PÁG. 1, LA "
            "PACIENTE FUE LLEVADA A MAMOPLASTIA DE REDUCCIÓN BILATERAL CON DRENES Y "
            "REQUIRIÓ HOSPITALIZACIÓN PARA CONTROL DEL DOLOR Y DEL GASTO DE LOS DRENES."
        )
        con = CL0101_GL4653.replace(
            " SE SOLICITA EL LEVANTAMIENTO", parrafo + " SE SOLICITA EL LEVANTAMIENTO"
        )
        assert not {"codigo_glosa_no_mencionado", "valor_no_textual"} & self._reglas(con)


PARRAFO_CLINICO = (
    " FRENTE A LA GLOSA CL0101 POR $ 438.400, SEGÚN LA EPICRISIS, PÁG. 1, DEL 12-07-2026, LA "
    "PACIENTE FUE LLEVADA A MAMOPLASTIA DE REDUCCIÓN BILATERAL CON DRENES Y REQUIRIÓ "
    "HOSPITALIZACIÓN PARA CONTROL DEL DOLOR Y DEL GASTO DE LOS DRENES."
)
CON_PARRAFO = CL0101_GL4653.replace(
    " SE SOLICITA EL LEVANTAMIENTO", PARRAFO_CLINICO + " SE SOLICITA EL LEVANTAMIENTO"
)
# 08-10-2026: el CL0101 de abajo objeta que era un «PROCEDIMIENTO AMBULATORIO», y
# CON_PARRAFO no lo nombra (el freno «no contesta» lo marca, como en la GL-4653
# real). Desde ese día el reintento le devuelve esa objeción a la IA: este es el
# escrito que la contesta, para las pruebas que no son de ese freno.
CON_PARRAFO_Y_LA_OBJECION = CL0101_GL4653.replace(
    " SE SOLICITA EL LEVANTAMIENTO",
    PARRAFO_CLINICO + " POR ESO NO FUE UN PROCEDIMIENTO AMBULATORIO. SE SOLICITA EL LEVANTAMIENTO",
)


class TestLaAperturaSobreviveALaLimpieza:
    """Revisión del 28-09: la limpieza que borra la causal del cuerpo del
    escrito se llevaba el código en «FRENTE A CL0101», «LA GLOSA (CÓDIGO
    CL0101)»… y dejaba «FRENTE AL, POR $ 438.400». La apertura que pide la
    regla ④ pasa intacta, y el validador sigue conforme después."""

    def test_frente_a_la_glosa_pasa_intacta(self):
        from app.services.glosa_service import _quitar_causal_propia_del_cuerpo
        from app.services.validador_dictamen import detectar_defectos_criticos

        final = _quitar_causal_propia_del_cuerpo(CON_PARRAFO, "CL0101")
        assert "FRENTE A LA GLOSA CL0101 POR $ 438.400" in final
        reglas = {
            d["regla"]
            for d in detectar_defectos_criticos(
                f"<argumento>{final}</argumento>", codigo_glosa="CL0101", valor_objetado="$ 438.400"
            )
        }
        assert not {"codigo_glosa_no_mencionado", "valor_no_textual"} & reglas


class TestSeCompruebaLaRazonClinica:
    """Revisión del 28-09: la regla ④ no se comprobaba. Si la IA la ignoraba,
    salía la plantilla pura, como el GL-4653, sin aviso."""

    @pytest.mark.parametrize(
        "codigo", [p["codigo_glosa"] for p in _BANCO if p["codigo_glosa"].startswith("CL-G")]
    )
    def test_ninguna_plantilla_cl_pasa_por_razon_clinica(self, codigo):
        plantilla = next(p for p in _BANCO if p["codigo_glosa"] == codigo)["argumento"]
        assert not tiene_razon_clinica(plantilla)

    def test_el_parrafo_de_la_regla_4_si(self):
        assert tiene_razon_clinica(CON_PARRAFO)

    def test_la_salida_de_respaldo_tambien(self):
        respaldo = CL0101_GL4653.replace(
            " SE SOLICITA EL LEVANTAMIENTO",
            " LA PERTINENCIA DEL SERVICIO SE SUSTENTA EN LOS SOPORTES CLÍNICOS QUE OBRAN EN EL "
            "EXPEDIENTE. SE SOLICITA EL LEVANTAMIENTO",
        )
        assert tiene_razon_clinica(respaldo)


async def _motor_con_la_ia(monkeypatch, respuestas: list[str]):
    """El motor completo con el validador de verdad; la IA contesta en orden."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: list(BANCO_HUS))
    llamadas: list[str] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        if "PLANTILLA(S) JURÍDICA(S) BASE" not in user:
            return "<argumento></argumento>", "stub"
        llamadas.append(user)
        texto = respuestas[min(len(llamadas), len(respuestas)) - 1]
        return f"<paciente>N/A</paciente><argumento>{texto}</argumento>", "stub"

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="DISPENSARIO MEDICO", etapa="RESPUESTA A GLOSA", tabla_excel=CL0101, valor_aceptado="0"
    )
    resultado = await GlosaService(groq_api_key=None).analizar(
        data, contexto_pdf=EPICRISIS, contratos_db={}
    )
    return resultado, llamadas


@pytest.mark.asyncio
async def test_si_la_ia_copia_pura_se_pide_y_se_dice(monkeypatch):
    resultado, llamadas = await _motor_con_la_ia(monkeypatch, [CL0101_GL4653])
    # 08-10-2026: el reintento pide también contestar «PROCEDIMIENTO
    # AMBULATORIO», que deja el escrito NO LISTO. La IA repite lo mismo, y no
    # hay tercero: sería el mismo pedido.
    assert len(llamadas) == 2, "el reintento no pidió la razón clínica"
    assert "Agrega ANTES del cierre un párrafo" in llamadas[1]
    assert "AMBULATORIO" in llamadas[1].split("TU RESPUESTA ANTERIOR TUVO DEFECTOS CRÍTICOS")[-1]
    assert any("no trae la razón clínica" in c for c in (resultado.correcciones or []))


@pytest.mark.asyncio
async def test_si_en_el_reintento_la_pone_se_queda(monkeypatch):
    resultado, llamadas = await _motor_con_la_ia(
        monkeypatch, [CL0101_GL4653, CON_PARRAFO_Y_LA_OBJECION]
    )
    assert len(llamadas) == 2
    assert "SEGÚN LA EPICRISIS" in resultado.dictamen
    assert not any("no trae la razón clínica" in c for c in (resultado.correcciones or []))


# Una epicrisis sintética, como la que el lector le pasa a la IA.
EPICRISIS = (
    "═══ SOPORTE AUTO (EPI): EPI_900006037_HUS538275.pdf ═══\n\n--- PÁG 1 ---\n"
    "EPICRISIS. PROCEDIMIENTO: MAMOPLASTIA DE REDUCCIÓN BILATERAL. SE DEJAN DRENES "
    "BILATERALES. POSOPERATORIO EN HOSPITALIZACIÓN PARA CONTROL DEL DOLOR Y DEL GASTO "
    "DE LOS DRENES. " * 3
)
CL0101 = (
    "CL0101 - El cargo por estancia sea en observación de urgencias o habitación, que "
    "viene relacionado en los soportes de la factura de venta en salud no es pertinente - "
    "CUPS 129A02H - INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE - Valor "
    "objetado: $ 438.400 - INTERNACIÓN ADULTOS COMPLEJIDAD ALTA HABITACION MÚLTIPLE NO "
    "PERTIENENTE LA INTERNACION PROCEDIMIENTO AMBULATORIO"
)


@pytest.mark.asyncio
async def test_el_motor_completo_con_el_cl0101(monkeypatch):
    """Lo que de verdad recibe la IA, y cuántas veces se la llama, cuando
    contesta copiando la plantilla como en la sexta corrida."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.validador_dictamen as vd
    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: list(BANCO_HUS))
    con_plantilla: list[str] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        if "PLANTILLA(S) JURÍDICA(S) BASE" in user:
            con_plantilla.append(user)
        return f"<paciente>N/A</paciente><argumento>{CON_PARRAFO_Y_LA_OBJECION}</argumento>", "stub"

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="DISPENSARIO MEDICO", etapa="RESPUESTA A GLOSA", tabla_excel=CL0101, valor_aceptado="0"
    )
    await GlosaService(groq_api_key=None).analizar(data, contexto_pdf=EPICRISIS, contratos_db={})
    assert con_plantilla, "el prompt no llevó la plantilla del banco HUS"
    assert "④" in con_plantilla[0] and "LA RAZÓN CLÍNICA" in con_plantilla[0]
    # Sin el reintento de «reformula con vocabulario propio»: la plantilla con
    # su párrafo clínico se parece 0,6 a la plantilla y antes se castigaba.
    assert len(con_plantilla) == 1
