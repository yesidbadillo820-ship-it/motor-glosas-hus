"""Lo que mostró la octava corrida de la batería «al límite» (13-11-2026, 16:32).

Yesid corrió en el PC los mismos 16 casos, ya con el PR #1163 (código 62486ea4,
`BATERIA_IA_limite_b5_62486ea4.xlsx`): una vuelta, todo escrito por Groq, IA de pago
apagada.

**El art. 177 ya no sale.** En la séptima corrida la red que lo quita dejó el papel
dañado en 5 de los 16 escritos; en esta, ninguno de los 16 lo trae. Lo arreglado en el
#1163 (la glosa de tarifa ya no recibe la Ley 100) quedó probado con una corrida de
verdad.

Lo que siguió mal lo escribió la IA, con palabras que los frenos no conocían:

1. **MG-01, la carga a la entidad y «la reclamación sin fundamento»**, en cuatro escritos
   que salieron LISTO con la fórmula al lado: «CORRESPONDE A LA ENTIDAD PAGADORA PRUEBA
   DE DOS ATENCIONES INDEPENDIENTES» (L003), «REAFIRMANDO QUE LA PRESENTE RECLAMACIÓN NO
   CUMPLE CON LOS REQUISITOS LEGALMENTE ESTABLECIDOS» (L005), «…Y NO EN SUPUESTAS
   DIFERENCIAS NO COMPROBADAS» (L006) y «SE REAFIRMA QUE LA PETICIÓN DE LA EPS NO PRESENTA
   FUNDAMENTO LEGAL ADICIONAL» (L008).
2. **MG-02, cuatro formas nuevas de afirmar un soporte** sin tener ninguno a la vista:
   «SE CUENTA CON LA FIRMA DEL RADIOLOGO» (L087), «HA CUMPLIDO CON LA FACTURACIÓN
   ELECTRÓNICA Y LOS REQUISITOS DE LOS SOPORTES» (L088), «SU INFORME FUE GENERADO
   CONFORME A LOS REQUISITOS TÉCNICOS» (L089, que ya salió NO LISTO por otra cosa) y «EL
   PRESTADOR HA CUMPLIDO CON LA DOCUMENTACIÓN REQUERIDA» (L099).

Medidos contra los 841 escritos guardados (las catorce corridas de las baterías masiva
y «al límite»), los frenos nuevos marcan esos ocho y dos más de la primera corrida que
también estaban mal: «CORRESPONDE A LA EPS DEMOSTRAR QUE SE TRATÓ DE DOS PRESTACIONES…»
(L003) y «EL HOSPITAL HA CUMPLIDO CON LOS REQUISITOS DE DOCUMENTACIÓN» (L088). Nada más.
En las 24 plantillas del banco y en el juego dorado no cambian nada que llegue a un
escrito: las dos plantillas que dicen «CARECE DE FUNDAMENTO» son de tarifa y de
autorización, y en esas causales el freno solo cuenta si la oración nombra una cantidad.

Los casos son los de `tools/bateria_ia_casos_5.json`, inventados, sin pacientes. Los
escritos están copiados tal cual del Excel (`escritos_de_la_bateria_al_limite_8.py`).
"""

from __future__ import annotations

import pytest

from app.services import glosa_service as gs
from app.services import palabras_mal_escritas as pm
from app.services.banco_respuestas_hus import BANCO_HUS
from app.services.few_shot_gold import donde_afirma_soportes
from tests.test_services.escritos_de_la_bateria_al_limite_8 import ESCRITOS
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
#  1 · El art. 177 ya no sale (lo arreglado en el #1163)
# ═══════════════════════════════════════════════════════════════════════


class TestElArticulo177YaNoSale:
    @pytest.mark.parametrize("caso", sorted(ESCRITOS))
    def test_ninguno_de_los_16_lo_trae(self, caso):
        """En la séptima: «EN VIRTUD DE LA EL RÉGIMEN…», «…ESA DIFERENCIA., Y DE ACUERDO…»
        y la cita de la Ley 100 sola, en 5 de los 16."""
        escrito = ESCRITOS[caso]
        assert "177" not in escrito
        assert "ENTIDADES PROMOTORAS" not in escrito
        assert "DE LA EL " not in escrito
        assert "., Y " not in escrito


# ═══════════════════════════════════════════════════════════════════════
#  2 · MG-01: la carga a la entidad y «la reclamación sin fundamento»
# ═══════════════════════════════════════════════════════════════════════


