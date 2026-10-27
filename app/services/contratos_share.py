r"""Contratos y tarifas del share: qué documentos hay por EPS y cuál se propone como vigente.

26-10-2026, MG-13 (`docs/DECISIONES_DEL_AUDITOR.md`). Yesid pidió unir las
pantallas Contratos y Tarifas y anclarlas a las carpetas oficiales, para que
el motor tenga «los argumentos válidos y reales» y, en una glosa de tarifa,
sepa el valor real del contrato. Las carpetas viven en el servidor de cartera,
`\\Prime\servidor_cartera_glosas` (la `Z:` de los PC, G-10).

LO QUE HAY ALLÁ (inventario del 26-10, 1.545 archivos). Cada EPS ordena su
carpeta a su manera —por año, por mes, por persona («JEFE VIANNY»), por
contrato—, y junto a los contratos hay correos impresos, propuestas, actas y
copias repetidas. Por eso, por decisión de Yesid, el motor PROPONE cuál es el
contrato vigente y cuál su tarifario, y el coordinador lo confirma. Hasta que
se confirme, nada de esto entra al dictamen.

Lo que hace este módulo:
- recorre `7. CONTRATOS Y MINUTAS` solo leyendo, sin abrir ningún archivo;
- deja por fuera `17. SOPORTES TRAMITE INICIAL`, que puede traer datos de
  pacientes, y los archivos de sistema (`.ini`, `.lnk`…);
- dice de qué pagador es cada carpeta, con el mismo nombre que usa la malla;
- clasifica cada documento por su nombre (contrato, otrosí, tarifario, acta,
  correo, propuesta…);
- propone el contrato y el tarifario más recientes de cada pagador.

`CONTRATOS VIGENCIA ANTERIOR` se recorre aparte: sirve para glosas de servicios
prestados con un contrato que ya terminó, pero nunca se propone como vigente.
"""

from __future__ import annotations

import os
import re
import threading
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

# La carpeta de coordinación del servidor de cartera (Z: en los PC). Se puede
# cambiar con CONTRATOS_SHARE_ROOT, por ejemplo para las pruebas.
RAIZ_POR_DEFECTO = (
    r"\\Prime\servidor_cartera_glosas\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS"
    r"\0-INFORMACION COORDINACION"
)
CARPETA_CONTRATOS = "7. CONTRATOS Y MINUTAS"
CARPETA_VIGENCIA_ANTERIOR = "CONTRATOS VIGENCIA ANTERIOR"

# Puede traer historia clínica y otros soportes de pacientes (MG-13).
NO_SE_RECORRE = ("17. SOPORTES TRAMITE INICIAL",)
EXTENSIONES_DE_SISTEMA = {".ini", ".lnk", ".tmp", ".db", ".cmd"}
EXCEL = {".xlsx", ".xls", ".xlsb", ".xlsm"}

# Lo que coordinación puede confirmar, y de qué tipo de archivo.
ROLES = ("contrato", "otrosi", "tarifario")
_EXTENSIONES_DEL_ROL = {
    "contrato": {".pdf", ".doc", ".docx", ".tif", ".tiff"},
    "otrosi": {".pdf", ".doc", ".docx", ".tif", ".tiff"},
    "tarifario": EXCEL,
}

# Nombre de la carpeta → pagador, con el nombre que usa la malla
# (app/services/malla_contractual.py). Lo que no está acá queda con el nombre
# de su carpeta en mayúsculas.
CARPETA_A_PAGADOR = {
    "COMPANIA DE SEGUROS DE VIDA AURORA S.A": "AURORA",
    # Yesid, 26-10-2026: «DISPENSARIO MEDICO BUCARAMANGA porque tambien hay
    # dispensario naval y aero». BASER 5 es el mismo: su contrato viejo es el
    # «CD 316-DIGSA-DMBUG-2020 … EJERCITO NACIONAL».
    "DISPENSARIO MEDICO DE BUCARAMANGA": "DISPENSARIO MEDICO BUCARAMANGA",
    "BASER 5-SANIDAD MILITAR": "DISPENSARIO MEDICO BUCARAMANGA",
    # Nombres viejos de CONTRATOS VIGENCIA ANTERIOR. AURORA-INPEC lo pidió
    # revisar Yesid (26-10): sus archivos son «Aurora 001_2010» y sus prórrogas
    # de 2011, la misma aseguradora. Los otros tres los propuso Claude por el
    # nombre. FIDEICOMISO (P-115, 27-10): su único archivo, «Otrosí prorroga y
    # adicion-8», es el OTROSÍ n.° 13 al contrato IPS-001B-2022 del Fondo
    # Nacional de Salud PPL (Fiduprevisora), firmado el 31-05-2024: es de PPL.
    "AURORA-INPEC": "AURORA",
    "FIDEICOMISO": "PPL",
    "SSSANTANDER": "SECRETARIA DE SANTANDER",
    "POLINAL": "POLICIA NACIONAL",
    "SALUDVIDA": "SALUD VIDA",
}

