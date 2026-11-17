"""La entrada única revisa el libro de Cartera (06-11-2026, app/services/entrada_unica.py).

El libro de estas pruebas se arma aquí, con la misma forma del real
(GLOSAS_Y_DEVOLUCIONES: INICIAL con un título encima, RATIFICADA, DEVOLUCIONES,
I y D con los encabezados del export de DGH), y sin ningún dato de pacientes.
Las cifras de la regla de vencimiento salen de los dos libros reales del 20-10 y
del 26-10: Cartera pone la recepción + 13 días hábiles.
"""

from __future__ import annotations

from datetime import date, datetime
from io import BytesIO

import pytest
from openpyxl import Workbook

from app.services.entrada_unica import REGLAS, TIPO_DESCONOCIDO, TIPO_LIBRO_CARTERA, analizar_libro

HOY = date(2026, 11, 6)  # viernes
CAB_INICIAL = [
    "GESTOR",
    "FECHA DE ENTREGA",
    "FECHA RADICACION",
    "FECHA DOCUMENTO DGH",
    "FECHA RECEPCION",
    "ENTIDAD",
    "FACTURA",
    "CONSECUTIVO DGH",
    "VALOR GLOSA",
    "VENCE",
    "DEVOLUCION \nS/N",
    "RADICADO",
    "OBSERVACION TECNICO",
    "TIPO GLOSA",
]
CAB_DGH = [
    "EstadoCxCObjecion",
    "TipoObjecionTramite",
    "FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad",
    "FacturaCartera.Factura",
    "Consecutivo",
    "FacturaCartera.Valor",
    "ValorObjecion",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.Oid",
    "ListadoConceptos.ValorObjecion",
    "ListadoConceptos.Observaciones",
]
MUTUAL = "U220251 - MUTUAL SER EPS"
COOSALUD = "C240031 - COOSALUD ENTIDAD PROMOTORA DE SALUD S.A. SUBSIDIADO"


def _fila_inicial(
    factura, consecutivo, valor, vence, recepcion=datetime(2026, 10, 20), entidad=MUTUAL
):
    return [
        "GESTOR 1",
        None,
        None,
        recepcion,
        recepcion,
        entidad,
        factura,
        consecutivo,
        valor,
        vence,
        "N",
        None,
        None,
        "Administrativo",
    ]


def _concepto(
    factura,
    consecutivo,
    codigo,
    oid,
    valor,
    facturado,
    obs="La tarifa facturada no corresponde",
    entidad="MUTUAL SER EPS",
):
    # ValorObjecion en 0, como viene en el export real.
    return [
        "Confirmado",
        "Administrativo",
        entidad,
        factura,
        consecutivo,
        facturado,
        0,
        codigo,
        oid,
        valor,
        obs,
    ]


def _libro(inicial=(), conceptos=(), ratificada=(), devoluciones=0, extra_hojas=()):
    wb = Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    if inicial is not None:
        ws.append(["ENTREGA GLOSA INICIAL"])  # el título encima del encabezado, como en el real
        ws.append(CAB_INICIAL)
        for f in inicial:
            ws.append(f)
    if ratificada:
        r = wb.create_sheet("RATIFICADA")
        r.append(["ENTREGA GLOSA RATIFICADA"])
        r.append(
            [
                "RESPONSABLE",
                "FECHA ENTREGA",
                "FECHA DE DOCUMENTO (DGH)",
                "FECHA NOTIFICACION OBJECIÓN",
                "EMPRESA",
                "NUMERO DE FACTURA",
                "CONSECUTIVO DGH",
                "VALOR GLOSA",
                "FECHA VENCIMIENTO",
            ]
        )
        for f in ratificada:
            r.append(f)
    if devoluciones:
        d = wb.create_sheet("DEVOLUCIONES")
        d.append(
            [
                "RESPONSABLE",
                "FECHA ENTREGA",
                "FECHA DE RADICACION",
                "EMPRESA",
                "NUMERO DE FACTURA",
                "CONSECUTIVO DGH",
                "VALOR FACTURA",
                "FECHA DE VENCIMIENTO",
            ]
        )
        for n in range(devoluciones):
            d.append(
                [
                    "X",
                    None,
                    None,
                    MUTUAL,
                    f"HUS00009{n:05d}",
                    900000 + n,
                    1000,
                    datetime(2026, 11, 20),
                ]
            )
        dd = wb.create_sheet("D")
        dd.append(CAB_DGH)
        for n in range(devoluciones):
            dd.append(_concepto(f"HUS00009{n:05d}", 900000 + n, "DE1601", f"D{n}", 1000, 1000))
    if conceptos:
        i = wb.create_sheet("I")
        i.append(CAB_DGH)
        for c in conceptos:
            i.append(c)
    for nombre, filas in extra_hojas:
        h = wb.create_sheet(nombre)
        for f in filas:
            h.append(f)
    salida = BytesIO()
    wb.save(salida)
    return salida.getvalue()


