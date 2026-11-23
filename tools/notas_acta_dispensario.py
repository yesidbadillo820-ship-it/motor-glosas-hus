"""notas_acta_dispensario.py — Prepara las notas crédito de un ACTA de conciliación
del Dispensario para subirlas al SIMED («Facturas Conciliadas»).

Junta en un solo paso lo que DS-23 pide para cada nota, y no deja pasar
ninguna que no cuadre con el acta:

  1. Lee el acta (la hoja ACTA del formato de conciliación): el valor que
     acepta la IPS por factura y, si el área lo anotó en una columna sin
     título a la derecha de la tabla, el número de la nota.
  2. Lee cada PDF de nota que pasó el auditor (NC277060.pdf…) y saca de su
     CONTENIDO la Nota Electrónica, el número interno («NOTA Crédito N°») y la
     factura (DS-25: el número del nombre del archivo no cuenta).
  3. Busca la carpeta de esa Nota Electrónica en el share de facturación
     electrónica y comprueba:
       - que su RIPS sea de la misma factura,
       - que el Ministerio le haya dado CUV (DS-23, paso 4; DS-24),
       - que el valor de la nota (XML) sea, al peso, lo que el acta dice que
         acepta la IPS en esa factura.
  4. Solo con todo eso en regla, arma <destino>/<NE>/ con NC_<NE>_HUS<n>.pdf,
     XML_<NE>_HUS<n>.xml (el AttachedDocument) y CUV_<NE>_HUS<n>.json (HUS
     corto, DS-23 paso 1) y la agrega a la lista que lee
     cargar_soportes_simed.py. <NE> va con el número completo, como lo tiene
     el Ministerio y como se llama la carpeta del share («NCDGH338192»): lo
     pidió Yesid el 10-11-2026 (DS-23).

SIN EL EXCEL DEL ACTA (23-11-2026, acta 918: «no tengo el excel del acta,
hagalo con el reporte»): --reporte-dgh toma el reporte de notas del DGH
(CRRPNOTA, Excel) y --numero-acta dice de qué acta. Entran las notas
confirmadas cuya observación nombra esa acta («SEGÚN ACTA DE CONCILIACION Nº
918»), con su factura, su valor y su número interno. Lo demás es igual, con
una diferencia que la salida dice: el valor de cada nota se compara con su
propio valor en el DGH, no con lo que el acta acepta.

USO (PowerShell, sesión normal, sin administrador; cada comando en una línea):

    cd C:\\motor-glosas\\repo
    py tools\\notas_acta_dispensario.py --acta "<acta.xlsx>" --pdfs "<carpeta PDF_NC>" --destino "<carpeta NOTAS>"
    py tools\\notas_acta_dispensario.py --reporte-dgh "<notas_dispensario.xlsx>" --numero-acta 918 --pdfs "<carpeta PDF_NC>" --destino "<carpeta NOTAS>"

    # y después, el robot con la lista que deja (piloto primero):
    py tools\\cargar_soportes_simed.py --destino "<carpeta NOTAS>" --solo <NE> --con-cabeza --reporte "<carpeta>\\rep_piloto.csv"
    py tools\\cargar_soportes_simed.py --destino "<carpeta NOTAS>" --lista "<carpeta NOTAS>\\lista_notas_acta_<N>.csv" --reporte "<carpeta>\\rep_notas.csv"

La carpeta --pdfs debe tener solo las notas del acta (no la de Descargas
entera): un PDF de más sale como PDF_SIN_FACTURA_EN_EL_ACTA.

Estados del reporte:
  LISTA                     se armó y va en la lista del robot.
  SIN_PDF / VARIOS_PDF      no hay PDF de esa factura, o hay más de uno.
  PDF_ILEGIBLE              el PDF no abre o no trae texto (escaneado).
  NOTA_DISTINTA_AL_ACTA     el número del PDF no es el que anotó el área.
  SIN_NUMERO_EN_PDF         el área anotó la nota y el PDF no trae número con
                            qué comprobarla.
  SIN_NOTA_EN_SHARE         la Nota Electrónica no está en el share.
  SIN_RIPS / FACTURA_NO_CUADRA  la carpeta no tiene RIPS, o es de otra factura.
  SIN_CUV / CUV_RECHAZADO   sin validar, o rechazada por el Ministerio (DS-24).
  SIN_XML                   falta el AttachedDocument (ad*.xml).
  VALOR_NO_CUADRA           la nota no vale lo que acepta el acta.
  NOTA_SIN_ACEPTADO_EN_EL_ACTA  hay nota de una factura en la que la IPS no
                            acepta nada: plata que no cuadra.
  SIN_ACEPTADO              la IPS no acepta nada y no hay nota: está bien.
  ERROR_SHARE / ERROR_COPIA el share o el disco fallaron con esa factura; las
                            demás siguen.
  PDF_SIN_FACTURA_EN_EL_ACTA  sobra un PDF.

No sube nada al portal y no toca los archivos de origen: solo copia.
"""

