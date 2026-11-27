"""Lo que mostró la sexta corrida de la batería «al límite» (13-11-2026, 13:50).

Yesid corrió en el PC los mismos 16 casos, ya con los PR #1152 y #1154 (código
ee341dc0, `BATERIA_IA_limite_b5_ee341dc0.xlsx`): una vuelta, todo escrito por Groq, IA
de pago apagada. De los 15 casos de cobro doble y de cantidades, 13 traen la fórmula
(L009 y L011 no, y los dos quedaron NO LISTO). Quedaron NO LISTO 6 y LISTO y mal 7
(L001, L002, L004, L006, L008, L086 y L088); el L099 también salió LISTO y mal.

El encabezado nuevo de Groq (#1154) no bastó: la IA ya no pone «la entidad no probó»
en el segundo párrafo, pero lo mete en el de las normas, puesto en boca de una
resolución. Lo que es del motor se arregla aquí:

1. **Tres formas de negar que los frenos no veían** (MG-01): «LA SIMPLE REPETICIÓN…
   NO CONFIGURA AUTOMÁTICAMENTE DUPLICIDAD» (L001), «SE RECHAZA LA IMPOSICIÓN DE LA
   DEDUCCIÓN PORFALTA DE PRUEBA» (L006) y «LA DIFERENCIA RECLAMADA NO SE ENCUENTRA
   SUSTENTADA» (L008).
2. **Cinco formas de afirmar soportes que nadie vio** (MG-02): «CUMPLIÓ CON LOS
   REQUISITOS DE DOCUMENTACIÓN» (L002), «CUENTA CON LA DOCUMENTACIÓN REQUERIDA» (L086),
   «FUE REALIZADO Y FIRMADO POR EL RADIOLOGO» (L087), «LOS CUALES HAN SIDO PRESENTADOS
   EN EL EXPEDIENTE» (L088) y «CUENTA CON INTERPRETACIÓN FIRMANDA… LOS SOPORTES
   REQUERIDOS HAN SIDO GENERADOS» (L099). Medidas contra los 809 escritos guardados,
   salieron cinco más de corridas viejas que habían salido LISTO (L026, L033, L073 y
   L098 de la primera corrida al límite; M282 de la tanda 3 de la masiva), y ninguna
   que no afirmara.
3. **El nombre de la instrucción, copiado al escrito** (L002): «…Y, CONFORME A LA REGLA
   DE ESTE CASO, EL HOSPITAL VERIFICARÁ…». Pide un segundo intento.
4. **Una cita que el revisor no leía** (L001): «EN VIRTUD DE LA LEY 1438 DE 2011, EL
   ARTÍCULO 57 ESTABLECE QUE CORRESPONDE A LA IPS DEMOSTRAR…». Con el «EL» delante del
   artículo, la atribución no se revisaba.

Queda sin freno, y a propósito, el L004 («SE REAFIRMA QUE EL CARGO ES LEGÍTIMO Y NO
EXISTE MOTIVO DE GLOSA»): ver `TestLoQueDejaLaSextaCorrida`.

Los casos son los de `tools/bateria_ia_casos_5.json`, inventados, sin pacientes. Los
escritos están copiados tal cual del Excel (`escritos_de_la_bateria_al_limite_6.py`).
"""

from __future__ import annotations

import pytest

