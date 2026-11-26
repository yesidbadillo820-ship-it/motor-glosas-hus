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
    texto, modelo = await claude._llamar_ia("sistema", "usuario", bypass_cache=True)
    assert texto == _ESCRITO and modelo.startswith("groq/")
    assert len(_ClaudeDeMentira.pedidos) == 1, "a Claude se le pidió una sola vez"


async def test_en_el_ultimo_intento_no_se_pierde_lo_que_claude_escribio(claude, monkeypatch):
    """Dos «sobrecargado» (529) y, al tercero, un texto cortado: antes el motor
    pedía repetir con el doble, se quedaba sin intentos y daba un error de red."""
    cortado = "ESE HUS NO ACEPTA LA GLOSA FA2702 POR CONCEPTO DE"

    class _DosVecesSobrecargado(_ClaudeDeMentira):
        async def post(self, *a, **k):
            type(self).pedidos.append(k.get("json") or {})
            cuerpo = type(self).respuestas.pop(0)
            estado = cuerpo.pop("_estado", 200)
            return httpx.Response(
                estado,
                json={"usage": {}, **cuerpo},
                request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"),
            )

    monkeypatch.setattr(gs.httpx, "AsyncClient", _DosVecesSobrecargado)
    _ClaudeDeMentira.respuestas = [
        {"_estado": 529, "error": {"message": "Overloaded"}},
        {"_estado": 529, "error": {"message": "Overloaded"}},
        {"content": [{"type": "text", "text": cortado}], "stop_reason": "max_tokens"},
    ]
    texto, _ = await claude._llamar_anthropic("sistema", "usuario")
    assert texto == cortado
    _ClaudeDeMentira.respuestas = [
        {"_estado": 529, "error": {"message": "Overloaded"}},
        {"_estado": 529, "error": {"message": "Overloaded"}},
        {"content": [_PENSAMIENTO], "stop_reason": "max_tokens"},
    ]
    with pytest.raises(RuntimeError, match="sin texto"):
        await claude._llamar_anthropic("sistema", "usuario")


# ── 1b. El caché no guarda ni entrega respuestas vacías ─────────────────────


@pytest.fixture
def con_cache(claude, monkeypatch):
    """El servicio con Claude de principal y el caché a la vista."""
    claude.primary_ai = "anthropic"
    claude.groq = None
    guardadas: list[tuple[str, str]] = []
    monkeypatch.setattr(gs, "_CACHE_IA", {})
    monkeypatch.setattr(gs, "_buscar_cache_ia_db", lambda clave: None)
    monkeypatch.setattr(
        gs, "_guardar_cache_ia_db", lambda clave, texto, modelo: guardadas.append((texto, modelo))
    )
    return claude, guardadas


async def test_una_respuesta_vacia_guardada_antes_del_arreglo_no_se_sirve(con_cache, monkeypatch):
    """Antes del 10-11 la tabla guardaba `("", "anthropic/…")` hasta 30 días."""
    servicio, guardadas = con_cache
    monkeypatch.setattr(gs, "_buscar_cache_ia_db", lambda clave: ("", "anthropic/claude-sonnet-5"))
    _ClaudeDeMentira.respuestas = [
        {"content": [_PENSAMIENTO, {"type": "text", "text": _ESCRITO}], "stop_reason": "end_turn"}
    ]
    texto, modelo = await servicio._llamar_ia("sistema", "usuario")
    assert texto == _ESCRITO and modelo == "anthropic/claude-sonnet-5"
    assert len(_ClaudeDeMentira.pedidos) == 1, "se volvió a preguntar en vez de servir el vacío"
    assert guardadas == [(_ESCRITO, "anthropic/claude-sonnet-5")]


