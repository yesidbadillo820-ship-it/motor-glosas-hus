"""Auto-descubrimiento de soportes en el share de radicación.

El share de cartera tiene la estructura:

    {SOPORTES_ROOT}/
      {MES} {AÑO} - SOPORTES RADICACION/
        1. DD FACTURACION/
          ESCANEO/
            {EPS}/
              ENV-{lote}[-OK]/
                FEV_{nit}_{factura}.pdf       ← Factura electrónica
                HEV_{nit}_{factura}.pdf       ← Historia clínica / Epicrisis
                CRC_{nit}_{factura}.PDF       ← Comprobante recibido a cobro
                OPF_{nit}_{factura}.pdf       ← Otros procedimientos
                PDE_{nit}_{factura}.pdf
                PDX_{nit}_{factura}.pdf
                Rips_{factura}.json           ← RIPS
                FURIPS{...}.txt               ← FURIPS plano
                ResultadosMSPS_{factura}_*    ← Resultados validador
                ad{...}.xml                   ← XML CUFE

La llave de búsqueda es el número de factura embebido en el nombre del
archivo. Normalizamos quitando ceros a la izquierda y comparamos por la
parte numérica para tolerar formatos `HUS487523` vs `HUS0000495050`.

El indexador se construye on-demand y cachea en memoria. La salida del
lookup es una lista de soportes con metadata (tipo, ruta absoluta, EPS,
ENV, mes, tamaño) lista para inyectar en el flujo de análisis.
"""

from __future__ import annotations

import asyncio
import gc
import json
import logging
import os
import re
import threading
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable, Optional

from app.core import carpetas_del_servidor

logger = logging.getLogger("motor_glosas.soportes")

# Prefijos de soportes reconocidos. El orden importa para `clasificar` —
# patrones más específicos primero.
TIPOS_SOPORTE = {
    "FEV": "factura_electronica",
    # FVS = Factura de Venta en Salud (código ADRES). El servidor de
    # radicación del HUS nombra la factura así: FVS_900006037_HUSxxxx.pdf.
    # Sin esta entrada esos PDF quedaban etiquetados «otro» en vez de la
    # factura, aunque sí se encontraban por número. 18-08-2026.
    "FVS": "factura_electronica",
    "HEV": "historia_clinica",
    # Códigos del anexo técnico que el servidor de radicación sí usa y que el
    # indexador no reconocía. Se vieron el 19-08-2026 en la factura HUS468334,
    # respondiendo una glosa SO0201 por «ausencia de soportes de la CONSULTA DE
    # URGENCIAS»: el documento que prueba esa consulta es justamente la HAU, y
    # el sistema la tenía como archivo suelto. De doce soportes, seis quedaban
    # sin clasificar — y como el Auditor Forense escoge por tipo, la epicrisis
    # y la hoja de medicamentos competían de últimas.
    "EPI": "epicrisis",
    "HAM": "hoja_administracion_medicamentos",
    "HAU": "hoja_atencion_urgencias",
    "CRC": "comprobante_recibido_cobro",
    "OPF": "otros_procedimientos",
    "PDE": "pde",
    "PDX": "pdx",
    # 28-10-2026 (GL-6847 a GL-6849): la descripción quirúrgica y el registro de
    # anestesia (Res. 2284/2023, Anexo Técnico 2) salían «otro» en el recuadro de
    # los soportes, y la causal que los pide no los veía. `extractor_folios` y
    # el auditor forense ya los reconocían por su nombre.
    "DQX": "descripcion_quirurgica",
    "RAN": "registro_anestesia",
    "RIPS": "rips",
    "FURIPS": "furips",
    "RESULTADOSMSPS": "resultados_msps",
    "AD": "xml_cufe",
}

# Regex para extraer factura del filename. Acepta `HUS` + dígitos
# variables (HUS487523, HUS0000495050). No usamos \b porque el char
# previo suele ser `_` (word char) lo que invalida el boundary.
_RE_FACTURA = re.compile(r"(HUS\d{4,12})", re.IGNORECASE)
# Mes inicial de la carpeta raíz: "ABRIL 2026 - SOPORTES RADICACION"
_MESES = (
    "ENERO",
    "FEBRERO",
    "MARZO",
    "ABRIL",
    "MAYO",
    "JUNIO",
    "JULIO",
    "AGOSTO",
    "SEPTIEMBRE",
    "OCTUBRE",
    "NOVIEMBRE",
    "DICIEMBRE",
)
# Las carpetas reales del 2026 llevan un ordinal delante: "8. AGOSTO 2026 -
# SOPORTES RADICACION". Sin tolerar ese "8. " (o "12. ") el mes, el año y —lo
# que de verdad importa— la EPS de cada soporte salían vacíos. 18-08-2026.
#
# 08-10-2026 — La de septiembre se llama «9.SEPTIEMBRE - SOPORTES RADICACION»,
# sin el año (listado real del servidor que corrió el auditor). Con el año
# obligatorio, a todo septiembre se le perdían el mes y la EPS. Ahora el año
# es opcional y, si no está, queda vacío: no se adivina.
_RE_MES_RAIZ = re.compile(
    r"^\s*(?:\d{1,2}\.?\s*)?(" + "|".join(_MESES) + r")(?:\s+(\d{4}))?\s*-\s*SOPORTES",
    re.IGNORECASE,
)


def _sacar_el_indice_del_camino_del_recolector() -> None:
    """Que el recolector de basura deje de revisar el índice en cada pasada.

    11-09-2026 — LA SEGUNDA MITAD DEL MISMO PROBLEMA.

    Medido en producción con el cronómetro, en 13 minutos de trabajo normal:
    `GET /health` —que solo hace `SELECT 1` y devuelve tres campos— con
    **93 milésimas de promedio**. Debería estar en dos o tres.

    La cuenta cuadra sola: el índice son **811.598 objetos** en memoria, y
    cada vez que Python pasa a recoger basura los tiene que revisar TODOS.
    Medido: **455 milésimas por pasada**, contra 2,2 sin el índice. Y
    mientras revisa, el motor entero se detiene —no es una pantalla lenta,
    son todas a la vez—. Si una de cada cinco peticiones cae encima de una
    pasada, el promedio da justo esas 93 milésimas.

    `gc.freeze()` le dice al recolector: «esto de acá no se mueve, no lo
    vuelvas a revisar». Medido después: **de 455 ms a 0**.

    POR QUÉ ES SEGURO, que es la pregunta obvia: `freeze()` solo saca los
    objetos del recolector de CICLOS. La liberación normal por conteo de
    referencias sigue igual, y estas entradas son datos planos —texto y
    números— sin ciclos. Cuando el índice se reemplaza por uno nuevo, el
    viejo se libera como siempre. Hay una prueba que lo comprueba con una
    referencia débil, porque «no se acumula» no se afirma: se demuestra.
    """
    try:
        gc.collect()  # primero se barre lo que sí es basura…
        gc.freeze()  # …y lo que queda vivo deja de revisarse
    except Exception as e:  # noqa: BLE001 — una optimización no tumba el motor
        logger.debug(f"[SOPORTES] no se pudo congelar el índice para el GC: {e}")


@dataclass
class SoporteEntry:
    factura: str  # `HUS487523` (raw, como aparece en el filename)
    factura_norm: str  # solo dígitos sin ceros a la izquierda
    tipo: str  # `factura_electronica`, `historia_clinica`, etc.
    tipo_codigo: str  # `FEV`, `HEV`, etc.
    ruta: str  # path absoluto
    nombre_archivo: str
    extension: str
    eps: Optional[str]  # carpeta EPS
    env: Optional[str]  # carpeta ENV-NNN
    mes: Optional[str]  # ABRIL
    anio: Optional[int]  # 2026
    tamano_kb: int  # sin ñ para compat JSON con front-end
    fecha_mod: float  # epoch


def normalizar_factura(factura: str) -> str:
    """Normaliza una factura para matching robusto.

    `HUS487523` → `487523`. `HUS0000495050` → `495050`. Tolera prefijos
    en minúscula y otros formatos. Si no hay parte numérica, devuelve
    cadena vacía.
    """
    if not factura:
        return ""
    m = re.search(r"\d+", factura)
    if not m:
        return ""
    return m.group(0).lstrip("0") or "0"


