"""El lector de los anexos 2 y 3 de la Res. 2765 de 2025 (tarea 54, 03-12-2026).

`tools/leer_anexos_res2765.py` saca del texto del escaneo firmado las categorías del
Anexo 2 (con las subcategorías que su nota deja por fuera) y los códigos del Anexo 3
(laboratorio). Los renglones de estas pruebas están copiados del texto real
(`pdftotext -layout` del PDF de normograma.com), con los mismos tropiezos del escaneo:
- rayas y comillas pegadas al código;
- una «B» donde va un 8;
- la nota partida en tres renglones;
- la nota de la anoscopia, que nombra la categoría de otra nota;
- la condición «exclusivamente para SARS Cov2».
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import leer_anexos_res2765 as L  # noqa: E402

PAGINA_93 = "    RESOLUCIÓN NÚMERO                002765 DE 2025               30 DIG             Página 93 de 151"
PAGINA_94 = PAGINA_93.replace("93 de 151", "94 de 151")

ANOSCOPIA = [
    PAGINA_93,
    "      45.6.5.     RESECCIÓN INTESTINAL (OBTENCIÓN DE ÓRGANO)",
    "  Nota: Están financiados con recursos de la UPC todos los procedimientos de la Categoría (45.6.5.), salvo la",
    "  subcategoría",
    "  45.6.5.01 Resección intestinal total (obtención de órgano)_________________________",
    "      45.6.6.     TRASPLANTE DE INTESTINO               _______________________________________________",
    PAGINA_94,
    "      49.0.4.     ESCISIÓN DE TEJIDO PERIANAL________________________________",
    "  __ 49.2.1.      ANOSCOPIA",
    "  Nota: Están financiados con recursos de la UPC todos los procedimientos de la Categoría (45.6.5.), salvo la",
    "  subcategoría",
    "  49.2.1.02 Anoscopia de alta resolución____________________ ____ __________________________________",
    "      49.2.2.     BIOPSIA EN TEJIDO PERIANAL             ___________________________________________",
]  # fmt: skip

NOTA_PARTIDA = [
    "      83.9.7.    INYECCIÓN O INFILTRACIÓN SUSTANCIA TERAPÉUTICA DENTRO DE TENDÓN",
    "      B3.9.9.    OTROS PROCEDIMIENTOS EN MÚSCULOS, TENDÓN, FASCIA Y BURSA",
    "      86.8.3.    PLASTIAS DE REDUCCIÓN DE TAMAÑO",
    "  Nota: Están",
    "        T •' financiados",
    "              '•          con recursos de la UPC todos los procedimientos de la Categoría (86.8.3.), salvo la",
    "  subcategoría",
    "  86.8.3.08 Reducción de tejido adiposo en área submandibular, por liposucción",
    "      86.8.4.    PLASTIA EN Z O W EN ÁREA GENERAL_____________________________________",
    "'       77.6.1.",
]  # fmt: skip

SARS = [
    "    90.8.8.55    IDENTIFICACIÓN DE OTRA BACTERIA (ESPECÍFICA) POR PRUEBAS MOLECULARES",
    "",
    "                 IDENTIFICACIÓN DE OTRO VIRUS (ESPECÍFICA) POR PRUEBAS MOLECULARES",
    "    90.8.8.56",
    "                 Nota: Está financiado con recursos de la UPC exclusivamente para SARS Cov2.________________",
    "    90.8.8.57    IDENTIFICACIÓN DE OTRO PARÁSITO (ESPECÍFICO) POR PRUEBAS MOLECULARES",
]  # fmt: skip


class TestElAnexo2:
    def test_la_categoria_con_rayas_a_la_izquierda_no_se_pierde(self):
        """El 03-12 la 49.2.1 se había perdido, y «ANOSCOPIA» quedaba pegada a la
        descripción de la 49.0.4."""
        lectura = L.leer(ANOSCOPIA)
        assert lectura.categorias["49.2.1"]["descripcion"] == "ANOSCOPIA"
        assert lectura.categorias["49.0.4"]["descripcion"] == "ESCISIÓN DE TEJIDO PERIANAL"

    def test_la_excepcion_va_a_la_categoria_de_su_propio_codigo(self):
        """La nota de la anoscopia nombra la 45.6.5 (es la nota de arriba copiada). La
        excepción 49.2.1.02 es de la 49.2.1, y queda un aviso."""
        lectura = L.leer(ANOSCOPIA)
        assert lectura.categorias["49.2.1"]["salvo"] == {
            "49.2.1.02": "Anoscopia de alta resolución"
        }
        assert lectura.categorias["45.6.5"]["salvo"] == {
            "45.6.5.01": "Resección intestinal total (obtención de órgano)"
        }
        assert "salvo" not in lectura.categorias["45.6.6"]
        assert lectura.codigos == {}
        ((categoria, aviso),) = lectura.avisos
        assert categoria == "49.2.1" and "nombra la 45.6.5" in aviso

    def test_cada_categoria_con_su_pagina(self):
        lectura = L.leer(ANOSCOPIA)
        assert lectura.categorias["45.6.5"]["pagina"] == 93
        assert lectura.categorias["49.2.1"]["pagina"] == 94
        assert lectura.paginas == [93, 94]

    def test_la_nota_partida_en_tres_renglones(self):
        lectura = L.leer(NOTA_PARTIDA)
        assert lectura.categorias["86.8.3"]["salvo"] == {
            "86.8.3.08": "Reducción de tejido adiposo en área submandibular, por liposucción"
        }
        assert lectura.avisos == []

    def test_la_b_es_un_8_y_la_comilla_no_estorba(self):
        lectura = L.leer(NOTA_PARTIDA)
        assert lectura.categorias["83.9.9"]["descripcion"] == (
            "OTROS PROCEDIMIENTOS EN MÚSCULOS, TENDÓN, FASCIA Y BURSA"
        )
        assert "TENDÓN" in lectura.categorias["83.9.7"]["descripcion"]
        assert "OTROS" not in lectura.categorias["83.9.7"]["descripcion"]
        assert "77.6.1" in lectura.categorias

    def test_un_codigo_suelto_y_un_renglon_raro_van_a_revisar(self):
        """Nada se pierde callado: un código completo fuera de una nota y un renglón con
        forma de código que no entró salen en «para_revisar»."""
        renglones = [
            "      49.0.4.     ESCISIÓN DE TEJIDO PERIANAL",
            "      49.0.4.01   ALGO SUELTO",
            "  __ 45.6.5.1.2  RARO",
        ]
        dos, _tres = L.a_json(L.leer(renglones), L.Lectura())
        assert {
            "codigo": "49.0.4.01",
            "por": "código completo fuera de la nota de su categoría",
        } in (dos["para_revisar"])
        assert {"renglon": "__ 45.6.5.1.2  RARO", "por": "forma de código que no entró"} in (
            dos["para_revisar"]
        )


class TestElAnexo3:
    def test_la_condicion_de_la_nota_queda_con_su_codigo(self):
        lectura = L.leer(SARS)
        assert lectura.codigos["90.8.8.56"] == {
            "descripcion": "IDENTIFICACIÓN DE OTRO VIRUS (ESPECÍFICA) POR PRUEBAS MOLECULARES",
            "pagina": None,
            "condicion": "Está financiado con recursos de la UPC exclusivamente para SARS Cov2.",
        }
        assert "condicion" not in lectura.codigos["90.8.8.55"]
        assert "condicion" not in lectura.codigos["90.8.8.57"]
        assert lectura.avisos == []

    def test_la_descripcion_partida_alrededor_del_codigo(self):
        """El escaneo centra el código en su celda: con dos renglones de descripción, el
        código queda solo entre los dos."""
        renglones = [
            "    90.8.8.59   IDENTIFICACIÓN SIMULTÁNEA DE MÚLTIPLES PATÓGENOS POR PRUEBAS MOLECULARES",
            "                 Virus de Inmunodeficiencia Humana DETECCIÓN DEL PROVIRUS POR",
            "     90.8.8.61",
            "                 PRUEBAS MOLECULARES",
            "    90.8.8.62    Virus de Inmunodeficiencia Humana GENOTIPO",
        ]  # fmt: skip
        lectura = L.leer(renglones)
        assert lectura.codigos["90.8.8.61"]["descripcion"] == (
            "Virus de Inmunodeficiencia Humana DETECCIÓN DEL PROVIRUS POR PRUEBAS MOLECULARES"
        )
        assert lectura.codigos["90.8.8.59"]["descripcion"].endswith("PRUEBAS MOLECULARES")
        assert "PROVIRUS" not in lectura.codigos["90.8.8.59"]["descripcion"]

    def test_una_condicion_cortada_queda_para_revisar(self):
        """Si la nota sigue en el renglón de abajo, ese pedazo no se pega a la descripción
        del código: la condición queda para revisar a mano."""
        renglones = [
            "    90.8.8.56    IDENTIFICACIÓN DE OTRO VIRUS",
            "                 Nota: Está financiado con recursos de la UPC exclusivamente para",
            "                 SARS Cov2.",
        ]
        lectura = L.leer(renglones)
        ((codigo, aviso),) = lectura.avisos
        assert codigo == "90.8.8.56" and "nota de condición para revisar" in aviso
        assert lectura.codigos["90.8.8.56"]["descripcion"] == "IDENTIFICACIÓN DE OTRO VIRUS"


class TestLaCorreccion:
    CUPS = {"519001": [{}], "519101": [{}], "519201": [{}], "618001": [{}]}

    def test_un_digito_mal_leido_se_corrige_con_el_orden_y_la_tabla(self):
        """El escaneo leyó 61.9.1 donde dice 51.9.1 (visto en el Anexo 2 real)."""
        renglones = [
            "     51.9.0.    UNO",
            "     61.9.1.    DOS",
            "     51.9.2.    TRES",
        ]
        lectura = L.leer(renglones, self.CUPS)
        assert set(lectura.categorias) == {"51.9.0", "51.9.1", "51.9.2"}
        ((leido, corregido, _por),) = lectura.correcciones
        assert (leido, corregido) == ("61.9.1", "51.9.1")
        assert lectura.dudosos == []

    def test_sin_un_candidato_seguro_se_deja_y_queda_dudoso(self):
        renglones = [
            "     51.9.0.    UNO",
            "     77.7.7.    NO EXISTE",
            "     51.9.2.    TRES",
        ]
        lectura = L.leer(renglones, self.CUPS)
        assert "77.7.7" in lectura.categorias
        assert lectura.correcciones == []
        ((codigo, por),) = lectura.dudosos
        assert codigo == "77.7.7" and "fuera de orden" in por


class TestElPrograma:
    TEXTO = "\n".join(
        [
            "    RESOLUCIÓN NÚMERO 002765 DE 2025 Página 76 de 151",
            "                                     ANEXO No. 2:",
            "       LISTADO DE PROCEDIMIENTOS EN SALUD FINANCIADOS CON RECURSOS DE LA UPC",
            "     CÓDIGO                                            DESCRIPCIÓN",
            "      01,0.1.   PUNCIONES EN CISTERNA",
            "     04.0.3.     SECCIÓN DE OTROS NERVIOS CRANEALES",
            "  Nota: Están financiados con recursos de la UPC todos los procedimientos de la Categoría (04.0.3.), salvo la",
            "  Subcategoría",
            "  04.0.3.02 Sección de otro nervio craneal",
            "    RESOLUCIÓN NÚMERO 002765 DE 2025 Página 122 de 151",
            "                                     ANEXO No. 3:",
            "    90.2.2.10    HEMOGRAMA",
            "                                     ANEXO No. 4:",
        ]
    )  # fmt: skip

    def test_lee_el_texto_y_guarda_los_dos_archivos(self, tmp_path, monkeypatch, capsys):
        texto = tmp_path / "todo.txt"
        texto.write_text(self.TEXTO, encoding="utf-8")
        monkeypatch.setattr(L, "SALIDA_ANEXO_2", tmp_path / "a2.json")
        monkeypatch.setattr(L, "SALIDA_ANEXO_3", tmp_path / "a3.json")
        assert L.main(["--texto", str(texto), "--guardar"]) == 0
        salida = capsys.readouterr().out
        assert "Anexo 2: 2 categorías, 1 subcategorías que no van" in salida
        assert "Anexo 3: 1 procedimientos de laboratorio" in salida
        dos = json.loads((tmp_path / "a2.json").read_text(encoding="utf-8"))
        tres = json.loads((tmp_path / "a3.json").read_text(encoding="utf-8"))
        assert list(dos["categorias"]) == ["01.0.1", "04.0.3"]
        assert dos["categorias"]["04.0.3"]["salvo"] == {
            "04.0.3.02": "Sección de otro nervio craneal"
        }
        assert dos["categorias"]["04.0.3"]["pagina"] == 76
        assert tres["procedimientos"] == {"90.2.2.10": {"descripcion": "HEMOGRAMA", "pagina": 122}}
        assert dos["rige"] == "2026-01-01" and "normograma.com" in dos["fuente"]
        # La página 122 la comparten los dos anexos: el 2 termina donde empieza el 3.
        assert "páginas 76 a 122" in dos["fuente"]
        assert "páginas 122 a 122" in tres["fuente"]

    def test_sin_guardar_no_escribe(self, tmp_path, monkeypatch):
        texto = tmp_path / "todo.txt"
        texto.write_text(self.TEXTO, encoding="utf-8")
        monkeypatch.setattr(L, "SALIDA_ANEXO_2", tmp_path / "a2.json")
        assert L.main(["--texto", str(texto)]) == 0
        assert not (tmp_path / "a2.json").exists()

    def test_sin_el_archivo_dice_que_no_pudo(self, tmp_path, capsys):
        assert L.main(["--texto", str(tmp_path / "no_existe.txt")]) == 2
        assert "No se pudo leer" in capsys.readouterr().out
