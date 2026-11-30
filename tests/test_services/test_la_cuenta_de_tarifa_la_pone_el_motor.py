"""Tarifas: el motor pone la cuenta (aprobado por Yesid el 30-09-2026).

En los escritos de tarifa de la batería de prueba (B16, B25, B29, B31) la IA
nunca escribió la cuenta: copiaba la TA-G01 («EN AUSENCIA DE CONTRATO BILATERAL
FORMAL… ART. 87 DEL DECRETO 2423») o la TA-G02 («SOAT PLENO… LA ENTIDAD NO HA
APORTADO… TARIFA PACTADA») aunque el motor tenía el contrato cargado. Al
revisarlo salieron tres causas, las tres del motor:

1. Esas plantillas se servían en modo copia aunque el propio freno las
   bloquearía por contradecir el contrato.
2. El párrafo de tarifa que arma el motor desde el 01-09 se pegaba DESPUÉS de
   la petición, y `truncar_despues_de_levantamiento` lo borraba siempre: no
   salió en ningún escrito.
3. Ese párrafo decía «NO EXISTE ACUERDO DE VOLUNTADES SUSCRITO CON LA ENTIDAD»
   al Dispensario y a NUEVA EPS, que tienen contrato con el plazo vencido; la
   premisa aprobada el 16-09 dice que existe y no lo niega.

Ahora el párrafo va antes de la petición, con esa premisa, y con la cuenta
cuando el motor tiene cifras comprobadas del anexo del contrato
(`app/services/generador/tarifas.py`). Si la cuenta favorece a la entidad, el
motor no la escribe: decide el auditor.

Las glosas son las de la batería, inventadas y sin pacientes.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
_BANCO = {
    p["codigo_glosa"]: p["argumento"]
    for p in json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))[
        "plantillas"
    ]
}

B25 = (
    "TA0801 - COBRO POR ENCIMA DE LA TARIFA PACTADA - CUPS 890302 - CONSULTA DE CONTROL POR "
    "ESPECIALISTA - VALOR OBJETADO: $ 45.600"
)
B31 = (
    "TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR PACTADO EN EL CONTRATO - CUPS "
    "903895 - CREATININA EN SUERO - VALOR OBJETADO: $ 6.300"
)
TOPE = "TA0801 - EL VALOR UNITARIO SUPERA EL TOPE CONTRACTUAL - VALOR OBJETADO: $ 900.000"
PETICION = "EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO."


def _info(**cambios) -> dict:
    """Una tarifa de valor fijo del anexo del contrato, como la deja `evaluar_glosa_tarifa`."""
    tarifa = {
        "codigo_cups": "903895",
        "descripcion": "CREATININA EN SUERO",
        "contrato_numero": "68001C00060340-24",
        "valor_pactado": 17000.0,
        "tipo_tarifa": "VALOR_FIJO",
        "fuente_archivo": "coosalud_anexo1.xlsx",
        "vigencia_desde": "2024-05-01",
        "vigencia_hasta": "2027-04-30",
    }
    tarifa.update(cambios.pop("tarifa", {}))
    info = {
        "encontrada": True,
        "tarifa_verificada": True,
        "facturado_asumido": False,
        "valor_facturado": 0.0,
        "valor_reconocido": 0.0,
        "valor_pactado_calc": 17000.0,
        "tarifa": tarifa,
    }
    info.update(cambios)
    return info


# ═══════════════════════════════════════════════════════════════════════
#  1 · El párrafo del motor va antes de la petición
# ═══════════════════════════════════════════════════════════════════════


class TestAntesDeLaPeticion:
    def test_sobrevive_a_la_limpieza_y_la_peticion_queda_de_ultima(self):
        from app.services.dictamen_postprocesor import truncar_despues_de_levantamiento
        from app.services.glosa_service import _antes_de_la_peticion

        escrito = "ESE HUS NO ACEPTA LA GLOSA TA0801. EL ART. 87 NO APLICA. " + PETICION
        junto = _antes_de_la_peticion(escrito, "EN CUANTO A LA OBJECIÓN TARIFARIA: X.")
        final = truncar_despues_de_levantamiento(junto)
        assert "EN CUANTO A LA OBJECIÓN TARIFARIA: X." in final
        assert final.endswith(PETICION)
        # «ART. 87» no es el final de una oración.
        assert "EL ART. 87 NO APLICA. EN CUANTO A" in final

    def test_pegado_al_final_se_perdia(self):
        """El defecto: así estaba, y la limpieza se llevaba el párrafo."""
        from app.services.dictamen_postprocesor import truncar_despues_de_levantamiento

        final = truncar_despues_de_levantamiento(
            "ESE HUS NO ACEPTA LA GLOSA. " + PETICION + " EN CUANTO A LA OBJECIÓN TARIFARIA: X."
        )
        assert "EN CUANTO A LA OBJECIÓN TARIFARIA" not in final

    def test_sin_peticion_va_al_final(self):
        from app.services.glosa_service import _antes_de_la_peticion

        assert _antes_de_la_peticion("ESE HUS NO ACEPTA LA GLOSA.", "P.") == (
            "ESE HUS NO ACEPTA LA GLOSA. P."
        )


# ═══════════════════════════════════════════════════════════════════════
#  2 · El contrato, con la premisa aprobada el 16-09
# ═══════════════════════════════════════════════════════════════════════


def _parrafo(glosa: str, eps: str, fecha=None, codigo: str = "TA0801", cuenta=None) -> str:
    from app.services.glosa_ia_prompts import get_contrato
    from app.services.glosa_service import _parrafo_tarifario_determinista

    return _parrafo_tarifario_determinista(
        glosa,
        get_contrato(eps, fecha),
        "$ 900.000",
        eps=eps,
        fecha_hecho=fecha,
        codigo=codigo,
        cuenta=cuenta,
    )


class TestNuncaNiegaUnContratoQueExiste:
    # 30-11-2026: NUEVA EPS ya no sirve de ejemplo (la malla del 18-11-2026 la
    # lleva hasta el 31-03-2027); SUMIMEDICAL terminó el 31-07-2026.
    @pytest.mark.parametrize("eps", ["DISPENSARIO MEDICO", "SUMIMEDICAL"])
    def test_contrato_con_el_plazo_vencido(self, eps):
        p = _parrafo(TOPE, eps, date(2026, 9, 15))
        assert "NO EXISTE ACUERDO DE VOLUNTADES" not in p
        assert "NO SE NIEGA EL VÍNCULO" in p
        # El Dispensario, desde el 31-07-2026, sin nombrar el contrato (DS-09,
        # revisión en contra del 13-10); los demás lo nombran.
        assert ("EXISTE EL CONTRATO" in p) is (eps != "DISPENSARIO MEDICO")

    def test_sin_ningun_contrato_en_la_malla_sigue_como_antes(self):
        p = _parrafo(TOPE, "SANITAS", date(2026, 9, 15))
        assert "NO EXISTE ACUERDO DE VOLUNTADES" in p

    def test_sin_la_entidad_sigue_como_antes(self):
        """Quien llama sin la entidad (las pruebas del 01-09) recibe el texto de siempre."""
        from app.services.glosa_service import _parrafo_tarifario_determinista

        p = _parrafo_tarifario_determinista(TOPE, {"numero": "SIN CONTRATO PACTADO"}, "")
        assert "NO EXISTE ACUERDO DE VOLUNTADES" in p


class TestEnTodaGlosaDeTarifa:
    def test_una_glosa_ta_sin_tope_tambien_lo_recibe(self):
        """B31: la entidad no habla de tope; el contrato de COOSALUD va igual. Con
        el régimen en el nombre: desde la malla del 18-11-2026 los dos contratos
        de COOSALUD rigen en 2026."""
        p = _parrafo(B31, "COOSALUD CONTRIBUTIVO", date(2026, 9, 15), codigo="TA0201")
        assert p.startswith("EN CUANTO A LA OBJECIÓN TARIFARIA:")
        assert "68001C00060340-24" in p and "SOAT -15%" in p
        assert "TOPE QUE ALEGA" not in p
        assert "EL VALOR QUE RECONOCE Y LA CLÁUSULA O LA NORMA EN QUE SE APOYA" in p

    def test_sin_contrato_en_la_malla_no_se_agrega(self):
        """Ahí contesta el texto fijo de tarifas sin contrato, como antes."""
        assert _parrafo(B31, "SANITAS", date(2026, 9, 15), codigo="TA0201") == ""

    def test_otra_familia_sin_tope_no_lo_recibe(self):
        assert _parrafo("SO0101 - NO SE ANEXA LA EPICRISIS", "COOSALUD", codigo="SO0101") == ""


# ═══════════════════════════════════════════════════════════════════════
#  3 · La cuenta, solo con cifras comprobadas
# ═══════════════════════════════════════════════════════════════════════


SERVICIO = date(2026, 9, 15)


def _cuenta(info, codigo="TA0201", eps="COOSALUD CONTRIBUTIVO", fecha=SERVICIO, objetado=None):
    from app.services.generador.tarifas import cuenta_de_tarifa

    return cuenta_de_tarifa(info, codigo, eps=eps, fecha_servicio=fecha, valor_objetado=objetado)


class TestLaCuenta:
    def test_valor_fijo_del_anexo(self):
        c = _cuenta(_info())
        assert not c.decide_el_auditor
        assert c.parrafo == (
            "LA TARIFA DEL SERVICIO CREATININA EN SUERO (CÓDIGO 903895) CONSTA EN EL CONTRATO "
            "68001C00060340-24, CON VIGENCIA DEL 01-05-2024 AL 30-04-2027: $ 17.000."
        )

    def test_con_lo_facturado_y_lo_reconocido_leidos(self):
        c = _cuenta(_info(valor_facturado=17000.0, valor_reconocido=10700.0), objetado="$ 6.300")
        assert "EL VALOR FACTURADO, $ 17.000, ES EL PACTADO." in c.parrafo
        assert "LA ENTIDAD RECONOCIÓ $ 10.700, $ 6.300 POR DEBAJO DE LO PACTADO." in c.parrafo

    def test_lo_facturado_supuesto_no_se_escribe(self):
        c = _cuenta(_info(valor_facturado=17000.0, facturado_asumido=True))
        assert "FACTURADO" not in c.parrafo

    @pytest.mark.parametrize(
        "cambios",
        [
            # «SOAT −X %» sin base SOAT: el pactado sale de lo facturado.
            {"tarifa": {"tipo_tarifa": "SOAT_PORCENTAJE", "factor_ajuste": -15.0}},
            # El catálogo oficial, cuando no hay contrato: no es un valor pactado.
            {"tarifa": {"fuente_archivo": "Catálogo oficial HUS"}},
            # El renglón se contradice a sí mismo.
            {"tarifa_verificada": False},
            {"tarifa": {"contrato_numero": ""}},
            {"tarifa": {"contrato_numero": "SIN CONTRATO PACTADO"}},
            {"valor_pactado_calc": 0.0, "tarifa": {"valor_pactado": 0.0}},
            {"encontrada": False},
        ],
    )
    def test_sin_cifra_comprobada_no_hay_cuenta(self, cambios):
        assert _cuenta(_info(**cambios)) is None

    def test_solo_en_tarifas(self):
        assert _cuenta(_info(), codigo="SO0101") is None

    @pytest.mark.parametrize(
        "cambios, diferencia",
        [
            ({"valor_facturado": 20000.0}, "$ 3.000"),
            ({"valor_reconocido": 17000.0}, "$ 17.000"),
        ],
    )
    def test_si_favorece_a_la_entidad_decide_el_auditor(self, cambios, diferencia):
        c = _cuenta(_info(**cambios))
        assert c.decide_el_auditor
        assert c.parrafo == ""
        assert diferencia in c.aviso

    def test_no_repite_el_contrato_que_la_premisa_ya_nombro(self):
        c = _cuenta(
            _info(
                tarifa={
                    "contrato_numero": "S-13-1-03-1-04958",
                    "vigencia_desde": "2026-04-15",
                    "vigencia_hasta": "2027-04-14",
                }
            ),
            eps="FAMISANAR EPS",
        )
        texto = c.texto("ENTRE LAS PARTES EXISTE EL CONTRATO S13103104958, SUSCRITO CON…")
        assert "EN EL ANEXO TARIFARIO DE ESE CONTRATO: $ 17.000." in texto
        assert "S-13-1-03-1-04958" not in texto


class TestLaCuentaNecesitaLaFechaYElContrato:
    """Revisión del 30-09: la fila del anexo sola no basta."""

    def test_sin_la_fecha_del_servicio_no_hay_cuenta(self):
        assert _cuenta(_info(), fecha=None) is None

    def test_el_anexo_de_otro_contrato_del_mismo_pagador(self):
        """La fila del anexo del subsidiado (68001S…) en una glosa del contributivo
        (68001C…): los dos rigen ese día, y el nombre dice cuál es."""
        otro = _info(tarifa={"contrato_numero": "68001S00060339-24"})
        assert _cuenta(otro) is None

    def test_el_anexo_vencido_antes_del_servicio(self):
        vencido = _info(tarifa={"vigencia_hasta": "2026-04-30"})
        assert _cuenta(vencido) is None

    def test_sin_contrato_vigente_ese_dia(self):
        """El Dispensario el 15-09-2026: el 440-DIGSA venció el 30-07-2026."""
        dispensario = _info(tarifa={"contrato_numero": "440-DIGSA/DMBUG-2025"})
        assert _cuenta(dispensario, eps="DISPENSARIO MEDICO") is None

    def test_una_instruccion_interna_no_es_un_numero_de_contrato(self):
        instruccion = _info(
            tarifa={"contrato_numero": "SIN NÚMERO EN LA MALLA — NO CITAR NÚMERO DE CONTRATO"}
        )
        assert _cuenta(instruccion, eps="HDI SEGUROS") is None


class TestLaCuentaNoConcluyeDeMas:
    """Revisión del 30-09."""

    def test_un_peso_de_mas_ya_no_es_el_pactado(self):
        c = _cuenta(_info(valor_facturado=17080.0))
        assert c.decide_el_auditor and "$ 80" in c.aviso

    def test_reconocido_un_poco_menor_no_favorece_a_la_entidad(self):
        c = _cuenta(_info(valor_reconocido=16950.0))
        assert not c.decide_el_auditor
        assert "LA ENTIDAD RECONOCIÓ $ 16.950, $ 50 POR DEBAJO DE LO PACTADO." in c.parrafo

    def test_lo_reconocido_mas_lo_objetado_pasa_lo_pactado(self):
        """Reconoció $10.700 y objetó $9.300: se cobraron $20.000 y lo pactado es $17.000."""
        c = _cuenta(_info(valor_reconocido=10700.0), objetado="$ 9.300")
        assert c.decide_el_auditor and "$ 3.000" in c.aviso

    def test_el_total_del_renglon_no_se_compara_con_el_unitario(self):
        """3 × $17.000 = $51.000 facturados: no es una diferencia de tarifa."""
        c = _cuenta(_info(valor_facturado=51000.0), objetado="$ 6.300")
        assert not c.decide_el_auditor
        assert "FACTURADO" not in c.parrafo


# ═══════════════════════════════════════════════════════════════════════
#  4 · Las plantillas que el freno bloquearía no se sirven
# ═══════════════════════════════════════════════════════════════════════


def _ejemplos(
    Sesion, eps: str, glosa: str, codigo: str = "TA0801", *, con_cuenta: bool = False
) -> list[str]:
    from app.services.few_shot_gold import obtener_ejemplos_gold

    db = Sesion()
    try:
        ejemplos = obtener_ejemplos_gold(
            db, eps, codigo, texto_glosa=glosa, el_motor_pone_la_cuenta=con_cuenta
        )
    finally:
        db.close()
    return [e["argumento"] for e in ejemplos]


class TestLasPlantillasDeTarifa:
    @pytest.mark.parametrize("eps", ["FAMISANAR EPS", "COOSALUD"])
    def test_con_contrato_no_van_las_que_lo_niegan(self, banco_hus, eps):
        ejemplos = _ejemplos(banco_hus, eps, B25)
        assert _BANCO["TA-G01"][:80] not in [e[:80] for e in ejemplos]
        assert _BANCO["TA-G02"][:80] not in [e[:80] for e in ejemplos]
        # 13-10-2026 (batería 9c39ebc3, BB-1): a B25, una consulta, ya no le
        # queda ninguna. Las que quedaban (osteosíntesis, medicamentos, SOAT de
        # alta complejidad, paquete) contestaban otra cosa. Lo que se mide aquí
        # es que el filtro del contrato no las aparte todas: en una glosa del
        # paquete, la TA-G07 sigue.
        paquete = _ejemplos(banco_hus, eps, B25.replace("LA TARIFA PACTADA", "EL PAQUETE PACTADO"))
        assert _BANCO["TA-G07"][:80] in [e[:80] for e in paquete], (
            "quedan las que no contradicen el contrato"
        )

    def test_sin_contrato_siguen(self, banco_hus):
        """Lo que se mide es el filtro del contrato. 09-10-2026 (batería
        71cab92a): la TA-G01 afirma «CORRESPONDE EXACTAMENTE A LA TARIFA» sin
        cifra, y sin la cuenta del motor el freno de la tarifa la aparta; por
        eso aquí el motor sí pone la cuenta."""
        ejemplos = _ejemplos(banco_hus, "SANITAS", B25, con_cuenta=True)
        assert _BANCO["TA-G01"][:80] in [e[:80] for e in ejemplos]


# ═══════════════════════════════════════════════════════════════════════
#  5 · El motor completo
# ═══════════════════════════════════════════════════════════════════════


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _motor(
    monkeypatch,
    glosa: str,
    eps: str,
    escrito: str,
    info_tarifa=None,
    few_shots=None,
    fecha_del_rips="2026-09-15",
):
    """El motor completo, con la IA de mentira.

    11-11-2026: la fecha del servicio va en el RIPS del expediente
    (`fecha_del_rips`), que es de donde sale (P-45, Yesid, 28-10-2026: la de
    radicación no vale como fecha del servicio). Con `None` solo queda la de
    radicación del formulario.
    """
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    from tests.test_services.rips_de_prueba import rips_de

    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips_de(fecha_del_rips))
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    recibido: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        recibido.append(system)
        return (
            f"<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion><argumento>{escrito}</argumento>",
            "stub",
        )

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999916",
        fecha_radicacion="2026-09-15",
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(
        data, contratos_db={}, info_tarifa=info_tarifa, few_shots=few_shots
    )
    return resultado, recibido


ESCRITO_TA = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE TARIFAS, INTERPUESTA POR COOSALUD. LA "
    "ENTIDAD NO PRECISA LA CUENTA CON QUE OBTIENE LA DIFERENCIA. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)


class TestElMotorCompleto:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("con_autocritica", [False, True])
    async def test_el_escrito_trae_el_contrato_y_la_cuenta(self, monkeypatch, con_autocritica):
        """También cuando la autocrítica le pide a la IA reescribir el argumento
        (con una clave de proveedor en el entorno): el párrafo entra después."""
        if con_autocritica:
            monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-prueba-falsa")
        else:
            monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        r, _ = await _motor(
            monkeypatch, B31, "COOSALUD CONTRIBUTIVO", ESCRITO_TA, info_tarifa=_info()
        )
        from app.services.glosa_service import _solo_texto_argumento

        escrito = _solo_texto_argumento(r.dictamen)
        assert "EN CUANTO A LA OBJECIÓN TARIFARIA" in escrito
        assert "$ 17.000" in escrito
        assert escrito.index("EN CUANTO A LA OBJECIÓN TARIFARIA") < escrito.index(
            "SE SOLICITA EL LEVANTAMIENTO"
        )

    @pytest.mark.asyncio
    async def test_si_la_cuenta_favorece_a_la_entidad_decide_el_auditor(self, monkeypatch):
        r, _ = await _motor(
            monkeypatch,
            B31,
            "COOSALUD CONTRIBUTIVO",
            ESCRITO_TA,
            info_tarifa=_info(valor_facturado=20000.0),
        )
        from app.services.glosa_service import _solo_texto_argumento

        assert r.accion_ia == "REVISAR"
        assert "LA CUENTA DE LA TARIFA FAVORECE A LA ENTIDAD" in r.dictamen
        assert "$ 20.000" not in _solo_texto_argumento(r.dictamen)

    @pytest.mark.asyncio
    async def test_los_ejemplos_de_la_pantalla_que_niegan_el_contrato_no_van(self, monkeypatch):
        r, sistemas = await _motor(
            monkeypatch,
            B31,
            "COOSALUD",
            ESCRITO_TA,
            # La TA-G06 (vigencia tarifaria) no contradice el contrato; la TA-G01 sí.
            few_shots=[_BANCO["TA-G01"], _BANCO["TA-G06"]],
        )
        assert sistemas, "se llamó a la IA"
        assert "EN AUSENCIA DE CONTRATO BILATERAL FORMAL" not in sistemas[0]
        assert _BANCO["TA-G06"][:80] in sistemas[0]
