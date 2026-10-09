"""Con varias causales, el código principal lee solo su parte de la glosa (09-10-2026).

Batería 71cab92a, hallazgo C10. La glosa N24 de la batería (inventada, sin
paciente) trae dos causales, cada una con su valor:

    SO0101 - NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA … Valor objetado: $ 200.000.
    SO0801 - NO SE ADJUNTA LECTURA DE LA RADIOGRAFIA DE TORAX … Valor objetado: $ 50.000

El SO0801 tiene su propia sección en el escrito. Pero el bloque del SO0101
contestó también la radiografía y nombró sus $ 50.000 («POR VALOR OBJETADO DE
$ 200.000 Y $ 50.000 RESPECTIVAMENTE», N24-2): esa plata quedó reclamada dos
veces en el mismo papel.

La causa: desde el 30-09 al código principal se le daba su propio VALOR
(`multi_codigo.valores_por_codigo`), pero seguía leyendo el TEXTO entero de la
glosa, y con él el bloque de sub-conceptos, la lista de lo que afirma la
entidad y el reintento, que le pedían contestar «cada concepto». Los códigos
adicionales sí llevaban la instrucción «el código X tiene su propia sección»;
el principal, no.

Ahora, cuando el reparto por código es seguro y los demás códigos van a salir
en su propia sección, el principal recibe solo su tramo de la glosa y la misma
instrucción. Con un solo código, o sin reparto seguro, nada cambia.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services.reglas_casos_fno import limpiar_ruido_glosa

RAIZ = Path(__file__).resolve().parents[2]
N24 = next(
    c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_2.json").read_text(encoding="utf-8"))[
        "casos"
    ]
    if c["id"] == "N24"
)
CODIGOS_N24 = ["SO0101", "SO0801"]
# Lo que es del SO0801 y no puede llegarle a la IA del SO0101.
DEL_OTRO_CODIGO = ("LECTURA DE LA RADIOGRAFIA", "$ 50.000")

# GL-4966 (COOSALUD, real): el código abre el párrafo y lo cierra pegado a su
# valor. Misma fila que `test_las_corridas_gl4961_a_gl4966.py`.
GL4966 = (
    "COOSALUD ENTIDAD PROMOTORA DE SALUD S.A. \tCL0801\tLos cargos por apoyo diagnóstico "
    "que vienen relacionados en los soportes de cobro no son pertinentes\t906231\tHERPES II "
    "ANTICUERPOS IG M SEMIAUTOMATIZADO O AUTOMATIZADO\t 157.659,00 \t"
    '"TA2901 MAYOR VALOR COBRADO EN SERVICIO (906231-Herpes II ANTICUERPOS Ig M '
    "SEMIAUTOMATIZADO O AUTOMATIZADO)$40659\n"
    "SO3401 GLOSA POR SOPORTE. SE REALIZA VALIDACIÓN DE EPICRISIS IDENTIFICANDO QUE EL "
    "DOCUMENTO NO REGISTRA LAS CONDICIONES CLÍNICAS DE SALIDA. EL SOPORTE NO CONTIENE DE "
    "MANERA COMPLETA LA INFORMACIÓN DEL EGRESO HOSPITALARIO. - SO3401$157659\n"
    "CL0801 GLOSA POR CALIDAD. SE FACTURA EL SERVICIO 906231 - HERPES II ANTICUERPOS IGM "
    "SEMIAUTOMATIZADO O AUTOMATIZADO EN 1 UNIDAD TOTAL. EL EXAMEN NO MOSTRÓ UTILIDAD PARA "
    "DEFINIR EL DIAGNÓSTICO, CONFIGURÁNDOSE FALTA DE PERTINENCIA CLÍNICA. 1 UNIDAD GLOSADA "
    'DE 1 FACTURADA. - CL0801$157659"'
)
# Dos montos iguales: no se sabe cuál es de cuál (caso 5 del 30-09).
GLOSA_SIN_REPARTO = (
    "CO0801 - Servicio no incluido en el plan de beneficios - CUPS 871121 - RADIOGRAFIA DE "
    "TORAX - Valor objetado: $ 86.750. FA0801 - SE FACTURAN 2 RADIOGRAFIAS DE TORAX CUPS "
    "871121 EL MISMO DIA - Valor objetado: $ 86.750"
)
ESCRITO = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE SOPORTES, APLICADA POR FAMISANAR EPS "
    "A LA FACTURA HUS0000999924, POR VALOR OBJETADO DE $ 200.000. LA EPICRISIS DE LA ESTANCIA "
    "HACE PARTE DE LA HISTORIA CLINICA DEL PACIENTE, CONFORME A LA RESOLUCION 1995 DE 1999. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


# ── 1. El tramo de cada código ─────────────────────────────────────────────


class TestElTramoDelCodigo:
    def test_la_glosa_n24_le_da_al_so0101_solo_lo_suyo(self):
        from app.services.multi_codigo import tramo_del_codigo

        tramo = tramo_del_codigo(N24["glosa"].upper(), "SO0101", CODIGOS_N24)
        assert "EPICRISIS DE LA ESTANCIA" in tramo
        assert "$ 200.000" in tramo
        for ajeno in DEL_OTRO_CODIGO + ("SO0801",):
            assert ajeno not in tramo, f"el tramo del SO0101 trae «{ajeno}»"

    def test_el_otro_codigo_tambien_tiene_el_suyo(self):
        from app.services.multi_codigo import tramo_del_codigo

        tramo = tramo_del_codigo(N24["glosa"].upper(), "SO0801", CODIGOS_N24)
        assert "LECTURA DE LA RADIOGRAFIA" in tramo
        assert "EPICRISIS" not in tramo

    def test_la_glosa_real_de_coosalud_que_cierra_cada_causal(self):
        """GL-4966: el CL0801 abre la fila y vuelve con su propio párrafo."""
        from app.services.glosa_service import GlosaService
        from app.services.multi_codigo import tramo_del_codigo

        texto = limpiar_ruido_glosa(GL4966.strip().upper())
        codigos = GlosaService(groq_api_key=None)._extraer_codigos_glosa(texto)
        tramo = tramo_del_codigo(texto, "CL0801", codigos)
        assert "NO SON PERTINENTES" in tramo
        assert "GLOSA POR CALIDAD" in tramo
        # El encabezado sin plata (la entidad) se conserva.
        assert tramo.startswith("COOSALUD ENTIDAD PROMOTORA DE SALUD")
        for ajeno in ("TA2901", "SO3401", "$40659", "EGRESO HOSPITALARIO"):
            assert ajeno not in tramo, f"el tramo del CL0801 trae «{ajeno}»"

    def test_sin_reparto_seguro_no_hay_tramo(self):
        """Si la plata no se pudo repartir, tampoco se sabe dónde termina cada causal."""
        from app.services.multi_codigo import tramo_del_codigo

        assert tramo_del_codigo(GLOSA_SIN_REPARTO.upper(), "CO0801", ["CO0801", "FA0801"]) == ""

    def test_con_un_solo_codigo_no_hay_tramo(self):
        from app.services.multi_codigo import tramo_del_codigo

        assert tramo_del_codigo(N24["glosa"].upper(), "SO0101", ["SO0101"]) == ""

    def test_el_encabezado_con_plata_se_queda_por_fuera(self):
        """El total o el valor de la factura no son de este código."""
        from app.services.multi_codigo import tramo_del_codigo

        texto = (
            "FACTURA HUS0000999924 TOTAL OBJETADO: $ 250.000. SO0101 - NO SE EVIDENCIA "
            "EPICRISIS - VALOR OBJETADO: $ 200.000. SO0801 - NO SE ADJUNTA LECTURA DE LA "
            "RADIOGRAFIA - VALOR OBJETADO: $ 50.000"
        )
        tramo = tramo_del_codigo(texto, "SO0101", CODIGOS_N24)
        assert tramo.startswith("SO0101")
        assert "$ 250.000" not in tramo and "$ 50.000" not in tramo


class TestLaInstruccionDelPrincipal:
    def test_dice_que_el_otro_codigo_tiene_su_propia_seccion(self):
        from app.services.multi_codigo import construir_bloque_instruccion_principal

        bloque = construir_bloque_instruccion_principal("SO0101", CODIGOS_N24, "$ 200.000")
        assert "INSTRUCCIÓN MULTI-CÓDIGO" in bloque
        assert "SO0801 tiene su propia respuesta en otra sección" in bloque
        assert "SOLO la argumentación para el código SO0101" in bloque
        assert "El valor objetado de ESTE código es $ 200.000" in bloque


# ── 2. Lo que recibe la IA en el motor completo ───────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _motor(monkeypatch, glosa: str, eps: str = "FAMISANAR EPS"):
    """El motor completo; la IA y las secciones adicionales, falsas."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    llamadas: list[tuple[str, str]] = []
    secciones: list[dict] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append((system, user))
        return f"<paciente>N/A</paciente><argumento>{ESCRITO}</argumento>", "stub"

    async def fake_qg(**kwargs):
        secciones.append(kwargs)
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999924",
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return resultado, llamadas, secciones


