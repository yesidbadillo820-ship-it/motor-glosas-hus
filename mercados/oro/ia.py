"""La IA que redacta la lectura, y la guardia que no la deja inventar.

**Qué hace la IA y qué no.** Todo número del informe lo calcula Python. La IA
solo los pone en palabras: la «lectura del día» y las respuestas a las
preguntas que usted le haga. No ve internet ni calcula nada.

**Gratis, a propósito.** Se usa Groq (``openai/gpt-oss-120b`` y, si se le
acaba el cupo, ``openai/gpt-oss-20b``: los mismos modelos que el motor de
glosas, ver ``app/services/modelos_groq.py``). El auditor decidió no gastar más
en IA de pago (G-24 del registro); este bot no llama a ninguna. Sin clave de
Groq el bot funciona igual, con la lectura armada por reglas.

**La guardia.** Después de que la IA responde, cada frase se revisa:

- toda cifra debe estar en los datos o en las fichas que se le pasaron
  (redondearla está permitido; cambiarla, no). La frase con una cifra
  inventada se borra y se dice cuál fue;
- toda frase que dé una orden («compre», «venda», «abra una posición», «es
  buen momento para entrar») se borra: el bot no da órdenes (G-47).

Así se cumple el mandamiento 10 del proyecto: cada número que se entrega se
puede rastrear hasta su fuente.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from ..enlace import RAIZ

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

#: Cómo se presenta el bot ante Groq. Sin esto, Python se presenta con su
#: nombre por defecto («Python-urllib») y el escudo de Cloudflare que protege a
#: Groq lo rechaza con «403, error code: 1010» antes de mirar la clave. Pasó en
#: la primera corrida real en el PC de cartera (20-11-2026): la lectura salió
#: por reglas con «Groq contestó 403». Es lo contrario de FRED, que corta la
#: conexión si el programa SÍ se presenta (ver fuentes.py).
AGENTE = "mercados-oro/1.0"
MODELOS: tuple[str, ...] = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
ESPERA_SEGUNDOS = 60

SISTEMA = """Usted es el analista del bot del oro de un auditor colombiano. Escribe en español \
claro, de usted, para alguien que no es economista; si usa un término técnico, lo explica en \
pocas palabras.

