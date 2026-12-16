"""Cómo va cada factura en el portal de su entidad (06-11-2026, entrega 2).

Yesid, 06-11-2026:
- el sistema debe distinguir «Preparado, En revisión, Pendiente de autorización,
  En ejecución, Enviado, Enviado parcialmente, Bloqueado por el portal, Error,
  Pendiente de comprobación»;
- «No declares enviada una factura sin evidencia verificable»;
- «La decisión "Enviar sin Nota de Ajuste" debe quedar registrada por factura,
  con usuario, fecha y hora. No debe heredarse automáticamente a otras facturas».

DE DÓNDE SALE CADA ESTADO (nada de aquí envía ni decide; solo anota):
- Al encolar el robot (la tarjeta de Bots o «Subir Excel»): EN_REVISION si es la
  revisión previa, EN_EJECUCION si llena o envía. Si envía, quién lo autorizó,
  cuándo y si autorizó «Enviar sin Nota de Ajuste» (`al_encolar`).
- Al terminar, lo que el robot le dice al motor (`aplicar_resultado`): el estado de
  cada factura, con su explicación, y lo que encontró, que va al buzón con la
  estructura común (`buzon.registrar_por_factura`). Llega directo del robot
  (`POST /entrada-unica/agente/resultados`) o, si eso falló, en la última línea
  `RESULTADO_BOT …` del registro del trabajo (`al_terminar`).
- Si el trabajo termina sin decir nada de una factura, o se cancela
  (`cerrar_sin_resultado`): la que se estaba enviando queda PENDIENTE_DE_COMPROBACION
  (no se sabe si salió: se mira en el portal), y la que se estaba revisando vuelve
  a como estaba, o queda en ERROR si el robot se cayó.

ENVIADA SOLO CON EVIDENCIA (G-48): el robot solo dice OK después de ver el aviso
del portal y guardar su foto. Si aun así llega «enviada» sin evidencia, aquí se
anota PENDIENTE_DE_COMPROBACION. Y una revisión posterior que ya no encuentra la
factura pendiente en el portal no le quita el «enviada» que tenía con su prueba.

La historia de cada factura va en `audit_log` (tabla «envios_factura»); la del
proceso de «Subir Excel» que la pidió, en su propio historial.
"""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from app.core.logging_utils import logger
from app.core.tz import a_utc, ahora_utc
from app.models.db import (
    AuditLogRecord,
    EnvioFacturaRecord,
    ProcesoEntradaRecord,
    TrabajoBotRecord,
)
from app.services import buzon
from app.services.bots_hus import _es_si

TABLA = "envios_factura"
MARCA = "RESULTADO_BOT"
# Los 9 estados que pidió Yesid, con su nombre en pantalla y su color.
ESTADOS: dict[str, tuple[str, str]] = {
    "PREPARADA": ("Preparada", "gris"),
    "EN_REVISION": ("En revisión", "morado"),
    "PENDIENTE_DE_AUTORIZACION": ("Pendiente de autorización", "ambar"),
    "EN_EJECUCION": ("En ejecución", "azul"),
    "ENVIADA": ("Enviada", "verde"),
    "ENVIADA_PARCIALMENTE": ("Enviada parcialmente", "teal"),
    "BLOQUEADA_POR_EL_PORTAL": ("Bloqueada por el portal", "rojo"),
    "ERROR": ("Error", "rojo"),
    "PENDIENTE_DE_COMPROBACION": ("Pendiente de comprobación", "ambar"),
}
ENVIADAS = ("ENVIADA", "ENVIADA_PARCIALMENTE")
# Los bots que dicen cómo quedó cada factura, y la entidad de cada uno.
BOTS_CON_ESTADO: dict[str, str] = {"mutual-responder": "MUTUAL SER EPS"}
ABIERTOS = ("PENDIENTE", "RECLAMADO")
# La evidencia que sube el robot: el PDF del aviso del portal.
MAX_EVIDENCIA_BYTES = 15 * 1024 * 1024

