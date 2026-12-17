"""La carpeta de un GI o un GR, armada y dejada en su ruta de Z: (pasos 7 y 9).

Yesid, 13-11-2026: «alistamos la carpeta GI que contenga y la dejamos en la ruta
correspondiente» y «se arma la carpeta de GR y se deja en su respectiva ruta».
Hasta ese día no había botón: `armar_gi_notificacion.py` arma solo GI de
Dispensario y COOSALUD y no lo deja en Z:, y lo del 11-11 (GI-33-5679 de MUTUAL)
quedó en un programa del chat. Las reglas son las de OT-10.

Todo pasa en carpetas armadas aquí: Descargas, Documentos y la ruta de Z:.
"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

import openpyxl
import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import carpeta_gi_gr as bot  # noqa: E402

GI = "GI-33-5679-2026"
GR = "GR-19-2236-2026"


def _pdf(ruta: Path, contenido: str) -> Path:
    """Un PDF de verdad, de una hoja, con el contenido escrito. Siempre igual byte por
    byte para el mismo contenido (`invariant=1`), porque se comparan huellas. Desde
    G-53 (23-11-2026) el robot abre los trámites para unirlos en <GI>_SOPORTES.pdf:
    un archivo que solo empieza por «%PDF» ya no sirve de trámite de prueba."""
    from reportlab.pdfgen import canvas

    ruta.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(ruta), invariant=1)
    c.drawString(72, 720, contenido)
    c.showPage()
    c.save()
    return ruta


def _huella(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


@pytest.fixture
def pc(tmp_path):
    """Descargas con los trámites del DGH, Documentos vacío y la ruta de Z:."""
    descargas = tmp_path / "Downloads"
    documentos = tmp_path / "Documents"
    documentos.mkdir()
    _pdf(descargas / "HUS0000554729.pdf", "tramite 554729")
    _pdf(descargas / "HUS0000555612.pdf", "tramite 555612")
    oficio = descargas / f"{GI}.docx"
    oficio.write_bytes(b"PK oficio de prueba")
    z = tmp_path / "Z" / "RESPUESTA GLOSAS (GI-GR-DEV)"
    (z / "10. OCTUBRE" / "MUTUAL SER" / "RESPUESTA GLOSA INICIAL").mkdir(parents=True)
    (z / "10. OCTUBRE" / "SANITAS" / "GLOSA RESPUESTA RATIFICADA").mkdir(parents=True)
    (z / "11. NOVIEMBRE" / "MUTUAL SER" / "RESPUESTA GLOSA INICIAL").mkdir(parents=True)
    (z / "11. NOVIEMBRE" / "FAMISANAR").mkdir(parents=True)
    return {"descargas": descargas, "documentos": documentos, "z": z, "oficio": oficio}


def _correr(pc, *extra: str) -> int:
    return bot.main(
        [
            "--carpeta-local",
            str(pc["documentos"]),
            "--buscar-en",
            str(pc["descargas"]),
            "--raiz-z",
            str(pc["z"]),
            "--mes",
            "11",
            *extra,
        ]
    )


def test_arma_soportes_con_el_nombre_corto_y_el_oficio(pc):
    codigo = _correr(
        pc,
        "--consecutivo", GI, "--entidad", "MUTUAL SER",
        "--facturas", "HUS0000554729", "HUS0000555612",
        "--oficio", str(pc["oficio"]),
    )  # fmt: skip
    carpeta = pc["documentos"] / GI
    assert codigo == 0
    assert sorted(p.name for p in (carpeta / "SOPORTES").iterdir()) == [
        "HUS554729.pdf",
        "HUS555612.pdf",
    ]
    assert (carpeta / f"{GI}.docx").is_file()
    armado = (carpeta / f"ARMADO {GI}.txt").read_text(encoding="utf-8-sig")
    assert "HUS554729.pdf: de " in armado and "LISTO." in armado


def test_el_tramite_que_no_se_halla_se_dice_y_sale_con_1(pc, capsys):
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "MUTUAL SER", "--facturas", "HUS0000569939"
    )
    assert codigo == 1
    assert "HUS569939.pdf: NO SE HALLO el tramite del DGH" in capsys.readouterr().out


def test_dos_pdf_iguales_no_son_duda(pc):
    _pdf(pc["descargas"] / "otra" / "HUS554729.pdf", "tramite 554729")
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "MUTUAL SER", "--facturas", "HUS0000554729"
    )
    assert codigo == 0


def test_dos_pdf_distintos_manda_la_carpeta_que_trae_mas_facturas(pc):
    # Descargas se queda solo con la 555612: así la del lote trae más facturas.
    (pc["descargas"] / "HUS0000554729.pdf").unlink()
    lote = pc["descargas"] / "lote"
    _pdf(lote / "HUS0000554729.pdf", "tramite 554729 version del lote")
    _pdf(lote / "HUS0000555612.pdf", "tramite 555612")
    _pdf(pc["descargas"] / "suelto" / "HUS0000554729.pdf", "otra version suelta")
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "MUTUAL SER",
        "--facturas", "HUS0000554729", "HUS0000555612",
        "--buscar-en", str(lote), "--buscar-en", str(pc["descargas"] / "suelto"),
    )  # fmt: skip
    assert codigo == 0
    copiado = pc["documentos"] / GI / "SOPORTES" / "HUS554729.pdf"
    assert "version del lote" in _texto(copiado)[0]


def test_si_no_hay_como_saber_no_escoge(pc, capsys):
    _pdf(pc["descargas"] / "a" / "HUS0000569939.pdf", "una")
    _pdf(pc["descargas"] / "b" / "HUS0000569939.pdf", "otra")
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "MUTUAL SER", "--facturas", "HUS0000569939"
    )
    assert codigo == 1
    assert "NO SE ESCOGIO, hay 2 PDF distintos" in capsys.readouterr().out
    assert not (pc["documentos"] / GI / "SOPORTES" / "HUS569939.pdf").exists()


def test_el_ensayo_no_escribe_nada(pc):
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "MUTUAL SER",
        "--facturas", "HUS0000554729", "--copiar", "--ensayo",
    )  # fmt: skip
    assert codigo == 0
    assert not (pc["documentos"] / GI).exists()
    assert not list(
        (pc["z"] / "11. NOVIEMBRE" / "MUTUAL SER" / "RESPUESTA GLOSA INICIAL").iterdir()
    )


def test_copiar_deja_el_gi_en_la_subcarpeta_que_la_entidad_ya_usa(pc, capsys):
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "mutual ser",
        "--facturas", "HUS0000554729", "HUS0000555612",
        "--oficio", str(pc["oficio"]), "--copiar",
    )  # fmt: skip
    destino = pc["z"] / "11. NOVIEMBRE" / "MUTUAL SER" / "RESPUESTA GLOSA INICIAL" / GI
    assert codigo == 0
    assert sorted(p.name for p in (destino / "SOPORTES").iterdir()) == [
        "HUS554729.pdf",
        "HUS555612.pdf",
    ]
    assert (destino / f"{GI}.docx").is_file()
    assert not (destino / f"ARMADO {GI}.txt").exists()
    assert "YA ESTA COMPLETO EN Z:" in capsys.readouterr().out


def test_sin_subcarpeta_si_la_entidad_no_la_usa(pc):
    codigo = _correr(
        pc, "--consecutivo", "GI-33-5678-2026", "--entidad", "FAMISANAR",
        "--facturas", "HUS0000554729", "--copiar",
    )  # fmt: skip
    assert codigo == 0
    assert (pc["z"] / "11. NOVIEMBRE" / "FAMISANAR" / "GI-33-5678-2026" / "SOPORTES").is_dir()


def test_el_gr_usa_la_subcarpeta_de_ratificadas_si_la_entidad_la_uso_otro_mes(pc, capsys):
    _pdf(pc["descargas"] / "HUS0000552338.pdf", "tramite 552338")
    codigo = _correr(
        pc, "--consecutivo", GR, "--entidad", "SANITAS", "--facturas", "HUS552338", "--copiar"
    )
    destino = pc["z"] / "11. NOVIEMBRE" / "SANITAS" / "GLOSA RESPUESTA RATIFICADA" / GR
    assert codigo == 0
    assert (destino / "SOPORTES" / "HUS552338.pdf").is_file()
    assert (
        "La entidad no tiene carpeta en 11. NOVIEMBRE: se crea «SANITAS»" in capsys.readouterr().out
    )


def test_si_hay_una_carpeta_parecida_no_crea_otra(pc, capsys):
    """«NUEVA EPS» contra «NUEVA EPS S.A.»: se detiene y muestra la parecida."""
    (pc["z"] / "11. NOVIEMBRE" / "NUEVA EPS S.A.").mkdir()
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "NUEVA EPS",
        "--facturas", "HUS0000554729", "--copiar",
    )  # fmt: skip
    assert codigo == 1
    assert "pero hay «NUEVA EPS S.A.»" in capsys.readouterr().out
    assert not (pc["z"] / "11. NOVIEMBRE" / "NUEVA EPS").exists()


def test_en_z_solo_se_agrega_lo_distinto_no_se_reemplaza(pc, capsys):
    destino = pc["z"] / "11. NOVIEMBRE" / "MUTUAL SER" / "RESPUESTA GLOSA INICIAL" / GI / "SOPORTES"
    viejo = _pdf(destino / "HUS554729.pdf", "lo que ya estaba en Z")
    antes = _huella(viejo)
    codigo = _correr(
        pc,
        "--consecutivo",
        GI,
        "--entidad",
        "MUTUAL SER",
        "--facturas",
        "HUS0000554729",
        "--copiar",
    )
    assert codigo == 1
    assert _huella(viejo) == antes
    assert "YA EXISTE DISTINTO en Z:; no se reemplazo" in capsys.readouterr().out


def test_sin_la_carpeta_del_mes_no_la_inventa(pc, capsys):
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "MUTUAL SER",
        "--facturas", "HUS0000554729", "--copiar", "--mes", "12",
    )  # fmt: skip
    assert codigo == 1
    assert "no esta la carpeta de DICIEMBRE" in capsys.readouterr().out
    assert not any("DICIEMBRE" in p.name for p in pc["z"].iterdir())


def _control(ruta: Path) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    encabezado = ["RESPONSABLE", "EMPRESA", "NUMERO DE FACTURA"] + [f"C{i}" for i in range(4, 20)]
    encabezado.append("CONSECUTIVO GI")  # columna T
    ws.append(encabezado)
    for resp, fac, cons in [
        ("YESID", "HUS0000554729", None),
        ("YESID", "HUS0000555612", "GI-33-5000-2026"),
        ("KAREN ORTIZ", "HUS0000569939", None),
        ("YESID", "HUS0000999999", None),
    ]:
        ws.append([resp, "MUTUAL SER", fac] + [None] * 16 + [cons])
    r = wb.create_sheet("RATIFICADA")
    r.append(
        ["RESPONSABLE", "EMPRESA", "NUMERO DE FACTURA"]
        + [f"C{i}" for i in range(4, 12)]
        + ["CONSECUTIVO GR"]
    )
    r.append(["YESID", "SANITAS", "HUS0000552338"] + [None] * 8 + [None])
    wb.save(ruta)
    return ruta


def test_el_control_se_llena_en_una_copia_y_solo_lo_suyo(pc, capsys):
    control = _control(pc["documentos"] / "10 OCTUBRE.xlsx")
    antes = _huella(control)
    _pdf(pc["descargas"] / "HUS0000569939.pdf", "tramite 569939")
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "MUTUAL SER",
        "--facturas", "HUS0000554729", "HUS0000555612", "HUS0000569939",
        "--control", str(control),
    )  # fmt: skip
    salida = capsys.readouterr().out
    assert codigo == 0
    assert _huella(control) == antes
    copia = openpyxl.load_workbook(pc["documentos"] / f"10 OCTUBRE_{GI}.xlsx")["INICIAL"]
    gi = {copia.cell(r, 3).value: copia.cell(r, 20).value for r in range(2, 6)}
    assert gi == {
        "HUS0000554729": GI,
        "HUS0000555612": "GI-33-5000-2026",
        "HUS0000569939": None,
        "HUS0000999999": None,
    }
    assert "1 fila(s) llenadas" in salida
    assert "1 ya tenian algo en el consecutivo" in salida
    assert "1 son de otro responsable" in salida


def test_lo_que_otro_ya_lleno_se_queda_y_el_informe_dice_cual(pc, capsys):
    """P-197 (Yesid, 09-12-2026, G-73): «Se quedan con el GI-19-5650-2026. No se
    sobrescribe lo que otro ya llenó». Como las tres de MUTUAL del control de octubre:
    a nombre de KAREN ORTIZ y ya con el GI-19-5650-2026. Ni esas ni una suya que ya
    trae otro consecutivo se tocan, y el informe dice cuáles son y qué traen."""
    ruta = pc["documentos"] / "10 OCTUBRE.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    ws.append(
        ["RESPONSABLE", "EMPRESA", "NUMERO DE FACTURA"]
        + [f"C{i}" for i in range(4, 20)]
        + ["CONSECUTIVO GI"]
    )
    for resp, fac, cons in [
        ("YESID", "HUS0000554729", None),
        ("KAREN ORTIZ", "HUS0000572027", "GI-19-5650-2026"),
        ("KAREN ORTIZ", "HUS0000569939", None),
        ("YESID", "HUS0000555612", "GI-33-5000-2026"),
    ]:
        ws.append([resp, "MUTUAL SER", fac] + [None] * 16 + [cons])
    wb.save(ruta)
    for fac in ("572027", "569939"):
        _pdf(pc["descargas"] / f"HUS0000{fac}.pdf", f"tramite {fac}")
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "MUTUAL SER",
        "--facturas", "HUS0000554729", "HUS0000572027", "HUS0000569939", "HUS0000555612",
        "--control", str(ruta),
    )  # fmt: skip
    salida = capsys.readouterr().out
    assert codigo == 0
    copia = openpyxl.load_workbook(pc["documentos"] / f"10 OCTUBRE_{GI}.xlsx")["INICIAL"]
    gi = {copia.cell(r, 3).value: copia.cell(r, 20).value for r in range(2, 6)}
    assert gi == {
        "HUS0000554729": GI,
        "HUS0000572027": "GI-19-5650-2026",
        "HUS0000569939": None,
        "HUS0000555612": "GI-33-5000-2026",
    }
    assert "HUS555612: ya trae GI-33-5000-2026" in salida
    assert "HUS572027: a nombre de KAREN ORTIZ (ya trae GI-19-5650-2026)" in salida
    assert "HUS569939: a nombre de KAREN ORTIZ\n" in salida


def test_el_gr_va_en_la_hoja_ratificada(pc):
    control = _control(pc["documentos"] / "10 OCTUBRE.xlsx")
    _pdf(pc["descargas"] / "HUS0000552338.pdf", "tramite 552338")
    codigo = _correr(
        pc,
        "--consecutivo",
        GR,
        "--entidad",
        "SANITAS",
        "--facturas",
        "HUS552338",
        "--control",
        str(control),
    )
    assert codigo == 0
    copia = openpyxl.load_workbook(pc["documentos"] / f"10 OCTUBRE_{GR}.xlsx")["RATIFICADA"]
    assert copia.cell(2, 12).value == GR


def test_un_consecutivo_mal_escrito_no_corre(pc):
    with pytest.raises(SystemExit) as e:
        _correr(
            pc, "--consecutivo", "GI 5679", "--entidad", "MUTUAL SER", "--facturas", "HUS0000554729"
        )
    assert e.value.code == 2


# ── 13-11-2026, Yesid: «la ruta Z: es mi ruta pero capaz en otro pc sea diferente» ──
# La carpeta de respuestas se busca por su nombre de red (G-10) y, si no responde,
# por la Z:. En otro PC, la carpeta se arma en los Documentos de quien corre el bot.


@pytest.fixture
def red_y_z(tmp_path, monkeypatch):
    """Dos «carpetas compartidas» armadas aquí: la del nombre de red y la de la Z:.

    La parte de adentro se acorta para no pasar el largo de ruta de Windows; la
    real se comprueba aparte, contra la que lee el motor."""
    red, z = tmp_path / "red", tmp_path / "zeta"
    monkeypatch.setattr(bot, "_RESPUESTAS", os.sep + "RESP{anio}")
    monkeypatch.setattr(
        bot,
        "RAICES_Z",
        (
            ("por la letra Z: de este PC", str(z)),
            ("por el nombre de red en su forma larga, que sirve en cualquier PC", str(red)),
        ),
    )
    return red / "RESP2026", z / "RESP2026"


def _correr_sin_ruta(pc, *extra: str) -> int:
    return bot.main(
        [
            "--carpeta-local", str(pc["documentos"]), "--buscar-en", str(pc["descargas"]),
            "--mes", "11", "--anio", "2026",
            "--consecutivo", GI, "--entidad", "MUTUAL SER", "--facturas", "HUS0000554729",
            *extra,
        ]
    )  # fmt: skip


def test_la_ruta_de_red_es_la_misma_que_lee_el_motor():
    from app.services.respuestas_glosa_enviadas import BASE_POR_DEFECTO, FORMAS, ruta_larga

    (_, z), (_, red) = bot.RAICES_Z
    assert z == "Z:"
    # P-12 (G-73): la de red va en su forma larga, como la abre el motor.
    assert red == "\\\\?\\UNC\\Prime\\servidor_cartera_glosas"
    assert red + bot._RESPUESTAS.format(anio=2026) == ruta_larga(
        BASE_POR_DEFECTO + "\\2026\\" + "\\".join(FORMAS[0]), es_windows=True
    )


def test_va_primero_por_la_z(pc, red_y_z, capsys):
    """P-12 (Yesid, 09-12-2026, G-73): «los bots entran por Z:\\ (o por \\\\?\\UNC\\ si
    no está la letra)». Con la Z:, la ruta del pantallazo más hondo de un GI de
    octubre queda en 232 letras; con \\\\Prime\\... llegaba a 261 y Windows no la ve."""
    red, z = red_y_z
    for raiz in (red, z):
        (raiz / "11. NOVIEMBRE" / "MUTUAL SER").mkdir(parents=True)
    assert _correr_sin_ruta(pc, "--copiar") == 0
    assert (z / "11. NOVIEMBRE" / "MUTUAL SER" / GI / "SOPORTES" / "HUS554729.pdf").is_file()
    assert not (red / "11. NOVIEMBRE" / "MUTUAL SER" / GI).exists()
    assert "por la letra Z: de este PC" in capsys.readouterr().out


def test_sin_la_z_va_por_el_nombre_de_red_en_su_forma_larga(pc, red_y_z, capsys):
    red, z = red_y_z
    (red / "11. NOVIEMBRE" / "MUTUAL SER").mkdir(parents=True)
    assert _correr_sin_ruta(pc, "--copiar") == 0
    assert (red / "11. NOVIEMBRE" / "MUTUAL SER" / GI / "SOPORTES" / "HUS554729.pdf").is_file()
    assert not z.exists()
    assert "por el nombre de red en su forma larga" in capsys.readouterr().out


def test_la_carpeta_escrita_por_el_nombre_de_red_se_lee_larga(pc, monkeypatch):
    """--raiz-z «\\\\Prime\\...» también va larga: si no, se vuelve a cortar en las 259
    letras (P-12). Aquí no es Windows: se le pide al bot que haga como si lo fuera."""
    import armar_gi_notificacion as gi

    vistas = []

    def ruta_en_z(raiz_z, *a, **k):
        vistas.append(str(raiz_z))
        raise bot.Problema("solo se mira por dónde entró")

    monkeypatch.setattr(bot, "forma_larga", lambda r: gi.forma_larga(r, es_windows=True))
    monkeypatch.setattr(bot, "ruta_en_z", ruta_en_z)
    _correr_sin_ruta(pc, "--copiar", "--raiz-z", "\\\\Prime\\servidor_cartera_glosas\\R")
    assert vistas == ["\\\\?\\UNC\\Prime\\servidor_cartera_glosas\\R"]


def test_sin_ninguna_de_las_dos_lo_dice_y_no_crea_nada(pc, red_y_z, capsys):
    red, z = red_y_z
    assert _correr_sin_ruta(pc, "--copiar") == 1
    salida = capsys.readouterr().out
    assert "No se encontro la carpeta de respuestas de 2026" in salida
    assert "«Carpeta de respuestas en este PC»" in salida
    assert not red.parent.exists() and not z.parent.exists()


def _sin_las_de_cartera(monkeypatch, base: Path) -> None:
    monkeypatch.setattr(bot, "LOCAL_DEFECTO", base / "no-existe" / "Documents")
    monkeypatch.setattr(
        bot, "BUSCAR_DEFECTO", (base / "no-existe" / "Downloads", base / "no-existe" / "Documents")
    )


def _casa(monkeypatch, casa: Path) -> None:
    # Path.home() lee HOME en Linux y USERPROFILE en Windows.
    monkeypatch.setenv("HOME", str(casa))
    monkeypatch.setenv("USERPROFILE", str(casa))


def _correr_sin_carpetas() -> int:
    return bot.main(
        ["--mes", "11", "--anio", "2026",
         "--consecutivo", GI, "--entidad", "MUTUAL SER", "--facturas", "HUS0000554729"]
    )  # fmt: skip


def test_en_otro_pc_arma_en_sus_documentos_con_lo_de_sus_descargas(tmp_path, monkeypatch):
    casa = tmp_path / "casa"
    _pdf(casa / "Downloads" / "HUS0000554729.pdf", "tramite 554729")
    (casa / "Documents").mkdir()
    _sin_las_de_cartera(monkeypatch, tmp_path)
    _casa(monkeypatch, casa)
    assert _correr_sin_carpetas() == 0
    assert (casa / "Documents" / GI / "SOPORTES" / "HUS554729.pdf").is_file()


def test_en_el_pc_de_cartera_sigue_con_sus_carpetas_de_siempre(tmp_path, monkeypatch):
    cartera = tmp_path / "USUARIO CARTERA"
    _pdf(cartera / "Downloads" / "HUS0000554729.pdf", "tramite de cartera")
    (cartera / "Documents").mkdir()
    casa = tmp_path / "casa"
    _pdf(casa / "Downloads" / "HUS0000554729.pdf", "otro PDF en la casa")
    (casa / "Documents").mkdir()
    monkeypatch.setattr(bot, "LOCAL_DEFECTO", cartera / "Documents")
    monkeypatch.setattr(bot, "BUSCAR_DEFECTO", (cartera / "Downloads", cartera / "Documents"))
    _casa(monkeypatch, casa)
    # Sin duda entre los dos PDF: la casa ni se mira.
    assert _correr_sin_carpetas() == 0
    copiado = cartera / "Documents" / GI / "SOPORTES" / "HUS554729.pdf"
    assert "tramite de cartera" in _texto(copiado)[0]
    assert not (casa / "Documents" / GI).exists()


def test_sin_documentos_en_el_pc_pide_donde_dejarla(tmp_path, monkeypatch, capsys):
    _sin_las_de_cartera(monkeypatch, tmp_path)
    _casa(monkeypatch, tmp_path / "casa-vacia")
    assert _correr_sin_carpetas() == 1
    assert "«Dónde dejar la carpeta armada»" in capsys.readouterr().out


# ── G-53: el PDF de SOPORTES con el formato del GI-33-5738-2026 ─────────────


def _texto(ruta: Path) -> list[str]:
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    with fitz.open(str(ruta)) as doc:
        return [hoja.get_text() for hoja in doc]


def test_el_gi_trae_sus_soportes_en_un_pdf_con_caratula_y_la_factura_al_pie(pc, capsys):
    """Yesid, 23-11-2026: «que todos los GI que saquemos ya sean por comandos o por el
    motor [...] tenga asi este mismo formato [...] con caractula con numero de factura».
    El nombre, <GI>_SOPORTES.pdf, lo escogió él ese día."""
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "MUTUAL SER",
        "--facturas", "HUS0000555612", "HUS0000554729",
        "--oficio", str(pc["oficio"]),
    )  # fmt: skip
    assert codigo == 0
    pdf = pc["documentos"] / GI / f"{GI}_SOPORTES.pdf"
    hojas = _texto(pdf)
    assert len(hojas) == 3, "la carátula y un folio por trámite"
    assert GI in hojas[0] and "SOPORTES DE LA RESPUESTA A LAS GLOSAS" in hojas[0]
    assert "2 facturas, 2 folios" in hojas[0]
    assert "Cada folio lleva el código del paquete y el número de factura al pie." in hojas[0]
    # En el orden de las facturas pedidas, con su trámite y su pie.
    assert "tramite 555612" in hojas[1] and f"{GI}   ·   HUS555612" in hojas[1]
    assert "Página 1 de 2" in hojas[1]
    assert "tramite 554729" in hojas[2] and f"{GI}   ·   HUS554729" in hojas[2]
    assert "Página 2 de 2" in hojas[2]
    armado = (pc["documentos"] / GI / f"ARMADO {GI}.txt").read_text(encoding="utf-8-sig")
    assert f"{GI}_SOPORTES.pdf: 2 tramites, 2 folios" in armado


def test_el_ensayo_dice_que_lo_armaria_y_no_lo_escribe(pc, capsys):
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "MUTUAL SER",
        "--facturas", "HUS0000554729", "--ensayo",
    )  # fmt: skip
    assert codigo == 0
    assert not (pc["documentos"] / GI).exists()
    assert f"{GI}_SOPORTES.pdf: se armaria con 1 tramites" in capsys.readouterr().out


def test_con_copiar_el_pdf_de_soportes_tambien_llega_a_z(pc):
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "MUTUAL SER",
        "--facturas", "HUS0000554729", "HUS0000555612", "--copiar",
    )  # fmt: skip
    assert codigo == 0
    en_z = pc["z"] / "11. NOVIEMBRE" / "MUTUAL SER" / "RESPUESTA GLOSA INICIAL" / GI
    assert (en_z / f"{GI}_SOPORTES.pdf").is_file()
    assert len(_texto(en_z / f"{GI}_SOPORTES.pdf")) == 3


def test_un_tramite_que_no_abre_se_dice_y_el_resto_queda(pc, capsys):
    (pc["descargas"] / "HUS0000556001.pdf").write_bytes(b"esto no es un PDF")
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "MUTUAL SER",
        "--facturas", "HUS0000554729", "HUS0000556001",
    )  # fmt: skip
    assert codigo == 1, "falta algo: un trámite quedó por fuera"
    salida = capsys.readouterr().out
    assert "HUS556001.pdf: no se pudo abrir" in salida
    assert "quedó por fuera" in salida
    hojas = _texto(pc["documentos"] / GI / f"{GI}_SOPORTES.pdf")
    assert len(hojas) == 2 and "HUS554729" in hojas[1]


def test_si_el_pdf_de_soportes_falla_el_robot_sigue_y_llega_a_z(pc, capsys, monkeypatch):
    """El PDF de SOPORTES es un extra (G-53): si se cae por algo que nadie previó, el
    robot lo dice y sigue. La carpeta del GI se arma igual y llega a Z:."""
    import evidencias_a_pdf

    def falla(*_a, **_k):
        raise RuntimeError("algo que nadie previo")

    monkeypatch.setattr(evidencias_a_pdf, "consolidar_pdfs", falla)
    codigo = _correr(
        pc, "--consecutivo", GI, "--entidad", "MUTUAL SER",
        "--facturas", "HUS0000554729", "--copiar",
    )  # fmt: skip
    assert codigo == 1, "falta algo: el PDF de SOPORTES no se armó"
    assert f"{GI}_SOPORTES.pdf: NO SE ARMO (algo que nadie previo)" in capsys.readouterr().out
    en_z = pc["z"] / "11. NOVIEMBRE" / "MUTUAL SER" / "RESPUESTA GLOSA INICIAL" / GI
    assert (en_z / "SOPORTES" / "HUS554729.pdf").is_file(), "la carpeta llegó a Z: igual"
    assert not (en_z / f"{GI}_SOPORTES.pdf").exists()