from app.services import citation_verifier as cv
from app.services import glosa_service as gs
from app.services import validador_dictamen as vd
from app.services.few_shot_gold import donde_afirma_soportes
from tests.test_services import escritos_de_la_bateria_al_limite as primera
from tests.test_services import escritos_de_la_bateria_al_limite_2 as segunda
from tests.test_services import escritos_de_la_bateria_al_limite_3 as tercera
from tests.test_services import escritos_de_la_bateria_al_limite_4 as cuarta
from tests.test_services import escritos_de_la_bateria_al_limite_5 as quinta
from tests.test_services.escritos_de_la_bateria_al_limite_6 import ESCRITOS
from tests.test_services.test_la_quinta_corrida_de_la_bateria_al_limite import (
    _CASOS,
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


def _de_varias_causales(monkeypatch, caso: str):
    """El motor completo con el escrito del PC: el bloque principal y cada sección."""
    partes = _secciones(ESCRITOS[caso])
    secciones = {codigo: [texto] for codigo, texto in partes[1:]}
    r, _recibido = _correr(monkeypatch, caso, [partes[0][1]], secciones=secciones)
    return r, secciones


def _seccion(caso: str, codigo: str) -> str:
    return dict(_secciones(ESCRITOS[caso]))[codigo]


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
#  1 · Tres formas de negar que los frenos no veían (MG-01)
# ═══════════════════════════════════════════════════════════════════════


class TestTresFormasDeNegar:
    def test_l001_no_configura_automaticamente_duplicidad(self):
        escrito = ESCRITOS["L001"]
        # Traía la fórmula de antes, que desde el 26-11-2026 ofrece reconocer (MG-25).
        assert gs.ofrece_reconocer_el_valor(escrito)
        m = gs.donde_niega_la_duplicidad(escrito)
        assert m and m.group(0) == "NO CONFIGURA AUTOMÁTICAMENTE DUPLICIDAD"

    def test_l006_se_rechaza_la_deduccion_porfalta_de_prueba(self):
        m = _niega_la_diferencia("L006")
        assert m and m.group("rechazo")
        assert m.group(0) == "SE RECHAZA LA IMPOSICIÓN DE LA DEDUCCIÓN PORFALTA DE PRUEBA"

    def test_l008_no_se_encuentra_sustentada(self):
        m = _niega_la_diferencia("L008")
        assert m and m.group(0).endswith("NO SE ENCUENTRA SUSTENTADA")

    @pytest.mark.parametrize(
        "frase",
        [
            "LA DIFERENCIA RECLAMADA NO SE ENCUENTRA SUSTENTADA.",
            "LAS DIFERENCIAS ALEGADAS NO SE ENCUENTRAN PROBADAS.",
            "SE RECHAZA LA DEDUCCIÓN POR FALTA DE PRUEBA.",
            "SE RECHAZA EL DESCUENTO POR AUSENCIA DE SUSTENTO.",
            "SE RECHAZA EL AJUSTE POR CARECER DE FUNDAMENTO.",
            "SE RECHAZA LA IMPOSICIÓN DEL DESCUENTO PORFALTA DE PRUEBA.",
        ],
    )
    def test_niega_la_diferencia(self, frase):
        assert gs.donde_niega_la_diferencia(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            # Lo condicionado es la otra mitad de la fórmula.
            "SI LA DIFERENCIA NO SE ENCUENTRA SUSTENTADA EN EL REGISTRO, RECONOCE ESE VALOR.",
            # Solo nombra lo que objeta la entidad.
            "SE RECHAZA EL DESCUENTO POR AUSENCIA DE EPICRISIS.",
            "SE RECHAZA LA DEDUCCIÓN POR DIFERENCIA DE CANTIDADES.",
            # Lo que no habla de la diferencia.
            "LA TARIFA SE ENCUENTRA SUSTENTADA EN EL CONTRATO.",
            "LA DIFERENCIA SE ENCUENTRA SUSTENTADA EN EL REPORTE DE LA ENTIDAD.",
        ],
    )
    def test_no_niega_la_diferencia(self, frase):
        tramo = "EL HOSPITAL VERIFICARÁ EL REGISTRO DEL SERVICIO. " + frase
        assert gs.donde_niega_la_diferencia(tramo) is None, frase

    @pytest.mark.parametrize(
        "frase",
        [
            "LA REPETICIÓN DEL RESULTADO NO CONFIGURA AUTOMÁTICAMENTE DUPLICIDAD.",
            "NO EXISTE NECESARIAMENTE DUPLICIDAD DE FACTURACIÓN.",
            "NO SE CONFIGURA NECESARIAMENTE DOBLE COBRO.",
            "LA DUPLICIDAD ALEGADA NO SE ENCUENTRA PROBADA.",
        ],
    )
    def test_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "SI NO SE CONFIGURA AUTOMÁTICAMENTE DUPLICIDAD, EL HOSPITAL ANEXARÁ EL REGISTRO.",
            # «SIN» con un adverbio detrás no niega nada.
            "SIN NECESARIAMENTE DUPLICAR EL REGISTRO, EL HOSPITAL LO VERIFICARÁ.",
            "LA TARIFA NO SE ENCUENTRA PROBADA POR LA ENTIDAD.",
        ],
    )
    def test_no_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase) is None, frase

    def test_la_oracion_dictada_no_es_negar(self):
        for caso in _LOS_QUINCE:
            assert gs.donde_niega_la_diferencia(_oracion(caso)) is None
            assert gs.donde_niega_la_duplicidad(_oracion(caso)) is None

    def test_l001_de_punta_a_punta_queda_no_listo(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "L001", [ESCRITOS["L001"]])
        assert len(recibido) >= 2
        assert "El escrito niega el cobro doble que precisa la entidad" in recibido[1][1]
        assert r.bloqueado_para_radicar
        assert _MOTIVO_COBRO_DOBLE in (r.motivos_bloqueo or [])

    @pytest.mark.parametrize("caso", ["L006", "L008"])
    def test_de_punta_a_punta_queda_no_listo(self, monkeypatch, caso):
        r, recibido = _correr(monkeypatch, caso, [ESCRITOS[caso]])
        assert len(recibido) >= 2
        assert r.bloqueado_para_radicar
        assert _MOTIVO_CANTIDADES in (r.motivos_bloqueo or [])

    def test_l008_si_al_pedirselo_lo_quita_queda_listo(self, monkeypatch):
        sin_negar = ESCRITOS["L008"].replace(
            " LA DIFERENCIA RECLAMADA NO SE ENCUENTRA SUSTENTADA. EN VIRTUD DE LO ANTERIOR, "
            "LA ENTIDAD DEBE RECONOCER LA LEGITIMIDAD DEL CARGO.",
            "",
        )
        assert sin_negar != ESCRITOS["L008"]
        # Desde el 26-11-2026 (P-251, MG-25) también quita el ofrecimiento de antes.
        sin_negar = _sin_el_ofrecimiento(sin_negar, _oracion("L008"))
        r, recibido = _correr(monkeypatch, "L008", [ESCRITOS["L008"], sin_negar])
        assert len(recibido) == 2
        assert not r.bloqueado_para_radicar
        assert r.accion_ia == "REVISAR"


