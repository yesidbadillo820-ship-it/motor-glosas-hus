"""Tests del módulo de Pre-auditoría SINAC v2 (el consolidado como base de datos).

Cubre el flujo completo: subir fuentes (Radicación + DGReport) → registrar
oficio → escribir envío (autocompletar, dedup, subsanación) → auditar
(radicar/devolver, tope 3) → oficio de devolución PDF → estadísticas, más
el auto-sync (re-subir una fuente corregida se refleja en el consolidado).
"""

from __future__ import annotations

import re
from datetime import date, datetime
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import get_password_hash
from app.database import Base, get_db
from app.models.db import (
    DgReportRecord,
    FacturaEventoRecord,
    FacturaPreauditoriaRecord,
    RadicacionCuentaRecord,
    UsuarioRecord,
)
from app.services import preauditoria_excel as consolidado
from app.services import preauditoria_service as svc


@pytest.fixture
def db_session():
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


@pytest.fixture
def usuario(db_session):
    u = UsuarioRecord(
        id=1,
        nombre="CLAUDIA",
        email="claudia@hus.gov.co",
        rol="AUDITOR",
        activo=1,
        password_hash=get_password_hash("xxxx"),
    )
    db_session.add(u)
    db_session.commit()
    return u


@pytest.fixture
def client(db_session, usuario):
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    c = TestClient(app)
    yield c
    app.dependency_overrides.clear()


# ------------------------------------------------------------------
# Helpers: construir Excel de las fuentes reales
# ------------------------------------------------------------------


def _excel(headers, filas):
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(headers)
    for f in filas:
        ws.append(f)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


RAD_HEADERS = [
    "Radicacion.Consecutivo",
    "CxC.Factura",
    "Radicacion.FechaDocumento",
    "CxC.Fecha",
    "CxC.Valor",
    "Radicacion.Tercero.Documento",
    "Radicacion.Tercero.NombreCompletoNA",
    "Radicacion.EstadoActual",
]

DG_HEADERS = ["FECHA DE ENVIO CORREO", "NUMERO DE FACTURA", "CUFE"]


def _rad_fila(
    envio, factura, valor, nit="860002400", entidad="AXA COLPATRIA ", estado="Radicado_Entidad"
):
    return [
        envio,
        factura,
        "2026-06-01 00:00:00",
        "2026-05-20 10:00:00",
        valor,
        nit,
        entidad,
        estado,
    ]


def _subir_radicacion(client, filas):
    return client.post(
        "/preauditoria/fuentes/radicacion",
        files={"archivo": ("radicacion.xlsx", _excel(RAD_HEADERS, filas), "application/xlsx")},
    )


def _subir_dgreport(client, facturas):
    filas = [["2026-07-10 09:00:00", f, "CUFE" + f] for f in facturas]
    return client.post(
        "/preauditoria/fuentes/dgreport",
        files={"archivo": ("dgreport.xlsx", _excel(DG_HEADERS, filas), "application/xlsx")},
    )


def _crear_oficio(client, radicado="FHUS-AS-I00877-26", fecha="2026-07-20T08:30"):
    r = client.post(
        "/preauditoria/oficios", json={"numero_radicado": radicado, "fecha_recibido": fecha}
    )
    assert r.status_code == 200, r.text
    return r.json()


def _escribir(client, oficio_id, envio):
    return client.post(f"/preauditoria/oficios/{oficio_id}/envios", json={"envio": str(envio)})


def _factura_id(client, factura):
    d = client.get(f"/preauditoria/facturas/{factura}/historial").json()
    return d["actual"]["id"]


ENV = "229304"
F1 = "HUS0000521680"
F2 = "HUS0000521070"
F3 = "HUS0000521071"


# ------------------------------------------------------------------
# Fuentes
# ------------------------------------------------------------------


class TestFuentes:
    def test_subir_radicacion_upsert(self, client):
        r = _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 10615224)])
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["nuevas"] == 2
        # re-subir sin cambios → sin_cambio
        r2 = _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 10615224)])
        assert r2.json()["sin_cambio"] == 2

    def test_radicacion_excluye_anulado(self, client):
        filas = [
            _rad_fila(ENV, F1, 250700, estado="Anulado"),
            _rad_fila("999999", F1, 300000, estado="Radicado_Entidad"),
        ]
        r = _subir_radicacion(client, filas)
        assert r.json()["facturas_validas"] == 1  # la Anulada se descarta
        # la factura quedó en el envío bueno
        lst = client.get("/preauditoria/fuentes/radicacion?envio=999999").json()
        assert lst["total"] == 1

    def test_entidad_se_recorta(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700, entidad="AXA COLPATRIA   ")])
        d = client.get("/preauditoria/fuentes/radicacion").json()
        assert d["items"][0]["entidad"] == "AXA COLPATRIA"

    def test_el_resumen_dice_cual_fue_el_ultimo_archivo(self, client):
        """Sin esto no había forma de saber en la página si el Excel que se
        acaba de bajar del DGH ya estaba subido (pregunta real del 20-08)."""
        vacio = client.get("/preauditoria/fuentes/resumen").json()
        assert vacio["radicacion_ultimo_archivo"] is None
        assert vacio["radicacion_ultimo_cargue"] is None
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        d = client.get("/preauditoria/fuentes/resumen").json()
        assert d["radicacion_ultimo_archivo"] == "radicacion.xlsx"
        assert d["radicacion_ultimo_cargue"]
        assert d["dgreport_ultimo_archivo"] == "dgreport.xlsx"
        assert d["dgreport_ultimo_cargue"]

    def test_dgreport_upsert(self, client):
        r = _subir_dgreport(client, [F1, F2])
        assert r.status_code == 200
        assert r.json()["nuevas"] == 2


# ------------------------------------------------------------------
# Escribir envío: autocompletar, varias facturas, dedup
# ------------------------------------------------------------------


class TestEscribirEnvio:
    def test_una_fila_por_factura(self, client):
        _subir_radicacion(
            client,
            [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 10615224), _rad_fila(ENV, F3, 73500)],
        )
        _subir_dgreport(client, [F1])  # solo F1 tuvo correo
        o = _crear_oficio(client)
        r = _escribir(client, o["id"], ENV)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["nuevas"] == 3
        # el consolidado tiene 3 filas, autocompletadas
        cons = client.get("/preauditoria/consolidado").json()
        assert cons["total"] == 3
        porf = {i["factura"]: i for i in cons["items"]}
        assert porf[F1]["valor"] == 250700
        assert porf[F1]["correo_fe"] == "SI"
        assert porf[F2]["correo_fe"] == "NO"
        assert porf[F1]["entidad"] == "AXA COLPATRIA"
        assert porf[F1]["envio"] == ENV

    def test_dedup_envio(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        assert _escribir(client, o["id"], ENV).json()["nuevas"] == 1
        r2 = _escribir(client, o["id"], ENV)
        assert r2.json()["ya_cargado"] is True
        assert "ya fue cargado" in r2.json()["mensaje"].lower()
        # no duplicó
        assert client.get("/preauditoria/consolidado").json()["total"] == 1

    def test_envio_inexistente(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        r = _escribir(client, o["id"], "000000")
        assert r.status_code == 404
        assert "no existe" in r.json()["detail"].lower()

    def test_recarga_en_otro_oficio_reingresa_las_devueltas(self, client):
        """Caso real 30-07: facturación reenvía las subsanaciones con el MISMO
        número de envío dentro de un oficio nuevo. Antes el sistema bloqueaba
        con 'El envío ya fue cargado'; ahora la recarga reingresa las
        devueltas y omite las demás."""
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 100)])
        _subir_dgreport(client, [F1, F2])
        o1 = _crear_oficio(client, "FHUS-REC-1", "2026-07-27T14:46")
        _escribir(client, o1["id"], ENV)
        assert _devolver(client, _factura_id(client, F1)).status_code == 200
        assert _radicar(client, _factura_id(client, F2)).status_code == 200

        o2 = _crear_oficio(client, "FHUS-REC-2", "2026-07-30T14:02")
        r = _escribir(client, o2["id"], ENV)
        assert r.status_code == 200, r.text
        d = r.json()
        assert not d.get("ya_cargado")
        assert d["reingresos"] == 1 and d["nuevas"] == 0 and d["omitidas"] == 1
        # la devuelta quedó en subsanación, colgada del oficio NUEVO
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()["actual"]
        assert h["ronda"] == 2 and h["estado"] == "EN_SUBSANACION"
        assert h["oficio_fhus"] == "FHUS-REC-2"
        # la radicada no se tocó y ninguna factura se duplicó
        h2 = client.get(f"/preauditoria/facturas/{F2}/historial").json()["actual"]
        assert h2["estado"] == "RADICADA"
        assert client.get("/preauditoria/consolidado").json()["total"] == 2

    def test_recarga_sin_devueltas_se_permite_pero_no_mueve_nada(self, client):
        """La regla es hasta 3 oficios por envío: la recarga se permite aunque
        no haya devueltas, pero avisa que ninguna factura se movió."""
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        o1 = _crear_oficio(client, "FHUS-REC-1", "2026-07-27T14:46")
        _escribir(client, o1["id"], ENV)
        assert _radicar(client, _factura_id(client, F1)).status_code == 200
        o2 = _crear_oficio(client, "FHUS-REC-2", "2026-07-30T14:02")
        r = _escribir(client, o2["id"], ENV)
        assert r.status_code == 200, r.text
        d = r.json()
        assert not d.get("ya_cargado")
        assert d["nuevas"] == 0 and d["reingresos"] == 0 and d["omitidas"] == 1
        assert any("no movió ninguna factura" in a for a in d["advertencias"])
        # la radicada sigue intacta y en su oficio original
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()["actual"]
        assert h["estado"] == "RADICADA" and h["oficio_fhus"] == "FHUS-REC-1"
        assert client.get("/preauditoria/consolidado").json()["total"] == 1

    def test_tope_de_3_oficios_por_envio(self, client):
        """El mismo envío se acepta en máximo 3 oficios; el 4.º se bloquea
        nombrando los radicados (no los ids internos)."""
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o1 = _crear_oficio(client, "FHUS-TOP-1", "2026-07-25T08:00")
        _escribir(client, o1["id"], ENV)
        assert _devolver(client, _factura_id(client, F1)).status_code == 200
        o2 = _crear_oficio(client, "FHUS-TOP-2", "2026-07-27T08:00")
        assert _escribir(client, o2["id"], ENV).json()["reingresos"] == 1
        assert _devolver(client, _factura_id(client, F1)).status_code == 200
        o3 = _crear_oficio(client, "FHUS-TOP-3", "2026-07-29T08:00")
        assert _escribir(client, o3["id"], ENV).json()["reingresos"] == 1
        o4 = _crear_oficio(client, "FHUS-TOP-4", "2026-07-31T08:00")
        r = _escribir(client, o4["id"], ENV)
        assert r.json()["ya_cargado"] is True
        assert "máximo 3" in r.json()["mensaje"]
        for radicado in ("FHUS-TOP-1", "FHUS-TOP-2", "FHUS-TOP-3"):
            assert radicado in r.json()["mensaje"]

    def test_recarga_doble_en_el_mismo_oficio_sigue_bloqueada(self, client):
        """El candado del doble clic no se pierde con la recarga permitida."""
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o1 = _crear_oficio(client, "FHUS-REC-1", "2026-07-27T14:46")
        _escribir(client, o1["id"], ENV)
        assert _devolver(client, _factura_id(client, F1)).status_code == 200
        o2 = _crear_oficio(client, "FHUS-REC-2", "2026-07-30T14:02")
        assert _escribir(client, o2["id"], ENV).json()["reingresos"] == 1
        # segunda vez en el MISMO oficio nuevo → bloqueada
        r = _escribir(client, o2["id"], ENV)
        assert r.json()["ya_cargado"] is True
        assert "este oficio" in r.json()["mensaje"]

    def _como_admin(self, db_session):
        # El borrado exige COORDINADOR/SUPER_ADMIN; el cliente base es AUDITOR.
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        admin = UsuarioRecord(
            id=7,
            nombre="ADMIN GUARD",
            email="admin-guard@hus.gov.co",
            rol="SUPER_ADMIN",
            activo=1,
            password_hash=get_password_hash("xxxx"),
        )
        db_session.add(admin)
        db_session.commit()
        app.dependency_overrides[get_coordinador_o_admin] = lambda: admin

    def test_eliminar_el_oficio_original_tras_la_recarga_se_bloquea_claro(self, client, db_session):
        """Tras recargar el envío en otro oficio, el oficio original guarda el
        historial de facturas que ya migraron: eliminarlo debe responder un
        mensaje claro (antes era un error 500 por integridad de la base)."""
        self._como_admin(db_session)
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o1 = _crear_oficio(client, "FHUS-DEL-1", "2026-07-27T14:46")
        _escribir(client, o1["id"], ENV)
        assert _devolver(client, _factura_id(client, F1)).status_code == 200
        o2 = _crear_oficio(client, "FHUS-DEL-2", "2026-07-30T14:02")
        assert _escribir(client, o2["id"], ENV).json()["reingresos"] == 1
        r = client.delete(f"/preauditoria/oficios/{o1['id']}")
        assert r.status_code == 409, r.text
        assert "subsanaron hacia otro oficio" in r.json()["detail"]
        assert F1 in r.json()["detail"]
        # el oficio nuevo (con la factura viva) tampoco pierde nada por esto
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()["actual"]
        assert h["oficio_fhus"] == "FHUS-DEL-2"

    def test_quitar_el_envio_del_oficio_original_tras_la_recarga_se_bloquea(
        self, client, db_session
    ):
        """Quitar el envío del oficio original tras la recarga era un no-op que
        respondía ok y le devolvía un cupo del tope de 3 al envío: ahora se
        bloquea explicando por qué."""
        self._como_admin(db_session)
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o1 = _crear_oficio(client, "FHUS-QUI-1", "2026-07-27T14:46")
        _escribir(client, o1["id"], ENV)
        assert _devolver(client, _factura_id(client, F1)).status_code == 200
        o2 = _crear_oficio(client, "FHUS-QUI-2", "2026-07-30T14:02")
        assert _escribir(client, o2["id"], ENV).json()["reingresos"] == 1
        r = client.delete(f"/preauditoria/oficios/{o1['id']}/envios/{ENV}")
        assert r.status_code == 409, r.text
        assert "subsanaron hacia otro oficio" in r.json()["detail"]
        # el registro del oficio original sigue contando para el tope
        p = client.get(f"/preauditoria/oficios/{o2['id']}/envios/{ENV}/preview").json()
        assert p["veces_cargado"] == 2

    def test_preview_de_la_recarga_avisa_el_oficio_anterior(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o1 = _crear_oficio(client, "FHUS-REC-1", "2026-07-27T14:46")
        _escribir(client, o1["id"], ENV)
        assert _devolver(client, _factura_id(client, F1)).status_code == 200
        o2 = _crear_oficio(client, "FHUS-REC-2", "2026-07-30T14:02")
        p = client.get(f"/preauditoria/oficios/{o2['id']}/envios/{ENV}/preview").json()
        assert p["ya_cargado"] is False  # en ESTE oficio no se ha cargado
        assert p["cargado_en_otro_oficio"] == "FHUS-REC-1"
        assert p["reingresos"] == 1
        assert p["veces_cargado"] == 1 and p["max_cargas_envio"] == 3
        assert p["oficios_donde_cargado"] == ["FHUS-REC-1"]
        # y desde el oficio original sí dice que ya está cargado
        p1 = client.get(f"/preauditoria/oficios/{o1['id']}/envios/{ENV}/preview").json()
        assert p1["ya_cargado"] is True

    def test_preview_no_escribe(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 100)])
        o = _crear_oficio(client)
        p = client.get(f"/preauditoria/oficios/{o['id']}/envios/{ENV}/preview").json()
        assert p["total_en_fuente"] == 2 and p["nuevas"] == 2
        assert client.get("/preauditoria/consolidado").json()["total"] == 0  # no escribió


# ------------------------------------------------------------------
# Auditar + subsanaciones + tope 3
# ------------------------------------------------------------------


def _devolver(client, fid, motivo="Falta FURIPS"):
    return client.patch(
        f"/preauditoria/facturas/{fid}/auditar",
        json={"resultado": "DEVUELTA", "motivo_devolucion": motivo},
    )


def _radicar(client, fid):
    return client.patch(f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "RADICAR"})


def _actuar_como_admin(db_session):
    """Cambia el usuario del cliente a SUPER_ADMIN.

    Modificar una auditoría YA DECIDIDA (revertirla o corregir su observación,
    que también corrige el oficio de devolución) es solo de coordinación o
    administración; el cliente base es AUDITOR.
    """
    from app.api.deps import get_usuario_actual
    from app.main import app

    admin = UsuarioRecord(
        id=9,
        nombre="YUDY ADMIN",
        email="yudy-admin@hus.gov.co",
        rol="SUPER_ADMIN",
        activo=1,
        password_hash=get_password_hash("xxxx"),
    )
    db_session.add(admin)
    db_session.commit()
    app.dependency_overrides[get_usuario_actual] = lambda: admin
    return admin


def _texto_pdf(pdf: bytes) -> str:
    """Texto plano del PDF (espacios normalizados, como en los tests del PDF)."""
    import re
    from io import BytesIO

    from PyPDF2 import PdfReader

    crudo = "".join(p.extract_text() or "" for p in PdfReader(BytesIO(pdf)).pages)
    return re.sub(r"\s+", " ", crudo)


