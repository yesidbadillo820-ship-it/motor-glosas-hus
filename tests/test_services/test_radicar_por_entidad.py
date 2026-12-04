"""«La 3» del 01-12-2026: marcar radicadas, con un GI, las LISTO de una entidad.

Yesid: «dale, hágalo primero y después la 3». La 3 era: «"Marcar radicada" se hace glosa
por glosa; solo el correo junta varias facturas en un envío por GI (PN-87). Falta hacer
lo mismo con todo lo LISTO de una entidad, en un solo paso».

Cada prueba cuida una regla (`app/services/radicar_por_entidad.py` y la ruta
POST /radicacion/entidades/marcar-radicadas):
- todas quedan radicadas con el GI, como «Marcar radicada», y la carpeta del GI se arma
  una sola vez con el PDF de cada factura y la evidencia;
- todo o nada: una NO LISTO, una ya radicada o una de otra entidad frena todas, y se
  dice cuál;
- el GI mal escrito, sin evidencia o más de las de un correo: no se marca ninguna;
- si la carpeta no se arma, quedan radicadas y se dice qué faltó;
- la ruta pide la confirmación y deja al gestor solo con lo suyo (PN-65).

Las facturas y los valores son inventados (como en `test_un_correo_por_gi.py`).
"""

from __future__ import annotations

import io
import re
import zipfile
from datetime import date
from urllib.parse import unquote

import pdfplumber
import pytest
from PIL import Image

from app.models.db import UsuarioRecord
from app.services import radicar_por_entidad as rpe
from tests.test_services.test_el_motor_envia_la_respuesta import (  # noqa: F401
    ESCRITO,
    GI,
    YO,
    _acciones,
    _nueva_glosa,
    client,
    db,
)

ENTIDAD = "FAMISANAR"
FACTURAS = ["HUS0000990001", "HUS0000990002", "HUS0000990003"]
NUEVA_EPS = dict(eps="NUEVA EPS", tercero_nombre="NUEVA EPS S.A.", tercero_nit="900156264")


def _pantallazo() -> tuple[str, bytes]:
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), (200, 210, 220)).save(buf, "PNG")
    return ("pantallazo del portal.png", buf.getvalue())


@pytest.fixture
def carpetas(tmp_path, monkeypatch):
    monkeypatch.setenv("CARPETA_DE_LOS_GI", str(tmp_path / "carpetas_gi"))
    return tmp_path / "carpetas_gi"


def _tres(db):  # noqa: F811
    return [
        _nueva_glosa(db, factura=f, valor_objetado=100000 * (i + 1)) for i, f in enumerate(FACTURAS)
    ]


def _texto_pdf(datos: bytes) -> str:
    with pdfplumber.open(io.BytesIO(datos)) as doc:
        return re.sub(r"\s+", " ", "\n".join(p.extract_text() or "" for p in doc.pages))


# ── El servicio ────────────────────────────────────────────────────────────


def test_quedan_radicadas_con_el_gi_y_la_carpeta_se_arma_una_vez(db, carpetas, monkeypatch):  # noqa: F811
    from app.services import carpeta_del_gi as cg

    glosas = _tres(db)
    armados: list[int] = []
    original = cg.armar_el_pdf

    def contar(*a, **k):
        armados.append(1)
        return original(*a, **k)

    monkeypatch.setattr(cg, "armar_el_pdf", contar)
    r = rpe.marcar_radicadas(
        db,
        glosas,
        YO,
        GI.lower(),
        entidad=ENTIDAD,
        evidencias=[_pantallazo()],
        fecha=date(2026, 12, 1),
        observacion="radicadas en el portal",
    )
    assert r.gi == GI and r.radicadas == FACTURAS and r.aviso_carpeta == ""
    for g in glosas:
        db.refresh(g)
        assert g.workflow_state == "RADICADA_EN_EPS" and g.numero_radicado == GI
        assert g.radicado_en.date() == date(2026, 12, 1)
        assert "«Radicar respuestas por entidad» con 3 factura(s)" in g.radicado_observacion
        assert "radicadas en el portal" in g.radicado_observacion
        assert _acciones(db, g.id) == ["MARCAR_RADICADA", "CARPETA_GI"]
    assert armados == [1], "el PDF del GI se arma una sola vez, con todo"
    soportes = sorted(p.name for p in (carpetas / GI / "SOPORTES").iterdir())
    assert len(soportes) == 4, soportes
    for f in FACTURAS:
        assert sum(n.endswith(f"_{f}.pdf") for n in soportes) == 1, f
    # La evidencia va una vez, con la primera factura (por su número corto, como la carpeta
    # del Dispensario).
    assert sum(n.startswith("HUS990001_") and n.endswith(".png") for n in soportes) == 1
    caratula = _texto_pdf((carpetas / GI / f"{GI}.pdf").read_bytes())
    assert all(f in caratula for f in FACTURAS)
    with zipfile.ZipFile(io.BytesIO(r.zip)) as z:
        assert f"{GI}/{GI}.pdf" in z.namelist()


