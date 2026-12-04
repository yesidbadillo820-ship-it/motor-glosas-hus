"""La cobertura del plan de beneficios: ¿lo que la EPS objeta «sin cobertura» está financiado con la UPC?

LA GLOSA QUE ESTO CONTESTA. FAMISANAR objeta con CO0701 y CO0601 los
medicamentos y los insumos más corrientes de una hospitalización. El texto
real (libro del 17-11-2026, 239 grupos):

    «CO0701 Los medicamentos o APME relacionados en los soportes de cobro no
    están incluidos en la respectiva cobertura SERVICIO SIN COBERTURA OMEPRAZOL
    (FC) CAPSULA 20 MG CÓDIGO U41072-10 VALOR UNITARIO FACTURADO POR IPS$200»

    «CO0601 Los dispositivos médicos que vienen relacionados o justificados en
    los soportes de cobro no están incluidos en la respectiva cobertura
    SERVICIO SIN COBERTURA FMQ0177-1 JERINGA DESECHABLES 5ML …»

Todas iban a la IA, y la IA escribía «el servicio está incluido en el Plan de
Beneficios» sin haberlo mirado. Yesid, 24-11-2026 (G-60): «si claro revisar en
normatima que todo tenga la cobertura».

LO QUE SE MIRA, Y DE DÓNDE SALE.
- **La norma.** La Resolución 2765 del 30-12-2025 del Ministerio de Salud, que
  rige desde el 1-1-2026 (art. 113). Su Anexo 1 está en
  `app/data/pbs_res2765_2025_anexo1.json`, leído del escaneo firmado: la
  sección A1 (1.132 principios activos por su nombre), la A2 (79 subgrupos
  ATC, revisados uno por uno contra la imagen de la página), la A3 (grupos por
  criterio) y la B.
- **El código ATC de un medicamento.** La sección A2 no nombra los principios
  activos: dice «todos los del subgrupo ATC A02BC». Qué ATC tiene el omeprazol
  lo dice el INVIMA en el Código Único de Medicamentos (CUM): el código de la
  factura del HUS es el CUM («41072-10» = expediente 41072), y el expediente
  da el ATC (A02BC01). Está en `app/data/atc_cum_invima.json.gz`, de los
  cuatro conjuntos del CUM en datos.gov.co.
- **Los dispositivos médicos no van en un listado.** Los cubre el art. 53: la
  EPS debe garantizar «todos los dispositivos médicos … sin excepción,
  necesarios e insustituibles», salvo excepción expresa de la resolución. Para
  los de administrar medicamentos (jeringas, equipos de infusión, catéteres),
  además el parágrafo del art. 40.

CUÁNDO EL MOTOR LO AFIRMA (y si no, escribe la IA, como antes):
- la entidad es una EPS del régimen de salud (no la Policía, el Dispensario, el
  FOMAG, el PPL, una ARL ni una aseguradora del SOAT: tienen su propio plan);
- el servicio es de 2026 (para uno de 2025 rige la Res. 2718 de 2024, que el
  motor no tiene cargada);
- la observación dice que lo facturado no está en la cobertura, y nada más:
  si habla de la tarifa, la estancia, un paquete, el contrato, la autorización,
  el MIPRES, los soportes, la pertinencia o el SOAT, la contestación es otra;
- cada medicamento coincide letra por letra con una fila del Anexo 1 que lo
  financia sin condiciones («INCLUYE TODAS LAS CONCENTRACIONES Y FORMAS
  FARMACÉUTICAS», sin aclaración). Una fila con un uso restringido, una sal
  distinta (art. 33, parágrafo 2) o una forma exceptuada no se afirma;
- cada dispositivo es un insumo del hospital (código FMQ o AG) que no está
  entre las excepciones expresas que el motor conoce (arts. 54 y 55).
"""

from __future__ import annotations

import gzip
import json
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from pathlib import Path
from typing import Any

_DATOS = Path(__file__).resolve().parent.parent / "data"
ARCHIVO_DEL_ANEXO = "pbs_res2765_2025_anexo1.json"
ARCHIVO_DEL_INVIMA = "atc_cum_invima.json.gz"
ANIO_QUE_CUBRE = 2026

FINANCIACION_GENERAL = "INCLUYE TODAS LAS CONCENTRACIONES Y FORMAS FARMACÉUTICAS"
# 25-11-2026 (HUS0000577566, FAMISANAR, tarea 53): la fila 974, SODIO BICARBONATO,
# financia «… FORMAS FARMACÉUTICAS NO EFERVESCENTES». Lo facturado era «BICARBONATO DE
# SODIO AMP X 10 MEQ/10 ML» y lo escribió la IA, sin la fila. Una presentación
# inyectable no es efervescente: la condición se cumple con un dato de la factura.
# Solo esta condición y solo con esa prueba; las demás filas con condición siguen
# para la IA, con el dato (P-253).
FINANCIACION_NO_EFERVESCENTES = FINANCIACION_GENERAL + " NO EFERVESCENTES"
_RE_INYECTABLE = re.compile(r"\bAMP\b|\bAMPOLLAS?\b|\bINYECTABLES?\b|\bVIAL(ES)?\b")


def presentacion_inyectable(texto: Any) -> bool:
    """¿Lo facturado es inyectable (ampolla, vial, «inyectable») y no dice «efervescente»?"""
    t = normal(texto)
    return "EFERVESC" not in t and bool(_RE_INYECTABLE.search(t))


