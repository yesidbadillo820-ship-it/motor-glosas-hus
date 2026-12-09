"""Radicar facturas, paso 2: armar el paquete (04-11-2026, RF-10 y RF-09).

Yesid: «Carpeta por factura con el nombre del Anexo Técnico 2», en
`D:\\USUARIO CARTERA\\Documents\\SIIFA\\RADICACION\\<ENTIDAD>\\<fecha>`, y «El
radicador a mano por ahora, que el motor arme la lista». Lo que trae el ZIP de
net22 sale de su listado del 04-11 (HUS571114: `ad….xml`, `HUS571114.pdf`,
`PDX_…`, `RIPS_…`, `RIPS_CUV_…`; `ArchivosAdicionales.zip` vacío).

Todo con carpetas inventadas en una carpeta temporal: ni Y:, ni net22, ni D:.
"""

from __future__ import annotations

import json
import zipfile
from datetime import date
from pathlib import Path

import pytest
from openpyxl import load_workbook

from app.services import armar_paquete as ap

NIT = "900006037"
HOY = date(2026, 11, 4)


def _zip_net22(
    raiz: Path, numero: str, dia: str = "01", mes: str = "10", extra: dict | None = None
):
    carpeta = raiz / "pdf" / "2026" / mes / dia / f"HUS{numero}"
    carpeta.mkdir(parents=True)
    contenido = {
        f"ad0{NIT}0002600600464.xml": "<AttachedDocument/>",
        f"HUS{numero}.pdf": "%PDF factura",
        f"PDX_{NIT}_HUS{numero}.pdf": "%PDF pdx",
        f"RIPS_{NIT}_HUS{numero}.json": "{}",
        f"RIPS_CUV_{NIT}_HUS{numero}.json": "{}",
    } | (extra or {})
    with zipfile.ZipFile(carpeta / f"HUS{numero}.zip", "w") as z:
        for nombre, texto in contenido.items():
            z.writestr(nombre, texto)
    with zipfile.ZipFile(carpeta / "ArchivosAdicionales.zip", "w"):
        pass
    return carpeta


def _y(raiz: Path, numero: str, archivos: dict) -> list[str]:
    c = (
        raiz
        / "11. NOVIEMBRE 2026 - SOPORTES RADICACION"
        / "1. COMPARTIDA"
        / "COOSALUD"
        / f"HUS{numero}"
    )
    c.mkdir(parents=True)
    rutas = []
    for nombre, texto in archivos.items():
        (c / nombre).write_text(texto, encoding="utf-8")
        rutas.append(str(c / nombre))
    return rutas


def _fila(numero: str, archivos: list[str], estado: str = "LISTA") -> dict:
    return {
        "factura": f"HUS{numero}",
        "entidad": "COOSALUD",
        "mes": "2026-11",
        "estado": estado,
        "valor": 100000.0,
        "f_factura": "2026-10-01",
        "archivos": archivos,
    }


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    y = tmp_path / "Y"
    net22 = tmp_path / "net22"
    destino = tmp_path / "RADICACION"
    # Las carpetas de origen de la prueba (Y: y net22): ahí no se escribe.
    monkeypatch.setattr(ap, "_raices_de_origen", lambda raiz: [str(y), str(net22), raiz])
    return {"y": y, "net22": net22, "destino": destino}


