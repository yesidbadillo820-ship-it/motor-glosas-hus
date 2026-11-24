"""La consola y la página del bot del oro: que no mientan y que no se caigan."""

from __future__ import annotations

import json
from datetime import date

import pytest

from mercados.oro import ADVERTENCIA, analisis, cli, informe, intradia, web
from mercados.oro.fuentes import cargar

from .conftest import AHORA
from .test_oro_intradia import escribir_mt4, paseo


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
        "banco",
        "fondeo",
        "videos",
    }


def test_banco_mide_todas_las_variantes_y_deja_el_csv(con_cache, tmp_path):
    from mercados.oro import banco

    texto = correr(["banco", "--sin-red", "--azar", "0", "--salida", str(tmp_path)])
    assert "BANCO DE ESTRATEGIAS" in texto and "POR FAMILIA" in texto
    assert "Pasan la corrección" in texto and "Dan 60 % al año o más" in texto
    lineas = (tmp_path / "banco_oro.csv").read_text(encoding="utf-8-sig").splitlines()
    assert lineas[0].startswith("Variante;Familia;Regla;Fuente")
    assert len(lineas) == len(banco.todas()) + 1


def test_videos_mide_las_lecturas_y_deja_los_dos_csv(tmp_path):
    """El comando de los videos con un histórico de HistData armado aquí (dos meses al azar)."""
    carpeta = tmp_path / "histdata"
    carpeta.mkdir()
    escribir_mt4(
        carpeta / "DAT_MT_XAUUSD_M1_2019.csv", paseo(date(2019, 12, 2), date(2019, 12, 31))
    )
    escribir_mt4(
        carpeta / "DAT_MT_XAUUSD_M1_2020.csv", paseo(date(2020, 1, 2), date(2020, 1, 31), 2)
    )
    (carpeta / "DAT_MT_XAUUSD_M1_2020.txt").write_text("HistData.com (c) 2012\nGap of 3600s\n")
    salida = tmp_path / "salida"
    texto = correr(["videos", str(carpeta), "--azar", "1", "--salida", str(salida)])
    assert "LAS ESTRATEGIAS DE LOS VIDEOS" in texto and "la hora de Nueva York" in texto
    for nombre in intradia.FAMILIAS.values():
        assert nombre in texto
    assert "Con las velas barajadas" in texto and "Comprar a cualquier hora" in texto
    lecturas = (salida / "videos_oro.csv").read_text(encoding="utf-8-sig").splitlines()
    assert len(lecturas) == len(intradia.variantes()) + 1 and lecturas[0].startswith("Lectura;")
    operaciones = (
        (salida / "videos_oro_operaciones.csv").read_text(encoding="utf-8-sig").splitlines()
    )
    assert len(operaciones) > 100 and ";venta;" in "\n".join(operaciones)
    assert ADVERTENCIA.splitlines()[0] in texto


