#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Replica local del portal de radicacion de COOSALUD (ctamedicas.coosalud.com).

Sirve para probar tools/radicar_coosalud_portal.py sin tocar el portal real.
Copia lo que se ve en el manual de Yesid (10-12-2026) y en la guia publica del
portal: entrada con codigo, Cargar paquete, Resumen del envio, detalle de la
factura con "Descargar acuse" y Mis facturas con su buscador.

Uso:  python tests/test_tools/replica_portal_coosalud.py 8765 [--rechazar HUS1,HUS2] [--lentas HUS3:30]
      [--previas HUS4] [--manual]
Las pruebas la arrancan en un hilo con arrancar() (test_radicar_coosalud_portal.py).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import threading
import time
import uuid
from email.parser import BytesParser
from email.policy import default as POLICY
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

LOCK = threading.Lock()
ESTADO: dict = {"intentos": [], "envios": {}, "sig_id": 40000, "sig_env": 2629, "buscadas": []}
CONFIG: dict = {
    "rechazar": set(),
    "lentas": {},
    "validacion_s": 2.0,
    "auto_login": True,
    # v5 (10-12-2026): las facturas que muestran el recuadro «Avisos de soportes» al primer
    # clic en Enviar paquete (el segundo clic las manda), y los clics que el portal no oye.
    "avisos": set(),
    "clic_perdido": 0,
    # v9 (15-12-2026): como muestra la sede Cargar paquete. "texto": la unica sede, ya
    # escogida (hasta el 15-12). "lista": la lista nueva de las fotos de Yesid, sin
    # ninguna escogida. "select": la misma lista hecha con <select>. "sede_tarde_ms":
    # cuanto tarda la pagina en pintar la lista.
    "sede_ui": "texto",
    "sede_tarde_ms": 0,
    "sedes": [],
}

# Las dos sedes que muestra la lista desde el 15-12-2026 (fotos de Yesid).
SEDES_LISTA = [
    ("680010079201", "HOSPITAL UNIVERSITARIO DE SANTANDER"),
    ("680010079203", "Unidad Ambulatoria de Rehabilitación"),
]

PREVIAS = [
    ("HUS587764", "RAD-33917_20261210_112403", "Radicada · pendiente de auditoría"),
    ("HUS588535", "RAD-31232_20261210_095758", "Radicada · pendiente de auditoría"),
]


def cargar_previas(extra: list[str]) -> None:
    for fac, rad, est in PREVIAS + [
        (f, f"RAD-{30000 + i}_20261210_090000", "Radicada · pendiente de auditoría")
        for i, f in enumerate(extra)
    ]:
        ESTADO["sig_id"] += 1
        ESTADO["intentos"].append(
            {
                "id": ESTADO["sig_id"],
                "numero": fac,
                "envio": None,
                "fijo": est,
                "rad": rad,
                "recibida": "10/12/2026",
                "archivos": [],
            }
        )


def estado_de(it: dict) -> tuple[str, str]:
    if it.get("fijo"):
        return it["fijo"], it["rad"]
    env = ESTADO["envios"][it["envio"]]
    lim = CONFIG["lentas"].get(it["numero"], CONFIG["validacion_s"])
    if time.time() - env["creado"] < lim:
        return "En validación", ""
    if it["numero"] in CONFIG["rechazar"]:
        return "Rechazada · no radicada", ""
    return (
        "Radicada · pendiente de auditoría",
        f"RAD-{it['id']}_20261210_{time.strftime('%H%M%S', time.localtime(env['creado']))}",
    )


