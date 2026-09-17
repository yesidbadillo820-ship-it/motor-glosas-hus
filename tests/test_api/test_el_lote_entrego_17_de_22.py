"""Los cinco conceptos que faltaron no fallaron: el motor los juntó en uno.

17-09-2026. El lote de la factura HUS0000549506 dijo «17 dictámenes generados»
sobre 22 conceptos. Faltaron el 3, y del 12 al 15. No es que el análisis
reventara: son renglones que comparten factura, código de glosa y CUPS con uno
anterior, y el anti-duplicado los juntó en una sola fila.

    concepto 11 · CO0701 · 1982214-2 · $5.100 · SALA DE PARTOS
    concepto 12 · CO0701 · 1982214-2 · $5.100 · UCI PEDIATRICA   ← misma clave
    concepto 13 · CO0701 · 1982214-2 · $5.100 · UCI PEDIATRICA   ← misma clave
    concepto 14 · CO0701 · 1982214-2 · $5.100 · UCI PEDIATRICA   ← misma clave
    concepto 15 · CO0701 · 1982214-2 · $5.100 · UCI PEDIATRICA   ← misma clave

Cuatro bolsas de dextrosa en servicios distintos. Son cuatro renglones de la
factura, no uno repetido. El anti-duplicado reutilizaba la fila del concepto 11
y le pisaba el dictamen; el guardarraíl de identidad del lote —puesto el 15-09
para que un renglón no salga contestando la glosa de otro— veía el consecutivo
repetido y descartaba la tarjeta, con razón.

O sea: el lote hacía lo correcto con un dato que llegaba mal.

LA CAUSA DE FONDO era que la pantalla nunca le decía al servidor CUÁL renglón
estaba analizando. El dato existe —`concepto_id`, el de DGH— y se usaba sólo
para llenar el formulario. Ahora viaja, y cuando viene, el anti-duplicado no se
aplica: quien nombra un renglón está pidiendo la respuesta de ESE renglón, no
reabriendo una glosa ya contestada. Ese otro caso —el auditor abre una glosa
respondida y le da Analizar— no manda concepto_id: la pantalla lo redirige a
/reanalizar. Los dos flujos no se confunden.
"""

from __future__ import annotations

import inspect
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routers import analizar as router
from app.api.routers.analizar import fila_que_se_puede_reutilizar
from app.database import Base
from app.models.db import GlosaRecord

FACTURA = "HUS0000549506"
INDEX = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
    encoding="utf-8", errors="ignore"
)


@pytest.fixture()
def db():
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    ses = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    yield ses
    ses.close()


class TestElDefectoQueDejoCincoRenglonesSinDictamen:
    def test_dos_bolsas_de_dextrosa_comparten_clave(self, db):
        """La prueba del defecto: sin más datos, se ven idénticas."""
        db.add(
            GlosaRecord(
                eps="FAMISANAR",
                factura=FACTURA,
                codigo_glosa="CO0701",
                etapa="GLOSA",
                cups_servicio="1982214-2",
                dictamen="DICTAMEN DEL CONCEPTO 11",
                creado_en=datetime.now(timezone.utc),
            )
        )
        db.commit()
        hallada = fila_que_se_puede_reutilizar(db, FACTURA, "CO0701", "GLOSA", "1982214-2")
        assert hallada is not None
        assert hallada.dictamen == "DICTAMEN DEL CONCEPTO 11"


class TestElServidorRecibeElRenglon:
    def test_el_endpoint_acepta_concepto_id(self):
        firma = inspect.signature(router.analizar_async)
        assert "concepto_id" in firma.parameters

    def test_se_lo_pasa_a_quien_guarda(self):
        fuente = Path("app/api/routers/analizar.py").read_text(encoding="utf-8")
        assert "concepto_id=concepto_id," in fuente

    def test_quien_guarda_lo_recibe(self):
        firma = inspect.signature(router._persistir_y_responder)
        assert "concepto_id" in firma.parameters
        assert firma.parameters["concepto_id"].default is None


class TestConRenglonNoSeReutilizaNingunaFila:
    FUENTE = Path("app/api/routers/analizar.py").read_text(encoding="utf-8")

    def test_el_anti_duplicado_se_salta_cuando_hay_renglon(self):
        assert 'if str(concepto_id or "").strip():' in self.FUENTE

    def test_sin_renglon_el_anti_duplicado_sigue_igual(self):
        """No se rompió el caso para el que se hizo."""
        i = self.FUENTE.index('if str(concepto_id or "").strip():')
        bloque = self.FUENTE[i : i + 900]
        assert "else:" in bloque
        assert "existente = fila_que_se_puede_reutilizar(" in bloque

    def test_queda_registrado_en_el_log(self):
        assert "[ANTI-DUP] renglón" in self.FUENTE


class TestLaPantallaMandaElRenglon:
    def test_lo_fija_al_cargar_el_concepto(self):
        i = INDEX.index("function cargarConceptoDeFactura")
        bloque = INDEX[i : i + 2600]
        assert "window._conceptoEnCurso" in bloque

    def test_lo_manda_en_el_formulario(self):
        assert "fd.append('concepto_id', String(window._conceptoEnCurso))" in INDEX

    def test_solo_lo_manda_si_lo_tiene(self):
        """Sin renglón no se inventa uno: el anti-duplicado sigue operando."""
        assert "if(window._conceptoEnCurso != null) fd.append('concepto_id'" in INDEX

    def test_una_glosa_nueva_no_hereda_el_anterior(self):
        i = INDEX.index("function nuevaGlosa()")
        assert "window._conceptoEnCurso = null;" in INDEX[i : i + 400]
