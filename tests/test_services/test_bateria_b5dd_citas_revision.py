"""La revisión en contra del arreglo de citas de la batería b5dd0fd1 (14-10-2026).

El grupo de citas arregló los hallazgos de la batería b5dd0fd1 que no necesitaban
decisión de Yesid (ver `test_bateria_b5dd_citas.py`). Un revisor que buscaba en
contra encontró arreglos que quedaron cortos o que se pasaron. Aquí, cada uno
con su caso:

- R-H12-a: el dato «Esta causal SÍ está en el Manual Único» le llegaba a la IA
  también con un código que no existe («SO9999»): le quitaba al hospital el
  argumento legítimo de que la glosa usa un código inexistente.
- R-H12-b: ese renglón numeraba el Anexo Técnico, que en el Dispensario no se
  numera (DS-11).
- R-CON05-a: los módulos TA, CO y ME del system prompt seguían ordenando «cita
  Dec. 1795…, Dec. 3752…», mientras el agente jurídico ya decía «marco».
- R-SM04-a: el freno del artículo que no existe no veía las formas más comunes
  de apoyarse en él («LA GLOSA ES IMPROCEDENTE CONFORME AL ARTÍCULO 30…», «DE
  CONFORMIDAD CON…», «…, NO EXISTE LÍMITE MENSUAL»).
- R-SM04-b: y frenaba refutaciones correctas («ESA LEY VA HASTA EL ARTÍCULO 26»,
  «…, DICE LA ENTIDAD, …»), que gastaban el segundo intento.
- R-L04-a: la marca «falta el año del plan de beneficios» salía en el FOMAG y
  en la ARL, donde el escrito dice justo que ese plan NO les aplica.
- R-L04-b: en una glosa que no es CO ni CL, con la fecha del formulario, el
  motor no leía el RIPS y decía que no tenía el año de la atención.
- R-H04-a: la autocrítica descartaba una reescritura con un artículo que el
  propio motor le da a la IA en el system prompt.
- R-H04-b: la fuente del título de un artículo era siempre la primera página
  del Senado, aunque el artículo estuviera en otra.
- R-H14-a: la memoria del gestor seguía diciendo de la Res. 1995 «historia
  clínica como plena prueba».

Todo con la IA simulada: no se llama a ningún proveedor. Los escritos son
inventados para la prueba y no traen pacientes.
"""

from __future__ import annotations

import ast
import json
import re
from datetime import datetime

import pytest

from tests.test_services.test_bateria_b5dd_citas import (
    _ATRIBUYE_LA_CALIFICACION,
    _CASOS,
    _CIERRE,
    _FALTA_EL_ANIO,
    _INICIO,
    RAIZ,
    _escrito,
    _graves,
    _motor,
    _tipos,
)


# ── R-H12-a y R-H12-b: el dato de la causal del Manual ───────────────────
_SI_ESTA = "Esta causal SÍ está en el Manual Único"


def _user(codigo: str, glosa: str, eps: str = "FAMISANAR") -> str:
    from app.services.glosa_ia_prompts import build_user_prompt

    return build_user_prompt(texto_glosa=glosa, contexto_pdf="", codigo=codigo, eps=eps)


class TestLaCausalDelManualSoloConElCodigoExacto:
    @pytest.mark.parametrize("codigo", ["SO9999", "FA9999", "TA9999", "CO9999", "AU9999"])
    def test_un_codigo_que_no_existe_no_recibe_el_dato(self, codigo):
        user = _user(codigo, f"{codigo} - LA ENTIDAD OBJETA LA ATENCIÓN PRESTADA")
        # El resumen del tipo sí llega (es lo que se sabe), pero no la afirmación.
        assert "[DE QUÉ TRATA LA CAUSAL" in user
        assert _SI_ESTA not in user

    @pytest.mark.parametrize("codigo", ["SO6101", "SO0101", "TA0801", "CO0701", "AU2302"])
    def test_control_un_codigo_del_catalogo_lo_sigue_recibiendo(self, codigo):
        assert _SI_ESTA in _user(codigo, f"{codigo} - LA ENTIDAD OBJETA LA ATENCIÓN PRESTADA")

    def test_la_regla_es_la_coincidencia_exacta(self):
        from app.services.glosa_ia_prompts import _causal_del_catalogo

        assert _causal_del_catalogo("SO6101") and _causal_del_catalogo("so-6101")
        for codigo in ("SO9999", "SO61", "SO", "", None):
            assert not _causal_del_catalogo(codigo), codigo

    def test_en_el_dispensario_no_se_numera_el_anexo(self):
        user = _user("SO0101", "SO0101 - FALTA EPICRISIS", eps="DISPENSARIO MEDICO")
        [renglon] = [ln for ln in user.splitlines() if _SI_ESTA in ln]
        assert "Anexo Técnico" not in renglon
        assert "(Res. 2284/2023)" in renglon
        assert "Anexo Técnico 3" not in user


