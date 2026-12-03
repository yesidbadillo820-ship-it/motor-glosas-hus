"""El ZIP de COOSALUD entra por «Subir Excel» (CO-32, Parte 1, 03-12-2026).

Yesid: «que todo esto no sea aparte que se integre bien con lo que ya tenemos hoy en el
motor». El paquete es un proceso más de la entrada única: con su código, su historial,
su resultado y sus descargas. La radicación (CO-04) sale de la hoja que se sube con el
ZIP o de los libros de Cartera que ya se subieron a «Subir Excel».

El proceso corre en un hilo en el motor de verdad; aquí corre en el mismo hilo.
"""

from __future__ import annotations

import io
import zipfile
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import ProcesoEntradaRecord, UsuarioRecord
from app.services import paquete_coosalud, procesos_entrada
from app.services.entrada_unica import TIPO_LIBRO_CARTERA
from tests.test_services.test_paquete_coosalud import _libro_de_cartera, _zip_vco

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def base(monkeypatch, tmp_path):
    monkeypatch.setenv("ENTRADA_UNICA_DIR", str(tmp_path / "entrada"))
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine)
    monkeypatch.setattr(procesos_entrada, "fabrica_sesion", fabrica)
    monkeypatch.setattr(
        paquete_coosalud,
        "lanzar",
        lambda pid, *, fecha_cargue, hojas: paquete_coosalud.correr(
            pid, fecha_cargue=fecha_cargue, hojas=hojas, hoy=date(2026, 12, 9)
        ),
    )
    s = fabrica()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


COORD = UsuarioRecord(id=7, email="coord@hus.test", nombre="coord", rol="COORDINADOR", activo=1)


@pytest.fixture
def cliente(base):
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_db] = lambda: base
    app.dependency_overrides[get_usuario_actual] = lambda: COORD
    yield TestClient(app)
    app.dependency_overrides.clear()


def _subir(c, tmp_path, *, con_hoja=True, fecha="26/11/2026"):
    files = [("archivo", ("COOSALUD_25-11-2026.zip", _zip_vco(), "application/zip"))]
    if con_hoja:
        libro = _libro_de_cartera(tmp_path / "GLOSAS_Y_DEVOLUCIONES_25_NOV.xlsx")
        files.append(("hojas", (libro.name, libro.read_bytes(), XLSX)))
    return c.post("/entrada-unica/procesos", files=files, data={"fecha_cargue": fecha})


def test_el_zip_de_vco_sale_armado_desde_subir_excel(cliente, tmp_path):
    r = _subir(cliente, tmp_path)
    assert r.status_code == 202, r.text
    pid = r.json()["id"]
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    assert d["estado"] == "TERMINADO", d.get("error")
    assert d["tipo_archivo"] == paquete_coosalud.TIPO
    res = d["resultado"]
    assert res["facturas"] == 4 and res["glosas"] == 7
    assert res["verificacion"]["verde"] is True
    assert res["radicacion"]["fuentes"] == [
        {"etiqueta": "Hoja subida con el paquete: GLOSAS_Y_DEVOLUCIONES_25_NOV.xlsx", "facturas": 3}
    ]
    # El historial dice lo que se hizo, como en un libro (PRI-07).
    acciones = [e["accion"] for e in d["historial"]]
    assert acciones[0] == "RECIBIDO" and acciones[-1] == "TERMINADO"
    assert any("Planilla de VCO VERDE" in e["detalle"] for e in d["historial"])
    # En la lista de procesos sale como uno más, con sus facturas.
    lista = cliente.get("/entrada-unica/procesos").json()["procesos"]
    assert lista[0]["id"] == pid and lista[0]["resumen"]["facturas"] == 4


