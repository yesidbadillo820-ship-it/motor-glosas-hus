"""FAMISANAR 23-NOV: la columna «SERVICIOS SGH», los hermanos y el tope.

CASO REAL (lote FAMISANAR_23_NOV, revisado el 26-11-2026). Yesid subió a DGH el
OBJECIONES que le dio el botón (54 facturas, 1.676 renglones) y DGH lo devolvió
con 180 errores: 178 «la cuenta por cobrar no tiene asociado el servicio» y 2
«no se encontraron servicios seleccionables».

1. **La columna del código.** El export traía «SERVICIOS SGH» (con S). El
   lector no la conocía y se fue por el CUPS: escribió 897011 donde el DGH
   tiene 897011S1 y 5DSA01 donde tiene 5DSA01S1. El botón solo lo avisaba, y
   el aviso se perdió entre los demás. DGH-13 dice que se para.
2. **El mismo servicio con dos códigos.** La APLICACION DE CRIOPRECIPITADOS de
   la HUS0000580615 está dos veces con 912003S1 y una con 912005S1. FAMISANAR
   la glosó seis veces («F3 G3»: cada renglón dos veces) y el cruce las puso
   todas en el 912005S1: la regla de los dobles (DGH-19) dejaba una, cuando el
   servicio está facturado tres veces. Y la AMINOTRANSFERASAS, cuatro veces
   con 903866S1 y una con 903867S1.
3. **El código que nombra la entidad.** FAMISANAR glosó tres DICLOFENACO con su
   código U19934768-18, que la factura tiene tres veces, y el cruce los puso
   en el 32375-3, porque el nombre se parecía más.
4. **El tope por lo facturado (DGH-09).** La METILPREDNISOLONA de la
   HUS0000582560 vale $538.288 y FAMISANAR la glosó por $564.869 con SO0701;
   la sala de yesos de la HUS0000578870 vale $100.300 y la glosó con CO0601 por
   $100.300 y con TA0501 por $100. DGH los devuelve al grabar.

Las facturas son inventadas. No hay datos de pacientes.
"""

from __future__ import annotations

import io
import sys
from collections import defaultdict
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402
import _topes_dgh as td  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

F1 = "HUS0000900031"
F2 = "HUS0000900032"


def _linea(codigo, nombre, cant, valor, cod_med=None, cups=""):
    return cd.LineaDgh(codigo, nombre, "", "", cups, cod_med, "", cant, valor)


def _registro(factura, glosa, servicio, valor, cdconsec="1"):
    return {
        "CDCONSEC": cdconsec, "CDFECDOC": None, "CRNCXC": factura, "CROFECOBJ": None,
        "CROREFERE": None, "CROOBSERV": None, "CROCLAOBJ": 0, "CRNCLAOBJ": None,
        "GENUSUARIO4": "999", "CRNCONOBJ": glosa, "SLNSERPRO": servicio, "IDRIPS": None,
        "CTNCENCOS": None, "CROVALOBJ": valor, "CRDOBSERV": f"{glosa} {servicio}${valor}",
        "CROTIPOBJ": 0,
    }  # fmt: skip


def _traza(r, cod_entidad=""):
    return {
        "factura": r["CRNCXC"], "codigo_objecion": r["CRNCONOBJ"], "valor": r["CROVALOBJ"],
        "cod_entidad": cod_entidad, "desc_entidad": "", "unitario_entidad": "",
        "cod_dgh": r["SLNSERPRO"], "servicio_dgh": "", "unitario_dgh": "", "centro_costo": "",
        "confianza": "ALTA", "motivos": "", "puntaje": 0, "aviso": "", "observacion": "",
    }  # fmt: skip


def _por_servicio(registros):
    suma = defaultdict(int)
    for r in registros:
        suma[(r["CRNCXC"], r["SLNSERPRO"])] += r["CROVALOBJ"]
    return suma


def _facturado(servicios):
    suma = defaultdict(int)
    for factura, lineas in servicios.items():
        for x in lineas:
            suma[(factura, x.codigo)] += x.valor
    return suma


# ─── 1. La columna del código del DGH ───────────────────────────────────────

_ENCABEZADOS = ["DESCRIPCION INSTITUCIONAL", "SLNSERPRO_CUPS", "DESCRIPCION CUPS",
                "CODIGO_MEDICAMENTO", "FACTURA", "CAT_SERVICIOS", "Vr_SERVICIO", "SALDO_FACT"]  # fmt: skip


