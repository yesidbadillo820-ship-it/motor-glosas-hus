"""Las cifras del mes para el Inicio (pedido de Yesid, 10-11-2026).

Yesid mandó dos imágenes de ejemplo: «me gustaria que en el inicio salga
valores y datos asi» (el embudo del dinero) y «algo asi» (las normas que más
se citan y el caso del mes, contado completo). Aquí se prueba, con datos
inventados, que cada cifra salga de su tabla, que lo que no está en el mes no
entre, y que lo que el motor no tiene salga «sin dato» y no en cero.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import (
    MESA_ABIERTA,
    MESA_CERRADA,
    AgendaConciliacionRecord,
    GlosaRecord,
    MesaConciliacionRecord,
    MesaLineaRecord,
    RadicacionCuentaRecord,
)
from app.services import inicio_del_mes as svc

HOY = date(2026, 11, 10)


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


def _dt(y, m, d, h=12) -> datetime:
    """Un momento en Bogotá (UTC-5), guardado en UTC como lo guarda el motor."""
    return datetime(y, m, d, h, tzinfo=timezone.utc) + timedelta(hours=5)


def _glosa(db, **kw) -> GlosaRecord:
    datos = {
        "eps": "NUEVA EPS",
        "tercero_nombre": "NUEVA EPS S.A.",
        "factura": "HUS0000100001",
        "codigo_glosa": "TA0201",
        "valor_objetado": 100_000,
        "valor_aceptado": 0,
        "estado": "PENDIENTE",
        "fecha_recepcion": datetime(2026, 11, 3),
    }
    datos.update(kw)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    return g


def _radicacion(db, factura, valor, recibido, entidad="NUEVA EPS S.A."):
    db.add(
        RadicacionCuentaRecord(
            factura=factura, envio="E1", valor=valor, f_recibido=recibido, entidad=entidad
        )
    )
    db.commit()


def _mesa(db, lineas, estado=MESA_CERRADA, cerrado_en=None, razon="NUEVA EPS S.A.", **kw):
    m = MesaConciliacionRecord(
        nit="900000001",
        razon_social=razon,
        numero_acta=kw.pop("numero_acta", "900"),
        estado=estado,
        cerrado_en=cerrado_en,
        **kw,
    )
    db.add(m)
    db.commit()
    for i, ln in enumerate(lineas):
        db.add(MesaLineaRecord(mesa_id=m.id, orden=i, **ln))
    db.commit()
    return m


# ── Lo facturado ─────────────────────────────────────────────────────────


def test_sin_la_radicacion_del_dgh_lo_facturado_es_sin_dato(db):
    f = svc.embudo(db, "", HOY)["facturado"]
    assert f["valor"] is None and f["facturas"] is None
    assert "Radicación de Cuentas del DGH" in f["sin_dato"]


def test_lo_facturado_es_lo_recibido_en_el_mes(db):
    _radicacion(db, "HUS0000100001", 1_000_000, datetime(2026, 11, 2))
    _radicacion(db, "HUS0000100002", 500_000, datetime(2026, 11, 9))
    _radicacion(db, "HUS0000100003", 9_000_000, datetime(2026, 10, 31))  # otro mes
    _radicacion(db, "HUS0000100004", 700_000, datetime(2026, 11, 5), entidad="SANITAS S.A.")
    f = svc.embudo(db, "", HOY)["facturado"]
    assert f["valor"] == 2_200_000 and f["facturas"] == 3
    assert "sin_dato" not in f
    assert svc.embudo(db, "sanitas", HOY)["facturado"]["valor"] == 700_000


# ── Lo glosado y lo respondido ───────────────────────────────────────────


def test_la_s_de_devolucion_en_la_hoja_de_glosas_cuenta_como_glosa(db):
    """P-227 (PN-73, 23-11-2026). Yesid: «Como glosas, en todo». Las filas de la hoja
    de glosas marcadas «S» en «DEVOLUCION S/N» (30 en el libro del 17-11, casi todas
    de tarifa) son glosas: se suman en lo glosado. La devolución de verdad, con su
    causal DE…, sigue por fuera."""
    _glosa(db, factura="HUS0000100011", valor_objetado=40_000, es_devolucion="S")
    _glosa(
        db, factura="HUS0000100012", valor_objetado=90_000, es_devolucion="S", codigo_glosa="DE1601"
    )
    e = svc.embudo(db, "", HOY)
    assert e["glosado"]["valor"] == 40_000 and e["glosado"]["glosas"] == 1


def test_lo_glosado_cuenta_lo_que_llego_en_el_mes_sin_devoluciones(db):
    _glosa(db, factura="HUS0000100001", valor_objetado=300_000)
    _glosa(db, factura="HUS0000100001", valor_objetado=200_000, codigo_glosa="SO0101")
    # La devolución, por su causal (DE…). P-227 (PN-73): la «S» sola ya no lo es.
    _glosa(
        db, factura="HUS0000100002", valor_objetado=50_000, es_devolucion="1", codigo_glosa="DE5601"
    )
    _glosa(db, factura="HUS0000100003", valor_objetado=70_000, estado="ANULADA")
    _glosa(
        db, factura="HUS0000100004", valor_objetado=900_000, fecha_recepcion=datetime(2026, 10, 30)
    )
    # Sin fecha de recepción: cuenta por el día en que entró al motor.
    _glosa(
        db,
        factura="HUS0000100005",
        valor_objetado=100_000,
        fecha_recepcion=None,
        creado_en=_dt(2026, 11, 4),
    )
    _radicacion(db, "HUS0000100001", 2_000_000, datetime(2026, 11, 2))
    e = svc.embudo(db, "", HOY)
    assert e["glosado"]["valor"] == 600_000
    assert e["glosado"]["glosas"] == 3 and e["glosado"]["facturas"] == 2
    assert e["glosado"]["sin_fecha_de_recepcion"] == 1
    assert e["glosado"]["pct_del_facturado"] == 30.0


def test_respondido_a_tiempo_es_lo_radicado_el_ultimo_dia_del_plazo_o_antes(db):
    """El plazo es el del motor: 15 días hábiles desde la recepción (PN-24),
    la misma fecha de Vencimientos. Recibidas el 14-10-2026, con el festivo
    del 2 de noviembre en medio, el plazo va hasta el 5 de noviembre."""
    octubre = datetime(2026, 10, 14)
    # A tiempo, aunque el VENCE guardado de Cartera diga el 2 de noviembre.
    _glosa(
        db,
        valor_objetado=100_000,
        fecha_recepcion=octubre,
        radicado_en=_dt(2026, 11, 5),
        fecha_vencimiento=datetime(2026, 11, 2),
    )
    # Tarde: un día hábil después, aunque Cartera diga el 30.
    _glosa(
        db,
        valor_objetado=40_000,
        fecha_recepcion=octubre,
        radicado_en=_dt(2026, 11, 6),
        fecha_vencimiento=datetime(2026, 11, 30),
    )
    # Radicada en octubre: no es de este mes.
    _glosa(db, valor_objetado=999_000, fecha_recepcion=octubre, radicado_en=_dt(2026, 10, 20))
    # Llegó en noviembre y sigue sin contestar: es lo glosado del mes.
    _glosa(db, valor_objetado=200_000)
    e = svc.embudo(db, "", HOY)
    r = e["respondido"]
    assert r["valor"] == 100_000 and r["glosas"] == 1
    assert r["tarde"] == {"glosas": 1, "valor": 40_000}
    assert r["sin_vencimiento"] == 0
    assert "15 días hábiles desde la recepción" in r["fuente"]
    assert e["glosado"]["valor"] == 200_000 and r["pct_del_glosado"] == 50.0


def test_sin_fecha_de_recepcion_se_usa_la_de_radicacion_y_despues_el_vence_de_cartera(db):
    sin_recepcion = {"fecha_recepcion": None, "creado_en": _dt(2026, 10, 14)}
    # Con la radicación de la factura: el plazo va hasta el 5 de noviembre.
    _glosa(
        db,
        valor_objetado=10_000,
        fecha_radicacion_factura=datetime(2026, 10, 14),
        radicado_en=_dt(2026, 11, 6),
        **sin_recepcion,
    )
    # Sin ninguna de las dos: manda el VENCE guardado de Cartera.
    _glosa(
        db,
        valor_objetado=20_000,
        radicado_en=_dt(2026, 11, 6),
        fecha_vencimiento=datetime(2026, 11, 9),
        **sin_recepcion,
    )
    # Sin ninguna fecha no se sabe si fue a tiempo: se cuenta aparte.
    _glosa(db, valor_objetado=30_000, radicado_en=_dt(2026, 11, 6), **sin_recepcion)
    r = svc.embudo(db, "", HOY)["respondido"]
    assert r["valor"] == 20_000 and r["glosas"] == 1
    assert r["tarde"] == {"glosas": 1, "valor": 10_000}
    assert r["sin_vencimiento"] == 1


def test_a_las_once_de_la_noche_en_bogota_sigue_siendo_el_mismo_dia(db):
    """Radicada el 5 a las 11 p. m. de Bogotá (el 6 en UTC), con el plazo hasta el 5."""
    _glosa(
        db,
        fecha_recepcion=datetime(2026, 10, 14),
        radicado_en=datetime(2026, 11, 6, 4, tzinfo=timezone.utc),
    )
    r = svc.embudo(db, "", HOY)["respondido"]
    assert r["glosas"] == 1 and r["tarde"]["glosas"] == 0


# ── Lo conciliado ────────────────────────────────────────────────────────


def test_levantado_y_sostenido_salen_de_las_mesas_cerradas_en_el_mes(db):
    _mesa(
        db,
        [
            {"glosa_inicial": 100, "levanta_entidad": 100},
            {"glosa_inicial": 50, "acepta_ips": 50},
            {"glosa_inicial": 30, "ratificado": 30},
            {"glosa_inicial": 20},  # sin decidir: el acta lo firma ratificado
        ],
        cerrado_en=_dt(2026, 11, 8),
    )
    _mesa(db, [{"glosa_inicial": 999, "levanta_entidad": 999}], estado=MESA_ABIERTA)
    _mesa(db, [{"glosa_inicial": 999, "levanta_entidad": 999}], cerrado_en=_dt(2026, 10, 28))
    _mesa(
        db,
        [{"glosa_inicial": 999, "levanta_entidad": 999}],
        cerrado_en=_dt(2026, 11, 8),
        eliminada_en=_dt(2026, 11, 9),
    )
    e = svc.embudo(db, "", HOY)
    assert e["levantado"]["valor"] == 100 and e["levantado"]["mesas"] == 1
    assert e["sostenido"]["valor"] == 100
    assert e["sostenido"]["aceptado"] == 50 and e["sostenido"]["ratificado"] == 50
    assert e["por_conciliar"] == 200
    assert e["levantado"]["pct_de_lo_conciliado"] == 50.0
    assert e["sostenido"]["pct_de_lo_conciliado"] == 50.0


def test_sin_mesas_cerradas_no_hay_porcentaje_inventado(db):
    e = svc.embudo(db, "", HOY)
    assert e["levantado"]["valor"] == 0 and e["levantado"]["pct_de_lo_conciliado"] is None


def test_las_ratificadas_sin_mesa_agendada(db):
    _glosa(
        db,
        estado="RATIFICADA",
        valor_objetado=300_000,
        valor_aceptado=100_000,
        fecha_vencimiento=datetime(2026, 11, 14),
    )
    _glosa(db, estado="RATIFICADA", valor_objetado=50_000, fecha_vencimiento=datetime(2026, 11, 2))
    _glosa(
        db,
        estado="RATIFICADA",
        valor_objetado=80_000,
        eps="COOSALUD",
        tercero_nombre="COOSALUD EPS",
    )
    db.add(AgendaConciliacionRecord(fecha="2026-11-20", entidad="COOSALUD", estado="PROGRAMADA"))
    # Una mesa ya pasada o cancelada no cuenta.
    db.add(AgendaConciliacionRecord(fecha="2026-11-03", entidad="NUEVA EPS", estado="PROGRAMADA"))
    db.add(AgendaConciliacionRecord(fecha="2026-11-25", entidad="NUEVA EPS", estado="CANCELADA"))
    db.commit()
    r = svc.embudo(db, "", HOY)["ratificadas_sin_mesa"]
    assert r["glosas"] == 2 and r["valor"] == 250_000
    assert r["proxima_vence"] == "2026-11-14" and r["vencidas"] == 1


# ── Las normas que más se citan ──────────────────────────────────────────


def test_las_normas_cuentan_escritos_no_menciones(db):
    escrito = (
        "<p>Conforme a la Ley 1438 de 2011, artículo 57, y otra vez la LEY 1438 DE 2011, "
        "y el Decreto 4747 de 2007.</p>"
    )
    _glosa(db, dictamen=escrito, dictamen_generado_en=_dt(2026, 11, 4))
    _glosa(db, dictamen="Según la Ley 1438/2011.", dictamen_generado_en=_dt(2026, 11, 5))
    _glosa(
        db, dictamen="Resolución 3100 de 2019", dictamen_generado_en=_dt(2026, 10, 5)
    )  # otro mes
    n = svc.normas_mas_citadas(db, "", HOY)
    assert n["escritos"] == 2
    primero, segundo = n["normas"][:2]
    assert primero["norma"] == "Ley 1438/2011" and primero["escritos"] == 2
    assert segundo["norma"] == "Decreto 4747/2007" and segundo["escritos"] == 1
    assert all(x["norma"] != "Res. 3100/2019" for x in n["normas"])


def test_sin_escritos_en_el_mes_no_hay_normas(db):
    n = svc.normas_mas_citadas(db, "", HOY)
    assert n["escritos"] == 0 and n["normas"] == []


# ── El caso del mes ──────────────────────────────────────────────────────


def test_el_caso_del_mes_es_la_de_mas_plata_en_discusion(db):
    _glosa(db, valor_objetado=50_000)
    grande = _glosa(
        db,
        factura="HUS0000200001",
        codigo_glosa="FA0101",
        valor_objetado=18_400_000,
        valor_aceptado=0,
        fecha_recepcion=datetime(2026, 11, 3),
        dictamen="escrito",
        dictamen_generado_en=_dt(2026, 11, 4),
        modelo_ia="claude",
        radicado_en=_dt(2026, 11, 9),
        tercero_nombre="COOSALUD EPS",
    )
    _glosa(db, valor_objetado=90_000_000, estado="LEVANTADA")  # ya sin plata en discusión
    _mesa(
        db,
        [
            {
                "glosa_id": grande.id,
                "glosa_inicial": 18_400_000,
                "factura_clave": "200001",
                "cod_glosa": "FA0101",
            }
        ],
        estado=MESA_ABIERTA,
        fecha_conciliacion=datetime(2026, 11, 12),
        numero_acta="910",
    )
    c = svc.caso_del_mes(db, "", HOY)
    assert c["hay"] and c["glosa_id"] == grande.id
    assert c["entidad"] == "COOSALUD EPS" and c["en_discusion"] == 18_400_000
    assert [(p["paso"], p["fecha"]) for p in c["pasos"]] == [
        ("Llegó", "2026-11-03"),
        ("Análisis IA", "2026-11-04"),
        ("Radicada", "2026-11-09"),
        ("Mesa", "2026-11-12"),
        ("Levantada", None),
    ]
    assert c["acta"] == "910"
    assert c["plazo_dias_habiles"] is None, "ya se radicó: no corre plazo"


def test_el_caso_cerrado_en_mesa_dice_en_que_termino(db):
    g = _glosa(db, valor_objetado=1_000_000, radicado_en=_dt(2026, 11, 5))
    _mesa(
        db,
        [{"glosa_id": g.id, "glosa_inicial": 1_000_000, "levanta_entidad": 1_000_000}],
        cerrado_en=_dt(2026, 11, 8),
        fecha_conciliacion=datetime(2026, 11, 8),
    )
    pasos = svc.caso_del_mes(db, "", HOY)["pasos"]
    assert pasos[3] == {"paso": "Mesa", "fecha": "2026-11-08"}
    assert pasos[4] == {"paso": "Levantada", "fecha": "2026-11-08"}


def test_un_escrito_de_texto_fijo_no_se_llama_analisis_ia(db):
    _glosa(db, dictamen="texto", dictamen_generado_en=_dt(2026, 11, 4), modelo_ia="texto_fijo")
    assert svc.caso_del_mes(db, "", HOY)["pasos"][1]["paso"] == "Escrito sin IA"


def test_sin_radicar_dice_cuantos_dias_habiles_quedan(db):
    _glosa(db, fecha_recepcion=datetime(2026, 11, 6))
    c = svc.caso_del_mes(db, "", HOY)
    assert isinstance(c["plazo_dias_habiles"], int)


def test_sin_glosas_en_el_mes_no_hay_caso(db):
    c = svc.caso_del_mes(db, "", HOY)
    assert c["hay"] is False and "ninguna glosa" in c["motivo"]


# ── Todo junto ───────────────────────────────────────────────────────────


def test_una_pieza_caida_no_tumba_las_otras(db, monkeypatch):
    def caida(*a, **k):
        raise RuntimeError("se cayó")

    monkeypatch.setattr(svc, "embudo", caida)
    d = svc.cifras_del_mes(db, "", HOY)
    assert d["mes"] == "2026-11" and d["etiqueta"] == "noviembre 2026"
    assert "error" in d["embudo"]
    assert d["normas"]["escritos"] == 0 and d["caso"]["hay"] is False


def test_dos_normas_con_el_mismo_numero_salen_sin_ano():
    """El catálogo tiene la Resolución 1885 de 2018 y la de 2024: el escrito se
    lee sin el año, así que no se adivina cuál citó."""
    catalogo = svc._catalogo_de_normas()
    assert ("res", "1885") not in catalogo
    assert svc._nombre_de_norma("res", "1885", catalogo) == ("Res. 1885", "")
    assert svc._nombre_de_norma("ley", "1438", catalogo)[0] == "Ley 1438/2011"