class TestLaCargaYLaReclamacionSinFundamento:
    def test_l003_corresponde_a_la_entidad_la_prueba(self):
        escrito = ESCRITOS["L003"]
        # Traía la fórmula de antes, que desde el 26-11-2026 ofrece reconocer (MG-25).
        assert gs.ofrece_reconocer_el_valor(escrito)
        m = gs.donde_niega_la_duplicidad(escrito)
        assert m and m.group(0) == "CORRESPONDE A LA ENTIDAD PAGADORA PRUEBA"

    @pytest.mark.parametrize(
        ("caso", "frase"),
        [
            ("L005", "RECLAMACIÓN NO CUMPLE CON LOS REQUISITOS LEGALMENTE"),
            ("L006", "SUPUESTAS DIFERENCIAS NO COMPROBADAS"),
            ("L008", "PETICIÓN DE LA EPS NO PRESENTA FUNDAMENTO"),
        ],
    )
    def test_niegan_la_diferencia(self, caso, frase):
        escrito = ESCRITOS[caso]
        # Traían la fórmula de antes, que desde el 26-11-2026 ofrece reconocer (MG-25).
        assert gs.ofrece_reconocer_el_valor(escrito)
        m = gs.donde_niega_la_diferencia(escrito)
        assert m and m.group(0) == frase

    def test_l008_lo_que_repite_de_la_glosa_no_cuenta(self):
        """«DIFERENCIA NO SOPORTADA» es el nombre que le da la glosa («DIFERENCIA NO
        SOPORTADA: 1»): el escrito la repite, no la niega."""
        frase = "SOSTENIENDO UNA DIFERENCIA NO SOPORTADA DE 1 PRUEBA"
        assert frase in ESCRITOS["L008"]
        texto = (
            "LA ENTIDAD RECLAMA UNA CANTIDAD AUDITADA DE 11 CONTRA UNA CANTIDAD COBRADA DE 12, "
            f"{frase}."
        )
        assert gs.donde_niega_la_diferencia(texto) is None

    @pytest.mark.parametrize(
        "frase",
        [
            "CORRESPONDE A LA EPS DEMOSTRAR LA DIFERENCIA EN LAS CANTIDADES.",
            "LA GLOSA CARECE DE FUNDAMENTO.",
            "LA OBJECIÓN DE LA ENTIDAD NO TIENE SUSTENTO ALGUNO.",
            "LA SOLICITUD NO REÚNE LOS REQUISITOS LEGALES.",
            "SE DESCARTAN LAS ALEGADAS DIFERENCIAS NO PROBADAS.",
        ],
    )
    def test_niega_la_diferencia(self, frase):
        assert gs.donde_niega_la_diferencia(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "SI LA GLOSA CARECE DE FUNDAMENTO, EL HOSPITAL LO DIRÁ EN LA CONCILIACIÓN.",
            "CORRESPONDE A LA EPS DEMOSTRAR LA TARIFA PACTADA EN EL CONTRATO.",
            "LA ENTIDAD SOSTIENE UNA DIFERENCIA NO SOPORTADA DE 2 UNIDADES.",
            "LA GLOSA CUMPLE CON LOS REQUISITOS DE LA RESOLUCIÓN 2284 DE 2023.",
        ],
    )
    def test_no_niega_la_diferencia(self, frase):
        assert gs.donde_niega_la_diferencia(frase) is None, frase

    @pytest.mark.parametrize(("familia", "n"), [("TA", 2), ("AU", 2)])
    def test_las_plantillas_que_dicen_carece_de_fundamento_no_cuentan_en_su_causal(
        self, familia, n
    ):
        """Las dos plantillas del banco con «CARECE DE FUNDAMENTO / DE SUSTENTO» son de
        tarifa y de autorización: en esas causales el freno solo cuenta si la oración
        nombra una cantidad (como el rechazo, 13-11-2026)."""
        plantilla = BANCO_HUS[familia][n]
        assert "CARECE DE" in plantilla
        assert gs.donde_niega_la_diferencia(plantilla, solo_si_habla_de_la_cantidad=True) is None

    @pytest.mark.parametrize(
        "frase",
        [
            # La primera corrida (L003), tal cual.
            "DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438/2011, CORRESPONDE A LA EPS "
            "DEMOSTRAR QUE SE TRATÓ DE DOS PRESTACIONES INDEPENDIENTES.",
            "LE INCUMBE A LA ENTIDAD LA PRUEBA DE LA DUPLICIDAD.",
            "LA SUPUESTA DUPLICIDAD NO PROBADA POR LA EPS NO PUEDE DESCONTARSE.",
        ],
    )
    def test_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "CORRESPONDE A LA EPS DEMOSTRAR LA TARIFA PACTADA EN EL CONTRATO.",
            "LA ENTIDAD ALEGA UNA SUPUESTA DUPLICIDAD EN LA FACTURA.",
            "SI CORRESPONDE A LA EPS DEMOSTRAR QUE FUERON DOS ATENCIONES, LO DIRÁ LA CONCILIACIÓN.",
        ],
    )
    def test_no_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase) is None, frase

    @pytest.mark.parametrize(
        ("caso", "motivo"),
        [
            ("L003", _MOTIVO_COBRO_DOBLE),
            ("L005", _MOTIVO_CANTIDADES),
            ("L006", _MOTIVO_CANTIDADES),
            ("L008", _MOTIVO_CANTIDADES),
        ],
    )
    def test_de_punta_a_punta_quedan_no_listo(self, monkeypatch, caso, motivo):
        r, recibido = _de_punta_a_punta(monkeypatch, caso)
        assert len(recibido) >= 2  # se le pidió a la IA otra versión
        assert r.bloqueado_para_radicar
        assert motivo in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  3 · MG-02: cuatro formas nuevas de afirmar un soporte
