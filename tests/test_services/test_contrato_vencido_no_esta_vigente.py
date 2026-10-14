"""Un contrato vencido no «permanece vigente».

QUÉ PASÓ (25-08-2026). Los dictámenes GL-118 y GL-119 salieron diciendo:

    «...RECHAZAMOS LA AFIRMACIÓN DE AUSENCIA DE CONTRATO, POR EL CONTRATO
     440-DIGSA/DMBUG-2025 PERMANECE VIGENTE HASTA 30 DE JULIO DE 2026.»

Ese día ya había pasado hacía casi un mes. Y en el MISMO documento, tres
renglones más abajo, el encabezado decía:

    Contrato: CONTRATO CON VIGENCIA TERMINADA 440-DIGSA/DMBUG-2025

O sea que el papel que se radica ante la entidad se contradecía solo. Si la
EPS lo revisa, tumba la respuesta entera y de paso queda mal el hospital.

LA CAUSA, y era nuestra. El renglón que el sistema le pasa a la IA se llamaba
«Contrato vigente» SIEMPRE — y cuando la vigencia había terminado, adentro le
metía el texto «CONTRATO CON VIGENCIA TERMINADA». Le estábamos entregando a la
IA un campo llamado «vigente» con un contenido que dice «terminada», y ella
resolvía la contradicción como podía.

QUÉ SE HIZO, en dos capas:

  · **El prompt deja de contradecirse.** Cuando la vigencia terminó, el renglón
    se llama «Contrato (VENCIDO)» y lleva la prohibición escrita: no afirmar
    que está vigente, y si el servicio pudo caer dentro de la vigencia, decirlo
    condicionado a la fecha —o pedirla— en vez de afirmar cobertura.
  · **Una red determinista debajo.** Si aun así el dictamen lo afirma, la
    afirmación se cambia por una que no miente. NO se borra la mención del
    contrato: nombrarlo es correcto y muchas veces necesario. Lo que se quita
    es el «sigue vigente».
"""

import pytest

from app.services.glosa_service import _no_afirmar_contrato_vencido

# 14-10-2026 — decisión de Yesid del 14-10 (batería b5dd0fd1, H07): «Si el escrito
# afirma la vigencia o la tarifa del contrato, segundo intento y NO LISTO.» Sin la
# fecha del servicio la red ya no reescribe (lo que ponía, «QUE RIGIÓ LA RELACIÓN
# ENTRE LAS PARTES», también afirma que el contrato rigió): lo frena
# `contrato_sin_fecha`. Estas pruebas fijaban la red sin fecha; ahora le pasan una
# fecha del servicio para seguir probando lo que hace con ella, que no cambió. Lo
# de sin fecha está en `test_sin_fecha_no_se_afirma_el_contrato.py`.
CON_FECHA = "2026-09-15"


@pytest.fixture
def vencido(monkeypatch):
    """Una EPS cuyo contrato figura con la vigencia terminada."""
    import app.services.glosa_ia_prompts as prompts

    monkeypatch.setattr(
        prompts,
        "get_contrato",
        lambda eps, *a, **k: {
            "numero": "CONTRATO CON VIGENCIA TERMINADA: 440-DIGSA/DMBUG-2025",
            "_vigencia_vencida": True,
        },
    )


@pytest.fixture
def vigente(monkeypatch):
    import app.services.glosa_ia_prompts as prompts

    monkeypatch.setattr(prompts, "get_contrato", lambda eps, *a, **k: {"numero": "CSS009-2024"})


class TestYaNoAfirmaQueSigueVigente:
    FRASE_GL118 = (
        "RECHAZAMOS LA AFIRMACIÓN DE AUSENCIA DE CONTRATO, POR EL CONTRATO "
        "440-DIGSA/DMBUG-2025 PERMANECE VIGENTE HASTA 30 DE JULIO DE 2026."
    )

    def test_la_frase_exacta_del_expediente(self, vencido):
        r = _no_afirmar_contrato_vencido(
            self.FRASE_GL118, eps="DISPENSARIO MEDICO", fecha_servicio=CON_FECHA
        )
        assert "PERMANECE VIGENTE" not in r.upper()
        assert "RIGIÓ LA RELACIÓN ENTRE LAS PARTES" in r

    @pytest.mark.parametrize(
        "frase",
        [
            "EL CONTRATO VIGENTE ESTABLECE LA TARIFA.",
            "EL CONTRATO SE ENCUENTRA VIGENTE Y OBLIGA A LAS PARTES.",
            "EL ACUERDO SE ENCUENTRA EN EJECUCIÓN A LA FECHA.",
            "CONFORME AL CONTRATO VIGENTE HASTA EL 30 DE JULIO DE 2026.",
        ],
    )
    def test_las_otras_formas_de_decirlo(self, vencido, frase):
        r = _no_afirmar_contrato_vencido(frase, eps="DISPENSARIO MEDICO", fecha_servicio=CON_FECHA)
        assert r != frase, f"se escapó: {frase}"
        assert "VIGENTE" not in r.upper() or "RIGIÓ" in r.upper()

    def test_el_numero_del_contrato_no_se_borra(self, vencido):
        """Nombrar el contrato es correcto; lo que sobra es el «sigue vigente»."""
        r = _no_afirmar_contrato_vencido(
            self.FRASE_GL118, eps="DISPENSARIO MEDICO", fecha_servicio=CON_FECHA
        )
        assert "440-DIGSA/DMBUG-2025" in r