_EXPLICACION_EN_COLA = {
    "revisar": "Revisión previa en cola: el robot la abre en Zona Ser y la lee sin llenar ni enviar.",
    "llenar": "En cola para llenarla en Zona Ser, sin enviar.",
    "enviar": "Envío autorizado, en cola: el robot la llena, la envía y guarda el aviso del portal.",
    "cerrar": "Envío autorizado, en cola: el robot solo elige el código y la envía (ya estaba llena).",
}


class ResultadoInvalido(ValueError):
    """Lo que llegó del robot no tiene la forma esperada."""


def carpeta() -> Path:
    """Dónde guarda el motor los libros de «Subir Excel» y las evidencias. Va en
    `data/` (fuera de git, así que el autodespliegue no la borra). Las pruebas la
    cambian con ENTRADA_UNICA_DIR."""
    propia = os.environ.get("ENTRADA_UNICA_DIR")
    return (
        Path(propia) if propia else Path(__file__).resolve().parents[2] / "data" / "entrada_unica"
    )


def factura_canonica(factura: str) -> str:
    """HUS572027, 572027 y HUS0000572027 son la misma: HUS0000572027."""
    digitos = re.sub(r"\D", "", factura or "")
    return f"HUS{int(digitos):010d}" if digitos else (factura or "").strip().upper()


def _modo(parametros: dict[str, Any]) -> str:
    if _es_si(parametros.get("revisar")):
        return "revisar"
    if _es_si(parametros.get("solo_finalizar")):
        return "cerrar"
    return "enviar" if _es_si(parametros.get("finalizar")) else "llenar"


def facturas_pedidas(parametros: dict[str, Any]) -> list[str]:
    """Las facturas que se le pidieron al robot, si se saben al encolar (con «todas»
    o una lista TXT se saben cuando el robot termina)."""
    if str(parametros.get("solo") or "").strip():
        crudas = [str(parametros["solo"])]
    else:
        crudas = str(parametros.get("facturas") or "").split(",")
    vistas: list[str] = []
    for f in crudas:
        if f.strip() and factura_canonica(f) not in vistas:
            vistas.append(factura_canonica(f))
    return vistas


def _evento(
    db: Session, fila: EnvioFacturaRecord, accion: str, detalle: str, email: str, rol: str = ""
) -> None:
    db.add(
        AuditLogRecord(
            usuario_email=email or "motor",
            usuario_rol=rol or "",
            accion=accion,
            tabla=TABLA,
            registro_id=fila.id,
            campo=fila.factura,
            detalle=detalle[:1900],
        )
    )


def _evento_del_proceso(
    db: Session, proceso_id: Optional[int], accion: str, detalle: str, email: str
) -> None:
    if not proceso_id or db.get(ProcesoEntradaRecord, proceso_id) is None:
        return
    db.add(
        AuditLogRecord(
            usuario_email=email or "motor",
            usuario_rol="",
            accion=accion,
            tabla="procesos_entrada",
            registro_id=proceso_id,
            detalle=detalle[:1000],
        )
    )


def _fila(db: Session, factura: str, entidad: str) -> EnvioFacturaRecord:
    return _fila_y_si_es_nueva(db, factura, entidad)[0]


def _fila_y_si_es_nueva(db: Session, factura: str, entidad: str) -> tuple[EnvioFacturaRecord, bool]:
    fila = db.query(EnvioFacturaRecord).filter(EnvioFacturaRecord.factura == factura).first()
    if fila is not None:
        return fila, False
    fila = EnvioFacturaRecord(factura=factura, entidad=entidad, estado="EN_REVISION", en_curso=0)
    db.add(fila)
    db.flush()
    return fila, True


def _nombre(estado: str) -> str:
    return ESTADOS.get(estado, (estado, ""))[0]


# ── Al encolar ─────────────────────────────────────────────────────────────


