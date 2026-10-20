"""«📜 Versiones → Restaurar esta versión» no cambia la plata (sexta revisión, 20-10-2026).

Hallazgo 4 de la sexta revisión en contra (frente «versiones», severidad alta).
Restaurar copiaba el papel de una versión vieja sin mirar la plata. Con la
glosa AU0601 de $804.000 de la HUS0000538275:

1. «Defender» → RESPONDIDA, $0, RE9901 (se guarda la versión CREAR).
2. Re-analizar con «Aceptar 100 %» → ACEPTADA, $804.000, RE9702 (versión
   REANALIZAR).
3. Restaurar la versión CREAR: el papel volvía a decir «RE9901 … LA ESE HUS NO
   ACEPTA LA GLOSA … SE SOLICITA EL LEVANTAMIENTO TOTAL», con la base en
   ACEPTADA, $804.000 y RE9702. El Excel del DGH salía con RE9702, $804.000
   aceptados y la observación que dice que no se acepta. Con la nota crédito
   NC-77, igual. Y al revés (aceptación restaurada sobre una defensa), el papel
   aceptaba $804.000 con la base en $0 y RE9901.

La versión solo guarda el papel (`DictamenVersionRecord.dictamen_html`), no la
plata de ese momento. La regla (la propuso Claude, bajo MP-08): se restaura
solo si el papel de la versión dice la misma plata que la glosa hoy, es decir,
el mismo código de respuesta del cuadro y, en una parcial (RE9801), la misma
cifra aceptada escrita por el motor. Si no, 409 con un mensaje que dice las
dos platas y remite a «Re-analizar», y no se toca nada. Con la misma plata se
restaura como antes, también con nota crédito (solo cambia el papel).

Corre el motor de verdad con la IA reemplazada por un texto fijo (el arnés de
test_revision_b_plata.py).
"""

from __future__ import annotations

import re

from app.models.db import DictamenVersionRecord, GlosaRecord
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    FACTURA,
    _analizar,
    client,
    db_session,
    llamadas_ia,
)


def _plano(html: str | None) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip().upper()


def _reanalizar(client, gid: int, **campos):  # noqa: F811
    cuerpo = {"tono": "conciliador"}
    cuerpo.update(campos)
    return client.post(f"/glosas/{gid}/reanalizar", json=cuerpo)


def _la_glosa(db_session) -> GlosaRecord:  # noqa: F811
    return db_session.query(GlosaRecord).filter(GlosaRecord.factura == FACTURA).one()


def _version(db_session, gid: int, accion: str) -> DictamenVersionRecord:  # noqa: F811
    filas = (
        db_session.query(DictamenVersionRecord)
        .filter(DictamenVersionRecord.glosa_id == gid, DictamenVersionRecord.accion == accion)
        .order_by(DictamenVersionRecord.id.desc())
        .all()
    )
    assert filas, f"no se guardó la versión {accion}"
    return filas[0]


def _cuantas_versiones(db_session, gid: int) -> int:  # noqa: F811
    return (
        db_session.query(DictamenVersionRecord)
        .filter(DictamenVersionRecord.glosa_id == gid)
        .count()
    )


def _foto(db_session, g: GlosaRecord) -> tuple:  # noqa: F811
    db_session.refresh(g)
    return (
        g.dictamen,
        g.estado,
        g.valor_aceptado,
        g.codigo_respuesta,
        g.numero_nota_credito,
        g.valor_nota_credito,
        g.decision_eps,
    )


def _restaurar(client, gid: int, vid: int):  # noqa: F811
    return client.post(f"/glosas/{gid}/versiones/{vid}/restaurar")


