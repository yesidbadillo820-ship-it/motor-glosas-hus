"""Núcleo del validador ADRES/FURIPS, compartido por sus dos entradas.

Hasta el 13-08-2026 este código vivía dentro de `validador-adres/app.py`, la
aplicación aparte que el auditor levanta en el puerto 8010 con un doble clic.
Funciona bien, pero obliga a arrancar un segundo programa y a manejar dos
ventanas: por eso Yesid pidió que la validación viva DENTRO del portal, donde
ya está trabajando y donde ya hay sesión y control de roles.

La orquestación se movió acá para que las dos entradas —la app aparte y el
portal— llamen al MISMO código. Duplicarla habría significado que cada
corrección hay que hacerla dos veces, y que tarde o temprano las dos
versiones digan cosas distintas sobre la misma factura.

Lo que hace, en orden: descubre los FURIPS 1 y 2 y los soportes de lo que se
subió, valida la malla de la Circular 022/2023 factura por factura, cruza
cada soporte contra lo declarado, y deja el resultado listo para el informe
en Excel.

El trabajo corre en segundo plano y se consulta por su identificador: una
validación de un paquete grande tarda minutos y el navegador no puede quedar
esperando.
"""

from __future__ import annotations

import logging
import sys
import tempfile
import threading
import time
import uuid
import zipfile
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger("motor_glosas")

# ── Límites de lo que se acepta subir ────────────────────────────────────
# El tope de tamaño y la lista de extensiones son la primera defensa: al
# validador llegan paquetes del servidor de facturación y no tiene por qué
# recibir ejecutables ni archivos de cientos de megas.
MAX_MB_ARCHIVO = 500
EXT_PERMITIDAS = frozenset({".txt", ".zip", ".json", ".xml", ".pdf"})
MAX_TRABAJOS_VIVOS = 20
# Hasta dónde se conservan las subcarpetas de lo que se sube (ver
# `ruta_para_guardar`): el tope de Windows es 260.
MAX_LETRAS_RUTA = 220

DIR_TRABAJOS = Path(tempfile.gettempdir()) / "validador_adres_web"
DIR_TRABAJOS.mkdir(parents=True, exist_ok=True)

NOMBRE_INFORME = "INFORME_VALIDACION_FURIPS.xlsx"

# Entre VALIDANDO y LISTO: las facturas ya se validaron y se está armando el
# Excel. La pantalla lo muestra con su mensaje, como cualquier estado en curso.
ESTADO_ARMANDO = "ARMANDO"
# El motor guarda las últimas validaciones y se reinicia a diario: cuando ya
# no está, la pantalla tiene que decir qué hacer, no solo que no está.
MENSAJE_YA_NO_ESTA = (
    "Esa validación ya no está disponible. Vuelva a subir los archivos y valide otra vez."
)
MENSAJE_FURIPS_VACIO = (
    "Los FURIPS que subió no traen ninguna reclamación: están vacíos. "
    "Revise que sean los TXT que generó el sistema y vuelva a subirlos."
)

_trabajos: dict[str, dict] = {}
_lock = threading.Lock()


def _motor():
    """Carga el validador FURIPS, que vive fuera del paquete `app`."""
    raiz = Path(__file__).resolve().parent.parent.parent
    ruta = str(raiz / "tools" / "adres")
    if ruta not in sys.path:
        sys.path.insert(0, ruta)
    import validar_furips as vf

    return vf


# ── Trabajos ─────────────────────────────────────────────────────────────


def crear_trabajo(quien: str = "") -> tuple[str, Path]:
    """Reserva un identificador y su carpeta de trabajo.

    `quien`: el correo de quien la pidió. Sirve para que las validaciones de
    los demás no le borren la suya (ver `_limpiar_viejos`).
    """
    trabajo_id = uuid.uuid4().hex[:12]
    carpeta = DIR_TRABAJOS / trabajo_id
    carpeta.mkdir(parents=True, exist_ok=True)
    with _lock:
        _trabajos[trabajo_id] = {
            "estado": "EN_COLA",
            "progreso": 0,
            "total": 0,
            "mensaje": "Preparando la validación…",
            "resultados": [],
            "obs": [],
            "resumen": [],
            "creado": time.time(),
            "quien": (quien or "").strip().lower(),
        }
    # Se barre DESPUÉS de insertar: así el tope se cumple exacto. Barriendo
    # antes siempre quedaba uno de más.
    _limpiar_viejos()
    return trabajo_id, carpeta


def estado(trabajo_id: str) -> dict | None:
    with _lock:
        tr = _trabajos.get(trabajo_id)
        return dict(tr) if tr else None


