"""Tarifarios del HUS: si la hoja SOAT y la de INSTITUCIONALES no coinciden, rige
el institucional (P-211, PN-39).

LO QUE PASABA. Los tarifarios «TARIFAS ESE HUS 2025-<EPS>.xlsx» traen dos hojas,
SOAT e INSTITUCIONALES. Si un CUPS salía en las dos con precios distintos, el
lector no cargaba ninguno («lo decide el auditor»). Con el de COOSALUD real que
Yesid subió el 27-10 eran 359 CUPS.

LO QUE QUEDA. Yesid escogió el 13-11-2026 «El institucional del HUS»: se carga
el precio de INSTITUCIONALES y el aviso lo dice. Lo demás repetido sigue por
fuera, porque esa regla no lo resuelve: varios precios dentro de la hoja SOAT
(aun con el mismo homólogo), varios dentro de INSTITUCIONALES, o un choque con
una hoja que no es la SOAT.

El Excel se arma aquí con la forma de los reales; los archivos de Yesid no se
suben al repositorio.
"""

from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook

from app.services.tarifas_excel_parser import parsear_excel_tarifas

ENC_SOAT = ["CUPS", "DESCRIPCIÓN CUPS", "HOMOLOGO SOAT", "DESCRIPCIÓN SOAT", "TARIFA"]
ENC_INST = [
    "CUPS",
    "DESCRIPCIÓN CUPS",
    "COD. PROPIO",
    "DESCRIPCIÓN PROPIA",
    "TARIFA 2025",
    "ESPECIALIDAD",
    "SERVICIO",
    "OBSERVACIONES",
]


def _libro(hojas: dict[str, tuple[list, list[list]]]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for nombre, (encabezado, filas) in hojas.items():
        ws = wb.create_sheet(nombre)
        ws.append(encabezado)
        for fila in filas:
            ws.append(fila)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _soat(cups, homologo, valor):
    return [cups, f"PROCEDIMIENTO {cups}", homologo, f"SOAT {homologo}", valor]


def _inst(cups, propio, valor):
    return [cups, f"PROCEDIMIENTO {cups}", propio, f"PROPIO {propio}", valor, "ESPEC", "SERV", ""]


def _tarifario():
    return _libro(
        {
            "SOAT": (
                ENC_SOAT,
                [
                    _soat("890254", "39143", 106762),  # choca con INSTITUCIONALES
                    _soat("83809", "2265", 2935878.75),  # dos precios, mismo homólogo
                    _soat("83809", "2265", 1356865.2),
                    _soat("901221", "19140", 95501.75),  # SOAT + dos institucionales
                    _soat("902210", "19000", 50000),  # mismo precio en las dos hojas
                    _soat("906625", "19500", 22900),  # solo en SOAT
                ],
            ),
            "INSTITUCIONALES": (
                ENC_INST,
                [
                    _inst("890254", "39143B-23", 231556),
                    _inst("385207", "385207H", 7602871.75),  # dos institucionales
                    _inst("385207", "385207M", 7595851.79),
                    _inst("901221", "19140H", 234403),
                    _inst("901221", "19140M", 75040.35),
                    _inst("902210", "19000H", 50000),
                ],
            ),
        }
    )


def _por_cups(resultado) -> dict:
    return {f["codigo_cups"]: f["valor_pactado"] for f in resultado["filas"]}


def test_si_las_dos_hojas_no_coinciden_rige_el_institucional():
    r = parsear_excel_tarifas(_tarifario(), "TARIFAS ESE HUS 2025- PRUEBA.xlsx")
    assert _por_cups(r)["890254"] == 231556


def test_el_aviso_dice_cuantos_se_cargaron_con_el_institucional():
    r = parsear_excel_tarifas(_tarifario(), "TARIFAS ESE HUS 2025- PRUEBA.xlsx")
    avisos = [e for e in r["errores"] if "INSTITUCIONALES: se cargó el institucional" in e]
    assert len(avisos) == 1
    assert avisos[0].startswith("1 código traía un precio en la hoja SOAT")


def test_lo_que_la_regla_no_resuelve_sigue_por_fuera_y_se_avisa():
    r = parsear_excel_tarifas(_tarifario(), "TARIFAS ESE HUS 2025- PRUEBA.xlsx")
    cargados = _por_cups(r)
    for cups in ("083809", "385207", "901221"):
        assert cups not in cargados, cups
    conflicto = next(e for e in r["errores"] if "NO se cargaron" in e)
    assert conflicto.startswith("3 códigos vienen con VALORES DISTINTOS")
    for cups in ("083809", "385207", "901221"):
        assert cups in conflicto
    assert "890254" not in conflicto


def test_lo_que_no_se_repite_se_carga_como_antes():
    cargados = _por_cups(parsear_excel_tarifas(_tarifario(), "x.xlsx"))
    assert cargados["902210"] == 50000
    assert cargados["906625"] == 22900


def test_si_el_otro_precio_no_sale_de_la_hoja_soat_no_se_escoge():
    libro = _libro(
        {
            "PAQUETES": (["CUPS", "DESCRIPCIÓN", "TARIFA"], [["890254", "PAQUETE", 500000]]),
            "INSTITUCIONALES": (ENC_INST, [_inst("890254", "39143B-23", 231556)]),
        }
    )
    r = parsear_excel_tarifas(libro, "x.xlsx")
    assert "890254" not in _por_cups(r)
    assert not [e for e in r["errores"] if "se cargó el institucional" in e]
