#!/usr/bin/env python3
"""Réplica local de la radicación de FACTRAMED (NUEVA EPS), para probar
tools/radicar_nueva_eps.py sin tocar el portal de verdad.

Copia lo que se ve en los 15 pantallazos de RADICACION_NUEVA_EPS.docx (16-12-2026):
el menú Radicación (Mis Radicaciones, Radicar JSON), el aviso «Confirmo lectura», el
asistente «Radicar» (1 Información, 2 Subir RIPS con las casillas RIPS (.json) y CUV
(.json|.txt) y la tabla «Validaciones [N]» de a 10 renglones, 3 el «Visor de Datos RIPS»
con «Guardar»), el «Resumen lote de radicación<N>» con sus pestañas Lote, Detalle,
Facturas, Subir soportes y Cerrar radicación, la pregunta «¿Está seguro de cerrar el
lote?» con «Cerra lote», el «Falta poco, estamos cerrando el lote.» y, ya cerrado,
«Acciones» → «Descargar certificado».

Lo que el portal de verdad hace por dentro no se conoce: aquí se inventa lo mínimo para
que la pantalla se comporte como en los pantallazos.

Uso: python tests/test_tools/replica_portal_nueva_eps.py 8766 [--rechazar HUS1,HUS2]
Las pruebas la arrancan en un hilo con arrancar() (test_radicar_nueva_eps.py).
"""

from __future__ import annotations

import argparse
import json
import re
import threading
import time
import uuid
from email.parser import BytesParser
from email.policy import default as POLICY
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

LOCK = threading.Lock()
ESTADO: dict = {}
CONFIG: dict = {}
NIT = "900006037"
RE_SOPORTE = re.compile(rf"^[A-Z]{{3}}_{NIT}_([A-Z]+\d+)(_[A-Za-z0-9_]+)?\.pdf$")


def configurar(
    rechazar=(),
    invalidas=(),
    validacion_ms: int = 300,
    cierre_ms: int = 600,
    pregunta_al_guardar: bool = False,
    auto_login: bool = True,
    aviso: bool = True,
    por_pagina: int = 10,
) -> None:
    with LOCK:
        ESTADO.clear()
        ESTADO.update(
            {"lotes": {}, "borradores": {}, "validaciones": [], "sig_lote": 748890, "descargas": []}
        )
        CONFIG.clear()
        CONFIG.update(
            {
                "rechazar": {x.strip().upper() for x in rechazar if x.strip()},
                "invalidas": {x.strip().upper() for x in invalidas if x.strip()},
                "validacion_ms": validacion_ms,
                "cierre_ms": cierre_ms,
                "pregunta_al_guardar": pregunta_al_guardar,
                "auto_login": auto_login,
                "aviso": aviso,
                "por_pagina": por_pagina,
            }
        )


configurar()

CSS = """
body{font-family:sans-serif;margin:0}
.menu{position:fixed;left:0;top:0;width:200px;height:100%;background:#222;color:#fff;padding:8px}
.menu a{color:#fff;display:block;margin:4px 0}
.principal{margin-left:220px;padding:10px}
.alert{padding:8px;background:#fc3;margin:6px 0}
.tab-pane{display:none}.tab-pane.active{display:block}
.nav-tabs{list-style:none;display:flex;gap:12px;padding:0}
.modal{display:none;position:fixed;top:20%;left:30%;background:#fff;border:1px solid #888;padding:12px}
.modal.show{display:block}
.swal2-popup{position:fixed;top:30%;left:35%;background:#fff;border:2px solid #555;padding:14px}
.dropdown-menu{display:none}.dropdown-menu.show{display:block}
.pagination{list-style:none;display:flex;gap:8px;padding:0}
.page-item.disabled a{color:#aaa;pointer-events:none}
"""

MENU = """
<div class="menu">
  <div>Radicación</div>
  <a href="/cuentas/Radicacion/Index">Mis Radicaciones</a>
  <a href="/cuentas/Radicacion/RadicarJson">Radicar JSON</a>
  <div>Respuestas IPS</div>
</div>
"""

