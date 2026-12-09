"""El cuadro «Revisar el FUR y el FUR de servicios» del Validador ADRES (09-12-2026).

Yesid, 09-12-2026: «si hagalo porque no encontre esa pantalla de prevalidador». Se
prueba por el texto (la pantalla llama a la ruta del motor, sube los dos archivos con los
nombres que la ruta espera, y el aviso del validador de FURIPS nombra el cuadro como se
llama de verdad) y en un navegador de verdad, con el motor de prueba contestando: sin
mentirle la respuesta, para que lo que se pinta sea lo que el motor dice.

Las facturas y los documentos son inventados. El de servicios lo arma el robot del FUR de
servicios (`tools/adres/generar_fur_servicios.py`), igual que en el PC de cartera.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from openpyxl import Workbook
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador, motor_de_prueba  # noqa: F401
from test_lo_que_salio_en_la_prueba_de_validadores import _COMUN

from app.services import prevalidador_fur as pf

RAIZ = Path(__file__).resolve().parents[2]
PANTALLA = (RAIZ / "static" / "v2" / "v2-validadores.js").read_text(encoding="utf-8")
RUTA = (RAIZ / "app" / "api" / "routers" / "validador_adres.py").read_text(encoding="utf-8")
SERVICIO = (RAIZ / "app" / "services" / "validador_adres_service.py").read_text(encoding="utf-8")
TITULO = "Revisar el FUR y el FUR de servicios"


def test_el_cuadro_esta_en_la_pestana_del_adres():
    assert f"<h2>{TITULO} (Excel)</h2>" in PANTALLA
    for pieza in ('id="vf-fur"', 'id="vf-ser"', 'id="vf-revisar"', 'id="vf-resultado"'):
        assert pieza in PANTALLA, pieza


def test_sube_lo_que_la_ruta_espera():
    assert "api('/validador-adres/fur'" in PANTALLA
    assert "fd.append('fur'" in PANTALLA and "fd.append('ser'" in PANTALLA
    assert '@router.post("/fur"' in RUTA
    assert re.search(r"fur: Optional\[UploadFile\] = File\(None\)", RUTA)
    assert re.search(r"ser: Optional\[UploadFile\] = File\(None\)", RUTA)


def test_los_avisos_nombran_el_cuadro_como_se_llama():
    """Los dos avisos del validador de FURIPS (el Excel que llega allá) mandan al cuadro
    por su nombre: si el cuadro cambia de nombre, esta prueba lo dice."""
    for codigo in (RUTA, SERVICIO):
        unido = re.sub(r'"\s*\n\s*"', "", codigo)  # las cadenas partidas en dos renglones
        assert f"«{TITULO}»" in unido


def test_mientras_revisa_la_pagina_no_se_recarga():
    assert "if (fur.corriendo) return 'la revisión del FUR';" in PANTALLA


# ── En el navegador, con el motor de prueba ─────────────────────────────
FACTURA = "HUS999001"  # inventada: no está en el servidor de facturación
NIT = "900006037"

_GUION_FUR = (
    _COMUN
    + r"""
