"""Lo que mostró la batería 9c39ebc3 (13-10-2026) en las citas.

N19-1 (NUEVA EPS, FA0101, estancia de 5 días con egreso al tercero) salió NO
LISTO por «un hallazgo GRAVE en la revisión de citas»: una cita del art. 168
de la Ley 100 que se apartaba del texto de la norma. Pero el escrito entregado
ya no tenía esa cita. Decía:

    «…PARA CONFIRMAR DICHA DIFERENCIA. LAS REGLAS GENERALES DEL SISTEMA
     GENERAL DE SEGURIDAD SOCIAL EN SALUD. ADEMÁS, LA RESOLUCIÓN 2284…»

Dos defectos del motor, uno encima del otro:

1. (CIT-1) La revisión de citas corre antes de la red final del art. 168 y no
   se repetía. La red quitó la cita, y el sello seguía hablando de ella.
2. (CIT-5, BB-13) La red del art. 168 cambió «EL ARTÍCULO 168 DE LA LEY 100 DE
   1993 ESTABLECE QUE «LA ATENCIÓN INICIAL DE URGENCIAS…»» por la frase general,
   y la oración se quedó sin verbo. Con el orden al revés («LA LEY 100/1993,
   ARTÍCULO 168, DISPONE: «…»», N19-3 de la batería anterior) ni siquiera
   reconocía la cita y quedaba «…ARTÍCULO 168, DISPONE.».

Además:

3. (CIT-6) El segundo intento le dijo a la IA que el texto «no está en ninguna
   norma», cuando empezaba con el texto literal del art. 168 que el mismo motor
   le dio, y no le dijo dónde se apartaba.
4. (CIT-11, BA-02, BB-9, CIT-10) El revisor de atribuciones no veía «PROHÍBE»,
   «REGLAMENTA», «REGULA», «LOS TRÁMITES», «EN GLOSAS» ni «CARGA PROBATORIA».
   N19-3 le atribuyó al art. 22 del Decreto 4747 lo que dice el 21, y N18-2 le
   atribuyó al art. 57 de la Ley 1438 la carga de la prueba, sin ningún aviso.

Lo que NO se cambia aquí: qué cuenta como glosa de urgencias para la red del
art. 168 (decisión del 24-09: «la red del art. 168 no cambia» en su criterio).

Los escritos son de la batería: casos inventados, sin pacientes.
"""

from __future__ import annotations

import asyncio

import pytest

from app.services.glosa_service import _neutralizar_art_168_fuera_de_contexto

FRASE_GENERAL = "LAS REGLAS GENERALES DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD"

GLOSA_N19 = (
    "FA0101 - Estancia u observación de urgencias: el cargo relacionado en los soportes presenta "
    "diferencia con las cantidades facturadas - SE FACTURAN 5 DIAS DE INTERNACION Y LA EPICRISIS "
    "REGISTRA EGRESO AL TERCER DIA - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 572.000"
)
# Una glosa que sí es de urgencias para la red (control).
GLOSA_DE_URGENCIA = "CL0101 - ESTANCIA NO PERTINENTE. PACIENTE INGRESA POR URGENCIA, TRIAGE II."