# Como en el portal real (simulacro de Yesid, 10-12-2026): el numero de la factura va
# en un <th scope="row"> con un enlace que se estira sobre toda la fila con una capa
# invisible (::after), y el "Ver" es solo un texto. Un clic sobre el "Ver" lo recibe
# la capa del enlace: "<a href="/facturas/33917"> ... subtree intercepts pointer events".
CSS = """body{font-family:sans-serif;margin:0} .app{display:flex} nav{width:200px;padding:10px} main{flex:1;padding:16px}
.kpi{display:inline-block;border:1px solid #ccc;padding:8px;margin:4px;width:150px} .bdg{background:#eef;padding:2px 6px}
table{border-collapse:collapse} td,th{border:1px solid #ddd;padding:4px} tr{position:relative}
.data-table-link::after{content:"";position:absolute;inset:0} .text-link{color:#06c;text-decoration:underline}"""


def celda_factura(iid: int, numero: str, debajo: str = "") -> str:
    """La primera celda de la fila, como en el portal real."""
    return (
        f'<th scope="row" class="data-table-cell"><a href="/facturas/{iid}" class="data-table-link">'
        f"{numero}</a>{debajo}</th>"
    )


def shell(cuerpo: str, titulo: str = "Radicación") -> str:
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{titulo}</title><style>{CSS}</style></head>
<body><header>COOSALUD Radicación de facturas electrónicas de venta en salud</header><div class="app"><nav>
<div>MENÚ</div><a href="/tablero">Tablero</a><br><a href="/cargar-paquete">Cargar paquete</a><br><a href="/facturas">Mis facturas</a>
<div>Radicador Uno<br>Tipo de operador: Radicación</div></nav><main>{cuerpo}</main></div></body></html>"""


def pag_login() -> str:
    auto = (
        "setTimeout(()=>document.getElementById('in').click(),800);" if CONFIG["auto_login"] else ""
    )
    return f"""<!doctype html><html><head><meta charset="utf-8"></head><body><h3>Ingresa a la plataforma</h3>
<label for="c">Correo electrónico</label><input id="c"><label for="p">Contraseña</label><input id="p" type="password">
<button id="in" onclick="fetch('/api/login',{{method:'POST'}}).then(()=>location.href='/verificar')">Ingresar</button>
<script>{auto}</script></body></html>"""


def pag_verificar() -> str:
    auto = (
        "setTimeout(()=>document.getElementById('v').click(),800);" if CONFIG["auto_login"] else ""
    )
    cajas = "".join('<input maxlength="1" size="1">' for _ in range(6))
    return f"""<!doctype html><html><head><meta charset="utf-8"></head><body><h3>Verifica tu ingreso</h3>{cajas}
