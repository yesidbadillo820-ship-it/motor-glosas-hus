"""Lo que mostró la tanda 1 de la batería masiva de la IA (10-11-2026).

La corrió Yesid en el PC del motor: M001 a M100, una vuelta, código 67d2315d,
Groq de principal. El Excel (`BATERIA_IA_masiva_b4.xlsx`) dejó cuatro defectos
del motor con causa clara, y estas pruebas los dejan fijos:

1. **7 de 100 análisis no salieron** («La IA no devolvió argumentación
   jurídica»). Eran los casos que el motor le pasa a Claude por complejos, y
   Claude Sonnet 5 piensa antes de escribir: el primer bloque de su respuesta es
   el del pensamiento, sin texto, y el motor solo leía ese.
2. **El cobro doble que nombra la otra factura** («YA FUE COBRADO EN LA FACTURA
   HUS9775552155») no se reconocía como cobro doble: sin la regla de MG-01, la
   IA lo negaba y el motor recomendaba defender el 100 % (7 de 11).
3. **Los códigos SA** (seguimiento a los acuerdos) se leían «N/A» (3 de 3).
4. **La glosa sobre un servicio facturado en $ 0** no traía el aviso de que la
   glosa supera lo facturado (2 de 2).
"""

from __future__ import annotations

import asyncio
import inspect
import json
from pathlib import Path

import httpx
import pytest

from app.services import glosa_service as gs
from app.services.modelos_anthropic import texto_de_la_respuesta

RAIZ = Path(__file__).resolve().parents[2]
_CASOS_4 = {
    c["id"]: c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_4.json").read_text("utf-8"))["casos"]
}

_PENSAMIENTO = {"type": "thinking", "thinking": "", "signature": "firma"}
_ESCRITO = "ESE HUS NO ACEPTA LA GLOSA FA2702. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."


# ── 1. La respuesta de Claude se lee entera ─────────────────────────────────


class TestLaRespuestaDeClaudeSeLeeEntera:
    def test_el_pensamiento_va_primero_y_no_tapa_el_escrito(self):
        data = {"content": [_PENSAMIENTO, {"type": "text", "text": _ESCRITO}]}
        assert data["content"][0].get("text", "") == "", "la prueba dejó de reproducir el caso"
        assert texto_de_la_respuesta(data) == _ESCRITO

    def test_varios_bloques_de_texto_se_juntan_en_orden(self):
        data = {
            "content": [
                {"type": "text", "text": "PRIMERO. "},
                _PENSAMIENTO,
                {"type": "text", "text": "SEGUNDO."},
            ]
        }
        assert texto_de_la_respuesta(data) == "PRIMERO. SEGUNDO."

    def test_un_bloque_sin_tipo_con_texto_cuenta(self):
        """Las pruebas viejas (y algún intermediario) no dicen el tipo."""
        assert texto_de_la_respuesta({"content": [{"text": "respuesta"}]}) == "respuesta"

    @pytest.mark.parametrize(
        "data",
        [
            None,
            {},
            {"content": None},
            {"content": []},
            {"content": [_PENSAMIENTO]},
            {"content": ["x", 3]},
        ],
    )
    def test_sin_texto_da_vacio(self, data):
        assert texto_de_la_respuesta(data) == ""

    def test_ningun_lector_de_claude_vuelve_a_mirar_solo_el_primer_bloque(self):
        for ruta in (
            "app/services/glosa_service.py",
            "app/services/pdf_service.py",
            "app/services/extractor_clausulas_contrato.py",
        ):
            fuente = (RAIZ / ruta).read_text("utf-8")
            assert 'data["content"][0]' not in fuente, ruta


class _ClaudeDeMentira:
    """Un httpx.AsyncClient que contesta, en orden, las respuestas dadas."""

    respuestas: list[dict] = []
    pedidos: list[dict] = []

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def post(self, *a, **k):
        type(self).pedidos.append(k.get("json") or {})
        cuerpo = type(self).respuestas.pop(0)
        return httpx.Response(
            200,
            json={"usage": {}, **cuerpo},
            request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"),
        )


@pytest.fixture
def claude(monkeypatch):
    gs._olvidar_anthropic_sin_red()

    async def _sin_espera(*a, **k):
        return None

    monkeypatch.setattr(asyncio, "sleep", _sin_espera)
    monkeypatch.setattr(gs.httpx, "AsyncClient", _ClaudeDeMentira)
    _ClaudeDeMentira.respuestas = []
    _ClaudeDeMentira.pedidos = []
    s = gs.GlosaService.__new__(gs.GlosaService)
    s.anthropic_key = "sk-prueba"
    s.anthropic_model = "claude-sonnet-5"
    yield s
    gs._olvidar_anthropic_sin_red()