def _export(ruta: Path, columna: str | None) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(([columna] if columna else []) + _ENCABEZADOS)
    for codigo, nombre, cups, med, valor in (
        ("897011S1", "MONITORIA FETAL ANTEPARTO - SESION", "897011", None, 39000),
        ("5DSA01S1", "SALA DE OBSERVACION", "5DSA01", None, 156300),
        ("FMQ0178-2", "JERINGA DESECHABLE 10 ML", "FMQ0178-2", "FMQ0178-2", 2000),
    ):
        fila = [nombre, cups, nombre, med, F1, 1, valor, 197300]
        ws.append(([codigo] if columna else []) + fila)
    wb.save(str(ruta))
    return ruta


class TestLaColumnaDelCodigo:
    def test_servicios_sgh_es_la_columna_del_codigo(self, tmp_path):
        avisos: list[str] = []
        servicios = cd.leer_servicios_dgh(
            _export(tmp_path / "d.xlsx", "SERVICIOS SGH"), avisos.append
        )
        assert [x.codigo for x in servicios[F1]] == ["897011S1", "5DSA01S1", "FMQ0178-2"]
        assert avisos == []

    def test_sin_la_columna_la_consola_avisa_y_sigue_con_el_cups(self, tmp_path):
        avisos: list[str] = []
        servicios = cd.leer_servicios_dgh(_export(tmp_path / "d.xlsx", None), avisos.append)
        assert [x.codigo for x in servicios[F1]] == ["897011", "5DSA01", "FMQ0178-2"]
        assert len(avisos) == 1 and "se usará el CUPS" in avisos[0]

    def test_sin_la_columna_y_exigiendola_se_para(self, tmp_path):
        with pytest.raises(ValueError, match="DGH-13"):
            cd.leer_servicios_dgh(_export(tmp_path / "d.xlsx", "SERVICIOS QUE NO EXISTE"),
                                  exigir_codigo=True)  # fmt: skip

    def test_el_boton_se_para_en_vez_de_escribir_el_cups(self, tmp_path):
        from app.services import objeciones_dgh_service as svc

        wb = openpyxl.Workbook()
        wb.active.append(["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"])
        wb.active.append([F1, "CO0801", 39000, "SERVICIO SIN COBERTURA MONITORIA FETAL ANTEPARTO "
                          "CÓDIGO 897011 VALOR UNITARIO FACTURADO POR IPS $ 39,000"])  # fmt: skip
        glosa = io.BytesIO()
        wb.save(glosa)
        dgh = _export(tmp_path / "d.xlsx", None).read_bytes()
        with pytest.raises(svc.ErrorObjeciones, match="no trae la columna del código del DGH"):
            svc.procesar([glosa.getvalue()], dgh, entidad_id="famisanar", fecha="2026-11-26")


# ─── 2 y 3. Lo que sobra va al mismo servicio con otro código ───────────────

_CRIO = "APLICACION DE CRIOPRECIPITADOS - PLAQUETAS O PLASMA"


