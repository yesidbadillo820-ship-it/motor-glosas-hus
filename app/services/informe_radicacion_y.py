"""Informe de lo radicado en el servidor de radicación (la unidad Y:).

Pedido de Yesid, 08-10-2026: «revisar en estas carpetas el total de lo que se
ha radicado, a quiénes se le ha radicado y quién lo radica, en valores y más;
también los soportes que se enviaron y si la tipificación cumple según la
norma; después mirar de esto qué han glosado y devuelto».

De dónde sale cada número (mandamiento 10), para que se pueda comprobar:

  · **Qué se radicó, a qué entidad y quién.** La RUTA de cada archivo en el
    índice de soportes que el motor ya tiene (`soportes_autodiscovery_service`,
    se rehace cada noche). No se vuelve a recorrer la unidad entera. Las rutas
    reales se vieron el 08-10-2026 en dos listados que corrió el auditor:

        8. AGOSTO 2026 - SOPORTES RADICACION\\NUEVA EPS\\KARIN\\ENV-231356-OK-C-DGH\\…
        └──────── mes en que se radicó ───────┘└entidad┘└quién┘└──── envío ────┘

    y la carpeta compartida de Facturación, que no dice persona:

        8. AGOSTO 2026 - …\\1. COMPARTIDA FACTURACION\\ASMETSALUD\\ENV-233507\\HUS547475

  · **Los nombres de los soportes.** Se lista, en el momento del informe, la
    carpeta de cada factura. El índice solo guarda los archivos que traen el
    número de factura en el nombre, y justo los mal nombrados («FACTURA.pdf»,
    «HISTORIA CLINICA.pdf») se le escapan.
  · **El valor, la fecha y la entidad oficial.** La fuente «Radicación de
    Cuentas» del DGH que se carga en Pre-auditoría (`preaud_fuente_radicacion`:
    CxC.Valor, Radicacion.FechaDocumento, Tercero).
  · **Lo glosado y lo devuelto.** Las glosas cargadas en el motor (`historial`)
    y los paquetes del ADRES (`facturas_adres`). Solo lo que se haya cargado.
  · **La regla de los nombres.** Res. 2284 de 2023, Anexo Técnico 2 (hojas
    16-17 del Diario Oficial): ABREVIATURA_NIT_FACTURA.pdf con una de 16
    abreviaturas. La factura, el RIPS y el CUV no llevan abreviatura en la
    norma: se rigen por la DIAN y el mecanismo del Ministerio.

Lo que este informe NO decide (mandamiento 9): si un soporte que falta era
exigible para esa entidad depende del contrato (art. 3 de la Res. 2284); el
informe lo deja señalado para que el auditor lo decida.
"""

from __future__ import annotations

import logging
import os
import re
import threading
import time
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Iterable, Optional

from app.core import carpetas_del_servidor
from app.services import evidencia_radicacion as ev
from app.services.causales_devolucion import es_causal_de_devolucion
from app.services.tramos import _NO_EXISTE

logger = logging.getLogger("motor_glosas.informe_radicacion_y")

NIT_HUS = "900006037"
PLAZO_DIAS_HABILES = 22  # Res. 948/2026 art. 15; causal DE56 de la Res. 2284.
UN_GB = 1024 * 1024 * 1024

# Res. 2284/2023, Anexo Técnico 2, hojas 16-17, nombre literal de cada soporte.
CODIGOS_ANEXO_2 = {
    "HEV": "Resumen de atención u hoja de evolución",
    "EPI": "Epicrisis",
    "PDX": "Resultado de los procedimientos de apoyo diagnóstico",
    "DQX": "Descripción quirúrgica",
    "RAN": "Registro de anestesia",
    "CRC": "Comprobante de recibido del usuario",
    "TAP": "Traslado asistencial de pacientes",
    "TNA": "Transporte no asistencial ambulatorio de la persona",
    "FAT": "Factura de venta por el cobro a la aseguradora SOAT, la ADRES o quien haga sus veces",
    "FMO": "Factura de venta del material de osteosíntesis expedida por el proveedor",
    "OPF": "Orden o prescripción facultativa",
    "LDP": "Lista de precios",
    "HAU": "Hoja de atención de urgencia",
    "HAO": "Hoja de atención odontológica",
    "HAM": "Hoja de administración de medicamentos",
    "PDE": "Evidencia del envío del trámite respectivo",
}

# Abreviaturas que se ven en el servidor y que NO están en el Anexo 2. No son
# un error por sí mismas: la factura, el RIPS y el CUV no llevan abreviatura en
# la norma, y la reclamación directa al ADRES tiene su propia nomenclatura.
CONVENCIONES = {
    "FEV": "Factura (copia; la norma pide la factura en XML de la DIAN)",
    "FVS": "Factura (nomenclatura del ADRES)",
    "FAC": "Factura (nomenclatura del ADRES)",
    "XML": "Factura en XML",
    "RIP": "RIPS",
    "RIPS": "RIPS",
    "CUV": "Código Único de Validación del RIPS",
    "FUR": "FURIPS (ADRES)",
    "SER": "Servicios (ADRES)",
    "IPO": "Código del ADRES (no lo trae el Anexo 2)",
}

ESTADO_CUMPLE = "CUMPLE"
ESTADO_OBSERVACION = "CUMPLE CON OBSERVACIÓN"
ESTADO_NO_CUMPLE = "NO CUMPLE"
ESTADO_NO_REGULADO = "NO LO REGULA EL ANEXO 2"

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
# «8. AGOSTO 2026 - SOPORTES RADICACION», «2. FEBRERO 2026 - SOPORTES
# RADICACION CARPETA 2» y —sin año— «9.SEPTIEMBRE - SOPORTES RADICACION».
_RE_MES = re.compile(
    r"^\s*(?:\d{1,2}\s*\.?\s*)?(" + "|".join(_MESES) + r")(?:\s+(\d{4}))?\s*-\s*SOPORTES",
    re.IGNORECASE,
)
_RE_FACTURA = re.compile(r"HUS\s*0*(\d{4,12})", re.IGNORECASE)
_RE_ENVIO = re.compile(r"^\s*ENV[-_ ]?\s*(\d+)", re.IGNORECASE)
# La carpeta de Facturación del mes: «1.DD FACTURACION», «1. DD FACTURACION»,
# «1. COMPARTIDA FACTURACION», «1.COMPARTIDA FACTURACION», «1. COMPARTIDA».
_RE_ZONA_FACTURACION = re.compile(
    r"^\s*\d{1,2}\s*\.\s*(DD\s*FACTURACION|COMPARTIDA)", re.IGNORECASE
)
# Pasos del archivado que no son ni entidad ni persona.
_PASOS = {
    "ESCANEO",
    "RIPS",
    "RIPS TXT",
    "SOPORTES",
    "SOPORTE",
    "IMG",
    "FURIPS",
    "MASIVO",
    "SIA",
    "NO ACEPTACIONES",
    "CORRESPONDENCIA",
    "RADICACION",
    "RADICACION DIGITAL",
    "CERTIFICADO",
    "CERTIFICADOS",
    "GLOSAS",
    # 9.SEPTIEMBRE trae una carpeta «SOLICITUD CARTERA» al nivel de las
    # entidades (listado real del 08-10-2026): no es una EPS.
    "SOLICITUD CARTERA",
    "HOSPITALARIO",
    "AMBULATORIO",
}
_RE_FECHA = re.compile(r"^\s*\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}\s*$")
_RE_ANIO = re.compile(r"^\s*(19|20)\d{2}\s*$")
_RE_MES_SUELTO = re.compile(r"^\s*\d{0,2}\s*\.?\s*(" + "|".join(_MESES) + r")\b", re.IGNORECASE)
# Palabras que delatan que una carpeta es una entidad o un paquete y no el
# nombre de quien radica (KARIN, LILIANA, SOFIA, VANESSA…).
_NO_PERSONA = frozenset(
    (
        "EPS SALUD SEGUROS SEGURO SOAT ARL ADRES SA SAS LTDA IPS ESE UT UNION TEMPORAL "
        "TEMP COMPARTIDA FACTURACION RADICACION DIGITAL CARPETA GLOSA GLOSAS OK DGH "
        "RIPS SOPORTES SOPORTE IMG ESCANEO FURIPS MASIVO SIA PAQUETE FACTURAS FACTURA "
        "OFICIO DEVUELTO DEVUELTAS DEVOLUCION DEVOLUCIONES NO ACEPTACIONES PRUEBA PACK "
        "PUNTO CORRESPONDENCIA SECRETARIA CARTERA SOLICITUD CERTIFICADO CERTIFICADOS "
        "HOSPITALARIO AMBULATORIO PEND ANTIGUO NUEVA COOSALUD ASMET FOMAG COMPENSAR "
        "SANITAS FAMISANAR DISPENSARIO POSITIVA PREVISORA MUNDIAL AXA HDI SURA "
        "SOLIDARIA EQUIDAD PPL POLICIA NACIONAL DEPARTAMENTO MAISFEN DUSAKAWI EMSSANAR "
        "CAPRESOCA COLMENA AURORA BOLIVAR ESTADO PROTEGER CAJACOPI NORSALUD MUTUAL SER "
        "ALIANZA MEDELLIN CAPITAL FAMILIAR COLOMBIA COMFAORIENTE JEFATURA AEROESPACIAL "
        "NAVAL HOSPITAL CLINICA FUNDACION SANTANDER STDER "
        # Subcarpetas de paquetes que pasaban por persona en la corrida real
        # del 08-10-2026: ADRES\…\CUV-JSON, …\XML, …\EXTEMPORANEAS,
        # UT NORSALUD PPL\Pendt Abril, PREVISORA\RADICAR, FAMISANAR\JSON.
        "XML JSON CUV TXT PDF ZIP PENDT PENDIENTE PENDIENTES RADICAR RADICADO RADICADAS "
        "EXTEMPORANEA EXTEMPORANEAS"
    ).split()
)
_QUIEN_FACTURACION = "CARPETA COMPARTIDA DE FACTURACIÓN"
_QUIEN_NO_CONSTA = "(NO CONSTA EN LA CARPETA)"


def _sin_tildes(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", texto or "") if not unicodedata.combining(c)
    )


def clave_factura(valor) -> str:
    """Dígitos de la factura sin ceros a la izquierda: `HUS0000548170` y
    `HUS548170` son la misma. Igual que `acta_conciliacion_armar.clave_factura`."""
    return re.sub(r"\D", "", str(valor or "")).lstrip("0")


def clave_entidad(nombre: str) -> str:
    """Para juntar «SALUD TOTAL», «SALUDTOTAL» y «SALUD TOTAL-OK»."""
    return re.sub(r"[^A-Z0-9]", "", _sin_tildes(limpiar_entidad(nombre)))


def limpiar_entidad(nombre: str) -> str:
    """Quita las marcas de trabajo del final: «ANAS WAYUU-OK» → «ANAS WAYUU»."""
    s = re.sub(r"\s+", " ", str(nombre or "")).strip().upper()
    s = re.sub(r"(?:\s*-\s*(?:OK|OKDGH|DGH|C|R|CORR)\b-?)+\s*$", "", s)
    # «DISPENSARIO 2024» (carpeta de marzo de 2026): el año no es la entidad.
    s = re.sub(r"\s+(?:19|20)\d{2}$", "", s)
    return s.strip(" -")


def _partes(ruta: str) -> list[str]:
    return [p for p in re.split(r"[\\/]+", str(ruta or "")) if p]


def _relativas(ruta: str, raiz: str) -> list[str]:
    """Las carpetas de la ruta debajo de la raíz del servidor, sin el archivo."""
    pr, pz = _partes(ruta), _partes(raiz)
    if pz and [p.upper() for p in pr[: len(pz)]] == [p.upper() for p in pz]:
        pr = pr[len(pz) :]
    return pr[:-1]


def _es_paso(nombre: str) -> bool:
    n = re.sub(r"^\s*\d{1,2}\s*\.\s*", "", _sin_tildes(nombre).upper())
    n = re.sub(r"\s+", " ", n).strip()
    return (
        n in _PASOS
        or bool(_RE_FECHA.match(nombre))
        or bool(_RE_ANIO.match(nombre))
        or bool(_RE_MES_SUELTO.match(_sin_tildes(nombre)))
        or n.startswith("OFICIO")
        or n.startswith(".PACK")
        or "PUNTO PACK" in n
    )


def es_persona(nombre: str) -> bool:
    """¿La carpeta parece el nombre de quien radica (KARIN, LILIANA…)?

    Uno a tres nombres, solo letras, sin palabras de entidad ni de paquete.
    Es una regla de forma: el informe muestra la ruta para que se compruebe.
    """
    n = str(nombre or "").strip()
    if not (2 <= len(n) <= 30) or any(ch.isdigit() for ch in n):
        return False
    tokens = [t for t in re.split(r"[\s._-]+", _sin_tildes(n).upper()) if t]
    if not 1 <= len(tokens) <= 3 or not all(t.isalpha() for t in tokens):
        return False
    return not any(t in _NO_PERSONA for t in tokens)


@dataclass
class Ubicacion:
    """Lo que dice la ruta de un archivo del servidor de radicación."""

    raiz_carpeta: str = ""
    mes: Optional[str] = None
    anio: Optional[int] = None
    zona: str = "OTRA"  # ENTIDAD | FACTURACION | OTRA
    entidad: Optional[str] = None
    persona: Optional[str] = None
    envio: Optional[str] = None
    envio_num: Optional[str] = None
    carpeta: str = ""
    # Para ordenar los meses: «9.SEPTIEMBRE» no dice el año, y sin esto
    # quedaba como el mes más viejo de todos. Se le da el año de las demás
    # carpetas de mes; no se muestra como dato (mes_texto lo dice).
    anio_orden: Optional[int] = None

    @property
    def quien(self) -> str:
        if self.persona:
            return self.persona
        return _QUIEN_FACTURACION if self.zona == "FACTURACION" else _QUIEN_NO_CONSTA

    @property
    def mes_texto(self) -> str:
        if not self.mes:
            return f"(fuera de las carpetas de mes: {self.raiz_carpeta})"
        return f"{self.mes} {self.anio}" if self.anio else f"{self.mes} (sin año)"


def ubicar(ruta: str, raiz: str) -> Ubicacion:
    """Mes, entidad, quién y envío, leídos de la ruta de un archivo."""
    partes = _relativas(ruta, raiz)
    u = Ubicacion(raiz_carpeta=partes[0] if partes else "", carpeta=os.path.dirname(ruta))
    if not partes:
        return u
    m = _RE_MES.match(_sin_tildes(partes[0]))
    if m:
        u.mes = m.group(1).upper()
        u.anio = int(m.group(2)) if m.group(2) else None
        u.zona = "ENTIDAD"
    for p in partes[1:]:
        em = _RE_ENVIO.match(p)
        if em:
            u.envio, u.envio_num = p.strip(), em.group(1)
            break
        if _RE_FACTURA.search(p):
            break
        if _RE_ZONA_FACTURACION.match(p):
            if u.zona == "ENTIDAD":
                u.zona = "FACTURACION"
            continue
        if _es_paso(p):
            continue
        if u.entidad is None:
            u.entidad = limpiar_entidad(p)
            continue
        if u.persona is None and u.mes and es_persona(p):
            # Fuera de las carpetas de mes («Con inconvenientes», «Radicacion
            # Digital») no hay nivel de persona: no se adivina.
            u.persona = p.strip().upper()
    return u


@dataclass
class Revision:
    codigo: str
    estado: str
    detalle: str


def _problemas_de_forma(tokens: list[str], ext: str, factura: Optional[str]) -> list[str]:
    """Lo que está mal en ABREVIATURA_NIT_FACTURA: espacios, NIT y número."""
    problemas = []
    if any(t != t.strip() for t in tokens[:3]):
        problemas.append("Tiene espacios entre las partes del nombre.")
    nit = tokens[1].strip()
    if nit != NIT_HUS and not (nit.startswith(NIT_HUS) and len(nit) == len(NIT_HUS) + 1):
        problemas.append(f"El NIT del nombre es «{nit}», no {NIT_HUS}.")
    mf = _RE_FACTURA.search(tokens[2])
    if not mf:
        problemas.append("La tercera parte no es el número de factura con su prefijo.")
    elif factura and mf.group(1) != factura:
        problemas.append(
            f"El número de factura del nombre ({mf.group(0).replace(' ', '')}) no es el de la carpeta."
        )
    return problemas


def revisar_nombre(nombre: str, factura: Optional[str], tamano: int = 0) -> Revision:
    """Revisa el nombre de un archivo contra el Anexo Técnico 2 de la Res. 2284.

    `factura` es la clave (solo dígitos) de la factura a la que pertenece; si el
    número que trae el nombre es otro, se dice.
    """
    base, ext = os.path.splitext(nombre)
    ext_l = ext.lower().lstrip(".")
    sube = _sin_tildes(base).upper()
    tokens = base.split("_")
    primero = tokens[0].strip().upper() if tokens else ""

    if tamano and tamano > UN_GB:
        return Revision(primero, ESTADO_NO_CUMPLE, "Pasa de 1 GB (Anexo 2, num. 3.3).")

    # Lo que la norma no nombra con abreviatura: XML, RIPS, CUV, validadores,
    # FURIPS, comprimidos, la nomenclatura del ADRES.
    if ext_l == "xml":
        return Revision("XML", ESTADO_NO_REGULADO, "Factura electrónica en XML (DIAN).")
    if ext_l in ("json", "txt"):
        if primero in ("FUR", "SER"):
            return Revision(primero, ESTADO_NO_REGULADO, CONVENCIONES[primero] + ".")
        if "CUV" in sube or sube.startswith("RESULTADOS"):
            return Revision(
                "CUV", ESTADO_NO_REGULADO, "Validación del Ministerio (CUV o su resultado)."
            )
        if ext_l == "json":
            return Revision("RIPS", ESTADO_NO_REGULADO, "RIPS (JSON).")
        if re.fullmatch(r"(CT|AF|US|AC|AP|AH|AU|AN|AM|AT)\d+", sube):
            return Revision(
                "RIPS TXT",
                ESTADO_NO_CUMPLE,
                "RIPS en TXT de la Res. 3374/2000, que está derogada: hoy el RIPS va en JSON "
                "con su CUV (Res. 948/2026, arts. 2, 3 y 8).",
            )
    if sube.startswith("FURIPS"):
        return Revision("FURIPS", ESTADO_NO_REGULADO, "FURIPS (ADRES).")
    if ext_l in ("zip", "rar", "7z", "pak", "cms"):
        return Revision("COMPRIMIDO", ESTADO_NO_REGULADO, "Paquete comprimido.")
    if re.match(r"^\d{9,12}_HUS\d+_", sube):
        return Revision(
            "ADRES", ESTADO_NO_REGULADO, "Nomenclatura del ADRES (habilitación_factura_tipo)."
        )

    if primero in CONVENCIONES:
        problemas = _problemas_de_forma(tokens, ext, factura) if len(tokens) >= 3 else []
        if problemas:
            return Revision(
                primero,
                ESTADO_OBSERVACION,
                CONVENCIONES[primero] + ". No lo regula el Anexo 2, pero: " + " ".join(problemas),
            )
        return Revision(primero, ESTADO_NO_REGULADO, CONVENCIONES[primero] + ".")

    if primero not in CODIGOS_ANEXO_2:
        if re.fullmatch(r"\s*HUS\s*\d+\s*", base, re.IGNORECASE) and ext_l == "pdf":
            return Revision(
                "FACTURA?",
                ESTADO_NO_REGULADO,
                "PDF con solo el número de factura (probablemente la factura; la norma no "
                "le pone abreviatura).",
            )
        return Revision(
            "SIN CÓDIGO",
            ESTADO_NO_CUMPLE,
            "El nombre no empieza por una de las 16 abreviaturas del Anexo 2 "
            "(HEV, EPI, PDX, DQX, RAN, CRC, TAP, TNA, FAT, FMO, OPF, LDP, HAU, HAO, HAM, PDE).",
        )

    problemas: list[str] = []
    observaciones: list[str] = []
    if len(tokens) < 3:
        problemas.append("Le falta una parte: debe ser ABREVIATURA_NIT_FACTURA.pdf.")
    else:
        problemas.extend(_problemas_de_forma(tokens, ext, factura))
        nit = tokens[1].strip()
        if nit != NIT_HUS and nit.startswith(NIT_HUS) and len(nit) == len(NIT_HUS) + 1:
            observaciones.append("El NIT lleva el dígito de verificación (la norma no lo aclara).")
    if ext_l != "pdf":
        problemas.append("Los soportes van en PDF (Anexo 2, num. 2.3).")
    elif ext != ".pdf":
        observaciones.append(
            "La extensión está en mayúscula; el ejemplo de la norma la trae en minúscula."
        )
    if primero != tokens[0].strip():
        observaciones.append("La abreviatura está en minúscula.")

    if problemas:
        return Revision(primero, ESTADO_NO_CUMPLE, " ".join(problemas + observaciones))
    if observaciones:
        return Revision(primero, ESTADO_OBSERVACION, " ".join(observaciones))
    return Revision(primero, ESTADO_CUMPLE, CODIGOS_ANEXO_2[primero])


# ── Lo que trae cada factura ────────────────────────────────────────────────


# Archivos que pone Windows u Office en cualquier carpeta: no son soportes.
_ARCHIVOS_DEL_SISTEMA = {"thumbs.db", "desktop.ini", ".ds_store"}


def es_del_sistema(nombre: str) -> bool:
    n = (nombre or "").strip().lower()
    return n in _ARCHIVOS_DEL_SISTEMA or n.startswith("~$")


@dataclass
class Archivo:
    ruta: str
    nombre: str
    tamano: int = 0


@dataclass
class Factura:
    clave: str
    numero: str
    ubicaciones: list[Ubicacion] = field(default_factory=list)
    carpetas: set[str] = field(default_factory=set)
    archivos: dict[str, Archivo] = field(default_factory=dict)  # ruta → archivo
    # Números mal escritos en el nombre de sus archivos («HUS1673» dentro de la
    # carpeta HUS501673): se juntaron aquí y se muestran para comprobarlo.
    otros_numeros: set[str] = field(default_factory=set)

    @property
    def tiene_mes(self) -> bool:
        """¿Está en alguna carpeta de mes? Las que solo están en «Con
        inconvenientes» u otras carpetas sueltas van aparte."""
        return any(u.mes for u in self.ubicaciones)

    def principal(self) -> Ubicacion:
        """La radicación más reciente: la del último mes con carpeta."""

        def orden(u: Ubicacion):
            mes = _MESES.index(u.mes) + 1 if u.mes else 0
            return (u.anio or u.anio_orden or 0, mes, u.persona is not None, u.zona == "ENTIDAD")

        return max(self.ubicaciones, key=orden)


