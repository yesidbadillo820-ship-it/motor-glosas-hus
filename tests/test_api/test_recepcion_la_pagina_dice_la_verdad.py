"""La página «Importar recepción» dice la verdad, el autodespliegue no mata el
lote de la IA y el auditor puede retomarlo (14-10-2026).

LO QUE PASÓ (importaciones #11 a #13 de Yesid, 14-10-2026, capturas y Excel
reales):

1. La pantalla dijo «IA: 454/454 listas» cuando la IA sólo había contestado
   1 de 42. Contaba como «lista» cualquier glosa con algo escrito en el
   dictamen, y el importador deja ahí un letrero («Glosa importada desde
   recepción. Pendiente de análisis…») mientras llega la respuesta. 41
   glosas tenían el letrero y salían como contestadas.
2. La hora salía corrida cinco horas: la base guarda la hora en UTC sin
   decirlo y el navegador la leía como hora de Colombia (3:17 p. m. para
   algo de las 10:17 a. m.).
3. Desde el 09-09 todas las importaciones se quedaron en «procesando…». El
   lote de la IA corre dentro del motor, y el autodespliegue reinicia el
   motor cuando entra código nuevo. Antes de reiniciar pregunta si hay
   trabajo en curso, pero el lote de recepción no aparecía en esa respuesta:
   el motor se reiniciaba en pleno lote y nada lo retomaba.
4. No había cómo relanzar la IA de las glosas que quedaron a medias.

Estas pruebas fallan con el código de 93ba422d y pasan con el arreglo.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import GlosaRecord, ImportacionRecepcionRecord, UsuarioRecord

DICTAMEN_DE_VERDAD = (
    "<div><b>RESPUESTA A GLOSA</b> La E.S.E. Hospital Universitario de Santander "
    "no acepta la glosa porque el servicio se prestó conforme a lo pactado. "
    + "Texto de la respuesta. " * 20
    + "</div>"
)


def _letrero() -> str:
    from app.services.recepcion_service import dictamen_pendiente

    return dictamen_pendiente()


@pytest.fixture
def Session():
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(eng)
    yield sessionmaker(bind=eng)
    eng.dispose()


@pytest.fixture(autouse=True)
def _registro_limpio():
    """Cada prueba arranca sin lotes en curso, venga lo que venga de otras."""
    try:
        from app.services import lotes_recepcion

        lotes_recepcion._vaciar_para_pruebas()
    except ImportError:
        pass
    yield
    try:
        from app.services import lotes_recepcion

        lotes_recepcion._vaciar_para_pruebas()
    except ImportError:
        pass


def _cliente(Session, rol: str = "AUDITOR"):
    from app.api.deps import get_usuario_actual
    from app.main import app

    u = UsuarioRecord(id=1, email="a@hus.com", nombre="A", rol=rol, activo=1, password_hash="x")
    app.dependency_overrides[get_db] = lambda: iter([Session()]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: u
    return TestClient(app), app


def _glosa(gid: int, dictamen, estado: str = "RADICADA") -> GlosaRecord:
    return GlosaRecord(
        id=gid,
        eps="NUEVA EPS",
        paciente="N/A",
        factura=f"HUS{gid:07d}",
        estado=estado,
        dictamen=dictamen,
        modelo_ia="importacion_recepcion",
        # PN-58 (19-11-2026): la que está en $0 espera su valor y no va a la IA.
        valor_objetado=125_000,
    )


def _importacion(gid_list, rec_id: int = 11, estado: str = "LISTO", **kw):
    return ImportacionRecepcionRecord(
        id=rec_id,
        usuario_email="a@hus.com",
        archivo_nombre="glosas_recepcion.xlsx",
        total_glosas=len(gid_list),
        glosa_ids=json.dumps(gid_list),
        estado=estado,
        **kw,
    )


# ─────────────────────────── A. Historial honesto ───────────────────────────


class TestElHistorialNoCuentaElLetreroComoRespuesta:
    def test_el_letrero_no_es_una_respuesta(self, Session):
        s = Session()
        s.add_all(
            [
                _glosa(1, DICTAMEN_DE_VERDAD, estado="RESPONDIDA"),
                _glosa(2, _letrero()),
                _glosa(3, None),
                _glosa(4, ""),
                _importacion([1, 2, 3, 4]),
            ]
        )
        s.commit()
        c, app = _cliente(Session)
        try:
            imp = c.get("/glosas/importar-recepcion/historial").json()["importaciones"][0]
        finally:
            app.dependency_overrides.clear()
        # Antes decía 3 de 4 «listas»: contaba el letrero como respuesta.
        assert imp["dictamenes_listos"] == 1
        assert imp["sin_respuesta"] == 3
        assert imp["dictamenes_pendientes"] == 3

    def test_el_caso_de_yesid_454_glosas_y_41_con_letrero(self, Session):
        """La importación #12: 386 extemporáneas y 26 ratificadas con texto
        fijo, 1 contestada por la IA y 41 con el letrero. La pantalla decía
        454/454; la verdad es 413 con respuesta y 41 sin respuesta."""
        s = Session()
        glosas = []
        for i in range(1, 387):
            glosas.append(_glosa(i, "<div>GLOSA EXTEMPORÁNEA texto fijo</div>", "EXTEMPORANEA"))
        for i in range(387, 413):
            glosas.append(_glosa(i, "<div>RESPUESTA A GLOSA RATIFICADA</div>", "RATIFICADA"))
        glosas.append(_glosa(413, DICTAMEN_DE_VERDAD, "RESPONDIDA"))
        for i in range(414, 455):
            glosas.append(_glosa(i, _letrero()))
        s.add_all(glosas)
        s.add(_importacion(list(range(1, 455)), rec_id=12))
        s.commit()
        c, app = _cliente(Session)
        try:
            imp = c.get("/glosas/importar-recepcion/historial").json()["importaciones"][0]
        finally:
            app.dependency_overrides.clear()
        assert imp["dictamenes_listos"] == 413
        assert imp["sin_respuesta"] == 41
        assert imp["por_retomar"] == 41

    def test_las_cerradas_no_se_ofrecen_para_retomar(self, Session):
        """Una glosa cerrada (aceptada, conciliada…) con el letrero sigue sin
        respuesta, pero la IA no la toca: la reabriría como RESPONDIDA."""
        s = Session()
        s.add_all(
            [
                _glosa(1, _letrero(), estado="ACEPTADA"),
                _glosa(2, _letrero()),
                _importacion([1, 2]),
            ]
        )
        s.commit()
        c, app = _cliente(Session)
        try:
            imp = c.get("/glosas/importar-recepcion/historial").json()["importaciones"][0]
        finally:
            app.dependency_overrides.clear()
        assert imp["sin_respuesta"] == 2
        assert imp["por_retomar"] == 1

    def test_la_hora_lleva_zona_para_que_el_navegador_muestre_la_de_colombia(self, Session):
        s = Session()
        # SQLite devuelve la hora de func.now() en UTC y sin zona.
        s.add(_importacion([], creado_en=datetime(2026, 10, 14, 15, 17, 0)))
        s.commit()
        c, app = _cliente(Session)
        try:
            imp = c.get("/glosas/importar-recepcion/historial").json()["importaciones"][0]
        finally:
            app.dependency_overrides.clear()
        hora = datetime.fromisoformat(imp["creado_en"])
        assert hora.tzinfo is not None, imp["creado_en"]
        assert hora.astimezone(timezone.utc).hour == 15

    def test_dice_si_la_importacion_tiene_un_lote_en_curso(self, Session):
        from app.services import lotes_recepcion

        s = Session()
        s.add_all([_glosa(1, _letrero()), _importacion([1], rec_id=13)])
        s.add(_importacion([], rec_id=14))
        s.commit()
        assert lotes_recepcion.reservar(13, 1) is True
        c, app = _cliente(Session)
        try:
            imps = {
                i["id"]: i
                for i in c.get("/glosas/importar-recepcion/historial").json()["importaciones"]
            }
        finally:
            app.dependency_overrides.clear()
        assert imps[13]["lote_en_curso"] is True
        assert imps[13]["lote_glosas"] == 1
        assert imps[14]["lote_en_curso"] is False

    def test_treinta_importaciones_se_cuentan_sin_una_consulta_por_cada_una(self, Session):
        """Antes se hacía un COUNT por importación (hasta 30 consultas)."""
        from sqlalchemy import event

        s = Session()
        gid = 1
        for rec in range(1, 31):
            ids = []
            for _ in range(3):
                s.add(_glosa(gid, _letrero() if gid % 2 else DICTAMEN_DE_VERDAD))
                ids.append(gid)
                gid += 1
            s.add(_importacion(ids, rec_id=rec))
        s.commit()
        consultas = []
        eng = s.get_bind()

        def _contar(conn, cursor, statement, *a):
            # Las glosas viven en la tabla «historial» (GlosaRecord).
            if "FROM historial" in statement:
                consultas.append(statement)

        event.listen(eng, "before_cursor_execute", _contar)
        c, app = _cliente(Session)
        try:
            imps = c.get("/glosas/importar-recepcion/historial").json()["importaciones"]
        finally:
            app.dependency_overrides.clear()
            event.remove(eng, "before_cursor_execute", _contar)
        assert len(imps) == 30
        assert len(consultas) == 1, len(consultas)


# ─────────────────── B. Registro de lotes de recepción en curso ───────────────────


class TestElRegistroDeLotesEnCurso:
    def test_reservar_es_de_uno_solo(self):
        from app.services import lotes_recepcion

        assert lotes_recepcion.reservar(5, 10) is True
        assert lotes_recepcion.reservar(5, 10) is False
        info = lotes_recepcion.en_curso(5)
        assert info["glosas"] == 10 and info["desde"]
        assert lotes_recepcion.cuantos() == 1
        lotes_recepcion.soltar(5)
        assert lotes_recepcion.en_curso(5) is None
        assert lotes_recepcion.cuantos() == 0

    def test_el_lote_queda_registrado_mientras_corre_y_se_quita_aunque_falle(self, monkeypatch):
        import app.services.auto_responder_service as ar
        from app.services import lotes_recepcion

        visto = {}

        async def _lote_que_se_cae(ids):
            visto["durante"] = lotes_recepcion.en_curso(7)
            # Lo que le llega a una tarea cuando el motor se apaga.
            raise asyncio.CancelledError()

        monkeypatch.setattr(ar, "procesar_lote", _lote_que_se_cae)
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(
                ar.procesar_lote_y_enviar_excel([1, 2, 3], b"x", {}, ids_ia=[1, 2], rec_id=7)
            )
        assert visto["durante"] is not None
        assert visto["durante"]["glosas"] == 2
        assert lotes_recepcion.en_curso(7) is None

    def test_el_lote_se_quita_aunque_el_correo_reviente(self, monkeypatch, Session):
        import app.database as dbmod
        import app.services.auto_responder_service as ar
        import app.services.email_service as es
        from app.services import lotes_recepcion

        monkeypatch.setattr(dbmod, "SessionLocal", Session)

        async def _lote_ok(ids):
            return {"total": len(ids)}

        async def _correo_revienta(**k):
            raise RuntimeError("SMTP caído")

        monkeypatch.setattr(ar, "procesar_lote", _lote_ok)
        monkeypatch.setattr(es, "enviar_excel_recepcion_con_respuestas", _correo_revienta)
        asyncio.run(ar.procesar_lote_y_enviar_excel([1], b"x", {}, ids_ia=[1], rec_id=8))
        assert lotes_recepcion.en_curso(8) is None

    def test_la_importacion_en_segundo_plano_se_registra_desde_que_empieza(
        self, monkeypatch, Session, tmp_path
    ):
        """El reinicio también mata la lectura del Excel, que tarda minutos
        en archivos grandes: el registro cubre la importación entera."""
        import app.database as dbmod
        from app.api.routers import glosas as router_glosas
        from app.services import lotes_recepcion
        from app.services.recepcion_service import RecepcionService

        monkeypatch.setenv("SOPORTES_ROOT", str(tmp_path))
        monkeypatch.setattr(dbmod, "SessionLocal", Session)
        s = Session()
        s.add(_importacion([], rec_id=21, estado="PROCESANDO"))
        s.commit()
        visto = {}

        def _leer_y_caer(self, contenido):
            visto["durante"] = lotes_recepcion.en_curso(21)
            raise ValueError("Excel dañado")

        monkeypatch.setattr(RecepcionService, "procesar_excel", _leer_y_caer)
        asyncio.run(router_glosas._procesar_recepcion_bg(21, b"x", "a@hus.com", "AUDITOR", 1, "r"))
        assert visto["durante"] is not None
        assert lotes_recepcion.en_curso(21) is None


# ───────────── C. El autodespliegue ve el lote y espera ─────────────


class TestLaOcupacionCuentaLosLotesDeRecepcion:
    def test_un_lote_de_recepcion_es_trabajo_en_curso(self, monkeypatch):
        from app.api.routers import sistema
        from app.services import actividad, lotes_recepcion, resultados_analisis

        monkeypatch.setattr(actividad, "hay_gente_trabajando", lambda: False)
        resultados_analisis._vaciar_para_pruebas()
        d = sistema.ocupacion()
        assert d["analisis_en_curso"] == 0
        assert d["lotes_recepcion_en_curso"] == 0
        assert d["hay_gente_trabajando"] is False

        lotes_recepcion.reservar(12, 821)
        d = sistema.ocupacion()
        # El autodespliegue sólo mira `analisis_en_curso` y
        # `hay_gente_trabajando` (tools/autodeploy_motor_local.cmd): el lote
        # tiene que verse en los dos para que espere.
        assert d["analisis_en_curso"] == 1
        assert d["lotes_recepcion_en_curso"] == 1
        assert d["hay_gente_trabajando"] is True

    def test_sigue_sin_decir_nada_delicado(self, client):
        from app.services import lotes_recepcion

        lotes_recepcion.reservar(12, 821)
        crudo = client.get("/sistema/ocupacion").text.lower()
        for palabra in ("email", "usuario", "nombre", "factura", "glosa"):
            assert palabra not in crudo


# ───────────────────── D. Retomar la IA de una importación ─────────────────────


@pytest.fixture
def lanzados(monkeypatch):
    """Lo que se mandó a segundo plano, sin correr la IA de verdad."""
    from app.services import lotes_recepcion

    hechos = []
    monkeypatch.setattr(lotes_recepcion, "_lanzar", lambda **plan: hechos.append(plan))
    return hechos


class TestRetomarLaIA:
    def test_404_si_la_importacion_no_existe(self, Session, lanzados):
        c, app = _cliente(Session)
        try:
            r = c.post("/glosas/importar-recepcion/999/retomar-ia")
        finally:
            app.dependency_overrides.clear()
        assert r.status_code == 404
        assert lanzados == []

    def test_409_si_ya_hay_un_lote_en_curso(self, Session, lanzados):
        from app.services import lotes_recepcion

        s = Session()
        s.add_all([_glosa(1, _letrero()), _importacion([1])])
        s.commit()
        lotes_recepcion.reservar(11, 1)
        c, app = _cliente(Session)
        try:
            r = c.post("/glosas/importar-recepcion/11/retomar-ia")
        finally:
            app.dependency_overrides.clear()
        assert r.status_code == 409, r.text
        assert lanzados == []

    def test_sin_pendientes_responde_cero_y_no_lanza_nada(self, Session, lanzados):
        from app.services import lotes_recepcion

        s = Session()
        s.add_all([_glosa(1, DICTAMEN_DE_VERDAD, "RESPONDIDA"), _importacion([1])])
        s.commit()
        c, app = _cliente(Session)
        try:
            r = c.post("/glosas/importar-recepcion/11/retomar-ia")
        finally:
            app.dependency_overrides.clear()
        assert r.status_code == 200, r.text
        assert r.json()["relanzadas"] == 0
        assert lanzados == []
        assert lotes_recepcion.en_curso(11) is None

    def test_lanza_solo_las_que_siguen_sin_respuesta(
        self, Session, lanzados, tmp_path, monkeypatch
    ):
        from app.services import lotes_recepcion

        monkeypatch.setenv("SOPORTES_ROOT", str(tmp_path))
        original = tmp_path / "11.xlsx"
        original.write_bytes(b"excel original")
        (tmp_path / "recepcion").mkdir()
        (tmp_path / "recepcion" / "11.resumen.json").write_text(
            json.dumps({"total": 6, "por_gestor": {"ANA": {}}}), encoding="utf-8"
        )
        s = Session()
        s.add_all(
            [
                _glosa(1, DICTAMEN_DE_VERDAD, "RESPONDIDA"),
                _glosa(2, _letrero()),
                _glosa(3, None),
                _glosa(4, "<div>GLOSA EXTEMPORÁNEA texto fijo</div>", "EXTEMPORANEA"),
                _glosa(5, _letrero(), "CONCILIADA"),
                _glosa(6, _letrero(), "RESPONDIDA"),
                _importacion([1, 2, 3, 4, 5, 6], ruta_original=str(original)),
            ]
        )
        s.commit()
        c, app = _cliente(Session)
        try:
            r = c.post("/glosas/importar-recepcion/11/retomar-ia")
        finally:
            app.dependency_overrides.clear()
        assert r.status_code == 200, r.text
        assert r.json()["relanzadas"] == 2
        assert len(lanzados) == 1
        plan = lanzados[0]
        assert sorted(plan["ids_ia"]) == [2, 3]
        assert plan["glosa_ids"] == [1, 2, 3, 4, 5, 6]
        # Sigue en LISTO: el correo nunca salió, así que al terminar se manda.
        assert plan["mandar_correo"] is True
        assert plan["excel_original"] == b"excel original"
        assert plan["resumen"]["por_gestor"] == {"ANA": {}}
        # Queda registrado desde ya: un segundo clic recibe 409.
        assert lotes_recepcion.en_curso(11)["glosas"] == 2

    def test_si_ya_paso_de_listo_no_vuelve_a_mandar_correos(self, Session, lanzados):
        s = Session()
        s.add_all([_glosa(1, _letrero()), _importacion([1], estado="ENVIADO")])
        s.commit()
        c, app = _cliente(Session)
        try:
            r = c.post("/glosas/importar-recepcion/11/retomar-ia")
        finally:
            app.dependency_overrides.clear()
        assert r.status_code == 200, r.text
        assert r.json()["relanzadas"] == 1
        assert lanzados[0]["mandar_correo"] is False

    def test_un_gestor_sin_rol_de_auditor_no_puede(self, Session, lanzados):
        s = Session()
        s.add_all([_glosa(1, _letrero()), _importacion([1])])
        s.commit()
        c, app = _cliente(Session, rol="VIEWER")
        try:
            r = c.post("/glosas/importar-recepcion/11/retomar-ia")
        finally:
            app.dependency_overrides.clear()
        assert r.status_code == 403
        assert lanzados == []


class TestLaRutaDeVerdadCreaLaTareaEnElBucle:
    def test_sin_trampas_corre_el_lote_y_suelta_el_registro(self, Session, monkeypatch):
        """Sin reemplazar `_lanzar`: la ruta es `async` y la tarea se crea en
        el bucle del motor. Al final el registro queda limpio."""
        import app.services.auto_responder_service as ar
        from app.services import lotes_recepcion

        corridas = []

        async def _lote(ids):
            corridas.append(list(ids))
            return {}

        monkeypatch.setattr(ar, "procesar_lote", _lote)
        s = Session()
        s.add_all([_glosa(1, _letrero()), _importacion([1], estado="ENVIADO")])
        s.commit()
        c, app = _cliente(Session)
        try:
            r = c.post("/glosas/importar-recepcion/11/retomar-ia")
        finally:
            app.dependency_overrides.clear()
        assert r.status_code == 200, r.text
        assert r.json()["relanzadas"] == 1
        assert corridas == [[1]]
        assert lotes_recepcion.en_curso(11) is None


class TestElLoteRetomadoEnSegundoPlano:
    def test_ya_pasado_de_listo_solo_corre_la_ia(self, monkeypatch):
        import app.services.auto_responder_service as ar
        from app.services import lotes_recepcion

        llamados = []

        async def _lote(ids):
            llamados.append(("lote", list(ids)))
            return {}

        async def _lote_y_correo(*a, **k):
            llamados.append(("correo", a, k))
            return {}

        monkeypatch.setattr(ar, "procesar_lote", _lote)
        monkeypatch.setattr(ar, "procesar_lote_y_enviar_excel", _lote_y_correo)
        lotes_recepcion.reservar(30, 2)
        asyncio.run(
            lotes_recepcion._correr_lote_retomado(
                rec_id=30,
                ids_ia=[1, 2],
                glosa_ids=[1, 2, 3],
                excel_original=b"",
                resumen={},
                mandar_correo=False,
            )
        )
        assert llamados == [("lote", [1, 2])]
        assert lotes_recepcion.en_curso(30) is None

    def test_en_listo_corre_el_mismo_camino_del_lote_con_correo(self, monkeypatch):
        import app.services.auto_responder_service as ar
        from app.services import lotes_recepcion

        llamados = []

        async def _lote_y_correo(glosa_ids, excel, resumen, ids_ia=None, rec_id=None):
            llamados.append((glosa_ids, excel, ids_ia, rec_id, lotes_recepcion.en_curso(31)))
            return {}

        monkeypatch.setattr(ar, "procesar_lote_y_enviar_excel", _lote_y_correo)
        lotes_recepcion.reservar(31, 1)
        asyncio.run(
            lotes_recepcion._correr_lote_retomado(
                rec_id=31,
                ids_ia=[2],
                glosa_ids=[1, 2],
                excel_original=b"x",
                resumen={"total": 2},
                mandar_correo=True,
            )
        )
        assert len(llamados) == 1
        glosa_ids, excel, ids_ia, rec_id, durante = llamados[0]
        assert (glosa_ids, excel, ids_ia, rec_id) == ([1, 2], b"x", [2], 31)
        assert durante is not None
        assert lotes_recepcion.en_curso(31) is None

    def test_se_quita_del_registro_aunque_la_ia_reviente(self, monkeypatch):
        import app.services.auto_responder_service as ar
        from app.services import lotes_recepcion

        async def _revienta(ids):
            raise RuntimeError("sin créditos")

        monkeypatch.setattr(ar, "procesar_lote", _revienta)
        lotes_recepcion.reservar(32, 1)
        asyncio.run(
            lotes_recepcion._correr_lote_retomado(
                rec_id=32,
                ids_ia=[1],
                glosa_ids=[1],
                excel_original=b"",
                resumen={},
                mandar_correo=False,
            )
        )
        assert lotes_recepcion.en_curso(32) is None


# ───────────────────────────── E. La pantalla ─────────────────────────────


class TestLaPantalla:
    @staticmethod
    def _html() -> str:
        from pathlib import Path

        return (
            Path(__file__).resolve().parents[2] / "static" / "importar-recepcion.html"
        ).read_text(encoding="utf-8")

    def test_todas_las_llamadas_de_la_pagina_tienen_su_ruta(self):
        """La misma revisión de test_la_pantalla_llama_rutas_que_existen.py,
        sobre esta página (esa prueba sólo lee index.html)."""
        import re

        from tests.test_api.test_la_pantalla_llama_rutas_que_existen import (
            _existe_exacta,
            _existe_prefijo,
            _rutas_montadas,
        )

        texto = self._html()
        montadas = _rutas_montadas()
        llamadas = re.findall(r"fetch\(\s*'(/[^'?]*)'(\s*[+,)])", texto)
        assert any("retomar" in u or u.endswith("/importar-recepcion/") for u, _ in llamadas)
        faltan = []
        for url, sigue in llamadas:
            url = url.rstrip("/") or "/"
            ok = (
                _existe_prefijo(url, montadas)
                if sigue.strip().startswith("+")
                else _existe_exacta(url, montadas)
            )
            if not ok:
                faltan.append(url)
        assert not faltan, faltan
        assert "/glosas/importar-recepcion/{rec_id}/retomar-ia" in montadas

    def test_la_insignia_ya_no_dice_procesando_siempre(self):
        html = self._html()
        assert "LISTO:['#dbeafe','#1e40af','procesando…']" not in html
        assert "IA trabajando…" in html
        assert "la IA se detuvo" in html

    def test_el_boton_avisa_que_gasta_creditos_y_cuanto_tarda(self):
        html = self._html()
        assert "Retomar la IA" in html
        assert "retomar-ia" in html
        assert "confirm(" in html
        assert "créditos" in html

    def test_la_hora_se_muestra_en_hora_de_colombia(self):
        html = self._html()
        assert "timeZone:'America/Bogota'" in html