async def test_la_respuesta_vacia_de_la_memoria_tampoco_se_sirve(con_cache):
    servicio, _ = con_cache

    class _TodoVacio(dict):
        """Un caché en memoria que para cualquier clave trae una respuesta vacía."""

        def __contains__(self, clave):
            return True

        def __getitem__(self, clave):
            return ("", "anthropic/claude-sonnet-5")

    gs._CACHE_IA = _TodoVacio()
    _ClaudeDeMentira.respuestas = [
        {"content": [{"type": "text", "text": _ESCRITO}], "stop_reason": "end_turn"}
    ]
    texto, _ = await servicio._llamar_ia("sistema", "usuario")
    assert texto == _ESCRITO


async def test_una_respuesta_buena_del_cache_si_se_sirve(con_cache, monkeypatch):
    servicio, _ = con_cache
    monkeypatch.setattr(
        gs, "_buscar_cache_ia_db", lambda clave: (_ESCRITO, "anthropic/claude-sonnet-5")
    )
    texto, _ = await servicio._llamar_ia("sistema", "usuario")
    assert texto == _ESCRITO
    assert _ClaudeDeMentira.pedidos == [], "con una respuesta buena guardada no se pregunta"


async def test_una_respuesta_vacia_no_se_guarda(con_cache):
    """La de otro proveedor (Groq puede contestar vacío): se devuelve, y el que
    llama pide el segundo intento, pero no queda guardada para la próxima."""
    servicio, guardadas = con_cache

    async def _groq_vacio(system, user, llamada_corta=False):
        return "", "groq/openai/gpt-oss-120b"

    servicio.primary_ai = "groq"
    servicio.groq = object()
    servicio.anthropic_key = ""
    servicio._llamar_groq_con_retry = _groq_vacio
    texto, _ = await servicio._llamar_ia("sistema", "usuario")
    assert texto == ""
    assert guardadas == [] and dict(gs._CACHE_IA) == {}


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
        assert "y lo pondrá a disposición de la entidad en la mesa de conciliación" in regla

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


# ── 2b. Las formas de negar el cobro doble que el freno no veía ─────────────

# Cada forma, sola. Salen de los siete escritos de la tanda 1
# (`escritos_de_la_tanda_1.COBRO_DOBLE`), donde venían mezcladas.
FORMAS_DE_NEGAR_DE_LA_TANDA_1 = [
    # M001
    "DADO QUE NO EXISTE PRUEBA DE QUE EL MISMO PROCEDIMIENTO HAYA SIDO FACTURADO ANTERIORMENTE "
    "EN OTRA FACTURA.",
    "EL CUPS 873204 APARECE EN LA FACTURA HUS9800101000, SIN INDICIO DE DUPLICIDAD EN LA "
    "FACTURA HUS9775552155.",
    # M012
    "DADO QUE NO EXISTE PRUEBA DE COBRO PREVIO EN LA FACTURA HUS9756059331.",
    # M023
    "DADO QUE NO EXISTE DOBLE FACTURACIÓN EN LA FACTURA HUS9802301000.",
    "EL CUPS 890382 NO HA SIDO REFACTURADO EN OTRA FACTURA.",
    # M028
    "EL SERVICIO CON CUPS 937001 NO HA SIDO FACTURADO ANTERIORMENTE EN OTRA FACTURA, COMO "
    "ALEGADO POR COMFENALCO.",
    "NO SE ENCUENTRA NINGÚN DOCUMENTO QUE DEMUESTRE UN COBRO PREVIO DEL MISMO CUPS.",
    # M007 y M087: el molde del encabezado de Groq.
    "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL SERVICIO YA FUERA FACTURADO EN LA FACTURA "
    "HUS9735203447 DEL 21/08/2026 NO SE AJUSTA A LA REALIDAD.",
    "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL SERVICIO YA FUE COBRADO EN LA FACTURA "
    "HUS9752075670 DEL 28/07/2026 NO SE AJUSTA A LA REALIDAD.",
    # M087
    "NO SE HA PRESENTADO PRUEBA DOCUMENTAL Y EL MANUAL ÚNICO DE GLOSAS (RES. 2284/2023) "
    "REQUIERE COMPROBACIÓN CONCRETA DE DUPLICIDAD.",
    # M096
    "DADO QUE LA ENTIDAD NO ADJUNTA PRUEBA DOCUMENTAL DE FACTURACIÓN PREVIA EN LA FACTURA "
    "HUS9788731338, LA ALEGACIÓN RESULTA IMPROCEDENTE.",
    # Otras formas de lo mismo.
    "NO HAY DOBLE COBRO DEL SERVICIO.",
    "EL SERVICIO NO FUE COBRADO EN LA FACTURA HUS9775552155.",
]

