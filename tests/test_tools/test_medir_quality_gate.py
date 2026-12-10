"""F6 · la medición de la semana de prueba del quality gate (plan único, 02-12-2026).

El plan: «una semana, con el costo medido». PU-10: «se miran los números antes de dejarlo
fijo». La herramienta pone lado a lado la semana con la bandera y la de antes.

Lo que se cuida:
  · cada número sale del tramo que es, en hora de Bogotá, ni un minuto antes ni después;
  · el costo de la IA, las corridas del gate (estado, quién las pidió, lo que más falla)
    y los análisis grabados (con la bandera, NO LISTO y NO LISTO por el gate);
  · sin grabaciones lo dice, y no inventa el NO LISTO ni el costo por análisis;
  · la base del motor queda igual y no sale ningún dato personal.

Los nombres, las facturas y los valores son de juguete.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import medir_quality_gate as mqg  # noqa: E402

from app.database import Base  # noqa: E402
from app.models.db import AICallRecord, QualityGateRunRecord  # noqa: E402
from app.services import grabadora_glosas as grab  # noqa: E402

ANTES = ("2026-11-24", "2026-11-30")
DURANTE = ("2026-12-01", "2026-12-07")
PERSONALES = ("PACIENTE DE PRUEBA", "HUS0000990801")


def _utc(*partes) -> datetime:
    return datetime(*partes, tzinfo=timezone.utc)


@pytest.fixture
def base(tmp_path) -> Path:
    ruta = tmp_path / "motor.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    llamadas = [
        (_utc(2026, 11, 25, 15), 0.10),
        (_utc(2026, 11, 26, 15), 0.10),
        (_utc(2026, 11, 27, 15), 0.10),
        (_utc(2026, 11, 28, 15), 0.10),
        (_utc(2026, 12, 1, 3), 0.05),  # 30-11 a las 10 p. m. en Bogotá: es de antes
        (_utc(2026, 12, 2, 15), 0.20),
        (_utc(2026, 12, 3, 15), 0.20),
        (_utc(2026, 12, 4, 15), 0.20),
        (_utc(2026, 12, 5, 15), 0.10),
        (_utc(2026, 12, 6, 15), 0.10),
        (_utc(2026, 12, 8, 4, 59, 59), 0.10),  # 07-12 a las 11:59:59 p. m. en Bogotá: cuenta
        (_utc(2026, 12, 8, 5, 0, 0), 9.99),  # 08-12 a medianoche en Bogotá: ya no
        (_utc(2026, 11, 1, 15), 9.99),  # fuera de los dos tramos
    ]
    s.add_all(
        AICallRecord(
            proveedor="anthropic",
            modelo="m",
            input_tokens=100,
            output_tokens=50,
            cost_usd=usd,
            creado_en=cuando,
        )
        for cuando, usd in llamadas
    )
    corridas = [
        (_utc(2026, 11, 26, 15), "APROBADO", "varios códigos", 90, 1, None),
        (_utc(2026, 11, 27, 15), "APROBADO", "varios códigos", 80, 2, None),
        (_utc(2026, 12, 2, 15), "APROBADO", "analizar", 95, 1, None),
        (_utc(2026, 12, 3, 15), "APROBADO", "analizar", 85, 2, None),
        (
            _utc(2026, 12, 4, 15),
            "ESCALAR_HUMANO",
            "analizar",
            40,
            3,
            json.dumps(
                [
                    "[medidas_fabricadas] cifra que nadie contó",
                    "[contrato_otra_eps] contrato de otra EPS",
                ]
            ),
        ),
    ]
    s.add_all(
        QualityGateRunRecord(
            creado_en=c, estado=e, creado_por=o, score_final=sc, n_intentos=n, razones_rechazo=r
        )
        for c, e, o, sc, n, r in corridas
    )
    s.commit()
    s.close()
    motor.dispose()
    return ruta


def _grabar(ruta: Path, cuando: datetime, bandera: bool, dictamen: str, llamadas: int = 1):
    entradas = {
        "data": {"numero_factura": "HUS0000990801", "eps": "EPS DE PRUEBA"},
        "banderas": {"QUALITY_GATE_ENABLED": "1" if bandera else ""},
    }
    resultado = {
        "dictamen": dictamen,
        "codigo_glosa": "FA0101",
        "modelo_ia": "stub",
        "paciente": "PACIENTE DE PRUEBA",
    }
    hechas = [grab.Llamada(rol="principal", tipo="texto", system="s", user="u")] * llamadas
    gid = grab.guardar(entradas, hechas, resultado, segundos=10.0, ruta=ruta)
    assert gid is not None
    con = sqlite3.connect(str(ruta))
    con.execute(
        "UPDATE glosa_grabada SET creado_en = ? WHERE id = ?",
        (cuando.isoformat(timespec="seconds"), gid),
    )
    con.commit()
    con.close()


@pytest.fixture
def grabaciones(tmp_path) -> Path:
    from app.services.quality_gate import QualityGateResult
    from app.services.quality_gate_adapter import recuadro_no_aprobado

    ruta = tmp_path / "grabaciones.db"
    listo = '<div style="white-space:pre-wrap">LA ESE HUS NO ACEPTA LA GLOSA.</div>'
    otro_defecto = listo + "<div><h4>⛔ AFIRMA SIN PROBAR</h4></div>"
    solo_un_dato = listo + "<div><h4>⛔ NO RADICAR TODAVÍA</h4></div>"
    por_el_gate = listo + recuadro_no_aprobado(QualityGateResult(estado="ESCALAR_HUMANO"))
    _grabar(ruta, _utc(2026, 11, 25, 15), False, listo)
    _grabar(ruta, _utc(2026, 11, 26, 15), False, otro_defecto)
    _grabar(ruta, _utc(2026, 12, 2, 15), True, listo, llamadas=2)
    _grabar(ruta, _utc(2026, 12, 3, 15), True, por_el_gate, llamadas=4)
    _grabar(ruta, _utc(2026, 12, 4, 15), True, otro_defecto, llamadas=3)
    # Solo le falta un dato que completa el auditor: no es NO LISTO (`marcas_de_bloqueo`).
    _grabar(ruta, _utc(2026, 12, 5, 15), True, solo_un_dato)
    _grabar(ruta, _utc(2026, 12, 9, 15), True, listo)  # fuera de los dos tramos
    return ruta


def _medir(base: Path, grabaciones: Path, tramo: tuple[str, str]) -> mqg.Medicion:
    motor = mqg.lb.abrir_en_lectura(f"sqlite:///{base.as_posix()}")
    from sqlalchemy.orm import Session

    try:
        with Session(motor) as db:
            t = mqg.Tramo(date.fromisoformat(tramo[0]), date.fromisoformat(tramo[1]))
            return mqg.medir(db, grabaciones, t)
    finally:
        motor.dispose()


def test_el_costo_es_el_del_tramo_en_hora_de_bogota(base, grabaciones):
    antes, durante = _medir(base, grabaciones, ANTES), _medir(base, grabaciones, DURANTE)
    assert (antes.llamadas_ia, antes.dolares) == (5, 0.45)
    assert (durante.llamadas_ia, durante.dolares) == (6, 0.9)
    assert durante.tokens_entrada == 600 and durante.tokens_salida == 300


def test_las_corridas_del_gate(base, grabaciones):
    antes, durante = _medir(base, grabaciones, ANTES), _medir(base, grabaciones, DURANTE)
    assert antes.gate_por_origen == {"varios códigos": 2}
    assert durante.gate_por_estado == {"APROBADO": 2, "ESCALAR_HUMANO": 1}
    assert durante.gate_por_origen == {"analizar": 3}
    assert durante.puntaje_promedio == 73.3 and durante.intentos_promedio == 2.0
    assert dict(durante.lo_que_mas_falla) == {"medidas_fabricadas": 1, "contrato_otra_eps": 1}


def test_los_analisis_grabados_y_su_no_listo(base, grabaciones):
    antes, durante = _medir(base, grabaciones, ANTES), _medir(base, grabaciones, DURANTE)
    assert (antes.analisis, antes.analisis_con_bandera, antes.no_listo) == (2, 0, 1)
    assert antes.no_listo_por_el_gate == 0
    assert (durante.analisis, durante.analisis_con_bandera, durante.no_listo) == (4, 4, 2)
    assert durante.no_listo_por_el_gate == 1
    assert durante.llamadas_por_analisis == 2.5 and durante.segundos_promedio == 10.0
    assert antes.dolares_por_analisis == pytest.approx(0.225)
    assert durante.dolares_por_analisis == pytest.approx(0.225)


def test_sin_grabaciones_lo_dice_y_no_inventa(base, tmp_path):
    m = _medir(base, tmp_path / "no_existe.db", DURANTE)
    assert m.grabaciones is False and m.analisis == 0
    assert m.dolares_por_analisis is None and m.pct_no_listo is None
    texto = mqg.en_pantalla(m, m)
    assert "Sin grabaciones de los análisis" in texto
    assert not (tmp_path / "no_existe.db").exists()  # no lo crea


def test_el_informe_lado_a_lado(base, grabaciones, capsys):
    codigo = mqg.main(
        ["--desde", DURANTE[0], "--hasta", DURANTE[1]],
        url=f"sqlite:///{base.as_posix()}",
        grabaciones=grabaciones,
    )
    assert codigo == mqg.lb.SALE_BIEN
    salida = capsys.readouterr().out
    assert "Antes:   del 2026-11-24 al 2026-11-30" in salida  # los 7 días de antes
    assert "NO LISTO por el quality gate" in salida
    assert "P-295" in salida and "docs/QUALITY_GATE_F6.md" in salida
    assert "medidas_fabricadas (1)" in salida


def test_la_base_queda_igual_y_no_salen_datos_personales(base, grabaciones, tmp_path, capsys):
    huella = hashlib.sha256(base.read_bytes()).hexdigest()
    salida = tmp_path / "salida"
    codigo = mqg.main(
        ["--desde", DURANTE[0], "--hasta", DURANTE[1], "--guardar", "--salida", str(salida)],
        url=f"sqlite:///{base.as_posix()}",
        grabaciones=grabaciones,
    )
    assert codigo == mqg.lb.SALE_BIEN
    assert hashlib.sha256(base.read_bytes()).hexdigest() == huella
    textos = [capsys.readouterr().out] + [
        p.read_text(encoding="utf-8-sig") for p in salida.iterdir()
    ]
    assert sorted(p.suffix for p in salida.iterdir()) == [".csv", ".json"]
    for texto in textos:
        for dato in PERSONALES:
            assert dato not in texto


def test_las_fechas_al_reves_no_se_aceptan(base, capsys):
    codigo = mqg.main(
        ["--desde", "2026-12-07", "--hasta", "2026-12-01"], url=f"sqlite:///{base.as_posix()}"
    )
    assert codigo == mqg.lb.SALE_SIN_BASE
    assert "va antes de" in capsys.readouterr().out


def test_una_grabacion_sin_fecha_legible_se_cuenta_y_se_dice(base, grabaciones):
    _grabar(grabaciones, _utc(2026, 12, 2, 15), True, "<p>x</p>")
    con = sqlite3.connect(str(grabaciones))
    con.execute(
        "UPDATE glosa_grabada SET creado_en = 'no es una fecha' WHERE id = (SELECT MAX(id) FROM glosa_grabada)"
    )
    con.commit()
    con.close()
    antes, durante = _medir(base, grabaciones, ANTES), _medir(base, grabaciones, DURANTE)
    assert durante.analisis == 4  # la de la fecha ilegible no entra en ningún tramo
    assert durante.grabaciones_sin_fecha == 1
    assert "1 grabación del archivo no tiene una fecha legible" in mqg.en_pantalla(antes, durante)


# ── Lo que dice la semana del 02-12 al 07-12 (segunda corrida en el PC, 07-12-2026) ──


@pytest.mark.parametrize(
    "motivo, citas",
    [
        (
            "[citas] 2 cita(s) GRAVE(s) inválida(s): Ley 9999 de 2030, Art. 999 LEY 1438/2011",
            ["Ley 9999 de 2030", "Art. 999 LEY 1438/2011"],
        ),
        # 10-12-2026: un aviso («con problemas medios») no frenó nada: no es una cita frenada.
        ("[citas] 1 cita(s) con problemas medios: Resolución 77777 de 2031", []),
        ("[citas] 1 cita(s) GRAVE(s) inválida(s): CUPS 730102", ["CUPS 730102"]),
        ("[citas] 1 cita(s) GRAVE(s) inválida(s): PACIENTE DE PRUEBA HUS0000990801", []),
        ("[citas_truncadas] 1 cita(s) literal(es) truncadas: '«… DECRETO 1 …»'", []),
        ("[citas] Todas las citas verificadas", []),
        ("[citas] 1 cita(s) GRAVE(s) inválida(s): Decreto " + "1" * 90, []),
        ("", []),
    ],
    ids=[
        "dos",
        "media",
        "cups",
        "no-es-una-norma",
        "otra-falla",
        "sin-lista",
        "muy-larga",
        "vacio",
    ],
)
def test_las_citas_que_nombra_el_motivo(motivo, citas):
    assert mqg.citas_del_motivo(motivo) == citas


@pytest.fixture
def con_citas(base) -> Path:
    """La base con dos corridas más, del 05-12, que no aprobaron por citas."""
    motor = create_engine(f"sqlite:///{base.as_posix()}")
    s = sessionmaker(bind=motor)()
    s.add_all(
        [
            QualityGateRunRecord(
                creado_en=_utc(2026, 12, 5, 15),
                estado="ESCALAR_HUMANO",
                creado_por="analizar",
                score_final=50,
                n_intentos=3,
                razones_rechazo=json.dumps(
                    [
                        "[citas] 2 cita(s) GRAVE(s) inválida(s): Ley 9999 de 2030, "
                        "Art. 999 LEY 1438/2011",
                        "[citas_truncadas] 1 cita(s) literal(es) truncadas con elipsis: "
                        "'«… PACIENTE DE PRUEBA …»'",
                    ],
                    ensure_ascii=False,
                ),
            ),
            QualityGateRunRecord(
                creado_en=_utc(2026, 12, 5, 16),
                estado="ESCALAR_HUMANO",
                creado_por="analizar",
                score_final=55,
                n_intentos=3,
                razones_rechazo=json.dumps(
                    [
                        "[citas] 1 cita(s) GRAVE(s) inválida(s): Ley 9999 de 2030",
                        "[citas] 1 cita(s) GRAVE(s) inválida(s): PACIENTE DE PRUEBA HUS0000990801",
                    ],
                    ensure_ascii=False,
                ),
            ),
        ]
    )
    s.commit()
    s.close()
    motor.dispose()
    return base


def test_dice_que_citas_dio_por_invalidas_sin_datos_personales(con_citas, grabaciones, capsys):
    durante = _medir(con_citas, grabaciones, DURANTE)
    assert durante.citas_invalidas == [("Ley 9999 de 2030", 2), ("Art. 999 LEY 1438/2011", 1)]
    codigo = mqg.main(
        ["--desde", DURANTE[0], "--hasta", DURANTE[1]],
        url=f"sqlite:///{con_citas.as_posix()}",
        grabaciones=grabaciones,
    )
    assert codigo == mqg.lb.SALE_BIEN
    salida = capsys.readouterr().out
    assert (
        "Las citas que el gate dio por inválidas (durante), de la que más sale: "
        "Ley 9999 de 2030 (2) · Art. 999 LEY 1438/2011 (1)." in salida
    )
    for dato in PERSONALES:
        assert dato not in salida


def test_las_llamadas_y_los_dolares_son_los_de_claude(base, grabaciones, capsys):
    """El 07-12 decía «Llamadas a la IA (todas)», y la tabla de costos solo tiene a Claude."""
    mqg.main(
        ["--desde", DURANTE[0], "--hasta", DURANTE[1]],
        url=f"sqlite:///{base.as_posix()}",
        grabaciones=grabaciones,
    )
    salida = capsys.readouterr().out
    assert "Llamadas a Claude (la IA de pago)" in salida and "Dólares de Claude" in salida
    assert "(todas)" not in salida
    assert "Groq es gratis y no se anota ahí" in salida


def test_la_tabla_de_costos_solo_la_llena_claude():
    """Si el motor empieza a anotar otra IA en la tabla de costos, los renglones de Claude
    ya no dirían la verdad: esta prueba avisa.

    09-12-2026 (P-295): la escribe un solo sitio, el que cuida la plata de Claude
    (`gasto_de_claude.anotar`, llamado desde el punto único `anthropic_endpoint`). Antes la
    escribía `glosa_service`, y solo para la llamada principal del análisis."""
    import re as _re

    escrituras = []
    for archivo in (RAIZ / "app").rglob("*.py"):
        fuente = archivo.read_text(encoding="utf-8")
        for m in _re.finditer(r"AICallRecord\(\s*proveedor=([^,\n]+)", fuente):
            escrituras.append((archivo.name, m.group(1).strip()))
        assert (
            len(_re.findall(r"AICallRecord\(", fuente))
            == len(_re.findall(r"AICallRecord\(\s*proveedor=", fuente))
            or archivo.name == "db.py"
        ), archivo
    assert escrituras == [("gasto_de_claude.py", '"anthropic"')]


# ── En qué glosa salió cada cita frenada (P-295, 09-12-2026) ──
#
# Yesid, 09-12-2026: «Que la medición diga en qué glosa salió cada cita frenada». La base
# del motor guarda las corridas del gate sin la factura; la grabación de cada análisis sí
# la tiene. Desde ese día la grabación trae lo que el gate frenó en cada intento; las de
# antes solo traen el recuadro del freno, que nombra las citas del escrito NO LISTO.


def _no_aprobado_por_citas() -> str:
    """El recuadro del freno de verdad, con un motivo de citas."""
    from app.services.quality_gate import QualityGateResult
    from app.services.quality_gate.orchestrator import IntentoGeneracion
    from app.services.quality_gate.post_validator import PostCheckResult, PostValidationResult
    from app.services.quality_gate_adapter import recuadro_no_aprobado

    revision = PostValidationResult(
        aprobado=False,
        checks={
            "citas": PostCheckResult(
                ok=False,
                severidad="ERROR",
                razon="2 cita(s) GRAVE(s) inválida(s): Ley 9999 de 2030, Art. 999 LEY 1438/2011",
            )
        },
    )
    intento = IntentoGeneracion(
        numero=1, modelo_solicitado="groq", modelo_usado="groq", texto="x", post_validation=revision
    )
    resultado = QualityGateResult(estado="ESCALAR_HUMANO", dictamen_final="x", intentos=[intento])
    return '<div style="white-space:pre-wrap">LA ESE HUS NO ACEPTA.</div>' + recuadro_no_aprobado(
        resultado
    )


def _grabar_glosa(ruta, cuando, *, factura, codigo, eps, dictamen, corridas=None) -> int:
    entradas = {
        "data": {"numero_factura": factura, "eps": eps},
        "banderas": {"QUALITY_GATE_ENABLED": "1"},
    }
    if corridas is not None:
        entradas["quality_gate"] = corridas
    resultado = {
        "dictamen": dictamen,
        "codigo_glosa": codigo,
        "modelo_ia": "stub",
        "paciente": "PACIENTE DE PRUEBA",
    }
    llamada = grab.Llamada(rol="principal", tipo="texto", system="s", user="u")
    gid = grab.guardar(entradas, [llamada], resultado, segundos=5.0, ruta=ruta)
    con = sqlite3.connect(str(ruta))
    con.execute(
        "UPDATE glosa_grabada SET creado_en = ? WHERE id = ?",
        (cuando.isoformat(timespec="seconds"), gid),
    )
    con.commit()
    con.close()
    return gid


def test_el_recuadro_del_freno_nombra_las_citas():
    assert mqg.citas_del_recuadro(_no_aprobado_por_citas()) == [
        "Ley 9999 de 2030",
        "Art. 999 LEY 1438/2011",
    ]
    # Sin el freno del gate, la misma frase no cuenta (no la escribió el gate).
    assert mqg.citas_del_recuadro("<p>2 cita(s) GRAVE(s) inválida(s): Ley 9999 de 2030</p>") == []
    assert mqg.citas_del_recuadro("") == []


@pytest.fixture
def glosas_con_citas(tmp_path) -> Path:
    ruta = tmp_path / "grabaciones.db"
    # Desde el 09-12: la grabación trae las corridas del gate. La IA quitó la cita al
    # reescribir, así que el escrito quedó LISTO, pero la cita sí se frenó.
    _grabar_glosa(
        ruta,
        _utc(2026, 12, 2, 15),
        factura="HUS0000990811",
        codigo="TA0201",
        eps="EPS UNO",
        dictamen="<p>LA ESE HUS NO ACEPTA.</p>",
        corridas=[
            {
                "estado": "APROBADO",
                "razones": ["[citas] 1 cita(s) GRAVE(s) inválida(s): Ley 9999 de 2030"],
            }
        ],
    )
    # De antes del 09-12: sin corridas, con el recuadro del freno.
    _grabar_glosa(
        ruta,
        _utc(2026, 12, 3, 15),
        factura="HUS0000990822",
        codigo="SO3401",
        eps="EPS DOS",
        dictamen=_no_aprobado_por_citas(),
    )
    # Una glosa sin citas frenadas no sale.
    _grabar_glosa(
        ruta,
        _utc(2026, 12, 4, 15),
        factura="HUS0000990833",
        codigo="FA0101",
        eps="EPS TRES",
        dictamen="<p>LA ESE HUS NO ACEPTA.</p>",
        corridas=[{"estado": "APROBADO", "razones": []}],
    )
    return ruta


def test_dice_en_que_glosa_salio_cada_cita_frenada(base, glosas_con_citas):
    durante = _medir(base, glosas_con_citas, DURANTE)
    assert durante.glosas_por_cita == {
        "Ley 9999 de 2030": [
            "HUS0000990811 (TA0201, EPS UNO), grabación 1",
            "HUS0000990822 (SO3401, EPS DOS), grabación 2",
        ],
        "Art. 999 LEY 1438/2011": ["HUS0000990822 (SO3401, EPS DOS), grabación 2"],
    }
    texto = mqg.en_pantalla(durante, durante)
    assert "En qué glosa salió cada cita frenada (durante)" in texto
    assert (
        "  · Ley 9999 de 2030 (2): HUS0000990811 (TA0201, EPS UNO), grabación 1; "
        "HUS0000990822 (SO3401, EPS DOS), grabación 2." in texto
    )
    assert "HUS0000990833" not in texto
    assert "PACIENTE DE PRUEBA" not in texto  # el paciente nunca sale


def test_con_guardar_el_json_trae_todas_las_glosas(base, glosas_con_citas, tmp_path, capsys):
    salida = tmp_path / "salida"
    codigo = mqg.main(
        ["--desde", DURANTE[0], "--hasta", DURANTE[1], "--guardar", "--salida", str(salida)],
        url=f"sqlite:///{base.as_posix()}",
        grabaciones=glosas_con_citas,
    )
    assert codigo == mqg.lb.SALE_BIEN
    capsys.readouterr()
    datos = json.loads(next(salida.glob("*.json")).read_text(encoding="utf-8"))
    assert len(datos["durante"]["glosas_por_cita"]["Ley 9999 de 2030"]) == 2


def test_en_pantalla_nombra_diez_por_cita_y_dice_cuantas_mas(base, tmp_path):
    ruta = tmp_path / "grabaciones.db"
    for n in range(12):
        _grabar_glosa(
            ruta,
            _utc(2026, 12, 2, 15, n),
            factura=f"HUS00009909{n:02d}",
            codigo="TA0201",
            eps="EPS UNO",
            dictamen="<p>x</p>",
            corridas=[
                {
                    "estado": "APROBADO",
                    "razones": ["[citas] 1 cita(s) GRAVE(s) inválida(s): Ley 9999 de 2030"],
                }
            ],
        )
    durante = _medir(base, ruta, DURANTE)
    assert len(durante.glosas_por_cita["Ley 9999 de 2030"]) == 12
    texto = mqg.en_pantalla(durante, durante)
    assert "y 2 más (todas en el JSON, con --guardar)" in texto
    assert "HUS0000990911" not in texto and "HUS0000990909" in texto


# ── Lo que mostró la corrida del PC del 02-12 al 07-12 (10-12-2026) ──
#
# · Las tres primeras de la lista «las citas que el gate dio por inválidas» (la 2275 de 2023,
#   la 3047 de 2008 y la 4331 de 2012) eran avisos («con problemas medios»): no frenaron.
# · Los CUPS frenados no salían en esa lista: no tienen forma de norma.
# · El recuadro de antes del arreglo decía «código 730102» (la red de los CUPS le cambió el
#   texto) y la nota de la sección dejaba «. Revísela antes de radicar» pegado: la misma
#   cita salía en dos grupos.


def test_los_avisos_van_aparte_de_los_frenos():
    medio = (
        "[citas] 2 cita(s) con problemas medios: Resolución 2275 de 2023, Resolución 3047 de 2008"
    )
    assert mqg.citas_del_motivo(medio) == []
    assert mqg.avisos_del_motivo(medio) == ["Resolución 2275 de 2023", "Resolución 3047 de 2008"]
    grave = "[citas] 1 cita(s) GRAVE(s) inválida(s): Resolución 2284/2023"
    assert mqg.avisos_del_motivo(grave) == []


@pytest.mark.parametrize(
    "cita, clave",
    [
        ("código 734106", "CUPS 734106"),
        ("código 734106. Revísela antes de radicar", "CUPS 734106"),
        ("CÓDIGO FMQ5413. Revísela antes de radicar", "CUPS FMQ5413"),
        ("código 39143A-10", "CUPS 39143A-10"),
        ("Resolución 2284/2023", "Resolución 2284/2023"),
        ("Art. 105 Ley 1438/2011.", "Art. 105 Ley 1438/2011"),
        ("Código Sustantivo del Trabajo", "Código Sustantivo del Trabajo"),
    ],
)
def test_una_cita_una_clave(cita, clave):
    assert mqg.clave_de_la_cita(cita) == clave


def _nota_vieja(codigo: str, lo_que: str) -> str:
    """La nota de la sección como quedaba antes del 10-12: con el texto que le dejó la red."""
    from app.services.marcas_de_bloqueo import MARCA_QUALITY_GATE_NO_APROBO

    return (
        '<div style="margin-bottom:10px;">'
        f"⚠ {MARCA_QUALITY_GATE_NO_APROBO} — sección del {codigo}, 70 de 100 puntos. Lo que no "
        f"pasó: {lo_que}. Revísela antes de radicar.</div>"
    )


def _recuadro_viejo(*lineas: str) -> str:
    from app.services.marcas_de_bloqueo import MARCA_QUALITY_GATE_NO_APROBO

    lo_que = "".join(f"<br/>• {linea}" for linea in lineas)
    return (
        f'<div style="background:#fee2e2;"><h4>⛔ {MARCA_QUALITY_GATE_NO_APROBO}</h4><p>La IA lo '
        f"escribió 2 veces y ninguna versión pasó las revisiones del quality gate. Lo que no "
        f"pasó:{lo_que}<br/><b>Revíselo antes de radicar, o vuelva a analizar.</b></p></div>"
    )


def test_el_recuadro_viejo_da_la_cita_como_la_freno_el_gate():
    escrito = '<div style="white-space:pre-wrap">LA ESE HUS NO ACEPTA.</div>'
    nota = _nota_vieja("TA0201", "1 cita(s) GRAVE(s) inválida(s): código 734106")
    recuadro = _recuadro_viejo("1 cita(s) GRAVE(s) inválida(s): CÓDIGO FMQ5413")
    assert mqg.citas_del_recuadro(escrito + nota) == ["CUPS 734106"]
    assert mqg.citas_del_recuadro(escrito + recuadro) == ["CUPS FMQ5413"]


@pytest.mark.parametrize(
    "freno, sale",
    [
        (_recuadro_viejo("1 cita(s) GRAVE(s) inválida(s): código 730102"), True),
        (_nota_vieja("TA0201", "1 cita(s) GRAVE(s) inválida(s): código 734106"), True),
        (
            _recuadro_viejo("2 cita(s) GRAVE(s) inválida(s): código 730102, CÓDIGO FMQ0113"),
            True,
        ),
        # Algo más que el gate encontró: el arreglo no lo quita.
        (
            _recuadro_viejo(
                "1 cita(s) GRAVE(s) inválida(s): código 730102", "cifra inventada $ 99.000"
            ),
            False,
        ),
        # Una norma, o un CUPS que la red no tocó: sigue en el texto final.
        (_recuadro_viejo("1 cita(s) GRAVE(s) inválida(s): Resolución 2284/2023"), False),
        (_recuadro_viejo("1 cita(s) GRAVE(s) inválida(s): CUPS 895100"), False),
        # Cuenta más de las que nombra (el gate nombra hasta tres): no se sabe.
        (
            _recuadro_viejo(
                "4 cita(s) GRAVE(s) inválida(s): código 730102, código 734106, código 732102"
            ),
            False,
        ),
        # Sin «Lo que no pasó».
        (_nota_vieja("TA0201", "x").replace("Lo que no pasó: x.", ""), False),
        ("<p>sin freno</p>", False),
    ],
    ids=[
        "uno",
        "seccion",
        "dos",
        "con-otra-falla",
        "norma",
        "cups-sin-tocar",
        "cuenta-mas",
        "sin-motivo",
        "sin-freno",
    ],
)
def test_cuales_habrian_salido_sin_el_freno(freno, sale):
    assert mqg.solo_por_codigos_ya_corregidos(freno) is sale


def test_la_semana_separa_frenos_cups_y_avisos(base, grabaciones):
    motor = create_engine(f"sqlite:///{base.as_posix()}")
    s = sessionmaker(bind=motor)()
    s.add(
        QualityGateRunRecord(
            creado_en=_utc(2026, 12, 5, 17),
            estado="ESCALAR_HUMANO",
            creado_por="analizar",
            score_final=60,
            n_intentos=2,
            razones_rechazo=json.dumps(
                [
                    "[citas] 2 cita(s) GRAVE(s) inválida(s): Resolución 2284/2023, CUPS 730102",
                    "[citas] 1 cita(s) con problemas medios: Resolución 2275 de 2023",
                ],
                ensure_ascii=False,
            ),
        )
    )
    s.commit()
    s.close()
    motor.dispose()
    durante = _medir(base, grabaciones, DURANTE)
    assert durante.citas_invalidas == [("Resolución 2284/2023", 1)]
    assert durante.cups_frenados == [("CUPS 730102", 1)]
    assert durante.citas_avisadas == [("Resolución 2275 de 2023", 1)]
    texto = mqg.en_pantalla(durante, durante)
    assert "Las citas que el gate dio por inválidas (durante), de la que más sale: " in texto
    assert "Resolución 2284/2023 (1). Son las que frenan." in texto
    assert "Los códigos que el escrito llamaba CUPS y no están en el catálogo (durante): " in texto
    assert "CUPS 730102 (1)" in texto
    assert (
        "Las citas que el gate solo avisó, sin frenar (durante): Resolución 2275 de 2023 (1)."
        in texto
    )


def test_cuenta_los_no_listo_que_hoy_saldrian_sin_el_freno(base, tmp_path):
    ruta = tmp_path / "grabaciones.db"
    escrito = '<div style="white-space:pre-wrap">LA ESE HUS NO ACEPTA. SE SOLICITA EL LEVANTAMIENTO.</div>'
    _grabar_glosa(
        ruta,
        _utc(2026, 12, 3, 15),
        factura="HUS0000990844",
        codigo="TA0201",
        eps="EPS UNO",
        dictamen=escrito + _recuadro_viejo("1 cita(s) GRAVE(s) inválida(s): código 730102"),
    )
    _grabar_glosa(
        ruta,
        _utc(2026, 12, 3, 16),
        factura="HUS0000990855",
        codigo="TA0201",
        eps="EPS UNO",
        dictamen=escrito + _recuadro_viejo("1 cita(s) GRAVE(s) inválida(s): Resolución 2284/2023"),
    )
    durante = _medir(base, ruta, DURANTE)
    assert durante.no_listo_por_el_gate == 2
    assert durante.no_listo_solo_por_codigos_corregidos == 1
    assert durante.glosas_por_cita["CUPS 730102"] == [
        "HUS0000990844 (TA0201, EPS UNO), grabación 1"
    ]
    texto = mqg.en_pantalla(durante, durante)
    assert "solo por un código que el motor ya corrigió" in texto
    assert (
        "De los 2 NO LISTO por el quality gate (durante), 1 lo fueron solo por un código que "
        "el motor ya había corregido" in texto
    )
