"""La pantalla «Subir Excel» y el «Buzón» de la página nueva (06-11-2026, static/v2/v2-entrada.js).

Lo que estas pruebas cuidan, de lo que pidió Yesid ese día:
- «EL AUDITOR SUBE EL EXCEL. EL MOTOR HACE EL TRABAJO. EL BUZÓN ME ENTREGA LOS
  PROBLEMAS»: la pantalla sube el libro, espera diciendo que sigue vivo y
  muestra lo que encontró, por causa y por entidad;
- «Las acciones sensibles deben conservar autorización expresa»: cargar a la
  bandeja (que pone a la IA a responder y manda correos) va con una ventana de
  confirmación que lo dice, y deja anotado quién lo autorizó;
- los cuatro pilares: estado de carga, error que se entiende, estado vacío y la
  plata con el formato único (V2.cop, nunca toLocaleString suelto);
- (entrega 2, ese mismo día) MUTUAL SER factura por factura: «Ejecutar la revisión
  previa… Solicitar autorización. Ejecutar el envío autorizado. Guardar
  evidencia», «No declares enviada una factura sin evidencia verificable» y
  «Enviar sin Nota de Ajuste» por factura, sin heredarse.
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
    # 09-11-2026 (PN-26): en el menú por etapas van en «1 · Recibir», y llevan la
    # etiqueta «En prueba» hasta que se prueben en el PC con un caso real.
    menu = BASE[BASE.index("var MENU = [") :]
    menu = menu[: menu.index("];")]
    assert (
        "{ id: 'entrada', g: 'recibir', t: 'Subir Excel', ico: 'excel', gestor: true, propia: true, prueba: true }"
        in menu
    )
    assert (
        "{ id: 'buzon', g: 'recibir', t: 'Buzón', ico: 'buzon', quien: 'coord', propia: true, prueba: true }"
        in menu
    )
    assert menu.index("id: 'entrada'") < menu.index("id: 'buzon'") < menu.index("id: 'bandeja'")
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
    cuerpo = JS[i : JS.index("// ──", i)]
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


# ── MUTUAL SER, factura por factura (entrega 2) ─────────────────────────


def _funcion(nombre: str) -> str:
    i = JS.index(f"function {nombre}(")
    siguiente = [j for j in (JS.find("\n  function ", i + 1), JS.find("// ──", i)) if j > 0]
    return JS[i : min(siguiente)]


def test_mutual_factura_por_factura_usa_las_rutas_del_motor():
    for ruta in (
        "'/envios'",
        "'/revision-previa'",
        "'/enviar'",
        "'/entrada-unica/envios/'",
        "'/evidencia'",
    ):
        assert ruta.strip("'") in JS, ruta


def test_enviar_es_de_una_factura_y_pide_la_casilla_de_autorizacion():
    cuerpo = _funcion("enviarFactura")
    assert 'name="autorizo" required' in cuerpo
    assert "b.disabled = !form.autorizo.checked" in cuerpo, "el botón se prende con la casilla"
    assert "if (!form.autorizo.checked) return;" in cuerpo
    assert "autorizo: true" in cuerpo and "factura: f.factura" in cuerpo
    assert "facturas:" not in cuerpo, "el envío nunca va de a varias"
    # «Enviar sin Nota de Ajuste»: una casilla de esta factura, nunca heredada.
    assert "sin_nota_de_ajuste: form.sin_nota.checked" in cuerpo
    assert "solo para esta factura" in cuerpo
    # Dice qué va a pasar, y que sin el aviso del portal no se da por enviada.
    assert "si el aviso no sale, la factura <b>no</b> se da por enviada" in cuerpo
    assert "no tiene una revisión previa con los textos" in cuerpo


def test_la_revision_previa_solo_lee_el_portal_y_lo_dice():
    assert "solo lee el portal" in JS
    cuerpo = _funcion("pedirRevision")
    assert "/revision-previa'" in cuerpo and "finalizar" not in cuerpo and "autorizo" not in cuerpo


def test_mientras_el_robot_trabaja_la_pantalla_dice_que_sigue_vivo():
    cuerpo = _funcion("seguirEnvios")
    assert "}, 4000);" in cuerpo and "data.en_curso" in cuerpo
    assert "refrescarHistorial(cont, d)" in cuerpo, "al terminar, el historial se pone al día"
    assert "envio.progreso || 'En cola'" in JS and "eu-en-curso" in JS


def test_la_evidencia_se_baja_del_motor():
    assert "Ver la evidencia (PDF del aviso)" in JS
    assert "solo se da por enviada con la foto del aviso del portal" in JS
    cuerpo = _funcion("pintarEnvios")
    assert "{ blob: true }" in cuerpo and "V2.bajar(" in cuerpo


def test_la_autorizacion_del_envio_no_se_toma_por_la_de_la_bandeja():
    """La pantalla da por cargada la bandeja si ve «AUTORIZACION» en el historial: el
    envío se anota como «AUTORIZACION_ENVIO»."""
    servicio = (RAIZ / "app" / "services" / "procesos_entrada.py").read_text(encoding="utf-8")
    i = servicio.index("def autorizar_envio(")
    assert '"AUTORIZACION_ENVIO"' in servicio[i:]
    assert "e.accion === 'AUTORIZACION'" in JS


def test_cada_estado_tiene_su_color_en_la_pagina():
    from app.services.envios_factura import ESTADOS

    css = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
    assert len(ESTADOS) == 9
    for nombre, tono in ESTADOS.values():
        assert f".v2-tag-{tono}" in css, (nombre, tono)


def test_lo_que_se_escribe_se_recuerda_sin_romper_si_no_hay_almacenamiento():
    cuerpo = JS[JS.index("function recordado(") : JS.index("function tag(")]
    assert cuerpo.count("try {") == 2 and cuerpo.count("catch (e)") == 2


def test_las_cifras_de_plazo_dicen_de_donde_salen_y_llevan_a_vencimientos():
    """10-11-2026: desde el #1109 se cuentan con la regla de Vencimientos (15 días
    hábiles desde la recepción), no con la columna VENCE de Cartera; y desde
    P-177 no van al buzón: las tarjetas llevan a Vencimientos."""
    assert "la columna VENCE de la lista de Cartera" not in JS
    assert "15 días hábiles desde la recepción de cada glosa" in JS
    for etiqueta in ("'Vencidas'", "'Vencen hoy'", "'Margen crítico'"):
        tarjeta = JS[JS.index("etiqueta: " + etiqueta) :]
        tarjeta = tarjeta[: tarjeta.index("})")]
        assert "fuente: PLAZO_FUENTE" in tarjeta and "enlace: '#/vencimientos'" in tarjeta


def test_la_tarjeta_de_incidencias_cuenta_solo_los_casos_que_van_al_buzon():
    """Con los plazos fuera del buzón (P-177), la tarjeta decía «2 incidencias, 136
    casos» cuando esas dos tenían 46: contaba también los 90 de plazo."""
    tarjeta = JS[JS.index("etiqueta: 'Incidencias'") :]
    tarjeta = tarjeta[: tarjeta.index("})")]
    assert "casosAlBuzon(r)" in tarjeta and "hallazgos_total" not in tarjeta
    assert "function casosAlBuzon(r)" in JS
