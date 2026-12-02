"""Estado de las reclamaciones en el SIA de la ADRES → un Excel.

QUÉ HACE. Recorre todas las páginas de «Consulte el estado de su
reclamación» del portal SIA de la ADRES
(https://sia.adres.gov.co/tramites/radicacion-reclamaciones-persona-juridica/portada)
y deja un Excel con tres hojas:

  - RECLAMACIONES: cada renglón de la consulta, con la página de donde salió.
  - ULTIMO_ESTADO: un renglón por factura, el más reciente.
  - RESUMEN: cuántas páginas y renglones se leyeron, si faltó alguna página
    y cuántas reclamaciones hay en cada estado.

No escribe nada en el portal: solo lee la tabla y pasa de página.

LA CONTRASEÑA Y EL CAPTCHA LOS PONE UNA PERSONA. El SIA tiene reCAPTCHA, que
no deja entrar a un navegador manejado por un robot. Por eso el bot no abre
su propio navegador: se engancha al Chrome del auditor, donde él ya inició
sesión (el mismo arreglo del robot de Mutual Ser, `radicador_comun`).

CÓMO SE USA (en el PC del HUS, sesión normal, sin administrador):

  1. Doble clic en `tools\\ABRIR_CHROME_ADRES.cmd`. Abre Chrome en el SIA,
     listo para que el bot se enganche (puerto 9222).
  2. En ese Chrome: iniciar sesión (contraseña y captcha) y abrir
     «Consulte el estado de su reclamación».
  3. En el motor: Centro de Automatización → «Estado de las reclamaciones
     (SIA ADRES)» → Ejecutar. O a mano:
         py tools\\estado_reclamaciones_adres.py
     Para un piloto: --max-paginas 2.

SI SE CORTA (se cayó la sesión, se cerró la ventana): se vuelve a correr y
sigue desde la página donde quedó; el avance se guarda página por página en
la carpeta de salida (`avance_estado_adres.json`). Si la sesión se cae a
mitad del recorrido, el bot espera a que el auditor vuelva a entrar.

PLAN B, sin instalar nada: `tools\\estado_reclamaciones_adres.js` se pega en
la consola de Chrome (F12) y descarga un CSV (ver el encabezado de ese
archivo).

Historia: el 05-10-2026 se entregó por chat un bot igual, que no se guardó en
el repositorio y se perdió. Este lo reemplaza y vive en el repo.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

TOOLS = Path(__file__).resolve().parent
JS = TOOLS / "estado_reclamaciones_adres.js"
PORTADA = "https://sia.adres.gov.co/tramites/radicacion-reclamaciones-persona-juridica/portada"
MARCA_URL = "sia.adres.gov.co"
ARCHIVO_AVANCE = "avance_estado_adres.json"
CDP_POR_DEFECTO = "http://127.0.0.1:9222"

# Cuánto se espera a que una página nueva cargue antes de volver a pulsar
# «siguiente». Es largo a propósito: una página del SIA llegó a tardar 35 s,
# y pulsar dos veces sin querer se salta una página.
SEGUNDOS_ANTES_DE_REPETIR_CLIC = 45


def decir(mensaje: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {mensaje}", flush=True)


def borrar_avance(ruta: Path) -> None:
    """Completo: la próxima vez se empieza de cero. Si no se deja borrar, se dice,
    porque otra corrida del mismo día seguiría desde este avance (antes se callaba,
    28-11-2026)."""
    try:
        ruta.unlink(missing_ok=True)
    except OSError as e:
        decir(
            f"Ojo: no pude borrar {ruta.name} ({e}). Si lo vuelve a correr hoy, use "
            "--empezar-de-cero para que no siga desde este avance."
        )


# ─── El avance (para seguir donde quedó) ───────────────────────────────


class Avance:
    """Lo leído hasta ahora, página por página."""

    def __init__(self) -> None:
        self.encabezados: list[str] = []
        self.paginas: dict[int, list[list[str]]] = {}
        self.firmas: dict[int, str] = {}
        self.total_paginas: int | None = None
        self.total_registros: int | None = None
        self.iniciado: str = datetime.now().isoformat(timespec="seconds")
        self.url: str = ""

    def guardar(self, ruta: Path) -> None:
        datos = {
            "iniciado": self.iniciado,
            "url": self.url,
            "encabezados": self.encabezados,
            "total_paginas": self.total_paginas,
            "total_registros": self.total_registros,
            "paginas": {str(k): v for k, v in sorted(self.paginas.items())},
            "firmas": {str(k): v for k, v in self.firmas.items()},
        }
        tmp = ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, ruta)  # nunca queda un avance a medio escribir

    @classmethod
    def cargar(cls, ruta: Path) -> "Avance | None":
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        a = cls()
        a.iniciado = datos.get("iniciado", a.iniciado)
        a.url = datos.get("url", "")
        a.encabezados = list(datos.get("encabezados") or [])
        a.total_paginas = datos.get("total_paginas")
        a.total_registros = datos.get("total_registros")
        a.paginas = {int(k): v for k, v in (datos.get("paginas") or {}).items()}
        a.firmas = {int(k): v for k, v in (datos.get("firmas") or {}).items()}
        return a

    def pagina_de(self, firma: str | None) -> int | None:
        for numero, f in self.firmas.items():
            if f == firma:
                return numero
        return None

    def faltantes(self) -> list[int]:
        """Páginas que no se leyeron, entre la 1 y la última conocida."""
        ultima = self.total_paginas or (max(self.paginas) if self.paginas else 0)
        return [p for p in range(1, ultima + 1) if p not in self.paginas]


# ─── Del avance al Excel ───────────────────────────────────────────────


def _norm(texto: str) -> str:
    t = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", t).strip().lower()


def columna(encabezados: list[str], *claves: str, evitar: tuple[str, ...] = ()) -> int | None:
    """La primera columna cuyo encabezado tiene todas las claves."""
    for i, h in enumerate(encabezados):
        n = _norm(h)
        if all(c in n for c in claves) and not any(e in n for e in evitar):
            return i
    return None


def leer_fecha(texto: str) -> datetime | None:
    t = str(texto or "").strip()
    formatos = (
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y %I:%M:%S %p",
        "%d/%m/%Y %I:%M %p",
        "%d/%m/%Y",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%d-%m-%Y",
    )
    t = re.sub(r"\s*([ap])\.?\s*m\.?$", lambda m: f" {m.group(1).upper()}M", t, flags=re.I)
    for f in formatos:
        try:
            return datetime.strptime(t, f)
        except ValueError:
            continue  # adorno: se prueba el formato siguiente; si ninguno sirve, devuelve None
    return None


def consolidar(avance: Avance) -> tuple[list[list[str]], int]:
    """Todos los renglones en orden de página, sin repetidos.

    Si la ADRES registra radicaciones nuevas mientras el bot recorre, la lista
    se corre y un renglón puede salir en dos páginas seguidas: se cuenta una
    vez. Devuelve (renglones con su página al final, cuántos repetidos).
    """
    vistos: set[tuple[str, ...]] = set()
    filas: list[list[str]] = []
    repetidos = 0
    for pagina in sorted(avance.paginas):
        for fila in avance.paginas[pagina]:
            clave = tuple(fila)
            if clave in vistos:
                repetidos += 1
                continue
            vistos.add(clave)
            filas.append(list(fila) + [pagina])
    return filas, repetidos


def columnas_clave(encabezados: list[str]) -> dict[str, int | None]:
    # La fecha del estado si la hay; si no, la de radicación; si no, cualquiera.
    # (Con «or» se perdía la columna 0: para Python, 0 es «nada».)
    fecha = None
    for claves in (("fecha", "estado"), ("fecha", "actualiz"), ("fecha", "radic"), ("fecha",)):
        fecha = columna(encabezados, *claves)
        if fecha is not None:
            break
    return {
        "factura": columna(encabezados, "factura"),
        "estado": columna(encabezados, "estado", evitar=("fecha",)),
        "fecha": fecha,
    }


def ultimo_estado(encabezados: list[str], filas: list[list[str]]) -> list[list[str]]:
    """Un renglón por factura: el de fecha más reciente.

    Si dos tienen la misma fecha (o no hay fecha), gana el que salió primero
    en la consulta.
    """
    cols = columnas_clave(encabezados)
    if cols["factura"] is None:
        return []
    mejor: dict[str, tuple[datetime, int, list[str]]] = {}
    for orden, fila in enumerate(filas):
        factura = fila[cols["factura"]].strip() if cols["factura"] < len(fila) else ""
        if not factura:
            continue
        fecha = None
        if cols["fecha"] is not None and cols["fecha"] < len(fila):
            fecha = leer_fecha(fila[cols["fecha"]])
        fecha = fecha or datetime.min
        actual = mejor.get(factura)
        if actual is None or fecha > actual[0]:
            mejor[factura] = (fecha, orden, fila)
    return [v[2] for v in sorted(mejor.values(), key=lambda v: v[1])]


def resumen(avance: Avance, filas: list[list[str]], repetidos: int) -> list[tuple[str, object]]:
    faltan = avance.faltantes()
    leidas = len(avance.paginas)
    total = avance.total_paginas
    completo = not faltan and (total is None or leidas >= total)
    cuadro: list[tuple[str, object]] = [
        ("Portal", avance.url or PORTADA),
        ("Consulta iniciada", avance.iniciado),
        ("Excel escrito", datetime.now().isoformat(timespec="seconds")),
        ("Páginas leídas", leidas),
        ("Páginas que dice el portal", total if total is not None else "no lo dice"),
        ("Páginas que faltan", ", ".join(map(str, faltan)) if faltan else "ninguna"),
        ("Renglones (sin repetidos)", len(filas)),
        ("Renglones repetidos quitados", repetidos),
        (
            "Registros que dice el portal",
            avance.total_registros if avance.total_registros is not None else "no lo dice",
        ),
        ("¿Completo?", "SÍ" if completo else "NO — vuelva a correr el bot: sigue donde quedó"),
    ]
    if avance.total_registros is not None and len(filas) != avance.total_registros:
        cuadro.append(
            (
                "Ojo",
                f"El portal dice {avance.total_registros} registros y se leyeron {len(filas)}.",
            )
        )
    col = columnas_clave(avance.encabezados)["estado"]
    if col is not None:
        conteo: dict[str, int] = {}
        for f in filas:
            e = f[col] if col < len(f) else ""
            conteo[e or "(vacío)"] = conteo.get(e or "(vacío)", 0) + 1
        cuadro.append(("", ""))
        cuadro.append(("ESTADO", "RECLAMACIONES"))
        for estado, n in sorted(conteo.items(), key=lambda x: (-x[1], x[0])):
            cuadro.append((estado, n))
    return cuadro


def escribir_excel(ruta: Path, avance: Avance) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    filas, repetidos = consolidar(avance)
    n = max([len(avance.encabezados)] + [len(f) - 1 for f in filas] + [0])
    enc = list(avance.encabezados) + [f"Columna {i + 1}" for i in range(len(avance.encabezados), n)]

    wb = Workbook()
    negrita = Font(bold=True, color="FFFFFF")
    fondo = PatternFill("solid", fgColor="1F4E78")

    def hoja(ws, encabezado: list[str], renglones: list[list]) -> None:
        ws.append(encabezado)
        for c in ws[1]:
            c.font = negrita
            c.fill = fondo
        for r in renglones:
            ws.append(list(r))
        ws.freeze_panes = "A2"
        if renglones:
            ws.auto_filter.ref = ws.dimensions
        for i, h in enumerate(encabezado, start=1):
            largo = max(
                [len(str(h))] + [len(str(r[i - 1])) for r in renglones[:500] if i - 1 < len(r)]
            )
            ws.column_dimensions[ws.cell(1, i).column_letter].width = min(max(10, largo + 2), 60)

    ws = wb.active
    ws.title = "RECLAMACIONES"
    hoja(ws, enc + ["Página"], [f[:-1] + [""] * (n - (len(f) - 1)) + [f[-1]] for f in filas])

    ultimos = ultimo_estado(enc, [f[:-1] for f in filas])
    ws2 = wb.create_sheet("ULTIMO_ESTADO")
    if ultimos:
        hoja(ws2, enc, ultimos)
    else:
        ws2.append(["La consulta no trae una columna «Factura»: no se pudo agrupar por factura."])

    ws3 = wb.create_sheet("RESUMEN")
    for clave, valor in resumen(avance, filas, repetidos):
        ws3.append([clave, valor])
    ws3["A1"].font = Font(bold=True)
    ws3.column_dimensions["A"].width = 34
    ws3.column_dimensions["B"].width = 70

    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    return ruta


# ─── El portal ─────────────────────────────────────────────────────────


class SinSesion(RuntimeError):
    """El auditor no está en la consulta (o se le cerró la sesión)."""


class Portal:
    """La pestaña del SIA en el Chrome del auditor."""

    def __init__(self, browser, segundos_por_pagina: int = 120, portada: str = PORTADA) -> None:
        self.browser = browser
        self.segundos_por_pagina = segundos_por_pagina
        self.portada = portada
        self.marca = urlparse(portada).netloc or MARCA_URL
        self.page = None
        self._js = JS.read_text(encoding="utf-8")

    # La pestaña puede cambiar (el auditor la cerró y abrió otra).
    def pestana(self):
        if self.page is not None and not self.page.is_closed() and self.marca in self.page.url:
            return self.page
        for ctx in self.browser.contexts:
            for pg in ctx.pages:
                if self.marca in (pg.url or ""):
                    self.page = pg
                    return pg
        ctx = self.browser.contexts[0] if self.browser.contexts else self.browser.new_context()
        self.page = ctx.new_page()
        self.page.goto(self.portada, wait_until="domcontentloaded", timeout=120000)
        decir("Abrí el SIA en una pestaña nueva de su Chrome.")
        return self.page

    def leer(self) -> dict:
        pg = self.pestana()
        try:
            if not pg.evaluate("() => !!window.__estadoAdres"):
                pg.evaluate("() => { window.__estadoAdresBot = true; }")
                pg.evaluate(self._js)
            return pg.evaluate("() => window.__estadoAdres.leer()")
        except Exception as e:  # la página navegó a mitad de la lectura
            return {"error": str(e), "tabla": None, "login": False, "cargando": True}

    def pulsar(self, que: str, marcar: str) -> bool:
        self.leer()  # deja el lector cargado, aunque la página haya navegado
        pg = self.pestana()
        try:
            if not pg.evaluate(f"() => window.__estadoAdres.{marcar}"):
                return False
        except Exception:
            return False
        sel = f'[data-bot-adres="{que}"]'
        try:
            pg.locator(sel).first.click(timeout=10000)
        except Exception:
            try:
                pg.evaluate(f"() => document.querySelector('{sel}').click()")
            except Exception:
                return False
        return True

    def estable(self, espera: float = 0.8) -> dict:
        """Una lectura que no cambia en `espera` segundos (descarta una
        respuesta vieja del servidor que llega tarde y pinta otra página)."""
        anterior = self.leer()
        for _ in range(10):
            time.sleep(espera)
            ahora = self.leer()
            if ahora.get("firma") == anterior.get("firma") and not ahora.get("cargando"):
                return ahora
            anterior = ahora
        return anterior

    def esperar_tabla(self, minutos: float) -> dict:
        """Espera a que la consulta esté a la vista; la abre si ve el enlace."""
        limite = time.monotonic() + minutos * 60
        ultimo_aviso = 0.0
        intentos_consulta = 0
        while time.monotonic() < limite:
            r = self.leer()
            if r.get("tabla") and not r.get("login"):
                return self.estable()
            if r.get("texto_consulta") and not r.get("tabla") and intentos_consulta < 3:
                if self.pulsar("consulta", "marcarConsulta()"):
                    intentos_consulta += 1
                    decir("Abrí «Consulte el estado de su reclamación».")
                    time.sleep(3)
                    continue
            if time.monotonic() - ultimo_aviso > 30:
                ultimo_aviso = time.monotonic()
                motivo = "inicie sesión" if r.get("login") else "abra la consulta"
                decir(
                    f"Esperando: en el Chrome del SIA {motivo} («Consulte el estado de su "
                    f"reclamación»). Espero hasta {minutos:g} min."
                )
            time.sleep(2)
        raise SinSesion(
            "No vi la consulta del SIA. Abra tools\\ABRIR_CHROME_ADRES.cmd, inicie sesión, "
            "abra «Consulte el estado de su reclamación» y vuelva a correr el bot."
        )

    def avanzar(self) -> dict | None:
        """Pulsa «siguiente» y espera la página nueva. None si no hay más.

        Se compara contra lo que la tabla muestra justo antes del clic, no
        contra la última página leída: si una respuesta vieja del servidor
        volvió a pintar la página anterior, el bot no se queda esperando un
        cambio que ya ocurrió.
        """
        desde = self.estable()
        if desde.get("login"):
            raise SinSesion("Se cerró la sesión del SIA.")
        if not desde.get("hay_siguiente"):
            return None
        for intento in range(3):
            if not self.pulsar("siguiente", "marcarSiguiente()"):
                return None
            inicio = time.monotonic()
            while time.monotonic() - inicio < self.segundos_por_pagina:
                time.sleep(0.5)
                r = self.leer()
                if r.get("login"):
                    raise SinSesion("Se cerró la sesión del SIA.")
                if (
                    r.get("tabla")
                    and r.get("firma") != desde.get("firma")
                    and not r.get("cargando")
                ):
                    return self.estable()
                # Un clic perdido: nada cambió y nada está cargando.
                if (
                    time.monotonic() - inicio
                    > min(SEGUNDOS_ANTES_DE_REPETIR_CLIC, self.segundos_por_pagina / 2)
                    and not r.get("cargando")
                    and intento < 2
                ):
                    break
            decir(f"   la página no cambió; vuelvo a pulsar «siguiente» (intento {intento + 2}).")
        raise TimeoutError(
            f"La página siguiente no cargó en {self.segundos_por_pagina} s, ni pulsando otra vez."
        )

    def ir_a_pagina(self, desde: dict, numero: int) -> dict:
        """Salta a una página por su número, si está a la vista."""
        if not self.pulsar("pagina", f"marcarPagina({int(numero)})"):
            return desde
        inicio = time.monotonic()
        while time.monotonic() - inicio < self.segundos_por_pagina:
            time.sleep(0.5)
            r = self.leer()
            if r.get("login"):
                raise SinSesion("Se cerró la sesión del SIA.")
            if r.get("tabla") and r.get("firma") != desde.get("firma") and not r.get("cargando"):
                return self.estable()
        return self.leer()


# ─── El recorrido ──────────────────────────────────────────────────────


def recorrer(portal: Portal, avance: Avance, ruta_avance: Path, args) -> None:
    """Lee página por página hasta el final (o hasta --max-paginas)."""
    leidas_esta_vez = 0
    snap = portal.esperar_tabla(args.espera_minutos)
    avance.url = snap.get("url") or avance.url
    actual: int | None = None  # en qué página está la tabla
    # Un portal puede marcar mal la página activa (siempre la 1, por ejemplo).
    # Si después de avanzar la tabla trae datos nuevos y el marcador no se
    # movió, el marcador miente: se deja de creerle y se cuenta.
    confiar_marcador = True
    while True:
        if snap.get("total_paginas"):
            avance.total_paginas = max(avance.total_paginas or 0, int(snap["total_paginas"]))
        if snap.get("total_registros") is not None:
            avance.total_registros = int(snap["total_registros"])
        tabla = snap.get("tabla") or {}
        if not avance.encabezados and tabla.get("encabezados"):
            avance.encabezados = list(tabla["encabezados"])

        # ¿En qué página estamos? El marcador del portal, si lo tiene; si no,
        # la huella de una página ya leída; si no, la que sigue a la anterior.
        conocida = avance.pagina_de(snap.get("firma"))
        marca = int(snap["pagina_activa"]) if snap.get("pagina_activa") else None
        if (
            confiar_marcador
            and marca is not None
            and actual is not None
            and marca == actual
            and conocida is None
            and actual in avance.paginas
        ):
            confiar_marcador = False
            decir("   el portal no mueve el marcador de página: cuento las páginas yo.")
        if confiar_marcador and marca is not None:
            actual = marca
        else:
            actual = conocida if conocida is not None else (actual or 0) + 1

        if actual not in avance.paginas:
            avance.paginas[actual] = tabla.get("filas") or []
            avance.firmas[actual] = snap.get("firma") or ""
            avance.guardar(ruta_avance)
            leidas_esta_vez += 1
            total = sum(len(v) for v in avance.paginas.values())
            de = f" de {avance.total_paginas}" if avance.total_paginas else ""
            decir(
                f"Página {actual}{de} · {len(avance.paginas[actual])} renglones · {total} en total"
            )
        if args.max_paginas and leidas_esta_vez >= args.max_paginas:
            decir(f"Piloto: paro después de {leidas_esta_vez} página(s).")
            return
        faltan = avance.faltantes()
        if avance.total_paginas and not faltan and len(avance.paginas) >= avance.total_paginas:
            return

        # Para seguir donde quedó: si la página que falta está a la vista,
        # se salta a ella; si no, «siguiente».
        objetivo = next((p for p in faltan if p > actual), None)
        if (
            objetivo
            and confiar_marcador
            and snap.get("pagina_activa")
            and objetivo - actual > 1
            and snap.get("paginas_visibles")
        ):
            cerca = [v for v in snap["paginas_visibles"] if actual < v <= objetivo]
            if cerca:
                nuevo = portal.ir_a_pagina(snap, max(cerca))
                if nuevo.get("firma") != snap.get("firma"):
                    snap = nuevo
                    continue
        siguiente = portal.avanzar()
        if siguiente is None:
            return  # última página
        snap = siguiente


def conectar(pw, cdp: str):
    if str(TOOLS) not in sys.path:
        sys.path.append(str(TOOLS))
    from radicador_comun import SesionNoDisponible, conectar_cdp

    try:
        return conectar_cdp(pw, cdp)
    except SesionNoDisponible as e:
        raise SinSesion(
            f"No encontré su Chrome en {cdp}. Abra tools\\ABRIR_CHROME_ADRES.cmd (doble clic, "
            "sesión normal), inicie sesión en el SIA y vuelva a correr el bot. "
            f"Detalle: {str(e).splitlines()[-1]}"
        ) from e


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description="Estado de las reclamaciones en el SIA de la ADRES → Excel."
    )
    p.add_argument(
        "--cdp",
        default=CDP_POR_DEFECTO,
        help="Chrome del auditor con la sesión del SIA (lo abre ABRIR_CHROME_ADRES.cmd).",
    )
    p.add_argument(
        "--salida",
        type=Path,
        default=Path.home() / "Documents" / "ESTADO_RECLAMACIONES_ADRES",
        help="Carpeta donde dejar el Excel (y el avance, para seguir si se corta).",
    )
    p.add_argument("--max-paginas", type=int, default=0, help="Para un piloto: 2. 0 = todas.")
    p.add_argument(
        "--espera-minutos",
        type=float,
        default=10,
        help="Cuánto esperar a que el auditor inicie sesión y abra la consulta.",
    )
    p.add_argument(
        "--segundos-por-pagina",
        type=int,
        default=120,
        help="Tope de espera de cada página.",
    )
    p.add_argument("--portal", default=PORTADA, help=argparse.SUPPRESS)  # para las pruebas
    p.add_argument(
        "--empezar-de-cero",
        action="store_true",
        help="No seguir el avance guardado: leer todo otra vez.",
    )
    args = p.parse_args(argv)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(
            "ERROR: falta playwright en este PC.\n"
            "    py -m pip install playwright\n"
            "    py -m playwright install chromium"
        )
        return 2

    args.salida.mkdir(parents=True, exist_ok=True)
    ruta_avance = args.salida / ARCHIVO_AVANCE
    avance = None if args.empezar_de_cero else Avance.cargar(ruta_avance)
    if avance and avance.iniciado[:10] != datetime.now().date().isoformat():
        decir(
            f"El avance guardado es del {avance.iniciado[:10]}: empiezo de cero (los estados cambian)."
        )
        avance = None
    if avance and avance.paginas:
        decir(f"Sigo donde quedó: ya hay {len(avance.paginas)} página(s) leída(s).")
    avance = avance or Avance()

    nombre = f"ESTADO_RECLAMACIONES_ADRES_{datetime.now():%Y%m%d_%H%M}.xlsx"
    ruta_excel = args.salida / nombre
    error = ""
    with sync_playwright() as pw:
        try:
            browser = conectar(pw, args.cdp)
            portal = Portal(browser, args.segundos_por_pagina, args.portal)
            reintentos_sesion = 0
            while True:
                try:
                    recorrer(portal, avance, ruta_avance, args)
                    break
                except SinSesion as e:
                    # Se cayó la sesión a mitad: se espera a que el auditor
                    # vuelva a entrar y se sigue donde quedó.
                    if not avance.paginas or reintentos_sesion >= 3:
                        raise
                    reintentos_sesion += 1
                    decir(f"{e} Vuelva a iniciar sesión y abra la consulta: sigo donde quedé.")
        except (SinSesion, TimeoutError) as e:
            error = str(e)
        except KeyboardInterrupt:
            error = "Detenido a mano."

    if not avance.paginas:
        print(f"ERROR: {error or 'no se leyó ninguna página.'}")
        return 1
    escribir_excel(ruta_excel, avance)
    faltan = avance.faltantes()
    decir(f"Excel: {ruta_excel}")
    if args.max_paginas and not error:
        print(
            f"PILOTO LISTO: {len(avance.paginas)} página(s). Revise el Excel; la corrida "
            "entera sigue desde aquí."
        )
        return 0
    if error or faltan:
        motivo = error or f"faltan las páginas {', '.join(map(str, faltan[:20]))}"
        print(
            f"INCOMPLETO: {motivo}. Vuelva a correr el bot: sigue donde quedó "
            f"({len(avance.paginas)} página(s) ya leídas)."
        )
        return 1
    borrar_avance(ruta_avance)
    filas, _ = consolidar(avance)
    print(f"LISTO: {len(avance.paginas)} páginas, {len(filas)} reclamaciones. {ruta_excel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