def al_encolar(
    db: Session,
    trabajo: TrabajoBotRecord,
    parametros: dict[str, Any],
    usuario: Any,
    *,
    proceso_id: Optional[int] = None,
) -> list[str]:
    """Anota en cada factura pedida que el robot la tiene en cola, y si es un envío,
    quién lo autorizó, cuándo y si autorizó «Enviar sin Nota de Ajuste». No hace
    commit. Devuelve las facturas anotadas."""
    entidad = BOTS_CON_ESTADO.get(trabajo.bot_id)
    if not entidad:
        return []
    modo = _modo(parametros)
    envia = modo in ("enviar", "cerrar")
    sin_nota = envia and _es_si(parametros.get("sin_nota_de_ajuste"))
    estado = "EN_REVISION" if modo == "revisar" else "EN_EJECUCION"
    try:
        proceso_id = proceso_id or (
            int(parametros["proceso"]) if parametros.get("proceso") else None
        )
    except (TypeError, ValueError):
        proceso_id = None
    ahora = ahora_utc()
    email = getattr(usuario, "email", "") or ""
    facturas = facturas_pedidas(parametros)
    for factura in facturas:
        fila, nueva = _fila_y_si_es_nueva(db, factura, entidad)
        # Cómo estaba antes de esta cola (si ya estaba en otra, lo de antes de esa).
        antes = None if nueva else (fila.estado if fila.en_curso == 0 else fila.estado_anterior)
        fila.estado_anterior = antes
        fila.estado = estado
        fila.en_curso = 1
        fila.explicacion = _EXPLICACION_EN_COLA[modo]
        fila.bot_id = trabajo.bot_id
        fila.trabajo_id = trabajo.id
        if proceso_id:
            fila.proceso_id = proceso_id
        if envia:
            fila.autorizado_por = email
            fila.autorizado_en = ahora
            fila.sin_nota_de_ajuste = 1 if sin_nota else 0
        fila.actualizado_en = ahora
        detalle = f"{_nombre(antes) if antes else 'Nueva'} → {_nombre(estado)}. Trabajo #{trabajo.id} ({modo}), pedido por {email}."
        if envia:
            detalle += f" {email} autorizó el envío de esta factura el {_fecha(ahora)}."
            if sin_nota:
                detalle += " Autorizó también «Enviar sin Nota de Ajuste» si el portal la pide, solo para esta factura."
        _evento(
            db,
            fila,
            "AUTORIZADO" if envia else "ENCOLADO",
            detalle,
            email,
            getattr(usuario, "rol", "") or "",
        )
    return facturas


# ── Al terminar ────────────────────────────────────────────────────────────


def extraer_resultado(registro: str) -> Optional[dict[str, Any]]:
    """La última línea `RESULTADO_BOT {…}` del registro de un trabajo, o None."""
    for linea in reversed((registro or "").splitlines()):
        texto = linea.strip()
        if not texto.startswith(MARCA):
            continue
        try:
            datos = json.loads(texto[len(MARCA) :].strip())
        except ValueError:
            return None
        return (
            datos if isinstance(datos, dict) and isinstance(datos.get("facturas"), list) else None
        )
    return None


def _trabajo_en_curso(db: Session, bot_id: str) -> Optional[TrabajoBotRecord]:
    return (
        db.query(TrabajoBotRecord)
        .filter(TrabajoBotRecord.bot_id == bot_id, TrabajoBotRecord.estado == "RECLAMADO")
        .order_by(TrabajoBotRecord.id.desc())
        .first()
    )


def _numero(valor: Any) -> float:
    try:
        return float(valor or 0)
    except (TypeError, ValueError):
        return 0.0


#: El estado de la factura que deja radicadas sus glosas (P-192): enviada completa.
#: «Enviada parcialmente» no: alguna glosa quedó sin su respuesta en el portal.
ENVIADA_COMPLETA = "ENVIADA"

#: Cuántas facturas se buscan en una sola consulta (las mismas que en POR_VENCER).
FACTURAS_POR_CONSULTA = 100