BANNER = (
    '<div class="alert alert-warning banner">Recuerde que FACTRAMED solo recibirá facturas con '
    "fecha de inicio de prestación igual o posterior al 1 de septiembre de 2025</div>"
)

AVISO = """
<div class="modal show" id="avisoLectura" role="dialog">
  <div class="modal-body">Estimado prestador: lea con atención.
    <label><input type="checkbox" id="confirmo"> Confirmo lectura</label>
  </div>
  <button class="btn" id="aceptarAviso" disabled>Aceptar</button>
</div>
<script>
document.getElementById('confirmo').onchange = e => { document.getElementById('aceptarAviso').disabled = !e.target.checked; };
document.getElementById('aceptarAviso').onclick = () => {
  document.cookie = 'leido=1; path=/';
  document.getElementById('avisoLectura').classList.remove('show');
};
</script>
"""


def pagina(titulo: str, cuerpo: str, aviso: bool = False) -> str:
    return (
        f"<!doctype html><html><head><meta charset='utf-8'><title>{escape(titulo)}</title>"
        f"<style>{CSS}</style></head><body>{MENU}<div class='principal'>{BANNER}{cuerpo}</div>"
        f"{AVISO if aviso else ''}"
        "<footer>Señor Prestador: ventana de actualización periódica en el horario 12:00 a "
        "12:30 pm y 05:00 a 05:30 pm.</footer></body></html>"
    )


def pag_login() -> str:
    return pagina(
        "Entrar",
        """<form method="post" action="/cuentas/entrar">
        <input name="usuario" placeholder="Usuario"><input type="password" name="clave">
        <button type="submit">Ingresar</button></form>""",
    )


def pag_inicio(aviso: bool) -> str:
    return pagina("Inicio", "<h3>Bienvenido a FACTRAMED</h3>", aviso=aviso)


def pag_mis_radicaciones() -> str:
    filas = "".join(
        f"<tr><td>{n}</td><td>{lote['fecha']}</td><td>{len(lote['facturas'])}</td><td>0</td>"
        f"<td><a href='/cuentas//Radicacion/ResumenRadicadoMasivo/{lote['guid']}'>Resumen</a></td></tr>"
        for n, lote in sorted(ESTADO["lotes"].items())
    )
    return pagina(
        "Mis Radicaciones",
        f"""<h3>Mis Radicaciones</h3>
        <label for="desde">Desde</label><input type="date" id="desde">
        <label for="hasta">Hasta</label><input type="date" id="hasta"><button>Filtrar</button>
        <table><thead><tr><th>N. Lote</th><th>Fecha</th><th>Cantidad</th><th>Total</th><th></th></tr></thead>
        <tbody>{filas}</tbody></table>""",
    )


