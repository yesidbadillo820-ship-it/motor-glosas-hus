"""Lo que salió al pasar la factura de prueba por los pasos que faltaban de la
cadena (17-11-2026): las carpetas GI y GR, el correo de conciliación y la mesa.

Yesid, 17-11-2026, después de fusionar lo de la ratificada: «ya lo fusione,
sigamos con lo que falta». La primera corrida de la cadena (pasos 1 a 6 y 8)
está en `tests/test_frontend/test_lo_que_salio_al_recorrer_la_cadena.py`.

Aquí, lo del cargue de recepción, por la ruta de verdad y con la IA de mentira:

1. **El texto fijo llega calificado.** La glosa que llega ratificada o
   extemporánea trae su texto fijo y entraba «sin calificar». La que ya estaba
   contestada salía con «El escrito cambió: se editó después de que el motor lo
   calificó», cuando nadie lo editó: fue la entidad la que ratificó.
2. **La primera respuesta no se pierde.** Al llegar la ratificación, la fila le
   pone el texto fijo encima del escrito de la primera respuesta (P-93). Ese
   escrito no quedaba en ninguna parte, y en la mesa «Nuestro dictamen»
   mostraba «se mantiene la respuesta dada…» sin los argumentos. Ahora queda en
   el historial de versiones, y la mesa lo muestra.

18-11-2026 (MC-24). Yesid decidió qué se conserva: «todo porque es lo que se va
a llevar a conciliar». La fecha en que se radicó la factura y el número de
radicado ya no se borran de la glosa; lo demás de esa decisión está en
`tests/test_api/test_al_ratificar_se_conserva_todo.py`.
"""

from __future__ import annotations

import pytest

from app.models.db import DictamenVersionRecord
from app.services import recepcion_service as rs
from app.services import veredicto_guardado as vg
from tests.test_api.test_revision_f_reimportar_recepcion import (  # noqa: F401 — fixtures
    FACTURA,
    _contestada_y_luego_ratificada,
    _importar,
    _la_glosa,
    _plano,
    _reanalizar,
    auto_respondedor,
    client,
    db_session,
    llamadas_ia,
)

RATIFICACION = dict(hoja="R", fecha_rec="20/10/2026", fecha_dgh="20/10/2026", fecha_rad=None)
DEFENSA_DE_LA_PRUEBA = "SE SOLICITA EL LEVANTAMIENTO TOTAL"
TEXTO_DE_RATIFICADA = "SE MANTIENE LA RESPUESTA DADA"


def _versiones(db_session, glosa_id):  # noqa: F811
    return (
        db_session.query(DictamenVersionRecord)
        .filter(DictamenVersionRecord.glosa_id == glosa_id)
        .order_by(DictamenVersionRecord.id)
        .all()
    )


# ── 1. El texto fijo de la importación llega calificado ──────────────────────


def test_la_ratificada_que_llega_por_primera_vez_entra_calificada(db_session):  # noqa: F811
    _importar(db_session, **RATIFICACION)

    veredicto = vg.leer(_la_glosa(db_session))

    assert veredicto["estado"] == vg.LISTO, veredicto
    # Queda dicho que se calificó sin IA, como con el botón «Calificar».
    assert veredicto["origen"] == vg.LOTE_SIN_IA


def test_la_extemporanea_entra_calificada(db_session):  # noqa: F811
    _importar(db_session, fecha_rad="01/07/2026")
    g = _la_glosa(db_session)
    assert g.estado == "EXTEMPORANEA"

    assert vg.leer(g)["estado"] == vg.LISTO


