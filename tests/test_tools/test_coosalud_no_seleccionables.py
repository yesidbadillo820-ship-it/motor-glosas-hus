"""Las facturas que DGH «no deja seleccionar» van a mano, no al OBJECIONES.

El 19-10-2026 Yesid devolvió `ERRORES_3.xlsx`: las 24 filas de 9 facturas
viejas de COOSALUD (HUS347999, HUS349203… HUS356219) con el mismo error,

    «el servicio existe en la cuenta por cobrar, pero no se encontraron
    servicios seleccionables para la factura.»

Ya les había pasado el 22-09. Ningún código lo arregla, y el registro dice qué
se hace (DGH-14): se digitan a mano en la pantalla de DGH. Pero el consolidado
no conocía ese mensaje: con `--rechazados ERRORES_3.xlsx` volvía a armar el
mismo OBJECIONES de 24 filas, y el verificador lo daba VERDE. Así se le
entregó el LOTE 04 del 19-10, que se iba a caer igual.

Ahora:
- `leer_rechazados_dgh(..., a_mano=...)` reconoce el mensaje y devuelve las
  facturas;
- sin más orden, siguen en el OBJECIONES (del reintento solo sale lo que el
  auditor ordene, DGH-01), el consolidado lo avisa y el verificador da ROJO;
- con la orden `--sacar-no-seleccionables`, el consolidado las saca, vuelve a
  numerar el CDCONSEC y las deja en la hoja A_MANO_EN_DGH del REVISAR, con lo
  que se digita; si todo el lote va a mano, no deja OBJECIONES para subir;
- el verificador, con `--rechazados`, da ROJO si una de esas facturas está en
  el archivo.
"""

from __future__ import annotations

import importlib
import logging
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
FECHA = datetime(2026, 10, 19)
F1 = "HUS0000347999"
F2 = "HUS0000349203"
F3 = "HUS0000355428"

# El texto tal cual lo devolvió DGH en ERRORES_3.xlsx (columna MensajeValidacion).
MENSAJE = (
    "Consecutivo ({c}), fila ({n}), cuenta por cobrar ({f}), servicio ({s}): el servicio "
    "existe en la cuenta por cobrar, pero no se encontraron servicios seleccionables para "
    "la factura."
)


@pytest.fixture(scope="module")
def coo():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("consolidar_coosalud")
    finally:
        sys.path.remove(str(_TOOLS))


@pytest.fixture(scope="module")
def ver(coo):
    return importlib.import_module("verificar_objeciones_dgh")


def _xlsx(ruta: Path, encabezados: list[str], filas: list[list]) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(encabezados)
    for f in filas:
        ws.append(f)
    wb.save(ruta)
    wb.close()
    return ruta


def _errores(tmp_path: Path, filas: list[str], nombre: str = "ERRORES_3.xlsx") -> Path:
    return _xlsx(tmp_path / nombre, ["CRNCXC", "MensajeValidacion"], [[None, m] for m in filas])


# ─── El lector del archivo de errores ────────────────────────────────────────


def test_el_lector_reconoce_el_mensaje_real(coo, tmp_path):
    errores = _errores(
        tmp_path,
        [
            MENSAJE.format(c=1, n=2, f=F1, s="881302"),
            MENSAJE.format(c=1, n=3, f=F1, s="879111"),
            MENSAJE.format(c=9, n=21, f="HUS0000356219", s="FMQ0112"),
        ],
    )
    otros: list[str] = []
    a_mano: set[str] = set()

    rechazados = coo.leer_rechazados_dgh([errores], otros, a_mano)

    assert a_mano == {"HUS347999", "HUS356219"}
    assert rechazados == set()
    # Ya no se avisa como «otro error que esta opción no corrige».
    assert otros == []


def test_sin_pedirlo_el_mensaje_sigue_avisandose_como_otro_error(coo, tmp_path):
    # Quien llame al lector como antes (sin a_mano) no pierde el aviso.
    errores = _errores(tmp_path, [MENSAJE.format(c=1, n=2, f=F1, s="881302")])
    otros: list[str] = []

    assert coo.leer_rechazados_dgh([errores], otros) == set()
    assert len(otros) == 1 and "seleccionables" in otros[0]