def _clasificar_archivo(nombre: str) -> Optional[tuple[str, str]]:
    """Devuelve (tipo_codigo, tipo_descripcion) o None si no coincide.

    Match insensible a mayúsculas. Usamos prefijo + delimitador (`_` o
    espacio) para no confundir `RIPS` con `FURIPS`.
    """
    n = nombre.upper()
    # Patrones específicos primero
    if n.startswith("FURIPS"):
        return ("FURIPS", TIPOS_SOPORTE["FURIPS"])
    if n.startswith("RESULTADOSMSPS"):
        return ("RESULTADOSMSPS", TIPOS_SOPORTE["RESULTADOSMSPS"])
    if n.startswith("RIPS_") or n.startswith("RIPS "):
        return ("RIPS", TIPOS_SOPORTE["RIPS"])
    for prefijo, descripcion in TIPOS_SOPORTE.items():
        if prefijo in ("FURIPS", "RESULTADOSMSPS", "RIPS"):
            continue
        if n.startswith(prefijo + "_") or n.startswith(prefijo + " "):
            return (prefijo, descripcion)
    # XML CUFE: típicamente `ad{19}numeros{...}.xml`
    if n.startswith("AD") and n.endswith(".XML"):
        return ("AD", TIPOS_SOPORTE["AD"])
    # El servidor de radicación nombra estos tres SOLO con el número de
    # factura —`HUS468334.json`, `HUS468334.xml`, `HUS468334_CUV.json`—, sin
    # prefijo que los delate. Se reconocen por la extensión. 19-08-2026.
    if n.endswith(".XML"):
        return ("AD", TIPOS_SOPORTE["AD"])
    if n.endswith(".JSON"):
        if "CUV" in n:
            return ("CUV", "cuv")
        return ("RIPS", TIPOS_SOPORTE["RIPS"])
    # 03-11-2026 (glosa #5119, MUNDIAL SOAT): el PDF que el servidor nombra SOLO
    # con el número de la factura —`HUS555686.pdf`— es la historia clínica.
    # Yesid: «el pdf trae la historia clínica», y sobre todos los que se llaman
    # así, «Siempre la historia» (MG-18 de docs/DECISIONES_DEL_AUDITOR.md). Antes
    # quedaba «otro» y el escrito salía «NO RADICAR: falta la historia clínica»
    # con la historia adentro. Solo con el número exacto: otro nombre no.
    if _RE_SOLO_LA_FACTURA_PDF.fullmatch(n):
        return ("HEV", TIPOS_SOPORTE["HEV"])
    return None


_RE_SOLO_LA_FACTURA_PDF = re.compile(r"HUS\d{4,12}\.PDF")


# Carpetas del servidor que NO son una EPS: son pasos del archivado.
_CARPETAS_ESTRUCTURALES = {
    "DD FACTURACION",
    # Desde mayo de 2026 la carpeta de Facturación se llama «1. COMPARTIDA
    # FACTURACION» (y «1. COMPARTIDA» en octubre): sin esto la EPS de todo lo
    # que hay adentro salía como «1. COMPARTIDA FACTURACION». 08-10-2026.
    "COMPARTIDA FACTURACION",
    "COMPARTIDA",
    "ESCANEO",
    "RIPS",
    "SOPORTES",
    "CORRESPONDENCIA",
}


def _nombre_estructural(nombre: str) -> bool:
    """True si la carpeta es un paso del archivado y no el nombre de una EPS.

    Tolera el ordinal delante y los espacios: «1. DD FACTURACION»,
    «1.DD FACTURACION» y «DD  FACTURACION» son la misma carpeta.
    """
    limpio = re.sub(r"^\s*\d{1,2}\s*\.\s*", "", str(nombre or "").upper())
    limpio = re.sub(r"\s+", " ", limpio).strip()
    return limpio in _CARPETAS_ESTRUCTURALES


def _extraer_metadata_path(p: Path, raiz: Path) -> dict:
    """Extrae mes, año, EPS y ENV recorriendo el path desde la raíz.

    Estructuras soportadas:
      1. {MES AÑO - SOPORTES RADICACION}/{EPS}/{Persona}/ENV-NNN/.../archivo
         (formato 2026 — más común)
      2. {MES AÑO - ...}/1. DD FACTURACION/ESCANEO/{EPS}/ENV-NNN/...
         (formato histórico con escaneo intermedio)
    """
    try:
        rel = p.relative_to(raiz)
    except ValueError:
        return {}
    partes = rel.parts
    meta: dict = {}
    upper_parts = [pp.upper() for pp in partes]

    # Mes raíz
    for i, parte in enumerate(partes):
        m = _RE_MES_RAIZ.match(parte)
        if m:
            meta["mes"] = m.group(1).upper()
            try:
                meta["anio"] = int(m.group(2))
            except (TypeError, ValueError):
                pass  # adorno: una carpeta de mes sin año legible queda sin año
            # La EPS es lo que viene DESPUÉS del mes, salvo que sea una
            # carpeta estructural (DD FACTURACION, ESCANEO, RIPS…).
            #
            # 19-08-2026 — La lista se comparaba tal cual y decía
            # "1. DD FACTURACION" CON espacio; en el servidor real la carpeta
            # se llama "1.DD FACTURACION" SIN espacio, así que no coincidía y
            # se tomaba como si fuera la EPS: los soportes de ALIANZA MEDELLIN
            # salían con EPS = "1.DD FACTURACION". Ahora se compara sin el
            # ordinal y sin espacios de sobra, para que dé igual cómo esté
            # escrito.
            for j in range(i + 1, len(partes)):
                pj_up = upper_parts[j]
                if (
                    _nombre_estructural(pj_up)
                    or "SOPORTES RADICACION" in pj_up
                    or pj_up.startswith("ENV-")
                ):
                    continue
                meta["eps"] = partes[j]
                break
            break

    # ENV (carpeta de envío/lote)
    for parte in partes:
        if parte.upper().startswith("ENV-"):
            meta["env"] = parte
            break
    return meta


# Súbase cuando cambie cómo se leen mes, año o EPS de la ruta: el índice
# guardado se recalcula solo al cargarlo (ver _cargar_de_disco).
#   2 — 08-10-2026: mes sin año («9.SEPTIEMBRE») y «COMPARTIDA FACTURACION».
VERSION_METADATOS = 2


def _raiz_configurada() -> Optional[str]:
    """Lee la carpeta de soportes de `config/soportes_root.txt`, si existe.

    Un archivo local (no versionado) con una sola línea, por ejemplo:
        \\\\Prime\\radicacion_2026
    Así el auditor cambia el servidor sin tocar código y sin que el autodeploy
    se lo borre. Si no está, devuelve None y se usan las variables de entorno.
    """
    try:
        ruta = Path(__file__).resolve().parent.parent.parent / "config" / "soportes_root.txt"
        if not ruta.is_file():
            return None
        for linea in ruta.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            valor = linea.strip().strip('"').strip("'")
            if valor and not valor.startswith("#"):
                return valor
    except OSError:
        return None
    return None


def raiz_de_soportes() -> str:
    """La carpeta de soportes del hospital. UNA sola respuesta para todos.

    20-08-2026. El indexador resolvía la carpeta acá y el router de subida la
    resolvía por su cuenta, en otro orden — y sin leer `config/soportes_root.txt`,
    que es justamente donde el hospital dejó escrita la suya. El auditor subía
    un .zip, el motor decía «subido», y los PDFs quedaban en una carpeta que el
    índice nunca recorre: buscaba la factura, no aparecía, y no había manera de
    entender por qué.

    Dos lugares decidiendo lo mismo con reglas distintas es un defecto
    esperando el momento. Acá queda uno solo.

    Orden:
      1. `config/soportes_root.txt` — la carpeta que escogió el hospital. Va
         primero a propósito: el vigilante que revive el motor conserva las
         variables de cuando ÉL arrancó, así que cambiar el .cmd no servía de
         nada hasta reiniciar el vigilante entero.
      2. `SOPORTES_ROOT` — mount directo del share.
      3. `SOPORTES_LOCAL_ROOT` — el agente sube por HTTP y el motor escribe acá.
      4. `/tmp/motor-soportes` — sin configurar nada.
    """
    return (
        _raiz_configurada()
        or os.getenv("SOPORTES_ROOT")
        or os.getenv("SOPORTES_LOCAL_ROOT")
        or "/tmp/motor-soportes"
    )


