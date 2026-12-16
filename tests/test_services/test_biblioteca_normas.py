"""La biblioteca de normas contesta lo que se le pregunta, con las normas del motor.

11-11-2026, prueba y error de «6 · Consultar», punto 5 (P-119).

LO QUE PASABA. La pantalla buscaba en una lista de 132 entradas sin verificar:

- a «¿Cuál es el plazo para responder una glosa?» contestaba con la Ley 1438
  en general y siete tarjetas «Código de Glosa TA, SO, AU…». El artículo 57,
  que es el que lo dice (20 y 15 días hábiles), no salía;
- cada resultado era un nombre, un título y unas palabras clave: sin el texto;
- nueve entradas figuraban como vigentes y el motor las tenía como no
  vigentes (las Res. 3047 de 2008, 416 de 2009, 2275 de 2023…);
- la Res. 2284 de 2023 se llamaba «Manual Único de Glosas, Devoluciones y
  Objetivos».

Ahora busca en `normativa_completa`, que es lo que usa el escrito de una glosa.
"""

from __future__ import annotations

import pytest

from app.services import biblioteca_normas as b
from app.services import normativa_completa as nc


def _primeros(pregunta: str, n: int = 3) -> list[tuple[str, str | None]]:
    return [(r["norma"], r["articulo"]) for r in b.buscar(pregunta)["resultados"][:n]]


# ─── Contesta lo que se le pregunta ──────────────────────────────────────────


class TestContestaLoQueSeLePregunta:
    @pytest.mark.parametrize(
        "pregunta",
        [
            "¿Cuál es el plazo para responder una glosa?",
            "plazo para formular una glosa",
            "extemporaneidad de la glosa",
            "¿cuántos días hábiles hay para contestar la glosa?",
        ],
    )
    def test_las_preguntas_del_plazo_traen_el_articulo_57(self, pregunta):
        assert ("Ley 1438 de 2011", "57") in _primeros(pregunta), _primeros(pregunta)

    def test_el_articulo_trae_su_texto_y_para_que_sirve(self):
        r = next(
            x
            for x in b.buscar("plazo para responder una glosa")["resultados"]
            if x["articulo"] == "57"
        )
        assert r["texto_es_literal"] is True
        assert "veinte (20) días hábiles" in r["texto"] and "quince (15) días hábiles" in r["texto"]
        assert r["aplicacion"], "sin el «para qué sirve»"
        assert r["articulo_rotulo"] == "Art. 57" and r["vigente"] is True

    @pytest.mark.parametrize(
        ("pregunta", "norma", "articulo"),
        [
            ("historia clínica", "Ley 23 de 1981", "34"),
            ("urgencias sin autorización", "Ley 100 de 1993", "168"),
            ("intereses de mora por no pago", "Ley 1438 de 2011", "56"),
            ("auditoría previa para radicar", "Resolución 2284 de 2023 (MinSalud)", "5"),
            ("autonomía médica", "Ley 1751 de 2015 (Estatutaria de Salud)", "17"),
        ],
    )
    def test_otras_preguntas_de_todos_los_dias(self, pregunta, norma, articulo):
        assert (norma, articulo) in _primeros(pregunta, 2), _primeros(pregunta, 2)

    def test_una_norma_sin_articulos_cargados_sale_con_lo_que_el_motor_tiene(self):
        r = b.buscar("valor UVB manual tarifario SOAT 2026")["resultados"][0]
        assert r["norma"].startswith("Circular Externa 047 de 2025")
        assert r["articulo"] is None and r["texto_es_literal"] is False
        assert "12.110" in r["texto"]

    def test_lo_que_no_tiene_nada_que_ver_no_devuelve_nada(self):
        assert b.buscar("xyzzy zxcvb qwerty") == {"resultados": [], "nota": ""}

    def test_respeta_el_tope(self):
        assert len(b.buscar("glosa", 3)["resultados"]) == 3
        assert len(b.buscar("glosa", 999)["resultados"]) == 25
        assert len(b.buscar("glosa", 0)["resultados"]) == 8