def descartar_trabajo(trabajo_id: str) -> None:
    """Saca de la memoria un trabajo que no llegó a arrancar."""
    with _lock:
        _trabajos.pop(trabajo_id, None)


def carpeta_de(trabajo_id: str) -> Path:
    return DIR_TRABAJOS / trabajo_id


def ruta_informe(trabajo_id: str) -> Path:
    return carpeta_de(trabajo_id) / NOMBRE_INFORME


HORAS_HUERFANO = 24


def _los_que_sobran(max_trabajos: int) -> list[str]:
    """Qué trabajos se van cuando hay más del tope. Se llama con el candado.

    Se van los más viejos, pero **la validación más reciente de cada persona
    se queda**: en la prueba del 11-11-2026, veinte validaciones de otra
    persona le borraron al gestor la suya, con el botón «Bajar el Excel»
    todavía en pantalla. Solo si las protegidas no caben (más personas que el
    tope) se van también, las más viejas primero: el tope del disco manda.
    """
    if len(_trabajos) <= max_trabajos:
        return []
    por_edad = sorted(_trabajos, key=lambda k: _trabajos[k]["creado"])
    ultima_de: dict[str, str] = {}
    for k in por_edad:
        quien = _trabajos[k].get("quien") or ""
        if quien:
            ultima_de[quien] = k
    protegidas = set(ultima_de.values())
    sobran = len(_trabajos) - max_trabajos
    se_van = [k for k in por_edad if k not in protegidas][:sobran]
    if len(se_van) < sobran:
        se_van += [k for k in por_edad if k in protegidas][: sobran - len(se_van)]
    return se_van


def _limpiar_viejos(max_trabajos: int = MAX_TRABAJOS_VIVOS) -> None:
    """Conserva solo los últimos trabajos, en memoria y en disco.

    Sin esto, el disco del PC de cartera se llena con los paquetes de cada
    validación: son ZIP de facturación con PDF adentro.

    Barre DOS cosas. Los trabajos de más de esta corrida, y los huérfanos:
    las carpetas que dejó un arranque anterior del motor. El motor del
    hospital se reinicia a diario —hay un vigilante que lo levanta—, y en
    cada arranque la memoria de trabajos vuelve a cero mientras las carpetas
    siguen ahí. Sin este barrido no se borraban nunca.
    """
    import shutil

    with _lock:
        vivos = set(_trabajos)
        viejos = _los_que_sobran(max_trabajos)
        for k in viejos:
            _trabajos.pop(k, None)
            vivos.discard(k)

    for k in viejos:
        shutil.rmtree(DIR_TRABAJOS / k, ignore_errors=True)

    limite = time.time() - HORAS_HUERFANO * 3600
    try:
        for carpeta in DIR_TRABAJOS.iterdir():
            if not carpeta.is_dir() or carpeta.name in vivos:
                continue
            try:
                if carpeta.stat().st_mtime < limite:
                    shutil.rmtree(carpeta, ignore_errors=True)
            except OSError:
                continue  # adorno: limpiar trabajos viejos: si una carpeta no se deja borrar, se intenta la próxima vez
    except OSError:
        pass  # adorno: limpiar trabajos viejos: si no se puede, se intenta la próxima vez


# ── Entrada de archivos ──────────────────────────────────────────────────


def extension_permitida(nombre: str) -> bool:
    return Path(nombre or "").suffix.lower() in EXT_PERMITIDAS


def extraer_zip_seguro(ruta_zip: Path, destino: Path) -> int:
    """Descomprime dentro de `destino` y nunca fuera.

    Un ZIP puede traer rutas como `../../etc/passwd` (zip-slip). Se resuelve
    cada destino y se descarta lo que se salga de la carpeta del trabajo.
    """
    n = 0
    destino_abs = destino.resolve()
    with zipfile.ZipFile(ruta_zip) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            salida = (destino / info.filename).resolve()
            # Con `relative_to` y no comparando el comienzo del texto: así
            # «…/abc_otra/x» no pasa por estar «dentro» de «…/abc».
            try:
                salida.relative_to(destino_abs)
                dentro = True
            except ValueError:
                dentro = False
            if not dentro:
                logger.warning(
                    f"[VALIDADOR-ADRES] entrada de ZIP fuera de la carpeta: {info.filename}"
                )
                continue
            salida.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as origen, open(salida, "wb") as fh:
                fh.write(origen.read())
            n += 1
    return n


