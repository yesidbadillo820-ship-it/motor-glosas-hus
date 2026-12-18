"""Lo que el motor guarda un rato en memoria para no volver a contarlo (18-12-2026).

Yesid, 18-12-2026: «tengo muy lento el motor y ese es uno de los problemas más grandes
a la fecha». Ese día, a las 10:39, la página de Inicio no cargó: «El motor no contestó
en 30 segundos» en todas las tarjetas. El registro del PC (`[CONEXIONES]` del vigía de
conexiones) dijo quién tenía tomadas las 15 conexiones a la base cuando pasó:

- la campanita de notificaciones (`GET /notificaciones/badge`): cinco o seis a la vez,
  de 67 a 162 s cada una. Aunque solo muestra un número, recalculaba todas las
  notificaciones de la persona, y cada pantalla abierta la vuelve a pedir cada minuto,
  haya contestado la anterior o no;
- Pre-auditoría: el resumen de fuentes (65 s), el consolidado (129 s, dos copias a la
  vez), las estadísticas y los pendientes de facturación, varias copias de cada uno.

Con las 15 conexiones tomadas, todo lo demás hacía fila y a los 30 s fallaba con
«QueuePool limit of size 5 overflow 10 reached» (de 9:22 a 9:23 y de 10:38 a 10:39).

`Guardado` hace dos cosas, sin cambiar la forma de contar:

- **Guarda el resultado** unos segundos (`segundos`). Mientras no venza, la pregunta se
  contesta con lo guardado, sin tocar la base.
- **Cuenta una sola vez lo que piden varios a la vez.** Si llegan diez preguntas iguales
  mientras se está contando, las otras nueve esperan ese mismo cálculo en vez de lanzar
  nueve más. Con `servir_viejo=True` ni siquiera esperan: se llevan el último resultado
  (sirve para la campanita, que se vuelve a pedir sola en un minuto).

Mientras esperan, sueltan su conexión a la base (`soltar`, normalmente `db.rollback`):
si no, las nueve que esperan seguirían ocupando nueve conexiones.

Lo guardado se borra solo cuando se confirma (commit) un cambio en las tablas que el
guardado vigila (`tablas` y `prefijos`), con oyentes de la base como los de la caché
del resumen de la Bandeja (`app/services/bandeja_glosas.py`, T4.3). Con varios
procesos, cada uno tendría su copia; en el PC de cartera el motor corre en uno solo.
"""

from __future__ import annotations

import copy
import threading
import time
from collections.abc import Callable, Hashable, Iterable
from typing import Any

#: Cuánto espera una pregunta el cálculo que ya está haciendo otra. Si se pasa, cuenta
#: ella misma (sin guardar en lugar de la otra): nadie se queda esperando para siempre.
ESPERA_MAXIMA_S = 60.0

_TODOS: list[Guardado] = []
_TODOS_CANDADO = threading.Lock()