PAG_RADICAR = """
<h3>Radicar</h3>
<ol><li>Información</li><li>Subir RIPS</li><li>Validar</li></ol>
<div id="paso1">
  <h4>Pasos para radicar</h4><p>Suba los RIPS y los CUV de las facturas.</p>
  <button class="btn btn-primary" id="sig">Siguiente &rarr;</button>
</div>
<div id="paso2" style="display:none">
  <div class="row">
    <div class="col"><label for="filesRips">RIPS (.json)</label>
      <input type="file" id="filesRips" accept=".json" multiple></div>
    <div class="col"><label for="filesCuv">CUV (.json|.txt)</label>
      <input type="file" id="filesCuv" accept=".json,.txt" multiple></div>
  </div>
  <div>Resumen: Archivos válidos <span id="nval">0</span> · Archivos con alertar <span id="nal">0</span></div>
  <h5>Validaciones [<span id="nfil">0</span>]</h5>
  <div class="caja">
    <table id="tval"><thead><tr><th>RIPS</th><th>CUV</th><th>Validación RIPS</th><th>Validación FE</th></tr></thead>
    <tbody></tbody></table>
    <div id="info"></div>
    <ul class="pagination"><li class="page-item prev disabled"><a class="page-link" href="#">Anterior</a></li>
      <li class="page-item next disabled"><a class="page-link" href="#" id="pagsig">Siguiente</a></li></ul>
  </div>
  <button class="btn" id="ant">&larr; Anterior</button>
  <button class="btn btn-primary" id="validar">Validar RIPS y FE</button>
</div>
<div id="paso3" style="display:none">
  <h2>Visor de Datos RIPS (<span id="visorfac"></span>)</h2>
  <p>Información de la Transacción</p>
  <button class="btn btn-primary" id="guardar">Guardar</button>
</div>
<script>
let filas = [], pagina = 0, token = '', espera = null;
const $ = id => document.getElementById(id);
$('sig').onclick = () => { $('paso1').style.display = 'none'; $('paso2').style.display = 'block'; };
const leer = f => new Promise(r => { const fr = new FileReader(); fr.onload = () => r({nombre: f.name, texto: fr.result}); fr.readAsText(f); });
function pintar() {
  const tb = document.querySelector('#tval tbody');
  tb.innerHTML = '';
  for (const f of filas.slice(pagina * POR_PAGINA, (pagina + 1) * POR_PAGINA)) {
    const tr = document.createElement('tr');
    for (const v of [f.rips, f.cuv, f.validacion, f.fe]) { const td = document.createElement('td'); td.textContent = v; tr.appendChild(td); }
    if (!f.ok) tr.cells[2].className = 'text-danger';
    tb.appendChild(tr);
  }
  $('nfil').textContent = filas.length;
  $('nval').textContent = filas.filter(f => f.ok).length;
  $('info').textContent = 'Mostrando ' + (filas.length ? pagina * POR_PAGINA + 1 : 0) + ' a ' + Math.min(filas.length, (pagina + 1) * POR_PAGINA) + ' de ' + filas.length + ' entradas';
  document.querySelector('.page-item.next').classList.toggle('disabled', (pagina + 1) * POR_PAGINA >= filas.length);
  document.querySelector('.page-item.prev').classList.toggle('disabled', pagina === 0);
}
$('pagsig').onclick = e => { e.preventDefault(); if ((pagina + 1) * POR_PAGINA < filas.length) { pagina++; pintar(); } };
async function validar() {
  const rips = await Promise.all([...$('filesRips').files].map(leer));
  const cuv = await Promise.all([...$('filesCuv').files].map(leer));
  const r = await fetch('/api/rips/validar', {method: 'POST', body: JSON.stringify({rips, cuv})});
  filas = (await r.json()).filas; pagina = 0; pintar();
}
const cambio = () => { clearTimeout(espera); espera = setTimeout(validar, 400); };
$('filesRips').onchange = cambio; $('filesCuv').onchange = cambio;
$('validar').onclick = async () => {
  const r = await fetch('/api/rips/visor', {method: 'POST', body: JSON.stringify({facturas: filas.filter(f => f.ok).map(f => f.factura)})});
  const d = await r.json();
  token = d.token; $('visorfac').textContent = d.primera;
  $('paso2').style.display = 'none'; $('paso3').style.display = 'block';
};
async function guardar() {
  const r = await fetch('/api/rips/guardar', {method: 'POST', body: JSON.stringify({token})});
  const d = await r.json();
  location.href = '/cuentas//Radicacion/ResumenRadicadoMasivo/' + d.guid;
}
$('guardar').onclick = () => {
  if (!PREGUNTA) return guardar();
  const p = document.createElement('div');
  p.className = 'swal2-popup';
  p.innerHTML = '<p>¿Desea guardar el lote con estas facturas?</p><button class="swal2-confirm">Sí, guardar</button><button class="swal2-cancel">Cancelar</button>';
  document.body.appendChild(p);
  p.querySelector('.swal2-cancel').onclick = () => p.remove();
  p.querySelector('.swal2-confirm').onclick = () => { p.remove(); guardar(); };
};
</script>
"""


def pag_radicar() -> str:
    script = (
        f"<script>const PREGUNTA = {json.dumps(bool(CONFIG['pregunta_al_guardar']))};"
        f"const POR_PAGINA = {int(CONFIG['por_pagina'])};</script>"
    )
    return pagina("Radicar JSON", script + PAG_RADICAR)


