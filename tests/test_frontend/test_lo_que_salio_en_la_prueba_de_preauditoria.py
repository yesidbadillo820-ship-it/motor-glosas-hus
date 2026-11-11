"""Lo que salió en la prueba en vivo de Pre-auditoría, en la pantalla (10-11-2026).

Yesid: «dale, arregle los nueve»
(`bitacora/2026-11-10_1724_prueba-y-error-de-pre-auditoria.md`):

2. La «Fecha factura» de las que Facturación no ha enviado salía un día antes.
3. Las tarjetas de arriba no se actualizaban mientras se trabajaba.
6. Con muchos oficios, un clic de auditar se perdía sin aviso: el candado de
   «guardando» seguía puesto hasta que llegaba la lista de oficios. Y la lista
   de facturas del oficio volvía arriba después de cada una.
7. «Exportar Excel» no avisaba que estaba armando el archivo.
8. Los dos Excel bajaban con el mismo nombre.
9. Menores: «Dejar pendiente» prendido donde el motor no deja, y los textos.

Lo del motor está en
tests/test_api/test_lo_que_salio_en_la_prueba_de_preauditoria.py.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = (RAIZ / "static" / "preauditoria.html").read_text(encoding="utf-8")
GUION = max(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", PAGINA, re.S), key=len)


def _funcion(nombre: str) -> str:
    """Una función de la página, entera: empieza en la margen y termina en «}»."""
    m = re.search(rf"^(?:async )?function {nombre}\(.*?^\}}", GUION, re.S | re.M)
    assert m, f"no existe la función {nombre}"
    return m.group(0)


def _node(guion: str, zona: str = "America/Bogota"):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(
        ["node", "-e", guion],
        capture_output=True,
        text=True,
        timeout=60,
        encoding="utf-8",
        env={**os.environ, "TZ": zona},
    )
    assert r.returncode == 0, r.stderr[-900:]
    return json.loads(r.stdout)


_ESC = _funcion("esc")


# ------------------------------------------------------------------
# 2 · La fecha de calendario se pinta como viene
# ------------------------------------------------------------------


class TestLaFechaDeLaFacturaNoSeCorreUnDia:
    FECHAS = ["2026-10-01", "2026-11-03T00:00:00", "2026-10-01T09:00:00", None, ""]

    def _pintadas(self, zona: str):
        guion = (
            _funcion("fDia")
            + f"console.log(JSON.stringify({json.dumps(self.FECHAS)}.map(function(f){{ return fDia(f); }})));"
        )
        return _node(guion, zona)

    @pytest.mark.parametrize("zona", ["America/Bogota", "Asia/Tokyo", "UTC"])
    def test_sale_el_dia_que_dice_la_fecha(self, zona):
        """En la prueba, una factura del 1 de octubre salía «30/09/2026»."""
        assert self._pintadas(zona) == ["01/10/2026", "03/11/2026", "01/10/2026", "—", "—"]

    def test_una_hora_con_zona_si_se_pasa_a_la_del_navegador(self):
        guion = _funcion("fDia") + "console.log(JSON.stringify(fDia('2026-11-11T00:30:00+00:00')));"
        assert _node(guion, "America/Bogota") == "10/11/2026"

    def test_la_tabla_de_las_que_facturacion_no_ha_enviado_la_usa(self):
        assert "'</td><td>'+fDia(f.f_factura)+'</td>'" in _funcion("cargarPendientesFacturacion")


# ------------------------------------------------------------------
# 3 · Las tarjetas de arriba se vuelven a leer
# ------------------------------------------------------------------


class TestLasTarjetasDeArribaSeActualizan:
    @pytest.mark.parametrize(
        "nombre",
        [
            "subirFuente",
            "crearOficio",
            "commitEnvio",
            "auditar",
            "eliminarEnvio",
            "quitarFactura",
            "eliminarOficio",
            "eliminarSeleccionados",
            "ejecutarLimpiar",
        ],
    )
    def test_despues_de_cada_cosa_que_las_cambia(self, nombre):
        assert "refrescarArriba()" in _funcion(nombre), nombre

    def test_varios_cambios_seguidos_las_piden_una_sola_vez(self):
        guion = (
            "var pedidas = 0; function cargarResumenArriba(){ pedidas++; }\n"
            + "var _arribaEspera = null;\n"
            + _funcion("refrescarArriba")
            + "refrescarArriba(); refrescarArriba(); refrescarArriba();\n"
            + "setTimeout(function(){ console.log(JSON.stringify(pedidas)); }, 900);"
        )
        assert _node(guion) == 1

    def test_solo_se_pinta_el_ultimo_pedido(self):
        arriba = _funcion("cargarResumenArriba")
        assert "var mio = pedirTurno('arriba');" in arriba
        assert "if(!esMiTurno('arriba', mio)) return;" in arriba
        guion = (
            "var _turnos = {};\n"
            + _funcion("pedirTurno")
            + _funcion("esMiTurno")
            + "var a = pedirTurno('x'), b = pedirTurno('x'), c = pedirTurno('y');\n"
            + "console.log(JSON.stringify([esMiTurno('x', a), esMiTurno('x', b), esMiTurno('y', c)]));"
        )
        assert _node(guion) == [False, True, True]

    def test_la_tarjeta_se_llama_como_su_tabla(self):
        assert "SIN ENVIAR POR FACTURACIÓN" in _funcion("cargarResumenArriba")
        assert "SIN RADICAR POR FACTURACIÓN" not in PAGINA
        assert "Facturas que Facturación aún no ha enviado" in PAGINA


# ------------------------------------------------------------------
# 6 · Auditar varias en fila
# ------------------------------------------------------------------

_ARNES_AUDITAR = (
    """
