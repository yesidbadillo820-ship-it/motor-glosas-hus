"""Herramientas PDF del motor (tipo iLovePDF), 07-10-2026.

Cada herramienta se prueba con PDF e imágenes de verdad, armados aquí mismo
con PyMuPDF: lo que entra, lo que sale, y que nada quede guardado. La lógica
de PDF es la de la caja de la Suite Cartera HUS (con sus propias pruebas en
tests/test_tools/test_pdf_tools.py); aquí se prueba que el motor la use bien.
"""

from __future__ import annotations

import io
import json
import zipfile
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.models.db import AuditLogRecord, UsuarioRecord
from app.services import herramientas_pdf as svc

fitz = pytest.importorskip("fitz")


# ─── Archivos de prueba ──────────────────────────────────────────────────


def _pdf(n: int = 5, texto: str = "Factura HUS pagina {i}") -> bytes:
    doc = fitz.open()
    for i in range(1, n + 1):
        doc.new_page().insert_text((72, 72), texto.format(i=i))
    datos = doc.tobytes()
    doc.close()
    return datos


def _png(ancho: int = 400, alto: int = 300) -> bytes:
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, ancho, alto), False)
    pix.set_rect(pix.irect, (200, 220, 240))
    return pix.tobytes("png")


def _escaneo(paginas: int = 2) -> bytes:
    """Como un escaneo real: cada página es una foto JPEG a 300 dpi con el
    grano del papel, sin texto. Pesa lo que pesa uno de verdad (~2,5 MB)."""
    import os

    ancho, alto = 2550, 3300  # carta a 300 dpi
    grano = bytes(215 + (b & 31) for b in range(256))
    doc = fitz.open()
    for _ in range(paginas):
        pix = fitz.Pixmap(
            fitz.csGRAY, ancho, alto, os.urandom(ancho * alto).translate(grano), False
        )
        pagina = doc.new_page()
        pagina.insert_image(pagina.rect, stream=pix.tobytes("jpeg", jpg_quality=90))
    datos = doc.tobytes()
    doc.close()
    return datos


def _paginas(datos: bytes) -> int:
    with fitz.open(stream=datos, filetype="pdf") as doc:
        return doc.page_count


def _textos(datos: bytes) -> list[str]:
    with fitz.open(stream=datos, filetype="pdf") as doc:
        return [p.get_text().strip() for p in doc]


