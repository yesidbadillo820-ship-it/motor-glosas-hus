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


# ─── Las tablas: cada columna mide lo que pide su contenido (04-12-2026) ─────
#
# Antes todas las columnas medían lo mismo. En el informe de pendientes del 04-12-2026,
# con una tabla de cinco columnas, «HUS0000572027» salía partido en dos renglones
# («HUS000057202» / «7»), y en las tablas de dos columnas la del texto largo quedaba
# apretada. Las facturas de abajo son las de ese informe.

FACTURAS = """| Vence | Factura | Entidad | Valor | Cómo se radica |
|---|---|---|---|---|
| 03-12 (vencida) | HUS0000572027 | MUTUAL SER | $ 3.986.934 | Su robot, con el Excel de respuestas |
| 11-12 | HUS0000566059 | Asociación de Cabildos Indígenas | $ 140.500 | A mano, en su portal |
| 15-12 | HUS0000578311 | FAMISANAR | $ 47.875.403 | Correo desde el motor (882 renglones) |
"""

DOS_COLUMNAS = """| Frente | Lo que falta |
|---|---|
| NUEVA EPS | Volver a radicar las 43 facturas de la hoja PENDIENTES del resumen, por $ 24.123.605: 39 de los lotes 718245 y 718393, del 2 de diciembre, y 4 de otros cuatro lotes. |
| Dispensario, HUS0000568991 | Ya quedó radicada en el SIMED el 1 de diciembre. Falta marcarla en la Bandeja con su pantallazo. |
"""

RELLENO = 2 * ofi.MARGEN_CELDA


def _anchos_de(ruta: Path) -> list[list[int]]:
    """El ancho de las columnas de cada tabla del documento, como lo dice su rejilla."""
    return [
        [int(g.get(f"{W}w")) for g in tabla.find(f"{W}tblGrid")]
        for tabla in _documento(ruta).iter(f"{W}tbl")
    ]


def test_un_numero_de_factura_o_un_valor_no_se_parte(tmp_path):
    (anchos,) = _anchos_de(ofi.armar(FACTURAS, tmp_path / "x.docx"))
    assert anchos[1] >= ofi.medida("HUS0000578311") + RELLENO
    assert anchos[3] >= ofi.medida("$ 47.875.403") + RELLENO
    assert sum(anchos) == ofi.ANCHO_UTIL
    # Con holgura: Word no mide exactamente igual que esta cuenta.
    assert anchos[1] >= ofi.medida("HUS0000578311") * 1.05 + RELLENO
    # Con las cinco columnas iguales de antes, el número de factura no cabía.
    assert ofi.ANCHO_UTIL // 5 < ofi.medida("HUS0000578311") + RELLENO


def test_la_columna_del_texto_largo_es_la_mas_ancha(tmp_path):
    (anchos,) = _anchos_de(ofi.armar(DOS_COLUMNAS, tmp_path / "x.docx"))
    assert anchos[1] > 2 * anchos[0]
    assert anchos[0] >= ofi.medida("HUS0000568991") + RELLENO
    assert sum(anchos) == ofi.ANCHO_UTIL


def test_lo_que_cabe_en_un_renglon_se_reparte_en_proporcion():
    anchos = ofi.anchos_de_columnas([["Factura", "Valor"], ["HUS0000000001", "$ 1.000"]], True)
    assert sum(anchos) == ofi.ANCHO_UTIL
    assert anchos[0] > anchos[1] >= ofi.medida("$ 1.000") + RELLENO


def test_si_ni_lo_minimo_cabe_se_reparte_en_proporcion_a_lo_minimo():
    largo = "X" * 60  # una palabra que sola no cabe en media hoja
    anchos = ofi.anchos_de_columnas([[largo, largo, "corto"]])
    assert sum(anchos) == ofi.ANCHO_UTIL
    assert abs(anchos[0] - anchos[1]) <= len(anchos)  # lo del redondeo
    assert anchos[2] < anchos[0] / 5


def test_una_columna_ocupa_todo_y_las_vacias_no_rompen_nada():
    assert ofi.anchos_de_columnas([["cd C:\\motor-glosas\\repo"]]) == [ofi.ANCHO_UTIL]
    anchos = ofi.anchos_de_columnas([["a", "", "b"], ["", "", ""]])
    assert sum(anchos) == ofi.ANCHO_UTIL and all(a >= RELLENO for a in anchos)


def test_la_negrita_y_la_cursiva_no_cuentan_como_letras():
    con_marcas = ofi.anchos_de_columnas([["**HUS0000572027**", "*algo de texto*"]])
    assert con_marcas == ofi.anchos_de_columnas([["HUS0000572027", "algo de texto"]])


def test_la_medida_sigue_a_las_letras():
    # Doce dígitos de 0,62 cada uno, en letra de 10 puntos (200 twips por punto de letra).
    assert ofi.medida("123456789012") == round(12 * 0.62 * 200)
    assert ofi.medida("MMMM") > ofi.medida("mmmm") > ofi.medida("....")
    assert ofi.medida("Valor", negrita=True) > ofi.medida("Valor")
    assert ofi.medida("") == 0


def test_la_tabla_lleva_el_ancho_fijo_en_el_orden_que_pide_word(oficio):
    (tabla,) = list(_documento(oficio).iter(f"{W}tbl"))
    propiedades = tabla.find(f"{W}tblPr")
    assert [h.tag.replace(W, "") for h in propiedades] == [
        "tblW",
        "tblBorders",
        "tblLayout",
        "tblCellMar",
    ]
    assert propiedades.find(f"{W}tblLayout").get(f"{W}type") == "fixed"
    rejilla = [int(g.get(f"{W}w")) for g in tabla.find(f"{W}tblGrid")]
    for fila in tabla.findall(f"{W}tr"):
        celdas = [int(c.find(f"{W}tcPr/{W}tcW").get(f"{W}w")) for c in fila.findall(f"{W}tc")]
        assert celdas == rejilla
    assert sum(rejilla) == int(propiedades.find(f"{W}tblW").get(f"{W}w")) == ofi.ANCHO_UTIL


