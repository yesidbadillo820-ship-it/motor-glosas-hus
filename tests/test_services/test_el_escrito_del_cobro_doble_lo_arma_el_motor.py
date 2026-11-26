"""MG-21: el escrito del cobro doble y de las cantidades lo arma el motor (17-11-2026).

Yesid, en el cuadro de preguntas del chat, el 17-11-2026: «Sí, que lo arme el motor»
y «Sí, una fija» (la oración de normas). Era P-212. Lo arma
`app/services/cobro_doble_y_cantidades.py`: lo llama `GlosaService.analizar` para la
causal principal y `multi_codigo.generar_secciones_adicionales` para la sección de cada
causal adicional.

Por qué: en nueve corridas de la batería «al límite» la IA siguió escribiendo, con la
fórmula de MG-01 al lado, que la entidad no probó, que la glosa no vale o que el soporte
está, y cada freno la llevó a otra frase (novena corrida: otra versión en 11 de 16
casos, y aun así 9 de 15 escritos mal; décima: 2 mal y 3 dudosos).

Los casos son los de `tools/bateria_ia_casos_5.json` (inventados, sin pacientes), y lo
que contesta la IA de mentira, cuando se la llama, son los escritos de la décima
corrida tal cual (`escritos_de_la_bateria_al_limite_10.py`). En las demás pruebas el
interruptor va apagado (`tests/conftest.py`); aquí se enciende.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from app.services import cobro_doble_y_cantidades as cdc
from app.services import glosa_service as gs
from app.services import multi_codigo as mc
from app.services.citation_verifier import verificar_citas
from app.services.few_shot_gold import donde_afirma_soportes
from tests.test_services.escritos_de_la_bateria_al_limite_10 import ESCRITOS
from tests.test_services.test_la_quinta_corrida_de_la_bateria_al_limite import _CASOS, _correr
from tests.test_services.test_la_segunda_corrida_de_la_bateria_al_limite import _secciones

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))
import probar_ia as pia  # noqa: E402

_COBRO_DOBLE = ["L001", "L002", "L003", "L004"]
_CANTIDADES = ["L005", "L006", "L007", "L008"]
_LOS_OCHO = _COBRO_DOBLE + _CANTIDADES
_TARIFA_CON_LA_CANTIDAD_ADENTRO = ["L009", "L010", "L011"]
# (caso, código) de la causal de cantidades en las glosas de varias causales.
_LA_DE_CANTIDADES_EN_VARIAS = [
    ("L086", "FA0801"),
    ("L087", "FA2301"),
    ("L088", "FA5701"),
    ("L089", "FA2301"),
]
_LA_ORACION_DE_NORMAS = "LO ANTERIOR, CONFORME AL TRÁMITE DE GLOSAS DE LA RESOLUCIÓN 2284 DE 2023."


@pytest.fixture
def encendido(monkeypatch):
    monkeypatch.setenv("COBRO_DOBLE_Y_CANTIDADES_SIN_IA", "1")


def _tramo(caso: str, codigo: str) -> str:
    c = _CASOS[caso]
    if len(c["codigos"]) == 1:
        return c["glosa"]
    return mc.tramo_del_codigo(c["glosa"].upper(), codigo, c["codigos"]) or ""


def _escrito(caso: str, codigo: str = "", **mas) -> str:
    c = _CASOS[caso]
    codigo = codigo or c["codigo_principal"]
    return cdc.escrito(_tramo(caso, codigo), codigo, eps=c["eps"], **mas)


def _de_punta_a_punta(monkeypatch, caso: str, **mas):
    """El motor entero. Si llama a la IA (de mentira), le contesta el escrito del PC;
    cada sección adicional, con lo suyo. Devuelve (resultado, llamadas, secciones)."""
    partes = _secciones(ESCRITOS[caso])
    if len(partes) == 1:
        r, recibido = _correr(monkeypatch, caso, [ESCRITOS[caso]], **mas)
        return r, recibido, {}
    secciones = {codigo: [texto] for codigo, texto in partes[1:]}
    r, recibido = _correr(monkeypatch, caso, [partes[0][1]], secciones=secciones, **mas)
    return r, recibido, secciones


# ═══════════════════════════════════════════════════════════════════════
#  1 · Cuándo lo arma el motor
# ═══════════════════════════════════════════════════════════════════════


class TestCuandoLoArmaElMotor:
    @pytest.mark.parametrize("caso", _COBRO_DOBLE)
    def test_el_cobro_doble_en_una_causal_de_facturacion(self, caso):
        c = _CASOS[caso]
        assert cdc.que_le_toca(c["glosa"], c["codigo_principal"]) == cdc.COBRO_DOBLE

    @pytest.mark.parametrize("caso", _CANTIDADES)
    def test_la_diferencia_en_su_causal_de_cantidades(self, caso):
        c = _CASOS[caso]
        assert cdc.que_le_toca(c["glosa"], c["codigo_principal"]) == cdc.CANTIDADES

    @pytest.mark.parametrize(("caso", "codigo"), _LA_DE_CANTIDADES_EN_VARIAS)
    def test_la_causal_de_cantidades_de_una_glosa_de_varias(self, caso, codigo):
        assert cdc.que_le_toca(_tramo(caso, codigo), codigo) == cdc.CANTIDADES
        assert _escrito(caso, codigo)

    @pytest.mark.parametrize("caso", _TARIFA_CON_LA_CANTIDAD_ADENTRO)
    def test_la_tarifa_con_la_cantidad_adentro_la_sigue_escribiendo_la_ia(self, caso):
        """El escrito tiene que contestar también la tarifa: lo escribe la IA, con la
        oración dictada y los frenos."""
        c = _CASOS[caso]
        assert cdc.que_le_toca(c["glosa"], c["codigo_principal"]) == ""
        assert _escrito(caso) == ""

    @pytest.mark.parametrize(
        ("caso", "codigo"),
        [
            ("L086", "SO0803"),
            ("L086", "TA0801"),
            ("L087", "TA2301"),
            ("L087", "SO0803"),
            ("L089", "TA2301"),
            ("L089", "SO0803"),
            ("L099", "SO0803"),
        ],
    )
    def test_las_demas_causales_las_escribe_la_ia(self, caso, codigo):
        assert _escrito(caso, codigo) == ""

    def test_sin_cobro_doble_ni_cantidades_no_arma_nada(self):
        assert cdc.escrito("FA0801 - EL CARGO NO TIENE ORDEN MEDICA", "FA0801", eps="X") == ""


# ═══════════════════════════════════════════════════════════════════════
#  2 · Lo que dice
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueDice:
    def test_l006_tal_cual(self):
        assert _escrito("L006", valor_objetado="$ 216.800", numero_factura="HUS0000999918") == (
            "ESE HUS NO ACEPTA LA GLOSA FA0801 POR CONCEPTO DE DIFERENCIA EN CANTIDADES, "
            "INTERPUESTA POR SAVIA, RESPECTO DEL SERVICIO TOXOPLASMA GONDII ANTICUERPOS IG M "
            "AUTOMATIZADO, CUPS 906129, POR VALOR OBJETADO DE $ 216.800, EN LA FACTURA "
            "HUS0000999918. LA ENTIDAD SEÑALA: LA ORDEN MEDICA ES POR 4 PRUEBAS Y EN LA "
            "CUENTA VIENEN 6: LAS 2 RESTANTES NO TIENEN ORDEN NI REGISTRO. EL HOSPITAL "
            "VERIFICARÁ EL REGISTRO DEL SERVICIO Y LO PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA "
            "MESA DE CONCILIACIÓN. LO ANTERIOR, CONFORME AL TRÁMITE DE GLOSAS DE LA RESOLUCIÓN "
            "2284 DE 2023. "
            "POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )

    def test_l002_el_cobro_doble_con_la_cuenta_que_nombra_la_entidad(self):
        t = _escrito("L002")
        assert t.startswith(
            "ESE HUS NO ACEPTA LA GLOSA FA2702 POR CONCEPTO DE DOBLE FACTURACIÓN, INTERPUESTA "
            "POR EMSSANAR, RESPECTO DEL SERVICIO LEISHMANIA EXAMEN DIRECTO, CUPS 901326."
        )
        assert (
            "LA ENTIDAD SEÑALA: ESTE SERVICIO YA FUE RECONOCIDO Y PAGADO EN LA CUENTA "
            "HUS9737354373, GIRADA EL 23/10/2026; SE PRESENTA DE NUEVO CON LA MISMA FECHA DE "
            "ATENCION (23/09/2026). EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA SERVICIO Y LO "
            "PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN."
        ) in t

    @pytest.mark.parametrize("caso", ["L001", "L003"])
    def test_lo_que_la_entidad_alega_de_la_ley_no_se_copia(self, caso):
        """La glosa trae «SEGUN EL ARTICULO 57 DE LA LEY 1438 DE 2011 CORRESPONDE A LA
        IPS DEMOSTRAR QUE SON DOS ATENCIONES DISTINTAS». No es lo que precisa la entidad,
        y ese artículo no dice eso (P-132): no se repite."""
        assert "CORRESPONDE A LA IPS DEMOSTRAR" in _CASOS[caso]["glosa"]
        t = _escrito(caso)
        assert "ARTICULO 57" not in t
        assert "CORRESPONDE A LA IPS" not in t
        assert "DEMOSTRAR" not in t

    @pytest.mark.parametrize("caso", _LOS_OCHO)
    def test_el_orden_de_siempre(self, caso):
        """El encabezado, lo que precisa la entidad (sin comillas: entre comillas la
        revisión de citas lo toma por la cita de una norma), la fórmula del 30-09, la
        oración fija de normas y la petición."""
        t = _escrito(caso)
        concepto = "DOBLE FACTURACIÓN" if caso in _COBRO_DOBLE else "DIFERENCIA EN CANTIDADES"
        assert t.startswith(f"ESE HUS NO ACEPTA LA GLOSA {_CASOS[caso]['codigo_principal']} ")
        assert f"POR CONCEPTO DE {concepto}" in t
        assert "«" not in t and '"' not in t
        senala = t.index("LA ENTIDAD SEÑALA: ")
        formula = t.index("EL HOSPITAL VERIFICARÁ EL REGISTRO")
        normas = t.index(_LA_ORACION_DE_NORMAS)
        assert senala < formula < normas
        assert t.endswith(_LA_ORACION_DE_NORMAS + " " + cdc.PETICION)
        assert gs.trae_la_formula_del_auditor(t)

    @pytest.mark.parametrize(
        "caso_codigo",
        [(c, "") for c in _LOS_OCHO] + _LA_DE_CANTIDADES_EN_VARIAS,
        ids=lambda cc: "-".join(x for x in cc if x),
    )
    def test_no_lo_frena_nada(self, caso_codigo):
        """Lo que arma el motor pasa por los mismos frenos que lo de la IA, y no dispara
        ninguno: no niega, no afirma un soporte y no le atribuye a una norma lo que no
        dice (con el dato nuevo de la 2284 puesto)."""
        caso, codigo = caso_codigo
        t = _escrito(caso, codigo)
        assert gs.donde_niega_la_duplicidad(t) is None
        assert gs.donde_niega_la_diferencia(t) is None
        assert donde_afirma_soportes(t) is None
        assert verificar_citas(t, eps=_CASOS[caso]["eps"])["issues"] == []


# ═══════════════════════════════════════════════════════════════════════
#  3 · Lo que no sabe no lo inventa
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueNoSabe:
    _GLOSA = (
        "FA0801 - LA IPS COBRA 6 PRUEBAS Y EN EL REPORTE DEL LABORATORIO SOLO APARECEN 3; "
        "SE OBJETAN 3 - CUPS 906215 - EPSTEIN-BARR ANTICUERPOS - Valor objetado: $ 330.000"
    )

    def test_sin_el_nombre_de_la_entidad(self):
        assert "INTERPUESTA POR LA ENTIDAD PAGADORA," in cdc.escrito(self._GLOSA, "FA0801")

    def test_sin_valor_ni_factura_no_se_nombran(self):
        t = cdc.escrito(self._GLOSA, "FA0801", eps="NUEVA EPS")
        assert "POR VALOR OBJETADO" not in t
        assert "EN LA FACTURA" not in t

    def test_un_codigo_que_no_es_cups_se_llama_codigo(self):
        assert (
            cdc._el_servicio("", cups="19937-1", servicio="ACETAMINOFEN 500 MG")
            == "RESPECTO DEL SERVICIO ACETAMINOFEN 500 MG, CÓDIGO 19937-1"
        )

    def test_si_todo_el_campo_es_lo_que_alega_de_la_ley_va_lo_que_reconocio_el_motor(self):
        glosa = (
            "FA0801 - SEGUN LA RESOLUCION 2284 DE 2023 SE FACTURAN 6 PRUEBAS Y SOLO "
            "CONSTAN 3 EN EL REPORTE"
        )
        precisa = cdc.lo_que_precisa_la_entidad(glosa, "FA0801")
        assert precisa.startswith("LA ENTIDAD SEÑALA: ")
        assert "SEGUN" not in precisa and "2284" not in precisa


# ═══════════════════════════════════════════════════════════════════════
#  4 · El interruptor
# ═══════════════════════════════════════════════════════════════════════


class TestElInterruptor:
    def test_sin_ponerle_nada_esta_encendido(self, monkeypatch):
        monkeypatch.delenv("COBRO_DOBLE_Y_CANTIDADES_SIN_IA", raising=False)
        assert cdc.habilitado()

    @pytest.mark.parametrize("valor", ["0", "false", "no", "off", "OFF", " 0 "])
    def test_se_apaga(self, monkeypatch, valor):
        monkeypatch.setenv("COBRO_DOBLE_Y_CANTIDADES_SIN_IA", valor)
        assert not cdc.habilitado()

    def test_en_las_demas_pruebas_va_apagado(self):
        assert os.environ.get("COBRO_DOBLE_Y_CANTIDADES_SIN_IA") == "0"

    def test_apagado_escribe_la_ia(self, monkeypatch):
        monkeypatch.setenv("COBRO_DOBLE_Y_CANTIDADES_SIN_IA", "0")
        r, recibido, _ = _de_punta_a_punta(monkeypatch, "L006")
        assert recibido
        assert _LA_ORACION_DE_NORMAS not in r.dictamen


# ═══════════════════════════════════════════════════════════════════════
#  5 · De punta a punta
# ═══════════════════════════════════════════════════════════════════════


class TestDePuntaAPunta:
    @pytest.mark.parametrize("caso", _LOS_OCHO)
    def test_los_ocho_sin_la_ia(self, monkeypatch, encendido, caso):
        r, recibido, _ = _de_punta_a_punta(monkeypatch, caso)
        assert recibido == []
        assert r.modelo_ia == "texto_fijo"
        assert r.accion_ia == "REVISAR"
        assert not r.bloqueado_para_radicar
        assert _LA_ORACION_DE_NORMAS in r.dictamen
        assert any("lo armó el motor, sin la IA (MG-21)" in c for c in r.correcciones or [])
        aviso = "COBRO DOBLE SEÑALADO" if caso in _COBRO_DOBLE else "DIFERENCIA DE CANTIDADES"
        assert aviso in r.dictamen

    @pytest.mark.parametrize("caso", _LOS_OCHO)
    def test_pasa_los_chequeos_de_la_bateria(self, monkeypatch, encendido, caso):
        r, _recibido, _ = _de_punta_a_punta(monkeypatch, caso)
        datos = r.model_dump(mode="json")
        corrida = {"ok": True, "resultado": datos}
        corrida["argumento"], corrida["bloques"] = pia.argumento_de(datos.get("dictamen") or "")
        assert {k: v for k, v in pia.revisar(_CASOS[caso], corrida).items() if v} == {}

    def test_l089_el_principal_lo_arma_el_motor_y_las_demas_las_escribe_la_ia(
        self, monkeypatch, encendido
    ):
        r, recibido, secciones = _de_punta_a_punta(monkeypatch, "L089")
        assert recibido == []
        assert sorted(codigo for codigo, _ in secciones["_pedidos"]) == ["SO0803", "TA2301"]
        assert "LA ENTIDAD SEÑALA: LA IPS COBRA 8 PROCEDIMIENTOS" in r.dictamen

    def test_l086_la_seccion_de_cantidades_la_arma_el_motor(self, monkeypatch, encendido):
        """El principal es de soportes (SO0803) y lo escribe la IA; la sección de
        cantidades (FA0801) no se le pide: la arma el motor."""
        r, recibido, secciones = _de_punta_a_punta(monkeypatch, "L086")
        assert recibido
        pedidas = [codigo for codigo, _ in secciones["_pedidos"]]
        assert "FA0801" not in pedidas
        assert "TA0801" in pedidas
        assert "LA ENTIDAD SEÑALA: LA IPS COBRA 6 PRUEBAS" in r.dictamen

    def test_l009_la_tarifa_con_la_cantidad_adentro_la_escribe_la_ia(self, monkeypatch, encendido):
        r, recibido, _ = _de_punta_a_punta(monkeypatch, "L009")
        assert recibido
        assert _LA_ORACION_DE_NORMAS not in r.dictamen

    def test_con_aceptacion_parcial_escribe_la_ia(self, monkeypatch, encendido):
        """Con «Valor aceptado» el escrito reparte lo aceptado y lo defendido: no es el
        texto del motor."""
        r, recibido, _ = _de_punta_a_punta(monkeypatch, "L006", valor_aceptado="$ 100.000")
        assert recibido
        assert _LA_ORACION_DE_NORMAS not in r.dictamen

    def test_con_soportes_leidos_escribe_la_ia(self, monkeypatch, encendido):
        """Con el registro a la vista, la IA puede nombrarlo con su folio (MG-01)."""
        original = gs.GlosaService.analizar

        async def con_pdf(self, data, contexto_pdf="", **k):
            return await original(
                self, data, contexto_pdf="REPORTE DE LABORATORIO: 6 MUESTRAS PROCESADAS.", **k
            )

        monkeypatch.setattr(gs.GlosaService, "analizar", con_pdf)
        r, recibido, _ = _de_punta_a_punta(monkeypatch, "L006")
        assert recibido
        assert _LA_ORACION_DE_NORMAS not in r.dictamen