# ─── Cuando se nombra la norma ───────────────────────────────────────────────


class TestCuandoSeNombraLaNorma:
    @pytest.mark.parametrize(
        "pregunta",
        [
            "¿Qué dice el Art. 57 de la Ley 1438?",
            "artículo 57 ley 1438 de 2011",
            "LEY 1438 ART 57",
        ],
    )
    def test_el_articulo_pedido_va_primero(self, pregunta):
        assert _primeros(pregunta, 1) == [("Ley 1438 de 2011", "57")]

    def test_solo_la_norma_trae_la_norma_y_sus_articulos(self):
        r = b.buscar("ley 1438")["resultados"]
        assert r[0]["norma"] == "Ley 1438 de 2011" and r[0]["articulo"] is None
        assert {x["norma"] for x in r} == {"Ley 1438 de 2011"}
        assert {"56", "57"} <= {x["articulo"] for x in r if x["articulo"]}

    def test_el_numero_suelto_tambien_la_nombra(self):
        assert _primeros("la 2284", 1) == [("Resolución 2284 de 2023 (MinSalud)", None)]

    def test_un_numero_corto_no_es_una_norma(self):
        """«100 días» no es la Ley 100."""
        assert all("Ley 100" not in n for n, _ in _primeros("100 días", 3))

    def test_los_ceros_de_adelante_no_importan(self):
        assert _primeros("circular 47 de 2025", 1)[0][0].startswith("Circular Externa 047 de 2025")
        assert _primeros("circular 047", 1)[0][0].startswith("Circular Externa 047 de 2025")

    def test_un_articulo_con_puntos(self):
        r = b.buscar("decreto 780 de 2016 artículo 2.5.3.4.3.3")["resultados"][0]
        assert r["articulo"] == "2.5.3.4.3.3" and r["articulo_rotulo"] == "Art. 2.5.3.4.3.3"

    def test_una_sentencia(self):
        r = b.buscar("sentencia T-760")["resultados"][0]
        assert r["norma"] == "Sentencia T-760 de 2008" and r["grupo"] == "Sentencias"

    def test_el_articulo_que_el_motor_no_tiene_se_dice(self):
        d = b.buscar("art 99 ley 1438")
        assert "no tiene cargado el texto del artículo 99 de Ley 1438 de 2011" in d["nota"]
        assert d["resultados"][0]["articulo"] is None
        assert all(x["articulo"] != "99" for x in d["resultados"])

    def test_la_norma_que_el_motor_no_tiene_se_dice_y_no_se_inventa(self):
        d = b.buscar("ley 9999 de 2030 sobre glosas")
        assert d["nota"].startswith("El motor no tiene «ley 9999 de 2030»")
        assert all("9999" not in x["norma"] for x in d["resultados"])
        # Y lo demás de la pregunta sí se busca.
        assert ("Ley 1438 de 2011", "57") in [(x["norma"], x["articulo"]) for x in d["resultados"]]

    def test_con_el_nombre_tal_como_sale_en_la_lista(self):
        """La lista de «Ver todas las normas» busca por el nombre al oprimir."""
        for norma in b.listar():
            if not norma["nombre"].startswith(("Ley ", "Decreto ", "Resolución ")):
                continue
            hallado = b.buscar(norma["nombre"])["resultados"]
            assert hallado, norma["nombre"]
            assert norma["nombre"] in {x["norma"] for x in hallado[:3]}, norma["nombre"]


# ─── Dice si la norma rige ───────────────────────────────────────────────────


