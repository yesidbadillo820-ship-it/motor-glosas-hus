"""
RecepcionService
================

Procesa el archivo Excel enviado por el equipo de recepción de glosas.

Columnas esperadas (en cualquier orden, por nombre de encabezado):
    GESTOR
    FECHA DE ENTREGA
    FECHA RADICACION          (cuando se radicó la factura a la EPS)
    FECHA DOCUMENTO DGH       (cuando la EPS emitió la glosa)
    FECHA RECEPCION           (cuando HUS recibió la glosa)
    ENTIDAD                   (nombre/código EPS)
    FACTURA
    CONSECUTIVO DGH           (identificador único de la glosa)
    VALOR GLOSA
    VENCE                     (fecha límite para responder)
    DEVOLUCION S/N
    DIAS RADICACION VS RECEPCION
    RADICADO                  (texto libre; si contiene "RATIFICADA", se aplica automáticamente el texto de respuesta para ratificadas)

Para cada fila:
- Si la glosa es RATIFICADA -> estado=RATIFICADA + dictamen con TEXTO_RATIFICADA.
- Si fue glosada extemporáneamente (>20 días hábiles entre radicación y DGH) ->
  estado=EXTEMPORANEA + dictamen con el texto estándar.
- Se calcula el semáforo por días hábiles restantes hasta VENCE.
- Upsert por CONSECUTIVO DGH (o por factura si no viene consecutivo).
"""

from __future__ import annotations

import re
from datetime import datetime, date, timedelta
from io import BytesIO
from typing import Any, Optional

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.core.logging_utils import logger
from app.models.db import GlosaRecord, ConceptoGlosaRecord
from app.services.glosa_service import (
    DIAS_HABILES_LIMITE_EXTEMPORANEA,
    TEXTO_RATIFICADA,
    es_aseguradora_o_arl,
    generar_texto_extemporanea,
)
from app.services.vencimiento_dinamico import dias_restantes_hoy
from app.services.tramos import _NO_EXISTE


# ─── El semáforo: la regla única de vencimiento (10-11-2026) ─────────────────
# NEGRO = vencida, ROJO = crítica, AMARILLO = alta o preventiva, VERDE = a
# tiempo. Son los niveles de Vencimientos (`motor_vencimientos.clasificar`),
# contados con los 15 días hábiles desde la recepción (PN-24). Ver `_semaforo`.


# ─── Mapeo de columnas del Excel -> campo interno ────────────────────────────
# Soporta dos hojas de cabecera:
#   • INICIAL:    GESTOR | FECHA DE ENTREGA | FECHA RADICACION | FECHA DOCUMENTO
#                  DGH | FECHA RECEPCION | ENTIDAD | FACTURA | ...
#   • RATIFICADA: RESPONSABLE | FECHA ENTREGA | FECHA DE DOCUMENTO (DGH) |
#                  FECHA NOTIFICACION OBJECION | EMPRESA | NUMERO DE FACTURA |
#                  FECHA VENCIMIENTO | OBSERVACION RECEPCION | ...
COLUMN_ALIASES: dict[str, list[str]] = {
    "gestor": ["gestor", "responsable"],
    "fecha_entrega": ["fecha de entrega", "fecha entrega"],
    "fecha_radicacion": ["fecha radicacion", "fecha de radicacion"],
    "fecha_documento_dgh": [
        "fecha documento dgh",
        "fecha dgh",
        "fecha de documento (dgh)",
        "fecha de documento dgh",
        "fecha documento (dgh)",
    ],
    "fecha_recepcion": [
        "fecha recepcion",
        "fecha de recepcion",
        "fecha notificacion objecion",
        "fecha de notificacion objecion",
    ],
    "entidad": ["entidad", "eps", "empresa"],
    "factura": ["factura", "numero de factura", "numero factura"],
    "consecutivo_dgh": ["consecutivo dgh", "consecutivo"],
    "valor_glosa": ["valor glosa", "valor"],
    "vence": ["vence", "fecha vence", "fecha vencimiento", "fecha de vencimiento"],
    "devolucion": ["devolucion s/n", "devolucion", "devolucion s", "s/n"],
    "dias_rad_rec": ["dias radicacion vs recepcion", "dias radicacion recepcion"],
    "radicado": ["radicado"],
    "referencia": ["referencia"],
    "observacion_tecnico": [
        "observacion tecnico",
        "observacion",
        "obs tecnico",
        "observacion recepcion",
        "observacion de recepcion",
    ],
    "tecnico_recepcion": [
        "tecnico que recepciono",
        "tecnico recepcion",
        "tecnico recepciono",
        "tecnico que recepciona",
    ],
    "tipo_glosa": ["tipo glosa", "tipo de glosa"],
    "profesional_medico": [
        "profesional(medico)",
        "profesional (medico)",
        "profesional medico",
        "profesional",
        "medico auditor",
    ],
}

# ─── La hoja DEVOLUCIONES del libro de Cartera (PN-45, 18-11-2026) ───────────
# Yesid, al preguntarle si estaba bien contestar como glosa lo marcado como
# devolución: «tiene que identificar las devoluciones y las glosas por eso el
# excel biene con sus hojas donde detalla las ratificadas las glosas y las
# devoluciones».
#
# En el libro del 17-11-2026 la hoja DEVOLUCIONES trae 26 facturas, las mismas
# 26 de la hoja D (`Factura_Devuelta`, causales DE1601 y DE5601). La
# importación las leía como hoja de glosas: no reconocía su fecha («FECHA
# NOTIFICACION DEVOLUCION»), sacaba 26 avisos «fechas VENCE/RECEPCION
# inválidas» y dejaba los 26 conceptos de la hoja D como «huérfanos». Y si la
# factura ya tenía una glosa guardada, el concepto DE se le colgaba a esa glosa.
#
# Una devolución no es una glosa: no entra a la bandeja ni se contesta como
# glosa. Aquí se reconoce, se cuenta y se dice, con su causal.
DEVOLUCION_COLS: dict[str, list[str]] = {
    "gestor": ["responsable", "gestor"],
    "factura": ["numero de factura", "numero factura", "factura"],
    "consecutivo_dgh": ["consecutivo dgh", "consecutivo"],
    "entidad": ["empresa", "entidad", "eps"],
    "valor_factura": ["valor factura", "valor de la factura", "valor"],
    "fecha_notificacion": [
        "fecha notificacion devolucion",
        "fecha de notificacion devolucion",
        "fecha notificacion de devolucion",
    ],
    "vence": ["fecha de vencimiento", "fecha vencimiento", "vence"],
    "observaciones": ["observaciones", "observacion"],
}

#: La causal de una devolución en el DGH: «DE» y sus cifras (DE16, DE1601, DE5601).
_RE_CAUSAL_DEVOLUCION = re.compile(r"^DE\d{2,4}$")


def _solo_cifras_de_factura(factura) -> str:
    """Las cifras de la factura sin los ceros de la izquierda («HUS0000571114»
    y «571114» son la misma), para cruzar la hoja DEVOLUCIONES con la hoja D."""
    return re.sub(r"\D", "", str(factura or "")).lstrip("0")


def es_concepto_de_devolucion(estado_dgh: str, codigo: str) -> bool:
    """True si el renglón de una hoja de conceptos del DGH es de una
    DEVOLUCIÓN y no de una glosa: el DGH lo llama «Factura_Devuelta», o su
    código es una causal de devolución (DE1601…)."""
    estado = _normalizar(str(estado_dgh or "")).replace("_", " ")
    return "devuelt" in estado or bool(
        _RE_CAUSAL_DEVOLUCION.match(str(codigo or "").strip().upper())
    )


# ─── Columnas de las hojas DETALLE (I / R) del DGH ───────────────────────────
# El DGH exporta los conceptos por factura en hojas con nombres literales
# "I" (Glosa_Inicial) y "R" (Glosa_Ratificada). Estas columnas son las que
# usa el parser de conceptos (procesar_hoja_conceptos).
CONCEPTO_COLS: dict[str, list[str]] = {
    "estado_dgh": ["estadocxcobjecion"],
    "tipo_tramite": ["tipoobjeciontramite"],
    "factura": ["facturacartera.factura"],
    "consecutivo": ["consecutivo"],
    "valor_factura": ["facturacartera.valor"],
    "saldo_factura": ["facturacartera.saldo"],
    "fecha_documento": ["fechadocumento"],
    "fecha_objecion": ["fechaobjecion"],
    "eps_plan": ["facturacartera.planbeneficio.codigonombreplanbeneficios"],
    "eps_codigo_entidad": ["facturacartera.planbeneficio.contrato.entidad.codigoentidad"],
    "eps_nombre": ["facturacartera.planbeneficio.contrato.entidad.nombreentidad"],
    "tercero_nit": ["facturacartera.tercero.documento"],
    # Nombre comercial corto de la entidad (Tercero.NombreCompletoNA).
    # Ej: "DISPENSARIO MEDICO BUCARAMANGA" en vez del plan EPS completo.
    "tercero_nombre": [
        "facturacartera.tercero.nombrecompletona",
        "facturacartera.tercero.nombrecompletoan",
        "facturacartera.tercero.nombre",
    ],
    "concepto_codigo": ["listadoconceptos.conceptoobjecion.codigo"],
    "concepto_oid": ["listadoconceptos.oid"],
    "concepto_nombre": ["listadoconceptos.conceptoobjecion.nombre"],
    "cups_codigo": ["listadoconceptos.servicioproductofactura.codigo"],
    "cups_descripcion": ["listadoconceptos.servicioproductofactura.descripcion"],
    "concepto_valor": ["listadoconceptos.valorobjecion"],
    "centro_costo": ["listadoconceptos.servicioproductofactura.centrocosto.codigonombrecentro"],
    "concepto_observacion": ["listadoconceptos.observaciones"],
}


def _normalizar(texto: str) -> str:
    import unicodedata

    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", t).strip().lower()


def huella_del_concepto(codigo, cups, centro_costo, valor) -> tuple[str, str, str, int]:
    """Lo que identifica un concepto dentro de su glosa cuando el DGH no da su Oid.

    02-12-2026 (HUS0000577354 y HUS0000576726, FAMISANAR). La exportación del DGH
    de una sola factura (hoja «CRRPRECEPCIONOBJECION») trae los conceptos sin
    «ListadoConceptos.Oid», que es con lo que el motor sabía si un concepto ya
    estaba. Subir dos veces el mismo archivo dejaba cada concepto dos veces: 14
    conceptos y $ 139.400 en una glosa de 7 y $ 69.700.

    Sin el Oid, un concepto es su causal, su servicio, su centro de costo y su
    valor (al centavo). La observación no entra: el DGH la pega distinta de una
    exportación a otra (con o sin «_x000D_», o con la de los otros renglones).
    """
    try:
        centavos = int(round(float(valor or 0) * 100))
    except (TypeError, ValueError):
        centavos = 0
    return (
        _normalizar(str(codigo or "")).upper(),
        _normalizar(str(cups or "")).upper(),
        _normalizar(str(centro_costo or "")),
        centavos,
    )


# ─── Texto de glosa compilado desde los conceptos (hojas I/R) ────────────────
# La hoja INICIAL/RATIFICADA no trae el "por qué" de la glosa; ese texto vive
# en las hojas I/R (ListadoConceptos.Observaciones + ConceptoObjecion.Nombre).
# Compilamos esos conceptos en texto_glosa_original para que la IA del
# auto-responder LEA EL CONCEPTO REAL de la EPS (antes recibía el dictamen
# placeholder "Pendiente de análisis..." — bug reportado 2026-06-10).
MARCA_TEXTO_CONCEPTOS = "[CONCEPTOS GLOSADOS"
_MAX_TEXTO_CONCEPTOS = 30_000  # tope < GlosaInput.tabla_excel (50K)


def _fmt_cop(valor) -> str:
    try:
        return f"${int(round(float(valor or 0))):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "$0"


def _plan_de(
    *,
    codigo_glosa,
    tipo_glosa,
    dias_restantes,
    dias_radicacion,
    estado,
    valor,
    profesional_medico,
) -> dict:
    """El plan de trabajo de una glosa, en forma de diccionario simple.

    Se devuelve como dict —no como objeto— porque este resumen viaja al correo
    y a la pantalla tal cual, sin pasar por la base de datos.
    """
    from app.services.glosa_service import TEXTO_RATIFICADA
    from app.services.plan_de_trabajo import construir_plan

    p = construir_plan(
        codigo_glosa=codigo_glosa,
        tipo_glosa=tipo_glosa,
        dias_restantes=dias_restantes,
        dias_radicacion=dias_radicacion,
        ratificada=(estado == "RATIFICADA"),
        extemporanea=(estado == "EXTEMPORANEA"),
        valor_objetado=valor,
        profesional_medico=profesional_medico,
        texto_ratificada=TEXTO_RATIFICADA,
    )
    return {
        "prioridad": p.prioridad,
        "urgencia": p.urgencia,
        "titular": p.titular,
        "ruta": p.ruta,
        "respuesta_sugerida": p.respuesta_sugerida,
        "avisos": p.avisos,
        "con_medico": p.con_medico,
        "texto_listo": p.texto_listo,
        # 20-08-2026: QUÉ doctora lleva esta glosa. El Excel lo trae en la
        # columna PROFESIONAL(MEDICO) y hasta ahora solo se usaba para armar
        # el texto del plan. Con el nombre acá, el resumen le puede llegar a
        # la doctora que de verdad la tiene, y no a las tres.
        "profesional_medico": (profesional_medico or "").strip(),
    }


def _dias_desde_texto(vence: str | None):
    """«03/09/2026» → días que faltan. None si no se puede leer."""
    from datetime import date, datetime

    if not vence or vence == "N/A":
        return None
    try:
        d = datetime.strptime(str(vence), "%d/%m/%Y").date()
    except ValueError:
        return None
    return (d - date.today()).days


# 03-11-2026 (HUS0000569920, 49 conceptos). El DGH copia en la observación de
# cada renglón las de los demás renglones del mismo servicio: «CL0701 …$25900
# SO0701 …$25900 CL0701 …$51800 SO0701 …$51800». La IA leía cuatro objeciones
# donde había una, y la ficha mostraba el bloque entero.
_INICIO_DE_RENGLON = re.compile(r"(?<![A-Z0-9])(?=[A-Z]{2}\d{4}\s)")
_VALOR_DEL_RENGLON = re.compile(r"\$\s*(\d[\d.,]*)\s*$")


def observacion_propia(observacion: Optional[str], causal: Optional[str], valor: Any) -> str:
    """De la observación que pega el DGH, el pedazo de este renglón: el que
    empieza con su causal y termina con su valor. Si no hay uno solo que lo
    sea, la observación queda entera: no se adivina cuál es."""
    texto = (observacion or "").strip()
    causal = (causal or "").strip().upper()
    try:
        objetado = int(round(float(valor or 0)))
    except (TypeError, ValueError):
        objetado = 0
    pedazos = [p.strip() for p in _INICIO_DE_RENGLON.split(texto) if p.strip()]
    if len(pedazos) < 2 or not causal or not objetado:
        return texto
    suyos = []
    for p in pedazos:
        m = _VALOR_DEL_RENGLON.search(p)
        if not (p.upper().startswith(causal) and m):
            continue
        try:
            valor_p = int(round(float(m.group(1).replace(".", "").replace(",", ""))))
        except ValueError:
            continue  # adorno: un pedazo cuyo valor no es número no puede ser el de este renglón: se sigue con los demás
        if valor_p == objetado and p not in suyos:
            suyos.append(p)
    return suyos[0] if len(suyos) == 1 else texto


def componer_texto_desde_conceptos(db, glosa) -> str:
    """Compila el texto de la glosa desde sus ConceptoGlosaRecord.

    Devuelve "" si la glosa no tiene conceptos vinculados. El texto
    empieza con MARCA_TEXTO_CONCEPTOS para distinguirlo de texto
    cargado manualmente (nunca se pisa texto manual al reimportar).
    """
    if glosa is None or glosa.id is None:
        return ""
    conceptos = (
        db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == glosa.id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )
    if not conceptos:
        return ""
    grupos = _grupos_de_la_misma_glosa(conceptos)
    cabeza = (
        f"{MARCA_TEXTO_CONCEPTOS} — DETALLE DGH] Factura {glosa.factura or 's/n'} — "
        f"{len(conceptos)} concepto(s) objetado(s) por la EPS"
    )
    if len(grupos) < len(conceptos):
        cabeza += f", en {len(grupos)} bloques: los renglones con la misma glosa van juntos"
    cabeza += ":"
    bloques = [_bloque_del_texto(i, g) for i, g in enumerate(grupos, start=1)]
    if len(cabeza) + sum(2 + len(b) for b in bloques) > _MAX_TEXTO_CONCEPTOS:
        # 01-12-2026 (lista del PC: la HUS0000566818 de SALUD TOTAL, 1.328 conceptos con
        # la misma SO3601). Si no cabe entera, los bloques de muchos renglones llevan los
        # primeros servicios y cuántos más hay: un solo bloque no puede llevarse todo el
        # espacio, y lo primero que tiene que leer la IA es cada glosa distinta.
        bloques = [
            _bloque_del_texto(i, g, tope=_SERVICIOS_POR_BLOQUE_SI_NO_CABE)
            for i, g in enumerate(grupos, start=1)
        ]
        resumidos = [
            _bloque_del_texto(i, g, tope=1, letras_obs=_LETRAS_DE_LA_OBSERVACION_SI_NO_CABE)
            for i, g in enumerate(grupos, start=1)
        ]
        # 04-12-2026 (P-307): y lo mínimo, que es lo primero que entra de cada una.
        minimos = [
            _bloque_del_texto(i, g, tope=1, letras_obs=_LETRAS_DE_LA_OBSERVACION_LO_MINIMO)
            for i, g in enumerate(grupos, start=1)
        ]
        return _con_el_tope(cabeza, bloques, grupos, resumidos, minimos)
    return _con_el_tope(cabeza, bloques, grupos)


#: Si la glosa no cabe entera, cuántos servicios se escriben uno por uno en un bloque
#: que junta muchos renglones (01-12-2026).
_SERVICIOS_POR_BLOQUE_SI_NO_CABE = 40

#: El bloque que ni así cabe va resumido (03-12-2026): un servicio, cuántos renglones
#: más hay y por cuánto, el total y el comienzo de la observación, con esta marca.
_LETRAS_DE_LA_OBSERVACION_SI_NO_CABE = 1_500
OBSERVACION_RECORTADA = "… (la observación sigue: no cabe entera en el texto)"

#: Lo mínimo de un bloque (04-12-2026, P-307): como el resumido, pero con menos de la
#: observación. Es lo primero que entra de cada glosa distinta.
_LETRAS_DE_LA_OBSERVACION_LO_MINIMO = 400

_MARCA_DE_LO_QUE_FALTA = re.compile(
    r"\[\.\.\. truncado\] Faltan (\d+) concepto\(s\) que no caben", re.IGNORECASE
)


def conceptos_que_no_caben(texto: Optional[str]) -> int:
    """Cuántos conceptos dejó por fuera el texto de la importación: el número de la marca
    de corte de `_con_el_tope`, o 0 si no la tiene. Lee el texto en MAYÚSCULAS también."""
    m = _MARCA_DE_LO_QUE_FALTA.search(texto or "")
    return int(m.group(1)) if m else 0


def motivo_conceptos_sin_leer(cuantos: int) -> str:
    """Lo que se le dice al auditor, antes de radicar, cuando la IA no leyó todos los
    conceptos de la glosa (04-12-2026, P-307)."""
    return (
        f"Falta revisar {cuantos} concepto(s) de la glosa que la IA no leyó: no cupieron en "
        "el texto de la glosa. Están en los conceptos de la glosa; revíselos antes de radicar."
    )


def avisos_del_texto_de_la_glosa(texto: Optional[str]) -> list[str]:
    """Lo que el texto de la glosa obliga a revisar antes de radicar: hoy, los conceptos
    que no le cupieron (04-12-2026, P-307). Va con lo que se completa antes de radicar
    (`faltan_datos`), no con los defectos del escrito.

    Lo usan el análisis, la corrección a mano y la calificación sin IA: cada uno vuelve a
    sacar esa lista, y sin esto el aviso se perdía apenas el auditor tocaba el escrito."""
    cuantos = conceptos_que_no_caben(texto)
    return [motivo_conceptos_sin_leer(cuantos)] if cuantos else []