# ── R-CON05-a: los módulos del system prompt no ordenan citar el régimen ──
_ORDENA_CITAR_EL_REGIMEN = re.compile(
    r"\bcita\b[^.\n]{0,40}(?:1795|3752|1709|Ley 91|Acuerdo 002)|cita el de su régimen",
    re.IGNORECASE,
)


class TestElRegimenPropioEsMarcoTambienEnElSystem:
    @pytest.mark.parametrize(
        "eps", ["POLICIA NACIONAL", "FOMAG", "PPL", "DISPENSARIO MEDICO", "SANIDAD MILITAR"]
    )
    def test_ningun_modulo_ordena_citar_las_normas_del_regimen(self, eps):
        from app.services.glosa_ia_prompts import SYSTEM_MAP, get_system_prompt

        for prefijo in SYSTEM_MAP:
            m = _ORDENA_CITAR_EL_REGIMEN.search(get_system_prompt(prefijo, eps))
            assert m is None, (eps, prefijo, m.group(0))

    @pytest.mark.parametrize(
        "prefijo, eps",
        [("CO", "POLICIA NACIONAL"), ("CO", "FOMAG"), ("TA", "FOMAG"), ("TA", "PPL")],
    )
    def test_el_modulo_dice_lo_mismo_que_el_agente(self, prefijo, eps):
        from app.services.glosa_ia_prompts import get_system_prompt

        system = get_system_prompt(prefijo, eps)
        assert re.search(r"[Nn]ombra como marco", system), (prefijo, eps)
        assert "sin atribuirles un contenido que no esté en este prompt" in system

    def test_n10_de_la_policia_no_recibe_dos_ordenes_distintas(self):
        """N10-2 (Policía, CO0801), el caso que mencionaba el ajuste de H03."""
        from app.services.glosa_ia_prompts import get_system_prompt
        from app.services.multi_agente import orquestar_dictamen

        system = get_system_prompt("CO", "POLICIA NACIONAL")
        agente = orquestar_dictamen(codigo_glosa="CO0801", eps="POLICIA NACIONAL")
        assert "Decreto 1795" in agente.split("Marco", 1)[1]
        assert not _ORDENA_CITAR_EL_REGIMEN.search(system + agente)


# ── R-SM04-a y R-SM04-b: el artículo que no existe ───────────────────────
_SUSTENTO = ("ARTICULO_INEXISTENTE_COMO_SUSTENTO", "ALTA")
_REFUTA = ("ARTICULO_INEXISTENTE", "BAJA")
_ART30 = "ARTÍCULO 30 DE LA LEY 1751 DE 2015"


def _con(oracion: str) -> str:
    return _INICIO + oracion + " " + _CIERRE