# El texto de los artículos, copiado del escaneo firmado y cotejado con la
# transcripción del normograma de la JEP (24-11-2026). Va igual en la biblioteca
# de normas (`normativa_completa`, «RESOLUCION 2765 DE 2025»).
ART_14 = (
    "LOS SERVICIOS Y TECNOLOGÍAS DE SALUD FINANCIADOS CON RECURSOS DE LA UPC, CONTENIDOS EN EL "
    "PRESENTE ACTO ADMINISTRATIVO, DEBERÁN SER GARANTIZADOS POR LAS EPS O LAS ENTIDADES QUE "
    "HAGAN SUS VECES Y LAS ENTIDADES ADAPTADAS, CON CARGO A LOS RECURSOS QUE RECIBEN PARA TAL "
    "FIN, EN TODAS LAS FASES DE LA ATENCIÓN, PARA TODAS LAS ENFERMEDADES Y CONDICIONES "
    "CLÍNICAS, SIN QUE TRÁMITES DE CARÁCTER ADMINISTRATIVO SE CONVIERTAN EN BARRERAS PARA EL "
    "ACCESO EFECTIVO AL DERECHO A LA SALUD"
)
ART_53 = (
    "EN DESARROLLO DEL PRINCIPIO DE INTEGRALIDAD ESTABLECIDO EN EL NUMERAL 1 DEL ARTÍCULO 3 "
    "DEL PRESENTE ACTO ADMINISTRATIVO, LAS EPS Y ENTIDADES ADAPTADAS DEBEN GARANTIZAR TODOS "
    "LOS DISPOSITIVOS MÉDICOS, ESTO ES, INSUMOS, SUMINISTROS Y MATERIALES, INCLUYENDO EL "
    "MATERIAL DE SUTURA, OSTEOSÍNTESIS Y DE CURACIÓN, SIN EXCEPCIÓN, NECESARIOS E "
    "INSUSTITUIBLES PARA LA PRESTACIÓN DE LOS SERVICIOS Y TECNOLOGÍAS DE SALUD FINANCIADOS "
    "CON RECURSOS DE LA UPC, EN EL CAMPO DE LA ATENCIÓN DE URGENCIAS, ATENCIÓN AMBULATORIA O "
    "ATENCIÓN CON INTERNACIÓN, SALVO QUE EXISTA EXCEPCIÓN EXPRESA PARA ELLAS EN ESTE ACTO "
    "ADMINISTRATIVO"
)
ART_40_PARAGRAFO = (
    "LOS SERVICIOS Y TECNOLOGÍAS DE SALUD FINANCIADOS CON RECURSOS DE LA UPC INCLUYEN TODO "
    "EQUIPO O DISPOSITIVO MÉDICO PARA TODA FORMA DE ADMINISTRACIÓN, COMO INFUSIÓN, PARENTERAL "
    "O ENTERAL, CONTROLADA O REGULADA, ENTRE OTRAS, DE MEDICAMENTOS FINANCIADOS CON RECURSOS "
    "DE LA UPC, TALES COMO, LAS BOMBAS DE INSULINA, JERINGAS PRE LLENADAS, CARTUCHOS O PLUMAS "
    "PRECARGADAS, DE ACUERDO CON LA PRESCRIPCIÓN MÉDICA, EJEMPLOS QUE NO SON TAXATIVOS, SINO "
    "ENUNCIATIVOS"
)
ART_33_INCISO_2 = (
    "LOS MEDICAMENTOS CONTENIDOS EN EL ANEXO 1 … DEBEN SER GARANTIZADOS DE MANERA EFECTIVA Y "
    "OPORTUNA POR LAS EPS O LAS ENTIDADES QUE HAGAN SUS VECES Y LAS ENTIDADES ADAPTADAS"
)
ART_50 = (
    "CUANDO EN EL ARTICULADO O EN EL LISTADO DE MEDICAMENTOS DEFINIDOS COMO SERVICIOS Y "
    "TECNOLOGÍAS DE SALUD FINANCIADOS CON RECURSOS DE LA UPC, SE DEFINE UN SUBGRUPO DE "
    "REFERENCIA, SE DEBEN CONSIDERAR FINANCIADOS CON RECURSOS DE LA UPC, TODOS LOS "
    "MEDICAMENTOS QUE CONTENGAN LOS PRINCIPIOS ACTIVOS PERTENECIENTES A DICHO SUBGRUPO, SEGÚN "
    "LA CLASIFICACIÓN INTERNACIONAL ATC, EN LAS CONCENTRACIONES, FORMAS FARMACÉUTICAS Y USOS "
    "QUE SE DEFINEN PARA ELLOS EN EL ANEXO 1"
)
NORMA_VIGENCIA = (
    "Resolución 2765 de 2025 del Ministerio de Salud (rige desde el 1-1-2026, art. 113)"
)
NORMA_ART_14 = "Res. 2765 de 2025, art. 14 (las EPS garantizan lo financiado con la UPC)"
NORMA_ART_33 = "Res. 2765 de 2025, art. 33 (medicamentos del Anexo 1)"
NORMA_ART_33_Y_50 = (
    "Res. 2765 de 2025, art. 33 (medicamentos del Anexo 1) y art. 50 (subgrupos ATC)"
)
NORMA_ART_53 = "Res. 2765 de 2025, art. 53 (dispositivos médicos)"
NORMA_ART_53_Y_40 = (
    "Res. 2765 de 2025, art. 53 (dispositivos médicos) y art. 40, parágrafo (dispositivos de "
    "administración)"
)
NORMA_ANEXO_1 = "Res. 2765 de 2025, Anexo 1 (medicamentos financiados con recursos de la UPC)"
#: Todas las que puede citar el escrito de cobertura. El recuadro de cada escrito lleva
#: solo las suyas (`normas_del_escrito`, P-298).
NORMAS = (NORMA_VIGENCIA, NORMA_ART_14, NORMA_ART_33_Y_50, NORMA_ART_53_Y_40, NORMA_ANEXO_1)


def normas_del_escrito(medicamentos: list, dispositivos: list) -> list[str]:
    """El recuadro «FUNDAMENTO NORMATIVO» cita lo mismo que el argumento (P-298, 03-12-2026).

    Antes citaba siempre las cinco normas: un caso de solo medicamentos citaba también los
    arts. 53 y 40 (dispositivos), y uno de solo dispositivos, los arts. 33 y 50 y el Anexo 1.
    Ahora van la vigencia (art. 113) y el art. 14, que el argumento cita siempre, y después
    solo los artículos que el argumento cita para este caso.
    """
    normas = [NORMA_VIGENCIA, NORMA_ART_14]
    if medicamentos:
        por_atc = any(p["hallazgo"].por == "atc" for p in medicamentos)
        normas.append(NORMA_ART_33_Y_50 if por_atc else NORMA_ART_33)
        normas.append(NORMA_ANEXO_1)
    if dispositivos:
        de_administracion = any(p["administracion"] for p in dispositivos)
        normas.append(NORMA_ART_53_Y_40 if de_administracion else NORMA_ART_53)
    return normas


# ── Los datos ───────────────────────────────────────────────────────────────


# ── Los anexos 2 y 3: procedimientos y laboratorio clínico (tarea 54, 03-12-2026) ──
#
# Leídos del mismo escaneo firmado con `tools/leer_anexos_res2765.py`, que corrige los
# dígitos mal leídos con el orden del anexo y la tabla CUPS, y deja cada corrección en el
# archivo. El artículo 6: los procedimientos de los anexos 2 y 3 están financiados con
# recursos de la UPC; en el Anexo 2, cada categoría con todas sus subcategorías, salvo las
# de su nota aclaratoria. Una nota que no es de «salvo» es una condición: el 90.8.8.56 del
# Anexo 3 solo está financiado «exclusivamente para SARS Cov2». Las descripciones salen del
# escaneo y pueden traer errores de lectura: para afirmar manda el código, y la descripción
# no va al escrito.
ARCHIVO_DEL_ANEXO_2 = "pbs_res2765_2025_anexo2.json"
ARCHIVO_DEL_ANEXO_3 = "pbs_res2765_2025_anexo3.json"
#: Las causales de cobertura que objetan un procedimiento con código CUPS: las consultas
#: (CO02) y los apoyos diagnósticos (CO08).
CAUSALES_DE_PROCEDIMIENTOS = ("CO02", "CO08")
_CUPS = re.compile(r"^\s*(\d{2})\.?(\d)\.?(\d)\.?(\d{2})(?![\dA-Za-z])")


@dataclass(frozen=True)
class Procedimiento:
    anexo: int  # 2 o 3
    codigo: str  # la categoría («89.7.0») o la subcategoría («90.3.8.59»), como en el anexo
    pagina: int
    financiado: bool  # False: la nota aclaratoria de su categoría lo deja por fuera
    condicion: str = ""  # la nota del anexo que lo limita («exclusivamente para SARS Cov2»)


