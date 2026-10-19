"""El art. 168 se le entrega a la IA solo si viene al caso.

24-09-2026, AU0602 de la factura HUS0000538275 (Dispensario, cirugía
programada). En el GL-4637 y otra vez en el GL-4640 el escrito salió con el
texto del art. 168 de la Ley 100 —el de la atención inicial de URGENCIAS—
atribuido a «las reglas generales del sistema». La IA lo recibía del propio
motor: como norma PRIMARIA de toda glosa AU, con su texto literal y en el aviso
de glosa multi-concepto. La red del art. 168 cambiaba la cita y dejaba el
texto.

Un primer arreglo (no llegó al hospital) usaba la regla de urgencias de esa
red, y la revisión corta lo tumbó: esa regla no reconoce «URGENCIAS» en plural,
y a «el paciente ingresó por urgencias» le habría dicho a la IA que no citara
el artículo. Yesid decidió: no empujarlo solo cuando la glosa no nombra
urgencias en ninguna forma ni reclama la FALTA de autorización —como el AU0601
y el AU0602, que discuten la diferencia con lo autorizado—. No se prohíbe
nada, la red no cambia y la glosa «sin autorización previa» sigue igual
(test_material_del_prompt_por_tema.py, OT-007, intacta).

13-10-2026 — LA DECISIÓN CAMBIÓ: UNA SOLA REGLA (batería 9c39ebc3, CIT-3 y
CIT-4). Lo de arriba («la red no reconoce URGENCIAS en plural» y «la red no
cambia») ya no rige. Yesid, textual: «Una sola regla — Cuenta lo que escribe la
entidad, en singular o plural, y no el nombre de la causal copiado del Manual.
El prompt y la red deciden igual.» Ahora la red usa `el_art_168_viene_al_caso`
y reconoce el plural. Dos cambios en estas pruebas, ninguna borrada:

- «sin autorización previa» SIN nombrar la urgencia (SIN_AUTORIZACION) ya no
  recibe el artículo. El 24-09 se ofrecía, pero la red lo quitaba igual, así que
  el escrito final no lo traía. Con una sola regla, lo más prudente es no
  ofrecerlo y que la red lo siga quitando: el papel queda como antes. Si Yesid
  dice que en esas sí se cite, se cambia la regla y la red también lo dejará.
  Las pruebas que lo pedían ahora exigen lo contrario, con la fecha.
- La prueba de que «lo que la red deja, el prompt lo ofrece» mira ahora las dos
  direcciones: lo que se ofrece es lo que la red deja.
"""

from __future__ import annotations

import pytest

from app.services.glosa_ia_prompts import build_user_prompt, el_art_168_viene_al_caso
from app.services.multi_agente import agente_juridico, orquestar_dictamen

# Los renglones reales, como llegan al motor (en mayúsculas).
AU0601 = (
    "AU0601 - EL NÚMERO DE DISPOSITIVOS MÉDICOS QUE VIENEN RELACIONADOS EN LA FACTURA DE VENTA "
    "EN SALUD PRESENTA DIFERENCIA CON LO AUTORIZADO, SIN LA DEBIDA JUSTIFICACIÓN - CUPS FMQ943 "
    "- DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230 - VALOR OBJETADO: $ 804.000 - "
    "DRENAJE DE SILICONA NO SIEMPRE ES OBLIGATORIO NI RUTINARIO EN CIRUGÍAS PRIMARIAS SIMPLES"
)
AU0602 = (
    "AU0602 - LOS DISPOSITIVOS MÉDICOS QUE VIENEN RELACIONADOS O JUSTIFICADOS EN LOS SOPORTES "
    "DE LA FACTURA DE VENTA EN SALUD NO CORRESPONDEN A LOS AUTORIZADOS, SIN LA DEBIDA "
    "JUSTIFICACIÓN - CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF "
    "PDP683G - VALOR OBJETADO: $ 85.000 - POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES "
    "DEL PROCEDIMIENTO LA SUTURA"
)
# El caso del juego dorado con que la revisión tumbó el primer arreglo.
URGENCIAS_EN_PLURAL = (
    "AU0102 - Procedimiento realizado SIN AUTORIZACION previa de la EPS. El paciente ingreso por "
    "urgencias con cuadro de abdomen agudo. Valor objetado $12.900.000."
)
SOLO_URGENCIAS = "AU0201 - PACIENTE ATENDIDO EN SALA DE URGENCIAS, FACTURA CON DIFERENCIAS."
SIN_AUTORIZACION = "AU0101 - Servicio prestado SIN AUTORIZACION previa de la EPS."
TARIFA = "TA0801 - Tarifa superior a la pactada. SOAT UVB vigente menos 5% segun el Anexo 3."
TEXTO_DEL_168 = "La atención inicial de urgencias debe ser prestada"


