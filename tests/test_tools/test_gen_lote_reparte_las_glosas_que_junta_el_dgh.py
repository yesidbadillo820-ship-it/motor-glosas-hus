"""El DGH junta en un concepto varias glosas que el SIMED tiene por separado.

POR QUÉ EXISTE. En el lote del Dispensario del 23-11-2026, 5 de las 56 facturas
frenaron en el robot del SIMED con OBJECION_NO_CUADRA. En las cinco, el DGH
traía UN concepto (por ejemplo TA5701 por $23.052) donde el SIMED tiene DOS
glosas de $11.526, y las demás objeciones de la factura corridas un número. La
observación del concepto lo dice: trae una copia por glosa, separadas por
_x000D_, y cada copia termina con su «$valor». Hubo que armar a mano, con las
fotos de la grilla, un Excel «según el SIMED» para subirlas.

QUÉ SE PRUEBA. Que `gen_lote.py` reparta ese concepto en tantas objeciones
como copias, con el valor de cada una, en el orden de la grilla; y que NO
reparta cuando habría que adivinar: copias que no suman el valor del concepto
al peso, o alguna sin valor. Las observaciones son las del export real del
23-11 (no traen nombres de pacientes) y las grillas, las de las fotos del SIMED.
"""

import json
import subprocess
import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook

GEN = Path(__file__).resolve().parents[2] / "tools" / "glosas_dispensario" / "gen_lote.py"
sys.path.insert(0, str(GEN.parent))

from glosa_motor import copias_que_no_se_reparten, glosas_que_junto_el_dgh  # noqa: E402

COLS = [
    "EstadoCxCObjecion",
    "TipoObjecionTramite",
    "FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad",
    "FacturaCartera.Factura",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Descripcion",
    "ListadoConceptos.ValorObjecion",
    "ValorObjecion",
    "ListadoConceptos.Observaciones",
]
ENT = "DISPENSARIO MEDICO BUCARAMANGA MEBUG"
SEP = "_x000D_\n"  # así separa el DGH las copias de la observación

_TA5701 = (
    "TA5701 TARIFAS-APOYO TERAPÉUTICO - LOS CARGOS POR APOYO TERAPÉUTICO QUE VIENEN RELACIONADOS "
    "O JUSTIFICADOS EN LOS SOPORTES DE COBRO PRESENTAN DIFERENCIAS CON LOS VALORES PACTADOS O "
    "ESTABLECIDOS POR LA NORMA: "
)
_TA0101 = (
    "TA0101 TARIFAS-ESTANCIA U OBSERVACIÓN DE URGENCIAS - EL CARGO POR ESTANCIAS U OBSERVACIÓN DE "
    "URGENCIAS QUE VIENE RELACIONADO O JUSTIFICADO EN LOS SOPORTES DE COBRO PRESENTA DIFERENCIA CON "
    "LOS VALORES PACTADOS O ESTABLECIDOS POR LA NORMA: "
)
_TA0801 = (
    "TA0801 TARIFAS-APOYO DIAGNÓSTICO - LOS CARGOS POR APOYO DIAGNÓSTICO QUE VIENEN RELACIONADOS O "
    "JUSTIFICADOS EN LOS SOPORTES DE COBRO PRESENTAN DIFERENCIAS CON LOS VALORES PACTADOS O "
    "ESTABLECIDOS POR LA NORMA.: "
)
_TA0201 = (
    "TA0201 TARIFAS-CONSULTAS INTERCONSULTAS Y ATENCIONES{VISITAS) DOMICILIARIAS - EL CARGO POR "
    "CONSULTA INTERCONSULTA O ATENCIÓN (VISITA) DOMICILIARIA QUE VIENE RELACIONADO O JUSTIFICADO EN "
    "LOS SOPORTES DE COBRO PRESENTA DIFERENCIAS CON LOS VALORES PACTADOS O ESTABLECIDOS POR LA "
    "NORMA.: "
)
_TA5801 = (
    "TA5801 TARIFAS-PROCEDIMIENTOS QUIRÚRGICOS E INTERVENCIONISTAS - LOS CARGOS POR PROCEDIMIENTOS "
    "QUIRÚRGICOS O INTERVENCIONISTAS QUE VIENEN RELACIONADOS O JUSTIFICADOS EN LOS SOPORTES DE COBRO "
    "PRESENTAN DIFERENCIAS CON LOS VALORES PACTADOS O ESTABLECIDOS POR LA NORMA: "
)
_CL0101 = (
    "CL0101 CALIDAD-ESTANCIA U OBSERVACIÓN DE URGENCIAS - EL CARGO POR ESTANCIA SEA EN OBSERVACIÓN "
    "DE URGENCIAS O HABITACIÓN QUE VIENE RELACIONADO EN LOS SOPORTES DE LA FACTURA DE VENTA EN SALUD "
    "NO ES PERTINENTE.: "
)
_VIGENTE = "EXCEDE VALOR PACTADO EN CONTRATO VF 440 DE 2025 EL CUAL SE ENCUENTRA VIGENTE"

