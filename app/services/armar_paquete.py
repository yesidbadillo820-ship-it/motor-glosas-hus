"""Radicar facturas, paso 2: armar el paquete (04-11-2026, RF-10 y RF-09).

Yesid, 04-11-2026 (RF-10): «Carpeta por factura con el nombre del Anexo
Técnico 2», en `D:\\USUARIO CARTERA\\Documents\\SIIFA\\RADICACION\\<ENTIDAD>\\<fecha>`,
y «El radicador a mano por ahora, que el motor arme la lista».

Qué lleva la carpeta de cada factura LISTA (RF-09, el listado de Yesid del
04-11):
- lo del ZIP de la factura en net22 (`pdf\\AAAA\\MM\\DD\\HUS…\\HUS….zip`): el
  documento de la DIAN (`ad….xml`), la factura en PDF, el RIPS y el CUV
  (`RIPS_…`, `RIPS_CUV_…`) y, si lo trae, el PDX. Con los nombres que les pone
  Facturación: no se renombra nada;
- los soportes de la factura en Y: (HEV, EPI…). Solo se arman las LISTAS, y una
  factura con un nombre que no cumple el Anexo Técnico 2 no está LISTA (paso 1).
  Las copias del XML, el RIPS y el CUV que haya en Y: no se copian si el ZIP ya
  los trae: manda la del sistema de Facturación, y la lista lo dice.

Si un archivo de Y: se llama igual que uno del ZIP y no es idéntico, se guardan
los dos (el de Y: con «__de_Y» al final del nombre) y la factura sale con
«REVISAR» en la lista: nunca un archivo tapa a otro. Pasa, por ejemplo, con
`HUS571114.pdf`, que en el ZIP es la factura y en Y: puede ser la historia
clínica (MG-18).

Reglas duras:
- Solo se LEE de Y: y de net22; solo se ESCRIBE debajo de la carpeta de los
  paquetes. Si esa carpeta queda dentro de Y:, de net22 o de Z:, no se arma nada.
- Los nombres que vienen dentro de un ZIP se toman sin su ruta: un nombre como
  `..\\..\\x` no se sale de la carpeta de la factura.
- Se puede retomar: una factura que ya tiene su carpeta armada (con su
  `_ARMADO.json`) no se vuelve a armar.
- Nada se envía: el radicador radica a mano (RF-10).

El piloto (RF-04 y RF-10): una factura falsa, HUS9999999, de COOSALUD, armada
con el mismo código en `…\\RADICACION\\PILOTO\\COOSALUD\\<fecha>`, con un LEAME
que dice que es falsa. Nunca va a una entidad.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import tempfile
import threading
import time
import zipfile
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Iterable, Optional

from app.services import net22_facturas as n22
from app.services import radicar_facturas as rf

logger = logging.getLogger("motor_glosas.armar_paquete")

RUTA_DEFECTO = r"D:\USUARIO CARTERA\Documents\SIIFA\RADICACION"
MANIFIESTO = "_ARMADO.json"
TOPE_BYTES_FACTURA = 500 * 1024 * 1024
FACTURA_PILOTO = "HUS9999999"
ENTIDAD_PILOTO = "COOSALUD"
NIT_HUS = "900006037"
ARMADA = "ARMADA"
YA_ESTABA = "YA ESTABA ARMADA"
REVISAR = "REVISAR"
_INVALIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_ADICIONALES = "archivosadicionales.zip"
_ARCHIVOS_DEL_SISTEMA = {"thumbs.db", "desktop.ini", ".ds_store"}
# Lo electrónico: si el ZIP de net22 ya lo trae, la copia de Y: no se copia.
_ELECTRONICOS = {".xml", ".json"}


def carpeta_paquetes() -> Path:
    """Dónde se arman los paquetes: `RADICACION_PAQUETES_ROOT`, si no
    `config/radicacion_paquetes_root.txt`, si no la de RF-10."""
    otra = (os.getenv("RADICACION_PAQUETES_ROOT") or "").strip()
    if otra:
        return Path(otra)
    ruta = Path(__file__).resolve().parents[2] / "config" / "radicacion_paquetes_root.txt"
    try:
        if ruta.is_file():
            for linea in ruta.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                valor = linea.strip().strip('"')
                if valor and not valor.startswith("#"):
                    return Path(valor)
    except OSError:
        pass
    return Path(RUTA_DEFECTO)


def sanitizar(nombre: str, defecto: str = "SIN_ENTIDAD") -> str:
    """Un nombre que Windows acepta como carpeta o archivo."""
    s = _INVALIDOS.sub("_", str(nombre or "")).strip().strip(".")
    s = re.sub(r"\s+", " ", s)[:80].strip()
    return s or defecto


def _norm(ruta: object) -> str:
    return str(ruta).replace("\\", "/").rstrip("/").lower()


def _raices_de_origen(raiz_net22: str) -> list[str]:
    """Las carpetas de donde solo se lee: Y:, net22 y Z:."""
    raices = [raiz_net22, r"\\Prime", "Y:", "Z:"]
    try:
        from app.services.soportes_autodiscovery_service import get_indexer

        raices.append(str(get_indexer().stats().get("raiz") or ""))
    except Exception:  # noqa: BLE001 — sin índice, quedan las de siempre
        pass
    try:
        from app.services.informe_radicacion_y import carpeta_notificaciones

        raices.append(str(carpeta_notificaciones() or ""))
    except Exception:  # noqa: BLE001
        pass
    return [r for r in raices if r]


def destino_seguro(destino: Path, raices: Iterable[str]) -> None:
    """Falla si la carpeta de los paquetes queda dentro de una de origen."""
    d = _norm(destino)
    for r in raices:
        rr = _norm(r)
        if rr and (d == rr or d.startswith(rr + "/")):
            raise ValueError(
                f"La carpeta de los paquetes ({destino}) queda dentro de una carpeta de "
                f"origen ({r}). Ahí no se escribe nada: cámbiela en "
                "config/radicacion_paquetes_root.txt."
            )


def _a_fecha(v) -> Optional[date]:
    return rf._a_fecha(v)


def _indice_mes(raiz: str, anio: int, mes: int, cache: dict) -> dict[str, Path]:
    """Las carpetas de factura de `pdf\\AAAA\\MM\\DD`: {clave: carpeta}. Se lee
    una sola vez por mes en cada armado."""
    k = (anio, mes)
    if k in cache:
        return cache[k]
    salida: dict[str, Path] = {}
    base = os.path.join(raiz, "pdf", f"{anio:04d}", f"{mes:02d}")
    try:
        with os.scandir(base) as dias:
            for d in sorted(dias, key=lambda e: e.name):
                if not (re.fullmatch(r"\d{1,2}", d.name) and d.is_dir(follow_symlinks=False)):
                    continue
                try:
                    with os.scandir(d.path) as it:
                        for e in it:
                            m = n22._RE_CARPETA_FACTURA.match(e.name)
                            if m and e.is_dir(follow_symlinks=False):
                                salida.setdefault(m.group(1), Path(e.path))
                except OSError:
                    continue
    except OSError:
        pass
    cache[k] = salida
    return salida


def _zip_de_la_carpeta(carpeta: Path) -> Optional[Path]:
    propio = carpeta / f"{carpeta.name}.zip"
    if propio.is_file():
        return propio
    try:
        for z in sorted(carpeta.glob("*.zip")):
            if z.name.lower() != _ADICIONALES:
                return z
    except OSError:
        return None
    return None


def buscar_zip_net22(
    raiz_net22: str, factura: str, fechas: Iterable, cache: Optional[dict] = None
) -> Optional[Path]:
    """El ZIP de la factura en `net22\\pdf`: en el mes de su fecha y, si no, en
    el siguiente (la carpeta del día puede ser la de expedición)."""
    if not raiz_net22:
        return None
    cache = {} if cache is None else cache
    clave = n22.clave(factura)
    if not clave:
        return None
    for f in (x for x in (_a_fecha(v) for v in fechas) if x):
        siguiente = (f.year + (f.month == 12), f.month % 12 + 1)
        for anio, mes in ((f.year, f.month), siguiente):
            carpeta = _indice_mes(raiz_net22, anio, mes, cache).get(clave)
            if carpeta:
                z = _zip_de_la_carpeta(carpeta)
                if z:
                    return z
    return None


def _huella(ruta: Path) -> str:
    h = hashlib.sha1()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloque)
    return h.hexdigest()


def _nombre_libre(carpeta: Path, nombre: str) -> Path:
    base = Path(nombre)
    candidato = carpeta / f"{base.stem}__de_Y{base.suffix}"
    n = 2
    while candidato.exists():
        candidato = carpeta / f"{base.stem}__de_Y_{n}{base.suffix}"
        n += 1
    return candidato


def armar_factura(fila: dict, destino_dia: Path, raiz_net22: str, cache: dict) -> dict:
    """Arma la carpeta de una factura. Devuelve qué se copió, de dónde y qué
    faltó. No toca nada fuera de `destino_dia`."""
    factura = str(fila.get("factura") or "")
    nombre = sanitizar(factura, "SIN_NUMERO")
    final = destino_dia / nombre
    base = {
        "factura": factura,
        "entidad": fila.get("entidad", ""),
        "valor": fila.get("valor"),
        "f_factura": fila.get("f_factura"),
        "carpeta": str(final),
    }
    if (final / MANIFIESTO).is_file():
        try:
            previo = json.loads((final / MANIFIESTO).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            previo = {}
        return base | {
            "estado": YA_ESTABA,
            "archivos": previo.get("archivos", []),
            "faltantes": previo.get("faltantes", []),
            "notas": previo.get("notas", []),
        }
    temporal = destino_dia / f"{nombre}.armando"
    if temporal.exists():
        shutil.rmtree(temporal)
    temporal.mkdir(parents=True)
    archivos: list[dict] = []
    faltantes: list[str] = []
    notas: list[str] = []
    total = 0
    tipos_del_zip: set[str] = set()

    zip_ruta = buscar_zip_net22(raiz_net22, factura, [fila.get("f_factura")], cache)
    if zip_ruta is None:
        faltantes.append(
            "no se encontró el ZIP de la factura en net22\\pdf: la factura, el RIPS y el CUV "
            "salen solo de lo que haya en Y:"
        )
    else:
        try:
            with zipfile.ZipFile(zip_ruta) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    nombre_zip = os.path.basename(info.filename.replace("\\", "/"))
                    if not nombre_zip or nombre_zip.lower() in _ARCHIVOS_DEL_SISTEMA:
                        continue
                    if total + info.file_size > TOPE_BYTES_FACTURA:
                        faltantes.append(f"{nombre_zip}: pasa el tope de 500 MB por factura")
                        continue
                    destino = temporal / sanitizar(nombre_zip, "archivo")
                    if destino.exists():
                        notas.append(f"{nombre_zip}: el ZIP lo trae dos veces; quedó uno")
                        continue
                    with z.open(info) as origen, open(destino, "wb") as salida:
                        shutil.copyfileobj(origen, salida)
                    total += info.file_size
                    tipos_del_zip.add(Path(nombre_zip).suffix.lower())
                    archivos.append(
                        {"nombre": destino.name, "origen": "ZIP de net22", "bytes": info.file_size}
                    )
        except (OSError, zipfile.BadZipFile) as e:
            faltantes.append(f"el ZIP de net22 no se pudo leer ({e})")

    for ruta in fila.get("archivos") or []:
        p = Path(ruta)
        if p.name.lower() in _ARCHIVOS_DEL_SISTEMA or p.name.startswith("~$"):
            continue
        sufijo = p.suffix.lower()
        if sufijo in _ELECTRONICOS and sufijo in tipos_del_zip:
            notas.append(
                f"{p.name} (Y:): no se copió; el ZIP de net22 ya trae lo de la DIAN, el RIPS y el CUV"
            )
            continue
        destino = temporal / sanitizar(p.name, "archivo")
        try:
            if destino.exists():
                if p.stat().st_size == destino.stat().st_size and _huella(p) == _huella(destino):
                    notas.append(f"{p.name} (Y:): igual al del ZIP de net22; quedó uno")
                    continue
                destino = _nombre_libre(temporal, destino.name)
                notas.append(
                    f"{REVISAR}: {p.name} viene en el ZIP de net22 y en Y: con distinto "
                    f"contenido; el de Y: quedó como {destino.name}"
                )
            tamano = p.stat().st_size
            if total + tamano > TOPE_BYTES_FACTURA:
                faltantes.append(f"{p.name}: pasa el tope de 500 MB por factura")
                continue
            shutil.copy2(p, destino)
            total += tamano
            archivos.append({"nombre": destino.name, "origen": "Y:", "bytes": tamano})
        except OSError as e:
            faltantes.append(f"{p.name}: no se pudo copiar de Y: ({e.strerror or e})")

    estado = REVISAR if (faltantes or any(n.startswith(REVISAR) for n in notas)) else ARMADA
    manifiesto = base | {
        "estado": estado,
        "armado_en": datetime.now().isoformat(timespec="seconds"),
        "zip_net22": zip_ruta.name if zip_ruta else None,
        "archivos": archivos,
        "faltantes": faltantes,
        "notas": notas,
    }
    (temporal / MANIFIESTO).write_text(
        json.dumps(manifiesto, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )
    if final.exists():
        shutil.rmtree(final)  # quedó a medias de una corrida cortada
    temporal.rename(final)
    return manifiesto


def escribir_lista(
    destino_dia: Path,
    entidad: str,
    mes: str,
    resultados: list[dict],
    generado_en: Optional[str] = None,
    piloto: bool = False,
) -> Path:
    """La lista para el radicador (RF-10: «que el motor arme la lista»)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    nombre = f"LISTA_PARA_RADICAR_{sanitizar(entidad)}_{destino_dia.name}.xlsx".replace(" ", "_")
    ruta = destino_dia / nombre
    libro = Workbook()
    hoja = libro.active
    hoja.title = "LISTA"
    titulo = f"Lista para radicar · {entidad} · {rf.mes_texto(mes)} · armada el {destino_dia.name}"
    if piloto:
        titulo = "PILOTO — FACTURA FALSA, NO SE RADICA · " + titulo
    hoja.append([titulo])
    hoja["A1"].font = Font(bold=True, size=13, color="B91C1C" if piloto else "1F2937")
    hoja.append(
        [
            "Cada carpeta lleva lo del ZIP de net22 (la factura, el documento de la DIAN, el RIPS "
            "y el CUV) y los soportes de Y:. Las filas con REVISAR tienen algo que mirar antes de "
            "radicar. El radicador sube cada carpeta a la entidad, a mano (RF-10)."
        ]
    )
    cab = [
        "N°",
        "Factura",
        "Estado",
        "Valor",
        "Fecha de la factura",
        "Archivos",
        "Del ZIP de net22",
        "De Y:",
        "Qué mirar",
        "Carpeta",
    ]
    hoja.append(cab)
    for c in hoja[3]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E79")
    for i, r in enumerate(resultados, 1):
        arch = r.get("archivos", [])
        hoja.append(
            [
                i,
                r.get("factura"),
                r.get("estado"),
                r.get("valor"),
                r.get("f_factura"),
                len(arch),
                sum(1 for a in arch if a.get("origen") == "ZIP de net22"),
                sum(1 for a in arch if a.get("origen") == "Y:"),
                "; ".join(list(r.get("faltantes", [])) + list(r.get("notas", []))),
                Path(r.get("carpeta", "")).name,
            ]
        )
        if r.get("estado") == REVISAR:
            hoja.cell(row=hoja.max_row, column=3).fill = PatternFill("solid", fgColor="FDE9D9")
    for col, ancho in zip("ABCDEFGHIJ", (5, 16, 18, 14, 14, 9, 14, 9, 70, 18)):
        hoja.column_dimensions[col].width = ancho
    for fila in hoja.iter_rows(min_row=4):
        fila[8].alignment = Alignment(wrap_text=True, vertical="top")
    detalle = libro.create_sheet("ARCHIVOS")
    detalle.append(["Factura", "Archivo", "De dónde salió", "Tamaño (bytes)"])
    for r in resultados:
        for a in r.get("archivos", []):
            detalle.append([r.get("factura"), a.get("nombre"), a.get("origen"), a.get("bytes")])
    leame = libro.create_sheet("LEAME")
    for linea in (
        "Qué es: la lista de los paquetes que armó el Motor de Glosas para radicar facturas (paso 2 de «Radicar facturas»).",
        f"De dónde sale: las facturas LISTAS del informe de Y: del {generado_en or '—'}; de cada una, lo del ZIP de net22 "
        "(pdf\\AAAA\\MM\\DD\\HUS…) y sus soportes de Y:. No se renombró nada.",
        "Cómo se usa: el radicador sube cada carpeta a la entidad, a mano (RF-10). Lo que diga REVISAR se mira antes.",
        "Nada de esto se envió a ninguna entidad.",
    ) + (("ESTO ES UN PILOTO CON UNA FACTURA FALSA (RF-04): NO SE RADICA.",) if piloto else ()):
        leame.append([linea])
    leame.column_dimensions["A"].width = 140
    destino_dia.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp.xlsx")
    libro.save(temporal)
    temporal.replace(ruta)
    return ruta