class TestAuditoria:
    def _setup(self, client, envio=ENV, factura=F1, valor=250700):
        _subir_radicacion(client, [_rad_fila(envio, factura, valor)])
        _subir_dgreport(client, [factura])  # con F.E.: se permite radicar
        o = _crear_oficio(client, f"FHUS-{envio}", "2026-07-20T08:00")
        _escribir(client, o["id"], envio)
        return o, _factura_id(client, factura)

    def test_sin_facturacion_electronica_no_se_radica(self, client):
        # Regla: CORREO F.E. = NO → solo se puede devolver.
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])  # SIN dgreport
        o = _crear_oficio(client, f"FHUS-{ENV}", "2026-07-20T08:00")
        _escribir(client, o["id"], ENV)
        fid = _factura_id(client, F1)
        r = _radicar(client, fid)
        assert r.status_code == 409
        assert (
            "facturación electrónica" in r.json()["detail"].lower()
            or "electr" in r.json()["detail"].lower()
        )
        # devolver sí se permite
        assert _devolver(client, fid).status_code == 200

    def test_radicar_registra_auditor(self, client):
        o, fid = self._setup(client)
        d = _radicar(client, fid).json()
        assert d["resultado"] == "RADICAR"
        assert d["estado"] == "RADICADA"
        assert d["auditor"] == "CLAUDIA"

    def test_devolver_sin_motivo_400(self, client):
        o, fid = self._setup(client)
        r = client.patch(f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "DEVUELTA"})
        assert r.status_code == 400

    def test_devolver_incrementa_contador(self, client):
        o, fid = self._setup(client)
        d = _devolver(client, fid).json()
        assert d["resultado"] == "DEVUELTA"
        assert d["num_devoluciones"] == 1
        assert d["pendiente_subsanacion"] is True
        assert d["estado"] == "DEVUELTA_PEND_SUBSANACION"

    def test_subsanacion_reingreso_no_duplica(self, client):
        # F1 en envío ENV, devuelta; reingresa en un envío NUEVO (re-radicación)
        _subir_dgreport(client, [F1])
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o1 = _crear_oficio(client, "FHUS-1", "2026-07-20T08:00")
        _escribir(client, o1["id"], ENV)
        fid = _factura_id(client, F1)
        _devolver(client, fid)

        # la factura vuelve corregida en un envío nuevo
        _subir_radicacion(client, [_rad_fila("229999", F1, 250700)])
        o2 = _crear_oficio(client, "FHUS-2", "2026-07-21T08:00")
        r = _escribir(client, o2["id"], "229999")
        assert r.json()["reingresos"] == 1
        # NO se creó factura nueva: sigue habiendo una sola fila
        assert client.get("/preauditoria/consolidado").json()["total"] == 1
        d = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        assert d["actual"]["ronda"] == 2
        assert d["actual"]["num_subsanacion"] == 1
        assert d["actual"]["estado"] == "EN_SUBSANACION"
        # radicar → SUBSANADA
        assert _radicar(client, d["actual"]["id"]).json()["estado"] == "SUBSANADA"

    def test_clics_repetidos_no_duplican_el_historial(self, client):
        """Si el servidor va lento el auditor hace varios clics: solo uno debe
        quedar. (En producción llegaron 5 eventos RADICADA de la misma factura.)"""
        self._setup(client)
        fid = _factura_id(client, F1)
        respuestas = [_radicar(client, fid) for _ in range(5)]
        assert respuestas[0].status_code == 200
        assert all(r.status_code == 409 for r in respuestas[1:])
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        radicadas = [e for e in h["eventos"] if e["tipo"] == "RADICADA"]
        assert len(radicadas) == 1

    def test_devolver_sin_motivo_no_cambia_el_estado(self, client):
        """La validación va ANTES de tomar la factura: un intento inválido no
        puede dejarla marcada como devuelta."""
        self._setup(client)
        fid = _factura_id(client, F1)
        r = client.patch(
            f"/preauditoria/facturas/{fid}/auditar",
            json={"resultado": "DEVUELTA", "motivo_devolucion": "   "},
        )
        assert r.status_code == 400
        d = client.get(f"/preauditoria/facturas/{fid}").json()
        assert d["resultado"] == "PENDIENTE" and d["num_devoluciones"] == 0
        # y después sí se puede decidir normalmente
        assert _radicar(client, fid).status_code == 200

    def test_la_observacion_se_guarda_y_queda_en_el_historial(self, client):
        """Lo que el auditor escribe al radicar ya no se pierde."""
        self._setup(client)
        fid = _factura_id(client, F1)
        r = client.patch(
            f"/preauditoria/facturas/{fid}/auditar",
            json={"resultado": "RADICAR", "observaciones": "Soportes revisados con la EPS"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["observaciones"] == "Soportes revisados con la EPS"
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        assert h["actual"]["observaciones"] == "Soportes revisados con la EPS"
        radicada = [e for e in h["eventos"] if e["tipo"] == "RADICADA"][0]
        assert radicada["observaciones"] == "Soportes revisados con la EPS"

    def test_lo_escrito_en_motivo_al_radicar_no_se_pierde(self, client):
        """Caso real 29-07-2026: el auditor escribió "OKAY SOPORTES" en el
        recuadro de motivo (el de arriba) y radicó. El texto se descartaba en
        silencio y el historial salía vacío. Ahora se guarda como observación."""
        self._setup(client)
        fid = _factura_id(client, F1)
        r = client.patch(
            f"/preauditoria/facturas/{fid}/auditar",
            json={"resultado": "RADICAR", "motivo_devolucion": "OKAY SOPORTES"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["observaciones"] == "OKAY SOPORTES"
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        assert h["actual"]["observaciones"] == "OKAY SOPORTES"
        radicada = [e for e in h["eventos"] if e["tipo"] == "RADICADA"][0]
        assert radicada["observaciones"] == "OKAY SOPORTES"

    def test_si_escribe_en_los_dos_recuadros_se_conservan_ambos(self, client):
        self._setup(client)
        fid = _factura_id(client, F1)
        r = client.patch(
            f"/preauditoria/facturas/{fid}/auditar",
            json={
                "resultado": "RADICAR",
                "observaciones": "Soportes completos",
                "motivo_devolucion": "OKAY SOPORTES",
            },
        )
        assert r.status_code == 200, r.text
        assert r.json()["observaciones"] == "Soportes completos — OKAY SOPORTES"

    def test_el_mismo_texto_en_los_dos_recuadros_no_se_duplica(self, client):
        self._setup(client)
        fid = _factura_id(client, F1)
        r = client.patch(
            f"/preauditoria/facturas/{fid}/auditar",
            json={
                "resultado": "RADICAR",
                "observaciones": "OKAY SOPORTES",
                "motivo_devolucion": "OKAY SOPORTES",
            },
        )
        assert r.json()["observaciones"] == "OKAY SOPORTES"

    def test_al_devolver_el_motivo_sigue_siendo_motivo(self, client):
        """El arreglo del radicar no puede contaminar la devolución: ahí el
        motivo es motivo y no debe colarse en la observación."""
        self._setup(client)
        fid = _factura_id(client, F1)
        r = client.patch(
            f"/preauditoria/facturas/{fid}/auditar",
            json={"resultado": "DEVUELTA", "motivo_devolucion": "Falta epicrisis"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["motivo_devolucion"] == "Falta epicrisis"
        assert not r.json()["observaciones"]
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        dev = [e for e in h["eventos"] if e["tipo"] == "DEVUELTA"][0]
        assert dev["motivo"] == "Falta epicrisis"

    def test_anotar_la_observacion_de_una_factura_ya_radicada(self, client, db_session):
        """Las facturas que ya se radicaron sin observación se pueden anotar
        ahora (por administración), sin revertirlas ni volverlas a radicar."""
        self._setup(client)
        fid = _factura_id(client, F1)
        assert _radicar(client, fid).status_code == 200
        _actuar_como_admin(db_session)
        r = client.patch(
            f"/preauditoria/facturas/{fid}/observacion",
            json={"observaciones": "OKAY SOPORTES"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["observaciones"] == "OKAY SOPORTES"
        # la decisión NO cambió
        assert r.json()["resultado"] == "RADICAR"
        assert r.json()["estado"] == "RADICADA"
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        anotacion = [e for e in h["eventos"] if e["tipo"] == "OBSERVACION"]
        assert len(anotacion) == 1
        assert anotacion[0]["observaciones"] == "OKAY SOPORTES"
        # y la RADICADA original sigue intacta (historial inmutable)
        assert len([e for e in h["eventos"] if e["tipo"] == "RADICADA"]) == 1

    def test_no_se_puede_anotar_una_observacion_vacia(self, client, db_session):
        self._setup(client)
        fid = _factura_id(client, F1)
        _radicar(client, fid)
        _actuar_como_admin(db_session)
        r = client.patch(f"/preauditoria/facturas/{fid}/observacion", json={"observaciones": "   "})
        assert r.status_code == 400

    def test_corregir_la_observacion_de_una_devuelta_corrige_el_motivo(self, client, db_session):
        """En una devuelta, la observación ES el motivo que saldrá en el
        oficio: corregirla antes de generar el oficio corrige lo que este
        imprimirá."""
        self._setup(client)
        fid = _factura_id(client, F1)
        assert _devolver(client, fid, motivo="Falta FURIPS").status_code == 200
        _actuar_como_admin(db_session)
        r = client.patch(
            f"/preauditoria/facturas/{fid}/observacion",
            json={"observaciones": "Falta FURIPS y epicrisis"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["motivo_devolucion"] == "Falta FURIPS y epicrisis"
        # aún no hay oficio generado: no se corrigió ningún PDF
        assert r.json()["oficio_actualizado"] is False
        # el evento de devolución (el que se sellará en el oficio) quedó corregido
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        dev = [e for e in h["eventos"] if e["tipo"] == "DEVUELTA"][0]
        assert dev["motivo"] == "Falta FURIPS y epicrisis"

    def test_corregir_la_observacion_despues_del_oficio_corrige_el_pdf(self, client, db_session):
        """Caso real: se generó el oficio y el texto salió con un error.
        Administración corrige la observación y el PDF (que se arma al
        abrirlo) queda corregido de inmediato."""
        o, fid = self._setup(client)
        assert _devolver(client, fid, motivo="NOMBRE ERRADO EN FURIPS").status_code == 200
        dev = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion").json()
        pdf1 = client.get(dev["pdf_url"]).content
        _actuar_como_admin(db_session)
        r = client.patch(
            f"/preauditoria/facturas/{fid}/observacion",
            json={"observaciones": "VERIFICAR Y CORREGIR LOS CAMPOS DEL FURIPS"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["oficio_actualizado"] is True
        # el evento sellado en el oficio quedó con el texto corregido
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        dev_evt = [e for e in h["eventos"] if e["tipo"] == "DEVUELTA"][0]
        assert dev_evt["motivo"] == "VERIFICAR Y CORREGIR LOS CAMPOS DEL FURIPS"
        # y el PDF se rearma con el texto nuevo (el viejo tenía el errado)
        pdf2 = client.get(dev["pdf_url"]).content
        assert pdf2[:5] == b"%PDF-"
        assert "NOMBRE ERRADO EN FURIPS" in _texto_pdf(pdf1)
        assert "VERIFICAR Y CORREGIR LOS CAMPOS DEL FURIPS" in _texto_pdf(pdf2)
        assert "NOMBRE ERRADO EN FURIPS" not in _texto_pdf(pdf2)
        # la decisión no cambió y la corrección quedó en el historial
        assert r.json()["resultado"] == "DEVUELTA"
        anot = [e for e in h["eventos"] if e["tipo"] == "OBSERVACION"]
        assert len(anot) == 1 and anot[0]["auditor"] == "YUDY ADMIN"

    def test_la_correccion_no_toca_los_oficios_de_rondas_anteriores(self, client, db_session):
        """Si la factura ya reingresó, corregir la observación corrige la
        devolución de ESTA ronda; el oficio viejo (ya entregado) no se toca."""
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o1 = _crear_oficio(client, "FHUS-COR-1", "2026-07-20T08:00")
        _escribir(client, o1["id"], ENV)
        _devolver(client, _factura_id(client, F1), motivo="Motivo ronda 1")
        client.post(f"/preauditoria/oficios/{o1['id']}/oficio-devolucion")
        # reingresa y vuelve a devolverse en la ronda 2
        _subir_radicacion(client, [_rad_fila("229994", F1, 250700)])
        o2 = _crear_oficio(client, "FHUS-COR-2", "2026-07-21T08:00")
        _escribir(client, o2["id"], "229994")
        fid = _factura_id(client, F1)
        assert _devolver(client, fid, motivo="Motivo ronda 2").status_code == 200
        _actuar_como_admin(db_session)
        r = client.patch(
            f"/preauditoria/facturas/{fid}/observacion",
            json={"observaciones": "Motivo ronda 2 corregido"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["oficio_actualizado"] is False  # la ronda 2 aún no tiene oficio
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        # la devolución de la ronda 1 (sellada en el oficio viejo) sigue intacta
        assert [e for e in h["eventos"] if e["tipo"] == "DEVUELTA"][0]["motivo"] == "Motivo ronda 1"
        # la de la ronda 2 quedó corregida
        r2 = [e for e in h["eventos"] if e["tipo"] == "NUEVAMENTE_DEVUELTA"][0]
        assert r2["motivo"] == "Motivo ronda 2 corregido"

    def test_la_fila_revertida_muestra_la_observacion(self, client, db_session):
        """Antes la fila REVERTIDA salía siempre vacía en el historial."""
        self._setup(client)
        fid = _factura_id(client, F1)
        client.patch(
            f"/preauditoria/facturas/{fid}/auditar",
            json={"resultado": "RADICAR", "observaciones": "OKAY SOPORTES"},
        )
        _actuar_como_admin(db_session)  # revertir una decidida es de administración
        r = client.patch(f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "PENDIENTE"})
        assert r.status_code == 200, r.text
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        rev = [e for e in h["eventos"] if e["tipo"] == "REVERTIDA"][0]
        assert rev["observaciones"] == "OKAY SOPORTES"

    def test_no_doble_devolucion_sin_reingreso(self, client):
        # BUG: devolver dos veces sin reingreso NO debe inflar el contador.
        o, fid = self._setup(client)
        assert _devolver(client, fid).json()["num_devoluciones"] == 1
        r = _devolver(client, fid, motivo="otra vez")
        assert r.status_code == 409
        # el contador sigue en 1
        d = client.get(f"/preauditoria/facturas/{fid}").json()
        assert d["num_devoluciones"] == 1

    def test_no_radicar_ya_radicada(self, client):
        o, fid = self._setup(client)
        assert _radicar(client, fid).status_code == 200
        assert _radicar(client, fid).status_code == 409  # ya radicada

    def test_pdf_inmutable_tras_reingreso(self, client):
        # BUG 1: el PDF de un oficio de devolución ya emitido no debe cambiar
        # aunque la factura reingrese después.
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o1 = _crear_oficio(client, "FHUS-INM-1", "2026-07-20T08:00")
        _escribir(client, o1["id"], ENV)
        _devolver(client, _factura_id(client, F1))
        dev = client.post(f"/preauditoria/oficios/{o1['id']}/oficio-devolucion").json()
        pdf1 = client.get(dev["pdf_url"]).content
        # la factura reingresa en un envío nuevo
        _subir_radicacion(client, [_rad_fila("229995", F1, 250700)])
        o2 = _crear_oficio(client, "FHUS-INM-2", "2026-07-21T08:00")
        _escribir(client, o2["id"], "229995")
        # el PDF del primer oficio SIGUE conteniendo la factura (mismo tamaño, %PDF)
        pdf2 = client.get(dev["pdf_url"]).content
        assert pdf2[:5] == b"%PDF-"
        assert len(pdf2) > 2000  # no quedó vacío
        assert abs(len(pdf1) - len(pdf2)) < 500  # contenido equivalente

    def test_tope_3_devoluciones(self, client):
        _subir_dgreport(client, [F1])
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        # ronda 1
        o = _crear_oficio(client, "FHUS-A", "2026-07-20T08:00")
        _escribir(client, o["id"], ENV)
        fid = _factura_id(client, F1)
        assert _devolver(client, fid).status_code == 200  # dev 1
        # reingresos y devoluciones 2 y 3
        for i, env in enumerate(["229991", "229992"], start=2):
            _subir_radicacion(client, [_rad_fila(env, F1, 250700)])
            oo = _crear_oficio(client, f"FHUS-{env}", f"2026-07-2{i}T08:00")
            _escribir(client, oo["id"], env)
            fid = _factura_id(client, F1)
            assert _devolver(client, fid).status_code == 200
        # 4.º reingreso: devolver debe bloquearse
        _subir_radicacion(client, [_rad_fila("229993", F1, 250700)])
        o4 = _crear_oficio(client, "FHUS-229993", "2026-07-24T08:00")
        _escribir(client, o4["id"], "229993")
        fid = _factura_id(client, F1)
        r = _devolver(client, fid)
        assert r.status_code == 409
        assert "máximo 3" in r.json()["detail"]
        # radicar sí se permite
        assert _radicar(client, fid).json()["estado"] == "SUBSANADA"


# ------------------------------------------------------------------
# Excepción al tope de 3 devoluciones (autorizada por coordinación)
# ------------------------------------------------------------------


def _autoriza_coordinacion(db_session):
    """Deja que get_coordinador_o_admin pase (el cliente base es AUDITOR)."""
    from app.api.deps import get_coordinador_o_admin
    from app.main import app

    admin = UsuarioRecord(
        id=7, nombre="COORD", email="coord@hus.gov.co", rol="COORDINADOR", activo=1
    )
    app.dependency_overrides[get_coordinador_o_admin] = lambda: admin


def _reingresar_y_devolver(client, envio, fecha):
    """Reingresa F1 en un envío/oficio nuevo y la devuelve. Devuelve la respuesta."""
    _subir_radicacion(client, [_rad_fila(envio, F1, 250700)])
    oo = _crear_oficio(client, f"FHUS-{envio}", fecha)
    _escribir(client, oo["id"], envio)
    return _devolver(client, _factura_id(client, F1))


class TestExcepcionAlTope:
    """Caso 07-09-2026 (HUS315614): coordinación autoriza una cuarta devolución.

    La regla de 3 sigue firme; esto es una excepción puntual, por factura y con
    testigo. Sube el cupo en uno, permite UNA devolución más, y se re-bloquea.
    """

    def _hasta_el_tope(self, client):
        """Deja F1 devuelta 3 veces y reingresada, lista para el 4.º (bloqueado)."""
        _subir_dgreport(client, [F1])
        assert _reingresar_y_devolver(client, "310001", "2026-07-20T08:00").status_code == 200
        assert _reingresar_y_devolver(client, "310002", "2026-07-21T08:00").status_code == 200
        assert _reingresar_y_devolver(client, "310003", "2026-07-22T08:00").status_code == 200
        # 4.º reingreso: queda PENDIENTE pero devolver está bloqueado por el tope.
        _subir_radicacion(client, [_rad_fila("310004", F1, 250700)])
        o4 = _crear_oficio(client, "FHUS-310004", "2026-07-24T08:00")
        _escribir(client, o4["id"], "310004")
        return _factura_id(client, F1)

    def test_sin_autorizacion_la_cuarta_se_bloquea(self, client):
        fid = self._hasta_el_tope(client)
        r = _devolver(client, fid)
        assert r.status_code == 409
        assert "máximo 3" in r.json()["detail"]

    def test_el_auditor_no_puede_autorizar(self, client):
        fid = self._hasta_el_tope(client)
        # Cliente base = AUDITOR: get_coordinador_o_admin lo rechaza.
        r = client.post(
            f"/preauditoria/facturas/{fid}/autorizar-devolucion-extra",
            json={"motivo": "caso especial"},
        )
        assert r.status_code == 403

    def test_coordinacion_autoriza_y_pasa_la_cuarta(self, client, db_session):
        fid = self._hasta_el_tope(client)
        _autoriza_coordinacion(db_session)
        r = client.post(
            f"/preauditoria/facturas/{fid}/autorizar-devolucion-extra",
            json={"motivo": "HUS315614: la EPS pidió corrección adicional (autoriza coordinación)"},
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["devoluciones_extra"] == 1
        assert d["max_devoluciones"] == 4
        # Ahora la 4.ª devolución SÍ pasa.
        r4 = _devolver(client, fid)
        assert r4.status_code == 200
        assert r4.json()["num_devoluciones"] == 4

    def test_la_autorizacion_exige_motivo(self, client, db_session):
        fid = self._hasta_el_tope(client)
        _autoriza_coordinacion(db_session)
        r = client.post(
            f"/preauditoria/facturas/{fid}/autorizar-devolucion-extra", json={"motivo": "  "}
        )
        # Pydantic (min_length) o el servicio: en ambos casos NO se autoriza.
        assert r.status_code in (400, 422)

    def test_la_quinta_se_vuelve_a_bloquear(self, client, db_session):
        fid = self._hasta_el_tope(client)
        _autoriza_coordinacion(db_session)
        client.post(
            f"/preauditoria/facturas/{fid}/autorizar-devolucion-extra",
            json={"motivo": "excepción única"},
        )
        assert _devolver(client, fid).status_code == 200  # la 4.ª
        # La 5.ª, tras reingresar, se bloquea otra vez (el cupo era de UNA sola).
        r5 = _reingresar_y_devolver(client, "310005", "2026-07-25T08:00")
        assert r5.status_code == 409
        assert "máximo 4" in r5.json()["detail"]

    def test_queda_el_testigo_en_el_historial(self, client, db_session):
        fid = self._hasta_el_tope(client)
        _autoriza_coordinacion(db_session)
        client.post(
            f"/preauditoria/facturas/{fid}/autorizar-devolucion-extra",
            json={"motivo": "motivo que debe quedar grabado"},
        )
        evento = (
            db_session.query(FacturaEventoRecord)
            .filter(
                FacturaEventoRecord.factura_id == fid,
                FacturaEventoRecord.tipo_evento == "DEVOLUCION_EXTRA_AUTORIZADA",
            )
            .first()
        )
        assert evento is not None
        assert evento.motivo == "motivo que debe quedar grabado"
        assert evento.auditor or ""

    def test_la_excepcion_tambien_abre_el_cuarto_oficio_del_envio(self, client, db_session):
        """El caso completo de Yesid (08-09-2026): Facturación reenvía la
        factura con el MISMO número de envío en un oficio nuevo. La excepción
        subía el cupo de devoluciones, pero el tope gemelo —«un envío en máximo
        3 oficios»— seguía bloqueando la carga («aún no me deja meter ese
        envío»). Una vuelta más es un oficio más."""
        _subir_dgreport(client, [F1])
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        # Tres vueltas con el MISMO envío: 3 oficios y 3 devoluciones.
        for n, fecha in ((1, "2026-07-20T08:00"), (2, "2026-07-22T08:00"), (3, "2026-07-24T08:00")):
            o = _crear_oficio(client, f"FHUS-ENV-{n}", fecha)
            _escribir(client, o["id"], ENV)
            assert _devolver(client, _factura_id(client, F1)).status_code == 200
        fid = _factura_id(client, F1)
        # El 4.º oficio con el mismo envío: bloqueado por el tope de 3 oficios.
        o4 = _crear_oficio(client, "FHUS-ENV-4", "2026-07-26T08:00")
        r = _escribir(client, o4["id"], ENV)
        assert r.json()["ya_cargado"] is True and "máximo 3" in r.json()["mensaje"]
        # Coordinación autoriza la devolución extra → también abre el 4.º oficio.
        _autoriza_coordinacion(db_session)
        r_aut = client.post(
            f"/preauditoria/facturas/{fid}/autorizar-devolucion-extra",
            json={"motivo": "HUS315614: cuarta vuelta autorizada"},
        )
        assert r_aut.status_code == 200, r_aut.text
        r4 = _escribir(client, o4["id"], ENV)
        assert r4.json().get("ya_cargado") is not True, r4.json()
        assert r4.json()["reingresos"] == 1
        # La 4.ª devolución pasa, y el 5.º oficio vuelve a quedar bloqueado.
        assert _devolver(client, _factura_id(client, F1)).status_code == 200
        o5 = _crear_oficio(client, "FHUS-ENV-5", "2026-07-28T08:00")
        r5 = _escribir(client, o5["id"], ENV)
        assert r5.json()["ya_cargado"] is True and "máximo 4" in r5.json()["mensaje"]


# ------------------------------------------------------------------
# Auto-sync: corregir la fuente se refleja en el consolidado
# ------------------------------------------------------------------


class TestExcepcionFacturaElectronica:
    """Caso 13-10-2026: Yesid pidió que HUS0000400825 y HUS0000573099 pasaran
    sin que Pre-auditoría les pidiera la factura electrónica.

    La regla «sin F.E. no se radica» sigue firme para todas; coordinación
    autoriza la excepción para UNA factura, con motivo, y queda el testigo en
    el historial. La fuente no se toca: el Formato F.E. sigue diciendo NO.
    """

    def _sin_fe(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])  # SIN dgreport
        o = _crear_oficio(client, f"FHUS-{ENV}", "2026-07-20T08:00")
        _escribir(client, o["id"], ENV)
        return _factura_id(client, F1)

    def _autorizar(self, client, fid, motivo="Autorizado por Yesid: pasa sin F.E."):
        return client.post(
            f"/preauditoria/facturas/{fid}/autorizar-sin-fe", json={"motivo": motivo}
        )

    def test_sin_excepcion_sigue_bloqueada(self, client):
        fid = self._sin_fe(client)
        assert _radicar(client, fid).status_code == 409

    def test_el_auditor_no_puede_autorizar(self, client):
        fid = self._sin_fe(client)
        # Cliente base = AUDITOR: get_coordinador_o_admin lo rechaza.
        assert self._autorizar(client, fid).status_code == 403
        assert _radicar(client, fid).status_code == 409

    def test_coordinacion_autoriza_y_se_radica(self, client, db_session):
        fid = self._sin_fe(client)
        _autoriza_coordinacion(db_session)
        r = self._autorizar(client, fid)
        assert r.status_code == 200, r.text
        assert r.json()["excepcion_fe"] == "Autorizado por Yesid: pasa sin F.E."
        assert r.json()["correo_fe"] == "NO", "la fuente sigue diciendo la verdad"
        d = _radicar(client, fid)
        assert d.status_code == 200, d.text
        assert d.json()["resultado"] == "RADICAR"

    def test_la_autorizacion_exige_motivo(self, client, db_session):
        fid = self._sin_fe(client)
        _autoriza_coordinacion(db_session)
        assert self._autorizar(client, fid, motivo="  ").status_code in (400, 422)
        assert _radicar(client, fid).status_code == 409

    def test_queda_el_testigo_en_el_historial(self, client, db_session):
        fid = self._sin_fe(client)
        _autoriza_coordinacion(db_session)
        self._autorizar(client, fid, motivo="motivo que debe quedar grabado")
        evento = (
            db_session.query(FacturaEventoRecord)
            .filter(
                FacturaEventoRecord.factura_id == fid,
                FacturaEventoRecord.tipo_evento == "EXCEPCION_FE_AUTORIZADA",
            )
            .first()
        )
        assert evento is not None
        assert evento.motivo == "motivo que debe quedar grabado"

    def test_no_aplica_a_otra_factura(self, client, db_session):
        """La excepción es de UNA factura: la otra del mismo envío sigue
        bloqueada."""
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 99000)])
        o = _crear_oficio(client, f"FHUS-{ENV}", "2026-07-20T08:00")
        _escribir(client, o["id"], ENV)
        _autoriza_coordinacion(db_session)
        assert self._autorizar(client, _factura_id(client, F1)).status_code == 200
        assert _radicar(client, _factura_id(client, F1)).status_code == 200
        assert _radicar(client, _factura_id(client, F2)).status_code == 409

    def test_con_factura_electronica_no_hace_falta(self, client, db_session):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        o = _crear_oficio(client, f"FHUS-{ENV}", "2026-07-20T08:00")
        _escribir(client, o["id"], ENV)
        _autoriza_coordinacion(db_session)
        r = self._autorizar(client, _factura_id(client, F1))
        assert r.status_code == 409
        assert "no necesita excepción" in r.json()["detail"]

    def test_el_testigo_lleva_el_codigo_de_la_cuenta(self, client, db_session):
        """Regla del 23-09-2026: cada evento guarda la cuenta que actúa."""
        fid = self._sin_fe(client)
        _autoriza_coordinacion(db_session)
        assert self._autorizar(client, fid).status_code == 200
        evento = (
            db_session.query(FacturaEventoRecord)
            .filter(
                FacturaEventoRecord.factura_id == fid,
                FacturaEventoRecord.tipo_evento == "EXCEPCION_FE_AUTORIZADA",
            )
            .one()
        )
        assert evento.auditor_codigo == "coord"

    # Deshacer el reingreso borra los eventos de ese oficio. Si la excepción
    # se autorizó allí, también se va: nunca una excepción viva sin testigo.

    def _reingresa_y_autoriza(self, client, db_session):
        fid = self._sin_fe(client)
        assert _devolver(client, fid).status_code == 200
        _subir_radicacion(client, [_rad_fila("300001", F1, 250700)])
        ob = _crear_oficio(client, "FHUS-300001", "2026-07-25T08:00")
        assert _escribir(client, ob["id"], "300001").json()["reingresos"] == 1
        _autoriza_coordinacion(db_session)
        assert self._autorizar(client, fid).status_code == 200
        return fid, ob["id"]

    def _sigue_sin_excepcion(self, client, db_session, fid):
        f = db_session.get(FacturaPreauditoriaRecord, fid)
        db_session.refresh(f)
        assert f.excepcion_fe is None, "la excepción quedó viva sin su testigo"
        oc = _crear_oficio(client, "FHUS-300001-BIS", "2026-07-28T08:00")
        _escribir(client, oc["id"], "300001")
        assert _radicar(client, fid).status_code == 409

    def test_eliminar_el_oficio_del_reingreso_quita_la_excepcion(self, client, db_session):
        fid, oficio_b = self._reingresa_y_autoriza(client, db_session)
        assert client.delete(f"/preauditoria/oficios/{oficio_b}").status_code == 200
        self._sigue_sin_excepcion(client, db_session, fid)

    def test_quitar_la_factura_del_reingreso_quita_la_excepcion(self, client, db_session):
        fid, oficio_b = self._reingresa_y_autoriza(client, db_session)
        r = client.delete(f"/preauditoria/oficios/{oficio_b}/facturas/{fid}")
        assert r.status_code == 200 and r.json()["reingreso_revertido"], r.text
        self._sigue_sin_excepcion(client, db_session, fid)

    def test_la_autorizada_en_un_oficio_anterior_se_conserva(self, client, db_session):
        """Si la excepción se autorizó en el oficio anterior, deshacer el
        reingreso no la toca: su testigo sigue en el historial."""
        fid = self._sin_fe(client)
        _autoriza_coordinacion(db_session)
        assert self._autorizar(client, fid, motivo="autorizada en A").status_code == 200
        assert _devolver(client, fid).status_code == 200
        _subir_radicacion(client, [_rad_fila("300001", F1, 250700)])
        ob = _crear_oficio(client, "FHUS-300001", "2026-07-25T08:00")
        _escribir(client, ob["id"], "300001")
        assert client.delete(f"/preauditoria/oficios/{ob['id']}").status_code == 200
        f = db_session.get(FacturaPreauditoriaRecord, fid)
        db_session.refresh(f)
        assert f.excepcion_fe == "autorizada en A"


class TestAutoSync:
    def test_corregir_valor_y_nit_se_refleja(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700, nit="111")])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        # corregir la fuente (nuevo valor y NIT)
        r = _subir_radicacion(client, [_rad_fila(ENV, F1, 999999, nit="860002400")])
        assert r.json()["actualizadas"] == 1
        item = client.get("/preauditoria/consolidado").json()["items"][0]
        assert item["valor"] == 999999
        assert item["nit"] == "860002400"

    def test_fecha_factura_no_se_corre_un_dia(self, client):
        # HALLAZGO 1: F_FACTURA de la fuente (2026-05-20) no debe mostrarse 05-19.
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        item = client.get("/preauditoria/consolidado").json()["items"][0]
        assert item["f_factura"].startswith("2026-05-20")

    def test_agregar_correo_se_refleja(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        assert client.get("/preauditoria/consolidado").json()["items"][0]["correo_fe"] == "NO"
        _subir_dgreport(client, [F1])
        assert client.get("/preauditoria/consolidado").json()["items"][0]["correo_fe"] == "SI"


# ------------------------------------------------------------------
# Oficio de devolución PDF + estadísticas
# ------------------------------------------------------------------


class TestDevolucionYStats:
    def _setup_devueltas(self, client):
        _subir_radicacion(
            client,
            [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 10615224), _rad_fila(ENV, F3, 73500)],
        )
        _subir_dgreport(client, [F1, F2, F3])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        for f in (F1, F2):
            _devolver(client, _factura_id(client, f))
        return o

    def test_consecutivo_escrito_por_el_auditor(self, client):
        """La numeración la lleva SINAC por fuera: el auditor escribe la que va."""
        anio = datetime.now().year
        # el sistema sugiere el siguiente según lo registrado aquí
        sug = client.get("/preauditoria/consecutivo-sugerido").json()
        assert sug["consecutivo"] == f"DEV-PRE-AUD-0001-{anio}"

        o = self._setup_devueltas(client)
        # …pero el auditor escribe el 89, que es el que le corresponde
        r = client.post(
            f"/preauditoria/oficios/{o['id']}/oficio-devolucion", json={"consecutivo": "89"}
        )
        assert r.status_code == 200, r.text
        assert r.json()["consecutivo"] == f"DEV-PRE-AUD-0089-{anio}"
        # el PDF sale con ese consecutivo
        pdf = client.get(r.json()["pdf_url"])
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
        # y la sugerencia siguiente continúa desde ahí
        assert client.get("/preauditoria/consecutivo-sugerido").json()["consecutivo"] == (
            f"DEV-PRE-AUD-0090-{anio}"
        )

    def test_consecutivo_completo_y_repetido(self, client):
        anio = datetime.now().year
        o = self._setup_devueltas(client)
        r = client.post(
            f"/preauditoria/oficios/{o['id']}/oficio-devolucion",
            json={"consecutivo": f"dev-pre-aud-0120-{anio}"},  # completo, en minúsculas
        )
        assert r.status_code == 200, r.text
        assert r.json()["consecutivo"] == f"DEV-PRE-AUD-0120-{anio}"

        # el mismo consecutivo en otro oficio: se rechaza con mensaje claro
        _subir_radicacion(client, [_rad_fila("777777", "HUS0000700001", 5000)])
        o2 = _crear_oficio(client, "FHUS-OTRO-1", "2026-07-21T08:00")
        _escribir(client, o2["id"], "777777")
        _devolver(client, _factura_id(client, "HUS0000700001"))
        r2 = client.post(
            f"/preauditoria/oficios/{o2['id']}/oficio-devolucion",
            json={"consecutivo": f"DEV-PRE-AUD-0120-{anio}"},
        )
        assert r2.status_code == 409
        assert "ya fue usado" in r2.json()["detail"]

    def test_consecutivo_vacio_usa_el_sugerido(self, client):
        o = self._setup_devueltas(client)
        r = client.post(
            f"/preauditoria/oficios/{o['id']}/oficio-devolucion", json={"consecutivo": "  "}
        )
        assert r.status_code == 200, r.text
        assert r.json()["consecutivo"] == f"DEV-PRE-AUD-0001-{datetime.now().year}"

    def test_consecutivo_y_pdf(self, client):
        o = self._setup_devueltas(client)
        r = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["consecutivo"] == f"DEV-PRE-AUD-0001-{datetime.now().year}"
        assert d["total_facturas"] == 2
        pdf = client.get(d["pdf_url"])
        assert pdf.status_code == 200 and pdf.content[:5] == b"%PDF-"
        assert len(pdf.content) > 2000

    def test_el_pdf_lleva_el_codigo_del_auditor_no_su_nombre(self, client, db_session):
        """23-09-2026: el PDF se entrega a Facturación y no debe llevar el
        nombre real de quien lo generó, solo su código interno."""
        from app.api.deps import get_usuario_actual
        from app.main import app

        elias = UsuarioRecord(
            id=3,
            nombre="ELIAS CARVAJAL",
            email="glosashus15@sinacsc.com",
            rol="SUPER_ADMIN",
            activo=1,
            password_hash=get_password_hash("xxxx"),
        )
        db_session.add(elias)
        db_session.commit()
        app.dependency_overrides[get_usuario_actual] = lambda: elias
        o = self._setup_devueltas(client)
        r = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")
        assert r.status_code == 200, r.text
        pdf = client.get(r.json()["pdf_url"])
        texto = _texto_pdf(pdf.content)
        assert "glosashus15" in texto
        assert "ELIAS CARVAJAL" not in texto
        # …y el nombre real sí sigue disponible tal cual en el listado normal
        # (esto NO cambió: solo el PDF entregado a Facturación se codifica).
        listado = client.get("/preauditoria/oficios-devolucion").json()
        assert listado["items"][0]["generado_por"] == "ELIAS CARVAJAL"

    def test_cada_factura_lleva_el_codigo_de_quien_la_audito_a_ella_no_de_quien_genero(
        self, client, db_session
    ):
        """23-09-2026, pedido de Yesid: un oficio puede juntar facturas que
        auditó gente distinta — el PDF debe decir, por CADA factura, quién
        la gestionó a ELLA, no solo el código de quien generó el documento
        completo (que puede ser un tercero, como un coordinador)."""
        from app.api.deps import get_usuario_actual
        from app.main import app

        maricela = UsuarioRecord(
            id=5,
            nombre="MARICELA ROJAS",
            email="glosashus05@sinacsc.com",
            rol="AUDITOR",
            activo=1,
            password_hash=get_password_hash("xxxx"),
        )
        jhon = UsuarioRecord(
            id=6,
            nombre="JHON JAIMES",
            email="glosashus04@sinacsc.com",
            rol="AUDITOR",
            activo=1,
            password_hash=get_password_hash("xxxx"),
        )
        db_session.add_all([maricela, jhon])
        db_session.commit()

        _subir_radicacion(
            client,
            [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 10615224)],
        )
        _subir_dgreport(client, [F1, F2])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)

        app.dependency_overrides[get_usuario_actual] = lambda: maricela
        _devolver(client, _factura_id(client, F1))
        app.dependency_overrides[get_usuario_actual] = lambda: jhon
        _devolver(client, _factura_id(client, F2))

        # Un tercero (coordinador) genera el oficio: su código NO debe
        # aparecer pegado a ninguna factura, solo en el pie de página.
        admin = _actuar_como_admin(db_session)
        r = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")
        assert r.status_code == 200, r.text
        pdf = client.get(r.json()["pdf_url"])
        texto = _texto_pdf(pdf.content)

        # Ningún nombre real de auditor sale en el PDF.
        assert "MARICELA ROJAS" not in texto
        assert "JHON JAIMES" not in texto
        assert admin.nombre not in texto

        # F2 (HUS...521070) va antes que F1 (HUS...521680) — orden por
        # factura— y cada código queda pegado a SU propia factura, no a la
        # del vecino ni a la de quien generó el oficio.
        i_f2 = texto.index(F2)
        i_cod_jhon = texto.index("glosashus04")
        i_f1 = texto.index(F1)
        i_cod_maricela = texto.index("glosashus05")
        assert i_f2 < i_cod_jhon < i_f1 < i_cod_maricela

    def test_dos_cuentas_con_el_mismo_nombre_real_no_se_confunden(self, client, db_session):
        """Caso real (23-09-2026): "EDGAR SILVA" resultó ser el nombre de
        DOS cuentas a la vez (`carterahus02` y `devoluciones1`). El PDF
        mostró el nombre real en vez de un código, porque reconstruir el
        código DESPUÉS del hecho, por nombre, no puede saber cuál de las dos
        decidió. El arreglo: el código se sella en el propio evento AL
        MOMENTO de auditar (cuando sí se sabe con certeza qué cuenta actuó),
        así que esta ambigüedad ya no debe afectar a los oficios nuevos."""
        from app.api.deps import get_usuario_actual
        from app.main import app

        edgar_carterahus = UsuarioRecord(
            id=7,
            nombre="EDGAR SILVA",
            email="carterahus02@sinacsc.com",
            rol="AUDITOR",
            activo=1,
            password_hash=get_password_hash("xxxx"),
        )
        edgar_devoluciones = UsuarioRecord(
            id=8,
            nombre="EDGAR SILVA",
            email="devoluciones1@sinacsc.com",
            rol="AUDITOR",
            activo=1,
            password_hash=get_password_hash("xxxx"),
        )
        db_session.add_all([edgar_carterahus, edgar_devoluciones])
        db_session.commit()

        _subir_radicacion(
            client,
            [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 10615224)],
        )
        _subir_dgreport(client, [F1, F2])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)

        app.dependency_overrides[get_usuario_actual] = lambda: edgar_carterahus
        _devolver(client, _factura_id(client, F1))
        app.dependency_overrides[get_usuario_actual] = lambda: edgar_devoluciones
        _devolver(client, _factura_id(client, F2))

        _actuar_como_admin(db_session)
        r = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")
        assert r.status_code == 200, r.text
        pdf = client.get(r.json()["pdf_url"])
        texto = _texto_pdf(pdf.content)

        # Nunca el nombre real, ni siquiera para el caso ambiguo.
        assert "EDGAR SILVA" not in texto
        # Cada código pegado a SU factura — no el de la otra cuenta de Edgar.
        i_f2 = texto.index(F2)
        i_cod_devoluciones = texto.index("devoluciones1")
        i_f1 = texto.index(F1)
        i_cod_carterahus = texto.index("carterahus02")
        assert i_f2 < i_cod_devoluciones < i_f1 < i_cod_carterahus

    def test_un_oficio_de_antes_de_este_cambio_reconstruye_el_codigo_por_nombre(
        self, client, db_session
    ):
        """Los oficios generados antes de este cambio no guardaron el código:
        el PDF lo reconstruye buscando el nombre en Usuarios."""
        from app.models.db import OficioDevolucionRecord

        db_session.add(
            UsuarioRecord(
                id=4,
                nombre="YENFERSON ORTEGA",
                email="glosashus07@sinacsc.com",
                rol="AUDITOR",
                activo=1,
                password_hash=get_password_hash("xxxx"),
            )
        )
        o = self._setup_devueltas(client)
        r = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")
        assert r.status_code == 200, r.text
        # Simula un oficio viejo: sin generado_por_codigo, solo con el nombre.
        dev = db_session.get(OficioDevolucionRecord, r.json()["id"])
        dev.generado_por = "YENFERSON ORTEGA"
        dev.generado_por_codigo = None
        db_session.commit()
        pdf = client.get(r.json()["pdf_url"])
        texto = _texto_pdf(pdf.content)
        assert "glosashus07" in texto
        assert "YENFERSON ORTEGA" not in texto

    def test_si_el_nombre_es_de_un_equipo_compartido_no_adivina_el_codigo(self, client, db_session):
        """Caso real: el EQUIPO ASEGURADORAS comparte el mismo nombre entre
        varios correos. Sin poder saber cuál lo generó, el PDF muestra el
        nombre tal cual — nunca el código de OTRA persona."""
        from app.models.db import OficioDevolucionRecord

        for correo in ("glosashus12@sinacsc.com", "glosashus10@sinacsc.com"):
            db_session.add(
                UsuarioRecord(
                    nombre="A_A_A_A (EQUIPO ASEGURADORAS)",
                    email=correo,
                    rol="AUDITOR",
                    activo=1,
                    password_hash=get_password_hash("xxxx"),
                )
            )
        o = self._setup_devueltas(client)
        r = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")
        assert r.status_code == 200, r.text
        dev = db_session.get(OficioDevolucionRecord, r.json()["id"])
        dev.generado_por = "A_A_A_A (EQUIPO ASEGURADORAS)"
        dev.generado_por_codigo = None
        db_session.commit()
        pdf = client.get(r.json()["pdf_url"])
        texto = _texto_pdf(pdf.content)
        assert "A_A_A_A (EQUIPO ASEGURADORAS)" in texto

    def test_sin_devueltas_400(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F3, 73500)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        assert client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion").status_code == 400

    def test_estadisticas(self, client):
        self._setup_devueltas(client)
        _radicar(client, _factura_id(client, F3))
        d = client.get("/preauditoria/estadisticas").json()
        assert d["total_facturas"] == 3
        assert d["auditadas"] == 3
        assert d["devueltas"] == 2
        assert d["radicar"] == 1
        assert d["por_auditor"][0]["auditor"] == "CLAUDIA"
        assert d["valor_total"] == 250700 + 10615224 + 73500


# ------------------------------------------------------------------
# Eliminar oficios (solo admin/coordinador)
# ------------------------------------------------------------------


class TestEliminarOficio:
    def _admin(self, db_session):
        u = UsuarioRecord(
            id=2,
            nombre="ADMIN",
            email="admin@hus.gov.co",
            rol="SUPER_ADMIN",
            activo=1,
            password_hash=get_password_hash("xxxx"),
        )
        db_session.add(u)
        db_session.commit()
        return u

    def test_auditor_no_puede_eliminar(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        r = client.delete(f"/preauditoria/oficios/{o['id']}")
        assert r.status_code == 403  # el fixture es rol AUDITOR

    def test_admin_elimina_y_libera_envio(self, client, db_session):
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        admin = self._admin(db_session)
        app.dependency_overrides[get_coordinador_o_admin] = lambda: admin
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        r = client.delete(f"/preauditoria/oficios/{o['id']}")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["facturas_borradas"] == 1 and d["envios_liberados"] == 1
        # el consolidado quedó limpio y el envío se puede volver a escribir
        assert client.get("/preauditoria/consolidado").json()["total"] == 0
        o2 = _crear_oficio(client, "FHUS-NUEVO-1", "2026-07-21T08:00")
        assert _escribir(client, o2["id"], ENV).json()["nuevas"] == 1

    def test_no_elimina_con_pdf_emitido(self, client, db_session):
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        admin = self._admin(db_session)
        app.dependency_overrides[get_coordinador_o_admin] = lambda: admin
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        _devolver(client, _factura_id(client, F1))
        client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")
        r = client.delete(f"/preauditoria/oficios/{o['id']}")
        assert r.status_code == 409
        assert "devolución" in r.json()["detail"]

    def test_masivo_reporta_rechazados(self, client, db_session):
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        admin = self._admin(db_session)
        app.dependency_overrides[get_coordinador_o_admin] = lambda: admin
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        r = client.post("/preauditoria/oficios/eliminar-masivo", json={"ids": [o["id"], 9999]})
        d = r.json()
        assert len(d["eliminados"]) == 1
        assert d["rechazados"][0]["id"] == 9999


# ------------------------------------------------------------------
# Eliminar un oficio de DEVOLUCIÓN generado por error
# ------------------------------------------------------------------


class TestEliminarOficioDevolucion:
    def _admin(self, db_session):
        u = UsuarioRecord(
            id=3,
            nombre="ADMIN",
            email="admin2@hus.gov.co",
            rol="SUPER_ADMIN",
            activo=1,
            password_hash=get_password_hash("xxxx"),
        )
        db_session.add(u)
        db_session.commit()
        return u

    def _con_devolucion(self, client):
        """Deja una factura devuelta y su oficio de devolución generado."""
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        _devolver(client, _factura_id(client, F1))
        dev = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion").json()
        return o, dev

    def test_auditor_no_puede_eliminar(self, client):
        _o, dev = self._con_devolucion(client)
        r = client.delete(f"/preauditoria/oficios-devolucion/{dev['id']}")
        assert r.status_code == 403  # el fixture es rol AUDITOR

    def test_admin_elimina_y_libera_las_facturas(self, client, db_session):
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        app.dependency_overrides[get_coordinador_o_admin] = lambda: self._admin(db_session)
        _o, dev = self._con_devolucion(client)
        r = client.delete(f"/preauditoria/oficios-devolucion/{dev['id']}")
        assert r.status_code == 200, r.text
        assert r.json()["consecutivo"] == dev["consecutivo"]
        assert r.json()["facturas_liberadas"] == 1
        # desaparece del listado y su PDF ya no existe
        assert client.get("/preauditoria/oficios-devolucion").json()["total"] == 0
        assert client.get(f"/preauditoria/oficios-devolucion/{dev['id']}/pdf").status_code == 404
        # la factura SIGUE devuelta: no se le cambió la decisión
        f = client.get(f"/preauditoria/facturas/{_factura_id(client, F1)}").json()
        assert f["resultado"] == "DEVUELTA"
        assert f["num_devoluciones"] == 1
        assert f["oficio_devolucion_id"] is None

    def test_tras_eliminar_se_puede_generar_el_oficio_de_nuevo(self, client, db_session):
        """El caso de uso real: el consecutivo salió equivocado y hay que
        rehacer el oficio con el número correcto."""
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        app.dependency_overrides[get_coordinador_o_admin] = lambda: self._admin(db_session)
        o, dev = self._con_devolucion(client)
        client.delete(f"/preauditoria/oficios-devolucion/{dev['id']}")
        r = client.post(
            f"/preauditoria/oficios/{o['id']}/oficio-devolucion",
            json={"consecutivo": "77"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["consecutivo"].startswith("DEV-PRE-AUD-0077-")
        assert r.json()["total_facturas"] == 1

    def test_el_consecutivo_borrado_se_puede_reutilizar(self, client, db_session):
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        app.dependency_overrides[get_coordinador_o_admin] = lambda: self._admin(db_session)
        o, dev = self._con_devolucion(client)
        usado = dev["consecutivo"]
        client.delete(f"/preauditoria/oficios-devolucion/{dev['id']}")
        r = client.post(
            f"/preauditoria/oficios/{o['id']}/oficio-devolucion",
            json={"consecutivo": usado},
        )
        assert r.status_code == 200, r.text
        assert r.json()["consecutivo"] == usado

    def test_tras_eliminar_la_factura_se_puede_revertir(self, client, db_session):
        """Con el oficio emitido la reversión está bloqueada; al eliminarlo,
        la factura vuelve a poder corregirse."""
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        app.dependency_overrides[get_coordinador_o_admin] = lambda: self._admin(db_session)
        _o, dev = self._con_devolucion(client)
        fid = _factura_id(client, F1)
        _actuar_como_admin(db_session)  # revertir una decidida es de administración
        bloqueada = client.patch(
            f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "PENDIENTE"}
        )
        assert bloqueada.status_code == 409
        client.delete(f"/preauditoria/oficios-devolucion/{dev['id']}")
        r = client.patch(f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "PENDIENTE"})
        assert r.status_code == 200, r.text
        assert client.get(f"/preauditoria/facturas/{fid}").json()["resultado"] == "PENDIENTE"

    def test_el_historial_de_la_devolucion_no_se_borra(self, client, db_session):
        """Queda constancia de que la factura sí fue devuelta ese día."""
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        app.dependency_overrides[get_coordinador_o_admin] = lambda: self._admin(db_session)
        _o, dev = self._con_devolucion(client)
        client.delete(f"/preauditoria/oficios-devolucion/{dev['id']}")
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        devueltas = [e for e in h["eventos"] if e["tipo"] == "DEVUELTA"]
        assert len(devueltas) == 1
        assert devueltas[0]["motivo"]

    def test_eliminar_uno_que_no_existe(self, client, db_session):
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        app.dependency_overrides[get_coordinador_o_admin] = lambda: self._admin(db_session)
        assert client.delete("/preauditoria/oficios-devolucion/9999").status_code == 404


# ------------------------------------------------------------------
# Eliminar UN envío cargado por error (solo admin/coordinador)
# ------------------------------------------------------------------


class TestEliminarEnvio:
    def _admin(self, db_session):
        u = UsuarioRecord(
            id=4,
            nombre="ADMIN",
            email="admin4@hus.gov.co",
            rol="SUPER_ADMIN",
            activo=1,
            password_hash=get_password_hash("xxxx"),
        )
        db_session.add(u)
        db_session.commit()
        return u

    def _como_admin(self, db_session):
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        app.dependency_overrides[get_coordinador_o_admin] = lambda: self._admin(db_session)

    def test_auditor_no_puede(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        assert client.delete(f"/preauditoria/oficios/{o['id']}/envios/{ENV}").status_code == 403

    def test_borra_solo_ese_envio_y_lo_libera(self, client, db_session):
        self._como_admin(db_session)
        otro = "229999"
        _subir_radicacion(
            client,
            [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 98000), _rad_fila(otro, F3, 55000)],
        )
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        _escribir(client, o["id"], otro)
        assert client.get("/preauditoria/consolidado").json()["total"] == 3

        r = client.delete(f"/preauditoria/oficios/{o['id']}/envios/{ENV}")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["envio"] == ENV and d["facturas_borradas"] == 2

        # el otro envío quedó intacto…
        cons = client.get("/preauditoria/consolidado").json()
        assert cons["total"] == 1 and cons["items"][0]["factura"] == F3
        # …el oficio sigue existiendo con un solo envío…
        assert [e["envio"] for e in d["oficio"]["envios_escritos"]] == [otro]
        # …y el envío borrado se puede volver a escribir
        assert _escribir(client, o["id"], ENV).json()["nuevas"] == 2

    def test_envio_inexistente(self, client, db_session):
        self._como_admin(db_session)
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        r = client.delete(f"/preauditoria/oficios/{o['id']}/envios/{ENV}")
        assert r.status_code == 404
        assert "no está cargado" in r.json()["detail"]

    def test_no_borra_con_pdf_emitido(self, client, db_session):
        self._como_admin(db_session)
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        _devolver(client, _factura_id(client, F1))
        client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")
        r = client.delete(f"/preauditoria/oficios/{o['id']}/envios/{ENV}")
        assert r.status_code == 409
        assert "devolución ya" in r.json()["detail"]

    def test_reingreso_vuelve_a_su_devolucion(self, client, db_session):
        """Si el envío traía una factura a subsanar, quitarlo la devuelve a su
        estado anterior sin borrarla ni perder el historial."""
        self._como_admin(db_session)
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o1 = _crear_oficio(client, "FHUS-1")
        _escribir(client, o1["id"], ENV)
        _devolver(client, _factura_id(client, F1), motivo="Falta epicrisis")
        # reingresa en otro oficio/envío para subsanar
        _subir_radicacion(client, [_rad_fila("229305", F1, 250700)])
        o2 = _crear_oficio(client, "FHUS-2", "2026-07-21T08:00")
        assert _escribir(client, o2["id"], "229305").json()["reingresos"] == 1

        r = client.delete(f"/preauditoria/oficios/{o2['id']}/envios/229305")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["facturas_borradas"] == 0 and d["subsanaciones_revertidas"] == 1
        # la factura sigue viva, devuelta y en su oficio original
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        assert h["actual"]["resultado"] == "DEVUELTA"
        assert h["actual"]["oficio_fhus"] == "FHUS-1"
        assert h["actual"]["motivo_devolucion"] == "Falta epicrisis"


# ------------------------------------------------------------------
# Limpiar TODO el módulo (solo admin/coordinador)
# ------------------------------------------------------------------


class TestLimpiarTodo:
    def _admin(self, db_session):
        u = UsuarioRecord(
            id=3,
            nombre="ADMIN",
            email="admin2@hus.gov.co",
            rol="SUPER_ADMIN",
            activo=1,
            password_hash=get_password_hash("xxxx"),
        )
        db_session.add(u)
        db_session.commit()
        return u

    def _poblar(self, client):
        """Deja el módulo con datos de todas las tablas: 1 oficio, 1 envío,
        2 facturas (1 radicada + 1 devuelta), 4 eventos y 1 oficio de
        devolución emitido."""
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 98000)])
        _subir_dgreport(client, [F1])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        _radicar(client, _factura_id(client, F1))
        _devolver(client, _factura_id(client, F2))
        assert client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion").status_code == 200
        return o

    def test_auditor_no_puede(self, client):
        r = client.post("/preauditoria/admin/limpiar-todo", json={"confirmacion": "BORRAR TODO"})
        assert r.status_code == 403  # el fixture es rol AUDITOR

    def test_exige_confirmacion_exacta(self, client, db_session):
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        app.dependency_overrides[get_coordinador_o_admin] = lambda: self._admin(db_session)
        r = client.post("/preauditoria/admin/limpiar-todo", json={"confirmacion": "si, borrar"})
        assert r.status_code == 400
        assert "BORRAR TODO" in r.json()["detail"]

    def test_limpia_proceso_y_conserva_fuentes(self, client, db_session):
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        app.dependency_overrides[get_coordinador_o_admin] = lambda: self._admin(db_session)
        self._poblar(client)
        # La confirmación tolera minúsculas/espacios.
        r = client.post("/preauditoria/admin/limpiar-todo", json={"confirmacion": " borrar todo "})
        assert r.status_code == 200, r.text
        b = r.json()["borrado"]
        assert b["oficios_recepcion"] == 1
        assert b["facturas"] == 2
        assert b["eventos"] == 4  # 2 escritas + 1 radicada + 1 devuelta
        assert b["envios_cargados"] == 1
        assert b["oficios_devolucion"] == 1
        assert "fuente_radicacion" not in b  # las fuentes NO se tocaron
        # El proceso quedó en cero…
        assert client.get("/preauditoria/oficios").json()["total"] == 0
        assert client.get("/preauditoria/consolidado").json()["total"] == 0
        assert client.get("/preauditoria/oficios-devolucion").json()["total"] == 0
        # …pero las fuentes siguen cargadas.
        res = client.get("/preauditoria/fuentes/resumen").json()
        assert res["radicacion_facturas"] == 2
        assert res["dgreport_facturas"] == 1
        # Se puede empezar de cero: mismo envío re-escribible y consecutivo
        # SINAC reiniciado en 0001.
        o2 = _crear_oficio(client, "FHUS-DESPUES-1")
        assert _escribir(client, o2["id"], ENV).json()["nuevas"] == 2
        _devolver(client, _factura_id(client, F2))
        d = client.post(f"/preauditoria/oficios/{o2['id']}/oficio-devolucion").json()
        assert d["consecutivo"].startswith("DEV-PRE-AUD-0001-")

    def test_limpia_incluyendo_fuentes(self, client, db_session):
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        app.dependency_overrides[get_coordinador_o_admin] = lambda: self._admin(db_session)
        self._poblar(client)
        r = client.post(
            "/preauditoria/admin/limpiar-todo",
            json={"confirmacion": "BORRAR TODO", "incluir_fuentes": True},
        )
        assert r.status_code == 200, r.text
        b = r.json()["borrado"]
        assert b["fuente_radicacion"] == 2
        assert b["fuente_facturacion_electronica"] == 1
        res = client.get("/preauditoria/fuentes/resumen").json()
        assert res["radicacion_facturas"] == 0
        assert res["dgreport_facturas"] == 0


# ------------------------------------------------------------------
# Excel especial para oficios de ADRES (información completa)
# ------------------------------------------------------------------

ENTIDAD_ADRES = "ADMINISTRADORA DE LOS RECURSOS DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD "


class TestExportAdres:
    def test_descarga_con_formato_del_consolidado(self, client):
        _subir_radicacion(
            client,
            [
                _rad_fila(ENV, F1, 250700, nit=svc.NIT_ADRES, entidad=ENTIDAD_ADRES),
                _rad_fila(ENV, F2, 98000, nit=svc.NIT_ADRES, entidad=ENTIDAD_ADRES),
                _rad_fila(ENV, F3, 55000),  # otra entidad: NO debe salir en el Excel
            ],
        )
        _subir_dgreport(client, [F1])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        _radicar(client, _factura_id(client, F1))
        _devolver(client, _factura_id(client, F2), motivo="Falta FURIPS")
        assert client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion").status_code == 200
        # La lista de oficios marca que este tiene facturas de ADRES.
        of = client.get("/preauditoria/oficios").json()["items"][0]
        assert of["tiene_adres"] is True
        r = client.get(f"/preauditoria/oficios/{o['id']}/export-adres.xlsx")
        assert r.status_code == 200
        from openpyxl import load_workbook

        ws = load_workbook(BytesIO(r.content)).active
        filas = list(ws.iter_rows(values_only=True))
        encabezado = list(filas[0])
        # Tramo SINAC en el orden del consolidado real…
        assert encabezado[:14] == [
            "Item",
            "Fecha_Recibido",
            "Envío",
            "AUD",
            "HUS",
            "Fecha_Factura",
            "Valor",
            "NIT",
            "Entidad",
            "Correo F.E.",
            "Observación Preauditoria Radicación SINAC",
            "Radicar_1",
            "Observaciones Adicionales",
            "Fecha_Entrega_Fact",
        ]
        # …seguido de las columnas de las otras áreas (vienen vacías).
        assert encabezado[14] == "Observación_FACTURACIÓN"
        assert encabezado[-1] == "INFOPOL"
        assert "Radicar_2" in encabezado
        assert len(filas) == 3  # encabezado + las 2 facturas ADRES (F3 no sale)
        assert [f[0] for f in filas[1:]] == [1, 2]  # Item consecutivo
        por_hus = {
            dict(zip(encabezado[:14], f))["HUS"]: dict(zip(encabezado[:14], f)) for f in filas[1:]
        }
        # F1 radicada
        f1 = por_hus[F1]
        assert f1["HUS"] == F1
        assert f1["AUD"] == "CLAUDIA"
        assert str(f1["NIT"]) == svc.NIT_ADRES
        assert f1["Entidad"] == ENTIDAD_ADRES.strip()
        assert f1["Correo F.E."] == "SI"
        assert f1["Valor"] == 250700
        assert f1["Radicar_1"] == "SI"
        assert f1["Observación Preauditoria Radicación SINAC"] == "SOPORTES COMPLETOS"
        assert f1["Fecha_Entrega_Fact"] in ("", None)  # la llena a mano quien entrega
        # F2 devuelta: motivo + consecutivo del oficio de devolución, Radicar_1=NO
        f2 = por_hus[F2]
        assert f2["HUS"] == F2
        assert f2["Correo F.E."] == "NO"
        assert f2["Radicar_1"] == "NO"
        obs2 = f2["Observación Preauditoria Radicación SINAC"]
        assert "Falta FURIPS" in obs2 and "DEV-PRE-AUD-0001" in obs2
        # el tramo de las otras áreas viene vacío
        assert all(v in ("", None) for v in filas[1][14:])

    def test_reconoce_adres_por_nombre_sin_nit(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700, nit="901037916-6", entidad="ADRES ")])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        assert client.get("/preauditoria/oficios").json()["items"][0]["tiene_adres"] is True

    def test_oficio_sin_adres_no_aplica(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        of = client.get("/preauditoria/oficios").json()["items"][0]
        assert of["tiene_adres"] is False
        r = client.get(f"/preauditoria/oficios/{o['id']}/export-adres.xlsx")
        assert r.status_code == 404
        assert "ADRES" in r.json()["detail"]


# ------------------------------------------------------------------
# Cargue masivo por bloques (memoria acotada en el servidor de 1 GB)
# ------------------------------------------------------------------


class TestCargueMasivoPorBloques:
    """Los archivos grandes se guardan por bloques para no agotar la memoria.

    Estas pruebas fijan que trocear el cargue NO cambia el resultado: mismos
    conteos, sin duplicar y sin perder la idempotencia del upsert.
    """

    def _filas(self, n, valor=100.0):
        return [
            {
                "factura": f"HUS{i:07d}",
                "envio": ENV,
                "f_recibido": datetime(2026, 7, 20),
                "f_factura": datetime(2026, 7, 1),
                "valor": valor + i,
                "nit": svc.NIT_ADRES,
                "entidad": "ADRES",
                "estado_radicacion": "Registrado",
            }
            for i in range(n)
        ]

    def test_conteos_exactos_cruzando_bloques(self, db_session, monkeypatch):
        # 20-08-2026: se comparaba el diccionario COMPLETO con ==. El cargue
        # ahora devuelve además `filas_procesadas` y `completo`, para poder
        # decirle al auditor qué SÍ quedó guardado cuando un cargue se corta a
        # mitad. Lo que esta prueba cuida son los CONTEOS, así que se comparan
        # esos y no la forma exacta del diccionario.
        def _conteos(r: dict) -> dict:
            return {k: r[k] for k in ("nuevas", "actualizadas", "sin_cambio")}

        monkeypatch.setattr(svc, "TAM_BLOQUE_UPSERT", 3)  # 10 filas → 4 bloques
        filas = self._filas(10)
        primero = svc.upsert_radicacion(db_session, filas, "a.xlsx", "YESID")
        assert _conteos(primero) == {"nuevas": 10, "actualizadas": 0, "sin_cambio": 0}
        assert primero["completo"] is True
        assert primero["filas_procesadas"] == 10

        # re-subir el mismo archivo: todo sin cambio (idempotente)
        assert _conteos(svc.upsert_radicacion(db_session, filas, "a.xlsx", "YESID")) == {
            "nuevas": 0,
            "actualizadas": 0,
            "sin_cambio": 10,
        }
        # subir el archivo corregido: todo actualizado, sin duplicar
        for f in filas:
            f["valor"] += 1
        assert _conteos(svc.upsert_radicacion(db_session, filas, "b.xlsx", "YESID")) == {
            "nuevas": 0,
            "actualizadas": 10,
            "sin_cambio": 0,
        }
        assert db_session.query(RadicacionCuentaRecord).count() == 10

    def test_factura_repetida_en_otro_bloque_no_duplica(self, db_session, monkeypatch):
        monkeypatch.setattr(svc, "TAM_BLOQUE_UPSERT", 2)
        filas = self._filas(3)
        filas.append(dict(filas[0]))  # la misma factura, ya en otro bloque
        res = svc.upsert_radicacion(db_session, filas, "a.xlsx", "YESID")
        assert res["nuevas"] == 3 and res["sin_cambio"] == 1
        assert db_session.query(RadicacionCuentaRecord).count() == 3

    def test_dgreport_por_bloques(self, db_session, monkeypatch):
        monkeypatch.setattr(svc, "TAM_BLOQUE_UPSERT", 2)
        filas = [
            {"factura": f"HUS{i:07d}", "correo_fe": "SI", "numero_fe": f"CUFE{i}"} for i in range(7)
        ]
        assert svc.upsert_dgreport(db_session, filas, "d.xlsx", "YESID")["nuevas"] == 7
        assert svc.upsert_dgreport(db_session, filas, "d.xlsx", "YESID")["sin_cambio"] == 7
        assert db_session.query(DgReportRecord).count() == 7

    def test_archivo_mas_grande_que_un_bloque_real(self, db_session):
        """Con el tamaño de bloque real (2.000): un archivo de 2.500 filas."""
        filas = self._filas(2500)
        assert svc.upsert_radicacion(db_session, filas, "a.xlsx", "YESID")["nuevas"] == 2500
        assert db_session.query(RadicacionCuentaRecord).count() == 2500
        assert svc.upsert_radicacion(db_session, filas, "a.xlsx", "YESID")["sin_cambio"] == 2500

    def test_el_parseo_comparte_los_textos_repetidos(self, client):
        """ENTIDAD/NIT se repiten miles de veces: deben compartir una sola copia."""
        filas = [_rad_fila(ENV, f"HUS{i:07d}", 1000 + i) for i in range(50)]
        datos = svc.parsear_excel_radicacion(_excel(RAD_HEADERS, filas))
        entidades = [f["entidad"] for f in datos["facturas"]]
        assert len(entidades) == 50
        # todas las filas apuntan al MISMO objeto de texto, no a 50 copias
        assert len({id(e) for e in entidades}) == 1
        assert entidades[0] == "AXA COLPATRIA"  # y se sigue recortando


# ------------------------------------------------------------------
# Semáforo (unidad, sin cambios respecto de v1)
# ------------------------------------------------------------------


class TestSemaforo:
    RECIBIDO = datetime(2026, 7, 20, 8, 30)  # lunes

    def test_limite_tercer_dia_habil(self):
        assert (
            svc.calcular_semaforo(self.RECIBIDO, hoy=date(2026, 7, 20))["fecha_limite"]
            == "2026-07-23"
        )

    def test_amarillo_penultimo(self):
        assert svc.calcular_semaforo(self.RECIBIDO, hoy=date(2026, 7, 22))["estado"] == "AMARILLO"

    def test_rojo_ultimo(self):
        assert svc.calcular_semaforo(self.RECIBIDO, hoy=date(2026, 7, 23))["estado"] == "ROJO"

    def test_vencido(self):
        assert svc.calcular_semaforo(self.RECIBIDO, hoy=date(2026, 7, 24))["estado"] == "VENCIDO"

    def test_finde_no_cuenta(self):
        assert (
            svc.calcular_semaforo(datetime(2026, 7, 24, 16, 0), hoy=date(2026, 7, 24))[
                "fecha_limite"
            ]
            == "2026-07-29"
        )


# ------------------------------------------------------------------
# Parsers (unidad)
# ------------------------------------------------------------------


class TestParsers:
    def test_radicacion_mapea_columnas_reales(self):
        r = svc.parsear_excel_radicacion(_excel(RAD_HEADERS, [_rad_fila(ENV, F1, 250700)]))
        assert len(r["facturas"]) == 1
        f = r["facturas"][0]
        assert f["factura"] == F1 and f["envio"] == ENV and f["valor"] == 250700
        assert f["nit"] == "860002400"
        assert f["entidad"] == "AXA COLPATRIA"

    def test_dgreport_mapea(self):
        r = svc.parsear_excel_dgreport(_excel(DG_HEADERS, [["2026-07-10", F1, "CUFEX"]]))
        assert r["facturas"][0]["factura"] == F1
        assert r["facturas"][0]["correo_fe"] == "SI"

    def test_radicacion_sin_columnas_avisa(self):
        r = svc.parsear_excel_radicacion(_excel(["OTRA", "COSA"], [[1, 2]]))
        assert r["facturas"] == [] and r["advertencias"]

    def test_salta_encabezados_y_totales_repetidos(self):
        """El reporte real repite el encabezado y trae filas de TOTAL: se saltan.

        Cubre el atajo rápido del parseo (evitar normalizar 191.859 veces):
        los valores ASCII alfanuméricos se comparan directo y los que traen
        acentos o signos siguen pasando por la normalización completa.
        """
        filas = [
            _rad_fila(ENV, F1, 250700),
            _rad_fila(ENV, "FACTURA", 0),  # encabezado repetido
            _rad_fila(ENV, "Total", 999),  # fila de total
            _rad_fila(ENV, " total ", 999),  # con espacios
            _rad_fila(ENV, "FACTÚRA", 0),  # con acento → normalizada
            _rad_fila(ENV, F2, 98000),
        ]
        r = svc.parsear_excel_radicacion(_excel(RAD_HEADERS, filas))
        assert sorted(f["factura"] for f in r["facturas"]) == sorted([F1, F2])

    def test_anulado_en_cualquier_forma_se_descarta(self):
        """El estado llega escrito de varias formas; todas cuentan como anulada."""
        filas = [
            _rad_fila(ENV, F1, 1, estado="Anulado"),
            _rad_fila(ENV, F2, 2, estado="ANULADA"),
            _rad_fila(ENV, F3, 3, estado="anulado_entidad"),
            _rad_fila(ENV, "HUS0000999999", 4, estado="Radicado_Entidad"),
        ]
        r = svc.parsear_excel_radicacion(_excel(RAD_HEADERS, filas))
        assert [f["factura"] for f in r["facturas"]] == ["HUS0000999999"]
        assert "3 radicación(es) 'Anulado' descartada(s)" in r["advertencias"]

    def test_lee_archivos_sin_dimensiones_declaradas(self):
        """El reporte de DGH no declara <dimension>: debe leerse igual.

        Se omite el barrido previo de openpyxl (12 s en el archivo real), así
        que esta prueba fija que quitarlo no cambia lo que se lee.
        """
        import zipfile

        contenido = _excel(RAD_HEADERS, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 98000)])
        # el Excel de prueba sí declara dimensiones: se le quitan para simular
        # el reporte real de Dinámica Gerencial
        entrada = BytesIO()
        with zipfile.ZipFile(BytesIO(contenido)) as orig:
            with zipfile.ZipFile(entrada, "w", zipfile.ZIP_DEFLATED) as nuevo:
                for item in orig.infolist():
                    datos = orig.read(item.filename)
                    if item.filename.startswith("xl/worksheets/sheet"):
                        datos = re.sub(rb"<dimension[^>]*/>", b"", datos)
                    nuevo.writestr(item, datos)
        sin_dim = entrada.getvalue()
        assert b"<dimension" not in zipfile.ZipFile(BytesIO(sin_dim)).read(
            "xl/worksheets/sheet1.xml"
        )
        r = svc.parsear_excel_radicacion(sin_dim)
        assert sorted(f["factura"] for f in r["facturas"]) == sorted([F1, F2])
        assert r["leidas"] == 2