from __future__ import annotations

import argparse
import csv
import logging
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent))

from _dinero import a_entero, a_texto  # noqa: E402  (el lector único de pesos de tools/)
from cargar_soportes_simed import numero_nota_xml, solo_digitos, valor_nota_xml  # noqa: E402
from renombrar_y_organizar_notas import extraer_datos, extraer_texto_pdf, hus_corto  # noqa: E402
from verificar_cuv_notas import (  # noqa: E402
    _rips_match,
    la_validacion_mas_nueva,
    normalizar_factura,
    procesar_carpeta_ne,
)

logger = logging.getLogger("notas_acta")

SHARE = Path(r"\\172.16.32.83\factura_electronica_net22")
SUBCARPETA = "FACTURAS_NOTA"
# La misma tolerancia del robot (`cargar_soportes_simed`): el portal valida
# la nota contra el CUV, así que el valor tiene que ser exacto.
TOLERANCIA = 0.005
# El acta dice que lo aceptado ya salió en el trámite inicial con una nota
# (acta 910: «… ACEPTADO EN TRAMITE INICIAL Nº 165334 … SEGÚN LA NC Nº 248222»).
_RE_TRAMITE_PREVIO = re.compile(r"TR[AÁ]MITE\s+INICIAL|GLOSA\s+INICIAL", re.IGNORECASE)


@dataclass
class FacturaActa:
    factura: str  # HUS0000523846, como viene en el acta
    aceptado: float = 0.0
    renglones: int = 0
    nota_acta: str = ""  # el número que el área anotó a la derecha, si lo hay
    aviso: str = ""
    # De dónde salen el aceptado y la nota: «el acta» o, sin el Excel del acta,
    # «el reporte del DGH» (--reporte-dgh). Lo dicen los mensajes.
    fuente: str = "el acta"


@dataclass
class NotaPdf:
    archivo: Path
    ne: str = ""
    nota_credito: str = ""
    factura: str = ""
    error: str = ""


@dataclass
class Resultado:
    factura: str
    aceptado: float
    estado: str = ""
    detalle: str = ""
    aviso: str = ""
    ne: str = ""
    numero_completo: str = ""
    numero_carpeta: str = ""  # con el que se arma la carpeta en NOTAS (DS-23)
    nota_credito: str = ""
    nota_acta: str = ""
    valor_nota: float | None = None
    cuv: str = ""
    carpeta_share: str = ""
    pdf: str = ""
    archivos: list[str] = field(default_factory=list)


# ─── El acta ───────────────────────────────────────────────────────────────

_RE_NUMERO_NOTA = re.compile(r"^\D{0,6}(\d{5,8})(?:\.0+)?$")
_RE_TITULO_DE_NOTA = re.compile(r"\bNOTA\b|\bNC\b", re.IGNORECASE)


