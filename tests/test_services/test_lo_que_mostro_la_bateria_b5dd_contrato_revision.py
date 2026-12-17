"""Batería b5dd0fd1 (14-10-2026), grupo «contrato»: lo que encontró la revisión en
contra del primer arreglo (commit 3eb59086) y cómo quedó.

Las glosas y los escritos son los de las baterías (casos inventados, sin pacientes
reales). En palabras del área de Cartera:

R-01 · El párrafo de tarifa del motor dejaba de decirle a FAMISANAR «LA ENTIDAD NO
       IDENTIFICA LA CLÁUSULA NI EL ANEXO» y de pedirle el desglose aritmético.
       Eso quita argumentos jurídicos de un texto fijo que va al papel: lo decide
       Yesid (N06-F). Se devolvió como estaba; la pregunta va en el informe.
       → 09-12-2026 (P-59, G-73): Yesid decidió «Quitar esas dos frases cuando la
       glosa trae su liquidación: dicen algo que no es cierto. La de pacta sunt
       servanda se queda». N05, N06 y N07 la traen; el tope sin cláusula, no.
R-02 · El aviso «el escrito no dice el valor objetado» salía en cualquier escrito
       sin la cifra, también en la ratificación (N20) y la extemporánea (N21), que
       son textos fijos aprobados, y en las plantillas del banco (P-47 abierta).
       Ahora sale solo cuando el motor le pidió la cifra a la IA en un segundo
       intento y la respuesta final sigue sin ella.
R-03 · El freno del «descuento unilateral» del −5 % pactado dejaba NO LISTO frases
       correctas: la negación («NO CONSTITUYE UN DESCUENTO UNILATERAL»), el
       descuento encima de lo pactado, un «5,5 %» y el medicamento que el contrato
       de FAMISANAR paga a valor fijo.
R-04 · «TARIFA UVB CON DESCUENTO DEL 20%»: la UVB tapaba el −20 % y el prompt lo
       daba como lo que pacta el contrato (−5 %).
R-05 · Sin fecha y en una causal que no es de contrato, si la IA afirmaba «CONTRATO
       … VIGENTE», esa afirmación llegaba al recuadro del papel.
R-06 · El art. 168 dicho con «U» u «O» («SIN CONTRATO U ORDEN PREVIA») seguía
       dejando NO LISTO el escrito, y «NO EXISTE CONTRATO NI ORDEN DE SERVICIO» ya
       no se frenaba.
R-07 · La calculadora del prompt de sistema le mandaba a la IA mostrar la «Fórmula
       SOAT pleno», que el freno de la ficha deja NO LISTO con un pacto vigente.
R-08 · Con contrato, el aviso de aseguradora dejaba como única orden citar el art.
       177, que en una glosa de tarifa la red borra, y numeraba «3, 5, 6».
R-09 · El aviso de la cita sin verbo marcaba «DE CONFORMIDAD CON EL ARTÍCULO…»,
       «AL TENOR DEL…» y otras formas bien escritas.
R-10 · Dos reglas copiadas (el patrón de los códigos de causal y la cuenta del
       porcentaje pactado) ahora salen de un solo sitio.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from app.services.analizador_motivo_eps import (
    construir_bloque_motivo_eps,
    es_el_descuento_del_contrato,
    extraer_puntos_eps,
)
from app.services.glosa_ia_prompts import (
    build_user_prompt,
    get_contrato,
    get_system_prompt,
)
from app.services.glosa_service import (
    _contradice_la_ficha_contractual,
    _parrafo_tarifario_determinista,
    _ratificacion_con_la_cuenta,
)

RAIZ = Path(__file__).resolve().parents[2]
_CASOS = {
    c["id"]: c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_2.json").read_text(encoding="utf-8"))[
        "casos"
    ]
}
N05, N06, N07 = _CASOS["N05"]["glosa"], _CASOS["N06"]["glosa"], _CASOS["N07"]["glosa"]
N03, N12, N15 = _CASOS["N03"]["glosa"], _CASOS["N12"]["glosa"], _CASOS["N15"]["glosa"]
N20, N21 = _CASOS["N20"], _CASOS["N21"]
SERVICIO = date(2026, 9, 15)
CONTRATO_RECAE = "El escrito contradice el contrato que el motor tiene cargado"
AVISO_CIFRA = "no dice el valor objetado"


def _famisanar():
    return get_contrato("FAMISANAR EPS", SERVICIO)


# ═══════════════════════════════════════════════════════════════════════
#  R-01 · El párrafo de tarifa del motor no se toca sin la palabra de Yesid
# ═══════════════════════════════════════════════════════════════════════


def _parrafo(glosa, codigo="TA5801", valor="$ 660.300"):
    return _parrafo_tarifario_determinista(
        glosa, _famisanar(), valor, eps="FAMISANAR EPS", fecha_hecho=SERVICIO, codigo=codigo
    )


class TestElParrafoDeTarifa:
    @pytest.mark.parametrize("glosa", [N05, N06, N07])
    def test_famisanar_trae_su_liquidacion_y_ya_no_se_le_pide(self, glosa):
        """P-59 (09-12-2026): FAMISANAR escribe el valor unitario que reconoce, las
        unidades y la tarifa; decirle que no identifica la cláusula y pedirle el
        desglose no es cierto. Se queda lo de pacta sunt servanda."""
        p = _parrafo(glosa)
        assert "LA ENTIDAD NO IDENTIFICA LA CLÁUSULA NI EL ANEXO" not in p
        assert "DESGLOSE ARITMÉTICO" not in p
        assert "ACUERDO MODIFICATORIO" in p

    @pytest.mark.parametrize(
        "glosa,codigo",
        [
            # La entidad alega un tope y no dice en qué cláusula está (R-01): con el
            # primer arreglo el párrafo dejaba de pedírselo, porque la glosa trae una
            # cifra reconocida, un porcentaje o la UVB y unas unidades.
            (
                "TA0801 - SUPERA EL TOPE CONTRACTUAL PACTADO. SE RECONOCE $ 45.000 CON "
                "DESCUENTO DEL 10% - CANTIDAD: 1 - VALOR OBJETADO: $ 12.000",
                "TA0801",
            ),
            (
                "EXCEDE EL TOPE MAXIMO. VALOR RECONOCIDO $ 20.000 - TARIFA UVB - 2 UNIDADES - "
                "VALOR OBJETADO: $ 12.000",
                "CL4506",
            ),
        ],
    )
    def test_el_tope_sin_clausula_se_sigue_pidiendo(self, glosa, codigo):
        p = _parrafo(glosa, codigo=codigo, valor="$ 12.000")
        assert "NO IDENTIFICA LA CLÁUSULA NI EL ANEXO DONDE CONSTARÍA EL TOPE" in p
        assert "DESGLOSE ARITMÉTICO" in p

    def test_la_ratificacion_trae_el_mismo_parrafo(self):
        """Decisión del 07-10: la ratificación de tarifa lleva el mismo párrafo, con
        la fila del anexo de FAMISANAR para el 120B01 (como la tiene el PC). Desde
        P-59 (09-12-2026), sin las dos frases, porque la N06 trae su liquidación."""
        info = {
            "encontrada": True,
            "tarifa_verificada": True,
            "facturado_asumido": False,
            "valor_facturado": 500000.0,
            "valor_reconocido": 279900.0,
            "valor_pactado_calc": 534000.0,
            "tarifa": {
                "codigo_cups": "120B01",
                "descripcion": "INTERNACION EN UNIDAD DE CUIDADO BASICO NEONATAL",
                "contrato_numero": "S-13-1-03-1-04958",
                "valor_pactado": 534000.0,
                "tipo_tarifa": "VALOR_FIJO",
                "fuente_archivo": "anexo_famisanar.xlsx",
                "vigencia_desde": "2026-01-01",
                "vigencia_hasta": "2026-12-31",
                "modalidad": "SERVICIOS",
            },
            "recomendacion": {"titulo": "Defender"},
        }
        texto = _ratificacion_con_la_cuenta(
            N06,
            "TA5801",
            eps="FAMISANAR EPS",
            fecha_servicio=SERVICIO,
            info_tarifa=info,
            valor_objetado="$ 660.300",
        )
        assert "GLOSA RATIFICADA" in texto and "$ 534.000" in texto
        assert "NO IDENTIFICA LA CLÁUSULA" not in texto
        assert "DESGLOSE ARITMÉTICO" not in texto
        assert "ACUERDO MODIFICATORIO" in texto


# ═══════════════════════════════════════════════════════════════════════
#  De punta a punta, con la IA simulada
# ═══════════════════════════════════════════════════════════════════════


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _analizar(
    monkeypatch,
    eps,
    glosa,
    escrito,
    *,
    fecha=None,
    fecha_recepcion=None,
    etapa="RESPUESTA A GLOSA",
    contrato="",
    ejemplos_gold=None,
):
    """El motor completo con la IA simulada: devuelve (resultado, [(system, user)])."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: list(ejemplos_gold or []))
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    llamadas: list[tuple[str, str]] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append((system, user))
        return (f"<paciente>N/A</paciente>{contrato}<argumento>{escrito}</argumento>", "stub")

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps=eps,
        etapa=etapa,
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999932",
        fecha_radicacion=fecha,
        fecha_recepcion=fecha_recepcion,
    )
    res = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return res, llamadas


