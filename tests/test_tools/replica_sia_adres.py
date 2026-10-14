"""Réplica de la consulta de estado del SIA de la ADRES, para probar el bot.

Nadie ha visto todavía la página real por dentro: esta réplica no copia su
código, sino las formas en que una consulta paginada puede portarse mal. Cada
falla sale de un caso que el bot viejo (05-10-2026) tenía que aguantar:

  - lento: una página tarda en llegar (en el SIA se vio una de 35 s);
  - clic_perdido: el primer clic en «siguiente» no hace nada;
  - respuesta_vieja: la respuesta de la página anterior llega tarde y pinta
    la tabla otra vez con lo viejo;
  - nuevas: la ADRES registra radicaciones nuevas a mitad del recorrido y la
    lista se corre;
  - sesion_cae: se cierra la sesión; la persona vuelve a entrar y la
    consulta arranca otra vez en la página 1;
  - corte: el portal deja de contestar (el bot se detiene y luego sigue);
  - marcador «sin»: el paginador no marca la página activa;
  - marcador «roto»: marca siempre la página 1.

Y varias formas de tabla y paginador: tabla HTML o rejilla con role="row",
números con flechas, botón «Siguiente» con «Página X de N», o el estilo de
Angular Material («1 – 10 de 95» y «Página siguiente»).

Datos inventados para la prueba: ningún dato real.
"""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ESTADOS = ["VERIFICACION", "RADICADA", "AUDITORIA", "PAGADA", "DEVUELTA"]
ENCABEZADOS = [
    "N° Solicitud",
    "Radicado",
    "Factura",
    "Fecha Radicación",
    "Estado",
    "Fecha Estado",
]


def filas_inventadas(n: int, desde: int = 0) -> list[list[str]]:
    """`n` reclamaciones inventadas. Cada séptima repite la factura de la
    anterior: primero DEVUELTA y después radicada otra vez (para probar el
    «último estado por factura»)."""
    filas = []
    for i in range(desde, desde + n):
        factura = f"HUS{555000 + (i - 1 if i % 7 == 0 and i else i):07d}"
        dia = 1 + i % 28
        estado = "DEVUELTA" if (i + 1) % 7 == 0 else ESTADOS[i % 4]
        filas.append(
            [
                str(50000 + i),
                f"900006037_202609{dia:02d}_{i % 9 + 1:02d}.zip",
                factura,
                f"{dia:02d}/09/2026",
                estado,
                f"{dia:02d}/10/2026 0{i % 9}:1{i % 6}",
            ]
        )
    return filas