def _reglas(a):
    from collections import Counter

    return Counter(h.regla for h in a.hallazgos)


# ── Reconocer el libro ─────────────────────────────────────────────────


def test_reconoce_las_hojas_del_libro_por_sus_encabezados():
    libro = _libro(
        inicial=[_fila_inicial("HUS0000000001", 100, 50000, datetime(2026, 11, 25))],
        conceptos=[_concepto("HUS0000000001", 100, "TA0201", "A1", 50000, 200000)],
        devoluciones=2,
    )
    a = analizar_libro(libro, hoy=HOY)
    assert a.tipo_archivo == TIPO_LIBRO_CARTERA
    tipos = {h["nombre"]: h["tipo"] for h in a.hojas}
    assert tipos["INICIAL"] == "LISTA DE CARTERA (INICIAL)"
    assert tipos["I"] == "CONCEPTOS DE DGH"
    assert tipos["DEVOLUCIONES"] == "DEVOLUCIONES"
    assert tipos["D"] == "CONCEPTOS DE DEVOLUCIÓN"
    assert a.resumen["glosas_en_la_lista"] == 1
    assert a.resumen["conceptos_de_dgh"] == 1
    assert a.resumen["valor_en_la_lista"] == 50000
    assert not a.falta
    # Las devoluciones se cuentan y se dice que esta entrada no las revisa.
    assert any("devolución" in x for x in a.avisos)


def test_un_archivo_que_no_es_excel_lo_dice_y_no_revienta():
    a = analizar_libro(b"esto no es un excel", hoy=HOY)
    assert a.tipo_archivo == TIPO_DESCONOCIDO
    assert a.falta and "no se pudo leer" in a.falta[0]["porque"]
    assert not a.hallazgos


def test_un_libro_sin_hojas_conocidas_pide_el_libro_de_cartera():
    libro = _libro(inicial=None, extra_hojas=[("HOJA", [["A", "B"], [1, 2]])])
    a = analizar_libro(libro, hoy=HOY)
    assert a.tipo_archivo == TIPO_DESCONOCIDO
    assert a.falta[0]["dato"] == "El libro GLOSAS_Y_DEVOLUCIONES de Cartera"
    assert "porque" in a.falta[0]


def test_sin_la_hoja_i_pide_solo_ese_dato_y_dice_por_que():
    libro = _libro(inicial=[_fila_inicial("HUS0000000001", 100, 50000, datetime(2026, 11, 25))])
    a = analizar_libro(libro, hoy=HOY)
    assert a.tipo_archivo == TIPO_LIBRO_CARTERA
    assert [f["dato"] for f in a.falta] == ["La hoja I (el export de SEGUIMIENTO de DGH)"]
    assert "MASIVO" in a.falta[0]["porque"]
    corrieron = {r["id"]: r["corrio"] for r in a.reglas_aplicadas}
    assert corrieron["VENCIDA"] is True
    assert corrieron["VALOR_NO_CUADRA"] is False  # sin conceptos, el cruce no corrió
    assert corrieron["GLOSA_TOTAL"] is False