def carpeta_de_lo_subido() -> str:
    """Dónde guarda el motor lo que se le sube a mano. NUNCA en la del hospital.

    11-11-2026, prueba y error de «Soportes». El 20-08 se arregló que el .zip
    cayera donde el índice busca, haciendo que la subida usara la misma carpeta
    del índice. En el PC esa carpeta es el servidor de radicación (la que dice
    `config/soportes_root.txt`), así que la pantalla quedó escribiendo en la
    carpeta oficial: en la raíz, o dentro del mes y la entidad que se escribiera
    en «Subcarpeta». Yesid listó el servidor ese día y la cuenta del motor sí
    puede escribir allá.

    La cura de entonces sigue valiendo —lo subido tiene que aparecer al
    buscar—, pero por el otro lado: lo subido va a la carpeta PROPIA del motor
    y el índice lee las dos (`SoportesIndexer.raices_extra`).

    Orden:
      1. `SOPORTES_LOCAL_ROOT` — la carpeta del motor. Los dos arranques del PC
         la ponen siempre (la carpeta `data/soportes` del repositorio).
      2. Si la carpeta de soportes la escogió el hospital
         (`config/soportes_root.txt`) y esa variable no está: `data/soportes`
         del repositorio, la misma de los arranques. Ahí no llega el
         autodespliegue (está fuera de git).
      3. Sin ese archivo, como antes: la misma carpeta que se indexa. Es el
         modo de un solo sitio, que es del motor.
    """
    propia = (os.getenv("SOPORTES_LOCAL_ROOT") or "").strip().strip('"')
    if propia:
        return propia
    if _raiz_configurada():
        return str(Path(__file__).resolve().parents[2] / "data" / "soportes")
    return raiz_de_soportes()


def _misma_carpeta(a: str, b: str) -> bool:
    """True si las dos rutas nombran la misma carpeta (sin tocar el disco)."""

    def limpia(ruta: str) -> str:
        return os.path.normcase(os.path.normpath(str(ruta or "").strip())).rstrip("\\/")

    return limpia(a) == limpia(b)


# Cuántas horas vale el índice desde el último recorrido del servidor.
#
# 19-11-2026. Yesid: «porque esta volviendo hacer los Archivos en el índice
# cada vez que hago deploy otra vez como la vez pasada si eso ya se habia
# arreglado se supone que ya no iba a reiniciar todo».
#
# Lo que pasaba. Había dos reglas que se contradecían:
# - al arrancar, el motor no recorre el servidor si el índice tiene menos de
#   20 horas (11-09-2026, `soportes_reindex_scheduler`): «repetirlo porque
#   hubo un despliegue no agrega NADA»;
# - pero el análisis, el re-análisis, la búsqueda de «Soportes» y la ficha de
#   la glosa lo daban por «frío» a las 6 horas, y entonces recorrían el
#   servidor entero en pleno día (129.015 facturas por la red: más de media
#   hora) y esperaban a que terminara. Así se cortó a los 100 s el re-análisis
#   de la glosa #9444 el 18-11.
# Y como el recorrido solo se guarda al terminar, un despliegue a mitad lo
# perdía: después del reinicio el índice seguía «frío» y el siguiente análisis
# empezaba otro desde el principio. Eso es lo que se veía en cada despliegue.
#
# Ahora hay una sola regla, para el arranque y para todo lo demás: el índice
# vale un día y dos horas. Lo pone al día el recorrido de las 2 a. m. (o
# «Volver a armar el índice»), y solo se recorre de día si el de la madrugada
# no se hizo. Lo que se suba al servidor durante el día entra en el recorrido
# de la madrugada, como ya lo decía la pantalla «Soportes».
HORAS_QUE_VALE_EL_INDICE = 26


