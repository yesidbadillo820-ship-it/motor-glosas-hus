"""La plata de la partición por dosis no se guarda sola (novena revisión en
contra, 20-10-2026).

Es la glosa SO0102 de la prueba de estrés 4 del 01-09: meropenem «FACTURADO POR
18 DOSIS», $1.980.000 objetados, y el kardex prueba 15. El motor hace la cuenta
(`_particion_por_dosis`): $110.000 por dosis, se defienden $1.650.000 y se
aceptan $330.000, y fija RE9801 «ACEPTADA Y SUBSANADA PARCIALMENTE».

El papel aceptaba una parte, pero la base quedaba RESPONDIDA con $0 aceptados y
RE9801, sin ningún freno: el Excel del DGH saldría con RE9801 y $0 aceptados.
Yesid no ha decidido si la partición guarda sola lo aceptado
(`docs/DECISIONES_DEL_AUDITOR.md` no dice nada de las dosis; la bitácora del
01-09 dice que la parcial «pasa por humano»). Lado seguro: la plata no se mueve
y el escrito queda NO LISTO, diciendo cuánto acepta la partición, hasta que el
gestor lo confirme en «Valor aceptado» (o con «Aceptar parcial») y vuelva a
analizar. Con lo aceptado escrito, la base y el papel cuadran y no se frena.

Corre el motor de verdad, con la IA reemplazada por un texto fijo: la IA de
verdad escribió «QUINCE (15) DOSIS … ADMINISTRADAS Y REGISTRADAS» en esa prueba.

26-11-2026 (MG-25, P-251; Yesid: «el motor nunca va aceptar nada»). La partición ya
no acepta: el escrito dice que el hospital verificará las dosis restantes en el
registro de administración y lo pondrá a disposición de la entidad en la mesa de
conciliación, con RE9901, y la cuenta la ve el auditor en un aviso que no frena. Lo
que acepta el auditor en «Valor aceptado» o con «◐ Aceptar parcial» va como antes.
"""

from __future__ import annotations

import re
import time
from html import unescape

import pytest

from app.models.db import GlosaRecord
from app.services.glosa_service import GlosaService, _bloqueos_para_radicar
from app.services.marcas_de_bloqueo import separar_datos_y_defectos
from app.utils.html_a_texto import quitar_cuadros_de_trabajo
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)

GLOSA = (
    "SO0102 | {factura} | {eps}\n"
    "FALTA SOPORTE DE LA ATENCION. NO SE EVIDENCIA REGISTRO DE ADMINISTRACION\n"
    "DEL MEDICAMENTO MEROPENEM 1G FACTURADO POR {n} DOSIS. LA HISTORIA CLINICA\n"
    "APORTADA NO REGISTRA LA APLICACION. SE GLOSA EL TOTAL DEL MEDICAMENTO.\n"
    "VALOR FACTURADO: ${fact}  VALOR GLOSADO: ${glos}"
)

# (entidad, factura, facturadas, soportadas, facturado, objetado, objetado en
# pesos, lo que acepta la partición, el valor por dosis)
CASOS = [
    pytest.param(
        "ALIANZA MEDELLIN ANTIOQUIA EPS SAS",
        "HUS0000602741",
        18,
        15,
        "3.870.000",
        "1.980.000",
        1_980_000,
        330_000,
        "$110.000",
        id="alianza-15-de-18",
    ),
    pytest.param(
        "COOSALUD",
        "HUS0000602742",
        12,
        9,
        "2.400.000",
        "1.200.000",
        1_200_000,
        300_000,
        "$100.000",
        id="coosalud-9-de-12",
    ),
]

#: El motivo de antes del 26-11-2026: ya no sale (lo que se mira es que no vuelva).
MOTIVO_GENERICO = "La partición por dosis acepta una parte que el gestor no ha confirmado"
AVISO = "LOS SOPORTES PRUEBAN {s} DE LAS {n} DOSIS FACTURADAS: LO DECIDE EL AUDITOR"
VERIFICA = (
    "EL HOSPITAL VERIFICARÁ EN EL REGISTRO DE ADMINISTRACIÓN LAS {r} DOSIS RESTANTES Y LO "
    "PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN"
)


def _pesos(v: int) -> str:
    return "$" + f"{v:,}".replace(",", ".")


def _plano(html):
    t = unescape(re.sub(r"<[^>]+>", " ", html or ""))
    return re.sub(r"\s+", " ", t).strip().upper()


def _la_ia_lee_el_kardex(monkeypatch, soportadas):
    async def _ia(self, system, user, eps="", codigo="", **kw):
        return (
            "<argumento>ESE HUS NO ACEPTA LA GLOSA SO0102. EL KARDEX DE ENFERMERÍA DETALLA "
            f"({soportadas}) DOSIS DE MEROPENEM 1 G ADMINISTRADAS Y REGISTRADAS, LO QUE "
            "DESVIRTÚA LA PREMISA DE LA ENTIDAD SOBRE LA AUSENCIA DE REGISTRO. POR LO "
            "ANTERIOR SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</argumento>",
            "prueba/fija",
        )

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)


