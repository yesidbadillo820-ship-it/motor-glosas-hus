"""Lo que la pantalla recibe cuando el motor no alcanza el servidor (18-11-2026).

«No se pudo mirar» no es «no hay»: con el servidor de soportes sin contestar,
«Revisar soportes» decía que a la factura le faltaba el XML, el RIPS y el CUV,
«Preparar paquete» dejaba una carpeta vacía encima del paquete bueno, «Armar
paquete» anotaba como armadas unas carpetas sin los soportes y «Actualizar el
informe» habría reemplazado el informe con uno hecho a ciegas. Lo de adentro
está en `tests/test_services/test_radicacion_sin_el_servidor_de_archivos.py`;
aquí, lo que viaja por las rutas hasta la pantalla.

Servidor de carpetas inventado, al que se le quita la entrada
(`tests/_servidor_caido.py`). Nada se envía a ninguna parte.
"""

from __future__ import annotations

import time
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.models.db import UsuarioRecord
from app.services import armar_paquete as ap
from app.services import informe_radicacion_y as svc
from app.services import paquete_radicacion as pr
from app.services import radicar_facturas as rf
from tests._servidor_caido import MENSAJE, tumbar_el_servidor
from tests.test_services.test_paquete_radicacion import HOY, armar_servidor, huellas

WINDOWS = f"Windows contestó: {MENSAJE}."
NO_LA_ABRE = (
    f"El motor no pudo abrir la carpeta de esta factura en el servidor de soportes. {WINDOWS}"
)


@pytest.fixture(scope="module")
def servidor(tmp_path_factory):
    s = armar_servidor(tmp_path_factory.mktemp("sin_servidor_api"))
    yield s
    s["db"].close()


