"""La plata de /analizar y de «Re-analizar»: tercera revisión en contra (19-10-2026).

Tres defectos que confirmó la tercera revisión de los arreglos de plata (MP-08).
Se arreglan con validaciones, sin redes nuevas que reescriban el papel. Las
reglas las propuso Claude:

1. Las causales se cuentan igual en todas partes (`analizar.causales_del_texto`).
   «Re-analizar» las contaba sobre el texto crudo y no veía «TA 08 01» (como lo
   manda COOSALUD) ni las minúsculas: aceptaba en bloque una glosa de dos
   causales que /analizar sí negaba, y la base quedaba con la plata de la otra.
2. El freno de la nota crédito o del veredicto de la EPS de un análisis nuevo va
   antes del OCR de los soportes del servidor y del auditor forense, no solo
   antes de la IA del escrito.
3. Lo aceptado mayor que lo objetado, y aceptar sin objetado legible, se niegan
   antes de la IA, con la cifra que lee el motor (`analizar.objetado_del_texto`).
   Antes el 422 llegaba después de pagar la IA.

Usa el mismo arnés de `test_revision_b_plata.py`: el motor de verdad, con la IA
reemplazada por un texto fijo.
"""

from __future__ import annotations

import pytest

from app.models.db import GlosaRecord
from tests.test_api import test_revision_b_plata as _b
from tests.test_api.test_revision_b_plata import (
    TEXTO,
    TEXTO_SIN_CIFRA,
    _analizar,
    _fila,
    _guardada,
)

# Los fixtures del arnés de la segunda revisión.
db_session = _b.db_session
llamadas_ia = _b.llamadas_ia
client = _b.client

# Como lo manda COOSALUD (B26), y lo mismo en minúsculas.
TEXTO_COOSALUD = (
    "TA 08 01 - TARIFA Valor objetado: $ 96.000 - SO 08 01 - SOPORTE Valor objetado: $ 384.000"
)
TEXTOS_2C = [TEXTO_COOSALUD, TEXTO_COOSALUD.lower()]
PEDIDOS_DE_ACEPTAR = [
    {"modo_respuesta": "aceptar_total"},
    {"modo_respuesta": "aceptar_parcial", "valor_aceptado_parcial": 50_000},
]


# ── 1. Las causales se cuentan igual en todas partes ────────────────────────
class TestLasCausalesSeCuentanIgual:
    @pytest.mark.parametrize("texto", TEXTOS_2C)
    def test_la_funcion_ve_las_dos(self, texto):
        from app.api.routers.analizar import causales_del_texto

        assert causales_del_texto(texto) == ["TA0801", "SO0801"]

    @pytest.mark.parametrize("pedido", PEDIDOS_DE_ACEPTAR, ids=["total", "parcial"])
    @pytest.mark.parametrize("texto", TEXTOS_2C, ids=["mayusculas", "minusculas"])
    def test_reanalizar_no_acepta_en_bloque(self, client, db_session, llamadas_ia, texto, pedido):
        """Daba 200: ACEPTADA por $384.000 con un papel que acepta el TA0801
        por $96.000, o PARCIALMENTE_ACEPTADA con el cuadro del SO0801."""
        g = _guardada(
            db_session,
            codigo_glosa="TA0801",
            valor_objetado=480_000,
            cups_servicio=None,
            texto_glosa_original=texto,
        )
        antes = _fila(db_session, g) + (g.valor_objetado, g.dictamen)
        r = client.post(f"/glosas/{g.id}/reanalizar", json={"tono": "conciliador", **pedido})
        assert r.status_code == 422, r.text
        detalle = r.json()["detail"]
        assert "TA0801" in detalle and "SO0801" in detalle
        db_session.refresh(g)
        assert _fila(db_session, g) + (g.valor_objetado, g.dictamen) == antes
        assert llamadas_ia == [], "se niega antes de llamar a la IA"

    @pytest.mark.parametrize("pedido", PEDIDOS_DE_ACEPTAR, ids=["total", "parcial"])
    @pytest.mark.parametrize("texto", TEXTOS_2C, ids=["mayusculas", "minusculas"])
    def test_analizar_dice_lo_mismo(self, client, db_session, llamadas_ia, texto, pedido):
        r = _analizar(client, tabla_excel=texto, numero_factura="HUS0000999201", **pedido)
        assert r.status_code == 422, r.text
        assert "TA0801" in r.json()["detail"] and "SO0801" in r.json()["detail"]
        assert db_session.query(GlosaRecord).count() == 0
        assert llamadas_ia == []


