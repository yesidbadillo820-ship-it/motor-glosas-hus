"""La página no junta el HTML de una versión con el JavaScript de otra (30-10-2026).

El día que se fusionó la página única (PR #1044), Yesid entró y la página se
le quedó en «Cargando…», con medio menú, hasta que le dio F5. El navegador
juntó el HTML de una versión con el JavaScript de la otra: el JavaScript buscó
un botón que ese HTML no tenía y lo que seguía no corrió. Con un ingreso
limpio, en un navegador nuevo, la misma versión abría bien.

Tres arreglos, y aquí se prueba cada uno por el texto y por el motor:
1. Las páginas salen con la huella de cada .css y .js en su dirección
   (`app/core/estaticos.py`): una página nueva pide direcciones nuevas, que no
   están guardadas en ningún lado.
2. Al abrir, cada paso va por su lado (`abrirLaAplicacion` en
   `static/v2/v2-base.js`): uno que falle no se lleva a los demás.
3. Si un JavaScript no llega (el motor reiniciándose), la página lo dice y se
   recarga sola (`static/v2.html`).

En un navegador de verdad lo prueba `tests/test_frontend/test_una_sola_pagina.py`
(«no se queda en cargando»).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core import estaticos

RAIZ = Path(__file__).resolve().parents[2]
STATIC = RAIZ / "static"
V2_HTML = (STATIC / "v2.html").read_text(encoding="utf-8")
V2_BASE = (STATIC / "v2" / "v2-base.js").read_text(encoding="utf-8")
SW = (STATIC / "sw.js").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def cliente():
    from app.main import app

    with TestClient(app) as c:
        yield c


# ── 1. La huella ─────────────────────────────────────────────────────────


def test_la_huella_va_en_el_codigo_y_no_en_lo_demas():
    html = (
        '<script src="/static/v2/v2-base.js"></script>'
        '<link rel="stylesheet" href="/static/sinac-ds.css"/>'
        '<img src="/static/sinac-logo.png">'
        '<script src="/static/no-existe.js"></script>'
        "<script src='/static/version-nueva.js'></script>"
        '<script src="https://cdn.example/x.js"></script>'
    )
    salida = estaticos.con_huellas(html)
    assert re.search(r'src="/static/v2/v2-base\.js\?v=[0-9a-f]{10}"', salida)
    assert re.search(r'href="/static/sinac-ds\.css\?v=[0-9a-f]{10}"', salida)
    assert re.search(r"src='/static/version-nueva\.js\?v=[0-9a-f]{10}'", salida)
    # Las imágenes cambian poco; lo que no está ni lo de afuera se deja igual.
    assert '<img src="/static/sinac-logo.png">' in salida
    assert '<script src="/static/no-existe.js"></script>' in salida
    assert '<script src="https://cdn.example/x.js"></script>' in salida


def test_la_huella_cambia_solo_si_cambia_el_archivo(tmp_path, monkeypatch):
    monkeypatch.setattr(estaticos, "CARPETA", tmp_path)
    archivo = tmp_path / "a.js"
    archivo.write_text("uno", encoding="utf-8")
    antes = estaticos.huella("/static/a.js")
    assert antes == estaticos.huella("/static/a.js")
    archivo.write_text("dos", encoding="utf-8")
    despues = estaticos.huella("/static/a.js")
    assert despues and despues != antes
    # Mismo contenido, misma huella: un despliegue que no lo tocó no obliga
    # a bajarlo otra vez.
    archivo.write_text("uno", encoding="utf-8")
    assert estaticos.huella("/static/a.js") == antes


def test_la_huella_no_sale_de_la_carpeta(tmp_path, monkeypatch):
    monkeypatch.setattr(estaticos, "CARPETA", tmp_path / "static")
    (tmp_path / "secreto.js").write_text("x", encoding="utf-8")
    assert estaticos.huella("/static/../secreto.js") is None


@pytest.mark.parametrize(
    "ruta",
    ["/", "/v2", "/clasica?embebida=1", "/importar-recepcion?embebida=1", "/preauditoria"],
)
def test_cada_pagina_sale_con_las_huellas_y_sin_cache(cliente, ruta):
    r = cliente.get(ruta)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert "no-store" in r.headers["cache-control"]
    sin = re.findall(r"""(?:src|href)=["'](/static/[^"'?]+\.(?:js|css))["']""", r.text)
    assert not sin, f"{ruta}: sin huella {sin}"
    assert re.search(r"/static/[\w/.-]+\.js\?v=[0-9a-f]{10}", r.text)


def test_la_direccion_con_huella_trae_el_archivo_y_se_pregunta(cliente):
    html = cliente.get("/").text
    url = re.search(r'src="(/static/v2/v2-base\.js\?v=[0-9a-f]{10})"', html).group(1)
    r = cliente.get(url)
    assert r.status_code == 200
    assert "V2.arrancar = function" in r.text
    assert r.headers["cache-control"] == "no-cache"


# ── 2. Al abrir, cada paso por su lado ──────────────────────────────────


def _abrir() -> str:
    bloque = V2_BASE[V2_BASE.index("function abrirLaAplicacion() {") :]
    return bloque[: bloque.index("\n  }\n")]


def test_al_abrir_un_paso_que_falle_no_se_lleva_a_los_demas():
    abrir = _abrir()
    for paso in (
        # 09-11-2026 (PN-26): el menú por etapas, en lugar de «Más herramientas».
        "paso('menú', pintarMenu);",
        "paso('entidades', llenarEntidades);",
        "paso('pantalla', mostrarLaDeLaDireccion);",
    ):
        assert paso in abrir, paso
    # Ningún getElementById(…).algo suelto: si el elemento no está, no se para.
    sueltos = re.findall(r"getElementById\('[\w-]+'\)\.\w+", abrir)
    assert sueltos == [
        "getElementById('login-screen').classList",
        "getElementById('app').classList",
    ], sueltos
    ingreso = abrir[abrir.index("paso('ingreso'") :][:250]
    assert "getElementById('login-screen')" in ingreso and "getElementById('app')" in ingreso
    # El menú no depende de ningún botón escrito en el HTML: si no encuentra su
    # lugar, no pinta, y lo demás sigue.
    pintar = V2_BASE[V2_BASE.index("function pintarMenu() {") :][:300]
    assert "if (!nav) return;" in pintar


# ── 3. Si un JavaScript no llega ─────────────────────────────────────────


def test_si_un_javascript_no_llega_la_pagina_lo_dice_y_se_recarga():
    antes = V2_HTML[: V2_HTML.index('<script src="/static/sinac-ux.js"></script>')]
    assert "window.V2_NO_LLEGARON = [];" in antes
    assert "t.tagName === 'SCRIPT' && t.src" in antes
    final = V2_HTML[V2_HTML.rindex("<script>") :]
    assert "if (window.V2 && V2.arrancar && !window.V2_NO_LLEGARON.length) {" in final
    assert "El motor se está actualizando" in final
    # Espera cada vez más, porque el motor puede tardar en volver, y después
    # de cinco intentos pide F5: sin recargas en bucle.
    assert "var ESPERAS = [5, 10, 20, 30, 60];" in final
    assert "var agotado = intento.n >= ESPERAS.length;" in final
    assert "setTimeout(function () { location.reload(); }, espera * 1000);" in final
    # Cuando por fin carga completa, la cuenta vuelve a empezar.
    assert "sessionStorage.removeItem('v2_recarga_incompleta')" in final


def test_el_service_worker_cambia_de_nombre_y_no_acumula_huellas():
    assert "const CACHE = 'hus-glosas-v15';" in SW
    bloque = SW[SW.index("LA CABECERA AZUL") :]
    assert "u.pathname === url.pathname && u.search !== url.search" in bloque