def _dejar_radicadas_sus_glosas(
    db: Session, enviadas: dict[str, list[str]], cuando: datetime, donde: str, email: str
) -> int:
    """P-192 (Yesid, 09-12-2026, G-73: «Sí, cuando quedó enviada completa»).

    El envío de MUTUAL por «Subir Excel» avisa por factura. Si la factura quedó
    «Enviada» completa, con la foto del aviso del portal, sus glosas quedan
    radicadas ante la entidad con esa fecha, como cuando el robot de «Radicar
    respuestas en portales» confirma una. Así salen del reloj de los plazos y la
    cifra de las contestadas a tiempo las cuenta.

    `enviadas` es {factura: fotos del aviso}. Las glosas se buscan de una vez, por
    tandas, y no una consulta por factura. No toca la que ya estaba radicada (su
    fecha vale, como en `confirmar_radicada`), ni la cerrada o la copia oculta. No
    hace commit. Devuelve cuántas dejó."""
    from sqlalchemy import or_

    from app.models.db import GlosaRecord
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services.bandeja_glosas import en_juego
    from app.services.radicacion_eps import ESTADO_GLOSA_RADICADA, esta_radicada_ante_la_entidad

    # Se busca por el número sin los ceros de adelante: así termina la factura guardada.
    finales = sorted({n for n in (re.sub(r"\D", "", f).lstrip("0") for f in enviadas) if n})
    candidatas: list[GlosaRecord] = []
    for desde in range(0, len(finales), FACTURAS_POR_CONSULTA):
        tanda = finales[desde : desde + FACTURAS_POR_CONSULTA]
        candidatas += (
            db.query(GlosaRecord)
            .filter(or_(*[GlosaRecord.factura.like(f"%{n}") for n in tanda]))
            .filter(_NO_OCULTA_POR_DUPLICADA)
            .filter(en_juego())
            .order_by(GlosaRecord.id.asc())
            .all()
        )
    dejadas = 0
    for g in candidatas:
        # «…1570942» también termina en «570942»: se compara la factura entera.
        factura = factura_canonica(g.factura or "")
        if factura not in enviadas or esta_radicada_ante_la_entidad(g):
            continue
        foto = (
            ", ".join(Path(e.replace("\\", "/")).name for e in enviadas[factura]) or "la del aviso"
        )
        antes = g.workflow_state or ""
        g.workflow_state = ESTADO_GLOSA_RADICADA
        if g.radicado_en is None:
            g.radicado_en = cuando
        g.nota_workflow = (
            f"Radicada: la factura quedó enviada completa en el portal ({donde}); foto: {foto}"
        )[:500]
        db.add(
            AuditLogRecord(
                usuario_email=email[:200],
                usuario_rol="AGENTE_PC",
                accion="MARCAR_RADICADA",
                tabla="historial",
                registro_id=g.id,
                campo="workflow_state",
                valor_anterior=antes[:500] or None,
                valor_nuevo=ESTADO_GLOSA_RADICADA,
                detalle=(
                    f"La factura {factura} quedó enviada completa en el portal: la glosa queda "
                    f"radicada ante {g.eps or 'la entidad'} con la foto del aviso ({foto}). P-192."
                )[:1000],
            )
        )
        dejadas += 1
    return dejadas