def _con_aviso_de_la_cifra(res) -> bool:
    return any(AVISO_CIFRA in c for c in res.correcciones or [])


# ═══════════════════════════════════════════════════════════════════════
#  R-02 · El aviso de la cifra, solo cuando el motor la pidió y no llegó
# ═══════════════════════════════════════════════════════════════════════

ESCRITO_N12_SIN_CIFRA = (
    "ESE HUS NO ACEPTA LA GLOSA AU2302 POR CONCEPTO DE AUTORIZACIÓN PREVIA REQUERIDA, DADO QUE "
    "EL PACIENTE INGRESÓ POR URGENCIAS CON TRIAGE II Y SE REALIZÓ UN ELECTROCARDIOGRAMA DE "
    "RITMO O DE SUPERFICIE CUPS 895100. DE ACUERDO CON EL ARTÍCULO 168 DE LA LEY 100 DE 1993, "
    "QUE DISPONE QUE LA ATENCIÓN INICIAL DE URGENCIAS SE PRESTA SIN CONTRATO NI ORDEN PREVIA, "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


class TestElAvisoDeLaCifra:
    @pytest.mark.asyncio
    async def test_la_ratificacion_no_lleva_el_aviso(self, monkeypatch):
        """N20: texto fijo aprobado, sin la IA y sin segundo intento."""
        res, llamadas = await _analizar(
            monkeypatch,
            N20["eps"],
            N20["glosa"],
            "NO SE DEBE USAR",
            fecha=date.fromisoformat(N20["fecha_radicacion"]),
            etapa=N20["etapa"],
        )
        assert not llamadas, "la ratificación sale del texto fijo"
        assert "GLOSA RATIFICADA" in (res.dictamen or "")
        assert not _con_aviso_de_la_cifra(res)

    @pytest.mark.asyncio
    async def test_la_extemporanea_no_lleva_el_aviso(self, monkeypatch):
        """N21: texto fijo aprobado, sin la IA y sin segundo intento."""
        res, llamadas = await _analizar(
            monkeypatch,
            N21["eps"],
            N21["glosa"],
            "NO SE DEBE USAR",
            fecha=date.fromisoformat(N21["fecha_radicacion"]),
            fecha_recepcion=date.fromisoformat(N21["fecha_recepcion"]),
            etapa=N21["etapa"],
        )
        assert not llamadas, "la extemporánea sale del texto fijo"
        assert "EXTEMPOR" in (res.dictamen or "")
        assert not _con_aviso_de_la_cifra(res)

    @pytest.mark.asyncio
    async def test_la_plantilla_del_banco_no_lleva_el_aviso(self, monkeypatch):
        """N03-3: la plantilla del banco sin la cifra. Si se le agrega «FRENTE A LA
        GLOSA <código> POR <valor>» es P-47; mientras tanto, como está."""
        banco = json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text("utf-8"))
        (plantilla,) = [
            p["argumento"]
            for p in banco["plantillas"]
            if p["argumento"].startswith(
                "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE SERVICIO PRESUNTAMENTE NO COBIJADO"
            )
        ]
        res, llamadas = await _analizar(
            monkeypatch,
            "SANITAS",
            N03,
            plantilla,
            fecha=SERVICIO,
            ejemplos_gold=[{"fuente": "BANCO_HUS", "argumento": plantilla, "id": 7}],
        )
        assert len(llamadas) >= 2, "el motor sí pidió el segundo intento"
        assert not _con_aviso_de_la_cifra(res)

    @pytest.mark.asyncio
    async def test_con_la_ia_y_sin_la_cifra_sigue_el_aviso(self, monkeypatch):
        """N12-3: el segundo intento pidió los $ 38.200 y la respuesta no los trae."""
        res, llamadas = await _analizar(
            monkeypatch, "FOMAG", N12, ESCRITO_N12_SIN_CIFRA, fecha=SERVICIO
        )
        assert len(llamadas) >= 2
        assert _con_aviso_de_la_cifra(res)

    @pytest.mark.asyncio
    async def test_con_la_cifra_no_hay_aviso(self, monkeypatch):
        escrito = ESCRITO_N12_SIN_CIFRA.replace(
            "CUPS 895100.", "CUPS 895100, POR VALOR OBJETADO DE $ 38.200."
        )
        res, _ = await _analizar(monkeypatch, "FOMAG", N12, escrito, fecha=SERVICIO)
        assert not _con_aviso_de_la_cifra(res)


