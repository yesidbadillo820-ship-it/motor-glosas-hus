"""La carpeta del GI la arma el motor al marcar radicada una respuesta (24-11-2026).

Yesid, 24-11-2026, con el GI-33-5751-2026 de la HUS0000574344 (PROTEGER): «LA IDEA
ES QUE EL MOTOR PIDA ESE DATO CUANDO YA RADIQUE LA RESPUESTA ANTE LA ENTIDAD Y
TENGA LA CARPETA CON LOS SOPORTE DE EVIDENCIA TAL CUAL SE LOS PASAMOS EN EL FORMATO
QUE SACO LO DE LOS DISPENSARIO».

La del Dispensario (G-53, el GI-33-5738-2026): `<GI>\\SOPORTES` con lo que se subió y
`<GI>.pdf` con carátula y, al pie de cada hoja, el GI y la factura y «Página N de M».
"""

from __future__ import annotations

import io
import zipfile
from datetime import datetime
from pathlib import Path

import pytest

import app.models.db  # noqa: F401 — las tablas, antes de crear la base de la prueba
from app.services import carpeta_del_gi as cg

try:
    import pymupdf as fitz  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover
    import fitz  # type: ignore[no-redef]

GI = "GI-33-5751-2026"
RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


def _png(tono: int = 210) -> bytes:
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 320, 180), 0)
    pix.clear_with(tono)
    return pix.tobytes("png")


def _pdf(texto: str = "RESPUESTA A LA GLOSA") -> bytes:
    doc = fitz.open()
    hoja = doc.new_page()
    hoja.insert_text((72, 72), texto, fontsize=12)
    datos = doc.tobytes()
    doc.close()
    return datos


def _texto(ruta: Path) -> list[str]:
    doc = fitz.open(str(ruta))
    try:
        return [p.get_text() for p in doc]
    finally:
        doc.close()


HORA = datetime(2026, 11, 24, 16, 5, 9)


class TestElConsecutivo:
    @pytest.mark.parametrize(
        "escrito,queda",
        [
            ("GI-33-5751-2026", "GI-33-5751-2026"),
            ("gi 33 5751 2026", "GI-33-5751-2026"),
            (" GI-33_5751-2026 ", "GI-33-5751-2026"),
            ("GR-19-2236-2026", "GR-19-2236-2026"),
        ],
    )
    def test_el_del_gestor_pasa(self, escrito, queda):
        assert cg.consecutivo_valido(escrito) == queda

    @pytest.mark.parametrize(
        "malo", ["", "5751", "GI-5751-2026", "GI-33-5751-26", "GL-33-5751-2026"]
    )
    def test_uno_mal_escrito_no_pasa(self, malo):
        with pytest.raises(cg.DatoMalo):
            cg.consecutivo_valido(malo)