def aplicar_resultado(
    db: Session,
    payload: dict[str, Any],
    *,
    trabajo: Optional[TrabajoBotRecord] = None,
    donde: str = "",
) -> dict[str, Any]:
    """Lo que el robot dijo de cada factura: su estado, su explicación y lo que
    encontró (al buzón). No hace commit."""
    if not isinstance(payload, dict):
        raise ResultadoInvalido("El resultado del robot no es un objeto.")
    bot = str(payload.get("bot") or "")
    entidad = BOTS_CON_ESTADO.get(bot)
    if not entidad:
        raise ResultadoInvalido(f"El bot «{bot}» no lleva estado por factura.")
    items = payload.get("facturas")
    if not isinstance(items, list) or not all(
        isinstance(i, dict) and i.get("factura") for i in items
    ):
        raise ResultadoInvalido("El resultado del robot no trae la lista de facturas.")
    trabajo = trabajo or _trabajo_en_curso(db, bot)
    donde = donde or (f"el trabajo #{trabajo.id} del robot" if trabajo else "el robot")
    email = (trabajo.pedido_por if trabajo else "") or "robot"
    ahora = ahora_utc()
    cuenta: Counter[str] = Counter()
    enviadas_completas: dict[str, list[str]] = {}
    por_proceso: dict[int, list[str]] = {}
    reglas_por_factura: dict[str, list[str]] = {}
    for item in items:
        factura = factura_canonica(str(item["factura"]))
        reglas_por_factura[factura] = [str(r) for r in (item.get("reglas") or [])]
        fila = _fila(db, factura, entidad)
        antes = fila.estado
        estado = str(item.get("estado") or "ERROR")
        if estado not in ESTADOS or estado == "EN_EJECUCION":
            estado = "ERROR"
        explicacion = str(item.get("explicacion") or "")[:600]
        evidencia = [str(e) for e in (item.get("evidencia") or []) if e]
        if estado in ENVIADAS and not evidencia:
            estado = "PENDIENTE_DE_COMPROBACION"
            explicacion = (
                "El robot dijo que la envió pero no dejó la foto del aviso: mírela en Zona Ser."
            )
        conserva = bool(fila.enviada_en) and item.get("regla") == "FACTURA_NO_ENCONTRADA"
        if conserva:
            # Ya no está pendiente en el portal porque ya se envió: se queda enviada.
            estado = fila.estado_anterior if fila.estado_anterior in ENVIADAS else "ENVIADA"
            fila.explicacion = (
                f"Enviada con la foto del aviso del portal ({_fecha(fila.enviada_en)}). La "
                "revisión de después ya no la encuentra pendiente en el portal."
            )
            _evento(
                db,
                fila,
                "RESULTADO",
                f"{donde}: el portal ya no la tiene pendiente. Se queda «{_nombre(estado)}», con la "
                f"evidencia del {_fecha(fila.enviada_en)}.",
                email,
            )
        else:
            fila.explicacion = explicacion
            fila.detalle = str(item.get("detalle") or "")[:1000]
            if int(_numero(item.get("glosas"))) > 0:
                fila.glosas = int(_numero(item.get("glosas")))
                fila.llenadas = int(_numero(item.get("llenadas")))
                fila.bloqueadas = int(_numero(item.get("bloqueadas")))
            if _numero(item.get("valor")) > 0:
                fila.valor = _numero(item.get("valor"))
            if evidencia:
                fila.evidencia_json = json.dumps(evidencia, ensure_ascii=False)
            if estado in ENVIADAS:
                fila.enviada_en = ahora
            if estado == ENVIADA_COMPLETA and evidencia:
                enviadas_completas[factura] = evidencia
            if isinstance(item.get("sin_nota_de_ajuste"), dict):
                fila.sin_nota_json = json.dumps(item["sin_nota_de_ajuste"], ensure_ascii=False)
            detalle = f"{donde}: {_nombre(antes)} → {_nombre(estado)}. {explicacion}"
            if evidencia:
                detalle += (
                    " Evidencia: "
                    + ", ".join(Path(e.replace("\\", "/")).name for e in evidencia)
                    + "."
                )
            if isinstance(item.get("sin_nota_de_ajuste"), dict):
                quien = item["sin_nota_de_ajuste"]
                detalle += (
                    f" Se escogió «Enviar sin Nota de Ajuste» (usuario de Windows "
                    f"{quien.get('usuario', '?')}, {quien.get('hora', '?')})."
                )
            _evento(db, fila, "RESULTADO", detalle, email)
        fila.estado = estado
        fila.en_curso = 0
        fila.bot_id = bot
        if trabajo is not None:
            fila.trabajo_id = trabajo.id
        fila.actualizado_en = ahora
        cuenta[estado] += 1
        if fila.proceso_id:
            por_proceso.setdefault(fila.proceso_id, []).append(f"{factura} → {_nombre(estado)}")

    # P-192: las glosas de las facturas que quedaron enviadas completas, todas de una vez.
    radicadas = _dejar_radicadas_sus_glosas(db, enviadas_completas, ahora, donde, email)

    incidencias = []
    for i in payload.get("incidencias") or []:
        if not isinstance(i, dict) or not i.get("regla"):
            continue
        ocurrencias = []
        for o in i.get("ocurrencias") or []:
            if isinstance(o, dict):
                ocurrencias.append(
                    {
                        "entidad": o.get("entidad") or entidad,
                        "factura": factura_canonica(str(o.get("factura") or "")),
                        "consecutivo": str(o.get("consecutivo") or ""),
                        "valor": round(_numero(o.get("valor")), 2),
                        "detalle": str(o.get("detalle") or "")[:300],
                        "evidencia": str(o.get("evidencia") or "")[:300],
                    }
                )
        if ocurrencias:
            incidencias.append(
                buzon.Incidencia(
                    bot=bot,
                    regla=str(i["regla"])[:60],
                    titulo=str(i.get("titulo") or i["regla"])[:200],
                    tipo=str(i.get("tipo") or "")[:40],
                    categoria=str(i.get("categoria") or "HUMANA")[:20],
                    gravedad=str(i.get("gravedad") or "MEDIA")[:10],
                    recomendacion=str(i.get("recomendacion") or "")[:1000],
                    ocurrencias=ocurrencias,
                )
            )
    proceso_id = next(iter(por_proceso), None)
    en_el_buzon = buzon.registrar_por_factura(
        db,
        incidencias=incidencias,
        bot=bot,
        reglas_por_factura=reglas_por_factura,
        donde=donde,
        usuario_email=email,
        proceso_id=proceso_id,
        pagina="/v2.html#/entrada",
        ahora=ahora,
    )
    for pid, cambios in por_proceso.items():
        _evento_del_proceso(
            db,
            pid,
            "ROBOT",
            f"{donde} ({payload.get('modo') or '?'}): " + "; ".join(cambios) + ".",
            email,
        )
    return {
        "facturas": len(items),
        "estados": dict(cuenta),
        "glosas_radicadas": radicadas,
        "buzon": {k: v for k, v in en_el_buzon.items() if k != "ids"},
    }