def ruta_para_guardar(destino: Path, nombre_del_cliente: str, con_carpetas: bool = False) -> Path:
    """Dónde se guarda una subida, sin salirse de `destino` ni pisar otra.

    El nombre lo pone el navegador. Con `con_carpetas`, si trae carpetas
    («AGOSTO/HUS123/Rips.json», como al escoger una carpeta completa) se
    conservan: así dos archivos que se llaman igual en subcarpetas distintas
    no se pisan —en la prueba del 11-11-2026 el informe traía solo el último y
    decía que había revisado dos—. Se descartan los tramos que suben («..»),
    las unidades («C:») y lo que quede fuera de la carpeta del trabajo. Sin
    `con_carpetas` se usa solo el último tramo, como siempre.

    Si ya hay un archivo con ese nombre en ese sitio, se guarda como
    «nombre (2).json».
    """
    tramos = [x for x in (nombre_del_cliente or "").replace("\\", "/").split("/") if x]
    tramos = [x for x in tramos if x not in (".", "..") and not x.endswith(":")]
    if not tramos:
        tramos = ["archivo"]
    if not con_carpetas:
        tramos = tramos[-1:]
    ruta = destino.joinpath(*tramos)
    destino_abs = destino.resolve()
    try:
        ruta.resolve().relative_to(destino_abs)
    except ValueError:
        ruta = destino / tramos[-1]
    # Windows no abre rutas de más de 260 letras, y la carpeta temporal del
    # motor ya gasta unas 70. Si con las subcarpetas se pasa, va sin ellas: el
    # archivo se revisa igual y lo único que se pierde es su carpeta en el Excel.
    if len(str(ruta)) > MAX_LETRAS_RUTA:
        ruta = destino / tramos[-1]
    ruta.parent.mkdir(parents=True, exist_ok=True)
    n = 2
    base = ruta
    while ruta.exists():
        ruta = base.with_name(f"{base.stem} ({n}){base.suffix}")
        n += 1
    return ruta


# ── Autorizaciones en los RIPS ───────────────────────────────────────────


class SinRips(ValueError):
    """Nada de lo que se subió es un RIPS. El mensaje dice qué era cada cosa."""


def informe_de_autorizaciones(carpeta: Path, salida: Path) -> dict:
    """Arma el Excel de autorizaciones de los RIPS que haya bajo `carpeta`.

    Devuelve `{"salida", "leidos", "no_leidos": [(archivo, motivo)], "servicios"}`.

    Si NINGÚN archivo es un RIPS, no arma nada y lanza `SinRips`: antes bajaba
    un Excel cuya hoja ALERTAS decía «todos los servicios traen su
    autorización», y la pantalla, en verde, «Informe descargado» (11-11-2026,
    punto 6).
    """
    from tools.autorizaciones_rips import analizar, informe_de

    try:
        resumenes, detalle, ilegibles = analizar(
            [str(carpeta)], log=lambda *_a, **_k: None, relativo_a=carpeta
        )
    except ValueError as e:
        raise SinRips("No se encontró ningún archivo .json en lo que se subió.") from e
    if not resumenes:
        raise SinRips(_por_que_no_hay_rips(ilegibles))
    informe_de(resumenes, detalle, ilegibles, str(salida))
    return {
        "salida": salida,
        "leidos": len(resumenes),
        "no_leidos": ilegibles,
        "servicios": len(detalle),
    }


def _por_que_no_hay_rips(ilegibles: list[tuple[str, str]]) -> str:
    if len(ilegibles) == 1:
        nombre, motivo = ilegibles[0]
        return f"«{nombre}» {motivo}. Escoja el JSON del RIPS."
    muestra = "; ".join(f"«{n}» {m}" for n, m in ilegibles[:4])
    resto = len(ilegibles) - 4
    return (
        f"Ninguno de los {len(ilegibles)} archivos es un RIPS: {muestra}"
        + (f"; y {resto} más" if resto > 0 else "")
        + ". Escoja los JSON de los RIPS."
    )


# ── Validación ───────────────────────────────────────────────────────────


