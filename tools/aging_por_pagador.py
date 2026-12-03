"""El aging de las glosas por pagador: cuánta plata hay en cada tramo de días (F10).

El plan único (F10 · aging-por-pagador): «tramos 0-30, 31-60, 61-90 y +90 por pagador, con
el valor y el promedio de días hasta el pago. Cuando no hay fecha de pago se marca «sin
fecha», no se estima.»

CÓMO SE CUENTA.
- Las glosas son las de la línea base: el mismo día de llegada (la fecha de recepción o,
  sin ella, la carga en hora de Bogotá) y las mismas que cuentan (sin copias ocultas ni
  anuladas). Se reusa `linea_base_glosas`, así que no hay dos formas de contar.
- El pagador (P-299, 03-12-2026): el nombre guardado de la entidad, salvo que sea uno
  genérico o cortado («DISPENSARIO MEDICO», «SIN ENTIDAD»…): ahí va el nombre que muestra
  la Bandeja (`resolver_entidad`). Dos nombres que solo cambian en guiones o espacios son
  la misma entidad («ADRES-ACCIDENTES…» y «ADRES ACCIDENTES…»).
- La edad de cada glosa son los días desde su llegada hasta el corte (hoy, en hora de
  Bogotá, o `--corte`). Los tramos: 0 a 30, 31 a 60, 61 a 90 y más de 90 días.
- La plata es el valor objetado, al centavo: cada tramo y cada pagador suman exacto el
  total.
- Cada glosa va en su etapa:
    · sin contestar;
    · contestada, esperando a la entidad (RESPONDIDA, o con la fecha en que se radicó);
    · con decisión de la entidad o cerrada (levantada, ratificada, conciliada, aceptada,
      archivada…).
- El pendiente de pago (P-296, 03-12-2026): lo objetado menos lo que el HUS aceptó. No
  cuentan las glosas aceptadas, archivadas ni resueltas, ni las que ya se pagaron según la
  relación de pagos.
- Los días hasta el pago (P-296): el motor no guarda la fecha de pago (PU-30.4). Con
  `--pagos` se lee la relación de pagos que consolida la Suite Cartera (botón 📧, correos
  de pagos a Excel). Una glosa se paga después de que la entidad la levanta, así que solo
  se busca el pago de las levantadas: el primer pago de su factura con fecha igual o
  posterior a la decisión de la entidad (o, sin esa fecha, a la llegada). Los días van de
  la llegada al pago. Sin relación de pagos, o sin pago en ella, dice «sin fecha»: no se
  estima.

Solo lee: la base y la relación de pagos se abren en solo lectura. El informe no lleva
nombres, cédulas ni facturas: la factura solo se usa por dentro para buscar el pago.

Uso, en el PC del motor, PowerShell normal, sin administrador:
    cd C:\\motor-glosas\\repo
    .\\tools\\AGING_POR_PAGADOR.cmd
    .\\tools\\AGING_POR_PAGADOR.cmd --corte 2026-12-31 --guardar --salida "D:\\...\\AGING"
    .\\tools\\AGING_POR_PAGADOR.cmd --pagos "D:\\...\\CONSOLIDADO_PAGOS.xlsx"
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple, Optional

RAIZ = Path(__file__).resolve().parents[1]
for _ruta in (RAIZ, RAIZ / "tools"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

import linea_base_glosas as lb  # noqa: E402 — la base, el rango y los pagadores de F0
from _dinero import a_texto  # noqa: E402

CARPETA_POR_DEFECTO = RAIZ / "data" / "aging_por_pagador"
TRAMOS = ("0-30", "31-60", "61-90", "más de 90")
SIN_CONTESTAR = "sin contestar"
CONTESTADA = "contestada, esperando a la entidad"
CON_DECISION = "con decisión de la entidad o cerrada"
ETAPAS = (SIN_CONTESTAR, CONTESTADA, CON_DECISION)
SIN_FECHA_DE_PAGO = "sin fecha"
CUANTAS_EN_PANTALLA = 15
CERO = Decimal("0.00")

#: La entidad ya decidió, o la glosa se cerró. Los demás estados contestados son los de
#: `informe_gestion._CONTESTADAS` (la misma regla de «respondida» de la línea base).
ESTADOS_CON_DECISION = frozenset(
    {
        "LEVANTADA",
        "RATIFICADA",
        "CONCILIADA",
        "ACEPTADA",
        "PARCIALMENTE_ACEPTADA",
        "ARCHIVADA",
        "RESUELTA",
    }
)
#: Sin nada por cobrar (P-296): el HUS aceptó la glosa, o el área la archivó o la resolvió.
SIN_NADA_POR_COBRAR = frozenset({"ACEPTADA", "ARCHIVADA", "RESUELTA"})
#: La relación de pagos de la Suite trae la fecha de envío del correo; se usa si el Excel
#: de la entidad no trae una columna de fecha de pago.
FECHA_DEL_CORREO = "_FECHA_ENVIO_CORREO"

CONSULTA = (
    "SELECT COALESCE(NULLIF(TRIM(historial.eps),''),'SIN ENTIDAD') AS pagador, "
    + lb.DIA_DE_LLEGADA
    + " AS dia, "
    "UPPER(TRIM(COALESCE(historial.estado,''))) AS estado, "
    "UPPER(TRIM(COALESCE(historial.workflow_state,''))) AS flujo, "
    "historial.radicado_en IS NOT NULL AS radicada, "
    "COALESCE(historial.valor_objetado,0) AS valor, "
    "COALESCE(historial.valor_aceptado,0) AS aceptado, "
    "historial.tercero_nombre AS tercero, "
    "historial.eps_codigo AS codigo, "
    "historial.factura AS factura, "
    "UPPER(TRIM(COALESCE(historial.decision_eps,''))) AS decision, "
    "CASE WHEN historial.fecha_decision_eps IS NULL THEN NULL "
    "ELSE date(historial.fecha_decision_eps, '-5 hours') END AS dia_decision\n"
    "FROM historial\n"
    "WHERE {rango} AND {{cuentan}}\n"
    "ORDER BY historial.id"
)


class Glosa(NamedTuple):
    pagador: str
    dia: date
    etapa: str
    valor: Decimal
    #: Lo que falta por cobrar si nadie ha pagado: objetado menos aceptado (P-296).
    por_cobrar: Decimal = CERO
    #: La entidad dijo que paga: solo de estas se busca el pago.
    levantada: bool = False
    #: Solo para buscar el pago; nunca sale en el informe.
    factura: str = ""
    #: Desde cuándo cuenta un pago: la decisión de la entidad o, sin ella, la llegada.
    pago_desde: Optional[date] = None


def tramo(dias: int) -> str:
    """El tramo de una edad en días: 0 a 30, 31 a 60, 61 a 90 o más de 90."""
    if dias <= 30:
        return TRAMOS[0]
    if dias <= 60:
        return TRAMOS[1]
    if dias <= 90:
        return TRAMOS[2]
    return TRAMOS[3]


def etapa(estado: str, flujo: str, radicada: bool) -> str:
    """La etapa de la glosa, con la regla de «respondida» de la línea base."""
    from app.services import informe_gestion as ig

    if estado in ESTADOS_CON_DECISION or flujo in ESTADOS_CON_DECISION:
        return CON_DECISION
    if estado in ig._CONTESTADAS or flujo in ig._CONTESTADAS or radicada:
        return CONTESTADA
    return SIN_CONTESTAR


def nombre_del_pagador(eps: Optional[str], tercero: Optional[str], codigo: Optional[str]) -> str:
    """El nombre guardado; si es genérico o cortado y hay tercero, el de la Bandeja (P-299).

    No usa el tercero cuando el nombre guardado ya es completo: así no se parte una entidad
    en sus contratos (subsidiado y contributivo) ni se mueve de pagador lo que ya estaba bien.
    """
    from app.services import resolver_entidad as ent

    guardado = (eps or "").strip().upper()
    generico = (
        guardado in ent.GENERICOS
        or guardado == "SIN ENTIDAD"
        or guardado.startswith(ent.PREFIJOS_TRUNCADOS)
    )
    nombre = eps
    if generico and (tercero or "").strip():
        nombre = ent.resolver_entidad_mostrar(eps, tercero, codigo)
    return lb._nombre_limpio(lb._normal(nombre, "SIN ENTIDAD"))


def llave_del_pagador(nombre: str) -> str:
    """Dos nombres que solo cambian en guiones, puntos o espacios son la misma entidad."""
    return re.sub(r"[\s\-–—_.,;:]+", " ", nombre).strip()


def _dia(valor) -> Optional[date]:
    if valor is None or valor == "":
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto[:10], formato).date()
        except ValueError:
            continue  # adorno: si no es este formato, se prueba el siguiente
    return None


def leer(db, desde: date, hasta: date) -> list[Glosa]:
    from sqlalchemy import text

    filas = db.execute(
        text(lb.sql(CONSULTA.format(rango=lb._RANGO))),
        {"desde": desde.isoformat(), "hasta": hasta.isoformat()},
    )
    glosas = []
    for f in filas:
        estado, flujo, decision = str(f[2] or ""), str(f[3] or ""), str(f[10] or "")
        valor, aceptado = lb._pesos(f[5]), lb._pesos(f[6])
        dia = date.fromisoformat(str(f[1])[:10])
        sin_cobro = estado in SIN_NADA_POR_COBRAR or flujo in SIN_NADA_POR_COBRAR
        decidida = _dia(f[11])
        glosas.append(
            Glosa(
                pagador=nombre_del_pagador(f[0], f[7], f[8]),
                dia=dia,
                etapa=etapa(estado, flujo, bool(f[4])),
                valor=valor,
                por_cobrar=CERO if sin_cobro else max(CERO, valor - aceptado),
                levantada="LEVANTADA" in (estado, flujo, decision),
                factura=str(f[9] or ""),
                pago_desde=max(dia, decidida) if decidida else dia,
            )
        )
    return glosas


# ── La relación de pagos de la Suite (P-296) ────────────────────────────────


class SinRelacion(Exception):
    """La relación de pagos no se pudo leer, o no trae factura o fecha."""


@dataclass
class RelacionDePagos:
    archivo: str
    columna_fecha: str
    renglones: int = 0
    sin_factura_o_fecha: int = 0
    por_factura: dict = field(default_factory=dict)  # factura normalizada → [fechas]

    def primer_pago(self, factura: str, desde: date) -> Optional[date]:
        from app.services.soportes_autodiscovery_service import normalizar_factura

        fechas = self.por_factura.get(normalizar_factura(factura), [])
        return next((d for d in fechas if d >= desde), None)


def leer_pagos(ruta: Path) -> RelacionDePagos:
    """La hoja CONSOLIDADO del Excel de la Suite (o la primera hoja), en solo lectura.

    La factura sale de la primera columna que dice «FACTURA»; la fecha, de la primera que
    dice «FECHA» y «PAGO» y, si no hay, de la fecha del correo (`_FECHA_ENVIO_CORREO`)."""
    import openpyxl

    from app.services.soportes_autodiscovery_service import normalizar_factura

    if not ruta.is_file():
        raise SinRelacion(f"No está la relación de pagos en {ruta}.")
    try:
        libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    except Exception as e:  # noqa: BLE001 — un archivo que no es Excel se dice en claro
        raise SinRelacion(f"No se pudo abrir {ruta.name}: {type(e).__name__}: {e}") from e
    try:
        hoja = libro["CONSOLIDADO"] if "CONSOLIDADO" in libro.sheetnames else libro.active
        filas = hoja.iter_rows(values_only=True)
        encabezados = [str(h).strip() if h is not None else "" for h in next(filas, ())]
        arriba = [h.upper() for h in encabezados]
        # La del número: «NUM FACTURA», no «FECHA FACTURA» ni «VALOR FACTURA».
        i_factura = next(
            (
                i
                for i, h in enumerate(arriba)
                if "FACTURA" in h and not h.startswith(("FECHA", "VALOR"))
            ),
            None,
        )
        i_fecha = next((i for i, h in enumerate(arriba) if "FECHA" in h and "PAGO" in h), None)
        if i_fecha is None and FECHA_DEL_CORREO in encabezados:
            i_fecha = encabezados.index(FECHA_DEL_CORREO)
        if i_factura is None or i_fecha is None:
            raise SinRelacion(
                f"{ruta.name} no trae una columna de factura y otra de fecha de pago. Es el "
                "Excel que deja la Suite Cartera con el botón 📧 (correos de pagos)."
            )
        relacion = RelacionDePagos(ruta.name, encabezados[i_fecha])
        for fila in filas:
            if not any(v not in (None, "") for v in fila):
                continue
            relacion.renglones += 1
            factura = (
                normalizar_factura(str(fila[i_factura] or "")) if i_factura < len(fila) else ""
            )
            fecha = _dia(fila[i_fecha]) if i_fecha < len(fila) else None
            if not factura or fecha is None:
                relacion.sin_factura_o_fecha += 1
                continue
            relacion.por_factura.setdefault(factura, []).append(fecha)
    finally:
        libro.close()
    for fechas in relacion.por_factura.values():
        fechas.sort()
    return relacion


# ── El informe ──────────────────────────────────────────────────────────────


@dataclass
class Celda:
    glosas: int = 0
    valor: Decimal = CERO
    pendiente: Decimal = CERO
    pagadas: int = 0
    dias_al_pago: int = 0  # la suma, para el promedio

    def sumar(self, valor: Decimal, pendiente: Decimal = CERO, dias_al_pago=None) -> None:
        self.glosas += 1
        self.valor += valor
        self.pendiente += pendiente
        if dias_al_pago is not None:
            self.pagadas += 1
            self.dias_al_pago += dias_al_pago

    def promedio_al_pago(self) -> Optional[Decimal]:
        if not self.pagadas:
            return None
        return (Decimal(self.dias_al_pago) / self.pagadas).quantize(Decimal("0.1"))


@dataclass
class Pagador:
    nombre: str
    total: Celda = field(default_factory=Celda)
    por_tramo: dict = field(default_factory=lambda: {t: Celda() for t in TRAMOS})
    por_etapa_tramo: dict = field(default_factory=lambda: defaultdict(Celda))


def informe(glosas: list[Glosa], corte: date, pagos: Optional[RelacionDePagos] = None) -> dict:
    pagadores: dict[str, Pagador] = {}
    nombres: dict[str, Counter] = defaultdict(Counter)
    por_etapa_tramo: dict[tuple[str, str], Celda] = defaultdict(Celda)
    total = Celda()
    levantadas_sin_pago = 0
    for g in glosas:
        t = tramo((corte - g.dia).days)
        llave = llave_del_pagador(g.pagador)
        nombres[llave][g.pagador] += 1
        p = pagadores.setdefault(llave, Pagador(g.pagador))
        dias_al_pago = None
        if pagos is not None and g.levantada:
            pagado = pagos.primer_pago(g.factura, g.pago_desde or g.dia)
            if pagado is not None and pagado <= corte:
                dias_al_pago = (pagado - g.dia).days
            else:
                levantadas_sin_pago += 1
        pendiente = CERO if dias_al_pago is not None else g.por_cobrar
        for celda in (p.total, p.por_tramo[t], p.por_etapa_tramo[(g.etapa, t)], total):
            celda.sumar(g.valor, pendiente, dias_al_pago)
        por_etapa_tramo[(g.etapa, t)].sumar(g.valor, pendiente, dias_al_pago)
    for llave, p in pagadores.items():
        # El nombre que más se usa; si empatan, el primero en orden alfabético.
        p.nombre = min(nombres[llave].items(), key=lambda kv: (-kv[1], kv[0]))[0]
    orden = sorted(pagadores.values(), key=lambda p: (-p.total.valor, p.nombre))
    return {
        "corte": corte,
        "total": total,
        "pagadores": orden,
        "por_etapa_tramo": dict(por_etapa_tramo),
        "pagos": pagos,
        "levantadas_sin_pago": levantadas_sin_pago,
    }


def _celda(c: Optional[Celda]) -> str:
    if c is None or not c.glosas:
        return "—"
    return f"{a_texto(c.valor)} ({c.glosas})"


def _al_pago(c: Celda) -> str:
    promedio = c.promedio_al_pago()
    if promedio is None:
        return SIN_FECHA_DE_PAGO
    return f"{str(promedio).replace('.', ',')} días ({c.pagadas} pagadas)"


def _linea_de_pagos(info: dict) -> str:
    pagos: Optional[RelacionDePagos] = info["pagos"]
    total: Celda = info["total"]
    if pagos is None:
        return (
            "Los días hasta el pago: «sin fecha», sin la relación de pagos (PU-30.4). Para "
            'contarlos: --pagos "<Excel de la Suite Cartera, botón 📧>" (P-296).'
        )
    promedio = total.promedio_al_pago()
    pagadas = (
        f"{total.pagadas} glosas levantadas con su pago, en promedio "
        f"{str(promedio).replace('.', ',')} días desde la llegada"
        if promedio is not None
        else "ninguna glosa levantada con su pago"
    )
    return (
        f"Los días hasta el pago, con la relación de pagos {pagos.archivo} (la fecha sale de la "
        f"columna «{pagos.columna_fecha}», {pagos.renglones} renglones): {pagadas}; "
        f"{info['levantadas_sin_pago']} levantadas sin pago en la relación. Solo se busca el "
        "pago de las levantadas (P-296)."
    )


def en_pantalla(info: dict, desde: date, hasta: date, cuantas: int = CUANTAS_EN_PANTALLA) -> str:
    total: Celda = info["total"]
    con_pagos = info["pagos"] is not None
    lineas = [
        f"Aging de las glosas por pagador, con corte al {info['corte'].isoformat()} "
        f"(llegadas del {desde.isoformat()} al {hasta.isoformat()}): {total.glosas} glosas, "
        f"{a_texto(total.valor)} objetados.",
        f"Pendiente de pago: {a_texto(total.pendiente)}. Es lo objetado menos lo que el HUS "
        "aceptó, sin las aceptadas, archivadas ni resueltas"
        + (", ni las ya pagadas según la relación de pagos (P-296)." if con_pagos else " (P-296)."),
        _linea_de_pagos(info),
        "",
        "Todas las entidades, por etapa (plata y, entre paréntesis, glosas):",
    ]
    for e in ETAPAS:
        celdas = " · ".join(f"{t}: {_celda(info['por_etapa_tramo'].get((e, t)))}" for t in TRAMOS)
        lineas.append(f"  {e}: {celdas}")
    lineas.append(f"\nLas {min(cuantas, len(info['pagadores']))} entidades con más plata:")
    for i, p in enumerate(info["pagadores"][:cuantas], 1):
        tramos = " · ".join(f"{t}: {_celda(p.por_tramo[t])}" for t in TRAMOS)
        sin_contestar = sum((p.por_etapa_tramo[(SIN_CONTESTAR, t)].valor for t in TRAMOS), CERO)
        lineas.append(
            f"  {i}. {p.nombre} · {a_texto(p.total.valor)} ({p.total.glosas}) · {tramos} · "
            f"sin contestar: {a_texto(sin_contestar)} · pendiente de pago: "
            f"{a_texto(p.total.pendiente)} · días hasta el pago: {_al_pago(p.total)}"
        )
    resto = info["pagadores"][cuantas:]
    if resto:
        valor = sum((p.total.valor for p in resto), CERO)
        lineas.append(
            f"  · Las demás ({len(resto)} entidades): {a_texto(valor)} "
            "(el detalle completo va en el CSV con --guardar)."
        )
    return "\n".join(lineas)


def _promedio_texto(c: Celda) -> str:
    promedio = c.promedio_al_pago()
    return SIN_FECHA_DE_PAGO if promedio is None else str(promedio)


def a_csv(info: dict) -> bytes:
    """Un renglón por pagador, etapa y tramo (para una tabla dinámica en Excel) y el TOTAL."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(
        [
            "pagador",
            "etapa",
            "tramo",
            "glosas",
            "valor_objetado",
            "pendiente_de_pago",
            "glosas_pagadas",
            "dias_hasta_el_pago",
        ]
    )
    for p in info["pagadores"]:
        for e in ETAPAS:
            for t in TRAMOS:
                c = p.por_etapa_tramo.get((e, t))
                if c and c.glosas:
                    w.writerow(
                        [
                            p.nombre,
                            e,
                            t,
                            c.glosas,
                            str(c.valor),
                            str(c.pendiente),
                            c.pagadas,
                            _promedio_texto(c),
                        ]
                    )
    total: Celda = info["total"]
    w.writerow(
        [
            "TOTAL",
            "",
            "",
            total.glosas,
            str(total.valor),
            str(total.pendiente),
            total.pagadas,
            _promedio_texto(total),
        ]
    )
    return buf.getvalue().encode("utf-8-sig")