# ── Plazos ─────────────────────────────────────────────────────────────


def test_vencidas_hoy_y_criticas_con_la_regla_unica():
    """10-11-2026 (PN-22 y PN-24): 15 días hábiles desde la recepción, como
    Vencimientos. Antes se contaba con la columna VENCE de Cartera (13 días
    hábiles): el mismo libro daba 66 vencidas aquí y 22 en Vencimientos.

    Hoy es viernes 06-11; el lunes 02-11 fue festivo. El VENCE de cada fila es
    el que pondría Cartera (13 días hábiles), y no manda."""
    libro = _libro(
        inicial=[
            # Recibida el 14-10: el día 15 fue ayer.
            _fila_inicial(
                "HUS0000000001", 101, 1000, datetime(2026, 11, 3), recepcion=datetime(2026, 10, 14)
            ),
            # Recibida el 15-10: hoy es el día 15.
            _fila_inicial(
                "HUS0000000002", 102, 1000, datetime(2026, 11, 4), recepcion=datetime(2026, 10, 15)
            ),
            # Recibida el 19-10: quedan 2. Para Cartera vencía hoy.
            _fila_inicial(
                "HUS0000000003", 103, 1000, datetime(2026, 11, 6), recepcion=datetime(2026, 10, 19)
            ),
            # Recibida el 05-11: quedan 14.
            _fila_inicial(
                "HUS0000000004", 104, 1000, datetime(2026, 11, 25), recepcion=datetime(2026, 11, 5)
            ),
        ],
    )
    a = analizar_libro(libro, hoy=HOY)
    r = _reglas(a)
    assert r["VENCIDA"] == 1 and r["VENCE_HOY"] == 1 and r["POR_VENCER"] == 1
    venc = a.resumen["vencimientos"]
    assert venc == {"vencidas": 1, "vencen_hoy": 1, "por_vencer": 1, "en_plazo": 1}
    vencida = next(h for h in a.hallazgos if h.regla == "VENCIDA")
    assert vencida.factura == "HUS0000000001"
    assert "hace 1 día(s) hábil(es)" in vencida.detalle
    assert "hoja INICIAL, fila 3" in vencida.evidencia  # fila del Excel, con el título encima
    assert "recibida el 14/10/2026" in vencida.evidencia
    assert "VENCE de Cartera 03/11/2026" in vencida.evidencia
    critica = next(h for h in a.hallazgos if h.regla == "POR_VENCER")
    assert critica.factura == "HUS0000000003" and "Quedan 2" in critica.detalle


def test_sin_fecha_de_recepcion_se_cuenta_con_el_vence_de_cartera():
    libro = _libro(
        inicial=[
            _fila_inicial("HUS0000000001", 101, 1000, datetime(2026, 10, 29), recepcion=None),
        ]
    )
    a = analizar_libro(libro, hoy=HOY)
    vencida = next(h for h in a.hallazgos if h.regla == "VENCIDA")
    assert "se contó con el VENCE de Cartera" in vencida.evidencia


def test_lo_ya_trabajado_en_el_motor_no_sale_como_vencido():
    libro = _libro(inicial=[_fila_inicial("HUS0000000001", 101, 1000, datetime(2026, 10, 29))])
    vistos = []

    def trabajadas(pares):
        vistos.extend(pares)
        return {("HUS0000000001", "101")}

    a = analizar_libro(libro, hoy=HOY, trabajadas=trabajadas)
    assert vistos == [("HUS0000000001", "101")]
    assert "VENCIDA" not in _reglas(a)
    assert a.resumen["vencimientos"]["trabajadas_en_el_motor"] == 1