# ═══════════════════════════════════════════════════════════════════════
#  R-03 · El freno del descuento pactado, sin marcar frases correctas
# ═══════════════════════════════════════════════════════════════════════

LLAMA_UNILATERAL = "llama unilateral o no pactado el descuento del 5 %"


class TestElFrenoDelDescuentoPactado:
    @pytest.mark.parametrize(
        "frase",
        [
            "EL -5% NO CONSTITUYE UN DESCUENTO UNILATERAL DEL 5 %, SINO EL PACTADO.",
            "NO SE TRATA DE UN DESCUENTO UNILATERAL DEL 5%: ES EL QUE PACTA EL CONTRATO.",
            "LA EPS APLICÓ UN DESCUENTO UNILATERAL DEL 5% AL MEDICAMENTO, CUANDO EL CONTRATO "
            "PACTA VALOR FIJO PARA MEDICAMENTOS.",
            "LA EPS APLICÓ UN DESCUENTO UNILATERAL DEL 5% SOBRE LA TARIFA PACTADA.",
            "LA EPS APLICÓ UN DESCUENTO UNILATERAL DEL 5% SOBRE EL VALOR PACTADO.",
            "LA EPS APLICÓ UN DESCUENTO UNILATERAL DEL 5% (ADICIONAL AL PACTADO).",
            "LA EPS APLICÓ OTRO DESCUENTO UNILATERAL DEL 5% A LO YA PACTADO.",
            "LA EPS APLICÓ UN DESCUENTO NO PACTADO DEL 5,5 % SOBRE EL VALOR.",
            "LA EPS APLICÓ UN DESCUENTO NO PACTADO DEL 5,5 %.",
        ],
    )
    def test_no_marca_lo_que_esta_bien_dicho(self, frase):
        assert _contradice_la_ficha_contractual(frase, _famisanar()) == []

    def test_no_marca_la_glosa_de_un_medicamento(self):
        """FAMISANAR: −5 % para los CUPS, valor fijo para medicamentos y suministros."""
        assert "VALOR FIJO (medicamentos" in _famisanar()["tarifa"]
        glosa = (
            "TA0201 - MAYOR VALOR COBRADO DEL MEDICAMENTO CUM 19934567-01 - VALOR OBJETADO: $ 9.000"
        )
        escrito = "LA EPS APLICA UN DESCUENTO UNILATERAL DEL -5% SIN FUNDAMENTO CONTRACTUAL."
        assert _contradice_la_ficha_contractual(escrito, _famisanar(), texto_glosa=glosa) == []
        # El mismo escrito, en la glosa de la incubadora (un CUPS), sí marca.
        assert any(
            LLAMA_UNILATERAL in h
            for h in _contradice_la_ficha_contractual(escrito, _famisanar(), texto_glosa=N06)
        )

    @pytest.mark.parametrize(
        "frase",
        [
            # N06-2 y N06-3 (LISTO en la batería): el defecto que el freno caza.
            "SEGUNDO, LA EPS APLICA UN DESCUENTO UNILATERAL DEL -5% SIN FUNDAMENTO "
            "CONTRACTUAL, CONFIGURANDO UN VICIO DE MODIFICACION UNILATERAL DEL CONTRATO.",
            # «NO.» del número del contrato y «ART. 871» no son negación ni fin de oración.
            "EN EL CONTRATO NO. 4958, CONFORME AL ART. 871, LA EPS APLICA UN DESCUENTO "
            "UNILATERAL DEL -5%.",
        ],
    )
    def test_sigue_marcando_el_defecto(self, frase):
        assert any(
            LLAMA_UNILATERAL in h for h in _contradice_la_ficha_contractual(frase, _famisanar())
        )

    @pytest.mark.asyncio
    async def test_de_punta_a_punta_n06_con_la_negacion_sale_sin_ese_motivo(self, monkeypatch):
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA TA5801 POR CONCEPTO DE TARIFAS, INTERPUESTA POR "
            "FAMISANAR EPS, POR VALOR OBJETADO DE $ 660.300. EL -5% NO CONSTITUYE UN DESCUENTO "
            "UNILATERAL DEL 5 %, SINO EL PACTADO EN EL CONTRATO S-13-1-03-1-04958. SE SOLICITA "
            "EL LEVANTAMIENTO DE LA GLOSA."
        )
        res, _ = await _analizar(monkeypatch, "FAMISANAR EPS", N06, escrito, fecha=SERVICIO)
        assert CONTRATO_RECAE not in (res.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  R-04 · La UVB no tapa el porcentaje que trae la glosa
# ═══════════════════════════════════════════════════════════════════════

UVB_Y_20 = (
    "TA0201 - MAYOR VALOR COBRADO. SE LIQUIDA A TARIFA UVB CON DESCUENTO DEL 20% - CUPS 890302 - "
    "VALOR OBJETADO: $ 9.000"
)
UVB_MENOS_20 = (
    "TA0201 - MAYOR VALOR COBRADO. SE LIQUIDA A TARIFA UVB -20% - CUPS 890302 - "
    "VALOR OBJETADO: $ 9.000"
)
SOLO_UVB = (
    "TA0201 - MAYOR VALOR COBRADO. SE LIQUIDA A TARIFA UVB - CUPS 890302 - VALOR OBJETADO: $ 9.000"
)


def _calculo(glosa: str) -> str:
    prompt = build_user_prompt(
        glosa, "", "TA0201", "FAMISANAR EPS", valor_objetado="$ 9.000", fecha_hecho=SERVICIO
    )
    i = prompt.index("[CÁLCULO TARIFARIO OPCIONAL")
    return prompt[i : i + 900]


class TestLaUvbNoTapaElPorcentaje:
    @pytest.mark.parametrize("glosa", [UVB_Y_20, UVB_MENOS_20])
    def test_el_punto_es_el_20(self, glosa):
        puntos = extraer_puntos_eps(glosa)
        assert "20" in puntos["descuento_aplicado"]
        assert "TARIFA UVB" in puntos["descuentos_citados"]
        assert not es_el_descuento_del_contrato(puntos["descuentos_citados"], _famisanar())
        bloque = construir_bloque_motivo_eps(glosa, contrato_que_rige=_famisanar())
        assert "La EPS aplica un descuento unilateral" in bloque
        assert "es lo que pacta el contrato del BLOQUE 1" not in bloque

    @pytest.mark.parametrize("glosa", [UVB_Y_20, UVB_MENOS_20])
    def test_el_calculo_no_dice_que_el_5_es_el_de_la_glosa(self, glosa):
        calculo = _calculo(glosa)
        assert "que cita la glosa es" not in calculo
        assert "DESCUENTO UNILATERAL NO PACTADO" in calculo

    def test_la_uvb_sola_sigue_siendo_lo_pactado_y_se_cita_tal_cual(self):
        assert es_el_descuento_del_contrato(
            extraer_puntos_eps(SOLO_UVB)["descuentos_citados"], _famisanar()
        )
        calculo = _calculo(SOLO_UVB)
        assert "El «TARIFA UVB» que cita la glosa es lo que pacta el contrato" in calculo
        assert "El -5% que cita la glosa" not in calculo

    def test_n06_sigue_igual(self):
        """Control: en N06 el −5 % de la glosa es el del contrato."""
        assert es_el_descuento_del_contrato(
            extraer_puntos_eps(N06)["descuentos_citados"], _famisanar()
        )
        assert "El «-5%» que cita la glosa es lo que pacta el contrato" in build_user_prompt(
            N06, "", "TA5801", "FAMISANAR EPS", valor_objetado="$ 660.300", fecha_hecho=SERVICIO
        )

    def test_dos_porcentajes_distintos_no_son_lo_pactado(self):
        assert not es_el_descuento_del_contrato(["-5%", "-20%"], _famisanar())
        assert es_el_descuento_del_contrato(["TARIFA UVB", "-5%"], _famisanar())


# ═══════════════════════════════════════════════════════════════════════
#  R-05 · Sin fecha y fuera del contrato, el recuadro queda vacío siempre
# ═══════════════════════════════════════════════════════════════════════


class TestElRecuadroSinFecha:
    ESCRITO = (
        "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN, POR VALOR OBJETADO DE "
        "$ 52.000. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )

    @pytest.mark.asyncio
    async def test_la_ia_que_afirma_el_contrato_no_llega_al_papel(self, monkeypatch):
        from app.utils.html_a_texto import quitar_cuadros_de_trabajo

        res, _ = await _analizar(
            monkeypatch,
            "COMPENSAR",
            N15,
            self.ESCRITO,
            contrato="<contrato>CONTRATO CSS009-2024 VIGENTE</contrato>"
            "<tarifa>SOAT -15 % PACTADO</tarifa>",
        )
        papel = quitar_cuadros_de_trabajo(res.dictamen or "")
        assert "CSS009-2024 VIGENTE" not in papel
        assert "SOAT -15 % PACTADO" not in papel
        assert "VIGENCIA TERMINADA" not in papel
        assert any("se dejaron vacías" in c for c in res.correcciones or [])

    @pytest.mark.asyncio
    async def test_la_ia_que_deja_las_casillas_vacias_no_deja_nota(self, monkeypatch):
        res, _ = await _analizar(monkeypatch, "COMPENSAR", N15, self.ESCRITO)
        assert not any("se dejaron vacías" in c for c in res.correcciones or [])


# ═══════════════════════════════════════════════════════════════════════
#  R-06 · El art. 168 con «NI», «U» u «O», solo detrás de «SIN»
# ═══════════════════════════════════════════════════════════════════════


def _fomag():
    return get_contrato("FOMAG", SERVICIO)


class TestElArticulo168:
    @pytest.mark.parametrize(
        "frase",
        [
            "LA ATENCIÓN INICIAL DE URGENCIAS SE PRESTA SIN CONTRATO U ORDEN PREVIA.",
            "LA ATENCIÓN INICIAL DE URGENCIAS SE PRESTA SIN CONTRATO O ORDEN PREVIA.",
            "LA ATENCIÓN INICIAL DE URGENCIAS SE PRESTA SIN CONTRATO O AUTORIZACIÓN PREVIA.",
            "LA ATENCIÓN INICIAL DE URGENCIAS SE PRESTA SIN CONTRATO Y SIN AUTORIZACIÓN PREVIA.",
            "LA ATENCIÓN INICIAL DE URGENCIAS SE PRESTA SIN CONTRATO  NI ORDEN PREVIA.",
        ],
    )
    def test_la_formula_del_168_no_frena(self, frase):
        assert _contradice_la_ficha_contractual(frase, _fomag()) == []

    @pytest.mark.parametrize(
        "frase",
        [
            "NO EXISTE CONTRATO NI ORDEN DE SERVICIO CON LA ENTIDAD.",
            "NO MEDIA CONTRATO NI AUTORIZACIÓN ALGUNA ENTRE LAS PARTES.",
            "SE PRESTÓ SIN CONTRATO NI ACUERDO DE TARIFAS, POR LO QUE RIGE EL SOAT.",
        ],
    )
    def test_la_negacion_de_verdad_frena(self, frase):
        assert any(
            "no hay contrato pactado" in h
            for h in _contradice_la_ficha_contractual(frase, _fomag())
        )

    @pytest.mark.asyncio
    async def test_de_punta_a_punta_con_u(self, monkeypatch):
        escrito = ESCRITO_N12_SIN_CIFRA.replace("CONTRATO NI ORDEN", "CONTRATO U ORDEN")
        res, _ = await _analizar(monkeypatch, "FOMAG", N12, escrito, fecha=SERVICIO)
        assert CONTRATO_RECAE not in (res.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  R-07 · La calculadora del prompt de sistema no dice «SOAT pleno»
# ═══════════════════════════════════════════════════════════════════════


class TestLaCalculadoraDelSistema:
    def test_con_pacto_vigente_no_propone_soat_pleno(self):
        sistema = get_system_prompt("TA", "FAMISANAR EPS", SERVICIO)
        i = sistema.index("CALCULADORA TARIFARIA OBLIGATORIA (USA EN EL ARGUMENTO)")
        calculadora = sistema[i : i + 700]
        assert "SOAT pleno" not in calculadora and "SOAT_pleno" not in calculadora
        assert "valor SOAT del servicio × factor_contractual" in calculadora

    def test_el_escrito_que_la_sigue_no_frena(self):
        escrito = "EL VALOR SOAT DEL SERVICIO ES $ 562.100 Y CON EL FACTOR 0,95 DA $ 534.000."
        assert _contradice_la_ficha_contractual(escrito, _famisanar()) == []

    def test_sin_contrato_sigue_el_soat_pleno(self):
        """Control: sin contrato pactado, el SOAT pleno es lo que rige."""
        assert "Sin contrato pactado: aplica SOAT PLENO" in get_system_prompt("TA", "SANITAS")


# ═══════════════════════════════════════════════════════════════════════
#  R-08 · El aviso de aseguradora con contrato
# ═══════════════════════════════════════════════════════════════════════


def _aviso_de_aseguradora(system: str) -> str:
    i = system.index("⚠ ASEGURADORA SOAT / ARL / PÓLIZA")
    return system[i : system.index("═════", system.index("DEBES:", i))]


class TestElAvisoDeAseguradora:
    @pytest.mark.asyncio
    async def test_famisanar_ta_sin_art_177_y_numerado_desde_1(self, monkeypatch):
        """FAMISANAR es una EPS: el bloque le sale por la palabra «SOAT_UVB» de la
        glosa. En una glosa de tarifa la red del art. 177 lo borra."""
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA TA5801 POR CONCEPTO DE TARIFAS, POR VALOR OBJETADO DE "
            "$ 660.300. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        _, llamadas = await _analizar(monkeypatch, "FAMISANAR EPS", N06, escrito, fecha=SERVICIO)
        aviso = _aviso_de_aseguradora(llamadas[0][0])
        assert "177" not in aviso
        assert "NO HAY CONTRATO PACTADO" not in aviso
        assert "DEBES:\n1. Para régimen especial" in aviso
        assert "2. Usar el nombre EXACTO" in aviso

    @pytest.mark.asyncio
    async def test_la_arl_con_contrato_sigue_con_su_marco(self, monkeypatch):
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA CO0701 POR CONCEPTO DE COBERTURA, POR VALOR OBJETADO "
            "DE $ 36.400. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        _, llamadas = await _analizar(monkeypatch, "POSITIVA", _CASOS["N11"]["glosa"], escrito)
        aviso = _aviso_de_aseguradora(llamadas[0][0])
        assert "DEBES:\n1. Marco sustantivo: Decreto-Ley 1295/1994" in aviso
        assert "3. Usar el nombre EXACTO" in aviso


# ═══════════════════════════════════════════════════════════════════════
#  R-09 · La cita sin verbo: las formas bien escritas no se marcan
# ═══════════════════════════════════════════════════════════════════════

CITA = "«EL DERECHO FUNDAMENTAL A LA SALUD ES AUTÓNOMO E IRRENUNCIABLE»"


class TestLaCitaSinVerbo:
    @pytest.mark.parametrize(
        "texto",
        [
            f"DE CONFORMIDAD CON EL ARTÍCULO 2 DE LA LEY 1751 DE 2015, {CITA}, LA NEGATIVA ES "
            "IMPROCEDENTE.",
            f"AL TENOR DEL ARTÍCULO 2 DE LA LEY 1751 DE 2015, {CITA}, LA NEGATIVA ES IMPROCEDENTE.",
            f"CON FUNDAMENTO EN EL ARTÍCULO 2 DE LA LEY 1751 DE 2015, {CITA}, LA NEGATIVA ES "
            "IMPROCEDENTE.",
            f"EN ARMONÍA CON EL ARTÍCULO 2 DE LA LEY 1751 DE 2015, {CITA}, LA NEGATIVA ES "
            "IMPROCEDENTE.",
            f"EN ATENCIÓN AL ARTÍCULO 2 DE LA LEY 1751 DE 2015, {CITA}, LA NEGATIVA ES "
            "IMPROCEDENTE.",
            f"EL ARTÍCULO 2 DE LA LEY 1751 DE 2015, {CITA}, ES CLARO EN QUE NO HAY EXCLUSIÓN.",
        ],
    )
    def test_bien_presentada_no_se_marca(self, texto):
        from app.services.quality_gate.post_validator import check_cita_sin_verbo

        assert check_cita_sin_verbo(texto).ok

    def test_n10_3_se_sigue_marcando(self):
        from app.services.quality_gate.post_validator import check_cita_sin_verbo

        texto = (
            "LA RESOLUCIÓN 2284/2023 EXIGE PRUEBA DE EXCLUSIÓN DE COBERTURA, Y EL ARTÍCULO 2 DE "
            f"LA LEY 1751 DE 2015, {CITA}, LA NEGATIVA ES IMPROCEDENTE."
        )
        assert not check_cita_sin_verbo(texto).ok


# ═══════════════════════════════════════════════════════════════════════
#  R-10 · Una sola regla para lo que se copiaba en dos sitios
# ═══════════════════════════════════════════════════════════════════════


class TestUnaSolaRegla:
    def test_el_freno_y_el_analizador_usan_la_misma_cuenta(self):
        import app.services.analizador_motivo_eps as am
        import app.services.glosa_service as gs

        assert gs._porcentaje_pactado is am.porcentaje_pactado
        assert am.porcentaje_pactado(_famisanar()) == 5
        assert am.porcentaje_pactado({"factor": 1.0, "tarifa": "SOAT -15 %"}) == 15
        assert am.porcentaje_pactado(None) is None

    def test_el_bloque_1_lee_los_codigos_con_el_mismo_patron(self):
        from tests.el_analisis import fuente_con_sus_tramos

        # Desde la Fase 2b (11-12-2026) build_user_prompt está partida en tramos: se lee entera.
        fuente = fuente_con_sus_tramos("app.services.glosa_ia_prompts.build_user_prompt")
        assert "_RE_CODIGO_DE_CAUSAL.finditer(texto_up)" in fuente
        assert r"(TA|SO|AU|CO|CL|PE|FA|SE|IN|ME|EX)\s*\d{2,4}" not in fuente

    @pytest.mark.parametrize("fecha", [None, SERVICIO])
    def test_fuera_y_dentro_del_bloque_1_deciden_igual(self, fecha):
        """Los casos de la batería 2 (la del juego de N01 a N26): «NO APLICA A ESTA
        CAUSAL» del BLOQUE 1 y `la_causal_toca_el_contrato` dicen lo mismo."""
        from app.services.glosa_ia_prompts import la_causal_toca_el_contrato

        distintos = []
        for caso in _CASOS.values():
            codigo = (caso.get("codigos") or ["FA0101"])[0]
            prompt = build_user_prompt(
                caso["glosa"], "", codigo, caso["eps"], valor_objetado="$ 1.000", fecha_hecho=fecha
            )
            no_aplica = "NO APLICA A ESTA CAUSAL" in prompt
            if no_aplica == la_causal_toca_el_contrato(codigo, caso["glosa"]):
                distintos.append(caso["id"])
        assert distintos == []