def _datos(eps, factura, n, fact, glos, valor_aceptado="0", **extra):
    base = dict(
        eps=eps,
        etapa="RESPUESTA",
        valor_aceptado=valor_aceptado,
        tabla_excel=GLOSA.format(eps=eps, factura=factura, n=n, fact=fact, glos=glos),
        numero_factura=factura,
        modo_respuesta="defender",
    )
    base.update(extra)
    return base


def _ultima(sesion):
    g = sesion.query(GlosaRecord).order_by(GlosaRecord.id.desc()).first()
    sesion.refresh(g)
    return g


def _defectos_guardados(dictamen):
    """Lo que ve cualquiera que vuelva a leer el dictamen guardado (la
    confianza, la repetición, el Excel y el PDF radicables)."""
    return separar_datos_y_defectos(_bloqueos_para_radicar(dictamen))[0]


@pytest.mark.parametrize("eps,factura,n,s,fact,glos,objetado,acepta,unitario", CASOS)
class TestSinLoAceptadoEscrito:
    def test_no_acepta_nada_y_no_frena(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        monkeypatch,
        eps,
        factura,
        n,
        s,
        fact,
        glos,
        objetado,
        acepta,
        unitario,
    ):
        _la_ia_lee_el_kardex(monkeypatch, s)
        r = client.post("/analizar", data=_datos(eps, factura, n, fact, glos))
        assert r.status_code == 200, r.text[:300]
        j = r.json()

        # 26-11-2026 (MG-25): el aviso de las dosis no frena.
        assert j["bloqueado_para_radicar"] is False, j.get("motivos_bloqueo")

        # La plata de la base: nada aceptado, y el código de la defensa.
        g = _ultima(db_session)
        assert g.estado == "RESPONDIDA"
        assert float(g.valor_objetado) == objetado
        assert float(g.valor_aceptado or 0) == 0.0
        assert g.codigo_respuesta == "RE9901"

        # La recomendación de la pantalla: revisar, con $ 0 aceptados.
        assert j.get("accion_ia") == "REVISAR"
        assert float(j.get("valor_aceptar_ia") or 0) == 0.0
        assert float(j.get("valor_defender_ia") or 0) == objetado

        # El papel dice qué verificará el hospital y no acepta nada.
        papel = _plano(quitar_cuadros_de_trabajo(g.dictamen))
        assert VERIFICA.format(r=n - s) in papel, papel[:600]
        assert "ACEPTA PARCIALMENTE" not in papel
        assert _pesos(acepta) not in papel

        # El aviso, con la cuenta, se queda en el dictamen guardado para el
        # auditor y no viaja en el papel que se radica.
        assert AVISO.format(s=s, n=n) in _plano(g.dictamen)
        assert _pesos(acepta) in _plano(g.dictamen) and unitario in _plano(g.dictamen)
        assert AVISO.format(s=s, n=n) not in papel
        assert MOTIVO_GENERICO not in _defectos_guardados(g.dictamen)

    def test_por_el_camino_asincrono_tampoco_acepta(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        monkeypatch,
        eps,
        factura,
        n,
        s,
        fact,
        glos,
        objetado,
        acepta,
        unitario,
    ):
        """«⚡ Analizar todos» pide cada concepto por /analizar/async."""
        _la_ia_lee_el_kardex(monkeypatch, s)
        r = client.post("/analizar/async", data=_datos(eps, factura, n, fact, glos))
        assert r.status_code == 202, r.text
        tid = r.json()["trace_id"]
        fin, ultimo = time.time() + 30, {}
        while time.time() < fin:
            ultimo = client.get(f"/analizar/resultado/{tid}").json()
            if ultimo.get("estado") != "en_curso":
                break
            time.sleep(0.05)
        assert ultimo.get("estado") == "listo", ultimo
        res = ultimo["resultado"]
        assert res["bloqueado_para_radicar"] is False, res.get("motivos_bloqueo")
        assert res.get("accion_ia") == "REVISAR"
        g = _ultima(db_session)
        assert float(g.valor_aceptado or 0) == 0.0
        assert g.codigo_respuesta == "RE9901"

    def test_reanalizar_sin_cifra_sigue_sin_aceptar(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        monkeypatch,
        eps,
        factura,
        n,
        s,
        fact,
        glos,
        objetado,
        acepta,
        unitario,
    ):
        _la_ia_lee_el_kardex(monkeypatch, s)
        r = client.post("/analizar", data=_datos(eps, factura, n, fact, glos))
        assert r.status_code == 200, r.text[:300]
        g = _ultima(db_session)
        r = client.post(
            f"/glosas/{g.id}/reanalizar",
            json={"tono": "conciliador", "modo_respuesta": "defender", "valor_aceptado": "0"},
        )
        assert r.status_code == 200, r.text[:300]
        db_session.refresh(g)
        assert float(g.valor_aceptado or 0) == 0.0
        assert MOTIVO_GENERICO not in _defectos_guardados(g.dictamen)
        assert AVISO.format(s=s, n=n) in _plano(g.dictamen)
        assert VERIFICA.format(r=n - s) in _plano(quitar_cuadros_de_trabajo(g.dictamen))


