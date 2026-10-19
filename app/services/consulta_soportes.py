"""Preguntarle a los PDF de los soportes desde la caja de «Analizar glosa».

P-80 (MP-09), 19-10-2026. Yesid: «debe el motor tambien permitir en ese mismo
consultas, ejemplo le subo un pdf y le pregunto en donde dice que se le
realiza el procediendo y debe decir la fecha el medico y todo».

Cómo contesta, en este orden:

1. **Lee cada PDF página por página** con PyMuPDF, en un hilo aparte. No usa
   `PdfService.extraer`: ese lector, en un PDF de más de 4 páginas, se salta
   casi todo el medio, que es justo donde suele estar la nota operatoria. Las
   páginas sin texto (escaneadas) se anotan con su número: la lectura de
   imágenes es de pago y está apagada (G-24).
2. **Python escoge las páginas** que nombran lo que se pregunta (y la vecina
   de cada una), hasta unos 20.000 caracteres, cada una con su rótulo
   «ARCHIVO <nombre> — PÁG <n>».
3. **Una sola pregunta a la IA**, que debe contestar en JSON: archivo, página,
   fecha, médico y una cita copiada de la página.
4. **Python comprueba cada hallazgo** contra el texto de la página que la IA
   dice: si la cita no está ahí, el hallazgo se descarta; la fecha y el médico
   solo quedan si están escritos en esa página. Es la regla de siempre:
   Python encuentra el hecho, la IA no lo inventa. Lo que no aparece se
   contesta «no aparece en los documentos leídos».

El folio impreso solo se nombra si `extractor_folios` lo encuentra escrito en
esa página; si no, la ubicación es «pág. N del archivo».

Privacidad: nada de esto se guarda (ni caché, ni disco, ni base de datos) y
el registro del servidor solo lleva conteos: ni la pregunta (puede traer el
nombre del paciente) ni texto de los soportes.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Optional

import httpx

from app.core.config import espera_maxima

logger = logging.getLogger("motor_glosas")

URL_GROQ = "https://api.groq.com/openai/v1/chat/completions"

ORIGEN_SUBIDO = "subido"
ORIGEN_SERVIDOR = "servidor"

# Lo que se le manda a la IA. El cupo por minuto de la IA también lo gasta el
# dictamen: no se le manda el expediente entero, solo las páginas que nombran
# lo preguntado.
TOPE_TEXTO = 20_000
TOPE_POR_PAGINA = 5_000
# Una página con menos letras que esto no tiene texto que leer (escaneada, o
# solo un sello).
MIN_LETRAS_PAGINA = 20
# Una cita más corta que esto no prueba nada («SÍ», «FECHA»).
MIN_LETRAS_CITA = 12
MAX_HALLAZGOS = 8
# Tokens de la respuesta: el razonador gasta también de aquí.
TOPE_RESPUESTA = 2500
# Por debajo de esto ni se intenta otra pregunta a la IA: no alcanza a volver.
MINIMO_PARA_PREGUNTAR_S = 8.0
# Lo que puede durar toda la consulta si quien llama no dice otra cosa. Corre
# debajo del corte del túnel (ver `espera_maxima`).
PRESUPUESTO_POR_DEFECTO_S = 75.0
# Cuántos soportes del servidor se abren, como mucho (lo mismo que el auditor
# forense).
MAX_DEL_SERVIDOR = 5

NO_APARECE = "No aparece en los documentos leídos."
ESTADO_ENCONTRADO = "encontrado"
ESTADO_NO_APARECE = "no_aparece"
ESTADO_SIN_RESPUESTA = "sin_respuesta"

SYSTEM = """Eres auditor de cuentas médicas de un hospital público colombiano. El gestor te hace una PREGUNTA sobre los soportes (PDF) de una factura. Recibes el TEXTO de algunas páginas de esos PDF. Cada página empieza con el rótulo «=== ARCHIVO <nombre> — PÁG <n> ===», que puso el sistema: PÁG es la página dentro del archivo PDF, no un folio impreso.

REGLAS INNEGOCIABLES:
1. Contesta SOLO con lo que está escrito en esas páginas. Prohibido suponer, deducir o completar con lo que suele pasar.
2. Por cada sitio donde esté lo que se pregunta, da un hallazgo con:
   - "archivo": el nombre exacto que trae el rótulo;
   - "pagina": el número n del rótulo;
   - "fecha": la fecha que esa página trae para lo preguntado, copiada tal como está escrita, o "" si no hay;
   - "medico": el nombre del médico o profesional, copiado tal como está escrito en esa página, o "" si no hay;
   - "cita": un pedazo corto (de 5 a 30 palabras) COPIADO LETRA POR LETRA de esa página, que pruebe lo preguntado. No lo resumas, no lo corrijas, no le cambies palabras.
