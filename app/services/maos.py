"""Material de osteosíntesis: el precio institucional y la norma que lo respalda.

LA GLOSA QUE ESTO CONTESTA. La EPS objeta el valor del material de
osteosíntesis diciendo que «no está pactado», que «excede tarifas» o —el caso
del Dispensario Médico— que el dispositivo «no está soportado con factura de
compra». Hasta ahora el auditor tenía que abrir el Anexo 09 en PDF —veintinueve
páginas y más de mil códigos— buscar la fila a ojo, y redactar a mano.

Acá el código FMO devuelve su precio oficial y la cita de la resolución que lo
creó, lista para pegar en el dictamen.

LA NORMA VIGENTE. **Resolución 100 del 6 de marzo de 2026** del Gerente de la
E.S.E. HUS, «Por medio de la cual se actualizan Códigos y Tarifas
Institucionales para MATERIAL DE OSTEOSÍNTESIS». Su ARTÍCULO SEGUNDO **derogó
el artículo primero de la Resolución 194 del 15 de mayo de 2025** y dejó sin
efecto el anexo 9 de aquella.

POR QUÉ ESTE MÓDULO GUARDA LAS DOS (17-09-2026). El motor venía respondiendo
con los precios de la Resolución 194 —derogada hace seis meses— y nadie lo
había notado. Al cruzar los dos anexos: de 1.115 códigos que están en ambos,
**1.106 subieron de precio y 9 bajaron**. Los que subieron hacían que el
dictamen cotizara de menos (se regalaba la diferencia). Los que bajaron son
peores: la PLACA LCP ANGOSTA CONVENCIONAL DE 4.5 MM figuraba en $2.601.900 y
hoy el acto en firme dice $189.200 — un dictamen con ese número documenta, de
puño y letra del hospital, un cobro por encima de su propia tarifa.

Se guardan las dos porque una factura se defiende con la tarifa que regía el
día del servicio, no con la de hoy: una atención de enero de 2026 se sostiene
con la Resolución 194, y una de agosto con la 100. Por eso `buscar()` recibe
la fecha.

EL SUSTENTO JURÍDICO, que es lo que la EPS tiene que reconocer: el Decreto
2423 de 1996 en su artículo 87 habilita a la institución a fijar el precio
cuando presta un servicio no previsto en el manual tarifario, y el Decreto 887
de 2001 hace obligatorias esas tarifas en los eventos que regula. Por eso un
código FMO con precio en el Anexo 09 **sí está pactado**: lo pactó un acto
administrativo, no una cotización suelta.

Y HAY PRUEBA DE QUE LA ENTIDAD LO SABE. La Resolución 100 y su Anexo 09 se
enviaron por correo a las Entidades Responsables de Pago el **10 de marzo de
2026** desde contratacionsalud@hus.gov.co. Cuando la entidad glosa «sobrecosto
sin lista de precios», esa fecha es la respuesta: el principio de publicidad
está cumplido y consta.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

logger = logging.getLogger("motor_glosas")

_DATOS = Path(__file__).resolve().parent.parent / "data"

# ─── Las resoluciones, para citarlas ──────────────────────────────────────
# El orden es cronológico y la vigencia se lee de acá: la última cuyo
# `desde` ya pasó es la que manda.

RES_194_2025: dict[str, Any] = {
    "numero": "Resolución No. 194 de 2025",
    "fecha": "15 de mayo de 2025",
    "archivo": "maos_res194.json",
    "desde": date(2025, 5, 16),
    "hasta": date(2026, 3, 6),
    "expide": "Gerencia de la E.S.E. Hospital Universitario de Santander",
    "objeto": (
        "Por medio de la cual se crean Códigos y Tarifas Institucionales para "
        "MATERIAL DE OSTEOSINTESIS, en la Empresa Social del Estado Hospital "
        "Universitario de Santander"
    ),
    "anexo": "ANEXO No. 9 — Material de osteosíntesis (parte integral de la resolución)",
    "deroga": (
        "El artículo noveno de la Resolución No. 171 del 30 de abril de 2024, "
        "dejando sin efecto su anexo 9"
    ),
    "vigencia": "DEROGADA por el artículo segundo de la Resolución No. 100 del 6 de marzo de 2026",
    "derogada": True,
}

RES_100_2026: dict[str, Any] = {
    "numero": "Resolución No. 100 de 2026",
    "fecha": "6 de marzo de 2026",
    "archivo": "maos_res100.json",
    "desde": date(2026, 3, 7),
    "hasta": None,
    "expide": "Gerencia de la E.S.E. Hospital Universitario de Santander",
    "objeto": (
        "Por Medio de la cual se actualizan Códigos y Tarifas Institucionales "
        "para MATERIAL DE OSTEOSÍNTESIS, en la Empresa Social del Estado "
        "Hospital Universitario de Santander"
    ),
    "anexo": "ANEXO No. 9 — Material de osteosíntesis (parte integral de la resolución)",
    "deroga": (
        "El ARTÍCULO PRIMERO de la Resolución No. 194 del 15 de mayo de 2025, "
        "dejando sin efecto su anexo 9 - material de osteosíntesis"
    ),
    "vigencia": (
        "En firme desde el día siguiente a su publicación, conforme al "
        "artículo 87 de la Ley 1437 de 2011 (artículo séptimo)"
    ),
    "derogada": False,
}

RESOLUCIONES: tuple[dict[str, Any], ...] = (RES_194_2025, RES_100_2026)

# La que manda hoy. Se deja con el nombre viejo porque el router y las
# pruebas la citan así.
RESOLUCION = RES_100_2026

# ─── El parágrafo del artículo primero ────────────────────────────────────
# Literal de la Resolución 100. Vale cuando el material NO está en el anexo:
# el hospital no queda sin tarifa, la fija la fórmula.
FORMULA_NO_LISTADO: dict[str, str] = {
    "norma": "Resolución No. 100 de 2026, artículo primero, parágrafo",
    "texto": (
        "El material de osteosíntesis que no esté incluido en el anexo 09, se "
        "cobrará bajo la siguiente fórmula: Precio de Venta = Costo / "
        "(1-utilidad del 20%), que equivale a decir P.V.= C / (1 – 0.20)."
    ),
    "para_que": (
        "Cuando el material no figura en el Anexo 09 la tarifa no queda al aire: "
        "el mismo acto administrativo fija cómo se calcula."
    ),
}

# ─── La prueba de que la entidad la recibió ───────────────────────────────
# Correo verificado: contratacionsalud@hus.gov.co, martes 10 de marzo de 2026,
# 9:19 a. m., con los dos adjuntos. Entre los destinatarios está DMBUG
# REGIONAL II, que es el Dispensario Médico de Bucaramanga.
NOTIFICACION: dict[str, Any] = {
    "fecha": date(2026, 3, 10),
    "fecha_texto": "10 de marzo de 2026",
    "remitente": "contratacionsalud@hus.gov.co (Contratación Salud E.S.E. HUS)",
    "asunto": "RESOLUCION 100 DE 2026",
    "adjuntos": (
        "RESOLUCION 100 DE 2026_0001.pdf",
        "ANEXO 09 - MATERIAL DE OSTEOSINTESIS.pdf",
    ),
    "para_que": (
        "Acredita el principio de publicidad frente a las Entidades "
        "Responsables de Pago: la lista de precios institucional les fue "
        "comunicada con seis meses de antelación."
    ),
}

# Los considerandos que dan el sustento. Se citan tal cual: una EPS que
# objeta «tarifa no pactada» sobre material de osteosíntesis tiene que
# responder a estos dos decretos, no a una cotización del hospital.
SUSTENTO: tuple[dict[str, str], ...] = (
    {
        "norma": "Decreto 2423 de 1996, artículo 87",
        "texto": (
            "Por las circunstancias de orden tecnológico, cuando alguna Institución "
            "Prestadora de Servicios de Salud realice un procedimiento no previsto en "
            "el presente manual tarifario, podrá fijar el valor correspondiente."
        ),
        "para_que": (
            "Es la habilitación legal para que el HUS fije por acto administrativo el "
            "precio del material de osteosíntesis."
        ),
    },
    {
        "norma": "Decreto 887 de 2001, artículo 1",
        "texto": (
            "Las tarifas dispuestas por el Decreto 2423 de 1996 serán de obligatorio "
            "cumplimiento en los casos originados por accidentes de tránsito, "
            "desastres naturales, atentados terroristas y los demás eventos "
            "catastróficos."
        ),
        "para_que": "Hace obligatorias esas tarifas en los eventos que regula.",
    },
)

_RE_FMO = re.compile(r"\bFMO\s*-?\s*(\d{3,6})\b", re.I)


def cita(res: dict[str, Any]) -> str:
    """«RESOLUCIÓN No. 100 DEL 6 DE MARZO DE 2026», sin repetir el año.

    El número del acto ya trae «de 2026» y la fecha también: pegados daban
    «RESOLUCIÓN No. 100 DE 2026 DEL 6 DE MARZO DE 2026». En un escrito que se
    radica eso se lee como descuido.
    """
    numero = re.sub(r"\s+DE\s+\d{4}\s*$", "", res["numero"], flags=re.I)
    return f"{numero} DEL {res['fecha']}".upper()


# ─── La fecha del servicio ────────────────────────────────────────────────


def _a_fecha(valor: Any) -> date | None:
    """Acepta lo que llega de verdad: un `date`, un ISO o un `dd/mm/aaaa`.

    El export del DGH escribe `11/08/2026 13:26`; la API manda `2026-08-11`.
    Si no se entiende, se devuelve None y quien llama decide — no se asume
    una fecha, que sería elegir una resolución a dedo.
    """
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip().replace("T", " ").split(" ")[0]
    if not texto:
        return None
    try:
        return date.fromisoformat(texto)
    except ValueError:
        pass  # adorno: no es ISO: se prueba DD/MM/AAAA
    m = re.match(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$", texto)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None
    return None


def resolucion_vigente(fecha: Any = None) -> dict[str, Any]:
    """Qué acto administrativo rige el precio de una factura de esa fecha.

    Sin fecha se devuelve el que está en firme hoy, que es lo que quiere el
    buscador de la pantalla. Con fecha manda la del servicio: una atención de
    enero de 2026 se defiende con la Resolución 194 aunque hoy rija la 100.
    """
    f = _a_fecha(fecha)
    if f is None:
        return RES_100_2026
    for res in reversed(RESOLUCIONES):
        if f >= res["desde"]:
            return res
    return RES_194_2025


def zona_gris(fecha: Any = None) -> str:
    """Advertencia cuando la fecha cae donde el acto todavía no era oponible.

    La Resolución 100 lleva fecha del 6 de marzo de 2026 y queda en firme «el
    día siguiente a su publicación» (artículo séptimo). La publicación no
    consta en el expediente; lo que sí consta es el correo a las ERP del 10 de
    marzo. Entre el 6 y el 10 no se afirma nada: se avisa.
    """
    f = _a_fecha(fecha)
    if f is None:
        return ""
    if RES_100_2026["desde"] <= f < NOTIFICACION["fecha"]:
        return (
            "La fecha cae entre la expedición de la Resolución 100 (6 de marzo de "
            "2026) y el correo que la socializó a las ERP (10 de marzo de 2026). "
            "Antes de radicar, confirmá la fecha de publicación en el sitio web "
            "institucional: de ella depende desde cuándo el acto es oponible."
        )
    return ""


# ─── El catálogo ──────────────────────────────────────────────────────────


@lru_cache(maxsize=4)
def _catalogo_de(archivo: str) -> dict[str, dict[str, Any]]:
    """El Anexo 09 de una resolución, leído una sola vez.

    Si el archivo no está, se devuelve vacío en vez de reventar: un dictamen
    no puede caerse porque falte un catálogo de consulta.
    """
    try:
        return json.loads((_DATOS / archivo).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _catalogo(fecha: Any = None) -> dict[str, dict[str, Any]]:
    return _catalogo_de(resolucion_vigente(fecha)["archivo"])


def normalizar_codigo(codigo: str) -> str:
    """`fmo 482`, `FMO-00482`, `FMO00482` → `FMO00482`.

    La EPS y el ERP escriben el código de formas distintas, y un guion de más
    hacía que no se encontrara la tarifa que sí existe.
    """
    m = _RE_FMO.search(codigo or "")
    if not m:
        return (codigo or "").strip().upper()
    return "FMO" + m.group(1).zfill(5)


def buscar(codigo: str, fecha: Any = None) -> dict[str, Any] | None:
    """El precio institucional de un código FMO, con su respaldo normativo.

    `fecha` es la del servicio o la factura. Sin ella se usa el acto en firme
    hoy.
    """
    cod = normalizar_codigo(codigo)
    res = resolucion_vigente(fecha)
    ficha = _catalogo_de(res["archivo"]).get(cod)
    if ficha is None:
        return None
    salida = {
        "codigo": cod,
        "descripcion": ficha["descripcion"],
        "precio": ficha["precio"],
        "cantidad": ficha["cantidad"],
        "grupo": ficha["grupo"],
        "resolucion": res,
    }
    if ficha.get("seccion"):
        salida["seccion"] = ficha["seccion"]
    aviso = zona_gris(fecha)
    if aviso:
        salida["advertencia"] = aviso
    return salida


def comparar_actos(codigo: str) -> dict[str, Any] | None:
    """Qué decía el anexo derogado y qué dice el vigente, para el mismo código.

    Existe para poder auditar respuestas ya radicadas: si un dictamen viejo
    citó el precio de la Resolución 194 para un servicio de 2026, acá se ve
    de cuánto es la diferencia y para qué lado.
    """
    cod = normalizar_codigo(codigo)
    viejo = _catalogo_de(RES_194_2025["archivo"]).get(cod)
    nuevo = _catalogo_de(RES_100_2026["archivo"]).get(cod)
    if viejo is None and nuevo is None:
        return None
    p_viejo = viejo["precio"] if viejo else None
    p_nuevo = nuevo["precio"] if nuevo else None
    if p_viejo is None:
        estado = "solo en el anexo vigente"
    elif p_nuevo is None:
        estado = "salió del anexo vigente"
    elif p_nuevo > p_viejo:
        estado = "subió"
    elif p_nuevo < p_viejo:
        estado = "bajó"
    else:
        estado = "igual"
    return {
        "codigo": cod,
        "descripcion": (nuevo or viejo)["descripcion"],
        "precio_res194": p_viejo,
        "precio_res100": p_nuevo,
        "diferencia": (p_nuevo - p_viejo)
        if (p_viejo is not None and p_nuevo is not None)
        else None,
        "estado": estado,
    }


def coincidencias_por_texto(texto: str, fecha: Any = None) -> list[dict[str, Any]]:
    """TODOS los materiales cuya descripción trae esas palabras, del más barato
    al más caro.

    11-11-2026. `buscar_por_texto` cortaba en 20 sin decirlo: «tornillo
    cortical 3.5» tiene 24, y los cuatro más caros no se veían. Cada resultado
    trae su `grupo` y su `seccion` (el juego al que pertenece), que es lo que
    distingue a dos materiales con la misma descripción y distinto precio.
    """
    palabras = [p for p in (texto or "").upper().split() if len(p) > 2]
    if not palabras:
        return []
    salida = []
    for cod, f in _catalogo(fecha).items():
        desc = f["descripcion"].upper()
        if all(p in desc for p in palabras):
            salida.append({"codigo": cod, **f})
    salida.sort(key=lambda x: (x["precio"], x["codigo"]))
    return salida


def buscar_por_texto(texto: str, limite: int = 20, fecha: Any = None) -> list[dict[str, Any]]:
    """Busca por descripción cuando el auditor no tiene el código a mano.

    Es lo normal: la glosa de la EPS dice «tornillo cortical 3.5», no
    «FMO00482». Devuelve los primeros `limite`; cuántos hay en total lo dice
    `coincidencias_por_texto`.
    """
    return coincidencias_por_texto(texto, fecha)[:limite]


def codigos_en(texto: str) -> list[str]:
    """Todos los códigos FMO que aparecen en un texto de glosa."""
    vistos, salida = set(), []
    for m in _RE_FMO.finditer(texto or ""):
        cod = "FMO" + m.group(1).zfill(5)
        if cod not in vistos:
            vistos.add(cod)
            salida.append(cod)
    return salida


def precio_por_valor(valor: int | float, fecha: Any = None) -> list[dict[str, Any]]:
    """Qué material del anexo vale exactamente eso.

    Nació del renglón 814712 del Dispensario: la factura cobró $5.369.500 bajo
    el CUPS del procedimiento, y ese valor es —peso por peso y una sola vez en
    todo el anexo— el de las SUTURAS MENISCALES. Devolver la lista completa y
    no un único resultado es a propósito: si empatan dos, el auditor decide
    (regla 6 del proyecto, no se adivina).
    """
    try:
        v = int(round(float(valor)))
    except (TypeError, ValueError):
        return []
    if v <= 0:
        return []
    return [{"codigo": cod, **f} for cod, f in _catalogo(fecha).items() if int(f["precio"]) == v]


def defensa_para(codigo: str, fecha: Any = None, eps: str | None = None) -> str | None:
    """El párrafo listo para el dictamen, con el precio y la norma.

    Se escribe en el estilo de las respuestas del hospital: mayúsculas, un
    solo párrafo, citando el acto administrativo y su sustento legal. Desde el
    17-09-2026 cierra con la fecha del correo que socializó el tarifario: es
    lo que contesta el «sobrecosto sin lista de precios».
    """
    ficha = buscar(codigo, fecha)
    if ficha is None:
        return None
    res = ficha["resolucion"]
    # El separador de miles va aparte: aplicar el reemplazo sobre todo el
    # párrafo convertía en punto cualquier coma del texto.
    pesos = f"{ficha['precio']:,.0f}".replace(",", ".")
    return (
        f"EL MATERIAL DE OSTEOSÍNTESIS OBJETADO CORRESPONDE AL CÓDIGO "
        f"INSTITUCIONAL {ficha['codigo']} — {ficha['descripcion']}, CUYO PRECIO "
        f"DE VENTA UNITARIO ES DE ${pesos}" + f", ESTABLECIDO EN EL ANEXO No. 9 DE LA {cita(res)}"
        ", EXPEDIDA POR LA GERENCIA DE LA E.S.E. "
        "HOSPITAL UNIVERSITARIO DE SANTANDER. DICHA TARIFA NO ES UNA COTIZACIÓN "
        "UNILATERAL SINO UN ACTO ADMINISTRATIVO EN FIRME, PROFERIDO CON FUNDAMENTO "
        "EN EL ARTÍCULO 87 DEL DECRETO 2423 DE 1996, QUE FACULTA A LA INSTITUCIÓN "
        "PRESTADORA PARA FIJAR EL VALOR DE LO NO PREVISTO EN EL MANUAL TARIFARIO, "
        "EN CONCORDANCIA CON EL ARTÍCULO 1 DEL DECRETO 887 DE 2001. "
        + (
            "EL ACTO Y SU ANEXO TARIFARIO FUERON COMUNICADOS A SU ENTIDAD POR CORREO "
            f"ELECTRÓNICO EL {NOTIFICACION['fecha_texto'].upper()}, CON LO CUAL SE CUMPLIÓ "
            "EL PRINCIPIO DE PUBLICIDAD. "
            if se_le_comunico(eps, res)
            else ""
        )
        + "POR LO ANTERIOR, EL VALOR FACTURADO SÍ SE "
        "ENCUENTRA DEBIDAMENTE SOPORTADO Y SE SOLICITA EL LEVANTAMIENTO TOTAL DE "
        "LA GLOSA."
    )


# 03-11-2026 — A QUIÉN LE LLEGÓ. Verificado con el CORREO.pdf de la carpeta
# de la Res. 100 (lo subió Yesid): los destinatarios del correo de contratación
# del 10-03-2026. Una entidad que no está aquí no lo recibió por ese correo, y
# no se le dice que se le comunicó (no están, por ejemplo, COOSALUD ni Mutual
# Ser). Se compara con el nombre de la entidad, sin tildes.
DESTINATARIOS_DEL_CORREO: tuple[str, ...] = (
    "NUEVA EPS",
    "COMPENSAR",
    "POLICIA",
    "POSITIVA",
    "EJERCITO",
    "DISPENSARIO MEDICO",
    "DMBUG",
    "FOMAG",
    "MAGISTERIO",
    "FIDUPREVISORA",
    "SANITAS",
    "SUMIMEDICAL",
    "COMFAORIENTE",
    "UISALUD",
    "UNIVERSIDAD INDUSTRIAL DE SANTANDER",
    "SALUD TOTAL",
    "SEGUROS BOLIVAR",
    "ADRES",
    "FAMISANAR",
)


def se_le_comunico(eps: str | None, res: dict[str, Any] | None = None) -> bool:
    """¿El correo del 10-03-2026 le llevó esta resolución a esta entidad?

    Solo la Res. 100: el correo no prueba nada de la 194. Sin entidad (la
    consulta de precios, el bot del Dispensario, que está en la lista) se
    dice, como antes.
    """
    import unicodedata

    if res is not None and res.get("numero") != RES_100_2026["numero"]:
        return False
    if eps is None:
        return True
    nombre = "".join(
        c for c in unicodedata.normalize("NFD", str(eps).upper()) if unicodedata.category(c) != "Mn"
    )
    return any(d in nombre for d in DESTINATARIOS_DEL_CORREO)


# La cabecera que corre arriba de cada página del anexo. Cuando el extractor
# la lee a la vez que la descripción, las dos cadenas salen entrelazadas letra
# por letra: «PUNTA DE RADIOFAR. ESCUUMEINNICSITARO DE MATERIAL DE…».
_CABECERA_DEL_ANEXO = "OSTEOSINTESIS, ACCESORIOS E INSUMOS"


def descripcion_dudosa(descripcion: str) -> bool:
    """True si esa descripción no se puede poner en un escrito que se radica.

    17-09-2026. El anexo DEROGADO (Res. 194) trae 8 renglones con la cabecera
    de la página metida dentro de la descripción y 47 sin descripción. El anexo
    VIGENTE (Res. 100) no tiene ninguno de los dos problemas.

    No se reconstruyen: sin el PDF de la 194 a la vista, recomponer el texto
    sería inventarlo. Se marcan, y quien escribe el dictamen se abstiene.
    """
    d = (descripcion or "").strip().upper()
    return not d or _CABECERA_DEL_ANEXO in d


def porcentaje_exacto(valor: Any, precio: Any) -> int | None:
    """El porcentaje ENTERO que `valor` representa de `precio`, si es exacto.

    17-09-2026. De los cuatro renglones de osteosíntesis del Dispensario:

        FMO01718  anexo $5.339.200  objetado $1.334.800  → 25 %
        FMO01720  anexo $3.183.700  objetado   $795.925  → 25 %
        FMO00487  anexo   $349.000  objetado    $87.250  → 25 %
        FMO01702  anexo    $36.300  objetado     $9.075  → 25 %

    Los cuatro dan 25 % clavado, sin decimales. Eso no es casualidad: la
    entidad liquidó su objeción sobre el precio del anexo, o sea que conocía
    el precio que dice desconocer.

    Devuelve None si no cuadra exacto. Un «aproximadamente el 25 %» en un
    escrito que se radica es una cuenta que la entidad rehace y descuadra.
    """
    try:
        v = int(round(float(valor)))
        p = int(round(float(precio)))
    except (TypeError, ValueError):
        return None
    if v <= 0 or p <= 0 or v > p:
        return None
    pct = round(v * 100 / p)
    if pct <= 0 or pct >= 100:
        return None
    # Exacto de verdad: reconstruir el valor desde el porcentaje y el precio.
    return pct if p * pct % 100 == 0 and p * pct // 100 == v else None


def parrafo_para_el_dictamen(
    texto: str, valor_objetado: Any = None, fecha: Any = None, eps: str | None = None
) -> str:
    """El párrafo de la Resolución 100 para el dictamen, o cadena vacía.

    17-09-2026. El motor tenía el acto, el anexo y los 1.175 precios cargados
    —pantalla «Tarifas» y `/maos`— y NO los usaba al contestar. Los catorce
    dictámenes del Dispensario del 17-09 defendieron material de osteosíntesis
    con historia clínica y Decreto 4747: argumentos correctos sobre otra cosa.
    La entidad objeta EL PRECIO; hay que contestarle CON EL PRECIO.

    Sólo se escribe cuando se puede probar:

      · si el texto no trae un código FMO, no sale nada;
      · si el código no está en el anexo vigente para esa fecha, tampoco
        —el parágrafo de la fórmula existe, pero aplicarlo exige el COSTO,
        que el motor no tiene, y suponerlo sería inventar—;
      · si el texto trae VARIOS códigos del anexo y no se sabe cuál se
        objeta, no se adivina (regla 6 del proyecto): no sale nada.
    """
    del_anexo = [c for c in codigos_en(texto or "") if buscar(c, fecha) is not None]
    if len(del_anexo) != 1:
        return ""
    ficha = buscar(del_anexo[0], fecha)
    if ficha is None:  # pragma: no cover - lo acaba de comprobar el filtro
        return ""
    # Una descripción que no se entiende no se radica. Pasa en el anexo
    # derogado, nunca en el vigente.
    if descripcion_dudosa(ficha["descripcion"]):
        logger.warning(
            "[MAOS] %s: la descripción del anexo %s no es legible; no se escribe "
            "el párrafo. Hay que reparar el dato contra el PDF del acto.",
            ficha["codigo"],
            ficha["resolucion"]["numero"],
        )
        return ""
    parrafo = defensa_para(del_anexo[0], fecha, eps) or ""
    if not parrafo:  # pragma: no cover
        return ""
    pct = porcentaje_exacto(valor_objetado, ficha["precio"]) if valor_objetado else None
    if pct:
        pesos_anexo = f"{ficha['precio']:,.0f}".replace(",", ".")
        pesos_obj = f"{int(round(float(valor_objetado))):,.0f}".replace(",", ".")
        parrafo += (
            f" SE AÑADE QUE EL VALOR OBJETADO (${pesos_obj}) EQUIVALE EXACTAMENTE "
            f"AL {pct}% DE LA TARIFA INSTITUCIONAL FIJADA EN EL ANEXO No. 9 PARA "
            f"ESTE CÓDIGO (${pesos_anexo}), DE MODO QUE LA PROPIA LIQUIDACIÓN DE "
            "LA OBJECIÓN SE HIZO SOBRE EL PRECIO INSTITUCIONAL QUE SE AFIRMA NO "
            "SOPORTADO."
        )
    aviso = ficha.get("advertencia")
    if aviso:
        parrafo += f"\n\n⚠ {aviso}"
    return parrafo


def resumen(fecha: Any = None) -> dict[str, Any]:
    res = resolucion_vigente(fecha)
    cat = _catalogo_de(res["archivo"])
    grupos: dict[str, int] = {}
    for f in cat.values():
        grupos[f["grupo"] or "sin grupo"] = grupos.get(f["grupo"] or "sin grupo", 0) + 1
    return {
        "total_codigos": len(cat),
        "resolucion": res,
        "resoluciones": [
            {k: v for k, v in r.items() if k not in ("desde", "hasta")} for r in RESOLUCIONES
        ],
        "formula_no_listado": FORMULA_NO_LISTADO,
        "notificacion": {**NOTIFICACION, "fecha": NOTIFICACION["fecha"].isoformat()},
        "sustento": list(SUSTENTO),
        "grupos": [{"nombre": g, "codigos": n} for g, n in sorted(grupos.items())],
    }
