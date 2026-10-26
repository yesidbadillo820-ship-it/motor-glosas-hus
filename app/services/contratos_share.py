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

# Nombre de la carpeta → pagador, con el nombre que usa la malla
# (app/services/malla_contractual.py). Lo que no está acá queda con el nombre
# de su carpeta en mayúsculas.
CARPETA_A_PAGADOR = {
    "COMPANIA DE SEGUROS DE VIDA AURORA S.A": "AURORA",
    "DISPENSARIO MEDICO DE BUCARAMANGA": "DISPENSARIO MEDICO",
}


def raiz() -> str:
    return os.getenv("CONTRATOS_SHARE_ROOT", "").strip() or RAIZ_POR_DEFECTO


def _sin_tildes(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in t if not unicodedata.combining(c)).upper()


def pagador_de_la_carpeta(carpeta: str, subruta: str = "") -> str:
    """El pagador de una carpeta del share, como lo nombra la malla.

    La Policía tiene contratos aparte para oncología, y la malla los trata
    como dos pagadores: lo que esté en una subcarpeta de oncología va a
    «POLICIA NACIONAL ONCOLOGIA».
    """
    clave = re.sub(r"\s+", " ", _sin_tildes(carpeta)).strip()
    pagador = CARPETA_A_PAGADOR.get(clave, clave)
    if pagador == "POLICIA NACIONAL" and "ONCOLOGIA" in _sin_tildes(subruta):
        return "POLICIA NACIONAL ONCOLOGIA"
    return pagador


