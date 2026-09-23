"""La memoria de egresos del RIPS: lo leído no se vuelve a leer.

22-09-2026: el Excel del consolidado saca «meses desde el egreso», pero el
egreso vive en el RIPS del servidor y la conexión del motor corta las
respuestas largas. La regla del servicio: memoria primero, presupuesto de
tiempo para lo nuevo, y las fallas también se recuerdan (7 días) para no
gastar cada export tropezando con lo mismo.
"""

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.services.egreso_rips_service as svc
from app.models.db import Base, EgresoRipsRecord
from app.services.rips_fechas_atencion import FechasAtencion
from app.services.rips_localizador import RipsUbicado

HOY = date(2026, 9, 22)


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


def _no_debe_buscar(*a, **k):
    raise AssertionError("fue al servidor cuando la respuesta estaba en la memoria")


class TestSinRutaConfigurada:
    def test_lo_dice_y_no_finge_que_no_hay_rips(self, db_session, monkeypatch):
        monkeypatch.setattr(svc, "raiz_facturacion_electronica", lambda: "")
        monkeypatch.setattr(svc, "localizar", _no_debe_buscar)
        r = svc.egresos_de(db_session, [("HUS0000500001", date(2026, 5, 20))], hoy=HOY)
        assert r["HUS0000500001"]["meses"] is None
        assert r["HUS0000500001"]["nota"] == svc.NOTA_SIN_RUTA
        # Y NO se anota como falla: el día que configuren la ruta, se lee.
        assert db_session.query(EgresoRipsRecord).count() == 0


class TestLaMemoriaPrimero:
    def test_lo_aprendido_sale_sin_ir_al_servidor(self, db_session, monkeypatch):
        db_session.add(
            EgresoRipsRecord(
                factura="HUS0000500002",
                fecha_egreso=datetime(2025, 12, 15, 8, 0),
                egreso_deducido=False,
                leido_en=datetime.now(UTC),
            )
        )
        db_session.commit()
        monkeypatch.setattr(svc, "raiz_facturacion_electronica", lambda: r"\\Prime\fe")
        monkeypatch.setattr(svc, "localizar", _no_debe_buscar)
        r = svc.egresos_de(db_session, [("HUS0000500002", date(2026, 1, 2))], hoy=HOY)
        assert r["HUS0000500002"]["meses"] == 9  # 15-12-2025 → 22-09-2026
        assert r["HUS0000500002"]["nota"] == ""

    def test_la_falla_fresca_tampoco_se_reintenta(self, db_session, monkeypatch):
        db_session.add(
            EgresoRipsRecord(
                factura="HUS0000500003",
                problema="no hay RIPS en la carpeta",
                leido_en=datetime.now(UTC) - timedelta(days=2),
            )
        )
        db_session.commit()
        monkeypatch.setattr(svc, "raiz_facturacion_electronica", lambda: r"\\Prime\fe")
        monkeypatch.setattr(svc, "localizar", _no_debe_buscar)
        r = svc.egresos_de(db_session, [("HUS0000500003", date(2026, 5, 20))], hoy=HOY)
        assert r["HUS0000500003"]["meses"] is None
        assert "no hay RIPS" in r["HUS0000500003"]["nota"]

    def test_la_falla_vieja_si_se_reintenta(self, db_session, monkeypatch):
        # A los 7 días se vuelve a buscar: facturación pudo haber subido el RIPS.
        db_session.add(
            EgresoRipsRecord(
                factura="HUS0000500004",
                problema="no hay RIPS en la carpeta",
                leido_en=datetime.now(UTC) - timedelta(days=10),
            )
        )
        db_session.commit()
        monkeypatch.setattr(svc, "raiz_facturacion_electronica", lambda: r"\\Prime\fe")
        monkeypatch.setattr(
            svc, "localizar", lambda *a, **k: RipsUbicado(ruta=r"\\Prime\fe\x.json")
        )
        monkeypatch.setattr(
            svc,
            "fechas_de_archivo",
            lambda ruta: FechasAtencion(fecha_egreso=datetime(2026, 3, 22, 14, 0)),
        )
        r = svc.egresos_de(db_session, [("HUS0000500004", date(2026, 5, 20))], hoy=HOY)
        assert r["HUS0000500004"]["meses"] == 6
        reg = db_session.query(EgresoRipsRecord).filter_by(factura="HUS0000500004").one()
        assert reg.fecha_egreso is not None and reg.problema is None