class SoportesIndexer:
    """Indexador on-demand del share de soportes.

    Construye un mapa `{factura_normalizada: [SoporteEntry, ...]}` y lo
    cachea en memoria. La reconstrucción se dispara explícitamente
    (`rebuild()`) o automáticamente si pasaron más de `ttl_segundos`
    desde el último build (`HORAS_QUE_VALE_EL_INDICE`).
    """

    def __init__(
        self, raiz: Optional[str] = None, ttl_segundos: int = HORAS_QUE_VALE_EL_INDICE * 3600
    ):
        # Resolución de raíz (orden de prioridad):
        #   1. arg explícito (tests / overrides)
        #   2. SOPORTES_ROOT (Plan A — mount CIFS directo)
        #   3. SOPORTES_LOCAL_ROOT (Plan B — jump-box agent sube acá)
        #   4. default /tmp/motor-soportes (Plan B sin config — coincide
        #      con el default de _local_root en el router de upload, así
        #      que el motor lee exactamente lo que el agente subió).
        #   1.b config/soportes_root.txt — la carpeta que escogió el hospital.
        #      Va ANTES de las variables de entorno a propósito: el vigilante
        #      que revive el motor guarda las variables de cuando ÉL arrancó,
        #      así que cambiar el .cmd no servía de nada hasta reiniciar el
        #      vigilante entero. Leyendo el archivo acá, el motor toma la
        #      carpeta correcta arranque como arranque. 18-08-2026.
        # 11-11-2026: además de la carpeta del hospital se lee la PROPIA del
        # motor, que es a donde va lo que se sube a mano
        # (`carpeta_de_lo_subido`). Solo cuando es otra carpeta, y solo cuando
        # la raíz no la pasó quien llama (pruebas y programas de consola).
        self.raices_extra: list[Path] = []
        if raiz is None:
            raiz = raiz_de_soportes()
            subido = carpeta_de_lo_subido()
            if subido and not _misma_carpeta(subido, raiz):
                self.raices_extra = [Path(subido)]
        self.raiz = Path(raiz)
        # Crear si no existe — el agente puede subir antes del primer
        # rebuild. Sin esto el indexador reporta "raíz no existe" aunque
        # el upload-bulk sí esté funcionando.
        try:
            self.raiz.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass  # adorno: si no se puede crear, el índice lo dice al recorrer («raíz no existe»)
        self.ttl_segundos = ttl_segundos
        self._lock = threading.Lock()
        self._indice: dict[str, list[SoporteEntry]] = {}
        self._construido_en: float = 0.0
        self._ultimo_error: Optional[str] = None
        self._archivos_escaneados: int = 0
        self._archivos_indexados: int = 0
        # Mientras se recorre el servidor, cuántos archivos tiene el índice que
        # se sigue usando; `_archivos_indexados` lleva entonces la cuenta del
        # recorrido. None cuando no se está recorriendo (19-11-2026: la
        # pantalla mostraba la cuenta del recorrido como si fuera el índice, y
        # parecía que todo se volvía a hacer desde cero).
        self._archivos_en_uso: Optional[int] = None
        self._construyendo: bool = False
        # Escaneo diferencial (04-09-2026): huella de cada carpeta ya vista,
        # para no volver a listarla si no ha cambiado.
        self._firmas: dict[str, tuple[float, int]] = {}
        self._carpetas_saltadas: int = 0
        # Carpetas que el último recorrido no pudo listar (18-11-2026): lo que
        # se sabía de ellas se conserva, y la pantalla lo dice.
        self._carpetas_no_leidas: int = 0
        self._cargado_de_disco: bool = False
        self._cargar_de_disco()
        self._releer_lo_subido()

    def _esta_caliente(self) -> bool:
        """¿El índice está al día? Sí, si tiene algo y se recorrió hace menos de
        `ttl_segundos` (`HORAS_QUE_VALE_EL_INDICE`). Lo frío se recorre otra vez."""
        if not self._indice:
            return False
        return (time.time() - self._construido_en) < self.ttl_segundos

    def _raiz_de(self, archivo: Path) -> Path:
        """La carpeta de la que cuelga ese archivo: la del hospital o la propia
        del motor. De ahí salen el mes, la entidad y el envío. Se compara como
        texto para no gastar nada por archivo (son cientos de miles)."""
        if self.raices_extra:
            ruta = str(archivo)
            for extra in self.raices_extra:
                base = str(extra)
                if ruta.startswith(base) and ruta[len(base) : len(base) + 1] in ("", "/", "\\"):
                    return extra
        return self.raiz

    def _recorrido(self):
        """Las carpetas del hospital y, después, las de lo subido a mano. La del
        motor es local y pequeña; si no existe todavía, no se recorre."""
        yield from self._recorrer_con_contenido(self.raiz)
        for extra in self.raices_extra:
            try:
                existe = extra.is_dir()
            except OSError:
                existe = False
            if existe:
                yield from self._recorrer_con_contenido(extra)

    def _releer_lo_subido(self) -> int:
        """Al arrancar con el índice guardado, pone al día lo de la carpeta del
        motor. Devuelve cuántos archivos entraron.

        11-11-2026. Lo que se sube por la pantalla queda a la vista sin rehacer
        el índice (`indexar_subidos`), pero solo en memoria: el índice guardado
        en disco es el del último recorrido. El motor se reinicia varias veces
        al día por el autodespliegue, y al volver cargaba ese archivo: lo subido
        desde entonces desaparecía del buscador hasta la madrugada. La carpeta
        del motor es local y pequeña; se lista aquí, que no viaja a la red.

        Solo si hay un índice cargado: sin él, el primer recorrido las encuentra.
        """
        if not self._cargado_de_disco or not self.raices_extra:
            return 0
        hallados: list[Path] = []
        for extra in self.raices_extra:
            try:
                for carpeta, _subcarpetas, nombres in os.walk(extra):
                    hallados.extend(Path(carpeta) / n for n in nombres if not n.endswith(".tmp"))
            except OSError as e:
                logger.warning(f"[SOPORTES] No se pudo listar la carpeta de lo subido: {e}")
        entraron = self.indexar_subidos(hallados)
        if entraron:
            logger.info(
                f"[SOPORTES] {entraron} archivo(s) subidos por la pantalla desde el último "
                "recorrido: ya están a la vista."
            )
        return entraron

    def construido_hace(self) -> Optional[float]:
        """Segundos desde el último recorrido de verdad. `None` si nunca hubo.

        Cuenta desde el recorrido REAL, no desde que arrancó el proceso: el
        índice se guarda en disco con su fecha, así que tras un reinicio esto
        sigue diciendo la verdad. Es lo que le permite al arranque decidir si
        vale la pena volver a recorrer el servidor o no.
        """
        if not self._indice or not self._construido_en:
            return None
        return time.time() - self._construido_en

    # ── El índice sobrevive al reinicio (04-09-2026) ────────────────────
    #
    # ANTES: el índice vivía SOLO en memoria. Cada reinicio de uvicorn —y hay
    # varios al día por el autodespliegue— lo borraba, y el motor volvía a
    # recorrer 473.581 archivos por red: horas. Durante todo ese rato el
    # buscador de soportes contestaba vacío.
    #
    # AHORA se guarda en disco y se recupera al arrancar. El motor abre con el
    # índice de la última vez —utilizable desde el primer segundo— y encima
    # la reconstrucción salta las carpetas que no han cambiado.

    def _ruta_cache(self) -> Path:
        # 08-10-2026 — SOPORTES_INDICE_RUTA la pone la batería de pruebas
        # (tests/conftest.py). Sin ella, las pruebas que reconstruyen un índice
        # de juguete lo guardaban en data/soportes_indice.json del repositorio:
        # en el PC del motor ese es el índice REAL de Y:, y al siguiente
        # reinicio el motor lo descartaba por ser «de otra carpeta» y volvía a
        # recorrer el servidor entero (horas). Se vio en el contenedor: el
        # archivo quedó con la raíz de una prueba.
        otra = os.getenv("SOPORTES_INDICE_RUTA")
        if otra:
            return Path(otra)
        return Path(__file__).resolve().parents[2] / "data" / "soportes_indice.json"

    def _cargar_de_disco(self) -> None:
        """Recupera el índice de la corrida anterior. Nunca revienta: si el
        archivo no está o quedó a medias, se sigue como antes (desde cero)."""
        ruta = self._ruta_cache()
        try:
            if not ruta.is_file():
                return
            with open(ruta, "r", encoding="utf-8") as f:
                datos = json.load(f)
            # Si cambió la raíz, el índice viejo no sirve para nada.
            if str(datos.get("raiz") or "") != str(self.raiz):
                logger.info("[SOPORTES] El índice guardado es de otra carpeta; se ignora.")
                return
            indice: dict[str, list[SoporteEntry]] = {}
            for factura, filas in (datos.get("indice") or {}).items():
                indice[factura] = [SoporteEntry(**fila) for fila in filas]
            # Si la regla que saca mes, año y EPS de la ruta cambió desde que
            # se guardó el índice, se recalcula aquí: es solo texto, no viaja
            # a la red. Sin esto, las carpetas que no cambian (la mayoría)
            # seguían con la EPS o el mes viejos para siempre. 08-10-2026.
            if datos.get("version_metadatos") != VERSION_METADATOS:
                for filas in indice.values():
                    for e in filas:
                        ruta_e = Path(e.ruta)
                        meta = _extraer_metadata_path(ruta_e, self._raiz_de(ruta_e))
                        e.mes, e.anio, e.eps = meta.get("mes"), meta.get("anio"), meta.get("eps")
                        e.env = meta.get("env", e.env)
            # 28-10-2026: lo que se guardó como «otro» antes de que el indexador
            # conociera un prefijo (DQX y RAN) se clasifica otra vez por su
            # nombre. Es solo texto: no viaja a la red.
            for filas in indice.values():
                for e in filas:
                    if e.tipo == "otro":
                        clas = _clasificar_archivo(e.nombre_archivo or "")
                        if clas:
                            e.tipo_codigo, e.tipo = clas
            self._indice = indice
            _sacar_el_indice_del_camino_del_recolector()
            self._firmas = {k: (v[0], v[1]) for k, v in (datos.get("firmas") or {}).items()}
            self._construido_en = float(datos.get("construido_en") or 0.0)
            self._archivos_indexados = int(datos.get("archivos_indexados") or 0)
            self._cargado_de_disco = True
            logger.info(
                f"[SOPORTES] Índice recuperado del disco: {len(self._indice)} facturas, "
                f"{self._archivos_indexados} archivos. No hay que empezar de cero."
            )
        except Exception as e:  # noqa: BLE001 — un caché ilegible no tumba el motor
            logger.warning(f"[SOPORTES] No se pudo recuperar el índice guardado: {e}")

    def _guardar_en_disco(self) -> None:
        """Deja el índice listo para el próximo arranque. Se escribe a un
        temporal y se renombra: si se corta la luz a mitad, el archivo bueno
        de la vez pasada sigue intacto."""
        ruta = self._ruta_cache()
        try:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            datos = {
                "raiz": str(self.raiz),
                "version_metadatos": VERSION_METADATOS,
                "construido_en": self._construido_en,
                "archivos_indexados": self._archivos_indexados,
                "firmas": {k: list(v) for k, v in self._firmas.items()},
                "indice": {
                    factura: [asdict(e) for e in filas] for factura, filas in self._indice.items()
                },
            }
            tmp = ruta.with_suffix(".json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False)
            tmp.replace(ruta)
            logger.info(f"[SOPORTES] Índice guardado en {ruta.name}")
        except Exception as e:  # noqa: BLE001 — no poder guardar no invalida el índice
            logger.warning(f"[SOPORTES] No se pudo guardar el índice: {e}")

    def _entradas_por_carpeta(self) -> dict[str, list[SoporteEntry]]:
        """Lo ya sabido, ordenado por la carpeta donde vive cada archivo.

        Es lo que permite reusar una carpeta intacta sin volver a leerla.
        """
        por_carpeta: dict[str, list[SoporteEntry]] = {}
        for filas in self._indice.values():
            for entry in filas:
                try:
                    padre = str(Path(entry.ruta).parent)
                except Exception:  # noqa: BLE001
                    continue  # adorno: una ruta rara no se agrupa: esa carpeta se vuelve a leer
                por_carpeta.setdefault(padre, []).append(entry)
        return por_carpeta

    @staticmethod
    def _recorrer_carpetas(raiz: Path):
        """Todas las carpetas colgando de la raíz, la raíz incluida.

        Se conserva por compatibilidad (pruebas y llamadas externas). El
        recorrido de verdad lo hace `_recorrer_con_contenido`, que en la misma
        pasada devuelve lo que hay dentro — ver por qué ahí abajo.
        """
        yield raiz
        for actual, subcarpetas, _archivos in os.walk(raiz, onerror=lambda e: None):
            for sub in subcarpetas:
                yield Path(actual) / sub

    @staticmethod
    def _recorrer_con_contenido(raiz: Path):
        """Cada carpeta con su contenido y su huella, pidiéndolo UNA sola vez.

        11-09-2026 — POR QUÉ SE REESCRIBIÓ. El servidor de archivos está al
        otro lado de la red (`\\Prime\radicacion_2026`), y ahí lo caro no es
        pensar: es cada ida y vuelta. La versión anterior pedía lo mismo
        varias veces por carpeta:

          1. `os.walk` listaba la carpeta… y botaba la lista de archivos.
          2. `_firma_de` la volvía a listar solo para contar, más un `stat`.
          3. si la carpeta había cambiado, se listaba una TERCERA vez.
          4. y de cada archivo se volvía a preguntar tamaño y fecha, uno por
             uno — 426.405 preguntas más.

        Medido sobre un árbol igual al del hospital: **23.712 viajes al
        servidor donde alcanzaban 3.904**. Seis veces más.

        Ahora se lista cada carpeta una vez y se aprovecha todo lo que ese
        listado ya trajo: los archivos, las subcarpetas, y el tamaño y la
        fecha de cada uno (en Windows vienen en el mismo listado, no cuestan
        otro viaje). La huella de la carpeta se arma con lo que ya se tiene.

        Devuelve `(carpeta, archivos, firma)`. `firma` es `None` si no se
        pudo leer; el caller decide qué hacer, igual que antes.
        """
        pendientes = [raiz]
        while pendientes:
            carpeta = pendientes.pop()
            try:
                with os.scandir(carpeta) as it:
                    entradas = list(it)
            except OSError as e:
                # 18-11-2026: se entrega con firma `None`, como dice arriba. Se
                # saltaba en silencio, y quien arma el índice daba por borrado
                # todo lo que colgaba de ella.
                logger.debug(f"[SOPORTES] No se pudo leer {carpeta}: {e}")
                yield carpeta, [], None
                continue
            archivos = []
            mtime_max = 0.0
            for entrada in entradas:
                try:
                    if entrada.is_dir(follow_symlinks=False):
                        pendientes.append(Path(entrada.path))
                        continue
                    if not entrada.is_file(follow_symlinks=False):
                        continue
                    archivos.append(entrada)
                    st = entrada.stat()
                    if st.st_mtime > mtime_max:
                        mtime_max = st.st_mtime
                except OSError:
                    continue  # adorno: un archivo que no se deja mirar no entra al índice; el próximo recorrido lo vuelve a intentar
            # La huella era (fecha de cambio de la carpeta, cuántas cosas
            # tiene). Preguntar la fecha de la carpeta cuesta otro viaje, y
            # la fecha del archivo más nuevo detecta lo mismo —algo entró o
            # cambió— con lo que el listado ya trajo gratis.
            yield carpeta, archivos, (mtime_max, len(entradas))

    @staticmethod
    def _firma_de(carpeta: Path) -> Optional[tuple[float, int]]:
        """Huella barata de una carpeta: cuándo cambió y cuántas cosas tiene.

        Se conserva para las pruebas y para quien la llame de fuera; el
        recorrido ya no la usa porque arma la huella con el listado que de
        todos modos tiene que pedir.
        """
        try:
            with os.scandir(carpeta) as it:
                n = sum(1 for _ in it)
            return (carpeta.stat().st_mtime, n)
        except OSError:
            return None

    def _construir_entry(
        self,
        archivo: Path,
        factura_raw: str,
        factura_norm: str,
        st: Optional[os.stat_result] = None,
    ) -> SoporteEntry:
        """`st` es el tamaño y la fecha que el listado de la carpeta YA trajo.

        Pasarlo ahorra una pregunta al servidor por cada archivo — 426.405 en
        el servidor del hospital. Si no se pasa, se pregunta como antes.
        """
        nombre = archivo.name
        clas = _clasificar_archivo(nombre)
        tipo_cod, tipo_desc = clas if clas else ("OTRO", "otro")
        meta = _extraer_metadata_path(archivo, self._raiz_de(archivo))
        try:
            st = st if st is not None else archivo.stat()
            # Si el archivo es <1KB, redondeamos hacia arriba para que
            # NO muestre "0 KB" en la UI (cosmético).
            tamano_kb = max(1, st.st_size // 1024) if st.st_size > 0 else 0
            fmod = st.st_mtime
        except OSError:
            tamano_kb = 0
            fmod = 0.0
        return SoporteEntry(
            factura=factura_raw,
            factura_norm=factura_norm,
            tipo=tipo_desc,
            tipo_codigo=tipo_cod,
            ruta=str(archivo),
            nombre_archivo=nombre,
            extension=archivo.suffix.lower().lstrip("."),
            eps=meta.get("eps"),
            env=meta.get("env"),
            mes=meta.get("mes"),
            anio=meta.get("anio"),
            tamano_kb=tamano_kb,
            fecha_mod=fmod,
        )

    def rebuild(self) -> dict:
        """Reconstruye el índice completo. Devuelve estadísticas.

        Estrategia de dos pasadas:

        1. Pasa 1 — recorre todos los archivos. Si el filename contiene
           `HUS\\d+`, lo asocia a esa factura. Si no, lo guarda como
           "compartido del lote" agrupado por carpeta padre (ENV).

        2. Pasa 2 — para cada carpeta padre con compartidos, los asocia
           a TODAS las facturas detectadas en esa carpeta. Esto cubre
           FURIPS, XML CUFE y ResultadosMSPS que vienen a nivel de lote.
        """
        # 18-08-2026 — El candado se pedía bloqueando. Con el servidor real
        # (miles de archivos por red) el recorrido dura minutos, y CUALQUIER
        # otra petición que tocara el índice —una búsqueda, por ejemplo— se
        # quedaba esperando su turno hasta que el proxy la cortaba con un
        # «Error 524». Ahora, si ya hay una reconstrucción en curso, esta se
        # devuelve de inmediato en vez de hacer cola.
        if not self._lock.acquire(blocking=False):
            logger.info("Ya hay una reconstrucción de soportes en curso; no se arranca otra.")
            return self.stats()
        try:
            self._construyendo = True
            inicio = time.time()
            # EL ÍNDICE VIEJO NO SE BORRA (04-09-2026). Antes se hacía
            # `self._indice = {}` aquí, y durante las HORAS que dura el
            # recorrido el buscador contestaba vacío a todo el mundo: el motor
            # quedaba ciego justo mientras trabajaba. Ahora se construye uno
            # nuevo aparte y se cambia de golpe al final; mientras tanto se
            # sigue respondiendo con el de la última vez.
            nuevo_indice: dict[str, list[SoporteEntry]] = {}
            nuevas_firmas: dict[str, tuple[float, int]] = {}
            # Las cuentas del último recorrido. Si este no se puede hacer, el
            # índice queda como estaba y ellas también (`_sin_recorrer`).
            cuentas = (
                self._archivos_escaneados,
                self._archivos_indexados,
                self._carpetas_saltadas,
                self._carpetas_no_leidas,
            )
            # Lo que tiene el índice que se sigue usando mientras tanto.
            self._archivos_en_uso = self._archivos_indexados
            self._archivos_escaneados = 0
            self._archivos_indexados = 0
            self._carpetas_saltadas = 0
            self._ultimo_error = None

            # 18-11-2026: se pregunta con `mirar`, que no lanza. Con el servidor
            # contestando «El nombre de la cuenta destino es incorrecto»,
            # `Path.exists()` lanzaba en vez de decir que no: el recorrido se
            # caía sin anotar por qué, y `stats()` detrás de él.
            mirada = carpetas_del_servidor.mirar(self.raiz)
            if not mirada.existe:
                return self._sin_recorrer(
                    cuentas,
                    f"El motor no alcanza la carpeta de soportes: {self.raiz}"
                    + (f". {mirada.motivo}" if mirada.motivo else ""),
                )
            if not mirada.es_carpeta:
                return self._sin_recorrer(
                    cuentas, f"La ruta de soportes no es una carpeta: {self.raiz}"
                )

            # Pasa 1: con-factura vs sin-factura por carpeta padre
            facturas_por_carpeta: dict[Path, set[tuple[str, str]]] = {}
            compartidos_por_carpeta: dict[Path, list[tuple[Path, Optional[os.stat_result]]]] = {}

            # ESCANEO DIFERENCIAL. Se recorren las carpetas una por una; si
            # una carpeta tiene la misma huella que la última vez (misma fecha
            # de cambio y misma cantidad de elementos), NO se vuelve a mirar
            # archivo por archivo: se reusa lo que ya se sabía de ella. Eso es
            # lo caro cuando la carpeta está al otro lado de la red.
            cache_por_carpeta = self._entradas_por_carpeta()
            no_leidas: list[str] = []

            for carpeta, archivos_de_la_carpeta, firma in self._recorrido():
                clave = str(carpeta)
                if firma is None:
                    # 18-11-2026 — LO QUE NO SE DEJÓ LISTAR NO SE OLVIDA. Una
                    # carpeta que el servidor no dejó leer se saltaba, y el
                    # índice nuevo salía sin ella y sin nada de lo que cuelga de
                    # ella: si el servidor se caía a mitad del recorrido de la
                    # madrugada, el motor amanecía sin los soportes de esas
                    # facturas y decía «no se encontró el expediente». «No pude
                    # mirar» no es «ya no está»: se conserva lo que se sabía.
                    no_leidas.append(clave)
                    self._conservar_lo_de(clave, cache_por_carpeta, nuevo_indice, nuevas_firmas)
                    continue
                nuevas_firmas[clave] = firma

                # Ojo con el `or []`: una carpeta intacta se salta AUNQUE no
                # tenga archivos indexados. Las carpetas intermedias del árbol
                # (año, mes, EPS…) son la mayoría y no indexan nada; si se
                # releyeran todas, el escaneo diferencial no ahorraría casi
                # nada. Lo que manda es la firma, no que hubiera contenido.
                reutilizables = cache_por_carpeta.get(clave) or []
                if self._firmas.get(clave) == firma:
                    # Carpeta intacta: se reusa tal cual.
                    # Se reusa TODO lo de esa carpeta —incluidos los
                    # compartidos del lote (FURIPS, XML CUFE), que ya venían
                    # asociados a su factura en la corrida anterior—, así que
                    # no hace falta rehacer la pasada 2 para ella.
                    self._carpetas_saltadas += 1
                    for entry in reutilizables:
                        nuevo_indice.setdefault(entry.factura_norm, []).append(entry)
                        self._archivos_indexados += 1
                    continue

                # Carpeta nueva o cambiada: se mira de verdad — pero sin
                # volver a pedirle la lista al servidor, que ya la trajo el
                # recorrido junto con el tamaño y la fecha de cada archivo.
                for entrada in archivos_de_la_carpeta:
                    self._archivos_escaneados += 1
                    nombre = entrada.name
                    archivo = Path(entrada.path)
                    try:
                        st_archivo = entrada.stat()
                    except OSError:
                        st_archivo = None
                    m = _RE_FACTURA.search(nombre)
                    if m:
                        factura_raw = m.group(1).upper()
                        factura_norm = normalizar_factura(factura_raw)
                        if not factura_norm:
                            continue
                        entry = self._construir_entry(
                            archivo, factura_raw, factura_norm, st=st_archivo
                        )
                        nuevo_indice.setdefault(factura_norm, []).append(entry)
                        self._archivos_indexados += 1
                        facturas_por_carpeta.setdefault(carpeta, set()).add(
                            (factura_raw, factura_norm)
                        )
                    else:
                        # Solo nos interesan compartidos clasificables (FURIPS,
                        # XML CUFE, ResultadosMSPS). Files random como
                        # leeme.txt se ignoran.
                        if _clasificar_archivo(nombre) is not None:
                            compartidos_por_carpeta.setdefault(carpeta, []).append(
                                (archivo, st_archivo)
                            )

            # Pasa 2: asociar compartidos a las facturas de su carpeta
            for carpeta, archivos_compartidos in compartidos_por_carpeta.items():
                facturas_carpeta = facturas_por_carpeta.get(carpeta, set())
                if not facturas_carpeta:
                    continue
                for archivo, st_compartido in archivos_compartidos:
                    for factura_raw, factura_norm in facturas_carpeta:
                        entry = self._construir_entry(
                            archivo, factura_raw, factura_norm, st=st_compartido
                        )
                        nuevo_indice.setdefault(factura_norm, []).append(entry)
                        self._archivos_indexados += 1

            if str(self.raiz) in no_leidas:
                # Ni la carpeta principal se dejó listar: no hubo recorrido. El
                # índice no se toca ni se da por puesto al día.
                motivo = self._por_que_no_se_lista(self.raiz)
                return self._sin_recorrer(
                    cuentas,
                    f"El motor no pudo leer la carpeta de soportes: {self.raiz}"
                    + (f". {motivo}" if motivo else ""),
                )
            self._carpetas_no_leidas = len(no_leidas)
            if no_leidas:
                logger.warning(
                    f"[SOPORTES] {len(no_leidas)} carpeta(s) del servidor no se dejaron leer; se "
                    f"conservó lo que se sabía de ellas. La primera: {no_leidas[0]}"
                )

            # El cambiazo: hasta esta línea se estuvo respondiendo con el
            # índice anterior.
            self._indice = nuevo_indice
            self._firmas = nuevas_firmas
            self._archivos_en_uso = None
            # El índice viejo ya no lo referencia nadie: se libera por conteo
            # de referencias (no hay ciclos) y el nuevo sale del camino del
            # recolector, igual que al arrancar.
            _sacar_el_indice_del_camino_del_recolector()
            self._construido_en = time.time()
            duracion = round(self._construido_en - inicio, 2)
            logger.info(
                f"Soportes indexados: {self._archivos_indexados} archivos / "
                f"{len(self._indice)} facturas únicas en {duracion}s "
                f"({self._carpetas_saltadas} carpetas sin cambios, no se releyeron)"
            )
            self._guardar_en_disco()
            return self.stats()
        finally:
            self._construyendo = False
            self._archivos_en_uso = None
            self._lock.release()

    def _sin_recorrer(self, cuentas: tuple[int, int, int, int], error: str) -> dict:
        """El recorrido no se pudo hacer: el índice y sus cuentas quedan como
        estaban, y se anota por qué. No se da por puesto al día."""
        (
            self._archivos_escaneados,
            self._archivos_indexados,
            self._carpetas_saltadas,
            self._carpetas_no_leidas,
        ) = cuentas
        self._archivos_en_uso = None
        self._ultimo_error = error
        logger.warning(error)
        return self.stats()

    def _conservar_lo_de(
        self,
        clave: str,
        cache_por_carpeta: dict[str, list[SoporteEntry]],
        nuevo_indice: dict[str, list[SoporteEntry]],
        nuevas_firmas: dict[str, tuple[float, int]],
    ) -> int:
        """Pasa al índice nuevo lo que se sabía de una carpeta que hoy no se
        dejó listar y de todo lo que cuelga de ella, con sus huellas de antes
        (así, cuando vuelva, lo que no cambió no se relee). Devuelve cuántos
        archivos se conservaron."""
        debajo = (clave + "\\", clave + "/")
        conservados = 0
        for carpeta, entradas in cache_por_carpeta.items():
            if carpeta == clave or carpeta.startswith(debajo):
                for entry in entradas:
                    nuevo_indice.setdefault(entry.factura_norm, []).append(entry)
                conservados += len(entradas)
        for carpeta, firma in self._firmas.items():
            if carpeta == clave or carpeta.startswith(debajo):
                nuevas_firmas[carpeta] = firma
        self._archivos_indexados += conservados
        return conservados

    @staticmethod
    def _por_que_no_se_lista(carpeta: Path) -> str:
        """Lo que contesta el sistema al listar esa carpeta («» si se deja)."""
        try:
            with os.scandir(carpeta):
                return ""
        except OSError as e:
            return carpetas_del_servidor.motivo(e)

    def indexar_subidos(self, archivos: list[Path]) -> int:
        """Deja a la vista del buscador unos archivos recién subidos, sin
        recorrer nada. Devuelve cuántos entraron.

        11-11-2026. Lo que se subía por la pantalla no aparecía al buscar hasta
        que alguien rehacía el índice, y rehacerlo es volver a listar el
        servidor entero. Aquí solo se anotan esos archivos: la próxima
        reconstrucción los vuelve a encontrar por su cuenta en la carpeta del
        motor (`raices_extra`), así que no se guarda nada en disco.

        Solo entran los que traen la factura en el nombre, que es como el
        índice reconoce de quién es un soporte. Un archivo que ya estaba en el
        índice (misma ruta) no se repite.
        """
        entraron = 0
        for archivo in archivos:
            m = _RE_FACTURA.search(archivo.name)
            if not m:
                continue
            factura_raw = m.group(1).upper()
            factura_norm = normalizar_factura(factura_raw)
            if not factura_norm:
                continue
            ruta = str(archivo)
            filas = self._indice.setdefault(factura_norm, [])
            if any(e.ruta == ruta for e in filas):
                continue
            filas.append(self._construir_entry(archivo, factura_raw, factura_norm))
            self._archivos_indexados += 1
            entraron += 1
        return entraron

    # Cuándo se avisó por última vez que una consulta del hilo del motor
    # encontró el índice frío (para no llenar el registro con el mismo aviso).
    _ultimo_aviso_en_el_motor: float = 0.0

    def _puede_reconstruir_aqui(self) -> bool:
        """False si quien pregunta es el hilo que atiende las pantallas.

        14-10-2026 — EL ÍNDICE FRÍO CONGELABA EL MOTOR. El motor del hospital
        atiende TODAS las pantallas con un solo hilo (el «event loop»). Una
        consulta que encontraba el índice frío lo reconstruía en el hilo de
        quien preguntaba, y desde el análisis de una glosa o el lote de la
        recepción ese hilo era el del motor: con 426.405 archivos por red,
        minutos sin contestarle a nadie —ni a /sistema/ocupacion—, el
        autodespliegue lo daba por muerto y lo reiniciaba, y la página se caía.

        Esas rutas ahora lo calientan ANTES en un hilo aparte
        (`indice_caliente_sin_congelar`) y llegan aquí con el índice caliente.
        Si alguna ruta del motor no lo hizo, o si ese recorrido falló (servidor
        de archivos caído), aquí se responde con el índice que ya hay en vez de
        congelar el motor reintentándolo. Fuera del hilo del motor —pantallas
        que corren en hilos aparte, programas de consola— todo sigue igual.
        """
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return True
        ahora = time.monotonic()
        if ahora - self._ultimo_aviso_en_el_motor > 60:
            self._ultimo_aviso_en_el_motor = ahora
            logger.warning(
                "[SOPORTES] Una consulta desde el hilo del motor encontró el índice frío: "
                "se responde con el índice que hay, sin reconstruirlo ahí (congelaría el "
                "motor entero). Ver indice_caliente_sin_congelar()."
            )
        return False

    def lookup(self, factura: str, auto_rebuild: bool = True) -> list[dict]:
        """Devuelve los soportes detectados para una factura.

        Acepta cualquier formato (`HUS0000495050`, `495050`, etc.) y
        reconstruye el índice si está frío y `auto_rebuild=True` — salvo en el
        hilo del motor (ver `_puede_reconstruir_aqui`).
        """
        # Si hay una reconstrucción en curso se responde con lo que ya haya
        # en el índice: esperar a que termine deja la pantalla colgada.
        if (
            auto_rebuild
            and not self._construyendo
            and not self._esta_caliente()
            and self._puede_reconstruir_aqui()
        ):
            self.rebuild()
        norm = normalizar_factura(factura)
        if not norm:
            return []
        entries = self._indice.get(norm, [])
        # Orden por tipo (factura/historia/RIPS primero, otros al final)
        prioridad = {
            "factura_electronica": 0,
            "historia_clinica": 1,
            "rips": 2,
            "comprobante_recibido_cobro": 3,
            "furips": 4,
            "resultados_msps": 5,
            "xml_cufe": 6,
        }
        ordenados = sorted(entries, key=lambda e: (prioridad.get(e.tipo, 99), e.nombre_archivo))
        return [asdict(e) for e in ordenados]

    def todas_las_entradas(self):
        """Cada archivo del índice, una vez. Para el informe de lo radicado
        (`informe_radicacion_y`), que cuenta sin volver a recorrer el servidor.
        Se toma una copia de la lista: el índice puede cambiar de golpe si
        termina una reconstrucción mientras tanto."""
        for filas in list(self._indice.values()):
            yield from filas

    def stats(self) -> dict:
        """El estado del índice. Nunca lanza: lo piden la pantalla de «Soportes»,
        la ficha de cada glosa, el análisis y Diagnóstico, y ninguno puede
        caerse porque el servidor no conteste (18-11-2026)."""
        mirada = carpetas_del_servidor.mirar(self.raiz)
        return {
            "raiz": str(self.raiz),
            "raiz_existe": mirada.existe,
            # Por qué no se alcanza, con lo que contestó Windows. «» si se
            # alcanza o si la carpeta sencillamente no existe.
            "raiz_motivo": mirada.motivo,
            # A dónde va lo que se sube a mano: la carpeta propia del motor, o
            # la misma de arriba cuando no hay otra (`carpeta_de_lo_subido`).
            "carpeta_de_lo_subido": str(self.raices_extra[0])
            if self.raices_extra
            else str(self.raiz),
            "facturas_indexadas": len(self._indice),
            "archivos_escaneados": self._archivos_escaneados,
            # Los archivos del índice que se está usando, también mientras se
            # recorre el servidor (19-11-2026).
            "archivos_indexados": self._archivos_indexados
            if self._archivos_en_uso is None
            else self._archivos_en_uso,
            # Mientras se recorre: cuántos archivos lleva revisados ese recorrido.
            # None si no se está recorriendo.
            "avance_archivos": None if self._archivos_en_uso is None else self._archivos_indexados,
            "construido_en_epoch": self._construido_en,
            "construido_hace_seg": (
                round(time.time() - self._construido_en, 1) if self._construido_en else None
            ),
            "ttl_segundos": self.ttl_segundos,
            "construyendo": self._construyendo,
            "ultimo_error": self._ultimo_error,
            # Carpetas que el último recorrido no pudo listar. Lo que se sabía
            # de ellas se conservó (18-11-2026).
            "carpetas_no_leidas": self._carpetas_no_leidas,
        }

    def buscar(self, query: str, limite: int = 30, auto_rebuild: bool = True) -> list[dict]:
        """Búsqueda flexible sobre el índice — soporta facturas, ENV, EPS,
        nombres de archivos parciales. Devuelve hasta `limite` resultados
        AGRUPADOS por factura para que la UI los pueda mostrar como cards.

        Reglas de matching (en orden de prioridad):
          1. Si query parece factura (contiene 4+ dígitos), busca numérico
             exacto primero (igual que lookup).
          2. Sino, busca substring case-insensitive en eps, env, ruta,
             nombre_archivo de TODOS los entries.
          3. Si query tiene varias palabras, todas deben matchear (AND).

        Output: lista de grupos por factura:
            [
              {
                "factura": "HUS245200",
                "factura_norm": "245200",
                "eps": "ALIANZA MEDELLIN",
                "env": "ENV-189840-OK",
                "anio": 2024,
                "mes": "ENERO",
                "ruta_carpeta": "X:\\RADICACION DIGITAL\\...\\HUS245200",
                "archivos_count": 5,
                "archivos": [...],
                "tipos_detectados": ["FEV", "HEV", "RIPS"],
              },
              ...
            ]
        """
        # Igual que en lookup: con una reconstrucción en curso se responde con
        # lo que ya hay, nunca se hace esperar a la pantalla. Y tampoco se
        # reconstruye en el hilo del motor (14-10-2026).
        if (
            auto_rebuild
            and not self._construyendo
            and not self._esta_caliente()
            and self._puede_reconstruir_aqui()
        ):
            self.rebuild()
        if not query or len(query.strip()) < 2:
            return []

        q = query.strip().lower()
        # Limpiar query para detección numérica (ignorar HUS/guiones)
        q_solo_digitos = re.sub(r"[^\d]", "", q)
        es_factura_query = len(q_solo_digitos) >= 4

        # 1. Match exacto por factura si el query es numérico
        if es_factura_query:
            norm = normalizar_factura(q_solo_digitos)
            if norm in self._indice:
                entries = self._indice[norm]
                grupo = self._agrupar_entries_por_factura(entries)
                return list(grupo.values())[:limite]

        # 2. Búsqueda substring sobre todos los entries
        # Tokenizamos el query — todas las palabras deben matchear (AND)
        tokens = [t for t in re.split(r"\s+", q) if len(t) >= 2]
        if not tokens:
            return []

        coincidencias_por_factura: dict[str, list[SoporteEntry]] = {}
        for entries in self._indice.values():
            for e in entries:
                # Texto buscable: ruta + nombre archivo + eps + env + factura
                blob = " ".join(
                    [
                        (e.ruta or "").lower(),
                        (e.nombre_archivo or "").lower(),
                        (e.eps or "").lower(),
                        (e.env or "").lower(),
                        (e.factura or "").lower(),
                    ]
                )
                if all(tok in blob for tok in tokens):
                    coincidencias_por_factura.setdefault(e.factura, []).append(e)

        # Agrupar y ordenar
        grupos_dict = {}
        for factura, entries in coincidencias_por_factura.items():
            grupos_dict[factura] = self._agrupar_entries_por_factura(entries)[factura]

        # Ordenar: año desc, luego eps alfabético, luego factura
        grupos_ordenados = sorted(
            grupos_dict.values(),
            key=lambda g: (-(g.get("anio") or 0), g.get("eps") or "", g.get("factura") or ""),
        )
        return grupos_ordenados[:limite]

    def _agrupar_entries_por_factura(self, entries: list[SoporteEntry]) -> dict:
        """Helper para agrupar entries por factura. Devuelve dict
        {factura: grupo_dict}."""
        if not entries:
            return {}
        prioridad = {
            "factura_electronica": 0,
            "historia_clinica": 1,
            "rips": 2,
            "comprobante_recibido_cobro": 3,
            "furips": 4,
            "resultados_msps": 5,
            "xml_cufe": 6,
        }
        out: dict[str, dict] = {}
        for e in entries:
            fac = e.factura
            if fac not in out:
                # La carpeta del HUS — sube 1 nivel desde el archivo
                ruta_carpeta = e.ruta
                try:
                    import os as _os

                    ruta_carpeta = _os.path.dirname(e.ruta)
                except Exception:  # adorno: si no sale la carpeta, queda la ruta del archivo, que también sirve para abrirla
                    pass
                out[fac] = {
                    "factura": fac,
                    "factura_norm": e.factura_norm,
                    "eps": e.eps,
                    "env": e.env,
                    "anio": e.anio,
                    "mes": e.mes,
                    "ruta_carpeta": ruta_carpeta,
                    "archivos": [],
                    "tipos_detectados": set(),
                }
            out[fac]["archivos"].append(
                {
                    "tipo": e.tipo,
                    "tipo_codigo": e.tipo_codigo,
                    "nombre_archivo": e.nombre_archivo,
                    "ruta": e.ruta,
                    "extension": e.extension,
                    "tamano_kb": e.tamano_kb,
                }
            )
            if e.tipo_codigo:
                out[fac]["tipos_detectados"].add(e.tipo_codigo)

        # Ordenar archivos dentro de cada grupo + convertir set a list
        for fac, g in out.items():
            g["archivos"].sort(key=lambda a: (prioridad.get(a["tipo"], 99), a["nombre_archivo"]))
            g["archivos_count"] = len(g["archivos"])
            g["tipos_detectados"] = sorted(g["tipos_detectados"])
        return out


# Singleton lazy
_indexer_singleton: Optional[SoportesIndexer] = None
_singleton_lock = threading.Lock()


def get_indexer() -> SoportesIndexer:
    global _indexer_singleton
    if _indexer_singleton is None:
        with _singleton_lock:
            if _indexer_singleton is None:
                _indexer_singleton = SoportesIndexer()
    return _indexer_singleton


# ── El índice frío se calienta en un hilo aparte (14-10-2026) ─────────────
#
# El índice se enfría a las 6 horas del último recorrido y solo se recorre solo
# a las 2 a. m.: casi todo el día laboral está frío. La primera glosa que
# preguntaba por sus soportes lo reconstruía en el hilo del motor (ver
# `SoportesIndexer._puede_reconstruir_aqui`) y el motor entero se quedaba mudo
# mientras recorría el servidor de archivos. Lo vio Yesid el 14-10: subió el
# Excel de la recepción, el lote empezó a analizar, y cada vez que le dio
# «descargar» la página se cayó.
#
# 19-11-2026: ya no se enfría a las 6 horas sino a las 26
# (`HORAS_QUE_VALE_EL_INDICE`): de día está al día, y esto solo corre si el
# recorrido de la madrugada no se hizo o si el índice está vacío.
#
# La reconstrucción en curso, compartida por todas las glosas que la esperan.
_calentando: Optional[asyncio.Task] = None
# Cuántas consultas la están esperando ahora mismo (para el registro).
_esperando: int = 0
# Cada cuántos segundos se avisa que la espera sigue (revisión del 14-10-2026).
# Va por debajo de los 60 s con los que el canal de pasos en vivo de /analizar
# se da por terminado cuando no oye nada (`eventos_live.sse_analizar`): sin
# avisos, la pantalla dejaba de narrar y parecía que el motor se había caído.
_AVISO_CADA_S: float = 30.0


def _avisar(al_esperar: Optional[Callable[[int], None]], segundos: int) -> None:
    """Le cuenta a quien espera cuánto lleva. Un aviso que falla (la pantalla ya
    se cerró, por ejemplo) no detiene la espera."""
    if al_esperar is None:
        return
    try:
        al_esperar(segundos)
    except Exception as e:  # noqa: BLE001 — el aviso es un extra, la espera sigue
        logger.debug(f"[SOPORTES] No se pudo avisar la espera del índice: {e}")


def _hace_falta_calentarlo(indexador) -> bool:
    """¿La próxima consulta iría a reconstruir el índice?

    La misma prueba que hace `lookup()`: frío y nadie reconstruyéndolo. Un
    índice de mentiras (las pruebas) que no tiene esas piezas cuenta como
    listo: no hay nada que reconstruir.
    """
    esta_caliente = getattr(indexador, "_esta_caliente", None)
    if not callable(esta_caliente) or not callable(getattr(indexador, "rebuild", None)):
        return False
    if getattr(indexador, "_construyendo", False):
        return False
    return not esta_caliente()


async def indice_caliente_sin_congelar(
    al_esperar: Optional[Callable[[int], None]] = None,
) -> bool:
    """Deja el índice de soportes caliente sin tomarse el hilo del motor.

    Se llama al empezar el análisis de una glosa, en el lote de la recepción y
    en las demás rutas del motor que le preguntan al índice, ANTES de esas
    preguntas. Así ellas lo encuentran caliente y ven exactamente los mismos
    soportes que veían antes —el escrito no puede quedar diciendo «no hay
    soportes» porque el índice estaba frío—, pero el recorrido corre en un hilo
    aparte y el motor sigue atendiendo a todos mientras tanto.

    - Caliente: no hace nada.
    - Reconstruyéndose ya por otro lado (turno de las 2 a. m., «Reindexar
      ahora»): no espera, igual que la consulta («todavía no sé» no es «no hay»).
    - Frío: lo reconstruye en un hilo aparte y espera a que termine. Si llegan
      varias glosas a la vez, todas esperan esa MISMA reconstrucción, aunque
      ya vaya por la mitad.
    - La primera vez, abrir el índice guardado en disco (14,6 s medidos el
      11-09) también va al hilo aparte.
    - Nunca revienta: sin índice se sigue como antes.

    Devuelve True si tuvo que esperar una reconstrucción. Mientras espera
    —pueden ser minutos con el servidor real— llama `al_esperar(segundos)` al
    empezar y cada `_AVISO_CADA_S`, para que la pantalla diga que el motor
    sigue vivo (revisión del 14-10-2026, mandamiento 6); y deja en el registro
    cuántas consultas esperan y cuánto va.
    """
    global _calentando, _esperando
    espero = False
    try:
        if _indexer_singleton is None:
            await asyncio.to_thread(get_indexer)
        indexador = get_indexer()
        loop = asyncio.get_running_loop()
        tarea = _calentando
        # Ojo con el orden: la reconstrucción que arrancó OTRA glosa de este
        # mismo lote pone «construyendo» apenas empieza, y con esa bandera
        # `_hace_falta_calentarlo` diría que no hace falta. Esa se espera
        # siempre; solo la de otro (2 a. m., «Reindexar ahora») no se espera.
        ya_en_curso = tarea is not None and not tarea.done() and tarea.get_loop() is loop
        if not ya_en_curso:
            if not _hace_falta_calentarlo(indexador):
                return False
            logger.info(
                "[SOPORTES] El índice está frío: se reconstruye en un hilo aparte; "
                "el motor sigue atendiendo mientras tanto."
            )
            tarea = loop.create_task(asyncio.to_thread(indexador.rebuild))
            _calentando = tarea
        espero = True
        _esperando += 1
        inicio = time.monotonic()
        try:
            if ya_en_curso:
                logger.info(
                    "[SOPORTES] Otra consulta espera la misma actualización del índice "
                    f"({_esperando} esperando)."
                )
            while True:
                segundos = int(time.monotonic() - inicio)
                if segundos and not ya_en_curso:
                    # Solo quien la arrancó lo anota: un renglón por vuelta, no
                    # uno por cada glosa que espera.
                    logger.info(
                        f"[SOPORTES] El índice sigue actualizándose ({segundos} s, "
                        f"{_esperando} consulta(s) esperando); el motor sigue atendiendo."
                    )
                _avisar(al_esperar, segundos)
                # `asyncio.wait` no cancela la reconstrucción si se cancela quien
                # espera (la pantalla se cerró): sigue para las demás glosas,
                # igual que antes con `shield`.
                await asyncio.wait({tarea}, timeout=_AVISO_CADA_S)
                if tarea.done():
                    break
        finally:
            _esperando -= 1
        tarea.result()  # si el recorrido falló, se anota abajo
        return True
    except asyncio.CancelledError:
        raise
    except Exception as e:  # noqa: BLE001 — sin índice se sigue como antes
        logger.warning(f"[SOPORTES] No se pudo calentar el índice en un hilo aparte: {e}")
        return espero
