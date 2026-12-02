"""Las fechas de ingreso y egreso que dice el RIPS de una factura.

POR QUÉ EXISTE (08-09-2026, pedido de Yesid). Para saber si una cuenta del
ADRES se está pasando del plazo hay que partir de la **fecha de egreso**, y
la fecha de egreso está en el RIPS, no en la carátula de la factura ni en el
oficio. Este módulo abre el archivo `Rips_HUSxxxx.json` del servidor de
facturación electrónica y saca esas dos fechas.

NO SE REESCRIBE EL LECTOR DE RIPS. El motor ya tiene uno completo y probado
(`preauditoria_rips.py`), hecho contra la Resolución 2275 de 2023 y
verificado con archivos reales del HIS. Este módulo solo lo usa: abre el
archivo, se lo entrega y toma del resultado la atención. Así, el día que el
Ministerio cambie un campo, se arregla en un solo lugar.

De dónde salen las dos fechas (esa cascada es la del lector, no de aquí):

  · si hay HOSPITALIZACIÓN, del primer episodio: `fechaInicioAtencion` y
    `fechaEgreso`;
  · si no, de URGENCIAS, igual;
  · si no (cuenta ambulatoria), del recorrido de consultas y
    procedimientos: la primera fecha es el ingreso y la última el egreso.

LO QUE ESTE MÓDULO NO HACE: no adivina. Si el archivo no existe, no se puede
leer, no es un RIPS o no trae fechas, devuelve el motivo y ya. Una fecha de
egreso inventada mandaría a devolver una cuenta que estaba bien, o dejaría
prescribir una que se podía cobrar.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass
from functools import lru_cache
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from app.core.logging_utils import logger

# Un RIPS de una cuenta hospitalaria grande pesa unos pocos MB. Cualquier
# cosa por encima de esto no es un RIPS de una factura: no se abre, para no
# tumbar el servidor leyendo un archivo equivocado.
MAX_BYTES_RIPS = 60 * 1024 * 1024


@dataclass(frozen=True)
class FechasAtencion:
    """Lo que el RIPS dice de la atención. `problema` explica los vacíos."""

    factura: str = ""
    fecha_ingreso: Optional[datetime] = None
    fecha_egreso: Optional[datetime] = None
    tipo_atencion: str = ""  # HOSPITALIZACION | URGENCIAS | AMBULATORIO
    archivo: str = ""
    problema: str = ""
    # El RIPS NO trajo fecha de salida y se dedujo de la última atención.
    # Pasa en las cuentas ambulatorias: si la factura son 20 sesiones y el
    # RIPS trae una sola línea, la «última atención» es la PRIMERA sesión, y
    # el egreso deducido se queda corto. Caso HUS559324 (08-09-2026): el RIPS
    # decía 13/02/2025 y el egreso real, según la factura, fue el 14/03/2025.
    egreso_deducido: bool = False
    # La fecha más temprana de TODA la atención —urgencias, hospitalización,
    # consultas, procedimientos, medicamentos y otros servicios— (05-10-2026).
    # `fecha_ingreso` es la de la primera hospitalización: si el paciente entró
    # por urgencias el 30-12-2025 y se hospitalizó el 02-01-2026, esa dice 2026
    # y la atención empezó en 2025. Para saber el año de la tarifa SOAT vale
    # esta (lo mostró la revisión de la cuenta SOAT).
    primera_fecha: Optional[datetime] = None

    @property
    def completas(self) -> bool:
        return self.fecha_ingreso is not None and self.fecha_egreso is not None

    def a_dict(self) -> dict[str, Any]:
        return {
            "factura": self.factura,
            "fecha_ingreso": self.fecha_ingreso.isoformat() if self.fecha_ingreso else None,
            "fecha_egreso": self.fecha_egreso.isoformat() if self.fecha_egreso else None,
            "tipo_atencion": self.tipo_atencion,
            "archivo": self.archivo,
            "problema": self.problema,
            "completas": self.completas,
            "egreso_deducido": self.egreso_deducido,
        }


def cargar_json(ruta: str | Path) -> tuple[Optional[dict], str]:
    """Abre el archivo y devuelve (contenido, problema).

    Tolera el BOM que dejan algunos exportadores de Windows y los archivos
    guardados en la codificación vieja del HIS. Nunca lanza excepción: el
    servidor de soportes se cae o se desconecta, y una pre-auditoría no se
    puede quedar trabada por eso.
    """
    p = Path(ruta)
    try:
        if not p.is_file():
            return None, f"no se encontró el archivo: {p}"
        tamano = p.stat().st_size
        if tamano == 0:
            return None, f"el archivo está vacío: {p.name}"
        if tamano > MAX_BYTES_RIPS:
            return None, f"el archivo pesa {tamano // (1024 * 1024)} MB: no se abrió ({p.name})"
        crudo = p.read_bytes()
    except OSError as e:  # share caído, permisos, ruta larga de Windows
        return None, f"no se pudo leer {p.name}: {e}"

    for codificacion in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            datos = json.loads(crudo.decode(codificacion))
        except (
            UnicodeDecodeError,
            json.JSONDecodeError,
        ):  # adorno: se prueba la codificación siguiente; si ninguna sirve, abajo se dice
            continue
        if not isinstance(datos, dict):
            return None, f"{p.name} no tiene la forma de un RIPS (no es un objeto JSON)"
        return datos, ""
    return None, f"{p.name} no se pudo interpretar como JSON"


def fechas_de_datos(datos: dict, archivo: str = "") -> FechasAtencion:
    """Saca las fechas de un RIPS ya cargado, usando el lector del motor."""
    from app.services.preauditoria_rips import RipsFactura, es_rips, traducir

    if not es_rips(datos):
        return FechasAtencion(
            archivo=archivo,
            problema="el archivo no es un RIPS (no trae el arreglo `usuarios`)",
        )
    try:
        rips = RipsFactura.model_validate(datos)
        payload, _omisiones = traducir(rips)
    except Exception as e:  # pydantic: estructura que no cumple la norma
        logger.warning("RIPS ilegible (%s): %s", archivo or "sin nombre", e)
        return FechasAtencion(
            archivo=archivo,
            problema=f"el RIPS no cumple la estructura de la Resolución 2275: {str(e)[:200]}",
        )

    atencion = payload.atencion
    faltantes = []
    if atencion.fecha_ingreso is None:
        faltantes.append("fecha de ingreso")
    if atencion.fecha_egreso is None:
        faltantes.append("fecha de egreso")

    # En las cuentas ambulatorias el lector no encuentra una fecha de salida:
    # toma la última fecha de atención que haya. Eso es una deducción, no un
    # dato, y quien lo use tiene que saberlo.
    deducido = bool(atencion.fecha_egreso) and (atencion.tipo or "") == "AMBULATORIO"

    return FechasAtencion(
        factura=payload.factura or "",
        fecha_ingreso=atencion.fecha_ingreso,
        fecha_egreso=atencion.fecha_egreso,
        tipo_atencion=atencion.tipo or "",
        archivo=archivo,
        problema=("el RIPS no trae " + " ni ".join(faltantes)) if faltantes else "",
        egreso_deducido=deducido,
        primera_fecha=_la_primera_fecha(rips),
    )


# Las fechas de comienzo de cada servicio del RIPS. No entra `fechaNacimiento`
# del usuario: es la del paciente, no la de la atención.
_FECHAS_DE_COMIENZO = (
    ("consultas", "fechaInicioAtencion"),
    ("procedimientos", "fechaInicioAtencion"),
    ("urgencias", "fechaInicioAtencion"),
    ("hospitalizacion", "fechaInicioAtencion"),
    ("medicamentos", "fechaDispensAdmon"),
    ("otrosServicios", "fechaSuministroTecnologia"),
)


def _la_primera_fecha(rips) -> Optional[datetime]:
    """La fecha más temprana de todos los servicios del RIPS, o None."""
    fechas: list[datetime] = []
    for usuario in getattr(rips, "usuarios", None) or []:
        servicios = getattr(usuario, "servicios", None)
        for lista, campo in _FECHAS_DE_COMIENZO:
            for s in getattr(servicios, lista, None) or []:
                valor = getattr(s, campo, None)
                if isinstance(valor, datetime):
                    fechas.append(valor)
    return min(fechas) if fechas else None


def fechas_de_archivo(ruta: str | Path) -> FechasAtencion:
    """Abre el RIPS del disco y saca las fechas. No lanza excepciones."""
    p = Path(ruta)
    datos, problema = cargar_json(p)
    if datos is None:
        return FechasAtencion(archivo=p.name, problema=problema)
    return fechas_de_datos(datos, archivo=p.name)


# ── La fecha del servicio para el escrito de las glosas ────────────────────
# 25-09-2026 (AU0602 de la HUS0000538275, GL-4646). El escrito tomaba la fecha
# del servicio del formulario (radicación o recepción). Sin ella no sabía qué
# contrato regía, y la ficha del contrato le decía a la IA «VERIFICAR LA FECHA
# DEL SERVICIO ANTES DE RADICAR»: la IA lo pasó al escrito como una duda del
# hospital frente a la entidad. El RIPS del expediente trae la fecha de la
# atención.
#
# El RIPS vive en el share de soportes (\\Prime\radicacion_2026) y se lee en
# medio del análisis. Sin tope, un share colgado congelaría el motor entero
# mientras Windows se rinde, que es la lección del índice del 11-09-2026. Por
# eso se lee en un hilo aparte con tope. Lo leído se recuerda unos minutos por
# factura. Y si el share no respondió, no se le vuelve a preguntar durante ese
# mismo rato por ninguna factura: sin ese corte, cada factura nueva volvía a
# esperar el tope entero (la revisión midió 9 s con tres facturas).

ESPERA_MAXIMA_S = 3.0
VIGENCIA_S = 120.0
_recientes: dict[str, tuple[float, Optional[FechasAtencion]]] = {}
_sin_respuesta_desde: list[float] = []  # cuándo dejó de responder el share


@lru_cache(maxsize=64)
def _fechas_en_memoria(ruta: str, _mtime: float, _tamano: int) -> FechasAtencion:
    # La llave lleva la fecha y el tamaño del archivo: si facturación lo
    # cambia, se vuelve a leer.
    return fechas_de_archivo(ruta)


def _leer(ruta: str) -> FechasAtencion:
    try:
        st = Path(ruta).stat()
    except OSError as e:  # share caído, permisos
        return FechasAtencion(archivo=Path(ruta).name, problema=f"no se pudo abrir: {e}")
    return _fechas_en_memoria(ruta, st.st_mtime, st.st_size)


def _leer_con_tope(ruta: str) -> Optional[FechasAtencion]:
    """Lo leído, o None si el share no respondió a tiempo."""
    leido: list[FechasAtencion] = []

    def _en_el_hilo() -> None:
        try:
            leido.append(_leer(ruta))
        except Exception as e:  # noqa: BLE001 - lo que falle queda sin fecha, sin caída
            leido.append(FechasAtencion(archivo=Path(ruta).name, problema=f"no se pudo leer: {e}"))

    # Hilo «daemon»: si el share no contesta nunca, no impide cerrar el motor.
    hilo = threading.Thread(target=_en_el_hilo, name="rips-fecha", daemon=True)
    hilo.start()
    hilo.join(ESPERA_MAXIMA_S)
    return leido[0] if leido else None


def fechas_del_expediente(factura: str) -> Optional[FechasAtencion]:
    """Las fechas del RIPS que obra en el expediente de la factura, o None.

    Usa el índice de soportes que ya arma la lista del expediente, sin
    reconstruirlo: si está frío, no hay fecha y todo sigue como antes. Espera
    el archivo a lo sumo ESPERA_MAXIMA_S y recuerda lo leído VIGENCIA_S por
    factura. No lanza excepciones.

    14-10-2026: en el análisis de una glosa ya no llega frío. `GlosaService.
    analizar` lo calienta antes (`indice_caliente_sin_congelar`), así que un
    RIPS radicado después del último recorrido del servidor ahora sí da la
    fecha del servicio —con la que se escogen el contrato, la tarifa y la
    vigencia de las normas—, igual que ya lo veían los soportes del escrito.
    Antes, con el índice frío, esta consulta leía el índice viejo y no la daba.
    """
    if not factura:
        return None
    ahora = time.monotonic()
    guardado = _recientes.get(factura)
    if guardado is not None and ahora - guardado[0] < VIGENCIA_S:
        return guardado[1]
    try:
        from app.services.soportes_autodiscovery_service import get_indexer

        soportes = get_indexer().lookup(factura, auto_rebuild=False) or []
    except Exception as e:  # noqa: BLE001 - sin índice no hay fecha, y se sigue
        logger.debug("Sin índice de soportes para el RIPS de %s: %s", factura, e)
        return None
    ruta = next(
        (str(s["ruta"]) for s in soportes if s.get("tipo") == "rips" and s.get("ruta")),
        None,
    )
    fechas = None
    if ruta:
        if _sin_respuesta_desde and ahora - _sin_respuesta_desde[-1] < VIGENCIA_S:
            return None  # el share acaba de no responder: no se espera otra vez
        fechas = _leer_con_tope(ruta)
        if fechas is None:
            logger.warning("El RIPS no respondió en %s s: %s", ESPERA_MAXIMA_S, ruta)
            _sin_respuesta_desde[:] = [ahora]
            return None
        fechas = _de_esta_factura(fechas, factura)
    if len(_recientes) > 500:
        _recientes.clear()
    _recientes[factura] = (ahora, fechas)
    return fechas


def _de_esta_factura(fechas: FechasAtencion, factura: str) -> FechasAtencion:
    """Un RIPS que dice ser de otra factura no da fecha. Guarda barata: el
    índice empareja por el nombre del archivo, y el RIPS trae su número."""
    from app.services.soportes_autodiscovery_service import normalizar_factura

    suya, pedida = normalizar_factura(fechas.factura), normalizar_factura(factura)
    if suya and pedida and suya != pedida:
        return FechasAtencion(
            factura=fechas.factura,
            archivo=fechas.archivo,
            problema=f"el RIPS es de la factura {fechas.factura}, no de la {factura}",
        )
    return fechas


def _olvidar_lo_leido() -> None:
    """Para las pruebas: que la próxima consulta vuelva al índice y al archivo."""
    _recientes.clear()
    _sin_respuesta_desde.clear()
    _fechas_en_memoria.cache_clear()
