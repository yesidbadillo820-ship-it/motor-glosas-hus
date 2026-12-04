"""El reloj de los cinco hitos (F1 del plan único, 02-12-2026).

El plan: «extender motor_vencimientos.py (hoy solo vigila la respuesta, 10/5/3)
a los cinco plazos: radicar soportes 22 días hábiles (Res. 948/2026 art. 15),
formular 20, responder 15, decidir el pagador 10, pagar 5 (Ley 1438/2011 art.
57). Reutiliza festivos_colombia.py. Una línea de tiempo por factura y UN
estado tomando el hito más urgente. Bandera RELOJ_CINCO_HITOS. No cambies los
umbrales de los correos.»

Y las cinco respuestas de Yesid (PU-30, «sí a las cinco»): la fecha de la
factura sale de la radicación de cuentas; la respuesta cuenta con `radicado_en`;
el estado único es el del plazo del HUS más urgente que siga abierto; sin fecha
de pago no se estima; la bandera arranca apagada y los correos no cambian.

Las fechas son de juguete. Noviembre de 2026 tiene dos festivos en lunes (el 2
y el 16), y el 8 de diciembre es festivo: las cuentas de aquí los saltan.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

from app.services import motor_vencimientos as mv

HOY = date(2026, 12, 2)  # miércoles


def _glosa(**campos):
    datos = dict(
        id=1,
        estado="RADICADA",
        workflow_state="",
        fecha_recepcion=None,
        fecha_radicacion_factura=None,
        radicado_en=None,
        fecha_decision_eps=None,
        decision_eps=None,
        dias_restantes=None,
        auditor_email="gestor@hus.test",
    )
    datos.update(campos)
    return SimpleNamespace(**datos)


def _hito(linea, clave):
    return next(e for e in linea.hitos if e.hito.clave == clave)


# ── Los cinco plazos, con los números que ya tenía el motor ─────────────────


def test_son_cinco_con_los_dias_y_la_fuente_del_plan():
    hs = mv.hitos()
    assert [h.clave for h in hs] == ["radicar", "formular", "responder", "decidir", "pagar"]
    assert [h.dias_habiles for h in hs] == [22, 20, 15, 10, 5]
    assert [h.de_quien for h in hs] == ["HUS", "ENTIDAD", "HUS", "ENTIDAD", "ENTIDAD"]
    assert hs[0].fuente == "Res. 948 de 2026, art. 15"
    assert all(h.fuente == "Ley 1438 de 2011, art. 57" for h in hs[1:])


def test_no_hay_dos_numeros_para_el_mismo_plazo():
    """Los días salen de los servicios que ya los tenían, o una prueba los amarra."""
    from app.services.glosa_service import DIAS_HABILES_LIMITE_EXTEMPORANEA
    from app.services.plazo_radicacion import PLAZO_DIAS_HABILES
    from app.services.vencimiento_dinamico import DIAS_HABILES_PARA_CONTESTAR

    radicar, formular, responder, _, _ = mv.hitos()
    assert radicar.dias_habiles == PLAZO_DIAS_HABILES == 22
    assert formular.dias_habiles == DIAS_HABILES_LIMITE_EXTEMPORANEA == 20
    assert responder.dias_habiles == DIAS_HABILES_PARA_CONTESTAR == 15


def test_la_res_948_dice_22_dias_habiles_desde_la_expedicion():
    """La cita del hito 1 está en el texto verificado del catálogo del motor."""
    from app.services.normativa_completa import RESOLUCIONES

    texto = RESOLUCIONES["RESOLUCION 948 DE 2026"]["articulos"]["15"]["texto"]
    assert "veintidós (22) días hábiles" in texto
    assert "a partir de la fecha de expedición de la factura" in texto


def test_la_ley_1438_art_57_dice_20_15_y_10_dias():
    from app.services.normativa_completa import LEYES

    texto = LEYES["LEY 1438 DE 2011"]["articulos"]["57"]["texto"]
    assert "veinte (20) días hábiles siguientes a la presentación de la factura" in texto
    assert "quince (15) días hábiles siguientes a su recepción" in texto
    assert "diez (10) días hábiles siguientes a la recepción de la respuesta" in texto


# ── La bandera ───────────────────────────────────────────────────────────────


def test_la_bandera_arranca_apagada(monkeypatch):
    monkeypatch.delenv(mv.RELOJ_CINCO_HITOS, raising=False)
    assert mv.reloj_cinco_hitos_encendido() is False
    monkeypatch.setenv(mv.RELOJ_CINCO_HITOS, "0")
    assert mv.reloj_cinco_hitos_encendido() is False


@pytest.mark.parametrize("valor", ["1", "true", "sí", "SI", " True "])
def test_la_bandera_se_enciende_en_el_env(monkeypatch, valor):
    monkeypatch.setenv(mv.RELOJ_CINCO_HITOS, valor)
    assert mv.reloj_cinco_hitos_encendido() is True


def test_los_umbrales_de_los_correos_no_cambian(monkeypatch):
    for nombre in (
        "VENCIMIENTOS_DIAS_PREVENTIVO",
        "VENCIMIENTOS_DIAS_ALTA",
        "VENCIMIENTOS_DIAS_CRITICA",
    ):
        monkeypatch.delenv(nombre, raising=False)
    u = mv.Umbrales.desde_entorno()
    assert (u.preventivo, u.alta, u.critica) == (10, 5, 3)


def test_los_correos_ven_lo_mismo_con_el_reloj_encendido(monkeypatch):
    """`evaluar()`, que arma los correos y el tablero, no mira la bandera."""
    glosas = [
        _glosa(id=1, fecha_recepcion=datetime(2026, 11, 20)),
        _glosa(id=2, fecha_recepcion=datetime(2026, 11, 5)),
    ]
    monkeypatch.delenv(mv.RELOJ_CINCO_HITOS, raising=False)
    apagado = mv.evaluar(glosas).como_dict()
    monkeypatch.setenv(mv.RELOJ_CINCO_HITOS, "1")
    encendido = mv.evaluar(glosas).como_dict()
    assert apagado == encendido


# ── Cómo se cuenta un plazo ──────────────────────────────────────────────────


def test_el_ultimo_dia_salta_fines_de_semana_y_festivos():
    _, _, responder, _, _ = mv.hitos()
    # 15 hábiles desde el viernes 20-11: salta el 8 de diciembre (festivo).
    assert mv.sumar_dias_habiles(date(2026, 11, 20), 15) == date(2026, 12, 14)
    # 20 hábiles desde el 30-10: salta el lunes 2 y el lunes 16 de noviembre.
    assert mv.sumar_dias_habiles(date(2026, 10, 30), 20) == date(2026, 12, 1)
    assert responder.dias_habiles == 15


def test_el_ultimo_dia_da_cero_y_despues_negativo():
    _, _, responder, _, _ = mv.hitos()
    inicio = date(2026, 11, 20)
    hoy_es_el_ultimo = mv.medir_hito(responder, inicio, hoy=date(2026, 12, 14))
    assert hoy_es_el_ultimo.estado == mv.CORRIENDO
    assert hoy_es_el_ultimo.dias_restantes == 0
    assert "Hoy es el último día" in hoy_es_el_ultimo.texto
    al_otro_dia = mv.medir_hito(responder, inicio, hoy=date(2026, 12, 15))
    assert al_otro_dia.estado == mv.VENCIDO
    assert al_otro_dia.dias_restantes == -1
    assert al_otro_dia.urgencia is mv.Urgencia.VENCIDA


def test_el_responder_cuenta_igual_que_vencimiento_dinamico():
    """Una sola verdad: el hito 3 da los mismos días que el plazo de siempre."""
    from app.services.vencimiento_dinamico import dias_restantes_de, fecha_limite_de

    for recepcion in (datetime(2026, 11, 3), datetime(2026, 11, 20), datetime(2026, 11, 27)):
        g = _glosa(fecha_recepcion=recepcion)
        reloj = _hito(mv.linea_de_tiempo([g], hoy=HOY), "responder")
        assert reloj.dias_restantes == dias_restantes_de(g, HOY)
        assert reloj.limite == fecha_limite_de(g)


def test_cumplido_a_tiempo_o_tarde():
    _, _, responder, _, _ = mv.hitos()
    a_tiempo = mv.medir_hito(responder, date(2026, 11, 20), date(2026, 12, 14))
    assert (a_tiempo.estado, a_tiempo.dias_usados) == (mv.A_TIEMPO, 15)
    tarde = mv.medir_hito(responder, date(2026, 11, 20), date(2026, 12, 15))
    assert (tarde.estado, tarde.dias_usados) == (mv.TARDE, 16)
    assert "Tarde: 16 días hábiles" in tarde.texto


# ── La línea de tiempo de una factura ────────────────────────────────────────


def test_una_factura_con_los_cinco_hitos():
    g = _glosa(
        fecha_radicacion_factura=datetime(2026, 11, 3),
        fecha_recepcion=datetime(2026, 11, 20),
    )
    linea = mv.linea_de_tiempo(
        [g], factura="HUS0000990001", fecha_factura=datetime(2026, 10, 28), hoy=HOY
    )
    radicar, formular, responder, decidir, pagar = linea.hitos
    assert (radicar.estado, radicar.dias_usados) == (mv.A_TIEMPO, 3)
    assert (formular.estado, formular.dias_usados) == (mv.A_TIEMPO, 12)
    assert (responder.estado, responder.dias_restantes) == (mv.CORRIENDO, 7)
    assert responder.limite == date(2026, 12, 14)
    assert decidir.estado == mv.SIN_DATO
    assert pagar.estado == mv.SIN_DATO
    # UN estado: el plazo del HUS más urgente que sigue abierto.
    assert linea.manda is responder
    assert linea.urgencia is mv.Urgencia.PREVENTIVO
    assert linea.texto == "El HUS responde la glosa: Quedan 7 días hábiles, hasta el 14/12/2026."


def test_sin_fecha_de_la_factura_no_se_estima():
    """PU-30.1: la fecha sale de la radicación de cuentas; sin ella, se dice."""
    g = _glosa(
        fecha_radicacion_factura=datetime(2026, 11, 3), fecha_recepcion=datetime(2026, 11, 20)
    )
    radicar = _hito(mv.linea_de_tiempo([g], hoy=HOY), "radicar")
    assert radicar.estado == mv.SIN_DATO
    assert radicar.texto == "Sin fecha de la factura."
    assert radicar.limite is None


def test_la_factura_de_antes_de_la_res_948_lo_dice():
    g = _glosa(
        fecha_radicacion_factura=datetime(2026, 3, 10), fecha_recepcion=datetime(2026, 3, 20)
    )
    radicar = _hito(mv.linea_de_tiempo([g], fecha_factura=datetime(2026, 3, 2), hoy=HOY), "radicar")
    assert "antes del 14-05-2026" in radicar.texto
    assert "Res. 2275 de 2023" in radicar.texto


def test_sin_radicar_corre_el_plazo_del_hus_y_manda():
    """Factura expedida y todavía sin radicar: el hito 1 es del HUS y corre."""
    linea = mv.linea_de_tiempo(
        [], factura="HUS0000990002", fecha_factura=datetime(2026, 11, 25), hoy=HOY
    )
    radicar = linea.hitos[0]
    assert radicar.estado == mv.CORRIENDO
    assert radicar.dias_restantes == 22 - 5
    assert linea.manda is radicar


def test_la_respuesta_cuenta_con_radicado_en_en_hora_de_bogota():
    """PU-30.2. Radicada a las 8 p. m. del 30-11 (1 a. m. del 1-12 en hora
    universal): es del 30 de noviembre."""
    g = _glosa(
        fecha_recepcion=datetime(2026, 11, 20),
        radicado_en=datetime(2026, 12, 1, 1, 0, tzinfo=timezone.utc),
        workflow_state="RADICADA_EN_EPS",
    )
    responder = _hito(mv.linea_de_tiempo([g], hoy=HOY), "responder")
    assert responder.estado == mv.A_TIEMPO
    assert responder.cumplido_en == date(2026, 11, 30)


def test_el_dictamen_no_detiene_el_reloj():
    """PU-30.2: `dictamen_generado_en` es un paso interno, no la respuesta."""
    g = _glosa(
        fecha_recepcion=datetime(2026, 11, 20),
        dictamen_generado_en=datetime(2026, 11, 23, 15, tzinfo=timezone.utc),
    )
    responder = _hito(mv.linea_de_tiempo([g], hoy=HOY), "responder")
    assert responder.estado == mv.CORRIENDO


def test_lo_de_la_entidad_no_prende_la_alarma_del_hus():
    """PU-30.3. La respuesta se radicó hace rato y la entidad no ha decidido:
    se ve que se pasó, pero el estado único no sale en alarma."""
    g = _glosa(
        fecha_recepcion=datetime(2026, 10, 1),
        radicado_en=datetime(2026, 10, 15, 15, tzinfo=timezone.utc),
        workflow_state="RADICADA_EN_EPS",
    )
    linea = mv.linea_de_tiempo([g], hoy=HOY)
    decidir = _hito(linea, "decidir")
    assert decidir.estado == mv.VENCIDO
    assert decidir.texto.startswith("La entidad se pasó del plazo")
    assert decidir.urgencia is mv.Urgencia.SIN_RIESGO
    assert linea.manda is None
    assert linea.urgencia is mv.Urgencia.SIN_RIESGO
    assert linea.texto == "Ningún plazo del HUS está corriendo."


def test_la_entidad_que_formula_tarde_se_ve():
    g = _glosa(
        fecha_radicacion_factura=datetime(2026, 9, 1), fecha_recepcion=datetime(2026, 11, 20)
    )
    formular = _hito(mv.linea_de_tiempo([g], hoy=HOY), "formular")
    assert formular.estado == mv.TARDE
    assert formular.texto.startswith("La entidad se pasó del plazo")


def test_sin_fecha_de_pago_no_se_estima():
    """PU-30.4: levantada, se sabe hasta cuándo tenía la entidad; si pagó, no."""
    g = _glosa(
        fecha_recepcion=datetime(2026, 10, 1),
        radicado_en=datetime(2026, 10, 15, 15, tzinfo=timezone.utc),
        fecha_decision_eps=datetime(2026, 10, 20, 15, tzinfo=timezone.utc),
        decision_eps="LEVANTADA",
        estado="LEVANTADA",
    )
    pagar = _hito(mv.linea_de_tiempo([g], hoy=HOY), "pagar")
    assert pagar.estado == mv.SIN_FECHA_DE_PAGO
    assert pagar.limite == date(2026, 10, 27)
    assert pagar.texto.startswith("Sin fecha de pago")


def test_ratificada_no_tiene_nada_que_pagar():
    g = _glosa(
        fecha_recepcion=datetime(2026, 10, 1),
        radicado_en=datetime(2026, 10, 15, 15, tzinfo=timezone.utc),
        fecha_decision_eps=datetime(2026, 10, 20, 15, tzinfo=timezone.utc),
        decision_eps="RATIFICADA",
    )
    assert _hito(mv.linea_de_tiempo([g], hoy=HOY), "pagar").estado == mv.NO_APLICA


def test_con_varias_glosas_manda_la_mas_grave():
    vencida = _glosa(id=1, fecha_recepcion=datetime(2026, 11, 3))
    corriendo = _glosa(id=2, fecha_recepcion=datetime(2026, 11, 27))
    contestada = _glosa(
        id=3,
        fecha_recepcion=datetime(2026, 11, 3),
        radicado_en=datetime(2026, 11, 10, 15, tzinfo=timezone.utc),
        workflow_state="RADICADA_EN_EPS",
    )
    linea = mv.linea_de_tiempo([corriendo, contestada, vencida], hoy=HOY)
    responder = _hito(linea, "responder")
    assert responder.estado == mv.VENCIDO
    assert responder.cuantas == {mv.VENCIDO: 1, mv.CORRIENDO: 1, mv.A_TIEMPO: 1}
    assert "(3 glosas: 1 vencidas, 1 corriendo, 1 a tiempo)" in responder.texto
    assert linea.urgencia is mv.Urgencia.VENCIDA


def test_la_glosa_cerrada_sin_fecha_no_suena():
    """Aceptada sin radicar la respuesta: se dice que se cerró sin la fecha, y no
    es una alarma."""
    g = _glosa(fecha_recepcion=datetime(2026, 11, 3), estado="ACEPTADA")
    linea = mv.linea_de_tiempo([g], hoy=HOY)
    assert _hito(linea, "responder").estado == mv.CERRADO_SIN_FECHA
    assert linea.manda is None


def test_el_diccionario_lleva_lo_que_pinta_la_ficha():
    g = _glosa(fecha_recepcion=datetime(2026, 11, 20))
    d = mv.linea_de_tiempo([g], factura="HUS0000990001", hoy=HOY).como_dict()
    assert d["factura"] == "HUS0000990001"
    assert d["manda"] == "responder"
    assert d["urgencia"] == "PREVENTIVO"
    assert [h["clave"] for h in d["hitos"]] == [
        "radicar",
        "formular",
        "responder",
        "decidir",
        "pagar",
    ]
    responder = d["hitos"][2]
    assert responder["limite"] == "2026-12-14"
    assert responder["dias_restantes"] == 7
    assert responder["fuente"] == "Ley 1438 de 2011, art. 57"
