"""La línea base de las glosas (F0 del plan único, 01-12-2026).

Yesid: «tools/linea_base_glosas.py que lee la base del .env en solo lectura y deja
CSV, JSON y .sha256 en data/linea_base/ [...] Tres reglas: solo agregados sin
nombres ni cédulas ni facturas; abre la base en lectura; el JSON lleva fecha de
corte, rango, total y hash. Se comprueba contra SELECT COUNT(*) y contra
CONTAR_GLOSAS_POR_FAMILIA.cmd --dias 365; si no cuadran, se resuelve ANTES de
congelar. Se congela una vez y no se vuelve a correr.»

Y el mismo día, las siete cifras del plan (Parte V, sección 17): «En el ensayo de F0
deben verse los seis de la base con su número; el 7 va rotulado como pendiente del
informe, no en cero». Los tres cuadres: «total por pagador igual al informe de
Gestión; suma de ítems igual al total de glosas; y el estado de cada glosa cerrando
con su fecha».

Lo que cuida cada prueba:
1. las siete cifras, contadas a mano sobre una base de juguete con todos los casos:
   en plazo, tarde, vencida, pendiente, sin fechas, archivada, copia oculta,
   anulada, antes y después del rango, la medianoche de Bogotá, centavos,
   conceptos, decisión de la entidad y una devolución;
2. los tres cuadres y las dos comprobaciones dan, y cada reparto suma exacto el
   total (F4); si los conceptos no suman su glosa, no se congela;
3. la base se abre en solo lectura: no cambia ni un byte, no deja escribir y no se
   crea si no existe;
4. ningún nombre, cédula, factura ni correo sale en los archivos;
5. el ensayo no guarda nada; congelar deja los tres archivos con su huella, una
   sola vez; la medición intermedia va con otro nombre;
6. los casos borde: rango vacío, fechas al revés y del futuro.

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
from app.models.db import AICallRecord, ConceptoGlosaRecord, GlosaRecord  # noqa: E402

DESDE = "2026-01-01"
HASTA = "2026-11-30"
#: El corte va fijo: el estado del plazo de cada glosa depende del día.
CORTE = datetime(2026, 11, 30, 18, 0, tzinfo=TZ_BOGOTA)
PERSONALES = (
    "PACIENTE DE PRUEBA",
    "HUS0000990001",
    "HUS0000990013",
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


@pytest.fixture
def base(tmp_path) -> Path:
    """Una base de juguete en un archivo, con todos los casos de la línea base."""
    ruta = tmp_path / "motorglosas.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    en_plazo_con_conceptos = _glosa(  # 6 días hábiles; dos conceptos que suman su valor
        factura="HUS0000990001",
        codigo_glosa="TA0801",
        valor_objetado=100000.50,
        estado="RESPONDIDA",
        fecha_recepcion=datetime(2026, 3, 2),
        radicado_en=_utc(2026, 3, 10, 15),
        creado_en=_utc(2026, 3, 2, 15),
    )
    s.add(en_plazo_con_conceptos)
    s.add_all(
        [
            # Dentro del rango: diez glosas que cuentan.
            _glosa(  # tarde, con algo aceptado
                factura="HUS0000990001",
                codigo_glosa="SO0101",
                valor_objetado=50000.0,
                valor_aceptado=10000.25,
                estado="RESPONDIDA",
                fecha_recepcion=datetime(2026, 3, 2),
                radicado_en=_utc(2026, 4, 30, 15),
                creado_en=_utc(2026, 3, 2, 15),
            ),
            _glosa(  # ratificada por la entidad; contestada sin fecha de radicado
                eps="NUEVA EPS",
                factura="HUS0000990003",
                codigo_glosa="CL0101",
                valor_objetado=200000.0,
                estado="RATIFICADA",
                decision_eps="RATIFICADA",
                fecha_recepcion=datetime(2026, 5, 15),
                creado_en=_utc(2026, 5, 15, 15),
            ),
            _glosa(  # sin fecha de llegada: el período va por la carga (30-06 en Bogotá)
                eps="NUEVA EPS",
                factura="HUS0000990004",
                codigo_glosa="FA0101",
                valor_objetado=30000.0,
                estado="PENDIENTE",
                veredicto_radicar="NO_LISTO",
                creado_en=_utc(2026, 7, 1, 3),
            ),
            _glosa(  # en plazo y levantada: recuperado
                eps="SALUD TOTAL EPS",
                factura="HUS0000990005",
                codigo_glosa="TA0201",
                valor_objetado=12345.67,
                valor_recuperado=12345.67,
                estado="LEVANTADA",
                decision_eps="LEVANTADA",
                veredicto_radicar="LISTO",
                fecha_recepcion=datetime(2026, 8, 20),
                radicado_en=_utc(2026, 8, 25, 15),
                creado_en=_utc(2026, 8, 20, 15),
            ),
            _glosa(  # archivada
                factura="HUS0000990006",
                codigo_glosa="AU0101",
                valor_objetado=5000.0,
                estado="ARCHIVADA",
                fecha_recepcion=datetime(2026, 9, 1),
                creado_en=_utc(2026, 9, 1, 15),
            ),
            _glosa(  # cargada a las 00:00 de Bogotá del 01-01: entra
                factura="N/A",
                codigo_glosa="",
                valor_objetado=1000.0,
                estado="PENDIENTE",
                creado_en=_utc(2026, 1, 1, 5, 0),
            ),
            _glosa(  # el pagador trae algo con forma de cédula; contestada sin fecha
                eps="PARTICULAR 1098765432",
                factura="HUS0000990013",
                codigo_glosa="TA5801",
                valor_objetado=2000.01,
                estado="RESPONDIDA",
                fecha_recepcion=datetime(2026, 10, 5),
                creado_en=_utc(2026, 10, 5, 15),
            ),
            _glosa(  # devolución vencida sin dictamen: el plazo se fue el 23-10
                factura="HUS0000990015",
                codigo_glosa="DE16",
                valor_objetado=7000.0,
                estado="PENDIENTE",
                fecha_recepcion=datetime(2026, 10, 1),
                creado_en=_utc(2026, 10, 1, 15),
            ),
            _glosa(  # pendiente, todavía en plazo el 30-11 (vence el 17-12)
                factura="HUS0000990016",
                codigo_glosa="TA0801",
                valor_objetado=9000.0,
                estado="PENDIENTE",
                fecha_recepcion=datetime(2026, 11, 25),
                creado_en=_utc(2026, 11, 25, 15),
            ),
            # Las que no cuentan.
            _glosa(  # copia oculta de PN-82
                factura="N/A",
                codigo_glosa="TA0801",
                valor_objetado=999999.0,
                estado="DUPLICADA_OCULTA",
                fecha_recepcion=datetime(2026, 3, 2),
                creado_en=_utc(2026, 3, 3, 15),
            ),
            _glosa(  # anulada
                factura="HUS0000990009",
                codigo_glosa="TA0801",
                valor_objetado=77777.0,
                estado="ANULADA",
                fecha_recepcion=datetime(2026, 4, 1),
                creado_en=_utc(2026, 4, 1, 15),
            ),
            _glosa(  # llegó antes del rango, se cargó en 2026
                factura="HUS0000990010",
                codigo_glosa="TA0801",
                valor_objetado=4000.0,
                estado="RESPONDIDA",
                fecha_recepcion=datetime(2025, 12, 31),
                creado_en=_utc(2026, 1, 2, 15),
            ),
            _glosa(  # llegó después del rango
                factura="HUS0000990011",
                codigo_glosa="TA0801",
                valor_objetado=6000.0,
                estado="PENDIENTE",
                fecha_recepcion=datetime(2026, 12, 1),
                creado_en=_utc(2026, 12, 1, 15),
            ),
            _glosa(  # cargada a las 23:59 de Bogotá del 31-12-2025: no entra
                factura="HUS0000990012",
                codigo_glosa="TA0801",
                valor_objetado=3000.0,
                estado="PENDIENTE",
                creado_en=_utc(2026, 1, 1, 4, 59),
            ),
            _glosa(  # vieja: fuera de los 365 días de CONTAR
                factura="HUS0000990014",
                codigo_glosa="TA0801",
                valor_objetado=8000.0,
                estado="RESPONDIDA",
                fecha_recepcion=datetime(2025, 6, 1),
                creado_en=_utc(2025, 6, 1, 15),
            ),
        ]
    )
    s.flush()
    gid = en_plazo_con_conceptos.id
    s.add_all(
        [
            ConceptoGlosaRecord(glosa_id=gid, codigo_glosa="TA0801", valor_objetado=60000.25),
            ConceptoGlosaRecord(glosa_id=gid, codigo_glosa="TA0801", valor_objetado=40000.25),
            AICallRecord(
                proveedor="groq",
                modelo="m",
                cost_usd=0.01,
                glosa_id=gid,
                creado_en=_utc(2026, 3, 2, 16),
            ),
            AICallRecord(
                proveedor="groq",
                modelo="m",
                cost_usd=0.02,
                glosa_id=gid,
                creado_en=_utc(2026, 3, 2, 17),
            ),
            AICallRecord(
                proveedor="groq",
                modelo="m",
                cost_usd=5.0,
                glosa_id=gid,
                creado_en=_utc(2025, 6, 1, 16),
            ),
        ]
    )
    s.commit()
    s.close()
    motor.dispose()
    return ruta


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


def test_el_total_de_registros(base):
    lb = _contar(base)
    assert lb.glosas == 10
    assert lb.facturas == 8, "la N/A no es factura, y dos glosas comparten factura"
    assert lb.glosado == Decimal("416346.18")


def test_1_y_2_respondidas_en_plazo_y_vencidas_sin_dictamen(base):
    c = _cifras(_contar(base))
    assert c[1].cifra == 50.0, "2 en plazo de 2 + 1 tarde + 1 vencida"
    assert "2 de 4 (en plazo: 2; tarde: 1; vencidas sin dictamen: 1)" in c[1].detalle
    assert "pendientes, todavía en plazo: 1" in c[1].detalle
    assert "contestadas sin fecha de llegada o de radicado: 2" in c[1].detalle
    assert c[1].fuente == "Consulta C"
    assert (c[2].cifra, c[2].valor_pesos) == (1, Decimal("7000.00"))
    assert c[2].meta == "Cero al cierre de cada mes."


def test_3_items_con_evidencia_citada_antes_de_f2(base):
    c = _cifras(_contar(base))
    assert c[3].cifra == 0.0
    assert "0 de 6 ítems del dictamen" in c[3].detalle, "los dos conceptos cuentan como dos"
    assert "llega con F2" in c[3].detalle and c[3].fuente == "F2"


def test_4_5_y_6_ratificacion_recuperado_y_devoluciones(base):
    c = _cifras(_contar(base))
    assert c[4].cifra == 20.0, "1 de 5 respondidas con decision_eps RATIFICADA"
    assert "aparte, 1 glosa en estado RATIFICADA" in c[4].detalle
    assert c[5].cifra == 3.0 and c[5].valor_pesos == Decimal("12345.67")
    assert c[6].cifra == 10.0, "1 de 10, por la causal DE16"
    assert "por valor, 1.7 %" in c[6].detalle


def test_7_va_rotulada_como_pendiente_del_informe_y_no_en_cero(base, tmp_path, capsys):
    c = _cifras(_contar(base))
    assert c[7].cifra is None and c[7].sin_cifra_todavia
    salida = tmp_path / "congelada"
    assert _main(base, "--congelar", "--salida", str(salida)) == lbg.SALE_BIEN
    out = capsys.readouterr().out
    assert "7. Causas raíz identificadas: SIN CIFRA TODAVÍA (pendiente del informe de F4)" in out
    datos = json.loads(next(salida.glob("*.json")).read_text(encoding="utf-8"))
    siete = datos["indicadores"][6]
    assert siete["cifra"] is None and siete["sin_cifra_todavia"] is True
    filas = list(
        csv.reader(io.StringIO(next(salida.glob("*.csv")).read_text("utf-8-sig")), delimiter=";")
    )
    renglon = next(f for f in filas if f[0] == "indicador" and f[1].startswith("7 · "))
    assert renglon[4] == "", "la cifra va vacía, no en cero"


def test_lo_de_aparte_anuladas_ia_y_veredicto(base):
    lb = _contar(base)
    assert lb.aparte["anuladas"] == {"glosas": 1, "valor": Decimal("77777.00")}
    ia = lb.aparte["ia"]
    assert (ia["llamadas"], ia["costo_usd"], ia["glosas_con_llamadas"]) == (2, 0.03, 1)
    assert lb.aparte["veredicto"] == {"LISTO": 1, "NO_LISTO": 1, "sin calificar": 8}


def test_la_medianoche_de_bogota_decide_el_dia_de_la_carga(base):
    meses = {g.clave: g.glosas for g in _contar(base).repartos["por_mes"]}
    assert meses["2026-01"] == 1, "la de las 00:00 de Bogotá entra; la de las 23:59 del 31-12 no"
    assert meses["2026-06"] == 1, "cargada el 01-07 a las 03:00 UTC es el 30-06 en Bogotá"


# ═══════════ 2. Los cuadres y las comprobaciones ═══════════════════════════


def test_los_tres_cuadres_y_las_dos_comprobaciones_dan(base):
    lb = _contar(base)
    malos = [(c.nombre, c.renglones) for c in lb.cuadres + lb.comprobaciones if not c.cuadra]
    assert lb.cuadra, malos
    nombres = [c.nombre for c in lb.cuadres]
    assert nombres == [
        "El total por pagador es igual al informe de Gestión",
        "La suma de los ítems es igual al total de las glosas",
        "El estado de cada glosa cierra con su fecha",
    ]
    c2 = dict(lb.cuadres[1].renglones)
    assert c2["ítems (los conceptos; la glosa sin conceptos cuenta como uno)"] == "11 · 416346.18"
    c3 = dict(lb.cuadres[2].renglones)
    assert (c3["en plazo"], c3["tarde"], c3["vencidas sin dictamen"]) == ("2", "1", "1")
    assert (c3["pendientes, todavía en plazo"], c3["archivadas"]) == ("1", "1")
    assert c3["suma"] == "10"


def test_la_comprobacion_contra_select_count(base):
    k1 = _contar(base).comprobaciones[0]
    assert "16 renglones" in k1.nombre
    r = dict(k1.renglones)
    assert r["copias ocultas (DUPLICADA_OCULTA)"] == "1"
    assert r["anuladas"] == "1"
    assert r["llegaron antes del 01/01/2026"] == "3"
    assert r["llegaron después del 30/11/2026"] == "1"
    assert r["en la línea base"] == "10"
    assert r["suma"] == "16"


def test_la_comprobacion_cuenta_lo_mismo_que_contar_glosas_por_familia(base):
    """El mismo filtro de tools/contar_glosas_por_familia.py: lo cargado en los
    últimos 365 días, sin quitar nada."""
    hace_365 = datetime.now(timezone.utc) - timedelta(days=365)
    con = sqlite3.connect(base)
    try:
        esperado = con.execute(
            "SELECT COUNT(*) FROM historial WHERE creado_en >= ?",
            (hace_365.strftime("%Y-%m-%d %H:%M:%S.%f"),),
        ).fetchone()[0]
    finally:
        con.close()
    k2 = _contar(base).comprobaciones[1]
    assert f": {esperado} conceptos" in k2.nombre
    assert dict(k2.renglones)["suma"] == str(esperado)


def test_cada_reparto_suma_exacto_el_total(base):
    lb = _contar(base)
    for nombre, grupos in lb.repartos.items():
        assert sum(g.glosas for g in grupos) == lb.glosas, nombre
        assert sum((g.valor for g in grupos), Decimal(0)) == lb.glosado, nombre


def test_si_los_conceptos_no_suman_su_glosa_no_se_congela(base, tmp_path, capsys):
    con = sqlite3.connect(base)
    try:
        gid = con.execute("SELECT id FROM historial WHERE codigo_glosa = 'SO0101'").fetchone()[0]
        con.executemany(
            "INSERT INTO conceptos_glosa (glosa_id, codigo_glosa, valor_objetado) VALUES (?,?,?)",
            [(gid, "SO0101", 10000.0), (gid, "SO0101", 20000.0)],
        )
        con.commit()
    finally:
        con.close()
    lb = _contar(base)
    assert not lb.cuadres[1].cuadra and lb.descuadradas == [gid]
    salida = tmp_path / "congelada"
    assert _main(base, "--congelar", "--salida", str(salida)) == lbg.SALE_NO_CUADRA
    assert not salida.exists() or not any(salida.iterdir())
    assert f"Revise en el motor las glosas #{gid}" in capsys.readouterr().out


def test_si_una_comprobacion_no_da_no_se_congela(base, tmp_path, monkeypatch):
    salida = tmp_path / "congelada"
    original = lbg._montones

    def sin_las_anuladas(filas, desde, hasta):
        montones = original(filas, desde, hasta)
        montones.pop("anuladas", None)
        return montones

    monkeypatch.setattr(lbg, "_montones", sin_las_anuladas)
    assert _main(base, "--congelar", "--salida", str(salida)) == lbg.SALE_NO_CUADRA
    assert not salida.exists() or not any(salida.iterdir())


# ═══════════ 3. Solo lectura ═══════════════════════════════════════════════


def test_la_base_no_cambia_ni_un_byte(base, tmp_path):
    antes = _sha(base)
    archivos_antes = sorted(p.name for p in base.parent.iterdir())
    assert _main(base, "--congelar", "--salida", str(tmp_path / "s")) == lbg.SALE_BIEN
    assert _sha(base) == antes
    assert sorted(p.name for p in base.parent.iterdir() if p.name != "s") == archivos_antes


def test_la_conexion_no_deja_escribir(base):
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError

    motor = lbg.abrir_en_lectura(_url(base))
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


def test_postgres_se_abre_con_la_sesion_de_solo_lectura(monkeypatch):
    import sqlalchemy

    visto = {}

    def falso(url, **kw):
        visto["url"], visto["kw"] = str(url), kw
        return "motor"

    monkeypatch.setattr(sqlalchemy, "create_engine", falso)
    assert lbg.abrir_en_lectura("postgres://yo:secreto@servidor/glosas") == "motor"
    assert "default_transaction_read_only=on" in visto["kw"]["connect_args"]["options"]
    assert visto["url"].startswith("postgresql://")
    descrita = lbg.describir_base("postgres://yo:secreto@servidor/glosas")
    assert "secreto" not in descrita and "yo" not in descrita.split(" en ")[0]


def test_la_ruta_completa_no_va_a_los_archivos(base):
    assert lbg.describir_base(_url(base), completa=False) == "motorglosas.db (SQLite)"
    assert str(base.parent) in lbg.describir_base(_url(base))


# ═══════════ 4. Sin datos personales ═══════════════════════════════════════


def test_ningun_dato_personal_sale_en_los_archivos(base, tmp_path):
    salida = tmp_path / "congelada"
    assert _main(base, "--congelar", "--salida", str(salida)) == lbg.SALE_BIEN
    for archivo in salida.iterdir():
        texto = archivo.read_text(encoding="utf-8-sig")
        for dato in PERSONALES:
            assert dato not in texto, (archivo.name, dato)
    pagadores = [g.clave for g in _contar(base).repartos["por_pagador"]]
    assert "Pagador sin nombre limpio" in pagadores


def test_la_revision_final_atrapa_lo_que_tenga_forma_de_dato_personal():
    malo = "seccion;clave\r\npor_pagador;JUAN 1098765432\r\npor_mes;2026-01\r\n".encode()
    assert lbg.revisar_que_no_haya_datos_personales(malo) == ["JUAN 1098765432"]
    assert lbg.revisar_que_no_haya_datos_personales(b'{"clave": "HUS0000990001"}')


# ═══════════ 5. Ensayo, congelar y medición intermedia ═════════════════════


def test_el_ensayo_no_guarda_nada(base, tmp_path, capsys):
    salida = tmp_path / "no_se_usa"
    assert _main(base, "--salida", str(salida)) == lbg.SALE_BIEN
    assert not salida.exists()
    out = capsys.readouterr().out
    assert "ENSAYO (no se guarda nada)" in out and "SOLO LECTURA" in out
    assert "LAS SIETE CIFRAS (plan único, Parte V, sección 17)" in out
    assert "LOS TRES CUADRES (los del plan)" in out and "LAS DOS COMPROBACIONES (F0)" in out
    assert "Total de registros: 10 glosas · $416.346 · 8 facturas" in out


def test_congelar_deja_los_tres_archivos_con_su_huella(base, tmp_path, capsys):
    salida = tmp_path / "congelada"
    assert _main(base, "--congelar", "--salida", str(salida)) == lbg.SALE_BIEN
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
    assert datos["base"] == {"cual": "motorglosas.db (SQLite)", "solo_lectura": True}
    assert "Parte V, sección 17" in datos["quien_definio_las_siete_cifras"]
    for nombre, grupos in datos["repartos"].items():
        assert sum(Decimal(g["valor"]) for g in grupos) == Decimal("416346.18"), nombre
    assert lbg.comprobar_huellas(salida / n_sha) == [(n_csv, True), (n_json, True)]

    filas = list(csv.reader(io.StringIO((salida / n_csv).read_text("utf-8-sig")), delimiter=";"))
    assert filas[0] == [
        "seccion",
        "clave",
        "glosas",
        "valor_pesos",
        "cifra",
        "unidad",
        "detalle",
        "meta",
    ]
    total = next(f for f in filas if f[0] == "total")
    assert total[2:4] == ["10", "416346.18"]


def test_la_huella_cambiada_se_nota(base, tmp_path):
    salida = tmp_path / "congelada"
    assert _main(base, "--congelar", "--salida", str(salida)) == lbg.SALE_BIEN
    n_csv, _, n_sha = lbg.nombres_de_archivo(date(2026, 1, 1), date(2026, 11, 30))
    with (salida / n_csv).open("a", encoding="utf-8") as f:
        f.write("cambio\r\n")
    assert dict(lbg.comprobar_huellas(salida / n_sha))[n_csv] is False


def test_se_congela_una_sola_vez(base, tmp_path, capsys):
    salida = tmp_path / "congelada"
    assert _main(base, "--congelar", "--salida", str(salida)) == lbg.SALE_BIEN
    huellas = {p.name: _sha(p) for p in salida.iterdir()}
    assert _main(base, "--congelar", "--salida", str(salida)) == lbg.SALE_YA_CONGELADA
    assert {p.name: _sha(p) for p in salida.iterdir()} == huellas
    out = capsys.readouterr().out
    assert "Ya hay una línea base congelada" in out and "--intermedia" in out


def test_la_congelada_del_repositorio_tambien_frena(base, tmp_path, monkeypatch):
    repo = tmp_path / "repo_linea_base"
    repo.mkdir()
    (repo / "linea_base_glosas_2026-01-01_a_2026-12-01.json").write_text("{}")
    monkeypatch.setattr(lbg, "CARPETA_DEL_REPOSITORIO", repo)
    salida = str(tmp_path / "otra")
    assert _main(base, "--congelar", "--salida", salida) == lbg.SALE_YA_CONGELADA


def test_la_medicion_intermedia_va_con_otro_nombre(base, tmp_path):
    salida = tmp_path / "congelada"
    assert _main(base, "--congelar", "--salida", str(salida)) == lbg.SALE_BIEN
    assert _main(base, "--intermedia", "--salida", str(salida)) == lbg.SALE_BIEN
    intermedias = sorted(p.name for p in salida.glob("medicion_intermedia_glosas_*"))
    assert intermedias == [
        f"medicion_intermedia_glosas_2026-01-01_a_2026-11-30_corte_20261130_1800.{ext}"
        for ext in ("csv", "json", "sha256")
    ]
    datos = json.loads((salida / intermedias[1]).read_text(encoding="utf-8"))
    assert datos["tipo"] == "medición intermedia: no es la línea base y no la reemplaza"
    assert lbg.ya_congelada(salida).name.startswith("linea_base_glosas_")


def test_congelar_e_intermedia_no_van_juntos(base):
    with pytest.raises(SystemExit):
        _main(base, "--congelar", "--intermedia")


# ═══════════ 6. Casos borde ════════════════════════════════════════════════


def test_rango_sin_glosas_no_guarda(base, tmp_path):
    salida = tmp_path / "congelada"
    codigo = lbg.main(
        ["--desde", "2024-01-01", "--hasta", "2024-01-31", "--congelar", "--salida", str(salida)],
        url=_url(base),
        corte=CORTE,
    )
    assert codigo == lbg.SALE_SIN_GLOSAS
    assert not salida.exists() or not any(salida.iterdir())


def test_fechas_al_reves_o_del_futuro(base, capsys):
    al_reves = lbg.main(["--desde", HASTA, "--hasta", DESDE], url=_url(base), corte=CORTE)
    assert al_reves == lbg.SALE_SIN_BASE
    assert "va antes de --desde" in capsys.readouterr().out
    pasado_manana = (CORTE.date() + timedelta(days=2)).isoformat()
    assert lbg.main(["--hasta", pasado_manana], url=_url(base), corte=CORTE) == lbg.SALE_SIN_BASE
    assert "pasa de hoy" in capsys.readouterr().out


def test_el_cmd_dice_con_que_permisos_y_tiene_finales_crlf():
    cmd = (RAIZ / "tools" / "LINEA_BASE_GLOSAS.cmd").read_bytes()
    assert b"\r\n" in cmd and b"\n" not in cmd.replace(b"\r\n", b"")
    texto = cmd.decode("ascii")
    assert "PERMISOS: sesion normal" in texto
    assert "tools\\linea_base_glosas.py %*" in texto
    assert "C:\\motor-glosas\\repo" in texto
    assert "--intermedia" in texto
