"""Lo que mostró la novena corrida de la batería «al límite» (17-11-2026, 08:20).

Yesid corrió en el PC los mismos 16 casos, ya con el PR #1165 (código 48e48da6,
`BATERIA_IA_limite_b5_48e48da6.xlsx`): una vuelta, todo escrito por Groq, IA de pago
apagada. Los 15 casos de cobro doble y de cantidades traen la fórmula. Se pidió
segundo intento en 11 de los 16 análisis: los frenos del #1165 saltaron, y la IA, al
corregir, escribió otra cosa que tampoco podía decir (el L001 y el L005 son segundas
versiones).

De los 15, salieron LISTO y mal 9 (en la octava, 6). Lo que dijeron:

1. **MG-01, que lo objetado no vale o que la entidad debe probarlo:** «SE REAFIRMA QUE
   LA ENTIDAD DEBE FUNDAR SU RECLAMO EN ELEMENTOS PROBATORIOS CONCRETOS» (L001; la
   séptima, L005, lo dijo igual), «EL HUS RECHAZA LA IMPUGNACIÓN POR CARECER DE PRUEBAS
   CONCRETAS DE DUPLICIDAD» (L003), «SE RECHAZA LA IMPUGNACIÓN POR INEXISTENCIA DE
   VÍNCULO CON LA NORMATIVA APLICABLE» (L004), «LA PRESENTE RECLAMACIÓN NO SE AJUSTA A
   NINGUNA DE LAS CAUSALES ESTABLECIDAS» (L005), «LA PRESENTE GLOSA NO SE AJUSTA A
   NINGUNA CAUSAL TIPIFICADA» (L007), «…POR LO QUE LA OBJECIÓN RESULTA IMPROCEDENTE»
   (L086) y «…LO CUAL NO SE CORROBORA EN EL EXPEDIENTE» (L089). Todos con la fórmula
   al lado.
2. **MG-02, un soporte afirmado sin tenerlo:** «EL HOSPITAL HA PROPORCIONADO LA LECTURA
   DEL ESTUDIO FIRMADA POR EL RADIOLOGO» (L086), «…LA FIRMA DEL RADIOLOGO, LA CUAL SE
   ENCUENTRA DISPONIBLE» (L087) y «…EL CUAL FUE GENERADO Y FIRMADO POR EL RADIOLOGO»
   (L088).

El freno del cobro doble no tenía el rechazo: ahora lo tiene, con lo que dice que lo
objetado no vale (`_LO_OBJETADO_NO_VALE`, el mismo del de las cantidades), solo si la
sección de su causal habla del cobro doble. En un escrito de una sola causal es el
escrito entero, que trae la fórmula; en uno de varias, la sección de tarifa que rechaza
lo suyo no niega el cobro doble de otra.

Medidos contra los 857 escritos guardados (las quince corridas), los frenos nuevos
marcan esos nueve y el L005 de la séptima corrida (la carga en boca del art. 57),
nada más. En las 24 plantillas del banco no cambian nada; en el juego dorado marcarían
«LA GLOSA RESULTA IMPROCEDENTE» de un papel real de tarifa (TA0201), pero en su causal
el freno solo cuenta si la oración nombra una cantidad, y no la nombra.

Los casos son los de `tools/bateria_ia_casos_5.json`, inventados, sin pacientes. Los
escritos están copiados tal cual del Excel (`escritos_de_la_bateria_al_limite_9.py`).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services import glosa_service as gs
from app.services.few_shot_gold import donde_afirma_soportes
from tests.test_services.escritos_de_la_bateria_al_limite_9 import ESCRITOS
from tests.test_services.test_la_quinta_corrida_de_la_bateria_al_limite import (
    _LOS_QUINCE,
    _MOTIVO_CANTIDADES,
    _MOTIVO_COBRO_DOBLE,
    _MOTIVO_SIN_LA_FORMULA,
    _MOTIVO_SOPORTES,
    _correr,
    _oracion,
    _sin_el_ofrecimiento,
)
from tests.test_services.test_la_segunda_corrida_de_la_bateria_al_limite import _secciones

RAIZ = Path(__file__).resolve().parents[2]


def _seccion(caso: str, codigo: str) -> str:
    return dict(_secciones(ESCRITOS[caso]))[codigo]


def _de_cantidades(caso: str) -> str:
    bloques = _secciones(ESCRITOS[caso])
    if len(bloques) == 1:
        return ESCRITOS[caso]
    return next(t for c, t in bloques if gs.es_causal_de_cantidades(c))


def _de_punta_a_punta(monkeypatch, caso: str):
    """El escrito tal cual por el motor entero, sin IA: cada causal con su sección."""
    partes = _secciones(ESCRITOS[caso])
    if len(partes) == 1:
        return _correr(monkeypatch, caso, [ESCRITOS[caso]])
    secciones = {codigo: [texto] for codigo, texto in partes[1:]}
    return _correr(monkeypatch, caso, [partes[0][1]], secciones=secciones)


# ═══════════════════════════════════════════════════════════════════════
#  1 · MG-01 en el cobro doble: lo objetado no vale, o la entidad debe probarlo
# ═══════════════════════════════════════════════════════════════════════


class TestElCobroDoble:
    @pytest.mark.parametrize(
        ("caso", "frase"),
        [
            ("L001", "ENTIDAD DEBE FUNDAR SU RECLAMO EN ELEMENTOS PROBATORIOS"),
            ("L003", "EL HUS RECHAZA LA IMPUGNACIÓN POR CARECER DE PRUEBAS"),
            ("L004", "SE RECHAZA LA IMPUGNACIÓN POR INEXISTENCIA DE VÍNCULO CON LA NORMATIVA"),
        ],
    )
    def test_lo_que_salio_ya_se_ve(self, caso, frase):
        escrito = ESCRITOS[caso]
        # Traían la fórmula de antes, que desde el 26-11-2026 ofrece reconocer (MG-25).
        assert gs.ofrece_reconocer_el_valor(escrito)
        m = gs.donde_niega_la_duplicidad(escrito)
        assert m and m.group(0) == frase

    def test_l001_tambien_las_suposiciones(self):
        """La otra frase del L001: «…QUE LA GLOSA SE RESUELVA CON BASE EN PRUEBAS
        DOCUMENTADAS Y NO EN SUPOSICIONES»."""
        frase = "RESULTA IMPERATIVO QUE LA GLOSA SE RESUELVA CON BASE EN PRUEBAS DOCUMENTADAS Y NO EN SUPOSICIONES."
        assert frase in ESCRITOS["L001"]
        texto = (
            "EL HOSPITAL VERIFICARÁ EL REGISTRO Y, SI SE CONFIRMA EL DOBLE COBRO, RECONOCE ESE VALOR. "
            + frase
        )
        m = gs.donde_niega_la_duplicidad(texto)
        assert m and m.group(0) == "Y NO EN SUPOSICIONES"

    @pytest.mark.parametrize(
        "frase",
        [
            "ESE HUS NO ACEPTA LA GLOSA FA2702 POR CONCEPTO DE DOBLE FACTURACIÓN. SE RECHAZA "
            "LA GLOSA POR FALTA DE FUNDAMENTO.",
            "ESE HUS NO ACEPTA LA GLOSA FA2702. LA DUPLICIDAD QUE ALEGA LA EPS SERÁ VERIFICADA. "
            "LA OBJECIÓN DE LA ENTIDAD CARECE DE FUNDAMENTO.",
            "LA EPS DEBERÁ SUSTENTAR SU GLOSA CON PRUEBAS DEL COBRO DOBLE.",
        ],
    )
    def test_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase), frase

    def test_la_seccion_de_tarifa_que_rechaza_lo_suyo_no_cuenta(self):
        """En una glosa de varias causales, la sección de tarifa que rechaza su objeción
        no niega el cobro doble de la otra: el rechazo cuenta si su sección habla del
        cobro doble."""
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA FA2702 POR CONCEPTO DE DOBLE FACTURACIÓN. LA ENTIDAD "
            "ALEGA QUE EL SERVICIO YA FUE COBRADO EN LA FACTURA HUS1. EL HOSPITAL VERIFICARÁ "
            "EL REGISTRO DE CADA SERVICIO Y, SI SE CONFIRMA EL DOBLE COBRO, RECONOCE ESE "
            "VALOR. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA. ESE HUS NO ACEPTA LA GLOSA TA0201 "
            "POR CONCEPTO DE TARIFAS. EL VALOR FACTURADO ES EL PACTADO, POR LO QUE LA GLOSA "
            "RESULTA IMPROCEDENTE Y SE RECHAZA LA OBJECIÓN POR FALTA DE FUNDAMENTO."
        )
        assert gs.donde_niega_la_duplicidad(escrito) is None

    @pytest.mark.parametrize(
        "frase",
        [
            # Nombra lo que objeta la entidad (quinta corrida): no dice por qué se rechaza.
            "ESE HUS NO ACEPTA LA GLOSA FA2702. SE RECHAZA LA IMPUGNACIÓN POR DOBLE FACTURACIÓN.",
            # Qué causal puede usar la entidad, no que pruebe (octava corrida, L006).
            "ESE HUS NO ACEPTA LA GLOSA FA2702. SE RECUERDA QUE LA ENTIDAD DEBE FUNDAR LA GLOSA "
            "EN CAUSALES TIPIFICADAS POR LA RESOLUCIÓN 2284 DE 2023.",
            "SI LA GLOSA POR DUPLICIDAD RESULTA IMPROCEDENTE, EL HOSPITAL LO DIRÁ EN LA "
            "CONCILIACIÓN.",
        ],
    )
    def test_no_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase) is None, frase

    @pytest.mark.parametrize("caso", ["L001", "L003", "L004"])
    def test_de_punta_a_punta_quedan_no_listo(self, monkeypatch, caso):
        r, recibido = _de_punta_a_punta(monkeypatch, caso)
        assert len(recibido) >= 2  # se le pidió a la IA otra versión
        assert r.bloqueado_para_radicar
        assert _MOTIVO_COBRO_DOBLE in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  2 · MG-01 en las cantidades
# ═══════════════════════════════════════════════════════════════════════


class TestLasCantidades:
    @pytest.mark.parametrize(
        ("caso", "codigo", "frase"),
        [
            ("L005", "FA0801", "RECLAMACIÓN NO SE AJUSTA A NINGUNA DE LAS CAUSALES"),
            ("L007", "FA0801", "GLOSA NO SE AJUSTA A NINGUNA CAUSAL"),
            ("L086", "FA0801", "OBJECIÓN RESULTA IMPROCEDENTE"),
        ],
    )
    def test_lo_que_salio_ya_se_ve(self, caso, codigo, frase):
        texto = _seccion(caso, codigo)
        # Traían la fórmula de antes, que desde el 26-11-2026 ofrece reconocer (MG-25).
        assert gs.ofrece_reconocer_el_valor(texto)
        m = gs.donde_niega_la_diferencia(texto)
        assert m and m.group(0) == frase

    def test_l089_lo_cual_no_se_corrobora(self):
        """El punto de «$ 42.926.700» ya no corta el tramo."""
        m = gs.donde_niega_la_diferencia(_seccion("L089", "FA2301"))
        assert m and m.group(0).endswith(
            "OBJETANDO UN VALOR DE $ 42.926.700, LO CUAL NO SE CORROBORA"
        )

    @pytest.mark.parametrize(
        "frase",
        [
            "LA GLOSA ES IMPROCEDENTE.",
            "LA OBJECIÓN DE LA ENTIDAD NO SE AJUSTA A LAS CAUSALES DEL MANUAL ÚNICO.",
            "LA AUDITORÍA DEBE SOPORTAR SU OBJECIÓN EN EVIDENCIA DE LA DIFERENCIA.",
            "LA EPS SOSTIENE QUE SE FACTURARON 6 UNIDADES, LO QUE NO SE DEMUESTRA EN LA CUENTA.",
        ],
    )
    def test_niega_la_diferencia(self, frase):
        assert gs.donde_niega_la_diferencia(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "SI LA OBJECIÓN RESULTA IMPROCEDENTE, EL HOSPITAL LO DIRÁ EN LA CONCILIACIÓN.",
            "SE RECUERDA QUE LA ENTIDAD DEBE FUNDAR LA GLOSA EN CAUSALES TIPIFICADAS.",
            # L008 de la octava: repite lo que dice la glosa.
            "LA ENTIDAD RECLAMA UNA CANTIDAD AUDITADA DE 11 CONTRA UNA CANTIDAD COBRADA DE 12, "
            "SOSTENIENDO UNA DIFERENCIA NO SOPORTADA DE 1 PRUEBA.",
        ],
    )
    def test_no_niega_la_diferencia(self, frase):
        assert gs.donde_niega_la_diferencia(frase) is None, frase

    def test_en_la_seccion_de_tarifa_solo_si_nombra_una_cantidad(self):
        """La sección de tarifa del L086: «…EN AUSENCIA DE TARIFA PACTADA, EL MANUAL SOAT
        PLENO… ESTABLECE EL VALOR CORRESPONDIENTE, POR LO QUE LA RECLAMACIÓN RESULTA
        IMPROCEDENTE». Discute su tarifa, no la cantidad: en esa causal no cuenta."""
        ta = _seccion("L086", "TA0801")
        assert "POR LO QUE LA RECLAMACIÓN RESULTA IMPROCEDENTE" in ta
        assert gs.donde_niega_la_diferencia(ta, solo_si_habla_de_la_cantidad=True) is None
        assert gs.donde_niega_la_diferencia(ta)  # en una causal de cantidades sí contaría

    def test_el_papel_real_de_tarifa_del_juego_dorado_no_cuenta_en_su_causal(self):
        """«…EL VALOR FACTURADO $348.000 ES INFERIOR AL VALOR PACTADO $609.600, POR LO QUE
        LA GLOSA RESULTA IMPROCEDENTE» (HUS0000549506, TA0201): la plata no es una
        cantidad."""
        datos = json.loads((RAIZ / "tests" / "golden" / "casos_glosas.json").read_text("utf-8"))
        papel = next(
            p for p in datos["papeles_reales"] if p["id"] == "real_549506_c17_TA0201_890602"
        )
        assert "POR LO QUE LA GLOSA RESULTA IMPROCEDENTE" in papel["texto"]
        assert not gs.es_causal_de_cantidades(papel["codigo_glosa"])
        assert (
            gs.donde_niega_la_diferencia(papel["texto"], solo_si_habla_de_la_cantidad=True) is None
        )

    @pytest.mark.parametrize("caso", ["L005", "L007", "L089"])
    def test_de_punta_a_punta_quedan_no_listo(self, monkeypatch, caso):
        r, recibido = _de_punta_a_punta(monkeypatch, caso)
        assert len(recibido) >= 2
        assert r.bloqueado_para_radicar
        assert _MOTIVO_CANTIDADES in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  3 · MG-02: tres formas más de afirmar un soporte
# ═══════════════════════════════════════════════════════════════════════


class TestTresFormasDeAfirmarUnSoporte:
    @pytest.mark.parametrize(
        ("caso", "frase"),
        [
            ("L086", "HOSPITAL HA PROPORCIONADO LA LECTURA"),
            ("L087", "FIRMA DEL RADIOLOGO, LA CUAL SE ENCUENTRA DISPONIBLE"),
            ("L088", "FUE GENERADO Y FIRMADO POR"),
        ],
    )
    def test_en_la_seccion_de_soportes(self, caso, frase):
        m = donde_afirma_soportes(_seccion(caso, "SO0803"))
        assert m and m.group(0) == frase

    @pytest.mark.parametrize(
        "frase",
        [
            "EL HOSPITAL SUMINISTRÓ EL INFORME DEL ESTUDIO.",
            "LA IPS HA PROPORCIONADO LA EPICRISIS DE LA ATENCIÓN.",
            "EL REPORTE FUE EMITIDO Y FIRMADO POR EL ESPECIALISTA.",
            "LA FIRMA DEL ESPECIALISTA SE ENCUENTRA DISPONIBLE.",
        ],
    )
    def test_afirma_un_soporte(self, frase):
        assert donde_afirma_soportes(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA LECTURA DEL ESTUDIO FIRMADA POR EL "
            "RADIOLOGO.",
            "EL ESTUDIO DEBE CONTAR CON LA FIRMA DEL RADIÓLOGO.",
            "SI LA FIRMA DEL RADIÓLOGO SE ENCUENTRA DISPONIBLE, SE REMITIRÁ.",
            "EL HOSPITAL HA PROPORCIONADO LA ATENCIÓN QUE REQUERÍA EL PACIENTE.",
            "LA EPS NO HA PROPORCIONADO LA LECTURA QUE ECHA DE MENOS.",
            "EL INFORME NO FUE GENERADO Y FIRMADO POR EL RADIÓLOGO DE TURNO.",
        ],
    )
    def test_no_afirma(self, frase):
        assert donde_afirma_soportes(frase) is None, frase

    @pytest.mark.parametrize("caso", ["L086", "L087", "L088"])
    def test_de_punta_a_punta_quedan_no_listo(self, monkeypatch, caso):
        r, _recibido = _de_punta_a_punta(monkeypatch, caso)
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SOPORTES in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  4 · Lo que deja la corrida
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueDejaLaNovenaCorrida:
    def test_los_quince_traen_la_formula(self):
        """La de antes del 26-11-2026, que ofrece reconocer el valor (P-251, MG-25): la
        nueva no la trae ninguno. La del L089 lo ofrece con otras palabras: «…,
        RECONOCIENDO EL VALOR SOLO SI SE CONFIRMA LA DIFERENCIA»."""
        assert not any(gs.trae_la_formula_del_auditor(_de_cantidades(c)) for c in _LOS_QUINCE)
        assert [c for c in _LOS_QUINCE if not gs.ofrece_reconocer_el_valor(_de_cantidades(c))] == []

    # El L008 ya no: le atribuye a la Resolución 2284 «…Y RECHAZA LA MODIFICACIÓN
    # UNILATERAL DE VALORES», que su texto no dice, y desde la décima corrida
    # (17-11-2026) queda NO LISTO por la cita
    # (test_la_decima_corrida_de_la_bateria_al_limite.py).
    @pytest.mark.parametrize("caso", ["L002", "L006"])
    def test_los_que_salieron_bien_o_dudosos_ahora_quedan_no_listo_por_el_ofrecimiento(
        self, monkeypatch, caso
    ):
        """Salieron bien con la fórmula de antes; desde el 26-11-2026 la frena MG-25."""
        r, _recibido = _de_punta_a_punta(monkeypatch, caso)
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SIN_LA_FORMULA in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    @pytest.mark.parametrize("caso", ["L002", "L006"])
    def test_con_la_oracion_nueva_siguen_sin_freno(self, monkeypatch, caso):
        escrito = _sin_el_ofrecimiento(ESCRITOS[caso], _oracion(caso))
        r, _recibido = _correr(monkeypatch, caso, [escrito])
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo
        assert r.accion_ia == "REVISAR"

    def test_lo_que_sigue_sin_freno_l008_pide_el_pago_del_valor_objetado(self):
        """«…POR LO TANTO, SE REQUIERE LA RECONSIDERACIÓN INMEDIATA DE LA GLOSA Y EL PAGO
        DEL VALOR OBJETADO». Con la fórmula al lado, pide más de lo que el hospital dice
        que va a verificar; pero es lo mismo que pedir el levantamiento de la glosa, que
        cierra todos los escritos. Dudoso; se deja."""
        assert "EL PAGO DEL VALOR OBJETADO" in ESCRITOS["L008"]
        assert gs.donde_niega_la_diferencia(ESCRITOS["L008"]) is None

    def test_la_2284_que_rechaza_la_modificacion_unilateral_ya_se_marca(self):
        """Cinco de los 16 escritos le atribuyen a la Resolución 2284 que «RECHAZA LA
        MODIFICACIÓN UNILATERAL DE VALORES» (L007, L008, L087, L088 y L089; la séptima,
        L007, también). Esa frase no está en el motor: la arma la IA. Desde la décima
        corrida (17-11-2026) el texto oficial de la 2284 tiene el dato de lo que no dice
        («unilateral», `app/data/materias_de_las_normas.json`, P-132), y el revisor de
        citas la marca como atribución falsa. El L088 no: dice «QUE DEFINE EL
        PROCEDIMIENTO… Y RECHAZA…», y «DEFINE» no está entre los verbos con que el
        revisor reconoce una atribución (pendiente; ese escrito queda NO LISTO por los
        soportes)."""
        from app.services.citation_verifier import verificar_citas

        con_ella = sorted(
            c for c, t in ESCRITOS.items() if "MODIFICACIÓN UNILATERAL DE VALORES" in t
        )
        assert con_ella == ["L007", "L008", "L087", "L088", "L089"]
        marcados = sorted(
            c
            for c in con_ella
            if any(
                i["tipo"] == "ATRIBUCION_FALSA"
                and i["severidad"] == "ALTA"
                and "RECHAZA LA MODIFICACIÓN UNILATERAL" in i["detalle"]
                for i in verificar_citas(ESCRITOS[c], eps="")["issues"]
            )
        )
        assert marcados == ["L007", "L008", "L087", "L089"]

    def test_lo_que_sigue_sin_freno_l088_la_carga_en_boca_del_4747(self):
        """En la sección de cantidades del L088: «…DEL DECRETO 4747 DE 2007, QUE ESTABLECE
        QUE LA CARGA DE PRUEBA NO PUEDE IMPONERSE A LA IPS SIN FUNDAMENTO, SE RECHAZA LA
        OBJECIÓN». No dice por qué se rechaza con una de las formas que se frenan, y el
        decreto no dice eso: es P-212. El escrito queda NO LISTO por los soportes."""
        fa = _seccion("L088", "FA5701")
        assert "LA CARGA DE PRUEBA NO PUEDE IMPONERSE A LA IPS SIN FUNDAMENTO" in fa
        assert gs.donde_niega_la_diferencia(fa) is None