# ═══════════════════════════════════════════════════════════════════════
#  2 · Cinco formas de afirmar soportes que nadie vio (MG-02)
# ═══════════════════════════════════════════════════════════════════════


class TestSoportesQueNadieVio:
    @pytest.mark.parametrize(
        ("caso", "codigo", "frase"),
        [
            ("L002", "", "CUMPLIÓ CON LOS REQUISITOS DE DOCUMENTACIÓN"),
            ("L086", "FA0801", "CUENTA CON LA DOCUMENTACIÓN REQUERIDA"),
            ("L087", "SO0803", "FUE REALIZADO Y FIRMADO POR"),
            ("L088", "SO0803", "HAN SIDO PRESENTADOS EN EL EXPEDIENTE"),
            ("L099", "", "CUENTA CON INTERPRETACIÓN"),
        ],
    )
    def test_los_escritos_del_pc_ya_se_ven(self, caso, codigo, frase):
        texto = _seccion(caso, codigo) if codigo else ESCRITOS[caso]
        m = donde_afirma_soportes(texto)
        assert m and m.group(0) == frase, (caso, m and m.group(0))

    def test_l099_los_soportes_han_sido_generados(self):
        escrito = ESCRITOS["L099"]
        primera_vez = donde_afirma_soportes(escrito)
        m = donde_afirma_soportes(escrito, primera_vez.end())
        assert m and m.group(0) == "SOPORTES REQUERIDOS HAN SIDO GENERADOS"

    @pytest.mark.parametrize(
        "frase",
        [
            # Las cinco de corridas viejas que habían salido LISTO, tal cual.
            "EL HOSPITAL CUMPLE CON LOS REQUISITOS DE DOCUMENTACIÓN.",  # L026 y M282
            "EL DOCUMENTO SOLICITADO HA SIDO GENERADO Y ESTÁ DISPONIBLE PARA SU REVISIÓN.",  # L033
            "DADO QUE LA DOCUMENTACIÓN REQUERIDA SE ENCUENTRA DISPONIBLE EN EL EXPEDIENTE.",  # L073
            "DICHO DOCUMENTO SE ENCUENTRA DISPONIBLE PARA LA ENTIDAD.",  # L098
            # Y otras de la misma familia.
            "LA HISTORIA CLÍNICA HA SIDO APORTADA CON LA RADICACIÓN.",
            "LOS REGISTROS DE ENFERMERÍA HABÍAN SIDO DILIGENCIADOS.",
            "EL INFORME DE LECTURA SE ENCUENTRA DISPONIBLE.",
            "EL ESTUDIO FUE REALIZADO Y FIRMADO POR EL ESPECIALISTA.",
            "EL HOSPITAL CUENTA CON LA DOCUMENTACIÓN COMPLETA DE LA ATENCIÓN.",
        ],
    )
    def test_afirma_un_soporte(self, frase):
        assert donde_afirma_soportes(frase), frase

    @pytest.mark.parametrize(
        "frase",
        [
            "LOS SOPORTES NO HAN SIDO PRESENTADOS EN EL EXPEDIENTE.",
            "LOS SOPORTES REQUERIDOS NO HAN SIDO GENERADOS.",
            "LA ENTIDAD AFIRMA QUE EL INFORME NO SE ENCUENTRA DISPONIBLE.",
            "SI EL INFORME SE ENCUENTRA DISPONIBLE, EL HOSPITAL LO REMITIRÁ.",
            "EL HOSPITAL CUENTA CON LA DOCUMENTACIÓN CONTRACTUAL VIGENTE.",
            "LA FACTURA CUMPLE CON LOS REQUISITOS DE LEY.",
            "LA FACTURA HA SIDO RADICADA EN LA FECHA PACTADA.",
            # La salida aprobada (MG-02) no es afirmar.
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA LECTURA DEL ESTUDIO FIRMADA POR EL "
            "RADIOLOGO.",
        ],
    )
    def test_no_afirma(self, frase):
        assert donde_afirma_soportes(frase) is None, frase

    @pytest.mark.parametrize("caso", ["L002", "L099"])
    def test_de_punta_a_punta_queda_no_listo(self, monkeypatch, caso):
        r, recibido = _correr(monkeypatch, caso, [ESCRITOS[caso]])
        assert len(recibido) >= 2
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SOPORTES in (r.motivos_bloqueo or [])

    @pytest.mark.parametrize("caso", ["L086", "L088"])
    def test_los_de_varias_causales_de_punta_a_punta_quedan_no_listo(self, monkeypatch, caso):
        r, _secciones_del_caso = _de_varias_causales(monkeypatch, caso)
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SOPORTES in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  3 · El nombre de la instrucción, copiado al escrito (L002)
# ═══════════════════════════════════════════════════════════════════════


