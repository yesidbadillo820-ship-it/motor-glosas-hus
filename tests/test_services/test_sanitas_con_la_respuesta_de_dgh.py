"""SANITAS con la respuesta de DGH (17-12-2026, HUS0000581265).

El 900006037.xlsx de SANITAS de ese día traía 17 renglones de la HUS581265, que no se
contestó en el motor sino en Dinámica Gerencial (trámite 198582, confirmado el
04-12-2026). Yesid mandó el reporte del trámite: «esta es la respuesta que debe llevar
esa factura». Lo que tenía ese caso, y se prueba aquí con datos inventados:

1. DGH junta renglones: cuatro glucometrías de $ 2.350 en dos conceptos de $ 4.700, con
   el servicio escrito al revés («GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA»);
2. una radiografía que SANITAS glosó en $ 127.100 y DGH tiene en $ 127.700: se llena con
   lo glosado y queda la nota;
3. una toracostomía que SANITAS glosó con SO2103 y DGH registró con SO0801: el servicio
   y el valor son únicos, se llena y queda la nota;
4. el texto de DGH trae «_x000d_» al final: no pasa al Excel.

Y lo que no se hace: adivinar entre respuestas distintas, repartir lo aceptado, pisar
lo que ya estaba escrito o tocar otra factura.
"""

from __future__ import annotations

import io

import pytest
from openpyxl import Workbook

from app.services import sanitas_con_la_respuesta_de_dgh as dgh
from app.services import sanitas_desde_la_bandeja as sn
from tests.test_services import test_sanitas_desde_la_bandeja as _sanitas
from tools import llenar_excel_sanitas_con_dgh as herramienta

# Las 29 columnas del reporte CRRPTRAMITEOBJECION, como las exporta DGH.
COLUMNAS_DGH = [
    "RecepcionObjecion.Referencia",
    "RecepcionObjecion.FacturaCartera.PlanBeneficio.CodigoNombrePlanBeneficios",
    "RecepcionObjecion.FacturaCartera.PlanBeneficio.CodigoNombreContrato",
    "RecepcionObjecion.FechaDocumento", "RecepcionObjecion.Consecutivo",
    "RecepcionObjecion.FechaObjecion", "RecepcionObjecion.FacturaCartera.Tercero.NombreCompletoAN",
    "RecepcionObjecion.FacturaCartera.Tercero.Documento", "RecepcionObjecion.FacturaCartera.Fecha",
    "RecepcionObjecion.FacturaCartera.Valor", "EstadoActual", "Observaciones", "Consecutivo",
    "FechaDocumento", "RecepcionObjecion.FacturaCartera.Factura",
    "RecepcionObjecion.EstadoCxCObjecion", "RecepcionObjecion.TipoObjecionTramite",
    "UsuarioConfirmacion.Nombre", "UsuarioCreacion.Nombre", "TotalTramiteLetras",
    "ListadoConceptos.DetalleRecepcionObjecion.ConceptoObjecion.Codigo",
    "ListadoConceptos.DetalleRecepcionObjecion.ConceptoObjecion.Nombre",
    "ListadoConceptos.ConceptoObjecion.Codigo", "ListadoConceptos.ConceptoObjecion.Nombre",
    "ListadoConceptos.DetalleRecepcionObjecion.ServicioProductoFactura.Descripcion",
    "ListadoConceptos.DetalleRecepcionObjecion.ValorObjecion", "ListadoConceptos.ValorAceptado",
    "ListadoConceptos.DetalleRecepcionObjecion.ServicioProductoFactura.CentroCosto.CodigoNombreCentro",
    "ListadoConceptos.Observaciones",
]  # fmt: skip

LA_DE_DGH = "HUS0000990302"
LA_DEL_MOTOR = "HUS990301"
TEXTO_SO = (
    "ESE HUS NO ACEPTA GLOSA POR AYUDAS DIAGNOSTICAS Y PROCEDIMIENTO QX, SE ADJUNTA EL SOPORTE."
)
TEXTO_CL = "ESE HUS NO ACEPTA GLOSA POR TOMOGRAFIA, AYUDA DIAGNOSTICA PERTINENTE AL INGRESO."
TEXTO_CO = "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE GLOSA INJUSTIFICADA, SERVICIO DEL PBS CON CARGO A LA UPC."

