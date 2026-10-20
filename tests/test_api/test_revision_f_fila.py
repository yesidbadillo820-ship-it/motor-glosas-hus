"""Qué fila guardada reutiliza /analizar (sexta revisión en contra, 20-10-2026).

El anti-duplicado de /analizar reutiliza la glosa ya guardada en vez de crear
otra. La quinta revisión (df9bd89b) le agregó una segunda búsqueda: la fila
SIN factura con el mismo código, etapa, CUPS y texto, para que la factura por
confirmar (MP-07) no dejara la misma glosa dos veces. Dejó dos huecos:

2. (alta) Esa búsqueda no miraba si el texto nombraba una factura. Dos glosas
   distintas con el mismo texto de plantilla («SE GLOSA MAYOR VALOR COBRADO…»,
   sin factura, como GL-4961) quedaban en UNA fila, y la segunda le pisaba a la
   primera la plata, el estado, el código y la factura, y se quedaba con su
   radicado. Ahora la fila sin factura solo se reutiliza si el texto nombra
   UNA factura con la regla de MP-07 (`_facturas_candidatas`) y es la de este
   análisis (la del campo o la que está por confirmar). Si el texto no nombra
   ninguna, sale una fila nueva, como antes de df9bd89b.
3. (media) Con la factura por confirmar, la búsqueda solo miraba las filas sin
   factura: si la glosa ya estaba guardada CON esa factura y se volvía a pegar
   con el campo vacío, salía otra fila sin factura, y escribir la factura (lo
   que pide el aviso) ya no la juntaba. Ahora se busca primero la fila con esa
   factura, y conserva su factura. Las secuencias con el índice de verdad
   están en `test_revision_d_factura.py`.

Corre el motor de verdad, con la IA reemplazada por un texto fijo.
"""

from __future__ import annotations

from app.models.db import GlosaRecord
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)
from tests.test_api.test_revision_d_factura import AU0601, LA_DE_LA_FILA, LA_OTRA

# ── 2. La fila sin factura no se reutiliza si el texto no nombra ninguna ──

# Texto de plantilla, sin factura: dos glosas distintas pueden traerlo igual.
PLANTILLA = "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - Valor objetado: $ 804.000"
OTRA_FACTURA = "HUS0000538275"


def _post(client, **campos):  # noqa: F811
    datos = dict(
        eps="COOSALUD",
        etapa="RESPUESTA",
        valor_aceptado="0",
        tabla_excel=PLANTILLA,
        numero_factura="",
        modo_respuesta="defender",
    )
    datos.update(campos)
    r = client.post("/analizar", data=datos)
    assert r.status_code == 200, r.text
    return r.json()


def _filas(db_session):  # noqa: F811
    db_session.expire_all()
    return [
        (
            (g.factura or "").strip(),
            g.estado,
            g.valor_objetado,
            g.valor_aceptado,
            g.codigo_respuesta,
            g.numero_radicado,
        )
        for g in db_session.query(GlosaRecord).order_by(GlosaRecord.id)
    ]


LA_PRIMERA = ("", "ACEPTADA", 804_000, 804_000, "RE9702", "RAD-A")


class TestLaPlantillaSinFacturaNoJuntaDosGlosas:
    def test_v1_la_segunda_con_su_factura_no_pisa_la_primera(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
    ):
        """Antes: una sola fila, ya con la factura de la segunda, RESPONDIDA,
        $0 y RE9901, con el radicado de la primera."""
        a = _post(client, modo_respuesta="aceptar_total", numero_radicado="RAD-A")
        assert _filas(db_session) == [LA_PRIMERA]
        b = _post(client, numero_factura=OTRA_FACTURA)
        assert b["glosa_id"] != a["glosa_id"]
        filas = _filas(db_session)
        assert filas[0] == LA_PRIMERA
        assert len(filas) == 2
        assert filas[1][0] == OTRA_FACTURA
        assert filas[1][5] in (None, "")

    def test_v2_dos_sin_factura_quedan_en_dos_filas(self, client, db_session):  # noqa: F811
        """Antes: los dos análisis devolvían el mismo glosa_id y quedaba una
        sola fila, RESPONDIDA con RE9901."""
        a = _post(client, modo_respuesta="aceptar_total", numero_radicado="RAD-A")
        b = _post(client)
        assert b["glosa_id"] != a["glosa_id"]
        filas = _filas(db_session)
        assert filas[0] == LA_PRIMERA
        assert len(filas) == 2
        assert filas[1][1:5] == ("RESPONDIDA", 804_000, 0, "RE9901")

    def test_la_misma_fila_de_la_plantilla_con_su_factura_si_se_reutiliza(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
    ):
        """Control: con la factura en el campo, la búsqueda por factura de
        siempre sigue juntando la misma glosa."""
        a = _post(client, modo_respuesta="aceptar_total", numero_factura=OTRA_FACTURA)
        b = _post(client, modo_respuesta="aceptar_total", numero_factura=OTRA_FACTURA)
        assert b["glosa_id"] == a["glosa_id"]
        assert len(_filas(db_session)) == 1


