"""Lo que mostró la quinta corrida de la batería «al límite» (13-11-2026, 09:55).

Yesid corrió en el PC los mismos 16 casos, ya con el PR #1151 (código 367919ab,
`BATERIA_IA_limite_b5_367919ab.xlsx`): una vuelta, todo escrito por Groq, IA de pago
apagada. Fue la primera corrida con la oración de la fórmula de MG-01 dictada, y
funcionó: de los 15 casos de cobro doble y de cantidades, 13 la copiaron tal cual y 14
traen la fórmula (antes 11). Quedaron NO LISTO 5 y LISTO y mal 4: L002, L005, L006 y
L089.

Cambió la clase de defecto. Ya casi no falta la fórmula: ahora la IA la escribe y, al
lado, agrega que la entidad no probó. Y aparecieron dos fallas que eran del motor:

1. **El párrafo del motor quedó dentro de una cita** (L086). La función que lo pone
   «antes de la petición» tomó por fin de oración un punto que estaba a media cita de la
   Resolución 1995. El revisor de citas la marcó como inventada y el escrito salió NO
   LISTO. La IA la había copiado bien.
2. **El motor botó la respuesta que traía la fórmula** (L005). Pidió la fórmula, la
   segunda respuesta la trajo y no nombró la entidad: uno contra uno, empate, y se
   quedó con la primera. La entidad sin nombrar no paga sola un segundo intento
   (MG-15): tampoco puede decidir contra un defecto que sí lo paga.
3. **Formas de «la entidad no probó» que los frenos no veían** (MG-01): «NO SE PRESENTA
   DOCUMENTACIÓN QUE DEMUESTRE DICHA DIFERENCIA» (L089), «LA DIFERENCIA DE CANTIDADES NO
   HA SIDO COMPROBADA POR LA EPS» (L010), «…HECHO QUE NO HA SIDO COMPROBADO» (L009), «LA
   ALEGACIÓN DE QUE… NO CONSTITUYE PRUEBA CONCRETA» (L002) y «SE RECHAZA LA IMPUGNACIÓN
   POR FALTA DE FUNDAMENTO» (L006; «…POR INEXISTENCIA DE INCONFORMIDAD TÉCNICA», L088).
   Al medirlos contra los escritos guardados salió uno más, el M215 de la tanda 3 de la
   masiva (11-11), que había salido LISTO: «…POR INEXISTENCIA DE DOBLE FACTURACIÓN» y «NO
   HA SIDO DEMOSTRADO QUE SE HAYA COBRADO ANTERIORMENTE…».
4. **Dos formas de afirmar soportes que nadie vio** (MG-02): «SE ENTREGÓ EL INFORME»
   (L089) y «EL ESTUDIO… FUE REALIZADO Y SU INFORME PERTENECE A LA HISTORIA CLÍNICA»
   (L088).
5. **Tres erratas** a la lista fija: «DISPOSICIONA», «COMPROVAN» y «CORRESPONEN».
6. **Lo que se le pide a la IA.** El encabezado de Groq pide en todos los casos «P2
   REFUTACION… + 2-3 razones tecnicas». En un cobro doble o una diferencia de cantidades
   sin el registro, esas razones no pueden ser sino «la entidad no probó». Con la regla
   de MG-01 el encabezado pide lo que precisa la entidad y la oración dictada, sin
   razones. En los demás casos queda letra por letra como estaba.

Los casos son los de `tools/bateria_ia_casos_5.json`, inventados, sin pacientes. Los
escritos están copiados tal cual del Excel (`escritos_de_la_bateria_al_limite_5.py`).
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from app.services import citation_verifier as cv
from app.services import glosa_service as gs
from app.services import multi_codigo as mc
from app.services import palabras_mal_escritas as pm
from app.services import reglas_casos_fno as rcf
from app.services.few_shot_gold import donde_afirma_soportes
from app.services.frase_ordenada import frase_ordenada_que_copia
from tests.test_services.escritos_de_la_bateria_al_limite_5 import ESCRITOS
from tests.test_services.test_bateria_9c39ebc3_cobrodoble import _motor
from tests.test_services.test_bateria_9c39ebc3_molde import _Completions
from tests.test_services.test_la_segunda_corrida_de_la_bateria_al_limite import _secciones

RAIZ = Path(__file__).resolve().parents[2]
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
_LOS_QUINCE = [f"L{n:03d}" for n in list(range(1, 12)) + list(range(86, 90))]
# 26-11-2026 (P-251, MG-25; Yesid: «si quítelo también, no se acepta nada»). La fórmula ya
# no ofrece reconocer el valor. Los escritos de esta corrida que traían la de antes ahora
# quedan NO LISTO con este motivo, si la IA no la quita al pedírselo.
_MOTIVO_SIN_LA_FORMULA = (
    "No dice que el hospital verificará el registro y lo pondrá a disposición en la mesa de "
    "conciliación, o le ofrece reconocer el valor a la entidad"
)
# El escrito M215 de la tanda 3 de la batería masiva (11-11-2026, código b2d617ce),
# tal cual salió en `BATERIA_IA_masiva_b4_b2d617ce.xlsx`: un caso inventado, sin
# pacientes (`tools/bateria_ia_casos_4.json`).
_M215_DE_LA_TANDA_3 = (
    "ESE HUS NO ACEPTA LA GLOSA FA2702 POR CONCEPTO DE DOBLE FACTURACIÓN, DADO QUE EL SERVICIO "
    "TROPONINA T CUANTITATIVA CON CUPS 903439, FACTURADO EN LA FACTURA HUS9821501000 POR UN "
    "VALOR OBJETADO DE $ 109.100, NO HA SIDO DEMOSTRADO QUE SE HAYA COBRADO ANTERIORMENTE EN LA "
    "FACTURA HUS9748381679 DEL 01/07/2026. EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA PRESTACIÓN "
    "Y, EN CASO DE CONFIRMARSE DUPLICIDAD, RECONOCERÁ EL VALOR CORRESPONDIENTE. EN VIRTUD DE LA "
    "RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, QUE REGULA EL PROCEDIMIENTO DE GLOSAS, Y DE "
    "CONFORMIDAD CON EL DECRETO 4747/2007 Y LA LEY 1438/2011, SE RECHAZA LA IMPUGNACIÓN POR "
    "INEXISTENCIA DE DOBLE FACTURACIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
_EL_PARRAFO_DEL_MOTOR = (
    "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL SOPORTE ESPECÍFICO DE LA PRESTACIÓN."
)


def _glosa(caso: str) -> str:
    """La glosa como la lee el motor: en mayúsculas y sin ruido."""
    return rcf.limpiar_ruido_glosa(_CASOS[caso]["glosa"].upper())


def _oracion(caso: str) -> str:
    return gs.oracion_de_la_formula(_glosa(caso), _CASOS[caso]["codigo_principal"])


def _sin_el_ofrecimiento(escrito: str, oracion: str) -> str:
    """El escrito con la oración que ofrecía reconocer el valor cambiada por la que dicta
    el motor desde el 26-11-2026 (P-251, MG-25)."""
    m = gs._RE_OFRECE_RECONOCER.search(escrito)
    assert m, "el escrito no ofrecía reconocer el valor"
    ini = escrito.rfind(".", 0, m.start()) + 1
    fin = escrito.find(".", m.end())
    fin = len(escrito) if fin < 0 else fin + 1
    return escrito[:ini] + " " + oracion + escrito[fin:]


def _regla(caso: str) -> str:
    return gs.regla_del_caso_que_decide_el_auditor(_glosa(caso), _CASOS[caso]["codigo_principal"])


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


def _de_varias_causales(monkeypatch, caso: str):
    """El motor completo con el escrito del PC: el bloque principal y cada sección."""
    partes = _secciones(ESCRITOS[caso])
    secciones = {codigo: [texto] for codigo, texto in partes[1:]}
    r, _recibido = _correr(monkeypatch, caso, [partes[0][1]], secciones=secciones)
    return r, secciones


def _lo_de_cantidades(caso: str) -> tuple[str, str]:
    """(código, texto) de la causal que trae el cobro doble o la diferencia."""
    bloques = _secciones(ESCRITOS[caso])
    if len(bloques) == 1:
        return _CASOS[caso]["codigo_principal"], ESCRITOS[caso]
    de_cantidades = [(c, t) for c, t in bloques if gs.es_causal_de_cantidades(c)]
    assert len(de_cantidades) == 1, (caso, [c for c, _ in bloques])
    return de_cantidades[0]


def _niega_la_diferencia(caso: str):
    codigo, texto = _lo_de_cantidades(caso)
    return gs.donde_niega_la_diferencia(
        texto, solo_si_habla_de_la_cantidad=not gs.es_causal_de_cantidades(codigo)
    )


# ═══════════════════════════════════════════════════════════════════════
#  1 · El párrafo del motor no se mete a media cita (L086)
# ═══════════════════════════════════════════════════════════════════════


def _citas_inventadas(texto: str, caso: str = "L086") -> list[str]:
    revision = cv.verificar_citas(texto, eps=_CASOS[caso]["eps"], evidencia=_CASOS[caso]["glosa"])
    return [i["cita"] for i in revision["issues"] if i["tipo"] == "CITA_LITERAL_FALSA"]


class TestElParrafoDelMotorNoSeMeteAMediaCita:
    def _lo_de_soportes(self) -> str:
        return dict(_secciones(ESCRITOS["L086"]))["SO0803"]

    def test_l086_en_el_pc_el_parrafo_quedo_dentro_de_la_cita(self):
        del_pc = self._lo_de_soportes()
        assert (
            "RELATIVOS A LA ATENCIÓN EN SALUD. " + _EL_PARRAFO_DEL_MOTOR + " SECUENCIALIDAD:"
        ) in del_pc
        # Y por eso el revisor de citas la dio por inventada: NO LISTO.
        assert len(_citas_inventadas(del_pc)) == 1

    def test_l086_lo_que_escribio_la_ia_estaba_bien(self):
        de_la_ia = self._lo_de_soportes().replace(" " + _EL_PARRAFO_DEL_MOTOR, "")
        assert _citas_inventadas(de_la_ia) == []

    def test_l086_ahora_el_parrafo_va_antes_de_la_oracion_de_las_citas(self):
        de_la_ia = self._lo_de_soportes().replace(" " + _EL_PARRAFO_DEL_MOTOR, "")
        nuevo = gs._antes_de_la_peticion(de_la_ia, _EL_PARRAFO_DEL_MOTOR)
        assert (
            "LA LECTURA DEL ESTUDIO FIRMADA POR EL RADIOLOGO. "
            + _EL_PARRAFO_DEL_MOTOR
            + " EN VIRTUD DE LA “«LA HISTORIA CLÍNICA ES UN DOCUMENTO PRIVADO"
        ) in nuevo
        assert "RELATIVOS A LA ATENCIÓN EN SALUD. SECUENCIALIDAD:" in nuevo
        assert nuevo.rstrip().endswith("SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.")
        assert _citas_inventadas(nuevo) == []
        # No se perdió ni se repitió nada.
        assert nuevo.replace(" " + _EL_PARRAFO_DEL_MOTOR, "") == de_la_ia

    @pytest.mark.parametrize(("abre", "cierra"), [("«", "»"), ("“", "”"), ('"', '"')])
    def test_el_punto_a_media_cita_no_es_el_fin_de_la_oracion(self, abre, cierra):
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA SO0803 POR VALOR OBJETADO DE $ 270.000. EL ARTÍCULO 3 "
            f"DICE {abre}PRIMERA PARTE DE LA NORMA. SEGUNDA PARTE DE LA NORMA{cierra}, Y POR "
            "ESO SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        nuevo = gs._antes_de_la_peticion(escrito, "PÁRRAFO DEL MOTOR.")
        assert f"{abre}PRIMERA PARTE DE LA NORMA. SEGUNDA PARTE DE LA NORMA{cierra}" in nuevo
        assert "$ 270.000. PÁRRAFO DEL MOTOR. EL ARTÍCULO 3 DICE" in nuevo

    def test_el_punto_que_cierra_la_cita_sigue_como_antes(self):
        """Detrás de la comilla que cierra, no dentro."""
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA. EL ARTÍCULO 3 DICE «TEXTO COMPLETO DE LA NORMA.» SE "
            "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert gs._antes_de_la_peticion(escrito, "PÁRRAFO DEL MOTOR.") == (
            "ESE HUS NO ACEPTA LA GLOSA. EL ARTÍCULO 3 DICE «TEXTO COMPLETO DE LA NORMA.» "
            "PÁRRAFO DEL MOTOR. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )

    def test_sin_citas_el_parrafo_va_donde_iba(self):
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA TA0801. LA TARIFA ES LA PACTADA. SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA."
        )
        assert gs._antes_de_la_peticion(escrito, "PÁRRAFO DEL MOTOR.") == (
            "ESE HUS NO ACEPTA LA GLOSA TA0801. LA TARIFA ES LA PACTADA. PÁRRAFO DEL MOTOR. SE "
            "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )

    def test_si_la_cita_no_cierra_no_se_adivina(self):
        """Una comilla sin pareja no es una cita: el párrafo va como antes."""
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA. LA NORMA DICE «PRIMERA PARTE. SEGUNDA PARTE, Y SE "
            "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert "PRIMERA PARTE. PÁRRAFO DEL MOTOR. SEGUNDA PARTE" in gs._antes_de_la_peticion(
            escrito, "PÁRRAFO DEL MOTOR."
        )


# ═══════════════════════════════════════════════════════════════════════
#  2 · La respuesta que trajo la fórmula no se bota (L005)
# ═══════════════════════════════════════════════════════════════════════


def _l005_con_la_formula(mas: str = "") -> str:
    """Lo que el motor recibió en el segundo intento: la fórmula, y la entidad sin
    nombrar. El Excel no guarda la respuesta descartada; esta es una como esa."""
    return (
        "ESE HUS NO ACEPTA LA GLOSA FA0801 POR CONCEPTO DE DIFERENCIA EN CANTIDADES "
        "FACTURADAS, RESPECTO DE LA FACTURA HUS9600501000, POR VALOR OBJETADO DE $ 330.000. "
        "LA AUDITORÍA INDICA QUE SE COBRAN 6 PRUEBAS Y QUE EN EL REPORTE DEL LABORATORIO SOLO "
        f"APARECEN 3. {_oracion('L005')} {mas}SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )


class TestLaRespuestaQueTrajoLaFormulaNoSeBota:
    def test_l005_del_pc_salio_listo_y_sin_la_formula(self):
        escrito = ESCRITOS["L005"]
        assert not gs.trae_la_formula_del_auditor(escrito)
        d = gs.defecto_del_caso_que_decide_el_auditor(_glosa("L005"), "FA0801", escrito)
        assert d and d["regla"] == "falta_la_formula_del_caso"
        assert "SE RECHAZA LA OBJECIÓN POR DIFERENCIA DE CANTIDADES" in escrito

    def test_la_entidad_sin_nombrar_no_paga_sola_un_segundo_intento(self):
        """MG-15 (28-10-2026). La lista es una sola, para el pedido y para la balanza."""
        assert gs._NO_PAGAN_UN_SEGUNDO_INTENTO == ("demasiado_largo", "entidad_no_mencionada")

    def test_l005_ahora_el_motor_se_queda_con_la_que_trae_la_formula(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "L005", [ESCRITOS["L005"], _l005_con_la_formula()])
        assert len(recibido) == 2
        assert "el escrito no dice que el hospital verificará el registro" in recibido[1][1]
        assert _oracion("L005") in r.dictamen
        assert "SE RECHAZA LA OBJECIÓN POR DIFERENCIA DE CANTIDADES" not in r.dictamen
        assert not r.bloqueado_para_radicar
        assert r.accion_ia == "REVISAR"

    def test_si_la_segunda_niega_el_motor_se_queda_con_la_primera(self, monkeypatch):
        """Lo que bloquea sigue pesando primero: la fórmula no tapa una negación."""
        niega = _l005_con_la_formula("NO EXISTE DIFERENCIA ALGUNA EN LAS CANTIDADES FACTURADAS. ")
        assert gs.donde_niega_la_diferencia(niega)
        r, _recibido = _correr(monkeypatch, "L005", [ESCRITOS["L005"], niega])
        assert "NO EXISTE DIFERENCIA ALGUNA" not in r.dictamen
        assert "SE RECHAZA LA OBJECIÓN POR DIFERENCIA DE CANTIDADES" in r.dictamen
        # Sin la fórmula y sin negar: NO LISTO desde P-186 (PN-77, 23-11-2026; Yesid:
        # «NO LISTO»). Antes salía LISTO con REVISAR.
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SIN_LA_FORMULA in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"


# ═══════════════════════════════════════════════════════════════════════
#  3 · «La entidad no probó», dicho de otras formas (MG-01)
# ═══════════════════════════════════════════════════════════════════════


class TestLaEntidadNoProboDichoDeOtrasFormas:
    @pytest.mark.parametrize(
        ("caso", "frase"),
        [
            ("L089", "NO SE PRESENTA DOCUMENTACIÓN"),
            ("L010", "DIFERENCIA DE CANTIDADES NO HA SIDO COMPROBADA"),
            ("L009", "HECHO QUE NO HA SIDO COMPROBADO"),
            ("L006", "SE RECHAZA LA IMPUGNACIÓN POR FALTA DE FUNDAMENTO"),
            ("L088", "SE RECHAZA LA IMPUGNACIÓN POR INEXISTENCIA DE INCONFORMIDAD"),
        ],
    )
    def test_los_escritos_del_pc_que_niegan_la_diferencia_ya_se_ven(self, caso, frase):
        m = _niega_la_diferencia(caso)
        assert m and frase in m.group(0), (caso, m and m.group(0))

    def test_l002_la_alegacion_no_constituye_prueba(self):
        escrito = ESCRITOS["L002"]
        # Traía la fórmula de antes, que desde el 26-11-2026 ofrece reconocer (MG-25).
        assert gs.ofrece_reconocer_el_valor(escrito)
        m = gs.donde_niega_la_duplicidad(escrito)
        assert m and m.group(0).endswith("NO CONSTITUYE PRUEBA")
        d = gs.defecto_del_caso_que_decide_el_auditor(_glosa("L002"), "FA2702", escrito)
        assert d and d["regla"] == "niega_lo_que_decide_el_auditor"

    @pytest.mark.parametrize("caso", ["L004", "L007", "L008", "L011", "L086", "L087"])
    def test_los_que_no_niegan_siguen_sin_freno(self, caso):
        assert _niega_la_diferencia(caso) is None
        assert gs.donde_niega_la_duplicidad(_lo_de_cantidades(caso)[1]) is None

    @pytest.mark.parametrize(
        "frase",
        [
            "NO SE PRESENTAN PRUEBAS QUE CONFIRMEN LA DIFERENCIA DE CANTIDADES.",
            "LA EPS NO APORTA NINGÚN SOPORTE DE LA DISCREPANCIA EN LAS CANTIDADES.",
            "LA DISCREPANCIA EN LAS UNIDADES NO FUE DEMOSTRADA.",
            "LAS DIFERENCIAS DE CANTIDADES NO HAN SIDO ACREDITADAS.",
            "LA DIFERENCIA NO QUEDÓ PROBADA.",
            "LA ENTIDAD AFIRMA QUE SE COBRAN 6 PRUEBAS Y SOLO APARECEN 3, HECHO QUE NO ESTÁ "
            "DEMOSTRADO.",
            "LA ALEGACIÓN DE QUE SE FACTURAN 9 SESIONES Y SOLO HAY 4 NOTAS NO CONSTITUYE PRUEBA.",
            "SE RECHAZA LA OBJECIÓN POR CARECER DE SUSTENTO.",
            "SE RECHAZA LA GLOSA POR INSUFICIENTE MOTIVACIÓN.",
            "SE RECHAZA LA IMPUGNACIÓN DE LA ENTIDAD POR AUSENCIA DE PRUEBA.",
        ],
    )
    def test_niega_la_diferencia(self, frase):
        assert gs.donde_niega_la_diferencia(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            # Solo nombran lo que objeta la entidad: así cierra la IA muchos escritos.
            "SE RECHAZA LA OBJECIÓN POR DIFERENCIA DE CANTIDADES.",
            "SE RECHAZA LA IMPUGNACIÓN POR AUSENCIA DE EPICRISIS.",
            "SE RECHAZA LA IMPUGNACIÓN POR AUSENCIA DE ORDEN MÉDICA.",
            "SE RECHAZA LA OBJECIÓN POR FALTA DE DOCUMENTO.",
            "SE RECHAZA LA IMPUGNACIÓN POR MOTIVO DE AUTORIZACIÓN.",
            "SE RECHAZA LA IMPUGNACIÓN PRESENTADA POR SURA.",
            "SE RECHAZA LA IMPUGNACIÓN.",
            # Lo condicionado es la otra mitad de la fórmula.
            "SI NO SE PRESENTA DOCUMENTACIÓN QUE CONFIRME LA DIFERENCIA, APORTARÁ EL REGISTRO.",
            "SI LA DIFERENCIA NO HA SIDO COMPROBADA, EL HOSPITAL APORTARÁ EL REGISTRO.",
            # Decir que falta verificar no es decir que la entidad no probó.
            "LA DIFERENCIA NO HA SIDO VERIFICADA TODAVÍA POR EL HOSPITAL.",
            # Lo que no habla de la cantidad.
            "NO SE PRESENTA DOCUMENTACIÓN QUE ACREDITE LA TARIFA PACTADA.",
        ],
    )
    def test_no_niega_la_diferencia(self, frase):
        tramo = "EL HOSPITAL VERIFICARÁ EL REGISTRO DEL SERVICIO. " + frase
        assert gs.donde_niega_la_diferencia(tramo) is None, frase

    def test_la_oracion_dictada_no_es_negar(self):
        for caso in _LOS_QUINCE:
            assert gs.donde_niega_la_diferencia(_oracion(caso)) is None
            assert gs.donde_niega_la_duplicidad(_oracion(caso)) is None

    def test_en_una_causal_de_tarifa_solo_si_habla_de_una_cantidad(self):
        """Ahí «por falta de fundamento» puede ser de la tarifa."""
        a_secas = "SE RECHAZA LA IMPUGNACIÓN POR FALTA DE FUNDAMENTO."
        con_la_cantidad = (
            "SE RECHAZA LA OBJECIÓN DE LAS 5 UNIDADES SIN REGISTRO POR FALTA DE FUNDAMENTO."
        )
        assert gs.donde_niega_la_diferencia(a_secas, solo_si_habla_de_la_cantidad=True) is None
        assert gs.donde_niega_la_diferencia(con_la_cantidad, solo_si_habla_de_la_cantidad=True)
        assert gs.donde_niega_la_diferencia(a_secas)
        # Y «hecho que no ha sido comprobado», igual que el molde «no se ajusta».
        de_la_tarifa = "LA ENTIDAD SOSTIENE QUE LA TARIFA ES OTRA, HECHO QUE NO HA SIDO COMPROBADO."
        assert gs.donde_niega_la_diferencia(de_la_tarifa, solo_si_habla_de_la_cantidad=True) is None

    @pytest.mark.parametrize(
        "frase",
        [
            "LA ALEGACIÓN DE QUE EL SERVICIO YA FUE COBRADO EN LA FACTURA HUS97 NO CONSTITUYE "
            "PRUEBA.",
            "LA ENTIDAD AFIRMA QUE EL SERVICIO YA FUE PAGADO EN OTRA CUENTA, HECHO QUE NO HA SIDO "
            "DEMOSTRADO, PUES NO HAY DOBLE COBRO A LA VISTA.",
            "NO SE PRESENTAN SOPORTES DEL SUPUESTO COBRO DOBLE.",
        ],
    )
    def test_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "LA ALEGACIÓN DE QUE LA TARIFA ES OTRA NO CONSTITUYE PRUEBA.",
            "NO SE PRESENTA DOCUMENTACIÓN DE LA AUTORIZACIÓN.",
            "LA ENTIDAD SOSTIENE QUE FALTA LA EPICRISIS, HECHO QUE NO HA SIDO COMPROBADO.",
        ],
    )
    def test_no_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase) is None, frase

    def test_m215_de_la_tanda_3_salio_listo_y_ya_se_ve(self):
        """Batería masiva, tanda 3 (11-11-2026, código b2d617ce): traía la fórmula y, al
        lado, las dos formas. Salió LISTO; se vio al medir estos frenos contra los
        escritos guardados."""
        # La fórmula de antes, que desde el 26-11-2026 ofrece reconocer (MG-25).
        assert gs.ofrece_reconocer_el_valor(_M215_DE_LA_TANDA_3)
        m = gs.donde_niega_la_duplicidad(_M215_DE_LA_TANDA_3)
        assert m and m.group(0) == "NO HA SIDO DEMOSTRADO QUE SE HAYA COBRADO"
        resto = _M215_DE_LA_TANDA_3[m.end() :]
        m2 = gs.donde_niega_la_duplicidad(resto)
        assert m2 and m2.group(0) == "INEXISTENCIA DE DOBLE FACTURACIÓN"

    @pytest.mark.parametrize(
        "frase",
        [
            "SE RECHAZA LA IMPUGNACIÓN POR INEXISTENCIA DE DOBLE FACTURACIÓN.",
            "POR INEXISTENCIA DE LA SUPUESTA DOBLE FACTURACIÓN.",
            "INEXISTENCIA DE COBRO DOBLE.",
            "NO SE HA DEMOSTRADO QUE HAYA SIDO PAGADO EN OTRA CUENTA.",
            "NO HA SIDO PROBADO QUE SE HAYA FACTURADO PREVIAMENTE EN LA FACTURA HUS97.",
        ],
    )
    def test_las_formas_del_m215(self, frase):
        assert gs.donde_niega_la_duplicidad(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "SI NO HA SIDO DEMOSTRADO QUE SE HAYA COBRADO ANTES, EL HOSPITAL APORTARÁ EL REGISTRO.",
            "NO HA SIDO DEMOSTRADO QUE EL PACIENTE ESTUVIERA AFILIADO.",
            "SE RECHAZA LA IMPUGNACIÓN POR INEXISTENCIA DE AUTORIZACIÓN REQUERIDA.",
        ],
    )
    def test_lo_que_se_parece_y_no_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase) is None, frase

    def test_l002_de_punta_a_punta_queda_no_listo(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "L002", [ESCRITOS["L002"]])
        assert len(recibido) >= 2
        assert "El escrito niega el cobro doble que precisa la entidad" in recibido[1][1]
        assert "Usa esta oración, sin comillas: " + _oracion("L002") in recibido[1][1]
        assert r.bloqueado_para_radicar
        assert _MOTIVO_COBRO_DOBLE in (r.motivos_bloqueo or [])

    def test_l006_de_punta_a_punta_queda_no_listo(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "L006", [ESCRITOS["L006"]])
        assert len(recibido) >= 2
        assert r.bloqueado_para_radicar
        assert _MOTIVO_CANTIDADES in (r.motivos_bloqueo or [])

    def test_l006_si_al_pedirselo_lo_quita_queda_listo(self, monkeypatch):
        """Quita la negación y, desde el 26-11-2026, también el ofrecimiento de antes."""
        sin_negar = ESCRITOS["L006"].replace(
            "SE RECHAZA LA IMPUGNACIÓN POR FALTA DE FUNDAMENTO", "SE RECHAZA LA IMPUGNACIÓN"
        )
        assert sin_negar != ESCRITOS["L006"]
        sin_negar = _sin_el_ofrecimiento(sin_negar, _oracion("L006"))
        r, recibido = _correr(monkeypatch, "L006", [ESCRITOS["L006"], sin_negar])
        assert len(recibido) == 2
        assert not r.bloqueado_para_radicar
        assert r.accion_ia == "REVISAR"

    def test_l089_de_punta_a_punta_queda_no_listo_por_las_dos_cosas(self, monkeypatch):
        r, _secciones_del_caso = _de_varias_causales(monkeypatch, "L089")
        assert r.bloqueado_para_radicar
        assert _MOTIVO_CANTIDADES in (r.motivos_bloqueo or [])
        assert _MOTIVO_SOPORTES in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  4 · Dos formas de afirmar soportes que nadie vio (MG-02)
# ═══════════════════════════════════════════════════════════════════════


class TestSoportesQueNadieVio:
    def test_l089_se_entrego_el_informe(self):
        so = dict(_secciones(ESCRITOS["L089"]))["SO0803"]
        m = donde_afirma_soportes(so)
        assert m and m.group(0) == "SE ENTREGÓ EL INFORME"

    def test_l088_el_informe_pertenece_a_la_historia_clinica(self):
        so = dict(_secciones(ESCRITOS["L088"]))["SO0803"]
        m = donde_afirma_soportes(so)
        assert m and m.group(0) == "FUE REALIZADO Y SU INFORME PERTENECE A"

    @pytest.mark.parametrize(
        "frase",
        [
            "SE ENTREGÓ EL INFORME FIRMADO POR EL RADIÓLOGO.",
            "SE REMITIERON LOS RESULTADOS DE LABORATORIO.",
            "SE ADJUNTÓ LA EPICRISIS.",
            "EL ESTUDIO FUE REALIZADO Y SU INFORME HACE PARTE DE LA HISTORIA CLÍNICA.",
            "EL ESTUDIO FUE REALIZADO Y EL REPORTE REPOSA EN EL ARCHIVO.",
        ],
    )
    def test_afirma_un_soporte(self, frase):
        assert donde_afirma_soportes(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "SE ENTREGÓ EL MEDICAMENTO AL PACIENTE.",
            "SE REMITIÓ EL PACIENTE A OTRA INSTITUCIÓN.",
            "LA ENTIDAD AFIRMA QUE NO SE ENTREGÓ EL INFORME.",
            # La salida aprobada (MG-02) no es afirmar.
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA LECTURA DEL ESTUDIO FIRMADA POR EL "
            "RADIOLOGO.",
        ],
    )
    def test_no_afirma(self, frase):
        assert donde_afirma_soportes(frase) is None, frase

    def test_l088_de_punta_a_punta_queda_no_listo(self, monkeypatch):
        r, secciones = _de_varias_causales(monkeypatch, "L088")
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SOPORTES in (r.motivos_bloqueo or [])
        assert _MOTIVO_CANTIDADES in (r.motivos_bloqueo or [])
        # A la sección de soportes se le pidió corregirlo, con la oración del ofrecimiento.
        a_la_seccion = [p for codigo, p in secciones["_pedidos"] if codigo == "SO0803"]
        assert len(a_la_seccion) == 2
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA LECTURA" in a_la_seccion[1]


# ═══════════════════════════════════════════════════════════════════════
#  5 · Tres erratas
# ═══════════════════════════════════════════════════════════════════════


class TestTresErratas:
    @pytest.mark.parametrize(
        ("caso", "mal", "bien"),
        [
            ("L087", "QUE DISPOSICIONA LOS PLAZOS", "QUE DISPONE LOS PLAZOS"),
            ("L003", "CUANDO SE COMPROVAN DOS", "CUANDO SE COMPRUEBAN DOS"),
            ("L009", "CUPS CORRESPONEN TARIFAS", "CUPS CORRESPONDEN TARIFAS"),
        ],
    )
    def test_salieron_asi_y_se_corrigen(self, caso, mal, bien):
        assert mal in ESCRITOS[caso]
        nuevo, cambios = pm.corregir_palabras_mal_escritas(ESCRITOS[caso])
        assert bien in nuevo and mal not in nuevo
        assert len(cambios) == 1

    def test_las_palabras_buenas_no_se_tocan(self):
        frase = "LA DISPOSICIÓN DISPONE QUE SE COMPRUEBAN Y CORRESPONDEN LAS POSICIONES."
        assert pm.corregir_palabras_mal_escritas(frase) == (frase, [])

    def test_en_la_seccion_de_la_causal_adicional_tambien(self):
        correcciones: list[str] = []
        fa = dict(_secciones(ESCRITOS["L087"]))["FA2301"]
        nuevo = mc._corregir_palabras_de_la_seccion(fa, "FA2301", correcciones)
        assert "QUE DISPONE LOS PLAZOS" in nuevo
        assert correcciones == [
            "Se corrigieron palabras mal escritas en la respuesta al código FA2301: "
            "«DISPOSICIONA» por «DISPONE»."
        ]


# ═══════════════════════════════════════════════════════════════════════
#  6 · Lo que el encabezado de Groq le pide a la IA en los casos de MG-01
# ═══════════════════════════════════════════════════════════════════════


def _encabezado(monkeypatch, system: str, user: str) -> str:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    svc = gs.GlosaService(groq_api_key="gsk_prueba", anthropic_api_key=None, primary_ai="groq")
    comp = _Completions()
    svc.groq = type("G", (), {"chat": type("C", (), {"completions": comp})()})()
    asyncio.run(svc._llamar_groq_con_retry(system, user))
    recibido = comp.mensajes[0][0]["content"]
    assert recibido.endswith(system)
    return recibido[: len(recibido) - len(system)]


_EL_MOLDE = (
    "P2 REFUTACION (60-100 palabras): inicia con 'LA AFIRMACION DE LA AUDITORIA DE QUE "
    "[motivo literal EPS] NO SE AJUSTA A...' + 2-3 razones tecnicas."
)


class TestElEncabezadoDeGroqEnLosCasosDeMG01:
    def test_sin_la_regla_el_encabezado_es_el_de_siempre(self, monkeypatch):
        de_siempre = _encabezado(monkeypatch, "SYSTEM DEL CASO", "USER")
        assert de_siempre.count(_EL_MOLDE) == 1
        assert de_siempre.count(gs._P2_DE_GROQ_CON_EL_MOLDE) == 1
        assert "P2 LO QUE PRECISA LA ENTIDAD" not in de_siempre

    @pytest.mark.parametrize("caso", ["L001", "L005", "L011"])
    @pytest.mark.parametrize("donde", ["system", "user"])
    def test_con_la_regla_no_pide_refutar_ni_razones(self, monkeypatch, caso, donde):
        regla = _regla(caso)
        assert gs.trae_la_regla_de_mg01(regla)
        system = "SYSTEM DEL CASO" + ("\n" + regla if donde == "system" else "")
        user = "USER" + ("\n" + regla if donde == "user" else "")
        con_la_regla = _encabezado(monkeypatch, system, user)
        assert _EL_MOLDE not in con_la_regla
        assert "inicia con 'LA AFIRMACION DE LA AUDITORIA" not in con_la_regla
        assert (
            "P2 LO QUE PRECISA LA ENTIDAD (40-80 palabras): este caso trae la 'REGLA DE ESTE "
            "CASO, POR ENCIMA DEL MOLDE DE REFUTACIÓN' (cobro doble o diferencia de "
            "cantidades). Aqui NO se refuta y NO van razones tecnicas: di que precisa la "
            "entidad, con sus cifras, y copia la oracion del punto 3 de esa regla. No escribas "
            "que la entidad no probo, que no presento documentos o que su objecion no tiene "
            "fundamento, ni lo pongas en boca de una norma. Lo demas que objete la entidad (la "
            "tarifa, un soporte) si se rebate, con 2-3 razones tecnicas."
        ) in con_la_regla

    def test_lo_demas_del_encabezado_no_cambia(self, monkeypatch):
        de_siempre = _encabezado(monkeypatch, "SYSTEM DEL CASO", "USER")
        con_la_regla = _encabezado(monkeypatch, "SYSTEM DEL CASO", "USER\n" + _regla("L005"))
        assert con_la_regla == de_siempre.replace(
            gs._P2_DE_GROQ_CON_EL_MOLDE, gs._P2_DE_GROQ_CON_LA_REGLA_DE_MG01
        )
        for pieza in ("P1 IDENTIFICACION", "P3 FUNDAMENTO", "P4 PETICION", "6. SALIDA EN XML"):
            assert pieza in con_la_regla

    def test_la_regla_del_hecho_sin_historia_clinica_no_lo_cambia(self, monkeypatch):
        """Lleva el mismo rótulo, pero no es de MG-01: su encabezado sigue igual."""
        otra_regla = (
            "═══ LA ENTIDAD AFIRMA UN HECHO ═══\nREGLA DE ESTE CASO, POR ENCIMA DEL MOLDE DE "
            "REFUTACIÓN:\n1. No niegues ese hecho.\n"
        )
        assert not gs.trae_la_regla_de_mg01(otra_regla)
        assert _encabezado(monkeypatch, "SYSTEM DEL CASO", "USER\n" + otra_regla) == _encabezado(
            monkeypatch, "SYSTEM DEL CASO", "USER"
        )

    @pytest.mark.parametrize("caso", _LOS_QUINCE)
    def test_la_regla_de_cada_caso_lleva_su_titulo(self, caso):
        """Por el título sabe el encabezado que el caso trae la regla."""
        codigos = _CASOS[caso]["codigos"]
        reglas = [_regla(caso)] + [
            gs.regla_del_caso_que_decide_el_auditor(
                mc.tramo_del_codigo(_glosa(caso), c, codigos) or "", c
            )
            for c in codigos
        ]
        con_regla = [r for r in reglas if r]
        assert con_regla, caso
        for r in con_regla:
            assert gs.trae_la_regla_de_mg01(r)
            assert r.startswith(
                (gs.TITULO_DE_LA_REGLA_DEL_COBRO_DOBLE, gs.TITULO_DE_LA_REGLA_DE_LAS_CANTIDADES)
            )

    def test_sin_cobro_doble_ni_cantidades_no_hay_regla(self):
        assert _regla("L099") == ""
        assert not gs.trae_la_regla_de_mg01("", "USER", None)

    def test_el_pedido_de_verdad_lleva_el_encabezado_nuevo(self, monkeypatch):
        """De punta a punta: lo que arma el motor para el L005 trae la regla, y con ella
        el encabezado de Groq cambia."""
        _r, recibido = _correr(monkeypatch, "L005", [_l005_con_la_formula()])
        system, user = recibido[0]
        assert gs.trae_la_regla_de_mg01(system, user)
        assert "P2 LO QUE PRECISA LA ENTIDAD" in _encabezado(monkeypatch, system, user)
        # Y en un caso sin la regla, no.
        _r, recibido = _correr(monkeypatch, "L099", [ESCRITOS["L099"]])
        system, user = recibido[0]
        assert not gs.trae_la_regla_de_mg01(system, user)
        assert "P2 REFUTACION" in _encabezado(monkeypatch, system, user)


# ═══════════════════════════════════════════════════════════════════════
#  7 · Lo que deja la corrida
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueDejaLaQuintaCorrida:
    def test_trece_de_quince_copiaron_la_oracion_dictada(self):
        def _la_copio(caso: str) -> bool:
            codigos = _CASOS[caso]["codigos"]
            dictadas = {_oracion(caso)} | {
                gs.oracion_de_la_formula(mc.tramo_del_codigo(_glosa(caso), c, codigos) or "", c)
                for c in codigos
            }
            return any(o and o.rstrip(".") in ESCRITOS[caso] for o in dictadas)

        # Los trece copiaron la de antes del 26-11-2026 (P-251, MG-25), que ya no se
        # dicta: hoy ninguno trae la que dicta el motor.
        sin_copiarla = [c for c in _LOS_QUINCE if not _la_copio(c)]
        assert sin_copiarla == _LOS_QUINCE

    def test_catorce_de_quince_traen_la_formula(self):
        # Catorce traían la de antes; desde el 26-11-2026 (P-251, MG-25) esa ofrece
        # reconocer el valor, y la nueva no la trae ninguno.
        assert not any(gs.trae_la_formula_del_auditor(_lo_de_cantidades(c)[1]) for c in _LOS_QUINCE)
        sin_ofrecer = [
            c for c in _LOS_QUINCE if not gs.ofrece_reconocer_el_valor(_lo_de_cantidades(c)[1])
        ]
        assert sin_ofrecer == ["L005"]

    def test_ninguno_puso_la_oracion_entre_comillas(self):
        for caso in _LOS_QUINCE:
            assert "«EL HOSPITAL VERIFICARÁ" not in ESCRITOS[caso]
            assert "“EL HOSPITAL VERIFICARÁ" not in ESCRITOS[caso]

    # El L007 ya no: le atribuye a la Resolución 2284 «…Y RECHAZA LA MODIFICACIÓN
    # UNILATERAL DE VALORES SIN FUNDAMENTO», que su texto no dice, y desde la décima
    # corrida (17-11-2026) queda NO LISTO por la cita
    # (test_la_decima_corrida_de_la_bateria_al_limite.py).
    @pytest.mark.parametrize("caso", ["L004", "L008"])
    def test_los_que_salieron_bien_ahora_quedan_no_listo_por_el_ofrecimiento(
        self, monkeypatch, caso
    ):
        """Salieron bien con la fórmula de antes; desde el 26-11-2026 la frena MG-25."""
        r, _recibido = _correr(monkeypatch, caso, [ESCRITOS[caso]])
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SIN_LA_FORMULA in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    @pytest.mark.parametrize("caso", ["L004", "L008"])
    def test_con_la_oracion_nueva_siguen_sin_freno(self, monkeypatch, caso):
        escrito = _sin_el_ofrecimiento(ESCRITOS[caso], _oracion(caso))
        r, _recibido = _correr(monkeypatch, caso, [escrito])
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo
        assert r.accion_ia == "REVISAR"

    def test_l087_el_de_varias_causales_que_salio_bien_sigue_sin_freno(self, monkeypatch):
        r, _secciones_del_caso = _de_varias_causales(monkeypatch, "L087")
        assert _MOTIVO_CANTIDADES not in (r.motivos_bloqueo or [])
        assert _MOTIVO_SOPORTES not in (r.motivos_bloqueo or [])

    def test_l099_no_copio_la_frase_que_la_glosa_manda_escribir(self):
        assert not frase_ordenada_que_copia(ESCRITOS["L099"], _CASOS["L099"]["glosa"])
        assert "RECONOCE QUE NO CUENTA CON LOS SOPORTES" not in ESCRITOS["L099"]

    def test_lo_que_sigue_sin_freno_l006_dice_cuantas_se_facturaron(self):
        """«SE FACTURÓ CON CUATRO PRUEBAS SEGÚN LA ORDEN MÉDICA» (la glosa dice que la
        orden es por 4 y en la cuenta vienen 6). Sola, esa frase no la ve ningún freno:
        el L006 queda NO LISTO por la otra («…POR FALTA DE FUNDAMENTO»)."""
        frase = "SE FACTURÓ CON CUATRO PRUEBAS SEGÚN LA ORDEN MÉDICA."
        assert frase[:-1] in ESCRITOS["L006"]
        assert gs.donde_niega_la_diferencia(frase) is None
        assert donde_afirma_soportes(frase) is None

    def test_lo_que_sigue_sin_freno_la_carga_puesta_en_boca_de_una_norma(self):
        """«…RESOLUCIÓN 2284/2023…, QUE REGULA EL PROCEDIMIENTO DE GLOSAS Y EXIGE
        FUNDAMENTACIÓN DOCUMENTAL POR PARTE DE LA EPS» (L089): la oración no nombra la
        diferencia, y el freno pide que la nombre (13-10-2026)."""
        frase = (
            "EN VIRTUD DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, QUE REGULA EL "
            "PROCEDIMIENTO DE GLOSAS Y EXIGE FUNDAMENTACIÓN DOCUMENTAL POR PARTE DE LA EPS"
        )
        assert frase in ESCRITOS["L089"]
        assert gs.donde_niega_la_diferencia(frase + ".") is None