def test_el_mismo_archivo_trae_de_los_dos_errores(coo, tmp_path):
    errores = _errores(
        tmp_path,
        [
            MENSAJE.format(c=1, n=2, f=F1, s="881302"),
            "Consecutivo (2), fila (5), cuenta por cobrar (HUS0000362378), servicio "
            "(37915AV): la cuenta por cobrar no tiene asociado el servicio.",
        ],
    )
    a_mano: set[str] = set()

    rechazados = coo.leer_rechazados_dgh([errores], [], a_mano)

    assert rechazados == {("HUS362378", "37915AV")}
    assert a_mano == {"HUS347999"}


# ─── Sacarlas del OBJECIONES ─────────────────────────────────────────────────


def _fila(coo, conse: str, factura: str, servicio: str, valor: float) -> list:
    fila = [None] * len(coo.COLS_OBJECIONES)
    nombres = [c for c, _ in coo.COLS_OBJECIONES]
    fila[nombres.index("CDCONSEC")] = conse
    fila[nombres.index("CRNCXC")] = factura
    fila[nombres.index("SLNSERPRO")] = servicio
    fila[nombres.index("CROVALOBJ")] = valor
    return fila


def test_apartar_vuelve_a_numerar_el_consecutivo(coo):
    filas = [
        _fila(coo, "1", F1, "881302", 27106),
        _fila(coo, "1", F1, "879111", 58549),
        _fila(coo, "2", F2, "881302", 313191),
        _fila(coo, "3", F3, "882222", 44104),
    ]

    cargue, guia = coo.apartar_a_mano(filas, {"HUS347999"})

    assert [(f[0], f[2]) for f in cargue] == [("1", F2), ("2", F3)]
    assert [(f[0], f[2], f[10]) for f in guia] == [
        ("1", F1, "881302"),
        ("1", F1, "879111"),
    ]
    # La lista original no se toca.
    assert filas[2][0] == "2"


def test_sin_facturas_a_mano_no_cambia_nada(coo):
    filas = [_fila(coo, "1", F1, "881302", 27106)]

    assert coo.apartar_a_mano(filas, set()) == (filas, [])


# ─── De punta a punta, con el consolidado ────────────────────────────────────


def _paquete(coo, tmp_path: Path, saldo_cero: tuple[str, ...] = ()) -> tuple[Path, Path]:
    """Tres facturas del CRUCE, cada una con un servicio glosado en el portal
    y en la base DGH. Las de `saldo_cero` traen SALDO_FACT = 0 en la base."""
    carpeta = tmp_path / "CARGUE MASIVO COOSALUD"
    servicios = [
        (F1, "d1", "881302", "ECOGRAFIA DE ABDOMEN TOTAL", 313191, 27106),
        (F2, "d2", "881302", "ECOGRAFIA DE ABDOMEN TOTAL", 313191, 313191),
        (F3, "d3", "882222", "ECOGRAFIA DOPPLER DE ARTERIAS RENALES", 509086, 44104),
    ]
    for fact, id_det, cod, desc, vtotal, vglosa in servicios:
        corta = coo.norm_factura(fact)
        _xlsx(
            carpeta / "DETALLES" / "LOTE 04" / f"DETALLE {corta}.xlsx",
            [
                "id_detalle",
                "numero_factura",
                "codigo_servicio",
                "descripcion",
                "cantidad",
                "valor_unitario",
                "valor_cuota_moderadora",
                "valor_total",
                "valor_glosado",
            ],
            [[id_det, corta, cod, desc, 1, vtotal, 0, vtotal, vglosa]],
        )
        _xlsx(
            carpeta / "GLOSAS" / "LOTE 04" / f"GLOSAS {corta}.xlsx",
            [
                "id_glosa",
                "id_detalle",
                "numero_factura",
                "codigo_glosa",
                "justificacion_glosa",
                "valor_total_glosa",
                "fecha_glosa",
            ],
            [[f"g{id_det}", id_det, corta, "TA2901", "MAYOR VALOR", vglosa, "2026-09-20"]],
        )
    cols = list(coo.COLS_SERVICIOS)
    filas_base = []
    for fact, _id, cod, desc, vtotal, _vg in servicios:
        fila = [None] * len(cols)
        fila[cols.index("FACTURA")] = fact
        fila[cols.index("SLNSERPRO_SERVICIO")] = cod
        fila[cols.index("SLNSERPRO_CUPS")] = cod
        fila[cols.index("DESCRIPCION INSTITUCIONAL")] = desc
        fila[cols.index("Vr_SERVICIO")] = vtotal
        fila[cols.index("SALDO_FACT")] = 0 if fact in saldo_cero else vtotal
        filas_base.append(fila)
    base = _xlsx(tmp_path / "BASE_DGH.xlsx", cols, filas_base)
    return carpeta, base


