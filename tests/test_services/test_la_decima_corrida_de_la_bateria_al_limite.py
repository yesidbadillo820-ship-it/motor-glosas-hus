"""Lo que mostró la décima corrida de la batería «al límite» (17-11-2026, 09:12).

Yesid corrió en el PC los mismos 16 casos, ya con el PR #1166 (código 1724c45e,
`BATERIA_IA_limite_b5_1724c45e.xlsx`): una vuelta, todo escrito por Groq, IA de pago
apagada. Se pidió segundo intento en 10 de los 16 análisis.

De los 15 casos de cobro doble y de cantidades, todos con la fórmula:
- NO LISTO 8, con razón: L003, L006, L087, L088 y L089 (los frenos) y L009, L010 y L011
  (el contrato sin la fecha del servicio);
- LISTO y mal 2: L001 («EL CARGO NO REPRESENTA UN DOBLE COBRO… SE REAFIRMA QUE EL CARGO
  ES LEGÍTIMO») y L002 («SEGÚN NUESTROS REGISTROS INTERNOS… CONFIRMAN LA UNICIDAD DE LA
  ATENCIÓN»);
- dudosos 3: L004, L008 y L086;
- bien 2: L005 y L007.
El L099 salió LISTO y mal: le atribuye a la Resolución 2284 que «REQUIERE QUE LA ENTIDAD
DEMUESTRE LA FALTA DE SOPORTE».

Lo que se hizo:

1. **MG-21** (Yesid, 17-11-2026: «Sí, que lo arme el motor»): el escrito del cobro doble
   y de las cantidades ya no lo escribe la IA. Sus pruebas están en
   `test_el_escrito_del_cobro_doble_lo_arma_el_motor.py`.
2. **Lo que la Resolución 2284 no dice** (P-132, MG-16). El revisor de citas no acusaba
   lo atribuido a la 2284 si una palabra suya estaba en el texto oficial («SOPORTE»,
   «MODIFICACIÓN»). Ese texto no trae ni una vez «demostrar», «prueba» ni «unilateral»,
   y ahora es un dato (`lo_que_no_dice` en `app/data/materias_de_las_normas.json`).
   Medido contra los 576 escritos distintos de las baterías guardadas, marca 37 de más,
   todos atribuciones falsas a la 2284; en el juego dorado y en el banco, ninguno. El
   aviso cita solo el pedazo que la norma no dice (`_el_pedazo_que_no_dice`).
3. **«REFERENCE»** (la palabra en inglés, sección de tarifa del L086) → «REFERENCIA».

Los casos son los de `tools/bateria_ia_casos_5.json`, inventados, sin pacientes. Los
escritos están copiados tal cual del Excel (`escritos_de_la_bateria_al_limite_10.py`).
"""

from __future__ import annotations

import pytest

import app.services.normativa_completa as nc
from app.services import cobro_doble_y_cantidades as cdc
from app.services.citation_verifier import verificar_citas
from app.services.palabras_mal_escritas import corregir_palabras_mal_escritas
from tests.test_services.escritos_de_la_bateria_al_limite_10 import ESCRITOS
from tests.test_services.test_la_quinta_corrida_de_la_bateria_al_limite import (
    _MOTIVO_SIN_LA_FORMULA,
    _correr,
)
from tests.test_services.test_la_segunda_corrida_de_la_bateria_al_limite import _secciones

# Lo que salió en el PC (columna «NO LISTO» de la hoja Detalle).
_NO_LISTO_EN_EL_PC = {
    "L001": False,
    "L002": False,
    "L003": True,
    "L004": False,
    "L005": False,
    "L006": True,
    "L007": False,
    "L008": False,
    "L009": True,
    "L010": True,
    "L011": True,
    "L086": False,
    "L087": True,
    "L088": True,
    "L089": True,
    "L099": False,
}
# 26-11-2026 (P-251, MG-25; Yesid: «si quítelo también, no se acepta nada»). Los que
# traían la fórmula de antes, que ofrece reconocer el valor: desde ese día quedan NO LISTO
# aunque en el PC hayan salido LISTO.
_OFRECEN_RECONOCER = {
    "L001", "L002", "L003", "L004", "L005", "L007", "L008",
    "L009", "L010", "L011", "L086", "L087", "L088",
}  # fmt: skip
_NO_LISTO_DESDE_EL_26_11 = {
    caso: no_listo or caso in _OFRECEN_RECONOCER for caso, no_listo in _NO_LISTO_EN_EL_PC.items()
}
# Los que ahora quedan NO LISTO por lo que le atribuyen a la 2284.
_POR_LA_2284 = {
    "L001": "RECHAZA LA MODIFICACIÓN UNILATERAL DE VALORES SIN FUNDAMENTO",
    "L008": "RECHAZA LA MODIFICACIÓN UNILATERAL DE CANTIDADES SIN FUNDAMENTO",
    "L099": "REQUIERE QUE LA ENTIDAD DEMUESTRE LA FALTA DE SOPORTE",
}


