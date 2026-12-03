"""La cobertura del plan de beneficios la mira el motor, en la norma (24-11-2026, G-60).

FAMISANAR objeta con CO0701 y CO0601 los medicamentos y los insumos de una
hospitalización («SERVICIO SIN COBERTURA OMEPRAZOL…», «…JERINGA DESECHABLES 5ML»):
239 grupos del libro del 17-11, todos a la IA, que escribía «está incluido en el
Plan de Beneficios» sin mirarlo. Yesid: «si claro revisar en normatima que todo
tenga la cobertura».

Ahora el motor busca cada medicamento en el Anexo 1 de la Resolución 2765 de 2025
(por su nombre o por el ATC de su CUM en el INVIMA) y cada insumo lo defiende con
el art. 53. Con los 239 grupos reales, el motor arma 236 escritos. Los 3 que no
arma son los que no se pueden afirmar sin más:
- dos filas con condiciones: el bicarbonato, «no efervescentes», y la dextrosa
  «A.D.», con su aclaración;
- un procedimiento bajo CO0601.

Esos los escribe la IA con lo que el motor encontró (P-253,
`test_la_ia_recibe_lo_que_encontro_el_motor.py`).

Los textos de las glosas son los del libro del 17-11 (sin datos de pacientes).
"""

from __future__ import annotations

import asyncio
import json

import pytest

from app.services import cobertura_pbs as C
from app.services.citation_verifier import verificar_citas

OBS_MED = (
    "CO0701 Los medicamentos o APME relacionados en los soportes de cobro no están incluidos "
    "en la respectiva cobertura SERVICIO SIN COBERTURA {nombre} CÓDIGO U{codigo} VALOR "
    "UNITARIO FACTURADO POR IPS$200"
)
OBS_DISP = (
    "CO0601 Los dispositivos médicos que vienen relacionados o justificados en los soportes de "
    "cobro no están incluidos en la respectiva cobertura SERVICIO SIN COBERTURA {codigo} "
    "{nombre} CÓDIGO VALOR UNITARIO FACTURADO POR IPS $ 700$1400"
)


def glosa_med(codigo: str, descripcion: str, nombre: str, valor: str = "$ 200") -> str:
    """El texto de un renglón como lo arma la caja de conceptos."""
    return (
        f"CO0701 - Medicamentos o APME no incluidos en la cobertura. - CUPS {codigo} - "
        f"{descripcion} - Valor objetado: {valor} - " + OBS_MED.format(nombre=nombre, codigo=codigo)
    )


def glosa_disp(codigo: str, descripcion: str, valor: str = "$ 1.400") -> str:
    return (
        f"CO0601 - Dispositivos médicos no incluidos en la cobertura. - CUPS {codigo} - "
        f"{descripcion} - Valor objetado: {valor} - "
        + OBS_DISP.format(nombre=descripcion, codigo=codigo)
    )


OMEPRAZOL = glosa_med("41072-10", "OMEPRAZOL CAP X 20 MG", "OMEPRAZOL (FC) CAPSULA 20 MG")
JERINGA = glosa_disp("FMQ0177-1", "JERINGA DESECHABLES 5ML")


class TestLosDatos:
    def test_el_anexo_1_esta_completo(self):
        a = C.anexo()
        assert [f["n"] for f in a["a1"]] == list(range(1, 1133))
        assert [f["n"] for f in a["a2"]] == list(range(1133, 1212))
        assert [f["n"] for f in a["a3"]] == list(range(1212, 1222))
        assert [f["n"] for f in a["b"]] == list(range(1222, 1226))
        assert a["rige"] == "2026-01-01"

    def test_la_seccion_a2_se_reviso_en_la_imagen(self):
        a2 = C.anexo()["a2"]
        assert all(f.get("revisada_en_la_imagen") for f in a2)
        assert {f["atc"]: f["n"] for f in a2}["A02BC"] == 1134
        # Las dos con condiciones, tal como se ven en la página 70 y 72.
        cond = {f["n"] for f in a2 if f["financiacion"] != C.FINANCIACION_GENERAL}
        assert cond == {1148, 1184}

    def test_las_filas_corregidas_dicen_donde_se_vieron(self):
        a1 = {f["n"]: f for f in C.anexo()["a1"]}
        assert a1[657]["principio_activo"] == "LIDOCAÍNA"
        assert a1[657]["corregido_mirando_la_pagina"] == 55
        assert a1[657]["leido_en_el_escaneo"].startswith("□")

    def test_el_invima_da_el_atc_del_cum(self):
        atcs, principios = C._del_invima("41072")
        assert ("A02BC01", "OMEPRAZOL") in atcs
        assert any("OMEPRAZOL" in p for p in principios)


