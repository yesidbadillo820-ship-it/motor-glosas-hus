"""Pruebas de tools/revision_previa_nueva_eps.py: la revisión de cada envío de NUEVA EPS
antes de radicarlo en FACTRAMED (NE-12 a NE-18 de docs/DECISIONES_DEL_AUDITOR.md).

Todo es inventado: el paciente, las facturas y las autorizaciones. La forma de cada
archivo sí es la de la muestra real que mandó Yesid el 16-12-2026 (ENV-241772): el RIPS
en .txt con JSON adentro, el ResultadosDoker del Ministerio, la FEV con «VALOR TOTAL
ORDEN DE SERVICIO», la autorización nueva de NUEVA EPS y la solicitud del Anexo 3.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from datetime import date
from pathlib import Path

import pytest

_RAIZ = Path(__file__).resolve().parents[2]
_MOTOR = _RAIZ / "tools" / "revision_previa_nueva_eps.py"

NIT = "900006037"
DOC = "1000222333"
FAC = "HUS700001"


def _cargar():
    spec = importlib.util.spec_from_file_location("revision_previa_nueva_eps", _MOTOR)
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
        page = doc.new_page()
        page.insert_text((30, 40), texto, fontsize=7)
    doc.save(str(ruta))
    doc.close()
    return ruta


def _rips(factura=FAC, procedimientos=(), otros=(), fecha="2026-11-24 13:44", nit=NIT, doc=DOC,
          tipo="CC", nacimiento=None):  # fmt: skip
    return {
        "numDocumentoIdObligado": nit,
        "numFactura": factura,
        "tipoNota": None,
        "numNota": None,
        "usuarios": [
            {"tipoDocumentoIdentificacion": tipo, "numDocumentoIdentificacion": doc,
             **({"fechaNacimiento": nacimiento} if nacimiento else {}),
             "servicios": {
                 "procedimientos": [
                     {"codProcedimiento": c, "numAutorizacion": a, "vrServicio": v,
                      "valorPagoModerador": 0, "fechaInicioAtencion": fecha}
                     for c, a, v in procedimientos],
                 "otrosServicios": [
                     {"codTecnologiaSalud": c, "nomTecnologiaSalud": "INTERNACION ADULTOS",
                      "cantidadOS": n, "numAutorizacion": a, "vrServicio": v,
                      "valorPagoModerador": 0, "fechaSuministroTecnologia": fecha}
                     for c, n, a, v in otros],
             }}
        ],
    }  # fmt: skip


def _cuv(factura=FAC, ok=True, rechazos=(), avisos=(), fecha="2026-12-07T18:54:37+00:00"):
    return {
        "ResultState": ok,
        "ProcesoId": 1,
        "NumFactura": factura,
        "CodigoUnicoValidacion": "c0ffee" if ok else None,
        "FechaRadicacion": fecha,
        "RutaArchivos": None,
        "ResultadosValidacion": [
            {"Clase": "RECHAZADO", "Codigo": c, "Descripcion": d, "Observaciones": "o",
             "PathFuente": "", "Fuente": "Rips"} for c, d in rechazos
        ] + [
            {"Clase": "NOTIFICACION", "Codigo": c, "Descripcion": d, "Observaciones": "o",
             "PathFuente": "", "Fuente": "FacturaElectronica"} for c, d in avisos
        ],
    }  # fmt: skip


def _fev(factura=FAC, total="1.500.000", doc=DOC):
    return (
        f"FACTURA ELECTRONICA DE VENTA {factura}\nCUFE: abc123\nPaciente CC {doc}\n"
        f"VALOR SUBTOTAL DE SERVICIOS PRESTADOS $ {total},00\n"
        f"VALOR TOTAL ORDEN DE SERVICIO\n$ {total},00"
    )


def _autorizacion(aut, filas=(), estancia=None, doc=DOC, tipo="CC", nacimiento=""):
    """La autorización nueva de NUEVA EPS, como la del PDE de la muestra. Con `nacimiento`,
    el renglón «Edad: … Fecha Nacimiento: DD/MM/AAAA» de la autorización de HUS602250."""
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
        f"Autorizada el:\n25/11/2026\nN° Autorización: (POS) 5251-{aut}\nCódigo Eps:\n"
        f"Afiliado:\n{tipo} {doc}\n"
        + (f"Edad: 7 Fecha Nacimiento: {nacimiento}\n" if nacimiento else "")
        + f"Ubicación del paciente:\nHOSPITALIZACION\n{cuerpo}\n"
        "Afiliado No Cancela Ningun Valor por concepto de Pago Moderador o Copago\n"
        "Autorizador: FULANO DE TAL\nAutorización Servicios"
    )


def _solicitud(numero, pide, periodo=("24/11/2026", "30/11/2026"), motivo="INGRESO"):
    """La solicitud del Anexo 3, con la tabla en renglones como en la muestra."""
    tabla = "\n".join(f"{cod}\n{cant},0000\n{desc}" for cod, cant, desc in pide)
    return (
        "MINISTERIO DE PROTECCIÓN SOCIAL\nSOLICITUD DE AUTORIZACIÓN DE SERVICIOS DE SALUD\n"
        f"No. Solicitud\n{numero}\nFecha y hora :\n25/11/2026 3:11:16 a. m.\n"
        f"Paciente CC {DOC}\nCodigo Cups\nCantidad\nDescripcion\n{tabla}\nJustificación Clinica\n"
        f"SE SOLICITA AUTORIZACIÓN POR SERVICIOS DE ESTANCIA DEL {periodo[0]} AL {periodo[1]}  {motivo}"
    )


def _correo(asunto):
    return (
        f"Correo de Hospital Universitario de Santander - {asunto}\n2 mensajes\n"
        "Autorizaciones <autorizaciones@ejemplo.gov.co>\n25 de noviembre de 2026 a las 3:19\n"
        "Para: radicacion@ejemplo.com.co\n7.0 AT3 INGRESO.pdf"
    )


def _envio(base: Path, nombre="ENV-240001-OK", factura=FAC, *, rips=None, rips_nombre=None,
           cuv=None, cuv_nombre=None, pdfs=None) -> Path:  # fmt: skip
    """Una carpeta ENV-… como la de Z:, con RIPS\\ y SOPORTES\\."""
    env = base / nombre
    (env / "RIPS").mkdir(parents=True, exist_ok=True)
    (env / "SOPORTES").mkdir(parents=True, exist_ok=True)
    if rips is not False:
        datos = (
            rips
            if rips is not None
            else _rips(factura, procedimientos=[("890701", "331960519", 1500000)])
        )
        (env / "RIPS" / (rips_nombre or f"Rips_{factura}.txt")).write_text(
            json.dumps(datos), encoding="utf-8"
        )
    if cuv is not False:
        datos = cuv if cuv is not None else _cuv(factura)
        nombre_cuv = cuv_nombre or f"ResultadosDoker_{factura}_071226135437271.json"
        (env / "RIPS" / nombre_cuv).write_text(json.dumps(datos), encoding="utf-8")
    if pdfs is None:
        pdfs = {
            "FEV": [_fev(factura)],
            "HEV": [f"HISTORIA CLINICA\nPaciente: CC {DOC}\nEvolución"],
            "PDE": [_autorizacion("331960519", [("890701", 1, "CONSULTA DE URGENCIAS")])],
        }
    for tipo, hojas in pdfs.items():
        _pdf(env / "SOPORTES" / f"{tipo}_{NIT}_{factura}.pdf", hojas)
    return env


def _revisar(mod, env: Path, tmp_path: Path, ocr=False):
    lector = mod.Lector(tmp_path / "salida", ocr=ocr)
    resultado = mod.revisar_envio(env, lector, avisar=lambda *_a: None)
    lector.guardar()
    return resultado


def _tipos(factura, nivel=None):
    return [h.tipo for h in factura.hallazgos if nivel is None or h.nivel == nivel]


# --------------------------- encontrar los envíos ----------------------------


def test_nombre_del_envio(mod):
    assert mod.nombre_envio("ENV-241772-OK") == "ENV-241772"
    assert mod.nombre_envio("env_241772 revisar") == "ENV-241772"
    assert mod.nombre_envio("otra carpeta") == "OTRA CARPETA"


def test_buscar_envios_halla_los_env_con_rips_o_soportes(mod, tmp_path):
    (tmp_path / "GESTORA 1" / "ENV-240001-OK" / "RIPS").mkdir(parents=True)
    (tmp_path / "GESTORA 2" / "sub" / "ENV-240002" / "SOPORTES").mkdir(parents=True)
    (tmp_path / "ENV-240003").mkdir()  # sin RIPS ni SOPORTES: no es un envío
    (tmp_path / "GESTORA 1" / "ENV-240001-OK" / "RIPS" / "ENV-999").mkdir()  # adentro de otro
    hallados = mod.buscar_envios(tmp_path)
    assert [p.name for p in hallados] == ["ENV-240001-OK", "ENV-240002"]
    assert mod.buscar_envios(hallados[0]) == [hallados[0]]


def test_el_json_se_reconoce_por_lo_que_trae_adentro(mod):
    assert mod.clase_de_json(_rips()) == "RIPS"
    assert mod.clase_de_json(_cuv()) == "CUV"
    assert mod.clase_de_json({"otra": 1}) == ""
    assert mod.clase_de_json([1, 2]) == ""


def test_inventario_lee_el_rips_en_txt_y_aparta_lo_que_no_va(mod, tmp_path):
    env = _envio(tmp_path)
    (env / "RIPS" / "notas.xlsx").write_bytes(b"x")
    (env / "SOPORTES" / "Thumbs.db").write_bytes(b"x")
    (env / "SOPORTES" / "escaneo sin nombre.pdf").write_bytes(b"%PDF")
    e = mod.inventario(env)
    assert list(e.facturas) == [FAC]
    f = e.facturas[FAC]
    assert [p.name for p in f.rips] == [f"Rips_{FAC}.txt"]
    assert len(f.cuv) == 1 and len(f.soportes) == 3
    assert sorted(p.name for p, _por in e.sueltos) == ["escaneo sin nombre.pdf", "notas.xlsx"]


# --------------------------- la factura que está bien ------------------------


def test_la_factura_completa_queda_lista(mod, tmp_path):
    env = _envio(tmp_path)
    e = _revisar(mod, env, tmp_path, ocr=True)
    f = e.facturas[FAC]
    assert f.veredicto == mod.LISTA, [(h.tipo, h.detalle) for h in f.hallazgos]
    assert f.rojos == 0 and f.amarillos == 0
    assert _tipos(f, mod.INFO) == [mod.RIPS_TXT]  # NE-18: el .txt no es error
    assert f.datos["total_rips"] == f.datos["total_fev"] == 1500000
    assert f.cuv_elegido.name.startswith("ResultadosDoker_")
    assert all(s.paciente == "sí" for s in f.soportes)
    assert [x["estado"] for x in f.servicios] == ["OK"]
    assert e.listas == [f] and e.retenidas == []


# --------------------------- RIPS y CUV --------------------------------------


@pytest.mark.parametrize(
    "cuv, tipo",
    [
        (False, "FALTA EL CUV"),
        ({**_cuv(), "ResultState": False, "CodigoUnicoValidacion": None}, "CUV RECHAZADO"),
        (_cuv(ok=True, rechazos=[("RVG01", "Falta un dato")]), "CUV RECHAZADO"),
    ],
)
def test_sin_cuv_o_con_rechazo_se_retiene(mod, tmp_path, cuv, tipo):
    f = _revisar(mod, _envio(tmp_path, cuv=cuv), tmp_path).facturas[FAC]
    assert tipo in _tipos(f, mod.ROJO)
    assert f.veredicto == mod.RETENIDA


def test_el_aviso_del_contrato_es_amarillo_y_las_notificaciones_van_en_su_hoja(mod, tmp_path):
    cuv = _cuv(
        avisos=[("FED137", "El Contrato no se encuentra aprobado"), ("RVC017", "Validar CUPS")]
    )
    f = _revisar(mod, _envio(tmp_path, cuv=cuv), tmp_path).facturas[FAC]
    assert _tipos(f, mod.AMARILLO) == [mod.CUV_AVISO_CONTRATO]
    assert mod.CUV_NOTIFICACIONES in _tipos(f, mod.INFO)
    assert sorted(a["codigo"] for a in f.avisos_cuv) == ["FED137", "RVC017"]
    assert f.veredicto == mod.LISTA  # el amarillo no retiene


def test_con_dos_cuv_se_usa_el_mas_nuevo_que_paso(mod, tmp_path):
    env = _envio(
        tmp_path,
        cuv=_cuv(fecha="2026-12-07T10:00:00+00:00"),
        cuv_nombre="ResultadosDoker_HUS700001_A.json",
    )
    viejo_malo = _cuv(ok=False, fecha="2026-12-01T10:00:00+00:00")
    (env / "RIPS" / "ResultadosDoker_HUS700001_B.json").write_text(
        json.dumps(viejo_malo), encoding="utf-8"
    )
    f = _revisar(mod, env, tmp_path).facturas[FAC]
    assert f.cuv_elegido.name == "ResultadosDoker_HUS700001_A.json"
    assert _tipos(f, mod.AMARILLO) == [mod.CUV_REPETIDO]
    assert f.veredicto == mod.LISTA


def test_el_rips_ilegible_no_dice_ademas_que_falta(mod, tmp_path):
    env = _envio(tmp_path, rips=False)
    (env / "RIPS" / f"Rips_{FAC}.json").write_text("{esto no es json", encoding="utf-8")
    f = _revisar(mod, env, tmp_path).facturas[FAC]
    assert _tipos(f, mod.ROJO) == [mod.RIPS_ILEGIBLE]


def test_el_rips_de_otro_prestador_se_retiene(mod, tmp_path):
    rips = _rips(procedimientos=[("890701", "331960519", 1500000)], nit="800123456")
    f = _revisar(mod, _envio(tmp_path, rips=rips), tmp_path).facturas[FAC]
    assert mod.RIPS_OTRO_NIT in _tipos(f, mod.ROJO)


def test_la_atencion_anterior_al_1_de_septiembre_de_2025_no_va_a_factramed(mod, tmp_path):
    rips = _rips(procedimientos=[("890701", "331960519", 1500000)], fecha="2025-08-30 10:00")
    f = _revisar(mod, _envio(tmp_path, rips=rips), tmp_path).facturas[FAC]
    assert mod.FECHA_VIEJA in _tipos(f, mod.ROJO)


def test_la_factura_que_solo_trae_pdf_se_retiene(mod, tmp_path):
    f = _revisar(mod, _envio(tmp_path, rips=False, cuv=False), tmp_path).facturas[FAC]
    assert {mod.SIN_RIPS, mod.SIN_CUV} <= set(_tipos(f, mod.ROJO))


# --------------------------- los PDF -----------------------------------------


def test_sin_fev_se_retiene(mod, tmp_path):
    pdfs = {
        "HEV": [f"Paciente CC {DOC}"],
        "PDE": [_autorizacion("331960519", [("890701", 1, "CONSULTA")])],
    }
    f = _revisar(mod, _envio(tmp_path, pdfs=pdfs), tmp_path).facturas[FAC]
    assert mod.SIN_FEV in _tipos(f, mod.ROJO)


def test_la_fev_de_otra_factura_se_retiene(mod, tmp_path):
    pdfs = {
        "FEV": [_fev("HUS799999")],
        "PDE": [_autorizacion("331960519", [("890701", 1, "CONSULTA")])],
    }
    f = _revisar(mod, _envio(tmp_path, pdfs=pdfs), tmp_path).facturas[FAC]
    assert mod.FEV_DE_OTRA in _tipos(f, mod.ROJO)


def test_el_total_de_la_fev_que_no_cuadra_es_amarillo(mod, tmp_path):
    pdfs = {
        "FEV": [_fev(total="1.600.000")],
        "PDE": [_autorizacion("331960519", [("890701", 1, "CONSULTA")])],
    }
    f = _revisar(mod, _envio(tmp_path, pdfs=pdfs), tmp_path).facturas[FAC]
    assert _tipos(f, mod.AMARILLO) == [mod.TOTAL_DISTINTO]
    assert "$1.600.000" in f.hallazgos[0].detalle and "$1.500.000" in f.hallazgos[0].detalle


def test_el_nombre_el_nit_y_el_tipo_de_cada_pdf(mod, tmp_path):
    env = _envio(tmp_path)
    _pdf(env / "SOPORTES" / f"HEV_800123456_{FAC}.pdf", [f"Paciente CC {DOC}"])
    _pdf(env / "SOPORTES" / f"XYZ_{NIT}_{FAC}.pdf", [f"Paciente CC {DOC}"])
    _pdf(env / "SOPORTES" / f"soporte {FAC}.pdf", [f"Paciente CC {DOC}"])
    f = _revisar(mod, env, tmp_path).facturas[FAC]
    assert sorted(_tipos(f, mod.ROJO)) == sorted([mod.NIT_MALO, mod.NOMBRE_MALO])
    assert _tipos(f, mod.AMARILLO) == [mod.TIPO_DESCONOCIDO]


def test_el_pdf_que_no_abre_se_retiene(mod, tmp_path):
    env = _envio(tmp_path)
    (env / "SOPORTES" / f"EPI_{NIT}_{FAC}.pdf").write_bytes(b"%PDF-1.4 esto no es un pdf")
    f = _revisar(mod, env, tmp_path).facturas[FAC]
    assert mod.PDF_DANADO in _tipos(f, mod.ROJO)


def test_el_pdf_de_otro_paciente_se_retiene(mod, tmp_path):
    env = _envio(tmp_path)
    _pdf(env / "SOPORTES" / f"EPI_{NIT}_{FAC}.pdf", ["EPICRISIS\nPaciente CC 99887766"])
    _pdf(env / "SOPORTES" / f"CRC_{NIT}_{FAC}.pdf", ["Hoja sin datos del paciente"])
    f = _revisar(mod, env, tmp_path).facturas[FAC]
    assert _tipos(f, mod.ROJO) == [mod.OTRO_PACIENTE_PDF]
    assert _tipos(f, mod.AMARILLO) == [mod.PACIENTE_NO_HALLADO]


# --------------------------- las autorizaciones ------------------------------


def test_la_autorizacion_de_otro_servicio_se_retiene(mod, tmp_path):
    pdfs = {"FEV": [_fev()], "PDE": [_autorizacion("331960519", [("881332", 1, "ECOGRAFIA")])]}
    f = _revisar(mod, _envio(tmp_path, pdfs=pdfs), tmp_path).facturas[FAC]
    assert "LA AUTORIZACIÓN ES DE OTRO SERVICIO" in _tipos(f, mod.ROJO)


def test_el_codigo_tapado_por_una_palomita_no_retiene_la_factura(mod, tmp_path):
    """HUS601528 (16-12-2026, ENV-241710), con otros números: una palomita a mano
    sobre el «89» de 891509 hizo leer «1509». La descripción del catálogo lo
    reconoce y la factura queda lista."""
    rips = _rips(
        procedimientos=[
            ("891509", "331960519", 81700),
            ("891509", "331960519", 81700),
            ("930860", "331960519", 98900),
            ("930860", "331960519", 98900),
        ]
    )
    filas = [
        ("1509", 2, "NEUROCONDUCCION (CADA NERVIO)"),
        ("930860", 2, "ELECTROMIOGRAFIA EN CADA EXTREMIDAD (UNO O MAS MUSCULOS)"),
    ]
    pdfs = {"FEV": [_fev(total="361.200")], "PDE": [_autorizacion("331960519", filas)]}
    f = _revisar(mod, _envio(tmp_path, rips=rips, pdfs=pdfs), tmp_path).facturas[FAC]
    assert _tipos(f, mod.ROJO) == [] and f.veredicto == mod.LISTA


def test_la_autorizacion_del_pde_que_el_rips_no_usa_es_amarillo(mod, tmp_path):
    """Aprobado el 16-12-2026: servicios autorizados que no se cobran quedan para decidir."""
    pdfs = {
        "FEV": [_fev()],
        "PDE": [_autorizacion("331960519", [("890701", 1, "CONSULTA DE URGENCIAS")]),
                _autorizacion("332412386", [("903850", 1, "LIQUIDO CEFALORRAQUIDEO")])],
    }  # fmt: skip
    f = _revisar(mod, _envio(tmp_path, pdfs=pdfs), tmp_path).facturas[FAC]
    assert _tipos(f, mod.AMARILLO) == ["AUTORIZACIÓN DEL PDE QUE NO ESTÁ EN EL RIPS"]
    assert "332412386" in f.hallazgos[0].detalle and f.hallazgos[0].pagina == "2"
    assert f.veredicto == mod.LISTA


def test_estancia_sin_autorizacion_es_roja_aunque_el_pde_no_traiga_estancia(mod, tmp_path):
    """NE-17: la estancia sin número va en rojo siempre, con los días y la plata."""
    rips = _rips(procedimientos=[("890701", "331960519", 300000)],
                 otros=[("129A02", 2, None, 876800), ("129A02", 1, None, 438400)])  # fmt: skip
    pdfs = {"FEV": [_fev(total="1.615.200")],
            "PDE": [_autorizacion("331960519", [("890701", 1, "CONSULTA DE URGENCIAS")])]}  # fmt: skip
    f = _revisar(mod, _envio(tmp_path, rips=rips, pdfs=pdfs), tmp_path).facturas[FAC]
    rojos = [h for h in f.hallazgos if h.nivel == mod.ROJO]
    assert [h.tipo for h in rojos] == [mod.ESTANCIA_SIN_AUT]
    assert "3 día(s)" in rojos[0].detalle and "$1.315.200" in rojos[0].detalle
    assert "no trae ninguna autorización de este código" in rojos[0].detalle
    assert f.estancia == [
        {"codigo": "129A02", "cobrados": 3.0, "con_aut": 0.0, "autorizado_pde": 0.0,
         "sin_aut": 3.0, "valor_sin": 1315200.0, "autorizaciones": "ninguna",
         "pedido": "no se halló", "otros_pedidos": ""}
    ]  # fmt: skip
    assert f.veredicto == mod.RETENIDA


def test_estancia_autorizada_que_el_rips_cobra_sin_el_numero(mod, tmp_path):
    """El PDE da 3 días con un número; el RIPS cobra 1 con él y 2 sin número."""
    rips = _rips(procedimientos=[("890701", "331960519", 300000)],
                 otros=[("129A02", 1, "331995858", 438400), ("129A02", 2, None, 876800)])  # fmt: skip
    pdfs = {"FEV": [_fev(total="1.615.200")],
            "PDE": [_autorizacion("331960519", [("890701", 1, "CONSULTA DE URGENCIAS")]),
                    _autorizacion("331995858", estancia=(3, "129A02"))]}  # fmt: skip
    f = _revisar(mod, _envio(tmp_path, rips=rips, pdfs=pdfs), tmp_path).facturas[FAC]
    rojos = [h for h in f.hallazgos if h.nivel == mod.ROJO]
    assert [h.tipo for h in rojos] == [mod.ESTANCIA_SIN_AUT]  # una vez, no dos
    assert "basta con ponerles el número" in rojos[0].detalle
    assert rojos[0].pagina == "2"
    assert f.estancia[0]["autorizado_pde"] == 3.0 and f.estancia[0]["con_aut"] == 1.0


def test_la_solicitud_del_anexo_3_no_es_una_autorizacion(mod, tmp_path):
    """Se lee aparte, como prueba de lo pedido, y no queda como autorización «(no se leyó)»."""
    rips = _rips(procedimientos=[("890701", "331960519", 300000)],
                 otros=[("107M01", 2, None, 2497000)])  # fmt: skip
    pdfs = {
        "FEV": [_fev(total="2.797.000")],
        "PDE": [
            _autorizacion("331960519", [("890701", 1, "CONSULTA DE URGENCIAS")]),
            _solicitud("3661", [("110A01", 7, "INTERNACION EN UNIDAD DE CUIDADO INTENSIVO")],
                       periodo=("27/11/2026", "04/12/2026"), motivo="CAMBIO DE ESTANCIA"),
            _correo(f"AT3 CAMBIO DE ESTANCIA FULANA DE TAL CC {DOC} - 2026"),
        ],
    }  # fmt: skip
    f = _revisar(mod, _envio(tmp_path, rips=rips, pdfs=pdfs), tmp_path).facturas[FAC]
    assert [r["aut"] for r in f.registros] == ["331960519"]
    sol, correo = f.solicitudes
    assert (sol["numero"], sol["hoja"], sol["periodo"], sol["motivo"]) == (
        "3661",
        2,
        "del 27/11/2026 al 04/12/2026",
        "CAMBIO DE ESTANCIA",
    )
    assert sol["pide"] == [{"cod": "110A01", "cant": 7.0}]
    assert correo["texto"] == "Asunto: AT3 CAMBIO DE ESTANCIA"
    assert "FULANA" not in json.dumps(f.solicitudes) and DOC not in json.dumps(f.solicitudes)
    rojo = next(h for h in f.hallazgos if h.tipo == mod.ESTANCIA_SIN_AUT)
    assert "otra estancia que el RIPS no cobra: 110A01 ×7 (sol. 3661" in rojo.detalle


def test_sin_pde_y_con_autorizaciones_en_el_rips(mod, tmp_path):
    pdfs = {"FEV": [_fev()], "HEV": [f"Paciente CC {DOC}"]}
    f = _revisar(mod, _envio(tmp_path, pdfs=pdfs), tmp_path).facturas[FAC]
    assert _tipos(f, mod.AMARILLO) == [mod.SIN_PDE, "NO SE PUDO VERIFICAR"]


# --------------------------- el Excel y la corrida ---------------------------


def test_el_excel_trae_las_hojas_y_cada_hallazgo(mod, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from datetime import date

    rips = _rips(
        procedimientos=[("890701", "331960519", 300000)], otros=[("129A02", 1, None, 438400)]
    )
    env = _envio(tmp_path, rips=rips, pdfs={"FEV": [_fev(total="738.400")],
                 "PDE": [_autorizacion("331960519", [("890701", 1, "CONSULTA")])]})  # fmt: skip
    e = _revisar(mod, env, tmp_path)
    ruta = mod.escribir_excel(e, tmp_path / "salida", hoy=date(2026, 12, 16))
    assert ruta.name == "REVISION_PREVIA_NUEVA_EPS_ENV-240001_16122026.xlsx"
    wb = openpyxl.load_workbook(ruta)
    assert wb.sheetnames == ["RESUMEN", "HALLAZGOS", "MIRAR A OJO", "ESTANCIA",
                             "AUTORIZACIONES PDE", "SOLICITUDES ANEXO 3", "SERVICIOS RIPS",
                             "SOPORTES", "AVISOS CUV", "SIN FACTURA", "LEEME"]  # fmt: skip
    assert wb["MIRAR A OJO"].max_row == 1  # sin hojas escaneadas, solo el encabezado
    resumen = wb["RESUMEN"]
    assert [c.value for c in resumen[2]][:4] == [FAC, "RETENIDA", 1, 0]
    assert resumen["B2"].fill.fgColor.rgb.endswith("F8CBAD")  # rojo
    hallazgos = [[c.value for c in fila] for fila in wb["HALLAZGOS"].iter_rows(min_row=2)]
    assert [h[1:3] for h in hallazgos] == [["ROJO", mod.ESTANCIA_SIN_AUT], ["INFO", mod.RIPS_TXT]]
    assert wb["ESTANCIA"].max_row == 2


def test_la_corrida_deja_el_excel_y_no_toca_la_carpeta(mod, tmp_path, capsys):
    pytest.importorskip("openpyxl")
    base = tmp_path / "Z"
    env = _envio(base)
    _envio(base, nombre="ENV-240002-OK", factura="HUS700002")
    antes = {p: (p.stat().st_size, p.stat().st_mtime_ns) for p in base.rglob("*") if p.is_file()}
    salida = tmp_path / "salida"
    assert (
        mod.main(
            [
                "--carpeta",
                str(base),
                "--salida",
                str(salida),
                "--envio",
                "ENV-240001-OK",
                "--sin-ocr",
            ]
        )
        == 0
    )
    despues = {p: (p.stat().st_size, p.stat().st_mtime_ns) for p in base.rglob("*") if p.is_file()}
    assert antes == despues
    excels = sorted(p.name for p in salida.glob("*.xlsx"))
    assert len(excels) == 1 and excels[0].startswith("REVISION_PREVIA_NUEVA_EPS_ENV-240001_")
    assert (salida / mod.NOMBRE_CACHE).is_file()
    salida_texto = capsys.readouterr().out
    assert "1/1 HUS700001: LISTA" in salida_texto
    assert env.is_dir()


def test_la_carpeta_que_no_existe(mod, tmp_path, capsys):
    assert mod.main(["--carpeta", str(tmp_path / "no hay"), "--salida", str(tmp_path)]) == 2
    assert "No encuentro la carpeta" in capsys.readouterr().out


def test_lo_leido_queda_guardado_y_no_se_vuelve_a_leer(mod, tmp_path, monkeypatch):
    env = _envio(tmp_path)
    _revisar(mod, env, tmp_path)

    def no_vuelvas(*_a, **_k):
        raise AssertionError("volvió a leer un PDF que ya estaba en el caché")

    monkeypatch.setattr(mod, "leer_primeras_hojas", no_vuelvas)
    monkeypatch.setattr(mod.ade, "_texto_pdf", no_vuelvas)
    f = _revisar(mod, env, tmp_path).facturas[FAC]
    assert f.veredicto == mod.LISTA


def test_el_envio_vacio_no_se_cae(mod, tmp_path):
    pytest.importorskip("openpyxl")
    env = tmp_path / "ENV-240009"
    (env / "RIPS").mkdir(parents=True)
    (env / "SOPORTES").mkdir()
    e = _revisar(mod, env, tmp_path)
    assert e.facturas == {} and e.listas == []
    assert mod.escribir_excel(e, tmp_path / "salida").is_file()


def test_no_lee_las_variables_ni_escribe_claves(mod):
    """Esta revisión no entra al portal: no tiene por qué tocar usuarios ni claves."""
    fuente = _MOTOR.read_text(encoding="utf-8")
    assert "getpass" not in fuente and "os.environ" not in fuente
    assert os.sep  # el módulo carga en cualquier sistema


# --------------------------- el Excel abierto --------------------------------


def test_si_el_excel_esta_abierto_lo_deja_al_lado_y_lo_dice(mod, tmp_path, monkeypatch):
    """En Windows, un Excel abierto no se deja reemplazar: la corrida no se cae al
    final, deja el Excel con la hora y no toca el que está abierto."""
    openpyxl = pytest.importorskip("openpyxl")
    ruta = tmp_path / "REVISION_PREVIA_NUEVA_EPS_ENV-240001_16122026.xlsx"
    ruta.write_bytes(b"el que tiene abierto")
    real = Path.replace

    def abierto(self, destino):
        if Path(destino) == ruta:
            raise PermissionError(13, "El archivo está abierto en Excel")
        return real(self, destino)

    monkeypatch.setattr(Path, "replace", abierto)
    avisos = []
    otra = mod.guardar_libro(openpyxl.Workbook(), ruta, avisos.append)
    assert otra.parent == ruta.parent and otra.name.startswith(ruta.stem + "_")
    assert ruta.read_bytes() == b"el que tiene abierto"
    assert openpyxl.load_workbook(otra).sheetnames
    assert not list(tmp_path.glob("*.tmp.xlsx"))
    assert len(avisos) == 1 and ruta.name in avisos[0] and otra.name in avisos[0]


def test_la_letra_invisible_del_escaneo_no_tumba_el_excel(mod, tmp_path):
    """17-12-2026: la corrida de las 205 facturas de la verificación de glosas leyó todo y
    se cayó al escribir el Excel (IllegalCharacterError, hoja AUTORIZACIONES PDE): el texto
    de un PDE escaneado traía una letra de control que Excel no deja escribir. Cada celda
    se limpia: se quita esa letra y el texto se corta en 32.000."""
    openpyxl = pytest.importorskip("openpyxl")
    sucio = "AUTORIZACI\x0bN 331960519\x01 de\x1f la hoja\x00 3"
    assert mod.celda(sucio) == "AUTORIZACIN 331960519 de la hoja 3"
    assert mod.celda("a" * 40000) == "a" * 32000
    assert mod.celda(1500000) == 1500000 and mod.celda(None) is None
    assert mod.celda("tabulador\tsalto\nretorno\r") == "tabulador\tsalto\nretorno\r"  # sí van
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    mod._hoja(wb, "AUTORIZACIONES PDE", ["Factura", "Qué\x07 autoriza"], [14, 70],
              [["HUS700001", sucio], ["HUS700002", 3]])  # fmt: skip
    ruta = mod.guardar_libro(wb, tmp_path / "con_letra_invisible.xlsx")
    ws = openpyxl.load_workbook(ruta)["AUTORIZACIONES PDE"]
    assert [[c.value for c in f] for f in ws.iter_rows()] == [
        ["Factura", "Qué autoriza"],
        ["HUS700001", "AUTORIZACIN 331960519 de la hoja 3"],
        ["HUS700002", 3],
    ]


# --------------------------- el tipo y el número de documento ----------------
# Yesid, 16-12-2026: «QUE EL TIPO DE DOCUMENTO Y EL DOCUMENTO SEA EL MISMO EN TODOS LOS
# SOPORTES EN SUS PDF Y EN LOS JSON». Las formas de escribirlo son las de los soportes
# de la muestra real ENV-241772; los números son inventados.

_CRC_SIN_DOCUMENTO = "COMPROBANTE DE RECIBIDO DEL USUARIO\nIdentificado con:"


def _pdf_escaneado(ruta: Path) -> Path:
    """Una hoja escaneada: una imagen y ninguna letra."""
    fitz = pytest.importorskip("fitz")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    pix = fitz.Pixmap(fitz.csGRAY, fitz.IRect(0, 0, 40, 40), False)
    pix.clear_with(200)
    doc.new_page().insert_image(fitz.Rect(50, 50, 250, 250), pixmap=pix)
    doc.save(str(ruta))
    doc.close()
    return ruta


def _ocr_falso(monkeypatch, mod, texto, llamadas=None):
    """Tesseract de mentiras: lee `texto` en cualquier hoja y anota qué PDF leyó."""
    monkeypatch.setattr(mod.ade, "_lang_ocr", lambda: "spa")

    def ocr(pg, dpi=200, config=""):
        if llamadas is not None:
            llamadas.append((Path(pg.parent.name).name, dpi))
        return texto

    monkeypatch.setattr(mod.ade, "_ocr_pagina", ocr)


@pytest.mark.parametrize(
    "texto, tipos",
    [
        (f"Tipo Documento:\nCédulaCiudadanía\nNúmero: {DOC}\nEdad:", {"CC"}),  # EPI
        # HEV: «No. Historia: TI…» es el número de la historia; el documento va abajo.
        (f"No. Historia: TI{DOC}\nIdentificacion: Cédula_Ciudadanía\n{DOC}\nFecha", {"CC"}),
        (f"Nº Historia Clínica:\n{DOC}\nTipo documento\nCédula_Ciudadanía", {"CC"}),  # OPF
        (f"Afiliado:\nCC {DOC}    PEREZ JUAN", {"CC"}),  # PDE
        (f"Identificado con: CC No. {DOC}", {"CC"}),  # CRC, leído con OCR
        (f"Identificación: {DOC}\nSexo: Femenino", set()),  # HAM: no escribe el tipo
        (f"PACIENTE: ({DOC} JUAN PEREZ)", set()),  # RAN
        (f"T.I. {DOC}", {"TI"}),
        ("R.C. No 1.000.222.333", {"RC"}),
        ("TARJETA DE IDENTIDAD No. 1.000.222.333", {"TI"}),
        (f"CEDULA DE EXTRANJERIA {DOC}", {"CE"}),
        (f"PPT {DOC}", {"PT"}),
        (f"PEP: {DOC}", {"PE"}),
        (f"Documento:\n{DOC}\nTipo: TI", {"TI"}),
        (f"Paciente: CC {DOC} acompañante TI 99887766", {"CC"}),  # el TI es de otro número
        (f"VIA SC\nJUAN PEREZ {DOC}", set()),  # «SC» suelto no es el tipo
        (f"PA 120/80 FC 80\n{DOC}", set()),  # ni la presión arterial
        (f"Documento de identidad {DOC}", set()),
        (f"{DOC}5", set()),  # otro número que empieza igual
    ],
)
def test_el_tipo_que_el_pdf_escribe_junto_al_numero(mod, texto, tipos):
    assert mod.tipos_junto_al_documento(texto, DOC) == tipos


def test_el_tipo_distinto_al_del_rips_retiene_la_factura(mod, tmp_path):
    """El RIPS dice TI y la FEV, la historia y la autorización dicen CC."""
    rips = _rips(procedimientos=[("890701", "331960519", 1500000)], tipo="TI")
    f = _revisar(mod, _envio(tmp_path, rips=rips), tmp_path).facturas[FAC]
    distintos = [h for h in f.hallazgos if h.tipo == mod.TIPO_DOC_DISTINTO]
    assert sorted(h.archivo[:3] for h in distintos) == ["FEV", "HEV", "PDE"]
    assert {h.nivel for h in distintos} == {mod.ROJO}
    assert (
        f"junto al documento {DOC} dice CC (hoja 1); el RIPS dice TI. Está en la letra del PDF,"
        " no en OCR." in distintos[0].detalle
    )
    assert distintos[0].pagina == "1" and distintos[0].que_hacer
    assert f.veredicto == mod.RETENIDA
    assert {s.tipo_doc for s in f.soportes} == {"CC"}


def test_el_mismo_tipo_no_es_hallazgo_y_el_excel_lo_muestra(mod, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    pdfs = {
        "FEV": [_fev()],
        "HEV": [f"HISTORIA CLINICA\nIdentificación: {DOC}\nSexo"],  # no escribe el tipo
        "PDE": [_autorizacion("331960519", [("890701", 1, "CONSULTA DE URGENCIAS")])],
    }
    e = _revisar(mod, _envio(tmp_path, pdfs=pdfs), tmp_path)
    f = e.facturas[FAC]
    assert mod.TIPO_DOC_DISTINTO not in _tipos(f) and f.veredicto == mod.LISTA
    wb = openpyxl.load_workbook(mod.escribir_excel(e, tmp_path / "salida"))
    filas = [[c.value for c in fila] for fila in wb["SOPORTES"].iter_rows()]
    junto = filas[0].index("Tipo de documento junto al número")
    del_rips = filas[0].index("Tipo de documento en el RIPS")
    assert {fila[1][:3]: fila[junto] for fila in filas[1:]} == {
        "FEV": "CC",
        "HEV": "no lo escribe",
        "PDE": "CC",
    }
    assert {fila[del_rips] for fila in filas[1:]} == {"CC"}
    assert wb["RESUMEN"]["G1"].value == "Documento del paciente"
    assert wb["RESUMEN"]["G2"].value == f"CC {DOC}"


def test_el_tipo_leido_con_ocr_o_mezclado_va_en_amarillo(mod, tmp_path, monkeypatch):
    """Lo propuso Claude (P-332): el OCR puede leer mal, y el PDF que trae los dos tipos
    también trae el del RIPS. Se mira; no se retiene."""
    env = _envio(tmp_path)
    _pdf(env / "SOPORTES" / f"EPI_{NIT}_{FAC}.pdf",
         [f"EPICRISIS\nPaciente: TI {DOC}\nIdentificacion: CC {DOC}"])  # fmt: skip
    _pdf_escaneado(env / "SOPORTES" / f"CRC_{NIT}_{FAC}.pdf")
    _ocr_falso(monkeypatch, mod, f"Identificado con: TI No. {DOC}")
    f = _revisar(mod, env, tmp_path, ocr=True).facturas[FAC]
    distintos = {h.archivo[:3]: h for h in f.hallazgos if h.tipo == mod.TIPO_DOC_DISTINTO}
    assert set(distintos) == {"EPI", "CRC"}
    assert {h.nivel for h in distintos.values()} == {mod.AMARILLO}
    assert "dice TI (hoja 1) y también CC (hoja 1); el RIPS dice CC." in distintos["EPI"].detalle
    assert "Esa hoja es escaneada y se leyó con OCR" in distintos["CRC"].detalle
    assert f.veredicto == mod.LISTA


def test_el_rips_con_dos_tipos_para_el_mismo_numero_se_retiene(mod, tmp_path):
    rips = _rips(procedimientos=[("890701", "331960519", 1500000)])
    rips["usuarios"].append(
        {"tipoDocumentoIdentificacion": "TI", "numDocumentoIdentificacion": DOC, "servicios": {}}
    )
    f = _revisar(mod, _envio(tmp_path, rips=rips), tmp_path).facturas[FAC]
    assert _tipos(f, mod.ROJO) == [mod.RIPS_DOS_TIPOS]
    assert f"el documento {DOC} va como CC y como TI" in f.hallazgos[0].detalle
    # Los PDF dicen CC, que el RIPS también trae: el error es del RIPS, no de ellos.
    assert mod.TIPO_DOC_DISTINTO not in _tipos(f)
    assert f.veredicto == mod.RETENIDA


def test_el_rips_con_dos_pacientes_va_en_amarillo(mod, tmp_path):
    rips = _rips(procedimientos=[("890701", "331960519", 1500000)])
    rips["usuarios"].append(
        {"tipoDocumentoIdentificacion": "CC", "numDocumentoIdentificacion": "99887766",
         "servicios": {}}
    )  # fmt: skip
    f = _revisar(mod, _envio(tmp_path, rips=rips), tmp_path).facturas[FAC]
    assert _tipos(f, mod.AMARILLO) == [mod.RIPS_VARIOS_PACIENTES]
    assert f.veredicto == mod.LISTA


# --------------------------- la segunda mirada con OCR -----------------------


def test_la_segunda_mirada_halla_el_documento_que_las_letras_no_traen(mod, tmp_path, monkeypatch):
    """ENV-241710 (16-12-2026): 14 de 18 CRC traían letras pero no el documento. Antes de
    decir «no se halló», la hoja se vuelve a mirar con OCR, y lo leído queda guardado."""
    env = _envio(tmp_path)
    _pdf(env / "SOPORTES" / f"CRC_{NIT}_{FAC}.pdf", [_CRC_SIN_DOCUMENTO])
    llamadas = []
    _ocr_falso(monkeypatch, mod, f"{_CRC_SIN_DOCUMENTO} CC No. {DOC}", llamadas)
    f = _revisar(mod, env, tmp_path, ocr=True).facturas[FAC]
    crc = next(s for s in f.soportes if s.tipo == "CRC")
    assert (crc.paciente, crc.tipo_doc, crc.hojas_ocr) == ("sí, con OCR", "CC", 1)
    assert mod.PACIENTE_NO_HALLADO not in _tipos(f) and f.veredicto == mod.LISTA
    assert llamadas == [(f"CRC_{NIT}_{FAC}.pdf", 300)]
    llamadas.clear()
    f = _revisar(mod, env, tmp_path, ocr=True).facturas[FAC]  # la segunda corrida
    assert llamadas == []
    assert next(s for s in f.soportes if s.tipo == "CRC").paciente == "sí, con OCR"


def test_si_la_segunda_mirada_no_lo_halla_sigue_en_amarillo(mod, tmp_path, monkeypatch):
    """La segunda mirada solo puede hallar el documento. Si el OCR lee otro número (puede
    leer mal un dígito), la hoja no pasa a rojo: queda en «no se halló», como antes."""
    env = _envio(tmp_path)
    _pdf(env / "SOPORTES" / f"CRC_{NIT}_{FAC}.pdf", [_CRC_SIN_DOCUMENTO])
    _ocr_falso(monkeypatch, mod, "Identificado con: CC No. 1000222833")
    f = _revisar(mod, env, tmp_path, ocr=True).facturas[FAC]
    assert _tipos(f, mod.ROJO) == []
    assert _tipos(f, mod.AMARILLO) == [mod.PACIENTE_NO_HALLADO]
    assert next(s for s in f.soportes if s.tipo == "CRC").paciente == "no"


def test_sin_tesseract_no_hay_segunda_mirada(mod, tmp_path, monkeypatch):
    env = _envio(tmp_path)
    _pdf(env / "SOPORTES" / f"CRC_{NIT}_{FAC}.pdf", [_CRC_SIN_DOCUMENTO])
    monkeypatch.setattr(mod.ade, "_lang_ocr", lambda: "")

    def no_relee(*_a, **_k):
        raise AssertionError("sin Tesseract no hay nada que releer")

    monkeypatch.setattr(mod.Lector, "con_ocr", no_relee)
    f = _revisar(mod, env, tmp_path, ocr=True).facturas[FAC]
    assert _tipos(f, mod.AMARILLO) == [mod.PACIENTE_NO_HALLADO]


def test_la_segunda_mirada_con_tesseract_lee_el_numero_pegado_como_imagen(mod, tmp_path):
    """Con Tesseract de verdad: la hoja trae letras y el documento va en una imagen pegada
    encima. Las letras no traen el número; el OCR de la segunda mirada sí."""
    fitz = pytest.importorskip("fitz")
    if not mod.ade._lang_ocr():
        pytest.skip("este equipo no tiene Tesseract")
    env = _envio(tmp_path)
    tira = fitz.open()
    hoja = tira.new_page(width=300, height=40)
    hoja.insert_text((5, 25), f"CC No. {DOC}", fontsize=16)
    imagen = hoja.get_pixmap(matrix=fitz.Matrix(3, 3))
    tira.close()
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((40, 60), "COMPROBANTE DE RECIBIDO DEL USUARIO", fontsize=11)
    page.insert_text((40, 90), "Identificado con:", fontsize=11)
    page.insert_image(fitz.Rect(150, 75, 450, 115), pixmap=imagen)
    doc.save(str(env / "SOPORTES" / f"CRC_{NIT}_{FAC}.pdf"))
    doc.close()
    f = _revisar(mod, env, tmp_path, ocr=True).facturas[FAC]
    crc = next(s for s in f.soportes if s.tipo == "CRC")
    assert (crc.paciente, crc.tipo_doc) == ("sí, con OCR", "CC")
    assert mod.PACIENTE_NO_HALLADO not in _tipos(f)


# --------------------------- versión (5): hoja por hoja y MIRAR A OJO --------
# Lo que mostraron los dos PDF reales que mandó Yesid el 16-12-2026 (ENV-241710). La CRC
# de HUS600029 es el formato del hospital llenado a mano y escaneado: el escáner le dejó
# encima letras invisibles (su OCR) y leyó el número como «10c1SGL/S Zo». En el PDE de
# HUS600053, la hoja 1 (autorización escaneada) dice TI, la hoja 2 (lista de chequeo, en
# letra del PDF) dice CC, y el OCR del robot fue en la hoja 3. Aquí todo es inventado.


def _pdf_del_escaner(ruta: Path, renglones, hojas_despues=()) -> Path:
    """Una hoja escaneada con el OCR del escáner: la imagen tapa toda la hoja y encima van
    letras invisibles (modo de pintura 3). `hojas_despues` agrega hojas después: un texto
    es una hoja con letra visible; None es otra hoja escaneada sin letras."""
    fitz = pytest.importorskip("fitz")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page()
    pix = fitz.Pixmap(fitz.csGRAY, fitz.IRect(0, 0, 60, 80), False)
    pix.clear_with(235)
    page.insert_image(page.rect, pixmap=pix)
    for y, texto in renglones:
        page.insert_text((40, y), texto, fontsize=11, render_mode=3)
    for texto in hojas_despues:
        hoja = doc.new_page()
        if texto is None:
            hoja.insert_image(fitz.Rect(50, 50, 250, 250), pixmap=pix)
        else:
            hoja.insert_text((30, 40), texto, fontsize=7)
    doc.save(str(ruta))
    doc.close()
    return ruta


_CRC_A_MANO = [
    (60, "CERTIFICACIÓN DEL PACIENTE POR SERVICIOS PRESTADOS EN LA ESE HUS"),
    (75, "GFI-FAC-FO-02, Versión 3"),
    (200, "Yo Juan Perez Identificado con T.I C.C"),
    (225, "Otro Cual? No. 10c1SGL/S Zo de Bucaramanga"),
    (250, "con dirección de residencia Calle 1 y teléfono"),
    (320, "DATOS DEL SERVICIO PRESTADO"),
]


def test_las_letras_invisibles_del_escaner_son_ocr(mod, tmp_path):
    """La (4) las tomaba como letra del PDF: un tipo mal leído por el escáner salía en rojo."""
    ruta = _pdf_del_escaner(tmp_path / "EPI.pdf", [(80, "EPICRISIS"), (100, f"Paciente: TI {DOC}")])
    leido = mod.leer_primeras_hojas(ruta, ocr=False)
    assert leido["como"] == [mod.OCR_ESCANER] and leido["ocr"] == 1
    assert DOC in leido["hojas"][0]
    env = _envio(tmp_path)
    _pdf_del_escaner(env / "SOPORTES" / f"EPI_{NIT}_{FAC}.pdf",
                     [(80, "EPICRISIS"), (100, f"Paciente: TI {DOC}")])  # fmt: skip
    f = _revisar(mod, env, tmp_path).facturas[FAC]
    (h,) = [h for h in f.hallazgos if h.tipo == mod.TIPO_DOC_DISTINTO]
    assert h.nivel == mod.AMARILLO and h.pagina == "1"
    assert "dice TI (hoja 1); el RIPS dice CC. Esa hoja es escaneada y se leyó con OCR" in h.detalle
    assert f.veredicto == mod.LISTA


def test_el_tipo_distinto_en_la_letra_es_rojo_aunque_otra_hoja_tenga_ocr(
    mod, tmp_path, monkeypatch
):
    """Como el PDE de HUS600053: la hoja 1 escaneada (el escáner pegó «TI.» al número), la
    2 en letra con otro tipo y la 3 escaneada sin letras. La (4) decía «se leyó con OCR»
    por la hoja 3, y lo dejaba en amarillo. Va en rojo, y dice la hoja. (En el PDE real,
    la hoja 2 era la lista de chequeo del HUS, que desde la (6) no retiene: NE-20, abajo.)"""
    env = _envio(tmp_path)
    ruta = _pdf_del_escaner(
        env / "SOPORTES" / f"EPI_{NIT}_{FAC}.pdf",
        [(80, "AUTORIZACION DE SERVICIOS"), (100, f"Afiliado: 71{DOC} PEREZ JUAN")],
        [f"HISTORIA CLINICA\nTipo Documento:\nTarjetaIdentidad\nNúmero Documento:\n{DOC}", None],
    )
    llamadas = []
    _ocr_falso(monkeypatch, mod, "SELLO DE RECIBIDO", llamadas)
    f = _revisar(mod, env, tmp_path, ocr=True).facturas[FAC]
    (h,) = [h for h in f.hallazgos if h.tipo == mod.TIPO_DOC_DISTINTO]
    assert h.nivel == mod.ROJO and h.pagina == "2"
    assert "dice TI (hoja 2); el RIPS dice CC. Está en la letra del PDF, no en OCR." in h.detalle
    epi = next(s for s in f.soportes if s.tipo == "EPI")
    assert (epi.paciente, epi.hojas_ocr, epi.mirar) == ("sí", 2, 0)
    assert llamadas == [(ruta.name, 200)]  # el robot solo le hizo OCR a la hoja 3
    assert f.veredicto == mod.RETENIDA


def test_la_crc_escrita_a_mano_va_a_mirar_a_ojo_con_su_recorte(mod, tmp_path, monkeypatch):
    openpyxl = pytest.importorskip("openpyxl")
    pil = pytest.importorskip("PIL.Image")
    import io

    env = _envio(tmp_path)
    ruta = _pdf_del_escaner(env / "SOPORTES" / f"CRC_{NIT}_{FAC}.pdf", _CRC_A_MANO)
    _ocr_falso(monkeypatch, mod, "Identificado con T.I C.C Otro Cual? No. lO9S8 de")
    e = _revisar(mod, env, tmp_path, ocr=True)
    f = e.facturas[FAC]
    (h,) = [h for h in f.hallazgos if h.archivo == ruta.name]
    assert (h.nivel, h.tipo, h.pagina) == (mod.AMARILLO, mod.PACIENTE_A_OJO, "1")
    assert f"no se leyó el documento del RIPS (CC {DOC}), y la hoja 1 es escaneada" in h.detalle
    assert "La CRC del hospital se llena a mano" in h.detalle and h.que_hacer
    crc = next(s for s in f.soportes if s.tipo == "CRC")
    assert (crc.paciente, crc.mirar) == ("no", 1)
    assert f.veredicto == mod.LISTA
    png, que = mod.imagen_para_mirar(ruta, 1)
    ancho, alto = pil.open(io.BytesIO(png)).size
    assert que == "el renglón del paciente" and alto * 4 < ancho  # una franja, no la hoja
    wb = openpyxl.load_workbook(mod.escribir_excel(e, tmp_path / "salida"))
    ws = wb["MIRAR A OJO"]
    filas = [[c.value for c in fila] for fila in ws.iter_rows(min_row=2)]
    assert [fila[:4] for fila in filas] == [[FAC, ruta.name, 1, f"CC {DOC}"]]
    assert "Marcaron el tipo" in filas[0][4] and "el renglón del paciente" in filas[0][4]
    assert len(ws._images) == 1 and ws.row_dimensions[2].height > 20


def test_la_hoja_escaneada_sin_rotulos_va_entera_y_sin_ocr_tambien_se_mira(mod, tmp_path):
    """Sin OCR, la hoja que es solo imagen no se pudo leer: igual va a MIRAR A OJO."""
    env = _envio(tmp_path)
    ruta = _pdf_escaneado(env / "SOPORTES" / f"CRC_{NIT}_{FAC}.pdf")
    f = _revisar(mod, env, tmp_path, ocr=False).facturas[FAC]
    (h,) = [h for h in f.hallazgos if h.archivo == ruta.name]
    assert h.tipo == mod.PACIENTE_NO_HALLADO and "La hoja 1 va en MIRAR A OJO." in h.detalle
    assert next(s for s in f.soportes if s.tipo == "CRC").mirar == 1
    _png, que = mod.imagen_para_mirar(ruta, 1)
    assert que == "la hoja entera"


def test_la_hoja_en_letra_sin_el_numero_no_va_a_mirar_a_ojo(mod, tmp_path):
    env = _envio(tmp_path)
    _pdf(env / "SOPORTES" / f"CRC_{NIT}_{FAC}.pdf", [_CRC_SIN_DOCUMENTO])
    f = _revisar(mod, env, tmp_path).facturas[FAC]
    assert _tipos(f, mod.AMARILLO) == [mod.PACIENTE_NO_HALLADO]
    assert next(s for s in f.soportes if s.tipo == "CRC").mirar == 0


# --------------------------- versión (6): la lista de chequeo del HUS (NE-20) --------
# Yesid, 16-12-2026, con la del PDE de HUS600053: «me salio mal pero ese archivo es algo
# interno del hus asi que no deberia afectar la radicacion».

_LISTA_CHEQUEO = (
    "LISTA DE CHEQUEO DE FACTURA\nGFI-FAC-FO-04, Version 3\nGESTIÓN FINANCIERA\n"
    "Tipo Documento:\nTarjetaIdentidad\nNúmero Documento:\n{doc}"
)


def test_la_lista_de_chequeo_del_hus_con_otro_tipo_no_retiene(mod, tmp_path, monkeypatch):
    """El PDE real de HUS600053, en inventado: la autorización escaneada (el escáner pegó
    «TI.» al número), la lista de chequeo en letra con otro tipo y una hoja sin letras."""
    env = _envio(tmp_path)
    _pdf_del_escaner(
        env / "SOPORTES" / f"EPI_{NIT}_{FAC}.pdf",
        [(80, "AUTORIZACION DE SERVICIOS"), (100, f"Afiliado: 71{DOC} PEREZ JUAN")],
        [_LISTA_CHEQUEO.format(doc=DOC), None],
    )
    _ocr_falso(monkeypatch, mod, "SELLO DE RECIBIDO")
    f = _revisar(mod, env, tmp_path, ocr=True).facturas[FAC]
    (h,) = [h for h in f.hallazgos if h.tipo == mod.TIPO_DOC_LISTA_CHEQUEO]
    assert h.nivel == mod.AMARILLO and h.pagina == "2"
    assert mod.TIPO_DOC_DISTINTO not in _tipos(f)
    assert h.detalle.endswith(
        "dice TI (hoja 2); el RIPS dice CC. La hoja 2 es la lista de chequeo del HUS"
        " (GFI-FAC-FO-04): es interna y no frena la radicación (NE-20). Conviene corregirla."
    )
    assert f.veredicto == mod.LISTA


def test_si_otra_hoja_en_letra_tambien_dice_otro_tipo_sigue_en_rojo(mod, tmp_path):
    env = _envio(tmp_path)
    _pdf(
        env / "SOPORTES" / f"EPI_{NIT}_{FAC}.pdf",
        [f"EPICRISIS\nPaciente: TI {DOC}", _LISTA_CHEQUEO.format(doc=DOC)],
    )
    f = _revisar(mod, env, tmp_path).facturas[FAC]
    (h,) = [h for h in f.hallazgos if h.tipo == mod.TIPO_DOC_DISTINTO]
    assert h.nivel == mod.ROJO and h.pagina == "1, 2"
    assert (
        "dice TI (hojas 1, 2); el RIPS dice CC. Está en la letra del PDF, no en OCR." in h.detalle
    )
    assert "La hoja 2 es la lista de chequeo del HUS" in h.detalle
    assert f.veredicto == mod.RETENIDA


# --------------------------- leer varios a la vez (16-12-2026) ---------------
# Lo usa también verificar_glosas_nueva_eps.py: lee de una vez, en varios procesos, lo que
# la revisión de cada factura va a pedir, y lo deja en el caché con la llave del método.


def test_las_llaves_sin_ocr_no_pisan_las_de_ocr(mod, tmp_path):
    """Con OCR, las llaves son las de siempre: lo leído en corridas viejas sirve. Sin OCR
    llevan «-SIN-OCR»: el PDE escaneado leído sin OCR (casi vacío) ya no se toma por leído
    en la corrida con OCR de después."""
    env = _envio(tmp_path)
    pde = env / "SOPORTES" / f"PDE_{NIT}_{FAC}.pdf"
    con = mod.Lector(tmp_path / "salida", ocr=True)
    sin = mod.Lector(tmp_path / "salida", ocr=False)
    llave = con.cache._llave
    lang = mod.ade._lang_ocr() or "sin-ocr"
    assert con.trabajo_pde([pde])[0] == llave(mod.cae._clase("NORMAL"), [pde])
    assert con.trabajo_pde([pde], "FINA")[0] == llave(mod.cae._clase("FINA"), [pde])
    assert con.trabajo_primeras(pde)[0] == llave(mod._clase_primeras(), [pde])
    assert con.trabajo_completo(pde)[0] == llave(f"NEPS-COMPLETO-5@{lang}", [pde])
    assert con.trabajo_con_ocr(pde)[0] == llave(f"NEPS-OCR-3-300-HOJAS@{lang}", [pde])
    for de_con, de_sin in (
        (con.trabajo_pde([pde]), sin.trabajo_pde([pde])),
        (con.trabajo_primeras(pde), sin.trabajo_primeras(pde)),
        (con.trabajo_completo(pde), sin.trabajo_completo(pde)),
    ):
        assert de_sin[1] == de_con[1] + "-SIN-OCR" and de_sin[0] != de_con[0]
    assert sin.trabajo_con_ocr(pde) == con.trabajo_con_ocr(pde)  # esa siempre es con OCR
    sin.pde([pde])
    sin.guardar()
    despues = mod.Lector(tmp_path / "salida", ocr=True)
    assert despues.ya_leido(sin.trabajo_pde([pde])[0])
    assert not despues.ya_leido(despues.trabajo_pde([pde])[0])


def test_precargar_deja_lo_leido_donde_lo_buscan_los_metodos(mod, tmp_path, monkeypatch):
    env = _envio(tmp_path)
    fev = env / "SOPORTES" / f"FEV_{NIT}_{FAC}.pdf"
    pde = env / "SOPORTES" / f"PDE_{NIT}_{FAC}.pdf"
    roto = env / "SOPORTES" / f"EPI_{NIT}_{FAC}.pdf"
    roto.write_bytes(b"%PDF-1.4 roto")
    lector = mod.Lector(tmp_path / "salida", ocr=False)
    trabajos = [lector.trabajo_primeras(fev), lector.trabajo_completo(fev),
                lector.trabajo_pde([pde]), lector.trabajo_primeras(fev),
                lector.trabajo_primeras(roto)]  # fmt: skip
    avisos: list[str] = []
    assert lector.precargar(trabajos, avisos.append, "Prueba") == 4  # el repetido, una vez
    assert avisos[0] == "  Prueba: 4 por leer, 1 a la vez..."
    assert not lector.ya_leido(lector.trabajo_primeras(roto)[0])  # lo que falló no se guarda

    def no_vuelvas(*_a, **_k):
        raise AssertionError("volvió a leer lo que precargar ya dejó en el caché")

    monkeypatch.setattr(mod, "leer_primeras_hojas", no_vuelvas)
    monkeypatch.setattr(mod.ade, "_texto_pdf", no_vuelvas)
    assert FAC in lector.primeras(fev)["texto"]
    assert "VALOR TOTAL ORDEN DE SERVICIO" in lector.completo(fev)
    assert "331960519" in lector.pde([pde])
    assert lector.precargar(trabajos[:3]) == 0  # ya está todo
    assert mod.Lector(tmp_path / "salida", ocr=False).ya_leido(trabajos[0][0])  # en el disco


def test_leer_para_cache_con_una_clase_que_no_conoce(mod, tmp_path):
    trabajo = ("llave", "OTRA-COSA", (str(tmp_path / "a.pdf"),))
    assert mod.leer_para_cache(trabajo) == ("llave", None, ["no sé leer «OTRA-COSA»"])


def test_las_hojas_del_detalle_y_el_tope_de_imagenes(mod, tmp_path):
    """MIRAR A OJO con tope: cientos de imágenes harían el Excel muy pesado. Las que pasan
    del tope dicen qué hoja abrir en el PDF."""
    openpyxl = pytest.importorskip("openpyxl")
    pytest.importorskip("PIL.Image")
    facturas = []
    for n in ("HUS700001", "HUS700002"):
        f = mod.Factura(numero=n)
        ruta = _pdf_escaneado(tmp_path / f"CRC_{NIT}_{n}.pdf")
        f.soportes.append(mod.Soporte(ruta=ruta, tipo="CRC", mirar=1))
        f.datos["documentos"] = [("CC", DOC)]
        facturas.append(f)
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    mod.hojas_de_detalle(wb, facturas, max_imagenes=1)
    assert wb.sheetnames == ["HALLAZGOS", "MIRAR A OJO", "ESTANCIA", "AUTORIZACIONES PDE",
                             "SOLICITUDES ANEXO 3", "SERVICIOS RIPS", "SOPORTES", "AVISOS CUV"]  # fmt: skip
    ws = wb["MIRAR A OJO"]
    assert [ws["A2"].value, ws["A3"].value] == ["HUS700001", "HUS700002"]
    assert len(ws._images) == 1
    assert ws["F3"].value == "(sin imagen: el Excel trae las primeras 1; abra el PDF en la hoja 1)"


# --------------------------- la fecha de nacimiento ---------------------------
# Yesid, 17-12-2026, con la foto de HUS602250: «toca estar muy pendientes porque por ejemplo
# en la foto que le envio mira y dime que esta mal». La autorización (PDE) y la factura (la
# FEV del DGH) traían el mismo número de documento, pero otro tipo y otra fecha de
# nacimiento. Las fechas, las edades y los números de aquí son inventados; la forma de
# escribirlos es la de esos soportes.

NACIO_RIPS = "1990-07-04"


def _fev_dgh(doc=DOC, nacimiento="4/07/1990", tipo="CédulaCiudadanía", total="1.500.000"):
    """La FEV del DGH con capa de texto: cada dato del paciente en su renglón."""
    return (
        f"FACTURA ELECTRONICA DE VENTA {FAC}\nCUFE: abc123\nPaciente {doc}\nPACIENTE DE PRUEBA\n"
        f"Tipo Subsidiado\nTipo Doc\nFecha Nac {nacimiento}\nEdad 36 Años / 5 Meses / 13 Días\n"
        f"Sexo Masculino\n{tipo}\nVALOR TOTAL ORDEN DE SERVICIO\n$ {total},00"
    )


def _pdfs_rc_y_otra_fecha(nacio_pde="15/03/2019", tipo_pde="RC"):
    return {
        "FEV": [_fev_dgh()],
        "HEV": [f"HISTORIA CLINICA\nPaciente: CC {DOC}\nEvolución"],
        "PDE": [_autorizacion("331960519", [("890701", 1, "CONSULTA DE URGENCIAS")],
                              tipo=tipo_pde, nacimiento=nacio_pde)],
    }  # fmt: skip


@pytest.mark.parametrize(
    "texto, fechas",
    [
        ("Edad: 7 Fecha Nacimiento: 15/03/2019 Tipo afiliado: BENEFICIARIO", ["2019-03-15"]),
        ("Edad:28 Fecha Nacimiento: 23/11/1998 Tipo Afiliado: Cotizante", ["1998-11-23"]),  # OCR
        ("Tipo Doc\nFecha Nac 4/07/1990\nEdad 36 Años", ["1990-07-04"]),  # FEV del DGH
        ("Tipo Doc CédulaCiudadania Fecha Nac 4/07/1990 Edad 36 Años", ["1990-07-04"]),  # OCR
        ("F. Nac.: 1990-07-04", ["1990-07-04"]),
        ("FECHA_NACIMIENTO 04-07-1990", ["1990-07-04"]),
        ("Fecha de nacimiento: 4 de julio de 1990", ["1990-07-04"]),
        ("Fecha de Nacimiento:\n04 JUL. 1990", ["1990-07-04"]),
        ("Autorizada el: 25/11/2026 Fecha Nacimiento: 15/03/2019", ["2019-03-15"]),
        ("Nacionalidad: COLOMBIANA 04/07/1990", []),  # sin el rótulo no cuenta
        ("Fec Ingreso 26 nov 2026 06:00 p.m.", []),
        ("Fecha Nacimiento: 31/02/1990", []),  # no es una fecha
        ("Fecha Nacimiento: 15/03/2999", []),  # después de hoy: un error de lectura
        ("Fecha Nacimiento: Edad: 36", []),
    ],
)
def test_la_fecha_de_nacimiento_que_el_pdf_escribe(mod, texto, fechas):
    assert mod.fechas_de_nacimiento(texto) == {date.fromisoformat(d) for d in fechas}


def test_las_fechas_de_nacimiento_del_rips(mod):
    """Del JSON tal cual (fechaNacimiento, AAAA-MM-DD); lo que no es una fecha no cuenta."""
    crudo = {"usuarios": [{"fechaNacimiento": "1990-07-04"}, {"fechaNacimiento": "2019-03-15 00:00"},
                          {"fechaNacimiento": "04/07/1990"}, {"fechaNacimiento": None}, {}, "x"]}  # fmt: skip
    assert mod.nacimientos_del_rips(crudo) == {date(1990, 7, 4), date(2019, 3, 15)}
    assert mod.nacimientos_del_rips(None) == set() == mod.nacimientos_del_rips({"usuarios": None})


def test_la_fecha_de_nacimiento_distinta_va_en_amarillo_y_el_tipo_retiene(mod, tmp_path):
    """Como HUS602250, con datos inventados: el PDE dice RC y 15/03/2019; el RIPS y la FEV
    dicen CC y 04/07/1990, con el mismo número. El tipo, en la letra del PDF, sale en rojo y
    retiene; la fecha, desde la (9), en amarillo y con cuánto difiere (P-338). La FEV queda
    limpia."""
    rips = _rips(procedimientos=[("890701", "331960519", 1500000)], nacimiento=NACIO_RIPS)
    f = _revisar(mod, _envio(tmp_path, rips=rips, pdfs=_pdfs_rc_y_otra_fecha()), tmp_path).facturas[
        FAC
    ]
    nacio = [h for h in f.hallazgos if h.tipo == mod.NACIMIENTO_DISTINTO]
    assert [h.archivo for h in nacio] == [f"PDE_{NIT}_{FAC}.pdf"]
    assert nacio[0].nivel == mod.AMARILLO and nacio[0].pagina == "1" and nacio[0].que_hacer
    assert nacio[0].detalle.endswith(
        "dice que nació el 15-03-2019 (hoja 1); el RIPS dice 04-07-1990. Diferencia con el"
        " RIPS: 29 años. Está en la letra del PDF, no en OCR. Sola, no frena la radicación"
        " (P-338)."
    )
    tipos = [h for h in f.hallazgos if h.tipo == mod.TIPO_DOC_DISTINTO]
    assert [h.archivo[:3] for h in tipos] == ["PDE"] and "dice RC (hoja 1)" in tipos[0].detalle
    assert tipos[0].nivel == mod.ROJO and f.veredicto == mod.RETENIDA
    assert {s.ruta.name[:3]: s.nacimiento for s in f.soportes} == {
        "FEV": "04-07-1990", "HEV": "no la escribe", "PDE": "15-03-2019"}  # fmt: skip


def test_la_misma_fecha_no_es_hallazgo_y_el_excel_la_muestra(mod, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    rips = _rips(procedimientos=[("890701", "331960519", 1500000)], nacimiento=NACIO_RIPS)
    pdfs = _pdfs_rc_y_otra_fecha(nacio_pde="04/07/1990", tipo_pde="CC")
    e = _revisar(mod, _envio(tmp_path, rips=rips, pdfs=pdfs), tmp_path)
    f = e.facturas[FAC]
    assert mod.NACIMIENTO_DISTINTO not in _tipos(f) and f.veredicto == mod.LISTA
    wb = openpyxl.load_workbook(mod.escribir_excel(e, tmp_path / "salida"))
    filas = [[c.value for c in fila] for fila in wb["SOPORTES"].iter_rows()]
    escribe = filas[0].index("Fecha de nacimiento que escribe")
    del_rips = filas[0].index("Fecha de nacimiento en el RIPS")
    assert {fila[1][:3]: fila[escribe] for fila in filas[1:]} == {
        "FEV": "04-07-1990", "HEV": "no la escribe", "PDE": "04-07-1990"}  # fmt: skip
    assert {fila[del_rips] for fila in filas[1:]} == {"04-07-1990"}


def test_la_fecha_leida_con_ocr_o_mezclada_va_en_amarillo(mod, tmp_path, monkeypatch):
    """Como el tipo de documento (P-332): el OCR puede leer mal una cifra, y el PDF que trae
    dos fechas también trae la del RIPS (la otra puede ser la del acudiente). Se mira; no se
    retiene."""
    rips = _rips(procedimientos=[("890701", "331960519", 1500000)], nacimiento=NACIO_RIPS)
    env = _envio(tmp_path, rips=rips)
    _pdf(env / "SOPORTES" / f"EPI_{NIT}_{FAC}.pdf",
         [f"EPICRISIS\nPaciente: CC {DOC}\nFecha de nacimiento: 04/07/1990\n"
          "Acudiente: Fecha de nacimiento: 07/03/1970"])  # fmt: skip
    _pdf_escaneado(env / "SOPORTES" / f"CRC_{NIT}_{FAC}.pdf")
    _ocr_falso(monkeypatch, mod, f"Identificado con: CC No. {DOC}\nFecha Nacimiento: 09/07/1990")
    f = _revisar(mod, env, tmp_path, ocr=True).facturas[FAC]
    nacio = {h.archivo[:3]: h for h in f.hallazgos if h.tipo == mod.NACIMIENTO_DISTINTO}
    assert set(nacio) == {"EPI", "CRC"}
    assert {h.nivel for h in nacio.values()} == {mod.AMARILLO}
    assert (
        "dice que nació el 07-03-1970 (hoja 1) y también el 04-07-1990 (hoja 1); el RIPS dice"
        " 04-07-1990." in nacio["EPI"].detalle
    )
    assert "Esa hoja es escaneada y se leyó con OCR" in nacio["CRC"].detalle
    assert f.veredicto == mod.LISTA


# --------------------------- versión (9): lo que salió de la corrida de las 205 ------
# NUEVA EPS GLOSAS, 17-12-2026. Los números y las fechas de aquí son inventados.


def test_la_fecha_que_difiere_en_un_dia_no_retiene(mod, tmp_path):
    """En la corrida de las 205, casi todas las fechas distintas del PDE diferían del RIPS en
    1 a 4 días, con el mismo año y mes, y la FEV y la historia decían la del RIPS. Con el
    mismo tipo y número de documento, la fecha sola se mira y no retiene (P-338)."""
    rips = _rips(procedimientos=[("890701", "331960519", 1500000)], nacimiento=NACIO_RIPS)
    pdfs = _pdfs_rc_y_otra_fecha(nacio_pde="05/07/1990", tipo_pde="CC")
    f = _revisar(mod, _envio(tmp_path, rips=rips, pdfs=pdfs), tmp_path).facturas[FAC]
    (h,) = [h for h in f.hallazgos if h.tipo == mod.NACIMIENTO_DISTINTO]
    assert h.nivel == mod.AMARILLO and h.archivo == f"PDE_{NIT}_{FAC}.pdf"
    assert "el RIPS dice 04-07-1990. Diferencia con el RIPS: 1 día." in h.detalle
    assert mod.TIPO_DOC_DISTINTO not in _tipos(f) and f.veredicto == mod.LISTA


@pytest.mark.parametrize(
    "fecha, esperado",
    [("1990-07-05", "1 día"), ("1990-07-01", "3 días"), ("1989-09-03", "304 días"),
     ("1991-07-04", "1 año"), ("2010-07-04", "20 años"), ("2019-03-15", "29 años")],
)  # fmt: skip
def test_cuanto_difiere_la_fecha_del_rips(mod, fecha, esperado):
    rips = {date(1990, 7, 4), date(1960, 1, 1)}  # la más cercana es la que cuenta
    assert mod._cuanto_difiere(date.fromisoformat(fecha), rips) == esperado


def test_solo_la_lista_de_chequeo_con_otro_tipo_se_llama_por_su_nombre(mod, tmp_path):
    """15 de los 16 PDE con «otro tipo» de la corrida eran la lista de chequeo del HUS
    (GFI-FAC-FO-04) que va dentro del PDF del PDE; la autorización traía el tipo del RIPS."""
    env = _envio(tmp_path)
    _pdf(env / "SOPORTES" / f"PDE_{NIT}_{FAC}.pdf",
         [_autorizacion("331960519", [("890701", 1, "CONSULTA DE URGENCIAS")]),
          _LISTA_CHEQUEO.format(doc=DOC)])  # fmt: skip
    f = _revisar(mod, env, tmp_path).facturas[FAC]
    (h,) = [h for h in f.hallazgos if h.tipo == mod.TIPO_DOC_LISTA_CHEQUEO]
    assert h.nivel == mod.AMARILLO and h.pagina == "2" and h.que_hacer
    assert (
        "dice TI (hoja 2) y también CC (hoja 1); el RIPS dice CC. La hoja 2 es la lista de"
        " chequeo" in h.detalle
    )
    assert mod.TIPO_DOC_DISTINTO not in _tipos(f) and f.veredicto == mod.LISTA


@pytest.mark.parametrize(
    "otro, pacientes, esperado",
    [
        ("1000222334", ["1000222333"], ("1000222333", 1)),  # una cifra cambiada
        ("100022233", ["1000222333"], ("1000222333", 1)),  # una de menos
        ("711000222333", ["1000222333"], ("1000222333", 2)),  # el escáner pegó «TI.» = «71»
        ("1000221444", ["1000222333"], ("", 0)),  # tres cifras: es otro
        ("99887766", ["1000222333"], ("", 0)),
        ("12346", ["12345"], ("", 0)),  # con menos de 6 cifras cualquiera se parece
        ("1000222334", ["55555555", "1000222333"], ("1000222333", 1)),
    ],
)
def test_el_documento_parecido(mod, otro, pacientes, esperado):
    assert mod._documento_parecido(otro, pacientes) == esperado


def test_el_documento_con_una_cifra_distinta_leido_con_ocr_va_en_amarillo(
    mod, tmp_path, monkeypatch
):
    """Como HUS587009: el PDF escaneado, leído con OCR, dice un número con una cifra
    distinta a la del RIPS, y los demás PDF traen el del paciente. Es un error de lectura,
    no otro paciente (P-339)."""
    env = _envio(tmp_path)
    _pdf_escaneado(env / "SOPORTES" / f"CRC_{NIT}_{FAC}.pdf")
    _ocr_falso(monkeypatch, mod, "COMPROBANTE DE RECIBIDO\nPaciente: CC 1000222334")
    f = _revisar(mod, env, tmp_path, ocr=True).facturas[FAC]
    (h,) = [h for h in f.hallazgos if h.tipo == mod.DOC_PARECIDO]
    assert h.nivel == mod.AMARILLO and h.pagina == "1" and h.que_hacer
    assert h.detalle == (
        f"CRC_{NIT}_{FAC}.pdf: en las primeras hojas el documento es 1000222334 y el del RIPS"
        " es 1000222333: difieren en una cifra. Esa hoja es escaneada y se leyó con OCR: puede"
        " ser un error de lectura. Mírelo."
    )
    assert mod.OTRO_PACIENTE_PDF not in _tipos(f) and f.veredicto == mod.LISTA
    assert {s.ruta.name[:3]: s.paciente for s in f.soportes}["CRC"] == "parecido, con OCR"


def test_el_documento_con_una_cifra_distinta_en_la_letra_sigue_en_rojo(mod, tmp_path):
    """En la letra del PDF no hay error de lectura: puede ser de digitación, o el documento
    de un hermano (los gemelos pueden tener números seguidos). Sigue en rojo, con la nota."""
    env = _envio(tmp_path)
    _pdf(env / "SOPORTES" / f"EPI_{NIT}_{FAC}.pdf", ["EPICRISIS\nPaciente CC 1000222334"])
    f = _revisar(mod, env, tmp_path).facturas[FAC]
    (h,) = [h for h in f.hallazgos if h.tipo == mod.OTRO_PACIENTE_PDF]
    assert h.nivel == mod.ROJO and h.detalle.endswith(
        "Difieren solo en una cifra: puede ser un error de digitación, o el documento de un"
        " hermano. Mírelo."
    )
    assert mod.DOC_PARECIDO not in _tipos(f) and f.veredicto == mod.RETENIDA


def test_sin_la_fecha_en_el_rips_no_se_compara(mod, tmp_path):
    """El RIPS sin fechaNacimiento: no hay con qué comparar, y la hoja SOPORTES igual dice
    la fecha que escribe cada PDF."""
    f = _revisar(mod, _envio(tmp_path, pdfs=_pdfs_rc_y_otra_fecha()), tmp_path).facturas[FAC]
    assert mod.NACIMIENTO_DISTINTO not in _tipos(f)
    assert {s.ruta.name[:3]: s.nacimiento for s in f.soportes}["PDE"] == "15-03-2019"
