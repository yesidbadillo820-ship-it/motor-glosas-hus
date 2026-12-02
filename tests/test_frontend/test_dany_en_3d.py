"""D.A.N.Y en 3D: el muñeco de nieve de Yesid, en Navidad (02-12-2026, P-291).

Yesid, 02-12-2026: «quiero este muñeco tal cual literal osea el mismo no quiero
otro». Él mismo pasó la imagen de su muñeco a 3D con TRELLIS (Hugging Face) y mandó
el modelo. A «¿lo meto así al motor de verdad, en lugar del D.A.N.Y plano de hoy?»
contestó: «si». Lo hace `static/dany3d.js`, encima del plano (`static/glosin.js`).

Se prueba:
- por el texto: las dos páginas lo cargan después del plano; Three.js está tal cual
  salió del registro de npm; el muñeco es el de Yesid y el motor sabe leerlo; nada
  sale a internet;
- la herramienta que prepara el muñeco (`tools/preparar_modelo_dany.py`): deja la
  misma forma en menos bytes y avisa lo que el motor no sabría leer; le copia la rama
  que le faltaba; y el muñeco del motor tiene los 3 botones en línea;
- el motor sirve los dos archivos (Three.js como código, para que el navegador lo
  pueda importar);
- en el navegador, con los archivos de verdad de `static/`: en Navidad sale el 3D en
  la caja y en la barra, con los adornos de cada estado; salta al celebrar; se para
  cuando D.A.N.Y se esconde; con menos movimiento se queda quieto; sin tarjeta de
  video, sin WebGL, fuera de Navidad o en pantalla angosta queda el plano y no se baja
  nada.

El contenedor no tiene tarjeta de video: el 3D lo dibuja el procesador (SwiftShader).
El motor, en ese caso, deja el plano (gastaba el 363 % de un núcleo, medido el
02-12-2026). La prueba pone `window.DANY3D_ACEPTAR_SIN_TARJETA_DE_VIDEO` para verlo
de todos modos, y entonces dibuja despacio (4 cuadros por segundo).
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

import pytest

from test_la_pagina_se_recarga_sola import _modulos_de_node

RAIZ = Path(__file__).resolve().parents[2]
STATIC = RAIZ / "static"
DANY3D = (STATIC / "dany3d.js").read_text(encoding="utf-8")
GLOSIN = (STATIC / "glosin.js").read_text(encoding="utf-8")
TRES = STATIC / "vendor" / "three.module.min-0.160.0.js"
MODELO = STATIC / "dany" / "dany-navidad-botones-en-linea-20261202.glb"

# La huella de Three.js 0.160.0 (build/three.module.min.js del paquete de npm, cuya
# integridad coincide con la del registro) y la del muñeco preparado para el motor.
HUELLA_TRES = "3e690ac7d180b0aadf0891bea39eec643e29e2d3e75c99b18689518665f69ba6"
HUELLA_MODELO = "68c907f8d6b0f945130a36c9e454fcc7e2785e8c434e92e555da04fc6ef9549f"

sys.path.insert(0, str(RAIZ / "tools"))
import preparar_modelo_dany as prep  # noqa: E402


# ── Por el texto ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("pagina", ["index.html", "v2.html"])
def test_las_dos_paginas_lo_cargan_justo_despues_del_plano(pagina):
    html = (STATIC / pagina).read_text(encoding="utf-8")
    plano = html.index('<script src="/static/glosin.js"></script>')
    tres_d = html.index('<script src="/static/dany3d.js"></script>')
    assert plano < tres_d
    # Entre los dos solo va el comentario que dice qué es.
    assert "<script" not in html[plano + 10 : tres_d]


def test_el_plano_avisa_cuando_monta_a_dany():
    assert "new CustomEvent('glosin:montado', { detail: caja })" in GLOSIN
    assert "document.addEventListener('glosin:montado'" in DANY3D
    assert "enganchar(document.getElementById('glosin'))" in DANY3D


def test_three_esta_en_el_motor_tal_cual_salio_del_registro():
    datos = TRES.read_bytes()
    assert hashlib.sha256(datos).hexdigest() == HUELLA_TRES, (
        "Three.js cambió: si se actualizó, actualizar static/vendor/LEEME.md y esta prueba"
    )
    assert "Three.js Authors" in datos[:200].decode("utf-8")
    assert 'const t="160"' in datos[:400].decode("utf-8")
    # No importa nada: es un solo archivo, que se pide tal cual.
    assert b" from'" not in datos and b' from"' not in datos and b"import(" not in datos
    assert HUELLA_TRES in (STATIC / "vendor" / "LEEME.md").read_text(encoding="utf-8")


def test_pide_lo_suyo_al_motor_y_nada_a_internet():
    assert "var TRES = '/static/vendor/three.module.min-0.160.0.js';" in DANY3D
    assert "var MODELO = '/static/dany/dany-navidad-botones-en-linea-20261202.glb';" in DANY3D
    assert TRES.exists() and MODELO.exists()
    assert not re.search(r"https?://", DANY3D)


def test_sale_solo_en_navidad_y_con_tarjeta_de_video():
    assert "getAttribute('data-skin') === 'navidad'" in DANY3D
    assert "failIfMajorPerformanceCaveat: !aceptar" in DANY3D
    for nombre in ("swiftshader", "llvmpipe", "basic render"):
        assert nombre in DANY3D.lower()
    # La tarjeta se mira antes de bajar Three.js y el muñeco.
    cargar = DANY3D[DANY3D.index("function cargar()") :]
    assert cargar.index("contextoConTarjeta()") < cargar.index("import(TRES)")


def test_cuida_el_equipo():
    assert "var CUADROS_POR_SEGUNDO = 30;" in DANY3D
    assert "prefers-reduced-motion: reduce" in DANY3D
    assert "IntersectionObserver" in DANY3D and "document.hidden" in DANY3D
    assert "caja.hidden" in DANY3D


# ── El muñeco y la herramienta que lo prepara ───────────────────────────────


def test_el_muneco_del_motor_es_el_de_yesid_y_el_motor_lo_sabe_leer():
    datos = MODELO.read_bytes()
    assert hashlib.sha256(datos).hexdigest() == HUELLA_MODELO
    assert HUELLA_MODELO in (STATIC / "dany" / "LEEME.md").read_text(encoding="utf-8")
    assert prep.revisar(datos) == []
    d, _ = prep.leer_glb(datos)
    # La malla que mandó Yesid (14.798 vértices y 23.757 triángulos), más la rama copiada
    # (574 vértices y 685 triángulos), con la foto en JPG.
    acc = d["accessors"]
    prim = d["meshes"][0]["primitives"][0]
    assert acc[prim["attributes"]["POSITION"]]["count"] == 14798 + 574
    assert acc[prim["indices"]]["count"] == (23757 + 685) * 3
    assert d["images"][0]["mimeType"] == "image/jpeg"
    # Menos de 500 KB, el tope de .pre-commit-config.yaml.
    assert len(datos) < 500 * 1024


def test_tiene_los_dos_brazos():
    """Yesid: «es que solo salio con un solo brazo». Con la rama copiada, el muñeco abre
    los brazos casi igual a cada lado del centro del cuerpo."""
    d, b = prep.leer_glb(MODELO.read_bytes())
    a = d["accessors"][d["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]
    v = d["bufferViews"][a["bufferView"]]
    pos = struct.unpack_from(f"<{a['count'] * 3}f", b, v.get("byteOffset", 0))
    xs, ys = pos[0::3], pos[1::3]
    ymin, alto = min(ys), max(ys) - min(ys)
    abajo = [x for x, y in zip(xs, ys) if y < ymin + alto * 0.3]
    centro = (min(abajo) + max(abajo)) / 2
    izquierda, derecha = centro - min(xs), max(xs) - centro
    assert abs(izquierda - derecha) / max(izquierda, derecha) < 0.1, (izquierda, derecha)


def test_los_botones_van_en_linea():
    """Yesid: «los botones salieron torcidos» (02-12-2026). TRELLIS le puso 4 en zigzag; en
    su imagen son 3 en línea, en el centro del pecho. El muñeco del motor tiene 3, uno
    debajo del otro y a la misma distancia."""
    b = prep.botones(MODELO.read_bytes())
    assert len(b) == 3, b
    xs = [c[0] for c in b]
    assert max(xs) - min(xs) < 0.006, xs
    arriba, abajo = b[0][1] - b[1][1], b[1][1] - b[2][1]
    assert abs(arriba - abajo) / max(arriba, abajo) < 0.15, (arriba, abajo)


def test_la_herramienta_no_toca_un_muneco_que_no_tenga_los_4_botones_torcidos():
    """Las medidas de --enderezar-botones son las del modelo del 02-12: con otro muñeco (o
    con este, que ya está derecho) no toca nada y lo dice."""
    with pytest.raises(ValueError, match="no están los 4 botones torcidos"):
        prep.enderezar_botones(MODELO.read_bytes())


def test_la_nieve_es_mate_y_se_ve_nitida_y_grande():
    """«me gusta la propuesta» (02-12-2026): mate (la nieve salía gris con el metálico
    que el formato pone cuando el archivo no dice nada), con el doble de puntos y de
    130 sobre la caja de «Analizar»."""
    assert "metalness: 0," in DANY3D and "metalness: 1" not in DANY3D
    assert "var dpr = 2;" in DANY3D
    assert "var LADO_EN_LA_CAJA = 130;" in DANY3D
    assert "'.gl.gl-caja.gl-con-3d{--gl-lado:' + LADO_EN_LA_CAJA + 'px}'" in DANY3D


def test_el_plano_se_acomoda_con_lo_que_mide_el_muneco():
    """El sitio que pide sobre la caja sale de --gl-lado (80 el plano), y se vuelve a
    medir cuando el botón cambia de tamaño."""
    assert (
        "'.gl-caja{--gl-lado:80px;position:absolute;left:18px;top:calc(4px - var(--gl-lado));z-index:6}'"
        in GLOSIN
    )
    assert "var ALTO = lado - 2;" in GLOSIN and "var ANCHO = lado + 16;" in GLOSIN
    assert "mirar.observe(boton);" in GLOSIN


def _foto(lado: int, formato: str = "PNG") -> bytes:
    from PIL import Image

    salida = io.BytesIO()
    Image.new("RGB", (lado, lado), (200, 40, 40)).save(salida, formato)
    return salida.getvalue()


def _glb_de_prueba(lado_foto: int = 8, **cambios) -> bytes:
    """Un triángulo con su foto de color, como los que saca TRELLIS."""
    xyz = cambios.pop("posiciones", (0, 0, 0, 1, 0, 0, 0, 1, 0))
    pos = struct.pack(f"<{len(xyz)}f", *xyz)
    uv = struct.pack(f"<{len(xyz) // 3 * 2}f", *([0.5] * (len(xyz) // 3 * 2)))
    ids = cambios.pop("triangulo", (0, 1, 2))
    tri = struct.pack(f"<{len(ids)}I", *ids)
    foto = _foto(lado_foto)
    partes = [tri, pos, uv, foto]
    binario = bytearray()
    vistas = []
    for p in partes:
        binario.extend(b"\0" * (-len(binario) % 4))
        vistas.append({"buffer": 0, "byteOffset": len(binario), "byteLength": len(p)})
        binario.extend(p)
    d = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [
            {
                "primitives": [
                    {"attributes": {"POSITION": 1, "TEXCOORD_0": 2}, "indices": 0, "material": 0}
                ]
            }
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5125,
                "count": 3,
                "type": "SCALAR",
                "max": [2],
                "min": [0],
            },
            {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": 3, "type": "VEC2"},
        ],
        "bufferViews": vistas,
        "buffers": [{"byteLength": len(binario)}],
        "images": [{"bufferView": 3, "mimeType": "image/png"}],
        "textures": [{"source": 0}],
        "materials": [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}],
    }
    for cambio in cambios.values():
        cambio(d)
    return prep.escribir_glb(d, bytes(binario))


def test_la_herramienta_deja_la_misma_forma():
    original = _glb_de_prueba()
    assert prep.revisar(original) == []
    nuevo = prep.aligerar(original)
    assert prep.revisar(nuevo) == []
    d0, b0 = prep.leer_glb(original)
    d1, b1 = prep.leer_glb(nuevo)

    def datos(d, b, i):
        a = d["accessors"][i]
        v = d["bufferViews"][a["bufferView"]]
        return a, b[v["byteOffset"] : v["byteOffset"] + v["byteLength"]]

    # Las posiciones y las coordenadas de la foto, byte a byte.
    for i in (1, 2):
        assert datos(d0, b0, i)[1] == datos(d1, b1, i)[1]
    # Los mismos triángulos, con números cortos.
    a, tri = datos(d1, b1, 0)
    assert a["componentType"] == 5123 and struct.unpack("<3H", tri) == (0, 1, 2)
    assert d1["images"][0]["mimeType"] == "image/jpeg"


def test_la_herramienta_copia_la_rama_en_espejo():
    pos = (-0.2, -0.4, 0, 0.2, -0.4, 0, 0, -0.3, 0, 0.2, 0.0, 0.1, 0.3, 0.1, 0.1, 0.25, 0.2, 0.1)

    def puntos(d):
        d["accessors"][1]["count"] = 6
        d["accessors"][0]["count"] = 6
        d["accessors"][0]["max"] = [5]
        d["accessors"][2]["count"] = 6

    original = _glb_de_prueba(posiciones=pos, triangulo=(0, 1, 2, 3, 4, 5), puntos=puntos)
    assert prep.revisar(original) == []
    nuevo = prep.espejar_rama(original)
    assert prep.revisar(nuevo) == []
    d, b = prep.leer_glb(nuevo)
    a = d["accessors"][1]
    assert a["count"] == 9 and d["accessors"][0]["count"] == 9
    v = d["bufferViews"][a["bufferView"]]
    copia = struct.unpack_from("<9f", b, v["byteOffset"] + 6 * 12)
    # El centro del cuerpo es 0: la copia queda en -x, corrida 0,02 hacia adentro.
    assert [round(x, 4) for x in copia[0::3]] == [-0.18, -0.28, -0.23]
    assert [round(y, 4) for y in copia[1::3]] == [0.0, 0.1, 0.2]
    assert [round(z, 4) for z in copia[2::3]] == [0.1, 0.1, 0.1]


def test_la_foto_grande_se_achica_a_512():
    from PIL import Image

    d, b = prep.leer_glb(prep.aligerar(_glb_de_prueba(lado_foto=1024)))
    v = d["bufferViews"][d["images"][0]["bufferView"]]
    assert Image.open(io.BytesIO(b[v["byteOffset"] : v["byteOffset"] + v["byteLength"]])).size == (
        512,
        512,
    )


def _dos_mallas(d):
    d["meshes"].append(d["meshes"][0])


def _intercalado(d):
    d["bufferViews"][1]["byteStride"] = 12


def _sin_foto(d):
    d["materials"][0]["pbrMetallicRoughness"] = {}


def _extension(d):
    d["extensionsUsed"] = ["KHR_draco_mesh_compression"]


@pytest.mark.parametrize(
    "datos,dice",
    [
        (b"", "demasiado corto"),
        (b"PK\x03\x04" + b"\0" * 40, "no es un modelo GLB 2.0"),
        (_glb_de_prueba(mallas=_dos_mallas), "una sola pieza"),
        (_glb_de_prueba(triangulo=(0, 1, 7)), "vértice que no existe"),
        (_glb_de_prueba(intercalado=_intercalado), "intercalado"),
        (_glb_de_prueba(sin_foto=_sin_foto), "foto de su color"),
        (_glb_de_prueba(extension=_extension), "extensiones"),
    ],
)
def test_avisa_lo_que_el_motor_no_sabria_leer(datos, dice):
    problemas = prep.revisar(datos)
    assert any(dice in p for p in problemas), problemas


# ── El motor los sirve ──────────────────────────────────────────────────────


def test_el_motor_sirve_el_muneco_y_three_como_codigo():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        r = c.get("/static/dany/dany-navidad-botones-en-linea-20261202.glb")
        assert r.status_code == 200 and r.content == MODELO.read_bytes()
        r = c.get("/static/vendor/three.module.min-0.160.0.js")
        assert r.status_code == 200
        # El navegador solo importa un módulo si llega como JavaScript.
        assert "javascript" in r.headers["content-type"]
        assert r.headers.get("cache-control") == "no-cache"


# ── En el navegador ─────────────────────────────────────────────────────────

_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const STATIC = process.argv[2];
const salida = { errores: [] };

const PAGINA = (op) => `<!doctype html><html${op.navidad === false ? '' : ' data-skin="navidad"'}><head><meta charset="utf-8">
<style>body{margin:0}#host{position:relative;margin:0 0 0 ${op.izquierda == null ? 160 : op.izquierda}px;width:420px;height:120px;border:1px solid #ccc}
#barra{display:flex;align-items:center;height:52px;padding:0 16px}</style>
<script src="/static/glosin.js"></script><script src="/static/dany3d.js"></script></head>
<body><div style="height:${op.arriba == null ? 170 : op.arriba}px"></div>${op.saludo ? '<h1 style="margin:0;text-align:center;font:600 34px Georgia,serif">Buenas tardes, Yesid</h1>' : ''}<div id="host"></div><div id="barra"></div>
<script>Glosin.montar(document.getElementById('${op.modo === 'barra' ? 'barra' : 'host'}'), { modo: '${op.modo || 'caja'}' });</script></body></html>`;

async function abrir(nav, op) {
  const ctx = await nav.newContext({ viewport: { width: op.ancho || 1000, height: 420 }, deviceScaleFactor: op.escala || 1, reducedMotion: op.quieto ? 'reduce' : 'no-preference' });
  const page = await ctx.newPage();
  const pedidos = [];
  page.on('pageerror', (e) => salida.errores.push(op.nombre + ': ' + String(e.message)));
  page.on('console', (m) => { if (m.type() === 'error') salida.errores.push(op.nombre + ' (consola): ' + m.text()); });
  if (op.permiso !== false) await page.addInitScript(() => { window.DANY3D_ACEPTAR_SIN_TARJETA_DE_VIDEO = true; });
  await page.route('http://motor.prueba/**', (route) => {
    const u = new URL(route.request().url());
    pedidos.push(u.pathname);
    if (u.pathname === '/') return route.fulfill({ body: PAGINA(op), contentType: 'text/html; charset=utf-8' });
    const archivo = path.join(STATIC, u.pathname.replace(/^\/static\//, ''));
    if (!u.pathname.startsWith('/static/') || !fs.existsSync(archivo)) return route.fulfill({ status: 404, body: '' });
    return route.fulfill({ body: fs.readFileSync(archivo), contentType: archivo.endsWith('.js') ? 'text/javascript' : 'application/octet-stream' });
  });
  await page.goto('http://motor.prueba/');
  // Donde el 3D no debe ni intentarse (fuera de Navidad, pantalla angosta), no hay a qué esperar.
  if (op.espera === false) await page.waitForTimeout(800);
  else await page.waitForFunction(() => window.Dany3D && (Dany3D.activo() || Dany3D.motivo()), null, { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(300);
  return { ctx, page, pedidos };
}
const queSeVe = (page) => page.evaluate(() => {
  const g = document.getElementById('glosin');
  const medir = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return { w: Math.round(r.width), h: Math.round(r.height), visible: getComputedStyle(el).display !== 'none' }; };
  return { activo: Dany3D.activo(), motivo: Dany3D.motivo(), cuadros: Dany3D.cuadros(), adornos: Dany3D.adornos(),
    plano: medir(g.querySelector('.gl-boton svg')), lienzo: medir(g.querySelector('.gl-boton canvas.gl-3d')) };
});
// Cuánto del cuadro está pintado y la fila más baja del muñeco (opaca, sin la sombra).
const foto = (page) => page.evaluate(() => new Promise((ok) => {
  const url = Dany3D.foto();
  if (!url) return ok({ pintado: 0, base: -1 });
  const img = new Image();
  img.onload = () => {
    const c = document.createElement('canvas'); c.width = img.width; c.height = img.height;
    const x = c.getContext('2d'); x.drawImage(img, 0, 0);
    const d = x.getImageData(0, 0, c.width, c.height).data;
    let n = 0, base = -1;
    const nieve = [];
    for (let i = 3; i < d.length; i += 4) {
      if (d[i] > 0) n++;
      if (d[i] > 200) base = Math.max(base, Math.floor((i - 3) / 4 / c.width));
      // La nieve: lo opaco y sin color de la mitad de abajo (las bolas del cuerpo).
      const r = d[i - 3], g = d[i - 2], b = d[i - 1];
      if (d[i] > 250 && (i - 3) / 4 / c.width > c.height * 0.55 && Math.max(r, g, b) - Math.min(r, g, b) < 30 && r + g + b > 240) nieve.push(r + g + b);
    }
    nieve.sort((p, q) => p - q);
    ok({ pintado: n / (c.width * c.height), base, nieve: nieve.length ? Math.round(nieve[Math.floor(nieve.length / 2)] / 3) : 0 });
  };
  img.src = url;
}));
const cosas3D = (pedidos) => pedidos.filter((p) => /three\.module|\.glb$/.test(p));
// Como lo piden las pantallas del motor (así el saludo de entrada no lo pisa al terminar).
const ponerEstado = (page, e) => page.evaluate((x) => Glosin.estado(x), e);

(async () => {
  let nav;
  // Siempre el 3D por software (SwiftShader), tenga o no tarjeta de video el equipo que
  // corre la prueba: así da lo mismo en el contenedor y en el PC de cartera.
  const SOFTWARE = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
  try { nav = await chromium.launch({ args: SOFTWARE }); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  try {
    // A. En la caja, en Navidad.
    {
      const { ctx, page, pedidos } = await abrir(nav, { nombre: 'caja' });
      const a = { al_entrar: await queSeVe(page), foto: await foto(page), estados: {} };
      for (const e of ['reposo', 'saluda', 'pensando', 'celebra', 'preocupada', 'duerme']) {
        await ponerEstado(page, e);
        await page.waitForTimeout(600);
        a.estados[e] = (await queSeVe(page)).adornos;
      }
      await ponerEstado(page, 'reposo');
      // Se para cuando D.A.N.Y se esconde, y sigue cuando vuelve.
      await page.evaluate(() => Glosin.esconder());
      await page.waitForTimeout(400);
      const c0 = (await queSeVe(page)).cuadros;
      await page.waitForTimeout(1200);
      a.escondido = { cuadros_mientras: (await queSeVe(page)).cuadros - c0 };
      await page.evaluate(() => Glosin.mostrar());
      await page.waitForTimeout(400);
      const c1 = (await queSeVe(page)).cuadros;
      await page.waitForTimeout(2000);
      a.de_vuelta = { cuadros_en_2s: (await queSeVe(page)).cuadros - c1, ...(await queSeVe(page)) };
      // Si el tema deja de ser Navidad, vuelve el plano; y al revés.
      await page.evaluate(() => document.documentElement.removeAttribute('data-skin'));
      await page.waitForTimeout(300);
      a.sin_navidad = await queSeVe(page);
      await page.evaluate(() => document.documentElement.setAttribute('data-skin', 'navidad'));
      await page.waitForTimeout(500);
      a.otra_vez_navidad = await queSeVe(page);
      a.pedidos_3d = cosas3D(pedidos).length;
      salida.caja = a;
      await ctx.close();
    }
    // A2. El salto de celebrar, con dos puntos por pixel para verlo con detalle: la fila
    // de abajo del muñeco no se mueve en reposo y sube al celebrar.
    {
      const { ctx, page } = await abrir(nav, { nombre: 'salto', escala: 2 });
      const bases = {};
      for (const e of ['reposo', 'celebra']) {
        await ponerEstado(page, e);
        await page.waitForTimeout(400);
        bases[e] = [];
        for (let i = 0; i < 14; i++) { bases[e].push((await foto(page)).base); await page.waitForTimeout(110); }
      }
      salida.bases = bases;
      await ctx.close();
    }
    // A3. Sin sitio encima de la caja: con 130 de alto, la caja baja lo justo (poco
    // espacio a la izquierda) o D.A.N.Y se sienta al lado (con espacio); siempre entero.
    for (const [nombre, izquierda] of [['sin_sitio_baja', 100], ['sin_sitio_al_lado', 220]]) {
      const { ctx, page } = await abrir(nav, { nombre, arriba: 20, izquierda });
      await page.waitForTimeout(400);
      salida[nombre] = await page.evaluate(() => {
        const g = document.getElementById('glosin'), r = g.getBoundingClientRect();
        return { activo: Dany3D.activo(), al_lado: g.classList.contains('gl-al-lado'),
          margen: document.getElementById('host').style.marginTop || '0',
          entero: r.top >= 0 && r.left >= 0, alto: Math.round(r.height) };
      });
      await ctx.close();
    }
    // A4. Que no tape lo que está pintado encima de la caja (captura de Yesid del 02-12,
    // 3:21 p. m.: tapaba el aviso «Borrador no enviado»). El saludo va centrado, a todo
    // lo ancho: su blanco no cuenta y el muñeco sigue encima.
    {
      const { ctx, page } = await abrir(nav, { nombre: 'encima_de_la_caja', saludo: true });
      const donde = () => page.evaluate(() => {
        const g = document.getElementById('glosin'), c = g.querySelector('canvas.gl-3d').getBoundingClientRect();
        const a = document.getElementById('aviso');
        let tapa = 0;
        if (a) {
          const r = a.getBoundingClientRect();
          const w = Math.min(c.right, r.right) - Math.max(c.left, r.left), h = Math.min(c.bottom, r.bottom) - Math.max(c.top, r.top);
          tapa = w > 0 && h > 0 ? Math.round(w * h) : 0;
        }
        return { activo: Dany3D.activo(), al_lado: g.classList.contains('gl-al-lado'), tapa, margen: document.getElementById('host').style.marginTop || '0' };
      });
      const e = { con_saludo: await donde() };
      // Llega el aviso del borrador justo encima de la caja, como en «Analizar».
      await page.evaluate(() => document.getElementById('host').insertAdjacentHTML('beforebegin',
        '<div id="aviso" style="background:rgba(2,132,199,.06);border-left:3px solid #0891b2;padding:12px 16px;margin:0 0 12px 160px;width:390px">' +
        '<b>Borrador no enviado</b><div>Hay un dictamen en progreso de hace 2 min. ¿Quiere restaurarlo?</div></div>'));
      await page.waitForTimeout(400);
      e.con_aviso = await donde();
      await page.evaluate(() => document.getElementById('aviso').remove());
      await page.waitForTimeout(400);
      e.sin_aviso = await donde();
      salida.encima_de_la_caja = e;
      await ctx.close();
    }
    // B. En la barra de arriba.
    {
      const { ctx, page } = await abrir(nav, { nombre: 'barra', modo: 'barra' });
      salida.barra = { ...(await queSeVe(page)), foto: await foto(page) };
      await ctx.close();
    }
    // C. Un equipo sin tarjeta de video (sin el permiso de las pruebas).
    {
      const { ctx, page, pedidos } = await abrir(nav, { nombre: 'sin tarjeta', permiso: false });
      salida.sin_tarjeta = { ...(await queSeVe(page)), pedidos_3d: cosas3D(pedidos) };
      await ctx.close();
    }
    // D. Fuera de Navidad.
    {
      const { ctx, page, pedidos } = await abrir(nav, { nombre: 'sin navidad', navidad: false, espera: false });
      salida.fuera_de_navidad = { ...(await queSeVe(page)), pedidos_3d: cosas3D(pedidos) };
      await ctx.close();
    }
    // E. Con menos movimiento: quieto, un cuadro cuando cambia algo.
    {
      const { ctx, page } = await abrir(nav, { nombre: 'quieto', quieto: true });
      await ponerEstado(page, 'reposo');
      await page.waitForTimeout(300);
      const c0 = (await queSeVe(page)).cuadros;
      await page.waitForTimeout(1500);
      const c1 = (await queSeVe(page)).cuadros;
      await ponerEstado(page, 'pensando');
      await page.waitForTimeout(300);
      const despues = await queSeVe(page);
      salida.quieto = { activo: despues.activo, cuadros_quieto: c1 - c0, cuadros_al_cambiar: despues.cuadros - c1, adornos: despues.adornos };
      await ctx.close();
    }
    // F. Pantalla angosta: la caja no se ve y no se baja nada.
    {
      const { ctx, page, pedidos } = await abrir(nav, { nombre: 'angosta', ancho: 700, espera: false });
      salida.angosta = { ...(await queSeVe(page)), pedidos_3d: cosas3D(pedidos) };
      await ctx.close();
    }
  } finally {
    await nav.close();
  }
  // G. Un navegador sin WebGL.
  const sin = await chromium.launch({ args: ['--disable-3d-apis'] });
  try {
    const { ctx, page, pedidos } = await abrir(sin, { nombre: 'sin webgl' });
    salida.sin_webgl = { ...(await queSeVe(page)), pedidos_3d: cosas3D(pedidos) };
    await ctx.close();
  } finally {
    await sin.close();
  }
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify({ fallo: String((e && e.stack) || e) })); });
"""


