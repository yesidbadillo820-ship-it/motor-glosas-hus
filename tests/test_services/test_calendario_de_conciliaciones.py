"""El calendario de conciliaciones (29-10-2026, etapa 2 del plan).

Yesid, 29-10-2026: «colocar un calendario en conciliaciones pero grande
dinamico donde coloquen los datos de la conciliacion y hasta el link para no
perder nada». Hasta hoy las mesas viven en un Excel con una hoja por mes y un
renglón «ENTIDAD - tipo - responsable» por mesa, sin hora, enlace, valor,
estado ni acta (bitácora 2026-10-29_1016).

Aquí se prueba, con un cronograma INVENTADO que tiene la misma forma (ningún
nombre de persona real; las entidades son del catálogo del motor):
· que cada renglón se parta bien en entidad, tipo, responsable y hora;
· que se lean todas las mesas, con su fecha, y las notas del mes;
· que lo dudoso entre marcado «para revisar» con su motivo (P-148), nunca
  descartado: sin tipo, la celda del día sin fecha, la entidad que el motor no
  conoce;
· que cargar el mismo Excel dos veces no duplique nada;
· que anotar, cambiar, quitar y recuperar validen lo que deben (el enlace solo
  http/https, la hora de fin después de la de inicio, el acta que existe);
· que el Excel que se baja tenga la forma del cronograma y no lleve el enlace.
"""

from __future__ import annotations

import io
from datetime import date, datetime, timedelta

import pytest
from openpyxl import Workbook, load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import (
    MESA_ELIMINADA,
    AgendaConciliacionRecord,
    GlosaRecord,
    MesaConciliacionRecord,
)
from app.services import agenda_conciliaciones as svc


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