def _factura_de_carpeta(carpeta: str) -> Optional[str]:
    m = _RE_FACTURA.search(os.path.basename(carpeta.rstrip("\\/")))
    return m.group(1) if m else None


def archivos_de_la_factura(
    clave: str,
    carpetas: Iterable[str],
    listado_de: Callable[[str], Iterable[Archivo]],
    facturas_en: Callable[[str], int],
    alias: Optional[dict[str, str]] = None,
) -> tuple[dict[str, Archivo], set[str]]:
    """Los archivos de esas carpetas que son de la factura `clave`.

    Devuelve (ruta → archivo de la factura, rutas de los archivos que no traen
    número de factura en el nombre).

    De quién es un archivo SIN número de factura en el nombre:
      · de la factura cuya carpeta lo tiene (HUS547475\\FACTURA.pdf);
      · en la carpeta de un ENVÍO con una sola factura y sin subcarpeta de
        factura (abril, ENV-225060-OK: el ad….xml y los FURIPS son de ella);
      · lo demás —certificados y constancias del portal en la raíz del envío
        cuando la factura tiene su propia subcarpeta, capturas, correos— es
        del envío, no un soporte (revisión del 08-10, SANITAS ENV-226939-C).

    `listado_de(carpeta)` da los archivos de una carpeta y `facturas_en(carpeta)`
    cuántas facturas tienen archivos en ella. `alias` junta los números mal
    escritos (`juntar_numeros_mal_escritos`).

    17-11-2026: se sacó de `armar_informe` para que el detalle de una factura
    («Radicación y plazos», `asistente_radicacion.detalle`) decida con la misma
    regla, y no con otra parecida."""
    alias = alias or {}
    carpetas = list(carpetas)
    tiene_propia = any(_factura_de_carpeta(c) == clave for c in carpetas)
    mios: dict[str, Archivo] = {}
    sin_numero: set[str] = set()
    for carpeta in carpetas:
        carpeta_fac = _factura_de_carpeta(carpeta)
        es_envio = bool(_RE_ENVIO.match(os.path.basename(carpeta.rstrip("\\/"))))
        unica = facturas_en(carpeta) == 1
        for a in listado_de(carpeta):
            numeros = {alias.get(m.group(1), m.group(1)) for m in _RE_FACTURA.finditer(a.nombre)}
            if numeros:
                if clave in numeros:
                    mios[a.ruta] = a
                continue
            sin_numero.add(a.ruta)
            if carpeta_fac == clave or (
                carpeta_fac is None and es_envio and unica and not tiene_propia
            ):
                mios[a.ruta] = a
    return mios, sin_numero


def juntar_numeros_mal_escritos(facturas: dict[str, Factura], dgh: dict) -> dict[str, str]:
    """Junta la «factura fantasma» que sale de un número mal escrito.

    En la corrida real del 08-10-2026 había 122 facturas de 4, 5 o 7 dígitos,
    ninguna en el DGH: eran archivos con un dígito de menos o de más
    («CRC_900006037_HUS17256.PDF» dentro de la carpeta HUS517256). La factura
    buena quedaba contada dos veces y, si el fantasma se llevaba el XML, salía
    «falta el XML» sin que faltara.

    Solo se junta cuando hay evidencia: el número del archivo NO está en el
    DGH, el de la carpeta SÍ, y TODOS los archivos del número malo están en
    carpetas «HUS…» de esa misma factura. Sin el DGH cargado no se junta nada,
    y lo demás se queda como está: no se adivina cuál era el número bueno.
    Devuelve el mapa número malo → bueno."""
    alias: dict[str, str] = {}
    if not dgh:
        return alias
    for clave in list(facturas):
        if clave in dgh:
            continue
        f = facturas[clave]
        duenos = {_factura_de_carpeta(c) for c in f.carpetas}
        if len(duenos) != 1:
            continue
        real = duenos.pop()
        if real is None or real == clave or real not in dgh:
            continue
        destino = facturas.get(real)
        if destino is None:
            destino = facturas[real] = Factura(clave=real, numero=f"HUS{real}")
        for u in f.ubicaciones:
            if u.carpeta not in destino.carpetas:
                destino.carpetas.add(u.carpeta)
                destino.ubicaciones.append(u)
        destino.archivos.update(f.archivos)
        destino.otros_numeros |= {f.numero} | f.otros_numeros
        del facturas[clave]
        alias[clave] = real
    return alias


def reunir_facturas(entradas: Iterable, raiz: str) -> dict[str, Factura]:
    """Agrupa las entradas del índice por factura, con su ubicación."""
    facturas: dict[str, Factura] = {}
    for e in entradas:
        clave = clave_factura(getattr(e, "factura_norm", "") or getattr(e, "factura", ""))
        ruta = getattr(e, "ruta", "")
        if not clave or es_del_sistema(os.path.basename(ruta)):
            continue
        f = facturas.get(clave)
        if f is None:
            f = facturas[clave] = Factura(clave=clave, numero=f"HUS{clave}")
        carpeta = os.path.dirname(ruta)
        if carpeta not in f.carpetas:
            f.carpetas.add(carpeta)
            f.ubicaciones.append(ubicar(ruta, raiz))
        f.archivos.setdefault(
            ruta,
            Archivo(
                ruta,
                getattr(e, "nombre_archivo", os.path.basename(ruta)),
                int(getattr(e, "tamano_kb", 0) or 0) * 1024,
            ),
        )
    return facturas


#: La carpeta estaba en el índice y ya no está en Y:.
YA_NO_EXISTE = "Ya no existe: la renombraron o la movieron después del recorrido del índice."


def _motivo_ilegible(e: OSError) -> str:
    """Por qué no se pudo leer una carpeta, en palabras del auditor. En la
    corrida real del 08-10 se perdía el motivo (una carpeta de COMFAORIENTE).

    18-11-2026: «el servidor no contesta» no es «la carpeta ya no existe»
    (`carpetas_del_servidor.por_que_no_se_lee`)."""
    return carpetas_del_servidor.por_que_no_se_lee(e, YA_NO_EXISTE)


class SinServidor(carpetas_del_servidor.SinServidor):
    """El servidor de soportes no contesta: el informe no se arma con lo que no
    se pudo mirar, y el anterior sigue valiendo."""


def _que_el_servidor_conteste(raiz: str, motivos: Iterable[str]) -> None:
    """Corta el informe si el servidor de soportes dejó de contestar.

    Una carpeta suelta que no se deja leer no detiene el informe: sale en su
    lista de carpetas ilegibles. Pero si lo que no contesta es la carpeta de
    soportes entera, el informe diría de miles de facturas que no tienen
    evidencia o que les falta el RIPS, y con eso reemplazaría al bueno.
    `motivos`: lo que contestó el sistema de las carpetas que no se dejaron
    mirar (vacío si todas se leyeron, o si las que faltan ya no existen)."""
    motivos = [m for m in motivos if m]
    if not motivos:
        return
    mirada = carpetas_del_servidor.mirar(raiz)
    if mirada.existe:
        return
    raise SinServidor(
        "El motor no alcanza el servidor de soportes en este momento, así que el informe no "
        f"se actualizó: sigue valiendo el anterior. {mirada.motivo or motivos[0]} Vuelva a "
        "oprimir «Actualizar el informe» cuando el servidor conteste."
    )


def listar_carpetas(
    carpetas: list[str],
    avance: Callable[[str], None] = lambda _t: None,
    hilos: int = 8,
    sin_mirar: Optional[dict[str, str]] = None,
) -> tuple[dict[str, list[Archivo]], dict[str, str]]:
    """Lista cada carpeta UNA vez (sin bajar a subcarpetas). Devuelve los
    archivos por carpeta y las carpetas que no se pudieron leer, con el
    motivo. Una carpeta ilegible no se pierde: la factura se cuenta con los
    archivos que el índice tenía de ella.

    `sin_mirar` (18-11-2026): si se pasa, recibe las carpetas que el SISTEMA no
    dejó mirar (el servidor no contesta, o no hay permiso), con lo que
    contestó. No es lo mismo que una carpeta que ya no existe: de estas no se
    sabe qué tienen hoy, así que de ellas no se concluye que algo falta."""
    resultado: dict[str, list[Archivo]] = {}
    ilegibles: dict[str, str] = {}
    lock = threading.Lock()
    hechas = [0]

    def una(carpeta: str):
        try:
            with os.scandir(carpeta) as it:
                filas = []
                for d in it:
                    try:
                        if d.is_file() and not es_del_sistema(d.name):
                            filas.append(Archivo(d.path, d.name, d.stat().st_size))
                    except (
                        OSError
                    ):  # adorno: un archivo que no se deja mirar se salta; se listan los demás
                        continue
            return carpeta, filas
        except OSError as e:
            return carpeta, e

    with ThreadPoolExecutor(max_workers=max(1, hilos)) as pool:
        for carpeta, filas in pool.map(una, carpetas):
            with lock:
                hechas[0] += 1
                if isinstance(filas, OSError):
                    ilegibles[carpeta] = _motivo_ilegible(filas)
                    dicho = carpetas_del_servidor.motivo(filas)
                    if sin_mirar is not None and dicho:
                        sin_mirar[carpeta] = dicho
                else:
                    resultado[carpeta] = filas
                if hechas[0] % 500 == 0 or hechas[0] == len(carpetas):
                    avance(
                        f"Revisando los nombres de los soportes: {_es(hechas[0])} de {_es(len(carpetas))} carpetas"
                    )
    return resultado, ilegibles


# Carpetas donde Facturación deja los RIPS en TXT del formato viejo, por envío:
# «9.SEPTIEMBRE…\1.COMPARTIDA FACTURACION\1. RIPS\POLICIA\ENV-234197-OK\
# AF234197.TXT». No traen el número de la factura en el nombre, así que el
# índice del motor no las tiene (revisión del 08-10-2026, 4.574 facturas de la
# Policía salían «sin RIPS»).
_RE_CARPETA_RIPS = re.compile(r"^\s*(?:\d{1,2}\s*\.?\s*)?RIPS(?:\s+TXT)?\s*$", re.IGNORECASE)
_RE_TXT_RIPS = re.compile(r"^(AF|US|AC|AP|AH|AU|AN|AM|AT|CT)0*(\d+)\.TXT$", re.IGNORECASE)


def rips_txt_por_envio(
    raiz: str, avance: Callable[[str], None] = lambda _t: None, hilos: int = 8
) -> dict[str, str]:
    """Envío → carpeta donde está su RIPS en TXT del formato viejo.

    Solo mira las carpetas «RIPS» que están a uno o dos niveles de cada
    carpeta de mes (unas cuantas centenas de listados), y recorre completas
    solo esas. El número del envío sale de la carpeta (ENV-234197-OK) y del
    nombre del archivo (AF234197.TXT)."""

    def hijos(carpeta: str) -> list[str]:
        try:
            with os.scandir(carpeta) as it:
                return [e.path for e in it if e.is_dir()]
        except OSError:
            return []

    meses = [c for c in hijos(raiz) if _RE_MES.match(_sin_tildes(os.path.basename(c)))]
    if not meses:
        return {}
    avance("Buscando los RIPS en TXT de cada envío…")
    es_rips = lambda c: bool(_RE_CARPETA_RIPS.match(os.path.basename(c)))  # noqa: E731
    with ThreadPoolExecutor(max_workers=max(1, hilos)) as pool:
        nivel1 = [c for grupo in pool.map(hijos, meses) for c in grupo]
        nivel2 = [
            c for grupo in pool.map(hijos, [c for c in nivel1 if not es_rips(c)]) for c in grupo
        ]
    mapa: dict[str, str] = {}
    for carpeta in [c for c in nivel1 + nivel2 if es_rips(c)]:
        for actual, _dirs, archivos in os.walk(carpeta):
            txt = [m for m in (_RE_TXT_RIPS.match(a) for a in archivos) if m]
            if not txt:
                continue
            numeros = {m.group(2) for m in txt}
            me = _RE_ENVIO.match(os.path.basename(actual))
            if me:
                numeros.add(me.group(1).lstrip("0"))
            for n in numeros:
                mapa.setdefault(n, actual)
    return mapa


# Lo que se busca adentro de un comprimido de la factura (POSITIVA trae
# «encrypted_HUS….zip», SANITAS «900006037_HUS….zip», FAMISANAR el XML adentro).
_OBLIGATORIOS_EN_ZIP = {"XML", "RIPS", "RIPS TXT", "CUV"}


def mirar_comprimido(ruta: str) -> Optional[set[str]]:
    """Qué hay de XML, RIPS o CUV dentro de un .zip, sin descomprimirlo: solo
    se lee la lista del final del archivo. None si no se pudo abrir (dañado,
    cifrado entero, o no es .zip)."""
    import zipfile

    if not ruta.lower().endswith(".zip"):
        return None
    try:
        with zipfile.ZipFile(ruta) as z:
            nombres = [os.path.basename(n) for n in z.namelist() if not n.endswith("/")]
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, ValueError):
        return None
    codigos = {revisar_nombre(n, None).codigo for n in nombres if n}
    return {"RIPS" if c == "RIPS TXT" else c for c in codigos & _OBLIGATORIOS_EN_ZIP}


# ── Las fuentes de la base del motor ────────────────────────────────────────


def _fecha(v) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return None


def leer_radicacion_dgh(db) -> tuple[dict[str, dict], dict]:
    """La fuente «Radicación de Cuentas» del DGH, por clave de factura."""
    from app.models.db import RadicacionCuentaRecord as R

    filas = db.query(
        R.factura,
        R.envio,
        R.f_recibido,
        R.f_factura,
        R.valor,
        R.nit,
        R.entidad,
        R.estado_radicacion,
        R.actualizado_en,
    ).all()
    por_clave: dict[str, dict] = {}
    ultima = None
    for f in filas:
        clave = clave_factura(f.factura)
        if not clave:
            continue
        por_clave[clave] = {
            "factura": f.factura,
            "envio": f.envio,
            "f_recibido": _fecha(f.f_recibido),
            "f_factura": _fecha(f.f_factura),
            "valor": float(f.valor or 0),
            "nit": f.nit,
            "entidad": (f.entidad or "").strip(),
            "estado": f.estado_radicacion,
        }
        if f.actualizado_en and (ultima is None or f.actualizado_en > ultima):
            ultima = f.actualizado_en
    return por_clave, {"filas": len(filas), "ultima_carga": ultima}


def _numero(texto) -> int:
    """El consecutivo del DGH como número, para saber cuál es el más reciente."""
    digitos = re.sub(r"\D", "", str(texto or ""))
    return int(digitos) if digitos else 0


# Res. 2284/2023, Anexo 3: las únicas causales de devolución.
_CAUSALES_DEVOLUCION = ("DE16", "DE44", "DE50", "DE56")


def leer_glosas(db) -> tuple[dict[str, dict], dict]:
    """Lo glosado y lo devuelto que está cargado en el motor, por factura.

    Tres cuidados para no contar dos veces la misma plata (revisión del
    08-10-2026):
      · Se cuenta por DOCUMENTO del DGH (consecutivo). La recepción crea una
        fila por documento con el valor total, y el análisis por concepto crea
        otras filas por cada concepto: si la factura tiene filas con
        consecutivo, solo esas cuentan, una vez cada una.
      · Inicial o ratificada no se decide por `estado`, que el flujo cambia
        (al responder una ratificada pasa a RESPONDIDA): se mira también la
        marca que deja la recepción (RATIFICADA en el radicado o la
        referencia, o «RESPUESTA A GLOSA RATIFICADA» en el dictamen).
      · La devolución vale la factura una vez, aunque se haya devuelto dos.
    """
    from sqlalchemy import func

    from app.models.db import FacturaAdresRecord, GlosaRecord as G

    por_clave: dict[str, dict] = defaultdict(
        lambda: {
            "n_glosas": 0,
            "glosado": 0.0,
            "ratificado": 0.0,
            "aceptado": 0.0,
            "codigos": Counter(),
            "devuelta": False,
            "valor_devuelto": 0.0,
            "causales_dev": set(),
            "glosado_adres": 0.0,
        }
    )
    filas = db.query(
        G.factura,
        G.valor_objetado,
        G.valor_aceptado,
        G.estado,
        G.codigo_glosa,
        G.creado_en,
        G.consecutivo_dgh,
        G.radicado_info,
        G.referencia,
        func.substr(G.dictamen, 1, 400).label("dictamen_ini"),
    ).all()
    con_documento = {clave_factura(g.factura) for g in filas if (g.consecutivo_dgh or "").strip()}
    vistos: set[tuple] = set()
    ultima = None
    for g in filas:
        clave = clave_factura(g.factura)
        if not clave:
            continue
        consecutivo = (g.consecutivo_dgh or "").strip()
        if clave in con_documento:
            if not consecutivo or (clave, consecutivo) in vistos:
                continue
            vistos.add((clave, consecutivo))
        d = por_clave[clave]
        valor = float(g.valor_objetado or 0)
        codigo = (g.codigo_glosa or "").strip().upper()
        # 23-11-2026 (P-227, PN-73; Yesid: «Como glosas, en todo»): la devolución
        # se reconoce por su causal (DE…, Res. 2284), como en la recepción desde
        # PN-45; la «S» de «DEVOLUCION S/N» en la hoja de glosas ya no la vuelve
        # devolución.
        if es_causal_de_devolucion(codigo):
            d["devuelta"] = True
            d["valor_devuelto"] = max(d["valor_devuelto"], valor)
            if codigo:
                d["causales_dev"].add(codigo)
        else:
            d["n_glosas"] += 1
            ratificada = (
                (g.estado or "").strip().upper() == "RATIFICADA"
                or "RATIFICADA" in f"{g.radicado_info or ''} {g.referencia or ''}".upper()
                or "GLOSA RATIFICADA" in (g.dictamen_ini or "").upper()
            )
            if ratificada:
                # Cada ronda de ratificación es otro documento con su
                # consecutivo: se queda la más reciente, no se suman.
                d.setdefault("_rondas", []).append((_numero(consecutivo), valor))
            else:
                d["glosado"] += valor
            d["aceptado"] += float(g.valor_aceptado or 0)
            if codigo:
                d["codigos"][codigo] += 1
        if g.creado_en and (ultima is None or g.creado_en > ultima):
            ultima = g.creado_en
    for d in por_clave.values():
        rondas = d.pop("_rondas", None)
        if rondas:
            d["ratificado"] = max(rondas)[1]
            d["rondas_ratificada"] = len(rondas)
    n_adres = 0
    for fa in db.query(FacturaAdresRecord.factura, FacturaAdresRecord.valor_glosado_oficial).all():
        clave = clave_factura(fa.factura)
        if clave and fa.valor_glosado_oficial:
            n_adres += 1
            d = por_clave[clave]
            d["glosado_adres"] = max(d["glosado_adres"], float(fa.valor_glosado_oficial))
    return dict(por_clave), {"filas": len(filas), "ultima_carga": ultima, "adres": n_adres}


# ── Las notificaciones de glosas y devoluciones (Z:) ────────────────────────
#
# 08-10-2026, Yesid: «en esta carpeta están los Excel con las notificaciones
# de glosas y devoluciones y ratificadas y las podemos comparar con la
# radicación». Z: es \\Prime\servidor_cartera_glosas (lo dijo el listado que
# corrió el auditor). Son las entregas a los gestores: hojas INICIAL,
# RATIFICADA y DEVOLUCIONES (un renglón por documento del DGH), más el detalle
# I/R/D por concepto, que aquí no se suma para no contar dos veces.

CARPETA_NOTIFICACIONES = (
    r"\\Prime\servidor_cartera_glosas\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS"
    r"\1-INFORMACION GESTORES\01. NOTIFICACION GLOSAS Y DEVOLUCIONES\2026"
)

# Los encabezados cambian de un mes a otro (vistos en los archivos reales).
_ALIAS_NOTIF: dict[str, tuple[str, ...]] = {
    "factura": ("factura", "numero de factura", "numero factura", "facturacartera.factura"),
    "valor": ("valor glosa", "valor factura", "valor"),
    "entidad": (
        "entidad",
        "eps",
        "empresa",
        "facturacartera.planbeneficio.codigonombreplanbeneficios",
    ),
    "consecutivo": ("consecutivo dgh", "consecutivo"),
    "fecha": (
        "fecha recepcion",
        "fecha de recepcion",
        "fecha notificacion objecion",
        "fecha de notificacion objecion",
        "fecha notificacion devolucion",
        "fecha de notificacion devolucion",
        "fechaobjecion",
    ),
    "devolucion": ("devolucion s/n", "devolucion"),
    "referencia": ("referencia",),
    "radicado": ("radicado",),
    "observacion": (
        "observacion tecnico",
        "observaciones",
        "observacion",
        "observacion recepcion",
    ),
}
_HOJAS_DE_DETALLE = {"I", "R", "D"}
# Archivos que no son notificaciones nuevas: reasignar una glosa entre
# gestores o contestar una pertinencia.
_NO_SON_NOTIFICACIONES = ("REASIGNACION", "RESPUESTA")


def carpeta_notificaciones() -> str:
    """`config/notificaciones_glosas_root.txt` (local, una línea) o la variable
    NOTIFICACIONES_GLOSAS_ROOT; si no, la carpeta que dio Yesid."""
    ruta = Path(__file__).resolve().parents[2] / "config" / "notificaciones_glosas_root.txt"
    try:
        if ruta.is_file():
            for linea in ruta.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                valor = linea.strip().strip('"')
                if valor and not valor.startswith("#"):
                    return valor
    except OSError as e:
        # Antes se callaba (28-11-2026): se usaba la carpeta de siempre sin decir que la
        # configurada no se pudo leer.
        logger.warning(f"[INFORME-Y] No pude leer {ruta}: uso la carpeta de siempre ({e})")
    return os.getenv("NOTIFICACIONES_GLOSAS_ROOT") or CARPETA_NOTIFICACIONES


def _norm(texto) -> str:
    t = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", t).strip().lower()


def _encabezado(ws) -> tuple[int, dict[str, int], str, set[str]]:
    """La fila de encabezados (en las primeras 20), el título y los nombres
    de columna. El título es solo una fila ANTERIOR al encabezado («ENTREGA
    GLOSA INICIAL»): el propio encabezado trae «DEVOLUCION S/N» y no puede
    usarse para decidir el tipo de hoja."""
    titulos: list[str] = []
    for n, fila in enumerate(ws.iter_rows(max_row=20, values_only=True), start=1):
        celdas = [_norm(c) for c in fila]
        idx: dict[str, int] = {}
        for i, c in enumerate(celdas):
            for clave, alias in _ALIAS_NOTIF.items():
                if c in alias and clave not in idx:
                    idx[clave] = i
                    break
        if "factura" in idx and "valor" in idx and len(idx) >= 3:
            return n, idx, " ".join(titulos).upper(), {c for c in celdas if c}
        texto = " ".join(c for c in celdas if c)
        if texto:
            titulos.append(texto)
    return 0, {}, " ".join(titulos).upper(), set()


