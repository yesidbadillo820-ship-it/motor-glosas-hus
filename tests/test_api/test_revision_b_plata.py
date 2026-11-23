"""La plata de /analizar y de «Re-analizar»: segunda revisión en contra (19-10-2026).

Los ocho defectos de plata que confirmó la segunda revisión de los arreglos del
servidor (MP-08). Se arreglan con validaciones y datos, sin redes nuevas que
reescriban el papel. Las reglas las propuso Claude y quedan en el registro
marcadas así:

1. y 6. Rehacer la respuesta de una glosa guardada (re-analizar o el
   anti-duplicado de /analizar) con nota crédito solo cambia el papel: ni el
   estado, ni el código, ni el sello `decision_eps='ACEPTADA'`. Sin nota, ese
   sello se quita cuando la glosa ya no queda aceptada. Es una sola función
   (`glosas.cambiar_lo_que_no_es_el_papel`) para las dos rutas.
3. y 4. Por /analizar, sin valor objetado no se acepta nada en ningún modo, y
   «Aceptar parcial» sin cifra se niega.
5. y 7. Por /analizar, lo aceptado mayor que lo objetado y cualquier aceptación
   en una glosa de varias causales se niegan antes de guardar (antes solo
   salía «NO LISTO» en la respuesta y la base guardaba la plata).
8. El freno de la nota crédito o del veredicto de la EPS dice qué glosa lo
   frenó, con un texto que sirve para las dos rutas, y en /analizar se
   comprueba antes de llamar a la IA cuando la fila candidata es una sola.

Corre el motor de verdad, con la IA reemplazada por un texto fijo.
"""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord

FACTURA = "HUS0000538275"
TEXTO = "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - Valor objetado: $ 804.000"
TEXTO_SIN_CIFRA = "SO5801 - AUSENCIA TOTAL DE SOPORTE DE LA CURACION REALIZADA AL PACIENTE"
TEXTO_2C = "TA0801 TARIFA Valor objetado: $ 96.000 - SO0801 SOPORTE Valor objetado: $ 384.000"


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def llamadas_ia():
    return []


@pytest.fixture
def client(db_session, monkeypatch, llamadas_ia):
    from app.api import routers as _r  # noqa: F401
    from app.api.deps import (
        get_auditor_o_superior,
        get_coordinador_o_admin_no_gestor,
        get_no_gestor,
        get_usuario_actual,
    )
    from app.api.routers import analizar as am
    import app.api.routers.glosas as glosas_mod
    from app.main import app
    from app.services import resultados_analisis as res
    from app.services.glosa_service import GlosaService

    async def _ia(self, system, user, eps="", codigo="", **kw):
        llamadas_ia.append(codigo)
        return (
            "<argumento>LA ESE HUS NO ACEPTA LA GLOSA AU0601 PORQUE EL SERVICIO SE PRESTÓ "
            "CON LA AUTORIZACIÓN NÚMERO 123 VIGENTE. SE SOLICITA EL LEVANTAMIENTO TOTAL."
            "</argumento>",
            "prueba/fija",
        )

    async def _sin_cupo():
        return None

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    usuario = UsuarioRecord(id=1, email="gestor@hus.gov.co", nombre="G", rol="ADMIN", activo=1)
    res._vaciar_para_pruebas()
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
    # El rol «ADMIN» de esta prueba no es uno de los del motor: los guardianes de
    # PN-63 (20-11-2026) se reemplazan igual que el de arriba.
    app.dependency_overrides[get_coordinador_o_admin_no_gestor] = lambda: usuario
    app.dependency_overrides[get_no_gestor] = lambda: usuario
    app.dependency_overrides[glosas_mod._consumir_cupo_ia] = _sin_cupo
    app.dependency_overrides[am.get_glosa_service] = lambda: GlosaService(
        groq_api_key=None, anthropic_api_key=None
    )
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    res._vaciar_para_pruebas()


def _guardada(db_session, **campos):
    base = dict(
        eps="COOSALUD",
        codigo_glosa="AU0601",
        valor_objetado=804_000,
        valor_aceptado=0,
        etapa="RESPUESTA",
        estado="RESPONDIDA",
        dictamen="<div>papel de antes</div>",
        factura=FACTURA,
        cups_servicio="890201",
        texto_glosa_original=TEXTO,
        creado_en=ahora_utc(),
    )
    base.update(campos)
    g = GlosaRecord(**base)
    db_session.add(g)
    db_session.commit()
    db_session.refresh(g)
    return g