def cronograma(
    anio: int,
    mes: int,
    mesas: dict[int, list[str]],
    sin_fecha: tuple[int, ...] = (),
    con_formula: tuple[int, ...] = (),
    notas: str = "",
) -> Workbook:
    """Una hoja de mes con la forma del cronograma de 2026: los días de la
    semana arriba, una fila de fechas por semana y, debajo de cada día, tres
    filas para las mesas (un renglón por celda; una celda puede traer dos con
    un salto de línea)."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = svc.MESES[mes - 1] + f" {anio}"
    agregar_mes(hoja, anio, mes, mesas, sin_fecha, con_formula, notas)
    return libro


def agregar_mes(hoja, anio, mes, mesas, sin_fecha=(), con_formula=(), notas=""):
    hoja["A1"] = f"CRONOGRAMA DE CONCILIACIONES {anio}"
    for i, d in enumerate(
        ("LUNES", "MARTES", "MIÉRCOLES", "JUEVES", "VIERNES", "SÁBADO", "DOMINGO")
    ):
        hoja.cell(row=2, column=i + 1, value=d)
    primero = date(anio, mes, 1)
    lunes = primero - timedelta(days=primero.weekday())
    fila = 3
    while lunes.month == mes or lunes < primero:
        for i in range(7):
            d = lunes + timedelta(days=i)
            if d.month == mes and d.day in sin_fecha:
                pass  # la celda del día quedó en blanco
            elif d.month == mes and d.day in con_formula:
                # Una fórmula sin valor guardado: así la lee openpyxl cuando el
                # archivo no lo calculó Excel. Para el motor es una celda sin fecha.
                hoja.cell(row=fila, column=i + 1, value=f"=A{fila}+{i}")
            else:
                hoja.cell(row=fila, column=i + 1, value=datetime(d.year, d.month, d.day))
            if d.month == mes:
                for k, texto in enumerate(mesas.get(d.day, [])):
                    hoja.cell(row=fila + 1 + k, column=i + 1, value=texto)
        fila += 4
        lunes += timedelta(days=7)
    if notas:
        hoja.cell(row=fila + 1, column=1, value="NOTAS")
        hoja.cell(row=fila + 2, column=1, value=notas)


def bytes_de(libro: Workbook) -> bytes:
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


# ── Partir un renglón ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "renglon, esperado",
    [
        ("NUEVA EPS - GLOSAS - GESTOR UNO", ("NUEVA EPS", "GLOSAS", "GESTOR UNO", None)),
        ("nueva eps - glosas - gestor uno 9:30 am", ("NUEVA EPS", "GLOSAS", "gestor uno", "09:30")),
        ("SANITAS - CARTERA - GESTORA DOS 3 pm", ("SANITAS", "CARTERA", "GESTORA DOS", "15:00")),
        (
            "AXA COLPATRIA SOAT - GLOSAS - GESTOR TRES",
            ("AXA COLPATRIA SOAT", "GLOSAS", "GESTOR TRES", None),
        ),
        ("COOSALUD-DEVOLUCIONES-GESTORA", ("COOSALUD", "DEVOLUCIONES", "GESTORA", None)),
        ("FAMISANAR – COVID – GESTOR", ("FAMISANAR", "COVID", "GESTOR", None)),
        ("POSITIVA - CIRCULAR 030 - GESTOR", ("POSITIVA", "CIRCULAR_030", "GESTOR", None)),
        ("SURA - SOAT - GESTOR 14:00", ("SURA", "SOAT", "GESTOR", "14:00")),
    ],
)
def test_el_renglon_se_parte_en_entidad_tipo_responsable_y_hora(renglon, esperado):
    entidad, tipo, responsable, hora, motivos = svc.partir_renglon(renglon)
    assert (entidad, tipo, responsable, hora) == esperado
    assert motivos == []


def test_sin_tipo_entra_marcado_y_no_se_inventa():
    entidad, tipo, responsable, _h, motivos = svc.partir_renglon("SANITAS - GESTORA DOS")
    assert (entidad, tipo, responsable) == ("SANITAS", None, "GESTORA DOS")
    assert motivos == ["sin tipo escrito"]


def test_dos_tipos_en_el_renglon_toma_el_primero_escrito_y_lo_dice():
    _e, tipo, _r, _h, motivos = svc.partir_renglon("COMPENSAR - GLOSAS Y DEVOLUCIONES - GESTOR")
    assert tipo == "GLOSAS"
    _e, tipo, _r, _h, _m = svc.partir_renglon("COMPENSAR - DEVOLUCIONES Y GLOSAS - GESTOR")
    assert tipo == "DEVOLUCIONES"
    assert any("más de un tipo" in m for m in motivos)


def test_un_renglon_sin_guiones_entra_entero():
    entidad, tipo, responsable, _h, motivos = svc.partir_renglon("SALUD TOTAL")
    assert (entidad, tipo, responsable) == ("SALUD TOTAL", None, None)
    assert "sin tipo escrito" in motivos and "sin responsable" in motivos


# ── Leer el cronograma ───────────────────────────────────────────────────


MESAS_NOVIEMBRE = {
    3: ["NUEVA EPS - GLOSAS - GESTOR UNO"],
    5: ["SANITAS - SOAT - GESTORA DOS\nCOOSALUD - CARTERA - GESTOR TRES"],
    12: ["FAMISANAR - DEVOLUCIONES - GESTORA DOS", "COMPENSAR - GESTOR UNO"],
    20: ["POSITIVA - COVID - GESTOR TRES"],
    27: ["SURA - CIRCULAR 030 - GESTORA DOS"],
}


def test_se_leen_todas_las_mesas_con_su_fecha_y_su_celda():
    leido = svc.leer_cronograma(
        bytes_de(cronograma(2026, 11, MESAS_NOVIEMBRE, notas="Traer las actas firmadas"))
    )
    assert len(leido.mesas) == 7
    por_fecha = {}
    for m in leido.mesas:
        por_fecha.setdefault(m.fecha, []).append(m)
    assert [m.entidad for m in por_fecha["2026-11-05"]] == ["SANITAS", "COOSALUD"]
    assert por_fecha["2026-11-03"][0].tipo == "GLOSAS"
    assert por_fecha["2026-11-27"][0].tipo == "CIRCULAR_030"
    assert all("!" not in m.celda and m.hoja.startswith("NOVIEMBRE") for m in leido.mesas)
    assert leido.notas == {(2026, 11): "Traer las actas firmadas"}


def test_los_nombres_de_los_dias_y_los_titulos_no_son_mesas():
    leido = svc.leer_cronograma(bytes_de(cronograma(2026, 11, MESAS_NOVIEMBRE)))
    textos = " ".join(m.texto_original for m in leido.mesas)
    assert "LUNES" not in textos and "CRONOGRAMA" not in textos


@pytest.mark.parametrize("como", ["sin_fecha", "con_formula"])
def test_la_celda_del_dia_sin_fecha_se_deduce_y_queda_para_revisar(como):
    kwargs = {como: (12,)}
    leido = svc.leer_cronograma(bytes_de(cronograma(2026, 11, MESAS_NOVIEMBRE, **kwargs)))
    del_12 = [m for m in leido.mesas if m.fecha == "2026-11-12"]
    assert len(del_12) == 2, "las mesas del día sin fecha no se pierden"
    assert all("no trae fecha" in m.motivos[0] and "12/11/2026" in m.motivos[0] for m in del_12)
    otras = [m for m in leido.mesas if m.fecha == "2026-11-03"]
    assert not any("no trae fecha" in x for m in otras for x in m.motivos)


def test_un_archivo_que_no_es_excel_se_dice():
    with pytest.raises(svc.AgendaInvalida, match="Excel"):
        svc.leer_cronograma(b"esto no es un excel")


def test_una_hoja_sin_fechas_avisa_y_no_inventa():
    libro = Workbook()
    libro.active.title = "DICIEMBRE"
    libro.active["B5"] = "NUEVA EPS - GLOSAS - GESTOR UNO"
    leido = svc.leer_cronograma(bytes_de(libro))
    assert leido.mesas == []
    assert any("no trae fechas" in a for a in leido.avisos)


def test_varios_meses_y_los_dias_repetidos_entre_hojas_cuentan_una_vez():
    libro = cronograma(2026, 10, {29: ["NUEVA EPS - GLOSAS - GESTOR UNO"]})
    hoja = libro.create_sheet("NOVIEMBRE 2026")
    agregar_mes(hoja, 2026, 11, {3: ["SANITAS - SOAT - GESTORA DOS"]})
    leido = svc.leer_cronograma(bytes_de(libro))
    svc._quitar_repetidas_entre_hojas(leido)
    assert sorted(m.fecha for m in leido.mesas) == ["2026-10-29", "2026-11-03"]


# ── Vista previa y carga ─────────────────────────────────────────────────


def test_vista_previa_cuenta_por_tipo_y_no_carga_nada(db):
    previa = svc.vista_previa(db, bytes_de(cronograma(2026, 11, MESAS_NOVIEMBRE)))
    assert previa["total"] == 7 and previa["nuevas"] == 7
    assert previa["por_tipo"]["Sin tipo"] == 1
    assert previa["por_tipo"]["Glosas"] == 1
    assert db.query(AgendaConciliacionRecord).count() == 0


def test_cargar_dos_veces_no_duplica(db):
    contenido = bytes_de(cronograma(2026, 11, MESAS_NOVIEMBRE, notas="Nota de noviembre"))
    primera = svc.confirmar_importacion(db, contenido, "Gestor de prueba")
    assert primera["cargadas"] == 7 and primera["notas_cargadas"] == 1
    segunda = svc.confirmar_importacion(db, contenido, "Gestor de prueba")
    assert segunda["cargadas"] == 0 and segunda["ya_estaban"] == 7
    assert db.query(AgendaConciliacionRecord).count() == 7
    previa = svc.vista_previa(db, contenido)
    assert previa["nuevas"] == 0 and previa["ya_en_calendario"] == 7


def test_lo_cargado_del_excel_dice_de_donde_salio_y_no_inventa_el_estado(db):
    svc.confirmar_importacion(db, bytes_de(cronograma(2026, 11, MESAS_NOVIEMBRE)), "Gestor")
    rec = db.query(AgendaConciliacionRecord).filter_by(fecha="2026-11-03").one()
    assert rec.origen == "EXCEL"
    assert rec.origen_detalle.startswith("NOVIEMBRE 2026!")
    assert rec.texto_original == "NUEVA EPS - GLOSAS - GESTOR UNO"
    assert rec.estado == "PROGRAMADA", "el Excel no dice si la mesa se hizo"


def test_la_misma_mesa_dos_veces_el_mismo_dia_son_dos(db):
    libro = cronograma(
        2026, 11, {10: ["NUEVA EPS - GLOSAS - GESTOR UNO", "NUEVA EPS - GLOSAS - GESTOR UNO"]}
    )
    assert svc.confirmar_importacion(db, bytes_de(libro), "G")["cargadas"] == 2


def test_la_entidad_desconocida_queda_para_revisar_y_la_conocida_no(db):
    db.add(
        GlosaRecord(
            eps="LA PREVISORA S.A. COMPAÑIA DE SEGUROS",
            paciente="X",
            factura="F1",
            valor_objetado=1,
        )
    )
    db.commit()
    libro = cronograma(
        2026, 11, {3: ["PREVISORA - SOAT - GESTOR"], 4: ["ENTIDAD INVENTADA XYZ - GLOSAS - GESTOR"]}
    )
    previa = svc.vista_previa(db, bytes_de(libro))
    motivos = {m["entidad"]: m["revisar_motivo"] or "" for m in previa["mesas"]}
    assert "catálogo" not in motivos["PREVISORA"]
    assert "catálogo" in motivos["ENTIDAD INVENTADA XYZ"]


# ── Anotar, cambiar, quitar ──────────────────────────────────────────────


def _mesa(db, **kw):
    datos = {
        "fecha": "2026-11-18",
        "entidad": "nueva eps",
        "tipo": "GLOSAS",
        "responsable": "Gestor Uno",
    }
    datos.update(kw)
    return svc.crear(db, datos, "Gestor de prueba")


def test_anotar_guarda_todo_lo_que_hoy_se_pierde(db):
    m = _mesa(
        db,
        hora_inicio="9:30",
        hora_fin="11:00",
        modalidad="virtual",
        enlace="https://meet.example.org/abc-defg",
        valor=1500000.5,
        notas="Llevar la hoja de trabajo",
    )
    assert m["entidad"] == "NUEVA EPS"
    assert (m["hora_inicio"], m["hora_fin"]) == ("09:30", "11:00")
    assert m["enlace"] == "https://meet.example.org/abc-defg"
    assert m["valor"] == 1500000.5
    assert m["estado"] == "PROGRAMADA" and m["origen"] == "MANUAL"
    assert m["creado_por"] == "Gestor de prueba"


@pytest.mark.parametrize(
    "malo, mensaje",
    [
        ({"enlace": "javascript:alert(1)"}, "https"),
        ({"enlace": "data:text/html,hola"}, "https"),
        ({"hora_inicio": "10:00", "hora_fin": "09:00"}, "después"),
        ({"hora_inicio": "25:00"}, "HH:MM"),
        ({"fecha": "2026-02-30"}, "no existe"),
        ({"fecha": "18/11/2026"}, "AAAA-MM-DD"),
        ({"tipo": "REUNION"}, "no es uno de"),
        ({"estado": "PERDIDA"}, "no es uno de"),
        ({"valor": -5}, "negativo"),
        ({"entidad": "  "}, "entidad"),
        ({"modalidad": "TELEPATIA"}, "VIRTUAL"),
    ],
)
def test_lo_que_no_se_puede_guardar_se_dice(db, malo, mensaje):
    with pytest.raises(svc.AgendaInvalida, match=mensaje):
        _mesa(db, **malo)


def test_el_valor_escrito_a_la_colombiana(db):
    assert _mesa(db, valor="$1.500.000,50")["valor"] == 1500000.5


def test_cambiar_y_marcar_revisada(db):
    svc.confirmar_importacion(
        db, bytes_de(cronograma(2026, 11, {12: ["COMPENSAR - GESTOR UNO"]})), "G"
    )
    rec = db.query(AgendaConciliacionRecord).one()
    assert rec.revisar == 1
    m = svc.actualizar(db, rec.id, {"tipo": "CARTERA", "revisada": True}, "Coordinación")
    assert (
        m["tipo"] == "CARTERA" and m["revisar"] is False and m["actualizado_por"] == "Coordinación"
    )


def test_quitar_no_borra_y_se_recupera(db):
    m = _mesa(db)
    svc.quitar(db, m["id"], "G")
    assert svc.listar(db, "2026-11-01", "2026-11-30") == []
    assert len(svc.listar(db, "2026-11-01", "2026-11-30", incluir_quitadas=True)) == 1
    with pytest.raises(svc.MesaNoEncontrada):
        svc.actualizar(db, m["id"], {"notas": "x"}, "G")
    svc.recuperar(db, m["id"], "G")
    assert len(svc.listar(db, "2026-11-01", "2026-11-30")) == 1


def test_unir_con_el_acta(db):
    acta = MesaConciliacionRecord(
        razon_social="NUEVA EPS S.A.", numero_acta="901", estado="ABIERTA"
    )
    eliminada = MesaConciliacionRecord(razon_social="X", numero_acta="902", estado=MESA_ELIMINADA)
    db.add_all([acta, eliminada])
    db.commit()
    m = _mesa(db, mesa_id=acta.id)
    assert m["mesa_id"] == acta.id and m["acta_numero"] == "901"
    with pytest.raises(svc.AgendaInvalida, match="no existe o fue eliminada"):
        svc.actualizar(db, m["id"], {"mesa_id": eliminada.id}, "G")
    assert svc.actualizar(db, m["id"], {"mesa_id": None}, "G")["mesa_id"] is None


def test_listar_filtra_y_ordena(db):
    _mesa(db, fecha="2026-11-20", hora_inicio="14:00", entidad="SANITAS", tipo="SOAT")
    _mesa(db, fecha="2026-11-20", hora_inicio="08:00")
    _mesa(db, fecha="2026-12-02")
    _mesa(db, fecha="2026-11-21", tipo=None)
    nov = svc.listar(db, "2026-11-01", "2026-11-30")
    assert [(m["fecha"], m["hora_inicio"]) for m in nov][:2] == [
        ("2026-11-20", "08:00"),
        ("2026-11-20", "14:00"),
    ]
    assert len(nov) == 3
    assert [m["entidad"] for m in svc.listar(db, "2026-11-01", "2026-11-30", tipo="SOAT")] == [
        "SANITAS"
    ]
    assert [m["fecha"] for m in svc.listar(db, "2026-11-01", "2026-11-30", tipo="SIN")] == [
        "2026-11-21"
    ]
    with pytest.raises(svc.AgendaInvalida, match="anterior"):
        svc.listar(db, "2026-11-30", "2026-11-01")


def test_las_notas_del_mes(db):
    assert svc.nota_del_mes(db, 2026, 11)["texto"] == ""
    svc.guardar_nota(db, 2026, 11, "Traer actas", "G")
    assert svc.nota_del_mes(db, 2026, 11)["texto"] == "Traer actas"
    with pytest.raises(svc.AgendaInvalida):
        svc.nota_del_mes(db, 2026, 13)


# ── Bajarlo en Excel ─────────────────────────────────────────────────────


def test_el_excel_tiene_la_forma_del_cronograma_y_no_lleva_el_enlace(db):
    _mesa(db, hora_inicio="09:30", enlace="https://meet.example.org/clave-secreta")
    svc.guardar_nota(db, 2026, 11, "Nota de noviembre", "G")
    libro = load_workbook(io.BytesIO(svc.exportar_excel(db, 2026)))
    assert libro.sheetnames[:12] == list(svc.MESES) and libro.sheetnames[12] == "LISTADO"
    noviembre = libro["NOVIEMBRE"]
    celdas = [str(c.value) for fila in noviembre.iter_rows() for c in fila if c.value]
    assert any("NUEVA EPS - Glosas - Gestor Uno (09:30)" in t for t in celdas)
    assert any("Nota de noviembre" in t for t in celdas)
    todo = " ".join(
        str(c.value) for h in libro.worksheets for f in h.iter_rows() for c in f if c.value
    )
    assert "clave-secreta" not in todo and "meet.example.org" not in todo
    listado = list(libro["LISTADO"].iter_rows(values_only=True))
    assert listado[1][3] == "NUEVA EPS"


def test_el_excel_que_se_baja_se_vuelve_a_leer_igual(db):
    """Lo que se baja se puede volver a cargar sin perder mesas."""
    _mesa(db, fecha="2026-11-04", entidad="SANITAS", tipo="SOAT", responsable="Gestora Dos")
    _mesa(db, fecha="2026-11-04", entidad="COOSALUD", tipo="CARTERA", responsable="Gestor Tres")
    leido = svc.leer_cronograma(svc.exportar_excel(db, 2026))
    del_4 = sorted((m.entidad, m.tipo) for m in leido.mesas if m.fecha == "2026-11-04")
    assert del_4 == [("COOSALUD", "CARTERA"), ("SANITAS", "SOAT")]


# ── El Excel que bajó el calendario, cargado otra vez (prueba del 10-11-2026) ──
#
# En la copia de prueba se bajó el calendario con «Bajar en Excel» y se cargó
# ese mismo archivo: la vista previa dijo «Nuevas 1 · Ya estaban 0», la mesa
# anotada a mano quedó dos veces, la copia salió con el responsable «Gestor
# ficticio ()» y avisó en rojo de la hoja LISTADO. Yesid: «dale, arregle los
# cuatro».


def test_la_hora_entre_parentesis_no_deja_parentesis_en_el_responsable():
    entidad, tipo, responsable, hora, motivos = svc.partir_renglon(
        "NUEVA EPS - Glosas - Gestor Uno (09:30)"
    )
    assert (entidad, tipo, responsable, hora) == ("NUEVA EPS", "GLOSAS", "Gestor Uno", "09:30")
    assert motivos == []


def test_volver_a_cargar_el_excel_que_bajo_el_calendario_no_repite_mesas(db):
    _mesa(db, fecha="2026-11-12", entidad="ENTIDAD FICTICIA C", tipo=None, hora_inicio="09:00")
    _mesa(db, fecha="2026-11-04", entidad="SANITAS", tipo="SOAT", responsable="Gestora Dos")
    contenido = svc.exportar_excel(db, 2026)
    previa = svc.vista_previa(db, contenido)
    assert previa["total"] == 2
    assert previa["nuevas"] == 0 and previa["ya_en_calendario"] == 2
    assert previa["para_revisar"] == 0, "lo que ya está no se vuelve a cargar marcado"
    assert all(m["ya_en_calendario"] for m in previa["mesas"])
    assert previa["avisos"] == [], "la hoja LISTADO es del motor: no se avisa de ella"
    hecho = svc.confirmar_importacion(db, contenido, "Gestor de prueba")
    assert hecho["cargadas"] == 0 and hecho["ya_estaban"] == 2
    assert db.query(AgendaConciliacionRecord).count() == 2


def test_la_misma_entidad_con_otro_tipo_ese_dia_es_otra_mesa(db):
    _mesa(db, fecha="2026-11-10", entidad="NUEVA EPS", tipo="GLOSAS")
    libro = cronograma(
        2026, 11, {10: ["NUEVA EPS - GLOSAS - GESTOR UNO", "NUEVA EPS - CARTERA - GESTOR UNO"]}
    )
    previa = svc.vista_previa(db, bytes_de(libro))
    assert previa["nuevas"] == 1 and previa["ya_en_calendario"] == 1
    nueva = [m for m in previa["mesas"] if not m["ya_en_calendario"]]
    assert [m["tipo"] for m in nueva] == ["CARTERA"]


def test_un_renglon_sin_tipo_es_la_mesa_anotada_ese_dia(db):
    _mesa(db, fecha="2026-11-10", entidad="NUEVA EPS", tipo="GLOSAS")
    libro = cronograma(2026, 11, {10: ["NUEVA EPS - GESTOR UNO"]})
    assert svc.vista_previa(db, bytes_de(libro))["ya_en_calendario"] == 1


def test_cada_mesa_anotada_cuenta_una_sola_vez(db):
    """Dos renglones iguales el mismo día y una sola mesa anotada: uno es nuevo."""
    _mesa(db, fecha="2026-11-10", entidad="NUEVA EPS", tipo="GLOSAS")
    libro = cronograma(
        2026, 11, {10: ["NUEVA EPS - GLOSAS - GESTOR UNO", "NUEVA EPS - GLOSAS - GESTOR UNO"]}
    )
    hecho = svc.confirmar_importacion(db, bytes_de(libro), "G")
    assert hecho["cargadas"] == 1 and hecho["ya_estaban"] == 1
    assert db.query(AgendaConciliacionRecord).filter_by(fecha="2026-11-10").count() == 2


def test_una_mesa_quitada_tampoco_vuelve_con_el_excel(db):
    m = _mesa(db, fecha="2026-11-10", entidad="NUEVA EPS", tipo="GLOSAS")
    svc.quitar(db, m["id"], "G")
    libro = cronograma(2026, 11, {10: ["NUEVA EPS - GLOSAS - GESTOR UNO"]})
    assert svc.confirmar_importacion(db, bytes_de(libro), "G")["cargadas"] == 0


def test_otro_dia_es_otra_mesa(db):
    _mesa(db, fecha="2026-11-10", entidad="NUEVA EPS", tipo="GLOSAS")
    libro = cronograma(2026, 11, {11: ["NUEVA EPS - GLOSAS - GESTOR UNO"]})
    assert svc.confirmar_importacion(db, bytes_de(libro), "G")["cargadas"] == 1


# ── 17-11-2026 (recorrido paso a paso, paso 10): la misma entidad escrita distinto ──
#
# Con «MUTUAL SER EPS» escogida arriba (el nombre que traen las glosas), Inicio
# no encontraba la mesa agendada como «MUTUAL SER» (el nombre del catálogo).


@pytest.mark.parametrize(
    "de_la_mesa, buscada",
    [
        ("MUTUAL SER", "MUTUAL SER EPS"),
        ("MUTUAL SER", "mutual ser eps-s"),
        ("COOSALUD", "C240031 - COOSALUD ENTIDAD PROMOTORA DE SALUD"),
        ("NUEVA EPS", "NUEVA EPS S.A."),
        ("PREVISORA", "LA PREVISORA S.A. COMPAÑIA DE SEGUROS"),
    ],
)
def test_la_mesa_es_de_esa_entidad_aunque_este_escrita_mas_corto(de_la_mesa, buscada):
    assert svc.es_la_entidad_de_la_mesa(de_la_mesa, buscada)


@pytest.mark.parametrize(
    "de_la_mesa, buscada",
    [
        ("MUTUAL SER", "NUEVA EPS"),
        ("MUTUAL SER", "MUTUAL"),  # la mesa dice más que lo buscado: eso lo mira el «contiene»
        ("SALUD TOTAL", "SALUD MIA EPS"),
        ("", "COOSALUD"),
        ("S.A.", "COOSALUD S.A."),  # sin una palabra que la distinga no es de nadie
    ],
)
def test_la_mesa_de_otra_entidad_no_entra(de_la_mesa, buscada):
    assert not svc.es_la_entidad_de_la_mesa(de_la_mesa, buscada)


def test_listar_encuentra_la_mesa_con_el_nombre_largo(db):
    _mesa(db, fecha="2026-11-20", entidad="MUTUAL SER", tipo="GLOSAS")
    _mesa(db, fecha="2026-11-20", entidad="NUEVA EPS", tipo="GLOSAS")

    def entidades(buscada):
        mesas = svc.listar(db, "2026-11-16", "2026-11-22", entidad=buscada)
        return [m["entidad"] for m in mesas]

    assert entidades("MUTUAL SER EPS") == ["MUTUAL SER"]
    assert entidades("MUTUAL SER") == ["MUTUAL SER"]
    assert entidades("mut") == ["MUTUAL SER"]  # lo escrito en el buscador, como siempre
    assert entidades("COOSALUD EPS") == []
    assert sorted(entidades("")) == ["MUTUAL SER", "NUEVA EPS"]


def test_el_filtro_por_entidad_no_trae_las_mesas_quitadas_ni_las_de_otra_fecha(db):
    quitada = _mesa(db, fecha="2026-11-20", entidad="MUTUAL SER", tipo="GLOSAS")
    svc.quitar(db, quitada["id"], "G")
    _mesa(db, fecha="2026-12-02", entidad="MUTUAL SER", tipo="GLOSAS")
    assert svc.listar(db, "2026-11-16", "2026-11-22", entidad="MUTUAL SER EPS") == []