@lru_cache(maxsize=1)
def anexo2() -> dict[str, Any]:
    with open(_DATOS / ARCHIVO_DEL_ANEXO_2, encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=1)
def anexo3() -> dict[str, Any]:
    with open(_DATOS / ARCHIVO_DEL_ANEXO_3, encoding="utf-8") as fh:
        return json.load(fh)


def codigo_cups(codigo: Any) -> str | None:
    """«897011», «89.7.0.11» o «897011-01» → «897011». None si no es un CUPS: un código
    propio del hospital («890282H», «S12101») no lo es."""
    m = _CUPS.match(str(codigo or ""))
    return "".join(m.groups()) if m else None


# «…SERVICIO SIN COBERTURA MONITORIA FETAL ANTEPARTO CÓDIGO 897011 VALOR UNITARIO…»
# (FAMISANAR, lote del 23-11-2026), sobre el texto ya pasado por `normal`.
_CUPS_EN_LA_OBSERVACION = re.compile(r"\bCODIGO\s+(\d{6})(?![\dA-Z])")


def cups_del_renglon(r: dict[str, Any]) -> tuple[str | None, bool]:
    """(CUPS, si salió de la glosa) de un renglón objetado.

    El de la factura, si es un CUPS. Si es un código propio del hospital («897011S1»,
    como lo tiene el DGH), el que la glosa nombra en su observación. No se deduce
    nada del código propio."""
    c = codigo_cups(r.get("codigo"))
    if c:
        return c, False
    m = _CUPS_EN_LA_OBSERVACION.search(normal(r.get("observacion")))
    return (m.group(1), True) if m else (None, False)


def procedimiento_en_el_plan(codigo: Any) -> Procedimiento | None:
    """Dónde está un CUPS en los anexos 2 y 3, o None si no está en ninguno."""
    c = codigo_cups(codigo)
    if not c:
        return None
    subcategoria = f"{c[:2]}.{c[2]}.{c[3]}.{c[4:]}"
    fila = anexo3()["procedimientos"].get(subcategoria)
    if fila:
        return Procedimiento(3, subcategoria, int(fila["pagina"]), True, fila.get("condicion", ""))
    categoria = subcategoria[:6]
    fila = anexo2()["categorias"].get(categoria)
    if fila:
        fuera = subcategoria in (fila.get("salvo") or {})
        return Procedimiento(
            2, categoria, int(fila["pagina"]), not fuera, fila.get("condicion", "")
        )
    return None


@lru_cache(maxsize=1)
def anexo() -> dict[str, Any]:
    with open(_DATOS / ARCHIVO_DEL_ANEXO, encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=1)
def _expedientes() -> dict[str, list]:
    with gzip.open(_DATOS / ARCHIVO_DEL_INVIMA, "rt", encoding="utf-8") as fh:
        return json.load(fh)["expedientes"]


def normal(texto: Any) -> str:
    """Mayúsculas, sin tildes, el guion como espacio y un solo espacio."""
    s = "".join(
        c
        for c in unicodedata.normalize("NFD", str(texto or "").upper())
        if unicodedata.category(c) != "Mn"
    )
    s = s.replace("-", " ").replace(",", " , ")
    return re.sub(r"\s+", " ", s).strip()


@dataclass(frozen=True)
class Fila:
    """Una fila del Anexo 1."""

    seccion: str  # «A1» o «A2»
    n: int
    nombre: str  # A1: el principio activo; A2: el nombre del subgrupo
    financiacion: str
    aclaracion: str
    pagina: int
    atc: str = ""  # solo en A2: el código del subgrupo

    @property
    def sin_condiciones(self) -> bool:
        return self.financiacion.strip() == FINANCIACION_GENERAL and not self.aclaracion.strip()

    @property
    def solo_no_efervescentes(self) -> bool:
        """La única condición de la fila es «… NO EFERVESCENTES» (hoy, solo la 974)."""
        return (
            self.financiacion.strip() == FINANCIACION_NO_EFERVESCENTES
            and not self.aclaracion.strip()
        )

    def cita(self) -> str:
        """La fila como se nombra en el escrito, sin comillas: el control de citas
        solo conoce los artículos, y el número de la fila basta para comprobarla en
        el PDF. Sin la página: el control de folios la toma por un folio del
        expediente («FOLIO_INVENTADO»); va en la nota para el auditor. Solo se
        nombran filas sin condiciones."""
        if self.seccion == "A2":
            return (
                f"ANEXO 1, SECCIÓN A2, N.° {self.n}: TODOS LOS PRINCIPIOS "
                f"ACTIVOS DEL SUBGRUPO DE REFERENCIA ATC {self.atc} ({self.nombre}), EN TODAS LAS "
                "CONCENTRACIONES Y FORMAS FARMACÉUTICAS"
            )
        return (
            f"ANEXO 1, SECCIÓN A1, N.° {self.n}: {self.nombre}, EN TODAS "
            "LAS CONCENTRACIONES Y FORMAS FARMACÉUTICAS"
            + (" NO EFERVESCENTES" if self.solo_no_efervescentes else "")
        )


@dataclass(frozen=True)
class Hallazgo:
    """Dónde financia el Anexo 1 un medicamento de la factura, y cómo se supo."""

    fila: Fila
    por: str  # «nombre» o «atc»
    expediente: str = ""
    atc: str = ""
    descripcion_atc: str = ""


_SAL_EQUIVALE = {
    "CLORHIDRATO": ("CLORHIDRATO", "HCL"),
    "SODICA": ("SODICA", "SODICO", "SODIO", "DISODICA"),
    "SODICO": ("SODICA", "SODICO", "SODIO", "DISODICA"),
    "SULFATO": ("SULFATO",),
    "DIPROPIONATO": ("DIPROPIONATO",),
    "FOSFATO": ("FOSFATO",),
    "ACETATO": ("ACETATO",),
    "BROMHIDRATO": ("BROMHIDRATO", "HIDROBROMURO"),
    "POTASICA": ("POTASICA", "POTASICO", "POTASIO"),
    "MALEATO": ("MALEATO",),
    "TARTRATO": ("TARTRATO",),
    "SUCCINATO": ("SUCCINATO",),
    "CITRATO": ("CITRATO",),
    "VALERATO": ("VALERATO",),
    "PROPIONATO": ("PROPIONATO",),
    "MESILATO": ("MESILATO",),
    "BESILATO": ("BESILATO",),
    "FUMARATO": ("FUMARATO",),
}
_SALES = tuple(_SAL_EQUIVALE)


def _componentes(nombre_normal: str) -> list[str]:
    return [p.strip() for p in nombre_normal.split("+") if p.strip()]


def _llave(componentes: list[str]) -> str:
    return " + ".join(sorted(componentes))


