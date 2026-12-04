"""«Corregir a mano» vuelve a mirar el aviso de la ubicación que el motor no halló:
un segundo caso real (30-11-2026).

El arreglo lo hizo otro chat ese mismo día con la HUS0000566818 (SALUD TOTAL, PR #1328:
`ubicacion_soportes.quitar_el_aviso_de_ubicaciones`, `escrito_cambiado.revisar`). Este
chat lo había encontrado aparte con la factura de abajo, y se quedó con el de #1328 para
no duplicar código. Aquí queda su caso, que es otro: el aviso de un SO5801 de SALUD MIA.

Caso real: HUS0000577180 (SALUD MIA), concepto SO5801, glosa del análisis GL-11537. La
IA escribió «…EN EL ARCHIVO DQX_900006037_HUS577180.pdf, PÁGINA 2 Y 3, SE DETALLA…» y el
motor no halló la página 3 en Y:. Puso el aviso «⛔ CONFIRME ESTE DATO ANTES DE
RADICAR…», que cita la frase, y el escrito quedó NO LISTO. Bien hecho («Frenar, no
corregir», Yesid, 28-10-2026).

El defecto: la revisión del escrito cambiado (`escrito_cambiado.revisar`) no volvía a
mirar ese aviso. El gestor quitaba la frase con «Corregir a mano» y el escrito seguía NO
LISTO para siempre, y con él la factura entera («No se puede marcar como RESPONDIDA: 1
concepto(s) dicen NO LISTO»). Es lo mismo que se arregló ese día con el documento no
aportado (HUS0000570465).

Con el arreglo, el aviso sale si el escrito nuevo ya no trae ninguna de sus frases, y
vuelve solo con las que siguen. Los demás «CONFIRME ESTE DATO» (la entidad que cita un
artículo que no existe) no se tocan.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.services import escrito_cambiado as ec
from app.services import ubicacion_soportes as ub
from app.services.escrito_del_dictamen import cambiar_el_escrito

TEXTO_GLOSA = (
    "SO5801 EXISTE AUSENCIA TOTAL, PARCIAL O INCONSISTENCIA EN LOS SOPORTES DE COBRO QUE "
    "EVIDENCIAN LOS PROCEDIMIENTOS QUIRÚRGICOS O INTERVENCIONISTAS $ 353.463 662201 ABLACION U "
    "OCLUSION DE TROMPA DE FALOPIO BILATERAL POR LAPAROTOMIA SE GLOSA EL PROCEDIMIENTO 662201 "
    "DEBIDO A QUE LA DESCRIPCIÓN QUIRÚRGICA DOCUMENTA SALPINGECTOMÍA BILATERAL."
)
# La frase de la IA, tal como salió en GL-11537.
FRASE_DE_LA_IA = (
    "FRENTE A LA GLOSA SO5801 POR $ 353.463, SE RECHAZA LA ALEGACIÓN DE AUSENCIA DE "
    "DESCRIPCIÓN QUIRÚRGICA, YA QUE EN EL ARCHIVO DQX_900006037_HUS577180.pdf, PÁGINA 2 Y 3, "
    "SE DETALLA LA REALIZACIÓN DE HISTERECTOMÍA TOTAL CON SALPINGECTOMÍA BILATERAL, "
    "PROCEDIMIENTO QUE CORRESPONDE A LA ABLACIÓN/U OCLUSIÓN DE TROMPAS FACTURADA CON CUPS 662201."
)
ESCRITO_DE_LA_IA = (
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTA AUSENCIA DE DESCRIPCIÓN QUIRÚRGICA. "
    + FRASE_DE_LA_IA
    + " SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
CORREGIDO = (
    "ESE HUS NO ACEPTA LA GLOSA SO5801 POR CONCEPTO DE SOPORTES DE PROCEDIMIENTOS QUIRÚRGICOS, "
    "RESPECTO DEL SERVICIO ABLACION U OCLUSION DE TROMPA DE FALOPIO BILATERAL POR LAPAROTOMIA, "
    "CUPS 662201, POR VALOR OBJETADO DE $ 353.463. EFECTIVAMENTE, LO REALIZADO ES UNA "
    "SALPINGECTOMÍA BILATERAL, QUE EN LA HOMOLOGACIÓN AL MANUAL TARIFARIO SOAT ES DEL GRUPO "
    "QUIRÚRGICO 7, MAYOR QUE EL GRUPO QUIRÚRGICO 6 DEL CÓDIGO FACTURADO. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)
# Otro «CONFIRME ESTE DATO» que esta revisión no puede volver a mirar.
OTRO_POR_CONFIRMAR = (
    "\n\n⛔ CONFIRME ESTE DATO ANTES DE RADICAR: la entidad cita el artículo 99 de la Ley 1438 "
    "de 2011, que no existe en el corpus de normas."
)


def _dictamen(escrito: str, *cola: str) -> str:
    """Como lo deja el análisis: el <div> del escrito y, al final, los avisos en texto."""
    return (
        '<div class="dictamen"><b>ARGUMENTACIÓN JURÍDICA</b>'
        '<div style="font-size:12px;line-height:1.9;color:#334155;white-space:pre-wrap;">'
        f"{escrito}</div></div>" + "".join(cola)
    )


def _aviso(frase: str = FRASE_DE_LA_IA, sin_buscar: bool = False) -> str:
    return "\n\n" + ub.aviso_de_ubicaciones(
        [{"frase": frase, "lugar": "DQX_900006037_HUS577180.pdf, PÁGINA 2 Y 3"}],
        sin_buscar=sin_buscar,
    )


def _glosa() -> SimpleNamespace:
    return SimpleNamespace(
        texto_glosa_original=TEXTO_GLOSA,
        codigo_glosa="SO5801",
        eps="FUNDACION SALUD MIA EPS CONTRIBUTIVO",
        cups_servicio="662201",
        servicio_descripcion="ABLACION U OCLUSION DE TROMPA DE FALOPIO BILATERAL POR LAPAROTOMIA",
        concepto_glosa="",
        valor_aceptado=0,
        estado="RESPONDIDA",
        veredicto_soportes=None,
    )


def _corregir(antes: str, texto: str):
    nuevo, ok = cambiar_el_escrito(antes, texto, escapar=True)
    assert ok
    return ec.revisar(_glosa(), nuevo, dictamen_anterior=antes)


class TestCorregirAMano:
    def test_sin_la_frase_el_aviso_sale_y_el_escrito_queda_listo(self):
        r = _corregir(_dictamen(ESCRITO_DE_LA_IA, _aviso()), CORREGIDO)
        assert "CONFIRME ESTE DATO" not in r.dictamen
        assert not r.bloqueado, r.motivos
        assert r.sin_revisar == []

    def test_si_la_frase_sigue_el_aviso_vuelve(self):
        r = _corregir(_dictamen(ESCRITO_DE_LA_IA, _aviso()), CORREGIDO + " " + FRASE_DE_LA_IA)
        assert r.dictamen.count("CONFIRME ESTE DATO") == 1
        assert FRASE_DE_LA_IA[:60] in r.dictamen
        assert r.bloqueado

    def test_el_de_una_glosa_sin_buscar_tambien(self):
        r = _corregir(_dictamen(ESCRITO_DE_LA_IA, _aviso(sin_buscar=True)), CORREGIDO)
        assert "CONFIRME ESTE DATO" not in r.dictamen
        assert not r.bloqueado

    def test_el_otro_por_confirmar_se_queda(self):
        r = _corregir(_dictamen(ESCRITO_DE_LA_IA, _aviso(), OTRO_POR_CONFIRMAR), CORREGIDO)
        assert "la entidad cita el artículo 99" in r.dictamen
        assert "la IA escribió una ubicación" not in r.dictamen
        assert r.bloqueado
        assert r.sin_revisar, "ese no se volvió a mirar: la pantalla lo dice"
