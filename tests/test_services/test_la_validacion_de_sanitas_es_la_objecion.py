"""SANITAS: en la «Glosa Calculada», lo que objeta es la «Validacion» (16-12-2026).

Caso real: HUS0000585496 (SANITAS), 22 renglones, vencía el 16-12-2026. «Analizar
todos» dejó 21 de 22 escritos NO LISTO con «Responde a otra cosa». El sistema de SANITAS
escribe en la observación de cada renglón la misma ficha:

    «Glosa Calculada Afiliado - Tipo y Numero de Identificacion del Afiliado: (CC,
     <documento>, <nombre del paciente>), Fecha Atencion: (10/10/2026), Procedimiento:
     (461301), Validacion: (PRESTACION NO SE ENCUENTRA CONTRATADA)»

y el freno tomaba la ficha entera como la objeción: le pedía al escrito trece palabras
—CALCULADA, AFILIADO, TIPO, NUMERO, IDENTIFICACION, FECHA y el nombre del paciente—, que
ningún escrito debe llevar. El nombre del paciente le llegaba además a la IA como «lo que
la entidad objeta».

Pero en las CO2301 el freno tenía razón en el fondo: SANITAS no alegó que el servicio
estuviera fuera del plan de beneficios, sino «PRESTACION NO SE ENCUENTRA CONTRATADA» y
«NO EXISTE CONVENIO PARA EL PRESTADOR INGRESADO», y el escrito defendía el plan de
beneficios. Con el arreglo, la objeción es la frase de la «Validacion», y ese escrito
sigue NO LISTO por lo que de verdad le falta. En la SO2103, que trae solo la ficha, no
hay nada propio que exigir.

El documento y el nombre de aquí son inventados.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.services import escrito_cambiado as ec
from app.services import glosa_service as gs
from app.services.escrito_del_dictamen import cambiar_el_escrito
from app.services.lo_que_pide_la_entidad import (
    el_escrito_contesta,
    instruccion_para_la_ia,
    lo_que_echa_de_menos,
    observacion_de_la_entidad,
    por_que_no_contesta,
    validacion_de_la_glosa_calculada,
)

NOMBRE = "PEDRO PABLO PRUEBA PRUEBA"
DOCUMENTO = "1000000001"


def _co(servicio: str, cups: str, valor: str, tipo: str, codigo: str, validacion: str) -> str:
    return (
        "CO2301 - Los procedimientos no quirúrgicos relacionados en los soportes de cobro no "
        f"están incluidos en la respectiva cobertura - CUPS {cups} - {servicio} - Valor "
        f"objetado: $ {valor} - Glosa Calculada Afiliado - Tipo y Numero de Identificacion "
        f"del Afiliado: (CC, {DOCUMENTO}, {NOMBRE}), Fecha Atencion: (10/10/2026), "
        f"{tipo}: ({codigo}), Validacion: ({validacion})"
    )


COLOSTOMIA = _co(
    "COLOSTOMIA VIA ABIERTA", "461301", "3.185.000", "Procedimiento", "461301",
    "PRESTACION NO SE ENCUENTRA CONTRATADA",
)  # fmt: skip
REMIFENTANILO = _co(
    "REMIFENTANILO AMP X 2 MG", "1R1005521009100", "261.200", "Medicamento", "20297341-1",
    "NO EXISTE CONVENIO PARA EL PRESTADOR INGRESADO",
)  # fmt: skip
URETRORRAFIA = (
    "SO2103 - El número de la autorización de servicios y tecnologías en salud incluido en el "
    "RIPS no corresponde al servicio o tecnología prestada o facturada - CUPS 584103 - "
    "URETRORRAFIA PERINEAL - Valor objetado: $ 2.981.300 - GLOSA CALCULADA- Afiliado - Tipo y "
    f"Numero de Identificacion del Afiliado: (CEDULA DE CIUDADANIA, {DOCUMENTO}, {NOMBRE}), "
    "Fecha Atencion: (10/10/2026), Procedimiento: (584103)"
)

# Lo que escribió la IA en la HUS0000585496: defiende el plan de beneficios.
ESCRITO_DEL_PLAN = (
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE SERVICIO PRESUNTAMENTE NO COBIJADO POR EL PLAN DE "
    "BENEFICIOS, DADO QUE EL ÍTEM FACTURADO CORRESPONDE A UN SERVICIO INCLUIDO EN EL PLAN DE "
    "BENEFICIOS EN SALUD CON CARGO A LA UPC. FRENTE A LA GLOSA CO2301 POR $ 1.656.500, EL "
    "PROCEDIMIENTO FACTURADO SE ENCUENTRA INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD CON CARGO "
    "A LA UPC. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)
# El que se le dio a Yesid el 16-12 para «Corregir a mano»: contesta la validación.
ESCRITO_DE_LA_VALIDACION = (
    "ESE HUS NO ACEPTA LA GLOSA CO2301 POR $ 3.185.000. EN LA VALIDACIÓN DE LA GLOSA CALCULADA "
    "SOBRE EL AFILIADO, SANITAS ANOTA «PRESTACIÓN NO SE ENCUENTRA CONTRATADA» PARA LA "
    "COLOSTOMÍA VÍA ABIERTA (CUPS 461301). QUE NO HAYA CONTRATO O CONVENIO PARA ESA PRESTACIÓN "
    "NO ES CAUSA PARA NO PAGARLA: EL AFILIADO INGRESÓ POR URGENCIAS, Y «SU PRESTACIÓN NO "
    "REQUIERE CONTRATO NI ORDEN PREVIA» (LEY 100 DE 1993, ARTÍCULO 168). SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)


class TestLaValidacion:
    def test_se_lee_la_frase_de_la_validacion(self):
        obs, _ = observacion_de_la_entidad(COLOSTOMIA)
        assert validacion_de_la_glosa_calculada(obs) == "PRESTACION NO SE ENCUENTRA CONTRATADA"

    def test_la_ficha_sin_validacion_no_trae_nada_propio(self):
        obs, _ = observacion_de_la_entidad(URETRORRAFIA)
        assert validacion_de_la_glosa_calculada(obs) == ""

    def test_la_validacion_cortada_se_lee_hasta_donde_llega(self):
        assert (
            validacion_de_la_glosa_calculada("Glosa Calculada Afiliado - Validacion: (CODIGO DEL ")
            == "CODIGO DEL"
        )

    @pytest.mark.parametrize(
        "observacion",
        [
            "POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES DEL PROCEDIMIENTO LA SUTURA",
            "SE OBJETA LA VALIDACION: (SIN SOPORTE) DE LA FACTURA",
        ],
    )
    def test_lo_que_no_es_una_glosa_calculada_no_se_toca(self, observacion):
        assert validacion_de_la_glosa_calculada(observacion) is None


class TestElReclamo:
    def test_la_objecion_es_la_validacion_y_no_la_ficha(self):
        reclamo = lo_que_echa_de_menos(COLOSTOMIA)
        assert reclamo["objeto"] == "PRESTACION NO SE ENCUENTRA CONTRATADA"
        # «CONTRATADA» es justo lo que alega: aquí no es relleno. «ENCUENTRA» no cuenta.
        assert reclamo["claves"] == ["PRESTACION", "CONTRATADA"]
        assert reclamo["minimo"] == 2

    def test_el_paciente_y_la_ficha_no_son_claves(self):
        for texto in (COLOSTOMIA, REMIFENTANILO):
            claves = set(lo_que_echa_de_menos(texto)["claves"])
            assert not claves & {"PEDRO", "PABLO", "PRUEBA", "CALCULADA", "AFILIADO", "TIPO",
                                 "NUMERO", "IDENTIFICACION", "FECHA", "VALIDACION"}  # fmt: skip

    def test_la_del_medicamento(self):
        reclamo = lo_que_echa_de_menos(REMIFENTANILO)
        assert reclamo["claves"] == ["CONVENIO", "PRESTADOR", "INGRESADO"]
        assert reclamo["minimo"] == 2

    def test_la_so2103_sin_validacion_no_exige_la_ficha(self):
        # Antes pedía CALCULADA, AFILIADO, CEDULA, el nombre… La causal no trae una
        # fórmula reconocible: no hay reclamo propio que exigir.
        assert lo_que_echa_de_menos(URETRORRAFIA) == {}

    def test_a_la_ia_no_le_llega_el_paciente_como_la_objecion(self):
        instruccion = instruccion_para_la_ia(lo_que_echa_de_menos(COLOSTOMIA), COLOSTOMIA)
        assert "PRESTACION NO SE ENCUENTRA CONTRATADA" in instruccion
        assert NOMBRE not in instruccion and DOCUMENTO not in instruccion


class TestElEscrito:
    def test_el_que_defiende_el_plan_sigue_sin_contestar(self):
        reclamo = lo_que_echa_de_menos(COLOSTOMIA)
        assert not el_escrito_contesta(ESCRITO_DEL_PLAN, reclamo)
        aviso = por_que_no_contesta(ESCRITO_DEL_PLAN, reclamo)
        assert "PRESTACION NO SE ENCUENTRA CONTRATADA" in aviso
        assert "faltan PRESTACION, CONTRATADA" in aviso
        assert NOMBRE.split()[0] not in aviso

    def test_el_que_contesta_la_validacion_pasa(self):
        assert el_escrito_contesta(ESCRITO_DE_LA_VALIDACION, lo_que_echa_de_menos(COLOSTOMIA))

    def test_nombrar_una_sola_palabra_no_basta(self):
        reclamo = lo_que_echa_de_menos(COLOSTOMIA)
        assert not el_escrito_contesta("LA PRESTACIÓN DEL SERVICIO FUE OPORTUNA.", reclamo)


# «Corregir a mano» vuelve a mirar el recuadro con la misma regla (escrito_cambiado).
def _dictamen(escrito: str, *cola: str) -> str:
    return (
        '<div class="dictamen"><b>ARGUMENTACIÓN JURÍDICA</b>'
        '<div style="font-size:12px;line-height:1.9;color:#334155;white-space:pre-wrap;">'
        f"{escrito}</div></div>" + "".join(cola)
    )


def _glosa(texto_glosa: str, codigo: str):
    return SimpleNamespace(
        texto_glosa_original=texto_glosa,
        codigo_glosa=codigo,
        eps="SANITAS",
        valor_aceptado=0,
        estado="RADICADA",
        veredicto_soportes=None,
        cups_servicio="461301",
        servicio_descripcion="COLOSTOMIA VIA ABIERTA",
        concepto_glosa="Cobertura",
    )


MOTIVO = "Responde a otra cosa: no contesta lo que la entidad objeta"


class TestCorregirAMano:
    def _revisar(self, nuevo: str, texto_glosa: str, codigo: str):
        reclamo = lo_que_echa_de_menos(texto_glosa) or {"objeto": "X", "claves": ["X"]}
        anterior = _dictamen(
            ESCRITO_DEL_PLAN,
            gs.recuadro_no_contesta(por_que_no_contesta(ESCRITO_DEL_PLAN, reclamo)),
        )
        cambiado, puso = cambiar_el_escrito(anterior, nuevo, escapar=True)
        assert puso
        return ec.revisar(_glosa(texto_glosa, codigo), cambiado, dictamen_anterior=anterior)

    def test_el_escrito_que_contesta_la_validacion_queda_sin_el_freno(self):
        r = self._revisar(ESCRITO_DE_LA_VALIDACION, COLOSTOMIA, "CO2301")
        assert MOTIVO not in r.motivos

    def test_el_del_plan_sigue_frenado_con_lo_que_de_verdad_falta(self):
        r = self._revisar(ESCRITO_DEL_PLAN, COLOSTOMIA, "CO2301")
        assert MOTIVO in r.motivos
        assert "PRESTACION NO SE ENCUENTRA CONTRATADA" in r.dictamen
        assert NOMBRE not in r.dictamen
