"""Tests del organizador de correos de glosas (tools/organizar_correos_glosas.py).

Cubren la lógica pura (clasificación, entidad, rutas, nombres, consecutivos)
y el procesamiento completo de un mensaje construido en memoria — sin IMAP.
Los casos de clasificación vienen de correos reales de la bandeja
glosasydevoluciones@hus.gov.co (AUDITOOL/DISPENSARIO, AXA, Salud Mía, ...).
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

import pytest

from tools import organizar_correos_glosas as org

CONFIG = org.cargar_config(None)


# ─── Utilidades ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "entrada,esperado",
    [
        ('Devolución: Radicado <No> "100570"', "Devolución_ Radicado _No_ _100570_"),
        ("  espacios   dobles  ", "espacios dobles"),
        ("termina en punto...", "termina en punto"),
        ("con\x00control", "con_control"),
    ],
)
def test_sanitizar_windows(entrada, esperado):
    assert org.sanitizar(entrada) == esperado


def test_decodificar_encabezado_mime():
    codificado = "=?UTF-8?Q?Devoluci=C3=B3n_de_Factura?="
    assert org.decodificar_encabezado(codificado) == "Devolución de Factura"
    assert org.decodificar_encabezado(None) == ""


def test_extraer_radicado():
    assert org.extraer_radicado("Devolución de Factura del Radicado No 100881") == "100881"
    assert org.extraer_radicado("Proceso en revisión Radicado No. 102666") == "102666"
    assert org.extraer_radicado("sin radicado") == ""


def test_extraer_texto_html():
    html = "<html><style>p{color:red}</style><body><p>Hola</p><p>Mundo</p></body></html>"
    assert org.extraer_texto_html(html) == "Hola\n\nMundo"


# ─── Clasificación de categoría (asuntos reales de la bandeja) ───────────────


@pytest.mark.parametrize(
    "asunto,categoria",
    [
        ("GLOSA DEL DIA 02/07/26 07:35 DE EMPRESA SOCIAL DEL ESTADO", "INICIAL"),
        ("53 Notificación de objeciones diarias 01 de julio.", "INICIAL"),
        ("Devolución de Factura del Radicado No 100881", "DEVOLUCIONES"),
        ("Solicitud cita de conciliación glosas ratificadas", "CONCILIACIONES"),
        ("Resultado glosas RATIFICADAS radicado 998", "RATIFICADA"),
        ("Envió Documentos a Terceros", "0-REVISAR"),
    ],
)
def test_clasificar_categoria(asunto, categoria):
    assert org.clasificar_categoria(asunto, [], CONFIG)[0] == categoria


def test_clasificar_mixto_glosas_y_devueltas_va_a_revision():
    """Un correo que mezcla glosas Y devoluciones lo decide un humano."""
    asunto = "NOTIFICACIÓN: FACTURAS GLOSADAS Y DEVUELTAS 30 JUNIO 2026"
    categoria, motivo = org.clasificar_categoria(asunto, [], CONFIG)
    assert categoria == "0-REVISAR"
    assert "GLOSA+DEVOLUCION" in motivo


def test_clasificar_usa_nombres_de_adjuntos():
    categoria, _ = org.clasificar_categoria(
        "Notificación", ["AUDITORIA_GLOSA_HUS_68001.pdf"], CONFIG
    )
    assert categoria == "INICIAL"


def test_ignorar_notificaciones_de_radicacion():
    assert org.debe_ignorarse("Cargue exitoso: 14 facturas procesadas", "x@y.co", CONFIG)
    assert org.debe_ignorarse("Errores en el procesamiento del ZIP: 178.zip", "x@y.co", CONFIG)
    assert org.debe_ignorarse("Proceso en revisión Radicado No 102666", "x@y.co", CONFIG)
    assert org.debe_ignorarse(
        "Confirmación de Radicación Aprobada – Radicado No 1", "x@y.co", CONFIG
    )
    assert org.debe_ignorarse(
        "Alerta de seguridad", "Google <no-reply@accounts.google.com>", CONFIG
    )
    assert not org.debe_ignorarse("GLOSA DEL DIA", "x@y.co", CONFIG)


def test_categoria_directa_por_asunto():
    """Los 'Reporte Glosas y Devoluciones' de COOSALUD (492 en el registro real
    de julio) iban todos a 0-REVISAR por la regla del mixto: van a INICIAL."""
    categoria, motivo = org.clasificar_categoria("Reporte Glosas y Devoluciones", [], CONFIG)
    assert categoria == "INICIAL"
    assert "asunto directo" in motivo
    assert org.clasificar_categoria("LIQ-202606015779", [], CONFIG)[0] == "INICIAL"
    assert org.clasificar_categoria("Factura objetada", [], CONFIG)[0] == "INICIAL"
    # el mixto sigue vivo para los demás asuntos ambiguos
    mixto = "NOTIFICACIÓN: FACTURAS GLOSADAS Y DEVUELTAS 30 JUNIO 2026"
    assert org.clasificar_categoria(mixto, [], CONFIG)[0] == "0-REVISAR"


def test_entidades_del_registro_real():
    casos = [
        ("HDI SEGUROS <glosas@hdiseguros.com.co>", "NOTIFICACION DE OBJECION", "HDI SEGUROS"),
        ("auditoria <cuentas@rgc.com.co>", "Envío documentos", "SEGUROS BOLIVAR"),
        ("ADRES <orfeo@adres.gov.co>", "Comunicación emitida por ADRES Orfeo 1", "ADRES"),
        ("x <glosas@ext.colmenaseguros.com>", "objeción", "COLMENA"),
        (
            "certificado <no@mailcert.lleida.net>",
            "LIQ-2026 (EMAIL CERTIFICADO de segurosmundial@mailer.co)",
            "SEGUROS MUNDIAL",
        ),
    ]
    for remitente, asunto, esperada in casos:
        entidad, ok = org.detectar_entidad(remitente, asunto, [], CONFIG)
        assert (entidad, ok) == (esperada, True), f"{remitente} -> {entidad}"


# ─── Detección de entidad ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "remitente,asunto,carpeta",
    [
        ("CONSORCIO AUDITOOL 25 <radicacion.auditool@tool.com.co>", "Devolución", "DISPENSARIO"),
        ("Archivo Colpatria <archivo.colpatria@grupomok.com>", "objeciones", "AXA"),
        ("x <notificaciones@segurosbolivar.com>", "glosa", "SEGUROS BOLIVAR"),
        ("noreply <glosas@saludmia.com.co>", "FACTURAS GLOSADAS", "SALUD MIA"),
    ],
)
def test_detectar_entidad_conocida(remitente, asunto, carpeta):
    entidad, identificada = org.detectar_entidad(remitente, asunto, [], CONFIG)
    assert (entidad, identificada) == (carpeta, True)


def test_entidad_desconocida_va_a_sin_identificar():
    """NUNCA usar el dominio del correo como carpeta (HUS.GOV.CO, GMAIL.COM...):
    lo no reconocido cae en una sola carpeta limpia para revisión humana."""
    entidad, identificada = org.detectar_entidad(
        "Karin <radicacionhus04@sinacsc.com>", "Envió Documentos a Terceros", [], CONFIG
    )
    assert entidad == "SIN IDENTIFICAR"
    assert not identificada


def test_sura_reconoce_dominio_epssura():
    """'epssura.com.co' no tiene borde de palabra antes de SURA."""
    entidad, ok = org.detectar_entidad(
        "SURA <notificaciones@epssura.com.co>", "NOTIFICACIÓN DE GLOSAS", [], CONFIG
    )
    assert (entidad, ok) == ("SURA", True)


def test_ignora_comunicaciones_internas_del_hospital():
    """Los 77 correos @hus.gov.co de la salida real eran avisos internos."""
    interno = "Cuentas HUS <glosas@hus.gov.co>"
    for asu in (
        "Conoce más sobre la Política Antitrámites",
        "Fwd: Socialización de memorando SIIFA",
        "Fwd: Notificación de cargue con inconsistencia .ZIP",
        "Re: NUEVA EPS - CODIGO UNICO DE VALIDACION - RES 948 DE 2026",
        "Invitación a radicar Fondo nacional de Salud PPL- Julio 2026",
    ):
        assert org.debe_ignorarse(asu, interno, CONFIG), asu
    # pero un glosa reenviada internamente NO se ignora (la clasifica el contenido)
    assert not org.debe_ignorarse("Fwd: Objeciones de glosa Factura HUS425560", interno, CONFIG)


# ─── Rutas, nombres y estado ─────────────────────────────────────────────────


def test_construir_carpeta_destino_estructura_servidor(tmp_path):
    fecha = datetime(2026, 7, 2, 8, 11, tzinfo=org.TZ_COLOMBIA)
    carpeta = org.construir_carpeta_destino(tmp_path, fecha, "DEVOLUCIONES", "DISPENSARIO", CONFIG)
    assert carpeta == tmp_path / "2026" / "07 JULIO" / "02" / "DEVOLUCIONES" / "DISPENSARIO"


def test_construir_carpeta_reutiliza_marcas_manuales(tmp_path):
    """El personal renombra carpetas a mano; el script debe reutilizarlas,
    no crear duplicadas: 07.JULIO, '01 OK SOLO NUEVA', 'DEVOLUCIONES OK',
    'DISPENSARIO SOFIA OK' (estructura real del servidor)."""
    existente = tmp_path / "2026" / "07.JULIO" / "01 OK SOLO NUEVA" / "DEVOLUCIONES OK"
    (existente / "DISPENSARIO SOFIA OK").mkdir(parents=True)
    fecha = datetime(2026, 7, 1, 8, 11, tzinfo=org.TZ_COLOMBIA)
    carpeta = org.construir_carpeta_destino(tmp_path, fecha, "DEVOLUCIONES", "DISPENSARIO", CONFIG)
    assert carpeta == existente / "DISPENSARIO SOFIA OK"


def test_carpeta_equivalente_acepta_plural_y_prefiere_la_mas_corta(tmp_path):
    (tmp_path / "RATIFICADAS").mkdir()
    assert org.carpeta_equivalente(tmp_path, "RATIFICADA").name == "RATIFICADAS"
    # '02' no debe confundirse con '021' ni con otra carpeta numérica
    (tmp_path / "021").mkdir()
    assert org.carpeta_equivalente(tmp_path, "02").name == "02"
    (tmp_path / "02 OK").mkdir()
    (tmp_path / "02 OK REVISADA COMPLETA").mkdir()
    assert org.carpeta_equivalente(tmp_path, "02").name == "02 OK"


def test_hora_correo_formato_manual():
    assert org.hora_correo(datetime(2026, 7, 2, 7, 21)) == "7.21"
    assert org.hora_correo(datetime(2026, 7, 2, 13, 30)) == "1.30"
    assert org.hora_correo(datetime(2026, 7, 2, 0, 5)) == "12.05"
    assert org.hora_correo(datetime(2026, 7, 2, 12, 0)) == "12.00"


def test_nombre_disponible_no_sobreescribe(tmp_path):
    (tmp_path / "DEV028158_324.pdf").write_bytes(b"x")
    assert org.nombre_disponible(tmp_path, "DEV028158_324.pdf").name == "DEV028158_324 (2).pdf"
    (tmp_path / "DEV028158_324 (2).pdf").write_bytes(b"x")
    assert org.nombre_disponible(tmp_path, "DEV028158_324.pdf").name == "DEV028158_324 (3).pdf"


def test_nombre_pdf_devolucion_usa_asunto():
    estado = org.Estado(None)
    fecha = datetime(2026, 7, 2, 8, 11, tzinfo=org.TZ_COLOMBIA)
    nombre = org.nombre_pdf_correo(
        "DEVOLUCIONES",
        "DISPENSARIO",
        "Devolución de Factura del Radicado No 100881",
        fecha,
        lambda: estado.siguiente_consecutivo(fecha, "DISPENSARIO"),
        CONFIG,
    )
    assert nombre == "Devolución de Factura del Radicado No 100881.pdf"
    # la plantilla de devoluciones no usa consecutivo: no debe gastarlo
    assert estado.datos["consecutivos"] == {}


def test_nombre_pdf_glosa_usa_hora_de_llegada():
    fecha = datetime(2026, 7, 2, 7, 21, tzinfo=org.TZ_COLOMBIA)
    nombre = org.nombre_pdf_correo("INICIAL", "AXA", "objeciones", fecha, lambda: 1, CONFIG)
    assert nombre == "AXA 7.21.pdf"


def test_consecutivo_por_dia_y_entidad():
    estado = org.Estado(None)
    dia = datetime(2026, 7, 2, tzinfo=org.TZ_COLOMBIA)
    otro_dia = datetime(2026, 7, 3, tzinfo=org.TZ_COLOMBIA)
    assert estado.siguiente_consecutivo(dia, "AXA") == 1
    assert estado.siguiente_consecutivo(dia, "AXA") == 2
    assert estado.siguiente_consecutivo(dia, "DISPENSARIO") == 1
    assert estado.siguiente_consecutivo(otro_dia, "AXA") == 1


def test_estado_persistencia_y_dedup(tmp_path):
    ruta = tmp_path / "estado.json"
    estado = org.Estado.cargar(ruta)
    estado.marcar("<msg-1@x>")
    estado.guardar()
    recargado = org.Estado.cargar(ruta)
    assert recargado.ya_procesado("<msg-1@x>")
    assert not recargado.ya_procesado("<msg-2@x>")


def test_estado_corrupto_respalda_y_sigue(tmp_path):
    ruta = tmp_path / "estado.json"
    ruta.write_text("{esto no es json", encoding="utf-8")
    estado = org.Estado.cargar(ruta)
    assert estado.datos["procesados"] == {}
    assert (tmp_path / "estado.corrupto.json").exists()


def test_config_ejemplo_sincronizado_con_defaults():
    """El JSON de ejemplo que edita el usuario debe ser idéntico a los defaults."""
    ruta = (
        Path(__file__).resolve().parents[2]
        / "tools"
        / "organizar_correos_glosas_config.ejemplo.json"
    )
    assert json.loads(ruta.read_text(encoding="utf-8")) == org.CONFIG_DEFECTO


# ─── Procesamiento completo de un mensaje (sin IMAP) ─────────────────────────


def _correo_devolucion() -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = "Devolución de Factura del Radicado No 100881"
    msg["From"] = "CONSORCIO AUDITOOL 25 <radicacion.auditool@tool.com.co>"
    msg["To"] = "glosasydevoluciones@hus.gov.co"
    msg["Date"] = "Thu, 2 Jul 2026 08:11:00 -0500"
    msg["Message-ID"] = "<devolucion-100881@tool.com.co>"
    msg.set_content("Estimada IPS, se presentaron devoluciones a facturas.")
    msg.add_alternative(
        "<html><body><p>Estimada IPS,</p><p>se presentaron devoluciones.</p></body></html>",
        subtype="html",
    )
    msg.add_attachment(
        b"%PDF-1.4 contenido de prueba",
        maintype="application",
        subtype="pdf",
        filename="DEV028158_324.pdf",
    )
    return msg


def test_procesar_mensaje_archiva_pdf_y_adjuntos(tmp_path):
    pytest.importorskip("reportlab")
    fila = org.procesar_mensaje(
        _correo_devolucion(),
        base=tmp_path,
        config=CONFIG,
        estado=org.Estado(None),
        dry_run=False,
        sin_pdf_correo=False,
        navegador=None,  # forzar la vía reportlab, determinista en CI
    )
    carpeta = tmp_path / "2026" / "07 JULIO" / "02" / "DEVOLUCIONES" / "DISPENSARIO"
    assert fila["estado"] == "ARCHIVADO"
    assert Path(fila["carpeta"]) == carpeta
    pdf_correo = carpeta / "Devolución de Factura del Radicado No 100881.pdf"
    assert pdf_correo.exists() and pdf_correo.stat().st_size > 0
    assert pdf_correo.read_bytes()[:5] == b"%PDF-"
    # el adjunto se renombra con la convención manual y queda ' (2)' por el choque
    adjunto = carpeta / "Devolución de Factura del Radicado No 100881 (2).pdf"
    assert adjunto.read_bytes() == b"%PDF-1.4 contenido de prueba"
    assert "DEV028158_324.pdf" in fila["archivos"]  # el original queda en el registro


def test_procesar_mensaje_dry_run_no_escribe(tmp_path):
    fila = org.procesar_mensaje(
        _correo_devolucion(),
        base=tmp_path,
        config=CONFIG,
        estado=org.Estado(None),
        dry_run=True,
        sin_pdf_correo=False,
        navegador=None,
    )
    assert fila["estado"] == "DRY_RUN"
    assert "DEV028158_324.pdf" in fila["archivos"]
    assert list(tmp_path.iterdir()) == []  # nada escrito


def test_procesar_mensaje_ignorado_no_clasifica(tmp_path):
    msg = EmailMessage()
    msg["Subject"] = "Cargue exitoso: 14 facturas procesadas"
    msg["From"] = "Notificaciones <notificaciones@simed.com.co>"
    msg["Date"] = "Mon, 6 Jul 2026 15:27:00 -0500"
    msg.set_content("Se cargaron las facturas con exito.")
    fila = org.procesar_mensaje(
        msg,
        base=tmp_path,
        config=CONFIG,
        estado=org.Estado(None),
        dry_run=False,
        sin_pdf_correo=False,
        navegador=None,
    )
    assert fila["estado"] == "IGNORADO"
    assert list(tmp_path.iterdir()) == []


def test_procesar_glosa_inicial_nombra_por_hora(tmp_path):
    """Dos correos AXA el mismo minuto: 'AXA 7.35 OK.pdf' y 'AXA 7.35 OK (2).pdf'."""
    pytest.importorskip("reportlab")
    estado = org.Estado(None)
    esperados = ("AXA 7.35.pdf", "AXA 7.35 (2).pdf")
    for numero, esperado in enumerate(esperados, start=1):
        msg = EmailMessage()
        msg["Subject"] = f"{52 + numero} Notificación de objeciones diarias 01 de julio."
        msg["From"] = "Archivo Colpatria <archivo.colpatria@grupomok.com>"
        msg["Date"] = "Thu, 2 Jul 2026 07:35:00 -0500"
        msg["Message-ID"] = f"<objeciones-{numero}@grupomok.com>"
        msg.set_content("Objeciones parciales o totales.")
        fila = org.procesar_mensaje(
            msg,
            base=tmp_path,
            config=CONFIG,
            estado=estado,
            dry_run=False,
            sin_pdf_correo=False,
            navegador=None,
        )
        assert fila["categoria"] == "INICIAL"
        carpeta = tmp_path / "2026" / "07 JULIO" / "02" / "INICIAL" / "AXA"
        assert (carpeta / esperado).exists()


def test_extraer_partes_omite_logo_inline_pequeno():
    msg = EmailMessage()
    msg["Subject"] = "x"
    msg.set_content("hola")
    msg.add_attachment(
        b"\x89PNG logo chiquito",
        maintype="image",
        subtype="png",
        filename="logo.png",
        disposition="inline",
        cid="<logo@firma>",
    )
    msg.add_attachment(
        b"%PDF-1.4 real",
        maintype="application",
        subtype="pdf",
        filename="soporte.pdf",
    )
    _, _, inlines, adjuntos = org.extraer_partes(msg, CONFIG)
    assert [n for n, _ in adjuntos] == ["soporte.pdf"]
    assert "logo@firma" in inlines  # sí disponible para incrustar en el PDF del correo


# ─── Endurecimiento (hallazgos de la revisión adversarial) ───────────────────


def test_charset_desconocido_no_tumba_la_corrida():
    """'unknown-8bit' o 'iso-8859-8-i' lanzan LookupError en decode() aunque se
    pase errors='replace': un solo correo así congelaba el archivado 3 días."""
    codificado = "=?unknown-8bit?B?SG9sYQ==?="  # 'Hola'
    assert org.decodificar_encabezado(codificado) == "Hola"
    assert org._decodificar_bytes(b"caf\xe9", "iso-8859-8-i") == "café"


def test_config_parcial_de_plantillas_no_rompe(tmp_path):
    """Un config que solo redefine una plantilla conserva las demás de fábrica."""
    propio = tmp_path / "config.json"
    propio.write_text(
        json.dumps({"plantillas": {"pdf_correo": {"DEVOLUCIONES": "{radicado} DEV"}}}),
        encoding="utf-8",
    )
    config = org.cargar_config(propio)
    assert config["plantillas"]["pdf_correo"]["DEVOLUCIONES"] == "{radicado} DEV"
    assert config["plantillas"]["pdf_correo"]["*"] == "{entidad} {hora}"
    assert config["plantillas"]["carpeta_entidad"] == "{entidad}"


def test_entidades_extra_se_suman_sin_borrar_las_de_fabrica(tmp_path):
    propio = tmp_path / "config.json"
    propio.write_text(
        json.dumps({"entidades_extra": [{"carpeta": "COOSALUD", "remitente": ["COOSALUD"]}]}),
        encoding="utf-8",
    )
    config = org.cargar_config(propio)
    assert config["entidades"][0]["carpeta"] == "COOSALUD"
    assert any(e["carpeta"] == "AXA" for e in config["entidades"])


def test_plantilla_invalida_usa_la_de_fabrica():
    fecha = datetime(2026, 7, 2, 7, 21, tzinfo=org.TZ_COLOMBIA)
    config = json.loads(json.dumps(org.CONFIG_DEFECTO))
    config["plantillas"]["pdf_correo"]["*"] = "{entidad} {variable_inventada} {mal:d}"
    nombre = org.nombre_pdf_correo("INICIAL", "AXA", "x", fecha, lambda: 1, config)
    assert nombre == "AXA 7.21.pdf"


def test_nombre_archivo_seguro_conserva_extension_y_reservados():
    largo = "A" * 300 + ".xlsx"
    seguro = org.nombre_archivo_seguro(largo, max_tallo=50)
    assert seguro.endswith(".xlsx") and len(seguro) <= 56
    assert org.nombre_archivo_seguro("CON.pdf") == "_CON.pdf"


def test_nombre_disponible_recorta_rutas_muy_largas(tmp_path):
    carpeta = tmp_path / "ENTIDAD OK"
    carpeta.mkdir()
    # nombre de 400+ chars: debe recortarse para que la ruta completa quepa
    # en MAX_PATH (el largo de tmp_path varía entre máquinas; el del nombre no)
    destino = org.nombre_disponible(carpeta, "B" * 400 + ".pdf")
    assert len(str(destino)) <= org.MAX_RUTA_WINDOWS
    assert destino.suffix == ".pdf"
    assert len(destino.stem) >= 8  # nunca degenerar el nombre a la nada


def test_fecha_correo_absurda_usa_hoy():
    msg = EmailMessage()
    msg["Date"] = "Thu, 2 Jul 2043 07:35:00 -0500"  # reloj dañado del remitente
    assert org.fecha_local_correo(msg).year == datetime.now().year
    msg2 = EmailMessage()
    msg2["Date"] = "Thu, 2 Jul 2003 07:35:00 -0500"
    assert org.fecha_local_correo(msg2).year == datetime.now().year


def test_adjunto_sin_nombre_no_se_pierde():
    msg = EmailMessage()
    msg["Subject"] = "x"
    msg.set_content("hola")
    msg.add_attachment(b"%PDF-1.4 sin nombre", maintype="application", subtype="pdf")
    for part in msg.walk():  # simular remitente que no manda filename
        if part.get_content_type() == "application/pdf":
            del part["Content-Disposition"]
            part["Content-Disposition"] = "attachment"
    _, _, _, adjuntos = org.extraer_partes(msg, CONFIG)
    assert len(adjuntos) == 1
    assert adjuntos[0][0].startswith("adjunto sin nombre 1")
    assert adjuntos[0][1] == b"%PDF-1.4 sin nombre"


def test_reenvio_rfc822_se_guarda_como_eml_sin_mezclar_cuerpos():
    interno = EmailMessage()
    interno["Subject"] = "Notificación original de Bolívar"
    interno.set_content("cuerpo interno que NO debe volverse el cuerpo principal")
    msg = EmailMessage()
    msg["Subject"] = "Fwd: Envió Documentos a Terceros"
    msg.set_content("cuerpo principal del reenvío")
    msg.add_attachment(interno)
    texto, _, _, adjuntos = org.extraer_partes(msg, CONFIG)
    assert "cuerpo principal" in texto
    assert "cuerpo interno" not in texto
    assert [n for n, _ in adjuntos] == ["Notificación original de Bolívar.eml"]
    assert b"cuerpo interno" in adjuntos[0][1]


def test_estado_reintentos_y_depuracion_de_consecutivos():
    estado = org.Estado(None)
    assert estado.fallos("<x@y>") == 0
    assert estado.registrar_fallo("<x@y>") == 1
    assert estado.registrar_fallo("<x@y>") == 2
    estado.marcar("<x@y>")  # al procesarse bien, se limpia el contador
    assert estado.fallos("<x@y>") == 0
    estado.datos["consecutivos"]["2020-01-01|VIEJA"] = 5
    estado.siguiente_consecutivo(datetime.now(org.TZ_COLOMBIA), "AXA")
    estado.depurar(dias=30)
    assert "2020-01-01|VIEJA" not in estado.datos["consecutivos"]
    assert len(estado.datos["consecutivos"]) == 1


def test_etiqueta_segura_y_carpeta_imap():
    assert org.etiqueta_segura('Archivado "Glosas" ya') == "Archivado-Glosas-ya"
    assert org.etiqueta_segura("Glosas Archivadás") == "Glosas-Archivadas"
    assert org._codificar_carpeta_imap("INBOX") == "INBOX"
    assert org._codificar_carpeta_imap("Glosas/Año") != "Glosas/Año"  # UTF-7 modificado


def test_lock_impide_corridas_solapadas(tmp_path):
    lock = tmp_path / "organizador.lock"
    assert org._adquirir_lock(lock) is True
    assert org._adquirir_lock(lock) is False  # segunda instancia no entra
    org._liberar_lock(lock)
    assert org._adquirir_lock(lock) is True


def test_registrar_fila_con_csv_bloqueado_usa_pendiente(tmp_path, monkeypatch):
    """Si el registro mensual está abierto en Excel, la fila cae al _pendiente."""
    mes = datetime.now(org.TZ_COLOMBIA).strftime("%Y-%m")
    (tmp_path / f"registro_{mes}.csv").mkdir()  # un directorio fuerza OSError al abrir
    org.registrar_fila(tmp_path, {"asunto": "x", "estado": "ARCHIVADO"})
    pendiente = tmp_path / f"registro_{mes}_pendiente.csv"
    assert pendiente.exists()
    assert "ARCHIVADO" in pendiente.read_text(encoding="utf-8-sig")


def test_base_por_defecto_respeta_variable_de_entorno(monkeypatch):
    monkeypatch.setenv("GLOSAS_BASE", r"D:\USUARIO CARTERA\Documents\PRUEBAS MAIL")
    assert org.base_por_defecto() == Path(r"D:\USUARIO CARTERA\Documents\PRUEBAS MAIL")
    monkeypatch.setenv("GLOSAS_BASE", "  ")  # vacía o espacios = servidor real
    assert org.base_por_defecto() == Path(org.DEFAULT_BASE)
    monkeypatch.delenv("GLOSAS_BASE")
    assert org.base_por_defecto() == Path(org.DEFAULT_BASE)


def test_la_base_va_primero_por_el_nombre_de_red_y_si_no_por_la_z(tmp_path, monkeypatch):
    """13-11-2026, Yesid: «la ruta Z: es mi ruta pero capaz en otro pc sea diferente».

    Una tarea programada o un PC sin la Z: conectada no ven la carpeta por la Z:;
    por su nombre de red (G-10), sí."""
    red, z = tmp_path / "red", tmp_path / "zeta"
    monkeypatch.delenv("GLOSAS_BASE", raising=False)
    monkeypatch.setattr(org, "BASE_RED", str(red))
    monkeypatch.setattr(org, "DEFAULT_BASE", str(z))
    z.mkdir()
    assert org.base_por_defecto() == z
    red.mkdir()
    assert org.base_por_defecto() == red
    monkeypatch.setenv("GLOSAS_BASE", str(tmp_path / "pruebas"))
    assert org.base_por_defecto() == tmp_path / "pruebas"


def test_la_corrida_dice_en_que_carpeta_archiva(tmp_path, monkeypatch, caplog):
    """Así se ve en la primera corrida real si entró por el nombre de red o por la Z:."""
    for variable in ("GLOSAS_IMAP_USER", "IMAP_USER", "GLOSAS_IMAP_PASSWORD", "IMAP_PASSWORD"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setattr(org, "setup_logging", lambda log_file=None: None)
    monkeypatch.setattr(
        sys,
        "argv",
        ["organizar_correos_glosas.py", "--dry-run", "--sin-pdf-correo", "--base", str(tmp_path)],
    )
    caplog.set_level(logging.INFO, logger="organizar_correos")
    with pytest.raises(SystemExit):  # sin credenciales no sigue; basta lo que dijo antes
        org.main()
    assert f"Carpeta donde se archiva: {tmp_path}" in caplog.text


def test_la_base_de_red_es_la_misma_carpeta_de_la_z():
    assert org.DEFAULT_BASE.startswith("Z:\\SERVIDOR GLOSAS\\")
    assert org.BASE_RED == (
        "\\\\Prime\\servidor_cartera_glosas\\SERVIDOR GLOSAS\\F\\RECEPCIÓN DE GLOSAS (NO ELIMINAR "
        "CARPETA)\\03-GLOSAS ESCANEADAS 2.0 (NO ELIMINAR CARPETA )"
    )


# ─── Determinación de categoría por CONTENIDO (glosas y/o devoluciones) ──────


def test_categoria_por_contenido_glosa_vs_devolucion():
    # texto con códigos: DE#### = devolución, resto = glosa
    dev, _ = org.categoria_por_contenido([], "codigos DE1601 DE4401 DE0601", CONFIG)
    assert dev == "DEVOLUCIONES"
    glo, _ = org.categoria_por_contenido([], "codigos TA2901 SO3602 CO0601", CONFIG)
    assert glo == "INICIAL"
    nada, motivo = org.categoria_por_contenido([], "sin codigos aqui", CONFIG)
    assert nada is None and "sin códigos" in motivo


def test_categoria_por_contenido_lee_xlsx_adjunto():
    import io

    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["Numero_Factura", "Codigo_Glosa_Dev", "Valor"])
    for cod in ("DE1601", "DE1601", "DE4401", "TA2901"):
        ws.append(["HUS1", cod, 100])
    buf = io.BytesIO()
    wb.save(buf)
    cat, motivo = org.categoria_por_contenido([("detalle.xlsx", buf.getvalue())], "", CONFIG)
    assert cat == "DEVOLUCIONES"  # 3 DE* vs 1 glosa
    assert "3 devoluciones" in motivo


def test_procesar_notificacion_mixta_decide_por_contenido(tmp_path):
    pytest.importorskip("reportlab")
    msg = EmailMessage()
    msg["Subject"] = "Notificación Glosas y/o Devoluciones Res. 2284 de 2023"
    msg["From"] = "FACTRAMED <notificaciones@factramed.com>"
    msg["Date"] = "Wed, 2 Jul 2026 09:00:00 -0500"
    msg["Message-ID"] = "<mixto-1@factramed.com>"
    msg.set_content("Cordial saludo, se anexan las glosas TA2901 y SO3602 del periodo.")
    fila = org.procesar_mensaje(
        msg,
        base=tmp_path,
        config=CONFIG,
        estado=org.Estado(None),
        dry_run=False,
        sin_pdf_correo=True,
        navegador=None,
    )
    # el asunto es ambiguo pero el cuerpo trae códigos de glosa -> INICIAL, no 0-REVISAR
    assert fila["categoria"] == "INICIAL"
    assert "contenido" in fila["motivo"]


def test_ignora_radicacion_parcialmente_aprobada():
    assert org.debe_ignorarse(
        "Radicación Parcialmente Aprobada – Radicado No 102886", "x@y.co", CONFIG
    )