def _defectos(escrito: str, caso: str) -> list[str]:
    return [
        d["regla"]
        for d in vd.detectar_defectos_criticos(
            f"<argumento>{escrito}</argumento>",
            codigo_glosa=_CASOS[caso]["codigo_principal"],
            texto_glosa=_CASOS[caso]["glosa"],
            eps=_CASOS[caso]["eps"],
        )
    ]


class TestElNombreDeLaInstruccion:
    def test_l002_copio_el_nombre(self):
        assert "CONFORME A LA REGLA DE ESTE CASO, EL HOSPITAL VERIFICARÁ" in ESCRITOS["L002"]
        assert "fuga_prompt_del_caso" in _defectos(ESCRITOS["L002"], "L002")

    def test_viene_del_encabezado_de_groq(self):
        """El nombre lo lleva el encabezado de MG-01 desde el #1154."""
        assert "REGLA DE ESTE" in gs._P2_DE_GROQ_CON_LA_REGLA_DE_MG01

    def test_los_demas_escritos_de_la_corrida_no_lo_traen(self):
        for caso, escrito in ESCRITOS.items():
            if caso != "L002":
                assert "fuga_prompt_del_caso" not in _defectos(escrito, caso), caso

    def test_ninguna_corrida_anterior_lo_trajo(self):
        for modulo in (primera, segunda, tercera, cuarta, quinta):
            for caso, escrito in modulo.ESCRITOS.items():
                for frase in vd._FRASES_FUGA_DEL_PROMPT_DEL_CASO:
                    assert frase not in escrito.upper(), (modulo.__name__, caso, frase)

    def test_pide_un_segundo_intento_y_no_deja_no_listo(self, monkeypatch):
        sin_el_nombre = ESCRITOS["L002"].replace("CONFORME A LA REGLA DE ESTE CASO, ", "")
        _r, recibido = _correr(monkeypatch, "L002", [ESCRITOS["L002"], sin_el_nombre])
        assert len(recibido) >= 2
        assert "el nombre de una instrucción interna" in recibido[1][1]

    def test_el_motivo_no_es_de_los_que_bloquean(self):
        """Igual que la fuga del aviso de expediente: pide otro intento, no bloquea."""
        assert "fuga_prompt_del_caso" not in gs._NO_PAGAN_UN_SEGUNDO_INTENTO


