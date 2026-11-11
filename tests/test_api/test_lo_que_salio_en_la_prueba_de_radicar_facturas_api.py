"""Lo que salió en la prueba y error de «Radicar facturas nuevas» (10-11-2026):
las rutas (`app/api/routers/radicar_facturas.py`).

Yesid, 11-11-2026: «Sigue con todos los arreglos». Carpetas inventadas en una
temporal y una base de datos en memoria.
"""

from __future__ import annotations

import io
import json
from datetime import date

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import UsuarioRecord
from app.services import armar_paquete as ap
from app.services import radicar_facturas as rf

HOY = date(2026, 11, 10)
COOSALUD = "COOSALUD ENTIDAD PROMOTORA DE SALUD S.A."
LIBRE = dict(
    estado="LIBRE",
    avance="",
    resultado=None,
    error=None,
    inicio=None,
    fin=None,
    quien=None,
    entidad=None,
    mes=None,
)


def _fila(numero: str, **campos) -> dict:
    return {
        "factura": f"HUS{numero}",
        "entidad": COOSALUD,
        "mes": "2026-11",
        "estado": "LISTA",
        "motivos": [],
        "situacion": "PENDIENTE",
        "donde": "En Y:, en la carpeta de Facturación de NOVIEMBRE 2026",
        "valor": 100_000.0,
        "f_factura": "2026-11-03",
        "dias_desde_factura": 5,
        "codigos": "HEV",
        "falta_en_net22": "",
        "archivos": [],
    } | campos


def _paquete(base, carpeta: str, dia: str, factura: str, con_lista: bool = False) -> None:
    c = base / carpeta / dia
    (c / factura).mkdir(parents=True)
    (c / factura / f"{factura}.pdf").write_text("%PDF", encoding="utf-8")
    (c / ap.CARPETA_DEL_MOTOR).mkdir(exist_ok=True)
    (c / ap.CARPETA_DEL_MOTOR / f"{factura}.json").write_text(
        json.dumps(
            {
                "factura": factura,
                "valor": 100000.0,
                "f_factura": "2026-11-03",
                "estado": ap.ARMADA,
                "archivos": [{"nombre": f"{factura}.pdf", "origen": "ZIP de net22", "bytes": 4}],
                "faltantes": [],
                "notas": [],
            }
        ),
        encoding="utf-8",
    )
    if con_lista:
        ap.escribir_lista(c, carpeta, "", ap.paquetes_del_dia(c))


@pytest.fixture
def motor(tmp_path, monkeypatch):
    destino = tmp_path / "RADICACION"
    contenido = {
        "generado_en": "2026-10-26T08:00:00",
        "filas": [
            _fila("950001"),
            _fila("950002"),
            _fila("950003", estado="NO LISTA", motivos=["LE FALTA: XML de la factura"]),
            _fila("950009", mes="2026-10", f_factura="2026-10-20", dias_desde_factura=4),
            _fila("960001", entidad="OTRA EPS"),
        ],
        "radicadas": {},
        # El nombre de la carpeta de Y:, con el que se armó antes del 11-11.
        "alias": {"COOSALUD": COOSALUD},
    }
    monkeypatch.setenv("RADICACION_PAQUETES_ROOT", str(destino))
    monkeypatch.setattr(rf, "leer", lambda origen=None: contenido)
    monkeypatch.setattr(rf, "hoy", lambda: HOY)
    ap._ESTADO.update(LIBRE)
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    sesion = sessionmaker(bind=eng)()
    from app.api.deps import get_usuario_actual
    from app.database import get_db
    from app.main import app

    app.dependency_overrides[get_db] = lambda: sesion

    def como(rol: str, nombre: str = "Karin Radicadora"):
        u = UsuarioRecord(id=1, email="karin@hus.gov.co", nombre=nombre, rol=rol, activo=1)
        app.dependency_overrides[get_usuario_actual] = lambda: u
        return TestClient(app)

    yield como, contenido, destino
    app.dependency_overrides.clear()
    sesion.close()
    ap._ESTADO.update(LIBRE)


