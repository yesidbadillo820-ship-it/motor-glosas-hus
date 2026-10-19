"""Los soportes de la respuesta de glosa que ya se le envió a la entidad.

19-10-2026 (registro, MC-16). Yesid, en la mesa de conciliación: «me gustaria
que esos soportes aparte de la carpeta de radicacion y aparte los soportes de
lo que se les contesta a la eps en glosas que quedan en las carpetas de
Z:\\SERVIDOR GLOSAS\\F\\COMPARTIDA_GLOSAS\\0-INFORMACION COORDINACION\\0. GESTION
ENTIDADES\\2. TRAMITE DE GLOSAS\\2026\\RESPUESTA GLOSAS (GI-GR-DEV)… para asi
poder esos soportes que se han enviado ya en respuesta a la eps».

Cómo está esa carpeta (listados que corrió Yesid el 19-10-2026):

    RESPUESTA GLOSAS (GI-GR-DEV)\\
        10. OCTUBRE\\                          una carpeta por mes
            ALIANZA MEDELLIN - SAVIA SALUD\\   una por entidad
                GI-13-5588-2026\\              una por consecutivo
                    SOPORTES\\RGI_HUS547353.pdf        la respuesta de la factura
                    CARGUE EN PLATAFORMA GI-13-5588-2026.pdf
        10 OCTUBRE.xlsx                       hojas INICIAL, RATIFICADA y
                                              DEVOLUCIONES: factura → su
                                              CONSECUTIVO GI, GR o DEV

Para cada factura se muestran:
  - los archivos que llevan su número en el nombre («RGI_HUS547353.pdf»; el
    nombre usa el número corto, sin los ceros de «HUS0000547353»);
  - los papeles generales de los consecutivos donde va esa factura según el
    Excel del mes (el «CARGUE EN PLATAFORMA…», que prueba el envío).

El recorrido toca unos 29.000 archivos en la red. Se hace en un hilo aparte y
se guarda en disco (`data/indice_respuestas_glosa.json`), NUNCA dentro del
bucle del motor: el 14-10-2026 el motor se trabó y la página se cayó
(`vigia_del_bucle`). Si el índice no existe o tiene más de 12 horas, la
primera consulta lanza el recorrido en otro hilo y contesta con lo que haya,
diciendo que todavía no se sabe.

2025 también (Yesid, 19-10-2026: «en 2025 tambien»), y su carpeta tiene otra
forma (listados de ese día):

    2. TRAMITE DE GLOSAS\\2025\\
        01-CONSOLIDADOS TRAMITE GLOSA\\02 - RESPUESTA GLOSAS (GI-GR-DEV)\\
            1. ENERO\\CAPITAL SALUD\\GI-10-3173-2025\\
                HUS314238 TRAMITE RESPUESTA GLOSA.pdf
                REMISION DE GLOSAS INICIAL CAPITAL SALUD GI-10-3173-2025.pdf
            04 ABRIL.xlsx (solo hay Excel de abril, mayo y junio)
        2025 (DESDE ENERO) CONSOLIDADO RADICACION  RTA GLOSAS.xlsx
            (GLOSA INICIAL y GLOSA RATIFICADA: factura → CONSECUTIVO GI/GR)

Se busca desde 2025 hasta el año en curso, con las dos formas, y se lee
también el consolidado del año. Cuando exista 2027 se toma solo.

Las rutas de esas carpetas pasan de los 260 caracteres que Windows aguanta por
defecto: el listado de Yesid no pudo abrir «…\\8. AGOSTO\\ALIANZA MEDELLIN\\
RESPUESTA GLOSA INICIAL\\GI-05-3933-2025». En Windows se recorren con la forma
larga (la que empieza con «\\\\?»), que no tiene ese tope.

Las carpetas se cambian con RESPUESTAS_GLOSA_RAIZ (varias, separadas por
«;») o con RESPUESTAS_GLOSA_BASE (la carpeta «2. TRAMITE DE GLOSAS»).
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from datetime import date
from pathlib import Path
from typing import Any, Optional

from app.core.logging_utils import logger

BASE_POR_DEFECTO = (
    r"\\Prime\servidor_cartera_glosas\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS"
    r"\0-INFORMACION COORDINACION\0. GESTION ENTIDADES\2. TRAMITE DE GLOSAS"
)
# Dentro de la carpeta de cada año: la forma de 2026 y la de 2025.
FORMAS = (
    ("RESPUESTA GLOSAS (GI-GR-DEV)",),
    ("01-CONSOLIDADOS TRAMITE GLOSA", "02 - RESPUESTA GLOSAS (GI-GR-DEV)"),
)
DESDE = 2025
INDICE_POR_DEFECTO = Path(__file__).resolve().parents[2] / "data" / "indice_respuestas_glosa.json"
VIGENCIA_S = 12 * 3600
_TOPE_POR_FACTURA = 40

# Estados, como los de los soportes de radicación: «no hay» y «todavía no se
# sabe» son cosas distintas, y confundirlas manda a aceptar lo que sí estaba
# contestado.
CON_RESPUESTA = "CON_RESPUESTA"
SIN_RESPUESTA = "SIN_RESPUESTA"
INDEXANDO = "INDEXANDO"
SIN_CARPETA = "SIN_CARPETA"

# «HUS0000547353», «HUS547353», «HUS 547353», «HUS_547353».
_FACTURA_EN_NOMBRE = re.compile(r"HUS[\s_-]*0*(\d{3,12})", re.IGNORECASE)
_CONSECUTIVO = re.compile(r"\b(GI|GR|DEV)[\s_-]*\d{1,3}[\s_-]+\d{1,7}[\s_-]+\d{4}\b", re.IGNORECASE)
_EXCEL_DEL_MES = re.compile(r"^\d{1,2}\.?\s*[A-ZÁÉÍÓÚÑ ]+\.xlsx$", re.IGNORECASE)
# El consolidado del año: «2025 (DESDE ENERO) CONSOLIDADO RADICACION  RTA GLOSAS.xlsx».
_EXCEL_DEL_AÑO = re.compile(r"CONSOLIDADO.*\.xlsx$", re.IGNORECASE)

_lock = threading.Lock()
_estado: dict[str, Any] = {"indice": None, "cargado_de": None, "hilo": None, "error": ""}


def raices() -> list[Path]:
    """Las carpetas donde pueden estar las respuestas enviadas (no todas
    existen: la forma de 2025 no está en 2026 y al revés)."""
    texto = os.getenv("RESPUESTAS_GLOSA_RAIZ", "").strip()
    if texto:
        return [Path(r.strip()) for r in texto.split(";") if r.strip()]
    base = Path(os.getenv("RESPUESTAS_GLOSA_BASE", "").strip() or BASE_POR_DEFECTO)
    return [
        base.joinpath(str(año), *forma)
        for año in range(DESDE, max(DESDE, date.today().year) + 1)
        for forma in FORMAS
    ]


def ruta_larga(ruta: Path | str, es_windows: Optional[bool] = None) -> str:
    """En Windows, la forma larga de la ruta («\\\\?\\UNC\\…»), que no tiene el
    tope de 260 caracteres ni se come los espacios del final de un nombre.
    En otro sistema, la ruta tal cual."""
    texto = str(ruta)
    if not (os.name == "nt" if es_windows is None else es_windows):
        return texto
    if texto.startswith("\\\\?\\"):
        return texto
    if texto.startswith("\\\\"):
        return "\\\\?\\UNC\\" + texto[2:]
    return "\\\\?\\" + texto


def _año_de(raiz: Path) -> tuple[str, Optional[Path]]:
    """El año de la carpeta (2025, 2026…) y la carpeta de ese año."""
    for carpeta in (raiz, *list(raiz.parents)[:3]):
        if re.fullmatch(r"(19|20)\d\d", carpeta.name):
            return carpeta.name, carpeta
    return "", None


_alcance: dict[str, Any] = {"cuando": 0.0, "hay": False, "de": ()}


def _alguna_raiz_existe() -> bool:
    """¿Se llega a alguna carpeta? Se recuerda un minuto: con la red caída,
    preguntarlo por cada factura de la mesa sería esperar una vez por cada una.
    Lo recordado vale solo para esas mismas carpetas."""
    de = tuple(str(r) for r in raices())
    if _alcance["de"] == de and time.monotonic() - _alcance["cuando"] < 60:
        return _alcance["hay"]
    hay = any(Path(ruta_larga(r)).is_dir() for r in raices())
    _alcance.update(cuando=time.monotonic(), hay=hay, de=de)
    return hay


def archivo_del_indice() -> Path:
    return Path(os.getenv("RESPUESTAS_GLOSA_INDICE", "").strip() or INDICE_POR_DEFECTO)


def clave_factura(texto: str) -> str:
    """El número de la factura sin prefijo ni ceros: «HUS0000547353» → «547353».

    La mesa trae «HUS0000547353»; el archivo, «RGI_HUS547353.pdf». Se comparan
    las cifras. Si no trae «HUS», se toma el último grupo de cifras."""
    t = str(texto or "").strip().upper()
    m = _FACTURA_EN_NOMBRE.search(t)
    if m:
        return m.group(1).lstrip("0")
    cifras = re.findall(r"\d{3,12}", t)
    return cifras[-1].lstrip("0") if cifras else ""


def _consecutivo(texto: str) -> str:
    m = _CONSECUTIVO.search(texto or "")
    if not m:
        return ""
    return re.sub(r"[\s_]+", "-", m.group(0).upper())


# ══ El recorrido (en un hilo aparte) ════════════════════════════════════


def _columnas(fila: tuple) -> tuple[Optional[int], Optional[int]]:
    """En el renglón de títulos: (columna de la factura, columna del
    consecutivo GI/GR/DEV). La de la factura es «NUMERO DE FACTURA» o
    «FACTURA», nunca «FECHA DE FACTURA» ni «VALOR FACTURA» (DEVOLUCIONES trae
    las dos antes); la del consecutivo nunca es «CONSECUTIVO DGH»."""
    col_factura = col_consec = None
    for i, celda in enumerate(fila):
        t = re.sub(r"\s+", " ", str(celda or "")).strip().upper()
        if col_factura is None and "FACTURA" in t and not t.startswith(("FECHA", "VALOR")):
            col_factura = i
        if col_consec is None and t.startswith("CONSECUTIVO") and "DGH" not in t:
            col_consec = i
    if col_factura is None or col_consec is None:
        return None, None
    return col_factura, col_consec


def excels_de(raiz: Path, errores: list[str]) -> list[Path]:
    """Los Excel que relacionan factura y consecutivo: los de cada mes, en la
    carpeta de las respuestas, y el consolidado del año, en la carpeta del año
    (2025: «2025 (DESDE ENERO) CONSOLIDADO RADICACION  RTA GLOSAS.xlsx»)."""
    salida: list[Path] = []
    try:
        salida += [
            p
            for p in Path(ruta_larga(raiz)).iterdir()
            if p.is_file() and _EXCEL_DEL_MES.match(p.name)
        ]
    except OSError as e:
        errores.append(f"{raiz}: {e}"[:300])
    _año, carpeta_del_año = _año_de(raiz)
    if carpeta_del_año is not None:
        try:
            salida += [
                p
                for p in Path(ruta_larga(carpeta_del_año)).iterdir()
                if p.is_file() and not p.name.startswith("~$") and _EXCEL_DEL_AÑO.search(p.name)
            ]
        except OSError as e:
            errores.append(f"{carpeta_del_año}: {e}"[:300])
    return sorted(salida)


def _consecutivos_de_los_excel(excels: list[Path], errores: list[str]) -> dict[str, set[str]]:
    """factura → consecutivos (GI, GR, DEV), según los Excel."""
    from openpyxl import load_workbook

    salida: dict[str, set[str]] = {}
    for excel in excels:
        try:
            libro = load_workbook(excel, read_only=True, data_only=True)
        except Exception as e:  # noqa: BLE001 — un Excel dañado no tumba los demás
            errores.append(f"{excel.name}: {type(e).__name__}: {e}"[:300])
            continue
        try:
            for hoja in libro.worksheets:
                col_factura = col_consec = None
                for n, fila in enumerate(hoja.iter_rows(values_only=True)):
                    if col_factura is None or col_consec is None:
                        if n > 10:
                            break
                        col_factura, col_consec = _columnas(fila)
                        continue
                    if max(col_factura, col_consec) >= len(fila):
                        continue
                    clave = clave_factura(str(fila[col_factura] or ""))
                    consec = _consecutivo(str(fila[col_consec] or ""))
                    if clave and consec:
                        salida.setdefault(clave, set()).add(consec)
        finally:
            libro.close()
    return salida


def construir(destino: Optional[Path] = None) -> dict:
    """Recorre las carpetas y guarda el índice. Tarda: llamar en un hilo."""
    inicio = time.monotonic()
    archivos: list[dict] = []
    por_factura: dict[str, list[int]] = {}
    generales: dict[str, list[int]] = {}
    consecutivos_de_factura: dict[str, set[str]] = {}
    errores: list[str] = []
    raices_vistas: list[str] = []

    excels_leidos: set[str] = set()
    for raiz in raices():
        larga = ruta_larga(raiz)
        # La forma de 2025 no está en 2026 y al revés: la que no existe no es
        # un error. Si no existe ninguna, sí (abajo).
        if not Path(larga).is_dir():
            continue
        raices_vistas.append(str(raiz))
        año, _ = _año_de(raiz)
        excels = [e for e in excels_de(raiz, errores) if str(e) not in excels_leidos]
        excels_leidos.update(str(e) for e in excels)
        for clave, cons in _consecutivos_de_los_excel(excels, errores).items():
            consecutivos_de_factura.setdefault(clave, set()).update(cons)
        for carpeta, _subcarpetas, nombres in os.walk(
            larga, onerror=lambda e: errores.append(str(e)[:300])
        ):
            relativa = Path(carpeta).relative_to(larga)
            partes = relativa.parts
            if not partes:
                continue  # los Excel de la raíz ya se leyeron
            consec = ""
            for parte in reversed(partes):
                consec = _consecutivo(parte)
                if consec:
                    break
            for nombre in nombres:
                if nombre.startswith("~$") or nombre.lower() in ("thumbs.db", "desktop.ini"):
                    continue
                ruta = Path(carpeta) / nombre
                try:
                    kb = ruta.stat().st_size // 1024
                except OSError:
                    kb = 0
                facturas = sorted(
                    {m.group(1).lstrip("0") for m in _FACTURA_EN_NOMBRE.finditer(nombre)}
                )
                propio = _consecutivo(nombre) or consec
                i = len(archivos)
                archivos.append(
                    {
                        "id": i,
                        "ruta": str(ruta),
                        "nombre": nombre,
                        "kb": kb,
                        "mes": partes[0],
                        "anio": año,
                        "entidad": partes[1] if len(partes) > 1 else "",
                        "consecutivo": propio,
                        "facturas": facturas,
                    }
                )
                for f in facturas:
                    por_factura.setdefault(f, []).append(i)
                if not facturas and propio:
                    generales.setdefault(propio, []).append(i)

    if not raices_vistas:
        errores.insert(
            0, "No se llega a ninguna carpeta de respuestas: " + "; ".join(map(str, raices()))
        )
    indice = {
        "construido_en": time.time(),
        "duracion_s": round(time.monotonic() - inicio, 1),
        "raices": raices_vistas,
        "archivos": archivos,
        "por_factura": por_factura,
        "generales": generales,
        "consecutivos_de_factura": {k: sorted(v) for k, v in consecutivos_de_factura.items()},
        "errores": errores[:50],
    }
    destino = destino or archivo_del_indice()
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        temporal = destino.with_suffix(".tmp")
        temporal.write_text(json.dumps(indice, ensure_ascii=False), encoding="utf-8")
        temporal.replace(destino)
    except OSError as e:
        logger.warning(f"[RESPUESTAS-GLOSA] no se pudo guardar el índice: {e}")
    with _lock:
        _estado["indice"] = indice
        _estado["cargado_de"] = str(destino)
        _estado["error"] = ""
    logger.info(
        f"[RESPUESTAS-GLOSA] índice armado: {len(archivos)} archivos, "
        f"{len(por_factura)} facturas, {indice['duracion_s']} s"
    )
    return indice


def _en_hilo() -> None:
    try:
        construir()
    except Exception as e:  # noqa: BLE001 — el hilo nunca debe morir callado
        logger.warning(f"[RESPUESTAS-GLOSA] el recorrido falló: {type(e).__name__}: {e}")
        with _lock:
            _estado["error"] = f"{type(e).__name__}: {e}"[:300]


def actualizar_en_segundo_plano() -> bool:
    """Lanza el recorrido en otro hilo, si no hay uno corriendo."""
    with _lock:
        hilo = _estado.get("hilo")
        if hilo is not None and hilo.is_alive():
            return False
        hilo = threading.Thread(target=_en_hilo, name="indice_respuestas_glosa", daemon=True)
        _estado["hilo"] = hilo
    hilo.start()
    return True


def construyendo() -> bool:
    hilo = _estado.get("hilo")
    return bool(hilo is not None and hilo.is_alive())


def _indice() -> Optional[dict]:
    """El índice en memoria; si no, el de disco. Si falta o está viejo, se
    pide uno nuevo en otro hilo (sin esperarlo)."""
    with _lock:
        indice = _estado.get("indice")
    if indice is None:
        ruta = archivo_del_indice()
        if ruta.is_file():
            try:
                indice = json.loads(ruta.read_text(encoding="utf-8"))
                with _lock:
                    _estado["indice"] = indice
                    _estado["cargado_de"] = str(ruta)
            except (OSError, ValueError) as e:
                logger.warning(f"[RESPUESTAS-GLOSA] el índice guardado no se pudo leer: {e}")
                indice = None
    viejo = indice is None or time.time() - float(indice.get("construido_en") or 0) > VIGENCIA_S
    if viejo and _alguna_raiz_existe():
        actualizar_en_segundo_plano()
    return indice


# ══ La consulta ═════════════════════════════════════════════════════════


def _archivos_de(indice: dict, clave: str) -> tuple[list[dict], list[str]]:
    archivos = indice.get("archivos") or []
    consecutivos = list((indice.get("consecutivos_de_factura") or {}).get(clave) or [])
    vistos: set[int] = set()
    salida: list[dict] = []

    def agregar(i: int, por: str) -> None:
        if i in vistos or not (0 <= i < len(archivos)):
            return
        vistos.add(i)
        a = archivos[i]
        salida.append(
            {
                "id": a["id"],
                "nombre": a["nombre"],
                "kb": a.get("kb") or 0,
                "mes": a.get("mes") or "",
                "anio": a.get("anio") or "",
                "entidad": a.get("entidad") or "",
                "consecutivo": a.get("consecutivo") or "",
                # «factura»: lleva el número de la factura en el nombre;
                # «consecutivo»: es un papel general del envío.
                "por": por,
            }
        )

    for i in (indice.get("por_factura") or {}).get(clave) or []:
        agregar(i, "factura")
    # Los consecutivos de la factura: los del Excel y los de las carpetas
    # donde está su archivo.
    for a in salida:
        if a["consecutivo"] and a["consecutivo"] not in consecutivos:
            consecutivos.append(a["consecutivo"])
    for cons in consecutivos:
        for i in (indice.get("generales") or {}).get(cons) or []:
            agregar(i, "consecutivo")
    return salida, consecutivos


def de_la_factura(factura: str, con_archivos: bool = True) -> dict:
    """Lo que se le envió a la entidad para esa factura, con estado explícito."""
    clave = clave_factura(factura)
    if not clave:
        return {
            "estado": SIN_RESPUESTA,
            "cuantos": 0,
            "archivos": [],
            "consecutivos": [],
            "detalle": "No se indicó la factura.",
        }
    indice = _indice()
    if indice is None:
        if not _alguna_raiz_existe():
            return {
                "estado": SIN_CARPETA,
                "cuantos": 0,
                "archivos": [],
                "consecutivos": [],
                "detalle": "No se llega a la carpeta de las respuestas de glosa enviadas "
                "(RESPUESTA GLOSAS (GI-GR-DEV)). NO quiere decir que no se haya contestado.",
            }
        return {
            "estado": INDEXANDO,
            "cuantos": 0,
            "archivos": [],
            "consecutivos": [],
            "detalle": "Se están recorriendo las carpetas de las respuestas enviadas. "
            "Todavía NO se sabe si esta factura se contestó.",
        }
    archivos, consecutivos = _archivos_de(indice, clave)
    if not archivos:
        detalle = "En las carpetas de las respuestas enviadas no hay nada de esta factura."
        if consecutivos:
            detalle = (
                f"El Excel del mes la pone en {', '.join(consecutivos)}, pero en su "
                "carpeta no hay archivos con su número."
            )
        return {
            "estado": SIN_RESPUESTA,
            "cuantos": 0,
            "archivos": [],
            "consecutivos": consecutivos,
            "detalle": detalle,
        }
    propios = sum(1 for a in archivos if a["por"] == "factura")
    return {
        "estado": CON_RESPUESTA,
        "cuantos": len(archivos),
        "propios": propios,
        "archivos": archivos[:_TOPE_POR_FACTURA] if con_archivos else [],
        "consecutivos": consecutivos,
        "detalle": "",
    }


def ruta_del_archivo(factura: str, archivo_id: int) -> Optional[Path]:
    """La ruta de UN archivo, solo si es de esa factura y está dentro de las
    carpetas de las respuestas. La ruta nunca viene de la pantalla."""
    indice = _indice()
    if indice is None:
        return None
    archivos, _ = _archivos_de(indice, clave_factura(factura))
    if not any(a["id"] == archivo_id for a in archivos):
        return None
    # Solo dentro de las carpetas de las respuestas, comparando las rutas
    # largas tal cual (en Windows, sin distinguir mayúsculas).
    ruta = Path(ruta_larga((indice.get("archivos") or [])[archivo_id]["ruta"]))
    if ".." in ruta.parts:
        return None
    propia = os.path.normcase(str(ruta))
    dentro = any(
        propia.startswith(os.path.normcase(ruta_larga(r)).rstrip("\\/") + os.sep) for r in raices()
    )
    return ruta if dentro and ruta.is_file() else None


def olvidar() -> None:
    """Suelta el índice de memoria (pruebas, o tras cambiar la carpeta)."""
    with _lock:
        _estado["indice"] = None
        _estado["cargado_de"] = None
    _alcance.update(cuando=0.0, hay=False, de=())