def _prompt(texto: str, codigo: str, eps: str = "DISPENSARIO MEDICO") -> str:
    return build_user_prompt(texto_glosa=texto, contexto_pdf="", codigo=codigo, eps=eps)


class TestLaRegla:
    # 13-10-2026: SIN_AUTORIZACION pasó de «viene» a «no viene» (una sola
    # regla con la red; ver el docstring del archivo).
    @pytest.mark.parametrize("fila", [AU0601, AU0602, TARIFA, SIN_AUTORIZACION])
    def test_no_viene_al_caso(self, fila):
        assert not el_art_168_viene_al_caso(fila)

    @pytest.mark.parametrize("fila", [URGENCIAS_EN_PLURAL, SOLO_URGENCIAS])
    def test_viene_al_caso(self, fila):
        assert el_art_168_viene_al_caso(fila)

    def test_en_minusculas_tambien(self):
        assert el_art_168_viene_al_caso("au0201 - atendido por urgencias")
        assert el_art_168_viene_al_caso("au0101 - servicio no autorizado en urgencias")
        # 13-10-2026: sin nombrar la urgencia, ya no (una sola regla con la red).
        assert not el_art_168_viene_al_caso("au0101 - servicio no autorizado por la eps")

    def test_sin_texto_no(self):
        assert not el_art_168_viene_al_caso(None)
        assert not el_art_168_viene_al_caso("")


# Glosas de la revisión corta: la urgencia se nombra con una señal clínica y no
# con la palabra. La red del art. 168 las reconoce (deja pasar la cita), así
# que el prompt tiene que seguir ofreciéndola.
SENALES_CLINICAS = [
    "AU0201 - CONSULTA NO CORRESPONDE A LA AUTORIZADA. PACIENTE CLASIFICADO TRIAJE I",
    "AU0102 - SERVICIO DE INTERNACION NO CORRESPONDE AL AUTORIZADO. INGRESO 04/04/2026, "
    "PACIENTE EN SHOCK SEPTICO, SE TRASLADA A UCI",
    "AU0101 - NUMERO DE DIAS EN HABITACION DIFIERE DE LOS DIAS AUTORIZADOS. INGRESO "
    "04/04/2026, PACIENTE CON HEMORRAGIA DE VIAS DIGESTIVAS ALTAS",
    "AU0801 - APOYOS DIAGNOSTICOS DIFIEREN DE LO AUTORIZADO. 04/04/2026 PACIENTE CON PARO "
    "CARDIORRESPIRATORIO",
]


class TestLoQueLaRedDejaPasarSeSigueOfreciendo:
    @pytest.mark.parametrize("fila", SENALES_CLINICAS)
    def test_las_senales_clinicas_de_urgencia(self, fila):
        assert el_art_168_viene_al_caso(fila)

    @pytest.mark.parametrize(
        "fila",
        SENALES_CLINICAS
        + [AU0601, AU0602, URGENCIAS_EN_PLURAL, SOLO_URGENCIAS, SIN_AUTORIZACION, TARIFA],
    )
    def test_si_la_red_deja_la_cita_el_prompt_la_ofrece(self, fila):
        """Todo lo que la red dejaría pasar al papel se le ofrece a la IA.

        13-10-2026: y al revés también (una sola regla). Antes bastaba una
        dirección, porque «sin autorización previa» se ofrecía aunque la red lo
        quitara; desde el 13-10 ni se ofrece ni se deja."""
        from app.services.glosa_service import _neutralizar_art_168_fuera_de_contexto

        cita = "SEGÚN EL ARTÍCULO 168 DE LA LEY 100 DE 1993 EL PAGO PROCEDE."
        la_red_la_deja = _neutralizar_art_168_fuera_de_contexto(cita, fila) == cita
        assert la_red_la_deja == el_art_168_viene_al_caso(fila)