# ------------------------------------------------------------------
# Buscar en el consolidado (por factura, entidad o NIT)
# ------------------------------------------------------------------


class TestBuscarEnConsolidado:
    """La búsqueda cruza el consolidado con la fuente, que en producción tiene
    ~190.000 filas. La subconsulta se restringe primero a las facturas que ya
    están en el consolidado; estas pruebas fijan que el resultado sea el mismo
    que recorriendo la fuente entera."""

    def _preparar(self, client):
        _subir_radicacion(
            client,
            [
                _rad_fila(ENV, F1, 250700, nit="860002184", entidad="AXA COLPATRIA SEGUROS S.A."),
                _rad_fila(ENV, F2, 10615224, nit="860002400", entidad="LA PREVISORA S A"),
                # Este envío NO se escribe: la factura queda solo en la fuente.
                _rad_fila(
                    "999999", F3, 73500, nit="860002184", entidad="AXA COLPATRIA SEGUROS S.A."
                ),
            ],
        )
        _subir_dgreport(client, [F1])  # con correo F.E., para poder radicarla
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)

    def _buscar(self, client, q):
        d = client.get(f"/preauditoria/consolidado?q={q}").json()
        assert d["total"] == len(d["items"]), "el contador y las filas no coinciden"
        return sorted(i["factura"] for i in d["items"])

    def test_busca_por_entidad(self, client):
        self._preparar(client)
        assert self._buscar(client, "AXA") == [F1]

    def test_busca_por_nit(self, client):
        self._preparar(client)
        assert self._buscar(client, "860002400") == [F2]

    def test_busca_por_numero_de_factura(self, client):
        self._preparar(client)
        assert self._buscar(client, F2) == [F2]

    def test_no_trae_lo_que_solo_vive_en_la_fuente(self, client):
        """F3 tiene la MISMA entidad que F1, pero su envío nunca se escribió:
        no está en el consolidado y no debe aparecer. Es la razón por la que
        restringir la subconsulta no cambia el resultado."""
        self._preparar(client)
        assert F3 not in self._buscar(client, "AXA")

    def test_no_distingue_mayusculas(self, client):
        self._preparar(client)
        assert self._buscar(client, "axa") == self._buscar(client, "AXA") == [F1]

    def test_coincidencia_parcial(self, client):
        self._preparar(client)
        assert self._buscar(client, "PREVISORA") == [F2]

    def test_sin_resultados(self, client):
        self._preparar(client)
        assert self._buscar(client, "SANITAS") == []

    def test_se_combina_con_los_otros_filtros(self, client):
        """Buscar 'AXA' y filtrar por radicadas no debe traer la pendiente."""
        self._preparar(client)
        d = client.get("/preauditoria/consolidado?q=AXA&resultado=RADICAR").json()
        assert d["total"] == 0
        _radicar(client, _factura_id(client, F1))
        d = client.get("/preauditoria/consolidado?q=AXA&resultado=RADICAR").json()
        assert [i["factura"] for i in d["items"]] == [F1]


