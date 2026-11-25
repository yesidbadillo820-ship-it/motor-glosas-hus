"""El verificador del OBJECIONES terminado (tools/verificar_objeciones_dgh.py).

El 09-10-2026 la entrega de COOSALUD se revisó contra las reglas fijas de DGH
con un guion suelto que no quedó en el repositorio. Ahora el verificador está
versionado y el consolidado lo corre al final. Estas pruebas arman archivos
sintéticos, uno bueno y uno con cada defecto, y comprueban que el verificador
diga VERDE solo cuando todo está bien.
"""

from __future__ import annotations

import importlib
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
FECHA = datetime(2026, 10, 9)
F1 = "HUS0000358506"
F2 = "HUS0000362378"


@pytest.fixture(scope="module")
def ver():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("verificar_objeciones_dgh")
    finally:
        sys.path.remove(str(_TOOLS))


@pytest.fixture(scope="module")
def coo(ver):
    return importlib.import_module("consolidar_coosalud")


def _fila(conse, factura, slnserpro, valor, concepto="TA2901", tipo=0, **cambios):
    fila = [
        conse,
        FECHA,
        factura,
        FECHA,
        None,
        None,
        0,
        None,
        "999",
        concepto,
        slnserpro,
        None,
        None,
        valor,
        f"{concepto} MAYOR VALOR COBRADO$ {valor}",
        tipo,
    ]
    for nombre, v in cambios.items():
        fila[[
            "CDCONSEC", "CDFECDOC", "CRNCXC", "CROFECOBJ", "CROREFERE", "CROOBSERV",
            "CROCLAOBJ", "CRNCLAOBJ", "GENUSUARIO4", "CRNCONOBJ", "SLNSERPRO", "IDRIPS",
            "CTNCENCOS", "CROVALOBJ", "CRDOBSERV", "CROTIPOBJ",
        ].index(nombre)] = v  # fmt: skip
    return fila


def _buenas():
    return [
        _fila("1", F1, "881437", 348684),
        _fila("1", F1, "31126F", 348685),
        _fila("2", F2, "890454", 76988, concepto="CL0801", tipo=1),
    ]


def _objeciones(coo, ruta: Path, filas: list[list]) -> Path:
    """Escrito igual que el consolidado: mismas 16 columnas y formatos."""
    wb = openpyxl.Workbook()
    wb.active.title = "OBJECIONES"
    coo.escribir_hoja(
        wb.active,
        [c for c, _ in coo.COLS_OBJECIONES],
        filas,
        formatos=[f for _, f in coo.COLS_OBJECIONES],
    )
    wb.save(ruta)
    wb.close()
    return ruta


def _indice(ver, **cambios):
    ind = ver.IndiceBase(
        codigos={"HUS358506": {"881437", "31126F"}, "HUS362378": {"890454", "37915AV"}},
        valor={
            ("HUS358506", "881437"): 348684,
            ("HUS358506", "31126F"): 348685,
            ("HUS362378", "890454"): 76988,
            ("HUS362378", "37915AV"): 1587222,
        },
        saldo={"HUS358506": 9_999_999, "HUS362378": 9_999_999},
    )
    for k, v in cambios.items():
        setattr(ind, k, v)
    return ind


def _errores(ver, coo, tmp_path, filas, indice=None, **kw):
    ruta = _objeciones(coo, tmp_path / "OBJECIONES LOTE 01.xlsx", filas)
    return ver.verificar(ruta, indice if indice is not None else _indice(ver), **kw)


def test_un_archivo_bueno_sale_verde(ver, coo, tmp_path):
    res = _errores(ver, coo, tmp_path, _buenas())
    assert res.verde, res.lineas()
    assert res.filas == 3 and res.facturas == 2
    assert "VERDE" in res.veredicto()