@pytest.fixture(scope="module")
def salida(tmp_path_factory):
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    guion = tmp_path_factory.mktemp("dany3d") / "dany3d.js"
    guion.write_text(_GUION, encoding="utf-8")
    entorno = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "COV_"))}
    r = subprocess.run(
        ["node", str(guion), str(STATIC)],
        env={**entorno, "NODE_PATH": modulos},
        capture_output=True,
        text=True,
        timeout=600,
        encoding="utf-8",
    )
    lineas = [x for x in r.stdout.strip().splitlines() if x.startswith("{")]
    assert lineas, (r.stdout[-800:], r.stderr[-800:])
    s = json.loads(lineas[-1])
    if s.get("sin"):
        pytest.skip(f"sin {s['sin']} en este equipo")
    assert "fallo" not in s, s.get("fallo")
    return s


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == []


def test_en_la_caja_sale_el_muneco_3d_en_lugar_del_plano(salida):
    a = salida["caja"]["al_entrar"]
    assert a["activo"], a["motivo"]
    assert a["plano"]["visible"] is False
    assert a["lienzo"] == {"w": 130, "h": 130, "visible": True}
    # El muñeco ocupa buena parte del cuadro (el resto es transparente).
    assert salida["caja"]["foto"]["pintado"] > 0.15