def test_los_renglones_no_se_parten_y_el_encabezado_se_repite(oficio):
    (tabla,) = list(_documento(oficio).iter(f"{W}tbl"))
    filas = tabla.findall(f"{W}tr")
    assert all(f.find(f"{W}trPr/{W}cantSplit") is not None for f in filas)
    assert [f.find(f"{W}trPr/{W}tblHeader") is not None for f in filas] == [True, False]
    # El encabezado no se queda solo al pie de una hoja: va pegado al primer renglón.
    assert filas[0].find(f".//{W}pPr/{W}keepNext") is not None
    assert filas[1].find(f".//{W}pPr/{W}keepNext") is None


def test_una_tabla_sin_encabezado_no_repite_nada(tmp_path):
    doc = _documento(ofi.armar("| cd C:\\motor-glosas\\repo |\n| dir |\n", tmp_path / "x.docx"))
    (tabla,) = list(doc.iter(f"{W}tbl"))
    assert all(f.find(f"{W}trPr/{W}tblHeader") is None for f in tabla.findall(f"{W}tr"))
    assert all(f.find(f".//{W}keepNext") is None for f in tabla.findall(f"{W}tr"))


def test_los_titulos_y_las_etiquetas_van_pegados_a_lo_que_sigue(tmp_path):
    contenido = (
        "# TÍTULO\n\n## Subtítulo\n\n**Esta semana**\n\n"
        "**Asunto:** Respuesta a las glosas\n\nUn párrafo cualquiera.\n"
    )
    doc = _documento(ofi.armar(contenido, tmp_path / "x.docx"))
    pegados = {
        _texto(p): p.find(f"{W}pPr/{W}keepNext") is not None for p in doc.iter(f"{W}p") if _texto(p)
    }
    assert pegados == {
        "TÍTULO": True,
        "Subtítulo": True,
        "Esta semana": True,
        "Asunto: Respuesta a las glosas": False,
        "Un párrafo cualquiera.": False,
    }


def test_el_titulo_de_una_hoja_nueva_lleva_keepnext_antes_del_salto(oficio):
    """El formato de Word pide keepNext antes de pageBreakBefore. En la carta de prueba,
    «# ANEXO» viene después de «---» y lleva los dos."""
    (anexo,) = [p for p in _documento(oficio).iter(f"{W}p") if _texto(p) == "ANEXO"]
    assert [h.tag.replace(W, "") for h in anexo.find(f"{W}pPr")][:2] == [
        "keepNext",
        "pageBreakBefore",
    ]


def test_un_renglon_muy_largo_si_puede_partirse_entre_dos_hojas(tmp_path):
    """Entero, un renglón de veinte líneas deja un hueco grande al pie de la hoja (se vio
    el 04-12-2026 en el documento del mapa de defensa). Hasta LINEAS_SIN_PARTIR, no se
    parte; con más, Word lo puede partir. El encabezado nunca se parte."""
    largo = "Texto de un artículo que se cita completo en la celda. " * 40
    contenido = (
        f"| Dónde | Lo que dice |\n|---|---|\n| Corto | Una línea. |\n| Largo | {largo.strip()} |\n"
    )
    doc = _documento(ofi.armar(contenido, tmp_path / "x.docx"))
    (tabla,) = list(doc.iter(f"{W}tbl"))
    enteros = [f.find(f"{W}trPr/{W}cantSplit") is not None for f in tabla.findall(f"{W}tr")]
    assert enteros == [True, True, False]
    anchos = [int(g.get(f"{W}w")) for g in tabla.find(f"{W}tblGrid")]
    assert (
        ofi.lineas(largo, anchos[1]) > ofi.LINEAS_SIN_PARTIR >= ofi.lineas("Una línea.", anchos[1])
    )


def test_las_lineas_de_una_celda():
    assert ofi.lineas("", 3000) == 1
    assert ofi.lineas("HUS0000572027", 3000) == 1
    texto = "palabra " * 100
    assert ofi.lineas(texto, 2000) > ofi.lineas(texto, 6000) > 1
    # Catorce dígitos miden 1.736 twips: con la holgura (8 %) no caben en los 1.840 que
    # deja una celda de 2.000 después de sus márgenes, y pasan a dos líneas.
    assert ofi.medida("0" * 14) == 1736
    assert ofi.lineas("0" * 14, 2000) == 2


def test_el_encabezado_nunca_se_parte_aunque_sea_largo(tmp_path):
    titulo = "Una columna con un encabezado larguísimo " * 20
    contenido = f"| {titulo.strip()} | Valor |\n|---|---|\n| HUS0000000001 | $ 1.000 |\n"
    (tabla,) = list(_documento(ofi.armar(contenido, tmp_path / "x.docx")).iter(f"{W}tbl"))
    anchos = [int(g.get(f"{W}w")) for g in tabla.find(f"{W}tblGrid")]
    assert ofi.lineas(titulo, anchos[0], negrita=True) > ofi.LINEAS_SIN_PARTIR
    encabezado = tabla.find(f"{W}tr")
    assert encabezado.find(f"{W}trPr/{W}cantSplit") is not None
    assert encabezado.find(f"{W}trPr/{W}tblHeader") is not None