def _celda_json(c: Celda) -> dict:
    return {
        "glosas": c.glosas,
        "valor": str(c.valor),
        "pendiente_de_pago": str(c.pendiente),
        "glosas_pagadas": c.pagadas,
        "dias_hasta_el_pago": _promedio_texto(c),
    }


def a_json(info: dict, desde: date, hasta: date) -> str:
    pagos: Optional[RelacionDePagos] = info["pagos"]
    datos = {
        "corte": info["corte"].isoformat(),
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "relacion_de_pagos": None
        if pagos is None
        else {
            "archivo": pagos.archivo,
            "columna_fecha": pagos.columna_fecha,
            "renglones": pagos.renglones,
            "sin_factura_o_fecha": pagos.sin_factura_o_fecha,
            "levantadas_sin_pago": info["levantadas_sin_pago"],
        },
        "total": _celda_json(info["total"]),
        "pagadores": [
            {
                "pagador": p.nombre,
                **_celda_json(p.total),
                "por_tramo": {t: _celda_json(c) for t, c in p.por_tramo.items()},
                "por_etapa": {
                    e: {t: _celda_json(c) for (e2, t), c in p.por_etapa_tramo.items() if e2 == e}
                    for e in ETAPAS
                },
            }
            for p in info["pagadores"]
        ],
    }
    return json.dumps(datos, ensure_ascii=False, indent=2)


