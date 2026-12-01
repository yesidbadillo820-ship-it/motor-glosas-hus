"""«📋 Respuesta de DGH»: el texto de la médica del trámite de DGH, en cada renglón.

01-12-2026. Yesid, con la HUS0000577048 de PPL: «colocaque reescribir ditamen con
soporte de DGH o algo asi no crees? y quita refinar mejor». El gestor sube el export
del trámite de DGH (`CRRPTRAMITEOBJECION`) y el motor pone el texto de la médica en el
escrito de cada renglón de la factura, con el código de «Corregir a mano» (MG-26).

La factura y los textos son inventados (los de las pruebas de pegar escritos); el
trámite se arma aquí con las columnas que trae el export real de DGH.
"""

from __future__ import annotations

import io

import openpyxl
import pytest

from app.services import respuesta_de_dgh as dgh
from app.services import respuesta_del_concepto as rdc
from app.services import veredicto_guardado as vg
from app.services.escrito_del_dictamen import escrito_del_dictamen
from tests.test_tools.test_pegar_escritos_en_el_motor import (  # noqa: F401  (fixtures)
    ESCRITO_IA,
    FACTURA,
    db,
    factura,
)

COLUMNAS = [
    "RecepcionObjecion.Referencia",
    "EstadoActual",
    "Observaciones",
    "Consecutivo",
    "RecepcionObjecion.FacturaCartera.Factura",
    "RecepcionObjecion.TipoObjecionTramite",
    "ListadoConceptos.DetalleRecepcionObjecion.ConceptoObjecion.Codigo",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.DetalleRecepcionObjecion.ServicioProductoFactura.Descripcion",
    "ListadoConceptos.DetalleRecepcionObjecion.ValorObjecion",
    "ListadoConceptos.ValorAceptado",
    "ListadoConceptos.Observaciones",
]

TEXTO = {
    50000: "ESE HUS NO ACEPTA GLOSA DE LA CONSULTA, PERTINENTE DE ACUERDO A LA HISTORIA "
    "CLÍNICA (FOLIO 12). NOTA: DE ACUERDO AL ARTÍCULO 57 DE LA LEY 1438 DE 2011.",
    10000: "ESE HUS NO ACEPTA GLOSA DE LA GLUCOSA, JUSTIFICADA POR EL CUADRO CLÍNICO DEL "
    "PACIENTE (FOLIO 20).",
    15000: "ESE HUS NO ACEPTA GLOSA DE LA CREATININA, SOLICITADA POR EL SERVICIO TRATANTE "
    "PARA EL CONTROL DE LA FUNCIÓN RENAL (FOLIO 22).",
    20000: "ESE HUS NO ACEPTA GLOSA DEL HEMOGRAMA, INCLUIDO EN EL ESTUDIO INICIAL DEL "
    "PACIENTE (FOLIO 8).",
}
SERVICIO = {
    50000: "CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL",
    10000: "GLUCOSA EN SUERO",
    15000: "CREATININA EN SUERO",
    20000: "HEMOGRAMA",
}
CODIGO = {50000: "SO3601", 10000: "SO3601", 15000: "SO3601", 20000: "FA0601"}


def _fila(valor: int, **mas) -> dict:
    datos = {
        "EstadoActual": "Confirmado",
        "Consecutivo": 197001,
        "RecepcionObjecion.FacturaCartera.Factura": FACTURA,
        "RecepcionObjecion.TipoObjecionTramite": "Medico",
        "ListadoConceptos.DetalleRecepcionObjecion.ConceptoObjecion.Codigo": CODIGO[valor],
        "ListadoConceptos.ConceptoObjecion.Codigo": "RE9901",
        "ListadoConceptos.DetalleRecepcionObjecion.ServicioProductoFactura.Descripcion": SERVICIO[
            valor
        ],
        "ListadoConceptos.DetalleRecepcionObjecion.ValorObjecion": valor,
        "ListadoConceptos.ValorAceptado": 0,
        # Así lo trae el export: el salto de línea de la celda como «_x000d_».
        "ListadoConceptos.Observaciones": TEXTO[valor] + "_x000d_\n_x000d_",
    }
    datos.update(mas)
    return datos


def _tramite(*filas: dict, hoja: str = "CRRPTRAMITEOBJECION") -> bytes:
    libro = openpyxl.Workbook()
    ws = libro.active
    ws.title = hoja
    ws.append(COLUMNAS)
    for f in filas:
        ws.append([f.get(c) for c in COLUMNAS])
    buf = io.BytesIO()
    libro.save(buf)
    return buf.getvalue()


def _los_tres() -> bytes:
    return _tramite(_fila(50000), _fila(10000), _fila(15000))


def _escritos(db, factura) -> dict:  # noqa: F811
    c1, c2, c3, c4 = factura.c
    copias = rdc.copias_de(db, [c1, c2, c3, c4])
    salida = {}
    for c in (c1, c2, c4):
        g = copias[c.id]
        db.refresh(g)
        salida[int(c.valor_objetado)] = g
    return salida