3. Si lo preguntado no aparece en las páginas, contesta "encontrado": false y "hallazgos": [].
4. No escribas el nombre ni el documento de identidad del paciente.
5. Como máximo 8 hallazgos, los más útiles primero.
6. Responde SOLO con este JSON, sin texto antes ni después:
{"encontrado": true, "respuesta": "una frase corta", "hallazgos": [{"archivo": "...", "pagina": 1, "fecha": "...", "medico": "...", "cita": "..."}]}"""


# ── Lo que se le dice al gestor cuando la IA no contesta ────────────────────
# Sin nombrar proveedor ni modelo: eso solo lo ve el administrador (06-10).
AVISOS_IA = {
    "sin_clave": (
        "La inteligencia artificial no está configurada en este motor. Avísele al administrador."
    ),
    "clave": "La inteligencia artificial rechazó la clave del motor. Avísele al administrador.",
    "cupo": (
        "La inteligencia artificial llegó a su límite de uso por minuto. Espere un minuto y "
        "vuelva a preguntar."
    ),
    "tiempo": (
        "La inteligencia artificial no contestó a tiempo. Vuelva a preguntar en un momento; si "
        "sigue igual, pregunte con un solo PDF."
    ),
    "red": "No hubo conexión con la inteligencia artificial. Vuelva a intentar en un momento.",
    "respuesta_rota": (
        "La inteligencia artificial contestó algo que no se pudo leer. Vuelva a preguntar, con "
        "otras palabras si hace falta."
    ),
    "sin_modelo": (
        "La inteligencia artificial no está disponible en este momento. Avísele al administrador."
    ),
}


def _aviso_de(motivo: str) -> str:
    if motivo.startswith("http_"):
        return (
            f"La inteligencia artificial no respondió (error {motivo[5:]}). Vuelva a intentar "
            "en un momento."
        )
    return AVISOS_IA.get(motivo, AVISOS_IA["red"])


# ── Normalizar para comparar ────────────────────────────────────────────────


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes, sin guiones de corte de renglón y con un solo
    espacio entre palabras. Se usa igual para la página y para lo que dice la
    IA, así que «Cirugía» y «CIRUGIA» son lo mismo."""
    s = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    s = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", s)  # «proce-\ndimiento»
    return re.sub(r"\s+", " ", s).strip().lower()


def _letras(texto: str) -> int:
    return sum(1 for c in texto or "" if c.isalpha())


# ── 1. Leer cada PDF página por página ──────────────────────────────────────


@dataclass
class Documento:
    archivo: str
    origen: str
    paginas: list[str] = field(default_factory=list)
    planas: list[str] = field(default_factory=list)

    @property
    def abierto(self) -> bool:
        return bool(self.paginas)

    def con_texto(self, i: int) -> bool:
        return _letras(self.paginas[i]) >= MIN_LETRAS_PAGINA

    def sin_texto(self) -> list[int]:
        return [i + 1 for i in range(len(self.paginas)) if not self.con_texto(i)]


async def leer_documentos(archivos: list[tuple[str, bytes, str]]) -> list[Documento]:
    """Lee cada PDF entero, página por página, en un hilo aparte.

    `archivos` es [(nombre, bytes, origen)]. Un PDF que no se puede abrir
    queda con cero páginas (`abierto` False): quien llama lo dice.
    """
    from app.services.ubicacion_soportes import _paginas_de

    documentos: list[Documento] = []
    for nombre, datos, origen in archivos:
        paginas = await asyncio.to_thread(_paginas_de, datos) if datos else []
        documentos.append(
            Documento(
                archivo=nombre,
                origen=origen,
                paginas=paginas,
                planas=[normalizar(p) for p in paginas],
            )
        )
    return documentos


# ── 2. Escoger las páginas que nombran lo que se pregunta ───────────────────

# Palabras que no ayudan a encontrar nada (ya sin tildes).
_VACIAS = frozenset(
    """a al algo algun alguna algunas alguno algunos alla aqui asi aun cada como con contra cual
    cuales cualquier cuando cuanto cuanta cuantos cuantas de del desde dice dicen diga digame dime
    donde dond e el ella ellas ello ellos en entre era eran es esa esas ese eso esos esta estan
    estas este esto estos fue fueron ha han hay hace hacen hizo hicieron la las le les lo los mas
    me mi mis muy muestre muestreme muestrame nos o otra otro para pero por porque que quien
    quienes se sea ser si sin sobre son su sus tambien tiene tienen todo toda todos todas tuvo u
    un una unas uno unos y ya existe existen aparece aparecen aparezca busque buscar busca buscame
    indique indica encuentre ubique decir debe deben favor documento documentos soporte soportes
    archivo archivos pdf paciente pagina paginas folio folios""".split()
)

