"""La tarjeta de «Soportes» ya no parece rehacer el índice desde cero
(19-11-2026).

Yesid, con la foto de la tarjeta («Facturas en el índice 129.015 · Archivos en
el índice 46.268 · Armándose ahora…»): «porque esta volviendo hacer los
Archivos en el índice cada vez que hago deploy».

Mientras el motor recorre el servidor, «Archivos en el índice» mostraba la
cuenta de ese recorrido, que empieza en cero, al lado de las facturas del
índice de siempre. Parecía que el índice se volvía a hacer desde el principio.
Ahora la tarjeta muestra el índice que se sigue usando, y el avance del
recorrido va en el aviso de abajo. Que el despliegue no lo recorra está en
`tests/test_services/test_un_despliegue_no_rearma_el_indice.py`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")

_AYUDAS = (
    "function escHtml(v){ return String(v==null?'':v).replace(/&/g,'&amp;').replace(/</g,'&lt;')"
    ".replace(/>/g,'&gt;').replace(/\"/g,'&quot;'); }\n"
    "function fmtNum(v){ return String(Number(v)||0).replace(/\\B(?=(\\d{3})+(?!\\d))/g, '.'); }\n"
)


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


def _node(nombre: str, *argumentos):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    llamada = f"{nombre}({', '.join(json.dumps(a) for a in argumentos)})"
    guion = _AYUDAS + _funcion(nombre) + f"process.stdout.write(JSON.stringify({llamada}));"
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class TestMientrasSeRecorre:
    def test_dice_cuanto_lleva_y_que_se_sigue_buscando_con_el_de_siempre(self):
        texto = _node(
            "sopRecorriendoTexto",
            {"avance_archivos": 46268, "archivos_indexados": 471204, "facturas_indexadas": 129015},
        )
        assert texto == (
            "El motor está recorriendo el servidor para poner el índice al día: lleva 46.268 "
            "archivos revisados de unos 471.204. Mientras tanto se busca con el índice de la "
            "última vez, el de las cifras de arriba. Recorrer todo el servidor tarda: son 129.015 "
            "facturas por la red. Esta pantalla se actualiza sola."
        )

    def test_recien_empezado_no_dice_cifras_de_avance(self):
        texto = _node(
            "sopRecorriendoTexto",
            {"avance_archivos": 0, "archivos_indexados": 10, "facturas_indexadas": 5},
        )
        assert texto.startswith(
            "El motor está recorriendo el servidor para poner el índice al día. Mientras tanto"
        )

    def test_un_motor_sin_esta_mejora_tampoco_revienta(self):
        """Sin `avance_archivos` (la pantalla se actualizó antes que el motor)."""
        texto = _node("sopRecorriendoTexto", {"archivos_indexados": 5385, "facturas_indexadas": 1})
        assert "lleva" not in texto and "Mientras tanto se busca" in texto

    def test_la_primera_vez_dice_que_no_hay_con_que_buscar(self):
        texto = _node("sopRecorriendoTexto", {"avance_archivos": 120, "facturas_indexadas": 0})
        assert texto == (
            "El motor está armando el índice por primera vez: lleva 120 archivos. Hasta que "
            "termine, la búsqueda no encuentra nada. Esta pantalla se actualiza sola."
        )

    def test_la_tarjeta_lo_pinta_escapado(self):
        estado = _funcion("cargarSoportesEstado")
        assert (
            "(armando ? '<div class=\"sop-ancho\">' + _sopAviso('', escHtml(sopRecorriendoTexto(s)))"
            in estado
        )
        # Ya no promete minutos ni habla de «la primera vez» cuando no lo es.
        assert "La primera vez puede tardar varios minutos" not in HTML
        # Y «Archivos en el índice» sigue siendo la cifra del índice en uso.
        assert "fmtNum(s.archivos_indexados || 0)" in estado


class TestLaBusquedaMientrasSeRecorre:
    def test_no_dice_que_el_indice_esta_incompleto(self):
        """Antes: «el índice no está completo (van 129.015 facturas)». El que se
        usa es el completo de la última vez."""
        texto = _node("sopNoApareceMientrasSeArma", "HUS0000580001", 129015)
        assert texto == (
            "<b>No hay soportes para «HUS0000580001» en el índice de la última vez.</b><br>El "
            "motor lo está poniendo al día: si la factura se radicó después del último "
            "recorrido, aparece cuando termine. Espere a que arriba deje de decir «Armándose "
            "ahora…» y vuelva a buscar."
        )
        assert "pero el índice no está completo (van" not in HTML

    def test_la_primera_vez_si_dice_que_todavia_se_esta_armando(self):
        texto = _node("sopNoApareceMientrasSeArma", "HUS1", 0)
        assert texto.startswith("<b>El motor todavía está armando el índice por primera vez.</b>")

    def test_lo_buscado_va_escapado(self):
        texto = _node("sopNoApareceMientrasSeArma", "<img src=x>", 5)
        assert "<img" not in texto and "&lt;img src=x&gt;" in texto

    def test_la_busqueda_lo_usa(self):
        buscar = _funcion("buscarSoportesFactura")
        assert "_sopAviso('', sopNoApareceMientrasSeArma(q, d.facturas_indexadas))" in buscar
