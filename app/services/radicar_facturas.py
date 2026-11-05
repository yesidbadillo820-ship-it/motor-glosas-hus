"""Radicar facturas, paso 1: Revisar (04-11-2026, RF-10 y RF-11).

Yesid, 04-11-2026, a las preguntas del camino de la página: «Un solo flujo de 4
pasos. Recomiendo esto 100%» (1. Revisar → 2. Armar paquete → 3. Radicar → 4.
Seguimiento) y, para el primero, «Escoger entidad/mes y ver facturas LISTA o NO
LISTA con el porqué».

De dónde sale cada fila: del último «Informe de lo radicado en Y:»
(`informe_radicacion_y.armar_informe`). Al generarlo, `guardar(datos)` deja en
`data/informes_radicacion_y/revisar.json` las facturas que faltan por radicar:
- las de la carpeta de Facturación del mes («1. COMPARTIDA»): pendientes;
- las de «Con inconvenientes»: les falta un soporte médico (RF-11);
- las de las carpetas de manejo interno de la raíz de Y: (RF-11);
- las expedidas en net22 que todavía no tienen carpeta en Y:.
Las radicadas no entran.

LISTA quiere decir lo mismo que en el informe: pendiente, completa y a tiempo
(`informe_radicacion_y.veredicto_antes_de_radicar`). Todo lo demás es NO LISTA y
dice por qué, con las mismas palabras del informe (mandamiento 10: cada motivo
se rastrea hasta su hoja del Excel).

La entidad es la del informe: la del DGH; sin ella, la de la carpeta de Y: o la
del XML de la factura. El mes es el de la carpeta de Y: («11. NOVIEMBRE 2026 -
SOPORTES RADICACION»); sin carpeta de mes, el de la factura.

La pantalla no recibe rutas del disco, como en la bandeja: dice en palabras
dónde está la factura. Las rutas se quedan en el archivo, para el paso 2.
"""

from __future__ import annotations

import json
import re
import threading
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

from app.services import informe_radicacion_y as inf

LISTA = "LISTA"
NO_LISTA = "NO LISTA"
SIN_MES = "sin-mes"

_RE_MES_ANIO = re.compile(r"^\s*([A-Z]+)\s+(\d{4})\s*$")
# Después de quitarle las tildes y pasarlo a mayúsculas: «SEPTIEMBRE (SIN ANO)».
_RE_MES_SIN_ANIO = re.compile(r"^\s*([A-Z]+)\s+\(SIN ANO\)\s*$")
_RE_FUERA = re.compile(r"\(fuera de las carpetas de mes:\s*(.*)\)\s*$")

_cache: dict[str, Any] = {"mtime": None, "contenido": None}
_lock = threading.Lock()


def ruta() -> Path:
    return inf.carpeta_informes() / "revisar.json"


def _a_fecha(v: Any) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, str) and v.strip():
        try:
            return datetime.fromisoformat(v.strip()[:19]).date()
        except ValueError:
            return None
    return None


def mes_clave(mes_texto: str, *fechas: Any) -> str:
    """«2026-11» del mes de la carpeta de Y:; sin carpeta de mes, el de la
    primera fecha que haya. Sin nada, «sin-mes»."""
    texto = inf._sin_tildes(mes_texto or "").upper()
    m = _RE_MES_ANIO.match(texto)
    if m and m.group(1) in inf._MESES:
        return f"{m.group(2)}-{inf._MESES.index(m.group(1)) + 1:02d}"
    sin_anio = _RE_MES_SIN_ANIO.match(texto)
    dias = [d for d in (_a_fecha(f) for f in fechas) if d]
    if sin_anio and sin_anio.group(1) in inf._MESES and dias:
        # «9.SEPTIEMBRE» no dice el año: el de la factura.
        return f"{dias[0].year}-{inf._MESES.index(sin_anio.group(1)) + 1:02d}"
    if dias:
        return f"{dias[0].year}-{dias[0].month:02d}"
    return SIN_MES


def mes_texto(clave: str) -> str:
    if clave == SIN_MES or not re.match(r"^\d{4}-\d{2}$", clave or ""):
        return "Sin mes"
    anio, mes = clave.split("-")
    return f"{inf._MESES[int(mes) - 1]} {anio}"


def _motivos(veredicto: str) -> list[str]:
    return [p.strip() for p in str(veredicto or "").split(";") if p.strip()]


def _donde(estado: str, mes: str) -> str:
    if estado == inf.ESTADO_SIN_LLEGAR:
        return "En net22: Facturación no ha dejado sus soportes en Y:"
    if estado == inf.ESTADO_CON_INCONVENIENTES:
        return "En Y:, en «Con inconvenientes»"
    if estado == inf.ESTADO_PENDIENTE:
        return f"En Y:, en la carpeta de Facturación de {mes}"
    fuera = _RE_FUERA.search(mes or "")
    if fuera:
        return f"En Y:, en «{fuera.group(1)}», fuera de las carpetas de mes"
    return "En Y:, fuera de las carpetas de mes"