# (lo que dispara, lo que se busca además). Lo que dispara se compara con el
# comienzo de cada palabra de la pregunta; lo que se busca, con el comienzo de
# cada palabra de la página. «proced» atrapa también «procediendo», como lo
# escribió Yesid.
_SINONIMOS: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        ("proced", "cirug", "quirurg", "operac", "operad", "opero", "interven", "realiz"),
        (
            "cirugia",
            "quirurgic",
            "descripcion quirurgica",
            "nota operatoria",
            "procedimiento",
            "intervencion",
            "operatori",
            "cirujano",
        ),
    ),
    (
        ("medic", "doctor", "dr", "dra", "profesion", "especialist", "cirujan", "firm", "quien"),
        (
            "medico",
            "dr.",
            "dra.",
            "cirujano",
            "especialista",
            "profesional",
            "firma",
            "registro medico",
        ),
    ),
    (("fecha", "cuando", "dia", "hora"), ("fecha", "hora")),
    (("ingres", "admis", "llego", "urgenc"), ("ingreso", "admision", "urgencias", "triage")),
    (("egres", "salida", "alta"), ("egreso", "salida", "alta medica", "epicrisis")),
    (("epicrisis", "resumen"), ("epicrisis", "resumen de egreso", "resumen de historia clinica")),
    (("evoluc",), ("evolucion", "nota de evolucion")),
    (
        ("orden", "ordeno", "formul", "prescri"),
        ("orden medica", "ordenes medicas", "formula medica", "prescripcion", "se ordena"),
    ),
    (("autoriz",), ("autorizacion", "autorizado", "numero de autorizacion")),
    (
        ("anestes",),
        ("anestesia", "anestesiologo", "record de anestesia", "registro de anestesia"),
    ),
    (
        ("medicament", "farmac", "dosis", "kardex", "administr"),
        ("medicamento", "kardex", "administracion de medicamentos", "dosis"),
    ),
    (("consentim",), ("consentimiento informado",)),
    (("diagnost",), ("diagnostico", "impresion diagnostica")),
    (("laborat", "examen", "resultad"), ("laboratorio", "resultado", "examen")),
    (
        ("radiograf", "tomograf", "ecograf", "resonanc", "imagen", "rx"),
        ("radiografia", "tomografia", "ecografia", "resonancia", "imagenes diagnosticas"),
    ),
    (
        ("hospitaliz", "estancia", "uci", "cama"),
        ("hospitalizacion", "estancia", "uci", "cuidado intensivo"),
    ),
    (("material", "insumo", "sutura", "dren"), ("material", "insumo", "sutura", "dren")),
    (
        ("valorac", "interconsult", "consulta"),
        ("valoracion", "interconsulta", "consulta"),
    ),
)


def _raiz(palabra: str) -> str:
    """«quirurgico» → «quirurgic»: así atrapa también «quirúrgica»."""
    return palabra if len(palabra) <= 5 else palabra[:-1]


def terminos_de_la_pregunta(pregunta: str) -> list[tuple[str, float]]:
    """Lo que se busca en las páginas, con su peso.

    Las palabras de la pregunta pesan 2 (los números, como un CUPS, 3); los
    sinónimos útiles pesan 1, y 3 si son un título de varias palabras
    («descripción quirúrgica»), que es una señal más fuerte.
    """
    palabras = re.findall(r"[a-z0-9]+", normalizar(pregunta))
    terminos: dict[str, float] = {}
    for p in palabras:
        if p in _VACIAS:
            continue
        if p.isdigit():
            if len(p) >= 4:
                terminos[p] = max(terminos.get(p, 0), 3.0)
            continue
        if len(p) >= 3:
            r = _raiz(p)
            terminos[r] = max(terminos.get(r, 0), 2.0)
    for disparadores, buscados in _SINONIMOS:
        if any(p.startswith(d) for p in palabras for d in disparadores):
            for b in buscados:
                peso = 3.0 if " " in b else 1.0
                terminos[b] = max(terminos.get(b, 0), peso)
    return sorted(terminos.items(), key=lambda t: (-t[1], t[0]))


def _patrones(terminos: list[tuple[str, float]]) -> list[tuple[re.Pattern, float]]:
    # Al comienzo de palabra: «alta» no cuenta dentro de «altamente» ni «uci»
    # dentro de «lucia».
    return [(re.compile(r"(?<![a-z0-9])" + re.escape(t)), peso) for t, peso in terminos]