def _tipo_de_hoja(
    nombre_hoja: str, titulo: str, nombre_archivo: str, columnas: set[str] = frozenset()
) -> Optional[str]:
    """INICIAL, RATIFICADA o DEVOLUCION. Primero el nombre de la hoja, luego
    el título, luego las columnas (la «firma» de cada formato real), y solo
    al final el nombre del archivo."""
    h = _sin_tildes(nombre_hoja).upper().strip()
    if h in _HOJAS_DE_DETALLE:
        return None
    for texto in (h, titulo):
        if "RATIFICAD" in texto:
            return "RATIFICADA"
        if "DEVOLUC" in texto:
            return "DEVOLUCION"
        if "INICIAL" in texto:
            return "INICIAL"
    if {
        "fecha notificacion devolucion",
        "fecha de notificacion devolucion",
        "valor factura",
    } & columnas:
        return "DEVOLUCION"
    if {"devolucion s/n", "fecha recepcion", "fecha de recepcion"} & columnas:
        return "INICIAL"
    if {
        "fechaobjecion",
        "fecha notificacion objecion",
        "fecha de notificacion objecion",
    } & columnas:
        return "RATIFICADA"
    return "DEVOLUCION" if "DEVOLUC" in _sin_tildes(nombre_archivo).upper() else "INICIAL"


_COL_CONCEPTO = "listadoconceptos.conceptoobjecion.codigo"
_COL_CONCEPTO_NOMBRE = "listadoconceptos.conceptoobjecion.nombre"


def _txt(fila, i) -> str:
    if i is None or i >= len(fila) or fila[i] is None:
        return ""
    return str(fila[i]).strip()


def _causales_del_detalle(ws) -> dict[str, set[str]]:
    """De una hoja de detalle (I/R/D) solo se toma, por consecutivo, el código
    del concepto: ahí está la causal de la devolución (la hoja DEVOLUCIONES no
    la trae). Los valores del detalle NO se suman."""
    salida: dict[str, set[str]] = defaultdict(set)
    i_cons = i_cod = i_nom = None
    for n, fila in enumerate(ws.iter_rows(values_only=True), start=1):
        if i_cod is None:
            if n > 20:
                break
            celdas = [_norm(c) for c in fila]
            if _COL_CONCEPTO in celdas and "consecutivo" in celdas:
                i_cod, i_cons = celdas.index(_COL_CONCEPTO), celdas.index("consecutivo")
                i_nom = (
                    celdas.index(_COL_CONCEPTO_NOMBRE) if _COL_CONCEPTO_NOMBRE in celdas else None
                )
            continue
        cons, cod, nombre = _txt(fila, i_cons), _txt(fila, i_cod), _txt(fila, i_nom)
        if cons and cod:
            salida[cons].add(f"{cod} {nombre[:60]}".strip())
    return salida


def leer_notificaciones(
    carpeta: Optional[str], avance: Callable[[str], None] = lambda _t: None
) -> tuple[dict[str, dict], dict]:
    """Lo notificado por las entidades, por factura, leído de los Excel de entrega.

    Cada documento del DGH (consecutivo) se cuenta una vez aunque venga en
    varias entregas. La glosa inicial, la ratificada y la devolución van por
    separado: sumarlas contaría dos veces la misma plata. De la ratificada
    vale la ronda más reciente (2.ª, 3.ª ratificada son la misma plata).
    """
    from app.services.recepcion_service import _a_fecha, _a_float, _es_ratificada

    meta = {
        "carpeta": carpeta,
        "leida": False,
        "archivos": 0,
        "ilegibles": [],
        "renglones": 0,
        "saltados": [],
        "hojas_sin_encabezado": [],
        "renglones_sin_factura": 0,
        "archivos_sin_renglones": [],
        "tipo_por_hoja": [],
    }
    mirada = carpetas_del_servidor.mirar(carpeta)
    if not mirada.es_carpeta:
        # 18-11-2026: si el servidor no contesta, se dice eso y no «no se encontró».
        meta["motivo"] = (
            f"El motor no alcanza la carpeta de las notificaciones en este momento. {mirada.motivo}"
            if mirada.motivo
            else "No se encontró la carpeta (¿el motor tiene acceso a ella?)."
        )
        return {}, meta
    from openpyxl import load_workbook

    archivos = []
    for raiz, _dirs, nombres in os.walk(carpeta):
        for n in nombres:
            if n.lower().endswith((".xlsx", ".xlsm")) and not n.startswith("~$"):
                if any(p in _sin_tildes(n).upper() for p in _NO_SON_NOTIFICACIONES):
                    meta["saltados"].append(os.path.relpath(os.path.join(raiz, n), carpeta))
                    continue
                archivos.append(os.path.join(raiz, n))
    archivos.sort()
    vistos: set[tuple] = set()
    causales: dict[str, set[str]] = defaultdict(set)
    por_clave: dict[str, dict] = defaultdict(
        lambda: {
            "glosado": 0.0,
            "ratificado": 0.0,
            "n_inicial": 0,
            "n_ratificada": 0,
            "rondas": [],
            "iniciales": [],
            "repetidas": [],
            "devuelta": False,
            "valor_devuelto": 0.0,
            "fechas": [],
            "entidad": "",
            "referencia": set(),
            "dev_consecutivos": set(),
            "causales": set(),
            "archivos": set(),
        }
    )
    for k, ruta in enumerate(archivos, start=1):
        avance(f"Leyendo las notificaciones de glosas y devoluciones: {k} de {len(archivos)}")
        try:
            wb = load_workbook(ruta, read_only=True, data_only=True)
        except Exception:  # noqa: BLE001 — un archivo dañado no tumba el informe
            meta["ilegibles"].append(os.path.relpath(ruta, carpeta))
            continue
        meta["archivos"] += 1
        rel = os.path.relpath(ruta, carpeta)
        aporto = 0
        try:
            for ws in wb.worksheets:
                if _sin_tildes(ws.title).upper().strip() in _HOJAS_DE_DETALLE:
                    for cons, cods in _causales_del_detalle(ws).items():
                        causales[cons] |= cods
                    continue
                fila_h, idx, titulo, columnas = _encabezado(ws)
                if not fila_h:
                    if ws.max_row and ws.max_row > 1:
                        meta["hojas_sin_encabezado"].append(f"{rel} ! {ws.title}")
                    continue
                tipo = _tipo_de_hoja(ws.title, titulo, os.path.basename(ruta), columnas)
                if tipo is None:
                    continue
                meta["tipo_por_hoja"].append(f"{rel} ! {ws.title} → {tipo}")
                for fila in ws.iter_rows(min_row=fila_h + 1, values_only=True):

                    def celda(clave):
                        i = idx.get(clave)
                        return fila[i] if i is not None and i < len(fila) else None

                    mf = _RE_FACTURA.search(str(celda("factura") or ""))
                    if not mf:
                        if celda("factura") not in (None, "") or celda("valor") not in (None, ""):
                            meta["renglones_sin_factura"] += 1
                        continue
                    clave = mf.group(1)
                    valor = _a_float(celda("valor"))
                    fecha = _a_fecha(celda("fecha"))
                    t = tipo
                    if t == "INICIAL" and _norm(celda("devolucion")) in ("s", "si"):
                        t = "DEVOLUCION"
                    elif t == "INICIAL" and _es_ratificada(
                        str(celda("radicado") or ""), str(celda("referencia") or "")
                    ):
                        # Mismo criterio de la recepción del motor: una fila de
                        # INICIAL que dice «GLOSA RATIFICADA» es una ratificada.
                        t = "RATIFICADA"
                    consecutivo = str(celda("consecutivo") or "").strip()
                    llave = (
                        (t, clave, consecutivo) if consecutivo else (t, clave, round(valor), fecha)
                    )
                    if llave in vistos:
                        continue
                    vistos.add(llave)
                    meta["renglones"] += 1
                    aporto += 1
                    d = por_clave[clave]
                    if t == "INICIAL":
                        d["iniciales"].append(
                            (
                                _fecha(fecha) or date.min,
                                _numero(consecutivo),
                                consecutivo,
                                valor,
                                rel,
                            )
                        )
                        d["n_inicial"] += 1
                    elif t == "RATIFICADA":
                        d["rondas"].append((_fecha(fecha) or date.min, _numero(consecutivo), valor))
                        d["n_ratificada"] += 1
                    else:
                        d["devuelta"] = True
                        d["valor_devuelto"] = max(d["valor_devuelto"], valor)
                        if consecutivo:
                            d["dev_consecutivos"].add(consecutivo)
                        ref = str(celda("referencia") or celda("observacion") or "").strip()
                        if ref:
                            d["referencia"].add(ref[:80])
                    f = _fecha(fecha)
                    if f:
                        d["fechas"].append(f)
                    if not d["entidad"] and celda("entidad"):
                        d["entidad"] = str(celda("entidad")).strip()
                    d["archivos"].add(rel)
        finally:
            wb.close()
        if not aporto:
            meta["archivos_sin_renglones"].append(rel)
    for d in por_clave.values():
        # La misma glosa notificada otra vez en OTRA entrega, con otro
        # consecutivo y el mismo valor al peso, se cuenta una vez: en la
        # corrida real del 08-10-2026 había 182 facturas con la glosa al doble
        # exacto (unos $456 millones de más). Dos glosas de igual valor en la
        # MISMA entrega sí se suman. La repetida no se pierde: se nombra.
        primera_de: dict[int, str] = {}
        for _f, _n, cons, valor, rel in sorted(d["iniciales"], key=lambda t: (t[0], t[1])):
            v = round(valor)
            if v and v in primera_de and primera_de[v] != rel:
                d["repetidas"].append(f"cons. {cons or 'sin número'} en {rel}")
                continue
            primera_de.setdefault(v, rel)
            d["glosado"] += valor
        if d["rondas"]:
            d["ratificado"] = max(d["rondas"])[2]
        for cons in d["dev_consecutivos"]:
            d["causales"] |= causales.get(cons, set())
        d["fecha"] = min(d["fechas"]) if d["fechas"] else None
    meta["leida"] = True
    return dict(por_clave), meta


# ── El informe ──────────────────────────────────────────────────────────────


def _dias_habiles(desde: Optional[date], hasta: Optional[date]) -> Optional[int]:
    if not desde or not hasta:
        return None
    from app.services.festivos_colombia import dias_habiles_entre

    return dias_habiles_entre(desde, hasta)


# ── Lo pendiente de radicar y el veredicto antes de radicar (04-11-2026) ──
# Yesid, con «Radicación y plazos» en pantalla: «la idea es que se lean las
# rutas para ver lo que están pendientes como se tipificaron como esta y armar
# archivos paquetes para radicar a las entidades […] necesito es un informe
# completo». Las carpetas son las de sus listados del 08-10: «1. COMPARTIDA»
# (antes «1. DD FACTURACION») es lo que deja Facturación; la carpeta de la
# entidad, con la de quién radicó debajo, es lo radicado; los envíos radicados
# llevan «OK» («ENV-231356-OK-C-DGH», «ENV-235326-OK»).
#
# Yesid la confirmó el 04-11-2026 (RF-07): «el «OK» en el nombre del envío […]
# significa que ya se radicó con éxito a la entidad. Esa regla para
# clasificarla como radicada es correcta y firme». Cada fila dice por qué quedó
# en su estado, para que se compruebe.
ESTADO_RADICADA = "RADICADA"
ESTADO_PENDIENTE = "PENDIENTE"
ESTADO_FUERA_DE_CARPETAS = "FUERA DE LAS CARPETAS DE MES"
# RF-11, Yesid 04-11-2026: «"Con inconvenientes" significa que le falta un
# soporte médico, NO cambia el estado a radicada». Es una carpeta de la raíz de
# Y:, al lado de las de mes.
ESTADO_CON_INCONVENIENTES = "CON INCONVENIENTES"
_RE_CON_INCONVENIENTES = re.compile(r"^\s*con\s+inconvenientes\b", re.IGNORECASE)
LISTA_PARA_RADICAR = "LISTA PARA RADICAR"
SIN_FECHA_DE_LA_FACTURA = "NO SE SABE LA FECHA DE LA FACTURA"
FALTA_SOPORTE_MEDICO = "LE FALTA UN SOPORTE MÉDICO (está en «Con inconvenientes»)"
# «OK» después del número del envío: «ENV-231356-OK-C-DGH», «ENV-233845-OKDGH».
_RE_ENVIO_OK = re.compile(r"\d\D*OK", re.IGNORECASE)


def esta_con_inconvenientes(u: "Ubicacion") -> bool:
    """¿Está en la carpeta «Con inconvenientes» de la raíz de Y:? (RF-11)."""
    return bool(_RE_CON_INCONVENIENTES.match(_sin_tildes(u.raiz_carpeta or "")))


def estado_de_radicacion(ubicaciones: Iterable[Ubicacion], dgh: Optional[dict]) -> tuple[str, str]:
    """(estado, por qué) de una factura según dónde está y lo que dice el DGH."""
    ubicaciones = list(ubicaciones)
    if dgh and dgh.get("f_recibido"):
        return ESTADO_RADICADA, "el DGH tiene la fecha de radicación"
    if any(u.zona == "ENTIDAD" for u in ubicaciones):
        return ESTADO_RADICADA, "está en la carpeta de la entidad"
    if any(u.envio and _RE_ENVIO_OK.search(u.envio) for u in ubicaciones):
        return ESTADO_RADICADA, "el envío dice «OK»"
    # RF-11: antes que «pendiente», porque dice qué le falta.
    if any(esta_con_inconvenientes(u) for u in ubicaciones):
        return (
            ESTADO_CON_INCONVENIENTES,
            "está en «Con inconvenientes»: le falta un soporte médico (RF-11), y el DGH no "
            "tiene la fecha de radicación",
        )
    if any(u.zona == "FACTURACION" for u in ubicaciones):
        return (
            ESTADO_PENDIENTE,
            "solo está en la carpeta de Facturación: el envío no dice «OK» y el DGH no "
            "tiene la fecha de radicación",
        )
    donde = sorted({u.raiz_carpeta for u in ubicaciones if u.raiz_carpeta})
    return (
        ESTADO_FUERA_DE_CARPETAS,
        "no está en ninguna carpeta de mes"
        + (f"; está en «{'», «'.join(donde)}», que es de manejo interno (RF-11)" if donde else "")
        + ", y el DGH no tiene la fecha de radicación",
    )


def veredicto_antes_de_radicar(
    dias_desde_factura: Optional[int],
    faltan: str,
    n_no_cumple: int,
    con_inconvenientes: bool = False,
) -> str:
    """Lo que se le ve a una factura pendiente antes de radicarla.

    Por el Anexo Técnico No. 3 de la Res. 2284 de 2023 las causales de
    devolución son taxativas. De las cuatro, la que se puede ver desde aquí es
    la DE56: los soportes radicados después de 22 días hábiles desde la
    expedición de la factura. Lo demás (el XML, el RIPS y el CUV, y los nombres
    del Anexo Técnico 2) no es causal de devolución, pero la entidad lo glosa.

    `con_inconvenientes` (RF-11): está en «Con inconvenientes», que quiere decir
    que le falta un soporte médico. Va primero.

    Sin la fecha de la factura (17-11-2026) no sale LISTA. En la primera corrida
    con las carpetas de verdad, las dos únicas «LISTAS» de 18.291 eran facturas
    que llevaban desde febrero y marzo en la carpeta de Facturación: salían
    «LISTA PARA RADICAR (el DGH no trae la fecha…)». De una factura de la que
    no se sabe si está a tiempo no se dice que está lista: se dice que falta
    confirmar la fecha.
    """
    partes = [FALTA_SOPORTE_MEDICO] if con_inconvenientes else []
    if dias_desde_factura is None:
        partes.append(
            f"{SIN_FECHA_DE_LA_FACTURA}: ni el DGH ni el XML de net22 la traen. Confirme que no "
            f"pasaron {PLAZO_DIAS_HABILES} días hábiles antes de radicarla"
        )
    elif dias_desde_factura > PLAZO_DIAS_HABILES:
        partes.append(
            f"PASARON {dias_desde_factura} DÍAS HÁBILES DESDE LA FACTURA: la entidad la puede "
            f"devolver por DE56 (más de {PLAZO_DIAS_HABILES} días hábiles)"
        )
    if faltan:
        partes.append(f"LE FALTA: {faltan}")
    if n_no_cumple:
        partes.append(f"{n_no_cumple} NOMBRE(S) QUE NO CUMPLEN EL ANEXO TÉCNICO 2")
    return "; ".join(partes) or LISTA_PARA_RADICAR


def _fecha_de_texto(valor) -> Optional[date]:
    try:
        return date.fromisoformat(str(valor)[:10]) if valor else None
    except ValueError:
        return None


def _campos_de_net22(n: Optional[dict], leida: bool) -> dict:
    """Lo que dice net22 de una factura. Sin net22 leído, vacío (no se sabe);
    leído y sin la factura, «NO»."""
    from app.services.radicacion_entidades import entidad_por_nit

    if not n:
        return {
            "en_net22": "NO" if leida else "",
            "mes_expedicion": "",
            "f_expedicion": None,
            "nit_comprador": "",
            "entidad_xml": "",
            "valor_xml": None,
            "falta_en_net22": "",
        }
    return {
        "en_net22": "SÍ",
        "mes_expedicion": n.get("mes", ""),
        "f_expedicion": _fecha_de_texto(n.get("fecha")),
        "nit_comprador": n.get("nit", ""),
        "entidad_xml": entidad_por_nit(n.get("nit", "")) or n.get("nombre", ""),
        "valor_xml": n.get("valor"),
        "falta_en_net22": ", ".join(n.get("faltan") or []),
    }


ESTADO_SIN_LLEGAR = "EXPEDIDA, NO HA LLEGADO A Y:"


def _expedida_sin_y(
    clave: str,
    n: dict,
    d: Optional[dict],
    g: Optional[dict],
    nt: Optional[dict],
    hoy: date,
) -> dict:
    """Una factura expedida (net22) que no tiene carpeta en Y:.

    Si el DGH tiene la fecha de radicación, está radicada aunque no tenga
    carpeta. Si no, Facturación todavía no dejó sus soportes en Y:: se dice qué
    le falta en net22 y si ya pasaron los 22 días hábiles de la DE56."""
    campos = _campos_de_net22(n, True)
    radicada = bool(d and d.get("f_recibido"))
    dias = (
        None
        if radicada or not campos["f_expedicion"]
        else _dias_habiles(campos["f_expedicion"], hoy)
    )
    partes = []
    if not radicada:
        partes.append("FACTURACIÓN NO HA DEJADO SUS SOPORTES EN Y:")
        if dias is not None and dias > PLAZO_DIAS_HABILES:
            partes.append(
                f"PASARON {dias} DÍAS HÁBILES DESDE LA FACTURA: la entidad la puede devolver "
                f"por DE56 (más de {PLAZO_DIAS_HABILES} días hábiles)"
            )
        if campos["falta_en_net22"]:
            partes.append(f"EN NET22 LE FALTA: {campos['falta_en_net22']}")
    causales_motor = sorted(g["causales_dev"]) if g else []
    entidad = (d.get("entidad") if d else "") or campos["entidad_xml"]
    return {
        "factura": f"HUS{clave}",
        "estado": f"{ESTADO_RADICADA} (sin carpeta en Y:)" if radicada else ESTADO_SIN_LLEGAR,
        "entidad": entidad or "(sin entidad en el XML)",
        "entidad_dgh": (d.get("entidad") or "") if d else "",
        "nit_dgh": (d.get("nit") or "") if d else "",
        **campos,
        "dias_desde_factura": dias,
        "veredicto": "; ".join(partes),
        "f_radicacion": d["f_recibido"] if d else None,
        "carpeta_net22": n.get("carpeta", ""),
        # Lo glosado, con las mismas claves de las filas de Y: (`_vista`).
        "glosado": g["glosado"] if g else 0.0,
        "ratificado": g["ratificado"] if g else 0.0,
        "valor_devuelto": g["valor_devuelto"] if g else 0.0,
        "devuelta": "SÍ" if g and g["devuelta"] else "",
        "causal_devolucion": ", ".join(causales_motor),
        "glosado_notif": nt["glosado"] if nt else 0.0,
        "ratificado_notif": nt["ratificado"] if nt else 0.0,
        "valor_devuelto_notif": nt["valor_devuelto"] if nt else 0.0,
        "devuelta_notif": "SÍ" if nt and nt["devuelta"] else "",
        "causal_dev_notif": "; ".join(sorted(nt["causales"])) if nt else "",
    }


def _obligatorios(
    revisiones: list[Revision],
    nombres: list[str],
    en_zip: Optional[set[str]] = None,
    zip_sin_abrir: Iterable[str] = (),
    rips_txt_envio: str = "",
) -> tuple[list[str], list[str]]:
    """La factura en XML, el RIPS y el CUV: lo único que la norma exige siempre.

    Devuelve (lo que NO está en Y:, notas de dónde está lo demás). Lo que está
    dentro de un .zip, o el RIPS en TXT del envío (formato viejo, en otra
    carpeta), no cuenta como faltante: va en las notas, para que el auditor
    decida si así le sirve (revisión de la corrida real del 08-10-2026)."""
    codigos = {r.codigo for r in revisiones}
    en_zip = en_zip or set()
    txt_propio = any(_RE_TXT_RIPS.match(n) for n in nombres)
    faltan: list[str] = []
    notas: list[str] = []
    if "XML" not in codigos:
        if "XML" in en_zip:
            notas.append("XML dentro del .zip")
        else:
            faltan.append("XML de la factura")
    if "RIPS" not in codigos and not txt_propio:
        if "RIPS" in en_zip:
            notas.append("RIPS dentro del .zip")
        elif rips_txt_envio:
            notas.append(f"RIPS en TXT del envío (formato viejo): {rips_txt_envio}")
        else:
            faltan.append("RIPS")
    if "CUV" not in codigos:
        if "CUV" in en_zip:
            notas.append("CUV dentro del .zip")
        elif txt_propio or rips_txt_envio:
            notas.append("Sin CUV: el RIPS en TXT del formato viejo no lo trae")
        else:
            faltan.append("CUV")
    sin_abrir = sorted(zip_sin_abrir)
    if faltan and sin_abrir:
        notas.append(f"¿Dentro de {', '.join(sin_abrir[:3])}? No se pudo abrir para mirar")
    if faltan == ["XML de la factura"] and "RIPS" in codigos and "CUV" in codigos:
        notas.append(
            "El RIPS y la validación del Ministerio sí están; el XML no está guardado en Y:"
        )
    return faltan, notas