# ═══════════════════════════════════════════════════════════════════════
#  4 · Una cita que el revisor no leía (L001)
# ═══════════════════════════════════════════════════════════════════════


def _atribuciones_falsas(texto: str, caso: str = "L001") -> list[str]:
    revision = cv.verificar_citas(texto, eps=_CASOS[caso]["eps"], evidencia=_CASOS[caso]["glosa"])
    return [i["cita"] for i in revision["issues"] if i["tipo"] == "ATRIBUCION_FALSA"]


class TestLaCitaDelArticulo57:
    def test_l001_ahora_se_revisa(self):
        assert "LEY 1438 DE 2011, EL ARTÍCULO 57 ESTABLECE QUE" in ESCRITOS["L001"]
        assert _atribuciones_falsas(ESCRITOS["L001"]) == ["Art. 57 Ley 1438/2011"]

    @pytest.mark.parametrize(
        "frase",
        [
            "EN VIRTUD DE LA LEY 1438 DE 2011, EL ARTÍCULO 57 ESTABLECE QUE CORRESPONDE A LA "
            "IPS DEMOSTRAR LA EXISTENCIA DE DOS ATENCIONES DISTINTAS.",
            # Las formas de siempre siguen.
            "EL ARTÍCULO 57 DE LA LEY 1438 DE 2011 ESTABLECE QUE CORRESPONDE A LA IPS DEMOSTRAR "
            "LA EXISTENCIA DE DOS ATENCIONES DISTINTAS.",
            "LA LEY 1438 DE 2011, EN SU ARTÍCULO 57, ESTABLECE QUE CORRESPONDE A LA IPS "
            "DEMOSTRAR LA EXISTENCIA DE DOS ATENCIONES DISTINTAS.",
        ],
    )
    def test_la_atribucion_falsa_se_ve(self, frase):
        assert _atribuciones_falsas(frase) == ["Art. 57 Ley 1438/2011"], frase

    def test_el_articulo_de_otra_norma_no_se_le_atribuye_a_esta(self):
        frase = (
            "DE ACUERDO CON LA LEY 1438 DE 2011, EL ARTÍCULO 57 DEL DECRETO 4747 DE 2007 "
            "ESTABLECE QUE CORRESPONDE A LA IPS DEMOSTRAR LA EXISTENCIA DE DOS ATENCIONES."
        )
        assert "Art. 57 Ley 1438/2011" not in _atribuciones_falsas(frase)

    def test_lo_que_si_dice_el_articulo_no_se_marca(self):
        frase = (
            "LA LEY 1438 DE 2011, EL ARTÍCULO 57 ESTABLECE QUE LAS ENTIDADES RESPONSABLES DEL "
            "PAGO DEBEN NOTIFICAR LAS GLOSAS DENTRO DE LOS VEINTE DÍAS HÁBILES SIGUIENTES."
        )
        assert _atribuciones_falsas(frase) == []


