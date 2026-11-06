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

#: Lo que pidió Yesid primero: nombre corto, RIPS pelado, sin ZIP.
CORTO = rc.Opciones()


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
    rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
    destino = tmp_path / "10" / "01" / FACTURA
    assert (destino / f"{FACTURA}.json").is_file()
    assert not (destino / f"Rips_{FACTURA}.json").exists()


def test_el_resultado_del_validador_queda_como_CUV(tmp_path: Path) -> None:
    _factura(tmp_path / FACTURA)
    rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
    assert (tmp_path / FACTURA / f"CUV_{FACTURA}.json").is_file()
    assert not list((tmp_path / FACTURA).glob("ResultadosDoker_*"))


def test_se_queda_el_numero_de_factura_y_se_va_el_pegote_de_la_fecha(tmp_path: Path) -> None:
    _factura(tmp_path)
    filas = {f.nombre_viejo: f.nombre_nuevo for f in rc.planear(tmp_path, CORTO)}
    assert filas[f"ResultadosDoker_{FACTURA}_{MARCA_NUEVA}.json"] == f"CUV_{FACTURA}.json"
    assert MARCA_NUEVA not in f"CUV_{FACTURA}.json"


def test_recorre_las_subcarpetas(tmp_path: Path) -> None:
    for dia, fac in (("01", "HUS111111"), ("02", "HUS222222"), ("03", "HUS333333")):
        _factura(tmp_path / "2026" / "10" / dia / fac, fac)
    rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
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
    filas = rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=False, copiar_a=None)
    assert sorted(p.name for p in carpeta.iterdir()) == antes
    assert {f.estado for f in filas} == {"SIMULACRO"}


def test_copiar_a_deja_el_origen_quieto(tmp_path: Path) -> None:
    origen = _factura(tmp_path / "origen" / FACTURA)
    copias = tmp_path / "copias"
    rc.ejecutar(rc.planear(tmp_path / "origen", CORTO), aplicar=True, copiar_a=copias)
    assert (origen / f"Rips_{FACTURA}.json").is_file()  # el original sigue ahí
    assert sorted(p.name for p in copias.iterdir()) == [f"CUV_{FACTURA}.json", f"{FACTURA}.json"]


# ─── Casos borde ─────────────────────────────────────────────────────────────


def test_dos_validaciones_de_la_misma_factura_gana_la_mas_nueva(tmp_path: Path) -> None:
    carpeta = _factura(tmp_path / FACTURA, marca=MARCA_NUEVA)
    (carpeta / f"ResultadosDoker_{FACTURA}_{MARCA_VIEJA}.json").write_text(
        json.dumps({"vieja": True}), encoding="utf-8"
    )
    filas = rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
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
    rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
    contenido = {p.name: p.read_text(encoding="utf-8") for p in (tmp_path / FACTURA).iterdir()}
    filas = rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
    assert {p.name: p.read_text(encoding="utf-8") for p in (tmp_path / FACTURA).iterdir()} == (
        contenido
    )
    assert {f.estado for f in filas} == {"YA_ESTABA"}


def test_no_pisa_un_archivo_distinto_que_ya_exista(tmp_path: Path) -> None:
    carpeta = _factura(tmp_path / FACTURA)
    (carpeta / f"{FACTURA}.json").write_text("YO YA ESTABA AQUI", encoding="utf-8")
    filas = rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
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
    filas = rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
    assert not any(f.estado == "CHOCA" for f in filas)
    assert any(f.estado == "DUPLICADO_NO_TOCADO" for f in filas)
    assert json.loads((carpeta / f"CUV_{FACTURA}.json").read_text(encoding="utf-8")) == {"bueno": 1}


def test_una_carpeta_sin_nada_que_renombrar_no_es_un_error(tmp_path: Path) -> None:
    (tmp_path / "cualquiera.pdf").write_bytes(b"%PDF-1.4")
    (tmp_path / f"{FACTURA}.zip").write_bytes(b"PK\x03\x04")
    assert rc.planear(tmp_path, CORTO) == []


def test_no_toca_el_zip_de_net22(tmp_path: Path) -> None:
    carpeta = _factura(tmp_path / FACTURA)
    (carpeta / f"{FACTURA}.zip").write_bytes(b"PK\x03\x04")
    (carpeta / "ArchivosAdicionales.zip").write_bytes(b"PK\x03\x04")
    rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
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
    filas = rc.planear(tmp_path, CORTO)
    assert [f.nombre_nuevo for f in filas] == [f"CUV_{FACTURA}.json"]


# ─── Los dos formatos ────────────────────────────────────────────────────────


def test_por_omision_es_lo_que_pidio_yesid() -> None:
    assert rc.nombre_cuv(FACTURA, CORTO) == f"CUV_{FACTURA}.json"
    assert rc.nombre_rips(FACTURA, CORTO) == f"{FACTURA}.json"
    assert CORTO.con_zip is False