def _iso(v: Any) -> Optional[str]:
    d = _a_fecha(v)
    return d.isoformat() if d else None


def filas_por_radicar(datos: dict) -> list[dict]:
    """Las facturas que faltan por radicar, con su LISTA / NO LISTA y el porqué."""
    salida: list[dict] = []
    for x in list(datos.get("facturas", [])) + list(datos.get("fuera_del_periodo", [])):
        estado = x.get("estado_radicacion") or ""
        if estado == inf.ESTADO_RADICADA or not estado:
            continue
        veredicto = str(x.get("veredicto") or "")
        lista = estado == inf.ESTADO_PENDIENTE and veredicto.startswith(inf.LISTA_PARA_RADICAR)
        if lista:
            # Lo que sigue a «LISTA PARA RADICAR» es una nota, no un motivo.
            nota = veredicto[len(inf.LISTA_PARA_RADICAR) :].strip(" ()")
            motivos = [nota] if nota else []
        elif veredicto:
            motivos = _motivos(veredicto)
        else:
            por_que = str(x.get("por_que_estado") or "")
            motivos = [por_que[:1].upper() + por_que[1:]] if por_que else []
        f_factura = x.get("f_factura") or x.get("f_expedicion")
        salida.append(
            {
                "factura": x.get("factura", ""),
                "entidad": (x.get("entidad") or "(sin entidad)").strip(),
                "mes": mes_clave(x.get("mes", ""), f_factura),
                "estado": LISTA if lista else NO_LISTA,
                "motivos": motivos,
                "situacion": estado,
                "donde": _donde(estado, x.get("mes", "")),
                "valor": x.get("valor") if x.get("valor") is not None else x.get("valor_xml"),
                "f_factura": _iso(f_factura),
                "dias_desde_factura": x.get("dias_desde_factura"),
                "codigos": x.get("codigos", ""),
                "falta_en_net22": x.get("falta_en_net22", ""),
                # Para el paso 2 (armar el paquete). Nunca sale a la pantalla.
                "carpeta": x.get("carpeta", ""),
                "carpeta_net22": x.get("carpeta_net22", ""),
                "archivos": list(x.get("archivos") or []),
            }
        )
    for x in datos.get("sin_llegar_a_y", []):
        if x.get("estado") != inf.ESTADO_SIN_LLEGAR:
            continue  # radicada en el DGH aunque no tenga carpeta en Y:
        f_factura = x.get("f_expedicion")
        mes = mes_clave("", f_factura)
        if mes == SIN_MES and re.match(r"^\d{6}$", str(x.get("mes_expedicion") or "")):
            m = str(x["mes_expedicion"])
            mes = f"{m[:4]}-{m[4:]}"
        salida.append(
            {
                "factura": x.get("factura", ""),
                "entidad": (x.get("entidad") or "(sin entidad)").strip(),
                "mes": mes,
                "estado": NO_LISTA,
                "motivos": _motivos(x.get("veredicto", "")),
                "situacion": inf.ESTADO_SIN_LLEGAR,
                "donde": _donde(inf.ESTADO_SIN_LLEGAR, ""),
                "valor": x.get("valor_xml"),
                "f_factura": _iso(f_factura),
                "dias_desde_factura": x.get("dias_desde_factura"),
                "codigos": "",
                "falta_en_net22": x.get("falta_en_net22", ""),
                "carpeta": "",
                "carpeta_net22": x.get("carpeta_net22", ""),
            }
        )
    salida.sort(key=lambda f: (f["entidad"], f["mes"], f["factura"]))
    return salida


def radicadas_del_informe(datos: dict) -> dict[str, dict]:
    """Las facturas que el informe ya tiene por radicadas, por su clave (los
    dígitos sin ceros), con el porqué y la fecha del DGH si la hay.

    Para el paso 3 (04-11-2026): la marca del radicador queda «según el
    radicador» hasta que el informe la vea radicada por una de sus tres
    razones (RF-07): la fecha del DGH, la carpeta de la entidad en Y: o el «OK»
    del envío."""
    salida: dict[str, dict] = {}
    for x in list(datos.get("facturas", [])) + list(datos.get("fuera_del_periodo", [])):
        if x.get("estado_radicacion") != inf.ESTADO_RADICADA:
            continue
        clave = inf.clave_factura(x.get("factura"))
        if clave:
            salida[clave] = {
                "por_que": str(x.get("por_que_estado") or ""),
                "f_radicacion": _iso(x.get("f_radicacion")),
            }
    for x in datos.get("sin_llegar_a_y", []):
        if not str(x.get("estado") or "").startswith(inf.ESTADO_RADICADA):
            continue
        clave = inf.clave_factura(x.get("factura"))
        if clave and clave not in salida:
            salida[clave] = {
                "por_que": "el DGH tiene la fecha de radicación (no tiene carpeta en Y:)",
                "f_radicacion": _iso(x.get("f_radicacion")),
            }
    return salida