def _raiz_net22() -> str:
    try:
        from app.services.rips_localizador import raiz_facturacion_electronica

        return raiz_facturacion_electronica() or ""
    except Exception:  # noqa: BLE001
        return ""


def armar(
    entidad: str,
    mes: str,
    avance: Callable[[str], None] = lambda _t: None,
    hoy: Optional[date] = None,
    destino: Optional[Path] = None,
    raiz_net22: Optional[str] = None,
    contenido: Optional[dict] = None,
) -> dict:
    """Arma los paquetes de las facturas LISTAS de una entidad y un mes."""
    if not (entidad or "").strip() or not (mes or "").strip():
        raise ValueError("Escoja una entidad y un mes en el paso 1 para armar su paquete.")
    contenido = contenido if contenido is not None else rf.leer()
    if not contenido:
        raise RuntimeError(
            "Todavía no hay un informe de Y:. Actualícelo en «Radicación y plazos» y vuelva."
        )
    clave = rf._clave(entidad)
    filas = [
        f
        for f in contenido.get("filas", [])
        if f.get("estado") == rf.LISTA
        and rf._clave(f.get("entidad", "")) == clave
        and f.get("mes") == mes
    ]
    hoy = hoy or date.today()
    raiz_net22 = _raiz_net22() if raiz_net22 is None else raiz_net22
    base = destino or carpeta_paquetes()
    destino_seguro(base, _raices_de_origen(raiz_net22))
    destino_dia = base / sanitizar(entidad) / hoy.isoformat()
    if not filas:
        return {
            "entidad": entidad,
            "mes": mes,
            "facturas": 0,
            "armadas": 0,
            "ya_estaban": 0,
            "revisar": 0,
            "carpeta": str(destino_dia),
            "lista": None,
            "mensaje": "No hay facturas LISTAS de esa entidad en ese mes: no se armó nada.",
        }
    destino_dia.mkdir(parents=True, exist_ok=True)
    cache: dict = {}
    resultados = []
    for i, f in enumerate(filas, 1):
        avance(f"Armando {i} de {len(filas)}: {f.get('factura')}…")
        try:
            resultados.append(armar_factura(f, destino_dia, raiz_net22, cache))
        except OSError as e:
            logger.exception("[ARMAR] %s", f.get("factura"))
            resultados.append(
                {
                    "factura": f.get("factura"),
                    "estado": REVISAR,
                    "archivos": [],
                    "faltantes": [f"no se pudo armar ({e.strerror or e})"],
                    "notas": [],
                    "carpeta": "",
                }
            )
    avance("Escribiendo la lista para el radicador…")
    lista = escribir_lista(destino_dia, entidad, mes, resultados, contenido.get("generado_en"))
    return {
        "entidad": entidad,
        "mes": mes,
        "facturas": len(resultados),
        "armadas": sum(1 for r in resultados if r["estado"] in (ARMADA, REVISAR)),
        "ya_estaban": sum(1 for r in resultados if r["estado"] == YA_ESTABA),
        "revisar": sum(1 for r in resultados if r["estado"] == REVISAR),
        "sin_zip": sum(
            1
            for r in resultados
            if any(str(x).startswith("no se encontró el ZIP") for x in r.get("faltantes", []))
        ),
        "carpeta": str(destino_dia),
        "lista": str(lista),
        "mensaje": "",
    }