def _correr(coo, carpeta, salida, *extra):
    return coo.main(
        ["--carpeta", str(carpeta), "--fecha", "19/10/2026", "--salida", str(salida), *extra]
    )


def test_sin_la_orden_siguen_en_el_archivo_y_el_verificador_da_rojo(coo, tmp_path, caplog):
    # DGH-01: del reintento solo sale lo que el auditor ordene sacar.
    carpeta, base = _paquete(coo, tmp_path)
    errores = _errores(tmp_path, [MENSAJE.format(c=1, n=2, f=F1, s="881302")])
    salida = tmp_path / "SALIDA"

    with caplog.at_level(logging.INFO):
        rc = _correr(coo, carpeta, salida, "--servicios", str(base), "--rechazados", str(errores))

    assert rc == 0
    obj = openpyxl.load_workbook(salida / "LOTE 04" / "OBJECIONES LOTE 04.xlsx").active
    assert [f[2] for f in obj.iter_rows(min_row=2, values_only=True)] == [F1, F2, F3]
    assert "--sacar-no-seleccionables" in caplog.text
    assert "VERIFICADO OBJECIONES LOTE 04.xlsx: ROJO" in caplog.text


def test_el_consolidado_deja_por_fuera_lo_que_dgh_no_deja_seleccionar(coo, tmp_path, caplog):
    carpeta, base = _paquete(coo, tmp_path)
    errores = _errores(tmp_path, [MENSAJE.format(c=1, n=2, f=F1, s="881302")])
    salida = tmp_path / "SALIDA"

    with caplog.at_level(logging.INFO):
        rc = _correr(
            coo,
            carpeta,
            salida,
            "--servicios",
            str(base),
            "--rechazados",
            str(errores),
            "--sacar-no-seleccionables",
        )

    assert rc == 0
    obj = openpyxl.load_workbook(salida / "LOTE 04" / "OBJECIONES LOTE 04.xlsx").active
    filas = list(obj.iter_rows(min_row=2, values_only=True))
    assert [(f[0], f[2]) for f in filas] == [("1", F2), ("2", F3)]
    rev = openpyxl.load_workbook(salida / "LOTE 04" / "REVISAR (no van en el cargue) LOTE 04.xlsx")
    # La hoja de lo que se digita va de primera, con lo que pide la pantalla.
    assert rev.sheetnames[0] == "A_MANO_EN_DGH"
    guia = list(rev["A_MANO_EN_DGH"].iter_rows(values_only=True))
    assert guia[1][:5] == (F1, "881302", "TA2901", 27106, 0)
    listo = caplog.text.split("===== LISTO =====")[1]
    assert "1 factura(s) A MANO en DGH (1 renglones" in listo
    assert "VERIFICADO OBJECIONES LOTE 04.xlsx: VERDE" in caplog.text


def test_si_todo_va_a_mano_no_queda_archivo_para_subir(coo, tmp_path, caplog):
    carpeta, base = _paquete(coo, tmp_path)
    errores = _errores(
        tmp_path, [MENSAJE.format(c=i, n=i + 1, f=f, s="x") for i, f in enumerate((F1, F2, F3), 1)]
    )
    salida = tmp_path / "SALIDA"
    # Un OBJECIONES de una corrida anterior, con el mismo nombre, no se queda.
    viejo = salida / "LOTE 04" / "OBJECIONES LOTE 04.xlsx"
    viejo.parent.mkdir(parents=True)
    viejo.write_bytes(b"viejo")

    with caplog.at_level(logging.INFO):
        rc = _correr(
            coo,
            carpeta,
            salida,
            "--servicios",
            str(base),
            "--rechazados",
            str(errores),
            "--sacar-no-seleccionables",
        )

    assert rc == 0
    assert not viejo.exists()
    rev = openpyxl.load_workbook(salida / "LOTE 04" / "REVISAR (no van en el cargue) LOTE 04.xlsx")
    assert rev["A_MANO_EN_DGH"].max_row == 4
    listo = caplog.text.split("===== LISTO =====")[1]
    assert "NO HAY ARCHIVO PARA SUBIR: sus 3 factura(s) van A MANO" in listo
    assert "NO SE VERIFICÓ" not in caplog.text
    assert "ROJO" not in caplog.text