def cerrar_sin_resultado(
    db: Session, trabajo: TrabajoBotRecord, *, cancelado: bool = False
) -> list[str]:
    """Las facturas del trabajo de las que el robot no dijo nada. No hace commit."""
    filas = (
        db.query(EnvioFacturaRecord)
        .filter(EnvioFacturaRecord.trabajo_id == trabajo.id, EnvioFacturaRecord.en_curso == 1)
        .all()
    )
    ahora = ahora_utc()
    cerradas: list[str] = []
    fallo = (
        "se canceló"
        if cancelado
        else (
            "terminó sin decir cómo le fue"
            if trabajo.estado == "TERMINADO"
            else "se detuvo con un error"
        )
    )
    # Cancelado mientras seguía en la cola: el robot nunca empezó y no se tocó nada.
    sin_empezar = cancelado and trabajo.reclamado_en is None
    for fila in filas:
        antes = fila.estado
        if antes == "EN_EJECUCION" and not sin_empezar:
            fila.estado = "PENDIENTE_DE_COMPROBACION"
            fila.explicacion = (
                f"El trabajo #{trabajo.id} {fallo} mientras la llenaba o la enviaba: no se sabe si "
                "salió. Mírela en Zona Ser antes de volver a enviarla."
            )
        elif fila.estado_anterior:
            fila.estado = fila.estado_anterior
            if sin_empezar:
                fila.explicacion = (
                    f"El trabajo #{trabajo.id} se canceló antes de empezar: no se tocó nada en el "
                    "portal. Sigue como estaba."
                )
            else:
                fila.explicacion = (
                    f"La revisión previa no terminó (el trabajo #{trabajo.id} {fallo}): sigue "
                    "como estaba."
                )
            if antes == "EN_EJECUCION":
                # Ese envío no ocurrió: su autorización queda en la historia, no en la fila.
                fila.autorizado_por = None
                fila.autorizado_en = None
                fila.sin_nota_de_ajuste = 0
        elif cancelado:
            _evento(
                db,
                fila,
                "CANCELADO",
                f"El trabajo #{trabajo.id} se canceló antes de empezar: no se tocó nada en el portal."
                if sin_empezar
                else f"El trabajo #{trabajo.id} se canceló: la revisión previa no terminó, y no "
                "escribe nada en el portal.",
                "motor",
            )
            db.delete(fila)
            cerradas.append(fila.factura)
            continue
        else:
            fila.estado = "ERROR"
            fila.explicacion = (
                f"La revisión previa no terminó: el trabajo #{trabajo.id} {fallo}. Mire su "
                "registro en «Bots»."
            )
        fila.en_curso = 0
        fila.actualizado_en = ahora
        _evento(
            db,
            fila,
            "SIN_RESULTADO",
            f"{_nombre(antes)} → {_nombre(fila.estado)}. {fila.explicacion}",
            "motor",
        )
        cerradas.append(fila.factura)
    if cerradas and not cancelado and trabajo.estado == "ERROR":
        titulo, tipo, categoria, gravedad, recomendacion = (
            "El robot de MUTUAL falló en una factura",
            "MOTOR",
            "CODIGO",
            "ALTA",
            "Hay que revisar el robot con el registro de la corrida y la foto del error.",
        )
        buzon.registrar_por_factura(
            db,
            incidencias=[
                buzon.Incidencia(
                    bot=trabajo.bot_id,
                    regla="ERROR_DEL_ROBOT",
                    titulo=titulo,
                    tipo=tipo,
                    categoria=categoria,
                    gravedad=gravedad,
                    recomendacion=recomendacion,
                    ocurrencias=[
                        {
                            "entidad": BOTS_CON_ESTADO.get(trabajo.bot_id, ""),
                            "factura": f,
                            "consecutivo": "",
                            "valor": 0,
                            "detalle": (trabajo.error or "El robot se detuvo sin decir qué pasó.")[
                                :300
                            ],
                            "evidencia": f"registro del trabajo #{trabajo.id}",
                        }
                        for f in cerradas
                    ],
                )
            ],
            bot=trabajo.bot_id,
            reglas_por_factura={f: ["ERROR_DEL_ROBOT"] for f in cerradas},
            donde=f"el trabajo #{trabajo.id} del robot",
            usuario_email=trabajo.pedido_por or "robot",
        )
    return cerradas


