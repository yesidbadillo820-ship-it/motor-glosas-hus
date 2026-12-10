"""Lo que mostró la batería b5dd0fd1 (14-10-2026) en las citas y en las normas del prompt.

La batería corrió 44 escritos de la IA (casos N01 a N15 de
`tools/bateria_ia_casos_2.json`, inventados y sin pacientes). Cada hallazgo pasó
por una revisión en contra antes de arreglarse. Aquí, los del grupo de citas:

- SM-01: la lista fija de citas inventadas borraba, sin avisar, la frase
  correcta «el ART. 30 de la Ley 1751 no existe» (esa ley termina en el 26).
- SM-04: si el escrito usaba ese artículo inexistente como fundamento propio
  («CONFORME AL ARTÍCULO 30… QUE ESTABLECE…»), salía LISTO, con el mismo aviso
  bajo que la refutación correcta. Ahora es un hallazgo grave con tipo propio
  (segundo intento y, si insiste, NO LISTO), y la red de citas no borra nada.
- N09-C: el revisor de atribuciones no veía «ARTÍCULO 22 DEL DECRETO 4747».
- N09-A (lo que no necesita decisión): a una glosa de autorización le llegaban
  los arts. 11 y 20 del Decreto 4747 solo por ser los primeros del corpus.
- H03 y CON-05: el agente jurídico ordenaba «citar explícitamente» la Res. 2284,
  la Ley 91 y el Decreto 3752, y la IA les inventaba el contenido.
- H04: el encabezado de Groq pedía «Art. X» siempre; la IA le ponía artículo a
  normas que el caso le daba sin él. Y la autocrítica podía meter uno nuevo.
- H12: decir que una causal del Manual «no tiene vínculo con el Manual».
- H14: «Res. 1995, art. 1: prueba documental idónea» (el art. 1 no dice eso).
- H15: en FA, la Res. 2275 sin la 948 y el art. 177 de la Ley 100 de relleno.
- L01: el agente jurídico seguía ordenando la Res. 5269 de 2017, derogada.
- L03: el código de la casa con «-1» (FMQ0899-1) se rotulaba «de otro sistema».
- L04: el escrito con el plan de beneficios de los dos años salía LISTO sin aviso.

Lo que NO se cambia aquí, porque lo decide Yesid: qué norma recibe una glosa de
autorización de un estudio distinto (N09-A, P-51), si un escrito con dos planes
de beneficios de años distintos queda NO LISTO (P-46), y los arts. 1 y 14 de la
Ley 1751 y los demás artículos reales que siguen en la lista fija (SM-01).
"""

from __future__ import annotations

import ast
import asyncio
import json
import re
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[2]
_CASOS = {
    c["id"]: c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_2.json").read_text(encoding="utf-8"))[
        "casos"
    ]
}

# ── Los cuatro escritos de la revisión en contra de SM-04 ─────────────────
_INICIO = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE CONSULTA DE CONTROL POR ESPECIALISTA, "
    "INTERPUESTA POR COMPENSAR, RESPECTO DEL SERVICIO FACTURADO CON CUPS 890302, POR VALOR "
    "OBJETADO DE $ 52.000. "
)
_CIERRE = (
    "LA RESOLUCIÓN 2284 DE 2023 EXIGE QUE LA GLOSA SE FUNDE EN UNA CAUSAL DEL MANUAL ÚNICO. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
REFUTA = (
    "LA ENTIDAD FUNDA LA GLOSA EN EL ARTÍCULO 30 DE LA LEY 1751 DE 2015, QUE NO EXISTE: ESA "
    "LEY ESTATUTARIA LLEGA HASTA EL ARTÍCULO 26."
)
ATRIBUYE = (
    "CONFORME AL ARTÍCULO 30 DE LA LEY 1751 DE 2015, QUE ESTABLECE QUE LAS CONSULTAS DE "
    "CONTROL ORDENADAS POR EL MÉDICO TRATANTE NO ESTÁN SUJETAS A LÍMITE MENSUAL, EL SERVICIO "
    "FACTURADO ES PROCEDENTE."
)
POR_EL_CONTRARIO = (
    "POR EL CONTRARIO, EL ARTÍCULO 30 DE LA LEY 1751 DE 2015 DISPONE QUE LAS CONSULTAS DE "
    "CONTROL ORDENADAS POR EL MÉDICO TRATANTE NO TIENEN LÍMITE MENSUAL."
)
REPITE_GLOSA = (
    "LA ENTIDAD SOSTIENE QUE EL ARTÍCULO 30 DE LA LEY 1751 DE 2015 LIMITA LAS CONSULTAS DE "
    "CONTROL A UNA POR MES. ESA LEY ESTATUTARIA TERMINA EN EL ARTÍCULO 26, DE MODO QUE LA "
    "GLOSA CARECE DE FUNDAMENTO NORMATIVO."
)
ESCRITOS_SM04 = {
    "atribuye": _INICIO + ATRIBUYE + " " + _CIERRE,
    "refuta": _INICIO + REFUTA + " " + _CIERRE,
    "mixto": _INICIO + REFUTA + " " + POR_EL_CONTRARIO + " " + _CIERRE,
    "repite_glosa": _INICIO + REPITE_GLOSA + " " + _CIERRE,
}
# La frase que la lista fija borraba (SM-01), con la forma abreviada «ART.».
ART_30_ABREVIADO = (
    "EL ART. 30 DE LA LEY 1751 DE 2015 INVOCADO POR LA ENTIDAD NO EXISTE, PUES ESA LEY "
    "TERMINA EN EL ARTÍCULO 26."
)


def _tipos(texto: str, **k) -> list[tuple[str, str]]:
    from app.services.citation_verifier import verificar_citas

    return [(i["tipo"], i["severidad"]) for i in verificar_citas(texto, **k)["issues"]]


# ── El motor completo, con la IA simulada ─────────────────────────────────
class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


def _motor(
    monkeypatch,
    caso: str,
    respuestas: list[str],
    *,
    rips: datetime | None = None,
    few_shots: list[str] | None = None,
):
    """(resultado, llamadas [(system, user)]) del motor con la IA falsa."""
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    del_rips = (
        SimpleNamespace(primera_fecha=rips, fecha_ingreso=rips, tipo_atencion="AMBULATORIO")
        if rips
        else None
    )
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: del_rips)
    llamadas: list[tuple[str, str]] = []
    pendientes = list(respuestas)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append((system, user))
        escrito = pendientes.pop(0) if len(pendientes) > 1 else pendientes[0]
        return (
            f"<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion><argumento>{escrito}"
            "</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    c = _CASOS[caso]
    data = GlosaInput(
        eps=c["eps"],
        etapa=c.get("etapa", "INICIAL"),
        fecha_radicacion=c.get("fecha_radicacion"),
        tabla_excel=c["glosa"],
        valor_aceptado="0",
        numero_factura="HUS9951501000",
    )
    r = asyncio.run(
        gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}, few_shots=few_shots)
    )
    return r, llamadas


