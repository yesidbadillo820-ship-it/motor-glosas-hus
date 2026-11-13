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
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from app.core.tz import TZ_BOGOTA, a_utc, ahora_utc
from app.models.db import SugerenciaRecord

TIPO_INCIDENCIA = "INCIDENCIA"
ORIGEN_BOT = "BOT"
#: Lo que reporta una persona con el bombillo. En la base queda sin origen.
ORIGEN_PERSONA = "HUMANO"
#: Cuántas filas trae la lista de una vez. Si hay más, la pantalla lo dice.
TOPE_DE_LA_LISTA = 200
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
#: «Lo reportó una persona»: sin origen, o cualquiera que no sea un bot.
DE_PERSONAS = (SugerenciaRecord.origen.is_(None)) | (SugerenciaRecord.origen != ORIGEN_BOT)
#: Los estados, como se le dicen a quien reportó.
ESTADO_EN_CLARO = {
    ABIERTA: "Abierta",
    EN_REVISION: "En revisión",
    RESUELTA: "Resuelta",
    DESCARTADA: "Descartada",
    VERIFICADA: "Verificada",
}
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
    """La hora del seguimiento, en la de Bogotá. Hasta el 10-11-2026 se escribía
    la UTC: lo que se marcó a las 10:19 a. m. decía «15:19»."""
    return a_utc(d).astimezone(TZ_BOGOTA).strftime("%d/%m/%Y %H:%M")


def _iso(d: Optional[datetime]) -> Optional[str]:
    """Para la pantalla, con su zona. La base (SQLite) devuelve la hora UTC sin
    zona, y el navegador la tomaba por hora local: en el PC, 5 horas corrida
    (el mismo arreglo del 24-10-2026 en la línea de tiempo)."""
    return a_utc(d).isoformat() if d else None


def anotar_cambio(
    fila: SugerenciaRecord,
    usuario_email: str,
    estado: str,
    nota: Optional[str],
    ahora: Optional[datetime] = None,
) -> None:
    """Deja en el seguimiento quién cambió el estado, cuándo y su nota, si la hay.
    Lo usan el buzón y la pantalla vieja de «Sugerencias»: la misma fila, la misma
    forma, y nunca se borra lo anterior."""
    nota = (nota or "").strip()
    _anotar(
        fila,
        f"[{_fecha(ahora or ahora_utc())}] {usuario_email} → {estado}"
        + (f": {nota}" if nota else ""),
    )


#: Un renglón del seguimiento como lo escribe `anotar_cambio`.
_RENGLON_DEL_SEGUIMIENTO = re.compile(
    r"^\[(?P<cuando>[^\]]+)\] (?P<quien>\S+) → (?P<estado>[A-Z_]+)(?:: (?P<nota>.*))?$"
)
#: Los demás renglones (los que anota un proceso): la fecha y lo que pasó.
_RENGLON_CON_FECHA = re.compile(r"^\[(?P<cuando>[^\]]+)\]\s*(?P<resto>.*)$")
_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def correos_del_seguimiento(nota_admin: Optional[str]) -> set[str]:
    """Los correos que nombra el seguimiento, en minúscula, para buscarles el
    nombre antes de mostrárselo a quien reportó."""
    correos: set[str] = set()
    for renglon in (nota_admin or "").splitlines():
        m = _RENGLON_DEL_SEGUIMIENTO.match(renglon.strip())
        if m:
            correos.add(m.group("quien").strip().lower())
        else:
            correos.update(c.lower() for c in _CORREO.findall(renglon))
    return correos


