"""Pruebas del informe de errores del robot COOSALUD (tools/informe_errores_coosalud.py).

Yesid, 14-12-2026: «sacame el informe de todos los errores que se tuvieron desde un inicio
todo esos errores de tipificacion». Va en Excel (CO-40). Lo que se cuida:

- que cada mensaje del registro caiga en su grupo y tipo, y que lo que no se conoce no se
  pierda (grupo 10 y aviso en la consola);
- que «¿Se resolvió?» diga la verdad: lo que el robot arregló solo, lo que se corrigió y
  después se radicó, lo que sigue en REVISAR y las devueltas por COOSALUD;
- que la hoja TIPIFICACIÓN traiga cada corrección del robot en \\\\prime;
- que solo lea: en la carpeta de entrada no cambia nada, fuera del Excel que se le pide.

El caso real (el ZIP del 14-12-2026, 12.502 renglones de 4.638 facturas) se corrió en el chat
y sus cifras están en la bitácora del frente.
"""

from __future__ import annotations

import csv
import datetime as dt
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import informe_errores_coosalud as ie  # noqa: E402

NIT = "900006037"
ENV = r"\\prime\RADICACION_2026\12. DICIEMBRE  2026 - SOPORTES RADICACION\COOSALUD\KARIN\ENV-1-"
CAMPOS = (
    "Fecha_hora;Ventana;Modo;Gestor;Carpeta_ENV;Factura;Resultado;Estado_portal;"
    "Numero_radicacion;Envio_portal;Archivos_subidos;Acuse;Detalle"
).split(";")


def _registro(carpeta: Path, filas: list[tuple[str, str, str, str]]) -> None:
    with open(
        carpeta / "REGISTRO_RADICACION_ventana1de1.csv", "w", encoding="utf-8-sig", newline=""
    ) as fh:
        w = csv.DictWriter(fh, fieldnames=CAMPOS, delimiter=";")
        w.writeheader()
        for cuando, fac, resultado, detalle in filas:
            w.writerow(
                {
                    "Fecha_hora": cuando,
                    "Ventana": "1/1",
                    "Modo": "todo",
                    "Gestor": "KARIN",
                    "Carpeta_ENV": ENV,
                    "Factura": fac,
                    "Resultado": resultado,
                    "Detalle": detalle,
                }
            )


def _correcciones(carpeta: Path) -> None:
    campos = "Fecha_hora;Ventana;Gestor;Carpeta_ENV;Factura;Accion;Antes;Despues;Motivo"
    filas = [
        (
            "QUITADO",
            ENV + r"\IMG\HUS1\HUS1.pdf",
            r"D:\SALIDA\QUITADOS_DE_PRIME\KARIN\ENV-1-\HUS1\HUS1.pdf",
            "copia sin tipificar de la FEV (solo el numero)",
        ),
        (
            "RENOMBRADO",
            ENV + rf"\IMG\HUS1\CRC_{NIT}_HUS1.PDF",
            ENV + rf"\IMG\HUS1\CRC_{NIT}_HUS1.pdf",
            "extension en minuscula",
        ),
    ]
    with open(
        carpeta / "CORRECCIONES_EN_PRIME_ventana1de1.csv", "w", encoding="utf-8-sig", newline=""
    ) as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(campos.split(";"))
        for accion, antes, despues, motivo in filas:
            w.writerow(
                ["10-12-2026 09:30:00", "1/1", "KARIN", ENV, "HUS1", accion, antes, despues, motivo]
            )


def _mis_facturas(carpeta: Path) -> None:
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Facturas"
    hoja.append(
        [
            "Factura",
            "Valor",
            "Estado",
            "Número de radicación",
            "Fecha de radicación",
            "Código de devolución",
            "Motivo",
            "Fecha de devolución",
            "Plazo para responder",
        ]
    )
    hoja.append(
        ["HUS1", 1000, "Radicada · pendiente de auditoría", "RAD-1", "10/12/2026", "", "", "", ""]
    )
    hoja.append(
        [
            "HUS4",
            2000,
            "Radicada · devuelta",
            "RAD-4",
            "10/12/2026",
            "DE1601\nDE1601",
            "Usuario no afiliado",
            "11/12/2026 08:00",
            "05/01/2027",
        ]
    )
    libro.save(carpeta / "MIS_FACTURAS_11122026_090000.xlsx")