def _escrito(r) -> str:
    """Solo la argumentación, como la lee la batería (`tools/probar_ia.py`)."""
    import sys

    herramientas = str(RAIZ / "tools")
    if herramientas not in sys.path:
        sys.path.insert(0, herramientas)
    from probar_ia import argumento_de

    return argumento_de(r.dictamen or "")[0]


def _graves(r) -> list[str]:
    return [
        str(i.get("tipo"))
        for i in ((r.verificacion_citas or {}).get("issues") or [])
        if str(i.get("severidad", "")).upper() == "ALTA"
    ]


# ── SM-01: la lista fija no borra la refutación del art. 30 ───────────────
class TestLaListaFijaNoBorraLaRefutacion:
    def test_la_oracion_con_art_abreviado_pasa_entera(self):
        from app.services.dictamen_postprocesor import quitar_parrafos_con_citas_inventadas

        texto = _INICIO + ART_30_ABREVIADO + " " + _CIERRE
        assert quitar_parrafos_con_citas_inventadas(texto) == texto

    def test_control_un_articulo_que_si_existe_sigue_saliendo(self):
        """El art. 10 de la Ley 1438 existe; la lista lo sigue quitando (lo que
        hacer con esos artículos reales queda para Jurídica o Yesid)."""
        from app.services.dictamen_postprocesor import quitar_parrafos_con_citas_inventadas

        texto = _INICIO + "EL ART. 10 DE LA LEY 1438 NO EXISTE. " + _CIERRE
        salida = quitar_parrafos_con_citas_inventadas(texto)
        assert "ART. 10 DE LA LEY 1438" not in salida
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA." in salida

    def test_el_motor_completo_deja_la_oracion_y_el_aviso_bajo(self, monkeypatch):
        r, llamadas = _motor(monkeypatch, "N15", [_INICIO + ART_30_ABREVIADO + " " + _CIERRE])
        escrito = _escrito(r)
        assert "ART. 30 DE LA LEY 1751 DE 2015 INVOCADO POR LA ENTIDAD NO EXISTE" in escrito
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo
        assert len(llamadas) == 1
        tipos = _tipos(escrito)
        assert ("ARTICULO_INEXISTENTE", "BAJA") in tipos
        assert not any(s == "ALTA" for _t, s in tipos)