@pytest.mark.parametrize(
    ("cambiar", "error"),
    [
        (lambda f: f[0].__setitem__(12, "HOSPITALIZACION"), "regla 1"),
        (lambda f: f[2].__setitem__(15, 0), "regla 2"),
        (lambda f: f[0].__setitem__(9, "TA08 01 TARIFAS"), "regla 4"),
        (lambda f: f[0].__setitem__(10, ""), "regla 3: SLNSERPRO vacío"),
        (lambda f: f[0].__setitem__(10, "999999"), "regla 3: SLNSERPRO no existe"),
        (lambda f: f[0].__setitem__(13, 400000), "mayor al valor del servicio"),
        (lambda f: f[2].__setitem__(0, "3"), "CDCONSEC no va 1..N"),
        (lambda f: f[1].__setitem__(0, "2"), "una factura con dos CDCONSEC"),
        (lambda f: f[0].__setitem__(8, "998"), "GENUSUARIO4"),
        (lambda f: f[0].__setitem__(2, "HUS358506"), "CRNCXC no es HUS + 10"),
        (lambda f: f[0].__setitem__(13, 0), "CROVALOBJ vacío, cero o negativo"),
    ],
)
def test_cada_defecto_sale_rojo(ver, coo, tmp_path, cambiar, error):
    filas = _buenas()
    cambiar(filas)
    res = _errores(ver, coo, tmp_path, filas)
    assert not res.verde
    assert any(error in tipo for tipo in res.errores), res.lineas()
    assert "NO LO SUBA" in res.veredicto()


def test_consecutivo_como_numero_no_es_el_formato_del_modelo(ver, coo, tmp_path):
    filas = _buenas()
    for f in filas:
        f[0] = int(f[0])
    res = _errores(ver, coo, tmp_path, filas)
    assert any("CDCONSEC: tipo de dato" in t for t in res.errores)


def test_el_saldo_de_la_factura_es_tope(ver, coo, tmp_path):
    ind = _indice(ver)
    ind.saldo["HUS358506"] = 500000
    res = _errores(ver, coo, tmp_path, _buenas(), indice=ind)
    assert any("mayor al saldo" in t for t in res.errores)


def test_dos_glosas_de_codigo_distinto_que_pasan_el_servicio_es_rojo(ver, coo, tmp_path):
    """El mismo estudio glosado por CL0801 y por SO0801, por el valor completo
    cada uno. El 23-11 el verificador lo dejaba pasar («cada glosa cabe»). DGH
    devolvió el lote FAMISANAR del 20-NOV con «El TOTAL de conceptos objetados
    al servicio 031102H (9.488.680,00) es mayor que el valor del servicio»:
    suma los códigos."""
    filas = _buenas()[:2] + [
        _fila("2", F2, "890454", 76988, concepto="CL0801", tipo=2),
        _fila("2", F2, "890454", 76988, concepto="SO0801", tipo=2),
    ]
    res = _errores(ver, coo, tmp_path, filas)
    assert any("TOTAL de los códigos" in t for t in res.errores), res.lineas()
    assert "(CL0801 + SO0801): 153,976 > 76,988" in " ".join(res.lineas())


def test_dos_glosas_de_codigo_distinto_que_caben_entre_las_dos_pasan(ver, coo, tmp_path):
    filas = _buenas()[:2] + [
        _fila("2", F2, "890454", 30000, concepto="CL0801", tipo=2),
        _fila("2", F2, "890454", 46988, concepto="SO0801", tipo=2),
    ]
    res = _errores(ver, coo, tmp_path, filas)
    assert res.verde, res.lineas()


def test_la_misma_glosa_dos_veces_en_un_servicio_sigue_en_rojo(ver, coo, tmp_path):
    filas = _buenas()[:2] + [
        _fila("2", F2, "890454", 76988, concepto="CL0801", tipo=1),
        _fila("2", F2, "890454", 76988, concepto="CL0801", tipo=1),
    ]
    res = _errores(ver, coo, tmp_path, filas)
    assert any("mayor al valor del servicio" in t for t in res.errores), res.lineas()


def test_la_factura_que_no_esta_en_la_base(ver, coo, tmp_path):
    filas = _buenas() + [_fila("3", "HUS0000999999", "890201", 1000)]
    res = _errores(ver, coo, tmp_path, filas)
    assert any("la factura no está en la base DGH" in t for t in res.errores)