# Cómo se llama en la malla (app/services/malla_contractual.py) un pagador que
# en esta pantalla lleva otro nombre.
PAGADOR_EN_LA_MALLA = {"DISPENSARIO MEDICO BUCARAMANGA": "DISPENSARIO MEDICO"}


def raiz() -> str:
    return os.getenv("CONTRATOS_SHARE_ROOT", "").strip() or RAIZ_POR_DEFECTO


def _sin_tildes(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in t if not unicodedata.combining(c)).upper()


def pagador_de_la_carpeta(carpeta: str, subruta: str = "", nombre: str = "") -> str:
    """El pagador de una carpeta del share, como lo nombra la malla.

    La Policía tiene contratos aparte para oncología, y la malla los trata
    como dos pagadores: lo que esté en una subcarpeta de oncología, o se llame
    así («TARIFARIO NUEVAS TARIFAS 2025 -ONCOLOGIA.xlsx», guardado con los de
    la general), va a «POLICIA NACIONAL ONCOLOGIA».
    """
    clave = re.sub(r"\s+", " ", _sin_tildes(carpeta)).strip()
    pagador = CARPETA_A_PAGADOR.get(clave, clave)
    if pagador == "POLICIA NACIONAL" and "ONCOLOGI" in _sin_tildes(f"{subruta} {nombre}"):
        return "POLICIA NACIONAL ONCOLOGIA"
    return pagador


def tipo_de_documento(nombre: str, subruta: str = "") -> str:
    """Qué es un archivo, por su nombre. Es solo una propuesta: lo confirma el
    coordinador. El orden importa: «CORREO NOTIFICACION DEL CONTRATO» es un
    correo, no un contrato, y «PROPUESTA ECONOMICA CONTRATO…» es una propuesta.
    En una carpeta de un otrosí («OTRO SI 12-12-2025»), la minuta es el otrosí.
    """
    tipo = _tipo_por_el_nombre(nombre)
    en_un_otrosi = any(
        re.match(r"(OTRO ?SI|OTROSI)\b", _sin_tildes(c).strip())
        for c in re.split(r"[\\/]", subruta)
    )
    return "otrosi" if tipo == "contrato" and en_un_otrosi else tipo


def _tipo_por_el_nombre(nombre: str) -> str:
    ext = Path(nombre).suffix.lower()
    n = _sin_tildes(Path(nombre).stem)
    n = re.sub(r"[_\-.]+", " ", n)
    if re.search(r"\bCORREO\b|BANDEJA DE ENTRADA|\bSOGO\b|WHATSAPP", n):
        return "correo"
    if ext in {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".jfif"}:
        return "imagen"
    if ext in {".zip", ".rar", ".7z"}:
        return "comprimido"
    if "PROPUESTA" in n or "OFERTA" in n:
        return "propuesta"
    if "MALLA" in n:
        return "malla"
    if re.search(r"CARTA DE INICIO|INICIO DE EJECUCION", n):
        return "acta_inicio"
    if "CARTA" in n and "INTENCI" in n:
        return "carta_intencion"
    if re.search(r"OTRO ?SI|MODIFICATORIO|MODIFICACION|PRORROGA|\bADICION\b", n):
        return "otrosi"
    # «OT3-0525-2017-MINUTA…» es la minuta del otrosí 3 del contrato 0525; el
    # Excel con el mismo prefijo es su anexo de tarifas.
    if re.match(r"OT ?\d+\b", n) and ext not in EXCEL:
        return "otrosi"
    if ext in EXCEL:
        if re.search(r"TARIF|ANEXO|PRECIO|\bAT\b|CUPS", n):
            return "tarifario"
        return "hoja"
    if re.search(r"ANEXO", n) and re.search(r"TARIF|SERVICIO|MEDICAMENTO|SUMINISTRO", n):
        return "anexo_tarifario"
    if re.search(r"ACUERDO TARIF", n):
        return "anexo_tarifario"
    if re.search(r"\bACTA\b", n):
        return "acta"
    # La carta que lo envía, la que notifica su terminación…: traen la palabra
    # «contrato», pero no son el contrato.
    if re.search(r"TERMINACION|NOTIFICACION|LIQUIDACION|\bENVIO\b", n):
        return "otro"
    if re.search(r"CONTRATO|MINUTA|\bCTO\b|ACUERDO", n):
        return "contrato"
    return "otro"


