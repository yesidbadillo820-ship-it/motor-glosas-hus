"""Los arreglos de «Configuración», vistos desde la pantalla (12-11-2026).

Yesid: «dale, arregle todos y siga con el siguiente botón». La nota de la
prueba es `bitacora/2026-11-11_1708_prueba-y-error-de-configuracion.md`.
Estas pruebas leen la página y EJECUTAN sus funciones (con Node).

Lo que hace el motor por detrás lo cuidan:
- tests/test_api/test_las_cuentas_tienen_reglas.py
- tests/test_api/test_configuracion_lo_peligroso.py
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app.services import cuentas

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
V2_BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    m = re.search(r"(?:async )?function " + re.escape(nombre) + r"\(", HTML)
    assert m, f"no está la función {nombre}"
    return HTML[m.start() : HTML.index("\n}\n", m.start()) + 3]


def _panel(ident: str) -> str:
    i = HTML.index(f'<div class="panel" id="{ident}">')
    j = HTML.index('<div class="panel" id="', i + 10)
    return HTML[i:j]


def _lo_que_se_lee(html: str) -> str:
    """El texto de la pantalla: sin comentarios, sin etiquetas y sin atributos."""
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    return re.sub(r"<[^>]+>", " ", html)


def _node(codigo: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(["node", "-e", codigo], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


_BASE = (
    "function escHtml(s){ return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;')"
    ".replace(/>/g,'&gt;').replace(/\"/g,'&quot;'); }"
    "var ROL_COLORS = {};"
    "var NOMBRE_DEL_ROL = {AUDITOR: 'Gestor', COORDINADOR: 'Coordinación',"
    " SUPER_ADMIN: 'Administración', VIEWER: 'Consulta'};"
)
_CUENTAS = (
    "var CUENTAS = ["
    "{id: 1, nombre: 'Ada Admin', email: 'ada@ejemplo.test', rol: 'SUPER_ADMIN', activo: 1},"
    "{id: 2, nombre: 'Otro Admin', email: 'otro@ejemplo.test', rol: 'SUPER_ADMIN', activo: 1},"
    "{id: 3, nombre: 'Cora Coordina', email: 'cora@ejemplo.test', rol: 'COORDINADOR', activo: 1},"
    "{id: 4, nombre: 'Gabo Gestor', email: 'gabo@ejemplo.test', rol: 'AUDITOR', activo: 1},"
    "{id: 5, nombre: 'Ines Inactiva', email: 'ines@ejemplo.test', rol: 'AUDITOR', activo: 0}];"
)


# ─── 8 · «Mi cuenta» para todos, «Usuarios» para quien administra ─────────


class TestMiCuentaYUsuarios:
    def test_lo_personal_esta_en_mi_cuenta(self):
        mio = _panel("p-mi-cuenta")
        for ident in (
            "selector-festivo",
            "toggle-sonidos",
            "vac-desde",
            "vac-delega",
            "dos-fa-estado",
        ):
            assert f'id="{ident}"' in mio, ident
        assert "abrirGestorSnippets()" in mio
        usuarios = _panel("p-usuarios")
        for ident in ("selector-festivo", "vac-desde", "dos-fa-estado"):
            assert f'id="{ident}"' not in usuarios, ident

    def test_el_menu_nuevo_tiene_las_dos_pestanas(self):
        (mio,) = [r for r in V2_BASE.splitlines() if "{ id: 'mi-cuenta'," in r]
        assert "todos: true" in mio and "sinConsulta" not in mio
        (cuentas_,) = [r for r in V2_BASE.splitlines() if "{ id: 'usuarios'," in r]
        assert "quien: 'coord'" in cuentas_
        assert (
            "{ t: 'Configuración', ids: ['mi-cuenta', 'usuarios'], pestanas: ['Mi cuenta', 'Usuarios'] }"
            in V2_BASE
        )

    def test_el_gestor_puede_abrir_mi_cuenta_y_no_usuarios(self):
        permitidas = HTML[HTML.index("var AUDITOR_TABS_PERMITIDAS = {") :]
        permitidas = permitidas[: permitidas.index("};")]
        assert re.search(r"'mi-cuenta':\s*true", permitidas)
        assert not re.search(r"'usuarios':\s*true", permitidas)

    def test_cada_pantalla_carga_lo_suyo(self):
        """20-11-2026 (PN-68): «Mi cuenta» también pinta la casilla de Glosín. Desde el
        28-11-2026 (PN-88), también los temas de color."""
        cambio = _funcion("tab")
        assert (
            "if(id==='mi-cuenta'){ cargarVacacionesPropias(); cargar2FAEstado(); "
            "pintarToggleGlosin(); pintarTemasColor(); }" in cambio
        )
        assert "if(id==='usuarios'){ loadUsuarios(); }" in cambio

    def test_el_atajo_de_vacaciones_lleva_a_mi_cuenta(self):
        assert (
            "sidebarTab(document.querySelector('.sn-item[data-tip=\"Mi cuenta\"]'), 'mi-cuenta');"
            in HTML
        )


# ─── 2, 4 y 5 · Lo peligroso ya no está a un clic ─────────────────────────


class TestLoPeligrosoYaNoEstaEnLaPantalla:
    def test_no_quedan_los_tres_botones_ni_sus_funciones(self):
        visible = _lo_que_se_lee(
            HTML[HTML.index("<body") : HTML.index("<script", HTML.index("<body"))]
        )
        for boton in (
            "Borrar todo",
            "Rellenar datos antiguos",
            "Enviar alertas vencimiento",
            "Zona peligrosa",
        ):
            assert boton not in visible, boton
        for funcion in ("resetDatos", "backfillHistorial", "enviarAlertasVencimiento"):
            assert f"function {funcion}(" not in HTML and f"{funcion}()" not in HTML, funcion
        for ruta in (
            "/admin/reset-datos",
            "/admin/backfill-historial",
            "/admin/enviar-alertas-vencimiento",
        ):
            assert ruta not in HTML, ruta

    def test_lo_de_administracion_esta_en_diagnostico_y_nace_oculto(self):
        diagnostico = _panel("p-diagnostico")
        for tarjeta in ("admin-diagnostico-card", "admin-reset-card"):
            m = re.search(rf'id="{tarjeta}"[^>]*style="([^"]*)"', diagnostico)
            assert m and "display:none" in m.group(1).replace(" ", ""), tarjeta
            assert f'id="{tarjeta}"' not in _panel("p-usuarios")
        destapa = _funcion("diagMostrarLoDeAdministracion")
        assert "var esAdmin = USER_ROL === 'SUPER_ADMIN';" in destapa
        assert destapa.count("esAdmin ? 'block' : 'none'") == 2

    def test_la_llave_de_larga_duracion_ya_no_esta(self):
        """09-12-2026 (P-199, punto 4; G-73). Yesid: «quite el escritorio remoto y la
        llave de larga duración». La tarjeta y lo que la generaba se fueron con la ruta."""
        for pieza in (
            'id="admin-token-card"',
            "generarTokenIntegracion",
            "copiarTokenIntegracion",
            "/auth/token-integracion",
            'id="tok-email"',
        ):
            assert pieza not in HTML, pieza


# ─── 7 y 11 · La lista de cuentas ─────────────────────────────────────────


class TestLaListaDeCuentas:
    def test_cada_rol_ve_los_botones_que_puede_usar(self):
        r = _node(
            _BASE
            + _CUENTAS
            + _funcion("cuentaBotones")
            + "function de(i, rol, yo){ return cuentaBotones(CUENTAS[i], rol, yo).map(function(b){ return b[0]; }); }"
            "console.log(JSON.stringify({"
            " adminAOtro: de(3, 'SUPER_ADMIN', 'ada@ejemplo.test'),"
            " adminASiMismo: de(0, 'SUPER_ADMIN', 'ADA@ejemplo.test'),"
            " adminAOtroAdmin: de(1, 'SUPER_ADMIN', 'ada@ejemplo.test'),"
            " adminAInactiva: de(4, 'SUPER_ADMIN', 'ada@ejemplo.test'),"
            " coordAGestor: de(3, 'COORDINADOR', 'cora@ejemplo.test'),"
            " coordAAdmin: de(0, 'COORDINADOR', 'cora@ejemplo.test'),"
            " coordASiMisma: de(2, 'COORDINADOR', 'cora@ejemplo.test'),"
            " coordAInactiva: de(4, 'COORDINADOR', 'cora@ejemplo.test')}));"
        )
        assert r == {
            "adminAOtro": ["editar", "rol", "clave", "desactivar"],
            # Nadie se desactiva a sí mismo.
            "adminASiMismo": ["editar", "rol", "clave"],
            "adminAOtroAdmin": ["editar", "rol", "clave", "desactivar"],
            "adminAInactiva": ["editar", "rol", "clave", "activar"],
            # A coordinación ya no le salen «Rol», «Clave» ni «Editar», que el
            # motor le negaba; ni puede tocar una cuenta de administración.
            "coordAGestor": ["desactivar"],
            "coordAAdmin": [],
            "coordASiMisma": [],
            "coordAInactiva": ["activar"],
        }

    def test_crear_una_cuenta_solo_lo_ve_administracion(self):
        usuarios = _panel("p-usuarios")
        assert '<div class="usuarios-form-col" data-solo-admin="1">' in usuarios
        assert "crearUsuario()" in usuarios[usuarios.index('data-solo-admin="1"') :]

    def test_el_buscador_y_las_inactivas(self):
        r = _node(
            _BASE
            + _CUENTAS
            + _funcion("nombreDelRol")
            + _funcion("cuentasFiltradas")
            + "function n(t, inact){ return cuentasFiltradas(CUENTAS, t, inact).map(function(u){ return u.id; }); }"
            "console.log(JSON.stringify([n('', false), n('', true), n('GABO', false),"
            " n('cora@', false), n('coordinación', false), n('gestor', true), n('nadie', true)]));"
        )
        assert r == [[1, 2, 3, 4], [1, 2, 3, 4, 5], [4], [3], [3], [4, 5], []]

    def test_un_nombre_con_comillas_no_rompe_la_fila(self):
        """El nombre iba pegado dentro del botón «Editar»: con comillas, no abría."""
        r = _node(
            _BASE
            + _funcion("nombreDelRol")
            + _funcion("cuentaBotones")
            + _funcion("cuentaFila")
            + "console.log(JSON.stringify(cuentaFila({id: 7, nombre: 'Ana \"la 7\" O\\'Brien <b>',"
            " email: 'ana@ejemplo.test', rol: 'AUDITOR', activo: 1}, 'SUPER_ADMIN', 'ada@ejemplo.test')));"
        )
        assert "Ana &quot;la 7&quot; O'Brien &lt;b&gt;" in r
        assert 'data-cuenta="7" data-que="editar"' in r and "onclick" not in r
        assert ">Gestor</span>" in r and ">Activa</span>" in r

    def test_los_botones_llaman_por_el_numero_de_la_cuenta(self):
        accion = _funcion("cuentaAccion")
        for que, funcion in (
            ("editar", "editarUsuario"),
            ("rol", "cambiarRol"),
            ("clave", "cambiarPass"),
            ("desactivar", "desactivarUsuario"),
            ("activar", "activarUsuario"),
        ):
            assert f"if(que === '{que}') return {funcion}(id);" in accion
        assert "prompt(" not in _funcion("cambiarRol") + _funcion("editarUsuario") + _funcion(
            "cambiarPass"
        )

    def test_el_escritorio_remoto_ya_no_esta_en_la_pagina(self):
        """09-12-2026 (P-199, punto 4; G-73): ni el botón «Conectar» de la fila, ni
        «Configurar RustDesk» en la paleta de comandos, ni lo que los atendía."""
        assert "remoto" not in _funcion("cuentaAccion")
        assert "rustdesk" not in _funcion("cuentaFila").lower()
        for pieza in (
            "conectarRustdesk",
            "configurarMiRustdesk",
            "Configurar RustDesk",
            "/rustdesk",
        ):
            assert pieza not in HTML, pieza

    def test_el_rol_se_escoge_de_una_lista_con_los_nombres_del_menu(self):
        usuarios = _panel("p-usuarios")
        opciones = re.findall(r'<option value="(\w+)"[^>]*>([^<]+)</option>', usuarios)
        assert opciones == [
            ("AUDITOR", "Gestor"),
            ("COORDINADOR", "Coordinación"),
            ("SUPER_ADMIN", "Administración"),
            ("VIEWER", "Consulta (solo mira)"),
        ]
        r = _node(
            _BASE
            + _funcion("nombreDelRol")
            + "console.log(JSON.stringify(['AUDITOR','coordinador','SUPER_ADMIN','VIEWER',''].map(nombreDelRol)));"
        )
        assert r == ["Gestor", "Coordinación", "Administración", "Consulta", "Gestor"]
        # Los mismos nombres del motor (app/services/cuentas.py).
        assert r[:4] == [
            cuentas.NOMBRE_DEL_ROL[x] for x in ("AUDITOR", "COORDINADOR", "SUPER_ADMIN", "VIEWER")
        ]

    def test_cambiarse_el_propio_rol_avisa_lo_que_va_a_pasar(self):
        assert "Es su propia cuenta." in _funcion("cambiarRol")
        assert "no podrá devolvérselo usted mismo" in _funcion("cambiarRol")


# ─── 3 · Desactivar dice cuántas glosas tiene ─────────────────────────────


class TestDesactivar:
    def test_primero_pregunta_cuantas_glosas_tiene_y_a_quien_se_le_pasan(self):
        cuerpo = _funcion("desactivarUsuario")
        assert "fetch('/usuarios/'+id+'/glosas'" in cuerpo
        assert cuerpo.index("/glosas'") < cuerpo.index("/activar'")
        assert "¿A quién le pasan las que faltan por contestar?" in cuerpo
        assert "cuerpoPedido.pasar_a = sel.value" in cuerpo
        assert "La cuenta no se borra" in cuerpo

    def test_si_no_se_sabe_cuantas_tiene_no_se_desactiva(self):
        cuerpo = _funcion("desactivarUsuario")
        sin_dato = cuerpo[
            cuerpo.index("if(!g){") : cuerpo.index("if(g.sin_contestar > 0) gestores")
        ]
        assert "No se cambió nada" in sin_dato and "return;" in sin_dato

    def test_la_equis_de_antes_ya_no_borra(self):
        assert "method:'DELETE'" not in _funcion("eliminarUsuario")
        assert "return desactivarUsuario(id);" in _funcion("eliminarUsuario")


# ─── 10 · La clave: la misma regla en la pantalla y en el motor ───────────


class TestLaClave:
    def test_la_pantalla_y_el_motor_dicen_lo_mismo(self):
        claves = [
            "123456",
            "abcdefgh",
            "abc12345",
            "",
            "1234567a",
            "solo letras largas",
            "Glosas2026",
        ]
        r = _node(
            _funcion("loQueLeFaltaALaClave")
            + f"console.log(JSON.stringify({json.dumps(claves)}.map(function(c){{ return !loQueLeFaltaALaClave(c); }})));"
        )
        assert r == [cuentas.lo_que_le_falta_a_la_clave(c) is None for c in claves]

    def test_crear_manda_el_rol_y_avisa_antes_de_pedir(self):
        crear = _funcion("crearUsuario")
        assert "rol:rol" in crear and "loQueLeFaltaALaClave(pass)" in crear
        assert "Tendrá que cambiar la clave al entrar" in crear


# ─── 9, 12 y 13 · Textos ──────────────────────────────────────────────────


class TestLosTextos:
    def test_las_dos_pantallas_hablan_en_claro_y_de_usted(self):
        visible = _lo_que_se_lee(_panel("p-mi-cuenta") + _panel("p-usuarios"))
        for viejo in (
            "TUS asignaciones",
            "limpiá",
            "Cuando vuelvas",
            "Snippets",
            "textarea",
            "2FA",
            "SUPER_ADMIN",
            "?festivo=",
            "Escanea",
            "Tema festivo",
            "mín. 6",
        ):
            assert viejo not in visible, viejo
        # «Pass» era el botón de la lista (hoy «Clave»); «1Password» es otra cosa.
        assert not re.search(r"\bPass\b", visible)
        assert "['clave', 'Clave']" in _funcion("cuentaBotones")

    def test_las_vacaciones_y_la_doble_clave_tambien(self):
        js = "".join(
            _funcion(f)
            for f in (
                "cargarVacacionesPropias",
                "guardarVacaciones",
                "limpiarVacaciones",
                "cargar2FAEstado",
                "activar2FA",
                "desactivar2FA",
            )
        )
        sin_comentarios = re.sub(r"^\s*//.*$", "", js, flags=re.M)
        for viejo in (
            "Fechas invalidas",
            "2FA activo",
            "SUPER_ADMIN sin 2FA",
            "Configurar 2FA",
            "Completa la",
        ):
            assert viejo not in sin_comentarios, viejo
        assert "La doble clave está activa" in js and "Sus vacaciones quedaron anotadas" in js

    def test_quien_recibe_las_glosas_se_escoge_entre_los_gestores_activos(self):
        assert '<select id="vac-delega"' in _panel("p-mi-cuenta")
        assert "var gestores = await _gestoresActivos();" in _funcion("cargarVacacionesPropias")
        assert "=== 'AUDITOR'" in _funcion("_gestoresActivos")

    def test_los_conteos_dicen_registro_de_actividad(self):
        conteos = _funcion("cargarEstadisticasAdmin")
        assert "Renglones del registro de actividad" in conteos and "Audit log" not in conteos