def test_sin_la_base_tambien_las_saca(coo, tmp_path):
    carpeta, _base = _paquete(coo, tmp_path)
    errores = _errores(tmp_path, [MENSAJE.format(c=2, n=5, f=F2, s="881302")])
    salida = tmp_path / "SALIDA"

    assert (
        _correr(coo, carpeta, salida, "--rechazados", str(errores), "--sacar-no-seleccionables")
        == 0
    )

    obj = openpyxl.load_workbook(salida / "LOTE 04" / "OBJECIONES LOTE 04.xlsx").active
    facturas = [f[2] for f in obj.iter_rows(min_row=2, values_only=True)]
    assert F2 not in facturas and facturas == [F1, F3]


# ─── El verificador ──────────────────────────────────────────────────────────


def test_el_verificador_da_rojo_con_una_factura_que_va_a_mano(ver, coo, tmp_path, capsys):
    carpeta, base = _paquete(coo, tmp_path)
    salida = tmp_path / "SALIDA"
    assert _correr(coo, carpeta, salida, "--servicios", str(base)) == 0
    archivo = salida / "LOTE 04" / "OBJECIONES LOTE 04.xlsx"
    errores = _errores(tmp_path, [MENSAJE.format(c=1, n=2, f=F1, s="881302")])

    assert ver.main([str(archivo), "--base", str(base)]) == 0
    capsys.readouterr()
    # Sin la base también: este error no la necesita.
    assert ver.main([str(archivo), "--rechazados", str(errores)]) == 1
    salida_txt = capsys.readouterr().out
    assert "no se encontraron servicios seleccionables" in salida_txt
    assert "ROJO" in salida_txt


# ─── Lo que encontró la revisión en contra del 19-10 ─────────────────────────


@pytest.mark.parametrize(
    "texto",
    [
        # tal cual, con salto de línea en medio y el _x000d_ que deja Excel
        MENSAJE.format(c=1, n=2, f=F1, s="881302").replace(", pero", ",\npero"),
        MENSAJE.format(c=1, n=2, f=F1, s="881302") + "_x000d_\n",
        # en mayúsculas, con tildes y espacios dobles
        "CONSECUTIVO (1), FILA (2), CUENTA POR COBRAR (HUS0000347999), SERVICIO (881302): "
        "EL SERVICIO EXISTE EN LA CUENTA POR COBRAR, PERO  NO SE ENCONTRARON SERVICIOS "
        "SELECCIONABLES PARA LA FACTURA.",
        "Cuenta por cobrar (HUS347999): no se encontraron servicios seleccionables.",
    ],
)
def test_el_mensaje_se_reconoce_aunque_cambie_la_forma(coo, tmp_path, texto):
    errores = _errores(tmp_path, [texto])
    a_mano: set[str] = set()

    coo.leer_rechazados_dgh([errores], [], a_mano)

    assert a_mano == {"HUS347999"}


def test_una_celda_con_los_dos_errores_no_pierde_ninguno(coo, tmp_path):
    celda = (
        MENSAJE.format(c=1, n=2, f=F1, s="881302")
        + " Consecutivo (2), fila (5), cuenta por cobrar (HUS0000362378), servicio "
        "(37915AV): la cuenta por cobrar no tiene asociado el servicio."
    )
    errores = _errores(tmp_path, [celda])
    a_mano: set[str] = set()

    rechazados = coo.leer_rechazados_dgh([errores], [], a_mano)

    # La factura del «no tiene asociado» no se cuela como «no seleccionable».
    assert a_mano == {"HUS347999"}
    assert rechazados == {("HUS362378", "37915AV")}


