"""El bot que lee el archivo como lo leería la EPS, antes de cargarlo.

16-09-2026. El auditor lo dijo así: «y muchas otras que ya le he pasado muchas
veces estos documentos». Y era cierto: cada archivo se revisaba a mano una vez,
se sacaban los defectos de ESE archivo, y al siguiente lote se empezaba de cero.

Este bot existe para que esa revisión la corra él, en un minuto, sin esperar a
nadie. Estas pruebas lo amarran a los defectos que ya costaron plata de verdad.

La prueba que más importa es `test_la_columna_se_escoge_por_contenido`: la
primera versión del bot escogía la columna por el nombre del encabezado, y en el
export del DGH hay TRES que se llaman parecido —«Observaciones» (lo que anotó
cartera), «ListadoConceptos.Observaciones» (lo que objetó la entidad) y
«OBSERVACION» (la respuesta del motor)—. Agarró la primera y reportó «0
renglones con nota interna» sobre un archivo que tenía 3.607. Un bot que dice
que todo está bien es peor que no tener bot.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.auditar_respuestas_antes_de_cargar import (
    _columna_de_la_respuesta,
    auditar,
    contradicciones_de_contrato,
    veredicto,
)

LARGO = "PALABRA " * 40  # un dictamen de verdad mide cientos de caracteres


class TestLosDefectosQueYaCostaronPlata:
    def test_la_nota_interna_del_16_09(self):
        """«VALOR A CONFIRMAR … ANTES DE RADICAR»: 3.599 renglones, $288M."""
        t = "EL MANUAL SOAT INDEXADO A LA UVB — VALOR A CONFIRMAR CON LA FECHA ANTES DE RADICAR"
        v, pq = veredicto(t, "TA2901")
        assert v == "RATIFICADA SEGURA"
        assert "nota interna" in pq.lower()

    def test_la_nota_interna_del_20_de_agosto(self):
        """El mismo defecto, 27 días antes, en un archivo que ya estaba entregado."""
        t = "📄 GLOSA REQUIERE SOPORTES — pendiente de análisis con IA " + LARGO
        assert veredicto(t, "SO0801")[0] == "RATIFICADA SEGURA"

    def test_el_renglon_sin_respuesta(self):
        assert veredicto("", "TA2901")[0] == "RATIFICADA SEGURA"

    def test_la_glosa_de_tarifa_sin_una_sola_cifra(self):
        """La entidad objeta un valor; el escrito contesta con normas."""
        t = "ESE HUS NO ACEPTA LA GLOSA POR VALOR OBJETADO DE $ 97.671. " + LARGO
        v, pq = veredicto(t, "TA2901")
        assert v == "RATIFICADA MUY PROBABLE"
        assert "cifra" in pq

    def test_con_dos_cifras_ya_hay_comparacion(self):
        t = "SE OBJETÓ $ 97.671 Y LA TARIFA INSTITUCIONAL ES $ 119.500. " + LARGO
        assert veredicto(t, "TA2901")[0] == "LEVANTAMIENTO POSIBLE"

    def test_la_frase_rota(self):
        t = (
            "ESE HUS NO ACEPTA LA GLOSA INTERPUESTA POR LA ENTIDAD COOSALUD BAJO, POR VALOR. "
            + LARGO
        )
        assert veredicto(t, "CO0601")[0] == "RIESGO ALTO"

    def test_el_escrito_limpio_no_se_castiga(self):
        t = "ESE HUS NO ACEPTA LA GLOSA POR AUSENCIA DE EPICRISIS. SE APORTA EL FOLIO 14. " + LARGO
        assert veredicto(t, "SO0101")[0] == "LEVANTAMIENTO POSIBLE"

    def test_la_tarifa_solo_se_exige_a_las_glosas_de_tarifa(self):
        t = "ESE HUS NO ACEPTA LA GLOSA. VALOR OBJETADO $ 97.671. " + LARGO
        assert veredicto(t, "SO0101")[0] == "LEVANTAMIENTO POSIBLE"
        assert veredicto(t, "TA0701")[0] == "RATIFICADA MUY PROBABLE"


class TestLaColumnaCorrecta:
    def test_la_columna_se_escoge_por_contenido(self):
        """Tres columnas parecidas; gana la que trae el dictamen."""
        enc = ["Observaciones", "ListadoConceptos.Observaciones", "OBSERVACION"]
        filas = [("nota corta", "TA2901 MVC $97671", LARGO)] * 10
        assert _columna_de_la_respuesta(enc, filas) == 2

    def test_si_ninguna_trae_textos_largos_no_adivina(self):
        enc = ["Observaciones", "OBSERVACION"]
        filas = [("corto", "tambien corto")] * 10
        assert _columna_de_la_respuesta(enc, filas) is None

    def test_sin_columnas_candidatas_devuelve_none(self):
        assert _columna_de_la_respuesta(["Factura", "Valor"], [("A", 1)] * 5) is None


class TestLaContradiccionDelContrato:
    def test_avisa_cuando_al_mismo_pagador_se_le_dicen_las_dos_cosas(self):
        filas = [
            ("SE SUSCRIBIÓ EL CONTRATO 440-DIGSA", "DISPENSARIO"),
            ("NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES", "DISPENSARIO"),
        ]
        c = contradicciones_de_contrato(filas, 0, 1)
        assert "DISPENSARIO" in c
        assert c["DISPENSARIO"] == {"si": 1, "no": 1}

    def test_un_solo_criterio_por_pagador_no_es_contradiccion(self):
        filas = [("NO EXISTE CONTRATO", "COOSALUD"), ("NO EXISTE CONTRATO", "COOSALUD")]
        assert contradicciones_de_contrato(filas, 0, 1) == {}

    def test_pagadores_distintos_no_se_mezclan(self):
        filas = [
            ("SE SUSCRIBIÓ EL CONTRATO", "DISPENSARIO"),
            ("NO EXISTE CONTRATO", "COOSALUD"),
        ]
        assert contradicciones_de_contrato(filas, 0, 1) == {}


class TestElArchivoQueDeja:
    @pytest.fixture()
    def entrada(self, tmp_path: Path) -> Path:
        openpyxl = pytest.importorskip("openpyxl")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(
            [
                "Factura",
                "CodigoConceptoObjecion.Codigo",
                "ValorObjecion",
                "Tercero.NombreCompleto",
                "OBSERVACION",
            ]
        )
        ws.append(["HUS1", "TA2901", 97671, "COOSALUD", "NO ACEPTA. $ 97.671. " + LARGO])
        ws.append(
            [
                "HUS2",
                "TA2901",
                20300,
                "COOSALUD",
                "NO ACEPTA. $ 20.300 CONTRA $ 119.500 DE TARIFA. " + LARGO,
            ]
        )
        ws.append(["HUS3", "SO0101", 5000, "FAMISANAR", "PENDIENTE DE ANÁLISIS " + LARGO])
        ruta = tmp_path / "cargue.xlsx"
        wb.save(ruta)
        return ruta

    def test_deja_el_archivo_al_lado_del_original(self, entrada):
        destino = auditar(entrada, None, None)
        assert destino.exists()
        assert destino.name == "AUDITORIA_cargue.xlsx"
        assert destino.parent == entrada.parent

    def test_trae_las_dos_hojas(self, entrada):
        import openpyxl

        wb = openpyxl.load_workbook(auditar(entrada, None, None))
        assert wb.sheetnames == ["Renglon por renglon", "Resumen"]

    def test_el_resumen_suma_toda_la_plata(self, entrada):
        import openpyxl

        ws = openpyxl.load_workbook(auditar(entrada, None, None))["Resumen"]
        total = next(f for f in ws.iter_rows(values_only=True) if f[0] == "TOTAL")
        assert total[1] == 3
        assert total[2] == 97671 + 20300 + 5000

    def test_cada_renglon_sale_con_su_veredicto(self, entrada):
        import openpyxl

        ws = openpyxl.load_workbook(auditar(entrada, None, None))["Renglon por renglon"]
        veredictos = [f[4] for f in ws.iter_rows(min_row=2, values_only=True)]
        assert veredictos == [
            "RATIFICADA MUY PROBABLE",  # tarifa con una sola cifra
            "LEVANTAMIENTO POSIBLE",  # tarifa con la comparación
            "RATIFICADA SEGURA",  # nota interna
        ]

    def test_un_archivo_sin_columna_de_respuesta_avisa_claro(self, tmp_path):
        openpyxl = pytest.importorskip("openpyxl")
        wb = openpyxl.Workbook()
        wb.active.append(["Factura", "Valor"])
        wb.active.append(["HUS1", 100])
        ruta = tmp_path / "sinrespuesta.xlsx"
        wb.save(ruta)
        with pytest.raises(SystemExit) as e:
            auditar(ruta, None, None)
        assert "--columna" in str(e.value)
