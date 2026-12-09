"""El CUV y el RIPS de una factura, para el portal que los pide (P-263, GENESIS).

GENESIS (PROTEGER EPS) pide en «Gestionar Glosa» el CUV y el .json del RIPS de la
factura. El 25-11-2026 el robot los recibió a mano, con su ruta de Z: (`--cuv-de` y
`--json` de `tools/responder_glosas_genesis.py`). Desde la ventana de «Marcar radicada»
los busca el motor (Yesid, 09-12-2026, G-73: «Se construye, como el de Horus»):

1. en el servidor de radicación, con el índice de soportes: es lo que se le radicó a la
   entidad;
2. si ahí no están los dos, en la carpeta de la factura del servidor de facturación
   electrónica (net22), en los meses de la glosa (`bandeja_glosas.periodos_de_la_glosa`).

Los dos tienen que salir de la MISMA carpeta: el CUV es la validación de ESE RIPS. Si en
una carpeta hay dos RIPS o dos resultados del validador, o la factura los tiene en más
de una carpeta, el motor no escoge: lo dice, y el robot deja la glosa para una persona.

Qué es cada archivo lo dice su nombre, no el tipo del índice: el índice toma por RIPS
cualquier .json que no diga «CUV», y el resultado del validador que se usó el 25-11 se
llamaba `ResultadosDoker_HUS574344_….json`. El motor solo da las rutas; el CUV lo lee el
robot en el PC (`responder_glosas_genesis.leer_cuv`), que es quien abre el share.
"""

from __future__ import annotations

import logging
import ntpath
import re
import threading
from typing import Any, Iterable

logger = logging.getLogger("motor_glosas.cuv_y_rips")

#: El resultado del validador del Ministerio, que trae el CUV: «ResultadosMSPS…»,
#: «ResultadosDoker…» o un «…CUV….json» (`HUS468334_CUV.json` en el de radicación).
_RE_CUV = re.compile(r"^(?:resultados(?:msps|doker)[^/\\]*|[^/\\]*cuv[^/\\]*)\.json$", re.I)
#: El RIPS: «Rips_HUS574344.json» (o con espacio o guion) o «HUS574344.json».
_RE_RIPS = re.compile(r"^(?:rips[_\- ][^/\\]*|hus\d+)\.json$", re.I)
_RE_FACTURA_EN_EL_NOMBRE = re.compile(r"HUS0*(\d+)", re.I)
_RE_JSON = re.compile(r"^[^/\\]+\.json$", re.I)

#: Lo que se espera a los dos servidores (son discos de red) antes de decir que no
#: respondieron. El robot espera la respuesta del motor; la ventana no.
ESPERA_S = 15.0

DE_RADICACION = "el servidor de radicación (índice de soportes)"
DE_FACTURACION = "el servidor de facturación electrónica (net22)"


def es_el_cuv(nombre: str) -> bool:
    """¿Es el resultado del validador (el que trae el CUV)?"""
    return bool(_RE_CUV.match(nombre or ""))


def es_el_rips(nombre: str) -> bool:
    """¿Es el .json del RIPS? Nunca el del validador ni lo que se le envió."""
    return bool(_RE_RIPS.match(nombre or "")) and not es_el_cuv(nombre)


def _numero(factura: Any) -> str:
    from app.services.soportes_autodiscovery_service import normalizar_factura

    return normalizar_factura(str(factura or ""))


def _de_la_factura(nombre: str, numero: str) -> bool:
    """Un archivo que nombra OTRA factura no es de esta (sin número, se le cree a la
    carpeta)."""
    m = _RE_FACTURA_EN_EL_NOMBRE.search(nombre)
    return m is None or m.group(1) == numero


def par_de_una_carpeta(rutas: Iterable[str], numero: str) -> tuple[str, str, str]:
    """(cuv, rips, problema) con los archivos de UNA carpeta. Lo que falta va vacío."""
    cuvs: dict[str, str] = {}
    ripss: dict[str, str] = {}
    for ruta in rutas:
        nombre = ntpath.basename(str(ruta))
        if not _de_la_factura(nombre, numero):
            continue
        if es_el_cuv(nombre):
            cuvs.setdefault(nombre.lower(), str(ruta))
        elif es_el_rips(nombre):
            ripss.setdefault(nombre.lower(), str(ruta))
    for cuales, que in ((cuvs, "resultados del validador (CUV)"), (ripss, "RIPS")):
        if len(cuales) > 1:
            nombres = ", ".join(sorted(ntpath.basename(v) for v in cuales.values()))
            return "", "", f"hay {len(cuales)} {que} en la misma carpeta ({nombres})"
    return next(iter(cuvs.values()), ""), next(iter(ripss.values()), ""), ""


def _lo_que_falta(cuv: str, rips: str) -> str:
    if not cuv and not rips:
        return "ni el CUV ni el RIPS"
    return "el RIPS (.json), pero no el CUV" if rips else "el CUV, pero no el RIPS (.json)"