def test_videos_con_un_archivo_que_no_es_un_historico_dice_por_que(tmp_path):
    malo = tmp_path / "malo.csv"
    malo.write_text("esto no es un histórico\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="No se pudo leer el histórico"):
        correr(["videos", str(malo)])


def test_fondeo_con_un_nombre_incompleto_sugiere_los_parecidos(con_cache):
    with pytest.raises(SystemExit, match="Parecidas: DON-55-20-intradia"):
        correr(["fondeo", "don-55-20-intradia", "--sin-red"])


def test_fondeo_compara_los_datos_reales_con_los_barajados(con_cache):
    texto = correr(["fondeo", "DON-55-20-intradia-ambos-s2", "--sin-red", "--riesgo", "1"])
    assert "RETO DE FONDEO" in texto and "De cada 100 arranques" in texto
    # Las tres primeras columnas suman 100; «pasó la fase 1» va aparte (corrida del 20-11-2026).
    assert "las tres primeras cifras suman 100" in texto and "| pasó la fase 1" in texto
    assert "al azar" in texto and "decisión con plata" in texto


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
    # Las posibles entradas (lo que el auditor no encontró el 20-11-2026), con su historia.
    assert "POSIBLES ENTRADAS HOY" in texto and "no son recomendaciones" in texto
    planes = datos["foto"]["entradas"]["planes"]
    assert [p["clave"] for p in planes] == ["retroceso", "ruptura", "rsi_macd"]
    assert all(p["historia"] for p in planes if p["lado"])
    # El régimen del oro (lo pidió el auditor el 23-11-2026), en la consola y en la página.
    assert "RÉGIMEN DEL ORO" in texto
    assert datos["foto"]["regimen"]["regimen"] in ("expansión", "normalización", "transición")


def test_las_entradas_llegan_a_la_ia_y_a_la_lectura_por_reglas(oro_cache):
    from mercados.oro import estrategias

    datos = cargar(AHORA, cache=oro_cache, sin_red=True)
    medicion = estrategias.medir_todo(datos.oro, None, desde_rango=None)
    foto = analisis.foto(datos, AHORA, medicion)
    para_ia = informe.datos_para_ia(foto, medicion)
    assert "Posibles entradas con los precios del" in para_ia
    assert "no son recomendaciones" in para_ia
    assert "Posibles entradas." in informe.lectura_por_reglas(foto)
    # Y las fichas de las reglas van con los datos.
    assert {"E01", "E02", "E04"} <= set(informe.fichas_de_la_foto(foto))


def test_en_la_consola_la_ia_sale_sin_asteriscos_ni_espacios_raros():
    texto = informe.para_consola(
        "**Precio**\n\nCerró a\u202f3\u202f685,50\u202fUSD el 19\u201111\u20112026."
    )
    assert texto == "Precio\n\nCerró a 3 685,50 USD el 19-11-2026."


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


def test_la_plantilla_trae_las_marcas_y_las_seis_secciones():
    plantilla = web.PLANTILLA.read_text(encoding="utf-8")
    assert web.MARCA_INICIO in plantilla and web.MARCA_FIN in plantilla
    for seccion in (
        "seccionHoy",
        "seccionEntradas",
        "seccionFactores",
        "seccionEstrategias",
        "seccionRiesgo",
        "seccionFuentes",
    ):
        assert seccion in plantilla
    # «Entradas» va de segunda, al lado de «Hoy»: es lo que el auditor no encontraba.
    assert plantilla.index('["entradas", "Entradas"') < plantilla.index('["factores", "Factores"')
    # El régimen va en «Hoy», antes de las posibles entradas: primero el contexto,
    # después la entrada (lo dice el curso; lo pidió Yesid el 23-11-2026).
    hoy = plantilla[plantilla.index("function seccionHoy") : plantilla.index("function mayus")]
    assert hoy.index("${tarjetaRegimen()}") < hoy.index("${avisoEntradas()}")


def test_el_color_es_azul_noche_y_el_boton_pasa_al_claro():
    """Lo pidió el auditor el 20-11-2026: «cámbiale el color» (antes, crema y dorado)."""
    plantilla = web.PLANTILLA.read_text(encoding="utf-8")
    raiz = plantilla[plantilla.index(":root{") : plantilla.index("}", plantilla.index(":root{"))]
    assert "--fondo:#0b1220" in raiz and "color-scheme:dark" in raiz
    assert ':root[data-theme="light"]{' in plantilla
    assert '<meta name="theme-color" content="#0b1220">' in plantilla
    assert web.MANIFEST["theme_color"] == web.MANIFEST["background_color"] == "#0b1220"
    assert "16130c" not in plantilla  # ni rastro del color viejo


def test_las_negritas_de_la_ia_se_muestran_como_negritas_sin_abrir_html():
    plantilla = web.PLANTILLA.read_text(encoding="utf-8")
    assert "negritas(esc(x))" in plantilla  # primero se escapa, después la negrita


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