def test_con_el_nit_queda_como_los_envios_ya_radicados() -> None:
    """`ENV-225060-OK` del share trae `CUV_900006037_HUS487523.json` y
    `Rips_HUS487523.json` (tools/README_radicar_facturacion.md)."""
    o = rc.Opciones(con_nit=True, con_prefijo_rips=True)
    assert rc.nombre_cuv("HUS487523", o) == "CUV_900006037_HUS487523.json"
    assert rc.nombre_rips("HUS487523", o) == "Rips_HUS487523.json"


def test_las_dos_opciones_son_independientes() -> None:
    """El NIT y el prefijo del RIPS se marcan por separado: una entidad puede
    pedir el CUV con NIT y el RIPS pelado."""
    solo_nit = rc.Opciones(con_nit=True)
    assert rc.nombre_cuv(FACTURA, solo_nit) == f"CUV_900006037_{FACTURA}.json"
    assert rc.nombre_rips(FACTURA, solo_nit) == f"{FACTURA}.json"
    solo_prefijo = rc.Opciones(con_prefijo_rips=True)
    assert rc.nombre_cuv(FACTURA, solo_prefijo) == f"CUV_{FACTURA}.json"
    assert rc.nombre_rips(FACTURA, solo_prefijo) == f"Rips_{FACTURA}.json"


def test_el_nit_del_prestador_se_puede_cambiar() -> None:
    o = rc.Opciones(con_nit=True, nit="900226715")
    assert rc.nombre_cuv(FACTURA, o) == f"CUV_900226715_{FACTURA}.json"


def test_las_opciones_se_dicen_en_pantalla() -> None:
    """Para que en el informe quede dicho con qué se corrió."""
    assert "SIN el NIT" in CORTO.como_se_llama()
    assert "SIN ZIP" in CORTO.como_se_llama()
    todo = rc.Opciones(con_nit=True, con_zip=True, con_prefijo_rips=True).como_se_llama()
    assert "CON el NIT" in todo and "CON ZIP" in todo


# ─── La opción del ZIP ───────────────────────────────────────────────────────


def test_el_zip_lleva_los_dos_archivos_de_la_factura(tmp_path: Path) -> None:
    import zipfile

    _factura(tmp_path / FACTURA)
    filas = rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
    zips = rc.empaquetar(filas, copiar_a=None, aplicar=True)
    assert [z.name for z in zips] == [f"{FACTURA}.zip"]
    with zipfile.ZipFile(zips[0]) as z:
        assert sorted(z.namelist()) == [f"CUV_{FACTURA}.json", f"{FACTURA}.json"]


def test_un_zip_por_factura_no_uno_para_todas(tmp_path: Path) -> None:
    for fac in ("HUS111111", "HUS222222"):
        _factura(tmp_path / fac, fac)
    filas = rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
    zips = rc.empaquetar(filas, copiar_a=None, aplicar=True)
    assert sorted(z.name for z in zips) == ["HUS111111.zip", "HUS222222.zip"]


def test_el_zip_no_borra_los_archivos_sueltos(tmp_path: Path) -> None:
    _factura(tmp_path / FACTURA)
    filas = rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
    rc.empaquetar(filas, copiar_a=None, aplicar=True)
    assert (tmp_path / FACTURA / f"{FACTURA}.json").is_file()
    assert (tmp_path / FACTURA / f"CUV_{FACTURA}.json").is_file()


def test_sin_aplicar_el_zip_no_se_escribe(tmp_path: Path) -> None:
    _factura(tmp_path / FACTURA)
    filas = rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=False, copiar_a=None)
    zips = rc.empaquetar(filas, copiar_a=None, aplicar=False)
    assert [z.name for z in zips] == [f"{FACTURA}.zip"]  # dice cuál armaría…
    assert not (tmp_path / FACTURA / f"{FACTURA}.zip").exists()  # …pero no lo arma


def test_una_factura_por_revisar_no_se_empaqueta(tmp_path: Path) -> None:
    """Si el RIPS no se pudo renombrar porque ya había otro archivo con ese
    nombre, la factura NO lleva ZIP.

    Meter ese otro archivo al ZIP la radicaría con el RIPS equivocado: el
    `HUS576137.json` que estaba ahí no es el RIPS. Mejor sin ZIP y dicho en el
    informe, que con un ZIP que parece bueno y no lo es.
    """
    carpeta = _factura(tmp_path / FACTURA)
    (carpeta / f"{FACTURA}.json").write_text("YO YA ESTABA", encoding="utf-8")
    filas = rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
    assert any(f.estado == "CHOCA" for f in filas)
    assert rc.empaquetar(filas, copiar_a=None, aplicar=True) == []
    assert not (carpeta / f"{FACTURA}.zip").exists()


def test_la_factura_sana_de_al_lado_si_se_empaqueta(tmp_path: Path) -> None:
    """Un problema en una factura no deja sin ZIP a las demás."""
    mala = _factura(tmp_path / "HUS111111", "HUS111111")
    (mala / "HUS111111.json").write_text("YO YA ESTABA", encoding="utf-8")
    _factura(tmp_path / "HUS222222", "HUS222222")
    filas = rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
    assert [z.name for z in rc.empaquetar(filas, copiar_a=None, aplicar=True)] == ["HUS222222.zip"]