def test_las_opciones_cuentan_lo_escogido_y_dicen_la_carpeta_y_la_edad_del_informe(motor):
    como, _, destino = motor
    c = como("AUDITOR")
    todo = c.get("/radicar-facturas/opciones").json()
    assert [(e["nombre"], e["facturas"], e["listas"]) for e in todo["entidades"]] == [
        (COOSALUD, 4, 3),
        ("OTRA EPS", 1, 1),
    ]
    assert todo["informe_dias"] == 15  # del 26-10 al 10-11
    assert todo["carpeta_paquetes"] == str(destino)
    # Con la entidad escogida, cada mes dice las de esa entidad.
    d = c.get("/radicar-facturas/opciones", params={"entidad": COOSALUD}).json()
    assert [(m["clave"], m["facturas"]) for m in d["meses"]] == [("2026-11", 3), ("2026-10", 1)]
    # Con el mes, cada entidad dice las de ese mes.
    d = c.get("/radicar-facturas/opciones", params={"mes": "2026-10"}).json()
    assert [(e["nombre"], e["facturas"]) for e in d["entidades"]] == [(COOSALUD, 1)]


def test_un_enlace_con_el_nombre_viejo_de_la_entidad_lleva_al_de_hoy(motor):
    como, _, _ = motor
    c = como("AUDITOR")
    assert c.get("/radicar-facturas/opciones", params={"entidad": "COOSALUD"}).json()[
        "entidad"
    ] == (COOSALUD)
    d = c.get("/radicar-facturas/revisar", params={"entidad": "coosalud", "mes": "2026-11"}).json()
    assert (d["entidad"], d["totales"]["facturas"]) == (COOSALUD, 3)


def test_revisar_cuenta_los_dias_a_hoy_y_avisa_la_edad_del_informe(motor):
    como, _, _ = motor
    d = como("AUDITOR").get("/radicar-facturas/revisar", params={"mes": "2026-10"}).json()
    # El informe del 26-10 decía 4 días hábiles; al 10-11 son 14.
    assert [(f["factura"], f["dias_desde_factura"]) for f in d["filas"]] == [("HUS950009", 14)]
    assert d["informe_dias"] == 15


def test_revisar_sabe_lo_que_ya_tiene_paquete_y_lo_que_ya_se_marco(motor):
    como, _, destino = motor
    # Un paquete en la carpeta del nombre de hoy y otro en la del nombre viejo.
    _paquete(destino, ap.sanitizar(COOSALUD), "2026-11-09", "HUS950001")
    _paquete(destino, "COOSALUD", "2026-11-06", "HUS950002")
    c = como("AUDITOR")
    r = c.post(
        "/radicar-facturas/radicadas",
        json={
            "entidad": COOSALUD,
            "facturas": ["HUS950002"],
            "fecha_radicacion": "2026-11-10",
            "radicado": "RAD-9",
        },
    )
    assert r.status_code == 200 and r.json()["marcadas"] == ["HUS950002"], r.text
    d = c.get("/radicar-facturas/revisar", params={"entidad": COOSALUD, "mes": "2026-11"}).json()
    assert [(f["factura"], f["grupo"], f["armado"]) for f in d["filas"]] == [
        ("HUS950001", "armada", "2026-11-09"),
        ("HUS950002", "marcada", "2026-11-06"),
        ("HUS950003", "no_lista", None),
    ]
    assert (
        d["filas"][1]["marca_fecha"] == "2026-11-10" and d["filas"][1]["marca_radicado"] == "RAD-9"
    )
    assert d["totales"] | {"valor": 0, "valor_listas": 0} == {
        "facturas": 3,
        "listas": 0,
        "armadas": 1,
        "marcadas": 1,
        "no_listas": 1,
        "valor": 0,
        "valor_listas": 0,
    }
    # Y el selector deja de contarlas como listas por armar.
    op = c.get("/radicar-facturas/opciones").json()
    assert next(e["listas"] for e in op["entidades"] if e["nombre"] == COOSALUD) == 1


def test_ver_y_buscar_los_aplica_el_motor(motor):
    como, _, _ = motor
    c = como("AUDITOR")
    d = c.get("/radicar-facturas/revisar", params={"ver": "NO LISTA"}).json()
    assert [f["factura"] for f in d["filas"]] == ["HUS950003"]
    assert d["totales"]["facturas"] == 5  # las tarjetas no cambian
    d = c.get("/radicar-facturas/revisar", params={"buscar": "hus 0000950009"}).json()
    assert ([f["factura"] for f in d["filas"]], d["encontradas"]) == (["HUS950009"], 1)
    assert c.get("/radicar-facturas/revisar", params={"ver": "TODAS"}).status_code == 422