def _frena(db, glosas, **kw):  # noqa: F811
    with pytest.raises(rpe.NoSeMarca) as e:
        rpe.marcar_radicadas(
            db,
            glosas,
            YO,
            GI,
            entidad=ENTIDAD,
            evidencias=kw.pop("evidencias", [_pantallazo()]),
            **kw,
        )
    for g in glosas:
        db.refresh(g)
        assert g.workflow_state != "RADICADA_EN_EPS" or g.numero_radicado == "N° VIEJO", (
            f"{g.factura} no debía quedar radicada"
        )
    return e.value


def test_una_no_lista_frena_todas_y_dice_cual(db, carpetas):  # noqa: F811
    from app.services.veredicto_guardado import huella

    a = _nueva_glosa(db, factura=FACTURAS[0])
    b = _nueva_glosa(
        db, factura=FACTURAS[1], veredicto_radicar="NO_LISTO", veredicto_huella=huella(ESCRITO)
    )
    e = _frena(db, [a, b])
    assert e.motivo == "FRENOS" and e.codigo_http == 409
    assert f"{FACTURAS[1]} el escrito está NO LISTO PARA RADICAR" in e.mensaje
    assert FACTURAS[0] not in e.mensaje and "No se marcó ninguna" in e.mensaje
    assert not (carpetas / GI).exists()


def test_una_ya_radicada_frena_todas(db, carpetas):  # noqa: F811
    a = _nueva_glosa(db, factura=FACTURAS[0])
    b = _nueva_glosa(
        db, factura=FACTURAS[1], workflow_state="RADICADA_EN_EPS", numero_radicado="N° VIEJO"
    )
    e = _frena(db, [a, b])
    assert f"{FACTURAS[1]} ya está radicada (N° N° VIEJO)" in e.mensaje


def test_una_de_otra_entidad_frena_todas(db, carpetas):  # noqa: F811
    a = _nueva_glosa(db, factura=FACTURAS[0])
    otra = _nueva_glosa(db, factura="HUS0000990009", **NUEVA_EPS)
    e = _frena(db, [a, otra])
    assert e.motivo == "ENTIDADES" and "HUS0000990009 no es de FAMISANAR" in e.mensaje


def test_sin_respuesta_no_hay_pdf_y_no_se_marca(db, carpetas):  # noqa: F811
    a = _nueva_glosa(db, factura=FACTURAS[0])
    b = _nueva_glosa(db, factura=FACTURAS[1], dictamen="")
    e = _frena(db, [a, b])
    assert e.motivo == "SIN_PDF" and FACTURAS[1] in e.mensaje


def test_el_gi_la_evidencia_y_el_tope(db, carpetas):  # noqa: F811
    from app.services import carpeta_del_gi as cg

    glosas = _tres(db)
    with pytest.raises(cg.DatoMalo):
        rpe.marcar_radicadas(
            db, glosas, YO, "GI 33 5800", entidad=ENTIDAD, evidencias=[_pantallazo()]
        )
    with pytest.raises(cg.DatoMalo) as e:
        rpe.marcar_radicadas(db, glosas, YO, GI, entidad=ENTIDAD, evidencias=[])
    assert "Adjunte la evidencia" in str(e.value)
    with pytest.raises(cg.DatoMalo):
        rpe.marcar_radicadas(db, glosas, YO, GI, entidad=ENTIDAD, evidencias=[("virus.exe", b"x")])
    muchas = [_nueva_glosa(db, factura=f"HUS00009{n:05d}") for n in range(rpe.TOPE + 1)]
    e = _frena(db, muchas)
    assert e.motivo == "MUCHAS" and str(rpe.TOPE) in e.mensaje
    for g in glosas:
        db.refresh(g)
        assert g.workflow_state == "RESPONDIDA"


