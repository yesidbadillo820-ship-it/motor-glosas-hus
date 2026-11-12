"""La batería de prueba de la IA no gasta en IA de pago si no se le ordena (G-24).

12-11-2026. Yesid mostró la consola de Anthropic: USD 38,38 en 30 días, casi
todo entre el 9 y el 12 de noviembre, los días de las tandas de la batería
masiva. El motor manda a Claude los casos «complejos» aunque el principal sea
Groq, y la batería corría con las claves de la página sin avisar el costo.

Ahora la batería deja vacías, en su proceso, las claves de Anthropic y de
Gemini antes de cargar el motor. Con `--con-ia-de-pago` vuelve a correr como la
página, y antes dice cuántos casos van a Claude y cuánto costaría.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import probar_ia as pia  # noqa: E402

CLAVE_DE_MENTIRA = "sk-ant-clave-de-mentira-para-la-prueba"


# ── Apagar: vacías, no borradas ───────────────────────────────────────────


def test_apagar_deja_vacias_las_de_pago_y_no_toca_la_de_groq():
    entorno = {
        "ANTHROPIC_API_KEY": CLAVE_DE_MENTIRA,
        "GEMINI_API_KEY": "gemini-de-mentira",
        "GROQ_API_KEY": "gsk_de_mentira",
        "PRIMARY_AI": "groq",
    }
    tenian = pia.apagar_ia_de_pago(entorno)
    assert tenian == ["ANTHROPIC_API_KEY", "GEMINI_API_KEY"]
    assert all(entorno[c] == "" for c in pia.CLAVES_DE_PAGO)
    assert entorno["GROQ_API_KEY"] == "gsk_de_mentira" and entorno["PRIMARY_AI"] == "groq"


def test_apagar_sin_claves_no_inventa_nada():
    entorno: dict = {}
    assert pia.apagar_ia_de_pago(entorno) == []
    assert set(entorno) == set(pia.CLAVES_DE_PAGO)


@pytest.fixture
def env_con_claves(tmp_path):
    ruta = tmp_path / ".env"
    ruta.write_text(
        f"ANTHROPIC_API_KEY={CLAVE_DE_MENTIRA}\n"
        "GEMINI_API_KEY=gemini-de-mentira\n"
        "GROQ_API_KEY=gsk_de_mentira\n"
        "PRIMARY_AI=groq\n",
        encoding="utf-8",
    )
    return ruta


def test_con_la_variable_vacia_el_motor_no_toma_la_clave_del_archivo(env_con_claves, monkeypatch):
    """Lo que sostiene todo: una variable vacía del entorno le gana al `.env`."""
    from app.core.config import Settings, _exportar_claves_al_entorno
    from app.services.glosa_service import GlosaService

    # Como en el PC: PROBAR_IA.cmd pone en el entorno lo que trae el .env.
    monkeypatch.setenv("ANTHROPIC_API_KEY", CLAVE_DE_MENTIRA)
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-de-mentira")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_de_mentira")
    for clave in pia.CLAVES_DE_PAGO:
        monkeypatch.setenv(clave, os.environ.get(clave, ""))  # para que pytest las devuelva
    pia.apagar_ia_de_pago()

    ajustes = Settings(_env_file=str(env_con_claves))
    assert ajustes.anthropic_api_key == "" and ajustes.gemini_api_key == ""
    assert ajustes.groq_api_key == "gsk_de_mentira"
    # El puente que publica el .env al entorno no las devuelve.
    _exportar_claves_al_entorno(ajustes)
    assert os.environ["ANTHROPIC_API_KEY"] == "" and os.environ["GEMINI_API_KEY"] == ""

    servicio = GlosaService(
        groq_api_key=ajustes.groq_api_key,
        anthropic_api_key=ajustes.anthropic_api_key,
        primary_ai=ajustes.primary_ai,
        gemini_api_key=ajustes.gemini_api_key,
    )
    assert pia.proveedores_de_pago_prendidos(servicio) == []
    assert servicio.groq is not None and servicio.primary_ai == "groq"


def test_si_la_variable_se_borrara_la_clave_volveria_del_archivo(env_con_claves, monkeypatch):
    """Por eso se dejan vacías y no se borran."""
    from app.core.config import Settings

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert Settings(_env_file=str(env_con_claves)).anthropic_api_key == CLAVE_DE_MENTIRA


def test_un_servicio_con_clave_se_reconoce():
    class _Servicio:
        anthropic_key = CLAVE_DE_MENTIRA
        gemini = object()

    class _SoloGroq:
        anthropic_key = ""
        gemini = None

    assert pia.proveedores_de_pago_prendidos(_Servicio()) == ["Anthropic", "Gemini"]
    assert pia.proveedores_de_pago_prendidos(_SoloGroq()) == []


def test_el_motor_real_no_arranca_si_quedo_un_proveedor_de_pago():
    """`_preparar_motor` comprueba el servicio ya armado antes de correr un solo caso."""
    fuente = (RAIZ / "tools" / "probar_ia.py").read_text(encoding="utf-8")
    cuerpo = fuente.split("def _preparar_motor(", 1)[1].split("\ndef ", 1)[0]
    armado = cuerpo.index("servicio = get_glosa_service()")
    freno = cuerpo.index("proveedores_de_pago_prendidos(servicio)")
    primer_analisis = cuerpo.index("async def analizar(")
    assert armado < freno < primer_analisis
    assert "raise SystemExit(" in cuerpo[freno:primer_analisis]


# ── Sin clave, el caso «complejo» lo escribe Groq ─────────────────────────


async def test_sin_clave_el_caso_que_iba_a_claude_lo_escribe_groq():
    from app.services.glosa_service import GlosaService

    servicio = GlosaService.__new__(GlosaService)
    servicio.anthropic_key = ""
    servicio.anthropic_model = "claude-sonnet-5"
    servicio.groq = object()
    servicio.gemini = None
    servicio.primary_ai = "groq"

    async def _no_se_llama(*a, **k):
        raise AssertionError("sin clave no se llama a Anthropic")

    async def _groq(system, user, llamada_corta=False):
        return "<argumento>LO ESCRIBIO GROQ</argumento>", "groq/openai/gpt-oss-120b"

    servicio._llamar_anthropic = _no_se_llama
    servicio._llamar_groq_con_retry = _groq
    texto, modelo = await servicio._llamar_ia(
        "sistema", "usuario", modelo_override="claude-sonnet-5", bypass_cache=True
    )
    assert "LO ESCRIBIO GROQ" in texto
    assert modelo == "groq/openai/gpt-oss-120b"  # sin «[degradado]»: nadie llamó a Claude


# ── Cuántos casos manda el motor a Claude ─────────────────────────────────


def _casos(numero: str) -> list[dict]:
    datos = json.loads(
        (RAIZ / "tools" / f"bateria_ia_casos_{numero}.json").read_text(encoding="utf-8")
    )
    return datos["casos"] if isinstance(datos, dict) else datos


def test_de_la_bateria_al_limite_el_motor_manda_ocho_casos_a_claude():
    van = pia.casos_para_claude(_casos("5"))
    assert van is not None
    assert [i for i, _ in van] == [
        "L068",
        "L086",
        "L087",
        "L088",
        "L089",
        "L092",
        "L093",
        "L094",
    ]
    assert all("codigos=3" in motivo for _, motivo in van)


def test_la_cuenta_es_la_que_salio_en_el_pc_en_las_tandas_2_y_3():
    """El 11-11-2026 Sonnet escribió 4 análisis de la tanda 2 y 6 de la tanda 3."""
    masiva = _casos("4")

    def tanda(desde: int, hasta: int) -> list[dict]:
        return [c for c in masiva if desde <= int(c["id"][1:]) <= hasta]

    assert len(pia.casos_para_claude(tanda(101, 200))) == 4
    assert len(pia.casos_para_claude(tanda(201, 300))) == 6


def test_si_no_se_puede_contar_no_inventa(monkeypatch):
    import app.services.routing_complejidad as routing

    def _roto(**k):
        raise RuntimeError("no hay regla")

    monkeypatch.setattr(routing, "detectar_complejidad_critica", _roto)
    assert pia.casos_para_claude(_casos("5")[:3]) is None


# ── Lo que se dice antes de correr y lo que queda en el Excel ─────────────

OCHO = [(f"L{n:03d}", "codigos=3") for n in (68, 86, 87, 88, 89, 92, 93, 94)]


def test_apagada_dice_que_no_gasta_cuales_casos_y_cuanto_costaria():
    aviso = "\n".join(pia.aviso_de_la_ia_de_pago(False, OCHO, 1))
    assert "IA de pago: APAGADA (G-24)" in aviso
    assert "no llama a Anthropic ni a Gemini" in aviso
    assert "Hasta 8 de estos casos" in aviso and "L068, L086" in aviso
    assert "Aquí los escribe Groq." in aviso
    assert "--con-ia-de-pago" in aviso
    assert "de USD 2.40 a USD 8.00" in aviso


def test_prendida_avisa_el_gasto_antes_de_correr():
    aviso = "\n".join(pia.aviso_de_la_ia_de_pago(True, OCHO, 3))
    assert aviso.startswith("OJO: IA DE PAGO PRENDIDA (--con-ia-de-pago)")
    assert "de USD 7.20 a USD 24.00" in aviso and "8 casos × 3 vuelta(s)" in aviso
    assert "si Groq falla, Claude entra de respaldo" in aviso


def test_sin_casos_complejos_o_sin_cuenta_lo_dice():
    assert "Ninguno de estos casos" in "\n".join(pia.aviso_de_la_ia_de_pago(False, [], 1))
    sin_cuenta = "\n".join(pia.aviso_de_la_ia_de_pago(True, None, 1))
    assert "No se pudo contar" in sin_cuenta and "USD" not in sin_cuenta


def test_el_ensayo_dice_que_no_gasta_en_ninguna_ia():
    """Un ensayo no llama a nadie: no puede decir «esta corrida gasta en Anthropic»."""
    for prendida in (False, True):
        aviso = "\n".join(pia.aviso_de_la_ia_de_pago(prendida, OCHO, 1, ensayo=True))
        assert aviso.startswith("ENSAYO: no se gasta en ninguna IA.")
        assert "gasta en Anthropic" not in aviso and "L068, L086" in aviso
        renglon = pia.renglon_de_la_ia_de_pago(prendida, OCHO, ensayo=True)
        assert renglon.startswith("IA de pago: no se usó ninguna IA (ensayo).")
        assert "escribió Groq" not in renglon and "PRENDIDA" not in renglon
    apagada = "\n".join(pia.aviso_de_la_ia_de_pago(False, OCHO, 1, ensayo=True))
    assert "los escribe Groq, salvo con --con-ia-de-pago" in apagada
    assert "Ninguno de estos casos" in "\n".join(pia.aviso_de_la_ia_de_pago(False, [], 1, True))


def test_el_renglon_del_excel():
    apagada = pia.renglon_de_la_ia_de_pago(False, OCHO)
    assert apagada.startswith("IA de pago: apagada (la batería no llamó a Anthropic ni a Gemini).")
    assert "hasta 8 casos (L068, L086" in apagada and apagada.endswith("aquí los escribió Groq.")
    prendida = pia.renglon_de_la_ia_de_pago(True, OCHO)
    assert prendida.startswith("IA de pago: PRENDIDA (--con-ia-de-pago).")
    assert "Groq" not in prendida
    assert "No se pudo contar" in pia.renglon_de_la_ia_de_pago(False, None)
    assert "no manda a Claude ninguno" in pia.renglon_de_la_ia_de_pago(False, [])


# ── De punta a punta, con un motor de mentira ─────────────────────────────


def _motor_de_mentira():
    async def analizar(caso, factura):
        arg = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        return {
            "ok": True,
            "resultado": {
                "dictamen": f'<h4 style="x">ARGUMENTACIÓN JURÍDICA</h4><div>{arg}</div>',
                "valor_objetado": caso.get("valor_principal"),
                "codigo_glosa": caso.get("codigo_principal"),
                "modelo_ia": "falso",
            },
        }

    return analizar


def _correr(tmp_path, monkeypatch, extra: list[str]) -> dict:
    visto: dict = {}
    monkeypatch.setenv("ANTHROPIC_API_KEY", CLAVE_DE_MENTIRA)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(pia, "CARPETA", tmp_path)
    monkeypatch.setattr(pia, "_soltar_el_motor", lambda: None)
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: "abc1234 2026-11-12 11:26:00 -0500")
    monkeypatch.setattr(pia, "archivos_cambiados", lambda repo: [])
    monkeypatch.setattr(pia, "casos_para_claude", lambda casos: OCHO[:2])

    def _falso(carpeta, ensayo, avisar):
        visto["carpeta"] = carpeta.name
        visto["clave"] = os.environ.get("ANTHROPIC_API_KEY")
        visto["gemini"] = os.environ.get("GEMINI_API_KEY")
        visto["prendida"] = pia._IA_DE_PAGO["prendida"]
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "copia_de_la_base.db").write_bytes(b"x")
        return _motor_de_mentira()

    monkeypatch.setattr(pia, "_preparar_motor", _falso)
    argv = ["--bateria", "5", "--casos", "L001-L002", "--vueltas", "1", "--pausa", "0"]
    assert pia.main(argv + ["--corrida", "limite", *extra]) == 0
    return visto


def _renglones_del_resumen(excel: Path) -> list[str]:
    openpyxl = pytest.importorskip("openpyxl")
    libro = openpyxl.load_workbook(excel)
    return [str(c) for (c, *_) in libro["Resumen"].iter_rows(values_only=True) if c]


def test_por_defecto_el_motor_se_carga_sin_las_claves_de_pago(tmp_path, monkeypatch, capsys):
    visto = _correr(tmp_path, monkeypatch, [])
    assert visto == {"carpeta": "limite_b5", "clave": "", "gemini": "", "prendida": False}
    salida = capsys.readouterr().out
    assert "IA de pago: APAGADA (G-24)" in salida and "L068, L086" in salida
    renglones = _renglones_del_resumen(tmp_path / "limite_b5" / "BATERIA_IA_limite_b5.xlsx")
    assert any(r.startswith("IA de pago: apagada") for r in renglones)


def test_al_terminar_el_entorno_queda_como_estaba(tmp_path, monkeypatch):
    _correr(tmp_path, monkeypatch, [])
    assert os.environ["ANTHROPIC_API_KEY"] == CLAVE_DE_MENTIRA
    assert "GEMINI_API_KEY" not in os.environ
    assert pia._IA_DE_PAGO["prendida"] is False


def test_el_entorno_vuelve_aunque_el_motor_no_arranque(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", CLAVE_DE_MENTIRA)
    monkeypatch.setattr(pia, "CARPETA", tmp_path)
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: "abc1234 2026-11-12 11:26:00 -0500")
    monkeypatch.setattr(pia, "archivos_cambiados", lambda repo: [])

    def _no_arranca(carpeta, ensayo, avisar):
        raise SystemExit("No se pudo apagar la IA de pago")

    monkeypatch.setattr(pia, "_preparar_motor", _no_arranca)
    with pytest.raises(SystemExit):
        pia.main(["--bateria", "5", "--casos", "L001", "--vueltas", "1", "--corrida", "x"])
    assert os.environ["ANTHROPIC_API_KEY"] == CLAVE_DE_MENTIRA


def test_con_la_orden_expresa_corre_como_la_pagina_y_va_aparte(tmp_path, monkeypatch, capsys):
    visto = _correr(tmp_path, monkeypatch, ["--con-ia-de-pago"])
    assert visto["clave"] == CLAVE_DE_MENTIRA and visto["prendida"] is True
    assert visto["carpeta"] == "limite_b5_pago"
    salida = capsys.readouterr().out
    assert "OJO: IA DE PAGO PRENDIDA (--con-ia-de-pago)" in salida
    assert "de USD 0.60 a USD 2.00" in salida
    renglones = _renglones_del_resumen(
        tmp_path / "limite_b5_pago" / "BATERIA_IA_limite_b5_pago.xlsx"
    )
    assert any(r.startswith("IA de pago: PRENDIDA") for r in renglones)


def test_listar_y_documento_no_tocan_el_entorno(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ANTHROPIC_API_KEY", CLAVE_DE_MENTIRA)
    assert pia.main(["--bateria", "5", "--casos", "L001", "--listar"]) == 0
    assert pia.main(["--bateria", "5", "--documento", str(tmp_path / "casos.md")]) == 0
    assert os.environ["ANTHROPIC_API_KEY"] == CLAVE_DE_MENTIRA
    capsys.readouterr()
