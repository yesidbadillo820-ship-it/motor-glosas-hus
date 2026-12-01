"""«Analizar todos» trae lo que ya está respondido, sin IA (01-12-2026).

Yesid, con la HUS0000577048 (PPL): «que analizar todos se salte los de la medica PORQUE YA
ESTA PERO QUE TRAIGA TODOS LOS CONCEPTOS DE LA BANDEJA DE UNA VEZ PARA NO TENER QUE DAR
VOLVER ANALIZAR A TODOS».

`respuesta_del_concepto.respuestas_guardadas` dice, por concepto, la respuesta que ya
tiene (la misma de la Bandeja), si la escribió una persona y su veredicto. La pantalla
(`responderTodosLosConceptos`) trae esas como están y solo analiza lo demás; eso se prueba
en `tests/test_frontend/test_analizar_todos_trae_lo_respondido.py`.
"""

from __future__ import annotations

import pytest

from app.services import respuesta_de_dgh as dgh
from app.services import respuesta_del_concepto as rdc
from tests.test_services.test_respuesta_de_dgh import _los_tres
from tests.test_tools.test_pegar_escritos_en_el_motor import (  # noqa: F401  (fixtures)
    ESCRITO_IA,
    db,
    factura,
)


def _ids(factura) -> list[int]:  # noqa: F811
    return [c.id for c in factura.c]


def _por_valor(respuestas, factura) -> dict:  # noqa: F811
    valor = {c.id: int(c.valor_objetado) for c in factura.c}
    return {valor[x["concepto_id"]]: x for x in respuestas}


class TestLoQueSeTrae:
    def test_lo_de_la_ia_viene_con_su_escrito_y_no_es_de_una_persona(self, db, factura):  # noqa: F811
        r = _por_valor(rdc.respuestas_guardadas(db, _ids(factura)), factura)
        # Los tres SO3601 tienen respuesta (uno analizado y dos copiados, MG-24); el
        # FA0601 de $ 20.000 no se analizó: no viene.
        assert sorted(r) == [10000, 15000, 50000]
        for x in r.values():
            assert x["de_una_persona"] is False
            assert x["veredicto"] in ("LISTO", "NO LISTO")
            assert ESCRITO_IA in x["dictamen_html"]
            assert x["glosa_id"] and x["valor_aceptado"] == 0

    def test_la_respuesta_de_la_medica_es_de_una_persona(self, db, factura):  # noqa: F811
        dgh.traer(db, factura.libro.id, _los_tres(), aplicar=True)
        r = _por_valor(rdc.respuestas_guardadas(db, _ids(factura)), factura)
        assert sorted(r) == [10000, 15000, 50000]
        for x in r.values():
            assert x["de_una_persona"] is True
            assert x["calificado_ahora"] is False  # «Guardar» dejó su veredicto
            assert ESCRITO_IA not in x["dictamen_html"]

    def test_el_escrito_que_cambio_se_califica_ahora_sin_guardar(self, db, factura):  # noqa: F811
        copias = rdc.copias_de(db, list(factura.c))
        g = copias[factura.c[0].id]
        g.veredicto_huella = "otra"  # el escrito de hoy no es el que se calificó
        db.commit()
        antes = (g.veredicto_radicar, g.veredicto_huella)
        x = next(x for x in rdc.respuestas_guardadas(db, _ids(factura)) if x["glosa_id"] == g.id)
        assert x["calificado_ahora"] is True and x["veredicto"] in ("LISTO", "NO LISTO")
        db.refresh(g)
        assert (g.veredicto_radicar, g.veredicto_huella) == antes  # no se guardó nada

    def test_sin_conceptos_no_trae_nada(self, db):  # noqa: F811
        assert rdc.respuestas_guardadas(db, []) == []
        assert rdc.respuestas_guardadas(db, [999999]) == []


class TestLaRuta:
    @pytest.fixture
    def cliente(self, db):  # noqa: F811
        from fastapi.testclient import TestClient

        from app.api.deps import get_usuario_actual
        from app.database import get_db
        from app.main import app
        from app.models.db import UsuarioRecord

        usuario = UsuarioRecord(id=7, email="gestor@prueba.local", nombre="G", rol="AUDITOR")
        app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        try:
            with TestClient(app) as c:
                yield c
        finally:
            app.dependency_overrides.clear()

    def test_contesta_por_concepto(self, cliente, factura):  # noqa: F811
        r = cliente.post("/glosas/respuestas-guardadas", json={"conceptos": _ids(factura)})
        assert r.status_code == 200, r.text
        respuestas = r.json()["respuestas"]
        assert len(respuestas) == 3
        assert {"concepto_id", "glosa_id", "de_una_persona", "veredicto", "dictamen_html"} <= set(
            respuestas[0]
        )

    def test_quien_no_es_auditor_no_entra(self, cliente, factura):  # noqa: F811
        """El mismo permiso de «/analizar/copiar-al-grupo», el otro paso del lote
        (test_matriz_permisos: ninguna ruta POST queda sin decisión)."""
        from app.api.deps import get_usuario_actual
        from app.main import app
        from app.models.db import UsuarioRecord

        app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
            id=8, email="consulta@prueba.local", nombre="C", rol="VIEWER"
        )
        r = cliente.post("/glosas/respuestas-guardadas", json={"conceptos": _ids(factura)})
        assert r.status_code == 403

    def test_sin_conceptos_es_un_error_que_se_entiende(self, cliente):
        assert (
            cliente.post("/glosas/respuestas-guardadas", json={"conceptos": []}).status_code == 422
        )