# HUS0000570851 y HUS0000570858: la misma copia, 2 y 6 veces.
COPIA_ONDAS = (
    _TA5701 + "SE GLOSA MAYOR VALOR COBRADO SE RECONOCE SEGÚN ACTA DE RECONOCIMIENTO DEL GASTO A "
    "TARIFAS DEL CONTRATO 440 PARA ATENCIONES SIN RESPALDO PRESUPUESTAL SIN MODIFICATORIO PARA "
    "INCREMENTO PARA LA ANUALIDAD 2026 SE AJUSTA LA DIFERENCIA$11526"
)
# HUS0000573903 #1
COPIA_INTERMEDIO = (
    _TA0101
    + "SE GLOSA MVC EN 2 DIAS DE UNIDAD DE CUIDADO INTERMEDIO. 23 Y 24 DE SEPTIEMBRE. "
    + _VIGENTE
    + "$296092"
)
# HUS0000573876 #2
COPIA_FLUOROSCOPIA = (
    _TA0801 + "SE GLOSA MVC EN FLUOROSCOPIA COMO GUIA PARA PROCEDIMIENTO CODIGO 873501 " + _VIGENTE
)
# HUS0000573454 #2
COPIA_CURACIONES = _TA5701 + "SE GLOSA MVC EN CURACIONES .CODIGO 37913H " + _VIGENTE + "$9731"
# HUS0000574667 #2: dos glosas distintas, con texto y valor distintos.
COPIA_EGRESO = (
    _CL0101 + "SE GLOSA 1 DIA DE ESTANCIA CORRESPONDIENTE AL DIA FACTURADO EL 2 DE OCTUBRE "
    "CORRESPONDE AL DIA DE EGRESO EL CUAL NO ES FACTURABLE PACIENTE ESTUVO 11 DIAS FACTURABLES Y "
    "FACTURAN 12 POR LO TANDO SE GLOSA UN DIA DE ESTANCIA FACTURADO DE MAS$426481"
)
COPIA_OPORTUNIDAD = (
    _CL0101 + "SE GLOSA ESTANCIA LOS DIAS 27 Y 28 DE SEPTIEMBRE POR FALTA DE OPORTUNIDAD EN "
    "REALIZACION DE SEGUNDO TIEMPO QUIRURGICO SOLICITADO EL DIA 25 DE SEPTIEMBRE Y REALIZADO EL DIA "
    "29 DE SEPTIEMBRE$852962"
)
# HUS0000574667 #9: 4 copias que suman $3.078.712 en un concepto de $2.240.721.
COPIA_ANGIOPLASTIA = (
    _TA5801 + "ANGIOPLASTIA CORONARIA PERCUTANEA DE BIFURCACION SEGUNDO PROCEDIMIENTO POR LA MISMA "
    "VIA DEL DIA 21 DE SEPTIEMBRE Y DEL 29 DE SEPTIEMBRE SE RECONOCE EL 50 POR CIENTO DE ACUERDO A "
    "LIQUIDACION DE PROCEDIMIENTOS DEL MANUAL TARIFARIO SOAT Y MVC DE ACUERDO A LAS TARIFAS DEL "
    "CONTRATO VF 440 DE 2025$1120360"
)
COPIA_360105 = _TA5801 + "SE GLOSA MVC EN PROCEDIMIENTO CODIGO 360105. " + _VIGENTE + "$418996"


