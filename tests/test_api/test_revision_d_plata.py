"""La plata de «Re-analizar»: cuarta revisión en contra (19/20-10-2026).

Dos defectos que confirmó la cuarta revisión de los arreglos de plata (MP-08).
Se arreglan con datos y validaciones, sin redes nuevas que reescriban el papel.
Las reglas las propuso Claude:

1. «Re-analizar» con «Aceptar» guardaba lo aceptado y dejaba lo objetado en $0:
   el clon de una glosa (botón «📋 Clonar») queda con objetado $0 y el texto
   copiado, y al aceptarlo la fila quedaba ACEPTADA con $804.000 aceptados y $0
   objetados, y así salía en el Excel del DGH. Ahora el freno y lo que se
   guarda usan la MISMA cifra (`glosas._objetado_de_la_glosa`): la guardada en
   la fila si es mayor que $0 y, sin ella, la que lee el motor del texto
   (`analizar.objetado_del_texto`). Cuando la fila estaba en $0 y la cifra sale
   del texto, se escribe en la fila, como lo hace el anti-duplicado de
   /analizar. Si la fila ya tiene un objetado guardado y el texto dice otro,
   manda el guardado (no se cambia plata en silencio): con él se frena y con
   él se decide la plata.
2. «Re-analizar» negaba «Aceptar» con «No se pudo leer el valor objetado» en
   glosas cuyo objetado sí lee el motor (el renglón pegado de Excel de GL-4961),
   porque leía con `_extraer_valores_glosa` y no con el lector del motor. Y el
   422 mandaba «Corríjalo en la glosa», que no tiene pantalla: ahora usa el
   texto de `analizar.SIN_OBJETADO_LEGIBLE`.

Usa el mismo arnés de `test_revision_b_plata.py`: el motor de verdad, con la IA
reemplazada por un texto fijo.
"""

from __future__ import annotations

import re

import pytest

from app.models.db import GlosaRecord
from tests.test_api import test_revision_b_plata as _b
from tests.test_api.test_revision_b_plata import TEXTO, TEXTO_SIN_CIFRA, _guardada
from tests.test_services.test_las_corridas_gl4961_a_gl4966 import GL4961

# Los fixtures del arnés de la segunda revisión.
db_session = _b.db_session
llamadas_ia = _b.llamadas_ia
client = _b.client

OTRA_FACTURA = "HUS0000538276"


def _plata(db_session, g):
    db_session.refresh(g)
    return (
        g.estado,
        float(g.valor_objetado or 0),
        float(g.valor_aceptado or 0),
        g.codigo_respuesta,
    )


def _reanalizar(client, g, **pedido):
    return client.post(f"/glosas/{g.id}/reanalizar", json={"tono": "conciliador", **pedido})


def _clon(client, db_session):
    original = _guardada(db_session)
    r = client.post(f"/glosas/{original.id}/clonar")
    assert r.status_code == 200, r.text
    clon = db_session.get(GlosaRecord, r.json()["id_nueva"])
    assert (clon.estado, float(clon.valor_objetado or 0)) == ("BORRADOR", 0.0)
    assert clon.texto_glosa_original == TEXTO
    return clon


def _texto_del_papel(html):
    texto = re.sub(r"<[^>]+>", " ", html or "")
    return re.sub(r"\s+", " ", texto).upper()


def _fila_dgh(db_session, g):
    from app.services.exportar_dgh import generar_filas_dgh

    db_session.refresh(g)
    filas = generar_filas_dgh(db_session, [g])
    assert len(filas) == 1
    return filas[0]["ListadoConceptos.ValorObjecion"], filas[0]["VALOR ACEPTADO"]