def _anio(subruta: str, nombre: str, modificado: datetime) -> int:
    """El año del documento: el de su carpeta («2025», «ABRIL 2026»), si no el
    del nombre, y si no el de la última modificación."""
    for texto in (subruta, nombre):
        anios = [int(a) for a in re.findall(r"(?<!\d)(20[12]\d)(?!\d)", texto or "")]
        if anios:
            return max(anios)
    return modificado.year


@dataclass
class Documento:
    pagador: str
    ruta_relativa: str  # desde la carpeta de contratos, con «\»
    nombre: str
    extension: str
    tipo: str
    anio: int
    kb: int
    modificado: str  # AAAA-MM-DD
    vigencia_anterior: bool = False


@dataclass
class Carpeta:
    pagador: str
    documentos: list[Documento] = field(default_factory=list)
    propuesta: dict[str, Any] = field(default_factory=dict)

    def como_dict(self) -> dict[str, Any]:
        por_tipo: dict[str, int] = {}
        for d in self.documentos:
            por_tipo[d.tipo] = por_tipo.get(d.tipo, 0) + 1
        return {
            "pagador": self.pagador,
            "total": len(self.documentos),
            "por_tipo": por_tipo,
            "propuesta": self.propuesta,
            "documentos": [asdict(d) for d in self.documentos],
        }


def _mas_reciente(docs: list[Documento]) -> Documento | None:
    if not docs:
        return None
    return max(docs, key=lambda d: (d.anio, d.modificado, d.nombre))


def _clave(texto: str) -> str:
    """Sin tildes ni puntuación, para comparar números de contrato con rutas."""
    return re.sub(r"[^A-Z0-9]", "", _sin_tildes(texto))


# Lo que nunca es el contrato, aunque traiga su número (el correo que lo
# notifica, la propuesta, el acta de inicio…).
_NUNCA_ES_EL_CONTRATO = {
    "correo",
    "propuesta",
    "acta_inicio",
    "carta_intencion",
    "malla",
    "imagen",
    "comprimido",
    "tarifario",
    "hoja",
}


def numeros_de_la_malla(pagador: str) -> tuple[list[str], list[str]]:
    """Los números de contrato que la malla conoce para el pagador, listos para
    buscarlos en las rutas: (los vigentes hoy, los demás). COOSALUD y SALUD MIA
    tienen dos vigentes a la vez. Los muy cortos («525») se dejan por fuera:
    casarían con cualquier cosa."""
    from datetime import date

    from app.services import malla_contractual as malla

    hoy = date.today()
    vigentes: list[str] = []
    otros: list[str] = []
    en_la_malla = PAGADOR_EN_LA_MALLA.get(pagador, pagador)
    contratos = malla.contratos_de(en_la_malla)
    # La malla empareja por palabras: «POLICIA NACIONAL» trae también el de
    # «POLICIA NACIONAL ONCOLOGIA». Si hay contratos con el nombre exacto, solo
    # esos.
    exactos = [c for c in contratos if _sin_tildes(c.pagador) == _sin_tildes(en_la_malla)]
    # Un número rige si cualquiera de sus renglones rige hoy: el IPS-001B-2022
    # de PPL venció, pero su otrosí 26 (mismo número) lo prorrogó.
    rige_hoy: dict[str, bool] = {}
    for c in exactos or contratos:
        # «IPS-001B-2022 Otrosí N° 26»: el número del contrato es lo de antes.
        clave = _clave(re.split(r"(?i)otro\s*s[ií]", c.numero or "")[0])
        if len(clave) < 6:
            continue
        rige = c.desde <= hoy and (c.hasta is None or hoy <= c.hasta)
        rige_hoy[clave] = rige_hoy.get(clave, False) or rige
    for clave, rige in rige_hoy.items():
        (vigentes if rige else otros).append(clave)
    return vigentes, otros


def _con_el_numero(vigentes: list[Documento], numeros: list[str]) -> list[Documento]:
    """Los PDF que traen alguno de los números. Si el número está en el nombre
    del archivo, vale cualquier PDF que no sea un correo, una propuesta…; si
    solo está en la carpeta, el archivo tiene que decir que es un contrato (en
    la carpeta del contrato de la Policía de 2026 está también «CTR MUNICIPOS»)."""
    elegidos = []
    for d in vigentes:
        if d.extension != ".pdf" or d.tipo in _NUNCA_ES_EL_CONTRATO or d.tipo == "otrosi":
            continue
        en_el_nombre = any(n in _clave(d.nombre) for n in numeros)
        en_la_ruta = any(n in _clave(d.ruta_relativa) for n in numeros)
        if en_el_nombre or (en_la_ruta and d.tipo == "contrato"):
            elegidos.append(d)
    return elegidos


