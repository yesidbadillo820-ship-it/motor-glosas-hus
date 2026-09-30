"""Pruebas del semáforo del trámite de glosas en SIIFA.

Lo que se cuida acá es la etapa 4: cuando la EPS reitera, al hospital le
quedan SIETE días hábiles para subsanar. Si esta herramienta clasifica mal
una glosa reiterada —o la da por ganada— el plazo se vence sin que nadie se
entere y la glosa queda en firme.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import siifa_estado_tramite as et  # noqa: E402


def _fila(**kw):
    base = {
        "id_seguimiento_factura_glosa": 1,
        "numero_factura": "HUS465198",
        "tipo_seguimiento": "GLOSA",
        "razon_social_eps": "SANITAS",
        "valor_glosa": 1_396_804,
        "codigo_glosa": "TA0801",
        "tiene_respuesta": "SI",
        "codigo_respuesta": "RE9901",
        "fecha_formulacion": "2026-01-29",
        "fecha_respuesta": "2026-08-05T14:07:00",
        "codigo_reiteracion": "",
        "descripcion_reiteracion": "",
        "codigo_reiteracion_respuesta": "",
    }
    base.update(kw)
    return base


def test_sin_responder_le_toca_al_hospital():
    f = _fila(tiene_respuesta="NO")

    assert et.clasificar(f) == et.SIN_RESPONDER
    assert et.LE_TOCA[et.SIN_RESPONDER] == "HOSPITAL"


def test_respondida_sin_decision_espera_a_la_eps():
    assert et.clasificar(_fila()) == et.ESPERANDO_EPS
    assert et.LE_TOCA[et.ESPERANDO_EPS] == "EPS"


def test_glosa_levantada_es_ganada():
    f = _fila(codigo_reiteracion="GTL002", descripcion_reiteracion="Glosa totalmente levantada")

    assert et.clasificar(f) == et.LEVANTADA


def test_glosa_reiterada_le_devuelve_la_pelota_al_hospital():
    """El caso crítico: 7 días hábiles para subsanar y nadie avisa."""
    f = _fila(codigo_reiteracion="GRE003", descripcion_reiteracion="Glosa Reiterada")

    assert et.clasificar(f) == et.POR_SUBSANAR
    assert et.LE_TOCA[et.POR_SUBSANAR] == "HOSPITAL"


def test_devolucion_reiterada_no_tiene_etapa_de_subsanacion():
    """Confirmado con el Manual de Interoperabilidad del Módulo 3 v1.0.2 y la
    API v1.0.6 (14-09-2026): para devoluciones NO existe ReiteracionRespuesta,
    y el art. 6 de la Res. 2284/2023 termina el trámite en la reiteración.
    Meterla en la etapa 4 inventaba un plazo de 7 días que no existe."""
    f = _fila(
        tipo_seguimiento="DEVOLUCION",
        codigo_reiteracion="DRE003",
        descripcion_reiteracion="Devolución Reiterada",
    )

    assert et.clasificar(f) == et.DEV_REITERADA
    assert "fuera de SIIFA" in et.LE_TOCA[et.DEV_REITERADA]


def test_la_devolucion_reiterada_dice_que_sigue_y_sin_reloj():
    f = _fila(
        tipo_seguimiento="DEVOLUCION",
        codigo_reiteracion="DRE003",
        descripcion_reiteracion="Devolución Reiterada",
        fecha_respuesta="2026-07-01T10:00:00",
    )

    ev = et.evaluar([f], date(2026, 9, 14))[0]

    assert "refacturar" in ev["situacion"]
    assert "VENCIDA" not in ev["situacion"]


def test_la_devolucion_sin_responder_corre_con_5_dias_no_15():
    """Art. 6.2: el prestador tiene 5 días hábiles para responder una
    devolución — no los 15 de una glosa. Con el plazo de glosa, una
    devolución a 10 días se mostraba tranquila cuando ya estaba vencida."""
    f = _fila(
        tipo_seguimiento="DEVOLUCION",
        tiene_respuesta="NO",
        fecha_formulacion="2026-09-01T08:00:00",
    )

    ev = et.evaluar([f], date(2026, 9, 12))[0]  # 9 hábiles después

    assert ev["situacion"].startswith("VENCIDA")


def test_la_eps_que_calla_una_devolucion_la_vuelve_injustificada():
    """Art. 6.3: si la EPS no notifica la reiteración en sus 5 días, la
    devolución se entiende injustificada. Es una victoria, no simple mora —
    siempre que el hospital haya respondido a tiempo y sin aceptarla—."""
    f = _fila(
        tipo_seguimiento="DEVOLUCION",
        codigo_respuesta="RE9601",
        fecha_formulacion="2026-08-14T08:00:00",
        fecha_respuesta="2026-08-18T10:00:00",
    )

    ev = et.evaluar([f], date(2026, 9, 14))[0]

    assert ev["etapa"] == et.ESPERANDO_EPS
    assert "INJUSTIFICADA" in ev["situacion"]


def test_la_glosa_reiterada_sigue_en_su_etapa_4_de_siempre():
    f = _fila(codigo_reiteracion="GRE003", descripcion_reiteracion="Glosa Reiterada")

    assert et.clasificar(f) == et.POR_SUBSANAR


def test_una_glosa_levantada_a_medias_no_se_da_por_ganada():
    """Si la EPS levanta sólo una parte, el resto sigue vivo y hay que
    subsanarlo. Darla por ganada dejaría ese resto sin defensa."""
    f = _fila(codigo_reiteracion="GPL001", descripcion_reiteracion="Glosa parcialmente levantada")

    assert et.clasificar(f) == et.POR_SUBSANAR


def test_ya_subsanada_vuelve_a_esperar_a_la_eps():
    f = _fila(
        codigo_reiteracion="GRE003",
        descripcion_reiteracion="Glosa Reiterada",
        codigo_reiteracion_respuesta="RE9901",
    )

    assert et.clasificar(f) == et.SUBSANADA
    assert et.LE_TOCA[et.SUBSANADA] == "EPS"


def test_una_decision_sin_descripcion_no_se_toma_por_no_decidida():
    """Si SIIFA manda el código pero no el texto, hay decisión igual.

    Tratarla como «esperando a la EPS» escondería una reiteración: el plazo
    de subsanación correría sin que el informe lo mostrara.
    """
    f = _fila(codigo_reiteracion="GRE003", descripcion_reiteracion="")

    assert et.clasificar(f) == et.POR_SUBSANAR


def test_los_dias_habiles_no_cuentan_fines_de_semana():
    # jueves 6 a lunes 10 de agosto de 2026: viernes, lunes = 2 hábiles
    assert et.habiles(date(2026, 8, 6), date(2026, 8, 10)) == 2
    assert et.habiles(date(2026, 8, 6), date(2026, 8, 6)) == 0


def test_sumar_habiles_cae_en_dia_laboral():
    # viernes 7 + 1 hábil = lunes 10
    assert et.sumar_habiles(date(2026, 8, 7), 1) == date(2026, 8, 10)
    assert et.sumar_habiles(date(2026, 8, 7), 7).weekday() < 5


def test_la_reiterada_no_se_da_por_vencida_contando_desde_nuestra_respuesta():
    """Los 7 días del hospital corren desde la REITERACIÓN, y el informe no
    trae esa fecha. Contados desde la respuesta del hospital, una glosa
    respondida el 01-09 y reiterada el 29-09 —dentro de los 10 días de la
    EPS o no— salía «VENCIDA hace 14 días» y se daba por perdida cuando al
    hospital todavía le quedaba casi todo el plazo."""
    f = _fila(
        codigo_reiteracion="GRE003",
        descripcion_reiteracion="Glosa Reiterada",
        fecha_respuesta="2026-09-01T10:00:00",
    )

    ev = et.evaluar([f], date(2026, 9, 30))[0]

    assert ev["etapa"] == et.POR_SUBSANAR
    assert ev["le_toca_a"] == "HOSPITAL"
    assert not ev["situacion"].startswith("VENCIDA")
    assert ev["situacion"].startswith("Subsanar YA")
    assert ev["vence"] == ""


def test_dentro_del_plazo_dice_cuanto_queda():
    f = _fila(fecha_respuesta="2026-08-12T10:00:00")

    ev = et.evaluar([f], date(2026, 8, 13))[0]

    assert ev["etapa"] == et.ESPERANDO_EPS
    assert ev["situacion"] == "Quedan 9 día(s) hábil(es)"
    assert ev["vence"] == "2026-08-26"


def test_la_eps_tambien_se_vence():
    """Que la EPS incumpla su plazo es reclamable: tiene que verse."""
    f = _fila(fecha_respuesta="2026-06-01T10:00:00")

    ev = et.evaluar([f], date(2026, 8, 13))[0]

    assert ev["etapa"] == et.ESPERANDO_EPS
    assert ev["le_toca_a"] == "EPS"
    assert ev["situacion"].startswith("VENCIDA")


def test_una_subsanacion_recien_cargada_no_sale_vencida():
    """El plazo de la decisión final corre desde la SUBSANACIÓN, no desde la
    primera respuesta —y esa fecha no viene en el informe—.

    Contándolo mal, la subsanación cargada el 13-08 salía «VENCIDA» ese mismo
    día porque la respuesta original era del 5 de agosto. Una mora inventada
    de la EPS es un reclamo que no se puede sostener.
    """
    f = _fila(
        codigo_reiteracion="GRE003",
        descripcion_reiteracion="Glosa Reiterada",
        codigo_reiteracion_respuesta="RE9901",
        fecha_respuesta="2026-08-05T14:07:00",
    )

    ev = et.evaluar([f], date(2026, 8, 13))[0]

    assert ev["etapa"] == et.SUBSANADA
    assert not ev["situacion"].startswith("VENCIDA")
    assert "subsanación" in ev["situacion"]


def test_una_glosa_cerrada_no_tiene_plazo_corriendo():
    f = _fila(
        codigo_reiteracion="GTL002",
        descripcion_reiteracion="Glosa totalmente levantada",
    )

    ev = et.evaluar([f], date(2026, 8, 13))[0]

    assert ev["situacion"] == "Cerrada"
    assert ev["vence"] == ""


def test_sin_fecha_no_se_inventa_un_plazo():
    f = _fila(fecha_respuesta="")

    ev = et.evaluar([f], date(2026, 8, 13))[0]

    assert ev["situacion"] == "Sin fecha para calcular"


def test_el_resumen_va_en_el_orden_del_tramite():
    filas = [
        _fila(tiene_respuesta="NO"),
        _fila(codigo_reiteracion="GTL002", descripcion_reiteracion="Glosa totalmente levantada"),
        _fila(),
    ]

    orden = [e for e, *_ in et.resumen(et.evaluar(filas, date(2026, 8, 13)))]

    assert orden == [et.SIN_RESPONDER, et.ESPERANDO_EPS, et.LEVANTADA]


def test_el_resumen_cuenta_valores_y_vencidas():
    filas = [
        _fila(valor_glosa=1000, fecha_respuesta="2026-06-01T10:00:00"),
        _fila(valor_glosa=2000, fecha_respuesta="2026-08-12T10:00:00"),
    ]

    (_etapa, _toca, n, _f, valor, vencidas) = et.resumen(et.evaluar(filas, date(2026, 8, 13)))[0]

    assert (n, valor, vencidas) == (2, 3000, 1)


def test_las_devoluciones_no_inflan_el_valor_de_la_etapa():
    """Las 1.341 líneas de devolución daban $25.221 millones en la etapa 2,
    donde hay $310 millones. El semáforo usa la misma regla que el resto del
    repo: una devolución vale una vez por factura."""
    filas = [
        _fila(numero_factura="HUS479521", tipo_seguimiento="DEVOLUCION", valor_glosa=3_735_688)
        for _ in range(200)
    ]

    (_etapa, _toca, n, facturas, valor, _v) = et.resumen(et.evaluar(filas, date(2026, 8, 13)))[0]

    assert (n, facturas) == (200, 1)
    assert valor == 3_735_688


def test_el_valor_se_lee_con_el_lector_unico():
    filas = [_fila(valor_glosa="$1.396.804")]

    (*_, valor, _) = et.resumen(et.evaluar(filas, date(2026, 8, 13)))[0]

    assert valor == 1_396_804


def test_la_glosa_que_el_hospital_acepto_no_espera_a_la_eps():
    """RE9702 es el hospital ACEPTANDO la glosa: no hay nada que la EPS deba
    decidir. En «esperando a la EPS», a los 10 días el informe la acusaba de
    mora por una glosa que el hospital mismo dio por perdida."""
    f = _fila(codigo_respuesta="RE9702", fecha_respuesta="2026-06-01T10:00:00")

    ev = et.evaluar([f], date(2026, 9, 30))[0]

    assert ev["etapa"] == et.ACEPTADA_HOSPITAL
    assert ev["le_toca_a"] == "—"
    assert not ev["situacion"].startswith("VENCIDA")
    assert ev["vence"] == ""


def test_la_devolucion_que_el_hospital_acepto_no_se_vuelve_injustificada():
    """RE9701: el hospital aceptó la devolución. Decir que «se entiende
    INJUSTIFICADA» porque la EPS no reiteró era cantar una victoria sobre algo
    que el propio hospital reconoció."""
    f = _fila(
        tipo_seguimiento="DEVOLUCION",
        codigo_respuesta="RE9701",
        fecha_respuesta="2026-08-18T10:00:00",
    )

    ev = et.evaluar([f], date(2026, 9, 14))[0]

    assert ev["etapa"] == et.ACEPTADA_HOSPITAL
    assert "INJUSTIFICADA" not in ev["situacion"]


def test_las_respuestas_que_no_aceptan_siguen_esperando_a_la_eps():
    for codigo in ("RE9901", "RE9602", "RE9601", "RE9501", ""):
        assert et.clasificar(_fila(codigo_respuesta=codigo)) == et.ESPERANDO_EPS, codigo


def test_si_la_eps_ya_decidio_manda_su_decision():
    """El código del hospital sólo decide cuando la EPS no ha dicho nada: si
    SIIFA ya trae una decisión, esa es la evidencia."""
    f = _fila(
        codigo_respuesta="RE9702",
        codigo_reiteracion="GTL002",
        descripcion_reiteracion="Glosa totalmente levantada",
    )

    assert et.clasificar(f) == et.LEVANTADA


def test_las_aceptadas_van_despues_de_las_que_esperan_a_la_eps():
    filas = [_fila(codigo_respuesta="RE9702"), _fila(), _fila(tiene_respuesta="NO")]

    orden = [e for e, *_ in et.resumen(et.evaluar(filas, date(2026, 9, 30)))]

    assert orden == [et.SIN_RESPONDER, et.ESPERANDO_EPS, et.ACEPTADA_HOSPITAL]


def test_una_devolucion_respondida_tarde_no_se_da_por_ganada():
    """Art. 6.2: el hospital tiene 5 días; si no responde a tiempo, calló y
    aceptó. Cantar el 6.3 sobre una respuesta tardía era una victoria que la
    norma no respalda, y además la metía en «la EPS en mora»."""
    f = _fila(
        tipo_seguimiento="DEVOLUCION",
        codigo_respuesta="RE9601",
        fecha_formulacion="2026-08-03T08:00:00",
        fecha_respuesta="2026-09-01T10:00:00",
    )

    ev = et.evaluar([f], date(2026, 9, 30))[0]

    assert "INJUSTIFICADA" not in ev["situacion"]
    assert not ev["situacion"].startswith("VENCIDA")
    assert "fuera de los 5 días" in ev["situacion"]


def test_con_re9501_lo_que_cuenta_es_que_la_eps_devolvio_tarde():
    f = _fila(
        tipo_seguimiento="DEVOLUCION",
        codigo_respuesta="RE9501",
        fecha_formulacion="2026-08-03T08:00:00",
        fecha_respuesta="2026-09-01T10:00:00",
    )

    ev = et.evaluar([f], date(2026, 9, 30))[0]

    assert "INJUSTIFICADA" in ev["situacion"]


def test_una_devolucion_respondida_con_codigo_de_glosa_se_revisa():
    """Las 170 líneas de la HUS475438 se subieron con RE9901 por la puerta de
    glosas. Con un código que no es de devolución no se canta el 6.3."""
    f = _fila(
        tipo_seguimiento="DEVOLUCION",
        codigo_respuesta="RE9901",
        fecha_formulacion="2026-08-14T08:00:00",
        fecha_respuesta="2026-08-18T10:00:00",
    )

    ev = et.evaluar([f], date(2026, 9, 30))[0]

    assert "INJUSTIFICADA" not in ev["situacion"]
    assert "revisar en el portal" in ev["situacion"]


def test_gtl002_sin_texto_es_levantada():
    """Sin la descripción, un GTL002 caía en «reiterada — falta subsanar»."""
    f = _fila(codigo_reiteracion="GTL002", descripcion_reiteracion="")

    assert et.clasificar(f) == et.LEVANTADA


def test_una_subsanacion_que_acepta_tambien_queda_cerrada():
    f = _fila(
        codigo_reiteracion="GRE003",
        descripcion_reiteracion="Glosa Reiterada",
        codigo_reiteracion_respuesta="RE9702",
    )

    assert et.clasificar(f) == et.ACEPTADA_HOSPITAL


def test_una_glosa_con_fecha_futura_no_es_un_plazo_corriendo():
    """SANITAS invirtió día y mes en 748 glosas de Socorro (09-10 y 09-11).
    SIIFA no deja responderlas antes: decir «Quedan 15 días» escondía que el
    error es de la EPS."""
    f = _fila(tiene_respuesta="NO", fecha_formulacion="2026-11-09T00:00:00")

    ev = et.evaluar([f], date(2026, 9, 30))[0]

    assert ev["etapa"] == et.SIN_RESPONDER
    assert "fecha futura" in ev["situacion"]
    assert "09/11/2026" in ev["situacion"]
    assert ev["vence"] == ""


def test_la_devolucion_reiterada_esta_en_lo_que_le_toca_al_hospital(tmp_path):
    """El 13-08 lo único pendiente del hospital eran 4 devoluciones reiteradas
    de SANITAS: comparar con «HOSPITAL» a secas las dejaba fuera de la lista."""
    from openpyxl import load_workbook

    f = _fila(
        tipo_seguimiento="DEVOLUCION",
        codigo_reiteracion="DRE003",
        descripcion_reiteracion="Devolución Reiterada",
    )
    ev = et.evaluar([f], date(2026, 9, 30))

    assert et.le_toca_al_hospital(ev[0])
    ruta = tmp_path / "estado.xlsx"
    et.escribir_xlsx(ev, ruta)
    assert "ACCION_HOSPITAL" in load_workbook(ruta).sheetnames


def test_el_total_del_resumen_cuenta_cada_devolucion_una_vez(tmp_path):
    """Una devolución con líneas en dos etapas sale entera en cada renglón:
    sumar la columna daba el doble. El TOTAL va calculado aparte."""
    from openpyxl import load_workbook

    filas = [
        _fila(numero_factura="DHMB1", tipo_seguimiento="DEVOLUCION", valor_glosa=10_000_000),
        _fila(
            numero_factura="DHMB1",
            tipo_seguimiento="DEVOLUCION",
            valor_glosa=10_000_000,
            tiene_respuesta="NO",
        ),
    ]
    ruta = tmp_path / "estado.xlsx"
    et.escribir_xlsx(et.evaluar(filas, date(2026, 9, 30)), ruta)

    ws = load_workbook(ruta)["RESUMEN"]
    ultima = [c.value for c in ws[ws.max_row]]
    assert ultima[0].startswith("TOTAL")
    assert ultima[4] == 10_000_000


def _devolucion_reiterada_grande(renglones=300):
    return [
        _fila(
            numero_factura="FE1",
            tipo_seguimiento="DEVOLUCION",
            valor_glosa=50_000_000,
            codigo_respuesta="RE9601",
            codigo_reiteracion="DRE003",
            descripcion_reiteracion="Devolución reiterada",
        )
        for _ in range(renglones)
    ]


def test_una_devolucion_de_muchos_renglones_no_tapa_la_glosa_que_vence(capsys):
    """SIIFA repite el valor de la factura en cada renglón de una devolución.
    Ordenada sólo por valor, la misma devolución llenaba las 25 filas de la
    pantalla y la glosa que vencía mañana quedaba en «... y 316 más»."""
    urgente = _fila(
        numero_factura="FS1",
        valor_glosa=9_000_000,
        tiene_respuesta="NO",
        fecha_formulacion="2026-09-10T08:00:00",
    )
    filas = _devolucion_reiterada_grande() + [urgente]

    et.mostrar(et.evaluar(filas, date(2026, 9, 30)), date(2026, 9, 30))

    pantalla = capsys.readouterr().out
    assert "1 devolución(es) reiterada(s) (300 renglones)" in pantalla
    lista = pantalla.split("Situación", 1)[1]
    assert "FS1" in lista
    assert lista.index("FS1") < lista.index("FE1")


def test_la_hoja_de_accion_va_por_urgencia(tmp_path):
    from openpyxl import load_workbook

    urgente = _fila(
        numero_factura="FS1",
        valor_glosa=9_000_000,
        tiene_respuesta="NO",
        fecha_formulacion="2026-09-10T08:00:00",
    )
    ruta = tmp_path / "estado.xlsx"
    et.escribir_xlsx(
        et.evaluar(_devolucion_reiterada_grande(5) + [urgente], date(2026, 9, 30)), ruta
    )

    ws = load_workbook(ruta)["ACCION_HOSPITAL"]
    col = [c.value for c in ws[1]].index("numero_factura")
    assert ws.cell(row=2, column=col + 1).value == "FS1"


def test_una_reiterada_vieja_no_se_cuenta_como_dentro_del_plazo(capsys):
    """El informe no trae la fecha de la reiteración: no se sabe si está
    vencida. Un 0 en «vencidas» o contarla «dentro del plazo» afirmaba lo que
    no se sabe sobre una reiterada de febrero."""
    filas = [
        _fila(
            codigo_reiteracion="GRE003",
            descripcion_reiteracion="Glosa Reiterada",
            fecha_respuesta="2026-02-10T10:00:00",
        )
        for _ in range(40)
    ]
    ev = et.evaluar(filas, date(2026, 9, 30))

    (etapa, *_resto, vencidas) = et.resumen(ev)[0]
    assert etapa == et.POR_SUBSANAR
    assert vencidas == et.SIN_FECHA

    et.mostrar(ev, date(2026, 9, 30))
    pantalla = capsys.readouterr().out
    assert "40 reiteradas por subsanar" in pantalla
    assert "plazo desconocido" in pantalla
    assert "dentro del plazo" not in pantalla