<button id="v" onclick="fetch('/api/verificar',{{method:'POST'}}).then(()=>location.href='/tablero')">Verificar código</button>
<script>{auto}</script></body></html>"""


PAG_CARGAR = """<h1>Cargar paquete</h1><div>PRESTADOR ESE HOSPITAL UNIVERSITARIO DE SANTANDER NIT 900006037-4</div>
<div>1 Selecciona la sede y los archivos</div>
__SEDE_TEXTO__<div>Archivos del cargue</div>
<div><span id="lblSede">Sede (código de habilitación)</span> <button class="info" aria-label="Ayuda: qué es la sede">i</button></div><div id="cajaSede"></div>
<div>Arrastra aquí tus archivos o carpetas: XML, JSON de RIPS, CUV y PDF de soportes</div>
<button id="selArch">Seleccionar archivos</button> <button id="selCarp">Seleccionar carpeta</button>
<input type="file" id="fa" multiple hidden><input type="file" id="fc" webkitdirectory hidden>
<div id="lista"></div><div id="facs"></div>
<div id="panel"><h4>Envío</h4><div id="psede"></div>
<div>Facturas para enviar <b id="nc">0</b></div><div>Facturas pendientes <b id="np">0</b></div><div>Archivos sin asociar <b id="ns">0</b></div>
<button id="env" disabled>Enviar paquete</button><div id="aviso"></div>
<div>Se habilita cuando eliges la sede, al menos una factura trae su XML y no hay archivos leyéndose o subiéndose. Los avisos de soportes no impiden enviar.</div></div>
<script>
const files=[];const fa=document.getElementById('fa');
const AVISOS=__AVISOS__;let avisado=false;let perdidos=__PERDIDOS__;
const UI='__SEDE_UI__';const SEDES=__SEDES__;let sede=(UI==='texto')?'680010079201':'';
function panelSede(){const s=SEDES.find(x=>x[0]===sede);document.getElementById('psede').innerHTML=sede?(UI==='texto'?'<div>Sede '+sede+' · HOSPITAL UNIVERSITARIO DE SANTANDER</div>':'<div>Sede</div><div>'+sede+' · '+(s?s[1]:'')+' · Bucaramanga</div>'):'';}
function pintarSede(){const caja=document.getElementById('cajaSede');
 if(UI==='select'){caja.innerHTML='<select id="selSede" aria-labelledby="lblSede"><option value="">Elige la sede</option>'+SEDES.map(s=>'<option value="'+s[0]+'">'+s[0]+' · '+s[1]+' · Bucaramanga</option>').join('')+'</select>';
  document.getElementById('selSede').onchange=e=>{sede=e.target.value;panelSede();pintar();};return;}
 if(UI!=='lista')return;
 caja.innerHTML='<div role="combobox" tabindex="0" aria-haspopup="listbox" aria-expanded="false" aria-labelledby="lblSede" id="cb">Elige la sede</div>'+'<ul role="listbox" id="lb" style="display:none">'+SEDES.map(s=>'<li role="option" data-c="'+s[0]+'">'+s[0]+' · '+s[1]+' · Bucaramanga</li>').join('')+'</ul>';
 const cb=document.getElementById('cb'),lb=document.getElementById('lb');
 cb.onclick=()=>{const ab=lb.style.display!=='none';lb.style.display=ab?'none':'block';cb.setAttribute('aria-expanded',String(!ab));};
 lb.onclick=e=>{const li=e.target.closest('li');if(!li)return;sede=li.dataset.c;cb.textContent=li.textContent;lb.style.display='none';cb.setAttribute('aria-expanded','false');panelSede();pintar();};}
document.addEventListener('keydown',e=>{if(e.key==='Escape'){const lb=document.getElementById('lb');if(lb)lb.style.display='none';}});
panelSede();setTimeout(pintarSede,__SEDE_TARDE__);
document.getElementById('selArch').onclick=()=>fa.click();
fa.onchange=()=>{for(const f of fa.files){const o={file:f,estado:'Leyendo…'};files.push(o);setTimeout(()=>{o.estado='Leído';pintar();},300+Math.random()*500);}fa.value='';pintar();};
function inv(n){let m;
 if(m=n.match(/^([A-Z]+\\d+)\\.xml$/i))return{fac:m[1].toUpperCase(),t:'xml'};
 if(m=n.match(/^CUV_([A-Z]+\\d+)\\.json$/i))return{fac:m[1].toUpperCase(),t:'cuv'};
 if(m=n.match(/^([A-Z]+\\d+)\\.json$/i))return{fac:m[1].toUpperCase(),t:'rips'};
 if(m=n.match(/^([A-Z]{3})_(\\d+)_([A-Z]+\\d+)(_[A-Z]{1,3}_[0-9A-Z]+)?\\.pdf$/i))return{fac:m[3].toUpperCase(),t:'sop'};
 if(m=n.match(/(HUS\\d{5,})/i))return{fac:m[1].toUpperCase(),t:'sinid'};
 return{fac:null,t:'x'};}