def _zip(datos: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        return {n: z.read(n) for n in z.namelist()}


# ─── Cliente ─────────────────────────────────────────────────────────────


@pytest.fixture
def db_session():
    from sqlalchemy.pool import StaticPool

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _cliente_con(db_session, rol: str):
    from app.api.deps import get_usuario_actual
    from app.main import app

    u = UsuarioRecord(id=1, email="auditor@hus.gov.co", nombre="A", rol=rol, activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: u
    return app


@pytest.fixture
def cliente(db_session):
    app = _cliente_con(db_session, "AUDITOR")
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _correr(cliente, herramienta, archivos, opciones=None):
    return cliente.post(
        f"/herramientas-pdf/{herramienta}",
        files=[("archivos", (nombre, datos)) for nombre, datos in archivos],
        data={"opciones": json.dumps(opciones or {})},
    )


# ─── El catálogo ─────────────────────────────────────────────────────────


class TestCatalogo:
    def test_las_16_herramientas_con_su_explicacion(self, cliente):
        d = cliente.get("/herramientas-pdf").json()
        ids = [h["id"] for h in d["herramientas"]]
        assert len(ids) == 16 and len(set(ids)) == 16
        for esperado in ("unir", "dividir", "comprimir", "rotar", "numerar", "imagenes_a_pdf"):
            assert esperado in ids
        for h in d["herramientas"]:
            assert h["nombre"] and h["que_hace"] and h["icono"]
        assert d["limite_mb"] == svc.MAX_BYTES // 1048576

    def test_el_viewer_no_entra(self, db_session):
        app = _cliente_con(db_session, "VIEWER")
        with TestClient(app) as c:
            assert c.get("/herramientas-pdf").status_code == 403
            r = _correr(c, "rotar", [("a.pdf", _pdf(1))])
            assert r.status_code == 403
        app.dependency_overrides.clear()

    def test_herramienta_que_no_existe(self, cliente):
        assert _correr(cliente, "borrar-todo", [("a.pdf", _pdf(1))]).status_code == 404


# ─── Cada herramienta ────────────────────────────────────────────────────


class TestUnirYDividir:
    def test_unir_pdfs_y_una_foto_en_el_orden_de_la_lista(self, cliente):
        r = _correr(
            cliente,
            "unir",
            [
                ("FEV.pdf", _pdf(3, "Factura pagina {i}")),
                ("HC.pdf", _pdf(2, "Historia pagina {i}")),
                ("foto orden.png", _png()),
            ],
        )
        assert r.status_code == 200, r.text
        assert r.headers["content-type"] == "application/pdf"
        assert "FEV_UNIDO.pdf" in r.headers["content-disposition"]
        textos = _textos(r.content)
        assert len(textos) == 6
        assert textos[0] == "Factura pagina 1" and textos[3] == "Historia pagina 1"
        assert textos[5] == ""  # la foto, convertida en página

    def test_unir_un_solo_archivo_no_tiene_sentido(self, cliente):
        r = _correr(cliente, "unir", [("a.pdf", _pdf(2))])
        assert r.status_code == 400 and "al menos 2" in r.json()["detail"]

    def test_dividir_cada_2_paginas(self, cliente):
        r = _correr(cliente, "dividir", [("lote.pdf", _pdf(5))], {"cada": "2"})
        assert r.status_code == 200
        partes = _zip(r.content)
        assert sorted(partes) == [
            "lote_parte_001.pdf",
            "lote_parte_002.pdf",
            "lote_parte_003.pdf",
        ]
        assert [_paginas(partes[n]) for n in sorted(partes)] == [2, 2, 1]

    def test_dividir_por_rangos_incluido_el_abierto(self, cliente):
        r = _correr(cliente, "dividir", [("lote.pdf", _pdf(5))], {"rangos": "1-2, 4-"})
        partes = _zip(r.content)
        assert sorted(partes) == ["lote_p1_a_2.pdf", "lote_p4_a_5.pdf"]
        assert _textos(partes["lote_p4_a_5.pdf"])[0] == "Factura HUS pagina 4"

    def test_una_pagina_que_no_existe_se_dice_claro(self, cliente):
        r = _correr(cliente, "dividir", [("lote.pdf", _pdf(5))], {"rangos": "1-2, 9"})
        assert r.status_code == 400
        assert "tiene 5 página(s)" in r.json()["detail"] and "9" in r.json()["detail"]

    def test_rango_escrito_mal(self, cliente):
        r = _correr(cliente, "extraer", [("a.pdf", _pdf(5))], {"paginas": "uno a tres"})
        assert r.status_code == 400 and "no se entiende" in r.json()["detail"]


class TestComprimir:
    def test_el_escaneo_baja_de_peso_sin_perder_paginas(self, cliente):
        original = _escaneo(2)
        r = _correr(cliente, "comprimir", [("historia.pdf", original)])
        assert r.status_code == 200, r.text
        assert len(r.content) < len(original) / 2, (len(original), len(r.content))
        assert _paginas(r.content) == 2
        mensaje = unquote(r.headers["x-mensaje"])
        assert mensaje.startswith("De ") and "−" in mensaje

    def test_un_pdf_ya_liviano_se_devuelve_igual_y_se_dice(self, cliente):
        r = _correr(cliente, "comprimir", [("texto.pdf", _pdf(2))])
        assert r.status_code == 200
        assert _paginas(r.content) == 2
        assert "Ya estaba liviano" in unquote(r.headers["x-mensaje"])


class TestPaginas:
    def test_rotar_todas_o_solo_algunas(self, cliente):
        r = _correr(cliente, "rotar", [("a.pdf", _pdf(3))], {"grados": "90"})
        with fitz.open(stream=r.content, filetype="pdf") as doc:
            assert [p.rotation for p in doc] == [90, 90, 90]
        r2 = _correr(cliente, "rotar", [("a.pdf", _pdf(3))], {"grados": "180", "paginas": "2"})
        with fitz.open(stream=r2.content, filetype="pdf") as doc:
            assert [p.rotation for p in doc] == [0, 180, 0]

    def test_rotar_grados_raros_no(self, cliente):
        r = _correr(cliente, "rotar", [("a.pdf", _pdf(1))], {"grados": "45"})
        assert r.status_code == 400

    def test_sacar_paginas_en_el_orden_escrito(self, cliente):
        r = _correr(cliente, "extraer", [("a.pdf", _pdf(5))], {"paginas": "3,1"})
        assert _textos(r.content) == ["Factura HUS pagina 3", "Factura HUS pagina 1"]

    def test_quitar_paginas(self, cliente):
        r = _correr(cliente, "eliminar", [("a.pdf", _pdf(5))], {"paginas": "2-3"})
        assert _paginas(r.content) == 3
        r2 = _correr(cliente, "eliminar", [("a.pdf", _pdf(5))], {"paginas": "1-5"})
        assert r2.status_code == 400 and "todas" in r2.json()["detail"]

    def test_ordenar_con_las_faltantes_al_final_o_fuera(self, cliente):
        r = _correr(cliente, "ordenar", [("a.pdf", _pdf(5))], {"orden": "3,1"})
        orden = [t[-1] for t in _textos(r.content)]
        assert orden == ["3", "1", "2", "4", "5"]
        r2 = _correr(
            cliente, "ordenar", [("a.pdf", _pdf(5))], {"orden": "3,1", "faltantes": "quitar"}
        )
        assert [t[-1] for t in _textos(r2.content)] == ["3", "1"]

    def test_foliar(self, cliente):
        r = _correr(
            cliente,
            "numerar",
            [("a.pdf", _pdf(3))],
            {"formato": "folio_n", "posicion": "arriba_derecha", "inicio": "7"},
        )
        assert r.status_code == 200, r.text
        assert "Folio 9" in _textos(r.content)[2]

    def test_marca_de_agua(self, cliente):
        r = _correr(cliente, "marca_agua", [("a.pdf", _pdf(2))], {"texto": "COPIA"})
        assert all("COPIA" in t for t in _textos(r.content))
        r2 = _correr(cliente, "marca_agua", [("a.pdf", _pdf(2))], {"texto": ""})
        assert r2.status_code == 400 and "Falta" in r2.json()["detail"]


class TestImagenes:
    def test_fotos_a_pdf(self, cliente):
        r = _correr(cliente, "imagenes_a_pdf", [("1.png", _png()), ("2.png", _png(300, 400))])
        assert r.status_code == 200 and _paginas(r.content) == 2

    def test_a_imagenes_no_le_sirve_un_pdf(self, cliente):
        r = _correr(cliente, "imagenes_a_pdf", [("a.pdf", _pdf(1))])
        assert r.status_code == 400 and "recibe" in r.json()["detail"]

    def test_pdf_a_imagenes(self, cliente):
        r = _correr(cliente, "pdf_a_imagenes", [("hc.pdf", _pdf(3))], {"dpi": "100"})
        imagenes = _zip(r.content)
        assert sorted(imagenes) == ["hc_pag_001.png", "hc_pag_002.png", "hc_pag_003.png"]
        assert all(d[:8] == b"\x89PNG\r\n\x1a\n" for d in imagenes.values())

    def test_pdf_a_imagenes_con_demasiadas_paginas(self, cliente):
        r = _correr(cliente, "pdf_a_imagenes", [("x.pdf", _pdf(svc.MAX_PAGINAS_A_IMAGEN + 1))])
        assert r.status_code == 400 and "Sáquele primero" in r.json()["detail"]


class TestClavesYTachado:
    def test_poner_y_quitar_la_clave(self, cliente):
        r = _correr(cliente, "proteger", [("a.pdf", _pdf(2))], {"clave": "Hus-2026"})
        with fitz.open(stream=r.content, filetype="pdf") as doc:
            assert doc.needs_pass
        mal = _correr(cliente, "desbloquear", [("a.pdf", r.content)], {"clave": "otra"})
        assert mal.status_code == 400 and "incorrecta" in mal.json()["detail"]
        bien = _correr(cliente, "desbloquear", [("a.pdf", r.content)], {"clave": "Hus-2026"})
        assert bien.status_code == 200 and _paginas(bien.content) == 2

    def test_un_pdf_con_clave_se_avisa_antes_de_tocarlo(self, cliente):
        con_clave = _correr(cliente, "proteger", [("a.pdf", _pdf(1))], {"clave": "1234"}).content
        r = _correr(cliente, "rotar", [("a.pdf", con_clave)])
        assert r.status_code == 400 and "Quitar clave" in r.json()["detail"]

    def test_clave_muy_corta(self, cliente):
        r = _correr(cliente, "proteger", [("a.pdf", _pdf(1))], {"clave": "12"})
        assert r.status_code == 400

    def test_tachar_borra_de_verdad(self, cliente):
        datos = _pdf(2, "Paciente CC 1098765432 pagina {i}")
        r = _correr(cliente, "censurar", [("a.pdf", datos)], {"textos": "1098765432"})
        assert r.status_code == 200, r.text
        assert all("1098765432" not in t for t in _textos(r.content))
        assert "Tachadas 2" in unquote(r.headers["x-mensaje"])

    def test_tachar_en_un_escaneo_dice_por_que_no_puede(self, cliente):
        r = _correr(cliente, "censurar", [("scan.pdf", _escaneo(1))], {"textos": "1098765432"})
        assert r.status_code == 400 and "escaneo" in r.json()["detail"]


class TestOtras:
    def test_reparar(self, cliente):
        r = _correr(cliente, "reparar", [("a.pdf", _pdf(2))])
        assert r.status_code == 200 and _paginas(r.content) == 2

    def test_pdf_a_cmd_mismo_contenido(self, cliente):
        a, b = _pdf(1), _pdf(2)
        r = _correr(cliente, "a_cmd", [("HUS1.pdf", a), ("HUS2.pdf", b)])
        salida = _zip(r.content)
        assert salida == {"HUS1.cmd": a, "HUS2.cmd": b}

    def test_info_del_pdf(self, cliente):
        d = cliente.post("/herramientas-pdf/info", files={"archivo": ("a.pdf", _pdf(4))}).json()
        assert d["paginas"] == 4 and d["cifrado"] is False and d["con_texto"] is True
        e = cliente.post("/herramientas-pdf/info", files={"archivo": ("s.pdf", _escaneo(1))})
        assert e.json()["con_texto"] is False


# ─── Lo que no se puede colar ────────────────────────────────────────────


class TestSeguridad:
    def test_un_nombre_con_ruta_no_escapa_de_la_carpeta_temporal(self, cliente, tmp_path):
        r = _correr(cliente, "rotar", [("../../etc/passwd.pdf", _pdf(1))])
        assert r.status_code == 200
        assert 'filename="passwd_ROTADO.pdf"' in r.headers["content-disposition"]

    def test_nombres_repetidos_no_se_pisan(self, cliente):
        r = _correr(cliente, "a_cmd", [("HUS1.pdf", _pdf(1)), ("HUS1.pdf", _pdf(2))])
        assert sorted(_zip(r.content)) == ["HUS1 (2).cmd", "HUS1.cmd"]

    def test_un_pdf_danado(self, cliente):
        r = _correr(cliente, "rotar", [("a.pdf", b"%PDF-1.4 esto no es un pdf")])
        assert r.status_code == 400 and "no abre como PDF" in r.json()["detail"]

    def test_archivo_vacio(self, cliente):
        r = _correr(cliente, "rotar", [("a.pdf", b"")])
        assert r.status_code == 400 and "vacío" in r.json()["detail"]

    def test_tope_de_peso(self, cliente, monkeypatch):
        monkeypatch.setattr(svc, "MAX_BYTES", 2000)
        r = _correr(cliente, "unir", [("a.pdf", _pdf(5)), ("b.pdf", _pdf(5))])
        assert r.status_code == 400 and "MB" in r.json()["detail"]

    def test_nada_queda_guardado(self, cliente, monkeypatch):
        import tempfile

        creadas = []
        original = tempfile.mkdtemp

        def espiar(*a, **k):
            ruta = original(*a, **k)
            creadas.append(ruta)
            return ruta

        monkeypatch.setattr(svc.tempfile, "mkdtemp", espiar)
        _correr(cliente, "rotar", [("a.pdf", _pdf(1))])
        _correr(cliente, "rotar", [("a.pdf", b"%PDF-roto")])  # también cuando falla
        from pathlib import Path

        assert creadas and not any(Path(c).exists() for c in creadas)

    def test_la_auditoria_no_guarda_la_clave_ni_lo_tachado(self, cliente, db_session):
        _correr(cliente, "proteger", [("HUS1.pdf", _pdf(1))], {"clave": "Secreta-2026"})
        _correr(
            cliente,
            "censurar",
            [("HUS2.pdf", _pdf(1, "CC 1098765432"))],
            {"textos": "1098765432"},
        )
        filas = (
            db_session.query(AuditLogRecord)
            .filter(AuditLogRecord.accion == "HERRAMIENTA_PDF")
            .all()
        )
        assert len(filas) == 2
        todo = " ".join((f.detalle or "") + (f.campo or "") for f in filas)
        assert "HUS1.pdf" in todo and "HUS2.pdf" in todo
        assert "Secreta-2026" not in todo and "1098765432" not in todo


class TestPantalla:
    def test_la_seccion_esta_en_el_centro_de_automatizacion(self):
        from pathlib import Path

        html = (Path(__file__).resolve().parent.parent.parent / "static" / "index.html").read_text(
            encoding="utf-8"
        )
        assert 'id="pdf-herramientas"' in html
        for fn in ("pdfCargar", "pdfAbrir", "pdfProcesar"):
            assert f"function {fn}" in html or f"async function {fn}" in html