class TestUnaFactura:
    def test_lleva_lo_del_zip_y_los_soportes_de_y(self, entorno):
        _zip_net22(entorno["net22"], "571114")
        de_y = _y(
            entorno["y"],
            "571114",
            {
                f"HEV_{NIT}_HUS571114.pdf": "historia",
                f"EPI_{NIT}_HUS571114.pdf": "epicrisis",
                "Thumbs.db": "x",
                # Las copias de lo electrónico que haya en Y: no se copian: el
                # ZIP de net22 ya trae lo de la DIAN, el RIPS y el CUV.
                "HUS571114.xml": "<Invoice/>",
                "HUS571114.json": "{}",
            },
        )
        dia = entorno["destino"] / "COOSALUD" / "2026-11-04"
        r = ap.armar_factura(_fila("571114", de_y), dia, str(entorno["net22"]), {})
        carpeta = dia / "HUS571114"
        nombres = sorted(p.name for p in carpeta.iterdir())
        assert nombres == sorted(
            [
                f"ad0{NIT}0002600600464.xml",
                "HUS571114.pdf",
                f"PDX_{NIT}_HUS571114.pdf",
                f"RIPS_{NIT}_HUS571114.json",
                f"RIPS_CUV_{NIT}_HUS571114.json",
                f"HEV_{NIT}_HUS571114.pdf",
                f"EPI_{NIT}_HUS571114.pdf",
            ]
        )
        # 11-11-2026: lo que el motor anota del paquete ya no va dentro de la
        # carpeta que el radicador sube (antes, `_ARMADO.json`), sino al lado.
        assert (dia / ap.CARPETA_DEL_MOTOR / "HUS571114.json").is_file()
        assert r["estado"] == "ARMADA"
        assert {a["origen"] for a in r["archivos"]} == {"ZIP de net22", "Y:"}
        assert any("HUS571114.json" in n and "no se copió" in n for n in r["notas"])

    def test_el_mismo_nombre_con_otro_contenido_queda_dos_veces_y_revisar(self, entorno):
        """En el ZIP, HUS571114.pdf es la factura; en Y:, un PDF con solo el
        número puede ser la historia clínica (MG-18). Ninguno tapa al otro."""
        _zip_net22(entorno["net22"], "571114")
        de_y = _y(entorno["y"], "571114", {"HUS571114.pdf": "historia clínica"})
        dia = entorno["destino"] / "COOSALUD" / "2026-11-04"
        r = ap.armar_factura(_fila("571114", de_y), dia, str(entorno["net22"]), {})
        carpeta = dia / "HUS571114"
        assert (carpeta / "HUS571114.pdf").read_text() == "%PDF factura"
        assert (carpeta / "HUS571114__de_Y.pdf").read_text(encoding="utf-8") == "historia clínica"
        assert r["estado"] == "REVISAR"
        assert any(n.startswith("REVISAR") for n in r["notas"])

    def test_el_mismo_archivo_identico_queda_una_vez(self, entorno):
        _zip_net22(entorno["net22"], "571114")
        de_y = _y(entorno["y"], "571114", {f"PDX_{NIT}_HUS571114.pdf": "%PDF pdx"})
        dia = entorno["destino"] / "COOSALUD" / "2026-11-04"
        r = ap.armar_factura(_fila("571114", de_y), dia, str(entorno["net22"]), {})
        assert r["estado"] == "ARMADA"
        assert not (dia / "HUS571114" / f"PDX_{NIT}_HUS571114__de_Y.pdf").exists()

    def test_un_nombre_con_ruta_dentro_del_zip_no_se_sale_de_la_carpeta(self, entorno):
        _zip_net22(
            entorno["net22"], "571114", extra={"../../fuera.txt": "x", "sub\\dentro.txt": "y"}
        )
        dia = entorno["destino"] / "COOSALUD" / "2026-11-04"
        ap.armar_factura(_fila("571114", []), dia, str(entorno["net22"]), {})
        assert (dia / "HUS571114" / "fuera.txt").is_file()
        assert (dia / "HUS571114" / "dentro.txt").is_file()
        assert not (entorno["destino"] / "fuera.txt").exists()
        assert not (dia / "fuera.txt").exists()

    def test_sin_el_zip_de_net22_lo_dice_y_copia_lo_de_y(self, entorno):
        de_y = _y(
            entorno["y"], "571115", {f"HEV_{NIT}_HUS571115.pdf": "h", "HUS571115.xml": "<x/>"}
        )
        dia = entorno["destino"] / "COOSALUD" / "2026-11-04"
        r = ap.armar_factura(_fila("571115", de_y), dia, str(entorno["net22"]), {})
        assert r["estado"] == "REVISAR"
        assert r["faltantes"][0].startswith("no se encontró el ZIP")
        # Sin ZIP, la copia del XML de Y: sí entra.
        assert (dia / "HUS571115" / "HUS571115.xml").is_file()

    def test_la_carpeta_de_factura_con_ceros_tambien_se_encuentra(self, entorno):
        carpeta = entorno["net22"] / "pdf" / "2026" / "10" / "07" / "HUS0000571116"
        carpeta.mkdir(parents=True)
        with zipfile.ZipFile(carpeta / "HUS0000571116.zip", "w") as z:
            z.writestr("HUS0000571116.pdf", "%PDF")
        z = ap.buscar_zip_net22(str(entorno["net22"]), "HUS571116", ["2026-10-01"])
        assert z is not None and z.name == "HUS0000571116.zip"

    def test_si_ya_estaba_armada_no_se_vuelve_a_armar(self, entorno):
        _zip_net22(entorno["net22"], "571114")
        dia = entorno["destino"] / "COOSALUD" / "2026-11-04"
        primero = ap.armar_factura(_fila("571114", []), dia, str(entorno["net22"]), {})
        segundo = ap.armar_factura(_fila("571114", []), dia, str(entorno["net22"]), {})
        assert primero["estado"] == "ARMADA" and segundo["estado"] == "YA ESTABA ARMADA"
        assert len(segundo["archivos"]) == len(primero["archivos"])