class TestElMismoServicioConOtroCodigo:
    def test_los_crioprecipitados_quedan_uno_por_renglon(self):
        servicios = {
            F1: [
                _linea("912003S1", _CRIO, 1, 65800),
                _linea("912003S1", _CRIO, 1, 65800),
                _linea("912005S1", _CRIO, 1, 65800),
            ]
        }
        registros = [_registro(F1, "FA5703", "912005S1", 65800) for _ in range(6)]
        trazas = [_traza(r) for r in registros]
        salidas = td.aplicar_dobles(registros, trazas, servicios)
        assert sorted(r["SLNSERPRO"] for r in registros) == ["912003S1", "912003S1", "912005S1"]
        assert len(salidas) == 3, "FAMISANAR los glosó dos veces cada uno («F3 G3»)"
        movidos = [t for t in trazas if "pasa al 912003S1" in t["aviso"]]
        assert len(movidos) == 2 and all(t["cod_dgh"] == "912003S1" for t in movidos)

    def test_sin_renglones_libres_no_se_mueve_nada(self):
        """Los GLOBULOS ROJOS: dos renglones y cuatro glosas («F2 G2»)."""
        nombre = "APLICACION DE GLOBULOS ROJOS O SANGRE - EN PACIENTE HOSPITALIZADO"
        servicios = {
            F1: [_linea("912002S1", nombre, 1, 116200), _linea("912002S1", nombre, 1, 116200)]
        }
        registros = [_registro(F1, "FA5703", "912002S1", 116200) for _ in range(4)]
        trazas = [_traza(r) for r in registros]
        salidas = td.aplicar_dobles(registros, trazas, servicios)
        assert len(registros) == 2 and len(salidas) == 2
        assert not any("pasa al" in t["aviso"] for t in trazas)

    def test_otro_nombre_no_es_el_mismo_servicio(self):
        servicios = {
            F1: [
                _linea("903867S1", "AMINOTRANSFERASAS", 1, 244800),
                _linea("903867S2", "TRANSAMINASA OXALACETICA / ASA", 1, 244800),
            ]
        }
        registros = [_registro(F1, "CL0801", "903867S1", 244800) for _ in range(2)]
        trazas = [_traza(r) for r in registros]
        td.aplicar_dobles(registros, trazas, servicios)
        assert [r["SLNSERPRO"] for r in registros] == ["903867S1"]

    def test_el_diclofenaco_va_al_codigo_que_nombra_famisanar(self):
        servicios = {
            F2: [
                *[_linea("19934768-18", "DICLOFENACO SODICO AMP X 75MG/3ML", 2, 1800,
                         "19934768-18") for _ in range(3)],
                _linea("32375-3", "DICLOFENACO 75MG/3ML SOLUCION INYECTABLE", 2, 1800, "32375-3"),
            ]
        }  # fmt: skip
        registros = [_registro(F2, "CO0701", "32375-3", 1800) for _ in range(4)]
        trazas = [_traza(registros[0], "U32375-03")] + [
            _traza(r, "U19934768-18") for r in registros[1:]
        ]
        salidas = td.aplicar_dobles(registros, trazas, servicios)
        assert salidas == [], "cada uno tiene su renglón facturado"
        assert [r["SLNSERPRO"] for r in registros] == ["32375-3"] + ["19934768-18"] * 3
        assert all("el código que nombra la entidad" in t["aviso"] for t in trazas[1:])


# ─── 4. El tope por lo facturado ────────────────────────────────────────────

_METIL = "METILPREDNISOLONA AMP X 500 MG"


def _metilprednisolona():
    servicios = {
        F1: [
            _linea("19974253-2", _METIL, 3, 201858, "19974253-2"),
            _linea("19974253-2", _METIL, 1, 67286, "19974253-2"),
            _linea("19974253-2", _METIL, 4, 269144, "19974253-2"),
            _linea("19993029-4", "DIPIRONA SODICA AMP X 2.5 G/5 ML", 10, 170000, "19993029-4"),
        ]
    }
    registros = [_registro(F1, "SO0701", "19974253-2", v) for v in (61471, 122942, 134572, 245884)]
    return servicios, registros


