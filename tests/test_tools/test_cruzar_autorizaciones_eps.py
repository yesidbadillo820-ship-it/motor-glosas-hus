"""Pruebas de tools/cruzar_autorizaciones_eps.py: el cruce, servicio por servicio, de
las autorizaciones del PDE de NUEVA EPS con las del RIPS (JSON).

Lo pidió Yesid el 24-11-2026. El caso que más le importa: «dan 5 dias de estancia
pero dan 3 dias con un coodigo de autorizacion y dan 2 con otro numero pero en los
rips solo colocan el de un solo codigo». Los textos de PDE siguen la forma real de la
autorización de NUEVA EPS (la imagen que mandó), con los datos del paciente cambiados.
"""

from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest

_RAIZ = Path(__file__).resolve().parents[2]
_MOTOR = _RAIZ / "tools" / "cruzar_autorizaciones_eps.py"


def _cargar():
    spec = importlib.util.spec_from_file_location("cruzar_autorizaciones_eps", _MOTOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Una hoja del PDE como la de la imagen del 24-11-2026, con otro paciente.
_HOJA = """AUTORIZACIÓN DE SERVICIOS
Solicitada el 25/08/2026 07 48 35 No Solicitud NO REPORTADO
Autorizada el {fecha} 07 49 50 No Autorizacion (POS - 13484) P016-{aut}
Impresa el 25/08/2026 07 49 52 Codigo EPS EPS037
Afiliado CC {doc} PEREZ GOMEZ JUAN CARLOS
Edad 80 Fecha Nacimiento 30/04/1946 Tipo afiliado BENEFICIARIO
Direccion Afiliado KR 32 114 04 Departamento SANTANDER 68
Telefono afiliado (7) 3001112233
Solicitado por SUBSIDIADO-E S E HOSPITAL UNIVERSITARIO DE SANTANDER
Nit 900006037 - 4 Codigo 680010079201
Telefono (7) - 607 6912010
Ubicacion del paciente {ubicacion}
Origen ENFERMEDAD GENERAL
Dx Z000 EXAMEN MEDICO GENERAL
CODIGO | CANT | DESCRIPCION
{filas}
Afiliado no cancela ningun valor por concepto de Pago Moderador o Copago"""


def _hoja(aut, filas, doc="1000222333", fecha="25/08/2026", ubicacion="CONSULTA EXTERNA"):
    return _HOJA.format(aut=aut, filas="\n".join(filas), doc=doc, fecha=fecha, ubicacion=ubicacion)


def _texto_pde(mod, *hojas, archivo="PDE_900006037_HUS0000561042.pdf"):
    return f"{archivo}\n" + mod.SEP_HOJA.join(hojas)


def _servicio(cod, aut, cantidad=None, grupo="procedimientos", doc="1000222333"):
    return {"grupo": grupo, "cod": cod, "autoriz": aut, "cantidad": cantidad, "nombre": "",
            "fecha": "", "usuario_tipo": "CC", "usuario_doc": doc, "aut9": _cargar().aut9(aut)}  # fmt: skip


# --------------------------- las facturas ---------------------------------


def test_facturas_de_acepta_las_formas_y_no_repite():
    mod = _cargar()
    textos = ["HUS561042\nHUS562297, hus0000562784; 563031", "HUS561042"]
    assert mod.facturas_de(textos) == ["HUS561042", "HUS562297", "HUS562784", "HUS563031"]


def test_facturas_de_ignora_lo_que_no_es_factura():
    mod = _cargar()
    assert mod.facturas_de(["FACTURAS:", "HUS12", "abc", ""]) == []


def test_la_carpeta_de_salida_lleva_la_fecha():
    mod = _cargar()
    carpeta = mod.carpeta_salida_por_defecto(date(2026, 11, 24))
    assert carpeta.name == "NUEVA EPS AUTORIZACIONES 24-11-2026"


# --------------------------- el PDE, hoja por hoja -------------------------


def test_la_hoja_de_la_imagen_da_su_autorizacion_y_lo_que_autoriza():
    mod = _cargar()
    texto = _texto_pde(mod, _hoja("322000111", ["881332 | 1 | ECOGRAFIA DE VIAS URINARIAS (RIÑONES, VEJIGA Y PROSTATA TRANSABDOMINAL)"]))  # fmt: skip
    regs = mod.leer_autorizaciones_pde(texto)
    assert len(regs) == 1
    r = regs[0]
    assert r["aut"] == "322000111"
    assert r["servicios"] == [
        {"cod": "881332", "cant": 1.0,
         "desc": "ECOGRAFIA DE VIAS URINARIAS (RIÑONES, VEJIGA Y PROSTATA TRANSABDOMINAL)"}
    ]  # fmt: skip
    assert r["doc"] == "1000222333"
    assert r["fecha"] == "25/08/2026"
    assert r["ubicacion"] == "CONSULTA EXTERNA"
    assert r["hojas"] == [1] and r["archivo"] == "PDE_900006037_HUS0000561042.pdf"


def test_no_toma_telefonos_ni_el_diagnostico_como_servicio():
    """Arriba de la tabla hay teléfonos, la dirección, el NIT y el Dx: no son servicios."""
    mod = _cargar()
    regs = mod.leer_autorizaciones_pde(_texto_pde(mod, _hoja("322000111", ["881332 1 ECOGRAFIA"])))
    assert [f["cod"] for f in regs[0]["servicios"]] == ["881332"]


def test_la_tabla_como_la_deja_el_ocr():
    """Sin «|», con «[» y con el «1» de la cantidad leído como «l»."""
    mod = _cargar()
    filas = ["881332 l ECOGRAFIA DE VIAS URINARIAS", "[890201 ] 2 | CONSULTA DE PRIMERA VEZ"]
    regs = mod.leer_autorizaciones_pde(_texto_pde(mod, _hoja("322000111", filas)))
    assert [(f["cod"], f["cant"]) for f in regs[0]["servicios"]] == [
        ("881332", 1.0),
        ("890201", 2.0),
    ]


def test_codigos_con_letras_y_cum():
    mod = _cargar()
    filas = [
        "S12101 | 3 | ESTANCIA GENERAL HABITACION BIPERSONAL",
        "19942234-01 | 10 | ACETAMINOFEN 500 MG",
    ]
    regs = mod.leer_autorizaciones_pde(_texto_pde(mod, _hoja("322000111", filas)))
    assert [(f["cod"], f["cant"]) for f in regs[0]["servicios"]] == [
        ("S12101", 3.0),
        ("19942234-01", 10.0),
    ]


def test_hoja_sin_numero_sigue_a_la_anterior():
    """La tabla que no cabe en la hoja sigue en la próxima, sin el encabezado."""
    mod = _cargar()
    continua = "CODIGO | CANT | DESCRIPCION\n890201 | 1 | CONSULTA DE PRIMERA VEZ"
    regs = mod.leer_autorizaciones_pde(
        _texto_pde(mod, _hoja("322000111", ["881332 | 1 | ECOGRAFIA"]), continua)
    )
    assert len(regs) == 1
    assert [f["cod"] for f in regs[0]["servicios"]] == ["881332", "890201"]
    assert regs[0]["hojas"] == [1, 2]


def test_tabla_sin_numero_y_sin_hoja_anterior_queda_en_blanco():
    mod = _cargar()
    regs = mod.leer_autorizaciones_pde(
        _texto_pde(mod, "CODIGO | CANT | DESCRIPCION\n881332 | 1 | ECOGRAFIA")
    )
    assert len(regs) == 1 and regs[0]["aut"] == "" and regs[0]["servicios"][0]["cod"] == "881332"


def test_dos_autorizaciones_en_la_misma_hoja():
    """Cada renglón va con el número que tiene arriba."""
    mod = _cargar()
    hoja = (
        "No Autorizacion (POS - 13484) P016-322000111\nCODIGO | CANT | DESCRIPCION\n"
        "881332 | 1 | ECOGRAFIA\nNo Autorizacion (POS - 13484) P016-322000222\n"
        "CODIGO | CANT | DESCRIPCION\n890201 | 1 | CONSULTA"
    )
    regs = mod.leer_autorizaciones_pde(_texto_pde(mod, hoja))
    assert {r["aut"]: [f["cod"] for f in r["servicios"]] for r in regs} == {
        "322000111": ["881332"],
        "322000222": ["890201"],
    }


def test_la_hoja_escaneada_dos_veces_no_suma_doble():
    mod = _cargar()
    hoja = _hoja("322000111", ["S12101 | 3 | ESTANCIA"])
    regs = mod.leer_autorizaciones_pde(_texto_pde(mod, hoja, hoja))
    assert len(regs) == 1 and regs[0]["servicios"] == [
        {"cod": "S12101", "cant": 3.0, "desc": "ESTANCIA"}
    ]


def test_las_hojas_de_dos_pdf():
    mod = _cargar()
    texto = mod.SEP_ARCHIVO.join(
        [_texto_pde(mod, _hoja("322000111", ["881332 | 1 | ECO"]), archivo="PDE_A.pdf"),
         _texto_pde(mod, _hoja("322000222", ["890201 | 1 | CONSULTA"]), archivo="PDE_B.pdf")]
    )  # fmt: skip
    regs = mod.leer_autorizaciones_pde(texto)
    assert [(r["archivo"], r["aut"]) for r in regs] == [
        ("PDE_A.pdf", "322000111"),
        ("PDE_B.pdf", "322000222"),
    ]


# --------------------------- números y códigos -----------------------------


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [("P016-322478283", "322478283"), ("322478283", "322478283"), ("(POS - 13484) P016-322478283", "322478283"),
     ("null", ""), ("", ""), ("0", ""), ("1", ""), (None, "")],
)  # fmt: skip
def test_aut9(valor, esperado):
    assert _cargar().aut9(valor) == esperado