class TestElLote:
    def test_arma_solo_las_listas_de_esa_entidad_y_ese_mes_y_deja_la_lista(self, entorno):
        _zip_net22(entorno["net22"], "571114")
        _zip_net22(entorno["net22"], "571117", dia="02")
        contenido = {
            "generado_en": "2026-11-04T15:41:00",
            "filas": [
                _fila("571114", _y(entorno["y"], "571114", {f"HEV_{NIT}_HUS571114.pdf": "h"})),
                _fila("571117", []),
                _fila("571120", [], estado="NO LISTA"),
                _fila("571121", []) | {"entidad": "NUEVA EPS"},
                _fila("571122", []) | {"mes": "2026-10"},
            ],
        }
        avisos = []
        r = ap.armar(
            "COOSALUD",
            "2026-11",
            avisos.append,
            hoy=HOY,
            destino=entorno["destino"],
            raiz_net22=str(entorno["net22"]),
            contenido=contenido,
        )
        dia = entorno["destino"] / "COOSALUD" / "2026-11-04"
        assert sorted(p.name for p in dia.iterdir() if p.is_dir()) == [
            "HUS571114",
            "HUS571117",
            ap.CARPETA_DEL_MOTOR,
        ]
        assert (r["facturas"], r["armadas"], r["ya_estaban"], r["sin_zip"]) == (2, 2, 0, 0)
        assert any("Armando 1 de 2" in a for a in avisos)
        libro = load_workbook(r["lista"], read_only=True)
        assert libro.sheetnames == ["LISTA", "ARCHIVOS", "LEAME"]
        filas = [list(f) for f in libro["LISTA"].iter_rows(values_only=True)]
        # P-184 (G-73): la lista dice de qué envío es cada factura.
        assert filas[2][:4] == ["N°", "Factura", "Envío", "Estado"]
        assert [f[1] for f in filas[3:]] == ["HUS571114", "HUS571117"]
        assert Path(r["lista"]).name == "LISTA_PARA_RADICAR_COOSALUD_2026-11-04.xlsx"
        # Se puede retomar: la segunda vez no vuelve a armar nada.
        r2 = ap.armar(
            "COOSALUD",
            "2026-11",
            hoy=HOY,
            destino=entorno["destino"],
            raiz_net22=str(entorno["net22"]),
            contenido=contenido,
        )
        assert (r2["armadas"], r2["ya_estaban"]) == (0, 2)

    def test_sin_entidad_o_mes_no_arma(self, entorno):
        with pytest.raises(ValueError):
            ap.armar(
                "", "2026-11", destino=entorno["destino"], raiz_net22="", contenido={"filas": []}
            )

    def test_sin_informe_lo_dice(self, entorno, monkeypatch):
        monkeypatch.setattr(ap.rf, "leer", lambda: None)
        with pytest.raises(RuntimeError, match="informe de Y:"):
            ap.armar("COOSALUD", "2026-11", destino=entorno["destino"], raiz_net22="")

    def test_nunca_escribe_dentro_de_una_carpeta_de_origen(self, entorno):
        with pytest.raises(ValueError, match="carpeta de origen"):
            ap.armar(
                "COOSALUD",
                "2026-11",
                destino=entorno["y"] / "PAQUETES",
                raiz_net22=str(entorno["net22"]),
                contenido={"filas": []},
            )
        with pytest.raises(ValueError):
            ap.destino_seguro(Path(r"\\Prime\radicacion_2026\x"), [r"\\Prime"])
        ap.destino_seguro(
            Path(r"D:\USUARIO CARTERA\Documents\SIIFA\RADICACION"), [r"\\Prime", "Y:"]
        )


