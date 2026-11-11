"""Lo que salió en la prueba y error de «Validadores» (11-11-2026): las
herramientas de `tools/` que usa la página.

  · `tools/adres/validar_furips.py` — el Excel del ADRES (punto 4 y un menor
    del 10);
  · `tools/autorizaciones_rips.py` — el buscador de autorizaciones (punto 6);
  · `tools/validar_json_rips.py` — la revisión de estructura del RIPS, que
    ahora se ve en la página (punto 1).

Todo con archivos ficticios.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

RAIZ = Path(__file__).resolve().parents[2]
for carpeta in (RAIZ / "tools" / "adres", RAIZ / "tools"):
    if str(carpeta) not in sys.path:
        sys.path.insert(0, str(carpeta))

import autorizaciones_rips as aut  # noqa: E402
import validar_furips as vf  # noqa: E402
import validar_json_rips as val  # noqa: E402

N1 = "FURIPS168001039330111112026.txt"
N2 = "FURIPS268001039330111112026.txt"


def _valor_f1(campo, factura, sexo="M"):
    nro, _sec, _concepto, longmax, fmt, permitidos, oblig = campo
    if nro == 3:
        return factura
    if nro == 14:
        return sexo
    if permitidos:
        return sorted(permitidos)[0]
    if fmt == "fecha":
        return "15/05/2026"
    if fmt == "num":
        return "1"
    if fmt == "dir":
        return "CALLE 10 # 20 30"
    if fmt == "depto":
        return "68"
    if fmt == "mun":
        return "001"
    return "DATO"[: (longmax or 4)] if oblig == "SI" else ""


def _valor_f2(campo, factura):
    nro, _concepto, _longmax, fmt, oblig = campo
    if nro == 1:
        return factura
    if nro in (2, 3):
        return "1"
    if fmt == "num":
        return "1000"
    return "1" if oblig == "SI" else ""


def _paquete(carpeta: Path, facturas, sexos=None) -> Path:
    sexos = sexos or {}
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / N1).write_text(
        "\n".join(",".join(_valor_f1(c, f, sexos.get(f, "M")) for c in vf.E1) for f in facturas)
        + "\n",
        encoding="latin-1",
    )
    (carpeta / N2).write_text(
        "\n".join(",".join(_valor_f2(c, f) for c in vf.E2) for f in facturas) + "\n",
        encoding="latin-1",
    )
    return carpeta


def _validar(raiz: Path):
    """Lo mismo que hace el validador de la página, sin los PDF."""
    f1, f2 = vf.descubrir_archivos_furips(raiz)
    registros, obs1 = vf.leer_furips1(f1)
    lineas, obs2 = vf.leer_furips2(f2)
    soportes = vf.descubrir_soportes(raiz)
    resultados = []
    for clave in sorted(set(registros) | set(soportes) | set(lineas)):
        res = vf.ResultadoFactura(factura=clave)
        res.archivos = sorted(soportes.get(clave, []))
        res.carpeta = res.archivos[0].parent if res.archivos else None
        res.lineas_f2 = lineas.get(clave, [])
        regs = registros.get(clave, [])
        res.registro_f1 = regs[0] if regs else None
        vf.validar_malla_f1(res)
        vf.validar_furips2(res)
        vf.analizar_carpeta(res, sin_pdf=True)
        vf.cruzar_soportes(res)
        resultados.append(res)
    return resultados, obs1 + obs2


# ═══════════════════════════════════════════════════════════════════════
#  Punto 4 — el Excel del ADRES
# ═══════════════════════════════════════════════════════════════════════
class TestElExcelDelAdresNoSeDemoraMasDeLoQueCrece:
    """100 reclamaciones, 19 s; 400, 3 min 35 s; 2.000 no terminaron en 16
    minutos. La causa: se le preguntaba a la hoja dónde terminaba antes de
    escribir CADA renglón, y esa pregunta recorre todas sus celdas."""

    def test_no_se_le_pregunta_a_la_hoja_donde_termina_en_cada_renglon(self, tmp_path, monkeypatch):
        resultados, obs = _validar(_paquete(tmp_path / "p", [f"HUS98{n:04d}" for n in range(30)]))
        veces = {"n": 0}
        original = Worksheet.max_row

        def contando(self):
            veces["n"] += 1
            return original.fget(self)

        monkeypatch.setattr(Worksheet, "max_row", property(contando))
        salida = vf.generar_excel(resultados, obs, tmp_path / "informe.xlsx")
        monkeypatch.setattr(Worksheet, "max_row", original)

        renglones = sum(ws.max_row for ws in load_workbook(salida).worksheets)
        assert renglones > 3000  # 30 reclamaciones ya son miles de renglones
        # Una vez por hoja (el filtro) y poco más: nunca una por renglón.
        assert veces["n"] <= 20, f"se preguntó {veces['n']} veces por el final de la hoja"

    def test_el_formato_de_cada_celda_sigue_siendo_el_de_siempre(self, tmp_path):
        """El libro sale igual: se comparó celda por celda contra el de antes
        con siete paquetes ficticios. Aquí queda fijado lo que se ve."""
        resultados, obs = _validar(
            _paquete(tmp_path / "p", ["HUS980001", "HUS980002"], sexos={"HUS980002": "X"})
        )
        wb = load_workbook(vf.generar_excel(resultados, obs, tmp_path / "informe.xlsx"))
        assert wb.sheetnames == [
            "RESUMEN",
            "HALLAZGOS",
            "FURIPS1 CAMPOS",
            "FURIPS2 LINEAS",
            "CRUCE SOPORTES",
            "SOPORTES",
            "LEYENDA",
        ]
        resumen = wb["RESUMEN"]
        assert resumen.max_row == 3 and resumen.auto_filter.ref == "A1:U3"
        # Una celda cualquiera: borde, letra 10, arriba y con salto de renglón.
        factura = resumen["A2"]
        assert (factura.value, factura.font.sz, factura.font.b) == ("HUS980001", 10, False)
        assert (factura.alignment.vertical, factura.alignment.wrap_text) == ("top", True)
        assert factura.border.left.style == "thin" and factura.fill.fill_type is None
        # Una de plata: con separador de miles y a la derecha.
        plata = resumen["H2"]
        assert isinstance(plata.value, int) and plata.number_format == "#,##0"
        assert (plata.alignment.horizontal, plata.alignment.vertical) == ("right", "top")
        # La del estado: el color de «CON ERRORES».
        estado = resumen["T2"]
        assert estado.value == "CON ERRORES"
        assert estado.fill.fgColor.rgb.endswith("FFC7CE")
        assert estado.font.color.rgb.endswith("9C0006") and estado.font.b
        assert estado.border.left.style == "thin" and estado.alignment.wrap_text
        # Y en las demás hojas el renglón siguiente va justo debajo.
        campos = wb["FURIPS1 CAMPOS"]
        assert campos.max_row == 1 + 2 * len(vf.E1)
        assert [campos.cell(r, 1).value for r in (2, 103, 104, 205)] == [
            "HUS980001",
            "HUS980001",
            "HUS980002",
            "HUS980002",
        ]
        ok = campos["G4"]
        assert ok.value == "OK" and ok.fill.fgColor.rgb.endswith("C6EFCE")
        hallazgos = wb["HALLAZGOS"]
        assert hallazgos["C2"].value == "ERROR" and hallazgos["C2"].fill.fgColor.rgb.endswith(
            "FFC7CE"
        )
        assert all(c.value is not None for c in hallazgos["A"][: hallazgos.max_row])

    def test_el_sexo_invalido_se_sigue_cazando(self, tmp_path):
        resultados, _ = _validar(
            _paquete(tmp_path / "p", ["HUS980001", "HUS980002"], sexos={"HUS980002": "X"})
        )
        por_factura = {
            r.factura: {h.campo for h in r.hallazgos if h.severidad == vf.ERROR} for r in resultados
        }
        assert "14" in por_factura[vf.norm_factura("HUS980002")]
        assert "14" not in por_factura[vf.norm_factura("HUS980001")]


class TestLaCarpetaDeLosSoportes:
    """Menor del punto 10: el Excel de la página mostraba la carpeta temporal
    del motor."""

    def test_como_la_reconoce_el_auditor(self, tmp_path):
        raiz = tmp_path / "trabajo"
        (raiz / "ADRES" / "HUS1").mkdir(parents=True)
        assert vf._carpeta_para_mostrar(raiz / "ADRES" / "HUS1", raiz) == "ADRES/HUS1"
        assert vf._carpeta_para_mostrar(raiz, raiz) == "(lo que subió)"
        assert vf._carpeta_para_mostrar(None, raiz) == ""
        # Fuera de lo subido no se inventa una ruta: solo el nombre.
        assert vf._carpeta_para_mostrar(tmp_path / "otra" / "HUS2", raiz) == "HUS2"

    def test_el_bot_de_doble_clic_sigue_viendo_la_ruta_completa(self, tmp_path):
        carpeta = tmp_path / "ADRES" / "HUS1"
        assert vf._carpeta_para_mostrar(carpeta, None) == str(carpeta)

    def test_en_el_excel_va_relativa_solo_si_se_pide(self, tmp_path):
        raiz = _paquete(tmp_path / "trabajo", ["HUS980001"])
        soporte = raiz / "HUS980001"
        soporte.mkdir()
        (soporte / "HUS980001_FACTURA.pdf").write_bytes(b"%PDF-1.4\n% ficticio\n")
        resultados, obs = _validar(raiz)

        def carpeta_del_excel(**mas):
            salida = vf.generar_excel(resultados, obs, tmp_path / f"i{len(mas)}.xlsx", **mas)
            return load_workbook(salida)["SOPORTES"]["B2"].value

        assert carpeta_del_excel(relativo_a=raiz) == "HUS980001"
        assert carpeta_del_excel() == str(soporte)


# ═══════════════════════════════════════════════════════════════════════
#  Punto 6 — el buscador de autorizaciones
# ═══════════════════════════════════════════════════════════════════════
def _rips(factura="HUS970021", autorizaciones=("AUT-1", None)):
    return {
        "numDocumentoIdObligado": "900006037",
        "numFactura": factura,
        "usuarios": [
            {
                "tipoDocumentoIdentificacion": "CC",
                "numDocumentoIdentificacion": "63500111",
                "servicios": {
                    "consultas": [
                        {"codConsulta": "890201", "vrServicio": 68000, "numAutorizacion": a}
                        for a in autorizaciones
                    ]
                },
            }
        ],
    }


CUV = {"ResultState": True, "NumFactura": "HUS970022", "CodigoUnicoValidacion": "a" * 96}
CALLADO = {"log": lambda *_a, **_k: None}


def _escribir(ruta: Path, datos) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(datos if isinstance(datos, bytes) else json.dumps(datos).encode("utf-8"))
    return ruta


class TestElBuscadorDeAutorizaciones:
    def test_el_cuv_se_reconoce(self, tmp_path):
        with pytest.raises(ValueError, match="no es un RIPS: parece el CUV"):
            aut.analizar_archivo(_escribir(tmp_path / "CUV.json", CUV), **CALLADO)
        assert aut.parece_cuv(CUV) and not aut.parece_cuv(_rips()) and not aut.parece_cuv([])

    def test_el_que_no_es_json_lo_dice_en_claro(self, tmp_path):
        """Antes: «Expecting value: line 1 column 1 (char 0)»."""
        with pytest.raises(ValueError) as e:
            aut.analizar_archivo(_escribir(tmp_path / "malo.json", b"no soy json"), **CALLADO)
        assert str(e.value) == "no es un JSON, o está dañado"

    def test_el_rips_con_tildes_en_la_codificacion_vieja_se_lee(self, tmp_path):
        datos = _rips()
        datos["usuarios"][0]["servicios"]["consultas"][0]["nota"] = "ÑANDÚ"
        ruta = _escribir(
            tmp_path / "viejo.json", json.dumps(datos, ensure_ascii=False).encode("latin-1")
        )
        resumen, filas = aut.analizar_archivo(ruta, **CALLADO)
        assert resumen["factura"] == "HUS970021" and len(filas) == 2

    def test_si_no_se_leyo_ningun_servicio_alertas_no_dice_que_todo_esta_bien(self, tmp_path):
        """Con solo el CUV, la hoja ALERTAS decía «Sin hallazgos: todos los
        servicios traen su autorización y coinciden»."""
        _escribir(tmp_path / "e" / "CUV.json", CUV)
        salida = tmp_path / "informe.xlsx"
        aut.procesar([str(tmp_path / "e")], str(salida), **CALLADO)
        alertas = load_workbook(salida)["ALERTAS"]["A2"].value
        assert alertas == "No se leyó ningún servicio: mire la hoja RESUMEN."
        assert "Sin hallazgos" not in alertas

    def test_con_servicios_y_todos_en_regla_si_lo_dice(self, tmp_path):
        _escribir(tmp_path / "e" / "RIPS.json", _rips(autorizaciones=("AUT-1", "AUT-1")))
        salida = tmp_path / "informe.xlsx"
        aut.procesar([str(tmp_path / "e")], str(salida), **CALLADO)
        assert load_workbook(salida)["ALERTAS"]["A2"].value == (
            "Sin hallazgos: todos los servicios traen su autorización y coinciden."
        )

    def test_analizar_dice_que_se_leyo_y_que_no(self, tmp_path):
        _escribir(tmp_path / "e" / "A" / "RIPS.json", _rips("HUS970021"))
        _escribir(tmp_path / "e" / "B" / "RIPS.json", _rips("HUS970022"))
        _escribir(tmp_path / "e" / "B" / "CUV.json", CUV)
        resumenes, detalle, ilegibles = aut.analizar(
            [str(tmp_path / "e")], relativo_a=tmp_path / "e", **CALLADO
        )
        assert [r["factura"] for r in resumenes] == ["HUS970021", "HUS970022"]
        assert [r["ruta"] for r in resumenes] == ["A/RIPS.json", "B/RIPS.json"]
        assert len(detalle) == 4
        assert ilegibles == [
            ("CUV.json", "no es un RIPS: parece el CUV (la respuesta del Ministerio)")
        ]

    def test_sin_pedirlo_la_ruta_sigue_completa_para_el_bot(self, tmp_path):
        ruta = _escribir(tmp_path / "RIPS.json", _rips())
        resumen, _ = aut.analizar_archivo(ruta, **CALLADO)
        assert resumen["ruta"] == str(ruta.resolve())

    def test_el_informe_se_escribe_con_lo_que_devolvio_analizar(self, tmp_path):
        _escribir(tmp_path / "e" / "RIPS.json", _rips())
        partes = aut.analizar([str(tmp_path / "e")], **CALLADO)
        salida = tmp_path / "sub" / "informe.xlsx"
        aut.informe_de(*partes, str(salida))
        assert load_workbook(salida).sheetnames == ["RESUMEN", "DETALLE", "ALERTAS"]


# ═══════════════════════════════════════════════════════════════════════
#  Punto 1 — la revisión de estructura, ahora a la vista
# ═══════════════════════════════════════════════════════════════════════
def test_los_hallazgos_de_estructura_van_con_sus_tildes():
    """El validador de estructura solo se usaba por consola y sus textos iban
    sin tildes («Campo obligatorio que viene vacio»). Ahora salen en la página."""
    servicio = {
        "codPrestador": "123",
        "grupoServicios": "99",
        "fechaInicioAtencion": "2026-11-03",
        "conceptoRecaudo": "05",
        "valorPagoModerador": 0,
    }
    datos = {
        "numDocumentoIdObligado": "900006037",
        "numFactura": "HUS970003",
        "tipoNota": "ZZ",
        "numNota": None,
        "usuarios": [{"servicios": {"consultas": [servicio]}}],
    }
    hallazgos = val.revisar_estructura(datos)
    textos = " ".join(f"{h.detalle} {h.solucion}" for h in hallazgos)
    for con_tilde in ("vacío", "código", "válido", "Valores válidos", "habilitación", "informó"):
        assert con_tilde in textos, con_tilde
    for sin_tilde in ("vacio", "codigo", "valido", "habilitacion", "numero", "atencion"):
        assert sin_tilde not in textos, sin_tilde


def test_el_validador_de_estructura_no_le_grita_al_rips_real():
    """El caso real: el RIPS que entregó el sistema de facturación."""
    real = json.loads(
        (RAIZ / "tests" / "fixtures" / "rips" / "Rips_HUS558039.json").read_text("utf-8")
    )
    assert val.revisar_estructura(real) == []