def test_sin_la_bandeja_lo_dice_en_los_avisos():
    a = analizar_libro(
        _libro(inicial=[_fila_inicial("HUS0000000001", 1, 1, datetime(2026, 11, 30))]), hoy=HOY
    )
    assert any("No se consultó la bandeja" in x for x in a.avisos)


def test_el_vencimiento_que_se_sale_de_la_regla_del_libro():
    # Diez filas con la misma cuenta (recepción 20-10 y VENCE 06-11: 12 días
    # hábiles para el motor, que salta el festivo del 02-11) y una con 7 (29-10).
    # La regla es la cuenta más común del libro, sea la que sea.
    filas = [
        _fila_inicial(f"HUS00000001{n:02d}", 200 + n, 1000, datetime(2026, 11, 6))
        for n in range(10)
    ]
    filas.append(_fila_inicial("HUS0000000999", 299, 1000, datetime(2026, 10, 29)))
    a = analizar_libro(_libro(inicial=filas), hoy=date(2026, 10, 21))
    fuera = [h for h in a.hallazgos if h.regla == "VENCE_FUERA_DE_REGLA"]
    assert [h.factura for h in fuera] == ["HUS0000000999"]
    regla = a.resumen["regla_de_vencimiento_del_libro"]["INICIAL"]
    assert regla["filas"] == 10 and regla["de"] == 11
    assert f"hay {regla['dias_habiles']}" in fuera[0].detalle


def test_con_menos_de_diez_filas_no_se_inventa_una_regla():
    filas = [
        _fila_inicial(f"HUS00000001{n:02d}", 200 + n, 1000, datetime(2026, 11, 6)) for n in range(5)
    ]
    filas.append(_fila_inicial("HUS0000000999", 299, 1000, datetime(2026, 10, 29)))
    a = analizar_libro(_libro(inicial=filas), hoy=date(2026, 10, 21))
    assert "VENCE_FUERA_DE_REGLA" not in _reglas(a)
    assert a.resumen["regla_de_vencimiento_del_libro"] == {}


# ── El cruce de la lista con DGH ───────────────────────────────────────


def test_el_valor_de_la_lista_contra_la_suma_de_los_conceptos():
    libro = _libro(
        inicial=[
            _fila_inicial("HUS0000000001", 101, 3367900, datetime(2026, 11, 30)),
            _fila_inicial("HUS0000000002", 102, 5000, datetime(2026, 11, 30)),
        ],
        conceptos=[
            _concepto("HUS0000000001", 101, "AU0201", "A1", 1300100, 9000000),
            _concepto("HUS0000000001", 101, "TA2901", "A2", 1161714, 9000000),
            _concepto("HUS0000000002", 102, "TA0201", "B1", 5000, 9000),
        ],
    )
    a = analizar_libro(libro, hoy=HOY)
    no_cuadra = [h for h in a.hallazgos if h.regla == "VALOR_NO_CUADRA"]
    assert [h.factura for h in no_cuadra] == ["HUS0000000001"]
    assert "$ 3.367.900" in no_cuadra[0].detalle and "$ 2.461.814" in no_cuadra[0].detalle
    assert "diferencia $ 906.086" in no_cuadra[0].detalle


def test_una_glosa_de_la_lista_sin_conceptos_y_conceptos_sin_lista():
    libro = _libro(
        inicial=[_fila_inicial("HUS0000000001", 101, 1000, datetime(2026, 11, 30))],
        conceptos=[_concepto("HUS0000000009", 909, "TA0201", "Z1", 700, 9000)],
    )
    r = _reglas(analizar_libro(libro, hoy=HOY))
    assert r["SIN_CONCEPTOS_DGH"] == 1
    assert r["CONCEPTOS_SIN_LISTA"] == 1