def puntaje(plana: str, patrones: list[tuple[re.Pattern, float]]) -> float:
    return sum(peso for patron, peso in patrones if patron.search(plana))


def rotulo(archivo: str, pagina: int) -> str:
    return f"=== ARCHIVO {archivo} — PÁG {pagina} ==="


def escoger_paginas(
    documentos: list[Documento], pregunta: str, tope: int = TOPE_TEXTO
) -> tuple[list[tuple[int, int]], bool]:
    """Las páginas que se le muestran a la IA, en el orden de los documentos.

    Devuelve ([(documento, página base 0)], hubo_aciertos). Primero entran las
    páginas que nombran lo preguntado, de la de más puntaje a la de menos;
    después la vecina de cada una (la nota operatoria suele seguir en la
    página siguiente). Si ninguna página nombra nada, entran las primeras de
    cada archivo, por turnos, hasta el tope.
    """
    patrones = _patrones(terminos_de_la_pregunta(pregunta))
    candidatas: list[tuple[float, int, int]] = []
    for di, doc in enumerate(documentos):
        for pi, plana in enumerate(doc.planas):
            if not doc.con_texto(pi):
                continue
            p = puntaje(plana, patrones)
            if p > 0:
                candidatas.append((p, di, pi))
    candidatas.sort(key=lambda c: (-c[0], c[1], c[2]))

    elegidas: set[tuple[int, int]] = set()
    usado = 0

    def entra(di: int, pi: int) -> None:
        nonlocal usado
        doc = documentos[di]
        if (di, pi) in elegidas or not (0 <= pi < len(doc.paginas)) or not doc.con_texto(pi):
            return
        largo = len(rotulo(doc.archivo, pi + 1)) + min(len(doc.paginas[pi]), TOPE_POR_PAGINA) + 2
        if usado + largo > tope:
            return
        elegidas.add((di, pi))
        usado += largo

    for _, di, pi in candidatas:
        entra(di, pi)
    for _, di, pi in candidatas:
        entra(di, pi - 1)
        entra(di, pi + 1)

    if not candidatas:
        # Por turnos: la primera de cada archivo, luego la segunda…
        mayor = max((len(d.paginas) for d in documentos), default=0)
        for pi in range(mayor):
            for di in range(len(documentos)):
                entra(di, pi)
    return sorted(elegidas), bool(candidatas)


def armar_texto(documentos: list[Documento], elegidas: list[tuple[int, int]]) -> str:
    partes = []
    for di, pi in elegidas:
        doc = documentos[di]
        partes.append(f"{rotulo(doc.archivo, pi + 1)}\n{doc.paginas[pi][:TOPE_POR_PAGINA].strip()}")
    return "\n\n".join(partes)


# ── 3. La pregunta a la IA ───────────────────────────────────────────────────


def _cuerpo(modelo: str, user: str) -> dict[str, Any]:
    cuerpo: dict[str, Any] = {
        "model": modelo,
        "temperature": 0.0,
        "max_tokens": TOPE_RESPUESTA,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
        ],
    }
    if "gpt-oss" in modelo:
        # Razonador: que piense poco y no devuelva el razonamiento, para que
        # no se gaste la respuesta pensando (como en mapa_con_groq y en la
        # pre-auditoría).
        cuerpo["reasoning_effort"] = "low"
        cuerpo["include_reasoning"] = False
    return cuerpo