def _quitar_sal(componente: str) -> tuple[str, str]:
    """(el nombre sin la sal del final, la sal) — «TRAMADOL CLORHIDRATO» → («TRAMADOL», «CLORHIDRATO»)."""
    palabras = componente.split()
    if len(palabras) >= 2 and palabras[-1] in _SALES:
        return " ".join(palabras[:-1]), palabras[-1]
    return componente, ""


@lru_cache(maxsize=1)
def _indice_a1() -> dict[str, list[tuple[Fila, str]]]:
    """Llave de nombre (componentes en orden) → [(fila, sal que exige o "")]."""
    indice: dict[str, list[tuple[Fila, str]]] = {}

    def poner(llave: str, fila: Fila, sal: str = "") -> None:
        if llave:
            indice.setdefault(llave, []).append((fila, sal))

    for f in anexo()["a1"]:
        fila = Fila(
            "A1", f["n"], f["principio_activo"], f["financiacion"], f["aclaracion"], f["pagina"]
        )
        nombre = normal(f["principio_activo"])
        m = re.match(r"^(?P<base>[^()]+?)\s*\((?P<par>[^()]*)\)\s*$", nombre)
        if not m:
            comps = _componentes(nombre)
            poner(_llave(comps), fila)
            if len(comps) == 1:
                base, sal = _quitar_sal(comps[0])
                if sal:
                    poner(base, fila, sal)
            continue
        base, par = m.group("base").strip(), m.group("par").strip()
        sales = [s.strip() for s in re.split(r"\s*,\s*|\s+O\s+", par) if s.strip()]
        if sales and all(
            s in _SALES or s in ("GLUCONATO", "SACARATO", "LEVULINATO") for s in sales
        ):
            if len(sales) == 1:
                poner(base, fila, sales[0])  # «KETAMINA (CLORHIDRATO)»
            for s in sales:
                poner(f"{base} {s}", fila)  # «CALCIO (GLUCONATO, …)» → «CALCIO GLUCONATO»
        elif par.startswith("SAL "):
            poner(base, fila, par.split()[-1])  # «CEFTRIAXONA (SAL SÓDICA)»
        else:
            poner(_llave(_componentes(base)), fila)  # «LACTATO RINGER (SOLUCIÓN HARTMANN)»
            if len(par.split()) <= 3 and not re.search(r"\b(?:CON|SIN|INCLUYE|Y|O)\b", par):
                poner(par, fila)  # «COLECALCIFEROL (VITAMINA D3)» → «VITAMINA D3»
    return indice


@lru_cache(maxsize=1)
def _subgrupos() -> dict[str, Fila]:
    return {
        f["atc"]: Fila("A2", f["n"], f["subgrupo"], f["financiacion"], "", f["pagina"], f["atc"])
        for f in anexo()["a2"]
    }


# ── Los nombres de lo facturado ─────────────────────────────────────────────

_FORMA = re.compile(
    r"\b(?:TABLETAS?|TAB|CAPSULAS?|CAP|SOLUCION|SOL|AMPOLLAS?|AMP|VIAL|POLVO|SUSPENSION|SUSP|"
    r"JARABE|CREMA|UNGUENTO|GEL|GOTAS|INHALADOR|AEROSOL|BOLSA|FRASCO|SOBRE|PARCHE|OVULO|"
    r"SUPOSITORIO|JERINGA|INYECTABLE|EMULSION|ELIXIR|GRAGEAS?|X|POR|AL|USP|IV|I\.V\.|"
    r"EQUIVALENTE|PELLETS|CON\s+CUBIERTA|LIBERACION|ORAL|BASE)\b|\b\d"
)


def nombres_del_producto(texto: Any) -> list[str]:
    """Los nombres que puede tener lo facturado, de su descripción.

    «OMEPRAZOL (FC) CAPSULA 20 MG» → [«OMEPRAZOL»]; «CLORURO DE SODIO AL 0.9% USP
    (BTX) …» → [«CLORURO DE SODIO», «SODIO CLORURO», «CLORURO SODIO»]; «MCE-MORFINA
    SULFATO …» → [«MORFINA SULFATO», «MORFINA»]; «PIPERACILINA-TAZOBACTAM …» →
    [«PIPERACILINA + TAZOBACTAM»].
    """
    crudo = str(texto or "").upper()
    crudo = re.sub(r"(?<=[A-ZÁÉÍÓÚÑ]{5})-(?=[A-ZÁÉÍÓÚÑ]{5})", " + ", crudo)
    t = normal(crudo)
    t = re.sub(r"^(?:\S*\d\S*\s+)+", "", t)  # el código delante: «1C1016781004101 CEFAZOLINA»
    t = re.sub(r"^MCE\s+", "", t)  # medicamento de control especial
    t = t.split("(")[0]
    # «/» separa una combinación solo entre dos nombres, no en «MG/ML».
    t = re.sub(r"(?<=[A-Z]{4})\s*/\s*(?=[A-Z]{4})", " + ", t)
    # Cada componente de la combinación hasta su forma o su concentración:
    # «CALCIO 600 MG + VITAMINA D 200 UI TAB» → «CALCIO + VITAMINA D».
    comps = []
    for parte in t.split("+"):
        parte = _FORMA.split(parte)[0]
        parte = re.sub(r"[^A-Z0-9 ]", " ", parte)
        parte = re.sub(r"\s+", " ", parte).strip()
        if parte:
            comps.append(parte)
    t = " + ".join(comps)
    if not t:
        return []
    variantes_por_comp = []
    for comp in _componentes(t):
        vs = [comp]
        m = re.fullmatch(r"(?P<a>.+?) DE (?P<b>.+)", comp)
        if m and " DE " not in m.group("b"):
            vs.append(f"{m.group('b')} {m.group('a')}")  # CLORURO DE SODIO → SODIO CLORURO
            vs.append(f"{m.group('a')} {m.group('b')}")  # LACTATO DE RINGER → LACTATO RINGER
        base, sal = _quitar_sal(comp)
        if sal:
            vs.append(base)
        # «A.D.» es «en agua destilada»: «DEXTROSA A.D. AL 10%» es la fila 347,
        # «DEXTROSA EN AGUA DESTILADA» (25-11-2026, N02 de la batería del 14-10).
        if comp.endswith(" A D"):
            vs.append(comp[: -len(" A D")] + " EN AGUA DESTILADA")
        variantes_por_comp.append(list(dict.fromkeys(vs)))
    salida = [_llave(list(c)) for c in product(*variantes_por_comp)]
    return list(dict.fromkeys(salida))[:30]


def expediente_del_codigo(codigo: Any) -> str:
    """El expediente del CUM en el código de la factura («41072-10» → «41072»)."""
    m = re.fullmatch(r"U?(\d{3,9})-\d{1,4}", str(codigo or "").strip().upper())
    return m.group(1) if m else ""


def _del_invima(expediente: str) -> tuple[list[tuple[str, str]], list[str]]:
    datos = _expedientes().get(expediente)
    if not datos:
        return [], []
    return [(a, d) for a, d in datos[0]], list(datos[1])


def _hay_la_sal(sal: str, evidencias: list[str]) -> bool:
    equivalentes = _SAL_EQUIVALE.get(sal, (sal,))
    return any(re.search(rf"\b{e}\b", ev) for ev in evidencias for e in equivalentes)