def correr_validacion(
    trabajo_id: str,
    raiz: Path,
    sin_pdf: bool = False,
    resumen_factura: Callable[[Any], dict] | None = None,
) -> None:
    """Valida todo lo que haya bajo `raiz` y deja el resultado en el trabajo.

    Pensada para correr en segundo plano: cualquier fallo queda dentro del
    trabajo como estado ERROR, nunca se propaga — si revienta la validación
    de un paquete, el servidor tiene que seguir atendiendo a los demás.
    """
    vf = _motor()
    with _lock:
        tr = _trabajos.get(trabajo_id)
    if tr is None:
        return

    def _actualizar(**campos):
        with _lock:
            _trabajos[trabajo_id].update(**campos)

    try:
        rutas_f1, rutas_f2 = vf.descubrir_archivos_furips(raiz)
        if not rutas_f1 and not rutas_f2:
            _actualizar(
                estado="ERROR",
                mensaje=(
                    "No se encontró ningún archivo FURIPS1*.txt / FURIPS2*.txt en lo "
                    "subido. Suba los TXT o inclúyalos dentro del ZIP. Si lo que tiene es "
                    "el Excel del FUR o del FUR de servicios, revíselo en el cuadro «Revisar "
                    "el FUR y el FUR de servicios», más abajo."
                ),
            )
            return

        registros_f1, obs1 = vf.leer_furips1(rutas_f1)
        lineas_f2, obs2 = vf.leer_furips2(rutas_f2)
        soportes = vf.descubrir_soportes(raiz)
        claves = sorted(set(registros_f1) | set(soportes) | set(lineas_f2))

        if not claves:
            # Los TXT están, pero vacíos. Antes el trabajo terminaba «LISTO ·
            # 0 facturas» y el botón del Excel fallaba (11-11-2026, punto 5).
            _actualizar(estado="ERROR", mensaje=MENSAJE_FURIPS_VACIO)
            return

        _actualizar(
            estado="VALIDANDO", total=len(claves), progreso=0, mensaje="Validando facturas…"
        )

        resultados = []
        for i, clave in enumerate(claves, 1):
            regs = registros_f1.get(clave, [])
            res = vf.ResultadoFactura(factura=clave)
            res.archivos = sorted(soportes.get(clave, []))
            res.carpeta = res.archivos[0].parent if res.archivos else None
            res.lineas_f2 = lineas_f2.get(clave, [])
            if len(regs) > 1:
                res.agregar(
                    "ESTRUCTURA",
                    vf.ADVERTENCIA,
                    "-",
                    "Registros duplicados",
                    f"{len(regs)} registros",
                    "Circular 022/2023",
                    f"La factura aparece {len(regs)} veces en el FURIPS 1; "
                    f"se valida el primer registro.",
                )
            res.registro_f1 = regs[0] if regs else None
            vf.validar_malla_f1(res)
            vf.validar_furips2(res)
            vf.analizar_carpeta(res, sin_pdf=sin_pdf)
            vf.cruzar_soportes(res)
            resultados.append(res)
            _actualizar(progreso=i, mensaje=f"Validando {clave} ({i}/{len(claves)})…")

        # El Excel se arma AQUÍ, por detrás, y no cuando lo piden (11-11-2026,
        # punto 4): con un paquete grande tarda, y armarlo dentro de la
        # descarga dejaba al navegador esperando —por el túnel, más de 100
        # segundos se cortan— y al auditor sin saber si iba o no.
        _actualizar(
            resultados=resultados,
            obs=obs1 + obs2,
            resumen=[resumen_factura(r) for r in resultados] if resumen_factura else [],
            estado=ESTADO_ARMANDO,
            progreso=len(claves),
            mensaje=f"Armando el Excel de {len(claves)} factura(s)…",
        )
        salida = ruta_informe(trabajo_id)
        guardada = vf.generar_excel(resultados, obs1 + obs2, salida, relativo_a=raiz)
        if not (salida.exists() or (guardada and Path(guardada).exists())):
            _actualizar(
                estado="ERROR",
                mensaje="La validación terminó, pero el Excel no se pudo guardar. Vuelva a validar.",
            )
            return
        _actualizar(
            informe=str(guardada or salida),
            estado="LISTO",
            mensaje="Validación completada.",
        )
    except Exception as e:  # el trabajo reporta el error; el servidor sigue vivo
        logger.exception(f"[VALIDADOR-ADRES] trabajo {trabajo_id} falló")
        _actualizar(estado="ERROR", mensaje=f"Error inesperado durante la validación: {e}")


def generar_informe(trabajo_id: str) -> Path | None:
    """La ruta del Excel del trabajo. None si no está listo.

    Desde el 11-11-2026 el Excel queda armado cuando la validación termina
    (`correr_validacion`): aquí solo se entrega. Si por algo no está —un
    trabajo que quedó LISTO con el código de antes—, se arma en el momento.
    """
    tr = estado(trabajo_id)
    if not tr or tr["estado"] != "LISTO" or not tr.get("resultados"):
        return None
    ya = tr.get("informe")
    if ya and Path(ya).exists():
        return Path(ya)
    salida = ruta_informe(trabajo_id)
    if not salida.exists():
        # Si no se pudo guardar ahí, el motor lo deja en la carpeta de respaldo
        # y devuelve dónde quedó (20-10-2026): esa es la que se entrega.
        guardada = _motor().generar_excel(
            tr["resultados"], tr.get("obs") or [], salida, relativo_a=carpeta_de(trabajo_id)
        )
        if guardada and Path(guardada).exists():
            return Path(guardada)
    return salida if salida.exists() else None
