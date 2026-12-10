"""P-92: «Importar recepción» avisa cuando unas fechas nuevas vuelven
extemporánea una glosa ya contestada.

LO QUE DECIDIÓ YESID (09-12-2026, G-73, grupo E, «de acuerdo con la propuesta
de cada una»): «Manda el guardado y se muestra el cambio (hoy), y que también
se avise cuando unas fechas nuevas la vuelven extemporánea».

LO QUE PASABA. El plazo de la entidad para glosar se cuenta entre la FECHA
RADICACION y la FECHA DOCUMENTO DGH (más de 20 días hábiles: extemporánea). Al
volver a subir la recepción:
- si lo único corregido eran esas dos fechas, la fila se tomaba como repetida
  (el «duplicado exacto» solo miraba el valor, la FECHA RECEPCION y el
  consecutivo) y la corrección no entraba;
- si entraba con otra corrección, a la glosa ya contestada se le copiaban las
  fechas nuevas sin decir nada, aunque con ellas pasara de los 20 días y su
  respuesta no alegara que la entidad glosó fuera de término.

LO QUE QUEDA.
- La fila con otra FECHA RADICACION u otra FECHA DOCUMENTO DGH ya no es
  repetida. Una celda vacía no cuenta como cambio.
- La glosa ya contestada recibe las fechas nuevas, y su respuesta, lo aceptado
  y el estado no se tocan, como antes. Si con las fechas nuevas pasa de los 20
  días y su respuesta no lo alega (ni RE9502 ni el estado EXTEMPORANEA), el
  resumen lo avisa con los días de antes y los de ahora.
- La glosa sin trabajar se rehace como siempre: queda EXTEMPORANEA con su texto
  fijo, o vuelve a quedar pendiente si ya no lo es.

Corre la importación de verdad, con la IA reemplazada por un texto fijo.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

from app.services.festivos_colombia import dias_habiles_entre
from app.services.recepcion_service import (
    ResumenImportacion,
    extemporanea_por_las_fechas_nuevas,
    fechas_del_plazo_cambiaron,
)
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)
from tests.test_api.test_revision_f_reimportar_recepcion import (
    CONSECUTIVO,
    FACTURA,
    TRABAJOS,
    _foto,
    _importar,
    _la_glosa,
    _pintar_aviso,
    _trabajar,
)

# Las fechas del archivo de siempre (`_excel`): radicada el 28-08, documento del
# DGH del 08-09. Son 7 días hábiles: a tiempo.
DIAS_ANTES = dias_habiles_entre(date(2026, 8, 28), date(2026, 9, 8))
# Cartera corrige la FECHA RADICACION al 01-08: 25 días hábiles.
RAD_CORREGIDA = "01/08/2026"
DIAS_AHORA = dias_habiles_entre(date(2026, 8, 1), date(2026, 9, 8))

TRABAJOS_P92 = {"defendida": dict(modo="defender", nota=False), **TRABAJOS}


def _avisos(res, motivo="extemporanea"):
    return [a for a in res.to_dict()["contestadas_para_revisar"] if a["motivo"] == motivo]


def test_las_fechas_de_la_prueba_son_las_que_se_dicen():
    """Si el calendario cambia, las pruebas de abajo dejan de probar el borde."""
    assert DIAS_ANTES == 7
    assert DIAS_AHORA == 25
    assert dias_habiles_entre(date(2026, 8, 10), date(2026, 9, 8)) == 20  # a tiempo
    assert dias_habiles_entre(date(2026, 8, 7), date(2026, 9, 8)) == 21  # extemporánea


# ── La glosa ya contestada: se avisa y no se toca ───────────────────────────


@pytest.mark.parametrize("trabajo", sorted(TRABAJOS_P92))
def test_la_fecha_de_radicacion_corregida_la_vuelve_extemporanea_y_se_avisa(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
    trabajo,
):
    g = _trabajar(client, db_session, **TRABAJOS_P92[trabajo])
    antes = _foto(g)
    assert (g.codigo_respuesta or "") != "RE9502"
    ia_antes = len(llamadas_ia)

    res = _importar(db_session, fecha_rad=RAD_CORREGIDA)

    # Ya no es «repetida»: la fila entra…
    assert (res.creadas, res.actualizadas, res.duplicadas) == (0, 1, 0)
    assert res.to_dict()["contestadas_respetadas"] == 1
    # …sin ir a la IA ni tocar la respuesta, lo aceptado o el estado.
    assert g.id not in res.glosas_ids_para_auto_responder
    assert len(llamadas_ia) == ia_antes
    d = _la_glosa(db_session)
    assert _foto(d) == antes
    # Las fechas sí se corrigen.
    assert d.fecha_radicacion_factura.date() == date(2026, 8, 1)
    assert d.dias_radicacion_dgh == DIAS_AHORA

    avisos = _avisos(res)
    assert len(avisos) == 1, res.to_dict()["contestadas_para_revisar"]
    a = avisos[0]
    assert a["glosa_id"] == g.id and a["factura"] == FACTURA
    assert a["consecutivo_dgh"] == CONSECUTIVO
    assert (a["dias_antes"], a["dias_ahora"]) == (DIAS_ANTES, DIAS_AHORA)
    assert a["fecha_radicacion_texto"] == "01/08/2026"
    assert a["fecha_documento_dgh_texto"] == "08/09/2026"
    assert a["estado"] == antes["estado"]
    assert a["codigo_respuesta"] == (antes["codigo_respuesta"] or "")

    frase = [x for x in res.advertencias if "queda extemporánea" in x]
    assert len(frase) == 1, res.advertencias
    assert FACTURA in frase[0] and f"consecutivo {CONSECUTIVO}" in frase[0]
    assert f"{DIAS_AHORA} días hábiles" in frase[0]
    assert "(01/08/2026)" in frase[0] and "(08/09/2026)" in frase[0]
    assert f"con las fechas guardadas eran {DIAS_ANTES}" in frase[0]
    assert "la respuesta, lo aceptado y el estado no se tocaron" in frase[0]


def test_la_fecha_del_dgh_corregida_tambien_cuenta(client, db_session, llamadas_ia):  # noqa: F811
    _trabajar(client, db_session, **TRABAJOS_P92["defendida"])

    # La FECHA RECEPCION y el valor son los mismos: antes era «repetida».
    res = _importar(db_session, fecha_dgh="30/09/2026")

    assert (res.actualizadas, res.duplicadas) == (1, 0)
    a = _avisos(res)
    assert len(a) == 1
    assert a[0]["dias_ahora"] == dias_habiles_entre(date(2026, 8, 28), date(2026, 9, 30))
    assert _la_glosa(db_session).fecha_documento_dgh.date() == date(2026, 9, 30)


def test_el_valor_cambiado_y_las_fechas_nuevas_se_avisan_las_dos(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    g = _trabajar(client, db_session, **TRABAJOS_P92["defendida"])

    res = _importar(db_session, fecha_rad=RAD_CORREGIDA, valor=35137)

    motivos = sorted(a["motivo"] for a in res.to_dict()["contestadas_para_revisar"])
    assert motivos == ["extemporanea", "valor"]
    assert all(a["glosa_id"] == g.id for a in res.to_dict()["contestadas_para_revisar"])
    assert _la_glosa(db_session).valor_objetado == 35136  # manda el guardado


def test_en_el_borde_de_los_20_dias_no_avisa(client, db_session, llamadas_ia):  # noqa: F811
    """20 días hábiles es a tiempo; 21 ya no (más de 20, como en todo el motor)."""
    _trabajar(client, db_session, **TRABAJOS_P92["defendida"])

    res = _importar(db_session, fecha_rad="10/08/2026")
    assert (res.actualizadas, res.duplicadas) == (1, 0)
    assert _avisos(res) == []
    assert _la_glosa(db_session).dias_radicacion_dgh == 20

    res = _importar(db_session, fecha_rad="07/08/2026")
    a = _avisos(res)
    assert len(a) == 1 and (a[0]["dias_antes"], a[0]["dias_ahora"]) == (20, 21)


def test_si_las_fechas_nuevas_no_la_vuelven_extemporanea_no_avisa(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    g = _trabajar(client, db_session, **TRABAJOS_P92["defendida"])
    antes = _foto(g)

    res = _importar(db_session, fecha_rad="31/08/2026")

    assert (res.creadas, res.actualizadas, res.duplicadas) == (0, 1, 0)
    assert res.to_dict()["contestadas_respetadas"] == 1
    assert res.to_dict()["contestadas_para_revisar"] == []
    assert not any("extemporánea" in x for x in res.advertencias)
    d = _la_glosa(db_session)
    assert _foto(d) == antes
    assert d.fecha_radicacion_factura.date() == date(2026, 8, 31)


def test_si_la_respuesta_ya_alega_la_extemporaneidad_no_avisa(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    g = _trabajar(client, db_session, **TRABAJOS_P92["defendida"])
    g.codigo_respuesta = "RE9502"
    db_session.commit()

    res = _importar(db_session, fecha_rad=RAD_CORREGIDA)

    assert res.to_dict()["contestadas_respetadas"] == 1
    assert _avisos(res) == []


def test_si_ya_era_extemporanea_con_las_fechas_guardadas_no_avisa(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """No son las fechas nuevas las que la vuelven extemporánea: ya lo era."""
    g = _trabajar(client, db_session, **TRABAJOS_P92["defendida"])
    g.fecha_radicacion_factura = datetime(2026, 8, 3)
    db_session.commit()

    res = _importar(db_session, fecha_rad=RAD_CORREGIDA)

    assert res.to_dict()["contestadas_respetadas"] == 1
    assert _avisos(res) == []


def test_la_celda_vacia_no_cuenta_como_cambio(client, db_session, llamadas_ia):  # noqa: F811
    g = _trabajar(client, db_session, **TRABAJOS_P92["defendida"])
    antes = _foto(g)

    res = _importar(db_session, fecha_rad=None)

    assert (res.creadas, res.actualizadas, res.duplicadas) == (0, 0, 1)
    d = _la_glosa(db_session)
    assert _foto(d) == antes
    assert d.fecha_radicacion_factura.date() == date(2026, 8, 28)


def test_el_mismo_archivo_sigue_siendo_repetido(client, db_session, llamadas_ia):  # noqa: F811
    _trabajar(client, db_session, **TRABAJOS_P92["defendida"])

    res = _importar(db_session)

    assert (res.creadas, res.actualizadas, res.duplicadas) == (0, 0, 1)
    assert res.duplicadas_detalle[0]["motivo"].startswith(
        "Misma factura + consecutivo + valor + fecha recepción"
    )


def test_la_hoja_de_ratificadas_no_lleva_este_aviso(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """El plazo de la ratificada no se cuenta con estas dos fechas."""
    from tests.test_api.test_revision_f_reimportar_recepcion import _reanalizar

    _importar(db_session, hoja="R")
    g = _la_glosa(db_session)
    _reanalizar(client, g, modo_respuesta="defender")

    res = _importar(db_session, hoja="R", fecha_rad=RAD_CORREGIDA)

    assert _avisos(res) == []


# ── La glosa sin trabajar: se rehace como siempre ───────────────────────────


def test_la_glosa_sin_trabajar_con_la_radicacion_corregida_queda_extemporanea(
    db_session,  # noqa: F811
):
    _importar(db_session)
    g = _la_glosa(db_session)
    assert g.estado == "RADICADA"

    res = _importar(db_session, fecha_rad=RAD_CORREGIDA)

    assert (res.actualizadas, res.duplicadas) == (1, 0)
    d = _la_glosa(db_session)
    assert d.estado == "EXTEMPORANEA"
    assert f"GLOSA EXTEMPORÁNEA ({DIAS_AHORA} DÍAS HÁBILES)" in (d.dictamen or "")
    assert g.id not in res.glosas_ids_para_auto_responder
    # Nadie la había contestado: no es una «contestada para revisar».
    assert res.to_dict()["contestadas_para_revisar"] == []
    assert res.to_dict()["contestadas_respetadas"] == 0


def test_la_extemporanea_sin_tocar_vuelve_a_quedar_pendiente_con_la_fecha_corregida(
    db_session,  # noqa: F811
):
    _importar(db_session, fecha_rad=RAD_CORREGIDA)
    g = _la_glosa(db_session)
    assert g.estado == "EXTEMPORANEA"

    res = _importar(db_session)  # la radicación vuelve al 28-08: 7 días

    d = _la_glosa(db_session)
    assert d.estado == "RADICADA"
    assert g.id in res.glosas_ids_para_auto_responder


# ── Las dos funciones, por dentro ───────────────────────────────────────────


def _glosa(
    rad=datetime(2026, 8, 28), dgh=datetime(2026, 9, 8), codigo="RE9901", estado="RESPONDIDA"
):
    return SimpleNamespace(
        fecha_radicacion_factura=rad,
        fecha_documento_dgh=dgh,
        codigo_respuesta=codigo,
        estado=estado,
    )


def test_cambio_de_fechas_se_mira_por_el_dia():
    g = _glosa()
    assert not fechas_del_plazo_cambiaron(g, datetime(2026, 8, 28, 15, 30), datetime(2026, 9, 8))
    assert not fechas_del_plazo_cambiaron(g, None, None)
    assert fechas_del_plazo_cambiaron(g, datetime(2026, 8, 1), None)
    assert fechas_del_plazo_cambiaron(g, None, datetime(2026, 9, 30))
    # La guardada con zona y la del archivo sin zona se comparan sin error.
    con_zona = _glosa(rad=datetime(2026, 8, 28, tzinfo=timezone.utc))
    assert not fechas_del_plazo_cambiaron(con_zona, datetime(2026, 8, 28), None)
    # Sin fecha guardada, la del archivo es nueva.
    assert fechas_del_plazo_cambiaron(_glosa(rad=None), datetime(2026, 8, 28), None)


@pytest.mark.parametrize(
    "glosa, es_extemporanea, esperado",
    [
        (_glosa(), True, {"dias_antes": 7}),
        (_glosa(), False, None),  # con las fechas nuevas no pasa de 20
        (_glosa(codigo="RE9502"), True, None),  # la respuesta ya lo alega
        (_glosa(codigo="re9502 "), True, None),
        (_glosa(estado="EXTEMPORANEA"), True, None),
        (_glosa(rad=datetime(2026, 8, 3)), True, None),  # ya pasaba con las guardadas
        (_glosa(rad=None), True, {"dias_antes": None}),  # no tenía la fecha
        (_glosa(rad=datetime(2026, 8, 28, tzinfo=timezone.utc)), True, {"dias_antes": 7}),
    ],
)
def test_cuando_avisa(glosa, es_extemporanea, esperado):
    assert (
        extemporanea_por_las_fechas_nuevas(
            glosa, datetime(2026, 8, 1), datetime(2026, 9, 8), es_extemporanea
        )
        == esperado
    )


def test_sin_fechas_que_cambien_no_avisa():
    assert (
        extemporanea_por_las_fechas_nuevas(
            _glosa(), datetime(2026, 8, 28), datetime(2026, 9, 8), True
        )
        is None
    )


def _resumen_con(dias_antes, **glosa):
    r = ResumenImportacion()
    g = SimpleNamespace(
        id=1,
        factura="HUS1",
        consecutivo_dgh="",
        valor_objetado=1000,
        valor_aceptado=0,
        estado=glosa.get("estado", "RESPONDIDA"),
        codigo_respuesta=glosa.get("codigo", "RE9901"),
    )
    r.registrar_contestada_para_revisar(
        g,
        "extemporanea",
        1000,
        dias_antes=dias_antes,
        dias_ahora=23,
        fecha_radicacion=datetime(2026, 8, 1),
        fecha_documento_dgh=datetime(2026, 9, 3),
    )
    return r


def test_la_frase_dice_los_dias_de_antes_en_singular_y_sin_fechas():
    assert "con las fechas guardadas era 1." in _resumen_con(1).advertencias[0]
    assert "con las fechas guardadas eran 0." in _resumen_con(0).advertencias[0]
    sin = _resumen_con(None).advertencias[0]
    assert "antes no tenía esas dos fechas" in sin
    assert "Está RESPONDIDA con RE9901: revísela." in sin
    assert "Está RESPONDIDA: revísela." in _resumen_con(None, codigo="").advertencias[0]


def test_las_otras_razones_no_llevan_los_dias():
    r = ResumenImportacion()
    g = SimpleNamespace(
        id=1,
        factura="HUS1",
        consecutivo_dgh="",
        valor_objetado=1000,
        valor_aceptado=0,
        estado="RESPONDIDA",
        codigo_respuesta="RE9901",
    )
    r.registrar_contestada_para_revisar(g, "valor", 1001)
    assert "dias_ahora" not in r.contestadas_para_revisar[0]


# ── La pantalla ─────────────────────────────────────────────────────────────


def test_la_pantalla_avisa_las_fechas_nuevas(client, db_session, llamadas_ia):  # noqa: F811
    """Con el resumen de verdad de una reimportación con la radicación corregida."""
    _trabajar(client, db_session, **TRABAJOS_P92["defendida"])
    resumen = _importar(db_session, fecha_rad=RAD_CORREGIDA).to_dict()
    d = _la_glosa(db_session)

    html = _pintar_aviso(resumen)

    assert "Con las fechas nuevas, una glosa ya contestada queda extemporánea: revísela." in html
    assert "Pasan de los 20 días hábiles" in html
    assert f"{FACTURA} (consecutivo {CONSECUTIVO}): {DIAS_AHORA} días hábiles" in html
    assert "del 01/08/2026 al 08/09/2026" in html
    assert f"(antes {DIAS_ANTES})" in html
    assert f"está {d.estado}" in html
    assert "1 glosa ya estaba contestada." in html


def test_la_pantalla_en_plural_y_sin_fechas_guardadas():
    html = _pintar_aviso(
        {
            "contestadas_respetadas": 2,
            "contestadas_para_revisar": [
                {
                    "motivo": "extemporanea",
                    "factura": "HUS1",
                    "consecutivo_dgh": "",
                    "estado": "RESPONDIDA",
                    "codigo_respuesta": "RE9901",
                    "dias_antes": None,
                    "dias_ahora": 22,
                    "fecha_radicacion_texto": "01/08/2026",
                    "fecha_documento_dgh_texto": "03/09/2026",
                },
                {
                    "motivo": "extemporanea",
                    "factura": "HUS2",
                    "consecutivo_dgh": "9",
                    "estado": "ACEPTADA",
                    "codigo_respuesta": "",
                    "dias_antes": 12,
                    "dias_ahora": 30,
                    "fecha_radicacion_texto": "",
                    "fecha_documento_dgh_texto": "",
                },
            ],
        }
    )
    assert "Con las fechas nuevas, 2 glosas ya contestadas quedan extemporáneas: revíselas." in html
    assert (
        "HUS1: 22 días hábiles, del 01/08/2026 al 03/09/2026 (antes no tenía esas dos fechas)"
        in html
    )
    assert "está RESPONDIDA (RE9901)" in html
    assert "HUS2 (consecutivo 9): 30 días hábiles (antes 12) · está ACEPTADA</li>" in html


def test_la_pantalla_escapa_lo_que_trae_el_archivo_en_las_fechas():
    html = _pintar_aviso(
        {
            "contestadas_respetadas": 1,
            "contestadas_para_revisar": [
                {
                    "motivo": "extemporanea",
                    "factura": "<b>HUS1</b>",
                    "estado": "<i>X</i>",
                    "dias_antes": "<s>1</s>",
                    "dias_ahora": "<u>2</u>",
                    "fecha_radicacion_texto": "<script>",
                }
            ],
        }
    )
    for crudo in ("<b>HUS1</b>", "<i>X</i>", "<s>1</s>", "<u>2</u>", "<script>"):
        assert crudo not in html
    assert "&lt;b&gt;HUS1&lt;/b&gt;" in html and "&lt;script&gt;" in html
