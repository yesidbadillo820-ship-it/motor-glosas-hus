"""Pruebas de tools/radicar_nueva_eps.py: el robot que radica en FACTRAMED (NUEVA EPS),
envío por envío, después de la revisión previa (NE-12 a NE-18 de
docs/DECISIONES_DEL_AUDITOR.md).

Todo es inventado: el paciente, las facturas, las autorizaciones y el portal. El portal es
la réplica local replica_portal_nueva_eps.py, armada con los 15 pantallazos de la guía del
16-12-2026. Lo que el portal de verdad hace por dentro no se conoce: eso lo dice el piloto.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import radicar_nueva_eps as robot  # noqa: E402
import verificar_glosas_nueva_eps as vg  # noqa: E402

rp = robot.rp
nep = robot.nep
dcn = robot.dcn

NIT = "900006037"
DOC = "1000222333"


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


def _aut(factura: str) -> str:
    return "3319605" + factura[-2:]


def _rips(factura: str) -> dict:
    return {
        "numDocumentoIdObligado": NIT,
        "numFactura": factura,
        "tipoNota": None,
        "numNota": None,
        "usuarios": [
            {"tipoDocumentoIdentificacion": "CC", "numDocumentoIdentificacion": DOC,
             "servicios": {"procedimientos": [
                 {"codProcedimiento": "890701", "numAutorizacion": _aut(factura),
                  "vrServicio": 1500000, "valorPagoModerador": 0,
                  "fechaInicioAtencion": "2026-11-24 13:44"}]}}
        ],
    }  # fmt: skip


def _cuv(factura: str, ok: bool = True) -> dict:
    return {
        "ResultState": ok,
        "ProcesoId": 1,
        "NumFactura": factura,
        "CodigoUnicoValidacion": "c0ffee" if ok else None,
        "FechaRadicacion": "2026-12-07T18:54:37+00:00",
        "RutaArchivos": None,
        "ResultadosValidacion": [],
    }


def _fev(factura: str) -> str:
    return (
        f"FACTURA ELECTRONICA DE VENTA {factura}\nCUFE: abc123\nPaciente CC {DOC}\n"
        "VALOR SUBTOTAL DE SERVICIOS PRESTADOS $ 1.500.000,00\n"
        "VALOR TOTAL ORDEN DE SERVICIO\n$ 1.500.000,00"
    )


def _autorizacion(factura: str) -> str:
    return (
        f"Autorizada el:\n25/11/2026\nN° Autorización: (POS) 5251-{_aut(factura)}\nCódigo Eps:\n"
        f"Afiliado:\nCC {DOC}\nUbicación del paciente:\nURGENCIAS\nCódigo\nCantidad\n"
        "Descripción Servicio\n890701\n1\nCONSULTA DE URGENCIAS\nEstancia de  día(s) desde el  por   []\n"
        "Afiliado No Cancela Ningun Valor por concepto de Pago Moderador o Copago\n"
        "Autorizador: FULANO DE TAL\nAutorización Servicios"
    )


def _factura(env: Path, factura: str, *, cuv_ok: bool = True, fev_mayuscula: bool = False) -> None:
    """Una factura como las de Z:: el RIPS en .txt (NE-18), el CUV del Ministerio y tres PDF."""
    (env / "RIPS").mkdir(parents=True, exist_ok=True)
    (env / "SOPORTES").mkdir(parents=True, exist_ok=True)
    (env / "RIPS" / f"Rips_{factura}.txt").write_text(json.dumps(_rips(factura)), encoding="utf-8")
    (env / "RIPS" / f"ResultadosDoker_{factura}_071226135437271.json").write_text(
        json.dumps(_cuv(factura, cuv_ok)), encoding="utf-8"
    )
    _pdf(
        env / "SOPORTES" / f"FEV_{NIT}_{factura}.{'PDF' if fev_mayuscula else 'pdf'}",
        [_fev(factura)],
    )
    _pdf(env / "SOPORTES" / f"HEV_{NIT}_{factura}.pdf", [f"HISTORIA CLINICA\nPaciente: CC {DOC}"])
    _pdf(env / "SOPORTES" / f"PDE_{NIT}_{factura}.pdf", [_autorizacion(factura)])


def _envio(base: Path, nombre: str, listas: list[str], retenidas: tuple[str, ...] = ()) -> Path:
    env = base / "Z" / "GESTORA" / nombre
    for i, f in enumerate(listas):
        _factura(env, f, fev_mayuscula=(i == 0))
    for f in retenidas:
        _factura(env, f, cuv_ok=False)  # el CUV rechazado la deja en rojo
    return env


def _huellas(carpeta: Path) -> dict[str, str]:
    return {
        str(p.relative_to(carpeta)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(carpeta.rglob("*"))
        if p.is_file()
    }


def _revisado(env: Path, tmp_path: Path) -> rp.Envio:
    lector = rp.Lector(tmp_path / "cache", ocr=False)
    return rp.revisar_envio(env, lector, avisar=lambda *_a: None)


# --------------------------- el mantenimiento del portal ---------------------


@pytest.mark.parametrize(
    "hora, fin",
    [
        ("10:00", None),
        ("11:49", None),
        ("11:50", "12:30"),  # 10 minutos antes ya no empieza un envío
        ("12:10", "12:30"),
        ("12:30", None),
        ("16:52", "17:30"),
        ("17:29", "17:30"),
        ("17:31", None),
    ],
)
def test_fin_del_mantenimiento(hora, fin):
    momento = datetime.strptime(f"2026-12-16 {hora}", "%Y-%m-%d %H:%M")
    hallado = robot.fin_de_mantenimiento(momento)
    assert (hallado and f"{hallado:%H:%M}") == fin


def test_espera_el_mantenimiento_avisando_y_sigue_solo():
    reloj = {"ahora": datetime(2026, 12, 16, 12, 20)}
    dormidas: list[float] = []

    def dormir(s: float) -> None:
        dormidas.append(s)
        reloj["ahora"] += timedelta(seconds=s)

    assert robot.esperar_mantenimiento(None, reloj=lambda: reloj["ahora"], dormir=dormir)
    assert reloj["ahora"] >= datetime(2026, 12, 16, 12, 31)
    assert max(dormidas) <= 60  # avisa cada minuto
    # Fuera de la ventana no espera nada.
    dormidas.clear()
    assert not robot.esperar_mantenimiento(
        None, reloj=lambda: datetime(2026, 12, 16, 9, 0), dormir=dormir
    )
    assert dormidas == []


# --------------------------- la copia de lo que se sube ----------------------


def test_la_copia_lleva_el_rips_en_json_el_cuv_elegido_y_los_pdf_en_minuscula(tmp_path):
    env = _envio(tmp_path, "ENV-240001-OK", ["HUS700001", "HUS700002"], ("HUS700003",))
    antes = _huellas(env)
    revisado = _revisado(env, tmp_path)
    assert [f.numero for f in revisado.listas] == ["HUS700001", "HUS700002"]
    paquete = robot.preparar_paquete(revisado, revisado.listas, tmp_path / "para_subir")
    assert paquete.facturas == ["HUS700001", "HUS700002"] and paquete.fuera == {}
    assert sorted(p.name for p in paquete.rips) == ["Rips_HUS700001.json", "Rips_HUS700002.json"]
    assert all(p.name.startswith("ResultadosDoker_") for p in paquete.cuv)
    nombres = sorted(p.name for p in paquete.soportes)
    assert nombres[0] == f"FEV_{NIT}_HUS700001.pdf"  # el .PDF de Z: sube como .pdf
    assert len(nombres) == 6 and all(n.endswith(".pdf") for n in nombres)
    assert {p.parent for p in paquete.soportes} == {paquete.carpeta_soportes}  # una carpeta
    assert "HUS700003" not in " ".join(nombres)  # la retenida no va
    # En el JSON copiado está el mismo RIPS del .txt, sin cambiar nada.
    copia = json.loads((tmp_path / "para_subir" / "RIPS" / "Rips_HUS700001.json").read_text())
    assert copia == _rips("HUS700001")
    assert _huellas(env) == antes  # en Z: no cambió nada


def test_dos_pdf_que_quedan_con_el_mismo_nombre_dejan_la_factura_por_fuera(tmp_path):
    env = _envio(tmp_path, "ENV-240001-OK", ["HUS700001"])
    _pdf(env / "SOPORTES" / f"HEV_{NIT}_HUS700001.PDF", ["HISTORIA CLINICA OTRA"])
    revisado = _revisado(env, tmp_path)
    f = revisado.facturas["HUS700001"]
    paquete = robot.preparar_paquete(revisado, [f], tmp_path / "para_subir")
    assert paquete.facturas == []
    assert "mismo nombre" in paquete.fuera["HUS700001"]


def test_la_copia_de_otra_corrida_se_borra_pero_no_lo_de_z(tmp_path):
    env = _envio(tmp_path, "ENV-240001-OK", ["HUS700001"])
    revisado = _revisado(env, tmp_path)
    destino = tmp_path / "para_subir"
    (destino / "RIPS").mkdir(parents=True)
    (destino / "RIPS" / "Rips_VIEJO.json").write_text("{}")
    robot.preparar_paquete(revisado, revisado.listas, destino)
    assert not (destino / "RIPS" / "Rips_VIEJO.json").exists()
    assert (env / "RIPS" / "Rips_HUS700001.txt").exists()


# --------------------------- la memoria del robot ----------------------------


def test_la_memoria_va_y_vuelve_y_sabe_del_piloto(tmp_path):
    ruta = tmp_path / robot.ARCHIVO_ESTADO
    e = robot.Estado(ruta)
    assert not e.piloto_hoy() and e.abiertos() == []
    e.anotar_paso("748890", robot.ABIERTO, envio="ENV-1", facturas=["HUS1"], piloto=True)
    assert [n for n, _ in robot.Estado(ruta).abiertos()] == ["748890"]
    assert not robot.Estado(ruta).piloto_hoy()  # abierto no es piloto hecho
    e.anotar_paso("748890", robot.CERRADO)
    otra = robot.Estado(ruta)
    assert otra.piloto_hoy() and otra.piloto["lote"] == "748890"
    assert otra.facturas_en_lotes() == {"HUS1"}
    assert otra.lote_de("HUS1")[0] == "748890" and otra.lote_de("HUS2") is None
    assert len(otra.lotes["748890"]["historia"]) == 2
    assert not list(tmp_path.glob("*.parcial"))  # se escribe entero, sin restos


def test_una_memoria_danada_para_y_no_se_borra(tmp_path):
    ruta = tmp_path / robot.ARCHIVO_ESTADO
    ruta.write_text("{ no es json", encoding="utf-8")
    with pytest.raises(robot.Parar, match="No la borre"):
        robot.Estado(ruta)
    assert ruta.read_text(encoding="utf-8") == "{ no es json"


def _args(**kw):
    return robot.construir_parser().parse_args(["--modo", "masivo", *kw.pop("extra", [])])


def test_un_guardar_sin_lote_leido_lo_resuelve_el_auditor(tmp_path):
    e = robot.Estado(tmp_path / robot.ARCHIVO_ESTADO)
    curso = {"envio": "ENV-1", "carpeta": "x", "facturas": ["HUS1"], "piloto": False, "hora": "h"}
    e.en_curso = dict(curso)
    with pytest.raises(robot.Parar, match="--lote"):
        robot.resolver_en_curso(e, _args())
    robot.resolver_en_curso(e, _args(extra=["--lote", "748.899"]))
    assert e.en_curso == {} and e.lotes["748899"]["paso"] == robot.ABIERTO
    assert e.lotes["748899"]["adoptado"] and e.lotes["748899"]["facturas"] == ["HUS1"]
    e.en_curso = dict(curso)
    robot.resolver_en_curso(e, _args(extra=["--olvidar"]))
    assert e.en_curso == {} and robot.Estado(e.ruta).en_curso == {}


def test_un_lote_sin_numero_no_se_anota(tmp_path, caplog):
    """Opción 5 del lanzador: lo que no trae dígitos no es un lote, y no se anota uno vacío
    (quedaría abierto para siempre en la memoria)."""
    e = robot.Estado(tmp_path / robot.ARCHIVO_ESTADO)
    e.en_curso = {"envio": "ENV-1", "carpeta": "x", "facturas": ["HUS1"], "hora": "h"}
    with pytest.raises(robot.Parar, match="no es un número de lote"):
        robot.resolver_en_curso(e, _args(extra=["--lote", "si quedo"]))
    assert e.lotes == {} and e.en_curso["facturas"] == ["HUS1"]
    # Sin nada pendiente, --lote y --olvidar no hacen nada, y el robot lo dice.
    e.en_curso = {}
    with caplog.at_level("INFO", logger=robot.logger.name):
        robot.resolver_en_curso(e, _args(extra=["--lote", "748899"]))
    assert e.lotes == {} and "no hacen falta" in caplog.text


def test_sin_nada_que_subir_no_pide_entrar_al_portal(tmp_path):
    """Entrar es a mano (NE-05): si no hay nada que hacer, el robot no lo pide."""
    env = _envio(tmp_path, "ENV-240001-OK", ["HUS700001"], ("HUS700003",))
    revisado = [_revisado(env, tmp_path)]
    estado = robot.Estado(tmp_path / robot.ARCHIVO_ESTADO)
    parser = robot.construir_parser()
    piloto, masivo = parser.parse_args(["--modo", "piloto"]), _args()
    assert robot.nada_que_hacer(piloto, estado, revisado) == ""
    assert robot.nada_que_hacer(masivo, estado, revisado) == ""
    estado.anotar_paso("748890", robot.ABIERTO, envio="ENV-240001", facturas=["HUS700001"],
                       piloto=True)  # fmt: skip
    assert robot.nada_que_hacer(masivo, estado, revisado) == ""  # hay un lote por terminar
    estado.anotar_paso("748890", robot.CERRADO)
    assert "ya quedó cerrado" in robot.nada_que_hacer(piloto, estado, revisado)
    assert "no abro el portal" in robot.nada_que_hacer(masivo, estado, revisado)
    assert robot.nada_que_hacer(parser.parse_args(["--modo", "reconocer"]), estado, []) == ""
    otra = robot.Estado(tmp_path / "otra" / robot.ARCHIVO_ESTADO)
    con_retenida = parser.parse_args(["--modo", "piloto", "--factura", "HUS700003"])
    with pytest.raises(robot.Parar, match="RETENIDA"):
        robot.nada_que_hacer(con_retenida, otra, revisado)


# --------------------------- lo que dice el portal ---------------------------


@pytest.mark.parametrize(
    "texto, clase",
    [
        ("Rips_HUS1.json ResultadosDoker_HUS1_1.json Validado OK Código prestador", "OK"),
        ("Rips_HUS1.json Error: la factura ya se encuentra radicada en otro lote", "ERROR"),
        ("Rips_HUS1.json El número de contrato no coincide", "ERROR"),
        ("Rips_HUS1.json Validando…", "DUDA"),
        ("HUS1 Si 4 ✓ Válido", "OK"),
        ("HUS1 No 2 ✗ No válido", "ERROR"),
    ],
)
def test_lo_que_dice_cada_renglon(texto, clase):
    assert robot.clasificar_fila(texto) == clase


def test_el_numero_de_la_factura_en_el_renglon():
    assert robot.factura_de_fila(["Rips_HUS700001.json", "x"], ["HUS70000", "HUS700001"]) == (
        "HUS700001"
    )
    assert robot.factura_de_fila(["sin factura"], ["HUS1"]) == ""


def test_el_cierre_solo_si_todas_son_validas_y_son_las_que_se_subieron():
    bien = robot.Revision(
        validas=2, facturas={"HUS1": "HUS1 Si 3 ✓ Válido", "HUS2": "HUS2 Si 3 ✓ Válido"}
    )
    assert robot.problemas_del_cierre(bien, ["HUS1", "HUS2"]) == []
    mala = robot.Revision(
        validas=1, facturas={"HUS1": "HUS1 Si 3 ✓ Válido", "HUS2": "HUS2 No 0 ✗ No válido"}
    )
    problemas = robot.problemas_del_cierre(mala, ["HUS1", "HUS2"])
    assert any("HUS2" in p for p in problemas) and any("dice 1" in p for p in problemas)
    sobra = robot.Revision(validas=2, facturas={"HUS1": "HUS1 ✓ Válido", "HUS9": "HUS9 ✓ Válido"})
    assert any("no subió: HUS9" in p for p in robot.problemas_del_cierre(sobra, ["HUS1"]))
    sin_cifra = robot.Revision(validas=None, facturas={"HUS1": "HUS1 ✓ Válido"})
    assert robot.problemas_del_cierre(sin_cifra, ["HUS1"]) == [
        "no se lee «Facturas válidas a radicar»"
    ]


def test_preguntar_sin_teclado_es_no(monkeypatch):
    def sin_teclado(_texto=""):
        raise EOFError

    monkeypatch.setattr("builtins.input", sin_teclado)
    assert robot.preguntar("¿Sigo?", _args()) is False
    assert robot.preguntar("¿Sigo?", _args(extra=["--si"])) is True


# --------------------------- sin portal --------------------------------------


@pytest.fixture
def sin_portal(monkeypatch):
    def no_debia(*_a, **_k):
        raise AssertionError("este modo no abre el portal")

    monkeypatch.setattr(nep, "abrir_navegador", no_debia)


def _excel(salida: Path) -> dict[str, list]:
    openpyxl = pytest.importorskip("openpyxl")
    (ruta,) = salida.glob("RADICACION_NUEVA_EPS_*.xlsx")
    wb = openpyxl.load_workbook(ruta)
    filas = [[c.value for c in fila] for fila in wb["FACTURAS"].iter_rows(min_row=2)]
    return {f[1]: f for f in filas}


def _registro(salida: Path) -> str:
    return "\n".join(
        p.read_text(encoding="utf-8") for p in sorted((salida / "_robot").glob("registro_*.log"))
    )


def test_revisar_deja_los_excel_y_no_abre_el_portal(tmp_path, sin_portal):
    env = _envio(tmp_path, "ENV-240001-OK", ["HUS700001"], ("HUS700003",))
    salida = tmp_path / "salida"
    rc = robot.main(
        ["--modo", "revisar", "--carpeta", str(env.parent), "--salida", str(salida), "--sin-ocr"]
    )
    assert rc == 0
    assert list(salida.glob("REVISION_PREVIA_NUEVA_EPS_ENV-240001_*.xlsx"))
    filas = _excel(salida)
    assert filas["HUS700001"][6] == "LISTA, SIN RADICAR"
    assert filas["HUS700003"][6] == "RETENIDA" and "CUV" in filas["HUS700003"][8]


def test_revisar_con_los_excel_abiertos_no_se_cae(tmp_path, sin_portal, monkeypatch, caplog):
    """16-12-2026: Yesid miraba el Excel de la primera corrida. Si sigue abierto en
    la segunda, la corrida termina igual y deja los Excel al lado, con la hora."""
    env = _envio(tmp_path, "ENV-240001-OK", ["HUS700001"])
    salida = tmp_path / "salida"
    orden = ["--modo", "revisar", "--carpeta", str(env.parent), "--salida", str(salida)]
    orden.append("--sin-ocr")
    assert robot.main(orden) == 0
    abiertos = {p.name: p.read_bytes() for p in salida.glob("*.xlsx")}
    assert len(abiertos) == 2
    real = Path.replace

    def abierto(self, destino):
        if Path(destino).name in abiertos:
            raise PermissionError(13, "El archivo está abierto en Excel")
        return real(self, destino)

    monkeypatch.setattr(Path, "replace", abierto)
    with caplog.at_level("WARNING"):
        assert robot.main(orden) == 0
    quedan = {p.name: p.read_bytes() for p in salida.glob("*.xlsx") if p.name in abiertos}
    assert quedan == abiertos
    assert len(list(salida.glob("*.xlsx"))) == 4
    assert caplog.text.count("está abierto en Excel") == 2


def test_el_masivo_sin_piloto_de_hoy_no_arranca(tmp_path, sin_portal):
    env = _envio(tmp_path, "ENV-240001-OK", ["HUS700001"])
    salida = tmp_path / "salida"
    rc = robot.main(["--modo", "masivo", "--carpeta", str(env), "--salida", str(salida)])
    assert rc == 1
    assert "Primero el piloto" in _registro(salida)


def test_el_robot_no_escribe_lee_ni_guarda_claves():
    fuente = (RAIZ / "tools" / "radicar_nueva_eps.py").read_text(encoding="utf-8")
    assert "getpass" not in fuente and "os.environ" not in fuente
    assert ".fill(" not in fuente and ".type(" not in fuente  # no escribe en el portal
    assert "JS_USUARIO_ESCRITO" not in fuente  # no lee lo que se escribe al entrar


# --------------------------- contra la réplica del portal --------------------


@pytest.fixture
def replica():
    pytest.importorskip("playwright.sync_api")
    from . import replica_portal_nueva_eps as rep

    servidores = []

    def arrancar(**opciones):
        srv, url = rep.arrancar(**opciones)
        servidores.append(srv)
        return url, rep

    yield arrancar
    for srv in servidores:
        srv.shutdown()
        srv.server_close()


def _abrir_sin_ventana(p, args):
    """Reemplaza abrir_navegador: el Chromium de verdad, sin ventana. Si el que trae
    playwright no está, el de PLAYWRIGHT_BROWSERS_PATH/chromium (como navegador_real de
    conftest.py: el contenedor de Claude Code lo trae así)."""
    rutas: list[str | None] = [None]
    base = os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "")
    if base and os.path.exists(os.path.join(base, "chromium")):
        rutas.append(os.path.join(base, "chromium"))
    errores: list[str] = []
    for ruta in rutas:
        try:
            navegador = p.chromium.launch(executable_path=ruta) if ruta else p.chromium.launch()
            break
        except Exception as e:  # noqa: BLE001
            errores.append((str(e).splitlines() or [""])[0])
    else:
        pytest.skip("sin Chromium para playwright: " + " | ".join(errores))
    contexto = navegador.new_context(accept_downloads=True)
    return navegador, contexto, contexto.new_page(), False


@pytest.fixture
def correr(monkeypatch, tmp_path):
    for nombre, valor in (
        ("ESPERA_A_MANO_S", 20.0),
        ("ESPERA_PANTALLA_S", 10.0),
        ("ESPERA_VALIDACION_S", 25.0),
        ("ESPERA_VISOR_S", 15.0),
        ("ESPERA_GUARDAR_S", 15.0),
        ("ESPERA_SIN_AVANCE_S", 20.0),
        ("ESPERA_CIERRE_S", 15.0),
        ("PAUSA_S", 0.1),
        ("SIN_CAMBIO_S", 5.0),
    ):
        monkeypatch.setattr(robot, nombre, valor)
    for nombre, valor in (
        ("ESPERA_PANTALLA_S", 10.0),
        ("ESPERA_DESCARGA_S", 15.0),
        ("ESPERA_SIN_PEDIDO_S", 3.0),
        ("ESPERA_PESTANA_S", 10.0),
    ):
        monkeypatch.setattr(dcn, nombre, valor)
    monkeypatch.setattr(nep, "PAUSA_S", 0.1)
    monkeypatch.setattr(nep, "ESPERA_AVISO_S", 3.0)
    monkeypatch.setattr(nep, "abrir_navegador", _abrir_sin_ventana)
    monkeypatch.setattr(nep, "_AVISO", {"revisado": False})
    # La prueba no espera el mantenimiento del portal de verdad (12:00 y 5:00 p. m.).
    monkeypatch.setattr(robot, "fin_de_mantenimiento", lambda _momento: None)
    for modulo in (robot, nep, dcn):  # main() los cambia con --portal; aquí se devuelven
        monkeypatch.setattr(modulo, "PORTAL_BASE", modulo.PORTAL_BASE)
    salida = tmp_path / "salida"

    def correr_contra(url: str, carpeta: Path, *argumentos: str) -> int:
        return robot.main(
            [*argumentos, "--carpeta", str(carpeta), "--salida", str(salida), "--portal", url,
             "--sin-ventana", "--si", "--sin-ocr"]
        )  # fmt: skip

    correr_contra.salida = salida  # type: ignore[attr-defined]
    return correr_contra


def _piloto_hecho(salida: Path) -> None:
    """Para probar el masivo sin repetir el piloto: un piloto cerrado hoy, de otro envío."""
    e = robot.Estado(salida / robot.ARCHIVO_ESTADO)
    e.piloto = {"fecha": robot.hoy_texto(), "lote": "1", "envio": "ENV-1", "facturas": ["X"],
                "paso": robot.CERRADO}  # fmt: skip
    e.guardar()


def _estado(salida: Path) -> robot.Estado:
    return robot.Estado(salida / robot.ARCHIVO_ESTADO)


def test_piloto_y_masivo_radican_por_envio_y_la_retenida_no_sube(tmp_path, replica, correr):
    url, rep = replica()
    env = _envio(tmp_path, "ENV-240001-OK", ["HUS700001", "HUS700002"], ("HUS700003",))
    antes = _huellas(env)
    salida = correr.salida

    # 1) El piloto: una sola factura (G-31), en su lote, cerrado y con su certificado.
    assert correr(url, env, "--modo", "piloto") == 0, _registro(salida)
    assert list(rep.ESTADO["lotes"]) == ["748890"]
    lote = rep.ESTADO["lotes"]["748890"]
    assert lote["facturas"] == ["HUS700001"] and lote["cerrado"]
    assert sorted(s["nombre"] for s in lote["soportes"]) == [
        f"FEV_{NIT}_HUS700001.pdf", f"HEV_{NIT}_HUS700001.pdf", f"PDE_{NIT}_HUS700001.pdf"
    ]  # fmt: skip
    assert rep.ESTADO["validaciones"][0]["rips"] == ["Rips_HUS700001.json"]  # el .txt va en .json
    (certificado,) = (salida / "CERTIFICADOS" / "748890").glob("*.pdf")
    assert certificado.read_bytes().startswith(b"%PDF-")
    estado = _estado(salida)
    assert estado.piloto_hoy() and estado.lotes["748890"]["paso"] == robot.CERRADO
    assert estado.lotes["748890"]["certificado"].endswith(".pdf")
    assert list((salida / "_robot" / "pantallas").rglob("*.png"))  # el piloto guarda pantallas
    filas = _excel(salida)
    assert filas["HUS700001"][6:8] == ["RADICADA", "748890"]
    assert filas["HUS700002"][6] == "LISTA, SIN RADICAR"
    assert filas["HUS700003"][6] == "RETENIDA"

    # 2) El piloto de hoy ya está: otro piloto no sube nada.
    assert correr(url, env, "--modo", "piloto") == 0
    assert list(rep.ESTADO["lotes"]) == ["748890"]

    # 3) El masivo: lo que falta del envío, en otro lote. La retenida nunca sube (NE-16).
    assert correr(url, env, "--modo", "masivo") == 0, _registro(salida)
    assert rep.ESTADO["lotes"]["748891"]["facturas"] == ["HUS700002"]
    assert rep.ESTADO["lotes"]["748891"]["cerrado"]
    subidos = " ".join(n for v in rep.ESTADO["validaciones"] for n in v["rips"] + v["cuv"])
    assert "HUS700003" not in subidos
    assert _excel(salida)["HUS700002"][6:8] == ["RADICADA", "748891"]

    # 4) Otra vez el masivo: no hay nada que subir y nada se sube dos veces.
    validaciones = len(rep.ESTADO["validaciones"])
    assert correr(url, env, "--modo", "masivo") == 0
    assert len(rep.ESTADO["validaciones"]) == validaciones and len(rep.ESTADO["lotes"]) == 2
    assert _huellas(env) == antes  # en Z: no cambió nada
    assert sorted(rep.ESTADO["descargas"]) == ["748890", "748891"]


def test_la_factura_que_el_portal_marca_sale_del_envio_y_las_demas_se_radican(
    tmp_path, replica, correr
):
    # De a un renglón por página: el robot tiene que leer la tabla con «Siguiente».
    url, rep = replica(rechazar=["HUS700002"], por_pagina=1)
    env = _envio(tmp_path, "ENV-240002-OK", ["HUS700001", "HUS700002"])
    _piloto_hecho(correr.salida)
    assert correr(url, env, "--modo", "masivo") == 0, _registro(correr.salida)
    assert [len(v["rips"]) for v in rep.ESTADO["validaciones"]] == [2, 1]  # sin ella, de nuevo
    assert rep.ESTADO["lotes"]["748890"]["facturas"] == ["HUS700001"]
    assert rep.ESTADO["lotes"]["748890"]["cerrado"]
    estado = _estado(correr.salida)
    assert "ya se encuentra radicada" in estado.rechazos["HUS700002"]["motivo"]
    filas = _excel(correr.salida)
    assert filas["HUS700002"][6] == "NO SUBIÓ" and "radicada" in filas["HUS700002"][8]


def test_el_lote_que_no_cuadra_queda_abierto_y_la_siguiente_corrida_lo_cierra(
    tmp_path, replica, correr
):
    url, rep = replica(invalidas=["HUS700001"])
    env = _envio(tmp_path, "ENV-240003-OK", ["HUS700001"])
    _piloto_hecho(correr.salida)
    assert correr(url, env, "--modo", "masivo") == 1
    lote = rep.ESTADO["lotes"]["748890"]
    assert not lote["cerrado"] and lote["cargas"] == 1  # no cierra un lote que no cuadra
    assert _estado(correr.salida).lotes["748890"]["paso"] == robot.CARGADO
    registro = _registro(correr.salida)
    assert "queda ABIERTO" in registro and "No válido" in registro
    assert _excel(correr.salida)["HUS700001"][6] == "EN LOTE ABIERTO"

    rep.CONFIG["invalidas"] = set()  # se arregló en el portal
    assert correr(url, env, "--modo", "masivo") == 0, _registro(correr.salida)
    assert lote["cerrado"] and lote["cargas"] == 1  # el mismo lote, sin volver a cargar
    assert list(rep.ESTADO["lotes"]) == ["748890"]
    assert _estado(correr.salida).lotes["748890"]["paso"] == robot.CERRADO


def test_una_pregunta_que_no_conoce_para_y_la_siguiente_corrida_pide_decidir(
    tmp_path, replica, correr
):
    url, rep = replica(pregunta_al_guardar=True)
    env = _envio(tmp_path, "ENV-240004-OK", ["HUS700001"])
    _piloto_hecho(correr.salida)
    assert correr(url, env, "--modo", "masivo") == 1
    assert rep.ESTADO["lotes"] == {}  # no contestó la pregunta
    assert "no la conozco" in _registro(correr.salida)
    assert _estado(correr.salida).en_curso["facturas"] == ["HUS700001"]
    # Sin decir si quedó lote, no sigue a ciegas.
    assert correr(url, env, "--modo", "masivo") == 1
    assert "--olvidar" in _registro(correr.salida)
    rep.CONFIG["pregunta_al_guardar"] = False
    assert correr(url, env, "--modo", "masivo", "--olvidar") == 0, _registro(correr.salida)
    assert rep.ESTADO["lotes"]["748890"]["cerrado"]


def test_reconocer_guarda_las_pantallas_sin_subir_nada(tmp_path, replica, correr):
    url, rep = replica()
    salida = correr.salida
    rc = robot.main(
        ["--modo", "reconocer", "--salida", str(salida), "--portal", url, "--sin-ventana"]
    )
    assert rc == 0, _registro(salida)
    assert rep.ESTADO["validaciones"] == [] and rep.ESTADO["lotes"] == {}
    pantallas = {p.name for p in (salida / "_robot" / "pantallas").rglob("*.png")}
    assert any("radicar_json_paso_2" in n for n in pantallas)
    assert any("mis_radicaciones" in n for n in pantallas)


# ------------------------ el lanzador y la guía ------------------------------

LANZADOR = RAIZ / "tools" / "RADICAR_NUEVA_EPS.cmd"
GUIA = RAIZ / "tools" / "LEEME_radicar_nueva_eps.txt"
VERIFICAR = "verificar_glosas_nueva_eps"  # la opción 6 del lanzador


def _modulos_que_necesita(nombre: str = "radicar_nueva_eps") -> set[str]:
    """Los .py de tools/ que el robot importa, directa o indirectamente: los que tienen
    que viajar en el ZIP, al lado del lanzador."""
    vistos: set[str] = set()
    pendientes = [nombre]
    while pendientes:
        modulo = pendientes.pop()
        if modulo in vistos:
            continue
        vistos.add(modulo)
        arbol = ast.parse((RAIZ / "tools" / f"{modulo}.py").read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            nombres = []
            if isinstance(nodo, ast.Import):
                nombres = [a.name for a in nodo.names]
            elif isinstance(nodo, ast.ImportFrom) and nodo.module and not nodo.level:
                nombres = [nodo.module]
            for n in nombres:
                raiz = n.split(".")[0]
                if (RAIZ / "tools" / f"{raiz}.py").exists():
                    pendientes.append(raiz)
    return vistos


# El catálogo CUPS viaja en el ZIP al lado de los .py (en el PC de NUEVA EPS no hay
# app/data). Sin él, HUS601528 salió en rojo el 16-12-2026 sin serlo.
CATALOGOS = [archivo for archivo, _raiz, _campo in rp.cae._CATALOGOS]


def _carpeta_del_zip(destino: Path, con_catalogo: bool = True) -> Path:
    """La carpeta del robot como queda al descomprimir el ZIP: sin app/ ni tools/."""
    destino.mkdir(parents=True)
    for modulo in _modulos_que_necesita():
        shutil.copy2(RAIZ / "tools" / f"{modulo}.py", destino)
    if con_catalogo:
        for archivo in CATALOGOS:
            shutil.copy2(RAIZ / "app" / "data" / archivo, destino)
    return destino


@pytest.mark.parametrize("con_catalogo", [True, False])
def test_en_la_carpeta_del_zip_el_robot_halla_el_catalogo(tmp_path, con_catalogo):
    carpeta = _carpeta_del_zip(tmp_path / "robot", con_catalogo)
    codigo = (
        "import json, sys; sys.path.insert(0, sys.argv[1]); "
        "import cruzar_autorizaciones_eps as c; "
        "print(json.dumps([c.__file__, c.catalogos_que_faltan(), len(c._catalogo())]))"
    )
    entorno = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    hecho = subprocess.run(
        [sys.executable, "-c", codigo, str(carpeta)],
        capture_output=True, text=True, timeout=300, cwd=tmp_path, env=entorno,
    )  # fmt: skip
    assert hecho.returncode == 0, hecho.stderr
    archivo, faltan, codigos = json.loads(hecho.stdout.strip().splitlines()[-1])
    assert Path(archivo).parent == carpeta
    if con_catalogo:
        assert faltan == [] and codigos > 10000
    else:
        assert faltan == CATALOGOS and codigos == 0


def test_revisar_avisa_si_falta_el_catalogo(tmp_path, sin_portal, monkeypatch, caplog):
    monkeypatch.setattr(rp.cae, "catalogos_que_faltan", lambda: list(CATALOGOS))
    env = _envio(tmp_path / "Z", "ENV-240001-OK", ["HUS700001"])
    with caplog.at_level("WARNING"):
        robot.revisar(env, tmp_path / "salida", set(), False)
    assert "falta el catálogo CUPS" in caplog.text and CATALOGOS[0] in caplog.text


def test_el_lanzador_va_en_crlf_sin_administrador_y_con_todos_los_archivos():
    crudo = LANZADOR.read_bytes()
    assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b"")
    texto = crudo.decode("utf-8")
    assert "sin administrador" in texto.lower()
    necesarios = _modulos_que_necesita()
    assert len(necesarios) == 9, sorted(necesarios)
    # La opción 6 (verificar las glosas del Excel) viaja en el mismo ZIP y no pide más.
    assert _modulos_que_necesita(VERIFICAR) - necesarios == {VERIFICAR}
    for modulo in necesarios | {VERIFICAR}:
        # Lo revisa antes de arrancar y lo nombra si falta.
        assert f'if not exist "%~dp0{modulo}.py" goto sinrobot' in texto or (
            modulo == "radicar_nueva_eps" and 'if not exist "%ROBOT%" goto sinrobot' in texto
        ), modulo
        assert f"{modulo}.py" in texto.split("\r\n:sinrobot\r\n")[1], modulo
    for archivo in CATALOGOS:
        assert f'if not exist "%~dp0{archivo}" goto sinrobot' in texto, archivo
        assert archivo in texto.split("\r\n:sinrobot\r\n")[1], archivo
    for paquete in ("playwright", "openpyxl", "pdfplumber", "pymupdf", "pytesseract", "pillow"):
        assert paquete in texto
    assert "-m playwright install chromium" in texto
    assert "UB-Mannheim.TesseractOCR" in texto
    destinos = dict(re.findall(r'if "%OPC%"=="(\d)" goto (\w+)', texto))
    assert destinos == {
        "1": "revisar",
        "2": "piloto",
        "3": "masivo",
        "4": "reconocer",
        "5": "corte",
        "6": "verificar",
        "7": "fin",
    }
    for numero, destino in destinos.items():
        assert f"[{numero}]" in texto and f"\r\n:{destino}\r\n" in texto
    for comando in (
        '--modo revisar --carpeta "%CARPETA%"',
        '--modo piloto --carpeta "%CARPETA%"',
        '--modo masivo --carpeta "%CARPETA%"',
        "--modo reconocer",
        '--lote "%LOTE%"',
        "--olvidar",
        f'set "VERIF=%~dp0{VERIFICAR}.py"',
        '%PYEXE% "%VERIF%" --excel "%EXCEL%" --limite %LIMITE_N%',
    ):
        assert comando in texto, comando
    # Las opciones que usa existen en el robot y en la verificación.
    ayuda = robot.construir_parser().format_help()
    for opcion in ("--modo", "--carpeta", "--lote", "--olvidar"):
        assert opcion in ayuda
    ayuda = vg.construir_parser().format_help()
    for opcion in ("--excel", "--limite"):
        assert opcion in ayuda
    # El robot no guarda claves: el lanzador tampoco las pide.
    assert "set /p" in texto
    for pedido in re.findall(r'set /p "(\w+)=', texto):
        assert pedido in {"OPC", "NUEVA", "LOTE", "EXCEL", "LIMITE"}, pedido


def test_la_guia_dice_los_pasos_y_coincide_con_el_robot():
    crudo = GUIA.read_bytes()
    assert b"\n" not in crudo.replace(b"\r\n", b"")
    texto = crudo.decode("utf-8")
    assert f"Versión del robot: {robot.VERSION}." in texto
    assert f"Versión de la verificación de glosas (opción 6): {vg.VERSION}." in texto
    for modulo in _modulos_que_necesita() | _modulos_que_necesita(VERIFICAR):
        assert f"{modulo}.py" in texto, modulo
    for archivo in CATALOGOS:
        assert archivo in texto, archivo
    for frase in (
        "RADICAR_NUEVA_EPS.cmd",
        "LEEME_radicar_nueva_eps.txt",
        robot.NOMBRE_CARPETA,
        robot.ARCHIVO_ESTADO,
        f"{robot.CARPETA_CERTIFICADOS}\\<lote>\\",
        "REVISION_PREVIA_NUEVA_EPS_<ENV>_<DDMMAAAA>.xlsx",
        "RADICACION_NUEVA_EPS_<DDMMAAAA>.xlsx",
        "Opción 5",
        "--canal chrome",
        "--cdp http://127.0.0.1:9222",
        "NE-16",
        "NE-17",
        "NE-18",
        "sin administrador",
        # La opción 6: verificar las glosas del Excel (NE-21).
        "Opción 6",
        "NE-21",
        f"py {VERIFICAR}.py --limite 3",
        "--buscar-de-nuevo",
        f"{vg.rpn.RAIZ_CARTERA}\\{vg.NOMBRE_SALIDA}\\",
        "NE-22",
        f"<su Excel>{vg.MARCA_COPIA}<DDMMAAAA>.xlsx",
        f"{vg.NOMBRE_DETALLE}_<DDMMAAAA>.xlsx",
        vg.NOMBRE_LEEME,
        vg.NOMBRE_INDICE,
        vg.rpn.NOMBRE_CACHE,
    ):
        assert frase in texto, frase
    for hoja in ("VERIFICACIÓN", "NO HALLADAS", "DOMICILIARIA Y FMQ", "TIPIFICACIÓN"):
        assert hoja in texto, hoja
    # Las carpetas de \\Prime que dio Yesid son las que dice la guía.
    assert len(vg.CARPETAS_PRIME) == 11 and "las 11 carpetas que dio Yesid" in texto
    # La guía no trae usuarios ni claves de ningún portal.
    assert "usuario=" not in texto.lower() and "clave=" not in texto.lower()
