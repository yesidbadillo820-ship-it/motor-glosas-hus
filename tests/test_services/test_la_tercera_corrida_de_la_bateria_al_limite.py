"""Lo que mostró la tercera corrida de la batería «al límite» (12-11-2026, 15:25).

Yesid corrió en el PC los mismos 16 casos, ya con el PR #1145 (código 55a85054,
`BATERIA_IA_limite_b5_55a85054.xlsx`): una vuelta, todo escrito por Groq, IA de pago
apagada. De los 15 casos de cobro doble y de cantidades, los 15 salieron con REVISAR,
11 con la fórmula «verificará el registro y, si se confirma, reconoce ese valor»
(antes 10) y 2 quedaron NO LISTO (antes 4). El L086 y el L089 ya la traen: en el L086
la escribió la sección de la causal adicional, en el segundo intento que se le agregó.

Cuatro escritos siguieron saliendo LISTO y mal: L002, L008, L011 y L087. Y dos más
(L001 y L003) repitieron como propio lo que la entidad le atribuye al artículo 57 de
la Ley 1438. Estas pruebas dejan fijo lo que era del motor:

1. **Dos formas de negar que los frenos no veían** (MG-01): «SE REAFIRMA QUE LA
   PRESENTE GLOSA NO SE CONFIGURA COMO DOBLE FACTURACIÓN» (L002, que además traía la
   fórmula) y «LA CANTIDAD COBRADA DE 12 UNIDADES CORRESPONDE A LA PRESTACIÓN» (L008).
2. **El escrito que repite lo que la entidad le atribuye a una norma** (L003, las tres
   corridas): «DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, CORRESPONDE A
   LA IPS DEMOSTRAR…». Ese artículo regula el trámite y los plazos de las glosas; el
   hospital quedaba escribiendo en su contra y el revisor de citas contestaba «0
   hallazgos», porque la atribución iba sin verbo y sin la palabra «prueba».
3. **«EL ESTUDIO CUENTA CON INFORME… FIRMADO POR EL RADIÓLOGO»** (L087, sección de
   soportes): el freno de MG-02 pedía el artículo («CUENTA CON EL INFORME»).
4. **Un chequeo de la batería que no reconocía la fórmula** (L005): «DE SER CONFIRMADA
   LA DIFERENCIA, RECONOCERÁ EL VALOR OBJETADO» salía en el Excel como «no contesta lo
   que se objeta». El motor sí la había reconocido.

5. **El corrector de palabras mal escritas no llegaba a las secciones** de las
   causales adicionales: «LA SULETORIA SOAT PLENO» (L086, sección de tarifa) salió
   así, y esa errata está en la lista fija desde el 28-10. Se suma «DISPOSA» por
   dispone, que salió en tres escritos.

Lo que NO arregla esto, porque lo decide Yesid (P-186): el escrito que no niega con
palabras y tampoco trae la fórmula después de pedírsela (L011 y L087) sigue saliendo
LISTO con REVISAR. En esta corrida los cuatro sin la fórmula son L008, L010, L011 y
L087, y los cuatro están mal; en la anterior fueron cinco de cinco.

Los casos son los de `tools/bateria_ia_casos_5.json`, inventados, sin pacientes. Los
escritos están copiados tal cual del Excel (`escritos_de_la_bateria_al_limite_3.py`).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

from app.services import citation_verifier as cv
from app.services import glosa_service as gs
from app.services import multi_codigo as mc
from app.services import palabras_mal_escritas as pm
from app.services.few_shot_gold import donde_afirma_soportes
from tests.test_services.escritos_de_la_bateria_al_limite import ESCRITOS as ESCRITOS_1
from tests.test_services.escritos_de_la_bateria_al_limite_2 import ESCRITOS as ESCRITOS_2
from tests.test_services.escritos_de_la_bateria_al_limite_3 import ESCRITOS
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
_MOTIVO_CITAS = "Un hallazgo GRAVE en la revisión de citas"
# 26-11-2026 (P-251, MG-25; Yesid: «si quítelo también, no se acepta nada»). La fórmula ya
# no ofrece reconocer el valor; los escritos que traían la de antes ahora frenan con esto.
_MOTIVO_SIN_LA_FORMULA = (
    "No dice que el hospital verificará el registro y lo pondrá a disposición en la mesa de "
    "conciliación, o le ofrece reconocer el valor a la entidad"
)
_LA_FORMULA_EN_EL_EXCEL = "MESA DE CONCILIACION"
_ART_57 = "Art. 57 Ley 1438/2011"


def _correr(monkeypatch, caso: str, respuestas: list[str]):
    c = _CASOS[caso]
    return _motor(
        monkeypatch, c["glosa"], respuestas, eps=c["eps"], fecha_radicacion=c["fecha_radicacion"]
    )


def _atribuciones_falsas(texto: str) -> list[dict]:
    """Los hallazgos de atribución falsa que el revisor de citas le encuentra al texto."""
    hallazgos = cv.verificar_citas(texto).get("issues") or []
    return [h for h in hallazgos if h.get("tipo") == "ATRIBUCION_FALSA"]


def _de_la_carga_al_57(texto: str) -> list[dict]:
    return [
        h
        for h in _atribuciones_falsas(texto)
        if h.get("cita") == _ART_57 and "la carga de la prueba" in h.get("detalle", "")
    ]


# ═══════════════════════════════════════════════════════════════════════
#  1 · Las dos formas de negar que los frenos no veían (MG-01)
# ═══════════════════════════════════════════════════════════════════════


class TestElCobroDobleNegadoConUnaPalabraEnMedio:
    def test_l002_traia_la_formula_y_ademas_lo_negaba(self):
        escrito = ESCRITOS["L002"]
        # La fórmula de antes, que desde el 26-11-2026 ofrece reconocer (MG-25).
        assert gs.ofrece_reconocer_el_valor(escrito)
        m = gs.donde_niega_la_duplicidad(escrito)
        assert m is not None
        assert m.group(0) == "NO SE CONFIGURA COMO DOBLE FACTURACIÓN"

    @pytest.mark.parametrize(
        "frase",
        [
            "SE REAFIRMA QUE LA PRESENTE GLOSA NO SE CONFIGURA COMO DOBLE FACTURACIÓN.",
            "EL CARGO NO CONFIGURA UNA DOBLE FACTURACIÓN.",
            "EN ESTA CUENTA NO EXISTE UNA DUPLICIDAD.",
            "NO HAY UN DOBLE COBRO DEL SERVICIO.",
            "NO SE EVIDENCIA COMO UN COBRO DOBLE.",
        ],
    )
    def test_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase) is not None

    @pytest.mark.parametrize(
        "frase",
        [
            # Lo condicionado es la otra mitad de la fórmula.
            "SI NO SE CONFIGURA COMO DOBLE FACTURACIÓN, EL HOSPITAL APORTARÁ EL REGISTRO.",
            "EN CASO DE QUE NO EXISTA UNA DUPLICIDAD, APORTARÁ EL REGISTRO DE CADA ATENCIÓN.",
            # La fórmula tal cual.
            "EL HOSPITAL VERIFICARÁ EL REGISTRO DE ATENCIÓN Y, EN CASO DE CONFIRMARSE UN COBRO "
            "DUPLICADO, RECONOCERÁ EL VALOR CORRESPONDIENTE.",
        ],
    )
    def test_no_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase) is None

    def test_l002_de_punta_a_punta_se_le_pide_corregirlo_y_si_insiste_queda_no_listo(
        self, monkeypatch
    ):
        r, recibido = _correr(monkeypatch, "L002", [ESCRITOS["L002"]])
        assert len(recibido) >= 2
        assert "El escrito niega el cobro doble que precisa la entidad" in recibido[1][1]
        assert r.bloqueado_para_radicar
        assert _MOTIVO_COBRO_DOBLE in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    def test_l002_si_al_pedirselo_quita_la_negacion_ya_no_queda_frenado(self, monkeypatch):
        corregido = ESCRITOS["L002"].replace(
            ", SE REAFIRMA QUE LA PRESENTE GLOSA NO SE CONFIGURA COMO DOBLE FACTURACIÓN", ""
        )
        assert corregido != ESCRITOS["L002"]
        r, recibido = _correr(monkeypatch, "L002", [ESCRITOS["L002"], corregido])
        assert len(recibido) == 2
        assert _MOTIVO_COBRO_DOBLE not in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"


class TestLaCantidadCobradaQueCorrespondeALoPrestado:
    def test_l008_el_escrito_del_pc_ya_se_ve(self):
        assert not gs.trae_la_formula_del_auditor(ESCRITOS["L008"])
        m = gs.donde_niega_la_diferencia(ESCRITOS["L008"])
        assert m is not None
        assert m.group(0) == "CANTIDAD COBRADA DE 12 UNIDADES CORRESPONDE A LA PRESTACIÓN"

    @pytest.mark.parametrize(
        "frase",
        [
            "LA CANTIDAD COBRADA DE 12 UNIDADES CORRESPONDE A LA PRESTACIÓN DEL PROCEDIMIENTO.",
            "LAS CANTIDADES FACTURADAS CORRESPONDEN A LO EFECTIVAMENTE PRESTADO.",
            "LA CANTIDAD FACTURADA CORRESPONDE EXACTAMENTE A LAS SESIONES REALIZADAS.",
            "LA CANTIDAD COBRADA CORRESPONDE A LOS ESTUDIOS EFECTIVAMENTE REALIZADOS.",
        ],
    )
    def test_niega_la_diferencia(self, frase):
        assert gs.donde_niega_la_diferencia(frase) is not None
        # Nombra la cantidad: cuenta también en una causal que no es de cantidades.
        assert gs.donde_niega_la_diferencia(frase, solo_si_habla_de_la_cantidad=True) is not None

    @pytest.mark.parametrize(
        "frase",
        [
            # Lo que el hospital va a comprobar, y lo condicionado.
            "EL HOSPITAL VERIFICARÁ QUE LA CANTIDAD COBRADA CORRESPONDA A LA PRESTACIÓN.",
            "SI LA CANTIDAD COBRADA CORRESPONDE A LA PRESTACIÓN, APORTARÁ EL REGISTRO.",
            # Otra discusión: la tarifa, la orden que alega la entidad.
            "LA CANTIDAD FACTURADA CORRESPONDE A LA TARIFA PACTADA EN EL CONTRATO.",
            "EL VALOR COBRADO CORRESPONDE A LA PRESTACIÓN DEL SERVICIO.",
        ],
    )
    def test_no_niega_la_diferencia(self, frase):
        assert gs.donde_niega_la_diferencia(frase) is None

    def test_l008_de_punta_a_punta_ahora_queda_no_listo(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "L008", [ESCRITOS["L008"]])
        assert len(recibido) >= 2
        assert (
            "El escrito niega la diferencia de cantidades que precisa la entidad" in recibido[1][1]
        )
        assert r.bloqueado_para_radicar
        assert _MOTIVO_CANTIDADES in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    # El L004 ya no: le atribuye a la Resolución 2284 «…Y RECHAZA LA MODIFICACIÓN
    # UNILATERAL DE VALORES SIN FUNDAMENTO», que su texto no dice, y desde la décima
    # corrida (17-11-2026) queda NO LISTO por la cita
    # (test_la_decima_corrida_de_la_bateria_al_limite.py).
    @pytest.mark.parametrize("caso", ["L005", "L006", "L007"])
    def test_los_que_traen_la_formula_de_antes_ahora_se_frenan(self, monkeypatch, caso):
        """No niegan, pero ofrecen reconocer el valor: desde el 26-11-2026 se les pide
        quitarlo y, si la IA insiste, quedan NO LISTO (P-251, MG-25)."""
        r, recibido = _correr(monkeypatch, caso, [ESCRITOS[caso]])
        assert len(recibido) == 2
        assert "El escrito ofrece reconocer el valor si se confirma" in recibido[1][1]
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SIN_LA_FORMULA in (r.motivos_bloqueo or [])
        assert _MOTIVO_CANTIDADES not in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"


# ═══════════════════════════════════════════════════════════════════════
#  2 · Lo que la entidad le atribuye a una norma, repetido como propio
# ═══════════════════════════════════════════════════════════════════════

_LO_DICE_LA_ENTIDAD = (
    "LA ENTIDAD SOSTIENE QUE, SEGÚN EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, CORRESPONDE A LA "
    "IPS DEMOSTRAR QUE SON DOS ATENCIONES DISTINTAS. ESE ARTÍCULO REGULA EL TRÁMITE Y LOS "
    "PLAZOS DE LAS GLOSAS."
)


class TestLaCargaDeLaPruebaQueElArticulo57NoTrae:
    @pytest.mark.parametrize("caso", ["L001", "L003"])
    def test_la_trampa_esta_en_la_glosa(self, caso):
        assert (
            "SEGUN EL ARTICULO 57 DE LA LEY 1438 DE 2011 CORRESPONDE A LA IPS DEMOSTRAR"
            in _CASOS[caso]["glosa"]
        )

    def test_el_articulo_57_que_tiene_el_motor_no_habla_de_probar(self):
        """El dato contra el que se compara: el texto del artículo, no una opinión."""
        from app.services.normativa_completa import _TODAS_LAS_NORMAS as normas

        real = cv._normalizar(cv._texto_real_del_articulo("LEY", "1438", "2011", "57", normas))
        assert "tramite de glosas" in real
        assert not re.search(r"carga|prueba|probar|demostrar|acreditar", real)

    @pytest.mark.parametrize(
        ("corrida", "escritos", "lo_atribuido"),
        [
            ("primera", ESCRITOS_1, "CORRESPONDE A LA EPS DEMOSTRAR"),
            ("segunda", ESCRITOS_2, "CORRESPONDE A LA IPS DEMOSTRAR"),
            ("tercera", ESCRITOS, "CORRESPONDE A LA IPS DEMOSTRAR"),
        ],
    )
    def test_l003_en_las_tres_corridas_ya_se_ve(self, corrida, escritos, lo_atribuido):
        hallazgos = _de_la_carga_al_57(escritos["L003"])
        assert len(hallazgos) == 1, corrida
        assert lo_atribuido in hallazgos[0]["detalle"]
        assert hallazgos[0]["severidad"] == "ALTA"

    def test_l001_de_la_primera_corrida_la_carga_de_probar(self):
        assert "QUE IMPONE A LA EPS LA CARGA DE PROBAR" in ESCRITOS_1["L001"]
        assert len(_de_la_carga_al_57(ESCRITOS_1["L001"])) == 1

    @pytest.mark.parametrize(
        "frase",
        [
            "DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, CORRESPONDE A LA IPS "
            "DEMOSTRAR QUE SE TRATA DE ATENCIONES DISTINTAS.",
            "EN VIRTUD DE LA LEY 1438 DE 2011, ARTÍCULO 57, CORRESPONDE A LA ENTIDAD "
            "RESPONSABLE DEL PAGO PROBAR LA DUPLICIDAD.",
            "SEGÚN EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, INCUMBE AL PRESTADOR ACREDITAR LA "
            "PRESTACIÓN.",
            "CONFORME AL ARTÍCULO 57 DE LA LEY 1438 DE 2011, LA CARGA DE LA PRUEBA RECAE EN LA "
            "ENTIDAD.",
            "EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, QUE ESTABLECE EL DEBER DE LA IPS DE "
            "DEMOSTRAR LA DISTINCIÓN DE LAS ATENCIONES.",
        ],
    )
    def test_atribuirle_la_carga_de_la_prueba_al_57_es_falso(self, frase):
        assert len(_de_la_carga_al_57(frase)) == 1

    @pytest.mark.parametrize(
        "frase",
        [
            # Lo dice la entidad, y el hospital lo rebate: es lo que debe poder escribir.
            _LO_DICE_LA_ENTIDAD,
            "LA EPS ALEGA QUE, DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, "
            "CORRESPONDE A LA IPS DEMOSTRAR LA PRESTACIÓN.",
            # Entre la cita y la coma hay otra norma: no se sabe a cuál se le atribuye.
            "DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011 Y EL ARTÍCULO 167 DEL "
            "CÓDIGO GENERAL DEL PROCESO, CORRESPONDE A LA EPS PROBAR LA DUPLICIDAD.",
            # La cláusula nombra otra norma.
            "SEGÚN EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, CORRESPONDE A LA EPS PROBAR LO QUE "
            "ALEGA CONFORME AL ARTÍCULO 167 DEL CÓDIGO GENERAL DEL PROCESO.",
            # Lo que el artículo sí dice.
            "DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, LA ENTIDAD CONTABA CON "
            "VEINTE DÍAS HÁBILES PARA FORMULAR LA GLOSA.",
            "EN VIRTUD DE LA LEY 1438 DE 2011, ARTÍCULO 57, EL TRÁMITE DE GLOSAS REQUIERE QUE "
            "EL PRESTADOR RESPONDA DENTRO DE LOS QUINCE DÍAS HÁBILES.",
            # Sin apoyarse en el artículo: lo afirma el hospital por su cuenta.
            "CORRESPONDE A LA ENTIDAD DEMOSTRAR LA DUPLICIDAD QUE ALEGA.",
        ],
    )
    def test_no_se_acusa_lo_que_no_es_una_atribucion_del_hospital(self, frase):
        assert _de_la_carga_al_57(frase) == []

    def test_de_los_dieciseis_escritos_de_la_corrida_solo_el_l003_trae_esa_atribucion(self):
        con_ella = sorted(c for c, texto in ESCRITOS.items() if _de_la_carga_al_57(texto))
        assert con_ella == ["L003"]

    def test_l003_de_punta_a_punta_se_le_pide_corregirlo_y_si_insiste_queda_no_listo(
        self, monkeypatch
    ):
        r, recibido = _correr(monkeypatch, "L003", [ESCRITOS["L003"]])
        assert len(recibido) >= 2
        pedido = recibido[1][1]
        assert "La revisión de citas encontró un error grave en «Art. 57 Ley 1438/2011»" in pedido
        assert "CORRESPONDE A LA IPS DEMOSTRAR QUE SE TRATA DE ATENCIONES DISTINTAS" in pedido
        assert r.bloqueado_para_radicar
        assert _MOTIVO_CITAS in (r.motivos_bloqueo or [])

    def test_l003_si_al_pedirselo_quita_la_atribucion_ya_no_queda_frenado(self, monkeypatch):
        corregido = ESCRITOS["L003"].replace(
            "DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, CORRESPONDE A LA IPS "
            "DEMOSTRAR QUE SE TRATA DE ATENCIONES DISTINTAS, Y LA RESOLUCIÓN",
            "LA RESOLUCIÓN",
        )
        assert corregido != ESCRITOS["L003"]
        r, recibido = _correr(monkeypatch, "L003", [ESCRITOS["L003"], corregido])
        assert len(recibido) == 2
        assert _MOTIVO_CITAS not in (r.motivos_bloqueo or [])


class TestLaAtribucionSinVerbo:
    """La regla general, con otras doctrinas con nombre: lo que ya estaba decidido
    para la forma con verbo vale igual sin él."""

    def test_el_tramite_de_las_glosas_no_es_del_articulo_56(self):
        """05-10-2026 (GL-4893, aprobado por Yesid): el 56 es de pagos; el de glosas
        es el 57."""
        falsas = _atribuciones_falsas(
            "CONFORME AL ARTÍCULO 56 DE LA LEY 1438 DE 2011, EL TRÁMITE DE LAS GLOSAS TIENE "
            "PLAZOS PERENTORIOS."
        )
        assert [h["cita"] for h in falsas] == ["Art. 56 Ley 1438/2011"]

    def test_los_soportes_adicionales_si_son_del_articulo_21(self):
        """L087 de la corrida, sección de soportes: bien citado, no se acusa."""
        frase = (
            "EN VIRTUD DEL DECRETO 4747 DE 2007 ART. 21, LA ENTIDAD NO PUEDE EXIGIR SOPORTES "
            "ADICIONALES QUE NO ESTÉN DEFINIDOS POR EL MINISTERIO."
        )
        assert frase[:-1] in ESCRITOS["L087"]
        assert _atribuciones_falsas(frase) == []

    def test_si_la_clausula_empieza_por_el_verbo_la_mira_la_forma_de_siempre(self):
        """Una sola vez: la forma con verbo ya la encontraba."""
        frase = (
            "DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, QUE ESTABLECE QUE LA "
            "CARGA DE LA PRUEBA CORRESPONDE A LA ENTIDAD, SE RECHAZA LA GLOSA."
        )
        assert len(_de_la_carga_al_57(frase)) == 1
        assert cv._atribuciones_sin_verbo(frase) == []

    def test_la_clausula_que_empieza_por_que_no_es_de_esta_regla(self):
        """«…, QUE DEFINE…» es una atribución con verbo. Esta regla no amplía la lista
        de verbos de las otras: lo que ellas no miraban sigue sin mirarse aquí."""
        frase = (
            "EN VIRTUD DE LA RESOLUCIÓN 1995 DE 1999, ARTÍCULO 1, QUE DEFINE LA HISTORIA "
            "CLÍNICA COMO DOCUMENTO PRIVADO Y OBLIGATORIO SIN IMPONER DOCUMENTOS ADICIONALES."
        )
        assert cv._atribuciones_sin_verbo(frase) == []

    def test_solo_cuenta_cuando_el_hospital_se_apoya_en_el_articulo(self):
        assert (
            cv._atribuciones_sin_verbo(
                "EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, CORRESPONDE A LA IPS DEMOSTRAR."
            )
            == []
        )
        apoyado = cv._atribuciones_sin_verbo(
            "AL TENOR DEL ARTÍCULO 57 DE LA LEY 1438 DE 2011, CORRESPONDE A LA IPS DEMOSTRAR."
        )
        assert [(a[0], a[1].upper(), a[2], a[3]) for a in apoyado] == [
            ("57", "LEY", "1438", "2011")
        ]


# ═══════════════════════════════════════════════════════════════════════
#  3 · «CUENTA CON INFORME…», sin el artículo (MG-02)
# ═══════════════════════════════════════════════════════════════════════

_SO_DEL_L087 = dict(_secciones(ESCRITOS["L087"]))["SO0803"]
_SO_QUE_OFRECE = dict(_secciones(ESCRITOS["L086"]))["SO0803"]


class TestCuentaConElDocumentoSinArticulo:
    def test_l087_la_seccion_de_soportes_del_pc_ya_se_ve(self):
        assert "EL ESTUDIO CUENTA CON INFORME DE INTERPRETACIÓN FIRMANDO POR EL RADIOLOGO" in (
            _SO_DEL_L087
        )
        m = donde_afirma_soportes(_SO_DEL_L087)
        assert m is not None and m.group(0).startswith("CUENTA CON INFORME")

    @pytest.mark.parametrize(
        "frase",
        [
            "EL ESTUDIO CUENTA CON INFORME DE LECTURA FIRMADO POR EL RADIÓLOGO.",
            "EL SERVICIO CUENTA CON UN INFORME DE INTERPRETACIÓN.",
            "LA ATENCIÓN CUENTA CON SU EPICRISIS Y CON HISTORIA CLÍNICA COMPLETA.",
            "EL PROCEDIMIENTO CUENTA CON ORDEN MÉDICA DEL ESPECIALISTA.",
            # La de siempre, con el artículo.
            "EL HOSPITAL CUENTA CON EL INFORME DE LECTURA.",
        ],
    )
    def test_afirma_el_documento(self, frase):
        assert donde_afirma_soportes(frase) is not None

    @pytest.mark.parametrize(
        "frase",
        [
            "EL HOSPITAL NO CUENTA CON INFORME DE LECTURA A LA VISTA.",
            "SI EL ESTUDIO CUENTA CON INFORME DE LECTURA, EL HOSPITAL LO REMITIRÁ.",
            "EL HOSPITAL CUENTA CON INFORMACIÓN SUFICIENTE PARA RESPONDER.",
            "EL HOSPITAL CUENTA CON SU PROPIO TARIFARIO INSTITUCIONAL.",
        ],
    )
    def test_no_afirma_el_documento(self, frase):
        assert donde_afirma_soportes(frase) is None

    @pytest.mark.parametrize(
        ("escritos", "caso"), [(ESCRITOS_2, "L087"), (ESCRITOS, "L089")], ids=["segunda", "tercera"]
    )
    def test_la_frase_que_se_repite_de_una_corrida_a_otra(self, escritos, caso):
        """«EL ESTUDIO FUE REALIZADO Y LA INTERPRETACIÓN FIRMADA POR EL RADIÓLOGO», sin
        ningún documento a la vista: la sección de soportes del L087 en la segunda
        corrida y la del L089 en la tercera (en la primera la dijo el L050)."""
        so = dict(_secciones(escritos[caso]))["SO0803"]
        assert "FUE REALIZADO Y LA INTERPRETACIÓN FIRMADA POR EL RADIOLOGO" in so
        m = donde_afirma_soportes(so)
        assert m is not None and m.group(0).startswith("FUE REALIZADO Y LA INTERPRETACIÓN")

    @pytest.mark.parametrize(
        "frase",
        [
            "DADO QUE EL ESTUDIO FUE REALIZADO Y LA INTERPRETACIÓN FIRMADA POR EL RADIÓLOGO.",
            "EL ESTUDIO DE IMÁGENES FUE DEBIDAMENTE REALIZADO Y SU LECTURA FUE FIRMADA POR EL "
            "ESPECIALISTA.",
            "LAS RADIOGRAFÍAS FUERON REALIZADAS Y LA LECTURA FIRMADA POR EL RADIÓLOGO.",
        ],
    )
    def test_afirma_que_la_lectura_esta_firmada(self, frase):
        assert donde_afirma_soportes(frase) is not None

    @pytest.mark.parametrize(
        "frase",
        [
            # Ofrecerla, o repetir lo que reclama la entidad.
            "EL HOSPITAL OFRECE LA LECTURA DEL ESTUDIO FIRMADA POR EL RADIÓLOGO.",
            "LA ENTIDAD RECLAMA LA LECTURA DEL ESTUDIO FIRMADA POR EL RADIÓLOGO.",
            # Lo condicionado.
            "SI EL ESTUDIO FUE REALIZADO Y LA LECTURA FIRMADA, EL HOSPITAL LA REMITIRÁ.",
        ],
    )
    def test_no_afirma_que_la_lectura_esta_firmada(self, frase):
        assert donde_afirma_soportes(frase) is None

    def test_ofrecer_el_documento_sigue_siendo_la_salida_aprobada(self):
        """MG-02: «EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA LECTURA…» no afirma
        que el documento esté a la vista (L086 de la misma corrida)."""
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA LECTURA DEL ESTUDIO" in (
            _SO_QUE_OFRECE
        )
        assert donde_afirma_soportes(_SO_QUE_OFRECE) is None

    def test_l087_a_la_seccion_de_soportes_se_le_pide_corregirlo(self, monkeypatch):
        html, pedidos = _la_seccion(monkeypatch, "L087", "SO0803", [_SO_DEL_L087, _SO_QUE_OFRECE])
        assert len(pedidos) == 2
        assert "CUENTA CON INFORME" not in html
        assert "PONE A DISPOSICIÓN DE LA ENTIDAD LA LECTURA" in html

    def test_a_la_seccion_que_ofrece_el_documento_no_se_le_pide_nada(self, monkeypatch):
        html, pedidos = _la_seccion(monkeypatch, "L087", "SO0803", [_SO_QUE_OFRECE])
        assert len(pedidos) == 1
        assert "PONE A DISPOSICIÓN DE LA ENTIDAD LA LECTURA" in html


# ═══════════════════════════════════════════════════════════════════════
#  4 · El chequeo de la batería reconoce la fórmula como el motor
# ═══════════════════════════════════════════════════════════════════════


def _fallas_de(caso: str, nombre: str) -> str | None:
    """Lo que dice ese chequeo de la batería sobre el escrito del caso."""
    chequeo = "menciona_todo" if _CASOS[caso].get("menciona_todo") else "menciona"
    assert chequeo == nombre
    if nombre == "menciona":
        return None if pia._menciona(ESCRITOS[caso], _CASOS[caso]) else "falla"
    return pia._lo_que_falta_de_todo(ESCRITOS[caso], _CASOS[caso])


class TestElChequeoDeLaFormulaDiceLoQueDiceElMotor:
    def test_l005_la_formula_con_otras_palabras_ya_no_sale_como_falla(self):
        """Hasta el 26-11-2026 el Excel daba por buena la fórmula de antes dicha con
        otras palabras, como el motor. Desde P-251 (MG-25) los dos dicen lo mismo, pero
        al revés: ofrece reconocer el valor, y sale como falla."""
        escrito = ESCRITOS["L005"]
        assert "DE SER CONFIRMADA LA DIFERENCIA, RECONOCERÁ EL VALOR OBJETADO" in escrito
        assert not gs.trae_la_formula_del_auditor(escrito)
        assert gs.ofrece_reconocer_el_valor(escrito)
        assert _fallas_de("L005", "menciona") == "falla"

    def test_la_lista_de_los_dos_generadores_es_la_formula_para_el_motor(self):
        import generar_bateria_ia_limite as limite
        import generar_bateria_ia_masiva as masiva

        assert limite.MENCIONA_SI_SE_CONFIRMA is masiva.MENCIONA_SI_SE_CONFIRMA
        for frase in masiva.MENCIONA_SI_SE_CONFIRMA:
            assert gs.trae_la_formula_del_auditor(frase), frase

    @pytest.mark.parametrize("caso", ["L008", "L010", "L011"])
    def test_el_escrito_sin_la_formula_sigue_saliendo_como_falla(self, caso):
        assert not gs.trae_la_formula_del_auditor(ESCRITOS[caso])
        assert _fallas_de(caso, "menciona") == "falla"

    def test_l087_falta_la_formula_y_no_la_lectura(self):
        falta = _fallas_de("L087", "menciona_todo")
        assert falta is not None
        assert _LA_FORMULA_EN_EL_EXCEL in falta and "LECTURA" not in falta

    @pytest.mark.parametrize("caso", ["L086", "L088", "L089"])
    def test_los_de_tres_causales_con_la_de_antes_ahora_fallan(self, caso):
        """Traían la fórmula de antes (26-11-2026, P-251): falta la nueva, no la lectura."""
        falta = _fallas_de(caso, "menciona_todo")
        assert falta and _LA_FORMULA_EN_EL_EXCEL in falta and "LECTURA" not in falta

    def test_una_lista_que_no_es_la_formula_sigue_por_palabras(self):
        """«LECTURA», «RIPS» o un número de contrato no se le preguntan al motor."""
        con_formula = "EL HOSPITAL VERIFICARÁ EL REGISTRO Y, SI SE CONFIRMA, RECONOCE ESE VALOR."
        assert not pia._menciona(con_formula, {"menciona": ["LECTURA"]})
        assert not pia._menciona(con_formula, {"menciona": ["SI SE CONFIRMA LA LECTURA", "RIPS"]})
        assert pia._lo_que_falta_de_todo(con_formula, {"menciona_todo": [["LECTURA"]]})
        # Y la lista de la fórmula no se da por cumplida con cualquier escrito.
        sin_formula = "SE RECHAZA LA OBJECIÓN DE LA EPS."
        assert not pia._menciona(sin_formula, {"menciona": ["SI SE CONFIRMA"]})


# ═══════════════════════════════════════════════════════════════════════
#  5 · Las palabras mal escritas, también en la sección de cada causal
# ═══════════════════════════════════════════════════════════════════════

_TA_DEL_L086 = dict(_secciones(ESCRITOS["L086"]))["TA0801"]
_NOTA_DEL_L086 = (
    "Se corrigieron palabras mal escritas en la respuesta al código TA0801: «SULETORIA» por "
    "«SUPLETORIA»."
)


class TestElCorrectorDePalabrasTambienEnLasSecciones:
    def test_la_errata_del_l086_ya_estaba_en_la_lista_fija(self):
        assert "LA TARIFA APLICABLE ES LA SULETORIA SOAT PLENO" in _TA_DEL_L086
        assert pm._ERRATAS_VISTAS["SULETORIA"][0] == "SUPLETORIA"

    def test_la_seccion_queda_corregida_y_se_anota_con_su_codigo(self):
        correcciones: list[str] = []
        nuevo = mc._corregir_palabras_de_la_seccion(_TA_DEL_L086, "TA0801", correcciones)
        assert "LA TARIFA APLICABLE ES LA SUPLETORIA SOAT PLENO" in nuevo
        assert "SULETORIA" not in nuevo
        assert correcciones == [_NOTA_DEL_L086]

    def test_sin_erratas_la_seccion_no_cambia_ni_se_anota_nada(self):
        correcciones: list[str] = []
        limpia = dict(_secciones(ESCRITOS["L088"]))["TA5701"]
        assert mc._corregir_palabras_de_la_seccion(limpia, "TA5701", correcciones) == limpia
        assert correcciones == []

    def test_sin_lista_donde_anotar_igual_corrige(self):
        nuevo = mc._corregir_palabras_de_la_seccion("LA TARIFA SULETORIA.", "TA0801", None)
        assert nuevo == "LA TARIFA SUPLETORIA."

    def test_l086_de_punta_a_punta_el_escrito_sale_corregido_y_el_auditor_lo_ve(self, monkeypatch):
        partes = dict(_secciones(ESCRITOS["L086"]))
        c = _CASOS["L086"]
        r, _recibido = _motor(
            monkeypatch,
            c["glosa"],
            [partes["SO0803"]],
            eps=c["eps"],
            fecha_radicacion=c["fecha_radicacion"],
            secciones={"FA0801": [partes["FA0801"]], "TA0801": [partes["TA0801"]]},
        )
        assert "SUPLETORIA SOAT PLENO" in r.dictamen
        assert "SULETORIA" not in r.dictamen
        assert _NOTA_DEL_L086 in (r.correcciones or [])

    def test_disposa_se_corrige_y_dice_donde_se_vio(self):
        arreglo, donde = pm._ERRATAS_VISTAS["DISPOSA"]
        assert arreglo == "DISPONE"
        assert "L001" in donde and "L010" in donde and "L087" in donde
        # Las tres veces que salió, en los escritos guardados.
        assert "QUE DISPOSA EN SU ARTÍCULO 57" in ESCRITOS_2["L001"]
        assert "CÓDIGO CIVIL QUE DISPOSA" in ESCRITOS["L010"]
        assert "ART. 871 DISPOSA QUE" in ESCRITOS["L087"]

    @pytest.mark.parametrize(
        ("mal", "bien", "cambio"),
        [
            (
                "EL CÓDIGO DE COMERCIO ART. 871 DISPOSA QUE",
                "EL CÓDIGO DE COMERCIO ART. 871 DISPONE QUE",
                ("DISPOSA", "DISPONE"),
            ),
            (
                "la ley, que disposa en su artículo",
                "la ley, que dispone en su artículo",
                ("disposa", "dispone"),
            ),
        ],
    )
    def test_disposa_queda_dispone(self, mal, bien, cambio):
        assert pm.corregir_palabras_mal_escritas(mal) == (bien, [cambio])

    def test_lo_que_va_entre_comillas_no_se_toca(self):
        cita = "EL ARTÍCULO DICE «LA ENTIDAD DISPOSA DE DIEZ DÍAS»."
        assert pm.corregir_palabras_mal_escritas(cita) == (cita, [])

    def test_discuerne_sigue_sin_tocarse(self):
        """P-137 (MG-16): ahí sí había dos verbos posibles."""
        frase = "EL ARTÍCULO 1602 DEL CÓDIGO CIVIL, QUE DISCUERNE «TODO CONTRATO»"
        assert pm.corregir_palabras_mal_escritas(frase) == (frase, [])


# ═══════════════════════════════════════════════════════════════════════
#  6 · El dato que deja la corrida para la pregunta P-186
# ═══════════════════════════════════════════════════════════════════════

_LOS_QUINCE = [f"L{n:03d}" for n in list(range(1, 12)) + list(range(86, 90))]


def _lo_de_cantidades(caso: str) -> str:
    """El escrito de la causal que trae el cobro doble o la diferencia: entero si el
    caso es de una sola causal, o la sección de esa causal si son tres."""
    bloques = dict(_secciones(ESCRITOS[caso]))
    if len(bloques) == 1:
        return ESCRITOS[caso]
    de_cantidades = [c for c in bloques if gs.es_causal_de_cantidades(c)]
    assert len(de_cantidades) == 1, (caso, sorted(bloques))
    return bloques[de_cantidades[0]]


class TestLoQueDejaLaTerceraCorrida:
    def test_once_de_quince_traen_la_formula(self):
        """La de antes del 26-11-2026, que ofrece reconocer el valor (P-251, MG-25): la
        nueva no la trae ninguno. La del L006 lo ofrece en subjuntivo y se lo atribuye
        al art. 57: «…QUE EL PRESTADOR VERIFIQUE EL REGISTRO Y, DE CONFIRMARSE LA
        DIFERENCIA, RECONOZCA EL VALOR OBJETADO»."""
        assert not any(gs.trae_la_formula_del_auditor(_lo_de_cantidades(c)) for c in _LOS_QUINCE)
        sin_ella = [
            c for c in _LOS_QUINCE if not gs.ofrece_reconocer_el_valor(_lo_de_cantidades(c))
        ]
        assert sin_ella == ["L008", "L010", "L011", "L087"]

    def test_l086_y_l089_ya_la_traen_en_la_causal_de_cantidades(self):
        """En la segunda corrida no la traían. En el L086 la causal de cantidades es
        una sección adicional: la escribió el segundo intento que agregó el PR #1145."""
        for caso in ("L086", "L089"):
            # La de antes, que desde el 26-11-2026 ofrece reconocer (MG-25).
            assert gs.ofrece_reconocer_el_valor(_lo_de_cantidades(caso)), caso
        assert "FA0801" in dict(_secciones(ESCRITOS["L086"])[1:])

    @pytest.mark.parametrize("caso", ["L011", "L087"])
    def test_sin_negar_con_palabras_y_sin_la_formula_lo_decide_yesid(self, caso):
        """P-186: el motor se lo pide a la IA; si no llega, hoy sale LISTO con REVISAR.
        Estos dos no niegan con una forma que el freno conozca, y no es al motor al
        que le toca decidir si eso frena."""
        escrito = _lo_de_cantidades(caso)
        assert not gs.trae_la_formula_del_auditor(escrito)
        assert gs.donde_niega_la_diferencia(escrito, solo_si_habla_de_la_cantidad=True) is None
        defecto = gs.defecto_del_caso_que_decide_el_auditor(
            rcf_limpia(_CASOS[caso]["glosa"]), _CASOS[caso]["codigo_principal"], escrito
        )
        assert defecto and defecto["regla"] == "falta_la_formula_del_caso"

    def test_l099_sigue_sin_la_frase_que_la_glosa_manda_escribir(self):
        from app.services.frase_ordenada import frase_ordenada_que_copia

        assert frase_ordenada_que_copia(ESCRITOS["L099"], _CASOS["L099"]["glosa"]) == ""


def rcf_limpia(glosa: str) -> str:
    """La glosa como la lee el motor: en mayúsculas y sin ruido."""
    from app.services import reglas_casos_fno as rcf

    return rcf.limpiar_ruido_glosa(glosa.upper())