def _rango_meses(facturas: Iterable[Factura]) -> tuple[Optional[date], Optional[date]]:
    fechas = []
    for f in facturas:
        for u in f.ubicaciones:
            anio = u.anio or u.anio_orden
            if u.mes and anio:
                fechas.append(date(anio, _MESES.index(u.mes) + 1, 1))
    if not fechas:
        return None, None
    fin = max(fechas)
    siguiente = date(fin.year + (fin.month == 12), fin.month % 12 + 1, 1)
    return min(fechas), date.fromordinal(siguiente.toordinal() - 1)


def _preparar_ubicaciones(facturas: dict[str, Factura]) -> dict[str, str]:
    """Ajustes que necesitan ver TODAS las rutas a la vez:

      · a un mes sin año («9.SEPTIEMBRE») se le da, solo para ordenar, el año
        más alto de las demás carpetas de mes;
      · una carpeta que es entidad en algún mes no puede ser «quién radicó»
        en otro (ECOPETROL, SOS, UIS pasan la regla de forma de una persona);
      · los nombres de entidad que solo cambian en espacios o marcas de trabajo
        («ASMET SALUD», «ASMETSALUD») se juntan con el más frecuente.

    Devuelve el mapa clave de entidad → nombre que se muestra."""
    anios = [u.anio for f in facturas.values() for u in f.ubicaciones if u.anio]
    anio_def = max(anios) if anios else None
    entidades = Counter(
        u.entidad for f in facturas.values() for u in f.ubicaciones if u.entidad and u.mes
    )
    claves_entidad = {clave_entidad(e) for e in entidades}
    nombre_de: dict[str, str] = {}
    for nombre, _n in entidades.most_common():
        nombre_de.setdefault(clave_entidad(nombre), nombre)
    for f in facturas.values():
        for u in f.ubicaciones:
            if u.mes and not u.anio:
                u.anio_orden = anio_def
            if u.persona and clave_entidad(u.persona) in claves_entidad:
                u.persona = None
    return nombre_de


#: Lo que `_informe_de_lo_radicado_factura_por_factura` le devuelve a `armar_informe`.
_SALIDAS_DE_ARMAR_INFORME_1 = (
    "asignados",
    "comprimidos_mirados",
    "conteo_codigos",
    "conteo_estados",
    "filas_facturas",
    "filas_tipificacion",
    "sin_numero",
    "clave",
    "d",
    "n",
    "x",
)


def _informe_de_lo_radicado_factura_por_factura(
    *,
    alias,
    archivos_por_carpeta,
    avance,
    comprimidos_mirados,
    dgh,
    evidencia_por_envio,
    facturas,
    facturas_por_carpeta,
    glosas,
    hoy,
    nombre_entidad,
    revisar_carpetas,
    rips_envio,
    f=_NO_EXISTE,
    meta_notif=_NO_EXISTE,
    nombres=_NO_EXISTE,
    notif=_NO_EXISTE,
) -> dict:
    """El informe de lo radicado en Y:, 1 de 1: factura por factura, sus soportes, su
    tipificación y su estado, con los conteos.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `armar_informe`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `armar_informe` lee después.
    """
    # Lo que no existía en `armar_informe` tampoco existe aquí.
    if f is _NO_EXISTE:
        del f
    if meta_notif is _NO_EXISTE:
        del meta_notif
    if nombres is _NO_EXISTE:
        del nombres
    if notif is _NO_EXISTE:
        del notif
    sin_numero: set[str] = set()
    asignados: set[str] = set()
    revisados: set[str] = set()

    filas_facturas: list[dict] = []
    filas_tipificacion: list[dict] = []
    conteo_estados: Counter = Counter()
    conteo_codigos: Counter = Counter()
    for clave in sorted(facturas, key=lambda c: int(c)):
        f = facturas[clave]

        def listado_de(carpeta: str, f: Factura = f) -> list[Archivo]:
            # Una carpeta que no se pudo listar no se pierde: se cuenta con
            # los archivos que el índice tenía de ella.
            listados = archivos_por_carpeta.get(carpeta)
            if listados is None:
                listados = [a for a in f.archivos.values() if os.path.dirname(a.ruta) == carpeta]
            return listados

        mios, sueltos = archivos_de_la_factura(
            clave, f.carpetas, listado_de, lambda c: len(facturas_por_carpeta[c]), alias
        )
        sin_numero |= sueltos
        asignados.update(mios)
        revisiones = []
        for a in sorted(mios.values(), key=lambda x: x.nombre.upper()):
            # El número del nombre se compara con el de la CARPETA de la
            # factura: comparado con el del mismo nombre, nunca fallaba.
            r = revisar_nombre(
                a.nombre, _factura_de_carpeta(os.path.dirname(a.ruta)) or clave, a.tamano
            )
            revisiones.append(r)
            if a.ruta not in revisados:
                revisados.add(a.ruta)
                conteo_estados[r.estado] += 1
                if r.codigo in CODIGOS_ANEXO_2:
                    conteo_codigos[r.codigo] += 1
            if r.estado in (ESTADO_NO_CUMPLE, ESTADO_OBSERVACION):
                filas_tipificacion.append(
                    {
                        "factura": f.numero,
                        "archivo": a.nombre,
                        "codigo": r.codigo,
                        "estado": r.estado,
                        "detalle": r.detalle,
                        "carpeta": os.path.dirname(a.ruta),
                    }
                )
        nombres = [a.nombre for a in mios.values()]
        envios = sorted({x.envio_num for x in f.ubicaciones if x.envio_num})
        faltan, _n = _obligatorios(revisiones, nombres)
        en_zip: set[str] = set()
        zip_sin_abrir: list[str] = []
        txt_envio = next((rips_envio[e] for e in envios if e in rips_envio), "")
        if faltan and revisar_carpetas:
            # Solo se abre un comprimido cuando falta algo: cada uno es un
            # viaje por la red (se lee la lista del final, no se descomprime).
            for a in mios.values():
                if revisar_nombre(a.nombre, None).codigo != "COMPRIMIDO":
                    continue
                comprimidos_mirados += 1
                if comprimidos_mirados % 200 == 0:
                    avance(f"Mirando adentro de los comprimidos: {_es(comprimidos_mirados)}")
                adentro = mirar_comprimido(a.ruta)
                if adentro is None:
                    zip_sin_abrir.append(a.nombre)
                else:
                    en_zip |= adentro
        faltan, notas = _obligatorios(revisiones, nombres, en_zip, zip_sin_abrir, txt_envio)
        u = f.principal()
        meses = sorted({x.mes_texto for x in f.ubicaciones})
        d = dgh.get(clave)
        g = glosas.get(clave)
        n = notif.get(clave)
        envio_dgh = re.sub(r"\D", "", str(d["envio"] or "")) if d else ""
        al_reves = bool(
            d and d["f_factura"] and d["f_recibido"] and d["f_factura"] > d["f_recibido"]
        )
        dias = None if al_reves else (_dias_habiles(d["f_factura"], d["f_recibido"]) if d else None)
        if al_reves:
            fuera = "REVISAR: FECHAS AL REVÉS"
        elif dias is None:
            fuera = ""
        else:
            fuera = "SÍ" if dias > PLAZO_DIAS_HABILES else "NO"
        # La notificación que cuenta para el plazo es la primera DESPUÉS de la
        # radicación vigente del DGH; las anteriores son de otra radicación.
        notif_despues = sorted(
            x for x in (n["fechas"] if n else []) if d and d["f_recibido"] and x >= d["f_recibido"]
        )
        notif_antes = bool(n and d and d["f_recibido"] and n["fechas"] and not notif_despues)
        causales_motor = sorted(g["causales_dev"]) if g else []
        causales_notif = sorted(n["causales"]) if n else []
        devolucion_fuera = sorted(
            {
                c.split()[0]
                for c in causales_motor + causales_notif
                if c and not c.upper().startswith(_CAUSALES_DEVOLUCION)
            }
        )
        # 17-11-2026: fuera de las carpetas de mes, la primera carpeta no
        # siempre es una entidad («Radicacion Digital - Carpeta 2\\12. MALLAS
        # SSS» salía como la entidad «12. MALLAS SSS»). Solo cuenta si también
        # es entidad en alguna carpeta de mes («Con inconvenientes\\NUEVA EPS»):
        # `nombre_entidad` trae justo esas.
        entidad_carpeta = nombre_entidad.get(clave_entidad(u.entidad or ""), "")
        estado_rad, por_que_estado = estado_de_radicacion(f.ubicaciones, d)
        # Lo que falta radicar: la pendiente de Facturación y la que está en «Con
        # inconvenientes» (RF-11, 04-11-2026), que tampoco está radicada.
        con_inconvenientes = estado_rad == ESTADO_CON_INCONVENIENTES
        pendiente = estado_rad == ESTADO_PENDIENTE or con_inconvenientes
        dias_desde_factura = (
            _dias_habiles(d["f_factura"], hoy) if pendiente and d and d["f_factura"] else None
        )
        # La evidencia solo se pregunta de lo radicado (RF-13).
        envio_carpeta = ev.carpeta_del_envio(u.carpeta)
        veredicto_envio = evidencia_por_envio.get(envio_carpeta) if envio_carpeta else None
        if estado_rad != ESTADO_RADICADA:
            evidencia, evidencia_archivo = "", ""
        elif not revisar_carpetas:
            evidencia, evidencia_archivo = ev.NO_SE_REVISO, ""
        elif not envio_carpeta:
            evidencia, evidencia_archivo = ev.SIN_CARPETA_DE_ENVIO, ""
        elif veredicto_envio is None:
            evidencia, evidencia_archivo = ev.NO_SE_PUDO_LEER, ""
        else:
            evidencia, evidencia_archivo = veredicto_envio.estado, veredicto_envio.archivo
        filas_facturas.append(
            {
                "factura": f.numero,
                "en_periodo": f.tiene_mes,
                "mes": u.mes_texto,
                "meses": "; ".join(meses),
                "entidad_carpeta": entidad_carpeta,
                "entidad_dgh": d["entidad"] if d else "",
                # 11-11-2026: el NIT del tercero en el DGH, para darle un solo
                # nombre a cada entidad en «Radicar facturas nuevas».
                "nit_dgh": (d.get("nit") or "") if d else "",
                "entidad": (
                    d["entidad"] if d and d["entidad"] else (entidad_carpeta or "(sin entidad)")
                ),
                "quien": u.quien,
                "zona": u.zona,
                "envios": ", ".join(envios),
                "veces": len(envios) or 1,
                "envio_dgh": envio_dgh,
                "envio_coincide": (
                    "" if not d or not envio_dgh else ("SÍ" if envio_dgh in envios else "NO")
                ),
                "valor": d["valor"] if d else None,
                "f_factura": d["f_factura"] if d else None,
                "f_radicacion": d["f_recibido"] if d else None,
                "dias_habiles": dias,
                "fuera_de_plazo": fuera,
                "estado_dgh": d["estado"] if d else "",
                "n_archivos": len(mios),
                "codigos": " ".join(
                    sorted({r.codigo for r in revisiones if r.codigo in CODIGOS_ANEXO_2})
                ),
                "estado_radicacion": estado_rad,
                "por_que_estado": por_que_estado,
                "evidencia": evidencia,
                "evidencia_archivo": evidencia_archivo,
                "envio_carpeta": ev.nombre_de_carpeta(envio_carpeta) if envio_carpeta else "",
                "dias_desde_factura": dias_desde_factura,
                "veredicto": (
                    veredicto_antes_de_radicar(
                        dias_desde_factura,
                        ", ".join(faltan),
                        sum(1 for r in revisiones if r.estado == ESTADO_NO_CUMPLE),
                        con_inconvenientes,
                    )
                    if pendiente
                    else ""
                ),
                "n_no_cumple": sum(1 for r in revisiones if r.estado == ESTADO_NO_CUMPLE),
                "n_observacion": sum(1 for r in revisiones if r.estado == ESTADO_OBSERVACION),
                "faltan": ", ".join(faltan),
                "obligatorios_nota": "; ".join(notas),
                "otros_numeros": ", ".join(sorted(f.otros_numeros)),
                "glosas": g["n_glosas"] if g else 0,
                "glosado": (g["glosado"] if g else 0.0),
                "ratificado": (g["ratificado"] if g else 0.0),
                "aceptado": (g["aceptado"] if g else 0.0),
                "glosado_adres": (g["glosado_adres"] if g else 0.0),
                "codigos_glosa": (
                    ", ".join(c for c, _n in g["codigos"].most_common(6)) if g else ""
                ),
                "devuelta": "SÍ" if g and g["devuelta"] else "",
                "valor_devuelto": (g["valor_devuelto"] if g else 0.0),
                "causal_devolucion": ", ".join(causales_motor),
                "devolucion_fuera_2284": ", ".join(devolucion_fuera),
                "glosas_notif": (n["n_inicial"] + n["n_ratificada"]) if n else 0,
                "glosado_notif": n["glosado"] if n else 0.0,
                "glosa_repetida_notif": "; ".join(n["repetidas"][:3]) if n else "",
                "glosado_mayor": (
                    "SÍ"
                    if d
                    and d["valor"]
                    and (
                        (n["glosado"] if n else 0.0)
                        if meta_notif.get("leida")
                        else (g["glosado"] if g else 0.0)
                    )
                    > d["valor"] + 1
                    else ""
                ),
                "ratificado_notif": n["ratificado"] if n else 0.0,
                "rondas_ratificada_notif": n["n_ratificada"] if n else 0,
                "devuelta_notif": "SÍ" if n and n["devuelta"] else "",
                "valor_devuelto_notif": n["valor_devuelto"] if n else 0.0,
                "causal_dev_notif": "; ".join(causales_notif),
                "fecha_notif": n["fecha"] if n else None,
                "dias_rad_notif": (
                    _dias_habiles(d["f_recibido"], notif_despues[0]) if notif_despues else None
                ),
                "notif_antes_de_radicacion": "SÍ" if notif_antes else "",
                "referencia_dev_notif": "; ".join(sorted(n["referencia"])) if n else "",
                "archivos_notif": "; ".join(sorted(n["archivos"])[:5]) if n else "",
                "carpeta": u.carpeta,
                # 04-11-2026 (RF-10, paso 2): los archivos de la factura en Y:,
                # uno por uno, para armar su paquete sin copiar los de otra
                # factura de la misma carpeta. Solo de las que faltan por radicar.
                "archivos": sorted(mios) if pendiente else [],
            }
        )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARMAR_INFORME_1}


def armar_informe(
    db,
    entradas: list,
    raiz: str,
    meta_indice: dict,
    revisar_carpetas: bool = True,
    avance: Callable[[str], None] = lambda _t: None,
    hilos: int = 8,
    carpeta_notif: Optional[str] = None,
    hoy: Optional[date] = None,
    raiz_net22: str = "",
    cache_net22: Optional[Path] = None,
) -> dict:
    """Junta las cuatro fuentes. Devuelve las filas de cada hoja y el resumen.

    `hoy` es el día contra el que se cuentan los días hábiles de lo pendiente
    (por defecto, hoy).

    `raiz_net22` (04-11-2026, RF-01): la carpeta de facturación electrónica. Con
    ella se leen las facturas expedidas de los meses del informe y se arma el
    recorrido entero. Vacía, no se lee: solo la pasa `_trabajar` (la pantalla),
    para que las pruebas nunca toquen el servidor de verdad."""
    hoy = hoy or date.today()
    avance(f"Agrupando {_es(len(entradas))} archivos del índice por factura…")
    facturas = reunir_facturas(entradas, raiz)
    avance("Leyendo la radicación del DGH…")
    dgh, meta_dgh = leer_radicacion_dgh(db)
    alias = juntar_numeros_mal_escritos(facturas, dgh)
    nombre_entidad = _preparar_ubicaciones(facturas)

    archivos_por_carpeta: dict[str, list[Archivo]] = {}
    ilegibles: dict[str, str] = {}
    if revisar_carpetas:
        carpetas = sorted({c for f in facturas.values() for c in f.carpetas})
        avance(f"Revisando los nombres de los soportes en {_es(len(carpetas))} carpetas…")
        sin_mirar: dict[str, str] = {}
        archivos_por_carpeta, ilegibles = listar_carpetas(carpetas, avance, hilos, sin_mirar)
        _que_el_servidor_conteste(raiz, sin_mirar.values())
    rips_envio = rips_txt_por_envio(raiz, avance, hilos) if revisar_carpetas else {}
    comprimidos_mirados = 0

    # 09-11-2026 (RF-13): la evidencia de que cada envío se subió a la
    # plataforma. Yesid: «si todo tiene su soporte de que se subio a la
    # plataforma»; la evidencia son «pantallazos, pdf y imagenes». Va suelta en
    # la carpeta del envío (el certificado de ENV-237885-OK-C), sin el número de
    # la factura, así que el índice no la tiene: se lista cada envío una vez.
    envios_carpetas: dict[str, set[str]] = defaultdict(set)
    ubicacion_del_envio: dict[str, Ubicacion] = {}
    for f in facturas.values():
        for x in f.ubicaciones:
            ce = ev.carpeta_del_envio(x.carpeta)
            if ce:
                envios_carpetas[ce].add(f.clave)
                ubicacion_del_envio.setdefault(ce, x)
    evidencia_por_envio: dict[str, ev.Veredicto] = {}
    if revisar_carpetas and envios_carpetas:
        avance(f"Buscando la evidencia de la radicación en {_es(len(envios_carpetas))} envíos…")
        nombres_envio, ilegibles_envio = ev.listar_envios(
            sorted(envios_carpetas), archivos_por_carpeta, avance, hilos, es_del_sistema
        )
        ilegibles.update(ilegibles_envio)
        for ce, nombres in nombres_envio.items():
            evidencia_por_envio[ce] = ev.veredicto_del_envio(
                nombres, ev.numero_del_envio(ce), envios_carpetas[ce]
            )

    avance("Leyendo las glosas cargadas en el motor…")
    glosas, meta_glosas = leer_glosas(db)
    if carpeta_notif:
        notif, meta_notif = leer_notificaciones(carpeta_notif, avance)
    else:
        notif, meta_notif = {}, {"leida": False, "motivo": "No se pidió.", "carpeta": None}

    # De quién es cada archivo lo dice `archivos_de_la_factura`.
    facturas_por_carpeta: dict[str, set[str]] = defaultdict(set)
    for f in facturas.values():
        for c in f.carpetas:
            facturas_por_carpeta[c].add(f.clave)
    # Fase 2b: movido tal cual a `_informe_de_lo_radicado_factura_por_factura`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _armar_informe_1 = _informe_de_lo_radicado_factura_por_factura(
        alias=alias,
        archivos_por_carpeta=archivos_por_carpeta,
        avance=avance,
        comprimidos_mirados=comprimidos_mirados,
        dgh=dgh,
        evidencia_por_envio=evidencia_por_envio,
        facturas=facturas,
        facturas_por_carpeta=facturas_por_carpeta,
        glosas=glosas,
        hoy=hoy,
        nombre_entidad=nombre_entidad,
        revisar_carpetas=revisar_carpetas,
        rips_envio=rips_envio,
        f=locals().get("f", _NO_EXISTE),
        meta_notif=locals().get("meta_notif", _NO_EXISTE),
        nombres=locals().get("nombres", _NO_EXISTE),
        notif=locals().get("notif", _NO_EXISTE),
    )
    asignados = _armar_informe_1["asignados"]
    comprimidos_mirados = _armar_informe_1["comprimidos_mirados"]
    conteo_codigos = _armar_informe_1["conteo_codigos"]
    conteo_estados = _armar_informe_1["conteo_estados"]
    filas_facturas = _armar_informe_1["filas_facturas"]
    filas_tipificacion = _armar_informe_1["filas_tipificacion"]
    sin_numero = _armar_informe_1["sin_numero"]
    if _armar_informe_1["clave"] is not _NO_EXISTE:
        clave = _armar_informe_1["clave"]
    if _armar_informe_1["d"] is not _NO_EXISTE:
        d = _armar_informe_1["d"]
    if _armar_informe_1["n"] is not _NO_EXISTE:
        n = _armar_informe_1["n"]
    if _armar_informe_1["x"] is not _NO_EXISTE:
        x = _armar_informe_1["x"]

    del_periodo = [x for x in filas_facturas if x["en_periodo"]]
    fuera_del_periodo = [x for x in filas_facturas if not x["en_periodo"]]
    claves_del_periodo = {clave_factura(x["factura"]) for x in del_periodo}

    # Lo que el DGH dice radicado en el periodo de las carpetas y no tiene
    # carpeta de mes en el servidor.
    desde, hasta = _rango_meses(facturas.values())
    sin_carpeta = []
    if desde and hasta:
        for clave, d in dgh.items():
            fr = d["f_recibido"]
            if fr and desde <= fr <= hasta and clave not in claves_del_periodo:
                sin_carpeta.append(d)
    sin_carpeta.sort(key=lambda d: (d["f_recibido"], d["factura"]))

    # ── net22: lo expedido y el recorrido entero (04-11-2026, RF-01) ──────
    # Yesid: «unifica el recorrido completo de la factura (expedida, en Y:,
    # radicada, glosada/devuelta/ratificada)». Se leen las facturas expedidas
    # de los meses del informe (`net22_facturas.leer_net22`).
    from app.services.net22_facturas import leer_net22, meses_entre

    net22: dict[str, dict] = {}
    meta_net22: dict = {"leida": False, "motivo": "No se pidió."}
    if raiz_net22 and desde and hasta:
        avance("Leyendo net22: las facturas expedidas de esos meses…")
        net22, meta_net22 = leer_net22(
            raiz_net22, meses_entre(desde, hasta), avance, hilos, cache_net22
        )
    elif raiz_net22:
        meta_net22 = {"leida": False, "motivo": "Sin carpetas de mes en Y: no hay meses que leer."}
    for x in filas_facturas:
        n = net22.get(clave_factura(x["factura"]))
        x.update(_campos_de_net22(n, bool(meta_net22.get("leida"))))
        # La DE56 de una pendiente sin la fecha del DGH: la de expedición del XML.
        if (
            x["estado_radicacion"] in (ESTADO_PENDIENTE, ESTADO_CON_INCONVENIENTES)
            and x["dias_desde_factura"] is None
            and x["f_expedicion"]
        ):
            x["dias_desde_factura"] = _dias_habiles(x["f_expedicion"], hoy)
            x["veredicto"] = veredicto_antes_de_radicar(
                x["dias_desde_factura"],
                x["faltan"],
                x["n_no_cumple"],
                x["estado_radicacion"] == ESTADO_CON_INCONVENIENTES,
            )
    claves_en_y = {clave_factura(x["factura"]) for x in filas_facturas}
    sin_llegar_a_y = [
        _expedida_sin_y(c, n, dgh.get(c), glosas.get(c), notif.get(c), hoy)
        for c, n in sorted(net22.items(), key=lambda kv: int(kv[0]))
        if c not in claves_en_y
    ]

    notif_sin_carpeta = [
        {
            "factura": f"HUS{c}",
            "entidad": notif[c]["entidad"],
            "fecha": notif[c]["fecha"],
            "glosado": notif[c]["glosado"],
            "ratificado": notif[c]["ratificado"],
            "devuelto": notif[c]["valor_devuelto"],
            "archivos": "; ".join(sorted(notif[c]["archivos"])[:5]),
        }
        for c in sorted(notif, key=int)
        if c not in claves_del_periodo
    ]

    envios_sin_evidencia, envios_con_error, conteo_evidencia = _envios_por_evidencia(
        evidencia_por_envio, envios_carpetas, ubicacion_del_envio, filas_facturas
    )

    avance("Sacando los totales…")
    resumen = _totales(del_periodo)
    resumen.update(
        {
            "facturas": len(del_periodo),
            "fuera_del_periodo": len(fuera_del_periodo),
            "fuera_del_periodo_valor": sum(x["valor"] or 0 for x in fuera_del_periodo),
            "archivos_revisados": sum(conteo_estados.values()),
            "por_estado_nombre": dict(conteo_estados),
            "por_codigo": dict(conteo_codigos),
            "archivos_sueltos_del_envio": len(sin_numero - asignados),
            "numeros_mal_escritos": len(alias),
            "glosas_repetidas": sum(1 for x in del_periodo if x["glosa_repetida_notif"]),
            "solo_falta_xml": sum(
                1 for x in del_periodo if "el XML no está guardado" in x["obligatorios_nota"]
            ),
            "rips_txt_del_envio": sum(
                1 for x in del_periodo if "RIPS en TXT del envío" in x["obligatorios_nota"]
            ),
            "dentro_del_zip": sum(
                1 for x in del_periodo if "dentro del .zip" in x["obligatorios_nota"]
            ),
            "zip_sin_abrir": sum(
                1 for x in del_periodo if "No se pudo abrir" in x["obligatorios_nota"]
            ),
            "comprimidos_mirados": comprimidos_mirados,
            "glosado_mayor": sum(1 for x in del_periodo if x["glosado_mayor"]),
            "carpetas_ilegibles": len(ilegibles),
            "sin_dgh": sum(1 for x in del_periodo if x["valor"] is None),
            "dgh_sin_carpeta": len(sin_carpeta),
            "periodo": (desde, hasta),
            "indice": meta_indice,
            "dgh": meta_dgh,
            "glosas": meta_glosas,
            "notificaciones": meta_notif,
            "net22": meta_net22,
            "notif_sin_carpeta": len(notif_sin_carpeta),
            "notif_sin_carpeta_glosado": sum(x["glosado"] for x in notif_sin_carpeta),
            "notif_sin_carpeta_ratificado": sum(x["ratificado"] for x in notif_sin_carpeta),
            "notif_sin_carpeta_devuelto": sum(x["devuelto"] for x in notif_sin_carpeta),
            "revisar_carpetas": revisar_carpetas,
            "evidencia": {
                "revisada": revisar_carpetas,
                "envios_con_ok": sum(
                    conteo_evidencia[e]
                    for e in (ev.CON_EVIDENCIA, ev.SIN_EVIDENCIA, ev.POR_ACLARAR, ev.SOLO_ERROR)
                ),
                "con_evidencia": conteo_evidencia[ev.CON_EVIDENCIA],
                "sin_evidencia": conteo_evidencia[ev.SIN_EVIDENCIA],
                "por_aclarar": conteo_evidencia[ev.POR_ACLARAR],
                "solo_error": conteo_evidencia[ev.SOLO_ERROR],
                "con_error_adentro": len(envios_con_error),
                "facturas": dict(Counter(x["evidencia"] for x in del_periodo if x["evidencia"])),
            },
        }
    )
    return {
        "facturas": del_periodo,
        "fuera_del_periodo": fuera_del_periodo,
        "envios_sin_evidencia": envios_sin_evidencia,
        "envios_con_error": envios_con_error,
        "sin_llegar_a_y": sin_llegar_a_y,
        "tipificacion": filas_tipificacion,
        "sin_carpeta": sin_carpeta,
        "notif_sin_carpeta": notif_sin_carpeta,
        "ilegibles": [
            {
                "carpeta": c,
                "motivo": m,
                "factura": f"HUS{_factura_de_carpeta(c)}" if _factura_de_carpeta(c) else "",
            }
            for c, m in sorted(ilegibles.items())
        ],
        "resumen": resumen,
    }


