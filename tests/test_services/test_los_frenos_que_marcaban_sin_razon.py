"""Los dos frenos que dejaban el escrito en NO LISTO sin razón (batería del 30-09-2026).

Yesid corrió en el PC la batería de 32 casos inventados (`tools/PROBAR_IA.cmd`),
y el Excel mostró dos frenos del motor que se disparaban solos. Aprobó
corregir los dos:

1. **La cifra en glosas de varias causales** (B10 y B11, seis de seis
   corridas). Cada sección contesta su código con su valor —la de SO0801 decía,
   bien, «VALOR OBJETADO DE $ 480.000»— y el control la comparaba contra los
   $120.000 del código principal. De paso salió por qué la IA escribía «VALOR
   TOTAL OBJETADO DE $ 480.000» con un total de $600.000: la instrucción de la
   sección le decía que su valor era el de la glosa entera, también cuando el
   motor sí sabía el de ese código.
2. **«Afirma lo que dice un documento que no se adjuntó»** (12 de los 17
   escritos). La frase no venía del escrito sino del recuadro del propio motor
   «LÉALO COMO EL AUDITOR DE LA ENTIDAD» («si el dictamen dice que la historia
   clínica registra algo…»), y en otros dos de la definición legal de la
   historia clínica (Res. 1995 de 1999, art. 1: «…en el cual se registran…»).

Las glosas y los escritos son inventados o de la batería, sin pacientes.
"""

from __future__ import annotations

import pytest

# ═══════════════════════════════════════════════════════════════════════
#  1 · La cifra: cada bloque con el valor de su propio código
# ═══════════════════════════════════════════════════════════════════════

GLOSA_B10 = (
    "TA0801 - SE GLOSA EL PROCEDIMIENTO POR CUANTO EL VALOR FACTURADO SUPERA LA TARIFA "
    "PACTADA EN EL CONTRATO - CUPS 881306 - ECOGRAFIA DE HIGADO Y VIAS BILIARES - Valor "
    "objetado: $ 120.000 - SE RECONOCE TARIFA SOAT MENOS 20% SEGUN CONTRATO. SO0801 - NO SE "
    "ADJUNTA LECTURA DE LA ECOGRAFIA FIRMADA POR EL ESPECIALISTA - Valor objetado: $ 480.000"
)
VALORES_B10 = {"TA0801": "$ 120.000", "SO0801": "$ 480.000"}


def _dictamen(principal: str, *secciones: tuple[str, str]) -> str:
    """El dictamen como lo arma el motor: cabecera, argumento principal y secciones."""
    from app.services.multi_codigo import _wrap_seccion_html

    return (
        "<table><tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th></tr>"
        "<tr><td>TA0801</td><td>$ 120.000</td></tr></table>"
        '<div style="background:#f8fafc"><h4 style="color:#0f172a">ARGUMENTACIÓN JURÍDICA</h4>'
        f'<div style="font-size:12px">{principal}</div></div>'
        + "".join(_wrap_seccion_html(c, t) for c, t in secciones)
        # Lo que va fuera del argumento no cuenta (el total, la relación de soportes).
        + "<div>VALOR OBJETADO $ 600.000 EN TOTAL</div>"
    )


def _cifra(dictamen: str, valor: str = "$ 120.000", valores=None) -> list[str]:
    from app.services.glosa_service import _cifra_del_escrito_no_es_la_de_la_glosa

    return _cifra_del_escrito_no_es_la_de_la_glosa(
        dictamen, valor, VALORES_B10 if valores is None else valores
    )