def proponer(
    docs: list[Documento], numeros: tuple[list[str], list[str]] | None = None
) -> dict[str, Any]:
    """Los contratos, el tarifario y los otrosíes que se proponen como vigentes.

    Los contratos: los PDF que traen un número de contrato de la malla, primero
    los de los contratos vigentes hoy (en el share muchos se llaman solo por su
    número, como «CSA2025EVE3A005 HUS FIRMX2.pdf»); si ninguno lo trae, los
    marcados como contrato del año más reciente. Pueden ser varios: COOSALUD
    tiene dos a la vez. Solo se propone: lo confirma el coordinador (MG-13).

    `origen` dice de dónde salió: `malla_vigente`, `malla_no_vigente` (el
    número es de un contrato que según la malla no rige hoy: vencido o
    futuro), `mas_reciente` (ningún archivo trae los números de la malla) o
    `sin_numero_en_la_malla`. La malla del motor es una foto (28-07): si el
    número que conoce ya no rige y en el share hay un contrato más nuevo (por
    año y fecha: la Policía renueva dentro del mismo año), se proponen los
    dos, para que coordinación escoja.
    """
    vigentes = [d for d in docs if not d.vigencia_anterior]
    marcados = [
        d
        for d in vigentes
        if d.tipo == "contrato" and d.extension in _EXTENSIONES_DEL_ROL["contrato"]
    ]
    contratos: list[Documento] = []
    origen = None
    for grupo, de_donde in zip(numeros or ([], []), ("malla_vigente", "malla_no_vigente")):
        contratos = _con_el_numero(vigentes, grupo) if grupo else []
        if contratos:
            origen = de_donde
            break
    if contratos and origen == "malla_no_vigente":
        hasta = max((d.anio, d.modificado) for d in contratos)
        contratos += [d for d in marcados if (d.anio, d.modificado) > hasta and d not in contratos]
    if not contratos and marcados:
        ultimo = max(d.anio for d in marcados)
        contratos = [d for d in marcados if d.anio == ultimo]
        origen = "mas_reciente" if any(numeros or ()) else "sin_numero_en_la_malla"
    contratos.sort(key=lambda d: (-d.anio, d.ruta_relativa))
    tarifario = _mas_reciente([d for d in vigentes if d.tipo == "tarifario"])
    otrosies = []
    if contratos:
        desde = min(d.anio for d in contratos)
        otrosies = sorted(
            (d for d in vigentes if d.tipo == "otrosi" and d.anio >= desde),
            key=lambda d: (d.anio, d.modificado),
        )
    return {
        "contratos": [d.ruta_relativa for d in contratos],
        "tarifario": tarifario.ruta_relativa if tarifario else None,
        "otrosies": [d.ruta_relativa for d in otrosies],
        "origen": origen,
    }


def _documento(partes: tuple[str, ...], st: os.stat_result, anterior: bool) -> Documento:
    """Un documento, con sus partes desde la carpeta de contratos. El tamaño y
    la fecha vienen del mismo listado de la carpeta: en Windows no hace falta
    otra vuelta al servidor por cada archivo, y un archivo de ruta larga no se
    pierde por no poder abrir su ruta completa."""
    nombre = partes[-1]
    subruta = "\\".join(partes[1:-1])
    modificado = datetime.fromtimestamp(st.st_mtime)
    return Documento(
        pagador=pagador_de_la_carpeta(partes[0], subruta, nombre),
        ruta_relativa="\\".join(partes),
        nombre=nombre,
        extension=Path(nombre).suffix.lower(),
        tipo=tipo_de_documento(nombre, subruta),
        anio=_anio(subruta, nombre, modificado),
        kb=int(st.st_size / 1024),
        modificado=modificado.strftime("%Y-%m-%d"),
        vigencia_anterior=anterior,
    )


def _partes_de_la_vigencia_anterior(partes: tuple[str, ...]) -> tuple[str, ...]:
    """Las partes de un documento de vigencia anterior, con la carpeta del
    pagador primero y sin el año («COOSALUD 2014» → «COOSALUD»). La mitad de
    esa carpeta está un nivel más abajo, dentro de «CONTRATOS ESE HUS - EPS-
    EPSS Y SS», que solo agrupa. La carpeta con su año sigue en la subruta,
    para que el documento conserve su año."""
    if len(partes) <= 2:
        return ("SIN PAGADOR",) + partes[1:]
    resto = partes[1:]
    if _sin_tildes(resto[0]).startswith("CONTRATOS ") and len(resto) > 2:
        resto = resto[1:]
    sin_anio = re.sub(r"[\s_\-]+(19|20)\d\d(\s*-\s*(19|20)\d\d)?$", "", resto[0]).strip()
    return (sin_anio or resto[0],) + resto