def _juntas(*copias):
    return SEP.join(copias)


def _fila(fac, code, valor, obs, tipo="Administrativo", cups="931002H", serv="SERVICIO"):
    return ["Glosa_Inicial", tipo, ENT, fac, code, cups, serv, valor, valor, obs]


def _correr_gen(tmp_path, filas):
    src = tmp_path / "export.xlsx"
    out = tmp_path / "salida.xlsx"
    dump = tmp_path / "dump.json"
    wb = Workbook()
    ws = wb.active
    ws.title = "i"
    ws.append(COLS)
    for f in filas:
        ws.append(f)
    wb.save(src)
    r = subprocess.run(
        [sys.executable, str(GEN), str(src), str(out), str(dump)],
        capture_output=True,
        text=True,
        cwd=GEN.parent,
    )
    assert r.returncode == 0, r.stderr
    return load_workbook(out), json.loads(dump.read_text(encoding="utf-8")), r.stdout


def _grilla(wb, fac, hoja="Respuestas Glosa"):
    return [(f[1], f[4]) for f in wb[hoja].iter_rows(min_row=2, values_only=True) if f[0] == fac]


# ── La regla, sola ──────────────────────────────────────────────────────────


def test_dos_copias_iguales_que_suman_el_concepto_son_dos_glosas():
    partes = glosas_que_junto_el_dgh(_juntas(COPIA_ONDAS, COPIA_ONDAS), 23052)
    assert [v for _, v in partes] == [11526, 11526]
    assert all(copia == COPIA_ONDAS for copia, _ in partes)


def test_copias_distintas_se_reparten_en_su_orden_con_su_texto():
    partes = glosas_que_junto_el_dgh(_juntas(COPIA_EGRESO, COPIA_OPORTUNIDAD), 1279443)
    assert partes == [(COPIA_EGRESO, 426481), (COPIA_OPORTUNIDAD, 852962)]


def test_copias_que_no_suman_el_concepto_no_se_reparten():
    obs = _juntas(COPIA_ANGIOPLASTIA, COPIA_ANGIOPLASTIA, COPIA_360105, COPIA_360105)
    assert glosas_que_junto_el_dgh(obs, 2240721) == [(obs, 2240721)]
    aviso = copias_que_no_se_reparten(obs, 2240721)
    assert "4 copias" in aviso and "$3.078.712" in aviso and "$2.240.721" in aviso
    assert "OBJECION_NO_CUADRA" in aviso


def test_una_copia_sin_valor_no_deja_repartir():
    obs = _juntas(COPIA_FLUOROSCOPIA + "$8527", COPIA_FLUOROSCOPIA)
    assert glosas_que_junto_el_dgh(obs, 17054) == [(obs, 17054)]
    assert "no todas traen su valor" in copias_que_no_se_reparten(obs, 17054)


def test_una_sola_copia_o_la_copia_vacia_del_final_no_cambian_nada():
    # Así llegan las glosas de las médicas: el texto y un _x000D_ suelto al final.
    obs = "INCLUIDO DENTRO DE LA ESTANCIA EN UCI_x000D_\n"
    assert glosas_que_junto_el_dgh(obs, 93874) == [(obs, 93874)]
    assert copias_que_no_se_reparten(obs, 93874) == ""
    una = COPIA_CURACIONES
    assert glosas_que_junto_el_dgh(una, 9731) == [(una, 9731)]
    assert copias_que_no_se_reparten(una, 9731) == ""
    assert glosas_que_junto_el_dgh(None, 0) == [(None, 0)]


