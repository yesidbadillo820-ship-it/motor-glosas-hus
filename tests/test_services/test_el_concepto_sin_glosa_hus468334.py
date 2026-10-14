"""Un concepto sin glosa no se contesta (HUS0000468334, GL-4373, 06-10-2026).

Del cuadro de conceptos de la factura salió:

    N/A - Glosa sin concepto específico asignado - CONSULTA DE URGENCIAS, POR ESPECIALISTA

con $0 y sin entidad. El motor escribió una defensa de «facturación» completa
—«…LA ATENCIÓN SE PRESTÓ EN MARCO DE URGENCIA INICIAL Y NO REQUIERE AUTORIZACIÓN
PREVIA…»— contra una objeción que nadie conoce. Solo salió «NO LISTO» porque
faltaba la entidad: con la entidad puesta, habría salido para radicar.

«Glosa sin concepto específico asignado» no lo escribe la entidad: lo pone el
sistema cuando el código no existe (`parsers_glosa._concepto_glosa`). Ahora el
motor no llama a la IA y dice qué falta.

Y la defensa decía «ESE HUS NO ACEPTA LA glosa aplicada», con la frase del
motor en minúscula dentro de un escrito en mayúsculas.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services.glosa_service import (
    MENSAJE_CONCEPTO_SIN_GLOSA,
    GlosaSinDatosError,
    _neutralizar_alucinaciones_prompt,
    concepto_sin_glosa,
)

CONCEPTO = "N/A - Glosa sin concepto específico asignado - CONSULTA DE URGENCIAS, POR ESPECIALISTA"


class TestCuandoNoHayGlosa:
    def test_el_concepto_de_la_factura(self):
        assert concepto_sin_glosa(CONCEPTO.upper(), "N/A", "$ 0.00")

    @pytest.mark.parametrize(
        "texto,codigo,valor,por_que",
        [
            (
                CONCEPTO + " - SE GLOSA POR FALTA DE AUTORIZACIÓN",
                "N/A",
                "$ 0.00",
                "trae lo que la entidad objeta",
            ),
            (CONCEPTO + " - VALOR 50.000", "N/A", "$ 50.000", "trae el valor"),
            (
                "SE GLOSA LA CONSULTA DE URGENCIAS POR FALTA DE AUTORIZACIÓN",
                "N/A",
                "$ 0.00",
                "es la glosa de la entidad, sin código: se analiza como siempre",
            ),
            ("TA0201 - " + CONCEPTO, "TA0201", "$ 0.00", "tiene código de glosa"),
        ],
    )
    def test_cuando_si_hay_con_que(self, texto, codigo, valor, por_que):
        assert not concepto_sin_glosa(texto.upper(), codigo, valor), por_que


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


@pytest.mark.asyncio
async def test_el_motor_no_llama_a_la_ia(monkeypatch):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    llamadas: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append(user)
        return "<argumento>NO DEBERÍA LLAMARSE</argumento>", "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps="OTRA / SIN DEFINIR", etapa="INICIAL", tabla_excel=CONCEPTO, numero_factura="HUS468334"
    )
    with pytest.raises(GlosaSinDatosError) as error:
        await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    assert llamadas == []
    assert "Pegue el texto de la glosa" in error.value.mensaje


@pytest.fixture
def db_session():
    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    sesion = sessionmaker(bind=motor)()
    try:
        yield sesion
    finally:
        sesion.close()
        motor.dispose()


def test_la_pantalla_recibe_el_aviso_y_no_se_guarda_nada(db_session):
    from app.api.deps import get_usuario_actual
    from app.api.routers.analizar import get_glosa_service
    from app.main import app

    svc = MagicMock()
    svc.analizar = AsyncMock(side_effect=GlosaSinDatosError(MENSAJE_CONCEPTO_SIN_GLOSA))
    usuario = UsuarioRecord(id=1, email="prueba@prueba.local", nombre="P", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[get_glosa_service] = lambda: svc
    try:
        with TestClient(app) as cliente:
            r = cliente.post(
                "/analizar",
                data={
                    "eps": "OTRA / SIN DEFINIR",
                    "etapa": "INICIAL",
                    "valor_aceptado": "0",
                    "tabla_excel": CONCEPTO,
                },
            )
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 422
    assert r.json()["detail"] == MENSAJE_CONCEPTO_SIN_GLOSA
    assert db_session.query(GlosaRecord).count() == 0


class TestLaFraseDelMotorConLasMayusculasDelParrafo:
    def test_en_un_escrito_en_mayusculas(self):
        salida = _neutralizar_alucinaciones_prompt(
            "ESE HUS NO ACEPTA LA GLOSA N/A POR CONCEPTO DE FACTURACIÓN."
        )
        assert salida == "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE FACTURACIÓN."

    def test_en_un_texto_en_minusculas(self):
        salida = _neutralizar_alucinaciones_prompt("La entidad aplicó la glosa N/A sin motivo.")
        assert salida == "La entidad aplicó la glosa aplicada sin motivo."