def _con_el_tope(
    cabeza: str,
    bloques: list[str],
    grupos: list[list],
    resumidos: Optional[list[str]] = None,
    minimos: Optional[list[str]] = None,
) -> str:
    """El texto con los bloques que caben en `_MAX_TEXTO_CONCEPTOS`, marca incluida.

    01-12-2026: se corta entre bloques, no a la mitad de una observación, y se dice
    cuántos conceptos quedaron por fuera. «[... truncado]» es la marca que leen
    `multi_codigo` y `factura_de_compra` para no contestar una parte como si fuera
    todo.

    03-12-2026 (la lista del `--aplicar` en el PC: 365 siguen cortadas). Antes, el
    primer bloque que no cabía se llevaba por delante todos los que venían después: la
    GL-1734 del ADRES quedó con 4.133 letras de 30.000. Desde ese día, el bloque que no
    cabe entero va resumido (`resumidos`), y el que ni así cabe se salta.

    04-12-2026 (P-307: la lectura del PC dio 362 todavía cortadas, 85 sin contar las de
    COOSALUD). Los primeros bloques entraban enteros y se gastaban el sitio, y los de
    atrás se quedaban por fuera aunque cupieran resumidos. Ahora entra primero cada glosa
    distinta con lo mínimo (`minimos`: un servicio, cuántos renglones más hay y por
    cuánto, el total y el comienzo de la observación). Si ni así caben todas, entran
    las más cortas, y la que no cabe se salta: la marca cuenta solo esos conceptos. Con
    lo que sobra, todas pasan a resumidas y después a enteras, en su orden. Si ninguna
    cabe, va la primera cortada: la IA siempre lee algo."""
    if len(cabeza) + sum(2 + len(b) for b in bloques) <= _MAX_TEXTO_CONCEPTOS:
        return "\n\n".join([cabeza, *bloques])
    resumidos = resumidos or bloques
    minimos = minimos or resumidos
    # Las tres formas de cada bloque, de la que dice menos a la que dice más. Si una que
    # dice más no es más larga (dos renglones cortos, por ejemplo), se usa esa.
    formas = []
    for entero, resumido, minimo in zip(bloques, resumidos, minimos):
        resumido = resumido if len(resumido) < len(entero) else entero
        minimo = minimo if len(minimo) < len(resumido) else resumido
        formas.append((minimo, resumido, entero))

    def marca(faltan: int) -> str:
        return f"[... truncado] Faltan {faltan} concepto(s) que no caben en el texto."

    # El sitio de la marca se aparta desde el comienzo, con el número más largo posible.
    reserva = 2 + len(marca(sum(len(g) for g in grupos)))
    sitio = _MAX_TEXTO_CONCEPTOS - len(cabeza) - reserva
    escogida: list[Optional[int]] = [None] * len(formas)
    usado = 0
    # 1) Cada glosa distinta con lo mínimo. Si ni así caben todas, entran primero las más
    #    cortas: así la IA lee el mayor número de glosas distintas, y no se salta dos
    #    pequeñas por una grande. La que no cabe se salta. El texto sale en su orden.
    for k in sorted(range(len(formas)), key=lambda k: (len(formas[k][0]), k)):
        if usado + 2 + len(formas[k][0]) <= sitio:
            escogida[k] = 0
            usado += 2 + len(formas[k][0])
    # 2) Con lo que sobra, todas pasan a resumidas, y después a enteras, en su orden.
    for paso in (1, 2):
        for k, forma in enumerate(formas):
            if escogida[k] != paso - 1:
                continue
            de_mas = len(forma[paso]) - len(forma[paso - 1])
            if usado + de_mas <= sitio:
                escogida[k] = paso
                usado += de_mas
    partes = [cabeza]
    faltan = 0
    for forma, paso, grupo in zip(formas, escogida, grupos):
        if paso is None:
            faltan += len(grupo)
        else:
            partes.append(forma[paso])
    if len(partes) == 1:
        corte = max(_MAX_TEXTO_CONCEPTOS - len(cabeza) - 2 - reserva, 0)
        partes.append(formas[0][0][:corte].rstrip())
    if faltan:
        partes.append(marca(faltan))
    return "\n\n".join(partes)


def _llave_del_bloque(c) -> tuple:
    """Con qué bloque va el concepto: la regla de «⚡ Analizar todos» (MG-24), con la
    observación de este renglón (`observacion_propia`). Sin servicio o sin valor va
    solo: su línea no tendría cómo decir de qué servicio o de cuánto es."""
    from types import SimpleNamespace

    from app.services.respuesta_del_concepto import llave_del_grupo

    if not (c.cups_codigo or "").strip() or not c.valor_objetado:
        return ("SOLO", c.id)
    return llave_del_grupo(
        SimpleNamespace(
            id=c.id,
            glosa_id=c.glosa_id,
            codigo_glosa=c.codigo_glosa,
            observacion_eps=observacion_propia(c.observacion_eps, c.codigo_glosa, c.valor_objetado),
            valor_objetado=c.valor_objetado,
            cups_codigo=c.cups_codigo,
        )
    )


def _grupos_de_la_misma_glosa(conceptos: list) -> list[list]:
    """Los conceptos en grupos de la misma glosa, en el orden en que aparece cada uno."""
    grupos: dict[tuple, list] = {}
    for c in conceptos:
        grupos.setdefault(_llave_del_bloque(c), []).append(c)
    return list(grupos.values())


def _bloque_del_texto(
    i: int, grupo: list, tope: Optional[int] = None, letras_obs: Optional[int] = None
) -> str:
    """El bloque de un concepto o de varios con la misma glosa. Uno solo queda como
    siempre. Varios: cuántos son, cada servicio con su valor, el total y la
    observación una sola vez (`parsers_glosa.renglones_del_bloque` lo lee).

    Con `tope`, van solo los primeros servicios y una línea con cuántos más hay y por
    cuánto. Ese bloque ya no se lee renglón por renglón (`renglones_del_bloque` da []:
    no se adivina), pero el total, la causal y la observación siguen ahí.

    Con `letras_obs`, la observación va hasta ese largo y termina con
    `OBSERVACION_RECORTADA` (el bloque resumido, 03-12-2026). La observación queda de
    última: `factura_de_compra` la lee hasta el final del bloque."""
    from app.services.respuesta_del_concepto import observacion_sin_el_valor_del_renglon
    from app.utils.parsers_glosa import RENGLONES_CON_LA_MISMA_GLOSA

    c = grupo[0]
    encabezado = f"CONCEPTO {i}: {c.codigo_glosa or 'sin código'}"
    if c.nombre_glosa:
        encabezado += f" — {c.nombre_glosa}"
    lineas = [encabezado]
    if len(grupo) > 1:
        lineas.append(f"{RENGLONES_CON_LA_MISMA_GLOSA}: {len(grupo)}")
    escritos = grupo if tope is None or len(grupo) <= tope else grupo[:tope]
    for x in escritos:
        servicio = " — ".join(s for s in (x.cups_codigo, x.cups_descripcion) if s)
        if servicio:
            valor = f" ({_fmt_cop(x.valor_objetado)})" if len(grupo) > 1 else ""
            lineas.append(f"Servicio/CUPS: {servicio}{valor}")
    if len(escritos) < len(grupo):
        resto = grupo[len(escritos) :]
        lineas.append(
            f"… y {len(resto)} renglones más con esta misma glosa, por "
            f"{_fmt_cop(sum(float(x.valor_objetado or 0) for x in resto))}"
        )
    for centro in dict.fromkeys(x.centro_costo for x in grupo if x.centro_costo):
        lineas.append(f"Centro de costo: {centro}")
    total = sum(float(x.valor_objetado or 0) for x in grupo)
    if total:
        lineas.append(f"Valor objetado: {_fmt_cop(total)}")
    if c.observacion_eps:
        obs = observacion_propia(c.observacion_eps, c.codigo_glosa, c.valor_objetado)
        if len(grupo) > 1:
            obs = observacion_sin_el_valor_del_renglon(obs, c.valor_objetado)
        if letras_obs is not None and len(obs) > letras_obs:
            obs = f"{obs[:letras_obs].rstrip()} {OBSERVACION_RECORTADA}"
        lineas.append(f"Observación EPS: {obs}")
    return "\n".join(lineas)


#: El «_x000D_» (o «_x000A_») que deja Excel donde había un salto de línea.
_MARCA_DE_EXCEL = re.compile(r"_x000[da]_", re.IGNORECASE)


def sin_marcas_de_excel(texto: Optional[str]) -> str:
    """El dato sin el «_x000D_» de Excel, en un renglón y sin espacios de sobra.

    30-11-2026 (PPL, HUS0000577048): el radicado entraba como
    «VCO-FIDUPREVISORA-2024-R1-18931_x000D_» y así salía en el PDF que va a la
    entidad. A los textos ya se les quitaba en `_fix_mojibake`; al radicado no."""
    return re.sub(r"\s+", " ", _MARCA_DE_EXCEL.sub(" ", str(texto or ""))).strip()


def limpiar_radicados_guardados(db: Session) -> int:
    """Quita el «_x000D_» del radicado, la información del radicado y la referencia
    de las glosas que ya quedaron guardadas así. Devuelve cuántas cambió y deja el
    cambio sin confirmar (lo confirma quien llama). Es idempotente."""
    from sqlalchemy import func, or_

    columnas = (GlosaRecord.numero_radicado, GlosaRecord.radicado_info, GlosaRecord.referencia)
    con_marca = or_(
        *(func.lower(c).like(f"%{m}%") for c in columnas for m in ("_x000d_", "_x000a_"))
    )
    cambiadas = 0
    for g in db.query(GlosaRecord).filter(con_marca):
        for nombre in ("numero_radicado", "radicado_info", "referencia"):
            valor = getattr(g, nombre)
            if valor and _MARCA_DE_EXCEL.search(valor):
                setattr(g, nombre, sin_marcas_de_excel(valor) or None)
        cambiadas += 1
    return cambiadas


def _fix_mojibake(texto: str) -> str:
    """Arregla texto UTF-8 leído como Latin-1 (mojibake) y limpia artefactos.

    - Mojibake: "OBJECIÃ³N" → "OBJECIÓN".
    - Artefactos Excel: "_x000D_" (Windows CRLF escapado por openpyxl) → " ".
    - Multiples espacios/saltos: colapsados a un solo espacio.
    - Truncamientos del DGH: nombres de entidad cortados a la mitad
      ("BUCARAMANG" → "BUCARAMANGA", "MANIZAL" → "MANIZALES", etc.).
    """
    if not texto or not isinstance(texto, str):
        return texto
    # 1. Fix mojibake latin1/utf8 si aplica
    if "Ã" in texto or "Â" in texto:
        try:
            texto = texto.encode("latin1", errors="strict").decode("utf8", errors="strict")
        except (UnicodeDecodeError, UnicodeEncodeError):
            pass  # adorno: si no era mojibake de verdad, el texto se deja como llegó
    # 2. Limpiar artefactos comunes de export desde Excel
    # openpyxl a veces deja literal "_x000D_" donde había \r (retorno de carro).
    texto = texto.replace("_x000D_", " ").replace("_x000A_", " ")
    # Quitar saltos de línea intermedios y espacios redundantes
    texto = re.sub(r"\s+", " ", texto).strip()
    # 3. Restaurar nombres de ciudad truncados que el DGH manda cortados.
    # El sistema DGH usa columnas de ancho fijo y trunca la cola de la
    # entidad. Mapeo inverso de fragmentos conocidos → nombre completo.
    _CIUDADES_TRUNCADAS = {
        "BUCARAMANG": "BUCARAMANGA",
        "FLORIDABLAN": "FLORIDABLANCA",
        "BARRANCABERMEJ": "BARRANCABERMEJA",
        "PIEDECUEST": "PIEDECUESTA",
        "MANIZAL": "MANIZALES",
        "VALLEDUPA": "VALLEDUPAR",
        "CARTAGEN": "CARTAGENA",
    }
    for cortado, completo in _CIUDADES_TRUNCADAS.items():
        # Solo reemplazar como palabra final (no parcial dentro de otra)
        texto = re.sub(rf"\b{cortado}\b(?!A)", completo, texto)
    return texto


# ─── Resolución GESTOR (Excel) → UsuarioRecord (asignación automática) ───────
# La columna GESTOR de la hoja INICIAL trae el nombre de pila del gestor
# ("YESID PEREZ"). Para que la glosa aparezca en "Mis glosas" del usuario
# correcto hay que setear auditor_email (gestor_nombre solo matchea por
# igualdad EXACTA con UsuarioRecord.nombre — tildes o mayúsculas distintas
# rompen la visibilidad). Matching tolerante: sin tildes/mayúsculas,
# containment, subconjunto de tokens y local-part del email
# ("yesid.perez@hus.com" ≈ "YESID PEREZ").


def _tokens_nombre(texto: str) -> frozenset[str]:
    return frozenset(t for t in _normalizar(texto or "").split(" ") if len(t) >= 2)


def construir_indice_usuarios(db) -> list[dict]:
    """Índice en memoria de usuarios activos para resolver gestores."""
    try:
        from app.models.db import UsuarioRecord

        usuarios = db.query(UsuarioRecord).filter(UsuarioRecord.activo == 1).all()
    except Exception as e:
        logger.warning(f"No se pudo cargar usuarios para asignar gestores: {e}")
        return []
    indice: list[dict] = []
    for u in usuarios:
        email = (u.email or "").strip().lower()
        if not email:
            continue
        local_como_nombre = re.sub(r"[._\-+]+", " ", email.split("@", 1)[0])
        indice.append(
            {
                "usuario": u,
                "email": email,
                "nombre_norm": _normalizar(u.nombre or ""),
                "tokens_nombre": _tokens_nombre(u.nombre or ""),
                "email_local_norm": _normalizar(local_como_nombre),
                "tokens_email": _tokens_nombre(local_como_nombre),
            }
        )
    return indice


def _email_con_delegacion(usuario, email: str) -> str:
    """Si el usuario está de vacaciones con delegado configurado, la
    asignación automática se redirige al delegado (mismo criterio que
    /glosas/bulk/asignar — ver UsuarioRecord.delega_a_email)."""
    try:
        vd = usuario.vacaciones_desde
        vh = usuario.vacaciones_hasta
        delegado = (usuario.delega_a_email or "").strip().lower()
        if not (vd and vh and delegado):
            return email
        from datetime import timezone as _tz

        ahora = datetime.now(_tz.utc)
        try:
            en_vacaciones = vd <= ahora <= vh
        except TypeError:
            # BD con datetimes naive (SQLite) — comparar naive vs naive
            en_vacaciones = vd <= datetime.now() <= vh
        if en_vacaciones:
            logger.info(
                f"Gestor {email} en vacaciones — asignación redirigida al delegado {delegado}"
            )
            return delegado
    except Exception as e:
        logger.debug(f"Chequeo de delegación falló para {email}: {e}")
    return email


def resolver_gestor_a_email(nombre_gestor: str, indice: list[dict]) -> tuple[Optional[str], str]:
    """Resuelve el nombre de gestor del Excel a un email de usuario.

    Devuelve (email | None, motivo) con motivo en:
      "exacto"    — nombre normalizado idéntico
      "parcial"   — containment o tokens del más corto ⊆ tokens del más largo
      "email"     — match contra el local-part del email
      "vacio"     — celda vacía / "SIN ASIGNAR"
      "ambiguo"   — varios usuarios distintos matchean (ej. equipos que
                    comparten nombre): NO se asigna a uno al azar; el
                    correo grupal del Excel-respuesta ya los cubre.
      "sin_match" — ningún usuario activo coincide (se reporta como
                    advertencia en el resumen de importación).
    """
    g_norm = _normalizar(nombre_gestor or "")
    if not g_norm or g_norm == "sin asignar":
        return None, "vacio"
    g_tokens = _tokens_nombre(nombre_gestor)

    def _matchea(e: dict) -> str | None:
        n = e["nombre_norm"]
        if n:
            if n == g_norm:
                return "exacto"
            if g_norm in n or n in g_norm:
                return "parcial"
            tn = e["tokens_nombre"]
            if g_tokens and tn and (g_tokens <= tn or tn <= g_tokens):
                return "parcial"
        el = e["email_local_norm"]
        if el:
            if el == g_norm or g_norm in el:
                return "email"
            te = e["tokens_email"]
            if g_tokens and te and g_tokens <= te:
                return "email"
        return None

    matches = [(e, m) for e in indice if (m := _matchea(e))]
    if not matches:
        return None, "sin_match"
    emails_distintos = {e["email"] for e, _ in matches}
    if len(emails_distintos) > 1:
        # Desempate: si hay UN solo match exacto, gana (los parciales
        # suelen ser homónimos/equipos).
        exactos = [(e, m) for e, m in matches if m == "exacto"]
        if len({e["email"] for e, _ in exactos}) == 1:
            e, _ = exactos[0]
            return _email_con_delegacion(e["usuario"], e["email"]), "exacto"
        return None, "ambiguo"
    e, motivo = matches[0]
    return _email_con_delegacion(e["usuario"], e["email"]), motivo


def _split_entidad(entidad: str) -> tuple[str, str]:
    """Separa 'U220181 - FAMISANAR EPS SUBSIDIADO' en ('U220181', 'FAMISANAR EPS SUBSIDIADO').

    Si no hay guion, el código queda vacío y todo va al nombre.
    """
    if not entidad:
        return "", ""
    m = re.match(r"^\s*([A-Z]\d{5,8})\s*[-–—]\s*(.+)$", entidad.strip())
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return "", entidad.strip()


# Ronda 10 (17-jun-2026) — el DGH manda la entidad en formato Syscafe muy
# verboso ("C260043 - ENTIDAD PROMOTORA DE SALUD FAMISANAR S A S
# CONTRIBUTIVO", "U240061 - FIDEICOMISOS PATRIMONIOS AUTONOMOS FIDUCIARIA
# LA PREVISORA S.A. FOMAG"). Antes guardábamos esa cadena cruda como
# `eps`, y la IA la copiaba al dictamen como cabecera ("ESE HUS NO ACEPTA
# GLOSA APLICADA POR C260043 - ENTIDAD PROMOTORA..."). Normalizamos a la
# clave canónica del catálogo CONTRATOS_HUS para que la IA use "FAMISANAR
# EPS", "FOMAG", "MUTUAL SER EPS" — los mismos nombres que conocen sus
# bloques de contexto contractual.
_TOKENS_EPS_CANONICA: tuple[tuple[str, str], ...] = (
    # (token de búsqueda en mayúsculas, nombre canónico final).
    # Orden importa: el más específico primero (NUEVA EPS antes que SOLO
    # "EPS", FOMAG/MAGISTERIO antes que FIDEICOMISOS).
    ("FAMISANAR", "FAMISANAR EPS"),
    ("FOMAG", "FOMAG"),
    ("MAGISTERIO", "FOMAG"),
    ("FIDUPREVISORA", "FOMAG"),
    ("NUEVA EPS", "NUEVA EPS"),
    ("COOSALUD", "COOSALUD"),
    ("COMPENSAR", "COMPENSAR"),
    ("POSITIVA", "POSITIVA"),
    ("SANITAS", "SANITAS"),
    ("MUTUAL SER", "MUTUAL SER EPS"),
    ("MUTUALSER", "MUTUAL SER EPS"),
    ("SALUD TOTAL", "SALUD TOTAL EPS"),
    ("SALUDTOTAL", "SALUD TOTAL EPS"),
    ("SURA", "SURA EPS"),
    ("ECOOPSOS", "ECOOPSOS"),
    ("EMSSANAR", "EMSSANAR"),
    ("ASMET SALUD", "ASMET SALUD"),
    ("ASMETSALUD", "ASMET SALUD"),
    ("CAPITAL SALUD", "CAPITAL SALUD EPS"),
    ("CAPRESOCA", "CAPRESOCA EPS"),
    ("DUSAKAWI", "DUSAKAWI EPS"),
    ("PIJAOS", "PIJAOS SALUD EPS"),
    ("MALLAMAS", "MALLAMAS EPS"),
    ("DMBUG", "DMBUG"),
    # Ronda 10 (17-jun-2026) — entidades de las fuerzas militares NO se
    # canonizan: "DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO" pierde
    # "EJERCITO" si colapsamos a "DISPENSARIO MEDICO". Idem POLICIA / ARMADA
    # / SANIDAD MILITAR — cada una tiene su régimen normativo propio y el
    # dispensario específico es información importante. Para esos casos el
    # fallback (strip del prefijo Syscafe) preserva el nombre completo.
    ("CLINICA CHICAMOCHA", "CLINICA CHICAMOCHA"),
)