def test_mismo_codigo():
    mod = _cargar()
    assert mod.mismo_codigo("881332", "881332")
    assert mod.mismo_codigo("0881332", "881332")
    assert mod.mismo_codigo("19942234-01", "19942234")
    assert mod.mismo_codigo("s12101", "S12101")
    assert not mod.mismo_codigo("881332", "881333")
    assert not mod.mismo_codigo("", "881332")


# --------------------------- el cruce ---------------------------------------


def _registros(mod, *hojas):
    return mod.leer_autorizaciones_pde(_texto_pde(mod, *hojas))


def test_todo_cuadra_no_da_hallazgos():
    mod = _cargar()
    regs = _registros(mod, _hoja("322000111", ["881332 | 1 | ECOGRAFIA"]))
    filas, hallazgos = mod.cruzar([_servicio("881332", "P016-322000111")], regs, True)
    assert hallazgos == [] and filas[0]["estado"] == mod.OK


def test_los_cinco_dias_de_estancia_con_dos_autorizaciones():
    """El caso de Yesid: 3 días con una autorización y 2 con otra, y el RIPS cobra
    los 5 con la primera."""
    mod = _cargar()
    regs = _registros(
        mod,
        _hoja("322000111", ["S12101 | 3 | ESTANCIA GENERAL"], ubicacion="HOSPITALIZACION"),
        _hoja("322000222", ["S12101 | 2 | ESTANCIA GENERAL"], ubicacion="HOSPITALIZACION"),
    )
    servicios = [_servicio("S12101", "322000111", cantidad=5.0, grupo="otrosServicios")]
    filas, hallazgos = mod.cruzar(servicios, regs, True)
    tipos = {h["tipo"]: h for h in hallazgos}
    assert set(tipos) == {mod.CANTIDAD_MAYOR, mod.PDE_SIN_USAR}
    assert filas[0]["estado"] == mod.CANTIDAD_MAYOR and filas[0]["grave"]
    detalle = tipos[mod.CANTIDAD_MAYOR]["detalle"]
    assert "cobra 5 con la 322000111" in detalle and "es por 3" in detalle
    assert "la 322000222 (2), que el RIPS no usa" in detalle
    assert tipos[mod.PDE_SIN_USAR]["aut"] == "322000222"
    assert "El RIPS cobra ese código con 322000111" in tipos[mod.PDE_SIN_USAR]["detalle"]


def test_cinco_renglones_de_un_dia_dan_un_solo_hallazgo():
    mod = _cargar()
    regs = _registros(
        mod,
        _hoja("322000111", ["S12101 | 3 | ESTANCIA"]),
        _hoja("322000222", ["S12101 | 2 | ESTANCIA"]),
    )
    servicios = [
        _servicio("S12101", "322000111", cantidad=1.0, grupo="otrosServicios") for _ in range(5)
    ]
    _filas, hallazgos = mod.cruzar(servicios, regs, True)
    assert [h["tipo"] for h in hallazgos].count(mod.CANTIDAD_MAYOR) == 1


def test_las_dos_autorizaciones_bien_usadas_no_dan_hallazgo():
    mod = _cargar()
    regs = _registros(
        mod,
        _hoja("322000111", ["S12101 | 3 | ESTANCIA"]),
        _hoja("322000222", ["S12101 | 2 | ESTANCIA"]),
    )
    servicios = [_servicio("S12101", "322000111", cantidad=3.0, grupo="otrosServicios"),
                 _servicio("S12101", "322000222", cantidad=2.0, grupo="otrosServicios")]  # fmt: skip
    _filas, hallazgos = mod.cruzar(servicios, regs, True)
    assert hallazgos == []


def test_la_autorizacion_del_rips_no_esta_en_el_pde():
    mod = _cargar()
    regs = _registros(mod, _hoja("322000111", ["881332 | 1 | ECOGRAFIA"]))
    filas, hallazgos = mod.cruzar([_servicio("881332", "322999999")], regs, True)
    assert filas[0]["estado"] == mod.NO_ESTA_EN_PDE and filas[0]["grave"]
    assert "autorizado con la 322000111" in filas[0]["detalle"]
    # y la del PDE queda sin usar
    assert {h["tipo"] for h in hallazgos} == {mod.NO_ESTA_EN_PDE, mod.PDE_SIN_USAR}


def test_la_autorizacion_es_de_otro_servicio():
    mod = _cargar()
    regs = _registros(
        mod,
        _hoja("322000111", ["881332 | 1 | ECOGRAFIA"]),
        _hoja("322000222", ["890201 | 1 | CONSULTA"]),
    )
    servicios = [_servicio("881332", "322000222"), _servicio("890201", "322000111")]
    filas, _h = mod.cruzar(servicios, regs, True)
    assert [f["estado"] for f in filas] == [mod.OTRO_SERVICIO, mod.OTRO_SERVICIO]
    assert "la 322000222 autoriza 890201 x 1" in filas[0]["detalle"]
    assert "Este código está autorizado con la 322000111" in filas[0]["detalle"]


def test_sin_autorizacion_en_el_rips():
    mod = _cargar()
    regs = _registros(mod, _hoja("322000111", ["881332 | 1 | ECOGRAFIA"]))
    servicios = [_servicio("881332", "null"), _servicio("890701", "")]
    filas, _h = mod.cruzar(servicios, regs, True)
    assert [f["estado"] for f in filas] == [mod.SIN_AUT_RIPS, mod.SIN_AUT_RIPS]
    # rojo si el PDE sí la trae para ese código; amarillo si no (urgencias no la necesita)
    assert [f["grave"] for f in filas] == [True, False]


def test_sin_pde_no_da_nada_por_bueno():
    mod = _cargar()
    filas, hallazgos = mod.cruzar([_servicio("881332", "322000111")], [], False)
    assert filas[0]["estado"] == mod.NO_VERIFICABLE and not filas[0]["grave"]
    assert [h["tipo"] for h in hallazgos] == [mod.NO_VERIFICABLE]


def test_la_tabla_que_no_se_leyo_se_dice():
    mod = _cargar()
    regs = _registros(mod, _hoja("322000111", []))
    filas, _h = mod.cruzar([_servicio("881332", "322000111")], regs, True)
    assert filas[0]["estado"] == mod.NO_SE_LEYO_TABLA and not filas[0]["grave"]


def test_el_pde_de_otro_paciente():
    mod = _cargar()
    regs = _registros(mod, _hoja("322000111", ["881332 | 1 | ECO"], doc="1000999888"))
    assert "1000999888" in mod.documento_distinto([_servicio("881332", "322000111")], regs)
    regs = _registros(mod, _hoja("322000111", ["881332 | 1 | ECO"]))
    assert mod.documento_distinto([_servicio("881332", "322000111")], regs) == ""


# --------------------------- lo que el OCR daña -----------------------------
# Las formas salen de lo que el OCR en inglés (el del PC) leyó el 24-11-2026 en la
# imagen que mandó Yesid y en una hoja con la misma forma, escaneada de prueba.