class TestElAgenteJuridico:
    @pytest.mark.parametrize("fila,codigo", [(AU0601, "AU0601"), (AU0602, "AU0602")])
    def test_la_538275_ya_no_lo_recibe_como_norma_primaria(self, fila, codigo):
        r = agente_juridico(codigo, "DISPENSARIO MEDICO", "Inicial", fila)
        assert not any("168" in n for n in r["normas_primarias"] + r["jurisprudencia"])

    def test_no_se_prohibe_nada(self):
        """Se deja de ofrecer, no se agrega un «NO CITES»: el módulo AU sigue
        diciendo cuándo aplica, y otras partes del prompt lo nombran."""
        r = agente_juridico("AU0602", "DISPENSARIO MEDICO", "Inicial", AU0602)
        assert not any("168" in e for e in r["evitar"])

    @pytest.mark.parametrize("fila", [URGENCIAS_EN_PLURAL, SOLO_URGENCIAS])
    def test_si_viene_al_caso_sigue_igual(self, fila):
        r = agente_juridico("AU0101", "SANITAS", "Inicial", fila)
        assert any("168" in n for n in r["normas_primarias"])
        assert any("168" in j for j in r["jurisprudencia"])

    def test_sin_autorizacion_sin_urgencias_ya_no(self):
        """13-10-2026: antes estaba en la prueba de arriba. Una sola regla con
        la red: «sin autorización previa» sin nombrar la urgencia no lo recibe."""
        r = agente_juridico("AU0101", "SANITAS", "Inicial", SIN_AUTORIZACION)
        assert not any("168" in n for n in r["normas_primarias"] + r["jurisprudencia"])

    def test_sin_el_texto_de_la_glosa_queda_como_antes(self):
        r = agente_juridico("AU0101", "COMPENSAR", "Inicial")
        assert any("168" in n for n in r["normas_primarias"])

    def test_el_bloque_del_dispensario_conserva_su_regimen(self):
        bloque = orquestar_dictamen("AU0602", "DISPENSARIO MEDICO", texto_glosa=AU0602)
        assert "Decreto 1795 de 2000" in bloque
        assert "Art. 168" not in bloque


