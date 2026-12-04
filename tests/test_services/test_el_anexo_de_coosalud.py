"""El anexo tarifario de COOSALUD, y las TRES situaciones que hay que distinguir.

16-09-2026. El auditor entregó el paquete del contrato de COOSALUD: los dos
contratos firmados, el acta de reunión y —lo que importa— los anexos tarifarios
`ANEXO No. 1 TARIFARIO 2024` y `TARIFAS ESE HUS 2025 - COOSALUD`.

DEFECTO 1 — EL LECTOR BOTABA LOS CÓDIGOS DEL HUS.
El anexo de 2025 titula esa columna «COD. PROPIO», abreviada y con punto. El
lector sólo conocía «CODIGO IPS» y «CODIGO PROPIO», así que de 2.964 filas
cargaba CERO códigos institucionales. Ahí viven los códigos con letra del HUS,
que son con los que la EPS glosa — incluido **129A02H** (internación adultos
alta complejidad), el de más plata objetada de todo el cargue del 16-09: 59
renglones, $34.195.200, pactado en $398.580. Con el arreglo entran 1.005.

DEFECTO 2 — EL ESCRITO SÓLO CONOCÍA DOS SITUACIONES, Y SON TRES.
Cruzando el anexo contra el cargue: de los 4.073 renglones de tarifa de
COOSALUD, sólo **344** ($65.319.558) tienen su código en el Anexo 1. Los otros
**3.729** ($167.002.427) son servicios que el contrato NO tarifa — consulta de
urgencias 890701 y 890750, colonoscopia 452305, derechos de sala 5DSA01.

Para esos, las dos frases que el motor sabía decir son falsas las dos:
  · «no existe contrato»                    → falso, el contrato existe;
  · «se facturó a la tarifa pactada»        → falso, no hay tarifa para ese
                                              servicio.
La tercera es la cierta, y además es la que sostiene el cobro: el contrato
existe, su anexo no tarifa ese servicio, y para lo no pactado rige el manual
supletorio. Es lo que el escrito dice ahora.
"""

from __future__ import annotations

import datetime as dt

from app.services.glosa_service import (
    _hay_tarifa_pactada_para,
    _regimen_tarifario_aplicado,
    generar_texto_injustificada,
)
from app.services.tarifas_excel_parser import _indice_columna

HOY = dt.date(2026, 9, 16)


class TestElLectorReconoceLaColumnaDelHUS:
    """«COD. PROPIO» es como la titula COOSALUD de verdad."""

    def test_reconoce_la_forma_abreviada_con_punto(self):
        assert _indice_columna(["CUPS", "DESCRIPCIÓN", "COD. PROPIO", "TARIFA"], "COD. PROPIO") == 2

    def test_y_las_demas_formas_que_usan_las_eps(self):
        for cabeza in ("COD PROPIO", "COD. IPS", "CODIGO INSTITUCIONAL", "CODIGO INTERNO"):
            assert _indice_columna(["CUPS", cabeza, "TARIFA"], cabeza) == 1

    def test_sigue_reconociendo_las_de_siempre(self):
        assert _indice_columna(["CUPS", "CODIGO IPS"], "CODIGO IPS") == 1
        assert _indice_columna(["CUPS", "CODIGO PROPIO"], "CODIGO PROPIO") == 1


class TestLasTresSituaciones:
    """Ninguna de las tres frases sirve para las otras dos."""

    def test_sin_contrato_rige_el_soat_supletorio(self):
        assert "SOAT PLENA" in _regimen_tarifario_aplicado("", hay_contrato_vigente=False)

    def test_con_contrato_y_el_servicio_pactado_se_afirma_la_tarifa(self):
        t = _regimen_tarifario_aplicado(
            "", hay_contrato_vigente=True, tarifa_pactada_del_servicio=True
        )
        assert "CONFORME A LA TARIFA PACTADA EN ESE CONTRATO" in t

    def test_con_contrato_pero_el_servicio_sin_pactar_se_dice_eso(self):
        """La tercera: ni se niega el contrato ni se inventa una tarifa."""
        t = _regimen_tarifario_aplicado(
            "", hay_contrato_vigente=True, tarifa_pactada_del_servicio=False
        )
        assert "NO CONTEMPLA UNA TARIFA PACTADA PARA EL SERVICIO OBJETADO" in t
        assert "RIGE SUPLETORIAMENTE EL MANUAL TARIFARIO" in t
        assert "NO EXISTE CONTRATO" not in t
        assert "SOAT PLENA" not in t


class TestElEscritoDeCoosalud:
    GLOSA = "TA2901 MAYOR VALOR COBRADO (890701-CONSULTA DE URGENCIAS)$97671"

    def test_reconoce_el_contrato_vigente_por_su_numero(self):
        # 30-11-2026: con la malla del 18-11-2026 los dos contratos de COOSALUD rigen,
        # y el número sale del régimen que diga el nombre.
        t = generar_texto_injustificada(
            "COOSALUD CONTRIBUTIVO",
            "TA2901",
            "$ 97.671",
            texto_contextual=self.GLOSA,
            fecha_hecho=HOY,
        )
        assert "68001C00060340-24" in t

    def test_y_advierte_que_ese_servicio_no_esta_tarifado(self):
        t = generar_texto_injustificada(
            "COOSALUD", "TA2901", "$ 97.671", texto_contextual=self.GLOSA, fecha_hecho=HOY
        )
        assert "NO CONTEMPLA UNA TARIFA PACTADA PARA EL SERVICIO OBJETADO" in t

    def test_nunca_las_dos_frases_falsas(self):
        t = generar_texto_injustificada(
            "COOSALUD", "TA2901", "$ 97.671", texto_contextual=self.GLOSA, fecha_hecho=HOY
        )
        assert "NO EXISTE CONTRATO" not in t
        assert "TARIFA SOAT PLENA" not in t


class TestSinElCatalogoNoSeAfirmaNada:
    """La regla del proyecto: sin evidencia, el motor se calla."""

    def test_sin_catalogo_cargado_no_afirma_que_este_pactado(self):
        assert not _hay_tarifa_pactada_para("COOSALUD", "TA2901 MVC (890701)$97671")

    def test_sin_eps_o_sin_texto_no_revienta(self):
        assert not _hay_tarifa_pactada_para("", "890701")
        assert not _hay_tarifa_pactada_para("COOSALUD", "")
        assert not _hay_tarifa_pactada_para("COOSALUD", "GLOSA SIN NINGUN CODIGO")