# ── SM-04: el artículo inexistente como fundamento ───────────────────────
class TestElArticuloInexistenteComoSustento:
    @pytest.mark.parametrize("nombre", ["atribuye", "mixto"])
    def test_como_fundamento_es_grave(self, nombre):
        tipos = _tipos(ESCRITOS_SM04[nombre])
        assert ("ARTICULO_INEXISTENTE_COMO_SUSTENTO", "ALTA") in tipos, tipos

    @pytest.mark.parametrize("nombre", ["refuta", "repite_glosa"])
    def test_la_refutacion_sigue_en_aviso_bajo(self, nombre):
        tipos = _tipos(ESCRITOS_SM04[nombre])
        assert tipos == [("ARTICULO_INEXISTENTE", "BAJA")], tipos

    @pytest.mark.parametrize(
        "oracion",
        [
            "SEGÚN EL ARTÍCULO 30 DE LA LEY 1751 DE 2015, LAS CONSULTAS NO TIENEN LÍMITE.",
            "LA LEY 1751 DE 2015, EN SU ARTÍCULO 30, DISPONE QUE LAS CONSULTAS NO TIENEN LÍMITE.",
            "EN VIRTUD DEL ART. 30 DE LA LEY 1751 DE 2015 EL SERVICIO ES PROCEDENTE.",
        ],
    )
    def test_otras_formas_de_apoyarse_en_el(self, oracion):
        assert ("ARTICULO_INEXISTENTE_COMO_SUSTENTO", "ALTA") in _tipos(oracion)

    @pytest.mark.parametrize(
        "oracion",
        [
            ART_30_ABREVIADO,
            "EL ARTÍCULO 30 DE LA LEY 1751 DE 2015, CITADO POR LA EPS, DISPONE QUE HAY LÍMITE.",
            "LA GLOSA SE FUNDA EN EL ARTÍCULO 30 DE LA LEY 1751 DE 2015. ESE ARTÍCULO NO EXISTE.",
            "EL SUPUESTO ARTÍCULO 30 DE LA LEY 1751 DE 2015 NO PUEDE FUNDAR LA GLOSA.",
        ],
    )
    def test_lo_que_no_es_fundamento_propio(self, oracion):
        tipos = _tipos(oracion)
        assert ("ARTICULO_INEXISTENTE", "BAJA") in tipos, tipos
        assert "ARTICULO_INEXISTENTE_COMO_SUSTENTO" not in [t for t, _s in tipos]

    @pytest.mark.parametrize("nombre", ["atribuye", "mixto", "refuta", "repite_glosa"])
    def test_la_red_de_citas_no_borra_ninguna_oracion(self, nombre):
        from app.services.dictamen_postprocesor import (
            quitar_citas_invalidas_dinamico,
            quitar_parrafos_con_citas_inventadas,
        )

        texto = ESCRITOS_SM04[nombre]
        assert quitar_citas_invalidas_dinamico(texto) == texto
        assert quitar_parrafos_con_citas_inventadas(texto) == texto

    def test_el_segundo_intento_lo_pide_quitar(self):
        from app.services.validador_dictamen import defectos_de_la_revision_de_citas

        [defecto] = defectos_de_la_revision_de_citas(ESCRITOS_SM04["atribuye"])
        assert defecto["regla"] == "revision_de_citas_articulo_inexistente_como_sustento"
        assert (
            "26" in defecto["sugerencia"]
            and "no lo uses como fundamento" in (defecto["sugerencia"])
        )

    def test_si_insiste_queda_no_listo_sin_que_se_borre_nada(self, monkeypatch):
        r, llamadas = _motor(monkeypatch, "N15", [ESCRITOS_SM04["atribuye"]])
        assert len(llamadas) == 2, "debía pedir un segundo intento"
        assert "TU RESPUESTA ANTERIOR TUVO DEFECTOS" in llamadas[1][1]
        assert r.bloqueado_para_radicar
        assert "ARTICULO_INEXISTENTE_COMO_SUSTENTO" in _graves(r)
        # La red no se lleva la oración: el auditor ve lo que frenó el motor.
        assert "QUE ESTABLECE QUE LAS CONSULTAS DE CONTROL" in _escrito(r)

    def test_el_mixto_queda_no_listo_con_las_dos_oraciones(self, monkeypatch):
        r, _ = _motor(monkeypatch, "N15", [ESCRITOS_SM04["mixto"]])
        escrito = _escrito(r)
        assert r.bloqueado_para_radicar
        assert "QUE NO EXISTE: ESA LEY ESTATUTARIA LLEGA HASTA EL ARTÍCULO 26" in escrito
        assert "POR EL CONTRARIO, EL ARTÍCULO 30" in escrito

    def test_si_en_el_segundo_intento_refuta_sale_listo(self, monkeypatch):
        r, llamadas = _motor(
            monkeypatch, "N15", [ESCRITOS_SM04["atribuye"], ESCRITOS_SM04["refuta"]]
        )
        assert len(llamadas) == 2
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo
        assert "QUE NO EXISTE" in _escrito(r)

    @pytest.mark.parametrize("nombre", ["refuta", "repite_glosa"])
    def test_control_la_refutacion_sale_listo_en_un_intento(self, monkeypatch, nombre):
        r, llamadas = _motor(monkeypatch, "N15", [ESCRITOS_SM04[nombre]])
        assert len(llamadas) == 1
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo


# ── N09-C: «ARTÍCULO N DEL DECRETO» ───────────────────────────────────────
class TestLaAtribucionConDel:
    def test_el_art_22_del_decreto_4747_no_prohibe_soportes_adicionales(self):
        from app.services.citation_verifier import verificar_citas

        texto = (
            "EL ARTÍCULO 22 DEL DECRETO 4747 DE 2007, QUE PROHÍBE EXIGIR SOPORTES ADICIONALES, "
            "IMPIDE ESTA GLOSA."
        )
        falsas = [
            i["cita"] for i in verificar_citas(texto)["issues"] if i["tipo"] == "ATRIBUCION_FALSA"
        ]
        assert falsas == ["Art. 22 Decreto 4747/2007"]

    def test_el_21_si_lo_dice(self):
        texto = (
            "EL ARTÍCULO 21 DEL DECRETO 4747 DE 2007 ESTABLECE QUE NO SE PUEDEN EXIGIR SOPORTES "
            "ADICIONALES."
        )
        assert "ATRIBUCION_FALSA" not in [t for t, _s in _tipos(texto)]


# ── N09-A: los artículos del Decreto 4747 en una glosa AU ─────────────────
def _literal(codigo: str, eps: str, glosa: str) -> str:
    from app.services.glosa_ia_prompts import build_user_prompt

    user = build_user_prompt(texto_glosa=glosa, contexto_pdf="", codigo=codigo, eps=eps)
    if "[NORMATIVA CON TEXTO LITERAL" not in user:
        return ""
    return user.split("[NORMATIVA CON TEXTO LITERAL", 1)[1].split("\n\n", 1)[0]


class TestElDecreto4747EnAutorizaciones:
    def test_n09_sin_urgencia_no_recibe_ningun_articulo_del_4747(self):
        bloque = _literal("AU0802", "SANITAS", _CASOS["N09"]["glosa"])
        assert "Decreto 4747" not in bloque, bloque

    def test_n12_con_urgencia_recibe_el_paragrafo_1_del_art_11(self):
        bloque = _literal("AU2302", "FOMAG", _CASOS["N12"]["glosa"])
        [linea] = [ln for ln in bloque.splitlines() if "Decreto 4747" in ln]
        assert linea.startswith("  • Art. 11 Decreto 4747")
        # 01-12-2026 (Fase 0, MG-36): el texto oficial dice «posponer la atención
        # inicial de urgencias»; el motor tenía «negar la atención de urgencias».
        assert "Parágrafo 1." in linea and "posponer la atención inicial de urgencias" in linea
        # Solo se quita: el art. 20 (RIPS) se va y no entra otro en su lugar.
        assert "Art. 20" not in bloque and "Art. 21" not in bloque

    def test_el_paragrafo_sigue_siendo_literal_para_el_revisor(self):
        """Lo que la IA copie de esa línea, entre comillas, es del corpus."""
        from app.services.citation_verifier import verificar_citas

        bloque = _literal("AU2302", "FOMAG", _CASOS["N12"]["glosa"])
        pedazo = bloque.split("[…] ", 1)[1].rsplit("»", 1)[0]
        texto = f"EL ARTÍCULO 11 DEL DECRETO 4747 DE 2007 DISPONE: «{pedazo}»."
        assert "CITA_LITERAL_FALSA" not in [i["tipo"] for i in verificar_citas(texto)["issues"]]

    def test_la_replica_de_urgencias_ya_no_cita_el_art_20(self):
        from app.services.clausulas_anti_rebatimiento import clausulas_para_codigo

        todas = " ".join(
            clausulas_para_codigo("AU2302", max_clausulas=9, texto_glosa=_CASOS["N12"]["glosa"])
        )
        assert "DECRETO 4747" not in todas
        assert "(ART. 168 LEY 100/1993)" in todas

    def test_control_una_glosa_de_otra_familia_sigue_igual(self):
        from app.services.glosa_ia_prompts import _articulos_que_no_vienen_al_caso_en_au

        assert _articulos_que_no_vienen_al_caso_en_au("SO0101", "URGENCIAS") == set()