def seguimiento(
    nota_admin: Optional[str], nombres: Optional[dict[str, str]] = None
) -> list[dict[str, str]]:
    """El seguimiento de una fila, renglón por renglón, para mostrárselo a quien
    reportó: cuándo, qué pasó (en claro), quién por su nombre y la nota.

    13-11-2026 (PN-37): quien reportaba no volvía a saber nada de su reporte.
    `nombres` es correo → nombre; sin nombre no se muestra el correo (RF-02): se
    dice «el equipo». Lo que no tenga la forma de `anotar_cambio` (lo que anota
    un proceso, o «la volvió tarea de mejora») va como nota, con su fecha y con
    el nombre en lugar del correo.
    """
    nombres = nombres or {}

    def _quien(correo: str) -> str:
        return nombres.get(correo.strip().lower()) or "el equipo"

    pasos: list[dict[str, str]] = []
    for renglon in (nota_admin or "").splitlines():
        renglon = renglon.strip()
        if not renglon:
            continue
        m = _RENGLON_DEL_SEGUIMIENTO.match(renglon)
        if not m:
            f = _RENGLON_CON_FECHA.match(renglon)
            cuando, resto = (f.group("cuando"), f.group("resto")) if f else ("", renglon)
            pasos.append(
                {
                    "cuando": cuando,
                    "que_paso": "",
                    "quien": "",
                    "nota": _CORREO.sub(lambda c: _quien(c.group(0)), resto),
                }
            )
            continue
        estado = m.group("estado")
        pasos.append(
            {
                "cuando": m.group("cuando"),
                "que_paso": ESTADO_EN_CLARO.get(estado, estado.replace("_", " ").capitalize()),
                "quien": _quien(m.group("quien")),
                "nota": (m.group("nota") or "").strip(),
            }
        )
    return pasos


def para_la_pantalla(d: Optional[datetime]) -> Optional[str]:
    """Una fecha con su zona, para que el navegador no la corra 5 horas (`_iso`)."""
    return _iso(d)


_SIGUE_DESCARTADA = "Sigue apareciendo aunque está descartada"


def _anotar_sigue_descartada(fila: SugerenciaRecord, donde: str, ahora: datetime) -> None:
    """Lo descartado no se reabre, pero el seguimiento dice que sigue saliendo
    (lo prometen la ventana de «Descartar» y la cabeza de este módulo, y hasta
    el 10-11-2026 no lo hacía). Un solo renglón, que se pone al día en cada
    corrida, para que el seguimiento no se llene de lo mismo."""
    lineas = (fila.nota_admin or "").rstrip().split("\n")
    veces = 1
    if lineas and _SIGUE_DESCARTADA in lineas[-1]:
        m = re.search(r": (\d+) ve[zc]", lineas[-1])
        veces = (int(m.group(1)) if m else 1) + 1
        lineas.pop()
        fila.nota_admin = "\n".join(lineas).strip()
    cuantas = "1 vez" if veces == 1 else f"{veces} veces"
    _anotar(fila, f"[{_fecha(ahora)}] {_SIGUE_DESCARTADA}: {cuantas}, la última en {donde}.")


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
                _anotar_sigue_descartada(fila, f"el proceso {proceso_codigo}", ahora)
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


def _ocurrencias_guardadas(fila: SugerenciaRecord) -> list[dict[str, Any]]:
    try:
        return list(json.loads(fila.detalle_json or "{}").get("ocurrencias") or [])
    except (ValueError, TypeError, AttributeError):
        return []