class TestQueFilaSinFacturaSeReutiliza:
    """La regla, sin pasar por la IA."""

    TEXTO = f"{AU0601} - REVISADA LA FACTURA {LA_DE_LA_FILA}"

    @staticmethod
    def _sin_factura(db_session, texto, **campos):  # noqa: F811
        base = dict(
            eps="NUEVA EPS",
            codigo_glosa="AU0601",
            valor_objetado=1_840_000,
            valor_aceptado=0,
            etapa="INICIAL",
            estado="RESPONDIDA",
            dictamen="<div>papel</div>",
            factura="",
            cups_servicio=LA_OTRA,
            texto_glosa_original=texto,
        )
        base.update(campos)
        g = GlosaRecord(**base)
        db_session.add(g)
        db_session.commit()
        db_session.refresh(g)
        return g

    @staticmethod
    def _buscar(db_session, numero_factura, texto, por_confirmar=""):  # noqa: F811
        from app.api.routers.analizar import fila_que_se_puede_reutilizar

        return fila_que_se_puede_reutilizar(
            db_session,
            numero_factura,
            "AU0601",
            "INICIAL",
            LA_OTRA,
            texto=texto,
            factura_por_confirmar=por_confirmar,
        )

    def test_el_texto_que_no_nombra_factura_no_reutiliza(self, db_session):  # noqa: F811
        self._sin_factura(db_session, AU0601)
        assert self._buscar(db_session, "HUS0000538275", AU0601) is None
        assert self._buscar(db_session, "", AU0601) is None

    def test_la_factura_del_campo_que_el_texto_nombra_si(self, db_session):  # noqa: F811
        g = self._sin_factura(db_session, self.TEXTO)
        assert self._buscar(db_session, LA_DE_LA_FILA, self.TEXTO) is g
        # El mismo número con otra forma («HUS0000…») es la misma factura.
        assert self._buscar(db_session, f"HUS0000{LA_DE_LA_FILA}", self.TEXTO) is g

    def test_la_factura_del_campo_que_el_texto_no_nombra_no(self, db_session):  # noqa: F811
        self._sin_factura(db_session, self.TEXTO)
        assert self._buscar(db_session, "HUS0000538275", self.TEXTO) is None

    def test_la_por_confirmar_que_el_texto_nombra_si(self, db_session):  # noqa: F811
        g = self._sin_factura(db_session, self.TEXTO)
        assert self._buscar(db_session, "", self.TEXTO, por_confirmar=LA_DE_LA_FILA) is g

    def test_sin_ninguna_factura_en_el_analisis_no(self, db_session):  # noqa: F811
        """El texto nombra una factura, pero el servidor no la reconoció y el
        campo va vacío: este análisis no tiene factura con que comparar."""
        self._sin_factura(db_session, self.TEXTO)
        assert self._buscar(db_session, "", self.TEXTO) is None

    def test_el_texto_que_nombra_dos_facturas_no_se_adivina(self, db_session):  # noqa: F811
        texto = f"{AU0601} - FACTURA {LA_DE_LA_FILA} - VER FACTURA 600123"
        self._sin_factura(db_session, texto)
        assert self._buscar(db_session, LA_DE_LA_FILA, texto) is None
        assert self._buscar(db_session, "", texto, por_confirmar=LA_DE_LA_FILA) is None

    def test_la_por_confirmar_prefiere_la_fila_con_esa_factura(self, db_session):  # noqa: F811
        """Hallazgo 3: la fila que ya tiene la factura gana a la que no la
        tiene, aunque la guardada la tenga escrita con «HUS0000»."""
        con = self._sin_factura(db_session, self.TEXTO, factura=f"HUS0000{LA_DE_LA_FILA}")
        self._sin_factura(db_session, self.TEXTO)
        assert self._buscar(db_session, "", self.TEXTO, por_confirmar=LA_DE_LA_FILA) is con

    def test_la_por_confirmar_no_toma_la_fila_de_esa_factura_con_otro_texto(
        self,
        db_session,  # noqa: F811
    ):
        """La por confirmar puede ser la OTRA factura que nombra la entidad (en
        una FA2702, donde dice que ya se cobró): con otro texto, la fila de esa
        factura es otra glosa y no se le pisa la plata."""
        self._sin_factura(
            db_session,
            f"HUS0000{LA_DE_LA_FILA}\t{AU0601}",
            factura=f"HUS0000{LA_DE_LA_FILA}",
            estado="ACEPTADA",
            valor_aceptado=1_840_000,
            codigo_respuesta="RE9702",
        )
        assert self._buscar(db_session, "", self.TEXTO, por_confirmar=LA_DE_LA_FILA) is None

    def test_la_del_campo_con_otra_forma_y_el_mismo_texto_si(self, db_session):  # noqa: F811
        """La guardada dice «HUS0000547913» y el campo «547913», con el mismo
        texto: es la misma glosa, y la fila conserva cómo estaba escrita."""
        con = self._sin_factura(db_session, self.TEXTO, factura=f"HUS0000{LA_DE_LA_FILA}")
        assert self._buscar(db_session, LA_DE_LA_FILA, self.TEXTO) is con

    def test_la_por_confirmar_no_toma_otra_factura_que_termina_igual(
        self,
        db_session,  # noqa: F811
    ):
        self._sin_factura(db_session, self.TEXTO, factura=f"HUS1{LA_DE_LA_FILA}")
        assert self._buscar(db_session, "", self.TEXTO, por_confirmar=LA_DE_LA_FILA) is None