class TestElTopePorLoFacturado:
    def test_baja_el_ultimo_renglon_y_se_completa_en_la_factura(self):
        servicios, registros = _metilprednisolona()
        trazas = [_traza(r) for r in registros]
        bajado, salen = td.topar_al_facturado(registros, trazas, servicios)
        assert salen == []
        assert [r["CROVALOBJ"] for r in registros] == [61471, 122942, 134572, 245884 - 26581]
        assert registros[-1]["CRDOBSERV"].endswith(f"${245884 - 26581}")
        assert "antes $245.884, ahora $219.303" in trazas[-1]["aviso"]
        assert [(r["CROVALOBJ"], r["_por"]) for r, _ in bajado] == [(26581, "tope")]
        completado, falta = td.completar_los_dobles(
            registros, trazas, servicios, bajado, "FAMISANAR"
        )
        assert (completado, falta) == (26581, 0)
        nuevo = registros[-1]
        assert (nuevo["SLNSERPRO"], nuevo["CRNCONOBJ"], nuevo["CROVALOBJ"]) == (
            "19993029-4", "SO0701", 26581,
        )  # fmt: skip
        assert "por más de lo que tiene facturado en el DGH" in nuevo["CRDOBSERV"]
        assert trazas[-1]["aviso"].startswith(td.AVISO_COMPLETADO_TOPE)
        assert sum(r["CROVALOBJ"] for r in registros) == 564869, "da lo que glosó FAMISANAR"
        facturado = _facturado(servicios)
        assert all(v <= facturado[k] for k, v in _por_servicio(registros).items())

    def test_el_renglon_que_quedaria_en_cero_sale_entero(self):
        """La sala de yesos: CO0601 por todo y TA0501 por $100."""
        servicios = {
            F2: [
                _linea("5DS004S1", "DERECHOS DE SALA DE YESOS", 1, 100300),
                _linea("FMQ0047-1", "VENDA DE YESO 3 X 5 YARDAS", 2, 25600, "FMQ0047-1"),
            ]
        }
        registros = [
            _registro(F2, "CO0601", "5DS004S1", 100300),
            _registro(F2, "TA0501", "5DS004S1", 100),
        ]
        trazas = [_traza(r) for r in registros]
        bajado, salen = td.topar_al_facturado(registros, trazas, servicios)
        assert [r["CRNCONOBJ"] for r in registros] == ["CO0601"]
        assert len(salen) == 1 and salen[0]["aviso"].startswith(td.AVISO_NO_VA)
        td.completar_los_dobles(registros, trazas, servicios, bajado, "FAMISANAR")
        assert [(r["CRNCONOBJ"], r["SLNSERPRO"], r["CROVALOBJ"]) for r in registros] == [
            ("CO0601", "5DS004S1", 100300),
            ("TA0501", "FMQ0047-1", 100),
        ]

    def test_lo_que_cabe_no_se_toca(self):
        servicios, registros = _metilprednisolona()
        registros = registros[:3]
        trazas = [_traza(r) for r in registros]
        assert td.topar_al_facturado(registros, trazas, servicios) == ([], [])
        assert [r["CROVALOBJ"] for r in registros] == [61471, 122942, 134572]

    def test_el_aviso_del_lote(self):
        servicios, registros = _metilprednisolona()
        bajado, _ = td.topar_al_facturado(registros, [_traza(r) for r in registros], servicios)
        (aviso,) = td.aviso_del_tope(bajado, "FAMISANAR", 0)
        assert (
            f"{F1} 19974253-2" in aviso and "$26.581 de más" in aviso and "NO CUADRA" not in aviso
        )
        (aviso,) = td.aviso_del_tope(bajado, "FAMISANAR", 1000)
        assert "$1.000 no caben" in aviso


# ─── El lote, de punta a punta por la pantalla ──────────────────────────────

_SIN_COBERTURA = (
    "Los dispositivos médicos que vienen relacionados o justificados en los soportes de cobro "
    "no están incluidos en la respectiva cobertura SERVICIO SIN COBERTURA "
)


def test_por_la_pantalla_con_el_export_del_23_nov(tmp_path):
    """El export con «SERVICIOS SGH»: los códigos salen con su sufijo, los
    crioprecipitados uno por renglón y la metilprednisolona topada y
    completada; el archivo da lo de FAMISANAR menos lo que repitió con el
    mismo código, y pasa las reglas."""
    from app.services import objeciones_dgh_service as svc

    glosas = [
        (F1, "CO0801", 39000, "Los apoyos diagnósticos relacionados en los soportes de cobro no "
         "están incluidos en la respectiva cobertura SERVICIO SIN COBERTURA MONITORIA FETAL "
         "ANTEPARTO CÓDIGO 897011 VALOR UNITARIO FACTURADO POR IPS $ 39,000"),
        *[(F1, "FA5703", 65800, f"AUD EXTRA - SE OBJETA {_CRIO} F3 G3 ACTIVIDAD IMPLICITA EN LA UCI "
           "AVALADA. SOBREFACTURADO.")] * 6,
        *[(F1, "SO0701", v, f"AUD EXTRA - NO SE RECONOCE {_METIL}, POR NO PERTINENCIA SEGÚN MANEJO")
          for v in (61471, 122942, 134572, 245884)],
        (F1, "CO0601", 2000, _SIN_COBERTURA + "JERINGA DESECHABLE 10 ML CÓDIGO FMQ0178-2 VALOR "
         "UNITARIO FACTURADO POR IPS $ 1,000"),
    ]  # fmt: skip
    wb = openpyxl.Workbook()
    wb.active.append(["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"])
    for g in glosas:
        wb.active.append(list(g))
    fam = io.BytesIO()
    wb.save(fam)

    dgh = openpyxl.Workbook()
    dgh.active.append(["SERVICIOS SGH", *_ENCABEZADOS])
    lineas = [
        ("897011S1", "MONITORIA FETAL ANTEPARTO - SESION", "897011", None, 1, 39000),
        ("912003S1", _CRIO, "912003", None, 1, 65800),
        ("912003S1", _CRIO, "912003", None, 1, 65800),
        ("912005S1", _CRIO, "912005", None, 1, 65800),
        ("19974253-2", _METIL, "19974253-2", "19974253-2", 3, 201858),
        ("19974253-2", _METIL, "19974253-2", "19974253-2", 1, 67286),
        ("19974253-2", _METIL, "19974253-2", "19974253-2", 4, 269144),
        ("FMQ0178-2", "JERINGA DESECHABLE 10 ML", "FMQ0178-2", "FMQ0178-2", 2, 2000),
        ("129A02H", "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE", "129A02", None, 3, 1315200),
    ]  # fmt: skip
    saldo = sum(v for *_, v in lineas)
    for codigo, nombre, cups, med, cant, valor in lineas:
        dgh.active.append([codigo, nombre, cups, nombre, med, F1, cant, valor, saldo])
    export = io.BytesIO()
    dgh.save(export)

    r = svc.procesar(
        [fam.getvalue()], export.getvalue(), entidad_id="famisanar", fecha="2026-11-26"
    )
    assert r.reglas_ok, r.fallas_reglas
    filas = list(openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx)).active.values)[1:]
    codigos = [f[10] for f in filas]
    assert "897011S1" in codigos and "897011" not in codigos
    assert sorted(c for c in codigos if c.startswith("912")) == ["912003S1", "912003S1", "912005S1"]
    glosado = sum(v for _, _, v, _ in glosas)
    assert r.valor_total == glosado - 3 * 65800, "sale solo lo que FAMISANAR repitió («F3 G3»)"
    suma = defaultdict(int)
    for f in filas:
        suma[f[10]] += int(f[13])
    assert suma["19974253-2"] == 538288, "la metilprednisolona, a lo facturado"
    assert any("servicio(s) glosados por más de lo que tienen facturado" in a for a in r.avisos)