def ruta_para_leer(ruta: str, es_windows: bool | None = None) -> str:
    r"""En Windows, la ruta con el prefijo largo (`\\?\UNC\…`, `\\?\Z:\…`).

    Sin LongPathsEnabled, Windows no abre rutas de más de 260 caracteres, y con
    la raíz real del share 61 archivos del inventario del 26-10 pasan de ese
    límite. Con el prefijo, el límite es de 32.767. Las rutas relativas que ve
    el auditor no cambian: se calculan desde la carpeta de contratos.
    """
    if es_windows is None:
        es_windows = os.name == "nt"
    if not es_windows or ruta.startswith("\\\\?\\"):
        return ruta
    if ruta.startswith("\\\\"):
        return "\\\\?\\UNC\\" + ruta[2:]
    if re.match(r"^[A-Za-z]:\\", ruta):
        return "\\\\?\\" + ruta
    return ruta


def _es_de_sistema(nombre: str) -> bool:
    return Path(nombre).suffix.lower() in EXTENSIONES_DE_SISTEMA or nombre.startswith("~$")


_NO_SE_RECORRE = {_sin_tildes(n) for n in NO_SE_RECORRE}


def _archivos(base: str, no_leidas: list[str]):
    """Los archivos debajo de `base`, como (partes desde `base`, stat). Lo que no
    se puede listar se anota en `no_leidas` (ruta relativa) en vez de saltarse
    en silencio. Si la carpeta misma no se puede listar, sale el error."""
    pendientes: list[tuple[str, tuple[str, ...]]] = [(base, ())]
    while pendientes:
        actual, partes = pendientes.pop()
        try:
            with os.scandir(actual) as it:
                entradas = list(it)
        except OSError:
            if not partes:
                raise
            no_leidas.append("\\".join(partes))
            continue
        for e in entradas:
            try:
                if e.is_dir(follow_symlinks=False):
                    if _sin_tildes(e.name).strip() not in _NO_SE_RECORRE:
                        pendientes.append((e.path, partes + (e.name,)))
                    continue
                if _es_de_sistema(e.name):
                    continue
                yield partes + (e.name,), e.stat(follow_symlinks=False)
            except OSError:
                no_leidas.append("\\".join(partes + (e.name,)))


def _no_se_alcanza(base: Path, e: OSError | None = None) -> dict[str, Any]:
    if isinstance(e, PermissionError):
        motivo = " La cuenta con la que corre el motor no tiene permiso sobre esa carpeta."
    elif e is not None and not isinstance(e, FileNotFoundError):
        motivo = f" Windows contestó: {e.strerror or e}."
    else:
        motivo = ""
    return {
        "accesible": False,
        "carpeta": str(base),
        "pagadores": [],
        "aviso": (
            "El motor no alcanza la carpeta de contratos del servidor de cartera."
            + motivo
            + " Revise que el PC del motor tenga acceso a \\\\Prime\\servidor_cartera_glosas"
            " y oprima «Volver a leer el share»."
        ),
    }


def recorrer(raiz_share: str | None = None) -> dict[str, Any]:
    """Los documentos del share por pagador, con la propuesta de cada uno.

    Solo lee los nombres, tamaños y fechas: no abre ningún archivo. Si la
    carpeta no se alcanza (sin red, sin permiso), lo dice en vez de fallar, y
    si una parte no se pudo leer, la cuenta y lo avisa.
    """
    base = Path(raiz_share or raiz()) / CARPETA_CONTRATOS
    no_leidas: list[str] = []
    carpetas: dict[str, Carpeta] = {}
    try:
        for partes, st in _archivos(ruta_para_leer(str(base)), no_leidas):
            if len(partes) < 2:
                continue  # un archivo suelto en la raíz no es de ningún pagador
            anterior = _sin_tildes(partes[0]) == CARPETA_VIGENCIA_ANTERIOR
            if anterior:
                doc = _documento(_partes_de_la_vigencia_anterior(partes), st, True)
                doc.ruta_relativa = "\\".join(partes)
            else:
                doc = _documento(partes, st, False)
            carpetas.setdefault(doc.pagador, Carpeta(doc.pagador)).documentos.append(doc)
    except OSError as e:
        return _no_se_alcanza(base, e)
    for c in carpetas.values():
        c.documentos.sort(key=lambda d: (d.vigencia_anterior, -d.anio, d.ruta_relativa))
        try:
            numeros = numeros_de_la_malla(c.pagador)
        except Exception:  # noqa: BLE001 — sin la malla, se propone solo por nombre
            numeros = ([], [])
        c.propuesta = proponer(c.documentos, numeros)
    resultado: dict[str, Any] = {
        "accesible": True,
        "carpeta": str(base),
        "pagadores": [carpetas[p].como_dict() for p in sorted(carpetas)],
        "no_leidos": len(no_leidas),
        "carpetas_no_leidas": sorted(no_leidas)[:20],
    }
    if no_leidas:
        resultado["aviso"] = (
            f"{len(no_leidas)} carpeta(s) o archivo(s) del share no se pudo leer (sin permiso, "
            "ruta muy larga o el servidor no contestó): lo que esté ahí no aparece abajo."
        )
    return resultado


