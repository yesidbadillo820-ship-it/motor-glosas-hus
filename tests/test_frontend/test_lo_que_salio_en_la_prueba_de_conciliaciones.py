"""Lo que salió en la prueba en vivo de Conciliaciones (10-11-2026).

Yesid: «dale, arregle los cuatro». En la copia de prueba, con una hoja de
trabajo ficticia (`bitacora/2026-11-10_1528_prueba-y-error-de-conciliaciones.md`):

1. Un renglón sin decidir ($ 48.000): el acta lo firmaba como ratificado, y
   «Revisar cuadre» decía «Ratificado $ 5.800 · Pendiente $ 48.000 · lista para
   firmar». La mesa cerrada seguía diciendo «Ratificado $ 5.800». Lo del motor
   se prueba en tests/test_api/test_acta_excel.py; aquí, lo que dice la pantalla.
2. Volver a cargar el Excel que bajó el calendario repetía las mesas (se prueba
   en tests/test_services/test_calendario_de_conciliaciones.py). Aquí: la
   ventana ya no promete de más y las iniciales no salen «G(».
3. La guía (3.7) decía mal el paso 2 de «Armar el acta».
4. Menores: «08:16 p. m..» en la ficha y «0.0 MB» para un archivo de 5 KB.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
CALENDARIO = (RAIZ / "static" / "conciliacion-calendario.js").read_text(encoding="utf-8")
GUIA = (RAIZ / "docs" / "GUIA_DE_USO_MOTOR_DE_GLOSAS.md").read_text(encoding="utf-8")


def _funcion(nombre: str, texto: str = HTML, cierre: str = "\n}\n") -> str:
    i = texto.index(f"function {nombre}(")
    if texto[max(i - 6, 0) : i] == "async ":
        i -= 6
    return texto[i : texto.index(cierre, i) + len(cierre)]


def _del_calendario(nombre: str) -> str:
    """Las funciones del calendario van dentro de su módulo, con dos espacios."""
    return _funcion(nombre, CALENDARIO, "\n  }\n")


def _node(guion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


_FMT = "function fmtCOP(v){ return '$ ' + Number(v).toLocaleString('es-CO'); }"
_ESC = "function escHtml(s){ return String(s == null ? '' : s).replace(/</g,'&lt;'); }"

_SIN_DECIDIR = {
    "lineas_sin_decidir": 1,
    "valor_sin_decidir": 48000,
    "ratificado_sin_decidir": 48000,
    "ratificado_en_el_acta": 53800,
}


class TestElAvisoDeLoQueSigueSinDecidir:
    def test_dice_cuanto_y_que_el_acta_lo_firma_ratificado(self):
        guion = (
            _FMT
            + _funcion("actaxAvisoSinDecidir")
            + f"var d = {json.dumps(_SIN_DECIDIR)};"
            + "var dos = Object.assign({}, d, {lineas_sin_decidir: 2});"
            + "var sinFormula = Object.assign({}, d, {ratificado_sin_decidir: 0});"
            + "console.log(JSON.stringify([actaxAvisoSinDecidir(d), actaxAvisoSinDecidir(dos),"
            + " actaxAvisoSinDecidir(sinFormula), actaxAvisoSinDecidir({lineas_sin_decidir: 0}),"
            + " actaxAvisoSinDecidir(null)]));"
        )
        uno, dos, sin_formula, nada, vacio = _node(guion)
        assert uno == (
            "Ojo: 1 línea sigue sin decidir ($ 48.000) y en el acta sale como ratificada "
            "(ratificado en el acta: $ 53.800). Revísela antes de firmar."
        )
        assert (
            dos.startswith("Ojo: 2 líneas siguen sin decidir") and "salen como ratificadas" in dos
        )
        assert dos.endswith("Revíselas antes de firmar.")
        # Un acta sin la fórmula (el ratificado escrito en cero) no lo firma ratificado.
        assert sin_formula == "Ojo: 1 línea sigue sin decidir ($ 48.000). Revísela antes de firmar."
        assert nada == "" and vacio == ""

    def test_las_descargas_lo_leen_de_la_cabecera(self):
        guion = (
            _funcion("actaxSinDecidirDeLaCabecera")
            + "function resp(v){ return {headers: {get: function(){ return v; }}}; }"
            + f"var bien = resp({json.dumps(json.dumps(_SIN_DECIDIR))});"
            + "console.log(JSON.stringify([actaxSinDecidirDeLaCabecera(bien),"
            + " actaxSinDecidirDeLaCabecera(resp('no es json')), actaxSinDecidirDeLaCabecera(resp(null)),"
            + " actaxSinDecidirDeLaCabecera(null)]));"
        )
        bien, malo, sin_cabecera, sin_respuesta = _node(guion)
        assert bien == _SIN_DECIDIR
        assert malo == {} and sin_cabecera == {} and sin_respuesta == {}

    def _revisar(self, d: dict) -> str:
        """Corre «Revisar cuadre» de verdad, con lo que contesta el motor."""
        guion = (
            _FMT
            + _ESC
            + _funcion("actaxAvisoSinDecidir")
            # 17-11-2026: «1 línea de glosa» y no «1 líneas de glosa», aquí y en «Armar el acta».
            + _funcion("armarCuantasLineas")
            + _funcion("actaxRevisar")
            + "var cajas = {};"
            + "var document = {getElementById: function(id){"
            + " return cajas[id] || (cajas[id] = {innerHTML: '', style: {}, className: ''}); }};"
            + "function actaxArchivo(){ return {name: 'acta.xlsx'}; }"
            + "function actaxEstado(){} function toast(){} function authH(){ return {}; }"
            + "function porDetrasTexto(t){ return t; } function _respuestaSinExplicacion(){ return ''; }"
            + f"var D = {json.dumps(d)};"
            + "async function fetchPorDetras(){ return {status: 200, ok: true, json: async function(){ return D; }}; }"
            + "actaxRevisar().then(function(){ console.log(JSON.stringify(cajas['actax-resumen'].innerHTML)); });"
        )
        return _node(guion)

    def test_revisar_no_dice_lista_para_firmar_con_algo_sin_decidir(self):
        d = dict(
            _SIN_DECIDIR,
            entidad="ENTIDAD FICTICIA C",
            facturas=3,
            lineas=5,
            glosado=215700,
            levanta_entidad=76800,
            acepta_ips=85100,
            ratificado=5800,
            pendiente_calculado=48000,
            hallazgos=[],
            sin_decidir=[
                {
                    "fila_excel": 16,
                    "factura": "HUS0009300003",
                    "cod_glosa": "TA0801",
                    "valor": 48000,
                }
            ],
        )
        html = self._revisar(d)
        assert "lista para firmar" not in html
        assert "Las cifras cuadran. Ojo: 1 línea sigue sin decidir ($ 48.000)" in html
        assert "(ratificado en el acta: $ 53.800)" in html
        assert "fila 16 HUS0009300003 TA0801: $ 48.000" in html

    def test_revisar_sin_nada_pendiente_sigue_diciendo_lista_para_firmar(self):
        d = {
            "entidad": "ENTIDAD FICTICIA C",
            "facturas": 1,
            "lineas": 1,
            "glosado": 100,
            "levanta_entidad": 100,
            "acepta_ips": 0,
            "ratificado": 0,
            "pendiente_calculado": 0,
            "hallazgos": [],
            "lineas_sin_decidir": 0,
            "sin_decidir": [],
        }
        assert "El acta cuadra completa: lista para firmar." in self._revisar(d)

    def test_con_hallazgos_y_sin_decidir_dice_las_dos_cosas(self):
        d = dict(
            _SIN_DECIDIR,
            entidad="X",
            facturas=1,
            lineas=2,
            glosado=0,
            levanta_entidad=0,
            acepta_ips=0,
            ratificado=0,
            pendiente_calculado=0,
            hallazgos=[{"fila_excel": 7, "factura": "F1", "problema": "reparte más de lo glosado"}],
            sin_decidir=[],
        )
        html = self._revisar(d)
        assert "1 hallazgo(s) por corregir" in html and "Ojo: 1 línea sigue sin decidir" in html
        assert "Las cifras cuadran" not in html and "lista para firmar" not in html

    def test_el_excel_optimizado_y_el_pdf_lo_avisan(self):
        for nombre in ("actaxOptimizar", "actaxPdf"):
            cuerpo = _funcion(nombre)
            assert "actaxAvisoSinDecidir(actaxSinDecidirDeLaCabecera(r))" in cuerpo, nombre
            assert "escHtml(sinDecidir)" in cuerpo, nombre


class TestLaMesaCerradaDiceLoQueFirmaElActa:
    def _cifras(self, r: dict, cerrada: bool):
        guion = (
            _FMT
            + _funcion("mesaRatificadoYSinDecidir")
            + f"console.log(JSON.stringify(mesaRatificadoYSinDecidir({json.dumps(r)}, {json.dumps(cerrada)})));"
        )
        return _node(guion)

    def test_cerrada_el_ratificado_incluye_lo_que_quedo_sin_decidir(self):
        r = {"ratificado": 5800, "pendiente": 48000, "sin_repartir": 1}
        rd = self._cifras(r, True)
        assert (
            rd["ratificado"].startswith("$ 53.800")
            and "incluye $ 48.000 sin decidir" in rd["ratificado"]
        )
        assert (
            rd["sinDecidir"].startswith("1 renglón(es)")
            and "en el acta, ratificados" in rd["sinDecidir"]
        )

    def test_abierta_dice_cuanto_falta_por_decidir(self):
        r = {"ratificado": 5800, "pendiente": 48000, "sin_repartir": 1}
        rd = self._cifras(r, False)
        assert rd["ratificado"] == "$ 5.800"
        assert rd["sinDecidir"].startswith("1 renglón(es)") and "$ 48.000" in rd["sinDecidir"]

    def test_sin_nada_pendiente_queda_como_siempre(self):
        rd = self._cifras({"ratificado": 5800, "pendiente": 0, "sin_repartir": 0}, True)
        assert rd == {"ratificado": "$ 5.800", "sinDecidir": "0 renglón(es)"}

    def test_las_cifras_la_usan(self):
        assert "mesaRatificadoYSinDecidir(r, MESA.estado === 'CERRADA')" in _funcion("mesaCifras")


class TestElCalendario:
    def test_la_ventana_no_promete_de_mas(self):
        assert "Cargar el mismo archivo dos veces no repite mesas" not in CALENDARIO
        assert "No se repiten las mesas que ya están en el calendario" in CALENDARIO

    def test_las_iniciales_solo_con_letras(self):
        guion = (
            _del_calendario("iniciales")
            + "console.log(JSON.stringify([iniciales('Gestor ficticio ()'), iniciales('Claudia R. Méndez'),"
            + " iniciales('(apoyo)'), iniciales('')]));"
        )
        assert _node(guion) == ["GF", "CM", "", ""]

    def test_la_ficha_no_termina_en_dos_puntos(self):
        guion = (
            _del_calendario("conPunto")
            + "console.log(JSON.stringify([conPunto('Anotada por A el 10/11/2026, 08:16 p. m.'),"
            + " conPunto('Anotada por A el 10/11/2026'), conPunto('')]));"
        )
        assert _node(guion) == [
            "Anotada por A el 10/11/2026, 08:16 p. m.",
            "Anotada por A el 10/11/2026.",
            ".",
        ]
        assert "conPunto('Anotada por '" in CALENDARIO


class TestElPesoDelArchivo:
    def test_kb_y_mb_a_la_colombiana(self):
        guion = (
            _funcion("pesoDelArchivo")
            + "console.log(JSON.stringify([pesoDelArchivo(5493), pesoDelArchivo(0), pesoDelArchivo(300),"
            + " pesoDelArchivo(1.25 * 1048576), pesoDelArchivo(11 * 1048576)]));"
        )
        assert _node(guion) == ["5 KB", "0 KB", "1 KB", "1,3 MB", "11,0 MB"]

    def test_lo_usan_las_tres_casillas(self):
        assert "pesoDelArchivo(f.size)" in _funcion("armarElegido")
        assert "pesoDelArchivo(f.size)" in _funcion("actaxElegido")
        assert "pesoDelArchivo(peso)" in HTML


class TestLaGuia:
    def _seccion(self) -> str:
        i = GUIA.index("### 3.7 Conciliaciones")
        return GUIA[i : GUIA.index("### 3.8", i)]

    def test_el_paso_2_es_la_hoja_de_trabajo(self):
        s = self._seccion()
        assert "Suba los Excel de los radicados" not in s
        assert "En la **casilla 1** suba la **hoja de trabajo**" in s
        assert "**casilla 3:** las mallas de la entidad" in s

    def test_los_tipos_de_mesa_estan_todos(self):
        assert "Circular 030 y Otro" in self._seccion()

    def test_dice_lo_de_las_lineas_sin_decidir(self):
        assert "sin decidir" in self._seccion()