const [FUR, SER, MALO, ROTO] = process.argv.slice(4);
const pedidos = [];
(async () => {
  const nav = await chromium.launch();
  const s = await sesion();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 1000 } });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  page.on('request', (r) => { if (new URL(r.url()).pathname === '/validador-adres/fur') pedidos.push(r.method()); });
  await entrar(page, s, 'AUDITOR', '#/validador-adres');
  await page.waitForSelector('#vf-revisar', { timeout: 60000 });
  const quieto = () => page.waitForFunction(() => { const c = document.querySelector('#vf-resultado'); return c && c.innerText.trim() && !c.querySelector('.v2-estado-cargando'); }, null, { timeout: 60000 });
  const leer = async () => ({
    dice: await texto(page, '#vf-resultado p'),
    titulos: await page.$$eval('#vf-resultado h3', (xs) => xs.map((x) => x.innerText.trim())),
    filas: await page.$$eval('#vf-resultado tbody tr', (xs) => xs.map((x) => x.innerText.replace(/\s+/g, ' ').trim())),
    listas: await page.$$eval('#vf-resultado .vd-revision ul', (xs) => xs.map((x) => x.children.length)),
    error: await texto(page, '#vf-resultado .vd-error'),
    boton: await page.$eval('#vf-revisar', (b) => b.disabled),
  });

  // Sin archivos: lo dice y no le pide nada al motor.
  await page.click('#vf-revisar');
  await dormir(300);
  salida.sinArchivos = { avisos: await page.$$eval('.v2-aviso', (xs) => xs.map((x) => x.innerText.replace(/\s+/g, ' ').trim())), pedidos: pedidos.length };

  // Los dos, bien hechos: contesta el motor de verdad.
  await page.setInputFiles('#vf-fur', FUR);
  await page.setInputFiles('#vf-ser', SER);
  await page.click('#vf-revisar');
  await quieto();
  salida.bien = await leer();

  // Se va a la otra pestaña y vuelve: el resultado sigue ahí.
  await page.evaluate(() => { location.hash = '#/validador'; });
  await page.waitForSelector('#vr-archivo', { timeout: 30000 });
  await page.evaluate(() => { location.hash = '#/validador-adres'; });
  await page.waitForSelector('#vf-resultado', { timeout: 30000 });
  await dormir(300);
  salida.alVolver = await leer();

  // El de servicios con un código SOAT que no es el de la tabla oficial.
  await page.setInputFiles('#vf-ser', MALO);
  await page.click('#vf-revisar');
  await quieto();
  salida.malo = await leer();

  // Un archivo que no es un Excel de verdad: el porqué, sin caerse la pantalla.
  await page.setInputFiles('#vf-ser', ROTO);
  await page.click('#vf-revisar');
  await quieto();
  salida.roto = await leer();
  salida.pedidos = pedidos;
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.log(JSON.stringify({ fallo: String(e && e.stack || e) })); process.exit(0); });
"""
)


def _robot():
    sys.path.insert(0, str(RAIZ / "tools" / "adres"))
    import generar_fur_servicios as gfs

    return gfs


def _los_archivos(carpeta: Path) -> list[str]:
    """El FUR (una fila, todo en texto, como la plantilla), el de servicios que arma el
    robot (20 terapias), el mismo con el SOAT cambiado y un .xlsx que no es un Excel."""
    carpeta.mkdir(parents=True, exist_ok=True)
    libro = Workbook()
    hoja = libro.active
    hoja.title = pf.HOJA_FUR
    hoja.append(list(pf.TITULOS_FUR))
    fila = dict.fromkeys(pf.TITULOS_FUR)
    fila.update(
        NIT_PRESTADOR=NIT,
        NUM_FACTURA=FACTURA,
        Tipo_documento_identidad_victima="CC",
        Numero_documento_identidad_victima="1000000001",
        Primer_nombre_victima="NOMBRE",
        Primer_apellido_victima="DE PRUEBA",
        Fecha_de_ocurrencia_evento="2026-07-08",
    )
    hoja.append([fila[t] for t in pf.TITULOS_FUR])
    fur = carpeta / f"{FACTURA}_FUR.xlsx"
    libro.save(fur)

    gfs = _robot()
    linea = {
        "num_factura": FACTURA,
        "nit_prestador": NIT,
        "tipo_rips": "procedimientos",
        "tipo_servicio_fur": "2",
        "cod_servicio": "29112",
        "cups": "931001",
        "descripcion": "TERAPIA FÍSICA INTEGRAL",
        "cantidad": "1",
        "vr_unitario": "35100",
        "vr_total": "35100",
    }
    ser = carpeta / f"{FACTURA}_FURSERVICIOS.xlsx"
    gfs.escribir_excel([gfs.fila_desde_linea(linea)] * 20, ser)
    malo = carpeta / f"{FACTURA}_FURSERVICIOS_MALO.xlsx"
    gfs.escribir_excel([gfs.fila_desde_linea({**linea, "cod_servicio": "39145"})] * 20, malo)
    roto = carpeta / "roto.xlsx"
    roto.write_bytes(b"esto no es un Excel")
    return [str(fur), str(ser), str(malo), str(roto)]


def test_en_el_navegador_el_cuadro_revisa_con_el_motor_de_verdad(motor_de_prueba):  # noqa: F811
    archivos = _los_archivos(Path(motor_de_prueba["carpeta"]) / "fur")
    s = _guion_en_el_navegador(motor_de_prueba, _GUION_FUR, "revisar_fur.js", *archivos)
    assert s["errores"] == []
    # Sin archivos no se le pide nada al motor.
    assert s["sinArchivos"] == {
        "avisos": ["Escoja el FUR, el FUR de servicios o los dos. ✕"],
        "pedidos": 0,
    }

    bien = s["bien"]
    assert re.fullmatch(
        r"Sin reparos en lo que se pudo revisar Factura HUS999001 · 20 servicios · "
        r"\$ ?702\.000 \(\d\d:\d\d\)",
        bien["dice"],
    ), bien["dice"]
    assert bien["titulos"] == [] and bien["filas"] == [] and bien["error"] == "(no está)"
    # Lo que se revisó y lo que no, siempre a la vista.
    assert len(bien["listas"]) == 2 and all(n > 0 for n in bien["listas"]), bien["listas"]
    assert bien["boton"] is False
    # Al volver de la otra pestaña, sigue ahí.
    assert s["alVolver"] == bien

    malo = s["malo"]
    assert malo["dice"].startswith("Con errores: corríjalos antes de subirlo"), malo["dice"]
    assert malo["titulos"] == ["El FUR de servicios"]
    assert malo["filas"] == [
        "Codigo_del_servicio (filas 2 a 21) Dice 39145; para el CUPS 931001 la tabla oficial "
        "CUPS→SOAT da 29112 (AD-30). Ponga 29112."
    ], malo["filas"]

    roto = s["roto"]
    assert roto["error"].startswith("«roto.xlsx» no se pudo abrir como Excel (.xlsx)"), roto
    assert roto["titulos"] == [] and roto["boton"] is False
    # Tres revisiones, cada una un solo pedido.
    assert s["pedidos"] == ["POST", "POST", "POST"]