# La lectura del share. Una sola a la vez, en un hilo aparte: quien la pide la
# espera unos segundos y, si el share no contesta, sigue con lo último leído.
# Nunca se espera con una conexión a la base tomada (revisión en contra del
# 26-10: 15 peticiones esperando así agotan las 5+10 conexiones del motor, la
# misma huella del congelón de las 9:46).
_memoria: dict[str, Any] = {}
_candado = threading.Lock()
MEMORIA_S = 600.0
ESPERA_S = 15.0


def olvidar_lo_leido() -> None:
    with _candado:
        _memoria.clear()
        _memoria.update(cuando=0.0, raiz=None, resultado=None, hilo=None)


olvidar_lo_leido()


def _leer(actual: str) -> None:
    import logging
    import time

    from app.core.tz import TZ_BOGOTA

    try:
        resultado = recorrer(actual)
    except Exception as e:  # noqa: BLE001 — el hilo no puede morir con la lectura a medias
        logging.getLogger("motor_glosas").exception("[CONTRATOS-SHARE] falló la lectura")
        resultado = {
            "accesible": False,
            "carpeta": actual,
            "pagadores": [],
            "aviso": f"El motor no pudo leer el share: {e}. Oprima «Volver a leer el share».",
        }
    resultado["leido_en"] = datetime.now(TZ_BOGOTA).strftime("%Y-%m-%d %H:%M")
    with _candado:
        _memoria.update(cuando=time.monotonic(), raiz=actual, resultado=resultado, hilo=None)


def recorrer_con_memoria(
    forzar: bool = False, max_edad_s: float = MEMORIA_S, espera_s: float | None = None
) -> dict[str, Any]:
    """Lo leído del share, guardado unos minutos: la pantalla lo pide al
    abrirse y no hace falta volver a preguntarle al servidor cada vez. Con
    `forzar` se lee de nuevo (botón «Volver a leer el share»).

    Si ya hay una lectura en curso, no se empieza otra: se espera esa. Y nadie
    espera más de `espera_s` (`ESPERA_S`): si el share no ha contestado, sale
    lo último leído (o nada) con `leyendo: True`, y la lectura sigue sola.
    Lo guardado y al día sale sin esperar, pero si hay una lectura en curso
    también dice `leyendo`: la pantalla sigue preguntando hasta ver lo nuevo.
    """
    import time

    espera_s = ESPERA_S if espera_s is None else espera_s
    actual = raiz()
    with _candado:
        guardado = _memoria["resultado"] if _memoria["raiz"] == actual else None
        al_dia = time.monotonic() - _memoria["cuando"] < max_edad_s
        hilo = _memoria["hilo"]
        leyendo = hilo is not None and hilo.is_alive()
        if guardado is not None and al_dia and not forzar:
            return _con_aviso_de_lectura(guardado, actual) if leyendo else guardado
        if not leyendo:
            hilo = threading.Thread(
                target=_leer, args=(actual,), name="share-contratos", daemon=True
            )
            _memoria["hilo"] = hilo
            hilo.start()
    hilo.join(espera_s)
    with _candado:
        if not hilo.is_alive() and _memoria["raiz"] == actual:
            return _memoria["resultado"]
        guardado = _memoria["resultado"] if _memoria["raiz"] == actual else None
    return _con_aviso_de_lectura(guardado, actual)


def _con_aviso_de_lectura(guardado: dict[str, Any] | None, actual: str) -> dict[str, Any]:
    aviso = (
        "El motor está leyendo el share y el servidor todavía no termina de contestar"
        + (f": se muestra lo leído el {guardado.get('leido_en')}." if guardado else ".")
        + " Se actualiza solo en unos segundos."
    )
    if guardado is None:
        return {
            "accesible": False,
            "leyendo": True,
            "carpeta": actual,
            "pagadores": [],
            "aviso": aviso,
        }
    return {**guardado, "leyendo": True, "aviso": aviso}


# ─── Lo que confirma el coordinador (MG-13) ─────────────────────────────────


# ─── Lo que lee el dictamen (MG-13, pieza 3a, 26-10-2026) ───────────────────
# `get_contrato` corre unas 12 veces por análisis: lo confirmado se guarda unos
# segundos, y confirmar o quitar en la pantalla lo renueva de una vez.
_confirmados_memo: dict[str, Any] = {"cuando": 0.0, "datos": None}
CONFIRMADOS_MEMORIA_S = 30.0


