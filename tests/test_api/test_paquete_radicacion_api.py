"""Las rutas de «Preparar paquete de radicación» (17-11-2026, RF-17).

Lo que la pantalla le pide al motor: preparar el paquete de una factura o de
varias, cómo va, qué quedó y las descargas (el comprimido, la validación con
su índice, el informe del pedido y todo junto). Aquí corre el trabajo de
verdad, en segundo plano y contra carpetas inventadas (Yesid: «No declares una
funcionalidad terminada si solamente existe el botón o la interfaz y todavía no
está conectada al proceso real»).

Servidor de carpetas inventado: el de
`tests/test_services/test_paquete_radicacion.py`. Nada se envía a ninguna parte.
"""

from __future__ import annotations

import time
import zipfile
from datetime import date, datetime, timezone
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.database import get_db
from app.models.db import RadicacionFacturaMarcaRecord, UsuarioRecord
from app.services import armar_paquete as ap
from app.services import asistente_radicacion as asi
from app.services import informe_radicacion_y as svc
from app.services import paquete_radicacion as pr
from app.services import radicar_facturas as rf
from tests.test_services.test_paquete_radicacion import E_ASMET, HOY, armar_servidor

RUTA = "/radicacion-y/asistente/paquete"


@pytest.fixture(scope="module")
def servidor(tmp_path_factory):
    s = armar_servidor(tmp_path_factory.mktemp("paquetes_api"))
    yield s
    s["db"].close()


def _app(db, rol="AUDITOR"):
    from app.api.deps import get_usuario_actual
    from app.main import app

    u = UsuarioRecord(id=1, email="auditor@hus.gov.co", nombre="La radicadora", rol=rol, activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: u
    return app


@pytest.fixture
def paquetes(servidor, tmp_path, monkeypatch):
    """La carpeta de los paquetes de esta prueba, y el motor mirando el
    servidor inventado."""
    import app.services.soportes_autodiscovery_service as sas

    destino = tmp_path / "RADICACION"
    libre = {"estado": "LIBRE", "avance": "", "resultado": None, "error": None, "pedidas": []}
    monkeypatch.setattr(pr, "_ESTADO", dict(pr._ESTADO) | libre)
    monkeypatch.setattr(ap, "_ESTADO", dict(ap._ESTADO) | {"estado": "LIBRE"})
    monkeypatch.setattr(sas, "get_indexer", lambda: servidor["indice"])
    monkeypatch.setattr(svc, "carpeta_informes", lambda: servidor["destino"].parent)
    monkeypatch.setattr(ap, "carpeta_paquetes", lambda: destino)
    monkeypatch.setattr(ap, "_raiz_net22", lambda: str(servidor["net22"]))
    monkeypatch.setattr(rf, "hoy", lambda: HOY)
    return destino


@pytest.fixture
def cliente(servidor, paquetes):
    app = _app(servidor["db"])
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _esperar(cliente) -> dict:
    for _ in range(400):
        e = cliente.get(f"{RUTA}/estado").json()
        if e["estado"] != "PREPARANDO":
            return e
        time.sleep(0.05)
    raise AssertionError(f"No terminó: {e}")


def _preparar(cliente, facturas, **mas) -> dict:
    r = cliente.post(RUTA, json={"facturas": facturas} | mas)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] in ("PREPARANDO", "LISTO")
    e = _esperar(cliente)
    assert e["estado"] == "LISTO", e
    return e