def fila_del_medicamento(
    codigo: Any, descripcion: Any, nombre_en_la_glosa: Any = ""
) -> Hallazgo | None:
    """La fila del Anexo 1 que financia el medicamento, o None si no se puede afirmar.

    Primero por el nombre (sección A1: el principio activo, letra por letra, con
    la sal cuando la fila la exige). Si no está, por el ATC del CUM (sección A2).
    Devuelve el hallazgo aunque la fila tenga condiciones: `Fila.sin_condiciones`
    dice si se puede afirmar sin más.
    """
    expediente = expediente_del_codigo(codigo)
    atcs, principios = _del_invima(expediente) if expediente else ([], [])
    evidencias = [normal(x) for x in (descripcion, nombre_en_la_glosa, *principios) if x]
    candidatos: list[str] = []
    for fuente in (nombre_en_la_glosa, descripcion):
        candidatos.extend(nombres_del_producto(fuente))
    candidatos = list(dict.fromkeys(candidatos))

    indice = _indice_a1()
    encontradas: dict[int, Fila] = {}
    for c in candidatos:
        for fila, sal in indice.get(c, []):
            if not sal or _hay_la_sal(sal, evidencias):
                encontradas[fila.n] = fila
    if len(encontradas) == 1:
        return Hallazgo(next(iter(encontradas.values())), "nombre")
    if len(encontradas) > 1:
        return None  # dos filas distintas: no se adivina

    # Por el ATC del INVIMA, si el expediente es de verdad este medicamento.
    if not atcs:
        return None
    palabras = {w for c in candidatos for w in c.replace("+", " ").split() if len(w) >= 5}
    subgrupos = _subgrupos()
    for atc, desc in atcs:
        texto_invima = normal(" ".join([desc, *principios]))
        if not palabras or not any(re.search(rf"\b{w}", texto_invima) for w in palabras):
            continue
        for largo in (5, 4):
            fila = subgrupos.get(atc[:largo])
            if fila:
                return Hallazgo(fila, "atc", expediente, atc, desc)
    return None


# ── Los dispositivos médicos ────────────────────────────────────────────────

_CODIGO_DE_INSUMO = re.compile(r"^(?:FMQ|AG)\d", re.IGNORECASE)
# Las excepciones expresas de la resolución que el motor conoce: art. 54,
# parágrafo (lentes) y art. 55, parágrafo 2 (ayudas técnicas).
_EXCEPCION_EXPRESA = re.compile(
    r"LENTES?\s+DE\s+CONTACTO|LIQUIDOS?\s+PARA\s+LENTES|PELICULAS?\s+ESPECIAL|FILTROS?\s+O\s+COLOR|"
    r"SILLAS?\s+DE\s+RUEDAS|PLANTILLAS?|ZAPATOS?\s+ORTOPEDIC"
)
_DE_ADMINISTRACION = re.compile(
    r"JERINGA|AGUJA|CATETER\s+INTRAVENOSO|CATETER\s+VENOSO|EQUIPO\s+DE\s+(?:BOMBA|INFUSION|"
    r"ADMINISTRACION|VENOCLISIS|MACROGOTEO|MICROGOTEO)|BURETROL|EXTENSION|EXTENCION|"
    r"LLAVE\s+DE\s+TRES\s+VIAS|ADMINISTRACION\s+DE"
)


def es_insumo(codigo: Any, descripcion: Any) -> bool:
    return bool(_CODIGO_DE_INSUMO.match(str(codigo or "").strip()))


def excepcion_expresa(descripcion: Any) -> bool:
    return bool(_EXCEPCION_EXPRESA.search(normal(descripcion)))


def es_de_administracion(descripcion: Any) -> bool:
    return bool(_DE_ADMINISTRACION.search(normal(descripcion)))


# ── La glosa ────────────────────────────────────────────────────────────────

_SIN_COBERTURA = re.compile(
    r"NO\s+ESTAN?\s+INCLUID[OA]S?\s+EN\s+LA\s+RESPECTIVA\s+COBERTURA|SIN\s+COBERTURA|"
    r"NO\s+(?:TIENEN?|CUENTAN?\s+CON)\s+COBERTURA|NO\s+CUBIERT[OA]S?\s+POR\s+EL\s+PLAN"
)
_HABLA_DE_OTRA_COSA = re.compile(
    r"TARIFA|ESTANCIA|PAQUETE|CONTRATO|PACTAD|MIPRES|AUTORIZ|PERTINEN|SOPORTE|SOAT|TOPE|ADRES|"
    r"ACCIDENTE|DUPLIC|CANTIDAD|INCLUID[OA]S?\s+(?:DENTRO\s+)?(?:EN|DE)\s+(?:LA|EL|LOS|LAS)\s+"
    r"(?!RESPECTIVA)|NO\s+PBS|EXCLUID|PRESUPUESTO|MAXIMO"
)
_NOMBRE_EN_LA_OBSERVACION = re.compile(
    r"SIN\s+COBERTURA\s+(?P<nombre>.+?)\s+CODIGO\b", re.IGNORECASE
)


# La definición del Manual Único de Glosas que la entidad copia después del
# código (CO06 y CO07): habla de «los soportes de cobro», y eso no es objetar los
# soportes.
_DEFINICION_DEL_MANUAL = re.compile(
    r"(?:LOS|LAS)\s+(?:MEDICAMENTOS|DISPOSITIVOS|APOYOS\s+DIAGNOSTICOS|CONSULTAS)[^.]{0,60}?\s+"
    r"(?:RELACIONAD[OA]S|JUSTIFICAD[OA]S)"
    r"(?:\s+O\s+(?:RELACIONAD[OA]S|JUSTIFICAD[OA]S))?\s+EN\s+LOS\s+SOPORTES\s+DE\s+COBRO\s+NO\s+"
    r"ESTAN\s+INCLUID[OA]S\s+EN\s+LA\s+RESPECTIVA\s+COBERTURA"
)


def observacion_de_cobertura(observacion: Any) -> bool:
    """¿La observación dice que lo facturado no está en la cobertura, y nada más?"""
    obs = normal(observacion)
    obs = re.sub(r"VALOR\s+UNITARIO\s+FACTURADO\s+POR\s+IPS.*$", "", obs)
    con_la_definicion = bool(_DEFINICION_DEL_MANUAL.search(obs))
    resto = _DEFINICION_DEL_MANUAL.sub(" ", obs)
    # El nombre de lo objetado tampoco cuenta: «SIN COBERTURA <nombre> CODIGO <código>».
    resto = re.sub(r"(SIN\s+COBERTURA)\s+.+?\s+CODIGO\b\s*\S*", r"\1", resto)
    resto = re.sub(r"\bCO0[67]\d{2}\b", " ", resto)
    dice_que_no_cubre = con_la_definicion or bool(_SIN_COBERTURA.search(resto))
    return dice_que_no_cubre and not _HABLA_DE_OTRA_COSA.search(resto)


def nombre_en_la_observacion(observacion: Any) -> str:
    m = _NOMBRE_EN_LA_OBSERVACION.search(normal(observacion))
    return m.group("nombre").strip() if m else ""


