"""Los arreglos de «6 · Consultar», vistos desde la pantalla (11-11-2026).

Yesid: «dale, arregle los diez y siga con Informes». Estas pruebas leen la
página y EJECUTAN sus funciones (con Node y una pantalla de mentira): que cada
rol vea solo lo que puede usar, que la malla diga de cuándo es, que el
buscador de material pida la entidad, que las normas salgan con su texto y su
vigencia, y que un fallo del motor no parezca «sin resultados».

Lo que hace el motor por detrás lo cuidan:
- tests/test_api/test_lo_subido_a_mano_no_va_al_servidor.py
- tests/test_api/test_consultar_malla_material_y_tarifas.py
- tests/test_services/test_biblioteca_normas.py
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
V2_BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
V2_EMBEBIDAS = (RAIZ / "static" / "v2" / "v2-embebidas.js").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    m = re.search(r"(?:async )?function " + re.escape(nombre) + r"\(", HTML)
    assert m, f"no está la función {nombre}"
    return HTML[m.start() : HTML.index("\n}\n", m.start()) + 3]


def _panel(ident: str) -> str:
    i = HTML.index(f'<div class="panel" id="{ident}">')
    j = HTML.index('<div class="panel" id="', i + 10)
    return HTML[i:j]


def _lo_que_se_ve(html: str) -> str:
    """Sin los comentarios: ahí se cuenta cómo era antes, con sus palabras."""
    return re.sub(r"<!--.*?-->", "", html, flags=re.S)


def _node(codigo: str):
    """Corre el código y devuelve lo último que imprimió, leído como JSON."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(["node", "-e", codigo], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


# Lo mínimo de la página para ejecutar sus funciones fuera del navegador.
_BASE = (
    "var _cajas = {};"
    "function _caja(id){ return _cajas[id] = _cajas[id] || {id: id, innerHTML: '', textContent: '',"
    " value: '', hidden: false, disabled: false, dataset: {}, style: {}, className: '',"
    " classList: {toggle: function(){}, contains: function(){ return false; }},"
    " querySelectorAll: function(){ return []; }, focus: function(){ _cajas._foco = id; },"
    " getAttribute: function(){ return null; } }; }"
    "var document = {getElementById: _caja, querySelector: function(){ return null; },"
    " querySelectorAll: function(){ return []; }};"
    "var window = {}; var localStorage = {getItem: function(){ return null; }};"
    "var _avisos = []; function toast(t, c, tipo){ _avisos.push([t, c, tipo]); }"
    "function authH(){ return {}; }"
    "function fmtNum(v){ return Number(v || 0).toLocaleString('es-CO', {maximumFractionDigits: 0}); }"
    "function fmtCOP(v){ return '$ ' + fmtNum(v); }"
    "function fmtFechaCorta(v){ return String(v || '—'); }"
    "function etiquetaEntidad(n){ return n; }"
    "function _servidorNoDisponible(e){ return e === 502 || e === 503; }"
    "function _paArg(v){ return String(v || '').replace(/['\"\\\\]/g, ''); }"
)


def _con(*funciones: str) -> str:
    return _BASE + "".join(_funcion(f) for f in funciones)


# ─── 1. Las fechas y los avisos ──────────────────────────────────────────────


class TestLasFechasYLosAvisos:
    def test_la_fecha_no_se_corre_un_dia(self):
        """new Date('2026-07-28') es la medianoche de Londres: en Colombia
        todavía es el 27. La malla escribía «2026-07-28» tal cual."""
        r = _node(
            "process.env.TZ = 'America/Bogota';"
            + _funcion("fmtDia")
            + "console.log(JSON.stringify([fmtDia('2026-07-28'), fmtDia('2026-01-01T00:00:00'),"
            " fmtDia(''), fmtDia(null), fmtDia('ayer')]));"
        )
        assert r == ["28-07-2026", "01-01-2026", "—", "—", "ayer"]

    def test_un_fallo_se_dice_en_palabras(self):
        r = _node(
            _con("quePasoConElPedido") + "console.log(JSON.stringify({"
            " sesion: quePasoConElPedido(null, 401), permiso: quePasoConElPedido(null, 403),"
            " caido: quePasoConElPedido(null, 503), otro: quePasoConElPedido(null, 500),"
            " red: quePasoConElPedido(new TypeError('Failed to fetch')),"
            " suyo: quePasoConElPedido(null, 400, 'El ZIP no trae ningún archivo.'),"
            " lista: quePasoConElPedido(null, 422, [{msg: 'x'}]) }));"
        )
        assert r["sesion"] == "Su sesión venció. Vuelva a entrar y repita."
        assert r["permiso"] == "Su usuario no tiene permiso para esto."
        assert "caído o reiniciándose" in r["caido"]
        assert "(500)" in r["otro"] and "avise a sistemas" in r["otro"]
        assert r["red"].startswith("No hubo conexión con el motor")
        assert r["suyo"] == "El ZIP no trae ningún archivo."
        # Un detalle que no es texto nunca sale como «[object Object]».
        assert "object" not in r["lista"]
        for texto in r.values():
            assert "Failed to fetch" not in texto and not texto.startswith("Error ")


