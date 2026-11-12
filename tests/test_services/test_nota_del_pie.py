"""La nota del pie del escrito dice de dónde salió (10-11-2026).

Yesid, sobre la prueba en vivo de «Analizar glosa»
(`bitacora/2026-11-10_1150_prueba-y-error-de-analizar-glosa.md`): «dale,
arregle la nota». Sin IA, el motor escribió el texto fijo del área (TA sin
contrato: `modelo_ia = texto_fijo`), y el pie del escrito decía «Generado con
asistencia de IA». El sello del papel, igual: «Generado con IA y revisado por el
control de calidad». La pantalla ya lo distinguía desde el 09-09
(`_dictamenLoEscribioLaIA` en static/index.html); el papel, no.

La nota es un aviso para el gestor, no para la entidad: lo que se le entrega a
la EPS la corta, diga «con IA» o «sin IA» (app/services/nota_del_pie.py).
"""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import nota_del_pie
from app.services.glosa_service import GlosaService

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")

ARGUMENTO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201. NO EXISTE CONTRATO VIGENTE CON LA ENTIDAD "
    "PARA ESTE SERVICIO, POR LO QUE SE FACTURÓ A LA TARIFA SOAT PLENA QUE FIJA LA "
    "NORMA. SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA."
)


def _escrito(modelo_ia):
    return GlosaService.__new__(GlosaService)._generar_dictamen_html(
        codigo="TA0201",
        valor="$ 147.668",
        cod_res="RE9602",
        desc_res="GLOSA NO ACEPTADA",
        argumento=ARGUMENTO,
        eps="ENTIDAD FICTICIA E",
        tipo="TA_TARIFA",
        numero_factura="HUS0009000031",
        modelo_ia=modelo_ia,
    )


class TestLaNotaDiceDeDondeSalio:
    @pytest.mark.parametrize(
        "modelo", ["texto_fijo", "plantilla", "abstencion", "directo_auditor", " TEXTO_FIJO "]
    )
    def test_sin_ia(self, modelo):
        assert nota_del_pie.texto(modelo) == nota_del_pie.SIN_IA

    @pytest.mark.parametrize("modelo", [None, "", "llama-3.3-70b-versatile", "claude-x", "groq"])
    def test_con_ia_o_sin_saber(self, modelo):
        # Si no se sabe de dónde salió, se avisa lo de siempre: revisarlo.
        assert nota_del_pie.texto(modelo) == nota_del_pie.CON_IA

    def test_el_escrito_de_texto_fijo_no_dice_ia(self):
        papel = _escrito("texto_fijo")
        assert f"<b>Nota:</b> {nota_del_pie.SIN_IA}" in papel
        assert "asistencia de IA" not in papel

    def test_el_escrito_de_la_ia_lo_sigue_diciendo(self):
        papel = _escrito("llama-3.3-70b-versatile")
        assert f"<b>Nota:</b> {nota_del_pie.CON_IA}" in papel

    def test_la_lista_es_la_misma_de_la_pantalla(self):
        lista = re.search(r"var _SIN_IA = \[([^\]]*)\];", HTML)
        assert lista, "no se encontró _SIN_IA en static/index.html"
        en_pantalla = {x.strip().strip("'\"") for x in lista.group(1).split(",")}
        assert en_pantalla == set(nota_del_pie.MODELOS_SIN_IA)


class TestElMotorSinIA:
    def test_la_ta_sin_contrato_de_la_prueba_en_vivo(self):
        """El caso de la prueba del 10-11, con el motor de verdad y sin claves."""
        from app.models.schemas import GlosaInput

        servicio = GlosaService(groq_api_key=None, anthropic_api_key=None)
        r = asyncio.run(
            servicio.analizar(
                GlosaInput(
                    eps="ENTIDAD FICTICIA E",
                    etapa="RESPUESTA GLOSA",
                    fecha_radicacion="2026-10-01",
                    fecha_recepcion="2026-11-03",
                    numero_factura="HUS0009000031",
                    tabla_excel=(
                        "FACTURA HUS0009000031 ENTIDAD FICTICIA E. Código de glosa TA0201. "
                        "Valor objetado $ 147.668. La tarifa facturada no corresponde a la "
                        "pactada (texto ficticio de prueba)."
                    ),
                )
            )
        )
        assert r.modelo_ia == "texto_fijo"
        assert nota_del_pie.SIN_IA in r.dictamen
        assert "asistencia de IA" not in r.dictamen