def _envios_por_evidencia(
    evidencia_por_envio: dict[str, "ev.Veredicto"],
    envios_carpetas: dict[str, set[str]],
    ubicacion_del_envio: dict[str, Ubicacion],
    filas_facturas: list[dict],
) -> tuple[list[dict], list[dict], Counter]:
    """Los envíos que dicen «OK» en las carpetas de mes, uno por renglón (RF-13):
    los que no traen evidencia clara y los que traen un pantallazo de ERROR.
    Devuelve también la cuenta de envíos por estado de la evidencia.

    La entidad del envío es la del DGH de sus facturas (la más repetida); así se
    juntan los nombres distintos de carpeta («POLICIA», «PONAL»…). Sin el DGH,
    la de la carpeta."""
    por_clave = {clave_factura(x["factura"]): x for x in filas_facturas}
    sin_evidencia: list[dict] = []
    con_error: list[dict] = []
    conteo: Counter = Counter()
    for carpeta, v in evidencia_por_envio.items():
        u = ubicacion_del_envio.get(carpeta)
        if u is None or not u.mes or not ev.dice_ok(carpeta):
            continue
        claves = sorted(envios_carpetas.get(carpeta, ()), key=int)
        filas = [por_clave[c] for c in claves if c in por_clave]
        entidades = Counter(x["entidad"] for x in filas if x.get("entidad"))
        renglon = {
            "mes": u.mes_texto,
            "entidad": entidades.most_common(1)[0][0] if entidades else (u.entidad or ""),
            "quien": u.quien,
            "envio": ev.nombre_de_carpeta(carpeta),
            "estado": v.estado,
            "archivo": v.archivo,
            "evidencias": "; ".join(v.evidencias[:5]),
            "dudosos": "; ".join(v.dudosos[:5]),
            "errores": "; ".join(v.errores[:5]),
            "soportes_sin_norma": len(v.soportes_sin_norma),
            "facturas": len(claves),
            "valor": sum(x["valor"] or 0 for x in filas),
            "lista_facturas": ", ".join(f"HUS{c}" for c in claves[:20])
            + (f" y {len(claves) - 20} más" if len(claves) > 20 else ""),
            "carpeta": carpeta,
        }
        conteo[v.estado] += 1
        if v.estado != ev.CON_EVIDENCIA:
            sin_evidencia.append(renglon)
        if v.tiene_error:
            con_error.append(renglon)

    def orden(x: dict):
        return (_orden_mes(x["mes"]), x["entidad"], x["envio"])

    return sorted(sin_evidencia, key=orden), sorted(con_error, key=orden), conteo


def _totales(filas: list[dict]) -> dict:
    valor = sum(x["valor"] or 0 for x in filas)
    return {
        "valor_radicado": valor,
        "glosado": sum(x["glosado"] for x in filas),
        "ratificado": sum(x["ratificado"] for x in filas),
        "aceptado": sum(x["aceptado"] for x in filas),
        "glosado_adres": sum(x["glosado_adres"] for x in filas),
        "devueltas": sum(1 for x in filas if x["devuelta"]),
        "valor_devuelto": sum(x["valor_devuelto"] for x in filas),
        "con_glosa": sum(1 for x in filas if x["glosas"] or x["glosado_adres"]),
        "fuera_de_plazo": sum(1 for x in filas if x["fuera_de_plazo"] == "SÍ"),
        "con_faltantes": sum(1 for x in filas if x["faltan"]),
        "con_nombres_malos": sum(1 for x in filas if x["n_no_cumple"]),
        "con_glosa_notif": sum(1 for x in filas if x["glosado_notif"] or x["ratificado_notif"]),
        # El recorrido que pidió Yesid: de las radicadas, cuántas facturas se
        # glosaron y cuántas se ratificaron (no solo cuánta plata).
        "glosadas": sum(1 for x in filas if x["glosado"]),
        "ratificadas": sum(1 for x in filas if x["ratificado"]),
        "glosadas_notif": sum(1 for x in filas if x["glosado_notif"]),
        "ratificadas_notif": sum(1 for x in filas if x["ratificado_notif"]),
        "glosado_notif": sum(x["glosado_notif"] for x in filas),
        "ratificado_notif": sum(x["ratificado_notif"] for x in filas),
        "devueltas_notif": sum(1 for x in filas if x["devuelta_notif"]),
        "valor_devuelto_notif": sum(x["valor_devuelto_notif"] for x in filas),
    }


def agrupar(filas: list[dict], *campos: str) -> list[dict]:
    """Totales por los campos pedidos (entidad, quién, mes…)."""
    grupos: dict[tuple, list[dict]] = defaultdict(list)
    for x in filas:
        grupos[tuple(x[c] for c in campos)].append(x)
    salida = []
    for llave, xs in grupos.items():
        t = _totales(xs)
        fila = dict(zip(campos, llave))
        fila["facturas"] = len(xs)
        fila["sin_valor_dgh"] = sum(1 for x in xs if x["valor"] is None)
        fila.update(t)
        salida.append(fila)
    salida.sort(key=lambda r: (-r["valor_radicado"], -r["facturas"]))
    return salida


# ── El Excel ────────────────────────────────────────────────────────────────
#
# 08-10-2026, Yesid, al ver el primer informe real (112.321 facturas, 24 MB):
# «ayúdame a que sea más entendible sin tanto ruido visual». El primero traía
# 41 columnas por factura, cada cifra de glosa en dos juegos (notificado y
# motor), las rutas completas y 16.000 observaciones menores en renglones.
# Y luego: «no me dice se radicaron 10.000 facturas y de estas se glosaron
# 5000 que son tales y se ratifican 200 que son tales». Ahora:
#   · RESUMEN de una pantalla que arranca con ese recorrido (radicadas →
#     glosadas → ratificadas → devueltas, en facturas y en plata), con un
#     vínculo a la lista de cada paso; luego entidades, quién radicó y lo
#     que hay que revisar;
#   · RADICADAS, GLOSADAS, RATIFICADAS y DEVUELTAS: cuáles son, una por fila;
#   · UNA sola fuente de glosas en las hojas principales: las notificaciones
#     de Z: (o lo del motor si Z: no se pudo leer, y se dice);
#   · cada hoja dice en su primera fila qué es y cuánto suma;
#   · RADICADAS con lo esencial a la vista y el detalle técnico plegado (+);
#   · SOPORTES_MAL_NOMBRADOS solo con lo que NO cumple y un motivo corto;
#   · PARA_REVISAR junta lo que no cruza y lo que quedó por fuera.

_PESOS = '"$" #,##0'
_ENTERO = "#,##0"
# En las hojas de una fila por factura, el cero no se escribe: la mayoría de
# facturas no tiene glosa y una columna llena de «$ 0» es puro ruido.
_PESOS_0 = '"$" #,##0;-"$" #,##0;""'
_ENTERO_0 = '#,##0;-#,##0;""'
_PCT = "0.0%"
_FECHA = "DD/MM/YYYY"
_AZUL = "1F3A5F"
_GRIS = "6B7280"
_FONDO_ENC = "DCE6F1"
_FONDO_SUB = "EEF3F8"
_FONDO_BANDA = "F7F9FC"

# Motivo corto de cada nombre que no cumple (el detalle largo va en NORMA).
_MOTIVOS = (
    ("SIN CÓDIGO", "Sin abreviatura del Anexo 2"),
    ("RIPS TXT", "RIPS en TXT (formato viejo)"),
    ("espacios", "Espacios en el nombre"),
    ("El NIT del nombre", "Otro NIT"),
    ("no es el de la carpeta", "Número de otra factura"),
    ("no es el número de factura", "Sin número de factura"),
    ("Le falta una parte", "Le falta una parte"),
    ("van en PDF", "No es PDF"),
    ("1 GB", "Pasa de 1 GB"),
)


def _motivo_corto(fila: dict) -> str:
    texto = f"{fila.get('codigo', '')} {fila.get('detalle', '')}"
    motivos = [corto for clave, corto in _MOTIVOS if clave in texto]
    return "; ".join(dict.fromkeys(motivos)) or "Ver la norma"


def _vista(x: dict, fuente_z: bool) -> dict:
    """Las cifras de glosa que se muestran: las de Z: o, si no se leyó, las
    del motor. Nunca las dos en la misma columna."""
    if fuente_z:
        return {
            "glosado_v": x["glosado_notif"],
            "ratificado_v": x["ratificado_notif"],
            "devuelto_v": x["valor_devuelto_notif"],
            "devuelta_v": bool(x["devuelta_notif"]),
            "causal_v": x.get("causal_dev_notif", ""),
        }
    return {
        "glosado_v": x["glosado"],
        "ratificado_v": x["ratificado"],
        "devuelto_v": x["valor_devuelto"],
        "devuelta_v": bool(x["devuelta"]),
        "causal_v": x["causal_devolucion"],
    }


def _metricas(xs: list[dict]) -> dict:
    """Las cifras de un grupo de facturas: cuántas se radicaron y, de ellas,
    cuántas se glosaron, se ratificaron y se devolvieron, con su plata."""
    valor = sum(x["valor"] or 0 for x in xs)
    glosadas = [x for x in xs if x["glosado_v"]]
    ratificadas = [x for x in xs if x["ratificado_v"]]
    devueltas = [x for x in xs if x["devuelta_v"]]
    glosado = sum(x["glosado_v"] for x in glosadas)
    return {
        "facturas": len(xs),
        "valor": valor,
        "glosadas": len(glosadas),
        "valor_glosadas": sum(x["valor"] or 0 for x in glosadas),
        "glosado": glosado,
        "pct": (glosado / valor) if valor else None,
        "ratificadas": len(ratificadas),
        "valor_ratificadas": sum(x["valor"] or 0 for x in ratificadas),
        "ratificado": sum(x["ratificado_v"] for x in ratificadas),
        "devueltas": len(devueltas),
        "valor_devueltas": sum(x["valor"] or 0 for x in devueltas),
        "devuelto": sum(x["devuelto_v"] for x in devueltas),
        "tarde": sum(1 for x in xs if x["fuera_de_plazo"] == "SÍ"),
        "mal_nombrados": sum(1 for x in xs if x["n_no_cumple"]),
        "sin_obligatorios": sum(1 for x in xs if x["faltan"]),
        "sin_dgh": sum(1 for x in xs if x["valor"] is None),
    }


def _filas_del_recorrido(datos: dict, filas: list[dict], fuente_z: bool) -> list[dict]:
    """Una fila por factura expedida (net22): las que llegaron a Y: y las que no,
    con la entidad por NIT de la ficha cuando se pudo, y lo glosado según
    `_vista`. Vacía si net22 no se leyó."""
    if not (datos["resumen"].get("net22") or {}).get("leida"):
        return []
    salida = []
    for x in filas:
        if x.get("en_net22") == "SÍ":
            salida.append(
                x
                | {
                    "en_y": "SÍ",
                    "estado_recorrido": x["estado_radicacion"],
                    "entidad_recorrido": x.get("entidad_xml") or x["entidad"],
                }
            )
    for x in datos.get("sin_llegar_a_y", []):
        salida.append(
            x
            | _vista(x, fuente_z)
            | {
                "en_y": "NO",
                "estado_recorrido": x["estado"],
                "entidad_recorrido": x.get("entidad_xml") or x["entidad"],
                "carpeta": x.get("carpeta_net22", ""),
            }
        )
    return salida


def _recorrido(datos: dict, filas: list[dict], fuente_z: bool) -> dict:
    """Expedidas (net22) → llegaron a Y: → radicadas / pendientes / sin llegar,
    y de ellas glosadas, ratificadas y devueltas (04-11-2026, RF-01)."""
    net = datos["resumen"].get("net22") or {}
    if not net.get("leida"):
        return {"leida": False, "motivo": net.get("motivo") or "No se leyó net22."}
    todas = _filas_del_recorrido(datos, filas, fuente_z)

    def cuentas(xs: list[dict]) -> dict:
        return {
            "expedidas": len(xs),
            "valor": sum(x.get("valor_xml") or 0 for x in xs),
            "llegaron_a_y": sum(1 for x in xs if x["en_y"] == "SÍ"),
            "radicadas": sum(
                1 for x in xs if str(x["estado_recorrido"]).startswith(ESTADO_RADICADA)
            ),
            "pendientes": sum(1 for x in xs if x["estado_recorrido"] == ESTADO_PENDIENTE),
            "sin_llegar": sum(1 for x in xs if x["estado_recorrido"] == ESTADO_SIN_LLEGAR),
            "glosadas": sum(1 for x in xs if x["glosado_v"]),
            "ratificadas": sum(1 for x in xs if x["ratificado_v"]),
            "devueltas": sum(1 for x in xs if x["devuelta_v"]),
        }

    grupos: dict[str, list[dict]] = defaultdict(list)
    for x in todas:
        grupos[x["entidad_recorrido"] or "(sin entidad)"].append(x)
    faltan: Counter = Counter()
    for x in todas:
        for f in str(x.get("falta_en_net22") or "").split(", "):
            if f:
                faltan[f] += 1
    return {
        "leida": True,
        "meses": net.get("meses", []),
        "meses_sin_carpeta": net.get("sin_carpeta", []),
        **cuentas(todas),
        "faltan_en_net22": [{"que": k, "facturas": v} for k, v in faltan.most_common()],
        "por_entidad": sorted(
            ({"nombre": k, **cuentas(v)} for k, v in grupos.items()),
            key=lambda e: (-e["expedidas"], e["nombre"]),
        ),
    }


def para_la_pantalla(datos: dict) -> dict:
    """Las cifras del informe para la pantalla «Radicación y plazos» de /v2.

    Yesid, 29-10-2026: «que se vea que se ha radicado que soporte se han
    enviado y de eso que se convierte en glosas asi llevamos un control muy
    bueno de calidad». Son las MISMAS cuentas de la hoja RESUMEN del Excel
    (`_vista` y `_metricas`): la glosa que se cuenta es la de las
    notificaciones de Z: si se leyeron, y si no, la cargada en el motor.

    Solo totales por grupo: ningún número de factura, ruta ni dato de
    paciente. El detalle, factura por factura, sigue en el Excel."""
    r = datos["resumen"]
    fuente_z = bool(r["notificaciones"].get("leida"))
    filas = [x | _vista(x, fuente_z) for x in datos["facturas"]]

    def grupos(clave: str, orden=None) -> list[dict]:
        g: dict[str, list[dict]] = defaultdict(list)
        for x in filas:
            g[x[clave] or "(sin dato)"].append(x)
        salida = [{"nombre": k, **_metricas(v)} for k, v in g.items()]
        if orden:
            salida.sort(key=lambda m: orden(m["nombre"]))
        else:
            salida.sort(key=lambda m: -m["valor"])
        return salida

    # El control de calidad: ¿a las facturas con los soportes mal nombrados o
    # sin el XML, el RIPS o el CUV les va peor que a las que iban en regla?
    con_problema = [x for x in filas if x["n_no_cumple"] or x["faltan"]]
    en_regla = [x for x in filas if not (x["n_no_cumple"] or x["faltan"])]

    def tasas(xs: list[dict]) -> dict:
        m = _metricas(xs)
        n = m["facturas"]
        return {
            "facturas": n,
            "glosadas": m["glosadas"],
            "devueltas": m["devueltas"],
            "pct_glosadas": (m["glosadas"] / n) if n else None,
            "pct_devueltas": (m["devueltas"] / n) if n else None,
        }

    codigos: Counter = Counter()
    for x in filas:
        if x["glosado_v"]:
            for c in str(x.get("codigos_glosa") or "").split(","):
                if c.strip():
                    codigos[c.strip()] += 1
    # 04-11-2026: por el Anexo Técnico No. 3 de la Res. 2284 las causales de
    # devolución son taxativas (DE16, DE44, DE50 y DE56). Se cuentan por código
    # y con el texto oficial (`causales_devolucion`), no con el que traiga la
    # notificación («pertenecla»). Una «devolución» con causal de glosa (TA2901,
    # SO0101…) se cuenta aparte: la norma no la admite como devolución.
    from app.services.causales_devolucion import causal as _causal_oficial

    causales_dev: Counter = Counter()
    de_glosa: Counter = Counter()
    facturas_de_glosa = 0
    for x in filas:
        if not x["devuelta_v"]:
            continue
        ajena = False
        for c in re.split(r"[;,]", str(x.get("causal_v") or "")):
            codigo = (c.strip().split() or [""])[0].upper()
            if not codigo:
                continue
            oficial = _causal_oficial(codigo)
            if oficial:
                causales_dev[f"{oficial['codigo']} {oficial['texto']}"] += 1
            else:
                de_glosa[codigo] += 1
                ajena = True
        facturas_de_glosa += ajena

    # Lo pendiente de radicar, por entidad (las filas traen el estado y el
    # veredicto de `estado_de_radicacion` y `veredicto_antes_de_radicar`).
    pend = [x for x in filas if x.get("estado_radicacion") == ESTADO_PENDIENTE]

    def resumen_pendientes(xs: list[dict]) -> dict:
        return {
            "facturas": len(xs),
            "valor": sum(x["valor"] or 0 for x in xs),
            "listas": sum(1 for x in xs if str(x["veredicto"]).startswith(LISTA_PARA_RADICAR)),
            "fuera_de_plazo": sum(1 for x in xs if "DE56" in str(x["veredicto"])),
            "con_faltantes": sum(1 for x in xs if x["faltan"]),
            "mal_nombradas": sum(1 for x in xs if x["n_no_cumple"]),
            "sin_fecha": sum(1 for x in xs if x["dias_desde_factura"] is None),
            "mas_dias": max(
                (x["dias_desde_factura"] for x in xs if x["dias_desde_factura"] is not None),
                default=None,
            ),
        }

    por_entidad_pend: dict[str, list[dict]] = defaultdict(list)
    for x in pend:
        por_entidad_pend[x["entidad"] or "(sin entidad)"].append(x)
    pendientes = resumen_pendientes(pend) | {
        # Las que no están en ninguna carpeta de mes van aparte en el informe
        # («fuera_del_periodo»): aquí solo se dice cuántas quedaron sin radicar.
        "fuera_de_las_carpetas": sum(
            1
            for x in datos.get("fuera_del_periodo", [])
            if x.get("estado_radicacion") == ESTADO_FUERA_DE_CARPETAS
        ),
        # RF-11 (04-11-2026): las de «Con inconvenientes», a las que les falta
        # un soporte médico. Tampoco están radicadas.
        "con_inconvenientes": sum(
            1
            for x in datos["facturas"] + datos.get("fuera_del_periodo", [])
            if x.get("estado_radicacion") == ESTADO_CON_INCONVENIENTES
        ),
        "por_entidad": sorted(
            ({"nombre": k, **resumen_pendientes(v)} for k, v in por_entidad_pend.items()),
            key=lambda e: (-e["facturas"], e["nombre"]),
        ),
    }
    # La evidencia de que se subió (09-11-2026, RF-13): solo cuentas de envíos,
    # por entidad y por quién radicó. Las rutas y las facturas van en el Excel.
    ev_r = r.get("evidencia") or {}

    def sin_evidencia_por(campo: str) -> list[dict]:
        g: dict[str, Counter] = defaultdict(Counter)
        for x in datos.get("envios_sin_evidencia", []):
            g[x.get(campo) or "(sin dato)"][x["estado"]] += 1
        salida = [
            {
                "nombre": k,
                "sin_evidencia": c[ev.SIN_EVIDENCIA],
                "por_aclarar": c[ev.POR_ACLARAR],
                "solo_error": c[ev.SOLO_ERROR],
                "total": sum(c.values()),
            }
            for k, c in g.items()
        ]
        return sorted(salida, key=lambda e: (-e["total"], e["nombre"]))[:15]

    evidencia = {
        "revisada": bool(ev_r.get("revisada")),
        **{
            k: ev_r.get(k, 0)
            for k in (
                "envios_con_ok",
                "con_evidencia",
                "sin_evidencia",
                "por_aclarar",
                "solo_error",
                "con_error_adentro",
            )
        },
        "por_entidad": sin_evidencia_por("entidad"),
        "por_quien": sin_evidencia_por("quien"),
    }
    desde, hasta = r.get("periodo") or (None, None)
    return {
        "evidencia": evidencia,
        "recorrido": _recorrido(datos, filas, fuente_z),
        "periodo": [_fecha_iso(desde), _fecha_iso(hasta)],
        "fuente_glosas": (
            "las notificaciones de Z:" if fuente_z else "lo cargado en el motor (Z: no se leyó)"
        ),
        "total": _metricas(filas),
        "por_entidad": grupos("entidad"),
        "por_quien": grupos("quien"),
        "por_mes": grupos("mes", _orden_mes),
        "calidad": {"con_problema": tasas(con_problema), "en_regla": tasas(en_regla)},
        "codigos_glosa": [{"codigo": c, "facturas": n} for c, n in codigos.most_common(12)],
        "causales_devolucion": [
            {"causal": c, "facturas": n} for c, n in causales_dev.most_common(8)
        ],
        "devoluciones_con_causal_de_glosa": {
            "facturas": facturas_de_glosa,
            "codigos": [{"codigo": c, "facturas": n} for c, n in de_glosa.most_common(8)],
        },
        "pendientes": pendientes,
        "dgh_sin_carpeta": r.get("dgh_sin_carpeta", 0),
        "fuera_del_periodo": r.get("fuera_del_periodo", 0),
        "revisar_carpetas": bool(r.get("revisar_carpetas")),
    }