class TestNoSeTocaLoQueEstaBien:
    def test_con_contrato_al_dia_no_cambia_nada(self, vigente):
        frase = "EL CONTRATO CSS009-2024 PERMANECE VIGENTE Y RIGE LA TARIFA."
        assert (
            _no_afirmar_contrato_vencido(frase, eps="COMPENSAR", fecha_servicio=CON_FECHA) == frase
        )

    def test_sin_eps_no_hace_nada(self):
        frase = "EL CONTRATO PERMANECE VIGENTE."
        assert _no_afirmar_contrato_vencido(frase, eps="", fecha_servicio=CON_FECHA) == frase

    def test_dictamen_vacio_no_rompe(self, vencido):
        assert (
            _no_afirmar_contrato_vencido("", eps="DISPENSARIO MEDICO", fecha_servicio=CON_FECHA)
            == ""
        )


class TestElPromptYaNoSeContradice:
    """09-10-2026 (batería 71cab92a, C07): la ficha vencida solo se arma cuando
    falta la fecha del servicio, y sin fecha no se sabe si el contrato regía.
    El renglón ya no lleva el contrato vencido para que la IA lo nombre: lleva
    «NO AFIRMAR (FALTA LA FECHA DEL SERVICIO)», con la prohibición escrita y lo
    que se escribe en su lugar. Antes se leía el código fuente; ahora se mira el
    prompt que de verdad recibe la IA. Ya no se le pide que «pida la fecha» en
    el escrito: desde el 07-10 eso lo avisa el motor, no el papel (GL-4895).
    Detalle en `test_sin_fecha_la_ia_no_recibe_contrato_ni_tarifa.py`.
    """

    @pytest.fixture
    def prompt(self, monkeypatch):
        import app.services.glosa_ia_prompts as prompts

        monkeypatch.setattr(
            prompts,
            "get_contrato",
            lambda eps, *a, **k: {
                "numero": "CONTRATO CON VIGENCIA TERMINADA: 440-DIGSA/DMBUG-2025.",
                "tarifa": "TARIFA NO DETERMINADA — sin la fecha del servicio no se puede afirmar.",
                "vigencia": "N/A",
                "factor": 1.0,
                "_vigencia_vencida": True,
                "_tarifa_indeterminada": True,
            },
        )
        return prompts.build_user_prompt(
            "TA0201 - SE GLOSA LA TARIFA - VALOR OBJETADO: $ 100.000",
            "",
            "TA0201",
            "DISPENSARIO MEDICO",
            valor_objetado="$ 100.000",
        )

    def test_el_renglon_cambia_de_nombre_cuando_vencio(self, prompt):
        bloque_1 = prompt.split("REGLA CRÍTICA DE DATOS")[0]
        assert "Contrato vigente" not in bloque_1, (
            "el renglón volvió a llamarse «vigente» con un contrato vencido"
        )
        assert "440-DIGSA/DMBUG-2025" not in prompt

    def test_lleva_la_prohibicion_escrita(self, prompt):
        assert "NO escribas número de contrato, ni que un contrato está vigente o vencido" in prompt

    def test_le_dice_que_hacer_en_vez_de_solo_prohibir(self, prompt):
        """Una prohibición sin salida deja a la IA sin qué escribir.

        13-10-2026 (batería 9c39ebc3, BA-16): este prompt no trae valor
        facturado, así que la salida termina en lo objetado y no en
        «…FACTURADO A [VALOR FACT].», que la IA llenaba con lo objetado."""
        assert "«…VALOR OBJETADO $ 100.000.»" in prompt
        assert "Defiende la glosa con los hechos y las normas" in prompt
