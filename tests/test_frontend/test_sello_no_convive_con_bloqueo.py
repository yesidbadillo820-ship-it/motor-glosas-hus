"""La pantalla no estampa el sello verde sobre un dictamen bloqueado (08-09-2026).

Prueba de cinco casos desde Analizar: cuatro salieron con «✓ VALIDADO POR
QUALITY GATE» arriba y «⛔ NO RADICAR TODAVÍA» abajo, en la misma tarjeta. Un
sello junto a una prohibición no significa nada, y enseña a ignorar los dos.

El motor ahora manda `bloqueado_para_radicar` y sus motivos. Acá se cuida que
la pantalla los use.
"""

from __future__ import annotations

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    siguiente = HTML.find("\nfunction ", i + 1)
    return HTML[i : siguiente if siguiente > 0 else i + 6000]


class TestElSelloRojo:
    def test_la_pantalla_lee_el_bloqueo_del_motor(self):
        cuerpo = _funcion("renderResult")
        assert "d.bloqueado_para_radicar" in cuerpo
        assert "d.motivos_bloqueo" in cuerpo

    def test_bloqueado_apaga_el_sello_verde(self):
        cuerpo = _funcion("renderResult")
        assert "if(qgBloqueado) qgOk = false;" in cuerpo

    def test_bloqueado_pone_el_sello_rojo_en_su_lugar(self):
        cuerpo = _funcion("renderResult")
        assert "⛔ NO LISTO PARA RADICAR" in cuerpo
        assert "' qg-bloqueado'" in cuerpo

    def test_el_verde_solo_sale_cuando_no_esta_bloqueado(self):
        cuerpo = _funcion("renderResult")
        i = cuerpo.index("qgBloqueado\n        ? ")
        trozo = cuerpo[i : i + 400]
        assert "NO LISTO PARA RADICAR" in trozo and "VALIDADO POR EL CONTROL DE CALIDAD" in trozo, (
            "los dos sellos tienen que ser las dos ramas de un mismo condicional"
        )

    def test_los_motivos_salen_en_el_titulo_del_sello(self):
        cuerpo = _funcion("renderResult")
        assert "escHtml(qgMotivos" in cuerpo, "sin motivo, el rojo no le dice al gestor qué revisar"


class TestElEstilo:
    def test_el_sello_bloqueado_se_ve(self):
        assert ".card-doc.qg-bloqueado .qg-seal{display:inline-block" in HTML

    def test_es_rojo_no_verde(self):
        i = HTML.index(".card-doc.qg-bloqueado .qg-seal{")
        assert "#b91c1c" in HTML[i : i + 160]

    def test_tambien_al_imprimir(self):
        i = HTML.index("@media print{")
        assert ".card-doc.qg-bloqueado .qg-seal{position:static" in HTML[i:]

    def test_reserva_el_espacio_en_la_cabecera_como_el_verde(self):
        assert "#p-analizar .res-dictamen.qg-bloqueado .res-dictamen-hdr" in HTML


class TestElMarcadorNoSeImprime:
    def test_la_portada_del_consolidado_no_dice_otra_sin_definir(self):
        """La regla se mudó al servidor el 21-09 (Fase 1), y esta prueba la
        siguió.

        Vivía en el JavaScript que armaba el papel. Al pasar el documento al
        generador del servidor se habría quedado atrás —el consolidado habría
        vuelto a imprimir «OTRA / SIN DEFINIR» como si fuera una entidad— y esta
        misma prueba lo cazó en el gate. Ahora vigila donde se arma el
        documento, así que cubre el consolidado Y el dictamen individual.
        """
        from app.services.dictamen_pdf import SIN_IDENTIFICAR, entidad_para_el_papel

        for marcador in (
            "OTRA / SIN DEFINIR",
            "OTRA",
            "SIN DEFINIR",  # como lo devuelve resolver_entidad_mostrar
            "sin definir",
            "N/A",
            "—",
            "",
            None,
        ):
            assert entidad_para_el_papel(marcador) == SIN_IDENTIFICAR, (
                f"«{marcador}» saldría impreso como si fuera la entidad pagadora"
            )

    def test_una_entidad_de_verdad_no_se_toca(self):
        from app.services.dictamen_pdf import entidad_para_el_papel

        for real in ("FAMISANAR EPS", "COOSALUD EPS", "NUEVA EPS"):
            assert entidad_para_el_papel(real) == real
        # P-116 (27-10-2026): la clave interna del Dispensario sale con su nombre.
        assert entidad_para_el_papel("DISPENSARIO MEDICO") == "DISPENSARIO MEDICO BUCARAMANGA"


class TestUnHallazgoGraveNoEsUnConsejo:
    """Caso 2 de la segunda corrida (08-09-2026). Debajo de un hallazgo que el
    propio motor acababa de llamar GRAVE, el pie decía «El gestor decide si
    corrige o ignora — esto es solo orientativo»."""

    def test_con_hallazgos_graves_el_pie_cambia(self):
        cuerpo = HTML[HTML.index("Verificación de citas legales: ") :][:3000]
        assert "Esto NO es opcional" in cuerpo

    def test_y_dice_que_el_dictamen_queda_bloqueado(self):
        i = HTML.index("Esto NO es opcional")
        assert "no listo para radicar" in HTML[i : i + 260]

    def test_sin_graves_se_conserva_el_pie_de_siempre(self):
        i = HTML.index("Esto NO es opcional")
        trozo = HTML[i : i + 600]
        assert "solo orientativo" in trozo, "las observaciones menores sí son orientativas"

    def test_las_dos_ramas_cuelgan_del_mismo_condicional(self):
        """Un `if` con dos salidas, no dos bloques sueltos que puedan
        desincronizarse."""
        fin = HTML.index("Esto NO es opcional")
        i = HTML.rindex("+(graves>0", 0, fin)
        trozo = HTML[i : fin + 700]
        assert "Esto NO es opcional" in trozo and "solo orientativo" in trozo