function pintar(){
 document.getElementById('lista').innerHTML=files.map((o,i)=>'<div>PDF '+o.file.name+' <span class="bdg">'+o.estado+'</span> <button class="quitar" data-i="'+i+'">Quitar</button></div>').join('');
 const g={};let sin=0;
 for(const o of files){const r=inv(o.file.name);if(!r.fac){sin++;continue;}g[r.fac]=g[r.fac]||{xml:0,rips:0,cuv:0,an:[]};
  if(r.t==='sop'||r.t==='sinid')g[r.fac].an.push([o.file.name,r.t]);else g[r.fac][r.t]=1;}
 let comp=0,pend=0,h='';
 for(const [fac,x] of Object.entries(g)){const ok=x.xml&&x.rips&&x.cuv;if(ok)comp++;else pend++;
  h+='<div><b>Factura '+fac+'</b> <span class="bdg">'+(ok?'Completa':'Incompleta')+'</span> '+x.an.length+' anexos'+x.an.map(a=>'<div>'+a[0]+' <span>'+(a[1]==='sop'?'Soporte':'Soporte sin identificar · revisa el nombre')+'</span></div>').join('')+'</div>';}
 const tot=Object.keys(g).length;
 document.getElementById('facs').innerHTML='<h4>Facturas del cargue</h4><div>'+comp+' de '+tot+' factura'+(tot===1?'':'s')+' completa'+(comp===1?'':'s')+'.</div>'+h;
 document.getElementById('nc').textContent=comp;document.getElementById('np').textContent=pend;document.getElementById('ns').textContent=sin;
 const leyendo=files.some(o=>o.estado!=='Leído');document.getElementById('env').disabled=!(sede&&comp>0&&!leyendo);}
document.getElementById('lista').onclick=e=>{const b=e.target.closest('.quitar');if(!b)return;files.splice(+b.dataset.i,1);pintar();};
document.getElementById('env').onclick=async()=>{const b=document.getElementById('env');
 if(perdidos>0){perdidos--;return;}
 const con=[...new Set(files.map(o=>inv(o.file.name).fac).filter(f=>f&&AVISOS.includes(f)))];
 if(con.length&&!avisado){avisado=true;
  document.getElementById('aviso').innerHTML='<h4>Avisos de soportes</h4><div>Estas facturas tienen avisos en sus soportes. Puedes enviarlas así o volver a las facturas para corregirlas.</div>'+con.map(f=>'<div>Factura '+f+': falta el soporte exigido EPI</div>').join('');
  return;}
 b.disabled=true;b.textContent='Enviando…';
 // Como el portal real (10-12-2026): si un archivo escogido se borró o cambió, no envía nada.
 try{for(const o of files)await o.file.arrayBuffer();}catch(e){b.disabled=false;b.textContent='Enviar paquete';
  document.getElementById('aviso').textContent='No se pudo preparar el paquete: un archivo elegido ya no se puede leer. Quítalo, vuelve a cargarlo y envía de nuevo.';return;}
 const fd=new FormData();fd.append('sede',sede);for(const o of files)fd.append('archivos',o.file,o.file.name);
 const r=await fetch('/api/enviar',{method:'POST',body:fd});const j=await r.json();location.href='/facturas/envios/'+j.uuid;};
</script>"""


def pag_envio(uid: str) -> str:
    env = ESTADO["envios"][uid]
    its = [it for it in ESTADO["intentos"] if it["envio"] == uid]
    cuenta = {
        "Pendientes de auditoría": 0,
        "Devueltas": 0,
        "No radicadas": 0,
        "En validación": 0,
        "Pendientes de completar": 0,
    }
    filas, rad_filas = [], []
    for it in its:
        est, rad = estado_de(it)
        if est.startswith("Radicada"):
            cuenta["Pendientes de auditoría"] += 1
            rad_filas.append(
                f'<tr class="rad" style="display:none">{celda_factura(it["id"], it["numero"])}<td>$333.500</td><td>{rad}</td><td>10/12/2026</td><td><span class="bdg">{est}</span></td><td>—</td></tr>'
            )
        else:
            if est.startswith("Rechazada"):
                cuenta["No radicadas"] += 1
                motivo = "El Ministerio de Salud informó que el CUV no es válido."
            else:
                cuenta["En validación"] += 1
                motivo = ""
            filas.append(
                f'<tr>{celda_factura(it["id"], it["numero"])}<td>$333.500</td><td>–</td><td>10/12/2026</td><td><span class="bdg">{est}</span></td><td>{motivo}</td></tr>'
            )
    kpis = f'<div class="kpi"><div>{len(its)}</div><div>Total del envío</div></div>' + "".join(
        f'<div class="kpi"><div>{v}</div><div>{k}</div></div>' for k, v in cuenta.items()
    )
    proceso = (
        "El envío sigue en proceso"
        if cuenta["En validación"]
        else f"Las {cuenta['Pendientes de auditoría']} facturas quedaron radicadas y pendientes de auditoría."
    )
    lote = ""
    if rad_filas:
        n = len(rad_filas)
        lote = (
            f'<tr class="lote"><td colspan="5">{n} factura{"s" if n > 1 else ""} radicada{"s" if n > 1 else ""} · pendientes de auditoría</td>'
            f"<td><a href=\"#\" id=\"tg\" onclick=\"document.querySelectorAll('tr.rad').forEach(r=>r.style.display='');this.textContent='Ocultar facturas';return false;\">Ver facturas</a></td></tr>"
        )
    return shell(f"""<h1>Resumen del envío</h1><button>Descargar documentos (.zip)</button>
