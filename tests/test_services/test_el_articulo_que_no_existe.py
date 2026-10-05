"""El artículo que no existe: el motor lo sabe por el último de cada norma (05-10-2026).

Aprobado por Yesid el 01-10-2026. En el caso B14 de la batería, la entidad
glosó «CONFORME AL ARTICULO 450 DE LA LEY 1438 DE 2011», y ninguno de los tres
escritos dijo que ese artículo no existe: el motor no lo podía afirmar, porque
de esa ley solo tiene cargado el texto de 6 artículos.

Para saber que un número NO existe basta saber cuál es el último. Cada número
salió del texto oficial de la Secretaría del Senado, el 05-10-2026
(`normativa_completa.ULTIMO_ARTICULO`), con el encabezado del último artículo
al lado para comprobarlo. Con eso:

- el prompt le da a la IA el dato verificado («la Ley 1438 termina en el
  artículo 145: el 450 no existe»);
- el revisor de citas dice «no existe» en vez de «no se pudo verificar», en
  severidad BAJA: el escrito puede estar contestando justo eso, y una
  severidad mayor haría que la red de citas borrara esa oración, que es la
  respuesta correcta.

Las glosas son las de la batería, inventadas y sin pacientes.
"""

from __future__ import annotations

import re

import pytest

from tests.test_services.test_la_arl_sin_el_regimen_de_salud import _prompts_del_motor

B14 = (
    "FA0801 - SE GLOSA CONFORME AL ARTICULO 450 DE LA LEY 1438 DE 2011 QUE PROHIBE FACTURAR "
    "CONSULTA Y PROCEDIMIENTO EL MISMO DIA - CUPS 890201 - CONSULTA DE PRIMERA VEZ POR "
    "MEDICINA GENERAL - Valor objetado: $ 45.000"
)
DATO = "DATO VERIFICADO POR EL MOTOR"


class TestElDato:
    def test_cada_numero_con_su_encabezado_y_su_fuente(self):
        from app.services.normativa_completa import _TODAS_LAS_NORMAS, ULTIMO_ARTICULO

        assert ULTIMO_ARTICULO, "hay normas cargadas"
        for clave, (ultimo, encabezado, pagina) in ULTIMO_ARTICULO.items():
            assert clave in _TODAS_LAS_NORMAS, f"{clave} no está en el corpus"
            assert isinstance(ultimo, int) and ultimo > 0
            # El encabezado copiado de la página dice el mismo número.
            m = re.match(r"ART[ÍI]CULO\s+(\d+)", encabezado)
            assert m and int(m.group(1)) == ultimo, clave
            assert pagina.endswith(".html")
            norma = _TODAS_LAS_NORMAS[clave]
            assert norma["ultimo_articulo"] == ultimo
            assert "secretariasenado.gov.co" in norma["ultimo_articulo_fuente"]
            assert encabezado in norma["ultimo_articulo_fuente"]

    def test_la_ley_1438_termina_en_el_145(self):
        from app.services.normativa_completa import ULTIMO_ARTICULO

        assert ULTIMO_ARTICULO["LEY 1438 DE 2011"][0] == 145

    def test_la_ley_1755_no_se_carga(self):
        """Su artículo 1.º sustituye los arts. 13 a 33 del CPACA: «el artículo 14
        de la Ley 1755» es del CPACA, y decir que no existe sería falso."""
        from app.services.normativa_completa import ULTIMO_ARTICULO

        assert not any("1755" in clave for clave in ULTIMO_ARTICULO)