@pytest.mark.parametrize("eps,factura,n,s,fact,glos,objetado,acepta,unitario", CASOS)
class TestConLoAceptadoEscrito:
    def test_la_base_y_el_papel_cuadran_y_no_se_frena(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        monkeypatch,
        eps,
        factura,
        n,
        s,
        fact,
        glos,
        objetado,
        acepta,
        unitario,
    ):
        _la_ia_lee_el_kardex(monkeypatch, s)
        r = client.post(
            "/analizar", data=_datos(eps, factura, n, fact, glos, valor_aceptado=str(acepta))
        )
        assert r.status_code == 200, r.text[:300]
        j = r.json()
        assert j["bloqueado_para_radicar"] is False, j.get("motivos_bloqueo")

        g = _ultima(db_session)
        assert g.estado == "PARCIALMENTE_ACEPTADA"
        assert float(g.valor_aceptado) == acepta
        assert g.codigo_respuesta == "RE9801"
        assert MOTIVO_GENERICO not in _defectos_guardados(g.dictamen)
        papel = _plano(quitar_cuadros_de_trabajo(g.dictamen))
        assert _pesos(acepta) in papel, papel[:600]
        assert _pesos(objetado - acepta) in papel, papel[:600]

    def test_volver_a_analizar_la_misma_glosa_con_la_cifra(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        monkeypatch,
        eps,
        factura,
        n,
        s,
        fact,
        glos,
        objetado,
        acepta,
        unitario,
    ):
        """Lo que pide el recuadro: escribir la cifra y volver a analizar. Cae
        en la misma fila guardada (el anti-duplicado de /analizar) o en
        «Re-analizar» con «Valor aceptado»; las dos dejan la plata del papel."""
        _la_ia_lee_el_kardex(monkeypatch, s)
        r = client.post("/analizar", data=_datos(eps, factura, n, fact, glos))
        assert r.status_code == 200, r.text[:300]
        g = _ultima(db_session)
        assert float(g.valor_aceptado or 0) == 0.0

        r = client.post(
            "/analizar", data=_datos(eps, factura, n, fact, glos, valor_aceptado=str(acepta))
        )
        assert r.status_code == 200, r.text[:300]
        assert r.json()["bloqueado_para_radicar"] is False, r.json().get("motivos_bloqueo")
        assert db_session.query(GlosaRecord).count() == 1, "la misma fila, no una nueva"
        db_session.refresh(g)
        assert (g.estado, float(g.valor_aceptado), g.codigo_respuesta) == (
            "PARCIALMENTE_ACEPTADA",
            acepta,
            "RE9801",
        )
        assert MOTIVO_GENERICO not in _defectos_guardados(g.dictamen)

        # Y por «Re-analizar» con la cifra en «Valor aceptado» (modo defender).
        r = client.post(
            f"/glosas/{g.id}/reanalizar",
            json={
                "tono": "conciliador",
                "modo_respuesta": "defender",
                "valor_aceptado": str(acepta),
            },
        )
        assert r.status_code == 200, r.text[:300]
        db_session.refresh(g)
        assert (g.estado, float(g.valor_aceptado), g.codigo_respuesta) == (
            "PARCIALMENTE_ACEPTADA",
            acepta,
            "RE9801",
        )
        assert MOTIVO_GENERICO not in _defectos_guardados(g.dictamen)
        assert _pesos(acepta) in _plano(quitar_cuadros_de_trabajo(g.dictamen))

    def test_reanalizar_con_aceptar_parcial(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        monkeypatch,
        eps,
        factura,
        n,
        s,
        fact,
        glos,
        objetado,
        acepta,
        unitario,
    ):
        """Lo que acepte el auditor con «◐ Aceptar parcial», desde Mis glosas."""
        _la_ia_lee_el_kardex(monkeypatch, s)
        r = client.post("/analizar", data=_datos(eps, factura, n, fact, glos))
        assert r.status_code == 200, r.text[:300]
        g = _ultima(db_session)
        r = client.post(
            f"/glosas/{g.id}/reanalizar",
            json={
                "tono": "conciliador",
                "modo_respuesta": "aceptar_parcial",
                "valor_aceptado_parcial": acepta,
            },
        )
        assert r.status_code == 200, r.text[:300]
        db_session.refresh(g)
        assert g.estado == "PARCIALMENTE_ACEPTADA"
        assert float(g.valor_aceptado) == acepta
        assert g.codigo_respuesta == "RE9801"
        assert MOTIVO_GENERICO not in _defectos_guardados(g.dictamen)
        assert _pesos(acepta) in _plano(quitar_cuadros_de_trabajo(g.dictamen))