def test_el_concepto_lleva_la_entidad_de_la_lista():
    libro = _libro(
        inicial=[
            _fila_inicial("HUS0000000001", 101, 9000, datetime(2026, 11, 30), entidad=COOSALUD)
        ],
        conceptos=[
            _concepto(
                "HUS0000000001", 101, "TA0201", "A1", 9000, 9000, entidad="OTRO NOMBRE EN DGH"
            )
        ],
    )
    a = analizar_libro(libro, hoy=HOY)
    total = next(h for h in a.hallazgos if h.regla == "GLOSA_TOTAL")
    assert total.entidad == "COOSALUD"


# ── Concepto por concepto ──────────────────────────────────────────────


def test_las_reglas_de_cada_concepto():
    libro = _libro(
        inicial=[
            _fila_inicial("HUS0000000001", 101, 20000, datetime(2026, 11, 30)),
            _fila_inicial("HUS0000000002", 102, 12000, datetime(2026, 11, 30)),
            _fila_inicial("HUS0000000003", 103, 0, datetime(2026, 11, 30)),
        ],
        conceptos=[
            # La 513550 de MUTUAL: FA1305 con «no se encuentra habilitado».
            _concepto(
                "HUS0000000001",
                101,
                "FA1305",
                "A1",
                10000,
                20000,
                obs="El servicio facturado 890701 no se encuentra habilitado",
            ),
            _concepto(
                "HUS0000000001",
                101,
                "FA1305",
                "A2",
                10000,
                20000,
                obs="El servicio facturado 890602 no se encuentra habilitado",
            ),
            # Objetado mayor que lo facturado, con un código que no existe.
            _concepto("HUS0000000002", 102, "ZZ9999", "B1", 7000, 10000),
            _concepto("HUS0000000002", 102, "", "B2", 5000, 10000),
            # Valor en cero y el mismo concepto dos veces.
            _concepto("HUS0000000003", 103, "TA0201", "C1", 0, 10000),
            _concepto("HUS0000000003", 103, "TA0201", "C1", 0, 10000),
        ],
    )
    a = analizar_libro(libro, hoy=HOY)
    r = _reglas(a)
    assert r["CAUSAL_NO_CONCUERDA"] == 2
    assert r["GLOSA_TOTAL"] == 1  # la 0001: 20.000 de 20.000
    assert r["OBJETADO_MAYOR"] == 1  # la 0002: 12.000 de 10.000
    assert r["CODIGO_FUERA_DE_CATALOGO"] == 1
    assert r["SIN_CODIGO"] == 1
    assert r["VALOR_CERO"] == 2
    assert r["OID_REPETIDO"] == 1
    causal = next(h for h in a.hallazgos if h.regla == "CAUSAL_NO_CONCUERDA")
    assert "REPS" in causal.detalle and "habilitado" in causal.detalle
    assert causal.evidencia.startswith("hoja I, fila ")


def test_cada_hallazgo_es_de_una_regla_conocida_y_tiene_evidencia():
    libro = _libro(
        inicial=[_fila_inicial("HUS0000000001", 101, 1000, datetime(2026, 10, 29))],
        conceptos=[_concepto("HUS0000000001", 101, "TA0201", "A1", 900, 5000)],
    )
    a = analizar_libro(libro, hoy=HOY)
    assert a.hallazgos
    for h in a.hallazgos:
        assert h.regla in REGLAS
        assert h.evidencia


def test_una_fila_incompleta_se_dice():
    fila = _fila_inicial("HUS0000000001", None, 1000, None, entidad=None)
    r = _reglas(analizar_libro(_libro(inicial=[fila]), hoy=HOY))
    assert r["FILA_INCOMPLETA"] == 1


def test_es_determinista():
    libro = _libro(
        inicial=[_fila_inicial("HUS0000000001", 101, 1000, datetime(2026, 10, 29))],
        conceptos=[
            _concepto(
                "HUS0000000001", 101, "FA1305", "A1", 1000, 1000, obs="no se encuentra habilitado"
            )
        ],
    )
    uno = analizar_libro(libro, hoy=HOY).como_dict()
    dos = analizar_libro(libro, hoy=HOY).como_dict()
    assert uno == dos