def test_preparar_una_factura_de_punta_a_punta(cliente, paquetes):
    e = _preparar(cliente, ["HUS0000920001"])
    assert e["quien"] == "La radicadora" and e["facturas"] == 1 and e["inicio"] and e["fin"]
    r = e["resultado"]
    assert (r["pedidas"], r["completos"], r["con_zip"]) == (1, 1, 1)
    assert r["carpeta"] == str(paquetes) and r["fecha"] == "2026-11-04"
    (f,) = r["facturas"]
    assert set(f) == {
        "factura",
        "entidad",
        "estado",
        "pendiente",
        "avisos",
        "como",
        "como_texto",
        "carpeta",
        "dia",
        "zip",
        "sin_zip",
        "validacion",
        "instructivo",
        "cambios",
        "documentos",
        "no_copiados",
        "obligatorios",
        "preparado_en",
        "pedido_por",
    }
    assert (f["factura"], f["entidad"], f["estado"]) == ("HUS920001", E_ASMET, "COMPLETO")
    assert f["pedido_por"] == "La radicadora"
    assert f["zip"]["nombre"] == "900006037_HUS920001.zip"
    assert f["instructivo"]["entidad"] == "ASMET SALUD"
    assert (paquetes / E_ASMET / "2026-11-04" / "HUS920001").is_dir()
    # El NIT de la entidad es para escoger su instructivo: no sale a la pantalla.
    assert "900935126" not in str(e)

    # Lo que quedó se lee de la carpeta, y se puede bajar.
    guardado = cliente.get(f"{RUTA}/de/HUS920001").json()
    assert guardado["hay"] is True and guardado["validado"] is True
    assert (guardado["estado"], guardado["zip"]) == ("COMPLETO", "900006037_HUS920001.zip")
    assert guardado["validacion"] == "VALIDACION_HUS920001.xlsx"
    comprimido = cliente.get(f"{RUTA}/zip", params={"factura": "HUS920001"})
    assert comprimido.status_code == 200
    assert comprimido.headers["content-type"] == "application/zip"
    assert "900006037_HUS920001.zip" in comprimido.headers["content-disposition"]
    with zipfile.ZipFile(BytesIO(comprimido.content)) as z:
        assert sorted(z.namelist()) == [
            "EPI_900006037_HUS920001.pdf",
            "HEV_900006037_HUS920001.pdf",
            "HUS920001.pdf",
        ]
    validacion = cliente.get(f"{RUTA}/validacion", params={"factura": "920001"})
    assert validacion.status_code == 200
    libro = load_workbook(BytesIO(validacion.content), read_only=True)
    assert libro.sheetnames == ["VALIDACION", "DOCUMENTOS", "NO_SE_COPIARON", "LEAME"]


def test_varias_de_una_vez_con_su_informe_y_todo_junto(cliente):
    e = _preparar(cliente, ["920001", "920003", "920011", "HUS999999"])
    r = e["resultado"]
    assert [(f["factura"], f["estado"]) for f in r["facturas"]] == [
        ("HUS920001", "COMPLETO"),
        ("HUS920003", "INCOMPLETO"),
        ("HUS920011", asi.PAQUETE_SIN_ARCHIVOS),
        ("HUS999999", pr.NO_SE_PREPARO),
    ]
    assert (r["completos"], r["incompletos"], r["sin_archivos"], r["no_preparadas"]) == (1, 1, 1, 1)
    # El incompleto no tiene comprimido, y la ruta lo dice.
    sin = cliente.get(f"{RUTA}/zip", params={"factura": "920003"})
    assert sin.status_code == 404 and "no tiene comprimido" in sin.json()["detail"]
    assert cliente.get(f"{RUTA}/validacion", params={"factura": "920003"}).status_code == 200

    informe = cliente.get(f"{RUTA}/informe", params={"pedido": e["inicio"]})
    assert informe.status_code == 200
    assert "VALIDACION_DE_PAQUETES_2026-11-04.xlsx" in informe.headers["content-disposition"]
    filas = list(
        load_workbook(BytesIO(informe.content), read_only=True)["PAQUETES"].iter_rows(
            values_only=True
        )
    )
    assert [f[1] for f in filas[1:]] == ["HUS920001", "HUS920003", "HUS920011", "HUS999999"]
    todo = cliente.get(f"{RUTA}/todo", params={"pedido": e["inicio"]})
    assert todo.status_code == 200
    assert "PAQUETES_DE_RADICACION_2026-11-04.zip" in todo.headers["content-disposition"]
    with zipfile.ZipFile(BytesIO(todo.content)) as z:
        nombres = z.namelist()
    assert f"{E_ASMET}/900006037_HUS920001.zip" in nombres
    assert "INFORME_DE_VALIDACION.xlsx" in nombres


def test_las_descargas_de_un_pedido_no_entregan_el_de_otra_persona(cliente):
    e = _preparar(cliente, ["920001"])
    for cual in ("informe", "todo"):
        r = cliente.get(f"{RUTA}/{cual}", params={"pedido": "2026-11-04T08:00:00"})
        assert r.status_code == 409, cual
        assert "ya no está en la memoria del motor" in r.json()["detail"]
        assert cliente.get(f"{RUTA}/{cual}", params={"pedido": e["inicio"]}).status_code == 200