def pag_resumen(lote: dict) -> str:
    n = lote["numero"]
    abierto = not lote["cerrado"]
    pestanas = ["Lote", "Detalle", "Facturas"] + (
        ["Subir soportes", "Cerrar radicación"] if abierto else []
    )
    ids = {
        "Lote": "lote",
        "Detalle": "detalle",
        "Facturas": "facturas",
        "Subir soportes": "subir",
        "Cerrar radicación": "cerrar",
    }
    tiras = "".join(
        f'<li class="nav-item"><a class="nav-link{" active" if i == 0 else ""}" href="#{ids[p]}">{p}</a></li>'
        for i, p in enumerate(pestanas)
    )
    facturas = "".join(f"<tr><td>{f}</td><td>Pendiente</td></tr>" for f in lote["facturas"])
    banner = (
        '<div class="alert alert-warning"><b>Lote abierto</b> El lote se encuentra en proceso '
        '"PENDIENTE", para cerrar el lote verifique que halla cargado todos los soportes.</div>'
        if abierto
        else ""
    )
    acciones = (
        ""
        if abierto
        else f"""<div class="dropdown"><button class="btn btn-success dropdown-toggle" id="acciones">Acciones</button>
        <ul class="dropdown-menu" id="menuacc"><li><a class="dropdown-item"
        href="/cuentas/Radicacion/DescargarCertificado/{lote["guid"]}">Descargar certificado</a></li></ul></div>"""
    )
    subir = (
        f"""<div class="tab-pane" id="subir"><h5>Subir soportes</h5>
      <label for="carpeta">Seleccione carpeta de los soportes</label>
      <input type="file" id="carpeta" webkitdirectory multiple>
      <button class="btn btn-primary" id="cargar">Cargar soportes</button>
      <h5>Validaciones [<span id="nsop">0</span> archivos] [Correctos: <span id="ncor"></span> | Con errores: <span id="nerr"></span>] (<span id="mb">0</span> MB)</h5>
      <div id="progreso"></div>
      <table id="tsop"><thead><tr><th>Archivo</th><th>Peso</th><th>Validación</th></tr></thead><tbody></tbody></table>
    </div>
    <div class="tab-pane" id="cerrar"><h5>Cerrar lote {n}</h5>
      <button class="btn btn-primary" id="btncerrar">Cerrar radicación</button>
      <h5>Validación de facturas</h5>
      <table id="tcerrar"><thead><tr><th>N. factura</th><th>Factura</th><th>Asistencial / Administrativo</th><th></th></tr></thead><tbody></tbody></table>
      <h5>Resumen</h5><table id="tres"><tr><td>Facturas válidas a radicar</td><td id="nvalidas">0</td></tr></table>
    </div>
    <div class="modal" id="modalcerrar"><div class="modal-body"><h4>¡Cerrar lote!</h4>
      <p>¿Está seguro de cerrar el lote?</p></div>
      <div class="modal-footer"><button class="btn btn-secondary" id="cancelar">Cancelar</button>
      <button class="btn btn-primary" id="confirmar">Cerra lote</button></div></div>"""
        if abierto
        else ""
    )
    cuerpo = f"""<h4>Resumen lote de radicación{n}</h4>{banner}{acciones}
    <ul class="nav nav-tabs">{tiras}</ul>
    <div class="tab-content">
      <div class="tab-pane active" id="lote">
        <label>N. Lote</label><input readonly value="{n}">
        <label>Fecha del lote</label><input readonly value="{lote["fecha"]}">
        <label>Cantidad facturas</label><input readonly value="{len(lote["facturas"])}">
        <label>Valor Total RIPS</label><input readonly value="0">
      </div>
      <div class="tab-pane" id="detalle"><table><thead><tr><th>Detalle</th></tr></thead><tbody><tr><td>RIPS {len(lote["facturas"])}</td></tr></tbody></table></div>
      <div class="tab-pane" id="facturas"><table><thead><tr><th>Factura</th><th>Estado</th></tr></thead><tbody>{facturas}</tbody></table></div>
      {subir}
    </div>
    <script>
    const N = {json.dumps(n)};
    const FACTURAS = {json.dumps(lote["facturas"])};
    const $ = id => document.getElementById(id);
    for (const a of document.querySelectorAll('.nav-link')) a.onclick = e => {{
      e.preventDefault();
      document.querySelectorAll('.nav-link').forEach(x => x.classList.remove('active'));
      document.querySelectorAll('.tab-pane').forEach(x => x.classList.remove('active'));
      a.classList.add('active');
      document.querySelector(a.getAttribute('href')).classList.add('active');
      if (a.getAttribute('href') === '#cerrar') pintarCierre();
    }};
    if ($('acciones')) $('acciones').onclick = () => $('menuacc').classList.toggle('show');
    function aviso(texto, boton) {{
      const p = document.createElement('div');
      p.className = 'swal2-popup';
      p.innerHTML = '<p>' + texto + '</p>' + (boton ? '<button class="swal2-confirm">' + boton + '</button>' : '');
      document.body.appendChild(p);
      if (boton) p.querySelector('button').onclick = () => p.remove();
      return p;
    }}
    if ($('carpeta')) {{
      const RE = /^[A-Z]{{3}}_{NIT}_([A-Z]+\\d+)(_[A-Za-z0-9_]+)?\\.pdf$/;
      $('carpeta').onchange = () => {{
        const tb = document.querySelector('#tsop tbody'); tb.innerHTML = '';
        let bien = 0, mal = 0, peso = 0;
        for (const f of $('carpeta').files) {{
          const m = f.name.match(RE);
          const txt = !m ? 'Error: el nombre no cumple el formato' : !FACTURAS.includes(m[1]) ? 'Error: la factura no está en el lote' : 'Correcto';
          txt === 'Correcto' ? bien++ : mal++;
          peso += f.size;
          const tr = document.createElement('tr');
          tr.innerHTML = '<td></td><td>' + f.size + '</td><td></td>';
          tr.cells[0].textContent = f.name; tr.cells[2].textContent = txt;
          tb.appendChild(tr);
        }}
        $('nsop').textContent = $('carpeta').files.length; $('ncor').textContent = bien; $('nerr').textContent = mal;
        $('mb').textContent = (peso / 1048576).toFixed(2);
      }};
      $('cargar').onclick = () => {{
        const fd = new FormData();
        for (const f of $('carpeta').files) fd.append('archivos', f, f.name);
        const x = new XMLHttpRequest();
        x.open('POST', '/api/lote/' + N + '/soportes');
        x.upload.onprogress = e => {{ $('progreso').textContent = 'Carga en curso ' + Math.round(100 * e.loaded / Math.max(e.total, 1)) + '%'; }};
        x.onload = () => {{ $('progreso').textContent = ''; aviso('Soportes cargados correctamente', 'OK'); }};
        $('progreso').textContent = 'Carga en curso 0%';
        x.send(fd);
      }};
      $('btncerrar').onclick = () => $('modalcerrar').classList.add('show');
      $('cancelar').onclick = () => $('modalcerrar').classList.remove('show');
      $('confirmar').onclick = async () => {{
        $('modalcerrar').classList.remove('show');
        const p = aviso('Falta poco, estamos cerrando el lote.', '');
        const r = await fetch('/api/lote/' + N + '/cerrar', {{method: 'POST'}});
        const d = await r.json();
        p.remove();
        if (d.ok) location.reload(); else aviso(d.mensaje, 'OK');
      }};
    }}
    async function pintarCierre() {{
      const d = await (await fetch('/api/lote/' + N + '/estado')).json();
      const tb = document.querySelector('#tcerrar tbody'); tb.innerHTML = '';
      for (const f of d.facturas) {{
        const tr = document.createElement('tr');
        tr.innerHTML = '<td>' + f.factura + '</td><td>' + (f.fev ? 'Si' : 'No') + '</td><td>' + f.otros + '</td><td>' + (f.valida ? '✓ Válido' : '✗ No válido') + '</td>';
        tb.appendChild(tr);
      }}
      $('nvalidas').textContent = d.validas;
    }}
    </script>"""
    return pagina(f"Resumen lote {n}", cuerpo)