def leer_acta_y_notas(ruta: Path) -> tuple[str, list[FacturaActa]]:
    """(número del acta, facturas con lo que acepta la IPS en cada una).

    El acta se lee con el mismo lector del motor (`leer_acta`). El número de la
    nota no tiene columna en el formato: el área lo anota a la derecha de la
    tabla, en el primer renglón de cada factura (acta 910, 29-10-2026). Solo
    se miran las columnas de la derecha sin título o con un título de nota:
    una columna de apoyo con su propio título (una cuenta, un valor) no cuenta.
    """
    import openpyxl

    from app.services.acta_conciliacion_excel import leer_acta

    acta = leer_acta(ruta.read_bytes())
    ultima = max(acta.columnas.values())
    wb = openpyxl.load_workbook(ruta, data_only=True)
    ws = wb[acta.hoja]
    columnas_nota = [
        c
        for c in range(ultima + 1, ws.max_column + 1)
        if ws.cell(row=acta.fila_encabezado, column=c).value in (None, "")
        or _RE_TITULO_DE_NOTA.search(str(ws.cell(row=acta.fila_encabezado, column=c).value))
    ]
    facturas: dict[str, FacturaActa] = {}
    for linea in acta.lineas:
        clave = normalizar_factura(linea.factura) or linea.factura
        f = facturas.setdefault(clave, FacturaActa(factura=linea.factura))
        f.aceptado += float(linea.acepta_ips or 0)
        f.renglones += 1
        if not f.aviso and _RE_TRAMITE_PREVIO.search(linea.texto_conciliacion or ""):
            f.aviso = (
                "El acta dice que esto ya se aceptó en un trámite anterior: «"
                + " ".join(str(linea.texto_conciliacion).split())[:160]
                + "». Si el SIMED dice que la nota ya está usada, no la fuerce: avise."
            )
        if f.nota_acta:
            continue
        for c in columnas_nota:
            v = ws.cell(row=linea.fila_excel, column=c).value
            m = _RE_NUMERO_NOTA.match(str(v).strip()) if v is not None else None
            if m:
                f.nota_acta = m.group(1)
                break
    wb.close()
    return str(acta.numero_acta or ""), list(facturas.values())


# ─── El reporte de notas del DGH, cuando no hay Excel del acta ────────────

_COLUMNAS_REPORTE = (
    "Consecutivo",
    "Estado",
    "Naturaleza",
    "Valor",
    "Observaciones",
    "Facturas.CxC.Factura",
    "Facturas.Valor",
)


def leer_reporte_dgh(ruta: Path, numero_acta: str) -> tuple[str, list[FacturaActa], list[str]]:
    """(número del acta, facturas con su nota, avisos) sacados del reporte CRRPNOTA.

    El reporte trae cada nota en varios renglones: el de la factura
    (Facturas.CxC.Factura, Facturas.Valor) y los de los conceptos contables. La
    nota entra si su observación nombra el acta («SEGÚN ACTA DE CONCILIACION Nº
    918 DEL 18/11/2026»), está Confirmado y es crédito. Una que esté Registrado
    no tiene número electrónico ni CUV todavía: no entra, y queda en los avisos.
    """
    import openpyxl

    numero = solo_digitos(numero_acta)
    nombra_el_acta = re.compile(
        rf"ACTA\s+DE\s+CONCILIACI[OÓ]N\s*N[.º°O]*\s*{numero}\b", re.IGNORECASE
    )
    wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    try:
        filas = None
        for ws in wb.worksheets:
            todas = list(ws.iter_rows(values_only=True))
            if todas and all(c in todas[0] for c in _COLUMNAS_REPORTE):
                filas = todas
                break
    finally:
        wb.close()
    if filas is None:
        raise ValueError(
            f"{ruta.name} no parece el reporte de notas del DGH (CRRPNOTA): le faltan las "
            "columnas " + ", ".join(_COLUMNAS_REPORTE) + "."
        )
    ix = {h: i for i, h in enumerate(filas[0])}
    notas: dict[str, dict] = {}
    for f in filas[1:]:
        consecutivo = solo_digitos(f[ix["Consecutivo"]])
        if not consecutivo:
            continue
        n = notas.setdefault(
            consecutivo,
            {
                "estado": str(f[ix["Estado"]] or "").strip(),
                "naturaleza": str(f[ix["Naturaleza"]] or "").strip(),
                "valor": a_entero(f[ix["Valor"]]),
                "obs": " ".join(str(f[ix["Observaciones"]] or "").split()),
                "facturas": [],
            },
        )
        if f[ix["Facturas.CxC.Factura"]]:
            n["facturas"].append(
                (str(f[ix["Facturas.CxC.Factura"]]).strip(), a_entero(f[ix["Facturas.Valor"]]))
            )
    facturas: dict[str, FacturaActa] = {}
    avisos: list[str] = []
    for consecutivo, n in notas.items():
        if not nombra_el_acta.search(n["obs"]):
            continue
        if n["estado"].upper() != "CONFIRMADO" or n["naturaleza"].upper() != "CREDITO":
            avisos.append(
                f"La nota {consecutivo} ({', '.join(x for x, _ in n['facturas']) or 'sin factura'}) "
                f"es del acta {numero} y está {n['estado'] or 'sin estado'} "
                f"({n['naturaleza'] or 'sin naturaleza'}): no entra."
            )
            continue
        for factura, valor in n["facturas"]:
            if len(n["facturas"]) == 1 and not valor:
                valor = n["valor"]
            clave = normalizar_factura(factura) or factura
            fa = facturas.setdefault(
                clave, FacturaActa(factura=factura, fuente="el reporte del DGH")
            )
            if fa.nota_acta:
                fa.aviso = (
                    f"La factura tiene más de una nota del acta {numero} en el reporte "
                    f"({fa.nota_acta} y {consecutivo}): se suman, y el PDF tiene que ser uno solo."
                )
            else:
                fa.nota_acta = consecutivo
            fa.aceptado += valor
            fa.renglones += 1
    return numero, list(facturas.values()), avisos