def test_el_codigo_como_lo_deja_el_ocr():
    """La S de S12101 sale como «$», y una cifra del código como l u O."""
    mod = _cargar()
    hoja = "CODIGO CANT DESCRIPCION\n$12101 3 ESTANCIA GENERAL\n88l332 | 1 | ECOGRAFIA\n[89O201 _] [1 ] CONSULTA"
    assert [(f["cod"], f["cant"]) for _p, f in mod.filas_de_tabla(hoja)] == [
        ("S12101", 3.0),
        ("881332", 1.0),
        ("890201", 1.0),
    ]


def test_la_cabecera_aunque_el_ocr_lea_godigo():
    """Con la cabecera hallada, el teléfono de arriba no se toma por un servicio."""
    mod = _cargar()
    hoja = "3001112233 1 TELEFONO AFILIADO\n__.2 GODIGO .. *- || CANT |\n881332 | 1 | ECOGRAFIA"
    assert [f["cod"] for _p, f in mod.filas_de_tabla(hoja)] == ["881332"]


def test_la_fecha_aunque_el_ocr_lea_autonzada():
    mod = _cargar()
    hoja = _hoja("322000111", ["881332 | 1 | ECO"]).replace(
        "Autorizada el 25/08/2026 07 49 50", "Autonzada’él-25/08/2026,07.49'50"
    )
    assert mod.leer_autorizaciones_pde(_texto_pde(mod, hoja))[0]["fecha"] == "25/08/2026"


def _con_numero(linea: str, filas=("881332 | 1 | ECOGRAFIA",)) -> str:
    """La hoja con el renglón de la autorización como lo dejó el OCR."""
    return _hoja("322478283", list(filas)).replace(
        "No Autorizacion (POS - 13484) P016-322478283", linea
    )


@pytest.mark.parametrize(
    "linea",
    [
        'No Autonzacion (POS - 13484) P016="32247B283 18',  # B por 8, y basura detrás
        "No Autonzacion (POS - 13484) P0163:32247828318",  # el resaltador, pegado
        "No Autonzacion (POS - 13484) P01623224782831z",
        "No Autorizacion (POS - 13484) P016-3224 78283",  # partido por el OCR
        "No Autonzacion (POS - 13484) P016-3Z247B2B3",  # con 6 cifras de verdad
    ],
)
def test_el_numero_del_rips_se_halla_aunque_el_ocr_lo_dane(linea):
    mod = _cargar()
    texto = _texto_pde(mod, _con_numero(linea))
    sin_buscar = [r["aut"] for r in mod.leer_autorizaciones_pde(texto)]
    assert "322478283" not in sin_buscar  # leído como siempre, no sale
    regs = mod.leer_autorizaciones_pde(texto, {"322478283"})
    assert [r["aut"] for r in regs] == ["322478283"]  # y lo mal leído se quitó
    assert regs[0]["servicios"][0]["cod"] == "881332" and not regs[0]["directa"]


def test_el_numero_bien_leido_es_lectura_directa():
    mod = _cargar()
    regs = mod.leer_autorizaciones_pde(
        _texto_pde(mod, _hoja("322478283", ["881332 | 1 | ECO"])), {"322478283"}
    )
    assert regs[0]["directa"]


def test_la_autorizacion_seguida_no_se_toma_por_la_del_rips():
    """322478283 (3 días) y 322478284 (2 días): la búsqueda nunca cambia una cifra
    por otra, y el caso de los 5 días sigue saliendo."""
    mod = _cargar()
    texto = _texto_pde(
        mod,
        _hoja("322478283", ["S12101 | 3 | ESTANCIA"]),
        _hoja("322478284", ["S12101 | 2 | ESTANCIA"]),
    )
    regs = mod.leer_autorizaciones_pde(texto, {"322478283"})
    assert [(r["aut"], r["servicios"][0]["cant"]) for r in regs] == [
        ("322478283", 3.0),
        ("322478284", 2.0),
    ]
    servicios = [_servicio("S12101", "322478283", cantidad=5.0, grupo="otrosServicios")]
    _filas, hallazgos = mod.cruzar(servicios, regs, True)
    assert {h["tipo"] for h in hallazgos} == {mod.CANTIDAD_MAYOR, mod.PDE_SIN_USAR}


def test_el_numero_suelto_no_se_toma_si_la_hoja_nombra_otra():
    """En una hoja que ya nombra su autorización, el número del RIPS escrito en
    otra parte (unas observaciones) no se toma por el de esa hoja."""
    mod = _cargar()
    hoja = _hoja("322000222", ["881332 | 1 | ECO"]).replace(
        "Origen ENFERMEDAD GENERAL", "Observaciones continua de 322000111"
    )
    regs = mod.leer_autorizaciones_pde(_texto_pde(mod, hoja), {"322000111"})
    assert [r["aut"] for r in regs] == ["322000222"]


def test_el_numero_suelto_si_la_hoja_no_nombra_ninguna():
    mod = _cargar()
    hoja = _hoja("322000111", ["881332 | 1 | ECO"]).replace(
        "No Autorizacion (POS - 13484) P016-322000111", "N0 Aut0nzaci6n porgeanza 322000111"
    )
    assert [r["aut"] for r in mod.leer_autorizaciones_pde(_texto_pde(mod, hoja))] == [""]
    assert [
        r["aut"] for r in mod.leer_autorizaciones_pde(_texto_pde(mod, hoja), {"322000111"})
    ] == ["322000111"]


# --------------------------- las lecturas de una hoja ----------------------


def test_el_numero_de_una_lectura_y_la_tabla_de_otra():
    """Como la imagen del 24-11: la primera lectura dañó el número pero leyó la
    tabla; la relectura sacó el número y perdió la tabla."""
    mod = _cargar()
    normal = _texto_pde(mod, _con_numero("No Autonzacion (POS - 13484) porgeanza radia"))
    fina = _texto_pde(mod, _con_numero("No Autonzacion (POS - 13484) P016-322478283", filas=()))
    regs = mod.leer_autorizaciones_pde(normal, {"322478283"}, [fina])
    assert [(r["aut"], [f["cod"] for f in r["servicios"]]) for r in regs] == [
        ("322478283", ["881332"])
    ]
    assert regs[0]["relectura"]
    # sin la relectura, la tabla queda sin autorización
    assert [r["aut"] for r in mod.leer_autorizaciones_pde(normal, {"322478283"})] == [""]


def test_las_lecturas_no_se_suman():
    """La misma tabla leída dos veces, un poco distinta, no cuenta doble."""
    mod = _cargar()
    normal = _texto_pde(mod, _hoja("322000111", ["S12101 | 3 | ESTANCIA GENERAL"]))
    fina = _texto_pde(mod, _hoja("322000111", ["S12101 | 3 | ESTANClA GENERAL"]))
    regs = mod.leer_autorizaciones_pde(normal, {"322000111"}, [fina])
    assert [f["cant"] for f in regs[0]["servicios"]] == [3.0] and not regs[0]["relectura"]


def test_con_varias_autorizaciones_no_se_mezclan_lecturas():
    """Si la hoja nombra varias, los renglones de otra lectura no se pegan: no se
    sabría de cuál autorización es cada uno."""
    mod = _cargar()
    dos = (
        "No Autorizacion (POS - 13484) P016-322000111\nCODIGO | CANT | DESCRIPCION\n{a}\n"
        "No Autorizacion (POS - 13484) P016-{b}\nCODIGO | CANT | DESCRIPCION\n{c}"
    )
    normal = _texto_pde(
        mod, dos.format(a="881332 | 1 | ECO", b="porgeanza", c="890201 | 1 | CONSULTA")
    )
    fina = _texto_pde(mod, dos.format(a="", b="322000222", c=""))
    regs = mod.leer_autorizaciones_pde(normal, {"322000111", "322000222"}, [fina])
    assert {r["aut"]: r["servicios"] for r in regs} == {"322000111": [], "322000222": []}


# --------------------------- las parecidas ----------------------------------


@pytest.mark.parametrize(
    ("a", "b", "n"),
    [("322478283", "322478283", 0), ("322478283", "322478288", 1), ("322478283", "32247283", 1),
     ("322478283", "322478291", 2), ("322478283", "247828318", 4)],
)  # fmt: skip
def test_cifras_distintas(a, b, n):
    assert _cargar().cifras_distintas(a, b) == n