async def preguntar_a_la_ia(user: str, fin: float) -> dict[str, Any]:
    """Una pregunta a Groq, recorriendo la cadena de modelos.

    Ante un 429 (cupo del minuto) pasa al siguiente modelo, que tiene su
    propio cupo. Devuelve {"datos": dict, "modelo": str} o {"motivo": str}.
    `fin` es el reloj (time.monotonic) que no se puede pasar.
    """
    from app.core.config import get_settings
    from app.services import modelos_groq
    from app.services.preauditoria_cruce_clinico import _json_del_modelo

    ajustes = get_settings()
    clave = os.getenv("GROQ_API_KEY", "") or (ajustes.groq_api_key or "")
    if not clave:
        return {"motivo": "sin_clave"}
    modelos = modelos_groq.cadena(
        (
            ajustes.groq_model,
            ajustes.groq_model_fallback_1,
            ajustes.groq_model_fallback_2,
            getattr(ajustes, "groq_model_fallback_3", ""),
        )
    )
    motivo = "sin_modelo"
    for modelo in modelos:
        restante = fin - time.monotonic()
        if restante < MINIMO_PARA_PREGUNTAR_S:
            motivo = "tiempo"
            break
        lectura = max(5.0, min(espera_maxima(75.0), restante - 2.0))
        timeout = httpx.Timeout(connect=min(10.0, lectura), read=lectura, write=20.0, pool=5.0)
        try:
            async with httpx.AsyncClient(timeout=timeout) as cliente:
                resp = await asyncio.wait_for(
                    cliente.post(
                        URL_GROQ,
                        headers={
                            "Authorization": f"Bearer {clave}",
                            "Content-Type": "application/json",
                        },
                        json=_cuerpo(modelo, user),
                    ),
                    timeout=lectura + 1.0,
                )
        except (httpx.TimeoutException, asyncio.TimeoutError):
            motivo = "tiempo"
            logger.warning("[CONSULTA-SOPORTES] La IA no contestó a tiempo; se prueba el siguiente")
            continue
        except Exception as e:  # noqa: BLE001 — sin red se dice, no se revienta
            motivo = "red"
            logger.warning(f"[CONSULTA-SOPORTES] Sin conexión con la IA: {type(e).__name__}")
            continue
        if resp.status_code == 429:
            motivo = "cupo"
            logger.warning("[CONSULTA-SOPORTES] HTTP 429 (cupo del minuto): siguiente modelo")
            continue
        if resp.status_code in (401, 403):
            motivo = "clave"
            logger.warning(f"[CONSULTA-SOPORTES] HTTP {resp.status_code}: clave rechazada")
            break
        if resp.status_code != 200:
            # El 400 «json_validate_failed» es un JSON roto: otro modelo puede
            # contestarlo bien.
            motivo = "respuesta_rota" if resp.status_code == 400 else f"http_{resp.status_code}"
            logger.warning(f"[CONSULTA-SOPORTES] HTTP {resp.status_code}: siguiente modelo")
            continue
        try:
            contenido = resp.json()["choices"][0]["message"].get("content") or ""
        except Exception:  # noqa: BLE001
            contenido = ""
        datos = _json_del_modelo(contenido)
        if not isinstance(datos, dict) or not ({"encontrado", "hallazgos"} & set(datos)):
            motivo = "respuesta_rota"
            logger.warning("[CONSULTA-SOPORTES] Respuesta vacía o sin el JSON pedido")
            continue
        return {"datos": datos, "modelo": modelo}
    return {"motivo": motivo}


# ── 4. Comprobar cada hallazgo contra su página ─────────────────────────────

_TITULO = re.compile(r"^\s*(?:dr|dra|doctor|doctora|m[ée]dic[oa]|md)\b\.?\s*", re.IGNORECASE)
_COMILLAS = " \t\"'«»“”‘’`"
# El folio escrito en la página («Folio 59», «Fl. 12»). No entran «Página 3
# de 10» ni «Hoja 2»: son la numeración del documento, no el folio del
# expediente, y decirle «folio 1» a la EPS en cada página sería falso.
_FOLIO_ESCRITO = re.compile(r"\b(?:folio|fl)\.?\s*(?:no\.?\s*)?(\d{1,4})\b", re.IGNORECASE)


def cita_en_pagina(cita: str, plana: str) -> bool:
    """True si la cita está escrita en la página (sin mirar mayúsculas,
    tildes ni espacios). Si la IA cortó con «…», cada pedazo tiene que estar,
    en orden."""
    c = normalizar(str(cita or "").strip(_COMILLAS)).strip(_COMILLAS + ".,;:")
    if _letras(c) < MIN_LETRAS_CITA:
        return False
    if c in plana:
        return True
    pedazos = [p.strip(" .,;:") for p in re.split(r"\.\.\.+", c)]
    pedazos = [p for p in pedazos if p]
    if len(pedazos) < 2 or any(_letras(p) < 6 for p in pedazos):
        return False
    desde = 0
    for p in pedazos:
        i = plana.find(p, desde)
        if i < 0:
            return False
        desde = i + len(p)
    return True


def _con_separadores_iguales(s: str) -> str:
    return re.sub(r"\s*[-./]\s*", "/", s)


def fecha_en_pagina(fecha: str, plana: str) -> bool:
    f = normalizar(fecha)
    if len(f) < 4 or not re.search(r"\d", f):
        return False
    return f in plana or _con_separadores_iguales(f) in _con_separadores_iguales(plana)


def medico_en_pagina(medico: str) -> str:
    """El nombre sin el título delante («Dr. Juan» → «Juan»)."""
    return _TITULO.sub("", str(medico or "").strip(_COMILLAS)).strip()


