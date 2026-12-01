"""La línea base de las glosas (F0 del plan único, 01-12-2026).

Yesid: «tools/linea_base_glosas.py que lee la base del .env en solo lectura y deja
CSV, JSON y .sha256 en data/linea_base/ [...] Se congela una vez y no se vuelve a
correr.» Las cinco consultas son las del plan, Parte V, literales menos el rango; la D
cuenta la devolución con '1', 'S' o 'Y', y la E usa los estados del motor de hoy. Los
tres cuadres: contra el informe de Gestión (si no coincide, no se sigue); por glosa, sus
ítems contra su valor (se informa); y los plazos cierran.

Lo que cuida cada prueba:
1. las siete cifras, contadas a mano sobre una base de juguete con todos los casos;
2. los tres cuadres y las dos comprobaciones; el cuadre 1 frena el congelado si las
   copias ocultas o la hora de la carga lo descuadran, y el 2 solo informa;
3. las consultas del plan van literales (solo cambia el rango) y las anuladas se
   restan sin tocarlas;
4. la base se abre en solo lectura;
5. ningún nombre, cédula, factura ni correo sale en los archivos;
6. el ensayo, congelar una sola vez, la medición intermedia y los casos borde.

Las facturas, los nombres y los valores son de juguete.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import linea_base_glosas as lbg  # noqa: E402

from app.core.tz import TZ_BOGOTA  # noqa: E402
from app.database import Base  # noqa: E402
from app.models.db import ConceptoGlosaRecord, GlosaRecord, QualityGateRunRecord  # noqa: E402

DESDE = "2026-01-01"
HASTA = "2026-11-30"
CORTE = datetime(2026, 11, 30, 18, 0, tzinfo=TZ_BOGOTA)
PERSONALES = (
    "PACIENTE DE PRUEBA",
    "HUS0000990001",
    "HUS0000990009",
    "gestor@hus.test",
    "GESTOR DE PRUEBA",
    "1098765432",
)


def _utc(*partes) -> datetime:
    return datetime(*partes, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _sin_la_congelada_del_repositorio(tmp_path, monkeypatch):
    """Cuando la línea base de verdad quede congelada en data/linea_base/, estas
    pruebas no la pueden ver: congelarían «otra vez» y saldrían con 4."""
    monkeypatch.setattr(lbg, "CARPETA_DEL_REPOSITORIO", tmp_path / "repo_sin_linea_base")


def _glosa(**campos) -> GlosaRecord:
    datos = dict(
        eps="EPS FAMISANAR",
        paciente="PACIENTE DE PRUEBA UNO",
        auditor_email="gestor@hus.test",
        gestor_nombre="GESTOR DE PRUEBA",
        valor_aceptado=0.0,
        valor_recuperado=0.0,
    )
    datos.update(campos)
    return GlosaRecord(**datos)


def _sembrar(ruta: Path, *, con_ocultas_y_madrugada: bool = False) -> dict[str, int]:
    """La base de juguete. Devuelve los números de las glosas que las pruebas nombran."""
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    g = {
        "en_plazo_cuadra": _glosa(  # en plazo; dos ítems que suman su valor
            factura="HUS0000990001",
            codigo_glosa="TA0801",
            valor_objetado=100000.50,
            estado="RESPONDIDA",
            dictamen_generado_en=_utc(2026, 3, 9, 15),
            fecha_vencimiento=datetime(2026, 3, 23),
            fecha_recepcion=datetime(2026, 3, 2),
            creado_en=_utc(2026, 3, 2, 15),
        ),
        "tarde_no_cuadra": _glosa(  # tarde; sus ítems suman 30.000 y la glosa vale 50.000
            factura="HUS0000990001",
            codigo_glosa="SO0101",
            valor_objetado=50000.0,
            valor_aceptado=10000.25,
            estado="RESPONDIDA",
            dictamen_generado_en=_utc(2026, 4, 30, 15),
            fecha_vencimiento=datetime(2026, 3, 23),
            fecha_recepcion=datetime(2026, 3, 2),
            creado_en=_utc(2026, 3, 2, 15),
        ),
        "ratificada": _glosa(  # en plazo; la entidad la ratificó
            eps="NUEVA EPS",
            factura="HUS0000990003",
            codigo_glosa="CL0101",
            valor_objetado=200000.0,
            estado="RATIFICADA",
            decision_eps="RATIFICADA",
            dictamen_generado_en=_utc(2026, 5, 20, 15),
            fecha_vencimiento=datetime(2026, 6, 5),
            fecha_recepcion=datetime(2026, 5, 15),
            creado_en=_utc(2026, 5, 15, 15),
        ),
        "vencida": _glosa(  # sin dictamen y con el plazo ya pasado
            eps="NUEVA EPS",
            factura="HUS0000990004",
            codigo_glosa="FA0101",
            valor_objetado=30000.0,
            estado="PENDIENTE",
            fecha_vencimiento=datetime(2026, 7, 22),
            fecha_recepcion=datetime(2026, 7, 1),
            creado_en=_utc(2026, 7, 1, 15),
        ),
        "levantada": _glosa(  # en plazo; un ítem que suma su valor
            eps="SALUD TOTAL EPS",
            factura="HUS0000990005",
            codigo_glosa="TA0201",
            valor_objetado=12345.67,
            valor_recuperado=12345.67,
            estado="LEVANTADA",
            decision_eps="LEVANTADA",
            dictamen_generado_en=_utc(2026, 8, 24, 15),
            fecha_vencimiento=datetime(2026, 9, 10),
            fecha_recepcion=datetime(2026, 8, 20),
            creado_en=_utc(2026, 8, 20, 15),
        ),
        "archivada_sin_fecha": _glosa(  # sin fecha_vencimiento
            factura="HUS0000990006",
            codigo_glosa="AU0101",
            valor_objetado=5000.0,
            estado="ARCHIVADA",
            fecha_recepcion=datetime(2026, 9, 1),
            creado_en=_utc(2026, 9, 1, 15),
        ),
        "devolucion_pendiente": _glosa(  # 'S'; sin dictamen y todavía en plazo
            factura="HUS0000990007",
            codigo_glosa="DE16",
            valor_objetado=7000.0,
            estado="PENDIENTE",
            es_devolucion="S",
            fecha_vencimiento=datetime(2099, 1, 1),
            fecha_recepcion=datetime(2026, 10, 1),
            creado_en=_utc(2026, 10, 1, 15),
        ),
        "devolucion_en_plazo": _glosa(  # '1'; el pagador en minúsculas y con espacios
            eps=" eps famisanar ",
            factura="HUS0000990008",
            codigo_glosa="ta0801 ",
            valor_objetado=9000.0,
            estado="RESPONDIDA",
            es_devolucion="1",
            dictamen_generado_en=_utc(2026, 11, 26, 15),
            fecha_vencimiento=datetime(2026, 12, 16),
            fecha_recepcion=datetime(2026, 11, 25),
            creado_en=_utc(2026, 11, 25, 15),
        ),
        "pagador_con_cedula": _glosa(  # respondida sin fecha_vencimiento; 'N' no es devolución
            eps="PARTICULAR 1098765432",
            factura="HUS0000990009",
            codigo_glosa="TA5801",
            valor_objetado=2000.01,
            estado="RESPONDIDA",
            es_devolucion="N",
            dictamen_generado_en=_utc(2026, 10, 6, 15),
            fecha_recepcion=datetime(2026, 10, 5),
            creado_en=_utc(2026, 10, 5, 15),
        ),
        "sin_entidad_ni_codigo": _glosa(  # eps y código vacíos
            eps="",
            factura="N/A",
            codigo_glosa="",
            valor_objetado=1000.0,
            estado="PENDIENTE",
            fecha_recepcion=datetime(2026, 10, 10),
            creado_en=_utc(2026, 10, 10, 15),
        ),
        # Las que no cuentan.
        "anulada": _glosa(  # fuera de todo
            factura="HUS0000990010",
            codigo_glosa="TA0801",
            valor_objetado=77777.0,
            estado="ANULADA",
            es_devolucion="S",
            fecha_vencimiento=datetime(2026, 4, 20),
            fecha_recepcion=datetime(2026, 4, 1),
            creado_en=_utc(2026, 4, 1, 15),
        ),
        "antes": _glosa(
            factura="HUS0000990011",
            codigo_glosa="TA0801",
            valor_objetado=4000.0,
            estado="RESPONDIDA",
            fecha_recepcion=datetime(2025, 12, 31),
            creado_en=_utc(2026, 1, 2, 15),
        ),
        "despues": _glosa(
            factura="HUS0000990012",
            codigo_glosa="TA0801",
            valor_objetado=6000.0,
            estado="PENDIENTE",
            fecha_recepcion=datetime(2026, 12, 1),
            creado_en=_utc(2026, 12, 1, 15),
        ),
        "vieja": _glosa(  # fuera de los 365 días de CONTAR
            factura="HUS0000990013",
            codigo_glosa="TA0801",
            valor_objetado=8000.0,
            estado="RESPONDIDA",
            fecha_recepcion=datetime(2025, 6, 1),
            creado_en=_utc(2025, 6, 1, 15),
        ),
    }
    if con_ocultas_y_madrugada:
        g["oculta"] = _glosa(  # copia oculta de PN-82
            factura="N/A",
            codigo_glosa="TA0801",
            valor_objetado=999999.0,
            estado="DUPLICADA_OCULTA",
            fecha_recepcion=datetime(2026, 3, 2),
            creado_en=_utc(2026, 3, 3, 15),
        )
        g["madrugada"] = _glosa(  # sin llegada; cargada el 31-12-2025 a las 11:59 p. m.
            factura="HUS0000990014",
            codigo_glosa="TA0801",
            valor_objetado=3000.0,
            estado="PENDIENTE",
            creado_en=_utc(2026, 1, 1, 4, 59),
        )
    s.add_all(g.values())
    s.flush()
    s.add_all(
        [
            ConceptoGlosaRecord(glosa_id=g["en_plazo_cuadra"].id, valor_objetado=60000.25),
            ConceptoGlosaRecord(glosa_id=g["en_plazo_cuadra"].id, valor_objetado=40000.25),
            ConceptoGlosaRecord(glosa_id=g["tarde_no_cuadra"].id, valor_objetado=10000.0),
            ConceptoGlosaRecord(glosa_id=g["tarde_no_cuadra"].id, valor_objetado=20000.0),
            ConceptoGlosaRecord(glosa_id=g["levantada"].id, valor_objetado=12345.67),
            ConceptoGlosaRecord(glosa_id=g["antes"].id, valor_objetado=4000.0),
        ]
    )
    s.commit()
    numeros = {k: v.id for k, v in g.items()}
    s.close()
    motor.dispose()
    return numeros


@pytest.fixture
def base(tmp_path) -> tuple[Path, dict[str, int]]:
    ruta = tmp_path / "motorglosas.db"
    return ruta, _sembrar(ruta)


@pytest.fixture
def base_con_ocultas(tmp_path) -> tuple[Path, dict[str, int]]:
    ruta = tmp_path / "motorglosas.db"
    return ruta, _sembrar(ruta, con_ocultas_y_madrugada=True)


def _url(ruta: Path) -> str:
    return f"sqlite:///{ruta.as_posix()}"


def _contar(ruta: Path, desde: str = DESDE, hasta: str = HASTA) -> lbg.LineaBase:
    from sqlalchemy.orm import Session

    motor = lbg.abrir_en_lectura(_url(ruta))
    try:
        with Session(motor) as db:
            return lbg.contar(
                db,
                date.fromisoformat(desde),
                date.fromisoformat(hasta),
                base="de juguete",
                base_corta="motorglosas.db (SQLite)",
                corte=CORTE,
            )
    finally:
        motor.dispose()


def _main(ruta: Path, *args: str) -> int:
    return lbg.main(["--desde", DESDE, "--hasta", HASTA, *args], url=_url(ruta), corte=CORTE)


def _sha(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _cifras(lb: lbg.LineaBase) -> dict[int, lbg.Indicador]:
    return {i.numero: i for i in lb.indicadores}


# ═══════════ 1. Las siete cifras ═══════════════════════════════════════════


def test_el_total_de_registros_sin_las_anuladas(base):
    lb = _contar(base[0])
    assert lb.glosas == 10
    assert lb.facturas == 8, "la N/A no es factura, y dos glosas comparten factura"
    assert lb.glosado == Decimal("416346.18")
    assert lb.aparte["anuladas"] == {"glosas": 1, "valor": Decimal("77777.00")}


def test_1_y_2_respondidas_en_plazo_y_vencidas_sin_dictamen(base):
    c = _cifras(_contar(base[0]))
    assert c[1].cifra == 66.7, "4 en plazo de 4 + 1 tarde + 1 vencida; la anulada no entra"
    assert "4 de 6 (en plazo: 4; tarde: 1; vencidas sin dictamen: 1)" in c[1].detalle
    assert c[1].fuente == "Consulta C"
    assert c[2].cifra == 1 and c[2].meta == "Cero al cierre de cada mes."


def test_3_items_con_evidencia_es_el_cero_de_la_consulta_e(base):
    c = _cifras(_contar(base[0]))
    assert c[3].cifra == 0.0
    assert "0 de 5 ítems verificados; consulta E: 0 corridas del gate" in c[3].detalle


def test_3_sin_cifra_si_el_gate_ya_tiene_corridas(base):
    ruta, _ = base
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    s = sessionmaker(bind=motor)()
    s.add_all(
        [
            QualityGateRunRecord(estado="APROBADO", score_final=90),
            QualityGateRunRecord(estado="RECHAZADO_POST", score_final=40),
        ]
    )
    s.commit()
    s.close()
    motor.dispose()
    lb = _contar(ruta)
    assert lb.consultas["E"][0] == {
        "hay_tabla": True,
        "corridas": 2,
        "score_promedio": 65.0,
        "rechazados": 1,
    }, "la E cuenta RECHAZADO_POST, como el motor de hoy"
    assert _cifras(lb)[3].cifra is None
    assert any("2 corridas del gate" in a for a in lb.avisos)


def test_4_5_y_6_ratificacion_recuperado_y_devoluciones(base):
    lb = _contar(base[0])
    c = _cifras(lb)
    assert c[4].cifra == 16.7, "1 de 6 respondidas con decision_eps RATIFICADA"
    assert c[5].cifra == 3.0 and c[5].valor_pesos == Decimal("12345.67")
    assert c[6].cifra == 20.0, "'S' y '1' son devolución; 'N' no; la anulada con 'S' no entra"
    assert "por valor, 3.8 %" in c[6].detalle
    assert lb.aparte["devoluciones_por_causal_de"] == 1, "la DE16; para comparar (P-227)"


def test_7_va_rotulada_como_pendiente_del_informe_y_no_en_cero(base, tmp_path, capsys):
    ruta, _ = base
    c = _cifras(_contar(ruta))
    assert c[7].cifra is None and c[7].sin_cifra_todavia
    salida = tmp_path / "congelada"
    assert _main(ruta, "--congelar", "--salida", str(salida)) == lbg.SALE_BIEN
    out = capsys.readouterr().out
    assert (
        "7. Causas raíz identificadas: SIN CIFRA TODAVÍA "
        "(pendiente del informe de causa raíz (F4))" in out
    )
    datos = json.loads(next(salida.glob("*.json")).read_text(encoding="utf-8"))
    siete = datos["indicadores"][6]
    assert siete["cifra"] is None and siete["sin_cifra_todavia"] is True
    filas = list(
        csv.reader(io.StringIO(next(salida.glob("*.csv")).read_text("utf-8-sig")), delimiter=";")
    )
    renglon = next(f for f in filas if f[0] == "indicador" and f[1].startswith("7 · "))
    assert renglon[6] == "", "la cifra va vacía, no en cero"


def test_el_pagador_y_la_causal_van_en_mayusculas_y_sin_espacios(base):
    lb = _contar(base[0])
    pagadores = {g.clave: g.glosas for g in lb.repartos["por_pagador"]}
    assert pagadores["EPS FAMISANAR"] == 5, "« eps famisanar » se junta con «EPS FAMISANAR»"
    assert pagadores["SIN ENTIDAD"] == 1
    assert lbg.SUSTITUTO_DEL_PAGADOR in pagadores
    causales = {g.clave: g.glosas for g in lb.repartos["por_causal"]}
    assert causales["TA0801"] == 2, "«ta0801 » es TA0801"
    assert causales["SIN CODIGO"] == 1


# ═══════════ 2. Los cuadres y las comprobaciones ═══════════════════════════


def test_el_cuadre_1_coincide_con_el_informe_de_gestion(base):
    c1 = _contar(base[0]).cuadres[0]
    assert c1.cuadra and c1.nombre == "Contra el informe de Gestión"
    r = dict(c1.renglones)
    assert r["la línea base (consulta A, sin anuladas)"] == "10 · 416346.18"
    assert r["el informe de Gestión, mismo rango y corte"] == "10 · 416346.18"


def test_el_cuadre_1_no_coincide_con_copias_ocultas_y_no_se_sigue(base_con_ocultas, tmp_path):
    ruta, _ = base_con_ocultas
    lb = _contar(ruta)
    c1 = lb.cuadres[0]
    assert not c1.cuadra and c1.frena
    r = dict(c1.renglones)
    assert r["la línea base (consulta A, sin anuladas)"] == "12 · 1419345.18"
    assert r["el informe de Gestión, mismo rango y corte"] == "10 · 416346.18"
    assert r["diferencia"] == "2 · 1002999.00"
    assert r["en la línea base y no en Gestión: copias ocultas"] == "1"
    assert r["en la línea base y no en Gestión: por la hora de la carga"] == "1"
    assert "no se sigue" in c1.nota
    salida = tmp_path / "congelada"
    assert _main(ruta, "--congelar", "--salida", str(salida)) == lbg.SALE_NO_CUADRA
    assert not salida.exists() or not any(salida.iterdir())


def test_el_cuadre_2_informa_por_glosa_y_no_frena(base, tmp_path, capsys):
    ruta, numeros = base
    c2 = _contar(ruta).cuadres[1]
    assert not c2.cuadra and not c2.frena
    r = dict(c2.renglones)
    assert r["glosas cuyos ítems suman su valor"] == "2"
    assert r["glosas cuyos ítems no suman su valor"] == "1"
    assert r["glosas sin ningún ítem"] == "7"
    assert c2.glosas == [(numeros["tarde_no_cuadra"], "-20000.00")]
    salida = tmp_path / "congelada"
    assert _main(ruta, "--congelar", "--salida", str(salida)) == lbg.SALE_BIEN
    assert f"#{numeros['tarde_no_cuadra']} (-20000.00)" in capsys.readouterr().out


def test_el_cuadre_3_los_plazos_cierran_con_las_sin_fecha(base):
    ruta, numeros = base
    c3 = _contar(ruta).cuadres[2]
    assert c3.cuadra
    r = dict(c3.renglones)
    assert r["en plazo + tarde + vencidas sin dictamen"] == "6"
    assert r["sin fecha_vencimiento"] == "3"
    assert r["total (consulta C, sin anuladas)"] == "10"
    assert r[lbg.PENDIENTE] == "1", "la que no tiene dictamen y vence en 2099"
    assert r["suma"] == "10"
    assert [n for n, _ in c3.glosas] == sorted(
        numeros[k] for k in ("archivada_sin_fecha", "pagador_con_cedula", "sin_entidad_ni_codigo")
    )
    assert "faltan 1 para el total" in c3.nota


def test_la_comprobacion_contra_select_count(base):
    k1 = _contar(base[0]).comprobaciones[0]
    assert k1.cuadra and "14 renglones" in k1.nombre
    r = dict(k1.renglones)
    assert r["anuladas (fuera de todo)"] == "1"
    assert r["llegaron antes del 01/01/2026"] == "2"
    assert r["llegaron después del 30/11/2026"] == "1"
    assert r["en la línea base"] == "10"
    assert r["suma"] == "14"


def test_la_comprobacion_cuenta_lo_mismo_que_contar_glosas_por_familia(base):
    ruta, _ = base
    hace_365 = datetime.now(timezone.utc) - timedelta(days=365)
    con = sqlite3.connect(ruta)
    try:
        esperado = con.execute(
            "SELECT COUNT(*) FROM historial WHERE creado_en >= ?",
            (hace_365.strftime("%Y-%m-%d %H:%M:%S.%f"),),
        ).fetchone()[0]
    finally:
        con.close()
    k2 = _contar(ruta).comprobaciones[1]
    assert f": {esperado} conceptos" in k2.nombre
    assert dict(k2.renglones)["suma"] == str(esperado)


def test_los_repartos_suman_exacto_el_total(base):
    lb = _contar(base[0])
    for nombre, grupos in lb.repartos.items():
        assert sum(g.glosas for g in grupos) == lb.glosas, nombre
        assert sum((g.valor for g in grupos), Decimal(0)) == lb.glosado, nombre
    assert sum(Decimal(r["valor_objetado"]) for r in lb.consultas["A"]) == lb.glosado


def test_si_una_comprobacion_no_da_no_se_congela(base, tmp_path, monkeypatch):
    ruta, _ = base
    original = lbg._montones

    def sin_las_anuladas(filas, desde, hasta):
        montones = original(filas, desde, hasta)
        montones.pop("anuladas (fuera de todo)", None)
        return montones

    monkeypatch.setattr(lbg, "_montones", sin_las_anuladas)
    salida = tmp_path / "congelada"
    assert _main(ruta, "--congelar", "--salida", str(salida)) == lbg.SALE_NO_CUADRA
    assert not salida.exists() or not any(salida.iterdir())


# ═══════════ 3. Las consultas del plan ═════════════════════════════════════


def test_las_consultas_van_literales_salvo_el_rango_la_d_y_la_e():
    for sql in (lbg.CONSULTA_A, lbg.CONSULTA_B, lbg.CONSULTA_C, lbg.CONSULTA_D):
        assert "date('now','-12 months')" not in sql
        assert "date(COALESCE(fecha_recepcion, creado_en)) >= date(:desde)" in sql
        assert "date(COALESCE(fecha_recepcion, creado_en)) <= date(:hasta)" in sql
    assert "COALESCE(NULLIF(UPPER(TRIM(codigo_glosa)),''),'SIN CODIGO') AS causal" in (
        lbg.CONSULTA_A
    )
    assert "AND date(dictamen_generado_en) <= date(fecha_vencimiento))" in lbg.CONSULTA_C
    assert "AND date('now') > date(fecha_vencimiento))" in lbg.CONSULTA_C
    assert "IN ('1','S','Y') THEN 'SI' ELSE 'NO' END AS es_devolucion" in lbg.CONSULTA_D
    assert "COALESCE(es_devolucion,0)" not in lbg.CONSULTA_D
    assert "UPPER(estado) LIKE 'RECHAZADO%'" in lbg.CONSULTA_E
    assert "FROM quality_gate_runs" in lbg.CONSULTA_E


def test_el_motor_de_hoy_respalda_las_diferencias_con_el_plan():
    """Arreglo (b): los nombres de hoy y las dos líneas que respaldan la D y la E."""
    stats = (RAIZ / "app" / "api" / "routers" / "glosas_stats.py").read_text(encoding="utf-8")
    assert '(g.es_devolucion or "").strip() in ("1", "S", "Y")' in stats
    gate = (RAIZ / "app" / "services" / "quality_gate" / "orchestrator.py").read_text(
        encoding="utf-8"
    )
    assert '"APROBADO" | "RECHAZADO_PRE" | "RECHAZADO_POST"' in gate
    for columna in ("es_devolucion", "fecha_vencimiento", "dictamen_generado_en", "decision_eps"):
        assert hasattr(GlosaRecord, columna), columna
    assert ConceptoGlosaRecord.__tablename__ == "conceptos_glosa"
    assert QualityGateRunRecord.__tablename__ == "quality_gate_runs"


def test_sin_la_tabla_del_gate_la_e_da_cero_y_avisa(base):
    ruta, _ = base
    con = sqlite3.connect(ruta)
    try:
        con.execute("DROP TABLE quality_gate_runs")
        con.commit()
    finally:
        con.close()
    lb = _contar(ruta)
    assert lb.consultas["E"][0]["hay_tabla"] is False
    assert any("quality_gate_runs" in a for a in lb.avisos)


# ═══════════ 4. Solo lectura ═══════════════════════════════════════════════


def test_la_base_no_cambia_ni_un_byte(base, tmp_path):
    ruta, _ = base
    antes = _sha(ruta)
    archivos_antes = sorted(p.name for p in ruta.parent.iterdir())
    assert _main(ruta, "--congelar", "--salida", str(tmp_path / "s")) == lbg.SALE_BIEN
    assert _sha(ruta) == antes
    assert sorted(p.name for p in ruta.parent.iterdir() if p.name != "s") == archivos_antes


def test_la_conexion_no_deja_escribir(base):
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError

    motor = lbg.abrir_en_lectura(_url(base[0]))
    try:
        with motor.connect() as con:
            with pytest.raises(OperationalError, match="readonly"):
                con.execute(text("UPDATE historial SET valor_objetado = 0"))
    finally:
        motor.dispose()


def test_sin_base_no_la_crea(tmp_path, capsys):
    ruta = tmp_path / "no_existe.db"
    assert _main(ruta) == lbg.SALE_SIN_BASE
    assert not ruta.exists()
    assert "No está la base del motor" in capsys.readouterr().out


def test_otra_base_que_no_sea_sqlite_se_dice_en_claro(capsys):
    url = "postgresql://yo:secreto@servidor/glosas"
    assert lbg.main(["--hasta", HASTA], url=url, corte=CORTE) == lbg.SALE_SIN_BASE
    out = capsys.readouterr().out
    assert "escritas para SQLite" in out and "secreto" not in out


def test_la_ruta_completa_no_va_a_los_archivos(base):
    ruta, _ = base
    assert lbg.describir_base(_url(ruta), completa=False) == "motorglosas.db (SQLite)"
    assert str(ruta.parent) in lbg.describir_base(_url(ruta))


# ═══════════ 5. Sin datos personales ═══════════════════════════════════════


def test_ningun_dato_personal_sale_en_los_archivos(base, tmp_path):
    ruta, _ = base
    salida = tmp_path / "congelada"
    assert _main(ruta, "--congelar", "--salida", str(salida)) == lbg.SALE_BIEN
    for archivo in salida.iterdir():
        texto = archivo.read_text(encoding="utf-8-sig")
        for dato in PERSONALES:
            assert dato not in texto, (archivo.name, dato)


def test_la_revision_final_atrapa_lo_que_tenga_forma_de_dato_personal():
    malo = "seccion;clave\r\npor_pagador;JUAN 1098765432\r\nconsulta A;NUEVA EPS · TA0801\r\n"
    assert lbg.revisar_que_no_haya_datos_personales(malo.encode()) == ["JUAN 1098765432"]
    assert lbg.revisar_que_no_haya_datos_personales(b'{"pagador": "HUS0000990001"}')


# ═══════════ 6. Ensayo, congelar y medición intermedia ═════════════════════


def test_el_ensayo_no_guarda_nada(base, tmp_path, capsys):
    ruta, _ = base
    salida = tmp_path / "no_se_usa"
    assert _main(ruta, "--salida", str(salida)) == lbg.SALE_BIEN
    assert not salida.exists()
    out = capsys.readouterr().out
    assert "ENSAYO (no se guarda nada)" in out and "SOLO LECTURA" in out
    assert "LAS SIETE CIFRAS (plan único, Parte V)" in out
    assert "LOS TRES CUADRES" in out and "LAS DOS COMPROBACIONES (F0)" in out
    assert "Total de registros: 10 glosas · $416.346 · 8 facturas (sin las anuladas)" in out


def test_congelar_deja_los_tres_archivos_con_su_huella(base, tmp_path, capsys):
    ruta, numeros = base
    salida = tmp_path / "congelada"
    assert _main(ruta, "--congelar", "--salida", str(salida)) == lbg.SALE_BIEN
    n_csv, n_json, n_sha = lbg.nombres_de_archivo(date(2026, 1, 1), date(2026, 11, 30))
    assert sorted(p.name for p in salida.iterdir()) == sorted([n_csv, n_json, n_sha])
    out = capsys.readouterr().out
    assert f"{n_csv}: OK" in out and f"{n_json}: OK" in out

    datos = json.loads((salida / n_json).read_text(encoding="utf-8"))
    assert datos["tipo"] == "línea base"
    assert datos["fecha_de_corte"] == "2026-11-30T18:00:00-05:00"
    assert datos["rango"]["desde"] == DESDE and datos["rango"]["hasta"] == HASTA
    assert datos["total_de_registros"] == 10
    assert datos["total"] == {"glosas": 10, "facturas": 8, "glosado": "416346.18"}
    assert datos["hash"] == {"csv": n_csv, "sha256": _sha(salida / n_csv)}
    assert [i["numero"] for i in datos["indicadores"]] == [1, 2, 3, 4, 5, 6, 7]
    assert set(datos["consultas_sql"]) == {"A", "B", "C", "D", "E", "anuladas"}
    assert len(datos["diferencias_con_el_plan"]) == 5
    assert [len(c["renglones"]) >= 3 for c in datos["cuadres"]] == [True, True, True]
    assert datos["cuadres"][1]["glosas"] == [
        {"glosa": numeros["tarde_no_cuadra"], "detalle": "-20000.00"}
    ]
    assert lbg.comprobar_huellas(salida / n_sha) == [(n_csv, True), (n_json, True)]
    filas = list(csv.reader(io.StringIO((salida / n_csv).read_text("utf-8-sig")), delimiter=";"))
    assert filas[0] == lbg._COLUMNAS_CSV
    total = next(f for f in filas if f[0] == "total")
    assert total[2:4] == ["10", "416346.18"]


def test_la_huella_cambiada_se_nota(base, tmp_path):
    ruta, _ = base
    salida = tmp_path / "congelada"
    assert _main(ruta, "--congelar", "--salida", str(salida)) == lbg.SALE_BIEN
    n_csv, _, n_sha = lbg.nombres_de_archivo(date(2026, 1, 1), date(2026, 11, 30))
    with (salida / n_csv).open("a", encoding="utf-8") as f:
        f.write("cambio\r\n")
    assert dict(lbg.comprobar_huellas(salida / n_sha))[n_csv] is False


def test_se_congela_una_sola_vez(base, tmp_path, capsys):
    ruta, _ = base
    salida = tmp_path / "congelada"
    assert _main(ruta, "--congelar", "--salida", str(salida)) == lbg.SALE_BIEN
    huellas = {p.name: _sha(p) for p in salida.iterdir()}
    assert _main(ruta, "--congelar", "--salida", str(salida)) == lbg.SALE_YA_CONGELADA
    assert {p.name: _sha(p) for p in salida.iterdir()} == huellas
    out = capsys.readouterr().out
    assert "Ya hay una línea base congelada" in out and "--intermedia" in out


def test_la_congelada_del_repositorio_tambien_frena(base, tmp_path, monkeypatch):
    repo = tmp_path / "repo_linea_base"
    repo.mkdir()
    (repo / "linea_base_glosas_2026-01-01_a_2026-12-01.json").write_text("{}")
    monkeypatch.setattr(lbg, "CARPETA_DEL_REPOSITORIO", repo)
    salida = str(tmp_path / "otra")
    assert _main(base[0], "--congelar", "--salida", salida) == lbg.SALE_YA_CONGELADA


def test_la_medicion_intermedia_va_con_otro_nombre(base, tmp_path):
    ruta, _ = base
    salida = tmp_path / "congelada"
    assert _main(ruta, "--congelar", "--salida", str(salida)) == lbg.SALE_BIEN
    assert _main(ruta, "--intermedia", "--salida", str(salida)) == lbg.SALE_BIEN
    intermedias = sorted(p.name for p in salida.glob("medicion_intermedia_glosas_*"))
    assert intermedias == [
        f"medicion_intermedia_glosas_2026-01-01_a_2026-11-30_corte_20261130_1800.{ext}"
        for ext in ("csv", "json", "sha256")
    ]
    datos = json.loads((salida / intermedias[1]).read_text(encoding="utf-8"))
    assert datos["tipo"] == "medición intermedia"
    assert "no es la línea base" in datos["aclaracion"]
    assert lbg.ya_congelada(salida).name.startswith("linea_base_glosas_")


def test_congelar_e_intermedia_no_van_juntos(base):
    with pytest.raises(SystemExit):
        _main(base[0], "--congelar", "--intermedia")


# ═══════════ 7. Casos borde ════════════════════════════════════════════════


def test_rango_sin_glosas_no_guarda(base, tmp_path):
    salida = tmp_path / "congelada"
    codigo = lbg.main(
        ["--desde", "2024-01-01", "--hasta", "2024-01-31", "--congelar", "--salida", str(salida)],
        url=_url(base[0]),
        corte=CORTE,
    )
    assert codigo == lbg.SALE_SIN_GLOSAS
    assert not salida.exists() or not any(salida.iterdir())


def test_fechas_al_reves_o_del_futuro(base, capsys):
    url = _url(base[0])
    assert lbg.main(["--desde", HASTA, "--hasta", DESDE], url=url, corte=CORTE) == 2
    assert "va antes de --desde" in capsys.readouterr().out
    pasado_manana = (CORTE.date() + timedelta(days=2)).isoformat()
    assert lbg.main(["--hasta", pasado_manana], url=url, corte=CORTE) == lbg.SALE_SIN_BASE
    assert "pasa de hoy" in capsys.readouterr().out


def test_el_cmd_dice_con_que_permisos_y_tiene_finales_crlf():
    cmd = (RAIZ / "tools" / "LINEA_BASE_GLOSAS.cmd").read_bytes()
    assert b"\r\n" in cmd and b"\n" not in cmd.replace(b"\r\n", b"")
    texto = cmd.decode("ascii")
    assert "PERMISOS: sesion normal" in texto
    assert "tools\\linea_base_glosas.py %*" in texto
    assert "C:\\motor-glosas\\repo" in texto
    assert "--intermedia" in texto
