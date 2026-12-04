"""El robot que re-analiza las glosas de aseguradora que quedaron como EXTEMPORANEA.

30-11-2026. Yesid, con la lista de la base del PC (39 glosas de aseguradora con el texto
fijo de extemporánea): «ARMA EL ROBOT DE LOTE PARA REANALIZAR LAS 39».

Lo que se prueba:

- cuáles toma (las EXTEMPORANEA de aseguradora) y cuáles no toca: las ya radicadas, las
  que tienen la decisión de la entidad o nota crédito, las EPS y Mutual Ser;
- sin opciones solo lee y no llama a la IA; --piloto hace UNA; --aplicar todas;
- si se corta, se vuelve a correr y no repite; tres fallas seguidas de la IA lo paran;
- con el motor de verdad (la IA reemplazada por un texto fijo): la #9445 queda
  RESPONDIDA, con un escrito normal y sin RE9502. Una EPS extemporánea re-analizada
  sigue EXTEMPORANEA y con RE9502 (`_estado_tras_reanalizar`).
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.api.routers.glosas as glosas_mod
from app.database import Base
from app.models.db import GlosaRecord, UsuarioRecord
from tools import reanalizar_aseguradoras_extemporaneas as robot

TEXTO_BOLIVAR = (
    "FA0101 - FACTURACION - FACTURA EXCEDE LOS TOPES AUTORIZADOS. - Valor objetado: "
    "$ 54.825 - Mediante NC 258828 la IPS acepta glosa parcial a la factura "
    "HUS0000220099 por valor de 9.675, se aplica, se reitera excedente bajo el mismo "
    "concepto, no cubierto por auditoria de campo además reclamo prescrito."
)
TEXTO_FIJO_VIEJO = (
    "<p>ESE HUS NO ACEPTA GLOSA EXTEMPORANEA. LA GLOSA SE FORMULÓ POR FUERA DE LOS "
    "VEINTE (20) DÍAS HÁBILES DEL ARTÍCULO 57 DE LA LEY 1438 DE 2011.</p>"
)


def _fecha(a, m, d):
    return datetime(a, m, d, tzinfo=timezone.utc)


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


def _glosa(gid, eps, **kw):
    base = dict(
        id=gid,
        eps=eps,
        factura=f"HUS00005{gid:05d}",
        estado="EXTEMPORANEA",
        codigo_respuesta="RE9502",
        codigo_glosa="FA0101",
        valor_objetado=100_000.0,
        valor_aceptado=0.0,
        etapa="RESPUESTA",
        dictamen=TEXTO_FIJO_VIEJO,
        texto_glosa_original=TEXTO_BOLIVAR,
    )
    base.update(kw)
    return GlosaRecord(**base)


@pytest.fixture
def base(db_session):
    """La foto de la base del PC, en chiquito."""
    db_session.add_all(
        [
            UsuarioRecord(
                id=1,
                email="admin.prueba@ejemplo.test",
                nombre="Admin",
                rol="SUPER_ADMIN",
                activo=1,
            ),
            _glosa(
                9445,
                "SEGUROS COMERCIALES BOLIVAR S.A. SOAT - UVT",
                factura="HUS0000220099",
                valor_objetado=54_825.0,
                fecha_radicacion_factura=_fecha(2023, 12, 19),
                fecha_recepcion=_fecha(2026, 11, 10),
            ),
            _glosa(7063, "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB"),
            _glosa(8042, "AXA COLPATRIA SEGUROS S.A. SOAT UVB", radicado_en=_fecha(2026, 11, 20)),
            _glosa(6859, "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB", decision_eps="LEVANTADA"),
            _glosa(
                6861,
                "LA PREVISORA S A COMPAÑIA DE SEGUROS SOAT UVB",
                numero_nota_credito="NC-9",
            ),
            # No son de aseguradora o ya no están como EXTEMPORANEA: no se toman.
            _glosa(5001, "NUEVA EPS"),
            _glosa(
                6953,
                "MUTUAL SER EPS",
                tercero_nombre="ASOCIACION MUTUAL SER EMPRESA SOLIDARIA DE SALUD ESS",
            ),
            _glosa(8100, "AXA COLPATRIA SEGUROS S.A. SOAT UVB", estado="RESPONDIDA"),
        ]
    )
    db_session.commit()
    return db_session


@pytest.fixture
def con_la_base(base, monkeypatch):
    """El robot abre la sesión de la base de prueba."""
    import app.database

    monkeypatch.setattr(app.database, "SessionLocal", lambda: base)
    return base


@pytest.fixture
def motor_falso(monkeypatch):
    """Reemplaza el re-análisis: deja la glosa RESPONDIDA y RE9901, y anota cuál."""
    llamadas: list[int] = []
    # `veredicto`: lo que guarda el motor al calificar (`veredicto_guardado.guardar`).
    estado = SimpleNamespace(llamadas=llamadas, falla=None, veredicto=None)

    async def _falso(
        glosa_id, data, db, usuario, al_esperar_el_indice=None, al_leer_los_soportes=None
    ):
        llamadas.append(glosa_id)
        if estado.falla:
            raise estado.falla(glosa_id)
        g = db.get(GlosaRecord, glosa_id)
        g.estado = "RESPONDIDA"
        g.codigo_respuesta = "RE9901"
        g.dictamen = "<p>ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO TOTAL.</p>"
        if estado.veredicto:
            from app.services.veredicto_guardado import guardar

            guardar(g, SimpleNamespace(soportes_citados=None, **estado.veredicto), g.dictamen)
        db.commit()
        return {"glosa_id": glosa_id}

    monkeypatch.setattr(glosas_mod, "_reanalizar_impl", _falso)
    return estado


def _filas(ruta, hoja):
    wb = load_workbook(ruta)
    return list(wb[hoja].iter_rows(min_row=2, values_only=True))


# ─── Cuáles toma ──────────────────────────────────────────────────────────


class TestCualesToma:
    def test_las_extemporaneas_de_aseguradora(self, base):
        ids = [g.id for g in robot.las_de_aseguradora(base)]
        assert ids == [6859, 6861, 7063, 8042, 9445]

    def test_que_hace_con_cada_una(self, base):
        clases = {g.id: robot.clasificar(g) for g in robot.las_de_aseguradora(base)}
        assert clases == {
            9445: robot.PENDIENTE,
            7063: robot.PENDIENTE,
            8042: robot.YA_RADICADA,
            6859: robot.CON_DECISION,
            6861: robot.CON_NOTA,
        }

    def test_solo_una_aseguradora(self, base):
        assert [g.id for g in robot.las_de_aseguradora(base, entidad="AXA")] == [8042]

    def test_el_piloto_es_la_9445(self, base):
        pendientes = [
            g for g in robot.las_de_aseguradora(base) if robot.clasificar(g) == "PENDIENTE"
        ]
        assert robot.escoger_piloto(pendientes).id == 9445
        assert robot.escoger_piloto(pendientes, 7063).id == 7063
        assert robot.escoger_piloto(pendientes, 8042) is None

    def test_a_nombre_de_quien(self, base):
        assert robot.usuario_del_robot(base).email == "admin.prueba@ejemplo.test"
        assert robot.usuario_del_robot(base, "ADMIN.PRUEBA@ejemplo.test").id == 1
        assert robot.usuario_del_robot(base, "otro@ejemplo.test") is None


# ─── Lo que hace ──────────────────────────────────────────────────────────


class TestLoQueHace:
    def test_sin_opciones_solo_lee_y_no_llama_a_la_ia(self, con_la_base, motor_falso, tmp_path):
        ruta = tmp_path / "lista.xlsx"
        assert robot.main(["--lista", str(ruta)]) == 0
        assert motor_falso.llamadas == []
        assert con_la_base.get(GlosaRecord, 9445).estado == "EXTEMPORANEA"
        todas = _filas(ruta, "TODAS")
        assert len(todas) == 5
        assert ("GL-8042", "YA RADICADA") in {(f[0], f[6]) for f in todas}

    def test_piloto_hace_solo_la_9445(self, con_la_base, motor_falso, tmp_path):
        ruta = tmp_path / "lista.xlsx"
        assert robot.main(["--piloto", "--lista", str(ruta)]) == 0
        assert motor_falso.llamadas == [9445]
        assert con_la_base.get(GlosaRecord, 7063).estado == "EXTEMPORANEA"
        (fila,) = _filas(ruta, "LO QUE HIZO")
        assert fila[0] == "GL-9445" and fila[5] == "RE9502" and fila[6] == "RE9901"
        assert fila[7] == "RESPONDIDA" and fila[9] == "RE-ANALIZADA"

    def test_piloto_con_otra_glosa(self, con_la_base, motor_falso, tmp_path):
        assert robot.main(["--piloto", "--glosa", "7063", "--lista", str(tmp_path / "l.xlsx")]) == 0
        assert motor_falso.llamadas == [7063]

    def test_piloto_con_una_que_no_esta_pendiente(self, con_la_base, motor_falso, tmp_path):
        assert robot.main(["--piloto", "--glosa", "8042", "--lista", str(tmp_path / "l.xlsx")]) == 2
        assert motor_falso.llamadas == []

    def test_aplicar_hace_las_pendientes_y_no_toca_las_demas(
        self, con_la_base, motor_falso, tmp_path
    ):
        assert robot.main(["--aplicar", "--lista", str(tmp_path / "l.xlsx")]) == 0
        assert motor_falso.llamadas == [7063, 9445]
        for gid in (8042, 6859, 6861, 5001, 6953):
            g = con_la_base.get(GlosaRecord, gid)
            assert g.estado == "EXTEMPORANEA" and g.codigo_respuesta == "RE9502", gid

    def test_si_se_vuelve_a_correr_no_repite(self, con_la_base, motor_falso, tmp_path):
        assert robot.main(["--aplicar", "--lista", str(tmp_path / "1.xlsx")]) == 0
        motor_falso.llamadas.clear()
        assert robot.main(["--aplicar", "--lista", str(tmp_path / "2.xlsx")]) == 0
        assert motor_falso.llamadas == []

    def test_tres_fallas_seguidas_de_la_ia_lo_paran(self, con_la_base, motor_falso, tmp_path):
        con_la_base.add_all(
            [_glosa(g, "AXA COLPATRIA SEGUROS S.A. SOAT UVB") for g in (9901, 9902, 9903)]
        )
        con_la_base.commit()
        motor_falso.falla = lambda gid: HTTPException(503, "La IA no está disponible")
        ruta = tmp_path / "l.xlsx"
        assert robot.main(["--aplicar", "--lista", str(ruta)]) == 1
        assert len(motor_falso.llamadas) == 3
        hechas = _filas(ruta, "LO QUE HIZO")
        assert len(hechas) == 3 and all(f[9].startswith("NO SE PUDO") for f in hechas)
        assert con_la_base.get(GlosaRecord, 9445).estado == "EXTEMPORANEA"

    def test_la_ia_no_disponible_del_motor_tambien_lo_para(
        self, con_la_base, motor_falso, tmp_path
    ):
        """El motor avisa con su propio error, no con un 503 (`IANoDisponibleError`)."""
        from app.services.glosa_service import IANoDisponibleError

        con_la_base.add_all(
            [_glosa(g, "AXA COLPATRIA SEGUROS S.A. SOAT UVB") for g in (9901, 9902, 9903)]
        )
        con_la_base.commit()
        motor_falso.falla = lambda gid: IANoDisponibleError("Ningún proveedor de IA respondió")
        assert robot.main(["--aplicar", "--lista", str(tmp_path / "l.xlsx")]) == 1
        assert len(motor_falso.llamadas) == 3

    def test_una_glosa_sin_datos_no_para_el_lote(self, con_la_base, motor_falso, tmp_path):
        from app.services.glosa_service import GlosaSinDatosError

        con_la_base.add_all(
            [_glosa(g, "AXA COLPATRIA SEGUROS S.A. SOAT UVB") for g in (9901, 9902, 9903)]
        )
        con_la_base.commit()
        motor_falso.falla = lambda gid: GlosaSinDatosError("falta la glosa de la entidad")
        assert robot.main(["--aplicar", "--lista", str(tmp_path / "l.xlsx")]) == 1
        assert len(motor_falso.llamadas) == 5

    def test_una_falla_que_no_es_de_la_ia_no_para_el_lote(self, con_la_base, monkeypatch, tmp_path):
        llamadas: list[int] = []

        async def _mixto(glosa_id, data, db, usuario, **kw):
            llamadas.append(glosa_id)
            if glosa_id == 7063:
                raise HTTPException(400, "sin datos para re-analizar")
            g = db.get(GlosaRecord, glosa_id)
            g.estado, g.codigo_respuesta = "RESPONDIDA", "RE9901"
            db.commit()
            return {}

        monkeypatch.setattr(glosas_mod, "_reanalizar_impl", _mixto)
        assert robot.main(["--aplicar", "--lista", str(tmp_path / "l.xlsx")]) == 1
        assert llamadas == [7063, 9445]
        assert con_la_base.get(GlosaRecord, 9445).estado == "RESPONDIDA"
        assert con_la_base.get(GlosaRecord, 7063).estado == "EXTEMPORANEA"

    def test_sin_administrador_no_cambia_nada(self, con_la_base, motor_falso, tmp_path):
        con_la_base.get(UsuarioRecord, 1).rol = "AUDITOR"
        con_la_base.commit()
        assert robot.main(["--aplicar", "--lista", str(tmp_path / "l.xlsx")]) == 2
        assert motor_falso.llamadas == []

    def test_piloto_y_aplicar_a_la_vez_no(self, con_la_base, motor_falso):
        assert robot.main(["--piloto", "--aplicar"]) == 2
        assert motor_falso.llamadas == []


# ─── El Excel (01-12-2026, la corrida del PC del 30-11) ────────────────────

FALTA_SOPORTE = "Falta el soporte de la causal en el expediente"
NO_CONTESTA = "Responde a otra cosa: no contesta lo que la entidad objeta"


def _por_columna(ruta, hoja):
    """Las filas de la hoja como diccionarios, por el nombre de la columna."""
    filas = list(load_workbook(ruta)[hoja].iter_rows(values_only=True))
    return [dict(zip(filas[0], f)) for f in filas[1:]]


class TestElExcel:
    """Yesid, 01-12-2026: «ARREGLA … LA COLUMNA DEL EXCEL»."""

    def test_un_listo_con_lo_que_falta_no_sale_como_no_listo(
        self, con_la_base, motor_falso, tmp_path
    ):
        """Tres LISTO salieron con «POR QUÉ NO ESTÁ LISTO: Falta el soporte…»."""
        motor_falso.veredicto = dict(
            bloqueado_para_radicar=False, motivos_bloqueo=[], faltan_datos=[FALTA_SOPORTE]
        )
        ruta = tmp_path / "l.xlsx"
        assert robot.main(["--piloto", "--lista", str(ruta)]) == 0
        (fila,) = _por_columna(ruta, "LO QUE HIZO")
        assert fila["LISTO / NO LISTO"] == "LISTO"
        assert not fila["POR QUÉ NO ESTÁ LISTO"]
        assert fila["ANTES DE RADICAR, COMPLETE"] == FALTA_SOPORTE

    def test_un_no_listo_lleva_cada_cosa_en_su_columna(self, con_la_base, motor_falso, tmp_path):
        motor_falso.veredicto = dict(
            bloqueado_para_radicar=True,
            motivos_bloqueo=[NO_CONTESTA],
            faltan_datos=[FALTA_SOPORTE],
        )
        ruta = tmp_path / "l.xlsx"
        assert robot.main(["--piloto", "--lista", str(ruta)]) == 0
        (fila,) = _por_columna(ruta, "LO QUE HIZO")
        assert fila["LISTO / NO LISTO"] == "NO_LISTO"
        assert fila["POR QUÉ NO ESTÁ LISTO"] == NO_CONTESTA
        assert fila["ANTES DE RADICAR, COMPLETE"] == FALTA_SOPORTE

    def test_sin_codigo_en_la_glosa_salen_los_de_sus_conceptos(
        self, con_la_base, motor_falso, tmp_path
    ):
        """Las de la recepción de Cartera guardan el código en cada concepto."""
        from app.models.db import ConceptoGlosaRecord

        con_la_base.get(GlosaRecord, 7063).codigo_glosa = None
        con_la_base.add_all(
            [
                ConceptoGlosaRecord(glosa_id=7063, codigo_glosa=c, valor_objetado=1.0)
                for c in ("TA0201", "SO0201", "TA0201", None)
            ]
        )
        con_la_base.commit()
        ruta = tmp_path / "l.xlsx"
        assert robot.main(["--lista", str(ruta)]) == 0
        codigos = {f["GLOSA"]: f["CÓDIGO DE GLOSA"] for f in _por_columna(ruta, "TODAS")}
        assert codigos["GL-7063"] == "TA0201, SO0201"
        # La que sí trae el código en la glosa, con ese.
        assert codigos["GL-9445"] == "FA0101"

    def test_sin_codigo_ni_conceptos_queda_vacio(self, base):
        g = base.get(GlosaRecord, 7063)
        g.codigo_glosa = None
        assert robot.codigos_de_la_glosa(g) == ""


# ─── Con el motor de verdad ───────────────────────────────────────────────

ARGUMENTO = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 A LA FACTURA HUS0000220099. LA NOTA CRÉDITO "
    "258828 ES DE SANEAMIENTO DE CARTERA Y NO UNA ACEPTACIÓN DE GLOSA. SE SOLICITA EL "
    "LEVANTAMIENTO TOTAL DE LA GLOSA Y EL PAGO DE $54.825."
)


@pytest.fixture
def ia_fija(monkeypatch):
    from app.services import resultados_analisis as res
    from app.services.glosa_service import GlosaService

    llamadas: list[str] = []

    async def _ia(self, system, user, eps="", codigo="", **kw):
        llamadas.append(user)
        return (f"<argumento>{ARGUMENTO}</argumento>", "prueba/fija")

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    res._vaciar_para_pruebas()
    yield llamadas
    res._vaciar_para_pruebas()


class TestConElMotorDeVerdad:
    def test_la_9445_queda_respondida_y_como_texto_normal(self, base, ia_fija):
        g = base.get(GlosaRecord, 9445)
        usuario = robot.usuario_del_robot(base)
        fila = asyncio.run(robot.reanalizar_una(base, g, usuario, avisar=lambda m: None))
        assert fila["que_paso"] == "RE-ANALIZADA", fila
        base.refresh(g)
        assert g.estado == "RESPONDIDA"
        assert g.codigo_respuesta and g.codigo_respuesta not in ("RE9502", "RE9501")
        assert "NO ACEPTA GLOSA EXTEMPORANEA" not in (g.dictamen or "").upper()
        assert ia_fija, "la de una aseguradora la escribe la IA"
        assert fila["listo"] in ("LISTO", "NO_LISTO")

    def test_una_eps_extemporanea_sigue_extemporanea(self, base, ia_fija):
        g = _glosa(
            5100,
            "COOSALUD EPS",
            fecha_radicacion_factura=_fecha(2023, 12, 19),
            fecha_recepcion=_fecha(2026, 11, 10),
        )
        base.add(g)
        base.commit()
        usuario = robot.usuario_del_robot(base)
        fila = asyncio.run(robot.reanalizar_una(base, g, usuario, avisar=lambda m: None))
        assert fila["que_paso"] == "RE-ANALIZADA", fila
        base.refresh(g)
        assert g.codigo_respuesta == "RE9502"
        assert g.estado == "EXTEMPORANEA"


# ─── El estado después de re-analizar ─────────────────────────────────────


class TestElEstadoTrasReanalizar:
    def _g(self, estado, decision=None):
        return SimpleNamespace(estado=estado, decision_eps=decision)

    def test_la_extemporanea_que_ya_no_lo_es_queda_respondida(self):
        assert glosas_mod._estado_tras_reanalizar(
            self._g("EXTEMPORANEA"), "RADICADA", "RE9901"
        ) == ("RESPONDIDA")

    def test_la_que_sigue_extemporanea_no_cambia(self):
        for codigo in ("RE9502", "RE9501", None, ""):
            assert (
                glosas_mod._estado_tras_reanalizar(self._g("EXTEMPORANEA"), "RADICADA", codigo)
                == "EXTEMPORANEA"
            ), codigo

    def test_lo_de_antes_sigue_igual(self):
        assert glosas_mod._estado_tras_reanalizar(self._g("RADICADA"), "RADICADA") == "RESPONDIDA"
        assert glosas_mod._estado_tras_reanalizar(self._g("RATIFICADA"), "RADICADA", "RE9901") == (
            "RATIFICADA"
        )
        assert (
            glosas_mod._estado_tras_reanalizar(
                self._g("EXTEMPORANEA", decision="LEVANTADA"), "RADICADA", "RE9901"
            )
            == "EXTEMPORANEA"
        )
