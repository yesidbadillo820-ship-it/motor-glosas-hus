"""OBJECIONES con renglones negativos o en $0: se aclaran antes de subir (19-11-2026, PN-59).

Yesid, sobre P-111, escogió «Aclararlos antes de subir»: «El archivo no se sube
hasta aclararlos con la entidad; la pantalla los lista para eso».

Lo que se cuida aquí:
- el resumen trae la lista de esos renglones (factura, glosa, servicio, valor);
- el archivo para DGH (y el ZIP que lo lleva) no se entrega hasta que el
  auditor diga «Ya los aclaré con la entidad»; el respaldo (CRUCE) sí, siempre;
- al bajarlo así queda anotado en «Auditoría» quién lo dijo;
- el archivo no se cambia: lleva todos sus renglones con sus valores (regla 5);
- un lote sin esos renglones sale como siempre.
"""

from __future__ import annotations

import io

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
    def test_sin_aclarar_el_archivo_para_dgh_no_se_entrega(self, client, lote, db_session):  # noqa: F811
        r = client.get(f"/objeciones-dgh/{lote['id']}/objeciones.xlsx")

        assert r.status_code == 409
        assert r.json()["detail"] == (
            "El archivo de OBJECIONES no se entrega todavía: lleva 2 renglones con valor "
            "negativo o en cero. Aclárelos con la entidad antes de subirlo a DGH. Si la entidad "
            "los corrige, suba el archivo corregido; si confirma que van así, marque «Ya los "
            "aclaré con la entidad» y vuelva a bajarlo. El archivo no se cambió: lleva todos "
            "sus renglones."
        )
        assert db_session.query(AuditLogRecord).count() == 0

    def test_el_zip_tampoco(self, client, lote):  # noqa: F811
        assert client.get(f"/objeciones-dgh/{lote['id']}/paquete.zip").status_code == 409

    def test_el_respaldo_si_se_baja_siempre(self, client, lote):  # noqa: F811
        assert client.get(f"/objeciones-dgh/{lote['id']}/cruce.xlsx").status_code == 200

    def test_aclarado_se_entrega_completo_y_queda_anotado(self, client, lote, db_session):  # noqa: F811
        r = client.get(f"/objeciones-dgh/{lote['id']}/objeciones.xlsx?aclarado=1")

        assert r.status_code == 200
        ws = openpyxl.load_workbook(io.BytesIO(r.content))["OBJECIONES"]
        cabecera = [c.value for c in ws[1]]
        valores = [dict(zip(cabecera, [c.value for c in fila], strict=True)) for fila in ws[2:4]]
        assert [v["CROVALOBJ"] for v in valores] == [-5800, 5800, 0]
        (nota,) = db_session.query(AuditLogRecord).all()
        assert (nota.accion, nota.tabla, nota.usuario_email, nota.valor_nuevo) == (
            "OBJECIONES_ACLARADAS",
            "objeciones_dgh",
            "auditor@hus.com",
            "2",
        )
        assert "Facturas: HUS0000548556 (PN-59)." in nota.detalle

    def test_el_zip_aclarado_tambien(self, client, lote):  # noqa: F811
        assert client.get(f"/objeciones-dgh/{lote['id']}/paquete.zip?aclarado=1").status_code == 200

    def test_un_lote_sano_se_baja_como_siempre_sin_anotar_nada(self, client, db_session):  # noqa: F811
        d = _subir(client, fecha="2026-09-04").json()
        assert client.get(f"/objeciones-dgh/{d['id']}/objeciones.xlsx").status_code == 200
        assert db_session.query(AuditLogRecord).count() == 0

    def test_la_auditoria_lo_dice_en_claro(self):
        from app.services.registro_actividad import NOMBRE_DE_LA_ACCION

        assert NOMBRE_DE_LA_ACCION["OBJECIONES_ACLARADAS"] == (
            "Bajó OBJECIONES con renglones negativos o en cero que dijo haber aclarado con la "
            "entidad"
        )