def test_la_nieve_se_ve_blanca(salida):
    """Metálica salía en 156 de 255 (gris); mate sale en 200, como la imagen de Yesid."""
    assert salida["caja"]["foto"]["nieve"] >= 185, salida["caja"]["foto"]


def test_sin_sitio_encima_la_caja_baja_o_se_sienta_al_lado_y_queda_entero(salida):
    baja, lado = salida["sin_sitio_baja"], salida["sin_sitio_al_lado"]
    assert baja["activo"] and lado["activo"]
    assert baja["al_lado"] is False and baja["margen"] == "108px" and baja["entero"], baja
    assert lado["al_lado"] is True and lado["entero"], lado


def test_no_tapa_lo_que_esta_pintado_encima_de_la_caja(salida):
    """Captura de Yesid del 02-12-2026 (3:21 p. m.): el muñeco de 130 le tapaba la letra al
    aviso «Borrador no enviado». Con el aviso se sienta al lado; sin él vuelve encima. El
    blanco del saludo, que va centrado a todo lo ancho, no cuenta."""
    e = salida["encima_de_la_caja"]
    assert e["con_saludo"]["activo"], e
    assert e["con_saludo"]["al_lado"] is False and e["con_saludo"]["margen"] == "0", e
    assert e["con_aviso"]["al_lado"] is True and e["con_aviso"]["tapa"] == 0, e
    assert e["sin_aviso"]["al_lado"] is False and e["sin_aviso"]["margen"] == "0", e