class TestElArticuloInexistenteComoFundamento:
    """R-SM04-a: las frases que salían LISTO con el aviso bajo de la refutación."""

    @pytest.mark.parametrize(
        "oracion",
        [
            f"LA GLOSA ES IMPROCEDENTE CONFORME AL {_ART30}, QUE ESTABLECE QUE LAS CONSULTAS "
            "NO TIENEN LÍMITE.",
            f"LA EPS NO PUEDE LIMITAR LAS CONSULTAS, PUES EL {_ART30} DISPONE QUE NO TIENEN "
            "LÍMITE.",
            f"CONFORME AL {_ART30}, NO EXISTE LÍMITE MENSUAL PARA LAS CONSULTAS DE CONTROL.",
            f"CONFORME AL {_ART30} NO HAY UN LÍMITE MENSUAL PARA LAS CONSULTAS DE CONTROL.",
            f"DE CONFORMIDAD CON EL {_ART30}, LAS CONSULTAS DE CONTROL NO TIENEN LÍMITE.",
            f"TAL COMO LO ESTABLECE EL {_ART30}, LAS CONSULTAS DE CONTROL NO TIENEN LÍMITE.",
            f"EL DERECHO A LAS CONSULTAS SIN LÍMITE ESTÁ CONSAGRADO EN EL {_ART30}.",
            f"A LA LUZ DEL {_ART30}, LAS CONSULTAS DE CONTROL NO TIENEN LÍMITE MENSUAL.",
            f"EL HOSPITAL FUNDAMENTA SU RESPUESTA EN EL {_ART30}, QUE ESTABLECE QUE LAS "
            "CONSULTAS NO TIENEN LÍMITE.",
            # La entidad nombrada antes, pero lo que sigue es del hospital.
            f"LA ENTIDAD OBJETA LA FRECUENCIA, PERO CONFORME AL {_ART30} LAS CONSULTAS NO "
            "TIENEN LÍMITE.",
            f"LO QUE SE GLOSA ES LA FRECUENCIA, PERO CONFORME AL {_ART30} LAS CONSULTAS NO "
            "TIENEN LÍMITE.",
            # «NO EXISTE NORMA…» en la oración siguiente no niega el artículo.
            f"CONFORME AL {_ART30}, LAS CONSULTAS NO TIENEN LÍMITE. NO EXISTE NORMA QUE "
            "AUTORICE A LA EPS A LIMITARLAS.",
        ],
    )
    def test_es_grave(self, oracion):
        tipos = _tipos(_con(oracion))
        assert _SUSTENTO in tipos, tipos

    def test_el_motor_pide_el_segundo_intento_y_si_insiste_no_listo(self, monkeypatch):
        escrito = _con(
            f"LA GLOSA ES IMPROCEDENTE CONFORME AL {_ART30}, QUE ESTABLECE QUE LAS CONSULTAS "
            "NO TIENEN LÍMITE."
        )
        r, llamadas = _motor(monkeypatch, "N15", [escrito])
        assert len(llamadas) == 2, "debía pedir un segundo intento"
        assert r.bloqueado_para_radicar
        assert "ARTICULO_INEXISTENTE_COMO_SUSTENTO" in _graves(r)
        # Es un freno: no se borra la oración.
        assert "LA GLOSA ES IMPROCEDENTE CONFORME AL ARTÍCULO 30" in _escrito(r)