def test_se_baja_todo_y_cada_archivo(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    z = cliente.get(f"/entrada-unica/procesos/{pid}/paquete/zip")
    assert z.status_code == 200
    with zipfile.ZipFile(io.BytesIO(z.content)) as zf:
        assert "RESPUESTAS GLOSAS COOSALUD 26-11-2026.xlsx" in zf.namelist()
        assert "LEEME.txt" in zf.namelist()
    leeme = cliente.get(
        f"/entrada-unica/procesos/{pid}/paquete/archivo", params={"ruta": "LEEME.txt"}
    )
    assert leeme.status_code == 200 and "VERDE" in leeme.text
    # Solo los archivos de la entrega: nada de rutas para salirse de la carpeta.
    afuera = cliente.get(
        f"/entrada-unica/procesos/{pid}/paquete/archivo", params={"ruta": "../PAQUETE VCO.zip"}
    )
    assert afuera.status_code == 404


def test_lo_del_libro_no_se_ofrece_en_un_paquete(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    assert cliente.get(f"/entrada-unica/procesos/{pid}/reporte").status_code == 409
    assert cliente.get(f"/entrada-unica/procesos/{pid}/avance").status_code == 409
    assert cliente.post(f"/entrada-unica/procesos/{pid}/masivo-del-ing", json={}).status_code == 409
    assert cliente.get(f"/entrada-unica/procesos/{pid}/envios").status_code == 409


def test_sin_hoja_toma_el_libro_que_ya_se_subio_y_se_puede_volver_a_armar(cliente, base, tmp_path):
    # Sin ningún libro: el paquete sale, pero sin planilla de VCO (CO-04, CO-06).
    pid = _subir(cliente, tmp_path, con_hoja=False).json()["id"]
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    assert d["estado"] == "TERMINADO"
    assert d["resultado"]["radicacion"]["planilla"] is False
    # Ahora se sube el libro de Cartera por «Subir Excel» (queda guardado en el motor).
    libro = ProcesoEntradaRecord(
        codigo="PRC-LIBRO",
        usuario_email=COORD.email,
        archivo_nombre="GLOSAS_Y_DEVOLUCIONES_25_NOV.xlsx",
        archivo_sha256="a" * 64,
        tipo_archivo=TIPO_LIBRO_CARTERA,
        estado=procesos_entrada.TERMINADO,
        creado_en=datetime(2026, 11, 25, 9, 0),
    )
    base.add(libro)
    base.commit()
    ruta = procesos_entrada._carpeta_libros() / procesos_entrada._nombre_del_libro(libro)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    _libro_de_cartera(ruta)
    # Y se vuelve a armar el mismo paquete, sin subir el ZIP otra vez.
    r = cliente.post(f"/entrada-unica/procesos/{pid}/paquete", data={"fecha_cargue": "26/11/2026"})
    assert r.status_code == 202, r.text
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    assert d["estado"] == "TERMINADO"
    rad = d["resultado"]["radicacion"]
    assert rad["planilla"] is True and rad["con"] == 3
    assert rad["fuentes"][0]["etiqueta"].startswith("Libro de Cartera PRC-LIBRO")
    assert any("Se vuelve a armar" in e["detalle"] for e in d["historial"])


def test_un_zip_que_no_es_de_vco_se_dice_al_subirlo(cliente):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("factura.pdf", b"%PDF")
    r = cliente.post(
        "/entrada-unica/procesos",
        files={"archivo": ("otra cosa.zip", b.getvalue(), "application/zip")},
    )
    assert r.status_code == 400
    assert "no trae los archivos de VCO" in r.json()["detail"]
    r = cliente.post(
        "/entrada-unica/procesos", files={"archivo": ("notas.txt", b"hola", "text/plain")}
    )
    assert r.status_code == 400
    assert "ZIP de COOSALUD" in r.json()["detail"]


# ── Parte 2: contestar en VCO desde el paquete, por la cola de Lotes ─────────


def test_el_piloto_y_el_resto_salen_a_la_cola_de_vco(cliente, base, tmp_path):
    from app.models.db import LOTE_ESTADO_COMPLETADO, FacturaLoteRecord, LoteRecord

    pid = _subir(cliente, tmp_path).json()["id"]
    r = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/vco", json={})
    assert r.status_code == 201, r.text
    # El piloto es el del paquete: pequeño, sin calidad ni soportes (CO-10).
    assert r.json()["piloto"] == "HUS560001" and r.json()["facturas"] == 1
    lote = base.get(LoteRecord, r.json()["lote"])
    assert lote.pagador == "COOSALUD" and lote.hoja == "BASE"
    # Con la calidad incluida: la extemporánea va con RE9502 y la de a tiempo queda
    # para las médicas (así se corrieron los paquetes del 09-10 y del 09-11).
    assert lote.incluir_calidad == 1
    assert lote.nombre_archivo == "RESPUESTAS GLOSAS COOSALUD 26-11-2026.xlsx"
    # Mientras está en la cola, no sale otro.
    otra = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/vco", json={})
    assert otra.status_code == 409 and "todavía está en la cola" in otra.json()["detail"]
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    vivos = d["resultado"]["lotes_vco_vivos"]
    assert [(x["id"], x["piloto"], x["estado"], x["pendientes"]) for x in vivos] == [
        (lote.id, "HUS560001", "EN_COLA", 1)
    ]
    assert any("Mandó a VCO el piloto HUS560001" in e["detalle"] for e in d["historial"])
    # El robot termina el piloto; se revisa en el portal y sale el resto.
    lote.estado = LOTE_ESTADO_COMPLETADO
    base.query(FacturaLoteRecord).filter(FacturaLoteRecord.lote_id == lote.id).update(
        {"estado": "OK"}
    )
    base.commit()
    resto = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/vco", json={"resto": True})
    assert resto.status_code == 201, resto.text
    assert resto.json()["piloto"] is None
    # La sin radicación no va: el robot ignora la glosa sin respuesta.
    assert resto.json()["facturas"] == 3
    vivos = cliente.get(f"/entrada-unica/procesos/{pid}").json()["resultado"]["lotes_vco_vivos"]
    assert [x["piloto"] for x in vivos] == ["HUS560001", None]
    assert vivos[0]["listas"] == 1


def test_sin_planilla_no_se_manda_a_vco(cliente, tmp_path):
    pid = _subir(cliente, tmp_path, con_hoja=False).json()["id"]
    r = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/vco", json={})
    assert r.status_code == 409
    assert "No salió la planilla de VCO" in r.json()["detail"]


def test_volver_a_armar_no_olvida_lo_que_salio_a_vco(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    lote = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/vco", json={}).json()["lote"]
    assert cliente.post(f"/entrada-unica/procesos/{pid}/paquete", data={}).status_code == 202
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    assert d["estado"] == "TERMINADO"
    assert [x["id"] for x in d["resultado"]["lotes_vco_vivos"]] == [lote]
