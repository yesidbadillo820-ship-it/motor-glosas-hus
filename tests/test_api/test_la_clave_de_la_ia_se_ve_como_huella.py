"""La clave de la IA se ve como una huella, nunca como un pedazo (P-208).

LO QUE PASABA. Desde el incidente del 04-08-2026 (dos motores vivos, uno con
la clave vieja), «Diagnóstico» mostraba los 10 primeros caracteres de cada
clave, y el aviso que ve cualquier gestor cuando la clave falla decía «la que
usó: gsk_…». El 09-09 se decidió lo contrario para el registro del motor
(«una credencial no se publica "un poquito"»), y las dos reglas quedaron
peleadas.

LO QUE QUEDA. Yesid escogió el 13-11-2026 «Mostrar una huella»: un código
corto que no sale de la clave. Dos claves iguales dan la misma huella, así que
sigue sirviendo para saber si dos motores usan la misma. `PRIMARY_AI` no es una
clave («groq», «anthropic») y se sigue viendo tal cual.
"""

from __future__ import annotations

from pathlib import Path

from app.core.logging_utils import huella_de_clave
from app.services import motor_proceso as mp

RAIZ = Path(__file__).resolve().parent.parent.parent

VIEJA = "gsk_VIEJAvieja1234567890"
NUEVA = "gsk_NUEVAnueva0987654321"


def _con_env(monkeypatch, tmp_path, archivo: str, ambiente: dict) -> None:
    env = tmp_path / ".env"
    env.write_text(archivo, encoding="utf-8")
    for nombre, valor in ambiente.items():
        monkeypatch.setenv(nombre, valor)
    original = mp.claves_desajustadas
    monkeypatch.setattr(mp, "claves_desajustadas", lambda ruta_env=str(env): original(str(env)))


def test_el_aviso_del_motor_dice_las_huellas_y_ningun_pedazo(monkeypatch, tmp_path):
    _con_env(monkeypatch, tmp_path, f"GROQ_API_KEY={NUEVA}\n", {"GROQ_API_KEY": VIEJA})
    est = mp.estado_motor()
    assert est["estado"] == "error"
    assert "NO está usando las claves del archivo" in est["mensaje"]
    assert huella_de_clave(VIEJA) in est["mensaje"]
    assert huella_de_clave(NUEVA) in est["mensaje"]
    for pedazo in ("gsk_", "VIEJA", "NUEVA", VIEJA[:10], NUEVA[:10]):
        assert pedazo not in est["mensaje"], pedazo
    desajuste = est["data"]["claves_desajustadas"][0]
    assert desajuste["en_uso"] == huella_de_clave(VIEJA)
    assert desajuste["en_el_archivo"] == huella_de_clave(NUEVA)


def test_primary_ai_no_es_una_clave_y_se_ve_tal_cual(monkeypatch, tmp_path):
    _con_env(monkeypatch, tmp_path, "PRIMARY_AI=groq\n", {"PRIMARY_AI": "anthropic"})
    est = mp.estado_motor()
    assert "PRIMARY_AI: está usando «anthropic», pero el archivo dice «groq»" in est["mensaje"]


def test_las_claves_en_uso_son_huellas(monkeypatch):
    from app.core.config import get_settings

    cfg = get_settings()
    monkeypatch.setattr(cfg, "groq_api_key", VIEJA, raising=False)
    monkeypatch.setattr(cfg, "anthropic_api_key", "", raising=False)
    claves = mp.claves_en_uso()
    assert claves["groq"] == huella_de_clave(VIEJA)
    assert claves["anthropic"] == ""
    assert "gsk_" not in str(claves)


def test_la_misma_clave_da_la_misma_huella_y_otra_clave_otra():
    assert mp.huella_corta(VIEJA) == mp.huella_corta(" " + VIEJA + " ")
    assert mp.huella_corta(VIEJA) != mp.huella_corta(NUEVA)
    assert mp.huella_corta("") == "" and mp.huella_corta(None) == ""


def test_la_pantalla_de_proveedores_dice_huella_y_no_corta_la_clave():
    html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8", errors="ignore")
    assert "· huella de la clave ' + escHtml(p.clave_probada) + '</span>'" in html
    assert "escHtml(p.clave_probada) + '…" not in html
