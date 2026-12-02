"""El tope del SOAT sin certificado no queda NO LISTO por el párrafo del motor (30-11-2026).

La HUS0000570465 de SANITAS (SO3601, $ 21.488.164) salió NO LISTO dos veces con «Afirma
lo que dice un documento que no se aportó: CERTIFICADO DE AGOTAMIENTO DEL SOAT». Había
dos defectos:

1. El párrafo de cobertura SOAT que el MOTOR pega cuando no hay certificado dice «ESE
   HECHO SE ACREDITA ÚNICAMENTE CON EL CERTIFICADO DE AGOTAMIENTO EXPEDIDO POR LA
   ASEGURADORA, QUE ESTA IPS GESTIONA Y APORTARÁ…». El freno del documento que no se
   aportó leía «certificado… expedido por» como si el escrito dijera qué registra el
   certificado. Toda glosa de tope SOAT sin certificado quedaba NO LISTO por el texto
   del propio motor.
2. «Corregir a mano» no volvía a mirar ese recuadro: aunque el gestor quitara la frase,
   el recuadro se quedaba pegado y el escrito seguía NO LISTO.

El freno sigue valiendo para lo que tiene que frenar: el escrito que dice lo que
consta en un certificado que nadie aportó.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.services import escrito_cambiado as ec
from app.services import glosa_service as gs
from app.services.escrito_del_dictamen import NOTA_CORREGIDO_A_MANO, cambiar_el_escrito

#: Lo que se leyó de la HUS0000570465: los 14 soportes, sin certificado de agotamiento.
SOPORTES = (
    "FACTURA ELECTRONICA HISTORIA CLINICA EPICRISIS DESCRIPCION QUIRURGICA HOJA DE "
    "ADMINISTRACION DE MEDICAMENTOS HOJA DE ATENCION DE URGENCIAS ORDEN MEDICA RIPS"
)
CERTIFICADO = "certificado de agotamiento del SOAT"
#: El que ya se le mandó a SANITAS en la HUS557819 (el «texto B»).
TEXTO_B = (
    "ESE HUS NO ACEPTA LA GLOSA SO3601 POR LOS SIGUIENTES SERVICIOS. LA ENTIDAD OBJETA LA "
    "FACTURA COMPLETA PORQUE NO SE ADJUNTÓ LA FACTURA EN LA QUE SE VERIFIQUE LA SUPERACIÓN "
    "DEL TOPE DEL SOAT. SEGÚN EL DECRETO 780 DE 2016 (LIBRO 2, PARTE 6), EN EL ACCIDENTE DE "
    "TRÁNSITO LA PÓLIZA SOAT RESPONDE PRIMERO HASTA SU TOPE, AGOTADO ESTE RESPONDE EL ADRES "
    "Y DESPUÉS LA EPS. EL HOSPITAL APORTARÁ A LA ENTIDAD LA FACTURA PRESENTADA A LA "
    "ASEGURADORA DEL SOAT Y LA CERTIFICACIÓN DE AGOTAMIENTO DE LA COBERTURA, CON LO CUAL LA "
    "CAUSA DE LA GLOSA QUEDA SUBSANADA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
#: Lo que sí se frena: dice lo que consta en un certificado que no está.
AFIRMA_EL_CERTIFICADO = (
    "ESE HUS NO ACEPTA LA GLOSA SO3601. EL CERTIFICADO DE AGOTAMIENTO DE LA ASEGURADORA "
    "CONSTA QUE EL TOPE DE LA PÓLIZA SE AGOTÓ EL 20-09-2026. SE SOLICITA EL LEVANTAMIENTO."
)


def _parrafo_del_motor() -> str:
    return gs._parrafo_cobertura_soat("ENTIDAD PROMOTORA DE SALUD SANITAS S.A.S", False)


# ═══════════════════════════════════════════════════════════════════════
#  1 · El párrafo del motor no se frena a sí mismo
# ═══════════════════════════════════════════════════════════════════════


def test_el_parrafo_del_motor_sin_certificado_no_afirma_el_certificado():
    parrafo = _parrafo_del_motor()
    assert gs.FRASE_DEL_CERTIFICADO_POR_APORTAR in parrafo
    assert gs._familias_afirmadas_sin_respaldo(parrafo, SOPORTES, "SO3601") == []


def test_tampoco_escrito_a_mano_sin_la_tilde():
    a_mano = _parrafo_del_motor().replace("ÚNICAMENTE", "UNICAMENTE")
    assert gs._familias_afirmadas_sin_respaldo(a_mano, SOPORTES, "SO3601") == []


def test_el_que_dice_lo_que_consta_en_el_certificado_si_se_frena():
    assert gs._familias_afirmadas_sin_respaldo(AFIRMA_EL_CERTIFICADO, SOPORTES, "SO3601") == [
        CERTIFICADO
    ]
    # Con el certificado entre los soportes, no.
    con = SOPORTES + " CERTIFICADO DE AGOTAMIENTO"
    assert gs._familias_afirmadas_sin_respaldo(AFIRMA_EL_CERTIFICADO, con, "SO3601") == []


def test_el_recuadro_es_el_de_siempre_y_se_lee_de_vuelta():
    caja = gs.recuadro_documento_no_aportado([CERTIFICADO])
    assert f"{gs.TITULO_DOCUMENTO_NO_APORTADO}: CERTIFICADO DE AGOTAMIENTO DEL SOAT</h4>" in caja
    assert gs.documentos_no_aportados_del_recuadro(caja) == {"CERTIFICADO DE AGOTAMIENTO DEL SOAT"}
    dos = gs.recuadro_documento_no_aportado(["historia clínica", "epicrisis", "RIPS"])
    assert gs.documentos_no_aportados_del_recuadro(dos) == {"HISTORIA CLÍNICA", "EPICRISIS", "RIPS"}
    assert gs.documentos_no_aportados_del_recuadro("<div>sin recuadro</div>") == set()


# ═══════════════════════════════════════════════════════════════════════
#  2 · «Corregir a mano» vuelve a mirar el recuadro
# ═══════════════════════════════════════════════════════════════════════


def _dictamen(escrito: str) -> str:
    """Un dictamen como el de la HUS0000570465: el escrito y el recuadro rojo."""
    return (
        '<div><h4>ARGUMENTACIÓN JURÍDICA</h4><div style="font-size:12px;line-height:1.9;'
        f'text-align:justify;">{escrito}</div></div>'
        + gs.recuadro_documento_no_aportado([CERTIFICADO])
    )


def _glosa():
    return SimpleNamespace(
        texto_glosa_original="SO3601 SE OBJETA LA TOTALIDAD DE LA FACTURA",
        codigo_glosa="SO3601",
        eps="ENTIDAD PROMOTORA DE SALUD SANITAS S.A.S",
        veredicto_soportes='{"pdf_leidos": 10}',
        valor_aceptado=0,
        estado="RESPONDIDA",
        cups_servicio="",
        servicio_descripcion="",
        concepto_glosa="",
    )


def _corregir(antes: str, nuevo: str):
    html, ok = cambiar_el_escrito(antes, nuevo, nota=NOTA_CORREGIDO_A_MANO, escapar=True)
    assert ok
    return ec.revisar(_glosa(), html, dictamen_anterior=antes)


MOTIVO = "Afirma lo que dice un documento que no se aportó"
ANTES = _dictamen(
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTA AUSENCIA DE DESCRIPCIÓN QUIRÚRGICA. "
    "EL CERTIFICADO DE AGOTAMIENTO DE LA ASEGURADORA CONSTA QUE EL TOPE SE AGOTÓ."
)


def test_corregido_con_el_texto_b_queda_listo():
    r = _corregir(ANTES, TEXTO_B)
    assert MOTIVO not in r.motivos and MOTIVO not in r.sin_revisar
    assert gs.TITULO_DOCUMENTO_NO_APORTADO not in r.dictamen


def test_corregido_con_el_parrafo_del_motor_queda_listo():
    texto_a = (
        "ESE HUS NO ACEPTA LA GLOSA SO3601 POR CONCEPTO DE AUSENCIA TOTAL, PARCIAL O "
        "INCONSISTENCIA EN LAS COPIAS DE LA FACTURA ENVIADA A LA COMPAÑÍA DE SEGUROS SOAT. "
        + _parrafo_del_motor()
        + " SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    r = _corregir(ANTES, texto_a)
    assert MOTIVO not in r.motivos
    assert gs.TITULO_DOCUMENTO_NO_APORTADO not in r.dictamen


def test_si_lo_sigue_afirmando_sigue_no_listo():
    r = _corregir(ANTES, AFIRMA_EL_CERTIFICADO)
    assert MOTIVO in r.motivos
    assert r.dictamen.count(gs.TITULO_DOCUMENTO_NO_APORTADO) == 1