class TestElPresupuestoDeTiempo:
    def test_sin_tiempo_queda_pendiente_y_no_va_al_servidor(self, db_session, monkeypatch):
        monkeypatch.setattr(svc, "raiz_facturacion_electronica", lambda: r"\\Prime\fe")
        monkeypatch.setattr(svc, "localizar", _no_debe_buscar)
        r = svc.egresos_de(
            db_session, [("HUS0000500005", date(2026, 5, 20))], presupuesto_segundos=-1, hoy=HOY
        )
        assert r["HUS0000500005"]["nota"] == svc.NOTA_PENDIENTE
        # Pendiente no es falla: no se anota, el próximo export lo intenta.
        assert db_session.query(EgresoRipsRecord).count() == 0


class TestLaLecturaDeVerdad:
    def test_lee_guarda_y_da_los_meses(self, db_session, monkeypatch):
        monkeypatch.setattr(svc, "raiz_facturacion_electronica", lambda: r"\\Prime\fe")
        monkeypatch.setattr(
            svc, "localizar", lambda *a, **k: RipsUbicado(ruta=r"\\Prime\fe\y.json")
        )
        monkeypatch.setattr(
            svc,
            "fechas_de_archivo",
            lambda ruta: FechasAtencion(
                fecha_egreso=datetime(2025, 9, 23, 6, 0), egreso_deducido=True, archivo="y.json"
            ),
        )
        r = svc.egresos_de(db_session, [("HUS0000500006", date(2025, 10, 1))], hoy=HOY)
        assert r["HUS0000500006"]["meses"] == 11  # 23-09-2025 → 22-09-2026: aún no cumple 12
        assert r["HUS0000500006"]["egreso_deducido"] is True
        assert db_session.query(EgresoRipsRecord).filter_by(factura="HUS0000500006").count() == 1

    def test_el_fracaso_se_anota_para_no_tropezar_cada_export(self, db_session, monkeypatch):
        monkeypatch.setattr(svc, "raiz_facturacion_electronica", lambda: r"\\Prime\fe")
        monkeypatch.setattr(
            svc, "localizar", lambda *a, **k: RipsUbicado(problema="carpeta 559 sin RIPS")
        )
        r = svc.egresos_de(db_session, [("HUS0000500007", date(2026, 5, 20))], hoy=HOY)
        assert "carpeta 559" in r["HUS0000500007"]["nota"]
        reg = db_session.query(EgresoRipsRecord).filter_by(factura="HUS0000500007").one()
        assert reg.problema == "carpeta 559 sin RIPS"

    def test_la_misma_factura_repetida_se_lee_una_sola_vez(self, db_session, monkeypatch):
        llamadas = []
        monkeypatch.setattr(svc, "raiz_facturacion_electronica", lambda: r"\\Prime\fe")

        def localiza(factura, *a, **k):
            llamadas.append(factura)
            return RipsUbicado(ruta=r"\\Prime\fe\z.json")

        monkeypatch.setattr(svc, "localizar", localiza)
        monkeypatch.setattr(
            svc,
            "fechas_de_archivo",
            lambda ruta: FechasAtencion(fecha_egreso=datetime(2026, 8, 1)),
        )
        svc.egresos_de(
            db_session,
            [("HUS0000500008", date(2026, 8, 2)), ("HUS0000500008", date(2026, 8, 2))],
            hoy=HOY,
        )
        assert llamadas == ["HUS0000500008"]


class TestGuardarEgreso:
    def test_una_falla_nueva_no_borra_un_egreso_aprendido(self, db_session):
        svc.guardar_egreso(
            db_session,
            "HUS0000500009",
            FechasAtencion(fecha_egreso=datetime(2026, 2, 10)),
        )
        db_session.commit()
        # Segunda pasada: el servidor tropieza. Saber es mejor que olvidar.
        svc.guardar_egreso(db_session, "HUS0000500009", None, problema="red caída")
        db_session.commit()
        reg = db_session.query(EgresoRipsRecord).filter_by(factura="HUS0000500009").one()
        assert reg.fecha_egreso is not None


