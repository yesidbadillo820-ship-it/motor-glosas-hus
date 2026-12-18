"""SANITAS: la observación con las palabras pegadas (17-12-2026, HUS0000581265).

El auditor de SANITAS escribe a veces la observación sin un solo espacio:

    «seobjetatacdetoraxnojustfparaescalonamientoxenpteconductaqxdefinidatoracostomia…»

El freno «Responde a otra cosa» la leía por palabras, y eso era UNA palabra de más de cien
letras que el escrito tenía que nombrar: ningún escrito podía. Los cuatro renglones CL y SO
de la HUS0000581265 quedaron NO LISTO con la respuesta que el hospital dio en DGH, y lo
mismo le pasaba a cualquier escrito de la IA.

Ahora se mira al revés: cuáles palabras propias del escrito (cinco letras o más, sin las de
relleno ni las de la causal y el servicio) están dentro de la observación pegada. Con tres
basta; con dos si la observación es corta. Así el escrito que contesta pasa, y el que no,
sigue frenado y el aviso dice cuáles nombró y cuántas faltan.

Las observaciones son las de SANITAS en la HUS0000581265, que no traen datos del paciente.
Los escritos son cortos y armados para la prueba.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.services import escrito_cambiado as ec
from app.services import glosa_service as gs
from app.services.escrito_del_dictamen import cambiar_el_escrito
from app.services.lo_que_pide_la_entidad import (
    claves_que_nombra,
    el_escrito_contesta,
    instruccion_para_la_ia,
    lo_que_echa_de_menos,
    por_que_no_contesta,
)

PEGADA_TAC = (
    "seobjetatacdetoraxnojustfparaescalonamientoxenpteconductaqxdefinidatoracostomiacerrada"
    "sincomplicacionesestabilidadhemodinamicaymejoriapulmon"
)
PEGADA_RX = "seobjetarxhumeroayudadxnointerpretadapormedctratantenomodificaconductadetto"


def _renglon(codigo: str, cups: str, servicio: str, valor: str, observacion: str) -> str:
    """El texto del renglón como lo arma la pantalla (`cargarConceptoDeFactura`)."""
    return (
        f"{codigo} - Pertinencia de la ayuda diagnóstica - CUPS {cups} - {servicio} - "
        f"Valor objetado: $ {valor} - {observacion}"
    )


TAC = _renglon("CL0801", "879301", "TOMOGRAFIA COMPUTADA DE TORAX", "1.016.100", PEGADA_TAC)
RX = _renglon("SO0801", "873121", "RADIOGRAFIA DE HUMERO", "127.700", PEGADA_RX)

# Como la respuesta de DGH: justifica la tomografía al ingreso y nombra la toracostomía
# cerrada, pero no la conducta ya definida ni la estabilidad que alega SANITAS.
COMO_EN_DGH_TAC = (
    "ESE HUS NO ACEPTA GLOSA POR TOMOGRAFIA TORACOABDOMINAL, AYUDA DIAGNOSTICA QUE SE "
    "SOLICITA AL INGRESO POR EL TRAUMA PRESENTADO. CIRUGIA GENERAL INDICA TRASLADO A "
    "QUIROFANOS PARA REALIZAR TORACOSTOMIA CERRADA DERECHA."
)
CONTESTA_TAC = (
    COMO_EN_DGH_TAC + " LA TOMOGRAFIA SE SOLICITO CUANDO NO HABIA UNA CONDUCTA QUIRURGICA "
    "DEFINIDA: CON SUS HALLAZGOS SE DEFINIO LA TORACOSTOMIA."
)
COMO_EN_DGH_RX = (
    "ESE HUS NO ACEPTA GLOSA POR AYUDAS DIAGNOSTICAS Y PROCEDIMIENTO QX, SE REVISA Y SE "
    "EVIDENCIA EL SOPORTE DE SU REALIZACION."
)
CONTESTA_RX = (
    COMO_EN_DGH_RX + " CIRUGIA GENERAL, COMO MEDICO TRATANTE, INTERPRETO LOS HALLAZGOS Y CON "
    "ELLOS DEFINIO LA CONDUCTA."
)


class TestLaObservacionPegada:
    def test_se_reconoce_y_no_se_parte_en_palabras(self):
        reclamo = lo_que_echa_de_menos(TAC)
        assert reclamo["pegada"].startswith("SEOBJETATACDETORAX")
        assert reclamo["claves"] == []
        assert reclamo["minimo"] == 3
        assert reclamo["objeto"] == PEGADA_TAC

    def test_el_escrito_que_la_contesta_pasa(self):
        """Antes ningún escrito podía pasar: la clave era la observación entera."""
        reclamo = lo_que_echa_de_menos(TAC)
        assert el_escrito_contesta(CONTESTA_TAC, reclamo)
        assert {"CONDUCTA", "TORACOSTOMIA", "CERRADA"} <= set(
            claves_que_nombra(CONTESTA_TAC, reclamo)
        )

    def test_el_que_no_la_contesta_dice_cuales_nombro_y_cuantas_faltan(self):
        reclamo = lo_que_echa_de_menos(TAC)
        assert not el_escrito_contesta(COMO_EN_DGH_TAC, reclamo)
        aviso = por_que_no_contesta(COMO_EN_DGH_TAC, reclamo)
        assert "con las palabras pegadas" in aviso
        assert "nombra 2 de sus palabras (TORACOSTOMIA, CERRADA) y hacen falta 3" in aviso

    def test_no_cuentan_las_de_la_causal_el_servicio_ni_el_relleno(self):
        """«TORAX» está en la observación, pero también en el servicio del renglón;
        «OBJETA» y «GLOSA» salen en cualquier escrito."""
        reclamo = lo_que_echa_de_menos(TAC)
        escrito = "LA ENTIDAD OBJETA LA GLOSA DE LA TOMOGRAFIA COMPUTADA DE TORAX."
        assert claves_que_nombra(escrito, reclamo) == []
        assert not el_escrito_contesta(escrito, reclamo)

    def test_la_so_que_solo_dice_que_hay_soporte_sigue_frenada(self):
        reclamo = lo_que_echa_de_menos(RX)
        assert not el_escrito_contesta(COMO_EN_DGH_RX, reclamo)
        assert el_escrito_contesta(CONTESTA_RX, reclamo)
        assert {"TRATANTE", "CONDUCTA"} <= set(claves_que_nombra(CONTESTA_RX, reclamo))

    def test_la_corta_pide_dos(self):
        corta = _renglon(
            "SO0801",
            "903883",
            "GLUCOSA SEMIAUTOMATIZADA",
            "2.350",
            "seobjetaglucometriasinordenmedica",
        )
        reclamo = lo_que_echa_de_menos(corta)
        assert reclamo["minimo"] == 2
        assert el_escrito_contesta("LA GLUCOMETRIA TIENE SU ORDEN EN LA HISTORIA.", reclamo)
        assert not el_escrito_contesta("LA GLUCOMETRIA SE PRESTÓ.", reclamo)

    def test_la_ia_sabe_que_viene_pegada(self):
        texto = instruccion_para_la_ia(lo_que_echa_de_menos(TAC))
        assert "palabras pegadas" in texto and PEGADA_TAC in texto

    def test_la_observacion_con_espacios_sigue_como_antes(self):
        normal = _renglon(
            "SO0801",
            "873121",
            "RADIOGRAFIA DE HUMERO",
            "127.700",
            "SE OBJETA RX HUMERO AYUDA DX NO INTERPRETADA POR MEDICO TRATANTE",
        )
        reclamo = lo_que_echa_de_menos(normal)
        assert "pegada" not in reclamo and reclamo["claves"]


# «Corregir a mano» y la herramienta de pegar los escritos vuelven a mirar el recuadro con
# la misma regla (`escrito_cambiado.revisar`).
MOTIVO = "Responde a otra cosa: no contesta lo que la entidad objeta"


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
        cups_servicio="879301",
        servicio_descripcion="TOMOGRAFIA COMPUTADA DE TORAX",
        concepto_glosa="Pertinencia",
    )


class TestAlCambiarElEscrito:
    def _revisar(self, nuevo: str):
        reclamo = lo_que_echa_de_menos(TAC)
        anterior = _dictamen(
            COMO_EN_DGH_TAC,
            gs.recuadro_no_contesta(por_que_no_contesta(COMO_EN_DGH_TAC, reclamo)),
        )
        cambiado, puso = cambiar_el_escrito(anterior, nuevo, escapar=True)
        assert puso
        return ec.revisar(_glosa(TAC, "CL0801"), cambiado, dictamen_anterior=anterior)

    def test_el_escrito_que_contesta_queda_sin_el_freno(self):
        assert MOTIVO not in self._revisar(CONTESTA_TAC).motivos

    def test_el_que_no_contesta_sigue_frenado_con_lo_que_le_falta(self):
        r = self._revisar(COMO_EN_DGH_TAC)
        assert MOTIVO in r.motivos
        assert "hacen falta 3" in r.dictamen