# ------------------------------------------------------------------
# Una factura devuelta no se repite en dos oficios de devolución
# ------------------------------------------------------------------


class TestDevueltasYaSalidas:
    """Caso real del 29-07: el oficio decía "Dev 3" y el PDF salió con 1
    factura, porque las otras dos ya habían salido en un oficio anterior. El
    sistema hacía lo correcto; lo que faltaba era decirlo en pantalla."""

    def _tres_devueltas(self, client):
        _subir_radicacion(
            client,
            [
                _rad_fila(ENV, F1, 175500),
                _rad_fila(ENV, F2, 13781171),
                _rad_fila(ENV, F3, 13229822),
            ],
        )
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        for f in (F1, F2, F3):
            _devolver(client, _factura_id(client, f))
        return o

    def test_cuenta_las_que_faltan_por_salir(self, client):
        o = self._tres_devueltas(client)
        d = client.get(f"/preauditoria/oficios/{o['id']}").json()
        assert d["devueltas"] == 3
        assert d["devueltas_sin_oficio"] == 3

    def test_tras_generar_no_quedan_por_salir(self, client):
        o = self._tres_devueltas(client)
        dev = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion").json()
        assert dev["total_facturas"] == 3
        d = client.get(f"/preauditoria/oficios/{o['id']}").json()
        # siguen devueltas, pero ya salieron: el botón debe quedar deshabilitado
        assert d["devueltas"] == 3
        assert d["devueltas_sin_oficio"] == 0

    def test_cada_factura_dice_en_que_oficio_salio(self, client):
        o = self._tres_devueltas(client)
        dev = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion").json()
        d = client.get(f"/preauditoria/oficios/{o['id']}").json()
        for f in d["facturas"]:
            assert f["consecutivo_devolucion"] == dev["consecutivo"]

    def test_el_segundo_oficio_solo_lleva_la_nueva(self, client):
        """La secuencia exacta del auditor: genera un oficio con 2, después
        devuelve una tercera y genera otro. El segundo lleva SOLO esa."""
        _subir_radicacion(
            client,
            [
                _rad_fila(ENV, F1, 175500),
                _rad_fila(ENV, F2, 13781171),
                _rad_fila(ENV, F3, 13229822),
            ],
        )
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        _devolver(client, _factura_id(client, F1))
        _devolver(client, _factura_id(client, F2))
        primero = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion").json()
        assert primero["total_facturas"] == 2

        _devolver(client, _factura_id(client, F3))
        d = client.get(f"/preauditoria/oficios/{o['id']}").json()
        assert d["devueltas"] == 3 and d["devueltas_sin_oficio"] == 1

        segundo = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion").json()
        assert segundo["total_facturas"] == 1
        assert segundo["consecutivo"] != primero["consecutivo"]
        # y cada una quedó sellada con SU oficio
        porf = {
            f["factura"]: f["consecutivo_devolucion"]
            for f in client.get(f"/preauditoria/oficios/{o['id']}").json()["facturas"]
        }
        assert porf[F1] == porf[F2] == primero["consecutivo"]
        assert porf[F3] == segundo["consecutivo"]

    def test_mensaje_claro_si_ya_salieron_todas(self, client):
        o = self._tres_devueltas(client)
        client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")
        r = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")
        assert r.status_code == 400
        detalle = r.json()["detail"]
        assert "ya salieron" in detalle
        assert "no se repite" in detalle
        # NO debe decir que falte marcar devoluciones: eso confundía
        assert "primero marque" not in detalle

    def test_mensaje_distinto_si_no_hay_devoluciones(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 175500)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        r = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")
        assert r.status_code == 400
        assert "primero marque" in r.json()["detail"]