def al_terminar(db: Session, trabajo: TrabajoBotRecord, registro: str) -> None:
    """Gancho de `POST /bots/trabajos/{id}/finalizar`. Si el robot no alcanzó a
    avisar directo, se lee la línea del registro; lo que quede, se cierra."""
    if trabajo.bot_id not in BOTS_CON_ESTADO:
        return
    abiertas = (
        db.query(EnvioFacturaRecord)
        .filter(EnvioFacturaRecord.trabajo_id == trabajo.id, EnvioFacturaRecord.en_curso == 1)
        .count()
    )
    if abiertas:
        payload = extraer_resultado(registro)
        if payload and payload.get("bot") == trabajo.bot_id:
            try:
                aplicar_resultado(
                    db, payload, trabajo=trabajo, donde=f"el trabajo #{trabajo.id} del robot"
                )
            except ResultadoInvalido as e:
                logger.warning(
                    f"[ENVIOS] El registro del trabajo #{trabajo.id} trae un resultado que no sirve: {e}"
                )
    cerrar_sin_resultado(db, trabajo)
    db.commit()


def al_cancelar(db: Session, trabajo: TrabajoBotRecord) -> None:
    """Gancho de `POST /bots/{bot_id}/cancelar`."""
    if trabajo.bot_id not in BOTS_CON_ESTADO:
        return
    cerrar_sin_resultado(db, trabajo, cancelado=True)
    db.commit()


# ── La evidencia ───────────────────────────────────────────────────────────


def guardar_evidencia(
    db: Session, *, factura: str, nombre: str, contenido: bytes, bot: str = "mutual-responder"
) -> EnvioFacturaRecord:
    """Guarda en el motor el PDF del aviso del portal que sube el robot. No hace commit."""
    entidad = BOTS_CON_ESTADO.get(bot)
    if not entidad:
        raise ResultadoInvalido(f"El bot «{bot}» no lleva estado por factura.")
    if not contenido.startswith(b"%PDF-"):
        raise ResultadoInvalido("La evidencia tiene que ser el PDF del aviso del portal.")
    if len(contenido) > MAX_EVIDENCIA_BYTES:
        raise ResultadoInvalido("La evidencia pesa más de 15 MB.")
    factura = factura_canonica(factura)
    if not re.fullmatch(r"HUS\d{10}", factura):
        raise ResultadoInvalido("El número de factura no sirve.")
    fila = _fila(db, factura, entidad)
    limpio = (
        re.sub(r"[^A-Za-z0-9_.-]", "_", Path(nombre or "evidencia.pdf").name)[:120]
        or "evidencia.pdf"
    )
    destino = carpeta() / "evidencias" / factura / f"{ahora_utc():%Y%m%d_%H%M%S}_{limpio}"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(contenido)
    fila.evidencia_archivo = str(destino)
    fila.actualizado_en = ahora_utc()
    _evento(
        db,
        fila,
        "EVIDENCIA",
        f"El robot subió la evidencia del envío: {limpio} ({len(contenido):,} bytes).",
        "robot",
    )
    return fila