class Guardado:
    """Resultados guardados por llave, con vencimiento y un solo cálculo a la vez."""

    def __init__(
        self,
        nombre: str,
        segundos: float,
        *,
        tablas: Iterable[str] = (),
        prefijos: Iterable[str] = (),
        espera_maxima_s: float = ESPERA_MAXIMA_S,
    ) -> None:
        self.nombre = nombre
        self.segundos = float(segundos)
        self.tablas = frozenset(t.lower() for t in tablas)
        self.prefijos = tuple(p.lower() for p in prefijos)
        self.espera_maxima_s = float(espera_maxima_s)
        self._datos: dict[Hashable, tuple[float, Any]] = {}
        self._en_curso: dict[Hashable, threading.Event] = {}
        self._candado = threading.Lock()
        self._generacion = 0
        #: Cuántas veces se contó de verdad (para las pruebas y el diagnóstico).
        self.calculos = 0
        with _TODOS_CANDADO:
            _TODOS.append(self)

    # ── Borrar ─────────────────────────────────────────────────────────────
    def olvidar(self) -> None:
        """Borra lo guardado. Un cálculo que estaba en curso devuelve su resultado,
        pero ya no lo guarda: puede ser de antes del cambio."""
        with self._candado:
            self._datos.clear()
            self._generacion += 1

    def vigila(self, tabla: str) -> bool:
        t = (tabla or "").lower()
        return t in self.tablas or any(t.startswith(p) for p in self.prefijos)

    # ── Leer ───────────────────────────────────────────────────────────────
    def obtener(
        self,
        llave: Hashable,
        calcular: Callable[[], Any],
        *,
        servir_viejo: bool = False,
        soltar: Callable[[], Any] | None = None,
    ) -> Any:
        """Lo guardado para `llave` si no ha vencido; si no, `calcular()` (una sola vez
        aunque pregunten varios a la vez). Devuelve siempre una copia: quien la recibe
        puede cambiarla sin dañar lo guardado."""
        solto = False
        while True:
            ahora = time.monotonic()
            with self._candado:
                guardado = self._datos.get(llave)
                if guardado is not None and ahora - guardado[0] < self.segundos:
                    return copy.deepcopy(guardado[1])
                evento = self._en_curso.get(llave)
                if evento is None:
                    evento = threading.Event()
                    self._en_curso[llave] = evento
                    generacion = self._generacion
                    break
            # Otra pregunta ya está contando lo mismo.
            if servir_viejo and guardado is not None:
                return copy.deepcopy(guardado[1])
            if soltar is not None and not solto:
                solto = True
                try:
                    soltar()
                except Exception:  # noqa: BLE001 — soltar la conexión es un favor, no una condición
                    pass  # adorno: si no se suelta, la pregunta espera con su conexión, como antes
            if not evento.wait(self.espera_maxima_s):
                # Se demoró demasiado: esta pregunta cuenta por su lado, sin guardar.
                return calcular()
            # Terminó: se vuelve a mirar. Si lo guardó, sale arriba; si falló o quedó
            # viejo por un cambio, esta pregunta toma el turno de contar.
        try:
            datos = calcular()
        except BaseException:
            with self._candado:
                self._en_curso.pop(llave, None)
            evento.set()
            raise
        with self._candado:
            self.calculos += 1
            if generacion == self._generacion:
                self._datos[llave] = (time.monotonic(), copy.deepcopy(datos))
            self._en_curso.pop(llave, None)
        evento.set()
        return datos


def olvidar_todo() -> None:
    """Borra todo lo guardado (las pruebas, entre una y otra)."""
    with _TODOS_CANDADO:
        todos = list(_TODOS)
    for g in todos:
        g.olvidar()


def olvidar_por_tablas(tablas: Iterable[str]) -> list[str]:
    """Borra los guardados que vigilan alguna de esas tablas. Devuelve sus nombres."""
    tablas = [t for t in tablas if t]
    if not tablas:
        return []
    with _TODOS_CANDADO:
        todos = list(_TODOS)
    borrados = []
    for g in todos:
        if any(g.vigila(t) for t in tablas):
            g.olvidar()
            borrados.append(g.nombre)
    return borrados


def llave_de_la_base(db: Any) -> int:
    """Para que dos bases (las de las pruebas, por ejemplo) no compartan resultados."""
    try:
        return id(db.get_bind())
    except Exception:  # noqa: BLE001 — sin base conocida, se separa por sesión
        return id(db)


# ── Los oyentes: un cambio confirmado borra lo que vigila esa tabla ─────────────────
_LLAVE_SESION = "memoria_corta_tablas"


def _tabla_de(objeto: Any) -> str | None:
    tabla = getattr(type(objeto), "__table__", None)
    return getattr(tabla, "name", None)


def _anotar_al_escribir(session, flush_context) -> None:
    tablas = {
        t for t in (_tabla_de(o) for o in (*session.new, *session.dirty, *session.deleted)) if t
    }
    if tablas:
        session.info.setdefault(_LLAVE_SESION, set()).update(tablas)


def _anotar_en_lote(orm_execute_state) -> None:
    if not (
        orm_execute_state.is_insert or orm_execute_state.is_update or orm_execute_state.is_delete
    ):
        return
    mapeo = getattr(orm_execute_state, "bind_mapper", None)
    tabla = getattr(getattr(mapeo, "local_table", None), "name", None)
    if tabla:
        orm_execute_state.session.info.setdefault(_LLAVE_SESION, set()).add(tabla)


def _olvidar_al_confirmar(session) -> None:
    tablas = session.info.pop(_LLAVE_SESION, None)
    if tablas:
        olvidar_por_tablas(tablas)


def _descartar_al_deshacer(session, *args) -> None:
    session.info.pop(_LLAVE_SESION, None)


def _poner_oyentes() -> None:
    from sqlalchemy import event
    from sqlalchemy.orm import Session

    if event.contains(Session, "after_commit", _olvidar_al_confirmar):
        return
    event.listen(Session, "after_flush", _anotar_al_escribir)
    event.listen(Session, "do_orm_execute", _anotar_en_lote)
    event.listen(Session, "after_commit", _olvidar_al_confirmar)
    event.listen(Session, "after_rollback", _descartar_al_deshacer)


_poner_oyentes()
