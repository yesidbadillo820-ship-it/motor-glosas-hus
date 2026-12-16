"""La prestación «no contratada» que se atendió por urgencias: el escrito lo arma el motor
(16-12-2026, HUS0000585496, SANITAS).

Yesid, ese día, después de corregir a mano 8 escritos de una sola factura: «imaginemos un
escenario donde tenga que responder 1000 glosas y cada glosa traiga de a 10 items por
glosas y que el motor me ponga a corregir a mano». Las validaciones de SANITAS
(«PRESTACION NO SE ENCUENTRA CONTRATADA», «NO EXISTE CONVENIO PARA EL PRESTADOR
INGRESADO») son mensajes fijos de su sistema; con la urgencia en el RIPS, el motor contesta
sin la IA, con el texto que pasó los frenos ese día (`sin_contrato_por_urgencias`).

El documento y el nombre del paciente son inventados.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from types import SimpleNamespace

import pytest

from app.services import sin_contrato_por_urgencias as S
from app.services.rips_fechas_atencion import fechas_de_datos

PACIENTE = "(CC, 1000000001, PEDRO PABLO PRUEBA PRUEBA)"
CAUSAL_CO = (
    "CO2301 - Los procedimientos no quirúrgicos relacionados en los soportes de cobro no están "
    "incluidos en la respectiva cobertura"
)


def _ficha(tipo: str, codigo: str, validacion: str | None) -> str:
    ficha = (
        f"Glosa Calculada Afiliado - Tipo y Numero de Identificacion del Afiliado: {PACIENTE}, "
        f"Fecha Atencion: (10/10/2026), {tipo}: ({codigo})"
    )
    return ficha + (f", Validacion: ({validacion})" if validacion else "")


def _renglon(cups: str, servicio: str, valor: str, tipo: str, codigo: str, validacion) -> str:
    return f"{CAUSAL_CO} - CUPS {cups} - {servicio} - Valor objetado: $ {valor} - " + _ficha(
        tipo, codigo, validacion
    )


COLOSTOMIA = _renglon(
    "461301", "COLOSTOMIA VIA ABIERTA", "3.185.000", "Procedimiento", "461301",
    "PRESTACION NO SE ENCUENTRA CONTRATADA",
)  # fmt: skip
REMIFENTANILO = _renglon(
    "1R1005521009100", "REMIFENTANILO AMP X 2 MG", "261.200", "Medicamento", "20297341-1",
    "NO EXISTE CONVENIO PARA EL PRESTADOR INGRESADO",
)  # fmt: skip
SIN_VALIDACION = _renglon(
    "461301", "COLOSTOMIA VIA ABIERTA", "3.185.000", "Procedimiento", "461301", None
)
GLUCOMETRIAS = (
    f"{CAUSAL_CO} - la misma glosa en 3 renglones de la factura: "
    "CUPS 903883H GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA ($ 4.700); "
    "CUPS 903883H GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA ($ 4.700); "
    "CUPS 903883H GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA ($ 4.700) - Valor objetado: $ 14.100 - "
    + _ficha("Procedimiento", "903883", "PRESTACION NO SE ENCUENTRA CONTRATADA")
)
# FAMISANAR no escribe una «Glosa Calculada»: esto lo sigue contestando quien lo contestaba.
DE_OTRA_ENTIDAD = (
    "CO0601 - Insumos no incluidos en la cobertura - CUPS 1982214-2 - DEXTROSA AL 10% - "
    "Valor objetado: $ 5.900 - SERVICIO SIN COBERTURA, NO SE ENCUENTRA CONTRATADO"
)

CON_URGENCIAS = SimpleNamespace(
    urgencias=True, inicio_urgencias=datetime(2026, 10, 10, 3, 15), archivo="Rips_HUS0000999.json"
)
SIN_URGENCIAS = SimpleNamespace(urgencias=False, inicio_urgencias=None, archivo="Rips_X.json")


def _escrito(texto: str, rips=CON_URGENCIAS, valor: str = "") -> dict | None:
    return S.escrito(texto, entidad="SANITAS", valor_objetado=valor, rips=rips)


class TestCuandoLoArmaElMotor:
    def test_con_la_urgencia_en_el_rips(self):
        e = _escrito(COLOSTOMIA, valor="3185000")
        assert e is not None and e["tipo"] == S.TIPO
        a = e["argumento"]
        assert a.startswith("ESE HUS NO ACEPTA LA GLOSA CO2301 POR $ 3.185.000.")
        assert "«PRESTACION NO SE ENCUENTRA CONTRATADA»" in a
        assert "COLOSTOMIA VIA ABIERTA (CÓDIGO 461301)" in a
        assert "EL AFILIADO INGRESÓ POR URGENCIAS." in a
        assert "LEY 100 DE 1993, ARTÍCULO 168" in a and "2.5.3.6.1" in a
        # Ni la fecha de la ficha ni «como consta en el RIPS»: lo frenan otras reglas; de
        # dónde salió la urgencia lo dice la nota de «Revise».
        assert "10/10/2026" not in a and "COMO CONSTA" not in a

    @pytest.mark.parametrize(
        "entidad, corto",
        [
            ("ENTIDAD PROMOTORA DE SALUD SANITAS S.A.S", "SANITAS"),
            ("SANITAS EPS", "SANITAS"),
            ("EPS SANITAS S.A.", "EPS SANITAS"),
            ("", "LA ENTIDAD"),
        ],
    )
    def test_el_nombre_de_la_entidad_sin_la_sociedad_ni_puntos(self, entidad, corto):
        # Con «S.A.S», la red de las oraciones partidas borraba «.S ANOTA…» (16-12).
        assert S.nombre_corto(entidad) == corto
        a = S.escrito(COLOSTOMIA, entidad=entidad, valor_objetado="", rips=CON_URGENCIAS)[
            "argumento"
        ]
        assert f"SOBRE EL AFILIADO, {corto} ANOTA" in a

    def test_sin_el_paciente(self):
        a = _escrito(COLOSTOMIA)["argumento"]
        assert "PEDRO" not in a and "1000000001" not in a

    def test_el_medicamento_sin_convenio(self):
        a = _escrito(REMIFENTANILO)["argumento"]
        assert "«NO EXISTE CONVENIO PARA EL PRESTADOR INGRESADO»" in a
        assert "(CÓDIGO 1R1005521009100)" in a
        # El valor sale del renglón si no llega el del formulario.
        assert "POR $ 261.200." in a

    def test_los_renglones_iguales_van_juntos_con_su_suma(self):
        a = _escrito(GLUCOMETRIAS)["argumento"]
        assert "(CÓDIGO 903883H), EN 3 RENGLONES" in a
        assert "POR $ 14.100." in a

    def test_la_nota_pide_confirmar_el_accidente_de_transito_antes_de_radicar(self):
        nota = _escrito(COLOSTOMIA)["correccion"]
        # «antes de radicar» la pone la pantalla en «Revise» (static/index.html).
        assert "antes de radicar" in nota and "accidente de tránsito" in nota
        assert "Rips_HUS0000999.json" in nota and "10-10-2026" in nota

    def test_las_normas_del_recuadro_son_las_del_escrito(self):
        normas = _escrito(COLOSTOMIA)["normas"].split("|")
        assert len(normas) == 3
        assert normas[0].startswith("Ley 100 de 1993, art. 168")


class TestCuandoNo:
    @pytest.mark.parametrize("rips", [None, SIN_URGENCIAS])
    def test_sin_la_urgencia_en_el_rips_escribe_la_ia(self, rips):
        assert _escrito(COLOSTOMIA, rips=rips) is None

    def test_sin_validacion_no_hay_nada_que_contestar_asi(self):
        assert _escrito(SIN_VALIDACION) is None

    def test_lo_que_no_es_una_glosa_calculada_no_se_toca(self):
        assert not S.le_toca(DE_OTRA_ENTIDAD)
        assert _escrito(DE_OTRA_ENTIDAD) is None

    def test_la_so2103_no_es_de_este_escrito(self):
        so = COLOSTOMIA.replace(CAUSAL_CO, "SO2103 - El número de la autorización no corresponde")
        assert _escrito(so) is None


class TestElEscritoPasaLosFrenos:
    """Lo mismo que se probó el 16-12 con los textos de «Corregir a mano»."""

    @pytest.mark.parametrize("texto", [COLOSTOMIA, REMIFENTANILO, GLUCOMETRIAS])
    def test_contesta_la_validacion_y_no_trae_codigos_sin_fuente(self, texto):
        from app.services import frenos_del_escrito as F
        from app.services.lo_que_pide_la_entidad import el_escrito_contesta, lo_que_echa_de_menos

        a = _escrito(texto)["argumento"]
        assert el_escrito_contesta(a, lo_que_echa_de_menos(texto))
        assert F.codigos_sin_fuente(a, texto) == []

    @pytest.mark.parametrize("texto", [COLOSTOMIA, REMIFENTANILO])
    def test_sus_citas_estan_en_la_biblioteca(self, texto):
        from app.services.citation_verifier import verificar_citas

        r = verificar_citas(
            f"<p>{_escrito(texto)['argumento']}</p>", eps="SANITAS", texto_glosa=texto
        )
        assert not r.get("tiene_problemas_graves"), r.get("issues")
        assert not [i for i in r.get("issues", []) if i.get("severidad") == "ALTA"]


def _rips(servicios: dict) -> dict:
    return {
        "numDocumentoIdObligado": "900006037",
        "numFactura": "HUS0000999999",
        "usuarios": [
            {
                "tipoDocumentoIdentificacion": "CC",
                "numDocumentoIdentificacion": "1000000001",
                "codSexo": "M",
                "fechaNacimiento": "1990-01-01",
                "servicios": servicios,
            }
        ],
    }


HOSPITALIZACION = {
    "fechaInicioAtencion": "2026-10-10 06:00",
    "fechaEgreso": "2026-10-20 14:30",
    "codDiagnosticoPrincipal": "S320",
}


class TestElRipsDiceSiHuboUrgencias:
    def test_con_urgencias_y_hospitalizacion(self):
        f = fechas_de_datos(
            _rips(
                {
                    "urgencias": [
                        {
                            "fechaInicioAtencion": "2026-10-10 03:15",
                            "codDiagnosticoPrincipal": "S320",
                        }
                    ],
                    "hospitalizacion": [HOSPITALIZACION],
                }
            ),
            archivo="Rips_HUS0000999999.json",
        )
        assert f.urgencias is True
        assert f.inicio_urgencias == datetime(2026, 10, 10, 3, 15)
        # La hospitalización sigue mandando para la fecha de ingreso.
        assert f.tipo_atencion == "HOSPITALIZACION"

    def test_sin_urgencias(self):
        f = fechas_de_datos(_rips({"hospitalizacion": [HOSPITALIZACION]}))
        assert f.urgencias is False and f.inicio_urgencias is None


# ── El motor completo: sin la IA cuando el RIPS trae la urgencia ─────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


ESCRITO_DE_LA_IA = (
    "ESE HUS NO ACEPTA LA GLOSA. LA PRESTACIÓN NO SE ENCUENTRA CONTRATADA PERO SE PRESTÓ. SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _analizar(monkeypatch, glosa: str, rips):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services.quality_gate.orchestrator import QualityGateResult

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    if rips is not None:
        rips = SimpleNamespace(
            fecha_ingreso=datetime(2026, 10, 10, 6, 0),
            primera_fecha=datetime(2026, 10, 10, 3, 15),
            tipo_atencion="HOSPITALIZACION",
            **vars(rips),
        )
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips)
    monkeypatch.setattr(
        gs, "_primera_fecha_del_rips", lambda data: rips.primera_fecha.date() if rips else None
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
        eps="ENTIDAD PROMOTORA DE SALUD SANITAS S.A.S",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999999",
        fecha_radicacion="2026-11-13",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, llamadas


class TestElMotorCompleto:
    def test_con_la_urgencia_lo_escribe_el_motor_y_queda_listo(self, monkeypatch):
        r, llamadas = _analizar(monkeypatch, COLOSTOMIA, CON_URGENCIAS)
        assert not llamadas, "con la urgencia en el RIPS no tenía que pasar por la IA"
        assert "«PRESTACION NO SE ENCUENTRA CONTRATADA»" in r.dictamen
        assert "texto_fijo" in (r.modelo_ia or "")
        assert r.accion_ia == "DEFENDER_TOTAL"
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo
        assert any("accidente de tránsito" in c for c in (r.correcciones or []))
        assert "PEDRO" not in r.dictamen

    def test_sin_la_urgencia_escribe_la_ia(self, monkeypatch):
        r, llamadas = _analizar(monkeypatch, COLOSTOMIA, SIN_URGENCIAS)
        assert llamadas
        assert "EL AFILIADO INGRESÓ POR URGENCIAS" not in r.dictamen

    def test_sin_rips_escribe_la_ia(self, monkeypatch):
        r, llamadas = _analizar(monkeypatch, COLOSTOMIA, None)
        assert llamadas


# ── MG-05 ampliada (Yesid, 16-12-2026): la urgencia que trae el RIPS ──────────────────
#
# «El art. 168 también viene al caso cuando el RIPS o la epicrisis de la factura muestran que
# la atención fue por urgencias, aunque la entidad no lo escriba.» Sigue siendo una sola
# regla: el prompt y la red reciben el mismo dato (`el_art_168_viene_al_caso`).

AU = (
    "AU0101 - Servicio sin autorización - CUPS 571210 - CISTOSTOMIA VIA ABIERTA - Valor "
    "objetado: $ 1.701.500 - SE OBJETA PORQUE NO CUENTA CON AUTORIZACION"
)
ESCRITO_CON_EL_168 = (
    "<p>ESE HUS NO ACEPTA LA GLOSA. LA ATENCIÓN INICIAL DE URGENCIAS «NO REQUIERE CONTRATO NI "
    "ORDEN PREVIA» (LEY 100 DE 1993, ARTÍCULO 168). SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA.</p>"
)


class TestMG05Ampliada:
    def test_la_regla_con_y_sin_la_urgencia_del_rips(self):
        from app.services.glosa_ia_prompts import el_art_168_viene_al_caso

        assert not el_art_168_viene_al_caso(COLOSTOMIA)  # la entidad no nombra la urgencia
        assert el_art_168_viene_al_caso(COLOSTOMIA, urgencia_del_rips=True)

    def test_si_la_entidad_dice_que_fue_programado_no_viene(self):
        from app.services.glosa_ia_prompts import el_art_168_viene_al_caso

        programado = COLOSTOMIA.replace("Validacion:", "PROCEDIMIENTO PROGRAMADO, Validacion:")
        assert not el_art_168_viene_al_caso(programado, urgencia_del_rips=True)

    def test_en_un_regimen_del_279_sigue_sin_venir(self):
        from app.services.glosa_ia_prompts import el_art_168_viene_al_caso, regimen_del_art_279

        regimen = regimen_del_art_279("FOMAG - FIDUPREVISORA", COLOSTOMIA)
        assert regimen, "la prueba necesita un régimen del art. 279"
        assert not el_art_168_viene_al_caso(COLOSTOMIA, regimen, urgencia_del_rips=True)

    def test_la_red_deja_la_cita_solo_con_la_urgencia_del_rips(self):
        from app.services.glosa_service import _neutralizar_art_168_fuera_de_contexto as red

        assert red(ESCRITO_CON_EL_168, texto_glosa=COLOSTOMIA, eps="SANITAS") != ESCRITO_CON_EL_168
        assert (
            red(ESCRITO_CON_EL_168, texto_glosa=COLOSTOMIA, eps="SANITAS", urgencia_del_rips=True)
            == ESCRITO_CON_EL_168
        )

    def test_el_prompt_de_una_au_lo_ofrece_solo_con_la_urgencia_del_rips(self):
        from app.services.glosa_ia_prompts import build_user_prompt

        kw = dict(texto_glosa=AU, contexto_pdf="", codigo="AU0101", eps="SANITAS")
        cita = "La atención inicial de urgencias debe ser prestada en forma obligatoria"
        assert cita not in build_user_prompt(**kw)
        assert cita in build_user_prompt(**kw, urgencia_del_rips=True)
