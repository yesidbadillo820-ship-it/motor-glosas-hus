"""Salud Total: un registro partido en dos renglones del TXT (30-11-2026).

La notificación «Crt02October2026_1486» (HUS566818 y HUS568783, $ 182 millones) traía
un registro partido: un salto de línea (LF solo) dentro del nombre del servicio. Los
registros terminan en CRLF. La pantalla de Salud Total descartaba la primera mitad
y respondía la segunda como si fuera un registro, con «710900.00» en el radicado, la
factura y el registro: esa glosa se quedaba sin respuesta y el archivo para el portal
llevaba un renglón que no es de nadie.

Aquí, con un TXT inventado del mismo formato (ningún nombre, documento ni cifra es de
un paciente): el registro partido se une, los demás siguen igual, y un renglón corto
que no se completa no se pega a otro registro.
"""

from __future__ import annotations

from app.services.salud_total_service import (
    leer_notificacion_dict,
    procesar_glosas_salud_total,
    registros_del_txt,
)

CABECERA = (
    "FechaRad_|NumeroRad_|PrefijoFac_|NumeroFac_|Numreg|NumeroDocAfl_|NombreComplAfl|Nap|"
    "NombreServicio|ValorTotalServ|CantidadFac|ValorUnitario|ValorGlosaFinal|"
    "ValorGlosaTotalxServ|DescripcionMotivo|Observaciones|CodMotvGlosaGeneral|"
    "MotvGlosaGeneral|CodMotvGlosaEspc|MotvGlosaEspc|DescripcionDevolucion|CausalDevolucion|"
    "MotivoDevolucion|ValorBrutoFactura|"
)


def _registro(numreg: str, servicio: str, valor: str, cod: str = "SO36") -> str:
    general = cod[:2]
    return "|".join(
        [
            "10/15/2026 9:35:00 PM",
            "350000000000001",
            "HUS",
            "990001",
            numreg,
            "0000000001",
            "PACIENTE DE PRUEBA",
            "0",
            servicio,
            valor,
            "1",
            valor,
            valor,
            valor,
            "Existe ausencia total o parcial en las copias de la factura",
            "Se solicita factura tope soat",
            general,
            "Soportes",
            cod,
            "Copia de la factura expedida a la aseguradora",
            "",
            "",
            "",
            "1000000.00",
        ]
    )


def _txt(*renglones: str) -> str:
    return "\r\n".join([CABECERA, *renglones]) + "\r\n"


def _partido(numreg: str, valor: str) -> str:
    """El registro con un LF solo dentro del nombre del servicio, como en el real."""
    entero = _registro(numreg, "PRUEBA DE SENSIBILIDAD DE PRUEBA", valor)
    corte = entero.index("|" + valor)
    return entero[:corte] + "\n" + entero[corte:]


TXT_PARTIDO = _txt(
    _registro("100000001", "CONSULTA DE PRUEBA", "47800.00"),
    _partido("100000002", "710900.00"),
    _registro("100000003", "RADIOGRAFIA DE PRUEBA", "93340.00"),
)


def test_el_registro_partido_se_une():
    cabecera, registros = registros_del_txt(TXT_PARTIDO, "|")
    assert cabecera == CABECERA
    assert len(registros) == 3
    assert all(len(r.split("|")) == 24 for r in registros)
    assert "100000002" in registros[1] and "710900.00" in registros[1]


def test_la_respuesta_del_registro_partido_es_la_suya():
    respuestas = procesar_glosas_salud_total(TXT_PARTIDO, "extemporanea", None)
    assert [r["NUMREG"] for r in respuestas] == ["100000001", "100000002", "100000003"]
    partida = respuestas[1]
    assert partida["NumeroRad"] == "350000000000001"
    assert partida["NumeroFac"] == "990001"
    assert float(partida["ValorGlosaTotalxServ"]) == 710900.0
    assert partida["CodMotvGlosaEspc"] == "SO36"
    # Ningún renglón con un valor en el radicado o en la factura.
    assert not [r for r in respuestas if r["NumeroRad"].startswith("710900")]
    assert not [r for r in respuestas if not r.get("CodMotvGlosaEspc")]


def test_el_camino_de_la_ia_tambien_lo_une():
    glosas, avisos = leer_notificacion_dict(TXT_PARTIDO.encode("utf-8"))
    assert avisos == []
    assert [g["NUMREG"] for g in glosas] == ["100000001", "100000002", "100000003"]
    assert glosas[1]["ValorGlosaTotalxServ"] == 710900.0


def test_sin_registros_partidos_no_cambia_nada():
    txt = _txt(
        _registro("100000001", "CONSULTA DE PRUEBA", "47800.00"),
        _registro("100000003", "RADIOGRAFIA DE PRUEBA", "93340.00"),
    )
    _, registros = registros_del_txt(txt, "|")
    assert len(registros) == 2
    assert len(procesar_glosas_salud_total(txt, "extemporanea", None)) == 2


def test_un_renglon_corto_que_no_se_completa_no_se_pega_a_otro():
    """Un pedazo suelto (10 columnas) seguido de un registro entero (24): juntos
    pasarían de las columnas del encabezado, así que no se unen."""
    suelto = "|".join(["10/15/2026 9:35:00 PM", "350000000000001", "HUS", "990001"] + ["x"] * 6)
    txt = _txt(suelto, _registro("100000003", "RADIOGRAFIA DE PRUEBA", "93340.00"))
    _, registros = registros_del_txt(txt, "|")
    assert len(registros) == 2
    assert registros[1].split("|")[4] == "100000003"
    glosas, avisos = leer_notificacion_dict(txt.encode("utf-8"))
    assert [g["NUMREG"] for g in glosas] == ["100000003"]
    assert avisos and "10 campos" in avisos[0]