class TestLeerElTramite:
    def test_lee_los_conceptos_y_quita_la_marca_de_excel(self):
        renglones = dgh.leer_el_tramite(_los_tres())
        assert [(r.codigo, r.valor) for r in renglones] == [
            ("SO3601", 50000),
            ("SO3601", 10000),
            ("SO3601", 15000),
        ]
        assert renglones[0].texto == TEXTO[50000]
        assert renglones[0].estado == "Confirmado"
        assert renglones[0].codigo_respuesta == "RE9901"
        assert renglones[0].tramite == "197001"

    def test_un_excel_que_no_es_el_tramite(self):
        libro = openpyxl.Workbook()
        libro.active.append(["FACTURA", "VALOR"])
        buf = io.BytesIO()
        libro.save(buf)
        with pytest.raises(dgh.TramiteInvalido, match="no es el export del trámite"):
            dgh.leer_el_tramite(buf.getvalue())

    def test_un_archivo_que_no_es_excel(self):
        with pytest.raises(dgh.TramiteInvalido, match="No se pudo abrir"):
            dgh.leer_el_tramite(b"esto no es un excel")


class TestElEnsayo:
    def test_dice_que_pega_en_cada_renglon_y_no_guarda(self, db, factura):  # noqa: F811
        r = dgh.traer(db, factura.libro.id, _los_tres(), aplicar=False)
        assert r["aplicado"] is False
        assert [x["que_hace"] for x in r["renglones"]] == ["pega", "pega", "pega"]
        assert r["se_pegan"] == 3 and r["no_se_tocan"] == 0
        for g in _escritos(db, factura).values():
            assert escrito_del_dictamen(g.dictamen).strip() == ESCRITO_IA

    def test_sirve_desde_la_glosa_de_un_renglon(self, db, factura):  # noqa: F811
        r = dgh.traer(db, factura.origen.id, _los_tres(), aplicar=False)
        assert r["glosa_del_libro"] == factura.libro.id
        assert r["se_pegan"] == 3


class TestAplicar:
    def test_cada_renglon_queda_con_el_texto_de_su_medica(self, db, factura):  # noqa: F811
        r = dgh.traer(db, factura.libro.id, _los_tres(), aplicar=True, quien="gestor@x")
        assert r["se_pegan"] == 3
        por_valor = _escritos(db, factura)
        for valor, g in por_valor.items():
            assert escrito_del_dictamen(g.dictamen).strip() == TEXTO[valor], valor
            assert g.veredicto_origen == "A_MANO"
            assert g.veredicto_radicar in (vg.LISTO, vg.NO_LISTO)

    def test_el_texto_de_un_renglon_no_pasa_a_sus_gemelos(self, db, factura):  # noqa: F811
        """Los tres SO3601 son gemelos (MG-24): se analizó uno y se copió a los otros. Si
        el trámite trae solo el de $ 50.000, los otros dos siguen con su escrito: la
        médica no los contestó en ese trámite (MG-33)."""
        r = dgh.traer(db, factura.libro.id, _tramite(_fila(50000)), aplicar=True)
        assert r["se_pegan"] == 1
        assert r["renglones_sin_tramite"] == 3  # los otros dos SO3601 y el FA0601
        por_valor = _escritos(db, factura)
        assert escrito_del_dictamen(por_valor[50000].dictamen).strip() == TEXTO[50000]
        for valor in (10000, 15000):
            assert escrito_del_dictamen(por_valor[valor].dictamen).strip() == ESCRITO_IA

    def test_volver_a_subirlo_no_cambia_nada(self, db, factura):  # noqa: F811
        dgh.traer(db, factura.libro.id, _los_tres(), aplicar=True)
        r = dgh.traer(db, factura.libro.id, _los_tres(), aplicar=False)
        assert [x["que_hace"] for x in r["renglones"]] == ["nada", "nada", "nada"]


