"""El paquete de COOSALUD, armado por el motor (CO-32, Parte 1, 03-12-2026).

Yesid, 03-12-2026: «quiero que todo eso que hacemos por fuera el motor lo haga
directamente» y «que todo esto no sea aparte que se integre bien con lo que ya tenemos
hoy en el motor». El ZIP de VCO entra por «Subir Excel» y el motor hace lo que hasta hoy
se hacía en el chat con los robots del PC: consolidar, la planilla de VCO, los plazos,
las listas, el piloto, la lista de SOPORTES y el Excel de CALIDAD.

Lo que se prueba con un paquete armado a propósito (la forma de los archivos de VCO):
- un ZIP con dos zips adentro, como baja del portal;
- la radicación sale del libro de Cartera (CO-04), que trae un título encima de los
  encabezados de INICIAL, y nunca de la radicación de VCO;
- una factura que sale dos veces en el libro: vale el renglón de esta recepción;
- una factura que no está en ningún libro va sin respuesta y se nombra;
- la planilla cuadra glosa por glosa con el portal y la lee el lector del robot.
"""

from __future__ import annotations

import io
import zipfile
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pytest

from app.services import paquete_coosalud as pq

H_FACT = ["id_cuenta", "numero_radicacion", "fecha_radicacion", "numero_factura"]
H_DET = [
    "id_detalle",
    "numero_factura",
    "codigo_servicio",
    "descripcion",
    "cantidad",
    "valor_unitario",
    "valor_cuota_moderadora",
    "valor_total",
    "valor_glosado",
]
H_GLO = [
    "id_glosa",
    "id_cuenta",
    "id_detalle",
    "numero_factura",
    "codigo_glosa",
    "tipo_glosa",
    "justificacion_glosa",
    "valor_total_glosa",
    "fecha_glosa",
]


