"""Un reporte del ADRES con el encabezado cambiado no apaga el motor.

24-10-2026. El lector del reporte (`tools/preauditar_glosas_adres.py`) nació
para la consola: si no reconoce el encabezado se despide con
`raise SystemExit("No reconocí el encabezado del reporte en …")`. La pantalla
lo corre dentro del mismo proceso del motor, y SystemExit no es un error
común: pasaba de largo por el `except ValueError` y por el `except Exception`
de la ruta, y tumbaba el servidor para todos los que estuvieran trabajando.

Ahora `_leer_temporal` lo convierte en el ValueError que la ruta ya contesta
con un 400 y el mensaje del bot. Se prueba sobre una base SQLite en disco.
"""

from __future__ import annotations

import io
import threading

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.models.db import ROL_COORDINADOR, PaqueteAdresRecord, UsuarioRecord
from app.services import preauditoria_adres as svc
from tests.test_api.test_glosas_adres import _reporte_bytes

openpyxl = pytest.importorskip("openpyxl")


def _reporte_con_encabezado_raro() -> bytes:
    """Un Excel que no trae los títulos del ReporteGlosasReclamPAQUETE."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["COSA", "OTRA COSA", "VALOR"])
    ws.append(["HUS352890", "x", 37600])
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


@pytest.fixture
def sesion(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'motor.db'}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


class TestElServicio:
    def test_encabezado_no_reconocido_es_un_error_que_se_lee(self, sesion):
        with pytest.raises(ValueError) as error:
            svc.importar_reporte(
                sesion,
                _reporte_con_encabezado_raro(),
                nombre_archivo="ReporteGlosasReclamPAQUETE 31068.xlsx",
                importado_por="coordinador@hus.gov.co",
            )
        texto = str(error.value)
        assert "No reconocí el encabezado del reporte" in texto
        # El nombre del archivo temporal del servidor no le dice nada al gestor.
        assert "tmp" not in texto
        assert "Revise" in texto  # y le dice qué hacer
        # No quedó nada a medias en la base.
        assert sesion.query(PaqueteAdresRecord).count() == 0


def _pedir(hacer):
    """Hace la petición, pero no espera para siempre.

    Hasta el 24-10-2026, el SystemExit del bot mataba el servidor de prueba y la
    petición no volvía nunca: la prueba se quedaba colgada en vez de fallar.
    """
    resultado: dict = {}

    def correr():
        try:
            resultado["respuesta"] = hacer()
        except BaseException as exc:  # noqa: BLE001 - se le muestra a la prueba
            resultado["error"] = exc

    hilo = threading.Thread(target=correr, daemon=True)
    hilo.start()
    hilo.join(60)
    if hilo.is_alive():
        pytest.fail("La ruta no respondió en 60 s: el bot apagó el servidor.")
    if "error" in resultado:
        raise resultado["error"]
    return resultado["respuesta"]


@pytest.fixture
def cliente(sesion):
    from fastapi.testclient import TestClient

    from app.api.deps import get_coordinador_o_admin, get_usuario_actual
    from app.main import app

    coordinador = UsuarioRecord(
        id=1, email="coordinador@hus.gov.co", rol=ROL_COORDINADOR, activo=1, nombre="Coord"
    )
    app.dependency_overrides[get_db] = lambda: sesion
    app.dependency_overrides[get_usuario_actual] = lambda: coordinador
    app.dependency_overrides[get_coordinador_o_admin] = lambda: coordinador
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


class TestLaRuta:
    def _importar(self, cliente, contenido: bytes):
        return _pedir(
            lambda: cliente.post(
                "/glosas-adres/importar",
                files={"archivo": ("ReporteGlosasReclamPAQUETE 31068.xlsx", contenido)},
            )
        )

    def test_es_un_400_con_el_mensaje_y_el_motor_sigue(self, cliente):
        r = self._importar(cliente, _reporte_con_encabezado_raro())
        assert r.status_code == 400
        assert "No reconocí el encabezado del reporte" in r.json()["detail"]
        # El motor sigue atendiendo: el reporte bueno entra enseguida.
        r = self._importar(cliente, _reporte_bytes())
        assert r.status_code == 200, r.text
        assert r.json()["numero_paquete"] == "31068"
