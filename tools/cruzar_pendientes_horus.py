"""Las facturas de PENDIENTES en Horus (FOMAG), cruzadas con el motor (P-262, 09-12-2026).

Yesid, 09-12-2026, al contestar el informe de decisiones pendientes (G-73): «P-262: a).
Liste las 117 con el robot (solo lee) y crúcelas con el motor.» El 27-11 la pestaña
PENDIENTES de FOMAG en Horus tenía 117 facturas. Las de la primera hoja llevaban más de
100 días en rojo, y nadie sabía cuáles estaban en el motor.

Son dos pasos, y los dos solo leen:

1. El robot de FOMAG pasa la pestaña PENDIENTES a un CSV. No toca nada en Horus:
       venv\\Scripts\\python.exe tools\\responder_glosas_fomag.py --tab PENDIENTES --listar
           --con-cabeza --reporte "D:\\...\\PENDIENTES_HORUS.csv"
2. Este programa cruza ese CSV con la base del motor, abierta en solo lectura. Deja el
   Excel al lado del CSV: `CRUCE_PENDIENTES_HORUS_<DDMMAAAA>.xlsx`.

Por cada factura de Horus dice:
- si está en el motor, y con qué glosas: código, estado, si el escrito está LISTO o NO
  LISTO, y si se marcó radicada y cuándo;
- el valor de Horus frente al objetado en el motor;
- qué sigue.

No decide nada ni cambia nada. Las copias ocultas de la caja de conceptos
(`DUPLICADA_OCULTA`) no cuentan.

Uso, en el PC del motor, PowerShell normal, sin administrador:
    cd C:\\motor-glosas\\repo
    .\\tools\\CRUZAR_PENDIENTES_HORUS.cmd "D:\\...\\PENDIENTES_HORUS.csv"
"""

from __future__ import annotations

import argparse
import collections
import csv
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

