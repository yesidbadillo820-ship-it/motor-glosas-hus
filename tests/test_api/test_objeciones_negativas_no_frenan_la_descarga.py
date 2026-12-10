"""OBJECIONES con renglones negativos o en $0: se listan y el archivo se baja igual.

19-11-2026 (PN-59). Yesid, sobre P-111, escogió «Aclararlos antes de subir»:
«El archivo no se sube hasta aclararlos con la entidad; la pantalla los lista
para eso». Desde ese día el archivo para DGH y el ZIP no se bajaban sin marcar
«Ya los aclaré con la entidad».

09-12-2026 (DGH-20). Con un lote de SALUD TOTAL que traía 5 renglones en $0,
Yesid pidió: «quitale la prohibicion y que si se pueda descargar ese archivo».

Lo que se cuida aquí:
- el resumen sigue trayendo la lista de esos renglones (factura, glosa,
  servicio, valor), para aclararlos con la entidad;
- el archivo para DGH, el ZIP y el respaldo se bajan sin marcar nada;
- una pantalla vieja que todavía manda `?aclarado=1` también los baja;
- ya no se escribe la nota de «Auditoría», porque nadie declara nada; las
  notas viejas (del 19-11 al 09-12) se siguen leyendo en claro;
- el archivo no se cambia: lleva todos sus renglones con sus valores (regla 5);
- un lote sin esos renglones sale como siempre.

La pantalla: `tests/test_frontend/test_objeciones_negativas_pantalla.py`.
"""

from __future__ import annotations

import io
import zipfile

import pytest

from app.models.db import AuditLogRecord
from tests.test_api.test_objeciones_dgh import (  # noqa: F401 — piezas de prueba
    OBS,
    _dgh,
    _excel,
    _subir,
    auditor,
    client,
    db_session,
)

openpyxl = pytest.importorskip("openpyxl")


def _con_negativos() -> bytes:
    return _excel(
        "CONSOLIDADO",
        ["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"],
        [
            ["HUS0000548556", "CO0601", -5800, OBS],
            ["HUS0000548556", "CO0601", 5800, OBS],
            ["HUS0000548556", "CO0601", 0, OBS],
        ],
    )


def _valores(contenido: bytes) -> list:
    ws = openpyxl.load_workbook(io.BytesIO(contenido))["OBJECIONES"]
    cabecera = [c.value for c in ws[1]]
    i = cabecera.index("CROVALOBJ")
    return [fila[i].value for fila in ws.iter_rows(min_row=2)]


@pytest.fixture
def lote(client):  # noqa: F811
    r = _subir(client, bytes_entidad=_con_negativos(), fecha="2026-09-04")
    assert r.status_code == 200, r.text
    return r.json()


class TestLaLista:
    def test_el_resumen_trae_los_renglones_por_aclarar(self, lote):
        assert [(x["factura"], x["codigo_glosa"], x["valor"]) for x in lote["por_aclarar"]] == [
            ("HUS0000548556", "CO0601", -5800.0),
            ("HUS0000548556", "CO0601", 0.0),
        ]
        assert lote["objeciones"] == 3, "no se saca ningún renglón"

    def test_un_lote_sano_no_trae_nada_por_aclarar(self, client):  # noqa: F811
        r = _subir(client, fecha="2026-09-04")
        assert r.json()["por_aclarar"] == []


class TestLaDescarga:
    def test_el_archivo_para_dgh_se_baja_sin_marcar_nada(self, client, lote, db_session):  # noqa: F811
        r = client.get(f"/objeciones-dgh/{lote['id']}/objeciones.xlsx")

        assert r.status_code == 200, r.text
        assert r.headers["content-disposition"] == (
            f'attachment; filename="{lote["nombre_objeciones"]}"'
        )
        assert _valores(r.content) == [-5800, 5800, 0], "regla 5: no se cambia ningún valor"
        assert db_session.query(AuditLogRecord).count() == 0

    def test_el_zip_tambien_y_lleva_los_dos(self, client, lote):  # noqa: F811
        r = client.get(f"/objeciones-dgh/{lote['id']}/paquete.zip")

        assert r.status_code == 200, r.text
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            assert sorted(z.namelist()) == sorted([lote["nombre_objeciones"], lote["nombre_cruce"]])
            assert _valores(z.read(lote["nombre_objeciones"])) == [-5800, 5800, 0]

    def test_el_respaldo_tambien(self, client, lote):  # noqa: F811
        assert client.get(f"/objeciones-dgh/{lote['id']}/cruce.xlsx").status_code == 200

    def test_una_pantalla_vieja_que_manda_aclarado_tambien_lo_baja(
        self,
        client,  # noqa: F811
        lote,
        db_session,  # noqa: F811
    ):
        for cual in ("objeciones.xlsx", "paquete.zip"):
            r = client.get(f"/objeciones-dgh/{lote['id']}/{cual}?aclarado=1")
            assert r.status_code == 200, (cual, r.text)
        assert db_session.query(AuditLogRecord).count() == 0

    def test_un_lote_sano_se_baja_como_siempre_sin_anotar_nada(self, client, db_session):  # noqa: F811
        d = _subir(client, fecha="2026-09-04").json()
        assert client.get(f"/objeciones-dgh/{d['id']}/objeciones.xlsx").status_code == 200
        assert db_session.query(AuditLogRecord).count() == 0

    def test_las_notas_viejas_de_auditoria_se_siguen_leyendo_en_claro(self):
        from app.services.registro_actividad import NOMBRE_DE_LA_ACCION

        assert NOMBRE_DE_LA_ACCION["OBJECIONES_ACLARADAS"] == (
            "Bajó OBJECIONES con renglones negativos o en cero que dijo haber aclarado con la "
            "entidad"
        )