class TestLaCarpeta:
    def test_queda_como_la_del_dispensario(self, tmp_path):
        hecho = cg.agregar_a_la_carpeta(
            GI,
            "HUS0000574344",
            [("pantallazo genesis.png", _png()), ("respuesta.pdf", _pdf())],
            raiz=tmp_path,
            ahora=HORA,
        )
        carpeta = tmp_path / GI
        assert hecho.carpeta == carpeta
        soportes = sorted(p.name for p in (carpeta / "SOPORTES").iterdir())
        assert soportes == [
            "HUS574344_20261124_160509_1_pantallazo genesis.png",
            "HUS574344_20261124_160509_2_respuesta.pdf",
        ]
        assert hecho.pdf == carpeta / f"{GI}.pdf"
        paginas = _texto(hecho.pdf)
        # La carátula y una hoja por cada cosa que se subió.
        assert len(paginas) == 3
        tapa = paginas[0]
        assert GI in tapa
        assert "EVIDENCIAS DE LA RADICACIÓN ANTE LA ENTIDAD" in tapa
        assert "E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER" in tapa
        # Cuenta facturas, no documentos: es una factura con dos cosas radicadas.
        assert "1 factura, 2 folios: lo que se radicó de cada factura, en orden" in tapa
        for n, hoja in enumerate(paginas[1:], 1):
            assert f"{GI}   ·   HUS574344" in hoja
            assert f"Página {n} de 2" in hoja
        assert "RESPUESTA A LA GLOSA" in paginas[2]
        assert hecho.hojas == 2 and hecho.facturas == 1 and not hecho.danados

    def test_el_pantallazo_va_en_carta_horizontal(self, tmp_path):
        hecho = cg.agregar_a_la_carpeta(
            GI, "HUS0000574344", [("p.png", _png())], raiz=tmp_path, ahora=HORA
        )
        doc = fitz.open(str(hecho.pdf))
        try:
            assert (round(doc[1].rect.width), round(doc[1].rect.height)) == (792, 612)
        finally:
            doc.close()

    def test_otra_factura_del_mismo_gi_se_agrega_y_el_pdf_anterior_se_aparta(self, tmp_path):
        cg.agregar_a_la_carpeta(GI, "HUS0000574344", [("p.png", _png())], raiz=tmp_path, ahora=HORA)
        hecho = cg.agregar_a_la_carpeta(
            GI, "HUS0000570392", [("r.pdf", _pdf())], raiz=tmp_path, ahora=HORA
        )
        carpeta = tmp_path / GI
        assert len(list((carpeta / "SOPORTES").iterdir())) == 2
        paginas = _texto(hecho.pdf)
        assert len(paginas) == 3
        assert "HUS570392" in paginas[1] and "HUS574344" in paginas[2]
        assert "2 facturas, 2 folios" in paginas[0]
        assert hecho.facturas == 2
        # PN-04: nada se reemplaza.
        apartados = [p.name for p in carpeta.glob(f"{GI} (anterior *).pdf")]
        assert apartados == [hecho.apartado]

    def test_un_archivo_con_el_mismo_nombre_no_se_pisa(self, tmp_path):
        for tono in (210, 120):  # el mismo nombre, otro contenido
            cg.agregar_a_la_carpeta(
                GI, "HUS0000574344", [("p.png", _png(tono))], raiz=tmp_path, ahora=HORA
            )
        nombres = sorted(p.name for p in (tmp_path / GI / "SOPORTES").iterdir())
        assert nombres == [
            "HUS574344_20261124_160509_1_p (2).png",
            "HUS574344_20261124_160509_1_p.png",
        ]

    def test_el_pdf_llega_aunque_la_carpeta_temporal_este_en_otro_disco(
        self, tmp_path, monkeypatch
    ):
        """25-11-2026, GI-33-5751-2026 en el PC de cartera: el PDF se arma en la carpeta
        temporal (C:) y la del GI está en D:. Mover un archivo entre discos con
        `replace` o `rename` falla («No se puede mover el archivo a una unidad de disco
        distinta»; en Linux, «Invalid cross-device link»). Aquí se simula: nada se deja
        mover de la carpeta temporal a la del GI sin copiarlo."""
        import errno
        import os
        import tempfile

        temporal = tmp_path / "C_temporal"
        disco_d = tmp_path / "D_documentos"
        temporal.mkdir()
        monkeypatch.setattr(tempfile, "tempdir", str(temporal))
        reales = {"replace": os.replace, "rename": os.rename}

        def entre_discos(nombre):
            def mover(src, dst, *a, **k):
                if str(src).startswith(str(temporal)) and not str(dst).startswith(str(temporal)):
                    raise OSError(errno.EXDEV, "Invalid cross-device link", str(src))
                return reales[nombre](src, dst, *a, **k)

            return mover

        monkeypatch.setattr(os, "replace", entre_discos("replace"))
        monkeypatch.setattr(os, "rename", entre_discos("rename"))
        hecho = cg.agregar_a_la_carpeta(GI, "HUS0000574344", [("lleno.png", _png())], raiz=disco_d)
        assert hecho.pdf == disco_d / GI / f"{GI}.pdf"
        assert hecho.pdf.is_file() and len(_texto(hecho.pdf)) == 2

    def test_volver_a_subir_lo_mismo_no_lo_repite(self, tmp_path):
        """25-11-2026, HUS0000574344: la carpeta falló a las 13:16 y la pantalla decía
        «vuelva a intentarlo». Un reintento con los mismos archivos no los duplica, y el
        PDF del GI no repite hojas."""
        archivos = [("lleno.png", _png()), ("respuesta.pdf", _pdf())]
        primero = cg.agregar_a_la_carpeta(GI, "HUS0000574344", archivos, raiz=tmp_path)
        otra_vez = cg.agregar_a_la_carpeta(GI, "HUS0000574344", archivos, raiz=tmp_path)
        assert otra_vez.guardados == []
        assert sorted(otra_vez.ya_estaban) == sorted(primero.guardados)
        assert len(list((tmp_path / GI / "SOPORTES").iterdir())) == 2
        assert len(_texto(otra_vez.pdf)) == len(_texto(primero.pdf)) == 3

    def test_si_el_pdf_no_se_arma_lo_guardado_queda_y_se_dice(self, tmp_path, monkeypatch):
        def falla(*a, **k):
            raise ValueError("una letra que no se deja leer")

        monkeypatch.setattr(cg, "consolidar_pdfs", falla)
        respuesta = _pdf()  # el mismo archivo en los dos intentos, como al resubirlo
        with pytest.raises(cg.NoSeArmoElPDF) as e:
            cg.agregar_a_la_carpeta(GI, "HUS0000574344", [("r.pdf", respuesta)], raiz=tmp_path)
        assert len(e.value.guardados) == 1 and "ValueError" in e.value.causa
        assert (tmp_path / GI / "SOPORTES" / e.value.guardados[0]).is_file()
        # Cuando se arregla, el reintento arma el PDF sin repetir el archivo.
        monkeypatch.undo()
        hecho = cg.agregar_a_la_carpeta(GI, "HUS0000574344", [("r.pdf", respuesta)], raiz=tmp_path)
        assert hecho.guardados == [] and len(hecho.ya_estaban) == 1
        assert hecho.pdf is not None and hecho.pdf.is_file()

    @pytest.mark.parametrize(
        "error,dice",
        [
            (OSError(13, "El proceso no tiene acceso", "GI-33-5751-2026.pdf"), "abierto en otro"),
            (PermissionError(13, "Acceso denegado", "SOPORTES"), "no tiene permiso"),
            (OSError(28, "No queda espacio"), "lleno"),
            (OSError(5, "Error de E/S"), "Avise con la hora"),
        ],
    )
    def test_el_error_del_disco_va_en_una_frase(self, error, dice):
        if "abierto" in dice:
            error = PermissionError(13, "El proceso no tiene acceso", "GI-33-5751-2026.pdf")
            error.winerror = 32  # así lo dice Windows cuando el archivo está abierto
        texto = cg.explicar_error_de_disco(error)
        assert dice in texto
        assert "Traceback" not in texto and "Errno" not in texto

    def test_el_zip_va_a_soportes_pero_no_al_pdf(self, tmp_path):
        hecho = cg.agregar_a_la_carpeta(
            GI,
            "HUS0000574344",
            [("p.png", _png()), ("HUS574344.zip", b"PK\x05\x06" + b"\x00" * 18)],
            raiz=tmp_path,
            ahora=HORA,
        )
        assert hecho.fuera_del_pdf == ["HUS574344_20261124_160509_2_HUS574344.zip"]
        assert len(_texto(hecho.pdf)) == 2

    def test_un_pantallazo_danado_no_tumba_la_carpeta(self, tmp_path):
        hecho = cg.agregar_a_la_carpeta(
            GI,
            "HUS0000574344",
            [("malo.png", b"no es una imagen"), ("bueno.pdf", _pdf())],
            raiz=tmp_path,
            ahora=HORA,
        )
        assert len(hecho.danados) == 1 and "malo.png" in hecho.danados[0]
        assert len(_texto(hecho.pdf)) == 2

    @pytest.mark.parametrize(
        "archivos,dice",
        [
            ([], "Adjunte"),
            ([("virus.exe", b"MZ")], "no es un pantallazo"),
            ([("vacio.png", b"")], "vacío"),
        ],
    )
    def test_lo_que_no_sirve_se_dice(self, tmp_path, archivos, dice):
        with pytest.raises(cg.DatoMalo, match=dice):
            cg.agregar_a_la_carpeta(GI, "HUS0000574344", archivos, raiz=tmp_path)
        assert not (tmp_path / GI).exists()

    def test_sin_factura_del_hospital_no_se_arma(self, tmp_path):
        with pytest.raises(cg.DatoMalo, match="factura"):
            cg.agregar_a_la_carpeta(GI, "", [("p.png", _png())], raiz=tmp_path)

    def test_el_zip_trae_la_carpeta_sin_los_pdf_apartados(self, tmp_path):
        cg.agregar_a_la_carpeta(GI, "HUS0000574344", [("p.png", _png())], raiz=tmp_path)
        hecho = cg.agregar_a_la_carpeta(GI, "HUS0000570392", [("r.pdf", _pdf())], raiz=tmp_path)
        with zipfile.ZipFile(io.BytesIO(cg.zip_de_la_carpeta(hecho.carpeta))) as z:
            nombres = sorted(z.namelist())
        assert f"{GI}/{GI}.pdf" in nombres
        assert sum(n.startswith(f"{GI}/SOPORTES/") for n in nombres) == 2
        assert not [n for n in nombres if "(anterior " in n]

    def test_la_raiz_del_pc_de_cartera(self, monkeypatch, tmp_path):
        monkeypatch.setenv("CARPETA_DE_LOS_GI", str(tmp_path))
        assert cg.raiz_de_las_carpetas() == tmp_path
        monkeypatch.delenv("CARPETA_DE_LOS_GI")
        monkeypatch.setattr(cg, "DOCUMENTOS_DEL_PC", tmp_path)
        assert cg.raiz_de_las_carpetas() == tmp_path