def test_la_autorizacion_parecida_va_en_amarillo():
    mod = _cargar()
    regs = _registros(mod, _hoja("322478288", ["881332 | 1 | ECOGRAFIA"]))
    filas, hallazgos = mod.cruzar([_servicio("881332", "322478283")], regs, True)
    assert filas[0]["estado"] == mod.PARECIDA and not filas[0]["grave"]
    assert "se lee la 322478288, que difiere en una cifra" in filas[0]["detalle"]
    assert [h["tipo"] for h in hallazgos] == [mod.PARECIDA]  # y la del PDE no queda «sin usar»


def test_la_parecida_con_mas_cantidad_va_en_rojo():
    mod = _cargar()
    regs = _registros(mod, _hoja("322478288", ["S12101 | 3 | ESTANCIA"]))
    servicios = [_servicio("S12101", "322478283", cantidad=5.0, grupo="otrosServicios")]
    filas, _h = mod.cruzar(servicios, regs, True)
    assert filas[0]["estado"] == mod.CANTIDAD_MAYOR and filas[0]["grave"]
    assert "con la 322478283, que en el PDE se lee 322478288" in filas[0]["detalle"]
    assert "es por 3" in filas[0]["detalle"]


def test_la_parecida_de_otro_servicio_no_cuenta():
    mod = _cargar()
    regs = _registros(mod, _hoja("322478288", ["890201 | 1 | CONSULTA"]))
    filas, hallazgos = mod.cruzar([_servicio("881332", "322478283")], regs, True)
    assert filas[0]["estado"] == mod.NO_ESTA_EN_PDE and filas[0]["grave"]
    assert "hay una parecida, la 322478288, pero autoriza 890201 x 1" in filas[0]["detalle"]
    assert {h["tipo"] for h in hallazgos} == {mod.NO_ESTA_EN_PDE, mod.PDE_SIN_USAR}


def test_dos_parecidas_no_se_adivina():
    mod = _cargar()
    regs = _registros(
        mod, _hoja("322478288", ["881332 | 1 | ECO"]), _hoja("322478284", ["881332 | 1 | ECO"])
    )
    filas, hallazgos = mod.cruzar([_servicio("881332", "322478283")], regs, True)
    assert filas[0]["estado"] == mod.PARECIDA and "varias parecidas" in filas[0]["detalle"]
    assert [h["aut"] for h in hallazgos if h["tipo"] == mod.PDE_SIN_USAR] == [
        "322478288",
        "322478284",
    ]


def test_la_que_otro_servicio_usa_tal_cual_no_es_parecida():
    """3 días con la 283 y 2 con la 284; el RIPS trae la 283 y, mal digitada, la 285."""
    mod = _cargar()
    regs = _registros(
        mod,
        _hoja("322478283", ["S12101 | 3 | ESTANCIA"]),
        _hoja("322478284", ["S12101 | 2 | ESTANCIA"]),
    )
    servicios = [_servicio("S12101", "322478283", cantidad=3.0, grupo="otrosServicios"),
                 _servicio("S12101", "322478285", cantidad=2.0, grupo="otrosServicios")]  # fmt: skip
    filas, hallazgos = mod.cruzar(servicios, regs, True)
    assert [f["estado"] for f in filas] == [mod.OK, mod.PARECIDA]
    assert "se lee la 322478284" in filas[1]["detalle"]
    assert [h["tipo"] for h in hallazgos] == [mod.PARECIDA]


def test_la_de_los_dos_dias_trae_tambien_otro_servicio():
    """La autorización de los 2 días trae también la ecografía, y el RIPS la usa
    solo para la ecografía: se dice que esos 2 días no se cobran con ella."""
    mod = _cargar()
    regs = _registros(
        mod,
        _hoja("322000111", ["S12101 | 3 | ESTANCIA"]),
        _hoja("322000222", ["S12101 | 2 | ESTANCIA", "881332 | 1 | ECOGRAFIA"]),
    )
    servicios = [_servicio("S12101", "322000111", cantidad=5.0, grupo="otrosServicios"),
                 _servicio("881332", "322000222")]  # fmt: skip
    _filas, hallazgos = mod.cruzar(servicios, regs, True)
    assert [h["tipo"] for h in hallazgos] == [mod.CANTIDAD_MAYOR]
    assert "la 322000222 (2), que el RIPS no usa para este código" in hallazgos[0]["detalle"]


# --------------------------- las formas reales del PDE ----------------------
# Salen de la corrida real del 24-11-2026 (38 facturas). Los datos del paciente
# están cambiados; la forma de cada hoja es la que trajo el PDE.

_HOJA_NUEVA = """Autorizada el:
1
N° Autorización: (POS) 5251-{aut}
Código Eps:
Código:
Código:
Ubicación del paciente:
HOSPITALIZACION
Origen:
ENFERMEDAD GENERAL
Dx:
I679
ENFERMEDAD CEREBROVASCULAR, NO ESPECIFICADA
{cuerpo}
Afiliado No Cancela Ningun Valor por concepto de Pago Moderador o Copago
Autorizador: FULANO DE TAL
Autorización Servicios"""


def _nueva(aut, cuerpo):
    return _HOJA_NUEVA.format(aut=aut, cuerpo=cuerpo)


def _columna(*servicios, estancia_vacia=True):
    """La tabla de la forma nueva: código, cantidad y descripción en renglones."""
    renglones = ["Código", "Cantidad", "Descripción Servicio"]
    for cod, cant, *desc in servicios:
        renglones += [cod, cant, *desc]
    if estancia_vacia:
        renglones.append("Estancia de  día(s) desde el  por   []")
    return "\n".join(renglones)


def _estancia(dias, desde="", cod="129A02"):
    desde = f"(s) desde el {desde}" if desde else ""
    return f"Estancia de {dias} día{desde} por INTERNACIÓN ADULTOS COMPLEJIDAD ALTA HABITACION MÚLTIPLE [{cod}]"


def test_la_tabla_en_columna_de_la_forma_nueva():
    mod = _cargar()
    hoja = _nueva(
        "322071164",
        _columna(
            ("902045", "1", "TIEMPO DE PROTROMBINA [TP]"),
            ("902210", "1", "HEMOGRAMA IV (HEMOGLOBINA HEMATOCRITO RECUENTO DE ERITROCITOS",
             "ERITROCITARIOS LEUCOGRAMA RECUENTO DE PLAQUETAS INDICES PLAQUETARIOS Y",
             "MORFOLOGIA ELECTRONICA E HISTOGRAMA)"),
            ("906606", "2", "ANTIGENO DE CANCER DE TUBO DIGESTIVO [CA 19-9]"),
        ),
    )  # fmt: skip
    filas = [f for _p, f in mod.filas_de_tabla(hoja)]
    assert [(f["cod"], f["cant"]) for f in filas] == [
        ("902045", 1.0),
        ("902210", 1.0),
        ("906606", 2.0),
    ]
    assert filas[1]["desc"].endswith("E HISTOGRAMA)")  # la descripción de tres renglones


def test_la_estancia_en_una_frase():
    mod = _cargar()
    hoja = _nueva("324102465", _estancia(10))
    assert [(f["cod"], f["cant"]) for _p, f in mod.filas_de_tabla(hoja)] == [("129A02", 10.0)]
    # «día(s) desde el …» y el corchete sin cerrar, como venía en una hoja
    hoja = _nueva("323533681", _estancia(1, "02/09/2026").rstrip("]"))
    assert [(f["cod"], f["cant"]) for _p, f in mod.filas_de_tabla(hoja)] == [("129A02", 1.0)]
    # la frase vacía que trae la forma nueva debajo de la tabla no es un servicio
    assert mod.filas_de_tabla(_nueva("1", "Estancia de  día(s) desde el  por   []")) == []


def test_los_dias_de_estancia_partidos_como_en_la_corrida_real():
    """HUS568173: el PDE da 1 día con una autorización y 5 con otra; el RIPS cobra
    los 6 con la primera."""
    mod = _cargar()
    regs = mod.leer_autorizaciones_pde(
        _texto_pde(
            mod, _nueva("324990259", _estancia(1, "14/09/2026")), _nueva("325560014", _estancia(5))
        )
    )
    servicios = [_servicio("129A02", "324990259", cantidad=6.0, grupo="otrosServicios")]
    filas, hallazgos = mod.cruzar(servicios, regs, True)
    assert filas[0]["estado"] == mod.CANTIDAD_MAYOR
    assert (
        "El RIPS cobra 6 con la 324990259, y en el PDE esa autorización es por 1"
        in filas[0]["detalle"]
    )
    assert "la 325560014 (5), que el RIPS no usa" in filas[0]["detalle"]
    assert {h["tipo"] for h in hallazgos} == {mod.CANTIDAD_MAYOR, mod.PDE_SIN_USAR}