@pytest.fixture
def carpeta(tmp_path: Path) -> Path:
    c = tmp_path / "salida_robot"
    c.mkdir()
    _registro(
        c,
        [
            (
                "10-12-2026 10:00:00",
                "HUS1",
                "REVISAR - NO SE ENVIO",
                f"NO se envio: falta el XML (HUS1.xml); FEV_{NIT}_HUS1 copia.pdf: PDF sin tipificar",
            ),
            (
                "10-12-2026 11:00:00",
                "HUS1",
                "RADICADA",
                "se sube con la extension en minuscula (en la carpeta no se cambia nada):"
                f" HEV_{NIT}_HUS1.PDF",
            ),
            (
                "10-12-2026 10:05:00",
                "HUS2",
                "REVISAR - NO SE ENVIO",
                "NO se envio: Avisos de soportes: No encontramos el soporte DQX · Descripción"
                " quirúrgica, exigido para procedimientos quirúrgicos.",
            ),
            ("10-12-2026 10:06:00", "HUS3", "ERROR", "TimeoutError: la pagina no respondio"),
            (
                "10-12-2026 10:07:00",
                "HUS5",
                "REVISAR - NO SE ENVIO",
                "NO se envio: algo que nadie conoce",
            ),
            ("10-12-2026 10:08:00", "HUS4", "RADICADA", ""),
        ],
    )
    _correcciones(c)
    _mis_facturas(c)
    return c


def _hoja(ruta: Path, nombre: str) -> list[dict]:
    filas = list(load_workbook(ruta, read_only=True)[nombre].iter_rows(values_only=True))
    return [dict(zip(filas[0], f)) for f in filas[1:]]


def _error(filas: list[dict], factura: str, tipo: str) -> dict:
    (x,) = [f for f in filas if f["Factura"] == factura and f["Tipo de error"] == tipo]
    return x


def test_cada_error_en_su_grupo_y_si_se_resolvio(carpeta, tmp_path, capsys):
    excel = tmp_path / "informe.xlsx"
    assert ie.main([str(carpeta), str(excel)]) == 0
    libro = load_workbook(excel, read_only=True)
    assert libro.sheetnames == [
        "RESUMEN",
        "ERRORES",
        "TIPIFICACIÓN",
        "DEVUELTAS",
        "SIN RADICAR AL CORTE",
    ]
    errores = _hoja(excel, "ERRORES")

    xml = _error(errores, "HUS1", "Falta el XML")
    assert xml["Grupo"] == ie.G_FALTA and xml["Gestor"] == "KARIN"
    assert xml["¿Se resolvió?"] == "Sí: se corrigió y se radicó el 10-12-2026 11:00"
    assert xml["Qué hacer"] in ("", None)
    assert _error(errores, "HUS1", "PDF sin tipificar")["Grupo"] == ie.G_TIPIF

    dqx = _error(errores, "HUS2", "El portal pide el soporte DQX")
    assert dqx["¿Se resolvió?"] == "No: sigue en REVISAR"
    assert dqx["Qué hacer"].startswith(f"Poner DQX_{NIT}_HUS2.pdf")

    caida = _error(errores, "HUS3", "Error del robot o del portal (se intenta otra vez)")
    assert caida["Grupo"] == ie.G_PORTAL and caida["¿Se resolvió?"] == "No todavía: ERROR"

    # Lo que no se conoce no se pierde: va al grupo 10 y se avisa en la consola.
    raro = _error(errores, "HUS5", "Otro mensaje del robot")
    assert raro["Grupo"] == ie.G_OTRO and raro["Detalle"] == "algo que nadie conoce"
    assert "MENSAJES SIN CLASIFICAR" in capsys.readouterr().out

    devuelta = _error(errores, "HUS4", "DE1601 · " + ie.CODIGOS_DEVOLUCION["DE1601"])
    assert devuelta["¿Se resolvió?"] == "Pendiente: responder a COOSALUD (plazo 05/01/2027)"


