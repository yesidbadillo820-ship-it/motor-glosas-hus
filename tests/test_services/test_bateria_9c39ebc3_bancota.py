"""13-10-2026 — Batería 9c39ebc3 (hallazgo BB-1): cada plantilla TA del banco, solo
para la glosa que habla de lo suyo.

Qué pasó. El banco HUS se consultaba solo por familia («TA-G%», ordenado por
usos), sin mirar la subcausal ni lo que dice la glosa, y en modo plantilla la IA
la copia palabra por palabra. Así salieron, en la batería:

- N22 (FAMISANAR, «SE RECONOCE TARIFA SOAT MENOS 5% SEGUN CONTRATO», radiografía
  de tórax 871121): los tres escritos copiaron la TA-G07, «DIFERENCIA EN VALOR DE
  PAQUETE QUIRÚRGICO… EL VALOR FACTURADO CORRESPONDE EXACTAMENTE AL PAQUETE
  INSTITUCIONAL HUS». Una radiografía no es un paquete.
- N16 (consulta), N17 (resonancia) y N25 (radiografía del Dispensario): copiaron
  la TA-G05, «PRETENSIÓN DE APLICAR ESQUEMA SOAT… ALTA COMPLEJIDAD, NEUROCIRUGÍA,
  CIRUGÍA DE CABEZA Y CUELLO…». En N16 y N17 la entidad ni nombra el SOAT; en
  N25 sí, pero la radiografía tiene tarifa SOAT (21201) y la plantilla le cita el
  art. 87 del Decreto 2423, que DS-11 prohíbe en el Dispensario para los ítems
  que SÍ tienen tarifa SOAT.
- N06 (mayor valor cobrado en sala especial neonatal): en el PC, con la cuenta del
  motor, le llegó la TA-G06, «VIGENCIA TARIFARIA… IRRETROACTIVIDAD» (BA-05).

Qué se espera. Las plantillas que solo sirven para algo concreto (paquete,
osteosíntesis, medicamentos, la pretensión de SOAT, la vigencia, la estancia, los
derechos de sala, la falta de acuerdo) se sirven solo si la glosa —su texto o la
subcausal del Manual Único— habla de eso. Las genéricas (TA-G01, TA-G02) siguen
como hoy. Si no queda ninguna, no hay modo plantilla. El texto del banco no se
toca. Las glosas son las de la batería: casos inventados.

30-11-2026, la malla del 18-11-2026: prorrogó los contratos de NUEVA EPS y de
COMPENSAR, que el 15-09-2026 (el día de la batería) ya no estaban terminados. Las
pruebas que necesitan el contrato terminado van con SUMIMEDICAL (FPS23-050, terminó el
31-07-2026) y con la Policía general (el 068-5-200004-26 terminó el 15-08-2026).
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
_FILAS = json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))[
    "plantillas"
]
_BANCO = {p["codigo_glosa"]: p["argumento"] for p in _FILAS}

# Las glosas, tal como las trae tools/bateria_ia_casos_2.json.
N16 = (
    "TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR PACTADO - SE FACTURAN $ 57.300, "
    "SE RECONOCEN $ 45.000 Y SE OBJETAN $ 12.300 - CUPS 890202 - CONSULTA DE PRIMERA VEZ POR "
    "ESPECIALISTA - Valor objetado: $ 12.300"
)
N17 = (
    "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 883101 - RESONANCIA MAGNETICA "
    "DE CEREBRO - Valor objetado: $1,234,500.00"
)
N22 = (
    "TA0801 - SE RECONOCE TARIFA SOAT MENOS 5% SEGUN CONTRATO - CUPS 871121 - RADIOGRAFIA DE "
    "TORAX (P.A. O A.P. Y LATERAL) - Valor objetado: $ 5.500"
)
N25 = (
    "TA0801 - SE LIQUIDA A TARIFA SOAT SMLV SEGUN CONTRATO, SE FACTURA A OTRA TARIFA - CUPS "
    "871121 - RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL) - Valor objetado: $ 7.200"
)
_MVC = (
    "{c} - Los cargos por {que} que vienen relacionados o justificados en los soportes de cobro "
    "presentan diferencias con los valores pactados o establecidos por la norma - CUPS {cups} - "
    "{serv} - Valor objetado: $ {v} - {c} SE REALIZA OBJECIÓN POR MAYOR VALOR COBRADO DE ACUERDO "
    "A TARIFA CONTRATADA CON EPS FAMISANAR PARA EL SERVICIO {serv} CÓDIGO {cups} SE RECONOCE LO "
    "AUTORIZADO; SE OBJETA DIFERENCIA DE $ {v} DE {u} UNIDAD(ES), VALOR UNITARIO CONTRATADO PARA LA "
    "FECHA DE PRESTACIÓN DEL SERVICIO CON EPS FAMISANAR {pac} EQUIVALENTE A TARIFA SOAT_UVB-2026 + "
    "-5%VALOR UNITARIO FACTURADO POR IPS $ {fac}"
)
N05 = _MVC.format(
    c="TA0801",
    que="apoyo diagnóstico",
    cups="903809",
    serv="BILIRRUBINAS TOTAL Y DIRECTA",
    v="4500",
    u=1,
    pac="15,100",
    fac="19,600",
)
N06 = _MVC.format(
    c="TA5801",
    que="procedimientos quirúrgicos o intervencionistas",
    cups="120B01",
    serv="INTERNACION EN UNIDAD DE CUIDADO BASICO NEONATAL (CUNA O INCUBADORA)",
    v="660300",
    u=3,
    pac="279,900",
    fac="500,000",
)
N07 = _MVC.format(
    c="TA0801",
    que="apoyo diagnóstico",
    cups="881202",
    serv="ECOCARDIOGRAMA TRANSTORACICO",
    v="307000",
    u=1,
    pac="319,400",
    fac="626,400",
)


def _servidas(
    Sesion,
    eps: str,
    codigo: str,
    glosa: str,
    *,
    con_cuenta: bool = False,
) -> list[dict]:
    """Lo que el motor le sirve a la IA, con los mismos datos que la batería:
    fecha de radicación del 15-09-2026 y la factura sin soportes a la vista."""
    from app.services.few_shot_gold import obtener_ejemplos_gold

    db = Sesion()
    try:
        return obtener_ejemplos_gold(
            db,
            eps,
            codigo,
            texto_glosa=glosa,
            fecha_hecho=date(2026, 9, 15),
            sin_soportes=True,
            max_ejemplos=20,
            el_motor_pone_la_cuenta=con_cuenta,
        )
    finally:
        db.close()


def _codigos(ejemplos: list[dict]) -> list[str]:
    """Qué plantillas del banco son, por su texto."""
    por_inicio = {arg[:80]: cod for cod, arg in _BANCO.items()}
    return [
        por_inicio.get(e["argumento"][:80], "?") for e in ejemplos if e["fuente"] == "BANCO_HUS"
    ]


_CON_Y_SIN_CUENTA = pytest.mark.parametrize(
    "con_cuenta", [False, True], ids=["sin-cuenta", "con-cuenta"]
)


# ═══════════════════════════════════════════════════════════════════════
#  1 · N22: una radiografía no es un paquete quirúrgico
# ═══════════════════════════════════════════════════════════════════════


class TestN22LaRadiografiaSinElPaquete:
    @_CON_Y_SIN_CUENTA
    def test_n22_no_recibe_la_ta_g07(self, banco_hus, con_cuenta):
        servidas = _codigos(
            _servidas(banco_hus, "FAMISANAR EPS", "TA0801", N22, con_cuenta=con_cuenta)
        )
        assert "TA-G07" not in servidas

    @_CON_Y_SIN_CUENTA
    def test_n22_tampoco_recibe_la_ta_g11(self, banco_hus, con_cuenta):
        """La TA-G11 dice «AUSENCIA DE ACUERDO DE VOLUNTADES», y FAMISANAR tiene
        contrato vigente a SOAT −5 %, que es lo que la glosa dice reconocer
        (revisión de BB-1). No se fuerza: control."""
        servidas = _codigos(
            _servidas(banco_hus, "FAMISANAR EPS", "TA0801", N22, con_cuenta=con_cuenta)
        )
        assert "TA-G11" not in servidas

    @_CON_Y_SIN_CUENTA
    def test_sin_ninguna_que_le_sirva_no_hay_modo_plantilla(self, banco_hus, con_cuenta):
        """Lo mismo que cuando los frenos apartan todas: la IA contesta con la
        estructura del prompt, sin la orden de copiar."""
        from app.services.few_shot_gold import es_modo_plantilla

        ejemplos = _servidas(banco_hus, "FAMISANAR EPS", "TA0801", N22, con_cuenta=con_cuenta)
        assert not es_modo_plantilla(ejemplos)


class TestLaQueSiHablaDePaqueteLaSigueRecibiendo:
    @_CON_Y_SIN_CUENTA
    def test_la_glosa_del_paquete(self, banco_hus, con_cuenta):
        glosa = (
            "TA5801 - SE RECONOCE EL VALOR DEL PAQUETE QUIRURGICO PACTADO, LOS INSUMOS ESTAN "
            "DENTRO DEL PAQUETE - CUPS 470901 - APENDICECTOMIA - Valor objetado: $ 250.000"
        )
        servidas = _codigos(
            _servidas(banco_hus, "FAMISANAR EPS", "TA5801", glosa, con_cuenta=con_cuenta)
        )
        assert "TA-G07" in servidas

    def test_la_subcausal_de_atencion_agrupada(self, banco_hus):
        """TA0901 es, en el Manual Único, «Atención agrupada… (paquete/capitación/
        global)»: la subcausal ya dice de qué habla, aunque el texto no lo repita."""
        glosa = (
            "TA0901 - EL CARGO SOBREPASA EL VALOR PACTADO - CUPS 470901 - APENDICECTOMIA - "
            "Valor objetado: $ 250.000"
        )
        assert "TA-G07" in _codigos(_servidas(banco_hus, "FAMISANAR EPS", "TA0901", glosa))


# ═══════════════════════════════════════════════════════════════════════
#  2 · N16 y N17: ni neurocirugía, ni osteosíntesis, ni medicamentos
# ═══════════════════════════════════════════════════════════════════════


class TestN16YN17SinLasPlantillasDeOtraCosa:
    @_CON_Y_SIN_CUENTA
    @pytest.mark.parametrize(
        "eps, codigo, glosa",
        [("SUMIMEDICAL", "TA0201", N16), ("POLICIA NACIONAL", "TA0801", N17)],
        ids=["N16-consulta", "N17-resonancia"],
    )
    def test_no_reciben_la_ta_g03_ni_la_g04_ni_la_g05_ni_la_g07(
        self, banco_hus, eps, codigo, glosa, con_cuenta
    ):
        servidas = _codigos(_servidas(banco_hus, eps, codigo, glosa, con_cuenta=con_cuenta))
        for especifica in ("TA-G03", "TA-G04", "TA-G05", "TA-G07"):
            assert especifica not in servidas, especifica

    def test_la_ta_g05_si_va_cuando_la_entidad_pretende_el_soat(self, banco_hus):
        """Control: la TA-G05 contesta «LA PRETENSIÓN DE APLICAR ESQUEMA SOAT». Si
        la entidad liquida a SOAT, la plantilla es la suya (fuera del Dispensario:
        lo demás es BB-15, que decide Yesid)."""
        glosa = (
            "TA5801 - SE LIQUIDA A TARIFA SOAT PLENO EL PROCEDIMIENTO - CUPS 012403 - "
            "CRANEOTOMIA PARA DRENAJE DE HEMATOMA - Valor objetado: $ 3.200.000"
        )
        assert "TA-G05" in _codigos(_servidas(banco_hus, "SANITAS", "TA5801", glosa))

    def test_la_ta_g04_si_va_en_la_glosa_de_medicamentos(self, banco_hus):
        """Control: la subcausal TA0701 es «Medicamentos o APME»."""
        glosa = (
            "TA0701 - EL VALOR FACTURADO SUPERA EL PACTADO - CUPS 20009834-1 - OMEPRAZOL 40 MG "
            "POLVO PARA SOLUCION INYECTABLE - Valor objetado: $ 8.600"
        )
        assert "TA-G04" in _codigos(_servidas(banco_hus, "SUMIMEDICAL", "TA0701", glosa))


# ═══════════════════════════════════════════════════════════════════════
#  3 · N25: en el Dispensario, el art. 87 no va con un ítem que tiene SOAT (DS-11)
# ═══════════════════════════════════════════════════════════════════════


class TestN25ElDispensarioSinElArticulo87:
    @_CON_Y_SIN_CUENTA
    def test_n25_no_recibe_la_ta_g05(self, banco_hus, con_cuenta):
        """La radiografía 871121 tiene SOAT 21201 en la tabla oficial de
        homologación: DS-11 dice que ahí no se cita el art. 87 del Decreto 2423."""
        servidas = _codigos(
            _servidas(banco_hus, "DISPENSARIO MEDICO", "TA0801", N25, con_cuenta=con_cuenta)
        )
        assert "TA-G05" not in servidas
        assert not any("ARTÍCULO 87 DEL DECRETO 2423" in _BANCO[c] for c in servidas)

    def test_el_registro_dice_por_que(self):
        """La TA-G05 sí habla del SOAT que la entidad aplica: la aparta DS-11, y el
        registro lo dice así, no como si contestara otra cosa."""
        from app.services.few_shot_gold import por_que_la_plantilla_no_aplica

        razon = por_que_la_plantilla_no_aplica(
            "TA-G05", "TA0801", N25, "DISPENSARIO MEDICO", _BANCO["TA-G05"]
        )
        assert "DS-11" in razon
        assert por_que_la_plantilla_no_aplica("TA-G07", "TA0801", N22, "FAMISANAR EPS") == (
            "contesta algo de lo que la glosa no habla"
        )

    def test_con_un_cups_sin_tarifa_soat_la_ta_g05_sigue(self, banco_hus):
        """Control: el 053203 está en la tabla como «NO TIENE HOMOLOGACION
        DIRECTA». Sin tarifa SOAT, el art. 87 es justo la norma del caso."""
        glosa = (
            "TA2301 - SE LIQUIDA A TARIFA SOAT SMLV SEGUN CONTRATO - CUPS 053203 - NEUROLISIS DE "
            "PLEJO CERVICAL (SUPERFICIAL O PROFUNDO) - Valor objetado: $ 90.000"
        )
        assert "TA-G05" in _codigos(_servidas(banco_hus, "DISPENSARIO MEDICO", "TA2301", glosa))

    def test_fuera_del_dispensario_todavia_no_se_decide(self, banco_hus):
        """DS-11 es del Dispensario. Para las demás entidades, si la TA-G05 se deja
        de servir con un CUPS que tiene SOAT lo decide Yesid (BB-15). Mientras
        tanto, como hoy. Esta prueba cambia el día que él lo decida."""
        glosa = N25.replace("SEGUN CONTRATO, ", "")
        assert "TA-G05" in _codigos(_servidas(banco_hus, "SANITAS", "TA0801", glosa))


# ═══════════════════════════════════════════════════════════════════════
#  4 · N05, N06 y N07 en el PC (con la cuenta del motor): mayor valor cobrado
# ═══════════════════════════════════════════════════════════════════════


class TestElMayorValorCobradoDeFamisanar:
    @pytest.mark.parametrize(
        "codigo, glosa",
        [("TA0801", N05), ("TA5801", N06), ("TA0801", N07)],
        ids=["N05", "N06", "N07"],
    )
    def test_ni_vigencia_ni_paquete_ni_estancia_ni_derechos_de_sala(self, banco_hus, codigo, glosa):
        """En el PC el anexo tarifario está y el motor pone la cuenta: con ella el
        freno de la tarifa sin cifras deja pasar la TA-G06, la G07, la G09 y la
        G10. Ninguna contesta un mayor valor cobrado (BA-05: a N06 le llegó la
        TA-G06, «VIGENCIA TARIFARIA… IRRETROACTIVIDAD»)."""
        servidas = _codigos(_servidas(banco_hus, "FAMISANAR EPS", codigo, glosa, con_cuenta=True))
        for especifica in ("TA-G06", "TA-G07", "TA-G09", "TA-G10"):
            assert especifica not in servidas, especifica

    def test_la_ta_g06_si_va_cuando_la_glosa_habla_de_la_vigencia(self, banco_hus):
        glosa = (
            "TA0801 - SE APLICA TARIFA DESACTUALIZADA, NO CORRESPONDE AL INCREMENTO DE TARIFAS "
            "PACTADO - CUPS 881202 - ECOCARDIOGRAMA TRANSTORACICO - Valor objetado: $ 30.000"
        )
        servidas = _codigos(_servidas(banco_hus, "FAMISANAR EPS", "TA0801", glosa, con_cuenta=True))
        assert "TA-G06" in servidas

    def test_la_ta_g09_si_va_cuando_la_glosa_dice_que_esta_incluido_en_la_estancia(self, banco_hus):
        glosa = (
            "TA0101 - EL OXIGENO ESTA INCLUIDO EN LA ESTANCIA, SE COBRA DOBLE - CUPS 129A02 - "
            "INTERNACION GENERAL - Valor objetado: $ 40.000"
        )
        servidas = _codigos(_servidas(banco_hus, "FAMISANAR EPS", "TA0101", glosa, con_cuenta=True))
        assert "TA-G09" in servidas


# ═══════════════════════════════════════════════════════════════════════
#  5 · Lo que funcionaba sigue igual
# ═══════════════════════════════════════════════════════════════════════


class TestLasGenericasSiguenComoHoy:
    def test_la_ta_g02_sigue_entrando_en_n16_con_la_cuenta(self, banco_hus):
        """La TA-G02 sirve para cualquier diferencia de tarifa liquidada a SOAT:
        no tiene condición. Con la cuenta del motor entra como entraba."""
        assert "TA-G02" in _codigos(
            _servidas(banco_hus, "SUMIMEDICAL", "TA0201", N16, con_cuenta=True)
        )

    def test_la_ta_g01_sigue_entrando_sin_contrato(self, banco_hus):
        assert "TA-G01" in _codigos(_servidas(banco_hus, "SANITAS", "TA0201", N16, con_cuenta=True))

    def test_sin_el_texto_de_la_glosa_como_antes(self, banco_hus):
        """Sin el texto no se sabe qué objeta la entidad (la misma regla de la
        plantilla FA): no se aparta nada."""
        from app.services.few_shot_gold import obtener_ejemplos_gold

        db = banco_hus()
        try:
            ejemplos = obtener_ejemplos_gold(db, "FAMISANAR EPS", "TA0801", max_ejemplos=20)
        finally:
            db.close()
        assert "TA-G07" in _codigos(ejemplos)

    def test_las_otras_familias_no_cambian(self, banco_hus):
        """La tabla es del banco TA y, desde MG-14 (28-10-2026), del SO: las demás
        familias se sirven como siempre."""
        glosa = "SO0801 - NO SE ANEXA ORDEN MEDICA NI RESULTADO - CUPS 902210 - HEMOGRAMA IV"
        from app.services.few_shot_gold import la_plantilla_aplica_a_la_glosa

        # 13-10-2026 (revisión en contra, R1-08 a): la que cita el art. 168 (la
        # CO-G02) se aparta por otra regla, la del art. 168, que no es esta tabla
        # (ver test_bateria_9c39ebc3_molde.py), y esta glosa no es de urgencias.
        for codigo in (
            c for c in _BANCO if not c.startswith(("TA", "SO")) and "168" not in _BANCO[c]
        ):
            assert la_plantilla_aplica_a_la_glosa(
                codigo, "SO0801", glosa, "NUEVA EPS", _BANCO[codigo]
            )

    def test_las_de_soportes_van_con_su_documento(self, banco_hus):
        """MG-14 (Yesid, 28-10-2026: «dale, arregla el 1 y el 2»): la glosa pide la
        orden médica y el resultado; le van la de órdenes y la de resultados, no
        la de la historia clínica."""
        glosa = "SO0801 - NO SE ANEXA ORDEN MEDICA NI RESULTADO - CUPS 902210 - HEMOGRAMA IV"
        from app.services.few_shot_gold import la_plantilla_aplica_a_la_glosa

        aplican = {
            c
            for c in _BANCO
            if c.startswith("SO")
            and la_plantilla_aplica_a_la_glosa(c, "SO0801", glosa, "NUEVA EPS", _BANCO[c])
        }
        assert aplican == {"SO-G05", "SO-G08"}


# ═══════════════════════════════════════════════════════════════════════
#  6 · La tabla sale del texto de cada plantilla
# ═══════════════════════════════════════════════════════════════════════


class TestLaTablaSaleDeLasPlantillas:
    def test_cada_condicion_esta_en_la_plantilla_misma(self):
        """Cada condición nombra algo que la plantilla misma dice (su título, su
        texto o sus notas): no salió de la cabeza."""
        from app.services.few_shot_gold import _LA_PLANTILLA_APLICA_SI

        filas = {p["codigo_glosa"]: p for p in _FILAS}
        for codigo, condiciones in _LA_PLANTILLA_APLICA_SI.items():
            assert codigo in filas, codigo
            fila = filas[codigo]
            texto = " ".join((fila["titulo"], fila["argumento"], fila.get("notas") or ""))
            for condicion in condiciones:
                assert re.search(condicion, texto, re.IGNORECASE), (codigo, condicion)

    def test_las_genericas_no_tienen_condicion(self):
        from app.services.few_shot_gold import _LA_PLANTILLA_APLICA_SI

        assert "TA-G01" not in _LA_PLANTILLA_APLICA_SI
        assert "TA-G02" not in _LA_PLANTILLA_APLICA_SI


# ═══════════════════════════════════════════════════════════════════════
#  7 · La pantalla y el lote (`obtener_few_shot`) hacen lo mismo
# ═══════════════════════════════════════════════════════════════════════


class TestLaPantallaYElLote:
    def _codigos(self, Sesion, eps: str, codigo: str, glosa: str) -> list[str]:
        from app.api.routers.plantillas_gold import obtener_few_shot

        db = Sesion()
        try:
            return [
                p.codigo_glosa
                for p in obtener_few_shot(db, eps, codigo, limite=20, texto_glosa=glosa)
            ]
        finally:
            db.close()

    def test_n22_sin_el_paquete(self, banco_hus):
        servidas = self._codigos(banco_hus, "FAMISANAR EPS", "TA0801", N22)
        # 13-10-2026 (grupo «contrato»): el control era la TA-G01, que niega el
        # contrato que la malla tiene con FAMISANAR y ya no se sirve aquí (el
        # mismo freno que `obtener_ejemplos_gold`). Queda la otra genérica.
        assert "TA-G07" not in servidas and "TA-G02" in servidas

    def test_n16_sin_la_de_neurocirugia(self, banco_hus):
        assert "TA-G05" not in self._codigos(banco_hus, "NUEVA EPS", "TA0201", N16)

    def test_sin_el_texto_como_antes(self, banco_hus):
        from app.api.routers.plantillas_gold import obtener_few_shot

        db = banco_hus()
        try:
            codigos = [
                p.codigo_glosa for p in obtener_few_shot(db, "FAMISANAR EPS", "TA0801", limite=20)
            ]
        finally:
            db.close()
        assert "TA-G07" in codigos
