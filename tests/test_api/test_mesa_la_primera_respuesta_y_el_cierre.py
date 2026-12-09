"""La mesa de conciliación, al final de la cadena (17-11-2026, paso 11).

Yesid, 17-11-2026: «ya lo fusione, sigamos con lo que falta». Al pasar la
factura de prueba por la mesa salieron dos cosas:

1. **«Nuestro dictamen» de una glosa ratificada no traía argumentos.** Al
   llegar la ratificación el escrito de la glosa pasa a ser el texto fijo
   («se mantiene la respuesta dada…»). La respuesta de la glosa inicial, que
   es la que trae los argumentos, la guarda ahora la importación en el
   historial de versiones, y el panel del renglón la muestra.
2. **Se podía cerrar la mesa con un renglón que reparte de más** (lo aceptado
   y lo levantado suman más que lo que entró a la mesa) sin que nada lo
   dijera. Repartir de más se permite mientras se negocia; al cerrar, se avisa.
3. **La mesa no hallaba la glosa del motor** cuando su código estaba solo en
   los conceptos, que es como queda la glosa que llega por el libro de Cartera
   y se contesta con la flecha de «Analizar». Decía «esta glosa no está en el
   historial del motor» de una glosa que sí estaba, con su dictamen.
"""

from __future__ import annotations

from app.models.db import ConceptoGlosaRecord, DictamenVersionRecord, GlosaRecord
from app.services import recepcion_service as rs
from tests.test_api.test_mesa_conciliacion import (  # noqa: F401 — fixtures
    _abrir,
    _eps,
    _lista,
    cliente,
    db,
)

DE_RATIFICADA = (
    "<div><b>RESPUESTA A GLOSA RATIFICADA</b> ESE HUS NO ACEPTA GLOSA RATIFICADA; "
    "SE MANTIENE LA RESPUESTA DADA EN TRÁMITE DE LA GLOSA INICIAL.</div>"
)
PRIMERA_RESPUESTA = (
    "<div>LA ESE HUS NO ACEPTA LA GLOSA: EL VALOR FACTURADO ES LA TARIFA PACTADA EN EL "
    "CONTRATO VIGENTE. SE SOLICITA EL LEVANTAMIENTO.</div>"
)
NOTA = "Respuesta a la glosa inicial, guardada al llegar la ratificación."


def _ratificada(db, dictamen=DE_RATIFICADA):  # noqa: F811
    g = GlosaRecord(
        eps="COOSALUD",
        factura="HUS0000542497",
        codigo_glosa="TA0201",
        valor_objetado=6685,
        estado="RATIFICADA",
        workflow_state="RATIFICADA",
        etapa="RESPUESTA A GLOSA",
        etapa_recepcion="RATIFICADA",
        dictamen=dictamen,
    )
    db.add(g)
    db.commit()
    return g


def _con_su_primera_respuesta(db, g, html=PRIMERA_RESPUESTA):  # noqa: F811
    db.add(
        DictamenVersionRecord(
            glosa_id=g.id,
            dictamen_html=html,
            accion=rs.ACCION_ANTES_DE_RATIFICAR,
            mensaje_refinar=NOTA,
            autor_email=rs.AUTOR_DE_LA_IMPORTACION,
        )
    )
    db.commit()


def _detalle(cliente):  # noqa: F811
    m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()
    return cliente.get(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}").json()