REGLAS QUE NO SE ROMPEN:
1. Cada número que escriba debe estar en el bloque DATOS o en las FICHAS. Cópielo tal cual \
(puede redondearlo). Si un dato no está, diga «no hay dato»: no lo calcule ni lo invente.
2. No pronostique el precio ni diga si va a subir o bajar. Puede explicar qué está descontando \
el mercado y qué factores empujan hacia cada lado.
3. Nunca dé órdenes: nada de «compre», «venda», «abra una posición» ni «es buen momento para \
entrar». La decisión es de la persona.
4. Separe lo MEDIDO por el bot (los DATOS) de lo que DICEN las guías y los estudios (las \
FICHAS). Cite la ficha entre corchetes, por ejemplo [F04].
5. Si una regla de las guías no se cumple en los datos, dígalo con claridad.
6. Si la evidencia no alcanza para responder, diga «no hay evidencia suficiente».
7. Párrafos cortos. Sin tablas ni listas largas."""

TAREA_LECTURA = """Escriba la LECTURA DEL DÍA en un máximo de 280 palabras, en cinco párrafos:
1) qué pasó con el precio, en qué régimen está según el curso y si ese régimen anticipó algo;
2) el corto plazo: tasas, dólar y miedo en la bolsa, qué dice la regla de las guías y si se \
está cumpliendo en los datos;
3) el fondo: bancos centrales y fondos especulativos, con la fecha de cada dato;
4) las posibles entradas: qué regla de las guías se cumple hoy o qué le falta (con su nivel), \
y cuánto ha funcionado en la historia contra entrar cualquier día. Describa las reglas; no \
recomiende ninguna;
5) el riesgo de operar el oro con apalancamiento con la volatilidad de hoy.
Sin títulos ni negritas: cinco párrafos de texto corrido."""


class SinIA(Exception):
    """No se pudo usar la IA. El mensaje dice por qué, en palabras simples."""


# ------------------------------------------------------------------ la clave
def clave_groq(raiz: Path = RAIZ) -> str | None:
    """La clave de Groq: la variable de entorno o el `.env` del motor.

    No se escribe en ningún archivo ni se muestra: solo se lee. Si falta, el
    bot dice cómo ponerla (``setx GROQ_API_KEY …``) sin escribir ningún valor.
    """
    valor = os.environ.get("GROQ_API_KEY", "").strip()
    if valor:
        return valor
    for ruta in (Path.cwd() / ".env", raiz / ".env"):
        try:
            texto = ruta.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for linea in texto.splitlines():
            linea = linea.strip()
            if linea.startswith("#") or "=" not in linea:
                continue
            nombre, _, dato = linea.partition("=")
            if nombre.removeprefix("export ").strip() == "GROQ_API_KEY":
                dato = dato.strip().strip("\"'")
                if dato:
                    return dato
    return None


# ------------------------------------------------------------------ la llamada
Enviar = Callable[[str, dict, dict, int], dict]


def _enviar(url: str, cuerpo: dict, cabeceras: dict, espera: int) -> dict:
    datos = json.dumps(cuerpo).encode("utf-8")
    peticion = urllib.request.Request(url, data=datos, headers=cabeceras, method="POST")
    with urllib.request.urlopen(peticion, timeout=espera) as respuesta:
        return json.loads(respuesta.read())


def preguntar(
    sistema: str,
    usuario: str,
    clave: str,
    modelos: Iterable[str] = MODELOS,
    enviar: Enviar = _enviar,
) -> tuple[str, str]:
    """Le pregunta a Groq, pasando al siguiente modelo si uno no tiene cupo.

    Devuelve (texto, modelo). Si ninguno contesta, lanza SinIA con el motivo.
    """
    cabeceras = {
        "Authorization": f"Bearer {clave}",
        "Content-Type": "application/json",
        "User-Agent": AGENTE,
    }
    fallas: list[str] = []
    for modelo in modelos:
        cuerpo: dict = {
            "model": modelo,
            "temperature": 0.2,
            "max_tokens": 1400,
            "messages": [
                {"role": "system", "content": sistema},
                {"role": "user", "content": usuario},
            ],
        }
        if "gpt-oss" in modelo:
            # Modelo razonador: que piense poco y no devuelva el razonamiento,
            # igual que en el motor (consulta_soportes.py).
            cuerpo["reasoning_effort"] = "low"
            cuerpo["include_reasoning"] = False
        try:
            respuesta = enviar(GROQ_URL, cuerpo, cabeceras, ESPERA_SEGUNDOS)
            texto = (respuesta["choices"][0]["message"].get("content") or "").strip()
        except urllib.error.HTTPError as error:
            if error.code == 401:
                raise SinIA("Groq rechazó la clave (401): revise GROQ_API_KEY.") from error
            fallas.append(f"{modelo}: {_explicar(error)}")
            continue
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
            ValueError,
            KeyError,
            IndexError,
        ) as error:
            fallas.append(f"{modelo}: no contestó ({type(error).__name__})")
            continue
        if texto:
            return texto, modelo
        fallas.append(f"{modelo}: devolvió una respuesta vacía")
    # Se dice qué pasó con CADA modelo: el 20-11 solo se veía el último, y el
    # motivo de verdad (el escudo de Cloudflare) quedaba escondido.
    raise SinIA("Groq no respondió. " + "; ".join(fallas or ["ningún modelo disponible"]))


def _explicar(error: urllib.error.HTTPError) -> str:
    """El código de Groq en palabras, con lo que trae la respuesta."""
    try:
        cuerpo = error.read()[:300].decode("utf-8", errors="replace")
    except (OSError, AttributeError, ValueError):
        cuerpo = ""
    if error.code == 403 and "1010" in cuerpo:
        return "403, el escudo de Cloudflare rechazó cómo se presentó el programa (código 1010)"
    if error.code == 429:
        return "429, se acabó el cupo gratis del minuto o del día"
    detalle = " ".join(cuerpo.split())[:120]
    return f"contestó {error.code}" + (f" ({detalle})" if detalle else "")


# ------------------------------------------------------------------ la guardia
_FECHA = re.compile(
    r"\b(\d{1,2})[-/](\d{1,2})[-/](\d{4})\b|\b(\d{4})-(\d{2})-(\d{2})\b|"
    r"\b(\d{1,2}) de (enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|"
    r"noviembre|diciembre)(?: de (\d{4}))?\b",
    re.IGNORECASE,
)
_NUMERO = re.compile(r"(?<![A-Za-z0-9_])[-−+]?\d[\d.,]*\d|(?<![A-Za-z0-9_])[-−+]?\d")
# La tipografía fina que usa la IA: guiones que no se cortan y espacios angostos.
_GUIONES = str.maketrans(dict.fromkeys("\u2010\u2011\u2012\u2013", "-"))
_ESPACIOS = "\u00a0\u202f\u2009"
_MILES_CON_ESPACIO = re.compile(rf"(?<!\d)\d{{1,3}}(?:[ {_ESPACIOS}]\d{{3}})+(?!\d)")


def normalizar(texto: str) -> str:
    """El texto con la tipografía de siempre, para poder revisarlo.

    En la corrida real del 20-11-2026 la IA escribió «3 685,50» con un espacio
    angosto (U+202F) entre los miles y «19‑11‑2026» con un guion que no se
    corta (U+2011). La guardia no reconocía ni la cifra ni la fecha, y borró
    tres frases que estaban bien. Aquí los miles separados por espacio pasan a
    punto («3.685,50»), los guiones raros a guion y los espacios raros a
    espacio. La frase que se muestra queda como la escribió la IA: esto solo es
    para revisarla.
    """
    texto = texto.translate(_GUIONES)
    texto = _MILES_CON_ESPACIO.sub(lambda m: re.sub(f"[ {_ESPACIOS}]", ".", m.group()), texto)
    return re.sub(f"[{_ESPACIOS}]", " ", texto)


_PROTEGIDAS = {"EE. UU.": "EEUU§", "a. m.": "am§", "p. m.": "pm§", "pág.": "pag§", "etc.": "etc§"}
_ORDENES = re.compile(
    r"\b(c[oó]mpre(lo|n)?|v[eé]nda(lo|n)?|abr(a|an) (una |la )?(posici[oó]n|operaci[oó]n)|"
    r"entr(e|en) (en )?(largo|corto)|(le |les )?(recomiendo|sugiero|aconsejo) "
    r"(comprar|vender|entrar|abrir)|buen momento (para|de) (comprar|vender|entrar))\b",
    re.IGNORECASE,
)


def lecturas_de(token: str) -> list[tuple[float, int]]:
    """Las formas posibles de leer una cifra, con cuántos decimales trae cada una.

    «5.589» puede ser cinco mil quinientos ochenta y nueve (a la colombiana) o
    cinco coma quinientos ochenta y nueve (a la inglesa); la IA a veces
    escribe de una forma y a veces de la otra. Se aceptan las dos.
    """
    t = token.replace("−", "-").replace("+", "")
    if re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+", t):
        # «4.500» o «3.741»: en un texto en español son miles, no decimales.
        # Leerlos también a la inglesa (4,5) abría un portillo a cifras
        # inventadas que justo coincidían con otra de los datos.
        return [(float(t.replace(".", "")), 0)]
    opciones = []
    for miles, decimal in ((".", ","), (",", ".")):
        sin_miles = t.replace(miles, "")
        decimales = len(sin_miles.rsplit(decimal, 1)[1]) if decimal in sin_miles else 0
        try:
            opciones.append((float(sin_miles.replace(decimal, ".")), decimales))
        except ValueError:
            continue
    return opciones


def cifras_permitidas(*textos: str) -> set[float]:
    """Todas las cifras de los textos que se le pasaron a la IA, en sus lecturas posibles.

    También la misma cifra en positivo (−9,67 % y «cayó 9,67 %» son el mismo
    dato) y entre 100 («subió 8 pb» y «subió 0,08 puntos» también). Solo entre
    100: multiplicar por 100 convertía el «45 %» de una ficha en un «4.500»
    inventado que la guardia dejaba pasar.
    """
    salida: set[float] = set()
    for texto in textos:
        for token in _NUMERO.findall(_FECHA.sub(" ", normalizar(texto))):
            for x, _ in lecturas_de(token):
                salida.update({abs(x), abs(x) / 100})
    return salida


def _cuadra(token: str, permitidas: set[float]) -> bool:
    """La cifra coincide con una de los datos, redondeada a los decimales que trae."""
    lecturas = lecturas_de(token)
    if not lecturas:
        return True
    if re.fullmatch(r"[-−+]?\d+", token):
        valor = abs(int(token.lstrip("-−+")))
        if valor <= 12 or 1900 <= valor <= 2100:
            return True  # cuentas pequeñas («dos factores», «los 12 meses») y años
    for x, decimales in lecturas:
        tolerancia = 0.5 * 10 ** (-decimales) * 1.0001 + 1e-9
        if any(abs(abs(x) - p) <= tolerancia for p in permitidas):
            return True
    return False


_MESES = {
    m: i + 1
    for i, m in enumerate(
        [
            "enero",
            "febrero",
            "marzo",
            "abril",
            "mayo",
            "junio",
            "julio",
            "agosto",
            "septiembre",
            "octubre",
            "noviembre",
            "diciembre",
        ]
    )
}


def _fechas_de(texto: str) -> set[tuple[int, int, int | None]]:
    """Las fechas del texto como (día, mes, año), escriba como se escriba."""
    salida = set()
    for m in _FECHA.finditer(normalizar(texto)):
        g = m.groups()
        if g[0]:
            salida.add((int(g[0]), int(g[1]), int(g[2])))
        elif g[3]:
            salida.add((int(g[5]), int(g[4]), int(g[3])))
        else:
            salida.add((int(g[6]), _MESES[g[7].lower()], int(g[8]) if g[8] else None))
    return salida


def _fecha_conocida(fecha: tuple[int, int, int | None], conocidas: set) -> bool:
    dia, mes, anio = fecha
    return any(
        d == dia and m == mes and (anio is None or a is None or a == anio) for d, m, a in conocidas
    )


@dataclass
class Guardia:
    texto: str
    quitadas: list[dict] = field(default_factory=list)
    cifras_revisadas: int = 0

    def como_dict(self) -> dict:
        return {
            "texto": self.texto,
            "quitadas": self.quitadas,
            "cifras_revisadas": self.cifras_revisadas,
        }


def _frases(texto: str) -> list[str]:
    for original, marca in _PROTEGIDAS.items():
        texto = texto.replace(original, marca)
    partes = re.split(r"(?<=[.!?])\s+|\n+", texto)
    salida = []
    for p in partes:
        for original, marca in _PROTEGIDAS.items():
            p = p.replace(marca, original)
        if p.strip():
            salida.append(p.strip())
    return salida


def vigilar(texto: str, *fuentes: str) -> Guardia:
    """Revisa cada frase de la IA contra los textos que se le pasaron."""
    permitidas = cifras_permitidas(*fuentes)
    fechas_ok = set().union(*(_fechas_de(f) for f in fuentes)) if fuentes else set()
    guardia = Guardia(texto="")
    parrafos_limpios = []
    for parrafo in re.split(r"\n\s*\n", texto.strip()):
        frases_ok = []
        for frase in _frases(parrafo):
            revisar = normalizar(frase)
            if _ORDENES.search(revisar):
                guardia.quitadas.append(
                    {"frase": frase, "motivo": "da una orden de compra o venta"}
                )
                continue
            if any(not _fecha_conocida(f, fechas_ok) for f in _fechas_de(revisar)):
                guardia.quitadas.append(
                    {"frase": frase, "motivo": "trae una fecha que no está en los datos"}
                )
                continue
            tokens = _NUMERO.findall(_FECHA.sub(" ", revisar))
            guardia.cifras_revisadas += len(tokens)
            malas = [t for t in tokens if not _cuadra(t, permitidas)]
            if malas:
                guardia.quitadas.append(
                    {
                        "frase": frase,
                        "motivo": f"cifra que no sale de los datos: {', '.join(malas)}",
                    }
                )
                continue
            frases_ok.append(frase)
        if frases_ok:
            parrafos_limpios.append(" ".join(frases_ok))
    guardia.texto = "\n\n".join(parrafos_limpios)
    return guardia


# ------------------------------------------------------------------ lo que usa el bot
def redactar(datos: str, fichas: str, tarea: str, clave: str | None = None, **kwargs) -> dict:
    """Pide el texto a la IA y lo pasa por la guardia. Nunca lanza: si falla, dice por qué."""
    clave = clave or clave_groq()
    if not clave:
        return {
            "texto": None,
            "motivo": (
                "No hay clave de Groq (gratis). Para activarla, en PowerShell: "
                'setx GROQ_API_KEY "<su clave de console.groq.com>" y abra una ventana nueva.'
            ),
        }
    usuario = f"DATOS (calculados por el bot):\n{datos}\n\nFICHAS:\n{fichas}\n\n{tarea}"
    try:
        texto, modelo = preguntar(SISTEMA, usuario, clave, **kwargs)
    except SinIA as error:
        return {"texto": None, "motivo": str(error)}
    guardia = vigilar(texto, datos, fichas, tarea)
    if not guardia.texto.strip():
        return {
            "texto": None,
            "modelo": modelo,
            "guardia": guardia.como_dict(),
            "motivo": "la guardia borró todo lo que escribió la IA (ver abajo por qué).",
        }
    return {"texto": guardia.texto, "modelo": modelo, "guardia": guardia.como_dict()}