# ─── 2. Cada rol ve lo que puede usar ────────────────────────────────────────


class TestCadaRolVeLoQuePuedeUsar:
    def test_lo_que_cambia_algo_esta_marcado(self):
        soportes = _panel("p-soportes")
        assert re.search(r'id="sop-reindexar"[^>]*data-no-consulta="1"', soportes)
        assert re.search(r'id="sop-subir"[^>]*data-no-consulta="1"', soportes)
        contratos = _panel("p-contratos")
        assert re.search(r'id="ctr-share-releer"[^>]*data-no-consulta="1"', contratos)
        assert re.search(r'id="cm-btn-guardar"[^>]*data-solo-coordinacion="1"', contratos)
        # Los dos cuadros de carga de tarifas, solo coordinación.
        assert (
            contratos.count(
                'class="form-card" style="margin-bottom:1rem;" data-solo-coordinacion="1"'
            )
            == 2
        )

    def test_la_funcion_de_permisos_esconde_lo_marcado(self):
        codigo = (
            "var marcados = {coord: [{style: {}}], consulta: [{style: {}}], admin: [{style: {}}]};"
            "var document = {querySelectorAll: function(sel){"
            " if(sel.indexOf('solo-coordinacion') >= 0) return marcados.coord;"
            " if(sel.indexOf('no-consulta') >= 0) return marcados.consulta;"
            " if(sel.indexOf('solo-admin') >= 0) return marcados.admin; return []; }};"
            "var window = {}; var localStorage = {getItem: function(){ return null; }};"
            + _funcion("esDeCoordinacion")
            + _funcion("aplicarPermisosDelMenu")
            + "var salida = {};"
            "['VIEWER', 'AUDITOR', 'COORDINADOR', 'SUPER_ADMIN'].forEach(function(rol){"
            " window.USER_ROL = rol; aplicarPermisosDelMenu();"
            " salida[rol] = [marcados.coord[0].style.display, marcados.consulta[0].style.display]; });"
            "console.log(JSON.stringify(salida));"
        )
        assert _node(codigo) == {
            "VIEWER": ["none", "none"],
            "AUDITOR": ["none", ""],
            "COORDINADOR": ["", ""],
            "SUPER_ADMIN": ["", ""],
        }

    def test_los_datos_del_contrato_son_de_solo_lectura_para_quien_no_es_coordinacion(self):
        codigo = (
            _BASE + "var campos = [{disabled: false}, {disabled: false}];"
            "_caja('ctr-meta-form').querySelectorAll = function(){ return campos; };"
            "var _clase = null; _caja('ctr-meta-form').classList.toggle = function(c, v){ _clase = v; };"
            + _funcion("esDeCoordinacion")
            + _funcion("ctrMetaSoloLectura")
            + "var salida = {};"
            "['AUDITOR', 'VIEWER', 'COORDINADOR'].forEach(function(rol){ window.USER_ROL = rol;"
            " var puede = ctrMetaSoloLectura();"
            " salida[rol] = [puede, campos[0].disabled, _clase, _caja('ctr-meta-quien').textContent]; });"
            "console.log(JSON.stringify(salida));"
        )
        r = _node(codigo)
        for rol in ("AUDITOR", "VIEWER"):
            assert r[rol][:3] == [False, True, True]
            assert "coordinación" in r[rol][3] and "consultar" in r[rol][3]
        assert r["COORDINADOR"][:3] == [True, False, False]

    def test_guardar_no_llama_al_motor_si_no_es_de_coordinacion(self):
        """Antes el gestor llenaba todo y el motor le contestaba dos avisos."""
        codigo = (
            _BASE
            + "var llamadas = 0; function fetch(){ llamadas++; return Promise.resolve({ok: true}); }"
            "window.USER_ROL = 'AUDITOR'; _caja('ctr-meta-eps').value = 'EPS FICTICIA';"
            "var CTR_META_CAMPOS = [];"
            + _funcion("esDeCoordinacion")
            + _funcion("ctrMetaVal")
            + _funcion("ctrMetaGuardar")
            + "ctrMetaGuardar().then(function(){ console.log(JSON.stringify([llamadas, _avisos])); });"
        )
        llamadas, avisos = _node(codigo)
        assert llamadas == 0
        assert avisos == [
            [
                "Lo guarda coordinación",
                "Su usuario puede consultar estos datos, pero no cambiarlos.",
                "warning",
            ]
        ]

    def test_la_ia_de_las_clausulas_no_tiene_boton(self):
        assert "subirContratoPDF" not in HTML
        assert "Subir PDF del contrato" not in HTML
        assert "defensa inatacable" not in HTML
        assert "/pdf'" not in _panel("p-contratos")
        assert "Leer un contrato nuevo con IA está apagado" in _panel("p-contratos")


