"""La factura de compra en un grupo de «Analizar todos» y con la descripción larga de
la causal (24-11-2026, medición del libro del 17-11).

La HUS0000574715 (Dispensario) trae cuatro dispositivos de osteosíntesis con la misma
objeción SO0601: «SE GLOSA EL 25 PORCIENTO INSUMOS Y O MATERIAL PARA CIRUGÍA NO
SOPORTADO CON FACTURA DE COMPRA». DS-10 dice que se contesta con el texto del 17-09,
y con varios códigos, en un solo escrito con el precio de cada uno (Anexo 9 de la
Res. 100 de 2026). La medición encontró dos tropiezos:
- cada renglón salía NO LISTO, «responde a otra cosa»: la descripción oficial de la
  causal (229 letras) no se reconocía como su nombre y se leía como otra objeción;
- juntos en un grupo (MG-24), el texto del grupo no se entendía y lo escribía la IA.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import factura_de_compra as fdc

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

OBS = (
    "SO0601 SOPORTES-DISPOSITIVOS MÉDICOS - EXISTE AUSENCIA TOTAL PARCIAL O INCONSISTENCIA EN "
    "LOS SOPORTES DE COBRO QUE EVIDENCIAN LOS DISPOSITIVOS MÉDICOS EMPLEADOS EN PROCEDIMIENTOS "
    "QUIRÚRGICOS Ô INTERVENCIONISTAS QUE SEAN MOTIVO DE COBRO ADICIONAL: SE GLOSA EL 25 PORCIENTO "
    "INSUMOS Y O MATERIAL PARA CIRUGÍA NO SOPORTADO CON FACTURA DE COMPRA.$"
)
DISPOSITIVOS = (
    ("FMO00839", "CLAVO CEFALOMEDULAR CORTO DE FEMUR", 1010725),
    ("FMO00842", "TORNILLO DESLIZANTE Y COMPRESIVO", 463450),
    ("FMO00844", "TAPON DE CIERRE", 145625),
    ("FMO00561", "PIN GUIA", 79050),
)
DISPENSARIO = "DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA"


def _renglones():
    return [
        SimpleNamespace(
            codigo_glosa="SO0601",
            nombre_glosa="Dispositivos médicos: ausencia o inconsistencia en los soportes",
            cups_codigo=c,
            cups_descripcion=d,
            valor_objetado=float(v),
            observacion_eps=OBS + str(v),
        )
        for c, d, v in DISPOSITIVOS
    ]


def _texto_del_grupo():
    from medir_el_libro_sin_ia import texto_del_grupo

    r = _renglones()
    return texto_del_grupo(r[0], r[1:])


class TestLaDescripcionLargaDeLaCausal:
    def test_no_es_otra_objecion(self):
        limpia = fdc.observacion_limpia(OBS + "1010725", "SO0601")
        assert limpia.startswith("SE GLOSA EL 25 PORCIENTO")
        assert fdc.lo_que_el_texto_no_contesta(limpia) == []

    def test_el_renglon_solo_sale_sin_avisos(self):
        texto = (
            "SO0601 - Dispositivos médicos: ausencia o inconsistencia en los soportes - CUPS "
            "FMO00839 - CLAVO CEFALOMEDULAR CORTO DE FEMUR - Valor objetado: $ 1.010.725 - "
            + OBS
            + "1010725"
        )
        assert fdc.le_toca(texto)
        r = fdc.respuesta_para_el_motor(texto, "2026-10-15", "HUS0000574715", eps=DISPENSARIO)
        assert not r.get("no_contesta") and not r.get("confirmar"), r


class TestElGrupo:
    def test_el_texto_del_grupo_trae_cada_servicio_con_su_valor(self):
        texto = _texto_del_grupo()
        assert "CUPS FMO00839 CLAVO CEFALOMEDULAR CORTO DE FEMUR ($ 1.010.725)" in texto
        assert "CUPS FMO00561 PIN GUIA ($ 79.050)" in texto
        assert "Valor objetado: $ 1.698.850" in texto
        # La cifra pegada al final es de un renglón, no del grupo.
        assert texto.endswith("NO SOPORTADO CON FACTURA DE COMPRA.")

    def test_se_leen_los_cuatro_renglones(self):
        renglones = fdc.renglones_de_la_glosa(_texto_del_grupo())
        assert [(r["codigo"], r["objetado"]) for r in renglones] == [
            (c, v) for c, _, v in DISPOSITIVOS
        ]
        assert all(r["causal"] == "SO0601" for r in renglones)

    def test_le_toca_el_texto_del_17_09_con_el_precio_de_cada_codigo(self):
        texto = _texto_del_grupo()
        assert fdc.le_toca(texto)
        r = fdc.respuesta_para_el_motor(texto, "2026-10-15", "HUS0000574715", eps=DISPENSARIO)
        arg = r["argumento"]
        for codigo, _, _ in DISPOSITIVOS:
            assert f"({codigo})" in arg
        assert "ANEXO No. 9 DE LA RESOLUCIÓN NO. 100 DEL 6 DE MARZO DE 2026" in arg
        assert not r.get("no_contesta"), r.get("no_contesta")
        assert not r.get("confirmar"), r.get("confirmar")

    def test_un_grupo_recortado_no_se_contesta_a_medias(self):
        texto = _texto_del_grupo().replace(
            "CUPS FMO00561 PIN GUIA ($ 79.050)",
            "CUPS FMO00561 PIN GUIA ($ 79.050); y 3 servicios más",
        )
        assert fdc.renglones_del_grupo(texto) == []
        assert not fdc.le_toca(texto)

    @pytest.mark.parametrize("roto", ["FMO00839 SIN LA PALABRA CUPS ($ 1)", ""])
    def test_un_servicio_que_no_se_lee_no_se_adivina(self, roto):
        texto = _texto_del_grupo().replace("CUPS FMO00844 TAPON DE CIERRE ($ 145.625)", roto)
        assert fdc.renglones_del_grupo(texto) == []