# ── 1. Lo objetado se guarda con la misma cifra con que se decide ──────────
class TestElClonAceptadoGuardaLoObjetado:
    def test_clonar_y_aceptar_100(self, client, db_session):
        """Quedaba ('ACEPTADA', 0.0, 804000.0, 'RE9702') y el DGH con
        ValorObjecion 0 y VALOR ACEPTADO 804.000."""
        clon = _clon(client, db_session)
        r = _reanalizar(client, clon, modo_respuesta="aceptar_total")
        assert r.status_code == 200, r.text
        assert _plata(db_session, clon) == ("ACEPTADA", 804_000.0, 804_000.0, "RE9702")
        assert _fila_dgh(db_session, clon) == (804_000.0, 804_000.0)

    def test_clonar_y_aceptar_parcial(self, client, db_session):
        """Quedaba ('PARCIALMENTE_ACEPTADA', 0.0, 300000.0, 'RE9801')."""
        clon = _clon(client, db_session)
        r = _reanalizar(
            client, clon, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=300_000
        )
        assert r.status_code == 200, r.text
        assert _plata(db_session, clon) == ("PARCIALMENTE_ACEPTADA", 804_000.0, 300_000.0, "RE9801")
        assert _fila_dgh(db_session, clon) == (804_000.0, 300_000.0)

    def test_igual_que_por_analizar(self, client, db_session):
        """El mismo texto por /analizar con «Aceptar 100 %» ya guardaba los dos."""
        clon = _clon(client, db_session)
        assert _reanalizar(client, clon, modo_respuesta="aceptar_total").status_code == 200
        r = _b._analizar(
            client, tabla_excel=TEXTO, numero_factura=OTRA_FACTURA, modo_respuesta="aceptar_total"
        )
        assert r.status_code == 200, r.text
        nueva = db_session.query(GlosaRecord).filter(GlosaRecord.factura == OTRA_FACTURA).one()
        assert _plata(db_session, clon) == _plata(db_session, nueva)

    def test_defender_el_clon_tambien_guarda_lo_objetado(self, client, db_session):
        """Defender no acepta nada, pero la cifra que decide el estado queda en la
        fila, como en el anti-duplicado de /analizar."""
        clon = _clon(client, db_session)
        r = _reanalizar(client, clon, modo_respuesta="defender")
        assert r.status_code == 200, r.text
        estado, objetado, aceptado, _ = _plata(db_session, clon)
        assert (objetado, aceptado) == (804_000.0, 0.0)
        assert estado not in ("ACEPTADA", "PARCIALMENTE_ACEPTADA")

    def test_la_auditoria_previa_no_toca_la_plata(self, client, db_session):
        clon = _clon(client, db_session)
        r = _reanalizar(client, clon, modo_respuesta="auditoria_previa")
        assert r.status_code == 200, r.text
        assert _plata(db_session, clon) == ("BORRADOR", 0.0, 0.0, None)

    def test_sin_cifra_no_se_inventa_lo_objetado(self, client, db_session):
        """Una fila con lo aceptado guardado, objetado $0 y un texto sin cifra,
        re-analizada sin tocar la plata: lo objetado no se iguala a lo aceptado
        (`_decidir_estado_y_codigo` lo hace para el estado, no es una lectura)."""
        g = _guardada(
            db_session,
            codigo_glosa="SO5801",
            valor_objetado=0,
            valor_aceptado=40_000,
            cups_servicio=None,
            texto_glosa_original=TEXTO_SIN_CIFRA,
        )
        r = _reanalizar(client, g)
        assert r.status_code == 200, r.text
        db_session.refresh(g)
        assert float(g.valor_objetado or 0) == 0.0
        assert float(g.valor_aceptado or 0) == 40_000.0


class TestElGuardadoMandaSobreElTexto:
    """Con un objetado guardado mayor que $0 que no es el del texto, manda el
    guardado: con él se frena y con él se decide la plata. Antes el freno usaba
    el guardado y la plata la cifra del texto."""

    def _fila(self, db_session):
        return _guardada(
            db_session,
            codigo_glosa="TA0201",
            valor_objetado=40_000,
            cups_servicio="890351H",
            texto_glosa_original=GL4961,
        )

    def test_aceptar_100_acepta_lo_guardado(self, client, db_session):
        """Quedaba ('ACEPTADA', 40000.0, 175400.0, 'RE9702'): lo aceptado
        pasaba lo objetado."""
        g = self._fila(db_session)
        r = _reanalizar(client, g, modo_respuesta="aceptar_total")
        assert r.status_code == 200, r.text
        assert _plata(db_session, g) == ("ACEPTADA", 40_000.0, 40_000.0, "RE9702")
        assert _fila_dgh(db_session, g) == (40_000.0, 40_000.0)

    def test_aceptar_100_el_papel_dice_lo_guardado(self, client, db_session):
        """La plantilla del motor nombraba la cifra del texto («$ 175.400,00»)
        y la base y el DGH quedaban con $40.000."""
        g = self._fila(db_session)
        r = _reanalizar(client, g, modo_respuesta="aceptar_total")
        assert r.status_code == 200, r.text
        papel = _texto_del_papel(r.json()["dictamen"])
        assert "ACEPTA GLOSA TOTAL POR VALOR DE $40.000" in papel
        assert "175.400" not in papel
        db_session.refresh(g)
        assert _texto_del_papel(g.dictamen) == papel

    def test_sin_conflicto_queda_la_plantilla_del_motor(self, client, db_session):
        """Cuando la cifra guardada es la del texto, el papel de «Aceptar 100 %»
        sigue siendo la plantilla del motor (la decisión del 28-09)."""
        g = self._fila(db_session)
        g.valor_objetado = 175_400
        db_session.commit()
        r = _reanalizar(client, g, modo_respuesta="aceptar_total")
        assert r.status_code == 200, r.text
        papel = _texto_del_papel(r.json()["dictamen"])
        assert "ACEPTA GLOSA TOTAL POR VALOR DE" not in papel
        assert "175.400" in papel
        assert _plata(db_session, g) == ("ACEPTADA", 175_400.0, 175_400.0, "RE9702")

    def test_parcial_de_mas_se_niega_con_lo_guardado(self, client, db_session, llamadas_ia):
        g = self._fila(db_session)
        r = _reanalizar(client, g, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=100_000)
        assert r.status_code == 422, r.text
        assert llamadas_ia == []
        assert _plata(db_session, g) == ("RESPONDIDA", 40_000.0, 0.0, None)

    def test_parcial_dentro_de_lo_guardado(self, client, db_session):
        g = self._fila(db_session)
        r = _reanalizar(client, g, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=10_000)
        assert r.status_code == 200, r.text
        assert _plata(db_session, g) == ("PARCIALMENTE_ACEPTADA", 40_000.0, 10_000.0, "RE9801")


