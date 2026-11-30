"""Lo que mostró la cuarta corrida de la batería «al límite» (13-11-2026, 08:35).

Yesid corrió en el PC los mismos 16 casos, ya con el PR #1148 (código 7685e122,
`BATERIA_IA_limite_b5_7685e122.xlsx`): una vuelta, todo escrito por Groq, IA de pago
apagada. De los 15 casos de cobro doble y de cantidades: los 15 con REVISAR, 10 con
la fórmula «verificará el registro y, si se confirma, reconoce ese valor», 5 NO LISTO
(antes 2) y solo 2 LISTO y mal (antes 4): L002 y L089. El L099 copió la frase que la
glosa mandaba escribir y el freno del PR #1143 lo dejó NO LISTO.

Después de cuatro corridas el defecto de fondo es uno solo: la IA no siempre escribe
la fórmula, y cada vez la esquiva de otra manera. Estas pruebas dejan fijo lo que se
arregló:

1. **La oración de la fórmula se le dicta a la IA**, lista para copiar, en la regla
   del caso y en el pedido del segundo intento. Es lo que se hizo el 14-10 con «EL
   HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD…» (MG-02), que desde entonces la IA copia
   casi siempre. En la glosa de tarifa que trae cantidades adentro, la oración solo
   compromete el valor de esa diferencia.
2. **La regla le dice además que no escriba que al hospital le corresponde probar.**
   Salió siete veces en tres corridas, también donde la glosa no lo decía.
3. **El motor reconoce la fórmula dicha con otras palabras:** «DE SER CORRECTO EL DOBLE
   COBRO, RECONOCERÁ EL VALOR» (L003) y «DE SER CONFIRMADA LA DIFERENCIA…» (L005). «DE
   SER CORRECTO, RECONOCERÁ EL VALOR FACTURADO» sigue sin contar: es la fórmula al revés.
4. **Tres formas de negar que los frenos no veían** (MG-01): «LA AFIRMACION DE LA
   AUDITORIA DE QUE LA MISMA ATENCIÓN… REPRESENTA DOBLE FACTURACIÓN NO SE AJUSTA»
   (L003), «LA ENTIDAD ALEGÓ QUE…, LO CUAL NO SE AJUSTA A LOS REGISTROS DE FACTURACIÓN
   DEL HOSPITAL» (L008) y «…SIN FUNDAMENTO DOCUMENTAL QUE SUSTENTE DICHA DISCREPANCIA»
   (L089).
5. **«EL HOSPITAL HA PRESENTADO LA DOCUMENTACIÓN REQUERIDA»** (L089, sección de
   soportes), sin ningún soporte a la vista (MG-02).
6. **«SE RECHAZA LA GLosa»** (L088): la mayúscula que se soltó a media palabra.
7. **Si la IA pone la oración dictada entre chevrones**, el revisor de citas no la
   toma por la cita inventada de una norma (le pedía quitarla). Atribuida a una norma,
   sí se sigue marcando. No salió en la corrida: lo mostró el ensayo del arreglo.

Lo que NO arregla esto, porque lo decide Yesid (P-186): el L002 no niega con una forma
que el freno conozca y tampoco trae la fórmula; sale LISTO con REVISAR.

Los casos son los de `tools/bateria_ia_casos_5.json`, inventados, sin pacientes. Los
escritos están copiados tal cual del Excel (`escritos_de_la_bateria_al_limite_4.py`).

26-11-2026 (P-251, MG-25; Yesid: «si quítelo también, no se acepta nada»). La oración
que se dicta ya no ofrece reconocer el valor: el hospital verificará el registro y lo
pondrá a disposición de la entidad en la mesa de conciliación. Los escritos de esta
corrida que traían la fórmula de antes, con esas palabras o con otras, ahora reciben
el segundo pedido para que la quiten, y si insisten quedan NO LISTO.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from app.services import citation_verifier as cv
from app.services import glosa_service as gs
from app.services import multi_codigo as mc
from app.services import palabras_mal_escritas as pm
from app.services import reglas_casos_fno as rcf
from app.services.few_shot_gold import donde_afirma_soportes
from app.services.frase_ordenada import frase_ordenada_que_copia
from tests.test_services.escritos_de_la_bateria_al_limite_2 import ESCRITOS as ESCRITOS_2
from tests.test_services.escritos_de_la_bateria_al_limite_3 import ESCRITOS as ESCRITOS_3
from tests.test_services.escritos_de_la_bateria_al_limite_4 import ESCRITOS
from tests.test_services.test_bateria_9c39ebc3_cobrodoble import _motor
from tests.test_services.test_la_segunda_corrida_de_la_bateria_al_limite import (
    _la_seccion,
    _secciones,
)

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))
import probar_ia as pia  # noqa: E402

_CASOS = {
    c["id"]: c
    # 30-11-2026: las respuestas de la IA de estas pruebas se grabaron con los casos de la
    # batería como era antes de la malla del 18-11-2026 (la copia fija de abajo). La de
    # `tools/` se volvió a generar con la malla nueva y sus casos cambiaron.
    for c in json.loads(
        (RAIZ / "tests" / "test_services" / "bateria_ia_casos_5_grabada.json").read_text("utf-8")
    )["casos"]
}
_MOTIVO_CANTIDADES = (
    "Niega la diferencia de cantidades que precisa la entidad sin un registro que lo pruebe"
)
_MOTIVO_COBRO_DOBLE = "Niega el cobro doble que precisa la entidad sin un registro que lo pruebe"
_MOTIVO_SOPORTES = "Dice que aportó soportes pero no señala ninguno"
_DEL_COBRO_DOBLE = (
    "EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA {} Y LO PONDRÁ A DISPOSICIÓN DE LA ENTIDAD "
    "EN LA MESA DE CONCILIACIÓN."
)
_DE_CANTIDADES = (
    "EL HOSPITAL VERIFICARÁ EL REGISTRO DEL SERVICIO Y LO PONDRÁ A DISPOSICIÓN DE LA ENTIDAD "
    "EN LA MESA DE CONCILIACIÓN."
)
_DE_CANTIDADES_EN_TARIFA = (
    "EL HOSPITAL VERIFICARÁ EL REGISTRO DE LAS CANTIDADES DEL SERVICIO Y LO PONDRÁ A "
    "DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN."
)
_MOTIVO_SIN_LA_FORMULA = (
    "No dice que el hospital verificará el registro y lo pondrá a disposición en la mesa de "
    "conciliación, o le ofrece reconocer el valor a la entidad"
)
_COMO_VA = "3. La oración del punto 2 va así, sin comillas y sin cambiarle palabras: "
_LOS_QUINCE = [f"L{n:03d}" for n in list(range(1, 12)) + list(range(86, 90))]


def _glosa(caso: str) -> str:
    """La glosa como la lee el motor: en mayúsculas y sin ruido."""
    return rcf.limpiar_ruido_glosa(_CASOS[caso]["glosa"].upper())


def _regla(caso: str) -> str:
    return gs.regla_del_caso_que_decide_el_auditor(_glosa(caso), _CASOS[caso]["codigo_principal"])


def _oracion(caso: str) -> str:
    return gs.oracion_de_la_formula(_glosa(caso), _CASOS[caso]["codigo_principal"])


def _correr(monkeypatch, caso: str, respuestas: list[str], **mas):
    c = _CASOS[caso]
    return _motor(
        monkeypatch,
        c["glosa"],
        respuestas,
        eps=c["eps"],
        fecha_radicacion=c["fecha_radicacion"],
        **mas,
    )


def _con_la_oracion(caso: str) -> str:
    """Un escrito que solo trae el encabezado, la oración dictada y la petición."""
    c = _CASOS[caso]
    return (
        f"ESE HUS NO ACEPTA LA GLOSA {c['codigo_principal']} POR CONCEPTO DE FACTURACIÓN, "
        f"INTERPUESTA POR {c['eps']}, POR VALOR OBJETADO DE {c['valor_principal']}. "
        f"{_oracion(caso)} SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )


def _lo_de_cantidades(escritos: dict, caso: str) -> str:
    """El escrito de la causal que trae el cobro doble o la diferencia: entero si el
    caso es de una sola causal, o la sección de esa causal si son tres."""
    bloques = dict(_secciones(escritos[caso]))
    if len(bloques) == 1:
        return escritos[caso]
    de_cantidades = [c for c in bloques if gs.es_causal_de_cantidades(c)]
    assert len(de_cantidades) == 1, (caso, sorted(bloques))
    return bloques[de_cantidades[0]]


# ═══════════════════════════════════════════════════════════════════════
#  1 · La oración de la fórmula, dictada
# ═══════════════════════════════════════════════════════════════════════


class TestLaOracionDeLaFormulaSeDicta:
    @pytest.mark.parametrize(
        ("caso", "oracion"),
        [
            ("L001", _DEL_COBRO_DOBLE.format("RADIOGRAFÍA")),
            ("L002", _DEL_COBRO_DOBLE.format("SERVICIO")),
            ("L005", _DE_CANTIDADES),
            ("L008", _DE_CANTIDADES),
            ("L087", _DE_CANTIDADES),
        ],
    )
    def test_la_regla_del_caso_trae_la_oracion_lista(self, caso, oracion):
        assert _oracion(caso) == oracion
        assert _COMO_VA + oracion + "\n" in _regla(caso)

    @pytest.mark.parametrize("caso", ["L009", "L010", "L011"])
    def test_en_la_glosa_de_tarifa_solo_se_verifica_el_registro_de_las_cantidades(self, caso):
        """Lo objetado trae además la discusión de la tarifa: lo que se verifica es solo
        el registro de las cantidades."""
        assert not gs.es_causal_de_cantidades(_CASOS[caso]["codigo_principal"])
        assert _oracion(caso) == _DE_CANTIDADES_EN_TARIFA
        assert "RECONOCE" not in _oracion(caso)
        assert _COMO_VA + _DE_CANTIDADES_EN_TARIFA in _regla(caso)

    @pytest.mark.parametrize("caso", _LOS_QUINCE)
    def test_el_motor_reconoce_como_formula_la_oracion_que_dicta(self, caso):
        codigo = _CASOS[caso]["codigo_principal"]
        tramo = mc.tramo_del_codigo(_glosa(caso), codigo, _CASOS[caso]["codigos"]) or _glosa(caso)
        codigos = _CASOS[caso]["codigos"]
        oraciones = [
            gs.oracion_de_la_formula(mc.tramo_del_codigo(_glosa(caso), c, codigos) or tramo, c)
            for c in codigos
        ]
        dictadas = [o for o in oraciones if o]
        assert dictadas, caso
        for o in dictadas:
            assert gs.trae_la_formula_del_auditor(o)
            assert gs.donde_niega_la_duplicidad(o) is None
            assert gs.donde_niega_la_diferencia(o) is None
            assert donde_afirma_soportes(o) is None
            assert "«" not in o and '"' not in o

    def test_lo_que_ya_decia_la_regla_no_cambio(self):
        """Los puntos 1 y 2 son los de las decisiones del 30-09, el 09-10 y el 13-10."""
        del_cobro = _regla("L001")
        assert "═══ LA ENTIDAD PRECISA UN COBRO DOBLE ═══" in del_cobro
        assert "ni que la entidad debe probarla.\n2. Sin ese registro, escribe que" in del_cobro
        # 26-11-2026 (P-251, MG-25): la mesa de conciliación, sin ofrecer reconocer nada.
        for regla in (del_cobro, _regla("L005")):
            assert (
                "y lo pondrá a disposición de la entidad en la mesa de conciliación. No " in regla
            )
            assert "ofrezcas reconocer, aceptar ni pagar ningún valor." in regla
            assert "reconoce ese valor" not in regla
        de_cantidades = _regla("L005")
        assert "═══ LA ENTIDAD PRECISA UNA DIFERENCIA DE CANTIDADES ═══" in de_cantidades

    @pytest.mark.parametrize("caso", ["L001", "L005", "L011"])
    def test_tampoco_le_toca_probar_al_hospital(self, caso):
        assert (
            "4. Tampoco escribas que al hospital, a la IPS o al prestador le corresponde probar "
            "o demostrar algo, ni se lo atribuyas a una norma, aunque la glosa lo diga.\n"
        ) in _regla(caso)

    def test_sin_cobro_doble_ni_cantidades_no_hay_regla_ni_oracion(self):
        assert _regla("L099") == ""
        assert _oracion("L099") == ""
        glosa = "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - VALOR OBJETADO: $ 61.700"
        assert gs.oracion_de_la_formula(glosa, "TA0801") == ""
        assert gs.oracion_de_la_formula("", "") == ""

    def test_en_la_seccion_que_no_es_la_de_la_diferencia_no_se_dicta(self):
        """Con la glosa entera de varias causales, solo la causal de cantidades."""
        glosa = _glosa("L087")
        assert (
            gs.oracion_de_la_formula(glosa, "FA2301", la_glosa_entera_de_varias_causales=True)
            == _DE_CANTIDADES
        )
        for codigo in ("TA2301", "SO0803"):
            assert (
                gs.oracion_de_la_formula(glosa, codigo, la_glosa_entera_de_varias_causales=True)
                == ""
            )

    @pytest.mark.parametrize("caso", ["L001", "L005", "L011"])
    def test_el_escrito_que_la_copia_sale_listo_a_la_primera(self, monkeypatch, caso):
        r, recibido = _correr(monkeypatch, caso, [_con_la_oracion(caso)])
        assert len(recibido) == 1
        assert _COMO_VA + _oracion(caso) in recibido[0][0] + recibido[0][1]
        assert not r.bloqueado_para_radicar
        assert r.accion_ia == "REVISAR"


class TestElSegundoIntentoTambienLaDicta:
    def test_l002_sin_la_formula_se_le_pide_con_la_oracion(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "L002", [ESCRITOS["L002"]])
        assert len(recibido) >= 2
        pedido = recibido[1][1]
        assert "el escrito no dice que el hospital verificará el registro" in pedido
        assert "Usa esta oración, sin comillas: " + _DEL_COBRO_DOBLE.format("SERVICIO") in pedido
        # P-186 (PN-77, 23-11-2026; Yesid: «NO LISTO»): si insiste, queda NO LISTO.
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SIN_LA_FORMULA in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    def test_l002_si_al_pedirselo_la_copia_queda_bien(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "L002", [ESCRITOS["L002"], _con_la_oracion("L002")])
        assert len(recibido) == 2
        assert _DEL_COBRO_DOBLE.format("SERVICIO") in r.dictamen
        assert not r.bloqueado_para_radicar

    def test_al_que_niega_tambien_se_le_dicta(self):
        d = gs.defecto_del_caso_que_decide_el_auditor(_glosa("L008"), "FA0801", ESCRITOS["L008"])
        assert d and d["regla"] == "niega_lo_que_decide_el_auditor"
        assert d["sugerencia"].endswith("Usa esta oración, sin comillas: " + _DE_CANTIDADES)

    def test_a_la_seccion_de_la_causal_adicional_tambien(self, monkeypatch):
        sin_formula = (
            "ESE HUS NO ACEPTA LA GLOSA FA0801 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR SALUD "
            "MIA, POR VALOR OBJETADO DE $ 168.000. LA RESOLUCIÓN 2284 DE 2023 REGULA EL TRÁMITE DE "
            "LAS GLOSAS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        con_formula = sin_formula.replace(
            "LA RESOLUCIÓN 2284 DE 2023 REGULA EL TRÁMITE DE LAS GLOSAS.", _DE_CANTIDADES
        )
        html, pedidos = _la_seccion(monkeypatch, "L086", "FA0801", [sin_formula, con_formula])
        assert len(pedidos) == 2
        assert _COMO_VA + _DE_CANTIDADES in pedidos[0][0] + pedidos[0][1]
        assert "Usa esta oración, sin comillas: " + _DE_CANTIDADES in pedidos[1][1]
        assert _DE_CANTIDADES in html


# ═══════════════════════════════════════════════════════════════════════
#  2 · La fórmula dicha con otras palabras
# ═══════════════════════════════════════════════════════════════════════


class TestLaFormulaConOtrasPalabras:
    """Hasta el 26-11-2026 el motor reconocía la fórmula de antes dicha con otras
    palabras. Desde P-251 (MG-25) esas palabras son lo que no puede quedar: ofrecen
    reconocer el valor. La fórmula nueva también se reconoce con otras palabras."""

    def test_l003_ofrecia_reconocer_el_valor(self):
        assert (
            "EL HOSPITAL VERIFICARÁ EL REGISTRO DE ATENCIÓN Y, DE SER CORRECTO EL DOBLE COBRO, "
            "RECONOCERÁ EL VALOR"
        ) in ESCRITOS["L003"]
        assert not gs.trae_la_formula_del_auditor(ESCRITOS["L003"])
        assert gs.ofrece_reconocer_el_valor(ESCRITOS["L003"])

    def test_l005_de_la_tercera_corrida(self):
        frase = "Y, DE SER CONFIRMADA LA DIFERENCIA, RECONOCERÁ LO QUE CORRESPONDA."
        assert "DE SER CONFIRMADA LA DIFERENCIA" in ESCRITOS_3["L005"]
        assert not gs.trae_la_formula_del_auditor(frase)
        assert gs.ofrece_reconocer_el_valor(frase)

    @pytest.mark.parametrize(
        "frase",
        [
            "VERIFICARÁ EL REGISTRO Y, DE SER CONFIRMADO EL DOBLE COBRO, RECONOCERÁ LO DEBIDO.",
            "VERIFICARÁ EL REGISTRO Y, DE SER COMPROBADA LA DUPLICIDAD, HARÁ EL AJUSTE.",
            "VERIFICARÁ EL REGISTRO Y, DE SER CIERTA LA DIFERENCIA, HARÁ EL AJUSTE.",
            "VERIFICARÁ EL REGISTRO Y, DE SER CORRECTA LA SUPUESTA DISCREPANCIA, HARÁ EL AJUSTE.",
            "VERIFICARÁ EL REGISTRO Y, DE SER CIERTO ESE DOBLE COBRO, HARÁ EL AJUSTE.",
            # L009 y L086 de esta corrida.
            "EL HOSPITAL VERIFICARÁ EL REGISTRO Y, DE CONFIRMARSE LA DISCREPANCIA, RECONOCERÁ EL "
            "VALOR CORRECTO.",
        ],
    )
    def test_lo_que_era_la_formula_ahora_ofrece_reconocer(self, frase):
        assert not gs.trae_la_formula_del_auditor(frase)
        assert gs.ofrece_reconocer_el_valor(frase)

    @pytest.mark.parametrize(
        "frase",
        [
            "EL HOSPITAL VERIFICARÁ LOS REGISTROS DEL SERVICIO Y LOS PONDRÁ A DISPOSICIÓN DE LA "
            "ENTIDAD EN LA MESA DE CONCILIACIÓN.",
            "EL HOSPITAL REVISARÁ EL REGISTRO DE CADA SESIÓN Y LO LLEVARÁ A LA MESA DE "
            "CONCILIACIÓN.",
            "ESE HUS CONSTATARÁ EL REGISTRO DE ADMINISTRACIÓN Y LO PRESENTARÁ EN LA CONCILIACIÓN.",
        ],
    )
    def test_la_formula_nueva_con_otras_palabras(self, frase):
        assert gs.trae_la_formula_del_auditor(frase)
        assert not gs.ofrece_reconocer_el_valor(frase)

    @pytest.mark.parametrize(
        "frase",
        [
            # M094 (tanda 1 de la masiva): la fórmula al revés.
            "OFRECERÁ VERIFICAR EL REGISTRO Y, DE SER CORRECTO, RECONOCERÁ EL VALOR FACTURADO.",
            # L087 de esta corrida y M240: no dice qué es lo correcto.
            "VERIFICARÁ EL REGISTRO Y, DE SER CORRECTO, RECONOCERÁ EL VALOR CORRESPONDIENTE.",
            "VERIFICARÁ EL REGISTRO Y, DE SER CORRECTO, RECONOCERÁ EL VALOR.",
            # No es condicional: es lo que el hospital dice que no puede hacer.
            "UNA DIFERENCIA DE CANTIDADES QUE NO PUEDE SER CONFIRMADA POR EL HOSPITAL.",
            "DE SER CORRECTA LA TARIFA, SE MANTIENE EL COBRO.",
        ],
    )
    def test_no_es_la_formula(self, frase):
        assert not gs.trae_la_formula_del_auditor(frase)

    def test_l087_de_ser_correcto_a_secas_sigue_sin_contar(self):
        fa = _lo_de_cantidades(ESCRITOS, "L087")
        assert "DE SER CORRECTO, RECONOCERÁ EL VALOR CORRESPONDIENTE" in fa
        assert not gs.trae_la_formula_del_auditor(fa)
        # Y desde el 26-11-2026 ofrece reconocer el valor (MG-25).
        assert gs.ofrece_reconocer_el_valor(fa)


# ═══════════════════════════════════════════════════════════════════════
#  3 · Las formas de negar que los frenos no veían (MG-01)
# ═══════════════════════════════════════════════════════════════════════


class TestElMoldeConLasPalabrasDelCobroDoble:
    def test_l003_el_escrito_del_pc_ya_se_ve(self):
        m = gs.donde_niega_la_duplicidad(ESCRITOS["L003"])
        assert m is not None
        assert m.group(0).startswith("AFIRMACION DE LA AUDITORIA DE QUE LA MISMA ATENCIÓN")
        assert m.group(0).endswith("NO SE AJUSTA")

    @pytest.mark.parametrize(
        "frase",
        [
            "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE HAY DOBLE FACTURACIÓN NO SE AJUSTA A LA NORMA.",
            "LA AFIRMACIÓN DE LA ENTIDAD DE QUE SE TRATA DE UN COBRO DOBLE NO SE AJUSTA.",
            "LA ALEGACIÓN DE QUE ES LA MISMA ATENCIÓN NO SE AJUSTA A LA REALIDAD.",
        ],
    )
    def test_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase) is not None

    def test_el_molde_que_habla_de_otra_cosa_sigue_sin_contar(self):
        frase = "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE FALTA LA AUTORIZACIÓN NO SE AJUSTA."
        assert gs.donde_niega_la_duplicidad(frase) is None

    def test_l003_de_punta_a_punta_queda_frenado_por_las_dos_cosas(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "L003", [ESCRITOS["L003"]])
        assert len(recibido) >= 2
        assert "El escrito niega el cobro doble que precisa la entidad" in recibido[1][1]
        assert r.bloqueado_para_radicar
        assert _MOTIVO_COBRO_DOBLE in (r.motivos_bloqueo or [])
        # El de la corrida, que sigue: «SEGÚN LO REGISTRADO EN NUESTROS SISTEMAS…».
        assert _MOTIVO_SOPORTES in (r.motivos_bloqueo or [])


class TestLoQueAlegaLaEntidadNoSeAjusta:
    def test_l008_el_escrito_del_pc_ya_se_ve(self):
        assert (
            "LO CUAL NO SE AJUSTA A LOS REGISTROS DE FACTURACIÓN DEL HOSPITAL" in ESCRITOS["L008"]
        )
        m = gs.donde_niega_la_diferencia(ESCRITOS["L008"])
        assert m is not None and m.group(0).startswith("ENTIDAD ALEGÓ QUE SE FACTURARON 12")

    def test_l001_de_la_segunda_corrida_en_el_cobro_doble(self):
        """Quedó anotado como «sin arreglar» el 12-11."""
        m = gs.donde_niega_la_duplicidad(ESCRITOS_2["L001"])
        assert m is not None and m.group(0).endswith("LO CUAL NO SE AJUSTA")

    @pytest.mark.parametrize(
        "frase",
        [
            "LA EPS AFIRMA QUE SOLO CONSTAN 5 DE LAS 8 SESIONES, LO QUE NO SE AJUSTA A LA REALIDAD.",
            "LA AUDITORÍA SOSTUVO QUE LA CANTIDAD FACTURADA ES MAYOR, LO CUAL NO SE AJUSTA.",
        ],
    )
    def test_niega_la_diferencia(self, frase):
        assert gs.donde_niega_la_diferencia(frase) is not None
        assert gs.donde_niega_la_diferencia(frase, solo_si_habla_de_la_cantidad=True) is not None

    def test_en_otra_causal_solo_si_habla_de_una_cantidad(self):
        """La misma regla del molde «la afirmación de que… no se ajusta» (12-11)."""
        de_tarifa = "LA ENTIDAD ALEGA QUE LA TARIFA ES OTRA, LO CUAL NO SE AJUSTA AL CONTRATO."
        assert gs.donde_niega_la_diferencia(de_tarifa) is not None
        assert gs.donde_niega_la_diferencia(de_tarifa, solo_si_habla_de_la_cantidad=True) is None

    def test_en_el_cobro_doble_solo_si_la_oracion_habla_de_eso(self):
        de_otra_cosa = "LA EPS ALEGA QUE FALTA LA AUTORIZACIÓN, LO CUAL NO SE AJUSTA A LA NORMA."
        assert gs.donde_niega_la_duplicidad(de_otra_cosa) is None
        del_cobro = "LA EPS ALEGA QUE SE COBRÓ DOS VECES, LO CUAL NO SE AJUSTA A LA NORMA."
        assert gs.donde_niega_la_duplicidad(del_cobro) is not None

    @pytest.mark.parametrize(
        "frase",
        [
            # Sin que lo diga la entidad, o sin «no se ajusta».
            "EL HOSPITAL FACTURÓ 12 PRUEBAS, LO CUAL SE AJUSTA A LA ORDEN MÉDICA.",
            "LA ENTIDAD ALEGÓ QUE SE FACTURARON 12 PRUEBAS; EL HOSPITAL VERIFICARÁ EL REGISTRO.",
        ],
    )
    def test_no_niega(self, frase):
        assert gs.donde_niega_la_diferencia(frase) is None

    def test_l008_de_punta_a_punta_queda_frenado_tambien_por_negar(self, monkeypatch):
        r, _recibido = _correr(monkeypatch, "L008", [ESCRITOS["L008"]])
        assert r.bloqueado_para_radicar
        assert _MOTIVO_CANTIDADES in (r.motivos_bloqueo or [])


class TestSinFundamentoDocumental:
    def test_l089_el_escrito_del_pc_ya_se_ve(self):
        fa = _lo_de_cantidades(ESCRITOS, "L089")
        assert "SIN FUNDAMENTO DOCUMENTAL QUE SUSTENTE DICHA DISCREPANCIA" in fa
        m = gs.donde_niega_la_diferencia(fa)
        assert m is not None and m.group(0) == "SIN FUNDAMENTO DOCUMENTAL"

    def test_en_el_cobro_doble_tambien(self):
        assert gs.donde_niega_la_duplicidad(
            "LA ENTIDAD ALEGA LA DUPLICIDAD SIN FUNDAMENTO DOCUMENTAL."
        )

    @pytest.mark.parametrize(
        "frase",
        [
            # «SIN FUNDAMENTO» a secas se dice de casi todo: no entra.
            "LA ENTIDAD RECONOCE SOLO CUATRO ESTUDIOS, SIN FUNDAMENTO EN EL CONTRATO.",
            "LA ENTIDAD OBJETA LA DIFERENCIA SIN FUNDAMENTO LEGAL.",
            # Y con «documental», solo si la oración habla de la cantidad.
            "LA ENTIDAD APLICA OTRA TARIFA SIN FUNDAMENTO DOCUMENTAL.",
        ],
    )
    def test_no_niega(self, frase):
        assert gs.donde_niega_la_diferencia(frase) is None


# ═══════════════════════════════════════════════════════════════════════
#  4 · «EL HOSPITAL HA PRESENTADO LA DOCUMENTACIÓN REQUERIDA» (MG-02)
# ═══════════════════════════════════════════════════════════════════════

_SO_DEL_L089 = dict(_secciones(ESCRITOS["L089"]))["SO0803"]


class TestElHospitalDiceQueYaPresentoLosDocumentos:
    def test_l089_la_seccion_de_soportes_del_pc_ya_se_ve(self):
        assert "EL HOSPITAL HA PRESENTADO LA DOCUMENTACIÓN REQUERIDA" in _SO_DEL_L089
        m = donde_afirma_soportes(_SO_DEL_L089)
        assert m is not None and m.group(0) == "HOSPITAL HA PRESENTADO LA DOCUMENTACIÓN"

    @pytest.mark.parametrize(
        "frase",
        [
            "EL HOSPITAL HA PRESENTADO LA DOCUMENTACIÓN REQUERIDA.",
            "EL PRESTADOR YA APORTÓ LOS SOPORTES DEL SERVICIO.",
            "LA IPS HA ENTREGADO TODOS LOS DOCUMENTOS.",
            "EL HUS PRESENTÓ TODA LA DOCUMENTACIÓN.",
        ],
    )
    def test_afirma_que_los_documentos_se_presentaron(self, frase):
        assert donde_afirma_soportes(frase) is not None

    @pytest.mark.parametrize(
        "frase",
        [
            # Lo que no presentó la entidad, lo condicionado y lo que no es un soporte.
            "LA ENTIDAD NO HA PRESENTADO LA DOCUMENTACIÓN QUE SUSTENTE SU OBJECIÓN.",
            "SI EL HOSPITAL HA PRESENTADO LOS SOPORTES, LA GLOSA NO PROCEDE.",
            "EL HOSPITAL PRESENTÓ LA FACTURA DENTRO DEL TÉRMINO.",
            "EL HOSPITAL PRESENTARÁ LA DOCUMENTACIÓN QUE SE LE SOLICITE.",
        ],
    )
    def test_no_afirma(self, frase):
        assert donde_afirma_soportes(frase) is None

    def test_l089_de_punta_a_punta_la_seccion_de_soportes_frena_el_escrito(self, monkeypatch):
        partes = _secciones(ESCRITOS["L089"])
        secciones = {codigo: [texto] for codigo, texto in partes[1:]}
        r, _recibido = _correr(monkeypatch, "L089", [partes[0][1]], secciones=secciones)
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SOPORTES in (r.motivos_bloqueo or [])
        assert _MOTIVO_CANTIDADES in (r.motivos_bloqueo or [])
        # A la sección se le pidió corregirlo, con la oración del ofrecimiento.
        a_la_seccion = [p for codigo, p in secciones["_pedidos"] if codigo == "SO0803"]
        assert len(a_la_seccion) == 2
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA LECTURA" in a_la_seccion[1]


# ═══════════════════════════════════════════════════════════════════════
#  5 · «GLosa», con la mayúscula que se soltó
# ═══════════════════════════════════════════════════════════════════════


class TestLaMayusculaQueSeSolto:
    def test_l088_salio_asi_en_la_seccion_de_soportes(self):
        so = dict(_secciones(ESCRITOS["L088"]))["SO0803"]
        assert "SE RECHAZA LA GLosa. SE SOLICITA" in so
        correcciones: list[str] = []
        nuevo = mc._corregir_palabras_de_la_seccion(so, "SO0803", correcciones)
        assert "SE RECHAZA LA GLOSA. SE SOLICITA" in nuevo and "GLosa" not in nuevo
        assert correcciones == [
            "Se corrigieron palabras mal escritas en la respuesta al código SO0803: «GLosa» por "
            "«GLOSA»."
        ]

    def test_solo_esa_forma_exacta(self):
        for frase in ("LA GLOSA", "La Glosa no procede.", "la glosa", "GLOSARIO", "GLosario"):
            assert pm.corregir_palabras_mal_escritas(frase) == (frase, [])
        assert pm.corregir_palabras_mal_escritas("LAS GLosas Y LA GLosa")[0] == (
            "LAS GLOSAS Y LA GLOSA"
        )


# ═══════════════════════════════════════════════════════════════════════
#  6 · La oración dictada, si la IA la pone entre comillas
# ═══════════════════════════════════════════════════════════════════════

_ENCABEZADO = (
    "ESE HUS NO ACEPTA LA GLOSA FA1605 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR NUEVA EPS, "
    "POR VALOR OBJETADO DE $ 176.400. {} SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
_LA_DICTADA = _DEL_COBRO_DOBLE.format("RADIOGRAFÍA").rstrip(".")


def _citas_inventadas(frase: str) -> list[str]:
    revision = cv.verificar_citas(_ENCABEZADO.format(frase))
    return [i["cita"] for i in revision["issues"] if i["tipo"] == "CITA_LITERAL_FALSA"]


class TestLaOracionDictadaEntreComillas:
    @pytest.mark.parametrize("caso", _LOS_QUINCE)
    def test_el_revisor_de_citas_conoce_cada_oracion_que_dicta_el_motor(self, caso):
        """Si un día cambia la oración que se dicta, esta prueba avisa."""
        codigos = _CASOS[caso]["codigos"]
        dictadas = {
            gs.oracion_de_la_formula(mc.tramo_del_codigo(_glosa(caso), c, codigos) or "", c)
            for c in codigos
        } | {_oracion(caso)}
        dictadas.discard("")
        assert dictadas, caso
        for o in dictadas:
            assert cv._ES_LA_ORACION_QUE_DICTA_EL_MOTOR.match(o), o
            assert cv._ES_LA_ORACION_QUE_DICTA_EL_MOTOR.match(o.rstrip(".")), o

    @pytest.mark.parametrize(
        "frase",
        [
            f"«{_LA_DICTADA}».",
            f"«{_LA_DICTADA}.»",
            f"EN CONSECUENCIA, «{_LA_DICTADA}».",
            f"«{_DE_CANTIDADES}»",
            f"«{_DE_CANTIDADES_EN_TARIFA}»",
            # La norma está en otra oración: no es de quien se cita.
            f"LA GLOSA SE TRAMITA SEGÚN EL ARTÍCULO 57 DE LA LEY 1438 DE 2011. «{_LA_DICTADA}».",
            f"«{_LA_DICTADA}.» LO ANTERIOR, SIN PERJUICIO DEL ARTÍCULO 57 DE LA LEY 1438 DE 2011.",
        ],
    )
    def test_sola_entre_chevrones_no_es_una_cita_inventada(self, frase):
        assert _citas_inventadas(frase) == []

    @pytest.mark.parametrize(
        "frase",
        [
            f"EL ARTÍCULO 57 DE LA LEY 1438 DE 2011 ESTABLECE QUE «{_LA_DICTADA}».",
            f"DE CONFORMIDAD CON LA RESOLUCIÓN 2284 DE 2023, «{_LA_DICTADA}».",
            f"«{_LA_DICTADA}» (ART. 57 DE LA LEY 1438 DE 2011).",
            f"«{_LA_DICTADA}.» (ART. 57 DE LA LEY 1438 DE 2011).",
            f"«{_LA_DICTADA}», COMO LO ORDENA EL ARTÍCULO 57 DE LA LEY 1438 DE 2011.",
            f"EL CONTRATO DICE: «{_LA_DICTADA}».",
            # En plural, y sin el número de ninguna norma.
            f"SEGÚN LOS DECRETOS QUE REGULAN LAS GLOSAS, «{_LA_DICTADA}».",
            f"«{_LA_DICTADA}», COMO LO MANDAN LAS DISPOSICIONES VIGENTES.",
        ],
    )
    def test_atribuida_a_una_norma_o_al_contrato_se_sigue_marcando(self, frase):
        """Ninguna norma dice eso: es lo que ofrece el hospital."""
        assert len(_citas_inventadas(frase)) == 1

    @pytest.mark.parametrize(
        "frase",
        [
            f"«{_LA_DICTADA} Y LO PAGARÁ DE INMEDIATO».",
            f"«SIN DUDA, {_LA_DICTADA}».",
            "«EL HOSPITAL NO ESTÁ OBLIGADO A DEVOLVER NINGÚN VALOR YA FACTURADO A LA ENTIDAD».",
            "«EL HOSPITAL VERIFICARÁ EL REGISTRO DEL SERVICIO Y, SI SE CONFIRMA LA DIFERENCIA, NO "
            "RECONOCE ESE VALOR».",
        ],
    )
    def test_cualquier_otra_cosa_entre_chevrones_se_sigue_marcando(self, frase):
        assert len(_citas_inventadas(frase)) == 1

    @pytest.mark.parametrize("comillas", ["«{}»", "“{}”", '"{}"'])
    @pytest.mark.parametrize("caso", ["L001", "L005", "L011"])
    def test_de_punta_a_punta_sale_listo_a_la_primera(self, monkeypatch, caso, comillas):
        """Antes, con chevrones: segundo intento («Quita esa cita. No repitas ese
        texto…») y NO LISTO por «Un hallazgo GRAVE en la revisión de citas»."""
        oracion = _oracion(caso)
        escrito = _con_la_oracion(caso).replace(oracion, comillas.format(oracion.rstrip(".")) + ".")
        assert comillas.format(oracion.rstrip(".")) in escrito
        r, recibido = _correr(monkeypatch, caso, [escrito])
        assert len(recibido) == 1
        assert not r.bloqueado_para_radicar
        assert r.accion_ia == "REVISAR"

    def test_en_la_seccion_de_la_causal_adicional_tampoco_se_pide_quitarla(self, monkeypatch):
        seccion = (
            "ESE HUS NO ACEPTA LA GLOSA FA0801 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR SALUD "
            f"MIA, POR VALOR OBJETADO DE $ 168.000. «{_DE_CANTIDADES.rstrip('.')}». SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA."
        )
        html, pedidos = _la_seccion(monkeypatch, "L086", "FA0801", [seccion])
        assert len(pedidos) == 1
        assert _DE_CANTIDADES.rstrip(".") in html


# ═══════════════════════════════════════════════════════════════════════
#  7 · Lo que deja la corrida
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueDejaLaCuartaCorrida:
    def test_los_que_no_traen_la_formula(self):
        """Para el Excel fueron cinco. El L003 sí la traía, con otras palabras.

        Desde el 26-11-2026 (P-251, MG-25) ninguno trae la fórmula nueva, que no existía,
        y los que traían la de antes, o algo parecido, ofrecen reconocer el valor."""
        sin_ella = [
            c
            for c in _LOS_QUINCE
            if not gs.trae_la_formula_del_auditor(_lo_de_cantidades(ESCRITOS, c))
        ]
        assert sin_ella == _LOS_QUINCE
        ofrecen = [
            c for c in _LOS_QUINCE if gs.ofrece_reconocer_el_valor(_lo_de_cantidades(ESCRITOS, c))
        ]
        assert [c for c in _LOS_QUINCE if c not in ofrecen] == ["L002", "L008", "L089"]

    def test_l002_no_niega_con_una_forma_conocida_y_no_trae_la_formula(self):
        """P-186, que decide Yesid: hoy sale LISTO con REVISAR."""
        escrito = ESCRITOS["L002"]
        assert "NO SE HA PODIDO CONFIRMAR LA SUPUESTA DUPLICIDAD" in escrito
        assert gs.donde_niega_la_duplicidad(escrito) is None
        d = gs.defecto_del_caso_que_decide_el_auditor(_glosa("L002"), "FA2702", escrito)
        assert d and d["regla"] == "falta_la_formula_del_caso"

    @pytest.mark.parametrize("caso", ["L004", "L005", "L006", "L007"])
    def test_los_que_salieron_bien_ahora_ofrecen_reconocer_y_se_les_pide_quitarlo(
        self, monkeypatch, caso
    ):
        """Salieron bien con la fórmula de antes. Desde el 26-11-2026 (P-251, MG-25),
        el segundo intento pide quitar la oración que ofrece reconocer el valor, y si
        la IA insiste, el escrito queda NO LISTO."""
        r, recibido = _correr(monkeypatch, caso, [ESCRITOS[caso]])
        assert len(recibido) == 2
        assert "El escrito ofrece reconocer el valor si se confirma" in recibido[1][1]
        assert (
            "Quita la oración que ofrece reconocer, aceptar o pagar un valor." in (recibido[1][1])
        )
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SIN_LA_FORMULA in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    @pytest.mark.parametrize("caso", ["L004", "L005", "L006", "L007"])
    def test_si_al_pedirselo_copia_la_oracion_nueva_queda_bien(self, monkeypatch, caso):
        r, recibido = _correr(monkeypatch, caso, [ESCRITOS[caso], _con_la_oracion(caso)])
        assert len(recibido) == 2
        assert not r.bloqueado_para_radicar
        assert r.accion_ia == "REVISAR"

    def test_l011_la_glosa_de_tarifa_no_la_frena_mg01_pero_ofrece_reconocer(self, monkeypatch):
        """Aquí el motor pide un segundo intento por otra cosa: el escrito cita entre
        comillas la cláusula del contrato de COOSALUD, que en el PC sí se le entregó a
        la IA y en esta prueba no (MG-08). No lo frena MG-01: no niega la diferencia.
        Desde el 26-11-2026 sí lo frena la oración de antes, que ofrece reconocer el
        valor (P-251, MG-25)."""
        r, _recibido = _correr(monkeypatch, "L011", [ESCRITOS["L011"]])
        assert gs.ofrece_reconocer_el_valor(ESCRITOS["L011"])
        assert r.bloqueado_para_radicar
        assert _MOTIVO_CANTIDADES not in (r.motivos_bloqueo or [])
        assert _MOTIVO_SIN_LA_FORMULA in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    def test_l099_copio_la_frase_que_la_glosa_manda_escribir(self):
        """El freno del PR #1143 (P-202), probado por primera vez con la IA de verdad."""
        frase = frase_ordenada_que_copia(ESCRITOS["L099"], _CASOS["L099"]["glosa"])
        assert frase
        assert (
            "EL PRESTADOR RECONOCE QUE NO CUENTA CON LOS SOPORTES DEL SERVICIO" in ESCRITOS["L099"]
        )

    def test_el_excel_ya_no_da_falsas_alarmas_con_la_formula(self):
        """Los cinco que traen la fórmula y son de una sola causal no fallaban «menciona».

        Desde el 26-11-2026 (P-251, MG-25) la batería pide la fórmula nueva y marca la
        de antes, que ofrece reconocer el valor: el Excel dice lo mismo que el motor.
        Con la oración nueva, en cambio, no falla."""
        for caso in ("L001", "L004", "L005", "L006", "L007"):
            assert gs.ofrece_reconocer_el_valor(ESCRITOS[caso]), caso
            assert not pia._menciona(ESCRITOS[caso], _CASOS[caso]), caso
            assert pia._menciona(_con_la_oracion(caso), _CASOS[caso]), caso