# Lo que no es negarlo: la fórmula aprobada, lo dicho en condicional, lo que solo
# repite la glosa, lo que acepta, y lo que habla de otra cosa.
NO_ES_NEGAR_EL_COBRO_DOBLE = [
    "EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA RADIOGRAFÍA Y, SI SE CONFIRMA EL DOBLE COBRO, "
    "RECONOCE ESE VALOR.",
    "EL HOSPITAL VERIFICARÁ LA FACTURA HUS9775552155 Y, SI SE CONFIRMA QUE EL SERVICIO YA FUE "
    "COBRADO EN ELLA, RECONOCE ESE VALOR; DE LO CONTRARIO, APORTARÁ EL REGISTRO DE CADA UNO.",
    "SI NO EXISTE PRUEBA DEL COBRO PREVIO, EL HOSPITAL APORTARÁ EL REGISTRO DE CADA SERVICIO.",
    "SI NO HAY DOBLE FACTURACIÓN, EL HOSPITAL ANEXARÁ EL REGISTRO DE CADA CONSULTA.",
    "EN CASO DE QUE EL SERVICIO NO HAYA SIDO FACTURADO EN OTRA FACTURA, SE APORTARÁ EL REGISTRO.",
    "LA ENTIDAD SEÑALA QUE EL SERVICIO YA FUE COBRADO EN LA FACTURA HUS9775552155 DEL 26/08/2026.",
    "LA EPS ALEGA DOBLE FACTURACIÓN DEL SERVICIO CON CUPS 873204.",
    "ESE HUS ACEPTA LA GLOSA FA2702: SE CONFIRMA EL COBRO PREVIO EN LA FACTURA HUS9775552155 Y "
    "SE RECONOCE EL VALOR DE $ 62.200.",
    "ESE HUS NO ACEPTA LA GLOSA FA2702 POR CONCEPTO DE DOBLE FACTURACIÓN, INTERPUESTA POR SURA.",
    "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL REGISTRO DE CADA ATENCIÓN.",
    "DE NO EXISTIR REGISTRO DE AMBAS ATENCIONES, EL HOSPITAL RECONOCERÁ EL VALOR.",
    "EL HOSPITAL VERIFICARÁ Y, SI NO SE ENCUENTRA EL REGISTRO DE CADA UNA, RECONOCERÁ ESE VALOR.",
    # «Sin soporte» o «no existe prueba» de otra cosa: la oración no habla del cobro doble.
    "LA ENTIDAD FORMULA LA OBJECIÓN SIN SOPORTE NORMATIVO.",
    "NO EXISTE PRUEBA DE LA NOTIFICACIÓN DE LA GLOSA DENTRO DEL TÉRMINO.",
    "LA ENTIDAD NO ADJUNTA EL SOPORTE QUE ECHA DE MENOS.",
]