def test_sin_base_revisa_lo_demas_y_lo_dice(ver, coo, tmp_path):
    ruta = _objeciones(coo, tmp_path / "OBJECIONES.xlsx", _buenas())
    res = ver.verificar(ruta, None)
    assert res.verde
    assert "sin base DGH no se revisó la regla 3" in res.veredicto()


def test_avisos_que_no_impiden_subir(ver, coo, tmp_path):
    filas = _buenas()
    filas[2][14] = "X" * 4848  # la CL0801 de HUS554153 del 09-10
    filas.append(_fila("2", F2, "37915AV", 1000, concepto="CL0801", tipo=1))
    ind = _indice(ver)
    # Un espacio común al final (el 862802B del 09-10) solo se avisa.
    ind.raros[("HUS362378", "37915AV")] = "'37915AV ': espacio al final"
    res = _errores(ver, coo, tmp_path, filas, indice=ind)
    assert res.verde, res.lineas()
    assert any("4000 caracteres" in t for t in res.avisos)
    assert any("espacio en el borde" in t for t in res.avisos)


def test_el_codigo_que_dgh_no_acepta_es_error(ver, coo, tmp_path):
    # El LOTE 01 del 09-10: DGH rechazó el 37915AV de la HUS362378, que en la
    # base trae espacio duro. Corrido a mano, el verificador lo dejaba en aviso
    # y decía VERDE.
    filas = _buenas()
    filas.append(_fila("2", F2, "37915AV", 1000, concepto="CL0801", tipo=1))
    ind = _indice(ver)
    ind.codigos["HUS362378"].discard("37915AV")
    ind.no_aceptados[("HUS362378", "37915AV")] = "espacio duro"
    res = _errores(ver, coo, tmp_path, filas, indice=ind)
    assert not res.verde
    assert any("DGH no acepta" in t for t in res.errores)


def test_la_misma_factura_en_dos_lotes(ver, coo, tmp_path):
    a = _objeciones(coo, tmp_path / "OBJECIONES LOTE 01.xlsx", _buenas())
    b = _objeciones(coo, tmp_path / "OBJECIONES LOTE 02.xlsx", [_fila("1", F2, "890454", 1)])
    res = ver.verificar_varios([a, b], _indice(ver))
    assert res[0].verde
    assert any("ya va en otro OBJECIONES" in t for t in res[1].errores)


def test_el_modelo_del_auditor_manda_el_formato(ver, coo, tmp_path):
    modelo = _objeciones(coo, tmp_path / "MODELO.xlsx", [_fila("1", F1, "881437", 1)])
    res = _errores(ver, coo, tmp_path, _buenas(), modelo=modelo)
    assert res.verde, res.lineas()


def test_lee_la_base_por_su_cuenta(ver, coo, tmp_path):
    # Para correrlo a mano: arma el índice leyendo la base DGH, con el
    # medicamento que trae el código en CODIGO_MEDICAMENTO y el espacio duro.
    cols = list(coo.COLS_SERVICIOS)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(cols)
    for fact, srv, med, valor in (
        (F1, "881437", None, 348684),
        (F1, "31126F", None, 348685),
        (F2, "890454", None, 76988),
        (F2, "37915AV\xa0", None, 1587222),
        (F2, None, "19932754-3", 4000),
    ):
        fila = [None] * len(cols)
        fila[cols.index("FACTURA")] = fact
        fila[cols.index("SLNSERPRO_SERVICIO")] = srv
        fila[cols.index("CODIGO_MEDICAMENTO")] = med
        fila[cols.index("Vr_SERVICIO")] = valor
        fila[cols.index("SALDO_FACT")] = 9_999_999
        ws.append(fila)
    base = tmp_path / "BASE.xlsx"
    wb.save(base)
    wb.close()

    ind = ver.indice_desde_base(base)

    # El 37915AV con espacio duro no cuenta como código válido (DGH lo rechazó
    # el 09-10): queda entre los que DGH no acepta.
    assert ind.codigos["HUS362378"] == {"890454", "19932754-3"}
    assert ind.valor[("HUS358506", "31126F")] == 348685
    assert ("HUS362378", "37915AV") in ind.no_aceptados

    # Con el archivo de errores de DGH, lo rechazado tampoco cuenta.
    ind = ver.indice_desde_base(base, {("HUS362378", "890454")})
    assert ind.codigos["HUS362378"] == {"19932754-3"}
    assert ("HUS362378", "890454") in ind.no_aceptados


