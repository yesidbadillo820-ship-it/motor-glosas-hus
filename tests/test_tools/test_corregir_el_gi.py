"""tools/corregir_el_gi.py — la factura radicada con el GI equivocado pasa al bueno.

17-12-2026, HUS0000585876 (FOMAG): la ventana de «Marcar radicada» tenía el
GI-33-5881-2026 (el de la HUS0000583503 del Dispensario) y el robot de Horus la radicó
con ese. El de esta factura es el GI-33-5883-2026. La herramienta la pasa al bueno en el
motor y en la carpeta del GI, sin borrar nada.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

import app.models.db  # noqa: F401 — las tablas, antes de crear la base de la prueba
from app.services import carpeta_del_gi as cg
from tools import corregir_el_gi as cgi

try:
    import pymupdf as fitz  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover
    import fitz  # type: ignore[no-redef]

MALO = "GI-33-5881-2026"
BUENO = "GI-33-5883-2026"
HORA = datetime(2026, 12, 17, 8, 22, 23)


@pytest.fixture
def db():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.database import Base

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _png(tono: int = 200) -> bytes:
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 320, 180), 0)
    pix.clear_with(tono)
    return pix.tobytes("png")


def _pdf(texto: str) -> bytes:
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), texto, fontsize=12)
    datos = doc.tobytes()
    doc.close()
    return datos


def _texto(ruta: Path) -> str:
    doc = fitz.open(str(ruta))
    try:
        return "\n".join(p.get_text() for p in doc)
    finally:
        doc.close()


def _glosa(db, factura: str, eps: str, gi: str, observacion: str = ""):
    from app.core.tz import ahora_utc
    from app.models.db import GlosaRecord

    g = GlosaRecord(
        eps=eps,
        factura=factura,
        codigo_glosa="TA0201",
        valor_objetado=89900,
        etapa="OBJECION",
        estado="RESPONDIDA",
        workflow_state="RADICADA_EN_EPS",
        numero_radicado=gi,
        radicado_observacion=observacion or None,
        creado_en=ahora_utc(),
    )
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _radicar_en_la_carpeta(raiz: Path, gi: str, factura: str) -> None:
    """Como la deja el robot al confirmar el portal: el pantallazo y el PDF de la respuesta.
    Cada factura con su pantallazo: la carpeta no guarda dos veces el mismo archivo."""
    cg.agregar_a_la_carpeta(
        gi,
        factura,
        [
            (f"FOMAG_{factura}_despues.png", _png(100 + int(factura[-3:]) % 150)),
            (f"{factura}.pdf", _pdf(f"RESPUESTA {factura}")),
        ],
        raiz=raiz,
        ahora=HORA,
    )


def test_sin_aplicar_no_cambia_nada(db, tmp_path):
    g = _glosa(db, "HUS0000585876", "FIDUCIARIA LA PREVISORA", MALO, "Radicada por el robot.")
    _radicar_en_la_carpeta(tmp_path, MALO, "HUS0000585876")
    hecho = cgi.corregir(db, "HUS0000585876", MALO, BUENO, raiz=tmp_path)
    assert not hecho.aplicada and len(hecho.archivos) == 2
    db.refresh(g)
    assert g.numero_radicado == MALO
    assert not (tmp_path / BUENO).exists()
    assert len(list((tmp_path / MALO / "SOPORTES").iterdir())) == 2


def test_pasa_la_factura_al_gi_bueno_en_el_motor_y_en_la_carpeta(db, tmp_path):
    """El caso de hoy: la HUS0000585876 era la única de la carpeta del GI equivocado."""
    from app.models.db import AuditLogRecord

    g = _glosa(
        db,
        "HUS0000585876",
        "FIDUCIARIA LA PREVISORA",
        MALO,
        "Radicada por el robot en Horus (FOMAG) el 17/12/2026 a las 08:22.",
    )
    _radicar_en_la_carpeta(tmp_path, MALO, "HUS0000585876")
    hecho = cgi.corregir(
        db,
        "HUS0000585876",
        MALO,
        BUENO,
        aplicar=True,
        raiz=tmp_path,
        nota="GI corregido el 17-12-2026: era el GI-33-5881-2026.",
        ahora=HORA,
    )
    assert hecho.aplicada
    db.refresh(g)
    assert g.numero_radicado == BUENO
    assert g.radicado_observacion.endswith("GI corregido el 17-12-2026: era el GI-33-5881-2026.")
    auditoria = db.query(AuditLogRecord).filter_by(accion="CORREGIR_GI").one()
    assert (auditoria.valor_anterior, auditoria.valor_nuevo) == (MALO, BUENO)
    # Los archivos pasaron, y el PDF del GI bueno lleva su consecutivo.
    nuevos = sorted(p.name for p in (tmp_path / BUENO / "SOPORTES").iterdir())
    assert len(nuevos) == 2 and all(n.startswith("HUS585876_") for n in nuevos)
    pdf = tmp_path / BUENO / f"{BUENO}.pdf"
    assert pdf.is_file() and BUENO in _texto(pdf) and MALO not in _texto(pdf)
    # En la del GI equivocado no queda nada de esta factura, y su PDF se apartó.
    assert list((tmp_path / MALO / "SOPORTES").iterdir()) == []
    assert not (tmp_path / MALO / f"{MALO}.pdf").exists()
    assert (tmp_path / MALO / f"{MALO} (anterior 20261217 082223).pdf").is_file()


def test_si_el_gi_equivocado_tiene_otra_factura_su_pdf_queda_sin_esta(db, tmp_path):
    """Si la HUS0000583503 del Dispensario se radicó con el GI-33-5881-2026 antes de
    correr la herramienta, la carpeta lleva las dos: la de FOMAG sale, la del Dispensario
    se queda y el PDF del 5881 se vuelve a armar solo con ella."""
    _glosa(db, "HUS0000585876", "FIDUCIARIA LA PREVISORA", MALO)
    _glosa(db, "HUS0000583503", "DISPENSARIO MEDICO BUCARAMANGA", MALO)
    _radicar_en_la_carpeta(tmp_path, MALO, "HUS0000585876")
    _radicar_en_la_carpeta(tmp_path, MALO, "HUS0000583503")
    hecho = cgi.corregir(db, "HUS0000585876", MALO, BUENO, aplicar=True, raiz=tmp_path)
    assert len(hecho.archivos) == 2 and len(hecho.quedan_en_la_vieja) == 2
    quedan = sorted(p.name for p in (tmp_path / MALO / "SOPORTES").iterdir())
    assert all(n.startswith("HUS583503_") for n in quedan)
    viejo = _texto(tmp_path / MALO / f"{MALO}.pdf")
    assert "HUS583503" in viejo and "HUS585876" not in viejo
    nuevo = _texto(tmp_path / BUENO / f"{BUENO}.pdf")
    assert "HUS585876" in nuevo and "HUS583503" not in nuevo


def test_no_pisa_un_archivo_que_ya_esta_en_la_carpeta_buena(db, tmp_path):
    _glosa(db, "HUS0000585876", "FIDUCIARIA LA PREVISORA", MALO)
    _radicar_en_la_carpeta(tmp_path, MALO, "HUS0000585876")
    nombre = next((tmp_path / MALO / "SOPORTES").iterdir()).name
    (tmp_path / BUENO / "SOPORTES").mkdir(parents=True)
    (tmp_path / BUENO / "SOPORTES" / nombre).write_bytes(b"lo que ya estaba")
    cgi.corregir(db, "HUS0000585876", MALO, BUENO, aplicar=True, raiz=tmp_path)
    assert (tmp_path / BUENO / "SOPORTES" / nombre).read_bytes() == b"lo que ya estaba"
    assert len(list((tmp_path / BUENO / "SOPORTES").iterdir())) == 3


@pytest.mark.parametrize(
    ("factura", "de", "a", "dice"),
    [
        ("HUS0000585876", "GI-5881", BUENO, "forma de un GI"),
        ("HUS0000585876", MALO, MALO, "son el mismo"),
        ("585876", MALO, BUENO, "no es una factura del hospital"),
        ("HUS0000999999", MALO, BUENO, "no hay una glosa de la factura HUS0000999999"),
    ],
)
def test_lo_que_no_se_puede_lo_dice(db, tmp_path, factura, de, a, dice):
    _glosa(db, "HUS0000585876", "FIDUCIARIA LA PREVISORA", MALO)
    with pytest.raises(ValueError, match=dice):
        cgi.corregir(db, factura, de, a, aplicar=True, raiz=tmp_path)


def test_la_linea_de_comandos_sin_aplicar(db, tmp_path, monkeypatch, capsys):
    import app.database as base

    _glosa(db, "HUS0000585876", "FIDUCIARIA LA PREVISORA", MALO)
    _radicar_en_la_carpeta(tmp_path, MALO, "HUS0000585876")
    monkeypatch.setenv("CARPETA_DE_LOS_GI", str(tmp_path))
    monkeypatch.setattr(base, "SessionLocal", lambda: db)
    monkeypatch.setattr(db, "close", lambda: None)
    assert cgi.main(["--factura", "HUS0000585876", "--de", MALO, "--a", BUENO]) == 0
    salida = capsys.readouterr().out
    assert f"Factura HUS0000585876: del {MALO} al {BUENO}" in salida
    assert "No se cambió nada. Para hacerlo, corra lo mismo con --aplicar." in salida
    assert cgi.main(["--factura", "HUS0000585876", "--de", MALO, "--a", MALO]) == 2