def test_con_un_verificador_de_otra_version_el_bot_no_se_cae(coo, tmp_path, caplog, monkeypatch):
    carpeta, base = _paquete(coo, tmp_path)
    errores = _errores(tmp_path, [MENSAJE.format(c=1, n=2, f=F1, s="881302")])
    ver = importlib.import_module("verificar_objeciones_dgh")
    verificar_nuevo = ver.verificar

    def verificar_viejo(path, indice=None, modelo=None):
        return verificar_nuevo(path, indice, modelo)

    monkeypatch.setattr(ver, "verificar", verificar_viejo)

    with caplog.at_level(logging.INFO):
        rc = _correr(
            coo,
            carpeta,
            tmp_path / "SALIDA",
            "--servicios",
            str(base),
            "--rechazados",
            str(errores),
        )

    assert rc == 0
    assert "es de otra versión" in caplog.text
    assert "===== LISTO =====" in caplog.text


def test_el_listo_dice_cuantas_van_a_mano_y_cuantas_quedan_fuera(coo):
    assert coo._sin_cargue_txt(9, 18) == (
        "de sus 18 facturas, 9 van A MANO en DGH y las otras 9 quedaron fuera (hoja NO_INCLUIDOS)"
    )
    assert coo._sin_cargue_txt(3, 3) == "sus 3 factura(s) van A MANO en DGH"


def test_la_carpeta_sin_objeciones_no_se_confunde_con_una_ruta_mala(ver, tmp_path, capsys):
    # Todo el lote fue a mano: el consolidado no dejó OBJECIONES en la carpeta.
    carpeta = tmp_path / "CONSOLIDADOS"
    (carpeta / "LOTE 04").mkdir(parents=True)

    assert ver.main([str(carpeta)]) == 1

    salida = capsys.readouterr().out
    assert "no hay ningún OBJECIONES para subir" in salida
    assert "no encontré" not in salida


# ─── Lo que quedó en pie de la revisión en contra del 19-10 ──────────────────


def test_la_guia_trae_la_observacion_y_el_porque(coo, tmp_path):
    carpeta, base = _paquete(coo, tmp_path)
    errores = _errores(tmp_path, [MENSAJE.format(c=1, n=2, f=F1, s="881302")])
    salida = tmp_path / "SALIDA"
    _correr(
        coo,
        carpeta,
        salida,
        "--servicios",
        str(base),
        "--rechazados",
        str(errores),
        "--sacar-no-seleccionables",
    )

    rev = openpyxl.load_workbook(salida / "LOTE 04" / "REVISAR (no van en el cargue) LOTE 04.xlsx")
    fila = list(rev["A_MANO_EN_DGH"].iter_rows(min_row=2, values_only=True))[0]
    assert fila[5].startswith("TA2901")
    assert "no se encontraron servicios seleccionables" in fila[6] and "DGH-14" in fila[6]


def test_sin_cargue_dice_cuantas_van_a_mano_y_cuantas_quedan_fuera(coo, tmp_path, caplog):
    # F1 a mano; F2 y F3 con saldo $0 en DGH, que quedan en NO_INCLUIDOS.
    carpeta, base = _paquete(coo, tmp_path, saldo_cero=(F2, F3))
    errores = _errores(tmp_path, [MENSAJE.format(c=1, n=2, f=F1, s="881302")])

    with caplog.at_level(logging.INFO):
        _correr(
            coo,
            carpeta,
            tmp_path / "SALIDA",
            "--servicios",
            str(base),
            "--rechazados",
            str(errores),
            "--sacar-no-seleccionables",
        )

    listo = caplog.text.split("===== LISTO =====")[1]
    assert "de sus 3 facturas, 1 van A MANO en DGH y las otras 2 quedaron fuera" in listo


