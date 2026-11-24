"""Reglas del trámite de glosas aceptadas, con los casos que salieron de los datos.

Cada prueba nace de algo que pasó de verdad en los consolidados de junio,
julio, agosto y septiembre de 2026, no de un caso inventado.
"""

from __future__ import annotations

import csv
import re
import sys
import zipfile
from datetime import datetime

import openpyxl
import pytest

from tools import completar_tramite_glosas_aceptadas as herramienta
from tools.completar_tramite_glosas_aceptadas import (
    a_numero,
    buscar_subconjunto,
    cargar_general,
    cifra_encabezado,
    localizar_hoja_y_encabezados,
    numero_de_acta,
    parsear_obs,
    resolver_fila,
)


class TestLectorDePesos:
    """El lector propio leía cero cuando el valor venía en formato colombiano."""

    def test_formato_colombiano_no_se_vuelve_cero(self):
        assert a_numero("1.234.567") == 1234567
        assert a_numero("$114.900") == 114900

    def test_miles_con_coma(self):
        # La circularización mezcla separadores: hay filas con $163,325.
        assert a_numero("163,325") == 163325

    def test_centavos_se_descartan(self):
        assert a_numero("1.365,50") == 1365

    def test_vacio_es_cero(self):
        assert a_numero(None) == 0


class TestCifraDentroDelTextoDelActa:
    """Sirve para cazar el texto que anuncia una cifra distinta a su valor."""

    def test_lee_la_primera_cifra(self):
        assert cifra_encabezado("ACEPTA LA GLOSA POR VALOR DE $198.100, CORRESP") == 198100

    def test_acepta_los_dos_separadores(self):
        assert cifra_encabezado("ACEPTA GLOSA PARCIAL POR $163,325 COD 039101") == 163325

    def test_tolera_espacio_tras_el_signo(self):
        assert cifra_encabezado("ACEPTA GLOSA POR $ 62.300 EN RESPUESTA") == 62300

    def test_sin_cifra_devuelve_nada(self):
        assert cifra_encabezado("CONTRATO N.º 068-5-200004-26 SIN CIFRA") is None


class TestNumeroDeActa:
    def test_celda_con_solo_el_numero(self):
        assert numero_de_acta(862) == 862

    def test_celda_con_texto(self):
        # Julio traía la columna escrita así.
        assert numero_de_acta("Acta No. 828") == 828
        assert numero_de_acta("ACTA No. 858") == 858

    def test_celda_vacia(self):
        assert numero_de_acta(None) is None


class TestSubconjuntoQueCuadra:
    def test_solo_entran_los_renglones_aceptados(self):
        """Los de valor 0 son los levantados: no pueden entrar en una nota crédito.

        Sumar cero no altera el total, así que si entraran la comprobación de
        'cuadra exacto' los dejaría pasar igual — este es el defecto que hacía
        que una nota crédito arrancara diciendo 'ESE HUS NO ACEPTA GLOSA'.
        """
        assert buscar_subconjunto([100, 0, 0, 50], 150) == [0, 3]

    def test_un_solo_renglon_que_da_el_valor(self):
        assert buscar_subconjunto([12000, 479700], 479700) == [1]

    def test_cuando_ninguna_combinacion_da_el_valor(self):
        # El caso real: el acta suma 4.557.800 y la nota acredita 4.557.805.
        assert buscar_subconjunto([1357400, 1057500, 998400], 4557805) is None


class TestObservacionDeLaNotaCredito:
    OBS = (
        "GLOSA VIG ACTUAL | Administrativo | SE REALIZA NC SEGUN ACTA DE "
        "CONCILIACION N° 599 DE 14/11/2025, FIRMADA POR EL AREA DE GLOSAS, "
        "DONDE: EN CONCILIACION LA ESE HUS ACEPTA GLOSA TOTAL DE $10.218"
    )

    def test_saca_acta_fecha_y_respuesta(self):
        acta, fecha, respuesta = parsear_obs(self.OBS)
        assert acta == 599
        assert (fecha.year, fecha.month, fecha.day) == (2025, 11, 14)
        assert respuesta.startswith("EN CONCILIACION LA ESE HUS ACEPTA")

    def test_fecha_escrita_con_letras(self):
        acta, fecha, _ = parsear_obs(
            "SE REALIZA NC SEGUN ACTA DE CONCILIACION N. 825 DEL 07 DE JULIO DE 2026, DONDE: "
            "EN CONCILIACION ESE HUS ACEPTA GLOSA POR $1.357.400"
        )
        assert acta == 825
        assert (fecha.year, fecha.month, fecha.day) == (2026, 7, 7)

    def test_no_toma_una_fecha_del_cuerpo_del_argumento(self):
        """La fecha solo vale si acompaña al número de acta, no si está en el texto."""
        _, fecha, _ = parsear_obs(
            "SE REALIZA NC SEGUN ACTA DE CONCILIACION N° 862, DONDE: EN CONCILIACION "
            "ESE HUS ACEPTA LA ESTANCIA DEL DIA 29/01/2026 POR MAYOR VALOR COBRADO"
        )
        assert fecha is None

    def test_observacion_con_el_texto_repetido(self):
        """Hubo notas con la misma frase escrita dos veces seguidas."""
        frase = "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR MAYOR VALOR COBRADO EN LABORATORIO"
        _, _, respuesta = parsear_obs(f"ACTA N° 599 DE 14/11/2025, DONDE: {frase} {frase}")
        assert respuesta.count("EN CONCILIACION") == 1

    def test_sin_acta_no_revienta(self):
        acta, fecha, _ = parsear_obs("NOTA CREDITO SIN REFERENCIA DE ACTA")
        assert acta is None and fecha is None

    def test_observacion_vacia(self):
        assert parsear_obs(None) == (None, None, "")