def test_la_copia_vacia_del_final_no_impide_repartir():
    obs = _juntas(COPIA_CURACIONES, COPIA_CURACIONES) + SEP
    assert [v for _, v in glosas_que_junto_el_dgh(obs, 19462)] == [9731, 9731]


def test_el_valor_con_puntos_de_miles_se_lee_igual():
    copia = COPIA_INTERMEDIO.replace("$296092", "$ 296.092")
    assert [v for _, v in glosas_que_junto_el_dgh(_juntas(copia, copia), 592184)] == [
        296092,
        296092,
    ]


# ── El Excel del robot, con las 5 facturas del 23-11 ─────────────────────────


def test_las_cinco_del_23_11_salen_con_la_grilla_del_simed(tmp_path):
    otras_573903 = [
        ("TA0101", 27901),
        ("TA0801", 8524),
        ("TA0801", 163457),
        ("TA0301", 46401),
        ("TA0201", 21873),
        ("TA0801", 18208),
        ("TA0801", 157524),
        ("TA0801", 163330),
        ("TA0801", 440032),
    ]
    filas = [
        _fila("HUS0000570851", "TA5701", 23052, _juntas(COPIA_ONDAS, COPIA_ONDAS)),
        _fila("HUS0000570858", "TA5701", 69156, _juntas(*[COPIA_ONDAS] * 6)),
        _fila(
            "HUS0000573903",
            "TA0101",
            592184,
            _juntas(COPIA_INTERMEDIO, COPIA_INTERMEDIO),
            cups="107M01",
        ),
        *[
            _fila("HUS0000573903", code, v, _TA0801 + f"SE GLOSA MVC. {_VIGENTE}${v}")
            for code, v in otras_573903
        ],
        _fila("HUS0000573876", "TA0101", 27901, _TA0101 + f"SE GLOSA MVC. {_VIGENTE}$27901"),
        _fila(
            "HUS0000573876",
            "TA0801",
            34108,
            _juntas(*[COPIA_FLUOROSCOPIA + "$8527"] * 4),
            cups="873501",
        ),
        _fila("HUS0000573454", "TA0101", 83701, _TA0101 + f"SE GLOSA MVC. {_VIGENTE}$83701"),
        _fila(
            "HUS0000573454",
            "TA5701",
            19462,
            _juntas(COPIA_CURACIONES, COPIA_CURACIONES),
            cups="37913H",
        ),
        _fila("HUS0000573454", "TA0201", 21873, _TA0201 + f"SE GLOSA MVC. {_VIGENTE}$21873"),
    ]
    wb, dump, stdout = _correr_gen(tmp_path, filas)
    # Lo que mostraron las fotos de la grilla del SIMED el 23-11.
    assert _grilla(wb, "HUS0000570851") == [(1, 11526), (2, 11526)]
    assert _grilla(wb, "HUS0000570858") == [(n, 11526) for n in range(1, 7)]
    assert _grilla(wb, "HUS0000573903") == [(1, 296092), (2, 296092)] + [
        (n, v) for n, (_, v) in enumerate(otras_573903, 3)
    ]
    assert _grilla(wb, "HUS0000573876") == [(1, 27901)] + [(n, 8527) for n in range(2, 6)]
    assert _grilla(wb, "HUS0000573454") == [(1, 83701), (2, 9731), (3, 9731), (4, 21873)]
    # El total del lote no cambia: se reparte, no se suma ni se resta.
    respuestas = list(wb["Respuestas Glosa"].iter_rows(min_row=2, values_only=True))
    assert sum(f[4] for f in respuestas) == sum(f[7] for f in filas)
    # Las partes de un concepto llevan el mismo texto (las TA van sin cifras, DS-08).
    textos = {f[7] for f in respuestas if f[0] == "HUS0000570858"}
    assert len(textos) == 1 and "$" not in textos.pop()
    # CONTROL dice de dónde sale cada parte, y el dump guarda el concepto del DGH.
    aviso = [f[6] for f in wb["CONTROL"].iter_rows(min_row=2, values_only=True)][1]
    assert aviso.startswith("Parte 2 de 2 del concepto #1 del DGH (TA5701, $23.052)")
    d = [x for x in dump if x["factura"] == "HUS0000573903"]
    assert [(x["num"], x["concepto_dgh"], x["valor"]) for x in d[:3]] == [
        (1, 1, 296092),
        (2, 1, 296092),
        (3, 2, 27901),
    ]
    assert d[0]["obs"] == d[1]["obs"] and "_x000D_" not in d[0]["obs"]
    assert "REPARTIDAS: 5 conceptos del DGH en 16 objeciones de 5 facturas" in stdout


