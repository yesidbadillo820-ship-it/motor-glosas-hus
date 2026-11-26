"""El motor no propone aceptar nada (MG-25 y P-251, 26-11-2026).

Yesid, 24-11-2026: «desde el motor no vamos aceptar nada ni parcial ni nada». Y el
26-11-2026, cuando Claude volvió a plantear aceptar la diferencia de la Rx de tórax de la
HUS0000576192 (FAMISANAR): «el motor nunca va aceptar nada a menos que sea como dije las
de pertinencia que esas las contestan las doctoras y avances aceptan».

En esa misma factura, el recuadro «LA CUENTA DE LA TARIFA FAVORECE A LA ENTIDAD: LO DECIDE
EL AUDITOR» terminaba en «Decida si se acepta esa parte… El motor no recomienda defender
el 100 %». Lo mismo decían otros cuatro recuadros, el aviso de la tarifa SOAT del
contrato y el de la entidad sin contrato (MG-23). Ahora dicen que el escrito defiende
toda la glosa y qué revisar antes de radicar.

Las pruebas leen los textos que el motor puede mostrar (las cadenas del código, no los
comentarios), para que ninguno vuelva a pedir decidir si se acepta.

Segunda parte, el mismo día (Yesid, sobre la oración del cobro doble del 30-09: «si
quítelo también, no se acepta nada»): la oración, el reparto por dosis, los tres casos
que el motor aceptaba solo (I, L y M), la IA y la recomendación de la tarifa. Si la IA
escribe que el hospital acepta, o pide ACEPTAR_*, y nadie escribió nada en «Valor
aceptado», el escrito queda NO LISTO y la recomendación pasa a REVISAR.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MODULOS = [
    "app/services/glosa_service.py",
    "app/services/generador/tarifas.py",
    "app/services/tarifa_lookup_service.py",
    "app/services/soat_sin_contrato.py",
    "app/services/marcas_de_bloqueo.py",
    # Segunda parte (26-11-2026).
    "app/services/reglas_casos_fno.py",
    "app/services/hecho_sin_historia_clinica.py",
    "app/services/cobro_doble_y_cantidades.py",
    "app/services/anexos_soportes.py",
    "app/services/multi_agente.py",
    "app/services/auditor_glosa.py",
    "app/services/glosa_ia_prompts.py",
    "app/services/citation_verifier.py",
]
#: Lo que proponía aceptar o dejar de defender.
PROHIBIDO = (
    "no recomienda defender",
    "decida si se acepta",
    "decida si acepta",
    "decida cuánto se defiende",
    "corresponde aceptar ese valor",
    "corresponde aceptar y vuelva",
    "escríbala en «valor aceptado»",
    "la decide el gestor",
    # Segunda parte (26-11-2026).
    "corresponde aceptar",
    "corresponde reconocer",
    "reconoce ese valor",
    "si se confirma el doble cobro",
    "ese hus la acepta",
    "acepta parcialmente la glosa por",
    "aceptación parcial estratégica",
    "aceptar parcialmente",
    "nota crédito interna",
    "escriba lo que se acepta",
)
MG25 = "El escrito defiende toda la glosa: desde el motor no se acepta nada (MG-25)."


def _textos(ruta: str) -> list[str]:
    """Las cadenas del módulo, como las arma Python (las partidas en varios renglones
    salen juntas). Sin docstrings ni comentarios."""
    arbol = ast.parse((RAIZ / ruta).read_text(encoding="utf-8"))
    docstrings = {
        id(n.body[0].value)
        for n in ast.walk(arbol)
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        and n.body
        and isinstance(n.body[0], ast.Expr)
        and isinstance(getattr(n.body[0], "value", None), ast.Constant)
    }
    textos = []
    for n in ast.walk(arbol):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings:
            textos.append(n.value)
        elif isinstance(n, ast.JoinedStr):
            textos.append("".join(v.value for v in n.values if isinstance(v, ast.Constant)))
    return textos


@pytest.mark.parametrize("ruta", MODULOS)
def test_ningun_texto_propone_aceptar(ruta):
    malos = [t for t in _textos(ruta) for p in PROHIBIDO if p in re.sub(r"\s+", " ", t).lower()]
    assert malos == [], f"{ruta}: {malos[:3]}"


def test_los_cinco_recuadros_dicen_que_el_escrito_defiende_todo():
    textos = " ".join(_textos("app/services/glosa_service.py"))
    for titulo in (
        "COBRO DOBLE SEÑALADO: ",
        "DIFERENCIA DE CANTIDADES ",
        "LA CUENTA DE LA TARIFA ",
        "LO OBJETADO SUPERA LA ",
        "LA TARIFA DEPENDE DE LA ",
    ):
        assert titulo in textos, titulo
    # Cada recuadro cierra con la frase; las cadenas vienen partidas en dos.
    fuente = (RAIZ / "app/services/glosa_service.py").read_text(encoding="utf-8")
    juntas = re.sub(r'"\s*\n\s*f?"', "", fuente)
    assert juntas.count("desde el motor no se acepta nada (MG-25).") >= 5


def test_el_aviso_de_la_cuenta_de_la_tarifa_no_pide_decidir():
    fuente = (RAIZ / "app/services/generador/tarifas.py").read_text(encoding="utf-8")
    juntas = re.sub(r'"\s*\n\s*"', "", fuente)
    assert "Antes de radicar, revise cómo sustentar el mayor valor." in juntas


def test_la_entidad_sin_contrato_tampoco_pide_decidir():
    from app.services import soat_sin_contrato as sc

    c = sc.la_cuenta(
        "890701",
        2026,
        "SE RECONOCEN TARIFAS SOAT EXPRESADAS EN UVB, CONFORME A LA NORMATIVIDAD VIGENTE "
        "(CIRCULAR 047 DE 2025) PARA LOS CASOS EN LOS QUE NO EXISTE RELACIÓN CONTRACTUAL "
        "VR FACTURADO $114.900 VR A RECONOCER $90.000 VR GLOSA $24.900",
    )
    texto = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", sc.aviso(c)))
    assert MG25 in texto
    assert "acepta la diferencia" not in texto.lower()
    _, sugerencia = sc.para_la_ia(c)
    assert "Defiende toda la glosa" in sugerencia and "mesa de conciliación" in sugerencia


def test_el_titulo_viejo_del_aviso_no_llega_al_papel():
    """Los escritos guardados antes del 26-11 traen el título de antes."""
    from app.utils.html_a_texto import quitar_cuadros_de_trabajo

    html = (
        "<p>ESE HUS NO ACEPTA LA GLOSA.</p>"
        '<div style="background:#fef3c7"><h4>DECIDA SI ACEPTA LA DIFERENCIA CON EL SOAT EN '
        "UVB</h4><p>Decida si acepta la diferencia antes de radicar.</p></div>"
    )
    limpio = quitar_cuadros_de_trabajo(html)
    assert "ESE HUS NO ACEPTA LA GLOSA" in limpio
    assert "DECIDA SI ACEPTA" not in limpio


# ── Segunda parte (26-11-2026): lo que la IA escribe o pide ──────────────


class TestElEscritoQueAcepta:
    """El freno: el escrito dice que el hospital acepta, y nadie escribió nada en
    «Valor aceptado». No cambia el texto: lo deja NO LISTO."""

    @pytest.mark.parametrize(
        "frase",
        [
            "ESE HUS ACEPTA PARCIALMENTE LA GLOSA POR $ 16.200.",
            "EL HOSPITAL ACEPTA ÚNICAMENTE EL EXCEDENTE DE $ 7.664.",
            "SE ACEPTA LA DIFERENCIA DE $ 16.107 Y SE DEFIENDE EL RESTO.",
            "EL HUS RECONOCE EL VALOR DE LA DIFERENCIA.",
            "LA INSTITUCIÓN ASUME EL EXCEDENTE FACTURADO.",
        ],
    )
    def test_lo_ve(self, frase):
        from app.services import glosa_service as gs

        assert gs.escrito_que_acepta(frase)

    @pytest.mark.parametrize(
        "frase",
        [
            "ESE HUS NO ACEPTA LA GLOSA FA0201.",
            "NO SE ACEPTA LA GLOSA POR LO EXPUESTO.",
            "LA ENTIDAD RECONOCIÓ UN VALOR UNITARIO DE $ 45.000.",
            "EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA SERVICIO Y LO PONDRÁ A DISPOSICIÓN DE LA "
            "ENTIDAD EN LA MESA DE CONCILIACIÓN.",
        ],
    )
    def test_no_lo_ve(self, frase):
        from app.services import glosa_service as gs

        assert gs.escrito_que_acepta(frase) is None

    def test_el_recuadro_frena_y_no_llega_al_papel(self):
        from app.services import glosa_service as gs
        from app.utils.html_a_texto import quitar_cuadros_de_trabajo

        escrito = "<p>ESE HUS ACEPTA PARCIALMENTE LA GLOSA POR $ 16.200.</p>"
        html = escrito + gs.recuadro_escrito_que_acepta(gs.escrito_que_acepta(escrito))
        assert (
            "El escrito acepta una parte y nadie escribió nada en «Valor aceptado»: desde el motor "
            "no se acepta nada"
        ) in gs._bloqueos_para_radicar(html)
        assert gs.TITULO_ESCRITO_QUE_ACEPTA not in quitar_cuadros_de_trabajo(html)


_GLOSA_SO = (
    "SO0101 | HUS0000999001 | NUEVA EPS. FALTA LA EPICRISIS DEL EGRESO DE LA HOSPITALIZACION. "
    "VALOR OBJETADO: $ 50.000"
)


def _la_ia_dice(monkeypatch, accion: str, argumento: str):
    from app.services import glosa_service as gs
    from app.services.glosa_service import GlosaService
    from tests.test_services.test_casos_fno_contradicciones import _preparar_entorno

    _preparar_entorno(monkeypatch)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)

    async def fake(self, system, user, eps="", codigo="", **k):
        return (
            f"<paciente>NO IDENTIFICADO</paciente><accion>{accion}</accion>"
            "<valor_aceptar>$ 20.000</valor_aceptar><valor_defender>$ 30.000</valor_defender>"
            f"<argumento>{argumento}</argumento>",
            "stub-test",
        )

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)


def _analizar(valor_aceptado: str = "0"):
    import asyncio

    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService

    data = GlosaInput(
        eps="NUEVA EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=_GLOSA_SO,
        valor_aceptado=valor_aceptado,
    )
    return asyncio.run(GlosaService(groq_api_key=None).analizar(data, contratos_db={}))


_DEFIENDE = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE SOPORTES, INTERPUESTA POR NUEVA EPS, POR "
    "VALOR OBJETADO DE $ 50.000. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS DEL "
    "EGRESO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


class TestLaAccionDeLaIa:
    def test_si_la_ia_pide_aceptar_parcial_la_recomendacion_es_revisar(self, monkeypatch):
        _la_ia_dice(monkeypatch, "ACEPTAR_PARCIAL", _DEFIENDE)
        r = _analizar()
        assert r.accion_ia == "REVISAR"
        assert float(r.valor_aceptar_ia or 0) == 0.0

    def test_si_la_ia_pide_aceptar_total_tambien(self, monkeypatch):
        _la_ia_dice(monkeypatch, "ACEPTAR_TOTAL", _DEFIENDE)
        r = _analizar()
        assert r.accion_ia == "REVISAR"
        assert float(r.valor_aceptar_ia or 0) == 0.0

    def test_si_el_escrito_acepta_queda_no_listo(self, monkeypatch):
        acepta = _DEFIENDE.replace(
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            "ESE HUS ACEPTA PARCIALMENTE LA GLOSA POR $ 20.000.",
        )
        _la_ia_dice(monkeypatch, "DEFENDER_TOTAL", acepta)
        r = _analizar()
        assert r.bloqueado_para_radicar
        assert (
            "El escrito acepta una parte y nadie escribió nada en «Valor aceptado»: desde el motor "
            "no se acepta nada"
        ) in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"
        assert float(r.valor_aceptar_ia or 0) == 0.0

    def test_lo_que_acepta_el_auditor_va_tal_cual(self, monkeypatch):
        """Con «Valor aceptado» escrito, la aceptación es del auditor: ni freno ni REVISAR."""
        _la_ia_dice(monkeypatch, "DEFENDER_TOTAL", _DEFIENDE)
        r = _analizar(valor_aceptado="20000")
        assert not any("desde el motor no se acepta nada" in m for m in r.motivos_bloqueo or [])