# 17-11-2026, con las 15 facturas reales de Yesid: «U220371 - SEGUROS DE VIDA
# SURAMERICANA S.A. ARL» quedó guardada como «SURA EPS», porque «SURA» está
# dentro de «SURAMERICANA». La ARL y el SOAT del mismo grupo («SEGUROS GENERALES
# SURAMERICANA S. A. SOAT UVB», libro del 26-10) no son la EPS: con ese nombre el
# motor no las trata como aseguradoras (`_ratificada_va_al_analisis`, la tarifa
# SOAT) y la ficha de entidades sale la de otra compañía.
_ASEGURADORA_Y_NO_LA_EPS = re.compile(r"\b(?:SEGUROS|ARL|SOAT|RIESGOS)\b")


def _normalizar_eps_canonica(entidad_raw: str) -> str:
    """Devuelve el nombre canónico corto si reconoce la entidad, o el
    nombre limpio (sin código Syscafe) en otro caso.

    Caso real prod 17-jun: "C260043 - ENTIDAD PROMOTORA DE SALUD FAMISANAR
    S A S CONTRIBUTIVO" → "FAMISANAR EPS".
    "U240061 - FIDEICOMISOS PATRIMONIOS AUTONOMOS FIDUCIARIA LA PREVISORA
    S.A.  FOMAG" → "FOMAG".
    "U220251 - MUTUAL SER EPS" → "MUTUAL SER EPS".
    "U220371 - SEGUROS DE VIDA SURAMERICANA S.A.   ARL" se queda con su nombre:
    es la ARL, no «SURA EPS».
    """
    if not entidad_raw:
        return ""
    _, nombre = _split_entidad(entidad_raw)
    nombre_up = (nombre or entidad_raw).upper()
    nombre_norm = re.sub(r"\s+", " ", nombre_up).strip()
    for token, canonico in _TOKENS_EPS_CANONICA:
        if token in nombre_norm:
            if canonico == "SURA EPS" and _ASEGURADORA_Y_NO_LA_EPS.search(nombre_norm):
                continue
            return canonico
    return nombre_norm or entidad_raw.strip()


def _mapear_cabeceras(
    fila_encabezado: tuple, mapa: dict[str, list[str]] | None = None
) -> dict[str, int]:
    """Devuelve {nombre_interno: índice_columna}.

    Por defecto usa COLUMN_ALIASES (hojas INICIAL/RATIFICADA). Pasa
    ``mapa=CONCEPTO_COLS`` para parsear hojas I/R de detalle.
    """
    mapa = mapa if mapa is not None else COLUMN_ALIASES
    indices: dict[str, int] = {}
    for idx, celda in enumerate(fila_encabezado):
        valor = _normalizar(str(celda or ""))
        if not valor:
            continue
        for nombre_interno, aliases in mapa.items():
            if valor in aliases and nombre_interno not in indices:
                indices[nombre_interno] = idx
                break
    return indices


def _buscar_fila_encabezado(
    ws, max_filas: int, mapa: dict[str, list[str]], min_aciertos: int = 3
) -> tuple[int, dict[str, int]]:
    """Busca la primera fila que parezca encabezado.

    Escanea hasta ``max_filas`` filas y devuelve (num_fila_1based, indices).
    Si ninguna fila tiene al menos ``min_aciertos`` columnas mapeadas,
    devuelve (0, {}).
    """
    for num_fila, fila in enumerate(ws.iter_rows(values_only=True), start=1):
        if num_fila > max_filas:
            break
        if all(c is None or str(c).strip() == "" for c in fila):
            continue
        indices = _mapear_cabeceras(fila, mapa)
        if len(indices) >= min_aciertos:
            return num_fila, indices
    return 0, {}


def _textos_de_fila(ws, num_fila: int, tope: int = 30) -> list[str]:
    """Los textos no vacíos de una fila del Excel (contada desde 1).

    24-10-2026: cuando a una hoja le falta una columna, el aviso dice qué
    encabezados se leyeron, para que el auditor vea de una vez cuál está
    escrito distinto («VALOR GLOSA INICIAL», «VR GLOSA»…).
    """
    if num_fila < 1:
        return []
    for fila in ws.iter_rows(min_row=num_fila, max_row=num_fila, values_only=True):
        textos = [re.sub(r"\s+", " ", str(c)).strip() for c in fila if c is not None]
        return [t for t in textos if t][:tope]
    return []


def _aviso_hoja_sin_valor(
    nombre_hoja: str, encabezados: list[str], en_cero: int, conservaron: int
) -> str | None:
    """El renglón de errores de una hoja de recepción sin la columna del valor.

    24-10-2026: la hoja se acepta con que traiga FACTURA y VENCE; si la columna
    del valor se llama distinto, todas sus glosas entraban en $0, se mandaban a
    la IA y la pantalla decía «Importación completada» sin un solo aviso.
    `en_cero`: las que quedaron en $0; `conservaron`: las que ya estaban
    guardadas con su valor, que el archivo no tenía con qué cambiar.
    """
    total = en_cero + conservaron
    if total == 0:
        return None
    partes = []
    if en_cero:
        partes.append(
            "la glosa quedó en $0" if en_cero == 1 else f"las {en_cero} glosas quedaron en $0"
        )
    if conservaron:
        partes.append(
            "la glosa que ya estaba guardada conservó el valor que ya tenía"
            if conservaron == 1
            else f"las {conservaron} glosas que ya estaban guardadas conservaron el valor "
            f"que ya tenían"
        )
    que_paso = "; ".join(partes)
    ia = "No se mandó a la IA" if total == 1 else "Ninguna se mandó a la IA"
    return (
        f"Hoja '{nombre_hoja}': no encontré la columna VALOR GLOSA (encabezados leídos: "
        f"{', '.join(encabezados) or 'ninguno'}). {que_paso[0].upper()}{que_paso[1:]}. "
        f"{ia}: corrija el encabezado para que diga VALOR GLOSA y vuelva a subir el archivo."
    )


def _aviso_valor_de_fila(nombre_hoja: str, num_fila: int, factura: str, valor: float, crudo) -> str:
    """El renglón de errores de una fila con el valor negativo o en $0.

    24-10-2026: solo se avisa. La fila entra con el valor que trae, sin
    borrarla ni cambiarla: el valor es de la entidad, y si está mal lo
    corrige quien manda el archivo.
    """
    from app.services.mesa_conciliacion import pesos_del_texto

    if valor < 0:
        como = f"viene negativo (-{pesos_del_texto(abs(valor))})"
    else:
        texto = re.sub(r"\s+", " ", str(crudo)).strip() if crudo is not None else ""
        if not texto:
            como = "viene vacío, así que la glosa entró en $0"
        elif isinstance(crudo, (int, float)) or re.fullmatch(r"[\s$0.,-]+", texto):
            como = "viene en $0"
        else:
            como = f"se leyó como $0 (la celda dice «{texto[:40]}»)"
    return (
        f"Hoja '{nombre_hoja}', fila {num_fila} (factura {factura}): el VALOR GLOSA {como}. "
        f"La fila se importó así: revise el valor en el archivo de la entidad antes de "
        f"responder la glosa."
    )