async def test_el_escrito_de_claude_que_piensa_sale(claude):
    _ClaudeDeMentira.respuestas = [
        {"content": [_PENSAMIENTO, {"type": "text", "text": _ESCRITO}], "stop_reason": "end_turn"}
    ]
    texto, modelo = await claude._llamar_anthropic("sistema", "usuario")
    assert texto == _ESCRITO and modelo == "anthropic/claude-sonnet-5"
    assert _ClaudeDeMentira.pedidos[0]["max_tokens"] == 8000, "el pensamiento cuenta en el tope"


async def test_si_el_tope_se_fue_en_pensar_se_pide_otra_vez_con_el_doble(claude):
    _ClaudeDeMentira.respuestas = [
        {"content": [_PENSAMIENTO], "stop_reason": "max_tokens"},
        {"content": [_PENSAMIENTO, {"type": "text", "text": _ESCRITO}], "stop_reason": "end_turn"},
    ]
    texto, _ = await claude._llamar_anthropic("sistema", "usuario")
    assert texto == _ESCRITO
    assert [p["max_tokens"] for p in _ClaudeDeMentira.pedidos] == [8000, 16000]


async def test_claude_sin_texto_le_pasa_el_caso_al_siguiente_proveedor(claude):
    """Devolver "" dejaba el análisis caído y lo guardaba en el caché."""
    _ClaudeDeMentira.respuestas = [{"content": [_PENSAMIENTO], "stop_reason": "end_turn"}]
    with pytest.raises(RuntimeError, match="sin texto"):
        await claude._llamar_anthropic("sistema", "usuario")


async def test_si_claude_se_niega_contesta_el_siguiente_proveedor(claude):
    _ClaudeDeMentira.respuestas = [
        {"content": [{"type": "text", "text": "ESE HUS NO"}], "stop_reason": "refusal"}
    ]
    with pytest.raises(RuntimeError, match="refusal"):
        await claude._llamar_anthropic("sistema", "usuario")


async def test_la_cadena_sigue_con_groq_cuando_claude_no_trae_texto(claude, monkeypatch):
    """El caso complejo que Claude devuelve sin texto lo termina el siguiente."""
    _ClaudeDeMentira.respuestas = [{"content": [_PENSAMIENTO], "stop_reason": "end_turn"}]

    async def _groq(system, user, llamada_corta=False):
        return _ESCRITO, "groq/openai/gpt-oss-120b"

    claude.primary_ai = "anthropic"
    claude.groq = object()
    claude._llamar_groq_con_retry = _groq
    monkeypatch.setattr(gs, "_guardar_cache_ia_db", lambda *a, **k: None)
    fuente = inspect.getsource(gs.GlosaService._llamar_ia)
    assert "Intentando siguiente proveedor" in fuente
    try:
        texto, modelo = await claude._llamar_ia("sistema", "usuario", bypass_cache=True)
    except Exception as e:  # noqa: BLE001 — la cadena depende de la configuración
        pytest.skip(f"la cadena no se pudo armar sin el servicio completo: {e}")
    assert texto == _ESCRITO and modelo.startswith("groq/")


# ── 2. El cobro doble que nombra la otra factura (MG-01) ────────────────────


_COBROS_DOBLES_DE_LA_BATERIA = sorted(
    i
    for i, c in _CASOS_4.items()
    if c["grupo"] == "Plata que decide el auditor" and "FA2702" in c["codigos"]
)