# ── El piloto con la factura falsa (RF-04) ─────────────────────────────────


def _pdf_falso(texto: str) -> bytes:
    return f"%PDF-1.4\n% {texto}\n% PILOTO: factura falsa, no se radica (RF-04)\n%%EOF\n".encode()


def armar_piloto(destino: Optional[Path] = None, hoy: Optional[date] = None) -> dict:
    """Una factura falsa de COOSALUD, armada con el mismo código del paso 2.

    Las fuentes falsas (una carpeta de Y: y el ZIP de net22) se crean en una
    carpeta temporal y se borran al terminar; el paquete queda en
    `…\\RADICACION\\PILOTO\\COOSALUD\\<fecha>`, con un LEAME que dice que es
    falsa. Se vuelve a armar cada vez."""
    hoy = hoy or date.today()
    base = destino or carpeta_paquetes()
    destino_seguro(base, _raices_de_origen(""))
    destino_dia = base / "PILOTO" / ENTIDAD_PILOTO / hoy.isoformat()
    previa = destino_dia / FACTURA_PILOTO
    if previa.exists() and _norm(previa).startswith(_norm(base / "PILOTO") + "/"):
        shutil.rmtree(previa)
    with tempfile.TemporaryDirectory(prefix="piloto_radicacion_") as tmp:
        y = Path(tmp, "Y", "1. COMPARTIDA", ENTIDAD_PILOTO, "ENV-000000", FACTURA_PILOTO)
        y.mkdir(parents=True)
        de_y = []
        for codigo, texto in (("HEV", "Resumen de atención"), ("EPI", "Epicrisis")):
            p = y / f"{codigo}_{NIT_HUS}_{FACTURA_PILOTO}.pdf"
            p.write_bytes(_pdf_falso(f"{texto} (PILOTO)"))
            de_y.append(str(p))
        raiz = Path(tmp, "net22")
        carpeta = raiz / "pdf" / f"{hoy:%Y}" / f"{hoy:%m}" / f"{hoy:%d}" / FACTURA_PILOTO
        carpeta.mkdir(parents=True)
        with zipfile.ZipFile(carpeta / f"{FACTURA_PILOTO}.zip", "w") as z:
            z.writestr(
                f"ad0{NIT_HUS}0002699999999.xml",
                "<AttachedDocument><!-- PILOTO: factura falsa, no se radica --></AttachedDocument>",
            )
            z.writestr(f"{FACTURA_PILOTO}.pdf", _pdf_falso("Factura PILOTO"))
            z.writestr(f"PDX_{NIT_HUS}_{FACTURA_PILOTO}.pdf", _pdf_falso("PDX (PILOTO)"))
            z.writestr(
                f"RIPS_{NIT_HUS}_{FACTURA_PILOTO}.json",
                json.dumps({"numFactura": FACTURA_PILOTO, "piloto": True}),
            )
            z.writestr(
                f"RIPS_CUV_{NIT_HUS}_{FACTURA_PILOTO}.json",
                json.dumps({"ResultState": True, "piloto": True}),
            )
        with zipfile.ZipFile(carpeta / "ArchivosAdicionales.zip", "w"):
            pass
        fila = {
            "factura": FACTURA_PILOTO,
            "entidad": ENTIDAD_PILOTO,
            "mes": hoy.strftime("%Y-%m"),
            "estado": rf.LISTA,
            "valor": 1000.0,
            "f_factura": hoy.isoformat(),
            "archivos": de_y,
        }
        destino_dia.mkdir(parents=True, exist_ok=True)
        resultado = armar_factura(fila, destino_dia, str(raiz), {})
    (destino_dia / "LEAME_PILOTO.txt").write_text(
        "PILOTO — FACTURA FALSA (RF-04).\r\n"
        f"La factura {FACTURA_PILOTO} de {ENTIDAD_PILOTO} no existe: el motor la inventó para "
        "medir el paso 2 de «Radicar facturas» (armar el paquete).\r\n"
        "No se radica ante ninguna entidad, ni por portal ni por correo.\r\n",
        encoding="utf-8",
    )
    lista = escribir_lista(
        destino_dia,
        ENTIDAD_PILOTO,
        fila["mes"],
        [resultado],
        datetime.now().isoformat(),
        piloto=True,
    )
    return {
        "factura": FACTURA_PILOTO,
        "entidad": ENTIDAD_PILOTO,
        "estado": resultado["estado"],
        "archivos": [a["nombre"] for a in resultado["archivos"]],
        "carpeta": str(destino_dia),
        "lista": str(lista),
    }


