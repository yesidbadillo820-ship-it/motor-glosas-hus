"""El robot que vuelve a analizar una lista de glosas, como el botón «Re-analizar con IA».

03-12-2026. Con el `--aplicar` de `recomponer_texto_de_conceptos.py` (MG-35), 706 glosas
quedaron con el texto nuevo, y el escrito de cada una sigue siendo el que salió del texto
de antes. De esas, 206 no son de COOSALUD y hay que volver a analizarlas. El motor solo
tenía el botón, de una en una, y el robot de las aseguradoras extemporáneas, que escoge
solo esas.

Lo que se prueba:

- la lista se lee de «7071, GL-8045…» y un número de factura no se toma por una glosa;
- la hora de --desde es la del PC, y se compara con la del escrito en hora universal;
- no toca las radicadas, con decisión o nota crédito, las que tienen el escrito cambiado
  por una persona, las que no tienen escrito, las copias ocultas ni las que ya tienen un
  escrito de después de --desde;
- sin --piloto ni --aplicar solo lee y no llama a la IA; --piloto y --aplicar piden
  --desde; --piloto hace UNA; --aplicar todas; si se vuelve a correr, no repite;
- --entidad, --archivo, y tres fallas seguidas de la IA lo paran.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.api.routers.glosas as glosas_mod
from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord, UsuarioRecord
from app.services.recepcion_service import MARCA_TEXTO_CONCEPTOS, dictamen_pendiente
from tools import reanalizar_glosas as robot

DESDE = "03-12-2026 14:30"
ANTES = datetime(2026, 11, 20, 15, 0, tzinfo=timezone.utc)
ESCRITO_VIEJO = "<p>ESE HUS NO ACEPTA LA GLOSA. ESCRITO HECHO CON EL TEXTO CORTADO.</p>"
MUNDIAL = "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB"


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


def _glosa(gid, eps=MUNDIAL, **kw):
    base = dict(
        id=gid,
        eps=eps,
        factura=f"HUS00005{gid:05d}",
        estado="RESPONDIDA",
        codigo_respuesta="RE9901",
        codigo_glosa="TA0201",
        valor_objetado=100_000.0,
        valor_aceptado=0.0,
        etapa="RESPUESTA",
        dictamen=ESCRITO_VIEJO,
        dictamen_generado_en=ANTES,
        texto_glosa_original=f"{MARCA_TEXTO_CONCEPTOS} — DETALLE DGH] Factura …",
    )
    base.update(kw)
    return GlosaRecord(**base)


@pytest.fixture
def base(db_session):
    """Glosas de la lista del 03-12, en chiquito: dos pendientes y una por cada razón
    para no tocarla."""
    db_session.add_all(
        [
            UsuarioRecord(
                id=1, email="admin.prueba@ejemplo.test", nombre="Admin", rol="SUPER_ADMIN", activo=1
            ),
            _glosa(7071),
            _glosa(8045, eps="AXA COLPATRIA SEGUROS S.A. SOAT UVB"),
            _glosa(1734, eps="ADRES-ACCIDENTES DE TRANSITO", radicado_en=ANTES),
            _glosa(5546, eps="MUTUAL SER EPS", decision_eps="LEVANTADA"),
            _glosa(5584, eps="LA PREVISORA S A COMPAÑIA DE SEGUROS", numero_nota_credito="NC-9"),
            _glosa(7063, veredicto_origen="A_MANO"),
            _glosa(10130, veredicto_origen="REFINAR"),
            _glosa(
                1855, eps="FAMISANAR EPS", dictamen=dictamen_pendiente(), dictamen_generado_en=None
            ),
            _glosa(1857, eps="FAMISANAR EPS", dictamen="", dictamen_generado_en=None),
            _glosa(9001, estado="DUPLICADA_OCULTA"),
            # Ya se volvió a analizar después del cambio de texto (la base la devuelve sin zona).
            _glosa(7396, dictamen_generado_en=datetime(2026, 12, 3, 23, 0)),
            # Contestadas concepto por concepto en «Analizar» (PN-82): la 8046 después de su
            # escrito propio (manda lo de los conceptos); la 8047 antes (manda el suyo).
            _glosa(8046, eps="AXA COLPATRIA SEGUROS S.A. SOAT UVB"),
            _glosa(8047, eps="AXA COLPATRIA SEGUROS S.A. SOAT UVB"),
            _concepto(8046, respondido_en=datetime(2026, 11, 25, tzinfo=timezone.utc)),
            _concepto(8047, respondido_en=datetime(2026, 11, 10, tzinfo=timezone.utc)),
        ]
    )
    db_session.commit()
    return db_session


def _concepto(glosa_id, respondido_en):
    return ConceptoGlosaRecord(
        glosa_id=glosa_id,
        factura=f"HUS00005{glosa_id:05d}",
        codigo_glosa="TA0201",
        valor_objetado=100_000.0,
        dictamen_html="<p>ESE HUS NO ACEPTA LA GLOSA DE ESTE CONCEPTO, CON SU SOPORTE EN EL FOLIO 12.</p>",
        respondido_en=respondido_en,
    )


LISTA = "7071,8045,1734,5546,5584,7063,10130,1855,1857,9001,7396,99999"


@pytest.fixture
def con_la_base(base, monkeypatch):
    import app.database

    monkeypatch.setattr(app.database, "SessionLocal", lambda: base)
    return base


@pytest.fixture
def motor_falso(monkeypatch):
    """Reemplaza el re-análisis: deja un escrito nuevo, con una hora de después de --desde
    (pase lo que pase con el reloj de la máquina), y anota cuál."""
    estado = SimpleNamespace(llamadas=[], falla=None)

    async def _falso(glosa_id, data, db, usuario, al_esperar_el_indice=None, al_leer_los_soportes=None):  # fmt: skip
        estado.llamadas.append(glosa_id)
        if estado.falla:
            raise estado.falla(glosa_id)
        g = db.get(GlosaRecord, glosa_id)
        g.dictamen = "<p>ESE HUS NO ACEPTA LA GLOSA. ESCRITO CON EL TEXTO ENTERO.</p>"
        g.dictamen_generado_en = datetime.now(timezone.utc) + timedelta(days=400)
        db.commit()
        return {"glosa_id": glosa_id}

    monkeypatch.setattr(glosas_mod, "_reanalizar_impl", _falso)
    return estado


def _filas(ruta, hoja):
    return list(load_workbook(ruta)[hoja].iter_rows(min_row=2, values_only=True))


# ─── La lista y la hora ───────────────────────────────────────────────────


class TestLaLista:
    def test_los_numeros_en_su_orden_y_sin_repetir(self):
        ids, raros = robot.leer_glosas("7071, GL-8045 gl-1755;7071\n10130")
        assert ids == [7071, 8045, 1755, 10130] and raros == []

    def test_un_numero_de_factura_no_es_una_glosa(self):
        ids, raros = robot.leer_glosas("7071 HUS0000529379")
        assert ids == [7071] and raros == ["HUS0000529379"]

    def test_la_hora_es_la_del_pc(self):
        esperado = datetime(2026, 12, 3, 14, 30).astimezone(timezone.utc)
        assert robot.leer_desde("03-12-2026 14:30") == esperado
        assert robot.leer_desde("03/12/2026") == datetime(2026, 12, 3).astimezone(timezone.utc)
        with pytest.raises(ValueError):
            robot.leer_desde("ayer")


class TestQueHaceConCadaUna:
    def test_cada_razon_para_no_tocarla(self, base):
        desde = robot.leer_desde(DESDE)
        clases = {g.id: robot.clasificar(g, desde) for g in base.query(GlosaRecord)}
        assert clases == {
            7071: robot.PENDIENTE,
            8045: robot.PENDIENTE,
            1734: "YA RADICADA",
            5546: "CON DECISIÓN DE LA ENTIDAD",
            5584: "CON NOTA CRÉDITO",
            7063: robot.DE_UNA_PERSONA,
            10130: robot.DE_UNA_PERSONA,
            1855: robot.SIN_ESCRITO,
            1857: robot.SIN_ESCRITO,
            9001: robot.COPIA_OCULTA,
            7396: robot.YA_HECHA,
            8046: robot.POR_CONCEPTO,
            8047: robot.PENDIENTE,
        }

    def test_sin_desde_un_escrito_reciente_sigue_pendiente(self, base):
        assert robot.clasificar(base.get(GlosaRecord, 7396)) == robot.PENDIENTE

    def test_el_piloto(self, base):
        pendientes = [base.get(GlosaRecord, 7071), base.get(GlosaRecord, 8045)]
        assert robot.escoger_piloto(pendientes).id == 7071
        assert robot.escoger_piloto(pendientes, 8045).id == 8045
        assert robot.escoger_piloto(pendientes, 1734) is None


# ─── Lo que hace ──────────────────────────────────────────────────────────


class TestLoQueHace:
    def test_sin_opciones_solo_lee_y_no_llama_a_la_ia(self, con_la_base, motor_falso, tmp_path, capsys):  # fmt: skip
        ruta = tmp_path / "lista.xlsx"
        assert robot.main(["--glosas", LISTA, "--desde", DESDE, "--lista", str(ruta)]) == 0
        assert motor_falso.llamadas == []
        assert con_la_base.get(GlosaRecord, 7071).dictamen == ESCRITO_VIEJO
        todas = {f[0]: f[6] for f in _filas(ruta, "TODAS")}
        assert len(todas) == 12
        assert todas["GL-7071"] == robot.PENDIENTE and todas["GL-99999"] == robot.NO_EXISTE
        salida = capsys.readouterr().out
        assert "Solo se leyó, sin IA" in salida and "GL-7396" in salida

    def test_piloto_y_aplicar_piden_desde(self, con_la_base, motor_falso, tmp_path):
        for orden in ("--piloto", "--aplicar"):
            assert robot.main(["--glosas", LISTA, orden, "--lista", str(tmp_path / "l.xlsx")]) == 2
        assert motor_falso.llamadas == []

    def test_piloto_hace_solo_una(self, con_la_base, motor_falso, tmp_path):
        ruta = tmp_path / "lista.xlsx"
        assert robot.main(["--glosas", LISTA, "--desde", DESDE, "--piloto", "--lista", str(ruta)]) == 0  # fmt: skip
        assert motor_falso.llamadas == [7071]
        (fila,) = _filas(ruta, "LO QUE HIZO")
        assert fila[0] == "GL-7071" and fila[9] == "RE-ANALIZADA"

    def test_piloto_con_otra_glosa_o_con_una_que_no_esta_pendiente(self, con_la_base, motor_falso, tmp_path):  # fmt: skip
        orden = [
            "--glosas",
            LISTA,
            "--desde",
            DESDE,
            "--piloto",
            "--lista",
            str(tmp_path / "l.xlsx"),
        ]
        assert robot.main([*orden, "--glosa", "8045"]) == 0
        assert robot.main([*orden, "--glosa", "7063"]) == 2
        assert motor_falso.llamadas == [8045]

    def test_aplicar_hace_las_pendientes_y_no_toca_las_demas(self, con_la_base, motor_falso, tmp_path):  # fmt: skip
        orden = [
            "--glosas",
            LISTA,
            "--desde",
            DESDE,
            "--aplicar",
            "--lista",
            str(tmp_path / "1.xlsx"),
        ]
        assert robot.main(orden) == 0
        assert motor_falso.llamadas == [7071, 8045]
        for gid in (1734, 5546, 5584, 7063, 10130):
            assert con_la_base.get(GlosaRecord, gid).dictamen == ESCRITO_VIEJO, gid
        # Si se corta y se vuelve a correr, no repite: ya tienen un escrito nuevo.
        motor_falso.llamadas.clear()
        assert robot.main([*orden[:-1], str(tmp_path / "2.xlsx")]) == 0
        assert motor_falso.llamadas == []

    def test_no_toca_la_que_se_contesto_concepto_por_concepto(self, con_la_base, motor_falso, tmp_path):  # fmt: skip
        ruta = tmp_path / "l.xlsx"
        orden = ["--glosas", "8046,8047", "--desde", DESDE, "--aplicar", "--lista", str(ruta)]
        assert robot.main(orden) == 0
        assert motor_falso.llamadas == [8047]
        assert con_la_base.get(GlosaRecord, 8046).dictamen == ESCRITO_VIEJO
        todas = {f[0]: f[6] for f in _filas(ruta, "TODAS")}
        assert todas == {"GL-8046": robot.POR_CONCEPTO, "GL-8047": robot.PENDIENTE}

    def test_solo_una_entidad(self, con_la_base, motor_falso, tmp_path):
        ruta = tmp_path / "l.xlsx"
        orden = ["--glosas", LISTA, "--desde", DESDE, "--entidad", "AXA", "--aplicar"]
        assert robot.main([*orden, "--lista", str(ruta)]) == 0
        assert motor_falso.llamadas == [8045]
        assert [f[0] for f in _filas(ruta, "TODAS")] == ["GL-8045"]

    def test_la_lista_en_un_archivo(self, con_la_base, motor_falso, tmp_path):
        archivo = tmp_path / "glosas.txt"
        archivo.write_text("GL-8045\nGL-7071\n", encoding="utf-8")
        orden = ["--archivo", str(archivo), "--desde", DESDE, "--aplicar"]
        assert robot.main([*orden, "--lista", str(tmp_path / "l.xlsx")]) == 0
        assert motor_falso.llamadas == [8045, 7071]

    def test_lo_que_no_se_entiende_no_cambia_nada(self, con_la_base, motor_falso, tmp_path):
        orden = ["--glosas", "7071 HUS0000529379", "--desde", DESDE, "--aplicar"]
        assert robot.main([*orden, "--lista", str(tmp_path / "l.xlsx")]) == 2
        assert robot.main(["--desde", DESDE, "--aplicar"]) == 2
        assert robot.main(["--glosas", "7071", "--desde", "ayer", "--aplicar"]) == 2
        assert motor_falso.llamadas == []

    def test_tres_fallas_seguidas_de_la_ia_lo_paran(self, con_la_base, motor_falso, tmp_path):
        con_la_base.add_all([_glosa(g) for g in (9101, 9102, 9103)])
        con_la_base.commit()
        motor_falso.falla = lambda gid: HTTPException(503, "La IA no está disponible")
        orden = ["--glosas", "9101,9102,9103,7071", "--desde", DESDE, "--aplicar"]
        assert robot.main([*orden, "--lista", str(tmp_path / "l.xlsx")]) == 1
        assert motor_falso.llamadas == [9101, 9102, 9103]
        assert con_la_base.get(GlosaRecord, 7071).dictamen == ESCRITO_VIEJO
