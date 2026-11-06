"""La pantalla «Subir Excel» y el «Buzón» de la página nueva (06-11-2026, static/v2/v2-entrada.js).

Lo que estas pruebas cuidan, de lo que pidió Yesid ese día:
- «EL AUDITOR SUBE EL EXCEL. EL MOTOR HACE EL TRABAJO. EL BUZÓN ME ENTREGA LOS
  PROBLEMAS»: la pantalla sube el libro, espera diciendo que sigue vivo y
  muestra lo que encontró, por causa y por entidad;
- «Las acciones sensibles deben conservar autorización expresa»: cargar a la
  bandeja (que pone a la IA a responder y manda correos) va con una ventana de
  confirmación que lo dice, y deja anotado quién lo autorizó;
- los cuatro pilares: estado de carga, error que se entiende, estado vacío y la
  plata con el formato único (V2.cop, nunca toLocaleString suelto).
"""

from __future__ import annotations

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
JS = (RAIZ / "static" / "v2" / "v2-entrada.js").read_text(encoding="utf-8")
HTML = (RAIZ / "static" / "v2.html").read_text(encoding="utf-8")


BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")


def test_la_pagina_carga_la_pantalla_y_trae_sus_botones():
    assert '<script src="/static/v2/v2-entrada.js"></script>' in HTML
    assert "V2.pantalla('entrada'" in JS and "V2.pantalla('buzon'" in JS
    # En «Más herramientas», primeros: el menú de arriba lo escogió Yesid (PN-19).
    mas = BASE[BASE.index("var MAS_HERRAMIENTAS = [") :]
    assert "{ id: 'entrada', t: 'Subir Excel', ico: 'excel', gestor: true, propia: true }" in mas
    assert "{ id: 'buzon', t: 'Buzón', ico: 'buzon', quien: 'coord', propia: true }" in mas
    assert mas.index("id: 'entrada'") < mas.index("id: 'validador'")
    assert 'data-pantalla="entrada"' not in HTML and 'data-pantalla="buzon"' not in HTML


def test_usa_las_rutas_del_motor():
    for ruta in (
        "'/entrada-unica/procesos'",
        "'/entrada-unica/procesos/' + id",
        "'/entrada-unica/procesos?limite=15'",
        "/reporte'",
        "/decisiones'",
        "'/glosas/importar-recepcion'",
        "'/buzon' + q",
        "'/buzon/' + id",
        "'/tarea'",
    ):
        assert ruta in JS, ruta


def test_tiene_estado_de_carga_error_y_vacio():
    assert JS.count("V2.cargando(") >= 4
    assert JS.count("V2.error(") >= 3
    assert JS.count("V2.vacio(") >= 4


def test_la_plata_va_con_el_formato_unico():
    assert "V2.cop(" in JS
    assert "toLocaleString" not in JS


def test_dice_que_sigue_vivo_mientras_revisa():
    assert "Revisando el libro (proceso" in JS
    assert "setTimeout(una, 1500)" in JS
    assert "Puede seguir trabajando" in JS


def test_cargar_a_la_bandeja_pide_autorizacion_y_la_anota():
    i = JS.index("function importarABandeja(")
    cuerpo = JS[i : JS.index("// ── Buzón", i)]
    assert "V2.ventana(" in cuerpo
    assert "tiene costo" in cuerpo and "por correo" in cuerpo  # dice lo que dispara
    assert "Sí, lo autorizo" in cuerpo
    assert cuerpo.index("'/glosas/importar-recepcion'") < cuerpo.index("/decisiones'")
    assert "accion: 'IMPORTAR_BANDEJA'" in cuerpo and "recepcion_import_id" in cuerpo


def test_el_buzon_dice_quien_arregla_cada_cosa_y_pide_nota_para_cerrar():
    assert (
        "ARCHIVO: 'El archivo'" in JS
        and "HUMANA: 'Una persona'" in JS
        and "CODIGO: 'El motor (código)'" in JS
    )
    i = JS.index("function accion(")
    cuerpo = JS[i : JS.index("V2.pantalla('entrada'", i)]
    assert 'required minlength="4"' in cuerpo  # resolver, descartar o verificar llevan nota
    assert "quedó anotado con su nombre y la hora" in cuerpo


def test_el_buzon_es_de_coordinacion_y_subir_excel_de_quien_trabaja_glosas():
    assert "if (!V2.esCoordinacion())" in JS
    assert "if (!V2.puedeEditar())" in JS