# ── 2. El freno de la fila, antes del OCR y del auditor forense ─────────────
@pytest.fixture
def lo_que_se_lee_antes(monkeypatch):
    """Anota cuándo se llaman el OCR de los soportes del servidor, los PDF del
    servidor para el forense y el auditor forense (que llama a la IA)."""
    from app.api.routers import analizar as am
    from app.services import auditor_forense

    llamadas: list[str] = []

    async def _soportes(*a, **kw):
        llamadas.append("soportes_ocr")
        return ""

    async def _pdfs(*a, **kw):
        llamadas.append("pdfs_del_servidor")
        return [("HEV_prueba.pdf", b"%PDF-1.4 prueba")]

    async def _forense(*a, **kw):
        llamadas.append("forense_ia")
        return {}

    monkeypatch.setattr(am, "_extraer_soportes_del_servidor", _soportes)
    monkeypatch.setattr(am, "_pdfs_del_servidor_para_forense", _pdfs)
    monkeypatch.setattr(auditor_forense, "evidencia_para_dictamen", _forense)
    monkeypatch.setenv("GLOSA_AUDITOR_FORENSE_PREPASS", "1")
    return llamadas


class TestElFrenoDeLaFilaVaPrimero:
    def test_nota_credito_sin_ocr_ni_forense(
        self, client, db_session, llamadas_ia, lo_que_se_lee_antes
    ):
        """Antes del 422 corrían el OCR, los PDF del servidor y el forense (de 1
        a 2 minutos y una llamada a la IA)."""
        g = _guardada(
            db_session,
            valor_aceptado=804_000,
            estado="ACEPTADA",
            codigo_respuesta="RE9702",
            numero_nota_credito="NC-77",
        )
        r = _analizar(client)
        assert r.status_code == 422, r.text
        assert (
            f"La glosa #{g.id} de esta factura ya tiene la nota crédito NC-77"
            in (r.json()["detail"])
        )
        assert lo_que_se_lee_antes == []
        assert llamadas_ia == []
        assert _fila(db_session, g)[:3] == ("ACEPTADA", 804_000, "RE9702")

    def test_veredicto_de_la_eps_sin_ocr_ni_forense(
        self, client, db_session, llamadas_ia, lo_que_se_lee_antes
    ):
        _guardada(db_session, valor_aceptado=300_000, estado="LEVANTADA", decision_eps="LEVANTADA")
        r = _analizar(client)
        assert r.status_code == 422, r.text
        assert "LEVANTADA" in r.json()["detail"]
        assert lo_que_se_lee_antes == []
        assert llamadas_ia == []

    def test_sin_nada_cerrado_si_se_leen(
        self, client, db_session, lo_que_se_lee_antes, monkeypatch
    ):
        """El arnés sí ve las llamadas: sin fila cerrada, se lee todo como antes."""
        # P-87: la lectura de pago del servidor es del caso difícil; esta prueba mira ese camino.
        monkeypatch.setattr("app.api.routers.analizar._se_ve_dificil", lambda *a, **k: True)
        r = _analizar(client, numero_factura="HUS0000999301")
        assert r.status_code == 200, r.text
        assert lo_que_se_lee_antes == ["soportes_ocr", "pdfs_del_servidor", "forense_ia"]

    def test_en_lo_corriente_no_se_mandan_a_leer_los_pdf_del_servidor(
        self, client, db_session, lo_que_se_lee_antes
    ):
        """P-87 (Yesid, 09-12-2026, G-73): sin caso difícil, los PDF del servidor no
        van a la lectura de pago del forense. Aquí el servidor no dejó texto, así
        que tampoco hay mapa de Groq."""
        r = _analizar(client, numero_factura="HUS0000999301")
        assert r.status_code == 200, r.text
        assert lo_que_se_lee_antes == ["soportes_ocr"]