def registrar_por_factura(
    db: Session,
    *,
    incidencias: list[Incidencia],
    bot: str,
    reglas_por_factura: dict[str, Iterable[str]],
    donde: str,
    usuario_email: str,
    proceso_id: Optional[int] = None,
    pagina: Optional[str] = None,
    ahora: Optional[datetime] = None,
) -> dict[str, Any]:
    """Como `registrar`, para un bot que trabaja factura por factura (el robot de
    MUTUAL, 06-11-2026). Una corrida mira unas pocas facturas, así que no se
    reemplazan los casos de la incidencia: se cambian solo los de las facturas que
    se miraron.

    - Lo que encontró en una factura entra (o reemplaza el caso de esa factura).
    - Una regla que se miró en una factura y ya no lo encontró, le quita el caso.
    - Una incidencia que se queda sin casos queda VERIFICADA (el robot volvió a
      mirar sus facturas y ya no está), salvo DESCARTADA, que se queda así.
    - Una RESUELTA o VERIFICADA que vuelve a aparecer, se reabre.

    `reglas_por_factura`: {factura: reglas que se miraron en ella}. `donde`: qué
    corrida fue (para las notas: «el trabajo #12 del robot»). No hace commit."""
    ahora = ahora or ahora_utc()
    cuenta = {"nuevas": 0, "actualizadas": 0, "reabiertas": 0, "verificadas": 0}
    ids: list[int] = []
    revisadas = {f: set(r) for f, r in reglas_por_factura.items()}
    nuevas = {i.huella: i for i in incidencias}
    reglas = {i.huella: i.regla for i in incidencias}
    for f_reglas in revisadas.values():
        for regla in f_reglas:
            reglas.setdefault(huella(bot, regla), regla)

    for h, regla in reglas.items():
        inc = nuevas.get(h)
        fila = (
            db.query(SugerenciaRecord)
            .filter(SugerenciaRecord.huella == h)
            .order_by(SugerenciaRecord.id.desc())
            .first()
        )
        if fila is None and inc is None:
            continue
        # Las facturas en que se miró esta regla: sus casos viejos se van.
        miradas = {f for f, r in revisadas.items() if regla in r}
        if inc is not None:
            miradas |= {o.get("factura") for o in inc.ocurrencias}
        antes = _ocurrencias_guardadas(fila) if fila is not None else []
        quedan = [o for o in antes if o.get("factura") not in miradas]
        ocurrencias = quedan + (list(inc.ocurrencias) if inc is not None else [])
        if fila is not None and inc is None and len(quedan) == len(antes):
            continue  # no se miró ninguna de sus facturas: no prueba nada
        base = inc or Incidencia(
            bot=bot,
            regla=regla,
            titulo=fila.titulo or regla,
            tipo=(json.loads(fila.detalle_json or "{}") or {}).get("tipo", ""),
            categoria=fila.categoria or "",
            gravedad=fila.gravedad or "",
            recomendacion=fila.recomendacion or "",
        )
        junta = Incidencia(
            bot=bot,
            regla=regla,
            titulo=base.titulo,
            tipo=base.tipo,
            categoria=base.categoria,
            gravedad=base.gravedad,
            recomendacion=base.recomendacion,
            ocurrencias=ocurrencias,
        )
        entidades = junta.entidades()
        datos = {
            "titulo": junta.titulo[:200],
            "descripcion": _descripcion(junta),
            "categoria": junta.categoria,
            "gravedad": junta.gravedad,
            "recomendacion": junta.recomendacion,
            "entidad": entidades[0] if len(entidades) == 1 else f"Varias ({len(entidades)})",
            "factura": ocurrencias[0].get("factura") if len(ocurrencias) == 1 else None,
            "ocurrencias": len(ocurrencias),
            "detalle_json": json.dumps(_detalle(junta), ensure_ascii=False),
            "proceso_id": proceso_id
            if proceso_id is not None
            else getattr(fila, "proceso_id", None),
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
                regla=regla,
                huella=h,
                estado=ABIERTA,
                es_tarea=0,
                ultima_vez=ahora,
                **datos,
            )
            db.add(fila)
            db.flush()
            cuenta["nuevas"] += 1
            ids.append(fila.id)
            continue
        for k, v in datos.items():
            setattr(fila, k, v)
        if inc is not None:
            fila.ultima_vez = ahora
            if fila.estado in (RESUELTA, VERIFICADA):
                fila.estado = ABIERTA
                fila.verificado_en = None
                _anotar(fila, f"[{_fecha(ahora)}] Volvió a aparecer en {donde}: se reabrió.")
                cuenta["reabiertas"] += 1
            elif fila.estado == DESCARTADA:
                _anotar_sigue_descartada(fila, donde, ahora)
                cuenta["actualizadas"] += 1
            else:
                cuenta["actualizadas"] += 1
        elif not ocurrencias and fila.estado != DESCARTADA:
            fila.estado = VERIFICADA
            fila.verificado_en = ahora
            facturas = ", ".join(sorted(f for f in miradas if f))
            _anotar(
                fila,
                f"[{_fecha(ahora)}] Verificada: {donde} volvió a mirar {facturas} y ya no la encontró.",
            )
            cuenta["verificadas"] += 1
        else:
            cuenta["actualizadas"] += 1
        ids.append(fila.id)
    return {**cuenta, "ids": ids}