class TestLaCifraDeCadaCausal:
    def test_el_caso_b10(self):
        """La corrida 1 de B10: cada bloque con su valor, bien escrito."""
        d = _dictamen(
            "ESE HUS NO ACEPTA LA GLOSA TA0801 … POR EL VALOR OBJETADO DE $120.000 …",
            ("SO0801", "ESE HUS NO ACEPTA LA GLOSA SO0801 … Y EL VALOR OBJETADO ES $ 480.000 …"),
        )
        assert _cifra(d) == []

    def test_el_caso_b11_tres_causales(self):
        d = _dictamen(
            "ESE HUS NO ACEPTA LA GLOSA FA0101 … POR VALOR DE $52.000 …",
            ("FA0201", "… EL VALOR OBJETADO DE $ 18.500 CONSTA EN EL EXPEDIENTE …"),
            ("SO0101", "… POR VALOR OBJETADO DE $ 210.000. …"),
        )
        valores = {"FA0101": "$ 52.000", "FA0201": "$ 18.500", "SO0101": "$ 210.000"}
        assert _cifra(d, "$ 52.000", valores) == []

    def test_una_seccion_con_la_cifra_equivocada_si_se_marca(self):
        d = _dictamen(
            "POR EL VALOR OBJETADO DE $120.000.",
            ("SO0801", "POR VALOR OBJETADO DE $ 600.000."),
        )
        assert _cifra(d) == ["el escrito dice $600.000 y lo objetado es $480.000"]

    def test_el_principal_con_la_cifra_de_otra_causal_si_se_marca(self):
        d = _dictamen("LA GLOSA POR VALOR OBJETADO DE $480.000.", ("SO0801", "$ 480.000"))
        assert _cifra(d) == ["el escrito dice $480.000 y lo objetado es $120.000"]

    def test_la_cifra_de_otra_causal_que_la_nombra_no_se_marca(self):
        """«…ASÍ COMO LA GLOSA SO0801 POR VALOR OBJETADO DE $480.000» dice de quién es."""
        d = _dictamen(
            "LA GLOSA TA0801 POR VALOR OBJETADO DE $120.000, ASÍ COMO LA GLOSA SO0801 POR "
            "VALOR OBJETADO DE $480.000.",
            ("SO0801", "POR VALOR OBJETADO DE $ 480.000."),
        )
        assert _cifra(d) == []

    def test_la_seccion_sin_valor_conocido_no_se_compara(self):
        """Si el motor no sabe el valor de ese código, no se inventa una comparación."""
        d = _dictamen("POR EL VALOR OBJETADO DE $120.000.", ("SO0801", "VALOR OBJETADO DE $ 7."))
        assert _cifra(d, valores={"TA0801": "$ 120.000"}) == []

    def test_el_escrito_suelto_sigue_como_antes(self):
        """Sin bloques (un texto suelto) se compara todo contra el valor, como antes."""
        assert _cifra("POR UN VALOR OBJETADO DE $ 19.", "$ 19.500", {}) == [
            "el escrito dice $19 y lo objetado es $19.500"
        ]

    def test_los_bloques_saben_su_codigo(self):
        from app.services.dictamen_secciones import (
            bloques_de_argumentacion,
            bloques_de_argumentacion_por_codigo,
        )

        d = _dictamen("PRINCIPAL", ("SO0801", "SECCION"))
        assert [(c, b.strip()) for c, b in bloques_de_argumentacion_por_codigo(d)] == [
            ("", "PRINCIPAL"),
            ("SO0801", "SECCION"),
        ]
        assert [b.strip() for b in bloques_de_argumentacion(d)] == ["PRINCIPAL", "SECCION"]


class TestLaInstruccionDeLaSeccion:
    def test_con_el_valor_del_codigo_no_dice_que_es_el_total(self):
        from app.services.multi_codigo import construir_bloque_instruccion_adicional

        bloque = construir_bloque_instruccion_adicional(
            codigo="SO0801",
            codigo_principal="TA0801",
            todos_los_codigos=["TA0801", "SO0801"],
            valor_objetado="$ 480.000",
            valor_es_del_codigo=True,
        )
        assert "GLOSA COMPLETA" not in bloque
        assert "valor total objetado" not in bloque
        assert "El valor objetado de ESTE código es $ 480.000" in bloque

    def test_sin_reparto_sigue_siendo_el_de_la_glosa_entera(self):
        from app.services.multi_codigo import construir_bloque_instruccion_adicional

        bloque = construir_bloque_instruccion_adicional(
            codigo="SO0801",
            codigo_principal="TA0801",
            todos_los_codigos=["TA0801", "SO0801"],
            valor_objetado="$ 600.000",
        )
        assert "GLOSA COMPLETA" in bloque

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "glosa, dice_glosa_completa, valor",
        [
            (GLOSA_B10, False, "$ 480.000"),
            # Sin valor de cada causal, el de la glosa entera y la advertencia de siempre.
            (
                "TA0801 - TARIFA SUPERIOR A LA PACTADA. SO0801 - NO SE ADJUNTA LA LECTURA "
                "- Valor objetado: $ 600.000",
                True,
                "$ 600.000",
            ),
        ],
    )
    async def test_lo_que_recibe_la_ia(self, monkeypatch, glosa, dice_glosa_completa, valor):
        import app.services.multi_codigo as mc
        from app.services.quality_gate import QualityGateResult

        recibido: dict = {}

        async def fake_qg(**kwargs):
            recibido.update(kwargs)
            return QualityGateResult(
                estado="APROBADO", dictamen_final="X " * 40, modelo_final="stub", score_final=90
            )

        monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
        monkeypatch.setattr(
            "app.services.glosa_service.obtener_plantilla_por_codigo", lambda codigo: None
        )
        await mc._generar_seccion_codigo(
            servicio=None,
            codigo="SO0801",
            codigo_principal="TA0801",
            todos_los_codigos=["TA0801", "SO0801"],
            texto_glosa=glosa,
            eps="FAMISANAR EPS",
            valor_objetado="$ 600.000",
            contexto_pdf="",
            numero_factura=None,
            numero_radicado=None,
            dias_habiles=0,
            es_extemporanea=False,
            es_ratificacion=False,
            tono="conciliador",
            proveedores_disponibles=set(),
        )
        assert recibido["valor_objetado"] == valor
        assert ("GLOSA COMPLETA" in recibido["user_prompt"]) is dice_glosa_completa