def test_la_misma_autorizacion_impresa_tres_veces_no_suma_dias():
    """HUS567320 traía la misma hoja de 1 día tres veces: sigue siendo 1 día."""
    mod = _cargar()
    hoja = _nueva("323533681", _estancia(1, "02/09/2026"))
    regs = mod.leer_autorizaciones_pde(_texto_pde(mod, hoja, hoja, hoja))
    assert [(f["cod"], f["cant"]) for f in regs[0]["servicios"]] == [("129A02", 1.0)]
    servicios = [_servicio("129A02", "323533681", cantidad=2.0, grupo="otrosServicios")]
    filas, _h = mod.cruzar(servicios, regs, True)
    assert filas[0]["estado"] == mod.CANTIDAD_MAYOR and "es por 1" in filas[0]["detalle"]


def test_sin_encabezado_no_se_lee_la_tabla_desde_arriba():
    """Leída desde arriba, tomaba el NIT del hospital por un servicio («900006037 × 4»)."""
    mod = _cargar()
    hoja = "900006037 - 4 Codigo 680010079201\nRemitido a HOSPITAL\n$101.500 Fecha factura:\n881332 1 ECOGRAFIA"
    assert mod.filas_de_tabla(hoja) == []


def test_ni_el_nit_ni_el_telefono_ni_la_eps_son_servicios():
    mod = _cargar()
    hoja = "CODIGO | CANT | DESCRIPCION\n900006037 | 4 | Codigo 680010079201\n6912010 | 1 | TELEFONO\n881332 | 1 | ECOGRAFIA"
    assert [f["cod"] for _p, f in mod.filas_de_tabla(hoja)] == ["881332"]


def test_la_tabla_que_va_antes_del_titulo():
    """En la capa de texto que deja la aplicación de escaneo, la tabla sale arriba
    y el formulario debajo (HUS569430): la tabla termina en el título, y «EPS037»
    (el código de la EPS) no es un servicio."""
    mod = _cargar()
    hoja = (
        "Do K295\nGASTRITIS CRONICA, NO ESPECIFICADA\nCONGO\nCANT'1\nDESCRIPCION\nE9224,\n1\n"
        "CONSU[ TA\nPRIMERA VEZ POR ESPFCIAI IOTA EN GASTROENTEROLOGIA PEDIATRICA\nt/\n"
        "AUIVRIZACICIN DE SERVICIOS\nNo. Solicitud:\nNO REPORTADO\n"
        "No. Autorización: (POS - 5014) P082 • 311717241\nCódigo EPS:\nEPS037\nnueva\n"
        "Solicitada el: 06/05/2026 14:27:02"
    )
    filas = [f for _p, f in mod.filas_de_tabla(hoja)]
    assert [f["cod"] for f in filas] == ["E9224"]
    assert "AUIVRIZACICIN" not in filas[0]["desc"]
    # y el servicio se reconoce por su descripción, aunque el código salió dañado
    regs = mod.leer_autorizaciones_pde(_texto_pde(mod, hoja))
    filas_rips, hallazgos = mod.cruzar([_servicio("890247", "311717241")], regs, True)
    assert filas_rips[0]["estado"] == mod.OK and hallazgos == []
    assert regs[0]["servicios"][0]["reconocido"] == "890247"


def test_solo_numeros_de_nueve_cifras():
    """«438101» era un CUPS en el nombre de un archivo, no una autorización."""
    mod = _cargar()
    assert mod.menciones_de("7.18 autorizacion 438101_323819466.pdf") == []


def test_la_hoja_con_etiqueta_y_sin_numero_es_otra_autorizacion():
    mod = _cargar()
    otra = _nueva("", _columna(("890201", "1", "CONSULTA DE PRIMERA VEZ"))).replace(
        "N° Autorización: (POS) 5251-", "N° Autorización:"
    )
    regs = mod.leer_autorizaciones_pde(
        _texto_pde(mod, _nueva("322000111", _columna(("881332", "1", "ECOGRAFIA"))), otra)
    )
    assert [(r["aut"], [f["cod"] for f in r["servicios"]]) for r in regs] == [
        ("322000111", ["881332"]),
        ("", ["890201"]),
    ]


# --------------------------- reconocer por la descripción --------------------


def test_el_codigo_mal_leido_se_reconoce_por_la_descripcion():
    """HUS562297: el OCR leyó «820344» y la descripción es la del 890344."""
    mod = _cargar()
    regs = _registros(
        mod,
        _hoja(
            "317272884",
            ["820344} 1 CONSULTA DE CONTROL O DE SEGUIMIENTO POR ESPECIAUSTAENENDOCRINOLOGIA"],
        ),
    )
    filas, hallazgos = mod.cruzar([_servicio("890344", "317272884")], regs, True)
    assert filas[0]["estado"] == mod.OK and hallazgos == []
    assert regs[0]["servicios"][0]["reconocido"] == "890344"


# El caso de HUS601528 (16-12-2026, primer envío real del robot de radicación,
# ENV-241710), con otro número de autorización: una palomita a mano sobre el «89»
# de 891509 hizo que el OCR leyera «1509». El RIPS cobra el 891509 dos veces y el
# 930860 dos veces, y la autorización da 2 de cada uno.
_PALOMITA = [
    "1509 | 2 | NEUROCONDUCCION (CADA NERVIO)",
    "930860 | 2 | ELECTROMIOGRAFIA EN CADA EXTREMIDAD (UNO O MAS MUSCULOS)",
]
_COBRADOS = ["891509", "891509", "930860", "930860"]


def test_la_palomita_sobre_el_codigo_no_lo_vuelve_otro_servicio():
    mod = _cargar()
    assert mod.catalogos_que_faltan() == []
    regs = _registros(mod, _hoja("700000001", _PALOMITA))
    filas, hallazgos = mod.cruzar([_servicio(c, "700000001") for c in _COBRADOS], regs, True)
    assert [f["estado"] for f in filas] == [mod.OK] * 4 and hallazgos == []
    assert regs[0]["servicios"][0]["reconocido"] == "891509"


def test_sin_el_catalogo_la_palomita_sale_de_otro_servicio(monkeypatch):
    """Lo que pasó en el PC de NUEVA EPS: el ZIP del robot no llevaba el catálogo.
    Por eso el robot avisa si falta, y el lanzador no arranca sin él."""
    mod = _cargar()
    monkeypatch.setattr(mod, "_catalogo", lambda: {})
    monkeypatch.setattr(mod, "_hermanos", lambda: {})
    regs = _registros(mod, _hoja("700000001", _PALOMITA))
    filas, _h = mod.cruzar([_servicio(c, "700000001") for c in _COBRADOS], regs, True)
    assert [f["estado"] for f in filas][:2] == [mod.OTRO_SERVICIO] * 2


def test_el_catalogo_se_busca_tambien_al_lado_del_modulo(tmp_path, monkeypatch):
    """En la carpeta del robot (el ZIP) no hay app/data: los .gz van junto a los .py."""
    mod = _cargar()
    monkeypatch.setattr(mod, "__file__", str(tmp_path / "robot" / "cruzar_autorizaciones_eps.py"))
    faltan = [archivo for archivo, _r, _c in mod._CATALOGOS]
    assert mod.catalogos_que_faltan() == faltan
    (tmp_path / "robot").mkdir()
    for archivo in faltan:
        (tmp_path / "robot" / archivo).write_bytes((_RAIZ / "app" / "data" / archivo).read_bytes())
    assert mod.catalogos_que_faltan() == []
    assert mod._catalogo()["891509"] == ("NEUROCONDUCCIONCADANERVIO",)


