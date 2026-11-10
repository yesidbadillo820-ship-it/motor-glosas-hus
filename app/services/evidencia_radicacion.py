"""¿Quedó la evidencia de que el envío se subió a la plataforma? (RF-13, 09-11-2026)

Yesid, 09-11-2026, sobre las carpetas de `\\\\Prime\\radicacion_2026`: «estas
carpetas contienen los soportes que se envian a las entidades como la evidencias
de lo que se subio y eso es lo que yo quiero que el motro me revise [...] si todo
tiene su soporte de que se subio a la plataforma». Y qué es esa evidencia:
«pantallazos, pdf y imagenes».

Hasta hoy el informe de lo radicado (`informe_radicacion_y`) se fiaba del «OK» en
el nombre del envío (RF-07). No veía la evidencia porque el certificado de la
plataforma va suelto en la carpeta del envío, sin el número de la factura, y el
índice nocturno solo guarda lo que lleva ese número. Ejemplo real:
`11. NOVIEMBRE 2026 - SOPORTES RADICACION\\ALIANZA MEDELLIN\\KARIN\\ENV-237885-OK-C\\
Certificado_Carga_Soporte_20261105161338782_900006037.pdf`, con la factura en su
subcarpeta `HUS576677`.

LA REGLA (lo propuso Claude con la medición del 09-11 en el PC: 19.093 envíos de
febrero a noviembre, 13.020 con «OK»). Cada imagen o PDF del envío cae en una
clase:
  · EVIDENCIA: lo que dice que se subió (captura, certificado, acta o constancia
    de radicación, radicado, cargue, comprobante, correo de la plataforma), o una
    imagen sin el número de la factura (los pantallazos de Windows);
  · ERROR: el nombre dice «ERROR» (CUV falso, error de la plataforma);
  · SOPORTE: un soporte de la factura sin el nombre de la norma (FURIPS.pdf,
    HISTORIA CLINICA.pdf, FACTURA.pdf, OTROS.pdf…). No es evidencia;
  · DUDOSO: no se sabe qué es (un PDF con solo el número del envío, un nombre que
    no dice nada). Queda «por aclarar» hasta que Yesid diga qué es.
Los soportes con el nombre de la norma (FEV_…, HEV_…) o con el número de la
factura no son evidencia ni dudosos: son el paquete.

Con eso, cada envío sale: CON EVIDENCIA, SIN EVIDENCIA, POR ACLARAR o SOLO ERROR.
La lista de lo dudoso se vuelve evidencia o soporte cuando Yesid conteste: es
cambiar un patrón de aquí.
"""

from __future__ import annotations

import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional

CON_EVIDENCIA = "CON EVIDENCIA"
SIN_EVIDENCIA = "SIN EVIDENCIA"
POR_ACLARAR = "POR ACLARAR"
SOLO_ERROR = "SOLO ERROR"
# Para la factura radicada sin carpeta de envío (FAMISANAR usa carpetas por
# fecha) o cuando no se listaron las carpetas.
SIN_CARPETA_DE_ENVIO = "SIN CARPETA DE ENVÍO"
NO_SE_REVISO = "NO SE REVISÓ"
NO_SE_PUDO_LEER = "NO SE PUDO LEER LA CARPETA"

EVIDENCIA = "EVIDENCIA"
ERROR = "ERROR"
SOPORTE = "SOPORTE"
DUDOSO = "DUDOSO"

IMAGENES = frozenset(
    {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".jfif", ".heic"}
)

# El número de la factura en el nombre: «HUS576677», «HUS 576677», «HUS_576677».
_RE_FACTURA = re.compile(r"HUS[\s_]*0*(\d{4,12})", re.IGNORECASE)
_RE_ENVIO = re.compile(r"^\s*ENV[-_ ]?\s*(\d+)", re.IGNORECASE)
# El «OK» después del número del envío (RF-07): «ENV-231356-OK-C-DGH», «ENV-233845-OKDGH».
_RE_ENVIO_OK = re.compile(r"\d\D*OK", re.IGNORECASE)