# ─── Los PDF de las notas ─────────────────────────────────────────────────


def leer_pdf(ruta: Path) -> NotaPdf:
    """Lo que dice el PDF por dentro. Un PDF dañado o escaneado no tumba la
    corrida: queda anotado y se sigue con los demás."""
    nota = NotaPdf(archivo=ruta)
    try:
        texto = extraer_texto_pdf(ruta)
    except Exception as e:  # PDF cortado, vacío, con clave…
        nota.error = f"no abre ({type(e).__name__})"
        return nota
    if not texto.strip():
        nota.error = "no trae texto (¿escaneado?)"
        return nota
    datos = extraer_datos(texto)
    nota.ne = datos["nota_electronica"]
    nota.nota_credito = datos["nota_credito"]
    nota.factura = datos["factura"]
    return nota


def misma_factura(a: str, b: str) -> bool:
    na, nb = normalizar_factura(a), normalizar_factura(b)
    return bool(na) and na == nb


# ─── El share ──────────────────────────────────────────────────────────────


def periodos_del_share(base: Path) -> list[str]:
    try:
        nombres = [p.name for p in base.iterdir() if p.is_dir()]
    except OSError as e:
        logger.error(f"No puedo listar el share {base}: {e}")
        return []
    return sorted((n for n in nombres if re.fullmatch(r"\d{6}", n)), reverse=True)


class IndiceShare:
    """Dónde está cada Nota Electrónica en el share.

    En el share las carpetas de octubre se llaman «NCDGH336639»: se busca por
    el número, y cada periodo se lista UNA sola vez para todas las notas (en
    la red, listar un periodo es lo que tarda)."""

    def __init__(self, base: Path, periodos: list[str]):
        self.base = base
        self.periodos = periodos
        self._indices: dict[str, dict[str, Path]] = {}

    def _indice(self, periodo: str) -> dict[str, Path]:
        if periodo not in self._indices:
            logger.info(f"  Leyendo las notas de {periodo} en el share…")
            indice: dict[str, Path] = {}
            raiz = self.base / periodo / SUBCARPETA
            try:
                for c in raiz.iterdir():
                    numero = solo_digitos(c.name)
                    if numero and numero not in indice:
                        indice[numero] = c
            except FileNotFoundError:
                pass
            except OSError as e:
                logger.warning(f"  {periodo}: el share no respondió ({e})")
            self._indices[periodo] = indice
        return self._indices[periodo]

    def buscar(self, ne: str) -> Path | None:
        numero = solo_digitos(ne)
        for p in self.periodos:
            c = self._indice(p).get(numero)
            if c is not None and c.is_dir():
                return c
        return None


