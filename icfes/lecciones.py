"""Las lecciones: lo que se estudia ANTES de practicar.

El banco de preguntas mide y corrige, pero no enseña un tema desde cero. Quien
no sabe qué es una mediana no la aprende fallando diez preguntas de mediana. Por
eso cada área trae además lecciones cortas, de 5 a 15 minutos:

- un **gancho** que despierta la curiosidad,
- la **idea clave** en una o dos frases,
- la **explicación** en párrafos cortos,
- un **ejemplo resuelto** paso a paso,
- el **truco** para el día del examen y los **errores** más comunes,
- **tarjetas de memoria** (frente y reverso) para repasar lo esencial,
- un **chequeo** de dos o tres preguntas para saber si quedó claro.

Viven en ``icfes/lecciones/``, un JSON por área, igual que el banco: se pueden
leer y corregir sin saber programar.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .banco import ETIQUETA_AL_INICIO, MENCION_DE_LETRA
from .dominio import AREAS, OPCIONES_POR_PREGUNTA, ORDEN_AREAS, Area

#: Carpeta donde viven los archivos JSON de las lecciones.
DIRECTORIO_LECCIONES: Path = Path(__file__).parent / "lecciones"

#: El id dice el área y el número: L-MAT-03.
FORMATO_ID = re.compile(r"^L-(LC|MAT|SOC|CN|ING)-\d{2}$")
PREFIJO_AREA = {
    Area.LECTURA_CRITICA: "LC",
    Area.MATEMATICAS: "MAT",
    Area.SOCIALES_CIUDADANAS: "SOC",
    Area.CIENCIAS_NATURALES: "CN",
    Area.INGLES: "ING",
}

#: Una lección más corta que esto no alcanza a enseñar; más larga, no se termina.
MINUTOS_MIN, MINUTOS_MAX = 3, 20


class LeccionesInvalidas(Exception):
    """Un archivo de lecciones tiene un problema que impide usarlo."""


@dataclass(frozen=True)
class Tarjeta:
    """Una tarjeta de memoria: la pregunta adelante, la respuesta atrás."""

    frente: str
    reverso: str


@dataclass(frozen=True)
class Chequeo:
    """Una pregunta corta al final de la lección para saber si quedó claro."""

    pregunta: str
    opciones: tuple[str, ...]
    correcta: int
    porque: str


@dataclass(frozen=True)
class Ejemplo:
    """Un ejercicio resuelto paso a paso."""

    enunciado: str
    pasos: tuple[str, ...]
    respuesta: str


@dataclass(frozen=True)
class Leccion:
    """Una lección corta de un área del examen."""

    id: str
    area: Area
    titulo: str
    componente: str
    competencia: str
    minutos: int
    gancho: str
    idea: str
    explicacion: tuple[str, ...]
    ejemplo: Ejemplo
    truco: str
    errores: tuple[str, ...]
    tarjetas: tuple[Tarjeta, ...]
    chequeo: tuple[Chequeo, ...]
    temas: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        ficha = AREAS[self.area]
        if not FORMATO_ID.match(self.id):
            raise ValueError(f"{self.id}: el id debe tener la forma L-MAT-01")
        if not self.id.startswith(f"L-{PREFIJO_AREA[self.area]}-"):
            raise ValueError(f"{self.id}: el prefijo no corresponde a {ficha.nombre}")
        if self.componente not in ficha.componentes:
            raise ValueError(
                f"{self.id}: el componente «{self.componente}» no existe en {ficha.nombre}"
            )
        if self.competencia not in ficha.competencias:
            raise ValueError(
                f"{self.id}: la competencia «{self.competencia}» no existe en {ficha.nombre}"
            )
        if not MINUTOS_MIN <= self.minutos <= MINUTOS_MAX:
            raise ValueError(
                f"{self.id}: una lección dura entre {MINUTOS_MIN} y {MINUTOS_MAX} minutos"
            )
        for campo in ("titulo", "gancho", "idea", "truco"):
            if not getattr(self, campo).strip():
                raise ValueError(f"{self.id}: falta «{campo}»")
        if not 2 <= len(self.explicacion) <= 6 or any(not p.strip() for p in self.explicacion):
            raise ValueError(f"{self.id}: la explicación va en 2 a 6 párrafos, ninguno vacío")
        if (
            not self.ejemplo.pasos
            or not self.ejemplo.enunciado.strip()
            or not self.ejemplo.respuesta.strip()
        ):
            raise ValueError(f"{self.id}: el ejemplo necesita enunciado, pasos y respuesta")
        if not 1 <= len(self.errores) <= 4:
            raise ValueError(f"{self.id}: van de 1 a 4 errores comunes")
        if not 3 <= len(self.tarjetas) <= 6:
            raise ValueError(f"{self.id}: van de 3 a 6 tarjetas de memoria")
        if any(not t.frente.strip() or not t.reverso.strip() for t in self.tarjetas):
            raise ValueError(f"{self.id}: una tarjeta tiene un lado vacío")
        if not 2 <= len(self.chequeo) <= 3:
            raise ValueError(f"{self.id}: el chequeo lleva 2 o 3 preguntas")
        for c in self.chequeo:
            if len(c.opciones) != OPCIONES_POR_PREGUNTA:
                raise ValueError(f"{self.id}: cada pregunta del chequeo lleva 4 opciones")
            if not 0 <= c.correcta < OPCIONES_POR_PREGUNTA:
                raise ValueError(f"{self.id}: la opción correcta del chequeo va de 0 a 3")
            if len(c.porque.strip()) < 30:
                raise ValueError(
                    f"{self.id}: el «porque» del chequeo es demasiado corto para enseñar"
                )


def _leccion_desde_json(cruda: dict, area: Area, origen: Path) -> Leccion:
    """Convierte un diccionario del JSON en una :class:`Leccion` validada."""
    faltan = [
        campo
        for campo in (
            "id",
            "titulo",
            "componente",
            "competencia",
            "minutos",
            "gancho",
            "idea",
            "explicacion",
            "ejemplo",
            "truco",
            "errores",
            "tarjetas",
            "chequeo",
        )
        if campo not in cruda
    ]
    if faltan:
        raise LeccionesInvalidas(
            f"{origen.name} · {cruda.get('id', '?')}: faltan campos: {', '.join(faltan)}"
        )
    try:
        ej = cruda["ejemplo"]
        return Leccion(
            id=str(cruda["id"]),
            area=area,
            titulo=str(cruda["titulo"]),
            componente=str(cruda["componente"]),
            competencia=str(cruda["competencia"]),
            minutos=int(cruda["minutos"]),
            gancho=str(cruda["gancho"]),
            idea=str(cruda["idea"]),
            explicacion=tuple(str(p) for p in cruda["explicacion"]),
            ejemplo=Ejemplo(
                enunciado=str(ej["enunciado"]),
                pasos=tuple(str(p) for p in ej["pasos"]),
                respuesta=str(ej["respuesta"]),
            ),
            truco=str(cruda["truco"]),
            errores=tuple(str(e) for e in cruda["errores"]),
            tarjetas=tuple(
                Tarjeta(frente=str(t["frente"]), reverso=str(t["reverso"]))
                for t in cruda["tarjetas"]
            ),
            chequeo=tuple(
                Chequeo(
                    pregunta=str(c["pregunta"]),
                    opciones=tuple(str(o) for o in c["opciones"]),
                    correcta=int(c["correcta"]),
                    porque=str(c["porque"]),
                )
                for c in cruda["chequeo"]
            ),
            temas=tuple(str(t) for t in cruda.get("temas", [])),
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise LeccionesInvalidas(f"{origen.name} · {cruda.get('id', '?')}: {exc}") from exc


def cargar_lecciones(directorio: Path | None = None) -> tuple[Leccion, ...]:
    """Lee todos los archivos de lecciones, en el orden de las áreas del examen.

    Si la carpeta no existe, no hay lecciones: el sistema sigue funcionando
    solo con el banco de preguntas.

    Raises:
        LeccionesInvalidas: si un archivo está mal armado o hay ids repetidos.
    """
    carpeta = directorio or DIRECTORIO_LECCIONES
    if not carpeta.is_dir():
        return ()
    por_area: dict[Area, list[Leccion]] = {a: [] for a in ORDEN_AREAS}
    vistos: dict[str, str] = {}
    for archivo in sorted(carpeta.glob("*.json")):
        try:
            datos = json.loads(archivo.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise LeccionesInvalidas(f"{archivo.name}: el JSON está mal escrito ({exc})") from exc
        try:
            area = Area(datos["area"])
        except (KeyError, ValueError) as exc:
            raise LeccionesInvalidas(
                f"{archivo.name}: el campo 'area' falta o no es válido"
            ) from exc
        for cruda in datos.get("lecciones", []):
            leccion = _leccion_desde_json(cruda, area, archivo)
            if leccion.id in vistos:
                raise LeccionesInvalidas(
                    f"El id «{leccion.id}» está repetido ({vistos[leccion.id]} y {archivo.name})"
                )
            vistos[leccion.id] = archivo.name
            por_area[area].append(leccion)
    return tuple(lec for area in ORDEN_AREAS for lec in por_area[area])


def revisar_lecciones(lecciones: tuple[Leccion, ...]) -> list[str]:
    """Problemas de calidad que no impiden usar las lecciones, pero las empeoran."""
    avisos: list[str] = []
    for lec in lecciones:
        textos = [lec.truco, *lec.errores, *(c.porque for c in lec.chequeo)]
        if any(MENCION_DE_LETRA.search(t) for t in textos):
            avisos.append(
                f"{lec.id}: nombra una letra de opción, pero las opciones del chequeo se barajan"
            )
        for c in lec.chequeo:
            limpias = [o.strip().lower() for o in c.opciones]
            if len(set(limpias)) != len(limpias):
                avisos.append(f"{lec.id}: una pregunta del chequeo tiene dos opciones iguales")
            if any(ETIQUETA_AL_INICIO.match(o) for o in c.opciones):
                avisos.append(f"{lec.id}: una opción del chequeo trae su letra escrita adentro")
    for area in ORDEN_AREAS:
        del_area = [lec for lec in lecciones if lec.area is area]
        if not del_area:
            avisos.append(f"{AREAS[area].nombre}: no tiene lecciones")
            continue
        for componente in AREAS[area].componentes:
            if not any(lec.componente == componente for lec in del_area):
                avisos.append(
                    f"{AREAS[area].nombre}: el componente «{componente}» no tiene lección"
                )
    return avisos


def resumen_lecciones(lecciones: tuple[Leccion, ...]) -> str:
    """Cuántas lecciones y minutos hay por área, para mostrar en la consola."""
    lineas = [f"Lecciones — {len(lecciones)} en total", ""]
    for area in ORDEN_AREAS:
        del_area = [lec for lec in lecciones if lec.area is area]
        minutos = sum(lec.minutos for lec in del_area)
        lineas.append(f"  {AREAS[area].nombre:<24} {len(del_area):>3} lecciones · {minutos} min")
    return "\n".join(lineas)