# ─── 3. Soportes ─────────────────────────────────────────────────────────────


class TestSoportesYaNoHablaDeLaNube:
    def test_sin_las_palabras_de_antes(self):
        panel = _lo_que_se_ve(_panel("p-soportes"))
        for vieja in ("Render", "Jump-box", "MOTOR_TOKEN", "MOTOR_URL", "scheduler", "Último build", "Raíz accesible", "Indexador", "CIFS"):  # fmt: skip
            assert vieja not in panel, vieja
        for nueva in ("Índice de soportes", "Volver a armar el índice", "Buscar soportes"):
            assert nueva in panel

    def test_los_botones_van_bien_dibujados(self):
        """«Reindexar ahora», «Buscar» y «Consultar» tenían `btn-primary` sin
        `btn`: salían cuadrados y con el texto pegado al borde."""
        for ident in ("p-soportes", "p-normas", "p-malla"):
            panel = _panel(ident)
            assert not re.search(r'class="btn-(primary|secondary)"', panel), ident
        assert re.search(r'class="btn btn-primary"[^>]*id="sop-buscar"|id="sop-buscar"[^>]*class="btn btn-primary"', _panel("p-soportes"))  # fmt: skip
        assert re.search(r'class="btn btn-primary" id="cn-buscar"', _panel("p-normas"))

    def test_se_busca_por_factura_por_envio_y_por_entidad(self):
        cuerpo = _funcion("buscarSoportesFactura")
        assert "/soportes-auto/factura/" in cuerpo and "/soportes-auto/buscar?q=" in cuerpo
        assert "envío" in _panel("p-soportes") and "entidad" in _panel("p-soportes")

    def test_abrir_pide_el_envio_y_no_manda_la_ruta(self):
        cuerpo = _funcion("abrirSoporte")
        assert "/soportes-auto/archivo" in cuerpo
        assert "env=" in cuerpo and "nombre=" in cuerpo
        assert "ruta=" not in cuerpo, "la ruta del disco nunca viaja desde la pantalla"

    def test_el_resumen_del_zip_dice_que_paso(self):
        codigo = (
            _con("_sopAviso", "_sopResumenDelZip")
            + "function escHtml(s){ return String(s).replace(/</g, '&lt;'); }"
            "var h = _sopResumenDelZip({guardados: 2, ignorados_iguales: 1, a_la_vista: 3,"
            " facturas: ['HUS900050'], renombrados: [{rel: 'FACTURA_HUS900050/FEV.pdf', quedo: 'FEV_HUS900050.pdf'}],"
            " rechazados: [{rel: 'documentos/x.pdf', motivo: 'sin_factura', por_que: 'ni el archivo ni su carpeta dicen de qué factura es'}]});"
            "console.log(JSON.stringify(h));"
        )
        h = _node(codigo)
        assert "FEV_HUS900050.pdf" in h and "documentos/x.pdf" in h
        assert "ni el archivo ni su carpeta dicen de qué factura es" in h
        assert "sin_factura" not in h, "la clave interna no se le muestra a la persona"
        assert "Extraccion completa" not in h


# ─── 4. La malla ─────────────────────────────────────────────────────────────

_MALLA = {
    "fecha_malla": "2026-07-28",
    "dias_de_la_malla": 106,
    "evaluado_en": "2026-11-11",
    "dias_aviso": 60,
    "total": 4,
    "vencidos": [
        {"pagador": "EPS UNO", "nombre_malla": "EPS UNO", "numero": "A-1", "desde": "2025-01-01", "hasta": "2026-03-31", "dias": -225, "vencio_despues_de_la_malla": False, "tarifa_texto": "SOAT"},
        {"pagador": "EPS DOS", "nombre_malla": "EPS DOS", "numero": "B-2", "desde": "2025-08-01", "hasta": "2026-08-31", "dias": -72, "vencio_despues_de_la_malla": True, "tarifa_texto": "SOAT"},
    ],
    "por_vencer": [],
    "vigentes": [{"pagador": "EPS TRES", "nombre_malla": "EPS TRES", "numero": "C-3", "desde": "2026-04-15", "hasta": "2027-04-14", "tarifa_texto": "SOAT"}],
    "indeterminados": [{"pagador": "EPS CUATRO", "nombre_malla": "EPS CUATRO", "numero": "", "desde": "2025-01-01", "hasta": None, "tarifa_texto": "SOAT"}],
}  # fmt: skip