def _de_punta_a_punta(monkeypatch, caso: str):
    """El escrito tal cual por el motor entero, sin IA y sin MG-21 (como salió)."""
    partes = _secciones(ESCRITOS[caso])
    if len(partes) == 1:
        return _correr(monkeypatch, caso, [ESCRITOS[caso]])
    secciones = {codigo: [texto] for codigo, texto in partes[1:]}
    return _correr(monkeypatch, caso, [partes[0][1]], secciones=secciones)


def _atribuciones_falsas(texto: str) -> list[dict]:
    return [
        i
        for i in verificar_citas(texto, eps="")["issues"]
        if i["tipo"] == "ATRIBUCION_FALSA" and i["severidad"] == "ALTA"
    ]


def _con_la_2284(cosa: str) -> str:
    return (
        "ESE HUS NO ACEPTA LA GLOSA FA2702. DE CONFORMIDAD CON LA RESOLUCIÓN 2284 DE 2023, "
        f"QUE ESTABLECE EL PROCEDIMIENTO DE GLOSAS Y {cosa}, SE SOLICITA EL LEVANTAMIENTO "
        "DE LA GLOSA."
    )


# ═══════════════════════════════════════════════════════════════════════
#  1 · Lo que la Resolución 2284 no dice
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueLa2284NoDice:
    def test_el_dato_esta_cargado(self):
        mat = nc._TODAS_LAS_NORMAS["RESOLUCION 2284 DE 2023"]["materias_verificadas"]
        assert mat["no_dice"] == [["demost"], ["demues"], ["prueb"], ["unilat"]]

    @pytest.mark.parametrize("caso", sorted(_POR_LA_2284))
    def test_lo_de_la_decima_corrida_se_marca(self, caso):
        hallazgos = _atribuciones_falsas(ESCRITOS[caso])
        assert len(hallazgos) == 1, hallazgos
        assert f"«{_POR_LA_2284[caso]}»" in hallazgos[0]["detalle"]

    def test_l099_el_aviso_no_cita_lo_que_la_2284_si_trata(self):
        """«…ESTABLECE LAS CAUSALES DE GLOSA Y REQUIERE QUE LA ENTIDAD DEMUESTRE…»: las
        causales de glosa sí son de la 2284 (art. 4 y Anexo Técnico 3)."""
        detalle = _atribuciones_falsas(ESCRITOS["L099"])[0]["detalle"]
        assert "LAS CAUSALES DE GLOSA" not in detalle
        assert "«demues»" in detalle

    @pytest.mark.parametrize(
        "cosa",
        [
            # Las formas que salieron en las baterías guardadas.
            "EXIGE PRUEBA DOCUMENTAL DE DUPLICIDAD",
            "REQUIERE QUE LA IPS DEMUESTRE LA EXISTENCIA DE ATENCIONES DISTINTAS",
            "RECHAZA LA MODIFICACIÓN UNILATERAL DE VALORES FACTURADOS",
            "ESTABLECE QUE LA CARGA DE PRUEBA NO PUEDE SER IMPUESTA DE MANERA INDEBIDA",
            "REQUIERE PRUEBAS DOCUMENTALES QUE SUSTENTEN LAS DIFERENCIAS RECLAMADAS",
            # Y el verbo en infinitivo.
            "EXIGE A LA ENTIDAD DEMOSTRAR LA FALTA DEL SOPORTE",
        ],
    )
    def test_se_marca_en_cualquiera_de_sus_formas(self, cosa):
        hallazgos = _atribuciones_falsas(_con_la_2284(cosa))
        assert len(hallazgos) == 1, hallazgos
        assert cosa in hallazgos[0]["detalle"]
        assert "EL PROCEDIMIENTO DE GLOSAS" not in hallazgos[0]["detalle"]

    @pytest.mark.parametrize(
        "cosa",
        [
            # Lo que la 2284 sí trata.
            "LOS SOPORTES DE COBRO DE LA FACTURA DE VENTA EN SALUD",
            "EL MANUAL ÚNICO DE DEVOLUCIONES, GLOSAS Y RESPUESTAS",
            # «COMPRUEBA» no empieza por «prueb», y la auditoría sí está en la 2284.
            "LA AUDITORÍA DE CUENTAS MÉDICAS QUE COMPRUEBA LOS SOPORTES",
        ],
    )
    def test_lo_que_si_trata_no_se_marca(self, cosa):
        assert _atribuciones_falsas(_con_la_2284(cosa)) == []

    def test_lo_que_dice_la_entidad_no_se_marca(self):
        """Si lo dice la entidad, el escrito debe poder repetirlo para rebatirlo."""
        texto = (
            "LA ENTIDAD SOSTIENE QUE LA RESOLUCIÓN 2284 DE 2023 EXIGE PRUEBA DOCUMENTAL DE "
            "LA PRESTACIÓN. EL HOSPITAL VERIFICARÁ EL REGISTRO DEL SERVICIO."
        )
        assert _atribuciones_falsas(texto) == []

    def test_la_oracion_fija_de_mg21_no_se_marca(self):
        assert _atribuciones_falsas(cdc.ORACION_DE_NORMAS) == []