# ── Plata distinta: 409 y no se toca nada ──────────────────────────────────
class TestPlataDistintaNoSeRestaura:
    def test_defensa_sobre_una_aceptada(self, client, db_session):  # noqa: F811
        """El escenario del hallazgo: la versión CREAR (RE9901) sobre la glosa
        aceptada al 100 % (RE9702, $804.000)."""
        assert _analizar(client, modo_respuesta="defender").status_code == 200
        g = _la_glosa(db_session)
        r = _reanalizar(client, g.id, modo_respuesta="aceptar_total")
        assert r.status_code == 200, r.text
        antes = _foto(db_session, g)
        assert antes[1:4] == ("ACEPTADA", 804_000, "RE9702")
        crear = _version(db_session, g.id, "CREAR")
        versiones_antes = _cuantas_versiones(db_session, g.id)

        r = _restaurar(client, g.id, crear.id)
        assert r.status_code == 409, r.text
        detalle = r.json()["detail"]
        assert "RE9901" in detalle and "RE9702" in detalle
        assert "$804.000" in detalle
        assert "Re-analizar" in detalle
        assert "no se cambió nada" in detalle.lower()

        assert _foto(db_session, g) == antes, "el papel, el estado o el código cambiaron"
        assert "NO ACEPTA" not in _plano(g.dictamen)
        assert _cuantas_versiones(db_session, g.id) == versiones_antes, (
            "se guardaron versiones de una restauración que no se hizo"
        )

    def test_aceptacion_sobre_una_defensa(self, client, db_session):  # noqa: F811
        """El inverso: la versión CREAR de «Aceptar 100 %» sobre la glosa que hoy
        se defiende (RESPONDIDA, $0, RE9901)."""
        assert _analizar(client, modo_respuesta="aceptar_total").status_code == 200
        g = _la_glosa(db_session)
        r = _reanalizar(client, g.id, modo_respuesta="defender", valor_aceptado="0")
        assert r.status_code == 200, r.text
        antes = _foto(db_session, g)
        assert antes[1:4] == ("RESPONDIDA", 0, "RE9901")
        crear = _version(db_session, g.id, "CREAR")
        assert "RE9702" in _plano(crear.dictamen_html)

        r = _restaurar(client, g.id, crear.id)
        assert r.status_code == 409, r.text
        detalle = r.json()["detail"]
        assert "RE9702" in detalle and "RE9901" in detalle
        assert "Re-analizar" in detalle
        assert _foto(db_session, g) == antes

    def test_con_nota_credito_y_plata_distinta(self, client, db_session):  # noqa: F811
        """Aceptada al 100 % con la nota NC-77: la defensa vieja tampoco vuelve."""
        assert _analizar(client, modo_respuesta="defender").status_code == 200
        g = _la_glosa(db_session)
        assert _reanalizar(client, g.id, modo_respuesta="aceptar_total").status_code == 200
        r = client.patch(f"/glosas/{g.id}/nota-credito", json={"numero_nota": "NC-77"})
        assert r.status_code == 200, r.text
        antes = _foto(db_session, g)
        assert antes[4] == "NC-77"
        crear = _version(db_session, g.id, "CREAR")

        r = _restaurar(client, g.id, crear.id)
        assert r.status_code == 409, r.text
        assert "NC-77" in r.json()["detail"]
        assert _foto(db_session, g) == antes

    def test_parcial_con_otra_cifra(self, client, db_session):  # noqa: F811
        """Parcial de $100.000, re-analizada a parcial de $300.000: la versión de
        los $100.000 dice otra plata con el mismo código RE9801."""
        r = _analizar(client, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=100_000)
        assert r.status_code == 200, r.text
        g = _la_glosa(db_session)
        r = _reanalizar(
            client, g.id, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=300_000
        )
        assert r.status_code == 200, r.text
        antes = _foto(db_session, g)
        assert antes[2:4] == (300_000, "RE9801")
        crear = _version(db_session, g.id, "CREAR")

        r = _restaurar(client, g.id, crear.id)
        assert r.status_code == 409, r.text
        detalle = r.json()["detail"]
        assert "$100.000" in detalle and "$300.000" in detalle
        assert _foto(db_session, g) == antes


