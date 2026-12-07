"""La ruta pública /sistema/ia-presence no muestra ningún pedazo de las claves.

05-10-2026, revisión de seguridad: la ruta responde a cualquiera, sin sesión y
a través del túnel público, y entregaba los 10 primeros caracteres de cada clave
de IA. La pantalla nunca los usó: solo mira `cargada` y `estado`.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

CLAVES = {
    "GROQ_API_KEY": "gsk_PRUEBA_groq_1234567890abcdef",
    "ANTHROPIC_API_KEY": "sk-ant-PRUEBA-0987654321fedcba",
    "GEMINI_API_KEY": "AIzaPRUEBA_gemini_5555555555",
}


def test_no_sale_ningun_pedazo_de_las_claves(monkeypatch):
    from app.main import app

    for nombre, valor in CLAVES.items():
        monkeypatch.setenv(nombre, valor)
    with TestClient(app) as c:
        r = c.get("/sistema/ia-presence")
    assert r.status_code == 200
    texto = r.text
    for valor in CLAVES.values():
        assert valor[:4] not in texto, "sale el comienzo de una clave"
    d = r.json()
    for proveedor in ("groq", "anthropic", "gemini"):
        assert d[proveedor]["cargada"] is True and d[proveedor]["estado"] == "OK"
        assert "prefijo" not in d[proveedor]


def test_no_dice_el_largo_de_las_claves_ni_nada_mas(monkeypatch):
    """Auditoría de Yesid, 07-12-2026 (hallazgo 4.4): saber cuántos caracteres tiene
    una clave ayuda a adivinarla. La ruta solo dice si cada una llegó, y cuál es el
    proveedor primario: lo que mira el indicador de la pantalla."""
    from app.main import app

    for nombre, valor in CLAVES.items():
        monkeypatch.setenv(nombre, valor)
    with TestClient(app) as c:
        d = c.get("/sistema/ia-presence").json()
    assert set(d) == {"primary_ai", "anthropic", "gemini", "groq"}
    for proveedor in ("groq", "anthropic", "gemini"):
        assert d[proveedor] == {"cargada": True, "estado": "OK"}
    for valor in CLAVES.values():
        assert str(len(valor)) not in str(d), "sale el largo de una clave"


def test_lo_que_mira_la_pantalla_sigue_ahi(monkeypatch):
    """El indicador de la IA usa `primary_ai`, `cargada` y `estado`."""
    from app.main import app

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with TestClient(app) as c:
        d = c.get("/sistema/ia-presence").json()
    assert "primary_ai" in d
    assert d["anthropic"] == {"cargada": False, "estado": "AUSENTE"}