def folio_impreso(texto_pagina: str) -> Optional[int]:
    """El folio impreso en la página, si hay UNO solo y `extractor_folios`
    también lo ve. Sin eso, la ubicación es la página del archivo."""
    from app.services.extractor_folios import folios_en_evidencia

    escritos = {int(n) for n in _FOLIO_ESCRITO.findall(texto_pagina or "")}
    if len(escritos) != 1:
        return None
    n = escritos.pop()
    return n if n in folios_en_evidencia(texto_pagina) else None


def ubicacion(pagina: int, folio: Optional[int]) -> str:
    texto = f"pág. {pagina} del archivo"
    return texto + (f" · folio impreso {folio}" if folio else "")


def _documento_de(nombre: str, documentos: list[Documento]) -> Optional[Documento]:
    nombre = str(nombre or "").strip()
    for d in documentos:
        if d.archivo == nombre:
            return d
    clave = os.path.basename(nombre.replace("\\", "/")).lower()
    for d in documentos:
        if os.path.basename(d.archivo.replace("\\", "/")).lower() == clave:
            return d
    return None


def comprobar_hallazgos(
    crudos: Any,
    documentos: list[Documento],
    mostradas: Optional[set[tuple[str, int]]] = None,
) -> tuple[list[dict], int]:
    """(los hallazgos comprobados, cuántos se descartaron).

    Cada hallazgo debe nombrar un archivo y una página que se le mostraron a
    la IA, y su cita tiene que estar escrita en ESA página. La fecha y el
    médico se dejan solo si también están en esa página; si no, quedan
    vacíos. Nada se completa ni se corrige con lo que diga otra página.
    """
    comprobados: list[dict] = []
    descartados = 0
    vistos: set[tuple[str, int, str]] = set()
    if not isinstance(crudos, list):
        return [], 0
    for h in crudos[: MAX_HALLAZGOS * 2]:
        if not isinstance(h, dict):
            descartados += 1
            continue
        doc = _documento_de(h.get("archivo"), documentos)
        try:
            pagina = int(str(h.get("pagina")).strip())
        except (TypeError, ValueError):
            pagina = 0
        if doc is None or not (1 <= pagina <= len(doc.paginas)):
            descartados += 1
            continue
        if mostradas is not None and (doc.archivo, pagina) not in mostradas:
            descartados += 1
            continue
        plana = doc.planas[pagina - 1]
        cita = str(h.get("cita") or "").strip().strip(_COMILLAS)
        if not cita_en_pagina(cita, plana):
            descartados += 1
            continue
        clave = (doc.archivo, pagina, normalizar(cita))
        if clave in vistos:
            continue
        vistos.add(clave)
        fecha = str(h.get("fecha") or "").strip().strip(_COMILLAS)
        if not fecha_en_pagina(fecha, plana):
            fecha = ""
        medico = str(h.get("medico") or "").strip().strip(_COMILLAS)
        if medico and normalizar(medico) not in plana:
            sin_titulo = medico_en_pagina(medico)
            medico = (
                sin_titulo if _letras(sin_titulo) >= 4 and normalizar(sin_titulo) in plana else ""
            )
        elif _letras(medico) < 4:
            medico = ""
        folio = folio_impreso(doc.paginas[pagina - 1])
        comprobados.append(
            {
                "archivo": doc.archivo,
                "pagina": pagina,
                "folio": folio,
                "ubicacion": ubicacion(pagina, folio),
                "fecha": fecha[:80],
                "medico": medico[:120],
                "cita": cita[:400],
                "origen": doc.origen,
            }
        )
        if len(comprobados) >= MAX_HALLAZGOS:
            break
    return comprobados, descartados


def respuesta_corta(hallazgos: list[dict], no_comprobados: int) -> str:
    """La frase de arriba, armada en Python con lo comprobado.

    La frase que escribe la IA no se muestra: puede traer una fecha o un
    nombre que no se puede comprobar, y lo que ve el gestor tiene que estar
    escrito en el soporte.
    """
    if not hallazgos:
        if no_comprobados:
            return (
                "No se pudo comprobar: lo que contestó la inteligencia artificial no está escrito "
                "en las páginas que dijo. " + NO_APARECE
            )
        return NO_APARECE
    h = hallazgos[0]
    partes = [f"Sí aparece en «{h['archivo']}», {h['ubicacion']}"]
    if h.get("fecha"):
        partes.append(f"fecha {h['fecha']}")
    if h.get("medico"):
        partes.append(f"médico {h['medico']}")
    frase = ", ".join(partes) + "."
    if len(hallazgos) > 1:
        otros = len(hallazgos) - 1
        frase += f" Aparece en {otros} sitio{'s' if otros > 1 else ''} más (abajo)."
    return frase


