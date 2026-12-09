"""P-271 (09-12-2026): VANESSA OSPINA → VANESA OSPINA en la pre-auditoría, con piloto.

PA-03: son la misma gestora, y el consolidado las contaba como dos. Yesid, 09-12-2026
(G-73: «B: confirmo todas»): «Corregir con una herramienta con piloto».

Lo que se cuida:
  · sin opciones, la herramienta solo lee;
  · el piloto cambia UN registro, el más viejo; «--arreglar», todos;
  · solo cambia el nombre de quien auditó: lo demás del registro queda igual;
  · cada cambio queda en «Registro de actividad», y «--deshacer» lo devuelve, salvo lo que
    alguien haya cambiado después;
  · la importación del consolidado ya no vuelve a escribir «VANESSA OSPINA».

Las facturas son de juguete.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import AuditLogRecord, FacturaEventoRecord, FacturaPreauditoriaRecord
from app.services import nombre_de_la_gestora as ng

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

VIEJO, NUEVO = "VANESSA OSPINA", "VANESA OSPINA"


@pytest.fixture
def Sesion():
    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    S = sessionmaker(bind=motor)
    s = S()
    for n, (factura, auditor) in enumerate(
        [("HUS0000990901", VIEJO), ("HUS0000990902", VIEJO), ("HUS0000990903", NUEVO)], start=1
    ):
        f = FacturaPreauditoriaRecord(id=n, factura=factura, auditor=auditor, estado="DEVUELTA")
        s.add(f)
        s.add(
            FacturaEventoRecord(
                factura_id=n,
                factura=factura,
                tipo_evento="DEVOLUCION",
                auditor=auditor,
                creado_en=datetime(2026, 8, n),
            )
        )
    s.commit()
    s.close()
    yield S
    motor.dispose()


def _nombres(S) -> dict[str, list[str]]:
    s = S()
    try:
        return {
            "facturas": [f.auditor for f in s.query(FacturaPreauditoriaRecord).order_by("id")],
            "eventos": [e.auditor for e in s.query(FacturaEventoRecord).order_by("id")],
        }
    finally:
        s.close()


def _herramienta(S, *argumentos, capsys=None) -> tuple[int, str]:
    import corregir_nombre_de_la_gestora as cng

    codigo = cng.main(list(argumentos), sesion=S)
    return codigo, (capsys.readouterr().out if capsys else "")


def test_sin_opciones_solo_lee(Sesion, capsys):
    codigo, salida = _herramienta(Sesion, capsys=capsys)
    assert codigo == 0
    assert "Registros por corregir ................... 4" in salida
    assert "Solo se leyó" in salida
    assert _nombres(Sesion)["facturas"] == [VIEJO, VIEJO, NUEVO]


def test_el_piloto_cambia_uno_solo_el_mas_viejo(Sesion, capsys):
    codigo, salida = _herramienta(Sesion, "--piloto", capsys=capsys)
    assert codigo == 0
    assert "Registros corregidos: 1" in salida and "preaud_facturas n.º 1" in salida
    assert "Faltan por hacer: 3 (con --arreglar)." in salida
    assert _nombres(Sesion) == {
        "facturas": [NUEVO, VIEJO, NUEVO],
        "eventos": [VIEJO, VIEJO, NUEVO],
    }


def test_arreglar_los_cambia_todos_y_solo_el_nombre(Sesion):
    _herramienta(Sesion, "--arreglar")
    assert _nombres(Sesion) == {"facturas": [NUEVO] * 3, "eventos": [NUEVO] * 3}
    s = Sesion()
    try:
        assert [f.estado for f in s.query(FacturaPreauditoriaRecord)] == ["DEVUELTA"] * 3
        notas = s.query(AuditLogRecord).filter_by(accion=ng.ACCION).all()
        assert len(notas) == 4
        assert {(n.valor_anterior, n.valor_nuevo, n.campo) for n in notas} == {
            (VIEJO, NUEVO, "auditor")
        }
    finally:
        s.close()


def test_deshacer_devuelve_lo_que_cambio_la_herramienta(Sesion):
    _herramienta(Sesion, "--arreglar")
    s = Sesion()
    # Después, alguien cambió a mano el auditor del evento 2: eso no se toca.
    s.get(FacturaEventoRecord, 2).auditor = "OTRA GESTORA"
    s.commit()
    s.close()
    _herramienta(Sesion, "--deshacer")
    assert _nombres(Sesion) == {
        "facturas": [VIEJO, VIEJO, NUEVO],
        "eventos": [VIEJO, "OTRA GESTORA", NUEVO],
    }


def test_dos_opciones_a_la_vez_no_cambian_nada(Sesion, capsys):
    codigo, salida = _herramienta(Sesion, "--piloto", "--arreglar", capsys=capsys)
    assert codigo == 2 and "No se cambió nada" in salida
    assert _nombres(Sesion)["facturas"] == [VIEJO, VIEJO, NUEVO]


def test_la_importacion_ya_no_escribe_el_nombre_con_dos_eses():
    import preauditoria_importar_consolidado as pic

    assert pic.AUDITORES["VANESSA"] == NUEVO
    assert VIEJO not in pic.AUDITORES.values()
