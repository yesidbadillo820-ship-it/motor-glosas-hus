"""SO21: el motor busca en los PDF radicados el número de autorización que trae el RIPS
(16-12-2026, HUS0000585496, SANITAS).

Yesid, ese día: «la idea es que esos de soportes lea realmente los soportes que se tienen
identifique que efectivamente este eso que estan reclamando que no esta cuando no se
encuentre por ningun lado o archivo diga esta peticion de soporte no se encuentra por ningun
archivo».

En las tres SO2103 de esa factura el motor buscó el soporte genérico de las SO (el resultado,
la descripción quirúrgica, la hoja de gasto) y el escrito nombró esas páginas; la IA agregó
que el número de autorización «HA SIDO VALIDADO POR EL SISTEMA DE INTEROPERABILIDAD». Ahora
se busca lo que la glosa objeta: el número de autorización del RIPS
(`autorizacion_del_rips`).

El documento, el nombre del paciente y los números de autorización son inventados.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from types import SimpleNamespace

import pytest

from app.services import autorizacion_del_rips as A
from app.services import ubicacion_soportes as U
from app.services.catalogo_glosas import soportes_que_pide
from app.services.rips_fechas_atencion import fechas_de_datos

PACIENTE = "(CEDULA DE CIUDADANIA, 1000000001, PEDRO PABLO PRUEBA PRUEBA)"
CAUSAL = (
    "SO2103 - El número de la autorización de servicios y tecnologías en salud incluido en el "
    "RIPS no corresponde al servicio o tecnología prestada o facturada"
)
URETRORRAFIA = (
    f"{CAUSAL} - CUPS 584103 - URETRORRAFIA PERINEAL - Valor objetado: $ 2.981.300 - GLOSA "
    f"CALCULADA- Afiliado - Tipo y Numero de Identificacion del Afiliado: {PACIENTE}, Fecha "
    "Atencion: (10/10/2026), Procedimiento: (584103)"
)
DOS_SERVICIOS = (
    f"{CAUSAL} - la misma glosa en 2 renglones de la factura: "
    "CUPS 584103 URETRORRAFIA PERINEAL ($ 2.981.300); "
    "CUPS 571210 CISTOSTOMIA VIA ABIERTA ($ 1.701.500) - Valor objetado: $ 4.682.800 - GLOSA "
    f"CALCULADA- Afiliado - Tipo y Numero de Identificacion del Afiliado: {PACIENTE}"
)
NUMERO = "5251-313608762"
PDE = "PDE_900006037_HUS999999.pdf"
FEV = "FEV_900006037_HUS999999.pdf"


def _rips(*autorizaciones, archivo="Rips_HUS999999.json", problema=""):
    return SimpleNamespace(autorizaciones=tuple(autorizaciones), archivo=archivo, problema=problema)


def _radicados(*leidos, sin_texto=0):
    nombres = [n for n, _ in leidos]
    return {
        "leidos": list(leidos),
        "en_el_servidor": len(nombres) + sin_texto,
        "sin_texto": sin_texto,
        "sin_leer": 0,
        "motivo": None,
        "nombres": nombres,
    }


CON_EL_CODIGO = "AUTORIZACION DE SERVICIOS N 313608762 PROCEDIMIENTO 584103 URETRORRAFIA"
SIN_EL_CODIGO = "SOLICITUD DE AUTORIZACION NUMERO 5251-313608762"
FACTURA = "FACTURA ELECTRONICA HUS999999 AUTORIZACION 313608762 584103"


def _busca(texto=URETRORRAFIA, radicados=None, rips=None, cups="584103"):
    return A.ubicar_la_autorizacion(
        texto,
        "SO2103",
        radicados if radicados is not None else _radicados((PDE, ["", CON_EL_CODIGO])),
        rips if rips is not None else _rips(("584103", NUMERO)),
        cups,
    )


# ── Lo que trae el RIPS ──────────────────────────────────────────────────────────────


class TestElRipsTraeLosNumerosDeAutorizacion:
    def test_de_cada_servicio_y_tal_como_viene(self):
        f = fechas_de_datos(
            {
                "numFactura": "HUS0000999999",
                "usuarios": [
                    {
                        "tipoDocumentoIdentificacion": "CC",
                        "numDocumentoIdentificacion": "1000000001",
                        "servicios": {
                            "procedimientos": [
                                {
                                    "codProcedimiento": "584103",
                                    "fechaInicioAtencion": "2026-10-10 06:00",
                                    "numAutorizacion": NUMERO,
                                },
                                # el mismo servicio dos veces: una sola vez
                                {"codProcedimiento": "584103", "numAutorizacion": NUMERO},
                            ],
                            "consultas": [{"codConsulta": "890701", "numAutorizacion": None}],
                            "medicamentos": [
                                {
                                    "codTecnologiaSalud": "20012345-01",
                                    "numAutorizacion": "998877665",
                                }
                            ],
                            "otrosServicios": [{"codTecnologiaSalud": "ABC1"}],
                        },
                    }
                ],
            }
        )
        assert f.autorizaciones == (
            ("890701", ""),
            ("584103", NUMERO),
            ("20012345-01", "998877665"),
            ("ABC1", ""),
        )

    def test_sin_servicios_no_hay_numeros(self):
        assert fechas_de_datos({"usuarios": []}).autorizaciones == ()


# ── El número y el código en una página ──────────────────────────────────────────────


class TestElNumeroEnLaPagina:
    @pytest.mark.parametrize(
        "pagina",
        [
            "AUTORIZACION 313608762",
            "AUTORIZACION 5251-313608762",
            "AUTORIZACION 5251313608762",
            "AUTORIZACION 313 608 762",
            "N 313608762 DEL 10/10/2026",
            # pegado a otro número con un espacio (la factura electrónica lo trae así)
            "AUTORIZACION 313608762 584103",
            "584103 313608762",
        ],
    )
    def test_las_ultimas_nueve_cifras_en_cualquier_forma(self, pagina):
        assert A.esta_en(pagina, NUMERO)

    @pytest.mark.parametrize("pagina", ["AUTORIZACION 313608761", "3136087621", "", "SIN NUMERO"])
    def test_otro_numero_no_es_ese(self, pagina):
        assert not A.esta_en(pagina, NUMERO)

    def test_un_numero_corto_se_compara_entero(self):
        assert A.esta_en("AUTORIZACION 1234567 DEL", "1234567")
        assert not A.esta_en("AUTORIZACION 12345678", "1234567")

    @pytest.mark.parametrize("numero", ["0", "000000", "12345", "", "null"])
    def test_lo_que_no_es_un_numero_no_se_busca(self, numero):
        assert not A.se_puede_buscar(numero)
        assert not A.esta_en("AUTORIZACION 000000 12345", numero)

    def test_el_codigo_del_servicio_como_palabra_suelta(self):
        assert A.nombra_el_codigo("PROCEDIMIENTO 584103 URETRORRAFIA", "584103")
        assert not A.nombra_el_codigo("PROCEDIMIENTO 5841031", "584103")
        assert A.nombra_el_codigo("MEDICAMENTO 20012345-01", "20012345-01")

    @pytest.mark.parametrize("codigo", ["SO2101", "SO2102", "SO2103", "SO2104", "so 21 03"])
    def test_las_so21(self, codigo):
        assert A.le_toca(codigo)

    @pytest.mark.parametrize("codigo", ["SO2201", "SO0101", "CO2301", "AU0101", ""])
    def test_las_demas_no(self, codigo):
        assert not A.le_toca(codigo)


# ── Dónde está ───────────────────────────────────────────────────────────────────────


class TestDondeEstaLaAutorizacion:
    def test_en_el_pde_junto_al_codigo_se_nombra_y_no_hay_nada_que_revisar(self):
        r = _busca()
        (cita,) = r["ubicacion"]["citas"]
        assert cita["hallado"] and cita["archivo"] == PDE and cita["pagina"] == 2
        assert cita["tipo"] == "pde"
        assert cita["oracion"] == (
            f"LA AUTORIZACIÓN NÚMERO {NUMERO} OBRA EN EL ARCHIVO {PDE.upper()}, PÁGINA 2, DE "
            "LOS SOPORTES RADICADOS CON LA FACTURA."
        )
        assert "junto al código 584103" in cita["como_se_hallo"]
        assert r["notas"] == []
        assert "en la misma página que el código del servicio" in A.dato_para_la_ia(r)

    def test_gana_la_pagina_que_nombra_el_codigo(self):
        r = _busca(radicados=_radicados((PDE, [SIN_EL_CODIGO, CON_EL_CODIGO])))
        assert r["ubicacion"]["citas"][0]["pagina"] == 2

    def test_en_el_pde_sin_el_codigo_pide_confirmarlo_antes_de_radicar(self):
        r = _busca(radicados=_radicados((PDE, [SIN_EL_CODIGO])))
        assert r["ubicacion"]["citas"][0]["hallado"]
        (nota,) = r["notas"]
        assert "no nombra el código 584103" in nota and "antes de radicar" in nota

    def test_solo_en_la_factura_no_se_nombra_como_la_autorizacion(self):
        r = _busca(radicados=_radicados((FEV, [FACTURA]), (PDE, ["OTRA COSA"])))
        (cita,) = r["ubicacion"]["citas"]
        assert not cita["hallado"]
        assert cita["oracion"] == (
            f"EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA AUTORIZACIÓN NÚMERO {NUMERO}."
        )
        (nota,) = r["notas"]
        assert f"solo aparece en {FEV}, página 1" in nota

    def test_en_ningun_pdf_la_nota_dice_en_cuantos_se_busco(self):
        r = _busca(radicados=_radicados((FEV, ["NADA"]), (PDE, ["NADA"])))
        assert not r["ubicacion"]["citas"][0]["hallado"]
        assert "NO la halló" in A.dato_para_la_ia(r)
        # La nota de lo no hallado la pone el motor al escrito, como a todo soporte.
        _, notas = U.con_las_citas("ESE HUS NO ACEPTA LA GLOSA.", r["ubicacion"])
        (nota,) = notas
        assert nota.startswith(
            f"No se halló en los PDF radicados de la factura LA AUTORIZACIÓN NÚMERO {NUMERO}"
        )
        assert "Se buscó en los 2 PDF radicados de la factura." in nota
        assert "antes de radicar" in nota

    def test_sin_leer_los_pdf_no_dice_que_no_esta(self):
        r = _busca(radicados={})
        assert r["ubicacion"] is None
        assert "no pudo buscarla" in A.dato_para_la_ia(r)
        assert "NO la halló" not in A.dato_para_la_ia(r)

    def test_el_rips_sin_numero_para_ese_servicio(self):
        r = _busca(rips=_rips(("584103", "")))
        assert r["ubicacion"] is None
        assert "el RIPS NO trae número de autorización" in A.dato_para_la_ia(r)
        (nota,) = r["notas"]
        assert "no trae número de autorización para el servicio 584103" in nota
        assert "antes de radicar" in nota

    def test_el_servicio_que_no_esta_en_el_rips(self):
        r = _busca(rips=_rips(("999999", NUMERO)))
        (nota,) = r["notas"]
        assert "no está en el RIPS de la factura (Rips_HUS999999.json)" in nota

    def test_sin_los_numeros_del_rips_lo_dice(self):
        r = _busca(rips=_rips(problema="no se encontró el archivo"))
        (nota,) = r["notas"]
        assert nota.startswith("No se leyeron los números de autorización del RIPS")
        assert "(no se encontró el archivo)" in nota

    def test_un_numero_que_no_se_puede_buscar(self):
        r = _busca(rips=_rips(("584103", "0")))
        assert r["ubicacion"] is None
        assert "es muy corto para buscarlo" in r["notas"][0]

    def test_cada_servicio_de_un_grupo_con_su_numero(self):
        r = _busca(
            texto=DOS_SERVICIOS,
            rips=_rips(("584103", NUMERO), ("571210", "777666555")),
            radicados=_radicados(
                (PDE, [CON_EL_CODIGO, "AUTORIZACION 777666555 PROCEDIMIENTO 571210"])
            ),
        )
        citas = r["ubicacion"]["citas"]
        assert [(c["documento"], c["pagina"]) for c in citas] == [
            (f"LA AUTORIZACIÓN NÚMERO {NUMERO}", 1),
            ("LA AUTORIZACIÓN NÚMERO 777666555", 2),
        ]

    def test_lo_que_no_es_una_so21_no_se_toca(self):
        assert A.ubicar_la_autorizacion(URETRORRAFIA, "SO0101", _radicados(), _rips()) is None

    def test_el_paciente_no_va_a_la_ia(self):
        assert "PEDRO" not in A.dato_para_la_ia(_busca())
        assert "1000000001" not in A.dato_para_la_ia(_busca())


# ── El catálogo y la búsqueda de siempre ─────────────────────────────────────────────


class TestLaSo21NoPideLaHistoria:
    def test_pide_el_rips_y_la_autorizacion(self):
        assert soportes_que_pide("SO2103") == ("rips", "pde", "otros_procedimientos")

    def test_ya_no_busca_el_soporte_generico_de_las_so(self):
        # Era lo que nombraba la descripción quirúrgica y la hoja de gasto (HUS0000585496).
        assert U.documentos_que_busca_la_pantalla(URETRORRAFIA, "SO2103") == ()

    def test_la_so21_que_nombra_la_historia_la_sigue_buscando(self):
        glosa = "SO2101 - NO SE ADJUNTA LA HISTORIA CLINICA QUE SOPORTE LA ATENCION"
        assert U.documentos_que_busca_la_pantalla(glosa, "SO2101")[0] == ("LA HISTORIA CLÍNICA",)


# ── La nota de lo no hallado dice en cuántos PDF se buscó (todos los soportes) ───────


class TestEnCuantosSeBusco:
    def _por_que(self, **u):
        return U._por_que_no_se_hallo(u)

    def test_todos(self):
        assert self._por_que(pdf_en_el_servidor=9, pdf_leidos=9) == (
            "Se buscó en los 9 PDF radicados de la factura."
        )

    def test_uno(self):
        assert self._por_que(pdf_en_el_servidor=1, pdf_leidos=1) == (
            "Se buscó en el único PDF radicado de la factura."
        )

    def test_con_escaneados(self):
        texto = self._por_que(pdf_en_el_servidor=9, pdf_leidos=9, pdf_sin_texto=2)
        assert texto.startswith("Se buscó en 7 de los 9 PDF radicados de la factura.")
        assert "2 de los 9 PDF radicados son escaneados y no dan página." in texto

    def test_sin_pdf(self):
        assert self._por_que(pdf_en_el_servidor=0, pdf_leidos=0) == (
            "La factura no tiene PDF en el servidor de radicación."
        )


# ── El escrito: la oración no se repite y la ubicación de la IA se juzga ─────────────


class TestElEscrito:
    def test_si_ya_la_nombra_no_se_repite(self):
        u = _busca()["ubicacion"]
        escrito = "ESE HUS NO ACEPTA LA GLOSA. " + u["citas"][0]["oracion"]
        assert U.parrafo_que_agrega(escrito, u) == ""

    def test_si_no_la_nombra_el_motor_la_pone(self):
        u = _busca()["ubicacion"]
        assert u["citas"][0]["oracion"] in U.parrafo_que_agrega("ESE HUS NO ACEPTA LA GLOSA.", u)

    def test_la_ubicacion_que_hallo_el_motor_no_frena(self):
        u = _busca()["ubicacion"]
        escrito = f"LA AUTORIZACIÓN OBRA EN EL ARCHIVO {PDE}, PÁGINA 2, DE LOS SOPORTES."
        assert U.ubicaciones_sin_hallar(escrito, u) == []

    def test_otra_pagina_frena(self):
        u = _busca()["ubicacion"]
        escrito = f"LA AUTORIZACIÓN OBRA EN EL ARCHIVO {PDE}, PÁGINA 7, DE LOS SOPORTES."
        assert U.ubicaciones_sin_hallar(escrito, u)


# ── El motor completo ────────────────────────────────────────────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


ESCRITO_DE_LA_IA = (
    "ESE HUS NO ACEPTA LA GLOSA SO2103. EL NÚMERO DE AUTORIZACIÓN QUE REPORTA EL RIPS "
    "CORRESPONDE AL SERVICIO PRESTADO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _analizar(monkeypatch, radicados, rips):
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

    async def leer(factura):
        return radicados

    monkeypatch.setattr(U, "leer_sin_estorbar", leer)
    rips = SimpleNamespace(
        fecha_ingreso=datetime(2026, 10, 10, 6, 0),
        primera_fecha=datetime(2026, 10, 10, 3, 15),
        tipo_atencion="HOSPITALIZACION",
        urgencias=False,
        inicio_urgencias=None,
        **vars(rips),
    )
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips)
    monkeypatch.setattr(gs, "_primera_fecha_del_rips", lambda data: rips.primera_fecha.date())
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    prompts: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        prompts.append(system + "\n" + user)
        return (f"<accion>DEFENDER_TOTAL</accion><argumento>{ESCRITO_DE_LA_IA}</argumento>", "stub")

    async def fake_qg(**kwargs):
        prompts.append(kwargs.get("system_prompt", "") + "\n" + kwargs.get("user_prompt", ""))
        return QualityGateResult(estado="APROBADO", dictamen_final=ESCRITO_DE_LA_IA, score_final=90)

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps="ENTIDAD PROMOTORA DE SALUD SANITAS S.A.S",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=URETRORRAFIA,
        valor_aceptado="0",
        numero_factura="HUS0000999999",
        fecha_radicacion="2026-11-13",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, prompts


class TestElMotorCompleto:
    def test_hallada_la_ia_recibe_el_dato_y_el_escrito_la_nombra(self, monkeypatch):
        r, prompts = _analizar(
            monkeypatch,
            _radicados((FEV, ["NADA"]), (PDE, ["", CON_EL_CODIGO])),
            _rips(("584103", NUMERO)),
        )
        assert prompts
        assert any("EL NÚMERO DE AUTORIZACIÓN QUE OBJETA LA GLOSA" in p for p in prompts)
        assert f"LA AUTORIZACIÓN NÚMERO {NUMERO} OBRA EN EL ARCHIVO {PDE.upper()}, PÁGINA 2" in (
            r.dictamen
        )
        # Ya no nombra el soporte genérico de las SO.
        assert "DESCRIPCIÓN QUIRÚRGICA" not in r.dictamen
        assert "HOJA DE GASTO" not in r.dictamen
        assert "PEDRO" not in r.dictamen

    def test_no_hallada_el_gestor_lo_sabe(self, monkeypatch):
        r, _ = _analizar(
            monkeypatch, _radicados((FEV, ["NADA"]), (PDE, ["NADA"])), _rips(("584103", NUMERO))
        )
        assert f"EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA AUTORIZACIÓN NÚMERO {NUMERO}" in (
            r.dictamen
        )
        nota = next(c for c in r.correcciones if "LA AUTORIZACIÓN NÚMERO" in c)
        assert "No se halló en los PDF radicados de la factura" in nota
        assert "Se buscó en los 2 PDF radicados de la factura." in nota

    def test_sin_numero_en_el_rips_el_gestor_lo_sabe(self, monkeypatch):
        r, _ = _analizar(monkeypatch, _radicados((PDE, ["NADA"])), _rips(("584103", "")))
        assert any("no trae número de autorización" in c for c in r.correcciones)