def test_no_confunde_endocrinologia_con_la_pediatrica():
    mod = _cargar()
    hoja = _hoja(
        "321989902",
        [
            "880000 | 1 | CONSULTA DE CONTROL O DE SEGUIMIENTO POR ESPECIALISTA EN ENDOCRINOLOGIA PEDIATRICA"
        ],
    )
    filas, _h = mod.cruzar([_servicio("890344", "321989902")], _registros(mod, hoja), True)
    assert filas[0]["estado"] == mod.OTRO_SERVICIO  # el RIPS cobra la de adultos
    filas, _h = mod.cruzar([_servicio("890345", "321989902")], _registros(mod, hoja), True)
    assert filas[0]["estado"] == mod.OK


def test_no_confunde_pediatria_con_psiquiatria():
    mod = _cargar()
    hoja = _hoja(
        "324181874", ["8402B3 | 1 | CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN PEDIATRIA"]
    )
    filas, _h = mod.cruzar([_servicio("890284", "324181874")], _registros(mod, hoja), True)
    assert filas[0]["estado"] == mod.OTRO_SERVICIO  # psiquiatría no es pediatría
    filas, _h = mod.cruzar([_servicio("890283", "324181874")], _registros(mod, hoja), True)
    assert filas[0]["estado"] == mod.OK


def test_reconocido_por_la_descripcion_sin_la_cantidad():
    """HUS571843: el OCR dañó el código y la cantidad («aarti 7»), no la descripción."""
    mod = _cargar()
    hoja = (
        "No. Autorizacion (POS - 13484) P016-320447079\nOrigen: ENFERMEDAD GENERAL\n"
        "[Eo eObIGO ICANT) BAECS DESCRIPCION\naarti 7 ECOGRAFIA PELVICA GNECOLOGICA TRANSVAGINAL\n"
        "Afiliado no cancela ningun valor por concepto de Pago Moderador o Copago"
    )
    filas, hallazgos = mod.cruzar([_servicio("881401", "320447079")], _registros(mod, hoja), True)
    assert filas[0]["estado"] == mod.OK and hallazgos == []
    # si el RIPS cobra más de uno, no se puede dar por bueno
    servicios = [_servicio("881401", "320447079", cantidad=4.0)]
    filas, _h = mod.cruzar(servicios, _registros(mod, hoja), True)
    assert filas[0]["estado"] == mod.CANTIDAD_SIN_LEER and not filas[0]["grave"]


# --------------------------- lo que no va en rojo ----------------------------


def test_el_insumo_con_la_autorizacion_del_procedimiento_va_en_amarillo():
    """HUS564073: el catéter y la jeringa cobrados con la autorización de la
    resonancia. Un procedimiento con esa autorización sí va en rojo."""
    mod = _cargar()
    regs = _registros(
        mod, _nueva("321607870", _columna(("883101", "1", "RESONANCIA MAGNETICA DE CEREBRO")))
    )
    servicios = [_servicio("883101", "321607870"),
                 _servicio("FMQ0114", "321607870", grupo="otrosServicios"),
                 _servicio("890201", "321607870")]  # fmt: skip
    filas, _h = mod.cruzar(servicios, regs, True)
    assert [(f["estado"], f["grave"]) for f in filas] == [
        (mod.OK, False),
        (mod.INSUMO_CON_OTRA, False),
        (mod.OTRO_SERVICIO, True),
    ]


def test_sin_autorizacion_y_el_pde_tampoco_no_es_hallazgo():
    """Lo de adentro de una hospitalización va sin autorización: se cuenta aparte."""
    mod = _cargar()
    regs = _registros(mod, _nueva("324102465", _estancia(10)))
    servicios = [_servicio("129A02", "324102465", cantidad=10.0, grupo="otrosServicios"),
                 _servicio("902045", "null"), _servicio("129A02", "null", grupo="otrosServicios")]  # fmt: skip
    filas, hallazgos = mod.cruzar(servicios, regs, True)
    assert [f["estado"] for f in filas] == [mod.OK, mod.SIN_AUT_RIPS, mod.SIN_AUT_RIPS]
    assert [f["grave"] for f in filas] == [False, False, True]
    assert [(h["tipo"], h["cod"]) for h in hallazgos] == [(mod.SIN_AUT_RIPS, "129A02")]


def test_la_misma_autorizacion_leida_distinto_en_otra_hoja():
    """HUS568411: 322899061 en una hoja escaneada y 322891061 en el RIPS y en la
    otra hoja. Una cifra en medio y el final igual: es el OCR, no otra."""
    mod = _cargar()
    regs = _registros(
        mod, _hoja("322891061", ["871121 | 1 | RADIOGRAFIA DE TORAX"]), _hoja("322899061", [])
    )
    _f, hallazgos = mod.cruzar([_servicio("871121", "322891061")], regs, True)
    assert [(h["tipo"], h["grave"]) for h in hallazgos] == [(mod.PARECIDA, False)]


def test_dos_autorizaciones_seguidas_no_son_la_misma():
    """HUS575921: 327461309 y 327461310 cambian al final: son dos autorizaciones,
    y la que el RIPS no usa va en rojo."""
    mod = _cargar()
    regs = _registros(
        mod,
        _nueva(
            "327461309",
            "Estancia de 2 día por INTERNACION EN UNIDAD DE CUIDADO INTENSIVO NEONATAL [108A01]",
        ),
        _nueva(
            "327461310",
            "Estancia de 3 día por INTERNACION EN UNIDAD DE CUIDADO BASICO NEONATAL [120B01]",
        ),
    )
    servicios = [_servicio("120B01", "327461309", cantidad=3.0, grupo="otrosServicios")]
    filas, hallazgos = mod.cruzar(servicios, regs, True)
    assert filas[0]["estado"] == mod.OTRO_SERVICIO
    assert "Este código está autorizado con la 327461310" in filas[0]["detalle"]
    assert (mod.PDE_SIN_USAR, "327461310") in {(h["tipo"], h["aut"]) for h in hallazgos}


# ------------- lo que mostró la corrida oficial del 24-11-2026 --------------


def test_los_renglones_repetidos_suman_su_cantidad_en_el_hallazgo():
    """HUS565621: cuatro renglones de 869501 de a 1 con la misma autorización, y en el
    PDE la cantidad ilegible. El hallazgo va una vez, con 4 al lado de «El RIPS cobra
    4», no con 1."""
    mod = _cargar()
    # Así lo dejó el OCR: la cantidad ilegible, y el servicio se reconoce por su
    # descripción.
    regs = _registros(
        mod,
        _hoja("321933421", ["869501 js ~ CURAGION DE LESION EN PIEL O TEJIDO CELULAR SUBCUTANEO"]),
    )
    servicios = [_servicio("869501", "321933421", cantidad=1.0) for _ in range(4)]
    _f, hallazgos = mod.cruzar(servicios, regs, True)
    assert [(h["tipo"], h["cant"]) for h in hallazgos] == [(mod.CANTIDAD_SIN_LEER, 4.0)]
    assert "El RIPS cobra 4 con la 321933421" in hallazgos[0]["detalle"]


def test_los_dias_cobrados_de_a_uno_suman_en_el_hallazgo():
    """Cinco renglones de un día de estancia: un solo hallazgo, por los 5 días."""
    mod = _cargar()
    regs = _registros(
        mod,
        _hoja("322000111", ["S12101 | 3 | ESTANCIA"]),
        _hoja("322000222", ["S12101 | 2 | ESTANCIA"]),
    )
    servicios = [
        _servicio("S12101", "322000111", cantidad=1.0, grupo="otrosServicios") for _ in range(5)
    ]
    _f, hallazgos = mod.cruzar(servicios, regs, True)
    mayor = [h for h in hallazgos if h["tipo"] == mod.CANTIDAD_MAYOR]
    assert [h["cant"] for h in mayor] == [5.0]
    assert "cobra 5 con la 322000111" in mayor[0]["detalle"]


def test_la_autorizacion_sin_tabla_leida_no_dice_cero():
    """HUS568411: la autorización leída distinto en otra hoja no trae tabla. Su
    cantidad va vacía; un 0 diría que no autoriza nada."""
    mod = _cargar()
    regs = _registros(
        mod, _hoja("322891061", ["871121 | 1 | RADIOGRAFIA DE TORAX"]), _hoja("322899061", [])
    )
    _f, hallazgos = mod.cruzar([_servicio("871121", "322891061")], regs, True)
    assert [(h["tipo"], h["cant"]) for h in hallazgos] == [(mod.PARECIDA, None)]