def _pintar_malla() -> dict:
    codigo = (
        _con("fmtDia", "mallaFiltrar", "_mallaCoincide", "mallaLista", "mallaPintar")
        + "function escHtml(s){ return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;'); }"
        f"var MALLA = {json.dumps(_MALLA)}; var MALLA_UI = {{filtro: '', q: ''}};"
        "mallaPintar();"
        "console.log(JSON.stringify({sub: _caja('malla-sub').textContent, cards: _caja('malla-cards').innerHTML,"
        " listas: _caja('malla-listas').innerHTML, sel: _caja('malla-dia-pagador').innerHTML}));"
    )
    return _node(codigo)


class TestLaMallaDiceDeCuandoEs:
    def test_el_titular_dice_la_fecha_y_los_dias(self):
        r = _pintar_malla()
        assert r["sub"].startswith("Según la malla de Contratación del 28-07-2026 (hace 106 días)")
        assert "revisada el" not in r["sub"] and "2026-11-11" not in r["sub"]
        assert "después de esa fecha no está aquí" in r["sub"]

    def test_los_que_vencieron_despues_van_aparte(self):
        r = _pintar_malla()
        assert "Vencieron después de la malla · 1" in r["listas"]
        assert "Vencidos · 1" in r["listas"]
        assert "Confirme con Contratación antes de darlos por vencidos" in r["listas"]
        assert "ya no protegen la facturación" not in r["cards"] + r["listas"]
        despues = r["listas"].split("Vencieron después de la malla · 1")[1].split("<h3")[0]
        assert "EPS DOS" in despues and "EPS UNO" not in despues

    def test_las_fechas_van_dia_mes_ano(self):
        listas = _pintar_malla()["listas"]
        assert "01-01-2025 a 31-03-2026" in listas
        assert "sin fecha" in listas
        assert "2026-03-31" not in listas and "→" not in listas

    def test_el_desplegable_de_que_regia_trae_los_pagadores(self):
        sel = _pintar_malla()["sel"]
        assert (
            sel.index("EPS CUATRO")
            < sel.index("EPS DOS")
            < sel.index("EPS TRES")
            < sel.index("EPS UNO")
        )
        assert "/malla/vigente?pagador=" in _funcion("mallaQueRegia")
        assert 'id="malla-dia-fecha" type="date"' in _panel("p-malla")

    def test_las_tarjetas_de_contratos_dicen_lo_que_dice_la_malla(self):
        codigo = (
            _BASE + "function Sel(){ this.value = ''; this.options = []; this._h = ''; }"
            "Object.defineProperty(Sel.prototype, 'innerHTML', {get: function(){ return this._h; },"
            " set: function(v){ this._h = v; }});"
            "_cajas['eps-sel'] = new Sel(); _cajas['h-eps'] = new Sel();"
            "function avisarNoCargo(){} var PA_GUIA = null;"
            "function escHtml(s){ return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;'); }"
            "function fetch(url){ return Promise.resolve({ok: true, json: function(){ return Promise.resolve("
            " url.indexOf('eps-seleccionables') >= 0 ? [] : ["
            " {eps: 'EPS UNO', detalles: 'Contrato A', malla: {estado: 'vigente', texto: 'rige hasta el 14-04-2027', numero: 'C-3'}},"
            " {eps: 'OTRA / SIN DEFINIR', detalles: '', malla: {estado: 'no_esta', texto: 'no aparece en la malla', numero: ''}},"
            " {eps: 'EPS <b>DOS</b>', detalles: 'x', malla: {estado: 'por_confirmar', texto: 'venció el 31-08-2026, después de la fecha de la malla', numero: ''}},"
            " {eps: 'EPS VIEJA', detalles: 'sin dato de malla'}]); }}); }"
            + HTML[HTML.index("async function loadContratos(){") :].split("\n}\n", 1)[0]
            + "\n}\n"
            "loadContratos().then(function(){ console.log(JSON.stringify({grid: _caja('contratos-grid').innerHTML,"
            " n: _caja('n-contratos').textContent, filtro: _cajas['h-eps'].innerHTML})); });"
        )
        r = _node(codigo)
        assert r["n"] == "3", "«OTRA / SIN DEFINIR» no es un contrato y no se cuenta"
        assert "SIN DEFINIR" not in r["grid"]
        assert "SIN DEFINIR" in r["filtro"], "en el filtro de Historial sí sigue"
        assert "rige hasta el 14-04-2027" in r["grid"] and "contrato C-3" in r["grid"]
        assert "es-probado" in r["grid"] and "es-revisar" in r["grid"]
        assert "EPS &lt;b>DOS&lt;/b>" in r["grid"], "el nombre de la entidad va escapado"
        assert r["grid"].count('class="contrato-malla"') == 2, (
            "sin dato de malla no se inventa la línea"
        )
        assert "Contratos vigentes" not in _lo_que_se_ve(_panel("p-contratos"))
        assert "Contratos cargados en el motor" in _panel("p-contratos")


