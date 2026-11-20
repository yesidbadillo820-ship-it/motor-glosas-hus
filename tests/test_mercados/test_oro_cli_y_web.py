"""La consola y la página del bot del oro: que no mientan y que no se caigan."""

from __future__ import annotations

import json

import pytest

from mercados.oro import ADVERTENCIA, analisis, cli, informe, web
from mercados.oro.fuentes import cargar

from .conftest import AHORA


@pytest.fixture
def con_cache(monkeypatch, oro_cache):
    monkeypatch.setenv("MERCADOS_ORO_CACHE", str(oro_cache))
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    return oro_cache


def correr(argv) -> str:
    lineas: list[str] = []
    assert cli.main(argv, salida=lineas.append, ahora=AHORA) in (0, None)
    return "\n".join(lineas)


def test_estan_todos_los_comandos():
    validos = set(cli.construir_parser()._subparsers._group_actions[0].choices)
    assert validos == {
        "analizar",
        "medir",
        "riesgo",
        "plan",
        "preguntar",
        "fuentes",
        "actualizar",
        "exportar",
    }


def test_analizar_sin_ia_y_sin_red_arma_el_informe_y_la_pagina(con_cache, tmp_path):
    texto = correr(["analizar", "--sin-red", "--sin-ia", "--salida", str(tmp_path / "salida")])
    assert "LECTURA DEL DÍA  (por reglas)" in texto
    assert "FACTORES" in texto and "RIESGO CON APALANCAMIENTO" in texto
    assert ADVERTENCIA.splitlines()[0] in texto
    html = (tmp_path / "salida" / "informe_oro.html").read_text(encoding="utf-8")
    datos = json.loads(html.split(web.MARCA_INICIO)[1].split(web.MARCA_FIN)[0])
    assert datos["foto"]["precio"]["cierre"] > 0
    assert datos["medicion"]["pruebas"] == 22
    assert len(datos["fichas"]) >= 45 and len(datos["grafico"]["c"]) == 520


def test_la_lectura_por_reglas_no_da_ordenes_ni_pronostica(oro_cache):
    foto = analisis.foto(cargar(AHORA, cache=oro_cache, sin_red=True), AHORA)
    lectura = informe.lectura_por_reglas(foto).lower()
    for prohibida in ("compre", "venda", "va a subir", "va a bajar", "subirá", "bajará"):
        assert prohibida not in lectura


def test_lo_que_recibe_la_ia_trae_las_cifras_del_informe(oro_cache):
    foto = analisis.foto(cargar(AHORA, cache=oro_cache, sin_red=True), AHORA)
    datos = informe.datos_para_ia(foto)
    assert informe.numero(foto["precio"]["cierre"]) in datos
    assert "1:100" in datos and "Factor «" in datos


def test_medir_dice_que_corrige_por_muchas_preguntas(con_cache):
    texto = correr(["medir", "--sin-red"])
    assert "MES POR MES" in texto and "Bonferroni" in texto


def test_riesgo_reproduce_el_ejemplo_de_fbs():
    texto = correr(
        [
            "riesgo",
            "--capital",
            "10000",
            "--riesgo",
            "1",
            "--stop",
            "5",
            "--precio",
            "4000",
            "--apalancamiento",
            "20",
        ]
    )
    assert "0,20  (20 onzas)" in texto
    assert "100,00 USD (1,00 %)" in texto


def test_riesgo_con_una_cuenta_chica_avisa_que_no_alcanza():
    texto = correr(
        ["riesgo", "--capital", "1000", "--riesgo", "1", "--stop", "20", "--precio", "3741.9"]
    )
    assert "no alcanza ni para el lote mínimo" in texto and "2,0 % de su capital" in texto


def test_plan_desarma_el_4_por_ciento_diario():
    texto = correr(
        [
            "plan",
            "--meta",
            "4",
            "--perdida",
            "10",
            "--dias",
            "60",
            "--pips",
            "50",
            "--lotes",
            "0.02",
        ]
    )
    assert "72,9 %" in texto and "2.103,93" in texto
    assert "1,00 USD si el pip vale 0,01" in texto and "10,00 USD si el pip vale 0,10" in texto