class TestElMedicamento:
    @pytest.mark.parametrize(
        "codigo, descripcion, nombre, seccion, n",
        [
            (
                "53560-5",
                "ACETAMINOFEN TAB X 500 MG",
                "ACETAMINOFEN (GF) TABLETA POR 500 MG",
                "A1",
                10,
            ),
            ("41072-10", "OMEPRAZOL CAP X 20 MG", "OMEPRAZOL (FC) CAPSULA 20 MG", "A2", 1134),
            (
                "19950452-109",
                "HEPARINA DE BAJO PESO MOLECULAR ENOXAPARINA AMP",
                "ENOXAPARINA (CLENOX) SOLUCION INYECTABLE 40 MG",
                "A2",
                1145,
            ),
            (
                "29523-5",
                "SOLUCION SALINA NORMAL BOLSA X 500 ML",
                "CLORURO DE SODIO AL 0.9% USP (BTX) SOLUCION INYECTABLE",
                "A1",
                979,
            ),
            (
                "32606-2",
                "SOLUCION LACTATO DE RINGER BOLSA X 500ML",
                "LACTATO DE RINGER (BXT) SOLUCION INYECTABLE",
                "A1",
                626,
            ),
            (
                "19969105-7",
                "PIPERACILINA TAZOBACTAM AMP X 4.5 GR",
                "PIPERACILINA-TAZOBACTAM (VIT) 4.5 G POLVO",
                "A2",
                1168,
            ),
            (
                "20044615-4",
                "CALCIO 600 MG + VITAMINA D 200 UI TAB",
                "CARBONATO DE CALCIO / VITAMINA D3 (OROCAL D) TABLETA",
                "A1",
                196,
            ),
        ],
    )
    def test_cada_uno_en_su_fila(self, codigo, descripcion, nombre, seccion, n):
        h = C.fila_del_medicamento(codigo, descripcion, nombre)
        assert h and (h.fila.seccion, h.fila.n) == (seccion, n)
        assert h.fila.sin_condiciones

    def test_la_sal_que_exige_la_fila_se_comprueba(self):
        """Art. 33, parágrafo 2: «CEFTRIAXONA (SAL SÓDICA)» solo para esa sal. El
        INVIMA registra la del CUM 20104687 como ceftriaxona disódica."""
        h = C.fila_del_medicamento(
            "20104687-2", "CEFTRIAXONA AMP X 1 GR", "CEFTRIAXONA (VCF) POLVO"
        )
        assert h and h.fila.n == 235
        # Sin un CUM que lo diga y sin la sal en el nombre, no se afirma.
        assert (
            C.fila_del_medicamento("", "CEFTRIAXONA AMP X 1 GR", "CEFTRIAXONA (VCF) POLVO") is None
        )

    def test_sin_sal_en_la_fila_vale_cualquier_sal(self):
        h = C.fila_del_medicamento(
            "20013906-1", "MORFINA CLORHIDRATO AMP X 10 MG/ML", "MCE-MORFINA SULFATO (FNE)"
        )
        assert h and h.fila.nombre == "MORFINA"

    @pytest.mark.parametrize(
        "descripcion,nombre",
        [
            # Una tableta: nada en la factura dice que no sea efervescente.
            ("BICARBONATO DE SODIO TAB X 500 MG", "BICARBONATO DE SODIO (PRC) TABLETA"),
            # Dice «efervescente»: la fila no lo financia.
            ("BICARBONATO DE SODIO SOBRE", "BICARBONATO DE SODIO (PRC) GRANULADO EFERVESCENTE"),
        ],
        ids=["tableta", "efervescente"],
    )
    def test_una_fila_con_condiciones_no_se_afirma(self, descripcion, nombre):
        """Sin una prueba de la factura de que la condición se cumple, no se afirma."""
        h = C.fila_del_medicamento("20004032-4", descripcion, nombre)
        assert h and h.fila.n == 974 and not h.fila.sin_condiciones
        assert C.escrito(glosa_med("20004032-4", descripcion, nombre), "FAMISANAR EPS") is None

    def test_la_ampolla_cumple_la_fila_de_las_formas_no_efervescentes(self):
        """HUS0000577566 (FAMISANAR, 25-11-2026): el bicarbonato en ampolla lo escribió
        la IA, genérico y sin la fila. La fila 974 financia «… FORMAS FARMACÉUTICAS NO
        EFERVESCENTES», y una presentación inyectable no es efervescente."""
        r = C.escrito(
            glosa_med(
                "20004032-4",
                "BICARBONATO DE SODIO AMP X 10 MEQ/10 ML",
                "BICARBONATO DE SODIO (PRC) SOLUCION INYECTABLE AMPOLLA POR 10 MEQ/10ML",
            ),
            "FAMISANAR EPS",
        )
        assert r is not None
        assert (
            "N.° 974: SODIO BICARBONATO, EN TODAS LAS CONCENTRACIONES Y FORMAS FARMACÉUTICAS "
            "NO EFERVESCENTES" in r["argumento"]
        )
        assert (
            "UNA PRESENTACIÓN INYECTABLE, QUE NO ES UNA FORMA FARMACÉUTICA EFERVESCENTE"
            in (r["argumento"])
        )
        assert r["filas_del_anexo"] == "Anexo 1, A1, n.° 974 (p. 64)"

    @pytest.mark.parametrize(
        "texto,es",
        [
            ("BICARBONATO DE SODIO AMP X 10 MEQ/10 ML", True),
            ("SOLUCION INYECTABLE AMPOLLA POR 10 MEQ/10ML", True),
            ("CEFTRIAXONA VIAL X 1 G", True),
            ("BICARBONATO DE SODIO TAB X 500 MG", False),
            ("TABLETA EFERVESCENTE", False),
            ("AMPOLLA EFERVESCENTE", False),
            ("CHAMPU X 120 ML", False),
        ],
    )
    def test_presentacion_inyectable(self, texto, es):
        assert C.presentacion_inyectable(texto) is es

    def test_un_nombre_que_no_coincide_no_se_adivina(self):
        assert C.fila_del_medicamento("", "PRODUCTO RARO TAB", "PRODUCTO RARO (XX)") is None
        # «DEXTROSA AL 10%» no es ninguna fila: hay «DEXTROSA EN AGUA DESTILADA» y
        # combinaciones, y no se escoge una.
        assert C.fila_del_medicamento("", "DEXTROSA AL 10% BOLSA", "DEXTROSA AL 10% (BXT)") is None

    def test_la_dextrosa_a_d_es_la_347_pero_no_la_escribe_el_motor_solo(self):
        """25-11-2026 (P-253): «A.D.» es «en agua destilada», la fila 347. Su
        aclaración (remite al art. 49) la deja fuera del escrito que el motor arma
        solo, que exige una fila sin aclaración (G-60); la escribe la IA con el dato."""
        h = C.fila_del_medicamento(
            "", "DEXTROSA A.D. AL 10% BOLSA X 500ML", "DEXTROSA AL 10% (BXT)"
        )
        assert h and h.fila.n == 347 and not h.fila.sin_condiciones

    def test_el_cum_de_otro_medicamento_no_cuenta(self):
        """El ATC del INVIMA solo vale si el expediente es de ese medicamento."""
        assert (
            C.fila_del_medicamento("41072-10", "PRODUCTO INVENTADO TAB", "PRODUCTO INVENTADO")
            is None
        )

    def test_los_numeros_de_una_vitamina_no_se_cortan(self):
        assert C.nombres_del_producto("VITAMINA B12 AMP") == ["VITAMINA B12"]
        assert C.nombres_del_producto("ONDANSETRON AMP X 8MG/4ML") == ["ONDANSETRON"]