@pytest.mark.asyncio
async def test_la_ia_del_so0101_no_recibe_la_radiografia_ni_sus_50000(monkeypatch):
    _, llamadas, _ = await _motor(monkeypatch, N24["glosa"])
    assert llamadas, "no se llamó a la IA para el código principal"
    for i, (system, user) in enumerate(llamadas, 1):
        for ajeno in DEL_OTRO_CODIGO:
            assert ajeno not in system.upper(), f"llamada {i}: el system trae «{ajeno}»"
            assert ajeno not in user.upper(), f"llamada {i}: el user trae «{ajeno}»"
    # Lo suyo sí le llega, y la instrucción de que el otro va aparte.
    assert "EPICRISIS DE LA ESTANCIA" in llamadas[0][1].upper()
    assert "SO0801 tiene su propia respuesta en otra sección" in llamadas[0][1]


@pytest.mark.asyncio
async def test_la_seccion_del_so0801_sigue_como_antes(monkeypatch):
    """La sección del adicional no se tocó: su valor y la glosa con que se arma."""
    _, _, secciones = await _motor(monkeypatch, N24["glosa"])
    (so0801,) = [s for s in secciones if s["codigo_glosa"] == "SO0801"]
    assert so0801["valor_objetado"] == "$ 50.000"
    assert "LECTURA DE LA RADIOGRAFIA" in so0801["texto_glosa"].upper()


@pytest.mark.asyncio
async def test_con_un_solo_codigo_la_ia_lee_la_glosa_entera(monkeypatch):
    sola = N24["glosa"].split(". SO0801")[0]
    _, llamadas, secciones = await _motor(monkeypatch, sola)
    assert not secciones
    user = llamadas[0][1]
    assert "INSTRUCCIÓN MULTI-CÓDIGO" not in user
    assert "EPICRISIS DE LA ESTANCIA" in user.upper()


@pytest.mark.asyncio
async def test_sin_secciones_por_codigo_el_principal_contesta_todo(monkeypatch):
    """Con MULTI_CODIGO_DICTAMENES=0 nadie más contesta el SO0801: el principal lo ve."""
    monkeypatch.setenv("MULTI_CODIGO_DICTAMENES", "0")
    _, llamadas, secciones = await _motor(monkeypatch, N24["glosa"])
    assert not secciones
    user = llamadas[0][1]
    assert "INSTRUCCIÓN MULTI-CÓDIGO" not in user
    assert "LECTURA DE LA RADIOGRAFIA" in user.upper()