def estado_del_lote(lote: dict) -> dict:
    filas = []
    for f in lote["facturas"]:
        propios = [s for s in lote["soportes"] if s["factura"] == f]
        fev = any(s["nombre"].startswith("FEV_") for s in propios)
        otros = sum(not s["nombre"].startswith("FEV_") for s in propios)
        valida = fev and otros >= 1 and f not in CONFIG["invalidas"]
        filas.append({"factura": f, "fev": fev, "otros": otros, "valida": valida})
    return {"facturas": filas, "validas": sum(x["valida"] for x in filas)}


def validar_rips(datos: dict) -> list[dict]:
    filas = []
    for r in datos.get("rips", []):
        try:
            factura = str(json.loads(r["texto"]).get("numFactura", "")).upper()
        except ValueError:
            factura = ""
        cuv = next(
            (
                c["nombre"]
                for c in datos.get("cuv", [])
                if factura and factura in c["nombre"].upper()
            ),
            "",
        )
        if not factura:
            validacion, ok = "Error: el archivo no es un RIPS", False
        elif factura in CONFIG["rechazar"]:
            validacion, ok = "Error: la factura ya se encuentra radicada en otro lote", False
        elif not cuv:
            validacion, ok = "Error: no se encontró el CUV de la factura", False
        else:
            validacion, ok = "Validado OK", True
        filas.append(
            {
                "factura": factura,
                "rips": r["nombre"],
                "cuv": cuv,
                "validacion": validacion,
                "fe": "Código prestador: 6800100792 · Número contrato: 01_VCEVN_900006037 · Modalidad de pago: Pago por evento",
                "ok": ok,
            }
        )
    return filas


