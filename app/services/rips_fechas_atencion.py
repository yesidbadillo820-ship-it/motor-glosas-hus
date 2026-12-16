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
    # De qué servidor se leyó el RIPS (04-12-2026): "" es el expediente de
    # radicación, que es donde se buscó siempre; `DE_FACTURACION_ELECTRONICA`,
    # el servidor de facturación electrónica. Lo dice la nota de «Revisado».
    origen: str = ""
    # El RIPS trae una atención de urgencias, y cuándo empezó (16-12-2026,
    # HUS0000585496). `tipo_atencion` dice HOSPITALIZACION aunque el paciente haya
    # entrado por urgencias: la hospitalización manda para la fecha de ingreso. Con
    # esto, el escrito de la prestación «no contratada» se apoya en un dato del RIPS
    # y no en una suposición (`sin_contrato_por_urgencias`).
    urgencias: bool = False
    inicio_urgencias: Optional[datetime] = None
    # (código del servicio, número de autorización tal como viene; "" si no trae) de
    # cada consulta, procedimiento, medicamento y otro servicio del RIPS, sin repetir
    # (16-12-2026, HUS0000585496). Las SO21 objetan ese número: el motor lo busca en
    # los PDF radicados de la factura (`autorizacion_del_rips`).
    autorizaciones: tuple[tuple[str, str], ...] = ()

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


#: El RIPS se leyó del servidor de facturación electrónica (`FechasAtencion.origen`).
DE_FACTURACION_ELECTRONICA = "facturacion_electronica"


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

    urgencias = _las_urgencias(rips)
    return FechasAtencion(
        factura=payload.factura or "",
        fecha_ingreso=atencion.fecha_ingreso,
        fecha_egreso=atencion.fecha_egreso,
        tipo_atencion=atencion.tipo or "",
        archivo=archivo,
        problema=("el RIPS no trae " + " ni ".join(faltantes)) if faltantes else "",
        egreso_deducido=deducido,
        primera_fecha=_la_primera_fecha(rips),
        urgencias=bool(urgencias),
        inicio_urgencias=min((u for u in urgencias if u is not None), default=None),
        autorizaciones=_las_autorizaciones(datos),
    )


# El campo del código en cada servicio del RIPS que lleva número de autorización.
_CODIGO_DE_CADA_SERVICIO = (
    ("consultas", "codConsulta"),
    ("procedimientos", "codProcedimiento"),
    ("medicamentos", "codTecnologiaSalud"),
    ("otrosServicios", "codTecnologiaSalud"),
)


def _las_autorizaciones(datos: dict) -> tuple[tuple[str, str], ...]:
    """(código, número de autorización tal como viene; "" si no trae) de cada servicio.

    Se lee del JSON tal cual, no del modelo del motor: los medicamentos y los otros
    servicios del modelo no guardan el número. Un servicio sin código no cuenta."""
    vistos: list[tuple[str, str]] = []
    for usuario in datos.get("usuarios") or []:
        servicios = usuario.get("servicios") if isinstance(usuario, dict) else None
        if not isinstance(servicios, dict):
            continue
        for lista, campo in _CODIGO_DE_CADA_SERVICIO:
            for s in servicios.get(lista) or []:
                if not isinstance(s, dict):
                    continue
                codigo = str(s.get(campo) or "").strip()
                numero = s.get("numAutorizacion")
                par = (codigo, "" if numero is None else str(numero).strip())
                if codigo and par not in vistos:
                    vistos.append(par)
    return tuple(vistos)


def _las_urgencias(rips) -> list[Optional[datetime]]:
    """Las atenciones de urgencias del RIPS, con su fecha de inicio (o None)."""
    inicios: list[Optional[datetime]] = []
    for usuario in getattr(rips, "usuarios", None) or []:
        servicios = getattr(usuario, "servicios", None)
        for u in getattr(servicios, "urgencias", None) or []:
            valor = getattr(u, "fechaInicioAtencion", None)
            inicios.append(valor if isinstance(valor, datetime) else None)
    return inicios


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