PAGINA_CONSULTA = """<!doctype html><html><head><meta charset="utf-8"><title>SIA - Consulta</title>
<style>.oculto{display:none} li{display:inline-block;margin:2px} table{border-collapse:collapse}
td,th{border:1px solid #999;padding:2px 6px}</style></head><body>
<header><b>ADRES</b> · ESE HOSPITAL UNIVERSITARIO DE SANTANDER</header>
<h2>Consulte el estado de su reclamación</h2>
<div id="tabla"></div><div id="paginador"></div>
<script>
var CFG = __CFG__;
var actual = 1, totalPaginas = 1, totalFilas = 0, pedidos = 0, perdidos = {};
function esc(t){return String(t).replace(/[&<>]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;'}[c];});}
function pintar(d){
  var h = '';
  if (CFG.tabla === 'aria') {
    h = '<div role="table"><div role="row">' + d.encabezados.map(function(e){return '<span role="columnheader">'+esc(e)+'</span> ';}).join('') + '</div>';
    d.filas.forEach(function(f){ h += '<div role="row">' + f.map(function(c){return '<span role="cell">'+esc(c)+'</span> ';}).join('') + '</div>'; });
    h += '</div>';
  } else {
    h = '<table><thead><tr>' + d.encabezados.map(function(e){return '<th>'+esc(e)+'</th>';}).join('') + '</tr></thead><tbody>';
    if (!d.filas.length) h += '<tr><td colspan="6">No hay registros</td></tr>';
    d.filas.forEach(function(f){ h += '<tr>' + f.map(function(c){return '<td>'+esc(c)+'</td>';}).join('') + '</tr>'; });
    h += '</tbody></table>';
  }
  document.getElementById('tabla').innerHTML = h;
  totalPaginas = d.paginas; totalFilas = d.total;
  pintarPaginador();
}
function marcada(n){
  if (CFG.marcador === 'sin') return false;
  if (CFG.marcador === 'roto') return n === 1;
  return n === actual;
}
function pintarPaginador(){
  var p = document.getElementById('paginador'), h = '';
  var ultima = actual >= totalPaginas;
  if (CFG.paginador === 'siguiente') {
    h = '<span>' + (CFG.marcador === 'sin' ? '' : 'Página ' + (CFG.marcador === 'roto' ? 1 : actual) + ' de ' + totalPaginas) + '</span> '
      + '<button id="ant">Anterior</button> <button id="sig"' + (ultima ? ' disabled' : '') + '>Siguiente</button>';
  } else if (CFG.paginador === 'material') {
    var ini = (actual - 1) * CFG.por_pagina + 1, fin = Math.min(actual * CFG.por_pagina, totalFilas);
    h = '<div class="mat-paginator"><span>' + ini + ' – ' + fin + ' de ' + totalFilas + '</span> '
      + '<button aria-label="Página anterior">‹</button> <button id="sig" aria-label="Página siguiente"' + (ultima ? ' disabled' : '') + '>›</button></div>';
  } else {
    h = '<nav aria-label="Paginación"><ul class="pagination"><li class="page-item"><a href="#" data-p="1">«</a></li>';
    var desde = Math.max(1, actual - 2), hasta = Math.min(totalPaginas, actual + 2);
    if (desde > 1) h += '<li class="page-item"><a href="#" data-p="1">1</a></li><li>…</li>';
    for (var i = desde; i <= hasta; i++) h += '<li class="page-item' + (marcada(i) ? ' active' : '') + '"><a href="#" data-p="' + i + '">' + i + '</a></li>';
    if (hasta < totalPaginas) h += '<li>…</li><li class="page-item"><a href="#" data-p="' + totalPaginas + '">' + totalPaginas + '</a></li>';
    h += '<li class="page-item' + (ultima ? ' disabled' : '') + '"><a href="#" id="sig" aria-label="Siguiente">›</a></li></ul></nav>';
  }
  p.innerHTML = h;
  Array.prototype.forEach.call(p.querySelectorAll('[data-p]'), function(a){
    a.onclick = function(e){ e.preventDefault(); ir(parseInt(a.getAttribute('data-p'), 10)); };
  });
  var s = document.getElementById('sig');
  if (s) s.onclick = function(e){
    e.preventDefault();
    if (s.disabled || actual >= totalPaginas) return;
    if (CFG.clic_perdido === actual && !perdidos[actual]) { perdidos[actual] = 1; return; }
    ir(actual + 1);
  };
}
function cargar(n, despues){
  var mio = ++pedidos;
  return fetch('/datos?pagina=' + n).then(function(r){
    if (r.status === 401) { location.href = '/login'; throw new Error('sin sesion'); }
    return r.json();
  }).then(function(d){ if (despues || mio === pedidos) { pintar(d); } return d; });
}
function ir(n){
  var anterior = actual;
  actual = n;
  cargar(n).then(function(){
    if (CFG.respuesta_vieja === anterior && n === anterior + 1) {
      // la respuesta de la página anterior llega tarde y la pinta otra vez
      setTimeout(function(){ actual = anterior; cargar(anterior, true); }, 1200);
    }
  });
}
cargar(1);
</script></body></html>"""

PAGINA_LOGIN = """<!doctype html><html><head><meta charset="utf-8"><title>SIA - Ingreso</title></head><body>
<h2>Ingreso</h2><form method="post" action="/login"><input name="u" value="hus">
<input type="password" name="p" value="x"><button>Ingresar</button></form>
<script>/* «la persona» vuelve a entrar sola al rato */
if (__AUTO__) setTimeout(function(){ document.forms[0].submit(); }, __AUTO__ * 1000);</script>
</body></html>"""

