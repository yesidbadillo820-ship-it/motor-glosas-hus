"""La pantalla «Auditoría» después de la prueba y error (12-11-2026, PN-34).

Lo que se vio en la pantalla, y aquí se vigila que no vuelva:

- la lista de acciones ofrecía cinco, escritas a mano, y una («ELIMINAR») no la
  anotaba nadie; la de tablas, tres;
- la descarga armaba sus filtros aparte: con el mismo texto en la casilla, la
  pantalla decía «Sin registros» y el archivo traía renglones;
- la hora se cortaba del texto crudo, en hora universal;
- al usuario de consulta le salía el botón en el menú y adentro «Cannot read
  properties of undefined (reading 'length')»;
- coordinación y consulta veían «💾 Backup», que solo le sirve a administración,
  y el botón decía «backup completo de la BD»;
- la tabla no cabía a 1366: diez columnas, con el detalle cortado a la derecha;
- cuando el filtro no encontraba nada, el paginador viejo se quedaba.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
V2_BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")


def _panel() -> str:
    ini = HTML.index('<div class="panel" id="p-audit">')
    return HTML[ini : HTML.index("<!-- CONSULTA NORMATIVA -->", ini)]


def _guion() -> str:
    ini = HTML.index("// ─── REGISTRO DE ACTIVIDAD")
    return HTML[ini : HTML.index("// ─── INIT ─", ini)]


def _funcion(nombre: str) -> str:
    guion = _guion()
    m = re.search(r"(?:async )?function " + re.escape(nombre) + r"\s*\([^)]*\)\s*\{", guion)
    assert m, f"no está la función {nombre}"
    return guion[m.start() : guion.index("\n}\n", m.end()) + 3]


class TestElPanel:
    def test_dice_que_es(self):
        panel = _panel()
        assert "<h2>Registro de actividad</h2>" in panel
        assert "Quién hizo qué y cuándo" in panel
        assert "La hora es la de Bogotá" in panel

    @pytest.mark.parametrize(
        "pieza",
        [
            'id="audit-clase"',
            'id="audit-accion"',
            'id="audit-tabla"',
            'id="audit-usuario"',
            'id="audit-factura"',
            'id="audit-desde"',
            'id="audit-hasta"',
            'id="audit-resumen"',
            'id="audit-body"',
            'id="audit-pager"',
            "Quitar filtros",
            "Descargar en Excel",
        ],
    )
    def test_tiene_los_filtros_y_botones_nuevos(self, pieza):
        assert pieza in _panel()

    def test_las_listas_ya_no_van_escritas_a_mano(self):
        """Las cinco acciones y las tres tablas de antes: la lista sale del motor."""
        panel = _panel()
        for vieja in (
            'value="CREAR"',
            'value="ELIMINAR"',
            'value="DECISION_EPS"',
            'value="conciliaciones"',
        ):
            assert vieja not in panel, vieja
        assert "fetch('/audit/filtros'" in _guion()

    def test_cinco_columnas_y_no_diez(self):
        cabeza = re.search(r"<thead>(.*?)</thead>", _panel(), re.S).group(1)
        assert re.findall(r"<th>([^<]+)</th>", cabeza) == [
            "Fecha y hora",
            "Quién",
            "Qué hizo",
            "Sobre qué",
            "Detalle",
        ]

    def test_la_tabla_no_se_sale_de_la_pantalla(self):
        assert ".audit-tabla{width:100%;border-collapse:collapse;table-layout:fixed}" in HTML
        assert "overflow-wrap:anywhere" in HTML[HTML.index(".audit-tabla td{") :][:300]

    def test_ya_no_estan_los_botones_en_clave(self):
        panel = _panel()
        for viejo in (
            "📥 CSV",
            "💾 Backup",
            "backup completo",
            "audit log",
            "Ley 1581",
            "Habeas Data",
        ):
            assert viejo not in panel, viejo
        guion = _guion()
        for viejo in (
            "descargarAuditCsv",
            "descargarBackupDb",
            "backup completo de la BD",
            "BDs grandes",
        ):
            assert viejo not in guion, viejo

    def test_los_datos_en_json_son_solo_de_administracion_y_no_se_llaman_copia(self):
        boton = re.search(r'<button[^>]*id="audit-btn-datos"[^>]*>([^<]*)</button>', _panel())
        assert boton, "no está el botón de los datos"
        assert 'data-solo-admin="1"' in boton.group(0)
        assert boton.group(1) == "Descargar datos (JSON)"
        assert "No es la copia de seguridad" in boton.group(0)
        aviso = _funcion("descargarDatosDelMotor")
        assert "No es la copia de seguridad" in aviso
        assert "no se puede volver a cargar" in aviso
        assert "queda anotada" in aviso


class TestUnaSolaLecturaDeLosFiltros:
    def test_la_lista_y_el_excel_leen_los_mismos_filtros(self):
        """El defecto: cada uno armaba la dirección por su lado, con nombres distintos."""
        lista, excel = _funcion("loadAudit"), _funcion("descargarAuditExcel")
        assert "_auditEnLaDireccion(f)" in lista and "var f = _auditFiltros();" in lista
        assert "_auditEnLaDireccion(_auditFiltros())" in excel
        assert "/audit/export.xlsx" in excel
        # Nadie más arma parámetros del registro a mano.
        guion = _guion()
        for a_mano in ("usuario_email=", "'accion='", "'tabla='", "'usuario='"):
            assert a_mano not in guion, a_mano

    def test_los_filtros_son_los_que_el_motor_entiende(self):
        campos = re.findall(r"^\s+(\w+): _auditValor\(", _funcion("_auditFiltros"), re.M)
        assert campos == ["clase", "accion", "tabla", "usuario", "factura", "desde", "hasta"]
        ruta = (RAIZ / "app" / "api" / "routers" / "audit.py").read_text(encoding="utf-8")
        firma = ruta[ruta.index("def exportar_audit_excel(") :][:600]
        for campo in campos:
            assert f"{campo}: Optional[str]" in firma, campo

    def test_abre_con_los_cambios_y_no_con_todo(self):
        assert "_auditValor('audit-clase') || 'cambios'" in _funcion("_auditFiltros")
        assert '<option value="cambios">' in _panel()


class TestLaHoraYLasPalabras:
    def test_la_hora_no_se_corta_del_texto_crudo(self):
        guion = _guion()
        assert "substring(0,19)" not in guion and "substring(0, 19)" not in guion
        assert "a.cuando" in _funcion("_auditFila")

    def test_el_renglon_usa_lo_que_el_motor_ya_puso_en_claro(self):
        fila = _funcion("_auditFila")
        for campo in (
            "a.que_hizo",
            "a.sobre_que",
            "a.rol",
            "a.usuario_nombre",
            "a.factura",
            "a.detalle_en_claro",
        ):
            assert campo in fila, campo
        assert "ROL_COLORS" not in fila

    def test_todo_lo_que_viene_del_motor_se_escapa(self):
        fila = _funcion("_auditFila")
        sueltos = re.findall(r"\+ \(?a\.(?!id\b)\w+ \+", fila)
        assert not sueltos, sueltos


class TestCuandoElMotorDiceQueNo:
    def test_mira_la_respuesta_antes_de_leer_los_renglones(self):
        """Con un 403, `d.items` no existe: de ahí salía «Cannot read properties…»."""
        lista = _funcion("loadAudit")
        assert lista.index("if(!r.ok){") < lista.index("d.items.length")
        assert "Sin conexión" not in lista

    def test_dice_por_que_no(self):
        porque = _funcion("_auditPorQueNo")
        assert "r.status === 403" in porque
        assert "coordinación y de administración" in porque
        assert "d.detail" in porque

    def test_el_paginador_viejo_no_se_queda(self):
        aviso = _funcion("_auditAviso")
        assert "getElementById('audit-pager')" in aviso and "innerHTML = ''" in aviso
        assert ".audit-pager:empty{display:none}" in HTML

    def test_si_no_hay_en_la_clase_ofrece_buscar_en_todo(self):
        lista = _funcion("loadAudit")
        assert "d.total_en_todo" in lista and "auditVerTodo()" in lista

    def test_una_respuesta_que_llega_tarde_no_pisa_a_la_nueva(self):
        lista = _funcion("loadAudit")
        assert "var pedido = ++AUDIT.pedido;" in lista
        assert lista.count("pedido !== AUDIT.pedido") >= 2

    def test_avisa_si_el_excel_no_va_completo(self):
        excel = _funcion("descargarAuditExcel")
        assert "x-renglones" in excel and "x-total" in excel
        assert "total > van" in excel and "descargue por fechas" in excel


class TestQuienVeElBoton:
    def test_en_el_menu_nuevo_solo_coordinacion_y_administracion(self):
        renglon = re.search(r"\{ id: 'audit',[^}]*\}", V2_BASE).group(0)
        assert "quien: 'coord'" in renglon

    def test_en_el_menu_de_siempre_tambien(self):
        boton = re.search(
            r'<button class="sn-item"[^>]*data-tip="Registro de actividad"[^>]*>', HTML
        ).group(0)
        assert 'data-solo-coordinacion="1"' in boton


# ─── El renglón, pintado de verdad ─────────────────────────────────────────

_NODO = r"""
const fs = require('fs');
const html = fs.readFileSync(process.argv[1], 'utf8');
const ini = html.indexOf('// ─── REGISTRO DE ACTIVIDAD');
const guion = html.slice(ini, html.indexOf('// ─── INIT ─', ini));
const valores = JSON.parse(process.argv[3]);
const doc = { getElementById: (id) => (id in valores ? { value: valores[id] } : null) };
const escHtml = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const f = new Function('document', 'escHtml', 'fmtNum', guion + '; return { fila: _auditFila, filtros: _auditFiltros, direccion: _auditEnLaDireccion, corto: _auditCorto };');
const api = f(doc, escHtml, (v) => String(v));
const renglon = JSON.parse(process.argv[2]);
console.log(JSON.stringify({ fila: api.fila(renglon), direccion: api.direccion(api.filtros()), corto: api.corto('a'.repeat(300), 20) }));
"""


def _correr(renglon: dict, valores: dict | None = None) -> dict:
    r = subprocess.run(
        [
            "node",
            "-e",
            _NODO,
            str(RAIZ / "static" / "index.html"),
            json.dumps(renglon),
            json.dumps(valores or {}),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


RENGLON = {
    "id": 7,
    "cuando": "12/11/2026 09:31:26",
    "usuario_email": "g7@ejemplo.test",
    "usuario_nombre": 'Rosa "la 7" <b>Ficticia</b>',
    "rol": "Gestor",
    "accion": "ACTUALIZAR",
    "que_hizo": "Cambió",
    "clase": "cambios",
    "sobre_que": "Glosa",
    "registro_id": 7913,
    "factura": "HUS0000991234",
    "entidad": "ENTIDAD FICTICIA A",
    "campo": "estado",
    "valor_anterior": "RADICADA",
    "valor_nuevo": "<script>alert(1)</script>",
    "detalle_en_claro": "Cambio hecho desde la bandeja",
    "ip": "10.0.0.7",
}


class TestElRenglonPintado:
    def test_lo_que_trae_texto_raro_sale_como_texto(self):
        fila = _correr(RENGLON)["fila"]
        assert "<script>" not in fila and "<b>Ficticia" not in fila
        assert "&lt;script&gt;" in fila and "&lt;b&gt;Ficticia" in fila

    def test_dice_fecha_hora_quien_que_y_factura(self):
        fila = _correr(RENGLON)["fila"]
        for pieza in (
            "12/11/2026",
            "09:31:26",
            "g7@ejemplo.test · Gestor",
            "Cambió",
            "HUS0000991234 · ENTIDAD FICTICIA A",
        ):
            assert pieza in fila, pieza
        assert "estado: RADICADA → " in fila

    def test_al_abrirlo_trae_el_resto(self):
        fila = _correr(RENGLON)["fila"]
        mas = fila[fila.index('<tr class="audit-mas"') :]
        assert "hidden" in mas.split(">")[0]
        for etiqueta in ("Antes", "Después", "Equipo (IP)", "Acción (código)", "Número interno"):
            assert f"<dt>{etiqueta}</dt>" in mas, etiqueta
        assert "10.0.0.7" in mas and "ACTUALIZAR" in mas and "7913" in mas

    def test_sin_factura_dice_el_numero(self):
        sin = dict(RENGLON, factura="", entidad="", sobre_que="Cuenta", registro_id=4)
        assert "n.º 4" in _correr(sin)["fila"]

    def test_la_direccion_lleva_solo_los_filtros_puestos(self):
        d = _correr(
            RENGLON, {"audit-clase": "todo", "audit-usuario": " rosa pérez ", "audit-factura": ""}
        )
        assert d["direccion"] == "clase=todo&usuario=rosa%20p%C3%A9rez"
        assert _correr(RENGLON)["direccion"] == "clase=cambios"

    def test_el_texto_largo_se_recorta_con_puntos(self):
        corto = _correr(RENGLON)["corto"]
        assert len(corto) == 20 and corto.endswith("…")