def xml_de_la_nota(carpeta: Path) -> Path | None:
    """El AttachedDocument (ad*.xml), que es el XML que se sube: el nc*.xml
    crudo no lleva la validación de la DIAN (consolidar_carpetas_notas.py lo
    manda a la papelera)."""
    hallados = sorted(carpeta.glob("ad*.xml"))
    return hallados[0] if hallados else None


def cuv_de_la_nota(carpeta: Path) -> Path | None:
    """El CUV que va al paquete: la validación más nueva por FECHA, la misma
    que leyó el veredicto. Antes se tomaba la última por nombre, y el nombre
    va día-mes-año (ver `la_validacion_mas_nueva`)."""
    hallados = list(carpeta.glob("ResultadosDoker_*.json")) or list(
        carpeta.glob("RIPS/ResultadosDoker_*.json")
    )
    return la_validacion_mas_nueva(hallados)


# ─── El cruce ──────────────────────────────────────────────────────────────


def _revisar_una(
    fa: FacturaActa, pdf: NotaPdf, indice: IndiceShare, destino: Path, r: Resultado
) -> None:
    """Llena `r` para la factura `fa` con su único PDF `pdf`."""
    r.pdf, r.ne, r.nota_credito = str(pdf.archivo), pdf.ne, pdf.nota_credito
    if not pdf.ne:
        r.estado = "PDF_ILEGIBLE"
        r.detalle = f"{pdf.archivo.name}: no le pude leer la Nota Electrónica."
        return
    fuente = fa.fuente[:1].upper() + fa.fuente[1:]
    if fa.nota_acta:
        # Solo cuenta lo que el PDF trae por dentro (DS-25), nunca su nombre.
        if not pdf.nota_credito and fa.nota_acta != solo_digitos(pdf.ne):
            r.estado = "SIN_NUMERO_EN_PDF"
            r.detalle = (
                f"{fuente} dice nota {fa.nota_acta} y {pdf.archivo.name} no trae el número "
                "interno («NOTA Crédito N°») con qué comprobarlo. Revíselo a mano."
            )
            return
        if fa.nota_acta not in {solo_digitos(pdf.nota_credito), solo_digitos(pdf.ne)}:
            r.estado = "NOTA_DISTINTA_AL_ACTA"
            r.detalle = (
                f"{fuente} dice nota {fa.nota_acta} y {pdf.archivo.name} trae por dentro la "
                f"{pdf.nota_credito or pdf.ne}."
            )
            return
    carpeta = indice.buscar(pdf.ne)
    if carpeta is None:
        r.estado = "SIN_NOTA_EN_SHARE"
        r.detalle = f"No hallé la Nota Electrónica {pdf.ne} en el share."
        return
    r.carpeta_share = str(carpeta)
    r.numero_completo = carpeta.name
    de_rips = _rips_match(carpeta)
    if de_rips is None:
        r.estado = "SIN_RIPS"
        r.detalle = (
            f"La carpeta {carpeta.name} no tiene un RIPS legible: no se puede comprobar "
            "que sea de esta factura."
        )
        return
    if de_rips != normalizar_factura(fa.factura):
        r.estado = "FACTURA_NO_CUADRA"
        r.detalle = f"El RIPS de la nota {pdf.ne} es de la factura HUS{de_rips}."
        return
    # El veredicto del CUV, con la misma función de verificar_cuv_notas.py.
    veredicto = procesar_carpeta_ne(carpeta, {de_rips}) or {}
    if veredicto.get("estado") == "RECHAZADO":
        r.estado = "CUV_RECHAZADO"
        r.detalle = (
            f"{veredicto.get('codigo_rechazo', '')}: "
            f"{(veredicto.get('observacion_rechazo') or '')[:150]}"
        )
        return
    cuv = cuv_de_la_nota(carpeta)
    if veredicto.get("estado") != "OK" or cuv is None:
        r.estado = "SIN_CUV"
        r.detalle = "La nota no tiene ResultadosDoker en el share (sin validar)."
        return
    r.cuv = veredicto.get("cuv", "")
    xml = xml_de_la_nota(carpeta)
    if xml is None:
        r.estado = "SIN_XML"
        r.detalle = "La carpeta de la nota no tiene el AttachedDocument (ad*.xml)."
        return
    r.valor_nota = valor_nota_xml(xml)
    if r.valor_nota is None:
        r.estado = "VALOR_NO_CUADRA"
        r.detalle = "No pude leer el valor de la nota en su XML."
        return
    if abs(r.valor_nota - fa.aceptado) >= TOLERANCIA:
        r.estado = "VALOR_NO_CUADRA"
        verbo = "acepta" if fa.fuente == "el acta" else "dice"
        r.detalle = (
            f"La nota vale {a_texto(r.valor_nota)} y {fa.fuente} {verbo} "
            f"{a_texto(fa.aceptado)} en esta factura."
        )
        return
    corta = hus_corto(fa.factura)
    # DS-23 (10-11-2026): la carpeta y los tres soportes llevan el número
    # completo, como el Ministerio («NCDGH338192»): el del XML; si no, el de la
    # carpeta del share; y si las dos vienen sin letras, el número solo.
    numero = numero_nota_xml(xml, solo_digitos(pdf.ne)) or (
        carpeta.name.upper() if not carpeta.name.isdigit() else pdf.ne
    )
    r.numero_carpeta = numero
    dest = destino / numero
    try:
        dest.mkdir(parents=True, exist_ok=True)
        for origen, nombre in (
            (pdf.archivo, f"NC_{numero}_{corta}.pdf"),
            (xml, f"XML_{numero}_{corta}.xml"),
            (cuv, f"CUV_{numero}_{corta}.json"),
        ):
            shutil.copyfile(origen, dest / nombre)
            r.archivos.append(str(dest / nombre))
    except OSError as e:
        r.estado = "ERROR_COPIA"
        r.detalle = f"No pude copiar a {dest} ({e}). ¿Algún archivo abierto?"
        return
    r.estado = "LISTA"
    r.detalle = (
        "Con CUV, de la misma factura y por el valor que acepta el acta."
        if fa.fuente == "el acta"
        else "Con CUV, de la misma factura y por su valor en el reporte del DGH "
        "(sin el Excel del acta)."
    )