def guardar(datos: dict, destino: Optional[Path] = None) -> int:
    """Deja en disco las facturas por radicar del informe que se acaba de armar
    y, aparte, las que ya ve radicadas (para el paso 3)."""
    filas = filas_por_radicar(datos)
    destino = destino or ruta()
    destino.parent.mkdir(parents=True, exist_ok=True)
    contenido = {
        "generado_en": datetime.now().isoformat(timespec="seconds"),
        "filas": filas,
        "radicadas": radicadas_del_informe(datos),
    }
    temporal = destino.with_suffix(".tmp")
    temporal.write_text(json.dumps(contenido, ensure_ascii=False, default=str), encoding="utf-8")
    temporal.replace(destino)
    return len(filas)


def leer(origen: Optional[Path] = None) -> Optional[dict]:
    """Lo guardado del último informe, o None si todavía no hay ninguno. Se
    vuelve a leer solo si el archivo cambió."""
    origen = origen or ruta()
    try:
        mtime = origen.stat().st_mtime
    except OSError:
        return None
    with _lock:
        if _cache["mtime"] == (str(origen), mtime) and _cache["contenido"] is not None:
            return _cache["contenido"]
        try:
            contenido = json.loads(origen.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        _cache.update(mtime=(str(origen), mtime), contenido=contenido)
        return contenido


def _clave(nombre: str) -> str:
    return inf.clave_entidad(nombre or "")


def opciones(contenido: Optional[dict]) -> dict:
    """Las entidades y los meses que se pueden escoger, con cuántas facturas
    tiene cada uno y cuántas están listas."""
    if not contenido:
        return {"hay_informe": False, "generado_en": None, "entidades": [], "meses": []}
    filas = contenido.get("filas", [])
    ent_n: Counter = Counter()
    ent_listas: Counter = Counter()
    mes_n: Counter = Counter()
    mes_listas: Counter = Counter()
    for f in filas:
        ent_n[f["entidad"]] += 1
        mes_n[f["mes"]] += 1
        if f["estado"] == LISTA:
            ent_listas[f["entidad"]] += 1
            mes_listas[f["mes"]] += 1
    return {
        "hay_informe": True,
        "generado_en": contenido.get("generado_en"),
        "entidades": [
            {"nombre": e, "facturas": n, "listas": ent_listas[e]}
            for e, n in sorted(ent_n.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
        # El más nuevo primero; «Sin mes», al final.
        "meses": [
            {"clave": m, "texto": mes_texto(m), "facturas": mes_n[m], "listas": mes_listas[m]}
            for m in sorted((m for m in mes_n if m != SIN_MES), reverse=True)
            + ([SIN_MES] if SIN_MES in mes_n else [])
        ],
    }


_PUBLICOS = (
    "factura",
    "entidad",
    "mes",
    "estado",
    "motivos",
    "situacion",
    "donde",
    "valor",
    "f_factura",
    "dias_desde_factura",
    "codigos",
    "falta_en_net22",
)


def revisar(contenido: Optional[dict], entidad: str = "", mes: str = "", tope: int = 3000) -> dict:
    """Las facturas de esa entidad y ese mes (vacío = todas), LISTAS primero."""
    if not contenido:
        return {
            "hay_informe": False,
            "generado_en": None,
            "entidad": entidad,
            "mes": mes,
            "totales": {
                "facturas": 0,
                "listas": 0,
                "no_listas": 0,
                "valor": 0.0,
                "valor_listas": 0.0,
            },
            "filas": [],
            "recortadas": 0,
        }
    clave = _clave(entidad) if entidad.strip() else ""
    elegidas = [
        f
        for f in contenido.get("filas", [])
        if (not clave or _clave(f["entidad"]) == clave) and (not mes or f["mes"] == mes)
    ]
    elegidas.sort(key=lambda f: (f["estado"] != LISTA, f["factura"]))
    listas = [f for f in elegidas if f["estado"] == LISTA]
    totales = {
        "facturas": len(elegidas),
        "listas": len(listas),
        "no_listas": len(elegidas) - len(listas),
        "valor": float(sum(f.get("valor") or 0 for f in elegidas)),
        "valor_listas": float(sum(f.get("valor") or 0 for f in listas)),
    }
    return {
        "hay_informe": True,
        "generado_en": contenido.get("generado_en"),
        "entidad": entidad,
        "mes": mes,
        "totales": totales,
        "filas": [{k: f.get(k) for k in _PUBLICOS} for f in elegidas[:tope]],
        "recortadas": max(0, len(elegidas) - tope),
    }
