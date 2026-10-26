"""«Abrir mesa» pregunta a la base una vez por pareja factura-código.

24-10-2026, inventario con evidencia (base de datos). Por cada renglón, abrir la
mesa hacía dos consultas con «factura LIKE '%…%'», que no puede usar índice y
recorre todo el historial. Con la hoja de trabajo del 22-10 (11.239 renglones)
eran 22.367 consultas: 20,7 s con un historial de 30.000 glosas en disco. En el
PC, con el historial de verdad, pasaba de los 100 s del túnel. Con una pregunta
por pareja: 553 consultas y 2,6 s, con la misma mesa.
"""

from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database import Base, registrar_pragmas_sqlite
from app.models.db import ConceptoGlosaRecord, GlosaRecord, MesaLineaRecord
from app.services import acta_conciliacion_armar as armador
from app.services import mesa_conciliacion as svc
from app.services.acta_conciliacion_excel import Acta, LineaActa

PAREJAS = [
    ("HUS0000500001", "TA0201"),
    ("HUS0000500001", "SO2101"),
    ("HUS0000500002", "TA0201"),
    ("HUS0000500002", "FA0801"),
    ("HUS0000500003", "TA0201"),
    ("HUS0000500003", "CO0101"),
]


def _base(tmp_path):
    eng = create_engine(
        f"sqlite:///{tmp_path / 'motor.db'}", connect_args={"check_same_thread": False}
    )
    registrar_pragmas_sqlite(eng)
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    for factura, cod in PAREJAS[:4]:  # dos parejas sin glosa en el motor
        g = GlosaRecord(
            eps="X",
            paciente="P",
            factura=factura,
            codigo_glosa=cod,
            valor_objetado=1000,
            etapa="INICIAL",
        )
        s.add(g)
        s.flush()
        s.add(
            ConceptoGlosaRecord(
                glosa_id=g.id, factura=factura, codigo_glosa=cod, centro_costo="URGENCIAS"
            )
        )
    s.commit()
    return eng, s


def _acta(renglones: int) -> armador.Resultado:
    lineas = [
        LineaActa(
            fila_excel=i + 10,
            item=str(i + 1),
            factura=PAREJAS[i % len(PAREJAS)][0],
            cod_glosa=PAREJAS[i % len(PAREJAS)][1],
            glosa_inicial=1000.0,
            pendiente=1000.0,
        )
        for i in range(renglones)
    ]
    return armador.Resultado(acta=Acta(nit="1", razon_social="EPS", numero_acta="1", lineas=lineas))


def test_una_pregunta_por_pareja(tmp_path):
    eng, s = _base(tmp_path)
    consultas = []

    @event.listens_for(eng, "before_cursor_execute")
    def contar(conn, cursor, sentencia, *a):
        if sentencia.lstrip().upper().startswith("SELECT"):
            consultas.append(sentencia)

    resultado = _acta(300)
    mesa = svc.abrir_con(s, resultado, armador.Encabezado(), usuario="x", facturas_en_lista=0)
    s.commit()
    # Antes: 2 por renglón (600). Ahora: 2 por pareja (12), más las de la mesa.
    assert len(consultas) <= 2 * len(PAREJAS) + 5, len(consultas)
    lineas = (
        s.query(MesaLineaRecord)
        .filter(MesaLineaRecord.mesa_id == mesa.id)
        .order_by(MesaLineaRecord.orden)
        .all()
    )
    assert len(lineas) == 300
    # Lo que queda guardado es lo mismo que daba preguntar renglón por renglón.
    for linea in lineas:
        clave = armador.clave_factura(linea.factura)
        assert linea.glosa_id == svc.glosa_del_motor(s, clave, linea.cod_glosa)
        assert linea.centro_costo == (svc._contables_de(s, clave, linea.cod_glosa)[0] or None)
    con_glosa = {(x.factura, x.cod_glosa) for x in lineas if x.glosa_id}
    assert con_glosa == set(PAREJAS[:4])