class TestTipoDeTramite:
    """La celda del tipo decide si la fila se rehace; TRAMITE nunca se toca."""

    @staticmethod
    def _es_acta(valor):
        from tools.completar_tramite_glosas_aceptadas import normalizar

        return normalizar(valor).startswith("ACTA")

    def test_acta_simple(self):
        assert self._es_acta("ACTA")
        assert self._es_acta("Acta")

    def test_acta_con_el_nombre_del_gestor_pegado(self):
        # Agosto trajo una fila escrita así.
        assert self._es_acta("ACTA- ALBA")

    def test_tramite_nunca_entra(self):
        assert not self._es_acta("TRAMITE")
        assert not self._es_acta("Tramite")


class TestEncabezadosDeCadaMes:
    """El consolidado cambia de forma cada mes; las columnas se hallan por nombre."""

    # Fila 5 de la hoja «BD A TRABAJAR SEPT 2026», tal cual vino.
    SEPTIEMBRE = [
        "NO NOTA", "FECHA NOTA", "FACTURA", "NATURALEZA", "NIT", "ENTIDAD",
        "OBSREV NOTA", "VLR NOTA", "REGIMEN", "CONTRATO", "COD ENTIDAD",
        "VALOR FACTURA", "DOC", "PACIENTE", "FECHA FACTURA", "NO DE GLOSA ",
        "FECHA DE GLOSA  ", "COD GLOSA", "CONCEPTO", "OBSERV. GLOSA",
        "RESPUESTA TRAMITE GLOSA Y/O ACTA", "NO DE TRAMITE Y/O ACTA",
        "FECHA DE TRAMITE Y/O ACTA", "TIPO", "TRAMITE Y/O ACTA",
    ]  # fmt: skip

    @staticmethod
    def _libro(encabezados, fila=5):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "BD A TRABAJAR SEPT 2026"
        for col, texto in enumerate(encabezados, 1):
            ws.cell(row=fila, column=col, value=texto)
        return wb

    def test_septiembre_trae_la_observacion_con_las_letras_cambiadas(self):
        # «OBSREV NOTA»: la herramienta se detenía sin hallar la observación.
        _, fila, col = localizar_hoja_y_encabezados(self._libro(self.SEPTIEMBRE))
        assert fila == 5
        assert col["obs"] == 6  # G, la de la nota crédito
        assert col["valor"] == 7  # H, VLR NOTA
        assert col["respuesta"] == 20  # U
        assert col["num"] == 21 and col["fecha"] == 22  # V y W
        assert col["tipo_tramite"] == 24  # Y, no la V que también dice «TRAMITE Y/O ACTA»
        assert col["factura"] == 2  # C, no «VALOR FACTURA»

    def test_la_observacion_de_la_glosa_no_reemplaza_a_la_de_la_nota(self):
        # Si la de la nota no está, no se toma «OBSERV. GLOSA» en su lugar:
        # es otro texto (el de la entidad) y la respuesta saldría equivocada.
        sin_obs_nota = [h for h in self.SEPTIEMBRE if h != "OBSREV NOTA"]
        with pytest.raises(SystemExit, match="obs"):
            localizar_hoja_y_encabezados(self._libro(sin_obs_nota))