# ─── 5. Los errores al grabar del 27-11: el copago con el residuo ───────────


def test_el_mensaje_con_el_residuo_del_copago_se_usa():
    """HUS0000587914 (documento 18). DGH redondeó el copago de la factura a la
    centena y dejó el residuo en la RESECCION: su mensaje dice 1.668.718, $38
    menos que su parte de la EPS al 88,5 %. Antes no se usaba ningún mensaje
    de la factura; ahora los cuatro, y lo que bajó se completa en los insumos y,
    lo que no cabe ahí, en el COLGAJO, que FAMISANAR no glosó («acomodar todo
    para que cuadre con los servicios», Yesid, 27-11-2026)."""
    from decimal import Decimal

    servicios = {
        F2: [
            _linea("FMQ0113", "CATETER INTRAVENOSO 20", 1, 5800, "FMQ0113"),
            _linea("FMQ3652", "SISTEMA CERRADO CON GEL SOLIDIFICANTE", 1, 37400, "FMQ3652"),
            _linea("FMQ0158", "EQUIPO DE BOMBA DE INFUSION", 1, 42800, "FMQ0158"),
            _linea("864205S1", "RESECCION TUMOR BENIGNO VULVA", 1, 1885600),
            _linea("FMQ4056", "EQUIPO PARA IRRIGACION DE UNA SOLA VIA", 1, 14300, "FMQ4056"),
            _linea("FMQ0952", "ELECTRODO ECG ADULTO", 5, 4000, "FMQ0952"),
            _linea("867201S1", "COLGAJO DE PIEL REGIONAL", 1, 361500),
        ]
    }
    registros = [
        _registro(F2, "AU0602", "FMQ0113", 5800, "18"),
        _registro(F2, "AU0602", "FMQ3652", 37400, "18"),
        _registro(F2, "AU0602", "FMQ0158", 42800, "18"),
        _registro(F2, "AU5802", "864205S1", 1885600, "18"),
    ]
    trazas = [_traza(r) for r in registros]
    mensajes = {"18": [5133, 33099, 37878, 1668718]}
    resultados = td.topar_y_completar(registros, trazas, servicios, mensajes, "FAMISANAR", {F2})
    (r,) = resultados
    assert not r.sin_usar and r.tasa == Decimal("0.885") and r.falta == 0
    assert [x["CROVALOBJ"] for x in registros[:4]] == [5133, 33099, 37878, 1668718]
    nuevos = {x["SLNSERPRO"]: (x["CRNCONOBJ"], x["CROVALOBJ"]) for x in registros[4:]}
    assert nuevos == {
        "867201S1": ("AU5802", 210577),
        "FMQ4056": ("AU0602", 12655),
        "FMQ0952": ("AU0602", 3540),
    }
    assert sum(x["CROVALOBJ"] for x in registros) == 1971600, "da lo que glosó FAMISANAR"