class TestLasFormasDeNegarElCobroDobleDeLaTanda1:
    @pytest.mark.parametrize("frase", FORMAS_DE_NEGAR_DE_LA_TANDA_1)
    def test_cada_forma_sola_se_ve(self, frase):
        assert gs.donde_niega_la_duplicidad(frase), frase

    @pytest.mark.parametrize("frase", NO_ES_NEGAR_EL_COBRO_DOBLE)
    def test_lo_que_no_es_negar(self, frase):
        assert not gs.donde_niega_la_duplicidad(frase), frase

    def test_los_siete_escritos_de_verdad_lo_niegan(self):
        from tests.test_services.escritos_de_la_tanda_1 import COBRO_DOBLE

        assert len(COBRO_DOBLE) == 7
        for caso, escrito in COBRO_DOBLE.items():
            assert gs.donde_niega_la_duplicidad(escrito), caso

    def test_los_escritos_de_cantidades_no_se_marcan(self):
        """Traen la fórmula («de confirmarse la discrepancia, reconocerá…»)."""
        from tests.test_services.escritos_de_la_tanda_1 import CANTIDADES

        for caso, escrito in CANTIDADES.items():
            assert not gs.donde_niega_la_duplicidad(escrito), caso
            assert not gs._niega_la_diferencia(f"<p>{escrito}</p>"), caso

    def test_las_frases_que_ya_no_eran_negar_siguen_igual(self):
        """Las de la batería 9c39ebc3 (13-10-2026)."""
        from tests.test_services.test_bateria_9c39ebc3_cobrodoble import NO_ES_NEGAR

        for frase in NO_ES_NEGAR:
            assert not gs.donde_niega_la_duplicidad(frase), frase


# ── 2c. Dos reglas con el mismo nombre: Python se queda con la última ───────


class TestCadaReglaConSuNombre:
    def test_las_oraciones_del_descuento_pactado_cortan_en_los_dos_puntos(self):
        """`_oraciones` (el freno del descuento pactado llamado indebido) usaba sin
        saberlo la regla de la carga de la prueba, que no corta en los dos puntos."""
        partes = list(
            gs._oraciones("EN CUANTO A LA TARIFA: EL DESCUENTO DEL 15% ES UNILATERAL. NO PROCEDE")
        )
        assert [x.strip() for x in partes] == [
            "EN CUANTO A LA TARIFA:",
            "EL DESCUENTO DEL 15% ES UNILATERAL.",
            "NO PROCEDE",
        ]

    def test_la_oracion_de_la_carga_no_corta_en_los_dos_puntos(self):
        """La de la carga de la prueba sigue como el 13-10: punto y punto y coma."""
        texto = "SOBRE LA DUPLICIDAD: LA EPS NO PROBÓ NADA. OTRA COSA"
        m = gs.donde_niega_la_duplicidad(texto)
        assert m is not None, "la oración entera, con sus dos puntos, habla de la duplicidad"

    def test_ningun_nombre_del_motor_se_define_dos_veces(self):
        """Dos `NOMBRE = …` al nivel del archivo: el segundo tapa al primero, y lo
        que usaba el primero cambia sin que nadie lo vea. Ampliar una lista con su
        propio nombre (`X = X + (…)`) sí vale."""
        import ast

        repetidos = {}
        for ruta in sorted((RAIZ / "app" / "services").glob("*.py")):
            fuente = ruta.read_text("utf-8")
            vistos: dict[str, int] = {}
            for nodo in ast.parse(fuente).body:
                if isinstance(nodo, ast.Assign):
                    nombres = [d.id for d in nodo.targets if isinstance(d, ast.Name)]
                    valor = nodo.value
                elif isinstance(nodo, ast.AnnAssign) and nodo.value is not None:
                    nombres = [nodo.target.id] if isinstance(nodo.target, ast.Name) else []
                    valor = nodo.value
                else:
                    continue
                for nombre in nombres:
                    se_amplia = any(
                        isinstance(n, ast.Name) and n.id == nombre for n in ast.walk(valor)
                    )
                    if nombre in vistos and not se_amplia:
                        repetidos[f"{ruta.name}:{nombre}"] = (vistos[nombre], nodo.lineno)
                    vistos.setdefault(nombre, nodo.lineno)
        assert not repetidos, f"definidos dos veces: {repetidos}"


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