def olvidar_confirmados() -> None:
    _confirmados_memo.update(cuando=0.0, datos=None)


def _anio_de_la_ruta(ruta: str) -> int | None:
    """El año que dicen la carpeta o el nombre («ASMET SALUD\\CONTRATO 2020\\…»)."""
    anios = [int(a) for a in re.findall(r"(?<!\d)(20[12]\d)(?!\d)", ruta or "")]
    return max(anios) if anios else None


def _confirmados_vigentes() -> dict[str, list[dict[str, Any]]]:
    import time

    ahora = time.monotonic()
    if (
        _confirmados_memo["datos"] is not None
        and ahora - _confirmados_memo["cuando"] < CONFIRMADOS_MEMORIA_S
    ):
        return _confirmados_memo["datos"]
    datos: dict[str, list[dict[str, Any]]] = {}
    try:
        import app.database as _db

        s = _db.SessionLocal()
        try:
            datos = confirmados_por_pagador(s)
        finally:
            s.close()
    except Exception:  # noqa: BLE001 — sin la base, el dictamen sigue como antes
        datos = {}
    _confirmados_memo.update(cuando=ahora, datos=datos)
    return datos


def _palabras(texto: str) -> list[str]:
    return re.sub(r"[^A-Z0-9 ]", " ", _sin_tildes(texto)).split()


# Las palabras de más que puede traer el nombre de la EPS sin volverla otra
# entidad («ASMET SALUD EPS S.A.S. - SUBSIDIADO»). Cualquier otra —NORTE,
# MUNICIPAL, SOAT…— cambia de entidad o de régimen, y entonces el contrato del
# share no es el suyo (revisión en contra del 26-10: «SECRETARIA DE SALUD DE
# NORTE DE SANTANDER» recibía el de Santander, y una aseguradora SOAT, el
# contrato ARL; la malla tampoco se los da, regla del 31-08).
_PALABRAS_DE_FORMA = {
    "EPS", "EPSS", "EPSI", "ESS", "S", "A", "SA", "SAS", "LTDA", "DE", "DEL", "LA", "LAS",
    "LOS", "EL", "Y", "SALUD", "ENTIDAD", "PROMOTORA", "COMPANIA", "CIA",
    "CONTRIBUTIVO", "SUBSIDIADO", "REGIMEN",
}  # fmt: skip


def contrato_confirmado_para(eps: str) -> dict[str, Any] | None:
    """El contrato que confirmó coordinación para esta EPS, o None.

    Empareja como la malla: todas las palabras del pagador del share, como
    palabras completas, en el nombre de la EPS («ASMET SALUD EPS S.A.S.» →
    ASMET SALUD); si dos sirven, gana el más específico. Hace falta un
    documento confirmado como contrato: un tarifario solo no basta. Devuelve
    {pagador, documentos: [{rol, nombre, ruta_relativa, anio, confirmado_por,
    confirmado_en}]}, contratos primero.
    """
    palabras_eps = set(_palabras(eps))
    if not palabras_eps:
        return None
    candidatos = []
    for pagador, docs in _confirmados_vigentes().items():
        palabras = _palabras(pagador)
        if (
            palabras
            and all(p in palabras_eps for p in palabras)
            and palabras_eps - set(palabras) <= _PALABRAS_DE_FORMA
            and any(d.get("rol") == "contrato" for d in docs)
        ):
            candidatos.append((len(palabras), pagador, docs))
    if not candidatos:
        return None
    _, pagador, docs = max(candidatos, key=lambda c: (c[0], c[1]))
    orden = {r: i for i, r in enumerate(ROLES)}
    return {
        "pagador": pagador,
        "documentos": [
            {
                "rol": d.get("rol"),
                "nombre": d.get("nombre"),
                "ruta_relativa": d.get("ruta_relativa"),
                "anio": _anio_de_la_ruta(d.get("ruta_relativa") or ""),
                "confirmado_por": d.get("confirmado_por"),
                "confirmado_en": d.get("confirmado_en"),
            }
            for d in sorted(docs, key=lambda d: orden.get(d.get("rol"), 9))
        ],
    }


class ConfirmacionRechazada(ValueError):
    """Lo que no se puede confirmar, dicho para la pantalla."""


def _ya_confirmado(db: Any, pagador: str, rol: str, ruta_relativa: str):
    from app.models.db import ContratoShareConfirmadoRecord as Conf

    return (
        db.query(Conf)
        .filter(
            Conf.pagador == pagador,
            Conf.rol == rol,
            Conf.ruta_relativa == ruta_relativa,
            Conf.activo == 1,
        )
        .first()
    )