def certificado(lote: dict) -> bytes:
    cuerpo = f"%PDF-1.4\n% Certificado de radicacion lote {lote['numero']}\n"
    return (cuerpo + "%" + "x" * 700 + "\n%%EOF\n").encode("latin-1")


class Manejador(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silencio
        pass

    def _enviar(self, cuerpo, tipo="text/html; charset=utf-8", codigo=200, extra=None):
        datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(datos)

    def _json(self, datos: dict) -> None:
        self._enviar(json.dumps(datos), "application/json")

    def _cookies(self) -> str:
        return self.headers.get("Cookie") or ""

    def _adentro(self) -> bool:
        return "s=1" in self._cookies()

    def _cuerpo(self) -> bytes:
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

    def do_GET(self):
        ruta = urlparse(self.path).path
        m = re.fullmatch(r"/api/lote/(\d+)/estado", ruta)
        if m and self._adentro():
            lote = ESTADO["lotes"].get(m.group(1))
            return self._json(estado_del_lote(lote) if lote else {"facturas": [], "validas": 0})
        if ruta in ("/cuentas", "/cuentas/"):
            if not self._adentro() and not CONFIG["auto_login"]:
                return self._enviar(pag_login())
            aviso = CONFIG["aviso"] and "leido=1" not in self._cookies()
            return self._enviar(pag_inicio(aviso), extra={"Set-Cookie": "s=1; Path=/"})
        if not self._adentro():
            return self._enviar(pag_login())
        if ruta == "/cuentas/Radicacion/RadicarJson":
            return self._enviar(pag_radicar())
        if ruta == "/cuentas/Radicacion/Index":
            return self._enviar(pag_mis_radicaciones())
        m = re.search(r"/Radicacion/ResumenRadicadoMasivo/([\w-]+)$", ruta)
        if m:
            lote = next((x for x in ESTADO["lotes"].values() if x["guid"] == m.group(1)), None)
            return (
                self._enviar(pag_resumen(lote)) if lote else self._enviar("no", "text/plain", 404)
            )
        m = re.search(r"/Radicacion/DescargarCertificado/([\w-]+)$", ruta)
        if m:
            lote = next((x for x in ESTADO["lotes"].values() if x["guid"] == m.group(1)), None)
            if not lote or not lote["cerrado"]:
                return self._enviar("no", "text/plain", 404)
            ESTADO["descargas"].append(lote["numero"])
            nombre = f"Certificado_Radicacion_{lote['numero']}_{lote['guid']}.pdf"
            return self._enviar(
                certificado(lote),
                "application/pdf",
                extra={"Content-Disposition": f'attachment; filename="{nombre}"'},
            )
        return self._enviar("no", "text/plain", 404)

    def do_POST(self):
        ruta = urlparse(self.path).path
        if ruta == "/cuentas/entrar":
            self._cuerpo()
            return self._enviar(
                "", codigo=302, extra={"Location": "/cuentas/", "Set-Cookie": "s=1; Path=/"}
            )
        if not self._adentro():
            return self._enviar("no", "text/plain", 401)
        if ruta == "/api/rips/validar":
            datos = json.loads(self._cuerpo() or b"{}")
            time.sleep(CONFIG["validacion_ms"] / 1000)
            filas = validar_rips(datos)
            with LOCK:
                ESTADO["validaciones"].append(
                    {
                        "rips": [r["nombre"] for r in datos.get("rips", [])],
                        "cuv": [c["nombre"] for c in datos.get("cuv", [])],
                    }
                )
            return self._json({"filas": filas})
        if ruta == "/api/rips/visor":
            datos = json.loads(self._cuerpo() or b"{}")
            token = uuid.uuid4().hex
            with LOCK:
                ESTADO["borradores"][token] = list(datos.get("facturas", []))
            facturas = datos.get("facturas") or [""]
            return self._json({"token": token, "primera": facturas[0]})
        if ruta == "/api/rips/guardar":
            datos = json.loads(self._cuerpo() or b"{}")
            with LOCK:
                facturas = ESTADO["borradores"].pop(datos.get("token", ""), None)
                if facturas is None:
                    return self._json({"error": "sin borrador"})
                numero = str(ESTADO["sig_lote"])
                ESTADO["sig_lote"] += 1
                lote = {
                    "numero": numero,
                    "guid": str(uuid.uuid4()),
                    "facturas": facturas,
                    "soportes": [],
                    "cargas": 0,
                    "cerrado": False,
                    "fecha": time.strftime("%d/%m/%Y"),
                }
                ESTADO["lotes"][numero] = lote
            return self._json({"guid": lote["guid"]})
        m = re.fullmatch(r"/api/lote/(\d+)/(soportes|cerrar)", ruta)
        if m:
            lote = ESTADO["lotes"].get(m.group(1))
            if lote is None:
                return self._json({"ok": False, "mensaje": "Error: no existe el lote"})
            if m.group(2) == "soportes":
                cuerpo = self._cuerpo()
                msg = BytesParser(policy=POLICY).parsebytes(
                    b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + cuerpo
                )
                with LOCK:
                    lote["cargas"] += 1
                    for parte in msg.iter_parts():
                        nombre = parte.get_filename()
                        if not nombre:
                            continue
                        nombre = nombre.replace("\\", "/").split("/")[-1]
                        datos = parte.get_payload(decode=True) or b""
                        hallado = RE_SOPORTE.match(nombre)
                        lote["soportes"].append(
                            {
                                "nombre": nombre,
                                "bytes": len(datos),
                                "factura": hallado.group(1) if hallado else "",
                            }
                        )
                return self._json({"ok": True})
            time.sleep(CONFIG["cierre_ms"] / 1000)
            with LOCK:
                estado = estado_del_lote(lote)
                if estado["validas"] != len(lote["facturas"]):
                    return self._json(
                        {"ok": False, "mensaje": "Error: hay facturas sin soportes válidos"}
                    )
                lote["cerrado"] = True
            return self._json({"ok": True})
        return self._enviar("no", "text/plain", 404)


def arrancar(puerto: int = 0, **opciones) -> tuple[ThreadingHTTPServer, str]:
    """Para las pruebas: la réplica en un hilo. Devuelve el servidor (para .shutdown()) y su URL."""
    configurar(**opciones)
    srv = ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("puerto", type=int)
    ap.add_argument("--rechazar", default="")
    ap.add_argument("--invalidas", default="")
    a = ap.parse_args()
    configurar(a.rechazar.split(","), a.invalidas.split(","))
    srv = ThreadingHTTPServer(("127.0.0.1", a.puerto), Manejador)
    print(f"réplica en http://127.0.0.1:{a.puerto}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
