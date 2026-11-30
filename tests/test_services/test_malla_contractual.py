"""El contrato que regía el día del hecho — no el que esté cargado hoy.

Dos cosas que el sistema no sabía hacer y que cambian un dictamen:

1. Elegir por FECHA. `CONTRATOS_HUS` guardaba la vigencia como texto libre
   —'2025', '15/04/2026 — 14/04/2027'— y nadie la leía. Una atención de marzo
   de 2026 se defendía citando el contrato de FAMISANAR que empezó el 15 de
   abril: un contrato que no regía el día del hecho.

2. Manejar VARIOS contratos por pagador. COOSALUD tiene dos —subsidiado y
   contributivo, con fechas distintas— y el PPL tiene el original más un
   otrosí que lo extiende.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.services import malla_contractual as m


class TestVigenciaPorFecha:
    def test_famisanar_no_cubre_una_atencion_anterior_a_su_inicio(self):
        """El contrato arranca el 15-abr-2026. Marzo no está cubierto."""
        assert m.vigente("FAMISANAR", date(2026, 3, 20)) is None
        vigente = m.vigente("FAMISANAR", date(2026, 5, 20))
        assert vigente is not None
        assert vigente.numero == "S13103104958"

    def test_coosalud_resuelve_el_contrato_correcto_segun_el_regimen(self):
        """Dos contratos vigentes a la vez (malla del 18-11-2026: los dos hasta el
        30-04-2027). Con la malla del 28-07 el subsidiado terminaba el 30-04-2026 y
        toda glosa posterior salía con el contributivo, también la de un paciente
        del subsidiado. Ahora decide el régimen que dice el nombre."""
        dia = date(2026, 6, 15)
        assert m.vigente("COOSALUD CONTRIBUTIVO", dia).numero == "68001C00060340-24"
        assert m.vigente("COOSALUD EPS CONTRIBUTIVO", dia).numero == "68001C00060340-24"
        assert m.vigente("COOSALUD EPS-S", dia).numero == "68001S00060339-24"
        assert m.vigente("COOSALUD SUBSIDIADO", dia).numero == "68001S00060339-24"
        # Sin el régimen en el nombre, como antes: el primero de la malla.
        assert m.vigente("COOSALUD", dia).numero == "68001S00060339-24"
        assert m.vigente("COOSALUD", date(2027, 5, 1)) is None

    def test_el_ppl_usa_el_otrosi_para_2026(self):
        """Malla del 18-11-2026: el contrato original va hasta el 30-nov-2026 y el
        otrosí 26 desde el 01-01-2026 hasta el 31-07-2027. En 2026 rigen los dos y
        manda el otrosí, que empezó después."""
        assert m.vigente("PPL", date(2025, 6, 1)).numero == "IPS-001B-2022"
        assert "Otros" in m.vigente("PPL", date(2026, 3, 1)).numero

    def test_sin_contrato_ese_dia_devuelve_none(self):
        """No es un fallo de búsqueda: es un hecho que cambia la defensa."""
        assert m.vigente("PPL", date(2027, 8, 15)) is None

    def test_un_dia_sin_contrato_general_no_cae_en_el_de_oncologia(self):
        """30-11-2026 (malla del 18-11). La Policía general no tiene contrato entre
        el 16-08 y el 12-11-2026, y la de oncología sí (068-5-200171-26, desde el
        09-09). Una glosa de la Policía general de septiembre salía con el contrato
        de oncología: otro objeto y otro presupuesto."""
        assert m.vigente("POLICIA NACIONAL", date(2026, 9, 20)) is None
        assert m.vigente("POLICIA NACIONAL", date(2026, 11, 20)).numero == "068-5-200226-26"
        assert m.vigente("POLICIA NACIONAL", date(2026, 5, 5)).numero == "068-5-200004-26"
        oncologia = "DIRECCION DE SANIDAD POLICIA NACIONAL - SERVICIO ONCOLOGIA"
        assert m.vigente(oncologia, date(2026, 9, 20)).numero == "068-5-200171-26"

    def test_pagador_desconocido(self):
        assert m.vigente("EPS QUE NO EXISTE", date(2026, 7, 1)) is None
        assert m.contratos_de("EPS QUE NO EXISTE") == []


class TestElNombreQueEscribeLaEps:
    """La EPS no escribe el pagador como lo escribe contratación."""

    @pytest.mark.parametrize(
        "escrito,esperado",
        [
            ("DISPENSARIO", "DISPENSARIO MEDICO"),
            ("DSE EJERCITO", "DISPENSARIO MEDICO"),
            ("dispensario medico", "DISPENSARIO MEDICO"),
            ("SEGUROS AURORA / ARL", "AURORA"),
            ("PREVISORA", "FOMAG"),
            ("SUMIMEDICAL S.A.S", "SUMIMEDICAL"),
        ],
    )
    def test_reconoce_las_variantes(self, escrito, esperado):
        encontrados = m.contratos_de(escrito)
        assert encontrados, f"no reconoció '{escrito}'"
        assert encontrados[0].pagador == esperado

    def test_lo_especifico_no_lo_tapa_lo_general(self):
        """'POLICIA NACIONAL' no puede eclipsar a 'POLICIA NACIONAL ONCOLOGIA':
        son dos contratos con números y objetos distintos."""
        onco = m.contratos_de("POLICIA NACIONAL ONCOLOGIA")
        assert onco[0].numero == "068-5-200006-26"


class TestEstadoDeVigencia:
    """Facturar contra un contrato vencido es una glosa segura."""

    def test_al_1_de_diciembre_de_2026_hay_contratos_vencidos(self):
        e = m.estado_vigencia(date(2026, 12, 1))
        vencidos = {c["numero"] for c in e["vencidos"]}
        assert "440-DIGSA/DMBUG-2025" in vencidos  # Dispensario
        assert "FPS23-050" in vencidos  # SUMIMEDICAL
        assert "068-5-200004-26" in vencidos  # Policía, el de antes
        # Los que la malla del 18-11-2026 prorrogó hasta 2027 ya no.
        for numero in ("68001S00060339-24", "CSS009-2024", "02-01-06-00077-2017"):
            assert numero not in vencidos, numero

    def test_el_contrato_del_dispensario_vence_el_30_de_julio(self):
        """Es el mayor volumen del hospital: el aviso tiene que ser visible."""
        e = m.estado_vigencia(date(2026, 7, 29))
        disp = next(c for c in e["por_vencer"] if c["numero"] == "440-DIGSA/DMBUG-2025")
        assert disp["dias"] == 1
        assert disp["hasta_agotar_recurso"] is True

    def test_lo_indeterminado_no_se_cuenta_como_vencido(self):
        """FOMAG continúa hasta formalizar: no tiene fecha de terminación."""
        e = m.estado_vigencia(date(2026, 7, 29))
        indet = {c["pagador"] for c in e["indeterminados"]}
        assert "FOMAG" in indet
        assert "FOMAG" not in {c["pagador"] for c in e["vencidos"]}

    def test_el_aviso_llega_antes_de_que_se_venza(self):
        """Renegociar toma semanas; avisar el día que se acaba no sirve."""
        e = m.estado_vigencia(date(2026, 7, 29), dias_aviso=60)
        assert e["por_vencer"], "nadie avisó de nada"
        assert all(0 <= c["dias"] <= 60 for c in e["por_vencer"])

    def test_todos_los_contratos_quedan_clasificados(self):
        e = m.estado_vigencia(date(2026, 7, 29))
        total = (
            len(e["vencidos"])
            + len(e["por_vencer"])
            + len(e["vigentes"])
            + len(e["indeterminados"])
        )
        assert total == e["total"] == len(m.MALLA)


class TestLaMallaEstaCompleta:
    def test_cada_contrato_tiene_lo_minimo_para_citarlo(self):
        for c in m.MALLA:
            assert c.pagador.strip()
            assert c.tarifa_texto.strip(), c.pagador
            assert c.desde <= (c.hasta or date(2099, 1, 1)), c.pagador

    def test_el_factor_concuerda_con_el_descuento_del_texto(self):
        """Un factor mal puesto hace que la IA defienda una tarifa equivocada."""
        import re

        for c in m.MALLA:
            if c.factor is None:
                continue
            pct = re.search(r"-\s*(\d+)\s*%", c.tarifa_texto)
            if pct:
                esperado = 1 - int(pct.group(1)) / 100
                assert abs(c.factor - esperado) < 0.001, (
                    f"{c.pagador}: texto dice -{pct.group(1)}% y el factor es {c.factor}"
                )

    def test_las_exclusiones_estan_donde_la_malla_las_declara(self):
        """Que COOSALUD no cubra oncológicos cambia la defensa de esa glosa."""
        coosalud = m.contratos_de("COOSALUD")[0]
        assert any("oncol" in e.lower() for e in coosalud.exclusiones)
        compensar = m.contratos_de("COMPENSAR")[0]
        assert any("MAOS" in e for e in compensar.exclusiones)
