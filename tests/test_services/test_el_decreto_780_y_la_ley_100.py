"""El Decreto 780 de 2016 y la Ley 100 de 1993 en el motor (MG-36, 01-12-2026).

Yesid, 01-12-2026: «dale, arranca lo del decreto 780 y la ley 100». Son los dos
pendientes que dejó la Fase 1 del plan de normativa. Lo que se hizo:

- **El número con puntos.** «EL ARTÍCULO 2.5.3.4.10 DEL DECRETO 780 DE 2016» se leía
  como «artículo 2», sin norma, y esa cita no se revisaba contra nada. Ahora el revisor
  de citas lee el número entero (de cuatro a siete partes; «6.1» o «9.1.3» siguen siendo
  numerales de un artículo).
- **Los artículos del 780 que se citan, literales.** 30 artículos, sacados del normograma
  de la Supersalud, con su título y «para qué sirve». Más el art. 2.2.1.2.1.4.8 del
  Decreto 1082 de 2015: el motor citaba el 2.2.1.2.1.5.7 para el proveedor exclusivo, y
  ese artículo no existe (la subsección termina en el 2.2.1.2.1.5.6).
- **La Ley 100 con familias.** El art. 177 (qué es una EPS) le llegaba a la IA en toda
  glosa AU, en toda devolución y en la SA, solo por ser el segundo artículo del catálogo,
  y el 178 en la AU que no habla de autorización. Ahora solo llega el 168, cuando la
  urgencia viene al caso.

Ninguna familia de glosa recibe un artículo del 780 que antes no recibiera: la IN sigue
recibiendo los mismos dos. Conectar los demás es la Fase 2 (P-285).
"""

from __future__ import annotations

import re
from datetime import date

import pytest

from app.services import citation_verifier as cv
from app.services.citation_verifier import verificar_citas
from app.services.defensa_clinica import _BANCO_DEFENSAS
from app.services.glosa_ia_prompts import SYSTEM_BASE, build_user_prompt
from app.services.normativa_completa import _TODAS_LAS_NORMAS as N

D780 = "DECRETO 780 DE 2016"
D1082 = "DECRETO 1082 DE 2015"
LEY_100 = "LEY 100 DE 1993"

#: Los artículos del Decreto 780 que hay en el catálogo desde el 01-12-2026.
ARTICULOS_DEL_780 = [
    "2.1.7.1",
    "2.5.3.1.1",
    "2.5.3.1.3",
    "2.5.3.1.4",
    "2.5.3.1.6",
    "2.5.3.2.2",
    "2.5.3.2.3",
    "2.5.3.2.6",
    "2.5.3.2.7",
    "2.5.3.4.1.1",
    "2.5.3.4.3.3",
    "2.5.3.4.4.1",
    "2.5.3.4.4.2",
    "2.5.3.4.4.3",
    "2.5.3.4.4.4",
    "2.5.3.4.4.5",
    "2.5.3.4.4.6",
    "2.5.3.4.5.1",
    "2.5.3.4.5.2",
    "2.5.3.4.5.4",
    "2.5.3.4.5.5",
    "2.5.3.4.5.6",
    "2.5.3.4.5.7",
    "2.5.3.4.5.8",
    "2.5.3.4.7.3",
    "2.5.3.4.7.4",
    "2.5.3.6.1",
    "2.5.3.8.4.2.7",
    "2.6.1.4.2.3",
    "2.6.1.4.2.19",
]
#: Las familias de glosa: las del Manual Único que llegan a una glosa y las del motor.
FAMILIAS = {"FA", "TA", "SO", "AU", "CO", "CL", "SA", "DE", "PE", "IN", "ME"}
UN_DIA_DE_2026 = date(2026, 3, 10)


def _bloque(codigo: str, glosa: str) -> str:
    p = build_user_prompt(
        texto_glosa=glosa,
        contexto_pdf="",
        codigo=codigo,
        eps="NUEVA EPS",
        primer_dia_del_servicio=UN_DIA_DE_2026,
    )
    i = p.find("[NORMATIVA CON TEXTO LITERAL")
    return p[i : p.find("\n\n", i)] if i >= 0 else ""


def _issues(texto: str) -> list[tuple[str, str, str]]:
    return [(i["severidad"], i["tipo"], i["cita"]) for i in verificar_citas(texto)["issues"]]