@pytest.fixture
def cliente(servidor, tmp_path, monkeypatch):
    """El motor mirando el servidor inventado, con su carpeta de paquetes."""
    import app.database as base_de_datos
    import app.services.soportes_autodiscovery_service as sas
    from app.api.deps import get_usuario_actual
    from app.main import app

    libre = {"estado": "LIBRE", "avance": "", "resultado": None, "error": None, "pedidas": []}
    monkeypatch.setattr(pr, "_ESTADO", dict(pr._ESTADO) | libre)
    monkeypatch.setattr(ap, "_ESTADO", dict(ap._ESTADO) | {"estado": "LIBRE"})
    monkeypatch.setattr(svc, "_ESTADO", dict(svc._ESTADO) | {"estado": "LIBRE", "error": None})
    monkeypatch.setattr(svc, "_guardar_estado", lambda: None)
    monkeypatch.setattr(sas, "get_indexer", lambda: servidor["indice"])
    monkeypatch.setattr(svc, "carpeta_informes", lambda: servidor["destino"].parent)
    monkeypatch.setattr(svc, "carpeta_notificaciones", lambda: None)
    monkeypatch.setattr(ap, "carpeta_paquetes", lambda: tmp_path / "RADICACION")
    monkeypatch.setattr(ap, "_raiz_net22", lambda: str(servidor["net22"]))
    monkeypatch.setattr(rf, "hoy", lambda: HOY)
    monkeypatch.setattr(base_de_datos, "SessionLocal", lambda: servidor["db"])
    monkeypatch.setattr(servidor["db"], "close", lambda: None)
    u = UsuarioRecord(
        id=1, email="auditor@hus.gov.co", nombre="La radicadora", rol="AUDITOR", activo=1
    )
    app.dependency_overrides[get_db] = lambda: iter([servidor["db"]]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: u
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _esperar(cliente, ruta: str, mientras: str) -> dict:
    for _ in range(400):
        e = cliente.get(ruta).json()
        if e["estado"] != mientras:
            return e
        time.sleep(0.05)
    raise AssertionError(f"No terminó: {e}")


def test_revisar_soportes_dice_que_no_pudo_revisar_y_no_que_falta(cliente, servidor, monkeypatch):
    bien = cliente.get("/radicacion-y/asistente/factura/HUS920001").json()
    assert bien["paquete"]["estado"] == "PARA REVISAR" and bien["sin_mirar"] == ""
    tumbar_el_servidor(monkeypatch, servidor["raiz"])
    r = cliente.get("/radicacion-y/asistente/factura/HUS920001")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["paquete"]["estado"] == "NO SE PUDO REVISAR"
    assert d["paquete"]["pendiente"][0].startswith(NO_LA_ABRE)
    assert d["sin_mirar"] == NO_LA_ABRE
    assert {o["estado"] for o in d["obligatorios"]} == {"NO SE PUDO MIRAR"}
    assert d["faltantes"] == [] and d["cuenta"]["faltantes"] == 0
    # Los documentos que el motor ya conocía siguen a la vista.
    assert d["cuenta"]["documentos"] == 3


def test_preparar_paquete_no_deja_una_carpeta_vacia_encima_de_la_buena(
    cliente, servidor, tmp_path, monkeypatch
):
    ruta = "/radicacion-y/asistente/paquete"
    assert cliente.post(ruta, json={"facturas": ["HUS920001"]}).status_code == 200
    bueno = _esperar(cliente, f"{ruta}/estado", "PREPARANDO")
    assert bueno["estado"] == "LISTO" and bueno["resultado"]["completos"] == 1
    antes = huellas(tmp_path / "RADICACION")
    tumbar_el_servidor(monkeypatch, servidor["raiz"])
    r = cliente.post(ruta, json={"facturas": ["HUS920001"], "de_nuevo": True})
    assert r.status_code == 200, r.text
    e = _esperar(cliente, f"{ruta}/estado", "PREPARANDO")
    assert e["estado"] == "LISTO", e
    res = e["resultado"]
    assert (res["no_preparadas"], res["sin_archivos"], res["con_zip"]) == (1, 0, 0)
    (f,) = res["facturas"]
    assert f["estado"] == "NO SE PREPARÓ"
    assert f["pendiente"] == [
        f"{NO_LA_ABRE} No se armó el paquete: el que ya tenía quedó como estaba. Vuelva a "
        "prepararlo cuando el servidor conteste."
    ]
    assert huellas(tmp_path / "RADICACION") == antes
    # Y la pantalla sigue ofreciendo el paquete bueno.
    guardado = cliente.get(f"{ruta}/de/HUS920001").json()
    assert guardado["hay"] is True and guardado["estado"] == "COMPLETO"


def test_actualizar_el_informe_no_reemplaza_el_que_habia(cliente, servidor, monkeypatch):
    antes = huellas(servidor["destino"].parent)
    tumbar_el_servidor(monkeypatch, servidor["raiz"])
    assert cliente.post("/radicacion-y/generar").status_code == 200
    e = _esperar(cliente, "/radicacion-y/estado", "GENERANDO")
    assert e["estado"] == "ERROR"
    assert e["error"] == (
        "El motor no alcanza el servidor de soportes en este momento, así que el informe no "
        f"se actualizó: sigue valiendo el anterior. {WINDOWS} Vuelva a oprimir «Actualizar el "
        "informe» cuando el servidor conteste."
    )
    assert huellas(servidor["destino"].parent) == antes
    # «Radicación y plazos» sigue mostrando lo del informe anterior.
    assert cliente.get("/radicacion-y/asistente").json()["hay"] is True


def test_armar_paquete_del_paso_2_lo_dice_y_no_arma(tmp_path, monkeypatch):
    """«Radicar facturas nuevas», paso 2. Antes contestaba «1 armada» de una
    carpeta sin el soporte de Y:, y después «ya tiene su paquete armado»."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.api.deps import get_usuario_actual
    from app.database import Base
    from app.main import app

    destino, net22, y = tmp_path / "RADICACION", tmp_path / "net22", tmp_path / "Y"
    carpeta = net22 / "pdf" / "2026" / "10" / "01" / "HUS571114"
    carpeta.mkdir(parents=True)
    with zipfile.ZipFile(carpeta / "HUS571114.zip", "w") as z:
        z.writestr("HUS571114.pdf", "%PDF")
        z.writestr("RIPS_900006037_HUS571114.json", "{}")
    soporte = y / "11. NOVIEMBRE 2026 - SOPORTES RADICACION" / "COOSALUD" / "HUS571114"
    soporte.mkdir(parents=True)
    (soporte / "HEV_900006037_HUS571114.pdf").write_text("historia", encoding="utf-8")
    contenido = {
        "generado_en": "2026-11-04T15:41:00",
        "filas": [
            {
                "factura": "HUS571114",
                "entidad": "COOSALUD",
                "mes": "2026-11",
                "estado": "LISTA",
                "valor": 100.0,
                "f_factura": "2026-10-01",
                "archivos": [str(soporte / "HEV_900006037_HUS571114.pdf")],
            }
        ],
    }
    monkeypatch.setenv("RADICACION_PAQUETES_ROOT", str(destino))
    monkeypatch.setattr(ap, "_raiz_net22", lambda: str(net22))
    monkeypatch.setattr(ap, "_raices_de_origen", lambda raiz: [str(net22), str(y)])
    monkeypatch.setattr(ap, "carpeta_de_soportes", lambda: str(y))
    monkeypatch.setattr(rf, "leer", lambda origen=None: contenido)
    monkeypatch.setattr(ap, "_ESTADO", dict(ap._ESTADO) | {"estado": "LIBRE", "error": None})
    monkeypatch.setattr(pr, "_ESTADO", dict(pr._ESTADO) | {"estado": "LIBRE"})
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    sesion = sessionmaker(bind=eng)()
    u = UsuarioRecord(id=1, email="auditor@hus.gov.co", nombre="A", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: sesion
    app.dependency_overrides[get_usuario_actual] = lambda: u
    pedido = {"entidad": "COOSALUD", "mes": "2026-11"}
    try:
        with TestClient(app) as c:
            with monkeypatch.context() as m:
                tumbar_el_servidor(m, y)
                assert c.post("/radicar-facturas/armar", json=pedido).status_code == 200
                e = _esperar(c, "/radicar-facturas/armar/estado", "ARMANDO")
            assert e["estado"] == "ERROR", e
            assert e["error"] == (
                f"El motor no alcanza el servidor de soportes en este momento. {WINDOWS} No se "
                "armó ningún paquete: los que ya había quedaron como estaban. Vuelva a oprimir "
                "«Armar paquete» cuando el servidor conteste."
            )
            assert not (destino / "COOSALUD").exists()
            # Con el servidor de vuelta se arma, y con el soporte de Y:.
            assert c.post("/radicar-facturas/armar", json=pedido).status_code == 200
            e = _esperar(c, "/radicar-facturas/armar/estado", "ARMANDO")
            assert e["estado"] == "LISTO", e
            assert (e["resultado"]["armadas"], e["resultado"]["ya_estaban"]) == (1, 0)
            (dia,) = (destino / "COOSALUD").iterdir()
            assert (dia / "HUS571114" / "HEV_900006037_HUS571114.pdf").is_file()
    finally:
        app.dependency_overrides.clear()
        sesion.close()
