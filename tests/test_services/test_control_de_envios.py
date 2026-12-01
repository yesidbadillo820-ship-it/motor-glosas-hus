"""El Excel de lo enviado a las entidades (01-12-2026, app/services/control_de_envios.py).

Yesid, 01-12-2026: «dale, arranque con la 1 y la 2». La 2: «Un solo Excel de control
de envíos, con entidad, factura, valor, GI, canal, fecha, número de radicado y dónde
está la evidencia». Aquí se arman glosas radicadas por cada camino del motor, con la
misma observación que deja cada uno, y se mira qué sale. Sin datos de pacientes de
verdad: el «paciente» de abajo es inventado, para comprobar que no sale.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import EnvioFacturaRecord, GlosaRecord, RadicacionEpsRecord
from app.services import control_de_envios as ce

RAIZ_DEL_REPO = Path(__file__).resolve().parents[2]
PACIENTE = "PACIENTE INVENTADO DE PRUEBA"

CORREO = (
    "Enviado por el motor desde glosas@hus.test a SANITAS EPS el 30/11/2026 a las 10:15. "
    "Asunto: Respuesta glosa. Identificador del mensaje: <abc@hus.test>"
)
FTP = (
    "Subido por el motor a Salud Total (ftp.prueba:21/RESPUESTA_GLOSA) el 01/12/2026 a las "
    "09:15: RTAGLOSA_900006037_01122026_1.txt, 201.900 bytes, comprobado con SIZE del "
    "servidor; SHA-256 150a. Facturas del archivo: HUS0000000002 (GI-33-5784-2026)."
)
ROBOT = (
    "Radicada por el robot en Horus (FOMAG) el 28/11/2026 a las 13:20: radicado 998877. "
    "La pidió gestor@hus.test desde «Marcar radicada» (corrida 4)."
)


@pytest.fixture
def db():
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


def _cuando(dia: int, mes: int = 11) -> datetime:
    # Mediodía UTC: el día es el mismo en Bogotá (como lo guarda «Marcar radicada»).
    return datetime(2026, mes, dia, 12, tzinfo=timezone.utc)


def _radicada(db, factura, *, eps="SANITAS EPS", **campos) -> GlosaRecord:
    datos = {
        "workflow_state": "RADICADA_EN_EPS",
        "paciente": PACIENTE,
        "valor_objetado": 1000.0,
        **campos,
    }
    g = GlosaRecord(eps=eps, factura=factura, consecutivo_dgh="11", **datos)
    db.add(g)
    db.commit()
    return g


# ── Las piezas ─────────────────────────────────────────────────────────────


def test_el_canal_sale_de_la_frase_de_cada_camino():
    assert ce.canal_de(CORREO, None) == ("Correo, desde el motor", "correo")
    assert ce.canal_de(FTP, None) == ("FTP de Salud Total, desde el motor", "ftp")
    assert ce.canal_de(ROBOT, None)[1] == "robot"
    assert ce.canal_de("Quedó radicada en Horus (FOMAG): lo verificó x", None)[1] == "robot"
    assert ce.canal_de("Radicado en el portal, pantallazo adjunto", None) == (ce.A_MANO, "a_mano")
    assert ce.canal_de(None, None) == (ce.A_MANO, "a_mano")
    robot = RadicacionEpsRecord(portal="COOSALUD")
    assert ce.canal_de("", robot) == ("Robot del portal (COOSALUD)", "robot")


def test_cada_frase_sigue_en_su_archivo():
    """Si alguien cambia la frase con que un camino del motor empieza la observación,
    el canal de este Excel saldría «A mano». Esta prueba lo avisa antes."""
    for frase, _canal, _familia, archivo in ce.FRASES_DEL_MOTOR:
        texto = (RAIZ_DEL_REPO / archivo).read_text(encoding="utf-8")
        assert frase in texto, f"{archivo} ya no escribe «{frase}»: cambie FRASES_DEL_MOTOR"


def test_el_gi_sale_del_numero_o_de_la_observacion():
    assert ce.gi_del_texto("GI-33-5784-2026") == "GI-33-5784-2026"
    assert ce.gi_del_texto("123456", "Pantallazo | gi 33 5751 2026") == "GI-33-5751-2026"
    assert ce.gi_del_texto("GR-19-2236-2026") == "GR-19-2236-2026"
    assert ce.gi_del_texto("998877", "sin consecutivo", None) == ""
    assert ce.gi_del_texto("GI-33-5784-1999") == ""  # no tiene la forma: no se corrige a ojo


# ── Lo que junta ───────────────────────────────────────────────────────────


def test_junta_lo_de_cada_camino_con_su_gi_su_canal_y_su_evidencia(db, tmp_path):
    a_mano = _radicada(
        db,
        "HUS0000000001",
        numero_radicado="RAD-2026-77",
        radicado_en=_cuando(27),
        radicado_por="gestor@hus.test",
        radicado_observacion="Radicado en el portal de la entidad | GI-33-5700-2026",
        codigo_glosa="TA0201",
        valor_objetado=50000.0,
        valor_aceptado=10000.0,
    )
    por_ftp = _radicada(
        db,
        "HUS0000000002",
        eps="SALUD TOTAL",
        numero_radicado="GI-33-5784-2026",
        radicado_en=_cuando(1, 12),
        radicado_por="coord@hus.test",
        radicado_observacion=FTP,
    )
    # El robot del libro de radicación: no escribe observación ni quién en la glosa.
    por_robot = _radicada(db, "HUS0000000003", eps="COOSALUD", radicado_en=_cuando(20))
    db.add(
        RadicacionEpsRecord(
            glosa_id=por_robot.id,
            clave_idempotencia="COOSALUD|HUS0000000003|TA0201|INICIAL",
            eps="COOSALUD",
            portal="COOSALUD",
            estado="RADICADA",
            radicado_numero="VCO-555",
            comprobante_ruta=str(tmp_path / "no_esta.pdf"),
            actor="radicador-rpa",
        )
    )
    db.commit()
    # Solo el PDF del GI-33-5784-2026 está en el disco.
    (tmp_path / "GI-33-5784-2026").mkdir()
    (tmp_path / "GI-33-5784-2026" / "GI-33-5784-2026.pdf").write_bytes(b"%PDF-1.4")

    control = ce.armar(db, raiz=tmp_path)
    por_factura = {e.factura: e for e in control.envios}
    assert list(por_factura) == ["HUS0000000002", "HUS0000000001", "HUS0000000003"]  # nuevo arriba

    m = por_factura["HUS0000000001"]
    assert (m.glosa, m.gi, m.canal, m.radicado_de_la_entidad) == (
        a_mano.id,
        "GI-33-5700-2026",
        ce.A_MANO,
        "RAD-2026-77",
    )
    assert (m.fecha, m.quien, m.codigo) == (date(2026, 11, 27), "gestor@hus.test", "TA0201")
    assert (m.valor_glosado, m.valor_aceptado) == (50000.0, 10000.0)
    assert m.esta_en_el_disco().startswith("NO: GI-33-5700-2026.pdf")

    f = por_factura["HUS0000000002"]
    assert (f.gi, f.canal, f.radicado_de_la_entidad) == (
        "GI-33-5784-2026",
        "FTP de Salud Total, desde el motor",
        "",  # el número es el GI: Salud Total no da radicado
    )
    assert f.esta_en_el_disco() == "SÍ" and f.fuente == f"Glosa #{por_ftp.id}"

    r = por_factura["HUS0000000003"]
    assert (r.canal, r.radicado_de_la_entidad, r.quien, r.gi) == (
        "Robot del portal (COOSALUD)",
        "VCO-555",
        "radicador-rpa",
        "",
    )
    assert r.esta_en_el_disco() == "NO: no_esta.pdf" and "libro de radicación" in r.fuente


def test_lo_del_robot_de_subir_excel_va_aparte_y_no_se_repite(db):
    db.add_all(
        [
            EnvioFacturaRecord(
                entidad="MUTUAL SER EPS",
                factura="HUS0000000010",
                estado="ENVIADA",
                valor=3000.0,
                enviada_en=_cuando(15),
                autorizado_por="coord@hus.test",
                evidencia_json='["D:\\\\EVIDENCIA\\\\HUS0000000010.pdf"]',
            ),
            # Esta ya salió por su glosa: no se repite.
            EnvioFacturaRecord(
                entidad="MUTUAL SER EPS",
                factura="HUS0000000011",
                estado="ENVIADA_PARCIALMENTE",
                enviada_en=_cuando(16),
            ),
            # La que no se envió no es un envío.
            EnvioFacturaRecord(entidad="MUTUAL SER EPS", factura="HUS0000000012", estado="ERROR"),
        ]
    )
    db.commit()
    _radicada(db, "HUS0000000011", eps="MUTUAL SER EPS", radicado_en=_cuando(16))
    envios = ce.armar(db, raiz=Path("/no/existe")).envios
    assert sorted(e.factura for e in envios) == ["HUS0000000010", "HUS0000000011"]
    robot = next(e for e in envios if e.factura == "HUS0000000010")
    assert robot.canal == ce.ROBOT_DE_SUBIR_EXCEL and robot.glosa is None
    assert robot.quien == "Lo autorizó coord@hus.test" and robot.valor_glosado == 3000.0
    assert robot.evidencia == ["D:\\EVIDENCIA\\HUS0000000010.pdf"]
    assert "Envío de factura #" in robot.fuente


def test_lo_que_no_esta_radicado_no_sale(db):
    _radicada(db, "HUS0000000020", workflow_state="RESPONDIDA")
    _radicada(db, "HUS0000000021", estado="DUPLICADA_OCULTA")  # duplicada oculta
    assert ce.armar(db, raiz=Path("/no/existe")).envios == []


def test_filtra_por_fechas_entidad_y_facturas(db):
    _radicada(db, "HUS0000000030", radicado_en=_cuando(10))
    _radicada(db, "HUS0000000031", radicado_en=_cuando(20), eps="COOSALUD")
    _radicada(db, "HUS0000000032")  # sin fecha
    raiz = Path("/no/existe")

    c = ce.armar(db, desde=date(2026, 11, 15), raiz=raiz)
    assert [e.factura for e in c.envios] == ["HUS0000000031"] and c.sin_fecha_fuera == 1
    c = ce.armar(db, hasta=date(2026, 11, 10), raiz=raiz)
    assert [e.factura for e in c.envios] == ["HUS0000000030"]
    c = ce.armar(db, entidad="coosa", raiz=raiz)
    assert [e.factura for e in c.envios] == ["HUS0000000031"]
    # «HUS30» es la misma factura HUS0000000030 (como en los robots).
    c = ce.armar(db, facturas=["HUS30", "HUS0000000032"], raiz=raiz)
    assert sorted(e.factura for e in c.envios) == ["HUS0000000030", "HUS0000000032"]
    assert c.facturas == 2
    assert len(ce.armar(db, raiz=raiz).envios) == 3  # sin filtro, también la sin fecha


def test_fechas_al_reves(db):
    with pytest.raises(ce.FechasAlReves, match="es después de"):
        ce.armar(db, desde=date(2026, 12, 1), hasta=date(2026, 11, 1), raiz=Path("/no/existe"))


# ── El Excel ───────────────────────────────────────────────────────────────


def _libro(contenido: bytes):
    return load_workbook(BytesIO(contenido))


def test_el_excel_trae_sus_tres_hojas_y_no_trae_al_paciente(db, tmp_path):
    _radicada(
        db,
        "HUS0000000040",
        numero_radicado="GI-33-5784-2026",
        radicado_en=_cuando(30),
        radicado_observacion=CORREO,
        valor_objetado=125000.5,
    )
    wb = _libro(ce.a_excel(ce.armar(db, raiz=tmp_path), generado_por="Coordinación <c@hus.test>"))
    assert wb.sheetnames == ["ENVIOS", "POR ENTIDAD", "COMO SE ARMO"]

    ws = wb["ENVIOS"]
    assert [c.value for c in ws[1]] == [c for c, _ in ce.COLUMNAS]
    fila = {cab: c.value for cab, c in zip([c for c, _ in ce.COLUMNAS], ws[2])}
    assert fila["FECHA"].date() == date(2026, 11, 30) and ws["A2"].number_format == "DD/MM/YYYY"
    assert fila["FACTURA"] == "HUS0000000040" and fila["GI"] == "GI-33-5784-2026"
    assert fila["CANAL"] == "Correo, desde el motor"
    assert fila["VALOR GLOSADO"] == 125000.5 and ws["G2"].number_format == '"$" #,##0'
    assert fila["¿ESTÁ EN EL DISCO?"].startswith("NO")
    assert ws.auto_filter.ref == "A1:P2" and ws.freeze_panes == "A2"

    entidades = wb["POR ENTIDAD"]
    assert [c.value for c in entidades[1]][:4] == ["ENTIDAD", "ENVÍOS", "FACTURAS", "VALOR GLOSADO"]
    assert [c.value for c in entidades[2]][1:3] == [1, 1]

    como = {f[0].value: f[1].value for f in wb["COMO SE ARMO"].iter_rows(min_row=2)}
    assert como["Armado por"] == "Coordinación <c@hus.test>"
    assert como["Filtros"] == "ninguno: todo lo enviado"
    assert "nombre del paciente" in como["Lo que no trae"]

    # El paciente no sale en ninguna celda de ninguna hoja (Ley 1581 de 2012).
    for hoja in wb.worksheets:
        for fila in hoja.iter_rows(values_only=True):
            assert not any(PACIENTE in str(v) for v in fila if v is not None)


def test_sin_envios_el_excel_lo_dice(db):
    wb = _libro(ce.a_excel(ce.armar(db, desde=date(2026, 1, 1), raiz=Path("/no/existe"))))
    ws = wb["ENVIOS"]
    assert ws["A2"].value == "No hay envíos con estos filtros."
    como = {f[0].value: f[1].value for f in wb["COMO SE ARMO"].iter_rows(min_row=2)}
    assert como["Envíos"] == 0 and como["Filtros"].startswith("radicadas desde el 01/01/2026")