# ── 1. El número con puntos ────────────────────────────────────────────────
class TestElNumeroConPuntos:
    def test_el_articulo_antes_de_la_norma(self):
        m = cv.PAT_ARTICULO.search("CONFORME AL ARTÍCULO 2.5.3.4.10 DEL DECRETO 780 DE 2016.")
        assert m.groups() == ("2.5.3.4.10", "DECRETO", "780", "2016")

    def test_el_articulo_despues_de_la_norma(self):
        citas = list(cv._citas_de_articulo("EL DECRETO 780 DE 2016, ARTÍCULO 2.5.3.4.4.2, DICE."))
        assert ("2.5.3.4.4.2", "DECRETO", "780", "2016") in citas

    def test_siete_partes(self):
        m = cv.PAT_ARTICULO.search("EL ARTÍCULO 2.5.3.8.4.2.7 DEL DECRETO 780 DE 2016")
        assert m.group(1) == "2.5.3.8.4.2.7"

    @pytest.mark.parametrize(
        ("texto", "articulo"),
        [
            # Numerales: dos o tres partes siguen siendo el artículo y su numeral.
            ("EL ARTÍCULO 6.1 DE LA RESOLUCIÓN 2284 DE 2023", "6"),
            ("EL ARTÍCULO 9.1.3 DE LA RESOLUCIÓN 2335 DE 2023", "9"),
            ("EL ARTÍCULO 57 DE LA LEY 1438 DE 2011", "57"),
        ],
    )
    def test_los_numerales_siguen_como_estaban(self, texto, articulo):
        assert cv.PAT_ARTICULO.search(texto).group(1) == articulo

    def test_los_articulos_citados_juntos(self):
        assert cv._otros_articulos_citados(" Y 2.5.3.4.4.3, QUE ") == ["2.5.3.4.4.3"]
        assert cv._otros_articulos_citados(" Y EL ARTÍCULO 2.5.3.4.4.3 ") == ["2.5.3.4.4.3"]
        assert cv._otros_articulos_citados(", 56 Y 57 ") == ["56", "57"]
        # Un numeral no es otro artículo citado.
        assert cv._otros_articulos_citados(" Y 6.1 ") == ["6"]

    def test_las_atribuciones_leen_el_numero_con_puntos(self):
        m = cv.PAT_ATRIBUCION_ART_PRIMERO.search(
            "EL ARTÍCULO 2.5.3.4.4.2 DEL DECRETO 780 DE 2016, QUE ESTABLECE LA ACEPTACIÓN"
        )
        assert m.group(1) == "2.5.3.4.4.2"
        m = cv.PAT_ATRIBUCION_NORMA_ART_PEGADO.search(
            "DECRETO 780 DE 2016, ARTÍCULO 2.5.3.4.4.2, QUE ESTABLECE LA ACEPTACIÓN"
        )
        assert m.group(4) == "2.5.3.4.4.2"

    def test_las_atribuciones_no_toman_un_numeral_por_articulo(self):
        """01-12-2026, la batería: el número con puntos se había definido con un nombre
        que el archivo ya usaba más abajo (`_NUMERO_DE_ARTICULO`, el de la referencia
        de una cita literal). Ese tapaba al nuevo, y las atribuciones tomaban «6.1»
        como artículo. Siguen sin tomarlo, como antes."""
        assert not cv.PAT_ATRIBUCION_ART_PRIMERO.search(
            "EL ARTÍCULO 6.1 DE LA RESOLUCIÓN 2284 DE 2023, QUE ESTABLECE LA DEVOLUCIÓN"
        )
        assert cv._NUMERO_DEL_ARTICULO_CITADO != cv._NUMERO_DE_ARTICULO

    def test_un_numero_con_puntos_nunca_pasa_del_ultimo(self):
        assert cv._pasa_del_ultimo("2.5.3.4.10", {"ultimo_articulo": 5}) is False
        assert cv.articulos_que_no_existen("EL ARTÍCULO 2.5.3.4.10 DEL DECRETO 780 DE 2016") == []