# ── 2. El objetado se lee con el lector del motor, como en /analizar ───────
class TestElLectorDelMotor:
    def _fila_en_cero(self, db_session):
        return _guardada(
            db_session,
            codigo_glosa="TA0201",
            valor_objetado=0,
            cups_servicio="890351H",
            texto_glosa_original=GL4961,
        )

    def test_parcial_de_gl4961(self, client, db_session):
        """Daba 422 «No se pudo leer el valor objetado… Corríjalo en la glosa»."""
        g = self._fila_en_cero(db_session)
        r = _reanalizar(client, g, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=100_000)
        assert r.status_code == 200, r.text
        assert _plata(db_session, g) == ("PARCIALMENTE_ACEPTADA", 175_400.0, 100_000.0, "RE9801")

    def test_igual_que_por_analizar(self, client, db_session):
        g = self._fila_en_cero(db_session)
        r = _reanalizar(client, g, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=100_000)
        assert r.status_code == 200, r.text
        r = _b._analizar(
            client,
            tabla_excel=GL4961,
            numero_factura=OTRA_FACTURA,
            modo_respuesta="aceptar_parcial",
            valor_aceptado_parcial=100_000,
        )
        assert r.status_code == 200, r.text
        nueva = db_session.query(GlosaRecord).filter(GlosaRecord.factura == OTRA_FACTURA).one()
        assert _plata(db_session, nueva) == (
            "PARCIALMENTE_ACEPTADA",
            175_400.0,
            100_000.0,
            "RE9801",
        )
        assert _plata(db_session, g) == _plata(db_session, nueva)

    def test_aceptar_100_de_gl4961(self, client, db_session):
        g = self._fila_en_cero(db_session)
        r = _reanalizar(client, g, modo_respuesta="aceptar_total")
        assert r.status_code == 200, r.text
        assert _plata(db_session, g) == ("ACEPTADA", 175_400.0, 175_400.0, "RE9702")

    @pytest.mark.parametrize(
        "pedido",
        [
            {"modo_respuesta": "aceptar_total"},
            {"modo_respuesta": "aceptar_parcial", "valor_aceptado_parcial": 50_000},
        ],
        ids=["total", "parcial"],
    )
    def test_sin_cifra_dice_lo_mismo_que_analizar(self, client, db_session, llamadas_ia, pedido):
        """El 422 no manda a «corregirlo en la glosa», que no tiene pantalla."""
        from app.api.routers.analizar import SIN_OBJETADO_LEGIBLE

        g = _guardada(
            db_session,
            codigo_glosa="SO5801",
            valor_objetado=0,
            cups_servicio=None,
            texto_glosa_original=TEXTO_SIN_CIFRA,
        )
        r = _reanalizar(client, g, **pedido)
        assert r.status_code == 422, r.text
        assert r.json()["detail"] == SIN_OBJETADO_LEGIBLE
        assert llamadas_ia == []
        assert _plata(db_session, g) == ("RESPONDIDA", 0.0, 0.0, None)
