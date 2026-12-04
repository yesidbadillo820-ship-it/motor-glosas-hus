"""La Radiografía de cartera: las cinco miradas, regla por regla (04-12-2026).

Yesid, 04-12-2026: «arranca de una vez con todas estas 5 y para mañana ya entregame todo
listo». Cada mirada aplica una regla que el motor ya tiene; estas pruebas fijan que la
aplique igual sobre todas las glosas, con sus casos borde (glosa en cero, fechas al revés,
sin datos, sin glosas).

Las glosas y las facturas de este archivo son inventadas.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from types import SimpleNamespace

import pytest

from app.services import radiografia_cartera as rc

HOY = date(2026, 12, 4)

#: Los letreros que el motor deja en el campo del escrito (`detector_requiere_soportes`).
LETRERO_IMPORTADOR = "Glosa importada desde recepción. Pendiente de análisis."
LETRERO_SOPORTES = "GLOSA REQUIERE SOPORTES — pendiente de análisis con IA"


def _glosa(i: int, **campos) -> SimpleNamespace:
    datos = dict(
        id=i,
        eps="NUEVA EPS",
        factura=f"HUS00009{i:05d}",
        codigo_glosa="TA0801",
        valor_objetado=100_000.0,
        valor_aceptado=0.0,
        estado="PENDIENTE",
        workflow_state="RADICADA",
        dictamen="",
        radicado_en=None,
        texto_glosa_original="",
        score=0.0,
        veredicto_radicar=None,
        veredicto_motivos=None,
        veredicto_faltan=None,
        veredicto_soportes=None,
        fecha_radicacion_factura=None,
        fecha_documento_dgh=None,
        dias_radicacion_dgh=0,
        fecha_recepcion=None,
        fecha_decision_eps=None,
        decision_eps=None,
        etapa_recepcion=None,
        observacion_tecnico=None,
        tercero_nombre=None,
        tercero_nit=None,
        codigo_respuesta=None,
        numero_nota_credito=None,
        valor_nota_credito=0.0,
        valor_factura=0.0,
        modelo_ia=None,
        cups_servicio=None,
        servicio_descripcion=None,
        consecutivo_dgh=None,
        es_devolucion=None,
        gestor_nombre="GESTOR DE PRUEBA",
        responsable=None,
        auditor_email=None,
        dictamen_generado_en=None,
        paciente="PACIENTE DE PRUEBA",
    )
    datos.update(campos)
    return SimpleNamespace(**datos)


def _armar(*glosas, **kw) -> rc.Radiografia:
    return rc.armar(list(glosas), hoy=HOY, **kw)


def _tipos(r: rc.Radiografia, ref: str) -> set[str]:
    return {h.tipo for h in r.hallazgos if h.glosa.startswith(ref)}


# ── 1 · La EPS lee primero ────────────────────────────────────────────────


class TestLaEpsLeePrimero:
    def test_el_no_listo_sube_a_alto_y_dice_por_que(self):
        g = _glosa(
            1,
            dictamen="<p>escrito</p>",
            veredicto_radicar="NO_LISTO",
            veredicto_motivos=json.dumps(["Cita una norma que ya no rige"]),
            veredicto_faltan=json.dumps(["La fecha del servicio"]),
            fecha_recepcion=datetime(2026, 11, 25),
        )
        (fila,) = _armar(g).por_radicar
        assert (fila.glosa, fila.veredicto, fila.nivel) == ("GL-1", "NO LISTO", "ALTO")
        assert fila.riesgo >= 61
        assert "Cita una norma que ya no rige" in fila.por_donde
        assert fila.antes_de_radicar == "La fecha del servicio"
        assert fila.plata_en_riesgo == round(100_000 * fila.riesgo / 100, 2)
        # 15 días hábiles desde el 25-11 (el 08-12 es festivo): vence el 17-12.
        assert fila.vence == date(2026, 12, 17)
        assert fila.dias_que_quedan == 8

    def test_solo_los_escritos_que_no_han_salido(self):
        sin_escrito = _glosa(1)
        radicada = _glosa(2, dictamen="x", radicado_en=datetime(2026, 12, 1, 15))
        respondida = _glosa(3, dictamen="x", estado="RESPONDIDA")
        cerrada = _glosa(4, dictamen="x", estado="LEVANTADA")
        lista = _glosa(5, dictamen="x", veredicto_radicar="LISTO")
        # Los letreros que deja el motor no son escritos (primera corrida en el PC: 204
        # glosas en «requiere soportes» y 168 recién importadas salían como escritos).
        letrero = _glosa(6, dictamen=LETRERO_IMPORTADOR, estado="RADICADA")
        soportes = _glosa(7, dictamen=LETRERO_SOPORTES, estado="REQUIERE_SOPORTES")
        r = _armar(sin_escrito, radicada, respondida, cerrada, lista, letrero, soportes)
        assert [f.glosa for f in r.por_radicar] == ["GL-5"]
        assert r.por_radicar[0].veredicto == "LISTO"
        assert r.por_radicar[0].estado == "PENDIENTE"

    def test_dice_el_estado_de_cada_escrito(self):
        r = _armar(
            _glosa(1, dictamen="x", estado="EXTEMPORANEA"),
            _glosa(2, dictamen="x", estado="REQUIERE_SOPORTES"),
            _glosa(3, dictamen="x", estado=None),
        )
        estados = {f.glosa: f.estado for f in r.por_radicar}
        assert estados == {
            "GL-1": "EXTEMPORANEA",
            "GL-2": "REQUIERE_SOPORTES",
            "GL-3": "sin estado",
        }
        assert "estado" in [c.campo for c in rc.COLUMNAS_POR_RADICAR]

    def test_los_pdf_leidos_y_el_contrato_bajan_el_riesgo(self):
        con_todo = _glosa(
            1, dictamen="x", veredicto_soportes=json.dumps({"pdf_leidos": 3}), eps="NUEVA EPS"
        )
        sin_nada = _glosa(2, dictamen="x", eps="ENTIDAD QUE NO ESTA EN LA MALLA")
        filas = {f.glosa: f for f in _armar(con_todo, sin_nada).por_radicar}
        assert filas["GL-1"].riesgo < filas["GL-2"].riesgo
        assert "Sin soportes PDF" in filas["GL-2"].por_donde
        assert "Sin soportes PDF" not in filas["GL-1"].por_donde

    def test_ordenado_por_la_plata_en_riesgo(self):
        r = _armar(
            _glosa(1, dictamen="x", valor_objetado=10_000.0),
            _glosa(2, dictamen="x", valor_objetado=900_000.0),
        )
        assert [f.glosa for f in r.por_radicar] == ["GL-2", "GL-1"]


# ── 2 · Plata escondida ───────────────────────────────────────────────────


class TestPlataEscondida:
    def test_extemporanea_aceptada(self):
        g = _glosa(1, dias_radicacion_dgh=35, valor_aceptado=40_000.0, estado="ACEPTADA")
        (h,) = [h for h in _armar(g).hallazgos if h.tipo == rc.EXT_ACEPTADA]
        assert h.plata == 40_000
        assert "35 días hábiles" in h.que_se_ve and "$40.000" in h.que_se_ve
        assert "art. 57 de la Ley 1438" in h.regla

    def test_a_una_aseguradora_nunca_se_le_alega(self):
        g = _glosa(1, eps="SEGUROS BOLIVAR", dias_radicacion_dgh=40, valor_aceptado=5_000.0)
        assert rc.EXT_ACEPTADA not in _tipos(_armar(g), "GL-1")

    def test_extemporanea_sin_alegar_antes_y_despues_de_radicar(self):
        antes = _glosa(1, dias_radicacion_dgh=30, dictamen="<p>defensa</p>")
        despues = _glosa(2, dias_radicacion_dgh=30, dictamen="<p>defensa</p>", estado="RESPONDIDA")
        alegada = _glosa(3, dias_radicacion_dgh=30, dictamen="<p>GLOSA EXTEMPORÁNEA</p>")
        r = _armar(antes, despues, alegada)
        por_ref = {h.glosa: h for h in r.hallazgos if h.tipo == rc.EXT_SIN_ALEGAR}
        assert set(por_ref) == {"GL-1", "GL-2"}
        assert "RE9502" in por_ref["GL-1"].que_hacer
        assert "mesa" in por_ref["GL-2"].que_hacer

    def test_plazo_del_hus_vencido(self):
        g = _glosa(1, fecha_recepcion=datetime(2026, 10, 1), valor_objetado=250_000.0)
        (h,) = [h for h in _armar(g).hallazgos if h.tipo == rc.VENCIDA]
        assert h.plata == 250_000
        assert "Vencido hace" in h.que_se_ve and "No tiene respuesta escrita" in h.que_se_ve
        assert "Ley 1438 de 2011, art. 57" in h.regla
        assert "hasta la radicación de la respuesta ante la entidad" in h.regla

    def test_las_vencidas_van_en_tres(self):
        """Primera corrida en el PC (04-12-2026): de 6.330 vencidas, 192 estaban en
        «requiere soportes» y casi todas las demás tenían respuesta, sin la fecha de
        radicación. Cada clase pide algo distinto. El letrero de «pendiente» no es un
        escrito."""
        llegada = dict(fecha_recepcion=datetime(2026, 10, 1))
        r = _armar(
            _glosa(1, **llegada),
            _glosa(2, dictamen=LETRERO_SOPORTES, estado="REQUIERE_SOPORTES", **llegada),
            _glosa(3, dictamen="x", workflow_state="REQUIERE_SOPORTES", **llegada),
            _glosa(4, dictamen="x", estado="RESPONDIDA", **llegada),
            _glosa(5, dictamen="x", estado="EXTEMPORANEA", **llegada),
            _glosa(6, dictamen=LETRERO_IMPORTADOR, estado="RADICADA", **llegada),
        )
        vencidas = {
            h.glosa: h
            for h in r.hallazgos
            if h.tipo in (rc.VENCIDA, rc.VENCIDA_SIN_SOPORTES, rc.VENCIDA_SIN_RADICAR)
        }
        assert {ref: h.tipo for ref, h in vencidas.items()} == {
            "GL-1": rc.VENCIDA,
            "GL-2": rc.VENCIDA_SIN_SOPORTES,
            "GL-3": rc.VENCIDA_SIN_SOPORTES,
            "GL-4": rc.VENCIDA_SIN_RADICAR,
            "GL-5": rc.VENCIDA_SIN_RADICAR,
            "GL-6": rc.VENCIDA,
        }
        assert "«requiere soportes»" in vencidas["GL-2"].que_se_ve
        assert "letrero" in vencidas["GL-6"].que_se_ve
        sin_radicar = vencidas["GL-4"]
        assert "estado RESPONDIDA" in sin_radicar.que_se_ve
        assert "Marcar radicada" in sin_radicar.que_hacer
        assert "Radicar respuestas por entidad" in sin_radicar.que_hacer
        assert "soportes" in vencidas["GL-2"].que_hacer
        resumen = {(m, q): c for m, q, c in r.resumen()}
        assert resumen[("2 · Plata escondida", f"{rc.VENCIDA_SIN_RADICAR}: casos")] == 2

    def test_con_la_fecha_de_radicacion_no_hay_vencida(self):
        """El plazo del HUS se cumple con la fecha en que la respuesta se radicó ante la
        entidad (PU-30.2): con ella la glosa sale de aquí, así se haya radicado tarde."""
        g = _glosa(
            1,
            dictamen="x",
            estado="RESPONDIDA",
            fecha_recepcion=datetime(2026, 9, 1),
            radicado_en=datetime(2026, 11, 20, 15),
        )
        tipos = _tipos(_armar(g), "GL-1")
        assert not tipos & {rc.VENCIDA, rc.VENCIDA_SIN_SOPORTES, rc.VENCIDA_SIN_RADICAR}

    def test_marcada_radicada_sale_de_las_vencidas(self):
        """«Marcar radicada» deja la glosa en RADICADA_EN_EPS: ya no corre contra el reloj."""
        g = _glosa(
            1, dictamen="x", workflow_state="RADICADA_EN_EPS", fecha_recepcion=datetime(2026, 10, 1)
        )
        tipos = _tipos(_armar(g), "GL-1")
        assert not tipos & {rc.VENCIDA, rc.VENCIDA_SIN_SOPORTES, rc.VENCIDA_SIN_RADICAR}

    def test_doble_glosa_en_dos_llegadas(self):
        comun = dict(factura="HUS0000560000", cups_servicio="890202")
        primera = _glosa(1, fecha_recepcion=datetime(2026, 10, 1), consecutivo_dgh="A1", **comun)
        segunda = _glosa(2, fecha_recepcion=datetime(2026, 11, 3), consecutivo_dgh="B7", **comun)
        dobles = [h for h in _armar(primera, segunda).hallazgos if h.tipo == rc.DOBLE]
        assert [h.glosa for h in dobles] == ["GL-2"]
        assert "GL-1" in dobles[0].que_se_ve

    def test_en_el_mismo_documento_no_es_doble(self):
        comun = dict(
            factura="HUS0000560000",
            cups_servicio="890202",
            fecha_recepcion=datetime(2026, 10, 1),
            consecutivo_dgh="A1",
        )
        r = _armar(_glosa(1, **comun), _glosa(2, **comun))
        assert not [h for h in r.hallazgos if h.tipo == rc.DOBLE]

    def test_sin_saber_de_donde_vino_no_se_marca(self):
        comun = dict(factura="HUS0000560000", cups_servicio="890202")
        r = _armar(
            _glosa(1, fecha_recepcion=datetime(2026, 10, 1), consecutivo_dgh="A1", **comun),
            _glosa(2, **comun),
        )
        assert not [h for h in r.hallazgos if h.tipo == rc.DOBLE]

    def test_glosado_por_encima_de_la_factura(self):
        r = _armar(
            _glosa(1, factura="HUS0000570000", valor_objetado=600_000.0, valor_factura=500_000.0),
            _glosa(2, factura="HUS0000570000", valor_objetado=300_000.0, valor_factura=500_000.0),
            # La ratificación repite la glosa: no se suma.
            _glosa(
                3,
                factura="HUS0000570000",
                valor_objetado=600_000.0,
                valor_factura=500_000.0,
                estado="RATIFICADA",
            ),
        )
        (h,) = [h for h in r.hallazgos if h.tipo == rc.POR_ENCIMA]
        assert h.plata == 400_000
        assert h.glosa == "GL-1 y 1 más"
        assert "$900.000" in h.que_se_ve and "$500.000" in h.que_se_ve

    def test_sin_el_valor_de_la_factura_no_se_compara(self):
        g = _glosa(1, valor_objetado=900_000.0, valor_factura=0.0)
        assert rc.POR_ENCIMA not in _tipos(_armar(g), "GL-1")

    def test_notas_credito(self):
        sin_nota = _glosa(1, valor_aceptado=100_000.0, estado="ACEPTADA")
        distinta = _glosa(
            2,
            valor_aceptado=100_000.0,
            estado="ACEPTADA",
            numero_nota_credito="NC-1",
            valor_nota_credito=80_000.0,
        )
        # Lo escrito en «aceptado» sin respuesta ni estado de aceptada no es una aceptación.
        borrador = _glosa(3, valor_aceptado=100_000.0)
        r = _armar(sin_nota, distinta, borrador)
        assert rc.SIN_NOTA in _tipos(r, "GL-1")
        (h,) = [h for h in r.hallazgos if h.tipo == rc.NOTA_DISTINTA]
        assert (h.glosa, h.plata) == ("GL-2", 20_000)
        assert rc.SIN_NOTA not in _tipos(r, "GL-3")

    def test_ordenados_por_la_plata(self):
        r = _armar(
            _glosa(1, fecha_recepcion=datetime(2026, 10, 1), valor_objetado=10_000.0),
            _glosa(2, fecha_recepcion=datetime(2026, 10, 1), valor_objetado=90_000.0),
        )
        assert [h.glosa for h in r.hallazgos] == ["GL-2", "GL-1"]


# ── 3 · Contratos ─────────────────────────────────────────────────────────


class TestContratos:
    def test_lo_que_falta_por_entidad(self):
        r = _armar(
            _glosa(1, eps="NUEVA EPS"),
            _glosa(2, eps="ENTIDAD QUE NO ESTA EN LA MALLA"),
            en_el_motor_de=lambda p: {"pdf": True, "clausulas": 12} if p == "NUEVA EPS" else {},
        )
        filas = {c.pagador: c for c in r.contratos}
        nueva = filas["NUEVA EPS"]
        assert nueva.malla_estado == "Vigente" and nueva.malla_contrato
        assert (nueva.pdf, nueva.clausulas, nueva.glosas_tarifa) == ("Sí", 12, 1)
        assert nueva.que_falta == ""
        otra = filas["ENTIDAD QUE NO ESTA EN LA MALLA"]
        assert otra.malla_estado == "No está"
        assert "sin un contrato pactado" in otra.que_falta
        # Primero las que tienen algo por resolver.
        assert r.contratos[0].pagador == "ENTIDAD QUE NO ESTA EN LA MALLA"

    def test_a_una_aseguradora_no_se_le_pide_contrato(self):
        """Las aseguradoras y las ARL no tienen contrato pactado: así las trata el motor
        (`es_aseguradora_o_arl`, MG-30). Que no estén en la malla no es algo por resolver."""
        r = _armar(_glosa(1, eps="SEGUROS BOLIVAR"))
        (fila,) = r.contratos
        assert (fila.malla_estado, fila.que_falta) == ("No está", "")

    def test_sin_pdf_lo_pide_y_sin_clausulas_lo_dice(self):
        sin_pdf = _armar(_glosa(1), en_el_motor_de=lambda p: {})
        assert "Cargar el PDF del contrato" in sin_pdf.contratos[0].que_falta
        sin_clausulas = _armar(_glosa(1), en_el_motor_de=lambda p: {"pdf": True})
        assert "sin cláusulas" not in sin_clausulas.contratos[0].que_falta
        assert "no tiene sus cláusulas extraídas" in sin_clausulas.contratos[0].que_falta

    def test_el_tarifario_se_pide_solo_si_la_tarifa_es_pactada(self):
        fila = rc.ContratoDelPagador(
            "X", 1, 1.0, 1, 1.0, "Vigente", "1", "rige", "TARIFAS PACTADAS", "Sí", 3, 0, 0, ""
        )
        assert "tarifario pactado" in rc._que_falta(fila, "vigente", "PACTADA")
        assert "tarifario pactado" not in rc._que_falta(fila, "vigente", "SOAT")

    def test_los_contratos_que_se_acaban(self):
        filas = rc.contratos_por_vencer(HOY)
        assert filas == sorted(filas, key=lambda f: f.dias)
        for f in filas:
            assert f.dias <= 60
            assert "renegociar" in f.situacion or "prórroga" in f.situacion


# ── 4 · La mesa, por entidad ──────────────────────────────────────────────


class TestLaMesa:
    def test_cada_peso_va_a_un_solo_monton(self):
        r = _armar(
            _glosa(1, codigo_respuesta="RE9901", estado="RESPONDIDA"),  # defender
            _glosa(2, valor_aceptado=40_000.0, estado="PARCIALMENTE_ACEPTADA"),  # en parte
            _glosa(3, codigo_glosa="CL0201"),  # el médico
            _glosa(4),  # tarifa sin trámite: revisar
            _glosa(5, estado="LEVANTADA"),  # ya no está en disputa
        )
        (m,) = r.mesa
        assert (m.glosas, m.defender, m.aceptadas, m.medico, m.revisar) == (4, 1, 1, 1, 1)
        assert m.plata == 400_000
        assert m.plata_defender == 100_000 + 60_000
        assert m.plata_aceptada == 40_000
        assert m.plata_defender + m.plata_aceptada + m.plata_medico + m.plata_revisar == m.plata
        assert 0 < m.recuperable < m.plata - m.plata_aceptada

    def test_la_contestada_sin_fecha_del_escrito_se_defiende(self):
        """El diagnóstico del PC (04-12-2026): las 5.314 glosas en «revisar» no tenían la
        fecha del escrito. Con el escrito, la mesa ya sabe que el HUS las defendió; con el
        letrero, no hay respuesta y salen por el tipo de glosa."""
        r = _armar(
            _glosa(1, dictamen="<p>La E.S.E. HUS no acepta la glosa.</p>", estado="RESPONDIDA"),
            _glosa(2, dictamen=LETRERO_IMPORTADOR, estado="RESPONDIDA"),
        )
        (m,) = r.mesa
        assert (m.defender, m.revisar) == (1, 1)
        sugerencias = {d.glosa: d.sugerencia for d in r.glosas_mesa}
        assert sugerencias == {
            "GL-1": "No aceptar: pedir que la EPS levante",
            "GL-2": "Revisar antes de decidir",
        }
        (d,) = [d for d in r.glosas_mesa if d.glosa == "GL-1"]
        assert "el motor no guardó la fecha del escrito" in d.por_que

    def test_con_nota_por_menos_de_lo_objetado_el_resto_se_defiende(self):
        """La mesa sugiere «aceptar» porque hay nota crédito, pero el HUS aceptó 90.000
        de 150.000: los 60.000 restantes no se aceptaron."""
        g = _glosa(
            1,
            valor_objetado=150_000.0,
            valor_aceptado=90_000.0,
            estado="PARCIALMENTE_ACEPTADA",
            numero_nota_credito="NC-501",
        )
        (m,) = _armar(g).mesa
        assert (m.aceptadas, m.plata_aceptada, m.plata_defender) == (1, 90_000, 60_000)
        assert m.recuperable > 0

    def test_la_aceptada_del_todo_no_se_recupera(self):
        r = _armar(_glosa(1, codigo_respuesta="RE9702", valor_aceptado=100_000.0))
        assert (r.mesa[0].aceptadas, r.mesa[0].recuperable) == (1, 0)

    def test_el_historial_de_las_mesas_cerradas(self):
        pedidos = []

        def historial(pagador, nit, codigos):
            pedidos.append((pagador, nit, codigos))
            return {"TA0801": {"LEVANTADA": 3, "RATIFICADA": 1}}

        r = _armar(_glosa(1, tercero_nit="900156264"), historial_de=historial)
        assert pedidos == [("NUEVA EPS", "900156264", {"TA0801"})]
        assert (
            r.mesa[0].historial == "4 renglones de los mismos códigos: 3 levantadas, 1 ratificadas."
        )
        assert "3 mesa(s)" not in r.glosas_mesa[0].por_que
        assert "levantada 3" in r.glosas_mesa[0].por_que

    def test_el_detalle_no_repite_lo_de_los_soportes(self):
        r = _armar(_glosa(1))
        (d,) = r.glosas_mesa
        assert d.sugerencia == "Revisar antes de decidir"
        assert "soportes" not in d.por_que.lower()


# ── 5 · Los tiempos ───────────────────────────────────────────────────────


class TestLosTiempos:
    def test_por_entidad_y_por_gestor(self):
        r = _armar(
            # A tiempo: recibida el 10-11, radicada el 20-11.
            _glosa(
                1,
                fecha_recepcion=datetime(2026, 11, 10),
                radicado_en=datetime(2026, 11, 20, 15),
                estado="RESPONDIDA",
            ),
            # Tarde: recibida el 01-09, radicada el 20-11.
            _glosa(
                2,
                fecha_recepcion=datetime(2026, 9, 1),
                radicado_en=datetime(2026, 11, 20, 15),
                estado="RESPONDIDA",
            ),
            # Vencida sin responder.
            _glosa(3, fecha_recepcion=datetime(2026, 10, 1), valor_objetado=70_000.0),
            # La entidad glosó a los 30 días hábiles y no ha decidido una respuesta de agosto.
            _glosa(
                4,
                fecha_radicacion_factura=datetime(2026, 7, 1),
                fecha_recepcion=datetime(2026, 8, 12),
                radicado_en=datetime(2026, 8, 20, 15),
                estado="RESPONDIDA",
            ),
            _glosa(5, gestor_nombre="OTRO GESTOR"),
        )
        (t,) = r.tiempos_pagador
        assert (t.glosas, t.hus_a_tiempo, t.hus_tarde, t.hus_vencidas) == (5, 2, 1, 1)
        assert t.hus_vencidas_sin_escrito == 1
        resumen = {(m, q): c for m, q, c in r.resumen()}
        base = ("5 · Los tiempos", "HUS: respuestas con fecha de radicación (la base del %)")
        assert resumen[base] == 3
        assert t.hus_plata_vencida == 70_000
        assert t.hus_porcentaje == round(2 / 3 * 100, 1)
        assert t.eps_formulo_tarde == 1
        # Sin los días de Cartera, el motor no la contesta como extemporánea.
        assert t.eps_formulo_tarde_regla == 0
        # La de agosto pasó sus 10 días hábiles sin decisión. Las dos radicadas el 20-11
        # tienen hasta hoy, 04-12: su plazo sigue corriendo.
        assert (t.eps_sin_decidir, t.eps_plata_sin_decidir) == (1, 100_000)
        gestores = {g.nombre: g for g in r.tiempos_gestor}
        assert gestores["GESTOR DE PRUEBA"].glosas == 4
        assert gestores["OTRO GESTOR"].hus_porcentaje is None

    def test_el_letrero_cuenta_como_sin_escrito(self):
        llegada = dict(fecha_recepcion=datetime(2026, 10, 1))
        r = _armar(
            _glosa(1, dictamen=LETRERO_IMPORTADOR, **llegada),
            _glosa(2, dictamen="<p>La E.S.E. HUS no acepta la glosa.</p>", **llegada),
        )
        (t,) = r.tiempos_pagador
        assert (t.hus_vencidas, t.hus_vencidas_sin_escrito) == (2, 1)

    def test_glosada_tarde_por_el_reloj_y_por_los_dias_de_cartera(self):
        """Las dos cuentas de «glosó tarde»: la del reloj (fecha de radicación de la factura
        y de recepción de la glosa) y la de la regla con que el motor contesta (los días de
        Cartera, CO-04). La primera corrida en el PC dio 1.957 y 1.885."""
        tarde = dict(
            fecha_radicacion_factura=datetime(2026, 7, 1), fecha_recepcion=datetime(2026, 8, 12)
        )
        r = _armar(
            _glosa(1, dias_radicacion_dgh=30, **tarde),
            _glosa(2, **tarde),
            # Una aseguradora: el reloj la cuenta, la regla nunca (MG-30).
            _glosa(3, eps="SEGUROS BOLIVAR", dias_radicacion_dgh=30, **tarde),
        )
        por_entidad = {t.nombre: t for t in r.tiempos_pagador}
        assert (
            por_entidad["NUEVA EPS"].eps_formulo_tarde,
            por_entidad["NUEVA EPS"].eps_formulo_tarde_regla,
        ) == (2, 1)
        assert (
            por_entidad["SEGUROS BOLIVAR"].eps_formulo_tarde,
            por_entidad["SEGUROS BOLIVAR"].eps_formulo_tarde_regla,
        ) == (1, 0)
        resumen = {(m, q): c for m, q, c in r.resumen()}
        clave = ("5 · Los tiempos", "Entidades: de esas, extemporáneas por los días de Cartera")
        assert resumen[clave] == 1


# ── Casos borde y el resumen ──────────────────────────────────────────────


class TestCasosBorde:
    def test_sin_glosas(self):
        r = _armar()
        assert r.glosas == 0
        assert (r.por_radicar, r.hallazgos, r.contratos, r.mesa, r.tiempos_pagador) == (
            [],
            [],
            [],
            [],
            [],
        )
        resumen = dict(((m, q), c) for m, q, c in r.resumen())
        assert resumen[("5 · Los tiempos", "HUS: % de respuestas a tiempo")] == "sin dato"

    def test_glosa_en_cero_y_fechas_al_reves(self):
        g = _glosa(
            1,
            valor_objetado=0.0,
            dictamen="x",
            fecha_radicacion_factura=datetime(2026, 11, 20),
            fecha_recepcion=datetime(2026, 11, 1),
        )
        r = _armar(g)
        assert r.glosas == 1
        assert r.por_radicar[0].plata_en_riesgo == 0
        assert not [h for h in r.hallazgos if h.tipo in (rc.DOBLE, rc.POR_ENCIMA)]

    def test_datos_rotos_no_tumban_la_lectura(self):
        g = _glosa(
            1,
            valor_objetado="no es un número",
            veredicto_motivos="{no es json",
            veredicto_soportes="[]",
            score=None,
        )
        assert _armar(g).glosas == 1

    def test_el_resumen_trae_las_cinco_miradas(self):
        miradas = {m for m, _q, _c in _armar(_glosa(1)).resumen()}
        assert miradas == {
            "1 · La EPS lee primero",
            "2 · Plata escondida",
            "3 · Contratos",
            "4 · La mesa",
            "5 · Los tiempos",
        }

    def test_aligerar_guarda_lo_que_se_usa_y_no_el_escrito(self):
        g = _glosa(1, dictamen="<p>" + "x" * 50_000 + " EXTEMPORÁNEA</p>")
        liviana = rc.aligerar(g)
        assert liviana.dictamen == "EXTEMPOR"
        assert rc.aligerar(_glosa(2, dictamen="<p>defensa</p>")).dictamen == "(escrito)"
        assert rc.aligerar(_glosa(3)).dictamen == ""
        assert not hasattr(liviana, "paciente")
        assert not hasattr(liviana, "texto_glosa_original")

    @pytest.mark.parametrize("estado", sorted(rc.DEFINITIVOS))
    def test_lo_definitivo_no_esta_en_disputa(self, estado):
        assert not rc.en_disputa(_glosa(1, estado=estado))

    def test_la_respuesta_radicada_y_la_aceptada_en_parte_siguen_en_disputa(self):
        assert rc.en_disputa(_glosa(1, estado="RADICADA_EN_EPS"))
        assert rc.en_disputa(_glosa(2, estado="PARCIALMENTE_ACEPTADA"))