def test_con_copiar_a_el_zip_queda_en_el_destino(tmp_path: Path) -> None:
    _factura(tmp_path / "origen" / FACTURA)
    copias = tmp_path / "copias"
    filas = rc.ejecutar(rc.planear(tmp_path / "origen", CORTO), aplicar=True, copiar_a=copias)
    zips = rc.empaquetar(filas, copiar_a=copias, aplicar=True)
    assert zips == [copias / f"{FACTURA}.zip"]
    assert (copias / f"{FACTURA}.zip").is_file()


def test_las_dos_opciones_desde_la_linea_de_comandos(tmp_path: Path) -> None:
    """`--nit si --zip si`, que es lo que Yesid pidió poder marcar."""
    _factura(tmp_path / FACTURA)
    codigo = rc.main(
        [
            str(tmp_path),
            "--aplicar",
            "--nit",
            "si",
            "--zip",
            "si",
            "--informe",
            str(tmp_path / "i.csv"),
        ]
    )
    assert codigo == 0
    assert (tmp_path / FACTURA / f"CUV_900006037_{FACTURA}.json").is_file()
    assert (tmp_path / FACTURA / f"{FACTURA}.zip").is_file()


# ─── El informe y la salida ──────────────────────────────────────────────────


def test_el_informe_trae_un_renglon_por_archivo(tmp_path: Path) -> None:
    _factura(tmp_path / FACTURA)
    filas = rc.ejecutar(rc.planear(tmp_path, CORTO), aplicar=True, copiar_a=None)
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


# ─── El bot de doble clic ────────────────────────────────────────────────────

CMD = Path(__file__).resolve().parents[2] / "tools" / "RENOMBRAR_RIPS_CUV.cmd"


def _cmd() -> str:
    return CMD.read_bytes().decode("utf-8")


def test_el_doble_clic_existe() -> None:
    assert CMD.is_file()


def test_conserva_los_finales_de_linea_de_windows() -> None:
    """Un .cmd con finales de línea de Unix cierra la ventana sin hacer nada."""
    crudo = CMD.read_bytes()
    assert crudo.count(b"\n") == crudo.count(b"\r\n")


def test_encuentra_el_py_en_una_carpeta_suelta() -> None:
    """Yesid lo corre fuera del repositorio, al lado del .py.

    La primera versión hacía `cd /d "%~dp0\\.."` y llamaba a
    `tools\\renombrar_rips_cuv.py`: solo funcionaba dentro del repositorio.
    """
    texto = _cmd()
    assert 'set "BOT=%~dp0renombrar_rips_cuv.py"' in texto
    assert "%~dp0tools\\renombrar_rips_cuv.py" in texto


def test_instala_python_sin_pedir_administrador() -> None:
    """Lo pidió Yesid: «que cuando le den doble clic de una vez instale todo».

    Tiene que instalarse SOLO para el usuario: así Windows no pide elevación.
    """
    texto = _cmd()
    assert "InstallAllUsers=0" in texto, "instalaría para todo el equipo y pediría administrador"
    assert "PrependPath=1" in texto, "sin esto Python queda instalado pero no se encuentra"
    assert "winget install" in texto, "no intenta primero con winget"
    assert "python.org" in texto
    assert "where python" in texto


def test_dice_con_que_permisos_se_corre() -> None:
    """Regla del repo: nunca «doble clic» a secas si hace falta más."""
    bajo = _cmd().lower()
    assert "sesion normal" in bajo
    assert "administrador" in bajo


def test_avisa_si_la_red_bloquea_la_descarga() -> None:
    """En el hospital la red puede bloquear python.org: no se queda callado."""
    bajo = _cmd().lower()
    assert "bloquee la descarga" in bajo or "bloquea la descarga" in bajo


def test_pregunta_las_dos_opciones() -> None:
    texto = _cmd()
    assert "El CUV lleva el NIT?" in texto
    assert "Deja un ZIP por factura?" in texto
    assert "--nit %FNIT% --zip %FZIP%" in texto


def test_obliga_al_simulacro_antes_de_aplicar() -> None:
    texto = _cmd()
    assert texto.index("PASO 1 de 2 - SIMULACRO") < texto.index("PASO 2 de 2")
    assert 'if /i not "%APLICAR%"=="SI"' in texto, "aplicaría sin preguntar"


def test_avisa_que_los_archivos_son_de_facturacion() -> None:
    """Renombrar en net22 les cambia los nombres a Facturación, no a Cartera."""
    texto = _cmd()
    assert "net22" in texto
    assert "--copiar-a" in texto


def test_el_doble_clic_no_trae_usuarios_ni_contrasenas() -> None:
    bajo = _cmd().lower()
    for palabra in ("password", "contrasena", "contraseña", "clave="):
        assert palabra not in bajo