#
# 04-12-2026 — EL RIPS TAMBIÉN SE BUSCA EN EL SERVIDOR DE FACTURACIÓN ELECTRÓNICA.
# Yesid lo dijo el 03-11-2026 (G-10 de docs/DECISIONES_DEL_AUDITOR.md): «serian
# que escaneara los rips de esta ruta», la de \\172.16.32.83\factura_electronica_net22,
# y la de radicación «si nos sirve para saber el soporte que se radico». La ficha
# de la Bandeja ya lo leía de allá (`bandeja_glosas.documento_del_paciente`); el
# análisis de la glosa seguía buscándolo solo en el expediente de radicación.
# El 01-12-2026, a 154 de 239 análisis les faltó la fecha del servicio: el
# escrito afirmó el contrato, el motor le pidió a la IA escribir otra vez
# (MG-12) y «⚡ Analizar todos» no alcanzó a terminar (P-309).
#
# El orden: primero el expediente de radicación, como siempre, probando cada
# RIPS que tenga y no solo el primero. Si ninguno da la fecha, el servidor de
# facturación electrónica, yendo directo a la carpeta de la factura en los
# meses que dicen las fechas del formulario. Cada servidor tiene su tope y su
# corte: que uno no responda no deja sin fecha a las facturas del otro.

ESPERA_MAXIMA_S = 3.0
VIGENCIA_S = 120.0
_recientes: dict[str, tuple[float, Optional[FechasAtencion]]] = {}
_sin_respuesta_desde: list[float] = []  # cuándo dejó de responder el share
_fe_sin_respuesta_desde: list[float] = []  # y el servidor de facturación electrónica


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


def _con_tope(buscar, que: str) -> Optional[FechasAtencion]:
    """Lo que devuelva `buscar`, o None si el servidor no respondió a tiempo."""
    leido: list[FechasAtencion] = []

    def _en_el_hilo() -> None:
        try:
            leido.append(buscar())
        except Exception as e:  # noqa: BLE001 - lo que falle queda sin fecha, sin caída
            leido.append(FechasAtencion(archivo=que, problema=f"no se pudo leer: {e}"))

    # Hilo «daemon»: si el share no contesta nunca, no impide cerrar el motor.
    hilo = threading.Thread(target=_en_el_hilo, name="rips-fecha", daemon=True)
    hilo.start()
    hilo.join(ESPERA_MAXIMA_S)
    return leido[0] if leido else None


def _leer_con_tope(ruta: str) -> Optional[FechasAtencion]:
    """Lo leído, o None si el share no respondió a tiempo."""
    return _con_tope(lambda: _leer(ruta), Path(ruta).name)


def _el_que_da_la_fecha(rutas: list[str], factura: str) -> FechasAtencion:
    """De los RIPS de la factura, el primero que da la fecha de ingreso. Si ninguno
    la da, lo que dijo el primero.

    04-12-2026. Se abría solo el primero. El índice toma por RIPS cualquier
    `.json` de la carpeta que no sea el CUV: si el primero por nombre no era
    el RIPS, la factura quedaba sin fecha con el RIPS al lado."""
    primero: Optional[FechasAtencion] = None
    for ruta in rutas:
        fechas = _de_esta_factura(_leer(ruta), factura)
        if fechas.fecha_ingreso is not None:
            return fechas
        primero = primero or fechas
    return primero or FechasAtencion()


def _en_facturacion_electronica(factura: str, periodos: list[str]) -> FechasAtencion:
    """El RIPS de la factura en el servidor de facturación electrónica. Si no
    está, o no se puede llegar, unas fechas vacías con el motivo y sin archivo."""
    from dataclasses import replace

    from app.services.rips_localizador import localizar_en

    try:
        ubicado = localizar_en(factura, periodos)
    except Exception as e:  # noqa: BLE001 - la red: por ahí no hay fecha, y se dice
        logger.warning(
            "No se pudo buscar el RIPS de %s en el servidor de facturación electrónica: %s",
            factura,
            e,
        )
        return FechasAtencion(problema=f"no se pudo buscar: {e}")
    if not ubicado.encontrado:
        return FechasAtencion(problema=ubicado.problema)
    return replace(
        _de_esta_factura(_leer(str(ubicado.ruta)), factura), origen=DE_FACTURACION_ELECTRONICA
    )


