"""La base de conocimiento: lo que dicen las guías, los estudios y los reguladores.

Vive en ``conocimiento.json``, una ficha por afirmación, cada una con su fuente
y su página. Sirve para dos cosas:

1. El informe cita la ficha al lado de cada número que la pone a prueba
   («la guía de FBS, pág. 2, dice que el dólar y el oro van al revés; en el
   último año la correlación medida fue…»).
2. A la IA se le pasan **solo** las fichas que tocan la pregunta, y se le
   prohíbe afirmar algo que no esté en ellas o en los datos.

La búsqueda es por palabras, sin «embeddings» ni servicios de afuera: con 50
fichas no hace falta más, y así funciona sin internet.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ARCHIVO = Path(__file__).with_name("conocimiento.json")

TIPOS_VALIDOS = {
    "verificado",
    "academico",
    "analisis",
    "regulador",
    "broker",
    "tesis",
    "sin_verificar",
}

#: Palabras que no ayudan a encontrar nada.
# fmt: off
VACIAS = frozenset({
    "a", "al", "algo", "ante", "como", "con", "cual", "cuales", "cuando", "de", "del", "desde",
    "donde", "el", "ella", "en", "entre", "es", "esa", "ese", "esta", "estan", "este", "esto",
    "fue", "hay", "hoy", "la", "las", "le", "lo", "los", "mas", "me", "mi", "muy", "no", "o",
    "para", "pero", "por", "porque", "que", "se", "ser", "si", "sin", "sobre", "su", "sus",
    "te", "tiene", "un", "una", "uno", "unos", "usted", "va", "van", "y", "ya", "yo",
})
# fmt: on


@dataclass(frozen=True)
class Ficha:
    id: str
    tema: str
    afirmacion: str
    fuente: str
    documento: str
    pagina: str
    tipo: str
    comprobacion: str
    medida: str = ""

    @property
    def cita(self) -> str:
        pagina = f", pág. {self.pagina}" if self.pagina and self.pagina[0].isdigit() else ""
        return f"{self.fuente}{pagina}"


def normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto)
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return sin_tildes.lower()


def palabras(texto: str) -> list[str]:
    return [
        p for p in re.findall(r"[a-z0-9]+", normalizar(texto)) if p not in VACIAS and len(p) > 2
    ]


@lru_cache(maxsize=1)
def cargar_todo() -> dict:
    return json.loads(ARCHIVO.read_text(encoding="utf-8"))


def fichas() -> list[Ficha]:
    return [Ficha(**f) for f in cargar_todo()["fichas"]]


def documentos() -> list[dict]:
    return list(cargar_todo()["documentos"])


def por_id(identificador: str) -> Ficha | None:
    return next((f for f in fichas() if f.id == identificador), None)


def de_la_medida(medida: str) -> list[Ficha]:
    """Las fichas que una medición del bot pone a prueba."""
    return [f for f in fichas() if f.medida == medida]


def buscar(pregunta: str, cuantas: int = 8) -> list[Ficha]:
    """Las fichas que más palabras comparten con la pregunta.

    Pesan más las palabras raras (las que salen en pocas fichas): «AUD» dice
    mucho más que «oro», que sale en casi todas.
    """
    todas = fichas()
    textos = [set(palabras(f"{f.afirmacion} {f.fuente} {f.tema} {f.comprobacion}")) for f in todas]
    frecuencia: dict[str, int] = {}
    for t in textos:
        for p in t:
            frecuencia[p] = frecuencia.get(p, 0) + 1
    consulta = set(palabras(pregunta))
    puntajes = []
    for ficha, t in zip(todas, textos, strict=True):
        comunes = consulta & t
        if not comunes:
            continue
        puntaje = sum(1.0 / frecuencia[p] for p in comunes)
        puntajes.append((puntaje, ficha.id, ficha))
    puntajes.sort(key=lambda x: (-x[0], x[1]))
    return [f for _, _, f in puntajes[:cuantas]]


def revisar() -> list[str]:
    """Problemas de la base de conocimiento. Vacío = todo en orden."""
    problemas = []
    vistos = set()
    for f in fichas():
        if f.id in vistos:
            problemas.append(f"{f.id}: id repetido")
        vistos.add(f.id)
        if f.tipo not in TIPOS_VALIDOS:
            problemas.append(f"{f.id}: tipo «{f.tipo}» desconocido")
        if not f.fuente.strip() or not f.documento.strip():
            problemas.append(f"{f.id}: sin fuente o sin documento")
        if not f.afirmacion.strip():
            problemas.append(f"{f.id}: sin afirmación")
    return problemas