# ─── 5. El material de osteosíntesis ─────────────────────────────────────────


class TestElMaterialPideLaEntidad:
    def test_sin_entidad_no_se_llama_al_motor(self):
        codigo = (
            _BASE
            + "var llamadas = []; function fetch(u){ llamadas.push(u); return Promise.resolve({ok: true, json: function(){ return Promise.resolve({}); }}); }"
            + _funcion("quePasoConElPedido")
            + _funcion("maosFecha")
            + _funcion("maosEntidad")
            + _funcion("maosPedirEntidad")
            + _funcion("maosPintarDefensa")
            + _funcion("maosDefensa")
            + "function escHtml(s){ return String(s); }"
            "maosDefensa('FMO00482').then(function(){"
            " var antes = llamadas.length; _caja('maos-eps').value = 'COOSALUD';"
            " return maosDefensa('FMO00482').then(function(){"
            "  console.log(JSON.stringify({antes: antes, despues: llamadas, aviso: _avisos[0], pide: _caja('maos-defensa').innerHTML, foco: _cajas._foco})); }); });"
        )
        r = _node(codigo)
        assert r["antes"] == 0
        assert r["aviso"][0] == "Falta la entidad" and r["foco"] == "maos-eps"
        assert r["despues"] == ["/maos/defensa/FMO00482?eps=COOSALUD"]

    @pytest.mark.parametrize(
        ("datos", "debe_decir"),
        [
            ({"comunicada": True, "entidad": "NUEVA EPS"}, "Dice que la resolución se le comunicó por correo el 10 de marzo de 2026: NUEVA EPS está entre los destinatarios"),
            ({"comunicada": False, "por_que_no": "no_es_destinataria", "entidad": "COOSALUD"}, "No dice que la resolución se le comunicó por correo: COOSALUD no está entre los destinatarios"),
            ({"comunicada": False, "por_que_no": "otra_resolucion", "entidad": "NUEVA EPS"}, "ese correo llevó la Resolución 100 de 2026, y para la fecha consultada rige otra"),
        ],
    )  # fmt: skip
    def test_el_parrafo_dice_si_afirma_el_correo_y_por_que(self, datos, debe_decir):
        datos = {
            **datos,
            "defensa": "EL MATERIAL <b>X</b>",
            "fecha_del_correo": "10 de marzo de 2026",
        }
        codigo = (
            _BASE
            + _funcion("maosPintarDefensa")
            + "function escHtml(s){ return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;'); }"
            f"maosPintarDefensa({json.dumps(datos)}); console.log(JSON.stringify(_caja('maos-defensa').innerHTML));"
        )
        h = _node(codigo)
        assert debe_decir in h
        assert f"Párrafo para la respuesta a {datos['entidad']}" in h
        assert "EL MATERIAL &lt;b>X&lt;/b>" in h

    def _buscar(
        self, respuesta: dict, estado: int = 200, q: str = "tornillo cortical 3.5", eps: str = ""
    ) -> dict:
        codigo = (
            _BASE
            + "var pedidos = []; function fetch(u){ pedidos.push(u); return Promise.resolve({ok: %s, status: %d,"
            " json: function(){ return Promise.resolve(%s); }}); }" % ("true" if estado < 400 else "false", estado, json.dumps(respuesta))
            + "function escHtml(s){ return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;'); }"
            + "var MAOS = {q: '', todos: false};"
            + "".join(_funcion(f) for f in ("quePasoConElPedido", "maosFecha", "maosEntidad", "_maosError", "maosPedirEntidad", "maosPintarDefensa", "maosBuscar"))
            + f"_caja('maos-q').value = {json.dumps(q)}; _caja('maos-eps').value = {json.dumps(eps)};"
            "maosBuscar().then(function(){ console.log(JSON.stringify({h: _caja('maos-resultado').innerHTML, defensa: _caja('maos-defensa').innerHTML, pedidos: pedidos})); });"
        )  # fmt: skip
        return _node(codigo)

    def test_la_tabla_trae_el_juego_y_dice_cuantos_hay(self):
        filas = [
            {"codigo": f"FMO{i:05d}", "descripcion": "TORNILLO <CORTICAL>", "precio": 38800 + i, "seccion": "PLACA DE CLAVÍCULA", "grupo": "02 · MIEMBRO SUPERIOR"}
            for i in range(20)
        ]  # fmt: skip
        r = self._buscar(
            {
                "encontrado": True,
                "por": "descripcion",
                "resolucion": "Resolución No. 100 de 2026",
                "resultados": filas,
                "total": 24,
            }
        )
        assert "Juego al que pertenece" in r["h"]
        assert "PLACA DE CLAVÍCULA" in r["h"] and "02 · MIEMBRO SUPERIOR" in r["h"]
        assert "Se muestran 20 de 24" in r["h"] and "Ver los 24" in r["h"]
        assert "TORNILLO &lt;CORTICAL>" in r["h"]
        assert r["pedidos"] == ["/maos/buscar?q=tornillo%20cortical%203.5"]

    def test_un_fallo_del_motor_no_es_sin_resultados(self):
        r = self._buscar({"detail": "x"}, estado=500)
        assert "Sin resultados" not in r["h"] and 'role="alert"' in r["h"]
        r = self._buscar({}, q="a")
        assert "Escriba al menos dos letras" in r["h"] and r["pedidos"] == []

    def test_por_codigo_sin_entidad_no_muestra_el_parrafo(self):
        ficha = {
            "codigo": "FMO00482",
            "descripcion": "TORNILLO",
            "precio": 91800,
            "seccion": "S",
            "grupo": "G",
        }
        cuerpo = {"encontrado": True, "por": "codigo", "resolucion": "R", "resultados": [ficha], "total": 1, "defensa": "EL MATERIAL…", "entidad": "", "comunicada": False, "por_que_no": "sin_entidad"}  # fmt: skip
        r = self._buscar(cuerpo, q="FMO00482")
        assert "escriba arriba la entidad" in r["defensa"] and "EL MATERIAL…" not in r["defensa"]
        r = self._buscar(
            {**cuerpo, "entidad": "NUEVA EPS", "comunicada": True, "por_que_no": ""},
            q="FMO00482",
            eps="NUEVA EPS",
        )
        assert "EL MATERIAL…" in r["defensa"] and "eps=NUEVA%20EPS" in r["pedidos"][0]

    def test_los_avisos_van_de_usted(self):
        for viejo in ("Probá", "Verificá", "Seleccionalo"):
            assert viejo not in HTML, viejo


