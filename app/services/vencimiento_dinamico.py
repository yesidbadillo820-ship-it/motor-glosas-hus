"""Días restantes del plazo legal, calculados EN CALIENTE (V2, Pilar 4).

03-09-2026. La columna `dias_restantes` se escribe una vez, al analizar la
glosa, y queda congelada. La primera corrección intentó refrescarla con un
barrido periódico que la reescribía en la base; se descartó por decisión del
auditor: el tiempo es continuo y no se persiste — se calcula al leer.

Este módulo es ese cálculo: días hábiles que quedan del plazo del hospital
para contestar (`DIAS_HABILES_PARA_CONTESTAR`, 15), cruzando la fecha de
recepción de la glosa (o, sin ella, la de radicación de la factura) contra la
fecha de HOY, descontando fines de semana y festivos colombianos
(`FERIADOS_CO`, el mismo calendario que usa el motor para la extemporaneidad
— una sola verdad).

04-11-2026, PN-24. Hasta ese día el plazo era de 20 días, el mismo número de
la extemporaneidad (`glosa_service.DIAS_HABILES_LIMITE_EXTEMPORANEA`). Yesid,
sobre P-95: «15 días para todas, así estandarizamos y nos curamos en salud».
La extemporaneidad es otra cuenta: los 20 días hábiles que tiene la entidad
para glosar desde la radicación de la factura. Esa no cambia.

Quién lo usa: `motor_vencimientos.evaluar()` lo aplica a cada glosa en juego
al momento de responder la consulta, así que el tablero, los correos y la
pantalla ven siempre el valor de hoy sin que nadie escriba nada en la base.
La columna guardada queda solo como respaldo para glosas sin fechas.

Reglas duras:
  - Sin fecha base no se inventa plazo: devuelve None y manda el respaldo.
  - El conteo no se topa en 0. 0 = hoy es el último día hábil del plazo,
    todavía a tiempo (la misma cuenta de la extemporaneidad: `dias > 20`).
    Por debajo de 0, la glosa está vencida: −3 = vencida hace 3 días hábiles.
    Hasta el 04-11-2026 se topaba en 0, y Vencimientos, que marca VENCIDA por
    debajo de 0 (`motor_vencimientos.clasificar`), nunca vio una: en «Radicación
    y plazos» salía «Vencidas 0» y lo vencido se sumaba a «Críticas 3.903».
    Yesid pidió el arreglo: «para que no sigan sumándose por error a las
    críticas, ya que nunca bajan de 0».
  - A 3 días hábiles o menos, la glosa es CRÍTICA: rojo. Es el umbral de la
    tabla del área (`motor_vencimientos.Umbrales`, VENCIMIENTOS_DIAS_CRITICA).
    Hasta el 30-10-2026 este módulo tenía el suyo (3 días), y la bandeja decía
    «Vencen en ≤ 3 días: 1.972» mientras Vencimientos decía 3.778. Yesid: «deben
    salir de una sola regla». El 30-10 quedó la tabla del área, en 2; el
    04-11-2026 Yesid la pasó a 3 (PN-24): «Todo a 3 días para tener un mejor
    margen de maniobra».
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from functools import lru_cache
from typing import Any, Optional

# El plazo del hospital para contestar una glosa, en días hábiles desde su
# recepción. 04-11-2026, PN-24: 15 para todas las entidades (antes 20).
DIAS_HABILES_PARA_CONTESTAR = 15


def umbral_critico() -> int:
    """A cuántos días hábiles del vencimiento la glosa es crítica: el de la
    tabla del área, el mismo de Vencimientos (una sola regla, 30-10-2026)."""
    from app.services.motor_vencimientos import Umbrales

    return Umbrales.desde_entorno().critica


def _a_fecha(v: Any) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return None


def dias_restantes_hoy(fecha_base: Any, hoy: Optional[date] = None) -> Optional[int]:
    """Días hábiles que quedan del plazo legal, contados contra HOY.

    Consume un día por cada día hábil transcurrido DESPUÉS de la fecha base
    (el propio día de radicación no consume), saltando sábados, domingos y
    festivos colombianos. None si no hay fecha: sin fecha no hay plazo.
    0 es el último día; negativo, vencida hace esos días hábiles (sin tope).
    """
    base = _a_fecha(fecha_base)
    if base is None:
        return None
    from app.services.extemporaneidad_texto import _cargar_feriados

    # `hoy` puede llegar con hora (la recepción pasa `datetime.now()`): sin
    # esto, comparar fecha con fecha y hora tumbaba la fila (10-11-2026).
    hoy = _a_fecha(hoy) or date.today()
    if hoy <= base:
        return DIAS_HABILES_PARA_CONTESTAR
    consumidos = _consumidos(base, hoy, tuple(_cargar_feriados()))
    return DIAS_HABILES_PARA_CONTESTAR - consumidos


def dias_habiles_entre(desde: Any, hasta: Any) -> Optional[int]:
    """Los días hábiles que pasaron de `desde` a `hasta`, con la misma cuenta
    del plazo: el propio día de `desde` no cuenta, ni los sábados, domingos y
    festivos. 0 si `hasta` no es posterior; None sin alguna de las dos."""
    base, fin = _a_fecha(desde), _a_fecha(hasta)
    if base is None or fin is None:
        return None
    if fin <= base:
        return 0
    from app.services.extemporaneidad_texto import _cargar_feriados

    return _consumidos(base, fin, tuple(_cargar_feriados()))


@lru_cache(maxsize=8192)
def _consumidos(base: date, hoy: date, feriados: tuple[str, ...]) -> int:
    """Los días hábiles entre la fecha base y hoy, contados una sola vez.

    Revisión en contra del 24-10-2026: el aviso rojo de «vencen en 24 h» y
    «Mis glosas» cuentan esto glosa por glosa, día por día, y muchas glosas
    comparten la fecha. Con 10.000 glosas viejas el aviso tardaba unos 4 s.
    La memoria va por (fecha, hoy, festivos): la cifra es la misma de siempre.
    """
    from app.services.extemporaneidad_texto import _dias_habiles

    return _dias_habiles(base, hoy, feriados)


def fecha_limite(fecha_base: Any) -> Optional[date]:
    """El último día hábil del plazo para contestar: el día en que
    `dias_restantes_hoy` da 0. None sin fecha base (no se inventa).

    10-11-2026 (prueba en vivo de «Radicación y plazos»). La columna «Vence»
    mostraba el VENCE guardado del libro de Cartera, que casi nunca está y no
    siempre es el del plazo que cuenta el motor: una glosa decía «Vence
    02/11/2026» y «Vencida hace 3», que da el 5 de noviembre. Esta es la fecha
    de la misma cuenta de los días (PN-24: 15 días hábiles desde la recepción,
    sin sábados, domingos ni festivos).
    """
    base = _a_fecha(fecha_base)
    if base is None:
        return None
    from app.services.extemporaneidad_texto import _cargar_feriados

    return _limite(base, tuple(_cargar_feriados()))


@lru_cache(maxsize=8192)
def _limite(base: date, feriados: tuple[str, ...]) -> date:
    """El día hábil número `DIAS_HABILES_PARA_CONTESTAR` después de la fecha
    base, contado como `extemporaneidad_texto._dias_habiles` (el día de la
    fecha base no cuenta). Con memoria, como `_consumidos`: muchas glosas
    comparten la fecha."""
    festivos = frozenset(feriados)
    d, faltan = base, DIAS_HABILES_PARA_CONTESTAR
    while faltan > 0:
        d += timedelta(days=1)
        if d.weekday() < 5 and d.strftime("%Y-%m-%d") not in festivos:
            faltan -= 1
    return d


def fecha_limite_de(glosa: Any) -> Optional[date]:
    """Hasta cuándo hay plazo para contestar una glosa, con la misma fecha
    base de `dias_restantes_de`: la recepción y, sin ella, la radicación de la
    factura. None sin ninguna de las dos."""
    base = getattr(glosa, "fecha_recepcion", None) or getattr(
        glosa, "fecha_radicacion_factura", None
    )
    return fecha_limite(base)


def vence_para_mostrar(glosa: Any) -> tuple[Optional[str], Optional[str]]:
    """La fecha «vence» de una pantalla y, aparte, el VENCE del libro de Cartera (PN-23).

    La de la pantalla es la del plazo que cuenta el motor, la misma de los días
    (`fecha_limite_de`): así «vence» y «quedan N días» no se contradicen. Solo sin
    fecha de recepción ni de radicación queda la de Cartera, que en ese caso es con
    la que se cuentan los días. El VENCE de Cartera se devuelve aparte, como dato.

    02-12-2026: la ficha de la Bandeja decía «vence 30/11/2026», el VENCE del libro,
    junto a «2 días», la cuenta del motor, que daba el 2-12 (la HUS0000577180,
    recibida el 10-11, con los festivos del 2 y el 16 de noviembre). Vencimientos ya
    mostraba la del motor desde el 10-11; ahora las dos pantallas salen de aquí.
    """
    cartera = getattr(glosa, "fecha_vencimiento", None)
    try:
        limite = fecha_limite_de(glosa)
    except Exception:  # noqa: BLE001 — sin cálculo vivo, queda el guardado
        limite = None
    if limite is not None:
        vence = limite.isoformat()
    else:
        vence = cartera.isoformat() if cartera else None
    if not cartera:
        de_cartera = None
    elif hasattr(cartera, "date"):
        de_cartera = cartera.date().isoformat()
    else:
        de_cartera = cartera.isoformat()
    return vence, de_cartera


def dias_restantes_de(glosa: Any, hoy: Optional[date] = None) -> Optional[int]:
    """El plazo vivo de una glosa: recepción de la glosa contra hoy.

    Sin fecha de recepción se usa la de radicación de la factura; sin ninguna,
    None (y el que llama decide si usa el valor guardado como respaldo).

    20-10-2026 (revisión en contra del arreglo de la fecha de radicación). Antes
    mandaba la radicación de la factura. Casi ninguna glosa analizada la tenía
    guardada, así que el tablero contaba desde la recepción; cuando /analizar
    empezó a guardarla, una glosa recibida hace tres días hábiles salía en ALTA
    y una extemporánea, VENCIDA. El plazo que se vigila es el del hospital para
    contestar, y ese corre desde que recibió la glosa (CO-03: «desde la fecha de
    cada glosa»). Cuántos días son (hoy 20; CO-03 dice 15) lo decide Yesid.
    """
    base = getattr(glosa, "fecha_recepcion", None) or getattr(
        glosa, "fecha_radicacion_factura", None
    )
    return dias_restantes_hoy(base, hoy)


# Desde dónde contó el motor el plazo de una glosa (P-95).
CONTADO_DESDE_LA_RECEPCION = "recepcion"
CONTADO_DESDE_LA_RADICACION = "radicacion"
CONTADO_CON_LO_GUARDADO = "guardado"


def desde_donde_se_conto(glosa: Any) -> str:
    """De qué fecha salió el plazo de `dias_restantes_de` (P-95).

    - «recepcion»: la regla, desde que el hospital recibió la glosa (CO-03).
    - «radicacion»: la glosa no tiene fecha de recepción y se contó desde la
      radicación de la factura. Es del lado prudente: puede salir CRÍTICA antes de
      tiempo, nunca tarde.
    - «guardado»: no tiene ninguna de las dos, y manda el plazo guardado.

    Yesid, 09-12-2026 (G-73): «R: de acuerdo con las 54». P-95 se queda así
    (contando desde la radicación), con el rótulo «sin fecha de recepción» en
    Vencimientos. Esta función es la que le dice a la pantalla cuándo ponerlo; mira
    las mismas dos fechas, en el mismo orden, que `dias_restantes_de`.
    """
    if getattr(glosa, "fecha_recepcion", None):
        return CONTADO_DESDE_LA_RECEPCION
    if getattr(glosa, "fecha_radicacion_factura", None):
        return CONTADO_DESDE_LA_RADICACION
    return CONTADO_CON_LO_GUARDADO


def dias_vivos(glosa: Any, hoy: Optional[date] = None) -> Optional[int]:
    """El plazo vivo, y el valor guardado solo si la glosa no tiene fechas.

    Es la misma regla de Vencimientos (motor_vencimientos.evaluar). 24-10-2026,
    inventario con evidencia: «Mis glosas» y el aviso rojo de «vencen en 24 h»
    leían la columna guardada, que se escribe al importar y queda congelada.
    La misma glosa salía tranquila en la bandeja y CRÍTICA en Vencimientos, y
    el aviso rojo no la incluía. Cuántos días tiene el plazo no lo decide esto
    (P-95).
    """
    try:
        dias = dias_restantes_de(glosa, hoy)
    except Exception:  # noqa: BLE001 — sin cálculo vivo, manda el respaldo
        dias = None
    if dias is None:
        dias = getattr(glosa, "dias_restantes", None)
    return dias


def dias_para_mostrar(glosa: Any, hoy: Optional[date] = None) -> Optional[int]:
    """Los días que se le dicen a una persona de UNA glosa, o que escogen un aviso.

    - La glosa sigue en juego (`motor_vencimientos.esta_en_juego`): el plazo vivo
      (`dias_vivos`), el mismo número de la Bandeja y de Vencimientos.
    - Ya no compite contra el reloj (levantada, aceptada, radicada en la entidad…): el
      número guardado, como antes. A una glosa cerrada no se le pone a correr un plazo.

    03-12-2026. La misma factura de POSITIVA (HUS0000573099) decía «2 DÍAS» en la
    Bandeja y «Vence en 10 días» en el asistente de «Analizar». El asistente leía la
    columna guardada, y lo que guarda «Analizar» en ella no es el plazo del hospital:
    es lo que le quedaba a la ENTIDAD de sus 20 días cuando glosó
    (`glosa_service`: `max(0, 20 - dias)`). La importación guarda otra cosa (los días
    hasta el VENCE del libro, el día en que se importó). Ninguna de las dos se vuelve a
    contar. Lo que una persona lee, y lo que decide a quién se le avisa, sale de aquí.
    """
    from app.services.motor_vencimientos import esta_en_juego

    if not esta_en_juego(glosa):
        return getattr(glosa, "dias_restantes", None)
    return dias_vivos(glosa, hoy)


def dias_si_corre(glosa: Any, hoy: Optional[date] = None) -> Optional[int]:
    """Los días de hoy de una glosa que sigue en juego; None si ya no corre o no tiene plazo.

    Para CONTAR o escoger (vencidas, críticas, el orden del trabajo): la glosa que ya no
    compite contra el reloj (`motor_vencimientos.esta_en_juego`) no cuenta, tenga guardado
    el número que tenga. Para decirle un número a la persona está `dias_para_mostrar`.

    03-12-2026. «Mi día» de la página de siempre (las críticas, la lista de chequeo, las
    sugerencias de orden) contaba con el número guardado: una glosa ya radicada en la
    entidad salía «vencida», y una vencida de verdad, guardada con «10», no salía.
    """
    from app.services.motor_vencimientos import esta_en_juego

    if not esta_en_juego(glosa):
        return None
    return dias_vivos(glosa, hoy)


def dias_de_la_entidad(glosa: Any) -> Optional[int]:
    """Los días hábiles que tardó la ENTIDAD en glosar, o None si no se sabe.

    Es la otra cuenta, la de la extemporaneidad: los 20 días hábiles que tiene la entidad
    para glosar desde que se radicó la factura (más de 20, glosó fuera de término). No es
    el plazo del hospital para contestar, que es lo demás de este módulo.

    De dónde sale, en este orden:
    1. lo que anotó la recepción al importar el libro (`dias_radicacion_dgh`);
    2. las dos fechas de la glosa: la radicación de la factura que mide su plazo
       (`glosa_ratificada.radicacion_para_el_plazo`; la de una glosa que pasó por la hoja
       de ratificadas se conserva, pero no cuenta: MC-24) y el día en que llegó la glosa
       (el documento del DGH y, sin él, la recepción). Es la cuenta de «Analizar».
    3. Sin nada de eso, None: no se inventa un número.

    03-12-2026. «Validar» (antes de radicar) sacaba estos días de la columna guardada
    `dias_restantes` (20 menos ese número, o 25 si estaba en cero). Con una glosa importada
    esa columna trae otra cosa (los días hasta el VENCE del libro), y con una analizada
    justo el día 20 queda en cero: en los dos casos avisaba «extemporánea» de una glosa que
    llegó a tiempo.
    """
    try:
        anotados = int(getattr(glosa, "dias_radicacion_dgh", None) or 0)
    except (TypeError, ValueError):
        anotados = 0
    if anotados > 0:
        return anotados
    from app.services.glosa_ratificada import radicacion_para_el_plazo

    llego = getattr(glosa, "fecha_documento_dgh", None) or getattr(glosa, "fecha_recepcion", None)
    return dias_habiles_entre(radicacion_para_el_plazo(glosa), llego)


def es_critica(dias: Optional[int], umbral: Optional[int] = None) -> bool:
    """¿Va en rojo? A `umbral` días hábiles o menos del vencimiento."""
    if dias is None:
        return False
    return dias <= (umbral if umbral is not None else umbral_critico())
