"""La fila del DGH trae su factura antes de buscar los soportes y el RIPS (07-12-2026).

El 07-12, en el PC, 35 análisis (34 de FAMISANAR) llegaron sin número de factura, y el
01-12 otros 148 del Dispensario (`MEDIR_TIEMPOS_DE_ANALIZAR`). Sin la factura el motor
no lee los soportes ni saca la fecha del servicio del RIPS, y el escrito no puede
afirmar el contrato.

Cuando se pega la fila del DGH (el código de glosa y, en la segunda columna, el número
del concepto), el motor sí sabe la factura: es la del concepto guardado con ese número
(PN-61: de una sola factura y con el mismo código). Pero solo la usaba al guardar el
escrito en su glosa del libro (PN-82), después de escribirlo. Lo mismo con el concepto
escogido en la lista de conceptos de la factura (`concepto_id`). Ahora la ruta la usa
desde el principio, si el campo llega vacío y el texto no da otra.

El servidor de radicación y el análisis con la IA de mentiras son los de
`test_revision_d_factura.py`. Los textos y las facturas son inventados.
"""

from __future__ import annotations

import pytest

from app.core.tz import ahora_utc
from tests.test_api.test_revision_d_factura import (
    FECHA_DE_LA_FILA,
    LA_DE_LA_FILA,
    _analizar,
    _borrar_el_texto,
    _filas_del_texto,
    _servidor,
)

LA_DEL_CONCEPTO = f"HUS0000{LA_DE_LA_FILA}"
OTRA_FACTURA = "HUS0000990999"  # no está en el servidor de radicación
OID = "8765432"
FILA_DEL_DGH = f"TA0201\t{OID}\tTARIFAS NO PACTADAS\tCONSULTA DE CONTROL\t54.000,00"
DE_LA_LISTA = "TA0201 - TARIFAS - CUPS 890301 - CONSULTA DE CONTROL - Valor objetado: $ 54.000"


@pytest.fixture
def libro(client):
    """Guarda glosas del libro con sus conceptos del DGH y las borra al final, con lo
    que hayan dejado los análisis. Pide el `client` de las pruebas de la API, que es el
    que deja listas las tablas de la base: sin él, una prueba que corre sola en su
    proceso no las encuentra."""
    from app.database import SessionLocal
    from app.models.db import ConceptoGlosaRecord, GlosaRecord

    hechas: list[tuple[int, int]] = []

    def _con_concepto(factura: str = LA_DEL_CONCEPTO, oid: str = OID, codigo: str = "TA0201"):
        s = SessionLocal()
        try:
            g = GlosaRecord(
                eps="NUEVA EPS",
                paciente="N/A",
                factura=factura,
                codigo_glosa=codigo,
                valor_objetado=54_000,
                etapa="RESPUESTA A GLOSA",
                estado="RADICADA",
                creado_en=ahora_utc(),
            )
            s.add(g)
            s.commit()
            c = ConceptoGlosaRecord(
                glosa_id=g.id,
                factura=factura,
                codigo_glosa=codigo,
                oid_dgh=oid,
                valor_objetado=54_000,
            )
            s.add(c)
            s.commit()
            hechas.append((g.id, c.id))
            return g.id, c.id
        finally:
            s.close()

    yield _con_concepto
    s = SessionLocal()
    try:
        for gid, cid in hechas:
            s.query(GlosaRecord).filter(GlosaRecord.responde_concepto_id == cid).delete(
                synchronize_session=False
            )
            s.query(ConceptoGlosaRecord).filter(ConceptoGlosaRecord.id == cid).delete(
                synchronize_session=False
            )
            s.query(GlosaRecord).filter(GlosaRecord.id == gid).delete(synchronize_session=False)
        s.commit()
    finally:
        s.close()
    for texto in (FILA_DEL_DGH, DE_LA_LISTA, f"TA0201\t{OID}\t{LA_DEL_CONCEPTO}\tTARIFAS"):
        _borrar_el_texto(texto)


def _facturas(fechas) -> set:
    return {f for f, _ in fechas}