def fechas_del_expediente(
    factura: str, periodos: Optional[list[str]] = None
) -> Optional[FechasAtencion]:
    """Las fechas del RIPS de la factura, o None.

    Primero el RIPS que obra en el expediente de radicación. Usa el índice de
    soportes que ya arma la lista del expediente, sin reconstruirlo: si está
    frío, por ahí no hay fecha. Si el expediente no da la fecha y llegan
    `periodos` (los meses donde buscar: `rips_localizador.periodos_donde_buscar`),
    el RIPS del servidor de facturación electrónica (G-10, Yesid, 03-11-2026).

    Espera a cada servidor a lo sumo ESPERA_MAXIMA_S y recuerda lo leído
    VIGENCIA_S por factura. No lanza excepciones.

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
    con_indice = True
    try:
        from app.services.soportes_autodiscovery_service import get_indexer

        soportes = get_indexer().lookup(factura, auto_rebuild=False) or []
    except Exception as e:  # noqa: BLE001 - sin índice no hay fecha por ahí, y se sigue
        logger.debug("Sin índice de soportes para el RIPS de %s: %s", factura, e)
        soportes, con_indice = [], False
    rutas = [str(s["ruta"]) for s in soportes if s.get("tipo") == "rips" and s.get("ruta")]
    fechas = None
    guardar = con_indice
    if rutas:
        if _sin_respuesta_desde and ahora - _sin_respuesta_desde[-1] < VIGENCIA_S:
            guardar = False  # el share acaba de no responder: no se espera otra vez
        else:
            fechas = _con_tope(lambda: _el_que_da_la_fecha(rutas, factura), Path(rutas[0]).name)
            if fechas is None:
                logger.warning("El RIPS no respondió en %s s: %s", ESPERA_MAXIMA_S, rutas[0])
                _sin_respuesta_desde[:] = [ahora]
                guardar = False
    if (fechas is None or fechas.fecha_ingreso is None) and periodos:
        de_alla, respondio = _de_facturacion_electronica(factura, list(periodos), ahora)
        if de_alla is not None and (de_alla.fecha_ingreso is not None or fechas is None):
            fechas = de_alla
            # Con la fecha en la mano se recuerda, aunque el otro servidor no haya
            # contestado: es la del RIPS de la factura.
            guardar = guardar or de_alla.fecha_ingreso is not None
        elif not respondio:
            # Ese servidor no contestó: cuando vuelva, se le pregunta otra vez.
            guardar = False
    if not guardar:
        return fechas
    if len(_recientes) > 500:
        _recientes.clear()
    _recientes[factura] = (ahora, fechas)
    return fechas


def _de_facturacion_electronica(
    factura: str, periodos: list[str], ahora: float
) -> tuple[Optional[FechasAtencion], bool]:
    """(el RIPS del servidor de facturación electrónica, si el servidor respondió).

    El primero va en None cuando allá no hay un RIPS de esa factura. Sin el
    servidor configurado no se pregunta, y cuenta como respondido."""
    try:
        from app.services.rips_localizador import raiz_facturacion_electronica

        if not raiz_facturacion_electronica():
            return None, True
    except Exception as e:  # noqa: BLE001 - sin saber dónde está, por ahí no hay fecha
        logger.debug("Sin el servidor de facturación electrónica para %s: %s", factura, e)
        return None, True
    if _fe_sin_respuesta_desde and ahora - _fe_sin_respuesta_desde[-1] < VIGENCIA_S:
        return None, False  # acaba de no responder: no se espera otra vez
    # Sin nombre de archivo: si algo falla ahí dentro, no hay RIPS que mostrar.
    fechas = _con_tope(lambda: _en_facturacion_electronica(factura, periodos), "")
    if fechas is None:
        logger.warning(
            "El servidor de facturación electrónica no respondió en %s s: %s",
            ESPERA_MAXIMA_S,
            factura,
        )
        _fe_sin_respuesta_desde[:] = [ahora]
        return None, False
    # Sin archivo: allá no hay un RIPS de esa factura (o no se pudo llegar).
    return (fechas if fechas.archivo else None), True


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
    _fe_sin_respuesta_desde.clear()
    _fechas_en_memoria.cache_clear()