def test_preguntar_sin_ia_muestra_las_fichas(con_cache):
    texto = correr(
        [
            "preguntar",
            "--sin-red",
            "--sin-ia",
            "¿por qué baja el oro si los bancos centrales compran?",
        ]
    )
    assert "[F09]" in texto and "Sin IA" in texto


def test_fuentes_lista_todo():
    texto = correr(["fuentes"])
    assert "T-UIDE-1459.pdf" in texto and "[R07]" in texto
    assert "La base de conocimiento está completa." in texto


def test_exportar_deja_la_pagina_instalable(con_cache, tmp_path):
    destino = tmp_path / "celular"
    texto = correr(["exportar", "--sin-red", "--salida", str(destino)])
    for archivo in (
        "index.html",
        "manifest.webmanifest",
        "sw.js",
        "icono-192.png",
        "icono-512.png",
    ):
        assert (destino / archivo).exists(), archivo
    assert "no la publica el motor" in texto  # fuera de static/: no inventa un enlace


def test_un_texto_con_cierre_de_script_no_rompe_la_pagina():
    html = web.armar_html({"x": "</script><script>alert(1)</script>"})
    assert "</script><script>alert(1)" not in html
    assert "<\\/script>" in html


def test_la_plantilla_trae_las_marcas_y_las_cinco_secciones():
    plantilla = web.PLANTILLA.read_text(encoding="utf-8")
    assert web.MARCA_INICIO in plantilla and web.MARCA_FIN in plantilla
    for seccion in (
        "seccionHoy",
        "seccionFactores",
        "seccionEstrategias",
        "seccionRiesgo",
        "seccionFuentes",
    ):
        assert seccion in plantilla
    assert "prefers-color-scheme:dark" in plantilla  # modo oscuro


def test_el_informe_no_se_guarda_dentro_del_repositorio():
    """El autodespliegue del PC hace git reset --hard: lo de adentro se perdería (G-46)."""
    from mercados.enlace import RAIZ

    carpeta = cli.carpeta_de_salida(AHORA)
    assert carpeta.name == f"ORO {AHORA.astimezone():%d-%m-%Y}"  # la fecha del reloj del PC
    assert RAIZ not in carpeta.parents


def test_sin_datos_dice_por_que_en_vez_de_reventar(monkeypatch, tmp_path):
    monkeypatch.setenv("MERCADOS_ORO_CACHE", str(tmp_path / "vacia"))
    with pytest.raises(SystemExit, match="No se pudo seguir"):
        cli.main(["analizar", "--sin-red", "--sin-ia"], salida=lambda _: None, ahora=AHORA)


def test_los_meses_se_escriben_con_palabras():
    assert informe.mes_texto("2026-02") == "febrero de 2026"
    assert informe.mes_texto("2026-10-01") == "octubre de 2026"
    assert "function mesTexto" in web.PLANTILLA.read_text(encoding="utf-8")


def test_las_fichas_para_la_lectura_van_cortas_y_las_de_una_pregunta_completas():
    corta = informe.fichas_para_ia(["R07", "R07", "F01"])
    assert corta.count("[R07]") == 1 and "Comprobación" not in corta
    completa = informe.fichas_para_ia(["R07"], con_comprobacion=True)
    assert "Comprobación: No resiste la cuenta" in completa


def test_si_la_ia_no_dejo_texto_la_lectura_dice_por_reglas(oro_cache):
    foto = analisis.foto(cargar(AHORA, cache=oro_cache, sin_red=True), AHORA)
    lectura = {"texto": None, "modelo": "openai/gpt-oss-120b", "motivo": "la guardia borró todo."}
    texto = informe.texto(foto, lectura)
    assert "LECTURA DEL DÍA  (por reglas)" in texto and "(IA:" not in texto
    assert "Lectura por reglas: la guardia borró todo." in texto