# ------------------------------------------------------------------
# Solo administración modifica auditorías ya decididas + informe de gestión
# ------------------------------------------------------------------


class TestSoloAdminModificaDecididas:
    def _setup(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        o = _crear_oficio(client, "FHUS-ROL-1", "2026-07-20T08:00")
        _escribir(client, o["id"], ENV)
        return o, _factura_id(client, F1)

    def test_auditor_no_corrige_observacion_de_radicada(self, client):
        _o, fid = self._setup(client)
        assert _radicar(client, fid).status_code == 200
        r = client.patch(
            f"/preauditoria/facturas/{fid}/observacion", json={"observaciones": "CAMBIO"}
        )
        assert r.status_code == 403, r.text
        assert "coordinación o administración" in r.json()["detail"]

    def test_auditor_no_corrige_observacion_de_devuelta(self, client):
        _o, fid = self._setup(client)
        assert _devolver(client, fid).status_code == 200
        r = client.patch(
            f"/preauditoria/facturas/{fid}/observacion", json={"observaciones": "CAMBIO"}
        )
        assert r.status_code == 403, r.text

    def test_auditor_no_revierte_la_decision_de_otra_persona(self, client, db_session):
        """Desde el 20-08 cada auditor deshace LO SUYO; lo de otro, no."""
        _o, fid = self._setup(client)
        assert _radicar(client, fid).status_code == 200
        f = db_session.get(FacturaPreauditoriaRecord, fid)
        f.auditor = "OTRA PERSONA"
        db_session.commit()
        r = client.patch(f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "PENDIENTE"})
        assert r.status_code == 403, r.text
        assert "OTRA PERSONA" in r.json()["detail"]
        # la decisión no cambió
        assert client.get(f"/preauditoria/facturas/{fid}").json()["resultado"] == "RADICAR"

    def test_auditor_si_anota_mientras_este_pendiente(self, client):
        """La regla es sobre auditorías DECIDIDAS: mientras la factura siga
        pendiente, el auditor anota su observación con normalidad."""
        _o, fid = self._setup(client)
        r = client.patch(
            f"/preauditoria/facturas/{fid}/observacion", json={"observaciones": "NOTA PREVIA"}
        )
        assert r.status_code == 200, r.text
        assert r.json()["observaciones"] == "NOTA PREVIA"

    def test_admin_corrige_y_revierte(self, client, db_session):
        _o, fid = self._setup(client)
        assert _devolver(client, fid, motivo="Falta FURIPS").status_code == 200
        _actuar_como_admin(db_session)
        r = client.patch(
            f"/preauditoria/facturas/{fid}/observacion", json={"observaciones": "CORREGIDO"}
        )
        assert r.status_code == 200, r.text
        assert r.json()["motivo_devolucion"] == "CORREGIDO"
        r2 = client.patch(f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "PENDIENTE"})
        assert r2.status_code == 200, r2.text


class TestInformeGestion:
    def test_informe_descargable_con_sus_hojas(self, client):
        from openpyxl import load_workbook

        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 100)])
        _subir_dgreport(client, [F1, F2])
        o = _crear_oficio(client, "FHUS-INF-1", "2026-07-20T08:00")
        _escribir(client, o["id"], ENV)
        assert _radicar(client, _factura_id(client, F1)).status_code == 200
        assert (
            _devolver(client, _factura_id(client, F2), motivo="Falta epicrisis").status_code == 200
        )
        client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")

        r = client.get("/preauditoria/estadisticas/informe.xlsx")
        assert r.status_code == 200, r.text
        assert "spreadsheetml" in r.headers["content-type"]
        wb = load_workbook(BytesIO(r.content))
        assert wb.sheetnames == [
            "RESUMEN",
            "POR AUDITOR",
            "POR OFICIO",
            "DEVOLUCIONES",
            "HISTORIAL",
        ]

        resumen = {f[0]: f[1] for f in wb["RESUMEN"].iter_rows(min_row=2, values_only=True)}
        assert resumen["Facturas en el consolidado"] == 2
        assert resumen["Radicadas / subsanadas"] == 1
        assert resumen["Devueltas (estado actual)"] == 1
        assert resumen["Oficios de devolución emitidos"] == 1
        assert resumen["Valor radicado"] == 250700

        auditores = list(wb["POR AUDITOR"].iter_rows(min_row=2, values_only=True))
        assert auditores[0][0] == "CLAUDIA" and auditores[0][1] == 2

        oficios = list(wb["POR OFICIO"].iter_rows(min_row=2, values_only=True))
        assert oficios[0][0] == "FHUS-INF-1" and oficios[0][3] == 2

        eventos = list(wb["HISTORIAL"].iter_rows(min_row=2, values_only=True))
        tipos = [e[4] for e in eventos]
        assert "ESCRITA" in tipos and "RADICADA" in tipos and "DEVUELTA" in tipos


# ------------------------------------------------------------------
# Quitar UNA factura del oficio (entró por error) — solo admin/coordinador
#
# Caso real 19-08-2026, envío 232047: la fuente de Radicación arrastró la
# factura HUS0000538528 de un cargue anterior; el DGH mostraba 12 facturas y
# el sistema traía 13. Antes tocaba quitar el envío entero y reescribirlo.
# ------------------------------------------------------------------


class TestQuitarFactura:
    def _admin(self, db_session):
        u = UsuarioRecord(
            id=7,
            nombre="ADMIN QF",
            email="admin7@hus.gov.co",
            rol="SUPER_ADMIN",
            activo=1,
            password_hash=get_password_hash("xxxx"),
        )
        db_session.add(u)
        db_session.commit()
        return u

    def _como_admin(self, db_session):
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        app.dependency_overrides[get_coordinador_o_admin] = lambda: self._admin(db_session)

    def test_auditor_no_puede(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        fid = _factura_id(client, F1)
        assert client.delete(f"/preauditoria/oficios/{o['id']}/facturas/{fid}").status_code == 403

    def test_quita_solo_esa_factura_y_deja_el_resto(self, client, db_session):
        self._como_admin(db_session)
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 98000)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        fid = _factura_id(client, F2)

        r = client.delete(f"/preauditoria/oficios/{o['id']}/facturas/{fid}")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["factura"] == F2 and d["borrada"] is True

        # La otra factura del mismo envío sigue intacta…
        cons = client.get("/preauditoria/consolidado").json()
        assert cons["total"] == 1 and cons["items"][0]["factura"] == F1
        # …el envío sigue cargado (con una factura menos en el conteo)…
        envios = {e["envio"]: e["total_facturas"] for e in d["oficio"]["envios_escritos"]}
        assert envios == {ENV: 1}
        # …y el oficio ya no la cuenta.
        assert d["oficio"]["total_facturas"] == 1

    def test_no_quita_una_factura_de_otro_oficio(self, client, db_session):
        self._como_admin(db_session)
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila("229999", F3, 55000)])
        o1 = _crear_oficio(client)
        o2 = _crear_oficio(client, radicado="FHUS-AS-I00999-26")
        _escribir(client, o1["id"], ENV)
        _escribir(client, o2["id"], "229999")

        r = client.delete(f"/preauditoria/oficios/{o1['id']}/facturas/{_factura_id(client, F3)}")
        assert r.status_code == 409
        assert "ya no pertenece" in r.json()["detail"]
        assert client.get("/preauditoria/consolidado").json()["total"] == 2

    def test_no_quita_si_ya_salio_en_un_oficio_de_devolucion(self, client, db_session):
        self._como_admin(db_session)
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        fid = _factura_id(client, F1)
        _devolver(client, fid)
        client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")

        r = client.delete(f"/preauditoria/oficios/{o['id']}/facturas/{fid}")
        assert r.status_code == 409
        assert "oficio de devolución" in r.json()["detail"]
        assert client.get("/preauditoria/consolidado").json()["total"] == 1

    def test_reingresada_vuelve_a_su_devolucion_anterior(self, client, db_session):
        """Si la factura venía reingresada para subsanar, no se borra su
        historial: se revierte el reingreso y vuelve a quedar devuelta."""
        self._como_admin(db_session)
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o1 = _crear_oficio(client)
        _escribir(client, o1["id"], ENV)
        fid = _factura_id(client, F1)
        _devolver(client, fid, motivo="Falta epicrisis")
        o2 = _crear_oficio(client, radicado="FHUS-AS-I00888-26")
        _escribir(client, o2["id"], ENV)  # reingreso para subsanar

        r = client.delete(f"/preauditoria/oficios/{o2['id']}/facturas/{fid}")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["borrada"] is False and d["reingreso_revertido"] is True

        hist = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        assert hist["actual"]["resultado"] == "DEVUELTA"
        assert hist["actual"]["oficio_fhus"] == o1["numero_radicado"]
        assert hist["actual"]["motivo_devolucion"] == "Falta epicrisis"
        # El historial de la devolución NO se perdió.
        assert "DEVUELTA" in [e["tipo"] for e in hist["eventos"]]


# ------------------------------------------------------------------
# Facturas que la fuente arrastra de un cargue anterior (la "fantasma")
# ------------------------------------------------------------------


class TestFuenteRezagada:
    def _envejecer(self, db_session, factura, dias=30):
        from datetime import timedelta as _td

        from app.core.tz import ahora_utc

        fila = (
            db_session.query(RadicacionCuentaRecord)
            .filter(RadicacionCuentaRecord.factura == factura)
            .one()
        )
        fila.actualizado_en = ahora_utc() - _td(days=dias)
        fila.importado_en = fila.actualizado_en
        db_session.commit()

    def test_preview_avisa_de_la_factura_vieja(self, client, db_session):
        _subir_radicacion(
            client,
            [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 98000), _rad_fila(ENV, F3, 55000)],
        )
        self._envejecer(db_session, F3)
        o = _crear_oficio(client)

        p = client.get(f"/preauditoria/oficios/{o['id']}/envios/{ENV}/preview").json()
        assert p["facturas_rezagadas"] == [F3]
        assert len(p["avisos_fuente"]) == 1
        assert F3 in p["avisos_fuente"][0] and "DGH" in p["avisos_fuente"][0]

    def test_al_cargar_el_envio_queda_la_advertencia(self, client, db_session):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F3, 55000)])
        self._envejecer(db_session, F3)
        o = _crear_oficio(client)

        d = _escribir(client, o["id"], ENV).json()
        assert d["nuevas"] == 2  # se carga igual: la fuente manda
        assert any(F3 in a for a in d["advertencias"])

    def test_sin_diferencia_de_fechas_no_avisa_nada(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 98000)])
        o = _crear_oficio(client)
        p = client.get(f"/preauditoria/oficios/{o['id']}/envios/{ENV}/preview").json()
        assert p["facturas_rezagadas"] == [] and p["avisos_fuente"] == []


class TestFuenteRezagadaEscenariosReales:
    """El aviso tiene que acertar en el flujo real de la Radicación.

    Lo probó el caso del 19-08-2026: la fuente llevaba 15 días sin
    re-subirse, así que las 13 facturas del envío 232047 (incluida la que
    facturación ya había sacado) tenían la MISMA fecha y el aviso no podía
    distinguirlas. Y al re-subir el Excel, si solo se sellaran las filas que
    cambian, las que siguen igual quedarían señaladas por error.
    """

    def _envejecer_todo(self, db_session, dias=30):
        from datetime import timedelta as _td

        from app.core.tz import ahora_utc

        for fila in db_session.query(RadicacionCuentaRecord).all():
            fila.importado_en = ahora_utc() - _td(days=dias)
            fila.actualizado_en = fila.importado_en
        db_session.commit()

    def _rezagadas(self, client, oficio_id, envio=ENV):
        return client.get(f"/preauditoria/oficios/{oficio_id}/envios/{envio}/preview").json()[
            "facturas_rezagadas"
        ]

    def test_resubir_el_excel_senala_solo_la_que_ya_no_viene(self, client, db_session):
        """El caso real: se re-sube el Excel y una factura ya no aparece."""
        _subir_radicacion(
            client,
            [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 98000), _rad_fila(ENV, F3, 55000)],
        )
        self._envejecer_todo(db_session)
        # Excel de hoy: facturación ya sacó F3 del envío, así que no viene.
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 98000)])
        o = _crear_oficio(client)
        assert self._rezagadas(client, o["id"]) == [F3]

    def test_resubir_el_mismo_excel_con_una_correccion_no_acusa_a_las_demas(
        self, client, db_session
    ):
        """Sellar solo lo que cambia dejaría 2 falsos positivos por cada
        corrección de facturación."""
        _subir_radicacion(
            client,
            [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 98000), _rad_fila(ENV, F3, 55000)],
        )
        self._envejecer_todo(db_session)
        # mismo archivo completo, con el valor de F1 corregido
        _subir_radicacion(
            client,
            [_rad_fila(ENV, F1, 250800), _rad_fila(ENV, F2, 98000), _rad_fila(ENV, F3, 55000)],
        )
        o = _crear_oficio(client)
        assert self._rezagadas(client, o["id"]) == []

    def test_agregar_una_factura_al_envio_no_acusa_a_las_viejas(self, client, db_session):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 98000)])
        self._envejecer_todo(db_session)
        _subir_radicacion(
            client,
            [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 98000), _rad_fila(ENV, F3, 55000)],
        )
        o = _crear_oficio(client)
        assert self._rezagadas(client, o["id"]) == []

    def test_fuente_vieja_sin_resubir_no_acusa_a_nadie(self, client, db_session):
        """Como el 19-08: la fuente lleva días sin re-subirse. Todas las filas
        son igual de viejas y el sistema NO puede señalar a ninguna."""
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 98000)])
        self._envejecer_todo(db_session)
        o = _crear_oficio(client)
        assert self._rezagadas(client, o["id"]) == []


class TestRevertirReingresoConservaSuOficioEmitido:
    """Al deshacer un reingreso, la factura vuelve amarrada al oficio de
    devolución que ya se le emitió — si no, el sistema dejaba emitir un
    segundo oficio con la tabla del PDF vacía."""

    def _como_admin(self, db_session):
        from app.api.deps import get_coordinador_o_admin
        from app.main import app

        u = UsuarioRecord(
            id=11,
            nombre="ADMIN REV",
            email="admin11@hus.gov.co",
            rol="SUPER_ADMIN",
            activo=1,
            password_hash=get_password_hash("xxxx"),
        )
        db_session.add(u)
        db_session.commit()
        app.dependency_overrides[get_coordinador_o_admin] = lambda: u

    def _escenario(self, client, db_session):
        """Factura devuelta con oficio emitido y reenviada a un oficio B."""
        self._como_admin(db_session)
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        oA = _crear_oficio(client, radicado="FHUS-AS-I00001-26")
        _escribir(client, oA["id"], ENV)
        fid = _factura_id(client, F1)
        _devolver(client, fid)
        dev = client.post(f"/preauditoria/oficios/{oA['id']}/oficio-devolucion").json()
        oB = _crear_oficio(client, radicado="FHUS-AS-I00002-26")
        _escribir(client, oB["id"], ENV)  # reingreso para subsanar
        return oA, oB, fid, dev

    def test_al_quitar_la_factura_vuelve_a_su_oficio_de_devolucion(self, client, db_session):
        oA, oB, fid, dev = self._escenario(client, db_session)
        r = client.delete(f"/preauditoria/oficios/{oB['id']}/facturas/{fid}")
        assert r.status_code == 200, r.text

        fichaA = client.get(f"/preauditoria/oficios/{oA['id']}").json()
        suya = [f for f in fichaA["facturas"] if f["factura"] == F1][0]
        assert suya["estado"] in ("DEVUELTA_PEND_SUBSANACION", "NUEVAMENTE_DEVUELTA")
        assert suya["consecutivo_devolucion"] == dev["consecutivo"]
        # …y el oficio A no vuelve a ofrecerla para un segundo oficio.
        assert fichaA["devueltas_sin_oficio"] == 0

    def test_al_quitar_el_envio_pasa_lo_mismo(self, client, db_session):
        oA, oB, fid, dev = self._escenario(client, db_session)
        r = client.delete(f"/preauditoria/oficios/{oB['id']}/envios/{ENV}")
        assert r.status_code == 200, r.text
        fichaA = client.get(f"/preauditoria/oficios/{oA['id']}").json()
        suya = [f for f in fichaA["facturas"] if f["factura"] == F1][0]
        assert suya["consecutivo_devolucion"] == dev["consecutivo"]

    def test_no_deja_emitir_un_segundo_oficio_por_la_misma_factura(self, client, db_session):
        oA, oB, fid, dev = self._escenario(client, db_session)
        client.delete(f"/preauditoria/oficios/{oB['id']}/facturas/{fid}")
        r2 = client.post(f"/preauditoria/oficios/{oA['id']}/oficio-devolucion")
        assert r2.status_code != 200 or r2.json().get("total_facturas", 0) == 0


# ------------------------------------------------------------------
# Envíos que no dejaron todas sus facturas en el oficio
# (caso real 20-08-2026: la ventana mostraba 5 envíos y 4 facturas)
# ------------------------------------------------------------------