# ── El canal de cada entidad ───────────────────────────────────────────


def test_mutual_sale_con_su_robot_y_los_pasos_piden_autorizacion():
    a = analizar_libro(
        _libro(inicial=[_fila_inicial("HUS0000000001", 101, 1000, datetime(2026, 11, 30))]), hoy=HOY
    )
    e = a.entidades[0]
    assert e["entidad"] == "MUTUAL SER EPS"
    assert e["canal"]["bot"] == "mutual-responder"
    assert e["canal"]["por_confirmar"] is False
    niveles = {p["paso"]: p["nivel"] for p in e["pasos"]}
    assert niveles["Revisar el libro"] == "HECHO"
    # Cargar, responder y el GI no corren sin una persona (nivel 3).
    assert niveles["Cargar las glosas a la bandeja"] == "AUTORIZACION"
    assert niveles["Responder a la entidad"] == "AUTORIZACION"
    assert niveles["Oficio GI"] == "AUTORIZACION"


def _canal_de_una(entidad):
    a = analizar_libro(
        _libro(
            inicial=[
                _fila_inicial("HUS0000000001", 101, 1000, datetime(2026, 11, 30), entidad=entidad)
            ]
        ),
        hoy=HOY,
    )
    return a, a.entidades[0]


def test_mundial_soat_ya_no_cae_en_la_ficha_de_axa():
    """06-11-2026: «MUNDIAL SOAT empata en la ficha con AXA COLPATRIA SOAT», y
    quedaba por confirmar con la ficha de AXA. 17-11-2026, con las 15 facturas
    reales: «SOAT» es del plan, no de la entidad. Sale la ficha de MUNDIAL."""
    a, e = _canal_de_una("R230251 - COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT")
    assert e["canal"]["ficha"] == "COMPAÑIA MUNDIAL DE SEGUROS S.A."
    assert e["canal"]["por_confirmar"] is False
    assert not [h for h in a.hallazgos if h.regla == "FICHA_AMBIGUA"]


def test_cuando_la_ficha_empata_no_adivina_el_canal():
    """Hay dos fichas que se llaman CAJACOPI, con NIT distinto (la caja y la
    EPS). Sin el NIT del pagador no se sabe cuál es: el canal queda por
    confirmar y va al buzón, para que una persona lo aclare en la ficha."""
    a, e = _canal_de_una("R230251 - CAJA DE COMPENSACION FAMILIAR CAJACOPI ATLANTICO")
    assert e["canal"]["por_confirmar"] is True
    assert sorted(e["canal"]["candidatas"]) == [
        "CAJA DE COMPENSACION FAMILIAR CAJACOPI",
        "CAJACOPI EPS S.A.S.",
    ]
    ambigua = [h for h in a.hallazgos if h.regla == "FICHA_AMBIGUA"]
    assert len(ambigua) == 1 and "no se distingue entre" in ambigua[0].detalle
    assert "no trae el NIT" in ambigua[0].evidencia
    # 17-11-2026: ya no es «El motor (código)». La búsqueda va por el NIT; lo que
    # queda lo arregla Cartera en la ficha.
    assert REGLAS["FICHA_AMBIGUA"].categoria == "HUMANA"
    paso = next(p for p in e["pasos"] if p["paso"] == "Responder a la entidad")
    assert "Confirme" in paso["como"] and "CAJACOPI" in paso["como"]


@pytest.mark.parametrize("regla", sorted(REGLAS))
def test_cada_regla_dice_quien_la_arregla_y_que_hacer(regla):
    r = REGLAS[regla]
    assert r.categoria in ("ARCHIVO", "HUMANA", "CODIGO")
    assert r.gravedad in ("ALTA", "MEDIA", "BAJA")
    assert len(r.recomendacion) > 20 and len(r.titulo) <= 200