# Los renglones de SANITAS de la factura contestada en DGH: (general, específico,
# aplicación, servicio, valor). Como los 17 de la HUS581265, en pequeño.
DE_SANITAS = [
    ("CL", "08", None, "TOMOGRAFIA COMPUTADA DE TORAX", 1016100),
    ("SO", "08", None, "RADIOGRAFIA DE HUMERO", 127100),
    ("CO", "23", "01", "GLUCOSA SEMIAUTOMATIZADA [GLUCOMETRIA]", 2350),
    ("CO", "23", "01", "GLUCOSA SEMIAUTOMATIZADA [GLUCOMETRIA]", 2350),
    ("CO", "23", "01", "GLUCOSA SEMIAUTOMATIZADA [GLUCOMETRIA]", 2350),
    ("CO", "23", "01", "GLUCOSA SEMIAUTOMATIZADA [GLUCOMETRIA]", 2350),
    ("SO", "21", "03", "TORACOSTOMIA CERRADA PARA DRENAJE", 944800),
]
# Los conceptos del trámite: (código, respuesta, servicio, valor, aceptado, texto).
DE_DGH = [
    ("CL0801", "RE9901", "TOMOGRAFIA COMPUTADA DE TORAX", 1016100, 0, TEXTO_CL + " "),
    ("SO0801", "RE9901", "RADIOGRAFIA DE HUMERO", 127700, 0, TEXTO_SO),
    ("CO2301", "RE9602", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA ", 4700, 0, TEXTO_CO + "_x000d_\n"),
    ("CO2301", "RE9602", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA ", 4700, 0, TEXTO_CO + "_x000d_\n"),
    ("SO0801", "RE9901", "TORACOSTOMIA CERRADA PARA DRENAJE", 944800, 0, TEXTO_SO),
]


def _excel(renglones=DE_SANITAS, *, factura="HUS990302", otra=True, ya=None) -> bytes:
    """El Excel de SANITAS: los renglones de la factura contestada en DGH y, si `otra`,
    los tres de la que se contesta en el motor."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Glosa"
    ws.append(_sanitas.COLUMNAS)
    filas = []
    if otra:
        for n, (servicio, valor) in enumerate(_sanitas.RENGLONES, start=1):
            filas.append((LA_DEL_MOTOR, 7000 + n, "SO", "36", None, servicio, valor))
    for n, (general, especifico, aplicacion, servicio, valor) in enumerate(renglones, start=1):
        filas.append((factura, 8000 + n, general, especifico, aplicacion, servicio, valor))
    for n, (fac, id_glosa, general, especifico, aplicacion, servicio, valor) in enumerate(filas):
        fila = {c: None for c in _sanitas.COLUMNAS}
        fila.update(
            {
                "NUMERO DE FACTURA": fac,
                "ID GLOSA": id_glosa,
                "CODIGO CONCEPTO GENERAL": general,
                "CODIGO CONCEPTO ESPECIFICO": especifico,
                "CODIGO CONCEPTO APLICACION": aplicacion,
                "VALOR GLOSADO GLOSA": str(int(valor)),
                "NOMBRE AFILIADO": "PACIENTE DE PRUEBA",
                "NOMBRE PROCEDIMIENTO": servicio,
                "OBSERVACIONES": "SEOBJETA" + servicio.replace(" ", ""),
            }
        )
        fila.update((ya or {}).get(id_glosa, {}))
        ws.append([fila[c] for c in _sanitas.COLUMNAS])
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


def _tramite(conceptos=DE_DGH, *, factura=LA_DE_DGH, estado="Confirmado") -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "CRRPTRAMITEOBJECION"
    ws.append(COLUMNAS_DGH)
    for codigo, respuesta, servicio, valor, aceptado, texto in conceptos:
        fila = {c: None for c in COLUMNAS_DGH}
        fila.update(
            {
                "EstadoActual": estado,
                "Consecutivo": 990582,
                "RecepcionObjecion.FacturaCartera.Factura": factura,
                "ListadoConceptos.DetalleRecepcionObjecion.ConceptoObjecion.Codigo": codigo,
                "ListadoConceptos.ConceptoObjecion.Codigo": respuesta,
                "ListadoConceptos.DetalleRecepcionObjecion.ServicioProductoFactura.Descripcion": servicio,
                "ListadoConceptos.DetalleRecepcionObjecion.ValorObjecion": valor,
                "ListadoConceptos.ValorAceptado": aceptado,
                "ListadoConceptos.Observaciones": texto,
            }
        )
        ws.append([fila[c] for c in COLUMNAS_DGH])
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


def _respuestas(contenido: bytes) -> dict:
    """{ID GLOSA: (ACEPTA, NO_ACEPTA, OBSERVACIONES_RESPUESTA_GLOSA)}."""
    ws, col = _sanitas._hoja(contenido)
    return {
        fila[col["ID GLOSA"]].value: (
            fila[col["ACEPTA"]].value,
            fila[col["NO_ACEPTA"]].value,
            fila[col["OBSERVACIONES_RESPUESTA_GLOSA"]].value,
        )
        for fila in ws.iter_rows(min_row=2)
    }


# ═══════════════════════════════════════════════════════════════════════
#  1 · El caso de la HUS581265
# ═══════════════════════════════════════════════════════════════════════


def test_llena_la_factura_contestada_en_dgh_como_el_caso_real():
    original = _excel()
    r = dgh.llenar(original, [_tramite()])
    assert r["problemas"] == [] and r["excel"] is not None
    assert r["llenados"] == len(DE_SANITAS)
    resp = _respuestas(r["excel"])
    esperado = {
        8001: (0, 1016100, TEXTO_CL),
        8002: (0, 127100, TEXTO_SO),  # lo glosado por SANITAS, no lo de DGH
        8003: (0, 2350, TEXTO_CO),
        8004: (0, 2350, TEXTO_CO),
        8005: (0, 2350, TEXTO_CO),
        8006: (0, 2350, TEXTO_CO),
        8007: (0, 944800, TEXTO_SO),
    }
    for id_glosa, (acepta, no_acepta, texto) in esperado.items():
        assert resp[id_glosa] == (acepta, no_acepta, texto), id_glosa
        assert isinstance(resp[id_glosa][0], int) and isinstance(resp[id_glosa][1], int)
    # La factura del motor no se toca: esa la llena el envío con la Bandeja.
    for id_glosa in (7001, 7002, 7003):
        assert resp[id_glosa] == (None, None, None)
    (f,) = r["facturas"]
    assert (f["numero"], f["renglones"], f["llenados"], f["tramite"]) == ("990302", 7, 7, "990582")
    assert (f["aceptado"], f["no_aceptado"]) == (0, 1016100 + 127100 + 4 * 2350 + 944800)


def test_el_texto_va_limpio_y_en_un_renglon():
    r = dgh.llenar(_excel(), [_tramite()])
    for _, _, texto in _respuestas(r["excel"]).values():
        assert texto is None or ("_x000" not in texto.lower() and "\n" not in texto)


def test_nada_mas_cambia_en_el_excel():
    original = _excel()
    r = dgh.llenar(original, [_tramite()])
    antes, col = _sanitas._hoja(original)
    despues, _ = _sanitas._hoja(r["excel"])
    respuestas = {col[k] for k in ("ACEPTA", "NO_ACEPTA", "OBSERVACIONES_RESPUESTA_GLOSA")}
    assert antes.max_row == despues.max_row and antes.max_column == despues.max_column
    for a, b in zip(antes.iter_rows(), despues.iter_rows()):
        for i, (x, y) in enumerate(zip(a, b)):
            if i not in respuestas:
                assert x.value == y.value, x.coordinate


def test_lo_que_no_cuadra_queda_en_la_nota_del_renglon():
    r = dgh.llenar(_excel(), [_tramite()])
    notas = {x["id_glosa"]: x["nota"] for x in r["renglones"]}
    assert "SANITAS glosó $ 127.100" in notas["8002"] and "DGH tiene $ 127.700" in notas["8002"]
    assert "SANITAS SO2103, DGH SO0801" in notas["8007"]
    assert notas["8003"] == "" and notas["8001"] == ""  # 4 × 2.350 = 2 × 4.700
    assert any("$ 2.097.400" in a and "$ 2.098.000" in a for a in r["avisos"])


# ═══════════════════════════════════════════════════════════════════════
#  2 · Lo que no se adivina
# ═══════════════════════════════════════════════════════════════════════


def test_no_adivina_entre_respuestas_distintas_del_mismo_servicio():
    tramite = _tramite(
        [
            ("SO0801", "RE9901", "RADIOGRAFIA DE HUMERO", 100000, 0, "UNA RESPUESTA"),
            ("SO0801", "RE9502", "RADIOGRAFIA DE HUMERO", 27700, 0, "OTRA RESPUESTA"),
        ]
    )
    r = dgh.llenar(_excel([("SO", "08", None, "RADIOGRAFIA DE HUMERO", 127100)]), [tramite])
    assert r["excel"] is None and r["llenados"] == 0
    assert "respuestas distintas" in r["problemas"][0]["problema"]


def test_entre_respuestas_distintas_decide_el_valor():
    tramite = _tramite(
        [
            ("SO0801", "RE9901", "RADIOGRAFIA DE HUMERO", 127100, 0, "LA DE ESTE"),
            ("SO0801", "RE9502", "RADIOGRAFIA DE HUMERO", 27700, 0, "LA DEL OTRO"),
        ]
    )
    r = dgh.llenar(_excel([("SO", "08", None, "RADIOGRAFIA DE HUMERO", 127100)]), [tramite])
    assert _respuestas(r["excel"])[8001] == (0, 127100, "LA DE ESTE")


def test_lo_aceptado_de_un_concepto_que_junta_renglones_no_se_reparte():
    glucometrias = [("CO", "23", "01", "GLUCOSA SEMIAUTOMATIZADA [GLUCOMETRIA]", 2350)] * 2
    parte = _tramite(
        [("CO2301", "RE9602", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", 4700, 2000, "X")]
    )
    r = dgh.llenar(_excel(glucometrias), [parte])
    assert r["excel"] is None
    assert all("no se sabe cuánto" in p["problema"] for p in r["problemas"])
    # Si DGH aceptó todo el concepto, cada renglón acepta lo suyo.
    todo = _tramite([("CO2301", "RE9702", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", 4700, 4700, "Y")])
    resp = _respuestas(dgh.llenar(_excel(glucometrias), [todo])["excel"])
    assert resp[8001] == (2350, 0, "Y") and resp[8002] == (2350, 0, "Y")


def test_lo_aceptado_de_un_concepto_de_un_solo_renglon_si_se_pone():
    tramite = _tramite([("SO0801", "RE9702", "RADIOGRAFIA DE HUMERO", 127100, 27100, "PARTE")])
    r = dgh.llenar(_excel([("SO", "08", None, "RADIOGRAFIA DE HUMERO", 127100)]), [tramite])
    assert _respuestas(r["excel"])[8001] == (27100, 100000, "PARTE")


def test_sin_el_servicio_cruza_por_codigo_y_valor_y_lo_dice():
    tramite = _tramite([("SO0801", "RE9901", "RX HUMERO DOS PROYECCIONES", 127100, 0, "TEXTO")])
    r = dgh.llenar(_excel([("SO", "08", None, "RADIOGRAFIA DE HUMERO", 127100)]), [tramite])
    assert _respuestas(r["excel"])[8001] == (0, 127100, "TEXTO")
    assert "el servicio no coincide" in r["renglones"][0]["nota"]


def test_un_renglon_que_no_esta_en_dgh_frena_todo_el_excel():
    renglones = [*DE_SANITAS, ("FA", "01", None, "CONSULTA DE URGENCIAS", 50000)]
    r = dgh.llenar(_excel(renglones), [_tramite()])
    assert r["excel"] is None and r["llenados"] == 0
    (problema,) = r["problemas"]
    assert problema["id_glosa"] == "8008" and "no está en el trámite de DGH" in problema["problema"]


# ═══════════════════════════════════════════════════════════════════════
#  3 · Lo que no se toca
# ═══════════════════════════════════════════════════════════════════════


def test_no_pisa_lo_que_ya_estaba_escrito():
    ya = {8002: {"ACEPTA": 0, "NO_ACEPTA": 127100, "OBSERVACIONES_RESPUESTA_GLOSA": "A MANO"}}
    r = dgh.llenar(_excel(ya=ya), [_tramite()])
    assert _respuestas(r["excel"])[8002] == (0, 127100, "A MANO")
    assert r["facturas"][0]["ya_traian_respuesta"] == 1 and r["llenados"] == 6


def test_el_tramite_de_una_factura_que_no_esta_en_el_excel_no_toca_nada():
    r = dgh.llenar(_excel(), [_tramite(factura="HUS0000990999")])
    assert r["excel"] is None and r["facturas"] == []
    assert any("990999" in a and "no tiene renglones" in a for a in r["avisos"])


def test_el_tramite_sin_confirmar_se_avisa():
    r = dgh.llenar(_excel(), [_tramite(estado="Elaboración")])
    assert r["excel"] is not None
    assert any("«Elaboración»" in a for a in r["avisos"])


def test_lo_que_no_es_el_reporte_del_tramite():
    with pytest.raises(dgh.TramiteMalo, match="CRRPTRAMITEOBJECION"):
        dgh.llenar(_excel(), [_excel()])  # el Excel de SANITAS no es el trámite
    with pytest.raises(dgh.TramiteMalo, match="no se pudo abrir"):
        dgh.leer_el_tramite(b"esto no es un Excel")
    with pytest.raises(dgh.TramiteMalo, match="ningún concepto"):
        dgh.leer_el_tramite(_tramite([]))
    with pytest.raises(sn.ExcelMalo):
        dgh.llenar(_tramite(), [_tramite()])  # el trámite no es el Excel de SANITAS


# ═══════════════════════════════════════════════════════════════════════
#  4 · La herramienta de consola
# ═══════════════════════════════════════════════════════════════════════


def test_la_herramienta_guarda_aparte_y_no_muestra_al_paciente(tmp_path, capsys):
    excel = tmp_path / "900006037.xlsx"
    excel.write_bytes(_excel())
    tramite = tmp_path / "HUS0000990302.xlsx"
    tramite.write_bytes(_tramite())
    assert herramienta.main(["--excel", str(excel), "--dgh", str(tramite)]) == 0
    salida = capsys.readouterr().out
    lleno = tmp_path / "LLENO_CON_DGH" / "900006037.xlsx"
    assert lleno.exists() and excel.read_bytes() == _excel(), "El de SANITAS queda como vino."
    assert _respuestas(lleno.read_bytes())[8001] == (0, 1016100, TEXTO_CL)
    assert "Listo: 7 renglones llenos" in salida and "El Excel para SANITAS" in salida
    assert "PACIENTE DE PRUEBA" not in salida and "SEOBJETA" not in salida


def test_la_herramienta_no_guarda_nada_si_falta_un_renglon(tmp_path, capsys):
    excel = tmp_path / "900006037.xlsx"
    excel.write_bytes(_excel([*DE_SANITAS, ("FA", "01", None, "CONSULTA DE URGENCIAS", 50000)]))
    tramite = tmp_path / "t.xlsx"
    tramite.write_bytes(_tramite())
    assert herramienta.main(["--excel", str(excel), "--dgh", str(tramite)]) == 1
    assert not (tmp_path / "LLENO_CON_DGH").exists()
    assert "SIN LLENAR" in capsys.readouterr().out


def test_la_herramienta_con_un_archivo_que_no_sirve(tmp_path, capsys):
    excel = tmp_path / "900006037.xlsx"
    excel.write_bytes(_excel())
    assert herramienta.main(["--excel", str(excel), "--dgh", str(excel)]) == 2
    assert "No se pudo" in capsys.readouterr().out