def revisar(
    facturas: list[FacturaActa],
    pdfs: list[NotaPdf],
    indice: IndiceShare,
    destino: Path,
) -> tuple[list[Resultado], list[NotaPdf]]:
    """Un resultado por factura del acta, y los PDF que no son de ninguna."""
    resultados: list[Resultado] = []
    usados: set[Path] = set()
    for fa in facturas:
        r = Resultado(
            factura=fa.factura, aceptado=fa.aceptado, nota_acta=fa.nota_acta, aviso=fa.aviso
        )
        resultados.append(r)
        suyos = [p for p in pdfs if misma_factura(p.factura, fa.factura)]
        usados.update(p.archivo for p in suyos)
        if fa.aceptado <= 0:
            if suyos:
                r.estado = "NOTA_SIN_ACEPTADO_EN_EL_ACTA"
                r.pdf = ", ".join(str(p.archivo) for p in suyos)
                r.detalle = (
                    "Hay nota de esta factura y el acta dice que la IPS no acepta nada: "
                    "no cuadra. No se prepara."
                )
            else:
                r.estado = "SIN_ACEPTADO"
                r.detalle = "La IPS no acepta nada en esta factura: no lleva nota."
            continue
        if not suyos:
            r.estado = "SIN_PDF"
            r.detalle = "Ningún PDF de nota es de esta factura."
            continue
        if len(suyos) > 1:
            r.estado = "VARIOS_PDF"
            r.detalle = "Hay más de un PDF de nota para esta factura: " + ", ".join(
                p.archivo.name for p in suyos
            )
            continue
        try:
            _revisar_una(fa, suyos[0], indice, destino, r)
        except OSError as e:
            r.estado = "ERROR_SHARE"
            r.detalle = f"El share o el disco fallaron con esta factura ({e}). Vuelva a correr."
    sobran = [p for p in pdfs if p.archivo not in usados]
    return resultados, sobran