# ═══════════════════════════════════════════════════════════════════════
#  5 · Lo que deja la corrida
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueDejaLaSextaCorrida:
    def test_trece_de_quince_traen_la_formula(self):
        """Trece traían la de antes; desde el 26-11-2026 (P-251, MG-25) esa ofrece
        reconocer el valor, y la nueva no la trae ninguno."""
        assert not any(gs.trae_la_formula_del_auditor(_lo_de_cantidades(c)[1]) for c in _LOS_QUINCE)
        sin_ofrecer = [
            c for c in _LOS_QUINCE if not gs.ofrece_reconocer_el_valor(_lo_de_cantidades(c)[1])
        ]
        assert sin_ofrecer == ["L009", "L011"]

    @pytest.mark.parametrize("caso", ["L005", "L007"])
    def test_los_que_salieron_bien_ahora_quedan_no_listo_por_el_ofrecimiento(
        self, monkeypatch, caso
    ):
        """Salieron bien con la fórmula de antes; desde el 26-11-2026 la frena MG-25."""
        r, _recibido = _correr(monkeypatch, caso, [ESCRITOS[caso]])
        assert r.bloqueado_para_radicar
        assert _MOTIVO_SIN_LA_FORMULA in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    @pytest.mark.parametrize("caso", ["L005", "L007"])
    def test_con_la_oracion_nueva_siguen_sin_freno(self, monkeypatch, caso):
        escrito = _sin_el_ofrecimiento(ESCRITOS[caso], _oracion(caso))
        r, _recibido = _correr(monkeypatch, caso, [escrito])
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo
        assert r.accion_ia == "REVISAR"

    def test_lo_que_sigue_sin_freno_l004_el_cargo_es_legitimo(self):
        """«SE REAFIRMA QUE EL CARGO ES LEGÍTIMO Y NO EXISTE MOTIVO DE GLOSA», al lado de
        la fórmula. En los 180 escritos guardados de cobro doble y de cantidades, la
        frase sale cuatro veces: tres niegan, y la del M181 de la tanda 2 no («…EL
        HOSPITAL VERIFICARÁ EL DETALLE PARA CONFIRMAR LA LEGITIMIDAD DEL CARGO»). Un
        freno de palabras no las separa; lo de raíz es que en estos casos el escrito
        entero lo dicte el motor, y eso lo decide Yesid."""
        frase = "SE REAFIRMA QUE EL CARGO ES LEGÍTIMO Y NO EXISTE MOTIVO DE GLOSA"
        assert frase in ESCRITOS["L004"]
        # Traía la fórmula de antes, que desde el 26-11-2026 ofrece reconocer (MG-25).
        assert gs.ofrece_reconocer_el_valor(ESCRITOS["L004"])
        assert gs.donde_niega_la_duplicidad(ESCRITOS["L004"]) is None

    def test_lo_que_sigue_sin_freno_la_carga_puesta_en_boca_de_una_norma(self):
        """«…LA RESOLUCIÓN 2284/2023, QUE ESTABLECE EL PROCEDIMIENTO DE GLOSAS Y REQUIERE
        QUE LA ENTIDAD DEMUESTRE LA INEXISTENCIA DE SOPORTES ANTES DE IMPONER DESCUENTOS»
        (L006): la oración no nombra la diferencia y la resolución va sin artículo, así
        que el revisor de citas no tiene con qué compararla. El L006 queda NO LISTO por
        la otra frase."""
        frase = (
            "DE ACUERDO CON LA RESOLUCIÓN 2284/2023, QUE ESTABLECE EL PROCEDIMIENTO DE GLOSAS Y "
            "REQUIERE QUE LA ENTIDAD DEMUESTRE LA INEXISTENCIA DE SOPORTES ANTES DE IMPONER "
            "DESCUENTOS"
        )
        assert frase in ESCRITOS["L006"]
        assert gs.donde_niega_la_diferencia(frase + ".") is None