def test_lo_que_no_suma_va_entero_y_avisa(tmp_path):
    obs = _juntas(COPIA_ANGIOPLASTIA, COPIA_ANGIOPLASTIA, COPIA_360105, COPIA_360105)
    wb, _dump, stdout = _correr_gen(
        tmp_path,
        [
            _fila("HUS0000574667", "TA5801", 2240721, obs, cups="360105"),
            _fila("HUS0000574667", "TA5801", 837991, obs, cups="360105"),
        ],
    )
    assert _grilla(wb, "HUS0000574667") == [(1, 2240721), (2, 837991)]
    avisos = [f[6] for f in wb["CONTROL"].iter_rows(min_row=2, values_only=True)]
    assert all("4 copias" in a and "OBJECION_NO_CUADRA" in a for a in avisos)
    assert "OJO: 2 conceptos traen varias copias" in stdout
    assert "REPARTIDAS" not in stdout


def test_la_cl_de_las_medicas_tambien_se_reparte_y_corre_las_siguientes(tmp_path):
    wb, _dump, _stdout = _correr_gen(
        tmp_path,
        [
            _fila(
                "HUS0000574667", "TA0101", 1484511, _TA0101 + "SE GLOSA MVC$1484511", tipo="Mixta"
            ),
            _fila(
                "HUS0000574667",
                "CL0101",
                1279443,
                _juntas(COPIA_EGRESO, COPIA_OPORTUNIDAD),
                tipo="Mixta",
            ),
            _fila("HUS0000574667", "TA0101", 195867, _TA0101 + "SE GLOSA MVC$195867", tipo="Mixta"),
        ],
    )
    # Las CL de las médicas no las responde el robot, pero ocupan su lugar en la grilla.
    medicas = list(wb["PARA GESTION MEDICA"].iter_rows(min_row=2, values_only=True))
    assert [(f[1], f[4]) for f in medicas] == [(2, 426481), (3, 852962)]
    assert "DIA DE EGRESO" in medicas[0][5] and "OPORTUNIDAD" in medicas[1][5]
    assert _grilla(wb, "HUS0000574667") == [(1, 1484511), (4, 195867)]


def test_sin_copias_el_excel_sale_igual_que_antes(tmp_path):
    wb, dump, stdout = _correr_gen(
        tmp_path,
        [
            _fila("HUS0000500001", "TA0101", 27901, _TA0101 + f"SE GLOSA MVC. {_VIGENTE}$27901"),
            _fila("HUS0000500001", "TA0201", 21873, _TA0201 + f"SE GLOSA MVC. {_VIGENTE}$21873"),
        ],
    )
    assert _grilla(wb, "HUS0000500001") == [(1, 27901), (2, 21873)]
    assert not any(f[6] for f in wb["CONTROL"].iter_rows(min_row=2, values_only=True))
    assert [x["concepto_dgh"] for x in dump] == [1, 2]
    assert "REPARTIDAS" not in stdout and "OJO" not in stdout