<h3>Datos del envío</h3><div>Envío ENV-{env["num"]:06d}</div><div>Fecha y hora del envío 10/12/2026</div>
<div>Código de habilitación de la sede {env.get("sede") or "680010079201"}</div>{kpis}<div>{proceso}</div>
<h3>Facturas del envío</h3><button>Descargar Excel</button><table><tr><th>FACTURA</th><th>VALOR</th><th>NÚMERO DE RADICACIÓN</th><th>FECHA</th><th>ESTADO</th><th>MOTIVO</th></tr>
{"".join(filas)}{lote}{"".join(rad_filas)}</table><h3>Avance por validación</h3><div>Integridad del paquete 1 · Pasó</div>""")


def pag_detalle(iid: int) -> str:
    it = next(x for x in ESTADO["intentos"] if x["id"] == iid)
    est, rad = estado_de(it)
    descargas = ""
    if rad:
        descargas = f"""<h3>Descargas</h3><button id="da">Descargar acuse</button> <button>Descargar acuse en JSON</button> <button>Descargar acuse en TXT</button>
<script>document.getElementById('da').onclick=async()=>{{const r=await fetch('/api/acuse/{iid}.pdf');const b=await r.blob();
const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='Acuse_{it["numero"]}.pdf';document.body.appendChild(a);a.click();a.remove();}};</script>"""
    return shell(f"""<h3>Estado de la validación</h3><div>{est}</div><h3>Datos de la factura</h3>
<div>Número único {rad or "—"}</div><div>Número de factura {it["numero"]}</div>{descargas}<h3>Archivos</h3>""")


def pag_facturas() -> str:
    return shell("""<h1>Mis facturas</h1><div><label>Estado <select><option>Todos los estados</option></select></label>
<label>Recibida desde <input type="text" placeholder="dd/mm/aaaa"></label><label>Recibida hasta <input type="text" placeholder="dd/mm/aaaa"></label></div>
<label for="q">Número de factura, número único o devolución</label><input id="q" type="text"><button id="b">Buscar</button> <button id="xl">Descargar Excel</button>
<table id="t"><thead><tr><th>Factura</th><th>Estado</th><th>Recibida</th><th>Radicada</th><th>Número único</th><th></th></tr></thead><tbody id="tb"></tbody></table>
<script>
async function cargar(q){const r=await fetch('/api/buscar?q='+encodeURIComponent(q||''));const j=await r.json();
 document.getElementById('tb').innerHTML=j.length?j.map(x=>'<tr><th scope="row" class="data-table-cell"><a href="/facturas/'+x.id+'" class="data-table-link">'+x.numero+'</a><br><span>'+x.intento+'</span></th><td><span class="bdg">'+x.estado+'</span></td><td>'+x.recibida+'</td><td>'+(x.rad?'10/12/2026':'—')+'</td><td>'+(x.rad||'—')+'</td><td><span class="text-link">Ver</span></td></tr>').join(''):'<tr><td colspan="6">No se encontraron facturas</td></tr>';}