# Lo que dice que se subió. Salió de los nombres reales de la medición del
# 09-11: «Captura de pantalla…» (4.265), «Correo de Hospital Universitario de
# Santander - Proceso en revisión Radicado No…» (1.171), «Acta Radicacion RAD-…»
# (680), «ConstanciaRadicacion…» (254), «Reporte_Facturas_Radicadas_Cargue…»,
# «CertificadoRadicado», «COMPROBANTE_FACTURA_CARGADA…», «ResultadoCargue…».
_RE_EVIDENCIA = re.compile(
    r"CAPTURA|PANTALLAZO|SCREENSHOT|RADICAD|RADICACION|CONSTANCIA|CARGUE|CARGADA|"
    r"BANDEJA DE ENTRADA|CORREO|COMPROBANTE_|CERTIFICADO ?RADICAD|CERTIFICADO_CARGA"
)
# Soportes de la factura con un nombre que no es el de la norma. «Resultado
# Validación», «VALIDACION-OK», «SOPORTES», «PARAFISCALES» y «Formato de
# Devolucion» se pasaron aquí el 09-11 sin preguntar: no dicen que algo se subió.
_RE_SOPORTE = re.compile(
    r"FURIPS|RIPS|HISTORIA|EPICRISIS|FACTURA|OTROS|ORDEN|AUTORIZACI|VALIDADOR|VALIDACI|"
    r"LISTA DE CHEQUEO|PDFSAM|HUWS|SOPORTES|PARAFISCALES|DEVOLUCI"
)
# «fv0900006037…pdf»: la factura de la DIAN.
_RE_FACTURA_DIAN = re.compile(r"^FV\d")
_RE_SOLO_NUMEROS = re.compile(r"[\d\s()_-]+")

# Los códigos de los soportes: los 16 del Anexo Técnico 2 y los que se usan
# aunque la norma no los traiga (la factura, el RIPS, el CUV, lo del ADRES).
_CODIGOS = frozenset(
    "HEV EPI PDX DQX RAN CRC TAP TNA FAT FMO OPF LDP HAU HAO HAM PDE "
    "FEV FVS FAC XML RIP RIPS CUV FUR SER IPO FURIPS".split()
)

MOTIVO_NUMERO_DEL_ENVIO = "PDF con el número del envío"
MOTIVO_OTRO_NUMERO = "PDF con un número que no es ni del envío ni de la factura"
MOTIVO_IMAGEN_CON_FACTURA = "imagen con el número de la factura"
MOTIVO_NOMBRE_MUDO = "el nombre no dice qué es"


def _es_soporte_de_la_norma(nombre: str) -> bool:
    n = nombre.upper()
    return any(n.startswith(c + s) for c in _CODIGOS for s in ("_", " ", "-"))


def numeros_de_factura(nombre: str) -> set[str]:
    """Los números de factura que trae un nombre, sin ceros a la izquierda."""
    return {m.group(1).lstrip("0") for m in _RE_FACTURA.finditer(nombre or "")}


def nombre_de_carpeta(carpeta: str) -> str:
    """El nombre de la carpeta, con «\\» o con «/» (la ruta del PC se prueba aquí)."""
    partes = re.split(r"[\\/]+", str(carpeta or "").rstrip("\\/"))
    return partes[-1] if partes else ""


def numero_del_envio(carpeta: str) -> str:
    """«237885» de «…\\ENV-237885-OK-C»; vacío si la carpeta no es de un envío."""
    m = _RE_ENVIO.match(nombre_de_carpeta(carpeta))
    return m.group(1) if m else ""


def dice_ok(carpeta: str) -> bool:
    """¿El nombre del envío dice «OK»? (RF-07: radicada)."""
    return bool(_RE_ENVIO_OK.search(nombre_de_carpeta(carpeta)))


def clase_de_archivo(
    nombre: str, numero_envio: str = "", numeros_factura: Iterable[str] = ()
) -> Optional[tuple[str, str]]:
    """(clase, motivo) de un archivo del envío, o None si no cuenta (un soporte
    bien nombrado, un archivo que no es imagen ni PDF)."""
    base, ext = os.path.splitext(nombre or "")
    ext = ext.lower()
    n = base.upper().strip()
    if ext not in IMAGENES and ext != ".pdf":
        return None
    if "ERROR" in n:
        return ERROR, "el nombre dice ERROR"
    if numeros_de_factura(nombre) or _es_soporte_de_la_norma(nombre):
        return (DUDOSO, MOTIVO_IMAGEN_CON_FACTURA) if ext in IMAGENES else None
    if _RE_EVIDENCIA.search(n):
        return EVIDENCIA, "el nombre dice que se subió"
    if "RECIBIDO" in n:
        # «576677-recibido.pdf»: con el número de la factura es su comprobante
        # de recibido (CRC); con otro número puede ser el acuse de la entidad.
        # No se adivina: queda por aclarar.
        numeros = {str(x).lstrip("0") for x in numeros_factura}
        if {d.lstrip("0") for d in re.findall(r"\d+", n)} & numeros:
            return SOPORTE, "comprobante de recibido de la factura sin el nombre de la norma"
        return DUDOSO, "«recibido» con un número que no es de la factura"
    if _RE_SOPORTE.search(n) or n in _CODIGOS or _RE_FACTURA_DIAN.match(n):
        return SOPORTE, "soporte sin el nombre de la norma"
    if n.startswith("CERTIFICADO"):
        return EVIDENCIA, "certificado de la plataforma"
    if ext in IMAGENES:
        return EVIDENCIA, "pantallazo"
    if _RE_SOLO_NUMEROS.fullmatch(n):
        digitos = re.sub(r"\D", "", n).lstrip("0")
        numeros = {str(x).lstrip("0") for x in numeros_factura}
        if numero_envio and digitos == numero_envio.lstrip("0"):
            return DUDOSO, MOTIVO_NUMERO_DEL_ENVIO
        if digitos and digitos in numeros:
            return SOPORTE, "soporte con el número de la factura sin «HUS»"
        return DUDOSO, MOTIVO_OTRO_NUMERO
    return DUDOSO, MOTIVO_NOMBRE_MUDO