def test_dice_por_que_no_se_pudo_verificar():
    mod = _cargar()
    filas, hallazgos = mod.cruzar([_servicio("129A02", "327605783")], [], False)
    assert filas[0]["detalle"] == hallazgos[0]["detalle"] == mod.SIN_PDE_LEIDO
    filas, hallazgos = mod.cruzar([_servicio("129A02", "327605783")], [], False, mod.SOLO_SOLICITUD)
    assert filas[0]["estado"] == mod.NO_VERIFICABLE and not filas[0]["grave"]
    assert filas[0]["detalle"] == hallazgos[0]["detalle"] == mod.SOLO_SOLICITUD


# --------------------------- la corrida entera ------------------------------


def _pdf(ruta: Path, hojas: list[str]) -> None:
    import fitz

    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    for texto in hojas:
        page = doc.new_page()
        page.insert_text((30, 40), texto, fontsize=7)
    doc.save(str(ruta))
    doc.close()


def _rips(ruta: Path, factura: str, otros=(), procedimientos=()) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    datos = {
        "numDocumentoIdObligado": "900006037",
        "numFactura": factura,
        "usuarios": [
            {"tipoDocumentoIdentificacion": "CC", "numDocumentoIdentificacion": "1000222333",
             "servicios": {
                 "procedimientos": [{"codProcedimiento": c, "numAutorizacion": a, "vrServicio": 1000}
                                    for c, a in procedimientos],
                 "otrosServicios": [{"codTecnologiaSalud": c, "nomTecnologiaSalud": "ESTANCIA",
                                     "cantidadOS": n, "numAutorizacion": a, "vrServicio": 1000}
                                    for c, n, a in otros],
             }}
        ],
    }  # fmt: skip
    ruta.write_text(json.dumps(datos), encoding="utf-8")


@pytest.fixture
def radicacion(tmp_path):
    """La carpeta de radicación con la forma real: mes, día, ESCANEO, EPS y envío."""
    pytest.importorskip("fitz")
    base = tmp_path / "radicacion_2026"
    envio = (
        base
        / "10. OCTUBRE 2026 - SOPORTES RADICACION"
        / "1. 01 FACTURACION"
        / "ESCANEO"
        / "NUEVA EPS"
    )
    # 1) los 5 días de estancia con dos autorizaciones y el RIPS con una
    env = envio / "ENV-240001"
    _pdf(env / "PDE_900006037_HUS0000561042.pdf",
         [_hoja("322000111", ["S12101 | 3 | ESTANCIA GENERAL"]), _hoja("322000222", ["S12101 | 2 | ESTANCIA GENERAL"])])  # fmt: skip
    _rips(env / "Rips_HUS0000561042.json", "HUS561042", otros=[("S12101", 5, "322000111")])
    # 2) todo cuadra
    env = envio / "ENV-240002"
    _pdf(env / "PDE_900006037_HUS0000562297.pdf", [_hoja("322000333", ["881332 | 1 | ECOGRAFIA"])])
    _rips(
        env / "Rips_HUS0000562297.json", "HUS562297", procedimientos=[("881332", "P016-322000333")]
    )
    # 3) sin PDE
    _rips(
        envio / "ENV-240003" / "Rips_HUS0000562784.json",
        "HUS562784",
        procedimientos=[("881332", "322000444")],
    )
    return base


def _leer_excel(ruta: Path) -> dict[str, list[list]]:
    from openpyxl import load_workbook

    wb = load_workbook(ruta)
    return {ws.title: [list(fila) for fila in ws.iter_rows(values_only=True)] for ws in wb}


def test_la_corrida_entera_deja_el_excel(radicacion, tmp_path):
    mod = _cargar()
    facturas = ["HUS561042", "HUS562297", "HUS562784", "HUS575921"]
    salida = mod.correr(
        facturas, radicacion, tmp_path / "salida", trabajadores=1, hoy=date(2026, 11, 24)
    )
    assert salida.name == "CRUCE_AUTORIZACIONES_NUEVA_EPS_24112026.xlsx"
    hojas = _leer_excel(salida)
    assert list(hojas) == ["RESUMEN", "HALLAZGOS", "SERVICIOS RIPS", "AUTORIZACIONES PDE", "LEEME"]
    estado = {fila[0]: fila[1] for fila in hojas["RESUMEN"][1:]}
    assert estado == {
        "HUS561042": "CON HALLAZGOS",
        "HUS562297": mod.OK,
        "HUS562784": mod.NO_VERIFICABLE,
        "HUS575921": "NO SE HALLÓ EN LA RADICACIÓN",
    }
    hallazgos = [(f[0], f[1]) for f in hojas["HALLAZGOS"][1:]]
    assert ("HUS561042", mod.CANTIDAD_MAYOR) in hallazgos
    assert ("HUS561042", mod.PDE_SIN_USAR) in hallazgos
    assert not [h for h in hallazgos if h[0] == "HUS562297"]
    # de qué hoja del PDE salió cada autorización
    pde = [(f[0], f[2], f[3], f[7], f[8], f[10]) for f in hojas["AUTORIZACIONES PDE"][1:]]
    assert ("HUS561042", "1", "322000111", "S12101", "3", "sí") in pde
    assert ("HUS561042", "2", "322000222", "S12101", "2", "NO") in pde


def test_la_segunda_corrida_no_vuelve_a_leer_los_pde(radicacion, tmp_path, monkeypatch):
    mod = _cargar()
    salida = tmp_path / "salida"
    leidos = []
    original = mod._texto_hojas
    monkeypatch.setattr(
        mod, "_texto_hojas", lambda pdfs, *a, **k: leidos.append(pdfs) or original(pdfs, *a, **k)
    )
    mod.correr(["HUS561042", "HUS562297"], radicacion, salida, trabajadores=1)
    assert len(leidos) == 2  # la primera vez sí lee los dos PDE
    assert (salida / mod.NOMBRE_CACHE).is_file()
    leidos.clear()
    mod.correr(["HUS561042", "HUS562297"], radicacion, salida, trabajadores=1)
    assert leidos == []  # la segunda los toma de lo ya leído


def test_el_cruce_lee_el_rips_en_txt(radicacion, tmp_path):
    """NE-18 (16-12-2026): el RIPS de la muestra venía en .txt con el JSON adentro."""
    mod = _cargar()
    env = next(radicacion.rglob("ENV-240002"))
    json_ = env / "Rips_HUS0000562297.json"
    json_.rename(json_.with_suffix(".txt"))
    salida = mod.correr(["HUS562297"], radicacion, tmp_path / "salida", trabajadores=1)
    estado = {fila[0]: fila[1] for fila in _leer_excel(salida)["RESUMEN"][1:]}
    assert estado == {"HUS562297": mod.OK}


def test_main_sin_facturas_o_sin_carpeta(tmp_path, capsys):
    mod = _cargar()
    assert mod.main(["--base", str(tmp_path)]) == 2
    assert "No recibí ninguna factura" in capsys.readouterr().out
    assert mod.main(["--facturas", "HUS561042", "--base", str(tmp_path / "no_existe")]) == 2
    assert "No encuentro la carpeta" in capsys.readouterr().out


def test_main_con_lista(radicacion, tmp_path):
    mod = _cargar()
    lista = tmp_path / "facturas.txt"
    lista.write_text("HUS562297\n", encoding="utf-8")
    salida = tmp_path / "salida"
    assert (
        mod.main(
            [
                "--lista",
                str(lista),
                "--base",
                str(radicacion),
                "--salida",
                str(salida),
                "--trabajadores",
                "1",
            ]
        )
        == 0
    )
    assert list(salida.glob("CRUCE_AUTORIZACIONES_NUEVA_EPS_*.xlsx"))


def _envio(base: Path) -> Path:
    return (
        base
        / "10. OCTUBRE 2026 - SOPORTES RADICACION"
        / "1. 01 FACTURACION"
        / "ESCANEO"
        / "NUEVA EPS"
    )


def _dos_facturas(base: Path) -> None:
    """HUS561042: todo cuadra. HUS562297: el RIPS trae 322000448 y el PDE 322000444."""
    env = _envio(base) / "ENV-1"
    _pdf(env / "PDE_900006037_HUS0000561042.pdf", [_hoja("322000333", ["881332 | 1 | ECOGRAFIA"])])
    _rips(env / "Rips_HUS0000561042.json", "HUS561042", procedimientos=[("881332", "322000333")])
    env = _envio(base) / "ENV-2"
    _pdf(env / "PDE_900006037_HUS0000562297.pdf", [_hoja("322000444", ["881332 | 1 | ECOGRAFIA"])])
    _rips(env / "Rips_HUS0000562297.json", "HUS562297", procedimientos=[("881332", "322000448")])