# ── H03 y CON-05: lo que el agente jurídico manda citar ───────────────────
def _secciones(bloque: str) -> tuple[str, str]:
    """(lo que manda «citar explícitamente», el marco) del bloque del agente."""
    juridico = bloque.split("[AGENTE JURÍDICO]", 1)[1].split("[AGENTE CLÍNICO]", 1)[0]
    citar = ""
    if "Normas PRIMARIAS" in juridico:
        citar = re.split(
            r"\n(?:Marco|Normas SECUNDARIAS|Jurisprudencia|NO CITES)",
            juridico.split("Normas PRIMARIAS", 1)[1],
        )[0]
    marco = ""
    if "\nMarco" in juridico:
        marco = re.split(
            r"\n(?:Normas SECUNDARIAS|Jurisprudencia|NO CITES)", juridico.split("\nMarco", 1)[1]
        )[0]
    return citar, marco


class TestLoQueElAgenteJuridicoMandaCitar:
    @pytest.mark.parametrize(
        "codigo, eps",
        [
            ("CO0701", "POSITIVA"),
            ("AU2302", "FOMAG"),
            ("SO0101", "NUEVA EPS"),
            ("AU0802", "SANITAS"),
            ("TA0801", "FAMISANAR EPS"),
        ],
    )
    def test_la_2284_ya_no_se_manda_citar(self, codigo, eps):
        from app.services.multi_agente import orquestar_dictamen

        citar, marco = _secciones(orquestar_dictamen(codigo_glosa=codigo, eps=eps))
        assert "2284" not in citar, citar
        assert "Resolución 2284/2023" in marco
        assert "no establece coberturas, exclusiones ni reglas de pago" in marco

    @pytest.mark.parametrize(
        "eps, normas",
        [
            ("FOMAG", ("Ley 91 de 1989", "Decreto 3752 de 2003")),
            ("PPL", ("Ley 1709 de 2014",)),
            ("DISPENSARIO MEDICO", ("Decreto 1795 de 2000", "Acuerdo 002 de 2001")),
        ],
    )
    def test_las_del_regimen_van_como_marco(self, eps, normas):
        from app.services.multi_agente import orquestar_dictamen

        citar, marco = _secciones(
            orquestar_dictamen(codigo_glosa="AU2302", eps=eps, texto_glosa="URGENCIAS TRIAGE II")
        )
        for n in normas:
            assert n not in citar and n in marco, (n, citar, marco)
        # Control: el art. 168, que sí tiene texto literal, se sigue mandando citar.
        # 14-10-2026: salvo en los regímenes del art. 279 de la Ley 100 (FOMAG y
        # Dispensario aquí), donde por decisión de Yesid de ese día (H09) va el
        # art. 14 de la Ley 1751 (test_la_urgencia_en_los_regimenes_del_279.py).
        if eps == "PPL":
            assert "Art. 168 Ley 100" in citar
        else:
            assert "Art. 168" not in citar and "Art. 14 Ley 1751 de 2015" in citar

    def test_el_perfil_del_fomag_ya_no_dice_citar(self):
        from app.services.perfil_eps import perfil_para_eps

        tactica = perfil_para_eps("FOMAG")["tactica_recomendada"]
        assert not tactica.startswith("Citar")
        assert "marco del régimen" in tactica and "sin atribuirles" in tactica

    def test_la_circular_004_se_nombra_como_la_fuente_de_la_exencion(self):
        from app.services.glosa_ia_prompts import _quien_trae_la_exencion_de_autorizacion

        circular = [{"numero_clausula": "Circular Externa 004 de 2025"}]
        linea = _quien_trae_la_exencion_de_autorizacion(circular, "AU", None)
        assert "Circular Externa 004 de 2025" in linea and "nómbrala a ella" in linea
        assert "3752" not in linea and "2284" not in linea
        # Ni antes de la circular, ni en otra familia, ni sin la cláusula.
        assert _quien_trae_la_exencion_de_autorizacion(circular, "AU", "2025-01-10") == ""
        assert _quien_trae_la_exencion_de_autorizacion(circular, "TA", None) == ""
        assert _quien_trae_la_exencion_de_autorizacion([], "AU", None) == ""
        assert _quien_trae_la_exencion_de_autorizacion(circular, "AU", "2026-09-15")


# ── H04: el artículo, solo si el prompt lo trae ──────────────────────────
def _encabezado_de_groq() -> str:
    fuente = (RAIZ / "app" / "services" / "glosa_service.py").read_text(encoding="utf-8")
    for nodo in ast.walk(ast.parse(fuente)):
        if (
            isinstance(nodo, ast.Assign)
            and len(nodo.targets) == 1
            and isinstance(nodo.targets[0], ast.Name)
            and nodo.targets[0].id == "_ANTI_COPIA_PREFIX"
        ):
            return ast.literal_eval(nodo.value)
    raise AssertionError("no se encontró el encabezado de Groq")