class TestLoQueNoSeToca:
    def _uno(self, db, factura, fila):  # noqa: F811
        r = dgh.traer(db, factura.libro.id, _tramite(fila), aplicar=True)
        (x,) = r["renglones"]
        assert x["que_hace"] == "no se toca"
        for g in _escritos(db, factura).values():
            assert escrito_del_dictamen(g.dictamen).strip() == ESCRITO_IA
        return x["motivo"]

    def test_el_tramite_sin_confirmar(self, db, factura):  # noqa: F811
        assert "«Registrado»" in self._uno(db, factura, _fila(50000, EstadoActual="Registrado"))

    def test_la_medica_acepto_plata(self, db, factura):  # noqa: F811
        motivo = self._uno(db, factura, _fila(50000, **{"ListadoConceptos.ValorAceptado": 5000}))
        assert "aceptó $ 5.000" in motivo and "Aceptar parcial" in motivo

    def test_otro_codigo_de_respuesta(self, db, factura):  # noqa: F811
        fila = _fila(50000, **{"ListadoConceptos.ConceptoObjecion.Codigo": "RE9702"})
        assert "respondió RE9702 y el motor tiene RE9901" in self._uno(db, factura, fila)

    def test_un_valor_que_no_esta_en_la_factura(self, db, factura):  # noqa: F811
        fila = _fila(50000, **{"ListadoConceptos.DetalleRecepcionObjecion.ValorObjecion": 77777})
        assert "ese código y valor" in self._uno(db, factura, fila)

    def test_el_renglon_sin_analizar(self, db, factura):  # noqa: F811
        r = dgh.traer(db, factura.libro.id, _tramite(_fila(20000)), aplicar=False)
        (x,) = r["renglones"]
        assert x["que_hace"] == "no se toca" and "Analizar" in x["motivo"]

    def test_iguales_con_textos_distintos_no_se_adivinan(self):
        from types import SimpleNamespace as N

        conceptos = [
            N(id=1, codigo_glosa="TA0601", valor_objetado=200.0, cups_descripcion="CATETER 20"),
            N(id=2, codigo_glosa="TA0601", valor_objetado=200.0, cups_descripcion="CATETER 20"),
        ]
        renglones = [
            dgh.RenglonTramite(1, FACTURA, "TA0601", 200, "CATETER 20", texto="A" * 30),
            dgh.RenglonTramite(2, FACTURA, "TA0601", 200, "CATETER 20", texto="B" * 30),
        ]
        assert [c for _r, c, _m in dgh.emparejar(renglones, conceptos)] == [None, None]
        # Con el mismo texto sí: cada uno va a su renglón.
        renglones[1].texto = "A" * 30
        assert [c.id for _r, c, _m in dgh.emparejar(renglones, conceptos)] == [1, 2]

    def test_el_nombre_del_servicio_desempata(self):
        from types import SimpleNamespace as N

        conceptos = [
            N(id=1, codigo_glosa="CL0801", valor_objetado=100.0, cups_descripcion="ÁCIDO FÓLICO"),
            N(id=2, codigo_glosa="CL0801", valor_objetado=100.0, cups_descripcion="VITAMINA B12"),
        ]
        renglones = [
            dgh.RenglonTramite(1, FACTURA, "CL0801", 100, "VITAMINA B12", texto="B" * 30),
            dgh.RenglonTramite(2, FACTURA, "CL0801", 100, "ACIDO FOLICO", texto="F" * 30),
        ]
        assert [c.id for _r, c, _m in dgh.emparejar(renglones, conceptos)] == [2, 1]

    def test_el_tramite_de_otra_factura(self, db, factura):  # noqa: F811
        otra = _fila(50000, **{"RecepcionObjecion.FacturaCartera.Factura": "HUS0000111111"})
        with pytest.raises(dgh.TramiteInvalido, match="HUS0000111111"):
            dgh.traer(db, factura.libro.id, _tramite(otra), aplicar=False)


def test_la_glosa_que_no_existe(db):  # noqa: F811
    with pytest.raises(LookupError):
        dgh.traer(db, 999999, _los_tres(), aplicar=False)


class TestLaRuta:
    @pytest.fixture
    def cliente(self, db):  # noqa: F811
        from fastapi.testclient import TestClient

        from app.api.deps import get_auditor_o_superior, get_usuario_actual
        from app.database import get_db
        from app.main import app
        from app.models.db import UsuarioRecord

        usuario = UsuarioRecord(id=7, email="gestor@prueba.local", nombre="G", rol="AUDITOR")
        app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
        try:
            with TestClient(app) as c:
                yield c
        finally:
            app.dependency_overrides.clear()

    def _subir(self, cliente, glosa_id, contenido, aplicar=False):
        return cliente.post(
            f"/glosas/{glosa_id}/respuesta-dgh",
            files={"tramite": ("tramite.xlsx", contenido)},
            data={"aplicar": "true" if aplicar else "false"},
        )

    def test_ensayo_y_guardado(self, cliente, db, factura):  # noqa: F811
        r = self._subir(cliente, factura.libro.id, _los_tres())
        assert r.status_code == 200, r.text
        assert r.json()["se_pegan"] == 3 and r.json()["aplicado"] is False
        r = self._subir(cliente, factura.libro.id, _los_tres(), aplicar=True)
        assert r.status_code == 200, r.text
        filas = r.json()["renglones"]
        assert all(x["guardado"]["dictamen_html"] for x in filas)
        por_valor = _escritos(db, factura)
        assert escrito_del_dictamen(por_valor[50000].dictamen).strip() == TEXTO[50000]

    def test_lo_que_no_sirve_se_explica(self, cliente, factura):  # noqa: F811
        r = self._subir(cliente, factura.libro.id, b"no es un excel")
        assert r.status_code == 422 and "No se pudo abrir" in r.json()["detail"]
        assert self._subir(cliente, 999999, _los_tres()).status_code == 404
        assert self._subir(cliente, factura.libro.id, b"").status_code == 400