def _elegir(carpetas: dict[str, list[str]], numero: str, donde: str) -> dict:
    """El par de una sola carpeta, o por qué no hay uno solo."""
    pares, dudas, a_medias = [], [], []
    for carpeta, rutas in carpetas.items():
        cuv, rips, problema = par_de_una_carpeta(rutas, numero)
        if problema:
            dudas.append(f"{problema}: {carpeta}")
        elif cuv and rips:
            pares.append((carpeta, cuv, rips))
        elif cuv or rips:
            a_medias.append(f"{carpeta} tiene {_lo_que_falta(cuv, rips)}")
    if dudas:
        return {"problema": f"En {donde} {dudas[0]}. El motor no escoge."}
    if len(pares) > 1:
        lista = "; ".join(p[0] for p in pares)
        return {
            "problema": (
                f"La factura tiene el CUV y el RIPS en {len(pares)} carpetas de {donde} "
                f"({lista}). El motor no escoge."
            )
        }
    if pares:
        _, cuv, rips = pares[0]
        return {"cuv": cuv, "rips": rips, "fuente": donde}
    if a_medias:
        return {"problema": f"En {donde} " + "; ".join(a_medias[:2]) + "."}
    return {"problema": f"En {donde} no están el CUV ni el RIPS de la factura."}


def del_servidor_de_radicacion(factura: str) -> dict:
    """El par del índice de soportes, agrupado por carpeta."""
    from app.services.bandeja_glosas import _filas_del_indice

    carpetas: dict[str, list[str]] = {}
    for fila in _filas_del_indice(factura):
        ruta = str(fila.get("ruta") or "")
        if ruta and _RE_JSON.match(ntpath.basename(ruta)):
            carpetas.setdefault(ntpath.dirname(ruta), []).append(ruta)
    return _elegir(carpetas, _numero(factura), DE_RADICACION)


def del_servidor_de_facturacion(factura: str, periodos: list[str]) -> dict:
    """El par de la carpeta de la factura en net22, mes por mes (como el RIPS de
    `bandeja_glosas._del_servidor_de_facturacion`)."""
    from app.services.fechas_declaradas_factura import _archivos_en
    from app.services.rips_localizador import carpetas_candidatas

    if not periodos:
        return {
            "problema": (
                f"En {DE_FACTURACION} no se buscó: la glosa no tiene fecha de radicación ni "
                "de recepción, y sin ellas no se sabe en qué mes."
            )
        }
    carpetas: dict[str, list[str]] = {}
    for periodo in periodos:
        candidatas, _, problema = carpetas_candidatas(
            factura, f"{periodo[:4]}-{periodo[4:]}-01", meses_alrededor=0
        )
        if problema:
            return {"problema": f"En {DE_FACTURACION}: {problema}"}
        for carpeta in candidatas:
            try:
                if not carpeta.is_dir():
                    continue
            except (
                OSError
            ):  # adorno: una carpeta que no se deja mirar se salta; se buscan las demás
                continue
            hallados = [str(h) for h in _archivos_en(carpeta, _RE_JSON)]
            if hallados:
                carpetas[str(carpeta)] = hallados
    if not carpetas:
        return {
            "problema": (
                f"En {DE_FACTURACION} no está la carpeta de la factura (se miraron los meses "
                f"{', '.join(periodos)})."
            )
        }
    return _elegir(carpetas, _numero(factura), DE_FACTURACION)


def buscar(factura: str, periodos: list[str]) -> dict:
    """{"cuv", "rips", "fuente", "problema"}: primero el de radicación; si ahí no está el
    par, net22. Si no está en ninguno, `problema` dice qué se encontró en cada uno."""
    if not str(factura or "").strip():
        return {"cuv": "", "rips": "", "fuente": "", "problema": "La glosa no tiene factura."}
    vistos = []
    for leer in (
        lambda: del_servidor_de_radicacion(factura),
        lambda: del_servidor_de_facturacion(factura, periodos),
    ):
        hallado = leer()
        if hallado.get("cuv") and hallado.get("rips"):
            return {**hallado, "problema": ""}
        vistos.append(hallado.get("problema") or "")
        if "no escoge" in vistos[-1]:
            break  # hay más de uno: se para aquí, aunque el otro servidor tenga uno
    return {"cuv": "", "rips": "", "fuente": "", "problema": " ".join(v for v in vistos if v)}


def de_la_glosa(glosa: Any, espera_s: float = ESPERA_S) -> dict:
    """El CUV y el RIPS de la factura de la glosa, sin colgar al que pregunta: si los
    servidores no contestan en `espera_s`, lo dice."""
    from app.services.bandeja_glosas import periodos_de_la_glosa

    factura = str(getattr(glosa, "factura", "") or "")
    resultado: list[dict] = []

    def _leer() -> None:
        try:
            resultado.append(buscar(factura, periodos_de_la_glosa(glosa)))
        except Exception as e:  # noqa: BLE001 — el robot recibe el porqué y no radica
            logger.exception(f"Factura {factura}: el CUV y el RIPS")
            resultado.append(
                {"cuv": "", "rips": "", "fuente": "", "problema": f"No se pudieron buscar: {e}"}
            )

    hilo = threading.Thread(target=_leer, name="cuv-y-rips", daemon=True)
    hilo.start()
    hilo.join(espera_s)
    if not resultado:
        return {
            "cuv": "",
            "rips": "",
            "fuente": "",
            "problema": "Los servidores de la factura no respondieron a tiempo.",
        }
    return resultado[0]