# ── La ruta ──────────────────────────────────────────────────────────────────


@pytest.fixture
def db_session():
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


def _cliente(db_session, usuario):
    from fastapi.testclient import TestClient

    from app.api.deps import get_usuario_actual
    from app.database import get_db
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    return TestClient(app)


@pytest.fixture
def client(db_session, monkeypatch, tmp_path):
    from app.main import app
    from app.models.db import UsuarioRecord

    monkeypatch.setenv("CARPETA_DE_LOS_GI", str(tmp_path))
    yo = UsuarioRecord(id=1, email="coord@hus.com", rol="COORDINADOR", activo=1)
    with _cliente(db_session, yo) as c:
        yield c
    app.dependency_overrides.clear()


def _glosa(db, **kw):
    from app.core.tz import ahora_utc
    from app.models.db import GlosaRecord

    base = dict(
        eps="PROTEGER EPS S.A.S.",
        factura="HUS0000574344",
        codigo_glosa="TA0101",
        valor_objetado=1012500,
        etapa="OBJECION",
        estado="RESPONDIDA",
        # Radicada ante la entidad: como la deja «Marcar radicada» desde el 25-11-2026.
        workflow_state="RADICADA_EN_EPS",
        numero_radicado="NG-454-68001",
        creado_en=ahora_utc(),
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _subir(client, glosa_id, consecutivo=GI, archivos=None):
    archivos = archivos or [("archivos", ("genesis.png", _png(), "image/png"))]
    return client.post(
        f"/glosas/{glosa_id}/carpeta-gi", data={"consecutivo": consecutivo}, files=archivos
    )


class TestLaRuta:
    def test_arma_la_carpeta_y_la_devuelve_en_un_zip(self, client, db_session, tmp_path):
        from app.models.db import AuditLogRecord

        g = _glosa(db_session)
        r = _subir(client, g.id, "gi 33 5751 2026")
        assert r.status_code == 200, r.text
        assert r.headers["content-type"] == "application/zip"
        assert f'filename="{GI}.zip"' in r.headers["content-disposition"]
        assert r.headers["x-hojas-gi"] == "1"
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            assert f"{GI}/{GI}.pdf" in z.namelist()
        assert (tmp_path / GI / f"{GI}.pdf").is_file()
        db_session.refresh(g)
        assert GI in (g.radicado_observacion or "")
        log = db_session.query(AuditLogRecord).filter_by(accion="CARPETA_GI").one()
        assert log.valor_nuevo == GI and log.registro_id == g.id

    @pytest.mark.parametrize(
        "workflow",
        # «RADICADA» es el estado con que nace toda glosa: la ruta lo tomaba por
        # radicada ante la entidad (tarea 50, 25-11-2026).
        ["APROBADA", "RADICADA"],
        ids=["aprobada", "recien_recibida"],
    )
    def test_sin_radicar_no_se_arma(self, client, db_session, tmp_path, workflow):
        g = _glosa(db_session, workflow_state=workflow)
        r = _subir(client, g.id)
        assert r.status_code == 409
        assert "radicada" in r.json()["detail"]
        assert not (tmp_path / GI).exists()

    def test_un_gi_mal_escrito_se_dice(self, client, db_session):
        g = _glosa(db_session)
        r = _subir(client, g.id, "5751")
        assert r.status_code == 400
        assert "GI-33-5751-2026" in r.json()["detail"]

    def test_la_glosa_de_otro_gestor_no(self, db_session, monkeypatch, tmp_path):
        from app.main import app
        from app.models.db import UsuarioRecord

        monkeypatch.setenv("CARPETA_DE_LOS_GI", str(tmp_path))
        g = _glosa(db_session, auditor_email="otro@hus.com")
        yo = UsuarioRecord(id=2, email="yo@hus.com", rol="AUDITOR", activo=1)
        with _cliente(db_session, yo) as c:
            r = _subir(c, g.id)
        app.dependency_overrides.clear()
        assert r.status_code == 403

    def test_la_glosa_que_no_existe(self, client):
        assert _subir(client, 99999).status_code == 404

    def test_el_archivo_abierto_se_dice_en_una_frase(self, client, db_session, monkeypatch):
        def abierto(*a, **k):
            e = PermissionError(13, "El proceso no tiene acceso", f"{GI}.pdf")
            e.winerror = 32
            raise e

        monkeypatch.setattr(cg, "agregar_a_la_carpeta", abierto)
        r = _subir(client, _glosa(db_session).id)
        assert r.status_code == 500
        assert "abierto en otro programa" in r.json()["detail"]
        assert f"«{GI}.pdf»" in r.json()["detail"]

    def test_si_el_pdf_no_se_arma_dice_que_lo_subido_quedo(self, client, db_session, monkeypatch):
        def sin_pdf(*a, **k):
            raise cg.NoSeArmoElPDF(Path("x"), ["a.png", "b.zip"], ["c.png"], "ValueError: x")

        monkeypatch.setattr(cg, "agregar_a_la_carpeta", sin_pdf)
        r = _subir(client, _glosa(db_session).id)
        assert r.status_code == 500
        detalle = r.json()["detail"]
        assert "Los 3 archivo(s) quedaron en SOPORTES" in detalle
        assert "no repite" in detalle


# ── La pantalla ──────────────────────────────────────────────────────────────


class TestLaBandeja:
    def test_marcar_radicada_pide_el_gi_y_lo_que_se_radico(self):
        # 27-11-2026: la función creció (el canal y el robot): se mira entera.
        i = BANDEJA.index("function marcarRadicada(")
        bloque = BANDEJA[i : BANDEJA.index("\n  }\n", i)]
        assert "camposDelGI()" in bloque
        assert "armarCarpetaDelGI(f, gi)" in bloque
        campos = BANDEJA[BANDEJA.index("function camposDelGI(") :][:1500]
        assert 'name="gi"' in campos and 'name="evidencia"' in campos
        assert 'type="file" multiple' in campos

    def test_sube_con_formdata_a_la_ruta_y_baja_el_zip(self):
        bloque = BANDEJA[BANDEJA.index("function armarCarpetaDelGI(") :][:1500]
        assert "new FormData()" in bloque
        assert "'/carpeta-gi'" in bloque
        assert "blob: true" in bloque and "V2.bajar(" in bloque

    def test_el_boton_sale_solo_en_las_radicadas(self):
        assert "wf === 'RADICADA_EN_EPS') principales.push({ k: 'carpeta-gi'" in BANDEJA
        assert "k === 'carpeta-gi'" in BANDEJA

    def test_el_gi_no_se_inventa(self):
        bloque = BANDEJA[BANDEJA.index("function datosDelGI(") :][:900]
        assert "el motor no lo inventa" in bloque

    def test_el_ejemplo_del_campo_no_es_un_gi_de_verdad(self):
        """25-11-2026: el ejemplo gris «GI-33-5751-2026» se veía como si ya estuviera
        escrito."""
        campos = BANDEJA[BANDEJA.index("function camposDelGI(") :][:1500]
        assert 'placeholder="GI-__-____-____"' in campos
        assert 'placeholder="GI-33-5751-2026"' not in BANDEJA

    def test_dice_lo_que_ya_estaba_y_no_se_repitio(self):
        bloque = BANDEJA[BANDEJA.index("function armarCarpetaDelGI(") :][:2000]
        assert "X-Ya-Estaban-GI" in bloque

    def test_un_error_grave_muestra_el_motivo_que_dio_el_motor(self):
        """La pantalla tapaba con «El motor tuvo un problema al responder» el motivo que
        el motor sí mandaba (25-11-2026, la carpeta del GI de la HUS0000574344)."""
        base = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
        bloque = base[base.index("function mensajeDe(") :][:1500]
        quinientos = bloque[bloque.index("estado >= 500") :]
        assert quinientos.index("if (det) return det") < quinientos.index("tuvo un problema")
        assert "no contestó a tiempo" in quinientos
