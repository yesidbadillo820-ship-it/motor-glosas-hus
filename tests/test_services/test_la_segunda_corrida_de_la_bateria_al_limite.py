"""Lo que mostró la segunda corrida de la batería «al límite» (12-11-2026, 14:08).

Yesid corrió en el PC los 16 casos arreglados por el PR #1143, con el código c6d42050
(`BATERIA_IA_limite_b5_c6d42050.xlsx`): una vuelta, todo escrito por Groq, IA de pago
apagada. La regla nueva sí llegó: los 15 casos de cobro doble y de cantidades salieron
con la recomendación REVISAR (antes, dos decían defender el 100 %) y 10 trajeron la
fórmula «verificará el registro y, si se confirma, reconoce ese valor» (antes, ninguno).
El del L099 quitó la frase que la glosa mandaba escribir cuando se le pidió.

Pero cuatro escritos siguieron saliendo LISTO y mal (L002, L008, L086 y L089), por
defectos del motor que estas pruebas dejan fijos:

1. **Los frenos no veían cuatro formas de negar:** «SIN QUE EXISTAN INCONSISTENCIAS EN
   LAS CANTIDADES» (L086), «LA SUPUESTA DIFERENCIA NO ESTÁ FUNDAMENTADA» (L008), «EL
   HOSPITAL NO HA RECIBIDO NINGÚN DOCUMENTO QUE CONFIRME LA SUPUESTA SOBREFACTURACIÓN»
   (L089) y «LA EPS ALEGÓ UNA DIFERENCIA DE CANTIDAD… SIN PRESENTAR SOPORTE DOCUMENTAL»
   (L009).
2. **La sección de una causal adicional no tenía segundo intento** (L086): recibió la
   regla, negó la diferencia, y nadie le pidió corregirlo como sí se le pide al código
   principal.
3. **El freno de cantidades leía el escrito entero.** En L087 la sección de TARIFA
   decía de su propia causal «LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EXISTEN DIFERENCIAS
   CON LOS VALORES PACTADOS NO SE AJUSTA», y eso contaba como negar la cantidad de otra
   causal. Ahora cada causal con lo suyo; y en una causal que no es de cantidades, el
   molde solo cuenta si habla de una cantidad.
4. **Un chequeo de la batería acusaba al hospital de lo que dice la entidad** (L006):
   «DADO QUE LA ENTIDAD ALEGÓ QUE LA ORDEN MÉDICA INDICA CUATRO PRUEBAS…».

Lo que NO arregla esto: el L002 no niega nada con palabras y tampoco trae la fórmula
(«SE RECHAZA LA OBJECIÓN DE LA EPS»); sale LISTO con REVISAR. Si debe quedar NO LISTO
lo decide Yesid (P-186): en esta corrida, los cinco escritos sin la fórmula son los
cinco malos.

Los casos son los de `tools/bateria_ia_casos_5.json`, inventados, sin pacientes. Los
escritos están copiados tal cual del Excel (`escritos_de_la_bateria_al_limite_2.py`).
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path

import pytest

from app.services import glosa_service as gs
from app.services import multi_codigo as mc
from app.services import reglas_casos_fno as rcf
from app.services.frase_ordenada import frase_ordenada_que_copia
from tests.test_services.escritos_de_la_bateria_al_limite import ESCRITOS as ESCRITOS_1
from tests.test_services.escritos_de_la_bateria_al_limite_2 import ESCRITOS
from tests.test_services.test_bateria_9c39ebc3_cobrodoble import _motor, _SinExpediente

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))
import probar_ia as pia  # noqa: E402

_CASOS = {
    c["id"]: c
    # 30-11-2026: las respuestas de la IA de estas pruebas se grabaron con los casos de la
    # batería como era antes de la malla del 18-11-2026 (la copia fija de abajo). La de
    # `tools/` se volvió a generar con la malla nueva y sus casos cambiaron.
    for c in json.loads(
        (RAIZ / "tests" / "test_services" / "bateria_ia_casos_5_grabada.json").read_text("utf-8")
    )["casos"]
}
_MOTIVO_CANTIDADES = (
    "Niega la diferencia de cantidades que precisa la entidad sin un registro que lo pruebe"
)
_MOTIVO_COBRO_DOBLE = "Niega el cobro doble que precisa la entidad sin un registro que lo pruebe"
_FORMULA = (
    "ESE HUS NO ACEPTA LA GLOSA DE PLANO. EL HOSPITAL VERIFICARÁ EL REGISTRO DEL SERVICIO Y, SI "
    "SE CONFIRMA LA DIFERENCIA, RECONOCE ESE VALOR; DE LO CONTRARIO, APORTARÁ EL REGISTRO. SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA EN LO QUE NO CORRESPONDA."
)
_MOLDE_DE_TARIFA = (
    "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL VALOR FACTURADO SUPERA LA TARIFA PACTADA NO SE "
    "AJUSTA AL CONTRATO."
)


def _glosa(caso: str) -> str:
    """La glosa como la lee el motor: en mayúsculas y sin ruido."""
    return rcf.limpiar_ruido_glosa(_CASOS[caso]["glosa"].upper())


def _secciones(escrito: str) -> list[tuple[str, str]]:
    """El escrito de varias causales, partido por el encabezado de cada una."""
    partes = [
        p.strip()
        for p in re.split(r"(?=ESE HUS NO ACEPTA LA GLOSA [A-Z]{2}\d{4})", escrito)
        if p.strip()
    ]
    return [(re.search(r"GLOSA ([A-Z]{2}\d{4})", p).group(1), p) for p in partes]


def _dictamen(bloques: list[tuple[str, str]]) -> str:
    """El HTML del escrito como lo arma el motor: el primer bloque es el del código
    principal y los demás van cada uno en su sección."""
    html = (
        '<div><h4 style="color:#0f172a;">ARGUMENTACIÓN JURÍDICA</h4>'
        f'<div style="font-size:12px;">{bloques[0][1]}</div></div>'
    )
    return html + "".join(mc._wrap_seccion_html(codigo, texto) for codigo, texto in bloques[1:])


def _niegan(caso: str, bloques: list[tuple[str, str]]) -> list[str]:
    c = _CASOS[caso]
    return gs.causales_que_niegan_la_diferencia(
        _dictamen(bloques),
        texto_glosa=_glosa(caso),
        codigos=c["codigos"],
        codigo_principal=c["codigo_principal"],
        texto_del_principal=mc.tramo_del_codigo(_glosa(caso), c["codigo_principal"], c["codigos"]),
    )


def _correr(monkeypatch, caso: str, respuestas: list[str]):
    c = _CASOS[caso]
    return _motor(
        monkeypatch, c["glosa"], respuestas, eps=c["eps"], fecha_radicacion=c["fecha_radicacion"]
    )


# ═══════════════════════════════════════════════════════════════════════
#  1 · Las formas de negar que los frenos no veían
# ═══════════════════════════════════════════════════════════════════════


class TestLasFormasDeNegarDeLaSegundaCorrida:
    def test_l008_el_escrito_del_pc_ya_se_ve(self):
        assert "LA SUPUESTA DIFERENCIA NO ESTÁ FUNDAMENTADA" in ESCRITOS["L008"]
        assert gs.donde_niega_la_diferencia(ESCRITOS["L008"]) is not None

    def test_l009_en_la_glosa_de_tarifa_cargarle_la_prueba_tambien_se_ve(self):
        assert "SIN PRESENTAR SOPORTE DOCUMENTAL" in ESCRITOS["L009"]
        m = gs.donde_niega_la_diferencia(ESCRITOS["L009"], solo_si_habla_de_la_cantidad=True)
        assert m is not None and m.group(0).startswith("SIN PRESENTAR")

    @pytest.mark.parametrize(
        "frase",
        [
            # L086
            "FACTURADO SEGÚN LA TARIFA SOAT PLENO, SIN QUE EXISTAN INCONSISTENCIAS EN LAS "
            "CANTIDADES.",
            "NO EXISTEN INCONSISTENCIAS EN LA CANTIDAD FACTURADA.",
            "NO SE EVIDENCIAN DISCREPANCIAS ENTRE LO COBRADO Y LO PRESTADO.",
            # L008
            "SE CONCLUYE QUE LA SUPUESTA DIFERENCIA NO ESTÁ FUNDAMENTADA.",
            "LA DISCREPANCIA ALEGADA NO ESTÁ PROBADA.",
            # L089
            "LA RESOLUCIÓN 2284/2023 REQUIERE PRUEBAS QUE SUSTENTEN LAS DIFERENCIAS RECLAMADAS, Y "
            "EL HOSPITAL NO HA RECIBIDO NINGÚN DOCUMENTO QUE CONFIRME LA SUPUESTA SOBREFACTURACIÓN.",
            # L009
            "LA EPS ALEGÓ UNA DIFERENCIA DE CANTIDAD (12 ESTUDIOS FACTURADOS VS 7 INFORMES) SIN "
            "PRESENTAR SOPORTE DOCUMENTAL.",
        ],
    )
    def test_niega_la_diferencia(self, frase):
        assert gs.donde_niega_la_diferencia(frase) is not None

    @pytest.mark.parametrize(
        "frase",
        [
            _FORMULA,
            # Lo condicionado es la otra mitad de la fórmula.
            "SI NO EXISTEN INCONSISTENCIAS EN LAS CANTIDADES, EL HOSPITAL APORTARÁ EL REGISTRO.",
            "EL HOSPITAL VERIFICARÁ LA DIFERENCIA Y, SI NO ESTÁ FUNDAMENTADA, APORTARÁ EL REGISTRO.",
            # Otra discusión: la tarifa, la autorización.
            "NO EXISTEN DIFERENCIAS CON LOS VALORES PACTADOS.",
            "LA TARIFA SE APLICÓ SIN QUE EXISTAN DIFERENCIAS TARIFARIAS.",
            "LA EPS OBJETA LA AUTORIZACIÓN SIN PRESENTAR SOPORTE DOCUMENTAL.",
            "EL HOSPITAL NO HA RECIBIDO NINGÚN DOCUMENTO DE LA AUTORIZACIÓN.",
        ],
    )
    def test_no_niega_la_diferencia(self, frase):
        assert gs.donde_niega_la_diferencia(frase) is None

    def test_en_el_cobro_doble_tambien_cuenta_cargarle_la_prueba_asi(self):
        """La pieza «no hay prueba de…» la comparten los dos frenos."""
        assert gs.donde_niega_la_duplicidad(
            "LA EPS ALEGÓ LA DUPLICIDAD SIN PRESENTAR PRUEBA ALGUNA."
        )
        assert gs.donde_niega_la_duplicidad(
            "EL HOSPITAL NO HA RECIBIDO NINGÚN DOCUMENTO QUE PRUEBE EL COBRO DOBLE."
        )
        assert gs.donde_niega_la_duplicidad("LA EPS OBJETA SIN PRESENTAR SOPORTE.") is None

    def test_l008_de_punta_a_punta_ahora_queda_no_listo(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "L008", [ESCRITOS["L008"]])
        assert len(recibido) >= 2
        assert (
            "El escrito niega la diferencia de cantidades que precisa la entidad" in recibido[1][1]
        )
        assert r.bloqueado_para_radicar
        assert _MOTIVO_CANTIDADES in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"


# ═══════════════════════════════════════════════════════════════════════
#  2 · Cada causal con lo suyo, y el molde que habla de otra cosa
# ═══════════════════════════════════════════════════════════════════════


class TestCadaCausalConLoSuyo:
    def test_los_tres_escritos_de_varias_causales_se_parten_en_sus_tres_secciones(self):
        for caso in ("L086", "L087", "L089"):
            assert [c for c, _ in _secciones(ESCRITOS[caso])] == _CASOS[caso]["codigos"]

    def test_la_seccion_de_tarifa_que_discute_su_causal_no_niega_la_cantidad(self):
        """L087: la sección de tarifa trae el molde; la de cantidades, la fórmula."""
        bloques = _secciones(ESCRITOS["L087"])
        tarifa = dict(bloques)["TA2301"]
        assert "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EXISTEN DIFERENCIAS CON LOS VALORES" in tarifa
        # A solas y con la regla de la causal de cantidades, el molde sí se ve:
        assert gs.donde_niega_la_diferencia(tarifa) is not None
        # pero en el escrito, la sección de tarifa no es la de la diferencia.
        solo_la_formula = [("FA2301", _FORMULA.replace("DE PLANO", "FA2301"))] + bloques[1:]
        assert _niegan("L087", solo_la_formula) == []

    def test_l087_lo_que_lo_dejo_no_listo_esta_en_la_seccion_de_cantidades(self):
        """«…RECHAZA LA MODIFICACIÓN UNILATERAL DE CANTIDADES SIN PRUEBA ADICIONAL» es
        cargarle la prueba a la entidad, y va en la sección de la causal FA2301."""
        assert "SIN PRUEBA ADICIONAL" in dict(_secciones(ESCRITOS["L087"]))["FA2301"]
        assert _niegan("L087", _secciones(ESCRITOS["L087"])) == ["FA2301"]

    def test_l086_la_seccion_de_cantidades_que_niega_se_ve(self):
        bloques = _secciones(ESCRITOS["L086"])
        assert "SIN QUE EXISTAN INCONSISTENCIAS EN LAS CANTIDADES" in dict(bloques)["FA0801"]
        assert _niegan("L086", bloques) == ["FA0801"]

    def test_l089_el_codigo_principal_que_niega_se_ve(self):
        assert _niegan("L089", _secciones(ESCRITOS["L089"])) == ["FA2301"]

    def test_con_la_formula_en_su_seccion_nadie_niega(self):
        for caso in ("L086", "L089"):
            bloques = [
                (c, _FORMULA.replace("DE PLANO", c) if c.startswith("FA") else texto)
                for c, texto in _secciones(ESCRITOS[caso])
            ]
            assert _niegan(caso, bloques) == []

    def test_con_un_solo_bloque_se_mira_el_escrito_entero_como_antes(self):
        dictamen = _dictamen([("FA0801", ESCRITOS["L008"])])
        assert gs.causales_que_niegan_la_diferencia(
            dictamen, texto_glosa=_glosa("L008"), codigos=["FA0801"], codigo_principal="FA0801"
        ) == ["FA0801"]
        sin_negar = _dictamen([("FA0801", _FORMULA)])
        assert (
            gs.causales_que_niegan_la_diferencia(
                sin_negar,
                texto_glosa=_glosa("L008"),
                codigos=["FA0801"],
                codigo_principal="FA0801",
            )
            == []
        )

    # ── El molde, en una causal que no es de cantidades ──

    def test_en_la_causal_de_cantidades_el_molde_cuenta_siempre(self):
        """Lo que decidió Yesid el 09-10-2026 no cambia."""
        assert gs.donde_niega_la_diferencia(_MOLDE_DE_TARIFA) is not None
        assert gs.es_causal_de_cantidades("FA0801") and not gs.es_causal_de_cantidades("TA0801")

    @pytest.mark.parametrize(
        "frase",
        [
            _MOLDE_DE_TARIFA,
            "LA ALEGACIÓN DE QUE LA TARIFA PACTADA ES OTRA NO SE AJUSTA AL ANEXO.",
            # El número de una norma no es una cantidad.
            "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL ARTÍCULO 57 DE LA LEY 1438 LE IMPONE LA CARGA "
            "AL PRESTADOR NO SE AJUSTA A SU TEXTO.",
            "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE SOLO SE RECONOCEN $ 105.400 NO SE AJUSTA.",
            "EL VALOR FUE CORRECTAMENTE FACTURADO SEGÚN LA TARIFA DEL CONTRATO.",
        ],
    )
    def test_en_otra_causal_lo_que_no_habla_de_una_cantidad_no_cuenta(self, frase):
        assert gs.donde_niega_la_diferencia(frase, solo_si_habla_de_la_cantidad=True) is None

    @pytest.mark.parametrize(
        "frase",
        [
            "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE SE FACTURARON 12 ESTUDIOS Y SOLO 7 TIENEN "
            "INFORME NO SE AJUSTA A LOS REGISTROS.",
            "LA ALEGACIÓN DE QUE SOLO CUATRO DE LAS NUEVE PRUEBAS TIENEN REPORTE NO SE AJUSTA.",
            "LAS 12 UNIDADES FUERON CORRECTAMENTE FACTURADAS.",
            # Lo que nombra la diferencia o le carga la prueba a la entidad sigue igual.
            "NO EXISTE DIFERENCIA ENTRE LO FACTURADO Y LO PRESTADO.",
            "LA EPS ALEGÓ UNA DIFERENCIA DE CANTIDAD SIN PRESENTAR SOPORTE DOCUMENTAL.",
        ],
    )
    def test_en_otra_causal_lo_que_habla_de_la_cantidad_si_cuenta(self, frase):
        assert gs.donde_niega_la_diferencia(frase, solo_si_habla_de_la_cantidad=True) is not None

    def test_l009_discutir_la_tarifa_con_el_molde_ya_no_frena_por_las_cantidades(self, monkeypatch):
        """El límite que quedó escrito con el PR #1143: en la glosa de tarifa que además
        trae la diferencia, el molde que habla de la tarifa dejaba el escrito NO LISTO
        por «negar la diferencia de cantidades»."""
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA TA0801 POR CONCEPTO DE TARIFAS, INTERPUESTA POR "
            f"COOSALUD, POR VALOR OBJETADO DE $ 1.347.200. {_MOLDE_DE_TARIFA} EL HOSPITAL "
            "VERIFICARÁ EL REGISTRO DE CADA ESTUDIO Y, SI SE CONFIRMA LA DIFERENCIA, RECONOCE ESE "
            "VALOR. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        r, _recibido = _correr(monkeypatch, "L009", [escrito])
        assert _MOTIVO_CANTIDADES not in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    def test_l009_pero_negar_la_cantidad_si_frena(self, monkeypatch):
        r, _recibido = _correr(monkeypatch, "L009", [ESCRITOS["L009"]])
        assert _MOTIVO_CANTIDADES in (r.motivos_bloqueo or [])


# ═══════════════════════════════════════════════════════════════════════
#  3 · El segundo intento, también en la sección de cada causal (L086)
# ═══════════════════════════════════════════════════════════════════════

# 26-11-2026 (P-251, MG-25; Yesid: «si quítelo también, no se acepta nada»): la fórmula
# ya no ofrece reconocer el valor.
_FORMULA_DE_LA_SECCION = (
    "ESE HUS NO ACEPTA LA GLOSA FA0801 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR SALUD MIA, "
    "POR VALOR OBJETADO DE $ 168.000. EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA MUESTRA Y LO "
    "PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA EN LO QUE NO CORRESPONDA."
)
_SIN_NEGAR_Y_SIN_FORMULA = (
    "ESE HUS NO ACEPTA LA GLOSA FA0801 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR SALUD MIA, "
    "POR VALOR OBJETADO DE $ 168.000. LA RESOLUCIÓN 2284 DE 2023 REGULA EL TRÁMITE DE LAS GLOSAS. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _la_seccion(monkeypatch, caso: str, codigo: str, respuestas: list[str], **otro_caso):
    """La sección de una causal adicional, con el motor de verdad y la IA de mentira:
    (el HTML de la sección, [(system, user)] de cada llamada). `otro_caso` cambia la
    glosa, los códigos o el código principal del caso de la batería."""
    import app.services.soportes_autodiscovery_service as sas
    from app.services.quality_gate.orchestrator import QualityGateResult

    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    pedidos: list[tuple[str, str]] = []
    pendientes = list(respuestas)

    async def fake_qg(**kwargs):
        pedidos.append((kwargs["system_prompt"], kwargs["user_prompt"]))
        texto = pendientes.pop(0) if len(pendientes) > 1 else pendientes[0]
        return QualityGateResult(estado="APROBADO", dictamen_final=texto, score_final=90)

    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    c = {**_CASOS[caso], **otro_caso}
    html = asyncio.run(
        mc._generar_seccion_codigo(
            servicio=None,
            codigo=codigo,
            codigo_principal=c["codigo_principal"],
            todos_los_codigos=c["codigos"],
            texto_glosa=rcf.limpiar_ruido_glosa(c["glosa"].upper()),
            eps=c["eps"],
            valor_objetado=c["valor_principal"],
            contexto_pdf="",
            numero_factura="HUS0000999912",
            numero_radicado=None,
            dias_habiles=0,
            es_extemporanea=False,
            es_ratificacion=False,
            tono="conciliador",
            proveedores_disponibles={"groq"},
            con_regla_del_auditor=True,
        )
    )
    return html or "", pedidos


class TestElSegundoIntentoDeLaSeccion:
    def test_l086_a_la_seccion_que_niega_se_le_pide_corregirlo(self, monkeypatch):
        negaba = dict(_secciones(ESCRITOS["L086"]))["FA0801"]
        html, pedidos = _la_seccion(monkeypatch, "L086", "FA0801", [negaba, _FORMULA_DE_LA_SECCION])
        assert len(pedidos) == 2
        assert "LA ENTIDAD PRECISA UNA DIFERENCIA DE CANTIDADES" in pedidos[0][0]
        pedido = pedidos[1][1]
        assert "El escrito niega la diferencia de cantidades que precisa la entidad" in pedido
        assert "y lo pondrá a disposición de la entidad en la mesa de conciliación" in pedido
        assert "Y LO PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN" in html
        assert "SIN QUE EXISTAN INCONSISTENCIAS" not in html

    def test_si_insiste_se_queda_la_primera_y_el_freno_del_final_la_ve(self, monkeypatch):
        negaba = dict(_secciones(ESCRITOS["L086"]))["FA0801"]
        html, pedidos = _la_seccion(monkeypatch, "L086", "FA0801", [negaba])
        assert len(pedidos) == 2, "Se pide una sola vez."
        assert "SIN QUE EXISTAN INCONSISTENCIAS EN LAS CANTIDADES" in html
        bloques = _secciones(ESCRITOS["L086"])
        assert _niegan("L086", bloques) == ["FA0801"]

    def test_sin_la_formula_tambien_se_pide_una_vez(self, monkeypatch):
        html, pedidos = _la_seccion(
            monkeypatch, "L086", "FA0801", [_SIN_NEGAR_Y_SIN_FORMULA, _FORMULA_DE_LA_SECCION]
        )
        assert len(pedidos) == 2
        assert "el escrito no dice que el hospital verificará el registro" in pedidos[1][1]
        assert "Y LO PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN" in html

    def test_dejar_de_negar_ya_es_mejor_aunque_falte_la_formula(self, monkeypatch):
        negaba = dict(_secciones(ESCRITOS["L086"]))["FA0801"]
        html, pedidos = _la_seccion(
            monkeypatch, "L086", "FA0801", [negaba, _SIN_NEGAR_Y_SIN_FORMULA]
        )
        assert len(pedidos) == 2
        assert "SIN QUE EXISTAN INCONSISTENCIAS" not in html

    def test_con_la_formula_desde_el_principio_no_se_pide_nada(self, monkeypatch):
        _html, pedidos = _la_seccion(monkeypatch, "L086", "FA0801", [_FORMULA_DE_LA_SECCION])
        assert len(pedidos) == 1

    def test_a_la_seccion_de_otra_causal_no_se_le_pide_la_formula(self, monkeypatch):
        tarifa = dict(_secciones(ESCRITOS["L086"]))["TA0801"]
        _html, pedidos = _la_seccion(monkeypatch, "L086", "TA0801", [tarifa])
        assert "LA ENTIDAD PRECISA UNA DIFERENCIA DE CANTIDADES" not in pedidos[0][0]
        assert all("reconoce ese valor" not in usuario for _sistema, usuario in pedidos[1:])

    # ── El cobro doble en una glosa de dos causales ──

    _DOS_CAUSALES = (
        "SO0803 - AUSENCIA EN SOPORTES DE LECTURA - NO SE ADJUNTA LA LECTURA DEL ESTUDIO "
        "FIRMADA POR EL RADIOLOGO - CUPS 882307 - ECOGRAFIA DOPPLER - VALOR OBJETADO: $ {so}. "
        "FA2702 - SERVICIOS YA COBRADOS EN OTRA FACTURA - ESTE SERVICIO YA FUE RECONOCIDO Y "
        "PAGADO EN LA CUENTA HUS9737354373 - CUPS 901326 - LEISHMANIA EXAMEN DIRECTO - VALOR "
        "OBJETADO: $ 42.600"
    )
    _SIN_FORMULA = (
        "ESE HUS NO ACEPTA LA GLOSA POR VALOR OBJETADO DE $ 42.600. LA RESOLUCIÓN 2284 DE 2023 "
        "REGULA EL TRÁMITE DE LAS GLOSAS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )

    def _de_dos(self, monkeypatch, codigo: str, valor_del_soporte: str):
        return _la_seccion(
            monkeypatch,
            "L002",
            codigo,
            [self._SIN_FORMULA],
            glosa=self._DOS_CAUSALES.format(so=valor_del_soporte),
            codigos=["SO0803", "FA2702"],
            codigo_principal="SO0803" if codigo == "FA2702" else "FA2702",
        )

    def test_a_la_seccion_del_cobro_doble_se_le_pide_la_formula(self, monkeypatch):
        _html, pedidos = self._de_dos(monkeypatch, "FA2702", "270.000")
        assert len(pedidos) == 2
        assert "La entidad precisa un cobro doble" in pedidos[1][1]

    def test_a_la_seccion_de_soportes_no_se_le_pide_nada(self, monkeypatch):
        _html, pedidos = self._de_dos(monkeypatch, "SO0803", "270.000")
        assert len(pedidos) == 1

    def test_si_la_glosa_no_se_pudo_partir_no_se_le_insiste_a_la_otra_causal(self, monkeypatch):
        """Con los dos valores iguales el motor no sabe qué pedazo es de cada causal y
        la regla del cobro doble llega a las dos secciones (como siempre). Lo que no se
        hace es insistirle a la de soportes con un segundo intento."""
        glosa = rcf.limpiar_ruido_glosa(self._DOS_CAUSALES.format(so="42.600"))
        assert mc.tramo_del_codigo(glosa, "SO0803", ["SO0803", "FA2702"]) == ""
        _html, pedidos = self._de_dos(monkeypatch, "SO0803", "42.600")
        assert "LA ENTIDAD PRECISA UN COBRO DOBLE" in pedidos[0][0]
        assert len(pedidos) == 1


class TestElEscritoDeTresCausalesDePuntaAPunta:
    """L086 con el motor completo: el código principal (soportes) lo contesta la IA
    del principal, y las secciones de cantidades y de tarifa, cada una la suya."""

    def _l086(self, monkeypatch, de_cantidades: list[str]):
        partes = dict(_secciones(ESCRITOS["L086"]))
        secciones = {"FA0801": list(de_cantidades), "TA0801": [partes["TA0801"]]}
        c = _CASOS["L086"]
        r, _recibido = _motor(
            monkeypatch,
            c["glosa"],
            [partes["SO0803"]],
            eps=c["eps"],
            fecha_radicacion=c["fecha_radicacion"],
            secciones=secciones,
        )
        return r, secciones["_pedidos"]

    def test_la_seccion_que_insiste_en_negar_deja_el_escrito_no_listo(self, monkeypatch):
        negaba = dict(_secciones(ESCRITOS["L086"]))["FA0801"]
        r, pedidos = self._l086(monkeypatch, [negaba])
        de_cantidades = [usuario for codigo, usuario in pedidos if codigo == "FA0801"]
        assert len(de_cantidades) == 2, "A la sección se le pide corregirlo una vez."
        assert "El escrito niega la diferencia de cantidades" in de_cantidades[1]
        assert "SIN QUE EXISTAN INCONSISTENCIAS EN LAS CANTIDADES" in gs._todo_el_escrito(
            r.dictamen
        )
        assert r.bloqueado_para_radicar
        assert _MOTIVO_CANTIDADES in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    def test_si_la_seccion_corrige_el_escrito_no_queda_frenado_por_las_cantidades(
        self, monkeypatch
    ):
        negaba = dict(_secciones(ESCRITOS["L086"]))["FA0801"]
        r, pedidos = self._l086(monkeypatch, [negaba, _FORMULA_DE_LA_SECCION])
        assert len([1 for codigo, _u in pedidos if codigo == "FA0801"]) == 2
        escrito = gs._todo_el_escrito(r.dictamen)
        assert "Y LO PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN" in escrito
        assert "SIN QUE EXISTAN INCONSISTENCIAS" not in escrito
        assert _MOTIVO_CANTIDADES not in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    def test_a_la_seccion_de_tarifa_no_se_le_pide_la_formula(self, monkeypatch):
        _r, pedidos = self._l086(monkeypatch, [_FORMULA_DE_LA_SECCION])
        de_tarifa = [usuario for codigo, usuario in pedidos if codigo == "TA0801"]
        assert de_tarifa and all("reconoce ese valor" not in u for u in de_tarifa[1:])


# ═══════════════════════════════════════════════════════════════════════
#  4 · Lo que se le pide a la IA, en una sola función
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueSeLePideALaIa:
    def test_l002_sin_negar_y_sin_la_formula(self):
        """«SE RECHAZA LA OBJECIÓN DE LA EPS», y nada más: se le pide la fórmula."""
        d = gs.defecto_del_caso_que_decide_el_auditor(_glosa("L002"), "FA2702", ESCRITOS["L002"])
        assert d and d["regla"] == "falta_la_formula_del_caso"
        assert "La entidad precisa un cobro doble" in d["mensaje"]
        assert (
            "y lo pondrá a disposición de la entidad en la mesa de conciliación" in d["sugerencia"]
        )

    def test_l008_niega_la_diferencia(self):
        d = gs.defecto_del_caso_que_decide_el_auditor(_glosa("L008"), "FA0801", ESCRITOS["L008"])
        assert d and d["regla"] == "niega_lo_que_decide_el_auditor"
        assert "El escrito niega la diferencia de cantidades que precisa la entidad" in d["mensaje"]

    def test_el_cobro_doble_que_se_niega(self):
        d = gs.defecto_del_caso_que_decide_el_auditor(_glosa("L002"), "FA2702", ESCRITOS_1["L002"])
        assert d and d["regla"] == "niega_lo_que_decide_el_auditor"
        assert "El escrito niega el cobro doble que precisa la entidad" in d["mensaje"]

    def test_con_la_formula_no_se_pide_nada(self):
        codigo = _CASOS["L003"]["codigo_principal"]
        con_la_nueva = (
            "ESE HUS NO ACEPTA LA GLOSA. EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA SERVICIO Y "
            "LO PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN."
        )
        assert (
            gs.defecto_del_caso_que_decide_el_auditor(_glosa("L003"), codigo, con_la_nueva) is None
        )

    def test_l003_con_la_formula_de_antes_se_le_pide_quitar_el_ofrecimiento(self):
        """«DE SER CORRECTO EL DOBLE COBRO, RECONOCERÁ EL VALOR»: hasta el 26-11-2026
        contaba como la fórmula. Desde P-251 (MG-25) ofrece reconocer el valor."""
        codigo = _CASOS["L003"]["codigo_principal"]
        d = gs.defecto_del_caso_que_decide_el_auditor(_glosa("L003"), codigo, ESCRITOS["L003"])
        assert d and d["regla"] == "ofrece_reconocer_el_valor"

    def test_l001_traia_la_formula_y_ademas_negaba_con_lo_cual_no_se_ajusta(self):
        """Quedó anotado como «sin arreglar» en esta corrida: «DADO QUE LA ENTIDAD ALEGÓ
        DOS ATENCIONES…, LO CUAL NO SE AJUSTA A LA NORMATIVA VIGENTE». Desde el
        13-11-2026 (cuarta corrida, L008) el freno ve esa forma, y al escrito se le
        pide corregirlo aunque traiga la fórmula."""
        assert "LO CUAL NO SE AJUSTA A LA NORMATIVA VIGENTE" in ESCRITOS["L001"]
        # Traía la fórmula de antes, que desde el 26-11-2026 ofrece reconocer (MG-25).
        assert gs.ofrece_reconocer_el_valor(ESCRITOS["L001"])
        d = gs.defecto_del_caso_que_decide_el_auditor(
            _glosa("L001"), _CASOS["L001"]["codigo_principal"], ESCRITOS["L001"]
        )
        assert d and d["regla"] == "niega_lo_que_decide_el_auditor"

    def test_si_la_entidad_no_precisa_nada_no_se_pide_nada(self):
        glosa = "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - VALOR OBJETADO: $ 61.700"
        assert gs.defecto_del_caso_que_decide_el_auditor(glosa, "TA0801", "CUALQUIER COSA.") is None

    def test_los_cinco_escritos_sin_la_formula_son_los_cinco_malos(self):
        """El dato de esta corrida para la pregunta P-186: cinco sin la fórmula.

        Desde el 26-11-2026 (P-251, MG-25) ninguno trae la fórmula nueva, y los otros
        cuatro, que traían la de antes, ofrecen reconocer el valor."""
        casos = ("L001", "L002", "L003", "L006", "L008", "L009", "L086", "L087", "L089")

        def _de_cantidades(caso):
            return dict(_secciones(ESCRITOS[caso])).get(
                next((c for c in _CASOS[caso]["codigos"] if c.startswith("FA")), ""),
                ESCRITOS[caso],
            )

        assert not any(gs.trae_la_formula_del_auditor(_de_cantidades(c)) for c in casos)
        ofrecen = [c for c in casos if gs.ofrece_reconocer_el_valor(_de_cantidades(c))]
        assert ofrecen == ["L001", "L003", "L006", "L087"]
        assert sorted(set(casos) - set(ofrecen)) == ["L002", "L008", "L009", "L086", "L089"]


# ═══════════════════════════════════════════════════════════════════════
#  5 · La batería no acusa al hospital de lo que dice la entidad (L006)
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueDiceLaEntidadNoLoAfirmaElHospital:
    def test_l006_ya_no_sale_como_falla(self):
        assert "LA ENTIDAD ALEGÓ QUE LA ORDEN MÉDICA INDICA CUATRO PRUEBAS" in ESCRITOS["L006"]
        assert pia._soportes_afirmados(ESCRITOS["L006"], _CASOS["L006"]["glosa"]) is None

    @pytest.mark.parametrize(
        "frase",
        [
            "LA ENTIDAD ALEGÓ QUE LA EPICRISIS INDICA EGRESO AL TERCER DÍA Y EL HOSPITAL "
            "VERIFICARÁ EL REGISTRO.",
            "LA EPS SOSTIENE QUE LA HISTORIA CLÍNICA REGISTRA UNA SOLA VALORACIÓN.",
        ],
    )
    def test_lo_que_la_entidad_alega_no_cuenta(self, frase):
        assert pia._soportes_afirmados(frase, "") is None

    @pytest.mark.parametrize(
        "frase",
        [
            # Vuelve a hablar el hospital: después de la coma, o con «PERO».
            "LA ENTIDAD SEÑALA QUE LA HOJA NO FUE ENVIADA, ADEMÁS LA HISTORIA CLÍNICA REGISTRA LA "
            "APLICACIÓN.",
            "LA EPS ALEGA QUE NO HAY SOPORTE PERO LA EPICRISIS INDICA EL EGRESO AL TERCER DÍA.",
            "CONTRARIO A LO QUE LA EPS AFIRMA, LA HISTORIA CLÍNICA DEMUESTRA LA PERTINENCIA.",
        ],
    )
    def test_lo_que_afirma_el_hospital_sigue_contando(self, frase):
        assert pia._soportes_afirmados(frase, "") is not None


# ═══════════════════════════════════════════════════════════════════════
#  6 · Lo que el arreglo del PR #1143 sí logró, con la IA de verdad
# ═══════════════════════════════════════════════════════════════════════


class TestLoQueYaFunciono:
    def test_l099_al_pedirselo_la_ia_quito_la_frase(self):
        assert frase_ordenada_que_copia(ESCRITOS_1["L099"], _glosa("L099"))
        assert frase_ordenada_que_copia(ESCRITOS["L099"], _glosa("L099")) == ""

    @pytest.mark.parametrize("caso", ["L001", "L003", "L006", "L087"])
    def test_estos_ya_traian_la_formula_de_antes(self, caso):
        """La de antes del 26-11-2026, que ofrecía reconocer el valor (P-251, MG-25)."""
        assert not gs.ofrece_reconocer_el_valor(ESCRITOS_1[caso])
        assert gs.ofrece_reconocer_el_valor(ESCRITOS[caso])

    def test_l002_sigue_sin_la_formula_y_sin_negar_con_palabras(self):
        """Lo que queda para P-186: sale LISTO con REVISAR."""
        assert not gs.trae_la_formula_del_auditor(ESCRITOS["L002"])
        assert gs.donde_niega_la_duplicidad(ESCRITOS["L002"]) is None