def _datos(**campos):
    datos = dict(
        eps="COOSALUD",
        etapa="RESPUESTA",
        valor_aceptado="0",
        tabla_excel=TEXTO + " - SIN AUTORIZACION",
        numero_factura=FACTURA,
        modo_respuesta="defender",
    )
    datos.update(campos)
    return datos


def _analizar(client, **campos):
    return client.post("/analizar", data=_datos(**campos))


def _fila(db_session, g):
    db_session.refresh(g)
    return (
        g.estado,
        g.valor_aceptado,
        g.codigo_respuesta,
        g.numero_nota_credito,
        g.valor_nota_credito,
        g.decision_eps,
    )


def _tablero(db_session):
    from app.services.plata_recuperada import resumen_plata_recuperada

    t = resumen_plata_recuperada(db_session)["total"]
    return t["aceptado"], t["sin_decision"]


# ── 1. Con nota crédito, rehacer la respuesta solo cambia el papel ──────────
class TestConNotaSoloCambiaElPapel:
    def test_parcial_con_nota_por_lo_aceptado_y_regenerar(self, client, db_session):
        """El camino común de la pantalla: parcial de $80.000, la nota con el
        valor vacío (queda por $80.000) y «Re-analizar con IA» sin tocar la plata.
        Quedaba PARCIALMENTE_ACEPTADA sin el sello, y el tablero de plata
        recuperada la pasaba a «sin decisión»."""
        g = _guardada(
            db_session,
            valor_aceptado=80_000,
            estado="PARCIALMENTE_ACEPTADA",
            codigo_respuesta="RE9801",
        )
        r = client.patch(f"/glosas/{g.id}/nota-credito", json={"numero_nota": "NC-77"})
        assert r.status_code == 200, r.text
        antes = _fila(db_session, g)
        assert antes == ("ACEPTADA", 80_000, "RE9801", "NC-77", 80_000, "ACEPTADA")
        tablero_antes = _tablero(db_session)

        r = client.post(f"/glosas/{g.id}/reanalizar", json={"tono": "conciliador"})
        assert r.status_code == 200, r.text
        assert _fila(db_session, g) == antes
        assert _tablero(db_session) == tablero_antes
        assert "papel de antes" not in g.dictamen, "el papel sí se rehace"

    def test_nota_con_aceptado_en_cero_no_queda_respondida(self, client, db_session):
        """Filas viejas: la nota puesta y lo aceptado en $0. Quedaba RESPONDIDA,
        $0 y RE9901, con la nota."""
        g = _guardada(
            db_session,
            estado="ACEPTADA",
            codigo_respuesta="RE9702",
            numero_nota_credito="NC-77",
            valor_nota_credito=100_000,
            decision_eps="ACEPTADA",
        )
        antes = _fila(db_session, g)
        r = client.post(
            f"/glosas/{g.id}/reanalizar",
            json={"tono": "conciliador", "modo_respuesta": "defender", "valor_aceptado": "0"},
        )
        assert r.status_code == 200, r.text
        assert _fila(db_session, g) == antes

    def test_la_misma_fila_por_analizar(self, client, db_session):
        g = _guardada(
            db_session,
            estado="ACEPTADA",
            codigo_respuesta="RE9702",
            numero_nota_credito="NC-77",
            valor_nota_credito=100_000,
            decision_eps="ACEPTADA",
        )
        antes = _fila(db_session, g)
        r = _analizar(client)
        assert r.status_code == 200, r.text
        assert _fila(db_session, g) == antes
        assert db_session.query(GlosaRecord).count() == 1