def test_en_la_barra_tambien_y_del_tamano_del_plano(salida):
    b = salida["barra"]
    assert b["activo"], b["motivo"]
    assert b["plano"]["visible"] is False
    assert b["lienzo"] == {"w": 31, "h": 40, "visible": True}
    assert b["foto"]["pintado"] > 0.15


def test_cada_estado_trae_sus_adornos(salida):
    assert salida["caja"]["estados"] == {
        "reposo": [],
        "saluda": [],
        "pensando": ["puntos"],
        "celebra": ["chispas"],
        "preocupada": ["gota"],
        "duerme": ["zetas"],
    }


def test_al_celebrar_salta(salida):
    reposo, celebra = salida["bases"]["reposo"], salida["bases"]["celebra"]
    assert max(reposo) - min(reposo) <= 2, reposo
    assert max(celebra) - min(celebra) >= 4, celebra


def test_se_para_cuando_se_esconde_y_sigue_al_volver(salida):
    assert salida["caja"]["escondido"]["cuadros_mientras"] == 0
    vuelta = salida["caja"]["de_vuelta"]
    assert vuelta["activo"] and vuelta["cuadros_en_2s"] > 0
    # Sin tarjeta de video dibuja 4 por segundo como mucho.
    assert vuelta["cuadros_en_2s"] <= 2 * 4 + 3


