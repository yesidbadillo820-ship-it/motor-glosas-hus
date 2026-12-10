"""Lo que mostró la tanda 2 completa de la batería masiva de la IA (11-11-2026).

La corrió Yesid en el PC del motor: M101 a M200, una vuelta, código a4afc97e, Groq de
principal. Esta vez terminó: 100 análisis en 33 minutos, ninguno vacío. Quedaron 8
escritos NO LISTO y 12 chequeos en falla (`BATERIA_IA_masiva_b4_a4afc97e.xlsx`). Al
reproducir cada uno con el motor salieron estos defectos, que estas pruebas dejan fijos:

1. **El motor se frenaba a sí mismo en las glosas de tarifa** (M122, M124 y M162; en
   la tanda 1, M002, M031, M043, M044, M063 y M076). Su párrafo de tarifa decía «ENTRE
   LAS PARTES SE ENCUENTRA VIGENTE EL CONTRATO X A LA FECHA DE PRESTACIÓN DEL
   SERVICIO…» con la fecha de radicación, y su propio freno (MG-12) dejaba el escrito
   NO LISTO por esa frase. Yesid, 28-10-2026 (P-45): la fecha de radicación no vale
   como fecha del servicio.
2. **La definición legal de la historia clínica** (art. 1 de la Res. 1995 de 1999),
   dicha con otras palabras, se tomaba por «afirma lo que dice un documento que no se
   adjuntó» (M113, M130 y M153, tres de los cuatro escritos de Claude).
3. **«[DELAY]» se tomaba por casilla sin llenar** (M150): es parte del nombre oficial
   del servicio, «DIFERIMIENTO DE CUALQUIER COLGAJO [DELAY]».
4. **El freno de cantidades** no veía «LA SUPUESTA DIFERENCIA… NO SE CORROBORA» (M125)
   ni «NO SE ADJUNTÓ DOCUMENTACIÓN QUE CONFIRME LA DISCREPANCIA» (M148), y al escrito
   que no traía la fórmula «si se confirma, reconoce ese valor» nadie se la pedía
   (M149; M094 en la tanda 1).
5. **El escrito callaba el $ 0** aunque la IA recibió el dato (M116; P-183).
6. Tres frases que el propio motor le inducía a la IA: «LA EPS PROPONE UN CUPS
   ALTERNATIVO» (era el CUPS de la misma glosa), «CÓDIGO DE OTRO SISTEMA» y «LA ENTIDAD
   PAGADORA AFILIADO» (por «LA EPS DEL AFILIADO»).

Los casos son los de `tools/bateria_ia_casos_4.json`, inventados, sin pacientes. Los
escritos están copiados tal cual del Excel (`escritos_de_la_tanda_2_completa.py`).
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import glosa_service as gs
from app.services.analizador_motivo_eps import extraer_puntos_eps
from app.services.citation_verifier import verificar_citas
from app.services.contrato_sin_fecha import afirmaciones_del_contrato
from app.services.extractor_folios import (
    afirmaciones_documentales_sin_respaldo,
    sin_la_definicion_de_la_historia,
)
from app.utils.marcas_sin_llenar import corchetes_de_los_nombres_oficiales, marcas_sin_llenar
from app.utils.parsers_glosa import _servicio_del_renglon_del_concepto
from tests.test_services.escritos_de_la_tanda_2_completa import ESCRITOS
from tests.test_services.rips_de_prueba import rips_de
from tests.test_services.test_bateria_9c39ebc3_cobrodoble import _motor

RAIZ = Path(__file__).resolve().parents[2]
_CASOS_4 = {
    c["id"]: c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_4.json").read_text("utf-8"))["casos"]
}
_MOTIVO_CONTRATO = "Afirma la vigencia o la tarifa del contrato sin la fecha del servicio"
_MOTIVO_DOCUMENTO = "Afirma lo que dice un documento que no se adjuntó"
_MOTIVO_CITAS = "Un hallazgo GRAVE en la revisión de citas"
_MOTIVO_MARCAS = "El escrito trae anotaciones del prompt o marcas sin llenar"
_MOTIVO_CANTIDADES = (
    "Niega la diferencia de cantidades que precisa la entidad sin un registro que lo pruebe"
)


def _correr(monkeypatch, caso: str, respuestas: list[str], **campos):
    """El motor completo con el caso de la batería: (resultado, [(system, user)])."""
    c = _CASOS_4[caso]
    return _motor(
        monkeypatch,
        c["glosa"],
        respuestas,
        eps=c["eps"],
        fecha_radicacion=c["fecha_radicacion"],
        **campos,
    )


def _neutro(caso: str) -> str:
    """Un escrito de tarifa que no nombra el contrato ni afirma nada de él."""
    c = _CASOS_4[caso]
    return (
        f"ESE HUS NO ACEPTA LA GLOSA {c['codigo_principal']} POR CONCEPTO DE TARIFAS, "
        f"INTERPUESTA POR {c['eps']}, POR VALOR OBJETADO DE {c['valor_principal']}. LA ENTIDAD "
        "NO PRECISA LA CLÁUSULA NI LA NORMA EN QUE APOYA EL VALOR QUE RECONOCE, NI APORTA LA "
        "LIQUIDACIÓN DE LA DIFERENCIA. LA RESOLUCIÓN 2284 DE 2023 REGULA EL TRÁMITE DE LAS "
        "GLOSAS. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )


def _solo_la_ia(escrito: str) -> str:
    """El escrito del Excel sin el párrafo de tarifa que le pegó el motor."""
    return re.sub(
        r"EN CUANTO A LA OBJECIÓN TARIFARIA:.*?"
        r"(?=POR LO EXPUESTO|SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA\.?\s*$)",
        "",
        escrito,
        flags=re.DOTALL,
    )


def _parrafo(caso: str, fecha: date, **mas) -> str:
    from app.services.glosa_ia_prompts import get_contrato

    c = _CASOS_4[caso]
    return gs._parrafo_tarifario_determinista(
        c["glosa"],
        get_contrato(c["eps"], fecha),
        c["valor_principal"],
        eps=c["eps"],
        fecha_hecho=fecha,
        codigo=c["codigo_principal"],
        **mas,
    )


# ═══════════════════════════════════════════════════════════════════════
#  1 · El párrafo de tarifa del motor ya no dispara su propio freno
# ═══════════════════════════════════════════════════════════════════════


class TestElParrafoDeTarifaNoSeFrenaASiMismo:
    @pytest.mark.parametrize("caso", ["M122", "M124", "M162"])
    def test_con_solo_la_radicacion_el_escrito_ya_no_queda_no_listo(self, monkeypatch, caso):
        """Antes: NO LISTO con cualquier escrito, por la frase que ponía el motor."""
        r, recibido = _correr(monkeypatch, caso, [_neutro(caso)])
        assert _MOTIVO_CONTRATO not in (r.motivos_bloqueo or [])
        assert not r.bloqueado_para_radicar
        assert len(recibido) == 1, "No había nada que pedirle a la IA."
        escrito = gs._todo_el_escrito(r.dictamen)
        assert "SE ENCUENTRA VIGENTE" not in escrito
        assert "QUE FIJA LA TARIFA APLICABLE" not in escrito
        assert afirmaciones_del_contrato(escrito, eps=_CASOS_4[caso]["eps"]) == []
        # Lo que no depende de la fecha se sigue pidiendo.
        assert "SE SOLICITA EL DESGLOSE ARITMÉTICO DE LOS" in escrito
        # El recuadro y el escrito ya dicen lo mismo.
        assert "NO DETERMINADO (FALTA LA FECHA DEL SERVICIO)" in re.sub(r"<[^>]+>", " ", r.dictamen)

    def test_la_clausula_del_tope_se_sigue_exigiendo(self, monkeypatch):
        r, _ = _correr(monkeypatch, "M162", [_neutro("M162")])
        escrito = gs._todo_el_escrito(r.dictamen)
        assert "LA ENTIDAD NO IDENTIFICA LA CLÁUSULA NI EL ANEXO DONDE CONSTARÍA EL TOPE" in escrito
        assert "PACTA SUNT SERVANDA" in escrito

    def test_con_la_fecha_del_rips_el_parrafo_si_afirma_el_contrato(self, monkeypatch):
        """La fecha del servicio sale del RIPS: con ella, todo como estaba."""
        monkeypatch.setattr(
            gs, "_fecha_del_servicio", lambda data: (date(2026, 9, 1), rips_de("2026-09-01"))
        )
        r, _ = _correr(monkeypatch, "M124", [_neutro("M124")])
        escrito = gs._todo_el_escrito(r.dictamen)
        assert "SE ENCUENTRA VIGENTE EL CONTRATO 525" in escrito
        assert "QUE FIJA LA TARIFA APLICABLE" in escrito
        assert _MOTIVO_CONTRATO not in (r.motivos_bloqueo or [])

    def test_el_parrafo_sin_la_fecha_cierta_dice_solo_lo_que_no_depende_de_ella(self):
        fecha = date(2026, 9, 9)
        cierto = _parrafo("M124", fecha)
        dudoso = _parrafo("M124", fecha, fecha_cierta=False)
        assert "ENTRE LAS PARTES SE ENCUENTRA VIGENTE EL CONTRATO 525" in cierto
        assert dudoso == (
            "EN CUANTO A LA OBJECIÓN TARIFARIA: SE SOLICITA EL DESGLOSE ARITMÉTICO DE LOS "
            "$ 246.900 OBJETADOS: EL VALOR QUE RECONOCE Y LA CLÁUSULA O LA NORMA EN QUE SE APOYA."
        )

    def test_sin_la_fecha_cierta_tampoco_va_la_cuenta(self):
        """MG-12: «…sin liquidación»."""
        cuenta = SimpleNamespace(
            texto=lambda *a: (
                "LA TARIFA DEL SERVICIO ECOGRAFIA TRANSRECTAL (CÓDIGO 881502) CONSTA EN EL "
                "CONTRATO 525: $ 99.900."
            )
        )
        fecha = date(2026, 9, 9)
        assert "$ 99.900" in _parrafo("M124", fecha, cuenta=cuenta)
        assert "$ 99.900" not in _parrafo("M124", fecha, cuenta=cuenta, fecha_cierta=False)

    # 30-11-2026: eran M128 (PPL) y M136 (COMPENSAR). La malla del 18-11-2026
    # prorrogó esos dos contratos, y en esas fechas ya no habían terminado. Van dos
    # de la misma tanda cuyo contrato sí terminó: M100 (SUMIMEDICAL, el 31-07-2026)
    # y M258 (la Policía general, el 15-08-2026).
    @pytest.mark.parametrize("caso", ["M100", "M258", "M144"])
    def test_con_el_contrato_ya_terminado_el_parrafo_no_cambia(self, caso):
        """Esa parte era P-71, que decidía Yesid. Cambió a propósito el 09-12-2026
        (G-73, «R: de acuerdo con las 54»): sin la fecha del servicio (solo la de
        radicación) el párrafo ya no dice que el plazo corrió ni que no obraba adición
        vigente; dice que sin esa fecha no se sabe si el plazo la cubría ni qué tarifa
        regía. Con la fecha cierta, como estaba. Lo demás del párrafo no cambia."""
        fecha = date.fromisoformat(_CASOS_4[caso]["fecha_radicacion"])
        cierto = _parrafo(caso, fecha)
        assert "CUYO PLAZO CORRIÓ HASTA EL" in cierto
        dudoso = _parrafo(caso, fecha, fecha_cierta=False)
        assert "CUYO PLAZO CORRIÓ HASTA EL" not in dudoso
        assert "NO OBRABA ADICIÓN VIGENTE" not in dudoso
        assert (
            "SIN LA FECHA DE PRESTACIÓN DEL SERVICIO NO SE SABE SI SU PLAZO LA CUBRÍA NI QUÉ "
            "TARIFA REGÍA." in dudoso
        )
        # Lo que no depende de la fecha sigue igual.
        assert (
            cierto.split("LA ENTIDAD NO IDENTIFICA", 1)[1]
            == (dudoso.split("LA ENTIDAD NO IDENTIFICA", 1)[1])
        )

    def test_la_nota_para_el_auditor_no_dice_que_puso_el_contrato(self):
        fecha = date(2026, 9, 9)
        nota = gs._nota_del_parrafo_tarifario(_parrafo("M124", fecha, fecha_cierta=False))
        assert "Sin la fecha del servicio (la del RIPS)" in nota
        assert "el contrato que regía" not in nota
        con_tope = gs._nota_del_parrafo_tarifario(
            _parrafo("M162", date(2026, 9, 3), fecha_cierta=False)
        )
        assert "la exigencia de la cláusula del tope" in con_tope
        assert "Sin la fecha del servicio" in con_tope
        # Con la fecha cierta, la nota de siempre.
        assert "el contrato que regía el día del servicio" in gs._nota_del_parrafo_tarifario(
            _parrafo("M124", fecha)
        )

    # ── Lo que la IA sí escribió sigue frenado ──

    @pytest.mark.parametrize(
        "frase",
        [
            # M162
            "EL SERVICIO PRESTADO ES CONSULTA DE PRIMERA VEZ, CUPS 890233, FACTURADO CON UN VALOR "
            "DE $254.500 Y APLICADA LA TARIFA INSTITUCIONAL CONFORME AL CONTRATO 68001C00060340-24.",
            # M122
            "(II) EL CONTRATO ESTABLECE UN DESCUENTO DE -15% Y NO AUTORIZA MODIFICACIONES "
            "UNILATERALES.",
            "LA TARIFA SE LIQUIDÓ SEGÚN EL CONTRATO 525.",
            "EL ACUERDO DE VOLUNTADES FIJA UN PORCENTAJE DE DESCUENTO DEL 15 %.",
        ],
    )
    def test_el_freno_ve_la_tarifa_del_contrato_que_afirma_la_ia(self, frase):
        assert afirmaciones_del_contrato(frase, eps="COOSALUD")

    @pytest.mark.parametrize(
        "frase",
        [
            "LA ENTIDAD AFIRMA QUE EL CONTRATO ESTABLECE UN DESCUENTO DEL 10 %, SIN IDENTIFICAR "
            "LA CLÁUSULA.",
            "SI EL CONTRATO ESTABLECE UN DESCUENTO, LA ENTIDAD DEBE PRECISAR LA CLÁUSULA.",
            "EL CONTRATO NO ESTABLECE DESCUENTO ALGUNO SOBRE ESTE SERVICIO.",
            "LA ENTIDAD DEBE PRECISAR LA TARIFA QUE RECONOCE CONFORME AL CONTRATO QUE INVOCA.",
            "LA SUSTITUCIÓN UNILATERAL DE LA TARIFA NO PROCEDE SEGÚN EL CONTRATO QUE LA ENTIDAD "
            "INVOCA.",
            "SE SOLICITA EL DESGLOSE ARITMÉTICO DE LOS $ 32.500 OBJETADOS: EL VALOR QUE RECONOCE "
            "Y LA CLÁUSULA O LA NORMA EN QUE SE APOYA.",
        ],
    )
    def test_y_no_marca_lo_que_no_afirma_nada(self, frase):
        assert afirmaciones_del_contrato(frase, eps="COOSALUD") == []

    def test_m162_con_lo_que_escribio_la_ia_pide_el_segundo_intento_y_frena(self, monkeypatch):
        """Sin el párrafo del motor de por medio, lo que frena es la frase de la IA."""
        r, recibido = _correr(monkeypatch, "M162", [_solo_la_ia(ESCRITOS["M162"])])
        assert len(recibido) >= 2
        assert "el escrito afirma la vigencia o la tarifa del contrato" in recibido[1][1]
        assert "APLICADA LA TARIFA INSTITUCIONAL CONFORME AL CONTRATO" in recibido[1][1]
        assert _MOTIVO_CONTRATO in (r.motivos_bloqueo or [])
        aviso = re.sub(r"<[^>]+>", " ", r.dictamen).split(
            "EL ESCRITO AFIRMA EL CONTRATO O SU TARIFA SIN LA FECHA DEL SERVICIO"
        )[1][:900]
        assert "APLICADA LA TARIFA INSTITUCIONAL CONFORME AL CONTRATO" in aviso
        assert "SE ENCUENTRA VIGENTE" not in aviso
        # El consejo que sí se puede seguir: la fecha sale del RIPS, no del formulario.
        assert "revise que el RIPS de la factura esté en el expediente" in aviso
        assert "escriba la fecha del servicio en el formulario" not in aviso

    def test_m162_si_la_ia_corrige_queda_listo(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "M162", [_solo_la_ia(ESCRITOS["M162"]), _neutro("M162")])
        assert len(recibido) == 2
        assert _MOTIVO_CONTRATO not in (r.motivos_bloqueo or [])


class TestConLaCuentaDeLaTarifa:
    """El caso de `test_la_cuenta_de_tarifa_la_pone_el_motor` (COOSALUD, creatinina a
    $ 17.000 en el anexo del contrato), con la fecha del RIPS y con solo la radicación."""

    @staticmethod
    async def _correr(monkeypatch, escrito: str, fecha_del_rips):
        import tests.test_services.test_la_cuenta_de_tarifa_la_pone_el_motor as cuenta

        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        previstos: list[str] = []
        de_verdad = gs._trae_una_cuenta
        monkeypatch.setattr(
            gs, "_trae_una_cuenta", lambda t: (previstos.append(t or ""), de_verdad(t))[1]
        )
        # 30-11-2026: la tarifa del anexo es del contributivo (68001C00060340-24), y
        # desde la malla del 18-11 el motor solo hace la cuenta con el del régimen
        # que diga el nombre.
        r, llamadas = await cuenta._motor(
            monkeypatch,
            cuenta.B31,
            "COOSALUD CONTRIBUTIVO",
            escrito or cuenta.ESCRITO_TA,
            info_tarifa=cuenta._info(),
            fecha_del_rips=fecha_del_rips,
        )
        return r, llamadas, previstos

    @pytest.mark.asyncio
    async def test_con_solo_la_radicacion_la_cuenta_no_va_en_ninguna_parte(self, monkeypatch):
        """Ni en el escrito ni en lo que el motor prevé antes de pedirle algo a la IA."""
        r, _llamadas, previstos = await self._correr(monkeypatch, "", None)
        escrito = gs._solo_texto_argumento(r.dictamen)
        assert "$ 17.000" not in escrito
        assert "SE ENCUENTRA VIGENTE" not in escrito
        assert "SE SOLICITA EL DESGLOSE ARITMÉTICO DE LOS $ 6.300 OBJETADOS" in escrito
        assert previstos and not any("CONSTA EN" in p or "VIGENTE" in p for p in previstos)
        assert _MOTIVO_CONTRATO not in (r.motivos_bloqueo or [])
        assert not r.bloqueado_para_radicar

    @pytest.mark.asyncio
    async def test_y_a_la_ia_que_dice_que_se_ajusta_se_le_pide_quitarlo(self, monkeypatch):
        """Sin la cuenta del motor, «SE AJUSTA A LA TARIFA» es de la IA y se le devuelve."""
        import tests.test_services.test_la_cuenta_de_tarifa_la_pone_el_motor as cuenta

        escrito = cuenta.ESCRITO_TA.replace(
            "LA ENTIDAD NO PRECISA",
            "EL VALOR FACTURADO SE AJUSTA A LA TARIFA. LA ENTIDAD NO PRECISA",
        )
        r, llamadas, previstos = await self._correr(monkeypatch, escrito, None)
        assert len(llamadas) >= 2
        assert not any("CONSTA EN" in p for p in previstos)
        assert "Afirma que el valor se ajusta a la tarifa sin exhibir la liquidación" in (
            r.motivos_bloqueo or []
        )

    @pytest.mark.asyncio
    async def test_con_la_fecha_del_rips_la_cuenta_va_como_siempre(self, monkeypatch):
        r, _llamadas, previstos = await self._correr(monkeypatch, "", "2026-09-15")
        escrito = gs._solo_texto_argumento(r.dictamen)
        assert "SE ENCUENTRA VIGENTE EL CONTRATO 68001C00060340-24" in escrito
        assert "$ 17.000" in escrito
        assert any("CONSTA EN" in p for p in previstos)
        assert not r.bloqueado_para_radicar


# ═══════════════════════════════════════════════════════════════════════
#  2 · La definición de la historia clínica no es una lectura
# ═══════════════════════════════════════════════════════════════════════

_GLOSA_SO = (
    "SO0803 - Ausencia en soportes de lectura/interpretación del apoyo diagnóstico - NO SE "
    "EVIDENCIA LA LECTURA DEL ESTUDIO - CUPS 881621 - ECOGRAFIA ARTICULAR DE TOBILLO - Valor "
    "objetado: $ 9.600"
)
_DEFINICIONES = [
    # M113
    "DE CONFORMIDAD CON EL ARTÍCULO 1 DE LA RESOLUCIÓN 1995 DE 1999, LA HISTORIA CLÍNICA ES EL "
    "DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A RESERVA EN EL QUE SE REGISTRAN LOS ACTOS "
    "MÉDICOS Y PROCEDIMIENTOS EJECUTADOS POR EL EQUIPO DE SALUD, DOCUMENTO QUE SOPORTA LA "
    "INTERPRETACIÓN DEL ESTUDIO REALIZADO.",
    # M130, primera sección
    "LA HISTORIA CLÍNICA INSTITUCIONAL, QUE EL ARTÍCULO 1 DE LA RESOLUCIÓN 1995 DE 1999 DEFINE "
    "COMO DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A RESERVA EN EL QUE SE REGISTRAN "
    "CRONOLÓGICAMENTE LOS ACTOS MÉDICOS EJECUTADOS, ASÍ COMO LOS RIPS DE LA FACTURA, SE PONEN A "
    "DISPOSICIÓN DE SALUD MIA.",
    # M130, segunda sección
    "EN IDÉNTICO SENTIDO, EL ARTÍCULO 1 DE LA RESOLUCIÓN 1995 DE 1999 RECONOCE LA HISTORIA "
    "CLÍNICA COMO DOCUMENTO PRIVADO Y OBLIGATORIO DONDE SE REGISTRAN LOS ACTOS MÉDICOS DEL "
    "EQUIPO DE SALUD, DOCUMENTO QUE ESTE HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD PAGADORA.",
    # M153
    "DE CONFORMIDAD CON EL ARTÍCULO 1 DE LA RESOLUCIÓN 1995 DE 1999, LA HISTORIA CLÍNICA ES EL "
    "DOCUMENTO QUE REGISTRA CRONOLÓGICAMENTE LOS ACTOS Y PROCEDIMIENTOS EJECUTADOS, POR LO QUE "
    "ESE HUS PONE A DISPOSICIÓN DE COMPENSAR DICHO SOPORTE.",
    # El texto de la norma, al pie de la letra (ya se apartaba desde el 30-09).
    "LA HISTORIA CLÍNICA ES UN DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A RESERVA, EN EL CUAL "
    "SE REGISTRAN CRONOLÓGICAMENTE LAS CONDICIONES DE SALUD DEL PACIENTE, LOS ACTOS MÉDICOS Y "
    "LOS DEMÁS PROCEDIMIENTOS EJECUTADOS POR EL EQUIPO DE SALUD QUE INTERVIENE EN SU ATENCIÓN.",
]
_LECTURAS = [
    "LA HISTORIA CLÍNICA REGISTRA EL DOLOR ABDOMINAL DEL PACIENTE.",
    # Con la forma de la definición, pero lo registrado es un hecho de este caso.
    "LA HISTORIA CLÍNICA ES EL DOCUMENTO EN EL QUE SE REGISTRA LA INDICACIÓN DEL HEMOGRAMA.",
    "LA HISTORIA CLÍNICA ES EL DOCUMENTO QUE REGISTRA LA LECTURA DE LA ECOGRAFÍA REALIZADA.",
    # La definición por delante y la lectura detrás (revisión del 30-09).
    "LA HISTORIA CLÍNICA, QUE ES UN DOCUMENTO PRIVADO, REGISTRA QUE EL HEMOGRAMA FUE ORDENADO "
    "POR EL MÉDICO TRATANTE.",
    "LA HISTORIA CLÍNICA ES EL DOCUMENTO EN EL QUE SE REGISTRAN LOS ACTOS MÉDICOS. LA HISTORIA "
    "CLÍNICA DE ESTE PACIENTE REGISTRA LA ECOGRAFÍA DEL TOBILLO.",
    "LA EPICRISIS DEMUESTRA QUE EL PACIENTE EGRESÓ AL QUINTO DÍA.",
    # Sin la palabra DOCUMENTO no es la definición: habla de la historia de este caso.
    "LA HISTORIA CLÍNICA, EN LA QUE SE REGISTRAN LOS ACTOS MÉDICOS DE ESTA ATENCIÓN, SE PONE A "
    "DISPOSICIÓN DE LA ENTIDAD.",
    "LA HISTORIA CLÍNICA DONDE SE REGISTRAN LOS PROCEDIMIENTOS EJECUTADOS AL PACIENTE PRUEBA LA "
    "PRESTACIÓN.",
]


class TestLaDefinicionDeLaHistoriaClinicaNoEsUnaLectura:
    @pytest.mark.parametrize("frase", _DEFINICIONES)
    def test_decir_que_es_la_historia_no_es_afirmar_lo_que_dice(self, frase):
        assert gs.donde_afirma_hechos_clinicos(frase, _GLOSA_SO) is None
        assert afirmaciones_documentales_sin_respaldo(frase, _GLOSA_SO) == []

    @pytest.mark.parametrize("frase", _LECTURAS)
    def test_lo_que_dice_la_de_este_paciente_sigue_contando(self, frase):
        assert gs.donde_afirma_hechos_clinicos(frase, _GLOSA_SO) is not None
        assert afirmaciones_documentales_sin_respaldo(frase, _GLOSA_SO)

    def test_se_tapa_sin_correr_las_letras_y_solo_la_oracion_de_relativo(self):
        frase = _DEFINICIONES[0]
        tapada = sin_la_definicion_de_la_historia(frase)
        assert len(tapada) == len(frase)
        assert "EN EL QUE SE REGISTRAN" not in tapada
        assert "LA HISTORIA CLÍNICA ES EL DOCUMENTO PRIVADO" in tapada
        assert "DOCUMENTO QUE SOPORTA LA INTERPRETACIÓN" in tapada
        assert sin_la_definicion_de_la_historia(_LECTURAS[0]) == _LECTURAS[0]

    @pytest.mark.parametrize(
        "clave, eps, glosa",
        [
            ("M113-SO0803", "EMSSANAR", _GLOSA_SO),
            (
                "M130-CL0801",
                "SALUD MIA",
                "CL0801 - Apoyo diagnóstico no pertinente - NO SE EVIDENCIA PERTINENCIA DEL "
                "ESTUDIO - CUPS 906249 - VIRUS DE INMUNODEFICIENCIA HUMANA 1 Y 2 ANTICUERPOS - "
                "Valor objetado: $ 21.800",
            ),
            (
                "M153-FA0801",
                "COMPENSAR",
                "FA0801 - Apoyo diagnóstico: el cargo presenta diferencias con las cantidades "
                "facturadas - CUPS 873002 - RADIOGRAFIA ESTUDIO DE HUESOS LARGOS AP - Valor "
                "objetado: $ 49.000",
            ),
        ],
    )
    def test_los_tres_escritos_de_claude_ya_no_quedan_no_listo(
        self, monkeypatch, clave, eps, glosa
    ):
        """Cada sección, como la escribió Claude, contra la glosa de esa causal."""
        r, _ = _motor(monkeypatch, glosa, [ESCRITOS[clave]], eps=eps, fecha_radicacion="2026-10-01")
        assert _MOTIVO_DOCUMENTO not in (r.motivos_bloqueo or [])
        assert _MOTIVO_CITAS not in (r.motivos_bloqueo or [])
        assert not r.bloqueado_para_radicar

    def test_la_lectura_de_verdad_sigue_dejando_no_listo(self, monkeypatch):
        escrito = ESCRITOS["M113-SO0803"].replace(
            "EL ARTÍCULO 21 DEL DECRETO 4747",
            "LA HISTORIA CLÍNICA REGISTRA LA LECTURA DE LA ECOGRAFÍA DEL TOBILLO. EL ARTÍCULO 21 "
            "DEL DECRETO 4747",
        )
        r, _ = _motor(
            monkeypatch, _GLOSA_SO, [escrito], eps="EMSSANAR", fecha_radicacion="2026-10-01"
        )
        assert r.bloqueado_para_radicar
        assert _MOTIVO_DOCUMENTO in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  3 · El corchete del nombre oficial del servicio no es una casilla sin llenar
# ═══════════════════════════════════════════════════════════════════════

# Las casillas que el motor sabe llenar (`_rellenar_placeholders`) y las que han
# salido crudas en escritos de verdad.
_CASILLAS_DEL_PROMPT = (
    "ENTIDAD EPS ENTIDAD_PAGADORA NOMBRE_EPS NOMBRE_DE_LA_ENTIDAD CODIGO CÓDIGO CODIGO_GLOSA "
    "CODIGO_REAL VALOR_REAL VALOR VALOR_OBJETADO VALOR_FACTURADO MONTO MONTO_REAL SERVICIO "
    "DESCRIPCION_DEL_SERVICIO TIPO_DE_SERVICIO TIPO_COMPLETO PROCEDIMIENTO FECHA FECHA_REAL "
    "RELEVANTE PAGADOR CUPS NOMBRE CONTRATO NUMERO PACIENTE NORMA ARTICULO FOLIO"
).split()


class TestElCorcheteDelNombreOficial:
    def test_los_catalogos_traen_nombres_con_corchetes(self):
        oficiales = corchetes_de_los_nombres_oficiales()
        assert len(oficiales) > 200
        for nombre in ("DELAY", "ECMO", "IMPLANTACION", "TTP", "BNP", "MANGA GASTRICA"):
            assert nombre in oficiales

    def test_ninguna_casilla_del_prompt_es_un_nombre_oficial(self):
        """Si una coincidiera, la casilla sin llenar pasaría por nombre de servicio."""
        oficiales = corchetes_de_los_nombres_oficiales()
        assert [c for c in _CASILLAS_DEL_PROMPT if c.replace("_", " ") in oficiales] == []

    @pytest.mark.parametrize(
        "texto",
        [
            "EL CÓDIGO 867301H (DIFERIMIENTO DE CUALQUIER COLGAJO [DELAY]) SE ENCUENTRA TARIFADO.",
            "INSERCIÓN [IMPLANTACIÓN] DE MARCAPASOS BICAMERAL, CUPS 378301.",
            "OXIGENACIÓN EXTRACORPOREA DE MEMBRANA [ECMO] POR VALOR OBJETADO DE $ 9.000.000.",
            "TIEMPO DE TROMBOPLASTINA PARCIAL [TTP] Y PÉPTIDO NATRIURÉTICO [BNP].",
            "COMO DICE LA ENTIDAD [SIC] EN SU GLOSA.",
        ],
    )
    def test_el_nombre_oficial_no_es_una_marca(self, texto):
        from app.services.quality_gate.post_validator import check_sin_placeholders_crudos
        from app.services.validador_dictamen import check_placeholders

        assert marcas_sin_llenar(texto) == []
        assert gs.anotaciones_del_prompt(texto) == []
        assert check_sin_placeholders_crudos(texto).ok
        assert check_placeholders(texto)["aprobado"]

    @pytest.mark.parametrize(
        "texto, marcas",
        [
            ("INTERPUESTA POR [ENTIDAD], RESPECTO DEL [SERVICIO].", ["[ENTIDAD]", "[SERVICIO]"]),
            ("POR [VALOR REAL] SOBRE LA GLOSA [CODIGO] Y [ENTIDAD].", None),
            ("EL LEVANTAMIENTO DE LA GLOSA CÓDIGO [RELEVANTE] Y EL [ECMO].", ["[RELEVANTE]"]),
        ],
    )
    def test_la_casilla_sin_llenar_sigue_contando(self, texto, marcas):
        from app.services.quality_gate.post_validator import check_sin_placeholders_crudos
        from app.services.validador_dictamen import check_placeholders

        halladas = marcas_sin_llenar(texto)
        assert halladas == (marcas or ["[VALOR REAL]", "[CODIGO]", "[ENTIDAD]"])
        assert gs.anotaciones_del_prompt(texto) == halladas
        assert not check_sin_placeholders_crudos(texto).ok
        assert not check_placeholders(texto)["aprobado"]

    def test_lo_que_viene_entre_corchetes_en_la_glosa_tampoco(self):
        glosa = "CO0801 - NO CUBIERTO - CUPS 990101 - TERAPIA [protocolo  Interno] - Valor objetado: $ 1"
        escrito = "RESPECTO DE LA TERAPIA [PROTOCOLO INTERNO] Y DEL [PROTOCOLO EXTERNO]."
        assert marcas_sin_llenar(escrito) == ["[PROTOCOLO INTERNO]", "[PROTOCOLO EXTERNO]"]
        assert marcas_sin_llenar(escrito, glosa) == ["[PROTOCOLO EXTERNO]"]
        assert gs.anotaciones_del_prompt(escrito, glosa) == ["[PROTOCOLO EXTERNO]"]

    def test_m150_el_texto_fijo_con_delay_ya_no_queda_no_listo(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "M150", ["no se usa"])
        assert r.modelo_ia == "texto_fijo" and recibido == []
        assert "COLGAJO [DELAY]" in r.dictamen
        assert _MOTIVO_MARCAS not in (r.motivos_bloqueo or [])
        assert not r.bloqueado_para_radicar

    def test_la_casilla_de_verdad_sigue_dejando_no_listo(self, monkeypatch):
        escrito = _neutro("M122").replace("POR FOMAG", "POR [NOMBRE DEL PAGADOR]")
        r, _ = _correr(monkeypatch, "M122", [escrito])
        assert r.bloqueado_para_radicar
        assert _MOTIVO_MARCAS in (r.motivos_bloqueo or [])

    def test_m150_tampoco_pierde_puntaje_por_el_corchete(self, monkeypatch, caplog):
        import logging

        with caplog.at_level(logging.WARNING, logger="motor_glosas"):
            _correr(monkeypatch, "M150", ["no se usa"])
        assert "[PLACEHOLDERS]" not in caplog.text
        assert "[ANOTACIONES-DEL-PROMPT]" not in caplog.text

    def test_de_punta_a_punta_el_corchete_que_solo_trae_la_glosa(self, monkeypatch):
        """Un nombre con corchetes que no está en ningún catálogo: lo trae la glosa."""
        glosa = (
            "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - NO CUBIERTO - CUPS "
            "990101 - TERAPIA GRUPAL [PROTOCOLO INTERNO] - Valor objetado: $ 80.000"
        )
        assert "PROTOCOLO INTERNO" not in corchetes_de_los_nombres_oficiales()
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE COBERTURA, INTERPUESTA POR SANITAS, "
            "RESPECTO DE LA TERAPIA GRUPAL [PROTOCOLO INTERNO], POR VALOR OBJETADO DE $ 80.000. "
            "LA ENTIDAD NO PRECISA LA NORMA EN QUE APOYA LA EXCLUSIÓN. SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA."
        )
        r, _ = _motor(monkeypatch, glosa, [escrito], eps="SANITAS", fecha_radicacion="2026-10-01")
        assert _MOTIVO_MARCAS not in (r.motivos_bloqueo or [])
        # Y el que no trae la glosa, sí.
        r, _ = _motor(
            monkeypatch,
            glosa.replace(" [PROTOCOLO INTERNO]", ""),
            [escrito],
            eps="SANITAS",
            fecha_radicacion="2026-10-01",
        )
        assert _MOTIVO_MARCAS in (r.motivos_bloqueo or [])

    def test_el_validador_de_las_secciones_mira_tambien_la_glosa(self):
        from app.services.quality_gate.post_validator import post_validar_dictamen

        glosa = (
            "CO0801 - NO CUBIERTO - CUPS 990101 - TERAPIA [PROTOCOLO INTERNO] - Valor objetado: $ 1"
        )
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA CO0801, RESPECTO DE LA TERAPIA [PROTOCOLO INTERNO]. SE "
            "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        con_la_glosa = post_validar_dictamen(escrito, eps="SANITAS", texto_glosa_input=glosa)
        assert con_la_glosa.checks["placeholders_crudos"].ok
        sin_ella = post_validar_dictamen(
            escrito, eps="SANITAS", texto_glosa_input="CO0801 - NO CUBIERTO"
        )
        assert not sin_ella.checks["placeholders_crudos"].ok


# ═══════════════════════════════════════════════════════════════════════
#  4 · La diferencia de cantidades: las formas que faltaban y la fórmula
# ═══════════════════════════════════════════════════════════════════════

# 26-11-2026 (P-251, MG-25; Yesid: «si quítelo también, no se acepta nada»): la fórmula
# ya no ofrece reconocer el valor. La de antes queda para probar que ya no pasa.
_FORMULA = (
    "ESE HUS NO ACEPTA LA GLOSA DE PLANO. EL HOSPITAL VERIFICARÁ EL REGISTRO DEL SERVICIO Y LO "
    "PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA EN LO QUE NO CORRESPONDA."
)
_FORMULA_DE_ANTES = (
    "ESE HUS NO ACEPTA LA GLOSA DE PLANO. EL HOSPITAL VERIFICARÁ EL REGISTRO DEL SERVICIO Y, SI "
    "SE CONFIRMA LA DIFERENCIA, RECONOCE ESE VALOR; DE LO CONTRARIO, APORTARÁ EL REGISTRO. SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA EN LO QUE NO CORRESPONDA."
)


class TestLaDiferenciaDeCantidades:
    @pytest.mark.parametrize(
        "frase",
        [
            # M125
            "DADO QUE LA SUPUESTA DIFERENCIA EN LA CANTIDAD FACTURADA NO SE CORROBORA EN LOS "
            "SOPORTES PRESENTADOS.",
            # M148
            "DADO QUE LA ENTIDAD ALEGÓ FACTURAR 7 SESIONES Y EN LOS SOPORTES SOLO CONSTAN 1, Y NO "
            "SE ADJUNTÓ DOCUMENTACIÓN QUE CONFIRME LA DISCREPANCIA.",
            "LA DISCREPANCIA ALEGADA NO SE EVIDENCIA EN EL EXPEDIENTE.",
            # Las que ya veía.
            "NO EXISTE DIFERENCIA ENTRE LO FACTURADO Y LO PRESTADO.",
            "LA ENTIDAD NO HA PROPORCIONADO PRUEBAS QUE CONFIRMEN ESE DESVIACIÓN.",
        ],
    )
    def test_niega_la_diferencia(self, frase):
        assert gs.donde_niega_la_diferencia(frase) is not None

    @pytest.mark.parametrize(
        "frase",
        [
            _FORMULA,
            # La otra mitad de la fórmula: lo condicionado no niega.
            "EL HOSPITAL VERIFICARÁ EL REGISTRO Y, SI LA DIFERENCIA NO SE CONFIRMA, APORTARÁ EL "
            "REGISTRO DE CADA SESIÓN.",
            "SI NO HAY DIFERENCIA, EL HOSPITAL APORTARÁ EL REGISTRO DE CADA CONSULTA.",
            "EL HOSPITAL VERIFICARÁ LA DIFERENCIA DE CANTIDADES Y, SI NO SE CORROBORA, ANEXARÁ EL "
            "REGISTRO.",
            # No habla de la cantidad.
            "LA DIFERENCIA TARIFARIA NO SE SUSTENTA EN NINGUNA CLÁUSULA.",
            "NO SE ADJUNTÓ DOCUMENTACIÓN DE LA AUTORIZACIÓN.",
        ],
    )
    def test_no_niega_la_diferencia(self, frase):
        assert gs.donde_niega_la_diferencia(frase) is None

    @pytest.mark.parametrize("caso", ["M094", "M125", "M148", "M149"])
    def test_los_cuatro_escritos_no_traian_la_formula(self, caso):
        assert not gs.trae_la_formula_del_auditor(ESCRITOS[caso])

    def test_trae_la_formula(self):
        assert gs.trae_la_formula_del_auditor(_FORMULA)
        assert not gs.ofrece_reconocer_el_valor(_FORMULA)

    @pytest.mark.parametrize(
        "frase",
        [
            _FORMULA_DE_ANTES,
            "EL HOSPITAL VERIFICARÁ EL REGISTRO Y, DE CONFIRMARSE LA DIFERENCIA, SE ACEPTARÁ.",
            "EN CASO DE QUE SE COMPRUEBE, EL HOSPITAL RECONOCERÁ EL VALOR OBJETADO.",
        ],
    )
    def test_lo_que_era_la_formula_ahora_ofrece_reconocer(self, frase):
        """Hasta el 26-11-2026 contaban como la fórmula; desde P-251 (MG-25) son lo que
        no puede quedar."""
        assert not gs.trae_la_formula_del_auditor(frase)
        assert gs.ofrece_reconocer_el_valor(frase)

    def test_la_formula_al_reves_no_cuenta(self):
        """M094: «…Y, DE SER CORRECTO, RECONOCERÁ EL VALOR FACTURADO»."""
        assert "DE SER CORRECTO, RECONOCERÁ EL VALOR FACTURADO" in ESCRITOS["M094"]

    @pytest.mark.parametrize("caso", ["M125", "M148"])
    def test_si_niega_se_pide_el_segundo_intento_y_si_insiste_no_listo(self, monkeypatch, caso):
        r, recibido = _correr(monkeypatch, caso, [ESCRITOS[caso]])
        assert len(recibido) >= 2
        assert (
            "El escrito niega la diferencia de cantidades que precisa la entidad" in recibido[1][1]
        )
        assert (
            "y lo pondrá a disposición de la entidad en la mesa de conciliación" in recibido[1][1]
        )
        assert r.bloqueado_para_radicar
        assert _MOTIVO_CANTIDADES in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    @pytest.mark.parametrize("caso", ["M125", "M148"])
    def test_con_la_formula_en_el_segundo_intento_queda_listo(self, monkeypatch, caso):
        r, recibido = _correr(monkeypatch, caso, [ESCRITOS[caso], _FORMULA])
        assert len(recibido) == 2
        assert _MOTIVO_CANTIDADES not in (r.motivos_bloqueo or [])
        assert "Y LO PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN" in (
            gs._todo_el_escrito(r.dictamen)
        )
        assert r.accion_ia == "REVISAR"

    @pytest.mark.parametrize("caso", ["M094", "M149"])
    def test_sin_negar_pero_sin_la_formula_se_pide_una_vez_y_queda_no_listo(
        self, monkeypatch, caso
    ):
        r, recibido = _correr(monkeypatch, caso, [ESCRITOS[caso]])
        assert len(recibido) == 2, "Se pide una sola vez."
        pedido = recibido[1][1]
        assert "el escrito no dice que el hospital verificará el registro" in pedido
        assert "y lo pondrá a disposición de la entidad en la mesa de conciliación" in pedido
        # Negar frena por su lado (30-09, 09-10 y 13-10). Desde P-186 (PN-77,
        # 23-11-2026; Yesid: «NO LISTO»), quedarse sin la fórmula también.
        assert _MOTIVO_CANTIDADES not in (r.motivos_bloqueo or [])
        assert r.bloqueado_para_radicar
        assert (
            "No dice que el hospital verificará el registro y lo pondrá a disposición en la "
            "mesa de conciliación, o le ofrece reconocer el valor a la entidad"
        ) in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    def test_con_la_formula_no_se_pide_nada(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "M149", [_FORMULA.replace("DE PLANO", "FA0801")])
        assert all(
            "no dice que el hospital verificará" not in usuario
            for _sistema, usuario in recibido[1:]
        )
        assert _MOTIVO_CANTIDADES not in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  5 · El servicio facturado en $ 0 que el escrito calla (P-183)
# ═══════════════════════════════════════════════════════════════════════


class TestElCeroQueElEscritoCalla:
    @pytest.mark.parametrize(
        "texto, lo_dice",
        [
            ("SEGÚN LA PROPIA GLOSA EL SERVICIO FIGURA FACTURADO EN $ 0, DE MODO QUE", True),
            ("FACTURADO POR VALOR DE $0.", True),
            ("SE FACTURÓ EN CERO PESOS.", True),
            ("FIGURA EN $ 0,00 EN LA FACTURA", True),
            ("POR VALOR OBJETADO DE $ 32.400", False),
            ("UN DESCUENTO DE $ 0,50 POR UNIDAD", False),
            ("POR $ 05.000", False),
        ],
    )
    def test_dice_el_cero(self, texto, lo_dice):
        assert gs.dice_que_se_facturo_en_cero(texto) is lo_dice

    def test_m116_callo_el_cero_y_ahora_se_le_pide(self, monkeypatch):
        assert not gs.dice_que_se_facturo_en_cero(ESCRITOS["M116"])
        r, recibido = _correr(monkeypatch, "M116", [ESCRITOS["M116"]])
        assert (
            "LA GLOSA OBJETA PLATA DE UN SERVICIO QUE ELLA MISMA TRAE FACTURADO EN $ 0"
            in (recibido[0][0])
        )
        assert len(recibido) >= 2
        assert "trae facturado en $ 0, y el escrito no lo dice" in recibido[1][1]
        # No frena: el aviso para el auditor ya sale.
        assert "LA GLOSA SUPERA EL VALOR FACTURADO" in r.dictamen
        assert not any("$ 0" in m for m in (r.motivos_bloqueo or []))

    def test_si_el_escrito_lo_dice_no_se_pide(self, monkeypatch):
        c = _CASOS_4["M116"]
        escrito = (
            f"ESE HUS NO ACEPTA LA GLOSA FA0803, INTERPUESTA POR {c['eps']}, POR VALOR OBJETADO "
            "DE $ 32.400. SEGÚN LA PROPIA GLOSA EL SERVICIO FIGURA FACTURADO EN $ 0, DE MODO QUE "
            "NO HAY VALOR COBRADO DEL CUAL DESCONTAR $ 32.400. SE SOLICITA A LA ENTIDAD PRECISAR "
            "SOBRE QUÉ VALOR FACTURADO APLICA LA OBJECIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        _r, recibido = _correr(monkeypatch, "M116", [escrito])
        assert all("el escrito no lo dice" not in usuario for _s, usuario in recibido[1:])


# ═══════════════════════════════════════════════════════════════════════
#  6 · Tres frases que el propio motor le inducía a la IA
# ═══════════════════════════════════════════════════════════════════════

_CON_ALTERNATIVO_FALSO = ["M057", "M063", "M072", "M122", "M124", "M162", "M188"]


class TestElCupsAlternativoQueEraElDeLaGlosa:
    @pytest.mark.parametrize("caso", _CON_ALTERNATIVO_FALSO)
    def test_el_cups_del_renglon_no_es_un_alternativo(self, caso):
        c = _CASOS_4[caso]
        assert extraer_puntos_eps(c["glosa"]).get("cups_alternativo") is None
        renglon = _servicio_del_renglon_del_concepto(c["glosa"])
        assert renglon and f"CUPS {renglon[0]} - {renglon[1]}" in c["glosa"]

    @pytest.mark.parametrize("caso", ["M122", "M162"])
    def test_a_la_ia_ya_no_se_le_ordena_refutarlo(self, monkeypatch, caso):
        _r, recibido = _correr(monkeypatch, caso, [_neutro(caso)])
        assert "CUPS alternativo (" not in recibido[0][1]

    @pytest.mark.parametrize(
        "glosa, alternativo",
        [
            (
                "TA0801 - CUPS 39147B-18 - RAFIA - Valor objetado: $ 9.000 - SE RECONOCE TARIFA "
                "SOAT UVB VIGENTE CODIGO 39143",
                "39143",
            ),
            ("TA0801 SE RECONOCE TARIFA SOAT CODIGO 39143 Y NO EL FACTURADO", "39143"),
            ("TA0801 - SE RECONOCE TARIFA SOAT VIGENTE - CUPS 890302 - Valor objetado: $ 9", None),
        ],
    )
    def test_el_alternativo_de_verdad_se_sigue_viendo(self, glosa, alternativo):
        assert extraer_puntos_eps(glosa).get("cups_alternativo") == alternativo

    def test_en_toda_la_bateria_4_ningun_alternativo_es_el_cups_del_renglon(self):
        malos = [
            c["id"]
            for c in _CASOS_4.values()
            if (alt := extraer_puntos_eps(c["glosa"]).get("cups_alternativo"))
            and re.search(rf"\bCUPS\s+{re.escape(alt)}\s+-\s", c["glosa"])
        ]
        assert malos == []

    def test_el_renglon_con_el_valor_facturado_por_delante_se_lee(self):
        """«… - CUPS x - servicio - Valor facturado: $ … - Valor objetado: $ …»."""
        con_renglon = [c for c in _CASOS_4.values() if re.search(r"\bCUPS\s+\S+\s+-\s", c["glosa"])]
        leidos = [c for c in con_renglon if _servicio_del_renglon_del_concepto(c["glosa"])]
        assert len(con_renglon) == 480
        assert len(leidos) >= 440  # eran 30
        # El de la pantalla, como siempre.
        assert _servicio_del_renglon_del_concepto(
            "TA0801 - TARIFA - CUPS 871121 - RADIOGRAFIA DE TORAX - Valor objetado: $ 50.000"
        ) == ("871121", "RADIOGRAFIA DE TORAX")


class TestElCodigoDeOtroSistema:
    @pytest.mark.parametrize(
        "caso, escrito, lo_que_es",
        [
            (
                "M134",
                "RESPECTO DEL PROCEDIMIENTO FACTURADO CON CUPS 2641, POR VALOR OBJETADO DE $ 360.300.",
                "la Resolución 2641 de 2024",
            ),
            (
                "M193",
                "LA AUTORIZACIÓN CUPS 15695699 CORRESPONDE A TERAPIA FÍSICA INTEGRAL.",
                "la autorización 15695699",
            ),
        ],
    )
    def test_dice_que_es_ese_numero_segun_la_glosa(self, caso, escrito, lo_que_es):
        hallazgos = [
            i
            for i in verificar_citas(f"<p>{escrito}</p>", evidencia=_CASOS_4[caso]["glosa"])[
                "issues"
            ]
            if i["tipo"] == "CODIGO_NO_ES_CUPS"
        ]
        assert len(hallazgos) == 1
        assert lo_que_es in hallazgos[0]["detalle"]
        assert f"llámelo por lo que es: {lo_que_es}" in hallazgos[0]["sugerencia"]
        assert "otro sistema" not in (hallazgos[0]["detalle"] + hallazgos[0]["sugerencia"]).lower()

    def test_si_la_glosa_no_dice_que_es_no_le_inventa_un_nombre(self):
        hallazgos = [
            i
            for i in verificar_citas(
                "<p>EL PROCEDIMIENTO CUPS 12345678901 FUE FACTURADO.</p>", evidencia="TA0801 - X"
            )["issues"]
            if i["tipo"] == "CODIGO_NO_ES_CUPS"
        ]
        assert len(hallazgos) == 1
        assert "Quite la palabra CUPS de ese número" in hallazgos[0]["sugerencia"]
        assert "no le ponga un nombre que la glosa no trae" in hallazgos[0]["sugerencia"]
        assert "otro sistema" not in (hallazgos[0]["detalle"] + hallazgos[0]["sugerencia"]).lower()

    def test_los_dos_escritos_de_la_tanda_la_traian(self):
        assert "CÓDIGO DE OTRO SISTEMA 2641" in ESCRITOS["M134"]
        assert "ESE CÓDIGO DE OTRO SISTEMA" in ESCRITOS["M193"]

    def test_el_codigo_de_la_casa_y_el_cum_siguen_con_su_nombre(self):
        de_la_casa = verificar_citas("<p>LA CÁNULA NASAL FACTURADA ES LA CUPS FMQ0899-1.</p>")
        assert any("codigo institucional del HUS" in i["sugerencia"] for i in de_la_casa["issues"])
        cum = verificar_citas("<p>EL MEDICAMENTO CUPS 1982214-2 FUE FACTURADO.</p>")
        assert any("CUM (medicamento)" in i["sugerencia"] for i in cum["issues"])


class TestLaEpsDelAfiliado:
    def test_m199_traia_la_frase_rota(self):
        assert "CARGADA A LA ENTIDAD PAGADORA AFILIADO" in ESCRITOS["M199"]

    @pytest.mark.parametrize(
        "frase",
        [
            "LA ATENCIÓN DEBE SER CARGADA A LA EPS DEL AFILIADO; EL HOSPITAL PONE A DISPOSICIÓN",
            "DEBE COBRARSE A LA EPS A LA QUE ESTÁ AFILIADO EL PACIENTE.",
            "CORRESPONDE A LA EPS DE ORIGEN DEL USUARIO.",
        ],
    )
    def test_la_eps_de_otro_no_se_cambia(self, frase):
        assert gs._neutralizar_eps_inventada(frase, "POSITIVA") == frase

    @pytest.mark.parametrize(
        "frase, sale",
        [
            ("SEGÚN LA EPS SALUDCO, EL SERVICIO", "SEGÚN LA ENTIDAD PAGADORA, EL SERVICIO"),
            ("COMO DIJO LA EPS SANITAS EN SU OFICIO", "COMO DIJO LA ENTIDAD PAGADORA EN SU OFICIO"),
        ],
    )
    def test_la_eps_inventada_o_ajena_se_sigue_quitando(self, frase, sale):
        assert gs._neutralizar_eps_inventada(frase, "POSITIVA") == sale

    def test_de_punta_a_punta_la_frase_sale_entera(self, monkeypatch):
        c = _CASOS_4["M199"]
        escrito = (
            f"ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE COBERTURA, INTERPUESTA POR "
            f"{c['eps']}, POR VALOR OBJETADO DE {c['valor_principal']}. LA ENTIDAD AFIRMA QUE EL "
            "EVENTO ES DE ORIGEN COMÚN Y NO LABORAL, SUGIRIENDO QUE LA ATENCIÓN DEBE SER CARGADA "
            "A LA EPS DEL AFILIADO; EL HOSPITAL PONE A DISPOSICIÓN LA HISTORIA CLÍNICA. SE "
            "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        r, _ = _correr(monkeypatch, "M199", [escrito])
        texto = gs._todo_el_escrito(r.dictamen)
        assert "CARGADA A LA EPS DEL AFILIADO" in texto
        assert "ENTIDAD PAGADORA AFILIADO" not in texto