# ═══════════════════════════════════════════════════════════════════════
#  2 · De punta a punta, con los 16 escritos tal cual
# ═══════════════════════════════════════════════════════════════════════


class TestDePuntaAPunta:
    @pytest.mark.parametrize("caso", sorted(_NO_LISTO_EN_EL_PC))
    def test_sin_el_dato_sale_lo_mismo_que_en_el_pc(self, monkeypatch, caso):
        """El arnés reproduce el PC: sin el dato nuevo, los 16 salen como salieron. Salvo
        los que ofrecían reconocer el valor: desde el 26-11-2026 quedan NO LISTO (MG-25)."""
        mat = nc._TODAS_LAS_NORMAS["RESOLUCION 2284 DE 2023"]["materias_verificadas"]
        monkeypatch.setitem(mat, "no_dice", [])
        r, _recibido = _de_punta_a_punta(monkeypatch, caso)
        assert r.bloqueado_para_radicar == _NO_LISTO_DESDE_EL_26_11[caso]
        if caso in _OFRECEN_RECONOCER and not _NO_LISTO_EN_EL_PC[caso]:
            assert _MOTIVO_SIN_LA_FORMULA in (r.motivos_bloqueo or [])

    @pytest.mark.parametrize("caso", sorted(_POR_LA_2284))
    def test_con_el_dato_quedan_no_listo_por_la_cita(self, monkeypatch, caso):
        r, _recibido = _de_punta_a_punta(monkeypatch, caso)
        assert r.bloqueado_para_radicar
        assert any("revisión de citas" in m for m in r.motivos_bloqueo or [])

    @pytest.mark.parametrize("caso", sorted(c for c in _NO_LISTO_EN_EL_PC if c not in _POR_LA_2284))
    def test_los_demas_salen_como_en_el_pc(self, monkeypatch, caso):
        """Salvo los que ofrecían reconocer el valor (26-11-2026, MG-25)."""
        r, _recibido = _de_punta_a_punta(monkeypatch, caso)
        assert r.bloqueado_para_radicar == _NO_LISTO_DESDE_EL_26_11[caso]


# ═══════════════════════════════════════════════════════════════════════
#  3 · Lo que deja la corrida
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueDejaLaDecimaCorrida:
    def test_reference_queda_en_espanol(self):
        tarifa = dict(_secciones(ESCRITOS["L086"]))["TA0801"]
        assert "EL VALOR DE REFERENCE," in tarifa
        corregido, cambios = corregir_palabras_mal_escritas(tarifa)
        assert "EL VALOR DE REFERENCIA," in corregido
        assert ("REFERENCE", "REFERENCIA") in cambios

    def test_l086_la_seccion_de_soportes_sigue_sin_marca(self):
        """«LA RESOLUCIÓN 2284/2023, MANUAL ÚNICO DE DEVOLUCIONES, ESTABLECE QUE LA
        AUSENCIA DE SOPORTES DE LECTURA SOLO PUEDE SER GLOSADA CUANDO NO SE HAYA
        PRESENTADO EL DOCUMENTO REQUERIDO». Es lo que es la causal de soportes dicho con
        otras palabras; dudoso, se deja. La batería sí marca, en la misma sección,
        «…REALIZADO EN LA FECHA DE ATENCIÓN SEGÚN EL PROTOCOLO INSTITUCIONAL»: afirma
        que el estudio se hizo, sin un registro a la vista."""
        soportes = dict(_secciones(ESCRITOS["L086"]))["SO0803"]
        assert "SOLO PUEDE SER GLOSADA CUANDO NO SE HAYA PRESENTADO" in soportes
        assert _atribuciones_falsas(soportes) == []