# ── 6. Sin nota, el sello del cambio manual se va si ya no está aceptada ────
class TestElSelloDelCambioManual:
    def test_analizar_sobre_una_aceptada_a_mano(self, client, db_session):
        g = _guardada(
            db_session, valor_aceptado=804_000, estado="RESPONDIDA", codigo_respuesta="RE9702"
        )
        r = client.patch(f"/glosas/{g.id}/estado", params={"nuevo_estado": "ACEPTADA"})
        assert r.status_code == 200, r.text
        assert _fila(db_session, g)[-1] == "ACEPTADA"

        r = _analizar(client)
        assert r.status_code == 200, r.text
        assert _fila(db_session, g) == ("RESPONDIDA", 0, "RE9901", None, 0, None)
        aceptado, _ = _tablero(db_session)
        assert aceptado == 0, "la plata recuperada ya no la cuenta como aceptada"

    def test_reanalizar_hace_lo_mismo(self, client, db_session):
        g = _guardada(
            db_session, valor_aceptado=804_000, estado="RESPONDIDA", codigo_respuesta="RE9702"
        )
        client.patch(f"/glosas/{g.id}/estado", params={"nuevo_estado": "ACEPTADA"})
        r = client.post(
            f"/glosas/{g.id}/reanalizar",
            json={"tono": "conciliador", "modo_respuesta": "defender", "valor_aceptado": "0"},
        )
        assert r.status_code == 200, r.text
        assert _fila(db_session, g) == ("RESPONDIDA", 0, "RE9901", None, 0, None)


# ── 3. y 4. Lo que /analizar no adivina ─────────────────────────────────────
class TestAnalizarNoAdivinaLaPlata:
    def test_sin_objetado_el_campo_no_acepta(self, client, db_session):
        """El caso del 20-08: salía ACEPTADA al 100 %, RE9702, con un objetado
        inventado igual a lo aceptado."""
        r = _analizar(
            client,
            tabla_excel=TEXTO_SIN_CIFRA,
            numero_factura="HUS0000999001",
            valor_aceptado="40000",
        )
        assert r.status_code == 422, r.text
        assert "objetado" in r.json()["detail"].lower()
        assert db_session.query(GlosaRecord).count() == 0

    def test_aceptar_parcial_sin_cifra(self, client, db_session, llamadas_ia):
        """Salía «SE RECONOCE COMO PROCEDENTE LA SUMA DE $0», RESPONDIDA y RE9801."""
        r = _analizar(
            client,
            tabla_excel=TEXTO,
            numero_factura="HUS0000999003",
            modo_respuesta="aceptar_parcial",
        )
        assert r.status_code == 422, r.text
        assert "escriba cuánto se acepta" in r.json()["detail"]
        assert db_session.query(GlosaRecord).count() == 0
        assert llamadas_ia == [], "no hace falta la IA para saber que falta la cifra"


# ── 5. y 7. Lo aceptado de más y las varias causales ───────────────────────
class TestAnalizarNiegaAntesDeGuardar:
    def test_lo_aceptado_pasa_lo_objetado(self, client, db_session):
        r = _analizar(
            client,
            tabla_excel=TEXTO,
            numero_factura="HUS0000999004",
            valor_aceptado="8040000",
        )
        assert r.status_code == 422, r.text
        detalle = r.json()["detail"]
        assert "8.040.000" in detalle and "804.000" in detalle
        assert db_session.query(GlosaRecord).count() == 0

    def test_aceptar_100_en_bloque(self, client, db_session):
        r = _analizar(
            client,
            tabla_excel=TEXTO_2C,
            numero_factura="HUS0000999005",
            modo_respuesta="aceptar_total",
        )
        assert r.status_code == 422, r.text
        detalle = r.json()["detail"]
        assert "TA0801" in detalle and "SO0801" in detalle
        assert db_session.query(GlosaRecord).count() == 0

    def test_una_parcial_en_varias_causales(self, client, db_session):
        """Re-analizar ya la negaba; /analizar la guardaba con el objetado de la
        otra causal y un papel que solo nombra la primera."""
        r = _analizar(
            client,
            tabla_excel=TEXTO_2C,
            numero_factura="HUS0000999006",
            valor_aceptado="96000",
        )
        assert r.status_code == 422, r.text
        assert "TA0801" in r.json()["detail"] and "SO0801" in r.json()["detail"]
        assert db_session.query(GlosaRecord).count() == 0

    def test_defender_varias_causales_sigue(self, client, db_session):
        r = _analizar(client, tabla_excel=TEXTO_2C, numero_factura="HUS0000999007")
        assert r.status_code == 200, r.text