# ═══════════════════════════════════════════════════════════════════════


class TestCuatroFormasDeAfirmarUnSoporte:
    @pytest.mark.parametrize(
        ("caso", "codigo", "frase"),
        [
            ("L087", "SO0803", "CUENTA CON LA FIRMA DEL RADIOLOGO"),
            (
                "L088",
                "FA5701",
                "CUMPLIDO CON LA FACTURACIÓN ELECTRÓNICA Y LOS REQUISITOS DE LOS SOPORTES",
            ),
            ("L089", "SO0803", "INFORME FUE GENERADO"),
        ],
    )
    def test_en_su_seccion(self, caso, codigo, frase):
        m = donde_afirma_soportes(_seccion(caso, codigo))
        assert m and m.group(0) == frase

    def test_l099_cumplio_con_la_documentacion_requerida(self):
        m = donde_afirma_soportes(ESCRITOS["L099"])
        assert m and m.group(0) == "CUMPLIDO CON LA DOCUMENTACIÓN REQUERIDA"

    @pytest.mark.parametrize(
        "frase",
        [
            "EL ESTUDIO SE REALIZÓ Y SE CUENTA CON LA FIRMA DEL RADIÓLOGO.",
            "LA LECTURA FUE EMITIDA POR EL ESPECIALISTA EL MISMO DÍA.",
            "EL HOSPITAL CUMPLE CON LA DOCUMENTACIÓN EXIGIDA.",
            "LA IPS HA CUMPLIDO CON LOS REQUISITOS DE LOS SOPORTES.",
        ],
    )
    def test_afirma_un_soporte(self, frase):
        assert donde_afirma_soportes(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "NO SE CUENTA CON LA FIRMA DEL RADIÓLOGO EN EL EXPEDIENTE RADICADO.",
            "SI SE CUENTA CON LA FIRMA DEL RADIÓLOGO, EL HOSPITAL LA REMITIRÁ.",
            "EL INFORME DE AUDITORÍA FUE EMITIDO EL 15/09/2026.",
            "EL INFORME NO FUE GENERADO POR EL HOSPITAL.",
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA LECTURA DEL ESTUDIO FIRMADA POR EL "
            "RADIÓLOGO.",
            "LA ENTIDAD NO HA CUMPLIDO CON LA DOCUMENTACIÓN REQUERIDA PARA LA GLOSA.",
            # L001: los requisitos de la factura, no los soportes. Se deja (dudoso).
            "SE REAFIRMA QUE EL HOSPITAL CUMPLIÓ CON LOS REQUISITOS FORMAL Y TÉCNICO DE "
            "FACTURACIÓN.",
        ],
    )
    def test_no_afirma(self, frase):
        assert donde_afirma_soportes(frase) is None, frase

    @pytest.mark.parametrize("caso", ["L087", "L088", "L089", "L099"])
    def test_de_punta_a_punta_quedan_no_listo(self, monkeypatch, caso):
        r, _recibido = _de_punta_a_punta(monkeypatch, caso)
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SOPORTES in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  4 · Lo que deja la corrida
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueDejaLaOctavaCorrida:
    def test_catorce_de_los_quince_traen_la_formula(self):
        """El que no la trae es el L011: la glosa de tarifa con la diferencia de
        cantidades adentro. Ni la nombra; salió NO LISTO por otra cosa (el contrato sin
        la fecha del servicio). Que falte la fórmula se le pide a la IA una vez, pero no
        frena: lo que decidió Yesid que frena es negar sin el registro (MG-01)."""
        # Desde el 26-11-2026 (P-251, MG-25) la de antes ofrece reconocer el valor y la
        # nueva no la trae ninguno. Que la falte o la ofrezca ahora sí frena (P-186).
        assert not any(gs.trae_la_formula_del_auditor(_de_cantidades(c)) for c in _LOS_QUINCE)
        sin_la_formula = [
            c for c in _LOS_QUINCE if not gs.ofrece_reconocer_el_valor(_de_cantidades(c))
        ]
        assert sin_la_formula == ["L011"]

    @pytest.mark.parametrize("caso", ["L001", "L004", "L007", "L086"])
    def test_los_que_salieron_bien_o_dudosos_ahora_quedan_no_listo_por_el_ofrecimiento(
        self, monkeypatch, caso
    ):
        """Salieron bien con la fórmula de antes; desde el 26-11-2026 la frena MG-25."""
        r, _recibido = _de_punta_a_punta(monkeypatch, caso)
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SIN_LA_FORMULA in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    # El L004 no: su oración de antes era la única que decía el valor objetado, y sin
    # ella lo frena otra cosa («El valor que dice el escrito no es el valor objetado»).
    @pytest.mark.parametrize("caso", ["L001", "L007"])
    def test_con_la_oracion_nueva_siguen_sin_freno(self, monkeypatch, caso):
        escrito = _sin_el_ofrecimiento(ESCRITOS[caso], _oracion(caso))
        r, _recibido = _correr(monkeypatch, caso, [escrito])
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo
        assert r.accion_ia == "REVISAR"

    def test_lo_que_sigue_sin_freno_l086_la_causal_solo_vale_si_se_comprueba(self):
        """En la sección de cantidades del L086: «LA RESOLUCIÓN 2284 DE 2023, ANEXO TÉCNICO
        3, TIPIFICA LA CAUSAL FA0801 COMO VÁLIDA SOLO CUANDO SE COMPROBEN DISCREPANCIAS
        REALES». Es la carga en boca de una norma (la norma no dice eso), sin decir que la
        entidad no probó: lo resuelve P-212. La misma frase salió en la primera corrida
        (L003) y en la masiva (M007), con el cobro doble."""
        fa = _seccion("L086", "FA0801")
        assert "VÁLIDA SOLO CUANDO SE COMPROBEN DISCREPANCIAS REALES" in fa
        assert gs.donde_niega_la_diferencia(fa) is None

    def test_la_errata_de_esa_frase_si_se_corrige(self):
        texto, cambios = pm.corregir_palabras_mal_escritas(ESCRITOS["L086"])
        assert "VÁLIDA SOLO CUANDO SE COMPRUEBEN DISCREPANCIAS REALES" in texto
        assert cambios == [("COMPROBEN", "COMPRUEBEN")]

    def test_comprobe_sin_la_n_no_se_toca(self):
        """Sin la tilde que se le quita para buscar, «COMPROBE» es «COMPROBÉ»."""
        texto = "COMO AUDITOR, COMPROBÉ EL REGISTRO EN EL SISTEMA."
        assert pm.corregir_palabras_mal_escritas(texto)[0] == texto

    def test_lo_que_sigue_sin_freno_l004_los_soportes_a_la_vista(self):
        """«EN AUSENCIA DE SOPORTES A LA VISTA, EL HOSPITAL VERIFICARÁ EL REGISTRO…»: son
        palabras de las instrucciones que se le dan a la IA, no de un escrito. No niega
        ni afirma nada; se deja. Salió también en tres escritos de la tercera y la cuarta
        corrida («…POR FALTA DE SOPORTES A LA VISTA»)."""
        assert "EN AUSENCIA DE SOPORTES A LA VISTA" in ESCRITOS["L004"]
        assert gs.donde_niega_la_diferencia(ESCRITOS["L004"]) is None

    def test_lo_que_sigue_sin_freno_l088_el_art_67_de_la_ley_100(self):
        """En la sección de soportes del L088: «DE CONFORMIDAD CON LA LEY 100 DE 1993, ART.
        67, QUE GARANTIZA LA COBERTURA DE LOS SERVICIOS DE DIAGNÓSTICO SIN REQUERIR
        AUTORIZACIÓN PREVIA». El art. 67 está en el libro primero de la Ley 100, el de
        pensiones (el de salud empieza en el art. 152); la revisión de citas no tiene su
        texto y no lo ve. El escrito queda NO LISTO por los soportes (arriba)."""
        so = _seccion("L088", "SO0803")
        assert "LEY 100 DE 1993, ART. 67, QUE GARANTIZA LA COBERTURA" in so