def tipo_de_documento(nombre: str) -> str:
    """Qué es un archivo, por su nombre. Es solo una propuesta: lo confirma el
    coordinador. El orden importa: «CORREO NOTIFICACION DEL CONTRATO» es un
    correo, no un contrato, y «PROPUESTA ECONOMICA CONTRATO…» es una propuesta."""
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
    if re.search(r"OTRO ?SI|MODIFICATORIO|PRORROGA|\bADICION\b", n):
        return "otrosi"
    if ext in EXCEL:
        if re.search(r"TARIF|ANEXO|PRECIO|\bAT\b|CUPS", n):
            return "tarifario"
        return "hoja"
    if re.search(r"ANEXO", n) and re.search(r"TARIF|SERVICIO|MEDICAMENTO|SUMINISTRO", n):
        return "anexo_tarifario"
    if re.search(r"\bACTA\b", n):
        return "acta"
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
    for c in malla.contratos_de(pagador):
        # «IPS-001B-2022 Otrosí N° 26»: el número del contrato es lo de antes.
        clave = _clave(re.split(r"(?i)otro\s*s[ií]", c.numero or "")[0])
        if len(clave) < 6 or clave in vigentes or clave in otros:
            continue
        rige = c.desde <= hoy and (c.hasta is None or hoy <= c.hasta)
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
    """
    vigentes = [d for d in docs if not d.vigencia_anterior]
    contratos: list[Documento] = []
    for grupo in numeros or ([], []):
        contratos = _con_el_numero(vigentes, grupo) if grupo else []
        if contratos:
            break
    if not contratos:
        marcados = [d for d in vigentes if d.tipo == "contrato"]
        if marcados:
            ultimo = max(d.anio for d in marcados)
            contratos = [d for d in marcados if d.anio == ultimo]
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
    }


def _documento(base: Path, ruta: Path, pagador_carpeta: str, anterior: bool) -> Documento:
    rel = ruta.relative_to(base)
    partes = rel.parts
    subruta = "\\".join(partes[1:-1])
    st = ruta.stat()
    modificado = datetime.fromtimestamp(st.st_mtime)
    return Documento(
        pagador=pagador_de_la_carpeta(pagador_carpeta, subruta),
        ruta_relativa="\\".join(partes),
        nombre=ruta.name,
        extension=ruta.suffix.lower(),
        tipo=tipo_de_documento(ruta.name),
        anio=_anio(subruta, ruta.name, modificado),
        kb=int(st.st_size / 1024),
        modificado=modificado.strftime("%Y-%m-%d"),
        vigencia_anterior=anterior,
    )


def _archivos(carpeta: Path):
    for actual, subcarpetas, archivos in os.walk(carpeta):
        subcarpetas[:] = [s for s in subcarpetas if s not in NO_SE_RECORRE]
        for nombre in archivos:
            if Path(nombre).suffix.lower() in EXTENSIONES_DE_SISTEMA or nombre.startswith("~$"):
                continue
            yield Path(actual) / nombre


def recorrer(raiz_share: str | None = None) -> dict[str, Any]:
    """Los documentos del share por pagador, con la propuesta de cada uno.

    Solo lee los nombres, tamaños y fechas: no abre ningún archivo. Si la
    carpeta no se alcanza (sin red, sin permiso), lo dice en vez de fallar.
    """
    base = Path(raiz_share or raiz()) / CARPETA_CONTRATOS
    if not base.is_dir():
        return {
            "accesible": False,
            "carpeta": str(base),
            "pagadores": [],
            "aviso": (
                "El motor no alcanza la carpeta de contratos del servidor de cartera. "
                "Revise que el PC del motor tenga acceso a \\\\Prime\\servidor_cartera_glosas."
            ),
        }
    carpetas: dict[str, Carpeta] = {}
    for ruta in _archivos(base):
        partes = ruta.relative_to(base).parts
        if len(partes) < 2:
            continue  # un archivo suelto en la raíz no es de ningún pagador
        primera = partes[0]
        anterior = _sin_tildes(primera) == CARPETA_VIGENCIA_ANTERIOR
        try:
            doc = _documento(base, ruta, primera, anterior)
        except OSError:
            continue
        if anterior:
            # Debajo de «vigencia anterior» la carpeta del pagador es la segunda.
            doc.pagador = pagador_de_la_carpeta(partes[1] if len(partes) > 2 else "SIN PAGADOR")
        carpetas.setdefault(doc.pagador, Carpeta(doc.pagador)).documentos.append(doc)
    for c in carpetas.values():
        c.documentos.sort(key=lambda d: (d.vigencia_anterior, -d.anio, d.ruta_relativa))
        try:
            numeros = numeros_de_la_malla(c.pagador)
        except Exception:  # noqa: BLE001 — sin la malla, se propone solo por nombre
            numeros = ([], [])
        c.propuesta = proponer(c.documentos, numeros)
    return {
        "accesible": True,
        "carpeta": str(base),
        "pagadores": [carpetas[p].como_dict() for p in sorted(carpetas)],
    }


_memoria: dict[str, Any] = {"cuando": 0.0, "raiz": None, "resultado": None}
_candado = threading.Lock()
MEMORIA_S = 600.0


def recorrer_con_memoria(forzar: bool = False, max_edad_s: float = MEMORIA_S) -> dict[str, Any]:
    """El recorrido, guardado unos minutos: la pantalla lo pide al abrirse y no
    hace falta volver a preguntarle al servidor de archivos cada vez. Con
    `forzar` se recorre de nuevo (botón «Volver a leer el share»)."""
    import time

    with _candado:
        ahora = time.monotonic()
        actual = raiz()
        vigente = (
            _memoria["resultado"] is not None
            and _memoria["raiz"] == actual
            and ahora - _memoria["cuando"] < max_edad_s
        )
        if forzar or not vigente:
            resultado = recorrer(actual)
            resultado["leido_en"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            _memoria.update(cuando=ahora, raiz=actual, resultado=resultado)
        return _memoria["resultado"]


# ─── Lo que confirma el coordinador (MG-13) ─────────────────────────────────

ROLES = ("contrato", "otrosi", "tarifario")
_EXTENSIONES_DEL_ROL = {
    "contrato": {".pdf", ".doc", ".docx", ".tif", ".tiff"},
    "otrosi": {".pdf", ".doc", ".docx", ".tif", ".tiff"},
    "tarifario": EXCEL,
}


class ConfirmacionRechazada(ValueError):
    """Lo que no se puede confirmar, dicho para la pantalla."""


def confirmar(db: Any, pagador: str, rol: str, ruta_relativa: str, usuario: str):
    """Confirma un documento del share como contrato, otrosí o tarifario de un
    pagador. Solo se confirma lo que el motor encontró en el share para ESE
    pagador: nunca una ruta escrita a mano.

    Devuelve (confirmación, si es nueva). Confirmar dos veces lo mismo no
    duplica nada.
    """
    from app.models.db import ContratoShareConfirmadoRecord as Conf

    if rol not in ROLES:
        raise ConfirmacionRechazada(f"«{rol}» no es un papel válido: contrato, otrosí o tarifario.")
    share = recorrer_con_memoria()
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
    ya = (
        db.query(Conf)
        .filter(
            Conf.pagador == pagador,
            Conf.rol == rol,
            Conf.ruta_relativa == ruta_relativa,
            Conf.activo == 1,
        )
        .first()
    )
    if ya is not None:
        return ya, False
    nuevo = Conf(
        pagador=pagador,
        rol=rol,
        ruta_relativa=ruta_relativa,
        nombre=doc["nombre"],
        confirmado_por=usuario,
        activo=1,
    )
    db.add(nuevo)
    db.commit()
    db.refresh(nuevo)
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