def _fecha_iso(valor) -> Optional[str]:
    return valor.isoformat() if hasattr(valor, "isoformat") else None


def _ruta_pantalla() -> Path:
    return carpeta_informes() / "pantalla.json"


def guardar_pantalla(datos: dict) -> None:
    """Deja en disco las cifras de la pantalla del último informe."""
    import json

    ruta = _ruta_pantalla()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    salida = para_la_pantalla(datos) | {"generado_en": datetime.now().isoformat()}
    ruta.write_text(json.dumps(salida, ensure_ascii=False, default=str), encoding="utf-8")


def leer_pantalla() -> Optional[dict]:
    """Las cifras del último informe, o None si todavía no hay ninguno."""
    import json

    try:
        return json.loads(_ruta_pantalla().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _es(numero, decimales: int = 0) -> str:
    """Un número para leer en una nota, como se escribe en Colombia:
    punto de mil y coma decimal (2.676 · 10,5)."""
    texto = f"{numero:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def _pesos(valor) -> str:
    return "$ " + _es(round(valor or 0))


def _pct(parte, todo) -> str:
    return (_es(parte / todo * 100, 1) if todo else "0") + " %"


def _orden_mes(texto: str) -> tuple:
    m = re.match(r"([A-ZÁÉÍÓÚ]+)", texto or "")
    nombre = m.group(1) if m else ""
    a = re.search(r"(\d{4})", texto or "")
    return (int(a.group(1)) if a else 9999, _MESES.index(nombre) if nombre in _MESES else 99)


#: Lo que `_excel_de_lo_radicado_para_revisar_y_la_norma` le devuelve a `escribir_excel`.
_SALIDAS_DE_EXCEL_RADICADO_5 = ()


def _excel_de_lo_radicado_para_revisar_y_la_norma(
    *,
    datos,
    filas,
    fuera,
    r,
    tabla,
    c=_NO_EXISTE,
    n=_NO_EXISTE,
    x=_NO_EXISTE,
) -> dict:
    """El Excel del informe de lo radicado en Y:, 5 de 5: lo que hay que revisar y la norma.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `escribir_excel`, con sus comentarios y en el
    mismo orden: las hojas PARA_REVISAR y NORMA_Y_FUENTES.

    Devuelve, con los mismos nombres, lo que `escribir_excel` lee después.
    """
    # Lo que no existía en `escribir_excel` tampoco existe aquí.
    if c is _NO_EXISTE:
        del c
    if n is _NO_EXISTE:
        del n
    if x is _NO_EXISTE:
        del x
    # ── PARA_REVISAR ───────────────────────────────────────────────────────
    revisar_filas = []
    for d in datos["sin_carpeta"]:
        revisar_filas.append(
            {
                "que": "Radicada en el DGH en el período, sin carpeta en Y:",
                "factura": d["factura"],
                "entidad": d["entidad"],
                "fecha": d["f_recibido"],
                "valor": d["valor"],
                "detalle": "",
            }
        )
    for x in filas:
        if x["valor"] is None:
            revisar_filas.append(
                {
                    "que": "En Y:, sin dato en el DGH",
                    "factura": x["factura"],
                    "entidad": x["entidad"],
                    "quien": x["quien"],
                    "detalle": x["carpeta"],
                }
            )
        if x["fuera_de_plazo"].startswith("REVISAR"):
            revisar_filas.append(
                {
                    "que": "Fecha de factura posterior a la radicación",
                    "factura": x["factura"],
                    "entidad": x["entidad"],
                    "quien": x["quien"],
                    "fecha": x["f_radicacion"],
                    "valor": x["valor"],
                    "detalle": f"Factura del {x['f_factura']:%d/%m/%Y}",
                }
            )
    for n in datos.get("notif_sin_carpeta", []):
        revisar_filas.append(
            {
                "que": "Notificada en Z:, sin carpeta de mes en Y:",
                "factura": n["factura"],
                "entidad": n["entidad"],
                "fecha": n["fecha"],
                "valor": (n["glosado"] or 0) + (n["ratificado"] or 0) + (n["devuelto"] or 0),
                "detalle": n["archivos"],
            }
        )
    for x in filas:
        if x.get("glosado_mayor"):
            revisar_filas.append(
                {
                    "que": "Glosado mayor que el valor de la factura",
                    "factura": x["factura"],
                    "entidad": x["entidad"],
                    "quien": x["quien"],
                    "valor": x["glosado_v"],
                    "detalle": f"Valor de la factura {_pesos(x['valor'])}. "
                    f"{x.get('archivos_notif', '')}",
                }
            )
        if x.get("glosa_repetida_notif"):
            revisar_filas.append(
                {
                    "que": "Glosa inicial repetida en otra entrega (se contó una vez)",
                    "factura": x["factura"],
                    "entidad": x["entidad"],
                    "quien": x["quien"],
                    "valor": x["glosado_v"],
                    "detalle": f"No se sumó: {x['glosa_repetida_notif']}",
                }
            )
        if x.get("otros_numeros"):
            revisar_filas.append(
                {
                    "que": "Archivos con el número de factura mal escrito (se juntaron aquí)",
                    "factura": x["factura"],
                    "entidad": x["entidad"],
                    "quien": x["quien"],
                    "valor": x["valor"],
                    "detalle": f"El nombre dice {x['otros_numeros']}; la carpeta dice "
                    f"{x['factura']}. {x['carpeta']}",
                }
            )
    for x in fuera:
        revisar_filas.append(
            {
                "que": "Fuera de las carpetas de mes",
                "factura": x["factura"],
                "entidad": x["entidad"],
                "valor": x["valor"],
                "detalle": x["carpeta"],
            }
        )
    for c in datos["ilegibles"]:
        revisar_filas.append(
            {
                "que": "Carpeta que no se pudo leer",
                "factura": c["factura"],
                "detalle": f"{c['motivo']} Se contó con los archivos del índice. {c['carpeta']}",
            }
        )
    tabla(
        "PARA_REVISAR",
        "PARA REVISAR: lo que no cruza entre Y:, el DGH y Z:, un caso por fila",
        [
            ("que", "Qué pasa", 46, ""),
            ("factura", "Factura", 15, ""),
            ("entidad", "Entidad", 32, ""),
            ("quien", "Quién radicó", 16, ""),
            ("fecha", "Fecha", 11, _FECHA),
            ("valor", "Valor", 15, _PESOS),
            ("detalle", "Detalle (carpeta o archivo)", 70, ""),
        ],
        revisar_filas,
    )

    # ── NORMA_Y_FUENTES ────────────────────────────────────────────────────
    obs = r["por_estado_nombre"].get(ESTADO_OBSERVACION, 0)
    tabla(
        "NORMA_Y_FUENTES",
        "NORMA Y FUENTES: cómo se nombra cada soporte (Res. 2284/2023, Anexo Técnico 2) "
        "y cuántos archivos hay de cada uno",
        [
            ("codigo", "Abreviatura", 13, ""),
            ("nombre", "Qué es / qué dice la norma", 100, ""),
            ("archivos", "Archivos", 11, _ENTERO),
        ],
        [
            {"codigo": k, "nombre": v, "archivos": r["por_codigo"].get(k, 0)}
            for k, v in CODIGOS_ANEXO_2.items()
        ]
        + [
            {
                "codigo": "Patrón",
                "nombre": "ABREVIATURA_NIT_FACTURA.pdf (ejemplo de la norma: HEV_999999999_A999999999.pdf). NIT del HUS: 900006037. Soportes en PDF, máximo 1 GB. Res. 2284/2023, Anexo Técnico 2.",
            },
            {
                "codigo": "Siempre",
                "nombre": "Factura (XML de la DIAN), RIPS y CUV. Lo demás, como máximo lo del Anexo 1 (Res. 1885/2024) y según el contrato (Res. 2284, art. 3): lo decide el auditor.",
            },
            {
                "codigo": "Devolución",
                "nombre": "Solo DE16, DE44, DE50 y DE56 (Res. 2284, Anexo 3). Un soporte que falta o está mal es glosa SO, no devolución.",
            },
            {
                "codigo": "Plazo",
                "nombre": "22 días hábiles desde la expedición de la factura para radicar (Res. 948/2026, art. 15).",
            },
            {
                "codigo": "Pendiente",
                "nombre": "Hoja PENDIENTES: la factura solo está en la carpeta de Facturación («1. COMPARTIDA», antes «1. DD FACTURACION»), su envío no dice «OK» y el DGH no tiene la fecha de radicación. Es RADICADA si el DGH tiene esa fecha, si está en la carpeta de una entidad o si el envío dice «OK» («ENV-231356-OK-C-DGH»). Yesid confirmó el 04-11-2026 que «OK» en el envío quiere decir radicada (RF-07).",
            },
            {
                "codigo": "Recorrido",
                "nombre": "Hoja RECORRIDO (04-11-2026, RF-01): las facturas expedidas de net22 en los meses del informe (<AAAAMM>\\FACTURAS_SALUD\\HUS…: fv = factura, ad = documento adjunto de la DIAN, ar = respuesta de la DIAN, RIPS\\ con el JSON y ResultadosDoker = el CUV; pdf\\AAAA\\MM\\DD\\HUS… con sus ZIP). La entidad sale del XML (el NIT de quien compra) y se cruza con la ficha de entidades. Lo leído de los XML se guarda en data\\net22_facturas.json para no volver a leerlo.",
            },
            {
                "codigo": "Veredicto",
                "nombre": "Antes de radicar: «LISTA PARA RADICAR» si tiene el XML, el RIPS y el CUV, los nombres cumplen el Anexo 2 y no pasaron 22 días hábiles desde la factura. Si pasaron, la entidad la puede devolver por DE56 (Res. 2284, Anexo Técnico No. 3, hoja 20). DE16, DE44 y DE50 no se pueden ver desde las carpetas.",
            },
            {
                "codigo": "Evidencia",
                "nombre": "Hojas ENVIOS_SIN_EVIDENCIA y ENVIOS_CON_ERROR (09-11-2026, RF-13). Yesid: la evidencia de que se subió son «pantallazos, pdf y imagenes». Se mira cada envío que dice «OK», con sus subcarpetas: CON EVIDENCIA si trae una captura o imagen, un certificado, un acta o constancia de radicación, un radicado, un reporte de cargue, un comprobante o un correo de la plataforma; SOLO ERROR si lo único es un archivo que dice «ERROR»; POR ACLARAR si trae algo que no dice qué es (un PDF con solo el número del envío, «Acta.pdf», «Direccion de Sanidad Policia Nacional.pdf»…); SIN EVIDENCIA si no trae nada de eso. Un soporte de la factura con otro nombre (FURIPS.pdf, HISTORIA CLINICA.pdf, FACTURA.pdf, OTROS.pdf) no es evidencia.",
            },
            {
                "codigo": "Observación",
                "nombre": f"{_es(obs)} archivos cumplen pero con la extensión .PDF en mayúscula (el ejemplo de la norma la trae en minúscula). No se listan uno por uno.",
                "archivos": obs,
            },
            {
                "codigo": "No regulado",
                "nombre": "La factura (PDF o XML), el RIPS, el CUV, el FURIPS, los comprimidos y la nomenclatura del ADRES no llevan abreviatura del Anexo 2: no se cuentan como error.",
                "archivos": r["por_estado_nombre"].get(ESTADO_NO_REGULADO, 0),
            },
        ],
    )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_EXCEL_RADICADO_5}


#: Lo que `_excel_de_lo_radicado_grupos_soportes_y_envios` le devuelve a `escribir_excel`.
_SALIDAS_DE_EXCEL_RADICADO_4 = ("x",)


def _excel_de_lo_radicado_grupos_soportes_y_envios(
    *,
    datos,
    ent_orden,
    filas,
    fuera,
    r,
    tabla,
    total,
    t=_NO_EXISTE,
    x=_NO_EXISTE,
) -> dict:
    """El Excel del informe de lo radicado en Y:, 4 de 5: los grupos, los soportes y los envíos.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `escribir_excel`, con sus comentarios y en el
    mismo orden: POR_ENTIDAD, POR_QUIEN y POR_MES; los soportes mal nombrados; y los envíos sin
    evidencia y con error.

    Devuelve, con los mismos nombres, lo que `escribir_excel` lee después.
    """
    # Lo que no existía en `escribir_excel` tampoco existe aquí.
    if t is _NO_EXISTE:
        del t
    if x is _NO_EXISTE:
        del x
    # ── POR_ENTIDAD, POR_QUIEN, POR_MES ────────────────────────────────────
    COLS_M = [
        ("facturas", "Radicadas", 10, _ENTERO),
        ("valor", "Valor radicado", 18, _PESOS),
        ("glosadas", "Glosadas", 10, _ENTERO),
        ("glosado", "Valor glosado", 17, _PESOS),
        ("pct", "% glosado del valor", 10, _PCT),
        ("ratificadas", "Ratificadas", 10, _ENTERO),
        ("ratificado", "Valor ratificado", 15, _PESOS),
        ("devueltas", "Devueltas", 10, _ENTERO),
        ("devuelto", "Valor devuelto", 16, _PESOS),
        ("tarde", "Después de 22 días", 11, _ENTERO),
        ("mal_nombrados", "Soportes mal nombrados", 12, _ENTERO),
        ("sin_obligatorios", "Sin XML/RIPS/CUV", 11, _ENTERO),
        ("sin_dgh", "Sin dato en el DGH", 11, _ENTERO),
    ]
    tabla(
        "POR_ENTIDAD",
        "POR ENTIDAD: cuántas facturas se radicaron a cada una y, de ellas, cuántas se "
        "glosaron, se ratificaron y se devolvieron",
        [("nombre", "Entidad", 58, "")] + COLS_M,
        [{"nombre": "TOTAL", "_subtotal": True, **total}]
        + [{"nombre": k, **m} for k, m in ent_orden],
        alto_enc=44,
    )

    def agrupado(clave_1, clave_2, orden_1):
        grupos = defaultdict(list)
        for x in filas:
            grupos[x[clave_1]].append(x)
        salida = []
        for k1 in sorted(grupos, key=orden_1(grupos)):
            salida.append({"a": k1, "b": "(todas)", "_subtotal": True, **_metricas(grupos[k1])})
            sub = defaultdict(list)
            for x in grupos[k1]:
                sub[x[clave_2]].append(x)
            for k2, m in sorted(
                ((k, _metricas(v)) for k, v in sub.items()), key=lambda t: -t[1]["valor"]
            ):
                salida.append({"a": k1, "b": k2, **m})
        return salida

    por_valor = lambda g: lambda k: -sum(x["valor"] or 0 for x in g[k])  # noqa: E731
    tabla(
        "POR_QUIEN",
        "POR QUIÉN RADICÓ: el subtotal de cada persona («(todas)») y debajo sus entidades",
        [("a", "Quién radicó (carpeta)", 30, ""), ("b", "Entidad", 56, "")] + COLS_M,
        agrupado("quien", "entidad", por_valor),
        alto_enc=44,
    )
    tabla(
        "POR_MES",
        "POR MES: el subtotal de cada mes de radicación («(todas)») y debajo sus entidades · "
        "los meses recientes todavía no han recibido toda su glosa",
        [("a", "Mes de la carpeta", 24, ""), ("b", "Entidad", 56, "")] + COLS_M,
        agrupado("mes", "entidad", lambda g: _orden_mes),
        alto_enc=44,
    )

    # ── SOPORTES_MAL_NOMBRADOS ─────────────────────────────────────────────
    de_quien = {x["factura"]: x for x in filas + fuera}
    malos = []
    for t in datos["tipificacion"]:
        if t["estado"] != ESTADO_NO_CUMPLE:
            continue
        x = de_quien.get(t["factura"], {})
        malos.append(
            {
                "factura": t["factura"],
                "entidad": x.get("entidad", ""),
                "quien": x.get("quien", ""),
                "mes": x.get("mes", ""),
                "archivo": t["archivo"],
                "motivo": _motivo_corto(t),
                "carpeta": t["carpeta"],
            }
        )
    malos.sort(key=lambda m: (m["quien"], m["entidad"], m["factura"]))
    tabla(
        "SOPORTES_MAL_NOMBRADOS",
        f"SOPORTES MAL NOMBRADOS: {_es(len(malos))} archivos de "
        f"{_es(len({m['factura'] for m in malos}))} facturas no cumplen la Res. 2284/2023, "
        "Anexo Técnico 2 · ordenados por quién radicó",
        [
            ("quien", "Quién radicó", 26, ""),
            ("entidad", "Entidad", 32, ""),
            ("mes", "Mes", 17, ""),
            ("factura", "Factura", 13, ""),
            ("archivo", "Archivo", 44, ""),
            ("motivo", "Qué tiene", 30, ""),
            ("carpeta", "Carpeta", 70, ""),
        ],
        malos,
    )

    # ── ENVIOS_SIN_EVIDENCIA y ENVIOS_CON_ERROR (09-11-2026, RF-13) ────────
    # Un renglón por envío que dice «OK». La regla está en NORMA_Y_FUENTES y
    # en app/services/evidencia_radicacion.py.
    columnas_envio = [
        ("mes", "Mes", 17, ""),
        ("entidad", "Entidad", 34, ""),
        ("quien", "Quién radicó", 22, ""),
        ("envio", "Envío", 22, ""),
        ("estado", "Cómo está", 15, ""),
        ("archivo", "El archivo que decide", 40, ""),
        ("dudosos", "Lo que hay por aclarar", 40, ""),
        ("errores", "Pantallazos de ERROR", 40, ""),
        ("facturas", "Facturas", 9, _ENTERO),
        ("valor", "Valor (DGH)", 15, _PESOS_0),
        ("soportes_sin_norma", "Soportes sin el nombre de la norma", 11, _ENTERO_0),
        ("lista_facturas", "Cuáles facturas", 50, ""),
        ("carpeta", "Carpeta", 70, ""),
    ]
    sin_ev = datos.get("envios_sin_evidencia", [])
    revisada = (r.get("evidencia") or {}).get("revisada", True)
    tabla(
        "ENVIOS_SIN_EVIDENCIA",
        (
            f"ENVÍOS CON «OK» SIN EVIDENCIA CLARA: {_es(len(sin_ev))} de "
            f"{_es((r.get('evidencia') or {}).get('envios_con_ok', 0))} · sin nada, por aclarar o "
            "solo con un pantallazo de ERROR · la evidencia es un pantallazo, un certificado, un "
            "acta o un correo de la plataforma"
        )
        if revisada
        else "ENVÍOS SIN EVIDENCIA: no se revisaron las carpetas en este informe",
        columnas_envio,
        sin_ev,
    )
    con_err = datos.get("envios_con_error", [])
    tabla(
        "ENVIOS_CON_ERROR",
        f"ENVÍOS CON «OK» Y UN PANTALLAZO DE ERROR: {_es(len(con_err))} · puede que esa carga "
        "haya fallado aunque la carpeta diga «OK»; si también trae evidencia, se subió después "
        "del error",
        columnas_envio,
        con_err,
    )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_EXCEL_RADICADO_4}


#: Lo que `_excel_de_lo_radicado_radicadas_y_glosadas` le devuelve a `escribir_excel`.
_SALIDAS_DE_EXCEL_RADICADO_3 = ("x",)