def _pesos(valor: Any) -> str:
    from app.services.dictamen_pdf import formatear_cop

    return formatear_cop(valor)


def _respuesta_de_un_renglon(r: dict[str, Any]) -> dict[str, Any] | None:
    causal = str(r.get("causal") or "").upper()
    codigo = str(r.get("codigo") or "").strip()
    descripcion = str(r.get("descripcion") or "").strip()
    if not observacion_de_cobertura(r.get("observacion")):
        return None
    nombre_glosa = nombre_en_la_observacion(r.get("observacion"))
    if causal.startswith("CO07"):
        h = fila_del_medicamento(codigo, descripcion, nombre_glosa)
        if not h:
            return None
        # La fila «no efervescentes» se cumple con una presentación inyectable.
        no_efervescente = h.fila.solo_no_efervescentes and presentacion_inyectable(
            f"{descripcion} {nombre_glosa}"
        )
        if not h.fila.sin_condiciones and not no_efervescente:
            return None
        return {
            "tipo": "medicamento",
            "renglon": r,
            "hallazgo": h,
            "nombre": nombre_glosa or descripcion,
            "no_efervescente": no_efervescente,
        }
    if causal.startswith("CO06"):
        if not es_insumo(codigo, descripcion) or excepcion_expresa(f"{descripcion} {nombre_glosa}"):
            return None
        return {
            "tipo": "dispositivo",
            "renglon": r,
            "nombre": descripcion or nombre_glosa,
            "administracion": es_de_administracion(f"{descripcion} {nombre_glosa}"),
        }
    return None


def _lo_facturado(r: dict[str, Any]) -> str:
    """«OMEPRAZOL CAP X 20 MG, CÓDIGO 41072-10 DE LA FACTURA»."""
    descripcion = normal(r.get("descripcion")) or "EL SERVICIO FACTURADO"
    return f"{descripcion}, CÓDIGO {str(r.get('codigo') or '').strip()} DE LA FACTURA"


def _el_medicamento(p: dict[str, Any]) -> str:
    r, h = p["renglon"], p["hallazgo"]
    frase = f"{_lo_facturado(r)}, ESTÁ EN EL {h.fila.cita()}"
    if p.get("no_efervescente"):
        frase += (
            "; LO FACTURADO ES UNA PRESENTACIÓN INYECTABLE, QUE NO ES UNA FORMA FARMACÉUTICA "
            "EFERVESCENTE"
        )
    if h.por == "atc":
        frase += (
            f"; ESE CÓDIGO ES EL EXPEDIENTE {h.expediente} DEL CÓDIGO ÚNICO DE MEDICAMENTOS DEL "
            f"INVIMA, CUYO CÓDIGO ATC ES {h.atc} ({normal(h.descripcion_atc)}), DEL SUBGRUPO "
            f"{h.fila.atc}"
        )
    return frase


def escrito(
    texto_glosa: str,
    entidad: str,
    valor_objetado: Any = None,
) -> dict[str, Any] | None:
    """El escrito de cobertura para una glosa CO0601/CO0701, o None si no se puede afirmar.

    Quien llama ya comprobó que la entidad es una EPS del régimen de salud y que el
    servicio es de 2026.
    """
    from app.services.factura_de_compra import renglones_de_la_glosa

    renglones = renglones_de_la_glosa(texto_glosa)
    if not renglones or len(renglones) > 40:
        return None
    partes = [_respuesta_de_un_renglon(r) for r in renglones]
    if any(p is None for p in partes):
        return None
    medicamentos = [p for p in partes if p["tipo"] == "medicamento"]
    dispositivos = [p for p in partes if p["tipo"] == "dispositivo"]
    causales = sorted({str(r["causal"]).upper() for r in renglones})
    glosa = ("LA GLOSA " if len(causales) == 1 else "LAS GLOSAS ") + " Y ".join(causales)
    aplicada = "APLICADA" if len(causales) == 1 else "APLICADAS"
    valor = str(valor_objetado or "").strip()
    if not valor or valor in ("0", "$0", "$ 0", "$ 0.00", "$0.00"):
        total = sum(int(r.get("objetado") or 0) for r in renglones)
        valor = _pesos(total) if total else ""
    por_valor = (
        f"POR VALOR OBJETADO DE {valor}"
        if valor
        else "POR EL VALOR OBJETADO QUE CONSTA EN EL EXPEDIENTE"
    )
    varios = len(partes) > 1
    if medicamentos and dispositivos:
        lo_objetado = "LOS MEDICAMENTOS Y DISPOSITIVOS MÉDICOS FACTURADOS NO ESTÁN INCLUIDOS"
    elif medicamentos:
        lo_objetado = (
            "LOS MEDICAMENTOS FACTURADOS NO ESTÁN INCLUIDOS"
            if varios
            else "EL MEDICAMENTO FACTURADO NO ESTÁ INCLUIDO"
        )
    else:
        lo_objetado = (
            "LOS DISPOSITIVOS MÉDICOS FACTURADOS NO ESTÁN INCLUIDOS"
            if varios
            else "EL DISPOSITIVO MÉDICO FACTURADO NO ESTÁ INCLUIDO"
        )
    texto = [
        f"ESE HUS NO ACEPTA {glosa} {aplicada} POR CONCEPTO DE COBERTURA, INTERPUESTA POR "
        f"{entidad}, {por_valor}, CON LA QUE LA ENTIDAD AFIRMA QUE {lo_objetado} EN LA RESPECTIVA "
        "COBERTURA. "
        "PARA LOS SERVICIOS PRESTADOS DESDE EL 1 DE ENERO DE 2026, LOS SERVICIOS Y TECNOLOGÍAS DE "
        "SALUD FINANCIADOS CON RECURSOS DE LA UNIDAD DE PAGO POR CAPITACIÓN (UPC) SON LOS DE LA "
        "RESOLUCIÓN 2765 DEL 30 DE DICIEMBRE DE 2025 DEL MINISTERIO DE SALUD Y PROTECCIÓN SOCIAL "
        f"(ART. 113), CUYO ARTÍCULO 14 DISPONE: «{ART_14}». "
    ]
    if medicamentos:
        lista = "; ".join(_el_medicamento(p) for p in medicamentos)
        if len(medicamentos) > 1:
            texto.append(
                f"LOS MEDICAMENTOS OBJETADOS ESTÁN FINANCIADOS CON RECURSOS DE LA UPC: {lista}. "
            )
        else:
            texto.append(
                f"EL MEDICAMENTO OBJETADO ESTÁ FINANCIADO CON RECURSOS DE LA UPC: {lista}. "
            )
        texto.append(f"EL ARTÍCULO 33 DISPONE QUE «{ART_33_INCISO_2}»")
        if any(p["hallazgo"].por == "atc" for p in medicamentos):
            texto.append(f", Y EL ARTÍCULO 50, QUE «{ART_50}»")
        texto.append(". ")
    if dispositivos:
        nombres = "; ".join(_lo_facturado(p["renglon"]) for p in dispositivos)
        if len(dispositivos) > 1:
            texto.append(
                f"LOS DISPOSITIVOS MÉDICOS OBJETADOS SON INSUMOS DE LA ATENCIÓN FACTURADA: {nombres}. "
            )
        else:
            texto.append(
                f"EL DISPOSITIVO MÉDICO OBJETADO ES UN INSUMO DE LA ATENCIÓN FACTURADA: {nombres}. "
            )
        texto.append(
            "EN EL PLAN DE BENEFICIOS LOS DISPOSITIVOS MÉDICOS NO VAN EN UN LISTADO: LOS CUBRE EL "
            f"ARTÍCULO 53 DE LA MISMA RESOLUCIÓN: «{ART_53}». "
        )
        if any(p["administracion"] for p in dispositivos):
            texto.append(
                "LOS QUE SIRVEN PARA ADMINISTRAR LOS MEDICAMENTOS LOS INCLUYE, ADEMÁS, EL PARÁGRAFO "
                f"DEL ARTÍCULO 40: «{ART_40_PARAGRAFO}». "
            )
    texto.append(
        "LA ENTIDAD NO SEÑALA LA NORMA NI LA EXCEPCIÓN EXPRESA QUE DEJARÍA LO FACTURADO POR FUERA "
        "DE LA FINANCIACIÓN CON RECURSOS DE LA UPC. "
        "POR LO ANTERIOR, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO "
        f"{'DEL VALOR OBJETADO DE ' + valor if valor else 'DEL VALOR OBJETADO'}. "
        "DE PERSISTIR LA OBJECIÓN, SE INVITA A MESA DE CONCILIACIÓN DE AUDITORÍA (ART. 23 DEC. "
        "4747/2007). COMUNICACIONES: CARTERA@HUS.GOV.CO, GLOSASYDEVOLUCIONES@HUS.GOV.CO."
    )
    servicios = "; ".join(
        f"{p['renglon'].get('codigo')} {normal(p['renglon'].get('descripcion'))}".strip()
        for p in partes
    )
    filas = "; ".join(
        f"Anexo 1, {p['hallazgo'].fila.seccion}, n.° {p['hallazgo'].fila.n} (p. {p['hallazgo'].fila.pagina})"
        for p in medicamentos
    )
    return {
        "argumento": "".join(texto),
        "servicio": servicios,
        "normas": "|".join(normas_del_escrito(medicamentos, dispositivos)),
        "filas_del_anexo": filas,
        "medicamentos": len(medicamentos),
        "dispositivos": len(dispositivos),
    }