def test_dos_archivos_de_errores_a_la_vez(coo, tmp_path):
    # Como el caso real: ERRORES_LOTE_1 («no tiene asociado») y ERRORES_3.
    carpeta, base = _paquete(coo, tmp_path)
    lote1 = _errores(
        tmp_path,
        [
            f"Consecutivo (3), fila (4), cuenta por cobrar ({F3}), servicio (882222): la "
            "cuenta por cobrar no tiene asociado el servicio."
        ],
        nombre="ERRORES_LOTE_1.xlsx",
    )
    lote3 = _errores(tmp_path, [MENSAJE.format(c=1, n=2, f=F1, s="881302")])
    salida = tmp_path / "SALIDA"

    rc = _correr(
        coo,
        carpeta,
        salida,
        "--servicios",
        str(base),
        "--rechazados",
        str(lote1),
        "--rechazados",
        str(lote3),
        "--sacar-no-seleccionables",
    )

    assert rc == 0
    obj = openpyxl.load_workbook(salida / "LOTE 04" / "OBJECIONES LOTE 04.xlsx").active
    # F1 va a mano; F3 no tiene otro servicio que DGH acepte: solo queda F2.
    assert [(f[0], f[2]) for f in obj.iter_rows(min_row=2, values_only=True)] == [("1", F2)]
    rev = openpyxl.load_workbook(salida / "LOTE 04" / "REVISAR (no van en el cargue) LOTE 04.xlsx")
    assert [r[0] for r in rev["A_MANO_EN_DGH"].iter_rows(min_row=2, values_only=True)] == [F1]
    assert rev["NO_ACEPTADOS_DGH"]["B2"].value == "882222"


def test_una_corrida_nueva_no_deja_el_revisar_viejo(coo, tmp_path):
    # La primera corrida manda F1 a mano. La segunda, sin el archivo de
    # errores, la vuelve a poner en el OBJECIONES y no deja nada que revisar:
    # el REVISAR viejo no se puede quedar mandando digitarla.
    carpeta, base = _paquete(coo, tmp_path)
    errores = _errores(tmp_path, [MENSAJE.format(c=1, n=2, f=F1, s="881302")])
    salida = tmp_path / "SALIDA"
    revisar = salida / "LOTE 04" / "REVISAR (no van en el cargue) LOTE 04.xlsx"
    _correr(
        coo,
        carpeta,
        salida,
        "--servicios",
        str(base),
        "--rechazados",
        str(errores),
        "--sacar-no-seleccionables",
    )
    assert revisar.exists()

    assert _correr(coo, carpeta, salida, "--servicios", str(base)) == 0

    assert not revisar.exists()
    obj = openpyxl.load_workbook(salida / "LOTE 04" / "OBJECIONES LOTE 04.xlsx").active
    assert F1 in [f[2] for f in obj.iter_rows(min_row=2, values_only=True)]


def test_la_omitida_que_ademas_va_a_mano_no_promete_una_hoja(coo, tmp_path):
    carpeta, base = _paquete(coo, tmp_path)
    errores = _errores(tmp_path, [MENSAJE.format(c=1, n=2, f=F1, s="881302")])
    omitir = tmp_path / "ya_objetadas.txt"
    omitir.write_text("HUS347999\n", encoding="utf-8")
    salida = tmp_path / "SALIDA"

    rc = _correr(
        coo,
        carpeta,
        salida,
        "--servicios",
        str(base),
        "--rechazados",
        str(errores),
        "--sacar-no-seleccionables",
        "--omitir-facturas",
        str(omitir),
    )

    assert rc == 0
    obj = openpyxl.load_workbook(salida / "LOTE 04" / "OBJECIONES LOTE 04.xlsx").active
    assert [f[2] for f in obj.iter_rows(min_row=2, values_only=True)] == [F2, F3]
    # Ya estaba objetada: no va ni al archivo ni a la guía.
    assert not (salida / "LOTE 04" / "REVISAR (no van en el cargue) LOTE 04.xlsx").exists()


def test_el_verificador_avisa_los_otros_errores_de_dgh(ver, coo, tmp_path, capsys):
    carpeta, base = _paquete(coo, tmp_path)
    salida = tmp_path / "SALIDA"
    _correr(coo, carpeta, salida, "--servicios", str(base))
    archivo = salida / "LOTE 04" / "OBJECIONES LOTE 04.xlsx"
    errores = _errores(
        tmp_path,
        [
            "Consecutivo (3), fila (40), cuenta por cobrar (HUS0000547887): El VALOR OBJECION "
            "no puede ser mayor al valor del servicio (1963269)"
        ],
    )

    assert ver.main([str(archivo), "--base", str(base), "--rechazados", str(errores)]) == 0

    salida_txt = capsys.readouterr().out
    assert "AVISO" in salida_txt and "1 error(es) de DGH de otro tipo" in salida_txt
