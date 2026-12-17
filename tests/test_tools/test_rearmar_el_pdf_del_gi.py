"""tools/rearmar_el_pdf_del_gi.py — el PDF de un GI, otra vez, con su carátula al día.

17-12-2026, GI-33-5881-2026: su carátula decía «2 facturas, 77 folios» y su resumen traía
3. La tercera era la HUS0000585876 de FOMAG, que había pasado al GI-33-5883-2026 con
`corregir_el_gi.py` y cuya observación nombra el 5881. La herramienta vuelve a armar el
PDF con lo que ya está en SOPORTES, sin tocar los archivos.
"""

from __future__ import annotations

import pytest

import app.models.db  # noqa: F401 — las tablas, antes de crear la base de la prueba
from tests.test_tools import test_corregir_el_gi as _c
from tests.test_tools.test_corregir_el_gi import BUENO, MALO, _glosa, _radicar_en_la_carpeta, _texto
from tools import rearmar_el_pdf_del_gi as rp

# La misma base de las pruebas de `corregir_el_gi.py`.
db = _c.db


def _el_dia_del_5881(db, raiz):
    """Como quedó el 17-12: la 583503 y la 582761 con el 5881 y sus archivos en la carpeta,
    y la 585876 ya pasada al 5883, con la nota que nombra el 5881."""
    _glosa(db, "HUS0000583503", "DISPENSARIO MEDICO BUCARAMANGA", MALO, "Radicada por el robot.")
    _glosa(db, "HUS0000582761", "DISPENSARIO MEDICO BUCARAMANGA", MALO, "Radicada por el robot.")
    _glosa(
        db,
        "HUS0000585876",
        "FIDUCIARIA LA PREVISORA",
        BUENO,
        f"Radicada por el robot. GI corregido el 17-12-2026: la ventana tenía el {MALO}.",
    )
    _radicar_en_la_carpeta(raiz, MALO, "HUS0000583503")
    _radicar_en_la_carpeta(raiz, MALO, "HUS0000582761")
    _radicar_en_la_carpeta(raiz, BUENO, "HUS0000585876")


def test_sin_aplicar_solo_dice_lo_que_hay(db, tmp_path):
    _el_dia_del_5881(db, tmp_path)
    antes = sorted(p.name for p in (tmp_path / MALO).rglob("*"))
    h = rp.rearmar(db, MALO, raiz=tmp_path)
    assert h.aplicado is False
    assert h.facturas == ["HUS0000582761", "HUS0000583503"], "Sin la 585876 de FOMAG."
    assert len(h.soportes) == 4
    assert sorted(p.name for p in (tmp_path / MALO).rglob("*")) == antes


def test_con_aplicar_la_caratula_queda_con_las_dos_del_gi(db, tmp_path):
    _el_dia_del_5881(db, tmp_path)
    soportes = sorted(p.name for p in (tmp_path / MALO / "SOPORTES").iterdir())
    h = rp.rearmar(db, MALO, aplicar=True, raiz=tmp_path)
    assert h.aplicado is True and h.pdf.endswith(f"{MALO}.pdf") and h.hojas > 0
    texto = _texto(tmp_path / MALO / f"{MALO}.pdf")
    assert "HUS0000582761" in texto and "HUS0000583503" in texto
    assert "HUS0000585876" not in texto
    assert "LA PREVISORA" not in texto
    # Los archivos no se tocan.
    assert sorted(p.name for p in (tmp_path / MALO / "SOPORTES").iterdir()) == soportes


def test_el_pdf_anterior_se_aparta_sin_borrarse(db, tmp_path):
    _el_dia_del_5881(db, tmp_path)
    rp.rearmar(db, MALO, aplicar=True, raiz=tmp_path)
    h = rp.rearmar(db, MALO, aplicar=True, raiz=tmp_path)
    assert h.apartado and "(anterior" in h.apartado
    assert any("(anterior" in p.name for p in (tmp_path / MALO).iterdir())


@pytest.mark.parametrize(
    "gi,dice",
    [
        ("33-5881", "no tiene la forma de un GI"),
        ("GI-33-9999-2026", "no hay ninguna factura radicada con el GI-33-9999-2026"),
    ],
)
def test_lo_que_no_se_puede(db, tmp_path, gi, dice):
    _el_dia_del_5881(db, tmp_path)
    with pytest.raises(ValueError) as e:
        rp.rearmar(db, gi, raiz=tmp_path)
    assert dice in str(e.value)


def test_sin_carpeta_lo_dice(db, tmp_path):
    _glosa(db, "HUS0000583503", "DISPENSARIO MEDICO BUCARAMANGA", MALO, "Radicada.")
    with pytest.raises(ValueError) as e:
        rp.rearmar(db, MALO, raiz=tmp_path)
    assert "No está la carpeta" in str(e.value)
