"""Lo que encontró la revisión del cambio «los datos que faltan no son NO LISTO».

08-10-2026. El cambio del 07-10 (commit 54cd1c1e) partió el veredicto en
defectos (NO LISTO) y datos que faltan («LISTO — antes de radicar, complete»), y
quitó los avisos del motor del papel que va a la entidad. Una revisión con
varios revisores y un escéptico por frente confirmó 24 hallazgos. Los que
importan, con su prueba aquí:

1. Del papel radicable desaparecía el escrito entero en dos casos:
   - el aviso «pide menos plata» del Dispensario quedaba pegado a la petición;
   - el escrito traía por casualidad las palabras de una marca («LA ENTIDAD
     AFIRMA SIN PROBAR…»).
2. Una glosa que no es de tarifa, sin fecha y con el contrato vencido salía
   «✓ VALIDADO» (contra la regla de Yesid del 05-10, GL-4895).
3. Con la cuenta del contrato a favor de la entidad, el escrito que pide el
   100 % quedaba como «falta un dato», con un aviso que decía algo falso.
4. La factura de compra sin fecha volvía a salir LISTO, aunque sin la fecha el
   escrito puede citar una norma que no regía.
5. El piloto automático decía «el motor no deja radicar» por un dato pendiente,
   y la repetición de glosas contaba un dato como empeoramiento.

Las glosas y los escritos son inventados.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
FECHA = "Falta la fecha del servicio para saber qué contrato y tarifa rigen"
INSTRUCCIONES = "Falta la fecha del servicio: el documento trae instrucciones para el auditor"


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _analizar(monkeypatch, eps: str, glosa: str, escrito: str, info_tarifa=None, **extra):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        return (
            f"<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion><argumento>{escrito}</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999931",
        **extra,
    )
    return await gs.GlosaService(groq_api_key=None).analizar(
        data, contratos_db={}, info_tarifa=info_tarifa
    )


def _celda(dictamen: str) -> str:
    from app.services.excel_radicable import _texto_para_la_entidad

    return re.sub(r"\s+", " ", _texto_para_la_entidad(dictamen or ""))


# ── 1. El papel radicable nunca pierde el escrito ────────────────────────
TABLA = "<table><tr><th>CÓDIGO GLOSA</th></tr><tr><td>CL0101</td></tr></table>"


def _dictamen(escrito: str, codigo: str = "CL0101") -> str:
    """La forma real: el título va afuera y el escrito en su div pre-wrap."""
    return (
        TABLA.replace("CL0101", codigo)
        + '<div style="background:#f8fafc;border-radius:12px;padding:20px;">'
        + '<h4 style="color:#0f172a;">ARGUMENTACIÓN JURÍDICA</h4>'
        + '<div style="font-size:12px;line-height:1.9;color:#334155;white-space:pre-wrap;">'
        + escrito
        + "</div></div>"
    )


class TestElEscritoNuncaSeBorra:
    @pytest.mark.parametrize(
        "frase",
        [
            "LA ENTIDAD AFIRMA SIN PROBAR QUE LA ESTANCIA NO ERA PERTINENTE",
            "LA ENTIDAD DICE QUE NO HAY RESPUESTA INICIAL REGISTRADA",
            "LA ENTIDAD ALEGA QUE NO SE IDENTIFICÓ LA ENTIDAD PAGADORA",
            "LA ENTIDAD SOSTIENE QUE LA FILA PEGADA ES DE OTRA FACTURA",
            "⚠ RELACIÓN DE SOPORTES — POR VERIFICAR. NO SE ENCONTRÓ EL EXPEDIENTE",
        ],
    )
    def test_una_marca_dentro_del_escrito_no_se_lo_lleva(self, frase):
        escrito = (
            f"ESE HUS NO ACEPTA LA GLOSA CL0101. {frase}. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        celda = _celda(_dictamen(escrito))
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" in celda
        assert "ESE HUS NO ACEPTA LA GLOSA CL0101" in celda

    def test_la_seccion_de_otro_codigo_tampoco(self):
        """`multi_codigo._wrap_seccion_html`: el escrito del segundo código."""
        from app.services.multi_codigo import _wrap_seccion_html

        seccion = _wrap_seccion_html(
            "CO0701",
            "ESE HUS NO ACEPTA LA GLOSA CO0701. LA ENTIDAD AFIRMA SIN PROBAR QUE NO HABÍA "
            "AUTORIZACIÓN. SE SOLICITA EL LEVANTAMIENTO.",
        )
        celda = _celda(_dictamen("ESE HUS NO ACEPTA LA GLOSA CL0101.") + seccion)
        assert "ESE HUS NO ACEPTA LA GLOSA CO0701" in celda
        assert "SE SOLICITA EL LEVANTAMIENTO" in celda

    def test_el_recuadro_del_motor_al_lado_si_se_va(self):
        html = _dictamen("ESE HUS NO ACEPTA LA GLOSA CL0101.") + (
            "<div><h4>⚠ AFIRMA SIN PROBAR</h4><p>El escrito dice que…</p></div>"
        )
        celda = _celda(html)
        assert "ESE HUS NO ACEPTA LA GLOSA CL0101" in celda
        assert "El escrito dice que" not in celda


@pytest.mark.parametrize(
    "titulo,texto",
    [
        (
            "⚠ LA CUENTA DE LA TARIFA FAVORECE A LA ENTIDAD: LO DECIDE EL AUDITOR",
            "El motor no recomienda defender el 100 %.",
        ),
        ("⚠ COBRO DOBLE SEÑALADO: LO DECIDE EL AUDITOR", "Antes de radicar, mire en el DGH."),
        ("ACEPTACIÓN PARCIAL DECLARADA EN EL TEXTO DE LA GLOSA", "escriba el monto en el campo"),
        ("LA GLOSA SUPERA EL VALOR FACTURADO", "Verifique los dos montos en el detallado."),
        ("ⓘ LA CUENTA SOAT DEL MOTOR", "La cuenta paso a paso."),
        ("OJO: ESTO ES UNA DEVOLUCIÓN, NO UNA GLOSA", "La factura vuelve completa."),
        ("⚠ ATENCIÓN: Los códigos DE2008 no pudieron procesarse automáticamente", "a mano"),
        ("⚠ REVISAR ESTE BLOQUE — escalado por Quality Gate (score=70)", ""),
        ("Los 2 archivos anexos sí se leyeron. El aviso siguiente es sobre el expediente", ""),
    ],
)
def test_los_recuadros_para_el_auditor_no_llegan_a_la_entidad(titulo, texto):
    html = _dictamen("ESE HUS NO ACEPTA LA GLOSA CL0101. SE SOLICITA EL LEVANTAMIENTO.") + (
        f"<div><h4>{titulo}</h4><p>{texto}</p></div>"
    )
    celda = _celda(html)
    assert titulo[:25] not in celda
    if texto:
        assert texto not in celda
    assert "SE SOLICITA EL LEVANTAMIENTO" in celda


# El caso real de la revisión: Dispensario, texto fijo DMBUG, y la entidad ya
# reconoció más de lo que paga el anexo (15-09-2026, HUS0000545118).
GLOSA_DMBUG = (
    "TA0801 - SE OBJETA CONSULTA DE URGENCIAS POR MEDICINA GENERAL CUPS 890435, "
    "RECONOCIDA A TARIFAS SOAT UVB COD 39140 POR VALOR DE 87.400 PESOS - Valor objetado: $ 19.428"
)


@pytest.mark.asyncio
async def test_el_dispensario_que_pide_menos_sigue_no_listo_y_el_papel_trae_el_escrito(
    monkeypatch,
):
    import app.services.glosa_service as gs

    monkeypatch.setattr(
        gs, "_pide_menos_de_lo_que_ya_le_pagaron", lambda info, t: (True, 67972.0, 87400.0)
    )
    r = await _analizar(
        monkeypatch,
        "DISPENSARIO MEDICO",
        GLOSA_DMBUG,
        "NO DEBERÍA LLAMARSE A LA IA",
        fecha_radicacion="2026-03-10",
        fecha_recepcion="2026-03-15",
    )
    assert r.modelo_ia == "texto_fijo"
    assert r.bloqueado_para_radicar
    assert "Reclama la tarifa del contrato, que es menor a lo que ya le pagaron" in (
        r.motivos_bloqueo or []
    )
    # El aviso va fuera del escrito…
    from app.services.glosa_service import _solo_texto_argumento

    assert "PIDE MENOS PLATA" in (r.dictamen or "")
    assert "PIDE MENOS PLATA" not in _solo_texto_argumento(r.dictamen or "")
    # …y el papel trae el escrito entero, sin el aviso.
    celda = _celda(r.dictamen)
    assert "440-DIGSA" in celda
    assert "LEVANTAMIENTO" in celda
    assert "PIDE MENOS" not in celda


# ── 2. Sin fecha y con el contrato vencido: nunca «VALIDADO» ─────────────
# B32 de la batería y GL-4895 de las pruebas a mano: el PPL, un CO0801.
GLOSA_B32 = (
    "CO0801 - SERVICIO NO INCLUIDO EN EL MODELO DE ATENCION EN SALUD PARA LA POBLACION "
    "PRIVADA DE LA LIBERTAD - CUPS 881302 - ECOGRAFIA DE ABDOMEN TOTAL - Valor objetado: $ 92.400"
)
ESCRITO_B32 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801. LA ENTIDAD OBJETA QUE EL SERVICIO NO ESTÁ INCLUIDO "
    "EN EL MODELO DE ATENCIÓN EN SALUD PARA LA POBLACIÓN PRIVADA DE LA LIBERTAD. SE SOLICITA "
    "EL LEVANTAMIENTO DE LA GLOSA."
)


@pytest.mark.asyncio
async def test_una_glosa_que_no_es_de_tarifa_sin_fecha_pide_la_fecha(monkeypatch):
    # 30-11-2026: era el PPL. La malla del 18-11-2026 le da contrato hasta el
    # 31-07-2027 (el otrosí 26), y sin la fecha ya no hay contrato vencido que
    # mostrar: la misma glosa va con SUMIMEDICAL (FPS23-050, terminó el 31-07-2026).
    r = await _analizar(monkeypatch, "SUMIMEDICAL", GLOSA_B32, ESCRITO_B32)
    assert FECHA in (r.faltan_datos or []), (r.motivos_bloqueo, r.faltan_datos)
    assert "FALTA LA FECHA DEL SERVICIO PARA SABER QUÉ CONTRATO RIGE" in (r.dictamen or "")


@pytest.mark.asyncio
async def test_con_la_fecha_no_se_pide(monkeypatch):
    r = await _analizar(monkeypatch, "PPL", GLOSA_B32, ESCRITO_B32, fecha_radicacion="2026-03-10")
    assert FECHA not in (r.faltan_datos or [])
    assert "FALTA LA FECHA DEL SERVICIO" not in (r.dictamen or "")


@pytest.mark.asyncio
async def test_la_instruccion_que_copia_la_ia_sigue_dejando_no_listo(monkeypatch):
    """GL-4895: el freno del 05-10 sigue vivo para lo que escriba la IA."""
    escrito = ESCRITO_B32.replace(
        "SE SOLICITA", "VERIFICAR LA FECHA DEL SERVICIO ANTES DE RADICAR. SE SOLICITA"
    )
    r = await _analizar(monkeypatch, "PPL", GLOSA_B32, escrito, fecha_radicacion="2026-03-10")
    assert r.bloqueado_para_radicar
    assert INSTRUCCIONES in (r.motivos_bloqueo or [])
    assert INSTRUCCIONES not in (r.faltan_datos or [])
    assert "EL DOCUMENTO LE DA INSTRUCCIONES AL AUDITOR" in (r.dictamen or "")


# ── 3. La cuenta del contrato le da la razón a la entidad ────────────────
B31 = (
    "TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR PACTADO EN EL CONTRATO - CUPS "
    "903895 - CREATININA EN SUERO - VALOR OBJETADO: $ 6.300"
)
ESCRITO_TA = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE TARIFAS, INTERPUESTA POR COOSALUD. LA "
    "ENTIDAD NO PRECISA LA CUENTA CON QUE OBTIENE LA DIFERENCIA. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)


def _info_coosalud(**cambios) -> dict:
    info = {
        "encontrada": True,
        "tarifa_verificada": True,
        "facturado_asumido": False,
        "valor_facturado": 0.0,
        "valor_reconocido": 0.0,
        "valor_pactado_calc": 17000.0,
        "tarifa": {
            "codigo_cups": "903895",
            "descripcion": "CREATININA EN SUERO",
            "contrato_numero": "68001C00060340-24",
            "valor_pactado": 17000.0,
            "tipo_tarifa": "VALOR_FIJO",
            "fuente_archivo": "coosalud_anexo1.xlsx",
            "vigencia_desde": "2024-05-01",
            "vigencia_hasta": "2027-04-30",
        },
    }
    info.update(cambios)
    return info


@pytest.mark.asyncio
async def test_si_la_cuenta_favorece_a_la_entidad_el_escrito_queda_no_listo(monkeypatch):
    """Facturado $ 20.000 y pactado $ 17.000: pedir el 100 % es un defecto."""
    # 30-11-2026: la tarifa es del contributivo, y desde la malla del 18-11 el motor
    # solo hace la cuenta con el contrato del régimen que diga el nombre.
    r = await _analizar(
        monkeypatch,
        "COOSALUD CONTRIBUTIVO",
        B31,
        ESCRITO_TA,
        info_tarifa=_info_coosalud(valor_facturado=20000.0),
        fecha_radicacion="2026-09-15",
    )
    assert "LA CUENTA DE LA TARIFA FAVORECE A LA ENTIDAD" in (r.dictamen or "")
    assert r.bloqueado_para_radicar
    assert "El motor liquidó el CUPS y el escrito no exhibe ninguna de esas cifras" in (
        r.motivos_bloqueo or []
    )
    # Y no le dice al auditor que «no pudo hacer la cuenta»: la hizo.
    assert "no pudo hacer la cuenta" not in (r.dictamen or "")
    assert "Falta la cuenta de tarifa" not in " ".join(r.faltan_datos or [])


def test_el_aviso_de_la_cuenta_no_sale_reescrito_por_la_red_del_contrato_vencido():
    """B17, B29, N16 y N25 de la medición del 07-10 (NUEVA EPS y Dispensario,
    contratos vencidos antes del 15-09). La red del contrato vencido cambia
    «contrato vigente» por «CONTRATO QUE RIGIÓ LA RELACIÓN ENTRE LAS PARTES», y
    el aviso quedaba afirmando que un contrato regía el día del servicio."""
    from app.services.glosa_service import _no_afirmar_contrato_vencido

    fuente = (RAIZ / "app" / "services" / "glosa_service.py").read_text(encoding="utf-8")
    assert "no pudo hacer la cuenta con un contrato vigente" not in fuente
    aviso = (
        "<div><h4>⚠ COMPLETE LA CUENTA DE TARIFA ANTES DE RADICAR</h4><p>El motor no pudo "
        "hacer la cuenta con el contrato que regía el día del servicio, y por eso no la "
        "escribió.</p></div>"
    )
    # 14-10-2026 (decisión de Yesid del 14-10, H07): sin la fecha del servicio la
    # red ya no reescribe nada; el control de abajo necesita una fecha.
    # 30-11-2026: NUEVA EPS pasó a SUMIMEDICAL; la malla del 18-11 prorrogó el
    # contrato de NUEVA EPS y el 15-09-2026 ya no estaba vencido.
    for eps in ("SUMIMEDICAL", "DISPENSARIO MEDICO"):
        assert _no_afirmar_contrato_vencido(aviso, eps, fecha_servicio="2026-09-15") == aviso
        # El control: la frase vieja sí la reescribía.
        viejo = aviso.replace("el contrato que regía el día", "un contrato vigente a la fecha")
        assert "RIGIÓ LA RELACIÓN ENTRE LAS PARTES" in _no_afirmar_contrato_vencido(
            viejo, eps, fecha_servicio="2026-09-15"
        )


# ── 5. El piloto automático y la repetición ──────────────────────────────
class TestElPiloto:
    ENVIABLE = {
        "auto_enviable": True,
        "estado": "AUTO_ENVIABLE",
        "color": "#16a34a",
        "label": "PILOTO AUTOMÁTICO: se puede enviar sin revisión",
        "razones_pro_envio_auto": ["Confianza del dictamen 95 %"],
        "razones_contra_envio_auto": [],
    }

    def test_un_dato_pendiente_no_se_envia_solo_pero_no_es_intervenir(self):
        from app.services.auto_pilot_decision import frenar_por_bloqueo

        p = frenar_por_bloqueo(dict(self.ENVIABLE), [], datos=["Falta el soporte"])
        assert p["auto_enviable"] is False
        assert p["estado"] == "REVISAR_HUMANO"
        assert "Antes de radicar, complete: Falta el soporte" in p["razones_contra_envio_auto"]
        assert not any("no deja radicar" in x for x in p["razones_contra_envio_auto"])

    def test_un_defecto_sigue_siendo_intervenir(self):
        from app.services.auto_pilot_decision import frenar_por_bloqueo

        p = frenar_por_bloqueo(dict(self.ENVIABLE), ["Responde a otra cosa"], datos=["Falta x"])
        assert p["estado"] == "INTERVENIR" and p["auto_enviable"] is False
        assert (
            "El motor no deja radicar el escrito: Responde a otra cosa"
            in (p["razones_contra_envio_auto"])
        )

    def test_sin_nada_no_toca_el_piloto(self):
        from app.services.auto_pilot_decision import frenar_por_bloqueo

        assert frenar_por_bloqueo(dict(self.ENVIABLE), [], datos=[]) == self.ENVIABLE

    @pytest.mark.asyncio
    async def test_de_punta_a_punta_un_piloto_enviable_con_un_dato_no_se_envia(self, monkeypatch):
        """El piloto parte de «enviable»: si nadie lo frena por el dato, lo radicaría solo."""
        import app.services.auto_pilot_decision as apd

        monkeypatch.setattr(apd, "decidir_auto_envio", lambda **k: dict(self.ENVIABLE))
        glosa = (
            "SO0101 - Ausencia, enmendaduras o soportes incompletos - NO SE EVIDENCIA EPICRISIS "
            "- CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 420.000"
        )
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA SO0101. LA ENTIDAD OBJETA: NO SE EVIDENCIA EPICRISIS. "
            "EL HOSPITAL NO COMPARTE ESA OBJECIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        r = await _analizar(monkeypatch, "NUEVA EPS", glosa, escrito)
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo
        assert "Falta el soporte de la causal en el expediente" in (r.faltan_datos or [])
        assert r.auto_pilot["auto_enviable"] is False
        assert (
            "Antes de radicar, complete: Falta el soporte de la causal en el expediente"
            in r.auto_pilot["razones_contra_envio_auto"]
        )


def test_la_repeticion_no_cuenta_un_dato_como_empeoramiento():
    import app.services.repeticion_glosas as rg

    viejo = {
        "dictamen": "<div>ESCRITO</div><h4>⛔ FALTA LA FECHA DEL SERVICIO: EL DOCUMENTO LE DA "
        "INSTRUCCIONES AL AUDITOR</h4>"
    }
    nuevo = {
        "dictamen": "<div>ESCRITO</div><h4>⚠ FALTA LA FECHA DEL SERVICIO PARA SABER QUÉ "
        "CONTRATO RIGE</h4>"
    }
    base = rg.Repeticion(
        glosa_id=1,
        factura="HUS0000999931",
        codigo="CO0801",
        eps="PPL",
        grabada_el="2026-10-06",
        version_grabada="x",
        estado="",
    )
    r = rg.comparar(viejo, nuevo, base)
    assert r.estado != rg.PEOR
    assert r.bloqueos_nuevos == []
    assert INSTRUCCIONES in r.bloqueos_que_se_fueron


# ── La pantalla ───────────────────────────────────────────────────────────
class TestLaPantalla:
    @pytest.fixture(scope="class")
    def html(self) -> str:
        return (RAIZ / "static" / "index.html").read_text(encoding="utf-8")

    def test_revise_manda_sobre_listo(self, html):
        """Un dato pendiente no vuelve «✓ LISTO» un escrito cuyas citas nadie revisó."""
        i = html.index("var _selloVer = qgBloqueado")
        tramo = html[i : i + 400]
        assert tramo.index("!qgOk ? 'REVISE EL ESCRITO ANTES DE RADICAR'") < tramo.index(
            "'✓ LISTO — ANTES DE RADICAR, COMPLETE'"
        )

    def test_cada_concepto_del_lote_confirma_sus_propios_datos(self, html):
        i = html.index(
            "var item = (window._lote_resultados || [])[+d.getAttribute('data-lote-idx')];"
        )
        tramo = html[i : i + 700]
        assert "lastResult = item.completo; window._faltanDe && _faltanDe(item.completo);" in tramo
        assert "window._faltanDatosActuales = ((res && res.faltan_datos) || [])" in html

    def test_la_tarjeta_del_lote_no_promete_listo_con_datos_pendientes(self, html):
        assert "<b>Antes de radicar, complete:</b>" in html
        assert "'; antes de radicar, complete lo que falta en '" in html

    def test_el_pdf_del_detalle_es_el_radicable_del_servidor(self, html):
        i = html.index("function imprimirDictamenModal(){")
        cuerpo = html[i : html.index("function copiarDictamenModal(){", i)]
        assert "descargarPdfRespuesta(CURRENT_GLOSA_ID)" in cuerpo
        assert "window.open(" not in cuerpo
        assert "innerHTML" not in cuerpo


# ── La herramienta de medición ────────────────────────────────────────────
class TestLaHerramientaDeMedicion:
    @pytest.fixture(scope="class")
    def herramienta(self):
        import importlib.util
        import sys

        ruta = RAIZ / "tools" / "medir_bateria_sin_ia.py"
        spec = importlib.util.spec_from_file_location("medir_bateria_sin_ia", ruta)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["medir_bateria_sin_ia"] = mod
        spec.loader.exec_module(mod)
        return mod

    def test_el_texto_de_ensayo_es_el_de_probar_ia(self, herramienta):
        fuente = (RAIZ / "tools" / "probar_ia.py").read_text(encoding="utf-8")
        i = fuente.index("_texto_de_ensayo = (")
        tramo = fuente[i : fuente.index(")\n", i)]
        texto = "".join(re.findall(r'"([^"]*)"', tramo))
        assert texto == herramienta.TEXTO_ENSAYO

    def test_la_salida_dentro_del_repositorio_se_niega_antes_de_crear_nada(
        self, herramienta, tmp_path
    ):
        repo = tmp_path / "repo"
        (repo / "app" / "services").mkdir(parents=True)
        (repo / "app" / "services" / "glosa_service.py").write_text("", encoding="utf-8")
        with pytest.raises(SystemExit):
            herramienta.main(["--repo", str(repo), "--salida", str(repo / "medicion")])
        assert not (repo / "medicion").exists()

    def test_dentro_de(self, herramienta, tmp_path):
        assert herramienta._dentro_de(tmp_path / "a" / "b", tmp_path)
        assert herramienta._dentro_de(tmp_path, tmp_path)
        assert not herramienta._dentro_de(tmp_path.parent / "otra", tmp_path)

    def test_solo_mira_lo_que_ve_git(self, herramienta, tmp_path):
        """En el PC el motor publicado escribe en data/motorglosas.db (git la
        ignora): contarla daba una alarma falsa de «la medición tocó el repo»."""
        import subprocess

        repo = tmp_path / "repo"
        (repo / "data").mkdir(parents=True)
        (repo / ".gitignore").write_text("*.db\n", encoding="utf-8")
        (repo / "versionado.py").write_text("x = 1\n", encoding="utf-8")
        (repo / "data" / "motorglosas.db").write_text("base", encoding="utf-8")
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "versionado.py", ".gitignore"], check=True)
        (repo / "nuevo.py").write_text("y = 2\n", encoding="utf-8")
        rutas = sorted(Path(p).name for p in herramienta.archivos_del_repo(repo))
        assert rutas == [".gitignore", "nuevo.py", "versionado.py"]


# ── D7: entre comillas, solo lo que el motor le entrega a la IA ───────────
class TestD7LasCitasLiterales:
    """Decisión de Yesid del 08-10-2026 (D7 del plan de octubre).

    En la batería de verdad del 08-10, 26 de 78 escritos traían citas literales
    inventadas (49 en total): «ARTÍCULO 48 DE LA LEY 100 DE 1993 DISPONE QUE…».
    El prompt se contradecía: la regla 8.duodecies y la de los chevrones lo
    prohibían, y el formato del argumento exigía «UNA frase literal entre
    comillas» por cada artículo citado. Ahora todas dicen lo mismo: entre
    comillas, solo el texto que el motor le entrega al pie de la letra (el
    bloque de normativa literal o el de cláusulas literales del contrato).
    """

    @pytest.fixture(scope="class")
    def base(self) -> str:
        from app.services.glosa_ia_prompts import SYSTEM_BASE

        return SYSTEM_BASE

    def test_ya_no_exige_una_frase_literal_por_articulo(self, base):
        fuente = (RAIZ / "app" / "services" / "glosa_ia_prompts.py").read_text(encoding="utf-8")
        assert "incluye UNA frase literal entre comillas" not in fuente
        assert "Cita literal entre comillas del BLOQUE NORMATIVA cuando aplique" not in fuente

    def test_el_formato_del_argumento_dice_la_regla(self, base):
        assert "Entre comillas va SOLO texto copiado al pie de la letra" in base

    def test_las_normas_de_memoria_nunca(self, base):
        assert "De memoria, NUNCA" in base
        assert "nombra la" in base and "SIN comillas" in base

    def test_la_clausula_del_bloque_literal_es_la_unica_excepcion(self, base):
        assert "ÚNICA EXCEPCIÓN: la\ncláusula que viene en el bloque [CLÁUSULAS LITERALES" in base

    def test_la_calibracion_tampoco_pide_comillas_de_memoria(self):
        fuente = (RAIZ / "app" / "services" / "calibracion_dificultad.py").read_text(
            encoding="utf-8"
        )
        assert "con texto literal entre comillas (no 2)" not in fuente
        assert "Entre comillas, solo el texto que esté al pie de la" in fuente