PAGINA_PORTADA = """<!doctype html><html><head><meta charset="utf-8"><title>SIA</title></head><body>
<h2>Presentación de reclamación persona jurídica</h2>
<div class="tarjeta"><h3>Mecanismo de Verificación Previa</h3></div>
<div class="tarjeta"><h3>Registre su solicitud</h3></div>
<a class="tarjeta" href="/consulta"><h3>Consulte el estado de su reclamación</h3><p>Consulte el estado actual de su reclamación.</p></a>
</body></html>"""


class Replica:
    """Un servidor en 127.0.0.1 con la consulta y sus fallas."""

    def __init__(self, **cfg) -> None:
        self.cfg = {
            "total": 95,
            "por_pagina": 10,
            "tabla": "html",
            "paginador": "numeros",
            "marcador": "bien",
            "lento": None,  # (pagina, segundos)
            "clic_perdido": None,
            "respuesta_vieja": None,
            "nuevas": None,  # (despues_de_pagina, cuantas)
            "sesion_cae": None,  # pagina en la que se cae
            "auto_login": 3,  # segundos que tarda «la persona» en volver a entrar
            "corte": None,  # pagina desde la que el portal no contesta
        }
        self.cfg.update(cfg)
        self.filas = filas_inventadas(self.cfg["total"])
        self.sesion = True
        self.ya_cayo = False
        self.nuevas_hechas = False
        self.pedidas: list[int] = []
        self._srv = ThreadingHTTPServer(("127.0.0.1", 0), self._manejador())
        self._hilo = threading.Thread(target=self._srv.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._srv.server_address[1]}"

    def __enter__(self) -> "Replica":
        self._hilo.start()
        return self

    def __exit__(self, *exc) -> None:
        self._srv.shutdown()
        self._srv.server_close()

    def todas(self) -> list[list[str]]:
        return [list(f) for f in self.filas]

    def _datos(self, pagina: int) -> tuple[int, dict]:
        c = self.cfg
        self.pedidas.append(pagina)
        if c["corte"] and pagina >= c["corte"]:
            time.sleep(30)  # el portal no contesta (más que el tope del bot)
        if c["sesion_cae"] == pagina and not self.ya_cayo:
            self.ya_cayo = True
            self.sesion = False
            return 401, {}
        if c["lento"] and c["lento"][0] == pagina:
            time.sleep(c["lento"][1])
        pp = c["por_pagina"]
        paginas = max(1, -(-len(self.filas) // pp))
        datos = {
            "encabezados": ENCABEZADOS,
            "filas": self.filas[(pagina - 1) * pp : pagina * pp],
            "paginas": paginas,
            "total": len(self.filas),
        }
        if c["nuevas"] and pagina == c["nuevas"][0] and not self.nuevas_hechas:
            self.nuevas_hechas = True
            nuevas = filas_inventadas(c["nuevas"][1], desde=900)
            self.filas = nuevas + self.filas  # la lista se corre hacia abajo
        return 200, datos

    def _manejador(self):
        replica = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):  # silencio
                pass

            def _html(self, texto: str) -> None:
                cuerpo = texto.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

            def do_GET(self):
                u = urlparse(self.path)
                if u.path in ("/", "/portada"):
                    if not replica.sesion:
                        return self._redir("/login")
                    return self._html(PAGINA_PORTADA)
                if u.path == "/login":
                    return self._html(
                        PAGINA_LOGIN.replace("__AUTO__", str(replica.cfg["auto_login"] or 0))
                    )
                if u.path == "/consulta":
                    if not replica.sesion:
                        return self._redir("/login")
                    return self._html(PAGINA_CONSULTA.replace("__CFG__", json.dumps(replica.cfg)))
                if u.path == "/datos":
                    pagina = int(parse_qs(u.query).get("pagina", ["1"])[0])
                    codigo, datos = replica._datos(pagina)
                    cuerpo = json.dumps(datos).encode("utf-8")
                    self.send_response(codigo)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(cuerpo)))
                    self.end_headers()
                    self.wfile.write(cuerpo)
                    return
                self.send_response(404)
                self.end_headers()

            def do_POST(self):
                if urlparse(self.path).path == "/login":
                    self.rfile.read(int(self.headers.get("Content-Length") or 0))
                    replica.sesion = True
                    return self._redir("/portada")
                self.send_response(404)
                self.end_headers()

            def _redir(self, a: str) -> None:
                self.send_response(302)
                self.send_header("Location", a)
                self.end_headers()

        return H