def _a_fecha(valor) -> Optional[datetime]:
    """Acepta datetime, date, o string con varios formatos comunes."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, datetime):
        return valor
    if isinstance(valor, date):
        return datetime(valor.year, valor.month, valor.day)
    # Serial de Excel (días desde 1899-12-30) que llegó como número o
    # como texto numérico — frecuente cuando la celda perdió formato.
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        try:
            if 1 < float(valor) < 100000:
                return datetime(1899, 12, 30) + timedelta(days=int(valor))
        except (ValueError, OverflowError):
            return None
    s = str(valor).strip()
    if not s:
        return None
    s_norm = re.sub(r"[.\s-]+", "/", s)
    for fmt in (
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y %H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%d/%m/%Y",
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%d/%m/%y",
        "%m/%d/%Y",
        "%Y/%m/%d",
        "%d-%m-%y",
    ):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue  # adorno: se prueba el formato siguiente
    # Segundo intento con separadores normalizados (ej. "2025.01.15",
    # "15 01 2025" → "15/01/2025").
    for fmt in ("%d/%m/%Y", "%Y/%m/%d", "%d/%m/%y"):
        try:
            return datetime.strptime(s_norm, fmt)
        except ValueError:
            continue  # adorno: se prueba el formato siguiente
    # ISO con 'T' (ej. "2025-01-15T00:00:00").
    try:
        return datetime.fromisoformat(s.replace("Z", "").split("+")[0])
    except ValueError:
        pass  # adorno: no es ISO: se prueba como número de serie de Excel
    # Serial de Excel que llegó como texto numérico ("45672").
    if s.isdigit() and 1 < int(s) < 100000:
        try:
            return datetime(1899, 12, 30) + timedelta(days=int(s))
        except (ValueError, OverflowError):
            return None
    return None


def _a_float(valor) -> float:
    """Convierte un valor monetario a float preservando decimales y signo.

    Maneja formato colombiano ("1.234.567,89" → 1234567.89), formato US
    ("1,234,567.89"), símbolos de moneda, espacios y negativos (incluido
    paréntesis contable "(1.234,50)"). El bug previo borraba TODO lo que
    no fuera dígito → "1.234,50" se convertía en 123450 (×100, sin signo).
    """
    if valor is None or valor == "":
        return 0.0
    if isinstance(valor, (int, float)):
        return float(valor)

    s = str(valor).strip()
    if not s:
        return 0.0

    negativo = s.startswith("-") or (s.startswith("(") and s.endswith(")"))
    # Dejar solo dígitos y separadores . ,
    s = re.sub(r"[^\d.,]", "", s)
    if not s:
        return 0.0

    tiene_punto = "." in s
    tiene_coma = "," in s
    if tiene_punto and tiene_coma:
        # El separador decimal es el que aparece más a la derecha.
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")  # 1.234.567,89
        else:
            s = s.replace(",", "")  # 1,234,567.89
    elif tiene_coma:
        # Una sola coma con 1-2 decimales → decimal; si no, miles.
        if s.count(",") == 1 and len(s.split(",")[1]) in (1, 2):
            s = s.replace(",", ".")
        else:
            s = s.replace(",", "")
    elif tiene_punto:
        # Un solo punto con 1-2 decimales → decimal; si no (o varios
        # puntos), son separadores de miles.
        if s.count(".") == 1 and len(s.split(".")[1]) in (1, 2):
            pass
        else:
            s = s.replace(".", "")

    try:
        n = float(s)
    except ValueError:
        return 0.0
    return -n if negativo else n


def _dias_habiles(desde: datetime, hasta: datetime) -> int:
    """Cuenta días hábiles (excluye sábados, domingos y festivos Colombia).

    30-11-2026: con el calendario calculado (`festivos_colombia`), el mismo de
    «Analizar» y del texto fijo en lote. La lista `FERIADOS_CO` solo trae de
    2025 a 2028, y a una factura radicada en 2023 o 2024 le contaba como
    hábiles los festivos de esos años."""
    if desde >= hasta:
        return 0
    from app.services.festivos_colombia import dias_habiles_entre

    ini = desde.date() if hasattr(desde, "date") else desde
    fin = hasta.date() if hasattr(hasta, "date") else hasta
    return dias_habiles_entre(ini, fin)


def _semaforo(dias_plazo: Optional[int]) -> str:
    """El color de la glosa con la regla única de vencimiento (PN-22, PN-24).

    `dias_plazo` son los días hábiles que le quedan del plazo de 15
    (`vencimiento_dinamico.dias_restantes_hoy`): negativo es vencida, 0 es el
    último día. El nivel lo pone `motor_vencimientos.clasificar`, el mismo de
    Vencimientos, Inicio y la bandeja.

    Hasta el 10-11-2026 se contaba hasta el VENCE de Cartera (13 días hábiles),
    la que vencía hoy salía NEGRA y el rojo era «menos de 5 días»: con el mismo
    libro, aquí salían 81 vencidas y en Vencimientos 22."""
    from app.services.motor_vencimientos import Urgencia, clasificar

    return {
        Urgencia.VENCIDA: "NEGRO",
        Urgencia.CRITICA: "ROJO",
        Urgencia.ALTA: "AMARILLO",
        Urgencia.PREVENTIVO: "AMARILLO",
    }.get(clasificar(dias_plazo), "VERDE")


# Mapa de palabras clave del nombre de glosa → prefijo canónico (Res. 2284/2023).
# Si el DGH trae código numérico (Syscafe) sin el canónico, usamos el nombre
# para inferirlo. Los genéricos se eligen como punto de partida — el auditor
# puede ajustar el código específico (TA0201, TA0801, etc.) si hace falta.
_MAPEO_NOMBRE_A_PREFIJO = [
    ("AUTORIZACION", "AU0101"),
    ("AUTORIZACIÓN", "AU0101"),
    ("TARIFAS", "TA0201"),
    ("TARIFA", "TA0201"),
    ("SOPORTES", "SO0101"),
    ("SOPORTE", "SO0101"),
    ("COBERTURA", "CO0101"),
    ("PERTINENCIA", "PE0101"),
    ("FACTURACION", "FA0101"),
    ("FACTURACIÓN", "FA0101"),
    ("CALIDAD", "CL0101"),
    ("INCONSISTENCIA", "IN0101"),
    ("MEDICAMENTOS", "ME0101"),
    ("INSUMOS", "IN0201"),
    ("SERVICIO", "SE0101"),
]


def _inferir_codigo_canonico(nombre_glosa: str) -> str | None:
    """Dada 'AUTORIZACION - PROCEDIMIENTO' devuelve 'AU0101'. Si no detecta
    ningún concepto conocido, devuelve None y el caller usa el código
    numérico como fallback."""
    if not nombre_glosa:
        return None
    texto = nombre_glosa.upper()
    for keyword, codigo in _MAPEO_NOMBRE_A_PREFIJO:
        if keyword in texto:
            return codigo
    return None


def _es_ratificada(*valores: str) -> bool:
    """True si CUALQUIERA de los valores contiene la palabra RATIFICADA."""
    for v in valores:
        if v and "RATIFICADA" in str(v).upper():
            return True
    return False


def _no_aplicar_extemporaneidad(observacion: str) -> bool:
    """True si la observación del técnico pide no aplicar extemporaneidad."""
    if not observacion:
        return False
    texto = str(observacion).upper()
    return (
        "NO APLICAR EXTEMPORANEIDAD" in texto
        or "NO APLICA EXTEMPORANEIDAD" in texto
        or "NO APLICAR EXTEMPORANEA" in texto
    )


def dictamen_pendiente(nota_observacion: str = "") -> str:
    """El aviso que queda en el campo del dictamen mientras no hay respuesta.

    NO ES UN DICTAMEN. Es un letrero, y el resto del motor tiene que poder
    reconocerlo como tal: quien lea el campo `dictamen` y encuentre esto debe
    entender que la glosa **está sin contestar**, no que ya se contestó.

    Es pública y tiene nombre propio desde el 17-09-2026 porque estaba escrita
    suelta dentro del importador, y el rescate diario —el pre-análisis de las
    6 a. m.— no la reconocía: buscaba glosas con el dictamen vacío, y éstas lo
    tienen lleno de esto. 690 glosas por $137.608.356 se quedaron así.
    `detector_requiere_soportes.es_placeholder()` es quien lo reconoce, y una
    prueba ata las dos puntas.
    """
    return (
        '<div style="padding:15px;background:#f8fafc;border-radius:8px;">'
        "<b>Glosa importada desde recepción.</b><br>"
        "Pendiente de análisis y respuesta por el gestor asignado."
        f"{nota_observacion}"
        "</div>"
    )


def _nota_del_tecnico(observacion_tecnico: str) -> str:
    """La observación del técnico, en el aviso del escrito pendiente."""
    if not observacion_tecnico:
        return ""
    return (
        f'<div style="margin-top:10px;padding:10px;background:#fef3c7;border-left:3px solid #eab308;border-radius:6px;font-size:12px">'
        f"<b>⚠ Observación técnico:</b> {observacion_tecnico}</div>"
    )


def _dictamen_ratificada(eps: str, factura: str, radicado_info: str) -> str:
    return f"""
    <div style="background:#ede9fe;border-left:4px solid #7c3aed;padding:20px;margin:15px 0;border-radius:8px;">
        <h4 style="color:#5b21b6;margin:0 0 10px 0;">RESPUESTA A GLOSA RATIFICADA</h4>
        <p style="font-size:12px;color:#6d28d9;margin:0 0 10px 0;">
            <b>EPS:</b> {eps} | <b>Factura:</b> {factura} | <b>Observación recepción:</b> {radicado_info}
        </p>
        <p style="font-size:13px;line-height:1.8;color:#4c1d95;white-space:pre-wrap;">{TEXTO_RATIFICADA}</p>
    </div>
    """.strip()


def _dictamen_extemporanea(eps: str, factura: str, dias_transcurridos: int) -> str:
    texto = generar_texto_extemporanea(dias_transcurridos)
    return f"""
    <div style="background:#fee2e2;border-left:4px solid #dc2626;padding:20px;margin:15px 0;border-radius:8px;">
        <h4 style="color:#991b1b;margin:0 0 10px 0;">GLOSA EXTEMPORÁNEA ({dias_transcurridos} DÍAS HÁBILES)</h4>
        <p style="font-size:12px;color:#b91c1c;margin:0 0 10px 0;">
            <b>EPS:</b> {eps} | <b>Factura:</b> {factura}
        </p>
        <p style="font-size:13px;line-height:1.8;color:#7f1d1d;white-space:pre-wrap;">{texto}</p>
    </div>
    """.strip()


# ── Volver a subir la recepción no pisa una glosa ya trabajada ──────────────
# Sexta revisión en contra (20-10-2026; lo propuso Claude). Antes, si el
# archivo se volvía a subir con una celda corregida (VALOR GLOSA o FECHA
# RECEPCION), la fila dejaba de ser un duplicado exacto y se le copiaban
# encima todos los campos: lo aceptado en $0, el estado en RADICADA, el
# letrero en el papel, y además iba a la IA de la importación, que siempre
# defiende. Una glosa aceptada al 100 % terminaba RESPONDIDA con $0 aceptados
# y un papel «NO ACEPTA», y así salía en el Excel del DGH.

# Lo que la propia importación escribe en `modelo_ia`.
MODELO_IMPORTACION = "importacion_recepcion"

# Lo único que la recepción le corrige a una glosa ya trabajada: las fechas, el
# gestor, el radicado y los días. Nada de la plata, del estado ni del papel.
DATOS_DE_LA_RECEPCION = (
    "numero_radicado",
    "gestor_nombre",
    "auditor_email",
    "tecnico_recepcion",
    "fecha_radicacion_factura",
    "fecha_documento_dgh",
    "fecha_recepcion",
    "fecha_entrega",
    "fecha_vencimiento",
    "es_devolucion",
    "radicado_info",
    "referencia",
    "observacion_tecnico",
    "tipo_glosa_excel",
    "profesional_medico",
    "dias_restantes",
    "dias_radicacion_dgh",
    "prioridad",
)

# Estados en que la glosa todavía espera su primera respuesta: así la dejan la
# importación (RADICADA), el detector de soportes, la regla IA_SOLO_COMPLEJAS
# y el rescate de las 6 a. m.
_ESTADOS_QUE_ESPERAN_RESPUESTA = frozenset(
    {"", "RADICADA", "BORRADOR", "EN_REVISION", "REQUIERE_SOPORTES", "PENDIENTE_MANUAL"}
)
# `workflow_state` que ponen la importación (el mismo estado) y la IA (BORRADOR).
_FLUJO_SIN_TRABAJAR = frozenset({"", "RADICADA", "BORRADOR", "RATIFICADA", "EXTEMPORANEA"})
# El encabezado del texto fijo que escribe la importación en cada caso.
_TEXTO_FIJO_DE_LA_IMPORTACION = {
    "RATIFICADA": "RESPUESTA A GLOSA RATIFICADA",
    "EXTEMPORANEA": "GLOSA EXTEMPORÁNEA (",
}


def glosa_ya_trabajada(glosa) -> bool:
    """¿La glosa tiene trabajo que volver a subir la recepción no puede pisar?

    Sí, si alguien ya la decidió (`decision_ya_tomada`: lo aceptado, el
    código, la nota crédito, el veredicto de la EPS, la radicación), si su
    papel ya es una respuesta (`dictamen_ya_es_respuesta`) o si su estado ya no
    es uno de espera. No, si sigue tal como la dejó la importación: el letrero,
    o el texto fijo de la ratificada o la extemporánea que nadie ha tocado. Ese
    texto lo rehace la importación, como siempre (si la fecha corregida dice que
    ya no es extemporánea, vuelve a quedar pendiente). Desde el 09-12-2026 (P-92)
    eso vale también cuando lo único corregido es la FECHA RADICACION o la FECHA
    DOCUMENTO DGH.
    """
    from app.services.auto_responder_service import (
        decision_ya_tomada,
        dictamen_ya_es_respuesta,
    )

    if decision_ya_tomada(glosa):
        return True
    if (glosa.workflow_state or "").strip().upper() not in _FLUJO_SIN_TRABAJAR:
        return True
    estado = (glosa.estado or "").strip().upper()
    if estado in _ESTADOS_QUE_ESPERAN_RESPUESTA:
        return dictamen_ya_es_respuesta(glosa.dictamen)
    encabezado = _TEXTO_FIJO_DE_LA_IMPORTACION.get(estado)
    if encabezado:
        sin_tocar = (
            (glosa.modelo_ia or "").strip() == MODELO_IMPORTACION
            and not glosa.dictamen_generado_en
            and encabezado in (glosa.dictamen or "")
        )
        return not sin_tocar
    return True


# ── P-92: las fechas nuevas que vuelven extemporánea una glosa contestada ────
# Yesid, 09-12-2026 (G-73): «Manda el guardado y se muestra el cambio (hoy), y
# que también se avise cuando unas fechas nuevas la vuelven extemporánea». El
# plazo de la entidad para glosar va de la FECHA RADICACION a la FECHA
# DOCUMENTO DGH. A una glosa ya contestada la importación solo le corrige esas
# fechas, y su respuesta puede no alegar que la entidad glosó fuera de término.


def _el_dia(valor) -> Optional[date]:
    """La fecha sola, sin la hora: así se comparan la guardada y la del archivo."""
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return None


def _texto_del_dia(valor) -> str:
    dia = _el_dia(valor)
    return dia.strftime("%d/%m/%Y") if dia else ""


def fechas_del_plazo_cambiaron(glosa, fecha_rad, fecha_dgh) -> bool:
    """¿El archivo trae otra FECHA RADICACION u otra FECHA DOCUMENTO DGH?

    Son las dos fechas que cuentan el plazo de la entidad para glosar. Una celda
    vacía en el archivo no cuenta como cambio, porque no borra lo guardado."""
    for guardada, nueva in (
        (glosa.fecha_radicacion_factura, fecha_rad),
        (glosa.fecha_documento_dgh, fecha_dgh),
    ):
        if _el_dia(nueva) is not None and _el_dia(guardada) != _el_dia(nueva):
            return True
    return False


def extemporanea_por_las_fechas_nuevas(
    glosa, fecha_rad, fecha_dgh, es_extemporanea: bool
) -> Optional[dict]:
    """P-92: ¿las fechas nuevas del archivo vuelven extemporánea esta glosa
    ya contestada?

    Avisa solo si se cumplen las cuatro cosas:
    - con las fechas del archivo pasa de los 20 días hábiles. Lo dice
      `es_extemporanea`, que ya excluye a las aseguradoras, a las ARL y la
      marca del técnico;
    - cambió alguna de las dos fechas del plazo;
    - con las fechas guardadas no pasaba;
    - la respuesta no lo alega ya: ni tiene el código RE9502 ni está en el
      estado EXTEMPORANEA.

    Si avisa, devuelve `{"dias_antes": n}`, los días que daban las fechas
    guardadas (None si no las tenía). Si no, devuelve None."""
    if not es_extemporanea or not fechas_del_plazo_cambiaron(glosa, fecha_rad, fecha_dgh):
        return None
    if (glosa.codigo_respuesta or "").strip().upper().startswith("RE9502"):
        return None
    if (glosa.estado or "").strip().upper() == "EXTEMPORANEA":
        return None
    rad = _el_dia(glosa.fecha_radicacion_factura)
    dgh = _el_dia(glosa.fecha_documento_dgh)
    dias_antes = _dias_habiles(rad, dgh) if rad and dgh else None
    if dias_antes is not None and dias_antes > DIAS_HABILES_LIMITE_EXTEMPORANEA:
        # Con las fechas guardadas ya pasaba: no son las nuevas las que la vuelven.
        return None
    return {"dias_antes": dias_antes}


# ── Lo que la importación guarda en el historial de versiones ────────────────
#
# 17-11-2026 (recorrido paso a paso, del paso 8 al 11). Cuando una glosa ya
# contestada llega en la hoja de ratificadas, la fila le pone el texto fijo de
# la ratificada ENCIMA del escrito de la primera respuesta (P-93: se hace así
# mientras Yesid decide). Ese escrito no quedaba en ninguna parte: en la mesa
# de conciliación, «Nuestro dictamen» mostraba «se mantiene la respuesta dada…»
# y los argumentos de esa respuesta ya no estaban. Ahora, antes de pisarlo, se
# guarda en el historial de versiones, con el radicado y la fecha que la fila
# también borra. No cambia lo que queda en la glosa ni decide P-93: solo deja
# de perderse lo ya hecho. Lo propuso Claude.

#: El escrito que tenía la glosa antes de pasar a RATIFICADA.
ACCION_ANTES_DE_RATIFICAR = "ANTES_DE_RATIFICAR"
#: El texto fijo de ratificada que quedó después. Se guarda para que la última
#: versión del historial siga siendo el escrito de hoy.
ACCION_RATIFICADA_EN_RECEPCION = "RATIFICADA_EN_RECEPCION"
AUTOR_DE_LA_IMPORTACION = "importación de recepción"


#: Lo que la hoja de ratificadas no trae, o puede traer vacío, y es de la
#: primera etapa. MC-24 (18-11-2026): Yesid, sobre qué se conserva de la primera
#: respuesta cuando la glosa llega ratificada: «todo porque es lo que se va a
#: llevar a conciliar». El vacío de la fila de la ratificación ya no lo borra.
#:
#: Comprobado con el libro de Cartera del 17-11-2026: la hoja RATIFICADA trae
#: 11 columnas (responsable, entrega, documento del DGH, notificación, empresa,
#: factura, consecutivo, valor, vencimiento, observación y técnico). No trae la
#: fecha de radicación, el radicado, la referencia, el tipo de glosa, el
#: médico, la marca de devolución ni los días.
SE_CONSERVA_AL_RATIFICAR = (
    "numero_radicado",
    "radicado_info",
    "referencia",
    "fecha_radicacion_factura",
    "dias_radicacion_dgh",
    "tipo_glosa_excel",
    "profesional_medico",
    "observacion_tecnico",
    "eps_codigo",
    "es_devolucion",
)


def _se_conserva_al_ratificar(glosa, campo: str, nuevo) -> bool:
    """True si ese dato de la glosa guardada no se cambia por el de la fila de
    la ratificación: es de la primera etapa y la fila no lo trae.

    Un dato que la fila sí trae se actualiza, como siempre. Los días de
    «radicación a glosa» se conservan siempre que ya estén: la fila de la
    ratificación los contaría hasta el documento de la ratificación (o los
    dejaría en 0), y eso no es lo que tardó la entidad en glosar."""
    if campo not in SE_CONSERVA_AL_RATIFICAR:
        return False
    guardado = getattr(glosa, campo, None)
    if guardado is None or guardado == "":
        return False
    if campo == "dias_radicacion_dgh":
        return True
    return nuevo is None or nuevo == ""


def _nota_de_la_respuesta_inicial(glosa) -> str:
    """Lo que la fila de la ratificación cambia en la glosa, dicho en claro,
    para que en la mesa se vea completo lo de la primera respuesta (MC-24)."""
    from app.services.mesa_conciliacion import pesos_del_texto

    partes = ["Respuesta a la glosa inicial, guardada al llegar la ratificación."]
    recibida = getattr(glosa, "fecha_recepcion", None)
    if recibida:
        documento = getattr(glosa, "fecha_documento_dgh", None)
        partes.append(
            f"La glosa inicial se recibió el {recibida:%d/%m/%Y}"
            + (f" (documento del DGH del {documento:%d/%m/%Y})." if documento else ".")
        )
    objetado = float(getattr(glosa, "valor_objetado", None) or 0)
    aceptado = float(getattr(glosa, "valor_aceptado", None) or 0)
    if objetado:
        partes.append(
            f"Valor objetado: {pesos_del_texto(objetado)}; aceptado en esa respuesta: "
            f"{pesos_del_texto(aceptado)}."
        )
    radicado = (getattr(glosa, "numero_radicado", None) or "").strip()
    if radicado:
        cuando = getattr(glosa, "radicado_en", None)
        partes.append(
            f"Número de radicado que tenía: {radicado}"
            + (f" (radicada el {cuando:%d/%m/%Y})." if cuando else ".")
        )
    fecha_factura = getattr(glosa, "fecha_radicacion_factura", None)
    if fecha_factura:
        partes.append(f"La factura se radicó el {fecha_factura:%d/%m/%Y}.")
    codigo = (getattr(glosa, "codigo_respuesta", None) or "").strip()
    if codigo:
        partes.append(f"Código de respuesta: {codigo}.")
    return " ".join(partes)


def _guardar_la_respuesta_inicial(db, glosa) -> bool:
    """Guarda en el historial el escrito que la ratificación va a pisar.

    Solo si es una respuesta de verdad (no el letrero de «pendiente» ni un
    texto vacío). Devuelve si guardó algo."""
    from app.models.db import DictamenVersionRecord
    from app.services.auto_responder_service import dictamen_ya_es_respuesta

    if getattr(glosa, "id", None) is None or not dictamen_ya_es_respuesta(glosa.dictamen):
        return False
    db.add(
        DictamenVersionRecord(
            glosa_id=glosa.id,
            dictamen_html=glosa.dictamen,
            accion=ACCION_ANTES_DE_RATIFICAR,
            mensaje_refinar=_nota_de_la_respuesta_inicial(glosa),
            autor_email=AUTOR_DE_LA_IMPORTACION,
        )
    )
    return True


def _guardar_el_texto_de_ratificada(db, glosa) -> None:
    """La versión del texto fijo que quedó, para que el historial termine en
    el escrito de hoy (la ventana del historial marca la última como actual)."""
    from app.models.db import DictamenVersionRecord

    db.add(
        DictamenVersionRecord(
            glosa_id=glosa.id,
            dictamen_html=glosa.dictamen or "",
            accion=ACCION_RATIFICADA_EN_RECEPCION,
            mensaje_refinar="La entidad ratificó la glosa: texto fijo de ratificada.",
            autor_email=AUTOR_DE_LA_IMPORTACION,
        )
    )


def _calificar_el_texto_fijo(glosa) -> None:
    """Deja calificado el texto fijo que la importación acaba de escribir.

    17-11-2026 (recorrido paso a paso, paso 8). La glosa que llega ratificada o
    extemporánea trae su texto fijo y entraba «sin calificar». Y la que ya
    estaba contestada salía con «El escrito cambió: se editó después de que el
    motor lo calificó», cuando nadie lo editó: fue la entidad la que ratificó.
    Se califica sin IA, como el botón «Calificar» de la bandeja, igual que las
    demás respuestas que el motor escribe solo al importar (PN-41, P-219).

    Nunca tumba la importación: si no se puede calificar, queda como antes."""
    try:
        from app.services import veredicto_guardado

        veredicto_guardado.calificar_sin_ia(glosa)
    except Exception as e:  # noqa: BLE001 — calificar es un extra del cargue
        logger.warning(
            f"[RECEPCION] glosa de la factura {getattr(glosa, 'factura', '?')} sin calificar: {e}"
        )


class ResumenImportacion:
    def __init__(self):
        self.total = 0
        self.creadas = 0
        self.actualizadas = 0
        self.duplicadas = 0  # mismo (factura+consecutivo+valor+fecha) — se saltan
        self.ratificadas = 0
        self.extemporaneas = 0
        self.errores: list[str] = []
        self.duplicadas_detalle: list[dict] = []
        self.por_gestor: dict[str, list[dict]] = {}
        self.semaforo: dict[str, int] = {"VERDE": 0, "AMARILLO": 0, "ROJO": 0, "NEGRO": 0}
        # Conceptos (hojas I/R)
        self.conceptos_creados = 0
        self.conceptos_actualizados = 0
        self.conceptos_huerfanos: list[dict] = []  # sin GlosaRecord que los ancle
        # 02-12-2026: las facturas cuyos conceptos entraron (nuevos o que ya
        # estaban). Con la exportación del DGH de una sola factura no hay glosas
        # nuevas, y la pantalla dice cuáles facturas recibieron sus conceptos.
        self.conceptos_facturas: set[str] = set()
        # IDs de glosas creadas/actualizadas para auto-procesamiento
        # post-importación (cerebro IA en background).
        self.glosas_ids_para_auto_responder: list[int] = []
        # IDs de TODAS las glosas tocadas por la importación (creadas +
        # actualizadas + duplicados exactos). Se usa para generar y enviar
        # el Excel-respuesta aunque la importación sea una reimportación
        # 100% duplicada (en ese caso glosas_ids_para_auto_responder queda
        # vacío pero el gestor igual debe recibir el Excel anotado).
        self.glosas_ids_todas: list[int] = []
        # Filas válidas pero saltadas (sin ENTIDAD/FACTURA, fechas inválidas)
        # — antes se descartaban en silencio y el usuario veía total=0 sin
        # entender por qué. Guardamos motivo + muestra acotada.
        self.filas_omitidas: int = 0
        self.filas_omitidas_detalle: list[dict] = []
        # Hojas descartadas por no tener columnas reconocibles.
        self.hojas_descartadas: list[dict] = []
        # Asignación automática GESTOR → usuario (auditor_email).
        # gestores_asignados: {nombre_gestor: email_asignado}
        # gestores_sin_usuario: nombres que no matchearon ningún usuario
        # activo (las glosas quedan sin auditor_email y el coordinador ve
        # la advertencia en el resumen).
        # advertencias: avisos no-fatales (separados de `errores`, que
        # significa "filas/hojas que no se pudieron importar").
        self.gestores_asignados: dict[str, str] = {}
        self.gestores_sin_usuario: list[str] = []
        # 20-11-2026 (PN-65): el libro es la fuente de la asignación de cada
        # factura. Lo que no cuadra se reporta, no se asigna a ciegas: el gestor
        # que se parece a varios usuarios, los renglones sin gestor, la misma
        # factura con gestores distintos, y cuántas glosas cambiaron de gestor.
        self.gestores_ambiguos: list[str] = []
        self.filas_sin_gestor: list[dict] = []
        self.gestores_por_factura: dict[str, dict[str, str]] = {}
        self.asignaciones_cambiadas = 0
        self.asignaciones_nuevas_en_existentes = 0
        self.advertencias: list[str] = []
        # 31-08-2026 — PEDIR EL DATO QUE FALTA, DONDE FALTA.
        # En el export real de la base del hospital, 59 de las 135 glosas
        # salieron SIN CÓDIGO DE CAUSAL — el 44 %. Sin causal el motor no sabe
        # contra qué está defendiendo, así que redacta a ciegas: contesta la
        # forma cuando la glosa era de fondo, o alega soportes cuando le
        # objetaron la tarifa.
        #
        # Eso NO lo arregla ningún cambio de código: el dato no viene en el
        # archivo. Lo que sí se puede hacer es dejar de importarlo en silencio
        # y decir CUÁNTAS son y CUÁLES, para que el reclamo a quien manda el
        # archivo salga con evidencia y no con una impresión.
        self.sin_causal: int = 0
        self.sin_causal_detalle: list[dict] = []
        # 20-10-2026 (sexta revisión en contra): glosas ya trabajadas que
        # volvieron en el archivo. A las «respetadas» solo se les corrigieron
        # los datos de la recepción; las «para revisar» las tiene que mirar el
        # gestor (la entidad cambió el valor, o llegaron como ratificadas).
        self.contestadas_respetadas: int = 0
        self.contestadas_para_revisar: list[dict] = []
        self.contestadas_para_revisar_total: int = 0
        # PN-45 (18-11-2026): las devoluciones del libro (hoja DEVOLUCIONES y
        # su detalle, la hoja D). No son glosas: no entran a la bandeja.
        self.devoluciones: list[dict] = []
        self._causales_de_devolucion: dict[tuple[str, str], dict] = {}
        # Filas de una hoja de GLOSAS que Cartera marcó «S» en «DEVOLUCION
        # S/N». Entran como glosas, como antes; se cuentan para decirlo.
        self.marcadas_devolucion_en_glosas: int = 0

    def registrar_devolucion(self, **datos) -> None:
        self.devoluciones.append(datos)

    def registrar_causal_de_devolucion(
        self, factura: str, consecutivo: str, codigo: str, nombre: str
    ) -> None:
        """La causal de una devolución, de la hoja D. La primera de cada documento."""
        llave = (_solo_cifras_de_factura(factura), str(consecutivo or "").strip())
        self._causales_de_devolucion.setdefault(llave, {"codigo": codigo, "nombre": nombre})

    def devoluciones_con_su_causal(self) -> list[dict]:
        """Cada devolución de la hoja DEVOLUCIONES con la causal que le pone la
        hoja D (por factura y consecutivo; si no, por la factura sola). Las que
        solo están en la hoja D también salen: son devoluciones igual."""
        causales = self._causales_de_devolucion
        por_factura: dict[str, dict] = {}
        for (factura, _c), causal in causales.items():
            por_factura.setdefault(factura, causal)
        salida, vistas = [], set()
        for d in self.devoluciones:
            factura = _solo_cifras_de_factura(d.get("factura"))
            llave = (factura, str(d.get("consecutivo") or "").strip())
            causal = causales.get(llave) or por_factura.get(factura) or {}
            vistas.add(llave)
            vistas.add((factura, ""))
            salida.append(
                d | {"causal": causal.get("codigo", ""), "causal_nombre": causal.get("nombre", "")}
            )
        de_la_lista = {_solo_cifras_de_factura(d.get("factura")) for d in self.devoluciones}
        for (factura, consecutivo), causal in causales.items():
            if factura in de_la_lista:
                continue
            salida.append(
                {
                    "hoja": "",
                    "fila": None,
                    "factura": factura,
                    "consecutivo": consecutivo,
                    "entidad": "",
                    "gestor": "",
                    "valor_factura": 0.0,
                    "fecha_notificacion": None,
                    "vence": None,
                    "causal": causal.get("codigo", ""),
                    "causal_nombre": causal.get("nombre", ""),
                }
            )
        return salida

    def facturas_con_varios_gestores(self) -> list[dict]:
        """PN-65 (20-11-2026): la misma factura asignada a usuarios distintos en el
        mismo libro (puede ser a propósito, como un responsable distinto en la
        ratificada, o un error del Excel). Se reporta para que coordinación lo mire;
        se queda el gestor del último renglón, como siempre."""
        return [
            {"factura": factura, "gestores": sorted(set(por_correo.values()))}
            for factura, por_correo in sorted(self.gestores_por_factura.items())
            if len(por_correo) > 1
        ]

    def aviso_de_sin_gestor(self) -> str:
        n = len(self.filas_sin_gestor)
        if not n:
            return ""
        muestra = ", ".join(f"{f['hoja']} fila {f['fila']}" for f in self.filas_sin_gestor[:5])
        return (
            f"{n} renglón(es) del libro no traen GESTOR (o dicen «SIN ASIGNAR»): esas "
            f"glosas no le aparecen a ningún gestor en «Radicar respuestas» hasta que "
            f"se les asigne uno ({muestra}{'…' if n > 5 else ''})."
        )

    def aviso_de_varios_gestores(self) -> str:
        varias = self.facturas_con_varios_gestores()
        if not varias:
            return ""
        muestra = "; ".join(f"{v['factura']}: {' y '.join(v['gestores'])}" for v in varias[:5])
        return (
            f"{len(varias)} factura(s) aparecen en el libro con gestores distintos. Quedó "
            f"el del último renglón; revise si es lo que quería ({muestra}"
            f"{'…' if len(varias) > 5 else ''})."
        )

    def aviso_de_devoluciones(self) -> str:
        """La frase del resumen: cuántas devoluciones trae el libro, con sus
        causales, y que no son glosas. «» si no trae ninguna."""
        todas = self.devoluciones_con_su_causal()
        if not todas:
            return ""
        cuenta: dict[str, int] = {}
        for d in todas:
            cuenta[d["causal"] or "sin causal en la hoja D"] = (
                cuenta.get(d["causal"] or "sin causal en la hoja D", 0) + 1
            )
        causales = ", ".join(f"{c} ({n})" for c, n in sorted(cuenta.items()))
        n = len(todas)
        return (
            f"El libro trae {n} "
            + ("devolución" if n == 1 else "devoluciones")
            + f" (hoja DEVOLUCIONES). Causales: {causales}. No son glosas: no entraron a "
            "la bandeja y el motor no les arma respuesta de glosa. Se trabajan aparte."
        )

    def aviso_de_marcadas_en_glosas(self) -> str:
        n = self.marcadas_devolucion_en_glosas
        if not n:
            return ""
        return (
            f"{n} "
            + (
                "fila de la hoja de glosas viene marcada"
                if n == 1
                else "filas de la hoja de glosas vienen marcadas"
            )
            + " «S» en «DEVOLUCION S/N» (así marca Cartera lo que tiene como devolución). "
            + ("Entró como glosa" if n == 1 else "Entraron como glosas")
            + ", porque "
            + ("viene" if n == 1 else "vienen")
            + " en la hoja de glosas y no en la de devoluciones: "
            + ("revísela antes de enviarla." if n == 1 else "revíselas antes de enviarlas.")
        )

    def registrar_contestada_para_revisar(
        self,
        glosa,
        motivo: str,
        valor_del_archivo,
        *,
        dias_antes: Optional[int] = None,
        dias_ahora: Optional[int] = None,
        fecha_radicacion=None,
        fecha_documento_dgh=None,
    ) -> None:
        """Anota una glosa ya trabajada que el gestor tiene que revisar.

        `motivo`:
          · «valor»: la entidad cambió el valor; se dejó el guardado.
          · «ratificada»: entró por la hoja INICIAL y llegó en la de
            ratificadas con la misma factura y el mismo consecutivo. Eso lo
            decide Yesid y, mientras tanto, se hace como antes.
          · «ratificada_sin_etapa»: llegó en la hoja de ratificadas, pero la
            glosa no tiene anotado por cuál hoja entró (se cargó antes del
            20-10-2026 o se hizo en /analizar). No se sabe si es la misma
            ratificación vuelta a subir: se dejó como estaba.
          · «extemporanea» (P-92, Yesid, 09-12-2026): con las fechas nuevas del
            archivo la glosa pasa de los 20 días hábiles, y su respuesta no lo
            alega. Se corrigieron las fechas; la respuesta no se tocó. Lleva
            los días con las fechas guardadas (`dias_antes`, None si no las
            tenía), los de ahora y las dos fechas nuevas.
        """
        # Con los centavos: dos valores que difieren en centavos no pueden salir
        # escritos iguales en el aviso. La pantalla muestra estos mismos textos.
        from app.services.mesa_conciliacion import pesos_del_texto

        self.contestadas_para_revisar_total += 1
        if len(self.contestadas_para_revisar) >= 50:
            return
        factura = str(glosa.factura or "")
        consecutivo = str(glosa.consecutivo_dgh or "")
        guardado = float(glosa.valor_objetado or 0)
        archivo = float(valor_del_archivo or 0)
        aceptado = float(glosa.valor_aceptado or 0)
        cambio_el_valor = abs(guardado - archivo) >= 0.01
        entrada = {
            "glosa_id": glosa.id,
            "factura": factura,
            "consecutivo_dgh": consecutivo,
            "estado": glosa.estado or "",
            "codigo_respuesta": glosa.codigo_respuesta or "",
            "valor_aceptado": aceptado,
            "motivo": motivo,
            "valor_guardado": guardado,
            "valor_del_archivo": archivo,
            "valor_guardado_texto": pesos_del_texto(guardado),
            "valor_del_archivo_texto": pesos_del_texto(archivo),
            "valor_aceptado_texto": pesos_del_texto(aceptado),
        }
        if motivo == "extemporanea":
            entrada.update(
                {
                    "dias_antes": dias_antes,
                    "dias_ahora": dias_ahora,
                    "fecha_radicacion_texto": _texto_del_dia(fecha_radicacion),
                    "fecha_documento_dgh_texto": _texto_del_dia(fecha_documento_dgh),
                }
            )
        self.contestadas_para_revisar.append(entrada)
        cual = f"Factura {factura}" + (f" (consecutivo {consecutivo})" if consecutivo else "")
        if motivo == "extemporanea":
            if dias_antes is None:
                antes = "; antes no tenía esas dos fechas"
            elif dias_antes == 1:
                antes = "; con las fechas guardadas era 1"
            else:
                antes = f"; con las fechas guardadas eran {dias_antes}"
            self.advertencias.append(
                f"{cual}: con las fechas que trae ahora el archivo, una glosa ya "
                f"contestada queda extemporánea: {dias_ahora} días hábiles entre la "
                f"radicación de la factura ({_texto_del_dia(fecha_radicacion)}) y el "
                f"documento del DGH ({_texto_del_dia(fecha_documento_dgh)}){antes}. "
                f"Está {glosa.estado or 'sin estado'}"
                + (f" con {glosa.codigo_respuesta}" if glosa.codigo_respuesta else "")
                + ": revísela. Se corrigieron las fechas; la respuesta, lo aceptado y el "
                "estado no se tocaron."
            )
        elif motivo == "valor":
            self.advertencias.append(
                f"{cual}: la entidad cambió el valor de una glosa ya contestada: "
                f"revísela. Se dejó el valor guardado, {pesos_del_texto(guardado)}; el "
                f"archivo trae {pesos_del_texto(archivo)}. La respuesta, lo aceptado y "
                f"el estado no se tocaron."
            )
        elif motivo == "ratificada_sin_etapa":
            self.advertencias.append(
                f"{cual}: llegó en la hoja de ratificadas una glosa que ya estaba "
                f"contestada ({glosa.estado or 'sin estado'}, {pesos_del_texto(aceptado)} "
                f"aceptados) y no se sabe si es la misma ratificación vuelta a subir o "
                f"una nueva: la glosa no tiene anotado por cuál hoja entró. Se dejó como "
                f"estaba (solo se le corrigieron las fechas, el gestor, el radicado y los "
                f"días): revísela."
                + (
                    f" El archivo trae {pesos_del_texto(archivo)}; se dejó el valor "
                    f"guardado, {pesos_del_texto(guardado)}."
                    if cambio_el_valor
                    else ""
                )
            )
        else:
            self.advertencias.append(
                f"{cual}: llegó como ratificada una glosa que ya estaba contestada "
                f"({glosa.estado or 'sin estado'}, {pesos_del_texto(aceptado)} aceptados): "
                f"revísela. Se pasó a RATIFICADA con el texto fijo, como antes, mientras "
                f"se decide qué hacer en ese caso."
            )

    def registrar_sin_causal(self, factura: str, entidad: str = "") -> None:
        self.sin_causal += 1
        if len(self.sin_causal_detalle) < 50:
            self.sin_causal_detalle.append(
                {"factura": factura or "(sin número)", "entidad": entidad or ""}
            )

    def registrar_omitida(self, fila: int, motivo: str) -> None:
        self.filas_omitidas += 1
        if len(self.filas_omitidas_detalle) < 50:
            self.filas_omitidas_detalle.append({"fila": fila, "motivo": motivo})

    def to_dict(self) -> dict:
        return {
            "total": self.total,
            "creadas": self.creadas,
            "actualizadas": self.actualizadas,
            "duplicadas": self.duplicadas,
            "ratificadas": self.ratificadas,
            "extemporaneas": self.extemporaneas,
            "errores": self.errores,
            "duplicadas_detalle": self.duplicadas_detalle[:50],
            "por_gestor": self.por_gestor,
            "semaforo": self.semaforo,
            "conceptos_creados": self.conceptos_creados,
            "conceptos_actualizados": self.conceptos_actualizados,
            "conceptos_huerfanos": self.conceptos_huerfanos[:50],
            "conceptos_huerfanos_total": len(self.conceptos_huerfanos),
            "conceptos_facturas": sorted(self.conceptos_facturas)[:50],
            "conceptos_facturas_total": len(self.conceptos_facturas),
            "filas_omitidas": self.filas_omitidas,
            "filas_omitidas_detalle": self.filas_omitidas_detalle,
            "hojas_descartadas": self.hojas_descartadas,
            "gestores_asignados": self.gestores_asignados,
            "gestores_sin_usuario": self.gestores_sin_usuario,
            "gestores_ambiguos": self.gestores_ambiguos,
            "filas_sin_gestor": len(self.filas_sin_gestor),
            "filas_sin_gestor_detalle": self.filas_sin_gestor[:100],
            "facturas_con_varios_gestores": self.facturas_con_varios_gestores(),
            "asignaciones_cambiadas": self.asignaciones_cambiadas,
            "asignaciones_nuevas_en_existentes": self.asignaciones_nuevas_en_existentes,
            "advertencias": self.advertencias,
            "sin_causal": self.sin_causal,
            "sin_causal_detalle": self.sin_causal_detalle,
            "contestadas_respetadas": self.contestadas_respetadas,
            "contestadas_para_revisar": self.contestadas_para_revisar,
            "contestadas_para_revisar_total": self.contestadas_para_revisar_total,
            # PN-45 (18-11-2026): las devoluciones del libro, que no son glosas.
            "devoluciones": len(self.devoluciones_con_su_causal()),
            "devoluciones_detalle": self.devoluciones_con_su_causal()[:100],
            "devoluciones_aviso": self.aviso_de_devoluciones(),
            "marcadas_devolucion_en_glosas": self.marcadas_devolucion_en_glosas,
            "marcadas_devolucion_aviso": self.aviso_de_marcadas_en_glosas(),
        }


#: Lo que `_conceptos_el_texto_de_cada_glosa_y_guardar` le devuelve a `_procesar_filas_conceptos`.
_SALIDAS_DE_CONCEPTOS_2 = ()


def _conceptos_el_texto_de_cada_glosa_y_guardar(
    *,
    _padre_cache,
    resumen,
    self,
) -> dict:
    """La hoja de conceptos del DGH, 2 de 2: el texto de cada glosa con conceptos, y guardar.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde
    `RecepcionService._procesar_filas_conceptos`, con sus comentarios y en el mismo orden: el
    `flush`, el texto de la glosa compuesto con sus conceptos (solo si estaba vacío o lo había
    compuesto una importación anterior) y el `commit`, con su `rollback` si falla.

    Es lo último del método: lo que devuelve no se lee después.
    """
    # Compilar texto_glosa_original de cada glosa que recibió conceptos:
    # es lo que la IA del auto-responder lee como "texto de la glosa".
    # Sin esto, la IA recibía el dictamen placeholder ("Pendiente de
    # análisis...") en vez del CONCEPTO real de la EPS. Solo se pisa si
    # el campo está vacío o si lo compuso una importación anterior
    # (empieza con MARCA_TEXTO_CONCEPTOS) — el texto manual se respeta.
    try:
        self.db.flush()  # los conceptos recién agregados deben ser visibles
    except Exception as e:
        logger.warning(f"flush pre-compilación de conceptos falló: {e}")
    padres_unicos = {p.id: p for p in _padre_cache.values() if p is not None and p.id}
    for glosa_padre in padres_unicos.values():
        try:
            actual = (glosa_padre.texto_glosa_original or "").strip()
            if actual and not actual.startswith(MARCA_TEXTO_CONCEPTOS):
                continue
            texto = componer_texto_desde_conceptos(self.db, glosa_padre)
            if texto:
                glosa_padre.texto_glosa_original = texto
        except Exception as e:
            logger.warning(
                f"No se pudo compilar texto de conceptos para glosa {glosa_padre.id}: {e}"
            )

    try:
        self.db.commit()
    except Exception as e:
        logger.error(f"Error guardando conceptos: {e}")
        self.db.rollback()
        resumen.errores.append(f"Error al guardar conceptos: {e}")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_CONCEPTOS_2}


#: Lo que `_conceptos_la_cache_y_lo_tomado` le devuelve a `_procesar_filas_conceptos`.
_SALIDAS_DE_CONCEPTOS_1 = (
    "_MISS",
    "_el_que_ya_esta",
    "_logged_facturas",
    "_padre_cache",
    "_tomar",
)


def _conceptos_la_cache_y_lo_tomado(
    *,
    self,
) -> dict:
    """La hoja de conceptos del DGH, 1 de 2: la caché de la glosa padre y lo que la hoja ya tomó.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde
    `RecepcionService._procesar_filas_conceptos`, con sus comentarios y en el mismo orden: la
    caché de la glosa padre por (factura, consecutivo), los conceptos de cada glosa por su
    huella, lo que la hoja ya tomó y las dos funciones internas que los usan (`_tomar` y
    `_el_que_ya_esta`). Las funciones internas leen esas variables por dentro: como se crean
    aquí y el método no las vuelve a asignar, ven las mismas listas y los mismos diccionarios
    que antes.

    Devuelve, con los mismos nombres, lo que `_procesar_filas_conceptos` lee después.
    """
    # Cache de la glosa padre por (factura, consecutivo). Una hoja I/R
    # trae DECENAS de filas-concepto por glosa; sin cache se hacían
    # 3 queries/fila + se re-logueaba el mismo fallback cientos de
    # veces, dejando la importación corriendo MINUTOS. Resolviendo
    # una sola vez por clave: O(filas) → unas pocas queries.
    _MISS = object()
    _padre_cache: dict = {}
    _logged_facturas: set = set()

    # 02-12-2026: los conceptos que ya están en cada glosa, por su huella. Se
    # leen con una sola consulta por glosa (no una por renglón). Los que esta
    # hoja ya tomó o creó no se vuelven a tomar; `_tomados` guarda los objetos
    # para que su id() no lo reutilice otro mientras dura la hoja.
    _por_glosa: dict[int, dict[tuple, list]] = {}
    _tomados: list = []
    _ids_tomados: set[int] = set()

    def _tomar(concepto) -> None:
        _tomados.append(concepto)
        _ids_tomados.add(id(concepto))

    def _el_que_ya_esta(glosa_id: int, huella: tuple, solo_sin_oid: bool):
        """El concepto guardado de la glosa con esa huella, que la hoja no haya
        tomado. Para un renglón CON Oid solo vale uno sin Oid: el que tiene
        otro Oid es otro concepto del DGH."""
        por_huella = _por_glosa.get(glosa_id)
        if por_huella is None:
            por_huella = {}
            guardados = (
                self.db.query(ConceptoGlosaRecord)
                .filter(ConceptoGlosaRecord.glosa_id == glosa_id)
                .order_by(ConceptoGlosaRecord.id.asc())
                .all()
            )
            for c in guardados:
                clave = huella_del_concepto(
                    c.codigo_glosa, c.cups_codigo, c.centro_costo, c.valor_objetado
                )
                por_huella.setdefault(clave, []).append(c)
            _por_glosa[glosa_id] = por_huella
        for c in por_huella.get(huella, ()):
            if id(c) in _ids_tomados:
                continue
            if solo_sin_oid and str(c.oid_dgh or "").strip():
                continue
            return c
        return None

    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_CONCEPTOS_1}


#: Lo que `_hoja_contar_la_fila` le devuelve a `_procesar_filas_hoja`.
_SALIDAS_DE_HOJA_3 = ()


def _hoja_contar_la_fila(
    *,
    aviso_valor,
    consecutivo,
    dias_plazo,
    dias_restantes,
    dias_transcurridos,
    eps_canonica,
    factura,
    fecha_entrega,
    fecha_vence,
    gestor,
    profesional_medico,
    resumen,
    semaforo,
    tipo_glosa_excel,
    valor,
    estado=_NO_EXISTE,
    numero_radicado_real=_NO_EXISTE,
) -> dict:
    """Cada fila de una hoja del DGH, 4 de 4: el aviso del valor y lo que se cuenta en el resumen.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `RecepcionService._procesar_filas_hoja`, con
    sus comentarios y en el mismo orden: el aviso del valor (solo si quedó guardado), el total,
    las extemporáneas y ratificadas, el semáforo y la fila del gestor.

    Corre dentro del `try` de cada fila, como el tramo 2, con la misma comprobación.

    Devuelve, con los mismos nombres, lo que `_procesar_filas_hoja` lee después.
    """
    # Lo que no existía en `_procesar_filas_hoja` tampoco existe aquí.
    if estado is _NO_EXISTE:
        del estado
    if numero_radicado_real is _NO_EXISTE:
        del numero_radicado_real
    if aviso_valor and (valor < 0 or abs(valor) < 0.005):
        resumen.errores.append(aviso_valor)
    resumen.total += 1
    # 20-08-2026. Estos dos se contaban arriba, al clasificar la
    # fila — ANTES de saber si la fila iba a entrar. Una fila que
    # después resultaba duplicada hacía `continue` y se saltaba el
    # `total`, pero su extemporaneidad YA estaba contada.
    #
    # Yesid resubió el mismo archivo y la pantalla mostró «0 glosas
    # detectadas» junto a «29 EXTEMPORÁNEAS»: dos números que no
    # pueden ser ciertos a la vez. Peor: el aviso le sugería revisar
    # la hoja y los encabezados del Excel, mandándolo a buscar un
    # problema que no existía. Lo que pasaba era que las 35 ya
    # estaban importadas.
    if estado == "EXTEMPORANEA":
        resumen.extemporaneas += 1
    elif estado == "RATIFICADA":
        resumen.ratificadas += 1
    resumen.semaforo[semaforo] = resumen.semaforo.get(semaforo, 0) + 1
    resumen.por_gestor.setdefault(gestor, []).append(
        {
            "factura": factura,
            "consecutivo_dgh": consecutivo,
            "eps": eps_canonica,
            "valor": valor,
            "vence": fecha_vence.strftime("%d/%m/%Y"),
            # Lo que queda del plazo de 15 días hábiles (negativo:
            # vencida hace esos días). El VENCE es el de Cartera.
            "dias_plazo": dias_plazo,
            "fecha_entrega": fecha_entrega.strftime("%d/%m/%Y") if fecha_entrega else "N/A",
            "semaforo": semaforo,
            "estado": estado,
            "tipo_glosa": tipo_glosa_excel or "-",
            "radicado": numero_radicado_real or "-",
            # 20-08-2026. El correo al gestor decía QUÉ llegó pero
            # no QUÉ HACER. El plan sale de datos que este mismo
            # archivo ya trae: causal, tipo de glosa, médico y los
            # días entre radicación y notificación.
            "plan": _plan_de(
                codigo_glosa=None,
                tipo_glosa=tipo_glosa_excel,
                dias_restantes=dias_restantes,
                dias_radicacion=dias_transcurridos,
                estado=estado,
                valor=valor,
                profesional_medico=profesional_medico,
            ),
        }
    )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_HOJA_3}


#: Lo que `_hoja_actualizar_la_que_ya_estaba` le devuelve a `_procesar_filas_hoja`.
_SALIDAS_DE_HOJA_2 = (
    "valor",
    "estado",
    "requiere_ia",
)


def _hoja_actualizar_la_que_ya_estaba(
    *,
    campos,
    con_texto_fijo,
    correo_antes,
    dias_transcurridos,
    es_extemporanea,
    existente,
    fecha_dgh,
    fecha_rad,
    gestor,
    nombre_hoja,
    num_fila,
    ratificada,
    ratificada_al_motor,
    resumen,
    self,
    sin_valor,
    valor,
    estado=_NO_EXISTE,
    requiere_ia=_NO_EXISTE,
) -> dict:
    """Cada fila de una hoja del DGH, 3 de 4: actualizar la glosa que ya estaba.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `RecepcionService._procesar_filas_hoja`, con
    sus comentarios y en el mismo orden: si la glosa ya se trabajó se respeta lo que tiene, el
    paso a ratificada, los campos que se actualizan y los que no, la asignación del gestor y la
    cuenta de actualizadas.

    Corre dentro del `try` de cada fila, como el tramo 2, con la misma comprobación.

    Devuelve, con los mismos nombres, lo que `_procesar_filas_hoja` lee después.
    """
    # Lo que no existía en `_procesar_filas_hoja` tampoco existe aquí.
    if estado is _NO_EXISTE:
        del estado
    if requiere_ia is _NO_EXISTE:
        del requiere_ia
    # Distinto en algún campo → actualizar (posible reimportación con correcciones)
    respetar = glosa_ya_trabajada(existente)
    sin_etapa = False
    pasa_a_ratificada = False
    if respetar and ratificada:
        # Una glosa ya contestada que llega en la hoja R. «Es la
        # misma etapa» se decide con la hoja por la que entró, no
        # con el estado de ahora: el gestor la marca respondida,
        # la EPS la levanta o la ratifica (séptima revisión en
        # contra, 20-10-2026).
        etapa_guardada = (existente.etapa_recepcion or "").strip().upper()
        if etapa_guardada == "INICIAL":
            # Entró por la hoja INICIAL y llega como ratificada con
            # la misma factura y el mismo consecutivo. Si es otra
            # etapa o la misma glosa lo decide Yesid (es plata):
            # mientras tanto se hace como antes y se avisa.
            resumen.registrar_contestada_para_revisar(existente, "ratificada", valor)
            respetar = False
            pasa_a_ratificada = True
        elif etapa_guardada != "RATIFICADA":
            # Sin la hoja anotada (cargada antes de este cambio o
            # hecha en /analizar): no se sabe si es la misma
            # ratificación vuelta a subir. Lado seguro: se deja
            # como está y se avisa.
            sin_etapa = True
    if respetar:
        # Ya trabajada: solo los datos de la recepción. Un vacío
        # del archivo no borra lo guardado. Si la entidad cambió el
        # valor, manda el guardado (lado seguro, como P-89 mientras
        # Yesid decide) y el resumen avisa.
        if sin_etapa:
            resumen.registrar_contestada_para_revisar(existente, "ratificada_sin_etapa", valor)
        elif not sin_valor and abs(float(existente.valor_objetado or 0) - float(valor)) >= 0.01:
            # Sin la columna del valor el archivo no trae valor:
            # no es que la entidad lo haya cambiado a $0
            # (24-10-2026).
            resumen.registrar_contestada_para_revisar(existente, "valor", valor)
        # P-92 (Yesid, 09-12-2026, G-73): si las fechas nuevas la
        # vuelven extemporánea, se avisa. Se mira con las fechas
        # guardadas, antes de copiar las nuevas. A la ratificada
        # no: su plazo no se cuenta con estas fechas.
        if not ratificada:
            aviso_plazo = extemporanea_por_las_fechas_nuevas(
                existente, fecha_rad, fecha_dgh, es_extemporanea
            )
            if aviso_plazo:
                resumen.registrar_contestada_para_revisar(
                    existente,
                    "extemporanea",
                    valor,
                    dias_antes=aviso_plazo["dias_antes"],
                    dias_ahora=dias_transcurridos,
                    fecha_radicacion=fecha_rad,
                    fecha_documento_dgh=fecha_dgh,
                )
        for k in DATOS_DE_LA_RECEPCION:
            if k in campos and campos[k] is not None:
                setattr(existente, k, campos[k])
        resumen.contestadas_respetadas += 1
        requiere_ia = False
        # El resumen y el correo dicen lo que quedó en la base.
        estado = existente.estado or estado
        valor = float(existente.valor_objetado or 0)
    else:
        # La primera respuesta, al historial, antes de pisarla.
        respuesta_guardada = pasa_a_ratificada and _guardar_la_respuesta_inicial(self.db, existente)
        for k, v in campos.items():
            # 24-10-2026: si la hoja no trae la columna del
            # valor, el $0 no es un dato de la entidad: no pisa
            # el valor que la glosa ya tenía guardado.
            if sin_valor and k == "valor_objetado":
                continue
            # MC-24 (18-11-2026). Yesid: de la primera
            # respuesta se conserva «todo porque es lo que se
            # va a llevar a conciliar». La hoja de ratificadas
            # no trae cuándo se radicó la factura, ni el
            # radicado, ni el tipo de glosa: ese vacío los
            # borraba. El 17-11 se probó conservar la fecha y
            # se quitó, porque con la recepción de la
            # ratificación daba 36 días y el escrito salía con
            # RE9502 en una glosa que llegó a tiempo. Ahora se
            # conserva y no entra a la cuenta del plazo
            # (`glosa_ratificada.radicacion_para_el_plazo`).
            if ratificada and _se_conserva_al_ratificar(existente, k, v):
                continue
            setattr(existente, k, v)
        if sin_valor:
            valor = float(existente.valor_objetado or 0)
        if respuesta_guardada and not ratificada_al_motor:
            _guardar_el_texto_de_ratificada(self.db, existente)
        if con_texto_fijo:
            _calificar_el_texto_fijo(existente)
    resumen.actualizadas += 1
    self._anotar_asignacion(existente, correo_antes, gestor, nombre_hoja, num_fila, resumen)
    if existente.id is not None:
        if requiere_ia:
            resumen.glosas_ids_para_auto_responder.append(existente.id)
        resumen.glosas_ids_todas.append(existente.id)
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_HOJA_2}


#: Lo que `_hoja_plazos_estado_y_campos` le devuelve a `_procesar_filas_hoja`.
_SALIDAS_DE_HOJA_1 = (
    "aviso_valor",
    "campos",
    "con_texto_fijo",
    "correo_antes",
    "dias_plazo",
    "dias_restantes",
    "dias_transcurridos",
    "es_extemporanea",
    "existente",
    "ratificada",
    "ratificada_al_motor",
    "semaforo",
    "estado",
    "numero_radicado_real",
    "requiere_ia",
)


def _hoja_plazos_estado_y_campos(
    *,
    _get,
    auditor_email_asignado,
    consecutivo,
    devolucion,
    entidad,
    eps_canonica,
    eps_codigo,
    factura,
    fecha_dgh,
    fecha_entrega,
    fecha_rad,
    fecha_rec,
    fecha_vence,
    gestor,
    hoja_es_ratificada,
    hoy,
    nombre_hoja,
    num_fila,
    observacion_tecnico,
    profesional_medico,
    radicado_info,
    referencia,
    resumen,
    self,
    sin_valor,
    tecnico_recepcion,
    tipo_glosa_excel,
    valor,
) -> dict:
    """Cada fila de una hoja del DGH, 2 de 4: los plazos, el estado y los campos de la glosa.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `RecepcionService._procesar_filas_hoja`, con
    sus comentarios y en el mismo orden: la marca de devolución, el aviso del valor en $0 o
    negativo, la extemporaneidad, los días hábiles hasta el VENCE, el semáforo, la ratificación,
    el estado y si la glosa va o no a la IA, la glosa que ya estaba y los campos que se guardan.

    Corre dentro del `try` de cada fila: si algo falla a la mitad, la fila se anota como error y
    se sigue con la siguiente. Lo que este tramo asigna, la fila siguiente lo vuelve a calcular
    antes de leerlo, y nada de lo que corre después del error lo lee (lo comprobó la herramienta
    de la Fase 2b antes de mudarlo).

    Devuelve, con los mismos nombres, lo que `_procesar_filas_hoja` lee después.
    """
    # PN-45 (18-11-2026): la fila viene en una hoja de glosas y entra
    # como glosa, como siempre. Si Cartera la marcó «S» en
    # «DEVOLUCION S/N», se cuenta para decirlo en el resumen.
    if devolucion == "S":
        resumen.marcadas_devolucion_en_glosas += 1

    # 24-10-2026: un valor negativo o en $0 se avisa, fila por fila,
    # pero la fila entra igual y con el valor que trae. Si a la hoja
    # le falta la columna, el aviso es uno solo para toda la hoja.
    # Revisión en contra del mismo día: el aviso se escribe al
    # terminar la fila, y solo si ese valor de verdad quedó
    # guardado; una glosa ya contestada conserva el suyo.
    aviso_valor = None
    if not sin_valor and (valor < 0 or abs(valor) < 0.005):
        aviso_valor = _aviso_valor_de_fila(
            nombre_hoja, num_fila, factura, valor, _get("valor_glosa")
        )

    # Flag del técnico para saltar extemporaneidad (ej. PPL/FOMAG con
    # régimen especial). A una aseguradora o ARL no se le alega nunca
    # (MG-30, 30-11-2026): entra RADICADA y la contesta el motor.
    skip_extemporaneidad = _no_aplicar_extemporaneidad(observacion_tecnico) or es_aseguradora_o_arl(
        entidad, eps_canonica
    )

    # Extemporaneidad: días hábiles entre FECHA RADICACION y FECHA DOCUMENTO DGH
    dias_transcurridos = 0
    es_extemporanea = False
    if fecha_rad and fecha_dgh:
        dias_transcurridos = _dias_habiles(fecha_rad, fecha_dgh)
        es_extemporanea = (
            dias_transcurridos > DIAS_HABILES_LIMITE_EXTEMPORANEA and not skip_extemporaneidad
        )

    # Los días hábiles hasta el VENCE de Cartera se guardan como
    # antes (los leen varias pantallas). El semáforo, en cambio, va
    # con la regla única (10-11-2026, PN-22 y PN-24): 15 días hábiles
    # desde la recepción, los mismos de Vencimientos.
    dias_restantes = _dias_habiles(hoy, fecha_vence) if fecha_vence > hoy else 0
    dias_plazo = dias_restantes_hoy(fecha_rec, hoy)
    semaforo = _semaforo(dias_plazo)

    # Ratificación: la hoja entera puede ser de ratificaciones (nombre
    # "RATIFICADA") o bien detectarse fila a fila en RADICADO/REFERENCIA.
    ratificada = hoja_es_ratificada or _es_ratificada(radicado_info, referencia)

    # numero_radicado: si RADICADO no es un texto de ratificación, es el radicado real
    if ratificada:
        numero_radicado_real = None
    else:
        numero_radicado_real = radicado_info or None

    # requiere_ia: SOLO las glosas INICIAL pendientes necesitan
    # que el cerebro IA redacte el dictamen (usando el concepto
    # de las hojas I/R como contexto). RATIFICADA y EXTEMPORÁNEA
    # ya traen su TEXTO FIJO definitivo → mandarlas a la IA solo
    # quema tokens y tiempo (directiva Yesid 2026-05-19). Igual
    # se incluyen en glosas_ids_todas para que salgan en el
    # Excel-respuesta con su texto fijo.
    # P-275 (Yesid, 09-12-2026, G-73): la ratificada de una aseguradora o
    # una ARL no lleva la plantilla: entra RATIFICADA y la contesta el
    # motor, que analiza el motivo (DS-13), como la extemporánea (MG-30).
    ratificada_al_motor = ratificada and es_aseguradora_o_arl(entidad, eps_canonica)
    con_texto_fijo = (ratificada and not ratificada_al_motor) or es_extemporanea
    if ratificada and not ratificada_al_motor:
        estado = "RATIFICADA"
        texto_ref = radicado_info or referencia
        dictamen = _dictamen_ratificada(eps_canonica, factura, texto_ref)
        requiere_ia = False
    elif ratificada_al_motor:
        estado = "RATIFICADA"
        requiere_ia = True
        dictamen = dictamen_pendiente(_nota_del_tecnico(observacion_tecnico))
    elif es_extemporanea:
        estado = "EXTEMPORANEA"
        dictamen = _dictamen_extemporanea(eps_canonica, factura, dias_transcurridos)
        requiere_ia = False
    else:
        estado = "RADICADA"
        requiere_ia = True
        dictamen = dictamen_pendiente(_nota_del_tecnico(observacion_tecnico))

    # 24-10-2026: sin la columna del valor la IA respondería una glosa
    # de $0 que no es de $0. No se manda; entra igual, con su letrero.
    if sin_valor:
        requiere_ia = False

    # Upsert por (factura + consecutivo_dgh) o solo factura si no hay consecutivo
    q = self.db.query(GlosaRecord).filter(GlosaRecord.factura == factura)
    if consecutivo:
        q = q.filter(GlosaRecord.consecutivo_dgh == consecutivo)
    existente = q.first()

    campos = dict(
        eps=eps_canonica,
        eps_codigo=eps_codigo or None,
        paciente="N/A",
        factura=factura,
        numero_radicado=(numero_radicado_real or None) and str(numero_radicado_real)[:50],
        consecutivo_dgh=consecutivo or None,
        gestor_nombre=gestor,
        tecnico_recepcion=tecnico_recepcion or None,
        fecha_radicacion_factura=fecha_rad,
        fecha_documento_dgh=fecha_dgh,
        fecha_recepcion=fecha_rec,
        fecha_entrega=fecha_entrega,
        fecha_vencimiento=fecha_vence,
        es_devolucion=devolucion or None,
        radicado_info=radicado_info or None,
        referencia=referencia or None,
        observacion_tecnico=observacion_tecnico or None,
        tipo_glosa_excel=tipo_glosa_excel or None,
        profesional_medico=profesional_medico or None,
        valor_objetado=valor,
        valor_aceptado=0.0,
        etapa="RESPUESTA A GLOSA",
        estado=estado,
        dictamen=dictamen,
        dias_restantes=dias_restantes,
        # Dias habiles FECHA RADICACION -> FECHA DOCUMENTO DGH (excl. findes/festivos).
        # Es lo que el auditor ve en la columna "Dias" de Mis glosas, usado como
        # indicador de extemporaneidad (si > 20, EPS gloso fuera de termino).
        dias_radicacion_dgh=dias_transcurridos,
        prioridad=semaforo,
        workflow_state=estado,
        modelo_ia="importacion_recepcion",
        # Por cuál hoja entró: con esto, y no con el estado de
        # ahora, se decide si una hoja R vuelta a subir es la misma
        # etapa (séptima revisión en contra, 20-10-2026).
        etapa_recepcion="RATIFICADA" if ratificada else "INICIAL",
    )
    # Solo si se resolvió un usuario: así una reimportación sin
    # match NUNCA borra una asignación manual previa (la clave
    # ausente no entra al setattr del upsert).
    if auditor_email_asignado:
        campos["auditor_email"] = auditor_email_asignado

    # El gestor que tenía antes, para anotar si el libro se lo cambia.
    correo_antes = (getattr(existente, "auditor_email", "") or "") if existente else ""
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_HOJA_1}


#: Lo que `_hoja_los_datos_de_la_fila` le devuelve a `_procesar_filas_hoja`.
_SALIDAS_DE_HOJA_0 = (
    "auditor_email_asignado",
    "consecutivo",
    "devolucion",
    "eps_canonica",
    "eps_codigo",
    "fecha_dgh",
    "fecha_entrega",
    "fecha_rad",
    "fecha_rec",
    "fecha_vence",
    "gestor",
    "observacion_tecnico",
    "profesional_medico",
    "radicado_info",
    "referencia",
    "tecnico_recepcion",
    "tipo_glosa_excel",
    "valor",
)


def _hoja_los_datos_de_la_fila(
    *,
    _get,
    entidad,
    factura,
    nombre_hoja,
    num_fila,
    resumen,
    self,
) -> dict:
    """Cada fila de una hoja del DGH, 1 de 4: lo que la fila dice, ya leído y limpio.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `RecepcionService._procesar_filas_hoja`, con
    sus comentarios y en el mismo orden: el código y el nombre de la entidad (y su nombre
    canónico), el consecutivo del DGH, el gestor y su usuario, el radicado, la referencia, las
    observaciones, el tipo de glosa, la médica, el técnico, la devolución, las fechas y el
    valor.

    Corre dentro del `try` de cada fila, como los tramos que siguen, con la misma comprobación.

    Devuelve, con los mismos nombres, lo que `_procesar_filas_hoja` lee después.
    """
    # Separar código plan (U220181) del nombre para normalización
    eps_codigo, eps_nombre_limpio = _split_entidad(entidad)
    # Ronda 10 (17-jun-2026) — el Syscafe-DGH manda nombres
    # verbosos ("C260043 - ENTIDAD PROMOTORA DE SALUD FAMISANAR
    # S A S CONTRIBUTIVO"). Antes guardábamos esa cadena cruda
    # como `eps` y la IA la copiaba al dictamen como cabecera.
    # Normalizamos a la clave canónica del catálogo (FAMISANAR
    # EPS, FOMAG, MUTUAL SER EPS) — los mismos nombres que
    # conocen sus bloques de contexto contractual y el resto
    # del catálogo.
    eps_canonica = _normalizar_eps_canonica(entidad) or entidad

    consecutivo = str(_get("consecutivo_dgh") or "").strip()
    gestor = str(_get("gestor") or "").strip().upper() or "SIN ASIGNAR"
    # Asignación automática: GESTOR del Excel → usuario activo
    # (auditor_email). Si no hay match queda sin asignar y se
    # reporta advertencia (una vez por gestor).
    auditor_email_asignado = self._resolver_gestor(gestor, resumen)
    # 20-11-2026 (PN-65): lo que el libro dice de la asignación de
    # cada factura, para reportar lo que no cuadra.
    if gestor == "SIN ASIGNAR":
        resumen.filas_sin_gestor.append({"hoja": nombre_hoja, "fila": num_fila, "factura": factura})
    elif auditor_email_asignado:
        resumen.gestores_por_factura.setdefault(factura, {})[auditor_email_asignado] = gestor
    radicado_info = sin_marcas_de_excel(_get("radicado"))
    referencia = sin_marcas_de_excel(_get("referencia"))
    observacion_tecnico = _fix_mojibake(str(_get("observacion_tecnico") or "").strip())
    tipo_glosa_excel = str(_get("tipo_glosa") or "").strip()
    profesional_medico = str(_get("profesional_medico") or "").strip()
    tecnico_recepcion = str(_get("tecnico_recepcion") or "").strip()
    devolucion = str(_get("devolucion") or "").strip().upper()[:1]

    fecha_entrega = _a_fecha(_get("fecha_entrega"))
    fecha_rad = _a_fecha(_get("fecha_radicacion"))
    fecha_dgh = _a_fecha(_get("fecha_documento_dgh"))
    fecha_rec = _a_fecha(_get("fecha_recepcion"))
    fecha_vence = _a_fecha(_get("vence"))
    valor = _a_float(_get("valor_glosa"))
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_HOJA_0}


class RecepcionService:
    def __init__(self, db: Session):
        self.db = db
        # Índice de usuarios y cache de resolución gestor→email; viven lo
        # que dura la importación (una instancia por archivo procesado).
        self._indice_usuarios: list[dict] | None = None
        self._cache_gestor: dict[str, Optional[str]] = {}

    def _resolver_gestor(self, gestor: str, resumen: "ResumenImportacion") -> Optional[str]:
        """Email del usuario asignable para este gestor (o None).

        Cachea por nombre normalizado y registra UNA advertencia por
        gestor sin usuario para que el coordinador la vea en el resumen.
        """
        clave = _normalizar(gestor or "")
        if clave in self._cache_gestor:
            return self._cache_gestor[clave]
        if self._indice_usuarios is None:
            self._indice_usuarios = construir_indice_usuarios(self.db)
        email, motivo = resolver_gestor_a_email(gestor, self._indice_usuarios)
        if email:
            resumen.gestores_asignados[gestor] = email
            logger.info(f"Gestor '{gestor}' → {email} (match {motivo})")
        elif motivo == "sin_match":
            resumen.gestores_sin_usuario.append(gestor)
            resumen.advertencias.append(
                f"El gestor '{gestor}' no coincide con ningún usuario activo "
                f"del sistema — sus glosas quedan sin asignar (auditor_email "
                f"vacío). Cree el usuario o corrija el nombre en el Excel."
            )
            logger.warning(f"Gestor '{gestor}' sin usuario activo que matchee — sin asignar")
        elif motivo == "ambiguo":
            logger.info(
                f"Gestor '{gestor}' matchea varios usuarios distintos "
                f"(¿equipo?) — no se asigna auditor_email a uno solo"
            )
            # 20-11-2026 (PN-65): antes solo quedaba en el log. Coordinación lo
            # ve en el resumen y no se asigna a ninguno a ciegas.
            resumen.gestores_ambiguos.append(gestor)
            resumen.advertencias.append(
                f"El gestor '{gestor}' se parece a varios usuarios del sistema: sus "
                f"glosas quedan sin asignar para no dárselas a quien no es. Escriba en "
                f"el Excel el nombre completo, como está en el usuario."
            )
        self._cache_gestor[clave] = email
        return email

    def _anotar_asignacion(
        self, glosa, correo_antes: str, gestor: str, hoja: str, fila: int, resumen
    ) -> None:
        """PN-65 (20-11-2026): cada vez que el libro le cambia (o le pone) el gestor
        a una glosa que ya estaba, queda en «Auditoría»: la glosa, el gestor de
        antes y el de ahora, y de qué hoja y renglón salió. Las glosas nuevas
        llevan su gestor desde que nacen (`creado_en` y `modelo_ia` dicen de dónde
        salieron)."""
        ahora = (getattr(glosa, "auditor_email", "") or "").strip()
        antes = (correo_antes or "").strip()
        if not ahora or ahora.lower() == antes.lower() or getattr(glosa, "id", None) is None:
            return
        from app.models.db import AuditLogRecord

        if antes:
            resumen.asignaciones_cambiadas += 1
        else:
            resumen.asignaciones_nuevas_en_existentes += 1
        self.db.add(
            AuditLogRecord(
                usuario_email="importacion:libro_de_recepcion",
                accion="ASIGNACION_DEL_LIBRO",
                tabla="glosas",
                registro_id=glosa.id,
                campo="auditor_email",
                valor_anterior=antes,
                valor_nuevo=ahora,
                detalle=(
                    f"Libro de recepción, hoja {hoja}, renglón {fila}: GESTOR «{gestor}» "
                    f"(factura {getattr(glosa, 'factura', '') or '—'}, PN-65)."
                )[:1000],
            )
        )

    def _asignar(self, glosa, correo: Optional[str], gestor: str, hoja: str, fila: int, resumen):
        """El renglón idéntico que trae OTRO gestor: se le cambia el gestor (y queda
        anotado). Sin un usuario reconocido no se toca la asignación que había."""
        if not correo or glosa is None:
            return
        antes = glosa.auditor_email or ""
        if antes.strip().lower() == correo.strip().lower():
            return
        glosa.auditor_email = correo
        glosa.gestor_nombre = gestor
        self._anotar_asignacion(glosa, antes, gestor, hoja, fila, resumen)

    def procesar_excel(self, contenido: bytes) -> ResumenImportacion:
        """Procesa el archivo Excel completo (múltiples hojas).

        Detecta automáticamente el tipo de cada hoja:
          • "RECEPCION"  — hojas INICIAL/RATIFICADA con encabezados de gestor+factura.
          • "CONCEPTOS"  — hojas I/R del DGH con columnas FacturaCartera.* y
                           ListadoConceptos.* (detalle por concepto).
          • "SALTAR"     — hoja vacía o sin columnas reconocibles.

        Orden garantizado: primero RECEPCION (crea/actualiza GlosaRecord),
        después CONCEPTOS (upsert sobre glosas existentes). Así los conceptos
        siempre encuentran su glosa padre. Conceptos huérfanos se reportan.
        """
        resumen = ResumenImportacion()
        try:
            wb = load_workbook(BytesIO(contenido), data_only=True, read_only=True)
        except Exception as e:
            resumen.errores.append(f"Archivo Excel inválido: {e}")
            return resumen

        hojas_disponibles = wb.sheetnames if wb.sheetnames else []
        if not hojas_disponibles:
            resumen.errores.append("El archivo no tiene hojas")
            return resumen

        hoy = datetime.now()

        # Clasificar hojas por tipo antes de procesar
        plan: list[tuple[str, str, int, dict]] = []  # (tipo, nombre, fila_header, indices)
        for nombre_hoja in hojas_disponibles:
            try:
                ws = wb[nombre_hoja]
            except KeyError:
                continue  # adorno: el nombre sale de wb.sheetnames: la hoja siempre está

            # Escaneo rápido de los primeros 5 encabezados para detectar tipo.
            # CONCEPTOS gana si aparecen columnas ListadoConceptos.*;
            # RECEPCION si aparecen factura+vence o factura+fecha_recepcion.
            # Ventana amplia (20 filas): los export reales del DGH ponen
            # una fila título ("ENTREGA GLOSA INICIAL") + filas de
            # formato/banner antes del encabezado real. Con max_filas=5 el
            # encabezado de la hoja INICIAL quedaba fuera de la ventana y
            # la hoja se descartaba entera → las glosas INICIAL (las
            # nuevas) NO se importaban. Las filas de datos no matchean ≥3
            # alias de encabezado, así que ampliar es seguro.
            fila_h_rec, idx_rec = _buscar_fila_encabezado(
                ws, max_filas=20, mapa=COLUMN_ALIASES, min_aciertos=3
            )
            fila_h_con, idx_con = _buscar_fila_encabezado(
                ws, max_filas=20, mapa=CONCEPTO_COLS, min_aciertos=4
            )

            # PN-45 (18-11-2026): la hoja DEVOLUCIONES no es una hoja de glosas.
            # Se reconoce por su fecha («FECHA NOTIFICACION DEVOLUCION») o por
            # su nombre. La hoja INICIAL trae la columna «DEVOLUCION S/N», pero
            # ni esa fecha ni ese nombre: no se confunde.
            fila_h_dev, idx_dev = _buscar_fila_encabezado(
                ws, max_filas=20, mapa=DEVOLUCION_COLS, min_aciertos=3
            )
            es_de_devoluciones = (
                bool(idx_dev)
                and "factura" in idx_dev
                and (
                    "fecha_notificacion" in idx_dev or "DEVOLUC" in _normalizar(nombre_hoja).upper()
                )
            )

            if idx_con and "concepto_codigo" in idx_con and "factura" in idx_con:
                plan.append(("CONCEPTOS", nombre_hoja, fila_h_con, idx_con))
            elif es_de_devoluciones:
                plan.append(("DEVOLUCIONES", nombre_hoja, fila_h_dev, idx_dev))
            elif idx_rec and {"factura", "vence"}.issubset(set(idx_rec.keys())):
                plan.append(("RECEPCION", nombre_hoja, fila_h_rec, idx_rec))
            else:
                detectadas = sorted(set((idx_rec or {}).keys()))
                faltan = sorted({"factura", "vence"} - set(detectadas))
                resumen.hojas_descartadas.append(
                    {
                        "hoja": nombre_hoja,
                        "columnas_detectadas": detectadas,
                        "columnas_faltantes": faltan,
                    }
                )
                resumen.errores.append(
                    f"Hoja '{nombre_hoja}' descartada: no se reconocieron "
                    f"las columnas mínimas (faltan: "
                    f"{', '.join(faltan) or 'encabezados no mapeables'}). "
                    f"Detectadas: {', '.join(detectadas) or 'ninguna'}."
                )
                logger.warning(
                    f"Hoja '{nombre_hoja}' sin columnas reconocibles — saltando (faltan: {faltan})"
                )

        # Procesar RECEPCION primero, CONCEPTOS después
        plan.sort(key=lambda p: 0 if p[0] == "RECEPCION" else 1)

        total_procesadas = 0
        for tipo, nombre_hoja, fila_header, indices in plan:
            ws = wb[nombre_hoja]
            # 24-10-2026: si la hoja de recepción no trae la columna del valor,
            # el aviso dice qué encabezados se leyeron (se leen antes de abrir
            # el recorrido de las filas).
            encabezados_sin_valor = None
            if tipo == "RECEPCION" and "valor_glosa" not in indices:
                encabezados_sin_valor = _textos_de_fila(ws, fila_header)
            # Re-iterar desde la fila siguiente al encabezado detectado
            filas = ws.iter_rows(values_only=True)
            for _ in range(fila_header):
                try:
                    next(filas)
                except StopIteration:
                    break
            # 13-11-2026: los avisos nombran la fila del Excel. El export del
            # DGH trae un título encima del encabezado, y la cuenta empezaba
            # siempre en 2: la primera glosa (fila 3) salía como «fila 2».
            primera_fila = fila_header + 1

            hoja_es_ratificada = (
                "RATIFIC" in (nombre_hoja or "").upper() or nombre_hoja.strip().upper() == "R"
            )

            if tipo == "RECEPCION":
                logger.info(
                    f"Procesando hoja '{nombre_hoja}' como RECEPCION "
                    f"{'(RATIFICADAS)' if hoja_es_ratificada else '(INICIALES)'}"
                )
                self._procesar_filas_hoja(
                    filas=filas,
                    indices=indices,
                    resumen=resumen,
                    hoy=hoy,
                    hoja_es_ratificada=hoja_es_ratificada,
                    nombre_hoja=nombre_hoja,
                    encabezados_sin_valor=encabezados_sin_valor,
                    primera_fila=primera_fila,
                )
            elif tipo == "DEVOLUCIONES":
                logger.info(f"Procesando hoja '{nombre_hoja}' como DEVOLUCIONES (no son glosas)")
                self._procesar_filas_devoluciones(
                    filas=filas,
                    indices=indices,
                    resumen=resumen,
                    nombre_hoja=nombre_hoja,
                    primera_fila=primera_fila,
                )
            else:  # CONCEPTOS
                logger.info(
                    f"Procesando hoja '{nombre_hoja}' como CONCEPTOS "
                    f"{'(RATIFICADOS)' if hoja_es_ratificada else '(INICIALES)'}"
                )
                self._procesar_filas_conceptos(
                    filas=filas,
                    indices=indices,
                    resumen=resumen,
                    nombre_hoja=nombre_hoja,
                    primera_fila=primera_fila,
                )
            total_procesadas += 1

        if total_procesadas == 0:
            resumen.errores.append(
                "Ninguna hoja tiene columnas reconocibles. El parser busca hojas "
                "tipo RECEPCION (con FACTURA+VENCE) o CONCEPTOS (con ListadoConceptos.*)."
            )
        # PN-45 (18-11-2026): lo que el libro trae que NO es glosa, dicho una vez.
        for aviso in (resumen.aviso_de_devoluciones(), resumen.aviso_de_marcadas_en_glosas()):
            if aviso:
                resumen.advertencias.append(aviso)
        # PN-65 (20-11-2026): lo que no cuadra de la asignación, dicho una vez.
        for aviso in (resumen.aviso_de_sin_gestor(), resumen.aviso_de_varios_gestores()):
            if aviso:
                resumen.advertencias.append(aviso)

        # Las hojas de resumen (INICIAL/RATIFICADA) no traen la causal: esa vive
        # en las hojas de detalle, que se leen después. Acá, ya con todo dentro,
        # se completa el plan de cada glosa con su causal real — que es lo que
        # convierte «causal por clasificar» en «Soportes: relacione los que SÍ
        # están en el expediente». 20-08-2026.
        try:
            self._completar_planes_con_causal(resumen)
        except Exception as e:  # noqa: BLE001 - el resumen vale igual sin esto
            logger.warning(f"No se pudo completar el plan con las causales: {e}")
        return resumen

    def _completar_planes_con_causal(self, resumen) -> None:
        """Rellena la causal en el plan de cada glosa del resumen.

        Se toma la causal del concepto de MÁS VALOR: si una factura viene
        glosada por soportes y por tarifa, la que manda para saber cómo
        trabajarla es la que tiene más plata detrás.
        """
        from app.models.db import ConceptoGlosaRecord, GlosaRecord

        ids = list(resumen.glosas_ids_todas or [])
        if not ids:
            return
        conceptos = (
            self.db.query(ConceptoGlosaRecord).filter(ConceptoGlosaRecord.glosa_id.in_(ids)).all()
        )
        # glosa_id -> causal del concepto de más valor
        mayor: dict[int, tuple[float, str]] = {}
        for c in conceptos:
            cod = (getattr(c, "codigo_glosa", "") or "").strip()
            if not cod:
                continue
            val = float(getattr(c, "valor_objetado", 0) or 0)
            if val >= mayor.get(c.glosa_id, (-1.0, ""))[0]:
                mayor[c.glosa_id] = (val, cod)

        # factura -> causal, para encontrarlas desde `por_gestor`
        por_factura: dict[str, str] = {}
        # factura -> médica que lleva la glosa (columna PROFESIONAL(MEDICO) del
        # Excel). Se saca de la MISMA consulta que ya se está haciendo: no hay
        # una segunda vuelta a la base.
        medico_por_factura: dict[str, str] = {}
        for g in self.db.query(GlosaRecord).filter(GlosaRecord.id.in_(ids)).all():
            dato = mayor.get(g.id)
            clave_fac = str(g.factura).strip().upper() if g.factura else ""
            if dato and clave_fac:
                por_factura[clave_fac] = dato[1]
            if clave_fac and getattr(g, "profesional_medico", None):
                medico_por_factura[clave_fac] = str(g.profesional_medico).strip()

        for glosas in (resumen.por_gestor or {}).values():
            for item in glosas:
                clave_fac = str(item.get("factura") or "").strip().upper()
                cod = por_factura.get(clave_fac)
                if not cod:
                    # AQUÍ ES DONDE SE PIERDE LA CAUSAL, y hasta hoy se seguía
                    # de largo sin decir nada. En el export real del hospital
                    # esto pasó en 59 de 135 glosas — el 44 %.
                    # Sin causal el motor redacta a ciegas: contesta la forma
                    # cuando la glosa era de fondo, o alega soportes cuando lo
                    # que objetaron fue la tarifa. No se puede arreglar desde
                    # el código —el dato no viene en el archivo— pero sí se
                    # puede dejar de importarlo en silencio.
                    resumen.registrar_sin_causal(
                        str(item.get("factura") or ""), str(item.get("entidad") or "")
                    )
                    continue
                item["causal"] = cod
                # LA MÉDICA NO SE PIERDE AL REHACER EL PLAN (25-08-2026).
                #
                # Acá el plan se vuelve a armar con la causal, y antes se le
                # pasaba `profesional_medico=None`: eso borraba el nombre que
                # SÍ se había leído del Excel unas líneas antes y que sí queda
                # guardado en la glosa.
                #
                # No era cosmético. El correo de recepción usa ese campo para
                # saber a qué doctora mandarle sus glosas: sin nombre, la lista
                # de médicas salía vacía y a las auditoras NO les llegaba nada.
                # Se vio el 25-08 con el lote de 117 glosas: los seis gestores
                # recibieron su correo y las tres médicas no, aunque doce
                # glosas venían marcadas «Mixta» o «Medico» con su nombre en la
                # columna PROFESIONAL(MEDICO).
                item["plan"] = _plan_de(
                    codigo_glosa=cod,
                    tipo_glosa=item.get("tipo_glosa"),
                    dias_restantes=_dias_desde_texto(item.get("vence")),
                    dias_radicacion=None,
                    estado=item.get("estado"),
                    valor=item.get("valor"),
                    profesional_medico=medico_por_factura.get(clave_fac),
                )
                # No se pierden los avisos que ya se habían calculado con los
                # datos de la hoja de resumen (días de radicación, médico).
                previos = [a for a in (item.get("_avisos_previos") or [])]
                for a in previos:
                    if a not in item["plan"]["avisos"]:
                        item["plan"]["avisos"].append(a)

    def _procesar_filas_hoja(
        self,
        filas,
        indices: dict,
        resumen: "ResumenImportacion",
        hoy: datetime,
        hoja_es_ratificada: bool,
        nombre_hoja: str,
        encabezados_sin_valor: list[str] | None = None,
        primera_fila: int = 2,
    ):
        """Procesa las filas de una hoja individual.

        ``primera_fila`` es el número que tiene en el Excel la primera fila de
        datos (la que sigue al encabezado), para que los avisos la nombren
        como el auditor la ve en el archivo.
        """
        # 24-10-2026: la hoja se acepta con que traiga FACTURA y VENCE, y la
        # columna del valor solo se reconoce si se llama «VALOR GLOSA» o
        # «VALOR». Con «VALOR GLOSA INICIAL», «VR GLOSA» o «VALOR OBJETADO»
        # todas las glosas entraban en $0, se mandaban a la IA (cada dictamen
        # cuesta) y la pantalla decía «Importación completada». No se agregan
        # nombres de columna a ciegas: se avisa, una vez por hoja, y esas
        # glosas no van a la IA hasta que el archivo llegue con su valor.
        sin_valor = "valor_glosa" not in indices
        en_cero = 0  # glosas de esta hoja que quedaron en $0
        conservaron = 0  # ya guardadas con su valor, que el archivo no cambia
        pos_aviso_hoja = len(resumen.errores)
        for num_fila, fila in enumerate(filas, start=primera_fila):
            if all(c is None or str(c).strip() == "" for c in fila):
                continue

            def _get(key: str):
                i = indices.get(key)
                return fila[i] if i is not None and i < len(fila) else None

            try:
                entidad_raw = _fix_mojibake(str(_get("entidad") or "").strip())
                entidad = entidad_raw.upper()
                factura = str(_get("factura") or "").strip()
                if not entidad or not factura:
                    # Antes: skip silencioso → el usuario veía total=0 sin
                    # saber por qué. Ahora se reporta (salvo fila vacía,
                    # ya filtrada arriba).
                    falta = []
                    if not entidad:
                        falta.append("ENTIDAD/EPS")
                    if not factura:
                        falta.append("FACTURA")
                    resumen.registrar_omitida(
                        num_fila,
                        f"sin {' y '.join(falta)}",
                    )
                    continue

                # Fase 2b: movido tal cual a `_hoja_los_datos_de_la_fila`. Lo que algún camino no crea va y vuelve
                # como no existía (`_NO_EXISTE`).
                _hoja_0 = _hoja_los_datos_de_la_fila(
                    _get=_get,
                    entidad=entidad,
                    factura=factura,
                    nombre_hoja=nombre_hoja,
                    num_fila=num_fila,
                    resumen=resumen,
                    self=self,
                )
                auditor_email_asignado = _hoja_0["auditor_email_asignado"]
                consecutivo = _hoja_0["consecutivo"]
                devolucion = _hoja_0["devolucion"]
                eps_canonica = _hoja_0["eps_canonica"]
                eps_codigo = _hoja_0["eps_codigo"]
                fecha_dgh = _hoja_0["fecha_dgh"]
                fecha_entrega = _hoja_0["fecha_entrega"]
                fecha_rad = _hoja_0["fecha_rad"]
                fecha_rec = _hoja_0["fecha_rec"]
                fecha_vence = _hoja_0["fecha_vence"]
                gestor = _hoja_0["gestor"]
                observacion_tecnico = _hoja_0["observacion_tecnico"]
                profesional_medico = _hoja_0["profesional_medico"]
                radicado_info = _hoja_0["radicado_info"]
                referencia = _hoja_0["referencia"]
                tecnico_recepcion = _hoja_0["tecnico_recepcion"]
                tipo_glosa_excel = _hoja_0["tipo_glosa_excel"]
                valor = _hoja_0["valor"]

                if fecha_vence is None or fecha_rec is None:
                    resumen.errores.append(f"Fila {num_fila}: fechas VENCE/RECEPCION inválidas")
                    continue
                # Fase 2b: movido tal cual a `_hoja_plazos_estado_y_campos`. Lo que algún camino no crea va y vuelve
                # como no existía (`_NO_EXISTE`).
                _hoja_1 = _hoja_plazos_estado_y_campos(
                    _get=_get,
                    auditor_email_asignado=auditor_email_asignado,
                    consecutivo=consecutivo,
                    devolucion=devolucion,
                    entidad=entidad,
                    eps_canonica=eps_canonica,
                    eps_codigo=eps_codigo,
                    factura=factura,
                    fecha_dgh=fecha_dgh,
                    fecha_entrega=fecha_entrega,
                    fecha_rad=fecha_rad,
                    fecha_rec=fecha_rec,
                    fecha_vence=fecha_vence,
                    gestor=gestor,
                    hoja_es_ratificada=hoja_es_ratificada,
                    hoy=hoy,
                    nombre_hoja=nombre_hoja,
                    num_fila=num_fila,
                    observacion_tecnico=observacion_tecnico,
                    profesional_medico=profesional_medico,
                    radicado_info=radicado_info,
                    referencia=referencia,
                    resumen=resumen,
                    self=self,
                    sin_valor=sin_valor,
                    tecnico_recepcion=tecnico_recepcion,
                    tipo_glosa_excel=tipo_glosa_excel,
                    valor=valor,
                )
                aviso_valor = _hoja_1["aviso_valor"]
                campos = _hoja_1["campos"]
                con_texto_fijo = _hoja_1["con_texto_fijo"]
                correo_antes = _hoja_1["correo_antes"]
                dias_plazo = _hoja_1["dias_plazo"]
                dias_restantes = _hoja_1["dias_restantes"]
                dias_transcurridos = _hoja_1["dias_transcurridos"]
                es_extemporanea = _hoja_1["es_extemporanea"]
                existente = _hoja_1["existente"]
                ratificada = _hoja_1["ratificada"]
                ratificada_al_motor = _hoja_1["ratificada_al_motor"]
                semaforo = _hoja_1["semaforo"]
                if _hoja_1["estado"] is not _NO_EXISTE:
                    estado = _hoja_1["estado"]
                if _hoja_1["numero_radicado_real"] is not _NO_EXISTE:
                    numero_radicado_real = _hoja_1["numero_radicado_real"]
                if _hoja_1["requiere_ia"] is not _NO_EXISTE:
                    requiere_ia = _hoja_1["requiere_ia"]
                if existente:
                    # Detectar duplicado exacto (misma factura+consecutivo+valor+fecha)
                    # P-92 (09-12-2026): tampoco es duplicado si cambió la FECHA
                    # RADICACION o la FECHA DOCUMENTO DGH, las dos que cuentan el
                    # plazo para glosar. Antes la fila con solo esas fechas
                    # corregidas se saltaba como repetida y la corrección no entraba.
                    es_duplicado_exacto = (
                        abs(float(existente.valor_objetado or 0) - float(valor)) < 0.01
                        and (existente.fecha_recepcion == fecha_rec)
                        and ((existente.consecutivo_dgh or "") == (consecutivo or ""))
                        and not fechas_del_plazo_cambiaron(existente, fecha_rad, fecha_dgh)
                    )
                    if es_duplicado_exacto:
                        # PN-65: el renglón idéntico que trae otro gestor sí cambia
                        # la asignación (antes se saltaba entero).
                        self._asignar(
                            existente,
                            auditor_email_asignado,
                            gestor,
                            nombre_hoja,
                            num_fila,
                            resumen,
                        )
                        resumen.duplicadas += 1
                        resumen.duplicadas_detalle.append(
                            {
                                "fila": num_fila,
                                "factura": factura,
                                "consecutivo_dgh": consecutivo,
                                "valor": valor,
                                "glosa_existente_id": existente.id,
                                "motivo": (
                                    "Misma factura + consecutivo + valor + fecha recepción"
                                    " (y las mismas fechas de radicación y del DGH)"
                                ),
                            }
                        )
                        if existente.id is not None:
                            resumen.glosas_ids_todas.append(existente.id)
                        if sin_valor:
                            en_cero += 1  # duplicada con $0: ya estaba en $0
                        if aviso_valor:  # idéntica: el valor guardado es el del archivo
                            resumen.errores.append(aviso_valor)
                        continue
                    # Fase 2b: movido tal cual a `_hoja_actualizar_la_que_ya_estaba`. Lo que algún camino no crea va y vuelve
                    # como no existía (`_NO_EXISTE`).
                    _hoja_2 = _hoja_actualizar_la_que_ya_estaba(
                        campos=campos,
                        con_texto_fijo=con_texto_fijo,
                        correo_antes=correo_antes,
                        dias_transcurridos=dias_transcurridos,
                        es_extemporanea=es_extemporanea,
                        existente=existente,
                        fecha_dgh=fecha_dgh,
                        fecha_rad=fecha_rad,
                        gestor=gestor,
                        nombre_hoja=nombre_hoja,
                        num_fila=num_fila,
                        ratificada=ratificada,
                        ratificada_al_motor=ratificada_al_motor,
                        resumen=resumen,
                        self=self,
                        sin_valor=sin_valor,
                        valor=valor,
                        estado=locals().get("estado", _NO_EXISTE),
                        requiere_ia=locals().get("requiere_ia", _NO_EXISTE),
                    )
                    valor = _hoja_2["valor"]
                    if _hoja_2["estado"] is not _NO_EXISTE:
                        estado = _hoja_2["estado"]
                    if _hoja_2["requiere_ia"] is not _NO_EXISTE:
                        requiere_ia = _hoja_2["requiere_ia"]
                else:
                    nueva = GlosaRecord(**campos)
                    if con_texto_fijo:
                        _calificar_el_texto_fijo(nueva)
                    self.db.add(nueva)
                    self.db.flush()  # asignar nueva.id antes del commit final
                    resumen.creadas += 1
                    if nueva.id is not None:
                        if requiere_ia:
                            resumen.glosas_ids_para_auto_responder.append(nueva.id)
                        resumen.glosas_ids_todas.append(nueva.id)

                if sin_valor:
                    if abs(valor) < 0.005:
                        en_cero += 1
                    else:
                        conservaron += 1
                # Fase 2b: movido tal cual a `_hoja_contar_la_fila`. Lo que algún camino no crea va y vuelve
                # como no existía (`_NO_EXISTE`).
                _hoja_3 = _hoja_contar_la_fila(
                    aviso_valor=aviso_valor,
                    consecutivo=consecutivo,
                    dias_plazo=dias_plazo,
                    dias_restantes=dias_restantes,
                    dias_transcurridos=dias_transcurridos,
                    eps_canonica=eps_canonica,
                    factura=factura,
                    fecha_entrega=fecha_entrega,
                    fecha_vence=fecha_vence,
                    gestor=gestor,
                    profesional_medico=profesional_medico,
                    resumen=resumen,
                    semaforo=semaforo,
                    tipo_glosa_excel=tipo_glosa_excel,
                    valor=valor,
                    estado=locals().get("estado", _NO_EXISTE),
                    numero_radicado_real=locals().get("numero_radicado_real", _NO_EXISTE),
                )

            except Exception as e:
                # Ronda 30: sanear la sesión — un flush fallido la deja
                # envenenada y TODAS las filas siguientes (y el commit final)
                # fallan, perdiendo el lote entero.
                try:
                    self.db.rollback()
                except Exception:
                    pass  # adorno: deshacer lo que ya falló; el error de la fila queda abajo en el resumen y en el registro
                resumen.errores.append(f"Fila {num_fila}: {e}")
                logger.warning(f"Error procesando fila {num_fila}: {e}")
                continue

        if sin_valor:
            aviso = _aviso_hoja_sin_valor(
                nombre_hoja, encabezados_sin_valor or [], en_cero, conservaron
            )
            if aviso:
                # Primero el aviso de la hoja, antes de los de sus filas: es la
                # causa de todo lo demás.
                resumen.errores.insert(pos_aviso_hoja, aviso)
                logger.warning(
                    f"Hoja '{nombre_hoja}' sin columna VALOR GLOSA — {en_cero} glosas en $0, "
                    f"{conservaron} conservaron su valor; ninguna va a la IA"
                )

        try:
            self.db.commit()
        except Exception as e:
            logger.error(f"Error guardando importación: {e}")
            self.db.rollback()
            resumen.errores.append(f"Error al guardar: {e}")

        return resumen

    def _procesar_filas_devoluciones(
        self,
        filas,
        indices: dict,
        resumen: "ResumenImportacion",
        nombre_hoja: str,
        primera_fila: int = 2,
    ):
        """La hoja DEVOLUCIONES del libro de Cartera (PN-45, 18-11-2026).

        Cada fila es una factura que la entidad devolvió. No es una glosa: no
        se guarda en la bandeja ni se le arma respuesta. Se anota en el resumen,
        con su fila del Excel, para que la importación diga cuántas son."""
        for num_fila, fila in enumerate(filas, start=primera_fila):
            if all(c is None or str(c).strip() == "" for c in fila):
                continue

            def _get(key: str):
                i = indices.get(key)
                return fila[i] if i is not None and i < len(fila) else None

            factura = str(_get("factura") or "").strip()
            if not _solo_cifras_de_factura(factura):
                continue
            notificada = _a_fecha(_get("fecha_notificacion"))
            vence = _a_fecha(_get("vence"))
            resumen.registrar_devolucion(
                hoja=nombre_hoja,
                fila=num_fila,
                factura=factura,
                consecutivo=str(_get("consecutivo_dgh") or "").strip(),
                entidad=_fix_mojibake(str(_get("entidad") or "").strip()),
                gestor=str(_get("gestor") or "").strip().upper(),
                valor_factura=_a_float(_get("valor_factura")),
                fecha_notificacion=notificada.date().isoformat() if notificada else None,
                vence=vence.date().isoformat() if vence else None,
            )

    def _procesar_filas_conceptos(
        self,
        filas,
        indices: dict,
        resumen: "ResumenImportacion",
        nombre_hoja: str,
        primera_fila: int = 2,
    ):
        """Procesa hoja de conceptos (I/R del DGH).

        Cada fila = 1 concepto asociado a una factura+consecutivo DGH. Se hace
        upsert contra la tabla ``conceptos_glosa`` usando ``ListadoConceptos.Oid``
        como clave de idempotencia. La glosa padre debe existir (cargada antes
        desde INICIAL/RATIFICADA); si no, el concepto se reporta como huérfano.

        Sin el Oid (la exportación del DGH de una sola factura no lo trae), el
        concepto que ya está en la glosa se reconoce por su huella
        (``huella_del_concepto``): se actualiza en vez de repetirlo. Cada concepto
        guardado se toma una sola vez por hoja, así dos renglones iguales del mismo
        archivo siguen siendo dos conceptos (02-12-2026).
        """
        # Fase 2b: movido tal cual a `_conceptos_la_cache_y_lo_tomado`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _conceptos_1 = _conceptos_la_cache_y_lo_tomado(
            self=self,
        )
        _MISS = _conceptos_1["_MISS"]
        _el_que_ya_esta = _conceptos_1["_el_que_ya_esta"]
        _logged_facturas = _conceptos_1["_logged_facturas"]
        _padre_cache = _conceptos_1["_padre_cache"]
        _tomar = _conceptos_1["_tomar"]

        for num_fila, fila in enumerate(filas, start=primera_fila):
            if all(c is None or str(c).strip() == "" for c in fila):
                continue

            def _get(key: str):
                i = indices.get(key)
                return fila[i] if i is not None and i < len(fila) else None

            try:
                factura = str(_get("factura") or "").strip()
                consecutivo = str(_get("consecutivo") or "").strip()
                raw_codigo = str(_get("concepto_codigo") or "").strip().upper()
                oid = str(_get("concepto_oid") or "").strip()
                if not factura or not raw_codigo:
                    # Sin factura+código no es un concepto válido. El
                    # 'Consecutivo' puede venir vacío: exports DGH/PowerQuery
                    # del DMBUG ponen el consecutivo solo en la cabecera y
                    # dejan vacías las 277 filas de detalle por concepto.
                    # En ese caso el match a la glosa padre cae a "factura
                    # sola" (fallback 2 más abajo).
                    continue

                nombre_glosa = _fix_mojibake(str(_get("concepto_nombre") or "").strip())

                # PN-45 (18-11-2026): el renglón de una DEVOLUCIÓN (hoja D:
                # «Factura_Devuelta», causal DE1601, DE5601…) no es el concepto
                # de una glosa. Antes salía como «huérfano» o, peor, se le
                # colgaba a la glosa más reciente de esa factura, y la IA lo
                # contestaba como si fuera una glosa. Es la causal de la
                # devolución: se anota con ella.
                if es_concepto_de_devolucion(str(_get("estado_dgh") or ""), raw_codigo):
                    resumen.registrar_causal_de_devolucion(
                        factura, consecutivo, raw_codigo, nombre_glosa
                    )
                    continue

                # Ronda 50 (Bug #4): distinguir código Syscafe numérico del
                # canónico Res. 2284/2023. Si viene puramente numérico (ej.
                # "423"), lo guardamos como codigo_syscafe y derivamos el
                # canónico desde el nombre del concepto. Si viene canónico
                # (TA0201, SO0101...), lo dejamos donde está.
                codigo_syscafe = None
                codigo_glosa = raw_codigo
                if raw_codigo.isdigit():
                    codigo_syscafe = raw_codigo
                    codigo_glosa = _inferir_codigo_canonico(nombre_glosa) or raw_codigo
                cups_codigo = str(_get("cups_codigo") or "").strip()
                cups_desc = _fix_mojibake(str(_get("cups_descripcion") or "").strip())
                centro_costo = _fix_mojibake(str(_get("centro_costo") or "").strip())
                observacion = _fix_mojibake(str(_get("concepto_observacion") or "").strip())
                valor_obj = _a_float(_get("concepto_valor"))

                # Buscar la glosa padre por factura + consecutivo.
                # Si no se encuentra con esa combinación exacta, intentar
                # fallback por solo FACTURA cuando el consecutivo del padre
                # esté vacío (caso típico: la hoja Recepción no tenía el
                # campo "consecutivo dgh" pero la hoja I/R sí lo trae).
                # En ese caso, completamos el consecutivo del padre con el
                # de esta fila — así el resto de la metadata (NIT, valor
                # factura, tercero, fecha objecion) sí se llena.
                _ck = (factura, consecutivo)
                glosa_padre = _padre_cache.get(_ck, _MISS)
                if glosa_padre is _MISS:
                    # Match exacto solo si la fila trae consecutivo. Si viene
                    # vacío (export DGH del DMBUG: cabecera tiene consec, las
                    # filas de detalle no), salteamos al fallback factura-sola.
                    glosa_padre = None
                    if consecutivo:
                        glosa_padre = (
                            self.db.query(GlosaRecord)
                            .filter(
                                GlosaRecord.factura == factura,
                                GlosaRecord.consecutivo_dgh == consecutivo,
                            )
                            .first()
                        )
                    if not glosa_padre and consecutivo:
                        # Fallback 1: factura + consecutivo NULL (parent
                        # creado sin consecutivo). Se lo seteamos ahora.
                        glosa_padre = (
                            self.db.query(GlosaRecord)
                            .filter(
                                GlosaRecord.factura == factura,
                                (GlosaRecord.consecutivo_dgh.is_(None))
                                | (GlosaRecord.consecutivo_dgh == ""),
                            )
                            .order_by(GlosaRecord.id.desc())
                            .first()
                        )
                        if glosa_padre:
                            glosa_padre.consecutivo_dgh = consecutivo
                            if factura not in _logged_facturas:
                                _logged_facturas.add(factura)
                                logger.info(
                                    f"[I/R] Fallback match: glosa_id={glosa_padre.id} "
                                    f"factura={factura} sin consecutivo previo, "
                                    f"se le asigna {consecutivo}"
                                )
                    if not glosa_padre:
                        # Fallback 2: factura sola (la más reciente). Si
                        # tiene consecutivo distinto, asumimos misma glosa
                        # y logueamos la divergencia (una vez por factura).
                        glosa_padre = (
                            self.db.query(GlosaRecord)
                            .filter(GlosaRecord.factura == factura)
                            .order_by(GlosaRecord.id.desc())
                            .first()
                        )
                        if glosa_padre:
                            prev_consec = glosa_padre.consecutivo_dgh
                            if prev_consec and prev_consec != consecutivo:
                                if factura not in _logged_facturas:
                                    _logged_facturas.add(factura)
                                    logger.warning(
                                        f"[I/R] Divergencia consecutivo factura={factura}: "
                                        f"BD tiene '{prev_consec}', I/R trae '{consecutivo}'. "
                                        f"Vinculando igual y conservando el de BD."
                                    )
                            elif not prev_consec and consecutivo:
                                # Solo sobrescribir si la fila TRAE consecutivo.
                                # No pisar con cadena vacía cuando el export
                                # del DGH dejó el campo en blanco.
                                glosa_padre.consecutivo_dgh = consecutivo
                    # Flush para que la asignación de consecutivo sea
                    # visible a queries siguientes; cachear el resultado
                    # (incluido None = huérfano) para no re-resolver.
                    if glosa_padre is not None:
                        try:
                            self.db.flush()
                        except Exception as e_flush:  # noqa: BLE001
                            # Se dice (28-11-2026): el error vuelve al guardar el lote.
                            logger.warning(
                                f"[I/R] factura={factura}: no se pudo guardar el consecutivo "
                                f"de la glosa del libro: {e_flush}"
                            )
                    _padre_cache[_ck] = glosa_padre
                if not glosa_padre:
                    resumen.conceptos_huerfanos.append(
                        {
                            "fila": num_fila,
                            "hoja": nombre_hoja,
                            "factura": factura,
                            "consecutivo_dgh": consecutivo,
                            "codigo_glosa": codigo_glosa,
                            "cups": cups_codigo,
                            "valor": valor_obj,
                            "motivo": "No existe glosa con esa FACTURA (carga primero INICIAL/RATIFICADA)",
                        }
                    )
                    continue

                # Extra: completar metadatos de la glosa padre desde la hoja I/R
                # (saldo, valor factura, NIT) si venían vacíos de INICIAL/RATIFICADA.
                if _get("saldo_factura") is not None and not glosa_padre.saldo_factura:
                    glosa_padre.saldo_factura = _a_float(_get("saldo_factura"))
                if _get("valor_factura") is not None and not glosa_padre.valor_factura:
                    glosa_padre.valor_factura = _a_float(_get("valor_factura"))
                nit = str(_get("tercero_nit") or "").strip()
                if nit and not glosa_padre.tercero_nit:
                    glosa_padre.tercero_nit = nit
                # Nombre corto de la entidad (desde Tercero.NombreCompletoNA).
                # Limpiar trailing spaces y _x000D_ via _fix_mojibake.
                nombre_corto = _fix_mojibake(str(_get("tercero_nombre") or "").strip())
                if nombre_corto and not getattr(glosa_padre, "tercero_nombre", None):
                    glosa_padre.tercero_nombre = nombre_corto
                fecha_obj = _a_fecha(_get("fecha_objecion"))
                if fecha_obj and not glosa_padre.fecha_objecion_eps:
                    glosa_padre.fecha_objecion_eps = fecha_obj

                # Upsert del concepto por OID (idempotente)
                concepto_existente = None
                if oid:
                    concepto_existente = (
                        self.db.query(ConceptoGlosaRecord)
                        .filter(ConceptoGlosaRecord.oid_dgh == oid)
                        .first()
                    )
                if concepto_existente is None:
                    # 02-12-2026: sin el Oid, o con uno que el motor todavía no tiene
                    # (llega el libro de siempre después de la exportación de una
                    # factura), el concepto que ya está en la glosa con la misma huella.
                    concepto_existente = _el_que_ya_esta(
                        glosa_padre.id,
                        huella_del_concepto(codigo_glosa, cups_codigo, centro_costo, valor_obj),
                        solo_sin_oid=bool(oid),
                    )

                campos = dict(
                    glosa_id=glosa_padre.id,
                    oid_dgh=oid or None,
                    consecutivo_dgh=consecutivo,
                    factura=factura,
                    codigo_glosa=codigo_glosa,
                    codigo_syscafe=codigo_syscafe,
                    nombre_glosa=nombre_glosa or None,
                    cups_codigo=cups_codigo or None,
                    cups_descripcion=cups_desc or None,
                    centro_costo=centro_costo or None,
                    valor_objetado=valor_obj,
                    observacion_eps=observacion or None,
                )

                if concepto_existente:
                    for k, v in campos.items():
                        # 02-12-2026: el renglón que no trae el Oid o el consecutivo
                        # no le borra al concepto los que ya tiene.
                        if k in ("oid_dgh", "consecutivo_dgh") and not v:
                            continue
                        setattr(concepto_existente, k, v)
                    resumen.conceptos_actualizados += 1
                    _tomar(concepto_existente)
                else:
                    nuevo = ConceptoGlosaRecord(**campos)
                    self.db.add(nuevo)
                    resumen.conceptos_creados += 1
                    _tomar(nuevo)
                resumen.conceptos_facturas.add(factura)

            except Exception as e:
                resumen.errores.append(f"[Conceptos {nombre_hoja}] Fila {num_fila}: {e}")
                logger.warning(f"Error procesando concepto fila {num_fila}: {e}")
                continue

        # Fase 2b: movido tal cual a `_conceptos_el_texto_de_cada_glosa_y_guardar`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _conceptos_2 = _conceptos_el_texto_de_cada_glosa_y_guardar(
            _padre_cache=_padre_cache,
            resumen=resumen,
            self=self,
        )