# ── Los soportes del servidor de radicación ─────────────────────────────────


def _leer_del_servidor(
    elegidos: list[dict], max_bytes: int
) -> tuple[list[tuple[str, bytes]], list]:
    crudos: list[tuple[str, bytes]] = []
    omitidos: list[dict] = []
    for s in elegidos:
        nombre = (
            s.get("nombre_archivo") or os.path.basename(str(s.get("ruta") or "")) or "soporte.pdf"
        )
        try:
            if os.path.getsize(s["ruta"]) > max_bytes:
                omitidos.append({"nombre_archivo": nombre, "motivo": "pesa más de 15 MB"})
                continue
            with open(s["ruta"], "rb") as fh:
                crudos.append((nombre, fh.read()))
        except (OSError, KeyError, TypeError):
            omitidos.append({"nombre_archivo": nombre, "motivo": "no se pudo leer del servidor"})
    return crudos, omitidos


async def soportes_del_servidor(
    factura: str,
    ya_subidos: set[str],
    cupo: int,
    max_bytes: int,
    espera_s: float,
) -> dict[str, Any]:
    """Los PDF de la factura en el servidor de radicación, en crudo.

    Se SUMAN a lo subido (MP-04), sin repetir un archivo que ya vino subido
    (mismo nombre). Los escoge `escoger_soportes_para_forense` (la historia
    clínica primero, nada que no sea PDF). Nunca revienta: devuelve
    {"documentos", "omitidos", "indexados", "aviso"}.
    """
    from app.services.auditor_forense import escoger_soportes_para_forense
    from app.services.soportes_autodiscovery_service import (
        get_indexer,
        indice_caliente_sin_congelar,
    )

    salida: dict[str, Any] = {"documentos": [], "omitidos": [], "indexados": 0, "aviso": ""}
    fin = time.monotonic() + max(2.0, espera_s)
    # Con el índice frío, calentarlo puede tardar minutos: se espera un rato
    # y, si no alcanza, se usa lo que el índice ya tenga (la reconstrucción
    # sigue sola para las demás consultas).
    try:
        await asyncio.wait_for(indice_caliente_sin_congelar(), timeout=max(1.0, espera_s / 2))
    except asyncio.TimeoutError:
        salida["aviso"] = (
            "El índice del servidor de radicación se estaba actualizando: se usó lo que ya tenía."
        )
    try:
        soportes = get_indexer().lookup(factura) or []
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[CONSULTA-SOPORTES] Índice de soportes no disponible: {type(e).__name__}")
        salida["aviso"] = "No se pudo consultar el servidor de radicación."
        return salida
    salida["indexados"] = len(soportes)
    if not soportes:
        if not salida["aviso"]:
            salida["aviso"] = (
                f"El servidor de radicación no tiene soportes de la factura {factura}."
            )
        return salida

    subidos = {os.path.basename(n.replace("\\", "/")).lower() for n in ya_subidos}

    def _nombre(s: dict) -> str:
        return s.get("nombre_archivo") or os.path.basename(str(s.get("ruta") or ""))

    resto = [s for s in soportes if _nombre(s).lower() not in subidos]
    maximo = max(0, min(MAX_DEL_SERVIDOR, cupo))
    try:
        if maximo:
            elegidos, omitidos = await asyncio.wait_for(
                asyncio.to_thread(escoger_soportes_para_forense, resto, maximo),
                timeout=max(1.0, fin - time.monotonic()),
            )
        else:
            elegidos = []
            omitidos = [{**s, "motivo": "ya hay 10 documentos en la consulta"} for s in resto]
        crudos, sin_leer = await asyncio.wait_for(
            asyncio.to_thread(_leer_del_servidor, elegidos, max_bytes),
            timeout=max(1.0, fin - time.monotonic()),
        )
    except asyncio.TimeoutError:
        salida["aviso"] = (
            "El servidor de radicación tardó demasiado en entregar los PDF de la factura: "
            "no se pudieron leer."
        )
        return salida
    salida["documentos"] = crudos
    # Sin la ruta del servidor: al gestor le basta el nombre y el motivo.
    salida["omitidos"] = [
        {"nombre_archivo": _nombre(s), "motivo": s.get("motivo", "")} for s in omitidos
    ] + sin_leer
    return salida


# ── Todo junto ───────────────────────────────────────────────────────────────


