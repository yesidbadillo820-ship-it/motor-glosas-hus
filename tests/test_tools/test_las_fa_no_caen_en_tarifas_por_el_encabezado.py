"""Las glosas de facturación (FA) no se contestan como tarifas por el encabezado del DGH (23-11-2026).

El export del DGH antepone a lo que escribió la entidad el encabezado del
concepto. El de toda FA terminada en 01 dice «… PRESENTAN DIFERENCIAS CON LAS
CANTIDADES QUE FUERON FACTURADAS», y la regla 13 de `glosa_motor.clasificar`
buscaba «DIFERENCIA» en todo el texto. Con eso cualquier glosa de facturación
(una cantidad, un «no se realizó», un código que no corresponde) salía con la
plantilla de TARIFAS, que defiende un precio que nadie discutió.

Caso real: lote del Dispensario del 23-11-2026 (ENTREGA_GLOSAS_YESID), la
HUS0000572961, FA2301, «053103H BLOQUEO PLEJO LUMBOSACRO», $2.062.104. La
entidad pide aclarar el código porque, según ella, la historia clínica
describe un bloqueo del nervio supraescapular. Salía como tarifa, con la
cifra, y el propio control de gen_lote la marcaba como «Problemas de formato».

Lo que se prueba:
- en un código que no es TA, las palabras de tarifa se buscan en lo que
  escribió la entidad, no en el encabezado;
- la glosa que cuestiona el código facturado tiene su plantilla, que no niega
  lo que dice la historia clínica, y queda en la hoja CONFRONTAR CON LA HC;
- lo demás queda igual: la TA sigue en tarifas, la FA que sí alega tarifa
  también, la AU con su plantilla y el diagnóstico que «no guarda
  correspondencia» en pertinencia.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

RAIZ = Path(__file__).resolve().parents[2]
CARPETA = RAIZ / "tools" / "glosas_dispensario"
GEN = CARPETA / "gen_lote.py"
sys.path.insert(0, str(CARPETA))

import glosa_motor as gm  # noqa: E402
from app.services.catalogo_glosas import CODIGOS_FA  # noqa: E402

# Tal como llegó en el export del DGH (hoja «detallado» del 23-11-2026).
BLOQUEO = (
    "FA2301 FACTURACION-OTROS PROCEDIMIENTOS NO QUIRÚRGICOS - LOS CARGOS POR OTROS PROCEDIMIENTOS "
    "NO QUIRÚRGICOS QUE VIENEN RELACIONADOS O JUSTIFICADOS EN LOS SOPORTES DE COBRO PRESENTAN "
    "DIFERENCIAS CON LAS CANTIDADES QUE FUERON FACTURADAS: SE GLOSA: BLOQUEO DE PLEJO LUMBOSACRO SE "
    "SOLICITA ACLARACIÓN DEL PROCEDIMIENTO FACTURADO BAJO EL CÓDIGO 053103H BLOQUEO DE PLEXO "
    "LUMBOSACRO TODA VEZ QUE AL REVISAR LA DESCRIPCIÓN TÉCNICA REGISTRADA EN LA HISTORIA CLÍNICA SE "
    "EVIDENCIA INTERVENCIÓN EN REGIÓN ESCAPULAR DERECHA CON IDENTIFICACIÓN Y ABORDAJE DEL NERVIO "
    "SUPRAESCAPULAR MEDIANTE GUÍA ECOGRÁFICA LO CUAL NO GUARDA CORRESPONDENCIA ANATÓMICA CON EL "
    "PROCEDIMIENTO FACTURADO. SE SOLICITA ACLARAR EL PROCEDIMIENTO EFECTIVAMENTE REALIZADO Y APORTAR "
    "EL SOPORTE CLÍNICO QUE JUSTIFIQUE EL CÓDIGO COBRADO.$2062104"
)


def _encabezado_fa(code: str) -> str:
    """El encabezado que el DGH antepone a una FA terminada en 01."""
    return (
        f"{code} FACTURACION-CONCEPTO - LOS CARGOS POR ESTE CONCEPTO QUE VIENEN RELACIONADOS O "
        "JUSTIFICADOS EN LOS SOPORTES DE COBRO PRESENTAN DIFERENCIAS CON LAS CANTIDADES QUE FUERON "
        "FACTURADAS: "
    )


# Las FA de cantidades del catálogo (Res. 2284), salvo la estancia FA0101, que
# tiene su propia regla desde antes.
FA_DE_CANTIDADES = sorted(
    c for c in CODIGOS_FA if len(c) == 6 and c.endswith("01") and c != "FA0101"
)


@pytest.mark.parametrize("con_contrato", [False, True])
def test_el_bloqueo_que_pide_aclarar_el_codigo_no_va_como_tarifa(con_contrato):
    assert gm.clasificar("FA2301", BLOQUEO) == "ACLARACION_CODIGO"
    texto, tipo = gm.redactar(
        "HUS0000572961",
        "FA2301",
        "053103H",
        "BLOQUEO PLEJO LUMBOSACRO",
        2062104,
        BLOQUEO,
        con_contrato=con_contrato,
    )
    assert tipo == "ACLARACION_CODIGO"
    assert "CUESTIONA EL CÓDIGO CON QUE SE FACTURÓ EL PROCEDIMIENTO" in texto
    # Lo que dice la objeción, sin negar la historia clínica.
    assert "LA PROPIA OBJECIÓN RECONOCE QUE LA HISTORIA CLÍNICA REGISTRA LA INTERVENCIÓN" in texto
    assert (
        "ES DE DIFERENCIAS EN LAS CANTIDADES FACTURADAS, Y LA OBJECIÓN NO SEÑALA NINGUNA" in texto
    )
    assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA HISTORIA CLÍNICA" in texto
    # Nada de la plantilla de tarifas, ni del contrato.
    assert "MAYOR VALOR COBRADO" not in texto and "TARIFA INSTITUCIONAL" not in texto
    assert "440" not in texto and "[[" not in texto
    # Es FA: lleva el valor objetado (DS-08 es solo de tarifas).
    assert "($2.062.104)" in texto


@pytest.mark.parametrize("code", FA_DE_CANTIDADES)
def test_una_fa_de_cantidades_no_sale_como_tarifa_por_el_encabezado(code):
    obs = _encabezado_fa(code) + "SE FACTURAN 3 SESIONES Y SE EVIDENCIAN 2 SE GLOSA 1$45000"
    assert gm.clasificar(code, obs) != "TARIFA"


@pytest.mark.parametrize("code", FA_DE_CANTIDADES)
def test_una_fa_que_si_alega_tarifa_sigue_como_tarifa(code):
    obs = _encabezado_fa(code) + "SE GLOSA MAYOR VALOR COBRADO SE RECONOCE SEGUN SOAT UVB$45000"
    assert gm.clasificar(code, obs) == "TARIFA"


@pytest.mark.parametrize(
    "texto",
    [
        "SE FACTURAN 3 SESIONES Y SE EVIDENCIAN 2 SE GLOSA 1$45000",
        "SE GLOSA MAYOR VALOR COBRADO SE RECONOCE SEGUN SOAT UVB$45000",
    ],
)
def test_la_ta_sigue_en_tarifas(texto):
    obs = (
        "TA0801 TARIFAS-APOYO DIAGNÓSTICO - LOS CARGOS POR APOYO DIAGNÓSTICO QUE VIENEN RELACIONADOS "
        "O JUSTIFICADOS EN LOS SOPORTES DE COBRO PRESENTAN DIFERENCIAS CON LOS VALORES PACTADOS O "
        "ESTABLECIDOS POR LA NORMA.: " + texto
    )
    assert gm.clasificar("TA0801", obs) == "TARIFA"


@pytest.mark.parametrize(
    "code, obs, tipo",
    [
        # Si además dice que no se hizo, no es solo el código.
        (
            "FA2301",
            "SE SOLICITA ACLARACION DEL PROCEDIMIENTO FACTURADO YA QUE NO SE EVIDENCIA LA "
            "REALIZACION DEL PROCEDIMIENTO",
            "FACTURACION",
        ),
        # El diagnóstico que no corresponde es pertinencia.
        (
            "CL0201",
            "EL DIAGNOSTICO NO GUARDA CORRESPONDENCIA CON LA ESTANCIA FACTURADA",
            "PERTINENCIA",
        ),
        # Lo que no corresponde con la autorización es de la AU.
        (
            "AU2302",
            "EL PROCEDIMIENTO FACTURADO NO GUARDA CORRESPONDENCIA CON EL AUTORIZADO",
            "AUTORIZACION",
        ),
    ],
)
def test_lo_que_no_es_aclarar_el_codigo_queda_como_estaba(code, obs, tipo):
    assert gm.clasificar(code, obs) == tipo


def test_lo_que_dice_la_entidad_sin_el_encabezado_en_todas_las_copias():
    obs = (
        "FA2301 FACTURACION-X - PRESENTAN DIFERENCIAS CON LAS CANTIDADES: SE GLOSA UNO$100_x000D_\n"
        "FA2301 FACTURACION-X - PRESENTAN DIFERENCIAS CON LAS CANTIDADES: SE GLOSA DOS$100"
    )
    assert gm.lo_que_dice_la_entidad(obs) == "SE GLOSA UNO"
    todo = gm.todo_lo_que_dice_la_entidad(obs)
    assert "SE GLOSA UNO" in todo and "SE GLOSA DOS" in todo and "DIFERENCIAS" not in todo


def test_gen_lote_la_deja_en_confrontar_con_la_hc(tmp_path):
    cols = [
        "EstadoCxCObjecion",
        "TipoObjecionTramite",
        "FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad",
        "FacturaCartera.Factura",
        "FacturaCartera.Fecha",
        "ListadoConceptos.ConceptoObjecion.Codigo",
        "ListadoConceptos.ServicioProductoFactura.Codigo",
        "ListadoConceptos.ServicioProductoFactura.Descripcion",
        "ListadoConceptos.ValorObjecion",
        "ValorObjecion",
        "ListadoConceptos.Observaciones",
    ]
    fila = [
        "Glosa_Inicial",
        "Administrativo",
        "DISPENSARIO MEDICO BUCARAMANGA MEBUG",
        "HUS0000572961",
        "2026-10-07",
        "FA2301",
        "053103H",
        "BLOQUEO PLEJO LUMBOSACRO",
        2062104,
        2062104,
        BLOQUEO,
    ]
    src, out = tmp_path / "export.xlsx", tmp_path / "salida.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "detallado"
    ws.append(cols)
    ws.append(fila)
    wb.save(src)
    r = subprocess.run(
        [sys.executable, str(GEN), str(src), str(out)],
        capture_output=True,
        text=True,
        cwd=tmp_path,
    )
    assert r.returncode == 0, r.stderr
    assert "Problemas de formato: NINGUNO" in r.stdout
    assert "CONFRONTAR CON LA HC: 1 objeciones" in r.stdout
    salida = load_workbook(out)
    respuesta = list(salida["Respuestas Glosa"].iter_rows(min_row=2, values_only=True))
    assert len(respuesta) == 1 and respuesta[0][5] == 0 and respuesta[0][6] == "RE9901"
    hc = list(salida["CONFRONTAR CON LA HC"].iter_rows(min_row=2, values_only=True))
    assert [(f[0], f[1], f[2], f[4]) for f in hc] == [("HUS0000572961", 1, "FA2301", 2062104)]
    control = list(salida["CONTROL"].iter_rows(min_row=2, values_only=True))
    assert control[0][4] == "ACLARACION_CODIGO" and "CONFRONTAR CON LA HC" in control[0][6]
