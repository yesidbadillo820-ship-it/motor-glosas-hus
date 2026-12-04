"""El escrito le confesaba a COOSALUD la glosa que le estaban poniendo.

16-09-2026, el hallazgo más caro de la mesa. El texto fijo de tarifas arrancaba
SIEMPRE con la misma premisa:

    «NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES QUE CONTEMPLE UNA TARIFA
     CONVENIDA DISTINTA A LA DEL MANUAL SOAT, POR LO QUE LA FACTURACIÓN SE
     REALIZÓ BAJO TARIFA SOAT PLENA»

En el cargue del 16-09 esa frase salió 2.785 veces a COOSALUD. Y la malla
contractual del propio proyecto tiene DOS contratos de COOSALUD vigentes —
68001S00060339-24 y 68001C00060340-24 — los dos a **SOAT −15 %**.

Léalo como lo lee el auditor de la EPS: le objetan «MAYOR VALOR COBRADO» y el
hospital responde, por escrito, que facturó a SOAT PLENO teniendo pactado
SOAT −15 %. Eso no es una defensa: es la confesión de la glosa. Con ese párrafo
la entidad no necesita auditar nada.

POR QUÉ PASABA. `tiene_contrato` leía sólo la tabla `contratos_db`. Si ese PC no
tenía cargado al pagador, salía False y se disparaba el texto de «sin contrato»
— aunque la malla, que es fuente de verdad del proyecto y no depende de que
alguien cargue un Excel, supiera perfectamente que el contrato existe.

EL CASO DEL DISPENSARIO, explicado por el auditor:

    «tenemos un contrato que ya se venció, pero a ese contrato, para que el
     hospital no le cierre sus servicios, lo que le hacen es un incremento de
     dinero, y cada vez que llega a cero el presupuesto vuelven y le hacen un
     incremento. Por el momento no se ha hecho ningún otro.»

Ninguna de las dos versiones que el motor escribía describía eso: 22 renglones
decían que el contrato estaba vigente y 11 que no existía. La verdad es la
tercera: el contrato EXISTE y opera hasta agotar el recurso; lo vencido es el
plazo, y la adición que lo revive todavía no se ha suscrito. Así se dice ahora —
y se conserva el argumento, porque sin tarifa pactada vigente rige el manual
supletorio.
"""

from __future__ import annotations

import datetime as dt

from app.services.glosa_service import (
    _la_malla_conoce_contrato,
    generar_texto_injustificada,
)
from app.services.malla_contractual import premisa_contractual

HOY = dt.date(2026, 9, 16)
DENTRO_DMBUG = dt.date(2026, 3, 1)  # el 440-DIGSA corrió hasta el 30/07/2026


def _texto(eps, fecha=HOY):
    return generar_texto_injustificada(
        eps, "TA2901", "$ 97.671", texto_contextual="TA2901 MVC (890701)$97671", fecha_hecho=fecha
    )


class TestNuncaSeNiegaUnContratoQueExiste:
    def test_a_coosalud_no_se_le_dice_que_no_hay_contrato(self):
        assert "NO EXISTE CONTRATO" not in _texto("COOSALUD")

    def test_al_dispensario_tampoco(self):
        assert "NO EXISTE CONTRATO" not in _texto("DISPENSARIO MEDICO")

    def test_a_un_pagador_sin_contrato_si_se_dice_la_verdad(self):
        """Cuando de verdad no hay contrato, el texto de siempre es correcto."""
        assert "NO EXISTE CONTRATO" in _texto("ASEGURADORA QUE NO TIENE CONTRATO")


class TestElEscritoNoConfiesaLaGlosa:
    def test_con_contrato_vivo_no_dice_que_facturo_a_soat_pleno(self):
        """COOSALUD pactó SOAT −15 %: decir «SOAT pleno» ES el mayor valor."""
        assert "SOAT PLENA" not in _texto("COOSALUD")

    def test_y_reconoce_el_contrato_por_su_numero(self):
        # 30-11-2026: con la malla del 18-11-2026 los dos contratos de COOSALUD rigen
        # después de abril de 2026, y el número sale del régimen que diga el nombre.
        assert "68001C00060340-24" in _texto("COOSALUD CONTRIBUTIVO")
        assert "68001S00060339-24" in _texto("COOSALUD SUBSIDIADO")

    def test_sin_el_anexo_tarifario_no_afirma_que_el_servicio_este_pactado(self):
        """16-09-2026, tarde — esta prueba pedía «CONFORME A LA TARIFA PACTADA».

        Con el anexo de COOSALUD en la mano se vio que eso tampoco se puede
        afirmar a ciegas: de los 4.073 renglones de tarifa del cargue, sólo 344
        tienen su código en el Anexo 1. Para los otros 3.729 ($167.002.427) no
        hay tarifa pactada, y decir que sí la hay es una afirmación que la
        entidad tumba mostrando su propio anexo.

        Mientras el catálogo no esté cargado, el escrito dice la tercera cosa,
        que es cierta en los dos casos: el contrato existe, no tarifa ese
        servicio, y para lo no pactado rige el manual supletorio.
        """
        t = _texto("COOSALUD")
        assert "NO CONTEMPLA UNA TARIFA PACTADA PARA EL SERVICIO OBJETADO" in t
        assert "NO EXISTE CONTRATO" not in t
        assert "SOAT PLENA" not in t

    def test_sin_pacto_vigente_el_soat_pleno_si_es_correcto(self):
        """Sin tarifa pactada rige el manual supletorio: ahí sí se dice."""
        assert "SOAT PLENA" in _texto("ASEGURADORA QUE NO TIENE CONTRATO")
        assert "SOAT PLENA" in _texto("DISPENSARIO MEDICO")