class TestEnvioSinTodasSusFacturas:
    """Cuando una factura del envío ya venía abierta (o radicada) en otro
    oficio, el sistema la omite: el envío queda cargado pero sin ella. La
    pantalla debe decir cuántas quedaron de verdad y dónde está la que falta."""

    ENV_B = "229999"

    def _dos_oficios(self, client):
        """F1 se queda abierta en el oficio A; el envío se vuelve a escribir en B."""
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(self.ENV_B, F2, 120000)])
        _subir_dgreport(client, [F1, F2])
        oA = _crear_oficio(client, radicado="FHUS-AS-I01188-26")
        _escribir(client, oA["id"], ENV)
        oB = _crear_oficio(client, radicado="FHUS-AS-I01190-26", fecha="2026-07-22T08:30")
        _escribir(client, oB["id"], ENV)  # F1 sigue pendiente en A: se omite
        _escribir(client, oB["id"], self.ENV_B)  # esta sí entra
        return oA, oB

    def _envio(self, ficha, envio):
        return [e for e in ficha["envios_escritos"] if e["envio"] == envio][0]

    def test_el_chip_dice_cuantas_quedaron_de_verdad(self, client):
        _, oB = self._dos_oficios(client)
        ficha = client.get(f"/preauditoria/oficios/{oB['id']}").json()
        assert ficha["total_facturas"] == 1  # solo F2
        vacio = self._envio(ficha, ENV)
        assert vacio["total_facturas"] == 1  # lo que traía la fuente
        assert vacio["en_este_oficio"] == 0  # lo que quedó aquí
        completo = self._envio(ficha, self.ENV_B)
        assert completo["en_este_oficio"] == completo["total_facturas"] == 1
        assert completo["faltantes"] == []

    def test_dice_cual_factura_falta_y_donde_quedo(self, client):
        _, oB = self._dos_oficios(client)
        ficha = client.get(f"/preauditoria/oficios/{oB['id']}").json()
        falta = self._envio(ficha, ENV)["faltantes"]
        assert len(falta) == 1
        assert falta[0]["factura"] == F1
        assert falta[0]["oficio"] == "FHUS-AS-I01188-26"
        assert "pendiente" in falta[0]["motivo"]
        assert "FHUS-AS-I01188-26" in falta[0]["motivo"]

    def test_la_factura_ya_radicada_se_explica_distinto(self, client):
        oA, _ = self._dos_oficios(client)
        _radicar(client, _factura_id(client, F1))  # queda cerrada en A
        oC = _crear_oficio(client, radicado="FHUS-AS-I01191-26", fecha="2026-07-23T08:30")
        _escribir(client, oC["id"], ENV)
        ficha = client.get(f"/preauditoria/oficios/{oC['id']}").json()
        falta = self._envio(ficha, ENV)["faltantes"]
        assert falta[0]["factura"] == F1
        assert "radicada" in falta[0]["motivo"]
        assert oA["numero_radicado"] in falta[0]["motivo"]

    def test_si_se_va_a_otro_oficio_el_de_origen_lo_dice(self, client):
        """Devuelta en A y reingresada en C: el chip de A deja de mentir."""
        oA, _ = self._dos_oficios(client)
        _devolver(client, _factura_id(client, F1))
        oC = _crear_oficio(client, radicado="FHUS-AS-I01192-26", fecha="2026-07-24T08:30")
        _escribir(client, oC["id"], ENV)  # reingreso: F1 se muda al oficio C
        fichaA = client.get(f"/preauditoria/oficios/{oA['id']}").json()
        assert fichaA["total_facturas"] == 0
        falta = self._envio(fichaA, ENV)["faltantes"]
        assert falta[0]["factura"] == F1
        assert "FHUS-AS-I01192-26" in falta[0]["motivo"]

    def test_la_lista_de_oficios_tambien_cuenta_lo_que_quedo(self, client):
        _, oB = self._dos_oficios(client)
        items = client.get("/preauditoria/oficios").json()["items"]
        fila = [o for o in items if o["id"] == oB["id"]][0]
        assert self._envio(fila, ENV)["en_este_oficio"] == 0
        # La lista no hace la consulta cara del detalle (no debe volverse lenta).
        assert "faltantes" not in self._envio(fila, ENV)

    def test_el_envio_normal_no_genera_ningun_aviso(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 120000)])
        _subir_dgreport(client, [F1, F2])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        ficha = client.get(f"/preauditoria/oficios/{o['id']}").json()
        e = self._envio(ficha, ENV)
        assert e["en_este_oficio"] == e["total_facturas"] == 2
        assert e["faltantes"] == []

    def test_quitar_una_factura_a_proposito_no_deja_avisos(self, client, db_session):
        """Si el auditor la quitó con la 🗑, el sistema no le insiste."""
        _actuar_como_admin(db_session)
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 120000)])
        _subir_dgreport(client, [F1, F2])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        fid = _factura_id(client, F1)
        assert client.delete(f"/preauditoria/oficios/{o['id']}/facturas/{fid}").status_code == 200
        ficha = client.get(f"/preauditoria/oficios/{o['id']}").json()
        e = self._envio(ficha, ENV)
        assert e["en_este_oficio"] == e["total_facturas"] == 1
        assert e["faltantes"] == []


# ------------------------------------------------------------------
# Corregir el número de un oficio mal digitado
# (caso real 20-08-2026: quedó FHUS-AS-101190-26, con un uno por la I)
# ------------------------------------------------------------------


class TestRenombrarOficio:
    def _con_factura(self, client, radicado="FHUS-AS-101190-26"):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        o = _crear_oficio(client, radicado=radicado)
        _escribir(client, o["id"], ENV)
        return o

    def test_el_auditor_no_puede_corregirlo(self, client):
        o = self._con_factura(client)
        r = client.patch(
            f"/preauditoria/oficios/{o['id']}", json={"numero_radicado": "FHUS-AS-I01190-26"}
        )
        assert r.status_code == 403

    def test_el_numero_queda_corregido_en_todas_partes(self, client, db_session):
        _actuar_como_admin(db_session)
        o = self._con_factura(client)
        r = client.patch(
            f"/preauditoria/oficios/{o['id']}", json={"numero_radicado": " fhus-as-i01190-26 "}
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["antes"] == "FHUS-AS-101190-26"
        assert d["ahora"] == "FHUS-AS-I01190-26"
        assert d["facturas"] == 1
        assert d["eventos"] >= 1
        # …en el oficio, en la factura del consolidado y en el historial.
        assert d["oficio"]["numero_radicado"] == "FHUS-AS-I01190-26"
        hist = client.get(f"/preauditoria/facturas/{F1}/historial").json()
        assert hist["actual"]["oficio_fhus"] == "FHUS-AS-I01190-26"
        assert all(
            e["oficio_fhus"] == "FHUS-AS-I01190-26" for e in hist["eventos"] if e.get("oficio_fhus")
        )

    def test_no_deja_pisar_el_numero_de_otro_oficio(self, client, db_session):
        _actuar_como_admin(db_session)
        o = self._con_factura(client)
        otro = _crear_oficio(client, radicado="FHUS-AS-I01196-26", fecha="2026-07-25T08:30")
        r = client.patch(
            f"/preauditoria/oficios/{o['id']}", json={"numero_radicado": otro["numero_radicado"]}
        )
        assert r.status_code == 409
        assert "otro oficio" in r.json()["detail"]

    def test_el_numero_vacio_se_rechaza_con_mensaje(self, client, db_session):
        _actuar_como_admin(db_session)
        o = self._con_factura(client)
        r = client.patch(f"/preauditoria/oficios/{o['id']}", json={"numero_radicado": "   "})
        assert r.status_code == 400
        assert "Escriba el número" in r.json()["detail"]

    def test_dejar_el_mismo_numero_no_rompe_nada(self, client, db_session):
        _actuar_como_admin(db_session)
        o = self._con_factura(client)
        r = client.patch(
            f"/preauditoria/oficios/{o['id']}", json={"numero_radicado": o["numero_radicado"]}
        )
        assert r.status_code == 200
        assert r.json()["sin_cambios"] is True

    def test_el_oficio_que_no_existe_avisa(self, client, db_session):
        _actuar_como_admin(db_session)
        r = client.patch(
            "/preauditoria/oficios/9999", json={"numero_radicado": "FHUS-AS-I09999-26"}
        )
        assert r.status_code == 404


# ------------------------------------------------------------------
# Cada auditor deshace LO SUYO (regla acordada el 20-08-2026)
# ------------------------------------------------------------------


class TestDeshacerLoSuyo:
    """Antes «Dejar pendiente» era solo de coordinación y el auditor quedaba
    trancado con su propio error de dedo. Ahora deshace lo suyo, mientras esa
    auditoría no haya salido del hospital en un oficio de devolución."""

    def _factura(self, client, factura=F1, envio=ENV, radicado="FHUS-ROL-9"):
        _subir_radicacion(client, [_rad_fila(envio, factura, 250700)])
        _subir_dgreport(client, [factura])
        o = _crear_oficio(client, radicado, "2026-07-20T08:00")
        _escribir(client, o["id"], envio)
        return o, _factura_id(client, factura)

    def test_el_auditor_deshace_su_propia_radicacion(self, client):
        _o, fid = self._factura(client)
        assert _radicar(client, fid).status_code == 200
        r = client.patch(f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "PENDIENTE"})
        assert r.status_code == 200, r.text
        assert client.get(f"/preauditoria/facturas/{fid}").json()["resultado"] == "PENDIENTE"

    def test_el_auditor_deshace_su_propia_devolucion(self, client):
        _o, fid = self._factura(client)
        assert _devolver(client, fid).status_code == 200
        r = client.patch(f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "PENDIENTE"})
        assert r.status_code == 200, r.text
        d = client.get(f"/preauditoria/facturas/{fid}").json()
        assert d["resultado"] == "PENDIENTE"
        assert d["num_devoluciones"] == 0

    def test_no_deshace_lo_que_ya_salio_en_un_oficio_de_devolucion(self, client, db_session):
        """Ese PDF ya está en manos de la entidad: eso sí es de coordinación."""
        o, fid = self._factura(client)
        assert _devolver(client, fid).status_code == 200
        dev = client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion")
        assert dev.status_code == 200, dev.text
        r = client.patch(f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "PENDIENTE"})
        assert r.status_code == 403, r.text
        assert "oficio de devolución" in r.json()["detail"]
        # Tampoco coordinación: ese PDF ya está en manos de la entidad (regla
        # que ya existía). Para deshacerlo hay que eliminar antes el oficio de
        # devolución.
        _actuar_como_admin(db_session)
        r2 = client.patch(f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "PENDIENTE"})
        assert r2.status_code == 409, r2.text
        assert "no se puede revertir" in r2.json()["detail"]

    def test_la_regla_sola_sin_pasar_por_la_pagina(self):
        """La decide el servicio, para que el router solo la aplique."""
        from types import SimpleNamespace

        from app.services import preauditoria_service as s

        propia = SimpleNamespace(factura=F1, auditor="CLAUDIA", oficio_devolucion_id=None)
        ajena = SimpleNamespace(factura=F1, auditor="EDGAR", oficio_devolucion_id=None)
        emitida = SimpleNamespace(factura=F1, auditor="CLAUDIA", oficio_devolucion_id=7)
        assert s.puede_revertir(propia, "claudia", False)[0] is True
        assert s.puede_revertir(propia, " CLAUDIA ", False)[0] is True
        assert s.puede_revertir(ajena, "CLAUDIA", False)[0] is False
        assert s.puede_revertir(emitida, "CLAUDIA", False)[0] is False
        # Coordinación pasa por encima de las dos restricciones.
        assert s.puede_revertir(ajena, "CLAUDIA", True)[0] is True
        assert s.puede_revertir(emitida, "CLAUDIA", True)[0] is True

    def test_la_factura_sin_auditor_no_la_deshace_cualquiera(self):
        from types import SimpleNamespace

        from app.services import preauditoria_service as s

        huerfana = SimpleNamespace(factura=F1, auditor=None, oficio_devolucion_id=None)
        puede, motivo = s.puede_revertir(huerfana, "CLAUDIA", False)
        assert puede is False
        assert "otra persona" in motivo


# ------------------------------------------------------------------
# El oficio del que la factura YA SALIÓ (caso real 21-08-2026)
# ------------------------------------------------------------------


class TestOficioQueYaCumplio:
    """La factura entró aquí, se devolvió, salió en el oficio de devolución y
    reingresó en el oficio siguiente. El oficio viejo pedía «resuélvala allá y
    vuelva a escribir el envío aquí» —cuando ya no hay nada que hacer— y encima
    se quedaba en rojo para siempre."""

    def _escenario(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 3285631)])
        _subir_dgreport(client, [F1])
        viejo = _crear_oficio(client, radicado="FHUS-AS-I01196-26", fecha="2026-07-15T08:30")
        _escribir(client, viejo["id"], ENV)
        _devolver(client, _factura_id(client, F1), motivo="Adjuntar historia clínica")
        dev = client.post(f"/preauditoria/oficios/{viejo['id']}/oficio-devolucion").json()
        nuevo = _crear_oficio(client, radicado="FHUS-AS-I01212-26", fecha="2026-07-22T08:30")
        _escribir(client, nuevo["id"], ENV)  # reingresa: la factura se muda
        return viejo, nuevo, dev

    def test_el_aviso_dice_que_ya_siguio_su_camino(self, client):
        viejo, nuevo, dev = self._escenario(client)
        ficha = client.get(f"/preauditoria/oficios/{viejo['id']}").json()
        falta = ficha["envios_escritos"][0]["faltantes"][0]
        assert falta["factura"] == F1
        assert falta["cerrado"] is True
        assert "ya pasó por este oficio" in falta["motivo"]
        assert dev["consecutivo"] in falta["motivo"]
        assert "FHUS-AS-I01212-26" in falta["motivo"]
        # …y NO le pide al auditor que la vuelva a escribir aquí.
        assert "vuelva a escribir el envío aquí" not in falta["motivo"]

    def test_el_oficio_vacio_queda_completado_y_no_en_rojo(self, client):
        viejo, _nuevo, _dev = self._escenario(client)
        ficha = client.get(f"/preauditoria/oficios/{viejo['id']}").json()
        assert ficha["total_facturas"] == 0
        assert ficha["semaforo"]["estado"] == "COMPLETADO"

    def test_un_oficio_recien_registrado_sigue_corriendo_su_plazo(self, client):
        """El que nunca ha tenido facturas no está cumplido: le falta trabajar."""
        o = _crear_oficio(client, radicado="FHUS-AS-I01300-26", fecha="2026-07-15T08:30")
        ficha = client.get(f"/preauditoria/oficios/{o['id']}").json()
        assert ficha["total_facturas"] == 0
        assert ficha["semaforo"]["estado"] != "COMPLETADO"

    def test_la_que_nunca_entro_sigue_pidiendo_accion(self, client):
        """Contraste: si la factura jamás pasó por el oficio, el aviso sí pide
        resolverla en el otro oficio."""
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        a = _crear_oficio(client, radicado="FHUS-AS-I01188-26")
        _escribir(client, a["id"], ENV)  # la factura queda abierta aquí
        b = _crear_oficio(client, radicado="FHUS-AS-I01190-26", fecha="2026-07-22T08:30")
        _escribir(client, b["id"], ENV)  # aquí no entra: sigue abierta en A
        ficha = client.get(f"/preauditoria/oficios/{b['id']}").json()
        falta = ficha["envios_escritos"][0]["faltantes"][0]
        assert falta["cerrado"] is False
        assert "resuélvala allá" in falta["motivo"]
        # Volver a escribirlo aquí ya no entra («ya fue cargado en este
        # oficio»): el aviso manda a quitar el envío con la ✕ (29-10-2026).
        assert "quitar el envío de este oficio" in falta["motivo"]
        assert "vuelva a escribir el envío aquí" not in falta["motivo"]
        assert ficha["semaforo"]["estado"] != "COMPLETADO"


# ------------------------------------------------------------------
# ADRES devuelve el PAQUETE completo (regla de Cartera, 25-08-2026)
# ------------------------------------------------------------------

NIT_ADRES = "901037916"
ENT_ADRES = "ADMINISTRADORA DE LOS RECURSOS DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD"


def _rad_adres(envio, factura, valor=250700):
    return _rad_fila(envio, factura, valor, nit=NIT_ADRES, entidad=ENT_ADRES)


class TestPaqueteAdresDevuelto:
    """ADRES no devuelve facturas sueltas: devuelve el paquete completo, así
    tenga facturas que pre-auditoría ya había dado por buenas. Esas tienen que
    poder volver a entrar. Para las demás entidades, una radicada NO se mueve."""

    def _radicada(self, client, filas, radicado="FHUS-AS-I01300-26"):
        _subir_radicacion(client, filas)
        _subir_dgreport(client, [f[1] for f in filas])
        o = _crear_oficio(client, radicado=radicado, fecha="2026-07-20T08:30")
        _escribir(client, o["id"], ENV)
        for f in filas:
            _radicar(client, _factura_id(client, f[1]))
        return o

    def test_la_radicada_de_adres_vuelve_a_entrar(self, client):
        a = self._radicada(client, [_rad_adres(ENV, F1)])
        b = _crear_oficio(client, radicado="FHUS-AS-I01301-26", fecha="2026-07-24T08:30")
        r = _escribir(client, b["id"], ENV)
        assert r.status_code == 200, r.text
        assert r.json()["reingresos_adres"] == 1
        assert r.json()["omitidas"] == 0

        ficha = client.get(f"/preauditoria/oficios/{b['id']}").json()
        assert [f["factura"] for f in ficha["facturas"]] == [F1]
        suya = ficha["facturas"][0]
        assert suya["resultado"] == "PENDIENTE"
        assert suya["estado"] == "EN_SUBSANACION"
        assert suya["ronda"] == 2
        # …y salió del oficio viejo.
        assert client.get(f"/preauditoria/oficios/{a['id']}").json()["total_facturas"] == 0

    def test_no_le_gasta_el_cupo_de_las_tres_devoluciones(self, client):
        """Ese contador es de las devoluciones que hace pre-auditoría a
        facturación. Que ADRES nos devuelva el paquete no es una devolución
        nuestra: si contara, tres paquetes devueltos bloquearían la factura."""
        self._radicada(client, [_rad_adres(ENV, F1)])
        b = _crear_oficio(client, radicado="FHUS-AS-I01301-26", fecha="2026-07-24T08:30")
        _escribir(client, b["id"], ENV)
        d = client.get(f"/preauditoria/facturas/{F1}/historial").json()["actual"]
        assert d["num_devoluciones"] == 0

    def test_la_de_otra_entidad_sigue_sin_poder_moverse(self, client):
        """La regla vieja se conserva para todas las demás: es la que evita
        que una factura ya radicada se cobre dos veces."""
        a = self._radicada(client, [_rad_fila(ENV, F1, 250700)])  # AXA COLPATRIA
        b = _crear_oficio(client, radicado="FHUS-AS-I01301-26", fecha="2026-07-24T08:30")
        r = _escribir(client, b["id"], ENV).json()
        assert r["reingresos_adres"] == 0
        assert r["omitidas"] == 1
        assert any("ya estaba radicada" in a for a in r["advertencias"])
        assert client.get(f"/preauditoria/oficios/{b['id']}").json()["total_facturas"] == 0
        assert client.get(f"/preauditoria/oficios/{a['id']}").json()["total_facturas"] == 1

    def test_ver_antes_lo_anuncia_antes_de_cargar(self, client):
        self._radicada(client, [_rad_adres(ENV, F1)])
        b = _crear_oficio(client, radicado="FHUS-AS-I01301-26", fecha="2026-07-24T08:30")
        p = client.get(f"/preauditoria/oficios/{b['id']}/envios/{ENV}/preview").json()
        assert p["reingresos_adres"] == 1
        assert p["ya_radicadas"] == 0  # ya no se cuenta como "no va a entrar"
        assert [f["clasificacion"] for f in p["facturas"]] == ["REINGRESO_ADRES"]

    def test_el_historial_deja_dicho_que_fue_por_adres(self, client):
        self._radicada(client, [_rad_adres(ENV, F1)])
        b = _crear_oficio(client, radicado="FHUS-AS-I01301-26", fecha="2026-07-24T08:30")
        _escribir(client, b["id"], ENV)
        eventos = client.get(f"/preauditoria/facturas/{F1}/historial").json()["eventos"]
        ultimo = eventos[-1]
        assert ultimo["tipo"] == "REINGRESO"  # el tipo NO cambia: el registro de envíos lo cuenta
        assert "ADRES devolvió el paquete completo" in (ultimo["motivo"] or "")
        assert "FHUS-AS-I01300-26" in (ultimo["motivo"] or "")

    def test_al_quitar_el_envio_la_factura_vuelve_a_RADICADA(self, client, db_session):
        """Y no a «devuelta»: nadie la devolvió nunca."""
        _actuar_como_admin(db_session)
        a = self._radicada(client, [_rad_adres(ENV, F1)])
        b = _crear_oficio(client, radicado="FHUS-AS-I01301-26", fecha="2026-07-24T08:30")
        _escribir(client, b["id"], ENV)
        r = client.delete(f"/preauditoria/oficios/{b['id']}/envios/{ENV}")
        assert r.status_code == 200, r.text
        d = client.get(f"/preauditoria/facturas/{F1}/historial").json()["actual"]
        assert d["resultado"] == "RADICAR"
        assert d["estado"] == "RADICADA"
        assert d["oficio_fhus"] == a["numero_radicado"]
        assert d["motivo_devolucion"] in (None, "")

    def test_al_quitar_la_factura_con_la_papelera_pasa_lo_mismo(self, client, db_session):
        _actuar_como_admin(db_session)
        self._radicada(client, [_rad_adres(ENV, F1)])
        b = _crear_oficio(client, radicado="FHUS-AS-I01301-26", fecha="2026-07-24T08:30")
        _escribir(client, b["id"], ENV)
        fid = _factura_id(client, F1)
        r = client.delete(f"/preauditoria/oficios/{b['id']}/facturas/{fid}")
        assert r.status_code == 200, r.text
        d = client.get(f"/preauditoria/facturas/{F1}/historial").json()["actual"]
        assert d["resultado"] == "RADICAR"
        assert d["estado"] == "RADICADA"

    def test_envio_con_facturas_de_adres_y_de_otra_entidad(self, client):
        """Caso borde real: en un mismo envío entra una de ADRES y una de otra
        entidad. Solo la de ADRES vuelve."""
        a = self._radicada(client, [_rad_adres(ENV, F1), _rad_fila(ENV, F2, 120000)])
        b = _crear_oficio(client, radicado="FHUS-AS-I01301-26", fecha="2026-07-24T08:30")
        r = _escribir(client, b["id"], ENV).json()
        assert r["reingresos_adres"] == 1
        assert r["omitidas"] == 1
        facturas_b = client.get(f"/preauditoria/oficios/{b['id']}").json()["facturas"]
        assert [f["factura"] for f in facturas_b] == [F1]
        facturas_a = client.get(f"/preauditoria/oficios/{a['id']}").json()["facturas"]
        assert [f["factura"] for f in facturas_a] == [F2]

    def test_una_devuelta_de_adres_sigue_reingresando_como_subsanacion(self, client):
        """No se rompió el camino normal: una ADRES devuelta reingresa como
        subsanación y SÍ cuenta su devolución."""
        _subir_radicacion(client, [_rad_adres(ENV, F1)])
        _subir_dgreport(client, [F1])
        a = _crear_oficio(client, radicado="FHUS-AS-I01300-26", fecha="2026-07-20T08:30")
        _escribir(client, a["id"], ENV)
        _devolver(client, _factura_id(client, F1), motivo="Falta FURIPS")
        b = _crear_oficio(client, radicado="FHUS-AS-I01301-26", fecha="2026-07-24T08:30")
        r = _escribir(client, b["id"], ENV).json()
        assert r["reingresos"] == 1
        assert r["reingresos_adres"] == 0
        d = client.get(f"/preauditoria/facturas/{F1}/historial").json()["actual"]
        assert d["num_devoluciones"] == 1


