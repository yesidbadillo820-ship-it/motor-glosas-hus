"""Lo que falta completar no es NO LISTO (pedido de Yesid del 07-10-2026).

«Implementar todas las mejoras necesarias para que ya se deje de salir
respuestas con NO LISTO»: en la batería del 06-10 salieron 72 de 78. Con una IA
de prueba que contesta la objeción (`tools/medir_bateria_sin_ia.py`), el motor
de ese día dejaba 51 de los 58 casos NO LISTO, casi todos por datos que el
auditor completa: el soporte que no está en la carpeta del servidor, la fecha
del servicio, la cifra de la tarifa. Además, dos de esos frenos los disparaba
una frase que el propio motor escribía en la ficha del contrato.

Ahora el veredicto tiene dos listas (`app/services/marcas_de_bloqueo.py`):
- `motivos_bloqueo`: defectos del escrito → NO LISTO;
- `faltan_datos`: lo que se completa antes de radicar → «✓ LISTO — ANTES DE
  RADICAR, COMPLETE…». El piloto automático no radica solo con un dato
  pendiente, y «Marcar respondida» pide confirmar que se completó.

Y el papel que sale del hospital (Excel y PDF radicables) ya no lleva los
avisos del motor, sin perder un renglón del escrito.

Las glosas y los escritos de este archivo son inventados.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]

SOPORTE = "Falta el soporte de la causal en el expediente"
CUENTA = "Falta la cuenta de tarifa: el motor no la pudo hacer con un contrato vigente"
FECHA = "Falta la fecha del servicio para saber qué contrato y tarifa rigen"
FACTURA_DE_COMPRA = "Falta un dato que necesita el texto de la factura de compra"


# ── 1. La clasificación ───────────────────────────────────────────────────
class TestLaClasificacion:
    def test_son_cuatro_los_motivos_que_son_datos(self):
        """14-10-2026 (batería b5dd0fd1, L04): cinco. El año de la atención para el
        plan de beneficios es un dato que falta, como la fecha del servicio.
        03-11-2026 (P-99): seis, con confirmar el precio del material en el contrato.
        24-11-2026 (MG-23, UISALUD): siete, con la diferencia con el SOAT en UVB de
        una entidad sin contrato, que decide el gestor."""
        from app.services.marcas_de_bloqueo import MOTIVOS_QUE_SON_DATOS

        assert MOTIVOS_QUE_SON_DATOS == {
            SOPORTE,
            CUENTA,
            FECHA,
            FACTURA_DE_COMPRA,
            "Falta el año de la atención para saber qué plan de beneficios rige",
            # P-99, decisión de Yesid del 03-11-2026: lo confirma el gestor en el contrato.
            "Falta confirmar que el contrato no le pone precio propio al material de osteosíntesis",
            # MG-23, decisión de Yesid del 24-11-2026, con MG-25 desde el 26-11: el gestor
            # revisa con qué se sustenta lo facturado; desde el motor no se acepta nada.
            "Falta revisar con qué se sustenta lo facturado frente al SOAT en UVB (entidad sin "
            "contrato)",
        }

    def test_cada_dato_tiene_su_marca(self):
        """Un motivo de dato sin marca que lo dispare sería letra muerta."""
        from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO, MOTIVOS_QUE_SON_DATOS

        etiquetas = {motivo for _, motivo in MARCAS_DE_BLOQUEO}
        assert MOTIVOS_QUE_SON_DATOS <= etiquetas

    @pytest.mark.parametrize(
        "motivo",
        [
            # Hay que volver a analizar: el escrito se armó con lo de otro.
            "La glosa pegada es de otra factura",
            "No se sabe a qué entidad se le responde",
            # Decisión de Yesid del 06-10 (N17).
            "El valor de la glosa no se puede leer sin adivinar",
            # Si nunca se respondió, la primera frase del escrito es falsa.
            "Dice que mantiene una respuesta anterior que no aparece",
            # Lo que el texto de factura de compra no contesta o no puede probar.
            "El escrito da por cierto un dato que el motor no pudo confirmar",
            "Responde a otra cosa: no contesta lo que la entidad objeta",
            "Afirma que el valor se ajusta a la tarifa sin exhibir la liquidación",
            "El escrito trae anotaciones del prompt o marcas sin llenar",
        ],
    )
    def test_lo_que_puede_dejar_falso_el_escrito_sigue_siendo_no_listo(self, motivo):
        from app.services.marcas_de_bloqueo import separar_datos_y_defectos

        assert separar_datos_y_defectos([motivo]) == ([motivo], [])

    def test_separa_en_orden_y_sin_repetir(self):
        from app.services.marcas_de_bloqueo import separar_datos_y_defectos

        otra = "Responde a otra cosa: no contesta lo que la entidad objeta"
        assert separar_datos_y_defectos([SOPORTE, otra, CUENTA, SOPORTE, otra]) == (
            [otra],
            [SOPORTE, CUENTA],
        )

    @pytest.mark.parametrize("vacio", [None, []])
    def test_sin_motivos_no_hay_nada(self, vacio):
        from app.services.marcas_de_bloqueo import separar_datos_y_defectos

        assert separar_datos_y_defectos(vacio) == ([], [])

    def test_el_motor_usa_la_misma_lista(self):
        from app.services import glosa_service, marcas_de_bloqueo

        assert glosa_service._MARCAS_DE_BLOQUEO is marcas_de_bloqueo.MARCAS_DE_BLOQUEO


# ── 2. Cada aviso con su propia marca ────────────────────────────────────
class TestCadaAvisoConSuMarca:
    """El de la factura de compra y el de la ratificación llevaban «NO RADICAR
    TODAVÍA» y salían como «Falta el soporte de la causal»."""

    def _motivos(self, texto: str) -> list[str]:
        from app.services.glosa_service import _bloqueos_para_radicar

        return _bloqueos_para_radicar("<div>ESCRITO</div>" + texto)

    def test_la_ratificacion_sin_respuesta_inicial_no_es_el_soporte(self):
        motivos = self._motivos(
            "\n\n⛔ NO HAY RESPUESTA INICIAL REGISTRADA. Este escrito dice que se mantiene…"
        )
        assert motivos == ["Dice que mantiene una respuesta anterior que no aparece"]

    def test_la_factura_de_compra_tiene_la_suya(self):
        motivos = self._motivos(
            "\n\n⚠ FALTA UN DATO PARA EL TEXTO DE FACTURA DE COMPRA: No es material…"
        )
        assert motivos == [FACTURA_DE_COMPRA]

    def test_el_soporte_sigue_con_la_de_siempre(self):
        motivos = self._motivos("\n\n⛔ NO RADICAR TODAVÍA: para responder una glosa SO0101…")
        assert motivos == [SOPORTE]

    def test_la_cuenta_de_tarifa_es_un_dato(self):
        titulo = "⚠ COMPLETE LA CUENTA DE TARIFA ANTES DE RADICAR"
        assert self._motivos(f"<div><h4>{titulo}</h4><p>…</p></div>") == [CUENTA]

    def test_el_titulo_viejo_sigue_siendo_un_defecto(self):
        """08-10-2026 (revisión): «EL MOTOR HIZO LA CUENTA…» sale cuando la cuenta
        del contrato le da la razón a la entidad. Es también el de los dictámenes
        guardados antes del 07-10."""
        from app.services.marcas_de_bloqueo import separar_datos_y_defectos

        motivos = self._motivos(
            "<div><h4>EL MOTOR HIZO LA CUENTA Y EL ESCRITO NO LA MUESTRA</h4><p>…</p></div>"
        )
        assert motivos == ["El motor liquidó el CUPS y el escrito no exhibe ninguna de esas cifras"]
        assert separar_datos_y_defectos(motivos)[1] == []

    def test_la_fecha_del_servicio_es_un_dato(self):
        motivos = self._motivos(
            "<div><h4>⚠ FALTA LA FECHA DEL SERVICIO PARA SABER QUÉ CONTRATO RIGE</h4></div>"
        )
        assert motivos == [FECHA]

    def test_la_confianza_no_baja_por_un_dato(self):
        from app.services.confianza_dictamen import _motivos_de_bloqueo

        assert _motivos_de_bloqueo("<div>X</div>\n\n⛔ NO RADICAR TODAVÍA: falta…") == []
        assert _motivos_de_bloqueo(
            "<div>X</div><h4>⛔ EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ</h4>"
        ) == ["Responde a otra cosa: no contesta lo que la entidad objeta"]


# ── 3. La ficha del contrato ya no le da órdenes al auditor ──────────────
class TestLaFichaSinOrdenes:
    """El renglón «Contrato» y el renglón «Tarifa» de la ficha van en el papel
    que se radica. Decían «VERIFICAR LA FECHA DEL SERVICIO ANTES DE RADICAR» y
    «CONFIRME LA FECHA DE PRESTACIÓN ANTES DE RADICAR», y el freno de la GL-4895
    dejaba NO LISTO el escrito por una frase que había escrito el propio motor.
    En la batería del 07-10 eso eran 18 de los 51 NO LISTO."""

    # 30-11-2026: SUMIMEDICAL en lugar de NUEVA EPS, que la malla del 18-11-2026
    # lleva hasta el 31-03-2027. El FPS23-050 terminó el 31-07-2026.
    @pytest.mark.parametrize("eps", ["DISPENSARIO MEDICO", "SUMIMEDICAL"])
    def test_sin_fecha_la_ficha_no_ordena_nada(self, eps):
        from app.services.glosa_ia_prompts import get_contrato

        ficha = get_contrato(eps)
        assert ficha.get("_tarifa_indeterminada") is True
        assert "ANTES DE RADICAR" not in ficha["numero"].upper()
        assert "ANTES DE RADICAR" not in ficha["tarifa"].upper()

    @pytest.mark.parametrize("eps", ["DISPENSARIO MEDICO", "NUEVA EPS"])
    def test_el_freno_de_las_instrucciones_no_la_ve(self, eps):
        from app.services.glosa_ia_prompts import get_contrato
        from app.services.glosa_service import instrucciones_para_el_auditor

        ficha = get_contrato(eps)
        html = (
            f"<div><b>Contrato:</b> {ficha['numero']}</div>"
            f"<div><b>Tarifa aplicada:</b> {ficha['tarifa']}</div>"
        )
        assert instrucciones_para_el_auditor(html) == []


# ── 4. El papel que sale del hospital ────────────────────────────────────
ESCRITO = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101. LA ENTIDAD OBJETA QUE NO SE EVIDENCIA LA "
    "EPICRISIS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
TABLA = (
    '<table border="1"><tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th></tr>'
    "<tr><td>SO0101</td><td>$ 420.000</td></tr></table>"
)
CUERPO = (
    '<div style="background:#f8fafc"><h4>ARGUMENTACIÓN JURÍDICA</h4>'
    f'<div style="white-space:pre-wrap;">{ESCRITO}</div></div>'
)


def _papel(html: str) -> str:
    from app.utils.html_a_texto import quitar_cuadros_de_trabajo

    return quitar_cuadros_de_trabajo(html)


def _plano(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


class TestElPapelRadicable:
    def test_los_avisos_de_texto_suelto_no_salen(self):
        html = (
            TABLA
            + CUERPO
            + "\n\n⛔ NO RADICAR TODAVÍA: para responder una glosa SO0101 hace falta la "
            "epicrisis, y no aparece en el expediente de la factura."
            + "\n\n⚠ ANTES DE RADICAR, LÉALO COMO EL AUDITOR DE LA ENTIDAD. Estos son los "
            "flancos:\n   · afirmar lo que no se probó: Pido el soporte.\n   · no contestó "
            "la causal que puse: Yo glosé por SO0101."
        )
        papel = _plano(_papel(html))
        assert ESCRITO in papel
        for resto in ("NO RADICAR", "LÉALO COMO", "afirmar lo que no se probó", "Yo glosé"):
            assert resto not in papel, resto

    def test_el_aviso_pegado_a_un_recuadro_no_se_lleva_el_recuadro(self):
        """Batería del 07-10 (B18): la última viñeta del aviso venía pegada, en el
        mismo renglón, al recuadro que sigue. Se va la viñeta; el recuadro lo
        decide la lista de recuadros."""
        html = (
            TABLA
            + CUERPO
            + "\n\n⚠ ANTES DE RADICAR, LÉALO COMO EL AUDITOR DE LA ENTIDAD.\n   · no contestó "
            'la causal que puse.<div class="x"><b>NOTA PARA LA ENTIDAD</b></div>'
        )
        papel = _plano(_papel(html))
        assert "NOTA PARA LA ENTIDAD" in papel
        assert "no contestó la causal" not in papel
        assert ESCRITO in papel

    def test_un_recuadro_con_alerta_en_el_mismo_renglon_no_borra_el_escrito(self):
        """Batería del 07-10 (B12): el recuadro «⚠️ Conceptos de la glosa SIN
        responder» va en el MISMO renglón que la tabla y el escrito. Quitar el
        renglón por empezar con «⚠» se llevaba el escrito entero."""
        html = (
            '<div style="border:2px solid #dc2626;">⚠️ <b>Conceptos de la glosa SIN '
            "responder</b><ul><li>OTRO CONCEPTO</li></ul></div> " + TABLA + CUERPO
        )
        papel = _plano(_papel(html))
        assert ESCRITO in papel
        assert "SIN responder" not in papel
        assert "SO0101" in papel

    @pytest.mark.parametrize(
        "titulo",
        [
            "⚠ COMPLETE LA CUENTA DE TARIFA ANTES DE RADICAR",
            "⚠ FALTA LA FECHA DEL SERVICIO PARA SABER QUÉ CONTRATO RIGE",
            "⚠ RELACIÓN DE SOPORTES — POR VERIFICAR",
            "⏳ RELACIÓN DE SOPORTES — EL ÍNDICE SE ESTÁ RECONSTRUYENDO",
        ],
    )
    def test_los_recuadros_para_el_auditor_no_salen(self, titulo):
        html = (
            TABLA
            + CUERPO
            + f'<div style="background:#fef3c7"><h4>{titulo}</h4><p>Escriba la cifra.</p></div>'
        )
        papel = _plano(_papel(html))
        assert titulo.split(" ", 1)[1] not in papel
        assert "Escriba la cifra" not in papel
        assert ESCRITO in papel

    def test_el_aviso_metido_dentro_del_escrito_tambien_sale(self):
        """El texto fijo del Dispensario pega su aviso dentro del argumento."""
        cuerpo = CUERPO.replace(
            ESCRITO + "</div>",
            ESCRITO + "\n\n⚠ EL ESCRITO PIDE MENOS PLATA DE LA QUE LA ENTIDAD YA RECONOCIÓ: "
            "revise.</div>",
        )
        papel = _plano(_papel(TABLA + cuerpo))
        assert ESCRITO in papel
        assert "PIDE MENOS PLATA" not in papel

    def test_sin_avisos_el_papel_no_cambia(self):
        html = TABLA + CUERPO
        assert _papel(html) == html

    def test_la_celda_del_excel_tampoco_los_lleva(self):
        from app.services.excel_radicable import _texto_para_la_entidad

        html = (
            TABLA
            + CUERPO
            + "\n\n⛔ NO RADICAR TODAVÍA: falta la epicrisis."
            + "<div><h4>⚠ COMPLETE LA CUENTA DE TARIFA ANTES DE RADICAR</h4></div>"
        )
        celda = _texto_para_la_entidad(html)
        assert ESCRITO in re.sub(r"\s+", " ", celda)
        assert "NO RADICAR" not in celda
        assert "COMPLETE LA CUENTA" not in celda


# ── 5. El motor completo, con una IA de prueba ──────────────────────────
class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _analizar(monkeypatch, eps: str, glosa: str, escrito: str, **extra):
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

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        return f"<paciente>N/A</paciente><argumento>{escrito}</argumento>", "stub"

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999907",
        **extra,
    )
    return await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})


# B01 de la batería: el soporte no está en la carpeta del servidor.
GLOSA_SO = (
    "SO0101 - Ausencia, enmendaduras o soportes incompletos - NO SE EVIDENCIA EPICRISIS NI "
    "HOJA DE ADMINISTRACION DE MEDICAMENTOS DE LA ESTANCIA - CUPS 129A02 - INTERNACION "
    "GENERAL - Valor objetado: $ 420.000"
)
ESCRITO_SO = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101. LA ENTIDAD OBJETA: NO SE EVIDENCIA EPICRISIS NI "
    "HOJA DE ADMINISTRACION DE MEDICAMENTOS DE LA ESTANCIA. EL HOSPITAL NO COMPARTE ESA "
    "OBJECIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL RECONOCIMIENTO DEL VALOR "
    "OBJETADO."
)


@pytest.mark.asyncio
async def test_sin_el_soporte_en_la_carpeta_sale_listo_con_el_dato_pendiente(monkeypatch):
    r = await _analizar(monkeypatch, "NUEVA EPS", GLOSA_SO, ESCRITO_SO)
    assert not r.bloqueado_para_radicar, r.motivos_bloqueo
    assert not r.motivos_bloqueo
    assert SOPORTE in (r.faltan_datos or [])
    # El auditor lo ve en pantalla…
    assert "NO RADICAR TODAVÍA" in (r.dictamen or "")
    # …el piloto automático no lo radica solo…
    if r.auto_pilot:
        assert not r.auto_pilot["auto_enviable"]
    # …y el papel de la entidad no lo lleva.
    from app.services.excel_radicable import _texto_para_la_entidad

    celda = _texto_para_la_entidad(r.dictamen or "")
    assert "NO RADICAR" not in celda
    assert "ESE HUS NO ACEPTA LA GLOSA SO0101" in celda


@pytest.mark.asyncio
async def test_un_defecto_sigue_siendo_no_listo_y_el_dato_va_aparte(monkeypatch):
    """Un escrito que no habla de lo objetado sigue NO LISTO, aunque además falte
    el soporte: la franja dice las dos cosas, cada una en su lista."""
    otro = (
        "ESE HUS NO ACEPTA LA GLOSA SO0101. EL SERVICIO SE PRESTÓ CON CALIDAD Y "
        "OPORTUNIDAD. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    r = await _analizar(monkeypatch, "NUEVA EPS", GLOSA_SO, otro)
    assert r.bloqueado_para_radicar
    assert "Responde a otra cosa: no contesta lo que la entidad objeta" in (r.motivos_bloqueo or [])
    assert SOPORTE in (r.faltan_datos or [])
    assert SOPORTE not in (r.motivos_bloqueo or [])


@pytest.mark.asyncio
async def test_la_entidad_sin_identificar_sigue_no_lista(monkeypatch):
    """B28 de la batería: hay que volver a analizar con la entidad, no completar."""
    glosa = (
        "TA0201 - LA TARIFA FACTURADA NO CORRESPONDE A LA PACTADA - CUPS 890302 - CONSULTA "
        "DE CONTROL POR ESPECIALISTA - Valor objetado: $ 52.000"
    )
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA TA0201. LA ENTIDAD OBJETA: LA TARIFA FACTURADA NO "
        "CORRESPONDE A LA PACTADA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    r = await _analizar(monkeypatch, "OTRA / SIN DEFINIR", glosa, escrito)
    assert r.bloqueado_para_radicar
    assert "No se sabe a qué entidad se le responde" in (r.motivos_bloqueo or [])


@pytest.mark.asyncio
async def test_tarifa_sin_fecha_del_servicio_es_un_dato_que_falta(monkeypatch):
    """SUMIMEDICAL tiene el contrato vencido (el 31-07-2026): sin la fecha no se
    sabe cuál rige. Hasta el 30-11-2026 el ejemplo era NUEVA EPS, que la malla del
    18-11-2026 prorrogó hasta el 31-03-2027."""
    glosa = (
        "TA0201 - LA TARIFA FACTURADA NO CORRESPONDE A LA PACTADA - CUPS 890302 - CONSULTA "
        "DE CONTROL POR ESPECIALISTA - Valor objetado: $ 52.000"
    )
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA TA0201. LA ENTIDAD OBJETA: LA TARIFA FACTURADA NO "
        "CORRESPONDE A LA PACTADA. LA TARIFA PACTADA ARROJA $ 60.000 Y SE FACTURARON "
        "$ 52.000. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    r = await _analizar(monkeypatch, "SUMIMEDICAL", glosa, escrito)
    assert FECHA in (r.faltan_datos or []), (r.motivos_bloqueo, r.faltan_datos)
    assert "FALTA LA FECHA DEL SERVICIO PARA SABER QUÉ CONTRATO RIGE" in (r.dictamen or "")
    assert "EL DOCUMENTO LE DA INSTRUCCIONES AL AUDITOR" not in (r.dictamen or "")


# ── 6. La aceptación por «Valor aceptado» usa la misma división ──────────
def test_el_veredicto_de_la_aceptacion_separa_igual():
    from app.api.routers.analizar import _veredicto_de_la_aceptacion
    from app.models.schemas import GlosaResult

    r = GlosaResult(
        tipo="X",
        resumen="X",
        dictamen="X",
        codigo_glosa="SO0101",
        valor_objetado="$ 420.000",
        paciente="N/A",
        mensaje_tiempo="",
        color_tiempo="",
    )
    papel = (
        "<div>ESE HUS ACEPTA LA GLOSA SO0101 POR $ 420.000.</div>"
        "\n\n⛔ NO RADICAR TODAVÍA: falta la epicrisis."
    )
    _veredicto_de_la_aceptacion(r, "ACEPTADA", papel, "NUEVA EPS", 420000.0, 420000.0)
    assert not r.bloqueado_para_radicar
    assert r.motivos_bloqueo == []
    assert r.faltan_datos == [SOPORTE]


# ── 7. La pantalla ───────────────────────────────────────────────────────
class TestLaPantalla:
    @pytest.fixture(scope="class")
    def html(self) -> str:
        return (RAIZ / "static" / "index.html").read_text(encoding="utf-8")

    def test_el_sello_dice_listo_y_que_completar(self, html):
        assert "✓ LISTO — ANTES DE RADICAR, COMPLETE" in html
        assert "d.faltan_datos" in html

    def test_marcar_respondida_pide_confirmar_los_datos(self, html):
        assert "function confirmarDatosYMarcar(" in html
        assert "function confirmarDatosLoteYMarcar(" in html
        assert "confirme que completó" in html

    def test_el_lote_tiene_su_estado_propio(self, html):
        assert "falta_dato: '✓ Listo — falta un dato'" in html
        assert ".lote-estado-falta_dato{" in html
        # «Seguir con los que faltan» no vuelve a correr los que ya tienen escrito.
        assert "e !== 'listo' && e !== 'falta_dato' && e !== 'no_listo'" in html

    def test_el_resultado_trae_la_lista(self):
        from app.models.schemas import GlosaResult

        assert "faltan_datos" in GlosaResult.model_fields