# ── 2. El Decreto 780 cargado ──────────────────────────────────────────────
class TestElDecreto780Cargado:
    def test_estan_los_articulos_en_orden(self):
        assert list(N[D780]["articulos"]) == ARTICULOS_DEL_780

    @pytest.mark.parametrize("num", ARTICULOS_DEL_780)
    def test_cada_articulo_trae_su_ficha(self, num):
        art = N[D780]["articulos"][num]
        assert art["titulo"] and art["aplicacion"] and art["keywords"]
        assert len(art["texto"]) >= 150, "un resumen no es el texto del artículo"
        assert "\n" not in art["texto"]
        # Sin lo que mete el editor del normograma: llamadas a notas, cajas, rótulos.
        assert not re.search(r"\*|<|Notas? de Vigencia|Concordancias|PUBL[ÍI]QUESE", art["texto"])

    def test_dice_de_donde_salieron(self):
        verificada = N[D780]["verificada"]
        assert "01-12-2026" in verificada and "decreto_0780_2016.htm" in verificada
        assert "articulos_completos" not in N[D780] or N[D780]["articulos_completos"] is False

    def test_los_que_no_existen_no_se_cargaron(self):
        """El 2.5.3.4.10 y el 2.5.3.4.12 son de la numeración de antes del Decreto 441
        de 2022: hoy no están en el decreto."""
        assert "2.5.3.4.10" not in N[D780]["articulos"]
        assert "2.5.3.4.12" not in N[D780]["articulos"]

    def test_los_dos_que_ya_estaban_conservan_su_ficha(self):
        arts = N[D780]["articulos"]
        assert "NO prohíbe la auditoría previa" in arts["2.5.3.4.1.1"]["aplicacion"]
        assert arts["2.5.3.4.3.3"]["keywords"] == [
            "auditoría de cuentas médicas",
            "soportes",
            "manual único",
            "plazos",
        ]

    def test_la_cita_cierta_de_un_articulo_cargado_no_se_marca(self):
        texto = (
            "CONFORME AL ARTÍCULO 2.5.3.4.5.7 DEL DECRETO 780 DE 2016, QUE ESTABLECE EL "
            "RECONOCIMIENTO DE INTERESES MORATORIOS."
        )
        assert _issues(texto) == []

    def test_la_atribucion_que_el_articulo_no_trae_se_avisa_en_baja(self):
        issues = _issues("EL DECRETO 780 DE 2016, ARTÍCULO 2.5.3.4.1.1, REGULA LA FACTURACIÓN.")
        assert issues == [("BAJA", "ARTICULO_NO_VERIFICABLE", "Art. 2.5.3.4.1.1 DECRETO 780/2016")]

    def test_la_doctrina_que_el_articulo_no_trae_es_atribucion_falsa(self):
        texto = (
            "EL ARTÍCULO 2.5.3.4.4.2 DEL DECRETO 780 DE 2016, QUE ESTABLECE LA CARGA DE LA "
            "PRUEBA EN CABEZA DE LA ENTIDAD."
        )
        falsas = [i for i in verificar_citas(texto)["issues"] if i["tipo"] == "ATRIBUCION_FALSA"]
        assert len(falsas) == 1 and falsas[0]["severidad"] == "ALTA"
        assert "del decreto 780 de 2016" in falsas[0]["detalle"]

    def test_la_doctrina_que_el_articulo_si_trae_no_se_marca(self):
        texto = (
            "EL ARTÍCULO 2.5.3.4.4.1 DEL DECRETO 780 DE 2016, QUE PROHÍBE EXIGIR SOPORTES "
            "ADICIONALES."
        )
        assert _issues(texto) == []

    def test_el_articulo_que_no_esta_cargado_se_avisa_en_baja(self):
        """No se afirma que no exista: del 780 no están todos."""
        issues = _issues("EL ARTÍCULO 2.5.3.4.10 DEL DECRETO 780 DE 2016 DISPONE EL TRÁMITE.")
        assert issues == [("BAJA", "ARTICULO_NO_VERIFICABLE", "Art. 2.5.3.4.10 DECRETO 780/2016")]

    def test_la_in_recibe_los_mismos_dos_de_antes(self):
        bloque = _bloque("IN0101", "IN0101 GLOSA INFORMATIVA SOBRE LA CUENTA")
        del_780 = re.findall(r"Art\. ([\d.]+) Decreto 780 de 2016", bloque)
        assert del_780 == ["2.5.3.4.1.1", "2.5.3.4.3.3"]

    @pytest.mark.parametrize(
        ("codigo", "glosa"),
        [
            ("AU0101", "AU0101 SERVICIO SIN AUTORIZACIÓN PREVIA"),
            ("SO0101", "SO0101 FALTA LA EPICRISIS"),
            ("TA0801", "TA0801 LA TARIFA COBRADA ES MAYOR A LA PACTADA"),
            ("FA0101", "FA0101 SE COBRA DOS VECES EL MISMO SERVICIO"),
            ("CO0101", "CO0101 EL SERVICIO NO ESTÁ CUBIERTO POR EL PLAN DE BENEFICIOS"),
            ("DE5601", "DE5601 SE DEVUELVE LA FACTURA"),
        ],
    )
    def test_ninguna_otra_familia_recibe_el_780(self, codigo, glosa):
        assert "Decreto 780 de 2016" not in _bloque(codigo, glosa)