class TestObservacionLarga:
    """25-08-2026: al pegar el mensaje de error de ADRES SIA (larguísimo) en la
    observación, el servidor lo rechazaba y la pantalla mostraba
    «[object Object]». Ni se guardaba, ni se entendía por qué."""

    def _pendiente(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        o = _crear_oficio(client, radicado="FHUS-AS-I01400-26")
        _escribir(client, o["id"], ENV)
        return _factura_id(client, F1)

    def test_cabe_el_mensaje_de_error_de_adres(self, client):
        fid = self._pendiente(client)
        texto = (
            "ERROR EN ADRES SIA *Verificando el cumplimiento de requisitos mínimos, no es "
            "posible realizar la radicación debido a que el documento Formulario Único de "
            "Reclamaciones - FUR no fue anexado o el nombre del archivo no cumple con la "
            "nomenclatura establecida. " * 12
        )
        assert 2000 < len(texto) <= 4000
        r = client.patch(
            f"/preauditoria/facturas/{fid}/auditar",
            json={"resultado": "DEVUELTA", "motivo_devolucion": texto, "observaciones": texto},
        )
        assert r.status_code == 200, r.text
        assert (
            client.get(f"/preauditoria/facturas/{F1}/historial")
            .json()["actual"]["motivo_devolucion"]
            .startswith("ERROR EN ADRES SIA")
        )

    def test_pero_el_tope_sigue_existiendo(self, client):
        fid = self._pendiente(client)
        r = client.patch(
            f"/preauditoria/facturas/{fid}/auditar",
            json={"resultado": "DEVUELTA", "motivo_devolucion": "x" * 4100},
        )
        assert r.status_code == 422


class TestElNumeroDeFacturaSeCruzaAunqueVengaCorto:
    """26-08-2026: tres facturas salían con «Correo F.E.: NO» teniéndola. El
    Formato F.E. traía el número corto («544942») y la Radicación el largo
    («HUS0000544942»): el cruce fallaba en silencio y, sin correo, el sistema
    no deja radicar — el auditor tenía que devolver una factura buena."""

    def test_el_formato_fe_con_el_numero_corto_igual_cruza(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, "HUS0000544942", 250700)])
        # El DGH exportó el número sin el HUS ni los ceros.
        r = client.post(
            "/preauditoria/fuentes/dgreport",
            files={
                "archivo": (
                    "dgreport.xlsx",
                    _excel(DG_HEADERS, [["2026-08-26 09:00", "544942", "CUFE1"]]),
                    "application/xlsx",
                )
            },
        )
        assert r.status_code == 200, r.text
        o = _crear_oficio(client, radicado="FHUS-AS-I01500-26")
        _escribir(client, o["id"], ENV)
        ficha = client.get(f"/preauditoria/oficios/{o['id']}").json()
        assert ficha["facturas"][0]["correo_fe"] == "SI", (
            "la factura sigue saliendo sin facturación electrónica: no se puede radicar"
        )

    def test_y_por_eso_ya_se_puede_radicar(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, "HUS0000542599", 120000)])
        client.post(
            "/preauditoria/fuentes/dgreport",
            files={
                "archivo": (
                    "dgreport.xlsx",
                    _excel(DG_HEADERS, [["2026-08-26 09:00", "HUS542599", "CUFE2"]]),
                    "application/xlsx",
                )
            },
        )
        o = _crear_oficio(client, radicado="FHUS-AS-I01501-26")
        _escribir(client, o["id"], ENV)
        fid = _factura_id(client, "HUS0000542599")
        assert _radicar(client, fid).status_code == 200

    def test_la_radicacion_con_numero_corto_tambien_se_guarda_larga(self, client):
        """Así las dos fuentes hablan el mismo idioma."""
        _subir_radicacion(client, [_rad_fila(ENV, "544936", 99900)])
        d = client.get("/preauditoria/fuentes/radicacion").json()
        assert any(f["factura"] == "HUS0000544936" for f in d["items"])


# ------------------------------------------------------------------
# El Excel del botón «Exportar» tiene que ser un informe, no un volcado
# ------------------------------------------------------------------


class TestExcelDelConsolidado:
    """26-08-2026, pedido de Yesid: «que el botón de exportar Excel me genere
    el Excel bien detallado, bien definido, algo pulido»."""

    def _con_datos(self, client, db_session):
        _subir_radicacion(
            client,
            [
                _rad_fila(ENV, F1, 250700),
                _rad_fila(ENV, F2, 120000, entidad="ADMINISTRADORA DE LOS RECURSOS "),
            ],
        )
        _subir_dgreport(client, [F1, F2])
        o = _crear_oficio(client, radicado="FHUS-AS-I01600-26")
        _escribir(client, o["id"], ENV)
        _radicar(client, _factura_id(client, F1))
        _devolver(
            client,
            _factura_id(client, F2),
            motivo="No se encuentra soporte .pdf de Furips ni SIRAS",
        )
        return o

    def _libro(self, client):
        from openpyxl import load_workbook

        r = client.get("/preauditoria/consolidado/export.xlsx")
        assert r.status_code == 200, r.text
        assert "CONSOLIDADO_PRE_AUDITORIA" in r.headers["content-disposition"]
        return load_workbook(BytesIO(r.content))

    def test_trae_las_hojas_del_informe(self, client, db_session):
        self._con_datos(client, db_session)
        wb = self._libro(client)
        for hoja in (
            "CÓMO LEER",
            "RESUMEN",
            "POR QUÉ SE DEVUELVEN",
            "DEVUELTAS AL DETALLE",
            "POR GESTOR",
            "POR ENTIDAD",
            "FACTURAS",
        ):
            assert hoja in wb.sheetnames, f"falta la hoja {hoja}"

    def test_cada_factura_lleva_lo_que_escribio_el_gestor(self, client, db_session):
        self._con_datos(client, db_session)
        fa = self._libro(client)["FACTURAS"]
        filas = [[c.value for c in r] for r in fa.iter_rows(min_row=5)]
        devuelta = [f for f in filas if f[consolidado.columna("Factura") - 1] == F2][0]
        assert devuelta[consolidado.columna("Resultado") - 1] == "DEVUELTA"
        observacion = devuelta[consolidado.columna(consolidado.OBSERVACION) - 1]
        assert "Furips" in (observacion or ""), "no salió la observación del gestor"

    def test_agrupa_las_devoluciones_por_causa(self, client, db_session):
        """La pregunta que de verdad importa: por qué se están devolviendo."""
        self._con_datos(client, db_session)
        pq = self._libro(client)["POR QUÉ SE DEVUELVEN"]
        causas = [pq.cell(f, 1).value for f in range(5, 12) if pq.cell(f, 1).value]
        assert "Falta FURIPS o SIRAS" in causas
        # …y con la recomendación al lado, no solo el conteo.
        fila = causas.index("Falta FURIPS o SIRAS") + 5
        assert "FURIPS" in (pq.cell(fila, 6).value or "")

    def test_los_totales_son_formulas_vivas(self, client, db_session):
        """Si el auditor corrige una fila, el resumen se recalcula solo."""
        self._con_datos(client, db_session)
        rs = self._libro(client)["RESUMEN"]
        formulas = [rs.cell(f, 3).value for f in range(5, 11)]
        assert all(str(v).startswith("=") for v in formulas if v), formulas
        assert any("DEVUELTA" in str(v) for v in formulas)

    def test_trae_los_graficos(self, client, db_session):
        self._con_datos(client, db_session)
        wb = self._libro(client)
        assert wb["RESUMEN"]._charts, "el resumen no trae gráfico"
        assert wb["POR QUÉ SE DEVUELVEN"]._charts, "las causas no traen gráfico"
        assert wb["POR GESTOR"]._charts, "los gestores no traen gráfico"

    def test_el_detalle_de_devueltas_sirve_para_facturacion(self, client, db_session):
        self._con_datos(client, db_session)
        dd = self._libro(client)["DEVUELTAS AL DETALLE"]
        fila = [dd.cell(5, c).value for c in range(1, 10)]
        assert fila[3] == F2
        assert "Furips" in (fila[6] or "")

    def test_con_el_consolidado_vacio_no_se_cae(self, client):
        """Un módulo recién estrenado también tiene que poder exportar."""
        wb = self._libro(client)
        assert "FACTURAS" in wb.sheetnames
        assert wb["RESUMEN"]["C5"].value.startswith("=")


class TestLaCausaDeLaDevolucion:
    """La clasificación sale del texto del gestor: si no se entiende, se dice."""

    def test_reconoce_las_causas_del_equipo(self):
        from app.services.preauditoria_excel import causa_de

        assert causa_de("No se encuentra soporte .pdf de Furips ni SIRAS") == "Falta FURIPS o SIRAS"
        assert (
            causa_de("FACTURA NO CUENTA CON EL COMPROBANTE DE RECIBIDO DEL USUARIO")
            == "Falta el comprobante de recibido del usuario"
        )
        assert (
            causa_de("No se evidencia correo enviado desde el correo de facturación electrónica.")
            == "Sin soporte de envío de la factura electrónica"
        )

    def test_lo_que_no_se_entiende_no_se_inventa(self):
        from app.services.preauditoria_excel import OTROS, SIN_TEXTO, causa_de

        assert causa_de("") == SIN_TEXTO
        assert causa_de("   ") == SIN_TEXTO
        assert causa_de("revisar con el jefe") == OTROS


class TestElPdfDelOficioDiceQuePasoCuandoFalla:
    """16-09-2026. Reportado por Yesid con una pantalla de la Pre-auditoría.

    Al pedir el PDF de un oficio de devolución salía un aviso que decía
    **«No se pudo descargar»** y se acababa ahí: ni qué oficio, ni por qué, ni
    qué hacer. Con eso el auditor no puede ni pedir ayuda, porque no tiene qué
    contar. El servidor contestaba con un error pelado —sin texto—, y la
    pantalla no tenía nada que mostrar.
    """

    def _setup(self, client, envio=ENV, factura=F1, valor=250700):
        _subir_radicacion(client, [_rad_fila(envio, factura, valor)])
        _subir_dgreport(client, [factura])
        o = _crear_oficio(client, f"FHUS-{envio}", "2026-07-20T08:00")
        _escribir(client, o["id"], envio)
        return o, _factura_id(client, factura)

    def _oficio_devuelto(self, client):
        o, fid = self._setup(client)
        assert _devolver(client, fid, motivo="Falta FURIPS").status_code == 200
        return client.post(f"/preauditoria/oficios/{o['id']}/oficio-devolucion").json()

    def test_el_caso_normal_sigue_dando_el_pdf(self, client):
        dev = self._oficio_devuelto(client)
        r = client.get(dev["pdf_url"])
        assert r.status_code == 200
        assert r.content.startswith(b"%PDF")

    def test_si_falla_el_servidor_dice_cual_oficio_y_por_que(self, client, monkeypatch):
        dev = self._oficio_devuelto(client)

        def revienta(**_kw):
            raise RuntimeError("se acabó el espacio en disco")

        monkeypatch.setattr("app.api.routers.preauditoria.generar_pdf_oficio_devolucion", revienta)
        r = client.get(dev["pdf_url"])
        assert r.status_code == 500
        detalle = r.json()["detail"]
        # El consecutivo, para saber CUÁL oficio es…
        assert dev["consecutivo"] in detalle
        # …el motivo técnico, para que sirva de algo mandarlo al chat…
        assert "se acabó el espacio en disco" in detalle
        # …y qué hacer con eso.
        assert "chat" in detalle.lower()

    def test_un_oficio_que_no_existe_lo_dice_claro(self, client):
        r = client.get("/preauditoria/oficios-devolucion/999999/pdf")
        assert r.status_code == 404
        assert "no encontrado" in r.json()["detail"].lower()


# ------------------------------------------------------------------
# Las columnas nuevas del Excel y la validación del envío ANTES de entrar
# ------------------------------------------------------------------


class TestPlazoYMesesEnElConsolidado:
    """22-09-2026, pedido de Yesid: que el Excel diga si a la factura ya se le
    vencieron los 22 días hábiles para radicar (desde la fecha de la factura),
    cuántos meses lleva desde el egreso del RIPS (solo meses), y si el número
    del envío ya venía asociado a otro oficio — y que todo eso también se
    valide en la vista previa, ANTES de ingresar el envío."""

    # Las columnas de la hoja FACTURAS, por su título (P-270, 09-12-2026: desde que
    # la hoja va en bloques, nadie cuenta columnas). Índices desde 0, como en la fila.
    COL_DIAS = consolidado.columna("Días hábiles desde la factura") - 1
    COL_VENCIDA = consolidado.columna(consolidado.PLAZO_RAD) - 1
    COL_MESES = consolidado.columna("Meses desde el egreso (RIPS)") - 1
    COL_OTRO_OFICIO = consolidado.columna("El envío ya venía en otro oficio") - 1
    # 23-09-2026: el plazo de 12 días hábiles de Facturación.
    COL_FACT_DIAS = consolidado.columna("Días hábiles que tardó Facturación en enviarla") - 1
    COL_FACT_TEXTO = consolidado.columna(consolidado.PLAZO_FAC) - 1

    def _filas_facturas(self, client):
        from openpyxl import load_workbook

        r = client.get("/preauditoria/consolidado/export.xlsx")
        assert r.status_code == 200, r.text
        fa = load_workbook(BytesIO(r.content))["FACTURAS"]
        col = consolidado.columna("Factura") - 1
        return fa, {f[col].value: f for f in fa.iter_rows(min_row=5) if f[col].value}

    def test_la_devuelta_con_fecha_vieja_sale_vencida_y_en_rojo(self, client, db_session):
        # CxC.Fecha de la fuente de prueba: 20-05-2026 → hoy ya pasó de sobra.
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        _devolver(client, _factura_id(client, F1))
        fa, filas = self._filas_facturas(client)
        fila = filas[F1]
        assert fila[self.COL_VENCIDA].value == "VENCIDA"
        assert "F8CECC" in str(fila[self.COL_VENCIDA].fill.fgColor.rgb)  # rojo
        assert isinstance(fila[self.COL_DIAS].value, int)
        assert fila[self.COL_DIAS].value > 22

    def test_la_radicada_no_asusta_con_vencida(self, client, db_session):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        _radicar(client, _factura_id(client, F1))
        _, filas = self._filas_facturas(client)
        assert filas[F1][self.COL_VENCIDA].value == "YA RADICADA"

    def test_la_radicada_tras_subsanar_tampoco(self, client, db_session):
        """SUBSANADA también está radicada: el Excel le ponía VENCIDA
        (revisión del 29-10-2026)."""
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        a = _crear_oficio(client, "FHUS-XL-A", "2026-10-01T08:00")
        _escribir(client, a["id"], ENV)
        _devolver(client, _factura_id(client, F1))
        b = _crear_oficio(client, "FHUS-XL-B", "2026-10-02T08:00")
        _escribir(client, b["id"], ENV)
        _radicar(client, _factura_id(client, F1))
        _, filas = self._filas_facturas(client)
        assert filas[F1][self.COL_VENCIDA].value == "YA RADICADA"

    def test_sin_ruta_del_servidor_los_meses_lo_dicen(self, client, db_session):
        # En el entorno de prueba no hay config/facturacion_electronica_root.txt:
        # la celda debe DECIRLO, no fingir que la factura no tiene RIPS.
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        _, filas = self._filas_facturas(client)
        assert filas[F1][self.COL_MESES].value == "ruta del servidor sin configurar"

    def test_dice_en_que_otro_oficio_venia_el_envio(self, client, db_session):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 100)])
        _subir_dgreport(client, [F1, F2])
        o1 = _crear_oficio(client, radicado="FHUS-AS-I01700-26")
        _escribir(client, o1["id"], ENV)
        _devolver(client, _factura_id(client, F2))
        o2 = _crear_oficio(client, radicado="FHUS-AS-I01701-26", fecha="2026-07-25T08:30")
        _escribir(client, o2["id"], ENV)  # la recarga reingresa la devuelta
        _, filas = self._filas_facturas(client)
        # F2 quedó en el oficio 2: su envío ya venía en el 1 (y al revés).
        assert "FHUS-AS-I01700-26" in (filas[F2][self.COL_OTRO_OFICIO].value or "")
        assert "FHUS-AS-I01701-26" in (filas[F1][self.COL_OTRO_OFICIO].value or "")

    def test_un_envio_de_un_solo_oficio_no_marca_nada(self, client, db_session):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        _, filas = self._filas_facturas(client)
        assert not (filas[F1][self.COL_OTRO_OFICIO].value or "")

    def test_facturacion_tardia_sale_en_rojo(self, client, db_session):
        # CxC.Fecha 20-05-2026, oficio creado el 20-07-2026 (fecha por
        # defecto de _crear_oficio): más de 12 días hábiles de sobra.
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        _, filas = self._filas_facturas(client)
        fila = filas[F1]
        assert "TARDÍA" in fila[self.COL_FACT_TEXTO].value
        assert "F8CECC" in str(fila[self.COL_FACT_TEXTO].fill.fgColor.rgb)  # rojo
        assert isinstance(fila[self.COL_FACT_DIAS].value, int)
        assert fila[self.COL_FACT_DIAS].value > 12

    def test_facturacion_a_tiempo_no_sale_en_rojo(self, client, db_session):
        # Un oficio recibido pocos días después de la factura: a tiempo.
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client, fecha="2026-05-25T08:00")
        _escribir(client, o["id"], ENV)
        _, filas = self._filas_facturas(client)
        fila = filas[F1]
        assert "A TIEMPO" in fila[self.COL_FACT_TEXTO].value
        assert fila[self.COL_FACT_TEXTO].fill.fgColor.rgb in (None, "00000000")

    def test_el_encabezado_trae_las_columnas_nuevas(self, client, db_session):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        fa, _ = self._filas_facturas(client)
        # P-270 (09-12-2026): los plazos van juntos en su bloque, cada uno con su
        # estado y sus días, y el del envío en otro oficio, en «De dónde viene».
        desde = consolidado.columna(consolidado.PLAZO_RAD)
        encabezados = [fa.cell(4, c).value for c in range(desde, desde + 5)]
        assert encabezados == [
            "Radicación: estado del plazo (22 háb.)",
            "Días hábiles desde la factura",
            "Facturación: estado del envío (12 háb.)",
            "Días hábiles que tardó Facturación en enviarla",
            "Meses desde el egreso (RIPS)",
        ]
        assert fa.cell(3, desde).value == "LOS PLAZOS"
        assert fa.cell(4, self.COL_OTRO_OFICIO + 1).value == "El envío ya venía en otro oficio"
        # …y el filtro del encabezado cubre las 29 columnas, de la A a la AC.
        assert fa.auto_filter.ref.startswith("A4:AC")