class TestLoQueSeEntregaCortaLaNota:
    """El Excel de DGH, la observación, el aprendizaje, Salud Total y las
    plantillas gold: ninguno lleva la nota, diga lo que diga."""

    @pytest.fixture(params=["texto_fijo", "llama-3.3-70b-versatile"])
    def papel(self, request):
        return _escrito(request.param)

    @staticmethod
    def _sin_la_nota(texto: str):
        assert "NO EXISTE CONTRATO VIGENTE" in texto, texto[:200]
        for pedazo in ("Texto fijo del área", "asistencia de IA", "Verificar antes de radicar"):
            assert pedazo not in texto, pedazo

    def test_el_excel_de_dgh(self, papel):
        from app.services.exportar_dgh import limpiar_dictamen_para_dgh

        self._sin_la_nota(limpiar_dictamen_para_dgh(papel, SimpleNamespace(modelo_ia="x")))

    def test_la_observacion(self, papel):
        from app.api.routers.glosas import _limpiar_observacion

        self._sin_la_nota(_limpiar_observacion(papel))

    def test_el_aprendizaje(self, papel):
        from app.services.aprendizaje_feedback import _extraer_argumento_del_dictamen

        self._sin_la_nota(_extraer_argumento_del_dictamen(papel))

    def test_salud_total(self, papel):
        from app.services.salud_total_ia import _condensar

        self._sin_la_nota(_condensar(papel))

    def test_la_plantilla_gold(self, papel, monkeypatch):
        from fastapi.testclient import TestClient
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy.pool import StaticPool

        from app.api.deps import get_coordinador_o_admin
        from app.database import Base, get_db
        from app.main import app
        from app.models.db import GlosaRecord, PlantillaGoldRecord, UsuarioRecord

        motor = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(motor)
        db = sessionmaker(bind=motor)()
        usuario = UsuarioRecord(id=1, email="auditor@ejemplo.test", nombre="A", rol="ADMIN")
        g = GlosaRecord(
            eps="ENTIDAD FICTICIA E",
            codigo_glosa="TA0201",
            valor_objetado=147_668,
            valor_aceptado=0,
            etapa="RESPUESTA",
            estado="LEVANTADA",
            dictamen=papel,
            factura="HUS0009000031",
        )
        db.add(g)
        db.commit()
        app.dependency_overrides[get_db] = lambda: db
        # 12-11-2026: las plantillas Gold las guarda coordinación.
        app.dependency_overrides[get_coordinador_o_admin] = lambda: usuario
        try:
            r = TestClient(app).post(f"/plantillas-gold/desde-glosa/{g.id}")
            assert r.status_code == 200, r.text
            plantilla = db.get(PlantillaGoldRecord, r.json()["id"])
            self._sin_la_nota(plantilla.argumento)
        finally:
            app.dependency_overrides.clear()
            db.close()
            motor.dispose()

    def test_todos_toman_los_comienzos_del_mismo_sitio(self):
        """Para que una nota nueva no se cuele: cada cortador la toma de aquí."""
        for archivo in (
            "app/services/glosa_service.py",
            "app/api/routers/glosas.py",
            "app/api/routers/plantillas_gold.py",
            "app/services/aprendizaje_feedback.py",
        ):
            assert "*nota_del_pie.INICIOS" in (RAIZ / archivo).read_text(encoding="utf-8"), archivo
        dgh = (RAIZ / "app/services/exportar_dgh.py").read_text(encoding="utf-8")
        assert "nota_del_pie.PATRON_INICIO" in dgh


class TestElPapelDeLaPantalla:
    def _funcion(self, nombre: str) -> str:
        i = HTML.index(f"function {nombre}(")
        return HTML[i : HTML.index("\n}\n", i) + 3]

    def test_el_sello_dice_de_donde_salio(self):
        render = self._funcion("renderResult")
        assert "Generado con IA y revisado por el control de calidad" not in render
        i = render.index('class="doc-sello-txt"')
        sello = render[i : render.index("SINAC SC SAS", i)]
        assert "_dictamenLoEscribioLaIA(d)" in sello
        assert "Texto fijo del área, sin IA," in sello

    def test_lo_que_se_copia_corta_la_nota_sin_ia(self):
        assert "'Nota: Texto fijo del área'," in self._funcion("_extraerArgumentoLimpio")

    def test_la_pantalla_distingue_los_mismos_caminos(self):
        if not shutil.which("node"):  # pragma: no cover
            pytest.skip("node no está instalado en este entorno")
        i = HTML.index("var _SIN_IA = [")
        codigo = HTML[i : HTML.index("\n}\n", i) + 3]
        modelos = sorted(nota_del_pie.MODELOS_SIN_IA) + ["llama-3.3-70b-versatile", ""]
        guion = (
            codigo
            + "console.log(JSON.stringify("
            + json.dumps(modelos)
            + ".map(function(m){return _dictamenLoEscribioLaIA({modelo_ia:m});})));"
        )
        r = subprocess.run(
            ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
        )
        assert r.returncode == 0, r.stderr
        assert json.loads(r.stdout) == [False] * len(nota_del_pie.MODELOS_SIN_IA) + [True, True]