# ── Misma plata: se restaura como siempre ──────────────────────────────────
class TestMismaPlataSeRestaura:
    def test_defensa_sobre_defensa(self, client, db_session):  # noqa: F811
        assert _analizar(client, modo_respuesta="defender").status_code == 200
        g = _la_glosa(db_session)
        crear = _version(db_session, g.id, "CREAR")
        g.dictamen = crear.dictamen_html.replace("123 VIGENTE", "123 VIGENTE (OTRO TEXTO)")
        db_session.commit()
        antes = _foto(db_session, g)

        r = _restaurar(client, g.id, crear.id)
        assert r.status_code == 200, r.text
        despues = _foto(db_session, g)
        assert despues[0] == crear.dictamen_html, "el papel no se restauró"
        assert despues[1:] == antes[1:], "restaurar cambió la plata"
        assert _version(db_session, g.id, "RESTAURAR").dictamen_html == crear.dictamen_html
        assert _version(db_session, g.id, "SNAPSHOT_PRE_RESTAURAR").dictamen_html == antes[0]

    def test_con_nota_credito_y_la_misma_plata(self, client, db_session):  # noqa: F811
        """Aceptada al 100 % dos veces y con la nota NC-77: la primera vuelve
        (con nota solo cambia el papel, MP-08) y la nota no se toca."""
        assert _analizar(client, modo_respuesta="aceptar_total").status_code == 200
        g = _la_glosa(db_session)
        crear = _version(db_session, g.id, "CREAR")
        r = client.patch(f"/glosas/{g.id}/nota-credito", json={"numero_nota": "NC-77"})
        assert r.status_code == 200, r.text
        g.dictamen = "<div>papel cambiado a mano</div>" + (crear.dictamen_html or "")
        db_session.commit()
        antes = _foto(db_session, g)
        assert antes[1:5] == ("ACEPTADA", 804_000, "RE9702", "NC-77")

        r = _restaurar(client, g.id, crear.id)
        assert r.status_code == 200, r.text
        despues = _foto(db_session, g)
        assert despues[0] == crear.dictamen_html
        assert despues[1:] == antes[1:]

    def test_parcial_con_la_misma_cifra(self, client, db_session):  # noqa: F811
        r = _analizar(client, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=100_000)
        assert r.status_code == 200, r.text
        g = _la_glosa(db_session)
        crear = _version(db_session, g.id, "CREAR")
        r = _reanalizar(
            client, g.id, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=100_000
        )
        assert r.status_code == 200, r.text
        antes = _foto(db_session, g)
        assert antes[2:4] == (100_000, "RE9801")

        r = _restaurar(client, g.id, crear.id)
        assert r.status_code == 200, r.text
        despues = _foto(db_session, g)
        assert despues[0] == crear.dictamen_html
        assert despues[1:] == antes[1:]


