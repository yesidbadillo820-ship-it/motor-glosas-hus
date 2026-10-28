"""El soporte que invoca la respuesta se nombra con su archivo y su página (P-117).

Las plantillas del Dispensario decían «CON LA PRESENTE RESPUESTA SE ANEXA EL
SOPORTE…», «SE APORTAN LOS SOPORTES DE CONSUMO…», «SE REMITE LA FILA
TARIFARIA…», y el robot del SIMED corre con `--sin-soportes`: no sube nada. En el
lote del 26-10 eran 43 textos de 11 facturas.

Yesid, 27-10-2026: «ya que tenemos en indenixador trabajando y buscando los
soportes se deberia traer ese soporte e incluso la hoja y pagina de donde esta».
Ese mismo día escogió (P-117):
- se NOMBRA en el texto, no se sube;
- con la PÁGINA DEL PDF (contada desde 1);
- con la frase «<DOCUMENTO> OBRA EN EL ARCHIVO <archivo>, PÁGINA <n>, DE LOS
  SOPORTES RADICADOS CON LA FACTURA»;
- si no se encuentra, la frase de MG-02 («EL HOSPITAL PONE A DISPOSICIÓN DE LA
  ENTIDAD …») y la glosa queda marcada para revisar.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
CARPETA = RAIZ / "tools" / "glosas_dispensario"
sys.path.insert(0, str(CARPETA))

import glosa_motor as gm  # noqa: E402
import ubicar_pruebas as up  # noqa: E402

AFIRMA_QUE_SE_ADJUNTA = (
    "SE ANEXA",
    "SE APORTA",
    "SE REMITE",
    "QUE SE APORTAN",
    "CON LA PRESENTE RESPUESTA SE",
)
TIPOS = [
    "TARIFA",
    "TARIFA_SALDO",
    "RE_ENCUADRE",
    "MISCODIFICACION",
    "PROC_INDEPENDIENTE",
    "ESTANCIA_CAUSACION",
    "CALIDAD_ESTANCIA",
    "INSUMO_MEDICAMENTO",
    "INSUMO_FACTURA",
    "MATERIALES",
    "SOPORTE",
    "LISTA_PRECIOS",
    "TARIFA_DISPOSITIVO",
    "PERTINENCIA",
    "AUTORIZACION",
    "FACTURACION",
]


def _pdf(tmp_path: Path, nombre: str, paginas: list[str]) -> Path:
    import pymupdf

    doc = pymupdf.open()
    for texto in paginas:
        pagina = doc.new_page()
        pagina.insert_text((50, 72), texto)
    ruta = tmp_path / nombre
    doc.save(ruta)
    doc.close()
    return ruta


# ─── Ningún texto dice que se adjunta lo que no se adjunta ──────────────────


@pytest.mark.parametrize("con_contrato", [False, True])
@pytest.mark.parametrize("tipo", TIPOS)
def test_ninguna_plantilla_dice_que_se_adjunta(tipo, con_contrato):
    texto = gm.argumento(tipo, "SE GLOSA", con_contrato=con_contrato).upper()
    # Lo que se cita de la entidad entre comillas («'NO SE ANEXA ACUERDO DE
    # TARIFAS'») no es una afirmación del hospital.
    texto = re.sub(r"'[^']*'", "", texto)
    for frase in AFIRMA_QUE_SE_ADJUNTA:
        assert frase not in texto, (tipo, frase)
    assert "[[" not in texto


@pytest.mark.parametrize("tipo", sorted(gm.DOCUMENTOS_QUE_INVOCA))
def test_sin_buscar_se_ofrece_con_la_frase_de_mg_02(tipo):
    texto = gm.argumento(tipo, "SE GLOSA").upper()
    assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD" in texto
    assert "OBRA EN EL ARCHIVO" not in texto


def test_redactar_no_deja_la_marca():
    texto, tipo = gm.redactar(
        "HUS552002", "SO0101", "903841", "GLUCOSA", 9000, "NO SE ANEXA SOPORTE"
    )
    assert tipo == "SOPORTE"
    assert "[[" not in texto and "SE ANEXA EL SOPORTE" not in texto
    assert gm.oracion_de_las_pruebas("SOPORTE") in texto


# ─── La frase sale del dato ──────────────────────────────────────────────────


def test_lo_hallado_se_nombra_con_archivo_y_pagina_y_lo_demas_se_ofrece():
    hallado = {"LA ORDEN MÉDICA": {"archivo": "HEV_900006037_HUS552002.pdf", "pagina": 3}}
    o = gm.oracion_de_las_pruebas("MISCODIFICACION", hallado)
    assert (
        "LA ORDEN MÉDICA OBRA EN EL ARCHIVO HEV_900006037_HUS552002.PDF, PÁGINA 3, "
        "DE LOS SOPORTES RADICADOS CON LA FACTURA." in o
    )
    assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL REPORTE DE RESULTADO." in o


def test_el_plural_concuerda():
    hallado = {"LAS NOTAS DE ENFERMERÍA": {"archivo": "HEV_1.pdf", "pagina": 7}}
    o = gm.oracion_de_las_pruebas("ESTANCIA_CAUSACION", hallado)
    assert "LAS NOTAS DE ENFERMERÍA OBRAN EN EL ARCHIVO HEV_1.PDF, PÁGINA 7" in o


def test_el_soporte_generico_ofrece_el_soporte_especifico_si_no_halla_nada():
    assert gm.oracion_de_las_pruebas("SOPORTE") == (
        "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL SOPORTE ESPECÍFICO DE LA PRESTACIÓN."
    )
    hallado = {"LA DESCRIPCIÓN QUIRÚRGICA": {"archivo": "HEV_1.pdf", "pagina": 2}}
    o = gm.oracion_de_las_pruebas("SOPORTE", hallado)
    assert "LA DESCRIPCIÓN QUIRÚRGICA OBRA EN EL ARCHIVO HEV_1.PDF, PÁGINA 2" in o
    assert "PONE A DISPOSICIÓN" not in o


def test_con_las_pruebas_cambia_solo_la_oracion_del_motor():
    texto, tipo = gm.redactar("HUS1", "SO0101", "903841", "GLUCOSA", 9000, "NO SE ANEXA SOPORTE")
    hallado = {"EL REPORTE DE RESULTADO": {"archivo": "HEV_1.pdf", "pagina": 4}}
    nuevo = gm.con_las_pruebas(texto, tipo, hallado)
    assert nuevo != texto
    assert "EL REPORTE DE RESULTADO OBRA EN EL ARCHIVO HEV_1.PDF, PÁGINA 4" in nuevo
    assert nuevo.replace(gm.oracion_de_las_pruebas(tipo, hallado), "") == texto.replace(
        gm.oracion_de_las_pruebas(tipo), ""
    )


def test_el_texto_cabe_en_el_portal_aun_con_todas_las_pruebas():
    """DS-06: el SIMED recibe hasta 4.000 caracteres."""
    hallado = {
        d: {"archivo": "HEV_900006037_HUS0000552002_ANEXOS_RADICACION.pdf", "pagina": 120}
        for d in gm.DOCUMENTOS_QUE_INVOCA["SOPORTE"][0]
    }
    texto, tipo = gm.redactar("HUS0000552002", "SO0101", "903841", "GLUCOSA", 9000, "NO SE ANEXA")
    assert len(gm.con_las_pruebas(texto, tipo, hallado)) <= 4000


# ─── El buscador: archivo y página reales ────────────────────────────────────


def test_halla_la_pagina_donde_esta_el_documento(tmp_path):
    hev = _pdf(
        tmp_path,
        "HEV_900006037_HUS552002.pdf",
        [
            "HISTORIA CLINICA - NOTA DE INGRESO",
            "EVOLUCION MEDICA",
            "DESCRIPCION QUIRURGICA - PROCEDIMIENTO 471102",
        ],
    )
    hallado = up.ubicar_pruebas("TARIFA_SALDO", up.leer_pdfs([hev]), cups="471102")
    assert hallado == {
        "LA DESCRIPCIÓN QUIRÚRGICA": {
            "archivo": "HEV_900006037_HUS552002.pdf",
            "pagina": 3,
            "termino": "DESCRIPCION QUIRURGICA",
        }
    }


def test_prefiere_la_pagina_que_nombra_el_servicio(tmp_path):
    hev = _pdf(
        tmp_path,
        "HEV_1.pdf",
        [
            "ORDEN MEDICA - 890201 CONSULTA",
            "ORDEN MEDICA - 903841 GLUCOSA",
        ],
    )
    hallado = up.ubicar_pruebas("MISCODIFICACION", up.leer_pdfs([hev]), cups="903841")
    assert hallado["LA ORDEN MÉDICA"]["pagina"] == 2


def test_el_soporte_generico_solo_cuenta_si_la_pagina_nombra_el_servicio(tmp_path):
    """Sin el CUPS en la página, la descripción quirúrgica de OTRO procedimiento
    no prueba el servicio glosado: no se cita."""
    hev = _pdf(tmp_path, "HEV_1.pdf", ["DESCRIPCION QUIRURGICA - 471102 APENDICECTOMIA"])
    assert up.ubicar_pruebas("SOPORTE", up.leer_pdfs([hev]), cups="903841") == {}
    hallado = up.ubicar_pruebas("SOPORTE", up.leer_pdfs([hev]), cups="471102")
    assert hallado["LA DESCRIPCIÓN QUIRÚRGICA"]["pagina"] == 1


def test_un_pdf_sin_texto_no_da_pagina(tmp_path):
    import pymupdf

    doc = pymupdf.open()
    doc.new_page()  # una hoja escaneada: sin capa de texto
    ruta = tmp_path / "EPI_1.pdf"
    doc.save(ruta)
    doc.close()
    assert up.ubicar_pruebas("TARIFA_SALDO", up.leer_pdfs([ruta]), cups="471102") == {}


def test_sin_pdf_no_hay_hallazgos():
    assert up.ubicar_pruebas("MISCODIFICACION", [], cups="903841") == {}
    assert up.ubicar_pruebas("LISTA_PRECIOS", [], cups="903841") == {}


# ─── El tipo de archivo de la Res. 2284 también dice qué documento es ────────
# Segunda corrida del lote del 26-10 (27-10-2026): en la HUS0000568235 el título
# «DESCRIPCION QUIRURGICA» está en la página 1 del DQX y los dos CUPS glosados en
# la 3; en la HUS0000568218 el CUPS está en la página 10 del PDX, que no trae
# «REPORTE DE RESULTADO». Con el título obligado en la página del CUPS, las 5
# glosas salían con «el hospital pone a disposición…».


def test_el_dqx_es_la_descripcion_quirurgica_aunque_el_titulo_este_en_otra_pagina(tmp_path):
    dqx = _pdf(
        tmp_path,
        "DQX_900006037_HUS568235.pdf",
        [
            "HISTORIA CLINICA - DESCRIPCION QUIRURGICA - CIRUJANO",
            "HISTORIA CLINICA - HALLAZGOS",
            "HISTORIA CLINICA - PROCEDIMIENTOS 772905 813104",
            "HISTORIA CLINICA - HOJA DE GASTO",
        ],
    )
    hallado = up.ubicar_pruebas("SOPORTE", up.leer_pdfs([dqx]), cups="772905")
    assert hallado == {
        "LA DESCRIPCIÓN QUIRÚRGICA": {
            "archivo": "DQX_900006037_HUS568235.pdf",
            "pagina": 3,
            "termino": "DQX",
            "por_el_archivo": True,
        }
    }
    texto = gm.oracion_de_las_pruebas("SOPORTE", hallado)
    assert texto == (
        "LA DESCRIPCIÓN QUIRÚRGICA OBRA EN EL ARCHIVO DQX_900006037_HUS568235.PDF, PÁGINA 3, "
        "DE LOS SOPORTES RADICADOS CON LA FACTURA."
    )


def test_el_pdx_es_el_reporte_de_resultado_y_salta_la_pagina_con_otro_titulo(tmp_path):
    pdx = _pdf(
        tmp_path,
        "PDX_900006037_HUS568218.PDF",
        [
            "HISTORIA CLINICA - ORDEN MEDICA 901221H",
            "HISTORIA CLINICA - BACTERIOLOGIA 901221H",
        ],
    )
    hallado = up.ubicar_pruebas("SOPORTE", up.leer_pdfs([pdx]), cups="901221H")
    assert hallado == {
        "EL REPORTE DE RESULTADO": {
            "archivo": "PDX_900006037_HUS568218.PDF",
            "pagina": 2,
            "termino": "PDX",
            "por_el_archivo": True,
        }
    }


def test_el_archivo_solo_cuenta_si_la_pagina_nombra_el_servicio(tmp_path):
    dqx = _pdf(tmp_path, "DQX_1.pdf", ["HISTORIA CLINICA - PROCEDIMIENTO 471102"])
    assert up.ubicar_pruebas("SOPORTE", up.leer_pdfs([dqx]), cups="903841") == {}
    # Fuera del SOPORTE genérico tampoco basta el archivo: sin título ni CUPS no se cita.
    assert up.ubicar_pruebas("TARIFA_SALDO", up.leer_pdfs([dqx]), cups="903841") == {}
    assert up.ubicar_pruebas("TARIFA_SALDO", up.leer_pdfs([dqx]), cups="") == {}


def test_el_titulo_con_el_servicio_gana_al_archivo(tmp_path):
    dqx = _pdf(tmp_path, "DQX_1.pdf", ["HISTORIA CLINICA - 471102"])
    hev = _pdf(tmp_path, "HEV_1.pdf", ["EVOLUCION", "DESCRIPCION QUIRURGICA 471102"])
    hallado = up.ubicar_pruebas("SOPORTE", up.leer_pdfs([dqx, hev]), cups="471102")
    assert hallado["LA DESCRIPCIÓN QUIRÚRGICA"] == {
        "archivo": "HEV_1.pdf",
        "pagina": 2,
        "termino": "DESCRIPCION QUIRURGICA",
    }


def test_el_archivo_solo_llena_lo_que_no_se_hallo(tmp_path):
    """Revisión en contra del 27-10: la regla del archivo no cambia lo que ya se
    citaba por título (fuera del SOPORTE genérico, el título sin el CUPS sigue
    como antes); solo cita lo que antes iba con «pone a disposición»."""
    hev = _pdf(tmp_path, "HEV_1.pdf", ["DESCRIPCION QUIRURGICA 890201"])
    dqx = _pdf(tmp_path, "DQX_1.pdf", ["HISTORIA CLINICA - CIRUJANO", "PROCEDIMIENTO 471102"])
    hallado = up.ubicar_pruebas("TARIFA_SALDO", up.leer_pdfs([hev, dqx]), cups="471102")
    assert hallado["LA DESCRIPCIÓN QUIRÚRGICA"] == {
        "archivo": "HEV_1.pdf",
        "pagina": 1,
        "termino": "DESCRIPCION QUIRURGICA",
    }
    # Sin ningún título, sí llena el hueco.
    solo = up.ubicar_pruebas("TARIFA_SALDO", up.leer_pdfs([dqx]), cups="471102")
    assert solo["LA DESCRIPCIÓN QUIRÚRGICA"]["pagina"] == 2


def test_en_el_soporte_el_archivo_solo_si_no_se_hallo_ninguno(tmp_path):
    """La HUS0000565790 (glosas 22 a 32) ya citaba la hoja de gasto del DQX. Una
    página de insumos sin título no puede agregar «LA DESCRIPCIÓN QUIRÚRGICA
    OBRA EN…» al lado de esa cita."""
    dqx = _pdf(
        tmp_path,
        "DQX_900006037_HUS565790.pdf",
        [
            "HISTORIA CLINICA DESCRIPCION QUIRURGICA 471102",
            "HOJA DE GASTO FMQ1672 SUTURA",
            "FMQ1672 FMQ0540 TOTAL",
        ],
    )
    hallado = up.ubicar_pruebas("SOPORTE", up.leer_pdfs([dqx]), cups="FMQ1672")
    assert hallado == {
        "LA HOJA DE GASTO": {
            "archivo": "DQX_900006037_HUS565790.pdf",
            "pagina": 2,
            "termino": "HOJA DE GASTO",
        }
    }


def test_la_continuacion_de_la_hoja_de_gasto_no_se_cita_como_otro_documento(tmp_path):
    """En el HUS la hoja de gasto lleva el título solo en su primera hoja (los PDE
    del lote del 26-10: el título en la 1 y los códigos en las demás) y en el DQX
    va después de la descripción quirúrgica."""
    dqx = _pdf(
        tmp_path,
        "DQX_1.pdf",
        [
            "HISTORIA CLINICA DESCRIPCION QUIRURGICA 471102",
            "HOJA DE GASTO SUTURAS Y GASAS",
            "FMQ1672 FMQ0540 TOTAL",
        ],
    )
    assert up.ubicar_pruebas("SOPORTE", up.leer_pdfs([dqx]), cups="FMQ1672") == {}


def test_el_pdx_de_la_568218_sigue_valiendo(tmp_path):
    """La forma real: «DESCRIPCION QUIRURGICA» en la página 9 del PDX y el CUPS en
    la 10. Yesid la miró el 27-10: «sí, la página 10 del PDX es el resultado»."""
    pdx = _pdf(
        tmp_path,
        "PDX_900006037_HUS568218.PDF",
        ["HISTORIA CLINICA - DESCRIPCION QUIRURGICA - PATOLOGIA", "HISTORIA CLINICA - 901221H"],
    )
    hallado = up.ubicar_pruebas("SOPORTE", up.leer_pdfs([pdx]), cups="901221H")
    assert hallado == {
        "EL REPORTE DE RESULTADO": {
            "archivo": "PDX_900006037_HUS568218.PDF",
            "pagina": 2,
            "termino": "PDX",
            "por_el_archivo": True,
        }
    }


def test_un_archivo_que_no_es_de_ese_documento_no_cuenta(tmp_path):
    """El HEV (historia) y el PDE no dicen por sí solos qué documento es la página."""
    hev = _pdf(tmp_path, "HEV_1.pdf", ["HISTORIA CLINICA - 21519H"])
    pde = _pdf(tmp_path, "PDE_1.pdf", ["HISTORIA CLINICA - 21519H"])
    assert up.ubicar_pruebas("SOPORTE", up.leer_pdfs([hev, pde]), cups="21519H") == {}


def test_los_prefijos_son_los_de_la_res_2284():
    import diagnosticar_soportes as diag

    for documento, prefijos in gm.PREFIJOS_DE_LOS_DOCUMENTOS.items():
        assert documento in gm.TERMINOS_DE_LOS_DOCUMENTOS
        for prefijo in prefijos:
            assert prefijo in diag.CODIGOS_SOPORTE
    assert up.prefijo_del_archivo("pdx_900006037_HUS1.PDF") == "PDX"
    assert up.prefijo_del_archivo("SIN_PREFIJO.pdf") == "SIN"
    assert up.prefijo_del_archivo("factura.pdf") == ""


def test_el_bot_cita_el_dqx_y_dice_como_lo_hallo(tmp_path):
    from openpyxl import load_workbook

    import bot_lote_dispensario as bot

    dqx = _pdf(
        tmp_path,
        "DQX_900006037_HUS568235.pdf",
        ["HISTORIA CLINICA - DESCRIPCION QUIRURGICA", "HISTORIA CLINICA - 772905 813104"],
    )
    texto, tipo = gm.redactar(
        "HUS0000568235", "SO5801", "772905", "OSTEOTOMIA", 9000, "NO SE ANEXA SOPORTE"
    )
    assert tipo == "SOPORTE"
    ruta = _excel_del_lote(tmp_path, [("HUS0000568235", 1, "SO5801", texto, tipo)])
    lineas = [dict(factura="HUS0000568235", num=1, code="SO5801", cups="772905", tipo=tipo)]
    assert bot.poner_pruebas_en_excel(ruta, lineas, {"568235": [dqx]}) == (1, 0)
    wb = load_workbook(ruta)
    escrito = next(wb["Respuestas Glosa"].iter_rows(min_row=2, values_only=True))[7]
    assert (
        "LA DESCRIPCIÓN QUIRÚRGICA OBRA EN EL ARCHIVO DQX_900006037_HUS568235.PDF, PÁGINA 2"
        in escrito
    )
    citado = next(
        r
        for r in wb["SOPORTES CITADOS"].iter_rows(min_row=2, values_only=True)
        if r[3] == "LA DESCRIPCIÓN QUIRÚRGICA"
    )
    assert citado[4:] == (
        "DQX_900006037_HUS568235.pdf",
        2,
        "Archivo DQX de la Res. 2284/2023 y la página nombra el CUPS",
    )


def test_como_se_hallo_lo_dice_en_claro():
    assert up.como_se_hallo({"termino": "HOJA DE GASTO"}) == "Título «HOJA DE GASTO» en esa página"
    assert up.como_se_hallo({"termino": "DQX", "por_el_archivo": True}) == (
        "Archivo DQX de la Res. 2284/2023 y la página nombra el CUPS"
    )


def test_lo_que_no_se_hallo_queda_para_revisar():
    aviso = up.aviso_de_lo_no_hallado(
        "MISCODIFICACION", {"LA ORDEN MÉDICA": {"archivo": "a.pdf", "pagina": 1}}
    )
    assert aviso == "Revisar: no se halló en los PDF de la factura el reporte de resultado."
    assert up.aviso_de_lo_no_hallado("TARIFA", {}) == ""
    assert "soporte específico" in up.aviso_de_lo_no_hallado("SOPORTE", {})


# ─── El lote no deja pasar un «se anexa» ────────────────────────────────────


def test_el_par_sin_contrato_de_lista_de_precios_sigue_calzando():
    texto, _ = gm.arg_sin_contrato("LISTA_PRECIOS")
    assert "440" not in texto and "acto administrativo preexistente" in texto


# ─── El bot del lote pone lo hallado en el Excel y marca lo que falta ───────


def _excel_del_lote(tmp_path: Path, filas: list[tuple]) -> Path:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Respuestas Glosa"
    ws.append(
        [
            "Factura",
            "# Objeción",
            "Cód.",
            "Servicio",
            "Valor Objetado",
            "Valor Aceptado",
            "Cod Respuesta",
            "Detalle Respuesta",
        ]
    )
    ct = wb.create_sheet("CONTROL")
    ct.append(["Factura", "# Objeción", "Cód.", "Valor Objetado", "Plantilla", "Hoja", "Aviso"])
    for fac, num, code, texto, tipo in filas:
        ws.append([fac, num, code, "x", 1000, 0, "RE9901", texto])
        ct.append([fac, num, code, 1000, tipo, "Respuestas Glosa", ""])
    ruta = tmp_path / "respuestas.xlsx"
    wb.save(ruta)
    return ruta


def test_el_bot_nombra_lo_hallado_y_deja_para_revisar_lo_que_falta(tmp_path):
    from openpyxl import load_workbook

    import bot_lote_dispensario as bot

    hev = _pdf(
        tmp_path,
        "HEV_900006037_HUS552002.pdf",
        ["NOTA DE INGRESO", "ORDEN MEDICA 903841 GLUCOSA", "EVOLUCION"],
    )
    t1, tipo1 = gm.redactar(
        "HUS0000552002", "FA1905", "903841", "GLUCOSA", 9000, "MALA CLASIFICACION CUPS"
    )
    t2, tipo2 = gm.redactar(
        "HUS0000552003", "SO0101", "903841", "GLUCOSA", 9000, "NO SE ANEXA SOPORTE"
    )
    assert (tipo1, tipo2) == ("MISCODIFICACION", "SOPORTE")
    ruta = _excel_del_lote(
        tmp_path,
        [("HUS0000552002", 1, "FA1905", t1, tipo1), ("HUS0000552003", 1, "SO0101", t2, tipo2)],
    )
    lineas = [
        dict(factura="HUS0000552002", num=1, code="FA1905", cups="903841", tipo=tipo1),
        dict(factura="HUS0000552003", num=1, code="SO0101", cups="903841", tipo=tipo2),
    ]
    citados, por_revisar = bot.poner_pruebas_en_excel(ruta, lineas, {"552002": [hev]})
    assert (citados, por_revisar) == (1, 2)

    wb = load_workbook(ruta)
    textos = [r[7] for r in wb["Respuestas Glosa"].iter_rows(min_row=2, values_only=True)]
    assert "LA ORDEN MÉDICA OBRA EN EL ARCHIVO HEV_900006037_HUS552002.PDF, PÁGINA 2" in textos[0]
    assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL REPORTE DE RESULTADO." in textos[0]
    assert textos[1] == t2  # sin PDF de esa factura: queda la frase de MG-02
    avisos = [r[6] for r in wb["CONTROL"].iter_rows(min_row=2, values_only=True)]
    assert avisos[0] == "Revisar: no se halló en los PDF de la factura el reporte de resultado."
    assert "soporte específico" in avisos[1]
    hoja = [r for r in wb["SOPORTES CITADOS"].iter_rows(min_row=2, values_only=True)]
    assert (
        "HUS0000552002",
        1,
        "MISCODIFICACION",
        "LA ORDEN MÉDICA",
        "HEV_900006037_HUS552002.pdf",
        2,
    ) == hoja[0][:6]
    assert any(r[4] is None and r[0] == "HUS0000552003" for r in hoja)


def test_el_bot_no_toca_lo_que_no_invoca_soportes(tmp_path):
    import bot_lote_dispensario as bot

    t, tipo = gm.redactar("HUS1", "TA0801", "890201", "CONSULTA", 9000, "MAYOR VALOR")
    ruta = _excel_del_lote(tmp_path, [("HUS1", 1, "TA0801", t, tipo)])
    assert bot.poner_pruebas_en_excel(
        ruta, [dict(factura="HUS1", num=1, code="TA0801", cups="890201", tipo=tipo)], {}
    ) == (0, 0)


# ─── Una ruta que no existe se dice en claro, antes de crear nada ───────────


@pytest.mark.parametrize("nombre", ["<ruta del export>", "no_existe.xlsx", "lote.xls"])
def test_el_bot_avisa_si_el_export_no_existe_o_no_es_xlsx(tmp_path, monkeypatch, capsys, nombre):
    """27-10-2026, en el PC: con `--excel "<ruta del export>"` el bot creó la
    carpeta del paquete y gen_lote.py reventó con «openpyxl does not support
    file format». Ahora para antes, sin crear la carpeta, y dice qué pasó."""
    import bot_lote_dispensario as bot

    ruta = tmp_path / nombre
    if nombre.endswith(".xls"):
        ruta.write_bytes(b"viejo")
    argv = [
        "bot",
        "--excel",
        str(ruta),
        "--gi",
        "GI-PRUEBA",
        "--base",
        str(tmp_path),
        "--sin-cargue",
    ]
    monkeypatch.setattr(sys, "argv", argv)
    assert bot.main() == 1
    salida = capsys.readouterr().out
    assert "export" in salida.lower() and str(ruta) in salida
    assert not (tmp_path / "GI-PRUEBA").exists()