# ── 3. Lo aceptado de más y sin objetado, antes de la IA ────────────────────
class TestLaPlataDelObjetadoAntesDeLaIA:
    @pytest.mark.parametrize(
        "pedido",
        [
            {"valor_aceptado": "900000"},
            {"modo_respuesta": "aceptar_parcial", "valor_aceptado_parcial": 900_000},
        ],
        ids=["campo", "parcial"],
    )
    def test_lo_aceptado_pasa_lo_objetado(
        self, client, db_session, llamadas_ia, lo_que_se_lee_antes, pedido
    ):
        """El 422 llegaba después de leer los soportes y, con el campo, de dos
        llamadas a la IA (['AU0601', 'AU0601'])."""
        r = _analizar(client, tabla_excel=TEXTO, numero_factura="HUS0000999401", **pedido)
        assert r.status_code == 422, r.text
        detalle = r.json()["detail"]
        assert "900.000" in detalle and "804.000" in detalle
        assert db_session.query(GlosaRecord).count() == 0
        assert llamadas_ia == []
        assert lo_que_se_lee_antes == []

    @pytest.mark.parametrize(
        "pedido",
        [
            {"valor_aceptado": "40000"},
            {"modo_respuesta": "aceptar_total"},
            {"modo_respuesta": "aceptar_parcial", "valor_aceptado_parcial": 40_000},
        ],
        ids=["campo", "total", "parcial"],
    )
    def test_sin_objetado_no_se_acepta(
        self, client, db_session, llamadas_ia, lo_que_se_lee_antes, pedido
    ):
        r = _analizar(client, tabla_excel=TEXTO_SIN_CIFRA, numero_factura="HUS0000999402", **pedido)
        assert r.status_code == 422, r.text
        assert "valor objetado" in r.json()["detail"].lower()
        assert db_session.query(GlosaRecord).count() == 0
        assert llamadas_ia == []
        assert lo_que_se_lee_antes == []

    def test_aceptar_100_no_mira_el_campo(self, client, db_session):
        """«Aceptar 100 %» acepta lo objetado: la cifra del campo no cuenta, y
        el freno de antes de la IA no la niega."""
        r = _analizar(
            client,
            tabla_excel=TEXTO,
            numero_factura="HUS0000999403",
            modo_respuesta="aceptar_total",
            valor_aceptado="900000",
        )
        assert r.status_code == 200, r.text
        g = db_session.query(GlosaRecord).one()
        assert (g.estado, g.valor_objetado, g.valor_aceptado) == ("ACEPTADA", 804_000, 804_000)

    def test_lee_el_objetado_como_el_motor(self, client, db_session, llamadas_ia):
        """«valor 279900» a secas (el caso del 21-08): el motor sí lo lee y el
        otro lector (`_extraer_valores_glosa`) no. Con ese otro, el freno de
        antes negaba «sin objetado» una parcial que el motor sí guarda."""
        from app.api.routers.analizar import objetado_del_texto
        from app.utils.parsers_glosa import _extraer_valores_glosa

        texto = "CL0801 - PERTINENCIA - 898201 ESTUDIO DE COLORACION - valor 279900"
        assert _extraer_valores_glosa(texto).get("objetado", 0) == 0
        assert objetado_del_texto(texto) == 279_900

        r = _analizar(
            client, tabla_excel=texto, numero_factura="HUS0000999404", valor_aceptado="300000"
        )
        assert r.status_code == 422, r.text
        assert "279.900" in r.json()["detail"]
        assert llamadas_ia == []

        r = _analizar(
            client, tabla_excel=texto, numero_factura="HUS0000999404", valor_aceptado="100000"
        )
        assert r.status_code == 200, r.text
        g = db_session.query(GlosaRecord).one()
        assert (g.estado, g.valor_objetado, g.valor_aceptado) == (
            "PARCIALMENTE_ACEPTADA",
            279_900,
            100_000,
        )

    def test_el_mismo_lector_que_guarda_el_motor(self):
        """La cifra del freno es la que el motor pone en `valor_objetado`."""
        from app.api.routers.analizar import objetado_del_texto
        from app.services.glosa_service import GlosaService
        from app.services.reglas_casos_fno import limpiar_ruido_glosa
        from app.utils.moneda import parse_valor_cop

        for texto in (
            TEXTO,
            "TA2901\t882298\tECOGRAFIA\t 157.659,00 \tSE GLOSA (AUTOMATIZADO)$40659",
            "TA0801 - TARIFA - VALOR FACTURADO: $3.870.000 VALOR GLOSADO: $1.980.000",
            "FA0101 - se glosa por 120 mil pesos del servicio",
        ):
            limpio = limpiar_ruido_glosa(texto.strip().upper())
            assert objetado_del_texto(texto) == parse_valor_cop(
                GlosaService(groq_api_key=None)._extraer_valor(limpio)
            ), texto