def test_la_que_el_radicador_marco_radicada_no_se_toca(cliente, servidor, paquetes):
    db = servidor["db"]
    marca = RadicacionFacturaMarcaRecord(
        factura="HUS920002",
        clave="920002",
        entidad="MUTUAL SER",
        fecha_radicacion=date(2026, 11, 3),
        marcada_por="La radicadora",
    )
    db.add(marca)
    db.commit()
    try:
        e = _preparar(cliente, ["920002", "920004"])
    finally:
        db.delete(marca)
        db.commit()
    uno, dos = e["resultado"]["facturas"]
    assert uno["estado"] == pr.NO_SE_PREPARO
    assert "marcada como radicada en el paso 3" in uno["pendiente"][0]
    assert not (paquetes / "MUTUAL SER").exists()
    assert dos["estado"] == "COMPLETO"


def test_armar_de_nuevo_llega_al_trabajo(cliente):
    _preparar(cliente, ["920003"])
    e = _preparar(cliente, ["920003"], de_nuevo=True)
    assert e["resultado"]["facturas"][0]["como"] == pr.ARMADO_DE_Y


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"facturas": []},
        {"facturas": [""]},
        {"facturas": ["x" * 41]},
        {"facturas": [str(930000 + i) for i in range(101)]},
        {"facturas": ["sin número", "tampoco"]},
        {},
    ],
)
def test_lo_que_no_se_puede_pedir_se_rechaza(cliente, cuerpo):
    r = cliente.post(RUTA, json=cuerpo)
    assert r.status_code == 422, r.text
    assert cliente.get(f"{RUTA}/estado").json()["estado"] == "LIBRE"


def test_si_el_paso_2_esta_armando_contesta_409_y_dice_de_quien_es(cliente, monkeypatch):
    monkeypatch.setattr(
        ap,
        "_ESTADO",
        dict(ap._ESTADO)
        | {"estado": "ARMANDO", "entidad": "NUEVA EPS", "mes": "2026-11", "quien": "Karin"},
    )
    r = cliente.post(RUTA, json={"facturas": ["920001"]})
    assert r.status_code == 409
    assert "armando el paquete de NUEVA EPS" in r.json()["detail"]
    assert "pidió Karin" in r.json()["detail"]


def test_la_factura_sin_paquete_y_el_numero_que_no_lo_es(cliente):
    assert cliente.get(f"{RUTA}/de/HUS920006").json() == {
        "hay": False,
        "factura": "",
        "entidad": "",
        "dia": "",
        "carpeta": "",
        "validado": False,
        "estado": "",
        "pendiente": [],
        "avisos": [],
        "preparado_en": None,
        "pedido_por": "",
        "zip": "",
        "validacion": "",
    }
    assert cliente.get(f"{RUTA}/de/sin-numero").status_code == 422
    for cual in ("zip", "validacion"):
        assert cliente.get(f"{RUTA}/{cual}", params={"factura": "920006"}).status_code == 404
        assert cliente.get(f"{RUTA}/{cual}", params={"factura": "sin número"}).status_code == 422
        assert cliente.get(f"{RUTA}/{cual}").status_code == 422


def test_quien_solo_consulta_no_prepara_ni_baja(servidor, paquetes):
    app = _app(servidor["db"], rol="VIEWER")
    try:
        with TestClient(app) as c:
            assert c.post(RUTA, json={"facturas": ["920001"]}).status_code == 403
            for ruta in (
                f"{RUTA}/estado",
                f"{RUTA}/de/HUS920001",
                f"{RUTA}/zip?factura=920001",
                f"{RUTA}/validacion?factura=920001",
                f"{RUTA}/informe?pedido=x",
                f"{RUTA}/todo?pedido=x",
            ):
                assert c.get(ruta).status_code == 403, ruta
    finally:
        app.dependency_overrides.clear()
    assert not paquetes.exists()


# ── La marca del radicador en «Radicación y plazos» (17-11-2026, recorrido) ──
#
# Al recorrer la cadena con una factura de prueba: se marcó radicada en el paso
# 3 de «Radicar facturas nuevas» y «Radicación y plazos» la siguió mostrando
# como «lista para radicar», sin decir que ya estaba marcada. El informe no la
# ve radicada hasta que el DGH la reciba; la marca sí se sabe, y ahora se dice.

ASISTENTE = "/radicacion-y/asistente"
LA_MARCA = {
    "fecha_radicacion": "2026-11-04",
    "radicado": "RAD-2026-0001",
    "marcada_por": "La radicadora",
}


@pytest.fixture
def marcada(servidor):
    """La 920002 (MUTUAL SER, lista para radicar), marcada radicada en el paso 3."""
    db = servidor["db"]
    marca = RadicacionFacturaMarcaRecord(
        factura="HUS920002",
        clave="920002",
        entidad="MUTUAL SER",
        fecha_radicacion=date(2026, 11, 4),
        radicado="RAD-2026-0001",
        marcada_por="La radicadora",
    )
    db.add(marca)
    db.commit()
    yield marca
    db.delete(marca)
    db.commit()