def main(argv: Optional[list[str]] = None, *, url: Optional[str] = None) -> int:
    from app.core.tz import ahora_bogota

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--corte", type=lb._fecha, help="día del corte, AAAA-MM-DD (hoy)")
    parser.add_argument("--desde", type=lb._fecha, help="primer día de llegada (01-01-2026)")
    parser.add_argument("--hasta", type=lb._fecha, help="último día de llegada (el corte)")
    parser.add_argument("--guardar", action="store_true", help="deja el CSV y el JSON")
    parser.add_argument("--salida", type=Path, default=CARPETA_POR_DEFECTO, help="carpeta")
    parser.add_argument(
        "--pagos", type=Path, help="el Excel de la relación de pagos de la Suite (botón 📧)"
    )
    args = parser.parse_args(argv)

    corte = args.corte or ahora_bogota().date()
    desde = args.desde or lb.DESDE_POR_DEFECTO
    hasta = args.hasta or corte
    if hasta < desde:
        print(f"La fecha --hasta ({hasta}) va antes de --desde ({desde}).")
        return lb.SALE_SIN_BASE
    if hasta > corte:
        print(f"La fecha --hasta ({hasta}) va después del corte ({corte}): no tiene edad todavía.")
        return lb.SALE_SIN_BASE
    try:
        url = url or lb.url_de_la_base()
        print(f"Leyendo en solo lectura: {lb.describir_base(url)}…", flush=True)
        motor = lb.abrir_en_lectura(url)
        from sqlalchemy.orm import Session

        try:
            with Session(motor) as db:
                glosas = leer(db, desde, hasta)
        finally:
            motor.dispose()
    except lb.SinBase as e:
        print(f"\n{e}")
        return lb.SALE_SIN_BASE
    except Exception as e:  # noqa: BLE001 — la base caída o ilegible se dice en claro
        print(f"\nNo se pudo leer la base: {type(e).__name__}: {e}")
        return lb.SALE_SIN_BASE
    if not glosas:
        print("\nNo hay glosas en ese rango.")
        return lb.SALE_SIN_GLOSAS

    pagos = None
    if args.pagos is not None:
        try:
            pagos = leer_pagos(args.pagos)
        except SinRelacion as e:
            print(f"\n{e}")
            return lb.SALE_SIN_BASE
    info = informe(glosas, corte, pagos)
    print(en_pantalla(info, desde, hasta))
    if not args.guardar:
        print("\nNo se guardó nada. Para dejar el CSV y el JSON: --guardar --salida <carpeta>.")
        return lb.SALE_BIEN
    args.salida.mkdir(parents=True, exist_ok=True)
    nombre = f"aging_por_pagador_corte_{corte.isoformat()}"
    (args.salida / f"{nombre}.csv").write_bytes(a_csv(info))
    (args.salida / f"{nombre}.json").write_text(a_json(info, desde, hasta), encoding="utf-8")
    print(f"\nGuardado en {args.salida}:\n  {nombre}.csv\n  {nombre}.json")
    return lb.SALE_BIEN


if __name__ == "__main__":
    raise SystemExit(main())
