"""La misma glosa en varios renglones se contesta una vez (MG-24, 24-11-2026).

Yesid, a «¿Cómo quiere que el motor responda los renglones con la misma glosa?»:
«Una vez por glosa igual (Recomendado)». «Analizar todos» analiza un renglón por
grupo, con el texto del grupo, y `respuesta_del_concepto.copiar_al_grupo` le pasa
la respuesta a los demás renglones (`/analizar/copiar-al-grupo`), cada uno con su
plata. El PDF lleva una hoja por grupo, con la suma de sus renglones: SEGUROS DEL
ESTADO saldría con 136 hojas iguales.

Factura inventada: ninguna cifra, nombre ni texto es de un paciente. La pantalla
la prueba `tests/test_frontend/test_analizar_todos_una_vez_por_glosa.py`.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routers import analizar as router
from app.database import Base
from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord
from app.models.schemas import CopiaAlGrupoIn, GlosaInput, GlosaResult
from app.services import respuesta_del_concepto as rdc

FACTURA = "HUS0000990077"
ENTIDAD = "EPS DE PRUEBA S.A.S."
OCULTA = "DUPLICADA_OCULTA"
USUARIO = SimpleNamespace(id=7, email="gestor@prueba.local", nombre="GESTOR", rol="AUDITOR")
OBS = "SERVICIO NO CUBIERTO POR EL PLAN DE BENEFICIOS"

CONCEPTOS = [
    # código, CUPS, servicio, valor, observación de la entidad
    ("CO0701", "890201", "CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL", 50000.0, OBS),
    ("CO0701", "903841", "GLUCOSA EN SUERO", 10000.0, OBS),
    ("CO0601", "902210", "HEMOGRAMA", 20000.0, "OTRA CAUSA DE LA ENTIDAD"),
    ("CO0701", "903895", "CREATININA EN SUERO", 15000.0, OBS),
]


@pytest.fixture()
def db():
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    ses = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    yield ses
    ses.close()


@pytest.fixture()
def libro(db):
    g = GlosaRecord(
        eps=ENTIDAD,
        tercero_nombre=ENTIDAD,
        factura=FACTURA,
        numero_radicado="199000",
        codigo_glosa="CO0701",
        valor_objetado=95000.0,
        etapa="INICIAL",
        estado="RADICADA",
        workflow_state="RADICADA",
        fecha_recepcion=datetime(2026, 11, 9),
    )
    db.add(g)
    db.commit()
    for cod, cups, serv, valor, obs in CONCEPTOS:
        db.add(
            ConceptoGlosaRecord(
                glosa_id=g.id,
                factura=FACTURA,
                codigo_glosa=cod,
                nombre_glosa="Cobertura",
                cups_codigo=cups,
                cups_descripcion=serv,
                valor_objetado=valor,
                observacion_eps=obs,
            )
        )
    db.commit()
    return g


def _conceptos(db, libro) -> list[ConceptoGlosaRecord]:
    return (
        db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == libro.id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )


def _escrito(cual: str) -> str:
    return (
        f"<p>ESE HUS NO ACEPTA LA GLOSA. RESPUESTA {cual}. EL SERVICIO ESTÁ CUBIERTO POR EL "
        "PLAN DE BENEFICIOS Y SE PRESTÓ CONFORME A LA ORDEN MÉDICA.</p>"
    )


def _pesos(v: float) -> str:
    return f"$ {int(v):,}".replace(",", ".")


def _analizar(db, concepto, dictamen: str, *, texto: str, valor: float):
    """El camino de guardado de verdad, como lo llama `/analizar`."""
    resultado = GlosaResult(
        tipo="RESPUESTA RE9901",
        resumen="defensa",
        dictamen=dictamen,
        codigo_glosa=concepto.codigo_glosa,
        valor_objetado=_pesos(valor),
        paciente="",
        mensaje_tiempo="",
        color_tiempo="",
        verificacion_citas={"verificado": True, "total_citas": 0, "issues": []},
    )
    data = GlosaInput(
        eps=ENTIDAD, etapa="INICIAL", tabla_excel=texto, numero_factura=FACTURA, valor_aceptado="0"
    )
    r = asyncio.run(
        router._persistir_y_responder(
            db, resultado, ENTIDAD, "INICIAL", "0", texto, "", FACTURA, None, data, USUARIO,
            "prueba-mg22", concepto_id=str(concepto.id),
        )
    )  # fmt: skip
    return db.get(GlosaRecord, r.glosa_id)


def _texto_del_grupo(conceptos) -> str:
    """El que arma la pantalla (`_textoDelGrupo`)."""
    total = sum(c.valor_objetado for c in conceptos)
    servicios = "; ".join(f"CUPS {c.cups_codigo} {c.cups_descripcion}" for c in conceptos)
    return (
        f"CO0701 - Cobertura - LA MISMA GLOSA EN {len(conceptos)} RENGLONES DE LA FACTURA: "
        f"{servicios} - Valor objetado: {_pesos(total)} - {OBS}"
    )


@pytest.fixture()
def grupo(db, libro):
    """El renglón 1 se analiza por el grupo (1, 2 y 4) y se copia a los otros dos."""
    c1, c2, c3, c4 = _conceptos(db, libro)
    origen = _analizar(
        db, c1, _escrito("DEL GRUPO"), texto=_texto_del_grupo([c1, c2, c4]), valor=75000
    )
    r = rdc.copiar_al_grupo(db, origen, [c2.id, c3.id, c4.id], quien=USUARIO.email)
    return SimpleNamespace(origen=origen, r=r, c=(c1, c2, c3, c4))


# ── 1. La copia ──────────────────────────────────────────────────────────────


class TestLaCopia:
    def test_copia_a_los_de_la_misma_glosa_y_no_a_los_demas(self, db, grupo):
        c1, c2, c3, c4 = grupo.c
        assert [x["concepto_id"] for x in grupo.r["copiados"]] == [c2.id, c4.id]
        assert [x["concepto_id"] for x in grupo.r["saltados"]] == [c3.id]
        assert "no es la misma glosa" in grupo.r["saltados"][0]["motivo"]

    def test_cada_renglon_queda_con_su_glosa_oculta_y_su_plata(self, db, grupo):
        c1, c2, c3, c4 = grupo.c
        for c in (c2, c4):
            copia = rdc.glosa_que_lo_contesta(db, c)
            assert copia.estado == OCULTA
            assert copia.dictamen == grupo.origen.dictamen
            assert copia.valor_objetado == c.valor_objetado
            assert copia.valor_aceptado == 0
            assert copia.codigo_respuesta == grupo.origen.codigo_respuesta
            assert copia.observacion_eps == c.observacion_eps

    def test_el_concepto_queda_con_el_escrito(self, db, grupo):
        c1, c2, c3, c4 = grupo.c
        for c in (c1, c2, c4):
            db.refresh(c)
            assert c.dictamen_html == grupo.origen.dictamen
        db.refresh(c3)
        assert not c3.dictamen_html

    def test_el_analizado_vuelve_a_la_plata_de_su_renglon(self, db, grupo):
        """Se analizó con el valor del grupo ($ 75.000); su renglón vale $ 50.000."""
        db.refresh(grupo.origen)
        assert grupo.origen.valor_objetado == 50000.0

    def test_queda_quien_copio_de_quien(self, db, grupo):
        c1, c2, c3, c4 = grupo.c
        notas = (
            db.query(AuditLogRecord)
            .filter(AuditLogRecord.accion == rdc.ACCION_GRUPO)
            .order_by(AuditLogRecord.id)
            .all()
        )
        assert [n.valor_nuevo for n in notas] == [f"GL-{grupo.origen.id}"] * 2
        assert {n.registro_id for n in notas} == {
            rdc.glosa_que_lo_contesta(db, c2).id,
            rdc.glosa_que_lo_contesta(db, c4).id,
        }

    def test_copiar_otra_vez_no_crea_otra_glosa(self, db, grupo):
        c1, c2, c3, c4 = grupo.c
        antes = db.query(GlosaRecord).count()
        rdc.copiar_al_grupo(db, grupo.origen, [c2.id, c4.id], quien=USUARIO.email)
        assert db.query(GlosaRecord).count() == antes


# ── 2. Lo que no se copia ───────────────────────────────────────────────────


class TestLoQueNoSeCopia:
    def test_el_renglon_con_la_decision_de_la_entidad(self, db, grupo):
        c1, c2, c3, c4 = grupo.c
        copia = rdc.glosa_que_lo_contesta(db, c4)
        copia.decision_eps = "LEVANTADA"
        db.commit()
        r = rdc.copiar_al_grupo(db, grupo.origen, [c2.id, c4.id], quien=USUARIO.email)
        assert [x["concepto_id"] for x in r["copiados"]] == [c2.id]
        assert "ya tiene la decisión de la entidad (LEVANTADA)" in r["saltados"][0]["motivo"]

    def test_una_aceptacion_parcial_no_se_reparte(self, db, grupo):
        c1, c2, c3, c4 = grupo.c
        grupo.origen.valor_aceptado = 20000.0
        grupo.origen.valor_objetado = 50000.0
        db.commit()
        with pytest.raises(ValueError):
            rdc.copiar_al_grupo(db, grupo.origen, [c2.id], quien=USUARIO.email)

    def test_una_glosa_que_no_contesta_un_renglon(self, db, libro):
        with pytest.raises(ValueError):
            rdc.copiar_al_grupo(db, libro, [1], quien=USUARIO.email)


# ── 3. El papel ─────────────────────────────────────────────────────────────


class TestElPapel:
    def test_una_hoja_por_grupo_con_la_suma(self, db, libro, grupo):
        c1, c2, c3, c4 = grupo.c
        _analizar(db, c3, _escrito("DEL HEMOGRAMA"), texto="CO0601 - OTRA", valor=20000)
        hojas, faltan = rdc.papel_de_la_glosa_del_libro(db, libro)
        assert faltan == []
        assert [(h.codigo_glosa, h.valor_objetado) for h in hojas] == [
            ("CO0701", 75000.0),
            ("CO0601", 20000.0),
        ]
        assert hojas[0].renglones == 3

    def test_lo_que_falta_es_solo_lo_que_no_tiene_respuesta(self, db, libro, grupo):
        hojas, faltan = rdc.papel_de_la_glosa_del_libro(db, libro)
        assert [f["codigo_glosa"] for f in faltan] == ["CO0601"]
        assert len(hojas) == 1

    def test_dos_escritos_iguales_sin_grupo_no_se_juntan(self, db, libro):
        """Dos renglones contestados cada uno con su análisis: aunque el texto sea el
        mismo (una aceptación con la misma cifra), van en su hoja."""
        c1, c2, c3, c4 = _conceptos(db, libro)
        for c in (c1, c2, c3, c4):
            _analizar(
                db, c, _escrito("IGUAL"), texto=f"{c.codigo_glosa} - X", valor=c.valor_objetado
            )
        hojas, _ = rdc.papel_de_la_glosa_del_libro(db, libro)
        assert len(hojas) == 4

    def test_el_renglon_que_se_volvio_a_analizar_va_en_su_hoja(self, db, libro, grupo):
        c1, c2, c3, c4 = grupo.c
        _analizar(db, c4, _escrito("SOLO DE LA CREATININA"), texto="CO0701 - Y", valor=15000)
        hojas, _ = rdc.papel_de_la_glosa_del_libro(db, libro)
        assert sorted(h.valor_objetado for h in hojas) == [15000.0, 60000.0]

    def test_el_consolidado_del_lote_suma_el_grupo(self, db, grupo):
        hojas = rdc.hojas_del_consolidado(db, [grupo.origen])
        assert [h.valor_objetado for h in hojas] == [75000.0]

    def test_el_consolidado_no_dice_que_faltan_los_del_grupo(self, db, grupo):
        faltan = rdc.faltantes_del_consolidado(db, [grupo.origen])
        assert [f["codigo_glosa"] for f in faltan] == ["CO0601"]


# ── 4. «Refinar» el que se analizó ──────────────────────────────────────────


class TestElRefinar:
    def test_el_refinado_pasa_al_grupo(self, db, grupo):
        c1, c2, c3, c4 = grupo.c
        antes = grupo.origen.dictamen
        grupo.origen.dictamen = _escrito("REFINADA")
        db.commit()
        n = rdc.pasar_el_cambio_a_los_gemelos(db, grupo.origen, antes=antes, quien=USUARIO.email)
        assert n == 2
        for c in (c2, c4):
            db.refresh(c)
            assert c.dictamen_html == _escrito("REFINADA")

    def test_no_pisa_el_renglon_que_ya_tiene_otro_escrito(self, db, grupo):
        c1, c2, c3, c4 = grupo.c
        _analizar(db, c4, _escrito("SOLO DE LA CREATININA"), texto="CO0701 - Y", valor=15000)
        antes = grupo.origen.dictamen
        grupo.origen.dictamen = _escrito("REFINADA")
        db.commit()
        assert rdc.pasar_el_cambio_a_los_gemelos(db, grupo.origen, antes=antes, quien="x") == 1
        db.refresh(c4)
        assert c4.dictamen_html == _escrito("SOLO DE LA CREATININA")


# ── 5. El servicio de la pantalla ───────────────────────────────────────────


class TestElServicio:
    def test_responde_lo_copiado_y_lo_saltado(self, db, libro):
        c1, c2, c3, c4 = _conceptos(db, libro)
        origen = _analizar(
            db, c1, _escrito("DEL GRUPO"), texto=_texto_del_grupo([c1, c2]), valor=60000
        )
        r = asyncio.run(
            router.copiar_respuesta_al_grupo(
                CopiaAlGrupoIn(glosa_id=origen.id, conceptos=[c2.id, c3.id]),
                current_user=USUARIO,
                db=db,
            )
        )
        assert [x["concepto_id"] for x in r["copiados"]] == [c2.id]
        assert [x["concepto_id"] for x in r["saltados"]] == [c3.id]

    def test_sin_la_glosa_de_origen(self, db, libro):
        with pytest.raises(HTTPException) as e:
            asyncio.run(
                router.copiar_respuesta_al_grupo(
                    CopiaAlGrupoIn(glosa_id=99999, conceptos=[1]), current_user=USUARIO, db=db
                )
            )
        assert e.value.status_code == 404

    def test_con_una_glosa_que_no_se_puede_copiar(self, db, libro):
        with pytest.raises(HTTPException) as e:
            asyncio.run(
                router.copiar_respuesta_al_grupo(
                    CopiaAlGrupoIn(glosa_id=libro.id, conceptos=[1]), current_user=USUARIO, db=db
                )
            )
        assert e.value.status_code == 422


class TestElRefinarDeLaPantalla:
    """El botón «Refinar» del lote llama a `/glosas/{id}/refinar` con la glosa que
    se analizó por el grupo: el refinado llega también a los demás renglones, y la
    respuesta dice a cuántos."""

    def test_el_refinar_del_lote_pasa_al_grupo(self, db, grupo, monkeypatch):
        from app.api.routers import glosas as glosas_router
        from app.services.glosa_service import GlosaService

        async def _refinado(self, dictamen_actual_html, mensaje_usuario, eps="", codigo=""):
            return "ESE HUS NO ACEPTA LA GLOSA. ARGUMENTO REFINADO PARA TODO EL GRUPO."

        monkeypatch.setattr(GlosaService, "refinar_dictamen", _refinado)
        # 08-12-2026 (Fase 3.4 de la auditoría): «Refinar» tiene tope por minuto, y el
        # tope (slowapi) exige una petición de verdad, como `test_auth_audit.py`.
        from starlette.requests import Request

        peticion = Request(
            {
                "type": "http",
                "method": "POST",
                "path": f"/glosas/{grupo.origen.id}/refinar",
                "headers": [],
                "client": ("127.0.0.1", 0),
                "query_string": b"",
            }
        )
        r = asyncio.run(
            glosas_router.refinar_dictamen_endpoint(
                request=peticion,
                glosa_id=grupo.origen.id,
                data=glosas_router.RefinarRequest(mensaje="más corto", guardar=True),
                db=db,
                current_user=USUARIO,
                _cupo_ia=None,
            )
        )
        assert r["gemelos"] == 2
        c1, c2, c3, c4 = grupo.c
        for c in (c2, c4):
            db.refresh(c)
            assert "ARGUMENTO REFINADO PARA TODO EL GRUPO" in c.dictamen_html


class TestElValorDelRenglonAlFinal:
    """24-11-2026, la medición del libro del 17-11: SALUD TOTAL le pega al final de la
    objeción SO3601 el valor de cada renglón («…FACTURA TOPE SOAT$47800»), y la misma
    objeción quedaba en 181 grupos de la HUS0000566818: 181 análisis por una."""

    OBS = (
        "SO3601 Se solicita factura tope soat ya que al verificarla no cumple con "
        "estandares establecidos en el articulo 617 del Estatuto Tributario"
    )

    def _c(self, obs, valor, codigo="SO3601", cups="890308", glosa_id=1):
        return SimpleNamespace(
            id=valor,
            glosa_id=glosa_id,
            codigo_glosa=codigo,
            observacion_eps=obs,
            cups_codigo=cups,
            valor_objetado=valor,
        )

    def test_el_valor_del_renglon_no_separa(self):
        from app.services.respuesta_del_concepto import llave_del_grupo

        a = llave_del_grupo(self._c(self.OBS + "$47800", 47800))
        b = llave_del_grupo(self._c(self.OBS + "$111400", 111400, cups="890426"))
        c = llave_del_grupo(self._c(self.OBS + " $ 222.800,00", 222800.0))
        assert a == b == c

    def test_pegada_a_la_palabra_no_separa_aunque_sea_la_suma(self):
        """En 129 de los 181 grupos la cifra es la suma de varios renglones."""
        from app.services.respuesta_del_concepto import llave_del_grupo

        a = llave_del_grupo(self._c(self.OBS + "$47800", 47800))
        b = llave_del_grupo(self._c(self.OBS + "$222800", 111400))
        assert a == b

    def test_con_espacio_y_otra_cifra_si_separa(self):
        from app.services.respuesta_del_concepto import llave_del_grupo

        a = llave_del_grupo(self._c(self.OBS + " $ 47800", 47800))
        b = llave_del_grupo(self._c(self.OBS + " $ 99", 111400))
        assert a != b

    def test_en_las_de_tarifa_sigue_contando_el_servicio(self):
        from app.services.respuesta_del_concepto import llave_del_grupo

        a = llave_del_grupo(self._c("MAYOR VALOR$5000", 5000, codigo="TA0101", cups="106M02"))
        b = llave_del_grupo(self._c("MAYOR VALOR$6000", 6000, codigo="TA0101", cups="107M02"))
        assert a != b

    def test_la_cifra_en_medio_no_se_toca(self):
        from app.services.respuesta_del_concepto import _sin_el_valor_del_renglon

        texto = "FACTURA PARCIAL POR VALOR DE $35.009.352 QUE NO AGOTA EL TOPE"
        assert _sin_el_valor_del_renglon(texto, 35009352) == texto
