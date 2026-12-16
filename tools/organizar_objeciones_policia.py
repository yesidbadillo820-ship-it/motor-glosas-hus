"""organizar_objeciones_policia.py — Certificación de glosa de la POLICÍA → OBJECIONES (DGH).

Toma la **«Certificación de auditoría médica – glosa» de la POLICÍA NACIONAL**
(formato 1LF-FR-0131, hoja «CONTRATOS»; el Excel «RADICADO____4436.xlsx» que
mandó Yesid el 14-12-2026) y la convierte al formato de 16 columnas (hoja
`OBJECIONES`) que se importa en Dinámica Gerencial, el mismo de POSITIVA, AXA,
NORSALUD y las demás entidades.

CÓMO VIENE LA CERTIFICACIÓN (radicación 4436 del 04-12-2026):
  - Arriba, el membrete de la Policía y el renglón «No. RADICACION 4436 DEL
    2026-12-04».
  - Un cuadro con un renglón por factura: N., No.FACTURA (corta: HUS602946),
    FECHA DE FACTURA, el paciente, VR. FACTURADO, VR. GLOSA, VALOR ACEPTADO
    IPS, VR. A PAGAR y MOTIVO DE GLOSA.
  - Al pie, el renglón de los totales (sin factura) y quién la elaboró, con la
    fecha.
  - El MOTIVO DE GLOSA trae una o varias glosas, cada una en su párrafo y
    empezando con su código:

        TA0101 GLOSA POR MVC A COD 129A02H INTERNACIÓN ADULTOS ... VALOR
        COBRADO $438.400 VR. PACTADO $416.500 DIF. $21.900  * 6 = $ 131.400

        FA0602 GLOSA A MATERIAL INCLUIDO EN MATERIALES Y SUTURAS ... PQX
        FMQ0177 JERINGA DESECHABLE 5 ML $ 700 * 5 = $3.500
        FMQ3652 SISTEMA CERRADO GEL SOLIDIFICANTE $37.400

        TOTAL
        $204.900

LO QUE HACE CON CADA FACTURA:

1. **Parte el motivo en piezas.** Cada glosa empieza con su código (TA0101,
   FA0602). La de tarifa es una pieza, con el valor que va después del «=» y
   el servicio que nombra («A COD 129A02H»). La de materiales nombra los
   ítems, uno por renglón, y cada ítem es una pieza, con su código, su nombre
   y su valor: los ítems son servicios distintos en la factura. Las piezas se
   usan **solo si suman al peso la columna VR. GLOSA**. Si no suman, la
   factura va en un solo renglón con el valor de la columna, y a REVISAR.
   Partir la glosa por ítems lo propuso Claude el 14-12-2026, como se hace
   con AXA (OT-06): no cambia ningún valor ni el total.

2. **El servicio (SLNSERPRO)**, del más firme al menos:
   a. **El código que nombra la Policía está en la factura** (FMQ0177,
      FMQ0179-2 = FMQ01792, 129A02H). Va ése.
   b. **El mismo código sin la H del hospital.** En la HUS0000604051 la
      Policía nombra el 129A02H y el DGH tiene la estancia como 129A02: va el
      129A02, que es el de la factura (el 129A02H no está y DGH lo rechazaría).
   c. **El código no está en la factura.** La Policía escribió FMQ01114 y
      FMQ01113 para los catéteres que el DGH tiene como FMQ0114 y FMQ0113. Se
      busca por el nombre y el valor con el motor común (`_cruce_dgh`); lo que
      no queda en confianza ALTA va a REVISAR, y el aviso del lote dice qué
      código quedó en lugar de cuál.
   d. **No cruzó.** DGH rechaza el archivo con la celda vacía (DGH-06): se
      completa con el servicio de esa misma factura que más se parece, queda
      en BAJA y va a REVISAR. Nunca se escribe un código que la factura no
      tenga.

3. **Lo que no cuadra se dice**, sin cambiar el valor: la cuenta del texto
   («DIF. $21.900 * 5 = $43.800», cuando 5 × $21.900 son $109.500), los días
   que cuenta la Policía contra los que tiene la factura, el TOTAL escrito en
   el motivo contra la columna, y el renglón de totales del pie contra la suma
   de las glosas.

4. **Lo demás, como en todas las entidades:** `CTNCENCOS` vacía, `CROTIPOBJ`
   por factura, un consecutivo por factura, el código de glosa limpio y el
   100 % de lo glosado. `CRDOBSERV` lleva el número de la radicación y el «N.»
   del renglón de la certificación, para ubicarlo al responder.

ENTREGA (DGH-11): `OBJECIONES_POLICIA_<DDMMAAAA>.xlsx`, el que se sube, y
`CRUCE_POLICIA_<DDMMAAAA>.xlsx`, con la hoja REVISAR. La fecha del nombre es
la de la radicación que dice la certificación; la de adentro (CDFECDOC y
CROFECOBJ), la del cargue (G-01).

USO:
    py tools\\organizar_objeciones_policia.py ^
        --entrada "D:\\...\\RADICADO____4436.xlsx" ^
        --servicios-dgh "D:\\...\\SERVICIOS_DE_FACTURAS_DGH.xlsx" ^
        --fecha 2026-12-14

    Sin `--salida`, los dos archivos quedan en la carpeta de la certificación.

INSTALACIÓN (una vez):  py -m pip install openpyxl
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as _dt
import io
import logging
import re
import sys
import warnings
from collections import defaultdict
from pathlib import Path

# Motor del cruce y lector de pesos, comunes a todos los bots.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cruce_dgh import (  # noqa: E402
    OMITIDO_SIN_FACTURA,
    OMITIDO_TOTAL,
    Cruce,
    LineaDgh,
    anotar_omitido,
    aviso_del_total,
    avisos_de_omitidos,
    avisos_de_valor,
    es_renglon_de_total,
    escribir_reporte_cruce,
    factura_larga,
    leer_servicios_dgh,
    norm_header,
    palabras_del_nombre,
    resolver_servicio,
    traza,
    variantes_codigo,
    verificar_reglas,
)
from _dinero import a_entero, a_texto  # noqa: E402
from organizar_objeciones_axa import (  # noqa: E402
    CROCLAOBJ_CONST,
    GENUSUARIO4_CONST,
    construir_crdobserv,
    crotipobj_factura,
    escribir_objeciones,
)

# El Manual Único (Res. 2284), el mismo que usa la IA. `_dinero` ya dejó la raíz
# del repositorio en el camino de Python.
try:
    from app.services.catalogo_glosas import CATALOGO_COMPLETO as MANUAL  # noqa: E402
except ImportError:  # pragma: no cover - el bot corre suelto, sin el paquete `app`
    # Sin el Manual solo se deja de avisar el código que no existe: no cambia
    # ningún renglón.
    MANUAL: dict[str, str] = {}

logger = logging.getLogger("organizar_policia")

ENTIDAD = "POLICIA"
PREFIJO_OBJECIONES = "OBJECIONES_POLICIA"
PREFIJO_CRUCE = "CRUCE_POLICIA"

#: Las columnas del cuadro, por su encabezado sin espacios ni signos, con los
#: otros nombres que pueda traer (DGH-13: se agregan, no se cambian).
ALIAS_COLUMNAS: dict[str, tuple[str, ...]] = {
    "n": ("N", "ITEM"),
    "factura": ("NOFACTURA", "NFACTURA", "NUMEROFACTURA", "NUMERODEFACTURA", "FACTURA"),
    "facturado": ("VRFACTURADO", "VALORFACTURADO"),
    "glosa": ("VRGLOSA", "VALORGLOSA", "VRGLOSADO", "VALORGLOSADO"),
    "aceptado": ("VALORACEPTADOIPS", "VRACEPTADOIPS", "VALORACEPTADO", "VRACEPTADO"),
    "motivo": ("MOTIVODEGLOSA", "MOTIVOGLOSA", "MOTIVO"),
}
#: Sin estas tres no es el cuadro de la certificación.
OBLIGATORIAS = ("factura", "glosa", "motivo")
#: Hasta qué renglón se busca el encabezado del cuadro.
FILAS_CABECERA = 60
#: Lo que dice el membrete: sin una de estas no es la certificación de la Policía.
SENAS_MEMBRETE = ("POLICIA NACIONAL", "CERTIFICACION DE AUDITORIA MEDICA")

#: Los grupos del Manual Único con que empieza una glosa (sin RE, que es respuesta).
GRUPOS_DE_GLOSA = ("FA", "TA", "SO", "AU", "CO", "CL", "SA")

# El código de glosa al empezar un renglón del motivo: «TA0101 GLOSA POR…».
_RE_GLOSA = re.compile(
    r"(?m)^[ \t]*(" + "|".join(GRUPOS_DE_GLOSA) + r")[ \t]?(\d{2})[ \t]?(\d{2})\b"
)
# Un ítem de la hoja de gastos: «FMQ0177 JERINGA DESECHABLE 5 ML $ 700 * 5 = $3.500»,
# «FMQ3652 SISTEMA CERRADO GEL SOLIDIFICANTE $37.400», «… $200 *5 = 1.000».
_RE_ITEM = re.compile(
    r"^(?P<cod>[A-Z]{2,5}\d[A-Z0-9]*(?:-\d+)?)\s+(?P<nombre>.+?)\s*\$\s*(?P<unitario>\d[\d.,]*)"
    r"(?:\s*[*xX]\s*(?P<cantidad>\d{1,4})\s*=\s*\$?\s*(?P<total>\d[\d.,]*))?\s*$"
)
_RE_PLATA = re.compile(r"^\$?\s*(\d[\d.,]*)\s*$")
_RE_IGUAL = re.compile(r"=\s*\$?\s*(\d[\d.,]*)")
_RE_DIF = re.compile(r"\bDIF\.?\s*\$?\s*(\d[\d.,]*)\s*[*xX]\s*(\d{1,4})", re.IGNORECASE)
_RE_COBRADO = re.compile(r"\bVALOR\s+COBRADO\s*\$?\s*(\d[\d.,]*)", re.IGNORECASE)
_RE_PACTADO = re.compile(r"\b(?:VR|VALOR)\.?\s+PACTADO\s*\$?\s*(\d[\d.,]*)", re.IGNORECASE)
# «A COD 129A02H INTERNACIÓN ADULTOS … VALOR COBRADO»: el servicio que nombra.
_RE_COD_NOMBRADO = re.compile(
    r"\bCOD(?:IGO)?\.?\s*:?\s*([A-Z0-9][A-Z0-9-]{3,})\s+(.*?)"
    r"(?=\s+(?:VALOR|VR\.?|DIF\.?)(?:\s|$)|\s*\$|$)",
    re.IGNORECASE,
)
_RE_RADICACION = re.compile(r"RADICACION\D{0,15}(\d{2,10})")
_RE_FECHA_TEXTO = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})|(\d{1,2})[/-](\d{1,2})[/-](\d{4})")

MOTIVO_CODIGO = "es el código que nombra la Policía"
MOTIVO_CODIGO_ESCRITO = "es el código que nombra la Policía, escrito distinto ({policia} = {dgh})"
MOTIVO_SIN_LA_H = "la Policía nombra el {policia} y en esta factura el DGH lo tiene sin la H: {dgh}"
AVISO_OTRO_CODIGO = (
    "la Policía lo nombra con el código {policia}, que la factura no tiene en DGH: confirmar"
)
AVISO_SIN_CODIGO_SERVICIO = "la Policía no nombra el servicio: confirmar"
AVISO_VARIOS = (
    "el código {policia} lo tienen varios servicios de esta factura ({cuales}): quedó el "
    "{puesto}; confirmar"
)
AVISO_COMPLETADO = "lo completó el bot con un servicio de esta factura ({porque}): confirmar"
AVISO_SIN_CODIGO = "el motivo no trae el código de glosa: DGH lo rechaza así"
AVISO_SIN_FACTURA = "la factura no está en el export del DGH: SLNSERPRO vacío, DGH lo rechaza"
AVISO_NO_SUMAN = (
    "el motivo trae {piezas} piezas que suman {suman} y la columna VR. GLOSA dice {glosa}: "
    "va en un solo renglón, con el valor de la columna y el código {codigo}; confirmar"
)
AVISO_SIN_LEER = "renglón del motivo que el bot no supo leer: «{texto}»"
AVISO_FUERA_DEL_MANUAL = "el código de glosa {codigo} no está en el Manual Único: confirmar"


def _texto(v: object) -> str:
    return "" if v is None else str(v).strip()


def _clave(v: object) -> str:
    """El encabezado sin espacios ni signos: «No.FACTURA» → «NOFACTURA»."""
    return re.sub(r"[^A-Z0-9]", "", norm_header(v))


def _plano(texto: str) -> str:
    """Un texto de varios renglones en uno solo, con un espacio entre palabras."""
    return re.sub(r"\s+", " ", texto or "").strip()


def _fecha(v: object) -> _dt.datetime | None:
    """Una fecha de la certificación: la celda de fecha o el texto 2026-12-04 / 04/12/2026."""
    if isinstance(v, _dt.datetime):
        return _dt.datetime(v.year, v.month, v.day)
    if isinstance(v, _dt.date):
        return _dt.datetime(v.year, v.month, v.day)
    m = _RE_FECHA_TEXTO.search(_texto(v))
    if not m:
        return None
    try:
        if m.group(1):
            return _dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return _dt.datetime(int(m.group(6)), int(m.group(5)), int(m.group(4)))
    except ValueError:
        return None


# ─── Reconocer la certificación ──────────────────────────────────────────────


def _columnas(fila: tuple) -> dict[str, int]:
    """{campo: posición} si el renglón es el encabezado del cuadro; si no, {}."""
    posiciones: dict[str, int] = {}
    for i, celda in enumerate(fila):
        k = _clave(celda)
        if not k:
            continue
        for campo, alias in ALIAS_COLUMNAS.items():
            if campo not in posiciones and k in alias:
                posiciones[campo] = i
                break
    return posiciones if all(c in posiciones for c in OBLIGATORIAS) else {}


@contextlib.contextmanager
def _libro(origen):
    """El libro en modo lectura, cerrado al salir.

    Calla el aviso de openpyxl por el membrete de la Policía («Cannot parse
    header or footer»), que no es un error del archivo. Sale al leer la hoja, no
    al abrirla: por eso el filtro dura toda la lectura.

    No carga los vínculos a otros libros (`keep_links=False`). La certificación
    real trae la copia de uno de 87 MB, y abrirla tardaba 13 segundos. Los
    valores no cambian: salen de la propia hoja.
    """
    from openpyxl import load_workbook

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Cannot parse header or footer")
        wb = load_workbook(origen, read_only=True, data_only=True, keep_links=False)
        try:
            yield wb
        finally:
            wb.close()


def _cabecera(ws) -> tuple[int, dict[str, int], list[tuple]] | None:
    """(número del renglón del encabezado, sus columnas, los renglones de arriba)."""
    arriba: list[tuple] = []
    for n, fila in enumerate(ws.iter_rows(max_row=FILAS_CABECERA, values_only=True), start=1):
        columnas = _columnas(fila)
        if columnas:
            return n, columnas, arriba
        arriba.append(fila)
    return None


def _es_de_la_policia(arriba: list[tuple]) -> bool:
    texto = " ".join(norm_header(c) for fila in arriba for c in fila if c is not None)
    return any(s in texto for s in SENAS_MEMBRETE)


def es_certificacion_policia(datos: bytes) -> bool:
    """¿El Excel es la certificación de glosa de la Policía?

    Lo usa la pantalla «Objeciones DGH»: el primer renglón de la hoja es el
    membrete, no los encabezados, así que no se reconoce por ellos. Tiene que
    decir POLICÍA NACIONAL o CERTIFICACIÓN DE AUDITORÍA MÉDICA arriba del cuadro,
    y el cuadro tiene que traer la factura, el VR. GLOSA y el MOTIVO DE GLOSA.
    """
    try:
        with _libro(io.BytesIO(datos)) as wb:
            for ws in wb.worksheets:
                hallado = _cabecera(ws)
                if hallado and _es_de_la_policia(hallado[2]):
                    return True
            return False
    except Exception:  # no es un Excel, o está dañado: no es la certificación
        return False


# ─── Leer la certificación ───────────────────────────────────────────────────


def _datos_del_lote(arriba: list[tuple]) -> tuple[str, _dt.datetime | None]:
    """El número de la radicación y su fecha («No. RADICACION 4436 DEL 2026-12-04»)."""
    for fila in arriba:
        celdas = [c for c in fila if c is not None and _texto(c)]
        texto = " ".join(norm_header(c) for c in celdas)
        if "RADICACION" not in texto:
            continue
        numero = ""
        m = _RE_RADICACION.search(texto)
        if m:
            numero = m.group(1)
        fecha = next((f for f in (_fecha(c) for c in celdas) if f is not None), None)
        return numero, fecha
    return "", None


def _fecha_de_elaboracion(abajo: list[tuple]) -> _dt.datetime | None:
    """La fecha que va debajo de «Elaborado Por:», al pie de la certificación."""
    for i, fila in enumerate(abajo):
        if any("ELABORADO" in norm_header(c) for c in fila if c is not None):
            for siguiente in abajo[i : i + 8]:
                for c in siguiente:
                    if isinstance(c, (_dt.datetime, _dt.date)):
                        return _fecha(c)
            return None
    return None


def _bloques(motivo: str) -> tuple[list[dict], str]:
    """Las glosas del motivo, en orden: [{codigo, cuerpo}], y lo que va antes de la
    primera (que debería ser nada)."""
    texto = (motivo or "").replace("\r\n", "\n").replace("\r", "\n")
    inicios = list(_RE_GLOSA.finditer(texto))
    if not inicios:
        return [{"codigo": "", "cuerpo": texto}], ""
    bloques = []
    for k, m in enumerate(inicios):
        fin = inicios[k + 1].start() if k + 1 < len(inicios) else len(texto)
        bloques.append({"codigo": "".join(m.groups()), "cuerpo": texto[m.end() : fin]})
    return bloques, texto[: inicios[0].start()].strip()


def _leer_bloque(bloque: dict) -> dict:
    """Las piezas de una glosa: sus ítems, o ella misma con el servicio que nombra.

    Devuelve {codigo, encabezado, piezas, total_escrito, sin_leer, notas}.
    """
    renglones = [r.strip() for r in bloque["cuerpo"].split("\n")]
    encabezado: list[str] = []
    items: list[dict] = []
    sin_leer: list[str] = []
    notas: list[str] = []
    total_escrito: int | None = None
    i = 0
    while i < len(renglones):
        r = renglones[i]
        i += 1
        if not r:
            continue
        if es_renglon_de_total(r):
            # «TOTAL $43.200», o «TOTAL» y la plata en el renglón de abajo.
            resto = re.sub(r"^\S+", "", r).strip()
            m = _RE_PLATA.match(resto) if resto else None
            if not m:
                while i < len(renglones) and not renglones[i]:
                    i += 1
                if i < len(renglones):
                    m = _RE_PLATA.match(renglones[i])
                    if m:
                        i += 1
            if m:
                total_escrito = a_entero(m.group(1))
            continue
        m = _RE_ITEM.match(r)
        if m:
            unitario = a_entero(m.group("unitario"))
            cantidad = int(m.group("cantidad")) if m.group("cantidad") else 0
            valor = a_entero(m.group("total")) if m.group("total") else unitario
            if cantidad and unitario * cantidad != valor:
                notas.append(
                    f"el ítem «{r}» no cuadra: {a_texto(unitario)} × {cantidad} son "
                    f"{a_texto(unitario * cantidad)}; va {a_texto(valor)}, lo que escribió"
                )
            items.append(
                {
                    "cod": m.group("cod").upper(),
                    "nombre": _plano(m.group("nombre")),
                    "unitario": unitario,
                    "cantidad": cantidad,
                    "valor": valor,
                    "detalle": _plano(r),
                }
            )
            continue
        (sin_leer if items else encabezado).append(r)
    texto = _plano(" ".join(encabezado))
    if items:
        piezas = [dict(it, texto=texto) for it in items]
    else:
        piezas = [_pieza_de_tarifa(texto, notas)]
    return {
        "codigo": bloque["codigo"],
        "encabezado": texto,
        "piezas": piezas,
        "total_escrito": total_escrito,
        "sin_leer": sin_leer,
        "notas": notas,
    }


def _pieza_de_tarifa(texto: str, notas: list[str]) -> dict:
    """La glosa sin ítems es una sola pieza: el servicio que nombra («A COD 129A02H
    INTERNACIÓN…») y el valor que va después del último «=»."""
    m = _RE_COD_NOMBRADO.search(texto)
    cod, nombre = (m.group(1).upper(), _plano(m.group(2))) if m else ("", "")
    iguales = _RE_IGUAL.findall(texto)
    valor = a_entero(iguales[-1]) if iguales else None
    cantidad = 0
    dif = _RE_DIF.search(texto)
    if dif:
        diferencia, cantidad = a_entero(dif.group(1)), int(dif.group(2))
        if valor is not None and diferencia * cantidad != valor:
            nota = (
                f"el texto de la Policía no cuadra: {a_texto(diferencia)} × {cantidad} son "
                f"{a_texto(diferencia * cantidad)}, y dice = {a_texto(valor)}"
            )
            if diferencia and valor % diferencia == 0:
                nota += f" (que son {valor // diferencia} × {a_texto(diferencia)})"
            notas.append(nota)
        cobrado, pactado = _RE_COBRADO.search(texto), _RE_PACTADO.search(texto)
        if cobrado and pactado:
            resta = a_entero(cobrado.group(1)) - a_entero(pactado.group(1))
            if resta != diferencia:
                notas.append(
                    f"cobrado menos pactado da {a_texto(resta)} y el texto dice DIF. "
                    f"{a_texto(diferencia)}"
                )
    return {
        "cod": cod,
        "nombre": nombre,
        "unitario": 0,
        "cantidad": cantidad,
        "valor": valor,
        "detalle": "",
        "texto": texto,
    }


def piezas_del_motivo(motivo: str, glosa: int) -> tuple[list[dict], list[str], bool]:
    """(las piezas con su código de glosa, las notas para REVISAR, si se partió).

    Las piezas se usan solo si todas tienen valor y suman al peso la columna
    VR. GLOSA. Si no, sale una sola pieza con el valor de la columna, el código
    de la primera glosa y el aviso de por qué.
    """
    bloques, antes = _bloques(motivo)
    leidos = [_leer_bloque(b) for b in bloques]
    notas: list[str] = []
    if antes:
        notas.append(AVISO_SIN_LEER.format(texto=_plano(antes)[:120]))
    piezas: list[dict] = []
    for b in leidos:
        notas.extend(b["notas"])
        notas.extend(AVISO_SIN_LEER.format(texto=t[:120]) for t in b["sin_leer"])
        piezas.extend(dict(p, codigo=b["codigo"]) for p in b["piezas"])
    totales = [b["total_escrito"] for b in leidos if b["total_escrito"] is not None]
    if totales and totales[-1] != glosa:
        notas.append(
            f"el motivo dice TOTAL {a_texto(totales[-1])} y la columna VR. GLOSA "
            f"{a_texto(glosa)}: va la columna"
        )
    sin_leer = any(b["sin_leer"] for b in leidos) or bool(antes)
    valores = [p["valor"] for p in piezas]
    if len(piezas) == 1:
        p = piezas[0]
        if p["valor"] is not None and p["valor"] != glosa:
            notas.append(
                f"el motivo dice {a_texto(p['valor'])} y la columna VR. GLOSA "
                f"{a_texto(glosa)}: va la columna"
            )
        return [dict(p, valor=glosa)], notas, False
    if not sin_leer and None not in valores and sum(valores) == glosa:
        return piezas, notas, True
    suman = sum(v for v in valores if v is not None)
    primera = piezas[0]
    notas.append(
        AVISO_NO_SUMAN.format(
            piezas=len(piezas),
            suman=a_texto(suman),
            glosa=a_texto(glosa),
            codigo=primera["codigo"] or "(ninguno)",
        )
    )
    return [dict(primera, valor=glosa)], notas, False


def leer_certificacion(ruta: Path, omitidos: list[dict] | None = None) -> dict:
    """La certificación: {radicado, fecha_radicacion, fecha_elaborado, facturas}.

    Cada factura: {fila, n, factura, facturado, glosa, aceptado, motivo, piezas,
    notas, partida}. Una factura con VR. GLOSA en cero no se toma como objeción
    y queda en `sin_glosa`. El renglón de los totales del pie no entra y se anota
    en `omitidos`, como una fila con valor pero sin factura (que nunca se pierde
    en silencio).
    """
    with _libro(str(ruta)) as wb:
        for ws in wb.worksheets:
            hallado = _cabecera(ws)
            if hallado:
                break
        else:
            raise ValueError(
                f"{ruta.name}: no encontré el cuadro de la certificación (los "
                "encabezados No.FACTURA, VR. GLOSA y MOTIVO DE GLOSA) en las primeras "
                f"{FILAS_CABECERA} filas de ninguna hoja."
            )
        fila_cabecera, col, arriba = hallado
        abajo = list(ws.iter_rows(min_row=fila_cabecera + 1, values_only=True))

    def dato(fila: tuple, campo: str) -> object:
        i = col.get(campo)
        return fila[i] if i is not None and i < len(fila) else None

    radicado, fecha_radicacion = _datos_del_lote(arriba)
    facturas: list[dict] = []
    sin_glosa: list[dict] = []
    for k, fila in enumerate(abajo):
        n_excel = fila_cabecera + 1 + k
        factura = _texto(dato(fila, "factura"))
        motivo = _texto(dato(fila, "motivo"))
        glosa_celda = dato(fila, "glosa")
        glosa = a_entero(glosa_celda)
        numero = _texto(dato(fila, "n"))
        if es_renglon_de_total(factura) or es_renglon_de_total(numero):
            anotar_omitido(omitidos, n_excel, OMITIDO_TOTAL, glosa, factura or numero)
            continue
        if not factura:
            if motivo and glosa:
                anotar_omitido(omitidos, n_excel, OMITIDO_SIN_FACTURA, glosa, motivo[:80])
            elif glosa and isinstance(glosa_celda, (int, float)):
                # Sin factura, sin motivo y con plata: el renglón de los totales.
                anotar_omitido(omitidos, n_excel, OMITIDO_TOTAL, glosa)
            continue  # el pie: «Elaborado Por:», la firma, la fecha
        registro = {
            "fila": n_excel,
            "n": numero,
            "factura": factura_larga(factura),
            "facturado": a_entero(dato(fila, "facturado")),
            "glosa": glosa,
            "aceptado": a_entero(dato(fila, "aceptado")),
            "motivo": motivo,
        }
        if glosa <= 0:
            sin_glosa.append(registro)
            continue
        piezas, notas, partida = piezas_del_motivo(motivo, glosa)
        registro.update(piezas=piezas, notas=notas, partida=partida)
        facturas.append(registro)
    return {
        "archivo": ruta.name,
        "radicado": radicado,
        "fecha_radicacion": fecha_radicacion,
        "fecha_elaborado": _fecha_de_elaboracion(abajo),
        "facturas": facturas,
        "sin_glosa": sin_glosa,
    }


def objeciones_de(certificacion: dict) -> list[dict]:
    """Las objeciones (una por pieza), en el orden de la certificación."""
    objeciones: list[dict] = []
    radicado = certificacion.get("radicado") or ""
    for f in certificacion["facturas"]:
        donde = " ".join(p for p in (f"rad. {radicado}" if radicado else "", f"N. {f['n']}") if p)
        for k, p in enumerate(f["piezas"]):
            detalle = f" ({p['detalle']})" if p["detalle"] else ""
            objeciones.append(
                {
                    "cxc": f["factura"],
                    "n": f["n"],
                    "fila": f["fila"],
                    "codigo": p["codigo"],
                    "cod_policia": p["cod"],
                    "servicio": p["nombre"],
                    "unitario": p["unitario"],
                    "cantidad": p["cantidad"],
                    "valor": p["valor"],
                    "detalle": p["detalle"],
                    "texto": f"POLICIA {donde}: {p['texto']}{detalle}".strip(),
                    # Las notas de la factura van una vez, con su primera pieza.
                    "avisos": list(f["notas"]) if k == 0 else [],
                    "partida": f["partida"],
                }
            )
    return objeciones


def leer_policia(ruta: Path, omitidos: list[dict] | None = None) -> list[dict]:
    """Atajo: las objeciones de una certificación."""
    return objeciones_de(leer_certificacion(ruta, omitidos))


def fecha_del_lote(certificacion: dict) -> _dt.datetime | None:
    """La fecha del nombre de los archivos: la de la radicación; si no, la de
    elaboración."""
    return certificacion.get("fecha_radicacion") or certificacion.get("fecha_elaborado")


# ─── El servicio de cada pieza ───────────────────────────────────────────────


def _sin_la_h(codigo: str) -> set[str]:
    """129A02H → las formas del 129A02. El motor común solo quita la H de un
    CUPS de puros números (903883H); éste trae letras."""
    base = re.sub(r"[^A-Z0-9]", "", norm_header(codigo))
    return variantes_codigo(base[:-1]) if len(base) > 2 and base.endswith("H") else set()


def _linea_del_codigo(mismas: list[LineaDgh], valor: int) -> LineaDgh:
    """Entre los renglones del DGH con ese código, el de ese valor que menos se
    haya usado; si ninguno vale eso, uno que alcance; si no, el mayor."""

    def clave(x: LineaDgh):
        igual = abs(x.valor - valor) < 1
        alcanza = x.valor >= valor
        return (igual, alcanza, -x.usos, -x.valor if alcanza else x.valor)

    return max(mismas, key=clave)


def _completar(o: dict, lineas: list[LineaDgh]) -> tuple[LineaDgh, str]:
    """El servicio de la factura con que se completa una pieza que no cruzó: el
    que más palabras del nombre comparte; después, el que vale lo mismo. Entre
    iguales, uno que alcance para lo objetado y que menos se haya usado. Nunca
    sale de la factura."""
    mias = palabras_del_nombre(o["servicio"])

    def comunes(x: LineaDgh) -> int:
        return len(mias & palabras_del_nombre(x.descripcion))

    def mismo_valor(x: LineaDgh) -> bool:
        return abs(x.valor - o["valor"]) < 1 or bool(
            o.get("unitario") and abs(x.unitario - o["unitario"]) < 1
        )

    def clave(x: LineaDgh):
        alcanza = x.valor >= o["valor"]
        return (comunes(x), mismo_valor(x), alcanza, -x.usos, -x.valor if alcanza else x.valor)

    elegido = max(lineas, key=clave)
    lo_nombra, vale_igual = comunes(elegido) > 0, mismo_valor(elegido)
    if lo_nombra and vale_igual:
        por_que = "lo nombra y vale lo mismo"
    elif lo_nombra:
        por_que = "lo nombra"
    elif vale_igual:
        por_que = "vale lo mismo"
    else:
        por_que = "ninguno se parece"
    if elegido.valor < o["valor"]:
        por_que += f"; OJO: vale {a_texto(elegido.valor)}, menos de lo objetado"
    return elegido, por_que


def _por_el_codigo(o: dict, lineas: list[LineaDgh]) -> Cruce | None:
    """El cruce cuando el código que nombra la Policía está en la factura (tal
    cual, o sin la H del hospital), o `None`."""
    nombrado = _texto(o["cod_policia"]).upper()
    if not nombrado:
        return None
    variantes = variantes_codigo(nombrado)
    mismas = [x for x in lineas if variantes & x.codigos]
    sin_h = False
    if not mismas:
        otras = _sin_la_h(nombrado)
        mismas = [x for x in lineas if otras & x.codigos]
        sin_h = bool(mismas)
    if not mismas:
        return None
    codigos = sorted({str(x.codigo) for x in mismas})
    if len(codigos) > 1:
        cruce = resolver_servicio(
            mismas,
            codigo=nombrado,
            descripcion=o["servicio"],
            valor=o["valor"],
            valor_unitario=o.get("unitario") or 0,
        )
        if cruce.linea is None:
            # Ninguno se le parece más: de todos modos es uno de ésos.
            elegido, _ = _completar(o, mismas)
            elegido.usos += 1
            cruce = Cruce(elegido, "BAJA", cruce.motivos, cruce.puntaje)
        varios = AVISO_VARIOS.format(
            policia=nombrado, cuales=" y ".join(codigos), puesto=cruce.linea.codigo
        )
        cruce.aviso = "; ".join(a for a in (cruce.aviso, varios) if a)
        return cruce
    linea = _linea_del_codigo(mismas, o["valor"])
    linea.usos += 1
    if sin_h:
        motivo = MOTIVO_SIN_LA_H.format(policia=nombrado, dgh=linea.codigo)
    elif nombrado == str(linea.codigo).upper():
        motivo = MOTIVO_CODIGO
    else:
        motivo = MOTIVO_CODIGO_ESCRITO.format(policia=nombrado, dgh=linea.codigo)
    return Cruce(linea, "ALTA", motivo, 9.0)


def cruzar(o: dict, lineas: list[LineaDgh]) -> tuple[Cruce, str]:
    """(el cruce, el aviso para REVISAR) de una pieza."""
    if not lineas:
        return Cruce(aviso=AVISO_SIN_FACTURA), AVISO_SIN_FACTURA
    cruce = _por_el_codigo(o, lineas)
    if cruce is not None:
        return cruce, cruce.aviso
    cruce = resolver_servicio(
        lineas,
        codigo=o["cod_policia"],
        descripcion=o["servicio"],
        valor=o["valor"],
        valor_unitario=o.get("unitario") or 0,
    )
    if cruce.linea is None:
        # DGH-06: ninguna celda vacía. Se completa, no se cruza (DGH-10).
        elegido, por_que = _completar(o, lineas)
        elegido.usos += 1
        aviso = AVISO_COMPLETADO.format(porque=por_que)
        if cruce.candidato:
            aviso += f" — {cruce.candidato}"
        return Cruce(elegido, "BAJA", cruce.motivos, cruce.puntaje), aviso
    aviso = cruce.aviso
    if cruce.confianza != "ALTA" and not aviso:
        # Lo que no es seguro va a REVISAR, con su porqué.
        aviso = (
            AVISO_OTRO_CODIGO.format(policia=o["cod_policia"])
            if o["cod_policia"]
            else AVISO_SIN_CODIGO_SERVICIO
        )
    return cruce, aviso


def _dias_de_mas(o: dict, slnserpro: str, lineas: list[LineaDgh]) -> str:
    """La Policía cuenta más unidades (días) de las que la factura tiene de ese
    servicio: «DIF. $21.900 * 5» con 2 días facturados."""
    if not (o.get("cantidad") and slnserpro and not o.get("detalle")):
        return ""
    variantes = variantes_codigo(slnserpro)
    facturadas = sum(int(x.cantidad or 0) for x in lineas if variantes & x.codigos)
    if facturadas and o["cantidad"] > facturadas:
        return (
            f"la Policía cuenta {o['cantidad']} y la factura tiene {facturadas} de "
            f"{slnserpro} en el DGH"
        )
    return ""


def construir_filas(
    objeciones: list[dict],
    fecha: _dt.datetime,
    servicios_dgh: dict[str, list[LineaDgh]],
    trazas: list[dict] | None = None,
) -> list[dict]:
    """Los renglones del formato OBJECIONES, uno por pieza."""
    consec: dict[str, int] = {}
    for lineas in servicios_dgh.values():
        for x in lineas:
            x.usos = 0

    filas: list[dict] = []
    for o in objeciones:
        consec.setdefault(o["cxc"], len(consec) + 1)
        lineas = servicios_dgh.get(o["cxc"], [])
        cruce, aviso = cruzar(o, lineas)
        slnserpro = cruce.linea.codigo if cruce.linea is not None else ""
        avisos = [*o["avisos"], aviso, _dias_de_mas(o, slnserpro, lineas)]
        if not o["codigo"]:
            avisos.append(AVISO_SIN_CODIGO)
        elif MANUAL and o["codigo"] not in MANUAL:
            avisos.append(AVISO_FUERA_DEL_MANUAL.format(codigo=o["codigo"]))
        etiqueta = " ".join(p for p in (o["cod_policia"], o["servicio"]) if p)
        filas.append(
            {
                "CDCONSEC": str(consec[o["cxc"]]),
                "CDFECDOC": fecha,
                "CRNCXC": o["cxc"],
                "CROFECOBJ": fecha,
                "CROREFERE": None,
                "CROOBSERV": None,
                "CROCLAOBJ": CROCLAOBJ_CONST,
                "CRNCLAOBJ": None,
                "GENUSUARIO4": GENUSUARIO4_CONST,
                "CRNCONOBJ": o["codigo"] or None,
                "SLNSERPRO": slnserpro or None,
                "IDRIPS": None,
                "CTNCENCOS": None,  # siempre vacía (DGH-04)
                "CROVALOBJ": o["valor"],
                "CRDOBSERV": construir_crdobserv(o["codigo"], etiqueta, o["texto"], o["valor"]),
                "CROTIPOBJ": None,  # por factura, al final
            }
        )
        if trazas is not None:
            tz = traza(
                factura=o["cxc"],
                codigo_objecion=o["codigo"],
                valor=o["valor"],
                cod_entidad=f"{o['cod_policia']} (N. {o['n']})".strip(),
                desc_entidad=o["servicio"],
                unitario_entidad=o.get("unitario") or 0,
                observacion=o["texto"],
                cruce=cruce,
            )
            tz["aviso"] = "; ".join(a for a in avisos if a)
            trazas.append(tz)
    # CROTIPOBJ por factura, con los códigos que de verdad quedaron (DGH-05).
    por_factura: dict[str, set[str]] = defaultdict(set)
    for f in filas:
        if f["CRNCONOBJ"]:
            por_factura[f["CRNCXC"]].add(f["CRNCONOBJ"])
    for f in filas:
        f["CROTIPOBJ"] = crotipobj_factura(por_factura[f["CRNCXC"]])
    return filas


# ─── Lo que el auditor tiene que ver antes de subir ──────────────────────────


def codigos_cambiados(
    objeciones: list[dict], filas: list[dict], servicios_dgh: dict[str, list[LineaDgh]]
) -> tuple[list[str], list[str]]:
    """(los que quedaron con otro código, los que quedaron sin la H del hospital).

    Una línea por pareja, con cuántas piezas y la plata."""
    cambiados: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    sin_h: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for o, f in zip(objeciones, filas):
        puesto = str(f["SLNSERPRO"] or "")
        nombrado = _texto(o["cod_policia"]).upper()
        if not puesto or not nombrado:
            continue
        linea = [x for x in servicios_dgh.get(o["cxc"], []) if str(x.codigo) == puesto]
        if any(variantes_codigo(nombrado) & x.codigos for x in linea):
            continue  # el mismo, o el mismo escrito distinto (FMQ0179-2 = FMQ01792)
        destino = sin_h if any(_sin_la_h(nombrado) & x.codigos for x in linea) else cambiados
        destino[(o["cxc"], nombrado, puesto)].append(o["valor"])

    def lista(cuenta: dict) -> list[str]:
        return [
            f"{cxc}: {policia} de la Policía → {dgh} del DGH, en {len(v)} renglón(es) por "
            f"{a_texto(sum(v))}"
            for (cxc, policia, dgh), v in sorted(cuenta.items())
        ]

    return lista(cambiados), lista(sin_h)


def avisos_del_lote(
    certificacion: dict,
    objeciones: list[dict],
    filas: list[dict],
    servicios_dgh: dict[str, list[LineaDgh]],
) -> list[str]:
    """Lo que el auditor tiene que saber del lote antes de subirlo."""
    avisos: list[str] = []
    for f in certificacion["facturas"]:
        lineas = servicios_dgh.get(f["factura"])
        if lineas is None:
            avisos.append(
                f"{f['factura']} no está en el export del DGH: sus renglones no tienen de "
                "dónde sacar el servicio."
            )
            continue
        facturado = sum(x.valor for x in lineas)
        if f["facturado"] and facturado != f["facturado"]:
            avisos.append(
                f"{f['factura']}: la Policía dice que la factura vale "
                f"{a_texto(f['facturado'])} y los servicios del DGH suman "
                f"{a_texto(facturado)}. Revisar que el export esté completo."
            )
        if f["aceptado"]:
            avisos.append(
                f"{f['factura']}: la certificación trae {a_texto(f['aceptado'])} en VALOR "
                "ACEPTADO IPS. Va el VR. GLOSA completo, como en todas las entidades."
            )
    if certificacion.get("sin_glosa"):
        cuales = ", ".join(f["factura"] for f in certificacion["sin_glosa"][:10])
        avisos.append(
            f"{len(certificacion['sin_glosa'])} factura(s) de la certificación tienen VR. "
            f"GLOSA en cero y no van al archivo: {cuales}."
        )
    partidas = [f for f in certificacion["facturas"] if f.get("partida")]
    if partidas:
        renglones = sum(len(f["piezas"]) for f in partidas)
        avisos.append(
            f"{len(partidas)} factura(s) traen varias glosas o la hoja de gastos ítem por "
            f"ítem: van en {renglones} renglones, uno por servicio, y suman lo mismo que la "
            "columna VR. GLOSA (" + ", ".join(f["factura"] for f in partidas) + ")."
        )
    cambiados, sin_h = codigos_cambiados(objeciones, filas, servicios_dgh)
    if cambiados:
        avisos.append(
            "La Policía nombra códigos que la factura no tiene en DGH. El cruce los ubicó "
            "por el nombre y el valor (lo que no quedó en ALTA está en REVISAR): "
            + "; ".join(cambiados)
            + "."
        )
    if sin_h:
        avisos.append(
            "Mismo servicio, escrito distinto en el DGH de esa factura (va el del DGH, que "
            "es el que DGH acepta): " + "; ".join(sin_h) + "."
        )
    return avisos


# ─── CLI ─────────────────────────────────────────────────────────────────────


def _parse_fecha(texto: str | None) -> _dt.datetime:
    if not texto:
        hoy = _dt.date.today()
        return _dt.datetime(hoy.year, hoy.month, hoy.day)
    try:
        return _dt.datetime.strptime(texto.strip(), "%Y-%m-%d")
    except ValueError:
        logger.error("--fecha inválida: %r (use AAAA-MM-DD, p. ej. 2026-12-14)", texto)
        sys.exit(2)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--entrada", type=Path, required=True, help="Certificación de glosa de la Policía (.xlsx)"
    )
    ap.add_argument(
        "--servicios-dgh",
        type=Path,
        required=True,
        help="Export de servicios facturados del DGH de esas facturas",
    )
    ap.add_argument(
        "--salida",
        type=Path,
        default=None,
        help="OBJECIONES_….xlsx que se sube (por defecto, en la carpeta de la certificación)",
    )
    ap.add_argument(
        "--reporte-cruce",
        type=Path,
        default=None,
        help="CRUCE_….xlsx, con la hoja REVISAR (por defecto, junto al de OBJECIONES)",
    )
    ap.add_argument("--fecha", default=None, help="Fecha del cargue (AAAA-MM-DD); por defecto, hoy")
    args = ap.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )
    for ruta in (args.entrada, args.servicios_dgh):
        if not ruta.is_file():
            logger.error("No existe el archivo: %s", ruta)
            return 1

    omitidos: list[dict] = []
    try:
        logger.info("Leyendo la certificación: %s", args.entrada.name)
        certificacion = leer_certificacion(args.entrada, omitidos)
        logger.info("Leyendo el export del DGH (puede tardar un minuto): %s", args.servicios_dgh)
        servicios_dgh = leer_servicios_dgh(args.servicios_dgh, avisar=logger.warning)
    except ValueError as e:
        logger.error(str(e))
        return 1
    objeciones = objeciones_de(certificacion)
    glosado = sum(f["glosa"] for f in certificacion["facturas"])
    logger.info(
        "  Radicación %s del %s (elaborada el %s): %d factura(s) glosadas por %s.",
        certificacion["radicado"] or "?",
        f"{certificacion['fecha_radicacion']:%d/%m/%Y}"
        if certificacion["fecha_radicacion"]
        else "?",
        f"{certificacion['fecha_elaborado']:%d/%m/%Y}" if certificacion["fecha_elaborado"] else "?",
        len(certificacion["facturas"]),
        a_texto(glosado),
    )
    fecha = _parse_fecha(args.fecha)
    lote = fecha_del_lote(certificacion) or fecha
    salida = args.salida or args.entrada.parent / f"{PREFIJO_OBJECIONES}_{lote:%d%m%Y}.xlsx"
    reporte = args.reporte_cruce or salida.with_name(
        salida.name.replace(PREFIJO_OBJECIONES, PREFIJO_CRUCE, 1)
        if PREFIJO_OBJECIONES in salida.name
        else f"CRUCE_{salida.name}"
    )

    trazas: list[dict] = []
    filas = construir_filas(objeciones, fecha, servicios_dgh, trazas)
    cuenta = {k: sum(1 for t in trazas if t["confianza"] == k) for k in ("ALTA", "MEDIA", "BAJA")}
    logger.info("    ALTA=%d  MEDIA=%d  BAJA=%d", cuenta["ALTA"], cuenta["MEDIA"], cuenta["BAJA"])
    vacias = sum(1 for f in filas if not f["SLNSERPRO"])
    logger.info(
        "  SLNSERPRO: %d de %d con código%s",
        len(filas) - vacias,
        len(filas),
        f"  ⚠ {vacias} EN BLANCO: DGH rechaza el archivo así" if vacias else " (ninguna vacía)",
    )
    revision = [
        {
            "factura": f["CRNCXC"],
            "slnserpro": f["SLNSERPRO"],
            "ctncencos": f["CTNCENCOS"],
            "crotipobj": f["CROTIPOBJ"],
            "codigo_glosa": f["CRNCONOBJ"],
            "valor": f["CROVALOBJ"],
        }
        for f in filas
    ]
    verificar_reglas(revision, servicios_dgh, avisar=logger.info)
    va = sum(int(f["CROVALOBJ"] or 0) for f in filas)
    avisos = avisos_de_omitidos(omitidos, glosado)
    avisos.extend(aviso_del_total(glosado, va))
    avisos.extend(avisos_de_valor(revision, servicios_dgh))
    avisos.extend(avisos_del_lote(certificacion, objeciones, filas, servicios_dgh))
    for aviso in avisos:
        logger.warning("  ⚠ %s", aviso)

    escribir_objeciones(filas, salida)
    logger.info("\nOBJECIONES: %d renglones → %s", len(filas), salida)
    escribir_reporte_cruce(trazas, reporte, entidad=ENTIDAD)
    revisar = sum(1 for t in trazas if t["aviso"] or t["confianza"] in ("BAJA", "SIN CRUCE"))
    logger.info("Detalle del cruce: %s (%d en la hoja REVISAR).", reporte, revisar)
    logger.info(
        "  Facturas: %d  |  Glosado por la Policía: %s  |  En el archivo: %s%s",
        len(certificacion["facturas"]),
        a_texto(glosado),
        a_texto(va),
        "  (cuadra)" if va == glosado else f"  NO CUADRA por {a_texto(glosado - va)}",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