def test_lo_que_el_robot_arreglo_solo(carpeta, tmp_path):
    excel = tmp_path / "informe.xlsx"
    ie.main([str(carpeta), str(excel)])
    errores = _hoja(excel, "ERRORES")
    mayusculas = [
        f
        for f in errores
        if f["Factura"] == "HUS1" and f["Tipo de error"] == "Extensión .PDF en mayúscula"
    ]
    # Una al subir (HEV, en la carpeta no se cambió) y otra corregida en \\prime (CRC).
    assert sorted(f["Archivo"] for f in mayusculas) == [
        f"CRC_{NIT}_HUS1.PDF",
        f"HEV_{NIT}_HUS1.PDF",
    ]
    assert all(f["¿Se resolvió?"] == "Sí (lo arregló el robot)" for f in mayusculas)
    tipif = _hoja(excel, "TIPIFICACIÓN")
    assert len(tipif) == 2
    quitado = next(f for f in tipif if f["Archivo antes"] == "HUS1.pdf")
    assert quitado["Tipo de error"] == "Copia sin tipificar de la FEV (solo el número)"
    assert quitado["Archivo después"] == "(quitado; guardado en QUITADOS_DE_PRIME)"
    assert quitado["Fuente"] == "CORRECCIONES_EN_PRIME_ventana1de1.csv renglón 2"


def test_devueltas_y_sin_radicar_al_corte(carpeta, tmp_path):
    excel = tmp_path / "informe.xlsx"
    ie.main([str(carpeta), str(excel)])
    (devuelta,) = _hoja(excel, "DEVUELTAS")
    assert (devuelta["Factura"], devuelta["Código de devolución"]) == ("HUS4", "DE1601")
    pendientes = _hoja(excel, "SIN RADICAR AL CORTE")
    assert sorted(f["Factura"] for f in pendientes) == ["HUS2", "HUS3", "HUS5"]
    resumen = [
        r[0] for r in load_workbook(excel, read_only=True)["RESUMEN"].iter_rows(values_only=True)
    ]
    corte = next(t for t in resumen if t and str(t).startswith("Corte:"))
    assert "(10-12-2026 11:00)" in corte and "«Mis facturas» del 11-12-2026 09:00" in corte


def test_solo_lee_y_sin_nombre_deja_el_excel_en_la_carpeta(carpeta):
    antes = {p.name: p.read_bytes() for p in carpeta.iterdir()}
    assert ie.main([str(carpeta)]) == 0
    despues = {p.name: p.read_bytes() for p in carpeta.iterdir()}
    nuevo = f"INFORME_ERRORES_COOSALUD_{dt.date.today():%d%m%Y}.xlsx"
    assert set(despues) - set(antes) == {nuevo}
    assert {k: v for k, v in despues.items() if k != nuevo} == antes


def test_sin_registros_avisa(tmp_path, capsys):
    assert ie.main([str(tmp_path), str(tmp_path / "x.xlsx")]) == 1
    assert "No hay REGISTRO_RADICACION" in capsys.readouterr().out
    assert not (tmp_path / "x.xlsx").exists()


def test_el_mis_facturas_mas_nuevo_es_por_la_fecha_del_nombre():
    nombres = ["MIS_FACTURAS_31122026_235959.xlsx", "MIS_FACTURAS_01012027_000001.xlsx"]
    ordenados = sorted((Path(n) for n in nombres), key=ie.orden_de_mis)
    assert ordenados[-1].name == "MIS_FACTURAS_01012027_000001.xlsx"
    assert ie.fecha_de(ordenados[-1]) == "01-01-2027 00:00"