document.getElementById('b').onclick=()=>setTimeout(()=>cargar(document.getElementById('q').value),400);cargar('');
document.getElementById('xl').onclick=async()=>{const r=await fetch('/api/excel');const b=await r.blob();
 const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='Mis_facturas.xlsx';document.body.appendChild(a);a.click();a.remove();};
</script>""")


def pdf_simple(renglones: list[str]) -> bytes:
    """Un PDF de una hoja con esos renglones (Helvetica), que pypdf sabe leer."""

    def esc(t: str) -> str:
        return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    flujo = "BT /F1 8 Tf 10 TL 30 810 Td\n" + "".join(f"({esc(r)}) Tj T*\n" for r in renglones)
    flujo += "ET"
    objetos = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
        "/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(flujo.encode('latin-1'))} >>\nstream\n{flujo}\nendstream",
    ]
    salida = b"%PDF-1.4\n"
    posiciones = []
    for i, obj in enumerate(objetos, 1):
        posiciones.append(len(salida))
        salida += f"{i} 0 obj\n{obj}\nendobj\n".encode("latin-1")
    xref = len(salida)
    salida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    salida += b"".join(f"{p:010d} 00000 n \n".encode() for p in posiciones)
    salida += (
        f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return salida


def acuse_pdf(it: dict) -> bytes:
    """El acuse con la forma del real (Acuse_HUS587764.pdf, 10-12-2026): la tabla
    ARCHIVOS RECIBIDOS con la huella SHA-256 de lo que llego, partida en 50 + 14."""
    _, rad = estado_de(it)
    cuv = hashlib.sha384(it["numero"].encode()).hexdigest()  # 96 letras, como el CUV real
    r = [
        "Acuse de radicacion",
        "Generado el 10/12/2026 11:24 (hora de Bogota)",
        "Radicada",
        "Numero unico de radicacion",
        rad,
        "DATOS DE LA FACTURA",
        f"NIT 900006037 Llave 900006037|{it['numero']}",
        f"Cod. habilitacion 6800100792 CUV {cuv[:33]}",
        cuv[33:66],
        cuv[66:],
        "VALIDACION PREVIA A LA RADICACION",
        "Integridad del paquete Paso",
        "ARCHIVOS RECIBIDOS",
        "Nombre Tipo SHA-256",
    ]
    for nombre, _, sha in sorted(it["archivos"], key=lambda a: a[0].lower()):
        if nombre.lower().endswith(".xml"):
            r += [f"{nombre} Factura electronica ", "(XML)", sha[:50], sha[50:]]
            continue
        if nombre.lower().startswith("cuv_"):
            tipo = "CUV"
        elif nombre.lower().endswith(".json"):
            tipo = "RIPS"
        else:
            tipo = "Soporte"
        r += [f"{nombre} {tipo} {sha[:50]}", sha[50:]]
    r.append(
        "Documento generado automaticamente por Radicacion Coosalud Codigo de verificacion:"
        " 9619FEDBDA Pagina 1 de 1"
    )
    return pdf_simple(r)


def excel_facturas() -> bytes:
    """El Excel de "Mis facturas" (Descargar Excel): un renglon por intento."""
    import io

    from openpyxl import Workbook

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Facturas"
    hoja.append(["Mis facturas · Radicación Coosalud"])
    hoja.append([])
    hoja.append(["Factura", "Intento", "Estado", "Recibida", "Radicada", "Número único"])
    for it in reversed(ESTADO["intentos"]):
        est, rad = estado_de(it)
        mismos = [x for x in ESTADO["intentos"] if x["numero"] == it["numero"]]
        intento = f"Intento {mismos.index(it) + 1} de {len(mismos)}"
        hoja.append(
            [it["numero"], intento, est, it["recibida"], "10/12/2026" if rad else "", rad or ""]
        )
    buf = io.BytesIO()
    libro.save(buf)
    return buf.getvalue()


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

    def _ok(self) -> bool:
        return "ok=1" in (self.headers.get("Cookie") or "")

    def do_GET(self):
        u = urlparse(self.path)
        ruta = u.path
        if ruta == "/login":
            return self._enviar(pag_login())
        if ruta == "/verificar":
            return self._enviar(pag_verificar())
        if not self._ok():
            self.send_response(302)
            self.send_header("Location", "/login")
            self.end_headers()
            return
        with LOCK:
            if ruta in ("/", "/tablero"):
                return self._enviar(shell("<h1>Tablero</h1><h3>Facturas recientes</h3>"))
            if ruta == "/cargar-paquete":
                perdidos, CONFIG["clic_perdido"] = CONFIG["clic_perdido"], 0  # solo la primera vez
                pagina = PAG_CARGAR.replace("__AVISOS__", json.dumps(sorted(CONFIG["avisos"])))
                ui = CONFIG["sede_ui"]
                texto = (
                    "<div>SEDE HOSPITAL UNIVERSITARIO DE SANTANDER 680010079201 · Bucaramanga</div>\n"
                    if ui == "texto"
                    else ""
                )
                pagina = (
                    pagina.replace("__SEDE_TEXTO__", texto)
                    .replace("__SEDE_UI__", ui)
                    .replace("__SEDES__", json.dumps(CONFIG["sedes"] or SEDES_LISTA))
                    .replace("__SEDE_TARDE__", str(int(CONFIG["sede_tarde_ms"])))
                )
                return self._enviar(shell(pagina.replace("__PERDIDOS__", str(perdidos))))
            if ruta == "/facturas":
                return self._enviar(pag_facturas())
            m = re.match(r"^/facturas/envios/([0-9a-f-]+)$", ruta)
            if m:
                return self._enviar(pag_envio(m.group(1)))
            m = re.match(r"^/facturas/(\d+)$", ruta)
            if m:
                return self._enviar(pag_detalle(int(m.group(1))))
            m = re.match(r"^/api/acuse/(\d+)\.pdf$", ruta)
            if m:
                it = next(x for x in ESTADO["intentos"] if x["id"] == int(m.group(1)))
                return self._enviar(acuse_pdf(it), "application/pdf")
            if ruta == "/api/excel":
                return self._enviar(
                    excel_facturas(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            if ruta == "/api/buscar":
                q = (parse_qs(u.query).get("q") or [""])[0].strip().upper()
                if q:
                    ESTADO["buscadas"].append(q)  # para comprobar que busca solo lo que hace falta
                its = [it for it in reversed(ESTADO["intentos"]) if not q or it["numero"] == q]
                res = []
                for it in its[:100]:
                    est, rad = estado_de(it)
                    mismos = [x for x in ESTADO["intentos"] if x["numero"] == it["numero"]]
                    res.append(
                        {
                            "id": it["id"],
                            "numero": it["numero"],
                            "estado": est,
                            "rad": rad,
                            "recibida": it["recibida"],
                            "intento": f"Intento {mismos.index(it) + 1} de {len(mismos)}",
                        }
                    )
                return self._enviar(json.dumps(res), "application/json")
        self._enviar("no", "text/plain", 404)

    def do_POST(self):
        if self.path == "/api/login":
            return self._enviar("{}", "application/json", extra={"Set-Cookie": "s=1; Path=/"})
        if self.path == "/api/verificar":
            return self._enviar("{}", "application/json", extra={"Set-Cookie": "ok=1; Path=/"})
        if not self._ok():
            return self._enviar("no", "text/plain", 401)
        if self.path == "/api/enviar":
            n = int(self.headers.get("Content-Length") or 0)
            cuerpo = self.rfile.read(n)
            msg = BytesParser(policy=POLICY).parsebytes(
                b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + cuerpo
            )
            archivos = []
            sede = ""
            for parte in msg.iter_parts():
                nombre = parte.get_filename()
                datos = parte.get_payload(decode=True) or b""
                if nombre is None:
                    if parte.get_param("name", header="content-disposition") == "sede":
                        sede = datos.decode("utf-8", "replace").strip()
                    continue
                archivos.append((nombre, len(datos), hashlib.sha256(datos).hexdigest()))
            time.sleep(1.0)
            grupos: dict[str, list] = {}
            for a in archivos:
                m = (
                    re.match(r"^([A-Z]+\d+)\.(xml|json)$", a[0], re.I)
                    or re.match(r"^CUV_([A-Z]+\d+)\.json$", a[0], re.I)
                    or re.match(r"^[A-Z]{3}_\d+_([A-Z]+\d+)", a[0], re.I)
                )
                if m:
                    grupos.setdefault(m.group(1).upper(), []).append(a)
            with LOCK:
                uid = str(uuid.uuid4())
                ESTADO["envios"][uid] = {
                    "num": ESTADO["sig_env"],
                    "creado": time.time(),
                    "sede": sede,
                }
                ESTADO["sig_env"] += 1
                for fac, arch in grupos.items():
                    nombres = {x[0].lower() for x in arch}
                    if {
                        f"{fac.lower()}.xml",
                        f"{fac.lower()}.json",
                        f"cuv_{fac.lower()}.json",
                    } <= nombres:
                        ESTADO["sig_id"] += 1
                        ESTADO["intentos"].append(
                            {
                                "id": ESTADO["sig_id"],
                                "numero": fac,
                                "envio": uid,
                                "fijo": None,
                                "rad": "",
                                "recibida": "10/12/2026",
                                "archivos": arch,
                            }
                        )
            return self._enviar(json.dumps({"uuid": uid}), "application/json")
        self._enviar("no", "text/plain", 404)


def configurar(
    rechazar=(),
    lentas=None,
    previas=(),
    manual: bool = False,
    validacion_s: float = 2.0,
    avisos=(),
    clic_perdido: int = 0,
    sede_ui: str = "texto",
    sede_tarde_ms: int = 0,
    sedes=(),
) -> None:
    """Deja la replica como recien abierta: sin envios, con las facturas ya radicadas de siempre."""
    with LOCK:
        ESTADO.clear()
        ESTADO.update(
            {"intentos": [], "envios": {}, "sig_id": 40000, "sig_env": 2629, "buscadas": []}
        )
        CONFIG.update(
            {
                "rechazar": {x.strip().upper() for x in rechazar if x.strip()},
                "lentas": {k.strip().upper(): float(v) for k, v in (lentas or {}).items()},
                "validacion_s": validacion_s,
                "auto_login": not manual,
                "avisos": {x.strip().upper() for x in avisos if x.strip()},
                "clic_perdido": clic_perdido,
                "sede_ui": sede_ui,
                "sede_tarde_ms": sede_tarde_ms,
                "sedes": [list(s) for s in sedes],
            }
        )
        cargar_previas([x.strip().upper() for x in previas if x.strip()])


def arrancar(puerto: int = 0, **opciones) -> tuple[ThreadingHTTPServer, str]:
    """Para las pruebas: la replica en un hilo. Devuelve el servidor (para .shutdown()) y su URL."""
    configurar(**opciones)
    srv = ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("puerto", type=int)
    ap.add_argument("--rechazar", default="")
    ap.add_argument("--lentas", default="")
    ap.add_argument(
        "--previas", default="", help="facturas ya radicadas en el portal, separadas por coma"
    )
    ap.add_argument("--manual", action="store_true", help="sin entrada automatica")
    a = ap.parse_args()
    lentas = dict(par.split(":") for par in filter(None, a.lentas.split(",")))
    configurar(a.rechazar.split(","), lentas, a.previas.split(","), a.manual)
    srv = ThreadingHTTPServer(("127.0.0.1", a.puerto), Manejador)
    print(f"replica en http://127.0.0.1:{a.puerto}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