@dataclass
class Veredicto:
    """Lo que se vio en un envío."""

    estado: str
    archivo: str = ""  # el que decide: la evidencia, el error o el dudoso
    evidencias: list[str] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)
    dudosos: list[str] = field(default_factory=list)
    soportes_sin_norma: list[str] = field(default_factory=list)

    @property
    def tiene_error(self) -> bool:
        return bool(self.errores)


def veredicto_del_envio(
    nombres: Iterable[str], numero_envio: str = "", numeros_factura: Iterable[str] = ()
) -> Veredicto:
    """CON EVIDENCIA si hay al menos una evidencia; si no, SOLO ERROR si hay un
    error; si no, POR ACLARAR si hay algo dudoso; si no, SIN EVIDENCIA."""
    numeros = [str(x) for x in numeros_factura]
    v = Veredicto(SIN_EVIDENCIA)
    destino = {
        EVIDENCIA: v.evidencias,
        ERROR: v.errores,
        DUDOSO: v.dudosos,
        SOPORTE: v.soportes_sin_norma,
    }
    for nombre in sorted(set(nombres), key=str.upper):
        c = clase_de_archivo(nombre, numero_envio, numeros)
        if c:
            destino[c[0]].append(nombre)
    if v.evidencias:
        v.estado, v.archivo = CON_EVIDENCIA, v.evidencias[0]
    elif v.errores:
        v.estado, v.archivo = SOLO_ERROR, v.errores[0]
    elif v.dudosos:
        v.estado, v.archivo = POR_ACLARAR, v.dudosos[0]
    return v


def carpeta_del_envio(carpeta: str) -> Optional[str]:
    """La carpeta del envío (`…\\ENV-237885-OK-C`) a la que pertenece una
    carpeta, con los mismos separadores de la ruta. None si no está en uno."""
    acumulado = ""
    for parte in re.split(r"([\\/]+)", str(carpeta or "")):
        acumulado += parte
        if parte and not re.fullmatch(r"[\\/]+", parte) and _RE_ENVIO.match(parte):
            return acumulado
    return None


def listar_envios(
    carpetas_envio: list[str],
    ya_listadas: Optional[dict[str, list]] = None,
    avance: Callable[[str], None] = lambda _t: None,
    hilos: int = 8,
    es_del_sistema: Callable[[str], bool] = lambda _n: False,
) -> tuple[dict[str, list[str]], dict[str, str]]:
    """Los nombres de los archivos de cada envío, con sus subcarpetas.

    Solo lee. Las subcarpetas que el informe ya listó (las de cada factura) no
    se vuelven a leer: sus nombres salen de `ya_listadas` (carpeta → archivos
    con `.nombre`). Devuelve los nombres por envío y los envíos que no se
    pudieron leer, con el motivo."""
    ya = ya_listadas or {}
    resultado: dict[str, list[str]] = {}
    ilegibles: dict[str, str] = {}
    lock = threading.Lock()
    hechas = [0]

    def una(carpeta: str):
        nombres: list[str] = []
        pendientes = [carpeta]
        while pendientes:
            c = pendientes.pop()
            if c != carpeta and c in ya:
                nombres.extend(a.nombre for a in ya[c])
                continue
            try:
                with os.scandir(c) as it:
                    for d in it:
                        try:
                            if d.is_dir():
                                pendientes.append(d.path)
                            elif d.is_file() and not es_del_sistema(d.name):
                                nombres.append(d.name)
                        except OSError:
                            continue
            except OSError as e:
                if c == carpeta:
                    motivo = (
                        "Ya no existe: la renombraron o la movieron."
                        if isinstance(e, FileNotFoundError)
                        else (
                            "El motor no tiene permiso para abrirla."
                            if isinstance(e, PermissionError)
                            else f"Error del sistema: {e.strerror or e}"
                        )
                    )
                    return carpeta, motivo
        return carpeta, nombres

    with ThreadPoolExecutor(max_workers=max(1, hilos)) as pool:
        for carpeta, salida in pool.map(una, carpetas_envio):
            with lock:
                hechas[0] += 1
                if isinstance(salida, str):
                    ilegibles[carpeta] = salida
                else:
                    resultado[carpeta] = salida
                if hechas[0] % 500 == 0 or hechas[0] == len(carpetas_envio):
                    avance(
                        f"Buscando la evidencia de la radicación: {hechas[0]:,} de "
                        f"{len(carpetas_envio):,} envíos".replace(",", ".")
                    )
    return resultado, ilegibles