def test_el_excel_trae_todas_aunque_la_pantalla_corte_en_3000(motor):
    como, contenido, _ = motor
    contenido["filas"] = [_fila(str(960000 + i)) for i in range(3005)]
    c = como("AUDITOR")
    d = c.get("/radicar-facturas/revisar", params={"entidad": COOSALUD}).json()
    assert (len(d["filas"]), d["encontradas"], d["recortadas"]) == (3000, 3005, 5)
    r = c.get("/radicar-facturas/revisar/excel", params={"entidad": COOSALUD, "mes": "2026-11"})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert r.headers["content-disposition"] == (
        'attachment; filename="POR_RADICAR_COOSALUD_ENTIDAD_PROMOTORA_DE_SALUD_S_A_'
        'NOVIEMBRE_2026_10-11-2026.xlsx"'
    )
    libro = load_workbook(io.BytesIO(r.content), read_only=True)
    assert libro.sheetnames == ["POR RADICAR", "LEAME"]
    assert sum(1 for _ in libro["POR RADICAR"].iter_rows()) == 3006


def test_el_excel_sin_informe_lo_dice(motor, monkeypatch):
    como, _, _ = motor
    monkeypatch.setattr(rf, "leer", lambda origen=None: None)
    r = como("AUDITOR").get("/radicar-facturas/revisar/excel")
    assert r.status_code == 404 and "informe de Y:" in r.json()["detail"]


def test_al_que_llega_segundo_se_le_dice_quien_esta_armando(motor):
    como, _, _ = motor
    ap._ESTADO.update(
        estado="ARMANDO",
        avance="Armando 3 de 40: HUS950003…",
        inicio="2026-11-10T10:15:02",
        quien="Karin Radicadora",
        entidad="OTRA EPS",
        mes="2026-11",
    )
    c = como("AUDITOR", "Otra Persona")
    r = c.post("/radicar-facturas/armar", json={"entidad": COOSALUD, "mes": "2026-11"})
    assert r.status_code == 409, r.text
    assert r.json()["detail"] == (
        "Ahora mismo se está armando el paquete de OTRA EPS (NOVIEMBRE 2026), que pidió "
        f"Karin Radicadora a las 10:15. El de {COOSALUD} no arrancó: espere a que ese termine "
        "y vuelva a oprimir el botón."
    )
    # El estado dice de quién es el que corre, para que la pantalla lo muestre.
    e = c.get("/radicar-facturas/armar/estado").json()
    assert (e["estado"], e["entidad"], e["quien"]) == ("ARMANDO", "OTRA EPS", "Karin Radicadora")


def test_armar_no_toma_lo_marcado_y_pasa_la_casilla_de_volver_a_armar(motor, monkeypatch):
    como, _, destino = motor
    _paquete(destino, ap.sanitizar(COOSALUD), "2026-11-09", "HUS950001")
    c = como("AUDITOR")
    c.post(
        "/radicar-facturas/radicadas",
        json={"entidad": COOSALUD, "facturas": ["HUS950001"], "fecha_radicacion": "2026-11-10"},
    )
    pedido = {}

    def iniciar(entidad, mes, quien, marcadas=(), de_nuevo=False):
        pedido.update(
            entidad=entidad, mes=mes, quien=quien, marcadas=set(marcadas), de_nuevo=de_nuevo
        )
        return {"estado": "ARMANDO", "avance": "Empezando…", "entidad": entidad, "mes": mes}

    monkeypatch.setattr(ap, "iniciar", iniciar)
    cuerpo = {"entidad": COOSALUD, "mes": "2026-11", "de_nuevo": True}
    assert c.post("/radicar-facturas/armar", json=cuerpo).status_code == 200
    assert pedido == {
        "entidad": COOSALUD,
        "mes": "2026-11",
        # El nombre de la persona, que es lo que se le muestra a los demás.
        "quien": "Karin Radicadora",
        "marcadas": {"950001"},
        "de_nuevo": True,
    }
    c.post("/radicar-facturas/armar", json={"entidad": COOSALUD, "mes": "2026-11"})
    assert pedido["de_nuevo"] is False