var _auditando = false, OFICIO_ABIERTO = 7;
var enviadas = [], refrescos = [], avisos = [], cerradas = 0, pendientes = [];
var mensaje = { innerHTML: '' };
var document = {
  querySelectorAll: function(){ return []; },
  getElementById: function(id){
    if(id === 'au-msg') return mensaje;
    if(id === 'au-obs') return { value: 'OKAY SOPORTES' };
    if(id === 'm-oficio') return { classList: { contains: function(){ return true; } } };
    return null;
  }
};
function alert(t){ avisos.push(t); }
function cerrarModal(){ cerradas++; }
// El motor contesta cuando la prueba lo diga.
function api(url, opts){
  enviadas.push(url);
  return new Promise(function(si, no){ pendientes.push({ si: si, no: no }); });
}
// Las listas NUNCA llegan: es el caso de la prueba (la de oficios tardaba 1,7 s).
function nuncaLlega(nombre){ return function(){ refrescos.push(nombre); return new Promise(function(){}); }; }
var cargarConsolidado = nuncaLlega('consolidado'), cargarOficios = nuncaLlega('oficios');
var abrirOficio = nuncaLlega('oficio');
function refrescarArriba(){ refrescos.push('arriba'); }
function turno(){ return new Promise(function(r){ setTimeout(r, 0); }); }
"""
    + _ESC
    + _funcion("auditar")
)


class TestAuditarVariasEnFila:
    def test_el_clic_en_la_siguiente_no_se_pierde_aunque_la_lista_no_haya_llegado(self):
        guion = (
            _ARNES_AUDITAR
            + """
(async function(){
  auditar(1, 'RADICAR');
  pendientes[0].si({});          // el motor guardó la primera
  await turno(); await turno();
  var libre = _auditando;
  auditar(2, 'RADICAR');         // enseguida, la siguiente
  await turno();
  console.log(JSON.stringify({ enviadas: enviadas, candado_tras_guardar: libre,
    refrescos: refrescos, cerradas: cerradas, mensaje: mensaje.innerHTML }));
})();
"""
        )
        r = _node(guion)
        assert r["candado_tras_guardar"] is False
        assert r["enviadas"] == [
            "/preauditoria/facturas/1/auditar",
            "/preauditoria/facturas/2/auditar",
        ], "el segundo clic se perdió: no llegó al motor"
        assert r["cerradas"] == 1
        assert r["refrescos"] == ["consolidado", "oficios", "arriba", "oficio"]

    def test_el_doble_clic_sobre_la_misma_sigue_sin_mandarla_dos_veces(self):
        guion = (
            _ARNES_AUDITAR
            + """
(async function(){
  auditar(1, 'RADICAR'); auditar(1, 'RADICAR'); auditar(1, 'RADICAR');
  await turno();
  console.log(JSON.stringify(enviadas));
})();
"""
        )
        assert _node(guion) == ["/preauditoria/facturas/1/auditar"]

    def test_si_el_motor_no_guarda_lo_dice_y_no_refresca_nada(self):
        guion = (
            _ARNES_AUDITAR
            + """