class TestLaObservacion:
    def test_la_de_famisanar(self):
        assert C.observacion_de_cobertura(
            OBS_MED.format(nombre="OMEPRAZOL (FC)", codigo="41072-10")
        )

    @pytest.mark.parametrize(
        "obs",
        [
            "CO0601 SE OBJETAN INSUMOS INCLUIDOS DENTRO DE LA TARIFA INTEGRAL DE LA ESTANCIA$7000",
            "CO0701 MEDICAMENTO SIN COBERTURA, REQUIERE MIPRES",
            "CO0701 SIN COBERTURA, NO SE EVIDENCIA AUTORIZACIÓN",
            "CO0701 SIN COBERTURA POR TOPE SOAT",
        ],
    )
    def test_si_habla_de_otra_cosa_no_le_toca(self, obs):
        assert not C.observacion_de_cobertura(obs)


class TestElEscrito:
    def test_el_medicamento(self):
        e = C.escrito(OMEPRAZOL, "FAMISANAR EPS")
        assert e
        t = e["argumento"]
        assert t.startswith("ESE HUS NO ACEPTA LA GLOSA CO0701 APLICADA POR CONCEPTO DE COBERTURA")
        assert "EL MEDICAMENTO FACTURADO NO ESTÁ INCLUIDO" in t
        assert "ANEXO 1, SECCIÓN A2, N.° 1134: TODOS LOS PRINCIPIOS ACTIVOS" in t
        assert "PÁGINA" not in t  # el control de folios la toma por un folio
        assert "CÓDIGO ATC ES A02BC01 (OMEPRAZOL)" in t
        assert "RESOLUCIÓN 2765 DEL 30 DE DICIEMBRE DE 2025" in t
        assert "EL PAGO DEL VALOR OBJETADO DE $ 200" in t
        assert e["filas_del_anexo"] == "Anexo 1, A2, n.° 1134 (p. 70)"

    def test_el_dispositivo(self):
        e = C.escrito(JERINGA, "FAMISANAR EPS")
        assert e
        t = e["argumento"]
        assert "EL DISPOSITIVO MÉDICO FACTURADO NO ESTÁ INCLUIDO" in t
        assert "JERINGA DESECHABLES 5ML, CÓDIGO FMQ0177-1 DE LA FACTURA" in t
        assert "ARTÍCULO 53" in t and C.ART_53 in t
        # La jeringa es de administrar medicamentos: va el parágrafo del art. 40.
        assert "PARÁGRAFO DEL ARTÍCULO 40" in t

    def test_un_insumo_que_no_es_de_administracion_no_lleva_el_40(self):
        e = C.escrito(glosa_disp("FMQ0054-1", "VENDA ELASTICA 5 X 5 YARDAS"), "FAMISANAR EPS")
        assert e and "ARTÍCULO 40" not in e["argumento"]

    def test_un_procedimiento_bajo_co0601_no_se_contesta_como_insumo(self):
        assert (
            C.escrito(glosa_disp("5DS004S1", "DERECHOS DE SALA DE YESOS"), "FAMISANAR EPS") is None
        )

    def test_una_excepcion_expresa_no_se_contesta(self):
        assert C.escrito(glosa_disp("FMQ9999", "SILLA DE RUEDAS ESTANDAR"), "FAMISANAR EPS") is None

    @pytest.mark.parametrize("texto", [OMEPRAZOL, JERINGA])
    def test_todas_sus_citas_pasan_el_control(self, texto):
        r = verificar_citas(C.escrito(texto, "FAMISANAR EPS")["argumento"])
        assert r.get("issues") in (None, []), r.get("issues")
        assert r["ok"] == r["total_citas"] > 0

    @pytest.mark.parametrize(
        "texto",
        [
            OMEPRAZOL,
            JERINGA,
            glosa_disp("FMQ0054-1", "VENDA ELASTICA 5 X 5 YARDAS"),
        ],
    )
    def test_el_recuadro_cita_lo_mismo_que_el_escrito(self, texto):
        """P-298 (03-12-2026): el recuadro «FUNDAMENTO NORMATIVO» citaba siempre las cinco
        normas, también las de dispositivos en un caso de medicamentos y al revés."""
        e = C.escrito(texto, "FAMISANAR EPS")
        assert e
        t, normas = e["argumento"], e["normas"].split("|")
        assert normas[:2] == [C.NORMA_VIGENCIA, C.NORMA_ART_14]
        recuadro = " ".join(normas)
        for articulo in ("33", "50", "53", "40"):
            en_el_escrito = f"ARTÍCULO {articulo}" in t
            en_el_recuadro = f"art. {articulo}" in recuadro
            assert en_el_escrito == en_el_recuadro, (articulo, normas)
        assert (C.NORMA_ANEXO_1 in normas) == (e["medicamentos"] > 0)

    def test_con_medicamentos_y_dispositivos_van_los_dos(self):
        por_nombre = type("Hallazgo", (), {"por": "nombre"})()
        normas = C.normas_del_escrito([{"hallazgo": por_nombre}], [{"administracion": True}])
        assert normas == [
            C.NORMA_VIGENCIA,
            C.NORMA_ART_14,
            C.NORMA_ART_33,
            C.NORMA_ANEXO_1,
            C.NORMA_ART_53_Y_40,
        ]

    def test_un_caso_de_solo_dispositivos_no_cita_los_medicamentos(self):
        normas = C.escrito(JERINGA, "FAMISANAR EPS")["normas"].split("|")
        assert normas == [C.NORMA_VIGENCIA, C.NORMA_ART_14, C.NORMA_ART_53_Y_40]
        venda = glosa_disp("FMQ0054-1", "VENDA ELASTICA 5 X 5 YARDAS")
        normas = C.escrito(venda, "FAMISANAR EPS")["normas"].split("|")
        assert normas == [C.NORMA_VIGENCIA, C.NORMA_ART_14, C.NORMA_ART_53]

    def test_los_articulos_citados_estan_en_la_biblioteca(self):
        from app.services.normativa_completa import _TODAS_LAS_NORMAS

        arts = _TODAS_LAS_NORMAS["RESOLUCION 2765 DE 2025"]["articulos"]
        for n, texto in (("14", C.ART_14), ("53", C.ART_53), ("50", C.ART_50)):
            assert texto[:80].lower() in arts[n]["texto"].lower()


