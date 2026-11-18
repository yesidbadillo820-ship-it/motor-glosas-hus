"""Lo que pintan «Radicación y plazos» y «Radicar facturas nuevas» cuando el motor
no alcanza el servidor (18-11-2026).

«No se pudo mirar» no es «no hay». Con el servidor de soportes sin contestar,
la ficha de la factura salía en rojo, «INCOMPLETO», con «FALTA» en el XML, el
RIPS y el CUV. El motor ya contesta «NO SE PUDO REVISAR» y «NO SE PUDO MIRAR»
(`tests/test_services/test_radicacion_sin_el_servidor_de_archivos.py`); aquí se
cuida que la pantalla los pinte como un aviso y no como una falta, y que el
«Armar paquete» diga cuántas quedaron sin armar si el servidor se cae a la mitad.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
ASISTENTE = (RAIZ / "static" / "v2" / "v2-asistente-radicacion.js").read_text(encoding="utf-8")
RADICAR = (RAIZ / "static" / "v2" / "v2-radicar-facturas.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")

ENTORNO = """
function esc(t){return String(t==null?'':t).replace(/&/g,'&amp;').replace(/</g,'&lt;')
  .replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');}
var V2 = {
  etiqueta: function(t, tono){ return '<span class="etq etq-' + (tono || 'gris') + '">' + esc(t) + '</span>'; },
  tarjeta: function(o){ return '<div class="tarjeta" data-tono="' + o.tono + '">' + esc(o.etiqueta) + ': ' + o.valor + '</div>'; },
  num: function(n){ return String(n); },
  icono: function(){ return ''; },
};
function mesTexto(m){ return m; }
function fechaHora(f){ return f; }
"""


def _linea(fuente: str, empieza: str) -> str:
    i = fuente.index(empieza)
    return fuente[i : fuente.index("\n", i) + 1]


def _funcion(fuente: str, nombre: str) -> str:
    i = fuente.index(f"  function {nombre}(")
    return fuente[i : fuente.index("\n  }\n", i) + 5]


def _node(guion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(
        ["node", "-e", ENTORNO + guion],
        capture_output=True,
        text=True,
        timeout=60,
        encoding="utf-8",
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class TestLaFichaDeLaFactura:
    TONOS = _linea(ASISTENTE, "  var TONO_DEL_OBLIGATORIO = ") + _linea(
        ASISTENTE, "  var TONO_DEL_PAQUETE = "
    )

    def _tono(self, cual: str, estado: str):
        return _node(
            self.TONOS
            + f"process.stdout.write(JSON.stringify({cual}[{json.dumps(estado)}] || null));"
        )

    def test_lo_que_no_se_pudo_mirar_va_en_ambar_y_no_en_rojo(self):
        assert self._tono("TONO_DEL_OBLIGATORIO", "NO SE PUDO MIRAR") == "ambar"
        assert self._tono("TONO_DEL_PAQUETE", "NO SE PUDO REVISAR") == "ambar"
        # Lo que de verdad falta sigue en rojo.
        assert self._tono("TONO_DEL_OBLIGATORIO", "FALTA") == "rojo"
        assert self._tono("TONO_DEL_PAQUETE", "INCOMPLETO") == "rojo"

    def test_el_obligatorio_dice_que_no_se_pudo_mirar_con_su_porque(self):
        detalle = (
            "No se sabe si está: el motor no pudo abrir la carpeta de la factura. Puede estar "
            "dentro de HUS920001.zip, que no se abrió."
        )
        html = _node(
            self.TONOS
            + _funcion(ASISTENTE, "obligatoriosHtml")
            + "process.stdout.write(JSON.stringify(obligatoriosHtml("
            + json.dumps(
                {
                    "obligatorios": [
                        {
                            "que": "RIPS",
                            "estado": "NO SE PUDO MIRAR",
                            "archivo": "",
                            "detalle": detalle,
                        }
                    ]
                }
            )
            + ")));"
        )
        assert '<div class="ar-oblig-uno ar-o-ambar">' in html
        assert '<span class="etq etq-ambar">NO SE PUDO MIRAR</span>' in html
        assert f"<small>{detalle}</small>" in html

    def test_el_estado_del_paquete_usa_los_colores_que_ya_tiene_la_pagina(self):
        assert ".ar-p-ambar {" in CSS and ".ar-o-ambar {" in CSS
        # El recuadro de arriba pinta el estado tal como llega, con su tono.
        pintar = _funcion(ASISTENTE, "pintarFactura")
        assert "'<div class=\"ar-paquete ar-p-' + (TONO_DEL_PAQUETE[p.estado] || 'gris')" in pintar
        assert "esc(PAQUETE_EN_CLARO[p.estado] || p.estado)" in pintar

    def test_lo_pendiente_y_los_avisos_van_escapados(self):
        pintar = _funcion(ASISTENTE, "pintarFactura")
        assert "p.pendiente.map(function (t) { return '<li>' + esc(t) + '</li>'; })" in pintar
        assert (
            "d.avisos.map(function (t) { return '<p class=\"ar-aviso ar-aviso-ambar\">' + esc(t) "
            "+ '</p>'; })" in pintar
        )

    def test_la_lista_de_varios_paquetes_tambien_tiene_el_tono(self):
        lote = _funcion(ASISTENTE, "pintarLote")
        assert "V2.etiqueta(f.estado, TONO_DEL_PAQUETE[f.estado])" in lote


class TestElArmadoDelPaso2:
    def _resultado(self, resultado: dict) -> str:
        return _node(
            _funcion(RADICAR, "resultadoHtml")
            + "process.stdout.write(JSON.stringify(resultadoHtml("
            + json.dumps({"resultado": resultado, "quien": "La radicadora", "fin": "hoy"})
            + ")));"
        )

    BASE = {
        "entidad": "COOSALUD",
        "mes": "2026-11",
        "facturas": 3,
        "armadas": 1,
        "ya_estaban": 0,
        "marcadas": 0,
        "revisar": 0,
        "sin_zip": 0,
        "carpeta": "D:\\RADICACION\\COOSALUD\\2026-11-04",
        "lista": "D:\\RADICACION\\COOSALUD\\2026-11-04\\LISTA.xlsx",
        "mensaje": "",
    }

    def test_si_el_servidor_se_cayo_a_la_mitad_lo_dice_arriba_de_las_cifras(self):
        """Antes ese aviso solo salía si no se había armado nada."""
        aviso = (
            "El servidor de soportes dejó de contestar: 2 de las 3 no se armaron. Windows "
            "contestó: El nombre de la cuenta destino es incorrecto. Vuelva a oprimir «Armar "
            "paquete» cuando conteste: se arman solo las que faltan."
        )
        html = self._resultado(self.BASE | {"mensaje": aviso})
        assert f'<div class="rf-aviso" role="alert">{aviso}</div>' in html
        assert html.index("rf-aviso") < html.index("stat-grid")
        assert "Armadas: 1" in html

    def test_sin_aviso_no_pinta_nada_de_mas(self):
        assert "rf-aviso" not in self._resultado(self.BASE)

    def test_el_aviso_va_escapado(self):
        html = self._resultado(self.BASE | {"mensaje": '<img src=x onerror="alert(1)">'})
        assert "<img" not in html and "&lt;img" in html

    def test_si_no_se_armo_nada_el_error_dice_por_que(self):
        """El «no alcanza el servidor» llega como error del armado: la pantalla
        ya lo pintaba con su «No se pudo armar el paquete de…»."""
        pintar = _funcion(RADICAR, "pintarArmado")
        assert (
            '\'<div class="v2-estado v2-estado-error" role="alert">No se pudo armar el paquete '
            "de ' + esc(e.entidad || filtros.entidad) + ': ' +" in pintar
        )
        assert "esc(e.error || 'error sin detalle')" in pintar