class TestElPiloto:
    def test_la_factura_falsa_de_una_entidad(self, entorno):
        """RF-04, Yesid: «Hagamos el piloto de radicación con una falsa». Se arma
        con el mismo código y dice en todas partes que es falsa. Desde el
        17-11-2026 va en la carpeta de su entidad (las pruebas de todas las
        entidades están en `test_los_pilotos_de_todas_las_entidades.py`)."""
        r = ap.armar_pilotos(destino=entorno["destino"], hoy=HOY, entidades=["COOSALUD"])
        dia = entorno["destino"] / "COOSALUD" / "2026-11-04"
        uno = r["ejemplo"]
        factura = uno["factura"]
        assert r["pilotos"] == 1 and uno["estado"] == "ARMADA" and Path(uno["carpeta"]) == dia
        assert factura.startswith(ap.PREFIJO_PILOTO) and len(factura) == 10
        nombres = set(uno["archivos"])
        assert {
            f"HEV_{NIT}_{factura}.pdf",
            f"RIPS_CUV_{NIT}_{factura}.json",
            f"{factura}.pdf",
        } <= nombres
        assert "FALSA" in (dia / "LEAME_PILOTO.txt").read_text(encoding="utf-8")
        lista = next(dia.glob(f"{ap.PREFIJO_LISTA}*.xlsx"))
        libro = load_workbook(lista, read_only=True)
        titulo = next(libro["LISTA"].iter_rows(values_only=True))[0]
        assert titulo.startswith("PILOTO — FACTURA FALSA, NO SE RADICA")
        # Se vuelve a armar cada vez: no queda «ya estaba».
        otra = ap.armar_pilotos(destino=entorno["destino"], hoy=HOY, entidades=["COOSALUD"])
        assert otra["ejemplo"]["estado"] == "ARMADA" and otra["ejemplo"]["factura"] == factura


def test_la_carpeta_de_los_paquetes_es_la_que_escribio_yesid(monkeypatch, tmp_path):
    """Hasta el 17-11-2026 era la de RF-10 (`…\\SIIFA\\RADICACION`). Ese día
    Yesid reescribió la tarjeta del paso 2 con `…\\PRUEBAS PILOTOS\\RADICACION`."""
    monkeypatch.delenv("RADICACION_PAQUETES_ROOT", raising=False)
    assert ap.RUTA_DEFECTO == r"D:\USUARIO CARTERA\Documents\PRUEBAS PILOTOS\RADICACION"
    assert ap.RUTA_RF10 == r"D:\USUARIO CARTERA\Documents\SIIFA\RADICACION"
    if not (
        Path(ap.__file__).resolve().parents[2] / "config" / "radicacion_paquetes_root.txt"
    ).exists():
        assert ap.carpeta_paquetes() == Path(ap.RUTA_DEFECTO)
    monkeypatch.setenv("RADICACION_PAQUETES_ROOT", str(tmp_path / "X"))
    assert ap.carpeta_paquetes() == tmp_path / "X"


def test_el_nombre_que_windows_acepta():
    assert ap.sanitizar('E.S.E. "HUS": A/B') == "E.S.E. _HUS__ A_B"
    assert ap.sanitizar("") == "SIN_ENTIDAD"
    assert json.dumps(ap.sanitizar("NUEVA EPS")) == '"NUEVA EPS"'