def _hallazgo(cliente, codigo: str) -> dict:
    datos = cliente.get(ASISTENTE).json()
    assert datos["hay"]
    return next(h for g in datos["grupos"] for h in g["hallazgos"] if h["codigo"] == codigo)


def test_sin_marcas_la_lista_no_dice_nada_de_mas(cliente):
    assert _hallazgo(cliente, "LISTA")["ya_marcadas"] == 0


def test_la_lista_dice_cuantas_marco_ya_el_radicador(cliente, servidor):
    antes = _hallazgo(cliente, "LISTA")
    db = servidor["db"]
    marca = RadicacionFacturaMarcaRecord(
        factura="HUS920002",
        clave="920002",
        entidad="MUTUAL SER",
        fecha_radicacion=date(2026, 11, 4),
    )
    db.add(marca)
    db.commit()
    try:
        despues = _hallazgo(cliente, "LISTA")
    finally:
        db.delete(marca)
        db.commit()
    assert despues["ya_marcadas"] == 1
    # La cifra y la frase son las del informe: él todavía no la ve radicada.
    assert (despues["facturas"], despues["frase"]) == (antes["facturas"], antes["frase"])


def test_cada_factura_de_la_lista_trae_su_marca(cliente, marcada):
    d = cliente.get(f"{ASISTENTE}/facturas", params={"hallazgo": "LISTA"}).json()
    por = {f["factura"]: f["marca"] for f in d["filas"]}
    assert por["HUS920002"] == LA_MARCA
    assert len(por) > 1 and all(m is None for n, m in por.items() if n != "HUS920002")


def test_el_detalle_de_la_factura_dice_que_ya_se_marco(cliente, marcada):
    assert cliente.get(f"{ASISTENTE}/factura/920002").json()["marca"] == LA_MARCA
    assert cliente.get(f"{ASISTENTE}/factura/HUS0000920002").json()["marca"] == LA_MARCA
    assert cliente.get(f"{ASISTENTE}/factura/920004").json()["marca"] is None


def test_una_marca_quitada_ya_no_se_dice(cliente, servidor, marcada):
    marcada.quitada_en = datetime.now(timezone.utc)
    servidor["db"].commit()
    assert _hallazgo(cliente, "LISTA")["ya_marcadas"] == 0
    assert cliente.get(f"{ASISTENTE}/factura/920002").json()["marca"] is None
    d = cliente.get(f"{ASISTENTE}/facturas", params={"hallazgo": "LISTA"}).json()
    assert all(f["marca"] is None for f in d["filas"])


def test_solo_se_cuenta_en_lo_que_falta_por_radicar(servidor):
    """La 920010 ya está radicada para el informe: su marca no suma en ninguna
    lista. Y con miles de marcas se pregunta de a 500."""
    origen = servidor["destino"]
    assert asi.marcadas_por_lista({"920002", "920010"}, origen) == {"LISTA": 1}
    assert asi.marcadas_por_lista(set(), origen) == {}
    assert asi.marcadas_por_lista({"999999", ""}, origen) == {}
    muchas = {str(n) for n in range(800000, 801300)} | {"920002", "920004"}
    assert asi.marcadas_por_lista(muchas, origen) == {"LISTA": 2}
    assert asi.LISTA in asi.SIN_RADICAR and asi.RADICADA_TARDE not in asi.SIN_RADICAR


def test_las_claves_vivas_no_traen_las_quitadas(servidor):
    from app.services import radicar_marcas

    db = servidor["db"]
    viva = RadicacionFacturaMarcaRecord(
        factura="HUS920004", clave="920004", entidad="NUEVA EPS", fecha_radicacion=date(2026, 11, 4)
    )
    quitada = RadicacionFacturaMarcaRecord(
        factura="HUS920006",
        clave="920006",
        entidad="SUMIMEDICAL",
        fecha_radicacion=date(2026, 11, 4),
        quitada_en=datetime.now(timezone.utc),
    )
    db.add_all([viva, quitada])
    db.commit()
    try:
        assert radicar_marcas.claves_vivas(db) == {"920004"}
        assert radicar_marcas.en_claro(viva) == {
            "fecha_radicacion": "2026-11-04",
            "radicado": "",
            "marcada_por": "",
        }
    finally:
        db.delete(viva)
        db.delete(quitada)
        db.commit()