class TestLaVerdadDelDispensario:
    """Desde el 05-10 rige DS-09 (docs/DECISIONES_DEL_AUDITOR.md): en un servicio
    desde el 31-07-2026 el escrito NO nombra el contrato 440 ni dice hasta cuándo
    corrió, porque decir que venció le da el argumento a la entidad. Hasta el
    13-10 estas pruebas pedían lo contrario (el número, «hasta agotar el
    recurso» y el 30/07/2026), que era la regla del 16-09."""

    def test_despues_del_plazo_no_nombra_el_contrato(self):
        assert "440-DIGSA/DMBUG-2025" not in _texto("DISPENSARIO MEDICO")

    def test_despues_del_plazo_no_dice_hasta_cuando_corrio(self):
        t = _texto("DISPENSARIO MEDICO")
        assert "30/07/2026" not in t
        assert "HASTA AGOTAR EL RECURSO" not in t

    def test_el_eje_es_que_el_pagador_se_contradice(self):
        assert "NO EXISTE ENTONCES TÍTULO QUE LA HABILITE" in _texto("DISPENSARIO MEDICO")

    def test_dice_expresamente_que_no_niega_el_vinculo(self):
        assert "NO SE NIEGA EL VÍNCULO CONTRACTUAL" in _texto("DISPENSARIO MEDICO")

    def test_dentro_del_plazo_el_contrato_esta_vigente(self):
        t = premisa_contractual("DISPENSARIO MEDICO", DENTRO_DMBUG)
        assert "SE ENCUENTRA VIGENTE EL CONTRATO 440-DIGSA/DMBUG-2025" in t
        assert "A LA FECHA DE PRESTACIÓN DEL SERVICIO" in t
        assert "440-DIGSA/DMBUG-2025" in t


class TestLaMallaCuentaComoFuenteDeVerdad:
    def test_reconoce_el_contrato_aunque_la_tabla_este_vacia(self):
        assert _la_malla_conoce_contrato("COOSALUD", HOY)

    def test_fuera_del_plazo_no_lo_da_por_vigente(self):
        assert not _la_malla_conoce_contrato("DISPENSARIO MEDICO", HOY)

    def test_dentro_del_plazo_si(self):
        assert _la_malla_conoce_contrato("DISPENSARIO MEDICO", DENTRO_DMBUG)

    def test_sin_fecha_la_malla_no_decide_el_enrutamiento(self):
        """Un contrato de 2017 no prueba nada de una atención de 2026.

        Sin fecha del servicio la malla se abstiene y decide la tabla de
        contratos, como siempre. Que se abstenga no la deja negar el contrato:
        de eso se encarga la premisa, que sin fecha dice lo único cierto —que
        el contrato existe y con quién— sin afirmar vigencia ni vencimiento.
        """
        assert not _la_malla_conoce_contrato("DISPENSARIO MEDICO", None)
        sin_fecha = premisa_contractual("DISPENSARIO MEDICO", None)
        assert "440-DIGSA/DMBUG-2025" in sin_fecha
        assert "VIGENTE A LA FECHA" not in sin_fecha
        assert "PLAZO CORRIÓ" not in sin_fecha

    def test_sin_fecha_el_escrito_no_afirma_ningun_regimen(self):
        """Ni «SOAT pleno» (podría ser la confesión) ni «la tarifa pactada»
        (podría ser falso si el servicio quedó fuera del plazo)."""
        t = _texto("DISPENSARIO MEDICO", fecha=None)
        assert "SOAT PLENA" not in t
        assert "CONFORME A LA TARIFA PACTADA EN ESE CONTRATO" not in t

    def test_un_pagador_desconocido_no_inventa_contrato(self):
        assert not _la_malla_conoce_contrato("ENTIDAD QUE NO EXISTE", HOY)

    def test_sin_contrato_en_la_malla_la_premisa_sale_vacia(self):
        assert premisa_contractual("ENTIDAD QUE NO EXISTE", HOY) == ""