# ─── 6. Las tarifas a mano ───────────────────────────────────────────────────


class TestLaTablaDeTarifas:
    def _cargar(self, rol: str, total: int, filas: int, estado: int = 200) -> dict:
        tarifas = [
            {"id": i, "eps": "EPS <X>", "codigo_cups": "890201", "valor_pactado": 1000, "tipo_tarifa": "VALOR_FIJO"}
            for i in range(filas)
        ]  # fmt: skip
        codigo = (
            _BASE + f"window.USER_ROL = {json.dumps(rol)};"
            "function escHtml(s){ return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;'); }"
            "function fetch(u){ if(u.indexOf('/stats') >= 0) return Promise.resolve({ok: true, json: function(){"
            f" return Promise.resolve({{total_activas: {total}, por_eps: [{{eps: 'EPS X', cantidad: {total}}}]}}); }}}});"
            f" return Promise.resolve({{ok: {'true' if estado < 400 else 'false'}, status: {estado},"
            f" headers: {{get: function(){{ return '{total}'; }}}},"
            f" json: function(){{ return Promise.resolve({json.dumps(tarifas) if estado < 400 else '{}'}); }}}}); }}"
            + "var TAR_TOPE = 500;"
            + "".join(
                _funcion(f) for f in ("esDeCoordinacion", "quePasoConElPedido", "cargarTarifas")
            )
            + "cargarTarifas().then(function(){ console.log(JSON.stringify({stats: _caja('tar-stats').innerHTML,"
            " body: _caja('tar-body').innerHTML, aviso: _caja('tar-solo-coordinacion').hidden})); });"
        )
        return _node(codigo)

    def test_dice_que_muestra_500_de_22002(self):
        r = self._cargar("COORDINADOR", 22002, 500)
        assert "<b>22.002</b> tarifas cargadas" in r["stats"]
        assert "Se muestran 500 de 22.002" in r["stats"]
        assert "filtre por entidad o por código" in r["stats"]

    def test_cuando_caben_todas_no_dice_nada_de_mas(self):
        r = self._cargar("COORDINADOR", 3, 3)
        assert "Se muestran" not in r["stats"] and "<b>3</b> tarifas cargadas" in r["stats"]

    def test_archivar_solo_le_sale_a_coordinacion(self):
        assert "eliminarTarifa(" in self._cargar("COORDINADOR", 3, 3)["body"]
        for rol in ("AUDITOR", "VIEWER"):
            r = self._cargar(rol, 3, 3)
            assert "eliminarTarifa(" not in r["body"] and "Archivar" not in r["body"]
            assert r["aviso"] is False, "el aviso «las carga coordinación» va a la vista"
        assert self._cargar("COORDINADOR", 3, 3)["aviso"] is True

    def test_sin_tarifas_y_con_error(self):
        assert "Todavía no hay tarifas cargadas." in self._cargar("AUDITOR", 0, 0)["body"]
        r = self._cargar("AUDITOR", 0, 0, estado=500)
        assert "Error 500" not in r["body"] and "(500)" in r["body"]

    def test_los_textos_internos_se_fueron(self):
        assert "soft-delete" not in HTML
        assert "alert('Sesión expirada')" not in _funcion("cargarTarifas")