(async function(){
  auditar(1, 'DEVUELTA');
  pendientes[0].no(new Error('Para devolver debe escribir la observación'));
  await turno(); await turno();
  console.log(JSON.stringify({ candado: _auditando, refrescos: refrescos, cerradas: cerradas,
    mensaje: mensaje.innerHTML }));
})();
"""
        )
        r = _node(guion)
        assert r["candado"] is False and r["refrescos"] == [] and r["cerradas"] == 0
        assert "Para devolver debe escribir la observación" in r["mensaje"]

    def test_la_lista_de_facturas_del_oficio_se_queda_donde_iba(self):
        """En un oficio de 24 facturas volvía arriba después de cada una."""
        oficio = _funcion("abrirOficio")
        assert "var mio = pedirTurno('oficio');" in oficio
        assert "if(!esMiTurno('oficio', mio)) return;" in oficio
        assert "_oficioPintado===id" in oficio and "lista.scrollTop" in oficio
        assert "if(nueva && iba) nueva.scrollTop = iba;" in oficio
        assert oficio.index("_oficioPintado = id;") < oficio.index("abrirModal('m-oficio');")

    @pytest.mark.parametrize("lista", ["oficios", "consolidado"])
    def test_las_listas_solo_pintan_su_ultimo_pedido(self, lista):
        nombre = "cargarOficios" if lista == "oficios" else "cargarConsolidado"
        cuerpo = _funcion(nombre)
        assert f"var mio = pedirTurno('{lista}');" in cuerpo
        assert f"if(!esMiTurno('{lista}', mio)) return;" in cuerpo
        assert f"if(esMiTurno('{lista}', mio)) errorTabla(" in cuerpo


# ------------------------------------------------------------------
# 7 y 8 · Las descargas
# ------------------------------------------------------------------


class TestLasDescargas:
    def test_el_boton_avisa_y_no_deja_oprimir_otra_vez(self):
        guion = (
            """
var pedidos = [], terminar = null;
function verPdf(url, descargar){ pedidos.push(url); return new Promise(function(si){ terminar = si; }); }
var _armando = {};
function turno(){ return new Promise(function(r){ setTimeout(r, 0); }); }
"""
            + _funcion("descargarExcel")
            + _funcion("exportarConsolidado")
            + """
(async function(){
  var boton = { disabled: false, innerHTML: '⬇ Exportar Excel' };
  exportarConsolidado(boton);
  var mientras = { apagado: boton.disabled, texto: boton.innerHTML };
  exportarConsolidado(boton); exportarConsolidado(boton);   // impaciencia
  await turno();
  var pedidosMientras = pedidos.length;
  terminar();
  await turno(); await turno();
  exportarConsolidado(boton);                               // otra vez, ya terminó
  await turno();
  console.log(JSON.stringify({ mientras: mientras, pedidosMientras: pedidosMientras,
    despues: { apagado: false, texto: '⬇ Exportar Excel' }, pedidos: pedidos }));
})();
"""
        )
        r = _node(guion)
        assert r["mientras"]["apagado"] is True
        assert "Armando el Excel" in r["mientras"]["texto"]
        assert r["pedidosMientras"] == 1, "cada clic de más armaba otro Excel"
        assert r["pedidos"] == ["/preauditoria/consolidado/export.xlsx"] * 2

    def test_el_boton_vuelve_a_quedar_como_estaba_aunque_falle(self):
        guion = (
            """
function verPdf(){ return Promise.reject(new Error('se cayó')); }
var _armando = {};
"""
            + _funcion("descargarExcel")
            + """