def _excel_de_lo_radicado_radicadas_y_glosadas(
    *,
    datos,
    filas,
    fuente_txt,
    fuente_z,
    n_rad,
    tabla,
    total,
) -> dict:
    """El Excel del informe de lo radicado en Y:, 3 de 5: lo radicado, lo pendiente y lo glosado.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `escribir_excel`, con sus comentarios y en el
    mismo orden: las hojas RADICADAS, PENDIENTES y RECORRIDO, y las glosadas, ratificadas y
    devueltas.

    Devuelve, con los mismos nombres, lo que `escribir_excel` lee después.
    """
    # ── RADICADAS ──────────────────────────────────────────────────────────
    visibles = [
        ("factura", "Factura", 13, ""),
        ("mes", "Mes", 17, ""),
        ("entidad", "Entidad", 34, ""),
        ("quien", "Quién radicó", 26, ""),
        ("envios", "Envío", 10, ""),
        ("evidencia", "Evidencia de que se subió", 16, ""),
        ("valor", "Valor (DGH)", 15, _PESOS),
        ("f_factura", "Fecha factura", 11, _FECHA),
        ("f_radicacion", "Fecha radicación", 11, _FECHA),
        ("dias_habiles", "Días hábiles", 8, _ENTERO),
        ("fuera_de_plazo", "¿Después de 22 días?", 10, ""),
        ("codigos", "Soportes enviados", 26, ""),
        ("n_no_cumple", "Nombres que no cumplen", 10, _ENTERO_0),
        ("faltan", "No se encontró (XML/RIPS/CUV)", 26, ""),
        ("glosado_v", "Glosado", 14, _PESOS_0),
        ("ratificado_v", "Ratificado", 13, _PESOS_0),
        ("devuelto_v", "Devuelto", 13, _PESOS_0),
        ("causal_v", "Causal de la devolución", 22, ""),
        ("devolucion_fuera_2284", "¿Causal fuera de la Res. 2284?", 12, ""),
        ("fecha_notif", "Primera notificación", 11, _FECHA),
    ]
    detalle = [
        ("obligatorios_nota", "Dónde está lo demás (XML/RIPS/CUV)", 34, ""),
        ("entidad_carpeta", "Entidad según la carpeta", 26, ""),
        ("envio_dgh", "Envío en el DGH", 11, ""),
        ("envio_coincide", "¿Coincide el envío?", 9, ""),
        ("estado_dgh", "Estado en el DGH", 14, ""),
        ("veces", "N.º de envíos", 7, _ENTERO),
        ("n_archivos", "Archivos", 7, _ENTERO),
        ("n_observacion", "Con observación", 8, _ENTERO_0),
        ("otros_numeros", "Número mal escrito en algún archivo", 14, ""),
        ("glosado_mayor", "¿Glosado mayor que la factura?", 10, ""),
        ("glosa_repetida_notif", "Glosa repetida en otra entrega (no se sumó)", 26, ""),
        ("dias_rad_notif", "Días hábiles radicación → notificación", 10, _ENTERO),
        ("notif_antes_de_radicacion", "¿Notificada antes de la radicación vigente?", 10, ""),
        ("rondas_ratificada_notif", "Rondas de ratificación", 8, _ENTERO_0),
        ("referencia_dev_notif", "Referencia de la devolución", 22, ""),
        ("archivos_notif", "Archivo de la notificación", 30, ""),
        ("glosado", "Glosado (motor)", 13, _PESOS_0),
        ("ratificado", "Ratificado (motor)", 13, _PESOS_0),
        ("aceptado", "Aceptado (motor)", 13, _PESOS_0),
        ("glosado_adres", "Glosado ADRES (motor)", 13, _PESOS_0),
        ("codigos_glosa", "Códigos de glosa (motor)", 18, ""),
        ("valor_devuelto", "Devuelto (motor)", 13, _PESOS_0),
        ("meses", "Todas las carpetas de mes", 24, ""),
        ("evidencia_archivo", "Archivo de la evidencia", 40, ""),
        ("envio_carpeta", "Carpeta del envío", 24, ""),
        ("carpeta", "Carpeta", 70, ""),
    ]
    tabla(
        "RADICADAS",
        f"RADICADAS: {_es(n_rad)} facturas por {_pesos(total['valor'])} · una fila por factura · "
        "el detalle técnico se abre con el «+» de arriba de las columnas",
        visibles + detalle,
        filas,
        ocultas_desde=len(visibles),
        destacar=[11],  # «¿Después de 22 días?» (la 11 desde que va la evidencia)
    )

    # ── PENDIENTES: lo que está para radicar y si está listo (04-11-2026) ──
    # Yesid: «ver lo que están pendientes como se tipificaron como esta». Una
    # fila por factura PENDIENTE (`estado_de_radicacion`), con el veredicto de
    # `veredicto_antes_de_radicar`, ordenadas por entidad y de la más vieja a la
    # más nueva. La regla de «pendiente» está en la hoja NORMA_Y_FUENTES.
    pend = sorted(
        (x for x in filas if x.get("estado_radicacion") == ESTADO_PENDIENTE),
        key=lambda x: (x["entidad"], -(x["dias_desde_factura"] or 0), x["factura"]),
    )
    listas = sum(1 for x in pend if str(x["veredicto"]).startswith(LISTA_PARA_RADICAR))
    tabla(
        "PENDIENTES",
        f"PENDIENTES DE RADICAR: {_es(len(pend))} facturas en la carpeta de Facturación, "
        f"sin «OK» en el envío ni fecha de radicación en el DGH · {_es(listas)} listas para "
        "radicar",
        [
            ("factura", "Factura", 13, ""),
            ("entidad", "Entidad", 34, ""),
            ("veredicto", "Veredicto antes de radicar", 60, ""),
            ("dias_desde_factura", "Días hábiles desde la factura", 11, _ENTERO_0),
            ("f_factura", "Fecha de la factura (DGH)", 11, _FECHA),
            ("f_expedicion", "Fecha de expedición (XML)", 11, _FECHA),
            ("valor", "Valor de la factura", 15, _PESOS),
            ("faltan", "Le falta", 18, ""),
            ("n_no_cumple", "Nombres que no cumplen", 10, _ENTERO_0),
            ("codigos", "Soportes del Anexo 2 que tiene", 24, ""),
            ("envios", "Envío", 12, ""),
            ("mes", "Mes de la carpeta", 17, ""),
            ("por_que_estado", "Por qué está pendiente", 40, ""),
            ("carpeta", "Carpeta", 70, ""),
        ],
        pend,
    )

    # ── RECORRIDO: cada factura expedida y en qué paso va (04-11-2026) ─────
    # Yesid (RF-01): «unifica el recorrido completo de la factura (expedida, en
    # Y:, radicada, glosada/devuelta/ratificada)». Una fila por factura de
    # net22 de los meses del informe; solo si net22 se leyó.
    recorrido = _filas_del_recorrido(datos, filas, fuente_z)
    if recorrido:
        llegaron = sum(1 for x in recorrido if x["en_y"] == "SÍ")
        tabla(
            "RECORRIDO",
            f"RECORRIDO: {_es(len(recorrido))} facturas expedidas (net22) · "
            f"{_es(llegaron)} llegaron a Y: · "
            f"{_es(len(recorrido) - llegaron)} no tienen carpeta en Y:",
            [
                ("factura", "Factura", 13, ""),
                ("entidad_recorrido", "Entidad (por NIT, de la ficha)", 34, ""),
                ("nit_comprador", "NIT de la entidad (XML)", 12, ""),
                ("mes_expedicion", "Mes (net22)", 9, ""),
                ("f_expedicion", "Fecha de expedición (XML)", 11, _FECHA),
                ("valor_xml", "Valor (XML)", 15, _PESOS),
                ("falta_en_net22", "Le falta en net22", 30, ""),
                ("en_y", "¿Llegó a Y:?", 8, ""),
                ("estado_recorrido", "Estado", 24, ""),
                ("f_radicacion", "Fecha de radicación (DGH)", 11, _FECHA),
                ("glosado_v", "Glosa inicial", 15, _PESOS_0),
                ("ratificado_v", "Ratificado", 15, _PESOS_0),
                ("devuelto_v", "Devuelto", 15, _PESOS_0),
                ("veredicto", "Veredicto", 50, ""),
                ("carpeta", "Carpeta", 70, ""),
            ],
            sorted(recorrido, key=lambda x: (x["entidad_recorrido"], x["factura"])),
        )

    # ── GLOSADAS, RATIFICADAS, DEVUELTAS: cuáles son ───────────────────────
    def de_mayor_a_menor(xs, campo):
        return sorted(xs, key=lambda x: (x["entidad"], -(x[campo] or 0), x["factura"]))

    glosadas = [
        x | {"pct_v": (x["glosado_v"] / x["valor"]) if x["valor"] else None}
        for x in filas
        if x["glosado_v"]
    ]
    tabla(
        "GLOSADAS",
        f"GLOSADAS: {_es(len(glosadas))} de las {_es(n_rad)} facturas radicadas "
        f"({_pct(len(glosadas), n_rad)}) · glosado {_pesos(total['glosado'])} sobre "
        f"{_pesos(total['valor_glosadas'])} que valen esas facturas · según {fuente_txt}",
        [
            ("factura", "Factura", 13, ""),
            ("entidad", "Entidad", 34, ""),
            ("quien", "Quién radicó", 26, ""),
            ("mes", "Mes", 17, ""),
            ("f_radicacion", "Fecha radicación", 11, _FECHA),
            ("valor", "Valor de la factura", 15, _PESOS),
            ("glosado_v", "Glosado", 15, _PESOS),
            ("pct_v", "% del valor", 9, _PCT),
            ("ratificado_v", "Ratificado después", 14, _PESOS_0),
            ("fecha_notif", "Primera notificación", 11, _FECHA),
            ("dias_rad_notif", "Días hábiles radicación → notificación", 11, _ENTERO),
            ("glosado_mayor", "¿Glosado mayor que la factura?", 11, ""),
            ("glosa_repetida_notif", "Glosa repetida en otra entrega (no se sumó)", 30, ""),
            ("archivos_notif", "Archivo de la notificación", 40, ""),
        ],
        de_mayor_a_menor(glosadas, "glosado_v"),
        destacar=[12],
    )
    ratificadas = [x for x in filas if x["ratificado_v"]]
    tabla(
        "RATIFICADAS",
        f"RATIFICADAS: {_es(len(ratificadas))} de las {_es(n_rad)} facturas radicadas "
        f"({_pct(len(ratificadas), n_rad)}) · ratificado {_pesos(total['ratificado'])} · "
        "de cada una vale la ronda más reciente",
        [
            ("factura", "Factura", 13, ""),
            ("entidad", "Entidad", 34, ""),
            ("quien", "Quién radicó", 26, ""),
            ("mes", "Mes", 17, ""),
            ("valor", "Valor de la factura", 15, _PESOS),
            ("glosado_v", "Glosa inicial", 15, _PESOS_0),
            ("ratificado_v", "Ratificado", 15, _PESOS),
            ("rondas_ratificada_notif", "Veces ratificada", 9, _ENTERO_0),
            ("fecha_notif", "Primera notificación", 11, _FECHA),
            ("archivos_notif", "Archivo de la notificación", 40, ""),
        ],
        de_mayor_a_menor(ratificadas, "ratificado_v"),
    )
    devueltas = [x for x in filas if x["devuelta_v"]]
    tabla(
        "DEVUELTAS",
        f"DEVUELTAS: {_es(len(devueltas))} de las {_es(n_rad)} facturas radicadas "
        f"({_pct(len(devueltas), n_rad)}) · valor devuelto {_pesos(total['devuelto'])}",
        [
            ("factura", "Factura", 13, ""),
            ("entidad", "Entidad", 34, ""),
            ("quien", "Quién radicó", 26, ""),
            ("mes", "Mes", 17, ""),
            ("f_radicacion", "Fecha radicación", 11, _FECHA),
            ("valor", "Valor de la factura", 15, _PESOS),
            ("devuelto_v", "Devuelto", 15, _PESOS_0),
            ("causal_v", "Causal de la devolución", 26, ""),
            ("devolucion_fuera_2284", "¿Causal fuera de la Res. 2284?", 12, ""),
            ("referencia_dev_notif", "Referencia", 26, ""),
            ("fecha_notif", "Primera notificación", 11, _FECHA),
            ("archivos_notif", "Archivo de la notificación", 40, ""),
        ],
        de_mayor_a_menor(devueltas, "devuelto_v"),
        destacar=[9],
    )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_EXCEL_RADICADO_3}


#: Lo que `_excel_de_lo_radicado_el_resumen_por_entidad` le devuelve a `escribir_excel`.
_SALIDAS_DE_EXCEL_RADICADO_2 = (
    "ent_orden",
    "n",
    "t",
    "x",
)


def _excel_de_lo_radicado_el_resumen_por_entidad(
    *,
    Font,
    al_enc,
    blanco,
    celda,
    f_enc,
    f_seccion,
    fila_r,
    filas,
    fuente_z,
    gris,
    p_enc,
    r,
    total,
    ws,
    etiqueta=_NO_EXISTE,
    n=_NO_EXISTE,
    x=_NO_EXISTE,
) -> dict:
    """El Excel del informe de lo radicado en Y:, 2 de 5: la hoja RESUMEN, segunda mitad.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `escribir_excel`, con sus comentarios y en el
    mismo orden: los cuadros por entidad y por quién radicó, lo que hay que revisar de las
    notificaciones y de dónde sale cada número.

    Devuelve, con los mismos nombres, lo que `escribir_excel` lee después.
    """
    # Lo que no existía en `escribir_excel` tampoco existe aquí.
    if etiqueta is _NO_EXISTE:
        del etiqueta
    if n is _NO_EXISTE:
        del n
    if x is _NO_EXISTE:
        del x

    def mini(titulo, grupos, col, hoja):
        blanco()
        ws.append(
            [celda(ws, titulo, font=f_seccion), celda(ws, None)]
            + [celda(ws, None)] * 6
            + [celda(ws, "Ver todo →", ir_a=hoja)]
        )
        ws.append(
            [
                celda(ws, t, font=f_enc, fill=p_enc, align=al_enc)
                for t in (
                    col,
                    "Radicadas",
                    "Valor radicado",
                    "Glosadas",
                    "Valor glosado",
                    "Ratificadas",
                    "Valor ratificado",
                    "Devueltas",
                    "Valor devuelto",
                )
            ]
        )
        for nombre, m in grupos:
            ws.append(
                [
                    celda(ws, nombre),
                    celda(ws, m["facturas"], _ENTERO),
                    celda(ws, m["valor"], _PESOS),
                    celda(ws, m["glosadas"], _ENTERO),
                    celda(ws, m["glosado"], _PESOS),
                    celda(ws, m["ratificadas"], _ENTERO),
                    celda(ws, m["ratificado"], _PESOS),
                    celda(ws, m["devueltas"], _ENTERO),
                    celda(ws, m["devuelto"], _PESOS),
                ]
            )

    por_ent = defaultdict(list)
    por_quien = defaultdict(list)
    for x in filas:
        por_ent[x["entidad"]].append(x)
        por_quien[x["quien"]].append(x)
    ent_orden = sorted(
        ((k, _metricas(v)) for k, v in por_ent.items()), key=lambda t: -t[1]["valor"]
    )
    mini(
        f"POR ENTIDAD (las 10 de mayor valor de {len(ent_orden)})",
        ent_orden[:10],
        "Entidad",
        "POR_ENTIDAD",
    )
    quien_orden = sorted(
        ((k, _metricas(v)) for k, v in por_quien.items()), key=lambda t: -t[1]["valor"]
    )
    mini("POR QUIÉN RADICÓ (según la carpeta)", quien_orden, "Quién radicó", "POR_QUIEN")

    blanco()
    ws.append(
        [celda(ws, "PARA REVISAR", font=f_seccion), celda(ws, None)]
        + [celda(ws, None)] * 3
        + [celda(ws, "Ver cuáles →", ir_a="PARA_REVISAR")]
    )
    nt = r["notificaciones"]
    revisar = [
        ("Radicadas en el DGH en el período, sin carpeta en Y:", r["dgh_sin_carpeta"]),
        ("En Y:, sin dato en el DGH (sin valor)", total["sin_dgh"]),
        ("Sin XML, RIPS o CUV guardado en Y:", total["sin_obligatorios"]),
        (
            "   de ellas, solo el XML (el RIPS y la validación del Ministerio sí están)",
            r.get("solo_falta_xml", 0),
        ),
        ("   de ellas, con un comprimido que no se pudo abrir", r.get("zip_sin_abrir", 0)),
        (
            "Con el RIPS en TXT del formato viejo, en la carpeta del envío (sin CUV)",
            r.get("rips_txt_del_envio", 0),
        ),
        (
            "Con el XML, el RIPS o el CUV dentro de un .zip (no cuentan como faltantes)",
            r.get("dentro_del_zip", 0),
        ),
        ("Notificadas en Z:, sin carpeta de mes en Y:", r.get("notif_sin_carpeta", 0)),
        ("Fuera de las carpetas de mes (no se suman arriba)", r.get("fuera_del_periodo", 0)),
        (
            "Fecha de factura posterior a la radicación",
            sum(1 for x in filas if x["fuera_de_plazo"].startswith("REVISAR")),
        ),
        ("Archivos con el número de factura mal escrito", r.get("numeros_mal_escritos", 0)),
        ("Glosado mayor que el valor de la factura", r.get("glosado_mayor", 0)),
        (
            "Glosa inicial repetida en otra entrega (se contó una vez)",
            r.get("glosas_repetidas", 0),
        ),
        ("Carpetas que no se pudieron leer", r["carpetas_ilegibles"]),
    ]
    if fuente_z:
        revisar += [
            (
                "Hojas de notificación que no se pudieron leer",
                len(nt.get("hojas_sin_encabezado", [])),
            ),
            ("Archivos de notificación que no se pudieron abrir", len(nt.get("ilegibles", []))),
        ]
    for etiqueta, n in revisar:
        if n:
            ws.append([celda(ws, etiqueta), celda(ws, n, _ENTERO)])

    blanco()
    fila_r("DE DÓNDE SALE CADA NÚMERO", font=Font(bold=True, color=_GRIS))
    ix, dg, gl = r["indice"], r["dgh"], r["glosas"]
    construido = ix.get("construido_en_epoch")
    for texto in (
        f"Facturas, mes, entidad y quién: las carpetas de {ix.get('raiz')} (índice del motor"
        + (
            f", recorrido del {datetime.fromtimestamp(construido):%d/%m/%Y %H:%M})."
            if construido
            else ")."
        ),
        f"Valor y fechas: fuente DGH «Radicación de Cuentas» ({_es(dg.get('filas', 0))} facturas"
        + (
            f", cargada el {dg['ultima_carga']:%d/%m/%Y})."
            if dg.get("ultima_carga")
            else "; nunca se ha cargado)."
        ),
        (
            f"Glosas y devoluciones: {nt.get('archivos', 0)} Excel de notificaciones de Z: "
            f"({_es(nt.get('renglones', 0))} documentos del DGH, cada uno una vez)."
            if fuente_z
            else f"Glosas y devoluciones: lo cargado en el motor ({_es(gl.get('filas', 0))} renglones). "
            f"Z: no se leyó: {nt.get('motivo', '')}"
        ),
        "Quién radicó: la carpeta entre la entidad y el envío. La carpeta compartida de Facturación no dice persona.",
        "Mes: el de la carpeta (el mes en que se radicó). Septiembre sale «(sin año)» porque su carpeta no lo trae. Lo que está fuera de las carpetas de mes no se suma.",
    ):
        fila_r(texto, font=gris)
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_EXCEL_RADICADO_2}


#: Lo que `_excel_de_lo_radicado_el_resumen` le devuelve a `escribir_excel`.
_SALIDAS_DE_EXCEL_RADICADO_1 = (
    "blanco",
    "fila_r",
    "n_rad",
    "ws",
    "etiqueta",
    "n",
    "t",
)