# N19-1 tal como lo entregó la batería, partido en la oración rota.
ANTES_N19_1 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 POR CONCEPTO DE ESTANCIA U OBSERVACIÓN DE URGENCIAS, YA "
    "QUE LA ENTIDAD PAGADORA NUEVA EPS OBJETA EL MONTO DE $ 572.000 RESPECTO DEL SERVICIO DE "
    "INTERNACIÓN GENERAL FACTURADO CON CUPS 129A02. SEGÚN LA EPS SE FACTURARON CINCO DÍAS DE "
    "INTERNACIÓN Y SE ALEGÓ EGRESO AL TERCER DÍA, PERO EL HUS NO DISPONE DEL DOCUMENTO "
    "REQUERIDO PARA CONFIRMAR DICHA DIFERENCIA. "
)
DESPUES_N19_1 = (
    "ADEMÁS, LA RESOLUCIÓN 2284 DE 2023, ARTÍCULO 5, INDICA QUE LAS ENTIDADES RESPONSABLES DE "
    "PAGO NO PUEDEN EXIGIR AUDITORÍA PREVIA NI PROCESOS DE VALIDACIÓN ANTES DE RADICAR LA "
    "FACTURA DE VENTA EN SALUD. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
ESCRITO_N19_1_ENTREGADO = ANTES_N19_1 + FRASE_GENERAL + ". " + DESPUES_N19_1
# El texto literal del art. 168 que el motor le da a la IA (el comienzo).
LITERAL_168 = (
    "LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA EN FORMA OBLIGATORIA POR TODAS LAS "
    "ENTIDADES PÚBLICAS Y PRIVADAS QUE PRESTEN SERVICIOS DE SALUD, A TODAS LAS PERSONAS, "
    "INDEPENDIENTEMENTE DE LA CAPACIDAD DE PAGO. SU PRESTACIÓN NO REQUIERE CONTRATO NI ORDEN "
    "PREVIA"
)
# La cita reconstruida (CIT-1): empieza literal y al final cambia quién paga.
CITA_QUE_SE_APARTA = (
    f"{LITERAL_168}. EL COSTO DE ESTOS SERVICIOS SERÁ PAGADO POR LA EPS A LA CUAL ESTÉ "
    "AFILIADO EL USUARIO"
)
ORACION_168_QUE_SE_APARTA = (
    f"EL ARTÍCULO 168 DE LA LEY 100 DE 1993 ESTABLECE QUE «{CITA_QUE_SE_APARTA}». "
)
ORACION_168_FIEL = f"EL ARTÍCULO 168 DE LA LEY 100 DE 1993 ESTABLECE QUE «{LITERAL_168}». "
ESCRITO_N19_1_DE_LA_IA = ANTES_N19_1 + ORACION_168_QUE_SE_APARTA + DESPUES_N19_1


def _red(texto: str, glosa: str = GLOSA_N19) -> str:
    return _neutralizar_art_168_fuera_de_contexto(texto, texto_glosa=glosa)


# ── 1. La red del art. 168 no deja oraciones rotas (CIT-5, BB-13) ────────
class TestLaRedDelArt168NoDejaLaOracionSinVerbo:
    def test_n19_1_la_oracion_de_la_cita_se_va_entera(self):
        salida = _red(f"<p>{ESCRITO_N19_1_DE_LA_IA}</p>")
        assert FRASE_GENERAL not in salida, salida
        assert "DICHA DIFERENCIA. ADEMÁS, LA RESOLUCIÓN 2284 DE 2023" in salida, salida
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA." in salida

    def test_la_cita_sin_verbo_que_abre_la_oracion_tambien(self):
        salida = _red(
            f"<p>{ANTES_N19_1}EL ARTÍCULO 168 DE LA LEY 100 DE 1993: «{LITERAL_168}». "
            f"{DESPUES_N19_1}</p>"
        )
        assert FRASE_GENERAL not in salida, salida
        assert "DICHA DIFERENCIA. ADEMÁS, LA RESOLUCIÓN 2284" in salida, salida

    def test_al_reves_ley_100_barra_1993_articulo_168_dispone(self):
        """N19-3 de la batería b941: quedaba «…LA LEY 100/1993, ARTÍCULO 168, DISPONE.»."""
        salida = _red(
            "<p>(III) SE CONFIGURA UN VICIO DE INMOTIVACIÓN. EN APLICACIÓN DEL PRINCIPIO PACTA "
            "SUNT SERVANDA, LA LEY 100/1993, ARTÍCULO 168, DISPONE: «LA ATENCIÓN INICIAL DE "
            "URGENCIAS DEBE SER PRESTADA EN FORMA OBLIGATORIA POR TODAS LAS ENTIDADES PÚBLICAS Y "
            "PRIVADAS». ADEMÁS, LA RESOLUCIÓN 2284/2023 EXIGE MOTIVAR LA GLOSA. SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA.</p>"
        )
        assert "168" not in salida and "DISPONE." not in salida, salida
        assert "ATENCIÓN INICIAL" not in salida, salida
        assert "VICIO DE INMOTIVACIÓN. ADEMÁS, LA RESOLUCIÓN 2284/2023" in salida, salida

    def test_al_reves_ley_100_de_1993_articulo_168(self):
        salida = _red(
            f"<p>{ANTES_N19_1}LA LEY 100 DE 1993, ARTÍCULO 168, ESTABLECE QUE «{LITERAL_168}». "
            f"{DESPUES_N19_1}</p>"
        )
        assert "168" not in salida and "ESTABLECE QUE." not in salida, salida
        assert "DICHA DIFERENCIA. ADEMÁS, LA RESOLUCIÓN 2284" in salida, salida

    def test_sin_comillas_no_queda_el_verbo_colgando(self):
        """Antes: «LAS REGLAS GENERALES… ESTABLECE QUE  ADEMÁS» (sin punto)."""
        salida = _red(
            f"<p>{ANTES_N19_1}EL ARTÍCULO 168 DE LA LEY 100 DE 1993 ESTABLECE QUE LA ATENCIÓN "
            "INICIAL DE URGENCIAS DEBE SER PRESTADA EN FORMA OBLIGATORIA POR TODAS LAS "
            f"ENTIDADES. {DESPUES_N19_1}</p>"
        )
        assert "ESTABLECE QUE" not in salida and FRASE_GENERAL not in salida, salida
        assert "DICHA DIFERENCIA. ADEMÁS, LA RESOLUCIÓN 2284" in salida, salida

    def test_con_el_punto_adentro_de_las_comillas(self):
        salida = _red(
            f"<p>{ANTES_N19_1}EL ARTÍCULO 168 DE LA LEY 100 DE 1993 ESTABLECE QUE "
            f"«{LITERAL_168}.» {DESPUES_N19_1}</p>"
        )
        assert FRASE_GENERAL not in salida, salida
        assert "DICHA DIFERENCIA. ADEMÁS, LA RESOLUCIÓN 2284" in salida, salida

    def test_una_abreviatura_no_corta_la_oracion(self):
        """«RES. 2284» y «ART. 5» no son fin de oración: no queda «SEGÚN LA RES.» suelto."""
        salida = _red(
            "<p>NO HAY SOPORTE. SEGÚN LA RES. 2284 Y EL ART. 5, EL ARTÍCULO 168 DE LA LEY 100 DE "
            f"1993 DISPONE «{LITERAL_168}». {DESPUES_N19_1}</p>"
        )
        assert "SEGÚN LA RES." not in salida and FRASE_GENERAL not in salida, salida
        assert "NO HAY SOPORTE. ADEMÁS, LA RESOLUCIÓN 2284" in salida, salida

    # ── controles ──
    @pytest.mark.parametrize("comilla", ["»", '"', "”"])
    def test_la_comilla_que_cierra_la_cita_anterior_se_queda(self, comilla):
        abre = {"»": "«", '"': '"', "”": "“"}[comilla]
        anterior = (
            f"EL CÓDIGO CIVIL DISPONE: {abre}LOS CONTRATOS DEBEN EJECUTARSE DE BUENA FE.{comilla}"
        )
        salida = _red(
            f"<p>{anterior} EL ARTÍCULO 168 DE LA LEY 100 DE 1993 DISPONE «{LITERAL_168}». "
            f"{DESPUES_N19_1}</p>"
        )
        assert f"<p>{anterior} ADEMÁS, LA RESOLUCIÓN 2284" in salida, salida
        assert "168" not in salida

    def test_la_peticion_en_la_misma_oracion_nunca_se_va(self):
        """Lección del 24-09: cortar hasta el punto se llevaba la petición."""
        salida = _red(
            "<p>ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA, PUES EL "
            f"ARTÍCULO 168 DE LA LEY 100 DE 1993 DISPONE «{LITERAL_168}».</p>"
        )
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" in salida, salida
        assert "ATENCIÓN INICIAL" not in salida

    def test_si_la_oracion_tiene_su_propio_verbo_se_queda(self):
        """«QUE ESTABLECE» es una aclaración: la oración ya tenía verbo («DEBE PAGAR»)."""
        salida = _red(
            "<p>LA EPS DEBE PAGAR EL SERVICIO, DE ACUERDO CON EL ARTÍCULO 168 DE LA LEY 100 DE "
            f"1993, QUE ESTABLECE QUE «{LITERAL_168}». {DESPUES_N19_1}</p>"
        )
        assert f"LA EPS DEBE PAGAR EL SERVICIO, DE ACUERDO CON {FRASE_GENERAL}." in salida, salida
        assert "ATENCIÓN INICIAL" not in salida

    def test_la_cita_dentro_de_un_complemento_se_queda_con_la_frase_general(self):
        salida = _red(
            "<p>EN VIRTUD DE LO DISPUESTO EN EL ARTÍCULO 168 DE LA LEY 100 DE 1993: "
            f"«{LITERAL_168}». {DESPUES_N19_1}</p>"
        )
        assert f"EN VIRTUD DE LO DISPUESTO EN {FRASE_GENERAL}. ADEMÁS" in salida, salida

    def test_en_una_glosa_de_urgencia_el_orden_al_reves_no_se_toca(self):
        texto = f"<p>LA LEY 100/1993, ARTÍCULO 168, DISPONE: «{LITERAL_168}». {DESPUES_N19_1}</p>"
        assert _red(texto, GLOSA_DE_URGENCIA) == texto

    def test_otro_articulo_de_la_ley_100_no_se_confunde(self):
        texto = (
            "<p>LA LEY 100 DE 1993, ARTÍCULO 177, DEFINE A LAS EPS. LA LEY 100 DE 1993, "
            f"ARTÍCULO 1680, NO EXISTE. {DESPUES_N19_1}</p>"
        )
        assert _red(texto) == texto


# ── 2. El sello habla del texto final (CIT-1) ────────────────────────────
class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


def _motor(monkeypatch, respuestas: list[str], **parches):
    """El motor completo con la IA falsa. Devuelve (resultado, prompts de usuario)."""
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    for nombre, valor in parches.items():
        monkeypatch.setattr(gs, nombre, valor)
    recibido: list[str] = []
    pendientes = list(respuestas)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        recibido.append(user)
        escrito = pendientes.pop(0) if len(pendientes) > 1 else pendientes[0]
        return (
            f"<paciente>N/A</paciente><accion>REVISAR</accion><argumento>{escrito}</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps="NUEVA EPS",
        etapa="INICIAL",
        tabla_excel=GLOSA_N19,
        valor_aceptado="0",
        numero_factura="HUS9951901000",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, recibido


def _graves(r) -> list[tuple[str, str]]:
    return [
        (str(i.get("tipo")), str(i.get("cita")))
        for i in ((r.verificacion_citas or {}).get("issues") or [])
        if str(i.get("severidad", "")).upper() == "ALTA"
    ]


def _argumento(r) -> str:
    from app.services.glosa_service import _sin_la_voz_del_motor

    return _sin_la_voz_del_motor(r.dictamen or "")


def _escrito(r) -> str:
    """Solo la argumentación, como la lee la batería (`tools/probar_ia.py`)."""
    import sys
    from pathlib import Path

    herramientas = str(Path(__file__).resolve().parents[2] / "tools")
    if herramientas not in sys.path:
        sys.path.insert(0, herramientas)
    from probar_ia import argumento_de

    return argumento_de(r.dictamen or "")[0]


class TestElSelloHablaDelTextoFinal:
    def test_n19_1_sin_el_no_listo_de_una_cita_que_ya_no_esta(self, monkeypatch):
        r, _ = _motor(monkeypatch, [ESCRITO_N19_1_DE_LA_IA])
        texto = _argumento(r)
        assert "ATENCIÓN INICIAL" not in texto.upper() and "168" not in texto
        assert not any("GRAVE" in m for m in (r.motivos_bloqueo or [])), r.motivos_bloqueo
        assert not any("ATENCIÓN INICIAL" in c for _t, c in _graves(r)), _graves(r)
        # Y sin la oración rota que dejaba la red.
        assert f"{FRASE_GENERAL}." not in texto
        assert "DICHA DIFERENCIA. ADEMÁS, LA RESOLUCIÓN 2284 DE 2023" in texto

    def test_el_mismo_escrito_final_da_la_misma_confianza(self, monkeypatch):
        """Con la cita fiel o con la que se aparta, la red deja el mismo escrito:
        la confianza y el porcentaje no pueden castigar una cita que ya no está.
        (Antes: 0,23 y 33 % con la que se aparta, contra 0,43 y 53 % con la fiel.)"""
        r_aparta, _ = _motor(monkeypatch, [ESCRITO_N19_1_DE_LA_IA])
        r_fiel, _ = _motor(monkeypatch, [ANTES_N19_1 + ORACION_168_FIEL + DESPUES_N19_1])
        assert _escrito(r_aparta) == _escrito(r_fiel)
        assert r_aparta.confianza["score"] == r_fiel.confianza["score"]
        assert r_aparta.score == r_fiel.score

    def test_lo_ultimo_que_se_le_hace_al_texto_tambien_se_revisa(self, monkeypatch):
        """Si el último retoque (la comilla sin pareja) se lleva una cita, el
        sello ya no puede hablar de ella. Se simula con una cita falsa que el
        retoque quita: sin la revisión del final, el NO LISTO se quedaba."""
        import app.services.glosa_service as gs

        falsa = (
            "LA RESOLUCIÓN 2284 DE 2023 DISPONE: «LA HISTORIA CLÍNICA CONSTITUYE DOCUMENTO DE "
            "PLENA PRUEBA MÉDICO-LEGAL EN TODA ESTANCIA HOSPITALARIA». "
        )
        original = gs._quitar_comillas_sin_cerrar

        def _retoque(texto: str) -> str:
            return original(texto).replace(falsa, "")

        r, _ = _motor(
            monkeypatch,
            [ANTES_N19_1 + falsa + DESPUES_N19_1],
            _quitar_comillas_sin_cerrar=_retoque,
        )
        assert "PLENA PRUEBA" not in _argumento(r)
        assert not any("PLENA PRUEBA" in c for _t, c in _graves(r)), _graves(r)
        assert not any("GRAVE" in m for m in (r.motivos_bloqueo or [])), r.motivos_bloqueo

    def test_el_aviso_del_auditor_de_la_entidad_no_se_revisa_como_escrito(self, monkeypatch):
        """El aviso «⚠ ANTES DE RADICAR, LÉALO COMO EL AUDITOR DE LA ENTIDAD» se
        pega después de la última revisión y trae viñetas («…la historia clínica
        registra algo…»). Al repetir la revisión sobre el texto final, el revisor
        las tomaba por el escrito y marcaba «afirmación sin soporte»: el caso B01
        de `test_los_datos_que_faltan_no_son_no_listo` salía NO LISTO."""
        r, _ = _motor(monkeypatch, [ANTES_N19_1 + ORACION_168_FIEL + DESPUES_N19_1])
        assert "LÉALO COMO EL AUDITOR DE LA ENTIDAD" in (r.dictamen or "")
        assert not any(t == "AFIRMACION_SIN_SOPORTE" for t, _c in _graves(r)), _graves(r)

    def test_la_cita_falsa_que_se_queda_sigue_dejando_no_listo(self, monkeypatch):
        """El control: si la cita falsa sigue en el escrito, sigue el NO LISTO."""
        falsa = (
            "LA RESOLUCIÓN 2284 DE 2023 DISPONE: «LA HISTORIA CLÍNICA CONSTITUYE DOCUMENTO DE "
            "PLENA PRUEBA MÉDICO-LEGAL EN TODA ESTANCIA HOSPITALARIA». "
        )
        r, _ = _motor(monkeypatch, [ANTES_N19_1 + falsa + DESPUES_N19_1])
        assert "PLENA PRUEBA" in _argumento(r)
        assert any("PLENA PRUEBA" in c for _t, c in _graves(r)), _graves(r)
        assert r.bloqueado_para_radicar
        assert any("GRAVE" in m for m in (r.motivos_bloqueo or []))


class TestLasVinetasDeUnAvisoSonDelAviso:
    """`_sin_la_voz_del_motor` quita el aviso en texto plano con sus viñetas."""

    ESCRITO = (
        "<div>ESE HUS NO ACEPTA LA GLOSA SO0101. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</div>"
    )
    AVISO = (
        "\n\n⚠ ANTES DE RADICAR, LÉALO COMO EL AUDITOR DE LA ENTIDAD. La revisión automática "
        "de citas no encontró nada. Estos son los flancos por los que la entidad lo tumbaría:\n"
        "   · afirmar lo que no se probó: Pido el soporte. Si el dictamen dice que la historia "
        "clínica registra algo y la historia no vino, esa afirmación no existe para mí.\n"
        "   · no contestó la causal que puse: Yo glosé por SO0101."
    )

    def _limpio(self, texto: str) -> str:
        from app.services.glosa_service import _sin_la_voz_del_motor

        return _sin_la_voz_del_motor(texto)

    def test_las_vinetas_se_van_con_el_aviso(self):
        limpio = self._limpio(self.ESCRITO + self.AVISO)
        assert "historia clínica registra" not in limpio
        assert "Yo glosé" not in limpio
        assert self.ESCRITO in limpio

    def test_lo_que_viene_pegado_a_la_ultima_vineta_se_queda(self):
        limpio = self._limpio(self.ESCRITO + self.AVISO + "<div>OTRA SECCIÓN DEL ESCRITO.</div>")
        assert "<div>OTRA SECCIÓN DEL ESCRITO.</div>" in limpio
        assert "Yo glosé" not in limpio

    def test_las_vinetas_del_escrito_sin_aviso_encima_se_quedan(self):
        texto = "<div>ESE HUS NO ACEPTA LA GLOSA:\n   · PRIMERO, X.\n   · SEGUNDO, Y.</div>"
        assert self._limpio(texto) == texto


# ── 3. El segundo intento dice dónde se aparta la cita (CIT-6) ───────────
def _defectos(argumento: str, evidencia: str = GLOSA_N19) -> list[dict]:
    from app.services.validador_dictamen import defectos_de_la_revision_de_citas

    return defectos_de_la_revision_de_citas(
        f"<paciente>N/A</paciente><argumento>{argumento}</argumento>",
        eps="NUEVA EPS",
        evidencia=evidencia,
        documentos_recibidos=set(),
    )


class TestElSegundoIntentoDiceDondeSeAparta:
    def _de_la_cita(self) -> dict:
        defectos = [
            d
            for d in _defectos(ESCRITO_N19_1_DE_LA_IA)
            if d["regla"] == "revision_de_citas_cita_literal_falsa"
        ]
        assert len(defectos) == 1, defectos
        return defectos[0]

    def test_no_dice_que_no_es_de_ninguna_norma(self):
        d = self._de_la_cita()
        assert "no está en ninguna norma" not in d["mensaje"]
        assert "no es de la norma" not in d["sugerencia"]

    def test_la_ia_ve_la_parte_que_se_aparta(self):
        """La cita del aviso va cortada a 140 letras: lo que se aparta está al final."""
        d = self._de_la_cita()
        assert "SERÁ PAGADO POR" in d["mensaje"], d["mensaje"]
        assert "FONDO DE SOLIDARIDAD" in d["mensaje"], d["mensaje"]

    def test_pide_copiar_exacto_del_bloque_literal_o_quitar_las_comillas(self):
        d = self._de_la_cita()
        assert "NORMATIVA CON TEXTO LITERAL" in d["sugerencia"]
        assert "quita las comillas" in d["sugerencia"].lower()

    def test_la_cita_inventada_sigue_con_el_mensaje_de_siempre(self):
        """Control: un texto que no es de ninguna norma se sigue mandando a quitar."""
        (d,) = _defectos(
            ANTES_N19_1 + "LA LEY 1751 DE 2015, ARTÍCULO 6, DISPONE: «EL DERECHO A LA SALUD ES "
            "INTEGRAL Y SE GARANTIZA SU ACCESO SIN DISCRIMINACIÓN». " + DESPUES_N19_1
        )
        assert "ni entre comillas ni sin ellas" in d["sugerencia"]
        assert "SIN DISCRIMINACIÓN" in d["mensaje"]


# ── 4. El revisor de atribuciones ve los verbos que le faltaban ──────────
def _atribuciones(texto: str) -> list[dict]:
    from app.services.citation_verifier import verificar_citas

    return [
        i
        for i in verificar_citas(texto, eps="NUEVA EPS", evidencia="").get("issues") or []
        if i.get("tipo") == "ATRIBUCION_FALSA"
    ]


@pytest.mark.parametrize(
    "caso, frase, cita, tema",
    [
        (
            "N19-3 (CIT-11): el 22 no es el de los soportes adicionales, es el 21",
            "DE ACUERDO CON EL DECRETO 4747 DE 2007 ARTÍCULO 22, QUE PROHÍBE A LAS ENTIDADES "
            "EXIGIR SOPORTES ADICIONALES NO PREVISTOS EN EL MANUAL ÚNICO, ASÍ COMO CON LA LEY "
            "1438 DE 2011 ARTÍCULO 57, QUE REGULA EL TRÁMITE DE GLOSAS, EL HOSPITAL PONE A "
            "DISPOSICIÓN LA FACTURA.",
            "Art. 22 Decreto 4747/2007",
            "soportes o documentos adicionales",
        ),
        (
            "N18-2 (CIT-10): el 57 no reparte la carga de la prueba",
            "Y EN APLICACIÓN DEL ARTÍCULO 57 DE LA LEY 1438 DE 2011, QUE REGULA EL TRÁMITE DE "
            "GLOSAS Y LA CARGA PROBATORIA, SE REQUIERE A LA EPS QUE DETALLE EL SOPORTE.",
            "Art. 57 Ley 1438/2011",
            "la carga de la prueba",
        ),
        (
            "N08-3 (BA-02): el art. 5 de la Res. 2284 es de la auditoría previa",
            "Y EL ARTÍCULO 5 DE LA RESOLUCIÓN 2284 DE 2023 PROHÍBE A LA ENTIDAD EXIGIR "
            "DOCUMENTOS ADICIONALES NO PREVISTOS EN EL MANUAL.",
            "Art. 5 Resolución 2284/2023",
            "soportes o documentos adicionales",
        ),
        (
            "N08-2 (BA-02): el 56 es de pagos, el de glosas es el 57",
            "ASÍ COMO LO DISPONE LA LEY 1438 DE 2011, ARTÍCULO 56, QUE REGLAMENTA LOS TRÁMITES "
            "DE GLOSA.",
            "Art. 56 Ley 1438/2011",
            "el trámite de las glosas",
        ),
        (
            "N12-1 (BA-02): «EN GLOSAS»",
            "EN VIRTUD DE LA LEY 1438/2011 ART. 56, QUE ESTABLECE LOS PLAZOS Y LA IMPOSIBILIDAD "
            "DE EXIGIR AUTORIZACIÓN PREVIA EN GLOSAS, Y DE LA RESOLUCIÓN 2284/2023.",
            "Art. 56 Ley 1438/2011",
            "el trámite de las glosas",
        ),
        (
            "N13-2 (BA-02): «REGLAMENTA»",
            "LA LEY 1438/2011, ARTÍCULO 56, REGLAMENTA EL TRÁMITE DE GLOSAS Y LA CARGA PROBATORIA.",
            "Art. 56 Ley 1438/2011",
            "el trámite de las glosas",
        ),
    ],
)
def test_la_atribucion_falsa_se_ve(caso, frase, cita, tema):
    avisos = _atribuciones(frase)
    assert any(a["cita"] == cita and tema in a["detalle"] for a in avisos), (caso, avisos)
    assert all(a["severidad"] == "ALTA" for a in avisos)


@pytest.mark.parametrize(
    "frase",
    [
        # N09-2: el 57 sí trata de glosas; marcarlo sería acusar en falso.
        "EN VIRTUD DE LO DISPUESTO POR LA LEY 1438 DE 2011 EN SUS ARTÍCULOS 56 Y 57, QUE "
        "ESTABLECEN LOS PLAZOS Y PROCEDIMIENTOS PARA LA RESPUESTA A GLOSAS.",
        # El 21 sí es el de los soportes adicionales.
        "EL DECRETO 4747 DE 2007, ARTÍCULO 21, PROHÍBE EXIGIR SOPORTES ADICIONALES A LOS "
        "DEFINIDOS POR EL MINISTERIO.",
        # El 57 sí regula el trámite de las glosas.
        "LA LEY 1438 DE 2011, ARTÍCULO 57, REGULA EL TRÁMITE DE LAS GLOSAS.",
        "LA LEY 1438 DE 2011 ARTÍCULO 57, QUE REGULA LOS TRÁMITES EN GLOSAS.",
        # «PROHÍBE» sin artículo no se revisa (N01 a N03 de la batería).
        "LA LEY 1751 DE 2015 GARANTIZA LA INTEGRALIDAD DEL DERECHO FUNDAMENTAL A LA SALUD Y "
        "PROHÍBE FRAGMENTAR LA ATENCIÓN POR RAZONES DE COBERTURA.",
    ],
)
def test_lo_que_si_es_del_articulo_no_se_marca(frase):
    assert _atribuciones(frase) == []