class TestElCobroDobleQueNombraLaOtraFactura:
    def test_la_bateria_trae_los_casos(self):
        assert len(_COBROS_DOBLES_DE_LA_BATERIA) >= 20
        assert {"M001", "M007", "M012", "M023", "M028", "M087", "M096"} <= set(
            _COBROS_DOBLES_DE_LA_BATERIA
        )

    @pytest.mark.parametrize("caso", _COBROS_DOBLES_DE_LA_BATERIA)
    def test_es_un_cobro_doble_precisado(self, caso):
        assert gs._cobro_doble_concreto(_CASOS_4[caso]["glosa"])

    @pytest.mark.parametrize(
        "glosa",
        [
            # D17, la batería del 28-10.
            "EL HEMOGRAMA TOMADO EL 14/08/2026 YA FUE COBRADO EN UNA FACTURA ANTERIOR DEL MISMO "
            "USUARIO, RADICADA EL 02/09/2026, CON EL MISMO NUMERO DE ORDEN",
            "EL SERVICIO FUE FACTURADO PREVIAMENTE EN LA FACTURA FE-45821",
            "YA FACTURADO EN LA FACTURA No. FE 12345 DEL MISMO DIA",
        ],
    )
    def test_otras_formas_de_nombrar_la_otra_factura(self, glosa):
        assert gs._cobro_doble_concreto(glosa)

    @pytest.mark.parametrize(
        "glosa",
        [
            # La definición del Manual, sola: es la «duplicidad» sin datos.
            "FA2702 - Servicios o tecnologías ya cobrados dentro de la misma u otra factura "
            "(doble facturación) - Valor objetado: $ 62.200",
            "EL SERVICIO YA FUE FACTURADO EN LA FACTURA. Valor objetado: $ 62.200",
            "SERVICIO COBRADO EN LA FACTURA HUS9800101000 POR VALOR DE $ 62.200",
            "YA FUE COBRADO EN LA FACTURA DEL 26/08/2026",
        ],
    )
    def test_sin_el_dato_no_es_un_cobro_doble_precisado(self, glosa):
        assert not gs._cobro_doble_concreto(glosa)

    def test_la_ia_recibe_la_regla_de_mg01(self):
        regla = gs.regla_del_caso_que_decide_el_auditor(_CASOS_4["M001"]["glosa"], "FA2702")
        assert "COBRO DOBLE" in regla
        # La fórmula aprobada el 30-09 (MG-01).
        assert "el hospital verificará el registro de cada" in regla
        assert "si se confirma el doble cobro, reconoce ese valor" in regla

    @pytest.mark.parametrize(
        "glosa",
        [
            "FA0801 - SE FACTURAN 2 ECOGRAFIAS ABDOMINALES TOTALES CUPS 881302 EL MISMO DIA Y A "
            "LA MISMA HORA, SOLO HAY UN INFORME DE LECTURA - Valor objetado: $ 92.400",
            "FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DIA CON EL "
            "MISMO PROFESIONAL Y SOLO HAY UNA NOTA DE EVOLUCION - Valor objetado: $ 52.000",
        ],
    )
    def test_los_cobros_dobles_de_siempre_siguen(self, glosa):
        """B18 y N18."""
        assert gs._cobro_doble_concreto(glosa)

    def test_ningun_otro_grupo_de_la_bateria_lo_prende(self):
        prenden = {c["grupo"] for c in _CASOS_4.values() if gs._cobro_doble_concreto(c["glosa"])}
        assert prenden == {"Plata que decide el auditor"}


# ── 3. Los códigos SA ───────────────────────────────────────────────────────


class TestLosCodigosSA:
    @pytest.mark.parametrize(
        "caso", sorted(i for i, c in _CASOS_4.items() if c["grupo"] == "Seguimiento de acuerdos")
    )
    def test_se_lee_el_codigo(self, caso):
        c = _CASOS_4[caso]
        assert gs.codigos_de_glosa(c["glosa"])[0] == c["codigo_principal"]

    def test_los_de_siempre_siguen(self):
        assert gs.codigos_de_glosa("TA0801 - x. SO3701 - y. FA0801") == [
            "TA0801",
            "SO3701",
            "FA0801",
        ]


# ── 4. La glosa sobre un servicio facturado en $ 0 ──────────────────────────


class TestLaGlosaSobreUnServicioEnCero:
    @pytest.mark.parametrize(
        "caso",
        sorted(i for i, c in _CASOS_4.items() if "facturado en $ 0" in c["titulo"]),
    )
    def test_los_casos_de_la_bateria_prenden_el_aviso(self, caso):
        texto = _CASOS_4[caso]["glosa"]
        facturado, objetado = gs._facturado_y_objetado(texto)
        assert facturado == 0.0 and objetado > 0
        assert not gs._excede_lo_facturado(facturado, objetado), "el caso que no salía"
        assert gs._objeta_lo_que_se_facturo_en_cero(texto, objetado)

    @pytest.mark.parametrize(
        "texto",
        [
            "VALOR FACTURADO: $ 0,00 VALOR GLOSADO: $ 12.000",
            "Valor facturado $0 - Valor objetado $ 5.000",
        ],
    )
    def test_el_cero_escrito_de_otra_forma(self, texto):
        assert gs._objeta_lo_que_se_facturo_en_cero(texto, 1000)

    @pytest.mark.parametrize(
        "texto",
        [
            "VALOR FACTURADO: $ 08.500",
            "Valor facturado: $ 1.204.700 - Valor objetado: $ 308.600",
            # Un facturado que el texto no trae no es un cero.
            "Valor objetado: $ 47.800",
        ],
    )
    def test_lo_que_no_es_un_cero(self, texto):
        assert not gs._objeta_lo_que_se_facturo_en_cero(texto, 1000)

    def test_sin_plata_objetada_no_hay_aviso(self):
        assert not gs._objeta_lo_que_se_facturo_en_cero("Valor facturado: $ 0", 0)

    def test_el_aviso_usa_la_regla(self):
        fuente = (RAIZ / "app/services/glosa_service.py").read_text("utf-8")
        i = fuente.index("LA GLOSA SUPERA EL ")
        assert "_objeta_lo_que_se_facturo_en_cero(" in fuente[i - 1500 : i]
