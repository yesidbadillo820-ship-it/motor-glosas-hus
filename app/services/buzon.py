"""El buzón del motor como centro de control (06-11-2026).

Yesid, 06-11-2026:
- «Cada bot debe poder reportar sus hallazgos utilizando una estructura común»;
- «Quiero que el buzón agrupe problemas repetidos y permita identificar cuáles
  requieren una corrección del código, cuáles son errores del archivo y cuáles
  requieren intervención humana. No quiero 30 incidencias separadas cuando todas
  tienen una misma causa raíz»;
- «Quiero que el buzón me permita pasar de una incidencia a una tarea técnica de
  mejora, con seguimiento de su solución y verificación».

EL BUZÓN ES EL QUE YA EXISTÍA: la tabla `sugerencias` (R369), donde el equipo
reporta fallos e ideas. No se crea uno paralelo. Una incidencia es una fila con
tipo INCIDENCIA y origen BOT, y los campos de abajo.

UNA INCIDENCIA = UNA CAUSA RAÍZ = UNA REGLA DE UN BOT. Su `huella` es la del bot y
la regla. Las 50 FA1305 «no habilitado» de MUTUAL son una sola incidencia con 50
ocurrencias. Las 107 vencidas de 13 entidades, otra, con el detalle por entidad.
Si otra corrida encuentra lo mismo, se actualiza la misma fila; no nace otra.

EL SEGUIMIENTO, SIN QUE NADIE LO HAGA A MANO:
- ABIERTA o EN_REVISION: cada corrida le pone las ocurrencias de hoy;
- RESUELTA (la marca una persona) y vuelve a aparecer: se reabre y lo anota;
- RESUELTA, y una corrida posterior con alguna de sus entidades ya no la
  encuentra: queda VERIFICADA, con la fecha y el proceso que lo comprobó;
- DESCARTADA: se queda así, pero anota que sigue apareciendo.
Una tarea de mejora (`es_tarea`) es una incidencia que alguien decidió arreglar
en el código; sigue el mismo camino hasta VERIFICADA.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from app.core.tz import ahora_utc
from app.models.db import SugerenciaRecord

TIPO_INCIDENCIA = "INCIDENCIA"
ORIGEN_BOT = "BOT"
ABIERTA, EN_REVISION, RESUELTA, DESCARTADA, VERIFICADA = (
    "ABIERTA",
    "EN_REVISION",
    "RESUELTA",
    "DESCARTADA",
    "VERIFICADA",
)
ESTADOS = (ABIERTA, EN_REVISION, RESUELTA, DESCARTADA, VERIFICADA)
ABIERTOS = (ABIERTA, EN_REVISION)
CATEGORIAS = ("ARCHIVO", "HUMANA", "CODIGO")
GRAVEDADES = ("ALTA", "MEDIA", "BAJA")
_ORDEN_GRAVEDAD = {g: n for n, g in enumerate(GRAVEDADES)}
# Lo que se guarda del detalle de una incidencia: con un libro de 4.000
# conceptos, una regla podría anotar miles. Lo que no cabe se dice (`no_cabe`).
MAX_OCURRENCIAS_GUARDADAS = 400


def huella(bot: str, regla: str) -> str:
    return hashlib.sha1(f"{bot}|{regla}".encode("utf-8")).hexdigest()[:16]


@dataclass
class Incidencia:
    """La estructura común con la que cualquier bot reporta (Yesid: identificador,
    entidad, factura, tipo, descripción, evidencia, bot, gravedad, recomendación,
    estado y fecha). Cada ocurrencia: entidad, factura, consecutivo, valor,
    detalle y evidencia (hoja y fila, o la foto del portal)."""

    bot: str
    regla: str
    titulo: str
    tipo: str
    categoria: str
    gravedad: str
    recomendacion: str
    ocurrencias: list[dict[str, Any]] = field(default_factory=list)

    @property
    def huella(self) -> str:
        return huella(self.bot, self.regla)

    def entidades(self) -> list[str]:
        return sorted({o.get("entidad") or "SIN ENTIDAD" for o in self.ocurrencias})


def agrupar(hallazgos: Iterable[Any], reglas: dict[str, Any], bot: str) -> list[Incidencia]:
    """Los hallazgos de una corrida, una incidencia por regla."""
    por_regla: dict[str, Incidencia] = {}
    for h in hallazgos:
        r = reglas[h.regla]
        inc = por_regla.get(r.id)
        if inc is None:
            inc = por_regla[r.id] = Incidencia(
                bot=bot,
                regla=r.id,
                titulo=r.titulo,
                tipo=r.tipo,
                categoria=r.categoria,
                gravedad=r.gravedad,
                recomendacion=r.recomendacion,
            )
        inc.ocurrencias.append(
            {
                "entidad": h.entidad,
                "factura": h.factura,
                "consecutivo": h.consecutivo,
                "valor": round(float(h.valor or 0), 2),
                "detalle": h.detalle,
                "evidencia": h.evidencia,
            }
        )
    return sorted(
        por_regla.values(), key=lambda i: (_ORDEN_GRAVEDAD.get(i.gravedad, 9), -len(i.ocurrencias))
    )


def _detalle(inc: Incidencia) -> dict[str, Any]:
    por_entidad: dict[str, dict[str, Any]] = defaultdict(lambda: {"ocurrencias": 0, "valor": 0.0})
    for o in inc.ocurrencias:
        e = por_entidad[o.get("entidad") or "SIN ENTIDAD"]
        e["ocurrencias"] += 1
        e["valor"] += o.get("valor") or 0
    guardadas = inc.ocurrencias[:MAX_OCURRENCIAS_GUARDADAS]
    return {
        "tipo": inc.tipo,
        "entidades": [
            {"entidad": k, "ocurrencias": v["ocurrencias"], "valor": round(v["valor"], 2)}
            for k, v in sorted(por_entidad.items(), key=lambda x: -x[1]["ocurrencias"])
        ],
        "ocurrencias": guardadas,
        "no_cabe": max(0, len(inc.ocurrencias) - len(guardadas)),
    }


def _descripcion(inc: Incidencia) -> str:
    n = len(inc.ocurrencias)
    entidades = inc.entidades()
    valor = sum(o.get("valor") or 0 for o in inc.ocurrencias)
    partes = [f"{n} caso(s)"]
    if len(entidades) == 1:
        partes.append(f"en {entidades[0]}")
    else:
        partes.append(f"en {len(entidades)} entidades")
    if valor:
        partes.append("por $ " + f"{round(valor):,}".replace(",", "."))
    return " ".join(partes) + "."


def _anotar(fila: SugerenciaRecord, texto: str) -> None:
    fila.nota_admin = ((fila.nota_admin or "").rstrip() + "\n" + texto).strip()


def _fecha(d: datetime) -> str:
    return d.strftime("%d/%m/%Y %H:%M")


def registrar(
    db: Session,
    *,
    incidencias: list[Incidencia],
    bot: str,
    reglas_que_corrieron: Iterable[str],
    entidades_revisadas: Iterable[str],
    proceso_id: Optional[int],
    proceso_codigo: str,
    usuario_email: str,
    pagina: Optional[str] = None,
    ahora: Optional[datetime] = None,
) -> dict[str, Any]:
    """Deja las incidencias de una corrida en el buzón y hace el seguimiento.
    No hace commit: lo hace quien llama, junto con el resto del proceso."""
    ahora = ahora or ahora_utc()
    cuenta = {
        "nuevas": 0,
        "actualizadas": 0,
        "reabiertas": 0,
        "siguen_descartadas": 0,
        "verificadas": 0,
    }
    ids: list[int] = []
    vistas = set()
    for inc in incidencias:
        h = inc.huella
        vistas.add(h)
        fila = (
            db.query(SugerenciaRecord)
            .filter(SugerenciaRecord.huella == h)
            .order_by(SugerenciaRecord.id.desc())
            .first()
        )
        entidades = inc.entidades()
        datos = {
            "titulo": inc.titulo[:200],
            "descripcion": _descripcion(inc),
            "categoria": inc.categoria,
            "gravedad": inc.gravedad,
            "recomendacion": inc.recomendacion,
            "entidad": entidades[0] if len(entidades) == 1 else f"Varias ({len(entidades)})",
            "factura": inc.ocurrencias[0].get("factura") if len(inc.ocurrencias) == 1 else None,
            "ocurrencias": len(inc.ocurrencias),
            "detalle_json": json.dumps(_detalle(inc), ensure_ascii=False),
            "proceso_id": proceso_id,
            "ultima_vez": ahora,
            "pagina": pagina,
        }
        if fila is None:
            fila = SugerenciaRecord(
                autor_email=usuario_email,
                autor_nombre="Motor de Glosas",
                autor_rol=ORIGEN_BOT,
                tipo=TIPO_INCIDENCIA,
                origen=ORIGEN_BOT,
                bot=bot,
                regla=inc.regla,
                huella=h,
                estado=ABIERTA,
                es_tarea=0,
                **datos,
            )
            db.add(fila)
            db.flush()
            cuenta["nuevas"] += 1
        else:
            for k, v in datos.items():
                setattr(fila, k, v)
            if fila.estado in (RESUELTA, VERIFICADA):
                fila.estado = ABIERTA
                fila.verificado_en = None
                _anotar(
                    fila,
                    f"[{_fecha(ahora)}] Volvió a aparecer en el proceso {proceso_codigo}: se reabrió.",
                )
                cuenta["reabiertas"] += 1
            elif fila.estado == DESCARTADA:
                cuenta["siguen_descartadas"] += 1
            else:
                cuenta["actualizadas"] += 1
        ids.append(fila.id)

    # La verificación: lo que estaba RESUELTO, la regla volvió a correr sobre
    # alguna de sus entidades y ya no lo encontró.
    revisadas = set(entidades_revisadas)
    for regla in set(reglas_que_corrieron):
        h = huella(bot, regla)
        if h in vistas:
            continue
        for fila in db.query(SugerenciaRecord).filter(
            SugerenciaRecord.huella == h, SugerenciaRecord.estado == RESUELTA
        ):
            try:
                antes = {
                    e["entidad"] for e in json.loads(fila.detalle_json or "{}").get("entidades", [])
                }
            except (ValueError, TypeError):
                antes = set()
            if antes and not (antes & revisadas):
                continue  # esta corrida no miró ninguna de sus entidades: no prueba nada
            fila.estado = VERIFICADA
            fila.verificado_en = ahora
            _anotar(
                fila,
                f"[{_fecha(ahora)}] Verificada: el proceso {proceso_codigo} ya no la encontró.",
            )
            cuenta["verificadas"] += 1
    return {**cuenta, "ids": ids}


# ── Lo que ve y hace la coordinación ───────────────────────────────────────


def como_dict(s: SugerenciaRecord, con_detalle: bool = False) -> dict[str, Any]:
    try:
        detalle = json.loads(s.detalle_json) if s.detalle_json else None
    except (ValueError, TypeError):
        detalle = None
    if detalle and not con_detalle:
        detalle = {**detalle, "ocurrencias": detalle.get("ocurrencias", [])[:20]}
    return {
        "id": s.id,
        "creado_en": s.creado_en.isoformat() if s.creado_en else None,
        "ultima_vez": s.ultima_vez.isoformat() if s.ultima_vez else None,
        "tipo": s.tipo,
        "origen": s.origen or "HUMANO",
        "titulo": s.titulo,
        "descripcion": s.descripcion,
        "categoria": s.categoria,
        "gravedad": s.gravedad,
        "entidad": s.entidad,
        "factura": s.factura,
        "bot": s.bot,
        "regla": s.regla,
        "ocurrencias": s.ocurrencias or 1,
        "recomendacion": s.recomendacion,
        "estado": s.estado,
        "es_tarea": bool(s.es_tarea),
        "proceso_id": s.proceso_id,
        "pagina": s.pagina,
        "autor_email": s.autor_email,
        "autor_nombre": s.autor_nombre,
        "nota_admin": s.nota_admin,
        "resuelto_en": s.resuelto_en.isoformat() if s.resuelto_en else None,
        "resuelto_por": s.resuelto_por,
        "verificado_en": s.verificado_en.isoformat() if s.verificado_en else None,
        "detalle": detalle,
    }


def listar(
    db: Session,
    *,
    estado: Optional[str] = None,
    categoria: Optional[str] = None,
    gravedad: Optional[str] = None,
    origen: Optional[str] = None,
    solo_tareas: bool = False,
    limite: int = 200,
) -> list[dict[str, Any]]:
    q = db.query(SugerenciaRecord)
    if estado == "ABIERTOS":
        q = q.filter(SugerenciaRecord.estado.in_(ABIERTOS))
    elif estado in ESTADOS:
        q = q.filter(SugerenciaRecord.estado == estado)
    if categoria in CATEGORIAS:
        q = q.filter(SugerenciaRecord.categoria == categoria)
    if gravedad in GRAVEDADES:
        q = q.filter(SugerenciaRecord.gravedad == gravedad)
    if origen == ORIGEN_BOT:
        q = q.filter(SugerenciaRecord.origen == ORIGEN_BOT)
    elif origen == "HUMANO":
        q = q.filter((SugerenciaRecord.origen.is_(None)) | (SugerenciaRecord.origen != ORIGEN_BOT))
    if solo_tareas:
        q = q.filter(SugerenciaRecord.es_tarea == 1)
    filas = q.order_by(SugerenciaRecord.id.desc()).limit(max(1, min(int(limite), 500))).all()
    filas.sort(
        key=lambda s: (
            0 if s.estado in ABIERTOS else 1,
            _ORDEN_GRAVEDAD.get(s.gravedad or "", 3),
            -((s.ultima_vez or s.creado_en).timestamp() if (s.ultima_vez or s.creado_en) else 0),
        )
    )
    return [como_dict(s) for s in filas]


def resumen(db: Session) -> dict[str, Any]:
    """Los indicadores del buzón: lo abierto, por categoría y gravedad."""
    filas = db.query(
        SugerenciaRecord.estado,
        SugerenciaRecord.categoria,
        SugerenciaRecord.gravedad,
        SugerenciaRecord.origen,
        SugerenciaRecord.es_tarea,
    ).all()
    abiertas = [f for f in filas if f.estado in ABIERTOS]
    return {
        "total": len(filas),
        "abiertas": len(abiertas),
        "por_estado": {e: sum(1 for f in filas if f.estado == e) for e in ESTADOS},
        "abiertas_por_categoria": {
            c: sum(1 for f in abiertas if f.categoria == c) for c in CATEGORIAS
        },
        "abiertas_por_gravedad": {
            g: sum(1 for f in abiertas if f.gravedad == g) for g in GRAVEDADES
        },
        "abiertas_de_personas": sum(1 for f in abiertas if f.origen != ORIGEN_BOT),
        "tareas_abiertas": sum(1 for f in abiertas if f.es_tarea),
        "verificadas": sum(1 for f in filas if f.estado == VERIFICADA),
    }


class CambioInvalido(ValueError):
    """El cambio no se puede hacer: el mensaje se le muestra a la persona."""


def cambiar_estado(
    db: Session, fila: SugerenciaRecord, estado: str, nota: Optional[str], usuario_email: str
) -> None:
    estado = (estado or "").upper()
    if estado not in ESTADOS:
        raise CambioInvalido("Ese estado no existe en el buzón.")
    nota = (nota or "").strip()
    if estado in (RESUELTA, DESCARTADA, VERIFICADA) and len(nota) < 4:
        raise CambioInvalido(
            "Para resolver, descartar o verificar, escriba en la nota qué se hizo o por qué."
        )
    ahora = ahora_utc()
    fila.estado = estado
    if estado in (RESUELTA, DESCARTADA):
        fila.resuelto_en = ahora
        fila.resuelto_por = usuario_email
    if estado == VERIFICADA:
        fila.verificado_en = ahora
    if nota:
        _anotar(fila, f"[{_fecha(ahora)}] {usuario_email} → {estado}: {nota}")


def convertir_en_tarea(
    db: Session, fila: SugerenciaRecord, nota: Optional[str], usuario_email: str
) -> None:
    if fila.es_tarea:
        raise CambioInvalido("Esa incidencia ya es una tarea de mejora.")
    ahora = ahora_utc()
    fila.es_tarea = 1
    if fila.estado == ABIERTA:
        fila.estado = EN_REVISION
    _anotar(
        fila,
        f"[{_fecha(ahora)}] {usuario_email} la volvió tarea de mejora"
        + (f": {nota.strip()}" if (nota or "").strip() else "."),
    )