def _xlsx(headers: list[str], filas: list[list]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(headers)
    for f in filas:
        ws.append(f)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


# (factura, radicación en VCO, [(id_glosa, código, tipo, valor, fecha de la glosa)])
FACTURAS = [
    # Extemporánea según la hoja de Cartera (25 días), aunque en VCO diga otra cosa.
    (
        "HUS560001",
        "2026-11-01",
        [(1, "TA2901", "TARIFAS", 1000, "2026-11-18"), (2, "TA0701", "TARIFAS", 500, "2026-11-18")],
    ),
    # A tiempo: tarifas y soportes (va a la lista de SOPORTES).
    (
        "HUS560002",
        "2026-11-01",
        [
            (3, "TA2901", "TARIFAS", 2000, "2026-11-18"),
            (4, "SO3601", "SOPORTES", 300, "2026-11-18"),
        ],
    ),
    # A tiempo: una de calidad (para las médicas) y una de tarifas.
    (
        "HUS560003",
        "2026-11-01",
        [(5, "CL0101", "CALIDAD", 700, "2026-11-19"), (6, "TA2901", "TARIFAS", 400, "2026-11-19")],
    ),
    # No está en ningún libro de Cartera: va sin respuesta (CO-04).
    ("HUS560004", "2026-11-01", [(7, "TA2901", "TARIFAS", 900, "2026-11-20")]),
]


def _zip_vco() -> bytes:
    def un_zip(facturas) -> bytes:
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for fac, rad, glosas in facturas:
                z.writestr(f"{fac}.xlsx", _xlsx(H_FACT, [[1, f"RAD-{fac}", rad, fac]]))
                z.writestr(
                    f"DETALLE {fac}.xlsx",
                    _xlsx(
                        H_DET,
                        [
                            [100 + g[0], fac, f"S{g[0]}", "SERVICIO", 1, g[3], 0, g[3], g[3]]
                            for g in glosas
                        ],
                    ),
                )
                z.writestr(
                    f"GLOSAS {fac}.xlsx",
                    _xlsx(
                        H_GLO,
                        [
                            [g[0], 1, 100 + g[0], fac, g[1], g[2], "MAYOR VALOR", g[3], g[4]]
                            for g in glosas
                        ],
                    ),
                )
        return b.getvalue()

    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("COOSALUD/COOSALUD 1.zip", un_zip(FACTURAS[:2]))
        z.writestr("COOSALUD 2/COOSALUD 1.zip", un_zip(FACTURAS[2:]))
    return b.getvalue()


def _libro_de_cartera(ruta: Path) -> Path:
    """Como el libro real: un título encima del encabezado de INICIAL, y otras hojas."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "RATIFICADA"
    ws.append(["NUMERO DE FACTURA", "FECHA RADICACION", "FECHA RECEPCION"])
    ws.append(["HUS0000560003", datetime(2026, 1, 2), datetime(2026, 1, 20)])
    ini = wb.create_sheet("INICIAL")
    ini.append(["GLOSAS Y DEVOLUCIONES - RECEPCION DEL 25-11-2026"])
    ini.append([])
    ini.append(
        [
            "GESTOR",
            "FECHA RADICACION",
            "FECHA RECEPCION",
            "ENTIDAD",
            "FACTURA",
            "DIAS RADICACION VS RECEPCION",
        ]
    )
    ini.append(
        ["YESID", datetime(2026, 10, 20), datetime(2026, 11, 25), "COOSALUD", "HUS0000560001", 25]
    )
    # La HUS560002 sale dos veces: una recepción vieja (antes de estas glosas) que
    # daría extemporánea, y la de este paquete, a tiempo. Vale la de este paquete.
    ini.append(
        ["YESID", datetime(2026, 7, 1), datetime(2026, 8, 20), "COOSALUD", "HUS0000560002", 36]
    )
    ini.append(
        ["YESID", datetime(2026, 11, 10), datetime(2026, 11, 25), "COOSALUD", "HUS0000560002", 10]
    )
    ini.append(
        ["YESID", datetime(2026, 11, 12), datetime(2026, 11, 25), "COOSALUD", "HUS0000560003", 9]
    )
    wb.save(ruta)
    return ruta


@pytest.fixture()
def armado(tmp_path):
    libro = _libro_de_cartera(tmp_path / "GLOSAS_Y_DEVOLUCIONES_25_NOV.xlsx")
    salida = tmp_path / "ENTREGA"
    pasos: list[str] = []
    r = pq.armar(
        _zip_vco(),
        fecha_cargue=date(2026, 11, 26),
        fuentes=[pq.Fuente("Libro de Cartera de prueba", libro)],
        salida=salida,
        hoy=date(2026, 12, 9),
        codigo="PRC-PRUEBA",
        avisar=pasos.append,
    )
    return r, salida, pasos


def _planilla(salida: Path) -> tuple[list[str], dict[int, dict]]:
    wb = openpyxl.load_workbook(salida / "RESPUESTAS GLOSAS COOSALUD 26-11-2026.xlsx")
    filas = list(wb["BASE"].iter_rows(values_only=True))
    h = list(filas[0])
    return h, {int(f[h.index("id_glosa")]): dict(zip(h, f)) for f in filas[1:]}


def test_las_cifras_del_paquete(armado):
    r, _salida, pasos = armado
    assert r["facturas"] == 4
    assert r["glosas"] == 7
    # El valor sale del DETALLE de VCO, servicio por servicio.
    assert r["valor_glosado"] == 1000 + 500 + 2000 + 300 + 700 + 400 + 900
    assert [lo["nombre"] for lo in r["lotes"]] == ["UNICO"] or len(r["lotes"]) == 1
    assert r["respuestas"]["RE9502"] == 2
    assert r["respuestas"]["RE9901"] == 3
    assert r["respuestas"]["calidad_medicas"] == 1
    assert r["respuestas"]["sin_radicacion_glosas"] == 1
    # La pantalla supo en qué iba (mandamiento 6).
    assert any("Consolidando" in p for p in pasos)
    assert any("Verificando" in p for p in pasos)


def test_la_radicacion_sale_del_libro_de_cartera_y_nunca_de_vco(armado):
    r, salida, _ = armado
    h, glosas = _planilla(salida)
    # HUS560001: 25 días según Cartera → RE9502 en las dos, con los días de la hoja.
    assert {glosas[1]["COD"], glosas[2]["COD"]} == {"RE9502"}
    assert glosas[1]["DIA"] == 25
    assert "HAN TRANSCURRIDO 25 DÍAS HÁBILES" in glosas[1]["OBSERVACION RTA GLOSA"]
    # HUS560002: vale el renglón de esta recepción (10 días), no el viejo (36).
    assert glosas[3]["COD"] == "RE9901"
    assert glosas[3]["DIA"] == 10
    # HUS560004 no está en el libro: sin respuesta, aunque VCO traiga su radicación.
    assert glosas[7]["COD"] in (None, "")
    assert glosas[7]["OBSERVACION RTA GLOSA"] in (None, "")
    assert glosas[7]["EXTEMPORANEA"] == pq.FALTA_RADICACION
    assert r["radicacion"]["con"] == 3
    assert r["radicacion"]["sin"] == 1
    assert r["radicacion"]["sin_lista"] == ["HUS560004"]
    assert r["radicacion"]["fuentes"] == [{"etiqueta": "Libro de Cartera de prueba", "facturas": 3}]
    assert (salida / "FALTA LA RADICACION (1).txt").read_text(encoding="utf-8").split() == [
        "HUS560004"
    ]


def test_la_calidad_a_tiempo_va_en_blanco_y_en_el_excel_de_las_medicas(armado):
    r, salida, _ = armado
    _h, glosas = _planilla(salida)
    assert glosas[5]["COD"] in (None, "")
    assert glosas[6]["COD"] == "RE9901"
    wb = openpyxl.load_workbook(salida / "CALIDAD PARA AUDITORIA MEDICA COOSALUD 26-11-2026.xlsx")
    assert wb.sheetnames == ["LEEME", "ITEMS", "POR FACTURA"]
    items = list(wb["ITEMS"].iter_rows(values_only=True))
    assert items[0][-2:] == ("RESPUESTA DE AUDITORIA MEDICA", "PROFESIONAL(MEDICO)")
    assert len(items) == 2 and items[1][items[0].index("id_glosa")] == 5
    # El médico no se inventa: la columna va en blanco (CO-09).
    assert items[1][-1] in (None, "")
    assert r["calidad"]["glosas"] == 1 and r["calidad"]["facturas"] == 1


def test_la_planilla_se_verifica_contra_el_portal_y_con_el_lector_del_robot(armado):
    r, _salida, _ = armado
    v = r["verificacion"]
    assert v["verde"] is True
    assert v["glosas_portal"] == v["glosas_planilla"] == 7
    assert v["faltan"] == v["sobran"] == v["distintas"] == 0
    # Lo que el robot de VCO contesta: 2 + 2 + 1 (la de calidad y la sin radicación no).
    assert v["contestadas"] == 5
    assert v["lector_del_robot_glosas"] == 5


def test_plazos_listas_piloto_y_soportes(armado):
    r, salida, _ = armado
    # Glosas del 18-11 vencen el 10-12; las del 19-11, el 11-12 (15 días hábiles, CO-03).
    assert [p["grupo"] for p in r["plazos"]] == ["VENCEN EL 10-12-2026", "VENCEN EL 11-12-2026"]
    assert [p["facturas"] for p in r["plazos"]] == [2, 1]
    listas = sorted((salida / "LISTAS VCO").glob("LISTA *.txt"))
    assert [p.read_text(encoding="utf-8").split() for p in listas] == [
        ["HUS560001", "HUS560002"],
        ["HUS560003"],
    ]
    # El piloto: pequeña, sin calidad ni soportes (CO-10).
    assert r["piloto"] == {"factura": "HUS560001", "glosas": 2}
    assert (salida / "LISTAS VCO" / "SOPORTES (1).txt").read_text(encoding="utf-8").split() == [
        "HUS560002"
    ]
    # La factura sin radicación no va en ninguna lista.
    assert "HUS560004" not in " ".join(p.read_text(encoding="utf-8") for p in listas)


def test_la_entrega_completa_y_su_leeme(armado):
    r, salida, _ = armado
    nombres = {a["ruta"] for a in r["archivos"]}
    for esperado in (
        "LEEME.txt",
        "RESPUESTAS GLOSAS COOSALUD 26-11-2026.xlsx",
        "PLAZOS COOSALUD 26-11-2026.xlsx",
        "CALIDAD PARA AUDITORIA MEDICA COOSALUD 26-11-2026.xlsx",
        "FACTURAS_4_PARA_BASE_DGH.txt",
        "LISTAS VCO/PILOTO.txt",
    ):
        assert esperado in nombres, esperado
    assert any(n.startswith("CONSOLIDADOS/") and "CONSOLIDADO GLOSAS" in n for n in nombres)
    # La lista para la base de DGH va con el número largo.
    assert (salida / "FACTURAS_4_PARA_BASE_DGH.txt").read_text(encoding="utf-8").split()[
        0
    ] == "HUS0000560001"
    leeme = (salida / "LEEME.txt").read_text(encoding="utf-8")
    assert "VERIFICACIÓN DE LA PLANILLA: VERDE" in leeme
    assert "Libro de Cartera de prueba: 3 factura(s)" in leeme
    assert "SIN RESPUESTA, porque falta su radicación de Cartera: 1 factura(s)" in leeme
    # El ZIP de la entrega, sin paréntesis en el nombre (09-11-2026).
    assert r["zip"] == "COOSALUD 26-11-2026 PRC-PRUEBA.zip"
    with zipfile.ZipFile(salida.parent / r["zip"]) as z:
        assert "RESPUESTAS GLOSAS COOSALUD 26-11-2026.xlsx" in z.namelist()


def test_sin_libro_de_cartera_no_sale_la_planilla(tmp_path):
    r = pq.armar(
        _zip_vco(),
        fecha_cargue=date(2026, 11, 26),
        fuentes=[],
        salida=tmp_path / "ENTREGA",
        hoy=date(2026, 12, 9),
    )
    assert r["radicacion"]["planilla"] is False
    assert not (tmp_path / "ENTREGA" / "RESPUESTAS GLOSAS COOSALUD 26-11-2026.xlsx").exists()
    assert r["verificacion"]["verde"] is False
    leeme = (tmp_path / "ENTREGA" / "LEEME.txt").read_text(encoding="utf-8")
    assert "NO SALIÓ LA PLANILLA DE VCO" in leeme
    # Los consolidados salen igual (CO-01: lo demás se entrega igual).
    assert any("CONSOLIDADO GLOSAS" in a["nombre"] for a in r["archivos"])


def test_un_zip_que_no_es_de_vco(tmp_path):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("otra cosa.pdf", b"%PDF")
    with pytest.raises(pq.PaqueteInvalido, match="no trae los archivos de VCO"):
        pq.armar(b.getvalue(), fecha_cargue=date(2026, 11, 26), fuentes=[], salida=tmp_path / "E")
    with pytest.raises(pq.PaqueteInvalido, match="no abre como ZIP"):
        pq.revisar_zip(b"esto no es un zip")