def test_la_consola_lee_los_errores_de_dgh(ver, coo, tmp_path, capsys):
    cols = list(coo.COLS_SERVICIOS)
    wb = openpyxl.Workbook()
    wb.active.append(cols)
    for fact, srv, valor in ((F1, "881437", 348684), (F1, "31126F", 348685), (F2, "890454", 76988)):
        fila = [None] * len(cols)
        fila[cols.index("FACTURA")] = fact
        fila[cols.index("SLNSERPRO_SERVICIO")] = srv
        fila[cols.index("Vr_SERVICIO")] = valor
        fila[cols.index("SALDO_FACT")] = 9_999_999
        wb.active.append(fila)
    base = tmp_path / "BASE.xlsx"
    wb.save(base)
    errores = tmp_path / "ERRORES_LOTE_1.xlsx"
    wb = openpyxl.Workbook()
    wb.active.append(["MensajeValidacion"])
    wb.active.append(
        [
            f"Consecutivo (2), fila (4), cuenta por cobrar ({F2}), servicio (890454): la "
            "cuenta por cobrar no tiene asociado el servicio."
        ]
    )
    wb.save(errores)
    archivo = _objeciones(coo, tmp_path / "OBJECIONES LOTE 01.xlsx", _buenas())

    assert ver.main([str(archivo), "--base", str(base)]) == 0
    assert ver.main([str(archivo), "--base", str(base), "--rechazados", str(errores)]) == 1
    assert "DGH no acepta" in capsys.readouterr().out


def test_la_consola_dice_verde_o_rojo(ver, coo, tmp_path, capsys):
    bueno = _objeciones(coo, tmp_path / "OBJECIONES LOTE 01.xlsx", _buenas())
    assert ver.main([str(bueno)]) == 0
    assert "VERDE: 0 errores" in capsys.readouterr().out
    filas = _buenas()
    filas[0][12] = "HOSPITALIZACION"
    malo = _objeciones(coo, tmp_path / "OBJECIONES LOTE 02.xlsx", filas)
    assert ver.main([str(malo)]) == 1
    assert "ROJO" in capsys.readouterr().out


def test_lo_que_arma_el_consolidado_sale_verde(ver, coo, tmp_path):
    # El consolidado y el verificador hablan el mismo idioma: lo que sale de
    # generar_objeciones con la base pasa la revisión.
    cols = list(coo.COLS_SERVICIOS)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(cols)
    for srv, cups, valor in (("881437", "881437", 348684), ("31126F", "881437", 348685)):
        fila = [None] * len(cols)
        fila[cols.index("FACTURA")] = F1
        fila[cols.index("SLNSERPRO_SERVICIO")] = srv
        fila[cols.index("SLNSERPRO_CUPS")] = cups
        fila[cols.index("Vr_SERVICIO")] = valor
        fila[cols.index("SALDO_FACT")] = 9_999_999
        ws.append(fila)
    base = tmp_path / "BASE.xlsx"
    wb.save(base)
    wb.close()
    _f, cruces = coo.cargar_base_dgh(base, {"HUS358506"})
    glosados = [
        {
            "factura": F1,
            "id_detalle": f"d{i}",
            "codigo_servicio": "881437",
            "descripcion": "ECOGRAFIA",
            "valor_glosado": v,
            "valor_servicio": v,
            "copago": 0,
            "observacion": "TA2901 MAYOR VALOR",
            "conceptos": ["TA"],
            "codigo_mayor": "TA2901",
        }
        for i, v in enumerate((348684, 348685))
    ]
    filas, _nc, _aj = coo.generar_objeciones(glosados, FECHA, cruces)
    ruta = _objeciones(coo, tmp_path / "OBJECIONES.xlsx", filas)

    res = ver.verificar(ruta, ver.indice_desde_cruces(cruces))

    assert res.verde, res.lineas()
    assert res.filas == 2
