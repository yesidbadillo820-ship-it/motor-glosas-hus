"""Pruebas del motor tools/auditar_devoluciones_eps.py (bot AUDITAR_DEV_EPS.cmd).

Audita devoluciones de Nueva EPS cruzando la factura del DGH (soportes), el
RIPS (JSON) y los soportes de autorización (PDF). El caso de prueba (un bebé del
programa Madre Canguro con documento provisional en el JSON) debe reproducir la
observación del ejemplo de la guía.

P-39 (Yesid, 09-12-2026, G-73: «Cambie ya por inventados los datos del caso en la
prueba. El historial no se reescribe»): el nombre, los documentos, el teléfono, la
autorización y la factura son inventados. Lo que se prueba es la forma del caso.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_RAIZ = Path(__file__).resolve().parents[2]
_MOTOR = _RAIZ / "tools" / "auditar_devoluciones_eps.py"

# RIPS de prueba (recién nacido, documento provisional en el JSON). Datos inventados (P-39).
_RIPS_JSON = (
    '{"numDocumentoIdObligado":"900006037","numFactura":"HUS999392",'
    '"usuarios":[{"tipoDocumentoIdentificacion":"RC","numDocumentoIdentificacion":"99000011122233",'
    '"servicios":{"procedimientos":[{"numAutorizacion":"900111222","codProcedimiento":"890315",'
    '"codServicio":371,"vrServicio":3397900,"codDiagnosticoPrincipal":"P073"}]}}]}'
)

# Fragmentos de texto tal como salen de los soportes OPF/PDE (con ruido OCR).
_TEXTO_SOPORTE = """MINISTERIO DE SALUD SOLICITUD DE AUTORIZACION
Hospital Universitario de Santander NIT 900006037-4 CODIGO: 680010079201
ENTIDAD A LA QUE SE SOLICITA (PAGADOR ): NUEVA EPS SUBSIDIADO
LUCIA FERNANDA PEREZ TORRES tz
NUMERO DE IDENTIFICACION
1099000123 t---''
N Autorizacion: (POS) 5251-900111222
Afiliado: RC 1099000123 TORRES LUCIA FERNANDA P.
Factura N: HUS999392  Valor 3.397.900
Nombre del usuario: LUCIA FERNANDA PEREZ TORRES
LIQUIDADOR NOMBRE DE PRUEBA
PAQUETE MENSUAL PROGRAMA MADRE CANGURO ETAPA II
Telefono Afiliado: 3000000001
"""


def _cargar():
    spec = importlib.util.spec_from_file_location("auditar_devoluciones_eps", _MOTOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pdf(ruta: Path, texto: str) -> None:
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((40, 60), texto, fontsize=9)
    doc.save(str(ruta))
    doc.close()


def _excel_dev(ruta: Path, facturas: list[tuple]) -> None:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(
        ["FACTURA DGH"] + [""] * 9 + ["RIPS - JSON", "", "", "SOPORTES AUTORIZACION", "", "", ""]
    )
    ws.append(
        [
            "FACTURA",
            "FAC",
            "VALOR FACTURA",
            "FECHA FACTURA",
            "FECHA RADICACION",
            "ENVIO",
            "TIPO",
            "NUMERO DE DOCUMENTO",
            "NOMBRE DEL PACIENTE",
            "SERVICIO",
            "TIPO",
            "NUMERO DE DOCUMENTO",
            "Nº AUTORIZACION",
            "Nº AUTORIZACION",
            "TIPO",
            "NUMERO DE DOCUMENTO",
            "OBSERVACION",
        ]
    )
    for fac, fecha, valor, envio in facturas:
        ws.append([f"HUS0000{fac[3:]}", fac, valor, fecha, "2026-07-09", envio] + [""] * 11)
    wb.save(ruta)


# --------------------------- extractores de texto -------------------------


def test_extraer_documento_ignora_institucionales():
    mod = _cargar()
    assert mod.extraer_documento(_TEXTO_SOPORTE) == ("RC", "1099000123")
    # el NIT y el codigo de prestador no son el documento del paciente
    assert mod.extraer_documento("NIT 900006037 CODIGO 680010079201")[1] == ""


def test_extraer_autorizaciones_todas_ultimos_9_digitos():
    mod = _cargar()
    # el PDE real trae varias, con prefijo (POS) 5251-/P071-: solo los ultimos 9
    texto = (
        "N° Autorización: (POS) 5251-313608762\n"
        "N° Autorización: (POS) 5251-313608676\n"
        "N° Autorización: (POS) P071-314624922\n"
    )
    assert mod.extraer_autorizaciones(texto) == ["313608762", "313608676", "314624922"]
    # ultimos 9 aunque el prefijo tenga letras (P071 -> 071...)
    assert mod._ultimos9("P071-314624922") == "314624922"
    assert mod._ultimos9("5251-900111222") == "900111222"


def test_extraer_autorizaciones_del_soporte_simple():
    mod = _cargar()
    assert mod.extraer_autorizaciones(_TEXTO_SOPORTE) == ["900111222"]
    # etiqueta en mayusculas y salto de linea
    assert mod.extraer_autorizaciones("NUMERO DE AUTORIZACION\n5251-900111222") == ["900111222"]


def test_json_autorizacion_null_se_reporta_tal_cual(tmp_path):
    mod = _cargar()
    j = tmp_path / "Rips_x.json"
    j.write_text(
        '{"numFactura":"HUS1","usuarios":[{"tipoDocumentoIdentificacion":"CC",'
        '"numDocumentoIdentificacion":"63508124","servicios":{'
        '"consultas":[{"numAutorizacion":null,"codConsulta":"890201"}],'
        '"procedimientos":[{"numAutorizacion":"313608762"}]}}]}',
        encoding="utf-8",
    )
    rips = mod.leer_rips(j)
    auts = mod.autorizaciones_del_json(rips)
    assert "null" in auts and "313608762" in auts


def test_extraer_nombre_no_cruza_lineas():
    mod = _cargar()
    assert mod.extraer_nombre(_TEXTO_SOPORTE) == "LUCIA FERNANDA PEREZ TORRES"


def test_extraer_servicio():
    mod = _cargar()
    assert "MADRE CANGURO" in mod.extraer_servicio(_TEXTO_SOPORTE)


def test_extraer_documento_no_toma_de_preposicion_ni_valores():
    mod = _cargar()
    # 'DE' preposición + un valor en pesos no es un documento
    assert mod.extraer_documento("Valor total DE 1500000 pesos. Paciente: CC 79345612") == (
        "CC",
        "79345612",
    )
    # una fecha con 'DE' tampoco
    assert (
        mod.extraer_documento("VIGENCIA DE 20230101 AL 20230131. Afiliado RC 1098070312345")[1]
        == "1098070312345"
    )


def test_extraer_documento_prefiere_paciente_sobre_medico():
    mod = _cargar()
    texto = "Medico tratante CC 79111222\nPaciente: CC 52098765"
    assert mod.extraer_documento(texto) == ("CC", "52098765")


def test_extraer_documento_ignora_telefono():
    mod = _cargar()
    texto = "TELEFONO 3001234567\nAfiliado RC 1032456789"
    assert mod.extraer_documento(texto)[1] == "1032456789"


def test_leer_rips_estructura(tmp_path):
    mod = _cargar()
    j = tmp_path / "Rips_HUS999392.json"
    j.write_text(_RIPS_JSON, encoding="utf-8")
    rips = mod.leer_rips(j)
    assert rips["factura"] == "HUS999392"
    assert rips["usuarios"][0]["doc"] == "99000011122233"
    assert rips["usuarios"][0]["servicios"][0]["autoriz"] == "900111222"
    assert mod.autorizaciones_del_json(rips) == ["900111222"]


# --------------------------- observación ----------------------------------


def test_observacion_recien_nacido_reproduce_el_ejemplo():
    mod = _cargar()
    sop = {"doc": "1099000123", "autorizaciones": ["900111222"]}
    obs = mod.observacion("99000011122233", ["900111222"], sop)
    assert obs == "OK - DIFERENCIA DEL NUMERO DE DOCUMENTO DGH VS JSON"


def test_observacion_todo_coincide_es_ok():
    mod = _cargar()
    sop = {"doc": "1099000123", "autorizaciones": ["900111222"]}
    obs = mod.observacion("1099000123", ["900111222"], sop)
    assert obs == "OK"


def test_observacion_autorizacion_diferente():
    mod = _cargar()
    sop = {"doc": "111", "autorizaciones": ["999999999"]}
    obs = mod.observacion("111", ["900111222"], sop)
    assert "AUTORIZACION DIFERENTE" in obs


def test_observacion_varias_autorizaciones_coinciden_como_conjunto():
    mod = _cargar()
    # JSON y soporte traen el mismo conjunto de autorizaciones (en otro orden)
    sop = {"doc": "111", "autorizaciones": ["313608676", "313608762"]}
    obs = mod.observacion("111", ["313608762", "313608676"], sop)
    assert obs == "OK"


def test_observacion_avisa_json_null():
    mod = _cargar()
    sop = {"doc": "111", "autorizaciones": ["313608762"]}
    obs = mod.observacion("111", ["null", "313608762"], sop)
    assert obs.startswith("OK") and "NULL" in obs.upper()


def test_observacion_no_dice_ok_si_soporte_sin_documento():
    mod = _cargar()
    # autorización coincide pero el OCR no sacó documento: no debe quedar "OK" a secas
    sop = {"doc": "", "autorizaciones": ["900111222"]}
    obs = mod.observacion("1122334455", ["900111222"], sop)
    assert obs == "OK - SIN DOCUMENTO EN EL SOPORTE (no verificado)"


def test_observacion_sin_autorizacion_en_ambos():
    mod = _cargar()
    sop = {"doc": "1122334455", "autorizaciones": []}
    obs = mod.observacion("1122334455", [], sop)
    assert obs == "SIN AUTORIZACION EN JSON NI SOPORTE"


# --------------------------- end to end -----------------------------------


def test_procesar_end_to_end(tmp_path):
    pytest.importorskip("fitz")
    mod = _cargar()
    fbase = tmp_path / "facturas"
    sbase = tmp_path / "soportes"
    jdir = fbase / "202606" / "FACTURAS_SALUD" / "HUS999392" / "RIPS"
    jdir.mkdir(parents=True)
    (jdir / "Rips_HUS999392.json").write_text(_RIPS_JSON, encoding="utf-8")
    sdir = sbase / "NUEVA EPS" / "KARIN" / "ENV-230601" / "SOPORTES" / "HUS999392"
    sdir.mkdir(parents=True)
    _pdf(sdir / "OPF_900006037_HUS999392.pdf", _TEXTO_SOPORTE)
    _pdf(sdir / "PDE_900006037_HUS999392.pdf", _TEXTO_SOPORTE)

    excel = tmp_path / "DEV.xlsx"
    _excel_dev(excel, [("HUS999392", "2026-06-30", 3397900, "230601")])
    salida = tmp_path / "DEV_AUDITADO.xlsx"
    assert mod.procesar(excel, fbase, sbase, salida) == 0

    from openpyxl import load_workbook

    wb = load_workbook(salida)
    ws = wb.active
    fila = [c.value for c in ws[3]]  # primera factura
    # bloque RIPS-JSON
    assert fila[10] == "RC" and fila[11] == "99000011122233" and fila[12] == "900111222"
    # bloque soportes
    assert fila[13] == "900111222" and fila[14] == "RC" and fila[15] == "1099000123"
    # bloque DGH
    assert fila[7] == "1099000123"
    assert fila[8] == "LUCIA FERNANDA PEREZ TORRES"
    # observación
    assert "DIFERENCIA DEL NUMERO DE DOCUMENTO DGH VS JSON" in fila[16]
    # hoja DETALLE con el servicio
    ws2 = wb["DETALLE"]
    filas = list(ws2.values)
    assert filas[1][0] == "HUS999392" and filas[1][5] == "900111222"


def test_factura_sin_datos_no_revienta(tmp_path):
    mod = _cargar()
    excel = tmp_path / "DEV.xlsx"
    _excel_dev(excel, [("HUS999999", "2026-06-30", 100, "230999")])
    salida = tmp_path / "OUT.xlsx"
    # bases vacías: no hay JSON ni soportes
    assert mod.procesar(excel, tmp_path / "no_facturas", tmp_path / "no_soportes", salida) == 0
    from openpyxl import load_workbook

    ws = load_workbook(salida).active
    assert "SIN JSON" in str(ws.cell(3, 17).value)


def test_indexar_no_confunde_facturas_por_substring(tmp_path):
    mod = _cargar()
    (tmp_path / "HUS999392").mkdir()
    (tmp_path / "HUS999392" / "Rips_HUS999392.json").write_text(_RIPS_JSON, encoding="utf-8")
    (tmp_path / "HUS9993921").mkdir()
    (tmp_path / "HUS9993921" / "Rips_HUS9993921.json").write_text(_RIPS_JSON, encoding="utf-8")
    idx = mod.indexar_arbol(tmp_path, {mod.normalizar_factura("HUS999392")})
    # solo la 999392 debe indexarse, no la 9993921
    assert idx[mod.normalizar_factura("HUS999392")]["json"] is not None
    assert mod.normalizar_factura("HUS9993921") not in idx


def test_indexar_estructura_plana_real_con_nit_en_el_nombre(tmp_path):
    """Los soportes reales se llaman OPF_<NIT>_<FAC>.pdf en una carpeta ENV-*;
    deben emparejarse pese a que el NIT también es un número en el nombre."""
    mod = _cargar()
    env = tmp_path / "ENV-230601-OK-C-DGH" / "SOPORTES"
    env.mkdir(parents=True)
    (env / "OPF_900006037_HUS999392.pdf").write_bytes(b"%PDF")
    (env / "PDE_900006037_HUS999392.pdf").write_bytes(b"%PDF")
    (env / "Rips_HUS999392.json").write_text(_RIPS_JSON, encoding="utf-8")
    norm = mod.normalizar_factura("HUS999392")
    idx = mod.indexar_arbol(tmp_path, {norm})
    assert len(idx[norm]["opf"]) == 1
    assert len(idx[norm]["pde"]) == 1
    assert idx[norm]["json"] is not None


def test_indexar_no_roba_soportes_de_otra_factura_en_carpeta_mal_rotulada(tmp_path):
    """Una carpeta rotulada HUS999392 con un OPF de HUS777888 NO debe asignar
    ese soporte a 999392 (el nombre del archivo manda)."""
    mod = _cargar()
    carpeta = tmp_path / "HUS999392"
    carpeta.mkdir()
    (carpeta / "OPF_900006037_HUS777888.pdf").write_bytes(b"%PDF")
    norm = mod.normalizar_factura("HUS999392")
    idx = mod.indexar_arbol(tmp_path, {norm})
    assert idx[norm]["opf"] == []  # no se lo roba


def test_indexar_halla_el_rips_en_txt(tmp_path):
    """NE-18 (16-12-2026): la muestra ENV-241772 traía «Rips_HUS….txt» con el JSON
    adentro. Se toma como RIPS; un .txt cualquiera de la factura, no."""
    mod = _cargar()
    rips = tmp_path / "ENV-241772-OK" / "RIPS"
    rips.mkdir(parents=True)
    (rips / "Rips_HUS999392.txt").write_text(_RIPS_JSON, encoding="utf-8")
    (rips / "notas HUS999392.txt").write_text("no es un rips", encoding="utf-8")
    norm = mod.normalizar_factura("HUS999392")
    idx = mod.indexar_arbol(tmp_path, {norm})
    assert [p.name for p in idx[norm]["jsons"]] == ["Rips_HUS999392.txt"]
    assert mod.leer_rips(idx[norm]["json"])["factura"] == "HUS999392"


def test_con_el_rips_en_json_y_en_txt_manda_el_json(tmp_path):
    mod = _cargar()
    rips = tmp_path / "ENV-241772-OK" / "RIPS"
    rips.mkdir(parents=True)
    slot = mod._slot_vacio()
    for nombre in ("Rips_HUS999392.txt", "Rips_HUS999392.json"):  # el .txt primero
        (rips / nombre).write_text(_RIPS_JSON, encoding="utf-8")
        mod._clasificar_archivo(slot, rips / nombre)
    assert slot["json"].suffix == ".json"
    assert mod.elegir_paquete(slot, "241772", "")["json"].suffix == ".json"


def test_recolectar_la_carpeta_de_la_factura_toma_el_rips_en_txt(tmp_path):
    import re

    mod = _cargar()
    carpeta = tmp_path / "HUS999392"
    (carpeta / "RIPS").mkdir(parents=True)
    (carpeta / "RIPS" / "Rips_HUS999392.txt").write_text(_RIPS_JSON, encoding="utf-8")
    slot = mod._slot_vacio()
    mod._recolectar_carpeta(carpeta, re.compile("HUS999392"), slot)
    assert slot["json"] is not None and slot["json"].name == "Rips_HUS999392.txt"


def test_leer_rips_json_no_dict_no_revienta(tmp_path):
    mod = _cargar()
    j = tmp_path / "Rips_x.json"
    j.write_text('[{"numFactura":"HUS1"}]', encoding="utf-8")  # arreglo de nivel superior
    rips = mod.leer_rips(j)
    assert rips["error"]  # se marca, no lanza excepción
    assert rips["usuarios"] == []


def test_leer_rips_ansi_con_enie(tmp_path):
    mod = _cargar()
    j = tmp_path / "Rips_x.json"
    contenido = '{"numFactura":"HUS1","usuarios":[{"tipoDocumentoIdentificacion":"CC","numDocumentoIdentificacion":"123456","servicios":{}}]}'
    # guardar en cp1252 (con un ñ en un comentario simulado no válido -> usar dato con ñ)
    j.write_bytes(contenido.encode("cp1252"))
    rips = mod.leer_rips(j)
    assert rips["usuarios"][0]["doc"] == "123456"


def test_filas_total_no_se_procesan(tmp_path):
    mod = _cargar()
    from openpyxl import load_workbook

    excel = tmp_path / "DEV.xlsx"
    _excel_dev(excel, [("HUS999392", "2026-06-30", 3397900, "230601")])
    # agregar una fila TOTAL al final
    wb = load_workbook(excel)
    ws = wb.active
    ws.append(["", "TOTAL GENERAL", 3397900, "", "", ""] + [""] * 11)
    wb.save(excel)

    salida = tmp_path / "OUT.xlsx"
    assert mod.procesar(excel, tmp_path / "nf", tmp_path / "ns", salida) == 0
    ws = load_workbook(salida).active
    # la fila TOTAL no debe tener observación (no se procesó como factura)
    assert ws.cell(4, 17).value in (None, "")


def test_motor_embebido_en_cmd_identico_al_py():
    cmd_path = _RAIZ / "tools" / "AUDITAR_DEV_EPS.cmd"
    lineas = cmd_path.read_text(encoding="utf-8").splitlines()
    marcador = "#PY" + "START#"
    idx = next(i for i, ln in enumerate(lineas) if marcador in ln)
    embebido = "\n".join(lineas[idx + 1 :]).strip("\n")
    fuente = _MOTOR.read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    assert embebido == fuente, "regenerar AUDITAR_DEV_EPS.cmd: difiere del .py"


def test_soportes_se_hallan_aunque_el_envio_no_coincida(tmp_path):
    """Regresion: antes se podaba por envio y si el envio de la carpeta no era
    el del Excel, no hallaba NINGUN soporte. Ahora debe hallarlos igual."""
    mod = _cargar()
    # el Excel dice envio 230601, pero el soporte esta archivado en ENV-999888
    sd = tmp_path / "NUEVA EPS" / "GESTOR" / "ENV-999888-XX" / "SOPORTES" / "HUS999392"
    sd.mkdir(parents=True)
    (sd / "OPF_900006037_HUS999392.pdf").write_bytes(b"%PDF")
    (sd / "PDE_900006037_HUS999392.pdf").write_bytes(b"%PDF")
    norm = mod.normalizar_factura("HUS999392")
    idx = mod.indexar_arbol(tmp_path, {norm})
    assert len(idx[norm]["opf"]) == 1
    assert len(idx[norm]["pde"]) == 1


def test_excel_incluye_rutas_de_los_archivos(tmp_path):
    pytest.importorskip("fitz")
    mod = _cargar()
    fbase = tmp_path / "facturas"
    sbase = tmp_path / "soportes"
    jd = fbase / "202606" / "FACTURAS_SALUD" / "HUS999392" / "RIPS"
    jd.mkdir(parents=True)
    (jd / "Rips_HUS999392.json").write_text(_RIPS_JSON, encoding="utf-8")
    sd = sbase / "NUEVA EPS" / "ENV-230601" / "SOPORTES" / "HUS999392"
    sd.mkdir(parents=True)
    _pdf(sd / "OPF_900006037_HUS999392.pdf", _TEXTO_SOPORTE)

    excel = tmp_path / "DEV.xlsx"
    _excel_dev(excel, [("HUS999392", "2026-06-30", 3397900, "230601")])
    salida = tmp_path / "OUT.xlsx"
    assert mod.procesar(excel, fbase, sbase, salida) == 0

    from openpyxl import load_workbook

    ws = load_workbook(salida).active
    assert ws.cell(2, 18).value == "VALIDACION SAT (PDE)"
    assert ws.cell(2, 19).value == "RUTA DEL JSON"
    assert ws.cell(2, 20).value == "RUTA DE LOS SOPORTES"
    assert ws.cell(3, 19).value.endswith("Rips_HUS999392.json")
    assert "OPF_900006037_HUS999392.pdf" in ws.cell(3, 20).value


def test_validacion_sat_detecta_proceso_exitoso():
    mod = _cargar()
    texto = (
        "Mi Seguridad Social - Confirmacion de la novedad\n"
        "Proceso exitoso. Su afiliacion al regimen subsidiado se ha reportado "
        "de manera exitosa realizada bajo el numero 074CC13514092080620260856000001\n"
        "https://sat.miseguridadsocial.gov.co/Novedades/Novedad/GuardarNovedad"
    )
    sat = mod.validacion_sat(texto)
    assert sat["es_sat"] and sat["exitoso"]
    assert sat["numero"] == "074CC13514092080620260856000001"
    assert "PROCESO EXITOSO" in mod.texto_validacion_sat(sat)
    # un soporte que NO es de SAT no reporta nada
    assert mod.validacion_sat("Autorizacion Nueva EPS 900111222")["es_sat"] is False
    assert mod.texto_validacion_sat({"es_sat": False}) == ""


def test_validacion_sat_sin_proceso_exitoso():
    mod = _cargar()
    texto = "Mi Seguridad Social. GuardarNovedad. La novedad no pudo procesarse."
    sat = mod.validacion_sat(texto)
    assert sat["es_sat"] and not sat["exitoso"]
    assert "NO se evidencia" in mod.texto_validacion_sat(sat)


# --------------------------------------------------------------------------
#  Formato 2026: bloques SOPORTES FEV / SOPORTES PDE / RIPS - JSON / SAT
#  (06-10-2026). Con este Excel, el formato viejo escribía por posición y
#  habría puesto el RIPS donde va el FEV. Ahora se ubica por títulos.
# --------------------------------------------------------------------------

_FEV = """FACTURA ELECTRONICA DE VENTA {fac}
E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER NIT 900006037-4
Senor(es): NUEVA EPS S.A. NIT 900156264-2
PACIENTE: {nombre}
Identificacion: {tipo} {doc}
Elaboro: MARIA LOPEZ CC 63555111
"""

_PDE = """NUEVA EPS - AUTORIZACION DE SERVICIOS
Afiliado: {tipo} {doc} PACIENTE DE PRUEBA
N Autorizacion: (POS) 5251-{a1}
N Autorizacion: (POS) 5251-{a2}
"""

# La factura del DGH (reporte «FCRPFacturaEntidad») tal como salió en la
# corrida real del 06-10-2026, con los datos del paciente y del personal
# cambiados. Con capa de texto, cada dato va en su renglón, y el tipo de
# documento, en palabras, queda varios renglones más abajo de «Tipo Doc».
_FEV_DGH_TEXTO = """Carrrera 33 # 28 -126  Teléfono 6910030
Página 1/1
NIT 900.006.037-4
Bucaramanga
FACTURA ELECTRONICA DE VENTA {fac}
1 sep. 2026 10:00 a. m.
CLIENTE NUEVA EPS
CODIGO EPS EPS037
NIT 900156264
Dirección Cra 85 K 46 A 66
Teléfono 4193000
Plan C220018
NUEVA  E.P.S. S.A.  - SUBSIDIADO SERVICIOS AMBULATORIOS
Código IPS 680010079201
Paciente {doc}
{nombre}
Tipo Subsidiado
Tipo Doc
Fecha Nac 01/01/1980
Edad 46 Años / 8 Meses / 0 Días
Sexo Femenino
{tipo}
Dirección CL 1 2 34 BARRIO DE PRUEBA
Teléfono 3000000001
Ingreso 400001
Fec Ingreso 1 ago. 2026 08:00 a. m.
Fec Egreso 1 ago. 2026 08:05 a. m.
Usuario ABCD
CÓDIGO
NOMBRE
CANT
VR UNIT
VR PAC
VR ENT
CONSULTA EXTERNA
1
890201AMB
CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL
1,00
$ 40.000,00
VALOR TOTAL ORDEN DE SERVICIO
$ 40.000,00
NOTAS FINALES:
SANDRA MILENA CRUZ VEGA
ELABORO
LIQUIDACION Y CARTERA
FIRMA Y HUELLA PACIENTE
AUDITOR
Nombre reporte : FCRPFacturaEntidad
Usuario Id. :ABCD
"""

# La misma factura escaneada y leída con OCR en inglés («Direccién», «Afios»):
# el paciente queda en un solo renglón, con un «|» entre el número y el nombre.
_FEV_DGH_OCR = """Carrrera 33 # 28 -126 Teléfono 6910030
NIT 900.006.037-4
HOSPITAL
UNIVERSITARIO
DE SANTANDER
FACTURA ELECTRONICA DE VENTA {fac} 2 sep. 2026 03:00 p. m.
CLIENTE NUEVA EPS CODIGO EPS EPS037 NIT 900156264
Direccién Cra 85 K 46 A 66 Teléfono 4193000
Plan C220018 NUEVA E.P.S. S.A. - SUBSIDIADO SERVICIOS AMBULATORIOS Cédigo IPS 680010079201
Paciente {doc} | {nombre} Tipo Subsidiado
Tipo Doc {tipo} Fecha Nac 01/06/1999 Edad 27 Afios / 3 Meses / 0 Dias Sexo Femenino
Direcci6n CALLE 1 2-34 Teléfono 3000000002 Ingreso 400002
Fec Ingreso 2 jul. 2026 09:00 a. m. Fec Egreso 2 jul. 2026 09:10 a. m. Usuario ABCD
CODIGO NOMBRE CANT VR UNIT VR PAC VR ENT
IMAGENOLOGIA
RADIOGRAFIA DE TORAX
871121H (PA O AP Y LATERAL) 1,00 $ 50.000,00 $ 0,00 $ 50.000,00
VALOR TOTAL ORDEN DE SERVICIO $ 50.000,00
NOTAS FINALES:
PEDRO PABLO RUIZ LEON
ELABORO LIQUIDACION Y CARTERA FIRMA Y HUELLA PACIENTE AUDITOR
Nombre reporte ; FCRPFacturaEntidad Usuario Id. :ABCD
"""

# El PDE escaneado y leído con OCR en inglés, como el de la corrida real: la
# «ó» de «Autorización» sale «é» o «6». Trae dos números que NO son la
# autorización: el de POSTVENTA y el de la cuenta médica.
_PDE_OCR = """Pagina 1 de 4
| | Autorizacién Servicios ,
.Solicitada el: 01/06/2026 08:00 N° Solicitud: © NO REPORTADO
Autorizada el: 15/06/2026 08:00 N° Autorizacién: (POS) 0746-{a1}
Impresa el: 20/06/2026 08:00 Cédigo Eps: EPS037
Afiliado: {tipo} {doc} APELLIDOS NOMBRES DE PRUEBA
Edad:27 Fecha Nacimiento: 01/06/1999 Tipo Afiliado: Cotizante
Teléfono Afiliado: (7)-3000000003 Celular Afiliado: 3000000003
Remitido a: SUBSIDIADO-E.S,E, HOSPITAL UNIVERSITARIO DE SANTANDER
Nit: 9000060374 Céddigo: 680010079201
Cédigo }} Cantidad Descripcién Servicio
871121 1 RADIOGRAFIA DE TORAX (PA O AP Y LATERAL)
POSTVENTA CNP -
394000555
Firma Afiliado o Acudiente Autorizador: NOMBRE DE PRUEBA
Valido por 180 dias a partir de la fecha de Autorizaci6n.
Referencia - Cuenta Médica: 0746-394000777
"""

_SAT = """Mi Seguridad Social - Confirmacion de la novedad
Proceso exitoso. Su afiliacion al regimen subsidiado se ha reportado de manera
exitosa realizada bajo el numero 074CC13514092080620260856000001
https://sat.miseguridadsocial.gov.co/Novedades/Novedad/GuardarNovedad
"""


def _excel_2026(ruta: Path, facturas: list[tuple]) -> None:
    """El Excel de devoluciones de NUEVA EPS tal como llegó el 06-10-2026."""
    from datetime import datetime

    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Hoja1"
    ws["B1"] = "FACTURA DGH"
    ws["K1"] = "SOPORTES FEV (FACTURA)"
    ws["N1"] = "SOPORTES PDE (AUTORIZACION)"
    ws["Q1"] = "RIPS - JSON"
    for rango in ("B1:J1", "K1:M1", "N1:P1", "Q1:S1"):
        ws.merge_cells(rango)
    ws.append(
        ["DEV", "FACTURA", "VALOR FACTURA", "FECHA FACTURA", "FECHA RADICACION", "ENVIO"]
        + ["TIPO", "NUMERO DE DOCUMENTO", "NOMBRE DEL PACIENTE", "SERVICIO"]
        + ["TIPO", "NUMERO DE DOCUMENTO", "NOMBRE DEL PACIENTE"]
        + ["TIPO", "NUMERO DE DOCUMENTO", "Nº AUTORIZACION"]
        + ["TIPO", "NUMERO DE DOCUMENTO", "Nº AUTORIZACION", "AFILIACION POR SAT"]
    )
    for fac, envio in facturas:
        ws.append(
            [datetime(2026, 10, 5), fac, 383600, datetime(2026, 9, 15), datetime(2026, 10, 1)]
            + [int(envio)]
        )
    wb.save(ruta)


def _rips_2026(ruta: Path, fac: str, usuarios: list[tuple]) -> None:
    import json

    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(
        json.dumps(
            {
                "numFactura": fac,
                "usuarios": [
                    {
                        "tipoDocumentoIdentificacion": tipo,
                        "numDocumentoIdentificacion": doc,
                        "servicios": {
                            "procedimientos": [
                                {"numAutorizacion": a, "codProcedimiento": "890315"} for a in auts
                            ]
                        },
                    }
                    for tipo, doc, auts in usuarios
                ],
            }
        ),
        encoding="utf-8",
    )


def _pdf_en(ruta: Path, texto: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    _pdf(ruta, texto)


@pytest.fixture
def radicacion_2026(tmp_path):
    """La carpeta de radicación con la forma real: mes con ordinal, día,
    ESCANEO, EPS y la carpeta del envío con FEV_, PDE_ y Rips_."""
    pytest.importorskip("fitz")
    base = tmp_path / "radicacion_2026"
    octubre = base / "10. OCTUBRE 2026 - SOPORTES RADICACION" / "1. 01 FACTURACION"
    octubre = octubre / "ESCANEO" / "NUEVA EPS"
    septiembre = base / "9.SEPTIEMBRE - SOPORTES RADICACION" / "1. 15 FACTURACION"
    septiembre = septiembre / "ESCANEO" / "NUEVA EPS"
    # 1) todo cuadra y la afiliación se hizo en SAT
    env = octubre / "ENV-235413-OK"
    _pdf_en(
        env / "FEV_900006037_HUS0000563712.pdf",
        _FEV_DGH_TEXTO.format(
            fac="HUS563712",
            nombre="JUAN CARLOS PEREZ GOMEZ",
            tipo="CédulaCiudadanía",
            doc="1098765432",
        ),
    )
    _pdf_en(
        env / "PDE_900006037_HUS0000563712.pdf",
        _PDE.format(tipo="CC", doc="1098765432", a1="313608762", a2="314624922") + _SAT,
    )
    _rips_2026(
        env / "Rips_HUS0000563712.json",
        "HUS0000563712",
        [("CC", "1098765432", ["313608762", "314624922"])],
    )
    # ... y un paquete viejo de la misma factura en septiembre, que no se usa
    _pdf_en(
        septiembre / "ENV-111111" / "FEV_900006037_HUS0000563712.pdf",
        _FEV.format(
            fac="HUS0000563712", nombre="NOMBRE VIEJO EQUIVOCADO", tipo="TI", doc="99999999"
        ),
    )
    # 2) recién nacido: el JSON trae el RC provisional y una autorización en null
    env = octubre / "ENV-235414"
    _pdf_en(
        env / "FEV_900006037_HUS0000562784.pdf",
        _FEV_DGH_OCR.format(
            fac="HUS562784",
            nombre="LUCIA FERNANDA PEREZ TORRES",
            tipo="RegistroCivil",
            doc="1099000123",
        ),
    )
    _pdf_en(
        env / "PDE_900006037_HUS0000562784.pdf",
        _PDE_OCR.format(tipo="RC", doc="1099000123", a1="900111222"),
    )
    _rips_2026(
        env / "Rips_HUS0000562784.json",
        "HUS0000562784",
        [("RC", "99000011122233", ["900111222", None])],
    )
    # 3) solo está en septiembre, en otro envío, y sin PDE (y su FEV, de otra
    #    forma: el documento con su tipo, «CC 63111222»)
    env = septiembre / "ENV-230001"
    _pdf_en(
        env / "FEV_900006037_HUS0000562507.pdf",
        _FEV.format(fac="HUS0000562507", nombre="MARIA SALUD DIAZ PENA", tipo="CC", doc="63111222"),
    )
    _rips_2026(
        env / "Rips_HUS0000562507.json", "HUS0000562507", [("CC", "63111222", ["320000001"])]
    )
    (base / "contratos").mkdir()
    (base / "Calcular F_Vencimiento 22 dias.xlsx").write_bytes(b"no es carpeta")
    return base


_FACTURAS_2026 = [
    ("HUS0000563712", "235413"),
    ("HUS0000562784", "235414"),
    ("HUS0000562507", "235394"),
    ("HUS0000565309", "236133"),  # no está en la radicación
]


def _correr_2026(tmp_path, base, limite=None):
    mod = _cargar()
    excel = tmp_path / "NUEVA_EPS_DEV.xlsx"
    _excel_2026(excel, _FACTURAS_2026)
    salida = tmp_path / "NUEVA_EPS_DEV_AUDITADO.xlsx"
    assert mod.procesar(excel, tmp_path / "no_se_usa", base, salida, limite=limite) == 0
    from openpyxl import load_workbook

    return excel, load_workbook(salida)


def _fila(ws, n: int) -> dict:
    from openpyxl.utils import get_column_letter

    return {get_column_letter(c): ws.cell(n, c).value for c in range(1, 21)}


class TestFormato2026:
    def test_ubica_cada_columna_por_su_titulo(self, tmp_path):
        mod = _cargar()
        excel = tmp_path / "DEV.xlsx"
        _excel_2026(excel, _FACTURAS_2026)
        from openpyxl import load_workbook

        ws = load_workbook(excel).active
        assert mod._detectar_cabecera(ws) is None  # no es el formato viejo
        f = mod.detectar_formato_2026(ws)
        assert f["fila_cab"] == 2
        letras = {
            "factura": 2, "envio": 6, "fecha_rad": 5,
            "fev_tipo": 11, "fev_doc": 12, "fev_nombre": 13,
            "pde_tipo": 14, "pde_doc": 15, "pde_aut": 16,
            "js_tipo": 17, "js_doc": 18, "js_aut": 19, "sat": 20,
        }  # fmt: skip
        for clave, columna in letras.items():
            assert f["col"][clave] == columna, clave

    def test_todo_cuadra_y_la_afiliacion_por_sat(self, tmp_path, radicacion_2026):
        _excel, wb = _correr_2026(tmp_path, radicacion_2026)
        f = _fila(wb["Hoja1"], 3)
        assert (f["K"], f["L"], f["M"]) == ("CC", "1098765432", "JUAN CARLOS PEREZ GOMEZ")
        assert (f["N"], f["O"], f["P"]) == ("CC", "1098765432", "313608762||314624922")
        assert (f["Q"], f["R"], f["S"]) == ("CC", "1098765432", "313608762||314624922")
        assert f["T"].startswith("SAT: PROCESO EXITOSO") and "074CC135140920806" in f["T"]

    def test_del_fev_no_toma_a_la_eps_ni_a_quien_la_elaboro(self, tmp_path, radicacion_2026):
        _excel, wb = _correr_2026(tmp_path, radicacion_2026)
        f = _fila(wb["Hoja1"], 3)  # factura del DGH
        assert f["L"] == "1098765432" and "EPS" not in f["M"]
        f = _fila(wb["Hoja1"], 5)  # la otra forma de factura
        assert f["L"] == "63111222"  # y no el «CC 63555111» de quien la elaboró

    def test_usa_el_envio_de_octubre_y_no_el_paquete_viejo(self, tmp_path, radicacion_2026):
        _excel, wb = _correr_2026(tmp_path, radicacion_2026)
        f = _fila(wb["Hoja1"], 3)
        assert f["M"] != "NOMBRE VIEJO EQUIVOCADO" and f["K"] == "CC"
        fuente = list(wb["FUENTES"].values)[1]
        assert fuente[2].endswith("ENV-235413-OK")

    def test_el_recien_nacido_sale_en_rojo_y_el_null_en_amarillo(self, tmp_path, radicacion_2026):
        _excel, wb = _correr_2026(tmp_path, radicacion_2026)
        ws = wb["Hoja1"]
        f = _fila(ws, 4)
        assert (f["K"], f["L"]) == ("RC", "1099000123")  # FEV escaneado, con OCR
        assert f["M"] == "LUCIA FERNANDA PEREZ TORRES"
        assert f["P"] == "900111222"  # del PDE escaneado: «N° Autorizacién»
        assert f["R"] == "99000011122233"
        assert f["S"] == "900111222||null"
        assert ws["L4"].fill.fgColor.rgb.endswith("F8CBAD")
        assert ws["R4"].fill.fgColor.rgb.endswith("F8CBAD")
        assert ws["S4"].fill.fgColor.rgb.endswith("FFF2CC")
        notas = list(wb["FUENTES"].values)[2][6]
        assert "documento del FEV distinto al del JSON" in notas
        assert "null" in notas

    def test_lo_que_falta_se_dice_en_fuentes(self, tmp_path, radicacion_2026):
        _excel, wb = _correr_2026(tmp_path, radicacion_2026)
        f = _fila(wb["Hoja1"], 5)
        assert f["L"] == "63111222" and f["M"] == "MARIA SALUD DIAZ PENA"
        assert f["N"] is None and f["P"] is None  # sin PDE: vacío, no inventado
        filas = list(wb["FUENTES"].values)
        assert "no está en un ENV-235394" in filas[3][6] and "sin PDE" in filas[3][6]
        assert filas[4][6] == "no se halló en la carpeta de radicación"
        assert all(_fila(wb["Hoja1"], 6)[c] is None for c in "KLMNOPQRST")

    def test_no_toca_el_bloque_dgh_ni_el_original(self, tmp_path, radicacion_2026):
        excel, wb = _correr_2026(tmp_path, radicacion_2026)
        ws = wb["Hoja1"]
        assert all(ws.cell(r, c).value is None for r in range(3, 7) for c in range(7, 11))
        assert {str(r) for r in ws.merged_cells.ranges} == {"B1:J1", "K1:M1", "N1:P1", "Q1:S1"}
        from openpyxl import load_workbook

        original = load_workbook(excel).active
        assert all(original.cell(r, c).value is None for r in range(3, 7) for c in range(11, 21))
        assert {"FUENTES", "DETALLE", "LEEME"} <= set(wb.sheetnames)

    def test_la_prueba_con_pocas_facturas(self, tmp_path, radicacion_2026):
        _excel, wb = _correr_2026(tmp_path, radicacion_2026, limite=1)
        ws = wb["Hoja1"]
        assert _fila(ws, 3)["L"] == "1098765432"
        assert _fila(ws, 4)["L"] is None  # la segunda no se leyó
        assert len(list(wb["FUENTES"].values)) == 2

    def test_lo_ya_leido_no_se_vuelve_a_leer(self, tmp_path, radicacion_2026, monkeypatch):
        mod = _cargar()
        excel = tmp_path / "NUEVA_EPS_DEV.xlsx"
        _excel_2026(excel, _FACTURAS_2026)
        salida = tmp_path / "OUT.xlsx"
        assert mod.procesar(excel, tmp_path, radicacion_2026, salida) == 0
        assert (tmp_path / "OUT_cache_lectura.json").is_file()
        leidos = []
        original = mod._texto_pdf
        monkeypatch.setattr(
            mod, "_texto_pdf", lambda *a, **k: leidos.append(a) or original(*a, **k)
        )
        assert mod.procesar(excel, tmp_path, radicacion_2026, salida) == 0
        assert leidos == []


class TestElPacienteDeLaFactura:
    def test_todos_los_documentos_del_paciente_sin_los_ajenos(self):
        mod = _cargar()
        texto = (
            "Senor(es): NUEVA EPS S.A. NIT 900156264-2\n"
            "PACIENTE: BEBE PEREZ TORRES Identificacion: RC 1099000123\n"
            "Certificado nacido vivo: CN 99000011122233\n"
            "Medico tratante CC 79111222\nElaboro: MARIA LOPEZ CC 63555111"
        )
        assert mod.extraer_documentos_fev(texto) == [
            ("RC", "1099000123"),
            ("CN", "99000011122233"),
        ]

    def test_el_nombre_no_es_la_eps_ni_el_hospital(self):
        mod = _cargar()
        texto = (
            "Senor(es): NUEVA EPS S.A.\nUSUARIO: E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER\n"
            "PACIENTE: MARIA SALUD DIAZ PENA IDENTIFICACION CC 63111222"
        )
        assert mod.extraer_nombre_fev(texto) == "MARIA SALUD DIAZ PENA"

    def test_sin_paciente_no_se_inventa(self):
        mod = _cargar()
        assert mod.extraer_documentos_fev("FACTURA ELECTRONICA DE VENTA HUS1") == []
        assert mod.extraer_nombre_fev("Usuario: admin") == ""

    # --- La factura del DGH, con la forma que tuvo en la corrida real del
    #     06-10-2026: ahí el lector anterior no sacaba nada (las 1.569 vacías).

    def test_la_factura_del_dgh_con_capa_de_texto(self):
        mod = _cargar()
        texto = _FEV_DGH_TEXTO.format(
            fac="HUS562784", nombre="CARMEN ROSA VILLAMIZAR DURAN", tipo="CédulaCiudadanía",
            doc="63000222",
        )  # fmt: skip
        assert mod.extraer_documentos_fev(texto) == [("CC", "63000222")]
        assert mod.extraer_nombre_fev(texto) == "CARMEN ROSA VILLAMIZAR DURAN"

    def test_la_factura_del_dgh_escaneada_y_leida_con_ocr_en_ingles(self):
        mod = _cargar()
        texto = _FEV_DGH_OCR.format(
            fac="HUS563712", nombre="LUISA FERNANDA ORTIZ PRADA", tipo="CédulaCiudadania",
            doc="1098000111",
        )  # fmt: skip
        assert mod.extraer_documentos_fev(texto) == [("CC", "1098000111")]
        assert mod.extraer_nombre_fev(texto) == "LUISA FERNANDA ORTIZ PRADA"

    @pytest.mark.parametrize(
        "palabra, codigo",
        [
            ("CédulaCiudadanía", "CC"),  # la única vista en una factura real
            ("C6dulaCiudadania", "CC"),  # la tilde, como la lee el OCR en inglés
            ("Cédula Ciudadanía", "CC"),
            ("TarjetaIdentidad", "TI"),
            ("RegistroCivil", "RC"),
            ("CertificadoNacidoVivo", "CN"),
            ("CédulaExtranjería", "CE"),
            ("Pasaporte", "PA"),
            ("PermisoEspecialPermanencia", "PE"),
            ("PermisoProtecciónTemporal", "PT"),
            ("SalvoConducto", "SC"),
            ("MenorSinIdentificación", "MS"),
            ("AdultoSinIdentificación", "AS"),
            # Como venían en las 1.569 facturas reales del 06-10-2026: con guion
            # bajo, y con lo que cambia el OCR en inglés (I→l, d→q, l→i).
            ("Cédula_Ciudadanía", "CC"),
            ("Cédula_Ciudadania", "CC"),
            ("CéqulaCiudadania", "CC"),
            ("Céqdula_Ciudadania", "CC"),
            ("Tarjeta_de_Identidad", "TI"),
            ("Tarjetaldentidad", "TI"),
            ("Certificado_Nacido_Vivo", "CN"),
            ("Certificado_Nacido_vivo", "CN"),
            ("Permiso_proteccion_temporal", "PT"),
            ("Saivoconducto", "SC"),
        ],
    )
    def test_el_tipo_de_documento_escrito_en_palabras(self, palabra, codigo):
        mod = _cargar()
        for plantilla in (_FEV_DGH_TEXTO, _FEV_DGH_OCR):
            texto = plantilla.format(fac="HUS1", nombre="ANA RUIZ DIAZ", tipo=palabra, doc="52012")
            assert mod.extraer_documentos_fev(texto) == [(codigo, "52012")]

    def test_sin_el_tipo_en_palabras_toma_el_del_mismo_numero(self):
        mod = _cargar()
        texto = "Paciente: 52012 ANA RUIZ DIAZ\nIdentificacion CC 52012\nMedico CC 79111222"
        assert mod.extraer_documentos_fev(texto) == [("CC", "52012")]  # y no el del médico

    def test_si_falta_el_nombre_no_toma_el_renglon_de_abajo(self):
        mod = _cargar()
        texto = _FEV_DGH_TEXTO.format(
            fac="HUS1", nombre="", tipo="CédulaCiudadanía", doc="63000222"
        )
        assert mod.extraer_documentos_fev(texto) == [("CC", "63000222")]
        assert mod.extraer_nombre_fev(texto) == ""  # ni «Tipo Subsidiado» ni quien elaboró

    def test_no_toma_al_usuario_del_sistema_ni_el_pie_de_la_factura(self):
        mod = _cargar()
        texto = (
            "FACTURA ELECTRONICA DE VENTA HUS1\nUsuario ABCD\nNOTAS FINALES:\n"
            "FIRMA Y HUELLA PACIENTE AUDITOR LIQUIDACION Y CARTERA\nUsuario Id. :ABCD\n"
        )
        assert mod.extraer_documentos_fev(texto) == []
        assert mod.extraer_nombre_fev(texto) == ""

    def test_la_factura_de_dos_paginas_no_repite_al_paciente(self):
        mod = _cargar()
        pagina = _FEV_DGH_TEXTO.format(
            fac="HUS1", nombre="ANA RUIZ DIAZ", tipo="CédulaCiudadanía", doc="52012"
        )
        assert mod.extraer_documentos_fev(pagina + pagina) == [("CC", "52012")]


class TestLasAutorizacionesDelPdeEscaneado:
    def test_la_o_cambiada_por_el_ocr_no_deja_el_pde_sin_autorizacion(self):
        """Corrida real del 06-10-2026: «N° Autorizacién: (POS) 0746-…» no se
        reconocía y ese PDE salía sin autorización."""
        mod = _cargar()
        texto = _PDE_OCR.format(tipo="CC", doc="1098000111", a1="317000999")
        assert mod.extraer_autorizaciones(texto) == ["317000999"]  # ni POSTVENTA ni la cuenta
        assert mod.extraer_documento(texto) == ("CC", "1098000111")

    @pytest.mark.parametrize(
        "renglon",
        [
            # La otra forma del PDE: 602 salían sin autorización en la corrida
            # real del 06-10-2026. Con lo que el OCR le hace al renglón.
            "No. Autorización: (POS - 11587) P016 - 317000999 Impresa el",
            "No. Autonzacién, (POS-9153) P016-317000999 $",
            "NO REPORTADO & (POS - 10693) P016 - 317000999 EPS",
            "No. Autorizacién: (POS ~ 11587) PO16 - 317000999",
            "No. Autorizacion: (PCS - 8761) P016 317000999",
            "No. Autorización: ¿POS - 11587) P016 • 317000999",
            "No. Aulonzacion: (P05 •• 8612) P016 - 317000999",
            "No. A si6n: {POS - 5903) PO16 - 317000999 Afiliado",
            "NO REPORTADO No. Autorizacidt IPOS - 8973) P016 - 317000999",
        ],
    )
    def test_la_otra_forma_del_pde(self, renglon):
        mod = _cargar()
        assert mod.extraer_autorizaciones(renglon) == ["317000999"]

    def test_el_numero_partido_por_el_ocr(self):
        mod = _cargar()
        renglon = "N° Autorizacion: (POS) 52 51-321 3461 68 Impresa"
        assert mod.extraer_autorizaciones(renglon) == ["321346168"]
        # una fecha partida no es una autorización
        renglon = "No. Autorización: (POS - 11587) P016 - ilegible 12 06 2026"
        assert mod.extraer_autorizaciones(renglon) == []

    def test_no_toma_numeros_que_no_son_autorizacion(self):
        mod = _cargar()
        texto = (
            "Teléfono Afiliado: (7)-3000000003 Celular Afiliado: 3000000003\n"
            "POSTVENTA CNP -\n394000555\n"
            "Referencia - Cuenta Médica: 0746-394000777\n"
            "TIPOS DE SERVICIO 3101 CONSULTA 890201\n"
        )
        assert mod.extraer_autorizaciones(texto) == []

    @pytest.mark.parametrize("escrito", ["Autorizacién", "Autorizaci6n", "AUTORIZACION"])
    def test_cualquier_forma_de_la_o(self, escrito):
        mod = _cargar()
        texto = f"N° {escrito}: (POS) 5251-313608762"
        assert mod.extraer_autorizaciones(texto) == ["313608762"]


class TestVariasFacturasALaVez:
    """06-10-2026, primera corrida real: 1.569 facturas con soportes escaneados
    (casi todo con OCR) daban 2½ horas leyéndolas una por una. Se leen varias a
    la vez; medido con OCR de verdad sobre 24 PDF escaneados: 18,1 s una por
    una y 6,6 s con tres a la vez."""

    def _modulo_importable(self):
        # Los procesos aparte importan el bot por su nombre, como en el PC.
        import importlib
        import sys

        sys.path.insert(0, str(_RAIZ / "tools"))
        return importlib.import_module("auditar_devoluciones_eps")

    def _trabajos(self, tmp_path, mod):
        pytest.importorskip("fitz")
        trabajos = []
        for k in range(3):
            fev = tmp_path / f"FEV_900006037_HUS00005637{k}.pdf"
            _pdf(
                fev,
                _FEV.format(fac="HUS1", nombre="ANA MARIA RUIZ DIAZ", tipo="CC", doc=f"5201{k}"),
            )
            trabajos.append((f"FEV{k}", "FEV", (str(fev),)))
        return trabajos

    def test_en_paralelo_da_lo_mismo_que_una_por_una(self, tmp_path):
        mod = self._modulo_importable()
        trabajos = self._trabajos(tmp_path, mod)
        uno = {llave: texto for llave, texto, _fallas in mod._leer_en_paralelo(trabajos, 1)}
        varios = {llave: texto for llave, texto, _fallas in mod._leer_en_paralelo(trabajos, 2)}
        assert varios == uno
        assert mod.datos_fev(uno["FEV2"], [])["docs"] == [("CC", "52012")]

    def test_si_no_se_puede_en_paralelo_sigue_una_por_una(self, tmp_path, monkeypatch, capsys):
        mod = self._modulo_importable()
        trabajos = self._trabajos(tmp_path, mod)
        import concurrent.futures

        def no_se_puede(*_a, **_k):
            raise OSError("este PC no deja abrir procesos")

        monkeypatch.setattr(concurrent.futures, "ProcessPoolExecutor", no_se_puede)
        leidos = {llave for llave, _texto, _fallas in mod._leer_en_paralelo(trabajos, 3)}
        assert leidos == {"FEV0", "FEV1", "FEV2"}
        assert "sigo una por una" in capsys.readouterr().out

    def test_cuantos_a_la_vez(self, monkeypatch):
        mod = self._modulo_importable()
        monkeypatch.setattr(mod, "_memoria_libre_mb", lambda: None)  # sin saber la memoria
        monkeypatch.setattr(mod.os, "cpu_count", lambda: 16)
        assert mod._cuantos_trabajadores() == 4  # nunca más de 4
        monkeypatch.setattr(mod.os, "cpu_count", lambda: 2)
        assert mod._cuantos_trabajadores() == 1  # deja un núcleo para el PC
        monkeypatch.setattr(mod.os, "cpu_count", lambda: None)
        assert mod._cuantos_trabajadores() == 1

    def test_los_avisos_de_mupdf_no_salen_en_la_ventana(self):
        fitz = pytest.importorskip("fitz")
        mod = self._modulo_importable()
        mod._silenciar_mupdf()
        assert fitz.TOOLS.mupdf_display_errors() is False
        fitz.TOOLS.mupdf_display_errors(True)  # se deja como estaba para lo demás
        fitz.TOOLS.mupdf_display_warnings(True)


class TestElCacheGuardaElTexto:
    """06-10-2026, primera corrida real: el FEV salía vacío y el PDE escaneado
    sin autorización. El caché de entonces guardaba lo que el bot concluía de
    cada PDF, y corregir un lector costaba repetir la hora de OCR. Ahora guarda
    el texto: lo que se saca de él se vuelve a sacar en cada corrida."""

    def _correr(self, tmp_path, base, facturas):
        mod = _cargar()
        excel = tmp_path / "NUEVA_EPS_DEV.xlsx"
        _excel_2026(excel, facturas)
        salida = tmp_path / "OUT.xlsx"
        assert mod.procesar(excel, tmp_path, base, salida, trabajadores=1) == 0
        return mod, excel, salida

    def _contar_lecturas(self, mod, monkeypatch) -> list[str]:
        leidos: list[str] = []
        original = mod._texto_pdf
        monkeypatch.setattr(
            mod, "_texto_pdf", lambda p, *a, **k: leidos.append(p.name) or original(p, *a, **k)
        )
        return leidos

    def test_corregir_un_lector_no_vuelve_a_pasar_el_ocr(
        self, tmp_path, radicacion_2026, monkeypatch
    ):
        mod, excel, salida = self._correr(tmp_path, radicacion_2026, _FACTURAS_2026)
        leidos = self._contar_lecturas(mod, monkeypatch)
        monkeypatch.setattr(mod, "extraer_nombre_fev", lambda texto: "LECTOR CORREGIDO")
        assert mod.procesar(excel, tmp_path, radicacion_2026, salida, trabajadores=1) == 0
        assert leidos == []  # ningún PDF se volvió a leer...
        from openpyxl import load_workbook

        assert load_workbook(salida).active["M3"].value == "LECTOR CORREGIDO"  # ...y se usó

    def test_del_cache_de_antes_se_aprovecha_el_pde_que_trae_autorizaciones(
        self, tmp_path, radicacion_2026, monkeypatch
    ):
        import json

        mod, excel, salida = self._correr(tmp_path, radicacion_2026, _FACTURAS_2026[:2])
        cache = tmp_path / "OUT_cache_lectura.json"
        # el caché como lo dejó la corrida real: conclusiones y no texto, con
        # el FEV vacío; un PDE con sus autorizaciones y el otro sin ninguna
        viejo = {}
        for llave in json.loads(cache.read_text(encoding="utf-8")):
            clase, rutas = llave.split("\n", 1)
            if clase.startswith("TEXTO-FEV"):
                viejo["FEV@2\n" + rutas] = {"docs": [], "nombre": "", "sin_texto": False}
            elif "HUS0000563712" in rutas:
                viejo["PDE\n" + rutas] = {
                    "autorizaciones": ["313608762", "314624922"],
                    "tipo": "CC",
                    "doc": "1098765432",
                    "sin_texto": False,
                    "sat": {"es_sat": True, "exitoso": True, "numero": "074CC1351409208062026"},
                }
            else:
                viejo["PDE\n" + rutas] = {
                    "autorizaciones": [],
                    "tipo": "RC",
                    "doc": "1099000123",
                    "sin_texto": False,
                    "sat": {"es_sat": False, "exitoso": False, "numero": ""},
                }
        cache.write_text(json.dumps(viejo), encoding="utf-8")

        leidos = self._contar_lecturas(mod, monkeypatch)
        assert mod.procesar(excel, tmp_path, radicacion_2026, salida, trabajadores=1) == 0
        assert sorted(leidos) == [
            "FEV_900006037_HUS0000562784.pdf",
            "FEV_900006037_HUS0000563712.pdf",
            "PDE_900006037_HUS0000562784.pdf",  # el que salió sin autorización
        ]
        from openpyxl import load_workbook

        ws = load_workbook(salida).active
        assert ws["P3"].value == "313608762||314624922"  # el PDE de antes, aprovechado
        assert ws["P4"].value == "900111222"  # el que se volvió a leer
        assert ws["L3"].value == "1098765432" and ws["L4"].value == "1099000123"

    def test_un_cache_danado_no_tumba_el_bot(self, tmp_path, radicacion_2026):
        cache = tmp_path / "OUT_cache_lectura.json"
        cache.write_text("[1, 2", encoding="utf-8")  # cortado a la mitad
        self._correr(tmp_path, radicacion_2026, _FACTURAS_2026[:1])
        cache.write_text("[1, 2]", encoding="utf-8")  # JSON, pero no el del caché
        self._correr(tmp_path, radicacion_2026, _FACTURAS_2026[:1])

    def test_si_cambia_el_idioma_del_ocr_se_vuelve_a_leer(
        self, tmp_path, radicacion_2026, monkeypatch
    ):
        mod = _cargar()
        excel = tmp_path / "NUEVA_EPS_DEV.xlsx"
        _excel_2026(excel, _FACTURAS_2026[:1])
        salida = tmp_path / "OUT.xlsx"
        monkeypatch.setattr(mod, "_lang_ocr", lambda: "eng")  # Tesseract sin el español
        assert mod.procesar(excel, tmp_path, radicacion_2026, salida, trabajadores=1) == 0
        leidos = self._contar_lecturas(mod, monkeypatch)
        monkeypatch.setattr(mod, "_lang_ocr", lambda: "spa+eng")  # se instaló el español
        assert mod.procesar(excel, tmp_path, radicacion_2026, salida, trabajadores=1) == 0
        assert sorted(leidos) == [
            "FEV_900006037_HUS0000563712.pdf",
            "PDE_900006037_HUS0000563712.pdf",
        ]


def _radicacion_de_una(tmp_path, fev: str, pde: str, usuarios: list[tuple]) -> Path:
    """Una carpeta de radicación con un solo envío: FEV, PDE y JSON."""
    pytest.importorskip("fitz")
    base = tmp_path / "radicacion_2026"
    env = base / "10. OCTUBRE 2026 - SOPORTES RADICACION" / "1. 01 FACTURACION" / "ESCANEO"
    env = env / "NUEVA EPS" / "ENV-235413"
    _pdf_en(env / "FEV_900006037_HUS563712.pdf", fev)
    _pdf_en(env / "PDE_900006037_HUS563712.pdf", pde)
    _rips_2026(env / "Rips_HUS563712.json", "HUS0000563712", usuarios)
    return base


class TestLoQueNoCuadraOFaltaSeDice:
    def test_el_mismo_numero_con_otro_tipo_de_documento_sale_en_rojo(self, tmp_path):
        """El documento del FEV es el del JSON, pero el FEV dice tarjeta de
        identidad y el JSON cédula: también es motivo de devolución."""
        base = _radicacion_de_una(
            tmp_path,
            _FEV_DGH_TEXTO.format(
                fac="HUS563712", nombre="LAURA SOFIA ORTIZ PRADA", tipo="TarjetaIdentidad",
                doc="1098000111",
            ),
            _PDE.format(tipo="CC", doc="1098000111", a1="317000999", a2="317000999"),
            [("CC", "1098000111", ["317000999"])],
        )  # fmt: skip
        _excel, wb = _correr_2026(tmp_path, base)
        ws = wb["Hoja1"]
        assert (ws["K3"].value, ws["L3"].value, ws["Q3"].value) == ("TI", "1098000111", "CC")
        assert ws["K3"].fill.fgColor.rgb.endswith("F8CBAD")
        assert ws["Q3"].fill.fgColor.rgb.endswith("F8CBAD")
        assert not ws["L3"].fill.fgColor.rgb.endswith("F8CBAD")  # el número sí cuadra
        notas = list(wb["FUENTES"].values)[1][6]
        assert "tipo de documento del FEV distinto al del JSON" in notas
        assert "del PDE" not in notas  # el PDE dice CC, igual que el JSON

    def test_lo_que_no_se_pudo_leer_se_dice_en_fuentes(self, tmp_path, capsys):
        base = _radicacion_de_una(
            tmp_path,
            "FACTURA ELECTRONICA DE VENTA HUS563712\nCLIENTE NUEVA EPS NIT 900156264\n",
            "NUEVA EPS - AUTORIZACION DE SERVICIOS\nAfiliado: CC 1098000111 DE PRUEBA\n",
            [("CC", "1098000111", ["317000999"])],
        )
        _excel, wb = _correr_2026(tmp_path, base)
        notas = list(wb["FUENTES"].values)[1][6]
        assert "en el FEV no se halló el documento del paciente" in notas
        assert "en el PDE no se halló ninguna autorización" in notas
        salida = capsys.readouterr().out
        assert "FEV sin el documento del paciente: 1" in salida
        assert "PDE sin ninguna autorización: 1" in salida

    def test_un_tipo_que_no_se_reconoce_sale_con_interrogacion(self, tmp_path):
        base = _radicacion_de_una(
            tmp_path,
            _FEV_DGH_OCR.format(
                fac="HUS563712", nombre="LAURA SOFIA ORTIZ PRADA",
                tipo="NumeroUnicoIdentificacionPersonal", doc="1098000111",
            ),
            _PDE_OCR.format(tipo="CC", doc="1098000111", a1="317000999"),
            [("CC", "1098000111", ["317000999"])],
        )  # fmt: skip
        _excel, wb = _correr_2026(tmp_path, base)
        ws = wb["Hoja1"]
        assert (ws["K3"].value, ws["L3"].value) == ("?", "1098000111")  # no se inventa
        assert not ws["K3"].fill.fgColor.rgb.endswith("F8CBAD")
        assert "no se reconoció" in list(wb["FUENTES"].values)[1][6]

    def test_avisa_si_el_ocr_lee_en_ingles(self, tmp_path, radicacion_2026, monkeypatch, capsys):
        mod = _cargar()
        monkeypatch.setattr(mod, "_lang_ocr", lambda: "eng")
        excel = tmp_path / "NUEVA_EPS_DEV.xlsx"
        _excel_2026(excel, _FACTURAS_2026[:1])
        assert mod.procesar(excel, tmp_path, radicacion_2026, tmp_path / "OUT.xlsx") == 0
        assert "El OCR lee en inglés" in capsys.readouterr().out


class TestLaMemoriaDelPc:
    """06-10-2026, corrida real: con cuatro lecturas con OCR a la vez, el PC del
    HUS (15,8 GB, 2,9 GB libres) dio «MemoryError». Cada lector usaba unos 470 MB
    en Python y 200 MB en Tesseract. Medido aquí con Tesseract de verdad: una
    hoja carta gasta unos 220 MB; una hoja que el escáner declaró cuatro veces
    más grande, 1,2 GB."""

    def test_cuantos_a_la_vez_segun_la_memoria(self, monkeypatch):
        mod = _cargar()
        monkeypatch.setattr(mod.os, "cpu_count", lambda: 16)  # por núcleos serían 4
        for libre, esperados in ((None, 4), (6000, 4), (2900, 4), (1500, 2), (500, 1), (0, 1)):
            monkeypatch.setattr(mod, "_memoria_libre_mb", lambda libre=libre: libre)
            assert mod._cuantos_trabajadores() == esperados, libre

    def test_la_memoria_libre_se_puede_saber(self):
        libre = _cargar()._memoria_libre_mb()
        assert libre is None or libre > 0

    def _hoja_escaneada(self, ruta: Path, ancho: float, alto: float) -> None:
        import fitz

        origen = fitz.open()
        hoja = origen.new_page(width=612, height=792)
        hoja.insert_text((40, 60), "Paciente 1098000111 | LAURA SOFIA ORTIZ PRADA", fontsize=9)
        imagen = hoja.get_pixmap(dpi=100).tobytes("png")
        doc = fitz.open()
        doc.new_page(width=ancho, height=alto).insert_image(
            fitz.Rect(0, 0, ancho, alto), stream=imagen
        )
        doc.save(str(ruta))

    @pytest.mark.parametrize(
        "ancho, alto, tamano",
        [
            (612, 792, (1700, 2200)),  # carta: a 200 dpi, como siempre
            (612 * 4, 792 * 4, (1932, 2500)),  # la gigante: con tope, no 6800 x 8800
        ],
    )
    def test_la_hoja_se_lee_en_gris_y_con_tope_de_tamano(
        self, tmp_path, monkeypatch, ancho, alto, tamano
    ):
        fitz = pytest.importorskip("fitz")
        pytesseract = pytest.importorskip("pytesseract")
        pytest.importorskip("PIL")
        mod = _cargar()
        self._hoja_escaneada(tmp_path / "escaneo.pdf", ancho, alto)
        vistas = []
        monkeypatch.setattr(mod, "_lang_ocr", lambda: "eng")
        monkeypatch.setattr(
            pytesseract, "image_to_string", lambda img, lang=None: vistas.append(img) or "TEXTO"
        )
        assert mod._ocr_pagina(fitz.open(str(tmp_path / "escaneo.pdf"))[0]) == "TEXTO"
        assert vistas[0].size == tamano and vistas[0].mode == "L"

    def test_si_el_ocr_falla_se_anota_y_no_se_confunde_con_hoja_en_blanco(
        self, tmp_path, monkeypatch
    ):
        pytest.importorskip("fitz")
        pytesseract = pytest.importorskip("pytesseract")
        pytest.importorskip("PIL")
        mod = _cargar()
        self._hoja_escaneada(tmp_path / "escaneo.pdf", 612, 792)
        monkeypatch.setattr(mod, "_lang_ocr", lambda: "eng")

        def sin_memoria(*_a, **_k):
            raise MemoryError

        monkeypatch.setattr(pytesseract, "image_to_string", sin_memoria)
        fallas: list[str] = []
        assert mod._texto_pdf(tmp_path / "escaneo.pdf", fallas=fallas) == ""
        assert fallas == ["escaneo.pdf: falló el OCR de la hoja 1"]
        monkeypatch.setattr(pytesseract, "image_to_string", lambda *a, **k: "   ")  # en blanco
        fallas = []
        mod._texto_pdf(tmp_path / "escaneo.pdf", fallas=fallas)
        assert fallas == []

    def test_lo_que_fallo_no_se_guarda_y_la_proxima_corrida_lo_reintenta(
        self, tmp_path, radicacion_2026, monkeypatch, capsys
    ):
        import json

        mod = _cargar()
        excel = tmp_path / "NUEVA_EPS_DEV.xlsx"
        _excel_2026(excel, _FACTURAS_2026[:1])
        salida = tmp_path / "OUT.xlsx"
        original = mod._texto_fev

        def fev_sin_memoria(pdfs, fallas=None):
            fallas.append("FEV: falló el OCR de la hoja 1")
            return ""

        monkeypatch.setattr(mod, "_texto_fev", fev_sin_memoria)
        assert mod.procesar(excel, tmp_path, radicacion_2026, salida, trabajadores=1) == 0
        from openpyxl import load_workbook

        wb = load_workbook(salida)
        assert wb.active["L3"].value is None
        assert "se vuelve a intentar en la próxima corrida" in list(wb["FUENTES"].values)[1][6]
        assert "Lecturas que fallaron: 1" in capsys.readouterr().out
        cache = json.loads((tmp_path / "OUT_cache_lectura.json").read_text(encoding="utf-8"))
        assert not any(llave.startswith("TEXTO-FEV") for llave in cache)  # no se guardó

        monkeypatch.setattr(mod, "_texto_fev", original)  # al otro día, con memoria
        assert mod.procesar(excel, tmp_path, radicacion_2026, salida, trabajadores=1) == 0
        assert load_workbook(salida).active["L3"].value == "1098765432"

    def test_un_texto_guardado_vacio_se_vuelve_a_leer(self, tmp_path, radicacion_2026, monkeypatch):
        import json

        mod = _cargar()
        excel = tmp_path / "NUEVA_EPS_DEV.xlsx"
        _excel_2026(excel, _FACTURAS_2026[:1])
        salida = tmp_path / "OUT.xlsx"
        assert mod.procesar(excel, tmp_path, radicacion_2026, salida, trabajadores=1) == 0
        ruta_cache = tmp_path / "OUT_cache_lectura.json"
        cache = json.loads(ruta_cache.read_text(encoding="utf-8"))
        # como pudo quedar en la corrida del 06-10: un OCR que falló, guardado vacío
        cache = {k: ("" if k.startswith("TEXTO-FEV") else v) for k, v in cache.items()}
        ruta_cache.write_text(json.dumps(cache), encoding="utf-8")
        leidos = []
        original = mod._texto_pdf
        monkeypatch.setattr(
            mod, "_texto_pdf", lambda p, *a, **k: leidos.append(p.name) or original(p, *a, **k)
        )
        assert mod.procesar(excel, tmp_path, radicacion_2026, salida, trabajadores=1) == 0
        assert leidos == ["FEV_900006037_HUS0000563712.pdf"]  # solo el vacío
        from openpyxl import load_workbook

        assert load_workbook(salida).active["L3"].value == "1098765432"

    def test_un_pdf_que_revienta_no_tumba_la_corrida(self, tmp_path, radicacion_2026, monkeypatch):
        mod = _cargar()
        excel = tmp_path / "NUEVA_EPS_DEV.xlsx"
        _excel_2026(excel, _FACTURAS_2026[:1])
        salida = tmp_path / "OUT.xlsx"
        original = mod._texto_pdf

        def revienta_el_fev(p, *a, **k):
            if p.name.startswith("FEV"):
                raise RuntimeError("PDF dañado")
            return original(p, *a, **k)

        monkeypatch.setattr(mod, "_texto_pdf", revienta_el_fev)
        assert mod.procesar(excel, tmp_path, radicacion_2026, salida, trabajadores=1) == 0
        from openpyxl import load_workbook

        wb = load_workbook(salida)
        assert wb.active["P3"].value == "313608762||314624922"  # lo demás, completo
        assert "la lectura del FEV falló" in list(wb["FUENTES"].values)[1][6]

    def test_el_memory_error_del_ocr_sale_en_una_linea(self, monkeypatch, capsys):
        import threading
        from types import SimpleNamespace

        mod = _cargar()
        otros = []
        monkeypatch.setattr(threading, "__excepthook__", lambda args: otros.append(args))
        mod._aviso_de_hilo(SimpleNamespace(exc_type=MemoryError))
        assert "Al PC le faltó memoria" in capsys.readouterr().out and otros == []
        mod._aviso_de_hilo(SimpleNamespace(exc_type=ValueError))  # los demás, como siempre
        assert len(otros) == 1


class TestLaLecturaFinaDeLosPdeSinAutorizacion:
    """06-10-2026: con el lector corregido quedaron 68 PDE escaneados con la
    palabra «Autorización» pero el número ilegible a 200 dpi. Con `--ocr-fino`
    se vuelven a leer a 300 dpi solo esos, y lo leído se suma."""

    def test_relee_solo_los_pde_sin_autorizacion_y_lo_guarda(self, tmp_path, monkeypatch):
        mod = _cargar()
        base = _radicacion_de_una(
            tmp_path,
            _FEV_DGH_TEXTO.format(
                fac="HUS563712", nombre="LAURA SOFIA ORTIZ PRADA", tipo="Cédula_Ciudadanía",
                doc="1098000111",
            ),
            "NUEVA EPS - AUTORIZACION DE SERVICIOS\nAfiliado: CC 1098000111 DE PRUEBA\n"
            "No. Autorizacion: (POS - 11587) P016 - ausanercyy\n",
            [("CC", "1098000111", ["317000999"])],
        )  # fmt: skip
        excel = tmp_path / "NUEVA_EPS_DEV.xlsx"
        _excel_2026(excel, _FACTURAS_2026[:1])
        salida = tmp_path / "OUT.xlsx"
        assert mod.procesar(excel, tmp_path, base, salida, trabajadores=1) == 0
        from openpyxl import load_workbook

        assert load_workbook(salida).active["P3"].value is None  # a 200 dpi no salió

        finas = []
        original = mod._texto_pdf

        def a_300_se_lee(p, *a, **k):
            if k.get("dpi") == 300:
                finas.append(p.name)
                return "No. Autorización: (POS - 11587) P016 - 317000999"
            return original(p, *a, **k)

        monkeypatch.setattr(mod, "_texto_pdf", a_300_se_lee)
        assert mod.procesar(excel, tmp_path, base, salida, trabajadores=1, ocr_fino=True) == 0
        assert finas == ["PDE_900006037_HUS563712.pdf"]  # solo el PDE sin autorización
        assert load_workbook(salida).active["P3"].value == "317000999"

        finas.clear()  # la próxima corrida, aun sin la opción, ya la tiene
        assert mod.procesar(excel, tmp_path, base, salida, trabajadores=1) == 0
        assert finas == [] and load_workbook(salida).active["P3"].value == "317000999"
