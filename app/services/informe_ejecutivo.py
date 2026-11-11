"""El informe ejecutivo del mes: la página para imprimir de «Informes».

11-11-2026, rehecho después de la prueba en vivo de «7 · Informes». El de antes
sumaba por su lado y llamaba «recuperado» a todo lo glosado que no se había
aceptado: con 967 glosas del mes sin una sola decisión decía «Valor recuperado
$ 1.302 millones, defendido con éxito» y «Tasa de éxito 100 %», y recomendaba
«Documentar mejores prácticas del mes». Además escribía el nombre de la entidad
como código de la página, sin protegerlo.

Ahora:
- **no suma nada**: cada cifra es la de la pantalla Gestión para ese mes
  (`informe_gestion.informe` y `por_mes`), con lo que ese usuario puede ver. El
  gestor saca el suyo; coordinación y consulta, el de todo el hospital;
- recuperado es lo que la entidad levantó, y la efectividad es recuperado sobre
  lo ya decidido. Sin nada decidido no hay porcentaje;
- dice cuánto sigue sin decisión, que es lo que el de antes escondía;
- las conciliaciones salen de la agenda de hoy (`agenda_conciliaciones`), no
  de la tabla vieja de la conciliación por glosa;
- **no trae recomendaciones**: las de antes eran frases fijas («Reforzar
  revisión por coordinador», «por debajo del objetivo 60%») que nadie fijó;
- todo texto que viene de los datos se escribe como texto (`html.escape`).

Quién lo puede sacar y con qué membrete sigue en P-190 del registro de
decisiones: aquí va con el encabezado del hospital, como siempre.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime
from html import escape
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.db import UsuarioRecord
from app.services import informe_gestion as gestion

MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)

#: Cuántos meses trae la tabla «Los últimos meses», con el del informe.
MESES_DE_LA_TABLA = 6


def _miles(v: Any) -> str:
    try:
        return f"{int(round(float(v or 0))):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "0"


def _cop(v: Any) -> str:
    return "$ " + _miles(v)


def _pct(v: Optional[float]) -> str:
    """75.0 → «75 %»; 42.1 → «42,1 %»; sin dato, una raya."""
    if v is None:
        return "—"
    return (str(int(v)) if float(v).is_integer() else str(v).replace(".", ",")) + " %"


def _cuantas(n: Any, una: str, varias: str) -> str:
    """«1 glosa», «2 glosas», «1.032 glosas»."""
    return f"{_miles(n)} {una if int(n or 0) == 1 else varias}"


def _dia(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _mesas_del_mes(db: Session, anio: int, mes: int) -> dict:
    """Las mesas de conciliación anotadas en la agenda para ese mes."""
    from app.models.db import AgendaConciliacionRecord

    filas = (
        db.query(AgendaConciliacionRecord.estado, AgendaConciliacionRecord.mesa_id)
        .filter(AgendaConciliacionRecord.fecha.like(f"{anio:04d}-{mes:02d}-%"))
        .all()
    )
    canceladas = sum(1 for estado, _ in filas if (estado or "").strip().upper() == "CANCELADA")
    return {
        "en_la_agenda": len(filas) - canceladas,
        "canceladas": canceladas,
        "con_acta": sum(1 for _, mesa_id in filas if mesa_id),
    }


def datos(
    db: Session, usuario: UsuarioRecord, anio: int, mes: int, hoy: Optional[date] = None
) -> dict:
    """Todo lo que lleva el informe de ese mes, ya contado."""
    hoy = hoy or gestion.mes_de_colombia()[1]
    desde = date(anio, mes, 1)
    hasta = date(anio, mes, calendar.monthrange(anio, mes)[1])
    informe = gestion.informe(db, usuario, desde=desde, hasta=hasta)
    t = informe["totales"]
    return {
        "anio": anio,
        "mes": mes,
        "titulo": f"{MESES[mes - 1].capitalize()} de {anio}",
        "desde": desde,
        "hasta": hasta,
        "en_curso": (hoy.year, hoy.month) == (anio, mes),
        "alcance": informe["alcance"],
        "totales": t,
        # Lo que todavía no es ni recuperado ni aceptado: la misma tercera
        # franja de las barras «Por entidad» de Gestión.
        "sin_decidir": max(0.0, t["glosado"] - t["recuperado"] - t["aceptado"]),
        "anuladas": informe["anuladas"],
        "por_entidad": informe["por_entidad"],
        "total_entidades": informe["total_entidades"],
        "por_causal": informe["por_causal"],
        "por_mes": gestion.por_mes(db, usuario, meses=MESES_DE_LA_TABLA, hasta=hasta),
        "mesas": _mesas_del_mes(db, anio, mes),
    }


_ESTILO = """
  @page { size: Letter; margin: 2cm 1.8cm; }
  body { font-family: 'Segoe UI', Arial, sans-serif; color: #1f2937; font-size: 10.5pt; line-height: 1.55; }
  h1, h2 { color: #0b5d8a; }
  .hdr { text-align: center; border-bottom: 3px double #0b5d8a; padding-bottom: 14px; margin-bottom: 20px; }
  .hdr h1 { margin: 4px 0 6px; font-size: 17pt; letter-spacing: .3px; }
  .hdr .inst { font-size: 9pt; color: #475569; letter-spacing: .5px; }
  .hdr .mes { font-size: 13pt; color: #047857; font-weight: 700; margin-top: 4px; }
  .hdr .dato { font-size: 9pt; color: #475569; margin-top: 4px; }
  h2 { font-size: 13pt; border-bottom: 1px solid #cbd5e1; padding-bottom: 4px; margin-top: 22px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 14px 0 4px; }
  .kpi { background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 8px; padding: 10px 14px; }
  .kpi .l { font-size: 8.5pt; color: #475569; text-transform: uppercase; letter-spacing: .4px; font-weight: 600; }
  .kpi .n { font-size: 13.5pt; font-weight: 700; color: #0b5d8a; margin-top: 4px; }
  .kpi .s { font-size: 8.5pt; color: #475569; margin-top: 2px; }
  .kpi.verde .n { color: #047857; }
  .kpi.ambar .n { color: #b45309; }
  table { width: 100%; border-collapse: collapse; margin: 10px 0 4px; font-size: 10pt; }
  th, td { padding: 7px 9px; border-bottom: 1px solid #e2e8f0; text-align: left; }
  th { background: #0b5d8a; color: white; font-size: 9pt; font-weight: 600; letter-spacing: .3px; text-transform: uppercase; }
  td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
  .nota { font-size: 9pt; color: #475569; margin: 6px 0; }
  .como { background: #f8fafc; border-left: 4px solid #0b5d8a; padding: 10px 16px; border-radius: 6px; margin: 12px 0; font-size: 9.5pt; }
  .como li { margin: 3px 0; }
  .foot { margin-top: 26px; font-size: 9pt; color: #475569; border-top: 1px solid #cbd5e1; padding-top: 10px; }
  button.noprint { position: fixed; top: 12px; right: 12px; padding: 8px 14px; background: #0b5d8a; color: white; border: 0; border-radius: 6px; cursor: pointer; z-index: 10; }
  @media print { button.noprint { display: none; } }
"""


def _tarjeta(rotulo: str, valor: str, nota: str = "", tono: str = "") -> str:
    """Una cifra con su nota. Los tres textos se escriben como texto."""
    return (
        f'<div class="kpi {tono}"><div class="l">{escape(rotulo)}</div>'
        f'<div class="n">{escape(valor)}</div>'
        + (f'<div class="s">{escape(nota)}</div>' if nota else "")
        + "</div>"
    )


_NUMERO = ' class="num"'


def _tabla(encabezado: list[tuple[str, bool]], filas: list[list[tuple[str, bool]]]) -> str:
    """Una tabla. Cada celda es (texto, si es número). El texto se protege aquí:
    el nombre de la entidad viene de un Excel y puede traer cualquier signo."""
    if not filas:
        return '<p class="nota">No hay glosas en este mes.</p>'
    cab = "".join(f"<th{_NUMERO if num else ''}>{escape(t)}</th>" for t, num in encabezado)
    cuerpo = "".join(
        "<tr>"
        + "".join(f"<td{_NUMERO if num else ''}>{escape(str(t))}</td>" for t, num in fila)
        + "</tr>"
        for fila in filas
    )
    return f"<table><thead><tr>{cab}</tr></thead><tbody>{cuerpo}</tbody></table>"


def a_html(d: dict, quien: str, cuando: datetime) -> str:
    """El informe como página para imprimir o guardar en PDF."""
    t = d["totales"]
    alcance = (
        f"Solo las glosas de {escape(quien)}"
        if d["alcance"] == "mias"
        else "Todas las glosas del hospital"
    )
    periodo = f"Glosas que llegaron del {_dia(d['desde'])} al {_dia(d['hasta'])}"
    if d["en_curso"]:
        periodo += " · mes en curso: va hasta hoy"

    if t["contestadas_con_fecha"]:
        a_tiempo = (
            f"{_miles(t['a_tiempo'])} de {_miles(t['contestadas_con_fecha'])} con fecha de "
            "radicado, a tiempo"
        )
    else:
        a_tiempo = "Ninguna tiene fecha de radicado: no se pueden contar los días"
    anuladas = d["anuladas"]

    tarjetas = (
        _tarjeta(
            "Valor glosado",
            _cop(t["glosado"]),
            f"{_cuantas(t['glosas'], 'glosa', 'glosas')} en "
            f"{_cuantas(t['facturas'], 'factura', 'facturas')}",
        )
        + _tarjeta(
            "Valor contestado",
            _cop(t["valor_contestado"]),
            f"{_cuantas(t['contestadas'], 'contestada', 'contestadas')} · {a_tiempo}",
        )
        + _tarjeta(
            "Recuperado",
            _cop(t["recuperado"]),
            "Lo que la entidad levantó, en "
            + _cuantas(t["glosas_con_recuperado"], "glosa", "glosas"),
            "verde",
        )
        + _tarjeta(
            "Aceptado por el hospital",
            _cop(t["aceptado"]),
            "En " + _cuantas(t["glosas_con_aceptado"], "glosa", "glosas"),
            "ambar",
        )
        + _tarjeta(
            "Sin decidir todavía",
            _cop(d["sin_decidir"]),
            "Ni recuperado ni aceptado: sigue en trámite",
        )
        + _tarjeta(
            "Efectividad",
            _pct(t["efectividad_pct"]),
            "Recuperado sobre lo ya decidido"
            if t["efectividad_pct"] is not None
            else "Todavía no hay nada decidido",
        )
        + _tarjeta(
            "Ratificadas",
            _miles(t["ratificadas"]),
            f"Por {_cop(t['valor_ratificado'])}",
        )
        + _tarjeta(
            "Anuladas",
            _miles(anuladas["glosas"]),
            f"Por {_cop(anuladas['valor'])}. Van aparte: no entran en lo demás",
        )
    )

    entidades = _tabla(
        [
            ("Entidad", False),
            ("Glosas", True),
            ("Glosado", True),
            ("Recuperado", True),
            ("Aceptado", True),
        ],
        [
            [
                (e["entidad"], False),
                (_miles(e["glosas"]), True),
                (_cop(e["glosado"]), True),
                (_cop(e["recuperado"]), True),
                (_cop(e["aceptado"]), True),
            ]
            for e in d["por_entidad"]
        ],
    )
    nota_entidades = ""
    if d["total_entidades"] > len(d["por_entidad"]):
        nota_entidades = (
            f'<p class="nota">Son las {len(d["por_entidad"])} de más glosado, de '
            f"{_miles(d['total_entidades'])}. El Excel de «Informes» las trae todas.</p>"
        )

    causales = _tabla(
        [("Causal", False), ("Glosas", True), ("Glosado", True), ("De lo glosado", True)],
        [
            [
                ((c["familia"] + " · " if c["familia"] else "") + c["nombre"], False),
                (_miles(c["glosas"]), True),
                (_cop(c["glosado"]), True),
                (_pct(c["pct"]), True),
            ]
            for c in d["por_causal"]
        ],
    )

    meses = _tabla(
        [
            ("Mes de llegada", False),
            ("Glosas", True),
            ("Glosado", True),
            ("Recuperado", True),
            ("Aceptado", True),
        ],
        [
            [
                (m["etiqueta"], False),
                (_miles(m["glosas"]), True),
                (_cop(m["glosado"]), True),
                (_cop(m["recuperado"]), True),
                (_cop(m["aceptado"]), True),
            ]
            for m in d["por_mes"]
        ],
    )

    mesas = d["mesas"]
    conciliaciones = (
        '<div class="kpi-grid" style="grid-template-columns:repeat(3,1fr)">'
        + _tarjeta("Mesas en la agenda", _miles(mesas["en_la_agenda"]), "Programadas para este mes")
        + _tarjeta("Con acta", _miles(mesas["con_acta"]), "Ya tienen su acta armada")
        + _tarjeta("Canceladas", _miles(mesas["canceladas"]))
        + "</div>"
    )

    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<title>Informe ejecutivo de glosas · {escape(d["titulo"])}</title>
<style>{_ESTILO}</style></head>
<body>
<button class="noprint" onclick="window.print()">Imprimir o guardar en PDF</button>

<div class="hdr">
  <div class="inst">ESE HOSPITAL UNIVERSITARIO DE SANTANDER — NIT 900.006.037-4</div>
  <h1>Informe ejecutivo de glosas</h1>
  <div class="mes">{escape(d["titulo"])}</div>
  <div class="dato">{escape(periodo)}</div>
  <div class="dato">{alcance} · Sacado el {cuando.strftime("%d/%m/%Y")} a las {cuando.strftime("%H:%M")} (hora de Colombia) por {escape(quien)}</div>
</div>

<h2>1. El mes en cifras</h2>
<div class="kpi-grid">{tarjetas}</div>

<h2>2. Por entidad</h2>
{entidades}
{nota_entidades}

<h2>3. Por causal</h2>
{causales}

<h2>4. Los últimos {MESES_DE_LA_TABLA} meses</h2>
{meses}

<h2>5. Conciliaciones</h2>
{conciliaciones}

<h2>6. Cómo se cuenta</h2>
<div class="como"><ul>
  <li><b>Son las mismas cifras de «Informes → Gestión»</b> para este mes.</li>
  <li><b>El mes</b> es el de llegada de la glosa; si no trae esa fecha, el día en que se cargó al motor.</li>
  <li><b>Recuperado</b> es lo que la entidad levantó, y <b>aceptado</b>, lo que el hospital aceptó. Lo demás sigue sin decidir.</li>
  <li><b>Efectividad</b> es recuperado sobre recuperado más aceptado, en pesos.</li>
  <li>No entran las glosas duplicadas ni las anuladas.</li>
</ul></div>

<div class="foot">Motor de Glosas · E.S.E. Hospital Universitario de Santander</div>
</body></html>"""
