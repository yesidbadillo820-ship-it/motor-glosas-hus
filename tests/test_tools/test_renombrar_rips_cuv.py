"""Tests del bot que renombra el RIPS y el CUV (tools/renombrar_rips_cuv.py).

Fixtures sintéticos con la estructura REAL de los nombres de net22
(`Rips_HUS576137.json`, `ResultadosDoker_HUS576137_141026084742091.json`), con
contenido inventado: nunca datos de pacientes dentro del repositorio.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from tools import renombrar_rips_cuv as rc

FACTURA = "HUS576137"
MARCA_NUEVA = "141026084742091"
MARCA_VIEJA = "131026070000000"


def _factura(carpeta: Path, factura: str = FACTURA, marca: str = MARCA_NUEVA) -> Path:
    """Una carpeta de factura con su RIPS y su resultado de validación."""
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / f"Rips_{factura}.json").write_text(
        json.dumps({"numFactura": factura, "usuarios": []}), encoding="utf-8"
    )
    (carpeta / f"ResultadosDoker_{factura}_{marca}.json").write_text(
        json.dumps({"NumFactura": factura, "CodigoUnicoValidacion": "a" * 96}), encoding="utf-8"
    )
    return carpeta


# ─── Los dos renombres que pidió Yesid ───────────────────────────────────────


def test_el_rips_queda_con_el_numero_pelado(tmp_path: Path) -> None:
    _factura(tmp_path / "10" / "01" / FACTURA)
    rc.ejecutar(rc.planear(tmp_path, "corto"), aplicar=True, copiar_a=None)
    destino = tmp_path / "10" / "01" / FACTURA
    assert (destino / f"{FACTURA}.json").is_file()
    assert not (destino / f"Rips_{FACTURA}.json").exists()


def test_el_resultado_del_validador_queda_como_CUV(tmp_path: Path) -> None:
    _factura(tmp_path / FACTURA)
    rc.ejecutar(rc.planear(tmp_path, "corto"), aplicar=True, copiar_a=None)
    assert (tmp_path / FACTURA / f"CUV_{FACTURA}.json").is_file()
    assert not list((tmp_path / FACTURA).glob("ResultadosDoker_*"))


def test_se_queda_el_numero_de_factura_y_se_va_el_pegote_de_la_fecha(tmp_path: Path) -> None:
    _factura(tmp_path)
    filas = {f.nombre_viejo: f.nombre_nuevo for f in rc.planear(tmp_path, "corto")}
    assert filas[f"ResultadosDoker_{FACTURA}_{MARCA_NUEVA}.json"] == f"CUV_{FACTURA}.json"
    assert MARCA_NUEVA not in f"CUV_{FACTURA}.json"


def test_recorre_las_subcarpetas(tmp_path: Path) -> None:
    for dia, fac in (("01", "HUS111111"), ("02", "HUS222222"), ("03", "HUS333333")):
        _factura(tmp_path / "2026" / "10" / dia / fac, fac)
    rc.ejecutar(rc.planear(tmp_path, "corto"), aplicar=True, copiar_a=None)
    assert sorted(p.name for p in tmp_path.rglob("*.json")) == [
        "CUV_HUS111111.json",
        "CUV_HUS222222.json",
        "CUV_HUS333333.json",
        "HUS111111.json",
        "HUS222222.json",
        "HUS333333.json",
    ]


# ─── El simulacro no toca nada ───────────────────────────────────────────────


def test_sin_aplicar_no_se_mueve_ni_un_archivo(tmp_path: Path) -> None:
    carpeta = _factura(tmp_path / FACTURA)
    antes = sorted(p.name for p in carpeta.iterdir())
    filas = rc.ejecutar(rc.planear(tmp_path, "corto"), aplicar=False, copiar_a=None)
    assert sorted(p.name for p in carpeta.iterdir()) == antes
    assert {f.estado for f in filas} == {"SIMULACRO"}


def test_copiar_a_deja_el_origen_quieto(tmp_path: Path) -> None:
    origen = _factura(tmp_path / "origen" / FACTURA)
    copias = tmp_path / "copias"
    rc.ejecutar(rc.planear(tmp_path / "origen", "corto"), aplicar=True, copiar_a=copias)
    assert (origen / f"Rips_{FACTURA}.json").is_file()  # el original sigue ahí
    assert sorted(p.name for p in copias.iterdir()) == [f"CUV_{FACTURA}.json", f"{FACTURA}.json"]


# ─── Casos borde ─────────────────────────────────────────────────────────────


def test_dos_validaciones_de_la_misma_factura_gana_la_mas_nueva(tmp_path: Path) -> None:
    carpeta = _factura(tmp_path / FACTURA, marca=MARCA_NUEVA)
    (carpeta / f"ResultadosDoker_{FACTURA}_{MARCA_VIEJA}.json").write_text(
        json.dumps({"vieja": True}), encoding="utf-8"
    )
    filas = rc.ejecutar(rc.planear(tmp_path, "corto"), aplicar=True, copiar_a=None)
    # La nueva se convirtió en el CUV; la vieja quedó donde estaba, reportada.
    assert (
        json.loads((carpeta / f"CUV_{FACTURA}.json").read_text(encoding="utf-8"))["NumFactura"]
        == FACTURA
    )
    assert (carpeta / f"ResultadosDoker_{FACTURA}_{MARCA_VIEJA}.json").is_file()
    sobrante = [f for f in filas if f.estado == "DUPLICADO_NO_TOCADO"]
    assert len(sobrante) == 1
    assert MARCA_VIEJA in sobrante[0].nombre_viejo


def test_correrlo_dos_veces_no_hace_dano(tmp_path: Path) -> None:
    _factura(tmp_path / FACTURA)
    rc.ejecutar(rc.planear(tmp_path, "corto"), aplicar=True, copiar_a=None)
    contenido = {p.name: p.read_text(encoding="utf-8") for p in (tmp_path / FACTURA).iterdir()}
    filas = rc.ejecutar(rc.planear(tmp_path, "corto"), aplicar=True, copiar_a=None)
    assert {p.name: p.read_text(encoding="utf-8") for p in (tmp_path / FACTURA).iterdir()} == (
        contenido
    )
    assert {f.estado for f in filas} == {"YA_ESTABA"}


def test_no_pisa_un_archivo_distinto_que_ya_exista(tmp_path: Path) -> None:
    carpeta = _factura(tmp_path / FACTURA)
    (carpeta / f"{FACTURA}.json").write_text("YO YA ESTABA AQUI", encoding="utf-8")
    filas = rc.ejecutar(rc.planear(tmp_path, "corto"), aplicar=True, copiar_a=None)
    assert (carpeta / f"{FACTURA}.json").read_text(encoding="utf-8") == "YO YA ESTABA AQUI"
    assert (carpeta / f"Rips_{FACTURA}.json").is_file()
    assert any(f.estado == "CHOCA" for f in filas)


def test_un_sobrante_de_una_corrida_anterior_no_se_reporta_como_choque(tmp_path: Path) -> None:
    """Si la carpeta ya tiene su CUV, la validación suelta es un sobrante.

    Antes salía CHOCA, que suena a error y hacía que el bot terminara en 1
    cuando en realidad no había nada que arreglar.
    """
    carpeta = tmp_path / FACTURA
    carpeta.mkdir()
    (carpeta / f"CUV_{FACTURA}.json").write_text('{"bueno": 1}', encoding="utf-8")
    (carpeta / f"ResultadosDoker_{FACTURA}_{MARCA_VIEJA}.json").write_text(
        '{"vieja": 1}', encoding="utf-8"
    )
    filas = rc.ejecutar(rc.planear(tmp_path, "corto"), aplicar=True, copiar_a=None)
    assert not any(f.estado == "CHOCA" for f in filas)
    assert any(f.estado == "DUPLICADO_NO_TOCADO" for f in filas)
    assert json.loads((carpeta / f"CUV_{FACTURA}.json").read_text(encoding="utf-8")) == {"bueno": 1}


def test_una_carpeta_sin_nada_que_renombrar_no_es_un_error(tmp_path: Path) -> None:
    (tmp_path / "cualquiera.pdf").write_bytes(b"%PDF-1.4")
    (tmp_path / f"{FACTURA}.zip").write_bytes(b"PK\x03\x04")
    assert rc.planear(tmp_path, "corto") == []


def test_no_toca_el_zip_de_net22(tmp_path: Path) -> None:
    carpeta = _factura(tmp_path / FACTURA)
    (carpeta / f"{FACTURA}.zip").write_bytes(b"PK\x03\x04")
    (carpeta / "ArchivosAdicionales.zip").write_bytes(b"PK\x03\x04")
    rc.ejecutar(rc.planear(tmp_path, "corto"), aplicar=True, copiar_a=None)
    assert (carpeta / f"{FACTURA}.zip").is_file()
    assert (carpeta / "ArchivosAdicionales.zip").is_file()


@pytest.mark.parametrize(
    "nombre",
    [
        "ResultadosDoker_HUS576137_141026084742091.json",
        "ResultadosDocker_HUS576137_141026084742091.json",
        "resultadosdoker_hus576137_141026084742091.json",
        "RESULTADOSDOKER_HUS576137_141026084742091.JSON",
    ],
)
def test_aguanta_las_variantes_del_nombre_del_validador(tmp_path: Path, nombre: str) -> None:
    (tmp_path / nombre).write_text("{}", encoding="utf-8")
    filas = rc.planear(tmp_path, "corto")
    assert [f.nombre_nuevo for f in filas] == [f"CUV_{FACTURA}.json"]


# ─── Los dos formatos ────────────────────────────────────────────────────────


def test_formato_corto_es_el_que_pidio_yesid() -> None:
    assert rc.nombre_cuv(FACTURA, "corto") == f"CUV_{FACTURA}.json"
    assert rc.nombre_rips(FACTURA, "corto") == f"{FACTURA}.json"


def test_formato_con_nit_es_el_de_los_envios_ya_radicados() -> None:
    """`ENV-225060-OK` del share trae `CUV_900006037_HUS487523.json` y
    `Rips_HUS487523.json` (tools/README_radicar_facturacion.md)."""
    assert rc.nombre_cuv("HUS487523", "con-nit") == "CUV_900006037_HUS487523.json"
    assert rc.nombre_rips("HUS487523", "con-nit") == "Rips_HUS487523.json"


# ─── El informe y la salida ──────────────────────────────────────────────────


def test_el_informe_trae_un_renglon_por_archivo(tmp_path: Path) -> None:
    _factura(tmp_path / FACTURA)
    filas = rc.ejecutar(rc.planear(tmp_path, "corto"), aplicar=True, copiar_a=None)
    csv = rc.escribir_informe(filas, tmp_path / "informe.csv")
    texto = csv.read_text(encoding="utf-8-sig")
    assert texto.startswith("CARPETA;NOMBRE ANTERIOR;NOMBRE NUEVO;TIPO;ESTADO;DETALLE")
    assert f"CUV_{FACTURA}.json" in texto
    assert len(texto.strip().splitlines()) == len(filas) + 1


def test_la_carpeta_de_salida_sigue_la_convencion_de_yesid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """G-42: `D:\\USUARIO CARTERA\\Documents\\<FRENTE> <fecha>\\`."""
    monkeypatch.setattr(rc, "BASE_SALIDA", tmp_path)
    assert rc.carpeta_alterna(date(2026, 11, 5)) == tmp_path / "RENOMBRAR RIPS CUV 05-11-2026"


def test_si_el_disco_D_no_existe_cae_en_documentos(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rc, "BASE_SALIDA", Path("/no/existe/este/disco"))
    salida = rc.carpeta_alterna(date(2026, 11, 5))
    assert salida.name == "RENOMBRAR RIPS CUV 05-11-2026"
    assert salida.parent.name == "Documents"


def test_se_puede_escribir_dice_la_verdad(tmp_path: Path) -> None:
    assert rc.se_puede_escribir(tmp_path) is True
    assert rc.se_puede_escribir(tmp_path / "no" / "existe") is False


# ─── El código de salida ─────────────────────────────────────────────────────


def test_termina_en_cero_cuando_todo_salio_bien(tmp_path: Path) -> None:
    _factura(tmp_path / FACTURA)
    assert rc.main([str(tmp_path), "--aplicar", "--informe", str(tmp_path / "i.csv")]) == 0


def test_termina_en_uno_cuando_hay_algo_que_revisar(tmp_path: Path) -> None:
    carpeta = _factura(tmp_path / FACTURA)
    (carpeta / f"{FACTURA}.json").write_text("distinto", encoding="utf-8")
    assert rc.main([str(tmp_path), "--aplicar", "--informe", str(tmp_path / "i.csv")]) == 1


def test_una_carpeta_que_no_existe_termina_en_dos(tmp_path: Path) -> None:
    assert rc.main([str(tmp_path / "no_existe")]) == 2


# ─── Lo que esto le enseñó al armador de paquetes ────────────────────────────


@pytest.mark.parametrize(
    ("nombre", "codigo"),
    [
        ("ResultadosDoker_HUS576137_141026084742091.json", "CUV"),
        ("ResultadosDocker_HUS576137_141026084742091.json", "CUV"),
        ("CUV_HUS576137.json", "CUV"),
        ("HUS576137.json", "RIP"),
        ("Rips_HUS576137.json", "RIP"),
    ],
)
def test_el_armador_reconoce_los_nombres_nuevos(nombre: str, codigo: str) -> None:
    """Sin esto, el CUV de net22 salía SIN_CUV y el RIPS pelado, SIN_RIPS."""
    from tools import radicar_facturacion as rf

    cod, _desc, reconocido = rf.clasificar_soporte(nombre)
    assert (cod, reconocido) == (codigo, True)


@pytest.mark.parametrize("nombre", ["HUS576137.zip", "ArchivosAdicionales.zip", "HUS576137.pdf"])
def test_el_armador_no_confunde_el_zip_de_net22_con_el_rips(nombre: str) -> None:
    from tools import radicar_facturacion as rf

    assert rf.clasificar_soporte(nombre)[2] is False