class TestDiceSiLaNormaRige:
    def test_la_2275_ya_no_rige_y_dice_quien_la_derogo(self):
        r = b.buscar("resolución 2275 de 2023")["resultados"][0]
        assert r["vigente"] is False and r["estado"] == "No vigente"
        assert "Resolución 948 del 14 de mayo de 2026" in r["derogada"]
        assert "No rige desde el 14-05-2026" in r["derogada"]

    def test_las_que_la_lista_vieja_daba_por_vigentes(self):
        for pregunta in (
            "resolución 3047 de 2008",
            "resolución 416 de 2009",
            "resolución 2003 de 2014",
            "resolución 5269 de 2017",
            "resolución 5159 de 2015",
            "resolución 2292 de 2021",
        ):
            r = b.buscar(pregunta)["resultados"][0]
            assert r["vigente"] is False and r["derogada"], pregunta

    def test_la_vigente_va_antes_que_la_derogada(self):
        normas = [x["norma"] for x in b.buscar("RIPS factura electrónica")["resultados"]]
        assert normas.index("Resolución 948 del 14 de mayo de 2026 (MinSalud)") < normas.index(
            "Resolución 2275 de 2023 (MinSalud)"
        )

    def test_la_2284_con_su_nombre(self):
        r = b.buscar("resolución 2284 de 2023")["resultados"][0]
        assert r["titulo"] == "Manual Único de Devoluciones, Glosas y Respuestas"
        assert r["vigente"] is True and r["estado"] == "Vigente"

    def test_la_que_el_motor_no_tiene_confirmada(self):
        estado = b.estado_de({"vigencia_sin_confirmar": True, "vigente": True})
        assert estado["vigente"] is None and estado["estado"] == "Vigencia sin confirmar"
        assert "verifíquelo antes de citarla" in estado["derogada"]

    def test_una_no_vigente_sin_dato_de_quien_la_derogo_lo_dice(self):
        estado = b.estado_de({"vigente": False})
        assert (
            estado["estado"] == "No vigente"
            and "no tiene anotado quién la derogó" in estado["derogada"]
        )

    def test_un_articulo_de_codigo_no_lleva_etiqueta_de_vigencia(self):
        assert b.estado_de({"nombre": "Código Civil — Artículo 1602"}) == {
            "vigente": None,
            "estado": "",
            "derogada": "",
        }


# ─── Las sentencias: sin el «ámbito» viejo ───────────────────────────────────


class TestLasSentenciasNoMuestranElAmbitoViejo:
    def test_la_t385_no_dice_que_es_de_prestadores_y_eps(self):
        """Verificada el 24-08-2026 contra la relatoría: es un caso de
        nacionalidad de una niña. Le quedó el «ámbito» de antes («Defensa de
        prestadores frente a EPS»), que aquí no se muestra ni se usa."""
        r = b.buscar("sentencia T-385 de 2023")["resultados"][0]
        assert "Nacionalidad" in r["titulo"]
        visto = " ".join(str(v) for v in r.values())
        assert "Defensa de prestadores" not in visto
        assert r["aplicacion"] == "Ninguna glosa de cuentas medicas — materia ajena"
        assert r["estado"] == ""

    def test_tampoco_sale_al_buscar_por_ese_tema(self):
        normas = [x["norma"] for x in b.buscar("defensa de prestadores frente a EPS")["resultados"]]
        assert not any("T-385" in n for n in normas)

    def test_ninguna_sentencia_muestra_su_ambito(self):
        """Cambió a propósito el 09-12-2026 (P-189): el ámbito de las once que lo
        tenían viejo se corrigió con el título verificado, y en varias es el mismo
        texto. La ficha sigue sin poner el ámbito en «de qué trata» (de una sentencia
        ahí va el magistrado ponente)."""
        for clave, norma in nc.JURISPRUDENCIA.items():
            ambito = str(norma.get("ambito") or "").strip()
            if not ambito:
                continue
            assert ambito not in b._ficha(clave, norma)["de_que_trata"], clave


# ─── Cómo se comparan las palabras ───────────────────────────────────────────