def test_fuera_de_navidad_vuelve_el_plano_y_en_navidad_el_3d(salida):
    assert salida["caja"]["sin_navidad"]["activo"] is False
    assert salida["caja"]["sin_navidad"]["plano"]["visible"] is True
    assert salida["caja"]["otra_vez_navidad"]["activo"] is True
    # Three.js y el muñeco se bajaron una sola vez.
    assert salida["caja"]["pedidos_3d"] == 2


def test_sin_tarjeta_de_video_queda_el_plano_y_no_se_baja_nada(salida):
    s = salida["sin_tarjeta"]
    assert s["activo"] is False and s["plano"]["visible"] is True
    assert "lo dibujaría el procesador" in s["motivo"]
    assert s["pedidos_3d"] == []


def test_sin_webgl_queda_el_plano_y_no_se_baja_nada(salida):
    s = salida["sin_webgl"]
    assert s["activo"] is False and s["plano"]["visible"] is True
    assert "aceleración de video" in s["motivo"]
    assert s["pedidos_3d"] == []


def test_fuera_de_navidad_no_se_baja_nada(salida):
    s = salida["fuera_de_navidad"]
    assert s["activo"] is False and s["plano"]["visible"] is True and s["motivo"] == ""
    assert s["pedidos_3d"] == []


def test_con_menos_movimiento_se_queda_quieto(salida):
    q = salida["quieto"]
    assert q["activo"]
    assert q["cuadros_quieto"] == 0
    assert q["cuadros_al_cambiar"] >= 1 and q["adornos"] == ["puntos"]


def test_en_pantalla_angosta_no_se_baja_nada(salida):
    s = salida["angosta"]
    assert s["activo"] is False and s["pedidos_3d"] == []