# ── El motor completo, con la IA de mentira ────────────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


ESCRITO_DE_LA_IA = (
    "ESE HUS NO ACEPTA LA GLOSA. EL SERVICIO ESTÁ INCLUIDO EN EL PLAN DE BENEFICIOS. SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _analizar(monkeypatch, glosa: str, *, eps: str = "FAMISANAR EPS", anio: int | None = 2026):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services.quality_gate.orchestrator import QualityGateResult
    from tests.test_services.rips_de_prueba import rips_de

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    rips = rips_de(f"{anio}-10-02") if anio else None
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips)
    monkeypatch.setattr(
        gs, "_primera_fecha_del_rips", lambda data: rips.primera_fecha if rips else None
    )
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    llamadas: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append(user)
        return (f"<accion>DEFENDER_TOTAL</accion><argumento>{ESCRITO_DE_LA_IA}</argumento>", "stub")

    async def fake_qg(**kwargs):
        llamadas.append(kwargs.get("user_prompt", ""))
        return QualityGateResult(estado="APROBADO", dictamen_final=ESCRITO_DE_LA_IA, score_final=90)

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999945",
        fecha_radicacion="2026-11-10",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, llamadas


class TestElMotorCompleto:
    def test_con_el_servicio_de_2026_lo_escribe_el_motor(self, monkeypatch):
        r, llamadas = _analizar(monkeypatch, OMEPRAZOL)
        assert not llamadas, "la cobertura del Anexo 1 no tenía que pasar por la IA"
        assert "ANEXO 1, SECCIÓN A2, N.° 1134" in r.dictamen
        assert "texto_fijo" in (r.modelo_ia or "")
        assert r.accion_ia == "DEFENDER_TOTAL"
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo

    def test_el_insumo_tambien(self, monkeypatch):
        r, llamadas = _analizar(monkeypatch, JERINGA)
        assert not llamadas
        assert "ARTÍCULO 53" in r.dictamen
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo

    def test_con_el_servicio_de_2025_escribe_la_ia(self, monkeypatch):
        """Para 2025 rige la Res. 2718 de 2024, que el motor no tiene cargada."""
        r, llamadas = _analizar(monkeypatch, OMEPRAZOL, anio=2025)
        assert llamadas
        assert "SECCIÓN A2, N.° 1134" not in r.dictamen

    def test_sin_saber_el_anio_escribe_la_ia(self, monkeypatch):
        r, llamadas = _analizar(monkeypatch, OMEPRAZOL, anio=None)
        assert llamadas

    def test_con_un_regimen_propio_escribe_la_ia(self, monkeypatch):
        """La Policía no tiene el plan de las EPS (MG-11)."""
        r, llamadas = _analizar(monkeypatch, OMEPRAZOL, eps="POLICIA NACIONAL")
        assert llamadas
        assert "SECCIÓN A2, N.° 1134" not in r.dictamen

    def test_el_bloque_vive_en_la_cadena_de_textos_fijos(self):
        import inspect

        from app.services.glosa_service import GlosaService

        fuente = inspect.getsource(GlosaService.analizar)
        assert '"CO_PLAN_DE_BENEFICIOS": "DEFENDER_TOTAL"' in fuente
        assert "_anio_del_plan == 2026" in fuente


def test_el_archivo_del_anexo_es_json_valido():
    with open(C._DATOS / C.ARCHIVO_DEL_ANEXO, encoding="utf-8") as fh:
        datos = json.load(fh)
    assert datos["financiacion_general"] == C.FINANCIACION_GENERAL