# ── Lo que la IA recibe cuando el motor no puede afirmar (P-253) ─────────────
#
# 25-11-2026. Yesid: «dale con la P-253». Cuando el escrito de cobertura no lo
# arma el motor (una fila con condición, un nombre que no coincide, una glosa que
# el motor no escribe solo), escribe la IA. Su módulo de cobertura le ordenaba
# «El servicio está incluido en el Plan de Beneficios» sin que nadie lo hubiera
# mirado. Ahora recibe, de cada servicio objetado, lo que el motor encontró, y
# solo afirma la inclusión hasta donde llega ese dato
# (`glosa_ia_prompts.con_lo_que_encontro_el_motor`).

TITULO_DEL_DATO = (
    "LO QUE EL MOTOR ENCONTRÓ EN EL PLAN DE BENEFICIOS (RESOLUCIÓN 2765 DE 2025, ANEXOS 1, 2 Y 3)"
)
REGLA_DEL_DATO = (
    "REGLA DE ESTE CASO, SOBRE LA COBERTURA:\n"
    "1. Afirma que algo está financiado con la UPC solo donde arriba dice SE PUEDE "
    "AFIRMAR, y nómbralo con su fila del Anexo 1 (sección y número), con su código o su "
    "categoría de los anexos 2 o 3, o con el artículo que se indica. No pongas el texto del "
    "Anexo entre comillas ni escribas la página.\n"
    "2. Donde dice SOLO CON ESA CONDICIÓN, escribe la condición y afírmalo solo si la "
    "glosa o la factura muestran que lo facturado la cumple. Si no consta, no lo afirmes: "
    "di que el hospital lo verificará con la entidad en la mesa de conciliación.\n"
    "3. Donde dice NO SE PUEDE AFIRMAR, no escribas que está en un anexo, ni le pongas "
    "fila, código ni categoría, ni que está cubierto. Defiéndelo sin esa afirmación: la "
    "entidad no señala la norma que lo excluya, y las exclusiones son taxativas (art. 15 "
    "de la Ley 1751 de 2015).\n"
    "4. Esto manda sobre los ejemplos y sobre cualquier otra instrucción que diga que el "
    "servicio está incluido en el Plan de Beneficios."
)


# La aclaración que solo suma financiación («ADICIONALMENTE A ESTA FINANCIACIÓN VER
# ARTÍCULO 49 DEL PRESENTE ACTO ADMINISTRATIVO», la de la fila 347, DEXTROSA EN AGUA
# DESTILADA, vista en la página 46). Entera y sola: un pedazo de otra cosa no cuenta.
_ACLARACION_QUE_SUMA = re.compile(
    r"^ADICIONALMENTE A ESTA FINANCIACI[OÓ]N VER ART[IÍ]CULOS? (?P<arts>\d+(?: Y \d+)?) DEL "
    r"PRESENTE ACTO(?: ADMINISTRATIVO)?\.?$"
)


def _articulos_que_suma(aclaracion: str) -> str:
    m = _ACLARACION_QUE_SUMA.match(aclaracion.strip())
    arts = m.group("arts") if m else ""
    return f"artículo {arts}" if " Y " not in arts else f"artículos {arts.replace(' Y ', ' y ')}"


def _donde(h: Hallazgo, codigo: str) -> str:
    fila = h.fila
    if fila.seccion == "A2":
        donde = f"Anexo 1, sección A2, n.° {fila.n} (subgrupo ATC {fila.atc}, {fila.nombre})"
    else:
        donde = f"Anexo 1, sección A1, n.° {fila.n} ({fila.nombre})"
    if h.por == "atc":
        donde += (
            f"; el código {codigo} es el expediente {h.expediente} del registro del INVIMA, "
            f"con código ATC {h.atc} ({normal(h.descripcion_atc)})"
        )
    return donde