def retirar_reglas(
    db: Session,
    *,
    bot: str,
    reglas: Iterable[str],
    motivo: str,
    ahora: Optional[datetime] = None,
) -> int:
    """Saca del buzón lo abierto de unas reglas que ya no van a él: queda
    DESCARTADA, con la nota de por qué. No se borra nada, y lo resuelto o
    verificado se queda como está. Devuelve cuántas cerró. No hace commit.

    10-11-2026, P-177: los avisos de plazo (vencidas, vencen hoy y críticas)
    dejaron de ir al buzón; las filas que ya estaban abiertas se cierran así."""
    huellas = [huella(bot, r) for r in reglas]
    if not huellas:
        return 0
    ahora = ahora or ahora_utc()
    cerradas = 0
    for fila in db.query(SugerenciaRecord).filter(
        SugerenciaRecord.huella.in_(huellas), SugerenciaRecord.estado.in_(ABIERTOS)
    ):
        fila.estado = DESCARTADA
        fila.resuelto_en = ahora
        fila.resuelto_por = "Motor de Glosas"
        _anotar(fila, f"[{_fecha(ahora)}] Sale del buzón: {motivo}")
        cerradas += 1
    return cerradas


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
        "creado_en": _iso(s.creado_en),
        "ultima_vez": _iso(s.ultima_vez),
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
        # 13-11-2026 (PN-37): la glosa desde la que se reportó, si la hubo.
        "glosa_id": s.glosa_id,
        "autor_email": s.autor_email,
        "autor_nombre": s.autor_nombre,
        "nota_admin": s.nota_admin,
        "resuelto_en": _iso(s.resuelto_en),
        "resuelto_por": s.resuelto_por,
        "verificado_en": _iso(s.verificado_en),
        "detalle": detalle,
    }


def _filtrada(
    db: Session,
    *,
    estado: Optional[str] = None,
    categoria: Optional[str] = None,
    gravedad: Optional[str] = None,
    origen: Optional[str] = None,
    solo_tareas: bool = False,
):
    """Las filas del buzón con esos filtros. La usan la lista y su cuenta, para
    que digan lo mismo."""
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
    elif origen == ORIGEN_PERSONA:
        q = q.filter(DE_PERSONAS)
    if solo_tareas:
        q = q.filter(SugerenciaRecord.es_tarea == 1)
    return q


def listar(
    db: Session,
    *,
    estado: Optional[str] = None,
    categoria: Optional[str] = None,
    gravedad: Optional[str] = None,
    origen: Optional[str] = None,
    solo_tareas: bool = False,
    limite: int = TOPE_DE_LA_LISTA,
) -> list[dict[str, Any]]:
    q = _filtrada(
        db,
        estado=estado,
        categoria=categoria,
        gravedad=gravedad,
        origen=origen,
        solo_tareas=solo_tareas,
    )
    filas = q.order_by(SugerenciaRecord.id.desc()).limit(max(1, min(int(limite), 500))).all()
    filas.sort(
        key=lambda s: (
            0 if s.estado in ABIERTOS else 1,
            _ORDEN_GRAVEDAD.get(s.gravedad or "", 3),
            -((s.ultima_vez or s.creado_en).timestamp() if (s.ultima_vez or s.creado_en) else 0),
        )
    )
    return [como_dict(s) for s in filas]


def cuantas(db: Session, **filtros: Any) -> int:
    """Cuántas filas hay con esos filtros, aunque la lista traiga solo las
    primeras `TOPE_DE_LA_LISTA`. Hasta el 13-11-2026 la lista traía 200 y no
    decía si había más."""
    return int(_filtrada(db, **filtros).count())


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
    personas = [f for f in filas if f.origen != ORIGEN_BOT]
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
        # 13-11-2026 (PN-37): lo que reportó el equipo, aparte. La pantalla vieja
        # de «Sugerencias» contaba aquí también los avisos de los bots.
        "de_personas": {
            "total": len(personas),
            **{e: sum(1 for f in personas if f.estado == e) for e in ESTADOS},
        },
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
    if estado in ABIERTOS:
        # Se volvió a abrir: ya no está resuelta (13-11-2026, PN-37).
        fila.resuelto_en = None
        fila.resuelto_por = None
    # Siempre queda quién y cuándo, también sin nota («En revisión»): hasta el
    # 10-11-2026 ese botón no dejaba rastro.
    anotar_cambio(fila, usuario_email, estado, nota, ahora)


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