# ── La lectura del papel, sin el servidor ──────────────────────────────────
class TestLoQueDiceElPapel:
    """Los casos borde de `plata_de_la_version` con papeles armados a mano."""

    @staticmethod
    def _cuadro(codigo: str, cuerpo: str = "") -> str:
        return (
            "<table><tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th>"
            "<th>CÓDIGO RESPUESTA</th></tr><tr><td>AU0601</td><td>$804.000</td>"
            f"<td><b>{codigo}</b><br><span>descripción</span></td></tr></table>"
            f"<div>{cuerpo}</div>"
        )

    @staticmethod
    def _glosa(**campos) -> GlosaRecord:
        base = dict(
            estado="RESPONDIDA",
            valor_aceptado=0,
            codigo_respuesta="RE9901",
            numero_nota_credito=None,
        )
        base.update(campos)
        return GlosaRecord(**base)

    def test_el_codigo_sale_del_cuadro_no_del_argumento(self):
        from app.services.plata_de_la_version import codigo_de_respuesta_del_papel

        papel = "<p>EN OTRO CASO SE RESPONDIÓ RE9702.</p>" + self._cuadro("RE9901")
        assert codigo_de_respuesta_del_papel(papel) == "RE9901"

    def test_sin_cuadro_no_hay_codigo(self):
        from app.services.plata_de_la_version import codigo_de_respuesta_del_papel

        assert codigo_de_respuesta_del_papel("<p>SE SOLICITA EL LEVANTAMIENTO</p>") is None
        assert codigo_de_respuesta_del_papel("") is None
        assert codigo_de_respuesta_del_papel(None) is None

    def test_la_parcial_sin_cifra_legible_no_se_restaura(self):
        """Lado seguro: una RE9801 cuyo valor aceptado no se puede leer en las
        frases del motor no se da por igual a la de hoy."""
        from app.services.plata_de_la_version import por_que_no_se_restaura

        papel = self._cuadro("RE9801", "SE ACEPTA UNA PARTE DE LA GLOSA.")
        hoy = self._glosa(
            estado="PARCIALMENTE_ACEPTADA", valor_aceptado=80_000, codigo_respuesta="RE9801"
        )
        motivo = por_que_no_se_restaura(hoy, papel)
        assert motivo and "no se puede comprobar" in motivo

    def test_la_parcial_con_dos_cifras_distintas_no_se_restaura(self):
        from app.services.plata_de_la_version import por_que_no_se_restaura

        papel = self._cuadro(
            "RE9801",
            "ESE HUS ACEPTA GLOSA PARCIAL POR VALOR DE <strong>$80.000</strong>. "
            "SE RECONOCE COMO PROCEDENTE LA SUMA DE $90.000, SOBRE LA CUAL…",
        )
        hoy = self._glosa(
            estado="PARCIALMENTE_ACEPTADA", valor_aceptado=80_000, codigo_respuesta="RE9801"
        )
        assert por_que_no_se_restaura(hoy, papel)

    def test_la_parcial_con_centavos_cuadra_con_el_papel_redondeado(self):
        """El papel de la parcial escribe la cifra sin centavos ($40.660); la base
        guarda 40.659,50. Es la misma plata."""
        from app.services.plata_de_la_version import por_que_no_se_restaura

        papel = self._cuadro("RE9801", "SE RECONOCE COMO PROCEDENTE LA SUMA DE $40.660, SOBRE LA")
        hoy = self._glosa(
            estado="PARCIALMENTE_ACEPTADA", valor_aceptado=40_659.5, codigo_respuesta="RE9801"
        )
        assert por_que_no_se_restaura(hoy, papel) is None

    def test_la_parcial_con_la_cifra_neutralizada_se_lee_de_la_resta(self):
        """El papel real del motor (20-10-2026, AU0601 de $804.000 con $100.000
        aceptados): la limpieza de cifras cambió «LA SUMA DE $100.000» por «LA
        SUMA DE EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE». El mismo párrafo
        dice el total y la diferencia: lo aceptado es la resta."""
        from app.services.plata_de_la_version import lo_aceptado_de_la_parcial

        papel = self._cuadro(
            "RE9801",
            "ESE HUS ACEPTA PARCIALMENTE LA GLOSA AU0601. DEL VALOR TOTAL OBJETADO "
            "($804.000), SE RECONOCE COMO PROCEDENTE LA SUMA DE EL VALOR OBJETADO "
            "CONSIGNADO EN EL EXPEDIENTE, SOBRE LA CUAL SE EMITIRÁ LA CORRESPONDIENTE "
            "NOTA CRÉDITO. LA DIFERENCIA DE $704.000 NO ES ACEPTADA, POR LAS RAZONES "
            "QUE SE EXPONEN A CONTINUACIÓN. ESE HUS NO ACEPTA LA DIFERENCIA DE "
            "$704.000 DE LA GLOSA AU0601…",
        )
        assert lo_aceptado_de_la_parcial(papel) == 100_000

    def test_la_cifra_escrita_y_la_resta_que_difieren_por_redondeo_son_la_misma(self):
        """$40.659,50 aceptados de $804.000: el papel escribe $40.660 y la
        diferencia $763.340 (sin centavos). La resta da $40.660 y no hay pelea."""
        from app.services.plata_de_la_version import lo_aceptado_de_la_parcial

        papel = self._cuadro(
            "RE9801",
            "DEL VALOR TOTAL OBJETADO ($804.000), SE RECONOCE COMO PROCEDENTE LA SUMA "
            "DE $40.659. LA DIFERENCIA DE $763.340 NO ES ACEPTADA, POR LAS RAZONES",
        )
        assert lo_aceptado_de_la_parcial(papel) == 40_659

    def test_la_resta_que_no_cuadra_con_la_cifra_escrita_no_se_lee(self):
        from app.services.plata_de_la_version import lo_aceptado_de_la_parcial

        papel = self._cuadro(
            "RE9801",
            "DEL VALOR TOTAL OBJETADO ($804.000), SE RECONOCE COMO PROCEDENTE LA SUMA "
            "DE $100.000. LA DIFERENCIA DE $604.000 NO ES ACEPTADA, POR LAS RAZONES",
        )
        assert lo_aceptado_de_la_parcial(papel) is None

    def test_version_sin_codigo_no_se_restaura(self):
        from app.services.plata_de_la_version import por_que_no_se_restaura

        motivo = por_que_no_se_restaura(self._glosa(), "<p>UN TEXTO SIN CUADRO</p>")
        assert motivo and "no se puede comprobar" in motivo

    def test_sin_codigo_guardado_vale_el_del_excel_del_dgh(self):
        """Sin código guardado, el Excel del DGH pone RE9901
        (`exportar_dgh.codigo_respuesta_efectivo`): esa es la plata de hoy."""
        from app.services.plata_de_la_version import por_que_no_se_restaura

        hoy = self._glosa(codigo_respuesta=None)
        assert por_que_no_se_restaura(hoy, self._cuadro("RE9901")) is None
        assert por_que_no_se_restaura(hoy, self._cuadro("RE9702"))