def _resultado_base(documentos: list[Documento], omitidos: list[dict]) -> dict[str, Any]:
    return {
        "encontrado": False,
        # «encontrado», «no_aparece» o «sin_respuesta» (la IA no contestó o no
        # hubo nada legible): la pantalla no puede decir «no aparece» cuando
        # en realidad nadie leyó.
        "estado": ESTADO_SIN_RESPUESTA,
        "respuesta": NO_APARECE,
        "hallazgos": [],
        "no_comprobados": 0,
        "paginas_sin_texto": [
            {"archivo": d.archivo, "paginas": d.sin_texto()}
            for d in documentos
            if d.abierto and d.sin_texto()
        ],
        "documentos": [
            {"archivo": d.archivo, "paginas": len(d.paginas), "origen": d.origen}
            for d in documentos
            if d.abierto
        ],
        "soportes_usados": [d.archivo for d in documentos if d.abierto],
        "soportes_omitidos": list(omitidos)
        + [
            {"nombre_archivo": d.archivo, "motivo": "no se pudo abrir el PDF (dañado o con clave)"}
            for d in documentos
            if not d.abierto
        ],
        "paginas_enviadas": 0,
        "aviso": "",
        "modelo": None,
    }


def _sumar_aviso(resultado: dict, texto: str) -> None:
    if texto:
        resultado["aviso"] = (resultado["aviso"] + " " + texto).strip()


async def preguntar_a_los_soportes(
    pregunta: str,
    archivos: list[tuple[str, bytes, str]],
    *,
    omitidos: Optional[list[dict]] = None,
    aviso_previo: str = "",
    presupuesto_s: Optional[float] = None,
) -> dict[str, Any]:
    """Contesta la pregunta con lo que dicen los PDF, comprobado en Python.

    `archivos` es [(nombre, bytes, origen)] con origen «subido» o «servidor».
    Nunca revienta: si algo falla, `aviso` lo dice en palabras del gestor.
    """
    presupuesto = presupuesto_s if presupuesto_s is not None else PRESUPUESTO_POR_DEFECTO_S
    fin = time.monotonic() + max(0.0, presupuesto)
    documentos = await leer_documentos(archivos)
    resultado = _resultado_base(documentos, omitidos or [])
    _sumar_aviso(resultado, aviso_previo)
    total_paginas = sum(len(d.paginas) for d in documentos)

    if not documentos:
        resultado["respuesta"] = "No hubo ningún PDF para leer."
        return resultado
    if not any(d.abierto for d in documentos):
        resultado["respuesta"] = "Ninguno de los PDF se pudo abrir."
        return resultado
    if not any(d.con_texto(i) for d in documentos for i in range(len(d.paginas))):
        resultado["respuesta"] = "Ninguna página de los PDF trae texto: parecen escaneados."
        _sumar_aviso(
            resultado,
            "Las páginas escaneadas no tienen texto y el motor no las lee: la lectura de "
            "imágenes es de pago y está apagada. Revíselas a ojo.",
        )
        return resultado

    elegidas, hubo_aciertos = escoger_paginas(documentos, pregunta)
    resultado["paginas_enviadas"] = len(elegidas)
    if not hubo_aciertos:
        _sumar_aviso(
            resultado,
            "Ninguna página nombra lo que preguntó: se leyeron las primeras páginas de cada "
            "archivo.",
        )
    user = (
        f"PREGUNTA DEL GESTOR:\n{pregunta.strip()}\n\nPÁGINAS DE LOS SOPORTES:\n\n"
        f"{armar_texto(documentos, elegidas)}"
    )
    ia = await preguntar_a_la_ia(user, fin)
    if "datos" not in ia:
        resultado["respuesta"] = "No se pudo contestar la pregunta en este momento."
        _sumar_aviso(resultado, _aviso_de(ia.get("motivo", "red")))
        logger.info(
            f"[CONSULTA-SOPORTES] Sin respuesta de la IA: documentos={len(documentos)} "
            f"paginas={total_paginas} enviadas={len(elegidas)} motivo={ia.get('motivo')}"
        )
        return resultado

    resultado["modelo"] = f"groq/{ia['modelo']}"
    datos = ia["datos"]
    mostradas = {(documentos[di].archivo, pi + 1) for di, pi in elegidas}
    hallazgos, descartados = comprobar_hallazgos(datos.get("hallazgos"), documentos, mostradas)
    resultado["hallazgos"] = hallazgos
    resultado["no_comprobados"] = descartados
    resultado["encontrado"] = bool(hallazgos)
    resultado["estado"] = ESTADO_ENCONTRADO if hallazgos else ESTADO_NO_APARECE
    resultado["respuesta"] = respuesta_corta(hallazgos, descartados)
    logger.info(
        f"[CONSULTA-SOPORTES] documentos={len(documentos)} paginas={total_paginas} "
        f"enviadas={len(elegidas)} hallazgos={len(hallazgos)} no_comprobados={descartados}"
    )
    return resultado
