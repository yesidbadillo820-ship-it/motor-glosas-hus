"""El Excel radicable deja por fuera el escrito con instrucciones del motor (P-232, PN-74).

Yesid, 23-11-2026, a la pregunta P-232: «Dejarlo por fuera y avisar (Recomendado)».

Desde el 19-11 el Formato DGH no exporta la glosa cuyo escrito trae instrucciones del
motor («EL CONTRATO Y LA TARIFA SE DECLARAN NO AFIRMAR (FALTA LA FECHA DEL
SERVICIO)»), y la descarga dice cuál (`exportar_dgh.instrucciones_del_motor`). El
radicable que se le entrega a la entidad le quitaba el recuadro rojo y lo entregaba
igual. Ahora esa glosa tampoco va, y las dos pantallas que lo bajan (el historial y la
importación de recepción) dicen cuántas y cuáles, con los mismos encabezados del
Formato DGH.

Las glosas son inventadas; el texto con la marca es el del lote real del 19-11,
recortado (`test_la_marca_sin_fecha_no_llega_al_dgh._REAL_19_11`).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote

import pytest
from openpyxl import load_workbook

from app.services.excel_radicable import (
    SinRespuestasParaRadicar,
    generar_excel_radicable_detallado,
)
from tests.test_api.test_el_letrero_no_se_radica import (  # noqa: F401 — las fixtures
    _glosa,
    _importacion,
    _todo_el_texto,
    client,
    db_session,
)
from tests.test_services.test_la_marca_sin_fecha_no_llega_al_dgh import _REAL_19_11

RAIZ = Path(__file__).resolve().parents[2]
CON_INSTRUCCIONES = f"<div>ARGUMENTACIÓN JURÍDICA<br/>{_REAL_19_11}</div>"


def _facturas(r) -> list[str]:
    return json.loads(unquote(r.headers["x-facturas-con-instrucciones"]))


class TestElRadicable:
    def test_la_glosa_con_instrucciones_queda_por_fuera_y_se_dice(self, db_session):  # noqa: F811
        buena = _glosa(db_session, 1)
        mala = _glosa(db_session, 2, dictamen=CON_INSTRUCCIONES)
        r = generar_excel_radicable_detallado(db_session, glosa_ids=[buena.id, mala.id])
        assert [f["factura"] for f in r.con_instrucciones] == ["FAC-LET-2"]
        assert r.con_instrucciones[0]["marcas"]
        assert r.glosas_en_el_archivo == 1 and r.glosas_sin_respuesta == 0
        texto = _todo_el_texto(load_workbook(BytesIO(r.contenido)).active)
        assert "NO AFIRMAR" not in texto.upper() and "FAC-LET-2" not in texto
        assert "FAC-LET-1" in texto

    def test_si_todas_traen_instrucciones_no_hay_archivo(self, db_session):  # noqa: F811
        mala = _glosa(db_session, 2, dictamen=CON_INSTRUCCIONES)
        with pytest.raises(SinRespuestasParaRadicar) as e:
            generar_excel_radicable_detallado(db_session, glosa_ids=[mala.id])
        assert "instrucciones del motor" in str(e.value)
        assert "No se genera un archivo vacío" in str(e.value)
        assert len(e.value.con_instrucciones) == 1 and e.value.glosas_sin_respuesta == 0

    def test_sin_instrucciones_el_aviso_de_antes_no_cambia(self, db_session):  # noqa: F811
        """Lo de las glosas sin respuesta se dice con las mismas palabras de siempre."""
        from app.services.excel_radicable import mensaje_sin_respuestas

        assert mensaje_sin_respuestas(2) == mensaje_sin_respuestas(2, 0)
        assert "instrucciones" not in mensaje_sin_respuestas(2)


class TestLasRutas:
    def test_el_historial_lo_dice_en_los_encabezados(self, client, db_session):  # noqa: F811
        _glosa(db_session, 1)
        _glosa(db_session, 2, dictamen=CON_INSTRUCCIONES)
        r = client.get("/glosas/exportar-xlsx")
        assert r.status_code == 200, r.text
        assert r.headers["x-glosas-con-instrucciones"] == "1"
        assert _facturas(r) == ["FAC-LET-2"]
        assert r.headers["x-glosas-sin-respuesta"] == "0"

    def test_la_importacion_tambien(self, client, db_session):  # noqa: F811
        gl = [_glosa(db_session, 1), _glosa(db_session, 2, dictamen=CON_INSTRUCCIONES)]
        rec = _importacion(db_session, gl)
        r = client.get(f"/glosas/importar-recepcion/{rec}/excel-radicable")
        assert r.status_code == 200, r.text
        assert r.headers["x-glosas-con-instrucciones"] == "1"
        assert _facturas(r) == ["FAC-LET-2"]

    def test_si_todas_traen_instrucciones_es_un_error_claro(self, client, db_session):  # noqa: F811
        _glosa(db_session, 2, dictamen=CON_INSTRUCCIONES)
        r = client.get("/glosas/exportar-xlsx")
        assert r.status_code == 409, r.text
        assert "instrucciones del motor" in r.json()["detail"]


class TestLasPantallas:
    def test_el_historial_lee_los_encabezados(self):
        html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
        i = html.index("var sinResp=parseInt(r.headers.get('X-Glosas-Sin-Respuesta')")
        trozo = html[i : i + 2200]
        assert "r.headers.get('X-Glosas-Con-Instrucciones')" in trozo
        assert "r.headers.get('X-Facturas-Con-Instrucciones')" in trozo

    def test_la_importacion_lo_dice_corrido_en_node(self, tmp_path):
        """La función de verdad de la página, corrida en Node."""
        if not shutil.which("node"):  # pragma: no cover
            pytest.skip("node no está instalado en este entorno")
        html = (RAIZ / "static" / "importar-recepcion.html").read_text(encoding="utf-8")
        inicio = html.index("function textoAvisoRadicable(")
        funcion = html[inicio : html.index("\n}\n", inicio)] + "\n}"
        programa = funcion + (
            "\nconsole.log(JSON.stringify({"
            "\n  solo: textoAvisoRadicable(0, [], 1, ['HUS0000566666']),"
            "\n  juntas: textoAvisoRadicable(2, [], 8, ['A','B','C','D','E','F','G','H']),"
            "\n  nada: textoAvisoRadicable(0, ['X'], 0, []),"
            "\n  como_antes: textoAvisoRadicable(1, [])"
            "\n}));"
        )
        archivo = tmp_path / "aviso.js"
        archivo.write_text(programa, encoding="utf-8")
        salida = subprocess.run(["node", str(archivo)], capture_output=True, text=True)
        assert salida.returncode == 0, salida.stderr
        r = json.loads(salida.stdout)
        assert r["solo"] == (
            "1 glosa no va en este archivo: su escrito trae instrucciones del motor (está NO "
            "LISTO). Corríjalo y vuelva a descargar: HUS0000566666."
        )
        assert r["juntas"].startswith("2 glosas siguen sin respuesta")
        assert "8 glosas no van en este archivo" in r["juntas"]
        assert r["juntas"].endswith("A, B, C, D, E, F y 2 más.")
        assert r["nada"] == ""
        assert r["como_antes"].startswith("1 glosa sigue sin respuesta")
