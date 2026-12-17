"""Pruebas de tools/verificar_glosas_nueva_eps.py: la verificación de las facturas de NUEVA
EPS de un Excel, en las carpetas de radicación de \\\\Prime, con los 8 puntos que Yesid
escribió en la Hoja2 del Excel NUEVA_EPS_GLOSAS (16-12-2026), y la copia de su Excel con
esos 8 puntos en columnas aparte, con la frase de la Hoja2 por título (NE-22, 17-12-2026).

Todo es inventado: el paciente, las facturas, los envíos y las autorizaciones. La forma de
cada archivo es la de los paquetes reales de NUEVA EPS de la sesión (ENV-241772): el RIPS
de la Res. 2275, el ResultadosDoker, la FEV, la autorización nueva de NUEVA EPS con el
«TIPO AFILIADO» y el régimen, y los nombres <TIPO>_900006037_<factura>.pdf. El Excel de
prueba copia la forma del de Yesid (títulos en negrilla con relleno, renglón de títulos de
30 de alto, A2 inmovilizada, filtro A1:G1, duplicados resaltados y la Hoja2 activa).
"""

from __future__ import annotations

import hashlib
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
                  regimen="SUBSIDIADO", doc=DOC, tipo="CC", nacimiento=""):  # fmt: skip
    """La autorización nueva de NUEVA EPS, con el tipo de afiliado y el régimen; con
    nacimiento, el renglón «Edad: … Fecha Nacimiento: DD/MM/AAAA» que trae la de verdad."""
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
        f"Afiliado:\n{tipo} {doc}\n"
        + (f"Edad: 7 Fecha Nacimiento: {nacimiento}\n" if nacimiento else "")
        + f"Ubicación del paciente:\nHOSPITALIZACION\n{cuerpo}\n"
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


# La Hoja2 de Yesid, tal cual (dos frases con un espacio al final, como en la suya).
_HOJA2 = [
    "NUMERO DE AUTORIZACION DEL PDE Y TIPO AFILIADO ",
    "SI ES AFILIACION POR SAT",
    "VERIFICAR QUE LAS AUTORIZACIONES QUE ESTAN EN EL PDE SEAN LAS MISAMS DEL JSON JUNTO CON LOS"
    " CODIGOS AUTORIZADOS Y SEAN DEL PACIENTE ",
    "EL NÚMERO DE DÍAS EN HABITACIÓN QUE VIENEN RELACIONADOS EN LA FACTURA DE VENTA EN SALUD"
    " PRESENTA DIFERENCIA CON LOS DÍAS AUTORIZADOS",
    "LA CONSULTA, O ATENCIÓN (VISITA) DOMICILIARIA RELACIONADA O JUSTIFICADA EN LOS SOPORTES DE LA"
    " FACTURA DE VENTA EN SALUD NO CORRESPONDE A LA AUTORIZADA",
    "LOS DISPOSITIVOS MÉDICOS U OTROS SERVICIOS FMQ QUE VIENEN RELACIONADOS O JUSTIFICADOS EN LOS"
    " SOPORTES DE LA FACTURA DE VENTA EN SALUD NO CORRESPONDEN A LOS AUTORIZADOS",
    "QUE TIPOS DE SOPORTE TIENE CAda FACTURA (TIPIFICACION)",
    "REVISAR COMO ESTA LA TIPIFICACION DE LOS ARCHIVOS EN CADA FACTURA Y SI CONCUERDA SEGÚN CADA"
    " ARCHIVO",
]


def _excel(ruta: Path, filas: list[list], titulos=_TITULOS, arriba: list | None = None) -> Path:
    """El Excel de Yesid: la hoja FACTURAS, con la forma de la suya, y la Hoja2."""
    openpyxl = pytest.importorskip("openpyxl")
    from openpyxl.formatting.rule import Rule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.styles.differential import DifferentialStyle

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "FACTURAS"
    if arriba:
        ws.append(arriba)
    ws.append(titulos)
    fila_tit = ws.max_row
    borde = Border(*(Side(style="thin"),) * 4)
    for c in ws[fila_tit]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="DDEBF7")
        c.border = borde
        c.alignment = Alignment(wrap_text=True)
    ws.row_dimensions[fila_tit].height = 30
    for fila in filas:
        ws.append(fila)
    ws.freeze_panes = f"A{fila_tit + 1}"
    ws.auto_filter.ref = f"A{fila_tit}:{ws.cell(fila_tit, len(titulos)).column_letter}{fila_tit}"
    regla = Rule(type="duplicateValues", dxf=DifferentialStyle(fill=PatternFill(bgColor="FFC7CE")))
    ws.conditional_formatting.add(f"A{fila_tit + 1}:A{fila_tit + 50}", regla)
    hoja2 = wb.create_sheet("Hoja2")
    for i, frase in enumerate(_HOJA2, 2):
        hoja2.cell(i, 2, frase)
    wb.active = hoja2  # la de Yesid abre en la Hoja2
    ws.sheet_view.tabSelected = False
    hoja2.sheet_view.tabSelected = True
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    return ruta


