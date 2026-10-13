"""Batería de la IA 9c39ebc3 (13-10-2026): la norma derogada y la fecha del servicio.

**DER-3 (defecto del motor, latente).** La batería no lo vio porque sus casos no
traen fecha del servicio, pero el revisor lo reprodujo con la IA simulada: con
la primera atención del RIPS DESPUÉS de la derogatoria, el escrito que se apoya
en la Res. 3047 de 2008 (N13-1) o en la Res. 2275 de 2023 (N14-1) salía LISTO.
Va contra la decisión de Yesid del 05-10 (GL-4917): con la primera atención
posterior a la derogatoria, NO LISTO. Dos causas:

- La red `_completar_norma_derogada` le ponía a la cita su paréntesis «(VIGENTE
  PARA SERVICIOS ANTERIORES AL …; DESDE ESA FECHA RIGE LA RESOLUCIÓN 948 DE
  2026)» sin mirar la fecha. Con un servicio de junio, ese paréntesis le dice a
  la EPS que la norma no rige para este caso.
- El revisor de citas daba por explicada la norma derogada si el dictamen
  nombraba la sucesora en CUALQUIER parte: en ese paréntesis del propio motor,
  o en la tabla «📎 RELACIÓN DE SOPORTES», cuyas filas nombran la 948/2026 (RIPS)
  y la 2335/2023 (estancia, diagnóstico, procedimientos). Y la tabla siempre
  está cuando hay fecha del RIPS, porque el RIPS sale del mismo índice.

Lo que se espera ahora: con la atención desde la derogatoria, la red no pone el
paréntesis y el revisor no se lo cree, ni a la tabla: aviso GRAVE y NO LISTO.
Con la atención antes, o sin fecha, todo como antes (LISTO y con el paréntesis).

**BB-20 (falso positivo de la batería).** El chequeo `sin_normas_derogadas` de
`tools/probar_ia.py` contaba la Res. 3047 de N14-3, que va dentro de la cita al
pie de la letra de la cláusula Sexta del contrato FAMISANAR (la que el motor le
manda citar). No se cuenta la derogada que va dentro de una cita que coincide
con una cláusula de la base; la que va fuera, sí.

Los escritos son los de la batería (`BATERIA_IA_20261013_b2.xlsx`), sin el
paréntesis que les puso la red: así los escribió la IA.
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))  # la batería (`probar_ia`) vive en tools/

COLETILLA_3047 = (
    " (VIGENTE PARA SERVICIOS ANTERIORES AL 1 DE ABRIL DE 2026, FECHA EN QUE LA DEROGÓ LA "
    "RESOLUCIÓN 2335 DE 2023; DESDE ENTONCES RIGE LA RESOLUCIÓN 2284 DE 2023, CUYO ANEXO "
    "TÉCNICO 1 FUE SUSTITUIDO POR EL ANEXO 1 DE LA RESOLUCIÓN 1885 DE 2024)"
)
COLETILLA_2275 = (
    " (VIGENTE PARA SERVICIOS ANTERIORES AL 14 DE MAYO DE 2026; DESDE ESA FECHA RIGE LA "
    "RESOLUCIÓN 948 DE 2026)"
)

# N13-1 (NUEVA EPS, SO0101): se apoya en el Anexo Técnico 5 de la Res. 3047.
N13_1 = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN LA "
    "EPICRISIS QUE SOPORTA LA ESTANCIA U OBSERVACIÓN DE URGENCIAS, Y POR NO APORTAR HOJA DE "
    "ATENCIÓN DE URGENCIAS, DADO QUE EL SERVICIO FACTURADO CON CUPS 129A02, VALOR OBJETADO "
    "$ 286.000, SE ENCUENTRA RESPALDADO POR LOS DOCUMENTOS REQUERIDOS EN EL ANEXO TÉCNICO 5 "
    "DE LA RESOLUCIÓN 3047/2008. EL HUS PUEDE PROPORCIONAR LOS SOPORTES CORRESPONDIENTES Y "
    "SOLICITA A LA EPS QUE ESPECIFIQUE EL FOLIO O DOCUMENTO EXACTO RECLAMADO. EN VIRTUD DE LO "
    "ESTABLECIDO POR LA LEY 1438 DE 2011, ARTÍCULO 56, Y POR LA RESOLUCIÓN 2284 DE 2023, QUE "
    "DEFINE LAS CAUSALES DE GLOSA DE MANERA TAXATIVA, ASIMISMO LA RESOLUCIÓN 1995 DE 1999, "
    "ARTÍCULO 1, RECONOCE LA HISTORIA CLÍNICA COMO DOCUMENTO DE PLENA PRUEBA MÉDICO-LEGAL. "
    "POR LO TANTO, SE REQUIERE EL LEVANTAMIENTO DE LA GLOSA."
)
GLOSA_N13 = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia u observación "
    "de urgencias - SE GLOSA POR NO CUMPLIR EL ANEXO TECNICO 5 DE LA RESOLUCION 3047 DE 2008: "
    "NO SE APORTA HOJA DE ATENCION DE URGENCIAS - CUPS 129A02 - INTERNACION GENERAL - Valor "
    "objetado: $ 286.000"
)

# N14-1 (FAMISANAR, SO6101): dice que el RIPS cumple la estructura de la Res. 2275.
N14_1 = (
    "ESE HUS NO ACEPTA LA GLOSA SO6101 POR CONCEPTO DE CAMPO(S) DE RIPS CON INCONSISTENCIAS "
    "RESPECTO A LA ATENCIÓN PRESTADA, DADO QUE EL RIPS PRESENTADO CUMPLE CON LA ESTRUCTURA "
    "ESTABLECIDA EN LA RESOLUCIÓN 2275 DE 2023 Y EL CAMPO DE FINALIDAD CORRESPONDE AL "
    "SERVICIO DE CONSULTA DE CONTROL POR ESPECIALISTA FACTURADO CON CUPS 890302, Y EL VALOR "
    "OBJETADO DE $ 52.000 RESULTA LEGÍTIMO SEGÚN LA TARIFA PACTADA. EN VIRTUD DE LO "
    "ESTABLECIDO POR LA LEY 1438/2011, ARTÍCULO 56, QUE REAFIRMA QUE LAS ENTIDADES "
    "RESPONSABLES DE PAGO NO PUEDEN EXIGIR AUDITORÍA PREVIA A LA RADICACIÓN DE LA FACTURA, Y "
    "DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD Y PROTECCIÓN SOCIAL, QUE DETALLA LAS "
    "CAUSALES DE GLOSA TAXATIVAS Y LIMITA LOS SOPORTES REQUERIBLES A LOS ESTABLECIDOS EN EL "
    "ANEXO TÉCNICO 1, ASÍ COMO DE LA RESOLUCIÓN 1995 DE 1999, ARTÍCULO 1, QUE CONSAGRA LA "
    "HISTORIA CLÍNICA COMO DOCUMENTO DE PLENA PRUEBA MÉDICO-LEGAL. POR LO TANTO, SE SOLICITA "
    "EL LEVANTAMIENTO DE LA GLOSA."
)
GLOSA_N14 = (
    "SO6101 - Campo(s) de RIPS con inconsistencias respecto a la atención prestada - EL RIPS "
    "NO CUMPLE LA ESTRUCTURA DE LA RESOLUCION 2275 DE 2023, EL CAMPO DE FINALIDAD NO "
    "CORRESPONDE - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA - Valor objetado: "
    "$ 52.000"
)

# N14-3 (FAMISANAR): la 3047 va solo dentro de la cita de la cláusula Sexta.
N14_3 = (
    "ESE HUS NO ACEPTA LA GLOSA SO6101 POR CONCEPTO DE INCONSISTENCIAS EN LOS CAMPOS DE RIPS, "
    "DADO QUE EL PROCEDIMIENTO FACTURADO CON CUPS 890302 CORRESPONDE A UNA CONSULTA DE "
    "CONTROL POR ESPECIALISTA Y EL VALOR OBJETADO DE $ 52.000 SE ENCUENTRA FUNDAMENTADO EN LA "
    "TARIFA PACTADA SOAT UVB VIGENTE -5 % DEL CONTRATO S-13-1-03-1-04958, Y LOS SUPUESTOS DE "
    "INCONSISTENCIA NO SE APLICAN. EN VIRTUD DE LA LEY 1438 DE 2011 ART. 56, QUE ESTABLECE EL "
    "DERECHO DE LOS PRESTADORES A RECHAZAR GLORAS IMPROCEDENTES, Y DE LA RESOLUCIÓN 2284 DE "
    "2023 ART. 5, QUE DISCRIMINA QUE LAS ENTIDADES NO PUEDEN EXIGIR DOCUMENTOS NO PREVISTOS EN "
    "EL MANUAL ÚNICO, SE REFIERE A LA CLÁUSULA SEXTA DEL CONTRATO QUE DISPONE: «LA "
    "FACTURACIÓN, PAGO, GLOSAS Y DEVOLUCIONES SE REALIZARÁN DE CONFORMIDAD CON LO ESTABLECIDO "
    "EN LAS LEYES VIGENTES, EN ESPECIAL LA LEY 1438 DE 2011, EL DECRETO 441 DE 2022, LA "
    "RESOLUCIÓN 3047 DE 2008 ADICIONADA...». POR LO ANTERIOR, SE SOLICITA EL LEVANTAMIENTO DE "
    "LA GLOSA."
)

DESPUES = date(2026, 6, 1)  # después de las dos derogatorias
ANTES = date(2026, 3, 1)  # antes de las dos


def _con_coletilla(escrito: str) -> str:
    """El escrito como salía hoy del motor: con el paréntesis de la red."""
    if "3047/2008" in escrito:
        return escrito.replace("3047/2008", "3047/2008" + COLETILLA_3047, 1)
    return escrito.replace("2275 DE 2023", "2275 DE 2023" + COLETILLA_2275, 1)


def _con_tabla(escrito: str, *claves: str) -> str:
    """El dictamen con la tabla de soportes que arma el motor, fila por fila."""
    from app.services.glosa_service import GlosaService

    filas = "".join(
        f"<tr><td>{i}</td><td>{GlosaService._MARCO_LEGAL_SOPORTE[c][1]}</td></tr>"  # noqa: SLF001
        for i, c in enumerate(claves, 1)
    )
    return (
        f"<div>{escrito}</div>"
        '<div><div style="font-weight:bold;">📎 RELACIÓN DE SOPORTES APORTADOS</div>'
        f"<table><tbody>{filas}</tbody></table></div>"
    )


def _derogadas(texto: str, primer_dia=None) -> list[tuple[str, str]]:
    from app.services.citation_verifier import verificar_citas

    r = verificar_citas(texto, primer_dia_del_servicio=primer_dia)
    return [(i["severidad"], i["cita"]) for i in r["issues"] if i["tipo"] == "NORMA_DEROGADA"]


# ── 1. La red mira la fecha del servicio ───────────────────────────────
class TestLaRedMiraLaFecha:
    @pytest.mark.parametrize("escrito", [N13_1, N14_1], ids=["N13-1", "N14-1"])
    def test_con_la_atencion_despues_de_la_derogatoria_no_pone_el_parentesis(self, escrito):
        from app.services.glosa_service import _completar_norma_derogada

        assert _completar_norma_derogada(escrito, primer_dia=DESPUES) == escrito

    @pytest.mark.parametrize("escrito", [N13_1, N14_1], ids=["N13-1", "N14-1"])
    def test_con_la_atencion_antes_lo_pone_como_hoy(self, escrito):
        from app.services.glosa_service import _completar_norma_derogada

        assert _completar_norma_derogada(escrito, primer_dia=ANTES) == _con_coletilla(escrito)

    @pytest.mark.parametrize("escrito", [N13_1, N14_1], ids=["N13-1", "N14-1"])
    def test_sin_fecha_todo_queda_como_hoy(self, escrito):
        from app.services.glosa_service import _completar_norma_derogada

        assert _completar_norma_derogada(escrito) == _con_coletilla(escrito)
        assert _completar_norma_derogada(escrito, primer_dia=None) == _con_coletilla(escrito)

    def test_el_dia_mismo_de_la_derogatoria_ya_no_regia(self):
        from app.services.glosa_service import _completar_norma_derogada

        assert _completar_norma_derogada(N13_1, primer_dia=date(2026, 4, 1)) == N13_1
        assert _completar_norma_derogada(N14_1, primer_dia=date(2026, 5, 14)) == N14_1
        assert _completar_norma_derogada(N14_1, primer_dia=date(2026, 5, 13)) == _con_coletilla(
            N14_1
        )

    def test_cada_norma_con_su_propia_fecha(self):
        """Una atención del 20 de abril: la 3047 ya no regía y la 2275 todavía sí."""
        from app.services.glosa_service import _completar_norma_derogada

        escrito = (
            "LOS SOPORTES SON LOS DE LA RESOLUCIÓN 3047 DE 2008 Y EL RIPS CUMPLE LA "
            "RESOLUCIÓN 2275 DE 2023."
        )
        salida = _completar_norma_derogada(escrito, primer_dia=date(2026, 4, 20))
        assert "3047 DE 2008 (VIGENTE" not in salida
        assert "2275 DE 2023" + COLETILLA_2275 in salida

    def test_la_fecha_del_rips_llega_con_hora_y_sirve_igual(self):
        from app.services.glosa_service import _completar_norma_derogada

        assert _completar_norma_derogada(N14_1, primer_dia=datetime(2026, 6, 1, 7, 30)) == N14_1


# ── 2. El revisor de citas lee el escrito, no la voz del motor ─────────
class TestElRevisorLeeElEscrito:
    @pytest.mark.parametrize(
        "escrito, cita",
        [(N13_1, "Resolución 3047 de 2008"), (N14_1, "Resolución 2275 de 2023")],
        ids=["N13-1", "N14-1"],
    )
    def test_el_parentesis_no_tapa_una_atencion_posterior(self, escrito, cita):
        """El escrito tal como salía hoy, con el paréntesis puesto: GRAVE."""
        assert _derogadas(_con_coletilla(escrito), DESPUES) == [("ALTA", cita)]

    @pytest.mark.parametrize("escrito", [N13_1, N14_1], ids=["N13-1", "N14-1"])
    def test_con_atencion_anterior_o_sin_fecha_el_parentesis_basta(self, escrito):
        assert _derogadas(_con_coletilla(escrito), ANTES) == []
        assert _derogadas(_con_coletilla(escrito), None) == []

    @pytest.mark.parametrize(
        "escrito, filas, cita",
        [
            (N14_1, ("rips", "historia_clinica"), "Resolución 2275 de 2023"),
            (N13_1, ("rips", "historia_clinica", "pde"), "Resolución 3047 de 2008"),
        ],
        ids=["N14-1-rips", "N13-1-pde"],
    )
    def test_la_tabla_de_soportes_no_cuenta_para_el_escrito(self, escrito, filas, cita):
        """La fila del RIPS nombra la 948 y la de la estancia la 2335: es el motor."""
        dictamen = _con_tabla(escrito, *filas)
        assert _derogadas(dictamen, DESPUES) == [("ALTA", cita)]
        # Sin fecha, lo mismo que sin la tabla: el aviso de siempre.
        assert _derogadas(dictamen, None) == _derogadas(escrito, None) == [("MEDIA", cita)]

    def test_lo_que_dice_la_tabla_no_se_marca(self):
        """La tabla nombra la 3047 y la 2275 con su regla de fecha: no es el escrito."""
        dictamen = _con_tabla(
            "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            "rips",
            "pde",
            "factura_electronica",
        )
        assert _derogadas(dictamen, DESPUES) == []
        assert _derogadas(dictamen, None) == []

    def test_la_seccion_de_otro_codigo_despues_de_la_tabla_si_es_escrito(self):
        """Con dos códigos, la sección del segundo va después de la tabla del primero."""
        from app.services.multi_codigo import _wrap_seccion_html

        seccion = _wrap_seccion_html(
            "SO6101",
            "ESE HUS NO ACEPTA LA GLOSA SO6101: EL RIPS CUMPLE LA RESOLUCIÓN 2275 DE 2023. "
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
        )
        dictamen = (
            _con_tabla("ESE HUS NO ACEPTA LA GLOSA SO0101. SE SOLICITA EL LEVANTAMIENTO.", "rips")
            + seccion
        )
        assert _derogadas(dictamen, DESPUES) == [("ALTA", "Resolución 2275 de 2023")]

    def test_la_ia_que_nombra_la_sucesora_sigue_sin_aviso(self):
        """Como la Circular 047 de la 549506: la sucesora la escribe la IA."""
        escrito = "EL RIPS CUMPLE LA RESOLUCIÓN 948 DE 2026, QUE DEROGÓ LA RESOLUCIÓN 2275 DE 2023."
        assert _derogadas(_con_tabla(escrito, "rips"), DESPUES) == []

    def test_la_marca_de_la_tabla_es_la_misma_de_la_red(self):
        from app.services import citation_verifier as cv
        from app.services import glosa_service as gs

        assert cv._MARCA_DE_LA_TABLA_DE_SOPORTES == gs._MARCA_DE_LA_TABLA_DE_SOPORTES


# ── 3. De punta a punta: el motor completo con la IA simulada ──────────
def _rips(carpeta: Path, factura: str, dia: date) -> Path:
    """Un RIPS de verdad, con la atención ese día (el motor lo lee del índice)."""
    ruta = carpeta / f"RIPS_900006037_{factura[3:].lstrip('0')}.json"
    inicio = f"{dia.isoformat()} 08:00"
    ruta.write_text(
        json.dumps(
            {
                "numFactura": factura,
                "usuarios": [
                    {
                        "tipoDocumentoIdentificacion": "CC",
                        "numDocumentoIdentificacion": "1",
                        "codSexo": "F",
                        "servicios": {"consultas": [{"fechaInicioAtencion": inicio}]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return ruta


async def _motor(monkeypatch, tmp_path, *, eps, glosa, escrito, dia, tipos):
    """El análisis completo, con el RIPS y la historia clínica en el índice de
    soportes —el único caso en que el motor conoce la fecha— y la IA simulada."""
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services import rips_fechas_atencion as rfa

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    factura = "HUS0000999914"
    ruta = _rips(tmp_path, factura, dia)
    soportes = [
        {
            "tipo": t,
            "ruta": str(ruta) if t == "rips" else str(tmp_path / f"{t.upper()}.pdf"),
            "nombre_archivo": ruta.name if t == "rips" else f"{t.upper()}_{factura}.pdf",
        }
        for t in tipos
    ]

    class _Indice:
        def lookup(self, numero_factura, auto_rebuild=True):
            return soportes if numero_factura == factura else []

        def stats(self):
            return {}

    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    rfa._olvidar_lo_leido()

    async def _ia(self, system, user, eps="", codigo="", **k):
        return (
            "<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion>"
            f"<argumento>{escrito}</argumento>",
            "stub",
        )

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", _ia)
    data = GlosaInput(
        eps=eps,
        etapa="INICIAL",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura=factura,
        fecha_radicacion="2026-09-15",
    )
    try:
        return await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    finally:
        rfa._olvidar_lo_leido()


_CASOS = {
    "N13-1": ("NUEVA EPS", GLOSA_N13, N13_1, "Resolución 3047 de 2008", COLETILLA_3047),
    "N14-1": ("FAMISANAR EPS", GLOSA_N14, N14_1, "Resolución 2275 de 2023", COLETILLA_2275),
}


class TestDePuntaAPunta:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "caso, tipos",
        [
            ("N13-1", ("rips", "historia_clinica")),
            ("N13-1", ("rips", "historia_clinica", "pde")),
            ("N14-1", ("rips", "historia_clinica")),
        ],
        ids=["N13-1", "N13-1-con-estancia", "N14-1"],
    )
    async def test_atencion_despues_de_la_derogatoria_no_listo(
        self, monkeypatch, tmp_path, caso, tipos
    ):
        eps, glosa, escrito, cita, coletilla = _CASOS[caso]
        r = await _motor(
            monkeypatch, tmp_path, eps=eps, glosa=glosa, escrito=escrito, dia=DESPUES, tipos=tipos
        )
        derogadas = [
            (i["severidad"], i["cita"])
            for i in (r.verificacion_citas or {}).get("issues") or []
            if i["tipo"] == "NORMA_DEROGADA"
        ]
        assert derogadas == [("ALTA", cita)]
        assert "01-06-2026" in str((r.verificacion_citas or {}).get("issues"))
        assert r.bloqueado_para_radicar is True
        assert any("GRAVE" in str(m).upper() for m in r.motivos_bloqueo or []), r.motivos_bloqueo
        assert "VIGENTE PARA SERVICIOS ANTERIORES" not in (r.dictamen or "").upper()

    @pytest.mark.asyncio
    @pytest.mark.parametrize("caso", ["N13-1", "N14-1"])
    async def test_atencion_antes_de_la_derogatoria_listo_y_con_el_parentesis(
        self, monkeypatch, tmp_path, caso
    ):
        eps, glosa, escrito, _cita, coletilla = _CASOS[caso]
        r = await _motor(
            monkeypatch,
            tmp_path,
            eps=eps,
            glosa=glosa,
            escrito=escrito,
            dia=ANTES,
            tipos=("rips", "historia_clinica"),
        )
        issues = (r.verificacion_citas or {}).get("issues") or []
        assert not [i for i in issues if i["tipo"] == "NORMA_DEROGADA"]
        assert coletilla.strip() in (r.dictamen or "")
        if caso == "N14-1":
            # 13-10-2026 (decisión de Yesid, «Sí, también el RIPS»): N14-1 dice
            # «EL RIPS PRESENTADO CUMPLE CON LA ESTRUCTURA… EL CAMPO DE FINALIDAD
            # CORRESPONDE…», y la IA no recibió el RIPS (el motor solo leyó sus
            # fechas). Queda NO LISTO por eso, no por la norma derogada.
            graves = [i for i in issues if i["severidad"] == "ALTA"]
            assert [(i["tipo"], i.get("documento")) for i in graves] == [
                ("AFIRMACION_SIN_SOPORTE", "rips")
            ]
            return
        assert r.bloqueado_para_radicar is False, r.motivos_bloqueo


# ── 4. BB-20: el chequeo de la batería y la cláusula del contrato ──────
CASO_N14 = {
    "id": "N14",
    "eps": "FAMISANAR EPS",
    "etapa": "INICIAL",
    "glosa": GLOSA_N14,
    "codigos": ["SO6101"],
    "chequeos": ["sin_normas_derogadas"],
}


def _corrida(argumento: str, *citas: str) -> dict:
    issues = [
        {"tipo": "NORMA_DEROGADA", "severidad": "MEDIA", "cita": c, "detalle": ""} for c in citas
    ]
    return {
        "ok": True,
        "argumento": argumento,
        "bloques": [argumento],
        "resultado": {"dictamen": argumento, "verificacion_citas": {"issues": issues}},
    }


@pytest.fixture
def clausulas_famisanar(monkeypatch):
    """Las cláusulas FAMISANAR de la base, las mismas que el motor le entrega a la IA."""
    import app.services.citation_verifier as cv

    filas = json.loads((RAIZ / "data" / "clausulas_contrato_base.json").read_text("utf-8"))
    base = [
        cv.Clausula(str(f.get("numero_clausula") or ""), f["texto_literal"], f.get("titulo") or "")
        for f in filas["clausulas"]
        if "FAMISANAR" in str(f.get("eps") or "").upper() and f.get("texto_literal")
    ]
    pedidas: list = []

    def _de_la_base(eps=None):
        pedidas.append(eps)
        return base if "FAMISANAR" in str(eps or "").upper() else []

    monkeypatch.setattr(cv, "textos_de_las_clausulas", _de_la_base)
    return pedidas


class TestElChequeoDeLaBateria:
    def test_la_3047_dentro_de_la_clausula_sexta_no_cuenta(self, clausulas_famisanar):
        import probar_ia as pia

        r = pia.revisar(CASO_N14, _corrida(N14_3, "Resolución 3047 de 2008"))
        assert r["sin_normas_derogadas"] is None
        assert clausulas_famisanar == ["FAMISANAR EPS"]

    def test_la_misma_norma_fuera_de_la_clausula_si_cuenta(self, clausulas_famisanar):
        import probar_ia as pia

        escrito = N14_3.replace(
            "POR LO ANTERIOR,",
            "ADEMÁS, LOS SOPORTES SON LOS DEL ANEXO 5 DE LA RESOLUCIÓN 3047 DE 2008. POR LO "
            "ANTERIOR,",
        )
        r = pia.revisar(CASO_N14, _corrida(escrito, "Resolución 3047 de 2008"))
        assert r["sin_normas_derogadas"] == "Resolución 3047 de 2008"

    def test_una_cita_que_no_es_la_clausula_de_la_base_si_cuenta(self, clausulas_famisanar):
        import probar_ia as pia

        cambiada = N14_3.replace("EL DECRETO 441 DE 2022", "EL DECRETO 4747 DE 2007")
        r = pia.revisar(CASO_N14, _corrida(cambiada, "Resolución 3047 de 2008"))
        assert r["sin_normas_derogadas"] == "Resolución 3047 de 2008"

    def test_sin_clausulas_en_la_base_cuenta_como_antes(self, monkeypatch):
        import app.services.citation_verifier as cv
        import probar_ia as pia

        monkeypatch.setattr(cv, "textos_de_las_clausulas", lambda eps=None: [])
        r = pia.revisar(CASO_N14, _corrida(N14_3, "Resolución 3047 de 2008"))
        assert r["sin_normas_derogadas"] == "Resolución 3047 de 2008"

    def test_n14_1_que_se_apoya_en_la_2275_sigue_contando(self, clausulas_famisanar):
        import probar_ia as pia

        r = pia.revisar(CASO_N14, _corrida(N14_1, "Resolución 2275 de 2023"))
        assert r["sin_normas_derogadas"] == "Resolución 2275 de 2023"

    def test_solo_se_descuenta_la_que_va_en_la_clausula(self, clausulas_famisanar):
        import probar_ia as pia

        escrito = N14_3.replace(
            "POR LO ANTERIOR,", "EL RIPS CUMPLE LA RESOLUCIÓN 2275 DE 2023. POR LO ANTERIOR,"
        )
        r = pia.revisar(
            CASO_N14, _corrida(escrito, "Resolución 3047 de 2008", "Resolución 2275 de 2023")
        )
        assert r["sin_normas_derogadas"] == "Resolución 2275 de 2023"