class TestLaPrimeraRespuestaEnLaMesa:
    def test_el_renglon_trae_la_respuesta_que_se_dio_a_la_glosa_inicial(self, cliente, db):  # noqa: F811
        g = _ratificada(db)
        _con_su_primera_respuesta(db, g)

        glosa = _detalle(cliente)["glosa"]

        assert "SE MANTIENE LA RESPUESTA DADA" in glosa["dictamen"]
        assert glosa["respuesta_inicial"]["dictamen"] == PRIMERA_RESPUESTA
        assert glosa["respuesta_inicial"]["nota"] == NOTA
        assert glosa["respuesta_inicial"]["guardada_en"]

    def test_una_ratificada_de_antes_no_trae_nada_y_no_falla(self, cliente, db):  # noqa: F811
        """Sin la versión guardada no se inventa una respuesta."""
        _ratificada(db)

        glosa = _detalle(cliente)["glosa"]

        assert glosa["dictamen"] and glosa["respuesta_inicial"] is None

    def test_si_es_el_mismo_escrito_de_hoy_no_se_repite(self, cliente, db):  # noqa: F811
        """El gestor restauró la primera respuesta desde el historial."""
        g = _ratificada(db, dictamen=PRIMERA_RESPUESTA)
        _con_su_primera_respuesta(db, g)

        assert _detalle(cliente)["glosa"]["respuesta_inicial"] is None

    def test_si_hay_varias_se_muestra_la_ultima(self, cliente, db):  # noqa: F811
        g = _ratificada(db)
        _con_su_primera_respuesta(db, g, "<div>PRIMERA VERSION DE LA RESPUESTA</div>")
        _con_su_primera_respuesta(db, g, "<div>LA QUE SE RADICO</div>")

        r = _detalle(cliente)["glosa"]["respuesta_inicial"]

        assert r["dictamen"] == "<div>LA QUE SE RADICO</div>"

    def test_otra_clase_de_version_no_cuenta_como_la_primera_respuesta(self, cliente, db):  # noqa: F811
        g = _ratificada(db)
        db.add(
            DictamenVersionRecord(
                glosa_id=g.id,
                dictamen_html=PRIMERA_RESPUESTA,
                accion="REFINAR",
                autor_email="gestor@hus.gov.co",
            )
        )
        db.commit()

        assert _detalle(cliente)["glosa"]["respuesta_inicial"] is None

    def test_una_version_vacia_no_se_muestra(self, cliente, db):  # noqa: F811
        g = _ratificada(db)
        _con_su_primera_respuesta(db, g, "<div>  </div>")

        assert _detalle(cliente)["glosa"]["respuesta_inicial"] is None


class TestElResumenDiceLosQueRepartenDeMas:
    def _una(self, cliente):  # noqa: F811
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()
        return m, m["lineas"][0]["id"]

    def test_la_mesa_recien_abierta_no_tiene_ninguno(self, cliente):  # noqa: F811
        m, _ = self._una(cliente)
        assert m["resumen"]["de_mas"] == 0

    def test_cuenta_el_renglon_que_reparte_mas_de_lo_que_entro(self, cliente):  # noqa: F811
        m, lid = self._una(cliente)
        r = cliente.patch(
            f"/conciliaciones/mesa/{m['id']}/linea/{lid}", json={"acepta_ips": "9.000"}
        )
        assert r.status_code == 200, r.text
        assert r.json()["pendiente"] < 0
        assert r.json()["resumen"]["de_mas"] == 1
        # No es «sin decidir»: son dos cuentas distintas.
        assert r.json()["resumen"]["sin_repartir"] == 0

    def test_el_que_cuadra_no_cuenta(self, cliente):  # noqa: F811
        m, lid = self._una(cliente)
        r = cliente.patch(
            f"/conciliaciones/mesa/{m['id']}/linea/{lid}", json={"acepta_ips": "6.685"}
        )
        assert r.json()["resumen"]["de_mas"] == 0

    def test_se_puede_cerrar_igual_y_el_resumen_lo_sigue_diciendo(self, cliente):  # noqa: F811
        """Cerrar no se bloquea (hay actas que quedan así a propósito para una
        segunda sesión): el aviso es de la pantalla, antes de cerrar."""
        m, lid = self._una(cliente)
        cliente.patch(f"/conciliaciones/mesa/{m['id']}/linea/{lid}", json={"acepta_ips": "9.000"})
        assert cliente.post(f"/conciliaciones/mesa/{m['id']}/cerrar").status_code == 200
        cerrada = cliente.get(f"/conciliaciones/mesa/{m['id']}").json()
        assert cerrada["estado"] == "CERRADA" and cerrada["resumen"]["de_mas"] == 1


def _glosa_del_libro(db, factura="HUS0000542497", codigo="TA0201", **campos):  # noqa: F811
    """Como la deja la importación del libro: la glosa sin código propio y el
    código en su concepto."""
    datos = dict(
        eps="COOSALUD",
        factura=factura,
        codigo_glosa=None,
        valor_objetado=6685,
        estado="RESPONDIDA",
        workflow_state="RESPONDIDA",
        etapa="RESPUESTA A GLOSA",
        dictamen="<div>ESE HUS NO ACEPTA LA GLOSA: LA TARIFA ES LA PACTADA</div>",
    )
    g = GlosaRecord(**(datos | campos))
    db.add(g)
    db.commit()
    db.add(
        ConceptoGlosaRecord(
            glosa_id=g.id, factura=factura, codigo_glosa=codigo, valor_objetado=6685
        )
    )
    db.commit()
    return g