def _contar_lecturas(mod, monkeypatch) -> list[tuple[str, str]]:
    lecturas: list[tuple[str, str]] = []
    original = mod._texto_hojas

    def contar(pdfs, *a, **k):
        factura = "HUS561042" if "561042" in pdfs[0].name else "HUS562297"
        lecturas.append((factura, k.get("lectura", "NORMAL")))
        return original(pdfs, *a, **k)

    monkeypatch.setattr(mod, "_texto_hojas", contar)
    return lecturas


def test_la_relectura_solo_va_donde_falta_algo(tmp_path, monkeypatch):
    """Solo el PDE donde no salió el número del RIPS se relee, de las otras dos formas."""
    pytest.importorskip("fitz")
    mod = _cargar()
    base = tmp_path / "radicacion_2026"
    _dos_facturas(base)
    lecturas = _contar_lecturas(mod, monkeypatch)
    salida = mod.correr(["HUS561042", "HUS562297"], base, tmp_path / "salida", trabajadores=1)
    assert sorted(lecturas) == [
        ("HUS561042", "NORMAL"),
        ("HUS562297", "AUTO"),
        ("HUS562297", "FINA"),
        ("HUS562297", "NORMAL"),
    ]
    hallazgos = _leer_excel(salida)["HALLAZGOS"][1:]
    assert [(f[0], f[1]) for f in hallazgos] == [("HUS562297", mod.PARECIDA)]


def test_sin_relectura_no_relee(tmp_path, monkeypatch):
    pytest.importorskip("fitz")
    mod = _cargar()
    base = tmp_path / "radicacion_2026"
    _dos_facturas(base)
    lecturas = _contar_lecturas(mod, monkeypatch)
    argv = ["--facturas", "HUS562297", "--base", str(base), "--salida", str(tmp_path / "s")]
    assert mod.main([*argv, "--trabajadores", "1", "--sin-relectura"]) == 0
    assert lecturas == [("HUS562297", "NORMAL")]


# La solicitud con que el hospital pide la autorización (HUS575718, 24-11-2026): el
# PDE traía dos de estas y los correos a NUEVA EPS, pero no la respuesta.
_SOLICITUD = """SOLICITUD DE AUTORIZACIÓN DE SERVICIOS DE SALUD
No. Solicitud 4455
Ubicacion del Paciente al momento de la Solicitud de Autorización HOSPITALIZACION
AUTORIZACION POR SERVICIOS DE ESTANCIA DEL 08/10/2026 AL 14/10/2026
Codigo CUPS Cantidad Descripcion
129A02 1 INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE"""


def test_el_pde_con_solo_la_solicitud_lo_dice(tmp_path):
    """Sin ninguna autorización leída, la nota dice si el PDE trae solo la solicitud
    del hospital, y si no la trae, lo de siempre (escaneo borroso)."""
    pytest.importorskip("fitz")
    mod = _cargar()
    base = tmp_path / "radicacion_2026"
    env = _envio(base) / "ENV-1"
    _pdf(env / "PDE_900006037_HUS0000575718.pdf", [_SOLICITUD])
    _rips(env / "Rips_HUS0000575718.json", "HUS575718", otros=[("129A02", 1, "327605783")])
    env = _envio(base) / "ENV-2"
    _pdf(env / "PDE_900006037_HUS0000562297.pdf", ["UNA HOJA SIN NADA LEGIBLE"])
    _rips(env / "Rips_HUS0000562297.json", "HUS562297", procedimientos=[("881332", "322000444")])
    salida = mod.correr(["HUS575718", "HUS562297"], base, tmp_path / "salida", trabajadores=1)
    hojas = _leer_excel(salida)
    notas = {f[0]: f[11] for f in hojas["RESUMEN"][1:]}
    assert {f[0]: f[1] for f in hojas["RESUMEN"][1:]} == dict.fromkeys(notas, mod.NO_VERIFICABLE)
    assert "trae la solicitud de autorización del hospital" in notas["HUS575718"]
    assert "escaneo borroso" not in notas["HUS575718"]
    assert "ninguna hoja del PDE trae el número del RIPS (327605783)" in notas["HUS575718"]
    assert "escaneo borroso" in notas["HUS562297"]
    detalle = {f[0]: f[7] for f in hojas["HALLAZGOS"][1:]}
    assert detalle == {"HUS575718": mod.SOLO_SOLICITUD, "HUS562297": mod.SIN_PDE_LEIDO}


def _escanear(ruta: Path, autorizaciones) -> None:
    """Hojas con la forma del PDE (rayas de tabla, letra pequeña, la cantidad en
    su cajita), pasadas a imagen a 200 dpi como salen del escáner: el PDF queda
    sin texto y solo se lee con OCR."""
    import fitz

    doc = fitz.open()
    for aut, filas in autorizaciones:
        pg = doc.new_page(width=612, height=792)

        def t(x, y, texto, tam=9, pg=pg):
            pg.insert_text((x, y), texto, fontsize=tam, fontname="helv")

        t(230, 120, "AUTORIZACION DE SERVICIOS", 12)
        t(60, 172, "Autorizada el 25/08/2026 07 49 50")
        t(300, 172, f"No Autorizacion   (POS - 13484) P016-{aut}")
        t(60, 200, "Afiliado  CC 1000222333     PEREZ GOMEZ JUAN CARLOS", 10)
        t(60, 272, "Nit 900006037 - 4          Codigo 680010079201")
        t(60, 330, "Ubicacion del paciente   HOSPITALIZACION")
        y = 400
        pg.draw_rect(fitz.Rect(60, y, 560, y + 10), width=0.8)
        pg.draw_line((150, y), (150, y + 10), width=0.8)
        pg.draw_line((185, y), (185, y + 10), width=0.8)
        for x, palabra in ((80, "CODIGO"), (156, "CANT"), (330, "DESCRIPCION")):
            t(x, y + 8, palabra, 7.5)
        for cod, cant, desc in filas:
            y += 11
            pg.draw_rect(fitz.Rect(60, y, 560, y + 10), width=0.5)
            pg.draw_rect(fitz.Rect(165, y + 1, 180, y + 9), width=0.5)
            t(62, y + 8, cod, 7)
            t(169, y + 8, cant, 7)
            t(188, y + 8, desc, 6)
    escaneado = fitz.open()
    for pg in doc:
        pix = pg.get_pixmap(dpi=200, colorspace=fitz.csGRAY)
        hoja = escaneado.new_page(width=pg.rect.width, height=pg.rect.height)
        hoja.insert_image(hoja.rect, pixmap=pix)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    escaneado.save(str(ruta))


def test_con_ocr_de_verdad_sobre_una_hoja_escaneada(tmp_path):
    """El camino entero con Tesseract, como en el PC: los 5 días de estancia, 3 con
    una autorización y 2 con otra, en un PDE escaneado. Se salta si no hay OCR."""
    pytest.importorskip("fitz")
    mod = _cargar()
    if not mod.ade._lang_ocr():
        pytest.skip("este equipo no tiene Tesseract")
    base = tmp_path / "radicacion_2026"
    env = _envio(base) / "ENV-1"
    est = "ESTANCIA GENERAL HABITACION BIPERSONAL"
    _escanear(
        env / "PDE_900006037_HUS0000561042.pdf",
        [("322000111", [("S12101", "3", est)]), ("322000222", [("S12101", "2", est)])],
    )
    _rips(env / "Rips_HUS0000561042.json", "HUS561042", otros=[("S12101", 5, "322000111")])
    hojas = _leer_excel(mod.correr(["HUS561042"], base, tmp_path / "salida", trabajadores=1))
    assert hojas["RESUMEN"][1][1] == "CON HALLAZGOS"
    detalle = {f[1]: f[7] for f in hojas["HALLAZGOS"][1:]}
    assert "es por 3" in detalle[mod.CANTIDAD_MAYOR]
    assert "la 322000222 (2), que el RIPS no usa" in detalle[mod.CANTIDAD_MAYOR]
    assert {(f[3], f[7], f[8]) for f in hojas["AUTORIZACIONES PDE"][1:]} == {
        ("322000111", "S12101", "3"),
        ("322000222", "S12101", "2"),
    }