# ─── 7. Tarifas y normas: dos pestañas ───────────────────────────────────────


class TestTarifasYNormasSonDosPestanas:
    def test_el_menu_tiene_la_familia(self):
        assert "{ t: 'Tarifas y normas', ids: ['consulta-normativa', 'normas'], pestanas: ['Liquidador de tarifas', 'Normas'] }" in V2_BASE  # fmt: skip
        assert (
            "{ id: 'normas', g: 'consultar', t: 'Normas', ico: 'libro', todos: true, prueba: true }"
            in V2_BASE
        )
        # El nombre de antes ya no es el de ningún botón (queda en un comentario).
        assert "t: 'Normatividad (Res. 2284)'" not in V2_BASE
        assert "'Normatividad (Res. 2284)'" not in V2_EMBEBIDAS
        assert re.search(r"^\s{4}libro: '<path", V2_BASE, flags=re.M), "el dibujo «libro» no está"

    def test_la_pantalla_nueva_abre_la_de_siempre(self):
        assert "normas: 'Normas'," in V2_EMBEBIDAS
        assert '<div class="panel" id="p-normas">' in HTML
        assert ".panel.active#p-normas," in HTML
        assert "if(id==='normas')" in _funcion("tab")

    def test_un_panel_sin_boton_en_el_menu_de_siempre_se_abre_igual(self):
        """«Normas» no tiene botón en el menú de la página de siempre (que ya
        no se ve): el buscador rápido y el enlace del dictamen la abren igual."""
        codigo = (
            "var abiertos = []; function tab(b, id){ abiertos.push(id); }"
            "function sidebarTab(){ abiertos.push('por-el-boton'); }"
            "var PANEL_ALIAS = {tarifas: 'contratos'};"
            "var document = {querySelector: function(){ return null; },"
            " getElementById: function(id){ return id === 'p-normas' ? {} : null; }};"
            # 16-12-2026: irAPanel busca el botón con snBotonDe (la CSP, #1538).
            + _funcion("snPantallaDe")
            + _funcion("snBotonDe")
            + _funcion("irAPanel")
            + "console.log(JSON.stringify([irAPanel('normas'), irAPanel('no-existe'), abiertos]));"
        )
        assert _node(codigo) == [True, False, ["normas"]]
        assert "irAPanel('normas')" in HTML

    def test_la_ve_tambien_el_de_solo_consulta(self):
        """En el menú nuevo, `todos: true` sin `sinConsulta`; y la ruta que
        busca ya no exige ser gestor (lo cuida test_consulta_normativa)."""
        linea = next(x for x in V2_BASE.splitlines() if "id: 'normas'" in x)
        assert "todos: true" in linea and "sinConsulta" not in linea

    def test_el_dictamen_lleva_a_normas_con_la_norma_buscada(self):
        js = (RAIZ / "static" / "sinac-analizar-pro.js").read_text(encoding="utf-8")
        assert "Ver el texto en Normas" in js and "window.cnEjemplo(cita)" in js
        assert "consulta-normativa" not in js

    def _tarjeta(self, res: dict) -> str:
        codigo = (
            _BASE
            + "function escHtml(s){ return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/\"/g,'&quot;'); }"
            + "".join(_funcion(f) for f in ("_cnAviso", "_cnEstado", "_cnTarjeta"))
            + f"console.log(JSON.stringify(_cnTarjeta({json.dumps(res)}, 0)));"
        )
        return _node(codigo)

    def test_la_tarjeta_de_un_articulo(self):
        h = self._tarjeta(
            {"norma": "Ley 1438 de 2011", "articulo": "57", "articulo_rotulo": "Art. 57", "titulo": "Trámite de glosas",
             "texto": "Las entidades… veinte (20) días hábiles", "texto_es_literal": True, "aplicacion": "El que más usa el motor",
             "vigente": True, "estado": "Vigente", "derogada": "", "verificada": "25-08-2026 fuente oficial", "notas": "", "num_articulos": 6}
        )  # fmt: skip
        assert "Ley 1438 de 2011 · Art. 57" in h and "Texto del artículo" in h
        assert "veinte (20) días hábiles" in h and "Para qué sirve al contestar una glosa" in h
        assert "es-probado" in h and "Verificada: 25-08-2026 fuente oficial" in h
        assert "Copiar el texto" in h

    def test_la_tarjeta_de_una_norma_que_ya_no_rige(self):
        h = self._tarjeta(
            {"norma": "Resolución 2275 de 2023 (MinSalud)", "articulo": None, "articulo_rotulo": "", "titulo": "FEV + RIPS",
             "texto": "Facturación electrónica", "texto_es_literal": False, "aplicacion": "", "vigente": False,
             "estado": "No vigente", "derogada": "La derogó la Resolución 948 del 14 de mayo de 2026.", "verificada": "", "notas": "", "num_articulos": 0}
        )  # fmt: skip
        assert "es-contradicho" in h and "No vigente" in h
        assert "La derogó la Resolución 948 del 14 de mayo de 2026." in h
        assert h.index("La derogó") < h.index("Lo que el motor tiene de esta norma"), (
            "lo de la vigencia va antes"
        )
        assert "Copiar el texto" not in h, (
            "lo que no es el texto de la norma no se ofrece para copiar"
        )

    def test_lo_que_viene_del_motor_va_escapado(self):
        h = self._tarjeta(
            {"norma": "<img src=x onerror=alert(1)>", "articulo": None, "articulo_rotulo": "", "titulo": "<script>x</script>",
             "texto": "<b>t</b>", "texto_es_literal": False, "aplicacion": "<i>a</i>", "vigente": None, "estado": "",
             "derogada": "", "verificada": "", "notas": "<u>n</u>", "num_articulos": 0}
        )  # fmt: skip
        assert (
            "<img" not in h
            and "<script" not in h
            and "<b>t" not in h
            and "<i>a" not in h
            and "<u>n" not in h
        )

    def test_buscar_dice_lo_que_el_motor_no_tiene(self):
        codigo = (
            _BASE
            + "function escHtml(s){ return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;'); }"
            "var CN_ULTIMOS = []; var cuerpo = null;"
            "function fetch(u, o){ cuerpo = JSON.parse(o.body); return Promise.resolve({ok: true, status: 200, json: function(){"
            " return Promise.resolve({resultados: [], total_encontrados: 0, nota: 'El motor no tiene «ley 9999» entre sus normas verificadas.', aviso: 'Son las normas que usa el motor.'}); }}); }"
            + "".join(
                _funcion(f)
                for f in (
                    "quePasoConElPedido",
                    "_cnAviso",
                    "_cnEstado",
                    "_cnTarjeta",
                    "consultarNormativa",
                )
            )
            + "_caja('cn-pregunta').value = '  ley 9999  ';"
            "consultarNormativa().then(function(){ console.log(JSON.stringify({h: _caja('cn-resultados').innerHTML, cuerpo: cuerpo})); });"
        )
        r = _node(codigo)
        assert r["cuerpo"] == {"pregunta": "ley 9999", "limite": 8}
        assert "El motor no tiene «ley 9999»" in r["h"]
        assert "El motor no tiene una norma que conteste eso" in r["h"]
        assert "Son las normas que usa el motor." in r["h"]

    def test_sin_pregunta_no_se_llama_al_motor(self):
        codigo = (
            _BASE
            + "function escHtml(s){ return String(s); } var CN_ULTIMOS = []; var llamadas = 0;"
            "function fetch(){ llamadas++; return Promise.resolve({ok: true, json: function(){ return Promise.resolve({}); }}); }"
            + "".join(_funcion(f) for f in ("quePasoConElPedido", "_cnAviso", "consultarNormativa"))
            + "_caja('cn-pregunta').value = '   ';"
            "consultarNormativa().then(function(){ console.log(JSON.stringify([llamadas, _caja('cn-resultados').innerHTML])); });"
        )
        llamadas, h = _node(codigo)
        assert llamadas == 0 and "Escriba una pregunta" in h


