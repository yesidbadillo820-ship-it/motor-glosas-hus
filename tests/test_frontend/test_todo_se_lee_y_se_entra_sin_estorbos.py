"""Estética, etapas 1, 2 y 5: que todo se lea, que hable claro y entrar sin estorbos (06-10-2026).

Plan de la estética del 06-10 (https://claude.ai/artifact/C3PbbJgRE1cGKmZ5TCv17p),
aprobado completo por Yesid ese día, con el modo claro por defecto.

Lo que midió el plan en la pantalla de verdad:

- En el modo oscuro, que era con el que arrancaba el motor desde el 03-09, el
  escrito tenía un contraste de 1,09 a 1 y el aviso «El escrito no está listo
  para radicar», de 1,14 a 1. Para leer bien hace falta por lo menos 4,5 a 1.
- Al entrar salían dos recorridos de bienvenida a la vez.
- Al coordinador le salía «No tiene permiso para esto» apenas entraba: la
  pantalla le preguntaba al diagnóstico, que es solo del administrador.
- Los botones redondos flotantes tapaban parte del resultado.
- El gestor veía el nombre del modelo de IA y jerga en inglés.

`test_la_pantalla_de_verdad` abre el motor de verdad, con una base vacía y una
IA de mentiras (`navegador/motor_de_prueba.py`), en un navegador
(`navegador/pantalla.js`), y revisa todo eso de una vez: es una sola prueba
para que se abra un solo motor aunque la batería corra en paralelo. Donde no
hay node, Playwright o Chromium, se salta. Las de `TestEnElCodigo` leen el
código y corren en todas partes.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
NAVEGADOR = Path(__file__).resolve().parent / "navegador"
INDEX = RAIZ / "static" / "index.html"
HEALTHTECH = RAIZ / "static" / "healthtech.js"

# Lo que el gestor no tiene por qué leer: jerga en inglés, nombres de
# programas y proveedores, y formas de tratar distintas de «usted».
PROHIBIDO_EN_PANTALLA = [
    "Powered by",
    "QUALITY GATE",
    "Quality Gate",
    "score",
    "Dashboard",
    "Auto-Pilot",
    "AUTO-PILOT",
    "Error desconocido",
    "Error HTTP",
    "modelo-de-prueba",
    "Fly Secrets",
    "API key",
    "Pegá",
    "Incluí",
    "Configurá",
    "Escribí",
    "preguntá",
    "tu dictamen",
    "tu herramienta",
    "Ya la respondiste",
]


def _modulos_globales_de_node() -> str | None:
    node = shutil.which("node")
    npm = shutil.which("npm")
    if not node or not npm:
        return None
    try:
        raiz = subprocess.run([npm, "root", "-g"], capture_output=True, text=True, timeout=60)
    except Exception:
        return None
    carpeta = raiz.stdout.strip()
    return carpeta if carpeta and Path(carpeta, "playwright").is_dir() else None


def _puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _medir_la_pantalla(carpeta: Path) -> dict:
    modulos = _modulos_globales_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    puerto = _puerto_libre()
    entorno = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "COV_"))}
    motor = subprocess.Popen(
        [sys.executable, str(NAVEGADOR / "motor_de_prueba.py"), str(carpeta), str(puerto)],
        env=entorno,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{puerto}"
    try:
        limite = time.time() + 300
        while time.time() < limite:
            if motor.poll() is not None:
                pytest.fail("el motor de prueba se cerró al arrancar")
            try:
                urllib.request.urlopen(base + "/", timeout=5)
                if (carpeta / "clave.txt").exists():
                    break
            except Exception:
                time.sleep(1)
        else:
            pytest.fail("el motor de prueba no arrancó en 5 minutos")
        salida = subprocess.run(
            ["node", str(NAVEGADOR / "pantalla.js"), base, str(carpeta / "clave.txt")],
            env={**entorno, "NODE_PATH": modulos},
            capture_output=True,
            text=True,
            timeout=900,
        )
        assert salida.returncode == 0, salida.stderr[-3000:]
        datos = json.loads(salida.stdout.strip().splitlines()[-1])
        if "sin_navegador" in datos:
            pytest.skip(datos["sin_navegador"])
        return datos
    finally:
        motor.terminate()
        try:
            motor.wait(timeout=20)
        except subprocess.TimeoutExpired:
            motor.kill()


def test_la_pantalla_de_verdad(tmp_path):
    informe = _medir_la_pantalla(tmp_path / "motor_de_prueba")
    gestor, coordinador = informe["gestor"], informe["coordinador"]
    fallas: list[str] = []

    # Etapa 1 — que todo se lea, y que arranque en claro (decisión de Yesid).
    for quien, datos in (("gestor", gestor), ("coordinador", coordinador)):
        if datos["arranca_oscuro"]:
            fallas.append(f"al {quien} la pantalla le arranca en oscuro")
    for modo in ("claro", "oscuro"):
        medido = gestor[f"contraste_{modo}"]
        if medido["medidos"] < 50:
            fallas.append(f"en {modo} se midieron solo {medido['medidos']} textos del resultado")
        for f in medido["fallas"]:
            fallas.append(
                f"en {modo}, «{f['texto']}» tiene contraste {f['contraste']} "
                f"(mínimo {f['minimo']}): letra {f['letra']} sobre {f['fondo']}"
            )

    # Etapa 5 — entrar sin estorbos.
    for quien, datos in (("gestor", gestor), ("coordinador", coordinador)):
        if len(datos["recorridos_al_entrar"]) > 1:
            fallas.append(f"al {quien} le salen {datos['recorridos_al_entrar']} al entrar")
        if datos["errores_al_entrar"]:
            fallas.append(
                f"al {quien} le salen avisos de error al entrar: {datos['errores_al_entrar']}"
            )
    if gestor["flotantes_sobre_el_resultado"]:
        fallas.append(f"tapan el resultado: {gestor['flotantes_sobre_el_resultado']}")

    # Etapa 3 — el resultado en tres capas (06-10). Antes: 12 bloques, el sello
    # LISTO / NO LISTO a 1.000 px, Imprimir y Copiar a 3.079 px.
    capas = gestor["capas"]
    if capas["veredicto_y"] is None or capas["veredicto_y"] > 200:
        fallas.append(f"la franja del veredicto no está arriba: {capas['veredicto_y']} px")
    if not (capas["imprimir_sin_bajar"] and capas["copiar_sin_bajar"]):
        fallas.append("Imprimir o Copiar no se ven sin bajar")
    if not capas["franja_fija"]:
        fallas.append("al bajar por el escrito, la franja del veredicto se pierde")
    if capas["escrito_y"] is None or capas["escrito_y"] >= 1000:
        fallas.append(f"el escrito empieza a {capas['escrito_y']} px (antes, 1.000)")
    if capas["motivos"] < 1:
        fallas.append("el escrito NO LISTO no dice sus motivos en la franja")
    if [p["texto"] for p in capas["pestanas"]] != ["Por qué este veredicto", "Herramientas"]:
        fallas.append(f"pestañas: {capas['pestanas']}")
    elif not capas["pestanas"][0]["elegida"]:
        fallas.append("la pestaña «Por qué este veredicto» no abre primero")
    if capas["piezas_que_faltan"]:
        fallas.append(f"se perdieron piezas del resultado: {capas['piezas_que_faltan']}")
    # Decisión de Yesid (06-10): con el escrito «NO LISTO PARA RADICAR» no se
    # ofrece «Marcar respondida»; con cualquier otro veredicto, sí.
    if capas["veredicto"] is None:
        fallas.append("el resultado no trae la franja del veredicto")
    elif capas["ofrece_marcar_respondida"] == (capas["veredicto"] == "bloqueado"):
        fallas.append(
            f"con el veredicto «{capas['veredicto']}», «Marcar respondida» "
            f"{'sale' if capas['ofrece_marcar_respondida'] else 'no sale'}"
        )

    # Etapa 4 — una sola espera, y errores que no se borran (06-10).
    if gestor["espera"]["indicadores"] != ["espera en el resultado"]:
        fallas.append(f"mientras analiza se ven: {gestor['espera']['indicadores']}")
    if not gestor["espera"]["reloj_avanza"]:
        fallas.append("el reloj de la espera no avanza")
    tarjeta = gestor["error"]["tarjeta"]
    if not tarjeta:
        fallas.append("si el análisis falla, no queda la tarjeta de error")
    else:
        if "falla de prueba del motor" not in tarjeta["texto"]:
            fallas.append("la tarjeta de error no dice el motivo que mandó el servidor")
        if not tarjeta["boton"]:
            fallas.append("la tarjeta de error no trae «Volver a intentar»")
        if not gestor["error"]["sigue_a_los_8_s"]:
            fallas.append("la tarjeta de error se borra sola")

    # Etapa 6 — el menú de cada cargo: sin repetidos, y ningún botón que
    # conteste «No tiene permiso para esto» (06-10).
    for quien, datos in (("gestor", gestor), ("coordinador", coordinador)):
        menu = datos["menu"]
        if menu["repetidos"]:
            fallas.append(f"el {quien} ve botones repetidos en el menú: {menu['repetidos']}")
        for caso in menu["sin_permiso"]:
            fallas.append(
                f"al {quien}, «{caso['boton']}» le contesta: {caso['respuestas'] or caso['avisos']}"
            )
    for boton in ("Diagnóstico", "Sugerencias"):
        if boton in coordinador["menu"]["botones"]:
            fallas.append(f"el coordinador ve «{boton}», que es solo del administrador")

    # Etapa 6, segunda parte — decisión de Yesid (06-10): «6 arriba, el resto
    # plegado». El gestor no pierde nada; el coordinador no cambia. Y buscar
    # y borrar en el menú no destapa lo que el cargo esconde.
    diario = [
        "Analizar glosa",
        "Mis glosas",
        "Vencimientos",
        "Historial",
        "Consulta Normativa",
        "Mi día",
    ]
    menu = gestor["el_menu"]
    if menu["se_ve"] != diario:
        fallas.append(f"al entrar, el gestor ve {menu['se_ve']} y no sus 6 tareas")
    if not menu["mas"] or menu["mas"]["abierto"] != "false":
        fallas.append("al gestor no le sale «Más herramientas» plegado")
    else:
        if sorted(menu["abierto"]) != sorted(gestor["menu"]["botones"]):
            fallas.append("al abrir «Más herramientas» no aparece todo lo que el gestor tiene")
        if menu["mas"]["n"] != str(len(menu["abierto"]) - len(diario)):
            fallas.append(
                f"«Más herramientas» dice {menu['mas']['n']}, y adentro hay otra cantidad"
            )
        for boton in ("Glosas ADRES", "Conciliación"):
            if boton not in menu["abierto"]:
                fallas.append(f"el gestor perdió «{boton}»")
        if menu["cerrado_otra_vez"] != diario:
            fallas.append("«Más herramientas» no se vuelve a plegar")
    if menu["buscando_adres"] != ["Glosas ADRES", "Validador ADRES"]:
        fallas.append(f"buscando «adres», el gestor ve {menu['buscando_adres']}")
    if coordinador["el_menu"]["mas"] is not None:
        fallas.append("al coordinador también le cambió el menú")
    for quien, datos in (("gestor", gestor), ("coordinador", coordinador)):
        if datos["el_menu"]["tras_buscar_y_borrar"] != datos["el_menu"]["se_ve"]:
            fallas.append(f"al {quien}, buscar y borrar en el menú le cambia los botones")

    # Etapa 7 — «Analizar todos» como tablero (06-10). Tres conceptos; el
    # segundo falla a propósito y después se sigue con los que faltan.
    lote = gestor["lote"]
    durante, con_falla, al_seguir = lote["durante"], lote["con_falla"], lote["al_seguir"]
    if not (durante["titulo"] or "").startswith("Analizando el lote: van 0 de 3"):
        fallas.append(f"mientras corre, el tablero dice {durante['titulo']!r}")
    if durante["estados"] != ["Analizando…", "En cola", "En cola"]:
        fallas.append(f"mientras corre, los renglones dicen {durante['estados']}")
    if not durante["detener"] or not durante["analizar_todos_deshabilitado"]:
        fallas.append("mientras corre, falta «Detener» o se puede arrancar otro lote encima")
    if durante["espera_lote"] != "Concepto 1 de 3 del lote":
        fallas.append(
            f"la espera de la derecha no dice qué concepto es: {durante['espera_lote']!r}"
        )
    if con_falla["titulo"] != "Lote terminado: 2 de 3 con dictamen":
        fallas.append(f"con un concepto fallido, el tablero dice {con_falla['titulo']!r}")
    if con_falla["estados"][1] != "✖ Falló: falla de prueba del concepto 2":
        fallas.append(f"el renglón que falló dice {con_falla['estados'][1]!r}, sin el motivo")
    if con_falla["seguir"] != "↻ Seguir con los que faltan (1)":
        fallas.append(f"no se ofrece seguir con el que falta: {con_falla['seguir']!r}")
    if al_seguir["titulo"] != "Lote terminado: 3 de 3 con dictamen" or al_seguir["seguir"]:
        fallas.append(f"al seguir, el tablero dice {al_seguir['titulo']!r}")
    if al_seguir["numeros"] != [1, 2, 3] or len(al_seguir["acordeon"]) != 3:
        fallas.append(f"al seguir, el resultado no trae los 3 en orden: {al_seguir['acordeon']}")
    # Con un concepto «no listo», el resumen no lleva el visto bueno verde
    # (etapa 8: con un bloqueo, ningún indicador dice listo).
    marca = "⚠" if any("No listo" in e for e in al_seguir["estados"]) else "✓"
    if al_seguir["encabezado"] != f"{marca} Lote completado — 3 dictámenes generados":
        fallas.append(f"al seguir, el resumen dice {al_seguir['encabezado']!r}")
    if lote["avisos_por_concepto"]:
        fallas.append(f"en el lote salieron avisos por concepto: {lote['avisos_por_concepto']}")
    medido = gestor["contraste_lote"]
    for f in medido["fallas"]:
        fallas.append(f"en el tablero del lote, «{f['texto']}» tiene contraste {f['contraste']}")

    # 27-10-2026 — el liquidador de tarifas rehecho: la ficha carga y se lee en
    # claro y en oscuro.
    liq = gestor["liquidador"]
    if not liq["cargo"]:
        fallas.append("la ficha del liquidador no cargó")
    if liq["filas"] < 10:
        fallas.append(f"«Tarifas más consultadas» pintó {liq['filas']} filas")
    # Revisión del 27-10: el campo de búsqueda quedaba a 1.275 px con una ventana
    # de 900, y el contraste se medía sin ningún resultado en la tabla.
    if not liq["calculadora"]["a_la_vista"]:
        fallas.append(
            f"la calculadora del liquidador no se ve al entrar: el campo está a "
            f"{liq['calculadora']['y']} px"
        )
    if liq["busqueda_filas"] < 2:
        fallas.append(f"la búsqueda del liquidador pintó {liq['busqueda_filas']} filas")
    for modo in ("claro", "oscuro"):
        for f in liq[modo]["fallas"]:
            fallas.append(
                f"en el liquidador, en {modo}, «{f['texto']}» tiene contraste {f['contraste']} "
                f"(mínimo {f['minimo']}): letra {f['letra']} sobre {f['fondo']}"
            )

    # Etapa 9 — el celular y el teclado (06-10).
    cel = informe["celular"]
    if cel["ancho_pagina"] > cel["ancho_ventana"]:
        fallas.append(f"a 390 px la página se corre de lado ({cel['ancho_pagina']} px)")
    if (
        cel["resultado"]["ancho"] < 380
        or cel["resultado"]["arriba"] < cel["formulario"]["abajo"] - 1
    ):
        fallas.append(
            f"a 390 px el formulario y el resultado no van uno debajo del otro: "
            f"{cel['formulario']} {cel['resultado']}"
        )
    if cel["botones_chicos"]:
        fallas.append(
            f"a 390 px hay controles del formulario de menos de 40 px: {cel['botones_chicos']}"
        )
    if cel["teclado"] != {"etapa": "RATIFICACION", "marcado": "true"}:
        fallas.append(f"«Etapa» no se elige con el teclado: {cel['teclado']}")
    # 27-10-2026 (ronda 2) — el liquidador en el celular: el botón junto al campo y a
    # la vista, y al menos una cifra de la fila sin deslizar la tabla de lado.
    liq_cel = cel["liquidador"]
    if not liq_cel["boton_a_la_vista"] or liq_cel["boton_arriba"] - liq_cel["campo_abajo"] > 60:
        fallas.append(f"a 390 px el botón «Buscar y liquidar» no queda junto al campo: {liq_cel}")
    if not liq_cel.get("hay_tabla") or not liq_cel.get("cifras_a_la_vista"):
        fallas.append(f"a 390 px no se ve ninguna cifra del liquidador sin deslizar: {liq_cel}")
    elif liq_cel["ancho_pagina"] > cel["ancho_ventana"]:
        fallas.append(f"a 390 px el liquidador corre la página de lado: {liq_cel}")
    # 28-10-2026 (ronda 3) — el modo «Grupo quirúrgico» y «Tarifas más consultadas»
    # tampoco obligan a deslizar la tabla para ver un valor.
    for cual in ("grupo", "frecuentes"):
        caja = liq_cel.get(cual) or {}
        if not caja.get("hay_tabla") or not caja.get("cifras_a_la_vista"):
            fallas.append(f"a 390 px no se ve ninguna cifra de «{cual}» sin deslizar: {caja}")
        elif caja.get("desliza_de_lado"):
            fallas.append(f"a 390 px la tabla de «{cual}» se desliza de lado: {caja}")
    if not gestor["deteccion_despues"]:
        fallas.append("después de un resultado, la detección automática ya no sale")
    etiquetas = gestor["etiquetas"]
    if etiquetas["for_sin_campo"]:
        fallas.append(f"etiquetas enlazadas a un campo que no existe: {etiquetas['for_sin_campo']}")
    for e in etiquetas["sueltas"]:
        if e["campo_al_lado"] or e["campos_en_su_caja"] == 1:
            fallas.append(f"la etiqueta «{e['texto']}» tiene un solo campo y no está enlazada a él")

    # Etapa 2 — que hable como el hospital.
    for palabra in PROHIBIDO_EN_PANTALLA:
        if palabra in gestor["texto_visible"]:
            fallas.append(f"el gestor ve «{palabra}»")
        if palabra in coordinador["texto_al_entrar"]:
            fallas.append(f"el coordinador ve «{palabra}»")

    assert not fallas, "\n".join(fallas)


class TestEnElCodigo:
    """Lo mismo, leído en el código: corre también donde no hay navegador."""

    @pytest.fixture(scope="class")
    def html(self):
        return INDEX.read_text(encoding="utf-8")

    def test_el_oscuro_solo_si_el_gestor_lo_escogio(self, html):
        js = HEALTHTECH.read_text(encoding="utf-8")
        assert "localStorage.getItem('dark') === '1'" in js
        assert "!== '0'" not in js
        assert "localStorage.getItem('dark')==='1'" in html
        assert "localStorage.getItem('dark')!=='0'" not in html

    def test_el_resultado_es_papel_tambien_en_oscuro(self, html):
        regla = html.split("body.dark #p-analizar .result-area{", 1)[1].split("}", 1)[0]
        assert "--text:#212B36" in regla
        assert "--bg-card:#FFFFFF" in regla

    def test_el_diagnostico_solo_lo_pide_el_administrador(self, html):
        """/admin/diagnostico es solo de SUPER_ADMIN (app/api/deps.py, get_admin)."""
        cuerpo = html.split("async function chequearEstadoAnthropic", 1)[1].split("\n}", 1)[0]
        assert "['SUPER_ADMIN']" in cuerpo
        assert "'COORDINADOR'" not in cuerpo

    def test_el_recorrido_de_analizar_no_arranca_solo(self, html):
        assert "(function bootTour()" not in html

    def test_los_botones_ya_no_flotan(self, html):
        assert 'class="fab-stack"' not in html
        for boton in ("asist-fab", "td-fab", "fb-fab", "nota-fab"):
            assert f'id="{boton}" class="hdr-ico' in html, boton

    def test_el_modelo_de_ia_solo_lo_ve_el_administrador(self, html):
        assert "'SUPER_ADMIN' ? '<span class=\"pill pill-teal\">'+escHtml(d.modelo_ia" in html

    def test_el_resultado_tiene_franja_escrito_y_pestanas(self, html):
        """Etapa 3: la evidencia va ANTES del escrito (decisión del 09-09) y las
        correcciones del motor también (31-08); lo demás, en pestañas."""
        cuerpo = html.split("function renderResult(", 1)[1].split("\nfunction ", 1)[0]
        orden = cuerpo.split("  var html = cabecera", 1)[1]
        piezas = [
            "+ veredicto",
            "+ evidencia",
            "+ pintarCorrecciones(window._paCorrecciones)",
            "+ escrito",
            "+ pestanas",
        ]
        posiciones = [orden.index(p) for p in piezas]
        assert posiciones == sorted(posiciones), "cambió el orden de las capas"
        assert (
            "position:sticky" in html.split(".result-area > .res-veredicto{", 1)[1].split("}", 1)[0]
        )

    def test_una_sola_espera_y_errores_que_no_se_borran(self, html):
        """Etapa 4: sin el telón de frases que rotan ni los «agentes» por reloj;
        la narración va dentro del resultado; los avisos de error duran 15 s."""
        analizar = html.split("async function analizar(modoOverride){", 1)[1].split("\n}\n", 1)[0]
        assert "showLoading();" not in analizar
        assert analizar.count("mostrarErrorAnalisis(") >= 4
        narracion = html.split("function iniciarNarracion(traceId){", 1)[1].split("\n}\n", 1)[0]
        assert "panel.style.cssText = 'position:fixed" not in narracion
        assert "_area.appendChild(panel)" in narracion
        assert "(type === 'error' ? 15000 : 5500)" in html
        gancho = html.split("(function paHookAnalizar(){", 1)[1].split("})();", 1)[0]
        assert "paShowPipeline();" not in gancho

    def test_la_pantalla_trata_de_usted(self, html):
        """Etapa 2, lo que se le escapó (06-10): «¿La cerrás igual?», «Pegalo en
        el dictamen», «No podrás usar el sistema»… Ningún texto que vea el
        auditor le habla de «vos» o de «tú». Se leen los textos entre comillas y
        entre etiquetas; los comentarios del código no cuentan."""
        no_son_verbos = {
            "además",
            "adiós",
            "anís",
            "atrás",
            "compás",
            "cortés",
            "demás",
            "después",
            "detrás",
            "estrés",
            "francés",
            "inglés",
            "interés",
            "jamás",
            "maíz",
            "mamás",
            "país",
            "papás",
            "quizás",
            "raíz",
            "revés",
            "través",
        }
        segunda_persona = re.compile(r"\b[A-Za-zÁÉÍÓÚáéíóúñÑ]{3,}(?:ás|és|ís)\b")
        pronombres = re.compile(r"(?<![\w-])(?:tu|tus|te|ti|contigo|vas|vos)(?![\w-])", re.I)
        pegados = re.compile(
            r"\b(?:Pedile|Pegalo|Llenalo|cambialo|imprimila|atendelas|Mostrame|Buscame|"
            r"Fijate|Decime|Contame|Avisame|Mandame|Pasame|Repite|Imprime o guarda|"
            r"desplázate|fíjate|asegúrate|acuérdate|olvídate|dirígete|suscríbete)\b",
            re.I,
        )
        # El «tú», que lo de arriba no veía (06-10, etapa 9): «Abre una glosa
        # primero», «Escribe al menos unas palabras», «Cuéntanos…», «Tú» en la
        # barra de Mi desempeño. De usted es «Abra», «Escriba», «Cuéntenos».
        tuteo = re.compile(
            r"(?:^\W*|[.!?:]\s+)(?:Escribe|Selecciona|Pega|Abre una|Marca(?= al menos| glosas|\s*<b>|\s*\")|"
            r"Ingresa|Indica|Completa|Presiona|Intenta|Sube|Agrega|Copia con|Verifica que|"
            r"Reporta|Cuéntanos|Cárgalo|Pégalo)\b"
            r"|\b(?:esperabas|pídele|necesites|tipeaste|Volviste|tuya|tuyo|Tú|vuelve a refinar|o usa el botón)\b"
        )
        hallados = []
        for n, linea in enumerate(html.splitlines(), 1):
            if linea.strip().startswith(("//", "<!--", "*", "/*")):
                continue
            for grupo in re.findall(
                r"'([^'\\]*(?:\\.[^'\\]*)*)'|\"([^\"\\]*(?:\\.[^\"\\]*)*)\"|>([^<>]{3,})<", linea
            ):
                texto = next((x for x in grupo if x), "")
                if not re.search(r"[a-záéíóú]{3,}\s+[a-záéíóú]{2,}", texto, re.I):
                    continue
                for m in segunda_persona.finditer(texto):
                    if m.group(0).lower() not in no_son_verbos:
                        hallados.append(f"renglón {n}: «{m.group(0)}» en «{texto[:80]}»")
                for rx in (pronombres, pegados, tuteo):
                    for m in rx.finditer(texto):
                        hallados.append(f"renglón {n}: «{m.group(0)}» en «{texto[:80]}»")
        assert not hallados, "\n".join(hallados)

    def test_el_menu_no_repite_nombres(self, html):
        """Etapa 6: «Contratos» y «Pre-auditoría» salían dos veces, cada una para
        una pantalla distinta. Cada botón lleva el nombre de su pantalla."""
        menu = re.search(r'<aside class="sidebar-nav".*?</aside>', html, re.S).group(0)
        nombres = []
        for boton in re.findall(
            r"<button[^>]*class=\"sn-item[^\"]*\"[^>]*>.*?</button>", menu, re.S
        ):
            if "display:none" in boton.split(">", 1)[0]:
                continue
            m = re.search(r'<span class="sn-item-label">([^<]+)</span>', boton)
            if m:
                nombres.append(m.group(1).strip().lower())
        repetidos = sorted({x for x in nombres if nombres.count(x) > 1})
        assert not repetidos, repetidos
        for nombre in (
            "malla contractual",
            "pre-auditoría concurrente",
            "pre-auditoría de facturas",
            "tablero",
        ):
            assert nombre in nombres, nombre
        assert "dashboard" not in nombres

    def test_lo_del_administrador_lleva_su_marca(self, html):
        """Etapa 6: el servidor deja «Diagnóstico» y «Sugerencias» solo al
        administrador (get_admin), y al coordinador le contestaban 403."""
        for pantalla in ("diagnostico", "admin-sugerencias"):
            i = html.index(f"onclick=\"sidebarTab(this,'{pantalla}')\"")
            etiqueta = html[html.rindex("<button", 0, i) : i]
            assert 'data-solo-admin="1"' in etiqueta, pantalla
        cuerpo = html.split("function aplicarPermisosDelMenu(){", 1)[1].split("\n}\n", 1)[0]
        assert '[data-solo-admin="1"]' in cuerpo and "'SUPER_ADMIN'" in cuerpo

    def test_los_botones_azules_ya_no_parecen_seleccionados(self, html):
        """Etapa 6: Importar recepción, Importación masiva y Pre-auditoría de
        facturas tenían fondo azul y letra blanca, como el botón elegido."""
        assert not re.search(r"\.sn-highlight\s*\{[^}]*background", html)
        assert not re.search(r"\.sn-highlight[^{]*\{[^}]*color:#fff", html)

    def test_lo_urgente_de_hoy_no_dice_que_es_ia(self, html):
        """El botón 🤖 «Asistente IA: qué hacer hoy» cuenta reglas fijas sobre
        las glosas (usuarios.py, yo_asistente_proactivo): no llama a ninguna IA.
        La pantalla no puede decir que sí."""
        for frase in (
            "Asistente IA: qué hacer hoy",
            "según la IA",
            "La IA detectó",
            ">Asistente proactivo<",
        ):
            assert frase not in html, frase

    def test_el_gestor_tiene_seis_arriba_y_el_resto_plegado(self, html):
        """Etapa 6, decisión de Yesid (06-10): «6 arriba, el resto plegado».
        Las seis, en el orden que aprobó; solo para el rol AUDITOR; y lo que el
        cargo esconde no se pasa a «Más herramientas»."""
        assert (
            "var MENU_DIARIO_GESTOR = ['analizar', 'mis-glosas', 'vencimientos', "
            "'historial', 'consulta-normativa', 'mi-dia'];"
        ) in html
        cuerpo = html.split("function ordenarMenuDelGestor(){", 1)[1].split("\n}\n", 1)[0]
        assert "if(rol !== 'AUDITOR') return;" in cuerpo
        assert "b.style.display === 'none') return;" in cuerpo
        assert "aplicarPermisosDelMenu();" in cuerpo
        arranque = html.split("  aplicarRestriccionesRol();\n", 1)[1][:300]
        assert "ordenarMenuDelGestor();" in arranque

    def test_el_buscador_del_menu_no_destapa_lo_escondido(self, html):
        """Etapa 6 (06-10): el buscador del menú usaba style.display, el mismo
        interruptor con el que se esconde lo de cada cargo. Escribir y borrar
        pasaba al gestor de 19 botones a 35."""
        cuerpo = html.split("function paFiltrarSidebar(query){", 1)[1].split("\n}\n", 1)[0]
        # Ni a los botones (it) ni a los grupos (g); el aviso de «nada
        # coincide» sí se muestra y se esconde con style.display.
        for quien in ("it.style.display", "g.style.display"):
            assert quien + " =" not in cuerpo and quien + "=" not in cuerpo, quien
        assert "sn-no-coincide" in cuerpo

    def test_el_lote_es_un_tablero(self, html):
        """Etapa 7 (06-10): sin un aviso por concepto, con detener y seguir, y
        sin el telón viejo al regenerar un dictamen."""
        lote = html.split("async function procesarConceptosSecuencial(", 1)[1].split("\n}\n", 1)[0]
        assert "toast('Analizando '" not in lote
        assert "if(_L.detener){" in lote
        assert "previos.concat(resultadosHtml)" in lote
        # 16-12-2026 (E2 del lote): la función recibe `opciones` (la lista de la Bandeja).
        arranque = html.split("function responderTodosLosConceptos(", 1)[1].split("\n}\n", 1)[0]
        assert "Ya hay un lote analizándose" in arranque
        analizar = html.split("async function analizar(modoOverride){", 1)[1].split("\n}\n", 1)[0]
        for aviso in (
            "toast('Análisis completado'",
            "toast('Error en el análisis'",
            "toast('Error de conexión'",
        ):
            for trozo in analizar.split(aviso)[:-1]:
                assert trozo.endswith("if(!_enLote) "), aviso
        # 19-10-2026: reanalizarConIA recibe además si ya se confirmó (antes
        # salían dos ventanas seguidas).
        regenerar = html.split("async function reanalizarConIA(glosaId, yaConfirmado, plata){", 1)[
            1
        ].split("\n}\n", 1)[0]
        assert "showLoading" not in regenerar and "_esperaEnResultado(" in regenerar

    def test_ningun_aviso_dice_http_a_secas(self, html):
        """Etapa 8 (06-10): 66 avisos de la página y 6 de healthtech.js decían
        «HTTP 500» cuando el servidor no explicaba el error. Ahora lo dicen en
        palabras, con `_respuestaSinExplicacion`."""
        import re as _re

        healthtech = HEALTHTECH.read_text(encoding="utf-8")
        for nombre, texto in (("index.html", html), ("healthtech.js", healthtech)):
            sueltos = _re.findall(r"'HTTP ' ?\+ ?\w+\.status", texto)
            assert not sueltos, f"{nombre}: {sueltos[:3]}"
        assert "Error: HTTP " not in html
        assert "window._respuestaSinExplicacion" in healthtech

    def test_el_verde_de_la_paleta_existe_y_se_lee(self, html):
        """Etapa 8 (06-10): --c-verde se usaba en nueve sitios y nunca estuvo
        definido: todos caían en #16a34a, 3,3 a 1 como letra."""
        raiz = html.split(":root{", 1)[1].split("}", 1)[0]
        oscuro = html.split("body.dark{", 1)[1].split("}", 1)[0]
        papel = html.split("body.dark #p-analizar .result-area{", 1)[1].split("}", 1)[0]
        assert "--c-verde:#047857;" in raiz
        assert "--c-verde:#4ade80;" in oscuro
        assert "--c-verde:#047857;" in papel

    def test_etapa_y_tono_son_botones_de_verdad(self, html):
        """Etapa 9 (06-10): eran <div> que solo respondían al clic; el teclado no
        llegaba y el lector de pantalla no sabía cuál estaba elegido."""
        assert not re.search(r'<div class="etapa-btn[\s"]', html)
        assert html.count('<button type="button" class="etapa-btn') == 6
        assert 'role="group" aria-labelledby="lbl-etapa"' in html
        assert 'role="group" aria-labelledby="lbl-tono"' in html
        cuerpo = html.split("function _marcarElegido(grupo, el){", 1)[1].split("\n}\n", 1)[0]
        assert "aria-pressed" in cuerpo

    def test_cargar_una_glosa_no_le_quita_la_marca_al_tono(self, html):
        """Etapa 9: al abrir una glosa, el código de la Etapa recorría también
        los botones del Tono y los dejaba todos sin marcar."""
        assert "document.querySelectorAll('.etapa-btn').forEach" not in html

    def test_cada_etiqueta_con_su_campo_al_lado_esta_enlazada(self, html):
        """Etapa 9: 94 etiquetas tenían su campo justo después y no estaban
        enlazadas (tocar la etiqueta no llevaba al campo; el lector de pantalla
        no las asociaba)."""
        patron = re.compile(
            r"<label\b(?![^>]*\bfor=)[^>]*>((?:(?!</label>).)*?)</label>\s*<(input|select|textarea)\b([^>]*)>",
            re.S,
        )
        sueltas = [
            m.group(1).strip()[:30]
            for m in patron.finditer(html)
            if not re.search(r"<(input|select|textarea)\b", m.group(1))
            and 'type="hidden"' not in m.group(3)
        ]
        assert not sueltas, sueltas[:5]

    @pytest.mark.parametrize(
        "etiqueta,campo",
        [
            ("Texto de la glosa", "f-glosa"),
            ("Soportes PDF", "f-pdf"),
            ("1. Glosas de la entidad", "obj-file-entidad"),
            ("2. Servicios facturados del DGH", "obj-file-dgh"),
            ("Modalidades tarifarias pactadas", "cm-modalidad-input"),
            ("Archivo de facturas del paquete", "ga-file-facturas"),
            ("Reparto del área", "ga-file-reparto"),
        ],
    )
    def test_la_etiqueta_con_un_solo_campo_mas_abajo_tambien(self, html, etiqueta, campo):
        """Etapa 9: siete etiquetas tienen su único campo unas líneas más
        abajo (después de una ayuda o de una barra de botones), no justo al
        lado. Entre ellas, la del campo principal: «Texto de la glosa»."""
        m = re.search(r"<label\b([^>]*)>\s*" + re.escape(etiqueta), html)
        assert m, f"no se encontró la etiqueta «{etiqueta}»"
        assert f'for="{campo}"' in m.group(1)
        assert html.count(f'id="{campo}"') == 1

    def test_el_formulario_no_nombra_al_proveedor_de_la_ia(self, html):
        """Etapa 2, lo que quedaba en las opciones avanzadas (06-10): «manda
        los PDFs binarios directos a Claude (~3-5x tokens… fonts raros)». La
        prueba del navegador no lo veía porque esas opciones arrancan
        cerradas. Se lee todo el formulario, con las ayudas que salen al pasar
        el ratón."""
        formulario = html.split('id="p-analizar"', 1)[1].split('id="result-area"', 1)[0]
        for palabra in ("Claude", "Anthropic", "Gemini", "Groq", "tokens", "binarios", "fonts"):
            assert palabra not in formulario, palabra

    def test_con_el_escrito_no_listo_no_se_ofrece_marcar_respondida(self, html):
        """Decisión de Yesid (06-10): mientras haya conceptos «NO LISTO PARA
        RADICAR», no se ofrece marcarlos como respondidos. En el resultado de
        una sola glosa el botón salía al lado del sello «NO LISTO»."""
        assert "if(CURRENT_GLOSA_ID && !qgBloqueado){" in html

    def test_en_el_celular_el_formulario_va_arriba(self, html):
        partes = html.split("@media (max-width:760px){\n  #p-analizar.panel.active{", 1)
        assert len(partes) == 2 and partes[1].startswith("flex-direction:column")

    def test_la_deteccion_automatica_vuelve_despues_del_primer_resultado(self, html):
        vivo = html.split("async function paPreviewLive(){", 1)[1].split("\n}\n", 1)[0]
        assert "_paPreviewPanel()" in vivo
        assert "function _paPreviewPanel(){" in html