def leido_para_confirmar() -> dict[str, Any]:
    """Lo último que se leyó del share, sin importar cuándo: el coordinador
    escoge de la lista que tiene en pantalla, y confirmar no vuelve a recorrer
    el share entero. Solo si no hay nada leído, o lo leído dice que no se
    alcanzó, se lee de nuevo; si ya se está leyendo, no se espera dos veces."""
    share = recorrer_con_memoria(max_edad_s=float("inf"))
    if not share.get("accesible") and not share.get("leyendo"):
        share = recorrer_con_memoria(forzar=True)
    return share


def confirmar(
    db: Any,
    pagador: str,
    rol: str,
    ruta_relativa: str,
    usuario: str,
    share: dict[str, Any] | None = None,
):
    """Confirma un documento del share como contrato, otrosí o tarifario de un
    pagador. Solo se confirma lo que el motor encontró en el share para ESE
    pagador: nunca una ruta escrita a mano.

    `share` es lo leído del share (`leido_para_confirmar`); la ruta lo lee
    antes, sin una conexión a la base tomada. Devuelve (confirmación, si es
    nueva). Confirmar dos veces lo mismo, aunque sea a la vez, no duplica nada.
    """
    from sqlalchemy.exc import IntegrityError

    from app.models.db import ContratoShareConfirmadoRecord as Conf

    if rol not in ROLES:
        raise ConfirmacionRechazada(f"«{rol}» no es un papel válido: contrato, otrosí o tarifario.")
    if share is None:
        share = leido_para_confirmar()
    if not share.get("accesible"):
        raise ConfirmacionRechazada(share.get("aviso") or "El motor no alcanza el share.")
    carpeta = next((p for p in share["pagadores"] if p["pagador"] == pagador), None)
    doc = next(
        (d for d in (carpeta or {}).get("documentos", []) if d["ruta_relativa"] == ruta_relativa),
        None,
    )
    if doc is None:
        raise ConfirmacionRechazada(
            f"«{ruta_relativa}» no está en la carpeta de {pagador} del share. "
            "Vuelva a leer el share y escoja el documento de la lista."
        )
    if doc["extension"] not in _EXTENSIONES_DEL_ROL[rol]:
        que = "un Excel" if rol == "tarifario" else "un PDF o un Word"
        raise ConfirmacionRechazada(f"Para confirmarlo como {rol} tiene que ser {que}.")
    ya = _ya_confirmado(db, pagador, rol, ruta_relativa)
    if ya is not None:
        return ya, False
    olvidar_confirmados()
    nuevo = Conf(
        pagador=pagador,
        rol=rol,
        ruta_relativa=ruta_relativa,
        nombre=doc["nombre"],
        confirmado_por=usuario,
        activo=1,
    )
    db.add(nuevo)
    try:
        db.commit()
    except IntegrityError:
        # Otra petición lo confirmó entre la consulta y el guardado.
        db.rollback()
        ya = _ya_confirmado(db, pagador, rol, ruta_relativa)
        if ya is None:
            raise
        return ya, False
    db.refresh(nuevo)
    olvidar_confirmados()
    return nuevo, True


def quitar(db: Any, confirmado_id: int, usuario: str):
    """Quita una confirmación. El renglón queda, con quién y cuándo la quitó."""
    from app.core.tz import ahora_utc
    from app.models.db import ContratoShareConfirmadoRecord as Conf

    c = db.get(Conf, confirmado_id)
    if c is None or not c.activo:
        return None
    c.activo = 0
    c.quitado_por = usuario
    c.quitado_en = ahora_utc()
    db.commit()
    olvidar_confirmados()
    return c


def confirmados_por_pagador(db: Any) -> dict[str, list[dict[str, Any]]]:
    from app.core.tz import a_utc
    from app.models.db import ContratoShareConfirmadoRecord as Conf

    salida: dict[str, list[dict[str, Any]]] = {}
    try:
        filas = (
            db.query(Conf).filter(Conf.activo == 1).order_by(Conf.pagador, Conf.rol, Conf.id).all()
        )
    except Exception as e:  # noqa: BLE001 — sin la tabla, el share se ve igual
        import logging

        logging.getLogger("motor_glosas").warning(
            f"[CONTRATOS-SHARE] no se leyeron las confirmaciones: {e}"
        )
        return salida
    for c in filas:
        salida.setdefault(c.pagador, []).append(
            {
                "id": c.id,
                "rol": c.rol,
                "ruta_relativa": c.ruta_relativa,
                "nombre": c.nombre,
                "confirmado_por": c.confirmado_por,
                "confirmado_en": a_utc(c.confirmado_en).isoformat() if c.confirmado_en else None,
            }
        )
    return salida