# ── Lo que ve la pantalla ──────────────────────────────────────────────────


def _fecha(d: Optional[datetime]) -> str:
    return a_utc(d).strftime("%d/%m/%Y %H:%M") + " (UTC)" if d else ""


def _iso(d: Optional[datetime]) -> Optional[str]:
    return a_utc(d).isoformat() if d else None


def por_facturas(db: Session, facturas: Iterable[str]) -> dict[str, EnvioFacturaRecord]:
    lista = sorted({factura_canonica(f) for f in facturas if f})
    filas: dict[str, EnvioFacturaRecord] = {}
    for i in range(0, len(lista), 500):
        for fila in db.query(EnvioFacturaRecord).filter(
            EnvioFacturaRecord.factura.in_(lista[i : i + 500])
        ):
            filas[fila.factura] = fila
    return filas


def trabajos_abiertos(db: Session, ids: Iterable[int]) -> dict[int, str]:
    """Los trabajos de la cola que siguen abiertos, con lo último que dijeron."""
    lista = sorted({i for i in ids if i})
    if not lista:
        return {}
    return {
        t.id: t.progreso or ""
        for t in db.query(TrabajoBotRecord.id, TrabajoBotRecord.progreso).filter(
            TrabajoBotRecord.id.in_(lista), TrabajoBotRecord.estado.in_(ABIERTOS)
        )
    }


def como_dict(fila: EnvioFacturaRecord, abiertos: dict[int, str]) -> dict[str, Any]:
    nombre, tono = ESTADOS.get(fila.estado, (fila.estado, "gris"))
    try:
        evidencia = json.loads(fila.evidencia_json or "[]")
    except ValueError:
        evidencia = []
    try:
        sin_nota = json.loads(fila.sin_nota_json) if fila.sin_nota_json else None
    except ValueError:
        sin_nota = None
    return {
        "id": fila.id,
        "factura": fila.factura,
        "entidad": fila.entidad,
        "estado": fila.estado,
        "nombre": nombre,
        "tono": tono,
        "explicacion": fila.explicacion or "",
        "detalle": fila.detalle or "",
        "glosas": fila.glosas or 0,
        "llenadas": fila.llenadas or 0,
        "bloqueadas": fila.bloqueadas or 0,
        "valor": fila.valor or 0,
        "en_curso": bool(fila.en_curso and fila.trabajo_id in abiertos),
        "progreso": abiertos.get(fila.trabajo_id, "") if fila.en_curso else "",
        "trabajo_id": fila.trabajo_id,
        "evidencia": [Path(str(e).replace("\\", "/")).name for e in evidencia],
        "evidencia_en_el_motor": bool(
            fila.evidencia_archivo and Path(fila.evidencia_archivo).is_file()
        ),
        "enviada_en": _iso(fila.enviada_en),
        "autorizado_por": fila.autorizado_por,
        "autorizado_en": _iso(fila.autorizado_en),
        "sin_nota_de_ajuste": bool(fila.sin_nota_de_ajuste),
        "sin_nota": sin_nota,
        "actualizado_en": _iso(fila.actualizado_en),
    }


def historial(db: Session, fila: EnvioFacturaRecord, limite: int = 50) -> list[dict[str, Any]]:
    eventos = (
        db.query(AuditLogRecord)
        .filter(AuditLogRecord.tabla == TABLA, AuditLogRecord.registro_id == fila.id)
        .order_by(AuditLogRecord.id.desc())
        .limit(limite)
        .all()
    )
    return [
        {
            "accion": e.accion,
            "quien": e.usuario_email,
            "cuando": _iso(e.timestamp),
            "detalle": e.detalle,
        }
        for e in eventos
    ]