class TestLaVistaPreviaValidaElEnvio:
    """La respuesta a «¿cómo haríamos para validar estos envíos antes de
    ingresarlos?»: el botón «Ver antes» ya trae el veredicto del plazo, los
    meses del egreso y en qué otro oficio venía el envío."""

    def test_avisa_las_facturas_con_el_plazo_vencido(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 100)])
        o = _crear_oficio(client)
        p = client.get(f"/preauditoria/oficios/{o['id']}/envios/{ENV}/preview").json()
        assert p["vencidas_plazo"] == 2
        assert "22 días hábiles" in p["alerta_plazo"]
        assert F1 in p["alerta_plazo"]
        por_factura = {f["factura"]: f for f in p["facturas"]}
        assert por_factura[F1]["plazo"]["texto"] == "VENCIDA"
        assert por_factura[F1]["plazo"]["vencida"] is True

    def test_la_ya_radicada_no_infla_la_alerta(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        _radicar(client, _factura_id(client, F1))
        o2 = _crear_oficio(client, radicado="FHUS-AS-I01702-26", fecha="2026-07-25T08:30")
        p = client.get(f"/preauditoria/oficios/{o2['id']}/envios/{ENV}/preview").json()
        assert p["vencidas_plazo"] == 0
        assert p["alerta_plazo"] == ""
        assert p["facturas"][0]["plazo"]["texto"] == "ya radicada"

    def test_trae_los_meses_o_la_nota_de_por_que_no(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        p = client.get(f"/preauditoria/oficios/{o['id']}/envios/{ENV}/preview").json()
        f = p["facturas"][0]
        assert f["meses_egreso"] is None
        assert f["meses_egreso_nota"] == "ruta del servidor sin configurar"


class TestElExportNoSeMuerePorLaMemoria:
    """22-09-2026, pantalla real de Yesid: el primer export tras el deploy
    contestó «error 500». La causa: el arranque del motor tolera una base
    bloqueada y arrancó sin crear la tabla nueva de egresos — y el export
    se moría por una columna que es un agregado. Nunca más."""

    def _con_una_factura(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)

    def test_sin_la_tabla_de_egresos_el_excel_sale_igual(self, client, db_session):
        from sqlalchemy import text

        from openpyxl import load_workbook

        self._con_una_factura(client)
        db_session.execute(text("DROP TABLE preaud_egresos_rips"))
        db_session.commit()
        r = client.get("/preauditoria/consolidado/export.xlsx")
        assert r.status_code == 200, r.text
        fa = load_workbook(BytesIO(r.content))["FACTURAS"]
        col = consolidado.columna("Factura") - 1
        fila = {f[col].value: f for f in fa.iter_rows(min_row=5) if f[col].value}[F1]
        # La tabla se creó sola y la celda explica lo que falta de verdad.
        meses = consolidado.columna("Meses desde el egreso (RIPS)") - 1
        assert fila[meses].value == "ruta del servidor sin configurar"
        assert db_session.execute(
            text("SELECT name FROM sqlite_master WHERE name='preaud_egresos_rips'")
        ).fetchone()

    def test_la_vista_previa_tampoco_se_muere(self, client, db_session):
        from sqlalchemy import text

        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        db_session.execute(text("DROP TABLE preaud_egresos_rips"))
        db_session.commit()
        p = client.get(f"/preauditoria/oficios/{o['id']}/envios/{ENV}/preview")
        assert p.status_code == 200, p.text
        assert p.json()["facturas"][0]["meses_egreso_nota"]

    def test_si_el_armado_revienta_el_error_dice_por_que(self, client, monkeypatch):
        # Mismo criterio del PDF del oficio (16-09): que el aviso nombre el
        # motivo técnico, para que mandar la pantalla al chat sirva de algo.
        self._con_una_factura(client)

        def revienta(*a, **k):
            raise RuntimeError("se acabó el espacio en disco")

        monkeypatch.setattr("app.services.preauditoria_excel.construir_consolidado_excel", revienta)
        r = client.get("/preauditoria/consolidado/export.xlsx")
        assert r.status_code == 500
        detalle = r.json()["detail"]
        assert "Excel del consolidado" in detalle
        assert "se acabó el espacio en disco" in detalle
        assert "chat" in detalle.lower()


class TestPendientesDeFacturacion:
    """23-09-2026, reunión con Facturación: 12 días hábiles desde que se
    genera la factura para entregarla a Pre-auditoría. Esta es la alerta
    para vigilarlo ANTES de que lleguen — facturas que están en la fuente
    de Radicación pero que todavía no entraron a ningún oficio."""

    def test_una_factura_sin_oficio_sale_vencida(self, client):
        # _rad_fila trae una fecha de factura vieja (20-05-2026): con la
        # fecha real de hoy, ya pasaron de sobra los 12 días hábiles.
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        r = client.get("/preauditoria/fuentes/pendientes-facturacion")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["total"] == 1
        assert d["items"][0]["factura"] == F1
        assert d["items"][0]["vencida"] is True
        assert d["items"][0]["texto"] == "VENCIDA"
        assert d["vencidas"] == 1
        assert d["valor_vencido"] == 250700

    def test_una_vez_escrita_en_un_oficio_desaparece_del_listado(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        r = client.get("/preauditoria/fuentes/pendientes-facturacion")
        assert r.json() == {
            "items": [],
            "total": 0,
            "page": 1,
            "per_page": 50,
            "vencidas": 0,
            "valor_vencido": 0,
        }

    def test_una_factura_reciente_esta_vigente(self, client):
        from datetime import timedelta

        reciente = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d 00:00:00")
        fila = ["999999", "HUS0000900001", "2026-06-01 00:00:00", reciente, 400000, "900", "EPS X"]
        _subir_radicacion(client, [fila + ["Radicado_Entidad"]])
        r = client.get("/preauditoria/fuentes/pendientes-facturacion")
        d = r.json()
        assert d["total"] == 1
        assert d["items"][0]["vencida"] is False
        assert "VIGENTE" in d["items"][0]["texto"]
        assert d["vencidas"] == 0

    def test_sin_facturas_pendientes_el_listado_sale_vacio(self, client):
        r = client.get("/preauditoria/fuentes/pendientes-facturacion")
        assert r.json() == {
            "items": [],
            "total": 0,
            "page": 1,
            "per_page": 50,
            "vencidas": 0,
            "valor_vencido": 0,
        }

    def test_ordena_la_mas_atrasada_primero(self, client):
        from datetime import timedelta

        poco = (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d 00:00:00")
        mucho = (datetime.now() - timedelta(days=60)).strftime("%Y-%m-%d 00:00:00")
        _subir_radicacion(
            client,
            [
                ["1", "HUS0000900010", "2026-06-01 00:00:00", poco, 1000, "900", "EPS A"]
                + ["Radicado_Entidad"],
                ["2", "HUS0000900011", "2026-06-01 00:00:00", mucho, 2000, "900", "EPS A"]
                + ["Radicado_Entidad"],
            ],
        )
        d = client.get("/preauditoria/fuentes/pendientes-facturacion").json()
        assert [f["factura"] for f in d["items"]] == ["HUS0000900011", "HUS0000900010"]

    def test_caso_real_muchas_pendientes_no_vienen_todas_en_items(self, client):
        """23-09-2026, caso real: la fuente Radicación tiene ~190.000 filas
        y este listado corría sin paginar — el navegador se congelaba
        armando de un golpe una tabla de decenas de miles de filas ("La
        página no responde"), aunque el motor ya contestara rápido. Con 120
        facturas pendientes, `items` debe traer solo una página (50), aunque
        `total`/`vencidas` sigan contando las 120."""
        filas = [
            [
                str(i),
                f"HUS000090{i:04d}",
                "2026-06-01 00:00:00",
                "2026-05-20 00:00:00",
                1000,
                "900",
                "EPS A",
            ]
            + ["Radicado_Entidad"]
            for i in range(120)
        ]
        _subir_radicacion(client, filas)
        d = client.get("/preauditoria/fuentes/pendientes-facturacion").json()
        assert d["total"] == 120
        assert d["vencidas"] == 120
        assert len(d["items"]) == 50
        assert d["page"] == 1
        assert d["per_page"] == 50

    def test_la_pagina_2_trae_las_siguientes_50(self, client):
        filas = [
            [
                str(i),
                f"HUS000091{i:04d}",
                "2026-06-01 00:00:00",
                "2026-05-20 00:00:00",
                1000,
                "900",
                "EPS A",
            ]
            + ["Radicado_Entidad"]
            for i in range(120)
        ]
        _subir_radicacion(client, filas)
        d1 = client.get("/preauditoria/fuentes/pendientes-facturacion?page=1").json()
        d2 = client.get("/preauditoria/fuentes/pendientes-facturacion?page=2").json()
        assert len(d2["items"]) == 50
        assert d2["page"] == 2
        facturas_1 = {f["factura"] for f in d1["items"]}
        facturas_2 = {f["factura"] for f in d2["items"]}
        assert facturas_1.isdisjoint(facturas_2)

    def test_per_page_se_puede_pedir_mas_chico(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        d = client.get("/preauditoria/fuentes/pendientes-facturacion?per_page=5").json()
        assert d["per_page"] == 5
        assert len(d["items"]) == 1


# ------------------------------------------------------------------
# El ADRES no tiene tope de cargas por envío (29-10-2026)
# ------------------------------------------------------------------


class TestElAdresNoTieneTopeDeCargas:
    """Yesid tenía 60 envíos del ADRES, de una factura cada uno, cargados en los
    mismos tres oficios: «no me deja cargarlas mas de 3 veces y necesito
    cargalas nuevamente». Ninguna factura había llegado al tope de 3
    devoluciones: era el paquete completo que el ADRES devuelve (AD-15).
    Escogió «ADRES sin tope de cargas». Las demás entidades siguen con 3
    (`test_tope_de_3_oficios_por_envio`)."""

    def _adres(self, client, *facturas):
        _subir_radicacion(
            client,
            [_rad_fila(ENV, f, 250700, nit=svc.NIT_ADRES, entidad=ENTIDAD_ADRES) for f in facturas],
        )
        _subir_dgreport(client, list(facturas))

    def _cargar_y_radicar(self, client, radicado, fecha):
        o = _crear_oficio(client, radicado, fecha)
        r = _escribir(client, o["id"], ENV).json()
        assert r["ya_cargado"] is False, r
        assert _radicar(client, _factura_id(client, F1)).status_code == 200
        return o

    def test_el_paquete_devuelto_entra_una_cuarta_y_una_quinta_vez(self, client):
        self._adres(client, F1)
        self._cargar_y_radicar(client, "FHUS-ADR-1", "2026-10-01T08:00")
        self._cargar_y_radicar(client, "FHUS-ADR-2", "2026-10-08T08:00")
        self._cargar_y_radicar(client, "FHUS-ADR-3", "2026-10-15T08:00")
        o4 = _crear_oficio(client, "FHUS-ADR-4", "2026-10-22T08:00")
        p = client.get(f"/preauditoria/oficios/{o4['id']}/envios/{ENV}/preview").json()
        assert p["sin_tope_de_cargas"] is True and p["veces_cargado"] == 3
        r = _escribir(client, o4["id"], ENV).json()
        assert r["ya_cargado"] is False and r["reingresos_adres"] == 1
        h = client.get(f"/preauditoria/facturas/{F1}/historial").json()["actual"]
        assert h["oficio_fhus"] == "FHUS-ADR-4"
        assert _radicar(client, _factura_id(client, F1)).status_code == 200
        o5 = _crear_oficio(client, "FHUS-ADR-5", "2026-10-29T08:00")
        assert _escribir(client, o5["id"], ENV).json()["ya_cargado"] is False

    def test_el_tope_de_3_devoluciones_por_factura_sigue_igual(self, client):
        self._adres(client, F1)
        for n in (1, 2, 3):
            o = _crear_oficio(client, f"FHUS-DEV-{n}", f"2026-10-0{n}T08:00")
            assert _escribir(client, o["id"], ENV).json()["ya_cargado"] is False
            assert _devolver(client, _factura_id(client, F1)).status_code == 200
        o4 = _crear_oficio(client, "FHUS-DEV-4", "2026-10-04T08:00")
        r = _escribir(client, o4["id"], ENV).json()
        assert r["ya_cargado"] is False  # el envío sí entra
        assert any("3 devoluciones" in a for a in r["alertas_limite_devoluciones"])
        # pero la factura no se puede devolver una cuarta vez
        assert _devolver(client, _factura_id(client, F1)).status_code != 200

    def test_un_envio_mezclado_conserva_el_tope(self, client):
        _subir_radicacion(
            client,
            [
                _rad_fila(ENV, F1, 250700, nit=svc.NIT_ADRES, entidad=ENTIDAD_ADRES),
                _rad_fila(ENV, F2, 98000),  # otra entidad en el mismo envío
            ],
        )
        for n in (1, 2, 3):
            o = _crear_oficio(client, f"FHUS-MIX-{n}", f"2026-10-0{n}T08:00")
            assert _escribir(client, o["id"], ENV).json()["ya_cargado"] is False
            assert _devolver(client, _factura_id(client, F2)).status_code == 200
        o4 = _crear_oficio(client, "FHUS-MIX-4", "2026-10-04T08:00")
        p = client.get(f"/preauditoria/oficios/{o4['id']}/envios/{ENV}/preview").json()
        assert p["sin_tope_de_cargas"] is False
        # Y se dice por qué: trae una factura de otra entidad.
        assert p["facturas_de_otra_entidad"] == [F2]
        r = _escribir(client, o4["id"], ENV).json()
        assert r["ya_cargado"] is True and "máximo 3" in r["mensaje"]
        assert f"otra entidad: {F2}" in r["mensaje"]

    # --- Revisión del 29-10-2026 -------------------------------------------

    def test_una_fila_rezagada_de_otra_entidad_no_le_pone_tope(self, client, db_session):
        """Facturación sacó del envío una factura de otra entidad: su fila vieja
        se queda en la fuente (`facturas_de_fuente_rezagada`) y no se puede
        borrar desde el motor. Antes, con esa fila, el paquete del ADRES volvía
        al tope de 3 para siempre."""
        from datetime import timedelta

        from app.core.tz import ahora_utc

        _subir_radicacion(
            client,
            [
                _rad_fila(ENV, F1, 250700, nit=svc.NIT_ADRES, entidad=ENTIDAD_ADRES),
                _rad_fila(ENV, F2, 98000),
            ],
        )
        for fila in db_session.query(RadicacionCuentaRecord).all():
            fila.importado_en = fila.actualizado_en = ahora_utc() - timedelta(days=30)
        db_session.commit()
        # El Excel nuevo ya no trae F2: queda rezagada.
        self._adres(client, F1)
        for n in (1, 2, 3):
            self._cargar_y_radicar(client, f"FHUS-REZ-{n}", f"2026-10-0{n}T08:00")
        o4 = _crear_oficio(client, "FHUS-REZ-4", "2026-10-04T08:00")
        p = client.get(f"/preauditoria/oficios/{o4['id']}/envios/{ENV}/preview").json()
        assert p["facturas_rezagadas"] == [F2]
        assert p["sin_tope_de_cargas"] is True
        r = _escribir(client, o4["id"], ENV).json()
        assert r["ya_cargado"] is False and r["reingresos_adres"] == 1

    def test_quitar_la_cuarta_carga_la_deja_subsanada_como_estaba(self, client, db_session):
        """Una SUBSANADA del ADRES con 0 devoluciones (radicada en cada vuelta del
        paquete, AD-15). Al quitar una carga, el motor la devolvía como RADICADA
        (su regla era «SUBSANADA si tiene devoluciones»)."""
        _autoriza_coordinacion(db_session)
        self._adres(client, F1)
        for n in (1, 2, 3):
            self._cargar_y_radicar(client, f"FHUS-DES-{n}", f"2026-10-0{n}T08:00")
        antes = client.get(f"/preauditoria/facturas/{F1}/historial").json()["actual"]
        assert antes["estado"] == "SUBSANADA" and antes["ronda"] == 3
        o4 = _crear_oficio(client, "FHUS-DES-4", "2026-10-04T08:00")
        assert _escribir(client, o4["id"], ENV).json()["reingresos_adres"] == 1
        assert client.delete(f"/preauditoria/oficios/{o4['id']}/envios/{ENV}").status_code == 200
        despues = client.get(f"/preauditoria/facturas/{F1}/historial").json()["actual"]
        assert despues["ronda"] == 3 and despues["oficio_fhus"] == "FHUS-DES-3"
        assert despues["estado"] == "SUBSANADA"

    def test_dos_cargas_a_la_vez_en_dos_oficios_no_reingresan_dos_veces(
        self, tmp_path, monkeypatch
    ):
        """Dos personas cargan el mismo envío del ADRES en dos oficios en el
        mismo momento. Sin el tope, ya nada detenía a la segunda: la factura
        reingresaba dos veces con la misma ronda y el primer oficio quedaba con
        un reingreso fantasma que no dejaba eliminarlo. Se usa una base en
        archivo, con dos conexiones de verdad, como en el PC de cartera."""
        from app.api.deps import get_usuario_actual
        from app.database import registrar_pragmas_sqlite
        from app.main import app
        from app.models.db import OficioRecepcionRecord

        motor = create_engine(
            f"sqlite:///{tmp_path}/carrera.db",
            connect_args={"check_same_thread": False, "timeout": 5},
        )
        registrar_pragmas_sqlite(motor)
        Base.metadata.create_all(motor)
        Sesion = sessionmaker(bind=motor)

        def _usuario():
            return UsuarioRecord(
                id=1, nombre="CLAUDIA", email="c@hus.gov.co", rol="AUDITOR", activo=1
            )

        s = Sesion()
        s.add(_usuario())
        s.commit()
        s.close()

        def _db():
            s = Sesion()
            try:
                yield s
            finally:
                s.close()

        app.dependency_overrides[get_db] = _db
        app.dependency_overrides[get_usuario_actual] = _usuario
        try:
            c = TestClient(app)
            self._adres(c, F1)
            for n in (1, 2):
                self._cargar_y_radicar(c, f"FHUS-CAR-{n}", f"2026-10-0{n}T08:00")
            ox = _crear_oficio(c, "FHUS-CAR-X", "2026-10-04T08:00")
            oy = _crear_oficio(c, "FHUS-CAR-Y", "2026-10-05T08:00")

            original = svc.facturas_de_envio

            def _entra_otra(db, envio):
                # Y ya leyó las cargas del envío; en ese momento X carga y confirma.
                monkeypatch.setattr(svc, "facturas_de_envio", original)
                sx = Sesion()
                rx = svc.escribir_envio(sx, sx.get(OficioRecepcionRecord, ox["id"]), envio, "X")
                sx.close()
                assert rx["ya_cargado"] is False, rx
                return original(db, envio)

            monkeypatch.setattr(svc, "facturas_de_envio", _entra_otra)
            sy = Sesion()
            ry = svc.escribir_envio(sy, sy.get(OficioRecepcionRecord, oy["id"]), ENV, "Y")
            sy.close()

            assert ry["ya_cargado"] is True and "al mismo tiempo" in ry["mensaje"]
            eventos = c.get(f"/preauditoria/facturas/{F1}/historial").json()["eventos"]
            reingresos = [e for e in eventos if e["tipo"] == "REINGRESO"]
            assert [e["oficio_fhus"] for e in reingresos][-1] == "FHUS-CAR-X"
            assert "FHUS-CAR-Y" not in [e["oficio_fhus"] for e in eventos]
            assert c.get(f"/preauditoria/oficios/{oy['id']}").json()["total_facturas"] == 0
            # Y se puede volver a intentar en Y cuando X ya terminó.
            assert _radicar(c, _factura_id(c, F1)).status_code == 200
            assert _escribir(c, oy["id"], ENV).json()["ya_cargado"] is False
        finally:
            app.dependency_overrides.clear()


class TestLaSegundaRevisionDelAdres:
    """Defectos que encontró la segunda revisión del cambio «el ADRES sin tope de
    cargas» (29-10-2026). Venían de antes, pero el paquete del ADRES que vuelve
    una y otra vez cae justo en ellos."""

    def test_quitar_la_tercera_devolucion_le_devuelve_el_cupo(self, client, db_session):
        """Devuelta en A, B y C (queda BLOQUEADA). Si coordinación quita la
        factura de C antes de generar el oficio de devolución, el historial
        queda con 2 devoluciones y el contador decía 3: volvía BLOQUEADA y ya no
        se dejaba devolver nunca más."""
        _autoriza_coordinacion(db_session)
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        ofs = []
        for i, n in enumerate("ABC"):
            o = _crear_oficio(client, f"FHUS-BL-{n}", f"2026-10-0{i + 1}T08:00")
            ofs.append(o)
            assert _escribir(client, o["id"], ENV).json()["ya_cargado"] is False
            assert _devolver(client, _factura_id(client, F1)).status_code == 200
        fid = _factura_id(client, F1)
        r = client.delete(f"/preauditoria/oficios/{ofs[2]['id']}/facturas/{fid}")
        assert r.status_code == 200, r.text
        actual = client.get(f"/preauditoria/facturas/{F1}/historial").json()["actual"]
        assert actual["oficio_fhus"] == "FHUS-BL-B"
        assert actual["num_devoluciones"] == 2
        assert actual["estado"] == "NUEVAMENTE_DEVUELTA"
        # Y la tercera devolución se puede volver a hacer.
        assert (
            client.delete(f"/preauditoria/oficios/{ofs[2]['id']}/envios/{ENV}").status_code == 200
        )
        d = _crear_oficio(client, "FHUS-BL-D", "2026-10-04T08:00")
        assert _escribir(client, d["id"], ENV).json()["ya_cargado"] is False
        assert _devolver(client, _factura_id(client, F1)).status_code == 200

    def test_quitar_el_envio_tambien_devuelve_el_cupo(self, client, db_session):
        _autoriza_coordinacion(db_session)
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        a = _crear_oficio(client, "FHUS-QE-A", "2026-10-01T08:00")
        _escribir(client, a["id"], ENV)
        assert _devolver(client, _factura_id(client, F1)).status_code == 200
        b = _crear_oficio(client, "FHUS-QE-B", "2026-10-02T08:00")
        _escribir(client, b["id"], ENV)
        assert _devolver(client, _factura_id(client, F1)).status_code == 200
        assert client.delete(f"/preauditoria/oficios/{b['id']}/envios/{ENV}").status_code == 200
        actual = client.get(f"/preauditoria/facturas/{F1}/historial").json()["actual"]
        assert actual["oficio_fhus"] == "FHUS-QE-A" and actual["num_devoluciones"] == 1

    def test_la_subsanada_no_sale_como_sin_radicar_en_la_vista_previa(self, client):
        """Devuelta, reingresada y radicada (SUBSANADA): el plazo dejó de correr.
        La vista previa la contaba como «sin radicar» y le ponía VENCIDA."""
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        a = _crear_oficio(client, "FHUS-PL-A", "2026-10-01T08:00")
        _escribir(client, a["id"], ENV)
        assert _devolver(client, _factura_id(client, F1)).status_code == 200
        b = _crear_oficio(client, "FHUS-PL-B", "2026-10-02T08:00")
        _escribir(client, b["id"], ENV)
        assert _radicar(client, _factura_id(client, F1)).status_code == 200
        actual = client.get(f"/preauditoria/facturas/{F1}/historial").json()["actual"]
        assert actual["estado"] == "SUBSANADA"
        c = _crear_oficio(client, "FHUS-PL-C", "2026-10-03T08:00")
        p = client.get(f"/preauditoria/oficios/{c['id']}/envios/{ENV}/preview").json()
        assert p["facturas"][0]["plazo"]["texto"] == "ya radicada"
        assert p["alerta_plazo"] == ""

    def test_quitar_una_del_adres_dice_el_estado_en_que_queda(self, client, db_session):
        """Una del ADRES que venía radicada vuelve SUBSANADA, no «devuelta»."""
        _autoriza_coordinacion(db_session)
        _subir_radicacion(
            client, [_rad_fila(ENV, F1, 250700, nit=svc.NIT_ADRES, entidad=ENTIDAD_ADRES)]
        )
        _subir_dgreport(client, [F1])
        for n in (1, 2):
            o = _crear_oficio(client, f"FHUS-QA-{n}", f"2026-10-0{n}T08:00")
            assert _escribir(client, o["id"], ENV).json()["ya_cargado"] is False
            assert _radicar(client, _factura_id(client, F1)).status_code == 200
        o3 = _crear_oficio(client, "FHUS-QA-3", "2026-10-03T08:00")
        assert _escribir(client, o3["id"], ENV).json()["reingresos_adres"] == 1
        r = client.delete(f"/preauditoria/oficios/{o3['id']}/facturas/{_factura_id(client, F1)}")
        d = r.json()
        assert d["reingreso_revertido"] is True
        assert d["estado"] == "SUBSANADA"
        assert d["estado_en_palabras"] == "radicada tras subsanar"

    def test_el_aviso_del_envio_mezclado_no_nombra_las_rezagadas(self, client, db_session):
        """El aviso de «trae también facturas de otra entidad» mira las mismas
        filas que la regla del tope: una rezagada ya no cuenta."""
        from datetime import timedelta

        from app.core.tz import ahora_utc

        _subir_radicacion(
            client,
            [
                _rad_fila(ENV, F1, 250700, nit=svc.NIT_ADRES, entidad=ENTIDAD_ADRES),
                _rad_fila(ENV, F2, 98000),
                _rad_fila(ENV, F3, 12000),
            ],
        )
        for fila in db_session.query(RadicacionCuentaRecord).all():
            fila.importado_en = fila.actualizado_en = ahora_utc() - timedelta(days=30)
        db_session.commit()
        # El Excel nuevo ya no trae F3: queda rezagada. F2 sigue siendo de AXA.
        _subir_radicacion(
            client,
            [
                _rad_fila(ENV, F1, 250700, nit=svc.NIT_ADRES, entidad=ENTIDAD_ADRES),
                _rad_fila(ENV, F2, 98000),
            ],
        )
        o = _crear_oficio(client, "FHUS-RZ-1", "2026-10-01T08:00")
        p = client.get(f"/preauditoria/oficios/{o['id']}/envios/{ENV}/preview").json()
        assert p["facturas_rezagadas"] == [F3]
        assert p["sin_tope_de_cargas"] is False
        assert p["facturas_de_otra_entidad"] == [F2]