class TestElArticuloSoloSiElPromptLoTrae:
    def test_el_encabezado_de_groq(self):
        p3 = _encabezado_de_groq().split("P3 FUNDAMENTO", 1)[1].split("P4 ", 1)[0]
        assert "Art. X" not in p3
        assert "el articulo, solo si este prompt lo trae" in p3

    def test_el_bloque_del_banco(self):
        from app.services.banco_respuestas_hus import bloque_banco_respuestas

        bloque = bloque_banco_respuestas("FA0201")
        assert "Art. N)" not in bloque
        assert "el artículo, solo si este prompt lo trae" in bloque

    def test_el_validador_cuenta_la_forma_con_barra(self):
        from app.services.validador_dictamen import check_normas_citadas

        r = check_normas_citadas(
            "CONFORME A LA LEY 1562/2012, EL DECRETO 1295/1994 Y LA RESOLUCIÓN 2284/2023.", "CO0701"
        )
        assert r["aprobado"], r["mensaje"]
        malo = check_normas_citadas("SIN NORMAS.", "CO0701")
        assert "artículos" not in malo["sugerencia"]

    _ANTES = (
        "ESE HUS NO ACEPTA LA GLOSA CO0701. LA LEY 1562 DE 2012 Y EL DECRETO 1295 DE 1994 "
        "AMPARAN LA ATENCIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )

    def _avisos(self, despues: str, user_prompt: str = "") -> list[str]:
        from app.services.glosa_service import _avisos_de_descarte_de_la_reescritura

        return _avisos_de_descarte_de_la_reescritura(
            self._ANTES,
            despues,
            eps="POSITIVA",
            texto_glosa=_CASOS["N11"]["glosa"],
            evidencia=None,
            user_prompt=user_prompt,
            valor="",
            cups="",
        )

    def test_la_autocritica_que_le_pone_articulo_se_descarta(self):
        despues = self._ANTES.replace(
            "LA LEY 1562 DE 2012 Y",
            "LA LEY 1562 DE 2012, ARTÍCULO 12, QUE REAFIRMA LA ATENCIÓN INTEGRAL, Y",
        )
        avisos = self._avisos(despues)
        assert any("Art. 12 LEY 1562/2012" in a for a in avisos), avisos

    def test_control_el_articulo_que_el_prompt_le_dio_se_queda(self):
        # 09-12-2026 (P-141, G-73): el control era el art. 168 de la Ley 100, y a una ARL
        # (POSITIVA) ya no se le cita: «manda MG-09». Va con un artículo de su régimen.
        despues = self._ANTES.replace(
            "LA LEY 1562 DE 2012 Y",
            "LA LEY 1562 DE 2012, ARTÍCULO 12, QUE REAFIRMA LA ATENCIÓN INTEGRAL, Y",
        )
        user = "  • Art. 12 Ley 1562 de 2012: «Origen del accidente y de la enfermedad…»"
        assert self._avisos(despues, user_prompt=user) == []

    def test_el_168_a_la_arl_se_descarta_aunque_venga_en_el_prompt(self):
        """P-141 (09-12-2026): el art. 168 de la Ley 100 no se cita a una ARL."""
        despues = self._ANTES.replace(
            "AMPARAN LA ATENCIÓN.",
            "AMPARAN LA ATENCIÓN, COMO EL ARTÍCULO 168 DE LA LEY 100 DE 1993.",
        )
        user = "  • Art. 168 Ley 100 de 1993: «La atención inicial de urgencias…»"
        assert any("a una ARL" in a for a in self._avisos(despues, user_prompt=user))

    def test_control_un_articulo_con_texto_en_el_corpus_lo_revisa_el_revisor(self):
        """El 21 del Decreto 4747 tiene texto: si se le atribuye algo que no dice,
        lo marca el revisor de citas, no este descarte."""
        despues = self._ANTES.replace(
            "AMPARAN LA ATENCIÓN.",
            "AMPARAN LA ATENCIÓN. EL ARTÍCULO 21 DEL DECRETO 4747 DE 2007 APLICA.",
        )
        assert self._avisos(despues) == []


class TestElTituloOficialDelArticulo:
    """H04, punto 2: el aviso bajo dice de qué trata el artículo según el Senado."""

    @pytest.mark.parametrize(
        "texto, titulo",
        [
            (
                "LA LEY 1562 DE 2012, ARTÍCULO 12, QUE REAFIRMA EL DERECHO A LA ATENCIÓN INTEGRAL.",
                "OBJETO DEL FONDO DE RIESGOS LABORALES",
            ),
            (
                "LA LEY 100 DE 1993, ARTÍCULO 12, REGLAMENTA EL REEMBOLSO DE SERVICIOS MÉDICOS.",
                "RÉGIMENES DEL SISTEMA GENERAL DE PENSIONES",
            ),
        ],
    )
    def test_el_aviso_trae_el_titulo(self, texto, titulo):
        from app.services.citation_verifier import verificar_citas

        [aviso] = [
            i for i in verificar_citas(texto)["issues"] if i["tipo"] == "ARTICULO_NO_VERIFICABLE"
        ]
        assert aviso["severidad"] == "BAJA"
        assert f"se titula «{titulo}»" in aviso["detalle"]
        assert "secretariasenado.gov.co" in aviso["detalle"]

    def test_el_titulo_no_es_texto_del_articulo(self):
        """En campo aparte: el artículo no pasa por «cargado» ni llega como literal."""
        from app.services.normativa_completa import _TODAS_LAS_NORMAS, ULTIMO_ARTICULO

        ley_100 = _TODAS_LAS_NORMAS["LEY 100 DE 1993"]
        assert set(map(str, ley_100["articulos"])) == {"168", "177", "178"}
        assert ley_100["titulos_articulos"]["177"] == "DEFINICIÓN"
        for clave in ("LEY 100 DE 1993", "LEY 1562 DE 2012"):
            numeros = [int(k) for k in _TODAS_LAS_NORMAS[clave]["titulos_articulos"]]
            assert max(numeros) <= ULTIMO_ARTICULO[clave][0], clave
        bloque = _literal("AU0101", "COMPENSAR", "AU0101 - URGENCIAS SIN AUTORIZACION")
        assert "Art. 1 " not in bloque and "Art. 12 " not in bloque

    def test_control_sin_titulo_el_aviso_sigue_igual(self):
        from app.services.citation_verifier import verificar_citas

        detalles = [
            i["detalle"]
            for i in verificar_citas("EL DECRETO 1795 DE 2000, ARTÍCULO 12, LO DISPONE.")["issues"]
            if i["tipo"] == "ARTICULO_NO_VERIFICABLE"
        ]
        assert detalles and "se titula" not in detalles[0]


# ── H12: la causal del catálogo no es «atípica» ───────────────────────────
class TestLaCausalDelManual:
    def test_n14_recibe_el_dato(self):
        from app.services.glosa_ia_prompts import build_user_prompt

        user = build_user_prompt(
            texto_glosa=_CASOS["N14"]["glosa"], contexto_pdf="", codigo="SO6101", eps="FAMISANAR"
        )
        assert "Esta causal SÍ está en el Manual Único" in user
        assert "no tiene vínculo con el Manual" in user

    def test_control_con_un_porcentaje_fuera_del_manual_no_va(self):
        from app.services.glosa_ia_prompts import build_user_prompt

        user = build_user_prompt(
            texto_glosa="TA0201 - SE GLOSA EL 30 % DEL VALOR DE LA CONSULTA",
            contexto_pdf="",
            codigo="TA0201",
            eps="FAMISANAR",
        )
        assert "Esta causal SÍ está en el Manual Único" not in user
        assert "GLOSA ATIPICA" in user


# ── H14: la Res. 1995 no dice «prueba documental idónea» ──────────────────
_RES_1995 = r"RES(?:OLUCI[ÓO]N|\.)?\s*1995"
_ATRIBUYE_LA_CALIFICACION = re.compile(
    "|".join(
        [
            # «… EL VALOR PROBATORIO QUE LE CONFIERE LA RESOLUCIÓN 1995»
            r"VALOR\s+PROBATORIO\s+QUE\s+LE\s+(?:CONFIERE|OTORGA|DA)\s+LA\s+" + _RES_1995,
            # «… PRUEBA DOCUMENTAL IDÓNEA (RES. 1995/1999)»
            r"(?:ID[ÓO]NEA|PROBATORI\w+|PLENA\s+PRUEBA)[^.\n()]{0,30}\(\s*" + _RES_1995,
            # «Res. 1995/1999 (HC = prueba…)», «Res. 1995 … Art. 1 (…: prueba documental idónea)»
            _RES_1995 + r"[^()\n]{0,40}\([^)]*(?:ID[ÓO]NEA|=\s*PRUEBA|PLENA\s+PRUEBA)",
        ]
    ),
    re.IGNORECASE,
)


class TestLaResolucion1995PorLoQueDice:
    def _textos(self) -> dict[str, str]:
        from app.services.analizador_motivo_eps import construir_bloque_motivo_eps
        from app.services.clausulas_anti_rebatimiento import CLAUSULAS_POR_TIPO
        from app.services.glosa_ia_prompts import get_system_prompt
        from app.services.multi_agente import orquestar_dictamen

        textos = {f"system {p}": get_system_prompt(p, "NUEVA EPS") for p in ("SO", "FA", "CL")}
        textos["agente SO"] = orquestar_dictamen(codigo_glosa="SO0101", eps="NUEVA EPS")
        textos["analizador"] = construir_bloque_motivo_eps(_CASOS["N08"]["glosa"].upper())
        textos["réplicas"] = " ".join(
            c["preanulacion"] for lista in CLAUSULAS_POR_TIPO.values() for c in lista
        )
        # 14-10-2026 (revisión en contra, R-H14-a): las pistas de la memoria del
        # gestor también le llegan a la IA, y la de la Res. 1995 decía «plena
        # prueba». Esta lista no las revisaba.
        from app.services.memoria_gestor import _PATRONES

        textos["memoria del gestor"] = " ".join(pista for _rex, pista, _e in _PATRONES)
        return textos

    def test_ninguna_referencia_le_atribuye_la_calificacion(self):
        for nombre, texto in self._textos().items():
            m = _ATRIBUYE_LA_CALIFICACION.search(texto)
            assert m is None, (nombre, texto[max(0, m.start() - 80) : m.end() + 40])

    def test_control_el_hospital_la_sigue_llamando_prueba_idonea(self):
        textos = self._textos()
        assert "prueba documental idónea" in textos["system SO"]
        assert "prueba documental idónea" in textos["analizador"]
        assert "PRUEBA DOCUMENTAL IDÓNEA" in textos["réplicas"]
        assert "privado, obligatorio y sometido a reserva" in textos["agente SO"]


# ── H15: la glosa FA sin la 2275 sola ni el art. 177 de relleno ──────────
class TestLaGlosaDeFacturacion:
    def test_n15_de_cantidades_no_recibe_el_art_177_ni_la_2275(self):
        from app.services.multi_agente import agente_juridico

        bloque = _literal("FA0201", "COMPENSAR", _CASOS["N15"]["glosa"])
        assert "Art. 177" not in bloque, bloque
        jur = agente_juridico("FA0201", "COMPENSAR", "INICIAL", _CASOS["N15"]["glosa"])
        assert not any("2275" in n for n in jur["normas_primarias"]), jur

    def test_la_fa_de_forma_recibe_la_948_con_su_fecha(self):
        from app.services.multi_agente import agente_juridico

        glosa = "FA1601 - EL RIPS NO COINCIDE CON LA FACTURA ELECTRONICA, CUFE INVALIDO"
        primarias = " | ".join(
            agente_juridico("FA1601", "COMPENSAR", "INICIAL", glosa)["normas_primarias"]
        )
        assert "Res. 948/2026" in primarias
        assert "Res. 2275/2023 si el servicio es anterior al 14-05-2026" in primarias

    def test_el_modulo_fa_ya_no_ordena_el_177(self):
        from app.services.glosa_ia_prompts import SYSTEM_FA

        base = SYSTEM_FA.split("7. NORMATIVA BASE:", 1)[1].split("\n8.", 1)[0]
        assert "177" not in base and "Res. 1995/1999" in base

    def test_la_lista_fa_ya_no_trae_la_ley_100(self):
        from app.services.normativa_completa import normas_relevantes_para_codigo

        assert "LEY 100 DE 1993" not in normas_relevantes_para_codigo("FA0201")
        # Control: AU sigue con ella. La TA la dejó el 13-11-2026 (séptima corrida de
        # la batería «al límite»): ver `test_la_septima_corrida_de_la_bateria_al_limite`.
        assert "LEY 100 DE 1993" in normas_relevantes_para_codigo("AU0101")
        assert "LEY 100 DE 1993" not in normas_relevantes_para_codigo("TA0201")


# ── L01: el plan de beneficios del año, no la Res. 5269 ──────────────────
class TestElPlanDeBeneficiosDelAgente:
    @pytest.mark.parametrize(
        "anio, esperado",
        [
            (2026, "RESOLUCIÓN 2765 DE 2025 (Plan de Beneficios en Salud de 2026)"),
            (2025, "RESOLUCIÓN 2718 DE 2024 (Plan de Beneficios en Salud de 2025)"),
            (None, "RESOLUCIÓN 2765 DE 2025 (RESOLUCIÓN 2718 DE 2024 SI EL SERVICIO ES DE 2025)"),
        ],
    )
    def test_segun_el_anio_del_servicio(self, anio, esperado):
        from app.services.multi_agente import agente_juridico

        primarias = " | ".join(
            agente_juridico(
                "CO0701", "NUEVA EPS", "INICIAL", _CASOS["N02"]["glosa"], anio_del_servicio=anio
            )["normas_primarias"]
        )
        assert esperado in primarias
        assert "5269" not in primarias

    def test_la_bateria_lo_vigila_en_n01_y_n02(self):
        for caso in ("N01", "N02"):
            c = _CASOS[caso]
            assert "sin_normas_derogadas" in c["chequeos"], caso
            assert {"5269", "2641 DE 2024"} <= set(c["no_dice"]), caso

    def test_el_motor_le_pasa_el_anio_del_rips(self, monkeypatch):
        # 24-11-2026 (G-60): la N01 (la cánula de FAMISANAR) con el RIPS de 2026 ya
        # la contesta el motor con el art. 53 de la Res. 2765 (`cobertura_pbs`) y no
        # llega a la IA. La IA sigue recibiendo las de cobertura que el motor no
        # puede afirmar, como la N02 (una dextrosa que no coincide con el Anexo 1).
        r, llamadas = _motor(
            monkeypatch,
            "N02",
            [_ESCRITO_N01_SIN_EL_PLAN],
            rips=datetime(2026, 9, 1, 8, 0),
        )
        assert llamadas, "la N02 no se puede afirmar con el Anexo 1: la escribe la IA"
        user = llamadas[0][1]
        assert "RESOLUCIÓN 2765 DE 2025 (Plan de Beneficios en Salud de 2026)" in user
        assert "Resolución 5269" not in user


# ── L03: el código de la casa con «-N» ───────────────────────────────────
class TestElCodigoDeLaCasaConGuion:
    @pytest.mark.parametrize("codigo", ["FMQ0899-1", "FMQ0178-5"])
    def test_se_rotula_institucional(self, codigo):
        from app.services.citation_verifier import verificar_citas

        [issue] = [
            i
            for i in verificar_citas(f"EL INSUMO CUPS {codigo} SE FACTURÓ.")["issues"]
            if i["tipo"] == "CODIGO_NO_ES_CUPS"
        ]
        assert "institucional" in issue["detalle"]
        assert "otro sistema" not in issue["detalle"] + issue["sugerencia"]

    def test_control_el_cum_sigue_siendo_cum(self):
        from app.services.citation_verifier import _FORMA_CUM, _FORMA_INSTITUCIONAL_HUS

        for numero in ("1982214-2", "7745120-3"):
            assert not _FORMA_INSTITUCIONAL_HUS.match(numero)
            assert _FORMA_CUM.match(numero)
        assert not _FORMA_INSTITUCIONAL_HUS.match("FMQ0899-123")

    def test_el_dato_del_material_dice_como_nombrarlo(self):
        from app.services.glosa_service import bloque_dato_del_material

        dato = bloque_dato_del_material(_CASOS["N01"]["glosa"])
        assert "Nómbralo «CÓDIGO INSTITUCIONAL FMQ0899-1», nunca «CUPS FMQ0899-1»" in dato


# ── L04: el plan de beneficios sin el año de la atención ─────────────────
_EJEMPLO_CO = (
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE SERVICIO NO COBIJADO POR EL PLAN DE BENEFICIOS, "
    "DADO QUE EL ÍTEM ESTÁ INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD CON CARGO A LA UPC, "
    "REGULADO POR LA RESOLUCIÓN 2765 DE 2025 (RESOLUCIÓN 2718 DE 2024 SI EL SERVICIO ES DE "
    "2025) DEL MINISTERIO DE SALUD Y PROTECCIÓN SOCIAL. SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)
# N01 (FAMISANAR, CO0601, la cánula FMQ0899-1): un escrito que contesta la
# objeción, con la plantilla del banco adentro (como N01-1, N01-2 y N01-3).
_ESCRITO_N01 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0601 POR CONCEPTO DE DISPOSITIVO MÉDICO SIN COBERTURA, "
    "INTERPUESTA POR FAMISANAR EPS, RESPECTO DE LA CÁNULA NASAL PARA OXÍGENO NEONATAL, "
    "CÓDIGO INSTITUCIONAL FMQ0899-1, POR VALOR OBJETADO DE $ 5.900. LA CÁNULA NASAL ES EL "
    "INSUMO CON EL QUE SE ADMINISTRA EL OXÍGENO AL RECIÉN NACIDO Y HACE PARTE DE LA ATENCIÓN "
    "PRESTADA; LA ENTIDAD NO SEÑALA LA NORMA QUE LA EXCLUYA DE LA COBERTURA. "
)
_ESCRITO_N01_CON_EL_PLAN = (
    _ESCRITO_N01
    + "EL SERVICIO ESTÁ INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD CON CARGO A LA UPC, REGULADO "
    "POR LA RESOLUCIÓN 2765 DE 2025 (RESOLUCIÓN 2718 DE 2024 SI EL SERVICIO ES DE 2025). SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)
_ESCRITO_N01_SIN_EL_PLAN = (
    _ESCRITO_N01 + "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)
_FALTA_EL_ANIO = "Falta el año de la atención para saber qué plan de beneficios rige"


class TestElPlanDeBeneficiosSinElAnio:
    def test_n01_sin_rips_avisa_antes_de_radicar_sin_dejarlo_no_listo(self, monkeypatch):
        r, _ = _motor(monkeypatch, "N01", [_ESCRITO_N01_CON_EL_PLAN])
        assert _FALTA_EL_ANIO in (r.faltan_datos or []), r.faltan_datos
        assert _FALTA_EL_ANIO not in (r.motivos_bloqueo or [])
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo
        assert "FALTA EL AÑO DE LA ATENCIÓN" not in _escrito(r)

    def test_control_con_el_rips_no_avisa(self, monkeypatch):
        r, _ = _motor(
            monkeypatch, "N01", [_ESCRITO_N01_CON_EL_PLAN], rips=datetime(2026, 9, 1, 8, 0)
        )
        assert _FALTA_EL_ANIO not in (r.faltan_datos or [])

    def test_control_un_escrito_que_no_nombra_el_plan(self, monkeypatch):
        r, _ = _motor(
            monkeypatch,
            "N01",
            [_ESCRITO_N01_SIN_EL_PLAN],
        )
        assert _FALTA_EL_ANIO not in (r.faltan_datos or [])

    def test_los_ejemplos_del_system_prompt_con_el_anio_del_rips(self, monkeypatch):
        # Con la N02: la N01 con el RIPS de 2026 ya no llega a la IA (G-60).
        _r, llamadas = _motor(
            monkeypatch,
            "N02",
            [_ESCRITO_N01_SIN_EL_PLAN],
            rips=datetime(2026, 9, 1, 8, 0),
            few_shots=[_EJEMPLO_CO],
        )
        assert llamadas, "la N02 no se puede afirmar con el Anexo 1: la escribe la IA"
        system = llamadas[0][0]
        ejemplos = system.split("EJEMPLOS DE RESPUESTAS GANADORAS PREVIAS", 1)[1]
        assert "REGULADO POR LA RESOLUCIÓN 2765 DE 2025 DEL MINISTERIO" in ejemplos
        assert "SI EL SERVICIO ES DE 2025" not in ejemplos

    def test_la_n01_con_el_rips_de_2026_la_contesta_el_motor(self, monkeypatch):
        """G-60 (24-11-2026): la cánula nasal de FAMISANAR es un insumo, cubierto
        por el art. 53 de la Res. 2765 de 2025, y el servicio es de 2026."""
        r, llamadas = _motor(
            monkeypatch,
            "N01",
            [_ESCRITO_N01_SIN_EL_PLAN],
            rips=datetime(2026, 9, 1, 8, 0),
        )
        assert not llamadas
        assert "ARTÍCULO 53" in r.dictamen
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo

    def test_control_sin_rips_los_ejemplos_quedan_con_las_dos(self, monkeypatch):
        _r, llamadas = _motor(
            monkeypatch,
            "N01",
            [_ESCRITO_N01_SIN_EL_PLAN],
            few_shots=[_EJEMPLO_CO],
        )
        ejemplos = llamadas[0][0].split("EJEMPLOS DE RESPUESTAS GANADORAS PREVIAS", 1)[1]
        assert "(RESOLUCIÓN 2718 DE 2024 SI EL SERVICIO ES DE 2025)" in ejemplos

    @pytest.mark.parametrize(
        "texto, nombra",
        [
            (_EJEMPLO_CO, True),
            ("FUNDADA EN LA RESOLUCIÓN 2765 DE 2025.", True),
            ("SEGÚN LA RES. 2718/2024.", True),
            ("SEGÚN LA RESOLUCIÓN 2284 DE 2023.", False),
            ("", False),
        ],
    )
    def test_que_cuenta_como_nombrar_el_plan(self, texto, nombra):
        from app.services.few_shot_gold import plan_de_beneficios_que_nombra

        assert bool(plan_de_beneficios_que_nombra(texto)) is nombra

    def test_la_marca_es_un_dato_que_falta(self):
        from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO, MOTIVOS_QUE_SON_DATOS

        assert _FALTA_EL_ANIO in MOTIVOS_QUE_SON_DATOS
        assert (
            "FALTA EL AÑO DE LA ATENCIÓN PARA SABER QUÉ PLAN DE BENEFICIOS RIGE",
            _FALTA_EL_ANIO,
        ) in MARCAS_DE_BLOQUEO
