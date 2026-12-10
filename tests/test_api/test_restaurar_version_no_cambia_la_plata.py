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

Séptima revisión en contra (20-10-2026): en la aceptación total solo se
comparaba el código. Con el mismo RE9702, la CREAR de «Aceptar 100 %» por
$804.000 se restauraba sobre la base de $80.400 aceptados (el texto corregido
y vuelto a analizar), y el Excel del DGH salía con $80.400 y «ESE HUS ACEPTA LA
GLOSA AU0601 POR $ 804.000». Ahora en la total se compara también lo aceptado
del papel, y en la parcial, además, lo objetado.

Corre el motor de verdad con la IA reemplazada por un texto fijo (el arnés de
test_revision_b_plata.py).
"""

from __future__ import annotations

import re

import pytest

from app.models.db import DictamenVersionRecord, GlosaRecord
from app.services.plata_de_la_version import codigo_de_respuesta_del_papel
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    FACTURA,
    _analizar,
    client,
    db_session,
    llamadas_ia,
)
from tests.test_api.test_revision_f_reimportar_recepcion import (  # noqa: F401 — fixture
    auto_respondedor,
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


def _version_mas_vieja(db_session, gid: int, accion: str) -> DictamenVersionRecord:  # noqa: F811
    fila = (
        db_session.query(DictamenVersionRecord)
        .filter(DictamenVersionRecord.glosa_id == gid, DictamenVersionRecord.accion == accion)
        .order_by(DictamenVersionRecord.id.asc())
        .first()
    )
    assert fila, f"no se guardó la versión {accion}"
    return fila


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

    # Séptima revisión en contra (20-10-2026): en la aceptación total solo se
    # comparaba el código. Con el mismo RE9702, un papel que acepta $804.000 se
    # restauraba sobre una base de $80.400 aceptados.
    def test_total_que_acepta_otra_cifra_por_el_anti_duplicado(self, client, db_session):  # noqa: F811
        """El camino del revisor: «Aceptar 100 %» con $804.000, el gestor corrige
        el texto a $80.400 y vuelve a analizar con «Aceptar 100 %». El
        anti-duplicado reutiliza la fila (ACEPTADA, $80.400, RE9702) y guarda la
        CREAR v2. Restaurar la CREAR v1 dejaba en el Excel del DGH «ESE HUS
        ACEPTA LA GLOSA AU0601 POR $ 804.000» con $80.400 aceptados."""
        texto = "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - Valor objetado: $ {} - SIN AUTORIZACION"
        r = _analizar(client, modo_respuesta="aceptar_total", tabla_excel=texto.format("804.000"))
        assert r.status_code == 200, r.text
        r = _analizar(client, modo_respuesta="aceptar_total", tabla_excel=texto.format("80.400"))
        assert r.status_code == 200, r.text
        g = _la_glosa(db_session)
        antes = _foto(db_session, g)
        assert antes[1:4] == ("ACEPTADA", 80_400, "RE9702")
        primera = _version_mas_vieja(db_session, g.id, "CREAR")
        assert "POR $ 804.000" in _plano(primera.dictamen_html)
        versiones_antes = _cuantas_versiones(db_session, g.id)

        r = _restaurar(client, g.id, primera.id)
        assert r.status_code == 409, r.text
        detalle = r.json()["detail"]
        assert "$804.000" in detalle and "$80.400" in detalle
        assert "Re-analizar" in detalle
        assert _foto(db_session, g) == antes
        assert "804.000" not in _plano(g.dictamen)
        assert _cuantas_versiones(db_session, g.id) == versiones_antes

    def test_total_con_lo_objetado_corregido_y_re_analizar(self, client, db_session):  # noqa: F811
        """Lo mismo por «Re-analizar»: lo objetado se corrige en la base a $80.400
        y se re-analiza con «Aceptar 100 %». La CREAR de $804.000 no vuelve."""
        assert _analizar(client, modo_respuesta="aceptar_total").status_code == 200
        g = _la_glosa(db_session)
        g.valor_objetado = 80_400
        db_session.commit()
        r = _reanalizar(client, g.id, modo_respuesta="aceptar_total")
        assert r.status_code == 200, r.text
        antes = _foto(db_session, g)
        assert antes[1:4] == ("ACEPTADA", 80_400, "RE9702")
        crear = _version(db_session, g.id, "CREAR")

        r = _restaurar(client, g.id, crear.id)
        assert r.status_code == 409, r.text
        assert "$804.000" in r.json()["detail"]
        assert _foto(db_session, g) == antes

    def test_parcial_con_otro_objetado(self, client, db_session):  # noqa: F811
        """Parcial de $100.000 de $804.000; lo objetado se corrige a $500.000 y se
        re-analiza con la misma parcial. Lo aceptado es igual, pero la CREAR dice
        «DEL VALOR TOTAL OBJETADO ($804.000) … LA DIFERENCIA DE $704.000 NO ES
        ACEPTADA», y la base tiene $500.000 objetados."""
        r = _analizar(client, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=100_000)
        assert r.status_code == 200, r.text
        g = _la_glosa(db_session)
        g.valor_objetado = 500_000
        db_session.commit()
        r = _reanalizar(
            client, g.id, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=100_000
        )
        assert r.status_code == 200, r.text
        db_session.refresh(g)
        assert (g.valor_objetado, g.valor_aceptado, g.codigo_respuesta) == (
            500_000,
            100_000,
            "RE9801",
        )
        antes = _foto(db_session, g)
        crear = _version(db_session, g.id, "CREAR")
        assert "DEL VALOR TOTAL OBJETADO ($804.000)" in _plano(crear.dictamen_html)

        r = _restaurar(client, g.id, crear.id)
        assert r.status_code == 409, r.text
        detalle = r.json()["detail"]
        assert "$804.000" in detalle and "$500.000" in detalle
        assert _foto(db_session, g) == antes

        # La del re-análisis sí dice $500.000 (en la celda del cuadro, porque el
        # papel de `_construir_dictamen_aceptacion` no trae «DEL VALOR TOTAL
        # OBJETADO»): esa vuelve.
        reanalisis = _version(db_session, g.id, "REANALIZAR")
        g.dictamen = "<div>papel cambiado a mano</div>" + reanalisis.dictamen_html
        db_session.commit()
        r = _restaurar(client, g.id, reanalisis.id)
        assert r.status_code == 200, r.text
        assert _foto(db_session, g)[1:] == antes[1:]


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
            valor_objetado=804_000,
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
        """Sin código guardado y sin escrito vigente con cuadro, el Excel del DGH
        pone RE9901 (`exportar_dgh.codigo_respuesta_efectivo`): esa es la plata
        de hoy. Con escrito vigente, ver `TestImportadaSinCodigoGuardado`."""
        from app.services.plata_de_la_version import por_que_no_se_restaura

        hoy = self._glosa(codigo_respuesta=None)
        assert por_que_no_se_restaura(hoy, self._cuadro("RE9901")) is None
        assert por_que_no_se_restaura(hoy, self._cuadro("RE9702"))

    # ── Séptima revisión en contra (20-10-2026): la aceptación total ────────
    def test_la_total_se_lee_de_la_frase_del_texto_fijo(self):
        """`glosa_service.generar_texto_aceptacion_total`: «ESE HUS ACEPTA LA
        GLOSA AU0601 POR $ 804.000»."""
        from app.services.plata_de_la_version import lo_aceptado_de_la_total

        papel = self._cuadro(
            "RE9702",
            "ESE HUS ACEPTA LA GLOSA AU0601 POR $ 804.000, RECONOCIENDO LA OBJECIÓN",
        )
        assert lo_aceptado_de_la_total(papel) == 804_000

    def test_la_total_se_lee_de_la_frase_de_analizar(self):
        """`analizar._construir_dictamen_aceptacion`: «ESE HUS ACEPTA GLOSA TOTAL
        POR VALOR DE <strong>$80.400</strong>». Manda la frase, no el cuadro."""
        from app.services.plata_de_la_version import lo_aceptado_de_la_total

        papel = self._cuadro(
            "RE9702",
            "ESE HUS ACEPTA GLOSA TOTAL POR VALOR DE <strong>$80.400</strong>, CORRESPONDIENTE",
        )
        assert lo_aceptado_de_la_total(papel) == 80_400

    def test_la_total_sin_frase_se_lee_del_cuadro(self):
        """Si la frase no trae la cifra («POR EL VALOR INDICADO EN EL
        EXPEDIENTE»), vale la celda VALOR OBJETADO del cuadro."""
        from app.services.plata_de_la_version import lo_aceptado_de_la_total

        papel = self._cuadro(
            "RE9702", "ESE HUS ACEPTA LA GLOSA AU0601 POR EL VALOR INDICADO EN EL EXPEDIENTE"
        )
        assert lo_aceptado_de_la_total(papel) == 804_000

    def test_la_total_con_dos_cifras_distintas_no_se_lee(self):
        from app.services.plata_de_la_version import lo_aceptado_de_la_total

        papel = self._cuadro(
            "RE9702",
            "ESE HUS ACEPTA LA GLOSA AU0601 POR $ 804.000. ESE HUS ACEPTA GLOSA TOTAL "
            "POR VALOR DE $80.400",
        )
        assert lo_aceptado_de_la_total(papel) is None

    def test_la_total_con_otra_cifra_no_se_restaura(self):
        from app.services.plata_de_la_version import por_que_no_se_restaura

        papel = self._cuadro("RE9702", "ESE HUS ACEPTA LA GLOSA AU0601 POR $ 804.000")
        hoy = self._glosa(
            estado="ACEPTADA",
            valor_objetado=80_400,
            valor_aceptado=80_400,
            codigo_respuesta="RE9702",
        )
        motivo = por_que_no_se_restaura(hoy, papel)
        assert motivo and "$804.000" in motivo and "$80.400" in motivo
        assert "otra plata" in motivo

    def test_la_total_con_la_misma_cifra_se_restaura(self):
        from app.services.plata_de_la_version import por_que_no_se_restaura

        papel = self._cuadro("RE9702", "ESE HUS ACEPTA LA GLOSA AU0601 POR $ 804.000")
        hoy = self._glosa(
            estado="ACEPTADA",
            valor_objetado=804_000,
            valor_aceptado=804_000,
            codigo_respuesta="RE9702",
        )
        assert por_que_no_se_restaura(hoy, papel) is None

    def test_la_total_sin_cifra_legible_no_se_restaura(self):
        """Lado seguro: sin frase con cifra y con la celda del cuadro ilegible
        («$ 1.234,567.00» mezcla las dos formas de escribir), no se compara."""
        from app.services.plata_de_la_version import por_que_no_se_restaura

        papel = (
            "<table><tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th>"
            "<th>CÓDIGO RESPUESTA</th></tr><tr><td>AU0601</td><td>$ 1.234,567.00</td>"
            "<td><b>RE9702</b></td></tr></table><div>ESE HUS ACEPTA LA GLOSA.</div>"
        )
        hoy = self._glosa(
            estado="ACEPTADA", valor_objetado=1_234, valor_aceptado=1_234, codigo_respuesta="RE9702"
        )
        motivo = por_que_no_se_restaura(hoy, papel)
        assert motivo and "no se puede comprobar" in motivo

    def test_la_parcial_con_otro_objetado_no_se_restaura(self):
        """Lo aceptado es el mismo ($100.000), pero el papel dice «DEL VALOR
        TOTAL OBJETADO ($804.000)» y la base tiene $500.000 objetados."""
        from app.services.plata_de_la_version import por_que_no_se_restaura

        papel = self._cuadro(
            "RE9801",
            "DEL VALOR TOTAL OBJETADO ($804.000), SE RECONOCE COMO PROCEDENTE LA SUMA DE "
            "$100.000, SOBRE LA CUAL. LA DIFERENCIA DE $704.000 NO ES ACEPTADA, POR LAS",
        )
        hoy = self._glosa(
            estado="PARCIALMENTE_ACEPTADA",
            valor_objetado=500_000,
            valor_aceptado=100_000,
            codigo_respuesta="RE9801",
        )
        motivo = por_que_no_se_restaura(hoy, papel)
        assert motivo and "$804.000" in motivo and "$500.000" in motivo

    def test_la_parcial_sin_la_frase_del_total_usa_el_cuadro(self):
        """El papel de `_construir_dictamen_aceptacion` no dice «DEL VALOR TOTAL
        OBJETADO»: lo objetado sale de la celda del cuadro."""
        from app.services.plata_de_la_version import lo_objetado_de_la_version

        papel = self._cuadro("RE9801", "ESE HUS ACEPTA GLOSA PARCIAL POR VALOR DE $100.000")
        assert lo_objetado_de_la_version(papel) == 804_000


class TestMismaPlataPorElPapelDeAnalizar:
    def test_total_re_analizada_que_dice_lo_de_hoy(self, client, db_session):  # noqa: F811
        """Con lo objetado corregido a $80.400, «Re-analizar» con «Aceptar 100 %»
        arma el papel con `_construir_dictamen_aceptacion` («ACEPTA GLOSA TOTAL
        POR VALOR DE $80.400»). Esa versión sí dice la plata de hoy y vuelve."""
        assert _analizar(client, modo_respuesta="aceptar_total").status_code == 200
        g = _la_glosa(db_session)
        g.valor_objetado = 80_400
        db_session.commit()
        assert _reanalizar(client, g.id, modo_respuesta="aceptar_total").status_code == 200
        reanalisis = _version(db_session, g.id, "REANALIZAR")
        assert "ACEPTA GLOSA TOTAL POR VALOR DE $80.400" in _plano(reanalisis.dictamen_html)
        g.dictamen = "<div>papel cambiado a mano</div>" + reanalisis.dictamen_html
        db_session.commit()
        antes = _foto(db_session, g)

        r = _restaurar(client, g.id, reanalisis.id)
        assert r.status_code == 200, r.text
        despues = _foto(db_session, g)
        assert despues[0] == reanalisis.dictamen_html
        assert despues[1:] == antes[1:]


# ── Séptima revisión en contra, frente «versiones» (20-10-2026) ────────────
@pytest.fixture
def refinar_fijo(monkeypatch):
    """«Refinar» con la IA reemplazada: devuelve el texto que diga la prueba."""
    from app.services.glosa_service import GlosaService

    salida = {"texto": "LA ESE HUS DEJA CONSTANCIA DEL RECIBO. TEXTO REFINADO."}

    async def _refinar(self, dictamen_actual_html, mensaje_usuario, eps="", codigo=""):
        return salida["texto"]

    monkeypatch.setattr(GlosaService, "refinar_dictamen", _refinar)
    return salida


def _refinar(client, gid: int, mensaje: str = "más corto"):  # noqa: F811
    r = client.post(f"/glosas/{gid}/refinar", json={"mensaje": mensaje, "guardar": True})
    assert r.status_code == 200, r.text


# Los tres textos con que el motor contesta la glosa informativa de $0
# (`reglas_casos_fno.glosa_es_informativa_cero`).
INFORMATIVAS = [
    "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - VALOR GLOSADO $0 - SIN AUTORIZACION",
    "SO0101 - SOPORTES - CUPS 890201 - VALOR GLOSADO: 0 - VALOR ACEPTADO 500.000",
    "FA2702 - FACTURACION - CUPS 890201 - VALOR OBJETADO $ 0 - YA COBRADO",
]


def _la_informativa(client, db_session, texto: str) -> GlosaRecord:  # noqa: F811
    """/analizar con la glosa informativa: el papel que escribe el motor de verdad."""
    r = _analizar(client, tabla_excel=texto)
    assert r.status_code == 200, r.text
    g = _la_glosa(db_session)
    db_session.refresh(g)
    assert (g.estado, g.valor_objetado, g.valor_aceptado, g.codigo_respuesta) == (
        "RESPONDIDA",
        0,
        0,
        "RE9701",
    )
    return g


class TestLaInformativaDeCeroPesos:
    """La glosa informativa de $0 (RE9701, texto fijo). Hallazgo de la séptima
    revisión en contra: el cuadro del motor dice «VALOR EN EL EXPEDIENTE» (no
    «$ 0.00» desde el 24-08) y el párrafo no trae «ESE HUS ACEPTA LA GLOSA X POR
    $X», así que no había cifra que leer y «Restaurar» salía 409 siempre. La
    prueba de antes usaba un papel armado a mano con «$ 0.00» que el motor ya no
    escribe (mandamiento 12): estas usan el papel que escribe /analizar."""

    @pytest.mark.parametrize("texto", INFORMATIVAS)
    def test_la_informativa_de_cero_pesos_se_restaura(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        refinar_fijo,
        texto,
    ):
        g = _la_informativa(client, db_session, texto)
        crear = _version(db_session, g.id, "CREAR")
        plano = _plano(crear.dictamen_html)
        # El papel real: la celda sin cifra y las frases fijas del motor.
        assert "VALOR EN EL EXPEDIENTE RE9701" in plano
        assert "$ 0.00" not in plano
        assert "EL VALOR GLOSADO ES $0" in plano
        _refinar(client, g.id)
        antes = _foto(db_session, g)
        assert antes[0] != crear.dictamen_html

        r = _restaurar(client, g.id, crear.id)
        assert r.status_code == 200, r.text
        despues = _foto(db_session, g)
        assert despues[0] == crear.dictamen_html, "el papel no se restauró"
        assert despues[1:] == antes[1:], "restaurar cambió la plata"

    def test_una_refinar_vieja_de_la_informativa_se_restaura(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        refinar_fijo,
    ):
        """«Refinar» cambia el párrafo («EL VALOR GLOSADO ES $0» ya no está),
        pero el cuadro sigue diciendo «GLOSA INFORMATIVA - VALOR GLOSADO $0»."""
        g = _la_informativa(client, db_session, INFORMATIVAS[0])
        _refinar(client, g.id)
        primera = _version(db_session, g.id, "REFINAR")
        assert "EL VALOR GLOSADO ES $0" not in _plano(primera.dictamen_html)
        assert "GLOSA INFORMATIVA - VALOR GLOSADO $0" in _plano(primera.dictamen_html)
        refinar_fijo["texto"] = "SEGUNDA VERSIÓN DEL TEXTO."
        _refinar(client, g.id, "otra cosa")
        antes = _foto(db_session, g)

        r = _restaurar(client, g.id, primera.id)
        assert r.status_code == 200, r.text
        despues = _foto(db_session, g)
        assert despues[0] == primera.dictamen_html
        assert despues[1:] == antes[1:]

    def test_la_informativa_sobre_una_defensa_no_se_restaura(self, client, db_session):  # noqa: F811
        """Otra plata, por el camino de verdad: el gestor corrige el texto a
        $804.000 y vuelve a analizar (el anti-duplicado reutiliza la fila, que
        queda RE9901 con $804.000 objetados). La CREAR informativa no vuelve."""
        g = _la_informativa(client, db_session, INFORMATIVAS[0])
        r = _analizar(client)
        assert r.status_code == 200, r.text
        db_session.refresh(g)
        antes = _foto(db_session, g)
        assert antes[1:4] == ("RESPONDIDA", 0, "RE9901")
        assert g.valor_objetado == 804_000
        informativa = _version_mas_vieja(db_session, g.id, "CREAR")
        assert "RE9701" in _plano(informativa.dictamen_html)
        versiones_antes = _cuantas_versiones(db_session, g.id)

        r = _restaurar(client, g.id, informativa.id)
        assert r.status_code == 409, r.text
        assert "RE9701" in r.json()["detail"] and "RE9901" in r.json()["detail"]
        assert _foto(db_session, g) == antes
        assert _cuantas_versiones(db_session, g.id) == versiones_antes

    def test_la_informativa_con_otro_objetado_no_se_restaura(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        refinar_fijo,
    ):
        """El papel dice «VALOR GLOSADO $0» y la base, con el mismo RE9701 y $0
        aceptados, tiene $804.000 objetados: no es la misma plata."""
        g = _la_informativa(client, db_session, INFORMATIVAS[0])
        crear = _version(db_session, g.id, "CREAR")
        _refinar(client, g.id)
        g.valor_objetado = 804_000
        db_session.commit()
        antes = _foto(db_session, g)

        r = _restaurar(client, g.id, crear.id)
        assert r.status_code == 409, r.text
        detalle = r.json()["detail"]
        assert "$804.000" in detalle and "informativa" in detalle
        assert _foto(db_session, g) == antes

    def test_la_informativa_con_cifra_distinta_o_ilegible_no_se_lee(self, client, db_session):  # noqa: F811
        """Lado seguro, sobre el papel real: si la celda VALOR OBJETADO trae una
        cifra que no es $0, o una que no se puede leer, no se adivina. Y un
        RE9701 sin las frases fijas de la informativa no se lee como $0 por la
        celda sola: «VALOR EN EL EXPEDIENTE» quiere decir «sin cifra»."""
        from app.services.plata_de_la_version import (
            lo_aceptado_de_la_total,
            por_que_no_se_restaura,
        )

        g = _la_informativa(client, db_session, INFORMATIVAS[0])
        papel = _version(db_session, g.id, "CREAR").dictamen_html
        assert lo_aceptado_de_la_total(papel, "RE9701") == 0
        celda = ">VALOR EN EL EXPEDIENTE<"
        assert celda in papel
        for otra in (">$ 50.000<", ">$ 1.234,567.00<"):
            raro = papel.replace(celda, otra)
            assert lo_aceptado_de_la_total(raro, "RE9701") is None, otra
            motivo = por_que_no_se_restaura(g, raro)
            assert motivo and "no se puede comprobar" in motivo, otra
        sin_frases = papel.replace("VALOR GLOSADO $0", "SIN VALOR").replace(
            "EL VALOR GLOSADO ES $0", "SIN VALOR"
        )
        assert lo_aceptado_de_la_total(sin_frases, "RE9701") is None
        motivo = por_que_no_se_restaura(g, sin_frases)
        assert motivo and "no se puede comprobar" in motivo
        # La aceptación total (RE9702) sigue como antes: la celda sin cifra no
        # es $0.
        re9702 = papel.replace("<b>RE9701</b>", "<b>RE9702</b>")
        assert lo_aceptado_de_la_total(re9702, "RE9702") is None


# ── La glosa importada que contestó la IA de la importación ────────────────
TA_FACTURA = "HUS0000549079"
TA_OBS = "TA0801 LA TARIFA NO CORRESPONDE AL CONTRATO (890201-CONSULTA) $50.000"


def _recepcion_ta() -> bytes:
    """Un archivo de recepción con una sola glosa TA0801 de $50.000."""
    import io

    from openpyxl import Workbook

    from tests.test_services.test_reimportar_repara_el_texto_de_la_glosa import (
        COLS_CONCEPTOS,
        COLS_RECEPCION,
    )

    wb = Workbook()
    h1 = wb.active
    h1.title = "INICIAL"
    h1.append(COLS_RECEPCION)
    h1.append(
        [
            "YESID PEREZ",
            "16/09/2026",
            "28/08/2026",
            "08/09/2026",
            "08/09/2026",
            "C240031 - COOSALUD ENTIDAD PROMOTORA DE SALUD",
            TA_FACTURA,
            "191683",
            50_000,
            "06/10/2026",
            "Administrativo",
        ]
    )
    h2 = wb.create_sheet("i")
    h2.append(COLS_CONCEPTOS)
    h2.append(
        [
            TA_FACTURA,
            "191683",
            "TA0801",
            "1478202",
            "La tarifa cobrada no corresponde a la pactada",
            "890201",
            "CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL",
            50_000,
            "731101 - CONSULTA EXTERNA",
            TA_OBS,
        ]
    )
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _la_importada(db_session, auto_respondedor) -> GlosaRecord:  # noqa: F811
    """Importa la recepción y la contesta la IA de la importación
    (`auto_responder_service.procesar_glosa_id`), como en el PC."""
    from app.services.recepcion_service import RecepcionService

    RecepcionService(db_session).procesar_excel(_recepcion_ta())
    db_session.expire_all()
    g = db_session.query(GlosaRecord).filter(GlosaRecord.factura == TA_FACTURA).one()
    (res,) = auto_respondedor([g.id])
    assert res["estado"] == "RESPONDIDA", res
    db_session.expire_all()
    g = db_session.query(GlosaRecord).filter(GlosaRecord.factura == TA_FACTURA).one()
    return g


class TestImportadaSinCodigoGuardado:
    """Séptima revisión en contra (media). La IA de la importación
    (`_ejecutar_ia_y_persistir`) guarda el papel y no el código de respuesta:
    el papel dice RE9602 y el Excel del DGH pone el RE9901 de relleno
    (`codigo_respuesta_efectivo`; DGH-18 y la pregunta P-07 siguen abiertas, y
    eso no se toca acá). El freno comparaba la versión con ese relleno, así que
    restaurar una REFINAR con el mismo RE9602 del papel salía 409 siempre.
    Ahora, sin código guardado, se compara con el código del escrito vigente."""

    def test_la_refinar_de_una_importada_se_restaura(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        auto_respondedor,  # noqa: F811
        refinar_fijo,
    ):
        from app.services.exportar_dgh import codigo_respuesta_efectivo

        g = _la_importada(db_session, auto_respondedor)
        assert g.codigo_respuesta is None
        assert codigo_de_respuesta_del_papel(g.dictamen) == "RE9602"
        assert codigo_respuesta_efectivo(g) == "RE9901"
        _refinar(client, g.id)
        primera = _version(db_session, g.id, "REFINAR")
        assert codigo_de_respuesta_del_papel(primera.dictamen_html) == "RE9602"
        refinar_fijo["texto"] = "SEGUNDA VERSIÓN DEL TEXTO."
        _refinar(client, g.id, "otra cosa")
        antes = _foto(db_session, g)

        r = _restaurar(client, g.id, primera.id)
        assert r.status_code == 200, r.text
        despues = _foto(db_session, g)
        assert despues[0] == primera.dictamen_html
        assert despues[1:] == antes[1:], "restaurar cambió la plata"
        # El código no se guarda al restaurar: lo que va al DGH sigue igual.
        assert g.codigo_respuesta is None
        assert codigo_respuesta_efectivo(g) == "RE9901"

    def test_con_el_codigo_guardado_manda_el_guardado(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        auto_respondedor,  # noqa: F811
        refinar_fijo,
    ):
        """Después el gestor la re-analiza con «Aceptar 100 %» (RE9702 guardado,
        $50.000): la REFINAR de la defensa RE9602 ya no vuelve."""
        g = _la_importada(db_session, auto_respondedor)
        _refinar(client, g.id)
        defensa = _version(db_session, g.id, "REFINAR")
        r = client.post(
            f"/glosas/{g.id}/reanalizar",
            json={"tono": "conciliador", "modo_respuesta": "aceptar_total"},
        )
        assert r.status_code == 200, r.text
        antes = _foto(db_session, g)
        assert antes[1:4] == ("ACEPTADA", 50_000, "RE9702")

        r = _restaurar(client, g.id, defensa.id)
        assert r.status_code == 409, r.text
        detalle = r.json()["detail"]
        assert "RE9602" in detalle and "RE9702" in detalle
        assert _foto(db_session, g) == antes

    def test_sin_codigo_guardado_otra_plata_no_se_restaura(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        auto_respondedor,  # noqa: F811
    ):
        """Sin código guardado, una versión con otro código que el del escrito
        vigente no vuelve, aunque sea el RE9901 del relleno: restaurarla
        cambiaría el código que dice el escrito. Y una aceptación con plata
        sobre la base en $0 tampoco."""
        from app.services.plata_de_la_version import por_que_no_se_restaura

        g = _la_importada(db_session, auto_respondedor)
        papel = g.dictamen
        assert codigo_de_respuesta_del_papel(papel) == "RE9602"
        for otro in ("RE9901", "RE9502"):
            motivo = por_que_no_se_restaura(g, papel.replace("<b>RE9602</b>", f"<b>{otro}</b>"))
            assert motivo and otro in motivo and "RE9602" in motivo, otro
            assert "no tiene código de respuesta guardado" in motivo
        acepta = papel.replace("<b>RE9602</b>", "<b>RE9702</b>")
        motivo = por_que_no_se_restaura(g, acepta)
        assert motivo and "RE9702" in motivo

    def test_sin_codigo_y_sin_cuadro_vigente_vale_el_del_excel(
        self,
        db_session,  # noqa: F811
        auto_respondedor,  # noqa: F811
    ):
        """Si el escrito vigente no trae cuadro con código (el letrero de la
        importación, por ejemplo), se compara con el código del Excel del DGH,
        como antes."""
        from app.services.plata_de_la_version import por_que_no_se_restaura

        g = _la_importada(db_session, auto_respondedor)
        papel = g.dictamen
        g.dictamen = "<p>Pendiente de análisis</p>"
        assert por_que_no_se_restaura(g, papel)
        assert por_que_no_se_restaura(g, papel.replace("<b>RE9602</b>", "<b>RE9901</b>")) is None


class TestLaDefensaTambienCuadra:
    """P-91 (Yesid, 09-12-2026, G-73: «Frenarlo también: la cifra defendida tiene que
    cuadrar»). Una versión que defendía $804.000 se restauraba aunque la glosa hoy
    tuviera $80.400 objetados: en una defensa se comparaba solo el código."""

    _cuadro = staticmethod(TestLoQueDiceElPapel._cuadro)
    _glosa = staticmethod(TestLoQueDiceElPapel._glosa)

    def test_otra_cifra_defendida_no_se_restaura_y_lo_dice(self):
        from app.services.plata_de_la_version import por_que_no_se_restaura

        hoy = self._glosa(valor_objetado=80_400)
        motivo = por_que_no_se_restaura(hoy, self._cuadro("RE9901"))
        assert motivo and motivo.startswith("No se restauró")
        assert "defiende $804.000 objetados" in motivo and "$80.400 objetados" in motivo
        assert "dejaría un escrito que dice otra plata" in motivo

    def test_la_misma_cifra_defendida_se_restaura(self):
        from app.services.plata_de_la_version import por_que_no_se_restaura

        assert por_que_no_se_restaura(self._glosa(), self._cuadro("RE9901")) is None

    def test_un_papel_sin_la_cifra_se_compara_por_el_codigo_como_antes(self):
        from app.services.plata_de_la_version import por_que_no_se_restaura

        sin_cifra = self._cuadro("RE9901").replace("$804.000", "VALOR EN EL EXPEDIENTE")
        assert por_que_no_se_restaura(self._glosa(valor_objetado=80_400), sin_cifra) is None

    def test_sin_objetado_hoy_no_hay_con_que_comparar(self):
        from app.services.plata_de_la_version import por_que_no_se_restaura

        assert por_que_no_se_restaura(self._glosa(valor_objetado=0), self._cuadro("RE9901")) is None
