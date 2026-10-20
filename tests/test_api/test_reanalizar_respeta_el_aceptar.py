"""Re-analizar una glosa de Mis glosas respeta el «Aceptar» (MP-08, 19-10-2026).

Yesid: «P-79 - debe respectar». Antes POST /glosas/{id}/reanalizar recibía solo
el tono, rehacía siempre una DEFENSA y no tocaba el valor aceptado, el estado
ni el código guardados. Ahora recibe el modo y el valor, y la plata sale con
la MISMA regla que /analizar (`_plata_del_escrito`).

Lo que no se adivina (se niega con un mensaje claro):
- aceptar en bloque una glosa con varios conceptos;
- una «Aceptar parcial» sin valor, o con un valor igual o mayor al objetado;
- cambiar lo aceptado de una glosa que ya tiene nota crédito.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord, UsuarioRecord
from app.models.schemas import GlosaResult

OBJETADO = 804_000.0


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def glosa(db_session):
    g = GlosaRecord(
        eps="COOSALUD",
        codigo_glosa="AU0601",
        valor_objetado=OBJETADO,
        valor_aceptado=0,
        etapa="RESPUESTA",
        estado="RESPONDIDA",
        dictamen="<div>defensa v1</div>",
        texto_glosa_original="AU0601 - SERVICIO SIN AUTORIZACION - VALOR OBJETADO $ 804.000",
        factura="HUS0000538275",
        creado_en=ahora_utc(),
    )
    db_session.add(g)
    db_session.commit()
    db_session.refresh(g)
    return g


@pytest.fixture
def motor():
    """Lo que recibe el motor y lo que devuelve, para mirarlo en cada prueba."""
    return SimpleNamespace(recibido=None, dictamen="<div>DEFENSA DEL MOTOR</div>")


@pytest.fixture
def client(db_session, motor):
    from app.api.deps import get_auditor_o_superior, get_usuario_actual
    from app.main import app
    import app.api.routers.glosas as glosas_mod

    usuario = UsuarioRecord(id=1, email="gestor@hus.gov.co", nombre="G", rol="AUDITOR", activo=1)
    original = glosas_mod.GlosaService

    class _Motor:
        def __init__(self, **kw):
            pass

        async def analizar(self, glosa_input, contexto_pdf, contratos, **kw):
            motor.recibido = glosa_input
            return GlosaResult(
                tipo="RESPUESTA RE9901",
                resumen="ok",
                dictamen=motor.dictamen,
                codigo_glosa="AU0601",
                valor_objetado="$ 804.000",
                paciente="N/A",
                mensaje_tiempo="EN TÉRMINOS",
                color_tiempo="green",
                score=80.0,
                dias_restantes=10,
                modelo_ia="prueba/motor",
            )

    async def _sin_cupo():
        return None

    glosas_mod.GlosaService = _Motor
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
    # El tope de 30 llamadas por minuto no es lo que se prueba aquí.
    app.dependency_overrides[glosas_mod._consumir_cupo_ia] = _sin_cupo
    with TestClient(app) as c:
        yield c
    glosas_mod.GlosaService = original
    app.dependency_overrides.clear()


def _reanalizar(client, glosa, **cuerpo):
    return client.post(f"/glosas/{glosa.id}/reanalizar", json={"tono": "conciliador", **cuerpo})


class TestRespetaLoQueSeMarca:
    def test_aceptar_100_guarda_lo_que_dice_el_papel(self, client, glosa, db_session, motor):
        motor.dictamen = "<div>ESE HUS ACEPTA LA GLOSA AU0601 POR $804.000</div>"
        r = _reanalizar(client, glosa, modo_respuesta="aceptar_total")
        assert r.status_code == 200, r.text
        assert motor.recibido.modo_respuesta == "aceptar_total"
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == OBJETADO
        assert glosa.estado == "ACEPTADA"
        assert glosa.codigo_respuesta == "RE9702"
        # El papel es el de la plantilla del motor (28-09), no una defensa.
        assert "ACEPTA" in glosa.dictamen

    def test_aceptar_una_parte(self, client, glosa, db_session, motor):
        r = _reanalizar(
            client, glosa, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=200_000
        )
        assert r.status_code == 200, r.text
        assert motor.recibido.valor_aceptado_parcial == 200_000
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 200_000
        assert glosa.estado == "PARCIALMENTE_ACEPTADA"
        assert glosa.codigo_respuesta == "RE9801"

    def test_el_valor_aceptado_de_la_pastilla(self, client, glosa, db_session):
        """«Valor aceptado» igual al objetado es una aceptación total, como en /analizar."""
        r = _reanalizar(client, glosa, modo_respuesta="defender", valor_aceptado="804.000")
        assert r.status_code == 200, r.text
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == OBJETADO
        assert glosa.estado == "ACEPTADA"
        assert "DEFENSA DEL MOTOR" not in glosa.dictamen, "el papel tiene que ser de aceptación"

    def test_sin_nada_sigue_siendo_una_defensa(self, client, glosa, db_session):
        r = client.post(f"/glosas/{glosa.id}/reanalizar", json={})
        assert r.status_code == 200, r.text
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 0
        assert glosa.estado == "RESPONDIDA"
        assert glosa.codigo_respuesta == "RE9901"
        assert "DEFENSA DEL MOTOR" in glosa.dictamen

    def test_volver_a_defender_una_aceptada(self, client, glosa, db_session):
        glosa.valor_aceptado = OBJETADO
        glosa.estado = "ACEPTADA"
        db_session.commit()
        r = _reanalizar(client, glosa, modo_respuesta="defender", valor_aceptado="0")
        assert r.status_code == 200, r.text
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 0
        assert glosa.estado == "RESPONDIDA"

    def test_queda_en_el_registro_de_auditoria(self, client, glosa, db_session):
        _reanalizar(client, glosa, modo_respuesta="aceptar_total")
        fila = (
            db_session.query(AuditLogRecord)
            .filter(AuditLogRecord.accion == "REANALIZAR_GLOSA")
            .order_by(AuditLogRecord.id.desc())
            .first()
        )
        assert fila.campo == "valor_aceptado"
        assert float(fila.valor_anterior) == 0
        assert float(fila.valor_nuevo) == OBJETADO

    def test_un_veredicto_de_la_eps_no_se_pisa(self, client, glosa, db_session):
        glosa.estado = "LEVANTADA"
        glosa.decision_eps = "LEVANTADA"
        db_session.commit()
        # Rehacer el papel con lo guardado, sí; el estado se queda.
        r = client.post(f"/glosas/{glosa.id}/reanalizar", json={})
        assert r.status_code == 200, r.text
        db_session.refresh(glosa)
        assert glosa.estado == "LEVANTADA"
        # Aceptar plata contra el veredicto, no.
        r = _reanalizar(client, glosa, modo_respuesta="aceptar_total")
        assert r.status_code == 422
        assert "LEVANTADA" in r.json()["detail"]
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 0


class TestLoQueNoSeAdivina:
    @pytest.mark.parametrize("parcial", [None, 0, OBJETADO, OBJETADO + 1])
    def test_la_parcial_tiene_que_cuadrar(self, client, glosa, parcial):
        r = _reanalizar(
            client, glosa, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=parcial
        )
        assert r.status_code == 422

    def test_varios_conceptos_no_se_aceptan_en_bloque(self, client, glosa, db_session):
        for i, cod in enumerate(["AU0601", "TA0201"]):
            db_session.add(
                ConceptoGlosaRecord(glosa_id=glosa.id, codigo_glosa=cod, factura=glosa.factura)
            )
        db_session.commit()
        r = _reanalizar(client, glosa, modo_respuesta="aceptar_total")
        assert r.status_code == 422
        assert "conceptos" in r.json()["detail"]
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 0, "no se toca nada si se niega"

    def test_con_varios_conceptos_la_defensa_sigue(self, client, glosa, db_session):
        for cod in ["AU0601", "TA0201"]:
            db_session.add(
                ConceptoGlosaRecord(glosa_id=glosa.id, codigo_glosa=cod, factura=glosa.factura)
            )
        db_session.commit()
        assert client.post(f"/glosas/{glosa.id}/reanalizar", json={}).status_code == 200

    def test_con_nota_credito_no_se_cambia_lo_aceptado(self, client, glosa, db_session):
        glosa.valor_aceptado = 100_000
        glosa.numero_nota_credito = "NC-77"
        db_session.commit()
        r = _reanalizar(client, glosa, modo_respuesta="aceptar_total")
        assert r.status_code == 422
        assert "NC-77" in r.json()["detail"]
        # Re-analizar sin cambiar lo aceptado sí se puede.
        assert client.post(f"/glosas/{glosa.id}/reanalizar", json={}).status_code == 200


class TestAnalizarAceptarTotal:
    """El mismo arreglo vale para /analizar: «✓ Aceptar 100 %» dejaba la fila con
    «aceptado $0» y RE9702 aunque el papel aceptara $804.000."""

    def test_la_base_dice_lo_mismo_que_el_papel(self):
        from app.api.routers.analizar import _plata_del_escrito

        resultado = SimpleNamespace(
            valor_objetado="$ 804.000",
            dictamen="<div>ESE HUS ACEPTA LA GLOSA POR $804.000</div>",
            codigo_glosa="AU0601",
            tipo="RESPUESTA RE9702",
        )
        data = SimpleNamespace(modo_respuesta="aceptar_total", valor_aceptado_parcial=0)
        plata = _plata_del_escrito(
            resultado,
            data,
            eps="COOSALUD",
            valor_aceptado="0",
            tabla_excel="AU0601 $ 804.000",
            contexto_pdf="",
            req_id="prueba",
            con_banner_tarifa=False,
        )
        assert plata["val_ac"] == OBJETADO
        assert plata["estado"] == "ACEPTADA"
        assert plata["dictamen_final"] == resultado.dictamen, "se queda el papel del motor"

    def test_defender_sin_valor_no_cambia(self):
        from app.api.routers.analizar import _plata_del_escrito

        resultado = SimpleNamespace(
            valor_objetado="$ 804.000", dictamen="<div>defensa</div>", tipo="RESPUESTA RE9901"
        )
        data = SimpleNamespace(modo_respuesta="defender", valor_aceptado_parcial=0)
        plata = _plata_del_escrito(
            resultado,
            data,
            eps="X",
            valor_aceptado="0",
            tabla_excel="",
            contexto_pdf="",
            req_id="p",
            con_banner_tarifa=False,
        )
        assert plata["val_ac"] == 0 and plata["estado"] == "RADICADA"
        assert plata["dictamen_final"] == "<div>defensa</div>"


# ─── Lo que encontró la revisión en contra (19-10-2026) ─────────────────────


def _con_estado(db_session, glosa, **campos):
    for k, v in campos.items():
        setattr(glosa, k, v)
    db_session.commit()
    db_session.refresh(glosa)


class TestBajarLoAceptadoTambienSeFrena:
    """MP-08: «Re-analizar no cambia lo aceptado si ya hay nota crédito / la
    EPS ya decidió». Antes el freno solo corría al SUBIR lo aceptado: con la
    pastilla en 0 la fila quedaba en $0 y RE9901 con la nota puesta."""

    def test_con_nota_credito_no_se_baja_a_cero(self, client, glosa, db_session):
        _con_estado(db_session, glosa, valor_aceptado=100_000, numero_nota_credito="NC-77")
        r = _reanalizar(client, glosa, modo_respuesta="defender", valor_aceptado="0")
        assert r.status_code == 422, r.text
        assert "NC-77" in r.json()["detail"]
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 100_000

    @pytest.mark.parametrize("estado", ["CONCILIADA", "LEVANTADA"])
    def test_con_veredicto_no_se_baja_a_cero(self, client, glosa, db_session, estado):
        _con_estado(db_session, glosa, valor_aceptado=300_000, estado=estado)
        r = _reanalizar(client, glosa, modo_respuesta="defender", valor_aceptado="0")
        assert r.status_code == 422, r.text
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 300_000

    def test_lo_que_marco_el_hus_no_es_veredicto_de_la_eps(self, client, glosa, db_session):
        """El cambio manual de estado sella decision_eps='ACEPTADA': es una
        decisión del HUS, no de la EPS, y MP-08 no la nombra."""
        _con_estado(
            db_session, glosa, valor_aceptado=OBJETADO, estado="ACEPTADA", decision_eps="ACEPTADA"
        )
        r = _reanalizar(
            client, glosa, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=200_000
        )
        assert r.status_code == 200, r.text
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 200_000
        assert glosa.estado == "PARCIALMENTE_ACEPTADA"


class TestLaAuditoriaPreviaEsSoloUnDiagnostico:
    """El modo «auditoria_previa» del panel viejo es un diagnóstico neutral, no
    una respuesta: no cierra la glosa ni le cambia la plata."""

    def test_una_radicada_sigue_radicada(self, client, glosa, db_session, motor):
        _con_estado(db_session, glosa, estado="RADICADA", codigo_respuesta=None)
        motor.dictamen = "<div>📊 Auditoría previa · Diagnóstico neutral</div>"
        r = _reanalizar(client, glosa, modo_respuesta="auditoria_previa")
        assert r.status_code == 200, r.text
        db_session.refresh(glosa)
        assert glosa.estado == "RADICADA"
        assert not glosa.codigo_respuesta
        assert "Diagnóstico neutral" in glosa.dictamen

    def test_a_una_aceptada_no_le_cambia_el_papel_por_la_tabla(
        self, client, glosa, db_session, motor
    ):
        _con_estado(
            db_session,
            glosa,
            valor_aceptado=OBJETADO,
            estado="ACEPTADA",
            codigo_respuesta="RE9702",
        )
        motor.dictamen = "<div>📊 Auditoría previa · Diagnóstico neutral</div>"
        r = _reanalizar(client, glosa, modo_respuesta="auditoria_previa")
        assert r.status_code == 200, r.text
        assert "Diagnóstico neutral" in r.json()["dictamen"]
        db_session.refresh(glosa)
        assert "Diagnóstico neutral" in glosa.dictamen
        assert glosa.valor_aceptado == OBJETADO
        assert glosa.estado == "ACEPTADA"
        assert glosa.codigo_respuesta == "RE9702"


class TestElModoMandaSobreElValor:
    """La página manda el valor del campo junto con el modo: con «Aceptar 100 %»
    o «Aceptar parcial» marcados, el modo es lo que se ve y lo que manda."""

    def test_una_parcial_guardada_que_pasa_a_total(self, client, glosa, db_session):
        _con_estado(db_session, glosa, valor_aceptado=200_000, estado="PARCIALMENTE_ACEPTADA")
        r = _reanalizar(client, glosa, modo_respuesta="aceptar_total", valor_aceptado="200000")
        assert r.status_code == 200, r.text
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == OBJETADO
        assert glosa.estado == "ACEPTADA"
        assert glosa.codigo_respuesta == "RE9702"

    def test_una_parcial_guardada_que_pasa_a_otra_parcial(self, client, glosa, db_session, motor):
        _con_estado(db_session, glosa, valor_aceptado=200_000, estado="PARCIALMENTE_ACEPTADA")
        r = _reanalizar(
            client,
            glosa,
            modo_respuesta="aceptar_parcial",
            valor_aceptado="200000",
            valor_aceptado_parcial=300_000,
        )
        assert r.status_code == 200, r.text
        assert motor.recibido.valor_aceptado_parcial == 300_000
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 300_000

    def test_sin_valor_el_total_tampoco_toma_lo_guardado(self, client, glosa, db_session):
        """El panel viejo manda solo el modo: el servidor usaba lo guardado."""
        _con_estado(db_session, glosa, valor_aceptado=200_000, estado="PARCIALMENTE_ACEPTADA")
        r = _reanalizar(client, glosa, modo_respuesta="aceptar_total")
        assert r.status_code == 200, r.text
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == OBJETADO


class TestNoSeAceptaMasDeLoObjetado:
    def test_un_cero_de_mas(self, client, glosa, db_session):
        r = _reanalizar(client, glosa, modo_respuesta="defender", valor_aceptado="8.040.000")
        assert r.status_code == 422, r.text
        assert "804.000" in r.json()["detail"]
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 0


class TestSinObjetadoNoSeAdivinaLaPlata:
    """Una glosa sin valor objetado (ni en la fila ni en el texto) no se acepta:
    no se sabe si es total o parcial (el caso del 20-08)."""

    @pytest.fixture
    def sin_cifra(self, db_session, glosa):
        _con_estado(
            db_session,
            glosa,
            valor_objetado=0,
            texto_glosa_original="AU0601 - SERVICIO SIN AUTORIZACION PREVIA DE LA ENTIDAD",
        )
        return glosa

    @pytest.mark.parametrize(
        "cuerpo",
        [
            {"modo_respuesta": "aceptar_total"},
            {"modo_respuesta": "aceptar_parcial", "valor_aceptado_parcial": 80_000},
            {"modo_respuesta": "defender", "valor_aceptado": "80000"},
        ],
    )
    def test_se_niega_con_un_mensaje(self, client, sin_cifra, db_session, cuerpo):
        r = _reanalizar(client, sin_cifra, **cuerpo)
        assert r.status_code == 422, r.text
        assert "objetado" in r.json()["detail"].lower()
        db_session.refresh(sin_cifra)
        assert sin_cifra.valor_aceptado == 0

    def test_defender_sin_plata_sigue(self, client, sin_cifra):
        assert client.post(f"/glosas/{sin_cifra.id}/reanalizar", json={}).status_code == 200


class TestVariasCausalesEnElTexto:
    """Una glosa pegada con varias causales (COOSALUD) no tiene filas de
    conceptos, pero tampoco se acepta en bloque: el papel de aceptación solo
    nombra el código principal."""

    def test_aceptar_todo_se_niega(self, client, glosa, db_session):
        _con_estado(
            db_session,
            glosa,
            valor_objetado=480_000,
            texto_glosa_original=(
                "TA0801 TARIFA Valor objetado: $ 96.000 - SO0801 SOPORTE Valor objetado: $ 384.000"
            ),
        )
        r = _reanalizar(client, glosa, modo_respuesta="aceptar_total")
        assert r.status_code == 422, r.text
        assert "TA0801" in r.json()["detail"] and "SO0801" in r.json()["detail"]


class TestPensarAFondoAlReanalizar:
    """MP-06: «Pensar a fondo» vale para UN análisis, también si es re-análisis."""

    def test_llega_al_motor(self, client, glosa, motor, monkeypatch):
        from app.services import preferencia_ia as pref
        import app.api.routers.glosas as glosas_mod

        visto = {}
        original = glosas_mod.GlosaService

        class _ConPreferencia(original):
            async def analizar(self, *a, **k):
                visto["profundo"] = pref.pensar_a_fondo()
                return await super().analizar(*a, **k)

        monkeypatch.setattr(glosas_mod, "GlosaService", _ConPreferencia)
        r = _reanalizar(client, glosa, modo_ia="profundo")
        assert r.status_code == 200, r.text
        assert visto["profundo"] is True


class TestElPapelDeLaAceptacion:
    """«ESE HUS ACEPTA LA GLOSA APLICADA BAJO POR $ 804.000»: la red que saca la
    causal presentada como código del servicio se comía «EL CÓDIGO AU0601».
    Se arregla el dato (la plantilla), como en `parrafo_aceptacion_parcial`."""

    def test_la_total_nombra_la_glosa(self):
        from app.services.glosa_service import (
            _quitar_causal_propia_del_cuerpo,
            generar_texto_aceptacion_total,
        )

        texto = generar_texto_aceptacion_total("AU0601", "$ 804.000")
        assert "ESE HUS ACEPTA LA GLOSA AU0601 POR $ 804.000" in texto
        assert _quitar_causal_propia_del_cuerpo(texto, "AU0601") == texto
        assert "BAJO" not in texto

    def test_la_parcial_nombra_la_glosa(self):
        from app.services.glosa_service import (
            _quitar_causal_propia_del_cuerpo,
            generar_texto_aceptacion_parcial,
        )

        texto = generar_texto_aceptacion_parcial("AU0601", 804_000, 200_000)
        assert "ESE HUS ACEPTA PARCIALMENTE LA GLOSA AU0601." in texto
        assert _quitar_causal_propia_del_cuerpo(texto, "AU0601") == texto


def _plata(resultado, modo, valor_aceptado="0", parcial=0, tabla=""):
    from app.api.routers.analizar import _plata_del_escrito

    data = SimpleNamespace(modo_respuesta=modo, valor_aceptado_parcial=parcial)
    return _plata_del_escrito(
        resultado,
        data,
        eps="COOSALUD",
        valor_aceptado=valor_aceptado,
        tabla_excel=tabla,
        contexto_pdf="",
        req_id="prueba",
        con_banner_tarifa=False,
    )


def _resultado(objetado="$ 804.000", dictamen="<div>papel del motor</div>", **extra):
    return SimpleNamespace(
        valor_objetado=objetado,
        dictamen=dictamen,
        codigo_glosa="AU0601",
        tipo="RESPUESTA RE9901",
        bloqueado_para_radicar=False,
        motivos_bloqueo=[],
        faltan_datos=None,
        correcciones=[],
        **extra,
    )


class TestLaPlataDeAnalizar:
    def test_aceptar_100_con_un_valor_escondido_en_el_campo(self):
        plata = _plata(_resultado(), "aceptar_total", valor_aceptado="100000")
        assert plata["val_ac"] == OBJETADO
        assert plata["estado"] == "ACEPTADA"

    def test_aceptar_parcial_con_un_valor_escondido_en_el_campo(self):
        plata = _plata(_resultado(), "aceptar_parcial", valor_aceptado="100000", parcial=300_000)
        assert plata["val_ac"] == 300_000
        assert plata["estado"] == "PARCIALMENTE_ACEPTADA"

    @pytest.mark.parametrize("modo, parcial", [("aceptar_parcial", 80_000), ("aceptar_total", 0)])
    def test_aceptar_sin_objetado_no_se_guarda(self, modo, parcial):
        """«Aceptar parcial» se volvía una aceptación TOTAL por lo aceptado, y
        «Aceptar 100 %» quedaba con $0 y RE9702. No se guarda nada."""
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as e:
            _plata(_resultado(objetado="$ 0.00"), modo, parcial=parcial, tabla="AU0601 SIN AUT")
        assert e.value.status_code == 422
        assert "objetado" in e.value.detail.lower()

    def test_lo_aceptado_no_pasa_lo_objetado(self):
        """Segunda revisión del 19-10: antes quedaba NO LISTO solo en la
        respuesta y la base guardaba los $85.000. No se recorta a ciegas ni se
        guarda: se niega, como en re-analizar, y el gestor lo corrige."""
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as e:
            _plata(_resultado(objetado="$ 4.500"), "defender", valor_aceptado="85000")
        assert e.value.status_code == 422
        assert "pasa lo objetado" in e.value.detail

    def test_aceptar_100_con_varias_causales_se_niega(self):
        from fastapi import HTTPException

        r = _resultado(objetado="$ 96.000", valor_objetado_glosa="$ 384.000")
        with pytest.raises(HTTPException) as e:
            _plata(
                r,
                "aceptar_total",
                tabla="TA0801 TARIFA Valor objetado: $ 96.000 - SO0801 SOPORTE Valor objetado: $ 384.000",
            )
        assert e.value.status_code == 422
        assert "SO0801" in e.value.detail