def escribir_salidas(
    resultados: list[Resultado], sobran: list[NotaPdf], destino: Path, numero_acta: str
) -> tuple[Path, Path]:
    sufijo = numero_acta or "acta"
    lista = destino / f"lista_notas_acta_{sufijo}.csv"
    reporte = destino / f"reporte_notas_acta_{sufijo}.csv"
    destino.mkdir(parents=True, exist_ok=True)
    with lista.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["NOTA CREDITO", "FACTURA HUS"])
        for r in resultados:
            if r.estado == "LISTA":
                w.writerow([r.numero_carpeta or r.ne, hus_corto(r.factura)])
    with reporte.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "factura",
                "aceptado_acta",
                "nota_en_el_acta",
                "nota_electronica",
                "numero_en_el_share",
                "nota_credito_crrp",
                "valor_nota",
                "estado",
                "detalle",
                "aviso",
                "cuv",
                "carpeta_share",
                "pdf",
            ]
        )
        for r in resultados:
            w.writerow(
                [
                    r.factura,
                    f"{r.aceptado:.0f}",
                    r.nota_acta,
                    r.ne,
                    r.numero_completo,
                    r.nota_credito,
                    "" if r.valor_nota is None else f"{r.valor_nota:.0f}",
                    r.estado,
                    r.detalle,
                    r.aviso,
                    r.cuv,
                    r.carpeta_share,
                    r.pdf,
                ]
            )
        for p in sobran:
            motivo = (
                f"{p.archivo.name} {p.error}."
                if p.error
                else f"{p.archivo.name} no es de ninguna factura del acta."
            )
            w.writerow(
                [
                    p.factura,
                    "",
                    "",
                    p.ne,
                    "",
                    p.nota_credito,
                    "",
                    "PDF_ILEGIBLE" if p.error else "PDF_SIN_FACTURA_EN_EL_ACTA",
                    motivo,
                    "",
                    "",
                    "",
                    str(p.archivo),
                ]
            )
    return lista, reporte


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    de_donde = ap.add_mutually_exclusive_group(required=True)
    de_donde.add_argument("--acta", type=Path, help="Excel del acta (hoja ACTA)")
    de_donde.add_argument(
        "--reporte-dgh",
        type=Path,
        help="Sin el Excel del acta: el reporte de notas del DGH (CRRPNOTA, Excel). "
        "Va con --numero-acta.",
    )
    ap.add_argument(
        "--numero-acta", default=None, help="Con --reporte-dgh: el número del acta (p. ej. 918)"
    )
    ap.add_argument("--pdfs", type=Path, required=True, help="Carpeta con los PDF de las notas")
    ap.add_argument("--destino", type=Path, required=True, help="Carpeta NOTAS que se arma")
    ap.add_argument(
        "--share", type=Path, default=SHARE, help=f"Base del share (por defecto {SHARE})"
    )
    ap.add_argument(
        "--periodos",
        default=None,
        help="AAAAMM separados por coma (por defecto, todos los del share, del más nuevo al más viejo)",
    )
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)

    # 23-11-2026: sin el archivo se caía con un «FileNotFoundError» de Python.
    if args.reporte_dgh and not solo_digitos(args.numero_acta or ""):
        print("Con --reporte-dgh hace falta --numero-acta (el número del acta, p. ej. 918).")
        return 2
    entrada = args.acta or args.reporte_dgh
    if not entrada.is_file():
        print(f"No encuentro el archivo {entrada}. Revise la ruta y el nombre.")
        return 2
    if not args.pdfs.is_dir():
        print(f"No encuentro la carpeta de los PDF de las notas: {args.pdfs}")
        return 2

    if args.acta:
        numero_acta, facturas = leer_acta_y_notas(args.acta)
        total = sum(f.aceptado for f in facturas)
        print(
            f"Acta {numero_acta}: {len(facturas)} facturas; la IPS acepta {a_texto(total)} en "
            f"{sum(1 for f in facturas if f.aceptado > 0)} de ellas."
        )
    else:
        try:
            numero_acta, facturas, avisos = leer_reporte_dgh(args.reporte_dgh, args.numero_acta)
        except ValueError as e:
            print(str(e))
            return 2
        total = sum(f.aceptado for f in facturas)
        print(
            f"Reporte del DGH, acta {numero_acta}: {len(facturas)} facturas con nota confirmada, "
            f"por {a_texto(total)}. Sin el Excel del acta, cada nota se compara con su valor "
            "en el DGH, no con lo que acepta el acta."
        )
        for aviso in avisos:
            print(f"  OJO: {aviso}")
        if not facturas:
            print(f"Ninguna nota confirmada del reporte nombra el acta {numero_acta}.")
            return 1
    # Una sola pasada por la carpeta: en Windows «*.pdf» y «*.PDF» son los
    # mismos archivos, y con dos glob cada nota salía dos veces (VARIOS_PDF).
    pdfs = [
        leer_pdf(p)
        for p in sorted(args.pdfs.iterdir())
        if p.is_file() and p.suffix.lower() == ".pdf"
    ]
    print(f"PDF de notas leídos: {len(pdfs)}")
    for p in pdfs:
        if p.error:
            print(f"  {p.archivo.name}: {p.error}")
            continue
        print(
            f"  {p.archivo.name}: Nota Electrónica {p.ne or '¿?'} · NOTA Crédito N° "
            f"{p.nota_credito or '¿?'} · factura {p.factura or '¿?'}"
        )
    if not args.share.is_dir():
        print(f"No responde el share {args.share}: ¿está conectado el share?")
        return 2
    if args.periodos:
        periodos = [x.strip() for x in args.periodos.split(",") if x.strip()]
    else:
        periodos = periodos_del_share(args.share)
    if not periodos:
        print(f"No hay periodos para buscar en {args.share}: ¿está conectado el share?")
        return 2

    indice = IndiceShare(args.share, periodos)
    resultados, sobran = revisar(facturas, pdfs, indice, args.destino)
    lista, reporte = escribir_salidas(resultados, sobran, args.destino, numero_acta)

    print("")
    for r in resultados:
        print(
            f"{r.factura}  acepta {a_texto(r.aceptado):>12}  nota {r.ne or '-':>8}  "
            f"{r.estado}  {r.detalle}"
        )
        if r.aviso:
            print(f"    OJO: {r.aviso}")
    for p in sobran:
        print(
            f"{p.archivo.name}: "
            + (f"PDF_ILEGIBLE ({p.error})" if p.error else "PDF_SIN_FACTURA_EN_EL_ACTA")
            + (f" (factura {p.factura})" if p.factura else "")
        )
    con_nota = [r for r in resultados if r.aceptado > 0]
    listas = [r for r in resultados if r.estado == "LISTA"]
    print("")
    print(
        f"LISTAS PARA SUBIR: {len(listas)} de {len(con_nota)} notas, por "
        f"{a_texto(sum(r.aceptado for r in listas))}."
    )
    print(f"Lista para el robot: {lista}")
    print(f"Reporte: {reporte}")
    # El piloto, una nota sin aviso: la de un trámite anterior no sirve de prueba.
    candidatas = [r for r in listas if not r.aviso] or listas
    if candidatas:
        piloto = min(candidatas, key=lambda r: r.aceptado)
        print(
            f"Piloto sugerido (la de menor valor sin avisos): nota {piloto.ne}, {piloto.factura}."
        )
    problemas = [r for r in resultados if r.estado not in ("LISTA", "SIN_ACEPTADO")]
    return 0 if not problemas and not sobran else 1


if __name__ == "__main__":
    sys.exit(main())