def _excel_de_lo_radicado_el_resumen(
    *,
    Font,
    al_enc,
    celda,
    f_enc,
    f_seccion,
    fuente_txt,
    gris,
    p_enc,
    para_imprimir,
    r,
    total,
    wb,
    ancho=_NO_EXISTE,
    letra=_NO_EXISTE,
    n=_NO_EXISTE,
    ws=_NO_EXISTE,
) -> dict:
    """El Excel del informe de lo radicado en Y:, 1 de 5: la hoja RESUMEN, primera mitad.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `escribir_excel`, con sus comentarios y en el
    mismo orden: lo radicado y qué pasó con ello, la evidencia de que se subió y las otras
    cifras.

    Devuelve, con los mismos nombres, lo que `escribir_excel` lee después.
    """
    # Lo que no existía en `escribir_excel` tampoco existe aquí.
    if ancho is _NO_EXISTE:
        del ancho
    if letra is _NO_EXISTE:
        del letra
    if n is _NO_EXISTE:
        del n
    if ws is _NO_EXISTE:
        del ws
    # ── RESUMEN ────────────────────────────────────────────────────────────
    #
    # 08-10-2026, Yesid, con el diseño limpio en la mano: «no me dice se
    # radicaron 10.000 facturas y de estas se glosaron 5000 que son tales y
    # se ratifican 200 que son tales, que es lo que yo realmente necesito».
    # Por eso el RESUMEN arranca con ese recorrido, y cada paso lleva a la
    # hoja con la lista de cuáles son.
    ws = wb.create_sheet("RESUMEN")
    ws.sheet_properties.tabColor = _AZUL
    para_imprimir(ws, None)
    for letra, ancho in zip("ABCDEFGHI", (48, 12, 19, 12, 22, 13, 17, 11, 17)):
        ws.column_dimensions[letra].width = ancho

    def fila_r(*valores, fmts=(), font=None, fill=None):
        ws.append(
            [
                celda(ws, v, fmts[i] if i < len(fmts) else None, font, fill)
                for i, v in enumerate(valores)
            ]
        )

    def blanco():
        ws.append([])

    desde, hasta = r["periodo"]
    periodo = f"{desde:%d/%m/%Y} a {hasta:%d/%m/%Y}" if desde else "—"
    fila_r(
        "Lo radicado en el servidor de radicación (Y:)", font=Font(bold=True, size=16, color=_AZUL)
    )
    fila_r(
        f"Carpetas de mes del {periodo} · glosas según {fuente_txt} · "
        f"generado el {datetime.now():%d/%m/%Y %H:%M}",
        font=gris,
    )
    blanco()
    fila_r("LO RADICADO Y QUÉ PASÓ CON ELLO", font=f_seccion)
    ws.append(
        [
            celda(ws, t, font=f_enc, fill=p_enc, align=al_enc)
            for t in (
                "",
                "Facturas",
                "Valor de esas facturas",
                "% de las radicadas",
                "Cuánto se glosó, ratificó o devolvió",
                "",
            )
        ]
    )
    n_rad = total["facturas"]
    grande = Font(bold=True, size=13)
    for etiqueta, n, valor, cuanto, hoja in (
        ("Radicadas", n_rad, total["valor"], None, "RADICADAS"),
        (
            "   de ellas, glosadas (glosa inicial)",
            total["glosadas"],
            total["valor_glosadas"],
            total["glosado"],
            "GLOSADAS",
        ),
        (
            "   de ellas, ratificadas",
            total["ratificadas"],
            total["valor_ratificadas"],
            total["ratificado"],
            "RATIFICADAS",
        ),
        (
            "   de ellas, devueltas",
            total["devueltas"],
            total["valor_devueltas"],
            total["devuelto"],
            "DEVUELTAS",
        ),
    ):
        ws.append(
            [
                celda(ws, etiqueta, font=Font(bold=True)),
                celda(ws, n, _ENTERO, grande),
                celda(ws, valor, _PESOS),
                celda(ws, (n / n_rad) if n_rad else None, _PCT),
                celda(ws, cuanto, _PESOS, grande),
                celda(ws, "Ver cuáles →", ir_a=hoja),
            ]
        )
    for nota in (
        f"Glosado: la glosa inicial notificada, antes de responder; es el "
        f"{_pct(total['glosado'], total['valor'])} del valor radicado. "
        "Lo ratificado y lo devuelto van aparte: no se suman al glosado.",
        "Los meses más recientes todavía no han recibido toda su glosa: el porcentaje "
        "de cada mes está en POR_MES.",
    ):
        fila_r(nota, font=gris)

    # 09-11-2026 (RF-13). Yesid: «me diga si ya todo esta radicado si todo tiene
    # su soporte de que se subio a la plataforma». Cuenta envíos, no facturas:
    # la evidencia va una vez por envío.
    blanco()
    ev_r = r.get("evidencia") or {}
    fila_r("LA EVIDENCIA DE QUE SE SUBIÓ (envíos que dicen «OK»)", font=f_seccion)
    if not ev_r.get("revisada", True):
        fila_r("No se revisaron las carpetas en este informe: la evidencia no se buscó.", font=gris)
    else:
        ws.append(
            [
                celda(ws, t, font=f_enc, fill=p_enc, align=al_enc)
                for t in ("", "Envíos", "", "% de los envíos con «OK»", "", "")
            ]
        )
        n_ok = ev_r.get("envios_con_ok", 0)
        for etiqueta, n, hoja in (
            (
                "Con evidencia (pantallazo, certificado, acta, correo)",
                ev_r.get("con_evidencia", 0),
                None,
            ),
            ("Sin nada", ev_r.get("sin_evidencia", 0), "ENVIOS_SIN_EVIDENCIA"),
            (
                "Por aclarar: traen un archivo que no dice qué es",
                ev_r.get("por_aclarar", 0),
                "ENVIOS_SIN_EVIDENCIA",
            ),
            ("Solo con un pantallazo de ERROR", ev_r.get("solo_error", 0), "ENVIOS_SIN_EVIDENCIA"),
            (
                "Con algún pantallazo de ERROR adentro",
                ev_r.get("con_error_adentro", 0),
                "ENVIOS_CON_ERROR",
            ),
        ):
            ws.append(
                [
                    celda(ws, etiqueta, font=Font(bold=True)),
                    celda(ws, n, _ENTERO, grande),
                    celda(ws, None),
                    celda(ws, (n / n_ok) if n_ok else None, _PCT),
                    celda(ws, None),
                    celda(ws, "Ver cuáles →", ir_a=hoja) if hoja and n else celda(ws, None),
                ]
            )
        fila_r(
            "La evidencia es lo que dijo Yesid el 09-11-2026: «pantallazos, pdf y imagenes». "
            "Un soporte de la factura con otro nombre (FURIPS.pdf, HISTORIA CLINICA.pdf) no es "
            "evidencia. Lo que no dice qué es queda «por aclarar».",
            font=gris,
        )

    blanco()
    fila_r("OTRAS CIFRAS", font=f_seccion)
    for etiqueta, valor, nota, hoja in (
        (
            "Radicadas después de 22 días hábiles",
            total["tarde"],
            "Res. 948/2026, art. 15 (causal DE56). Columna «¿Después de 22 días?» en RADICADAS.",
            None,
        ),
        (
            "Facturas con soportes mal nombrados",
            total["mal_nombrados"],
            "Res. 2284/2023, Anexo Técnico 2.",
            "SOPORTES_MAL_NOMBRADOS",
        ),
    ):
        ws.append(
            [
                celda(ws, etiqueta),
                celda(ws, valor, _ENTERO, Font(bold=True)),
                celda(ws, nota, font=gris),
            ]
            + (
                [celda(ws, None), celda(ws, None), celda(ws, "Ver cuáles →", ir_a=hoja)]
                if hoja
                else []
            )
        )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_EXCEL_RADICADO_1}


def escribir_excel(datos: dict, ruta: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.formatting.rule import CellIsRule, FormulaRule
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.hyperlink import Hyperlink

    r = datos["resumen"]
    fuente_z = bool(r["notificaciones"].get("leida"))
    fuente_txt = (
        "las notificaciones de Z:" if fuente_z else "lo cargado en el motor (Z: no se leyó)"
    )
    filas = [x | _vista(x, fuente_z) for x in datos["facturas"]]
    fuera = [x | _vista(x, fuente_z) for x in datos.get("fuera_del_periodo", [])]
    total = _metricas(filas)

    wb = Workbook(write_only=True)
    f_enc = Font(bold=True, color=_AZUL)
    f_seccion = Font(bold=True, color=_AZUL)
    f_titulo = Font(bold=True, size=12, color=_AZUL)
    f_link = Font(color="1D4ED8", underline="single")
    gris = Font(color=_GRIS, size=9)
    p_enc = PatternFill("solid", fgColor=_FONDO_ENC)
    p_sub = PatternFill("solid", fgColor=_FONDO_SUB)
    al_enc = Alignment(wrap_text=True, vertical="center")

    def celda(ws, valor, fmt=None, font=None, fill=None, align=None, ir_a=None):
        c = WriteOnlyCell(ws, value=valor)
        if fmt:
            c.number_format = fmt
        if font:
            c.font = font
        if fill:
            c.fill = fill
        if align:
            c.alignment = align
        if ir_a:
            # Vínculo a otra hoja del mismo libro: un clic y se ve «cuáles».
            c.hyperlink = Hyperlink(ref="", location=f"'{ir_a}'!A1", display=str(valor))
            c.font = f_link
        return c

    def para_imprimir(ws, titulos: Optional[str] = "1:2") -> None:
        """Horizontal, a una página de ancho y con el título y el encabezado
        en cada hoja impresa: así no se corta la última columna."""
        ws.page_setup.orientation = "landscape"
        ws.page_setup.paperSize = 1  # carta
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        if titulos:
            ws.print_title_rows = titulos

    def tabla(nombre, titulo, columnas, renglones, ocultas_desde=None, alto_enc=32, destacar=None):
        """Fila 1: qué es la hoja y cuánto suma, en palabras. Fila 2: el
        encabezado, con filtro. Debajo, un renglón por caso, con bandas suaves
        y, si se pide, las columnas de detalle plegadas (se abren con el «+»)."""
        ws = wb.create_sheet(nombre)
        for i, (_k, _t, ancho, _f) in enumerate(columnas, start=1):
            ws.column_dimensions[get_column_letter(i)].width = ancho
        if ocultas_desde is not None and ocultas_desde < len(columnas):
            ws.column_dimensions.group(
                get_column_letter(ocultas_desde + 1),
                get_column_letter(len(columnas)),
                hidden=True,
                outline_level=1,
            )
        ws.freeze_panes = "B3"
        para_imprimir(ws)
        ws.row_dimensions[1].height = 22
        ws.row_dimensions[2].height = alto_enc
        ws.append([celda(ws, titulo, font=f_titulo)])
        ws.append(
            [celda(ws, t, font=f_enc, fill=p_enc, align=al_enc) for _k, t, _a, _f in columnas]
        )
        n = 0
        for x in renglones:
            n += 1
            sub = x.get("_subtotal")
            ws.append(
                [
                    celda(
                        ws,
                        x.get(k),
                        fmt or None,
                        Font(bold=True) if sub else None,
                        p_sub if sub else None,
                    )
                    for k, _t, _a, fmt in columnas
                ]
            )
        ultima = get_column_letter(len(columnas))
        if n:
            ws.auto_filter.ref = f"A2:{ultima}{n + 2}"
            ws.conditional_formatting.add(
                f"A3:{ultima}{n + 2}",
                FormulaRule(
                    formula=["MOD(ROW(),2)=0"], fill=PatternFill("solid", fgColor=_FONDO_BANDA)
                ),
            )
            for col in destacar or []:
                letra = get_column_letter(col)
                ws.conditional_formatting.add(
                    f"{letra}3:{letra}{n + 2}",
                    CellIsRule(
                        operator="equal", formula=['"SÍ"'], font=Font(color="B42318", bold=True)
                    ),
                )
        return ws

    # Fase 2b: movido tal cual a `_excel_de_lo_radicado_el_resumen`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _excel_radicado_1 = _excel_de_lo_radicado_el_resumen(
        Font=Font,
        al_enc=al_enc,
        celda=celda,
        f_enc=f_enc,
        f_seccion=f_seccion,
        fuente_txt=fuente_txt,
        gris=gris,
        p_enc=p_enc,
        para_imprimir=para_imprimir,
        r=r,
        total=total,
        wb=wb,
        ancho=locals().get("ancho", _NO_EXISTE),
        letra=locals().get("letra", _NO_EXISTE),
        n=locals().get("n", _NO_EXISTE),
        ws=locals().get("ws", _NO_EXISTE),
    )
    blanco = _excel_radicado_1["blanco"]
    fila_r = _excel_radicado_1["fila_r"]
    n_rad = _excel_radicado_1["n_rad"]
    ws = _excel_radicado_1["ws"]
    if _excel_radicado_1["etiqueta"] is not _NO_EXISTE:
        etiqueta = _excel_radicado_1["etiqueta"]
    if _excel_radicado_1["n"] is not _NO_EXISTE:
        n = _excel_radicado_1["n"]
    if _excel_radicado_1["t"] is not _NO_EXISTE:
        t = _excel_radicado_1["t"]

    # Fase 2b: movido tal cual a `_excel_de_lo_radicado_el_resumen_por_entidad`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _excel_radicado_2 = _excel_de_lo_radicado_el_resumen_por_entidad(
        Font=Font,
        al_enc=al_enc,
        blanco=blanco,
        celda=celda,
        f_enc=f_enc,
        f_seccion=f_seccion,
        fila_r=fila_r,
        filas=filas,
        fuente_z=fuente_z,
        gris=gris,
        p_enc=p_enc,
        r=r,
        total=total,
        ws=ws,
        etiqueta=locals().get("etiqueta", _NO_EXISTE),
        n=locals().get("n", _NO_EXISTE),
        x=locals().get("x", _NO_EXISTE),
    )
    ent_orden = _excel_radicado_2["ent_orden"]
    if _excel_radicado_2["n"] is not _NO_EXISTE:
        n = _excel_radicado_2["n"]
    if _excel_radicado_2["t"] is not _NO_EXISTE:
        t = _excel_radicado_2["t"]
    if _excel_radicado_2["x"] is not _NO_EXISTE:
        x = _excel_radicado_2["x"]

    # Fase 2b: movido tal cual a `_excel_de_lo_radicado_radicadas_y_glosadas`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _excel_radicado_3 = _excel_de_lo_radicado_radicadas_y_glosadas(
        datos=datos,
        filas=filas,
        fuente_txt=fuente_txt,
        fuente_z=fuente_z,
        n_rad=n_rad,
        tabla=tabla,
        total=total,
    )
    if _excel_radicado_3["x"] is not _NO_EXISTE:
        x = _excel_radicado_3["x"]

    # Fase 2b: movido tal cual a `_excel_de_lo_radicado_grupos_soportes_y_envios`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _excel_radicado_4 = _excel_de_lo_radicado_grupos_soportes_y_envios(
        datos=datos,
        ent_orden=ent_orden,
        filas=filas,
        fuera=fuera,
        r=r,
        tabla=tabla,
        total=total,
        t=locals().get("t", _NO_EXISTE),
        x=locals().get("x", _NO_EXISTE),
    )
    if _excel_radicado_4["x"] is not _NO_EXISTE:
        x = _excel_radicado_4["x"]

    # Fase 2b: movido tal cual a `_excel_de_lo_radicado_para_revisar_y_la_norma`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _excel_radicado_5 = _excel_de_lo_radicado_para_revisar_y_la_norma(
        datos=datos,
        filas=filas,
        fuera=fuera,
        r=r,
        tabla=tabla,
        c=locals().get("c", _NO_EXISTE),
        n=locals().get("n", _NO_EXISTE),
        x=locals().get("x", _NO_EXISTE),
    )

    ruta.parent.mkdir(parents=True, exist_ok=True)
    # El temporal NO puede llamarse INFORME_RADICACION_Y_*.xlsx: la pantalla
    # lo mostraría como «el último Excel» y se podría bajar a medias.
    tmp = ruta.with_name("~" + ruta.name + ".part")
    try:
        wb.save(tmp)
        os.replace(tmp, ruta)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:  # adorno: borrar el temporal es limpieza; el informe ya quedó guardado
                pass


# ── El trabajo en segundo plano ─────────────────────────────────────────────
#
# Armar el informe tarda minutos (hay que listar miles de carpetas por la red),
# más de lo que Cloudflare deja abierta una petición. Por eso se arranca, se
# pregunta cómo va y se descarga al final. Mandamiento 6: la pantalla dice por
# dónde va. Si el motor se reinicia a mitad (autodespliegue), el último Excel
# terminado sigue en disco y se puede volver a pedir.

_LOCK = threading.Lock()
_ESTADO: dict = {
    "estado": "LIBRE",
    "avance": "",
    "inicio": None,
    "fin": None,
    "error": None,
    "pedido_por": None,
    "resumen": None,
}


def carpeta_informes() -> Path:
    return Path(__file__).resolve().parents[2] / "data" / "informes_radicacion_y"


def _ruta_estado() -> Path:
    return carpeta_informes() / "estado.json"


def _guardar_estado() -> None:
    """Se guarda en disco quién pidió el informe y cómo va: si el motor se
    reinicia a mitad (autodespliegue), la pantalla puede decir que se cortó
    en vez de mostrar el Excel anterior como si nada (revisión del 08-10)."""
    try:
        import json

        ruta = _ruta_estado()
        ruta.parent.mkdir(parents=True, exist_ok=True)
        datos = {k: _ESTADO.get(k) for k in ("estado", "inicio", "fin", "pedido_por", "error")}
        ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    except OSError as e:
        # Antes se callaba (28-11-2026): el estado sigue en memoria, pero si el motor se
        # reinicia, la pantalla no sabría que el informe estaba corriendo o en qué terminó.
        logger.warning(f"[INFORME-Y] No pude guardar en disco cómo va el informe: {e}")


def _estado_de_antes() -> None:
    """Al arrancar: si el disco dice que quedó uno a mitad, se avisa."""
    try:
        import json

        datos = json.loads(_ruta_estado().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if datos.get("estado") == "GENERANDO":
        _ESTADO.update(
            estado="INTERRUMPIDO",
            inicio=datos.get("inicio"),
            pedido_por=datos.get("pedido_por"),
            error=(
                "El motor se reinició mientras se armaba el informe que pidió "
                f"{datos.get('pedido_por') or '?'} ({datos.get('inicio') or '?'}). "
                "Vuelva a generarlo."
            ),
        )


def _informes_por_fecha() -> list[tuple[float, Path]]:
    """Los Excel terminados, del más viejo al más nuevo. Un archivo que se
    borra mientras tanto (otro informe limpiando) se salta, no revienta."""
    carpeta = carpeta_informes()
    if not carpeta.is_dir():
        return []
    salida = []
    for p in carpeta.glob("INFORME_RADICACION_Y_*.xlsx"):
        try:
            salida.append((p.stat().st_mtime, p))
        except OSError:  # adorno: un informe que no se deja mirar se salta de la lista
            continue
    return sorted(salida)


def ultimo_archivo() -> Optional[Path]:
    archivos = _informes_por_fecha()
    return archivos[-1][1] if archivos else None


def _resumen_para_pantalla(r: dict) -> dict:
    return {
        k: r[k]
        for k in (
            "facturas",
            "valor_radicado",
            "sin_dgh",
            "con_glosa",
            "glosado",
            "ratificado",
            "aceptado",
            "glosado_adres",
            "devueltas",
            "valor_devuelto",
            "fuera_de_plazo",
            "con_nombres_malos",
            "con_faltantes",
            "archivos_revisados",
            "carpetas_ilegibles",
            "dgh_sin_carpeta",
            "con_glosa_notif",
            "glosadas",
            "ratificadas",
            "glosadas_notif",
            "ratificadas_notif",
            "glosado_notif",
            "ratificado_notif",
            "devueltas_notif",
            "valor_devuelto_notif",
        )
    } | {
        "notificaciones_leidas": bool(r["notificaciones"].get("leida")),
        "notificaciones_archivos": r["notificaciones"].get("archivos", 0),
        "notificaciones_motivo": r["notificaciones"].get("motivo", ""),
        "fuera_del_periodo": r.get("fuera_del_periodo", 0),
    }


def estado_actual() -> dict:
    with _LOCK:
        e = dict(_ESTADO)
    archivos = _informes_por_fecha()
    e["archivo"] = archivos[-1][1].name if archivos else None
    e["archivo_fecha"] = datetime.fromtimestamp(archivos[-1][0]).isoformat() if archivos else None
    return e


def generar(
    db,
    indexer,
    revisar_carpetas: bool = True,
    avance: Callable[[str], None] = lambda _t: None,
    carpeta_notif: Optional[str] = None,
    raiz_net22: str = "",
) -> tuple[Path, dict]:
    """Arma el informe completo y lo deja en disco. Devuelve la ruta y el resumen."""
    stats = indexer.stats()
    entradas = list(indexer.todas_las_entradas())
    if not entradas:
        raise RuntimeError(
            "El índice de soportes del motor está vacío: no hay nada que contar. "
            f"Carpeta configurada: {stats.get('raiz')}."
        )
    if revisar_carpetas and stats.get("raiz_existe") is False:
        # 18-11-2026: con el servidor sin contestar, el índice sigue (ya no se
        # borra), pero ninguna carpeta se deja leer. No se arma un informe así.
        _que_el_servidor_conteste(
            stats.get("raiz") or "",
            [stats.get("raiz_motivo") or "No encuentra la carpeta de soportes configurada."],
        )
    datos = armar_informe(
        db,
        entradas,
        stats.get("raiz") or "",
        stats,
        revisar_carpetas,
        avance,
        carpeta_notif=carpeta_notif,
        raiz_net22=raiz_net22,
    )
    avance("Escribiendo el Excel…")
    ruta = carpeta_informes() / f"INFORME_RADICACION_Y_{datetime.now():%Y%m%d_%H%M}.xlsx"
    escribir_excel(datos, ruta)
    # Las cifras para «Radicación y plazos» de la página nueva (29-10-2026).
    try:
        guardar_pantalla(datos)
    except (OSError, ValueError, TypeError):
        logger.exception("[INFORME Y] no se pudieron guardar las cifras de la pantalla")
    # El paso «Revisar» de «Radicar facturas» (04-11-2026, RF-10): las que faltan
    # por radicar, con su LISTA / NO LISTA, salen de este mismo informe.
    try:
        from app.services import radicar_facturas

        radicar_facturas.guardar(datos)
    except (OSError, ValueError, TypeError):
        logger.exception("[INFORME Y] no se pudieron guardar las facturas por radicar")
    # «Radicación y plazos» como asistente (17-11-2026, RF-16): las facturas de
    # cada cifra, para pasar de la cifra a la lista y de la lista al detalle.
    # Sin esta base el informe sigue sirviendo: por eso un fallo no lo tumba.
    try:
        from app.services import asistente_radicacion

        avance("Guardando el detalle de cada factura para la pantalla…")
        asistente_radicacion.guardar(datos)
    except Exception:  # noqa: BLE001
        logger.exception("[INFORME Y] no se pudo guardar el detalle para el asistente")
    _guardar_solo_los_ultimos(10)
    return ruta, datos["resumen"]


def _guardar_solo_los_ultimos(cuantos: int) -> None:
    """Cada informe pesa varios MB: en el PC se guardan solo los últimos."""
    for _t, p in _informes_por_fecha()[:-cuantos]:
        try:
            p.unlink()
        except OSError:  # adorno: un informe viejo abierto en Excel no se deja borrar; se intenta en la próxima corrida
            pass


def iniciar(usuario: str, revisar_carpetas: bool = True) -> dict:
    """Arranca el informe en segundo plano, si no hay otro corriendo."""
    with _LOCK:
        if _ESTADO["estado"] == "GENERANDO":
            return dict(_ESTADO)
        _ESTADO.update(
            estado="GENERANDO",
            avance="Arrancando…",
            inicio=datetime.now().isoformat(),
            fin=None,
            error=None,
            pedido_por=usuario,
            resumen=None,
        )
        _guardar_estado()
    threading.Thread(
        target=_trabajar, args=(revisar_carpetas,), daemon=True, name="informe-radicacion-y"
    ).start()
    return estado_actual()


def _avance(texto: str) -> None:
    with _LOCK:
        _ESTADO["avance"] = texto


def _trabajar(revisar_carpetas: bool) -> None:
    from app.database import SessionLocal
    from app.services.soportes_autodiscovery_service import get_indexer

    db = SessionLocal()
    t0 = time.time()
    try:
        # 04-11-2026 (RF-01): con la pantalla, también net22 (las expedidas).
        from app.services.rips_localizador import raiz_facturacion_electronica

        ruta, resumen = generar(
            db,
            get_indexer(),
            revisar_carpetas,
            _avance,
            carpeta_notificaciones(),
            raiz_net22=raiz_facturacion_electronica() if revisar_carpetas else "",
        )
        with _LOCK:
            _ESTADO.update(
                estado="LISTO",
                avance=f"Listo en {round(time.time() - t0)} s: {ruta.name}",
                fin=datetime.now().isoformat(),
                resumen=_resumen_para_pantalla(resumen),
            )
            _guardar_estado()
    except Exception as e:  # noqa: BLE001 — el error se muestra en la pantalla
        logger.exception("[INFORME Y] falló")
        with _LOCK:
            _ESTADO.update(estado="ERROR", avance="", fin=datetime.now().isoformat(), error=str(e))
            _guardar_estado()
    finally:
        db.close()


_estado_de_antes()