class TestComoSeComparanLasPalabras:
    @pytest.mark.parametrize(
        ("palabra", "texto", "esperado"),
        [
            ("plazo", "se reemplazo la norma", False),
            ("plazo", "veinte 20 dias habiles", True),
            ("mora", "la moral publica", False),
            ("mora", "intereses moratorios", True),
            ("medica", "los medicamentos", False),
            ("medica", "auditoria medica", True),
            ("radicacion", "antes de radicar la factura", True),
            ("extemporaneidad", "glosa extemporanea", True),
            ("interese", "interno del hospital", False),
            ("interese", "causa intereses", True),
            ("2284", "resolucion 2284 de 2023", True),
            ("2284", "radicado 122845", False),
            ("47", "circular 047 de 2025", True),
            ("responder", "dar respuesta a las glosas", True),
            ("precio", "se precisa que", False),
            ("glosa", "tramite de glosas", True),
        ],
    )
    def test_por_palabra_completa_y_por_familia(self, palabra, texto, esperado):
        assert bool(b._patron(palabra).search(texto)) is esperado

    def test_las_palabras_que_no_dicen_nada_se_quitan(self):
        assert b._terminos("¿Cuál es el plazo para responder una glosa?") == [
            "plazo",
            "responder",
            "glosa",
        ]
        assert b._terminos("¿qué dice la ley sobre el artículo?") == []

    def test_con_tildes_sin_tildes_y_en_mayuscula_es_lo_mismo(self):
        assert _primeros("HISTORIA CLINICA") == _primeros("historia clínica")


# ─── Lo que no debe romperla ─────────────────────────────────────────────────


class TestLoQueNoDebeRomperla:
    @pytest.mark.parametrize(
        "pregunta",
        [
            "",
            "   ",
            "a",
            "¿?",
            "<script>alert(1)</script>",
            "(((",
            "%%%",
            "ley",
            "artículo",
            "\x00\n\t",
            "ñ" * 600,
        ],
    )
    def test_no_revienta_ni_inventa(self, pregunta):
        d = b.buscar(pregunta)
        assert set(d) == {"resultados", "nota"}
        assert isinstance(d["resultados"], list)

    def test_cada_resultado_trae_todos_los_campos(self):
        campos = {
            "clave", "norma", "grupo", "articulo", "articulo_rotulo", "titulo", "de_que_trata",
            "texto", "texto_es_literal", "aplicacion", "notas", "verificada", "num_articulos",
            "vigente", "estado", "derogada", "score",
        }  # fmt: skip
        for pregunta in ("glosa", "ley 1438", "sentencia T-760", "código de comercio 884"):
            for r in b.buscar(pregunta)["resultados"]:
                assert set(r) == campos, pregunta
                assert r["clave"] in nc._TODAS_LAS_NORMAS

    def test_no_cambia_las_normas_del_motor(self):
        antes = repr(nc._TODAS_LAS_NORMAS["LEY 1438 DE 2011"])
        b.buscar("plazo para responder una glosa")
        b.listar()
        b.para_exportar()
        assert repr(nc._TODAS_LAS_NORMAS["LEY 1438 DE 2011"]) == antes


# ─── La lista y el archivo ───────────────────────────────────────────────────


class TestLaListaYElArchivo:
    def test_la_cuenta_es_la_del_motor(self):
        r = b.resumen()
        assert r["normas"] == len(nc._TODAS_LAS_NORMAS) == len(b.listar())
        assert r["articulos"] == sum(
            len(n.get("articulos") or {}) for n in nc._TODAS_LAS_NORMAS.values()
        )
        assert r["no_vigentes"] == sum(1 for n in b.listar() if n["vigente"] is False)
        assert r["normas"] >= 150 and r["articulos"] >= 50

    def test_va_por_nombre_y_cada_una_con_su_grupo(self):
        normas = b.listar()
        assert [n["nombre"] for n in normas] == sorted(n["nombre"] for n in normas)
        assert all(n["grupo"] for n in normas)
        assert {"Leyes", "Decretos", "Sentencias"} <= {n["grupo"] for n in normas}

    def test_el_archivo_trae_el_texto_de_los_articulos(self):
        exportado = {n["clave"]: n for n in b.para_exportar()}
        ley = exportado["LEY 1438 DE 2011"]
        art = next(a for a in ley["articulos"] if a["articulo"] == "57")
        assert "veinte (20) días hábiles" in art["texto"]
        assert exportado["RESOLUCION 2275 DE 2023"]["vigente"] is False
        for campo in ("clave", "nombre", "titulo", "vigente", "keywords"):
            assert campo in ley