def test_si_la_carpeta_no_se_arma_quedan_radicadas_y_se_dice(db, carpetas, monkeypatch):  # noqa: F811
    from app.services import carpeta_del_gi as cg

    def sin_disco(*a, **k):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(cg, "armar_la_carpeta", sin_disco)
    glosas = _tres(db)
    r = rpe.marcar_radicadas(db, glosas, YO, GI, entidad=ENTIDAD, evidencias=[_pantallazo()])
    assert r.radicadas == FACTURAS and r.zip == b""
    assert "Quedaron radicadas con el GI-33-5800-2026" in r.aviso_carpeta
    assert "Carpeta del GI" in r.aviso_carpeta
    for g in glosas:
        db.refresh(g)
        assert g.workflow_state == "RADICADA_EN_EPS"


# ── La ruta ────────────────────────────────────────────────────────────────


def _marcar(client, glosas, confirmo=True, **datos):  # noqa: F811
    forma = {
        "entidad": ENTIDAD,
        "glosa_ids": ",".join(str(g.id) for g in glosas),
        "consecutivo": GI,
        "confirmo": "true" if confirmo else "false",
        **datos,
    }
    nombre, contenido = _pantallazo()
    return client.post(
        "/radicacion/entidades/marcar-radicadas",
        data=forma,
        files=[("archivos", (nombre, contenido, "image/png"))],
    )


def test_la_ruta_marca_y_baja_la_carpeta(client, db, carpetas):  # noqa: F811
    glosas = _tres(db)
    r = _marcar(client, glosas, fecha="2026-12-01")
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip"
    assert r.headers["content-disposition"] == f'attachment; filename="{GI}.zip"'
    assert r.headers["x-radicadas"] == "3" and r.headers["x-radicadas-gi"] == GI
    assert unquote(r.headers["x-radicadas-aviso"]) == ""
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert f"{GI}/{GI}.pdf" in z.namelist()
    for g in glosas:
        db.refresh(g)
        assert g.numero_radicado == GI


def test_la_ruta_pide_confirmar(client, db, carpetas):  # noqa: F811
    glosas = _tres(db)
    r = _marcar(client, glosas, confirmo=False)
    assert r.status_code == 400 and "Confirme que ya radicó" in r.json()["detail"]
    db.refresh(glosas[0])
    assert glosas[0].workflow_state == "RESPONDIDA"


def test_la_ruta_dice_por_que_no_marco(client, db, carpetas):  # noqa: F811
    a = _nueva_glosa(db, factura=FACTURAS[0])
    otra = _nueva_glosa(db, factura="HUS0000990009", **NUEVA_EPS)
    r = _marcar(client, [a, otra])
    d = r.json()["detail"]
    assert r.status_code == 409 and d["motivo"] == "ENTIDADES"
    r = _marcar(client, [a], consecutivo="GI-XX")
    assert r.status_code == 400


def test_el_gestor_no_marca_las_de_otro(client, db, carpetas):  # noqa: F811
    mia = _nueva_glosa(db, factura=FACTURAS[0])
    ajena = _nueva_glosa(db, factura=FACTURAS[1], auditor_email="otro@prueba.local")
    r = _marcar(client, [mia, ajena])
    d = r.json()["detail"]
    assert r.status_code == 403 and d["motivo"] == "NO_ES_SUYA" and FACTURAS[1] in d["mensaje"]
    db.refresh(mia)
    assert mia.workflow_state == "RESPONDIDA"


def test_la_ruta_con_la_carpeta_caida_baja_un_leame(client, db, carpetas, monkeypatch):  # noqa: F811
    from app.services import carpeta_del_gi as cg

    def sin_disco(*a, **k):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(cg, "armar_la_carpeta", sin_disco)
    r = _marcar(client, _tres(db))
    assert r.status_code == 200 and r.headers["x-radicadas"] == "3"
    assert "Quedaron radicadas" in unquote(r.headers["x-radicadas-aviso"])
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        leame = z.read("LEAME.txt").decode()
    assert all(f in leame for f in FACTURAS)


def test_los_usuarios_de_consulta_no_marcan(client, db, carpetas):  # noqa: F811
    from app.api.deps import get_usuario_actual
    from app.main import app

    consulta = UsuarioRecord(
        id=99, email="consulta@prueba.local", nombre="C", rol="VIEWER", activo=1
    )
    app.dependency_overrides[get_usuario_actual] = lambda: consulta
    r = _marcar(client, _tres(db))
    assert r.status_code == 403
