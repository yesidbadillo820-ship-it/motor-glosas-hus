"""La ficha de entidades se carga del Excel maestro, sin contraseñas (RF-01, RF-02).

Yesid, 04-11-2026, con «RADICAR FACTURAS ENTIDADES.xlsx» (146 entidades): «Avanza
con el primer PR para cargar el Excel como ficha de entidades sin las claves». Y
sobre las que ya estaban en el repositorio: «DEJALAS ES INFORMACION QUE EN GIT YA
TENGO LA REPO EN PRIVADA».

La ficha del 10-07-2026 ya separaba los campos de clave, pero 12 celdas traían la
clave escrita dentro de un texto (observaciones, dirección, manual) y pasaron al
repositorio. La prueba de siempre solo miraba los campos de clave.

Los datos de estas pruebas son inventados.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_SUITE = Path(__file__).resolve().parents[2] / "tools" / "suite_cartera_hus"
sys.path.insert(0, str(_SUITE))
sys.path.insert(0, str(_SUITE / "herramientas"))

import importar_ficha_excel as imp  # noqa: E402
from nucleo import registro  # noqa: E402

FICHA_DEL_REPO = _SUITE / "config" / "entidades.json"

SECCIONES = [None, None, "RADICACION", None, None, "CARTERA"] + [None] * 6
SECCIONES += ["DEVOLUCIONES"] + [None] * 8 + ["GLOSAS"]
ENCABEZADO = [
    "NIT",
    "EMPRESAS",
    "LINK PLATAFORMA",
    "USUARIO ",
    "CONTRASEÑA",
    "TELÉFONO",
    "CORREO",
    "NOMBRE",
    "CARGO",
    "LINK PLATAFORMA",
    "USUARIO",
    "CLAVE",
    "PLATAFORMA FISICO CORREO",
    "LINK PLATAFORMA DIRECCIÓN EMAIL",
    "USUARIO  CONTRASEÑA",
    "MANUAL DE RADICACION",
    "MEDIO DE CONTACTO",
    "NOMBRE CONTACTO",
    "OBSERVACIONES",
    "CIUDAD",
    "CUV 680010079201",
    "PLATAFORMA FISICO CORREO",
    "LINK PLATAFORMA DIRECCIÓN EMAIL",
    "USUARIO  CONTRASEÑA",
    "MANUAL DE RADICACION",
    "MEDIO DE CONTACTO",
    "NOMBRE CONTACTO",
    "OBSERVACIONES",
    "CIUDAD",
    "CUV 680010079201",
    "NUEVO PORTAL",
]


def _fila(nit, nombre, **col):
    fila = [None] * len(ENCABEZADO)
    fila[0], fila[1] = nit, nombre
    for k, v in col.items():
        fila[int(k[1:])] = v
    return fila


FILAS = [
    _fila(
        900226715,
        "COOSALUD EPS DE PRUEBA",
        c2="https://portal.ejemplo/radicar",
        c3="usuario_rad",
        c4="clave-radicar-1",
        c6="radicacion@ejemplo.com",
        c12="PLATAFORMA",
        c13="https://portal.ejemplo/devoluciones",
        c14="USUARIO: u1\nCONTRASEÑA: clave-devol-2",
        c21="PLATAFORMA",
        c22="https://portal.ejemplo/glosas",
        c27="pasos: entrar con CONTRASEÑA: clave-texto-3; luego buscar por factura",
        c19="BUCARAMANGA",
    ),
    _fila(830003564, "FAMISANAR DE PRUEBA - PLATAFORMA", c2="https://f.ejemplo", c4="clave-f1"),
    _fila(830003564, "FAMISANAR DE PRUEBA - FTP", c2="ftp://f.ejemplo", c4="clave-f2"),
    _fila(None, "ALCALDIA SIN NIT", c6="tesoreria@ejemplo.gov.co", c11="clave-cartera-4"),
    _fila(800000001, "ENTIDAD SIN NADA"),
]
SECRETOS = [
    "clave-radicar-1",
    "clave-devol-2",
    "clave-texto-3",
    "clave-f1",
    "clave-f2",
    "clave-cartera-4",
]


def _excel(tmp_path, encabezado=ENCABEZADO, filas=FILAS) -> Path:
    import openpyxl

    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.title = "CONSOLIDADO"
    hoja.append(SECCIONES)
    hoja.append(encabezado)
    for f in filas:
        hoja.append(f)
    libro.create_sheet("Hoja1").append(["NIT HUS: 9000060374"])
    ruta = tmp_path / "RADICAR FACTURAS ENTIDADES.xlsx"
    libro.save(ruta)
    return ruta


@pytest.fixture
def cargada(tmp_path):
    ficha, local = tmp_path / "entidades.json", tmp_path / "entidades.credenciales.json"
    imp.escribir(_excel(tmp_path), str(ficha), str(local), fecha="2026-11-04")
    return (
        json.loads(ficha.read_text(encoding="utf-8")),
        json.loads(local.read_text(encoding="utf-8")),
        ficha,
        local,
    )


def _por_nombre(ficha, nombre):
    return next(e for e in ficha["entidades"] if e["nombre"] == nombre)


class TestLaFichaVaSinClaves:
    def test_ninguna_clave_queda_en_la_ficha(self, cargada):
        texto = cargada[2].read_text(encoding="utf-8")
        for secreto in SECRETOS:
            assert secreto not in texto

    def test_la_clave_dentro_del_texto_se_tapa_y_lo_demas_queda(self, cargada):
        obs = _por_nombre(cargada[0], "COOSALUD EPS DE PRUEBA")["glosas"]["observaciones"]
        assert obs.startswith("pasos: entrar con CONTRASEÑA: [en el archivo local de claves]")
        assert "luego buscar por factura" in obs

    def test_los_usuarios_se_quedan(self, cargada):
        """RF-02: «DEJALAS»."""
        assert _por_nombre(cargada[0], "COOSALUD EPS DE PRUEBA")["radicacion"]["usuario"] == (
            "usuario_rad"
        )

    def test_la_ficha_dice_de_donde_sale(self, cargada):
        assert cargada[0]["origen"] == "RADICAR_FACTURAS_ENTIDADES.xlsx"
        assert cargada[0]["actualizado"] == "2026-11-04"
        assert [e["nombre"] for e in cargada[0]["entidades"]] == sorted(
            e["nombre"] for e in cargada[0]["entidades"]
        )


class TestElArchivoLocalTieneLasClaves:
    def test_campos_y_texto_completo(self, cargada):
        coosalud = next(e for e in cargada[1]["credenciales"] if e["nombre"].startswith("COOSALUD"))
        assert coosalud["nit"] == "900226715"
        assert coosalud["radicacion.contrasena"] == "clave-radicar-1"
        assert "clave-devol-2" in coosalud["devoluciones.credenciales"]
        assert "clave-texto-3" in coosalud["glosas.observaciones"]

    def test_la_suite_vuelve_a_ver_todo(self, cargada, monkeypatch):
        monkeypatch.setattr(registro, "RUTA_CREDENCIALES", str(cargada[3]))
        entidades = cargada[0]["entidades"]
        registro._fusionar_credenciales(entidades)
        coosalud = next(e for e in entidades if e["nombre"].startswith("COOSALUD"))
        assert coosalud["radicacion"]["contrasena"] == "clave-radicar-1"
        assert "clave-texto-3" in coosalud["glosas"]["observaciones"]

    def test_el_nit_repetido_se_une_por_nombre(self, cargada, monkeypatch):
        """Las dos FAMISANAR del Excel real comparten NIT: cada una con su clave."""
        famis = [e for e in cargada[1]["credenciales"] if e["nombre"].startswith("FAMISANAR")]
        assert {e["nit"] for e in famis} == {""}
        monkeypatch.setattr(registro, "RUTA_CREDENCIALES", str(cargada[3]))
        entidades = cargada[0]["entidades"]
        registro._fusionar_credenciales(entidades)
        claves = {e["nombre"]: e["radicacion"]["contrasena"] for e in entidades}
        assert claves["FAMISANAR DE PRUEBA - PLATAFORMA"] == "clave-f1"
        assert claves["FAMISANAR DE PRUEBA - FTP"] == "clave-f2"


class TestEstado:
    @pytest.mark.parametrize(
        "nombre,estado",
        [
            ("COOSALUD EPS DE PRUEBA", "OPERATIVA"),
            ("ALCALDIA SIN NIT", "POR_ARMAR"),
            ("ENTIDAD SIN NADA", "SIN_DATOS"),
        ],
    )
    def test_la_misma_regla_de_la_ficha_anterior(self, cargada, nombre, estado):
        assert _por_nombre(cargada[0], nombre)["estado_radicacion"] == estado


class TestEnElPC:
    def test_solo_credenciales_no_toca_la_ficha(self, tmp_path):
        ficha, local = tmp_path / "entidades.json", tmp_path / "local.json"
        ficha.write_text("{}", encoding="utf-8")
        imp.escribir(_excel(tmp_path), str(ficha), str(local), solo_credenciales=True)
        assert ficha.read_text(encoding="utf-8") == "{}"
        assert "clave-radicar-1" in local.read_text(encoding="utf-8")

    def test_se_conservan_las_claves_de_entidades_que_ya_no_estan(self, tmp_path):
        local = tmp_path / "local.json"
        viejas = [
            {"nit": "123", "nombre": "VIEJA QUE NO ESTA", "radicacion.contrasena": "v1"},
            {"nit": "900226715", "nombre": "COOSALUD EPS DE PRUEBA", "radicacion.contrasena": "v0"},
        ]
        local.write_text(json.dumps({"credenciales": viejas}), encoding="utf-8")
        imp.escribir(_excel(tmp_path), str(tmp_path / "f.json"), str(local))
        todas = json.loads(local.read_text(encoding="utf-8"))["credenciales"]
        assert any(e["nombre"] == "VIEJA QUE NO ESTA" for e in todas)
        coosalud = [e for e in todas if e["nombre"] == "COOSALUD EPS DE PRUEBA"]
        assert len(coosalud) == 1 and coosalud[0]["radicacion.contrasena"] == "clave-radicar-1"
        assert (tmp_path / "local.json.bak").exists()

    def test_si_las_columnas_cambian_no_se_adivina(self, tmp_path):
        movido = list(ENCABEZADO)
        movido[4], movido[5] = movido[5], movido[4]
        ficha = tmp_path / "f.json"
        codigo = imp.main([str(_excel(tmp_path, encabezado=movido)), "--ficha", str(ficha)])
        assert codigo == 2
        assert not ficha.exists()


class TestLaFichaDelRepositorio:
    """La que viaja con el motor (RF-02): sin claves en ningún campo."""

    def test_no_trae_claves_escritas_dentro_del_texto(self):
        data = json.loads(FICHA_DEL_REPO.read_text(encoding="utf-8"))
        con_clave = []
        for e in data["entidades"]:
            for seccion, campos in e.items():
                if not isinstance(campos, dict):
                    continue
                for campo, valor in campos.items():
                    if campo == "usuario" or not isinstance(valor, str):
                        continue
                    if imp.tiene_clave_escrita(valor) and imp.sin_claves(valor) != valor:
                        con_clave.append(f"{e['nombre'][:30]} · {seccion}.{campo}")
        assert con_clave == []

    def test_es_la_del_excel_del_04_11(self):
        data = json.loads(FICHA_DEL_REPO.read_text(encoding="utf-8"))
        assert data["origen"] == "RADICAR_FACTURAS_ENTIDADES.xlsx"
        assert data["actualizado"] == "2026-11-04"
        assert len(data["entidades"]) == 146