# ─── 8. El saludo, solo en Analizar ──────────────────────────────────────────


class TestElSaludoSoloEnAnalizar:
    def test_dentro_de_la_pagina_nueva_espera_a_analizar(self):
        codigo = (
            "var abierto = {id: 'p-contratos'};"
            "var document = {querySelector: function(){ return abierto; }};"
            "var window = {EMBEBIDA: {activa: true}}; var EMBEBIDA = window.EMBEBIDA;"
            + _funcion("_saludoVaAqui")
            + "var r = [_saludoVaAqui()]; abierto = {id: 'p-analizar'}; r.push(_saludoVaAqui());"
            "abierto = null; r.push(_saludoVaAqui()); window.EMBEBIDA = null; r.push(_saludoVaAqui());"
            "console.log(JSON.stringify(r));"
        )
        assert _node(codigo) == [False, True, False, True]

    def test_al_abrir_analizar_sale_el_que_quedo_esperando(self):
        assert "if(id==='analizar' && window._saludoPendiente" in _funcion("tab")
        cuerpo = _funcion("iniciarCapaDeVida")
        assert cuerpo.count("_saludoVaAqui()") >= 2, (
            "se mira al entrar y otra vez cuando llega la respuesta"
        )

    def test_las_cifras_llevan_el_punto_de_miles(self):
        cuerpo = _funcion("iniciarCapaDeVida")
        assert "fmtNum(s.vencidas)" in cuerpo and "fmtNum(s.por_vencer)" in cuerpo
        assert "' + s.vencidas + '" not in cuerpo