# ── 8. El freno dice qué glosa lo frenó, y antes de pagar la IA ─────────────
class TestElFrenoDiceQueGlosa:
    def test_nota_credito_por_analizar(self, client, db_session, llamadas_ia):
        g = _guardada(
            db_session,
            valor_aceptado=804_000,
            estado="ACEPTADA",
            codigo_respuesta="RE9702",
            numero_nota_credito="NC-77",
        )
        r = _analizar(client)
        assert r.status_code == 422, r.text
        detalle = r.json()["detail"]
        assert f"La glosa #{g.id} de esta factura ya tiene la nota crédito NC-77" in detalle
        assert "re-analizar" not in detalle.lower()
        assert llamadas_ia == [], "se frena antes de llamar a la IA"
        assert _fila(db_session, g)[:3] == ("ACEPTADA", 804_000, "RE9702")

    def test_veredicto_de_la_eps_por_analizar(self, client, db_session, llamadas_ia):
        g = _guardada(
            db_session, valor_aceptado=300_000, estado="LEVANTADA", decision_eps="LEVANTADA"
        )
        r = _analizar(client)
        assert r.status_code == 422, r.text
        detalle = r.json()["detail"]
        assert f"La glosa #{g.id}" in detalle and "LEVANTADA" in detalle
        assert "re-analizar" not in detalle.lower()
        assert llamadas_ia == []

    def test_reanalizar_usa_el_mismo_texto(self, client, db_session):
        g = _guardada(db_session, valor_aceptado=100_000, numero_nota_credito="NC-77")
        r = client.post(
            f"/glosas/{g.id}/reanalizar",
            json={"tono": "conciliador", "modo_respuesta": "defender", "valor_aceptado": "0"},
        )
        assert r.status_code == 422, r.text
        assert (
            f"La glosa #{g.id} de esta factura ya tiene la nota crédito NC-77"
            in (r.json()["detail"])
        )

    def test_con_dos_filas_candidatas_no_se_adivina_antes(self, client, db_session):
        """Dos renglones con la misma factura, código y etapa: sin el CUPS
        definitivo no se sabe cuál se reutiliza. La comprobación previa no frena;
        la definitiva escoge el del CUPS 881202, que no tiene nota."""
        _guardada(
            db_session, valor_aceptado=804_000, estado="ACEPTADA", numero_nota_credito="NC-77"
        )
        otra = _guardada(db_session, cups_servicio="881202", texto_glosa_original="otra")
        r = _analizar(
            client,
            tabla_excel="AU0601 - AUTORIZACION - CUPS 881202 - LABORATORIO - "
            "Valor objetado: $ 804.000 - SIN AUTORIZACION",
        )
        assert r.status_code == 200, r.text
        assert r.json()["glosa_id"] == otra.id

    def test_una_sola_fila_de_otro_cups_no_se_frena(self, client, db_session):
        """La única fila candidata es de otro servicio: el análisis crea su
        propia fila y no tiene por qué frenarse."""
        g = _guardada(
            db_session,
            valor_aceptado=804_000,
            estado="ACEPTADA",
            cups_servicio="881202",
            numero_nota_credito="NC-77",
        )
        r = _analizar(client)
        assert r.status_code == 200, r.text
        assert r.json()["glosa_id"] != g.id
        assert _fila(db_session, g)[:4] == ("ACEPTADA", 804_000, None, "NC-77")


# ── El camino asíncrono: el 422 llega a la pantalla y no guarda nada ────────
class TestElCaminoAsincrono:
    def _esperar(self, client, tid, segundos=10.0):
        fin = time.time() + segundos
        ultimo = {}
        while time.time() < fin:
            r = client.get(f"/analizar/resultado/{tid}")
            assert r.status_code == 200, r.text
            ultimo = r.json()
            if ultimo.get("estado") != "en_curso":
                return ultimo
            time.sleep(0.05)
        return ultimo

    @pytest.mark.parametrize(
        "campos, texto",
        [
            (dict(numero_factura="HUS0000999101", valor_aceptado="8040000"), "pasa lo objetado"),
            (
                dict(numero_factura="HUS0000999102", tabla_excel=TEXTO_2C, valor_aceptado="96000"),
                "causales",
            ),
        ],
    )
    def test_el_error_es_legible_y_no_queda_nada(self, client, db_session, campos, texto):
        r = client.post("/analizar/async", data=_datos(**campos))
        assert r.status_code == 202, r.text
        fin = self._esperar(client, r.json()["trace_id"])
        assert fin.get("estado") == "error", fin
        assert fin.get("status") == 422
        assert isinstance(fin.get("detail"), str) and texto in fin["detail"]
        assert db_session.query(GlosaRecord).count() == 0