def test_armar_de_punta_a_punta_no_repite_lo_que_ya_tiene_paquete(motor, monkeypatch):
    como, _, destino = motor
    import time

    monkeypatch.setattr(ap, "_raiz_net22", lambda: "")
    monkeypatch.setattr(ap, "_raices_de_origen", lambda raiz: [])
    _paquete(destino, "COOSALUD", "2026-11-06", "HUS950001")  # en la carpeta del nombre viejo
    c = como("AUDITOR")
    assert (
        c.post("/radicar-facturas/armar", json={"entidad": COOSALUD, "mes": "2026-11"}).status_code
        == 200
    )
    for _ in range(300):
        e = c.get("/radicar-facturas/armar/estado").json()
        if e["estado"] != "ARMANDO":
            break
        time.sleep(0.02)
    assert e["estado"] == "LISTO", e
    r = e["resultado"]
    assert (r["facturas"], r["armadas"], r["ya_estaban"]) == (2, 1, 1)
    assert (e["quien"], e["entidad"], e["mes"]) == ("Karin Radicadora", COOSALUD, "2026-11")
    dia = destino / ap.sanitizar(COOSALUD) / HOY.isoformat()
    assert sorted(p.name for p in dia.iterdir() if p.name.startswith("HUS")) == ["HUS950002"]


def test_la_lista_se_baja_por_entidad_y_con_su_nombre(motor):
    como, _, destino = motor
    _paquete(destino, ap.sanitizar(COOSALUD), "2026-11-09", "HUS950001", con_lista=True)
    _paquete(destino, "OTRA EPS", "2026-11-10", "HUS960001", con_lista=True)
    c = como("AUDITOR")
    suya = c.get("/radicar-facturas/armar/lista", params={"entidad": COOSALUD})
    assert suya.status_code == 200 and suya.content[:2] == b"PK"
    assert (
        "LISTA_PARA_RADICAR_COOSALUD_ENTIDAD_PROMOTORA_DE_SALUD_S.A_2026-11-09.xlsx"
        in suya.headers["content-disposition"]
    )
    titulo = next(load_workbook(io.BytesIO(suya.content))["LISTA"].iter_rows(values_only=True))[0]
    assert "COOSALUD" in titulo and "OTRA EPS" not in titulo
    otra = c.get("/radicar-facturas/armar/lista", params={"entidad": "OTRA EPS"})
    assert "LISTA_PARA_RADICAR_OTRA_EPS_2026-11-10.xlsx" in otra.headers["content-disposition"]
    # Con el nombre viejo de la entidad también llega a la suya.
    vieja = c.get("/radicar-facturas/armar/lista", params={"entidad": "COOSALUD"})
    assert vieja.headers["content-disposition"] == suya.headers["content-disposition"]


def test_sin_lista_lo_dice_con_el_nombre_de_la_entidad(motor):
    como, _, _ = motor
    c = como("AUDITOR")
    r = c.get("/radicar-facturas/armar/lista", params={"entidad": "OTRA EPS"})
    assert r.status_code == 404
    assert r.json()["detail"] == (
        "Todavía no hay una lista de OTRA EPS: arme su paquete en el paso 2."
    )
    # Ya no hay «la del último armado»: sin entidad no se baja nada.
    assert c.get("/radicar-facturas/armar/lista").status_code == 422


def test_el_paso_3_dice_cual_es_su_lista_y_cuantos_dias_tiene_el_informe(motor):
    como, _, destino = motor
    _paquete(destino, ap.sanitizar(COOSALUD), "2026-11-09", "HUS950001", con_lista=True)
    d = como("AUDITOR").get("/radicar-facturas/radicar", params={"entidad": "COOSALUD"}).json()
    assert d["entidad"] == COOSALUD
    assert d["lista"] == {
        "nombre": "LISTA_PARA_RADICAR_COOSALUD_ENTIDAD_PROMOTORA_DE_SALUD_S.A_2026-11-09.xlsx",
        "fecha": "2026-11-09",
    }
    assert d["informe_dias"] == 15
    assert [f["factura"] for f in d["filas"]] == ["HUS950001"]


@pytest.mark.parametrize(
    "ruta",
    [
        "/radicar-facturas/revisar/excel",
        "/radicar-facturas/armar/lista?entidad=COOSALUD",
        "/radicar-facturas/opciones?entidad=COOSALUD",
        "/radicar-facturas/revisar?buscar=1",
    ],
)
def test_el_rol_de_consulta_sigue_sin_entrar(motor, ruta):
    como, _, _ = motor
    assert como("VIEWER").get(ruta).status_code == 403