def _huella(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _fila(factura="HUS0000700001", envio=240001.0, regimen="SUBSIDIADO", valor=1500000,
          radicada=datetime(2026, 11, 20)):  # fmt: skip
    fac = "HUS" + factura[3:].lstrip("0")
    return [factura, fac, regimen, valor, datetime(2026, 11, 2), radicada, envio]


def _correr(mod, tmp_path, filas, carpetas=(NOV, DIC), *, ocr=False, nuevo=False, excel=None):
    """Corre la verificación entera, como la corre Yesid, y devuelve las facturas y los dos
    Excel que salen (su copia con las 8 columnas y el detalle)."""
    excel = excel or _excel(tmp_path / "entrada" / "NUEVA_EPS_GLOSAS.xlsx", filas)
    vs, _avisos = mod.leer_excel(excel)
    salida = tmp_path / "salida"
    lector = mod.rpn.Lector(salida, ocr=ocr)
    salidas = mod.correr(vs, [tmp_path / "Prime" / c for c in carpetas], salida, excel, lector,
                         buscar_de_nuevo=nuevo, avisar=lambda *_a: None)  # fmt: skip
    return vs, salidas


def _tipos(v, nivel=None):
    return [h.tipo for h in v.f.hallazgos if nivel is None or h.nivel == nivel]


def _col(mod, v, k):
    """La celda k (1 a 8) de la factura: (texto, nivel)."""
    c = v.celdas()[k]
    return c.texto, c.nivel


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
    # Se revisa una vez, pero en su copia el renglón 6 lleva lo mismo que el 3.
    assert vs[0].repetidas == [6] and vs[1].repetidas == []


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
    """El de Yesid se llama «NUEVA EPS GLOSAS.xlsx», con espacios (17-12-2026). No se toman
    el temporal que deja Excel abierto ni las copias que deja este robot."""
    for nombre in ("NUEVA EPS GLOSAS.xlsx", "NUEVA_EPS_GLOSAS.xlsx", "nueva_eps_glosas (2).xlsx",
                   "NUEVA-EPS-GLOSAS.xlsx", "~$NUEVA EPS GLOSAS.xlsx",
                   "NUEVA EPS GLOSAS_VERIFICADO_17122026.xlsx", "NUEVA EPS GLOSAS.xls",
                   "OTRO.xlsx", "GLOSAS NUEVA EPS.xlsx"):  # fmt: skip
        (tmp_path / nombre).write_bytes(b"x")
    hallados = sorted(p.name for p in mod.buscar_excel([tmp_path, tmp_path / "no existe"]))
    assert hallados == ["NUEVA EPS GLOSAS.xlsx", "NUEVA-EPS-GLOSAS.xlsx", "NUEVA_EPS_GLOSAS.xlsx",
                        "nueva_eps_glosas (2).xlsx"]  # fmt: skip


def test_busca_el_excel_tambien_en_descargas_de_cartera(mod):
    """En el PC de cartera, Descargas y el Escritorio están en D:\\USUARIO CARTERA (ahí
    estaba el suyo, el 17-12-2026), no en la carpeta del usuario de Windows."""
    cartera = mod.rpn.RAIZ_CARTERA.parent
    carpetas = mod.carpetas_del_excel()
    assert cartera / "Downloads" in carpetas and cartera / "Desktop" in carpetas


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
    vs, salidas = _correr(mod, tmp_path, filas)
    assert [v.estado for v in vs] == [mod.SIN_HALLAZGOS, mod.NO_HALLADA]
    no = [
        [c.value for c in f]
        for f in openpyxl.load_workbook(salidas.detalle)["NO HALLADAS"].iter_rows(min_row=2)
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


def test_la_factura_completa_y_sus_8_columnas(mod, tmp_path):
    """Cada celda empieza por el veredicto, para poder filtrar por él, y trae su nivel (el
    color): bien, no cuadra, por mirar, o un dato."""
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001")
    vs, _ = _correr(mod, tmp_path, [_fila()])
    v = vs[0]
    assert v.estado == mod.SIN_HALLAZGOS, [h.detalle for h in v.f.hallazgos]
    assert [_col(mod, v, k) for k in range(1, 9)] == [
        ("AUTORIZACIÓN: 331960519 — TIPO AFILIADO: BENEFICIARIO (SISBEN-1), SUBSIDIADO", mod.DATO),
        ("NO: no se halló el soporte del SAT (se buscó en el PDE y en las 3 primeras hojas de"
         " cada PDF)", mod.DATO),
        ("SÍ: la autorización 331960519 del JSON está en el PDE con su código, y el PDE es del"
         " paciente", mod.BIEN),
        ("NO COBRA DÍAS DE HABITACIÓN", mod.DATO),
        ("NO HAY CONSULTA NI ATENCIÓN DOMICILIARIA", mod.DATO),
        ("NO HAY DISPOSITIVOS MÉDICOS NI FMQ", mod.DATO),
        ("FEV, HEV, PDE — 3 PDF", mod.DATO),
        ("SÍ CONCUERDA: los 3 PDF", mod.BIEN),
    ]  # fmt: skip
    assert mod.resumen_columnas(v) == "las 8 columnas bien"


def test_los_titulos_son_las_frases_de_la_hoja2(mod):
    """Tal cual las escribió Yesid (con «MISAMS» y «CAda»), sin el espacio del final."""
    assert list(mod.HOJA2) == [f.strip() for f in _HOJA2]
    assert len(mod.ANCHOS_HOJA2) == len(mod.HOJA2) == 8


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
    assert _col(mod, v, 1) == (
        "AUTORIZACIÓN: 331960519 — TIPO AFILIADO: BENEFICIARIO (SISBEN-1), SUBSIDIADO — OJO, el"
        " régimen no cuadra: Excel SUBSIDIADO, PDE SUBSIDIADO, JSON CONTRIBUTIVO",
        mod.MIRAR,
    )
    assert "Lo propuso Claude" in v.f.hallazgos[0].detalle
    assert mod.resumen_columnas(v) == "por mirar en la(s) columna(s) 1"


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
    assert _col(mod, v, 2) == (
        f"SÍ: dice «proceso exitoso», N° 123AB4567890123 (en PDE_{NIT}_HUS700001.pdf)",
        mod.DATO,
    )
    assert _tipos(v, mod.rpn.INFO) == [mod.SAT_EXITOSO]


def test_domiciliaria_dispositivos_y_estancia(mod, tmp_path):
    """La consulta domiciliaria (modalidad 03) autorizada cuadra; el FMQ sin número va para
    mirar (NUEVA EPS no la exige para todos); la estancia no es un dispositivo, y sus días
    van en la columna 4, no en la 3: su número y su código sí cuadran."""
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
    vs, salidas = _correr(mod, tmp_path, [_fila(valor=1435200)])
    v = vs[0]
    assert [_col(mod, v, k) for k in (3, 4, 5, 6)] == [
        ("SÍ: las 2 autorizaciones del JSON (331960519, 331995858) están en el PDE con sus"
         " códigos, y el PDE es del paciente", mod.BIEN),
        ("CON DIFERENCIA: 129A02: cobra 3 día(s) y el PDE autoriza 1: 2 de más (los renglones"
         " que no cuadran valen $1.315.200)", mod.MAL),
        ("CORRESPONDE: la atención domiciliaria (890105) cuadra con la autorización del PDE",
         mod.BIEN),
        ("POR MIRAR: SIN AUTORIZACIÓN EN EL RIPS: 1 (FMQ0113)", mod.MIRAR),
    ]  # fmt: skip
    assert mod.resumen_columnas(v) == (
        "no cuadra en la(s) columna(s) 4; por mirar en la(s) columna(s) 6"
    )
    assert [(e["que"], e["cod"], e["modalidad"], e["tipo_os"]) for e in v.especiales] == [
        ("ATENCIÓN DOMICILIARIA", "890105", "03", ""),
        ("DISPOSITIVO (FMQ)", "FMQ0113", "", "01"),
    ]
    openpyxl = pytest.importorskip("openpyxl")
    hoja = openpyxl.load_workbook(salidas.detalle)["DOMICILIARIA Y FMQ"]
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
    assert _col(mod, v, 7) == ("EPI, FEV, PDE — 3 PDF", mod.DATO)
    assert _col(mod, v, 8) == (
        f"POR MIRAR: EPI_{NIT}_HUS700001.pdf parece FEV — concuerdan 2 de 3",
        mod.MIRAR,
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


def test_sin_rips_las_columnas_dicen_por_que(mod, tmp_path):
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001", rips=False)
    vs, _ = _correr(mod, tmp_path, [_fila()])
    v = vs[0]
    assert _col(mod, v, 1)[0].startswith("AUTORIZACIÓN: 331960519 — ")  # el PDE se lee igual
    assert mod.rpn.SIN_RIPS in _tipos(v, mod.rpn.ROJO)
    sin = ("NO SE PUDO VERIFICAR: no hay RIPS de la factura en la carpeta", mod.MIRAR)
    assert [_col(mod, v, k) for k in (3, 4, 5, 6)] == [sin] * 4
    # Lo dicen las columnas: no se cuenta otra vez como «lo que no es de la Hoja2».
    assert mod.rojos_fuera_de_las_8(v) == []


def test_sin_pde_y_sin_pdf(mod, tmp_path):
    """Sin PDE, la columna 1 y la 3 no cuadran; sin ningún PDF, la 7 y la 8 tampoco."""
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001",
             pdfs={"FEV": [_fev("HUS700001", "1.500.000")]})  # fmt: skip
    _paquete(tmp_path / "Prime", NOV, "ENV-240002-OK", "HUS700002", pdfs={})
    vs, _ = _correr(mod, tmp_path, [_fila(), _fila("HUS0000700002", envio=240002)])
    assert _col(mod, vs[0], 1) == ("NO HAY PDE en la carpeta SOPORTES", mod.MAL)
    assert _col(mod, vs[0], 3) == (
        "NO HAY PDE: el JSON trae la(s) autorización(es) 331960519",
        mod.MAL,
    )
    assert (
        _col(mod, vs[1], 7)
        == _col(mod, vs[1], 8)
        == (
            "NO HAY PDF en la carpeta SOPORTES",
            mod.MAL,
        )
    )


# ---------------- «…y sean del paciente»: el tipo y la fecha de nacimiento ------------
# Yesid, 17-12-2026, con la foto de HUS602250: el PDE y la factura traían el mismo número de
# documento, pero el PDE decía RC y otra fecha de nacimiento, y la factura decía cédula. La
# columna 3 decía «SÍ… y el PDE es del paciente», porque solo miraba el número. Las fechas
# y los números de aquí son inventados.
NACIO = "1990-07-04"  # la del JSON


def _paquete_del_paciente(prime: Path, hojas_pde: list[str]) -> None:
    rips = _rips("HUS700001", procedimientos=[("890701", "331960519", 1500000)])
    rips["usuarios"][0]["fechaNacimiento"] = NACIO
    pdfs = {
        "FEV": [_fev("HUS700001", "1.500.000") + "\nFecha Nac 04/07/1990"],
        "PDE": hojas_pde,
    }
    _paquete(prime, NOV, "ENV-240001-OK", "HUS700001", rips=rips, pdfs=pdfs)


def _pde(tipo="CC", nacimiento="04/07/1990"):
    return _autorizacion("331960519", [("890701", 1, "CONSULTA DE URGENCIAS")], tipo=tipo,
                         nacimiento=nacimiento)  # fmt: skip


def test_el_pde_con_otro_tipo_y_otra_fecha_de_nacimiento_no_cuadra(mod, tmp_path):
    """En la letra del PDF, el otro tipo va en rojo, como en la revisión previa (P-332), y
    lo dice la columna 3, no la lista de «lo que no es de la Hoja2». La otra fecha, desde la
    (4), va por mirar y dice cuánto difiere (P-338)."""
    _paquete_del_paciente(tmp_path / "Prime", [_pde("RC", "15/03/2019")])
    vs, _ = _correr(mod, tmp_path, [_fila()])
    v = vs[0]
    assert _col(mod, v, 3) == (
        "NO: EL PDE TRAE OTRO TIPO DE DOCUMENTO: dice RC (hoja 1), el RIPS CC — POR MIRAR: EL"
        " PDE TRAE OTRA FECHA DE NACIMIENTO: dice 15-03-2019 (hoja 1), el RIPS 04-07-1990 (29"
        " años de diferencia)",
        mod.MAL,
    )
    pde = f"PDE_{NIT}_HUS700001.pdf"
    assert [(h.tipo, h.archivo) for h in v.f.hallazgos if h.nivel == mod.rpn.ROJO] == [
        (mod.rpn.TIPO_DOC_DISTINTO, pde),
    ]
    assert mod.rojos_fuera_de_las_8(v) == []
    assert mod.resumen_columnas(v) == "no cuadra en la(s) columna(s) 3"


def test_el_pde_que_tambien_trae_los_del_json_es_por_mirar(mod, tmp_path):
    """Si el PDE escribe también el tipo y la fecha del JSON (en otra hoja), va en amarillo,
    como en la revisión previa (P-332): hay que mirarlo."""
    hoja2 = f"COMPROBADOR DE DERECHOS\nAfiliado:\nCC {DOC}\nEdad: 36 Fecha Nacimiento: 04/07/1990"
    _paquete_del_paciente(tmp_path / "Prime", [_pde("RC", "15/03/2019"), hoja2])
    vs, _ = _correr(mod, tmp_path, [_fila()])
    assert _col(mod, vs[0], 3) == (
        "POR MIRAR: EL PDE TRAE OTRO TIPO DE DOCUMENTO: dice RC (hoja 1) y también CC (hoja 2),"
        " el RIPS CC; EL PDE TRAE OTRA FECHA DE NACIMIENTO: dice 15-03-2019 (hoja 1) y también"
        " 04-07-1990 (hoja 2), el RIPS 04-07-1990 (29 años de diferencia)",
        mod.MIRAR,
    )


def test_el_pde_con_los_datos_del_json_es_del_paciente(mod, tmp_path):
    _paquete_del_paciente(tmp_path / "Prime", [_pde()])
    vs, _ = _correr(mod, tmp_path, [_fila()])
    assert _col(mod, vs[0], 3) == (
        "SÍ: la autorización 331960519 del JSON está en el PDE con su código, y el PDE es del"
        " paciente",
        mod.BIEN,
    )
    assert [(s.tipo, s.nacimiento) for s in vs[0].f.soportes] == [
        ("FEV", "04-07-1990"),
        ("PDE", "04-07-1990"),
    ]


def test_la_otra_fecha_en_la_factura_no_va_en_la_columna_3(mod, tmp_path):
    """Si el PDE cuadra con el JSON y la que no cuadra es la factura, la columna 3 dice SÍ.
    Desde la (4) la fecha sola va en amarillo (P-338): queda en la hoja HALLAZGOS del
    detalle y no sale en «lo que no es de la Hoja2», que cuenta los rojos."""
    rips = _rips("HUS700001", procedimientos=[("890701", "331960519", 1500000)])
    rips["usuarios"][0]["fechaNacimiento"] = NACIO
    pdfs = {"FEV": [_fev("HUS700001", "1.500.000") + "\nFecha Nac 15/03/2019"], "PDE": [_pde()]}
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001", rips=rips, pdfs=pdfs)
    vs, _ = _correr(mod, tmp_path, [_fila()])
    v = vs[0]
    assert _col(mod, v, 3)[1] == mod.BIEN
    assert [(h.tipo, h.nivel, h.archivo) for h in v.f.hallazgos
            if h.tipo == mod.rpn.NACIMIENTO_DISTINTO] == [
        (mod.rpn.NACIMIENTO_DISTINTO, mod.rpn.AMARILLO, f"FEV_{NIT}_HUS700001.pdf")
    ]  # fmt: skip
    assert mod.rojos_fuera_de_las_8(v) == []


@pytest.mark.parametrize(
    "detalle, esperado",
    [
        ("PDE_1.pdf: junto al documento 1 dice RC (hoja 1); el RIPS dice CC. Está en la letra"
         " del PDF, no en OCR.", "dice RC (hoja 1), el RIPS CC"),
        ("PDE_1.pdf: dice que nació el 15-03-2019 (hoja 3); el RIPS dice 04-07-1990. Esa hoja"
         " es escaneada y se leyó con OCR: puede ser un error de lectura.",
         "dice 15-03-2019 (hoja 3), el RIPS 04-07-1990 (leído con OCR)"),
        ("PDE_1.pdf: junto al documento 1 dice TI (hoja 2); el RIPS dice CC. La hoja 2 es la"
         " lista de chequeo del HUS (GFI-FAC-FO-04): es interna y no frena la radicación"
         " (NE-20). Conviene corregirla.",
         "dice TI (hoja 2), el RIPS CC (en la lista de chequeo del HUS)"),
        ("un detalle de otra forma", "PDE_1.pdf"),
        ("PDE_1.pdf: dice que nació el 07-07-1990 (hoja 1); el RIPS dice 04-07-1990. Diferencia"
         " con el RIPS: 3 días. Está en la letra del PDF, no en OCR. Sola, no frena la"
         " radicación (P-338).",
         "dice 07-07-1990 (hoja 1), el RIPS 04-07-1990 (3 días de diferencia)"),
        ("PDE_1.pdf: dice que nació el 01-01-1990 (hoja 2) y 04-07-2010 (hoja 3); el RIPS"
         " dice 04-07-1990. Diferencias con el RIPS: 184 días y 20 años. Esas hojas son"
         " escaneadas y se leyeron con OCR: puede ser un error de lectura. Sola, no frena la"
         " radicación (P-338).",
         "dice 01-01-1990 (hoja 2) y 04-07-2010 (hoja 3), el RIPS 04-07-1990 (184 días y 20"
         " años de diferencia; leído con OCR)"),
        ("PDE_1.pdf: en las primeras hojas el documento es 1000222334 y el del RIPS es"
         " 1000222333: difieren en una cifra. Esa hoja es escaneada y se leyó con OCR: puede ser"
         " un error de lectura. Mírelo.",
         "dice 1000222334, el RIPS 1000222333 (difieren en una cifra; leído con OCR)"),
    ],
)  # fmt: skip
def test_lo_que_dice_la_columna_3_de_cada_dato(mod, detalle, esperado):
    h = mod.rpn.Hallazgo("HUS700001", mod.rpn.AMARILLO, mod.rpn.TIPO_DOC_DISTINTO, detalle,
                         "PDE_1.pdf")  # fmt: skip
    assert mod._dato_del_paciente(h) == esperado


# --------------------------- versión (4): lo que salió de la corrida de las 205 ------
# NUEVA EPS GLOSAS, 17-12-2026. Los números de aquí son inventados.

_LISTA_CHEQUEO = (
    "LISTA DE CHEQUEO DE FACTURA\nGFI-FAC-FO-04, Version 3\nGESTIÓN FINANCIERA\n"
    f"Tipo Documento:\nTarjetaIdentidad\nNúmero Documento:\n{DOC}"
)


def test_la_lista_de_chequeo_dentro_del_pde_se_nombra_aparte(mod, tmp_path):
    """15 de los 16 PDE con «otro tipo» de la corrida eran la lista de chequeo del HUS
    (GFI-FAC-FO-04) metida en el PDF del PDE, y la columna 3 decía «EL PDE TRAE OTRO TIPO»
    aunque la autorización traía el del RIPS. Es interna: por mirar (NE-20)."""
    _paquete_del_paciente(tmp_path / "Prime", [_pde(), _LISTA_CHEQUEO])
    vs, _ = _correr(mod, tmp_path, [_fila()])
    assert _col(mod, vs[0], 3) == (
        "POR MIRAR: LA LISTA DE CHEQUEO DEL HUS (DENTRO DEL PDE) TRAE OTRO TIPO DE DOCUMENTO:"
        " dice TI (hoja 2) y también CC (hoja 1), el RIPS CC",
        mod.MIRAR,
    )


def test_el_documento_del_pde_con_una_cifra_distinta_leido_con_ocr(mod, tmp_path, monkeypatch):
    """Como HUS587009: el PDE escaneado dice, por el OCR, un número con una cifra distinta,
    y no el del RIPS. La columna 3 decía «NO: EL PDE ES DE OTRO PACIENTE»; desde la (4) dice
    que se parece, por mirar (P-339)."""
    hoja2 = "COMPROBADOR DE DERECHOS\nAfiliado:\nCC 1000222334"
    _paquete_del_paciente(tmp_path / "Prime", [_pde().replace(DOC, ""), hoja2])
    leer = mod.rpn.leer_primeras_hojas

    def como_escaneado(ruta, *a, **k):  # el PDE con la letra que deja el OCR del escáner
        dato = leer(ruta, *a, **k)
        if ruta.name.startswith("PDE"):
            dato["como"] = [mod.rpn.OCR_ESCANER] * len(dato["como"])
        return dato

    monkeypatch.setattr(mod.rpn, "leer_primeras_hojas", como_escaneado)
    vs, _ = _correr(mod, tmp_path, [_fila()])
    assert _col(mod, vs[0], 3) == (
        "POR MIRAR: EL DOCUMENTO DEL PDE SE PARECE AL DEL RIPS: dice 1000222334, el RIPS"
        " 1000222333 (difieren en una cifra; leído con OCR)",
        mod.MIRAR,
    )


# --------------------------- el Excel y la corrida ---------------------------


def _color(celda) -> str | None:
    return celda.fill.fgColor.rgb[-6:] if celda.fill and celda.fill.fill_type else None


def test_su_excel_con_las_8_columnas(mod, tmp_path):
    """NE-22: una copia de su mismo Excel, con sus mismas facturas en su mismo orden, y las 8
    columnas al final, con la frase de la Hoja2 por título. Su Excel no se toca; no se borra
    ni se cambia nada de lo que trae; la factura repetida lleva lo mismo en sus renglones."""
    openpyxl = pytest.importorskip("openpyxl")
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001")
    filas = [_fila(), _fila("HUS0000700009", envio=240009), _fila()]
    excel = _excel(tmp_path / "Descargas" / "NUEVA EPS GLOSAS.xlsx", filas)
    huella = _huella(excel)
    antes = openpyxl.load_workbook(excel)
    vs, salidas = _correr(mod, tmp_path, None, excel=excel)
    assert _huella(excel) == huella  # su Excel quedó igual
    assert salidas.su_excel == tmp_path / "salida" / (
        f"NUEVA EPS GLOSAS_VERIFICADO_{date.today():%d%m%Y}.xlsx"
    )
    wb = openpyxl.load_workbook(salidas.su_excel)
    assert wb.sheetnames == ["FACTURAS", "Hoja2", mod.NOMBRE_LEEME]
    # Abre en FACTURAS, con una sola pestaña escogida (dos, y Excel las agrupa).
    assert wb.active.title == "FACTURAS"
    assert [h.title for h in wb.worksheets if h.sheet_view.tabSelected] == ["FACTURAS"]
    ws, ws0 = wb["FACTURAS"], antes["FACTURAS"]
    # Lo que él tenía, igual: valores, títulos, la Hoja2, el filtro que crece, lo demás igual.
    for fila in range(1, 5):
        assert [ws.cell(fila, j).value for j in range(1, 8)] == [
            ws0.cell(fila, j).value for j in range(1, 8)
        ]
    assert [c.value for c in wb["Hoja2"]["B"]][1:] == _HOJA2
    assert ws.freeze_panes == "A2" and ws.auto_filter.ref == "A1:O1"
    assert [str(r.sqref) for r in ws.conditional_formatting] == ["A2:A51"]
    # Las 8 columnas, de la H a la O, con la frase de la Hoja2 y el formato de sus títulos.
    assert [ws.cell(1, j).value for j in range(8, 16)] == list(mod.HOJA2)
    assert ws.cell(1, 16).value is None
    assert ws["H1"].font.b and _color(ws["H1"]) == "DDEBF7" and ws["H1"].alignment.wrap_text
    assert ws.column_dimensions["J"].width == mod.ANCHOS_HOJA2[2]
    assert ws.row_dimensions[1].height > 30  # para que se lean las frases largas
    # Cada factura en su renglón, con su color; la repetida (renglón 4) igual a la del 2.
    v = vs[0]
    assert [ws.cell(2, 7 + k).value for k in range(1, 9)] == [
        v.celdas()[k].texto for k in range(1, 9)
    ]
    assert [ws.cell(4, j).value for j in range(8, 16)] == [
        ws.cell(2, j).value for j in range(8, 16)
    ]
    assert _color(ws["J2"]) == mod.COLOR_CELDA[mod.BIEN]  # columna 3: SÍ
    assert _color(ws["H2"]) is None  # columna 1: un dato, sin color
    assert ws["J2"].alignment.wrap_text
    # Alineada como las suyas: la factura y su veredicto, en el mismo renglón de la fila.
    assert ws["J2"].alignment.vertical == ws["G2"].alignment.vertical
    assert [ws.cell(3, j).value for j in range(8, 16)] == ["NO SE HALLÓ EN \\\\PRIME"] * 8
    assert {_color(ws.cell(3, j)) for j in range(8, 16)} == {mod.COLOR_CELDA[mod.NO_HALLADA]}
    # La hoja LEEME dice qué es, de qué Excel salió y dónde está el detalle.
    leeme = "\n".join(c.value or "" for c in wb[mod.NOMBRE_LEEME]["A"])
    assert "NUEVA EPS GLOSAS.xlsx" in leeme and salidas.detalle.name in leeme
    assert "columnas H a O" in leeme and "no halladas: 1 (sus 8 celdas van en gris)" in leeme


def test_no_escribe_encima_de_lo_que_ya_tiene(mod, tmp_path):
    """Si su Excel ya trae una de las 8 columnas (con la frase escrita a su modo), se usa
    esa y no se escribe encima de lo que él llenó. Las nuevas van después de su última
    columna, aunque esa no sea de las de siempre."""
    openpyxl = pytest.importorskip("openpyxl")
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001")
    titulos = [*_TITULOS, "OBSERVACION", "si es afiliación por sat"]
    excel = _excel(tmp_path / "entrada" / "NUEVA EPS GLOSAS.xlsx",
                   [[*_fila(), "revisar", "lo llené yo"], [*_fila("HUS0000700002"), None, None]],
                   titulos=titulos)  # fmt: skip
    avisos: list[str] = []
    vs, _ = mod.leer_excel(excel)
    salida = tmp_path / "salida"
    salidas = mod.correr(vs, [tmp_path / "Prime" / NOV], salida, excel,
                         mod.rpn.Lector(salida, ocr=False), avisar=avisos.append)  # fmt: skip
    ws = openpyxl.load_workbook(salidas.su_excel)["FACTURAS"]
    assert ws["H1"].value == "OBSERVACION" and ws["H2"].value == "revisar"
    assert ws["I1"].value == "si es afiliación por sat"  # la de él, con su título
    assert ws["I2"].value == "lo llené yo"
    assert ws["I3"].value == "NO SE HALLÓ EN \\\\PRIME"  # la vacía sí se llena
    otras = [t for k, t in enumerate(mod.HOJA2, 1) if k != 2]
    assert [ws.cell(1, j).value for j in range(10, 17)] == otras  # J a P, sin repetir la 2
    assert any("1 celda(s)" in a and "se dejaron como estaban" in a for a in avisos)


def test_si_el_detalle_falla_su_copia_sale_igual(mod, tmp_path, monkeypatch):
    """El detalle es el respaldo: si no se puede escribir, su Excel con las 8 columnas sale
    igual y su LEEME lo dice (17-12-2026: la corrida de las 205 se cayó al escribir)."""
    openpyxl = pytest.importorskip("openpyxl")
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001")

    def se_cae(*_a, **_k):
        raise RuntimeError("falla de prueba")

    monkeypatch.setattr(mod, "escribir_detalle", se_cae)
    vs, salidas = _correr(mod, tmp_path, [_fila()])
    assert salidas.detalle is None and salidas.su_excel.is_file()
    leeme = "\n".join(
        c.value or "" for c in openpyxl.load_workbook(salidas.su_excel)[mod.NOMBRE_LEEME]["A"]
    )
    assert "el libro del detalle no se pudo escribir" in leeme


def test_el_detalle_de_la_verificacion(mod, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    _paquete(tmp_path / "Prime", NOV, "ENV-240001-OK", "HUS700001")
    _paquete(tmp_path / "Prime", NOV, "ENV-240002-OK", "HUS700002", cuv=False)
    filas = [_fila("HUS0000700002", envio=240002), _fila(), _fila("HUS0000700009", envio=240009)]
    vs, salidas = _correr(mod, tmp_path, filas)
    ruta = salidas.detalle
    assert ruta.name == f"DETALLE_VERIFICACION_GLOSAS_NUEVA_EPS_{date.today():%d%m%Y}.xlsx"
    wb = openpyxl.load_workbook(ruta)
    assert wb.sheetnames == ["VERIFICACIÓN", "HALLAZGOS", "MIRAR A OJO", "ESTANCIA",
                             "AUTORIZACIONES PDE", "SOLICITUDES ANEXO 3", "SERVICIOS RIPS",
                             "SOPORTES", "AVISOS CUV", "TIPOS DE SOPORTE", "TIPIFICACIÓN",
                             "DOMICILIARIA Y FMQ", "NO HALLADAS", "LEEME"]  # fmt: skip
    ws = wb["VERIFICACIÓN"]
    titulos = [c.value for c in ws[1]]
    assert titulos[:8] == ["Fila", "FACTURA", "ENVIO", "REGIMEN", "VALOR FACTURA", "Valor RIPS",
                           "Estado", "Carpeta en Prime"]  # fmt: skip
    assert titulos[8:16] == list(mod.HOJA2)  # las mismas 8 columnas de su copia
    filas_hoja = [[c.value for c in f] for f in ws.iter_rows(min_row=2, max_row=4)]
    # En el orden del Excel de Yesid, con su renglón.
    assert [(f[0], f[1], f[6]) for f in filas_hoja] == [
        (2, "HUS0000700002", mod.CON_ROJOS),
        (3, "HUS0000700001", mod.SIN_HALLAZGOS),
        (4, "HUS0000700009", mod.NO_HALLADA),
    ]
    assert filas_hoja[1][8:16] == [vs[1].celdas()[k].texto for k in range(1, 9)]
    assert _color(ws["G2"]) == mod.COLORES[mod.CON_ROJOS]
    assert _color(ws["G4"]) == mod.COLORES[mod.NO_HALLADA]
    assert _color(ws["K3"]) == mod.COLOR_CELDA[mod.BIEN] and _color(ws["I3"]) is None
    resumen = {f[1]: f[2] for f in ws.iter_rows(min_row=6, values_only=True) if f[1]}
    assert (resumen[mod.CON_ROJOS], resumen[mod.SIN_HALLAZGOS], resumen["Total"]) == (1, 1, 3)
    assert resumen["Columna 3"] == "bien 2"
    hallazgos = [[c.value for c in f] for f in wb["HALLAZGOS"].iter_rows(min_row=2)]
    assert [h[:3] for h in hallazgos] == [["HUS700002", "ROJO", mod.rpn.SIN_CUV]]
    tipos = [c.value for c in wb["TIPOS DE SOPORTE"][2]]
    assert tipos[:2] == [2, "HUS700002"] and tipos[-1] == 3
    assert any("Hoja2" in (c.value or "") for c in wb["LEEME"]["A"])
    # El CUV no es de la Hoja2: las 8 columnas no lo dicen, y por eso se cuenta aparte.
    assert mod.resumen_columnas(vs[0]) == "las 8 columnas bien"
    assert mod.fuera_de_la_hoja2(vs) == [
        "LO QUE NO ES DE LA HOJA2 (cada caso, en el detalle, hoja HALLAZGOS):",
        "- 1 factura(s) con algo en rojo que no dicen las 8 columnas: falta el cuv: 1",
    ]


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
    excels = sorted(p.name for p in salida.glob("*.xlsx"))
    hoy = f"{date.today():%d%m%Y}"
    assert excels == [f"DETALLE_VERIFICACION_GLOSAS_NUEVA_EPS_{hoy}_PRUEBA.xlsx",
                      f"NUEVA_EPS_GLOSAS_VERIFICADO_{hoy}_PRUEBA.xlsx"]  # fmt: skip
    assert (salida / mod.NOMBRE_INDICE).is_file() and (salida / mod.rpn.NOMBRE_CACHE).is_file()
    texto = capsys.readouterr().out
    assert "Facturas: 1  (PRUEBA)" in texto and "1/1 HUS700001: las 8 columnas bien" in texto
    assert "3. VERIFICAR QUE LAS AUTORIZACIONES QUE ESTAN…: bien 1" in texto
    assert "2. SI ES AFILIACION POR SAT: dato 1" in texto  # la corta va entera
    # El lanzador (opción 6) remite a este renglón para decir dónde quedó su Excel.
    assert f"Su Excel con las 8 columnas de la Hoja2: {salida / excels[1]}" in texto
    assert f"El detalle (de dónde salió cada dato): {salida / excels[0]}" in texto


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
    assert _col(mod, vs[0], 8) == ("SÍ CONCUERDA: los 3 PDF", mod.BIEN)


def test_sin_excel_o_con_varios_lo_dice(mod, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(mod, "buscar_excel", lambda *_a: [])
    monkeypatch.setattr(mod, "carpetas_del_excel", lambda: [tmp_path, tmp_path / "no existe"])
    assert mod.main(["--salida", str(tmp_path)]) == 2
    texto = capsys.readouterr().out
    # Dice dónde lo buscó (solo las carpetas que hay en el PC).
    assert "No hallé el Excel «NUEVA EPS GLOSAS» (.xlsx). Lo busqué en:" in texto
    assert str(tmp_path) in texto and "no existe" not in texto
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