RAIZ = Path(__file__).resolve().parents[1]
for _ruta in (RAIZ, RAIZ / "tools"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

import linea_base_glosas as lb  # noqa: E402 — la base en solo lectura, como F0

SALE_BIEN = lb.SALE_BIEN
SALE_SIN_FACTURAS = lb.SALE_SIN_GLOSAS
SALE_SIN_BASE = lb.SALE_SIN_BASE

#: Lo que trae el CSV del robot (`responder_glosas_fomag.py --listar`).
COLUMNAS_DEL_ROBOT = (
    "nit",
    "fecha_radicacion",
    "radicado",
    "quien_radica",
    "factura",
    "valor",
    "estado",
    "fecha_ratificacion",
    "semaforo",
)
#: Lo que se busca en el nombre de la entidad para saber que es FOMAG. La PPL también la
#: administra la Fiduprevisora, así que «PREVISORA» solo no basta.
_ES_FOMAG = re.compile(r"FOMAG|MAGISTERIO", re.IGNORECASE)
OCULTAS = "DUPLICADA_OCULTA"

#: Los cinco casos, en el orden en que se trabajan, con lo que sigue en cada uno.
NO_ESTA = "No está en el motor"
SIN_ANALIZAR = "Falta analizar en el motor"
NO_LISTO = "Tiene un escrito NO LISTO"
LISTA = "Lista para radicar en Horus"
RADICADA = "El motor la dio por radicada"
CASOS = (NO_ESTA, SIN_ANALIZAR, NO_LISTO, LISTA, RADICADA)
LO_QUE_SIGUE = {
    NO_ESTA: "Cargar la glosa al motor (Importar recepción) para contestarla.",
    SIN_ANALIZAR: "Analizar en el motor {n} glosa(s) de esta factura.",
    NO_LISTO: "Revisar el escrito NO LISTO antes de radicar.",
    LISTA: "Radicar en Horus («🤖 Radicar en Horus»).",
    RADICADA: (
        "El motor la dio por radicada{cuando}, pero Horus la sigue mostrando en PENDIENTES: "
        "mirar si la respuesta quedó en Horus."
    ),
}


def digitos(factura: str) -> str:
    """HUS0000511575, HUS511575 y 511575 son la misma factura."""
    return re.sub(r"\D", "", str(factura or "")).lstrip("0")


@dataclass
class GlosaDelMotor:
    id: int
    factura: str
    eps: str
    codigo: str
    valor: float
    estado: str
    veredicto: Optional[str]
    radicado_en: Optional[str]
    workflow: str = ""

    @property
    def radicada(self) -> bool:
        """La respuesta ya se radicó ante la entidad: la regla del motor
        (`radicacion_eps.esta_radicada_ante_la_entidad`), o la fecha de «Marcar radicada».
        Ojo: el estado «RADICADA» es el de toda glosa que llega, no el de la respondida."""
        from app.services.radicacion_eps import esta_radicada_ante_la_entidad

        return esta_radicada_ante_la_entidad(self) or bool(self.radicado_en)

    @property
    def workflow_state(self) -> str:
        return self.workflow

    def en_pocas_palabras(self) -> str:
        partes = [f"#{self.id}", self.codigo or "sin código", self.estado or "sin estado"]
        if self.veredicto:
            partes.append(self.veredicto.replace("_", " "))
        if self.radicada:
            partes.append(f"radicada {self.radicado_en[:10]}" if self.radicado_en else "radicada")
        return " · ".join(partes)


@dataclass
class Cruce:
    horus: dict
    glosas: list[GlosaDelMotor] = field(default_factory=list)

    @property
    def esta(self) -> bool:
        return bool(self.glosas)

    @property
    def valor_horus(self) -> Optional[float]:
        from app.utils.moneda import parse_valor_cop

        texto = str(self.horus.get("valor") or "").strip()
        return parse_valor_cop(texto) if texto else None

    @property
    def valor_motor(self) -> float:
        return sum(g.valor for g in self.glosas)

    @property
    def otra_entidad(self) -> bool:
        return self.esta and not any(_ES_FOMAG.search(g.eps or "") for g in self.glosas)

    @property
    def _pendientes(self) -> list[GlosaDelMotor]:
        return [g for g in self.glosas if not g.radicada]

    @property
    def caso(self) -> str:
        """Uno de `CASOS`. Lo que falta primero manda: sin analizar antes que NO LISTO."""
        if not self.glosas:
            return NO_ESTA
        if not self._pendientes:
            return RADICADA
        if any(not g.veredicto for g in self._pendientes):
            return SIN_ANALIZAR
        if any(g.veredicto == "NO_LISTO" for g in self._pendientes):
            return NO_LISTO
        return LISTA

    def que_sigue(self) -> str:
        caso = self.caso
        if caso == SIN_ANALIZAR:
            return LO_QUE_SIGUE[caso].format(n=sum(1 for g in self._pendientes if not g.veredicto))
        if caso == RADICADA:
            fechas = sorted({g.radicado_en[:10] for g in self.glosas if g.radicado_en})
            return LO_QUE_SIGUE[caso].format(cuando=f" (el {', '.join(fechas)})" if fechas else "")
        return LO_QUE_SIGUE[caso]


def leer_csv(ruta: Path) -> list[dict]:
    """Las filas del CSV del robot. Sin la columna «factura» no hay qué cruzar."""
    with ruta.open(encoding="utf-8-sig", newline="") as fh:
        lector = csv.DictReader(fh)
        if "factura" not in (lector.fieldnames or []):
            raise ValueError(
                f"El CSV {ruta.name} no trae la columna «factura». Debe ser el que deja el "
                "robot: responder_glosas_fomag.py --tab PENDIENTES --listar --reporte <csv>."
            )
        return [fila for fila in lector if (fila.get("factura") or "").strip()]


def glosas_del_motor(db) -> dict[str, list[GlosaDelMotor]]:
    """Todas las glosas del motor con factura, por los dígitos de la factura."""
    from sqlalchemy import text

    filas = db.execute(
        text(
            "SELECT id, factura, COALESCE(eps,''), COALESCE(codigo_glosa,''), valor_objetado, "
            "COALESCE(estado,''), veredicto_radicar, radicado_en, COALESCE(workflow_state,'') "
            "FROM historial "
            "WHERE factura IS NOT NULL AND TRIM(factura) != '' AND COALESCE(estado,'') != :oculta"
        ),
        {"oculta": OCULTAS},
    ).fetchall()
    from app.utils.moneda import parse_valor_cop

    por_factura: dict[str, list[GlosaDelMotor]] = collections.defaultdict(list)
    for f in filas:
        clave = digitos(f[1])
        if not clave:
            continue
        por_factura[clave].append(
            GlosaDelMotor(
                id=int(f[0]),
                factura=str(f[1]),
                eps=str(f[2]),
                codigo=str(f[3]),
                valor=float(parse_valor_cop(f[4]) if f[4] is not None else 0.0),
                estado=str(f[5]),
                veredicto=f[6] or None,
                radicado_en=str(f[7]) if f[7] else None,
                workflow=str(f[8]),
            )
        )
    return por_factura


def cruzar(filas: list[dict], por_factura: dict[str, list[GlosaDelMotor]]) -> list[Cruce]:
    return [Cruce(horus=f, glosas=list(por_factura.get(digitos(f["factura"]), []))) for f in filas]


def resumen(cruces: list[Cruce]) -> list[tuple[str, int]]:
    """Cuántas facturas de Horus hay en cada caso, en el orden en que se trabajan."""
    cuenta = collections.Counter(c.caso for c in cruces)
    return [(k, cuenta[k]) for k in CASOS if cuenta[k]]


def _pesos(valor: Optional[float]) -> str:
    if valor is None:
        return "—"
    return "$ " + f"{valor:,.0f}".replace(",", ".")


def en_pantalla(cruces: list[Cruce], csv_ruta: Path) -> str:
    total = len(cruces)
    estan = sum(1 for c in cruces if c.esta)
    lineas = [
        f"PENDIENTES de Horus (FOMAG) cruzadas con el motor — {csv_ruta.name}",
        f"  Facturas en el CSV: {total}. En el motor: {estan}. No están: {total - estan}.",
        "",
        "Por factura de Horus:",
    ]
    lineas += [
        f"  {n:>4}  {k}. {LO_QUE_SIGUE[k].format(n='sus', cuando='')}" for k, n in resumen(cruces)
    ]
    otras = [c for c in cruces if c.otra_entidad]
    if otras:
        lineas.append(
            f"\n{len(otras)} factura(s) están en el motor con una entidad que no dice FOMAG: "
            "la hoja CRUCE dice cuál. Revisar si la glosa se cargó con otra entidad."
        )
    lineas.append(
        "\nNo se cambió nada: la base se abrió en solo lectura. El detalle va en el Excel."
    )
    return "\n".join(lineas)


def escribir_excel(ruta: Path, cruces: list[Cruce], csv_ruta: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    libro = Workbook()
    hoja = libro.active
    hoja.title = "RESUMEN"
    negrita = Font(bold=True)
    hoja.append(["PENDIENTES de Horus (FOMAG) cruzadas con el motor (P-262)"])
    hoja["A1"].font = Font(bold=True, size=13)
    hoja.append([f"CSV del robot: {csv_ruta.name}"])
    hoja.append([f"Hecho: {datetime.now().strftime('%d-%m-%Y %H:%M')}. Solo lectura."])
    hoja.append([])
    hoja.append(["Caso", "Facturas", "Qué sigue"])
    for celda in hoja[5]:
        celda.font = negrita
    for k, n in resumen(cruces):
        hoja.append([k, n, LO_QUE_SIGUE[k].format(n="sus", cuando="")])
    hoja.append(["Total", len(cruces)])
    hoja.column_dimensions["A"].width = 34
    hoja.column_dimensions["B"].width = 10
    hoja.column_dimensions["C"].width = 95

    encabezado = [
        "Factura (Horus)",
        "Radicado (Horus)",
        "Fecha de radicación (Horus)",
        "Valor (Horus)",
        "Estado (Horus)",
        "Semáforo (Horus)",
        "¿Está en el motor?",
        "Glosas en el motor",
        "Valor objetado en el motor",
        "¿Cuadra el valor?",
        "Entidad en el motor",
        "Las glosas del motor (n.º · código · estado · escrito · radicada)",
        "Caso",
        "Qué sigue",
    ]
    relleno = PatternFill("solid", fgColor="DDEBF7")

    def hoja_de(nombre: str, lista: list[Cruce]):
        h = libro.create_sheet(nombre)
        h.append(encabezado)
        for celda in h[1]:
            celda.font = negrita
            celda.fill = relleno
            celda.alignment = Alignment(wrap_text=True, vertical="top")
        for c in lista:
            vh, vm = c.valor_horus, c.valor_motor
            cuadra = (
                "—" if (vh is None or not c.esta) else ("Sí" if round(vh) == round(vm) else "No")
            )
            h.append(
                [
                    c.horus.get("factura", ""),
                    c.horus.get("radicado", ""),
                    c.horus.get("fecha_radicacion", ""),
                    vh,
                    c.horus.get("estado", ""),
                    c.horus.get("semaforo", ""),
                    "Sí" if c.esta else "No",
                    len(c.glosas),
                    vm if c.esta else None,
                    cuadra,
                    " / ".join(sorted({g.eps for g in c.glosas if g.eps})),
                    "\n".join(g.en_pocas_palabras() for g in c.glosas),
                    c.caso,
                    c.que_sigue(),
                ]
            )
        anchos = (17, 14, 14, 14, 16, 12, 10, 9, 16, 10, 34, 60, 26, 60)
        for col, ancho in zip("ABCDEFGHIJKLMN", anchos):
            h.column_dimensions[col].width = ancho
        for fila in h.iter_rows(min_row=2):
            for celda in fila:
                celda.alignment = Alignment(wrap_text=True, vertical="top")
            fila[3].number_format = fila[8].number_format = '"$" #,##0'
        h.freeze_panes = "B2"

    hoja_de("CRUCE", cruces)
    hoja_de("NO ESTAN EN EL MOTOR", [c for c in cruces if not c.esta])
    libro.save(ruta)


def main(argv: Optional[list[str]] = None, *, url: Optional[str] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("csv", type=Path, help="el CSV que deja el robot (--listar)")
    parser.add_argument("--salida", type=Path, help="carpeta del Excel (por defecto, la del CSV)")
    args = parser.parse_args(argv)

    if not args.csv.is_file():
        print(f"No está el CSV: {args.csv}")
        return SALE_SIN_BASE
    try:
        filas = leer_csv(args.csv)
    except ValueError as e:
        print(str(e))
        return SALE_SIN_BASE
    if not filas:
        print(f"El CSV {args.csv.name} no trae ninguna factura: no hay qué cruzar.")
        return SALE_SIN_FACTURAS

    try:
        url = url or lb.url_de_la_base()
        print(f"Leyendo en solo lectura: {lb.describir_base(url)}…", flush=True)
        motor = lb.abrir_en_lectura(url)
        from sqlalchemy.orm import Session

        try:
            with Session(motor) as db:
                cruces = cruzar(filas, glosas_del_motor(db))
        finally:
            motor.dispose()
    except lb.SinBase as e:
        print(f"\n{e}")
        return SALE_SIN_BASE
    except Exception as e:  # noqa: BLE001 — la base caída o ilegible se dice en claro
        print(f"\nNo se pudo leer la base: {type(e).__name__}: {e}")
        return SALE_SIN_BASE

    print(en_pantalla(cruces, args.csv))
    carpeta = args.salida or args.csv.parent
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"CRUCE_PENDIENTES_HORUS_{datetime.now().strftime('%d%m%Y')}.xlsx"
    escribir_excel(ruta, cruces, args.csv)
    print(f"\nExcel: {ruta}")
    return SALE_BIEN


if __name__ == "__main__":
    raise SystemExit(main())