class TestElRenglonSeEnlazaPorLosConceptosDeLaGlosa:
    def test_la_glosa_que_guarda_el_codigo_en_sus_conceptos_se_enlaza(self, cliente, db):  # noqa: F811
        g = _glosa_del_libro(db)

        d = _detalle(cliente)

        assert d["glosa_id"] == g.id
        assert "LA TARIFA ES LA PACTADA" in d["glosa"]["dictamen"]
        assert "nota" not in d  # ya no dice «no está en el historial del motor»

    def test_si_otra_glosa_lleva_el_codigo_en_ella_misma_manda_esa(self, cliente, db):  # noqa: F811
        """Como hasta hoy: el código de la glosa misma va primero."""
        con_codigo_propio = GlosaRecord(
            eps="COOSALUD",
            factura="HUS0000542497",
            codigo_glosa="TA0201",
            valor_objetado=6685,
            estado="RESPONDIDA",
            dictamen="<div>LA DE SIEMPRE</div>",
        )
        db.add(con_codigo_propio)
        db.commit()
        _glosa_del_libro(db)  # más nueva, con el código en su concepto

        assert _detalle(cliente)["glosa_id"] == con_codigo_propio.id

    def test_el_concepto_con_otro_codigo_no_enlaza(self, cliente, db):  # noqa: F811
        _glosa_del_libro(db, codigo="TA0301")

        d = _detalle(cliente)

        assert d["glosa_id"] is None and "no está en el historial del motor" in d["nota"]

    def test_la_glosa_de_la_factura_vecina_no_enlaza(self, cliente, db):  # noqa: F811
        """La 542497 no es la 5424970, aunque una contenga a la otra."""
        _glosa_del_libro(db, factura="HUS0005424970")

        assert _detalle(cliente)["glosa_id"] is None

    def test_un_concepto_sin_su_glosa_no_enlaza(self, cliente, db):  # noqa: F811
        db.add(ConceptoGlosaRecord(glosa_id=77, factura="HUS0000542497", codigo_glosa="TA0201"))
        db.commit()

        assert _detalle(cliente)["glosa_id"] is None

    def test_la_sugerencia_no_usa_lo_aceptado_de_la_glosa_entera(self, cliente, db):  # noqa: F811
        """Lo aceptado y el estado son de la glosa entera: con el renglón
        enlazado por un concepto no se sabe a cuál concepto le tocan. La
        sugerencia «desde el trámite» sigue saliendo solo cuando el código es
        el de la glosa misma."""
        _glosa_del_libro(db, estado="ACEPTADA", valor_aceptado=6685)
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()

        s = cliente.get(f"/conciliaciones/mesa/{m['id']}/sugerencias").json()
        sugerencia = s[str(m["lineas"][0]["id"])]

        assert sugerencia["accion"] != "ACEPTAR"
        assert not any("YA ACEPTÓ" in r for r in sugerencia["razones"])

    def test_con_el_codigo_en_la_glosa_la_sugerencia_sigue_como_antes(self, cliente, db):  # noqa: F811
        db.add(
            GlosaRecord(
                eps="COOSALUD",
                factura="HUS0000542497",
                codigo_glosa="TA0201",
                valor_objetado=6685,
                valor_aceptado=6685,
                estado="ACEPTADA",
                dictamen="<div>SE ACEPTA</div>",
            )
        )
        db.commit()
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()

        s = cliente.get(f"/conciliaciones/mesa/{m['id']}/sugerencias").json()
        sugerencia = s[str(m["lineas"][0]["id"])]

        # Cambió a propósito el 09-12-2026 (P-260, G-73: «de acuerdo con la propuesta»):
        # la mesa ya no sugiere «Aceptar»; dice «Revisar», y lo aceptado en el trámite
        # va como dato aparte. Lo que esta prueba cuida sigue igual: con el código en la
        # glosa, la sugerencia sale «desde el trámite» (al revés del caso de arriba).
        assert sugerencia["accion"] == "REVISAR"
        assert any("YA ACEPTÓ" in r for r in sugerencia["razones"])