class TestElPrompt:
    @pytest.mark.parametrize("fila,codigo", [(AU0601, "AU0601"), (AU0602, "AU0602")])
    def test_la_538275_no_recibe_el_texto_del_articulo(self, fila, codigo):
        assert TEXTO_DEL_168 not in _prompt(fila, codigo)

    @pytest.mark.parametrize(
        "fila,codigo",
        [
            (URGENCIAS_EN_PLURAL, "AU0102"),
            # 13-10-2026: en lugar de SIN_AUTORIZACION, la misma objeción en urgencias.
            ("AU0101 - PACIENTE ATENDIDO POR EL SERVICIO DE URGENCIAS SIN AUTORIZACION", "AU0101"),
        ],
    )
    def test_las_que_lo_piden_lo_siguen_recibiendo(self, fila, codigo):
        assert TEXTO_DEL_168 in _prompt(fila, codigo, "SANITAS")

    def test_sin_autorizacion_sin_urgencias_ya_no_lo_recibe(self):
        """13-10-2026: antes estaba en la prueba de arriba (una sola regla con
        la red; ver el docstring del archivo)."""
        assert TEXTO_DEL_168 not in _prompt(SIN_AUTORIZACION, "AU0101", "SANITAS")

    def test_no_se_pone_otro_articulo_en_su_lugar(self):
        """Quitar el 168 no trae al prompt el 178, que antes no iba."""
        assert "Art. 178" not in _prompt(AU0602, "AU0602")

    def test_la_tarifa_tampoco_lo_recibe(self):
        """El agente jurídico ya le decía a las glosas de tarifa «evitar
        jurisprudencia de urgencias»; el bloque literal le daba el artículo."""
        assert TEXTO_DEL_168 not in _prompt(TARIFA, "TA0801", "FAMISANAR EPS")

    def test_el_aviso_multiconcepto_no_lo_ofrece_sin_urgencia(self):
        # 13-10-2026 (batería 9c39ebc3, MEN-6): el renglón del AU0602 solo ya
        # no saca el aviso multi-concepto. Su «SOPORTES» era de la definición
        # del Manual que la entidad pega después del código, no una segunda
        # objeción. Para seguir probando lo mismo —el aviso sin urgencias no
        # ofrece el 168— se le pone una segunda objeción de verdad.
        assert "GLOSA MULTI-CONCEPTO" not in _prompt(AU0602, "AU0602")
        texto = AU0602 + " ADEMÁS NO SE ANEXA LA HISTORIA CLÍNICA COMO SOPORTE."
        assert not el_art_168_viene_al_caso(texto)
        prompt = _prompt(texto, "AU0602")
        assert "GLOSA MULTI-CONCEPTO" in prompt  # autorizados + soportes
        assert "AUTORIZACION=Art. 168" not in prompt

    def test_el_aviso_multiconcepto_lo_ofrece_si_viene_al_caso(self):
        # 13-10-2026: con «sin autorización» sola ya no viene al caso (una sola
        # regla con la red); la misma glosa, nombrando la urgencia, sí.
        adicional = " ADEMÁS NO SE ANEXA LA HISTORIA CLÍNICA COMO SOPORTE."
        texto = "AU0101 - Paciente de urgencias, servicio prestado SIN AUTORIZACION previa."
        prompt = _prompt(texto + adicional, "AU0101", "SANITAS")
        assert "GLOSA MULTI-CONCEPTO" in prompt
        assert "AUTORIZACION=Art. 168" in prompt
        prompt = _prompt(SIN_AUTORIZACION + adicional, "AU0101", "SANITAS")
        assert "GLOSA MULTI-CONCEPTO" in prompt
        assert "AUTORIZACION=Art. 168" not in prompt


# ── El motor completo: lo que de verdad recibe la IA ─────────────────────────


# 14-10-2026: la fila de urgencias se probaba con el Dispensario, que desde la
# decisión de Yesid de ese día (H09: «El art. 168 de la Ley 100 deja de citarse en
# FOMAG y en los demás regímenes del art. 279») no recibe el art. 168 nunca. La
# regla de esta prueba (el plural cuenta) se sigue probando con una EPS, y el
# Dispensario queda como control de la decisión.
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fila,recibe,eps",
    [
        (AU0602, False, "DISPENSARIO MEDICO"),
        (URGENCIAS_EN_PLURAL, True, "NUEVA EPS"),
        (URGENCIAS_EN_PLURAL, False, "DISPENSARIO MEDICO"),
    ],
)
async def test_el_motor_completo(monkeypatch, fila, recibe, eps):
    import app.services.dictamen_directo as dd
    import app.services.validador_dictamen as vd
    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    capturado: dict = {}

    async def fake(self, system, user, eps="", codigo="", **k):
        # Solo el prompt principal (la auto-crítica, si corre, no trae la ficha).
        if "BLOQUE 1: DATOS DEL CASO" in user:
            capturado["user"] = user
        cuerpo = "ESE HUS NO ACEPTA LA GLOSA POR LAS RAZONES QUE SE EXPONEN. " * 5
        return (
            f"<paciente>N/A</paciente><argumento>{cuerpo}SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</argumento>",
            "stub",
        )

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    data = GlosaInput(eps=eps, etapa="RESPUESTA A GLOSA", tabla_excel=fila, valor_aceptado="0")
    await GlosaService(groq_api_key=None).analizar(data, contexto_pdf="", contratos_db={})
    user = capturado["user"]
    assert (TEXTO_DEL_168 in user) is recibe
    assert ("• Art. 168 Ley 100 de 1993" in user) is recibe
