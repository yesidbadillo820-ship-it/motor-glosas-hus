#!/usr/bin/env python3
r"""verificar_glosas_nueva_eps.py — Verifica las facturas de NUEVA EPS de un Excel en las
carpetas de radicación de \\Prime, con los 8 puntos que Yesid escribió en la Hoja2.

Lo pidió Yesid el 16-12-2026, con el Excel NUEVA_EPS_GLOSAS.xlsx (hoja FACTURAS, 205
facturas) y las 11 carpetas de \\Prime: «necesito que me ayude con la verificacion de
estas facturas las cuales en el excel en la hoja 2 le coloque que debia hacer y esas son
las rutas donde esta la informacion». Lo que dice la Hoja2, tal cual:
  1. «NUMERO DE AUTORIZACION DEL PDE Y TIPO AFILIADO»
  2. «SI ES AFILIACION POR SAT»
  3. «VERIFICAR QUE LAS AUTORIZACIONES QUE ESTAN EN EL PDE SEAN LAS MISAMS DEL JSON JUNTO
     CON LOS CODIGOS AUTORIZADOS Y SEAN DEL PACIENTE»
  4. «EL NÚMERO DE DÍAS EN HABITACIÓN QUE VIENEN RELACIONADOS EN LA FACTURA DE VENTA EN
     SALUD PRESENTA DIFERENCIA CON LOS DÍAS AUTORIZADOS»
  5. «LA CONSULTA, O ATENCIÓN (VISITA) DOMICILIARIA RELACIONADA O JUSTIFICADA EN LOS
     SOPORTES DE LA FACTURA DE VENTA EN SALUD NO CORRESPONDE A LA AUTORIZADA»
  6. «LOS DISPOSITIVOS MÉDICOS U OTROS SERVICIOS FMQ QUE VIENEN RELACIONADOS O JUSTIFICADOS
     EN LOS SOPORTES DE LA FACTURA DE VENTA EN SALUD NO CORRESPONDEN A LOS AUTORIZADOS»
  7. «QUE TIPOS DE SOPORTE TIENE CAda FACTURA (TIPIFICACION)»
  8. «REVISAR COMO ESTA LA TIPIFICACION DE LOS ARCHIVOS EN CADA FACTURA Y SI CONCUERDA
     SEGÚN CADA ARCHIVO»

Cómo lo hace:
- Busca cada factura en las carpetas de \\Prime: primero en la del mes en que se radicó y
  en la carpeta ENV-… de su envío. Solo lee: no cambia nada en \\Prime ni en el Excel.
- Revisa el paquete con lo mismo que la revisión previa de la radicación
  (revision_previa_nueva_eps.py): el RIPS, el CUV, cada PDF (lo escaneado con OCR), el
  documento del paciente, el cruce de autorizaciones del PDE contra el RIPS y la estancia.
- Encima de eso, cada punto de la Hoja2 (ver `revisar_puntos`).

Sale un Excel (CO-40), VERIFICACION_GLOSAS_NUEVA_EPS_<DDMMAAAA>.xlsx, en
D:\USUARIO CARTERA\Documents\VERIFICACION GLOSAS NUEVA EPS. La primera hoja trae una fila
por factura, en el orden del Excel de Yesid, con una columna por punto. Lo leído queda
guardado en esa carpeta: si se corta, la corrida siguiente sigue donde iba.

USO (PC de cartera, PowerShell normal, sin administrador), en la carpeta del robot:
    cd "C:\ROBOT NUEVA EPS RADICACION"
    py verificar_glosas_nueva_eps.py --limite 3      (prueba con las 3 primeras)
    py verificar_glosas_nueva_eps.py                 (todas)
o con la opción 6 de RADICAR_NUEVA_EPS.cmd. Si no se le da --excel, busca
NUEVA_EPS_GLOSAS*.xlsx en Documentos, Descargas y el Escritorio.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auditar_devoluciones_eps as ade  # noqa: E402
import cruzar_autorizaciones_eps as cae  # noqa: E402
import revision_previa_nueva_eps as rpn  # noqa: E402
from _dinero import a_numero  # noqa: E402

VERSION = "16-12-2026 (1)"

# Las carpetas que dio Yesid el 16-12-2026, tal cual (CLAUDE.md: el valor que el auditor
# da se usa tal cual). «12. DICIEMBRE  2026» lleva dos espacios y «9.SEPTIEMBRE» ninguno.
CARPETAS_PRIME = (
    r"\\Prime\radicacion_2026\5. MAYO 2026 - SOPORTES RADICACION",
    r"\\Prime\radicacion_2026\6. JUNIO 2026 - SOPORTES RADICACION",
    r"\\Prime\radicacion_2026\7. JULIO 2026 - SOPORTES RADICACION",
    r"\\Prime\radicacion_2026\8. AGOSTO 2026 - SOPORTES RADICACION",
    r"\\Prime\radicacion_2026\9.SEPTIEMBRE 2026 - SOPORTES RADICACION",
    r"\\Prime\radicacion_2026\10. OCTUBRE 2026 - SOPORTES RADICACION",
    r"\\Prime\radicacion_2026\11. NOVIEMBRE 2026 - SOPORTES RADICACION",
    r"\\Prime\radicacion_2026\12. DICIEMBRE  2026 - SOPORTES RADICACION",
    r"\\Prime\radicacion_2026\2. FEBRERO 2026 - SOPORTES RADICACION CARPETA 2",
    r"\\Prime\radicacion_2026\3. MARZO 2026 - SOPORTES RADICACION",
    r"\\Prime\radicacion_2026\4. ABRIL 2026 - SOPORTES RADICACION",
)
HOJA = "FACTURAS"  # la Hoja2 trae las instrucciones: no se procesa (CLAUDE.md)
PATRON_EXCEL = "NUEVA_EPS_GLOSAS*.XLSX"
NOMBRE_SALIDA = "VERIFICACION GLOSAS NUEVA EPS"
NOMBRE_INDICE = "indice_paquetes_prime.json"
MAX_IMAGENES = 250  # MIRAR A OJO: cientos de imágenes harían el Excel muy pesado

# Los títulos de la hoja FACTURAS (sin tildes, en mayúscula) y su nombre aquí.
COLUMNAS = {
    "FACTURA": "factura",
    "FAC": "fac",
    "REGIMEN": "regimen",
    "VALOR FACTURA": "valor",
    "FECHA DE FACTURA": "fecha_factura",
    "FECHA DE RADICACION": "fecha_radicacion",
    "ENVIO": "envio",
}
OBLIGATORIAS = ("FACTURA", "ENVIO")

# Cómo queda cada factura en la hoja VERIFICACIÓN.
CON_ROJOS, SOLO_AMARILLOS, SIN_HALLAZGOS = "CON ROJOS", "SOLO AMARILLOS", "SIN HALLAZGOS"
NO_HALLADA = "NO SE HALLÓ EN PRIME"
COLORES = {CON_ROJOS: "F8CBAD", SOLO_AMARILLOS: "FFF2CC", SIN_HALLAZGOS: "E2EFDA",
           NO_HALLADA: "D9D9D9"}  # fmt: skip

# Los hallazgos que suma esta verificación a los de la revisión previa.
REGIMEN_DISTINTO = "EL RÉGIMEN NO CUADRA"
VALOR_DISTINTO = "EL VALOR DEL EXCEL NO CUADRA CON EL RIPS NI CON LA FEV"
OTRO_ENVIO = "LA FACTURA NO ESTÁ EN LA CARPETA DE SU ENVÍO"
SAT_EXITOSO = "AFILIACIÓN POR SAT"
SAT_SIN_EXITO = "SAT SIN «PROCESO EXITOSO»"
PARECE_OTRO_TIPO = "EL CONTENIDO DEL PDF PARECE DE OTRO TIPO"
ESTANCIA_DE_MAS = "MÁS DÍAS DE ESTANCIA COBRADOS QUE AUTORIZADOS"
QUE_HACER = {
    REGIMEN_DISTINTO: "Mirar el régimen en el PDE y en la BDUA del día de la atención.",
    VALOR_DISTINTO: "Mirar si el paquete es el de esa factura o si la factura tuvo nota.",
    OTRO_ENVIO: "Mirar si la factura se volvió a radicar en otro envío.",
    SAT_EXITOSO: "Es informativo: la afiliación se hizo por el SAT y dice proceso exitoso.",
    SAT_SIN_EXITO: "Mirar el soporte del SAT: no se lee «proceso exitoso».",
    PARECE_OTRO_TIPO: "Abrir el PDF y mirar si el tipo del nombre es el que corresponde.",
    ESTANCIA_DE_MAS: "Mirar en el PDE los días autorizados de ese código.",
}
# Solo cuentan para radicar en FACTRAMED, no para verificar una glosa.
SOLO_PARA_RADICAR = {rpn.FECHA_VIEJA, rpn.RIPS_TXT}

# Tipo de usuario del RIPS (Res. 2275): el mismo mapa de clasificar_regimen_coosalud.py.
REGIMEN_DEL_TIPO_USUARIO = {"01": "CONTRIBUTIVO", "02": "CONTRIBUTIVO", "03": "CONTRIBUTIVO",
                            "04": "SUBSIDIADO"}  # fmt: skip
# modalidadGrupoServicioTecSal (validar_json_rips.py) y tipoOS (preauditoria_rips.py).
MODALIDAD_DOMICILIARIA = "03"  # «Extramural - domiciliaria»
TIPO_OS_DISPOSITIVO = "01"  # «materiales e insumos»

# Las palabras de cada tipo de soporte (Anexo Técnico 2), en el texto sin tildes y en
# mayúscula. Se probaron el 16-12-2026 con los 11 PDF del caso real ENV-241772: leídos
# enteros, los 11 traen al menos una palabra de su tipo. Leídas solo las 3 primeras hojas,
# la HEV no traía ninguna y sí dos de urgencias: por eso se lee todo el texto del PDF (sin
# OCR, que es rápido) y además las 3 primeras hojas con OCR. «NUEVA EPS» no va en el PDE:
# sale en las hojas de casi todos los soportes.
FIRMAS: dict[str, tuple[str, ...]] = {
    "FEV": (r"FACTURA ELECTRONICA DE VENTA", r"\bCUFE\b", r"FACTURA DE VENTA",
            r"RESOLUCION (?:DIAN|DE FACTURACION)", r"TOTAL A PAGAR"),
    "EPI": (r"\bEPICRISIS\b", r"RESUMEN DE EGRESO", r"FECHA (?:DE )?EGRESO",
            r"DIAGNOSTICOS? DE EGRESO", r"CONDICION (?:DE|AL) (?:SALIDA|EGRESO)"),
    "HEV": (r"\bEVOLUCION\b", r"NOTAS? DE EVOLUCION", r"ENFERMEDAD ACTUAL", r"EXAMEN FISICO",
            r"\bANAMNESIS\b", r"\bSUBJETIVO\b"),
    "PDX": (r"VALOR(?:ES)? DE REFERENCIA", r"\bRESULTADOS?\b", r"\bLABORATORIO\b",
            r"\bECOGRAFIA\b", r"\bRADIOGRAFIA\b", r"\bTOMOGRAFIA\b", r"\bPATOLOGIA\b",
            r"\bHEMOGRAMA\b", r"\bBACTERIOLOG"),
    "DQX": (r"DESCRIPCION (?:QUIRURGICA|OPERATORIA)", r"HALLAZGOS (?:QUIRURGICOS|OPERATORIOS)",
            r"\bCIRUJANO\b", r"NOTA OPERATORIA", r"TIEMPO QUIRURGICO"),
    "RAN": (r"REGISTRO (?:DE )?ANESTES", r"\bANESTESIOLOGO\b",
            r"ANESTESIA (?:GENERAL|REGIONAL|RAQUIDEA|LOCAL)", r"\bINDUCCION\b", r"\bASA\b"),
    "CRC": (r"GFI-FAC-FO-02", r"CERTIFICACION DEL PACIENTE", r"COMPROBANTE DE RECIBIDO",
            r"\bRECIBI\b", r"\bSATISFACCION\b"),
    "TAP": (r"TRASLADO ASISTENCIAL", r"\bAMBULANCIA\b", r"TRANSPORTE ASISTENCIAL"),
    "TNA": (r"TRANSPORTE NO ASISTENCIAL",),
    "FMO": (r"\bOSTEOSINTESIS\b",),
    "OPF": (r"ORDEN(?:ES)? MEDICAS?", r"FORMULA MEDICA", r"\bPRESCRIPCION\b", r"\bMIPRES\b",
            r"ORDEN DE (?:SERVICIOS?|PROCEDIMIENTOS?|LABORATORIO|IMAGENES)",
            r"SOLICITUD DE (?:SERVICIOS|PROCEDIMIENTOS|EXAMENES)"),
    "LDP": (r"LISTA DE PRECIOS",),
    "HAU": (r"\bTRIAGE\b", r"\bURGENCIAS\b", r"MOTIVO DE CONSULTA",
            r"ATENCION (?:INICIAL )?DE URGENCIAS"),
    "HAO": (r"\bODONTOLOG", r"\bODONTOGRAMA\b"),
    "HAM": (r"ADMINISTRACION DE MEDICAMENTOS", r"HOJA DE MEDICAMENTOS", r"\bKARDEX\b",
            r"VIA DE ADMINISTRACION", r"HORA (?:DE )?ADMINISTRACION"),
    "PDE": (r"AUTORIZACION DE SERVICIOS", r"N[O0°.]* ?AUTORIZACION", r"SOLICITUD DE AUTORIZACION",
            r"\bANEXO (?:TECNICO )?(?:N[O0°.]* ?)?3\b"),
}  # fmt: skip
_RE_FIRMAS = {t: tuple(re.compile(p) for p in ps) for t, ps in FIRMAS.items()}
_SELLO_FIRMAS = hashlib.sha1(json.dumps(FIRMAS, sort_keys=True).encode()).hexdigest()[:8]
CONCUERDA, NO_SE_SABE, NO_SE_LEYO, SIN_PALABRAS = (
    "CONCUERDA", "NO SE PUEDE DECIR", "NO SE LEYÓ", "SIN PALABRAS PROPIAS",
)  # fmt: skip

# El tipo de afiliado y el régimen, como los escribe el PDE de NUEVA EPS (visto en los PDE
# reales de ENV-241772 y ENV-241710): «TIPO AFILIADO:» y en el renglón siguiente
# «BENEFICIARIO (SISBEN-1)», o «CATEGORIA AFILIADO: SISBEN-1» aparte; «NUEVA E.P.S. S.A. -
# SUBSIDIADO»; la IPS primaria que empieza «SUBSIDIADO-E.S.E. …», y la tabla de la BDUA,
# «ACTIVO  SUBSIDIADO  dd/mm/aaaa  dd/mm/aaaa  BENEFICIARIO». El aviso legal que nombra «el
# régimen subsidiado y … el régimen contributivo» no se cuenta.
_TIPOS_AFILIADO = r"BENEFICIARI[OA]|COTIZANTE|CABEZA\s+DE\s+FAMILIA|ADICIONAL"
_RE_ROTULO_TIPO = re.compile(r"TIPO\s+(?:DE\s+)?AFILIAD[OA]")
_RE_VALOR_TIPO = re.compile(
    rf"\b({_TIPOS_AFILIADO})\b(?:\s*\(\s*(SISBEN[\s-]*[0-9IVX]{{1,3}}|NIVEL\s*\d)\s*\))?"
)
_RE_ROTULO_CATEGORIA = re.compile(r"CATEGORIA\s+(?:DEL?\s+)?AFILIAD[OA]")
# La categoría va justo después del rótulo (en su renglón o en el siguiente): una «A»
# suelta más adelante puede ser cualquier palabra.
_RE_VALOR_CATEGORIA = re.compile(r"[\s:.-]*(SISBEN[\s-]*[0-9IVX]{1,3}|NIVEL\s*\d|[ABC])\b")
_RE_REGIMEN = (
    re.compile(r"NUEVA\s+E\.?\s?P\.?\s?S\.?\s+S\.?\s?A\.?\s*[-–]\s*(SUBSIDIADO|CONTRIBUTIVO)"),
    re.compile(r"^\W{0,3}(SUBSIDIADO|CONTRIBUTIVO)\s*-\s*E\.?\s?S\.?\s?E\b", re.M),
    re.compile(r"\bACTIVO\b[^\n]{0,40}?\b(SUBSIDIADO|CONTRIBUTIVO)\b"),
    re.compile(r"\bREGIMEN\s*:\s*(SUBSIDIADO|CONTRIBUTIVO)\b"),
)


# ─── Los datos ───────────────────────────────────────────────────────────────


@dataclass
class Verificacion:
    """Una factura del Excel de Yesid y lo que se halló de ella."""

    fila: int  # el renglón en su Excel
    factura: str  # tal cual: HUS0000478543
    fac: str  # HUS478543 (como la escribe el RIPS)
    regimen: str = ""
    valor: float | None = None
    fecha_factura: object = None
    fecha_radicacion: object = None
    envio: str = ""
    paquete: Path | None = None
    archivos: list[Path] = field(default_factory=list)
    notas: list[str] = field(default_factory=list)
    buscada_antes: str = ""  # la fecha en que no se halló, si ya se buscó en otra corrida
    f: rpn.Factura | None = None
    puntos: dict[str, str] = field(default_factory=dict)
    tipificacion: list[dict] = field(default_factory=list)
    especiales: list[dict] = field(default_factory=list)  # domiciliaria y FMQ

    @property
    def norm(self) -> str:
        """El número sin letras ni ceros a la izquierda: 478543."""
        return ade.normalizar_factura(self.fac or self.factura)

    @property
    def envio_norm(self) -> str:
        return re.sub(r"\D", "", self.envio).lstrip("0")

    @property
    def numero(self) -> str:
        return rpn.norm_factura(self.fac)

    @property
    def estado(self) -> str:
        if self.f is None:
            return NO_HALLADA
        if self.f.rojos:
            return CON_ROJOS
        return SOLO_AMARILLOS if self.f.amarillos else SIN_HALLAZGOS


def anotar(f: rpn.Factura, nivel: str, tipo: str, detalle: str, archivo: str = "",
           pagina="") -> None:  # fmt: skip
    """Como Factura.anotar, con el «qué hacer» de los hallazgos de esta verificación."""
    que = QUE_HACER.get(tipo) or rpn.QUE_HACER.get(tipo, "")
    f.hallazgos.append(
        rpn.Hallazgo(f.numero, nivel, tipo, detalle, archivo, str(pagina or ""), que)
    )


def _celda(valor) -> str:
    """El texto de una celda: 223697.0 -> «223697»."""
    if valor is None:
        return ""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip()


def _numero_celda(valor) -> float | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return float(valor)
    n = a_numero(str(valor))
    return n if n else None


def _fac_de(factura: str) -> str:
    """HUS0000478543 -> HUS478543 (la forma del RIPS), si la hoja no trae la columna FAC."""
    m = re.match(r"\s*([A-Za-z]+)0*(\d+)\s*$", factura)
    return f"{m.group(1).upper()}{m.group(2)}" if m else rpn.norm_factura(factura)


# ─── El Excel de Yesid ───────────────────────────────────────────────────────


def _dato(fila: list, donde: dict[str, int], nombre: str):
    j = donde.get(nombre)
    return fila[j] if j is not None and j < len(fila) else None


def leer_excel(ruta: Path) -> tuple[list[Verificacion], list[str]]:
    """Las facturas de la hoja FACTURAS, en su orden, y los avisos (renglones sin factura,
    facturas repetidas). Solo lee: el Excel de Yesid no se toca."""
    from openpyxl import load_workbook

    wb = load_workbook(ruta, read_only=True, data_only=True)
    try:
        hojas = {ade._norm_cab(n): n for n in wb.sheetnames}
        if HOJA not in hojas:
            raise ValueError(f"el Excel no trae la hoja {HOJA} (trae: {', '.join(wb.sheetnames)})")
        filas = [list(r) for r in wb[hojas[HOJA]].iter_rows(values_only=True)]
    finally:
        wb.close()
    cabecera, donde = None, {}
    for i, fila in enumerate(filas[:15]):
        titulos = {ade._norm_cab(c): j for j, c in enumerate(fila) if c is not None}
        if all(t in titulos for t in OBLIGATORIAS):
            cabecera, donde = i, {COLUMNAS[t]: j for t, j in titulos.items() if t in COLUMNAS}
            break
    if cabecera is None:
        raise ValueError(f"la hoja {HOJA} no trae los títulos {' y '.join(OBLIGATORIAS)}")
    vs: list[Verificacion] = []
    avisos: list[str] = []
    vistas: dict[str, int] = {}
    for i, fila in enumerate(filas[cabecera + 1 :], cabecera + 2):

        def dato(nombre: str, _fila=fila):
            return _dato(_fila, donde, nombre)

        factura = _celda(dato("factura"))
        if not factura:
            if any(c not in (None, "") for c in fila):
                avisos.append(f"renglón {i}: sin número de factura (no se revisa)")
            continue
        fac = _celda(dato("fac")) or _fac_de(factura)
        v = Verificacion(fila=i, factura=factura, fac=rpn.norm_factura(fac),
                         regimen=_celda(dato("regimen")).upper(),
                         valor=_numero_celda(dato("valor")),
                         fecha_factura=dato("fecha_factura"),
                         fecha_radicacion=dato("fecha_radicacion"),
                         envio=_celda(dato("envio")))  # fmt: skip
        if v.norm in vistas:
            avisos.append(
                f"renglón {i}: {factura} ya está en el renglón {vistas[v.norm]} (va una vez)"
            )
            continue
        vistas[v.norm] = i
        vs.append(v)
    return vs, avisos


def buscar_excel(carpetas: list[Path] | None = None) -> list[Path]:
    """Los NUEVA_EPS_GLOSAS*.xlsx de las carpetas de siempre, el más nuevo primero."""
    if carpetas is None:
        casa = Path.home()
        carpetas = [Path.cwd(), Path(__file__).resolve().parent, rpn.RAIZ_CARTERA,
                    rpn.RAIZ_CARTERA.parent / "Downloads", casa / "Downloads",
                    casa / "Documents", casa / "Desktop", casa / "Escritorio"]  # fmt: skip
    hallados: dict[str, Path] = {}
    for c in carpetas:
        try:
            for p in c.iterdir():
                # «~$…» es el temporal que deja Excel mientras el archivo está abierto.
                if (p.is_file() and fnmatch.fnmatch(p.name.upper(), PATRON_EXCEL)
                        and not p.name.startswith("~$")):  # fmt: skip
                    hallados[os.path.normcase(str(p.resolve()))] = p
        except OSError:
            continue  # adorno: la carpeta que no existe en este PC se salta
    return sorted(hallados.values(), key=lambda p: -p.stat().st_mtime)


# ─── Buscar cada factura en \\Prime ──────────────────────────────────────────

_EXTENSIONES = (".json", ".txt", ".pdf")


def _entrar(nombre: str, objetivo: set[str], envios: set[str] | None) -> bool:
    """¿Se baja a esa carpeta? No a la HUS… de otra factura ni, si `envios` no es None, a
    la ENV-… de otro envío: son miles y no traen nada de lo que se busca."""
    if ade._RE_HUS_DIR.match(nombre) and not ade._facturas_en(nombre, objetivo):
        return False
    if envios is not None:
        m = ade._RE_ENV.match(nombre)
        if m and m.group(1).lstrip("0") not in envios:
            return False
    return True


def recorrer(raiz: Path, objetivo: set[str], envios: set[str] | None,
             hallados: dict[str, list[Path]], avisar=print) -> int:  # fmt: skip
    """Recorre `raiz` una vez y anota en `hallados` los archivos de cada factura de
    `objetivo` (por el HUS<número> del nombre; el que no lo trae, por su carpeta HUS…).
    Dice cómo va cada 20 segundos. Devuelve cuántas carpetas vio."""
    vistas = 0
    ultimo = time.time()
    for root, dirs, files in os.walk(str(raiz), onerror=lambda _e: None):
        vistas += 1
        if time.time() - ultimo > 20:
            avisar(f"    ... {vistas} carpetas revisadas en «{raiz.name}»")
            ultimo = time.time()
        dirs[:] = sorted(d for d in dirs if _entrar(d, objetivo, envios))
        for nombre in files:
            if os.path.splitext(nombre)[1].lower() not in _EXTENSIONES:
                continue
            numeros = ade._facturas_en(nombre, objetivo)
            if not numeros and "HUS" not in nombre.upper():
                en_ruta = ade._facturas_en(root, objetivo)
                numeros = en_ruta[-1:]
            for n in numeros:
                hallados[n].append(Path(root) / nombre)
    return vistas


def paquete_de(p: Path, norm: str) -> Path:
    """La carpeta ENV-… del archivo; si no hay, su carpeta HUS<factura>; si tampoco, la
    carpeta del archivo, sin contar RIPS\\ ni SOPORTES\\."""
    for carpeta in p.parents:
        if ade._RE_ENV.match(carpeta.name):
            return carpeta
    for carpeta in p.parents:
        if ade._RE_HUS_DIR.match(carpeta.name) and ade._facturas_en(carpeta.name, {norm}):
            return carpeta
    carpeta = p.parent
    while carpeta.name.upper() in ("RIPS", "SOPORTES") and carpeta.parent != carpeta:
        carpeta = carpeta.parent
    return carpeta


def _mes_numero(valor) -> int:
    yyyymm = ade._mes_yyyymm(valor)
    return int(yyyymm[4:]) if yyyymm else 0


def _en_su_envio(v: Verificacion, archivos: list[Path]) -> bool:
    if not v.envio_norm:
        return bool(archivos)
    for p in archivos:
        m = ade._RE_ENV.match(paquete_de(p, v.norm).name)
        if m and m.group(1).lstrip("0") == v.envio_norm:
            return True
    return False


def elegir_paquete(v: Verificacion, archivos: list[Path]) -> None:
    """De todo lo hallado de la factura, un solo paquete: el ENV-… de su envío; si no, el
    del mes en que se radicó; si no, el que trae el RIPS y más archivos de ella."""
    if not archivos:
        return
    por_paquete: dict[Path, list[Path]] = defaultdict(list)
    for p in archivos:
        por_paquete[paquete_de(p, v.norm)].append(p)
    mes = ade._mes_de_fecha(v.fecha_radicacion)

    def puntaje(paq: Path) -> tuple:
        m = ade._RE_ENV.match(paq.name)
        mismo_envio = bool(v.envio_norm and m and m.group(1).lstrip("0") == v.envio_norm)
        en_mes = bool(mes and mes in ade._norm_cab(str(paq)))
        con_rips = any(p.suffix.lower() in (".json", ".txt") for p in por_paquete[paq])
        return (mismo_envio, en_mes, con_rips, len(por_paquete[paq]), str(paq))

    v.paquete = max(por_paquete, key=puntaje)
    v.archivos = sorted(por_paquete[v.paquete], key=lambda p: str(p).upper())
    if len(por_paquete) > 1:
        otros = sorted(str(p) for p in por_paquete if p != v.paquete)
        v.notas.append(f"también hay archivos de la factura en: {'; '.join(otros)}"[:600])
    carpetas = sorted({p.parent.name for p in v.archivos})
    if len(carpetas) > 2:
        v.notas.append(f"los archivos están en {len(carpetas)} carpetas: {', '.join(carpetas)}")


def _orden_de_carpetas(carpetas: list[Path], vs: list[Verificacion]) -> list[Path]:
    """Primero la del mes con más facturas radicadas; después las demás, de la más nueva
    a la más vieja."""
    cuenta = Counter(_mes_numero(v.fecha_radicacion) for v in vs)

    def orden(c: Path) -> tuple:
        mes = ade._numero_mes(ade._norm_cab(c.name))
        return (-cuenta.get(mes, 0), -mes, c.name)

    return sorted(carpetas, key=orden)


def _cargar_indice(ruta: Path, carpetas: list[Path]) -> dict:
    """Dónde quedó cada factura en otra corrida. Si esta vez se busca en otras carpetas, lo
    hallado sirve igual (se mira de nuevo su carpeta) y lo que no se halló se busca otra
    vez, ahora en estas. Las mismas carpetas en otro orden no son otra búsqueda."""
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(datos, dict) or not isinstance(datos.get("facturas"), dict):
        return {}
    facturas = {k: v for k, v in datos["facturas"].items() if isinstance(v, dict)}
    if sorted(map(str, datos.get("carpetas") or [])) != sorted(str(c) for c in carpetas):
        facturas = {k: v for k, v in facturas.items() if v.get("paquete")}
    return facturas


def _guardar_indice(ruta: Path, carpetas: list[Path], vs: list[Verificacion], previo: dict,
                    avisar=print) -> None:  # fmt: skip
    facturas = dict(previo)
    ahora = datetime.now().strftime("%d-%m-%Y %H:%M")
    for v in vs:
        facturas[v.norm] = {"paquete": str(v.paquete) if v.paquete else None,
                            "buscada": v.buscada_antes or ahora}  # fmt: skip
    datos = {"version": VERSION, "carpetas": [str(c) for c in carpetas], "facturas": facturas}
    temporal = ruta.with_name(ruta.name + ".tmp")
    try:
        temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(temporal, ruta)
    except OSError as e:
        avisar(
            f"  [OJO] No pude guardar dónde quedó cada factura ({e}): la próxima vez se busca de nuevo."
        )


def ubicar(vs: list[Verificacion], carpetas: list[Path], salida: Path,
           buscar_de_nuevo: bool = False, avisar=print) -> None:  # fmt: skip
    """Halla el paquete de cada factura. Lo hallado en otra corrida (indice_paquetes_prime.json
    en la carpeta de salida) solo se vuelve a mirar en su carpeta; lo que no se halló no se
    busca otra vez, salvo con `buscar_de_nuevo`."""
    ruta_indice = salida / NOMBRE_INDICE
    previo = {} if buscar_de_nuevo else _cargar_indice(ruta_indice, carpetas)
    hallados: dict[str, list[Path]] = defaultdict(list)
    # 1) Lo ya hallado: se mira de nuevo su carpeta (los archivos pudieron cambiar).
    por_paquete: dict[str, set[str]] = defaultdict(set)
    for v in vs:
        dato = previo.get(v.norm) or {}
        if dato.get("paquete") and ade._es_dir(Path(dato["paquete"])):
            por_paquete[dato["paquete"]].add(v.norm)
        elif dato and not dato.get("paquete"):
            v.buscada_antes = str(dato.get("buscada") or "?")
    if por_paquete:
        avisar(f"  Mirando de nuevo {len(por_paquete)} carpeta(s) halladas en otra corrida...")
        for paq, normas in sorted(por_paquete.items()):
            recorrer(Path(paq), normas, None, hallados, avisar)
    ya_buscadas = sum(bool(v.buscada_antes) for v in vs)
    if ya_buscadas:
        avisar(f"  {ya_buscadas} factura(s) no se hallaron en una corrida anterior: no se buscan"
               " otra vez (para buscarlas: --buscar-de-nuevo).")  # fmt: skip
    pendientes = [v for v in vs if not hallados[v.norm] and not v.buscada_antes]
    if pendientes:
        _buscar(pendientes, carpetas, hallados, avisar)
    for v in vs:
        elegir_paquete(v, hallados.get(v.norm, []))
        if v.paquete is None and v.buscada_antes:
            v.notas.append(f"no se halló en la corrida del {v.buscada_antes} (para buscarla otra"
                           " vez: --buscar-de-nuevo)")  # fmt: skip
    _guardar_indice(ruta_indice, carpetas, vs, previo, avisar)


def _buscar(vs: list[Verificacion], carpetas: list[Path], hallados: dict[str, list[Path]],
            avisar=print) -> None:  # fmt: skip
    orden = _orden_de_carpetas(carpetas, vs)
    faltan_carpetas = [c for c in orden if not ade._es_dir(c)]
    for c in faltan_carpetas:
        avisar(f"  [OJO] No encuentro la carpeta {c}: no se busca ahí.")
    orden = [c for c in orden if c not in faltan_carpetas]
    # Vuelta 1: solo las carpetas ENV-… de los envíos del Excel (y lo que no es un envío).
    for raiz in orden:
        faltan = [v for v in vs if not _en_su_envio(v, hallados[v.norm])]
        if not faltan:
            break
        avisar(f"  Buscando en «{raiz.name}»: faltan {len(faltan)} factura(s)...")
        recorrer(raiz, {v.norm for v in faltan}, {v.envio_norm for v in faltan if v.envio_norm},
                 hallados, avisar)  # fmt: skip
    # Vuelta 2: las que no salieron en ningún lado se buscan también en los demás envíos.
    sin_nada = [v for v in vs if not hallados[v.norm]]
    if sin_nada:
        avisar(f"  {len(sin_nada)} factura(s) no están en la carpeta de su envío: las busco en"
               " todas las carpetas (más lento)...")  # fmt: skip
        for raiz in orden:
            faltan = {v.norm for v in sin_nada if not hallados[v.norm]}
            if not faltan:
                break
            avisar(f"  Buscando en «{raiz.name}» (todas las carpetas): faltan {len(faltan)}...")
            recorrer(raiz, faltan, None, hallados, avisar)


# ─── Armar cada factura con los archivos de su paquete ───────────────────────


def _firma_json(datos) -> str:
    return json.dumps(datos, sort_keys=True, ensure_ascii=False)


def armar_factura(v: Verificacion) -> rpn.Factura:
    """La factura con el RIPS, el CUV y los PDF del paquete. El RIPS y el CUV se reconocen
    por lo que traen adentro, y solo se toman si son de esta factura."""
    f = rpn.Factura(numero=v.numero)
    leidos: dict[Path, object] = {}
    rips: list[Path] = []
    cuvs: list[Path] = []
    for p in v.archivos:
        ext = p.suffix.lower()
        if ext == ".pdf":
            f.soportes.append(rpn.Soporte(ruta=p))
            continue
        nombre = p.name.upper()
        try:
            datos = rpn._leer_json(p)
        except (OSError, ValueError) as e:
            if "RESULTADO" in nombre or "CUV" in nombre:
                f.anotar(rpn.ROJO, rpn.CUV_ILEGIBLE, f"{p.name}: {e}", p.name)
            elif "RIPS" in nombre or ext == ".json":
                f.anotar(rpn.ROJO, rpn.RIPS_ILEGIBLE, f"{p.name}: {e}", p.name)
            else:
                v.notas.append(f"{p.name} no es un JSON: no se tuvo en cuenta")
            continue
        clase = rpn.clase_de_json(datos)
        if clase not in ("RIPS", "CUV"):
            v.notas.append(f"{p.name} no es un RIPS ni un CUV: no se tuvo en cuenta")
            continue
        dice = str(datos.get("numFactura" if clase == "RIPS" else "NumFactura") or "")
        if dice and ade.normalizar_factura(dice) != v.norm:
            tipo = rpn.RIPS_DE_OTRA if clase == "RIPS" else rpn.CUV_DE_OTRA
            f.anotar(rpn.ROJO, tipo, f"{p.name} dice factura {dice}.", p.name)
            continue
        leidos[p] = datos
        (rips if clase == "RIPS" else cuvs).append(p)
    f.rips = _sin_copias(rips, leidos, v)
    f.cuv = _sin_copias(cuvs, leidos, v)
    f.datos["json"] = {p: leidos[p] for p in f.rips + f.cuv}
    return f


def _sin_copias(rutas: list[Path], leidos: dict, v: Verificacion) -> list[Path]:
    """El mismo JSON en .json y en .txt (NE-18) cuenta una vez: el .json."""
    por_contenido: dict[str, list[Path]] = defaultdict(list)
    for p in rutas:
        por_contenido[_firma_json(leidos[p])].append(p)
    quedan = []
    for iguales in por_contenido.values():
        iguales.sort(key=lambda p: (p.suffix.lower() != ".json", p.name.upper()))
        quedan.append(iguales[0])
        for otra in iguales[1:]:
            v.notas.append(f"{otra.name} es copia de {iguales[0].name}: cuenta una vez")
    return sorted(quedan, key=lambda p: p.name.upper())


# ─── Leer los PDF (varios a la vez, con caché) ───────────────────────────────


def _clase_firmas() -> str:
    return f"NEPS-FIRMAS-{_SELLO_FIRMAS}"


def trabajo_firmas(lector: rpn.Lector, ruta: Path) -> tuple:
    return lector._trabajo(_clase_firmas(), [ruta])


def firmas_de(texto: str) -> dict[str, list[int]]:
    """Qué palabras de cada tipo (su número en FIRMAS) trae el texto."""
    plano = re.sub(r"\s+", " ", rpn._plano(texto))
    return {t: [i for i, rx in enumerate(rxs) if rx.search(plano)] for t, rxs in _RE_FIRMAS.items()}


def leer(trabajo: tuple) -> tuple[str, object, list[str]]:
    """El lector de `Lector.precargar`: las palabras de cada tipo (todo el texto del PDF, sin
    OCR) y, lo demás, como la revisión previa. Va en un proceso aparte."""
    llave, clase, rutas = trabajo
    if not clase.startswith("NEPS-FIRMAS-"):
        return rpn.leer_para_cache(trabajo)
    ruta = Path(rutas[0])
    fallas: list[str] = []
    try:
        texto = ade._texto_pdf(ruta, ocr=False, max_ocr_pag=0, fallas=fallas)
    except Exception as exc:  # noqa: BLE001 — un PDF raro no tumba la corrida
        return llave, None, [f"{type(exc).__name__} al leer {ruta.name}"]
    return llave, {"hay_texto": bool(texto.strip()), "firmas": firmas_de(texto)}, fallas


def firmas_pdf(lector: rpn.Lector, ruta: Path) -> dict:
    """Lo de `leer` para un PDF, del caché o leído ahora."""
    tr = trabajo_firmas(lector, ruta)
    dato = lector.cache.datos.get(tr[0])
    if not isinstance(dato, dict):
        _llave, dato, fallas = leer(tr)
        if dato is None:
            return {"hay_texto": False, "firmas": {}}
        if not fallas:
            lector.cache.datos[tr[0]] = dato
            lector._anotar()
    return dato


def _pdes(f: rpn.Factura) -> list[Path]:
    """Los PDE como los toma la revisión previa (por el nombre; en el orden de soportes)."""
    return [s.ruta for s in f.soportes if _tipo_del_nombre(s.ruta.name) == "PDE"]


def _fev(f: rpn.Factura) -> Path | None:
    return next((s.ruta for s in f.soportes if _tipo_del_nombre(s.ruta.name) == "FEV"), None)


def _tipo_del_nombre(nombre: str) -> str:
    m = rpn.RE_SOPORTE.match(nombre)
    return m.group("pre").upper() if m else ""


def _rips_leido(f: rpn.Factura) -> dict | None:
    if len(f.rips) != 1:
        return None
    rips = ade.leer_rips(f.rips[0])
    return None if rips["error"] else rips


def leer_todo(vs: list[Verificacion], lector: rpn.Lector, avisar=print) -> None:
    """Lee de una vez, varios a la vez, lo que la revisión va a pedir, con las mismas llaves
    del caché: así la revisión de cada factura no espera el OCR. Lo que aquí no se leyó,
    la revisión lo lee después, uno por uno: el resultado es el mismo."""
    con = [v for v in vs if v.f is not None]
    total = sum(len(v.f.soportes) for v in con)
    sin_leer = sum(not lector.ya_leido(lector.trabajo_primeras(s.ruta)[0])
                   for v in con for s in v.f.soportes)  # fmt: skip
    avisar(f"  {total} PDF en {len(con)} factura(s); {sin_leer} sin leer todavía.")
    if sin_leer:
        avisar("  Lo lento es el OCR de lo escaneado. Si se corta, vuelva a correrlo: sigue"
               " donde iba.")  # fmt: skip
    trabajos = []
    for v in con:
        for s in v.f.soportes:
            trabajos += [lector.trabajo_primeras(s.ruta), trabajo_firmas(lector, s.ruta)]
        if _pdes(v.f):
            trabajos.append(lector.trabajo_pde(_pdes(v.f)))
        if _fev(v.f):
            trabajos.append(lector.trabajo_completo(_fev(v.f)))
    lector.precargar(trabajos, avisar, "Lectura de los PDF", leer=leer)
    if not lector.puede_releer:
        return
    # La segunda mirada, con las mismas condiciones de la revisión previa: el soporte donde
    # no aparece el documento del paciente y el PDE donde faltó algo del RIPS.
    trabajos = []
    for v in con:
        rips = _rips_leido(v.f)
        if rips is None:
            continue
        pacientes = sorted({str(u["doc"]).strip() for u in rips["usuarios"] if u["doc"]})
        for s in v.f.soportes:
            dato = lector.cache.datos.get(lector.trabajo_primeras(s.ruta)[0])
            if (pacientes and isinstance(dato, dict) and not dato.get("error")
                    and dato.get("paginas") and not rpn._trae_paciente(dato["texto"], pacientes)):  # fmt: skip
                trabajos.append(lector.trabajo_con_ocr(s.ruta))
        pdes = _pdes(v.f)
        texto = lector.cache.datos.get(lector.trabajo_pde(pdes)[0]) if pdes else None
        if isinstance(texto, str):
            servicios = cae.servicios_del_rips(rips)
            esperadas = {s["aut9"] for s in servicios if s["aut9"]}
            registros = cae.leer_autorizaciones_pde(texto, esperadas) if texto else []
            halladas = {r["aut"] for r in registros if r["aut"]}
            if esperadas - halladas or any(r["aut"] and not r["servicios"] for r in registros):
                trabajos += [lector.trabajo_pde(pdes, n) for n in cae.RELECTURAS]
    lector.precargar(trabajos, avisar, "Segunda mirada (OCR más fino)", leer=leer)


# ─── Los 8 puntos de la Hoja2 ────────────────────────────────────────────────


def leer_afiliacion(texto: str) -> dict:
    """{'tipo', 'categoria', 'regimenes'} del PDE. Solo se copian las palabras del tipo y
    del régimen, nunca el resto del renglón (trae el nombre del paciente)."""
    plano = rpn._plano(texto)
    tipo = categoria = ""
    for m in _RE_ROTULO_TIPO.finditer(plano):
        valor = _RE_VALOR_TIPO.search(plano[m.end() : m.end() + 120])
        if valor:
            tipo = re.sub(r"\s+", " ", valor.group(1))
            categoria = re.sub(r"\s+", "", valor.group(2) or "")
            break
    if not categoria:
        for m in _RE_ROTULO_CATEGORIA.finditer(plano):
            valor = _RE_VALOR_CATEGORIA.match(plano[m.end() : m.end() + 40])
            if valor:
                categoria = re.sub(r"\s+", "", valor.group(1))
                break
    regimenes: Counter = Counter()
    for rx in _RE_REGIMEN:
        for m in rx.finditer(plano):
            regimenes[m.group(1)] += 1
    return {"tipo": tipo, "categoria": categoria, "regimenes": regimenes}


def _regimen_excel(texto: str) -> str:
    plano = rpn._plano(texto)
    return next((r for r in ("SUBSIDIADO", "CONTRIBUTIVO") if r in plano), "")


def _tipos_usuario(crudo) -> list[str]:
    if not isinstance(crudo, dict):
        return []
    tipos = {str(u.get("tipoUsuario") or "").strip() for u in crudo.get("usuarios") or []
             if isinstance(u, dict)}  # fmt: skip
    return sorted(t for t in tipos if t)


def extras_rips(crudo) -> list[dict]:
    """Lo que ade.leer_rips no guarda de cada servicio (la modalidad y el tipo de otro
    servicio), en su mismo orden: usuario por usuario y grupo por grupo."""
    out: list[dict] = []
    if not isinstance(crudo, dict):
        return out
    for u in crudo.get("usuarios") or []:
        if not isinstance(u, dict):
            continue
        servicios = u.get("servicios") or {}
        if not isinstance(servicios, dict):
            continue
        for grupo in ade._SERVICIOS_JSON:
            for s in servicios.get(grupo) or []:
                if not isinstance(s, dict):
                    continue
                cod = (
                    s.get("codProcedimiento") or s.get("codConsulta") or s.get("codTecnologiaSalud")
                )
                out.append({"grupo": grupo, "cod": str(cod or "").strip(),
                            "modalidad": str(s.get("modalidadGrupoServicioTecSal") or "").strip(),
                            "tipo_os": str(s.get("tipoOS") or "").strip()})  # fmt: skip
    return out


def con_extras(servicios: list[dict], extras: list[dict]) -> list[tuple[dict, dict]]:
    """Cada servicio del cruce con sus extras: por orden, y si el orden no cuadra (no debería),
    por grupo y código."""
    if len(servicios) == len(extras) and all(
        s["grupo"] == e["grupo"] and s["cod"] == e["cod"]
        for s, e in zip(servicios, extras, strict=True)
    ):
        return list(zip(servicios, extras, strict=True))
    libres: dict[tuple, list[dict]] = defaultdict(list)
    for e in extras:
        libres[(e["grupo"], e["cod"])].append(e)
    pares = []
    for s in servicios:
        cola = libres[(s["grupo"], s["cod"])]
        pares.append((s, cola.pop(0) if cola else {}))
    return pares


def es_domiciliaria(s: dict, extra: dict, catalogo: dict) -> bool:
    if extra.get("modalidad") == MODALIDAD_DOMICILIARIA:
        return True
    nombres = [s.get("nombre", ""), *catalogo.get(cae._norm_cod(s.get("cod")), ())]
    return any("DOMICILI" in rpn._plano(n) for n in nombres)


def es_dispositivo(s: dict, extra: dict) -> bool:
    if s.get("grupo") != "otrosServicios" or rpn.es_estancia(s):
        return False
    return extra.get("tipo_os") == TIPO_OS_DISPOSITIVO or str(s.get("cod", "")).upper().startswith(
        "FMQ"
    )


def _codigos(servicios: list[dict], maximo: int = 5) -> str:
    codigos = list(dict.fromkeys(str(s.get("cod") or "?") for s in servicios))
    if len(codigos) <= maximo:
        return ", ".join(codigos)
    return ", ".join(codigos[:maximo]) + f" y {len(codigos) - maximo} código(s) más"


def resumen_del_cruce(servicios: list[dict], que: str) -> str:
    """Cómo quedaron en el cruce los servicios de un punto, contados por cómo quedaron:
    «25 dispositivo(s). SIN AUTORIZACIÓN EN EL RIPS: 25 (FMQ0535, … y 14 código(s) más)».
    El detalle de cada renglón va en la hoja DOMICILIARIA Y FMQ."""
    estados = Counter(s.get("estado") or "?" for s in servicios)
    partes = []
    for estado, n in sorted(estados.items(), key=lambda x: (x[0] == cae.OK, -x[1], x[0])):
        if estado == cae.OK:
            partes.append(f"cuadran con el PDE: {n}")
        else:
            iguales = [s for s in servicios if (s.get("estado") or "?") == estado]
            partes.append(f"{estado}: {n} ({_codigos(iguales)})")
    return f"{len(servicios)} {que}. " + "; ".join(partes)


def veredicto_tipo(tipo: str, firmas: dict[str, list[int]], hay_texto: bool) -> dict:
    """Si lo que dice el PDF concuerda con el tipo de su nombre. Solo dice «parece de otro
    tipo» cuando el PDF no trae ninguna palabra de su tipo y sí dos o más de otro."""
    puntos = {t: len(i) for t, i in firmas.items()}
    # El de más palabras primero; si empatan, por orden alfabético (siempre el mismo orden).
    otros = sorted(
        ((n, t) for t, n in puntos.items() if t != tipo and n), key=lambda x: (-x[0], x[1])
    )
    mejor = otros[0] if otros else (0, "")
    base = {"propio": puntos.get(tipo, 0), "otro": mejor[1], "otro_puntos": mejor[0]}
    if not hay_texto:
        return {**base, "veredicto": NO_SE_LEYO}
    if tipo not in FIRMAS:
        return {**base, "veredicto": SIN_PALABRAS}
    if base["propio"]:
        return {**base, "veredicto": CONCUERDA}
    if mejor[0] >= 2:
        empatados = [t for n, t in otros if n == mejor[0]]
        return {**base, "veredicto": f"PARECE {' O '.join(empatados)}"}
    return {**base, "veredicto": NO_SE_SABE}


def _quitar_lo_de_radicar(v: Verificacion) -> None:
    """Lo que solo cuenta para radicar en FACTRAMED no va: la fecha de corte del portal y el
    RIPS en .txt (el robot sube la copia .json). Tampoco «es de otra factura» cuando el JSON
    trae el mismo número escrito distinto (HUS0000478543 y HUS478543): solo se tomaron los
    JSON con ese número (`armar_factura`), así que la diferencia es de forma y va en Notas."""
    f = v.f
    tomados = {p.name for p in f.rips + f.cuv}
    quedan = []
    for h in f.hallazgos:
        if h.tipo in SOLO_PARA_RADICAR:
            continue
        if h.tipo in (rpn.RIPS_DE_OTRA, rpn.CUV_DE_OTRA) and h.archivo in tomados:
            v.notas.append(f"{h.detalle} Es el mismo número ({v.norm}), escrito distinto.")
            continue
        quedan.append(h)
    f.hallazgos = quedan


def _registros_sin_rips(texto: str) -> list[dict]:
    """Las autorizaciones del PDE cuando no hay RIPS para cruzar (como la revisión previa:
    la hoja del Anexo 3 no es una autorización)."""
    registros = cae.leer_autorizaciones_pde(texto, set())
    solicitudes = {(a, n) for a, n, h in cae.hojas_de(texto) if cae._RE_SOLICITUD.search(h)}
    return [r for r in registros if r["aut"] or (r["archivo"], r["hojas"][0]) not in solicitudes]


def _rips_sin_usar(f: rpn.Factura) -> str:
    """Por qué no hay RIPS para cruzar (el mismo hallazgo rojo lo dice en HALLAZGOS)."""
    if not f.rips:
        return "no hay RIPS de la factura en la carpeta"
    if len(f.rips) > 1:
        return f"hay {len(f.rips)} RIPS de la factura: no se sabe cuál usar"
    return "el RIPS no se pudo leer"


def revisar_puntos(v: Verificacion, lector: rpn.Lector) -> None:
    """Lo de cada punto de la Hoja2, después de la revisión previa (`rpn.revisar_factura`)."""
    f = v.f
    # La revisión previa deja el total del RIPS solo si lo pudo usar (uno solo, legible).
    crudo = f.datos["json"].get(f.rips[0]) if "total_rips" in f.datos else None
    pdes = [s.ruta for s in f.soportes if s.tipo == "PDE" and not s.error]
    texto_pde = lector.pde(pdes) if pdes else ""
    otras = (
        [lector.cache.datos.get(lector.trabajo_pde(pdes, n)[0]) for n in cae.RELECTURAS]
        if pdes
        else []
    )
    texto_todo = "\n".join([texto_pde, *[t for t in otras if isinstance(t, str)]])
    if pdes and not f.registros and texto_pde and not f.servicios:
        f.registros = _registros_sin_rips(texto_pde)
    _punto_1(v, pdes, texto_todo, crudo)
    _punto_2(v, lector, pdes, texto_todo)
    _punto_3(v, pdes, crudo)
    _punto_4(v, crudo)
    _puntos_5_y_6(v, crudo)
    _puntos_7_y_8(v, lector)
    _valor_y_envio(v)
    orden = {rpn.ROJO: 0, rpn.AMARILLO: 1, rpn.INFO: 2}
    f.hallazgos.sort(key=lambda h: orden.get(h.nivel, 3))


def _punto_1(v: Verificacion, pdes: list[Path], texto: str, crudo) -> None:
    f = v.f
    auts = sorted({r["aut"] for r in f.registros if r["aut"]})
    if auts:
        v.puntos["aut"] = ", ".join(auts)
    else:
        v.puntos["aut"] = "no se leyó ninguna (mírelo a ojo)" if pdes else "no hay PDE"
    afi = (
        leer_afiliacion(texto)
        if texto.strip()
        else {"tipo": "", "categoria": "", "regimenes": Counter()}
    )
    regs = sorted(afi["regimenes"])
    del_pde = regs[0] if len(regs) == 1 else ""
    tipos = _tipos_usuario(crudo)
    del_rips = {REGIMEN_DEL_TIPO_USUARIO.get(t, "") for t in tipos}
    del_rips_uno = next(iter(del_rips)) if len(del_rips) == 1 else ""
    del_excel = _regimen_excel(v.regimen)
    partes = []
    if afi["tipo"]:
        partes.append(afi["tipo"] + (f" ({afi['categoria']})" if afi["categoria"] else ""))
    elif pdes:
        partes.append("tipo de afiliado: no se leyó en el PDE")
    pde_txt = del_pde or (" y ".join(regs) + " (los dos)" if regs else "no se leyó")
    rips_txt = ", ".join(f"tipo de usuario {t}" + (f" ({REGIMEN_DEL_TIPO_USUARIO[t].lower()})"
                                                    if t in REGIMEN_DEL_TIPO_USUARIO else "")
                         for t in tipos) or "sin tipo de usuario"  # fmt: skip
    partes.append(f"régimen: Excel {v.regimen or '?'}, PDE {pde_txt if pdes else 'sin PDE'},"
                  f" RIPS {rips_txt}")  # fmt: skip
    conocidos = {
        n: r for n, r in (("Excel", del_excel), ("PDE", del_pde), ("RIPS", del_rips_uno)) if r
    }
    if len(set(conocidos.values())) > 1:
        partes.append("NO CUADRA")
        anotar(f, rpn.AMARILLO, REGIMEN_DISTINTO,
               "; ".join(f"{n}: {r}" for n, r in conocidos.items()) + ". Lo propuso Claude: Yesid"
               " no pidió compararlo; se avisa porque el régimen define a quién se cobra.",
               ", ".join(p.name for p in pdes))  # fmt: skip
    v.puntos["afiliado"] = "; ".join(partes)


def _punto_2(v: Verificacion, lector: rpn.Lector, pdes: list[Path], texto_pde: str) -> None:
    fuentes: list[tuple[str, str]] = []
    if texto_pde.strip():
        fuentes.append((", ".join(p.name for p in pdes), texto_pde))
    for s in v.f.soportes:
        if s.tipo == "PDE" or s.error:
            continue
        dato = lector.cache.datos.get(lector.trabajo_primeras(s.ruta)[0])
        if isinstance(dato, dict) and dato.get("texto"):
            fuentes.append((s.ruta.name, dato["texto"]))
    for archivo, texto in fuentes:
        sat = ade.validacion_sat(texto)
        if not sat["es_sat"]:
            continue
        v.puntos["sat"] = f"{ade.texto_validacion_sat(sat)} (en {archivo})"
        if sat["exitoso"]:
            anotar(v.f, rpn.INFO, SAT_EXITOSO, v.puntos["sat"], archivo)
        else:
            anotar(v.f, rpn.AMARILLO, SAT_SIN_EXITO, v.puntos["sat"], archivo)
        return
    v.puntos["sat"] = "No: no se halló el SAT en el PDE ni en las 3 primeras hojas de los soportes"


def _punto_3(v: Verificacion, pdes: list[Path], crudo) -> None:
    f = v.f
    if crudo is None:
        v.puntos["cruce"] = f"no se cruza: {_rips_sin_usar(f)}"
        return
    if not pdes:
        v.puntos["cruce"] = "sin PDE: no se cruza"
        return
    con_aut = [s for s in f.servicios if s.get("aut9")]
    sin_aut = [s for s in f.servicios if not s.get("aut9")]
    if not con_aut:
        texto = "el RIPS no trae números de autorización"
    else:
        buenos = sum(s.get("estado") == cae.OK for s in con_aut)
        malos = Counter(s.get("estado") for s in con_aut if s.get("estado") != cae.OK)
        if malos:
            texto = (f"{buenos} de {len(con_aut)} servicios con número de autorización cuadran con"
                     " el PDE (no cuadran: "
                     + "; ".join(f"{k}: {n}" for k, n in malos.most_common()) + ")")  # fmt: skip
        elif len(con_aut) == 1:
            texto = "el servicio con número de autorización cuadra con el PDE"
        else:
            texto = f"los {len(con_aut)} servicios con número de autorización cuadran con el PDE"
    if sin_aut:
        texto += f"; {len(sin_aut)} sin número de autorización en el RIPS"
    sin_usar = [h for h in f.hallazgos if h.tipo == cae.PDE_SIN_USAR]
    if sin_usar:
        texto += f"; {len(sin_usar)} autorización(es) del PDE que el RIPS no usa"
    paciente = {s.paciente for s in f.soportes if s.tipo == "PDE" and s.paciente}
    if any(h.tipo == cae.OTRO_PACIENTE for h in f.hallazgos):
        texto += ". EL PDE ES DE OTRO PACIENTE"
    elif paciente & {"sí", "sí, con OCR"}:
        texto += ". El PDE trae el documento del paciente del RIPS"
    elif paciente:
        texto += ". En las 3 primeras hojas del PDE no se leyó el documento del paciente"
    v.puntos["cruce"] = texto


def _punto_4(v: Verificacion, crudo) -> None:
    f = v.f
    if crudo is None:
        v.puntos["estancia"] = f"no se revisa: {_rips_sin_usar(f)}"
        return
    if not f.estancia:
        v.puntos["estancia"] = "no cobra estancia"
        return
    partes = []
    for e in f.estancia:
        cobrados, autorizados = e["cobrados"], e["autorizado_pde"]
        texto = (f"{e['codigo']}: cobra {cae._num(cobrados)} día(s), el PDE autoriza"
                 f" {cae._num(autorizados)}")  # fmt: skip
        if abs(cobrados - autorizados) > 1e-9:
            texto += f" → DIFERENCIA de {cae._num(abs(cobrados - autorizados))}"
        # Por qué no pasan los días que el cruce no dio por buenos (sin número, más días de
        # los autorizados, otra autorización…), con su valor (la hoja ESTANCIA trae el detalle).
        malas: Counter = Counter()
        for s in f.servicios:
            if (rpn.es_estancia(s) and cae._norm_cod(s.get("cod")) == e["codigo"]
                    and s.get("estado") != cae.OK):  # fmt: skip
                malas[s.get("estado") or "?"] += s.get("cant") or 0
        if malas:
            texto += (" (en el cruce: "
                      + "; ".join(f"{k}: {cae._num(n)} día(s)" for k, n in malas.most_common())
                      + f"; {rpn._pesos(e['valor_sin'])})")  # fmt: skip
        partes.append(texto)
        ya_dicho = any(h.nivel == rpn.ROJO and e["codigo"] in h.detalle for h in f.hallazgos)
        if cobrados > autorizados + 1e-9 and not ya_dicho:
            anotar(f, rpn.AMARILLO, ESTANCIA_DE_MAS,
                   f"{e['codigo']}: el RIPS cobra {cae._num(cobrados)} día(s) y el PDE autoriza"
                   f" {cae._num(autorizados)} ({e['autorizaciones']}).")  # fmt: skip
    v.puntos["estancia"] = "; ".join(partes)


def _puntos_5_y_6(v: Verificacion, crudo) -> None:
    f = v.f
    if crudo is None:
        v.puntos["domiciliaria"] = v.puntos["fmq"] = f"no se revisa: {_rips_sin_usar(f)}"
        return
    catalogo = cae._catalogo()
    domiciliarias, dispositivos = [], []
    for s, extra in con_extras(f.servicios, extras_rips(crudo)):
        if es_domiciliaria(s, extra, catalogo):
            domiciliarias.append((s, extra))
        elif es_dispositivo(s, extra):
            dispositivos.append((s, extra))
    for que, lista in (
        ("ATENCIÓN DOMICILIARIA", domiciliarias),
        ("DISPOSITIVO (FMQ)", dispositivos),
    ):
        for s, extra in lista:
            nombre = s.get("nombre") or next(
                iter(catalogo.get(cae._norm_cod(s.get("cod")), ())), ""
            )
            v.especiales.append({"que": que, "grupo": s["grupo"], "cod": s["cod"], "nombre": nombre,
                                 "modalidad": extra.get("modalidad", ""), "tipo_os": extra.get("tipo_os", ""),
                                 "cant": s.get("cant"), "aut": s.get("aut9") or s.get("autoriz") or "",
                                 "estado": s.get("estado", ""), "detalle": s.get("detalle", "")})  # fmt: skip
    v.puntos["domiciliaria"] = (
        resumen_del_cruce([s for s, _e in domiciliarias], "atención(es) domiciliaria(s)")
        if domiciliarias
        else "no hay"
    )
    v.puntos["fmq"] = (
        resumen_del_cruce([s for s, _e in dispositivos], "dispositivo(s)")
        if dispositivos
        else "no hay"
    )


def _puntos_7_y_8(v: Verificacion, lector: rpn.Lector) -> None:
    f = v.f
    if not f.soportes:
        v.puntos["tipos"] = v.puntos["tipificacion"] = "sin PDF"
        return
    cuenta = Counter(s.tipo or "(sin tipo)" for s in f.soportes)
    v.puntos["tipos"] = (", ".join(t + (f" ({n})" if n > 1 else "") for t, n in sorted(cuenta.items()))
                         + f" — {len(f.soportes)} PDF")  # fmt: skip
    del_nombre = {rpn.NOMBRE_MALO, rpn.NIT_MALO, rpn.TIPO_DESCONOCIDO}
    por_mirar = []
    bien = 0
    for s in f.soportes:
        nombre_mal = [
            h.tipo for h in f.hallazgos if h.tipo in del_nombre and h.archivo == s.ruta.name
        ]
        primeras = lector.cache.datos.get(lector.trabajo_primeras(s.ruta)[0])
        texto_ocr = primeras.get("texto", "") if isinstance(primeras, dict) else ""
        todo = firmas_pdf(lector, s.ruta)
        firmas = {t: sorted(set(todo.get("firmas", {}).get(t, [])) | set(i))
                  for t, i in firmas_de(texto_ocr).items()}  # fmt: skip
        hay_texto = bool(todo.get("hay_texto")) or bool(texto_ocr.strip())
        ver = (
            veredicto_tipo(s.tipo, firmas, hay_texto)
            if s.tipo
            else {"veredicto": "SIN TIPO EN EL NOMBRE", "propio": 0, "otro": "", "otro_puntos": 0}
        )
        v.tipificacion.append({"archivo": s.ruta.name, "tipo": s.tipo, **ver,
                               "nombre": "; ".join(nombre_mal) or "bien"})  # fmt: skip
        if ver["veredicto"].startswith("PARECE"):
            por_mirar.append(f"{s.ruta.name} {ver['veredicto'].lower()}")
            anotar(f, rpn.AMARILLO, PARECE_OTRO_TIPO,
                   f"{s.ruta.name}: no trae ninguna palabra de un {s.tipo} y sí"
                   f" {ver['otro_puntos']} de un {ver['otro']}. Lo propuso Claude: se mira a ojo.",
                   s.ruta.name)  # fmt: skip
        elif nombre_mal:
            por_mirar.append(f"{s.ruta.name}: {', '.join(nombre_mal).lower()}")
        else:
            bien += 1
    v.puntos["tipificacion"] = f"bien {bien} de {len(f.soportes)}" + (
        "; por mirar: " + "; ".join(por_mirar[:6]) if por_mirar else ""
    )
    if len(por_mirar) > 6:
        v.puntos["tipificacion"] += f"; y {len(por_mirar) - 6} más (hoja TIPIFICACIÓN)"


def _valor_y_envio(v: Verificacion) -> None:
    f = v.f
    if v.envio_norm and v.paquete is not None:
        m = ade._RE_ENV.match(v.paquete.name)
        if not (m and m.group(1).lstrip("0") == v.envio_norm):
            anotar(f, rpn.AMARILLO, OTRO_ENVIO,
                   f"El Excel dice envío {v.envio} y la factura se halló en {v.paquete}.")  # fmt: skip
    if not v.valor:
        return
    rips, mod = f.datos.get("total_rips"), f.datos.get("moderador_rips", 0.0)
    fev = f.datos.get("total_fev")
    valores = [x for x in (rips, (rips - mod) if rips is not None and mod else None, fev) if x]
    if valores and all(abs(v.valor - x) > 1 for x in valores):
        partes = [f"el Excel dice {rpn._pesos(v.valor)}"]
        if rips is not None:
            partes.append(f"el RIPS suma {rpn._pesos(rips)}"
                          + (f" ({rpn._pesos(mod)} de cuota moderadora o copago)" if mod else ""))  # fmt: skip
        if fev:
            partes.append(f"la FEV dice {rpn._pesos(fev)}")
        anotar(f, rpn.AMARILLO, VALOR_DISTINTO,
               "; ".join(partes) + ". Lo propuso Claude: se avisa para comprobar que el paquete"
               " es el de la factura.")  # fmt: skip


# ─── La revisión de todas ────────────────────────────────────────────────────


def revisar_todas(vs: list[Verificacion], lector: rpn.Lector, avisar=print) -> None:
    con = [v for v in vs if v.f is not None]
    inicio = time.time()
    for i, v in enumerate(con, 1):
        rpn.revisar_factura(v.f, lector)
        _quitar_lo_de_radicar(v)
        revisar_puntos(v, lector)
        lector.guardar()
        pasado = time.time() - inicio
        avisar(f"    {i}/{len(con)} {v.fac}: {v.estado} ({v.f.rojos} rojo(s), {v.f.amarillos}"
               f" amarillo(s)) — faltan unos {pasado / i * (len(con) - i) / 60:.1f} min")  # fmt: skip


# ─── El Excel ────────────────────────────────────────────────────────────────

PUNTOS = (  # (clave, título de la columna)
    ("aut", "1. N° de autorización del PDE"),
    ("afiliado", "1. Tipo de afiliado y régimen"),
    ("sat", "2. ¿Afiliación por SAT?"),
    ("cruce", "3. Autorizaciones del PDE = JSON (códigos y paciente)"),
    ("estancia", "4. Días de habitación cobrados vs autorizados"),
    ("domiciliaria", "5. Consulta o atención domiciliaria vs autorizada"),
    ("fmq", "6. Dispositivos médicos (FMQ) vs autorizados"),
    ("tipos", "7. Tipos de soporte"),
    ("tipificacion", "8. ¿La tipificación concuerda con cada archivo?"),
)

LEEME = [
    "QUÉ ES: la verificación de las facturas de NUEVA EPS del Excel NUEVA_EPS_GLOSAS (hoja",
    "FACTURAS), con los 8 puntos que Yesid escribió en la Hoja2 el 16-12-2026. La hizo",
    "tools/verificar_glosas_nueva_eps.py. Solo leyó \\\\Prime y el Excel: no cambió nada.",
    "",
    "CÓMO SE LEE:",
    "- VERIFICACIÓN: una fila por factura, en el orden del Excel de Yesid (la columna «Fila»",
    "  es su renglón), con una columna por punto. El color es el de la columna Estado:",
    "  rojo = algo no cuadra en los soportes; amarillo = para mirar; verde = sin hallazgos;",
    "  gris = la factura no se halló en las carpetas de \\\\Prime.",
    "- HALLAZGOS: lo que no cuadra, con el archivo, la hoja del PDF y qué hacer.",
    "- Lo que la máquina no puede asegurar se dice: no decide si la glosa procede.",
    "",
    "LOS 8 PUNTOS (las frases de la Hoja2 y lo que se hizo con cada una):",
    "1. «NUMERO DE AUTORIZACION DEL PDE Y TIPO AFILIADO»: los números de autorización leídos",
    "   en el PDE, el tipo de afiliado (BENEFICIARIO, COTIZANTE… y el SISBEN si lo dice) y el",
    "   régimen que dicen el Excel, el PDE y el tipo de usuario del RIPS (01 a 03",
    "   contributivo, 04 subsidiado). Si no cuadran, va en amarillo (lo propuso Claude).",
    "2. «SI ES AFILIACION POR SAT»: se busca el soporte del SAT (Mi Seguridad Social) en el",
    "   PDE y en las 3 primeras hojas de cada soporte, y si dice «proceso exitoso».",
    "3. «…AUTORIZACIONES QUE ESTAN EN EL PDE SEAN LAS MISAMS DEL JSON JUNTO CON LOS CODIGOS",
    "   AUTORIZADOS Y SEAN DEL PACIENTE»: el cruce de la sección 5.15 (CA-01 y CA-02),",
    "   servicio por servicio: el número del RIPS en el PDE, con el código autorizado y la",
    "   cantidad; las del PDE que el RIPS no usa; y el documento del paciente en el PDE.",
    "4. «…DÍAS EN HABITACIÓN… DIFERENCIA CON LOS DÍAS AUTORIZADOS»: por cada código de",
    "   estancia, los días que cobra el RIPS y los que autoriza el PDE (hoja ESTANCIA).",
    "5. «…CONSULTA, O ATENCIÓN (VISITA) DOMICILIARIA… NO CORRESPONDE A LA AUTORIZADA»: los",
    "   servicios del RIPS con modalidad 03 (extramural domiciliaria) o con «domiciliaria»",
    "   en el nombre (los CUPS 8901xx), y cómo quedaron en el cruce.",
    "6. «…DISPOSITIVOS MÉDICOS U OTROS SERVICIOS FMQ… NO CORRESPONDEN A LOS AUTORIZADOS»: los",
    "   otros servicios del RIPS de tipo 01 (materiales e insumos) o con código FMQ, y cómo",
    "   quedaron en el cruce. Las hojas DOMICILIARIA Y FMQ traen el detalle de 5 y 6.",
    "7. «QUE TIPOS DE SOPORTE TIENE CAda FACTURA»: los tipos según el nombre de cada PDF.",
    "   La hoja TIPOS DE SOPORTE los cuenta por factura.",
    "8. «…LA TIPIFICACION DE LOS ARCHIVOS… Y SI CONCUERDA SEGÚN CADA ARCHIVO»: el nombre",
    "   (<TIPO>_900006037_<factura>.pdf) y lo que dice cada PDF: se buscan las palabras de",
    "   cada tipo (epicrisis, evolución, descripción quirúrgica…). Solo dice «parece de otro",
    "   tipo» si el PDF no trae ninguna palabra de su tipo y sí dos o más de otro: el resto",
    "   se mira a ojo. Lo propuso Claude; la hoja TIPIFICACIÓN trae cada PDF.",
    "",
    "LO DEMÁS (de la revisión previa de la radicación, revision_previa_nueva_eps.py):",
    "- El RIPS y el CUV de la factura, el total de la FEV contra el RIPS, y el tipo y el",
    "  número de documento del paciente en cada PDF (hojas SOPORTES y MIRAR A OJO).",
    "- No van la fecha de corte de FACTRAMED (01-09-2025) ni el aviso del RIPS en .txt:",
    "  solo cuentan para radicar.",
    "- También va en amarillo (lo propuso Claude): el valor del Excel que no cuadra con el",
    "  RIPS ni con la FEV, y la factura que no está en la carpeta ENV-… de su envío.",
    "- Los puntos 4, 5 y 6 son las glosas AU0101, AU0202 y AU0602 del catálogo del motor",
    "  (app/services/catalogo_glosas.py). Lo propuso Claude, para buscarlas fácil.",
    "",
    "DE DÓNDE SALIÓ CADA DATO:",
    "- La columna «Carpeta en Prime» dice el paquete que se usó. Si la factura estaba en",
    "  más de uno, se usó el ENV-… de su envío y las Notas dicen los otros.",
    "- Cada hallazgo dice el archivo y, cuando se sabe, la hoja del PDF.",
    "",
    "LO QUE NO SE PUEDE ASEGURAR:",
    "- Lo escaneado se lee con OCR, que puede leer mal un número: el amarillo de «no se",
    "  halló» puede ser del OCR. La letra a mano no la lee ninguna máquina.",
    "- El documento del paciente y el SAT se buscan en las 3 primeras hojas de cada PDF.",
    "- Si el PDE no se dejó leer, el cruce queda «sin verificar» y se mira a ojo.",
]


def escribir_excel(vs: list[Verificacion], salida: Path, excel: Path, carpetas: list[Path],
                   prueba: bool = False, hoy: date | None = None, avisar=print) -> Path:  # fmt: skip
    from openpyxl import Workbook

    hoy = hoy or date.today()
    salida.mkdir(parents=True, exist_ok=True)
    ruta = salida / f"VERIFICACION_GLOSAS_NUEVA_EPS_{hoy:%d%m%Y}{'_PRUEBA' if prueba else ''}.xlsx"
    wb = Workbook()
    wb.remove(wb.active)
    filas = []
    for v in vs:
        f = v.f
        primero = next((h for h in f.hallazgos if h.nivel == rpn.ROJO), None) if f else None
        filas.append([
            v.fila, v.factura, v.envio, v.regimen, v.valor,
            f.datos.get("total_rips", "") if f else "", v.estado, str(v.paquete or ""),
            *[v.puntos.get(clave, "") for clave, _t in PUNTOS],
            f.rojos if f else "", f.amarillos if f else "",
            f"{primero.tipo}: {primero.detalle}" if primero else "", "; ".join(v.notas),
        ])  # fmt: skip
    ws = rpn._hoja(wb, "VERIFICACIÓN",
                   ["Fila", "FACTURA", "ENVIO", "REGIMEN", "VALOR FACTURA", "Valor RIPS", "Estado",
                    "Carpeta en Prime", *[t for _c, t in PUNTOS], "Rojos", "Amarillos",
                    "Primer rojo", "Notas"],
                   [6, 15, 9, 13, 14, 14, 15, 40, 22, 30, 24, 45, 34, 34, 34, 26, 34, 6, 9, 60, 50],
                   filas, color_col=6, colores=COLORES)  # fmt: skip
    for fila in ws.iter_rows(min_row=2, min_col=5, max_col=6):
        for c in fila:
            c.number_format = "#,##0"
    cuenta = Counter(v.estado for v in vs)
    ws.append([])
    ws.append(["", "RESUMEN", "Facturas"])
    for estado in (CON_ROJOS, SOLO_AMARILLOS, SIN_HALLAZGOS, NO_HALLADA):
        ws.append(["", estado, cuenta.get(estado, 0)])
    ws.append(["", "Total", len(vs)])
    ws.append(["", "Excel revisado", str(excel)])
    ws.append(["", "Carpetas de \\\\Prime", "; ".join(str(c) for c in carpetas)])
    ws.append(["", "Revisado", datetime.now().strftime("%d-%m-%Y %H:%M"), "Versión", VERSION])
    rpn.hojas_de_detalle(wb, [v.f for v in vs if v.f], max_imagenes=MAX_IMAGENES)
    _hoja_tipos(wb, vs)
    rpn._hoja(wb, "TIPIFICACIÓN",
              ["Factura", "Archivo", "Tipo en el nombre", "Lo que dice el contenido",
               "Palabras de su tipo", "El otro tipo más parecido", "Palabras de ese tipo", "Nombre"],
              [14, 40, 9, 24, 10, 12, 10, 30],
              [[v.fac, t["archivo"], t["tipo"], t["veredicto"], t["propio"], t["otro"],
                t["otro_puntos"], t["nombre"]] for v in vs for t in v.tipificacion])  # fmt: skip
    rpn._hoja(wb, "DOMICILIARIA Y FMQ",
              ["Factura", "Qué es", "Grupo", "Código", "Nombre", "Modalidad", "tipoOS", "Cantidad",
               "Autorización", "Cómo quedó en el cruce", "Detalle"],
              [14, 22, 14, 12, 40, 9, 8, 9, 14, 30, 70],
              [[v.fac, e["que"], e["grupo"], e["cod"], e["nombre"], e["modalidad"], e["tipo_os"],
                e["cant"], e["aut"], e["estado"], e["detalle"]]
               for v in vs for e in v.especiales])  # fmt: skip
    rpn._hoja(wb, "NO HALLADAS",
              ["Fila", "FACTURA", "ENVIO", "FECHA DE RADICACION", "Nota"],
              [6, 16, 10, 18, 90],
              [[v.fila, v.factura, v.envio, _fecha_texto(v.fecha_radicacion), "; ".join(v.notas)
                or "no apareció en ninguna de las carpetas de \\\\Prime"]
               for v in vs if v.f is None])  # fmt: skip
    hoja = wb.create_sheet("LEEME")
    for renglon in LEEME:
        hoja.append([renglon])
    hoja.column_dimensions["A"].width = 110
    return rpn.guardar_libro(wb, ruta, avisar)


def _fecha_texto(valor) -> str:
    if isinstance(valor, (datetime, date)):
        return f"{valor:%d-%m-%Y}"
    return _celda(valor)


def _hoja_tipos(wb, vs: list[Verificacion]) -> None:
    filas = []
    for v in vs:
        if v.f is None:
            continue
        cuenta = Counter(s.tipo for s in v.f.soportes)
        otros = sum(n for t, n in cuenta.items() if t not in rpn.PREFIJOS)
        filas.append([v.fila, v.fac, *[cuenta.get(t, 0) or "" for t in rpn.PREFIJOS],
                      otros or "", len(v.f.soportes)])  # fmt: skip
    rpn._hoja(wb, "TIPOS DE SOPORTE", ["Fila", "Factura", *rpn.PREFIJOS, "Otro", "PDF"],
              [6, 14, *[6] * len(rpn.PREFIJOS), 6, 6], filas)  # fmt: skip


# ─── La corrida ──────────────────────────────────────────────────────────────


def carpeta_salida_por_defecto() -> Path:
    raiz = rpn.RAIZ_CARTERA if rpn.RAIZ_CARTERA.is_dir() else Path.home() / "Documents"
    return raiz / NOMBRE_SALIDA


def _elegir_excel(pedido: str) -> Path | None:
    if pedido:
        ruta = Path(pedido.strip().strip('"'))
        if not ruta.is_file():
            print(f"[ERROR] No encuentro el Excel: {ruta}")
            return None
        return ruta
    hallados = buscar_excel()
    if len(hallados) == 1:
        return hallados[0]
    if not hallados:
        print("[ERROR] No hallé NUEVA_EPS_GLOSAS*.xlsx en Documentos, Descargas ni el Escritorio.")
        print('        Dígame dónde está: --excel "ruta del Excel" (o arrástrelo a la ventana).')
        return None
    print("  Hallé varios Excel:")
    for i, p in enumerate(hallados, 1):
        print(f"   [{i}] {p}  ({datetime.fromtimestamp(p.stat().st_mtime):%d-%m-%Y %H:%M})")
    if not sys.stdin or not sys.stdin.isatty():
        print('[ERROR] Dígame cuál con --excel "ruta del Excel".')
        return None
    respuesta = input("  ¿Cuál reviso? (número): ").strip()
    if respuesta.isdigit() and 1 <= int(respuesta) <= len(hallados):
        return hallados[int(respuesta) - 1]
    print("[ERROR] No es ninguno de la lista.")
    return None


def correr(vs: list[Verificacion], carpetas: list[Path], salida: Path, excel: Path,
           lector: rpn.Lector, buscar_de_nuevo: bool = False, prueba: bool = False,
           avisar=print) -> Path:  # fmt: skip
    avisar("  [1/4] Buscando cada factura en \\\\Prime...")
    ubicar(vs, carpetas, salida, buscar_de_nuevo, avisar)
    halladas = [v for v in vs if v.paquete is not None]
    avisar(f"        Halladas: {len(halladas)} de {len(vs)}")
    for v in halladas:
        v.f = armar_factura(v)
    avisar("  [2/4] Leyendo los PDF...")
    leer_todo(vs, lector, avisar)
    avisar("  [3/4] Revisando cada factura...")
    revisar_todas(vs, lector, avisar)
    lector.guardar()
    avisar("  [4/4] Escribiendo el Excel...")
    return escribir_excel(vs, salida, excel, carpetas, prueba, avisar=avisar)


def construir_parser() -> argparse.ArgumentParser:
    """Las opciones de la línea de comandos (las usa también la opción 6 del lanzador)."""
    ap = argparse.ArgumentParser(description="Verifica facturas de NUEVA EPS en \\\\Prime (Hoja2).")
    ap.add_argument("--excel", default="", help="El Excel con la hoja FACTURAS.")
    ap.add_argument(
        "--carpetas", nargs="*", default=None, help="Dónde buscar (por defecto, las 11 de Yesid)."
    )
    ap.add_argument("--salida", default="", help="Dónde dejar el Excel y lo leído.")
    ap.add_argument("--limite", type=int, default=0, help="Solo las N primeras (prueba).")
    ap.add_argument("--facturas", nargs="*", default=[], help="Solo estas facturas.")
    ap.add_argument("--sin-ocr", action="store_true", help="Más rápido: no lee lo escaneado.")
    ap.add_argument("--trabajadores", type=int, default=0, help="Lecturas a la vez.")
    ap.add_argument(
        "--buscar-de-nuevo", action="store_true", help="Buscar todo otra vez en \\\\Prime."
    )
    return ap


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    ade._silenciar_mupdf()
    print("=" * 70)
    print("  VERIFICACIÓN DE GLOSAS NUEVA EPS — los 8 puntos de la Hoja2, factura por factura")
    print("=" * 70)
    excel = _elegir_excel(args.excel)
    if excel is None:
        return 2
    try:
        vs, avisos = leer_excel(excel)
    except (OSError, ValueError) as e:
        print(f"[ERROR] No pude leer {excel.name}: {e}")
        return 2
    for aviso in avisos:
        print(f"  [i] {aviso}")
    if args.facturas:
        pedidas = {ade.normalizar_factura(x) for x in args.facturas}
        vs = [v for v in vs if v.norm in pedidas]
    if args.limite:
        vs = vs[: args.limite]
    if not vs:
        print("[ERROR] No quedó ninguna factura para revisar.")
        return 2
    carpetas = [Path(c) for c in (args.carpetas or CARPETAS_PRIME)]
    salida = Path(args.salida) if args.salida else carpeta_salida_por_defecto()
    prueba = bool(args.limite or args.facturas)
    print(f"  Excel (solo se lee): {excel}")
    print(f"  Facturas: {len(vs)}" + ("  (PRUEBA)" if prueba else ""))
    print(f"  Carpetas de \\\\Prime (solo se leen): {len(carpetas)}")
    print(f"  El Excel queda en: {salida}")
    if not args.sin_ocr and not ade._lang_ocr():
        print("  [OJO] No hay OCR (Tesseract): lo escaneado queda sin leer y sale en amarillo.")
    if cae.catalogos_que_faltan():
        print("  [OJO] Falta el catálogo CUPS: la atención domiciliaria solo se reconoce por la"
              " modalidad del RIPS y su nombre.")  # fmt: skip
    trabajadores = args.trabajadores or ade._cuantos_trabajadores()
    lector = rpn.Lector(salida, ocr=not args.sin_ocr, trabajadores=trabajadores)
    try:
        ruta = correr(vs, carpetas, salida, excel, lector, args.buscar_de_nuevo, prueba)
    except KeyboardInterrupt:
        lector.cache.guardar()
        print("\n  Se detuvo. Lo leído quedó guardado: vuelva a correrlo y sigue donde iba.")
        return 130
    cuenta = Counter(v.estado for v in vs)
    print("-" * 70)
    for estado in (CON_ROJOS, SOLO_AMARILLOS, SIN_HALLAZGOS, NO_HALLADA):
        if cuenta.get(estado):
            print(f"  {estado}: {cuenta[estado]}")
    print(f"  Excel de la verificación: {ruta}")
    print("  Listo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
