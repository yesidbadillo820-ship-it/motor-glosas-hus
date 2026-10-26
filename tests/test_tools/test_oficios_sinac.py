"""El oficio con el membrete de SINAC: el membrete no se toca, el texto sí entra.

El script vive en la habilidad de Claude (`.claude/skills/oficios-sinac/`), que
se sube igual a claude.ai. Lo pidió Yesid el 26-10-2026: «como dejar configurado
este formato para cada cosa que se pida en el chat de claude salga con este
mismo formato».
"""

from __future__ import annotations

import hashlib
import importlib.util
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
CARPETA = RAIZ / ".claude" / "skills" / "oficios-sinac"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _modulo():
    spec = importlib.util.spec_from_file_location(
        "armar_oficio", CARPETA / "scripts" / "armar_oficio.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ofi = _modulo()

CARTA = """Bucaramanga, 26 de octubre de 2026

Señores
Entidad de prueba & Cía. <S.A.S.>
Bucaramanga

**Asunto:** Respuesta a las glosas

Respetados señores:

Por medio del presente damos respuesta a las glosas, con *cursiva* en medio.

| Factura | Valor |
|---|---|
| HUS0000000001 | $ 1.000 |

- Epicrisis.
1. Primer punto.

Atentamente,

<espacio>

[Nombre de quien firma]
SINAC SC SAS

---

# ANEXO
Segunda hoja.
"""


def _documento(ruta: Path) -> ET.Element:
    with zipfile.ZipFile(ruta) as z:
        return ET.fromstring(z.read("word/document.xml"))


def _texto(elemento: ET.Element) -> str:
    return "".join(t.text or "" for t in elemento.iter(f"{W}t"))


@pytest.fixture()
def oficio(tmp_path):
    return ofi.armar(CARTA, tmp_path / "oficio.docx")


def test_la_skill_trae_su_plantilla_y_sus_instrucciones():
    assert ofi.PLANTILLA.is_file()
    texto = (CARPETA / "SKILL.md").read_text(encoding="utf-8")
    assert texto.startswith("---\nname: oficios-sinac\n")
    descripcion = texto.split("description:", 1)[1].split("\n", 1)[0].strip()
    assert len(descripcion) <= 1024, "claude.ai no acepta descripciones más largas"


def test_el_membrete_queda_identico(oficio):
    """Encabezado, pie, imágenes y estilos: byte por byte los de la plantilla."""
    with zipfile.ZipFile(ofi.PLANTILLA) as a, zipfile.ZipFile(oficio) as b:
        assert a.namelist() == b.namelist()
        distintos = [n for n in a.namelist() if a.read(n) != b.read(n)]
    assert distintos == ["word/document.xml"]


def test_la_plantilla_no_se_modifica(tmp_path):
    antes = hashlib.sha256(ofi.PLANTILLA.read_bytes()).hexdigest()
    ofi.armar(CARTA, tmp_path / "x.docx")
    assert hashlib.sha256(ofi.PLANTILLA.read_bytes()).hexdigest() == antes


def test_el_texto_entra_completo_y_bien_escapado(oficio):
    texto = _texto(_documento(oficio))
    for pedazo in (
        "Bucaramanga, 26 de octubre",
        "Entidad de prueba & Cía. <S.A.S.>",
        "Asunto:",
        "Epicrisis.",
    ):
        assert pedazo in texto
    assert "**" not in texto and "<espacio>" not in texto


def test_la_tabla_y_su_encabezado(oficio):
    doc = _documento(oficio)
    (tabla,) = list(doc.iter(f"{W}tbl"))
    filas = list(tabla.iter(f"{W}tr"))
    assert [_texto(f) for f in filas] == ["FacturaValor", "HUS0000000001$ 1.000"]
    assert filas[0].find(f".//{W}b") is not None, "el encabezado va en negrita"


def test_el_salto_de_hoja_no_deja_una_hoja_en_blanco(oficio):
    doc = _documento(oficio)
    saltos = [p for p in doc.iter(f"{W}p") if p.find(f"./{W}pPr/{W}pageBreakBefore") is not None]
    assert [_texto(p) for p in saltos] == ["ANEXO"]
    assert not list(doc.iter(f"{W}br[@{W}type='page']"))


def test_el_texto_empieza_debajo_del_logo_y_los_demas_margenes_no_cambian(oficio):
    margen = _documento(oficio).find(f".//{W}sectPr/{W}pgMar")
    assert margen.get(f"{W}top") == str(ofi.MARGEN_SUPERIOR_TWIPS)
    for lado, valor in (("left", "1701"), ("right", "1701"), ("bottom", "1417"), ("footer", "708")):
        assert margen.get(f"{W}{lado}") == valor


def test_el_encabezado_y_el_pie_siguen_enganchados(oficio):
    sect = _documento(oficio).find(f".//{W}sectPr")
    assert sect.find(f"{W}headerReference") is not None
    assert sect.find(f"{W}footerReference") is not None


def test_todo_el_texto_va_en_bookman_old_style(oficio):
    """Lo pidió Yesid el 26-10-2026. Cuenta cada pedazo de texto: el de las
    viñetas, las tablas, la negrita y la cursiva también."""
    doc = _documento(oficio)
    pedazos = [r for r in doc.iter(f"{W}r") if r.find(f"{W}t") is not None]
    assert pedazos
    for r in pedazos:
        fuente = r.find(f"{W}rPr/{W}rFonts")
        assert fuente is not None, _texto(r)
        assert fuente.get(f"{W}ascii") == "Bookman Old Style", _texto(r)
        assert fuente.get(f"{W}hAnsi") == "Bookman Old Style", _texto(r)


def test_contenido_vacio_es_error(tmp_path):
    with pytest.raises(ofi.OficioInvalido, match="vacío"):
        ofi.armar("  \n\n ", tmp_path / "x.docx")


def test_plantilla_que_no_existe_es_error(tmp_path):
    with pytest.raises(ofi.OficioInvalido, match="plantilla"):
        ofi.armar(CARTA, tmp_path / "x.docx", plantilla=tmp_path / "no-esta.docx")


def test_la_consola_deja_el_archivo(tmp_path, capsys):
    entrada = tmp_path / "contenido.md"
    entrada.write_text(CARTA, encoding="utf-8")
    assert ofi.main([str(entrada), str(tmp_path / "sale" / "oficio.docx")]) == 0
    assert (tmp_path / "sale" / "oficio.docx").is_file()
    assert "Listo" in capsys.readouterr().out
