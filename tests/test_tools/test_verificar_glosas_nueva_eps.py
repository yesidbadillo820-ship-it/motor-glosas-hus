"""Pruebas de tools/verificar_glosas_nueva_eps.py: la verificación de las facturas de NUEVA
EPS de un Excel, en las carpetas de radicación de \\\\Prime, con los 8 puntos que Yesid
escribió en la Hoja2 del Excel NUEVA_EPS_GLOSAS (16-12-2026).

Todo es inventado: el paciente, las facturas, los envíos y las autorizaciones. La forma de
cada archivo es la de los paquetes reales de NUEVA EPS de la sesión (ENV-241772): el RIPS
de la Res. 2275, el ResultadosDoker, la FEV, la autorización nueva de NUEVA EPS con el
«TIPO AFILIADO» y el régimen, y los nombres <TIPO>_900006037_<factura>.pdf.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date, datetime
from pathlib import Path, PureWindowsPath

import pytest

_RAIZ = Path(__file__).resolve().parents[2]
_MOTOR = _RAIZ / "tools" / "verificar_glosas_nueva_eps.py"

NIT = "900006037"
DOC = "1000222333"
NOV = "11. NOVIEMBRE 2026 - SOPORTES RADICACION"
DIC = "12. DICIEMBRE  2026 - SOPORTES RADICACION"  # con los dos espacios del de verdad


def _cargar():
    spec = importlib.util.spec_from_file_location("verificar_glosas_nueva_eps", _MOTOR)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # las dataclasses buscan su módulo aquí
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mod():
    return _cargar()


# --------------------------- los archivos de prueba --------------------------


def _pdf(ruta: Path, hojas: list[str]) -> Path:
    fitz = pytest.importorskip("fitz")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    for texto in hojas:
        doc.new_page().insert_text((30, 40), texto, fontsize=7)
    doc.save(str(ruta))
    doc.close()
    return ruta


def _rips(factura, consultas=(), procedimientos=(), otros=(), tipo_usuario="04", doc=DOC):
    """consultas: (cod, aut, valor, modalidad); procedimientos: (cod, aut, valor);
    otros: (cod, nombre, cantidad, aut, valor, tipoOS)."""
    return {
        "numDocumentoIdObligado": NIT,
        "numFactura": factura,
        "usuarios": [
            {"tipoDocumentoIdentificacion": "CC", "numDocumentoIdentificacion": doc,
             "tipoUsuario": tipo_usuario,
             "servicios": {
                 "consultas": [
                     {"codConsulta": c, "numAutorizacion": a, "vrServicio": v,
                      "valorPagoModerador": 0, "modalidadGrupoServicioTecSal": m,
                      "fechaInicioAtencion": "2026-11-24 13:44"}
                     for c, a, v, m in consultas],
                 "procedimientos": [
                     {"codProcedimiento": c, "numAutorizacion": a, "vrServicio": v,
                      "valorPagoModerador": 0, "modalidadGrupoServicioTecSal": "01",
                      "fechaInicioAtencion": "2026-11-24 13:44"}
                     for c, a, v in procedimientos],
                 "otrosServicios": [
                     {"codTecnologiaSalud": c, "nomTecnologiaSalud": n, "cantidadOS": k,
                      "numAutorizacion": a, "vrServicio": v, "valorPagoModerador": 0,
                      "tipoOS": t, "fechaSuministroTecnologia": "2026-11-24 13:44"}
                     for c, n, k, a, v, t in otros],
             }}
        ],
    }  # fmt: skip


def _cuv(factura):
    return {"ResultState": True, "ProcesoId": 1, "NumFactura": factura,
            "CodigoUnicoValidacion": "c0ffee", "FechaRadicacion": "2026-12-07T18:54:37+00:00",
            "ResultadosValidacion": []}  # fmt: skip


def _fev(factura, total):
    return (
        f"FACTURA ELECTRONICA DE VENTA {factura}\nCUFE: abc123\nPaciente CC {DOC}\n"
        f"VALOR SUBTOTAL DE SERVICIOS PRESTADOS $ {total},00\n"
        f"VALOR TOTAL ORDEN DE SERVICIO\n$ {total},00"
    )


def _autorizacion(aut, filas=(), estancia=None, afiliado="BENEFICIARIO (SISBEN-1)",
                  regimen="SUBSIDIADO", doc=DOC):  # fmt: skip
    """La autorización nueva de NUEVA EPS, con el tipo de afiliado y el régimen."""
    renglones = ["Código", "Cantidad", "Descripción Servicio"]
    for cod, cant, desc in filas:
        renglones += [cod, str(cant), desc]
    if estancia:
        dias, cod = estancia
        renglones.append(
            f"Estancia de {dias} día(s) desde el 24/11/2026 por INTERNACIÓN ADULTOS COMPLEJIDAD"
            f" ALTA HABITACION MÚLTIPLE [{cod}]"
        )
    else:
        renglones.append("Estancia de  día(s) desde el  por   []")
    cuerpo = "\n".join(renglones)
    return (
        f"NUEVA E.P.S. S.A. - {regimen} SERVICIOS\nTIPO AFILIADO:\n{afiliado}\n"
        "TELEFONO AFILIADO: (7)-6000000\n"
        f"Autorizada el:\n25/11/2026\nN° Autorización: (POS) 5251-{aut}\nCódigo Eps:\n"
        f"Afiliado:\nCC {doc}\nUbicación del paciente:\nHOSPITALIZACION\n{cuerpo}\n"
        "Afiliado No Cancela Ningun Valor por concepto de Pago Moderador o Copago\n"
        "Autorizador: FULANO DE TAL\nAutorización Servicios\n"
        # El aviso legal nombra los dos regímenes: no dice cuál es el del paciente.
        "Este documento aplica para el régimen subsidiado y para el régimen contributivo."
    )


def _paquete(prime: Path, mes: str, env: str, factura: str, *, rips=None, cuv=True, pdfs=None,
             rips_nombre=None) -> Path:  # fmt: skip
    """Una carpeta ENV-… de radicación, como las de \\\\Prime, con RIPS\\ y SOPORTES\\."""
    carpeta = prime / mes / env
    (carpeta / "RIPS").mkdir(parents=True, exist_ok=True)
    (carpeta / "SOPORTES").mkdir(parents=True, exist_ok=True)
    if rips is not False:
        datos = (
            rips
            if rips is not None
            else _rips(factura, procedimientos=[("890701", "331960519", 1500000)])
        )
        (carpeta / "RIPS" / (rips_nombre or f"Rips_{factura}.json")).write_text(
            json.dumps(datos), encoding="utf-8"
        )
    if cuv:
        (carpeta / "RIPS" / f"ResultadosDoker_{factura}_071226135437271.json").write_text(
            json.dumps(_cuv(factura)), encoding="utf-8"
        )
    if pdfs is None:
        pdfs = {
            "FEV": [_fev(factura, "1.500.000")],
            "HEV": [f"HISTORIA CLINICA\nPaciente: CC {DOC}\nNOTAS DE EVOLUCION\nEXAMEN FISICO"],
            "PDE": [_autorizacion("331960519", [("890701", 1, "CONSULTA DE URGENCIAS")])],
        }
    for tipo, hojas in pdfs.items():
        _pdf(carpeta / "SOPORTES" / f"{tipo}_{NIT}_{factura}.pdf", hojas)
    return carpeta


_TITULOS = ["FACTURA", "FAC", "REGIMEN", "VALOR FACTURA", "FECHA DE FACTURA",
            "FECHA DE RADICACION", "ENVIO"]  # fmt: skip


def _excel(ruta: Path, filas: list[list], titulos=_TITULOS, arriba: list | None = None) -> Path:
    """El Excel de Yesid: la hoja FACTURAS y la Hoja2 con lo que pidió."""
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "FACTURAS"
    if arriba:
        ws.append(arriba)
    ws.append(titulos)
    for fila in filas:
        ws.append(fila)
    wb.create_sheet("Hoja2")["B2"] = "NUMERO DE AUTORIZACION DEL PDE Y TIPO AFILIADO"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    return ruta


def _fila(factura="HUS0000700001", envio=240001.0, regimen="SUBSIDIADO", valor=1500000,
          radicada=datetime(2026, 11, 20)):  # fmt: skip
    fac = "HUS" + factura[3:].lstrip("0")
    return [factura, fac, regimen, valor, datetime(2026, 11, 2), radicada, envio]


def _correr(mod, tmp_path, filas, carpetas=(NOV, DIC), *, ocr=False, nuevo=False):
    """Corre la verificación entera, como la corre Yesid, y devuelve las facturas."""
    excel = _excel(tmp_path / "entrada" / "NUEVA_EPS_GLOSAS.xlsx", filas)
    vs, _avisos = mod.leer_excel(excel)
    salida = tmp_path / "salida"
    lector = mod.rpn.Lector(salida, ocr=ocr)
    ruta = mod.correr(vs, [tmp_path / "Prime" / c for c in carpetas], salida, excel, lector,
                      buscar_de_nuevo=nuevo, avisar=lambda *_a: None)  # fmt: skip
    return vs, ruta


def _tipos(v, nivel=None):
    return [h.tipo for h in v.f.hallazgos if nivel is None or h.nivel == nivel]


# --------------------------- el Excel de Yesid -------------------------------


def test_lee_el_excel_por_los_titulos(mod, tmp_path):
    """Por los títulos, en cualquier orden y aunque haya un renglón encima; el ENVIO que
    Excel guarda como 240001.0 queda «240001», y la FAC sale de la FACTURA si no viene."""
    ruta = _excel(
        tmp_path / "NUEVA_EPS_GLOSAS.xlsx",
        [
            [240001.0, "HUS0000700001", 1500000, "SUBSIDIADO", datetime(2026, 11, 20)],
            [None, None, None, None, None],
            [240002, None, 100, "SUBSIDIADO", None],
            [240001, "HUS700001", 1, "SUBSIDIADO", None],
            [240003, "HUS0000700003", "1.234.567", "CONTRIBUTIVO", "20/11/2026"],
        ],
        titulos=["ENVIO", "FACTURA", "VALOR FACTURA", "REGIMEN", "FECHA DE RADICACIÓN"],
        arriba=["FACTURAS NUEVA EPS PARA VERIFICAR"],
    )
    vs, avisos = mod.leer_excel(ruta)
    assert [(v.fila, v.fac, v.envio, v.norm, v.valor, v.regimen) for v in vs] == [
        (3, "HUS700001", "240001", "700001", 1500000.0, "SUBSIDIADO"),
        (7, "HUS700003", "240003", "700003", 1234567.0, "CONTRIBUTIVO"),
    ]
    assert vs[0].numero == "HUS700001" and vs[0].fecha_radicacion == datetime(2026, 11, 20)
    assert avisos == [
        "renglón 5: sin número de factura (no se revisa)",
        "renglón 6: HUS700001 ya está en el renglón 3 (va una vez)",
    ]


def test_el_excel_sin_la_hoja_o_sin_los_titulos(mod, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    wb.active.title = "Hoja1"
    wb.save(tmp_path / "sin_hoja.xlsx")
    with pytest.raises(ValueError, match="no trae la hoja FACTURAS"):
        mod.leer_excel(tmp_path / "sin_hoja.xlsx")
    ruta = _excel(tmp_path / "sin_titulos.xlsx", [["x"]], titulos=["FACTURA", "VALOR"])
    with pytest.raises(ValueError, match="FACTURA y ENVIO"):
        mod.leer_excel(ruta)


def test_busca_el_excel_de_glosas_y_no_el_temporal(mod, tmp_path):
    for nombre in ("NUEVA_EPS_GLOSAS.xlsx", "nueva_eps_glosas (2).xlsx",
                   "~$NUEVA_EPS_GLOSAS.xlsx", "OTRO.xlsx"):  # fmt: skip
        (tmp_path / nombre).write_bytes(b"x")
    hallados = sorted(p.name for p in mod.buscar_excel([tmp_path, tmp_path / "no existe"]))
    assert hallados == ["NUEVA_EPS_GLOSAS.xlsx", "nueva_eps_glosas (2).xlsx"]


# --------------------------- buscar cada factura en \\Prime ------------------


def test_halla_la_factura_en_la_carpeta_de_su_envio(mod, tmp_path):
    """Primero el mes en que se radicó; dentro, solo las ENV-… de los envíos del Excel.
    Si la factura está también en otro envío, se usa el de su envío y la nota lo dice."""
    prime = tmp_path / "Prime"
    bueno = _paquete(prime, NOV, "ENV-240001-OK", "HUS700001")
    _paquete(prime, DIC, "ENV-240777-OK", "HUS700001")  # se volvió a radicar después
    vs, _ = _correr(mod, tmp_path, [_fila()])
    v = vs[0]
    assert v.paquete == bueno and v.f is not None
    assert all(bueno in p.parents for p in v.archivos)
    assert len(v.archivos) == 5  # RIPS, CUV y 3 PDF
    assert mod.OTRO_ENVIO not in _tipos(v)
    # El otro envío no es de ninguna factura del Excel: ni se entró.
    assert not any("ENV-240777" in n for n in v.notas)


def test_la_que_no_esta_en_su_envio_se_busca_en_todas(mod, tmp_path):
    prime = tmp_path / "Prime"
    otro = _paquete(prime, DIC, "ENV-240777-OK", "HUS700001")
    vs, _ = _correr(mod, tmp_path, [_fila()])
    v = vs[0]
    assert v.paquete == otro
    assert mod.OTRO_ENVIO in _tipos(v, mod.rpn.AMARILLO)


def test_la_que_no_esta_y_la_corrida_siguiente(mod, tmp_path, monkeypatch):
    """La que no se halló queda en NO HALLADAS. La corrida siguiente no la vuelve a buscar
    (recorrer \\\\Prime otra vez es lo lento), salvo con --buscar-de-nuevo."""
    openpyxl = pytest.importorskip("openpyxl")
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001")
    filas = [_fila(), _fila("HUS0000700009", envio=240009)]
    vs, ruta = _correr(mod, tmp_path, filas)
    assert [v.estado for v in vs] == [mod.SIN_HALLAZGOS, mod.NO_HALLADA]
    no = [
        [c.value for c in f]
        for f in openpyxl.load_workbook(ruta)["NO HALLADAS"].iter_rows(min_row=2)
    ]
    assert [x[:3] for x in no] == [[3, "HUS0000700009", "240009"]]

    def no_busques(*_a, **_k):
        raise AssertionError("volvió a recorrer \\\\Prime")

    monkeypatch.setattr(mod, "_buscar", no_busques)
    vs, _ = _correr(mod, tmp_path, filas)
    assert vs[0].paquete is not None and vs[1].paquete is None
    assert "--buscar-de-nuevo" in " ".join(vs[1].notas)
    monkeypatch.undo()
    _paquete(tmp_path / "Prime", NOV, "ENV-240009-OK", "HUS700009")
    vs, _ = _correr(mod, tmp_path, filas, nuevo=True)
    assert vs[1].paquete is not None


def test_con_otras_carpetas_solo_se_busca_otra_vez_lo_que_no_se_hallo(mod, tmp_path, monkeypatch):
    """Las mismas carpetas en otro orden no son otra búsqueda. Con una carpeta más, lo
    hallado se mira en su carpeta y solo lo que no se halló se busca otra vez."""
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001")
    filas = [_fila(), _fila("HUS0000700009", envio=240009)]
    vs, _ = _correr(mod, tmp_path, filas, carpetas=(NOV, DIC))
    assert vs[1].paquete is None
    buscadas: list[str] = []
    original = mod._buscar

    def anotar_y_buscar(pendientes, *a, **k):
        buscadas.extend(v.fac for v in pendientes)
        return original(pendientes, *a, **k)

    monkeypatch.setattr(mod, "_buscar", anotar_y_buscar)
    vs, _ = _correr(mod, tmp_path, filas, carpetas=(DIC, NOV))
    assert buscadas == [] and vs[0].paquete is not None and vs[1].paquete is None
    octubre = "10. OCTUBRE 2026 - SOPORTES RADICACION"
    _paquete(tmp_path / "Prime", octubre, "ENV-240009-OK", "HUS700009")
    vs, _ = _correr(mod, tmp_path, filas, carpetas=(NOV, DIC, octubre))
    assert buscadas == ["HUS700009"]
    assert vs[0].paquete is not None and vs[1].paquete is not None


def test_el_archivo_sin_numero_se_toma_por_su_carpeta(mod, tmp_path):
    """Una carpeta HUS<factura> dentro del envío: lo que no dice el número es de ella."""
    prime = tmp_path / "Prime"
    env = _paquete(prime, NOV, "ENV-240001-OK", "HUS700001", rips=False)
    (env / "HUS700001").mkdir()
    (env / "HUS700001" / "rips.json").write_text(
        json.dumps(_rips("HUS700001", procedimientos=[("890701", "331960519", 1500000)])),
        encoding="utf-8",
    )
    (env / "HUS700002").mkdir()  # otra factura: no se entra
    (env / "HUS700002" / "rips.json").write_text("{}", encoding="utf-8")
    vs, _ = _correr(mod, tmp_path, [_fila()])
    assert [p.name for p in vs[0].f.rips] == ["rips.json"]
    assert mod.rpn.SIN_RIPS not in _tipos(vs[0])


# --------------------------- el RIPS y el CUV de la factura ------------------


def test_el_rips_se_toma_por_lo_que_trae_adentro(mod, tmp_path):
    """El RIPS de otra factura en la carpeta no se usa (rojo), y el mismo JSON en .json y
    en .txt cuenta una vez (NE-18)."""
    prime = tmp_path / "Prime"
    env = _paquete(prime, NOV, "ENV-240001-OK", "HUS700001")
    (env / "RIPS" / "Rips_HUS700001.txt").write_text(
        (env / "RIPS" / "Rips_HUS700001.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (env / "RIPS" / "Rips_HUS700001_viejo.json").write_text(
        json.dumps(_rips("HUS700005")), encoding="utf-8"
    )
    vs, _ = _correr(mod, tmp_path, [_fila()])
    v = vs[0]
    assert [p.name for p in v.f.rips] == ["Rips_HUS700001.json"]
    assert _tipos(v, mod.rpn.ROJO) == [mod.rpn.RIPS_DE_OTRA]
    assert "Rips_HUS700001.txt es copia de Rips_HUS700001.json" in " ".join(v.notas)


def test_el_mismo_numero_escrito_con_ceros_no_es_de_otra(mod, tmp_path):
    rips = _rips("HUS0000700001", procedimientos=[("890701", "331960519", 1500000)])
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001", rips=rips)
    vs, _ = _correr(mod, tmp_path, [_fila()])
    assert mod.rpn.RIPS_DE_OTRA not in _tipos(vs[0])
    assert "escrito distinto" in " ".join(vs[0].notas)
    assert vs[0].estado == mod.SIN_HALLAZGOS


# --------------------------- los 8 puntos ------------------------------------


def test_la_factura_completa_y_sus_8_puntos(mod, tmp_path):
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001")
    vs, _ = _correr(mod, tmp_path, [_fila()])
    v = vs[0]
    assert v.estado == mod.SIN_HALLAZGOS, [h.detalle for h in v.f.hallazgos]
    p = v.puntos
    assert p["aut"] == "331960519"
    assert p["afiliado"] == (
        "BENEFICIARIO (SISBEN-1); régimen: Excel SUBSIDIADO, PDE SUBSIDIADO,"
        " RIPS tipo de usuario 04 (subsidiado)"
    )
    assert p["sat"].startswith("No:")
    assert p["cruce"] == (
        "el servicio con número de autorización cuadra con el PDE."
        " El PDE trae el documento del paciente del RIPS"
    )
    assert (p["estancia"], p["domiciliaria"], p["fmq"]) == ("no cobra estancia", "no hay", "no hay")
    assert p["tipos"] == "FEV, HEV, PDE — 3 PDF"
    assert p["tipificacion"] == "bien 3 de 3"


@pytest.mark.parametrize(
    "texto, esperado",
    [
        # La forma del PDE real: el valor en el renglón de abajo, con el SISBEN.
        ("TIPO AFILIADO:\nBENEFICIARIO (SISBEN-1)\nNUEVA E.P.S. S.A. - SUBSIDIADO SERVICIOS",
         ("BENEFICIARIO", "SISBEN-1", {"SUBSIDIADO"})),
        # Otra forma: la categoría aparte, y el régimen con dos puntos.
        ("TIPO AFILIADO: COTIZANTE\nCATEGORIA AFILIADO: A\nRÉGIMEN: CONTRIBUTIVO",
         ("COTIZANTE", "A", {"CONTRIBUTIVO"})),
        # La IPS primaria y la tabla de la BDUA también dicen el régimen.
        ("SUBSIDIADO-E.S.E. HOSPITAL DE PRUEBA\nACTIVO  SUBSIDIADO  01/01/2020  31/12/2999",
         ("", "", {"SUBSIDIADO"})),
        # El aviso legal y el teléfono no dicen nada; la «A» de «A LA» no es una categoría.
        ("Aplica para el régimen subsidiado y el régimen contributivo.\n"
         "CATEGORIA AFILIADO:\nTELEFONO AFILIADO: (7)-6000000 A LA ESPERA",
         ("", "", set())),
    ],
)  # fmt: skip
def test_tipo_de_afiliado_y_regimen_del_pde(mod, texto, esperado):
    afi = mod.leer_afiliacion(texto)
    assert (afi["tipo"], afi["categoria"], set(afi["regimenes"])) == esperado


def test_el_regimen_que_no_cuadra_es_amarillo(mod, tmp_path):
    rips = _rips("HUS700001", procedimientos=[("890701", "331960519", 1500000)], tipo_usuario="01")
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001", rips=rips)
    vs, _ = _correr(mod, tmp_path, [_fila(regimen="SUBSIDIADO")])
    v = vs[0]
    assert _tipos(v, mod.rpn.AMARILLO) == [mod.REGIMEN_DISTINTO]
    assert v.puntos["afiliado"].endswith("RIPS tipo de usuario 01 (contributivo); NO CUADRA")
    assert "Lo propuso Claude" in v.f.hallazgos[0].detalle


def test_la_afiliacion_por_sat(mod, tmp_path):
    pdfs = {
        "FEV": [_fev("HUS700001", "1.500.000")],
        "PDE": [_autorizacion("331960519", [("890701", 1, "CONSULTA DE URGENCIAS")]),
                "www.miseguridadsocial.gov.co\nSu solicitud fue reportada de manera exitosa\n"
                "bajo el número: 123AB4567890123"],
    }  # fmt: skip
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001", pdfs=pdfs)
    vs, _ = _correr(mod, tmp_path, [_fila()])
    v = vs[0]
    assert v.puntos["sat"].startswith("SAT: PROCESO EXITOSO - N° 123AB4567890123 (en PDE_")
    assert _tipos(v, mod.rpn.INFO) == [mod.SAT_EXITOSO]


def test_domiciliaria_dispositivos_y_estancia(mod, tmp_path):
    """La consulta domiciliaria (modalidad 03) autorizada cuadra; el FMQ sin número no; la
    estancia no es un dispositivo y sus días se comparan con los del PDE."""
    rips = _rips(
        "HUS700001",
        consultas=[("890105", "331960519", 100000, "03")],
        otros=[("FMQ0113", "CATETER INTRAVENOSO 20", 2, None, 20000, "01"),
               ("129A02", "INTERNACION ADULTOS", 3, "331995858", 1315200, "03")],
    )  # fmt: skip
    pdfs = {
        "FEV": [_fev("HUS700001", "1.435.200")],
        "PDE": [_autorizacion("331960519", [("890105", 1, "ATENCION (VISITA) DOMICILIARIA")]),
                _autorizacion("331995858", estancia=(1, "129A02"))],
    }  # fmt: skip
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001", rips=rips, pdfs=pdfs)
    vs, ruta = _correr(mod, tmp_path, [_fila(valor=1435200)])
    p = vs[0].puntos
    assert p["domiciliaria"] == "1 atención(es) domiciliaria(s). cuadran con el PDE: 1"
    assert p["fmq"] == "1 dispositivo(s). SIN AUTORIZACIÓN EN EL RIPS: 1 (FMQ0113)"
    assert p["estancia"] == (
        "129A02: cobra 3 día(s), el PDE autoriza 1 → DIFERENCIA de 2"
        " (en el cruce: CANTIDAD MAYOR A LA AUTORIZADA: 3 día(s); $1.315.200)"
    )
    assert [(e["que"], e["cod"], e["modalidad"], e["tipo_os"]) for e in vs[0].especiales] == [
        ("ATENCIÓN DOMICILIARIA", "890105", "03", ""),
        ("DISPOSITIVO (FMQ)", "FMQ0113", "", "01"),
    ]
    openpyxl = pytest.importorskip("openpyxl")
    hoja = openpyxl.load_workbook(ruta)["DOMICILIARIA Y FMQ"]
    assert [c.value for c in hoja[3]][:4] == [
        "HUS700001",
        "DISPOSITIVO (FMQ)",
        "otrosServicios",
        "FMQ0113",
    ]


def test_los_extras_del_rips_se_juntan_aunque_cambie_el_orden(mod):
    servicios = [{"grupo": "otrosServicios", "cod": "B"}, {"grupo": "consultas", "cod": "A"}]
    extras = [{"grupo": "consultas", "cod": "A", "modalidad": "03"},
              {"grupo": "otrosServicios", "cod": "B", "tipo_os": "01"}]  # fmt: skip
    pares = mod.con_extras(servicios, extras)
    assert [(s["cod"], e.get("modalidad"), e.get("tipo_os")) for s, e in pares] == [
        ("B", None, "01"),
        ("A", "03", None),
    ]
    assert mod.con_extras([{"grupo": "consultas", "cod": "Z"}], extras) == [
        ({"grupo": "consultas", "cod": "Z"}, {})
    ]


@pytest.mark.parametrize(
    "tipo, firmas, hay_texto, veredicto",
    [
        ("EPI", {"EPI": [0], "PDX": [1, 2, 3]}, True, "CONCUERDA"),
        ("EPI", {"EPI": [], "FEV": [0, 1]}, True, "PARECE FEV"),
        # Si dos tipos empatan, los dos, en orden alfabético.
        ("EPI", {"EPI": [], "PDX": [2, 3], "FEV": [0, 1]}, True, "PARECE FEV O PDX"),
        ("EPI", {"EPI": [], "FEV": [0]}, True, "NO SE PUEDE DECIR"),
        ("EPI", {}, False, "NO SE LEYÓ"),
        ("FAT", {"FEV": [0, 1]}, True, "SIN PALABRAS PROPIAS"),
    ],
)
def test_si_el_contenido_concuerda_con_el_tipo(mod, tipo, firmas, hay_texto, veredicto):
    """Solo «parece de otro» cuando no trae ninguna palabra de su tipo y sí 2 de otro."""
    assert mod.veredicto_tipo(tipo, firmas, hay_texto)["veredicto"] == veredicto


def test_las_palabras_de_cada_tipo(mod):
    firmas = mod.firmas_de("Epicrisis\nResumen de egreso\nDiagnósticos de egreso: ...")
    assert firmas["EPI"] == [0, 1, 3] and firmas["FEV"] == []
    # «NUEVA EPS» sale en casi todas las hojas: no cuenta para el PDE.
    assert mod.firmas_de("NUEVA EPS")["PDE"] == []


def test_el_pdf_con_el_contenido_de_otro_tipo(mod, tmp_path):
    pdfs = {
        "FEV": [_fev("HUS700001", "1.500.000")],
        "EPI": ["FACTURA ELECTRONICA DE VENTA HUS700001\nCUFE: abc\nTOTAL A PAGAR\n"
                f"Paciente CC {DOC}"],
        "PDE": [_autorizacion("331960519", [("890701", 1, "CONSULTA DE URGENCIAS")])],
    }  # fmt: skip
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001", pdfs=pdfs)
    vs, _ = _correr(mod, tmp_path, [_fila()])
    v = vs[0]
    assert _tipos(v, mod.rpn.AMARILLO) == [mod.PARECE_OTRO_TIPO]
    assert v.puntos["tipificacion"] == (
        f"bien 2 de 3; por mirar: EPI_{NIT}_HUS700001.pdf parece fev"
    )
    fila = next(t for t in v.tipificacion if t["tipo"] == "EPI")
    assert (fila["veredicto"], fila["propio"], fila["otro"], fila["otro_puntos"]) == (
        "PARECE FEV",
        0,
        "FEV",
        3,
    )


def test_el_valor_del_excel_que_no_cuadra_es_amarillo(mod, tmp_path):
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001")
    vs, _ = _correr(mod, tmp_path, [_fila(valor=999)])
    h = next(h for h in vs[0].f.hallazgos if h.tipo == mod.VALOR_DISTINTO)
    assert h.nivel == mod.rpn.AMARILLO
    assert "el Excel dice $999; el RIPS suma $1.500.000; la FEV dice $1.500.000" in h.detalle


def test_lo_que_solo_cuenta_para_radicar_no_va(mod, tmp_path):
    """La fecha de corte de FACTRAMED y el RIPS en .txt no son de la glosa."""
    rips = _rips("HUS700001", procedimientos=[("890701", "331960519", 1500000)])
    rips["usuarios"][0]["servicios"]["procedimientos"][0]["fechaInicioAtencion"] = (
        "2025-06-01 08:00"
    )
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001", rips=rips,
             rips_nombre="Rips_HUS700001.txt")  # fmt: skip
    vs, _ = _correr(mod, tmp_path, [_fila()])
    assert not {mod.rpn.FECHA_VIEJA, mod.rpn.RIPS_TXT} & set(_tipos(vs[0]))
    # La revisión previa sí los dice: es esta verificación la que no los lleva.
    f = mod.armar_factura(vs[0])
    mod.rpn.revisar_factura(f, mod.rpn.Lector(tmp_path / "salida", ocr=False))
    assert {mod.rpn.FECHA_VIEJA, mod.rpn.RIPS_TXT} <= {h.tipo for h in f.hallazgos}


def test_sin_rips_los_puntos_dicen_por_que(mod, tmp_path):
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001", rips=False)
    vs, _ = _correr(mod, tmp_path, [_fila()])
    p = vs[0].puntos
    assert p["cruce"] == "no se cruza: no hay RIPS de la factura en la carpeta"
    assert p["aut"] == "331960519"  # el PDE se lee igual
    assert mod.rpn.SIN_RIPS in _tipos(vs[0], mod.rpn.ROJO)
    assert (
        p["estancia"]
        == p["domiciliaria"]
        == p["fmq"]
        == ("no se revisa: no hay RIPS de la factura en la carpeta")
    )


# --------------------------- el Excel y la corrida ---------------------------


def test_el_excel_de_la_verificacion(mod, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001")
    _paquete(tmp_path / "Prime", NOV, "ENV-240002-OK", "HUS700002", cuv=False)
    filas = [_fila("HUS0000700002", envio=240002), _fila(), _fila("HUS0000700009", envio=240009)]
    vs, ruta = _correr(mod, tmp_path, filas)
    assert ruta.name == f"VERIFICACION_GLOSAS_NUEVA_EPS_{date.today():%d%m%Y}.xlsx"
    wb = openpyxl.load_workbook(ruta)
    assert wb.sheetnames == ["VERIFICACIÓN", "HALLAZGOS", "MIRAR A OJO", "ESTANCIA",
                             "AUTORIZACIONES PDE", "SOLICITUDES ANEXO 3", "SERVICIOS RIPS",
                             "SOPORTES", "AVISOS CUV", "TIPOS DE SOPORTE", "TIPIFICACIÓN",
                             "DOMICILIARIA Y FMQ", "NO HALLADAS", "LEEME"]  # fmt: skip
    ws = wb["VERIFICACIÓN"]
    titulos = [c.value for c in ws[1]]
    assert titulos[:8] == ["Fila", "FACTURA", "ENVIO", "REGIMEN", "VALOR FACTURA", "Valor RIPS",
                           "Estado", "Carpeta en Prime"]  # fmt: skip
    assert len([t for t in titulos if t and t[0].isdigit()]) == 9  # los 8 puntos (el 1 en dos)
    filas_hoja = [[c.value for c in f] for f in ws.iter_rows(min_row=2, max_row=4)]
    # En el orden del Excel de Yesid, con su renglón.
    assert [(f[0], f[1], f[6]) for f in filas_hoja] == [
        (2, "HUS0000700002", mod.CON_ROJOS),
        (3, "HUS0000700001", mod.SIN_HALLAZGOS),
        (4, "HUS0000700009", mod.NO_HALLADA),
    ]
    assert ws["G2"].fill.fgColor.rgb.endswith(mod.COLORES[mod.CON_ROJOS])
    assert ws["G4"].fill.fgColor.rgb.endswith(mod.COLORES[mod.NO_HALLADA])
    resumen = {f[1]: f[2] for f in ws.iter_rows(min_row=6, values_only=True) if f[1]}
    assert (resumen[mod.CON_ROJOS], resumen[mod.SIN_HALLAZGOS], resumen["Total"]) == (1, 1, 3)
    hallazgos = [[c.value for c in f] for f in wb["HALLAZGOS"].iter_rows(min_row=2)]
    assert [h[:3] for h in hallazgos] == [["HUS700002", "ROJO", mod.rpn.SIN_CUV]]
    tipos = [c.value for c in wb["TIPOS DE SOPORTE"][2]]
    assert tipos[:2] == [2, "HUS700002"] and tipos[-1] == 3
    assert any("Hoja2" in (c.value or "") for c in wb["LEEME"]["A"])


def test_la_corrida_entera_no_toca_prime_ni_el_excel(mod, tmp_path, capsys):
    pytest.importorskip("openpyxl")
    prime = tmp_path / "Prime"
    _paquete(prime, NOV, "ENV-240001-OK", "HUS700001")
    excel = _excel(
        tmp_path / "entrada" / "NUEVA_EPS_GLOSAS.xlsx", [_fila(), _fila("HUS0000700002")]
    )
    vigilados = [*prime.rglob("*"), excel]
    antes = {p: (p.stat().st_size, p.stat().st_mtime_ns) for p in vigilados if p.is_file()}
    salida = tmp_path / "salida"
    codigo = mod.main(["--excel", str(excel), "--carpetas", str(prime / NOV), "--salida",
                       str(salida), "--sin-ocr", "--limite", "1", "--trabajadores", "1"])  # fmt: skip
    assert codigo == 0
    despues = {p: (p.stat().st_size, p.stat().st_mtime_ns) for p in vigilados if p.is_file()}
    assert antes == despues
    excels = [p.name for p in salida.glob("*.xlsx")]
    assert excels == [f"VERIFICACION_GLOSAS_NUEVA_EPS_{date.today():%d%m%Y}_PRUEBA.xlsx"]
    assert (salida / mod.NOMBRE_INDICE).is_file() and (salida / mod.rpn.NOMBRE_CACHE).is_file()
    texto = capsys.readouterr().out
    assert "Facturas: 1  (PRUEBA)" in texto and "1/1 HUS700001: SIN HALLAZGOS" in texto
    # El lanzador (opción 6) remite a este renglón para decir dónde quedó el Excel.
    assert f"Excel de la verificación: {salida / excels[0]}" in texto


def test_lo_leido_queda_guardado_y_no_se_vuelve_a_leer(mod, tmp_path, monkeypatch):
    """Si se corta o se vuelve a correr, no se lee otra vez lo que ya se leyó: lo lento es
    leer los PDF (el OCR)."""
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001")
    _correr(mod, tmp_path, [_fila()])
    lecturas = []

    def contar(nombre):
        def leer(*_a, **_k):
            lecturas.append(nombre)
            raise RuntimeError(f"volvió a leer con {nombre}")

        return leer

    for modulo, nombre in ((mod.rpn, "leer_primeras_hojas"), (mod.ade, "_texto_pdf"),
                           (mod.cae, "_texto_hojas"), (mod.cae, "_leer_hojas_trabajo")):  # fmt: skip
        monkeypatch.setattr(modulo, nombre, contar(nombre))
    vs, _ = _correr(mod, tmp_path, [_fila()])
    assert lecturas == []
    assert vs[0].estado == mod.SIN_HALLAZGOS
    assert vs[0].puntos["tipificacion"] == "bien 3 de 3"


def test_sin_excel_o_con_varios_lo_dice(mod, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(mod, "buscar_excel", lambda *_a: [])
    assert mod.main(["--salida", str(tmp_path)]) == 2
    assert "No hallé NUEVA_EPS_GLOSAS" in capsys.readouterr().out
    monkeypatch.setattr(mod, "buscar_excel", lambda *_a: [tmp_path / "a.xlsx", tmp_path / "b.xlsx"])
    for p in (tmp_path / "a.xlsx", tmp_path / "b.xlsx"):
        p.write_bytes(b"x")
    monkeypatch.setattr(sys, "stdin", None)  # sin ventana para preguntar
    assert mod.main(["--salida", str(tmp_path)]) == 2
    assert "Dígame cuál con --excel" in capsys.readouterr().out
    assert mod.main(["--excel", str(tmp_path / "no hay.xlsx")]) == 2


def test_las_carpetas_de_prime_son_las_que_dio_yesid(mod):
    """Tal cual las dio el 16-12-2026 (CLAUDE.md: el valor del auditor se usa tal cual)."""
    assert len(mod.CARPETAS_PRIME) == 11
    assert (
        r"\\Prime\radicacion_2026\12. DICIEMBRE  2026 - SOPORTES RADICACION" in mod.CARPETAS_PRIME
    )
    assert r"\\Prime\radicacion_2026\9.SEPTIEMBRE 2026 - SOPORTES RADICACION" in mod.CARPETAS_PRIME
    meses = [
        mod.ade._numero_mes(mod.ade._norm_cab(PureWindowsPath(c).name)) for c in mod.CARPETAS_PRIME
    ]
    assert sorted(meses) == list(range(2, 13))


def test_no_lee_las_variables_ni_escribe_claves(mod):
    """Esta verificación no entra a ningún portal: no toca usuarios ni claves."""
    fuente = _MOTOR.read_text(encoding="utf-8")
    assert "getpass" not in fuente and "os.environ" not in fuente
