"""Reemplazar las tarifas de una EPS: o entra el archivo nuevo, o queda lo que había.

24-10-2026. Al importar el Excel de tarifas con la casilla «Reemplazar
tarifas existentes de esta EPS», el borrado de las tarifas viejas se
guardaba solo, ANTES de insertar las nuevas. Si después la base de datos no
aceptaba el guardado de las nuevas (disco lleno, base bloqueada, un dato que
no cabe), lo único que se deshacía era lo nuevo: la EPS se quedaba SIN
tarifas pactadas, y el motor empezaba a contestar las glosas de tarifas
como si no hubiera contrato.

Encima, el aviso que veía el auditor era «Error al guardar: …» con la
consulta SQL en inglés pegada, que no le dice qué pasó ni qué hacer.

Y cuando el archivo no traía la EPS, el aviso le pedía «Pase
eps_override=NOMBRE como query param», que es como se llama el dato por
dentro, no la casilla que el auditor tiene en la pantalla.

El fallo de la base se provoca con un disparador de SQLite que rechaza toda
tarifa nueva, igual que lo haría una base llena. Los datos son inventados.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.api import deps
from app.database import Base, get_db
from app.main import app
from app.models.db import TarifaContratadaRecord, UsuarioRecord

INDEX_HTML = Path(__file__).resolve().parents[2] / "static" / "index.html"

# Las tres tarifas que FAMISANAR ya tenía cargadas antes del archivo nuevo.
PREVIAS = {"890201": 30_000.0, "890301": 45_000.0, "881112": 120_000.0}

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _excel_nuevo() -> bytes:
    """Un anexo de códigos y valores, sin decir de qué EPS es."""
    wb = Workbook()
    ws = wb.active
    ws.title = "UVB"
    ws.append(
        ["CUPS", "DESCRIPCION CUPS", "VALOR UVB 2026", "GRUPO / FACTOR", "TIPO", "PROPUESTA FINAL"]
    )
    ws.append(["010101", "PUNCION CISTERNAL VIA LATERAL", 880800, 4, "GRUPOS", 836800])
    ws.append(["010201", "PUNCION ASPIRACION DE LIQUIDO", 1114800, 5, "GRUPOS", 1059100])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.fixture
def db(tmp_path):
    # En disco, como la base del hospital: el borrado y la inserción tienen
    # que vivir o morir juntos en un archivo de verdad, no en memoria.
    eng = create_engine(
        f"sqlite:///{(tmp_path / 'tarifas.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    for cups, valor in PREVIAS.items():
        s.add(
            TarifaContratadaRecord(
                eps="FAMISANAR",
                codigo_cups=cups,
                valor_pactado=valor,
                tipo_tarifa="VALOR_FIJO",
                activa=1,
            )
        )
    s.commit()
    try:
        yield s
    finally:
        s.close()
        eng.dispose()


@pytest.fixture
def cliente(db):
    usuario = UsuarioRecord(id=1, email="coord@hus.gov.co", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: db
    for d in (deps.get_coordinador_o_admin, deps.get_usuario_actual):
        app.dependency_overrides[d] = lambda: usuario
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _la_base_no_acepta_tarifas_nuevas(db) -> None:
    """Desde aquí, toda tarifa nueva que se intente guardar se rechaza."""
    db.execute(
        text(
            "CREATE TRIGGER rechaza_tarifas_nuevas BEFORE INSERT ON tarifas_contratadas "
            "BEGIN SELECT RAISE(ABORT, 'database or disk is full'); END;"
        )
    )
    db.commit()


def _tarifas_de_famisanar(db) -> dict[str, float]:
    db.expire_all()
    return {
        t.codigo_cups: t.valor_pactado
        for t in db.query(TarifaContratadaRecord).filter_by(eps="FAMISANAR").all()
    }


def _importar_excel(cliente, params: str):
    return cliente.post(
        "/tarifas-contratadas/import-excel" + params,
        files={"archivo": ("anexo.xlsx", _excel_nuevo(), XLSX)},
    )


def _casilla(id_casilla: str) -> str:
    """El nombre que la pantalla le pone a la casilla, tal como lo lee el auditor."""
    if not INDEX_HTML.exists():  # pragma: no cover
        pytest.skip("static/index.html no está en este entorno")
    html = INDEX_HTML.read_text(encoding="utf-8", errors="ignore")
    m = re.search(rf'<label for="{re.escape(id_casilla)}">(.*?)</label>', html, re.S)
    assert m, f"la pantalla ya no tiene la casilla {id_casilla}"
    return " ".join(m.group(1).split())


class TestReemplazarEsUnSoloGuardado:
    def test_si_falla_el_guardado_quedan_las_tarifas_que_habia(self, cliente, db):
        _la_base_no_acepta_tarifas_nuevas(db)
        r = _importar_excel(cliente, "?eps_override=FAMISANAR&reemplazar=true")
        assert r.status_code == 500, r.text
        assert _tarifas_de_famisanar(db) == PREVIAS, (
            "la EPS se quedó sin sus tarifas pactadas porque el borrado se guardó solo"
        )

    def test_el_aviso_dice_que_paso_y_que_hacer_sin_la_traza(self, cliente, db):
        _la_base_no_acepta_tarifas_nuevas(db)
        detalle = _importar_excel(cliente, "?eps_override=FAMISANAR&reemplazar=true").json()[
            "detail"
        ]
        assert "SQL" not in detalle, detalle
        assert "INSERT" not in detalle and "sqlite" not in detalle.lower(), detalle
        assert "No se guardaron las tarifas nuevas de FAMISANAR" in detalle
        assert "Las tarifas que ya había siguen como estaban" in detalle
        assert "Vuelva a importar el archivo" in detalle

    def test_si_todo_sale_bien_se_borran_las_viejas_y_entran_las_nuevas(self, cliente, db):
        """El arreglo no le quita a «Reemplazar» lo que sí debe hacer."""
        r = _importar_excel(cliente, "?eps_override=FAMISANAR&reemplazar=true")
        assert r.status_code == 200, r.text
        assert r.json()["eliminadas"] == 3
        assert _tarifas_de_famisanar(db) == {"010101": 836800.0, "010201": 1059100.0}


class TestElCsvTambienAvisaClaro:
    def test_si_falla_el_guardado_del_csv_el_aviso_es_claro(self, cliente, db):
        _la_base_no_acepta_tarifas_nuevas(db)
        # La primera fila cambia una tarifa que ya estaba; la segunda es nueva
        # y es la que la base rechaza: ni la una ni la otra deben quedar.
        csv = "cups;valor\n890201;99999\n939403;50000\n".encode("utf-8")
        r = cliente.post(
            "/tarifas-contratadas/import-csv?eps_default=FAMISANAR",
            files={"archivo": ("tarifas.csv", csv, "text/csv")},
        )
        assert r.status_code == 500, r.text
        detalle = r.json()["detail"]
        assert "SQL" not in detalle and "Error al guardar" not in detalle, detalle
        assert "No se guardaron las tarifas nuevas de FAMISANAR" in detalle
        assert _tarifas_de_famisanar(db) == PREVIAS


class TestLosAvisosNombranLaCasillaDeLaPantalla:
    def test_excel_sin_eps(self, cliente):
        r = _importar_excel(cliente, "")
        assert r.status_code == 400, r.text
        detalle = r.json()["detail"]
        assert "query param" not in detalle and "eps_override" not in detalle, detalle
        assert _casilla("tar-xlsx-eps-override") in detalle, detalle

    def test_csv_sin_columna_eps(self, cliente):
        r = cliente.post(
            "/tarifas-contratadas/import-csv",
            files={"archivo": ("tarifas.csv", b"cups;valor\n890201;30000\n", "text/csv")},
        )
        assert r.status_code == 400, r.text
        detalle = r.json()["detail"]
        assert "query param" not in detalle and "eps_default" not in detalle, detalle
        assert _casilla("tar-eps-default") in detalle, detalle