# ── 3. El Decreto 1082: el artículo del proveedor exclusivo ───────────────
class TestElDecreto1082:
    def test_esta_cargado_el_articulo_que_si_existe(self):
        art = N[D1082]["articulos"]["2.2.1.2.1.4.8"]
        assert "proveedor exclusivo en el territorio nacional" in art["texto"]
        assert "Jurídica" in art["aplicacion"], "falta el aviso de la ESE y el derecho privado"

    def test_el_motor_ya_no_cita_el_que_no_existe(self):
        assert "2.2.1.2.1.5.7" not in SYSTEM_BASE
        assert "2.2.1.2.1.4.8" in SYSTEM_BASE
        for defensa in _BANCO_DEFENSAS:
            assert "2.2.1.2.1.5.7" not in str(defensa.get("normas", ""))

    def test_si_un_escrito_lo_cita_se_avisa(self):
        issues = _issues("CONFORME AL ART. 2.2.1.2.1.5.7 DEL DECRETO 1082 DE 2015.")
        assert issues == [
            ("BAJA", "ARTICULO_NO_VERIFICABLE", "Art. 2.2.1.2.1.5.7 DECRETO 1082/2015")
        ]


# ── 4. La Ley 100 con familias ─────────────────────────────────────────────
class TestLaLey100:
    def test_las_familias_de_sus_articulos(self):
        arts = N[LEY_100]["articulos"]
        assert set(arts["168"]["familias"]) == FAMILIAS
        assert not arts["177"].get("familias") and not arts["178"].get("familias")

    @pytest.mark.parametrize(
        ("codigo", "glosa"),
        [
            ("AU0101", "AU0101 SERVICIO SIN AUTORIZACIÓN PREVIA: RESONANCIA NO AUTORIZADA"),
            ("AU0201", "AU0201 LA CANTIDAD FACTURADA NO CORRESPONDE A LA ORDENADA"),
            ("DE5601", "DE5601 SE DEVUELVE LA FACTURA POR FALTA DE SOPORTES"),
            ("SA5601", "SA5601 NO SE CUMPLIÓ LO PACTADO EN EL ACUERDO DE VOLUNTADES"),
        ],
    )
    def test_ni_el_177_ni_el_178_le_llegan_a_la_ia(self, codigo, glosa):
        bloque = _bloque(codigo, glosa)
        assert "Art. 177 Ley 100" not in bloque and "Art. 178 Ley 100" not in bloque

    @pytest.mark.parametrize(
        ("codigo", "glosa"),
        [
            (
                "AU0101",
                "AU0101 FALTA DE AUTORIZACIÓN. EL PACIENTE INGRESÓ POR URGENCIAS CON TRAUMA",
            ),
            ("DE5601", "DE5601 SE DEVUELVE LA FACTURA DE LA ATENCIÓN DE URGENCIAS DEL PACIENTE"),
        ],
    )
    def test_el_168_sigue_llegando_cuando_hay_urgencia(self, codigo, glosa):
        bloque = _bloque(codigo, glosa)
        assert "Art. 168 Ley 100 de 1993" in bloque
        assert "Art. 177 Ley 100" not in bloque

    def test_sin_urgencia_no_llega_el_168(self):
        assert "Art. 168 Ley 100" not in _bloque("AU0101", "AU0101 RESONANCIA NO AUTORIZADA")