# ── El motor completo ────────────────────────────────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _motor(monkeypatch, glosa: str, escrito: str, seccion=None, eps="FAMISANAR EPS"):
    """El motor completo; la IA, falsa. `seccion(codigo, valor)` escribe cada sección."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services.quality_gate import QualityGateResult

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("MULTI_CODIGO_DICTAMENES", "1")
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        return (
            f"<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion><argumento>{escrito}</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        if seccion is None:
            return None
        return QualityGateResult(
            estado="APROBADO",
            dictamen_final=seccion(kwargs["codigo_glosa"], kwargs["valor_objetado"]),
            modelo_final="stub",
            score_final=90,
        )

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999917",
    )
    return await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})


PRINCIPAL_B10 = (
    "ESE HUS NO ACEPTA LA GLOSA TA0801 POR CONCEPTO DE TARIFAS, INTERPUESTA POR FAMISANAR EPS, "
    "RESPECTO DE LA ECOGRAFÍA DE HÍGADO Y VÍAS BILIARES FACTURADA POR EL VALOR OBJETADO DE "
    "$ 120.000. LA ENTIDAD NO PRECISA EL VALOR QUE RECONOCE NI LA CUENTA CON QUE LO OBTIENE. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)


def _seccion_con(valor_que_escribe=None):
    def _escribir(codigo: str, valor: str) -> str:
        return (
            f"ESE HUS NO ACEPTA LA GLOSA {codigo} POR CONCEPTO DE SOPORTES, INTERPUESTA POR "
            f"FAMISANAR EPS, POR VALOR OBJETADO DE {valor_que_escribe or valor}. EL HOSPITAL "
            "RELACIONARÁ LA LECTURA DE LA ECOGRAFÍA CON SU FOLIO. SE SOLICITA EL LEVANTAMIENTO "
            "DE LA GLOSA."
        )

    return _escribir


class TestElMotorCompleto:
    @pytest.mark.asyncio
    async def test_cada_causal_con_su_valor_no_frena(self, monkeypatch):
        r = await _motor(monkeypatch, GLOSA_B10, PRINCIPAL_B10, _seccion_con())
        assert "RESPUESTA AL CÓDIGO SO0801" in r.dictamen
        assert "LA CIFRA DEL ESCRITO NO ES LA DE LA GLOSA" not in r.dictamen

    @pytest.mark.asyncio
    async def test_la_seccion_con_la_cifra_equivocada_si_frena(self, monkeypatch):
        r = await _motor(monkeypatch, GLOSA_B10, PRINCIPAL_B10, _seccion_con("$ 600.000"))
        assert "LA CIFRA DEL ESCRITO NO ES LA DE LA GLOSA" in r.dictamen
        assert r.bloqueado_para_radicar


# ═══════════════════════════════════════════════════════════════════════
#  2 · Los documentos: se lee lo que se radica
# ═══════════════════════════════════════════════════════════════════════

PANEL_DEL_MOTOR = (
    "\n\n⚠ ANTES DE RADICAR, LÉALO COMO EL AUDITOR DE LA ENTIDAD. La revisión automática de "
    "citas no encontró nada, y eso no basta.\n"
    "   · afirmar lo que no se probó: Pido el soporte. Si el dictamen dice que la historia "
    "clínica registra algo y la historia no vino, esa afirmación no existe para mí."
)
SIN_AFIRMACIONES = (
    "ESE HUS NO ACEPTA LA GLOSA SO0801 POR CONCEPTO DE SOPORTES. LA ENTIDAD NO PRECISA QUÉ "
    "DOCUMENTO ECHA DE MENOS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
DEFINICION = (
    "EN VIRTUD DE LA RESOLUCIÓN 1995 DE 1999, ARTÍCULO 1, SE ESTABLECE QUE «LA HISTORIA CLÍNICA "
    "ES UN DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A RESERVA, EN EL CUAL SE REGISTRAN "
    "CRONOLÓGICAMENTE LAS CONDICIONES DE SALUD DEL PACIENTE, LOS ACTOS MÉDICOS Y LOS DEMÁS "
    "PROCEDIMIENTOS EJECUTADOS»."
)


class TestLosDocumentos:
    def test_el_recuadro_del_motor_no_dispara_el_aviso(self):
        from app.services.glosa_service import _avisos_de_soportes_no_leidos

        d = _dictamen(SIN_AFIRMACIONES) + PANEL_DEL_MOTOR
        assert _avisos_de_soportes_no_leidos(d, False, "") == (False, [])

    def test_lo_que_si_dice_el_escrito_lo_sigue_disparando(self):
        from app.services.glosa_service import _avisos_de_soportes_no_leidos

        d = _dictamen("LA HISTORIA CLÍNICA REGISTRA LA LECTURA DE LA ECOGRAFÍA.") + PANEL_DEL_MOTOR
        assert _avisos_de_soportes_no_leidos(d, False, "") == (True, [])

    def test_con_soportes_el_recuadro_tampoco_cuenta(self):
        from app.services.glosa_service import _avisos_de_soportes_no_leidos

        d = _dictamen(SIN_AFIRMACIONES) + PANEL_DEL_MOTOR
        assert _avisos_de_soportes_no_leidos(d, True, "KARDEX DE ENFERMERÍA") == (False, [])

    def test_sin_bloque_de_argumento_no_cuenta_la_voz_del_motor(self):
        """Un dictamen sin el bloque se lee entero, pero sin los avisos del motor."""
        from app.services.glosa_service import _avisos_de_soportes_no_leidos

        aviso = (
            '<div style="background:#fee2e2">⛔ NO RADICAR: el escrito dice que la historia '
            "clínica registra la lectura.</div>"
        )
        assert _avisos_de_soportes_no_leidos(SIN_AFIRMACIONES + aviso, False, "") == (False, [])

    @pytest.mark.parametrize(
        "escrito",
        [
            DEFINICION,
            # Sin comillas, hasta el punto.
            DEFINICION.replace("«", "").replace("»", ""),
            # Recortada por la IA con puntos suspensivos.
            "«LA HISTORIA CLÍNICA ES UN DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A RESERVA…»",
        ],
    )
    def test_la_definicion_legal_no_es_una_lectura(self, escrito):
        from app.services.glosa_service import (
            _afirma_hechos_clinicos_sin_soporte,
            _familias_afirmadas_sin_respaldo,
        )

        assert _afirma_hechos_clinicos_sin_soporte(escrito, False) is False
        assert _familias_afirmadas_sin_respaldo(escrito, "KARDEX") == []

    def test_lo_que_se_afirma_despues_de_la_definicion_si_cuenta(self):
        from app.services.glosa_service import _afirma_hechos_clinicos_sin_soporte

        escrito = DEFINICION[:-1] + ", Y LA HISTORIA CLÍNICA DEL PACIENTE REGISTRA LA LECTURA."
        assert _afirma_hechos_clinicos_sin_soporte(escrito, False) is True

    def test_la_definicion_no_pega_el_documento_con_el_verbo_de_otra_frase(self):
        """Donde estaba la definición queda un punto: «ESTABLECE» es de otra frase."""
        from app.services.glosa_service import _familias_afirmadas_sin_respaldo

        escrito = (
            "LA HISTORIA CLÍNICA «ES UN DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A RESERVA», Y "
            "LA RESOLUCIÓN 2284 DE 2023 ESTABLECE LOS SOPORTES."
        )
        assert _familias_afirmadas_sin_respaldo(escrito, "KARDEX") == []

    @pytest.mark.asyncio
    async def test_el_motor_completo(self, monkeypatch):
        """Sin soportes y sin afirmaciones en el escrito, no sale el aviso de documentos."""
        r = await _motor(
            monkeypatch,
            "SO0801 - NO SE ADJUNTA LECTURA DE LA ECOGRAFIA FIRMADA POR EL ESPECIALISTA - CUPS "
            "881306 - Valor objetado: $ 480.000",
            SIN_AFIRMACIONES,
        )
        assert "NO SE ADJUNTARON" not in r.dictamen
        assert not any("documento" in m.lower() for m in (r.motivos_bloqueo or []))