class TestLaMemoriaQueNoExiste:
    """22-09-2026, caso real: el arranque del motor tolera una base bloqueada
    y sigue sin crear la tabla nueva — y el primer export contestó error 500
    («no such table: preaud_egresos_rips»). La memoria debe curarse sola, y si
    ni eso se puede, el Excel sale igual con su nota."""

    def test_si_falta_la_tabla_se_crea_sola_y_responde(self, db_session, monkeypatch):
        from sqlalchemy import text

        db_session.execute(text("DROP TABLE preaud_egresos_rips"))
        db_session.commit()
        monkeypatch.setattr(svc, "raiz_facturacion_electronica", lambda: "")
        r = svc.egresos_de(db_session, [("HUS0000500010", date(2026, 5, 20))], hoy=HOY)
        assert r["HUS0000500010"]["nota"] == svc.NOTA_SIN_RUTA
        # …y la tabla quedó creada: el estado malo no se queda.
        assert db_session.execute(
            text("SELECT name FROM sqlite_master WHERE name='preaud_egresos_rips'")
        ).fetchone()

    def test_si_ni_se_puede_crear_el_export_sale_con_su_nota(self, db_session, monkeypatch):
        from sqlalchemy import text

        db_session.execute(text("DROP TABLE preaud_egresos_rips"))
        db_session.commit()

        def no_se_puede(*a, **k):
            raise RuntimeError("base bloqueada")

        monkeypatch.setattr(svc.EgresoRipsRecord.__table__, "create", no_se_puede)
        monkeypatch.setattr(svc, "localizar", _no_debe_buscar)
        r = svc.egresos_de(db_session, [("HUS0000500011", date(2026, 5, 20))], hoy=HOY)
        assert r["HUS0000500011"]["meses"] is None
        assert r["HUS0000500011"]["nota"] == svc.NOTA_SIN_MEMORIA


class TestElConsolidadoGrande:
    def test_miles_de_facturas_no_tumban_la_consulta(self, db_session, monkeypatch):
        # SQLite viejos aceptan ~999 variables por consulta: la memoria se lee
        # por lotes. Se siembra una factura en el primer lote y otra en el
        # tercero para probar que TODOS los lotes se leen.
        db_session.add(
            EgresoRipsRecord(
                factura="HUS0000600001",
                fecha_egreso=datetime(2026, 3, 22),
                leido_en=datetime.now(UTC),
            )
        )
        db_session.add(
            EgresoRipsRecord(
                factura="HUS0000601100",
                fecha_egreso=datetime(2026, 1, 22),
                leido_en=datetime.now(UTC),
            )
        )
        db_session.commit()
        monkeypatch.setattr(svc, "raiz_facturacion_electronica", lambda: "")
        monkeypatch.setattr(svc, "localizar", _no_debe_buscar)
        filas = [(f"HUS0000{600000 + i}", date(2026, 5, 20)) for i in range(1, 1201)]
        r = svc.egresos_de(db_session, filas, hoy=HOY)
        assert len(r) == 1200
        assert r["HUS0000600001"]["meses"] == 6
        assert r["HUS0000601100"]["meses"] == 8
        assert r["HUS0000600002"]["nota"] == svc.NOTA_SIN_RUTA


class TestUnTropiezoNoTumbaElExcel:
    def test_la_factura_que_revienta_queda_pendiente_y_las_demas_siguen(
        self, db_session, monkeypatch
    ):
        monkeypatch.setattr(svc, "raiz_facturacion_electronica", lambda: r"\\Prime\fe")

        def localiza(factura, *a, **k):
            if factura == "HUS0000500012":
                raise OSError("el share se cayó a mitad de camino")
            return RipsUbicado(ruta=r"\\Prime\fe\ok.json")

        monkeypatch.setattr(svc, "localizar", localiza)
        monkeypatch.setattr(
            svc,
            "fechas_de_archivo",
            lambda ruta: FechasAtencion(fecha_egreso=datetime(2026, 8, 1)),
        )
        r = svc.egresos_de(
            db_session,
            [("HUS0000500012", date(2026, 8, 2)), ("HUS0000500013", date(2026, 8, 2))],
            hoy=HOY,
        )
        assert r["HUS0000500012"]["nota"] == svc.NOTA_PENDIENTE
        assert r["HUS0000500013"]["meses"] == 1
