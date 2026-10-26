"""Contratos y Tarifas son una sola pantalla, anclada al share (MG-13, 26-10-2026).

Yesid: «ASI EVITAMOS TENER ESAS DOS OPCIONES POR SEPARADO». El menú tiene un
solo botón, la carga manual de tarifas vive dentro de la misma pantalla y los
enlaces viejos a «tarifas» llevan a ella. Arriba, la sección del share: lo que
el motor propone y lo que coordinación confirma.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


def test_el_menu_tiene_un_solo_boton():
    assert "sidebarTab(this,'tarifas')" not in HTML
    assert '<span class="sn-item-label">Contratos y tarifas</span>' in HTML


def test_tarifas_vive_dentro_de_la_pantalla_de_contratos():
    class Pila(HTMLParser):
        def __init__(self):
            super().__init__()
            self.pila: list[tuple[str | None, str]] = []
            self.padres_de_tarifas: list[str | None] = []
            self.padre_directo = ""

        def handle_starttag(self, tag, attrs):
            if tag != "div":
                return
            a = dict(attrs)
            if a.get("id") == "p-tarifas":
                self.padres_de_tarifas = [i for i, _ in self.pila]
                self.padre_directo = self.pila[-1][1]
                assert "panel" not in (a.get("class") or "").split()
            self.pila.append((a.get("id"), a.get("class") or ""))

        def handle_endtag(self, tag):
            if tag == "div" and self.pila:
                self.pila.pop()

    p = Pila()
    p.feed(HTML)
    assert "p-contratos" in p.padres_de_tarifas
    # Dentro del área que se desplaza, no al lado: afuera le quitaba todo el
    # alto a la sección del share (quedó en 42 px en la revisión visual).
    assert p.padre_directo == "contratos-area"
    # Y la sección del share está en la misma pantalla.
    i = HTML.index('id="p-contratos"')
    assert i < HTML.index('id="ctr-share"') < HTML.index('id="p-tarifas"')


def test_los_enlaces_viejos_a_tarifas_llevan_a_la_pantalla_unica():
    cuerpo = _funcion("tab")
    assert "if(aTarifas) id = 'contratos';" in cuerpo
    assert "shareCargar(false); cargarTarifas();" in cuerpo


def _render(datos: dict, rol: str = "COORDINADOR") -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    i = HTML.index("// ─── Contratos y tarifas del share (MG-13")
    j = HTML.index("async function shareConfirmar(", i)
    guion = (
        f"var USER_ROL = {json.dumps(rol)};"
        "var _cajas = {};"
        "document = {getElementById: function(id){ return _cajas[id] = _cajas[id] || "
        "{className:'', textContent:'', innerHTML:''}; }};"
        + _funcion("escHtml")
        + HTML[i:j]
        + f"SHARE = {json.dumps(datos)}; shareRender();"
        "console.log(JSON.stringify({estado: _cajas['ctr-share-estado'].textContent,"
        " lista: _cajas['ctr-share-lista'].innerHTML}));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _doc(ruta, tipo, ext, anio=2026, anterior=False):
    return {
        "pagador": "COOSALUD",
        "ruta_relativa": ruta,
        "nombre": ruta.split("\\")[-1],
        "extension": ext,
        "tipo": tipo,
        "anio": anio,
        "kb": 1,
        "modificado": "2026-03-12",
        "vigencia_anterior": anterior,
    }


RARO = "COOSALUD\\2025\\TARIFAS 'ESE' <HUS> 2025.xlsx"


def _datos_coosalud() -> dict:
    return {
        "accesible": True,
        "leido_en": "2026-10-26 12:00",
        "pagadores": [
            {
                "pagador": "COOSALUD",
                "documentos": [
                    _doc("COOSALUD\\JEFE VIANNY\\ESE HUS - 68001C00060340-24.pdf", "otro", ".pdf"),
                    _doc(RARO, "tarifario", ".xlsx", 2025),
                    _doc(
                        "CONTRATOS VIGENCIA ANTERIOR\\COOSALUD\\C 2019.pdf",
                        "contrato",
                        ".pdf",
                        2019,
                        True,
                    ),
                ],  # fmt: skip
                "propuesta": {
                    "contratos": ["COOSALUD\\JEFE VIANNY\\ESE HUS - 68001C00060340-24.pdf"],
                    "tarifario": RARO,
                    "otrosies": [],
                },
                "confirmados": [
                    {
                        "id": 7,
                        "rol": "contrato",
                        "ruta_relativa": "COOSALUD\\JEFE VIANNY\\ESE HUS - 68001C00060340-24.pdf",
                        "nombre": "ESE HUS - 68001C00060340-24.pdf",
                        "confirmado_por": "coord@hus.gov.co",
                    }
                ],
            }
        ],
    }


def test_la_seccion_del_share_propone_confirma_y_no_se_rompe_con_nombres_raros():
    r = _render(_datos_coosalud())
    assert r["estado"].startswith("1 EPS en el share · 0 sin contrato confirmado")
    lista = r["lista"]
    assert "✔ confirmado por coord@hus.gov.co" in lista and "shareQuitar(7)" in lista
    assert "Tarifario (propuesto)" in lista
    # Los botones llevan índices, no rutas: un nombre con comillas no rompe nada.
    assert "shareConfirmar(0,1,'tarifario')" in lista
    assert "&lt;HUS&gt;" in lista and "<HUS>" not in lista
    assert "1 de vigencias anteriores" in lista


def test_el_auditor_ve_la_seccion_pero_no_le_ofrece_botones_que_no_puede_usar():
    # Confirmar y quitar son de coordinación o administración (el servidor
    # contesta 403 a los demás): al auditor no se le pone un botón que falla.
    r = _render(_datos_coosalud(), rol="AUDITOR")
    lista = r["lista"]
    assert "Tarifario (propuesto)" in lista and "✔ confirmado por coord@hus.gov.co" in lista
    assert "shareConfirmar(" not in lista and "shareQuitar(" not in lista
    assert "lo confirma coordinación" in lista


def test_sin_acceso_al_share_lo_dice():
    r = _render({"accesible": False, "aviso": "El motor no alcanza la carpeta.", "pagadores": []})
    assert r["estado"] == "El motor no alcanza la carpeta."
    assert r["lista"] == ""
