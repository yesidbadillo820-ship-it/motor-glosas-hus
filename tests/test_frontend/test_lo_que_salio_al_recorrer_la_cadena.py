"""Lo que salió al recorrer la cadena completa en la pantalla (17-11-2026).

RECORRIDO PASO A PASO. Yesid, 17-11-2026: «sigamos con el paso 3 y todas las
demas». Cada pantalla ya se había probado sola; aquí se pasó UNA factura de
prueba por toda la cadena, de la radicación a la ratificación, para ver lo que
no encaja entre un paso y el siguiente. Estas son las cosas de pantalla:

- paso 3 → «Radicación y plazos»: la factura que el radicador ya marcó
  radicada seguía como «lista para radicar», sin decir que ya estaba marcada;
- paso 5: al abrir una glosa desde la bandeja, «Analizar» avisaba «Esta
  factura ya fue cargada como glosa» señalando a esa misma glosa;
- paso 8: con «Abiertas» vacía y una glosa ratificada, la bandeja decía «¡Todo
  al día!»;
- paso 2: una carpeta de paquetes larga y sin espacios se salía de su tarjeta.

Lo del motor está en `tests/test_api/test_paquete_radicacion_api.py`,
`tests/test_services/test_el_contestado_automatico_llega_calificado.py` y
`tests/test_api/test_revision_f_reimportar_recepcion.py`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
ASISTENTE = (RAIZ / "static" / "v2" / "v2-asistente-radicacion.js").read_text(encoding="utf-8")
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")


def _node(guion: str, tmp_path: Path) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    archivo = tmp_path / "guion.js"
    archivo.write_text(guion, encoding="utf-8")
    r = subprocess.run(["node", str(archivo)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return r.stdout


def _funcion(texto: str, nombre: str) -> str:
    """El código de una función de primer nivel, hasta su llave de cierre."""
    i = texto.index(f"function {nombre}(")
    return texto[i : texto.index("\n}\n", i) + 3]


# ── Paso 5: «Esta factura ya fue cargada» no se avisa de sí misma ───────────


class TestElAvisoDeFacturaYaCargada:
    def _otras(self, tmp_path, duplicados, abierta) -> list:
        salida = _node(
            _funcion(HTML, "paOtrasGlosasDeLaFactura")
            + f"\nconsole.log(JSON.stringify(paOtrasGlosasDeLaFactura({json.dumps(duplicados)}, "
            f"{json.dumps(abierta)})));",
            tmp_path,
        )
        return json.loads(salida)

    def test_la_glosa_abierta_no_es_un_duplicado_de_si_misma(self, tmp_path):
        assert self._otras(tmp_path, [{"id": 1}], 1) == []

    def test_las_otras_glosas_de_la_factura_si_se_avisan(self, tmp_path):
        assert self._otras(tmp_path, [{"id": 1}, {"id": 8}], 1) == [{"id": 8}]

    def test_el_numero_se_compara_aunque_llegue_como_texto(self, tmp_path):
        assert self._otras(tmp_path, [{"id": 12}, {"id": 3}], "12") == [{"id": 3}]

    def test_sin_glosa_abierta_se_avisan_todas(self, tmp_path):
        for abierta in (None, 0, ""):
            assert self._otras(tmp_path, [{"id": 1}, {"id": 2}], abierta) == [{"id": 1}, {"id": 2}]

    def test_sin_coincidencias_no_revienta(self, tmp_path):
        assert self._otras(tmp_path, None, 5) == []

    def test_el_aviso_usa_el_filtro_antes_de_contar(self):
        i = HTML.index("fetch('/glosas/duplicados?factura='")
        tramo = HTML[i : i + 900]
        filtro = tramo.index("paOtrasGlosasDeLaFactura(dd.duplicados, window._glosa_id_actual)")
        cuenta = tramo.index("dd.total = dd.duplicados.length;")
        aviso = tramo.index("if(dd.total > 0){")
        assert filtro < cuenta < aviso
        # Se pide una de más: la propia se descarta.
        assert "&limite=4'" in tramo


# ── Paso 3 → «Radicación y plazos»: lo que el radicador ya marcó ────────────


class TestLaMarcaDelRadicadorEnElAsistente:
    def test_la_tarjeta_dice_cuantas_marco_ya(self):
        for texto in (
            "yaMarcadasHtml(h.ya_marcadas)",
            "ya la marcó el radicador como radicada",
            "ya las marcó el radicador como radicadas",
            "en «Radicar facturas nuevas». ",
            "hasta que el informe de Y: ",
        ):
            assert texto in ASISTENTE, texto

    def test_la_fila_y_el_detalle_dicen_la_fecha_y_el_numero(self):
        for texto in (
            "'Radicada según el radicador'",
            "(x.marca ? '<small class=\"ar-debajo ar-marca-fila\">' + esc(marcaTexto(x.marca))",
            'id="ar-marca"',
            "El informe de Y: todavía no la ve radicada: no la radique otra vez.",
            "El informe de Y: ya la ve radicada.",
        ):
            assert texto in ASISTENTE, texto

    def test_lo_que_se_escribe_va_escapado(self):
        """El número de radicado y quién marcó los escribe una persona."""
        assert "esc(marcaTexto(d.marca))" in ASISTENTE
        assert "esc(d.marca.marcada_por)" in ASISTENTE

    def test_la_frase_sale_bien_para_una_y_para_varias(self, tmp_path):
        ayudas = (
            "var V2 = { icono: function(){ return ''; }, num: function(n){ return String(n); },"
            " fechaDia: function(f){ return f; } };\n"
        )
        i = ASISTENTE.index("  function yaMarcadasHtml(n) {")
        codigo = ASISTENTE[i : ASISTENTE.index("  function hallazgoHtml(h, grupo) {", i)]
        salida = _node(
            ayudas + codigo + "\nconsole.log(JSON.stringify([yaMarcadasHtml(0), yaMarcadasHtml(1), "
            "yaMarcadasHtml(3), marcaTexto({fecha_radicacion:'2026-11-04', radicado:'R-1'}), "
            "marcaTexto({fecha_radicacion:null, radicado:''})]));",
            tmp_path,
        )
        nada, una, varias, completa, sola = json.loads(salida)
        assert nada == ""
        assert "<b>1</b> ya la marcó el radicador como radicada" in una and "Sigue aquí" in una
        assert "la vea." in una
        assert "<b>3</b> ya las marcó el radicador como radicadas" in varias
        assert "Siguen aquí" in varias and "las vea." in varias
        assert completa == "Radicada según el radicador el 2026-11-04 · N° R-1"
        assert sola == "Radicada según el radicador"

    def test_tiene_su_estilo(self):
        assert ".ar-ya-marcadas {" in CSS and ".ar-marca-fila {" in CSS


# ── Paso 8: «Abiertas» vacía con glosas ratificadas ─────────────────────────


class TestLaBandejaVaciaConRatificadas:
    def _vacio(self, tmp_path, pestana, cifras, q="") -> list:
        ayudas = (
            "var V2 = { vacio: function(t, d){ return [t, d]; }, num: function(n){ return String(n); } };\n"
            f"var filtros = {{ pestana: {json.dumps(pestana)}, q: {json.dumps(q)}, entidad: '', causal: '' }};\n"
            f"var cifras = {json.dumps(cifras)};\n"
        )
        i = BANDEJA.index("  function vacioDeLaLista() {")
        codigo = BANDEJA[i : BANDEJA.index("  function pintarLista(cont, caja, d) {", i)]
        return json.loads(
            _node(ayudas + codigo + "\nconsole.log(JSON.stringify(vacioDeLaLista()));", tmp_path)
        )

    def test_con_una_ratificada_no_dice_todo_al_dia(self, tmp_path):
        titulo, detalle = self._vacio(tmp_path, "abiertas", {"ratificadas": {"glosas": 1}})
        assert titulo == "No hay glosas abiertas"
        assert detalle == "Hay 1 glosa ratificada: está en la pestaña «Ratificadas»."

    def test_con_varias_lo_dice_en_plural(self, tmp_path):
        _, detalle = self._vacio(tmp_path, "abiertas", {"ratificadas": {"glosas": 12}})
        assert detalle == "Hay 12 glosas ratificadas: están en la pestaña «Ratificadas»."

    def test_sin_ratificadas_sigue_diciendo_todo_al_dia(self, tmp_path):
        for cifras in ({"ratificadas": {"glosas": 0}}, {}, None):
            assert self._vacio(tmp_path, "abiertas", cifras)[0] == "¡Todo al día!"

    def test_en_otra_pestana_o_con_filtro_no_cambia(self, tmp_path):
        con = {"ratificadas": {"glosas": 4}}
        assert self._vacio(tmp_path, "vencidas", con)[0] == "Nada en esta pestaña"
        assert self._vacio(tmp_path, "abiertas", con, q="HUS1")[0] == "Nada con esos filtros"

    def test_si_las_cifras_llegan_despues_el_letrero_se_rehace(self):
        i = BANDEJA.index("        cifras = r;")
        tramo = BANDEJA[i : i + 420]
        assert "cont.querySelector('#bj-lista [data-vacio]')" in tramo
        assert "vacio.innerHTML = vacioDeLaLista();" in tramo
        assert (
            "'<div class=\"v2-panel\" data-vacio=\"1\">' + vacioDeLaLista() + '</div>'" in BANDEJA
        )


# ── Paso 2: la ruta de los paquetes no se sale de su tarjeta ─────────────────


def test_la_tarjeta_del_paso_parte_una_ruta_larga():
    assert ".rf-pasos .rd-paso { min-width: 0; overflow-wrap: anywhere; }" in CSS


# ── Paso 8 (P-221): la pastilla «Etapa» de una glosa ratificada ──────────────
#
# Yesid, 17-11-2026: «dale, arregle lo de P-221». El motor rehace la ratificada
# como ratificación (`app/services/glosa_ratificada.py`), y la pantalla tiene
# que decir lo mismo antes de que el gestor oprima la flecha.


class TestLaEtapaDeUnaRatificada:
    def _es(self, tmp_path, glosa) -> bool:
        salida = _node(
            _funcion(HTML, "paEsRatificacion")
            + f"\nconsole.log(JSON.stringify(paEsRatificacion({json.dumps(glosa)})));",
            tmp_path,
        )
        return json.loads(salida)

    def test_manda_lo_que_dice_el_motor(self, tmp_path):
        # Marcada respondida: el estado ya no dice RATIFICADA y sigue siéndolo.
        assert self._es(tmp_path, {"estado": "RESPONDIDA", "etapa_al_reanalizar": "RATIFICACION"})
        assert not self._es(
            tmp_path, {"estado": "RESPONDIDA", "etapa_al_reanalizar": "RESPUESTA A GLOSA"}
        )

    def test_con_un_motor_viejo_se_mira_el_estado_como_antes(self, tmp_path):
        assert self._es(tmp_path, {"estado": "RATIFICADA"})
        assert not self._es(tmp_path, {"estado": "RESPONDIDA"})

    def test_sin_glosa_no_revienta(self, tmp_path):
        assert not self._es(tmp_path, None)

    def test_la_pastilla_usa_la_etapa_que_va_a_usar_el_motor(self):
        assert (
            "window._glosa_abierta_etapa = g.etapa_al_reanalizar || g.etapa || 'RESPUESTA';" in HTML
        )
        assert "var etapaVal = paEsRatificacion(g) ? 'RATIFICACION' : 'RESPUESTA';" in HTML
        # La etapa vieja, leída a secas de lo guardado, ya no está.
        assert "window._glosa_abierta_etapa = g.etapa || 'RESPUESTA';" not in HTML
        # Y la pastilla sabe decir esa etapa en claro.
        assert "RATIFICACION:'Ratificación'" in HTML