def test_la_contestada_que_pasa_a_ratificada_no_dice_que_el_escrito_se_edito(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    g = _contestada_y_luego_ratificada(client, db_session)

    veredicto = vg.leer(g)

    assert veredicto["estado"] != vg.ESCRITO_CAMBIO, veredicto
    assert veredicto["estado"] == vg.LISTO
    # El veredicto es el del texto de ratificada que quedó, no el de la defensa.
    assert g.veredicto_huella == vg.huella(g.dictamen)


def test_la_ficha_de_la_bandeja_lo_muestra_calificado(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    g = _contestada_y_luego_ratificada(client, db_session)

    ficha = client.get(f"/bandeja-glosas/{g.id}")

    assert ficha.status_code == 200, ficha.text
    assert ficha.json()["veredicto"]["estado"] == "LISTO"


def test_la_glosa_que_espera_respuesta_sigue_sin_calificar(db_session):  # noqa: F811
    """El letrero de «pendiente de análisis» no es un escrito: no se califica."""
    _importar(db_session)

    assert vg.leer(_la_glosa(db_session))["estado"] == vg.SIN_CALIFICAR


def test_si_no_se_puede_calificar_la_importacion_sigue(db_session, monkeypatch):  # noqa: F811
    def _se_cae(_glosa):
        raise RuntimeError("la revisión de citas no corrió")

    monkeypatch.setattr(vg, "calificar_sin_ia", _se_cae)

    resumen = _importar(db_session, **RATIFICACION)

    g = _la_glosa(db_session)
    assert (resumen.creadas, g.estado) == (1, "RATIFICADA")
    assert vg.leer(g)["estado"] == vg.SIN_CALIFICAR


# ── 2. La primera respuesta no se pierde al llegar la ratificación ──────────


def test_la_primera_respuesta_queda_en_el_historial(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    g = _contestada_y_luego_ratificada(client, db_session)

    versiones = _versiones(db_session, g.id)
    antes = [v for v in versiones if v.accion == rs.ACCION_ANTES_DE_RATIFICAR]

    assert len(antes) == 1
    assert DEFENSA_DE_LA_PRUEBA in _plano(antes[0].dictamen_html)
    assert TEXTO_DE_RATIFICADA not in _plano(antes[0].dictamen_html)
    assert antes[0].autor_email == rs.AUTOR_DE_LA_IMPORTACION
    # Lo que la fila de la ratificación cambia en la glosa queda dicho en la nota.
    assert "Respuesta a la glosa inicial" in antes[0].mensaje_refinar
    assert "La factura se radicó el 28/08/2026" in antes[0].mensaje_refinar
    # MC-24 (18-11-2026): y ya no se borra de la glosa. Yesid: se conserva
    # «todo porque es lo que se va a llevar a conciliar».
    assert f"{g.fecha_radicacion_factura:%d/%m/%Y}" == "28/08/2026"


def test_el_historial_termina_en_el_escrito_de_hoy(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """La ventana del historial marca la última versión como «actual»."""
    g = _contestada_y_luego_ratificada(client, db_session)

    ultima = _versiones(db_session, g.id)[-1]

    assert ultima.accion == rs.ACCION_RATIFICADA_EN_RECEPCION
    assert ultima.dictamen_html == g.dictamen
    assert TEXTO_DE_RATIFICADA in _plano(ultima.dictamen_html)


def test_la_nota_guarda_el_radicado_de_la_primera_respuesta(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    _importar(db_session)
    g = _la_glosa(db_session)
    _reanalizar(client, g)
    r = client.post(
        f"/glosas/{g.id}/marcar-radicada",
        json={"numero_radicado": "RESP-2026-0001", "fecha_radicacion": "2026-09-15"},
    )
    assert r.status_code == 200, r.text

    _importar(db_session, **RATIFICACION)

    despues = _la_glosa(db_session)
    # MC-24 (18-11-2026): el número ya no se borra al llegar la ratificación.
    assert (despues.estado, despues.numero_radicado) == ("RATIFICADA", "RESP-2026-0001")
    nota = next(
        v.mensaje_refinar
        for v in _versiones(db_session, despues.id)
        if v.accion == rs.ACCION_ANTES_DE_RATIFICAR
    )
    assert "Número de radicado que tenía: RESP-2026-0001 (radicada el 15/09/2026)." in nota


def test_la_respuesta_que_escribio_el_motor_solo_tambien_se_guarda(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
    auto_respondedor,  # noqa: F811
):
    """El caso de la cadena: la primera respuesta la escribió el contestado
    automático de la importación, y nadie le guardó una versión."""
    resumen = _importar(db_session)
    auto_respondedor(resumen.glosas_ids_para_auto_responder)
    contestada = _la_glosa(db_session)
    assert contestada.estado == "RESPONDIDA"
    assert _versiones(db_session, contestada.id) == []

    _importar(db_session, **RATIFICACION)

    g = _la_glosa(db_session)
    acciones = [v.accion for v in _versiones(db_session, g.id)]
    assert g.estado == "RATIFICADA"
    assert acciones == [rs.ACCION_ANTES_DE_RATIFICAR, rs.ACCION_RATIFICADA_EN_RECEPCION]
    assert DEFENSA_DE_LA_PRUEBA in _plano(_versiones(db_session, g.id)[0].dictamen_html)


def test_volver_a_subir_la_hoja_de_ratificadas_no_repite_las_versiones(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    g = _contestada_y_luego_ratificada(client, db_session)
    cuantas = len(_versiones(db_session, g.id))

    _importar(db_session, **RATIFICACION)  # la misma hoja, igual
    _importar(db_session, **(RATIFICACION | {"fecha_rec": "21/10/2026"}))  # con una celda corregida

    assert len(_versiones(db_session, g.id)) == cuantas


def test_la_ratificada_que_llega_por_primera_vez_no_guarda_versiones(db_session):  # noqa: F811
    """No había respuesta que guardar."""
    _importar(db_session, **RATIFICACION)

    assert _versiones(db_session, _la_glosa(db_session).id) == []


def test_el_letrero_de_pendiente_no_se_guarda_como_respuesta(db_session):  # noqa: F811
    """La glosa que nadie contestó y llega ratificada: su papel era el letrero
    de «pendiente de análisis», no una respuesta."""
    _importar(db_session)
    _importar(db_session, **RATIFICACION)

    g = _la_glosa(db_session)
    assert g.estado == "RATIFICADA"
    assert _versiones(db_session, g.id) == []


def test_la_mesa_muestra_esa_primera_respuesta(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """De punta a punta: la glosa se contesta, llega ratificada y se abre la
    mesa. «Nuestro dictamen» trae el texto de ratificada; los argumentos están
    en la respuesta de la glosa inicial, que ahora viaja con el renglón."""
    from tests.test_api.test_mesa_conciliacion import ENCABEZADO, _eps, _lista

    g = _contestada_y_luego_ratificada(client, db_session)
    mesa = client.post(
        "/conciliaciones/mesa/abrir",
        files={
            "facturas": ("l.xlsx", _lista("549078")),
            "archivo_eps": ("e.xlsx", _eps(("549078", "AU0601", 35136))),
        },
        data=ENCABEZADO,
    )
    assert mesa.status_code == 201, mesa.text
    m = mesa.json()

    d = client.get(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}").json()

    assert d["glosa_id"] == g.id
    assert TEXTO_DE_RATIFICADA in _plano(d["glosa"]["dictamen"])
    inicial = d["glosa"]["respuesta_inicial"]
    assert DEFENSA_DE_LA_PRUEBA in _plano(inicial["dictamen"])
    assert "Respuesta a la glosa inicial" in inicial["nota"]


@pytest.mark.parametrize(
    "campos, esperado",
    [
        ({}, "Respuesta a la glosa inicial, guardada al llegar la ratificación."),
        (
            {"numero_radicado": " R-9 "},
            "Respuesta a la glosa inicial, guardada al llegar la ratificación. "
            "Número de radicado que tenía: R-9.",
        ),
        (
            {"codigo_respuesta": "RE9901"},
            "Respuesta a la glosa inicial, guardada al llegar la ratificación. "
            "Código de respuesta: RE9901.",
        ),
    ],
)
def test_la_nota_solo_dice_lo_que_la_glosa_tenia(campos, esperado):
    from types import SimpleNamespace

    assert rs._nota_de_la_respuesta_inicial(SimpleNamespace(**campos)) == esperado


def test_la_factura_de_la_prueba_es_la_de_siempre():
    """Guardia: las ayudas vienen del archivo de la re-importación."""
    assert FACTURA == "HUS0000549078"