def _sobre_el_medicamento(r: dict[str, Any], nombre_glosa: str) -> str:
    codigo = str(r.get("codigo") or "").strip()
    h = fila_del_medicamento(codigo, r.get("descripcion"), nombre_glosa)
    facturado = _lo_facturado(r)
    if h is None:
        return (
            f"- {facturado}: el motor no lo encontró en el Anexo 1 con ese nombre, ni por el "
            "código ATC de su registro en el INVIMA. NO SE PUEDE AFIRMAR que esté en el "
            "Anexo 1."
        )
    if h.fila.sin_condiciones:
        return (
            f"- {facturado}: {_donde(h, codigo)}, financiado en todas las concentraciones y "
            "formas farmacéuticas, sin aclaración. SE PUEDE AFIRMAR que está financiado con "
            "la UPC."
        )
    if h.fila.financiacion.strip() == FINANCIACION_GENERAL and _ACLARACION_QUE_SUMA.match(
        h.fila.aclaracion.strip()
    ):
        return (
            f"- {facturado}: {_donde(h, codigo)}, financiado en todas las concentraciones y "
            f"formas farmacéuticas; la aclaración de la fila solo suma financiación (remite al "
            f"{_articulos_que_suma(h.fila.aclaracion)} de la resolución) y no la limita. SE "
            "PUEDE AFIRMAR que está financiado con la UPC."
        )
    condiciones = []
    if h.fila.financiacion.strip() != FINANCIACION_GENERAL:
        condiciones.append(f"la financiación de esa fila dice: {h.fila.financiacion}")
    if h.fila.aclaracion.strip():
        condiciones.append(
            "la fila trae esta aclaración, leída del escaneo del Anexo (puede venir "
            f"incompleta): {h.fila.aclaracion}"
        )
    return (
        f"- {facturado}: {_donde(h, codigo)}; {'; '.join(condiciones)}. SE PUEDE AFIRMAR "
        "SOLO CON ESA CONDICIÓN, si lo facturado la cumple."
    )


def _sobre_el_dispositivo(r: dict[str, Any], nombre_glosa: str) -> str:
    codigo = str(r.get("codigo") or "").strip()
    descripcion = f"{r.get('descripcion') or ''} {nombre_glosa}"
    facturado = _lo_facturado(r)
    if not es_insumo(codigo, descripcion):
        return (
            f"- {facturado}: no tiene código de insumo del hospital (FMQ o AG), y el motor no "
            "lo trata como dispositivo médico. NO SE PUEDE AFIRMAR su cobertura con el "
            "artículo 53."
        )
    if excepcion_expresa(descripcion):
        return (
            f"- {facturado}: es de los dispositivos que la Resolución 2765 de 2025 exceptúa "
            "expresamente (artículo 54, parágrafo, o artículo 55, parágrafo 2). NO SE PUEDE "
            "AFIRMAR que esté cubierto."
        )
    del_40 = (
        " Sirve para administrar medicamentos: también lo incluye el parágrafo del artículo 40."
        if es_de_administracion(descripcion)
        else ""
    )
    return (
        f"- {facturado}: es un insumo del hospital. Los dispositivos médicos no van en un "
        "listado: los cubre el artículo 53 de la Resolución 2765 de 2025, salvo excepción "
        f"expresa, y este no es de las que el motor conoce.{del_40} SE PUEDE AFIRMAR que "
        "está cubierto."
    )


def _sobre_el_procedimiento(r: dict[str, Any]) -> str:
    """La línea de un procedimiento o un examen de laboratorio (CO02 y CO08, tarea 54)."""
    facturado = _lo_facturado(r)
    cups, de_la_glosa = cups_del_renglon(r)
    if de_la_glosa:
        facturado += f" (LA GLOSA LO NOMBRA CON EL CUPS {cups})"
    p = procedimiento_en_el_plan(cups)
    if p is None:
        return (
            f"- {facturado}: el motor no lo encontró por su código CUPS en los anexos 2 y 3 de "
            "la Resolución 2765 de 2025. NO SE PUEDE AFIRMAR que esté financiado con la UPC."
        )
    if p.anexo == 3:
        donde = f"está en el Anexo 3 (laboratorio clínico) con el código {p.codigo}"
    else:
        donde = (
            f"su categoría {p.codigo} está en el Anexo 2, que incluye todas las subcategorías "
            "de cada categoría, salvo las de su nota aclaratoria y las de un ámbito diferente "
            "al de salud (artículo 6, parágrafo 1)"
        )
    if not p.financiado:
        return (
            f"- {facturado}: {donde}, pero la nota aclaratoria de esa categoría lo deja por "
            "fuera. NO SE PUEDE AFIRMAR que esté financiado con la UPC."
        )
    if p.condicion:
        return (
            f"- {facturado}: {donde}, con esta nota del anexo, leída del escaneo: "
            f"{p.condicion} SE PUEDE AFIRMAR SOLO CON ESA CONDICIÓN, si lo facturado la cumple."
        )
    return (
        f"- {facturado}: {donde}. El artículo 6 de la resolución dice que los procedimientos "
        "de los anexos 2 y 3 están financiados con recursos de la UPC. SE PUEDE AFIRMAR que "
        "está financiado con la UPC."
    )


def dato_para_la_ia(texto_glosa: str) -> str:
    """Lo que el motor encontró en los anexos 1, 2 y 3 de cada servicio objetado, para la IA,
    o "" si no hay nada que decirle.

    Solo con renglones CO02, CO06, CO07 y CO08 cuya observación hable de la cobertura: si la
    entidad objeta otra cosa (la tarifa, la estancia, el MIPRES), el plan no es la
    respuesta. Quien llama comprueba que la entidad es una EPS del régimen de salud
    y que el servicio es de 2026.
    """
    from app.services.factura_de_compra import renglones_de_la_glosa

    lineas: list[str] = []
    for r in renglones_de_la_glosa(texto_glosa)[:40]:
        causal = str(r.get("causal") or "").upper()
        if not causal.startswith(("CO06", "CO07", *CAUSALES_DE_PROCEDIMIENTOS)):
            continue
        if not observacion_de_cobertura(r.get("observacion")):
            continue
        nombre_glosa = nombre_en_la_observacion(r.get("observacion"))
        if causal.startswith("CO07"):
            linea = _sobre_el_medicamento(r, nombre_glosa)
        elif causal.startswith("CO06"):
            linea = _sobre_el_dispositivo(r, nombre_glosa)
        else:
            linea = _sobre_el_procedimiento(r)
        if linea not in lineas:
            lineas.append(linea)
    if not lineas:
        return ""
    return "\n".join([TITULO_DEL_DATO, *lineas, REGLA_DEL_DATO])


def filas_que_se_le_dieron(texto_glosa: str) -> list[tuple[int, str]]:
    """Las filas del Anexo 1 (número, nombre) que `dato_para_la_ia` le da a la IA con
    «SE PUEDE AFIRMAR», con condición o sin ella. Las mismas reglas: CO07 con una
    observación de cobertura.

    25-11-2026 (HUS0000577566, tarea 55): el escrito del bicarbonato no nombró la fila
    974 que el motor le había dado a la IA. `frenos_del_escrito.filas_que_no_nombra`
    deja NO LISTO el escrito que no nombra alguna de estas.
    """
    from app.services.factura_de_compra import renglones_de_la_glosa

    filas: list[tuple[int, str]] = []
    for r in renglones_de_la_glosa(texto_glosa)[:40]:
        if not str(r.get("causal") or "").upper().startswith("CO07"):
            continue
        if not observacion_de_cobertura(r.get("observacion")):
            continue
        h = fila_del_medicamento(
            str(r.get("codigo") or "").strip(),
            r.get("descripcion"),
            nombre_en_la_observacion(r.get("observacion")),
        )
        if h is not None and (h.fila.n, h.fila.nombre) not in filas:
            filas.append((h.fila.n, h.fila.nombre))
    return filas