class TestLaRefutacionNoSeFrena:
    """R-SM04-b: refutaciones correctas que gastaban el segundo intento."""

    @pytest.mark.parametrize(
        "oracion",
        [
            "LA ENTIDAD OBJETA LA FRECUENCIA DE LA CONSULTA DE CONTROL. SEGÚN EL "
            f"{_ART30}, DICE LA ENTIDAD, LAS CONSULTAS TIENEN LÍMITE MENSUAL. ESA LEY "
            "ESTATUTARIA SOLO TIENE 26 ARTÍCULOS.",
            f"SEGÚN EL {_ART30} LAS CONSULTAS TENDRÍAN LÍMITE; PERO ESA LEY VA HASTA EL "
            "ARTÍCULO 26.",
            f"CONFORME AL {_ART30} SE LIMITARÍAN LAS CONSULTAS, PERO LA LEY TERMINA EN EL 26.",
            f"EL {_ART30}, QUE LIMITARÍA LAS CONSULTAS, NO FIGURA EN ESA LEY ESTATUTARIA.",
            f"EL {_ART30} ESTABLECE, A DECIR DE LA ENTIDAD, UN LÍMITE. LA LEY 1751 DE 2015 "
            "TIENE VEINTISÉIS ARTÍCULOS.",
            f"EL {_ART30} (ADUCIDO EN LA OBJECIÓN) ESTABLECE UN LÍMITE QUE LA LEY NO CONTEMPLA.",
            f"LA ENTIDAD SOSTIENE QUE, CONFORME AL {_ART30}, LAS CONSULTAS TIENEN LÍMITE.",
            # Las formas de los escritos reales de las baterías anteriores.
            f"LA EPS FUNDAMENTA SU RECLAMO EN EL {_ART30}, EL CUAL NO EXISTE EN EL CÓDIGO "
            "LEGAL, Y SOSTIENE QUE LA CONSULTA DE CONTROL ESTÁ LIMITADA A UNA POR MES.",
            "DADO QUE LA SUPUESTA LIMITACIÓN DE UNA CONSULTA POR MES, FUNDADA EN EL "
            f"INEXISTENTE {_ART30}, NO SE AJUSTA A LA NORMATIVA VIGENTE.",
        ],
    )
    def test_sigue_en_aviso_bajo(self, oracion):
        tipos = _tipos(_con(oracion))
        assert _REFUTA in tipos, tipos
        assert _SUSTENTO not in tipos, tipos

    def test_la_glosa_transcrita_entre_comillas(self):
        """Lo de adentro está en la glosa (la evidencia): es la voz de la entidad."""
        glosa = _CASOS["N15"]["glosa"]
        texto = _con(
            "FRENTE AL MOTIVO «SE GLOSA CONFORME AL ARTICULO 30 DE LA LEY 1751 DE 2015 QUE "
            "LIMITA LAS CONSULTAS DE CONTROL A UNA POR MES», EL HOSPITAL PRECISA QUE LA "
            "CONSULTA FUE ORDENADA POR EL MÉDICO TRATANTE."
        )
        tipos = _tipos(texto, evidencia=glosa)
        assert _SUSTENTO not in tipos, tipos

    def test_control_unas_comillas_que_no_son_de_la_glosa_se_juzgan(self):
        """Si lo de adentro no está en la glosa, no se da por voz de la entidad."""
        texto = _con(f"«CONFORME AL {_ART30}, LAS CONSULTAS NO TIENEN LÍMITE»")
        tipos = _tipos(texto, evidencia=_CASOS["N15"]["glosa"])
        assert any(s == "ALTA" for _t, s in tipos), tipos

    def test_el_motor_la_deja_listo_en_un_intento(self, monkeypatch):
        escrito = _con(
            "LA ENTIDAD OBJETA LA FRECUENCIA DE LA CONSULTA DE CONTROL. SEGÚN EL "
            f"{_ART30}, DICE LA ENTIDAD, LAS CONSULTAS TIENEN LÍMITE MENSUAL. ESA LEY "
            "ESTATUTARIA SOLO TIENE 26 ARTÍCULOS."
        )
        r, llamadas = _motor(monkeypatch, "N15", [escrito])
        assert len(llamadas) == 1
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo


# ── R-L04-a y R-L04-b: la marca del plan de beneficios sin el año ────────
_FOMAG_NO_APLICA = (
    "ESE HUS NO ACEPTA LA GLOSA AU2302 POR CONCEPTO DE ELECTROCARDIOGRAMA, INTERPUESTA POR "
    "FOMAG, POR VALOR OBJETADO DE $ 38.200. EL PACIENTE ES DOCENTE AFILIADO AL FONDO, AL QUE "
    "NO LE APLICA EL PLAN DE BENEFICIOS DE LAS EPS (RESOLUCIÓN 2765 DE 2025). LA ATENCIÓN "
    "FUE DE URGENCIAS CON TRIAGE II. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
_ARL_NO_SE_RIGE = (
    "ESE HUS NO ACEPTA LA GLOSA CO0701 POR CONCEPTO DE MEDICAMENTO, INTERPUESTA POR "
    "POSITIVA, POR VALOR OBJETADO DE $ 36.400. LA COBERTURA DE LA ARL NO SE RIGE POR EL PLAN "
    "DE BENEFICIOS DE LA RESOLUCIÓN 2765 DE 2025, SINO POR EL DECRETO-LEY 1295 DE 1994. SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
_SO_CON_EL_PLAN = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE EPICRISIS, INTERPUESTA POR NUEVA EPS, "
    "POR VALOR OBJETADO DE $ 286.000. EL SERVICIO ESTÁ EN EL PLAN DE BENEFICIOS EN SALUD "
    "(RESOLUCIÓN 2765 DE 2025). SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


class TestLaMarcaDelPlanDeBeneficios:
    def test_n12_del_fomag_que_dice_que_no_aplica(self, monkeypatch):
        r, _ = _motor(monkeypatch, "N12", [_FOMAG_NO_APLICA])
        assert _FALTA_EL_ANIO not in (r.faltan_datos or []), r.faltan_datos

    def test_n11_de_la_arl_que_dice_que_no_se_rige(self, monkeypatch):
        r, _ = _motor(monkeypatch, "N11", [_ARL_NO_SE_RIGE])
        assert _FALTA_EL_ANIO not in (r.faltan_datos or []), r.faltan_datos

    def test_n13_con_el_rips_de_2026_no_avisa(self, monkeypatch):
        """SO0101 con fecha de radicación: el RIPS se lee para la marca."""
        r, _ = _motor(monkeypatch, "N13", [_SO_CON_EL_PLAN], rips=datetime(2026, 9, 1, 8, 0))
        assert _FALTA_EL_ANIO not in (r.faltan_datos or []), r.faltan_datos

    def test_control_n13_sin_el_rips_si_avisa(self, monkeypatch):
        r, _ = _motor(monkeypatch, "N13", [_SO_CON_EL_PLAN])
        assert _FALTA_EL_ANIO in (r.faltan_datos or []), r.faltan_datos

    @pytest.mark.parametrize(
        "texto, nombra",
        [
            (
                "AL QUE NO LE APLICA EL PLAN DE BENEFICIOS DE LAS EPS (RESOLUCIÓN 2765 DE 2025).",
                False,
            ),
            ("NO SE RIGE POR EL PLAN DE BENEFICIOS DE LA RESOLUCIÓN 2765 DE 2025.", False),
            ("LA ATENCIÓN ES AJENA AL PLAN DE BENEFICIOS DE LA RESOLUCIÓN 2765 DE 2025.", False),
            # La negación que no cae sobre el plan no cuenta.
            (
                "LA EXCLUSIÓN NO APLICA, PUES EL SERVICIO ESTÁ INCLUIDO EN EL PLAN DE "
                "BENEFICIOS (RESOLUCIÓN 2765 DE 2025).",
                True,
            ),
            # Una mención negada y otra que no: cuenta la segunda.
            (
                "NO LE APLICA EL PLAN DE LA RESOLUCIÓN 2765 DE 2025. EL SERVICIO ESTÁ EN LA "
                "RESOLUCIÓN 2718 DE 2024.",
                True,
            ),
        ],
    )
    def test_que_cuenta_como_nombrar_el_plan(self, texto, nombra):
        from app.services.few_shot_gold import plan_de_beneficios_que_nombra

        assert bool(plan_de_beneficios_que_nombra(texto)) is nombra


# ── R-H04-a: lo que el system prompt le da a la IA también cuenta ────────
_CL0101 = "CL0101 - PERTINENCIA MEDICA DEL PROCEDIMIENTO - CUPS 890302 - Valor objetado: $ 52.000"
_ANTES_CL = (
    "ESE HUS NO ACEPTA LA GLOSA CL0101. LA ATENCIÓN FUE PERTINENTE. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)


def _descartes(despues: str, *, con_system: bool) -> list[str]:
    from app.services.glosa_ia_prompts import build_user_prompt, get_system_prompt
    from app.services.glosa_service import _avisos_de_descarte_de_la_reescritura

    user = build_user_prompt(texto_glosa=_CL0101, contexto_pdf="", codigo="CL0101", eps="NUEVA EPS")
    return _avisos_de_descarte_de_la_reescritura(
        _ANTES_CL,
        despues,
        eps="NUEVA EPS",
        texto_glosa=_CL0101,
        evidencia=None,
        user_prompt=user,
        valor="",
        cups="",
        system_prompt=get_system_prompt("CL", "NUEVA EPS") if con_system else "",
    )


class TestLaAutocriticaConLoQueElSystemLeDio:
    # 29-10-2026: era el art. 8, pero desde P-140 el revisor de citas lo tiene y ya
    # no se descarta con o sin el system. El 14 lo nombra el system de CL y el
    # revisor no lo tiene: sirve para lo mismo.
    _CON_ART_14 = _ANTES_CL.replace(
        "SE SOLICITA",
        "EL ARTÍCULO 14 DE LA LEY 1751 DE 2015 RIGE LA ATENCIÓN. SE SOLICITA",
    )

    def test_el_articulo_de_la_ley_1751_del_system_no_se_descarta(self):
        assert _descartes(self._CON_ART_14, con_system=True) == []

    def test_sin_el_system_si_se_descartaba(self):
        """Lo que pasaba antes: solo contaba el user prompt."""
        avisos = _descartes(self._CON_ART_14, con_system=False)
        assert any("Art. 14 LEY 1751/2015" in a for a in avisos), avisos

    def test_control_un_articulo_que_nadie_le_dio_se_sigue_descartando(self):
        despues = _ANTES_CL.replace(
            "SE SOLICITA", "LA LEY 1562 DE 2012, ARTÍCULO 12, REAFIRMA LA ATENCIÓN. SE SOLICITA"
        )
        avisos = _descartes(despues, con_system=True)
        assert any("Art. 12 LEY 1562/2012" in a for a in avisos), avisos

    def test_los_articulos_en_lista_detras_de_la_norma(self):
        from app.services.citation_verifier import _llave_de_la_cita
        from app.services.glosa_service import _articulos_en_lista

        texto = (
            "- Ley 1751/2015 (Estatutaria en Salud): Art. 6, Art. 8 (continuidad), Art. 15 "
            "(exclusiones taxativas), Art. 17 (autonomía profesional).\n"
            "El acceso (Ley 1751/2015 Art. 6 y 8) y la Ley 80/1993 Art. 23, Art. 27."
        )
        llaves = _articulos_en_lista(texto, _llave_de_la_cita)
        for art in ("6", "8", "15", "17"):
            assert _llave_de_la_cita(art, "LEY", "1751", "2015") in llaves, art
        assert _llave_de_la_cita("23", "LEY", "80", "1993") in llaves
        # Cada artículo con su norma: el 23 no es de la Ley 1751.
        assert _llave_de_la_cita("23", "LEY", "1751", "2015") not in llaves

    def test_el_motor_le_pasa_el_system_prompt(self):
        """La llamada de la autocrítica pasa `system_prompt` al descarte."""
        fuente = (RAIZ / "app" / "services" / "glosa_service.py").read_text(encoding="utf-8")
        llamadas = [
            n
            for n in ast.walk(ast.parse(fuente))
            if isinstance(n, ast.Call)
            and getattr(n.func, "id", "") == "_avisos_de_descarte_de_la_reescritura"
        ]
        assert llamadas
        for n in llamadas:
            assert "system_prompt" in {k.arg for k in n.keywords}


# ── R-H04-b: la página del Senado de cada título ─────────────────────────
class TestLaPaginaDelTitulo:
    def _detalle(self, texto: str) -> str:
        from app.services.citation_verifier import verificar_citas

        [aviso] = [
            i for i in verificar_citas(texto)["issues"] if i["tipo"] == "ARTICULO_NO_VERIFICABLE"
        ]
        return aviso["detalle"]

    def test_el_art_153_de_la_ley_100_con_su_pagina(self):
        detalle = self._detalle("LA LEY 100 DE 1993, ARTÍCULO 153, CONSAGRA LOS PRINCIPIOS.")
        assert "ley_0100_1993_pr003.html" in detalle
        assert "basedoc/ley_0100_1993.html" not in detalle
        assert "se titula «PRINCIPIOS DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD»" in detalle

    def test_sin_parentesis_dentro_de_parentesis(self):
        detalle = self._detalle("LA LEY 100 DE 1993, ARTÍCULO 12, REGLAMENTA EL REEMBOLSO.")
        assert not re.search(r"\([^()]*\(", detalle), detalle

    def test_cada_titulo_tiene_su_pagina_entre_las_de_la_ley(self):
        datos = json.loads(
            (RAIZ / "app" / "data" / "titulos_articulos_senado.json").read_text(encoding="utf-8")
        )
        for clave, norma in datos["normas"].items():
            assert set(norma["pagina_de_cada_articulo"]) == set(norma["titulos"]), clave
            assert set(norma["pagina_de_cada_articulo"].values()) <= set(norma["paginas"]), clave
        ley_100 = datos["normas"]["LEY 100 DE 1993"]["pagina_de_cada_articulo"]
        assert ley_100["1"].endswith("ley_0100_1993.html")
        assert ley_100["289"].endswith("ley_0100_1993_pr006.html")


# ── R-H14-a: la memoria del gestor y la Res. 1995 ────────────────────────
class TestLaMemoriaDelGestorYLaResolucion1995:
    def test_la_pista_no_le_atribuye_la_plena_prueba(self):
        from app.services.memoria_gestor import _clasificar_mensaje, _hint_de_etiqueta

        [etiqueta] = _clasificar_mensaje("agrega la Res. 1995 de 1999 sobre la historia clínica")
        pista = _hint_de_etiqueta(etiqueta)
        assert "plena prueba" not in pista.lower()
        assert _ATRIBUYE_LA_CALIFICACION.search(pista) is None, pista
        assert "art. 1: define la historia clínica" in pista