# ── El armado en segundo plano, con su avance (mandamiento 6) ────────────

_LOCK = threading.Lock()
_ESTADO: dict = {
    "estado": "LIBRE",
    "avance": "",
    "resultado": None,
    "error": None,
    "inicio": None,
    "fin": None,
    "quien": None,
}


def estado_actual() -> dict:
    with _LOCK:
        return dict(_ESTADO)


def _avance(texto: str) -> None:
    with _LOCK:
        _ESTADO["avance"] = texto


def _trabajar(entidad: str, mes: str) -> None:
    t0 = time.time()
    try:
        resultado = armar(entidad, mes, _avance)
        with _LOCK:
            _ESTADO.update(
                estado="LISTO",
                avance=f"Listo en {round(time.time() - t0)} s",
                resultado=resultado,
                fin=datetime.now().isoformat(timespec="seconds"),
            )
    except Exception as e:  # noqa: BLE001 — el error se muestra en la pantalla
        logger.exception("[ARMAR] falló")
        with _LOCK:
            _ESTADO.update(
                estado="ERROR",
                avance="",
                error=str(e),
                fin=datetime.now().isoformat(timespec="seconds"),
            )


def iniciar(entidad: str, mes: str, quien: str) -> dict:
    """Arranca el armado en segundo plano, si no hay otro corriendo."""
    with _LOCK:
        if _ESTADO["estado"] == "ARMANDO":
            return dict(_ESTADO)
        _ESTADO.update(
            estado="ARMANDO",
            avance="Empezando…",
            resultado=None,
            error=None,
            inicio=datetime.now().isoformat(timespec="seconds"),
            fin=None,
            quien=quien,
            entidad=entidad,
            mes=mes,
        )
    threading.Thread(target=_trabajar, args=(entidad, mes), daemon=True).start()
    return estado_actual()


def ultima_lista() -> Optional[Path]:
    """La lista del último armado, si sigue en su sitio (para bajarla)."""
    r = (estado_actual().get("resultado") or {}).get("lista")
    if not r:
        return None
    p = Path(r)
    base = carpeta_paquetes()
    if p.is_file() and _norm(p).startswith(_norm(base) + "/"):
        return p
    return None
