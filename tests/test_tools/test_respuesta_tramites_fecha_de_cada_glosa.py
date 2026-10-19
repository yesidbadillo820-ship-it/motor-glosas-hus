"""Pruebas del MASIVO de trámites de DGH (tools/respuesta_tramites_dgh.py).

Lo que se arregló el 13-10-2026, con el paquete COOSALUD del 09-10:

- La extemporaneidad se contaba con la FechaObjecion del export, que es la
  fecha del CARGUE de las OBJECIONES en DGH. Glosas del 12-09 al 07-10 cargadas
  el 09-10 salían RE9502 aunque ninguna lo era (CO-04, CO-25). Ahora cada
  concepto se responde con la fecha de SUS glosas del portal, con la misma
  función que arma las respuestas de VCO.
- La factura a tiempo con CALIDAD se sacaba entera del archivo (CO-29: ya no).
- El tope era 499 facturas por archivo (CO-27: 400).
- Lo que no es del paquete (y lo anulado en DGH) iba al MASIVO o se perdía sin
  aviso: ahora queda en el REVISAR.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import consolidar_coosalud as coo  # noqa: E402
import respuesta_tramites_dgh as rt  # noqa: E402

COLS_EXPORT = [
    "EstadoCxCObjecion",
    "FacturaCartera.Factura",
    "FechaDocumento",
    "Consecutivo",
    "EstadoActual",
    "FechaObjecion",
    "Oid",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.Oid",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ValorObjecion",
    "ListadoConceptos.Observaciones",
]
COLS_GLOSAS = [
    "id_glosa",
    "id_detalle",
    "numero_factura",
    "codigo_glosa",
    "tipo_glosa",
    "justificacion_glosa",
    "valor_total_glosa",
    "fecha_glosa",
]
CARGUE_DGH = datetime(2026, 10, 9)  # la FechaObjecion del export: el día del cargue


def _xlsx(ruta: Path, encabezados: list[str], filas: list[list], hoja: str | None = None) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    if hoja:
        ws.title = hoja
    ws.append(encabezados)
    for f in filas:
        ws.append(f)
    wb.save(ruta)
    return ruta


def _paquete(tmp_path: Path, facturas: dict[str, dict]) -> Path:
    """Carpeta CARGUE MASIVO con FACTURAS y GLOSAS como las deja el organizador.

    facturas = {"HUS100": {"rad": "2026-09-01", "fac": "2025-02-03",
                           "glosas": [(id, codigo, justificacion, valor, fecha)]}}
    """
    carpeta = tmp_path / "CARGUE MASIVO COOSALUD"
    for num, d in facturas.items():
        _xlsx(
            carpeta / "FACTURAS" / "LOTE 01" / f"{num}.xlsx",
            ["numero_factura", "fecha_radicacion", "fecha_factura"],
            [[num, d["rad"], d.get("fac", d["rad"])]],
        )
        _xlsx(
            carpeta / "GLOSAS" / "LOTE 01" / f"GLOSAS {num}.xlsx",
            COLS_GLOSAS,
            [
                [gid, 900 + gid, num, cod, "", just, val, fec]
                for gid, cod, just, val, fec in d["glosas"]
            ],
        )
    return carpeta


def _linea(cod: str, just: str, val: int) -> str:
    return f"{cod} {just}${val}"


def _export(tmp_path: Path, filas: list[list]) -> Path:
    return _xlsx(
        tmp_path / "RECEPCIONES_DE_OBJECIONES.xlsx",
        COLS_EXPORT,
        filas,
        hoja="CRRPSEGUIMIENTORECEPCIONOBJECIO",
    )


def _fila(fact, oid, concepto, obs, valor=1000, estado="Confirmado", fecha_doc=CARGUE_DGH):
    return [
        "Glosa_Inicial",
        fact,
        fecha_doc,
        1,
        estado,
        CARGUE_DGH,
        77,
        concepto,
        oid,
        "890201",
        valor,
        obs,
    ]


def _correr(tmp_path, export, carpeta, *extra) -> int:
    return rt.main(
        [
            "--plantilla",
            str(export),
            "--carpeta",
            str(carpeta),
            "--fecha-cargue",
            "13/10/2026",
            "--salida",
            str(tmp_path / "MASIVO COOSALUD 13102026.xlsx"),
            *extra,
        ]
    )


def _leer(ruta: Path) -> dict[str, list[dict]]:
    wb = openpyxl.load_workbook(ruta, read_only=True)
    out = {}
    for ws in wb.worksheets:
        filas = list(ws.iter_rows(values_only=True))
        out[ws.title] = [dict(zip(filas[0], f)) for f in filas[1:]]
    wb.close()
    return out


def _masivo(tmp_path) -> list[dict]:
    hojas = _leer(tmp_path / "MASIVO COOSALUD 13102026.xlsx")
    assert list(hojas) == ["CRRPSEGUIMIENTORECEPCIONOBJECIO"]
    return hojas["CRRPSEGUIMIENTORECEPCIONOBJECIO"]


def _revisar(tmp_path) -> dict[str, list[dict]]:
    return _leer(tmp_path / "MASIVO COOSALUD 13102026 - REVISAR (no se sube).xlsx")


# ─── La fecha que cuenta es la de cada glosa ────────────────────────────────


def test_la_fecha_del_cargue_en_dgh_no_vuelve_extemporanea_la_glosa(tmp_path):
    # Radicada el 01-09, glosada el 12-09 (9 días hábiles): a tiempo. Cargada en
    # DGH el 09-10 (28 hábiles después de la radicación). El código viejo
    # contaba hasta el 09-10 y la volvía RE9502.
    l1 = _linea("TA2901", "MAYOR VALOR", 1000)
    carpeta = _paquete(
        tmp_path,
        {
            "HUS100": {
                "rad": "2026-09-01",
                "glosas": [(1, "TA2901", "MAYOR VALOR", 1000, "2026-09-12")],
            }
        },
    )
    export = _export(tmp_path, [_fila("HUS0000000100", 5001, "TA2901", l1)])

    assert _correr(tmp_path, export, carpeta) == 0

    (fila,) = _masivo(tmp_path)
    assert fila["CODIGO RESPUESTA "] == "RE9901"
    assert fila["OBSERVACION"] == coo.OBS_POR_TIPO["TARIFAS"]
    assert fila["VALOR ACEPTADO"] == 0
    assert fila["FECHA DE CARGUE "].date() == datetime(2026, 10, 13).date()


def test_la_glosa_de_verdad_extemporanea_va_con_re9502_y_sus_dias(tmp_path):
    l1 = _linea("AU0202", "SIN AUTORIZACION", 5000)
    carpeta = _paquete(
        tmp_path,
        {
            "HUS101": {
                "rad": "2026-08-03",
                "glosas": [(1, "AU0202", "SIN AUTORIZACION", 5000, "2026-09-15")],
            }
        },
    )
    export = _export(tmp_path, [_fila("HUS0000000101", 5002, "AU0202", l1)])

    assert _correr(tmp_path, export, carpeta) == 0

    (fila,) = _masivo(tmp_path)
    dias = coo.dias_habiles_entre(datetime(2026, 8, 3).date(), datetime(2026, 9, 15).date())
    assert dias > coo.DIAS_HABILES_EPS
    assert fila["CODIGO RESPUESTA "] == "RE9502"
    assert fila["OBSERVACION"] == coo.obs_extemporanea(dias, datetime(2026, 8, 3).date())


def test_es_la_misma_respuesta_que_se_dio_en_vco(tmp_path):
    # Las dos salen de generar_respuestas_glosas: el MASIVO no puede decir
    # otra cosa que la planilla de VCO para la misma glosa.
    glosas = [
        (1, "TA2901", "MAYOR VALOR", 1000, "2026-09-12"),
        (2, "FA0803", "NO FACTURABLE", 2000, "2026-10-20"),
    ]
    carpeta = _paquete(tmp_path, {"HUS102": {"rad": "2026-09-01", "glosas": glosas}})
    export = _export(
        tmp_path,
        [
            _fila("HUS0000000102", 5003, "TA2901", _linea("TA2901", "MAYOR VALOR", 1000)),
            _fila("HUS0000000102", 5004, "FA0803", _linea("FA0803", "NO FACTURABLE", 2000)),
        ],
    )

    assert _correr(tmp_path, export, carpeta) == 0

    h, f, _ = coo.generar_respuestas_glosas(
        rt.COLS_GLOSA,
        [[g[0], "HUS102", g[1], "", g[2], g[3], g[4]] for g in glosas],
        ["numero_factura", "fecha_radicacion"],
        [["HUS102", "2026-09-01"]],
        None,
    )
    vco = {r[h.index("codigo_glosa")]: (r[h.index("COD")], r[-1]) for r in f}
    masivo = {
        r["ListadoConceptos.ConceptoObjecion.Codigo"]: (r["CODIGO RESPUESTA "], r["OBSERVACION"])
        for r in _masivo(tmp_path)
    }
    assert masivo == vco
    assert masivo["FA0803"][0] == "RE9502"  # 20-10 queda a 35 hábiles del 01-09


def test_factura_mezclada_amarra_cada_concepto_a_sus_glosas(tmp_path):
    # Una glosa a tiempo y otra extemporánea en la misma factura: cada concepto
    # va con la respuesta de la glosa que trae en sus Observaciones.
    carpeta = _paquete(
        tmp_path,
        {
            "HUS103": {
                "rad": "2026-08-03",
                "glosas": [
                    (1, "TA2901", "MAYOR VALOR", 1000, "2026-08-10"),
                    (2, "TA2901", "MAYOR VALOR", 10000, "2026-09-30"),
                ],
            }
        },
    )
    # DGH junta con _x000d_ las líneas de renglones del mismo servicio.
    export = _export(
        tmp_path,
        [
            _fila("HUS0000000103", 6001, "TA2901", _linea("TA2901", "MAYOR VALOR", 1000)),
            _fila("HUS0000000103", 6002, "TA2901", _linea("TA2901", "MAYOR VALOR", 10000)),
            _fila(
                "HUS0000000103",
                6003,
                "TA2901",
                _linea("TA2901", "MAYOR VALOR", 1000)
                + "_x000d_\n"
                + _linea("TA2901", "MAYOR VALOR", 10000),
            ),
        ],
    )

    assert _correr(tmp_path, export, carpeta) == 0

    por_oid = {r["ListadoConceptos.Oid"]: r for r in _masivo(tmp_path)}
    assert por_oid[6001]["CODIGO RESPUESTA "] == "RE9901"
    # "$1000" no puede confundirse con "$10000": se busca la línea completa.
    assert por_oid[6002]["CODIGO RESPUESTA "] == "RE9502"
    # El que junta las dos no se adivina: va en blanco y al REVISAR.
    assert por_oid[6003]["CODIGO RESPUESTA "] is None
    motivos = {r["ListadoConceptos.Oid"]: r["MOTIVO"] for r in _revisar(tmp_path)["REVISAR"]}
    assert "mezclan" in motivos[6003]


def _hoja_control(tmp_path: Path, filas: list[list], con_dias: bool = True) -> Path:
    """La hoja de control de Cartera (GLOSAS_Y_DEVOLUCIONES_<fecha>.xlsx, hoja INICIAL)."""
    enc = ["GESTOR", "FECHA RADICACION", "FECHA RECEPCION", "FACTURA", "VALOR GLOSA"]
    if con_dias:
        enc.append("DIAS \nRADICACION VS RECEPCION")
    return _xlsx(tmp_path / "GLOSAS_Y_DEVOLUCIONES_13_OCTUBRE.xlsx", enc, filas, hoja="INICIAL")


def test_la_hoja_de_cartera_manda_sobre_la_radicacion_de_vco(tmp_path):
    # El paquete del 09-10: en VCO la factura de 2025 dice radicada el 11-09-2026
    # y su glosa del 20-09 sale a tiempo. La hoja de Cartera dice radicada el
    # 26-03-2025 y 375 días hábiles a la recepción: TODO va RE9502, con esos
    # días y esa fecha tal cual, incluida la calidad (CO-04, 13-10-2026).
    carpeta = _paquete(
        tmp_path,
        {
            "HUS347159": {
                "rad": "2026-09-11",
                "glosas": [
                    (1, "TA2901", "MAYOR VALOR", 1000, "2026-09-20"),
                    (2, "CL0801", "NO PERTINENTE", 3000, "2026-09-20"),
                ],
            }
        },
    )
    export = _export(
        tmp_path,
        [
            _fila("HUS0000347159", 5101, "TA2901", _linea("TA2901", "MAYOR VALOR", 1000)),
            _fila("HUS0000347159", 5102, "CL0801", _linea("CL0801", "NO PERTINENTE", 3000)),
        ],
    )
    hoja = _hoja_control(
        tmp_path,
        [
            [
                "YESID",
                datetime(2025, 3, 26, 0, 0, 37),
                datetime(2026, 10, 9),
                "HUS0000347159",
                4000,
                375,
            ]
        ],
    )

    assert _correr(tmp_path, export, carpeta, "--glosas-y-devoluciones", str(hoja)) == 0

    ta, cl = _masivo(tmp_path)
    texto = coo.obs_extemporanea(375, datetime(2025, 3, 26).date())
    assert (ta["CODIGO RESPUESTA "], ta["OBSERVACION"]) == ("RE9502", texto)
    assert (cl["CODIGO RESPUESTA "], cl["OBSERVACION"]) == ("RE9502", texto)
    assert "HAN TRANSCURRIDO 375 DÍAS HÁBILES" in texto and "(2025-03-26)" in texto

    assert _correr(tmp_path, export, carpeta) == 0  # sin la hoja: la cuenta de VCO
    assert _masivo(tmp_path)[0]["CODIGO RESPUESTA "] == "RE9901"


def test_la_hoja_con_veinte_dias_o_menos_va_a_tiempo(tmp_path):
    carpeta = _paquete(
        tmp_path,
        {
            "HUS111": {
                "rad": "2026-09-01",
                "glosas": [(1, "FA0803", "NO FACTURABLE", 900, "2026-09-12")],
            }
        },
    )
    export = _export(
        tmp_path, [_fila("HUS0000000111", 5103, "FA0803", _linea("FA0803", "NO FACTURABLE", 900))]
    )
    hoja = _hoja_control(
        tmp_path,
        [["YESID", datetime(2026, 9, 14), datetime(2026, 10, 9), "HUS0000000111", 900, 20]],
    )

    assert _correr(tmp_path, export, carpeta, "--glosas-y-devoluciones", str(hoja)) == 0

    (fila,) = _masivo(tmp_path)
    assert fila["CODIGO RESPUESTA "] == "RE9901"
    assert fila["OBSERVACION"] == coo.OBS_POR_TIPO["FACTURACION"]


def test_hoja_sin_columna_de_dias_cuenta_hasta_la_recepcion(tmp_path):
    carpeta = _paquete(
        tmp_path,
        {
            "HUS112": {
                "rad": "2026-09-01",
                "glosas": [(1, "TA2901", "MAYOR VALOR", 500, "2026-09-12")],
            }
        },
    )
    export = _export(
        tmp_path, [_fila("HUS0000000112", 5104, "TA2901", _linea("TA2901", "MAYOR VALOR", 500))]
    )
    hoja = _hoja_control(
        tmp_path,
        [["YESID", datetime(2026, 8, 3), datetime(2026, 10, 9), "HUS0000000112", 500]],
        con_dias=False,
    )

    assert coo.leer_hoja_control(hoja) == {
        "HUS112": (
            datetime(2026, 8, 3).date(),
            coo.dias_habiles_entre(datetime(2026, 8, 3).date(), datetime(2026, 10, 9).date()),
        )
    }
    assert _correr(tmp_path, export, carpeta, "--glosas-y-devoluciones", str(hoja)) == 0
    assert _masivo(tmp_path)[0]["CODIGO RESPUESTA "] == "RE9502"


def test_hoja_de_solo_radicacion_cuenta_hasta_cada_glosa_y_lo_dice(tmp_path, capsys):
    # LOTE 03 de COOSALUD (19-10-2026): la hoja sacada de la BD de radicación de
    # Cartera trae FACTURA y FECHA RADICACION, sin días ni recepción. El bot
    # decía «0 pasan de 20 días hábiles» y luego sacaba todo RE9502, que era lo
    # correcto: se cuenta desde esa radicación hasta la fecha de cada glosa.
    carpeta = _paquete(
        tmp_path,
        {
            "HUS113": {
                "rad": "2026-09-01",  # la del portal VCO: daría a tiempo
                "glosas": [(1, "TA2901", "MAYOR VALOR", 500, "2026-09-12")],
            }
        },
    )
    export = _export(
        tmp_path, [_fila("HUS0000000113", 5105, "TA2901", _linea("TA2901", "MAYOR VALOR", 500))]
    )
    hoja = _xlsx(
        tmp_path / "RADICACION HOSPITAL.xlsx",
        ["FACTURA", "FECHA RADICACION"],
        [["HUS0000000113", datetime(2025, 4, 23)]],
        hoja="INICIAL",
    )
    salida = tmp_path / "carpeta que no existe" / "MASIVO COOSALUD 13102026.xlsx"

    assert (
        rt.main(
            [
                "--plantilla",
                str(export),
                "--carpeta",
                str(carpeta),
                "--glosas-y-devoluciones",
                str(hoja),
                "--fecha-cargue",
                "13/10/2026",
                "--salida",
                str(salida),
            ]
        )
        == 0
    )

    salida_txt = capsys.readouterr().out
    assert "0 pasan de" not in salida_txt
    assert "1 sin días ni FECHA RECEPCION" in salida_txt
    (fila,) = _leer(salida)["CRRPSEGUIMIENTORECEPCIONOBJECIO"]
    rad = datetime(2025, 4, 23).date()
    dias = coo.dias_habiles_entre(rad, datetime(2026, 9, 12).date())
    assert fila["CODIGO RESPUESTA "] == "RE9502"
    assert fila["OBSERVACION"] == coo.obs_extemporanea(dias, rad)


def test_el_resumen_de_la_hoja_separa_las_que_no_traen_dias():
    rad = datetime(2025, 4, 23).date()
    assert coo.resumen_hoja_control("H.xlsx", {"HUS1": (rad, None), "HUS2": (rad, None)}) == [
        "Hoja de Cartera H.xlsx: 2 facturas.",
        "2 sin días ni FECHA RECEPCION en esa hoja: se cuenta desde esa radicación hasta "
        "la fecha de cada glosa del portal.",
    ]
    mezcla = coo.resumen_hoja_control("H.xlsx", {"HUS1": (rad, 358), "HUS2": (rad, None)})
    assert mezcla[0].startswith("Hoja de Cartera H.xlsx: 2 facturas; 1 de las 1 con días pasan")
    assert mezcla[1].startswith("1 sin días")
    (todas,) = coo.resumen_hoja_control("H.xlsx", {"HUS1": (rad, 358), "HUS2": (rad, 12)})
    assert "; 1 pasan de 20 días hábiles" in todas


def test_el_consolidado_de_vco_tampoco_dice_cero_con_hoja_de_solo_radicacion(tmp_path, caplog):
    # El mismo aviso estaba en el bot hermano, el que arma la planilla de VCO
    # y el OBJECIONES (revisión en contra del PR #979, 19-10-2026).
    hoja = _xlsx(
        tmp_path / "RADICACION HOSPITAL.xlsx",
        ["FACTURA", "FECHA RADICACION"],
        [["HUS0000000113", datetime(2025, 4, 23)], ["HUS0000000114", datetime(2025, 4, 23)]],
        hoja="INICIAL",
    )
    vacia = tmp_path / "CARGUE MASIVO COOSALUD"
    vacia.mkdir()
    caplog.set_level("INFO", logger="consolidar_coosalud")

    coo.main(
        ["--carpeta", str(vacia), "--fecha", "13/10/2026", "--glosas-y-devoluciones", str(hoja)]
    )

    assert "0 pasan de" not in caplog.text
    assert "Hoja de Cartera RADICACION HOSPITAL.xlsx: 2 facturas." in caplog.text
    assert "2 sin días ni FECHA RECEPCION" in caplog.text


def test_hoja_que_no_existe_o_no_sirve_se_rechaza(tmp_path):
    carpeta, export = _paquete(tmp_path, {}), _export(tmp_path, [])
    assert (
        _correr(tmp_path, export, carpeta, "--glosas-y-devoluciones", str(tmp_path / "x.xlsx")) == 1
    )
    mala = _xlsx(tmp_path / "MALA.xlsx", ["OTRA", "COSA"], [[1, 2]])
    assert _correr(tmp_path, export, carpeta, "--glosas-y-devoluciones", str(mala)) == 1


# ─── La calidad va dentro del lote ──────────────────────────────────────────


def _con_calidad(tmp_path):
    carpeta = _paquete(
        tmp_path,
        {
            "HUS105": {
                "rad": "2026-09-01",
                "glosas": [
                    (1, "CL0801", "NO PERTINENTE", 3000, "2026-09-12"),
                    (2, "TA2901", "MAYOR VALOR", 500, "2026-09-12"),
                ],
            }
        },
    )
    export = _export(
        tmp_path,
        [
            _fila(
                "HUS0000000105",
                7001,
                "CL0801",
                _linea("CL0801", "NO PERTINENTE", 3000)
                + "\n"
                + _linea("TA2901", "MAYOR VALOR", 500),
            ),
            _fila("HUS0000000105", 7002, "TA2901", _linea("TA2901", "MAYOR VALOR", 500)),
        ],
    )
    return carpeta, export


def test_la_factura_con_calidad_no_se_saca_del_archivo(tmp_path):
    carpeta, export = _con_calidad(tmp_path)

    assert _correr(tmp_path, export, carpeta) == 0

    filas = _masivo(tmp_path)
    assert [r["ListadoConceptos.Oid"] for r in filas] == [7001, 7002]
    cl, ta = filas
    assert cl["CODIGO RESPUESTA "] is None and cl["OBSERVACION"] is None
    assert ta["CODIGO RESPUESTA "] == "RE9901"
    (rev,) = _revisar(tmp_path)["REVISAR"]
    assert rev["ListadoConceptos.Oid"] == 7001 and "P-10" in rev["MOTIVO"]


def test_texto_calidad_llena_los_conceptos_cl(tmp_path):
    carpeta, export = _con_calidad(tmp_path)
    txt = tmp_path / "TEXTO CALIDAD.txt"
    txt.write_text("ESE HUS NO ACEPTA LA GLOSA\nPOR PERTINENCIA.\n", encoding="utf-8")

    assert _correr(tmp_path, export, carpeta, "--texto-calidad", str(txt)) == 0

    cl = _masivo(tmp_path)[0]
    assert cl["CODIGO RESPUESTA "] == "RE9901"
    assert cl["OBSERVACION"] == "ESE HUS NO ACEPTA LA GLOSA POR PERTINENCIA."


def test_calidad_extemporanea_va_con_re9502_sin_esperar_a_las_medicas(tmp_path):
    carpeta = _paquete(
        tmp_path,
        {
            "HUS106": {
                "rad": "2026-08-03",
                "glosas": [(1, "CL0801", "NO PERTINENTE", 3000, "2026-09-30")],
            }
        },
    )
    export = _export(
        tmp_path, [_fila("HUS0000000106", 7003, "CL0801", _linea("CL0801", "NO PERTINENTE", 3000))]
    )

    assert _correr(tmp_path, export, carpeta) == 0

    (cl,) = _masivo(tmp_path)
    assert cl["CODIGO RESPUESTA "] == "RE9502"


def test_texto_calidad_vacio_se_rechaza(tmp_path):
    carpeta, export = _con_calidad(tmp_path)
    txt = tmp_path / "VACIO.txt"
    txt.write_text("  \n", encoding="utf-8")

    assert _correr(tmp_path, export, carpeta, "--texto-calidad", str(txt)) == 1


# ─── Lo que no es del paquete, y el tope de facturas ───────────────────────


def test_lo_que_no_es_del_paquete_y_lo_anulado_van_al_revisar(tmp_path):
    l1 = _linea("TA2901", "MAYOR VALOR", 1000)
    carpeta = _paquete(
        tmp_path,
        {
            "HUS107": {
                "rad": "2026-09-01",
                "glosas": [(1, "TA2901", "MAYOR VALOR", 1000, "2026-09-12")],
            }
        },
    )
    export = _export(
        tmp_path,
        [
            _fila("HUS0000000107", 8001, "TA2901", l1),
            _fila("HUS0000000107", 8002, "TA2901", l1, estado="Anulado"),
            _fila("HUS0000000999", 8003, "TA2901", l1, fecha_doc=datetime(2026, 9, 22)),
        ],
    )

    assert _correr(tmp_path, export, carpeta) == 0

    assert [r["ListadoConceptos.Oid"] for r in _masivo(tmp_path)] == [8001]
    fuera = {r["ListadoConceptos.Oid"]: r for r in _revisar(tmp_path)["NO_VAN_EN_EL_MASIVO"]}
    assert set(fuera) == {8002, 8003}
    assert "anulada" in fuera[8002]["MOTIVO"]
    assert "No es del paquete" in fuera[8003]["MOTIVO"]
    assert fuera[8003]["FECHA RECEPCION DGH"] == datetime(2026, 9, 22)


def test_sin_glosas_del_portal_no_se_adivina_con_la_fecha_de_dgh(tmp_path):
    # Solo radicaciones (CONSOLIDADO FACTURAS), sin glosas: antes contaba con
    # la FechaObjecion; ahora no hay con qué, y lo dice.
    rad = _xlsx(
        tmp_path / "CONSOLIDADO FACTURAS.xlsx",
        ["numero_factura", "fecha_radicacion"],
        [["HUS108", "2026-09-01"]],
    )
    export = _export(tmp_path, [_fila("HUS0000000108", 8004, "TA2901", "x")])

    codigo = rt.main(
        [
            "--plantilla",
            str(export),
            "--radicaciones",
            str(rad),
            "--fecha-cargue",
            "13/10/2026",
            "--salida",
            str(tmp_path / "MASIVO.xlsx"),
        ]
    )
    assert codigo == 1
    assert not (tmp_path / "MASIVO.xlsx").exists()


def test_las_glosas_tambien_salen_de_un_consolidado_respuestas(tmp_path):
    # La recepción de una semana mezcla cargues viejos: las glosas pueden venir
    # de la hoja BASE de un CONSOLIDADO RESPUESTAS en vez de la carpeta GLOSAS.
    l1 = _linea("SO0101", "FALTA SOPORTE", 700)
    base = _xlsx(
        tmp_path / "viejo" / "CONSOLIDADO RESPUESTAS GLOSAS LOTE 01.xlsx",
        COLS_GLOSAS + ["FECHA RADICACION", "EXTEMPORANEA"],
        [
            [
                1,
                9,
                "HUS109",
                "SO0101",
                "SOPORTES",
                "FALTA SOPORTE",
                700,
                "2026-09-12",
                "2026-09-01",
                "NO",
            ]
        ],
        hoja="BASE",
    )
    export = _export(tmp_path, [_fila("HUS0000000109", 8005, "SO0101", l1)])

    codigo = rt.main(
        [
            "--plantilla",
            str(export),
            "--radicaciones",
            str(base.parent),
            "--fecha-cargue",
            "13/10/2026",
            "--salida",
            str(tmp_path / "MASIVO COOSALUD 13102026.xlsx"),
        ]
    )
    assert codigo == 0
    (fila,) = _masivo(tmp_path)
    assert fila["CODIGO RESPUESTA "] == "RE9901"
    assert fila["OBSERVACION"] == coo.OBS_POR_TIPO["SOPORTES"]


def test_maximo_400_facturas_por_archivo_sin_partir_ninguna(tmp_path):
    assert rt.MAX_FACTURAS_LOTE == 400
    facturas = {
        f"HUS{200 + i}": {
            "rad": "2026-09-01",
            "glosas": [(i * 2 + 1, "TA2901", "MAYOR VALOR", 1000, "2026-09-12")],
        }
        for i in range(3)
    }
    carpeta = _paquete(tmp_path, facturas)
    l1 = _linea("TA2901", "MAYOR VALOR", 1000)
    export = _export(
        tmp_path,
        [
            _fila(f"HUS0000000{200 + i}", 9000 + 2 * i + j, "TA2901", l1)
            for i in range(3)
            for j in range(2)
        ],
    )

    assert _correr(tmp_path, export, carpeta, "--max-facturas-lote", "2") == 0

    l1_ = _leer(tmp_path / "MASIVO COOSALUD 13102026 LOTE 01.xlsx")[
        "CRRPSEGUIMIENTORECEPCIONOBJECIO"
    ]
    l2_ = _leer(tmp_path / "MASIVO COOSALUD 13102026 LOTE 02.xlsx")[
        "CRRPSEGUIMIENTORECEPCIONOBJECIO"
    ]
    assert {r["FacturaCartera.Factura"] for r in l1_} == {"HUS0000000200", "HUS0000000201"}
    assert [r["ListadoConceptos.Oid"] for r in l2_] == [9004, 9005]


def test_el_encabezado_es_el_del_export_mas_las_cuatro_columnas(tmp_path):
    l1 = _linea("TA2901", "MAYOR VALOR", 1000)
    carpeta = _paquete(
        tmp_path,
        {
            "HUS110": {
                "rad": "2026-09-01",
                "glosas": [(1, "TA2901", "MAYOR VALOR", 1000, "2026-09-12")],
            }
        },
    )
    export = _export(tmp_path, [_fila("HUS0000000110", 9100, "TA2901", l1)])

    assert _correr(tmp_path, export, carpeta) == 0

    wb = openpyxl.load_workbook(tmp_path / "MASIVO COOSALUD 13102026.xlsx", read_only=True)
    encabezado = next(wb.worksheets[0].iter_rows(values_only=True))
    wb.close()
    assert list(encabezado) == COLS_EXPORT + rt.COLS_NUEVAS
    assert rt.COLS_NUEVAS[:2] == ["FECHA DE CARGUE ", "CODIGO RESPUESTA "]  # con su espacio


@pytest.mark.parametrize(
    "obs,esperado",
    [
        ("A$1_x000d_\nB$2", " A$1 B$2 "),
        ("A$1\r\nB$2", " A$1 B$2 "),
        (None, "  "),
    ],
)
def test_plano_normaliza_los_saltos_de_dgh(obs, esperado):
    assert rt._plano(obs) == esperado


# ─── Lo que encontró la revisión en contra (13-10-2026) ─────────────────────


def test_concepto_de_otra_recepcion_no_se_lleva_la_respuesta_del_paquete(tmp_path):
    # La factura tiene en DGH un concepto de una recepción vieja (CO4601) cuya
    # glosa no está en las fuentes. No se le inventa la respuesta del paquete
    # nuevo: va a NO_VAN_EN_EL_MASIVO.
    carpeta = _paquete(
        tmp_path,
        {
            "HUS113": {
                "rad": "2026-08-03",
                "glosas": [(1, "TA2901", "MAYOR VALOR", 100, "2026-10-05")],
            }
        },
    )
    export = _export(
        tmp_path,
        [
            _fila("HUS0000000113", 11, "TA2901", _linea("TA2901", "MAYOR VALOR", 100)),
            _fila(
                "HUS0000000113",
                22,
                "CO4601",
                _linea("CO4601", "NO CUBIERTO", 500),
                fecha_doc=datetime(2026, 8, 21),
            ),
        ],
    )

    assert _correr(tmp_path, export, carpeta) == 0

    assert [(r["ListadoConceptos.Oid"], r["CODIGO RESPUESTA "]) for r in _masivo(tmp_path)] == [
        (11, "RE9502")
    ]
    (fuera,) = _revisar(tmp_path)["NO_VAN_EN_EL_MASIVO"]
    assert fuera["ListadoConceptos.Oid"] == 22 and fuera["MOTIVO"] == rt.SIN_AMARRE


def test_glosa_sin_fecha_va_de_fondo_y_se_avisa(tmp_path):
    carpeta = _paquete(
        tmp_path,
        {"HUS114": {"rad": "2026-08-03", "glosas": [(1, "TA2901", "MAYOR VALOR", 100, None)]}},
    )
    export = _export(
        tmp_path, [_fila("HUS0000000114", 31, "TA2901", _linea("TA2901", "MAYOR VALOR", 100))]
    )

    assert _correr(tmp_path, export, carpeta) == 0

    (fila,) = _masivo(tmp_path)
    assert fila["CODIGO RESPUESTA "] == "RE9901"  # como en VCO (CO-04)
    (rev,) = _revisar(tmp_path)["REVISAR"]
    assert "sin fecha" in rev["MOTIVO"]


def test_volver_a_correr_sobre_un_masivo_no_duplica_las_columnas(tmp_path):
    l1 = _linea("TA2901", "MAYOR VALOR", 1000)
    carpeta = _paquete(
        tmp_path,
        {
            "HUS115": {
                "rad": "2026-09-01",
                "glosas": [(1, "TA2901", "MAYOR VALOR", 1000, "2026-09-12")],
            }
        },
    )
    export = _xlsx(
        tmp_path / "MASIVO VIEJO.xlsx",
        COLS_EXPORT + rt.COLS_NUEVAS,
        [_fila("HUS0000000115", 41, "TA2901", l1) + [datetime(2026, 10, 1), "RE9502", 0, "VIEJA"]],
        hoja="CRRPSEGUIMIENTORECEPCIONOBJECIO",
    )

    assert _correr(tmp_path, export, carpeta) == 0

    wb = openpyxl.load_workbook(tmp_path / "MASIVO COOSALUD 13102026.xlsx", read_only=True)
    filas = list(wb.worksheets[0].iter_rows(values_only=True))
    wb.close()
    assert list(filas[0]) == COLS_EXPORT + rt.COLS_NUEVAS
    assert filas[1][-3:] == ("RE9901", 0, coo.OBS_POR_TIPO["TARIFAS"])


def test_texto_calidad_guardado_en_ansi_desde_el_bloc_de_notas(tmp_path):
    txt = tmp_path / "CALIDAD.txt"
    txt.write_bytes("SEGÚN LA EVOLUCIÓN CLÍNICA\r\n".encode("cp1252"))
    assert rt.leer_texto_auditor(txt) == "SEGÚN LA EVOLUCIÓN CLÍNICA"
    txt.write_text("SEGÚN LA EVOLUCIÓN", encoding="utf-16")
    assert rt.leer_texto_auditor(txt) == "SEGÚN LA EVOLUCIÓN"


def test_el_consolidado_de_vco_cuenta_igual_con_la_hoja_de_cartera(tmp_path):
    # La causa del error del 09-10: la planilla de VCO contaba con la radicación
    # del portal. Con la hoja de Cartera, la misma glosa sale RE9502 con los
    # días y la fecha de la hoja (CO-04, 13-10-2026).
    filas = [[1, "HUS347159", "TA2901", "TARIFAS", "MAYOR VALOR", 1000, "2026-09-20"]]
    h_fact, f_fact = ["numero_factura", "fecha_radicacion"], [["HUS347159", "2026-09-11"]]

    h, sin_hoja, _ = coo.generar_respuestas_glosas(rt.COLS_GLOSA, filas, h_fact, f_fact, None)
    assert sin_hoja[0][h.index("COD")] == "RE9901"

    control = {"HUS347159": (datetime(2025, 3, 26).date(), 375)}
    h, con_hoja, res = coo.generar_respuestas_glosas(
        rt.COLS_GLOSA, filas, h_fact, f_fact, None, control
    )
    fila = con_hoja[0]
    assert fila[h.index("COD")] == "RE9502"
    assert fila[h.index("DIA")] == 375
    assert fila[h.index("FECHA RADICACION")] == datetime(2025, 3, 26).date()
    assert fila[h.index("OBSERVACION RTA GLOSA")] == coo.obs_extemporanea(
        375, datetime(2025, 3, 26).date()
    )
    assert res["extemporaneas"] == 1


def test_el_formulario_web_no_pisa_el_tope_de_400():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.services import bots_hus

    bot = bots_hus.obtener("dgh-tramites")
    campos = {c.nombre: c for c in bot.campos}
    assert campos["max_facturas_lote"].sugerido == "400"
    assert campos["glosas_y_devoluciones"].bandera == "--glosas-y-devoluciones"
    assert campos["texto_calidad"].bandera == "--texto-calidad"