class TestQueArticulosNoExisten:
    def test_el_de_b14(self):
        from app.services.citation_verifier import articulos_que_no_existen

        [hallado] = articulos_que_no_existen(B14)
        assert (hallado["articulo"], hallado["norma"], hallado["ultimo"]) == (
            "450",
            "LEY 1438 DE 2011",
            145,
        )
        assert "secretariasenado.gov.co" in hallado["fuente"]

    def test_con_la_norma_antes_del_articulo(self):
        from app.services.citation_verifier import articulos_que_no_existen

        assert articulos_que_no_existen("LA LEY 1438 DE 2011, EN SU ARTÍCULO 450, PROHÍBE…")

    def test_un_decreto_se_nombra_bien_en_el_prompt(self):
        """«del DECRETO», no «de la DECRETO»: la línea va tal cual a la IA."""
        from app.services.glosa_ia_prompts import build_user_prompt

        user = build_user_prompt(
            texto_glosa="CO0101 - SE GLOSA CONFORME AL ARTICULO 80 DEL DECRETO 1795 DE 2000",
            contexto_pdf="",
            codigo="CO0101",
            eps="DISPENSARIO MEDICO",
        )
        assert "ARTÍCULO 80 del DECRETO 1795 DE 2000, que NO EXISTE" in user
        assert "termina en el artículo 59" in user

    @pytest.mark.parametrize(
        "texto",
        [
            # Existe.
            "CONFORME AL ARTÍCULO 57 DE LA LEY 1438 DE 2011",
            "SEGÚN EL ARTÍCULO 145 DE LA LEY 1438 DE 2011",
            # De esta norma no hay dato: no se afirma nada.
            "CONFORME AL ARTÍCULO 99 DEL DECRETO 4747 DE 2007",
            # La trampa del CPACA.
            "EN LOS TÉRMINOS DEL ARTÍCULO 14 DE LA LEY 1755 DE 2015",
            "",
        ],
    )
    def test_lo_que_no_se_puede_afirmar(self, texto):
        from app.services.citation_verifier import articulos_que_no_existen

        assert articulos_que_no_existen(texto) == []


class TestElRevisorDeCitas:
    RESPUESTA = (
        "ESE HUS NO ACEPTA LA GLOSA. LA ENTIDAD INVOCA EL ARTÍCULO 450 DE LA LEY 1438 DE 2011, "
        "QUE NO EXISTE: ESA LEY TERMINA EN EL ARTÍCULO 145. SE SOLICITA EL LEVANTAMIENTO DE LA "
        "GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
    )

    def test_dice_que_no_existe_sin_frenar(self):
        from app.services.citation_verifier import verificar_citas

        issues = verificar_citas(self.RESPUESTA)["issues"]
        [issue] = [i for i in issues if i["tipo"] == "ARTICULO_INEXISTENTE"]
        assert issue["severidad"] == "BAJA"
        assert "145" in issue["detalle"] and "450" in issue["detalle"]
        assert not any(i["tipo"] == "ARTICULO_NO_VERIFICABLE" for i in issues)

    def test_la_red_de_citas_no_borra_la_respuesta_correcta(self):
        from app.services.dictamen_postprocesor import quitar_citas_invalidas_dinamico

        assert quitar_citas_invalidas_dinamico(self.RESPUESTA) == self.RESPUESTA

    def test_un_articulo_que_existe_sin_texto_sigue_como_antes(self):
        """El 100 de la Ley 1438 existe (llega al 145), pero no está su texto."""
        from app.services.citation_verifier import verificar_citas

        tipos = [
            i["tipo"]
            for i in verificar_citas("CONFORME AL ARTÍCULO 100 DE LA LEY 1438 DE 2011.")["issues"]
        ]
        assert "ARTICULO_NO_VERIFICABLE" in tipos
        assert "ARTICULO_INEXISTENTE" not in tipos


class TestElPrompt:
    def test_build_user_prompt_lleva_el_dato(self):
        from app.services.glosa_ia_prompts import build_user_prompt

        user = build_user_prompt(texto_glosa=B14, contexto_pdf="", codigo="FA0801", eps="COMPENSAR")
        i = user.index(DATO)
        linea = user[i : i + 400]
        assert "ARTÍCULO 450" in linea and "LEY 1438 DE 2011" in linea
        assert "NO EXISTE" in linea and "145" in linea
        # Va pegado al texto de la glosa, que es lo que contesta.
        assert user.index(B14) < i

    def test_sin_articulo_inexistente_no_va_nada(self):
        from app.services.glosa_ia_prompts import build_user_prompt

        user = build_user_prompt(
            texto_glosa=B14.replace("450", "57"), contexto_pdf="", codigo="FA0801", eps="COMPENSAR"
        )
        assert DATO not in user

    @pytest.mark.asyncio
    async def test_el_motor_completo(self, monkeypatch, banco_hus):
        """El caso B14 como lo corre la batería: COMPENSAR, sin soportes."""
        _, user = await _prompts_del_motor(monkeypatch, banco_hus, "COMPENSAR", B14)
        assert DATO in user
        assert "ARTÍCULO 450 de la LEY 1438 DE 2011, que NO EXISTE" in user