class TestLaFacturaDelConcepto:
    def test_la_fila_del_dgh_trae_la_factura_de_su_concepto(
        self, client, monkeypatch, tmp_path, libro
    ):
        """Antes: sin factura, sin soportes y sin la fecha del RIPS."""
        _servidor(monkeypatch, tmp_path, [LA_DE_LA_FILA])
        _gid, cid = libro()
        _resp, fechas = _analizar(client, monkeypatch, FILA_DEL_DGH)
        assert (LA_DEL_CONCEPTO, FECHA_DE_LA_FILA) in fechas, fechas
        # El escrito sigue yendo a su concepto, en la glosa del libro (PN-82).
        filas = _filas_del_texto(FILA_DEL_DGH)
        assert filas and all(f[1] == LA_DEL_CONCEPTO for f in filas), filas
        from app.database import SessionLocal
        from app.models.db import GlosaRecord

        s = SessionLocal()
        try:
            nuevas = s.query(GlosaRecord).filter(GlosaRecord.responde_concepto_id == cid).all()
            assert len(nuevas) == 1 and nuevas[0].texto_glosa_original == FILA_DEL_DGH
        finally:
            s.close()

    def test_el_concepto_escogido_en_la_lista_trae_su_factura(self, libro):
        """«Analizar todos» con el campo «N° Factura» vacío: el texto que arma la página
        no trae la factura, y el concepto sí. La página lo manda por el camino
        asíncrono (`concepto_id`), que llega a la misma `_analizar_impl`; aquí se
        prueba lo que esa ruta le pregunta."""
        from app.api.routers.analizar import _factura_del_concepto_del_libro
        from app.database import SessionLocal
        from app.models.db import GlosaRecord

        gid, cid = libro()
        s = SessionLocal()
        try:
            assert _factura_del_concepto_del_libro(s, str(cid), DE_LA_LISTA, "t") == (
                LA_DEL_CONCEPTO
            )
            assert _factura_del_concepto_del_libro(s, "999999", DE_LA_LISTA, "t") == ""
            assert _factura_del_concepto_del_libro(s, "no-es-un-numero", DE_LA_LISTA, "t") == ""
            # La glosa del libro oculta no cuenta (`concepto_de_la_glosa_del_libro`).
            s.get(GlosaRecord, gid).estado = "DUPLICADA_OCULTA"
            s.commit()
            assert _factura_del_concepto_del_libro(s, str(cid), DE_LA_LISTA, "t") == ""
        finally:
            s.close()

    def test_un_concepto_sin_factura_no_da_factura(self, libro):
        from app.api.routers.analizar import _factura_del_concepto_del_libro
        from app.database import SessionLocal

        _gid, cid = libro(factura="N/A")
        s = SessionLocal()
        try:
            assert _factura_del_concepto_del_libro(s, str(cid), DE_LA_LISTA, "t") == ""
        finally:
            s.close()

    def test_si_el_numero_es_de_dos_facturas_no_se_adivina(
        self, client, monkeypatch, tmp_path, libro
    ):
        _servidor(monkeypatch, tmp_path, [LA_DE_LA_FILA])
        libro()
        libro(factura=OTRA_FACTURA)
        _resp, fechas = _analizar(client, monkeypatch, FILA_DEL_DGH)
        assert _facturas(fechas) <= {"", None}, fechas

    def test_si_el_codigo_no_es_el_del_concepto_no_se_toma(
        self, client, monkeypatch, tmp_path, libro
    ):
        _servidor(monkeypatch, tmp_path, [LA_DE_LA_FILA])
        libro(codigo="SO3401")
        _resp, fechas = _analizar(client, monkeypatch, FILA_DEL_DGH)
        assert _facturas(fechas) <= {"", None}, fechas

    def test_sin_el_concepto_guardado_queda_como_antes(self, client, monkeypatch, tmp_path):
        _servidor(monkeypatch, tmp_path, [LA_DE_LA_FILA])
        _resp, fechas = _analizar(client, monkeypatch, FILA_DEL_DGH)
        assert _facturas(fechas) <= {"", None}, fechas

    def test_la_factura_del_texto_manda(self, client, monkeypatch, tmp_path, libro):
        """Si la fila nombra su factura, esa es la que vale, como siempre: el concepto
        solo llena el vacío."""
        _servidor(monkeypatch, tmp_path, [LA_DE_LA_FILA])
        libro(factura=OTRA_FACTURA)
        texto = f"TA0201\t{OID}\t{LA_DEL_CONCEPTO}\tTARIFAS"
        _resp, fechas = _analizar(client, monkeypatch, texto)
        assert (LA_DEL_CONCEPTO, FECHA_DE_LA_FILA) in fechas, fechas
        assert OTRA_FACTURA not in _facturas(fechas), fechas

    def test_con_la_factura_en_el_campo_no_se_mira_el_concepto(
        self, client, monkeypatch, tmp_path, libro
    ):
        from app.api.routers import analizar as ruta

        _servidor(monkeypatch, tmp_path, [LA_DE_LA_FILA])
        libro(factura=OTRA_FACTURA)
        monkeypatch.setattr(
            ruta,
            "_factura_del_concepto_del_libro",
            lambda *a, **k: pytest.fail("con la factura en el campo no se busca el concepto"),
        )
        _resp, fechas = _analizar(client, monkeypatch, FILA_DEL_DGH, numero_factura=LA_DEL_CONCEPTO)
        assert (LA_DEL_CONCEPTO, FECHA_DE_LA_FILA) in fechas, fechas

    def test_el_indice_se_calienta_tambien_para_la_factura_del_concepto(
        self, client, monkeypatch, tmp_path, libro
    ):
        """Si estaba frío, la primera pregunta lo reconstruía en el único hilo del motor
        y la página se caía (14-10-2026). La fila del DGH no trae un número que el
        rescate del texto busque: la espera la pide la factura del concepto."""
        import app.services.soportes_autodiscovery_service as sas

        indice = _servidor(monkeypatch, tmp_path, [LA_DE_LA_FILA])
        libro()
        eventos: list = []

        async def _caliente(al_esperar=None):
            eventos.append("caliente")

        def _el_indice():
            eventos.append("indice")
            return indice

        monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _caliente)
        monkeypatch.setattr(sas, "get_indexer", _el_indice)
        _analizar(client, monkeypatch, FILA_DEL_DGH)
        # Se le pregunta al índice por la factura del concepto, y antes se calentó.
        assert "indice" in eventos and eventos[0] == "caliente", eventos

    def test_sin_concepto_ni_factura_no_se_espera_el_indice(self, client, monkeypatch, tmp_path):
        import app.services.soportes_autodiscovery_service as sas

        _servidor(monkeypatch, tmp_path, [LA_DE_LA_FILA])
        esperas: list = []

        async def _caliente(al_esperar=None):
            esperas.append(1)

        monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _caliente)
        _analizar(client, monkeypatch, FILA_DEL_DGH)
        assert esperas == []