def _guardar_con_resultados(wb, ruta, resultados):
    """Guarda el libro y le pone a cada fórmula el resultado que Excel deja.

    openpyxl escribe la fórmula sin resultado (``<v />``); Excel, al guardar,
    escribe los dos. `resultados` es {indice_de_hoja: {"F3": 293792}}.
    """
    wb.save(ruta)
    with zipfile.ZipFile(ruta) as z:
        partes = {n: z.read(n) for n in z.namelist()}
    for indice, celdas in resultados.items():
        nombre = f"xl/worksheets/sheet{indice + 1}.xml"
        xml = partes[nombre].decode("utf-8")
        for ref, valor in celdas.items():
            # openpyxl deja la celda vacía como «<v />» o, con lxml instalado,
            # como «<v></v>» (09-10-2026: en el contenedor salía la segunda).
            xml, n = re.subn(
                rf'(<c r="{ref}"[^>]*>\s*<f>[^<]*</f>)\s*(?:<v\s*/>|<v>\s*</v>)',
                rf"\g<1><v>{valor}</v>",
                xml,
            )
            assert n == 1, f"no se halló la fórmula de {ref}"
        partes[nombre] = xml.encode("utf-8")
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, datos in partes.items():
            z.writestr(nombre, datos)


def _circularizacion(filas, gestores=()):
    """Libro con GENERAL (encabezados en la fila 2, datos desde la 3) y
    CONCILIACIONES REALIZADAS (gestor en K, acta en M), como el real."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "GENERAL"
    ws.append([])
    ws.append(["N", "NUMERO FACTURA", "VALOR FACTURA", "ENTIDAD", "VALOR GLOSA A CONCILIAR",
               "VALOR ACEPTADO POR IPS ESE HUS", "VALOR LEVANTADO", "", "", "", "",
               "N° ACTA", "FECHA DE FIRMA ACTAS", "CONCEPTO CONCILIACIÓN"])  # fmt: skip
    for n, (factura, glosa, aceptado, acta, fecha, concepto) in enumerate(filas, 1):
        ws.append([n, factura, 0, "X", glosa, aceptado, 0, 0, None, 0, None, acta, fecha, concepto])
    wc = wb.create_sheet("CONCILIACIONES REALIZADAS")
    wc.append(["CONCILIACIONES DE GLOSAS REALIZADAS"])
    wc.append(["ITEM"] + [""] * 9 + ["GESTOR DE GLOSAS", "AUDITOR", "N° ACTA"])
    for acta, gestor in gestores:
        wc.append([1] + [""] * 9 + [gestor, "", acta])
    return wb


class TestFormulasDeLaCircularizacion:
    """El acta 869 trae el VALOR ACEPTADO como fórmula (=E9917)."""

    FILAS = [
        ("HUS0000486894", 293792, "=E9917", 869, datetime(2026, 9, 9), "EN CONCILIACION ..."),
    ]

    def test_se_lee_el_resultado_y_no_el_texto_de_la_formula(self, tmp_path):
        # Leído como texto, «=E9917» daba $9.917; lo que Excel muestra es $293.792.
        ruta = tmp_path / "circ.xlsx"
        _guardar_con_resultados(_circularizacion(self.FILAS), ruta, {0: {"F3": 293792}})
        renglon = cargar_general(ruta)["HUS0000486894"][0]
        assert renglon["val"] == 293792

    def test_formula_sin_resultado_guardado_detiene_la_corrida(self, tmp_path):
        # Un archivo armado por un programa y nunca abierto en Excel no trae el
        # resultado: leerlo como cero haría pasar la glosa por «levantada».
        ruta = tmp_path / "circ.xlsx"
        _circularizacion(self.FILAS).save(ruta)
        with pytest.raises(SystemExit, match="Excel"):
            cargar_general(ruta)


def _general(factura, renglones):
    return {
        factura: [
            {"val": v, "acta": acta, "fecha": datetime(2026, 6, 1), "concepto": c}
            for v, acta, c in renglones
        ]
    }


class TestSaneamiento:
    """Septiembre: 40 notas del Departamento de Santander acreditan menos que el
    acta y la propia nota dice que la diferencia va como saneamiento."""

    CONCEPTO = (
        "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR $1.081.800 CORRESPONDIENTE A:"
        "  AJUSTE DE ESTANCIA UNIPERSONAL FACTURADA POR ESTANCIA EN HABITACION 4 CAMAS"
    )
    OBS = (
        "GLOSA VIG ANTERIOR | Médico | SE REALIZA NC SEGÚN ACTA  847 DE 01/06/2026 CON "
        "SECRETARÍA DE SALUD DE SANTANDER, DONDE: EN CONCILIACION ESE HUS ACEPTA GLOSA "
        "TOTAL POR $1.081.800 CORRESPONDIENTE A:  AJUSTE DE ESTANCIA UNIPERSONAL. "
        "(SE ACREDITA $540.900 LA DIFERENCIA ESTÁ APLICADA COMO SANEAMIENTO)_x000D_\n"
    )

    def _resolver(self, valor, obs):
        general = _general("HUS0000289616", [(1081800, 847, self.CONCEPTO)])
        return resolver_fila("HUS0000289616", valor, obs, 847, general)

    def test_la_novedad_dice_que_la_diferencia_es_saneamiento(self):
        respuesta, acta, _, novedad, _ = self._resolver(540900, self.OBS)
        assert respuesta == self.CONCEPTO and acta == 847
        assert "$1.081.800" in novedad and "$540.900" in novedad
        assert "saneamiento" in novedad
        # Ya no se dice que «ningún grupo de renglones da el valor»: la
        # diferencia está explicada en la nota.
        assert "ningun grupo" not in novedad

    def test_sin_la_frase_sigue_siendo_una_diferencia_sin_explicar(self):
        obs = self.OBS.replace(
            "(SE ACREDITA $540.900 LA DIFERENCIA ESTÁ APLICADA COMO SANEAMIENTO)", ""
        )
        _, _, _, novedad, _ = self._resolver(540900, obs)
        assert "saneamiento" not in novedad
        assert "ningun grupo" in novedad

    def test_si_la_cifra_de_la_frase_no_es_la_de_la_nota_no_se_da_por_explicada(self):
        obs = self.OBS.replace("$540.900 LA", "$540.000 LA")
        _, _, _, novedad, _ = self._resolver(540900, obs)
        assert "esta aplicada como saneamiento" not in novedad


class TestCifrasDelTextoDelActa:
    """La cifra que anuncia el texto se compara con el valor del renglón."""

    def _notas(self, factura, valor, concepto):
        general = _general(factura, [(valor, 867, concepto)])
        return resolver_fila(factura, valor, "", 867, general)[4]

    def test_varias_partidas_aceptadas_que_suman_el_valor(self):
        # HUS0000534332, acta 867: $12.600 + $49.770 + $501.225 = $563.595.
        concepto = (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR VALOR $12.600, CORRESPONDIENTE A: "
            "SOBREFACTURACION EN MEDICAMENTOS. //EN CONCILIACIÓN, ESE HUS ACEPTA GLOSA PARCIAL "
            "POR VALOR DE $49.770, CORRESPONDIENTE A LA DIFERENCIA EN EL COBRO DE MVC. "
            "//EN CONCILIACIÓN, ESE HUS ACEPTA GLOSA PARCIAL POR VALOR DE $501.225, "
            "CORRESPONDIENTE A LA DIFERENCIA EN EL COBRO DE MVC. EPS SALUD MIA LEVANTA LA DIFERENCIA."
        )
        assert not [n for n in self._notas("HUS0000534332", 563595, concepto) if "descuadrado" in n]

    def test_la_primera_cifra_es_una_nota_anterior(self):
        # HUS0000535170, acta 867: los $857.830 son de la glosa inicial (otra nota).
        concepto = (
            "ESE HUS ACEPTO EN GLOSA INICIAL VALOR TOTAL $857.830 SEGÚN NOTA CREDITO: 273598 "
            "DEL 13/08/2026\n\nEN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR VALOR $73.892, "
            "CORRESPONDIENTE A: SOBREFACTURACION EN MEDICAMENTOS."
        )
        assert not [n for n in self._notas("HUS0000535170", 73892, concepto) if "descuadrado" in n]

    def test_un_error_de_digitacion_real_se_sigue_avisando(self):
        # HUS0000296441, acta 846: el texto dice $2.236.600 y el renglón vale
        # $2.238.600 (el desglose $243.400 + $1.995.200 confirma el valor).
        concepto = (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR VALOR $2.236.600, CORRESPONDIENTE A: "
            "$243.400 POR MVC EN AYUDAS DIAGNOSTICAS. $1.995.200, CORRESPONDIENTE A SOBREFATURACIÓN."
        )
        notas = self._notas("HUS0000296441", 2238600, concepto)
        assert [n for n in notas if "$2.236.600" in n and "$2.238.600" in n]


class TestCorridaCompletaDeSeptiembre:
    """De punta a punta, con la forma real del consolidado de septiembre."""

    def _correr(self, tmp_path, monkeypatch, fila_bd, renglones, gestores):
        bd = openpyxl.Workbook()
        ws = bd.active
        ws.title = "BD A TRABAJAR SEPT 2026"
        ws.cell(row=3, column=1, value="GLOSAS ACEPTADAS SEPT  2026")
        for col, texto in enumerate(TestEncabezadosDeCadaMes.SEPTIEMBRE, 1):
            ws.cell(row=5, column=col, value=texto)
        for col, valor in fila_bd.items():
            ws[f"{col}6"] = valor
        ws["G7"] = "Total general"
        ws["H7"] = "=SUM(H6:H6)"
        bd.save(tmp_path / "bd.xlsx")
        _circularizacion(renglones, gestores).save(tmp_path / "circ.xlsx")
        salida, reporte = tmp_path / "salida.xlsx", tmp_path / "reporte.csv"
        argv = [
            "x",
            str(tmp_path / "bd.xlsx"),
            str(tmp_path / "circ.xlsx"),
            str(salida),
            str(reporte),
        ]
        monkeypatch.setattr(sys, "argv", argv)
        herramienta.main()
        hoja = openpyxl.load_workbook(salida).worksheets[0]
        with open(reporte, encoding="utf-8-sig") as f:
            notas = [r["nota"] for r in csv.DictReader(f)]
        return hoja, notas

    FILA = {
        "C": "HUS0000289616",
        "G": TestSaneamiento.OBS,
        "H": 540900,
        "U": " ",  # así vino: un espacio, que no cuenta como respuesta
        "V": "ACTA No  847",
        "W": datetime(2026, 6, 1),
        "Y": "ACTA",
    }

    def test_llena_la_respuesta_y_pone_el_gestor_al_lado(self, tmp_path, monkeypatch):
        renglones = [
            ("HUS0000289616", 1081800, 1081800, 847, datetime(2026, 6, 1), TestSaneamiento.CONCEPTO)
        ]
        hoja, notas = self._correr(
            tmp_path, monkeypatch, self.FILA, renglones, [(847, "IRMA JANETH RIOS")]
        )
        assert hoja["U5"].value == "RESPUESTA TRAMITE GLOSA Y/O ACTA"
        assert hoja["U6"].value == TestSaneamiento.CONCEPTO
        assert hoja["V5"].value == "GESTOR DEL ACTA" and hoja["V6"].value == "IRMA JANETH RIOS"
        assert hoja["W6"].value == "ACTA No  847"  # el número del auditor no se pisa
        assert "saneamiento" in hoja["AA6"].value
        assert hoja["H7"].value == "=SUM(H6:H6)"  # la fila de totales queda igual
        assert not [n for n in notas if "fecha" in n or "gestor" in n]

    def test_avisa_la_fecha_que_no_cuadra_y_el_acta_sin_gestor(self, tmp_path, monkeypatch):
        # Acta 800 de COMFAORIENTE: la fila dice 26/05 y la circularización
        # 01/06, y el acta no está en CONCILIACIONES REALIZADAS.
        fila = dict(self.FILA, V="ACTA No  800", W=datetime(2026, 5, 26))
        renglones = [
            ("HUS0000289616", 1081800, 1081800, 800, datetime(2026, 6, 1), TestSaneamiento.CONCEPTO)
        ]
        hoja, notas = self._correr(tmp_path, monkeypatch, fila, renglones, [(801, "OTRO GESTOR")])
        # Sin ningún gestor no se inserta la columna: la fecha se busca por su
        # encabezado, y no se cambia.
        col_fecha = next(c.column_letter for c in hoja[5] if c.value == "FECHA DE TRAMITE Y/O ACTA")
        assert hoja[f"{col_fecha}6"].value == datetime(2026, 5, 26)
        assert [n for n in notas if "26/05/2026" in n and "01/06/2026" in n]
        assert [n for n in notas if "800" in n and "CONCILIACIONES REALIZADAS" in n]


# --- Octubre de 2026: el formato oficial GFI-CAR-FO-18 -----------------------
#
# Yesid, 19-11-2026: «hacer el mismo trabajo que hemos echo con las
# aceptaciones del acta por item y todo lo demas», ahora sobre el
# GFI-CAR-FO-18. Trae el encabezado en dos renglones (6 y 7), no tiene columna
# de tipo y la fila de trámite lleva el consecutivo de DGH en «Nº TRAMITE Y/O
# ACTA». Las facturas de estas pruebas son inventadas.

# Fila 6 del formato real, de la B a la AY (la T trae el título combinado de T a W).
FO18_ARRIBA = {
    "B": "CONTRATISTA RESPONSABLE ACEPTACION", "C": "FACTURA", "D": "HISTORIA CLÍNICA",
    "E": "PACIENTE", "F": "ENTIDAD", "G": "NIT", "H": "FECHA FACTURA ", "I": "CONTRATO",
    "J": "CODIGO ENTIDAD", "K": "REGIMEN", "L": "VALOR FACTURA", "M": "Nº GLOSA INICIAL",
    "N": "FECHA GLOSA ", "O": "VALOR CONCEPTO GLOSA NOTA", "P": "NOTA  DEBITO",
    "Q": "VALOR  ACEPTADO POR NOTA CREDITO", "R": "Nº TRAMITE Y/O ACTA",
    "S": "FECHA TRAMITE Y/O ACTA",
    "T": "EL CONCEPTO Y CODIGO DE OBJECION DEBE SER INDIVIDUAL POR CADA GLOSA",
    "X": "OBSERVACION DE LA NOTA", "Y": "NO. NOTA CREDITO", "Z": "FECHA NOTA CREDITO ",
    "AA": "VALOR A REFACTURAR", "AB": "TIPO DE GLOSA (TECNICO / MEDICO)",
    "AC": "RESPONSABLE DE LA REVISION Y ANALISIS ", "AF": "VALOR FACTURA",
    "AP": "ESTADO DEL ANALISIS", "AQ": "RESPUESTA CENTRO DE COSTOS",
    "AY": "FECHA COMUNICACIÓN",
}  # fmt: skip
FO18_ABAJO = {
    "T": "CODIGO GLOSA INICIAL",
    "U": "CONCEPTO GLOSA INICIAL ",
    "V": "MOTIVO GLOSA  INICIAL",
    "W": "RESPUESTA A LA GLOSA INICIAL Y/O ACTA",
}

# El concepto real del acta 904: el renglón acepta $352.738 y en la línea de
# abajo ratifica $96.838, que la nota no acredita.
CONCEPTO_904 = (
    "EN CONCILIACION ESE HUS ACEPTA GLOSA POR $352.738 POR CONCEPTO DE AJUSTE DE ESTANCIA "
    "EN UNIDAD DE CUIDADO INTERMEDIO A HABITACION TENIENDO EN CUENTA QUE NO CUMPLE CRITERIOS "
    "SEGUN EL CONSENSO DE LA AMCI PARA ESTANCIA EN DICHA UNIDAD.\n"
    "EN CONCILIACION SE RATIFICA GLOSA POR $96.838 POR CONCEPTO DE MVC DE TARIFA EN "
    "INTERNACION EN UNIDAD SE FACTURA A TARIFA INSTITUCIONAL YA QUE NO EXISTE CONTRATO "
    "ENTRE LAS PARTES.\nEPS LEVANTA EL RESTANTE"
)


def _fo18(filas):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "FORMATO"
    ws["B3"] = "GLOSA:  VIGENCIA ACTUAL Y ANTERIOR"
    ws["B4"] = "VALORES ACEPTADOS EN NOTAS CREDITO DEL MES OCTUBRE 2026"
    for col, texto in FO18_ARRIBA.items():
        ws[f"{col}6"] = texto
        if col not in FO18_ABAJO and col != "T":
            ws.merge_cells(f"{col}6:{col}7")
    ws.merge_cells("T6:W6")
    for col, texto in FO18_ABAJO.items():
        ws[f"{col}7"] = texto
    for n, fila in enumerate(filas, 8):
        for col, valor in fila.items():
            ws[f"{col}{n}"] = valor
    return wb


class TestElFormatoGfiCarFo18:
    ACTA = {
        "B": "SINAC SC",
        "C": "HUS0000900001",
        "Q": 352738,
        "R": "NO. ACTA 904",
        "S": datetime(2026, 7, 1),
        "W": " ",  # así viene: un espacio, que no cuenta como respuesta
        "X": "GLOSA VIGENCIA ANTERIOR | ADMINISTRATIVA | SE REALIZA NC SEGÚN ACTA DE "
        "CONCILIACION N 904. DEL 1, 2 Y 3 DE JULIO DE 2026, EN LA CUAL EN CONCILIACION ESE "
        "HUS ACEPTA GLOSA POR $352.738",
    }
    TRAMITE = {
        "B": "SINAC SC",
        "C": "HUS0000900002",
        "Q": 13230,
        "R": 195911,
        "S": datetime(2026, 10, 28),
        "W": "LA E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER ACEPTA LA GLOSA",
        "X": "GLOSA VIG ACTUAL | Administrativo | Glosa inicial",
    }

    def test_halla_las_columnas_con_el_encabezado_en_dos_renglones(self):
        _, fila, col = localizar_hoja_y_encabezados(_fo18([]))
        assert fila == 7, "los datos empiezan en la 8"
        letra = {c: openpyxl.utils.get_column_letter(i + 1) for c, i in col.items()}
        assert letra == {
            "factura": "C",
            "valor": "Q",
            "num": "R",
            "fecha": "S",
            "respuesta": "W",
            "obs": "X",
        }, "sin columna de tipo, y la «FACTURA» no es la «VALOR FACTURA» ni la «NUEVA FACTURA»"

    def test_el_consecutivo_de_dgh_no_se_lee_como_acta(self):
        assert herramienta.RE_NUM_TRAMITE.fullmatch("195911")
        assert not herramienta.RE_NUM_TRAMITE.fullmatch("NO. ACTA 904")

    def _correr(self, tmp_path, monkeypatch, filas):
        _fo18(filas).save(tmp_path / "fo18.xlsx")
        renglones = [
            ("HUS0000900001", 449576, 352738, 904, datetime(2026, 7, 1), CONCEPTO_904),
            ("HUS0000900001", 50000, 0, 904, datetime(2026, 7, 1), "EPS LEVANTA GLOSA"),
        ]
        _circularizacion(renglones, [(904, "IVAN ARCINIEGAS")]).save(tmp_path / "circ.xlsx")
        salida, reporte = tmp_path / "salida.xlsx", tmp_path / "reporte.csv"
        argv = [
            "x",
            str(tmp_path / "fo18.xlsx"),
            str(tmp_path / "circ.xlsx"),
            str(salida),
            str(reporte),
        ]
        monkeypatch.setattr(sys, "argv", argv)
        herramienta.main()
        with open(reporte, encoding="utf-8-sig") as f:
            notas = list(csv.DictReader(f))
        return openpyxl.load_workbook(salida)["FORMATO"], notas

    def test_llena_la_fila_del_acta_y_deja_quieta_la_de_tramite(self, tmp_path, monkeypatch):
        hoja, _ = self._correr(tmp_path, monkeypatch, [self.ACTA, self.TRAMITE])
        assert hoja["W8"].value.startswith("EN CONCILIACION ESE HUS ACEPTA GLOSA POR $352.738")
        assert "EPS LEVANTA EL RESTANTE" in hoja["W8"].value
        assert "EPS LEVANTA GLOSA" not in hoja["W8"].value, "el renglón de valor 0 no entra"
        assert hoja["R8"].value == "NO. ACTA 904" and hoja["S8"].value == datetime(2026, 7, 1)
        assert hoja["W9"].value == self.TRAMITE["W"] and hoja["R9"].value == 195911

    def test_quita_lo_ratificado_y_lo_dice_en_la_novedad(self, tmp_path, monkeypatch):
        hoja, notas = self._correr(tmp_path, monkeypatch, [self.ACTA])
        assert "RATIFICA" not in hoja["W8"].value
        assert "Se quito de la respuesta lo ratificado" in hoja["BA8"].value
        assert "$96.838" in hoja["BA8"].value
        assert [n for n in notas if "ratificado" in n["nota"]]

    def test_el_gestor_y_la_novedad_van_al_final_sin_correr_el_formato(self, tmp_path, monkeypatch):
        hoja, _ = self._correr(tmp_path, monkeypatch, [self.ACTA])
        assert hoja["X6"].value == "OBSERVACION DE LA NOTA", "no se insertó nada en el medio"
        assert hoja["AY6"].value == "FECHA COMUNICACIÓN"
        assert hoja["AZ6"].value == "GESTOR DEL ACTA" and hoja["AZ8"].value == "IVAN ARCINIEGAS"
        assert hoja["BA6"].value == "NOVEDAD ACEPTADO VS NOTA CREDITO"
        assert {"AZ6:AZ7", "BA6:BA7"} <= {str(m) for m in hoja.merged_cells.ranges}

    def test_la_fila_de_tramite_con_la_respuesta_vacia_no_se_trabaja(self, tmp_path, monkeypatch):
        vacia = dict(self.TRAMITE, W=None)
        hoja, notas = self._correr(tmp_path, monkeypatch, [vacia])
        assert hoja["W8"].value is None and hoja["R8"].value == 195911
        assert [n for n in notas if "TRAMITE con la respuesta vacia" in n["nota"]]

    def test_se_puede_correr_otra_vez_sobre_el_archivo_ya_diligenciado(self, tmp_path, monkeypatch):
        """La segunda corrida reutiliza las dos columnas: no agrega otras dos."""
        hoja, _ = self._correr(tmp_path, monkeypatch, [self.ACTA])
        argv = ["x", str(tmp_path / "salida.xlsx"), str(tmp_path / "circ.xlsx"),
                str(tmp_path / "otra.xlsx"), "--rehacer"]  # fmt: skip
        monkeypatch.setattr(sys, "argv", argv)
        herramienta.main()
        otra = openpyxl.load_workbook(tmp_path / "otra.xlsx")["FORMATO"]
        assert otra["AZ6"].value == "GESTOR DEL ACTA" and otra["BA6"].value.startswith("NOVEDAD")
        assert otra["BB6"].value is None and otra["BC6"].value is None
        assert otra["W8"].value == hoja["W8"].value


class TestLoRatificadoDentroDeUnRenglonAceptado:
    def test_se_quita_solo_la_linea_que_ratifica(self):
        limpio, quitadas = herramienta.sin_lo_ratificado(CONCEPTO_904)
        assert len(quitadas) == 1 and quitadas[0].startswith("EN CONCILIACION SE RATIFICA")
        assert limpio.startswith("EN CONCILIACION ESE HUS ACEPTA") and limpio.endswith(
            "EPS LEVANTA EL RESTANTE"
        )

    def test_la_forma_de_septiembre_tambien(self):
        texto = (
            "ESE HUS ACEPTA GLOSA POR $120.000 POR TARIFA.\nESE HUS RATIFICA GLOSA POR $704.700."
        )
        limpio, quitadas = herramienta.sin_lo_ratificado(texto)
        assert limpio == "ESE HUS ACEPTA GLOSA POR $120.000 POR TARIFA." and len(quitadas) == 1

    def test_si_la_misma_linea_acepta_no_se_toca(self):
        texto = "SE RATIFICA LA GLOSA DE $10.000 Y ESE HUS ACEPTA $5.000"
        assert herramienta.sin_lo_ratificado(texto) == (texto, [])

    def test_sin_aceptacion_no_se_quita_nada(self):
        texto = "EN CONCILIACION SE RATIFICA GLOSA POR $96.838"
        assert herramienta.sin_lo_ratificado(texto) == (texto, [])


class TestLaHojaOcultaNoSeLlena:
    """Oct-2026 (_1): el área dejó oculta la hoja vieja «FORMATO» (139 filas) y
    trabajó en «FORMATO (2)» (267 filas por ítem), visible y activa. En el
    orden del libro la oculta va primero, y la herramienta la llenaba a ella."""

    def _libro(self):
        wb = _fo18([TestElFormatoGfiCarFo18.ACTA])
        vieja = wb["FORMATO"]
        nueva = wb.copy_worksheet(vieja)
        nueva.title = "FORMATO (2)"
        vieja.sheet_state = "hidden"
        wb.active = wb.index(nueva)
        return wb

    def test_las_visibles_van_primero_con_la_activa_adelante(self):
        wb = self._libro()
        assert [ws.title for ws in herramienta.hojas_en_orden(wb)] == ["FORMATO (2)", "FORMATO"]
        ws, _, _ = localizar_hoja_y_encabezados(wb)
        assert ws.title == "FORMATO (2)"

    def _correr(self, tmp_path, monkeypatch, *extra):
        self._libro().save(tmp_path / "fo18.xlsx")
        renglones = [("HUS0000900001", 449576, 352738, 904, datetime(2026, 7, 1), CONCEPTO_904)]
        _circularizacion(renglones, [(904, "IVAN ARCINIEGAS")]).save(tmp_path / "circ.xlsx")
        salida = tmp_path / "salida.xlsx"
        argv = ["x", str(tmp_path / "fo18.xlsx"), str(tmp_path / "circ.xlsx"), str(salida), *extra]
        monkeypatch.setattr(sys, "argv", argv)
        herramienta.main()
        return openpyxl.load_workbook(salida)

    def test_se_llena_la_visible_y_la_oculta_queda_igual(self, tmp_path, monkeypatch):
        wb = self._correr(tmp_path, monkeypatch)
        assert wb["FORMATO (2)"]["W8"].value.startswith("EN CONCILIACION ESE HUS ACEPTA")
        assert wb["FORMATO"]["W8"].value == " "
        assert wb["FORMATO"].sheet_state == "hidden"

    def test_con_hoja_se_trabaja_la_que_se_pide(self, tmp_path, monkeypatch):
        wb = self._correr(tmp_path, monkeypatch, "--hoja=FORMATO")
        assert wb["FORMATO"]["W8"].value.startswith("EN CONCILIACION ESE HUS ACEPTA")
        assert wb["FORMATO (2)"]["W8"].value == " "

    def test_una_hoja_que_no_existe_se_dice_claro(self):
        with pytest.raises(SystemExit, match="no tiene la hoja"):
            localizar_hoja_y_encabezados(self._libro(), "FORMATO (3)")