(async function(){
  var boton = { disabled: false, innerHTML: '⬇ Informe de gestión (Excel)' };
  try{ await descargarExcel(boton, '/x'); }catch(e){}
  console.log(JSON.stringify([boton.disabled, boton.innerHTML, _armando['/x']]));
})();
"""
        )
        assert _node(guion) == [False, "⬇ Informe de gestión (Excel)", False]

    def test_los_dos_botones_se_pasan_a_si_mismos(self):
        assert 'onclick="exportarConsolidado(this)"' in PAGINA
        assert 'onclick="descargarInforme(this)"' in PAGINA
        assert "'/preauditoria/estadisticas/informe.xlsx'" in _funcion("descargarInforme")

    def test_el_nombre_es_el_que_manda_el_motor(self):
        casos = [
            ['attachment; filename="CONSOLIDADO_PRE_AUDITORIA_10-11-2026.xlsx"', None],
            ['attachment; filename="informe-preauditoria-20261110-1709.xlsx"', ""],
            ["attachment; filename=sin_comillas.xlsx", None],
            ["attachment; filename*=UTF-8''Informe%20de%20gesti%C3%B3n.xlsx", None],
            ['attachment; filename="ADRES_x.xlsx"', "ADRES_FHUS-1.xlsx"],
            [None, None],
            ["", None],
        ]
        guion = (
            _funcion("nombreDeLaDescarga")
            + f"console.log(JSON.stringify({json.dumps(casos)}.map(function(c){{ return nombreDeLaDescarga(c[0], c[1]); }})));"
        )
        assert _node(guion) == [
            "CONSOLIDADO_PRE_AUDITORIA_10-11-2026.xlsx",
            "informe-preauditoria-20261110-1709.xlsx",
            "sin_comillas.xlsx",
            "Informe de gestión.xlsx",
            "ADRES_FHUS-1.xlsx",  # el que pide quien llama va primero
            "CONSOLIDADO_PRE_AUDITORIA.xlsx",
            "CONSOLIDADO_PRE_AUDITORIA.xlsx",
        ]

    def test_la_descarga_lo_usa(self):
        assert (
            "a.download=nombreDeLaDescarga(r.headers.get('Content-Disposition'), nombre);"
            in _funcion("verPdf")
        )


# ------------------------------------------------------------------
# 9 · Menores
# ------------------------------------------------------------------


class TestDejarPendiente:
    def _puede(self, es_admin: bool, facturas: list[dict]):
        guion = (
            f"var ES_ADMIN = {json.dumps(es_admin)}, MI_NOMBRE = 'CLAUDIA';\n"
            + _funcion("esMia")
            + _funcion("puedeRevertir")
            + f"console.log(JSON.stringify({json.dumps(facturas)}.map(puedeRevertir)));"
        )
        return _node(guion)

    CASOS = [
        {"resultado": "PENDIENTE"},
        {"resultado": "RADICAR", "auditor": "claudia"},
        {"resultado": "RADICAR", "auditor": "OTRA PERSONA"},
        {"resultado": "DEVUELTA", "auditor": "CLAUDIA", "oficio_devolucion_id": 3},
    ]

    def test_el_gestor(self):
        assert self._puede(False, self.CASOS) == [True, True, False, False]

    def test_coordinacion_tampoco_la_que_ya_salio_en_un_oficio_de_devolucion(self):
        """Le salía prendido y el motor contestaba «no se puede revertir»."""
        assert self._puede(True, self.CASOS) == [True, True, True, False]

    def test_el_boton_apagado_dice_como_se_deshace(self):
        assert (
            "Ya salió en un oficio de devolución: para deshacerla, coordinación o administración "
            "elimina primero ese oficio en la pestaña Oficios de devolución"
        ) in _funcion("abrirAuditar")


class TestElAvisoDeFuentes:
    def _aviso(self, datos: dict) -> str:
        guion = (
            _ESC
            + "function fBog(v){ return 'FECHA(' + v + ')'; }\n"
            + _funcion("avisoFeSinSoporte")
            + f"console.log(JSON.stringify(avisoFeSinSoporte({json.dumps(datos)})));"
        )
        return _node(guion)

    def test_sin_nada_no_pinta_nada(self):
        assert self._aviso({"dgreport_sin_soporte": 0, "dgreport_sin_soporte_archivos": []}) == ""
        assert self._aviso({}) == ""

    def test_dice_cuantas_con_que_archivo_quien_y_cuando(self):
        html = self._aviso(
            {
                "dgreport_sin_soporte": 190000,
                "dgreport_sin_soporte_archivos": [
                    {
                        "archivo": "DGReport (3).xlsx",
                        "quien": "KAREN <b>",
                        "facturas": 190000,
                        "cuando": "2026-11-10T17:00:00-05:00",
                    }
                ],
            }
        )
        assert "<b>190000</b> factura(s) figuran con factura electrónica" in html
        assert "sin CUFE y sin fecha de correo" in html
        assert "«DGReport (3).xlsx» (190000, lo subió KAREN &lt;b&gt;" in html
        assert "el FECHA(2026-11-10T17:00:00-05:00))" in html
        assert "mande esta pantalla al chat" in html

    def test_la_pestana_fuentes_lo_pinta(self):
        assert '<div id="src-aviso"></div>' in PAGINA
        assert "document.getElementById('src-aviso').innerHTML=avisoFeSinSoporte(d);" in _funcion(
            "cargarResumenFuentes"
        )


class TestLosTextos:
    def test_la_pagina_habla_de_usted(self):
        assert "Suba periódicamente los dos reportes" in PAGINA
        assert "Debe iniciar sesión primero" in PAGINA
        assert "Sube periódicamente" not in PAGINA and "Debes iniciar" not in PAGINA

    def test_el_plazo_dice_que_no_cuenta_los_festivos(self):
        assert "sin contar sábados, domingos ni festivos" in PAGINA

    def test_una_factura_no_son_1_facturas(self):
        assert "(d.total_facturas==1?'1 factura':d.total_facturas+' facturas')" in _funcion(
            "confirmarGenerarDev"
        )
