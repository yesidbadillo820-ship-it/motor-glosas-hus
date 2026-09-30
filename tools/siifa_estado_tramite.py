#!/usr/bin/env python3
"""siifa_estado_tramite.py — En qué etapa va cada glosa, y a quién le toca mover.

El panel «Avance de auditoría» del portal muestra las cinco etapas del trámite
para UNA factura a la vez. Con 2.600 seguimientos, saber cuáles están
esperando algo del hospital son cientos de clics. Este informe lo responde de
una para todas: qué se ganó, qué se perdió, qué está esperando a la EPS y
—lo que de verdad importa— QUÉ TIENE QUE HACER EL HOSPITAL Y CUÁNDO SE VENCE.

LAS CINCO ETAPAS Y SUS PLAZOS (Res. 2284/2023, Ley 1438/2011 art. 57):

    1. Formulación de la glosa            EPS   20 días hábiles
    2. Respuesta del hospital             HUS   15 días hábiles
    3. Decisión inicial (levanta/reitera) EPS   10 días hábiles
    4. Subsanación de lo no levantado     HUS    7 días hábiles   <-- OJO
    5. Decisión final y pago              EPS    5 días hábiles

La etapa 4 es la trampa: la EPS reitera y el reloj del hospital arranca sin
que nadie avise. Son SIETE días hábiles, menos de la mitad que en la primera
respuesta. Una glosa reiterada que no se subsana queda en firme.

USO:
    py siifa_estado_tramite.py --informe "D:\\...\\informe_13AGO.xlsx"

    REM Con Excel de salida, para trabajar sobre él
    py siifa_estado_tramite.py --informe "D:\\...\\informe_13AGO.xlsx" ^
        --salida "D:\\...\\ESTADO_TRAMITE.xlsx"

    REM Sólo lo que le toca al hospital (lo urgente)
    py siifa_estado_tramite.py --informe "D:\\...\\informe.xlsx" --solo-accion-hus

SOBRE LOS DÍAS HÁBILES: se cuentan de lunes a viernes, SIN descontar los
festivos de Colombia. Un festivo alarga el plazo, así que este informe avisa
un poco antes de lo estricto —nunca después—, que es como debe ser una alerta.

INSTALACIÓN (una vez):
    py -m pip install openpyxl
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _dinero import a_entero  # noqa: E402
import siifa_perfiles as perfiles  # noqa: E402
from siifa_novedades import valor_total  # noqa: E402

# Plazos en días hábiles. Cambiarlos acá si cambia la norma.
PLAZO_RESPUESTA_HUS = 15
PLAZO_DECISION_EPS = 10
PLAZO_SUBSANACION_HUS = 7
PLAZO_DECISION_FINAL_EPS = 5

# Las DEVOLUCIONES tienen su propio trámite (art. 6, Res. 2284/2023),
# confirmado en el Manual de Interoperabilidad del Módulo 3 v1.0.2: la EPS
# formula UNA única vez (5 días hábiles desde la radicación), el prestador
# responde (5 días; el silencio es aceptación tácita y nota crédito) y la
# EPS acepta o reitera (5 días; si calla, la devolución se entiende
# injustificada). NO EXISTE etapa de subsanación para devoluciones — ni en
# la norma ni en la API (no hay SeguimientoFacturaDevolucion/
# ReiteracionRespuesta): una devolución reiterada se resuelve por fuera de
# SIIFA (refacturar, nota crédito o conciliación).
PLAZO_RESPUESTA_DEVOLUCION = 5
PLAZO_DECISION_DEVOLUCION = 5

# Las etapas, en el orden del panel del portal. El orden importa: manda cómo
# se ordena el informe y en qué grupo cae cada glosa.
SIN_RESPONDER = "1. Sin responder"
ESPERANDO_EPS = "2. Respondida, esperando decisión de la EPS"
ACEPTADA_HOSPITAL = "2. Aceptada por el hospital — cerrada"
LEVANTADA = "3. Levantada — ganada"
POR_SUBSANAR = "4. Reiterada — falta subsanar"
DEV_REITERADA = "4. Devolución reiterada — sin más trámite en SIIFA"
SUBSANADA = "5. Subsanada, esperando decisión final"
CERRADA = "6. Con decisión final"

# Las respuestas con las que el HOSPITAL ACEPTA: RE9702 la glosa y RE9701 la
# devolución (docs/CONTEXTO_SIIFA.md). Aceptada, esa plata no se pelea más y la
# EPS no tiene nada que decidir. Sin esta distinción caían en «esperando a la
# EPS»: a los 10 días el informe acusaba a la EPS de mora, y en una devolución
# decía que «se entiende INJUSTIFICADA» —una victoria inventada sobre algo que
# el propio hospital aceptó—.
CODIGOS_ACEPTA = {"RE9701", "RE9702"}

# Decisiones de la EPS que se reconocen por el código cuando SIIFA no manda el
# texto (docs/CONTEXTO_SIIFA.md): GTL002 es «glosa totalmente levantada». Sin
# esto, un GTL002 sin descripción caía en «reiterada — falta subsanar» y el
# informe mandaba a pelear una glosa ya ganada.
CODIGOS_LEVANTADA = {"GTL002"}

# Los códigos con que se responde una DEVOLUCIÓN (grupo RESPUESTA_DEV_PTS_PSS).
# RE9501 alega que la EPS devolvió fuera de término; RE9601, que la devolución
# es injustificada. Sólo con esos dos —y respondidos a tiempo— se puede cantar
# el art. 6.3 si la EPS calla.
CODIGO_DEV_EXTEMPORANEA = "RE9501"
CODIGOS_DEV_NO_ACEPTA = {"RE9501", "RE9601"}

# A quién le toca mover en cada etapa.
LE_TOCA = {
    SIN_RESPONDER: "HOSPITAL",
    ESPERANDO_EPS: "EPS",
    ACEPTADA_HOSPITAL: "—",
    LEVANTADA: "—",
    POR_SUBSANAR: "HOSPITAL",
    DEV_REITERADA: "HOSPITAL (fuera de SIIFA)",
    SUBSANADA: "EPS",
    CERRADA: "—",
}

PLAZO_DE = {
    SIN_RESPONDER: PLAZO_RESPUESTA_HUS,
    ESPERANDO_EPS: PLAZO_DECISION_EPS,
    POR_SUBSANAR: PLAZO_SUBSANACION_HUS,
    SUBSANADA: PLAZO_DECISION_FINAL_EPS,
}

COLUMNAS_SALIDA = [
    "etapa",
    "le_toca_a",
    "dias_habiles_corridos",
    "vence",
    "situacion",
    "numero_factura",
    "tipo_seguimiento",
    "razon_social_eps",
    "valor_glosa",
    "codigo_glosa",
    "codigo_respuesta",
    "descripcion_reiteracion",
    "fecha_formulacion",
    "fecha_respuesta",
    "id_seguimiento_factura_glosa",
]


def habiles(desde: date, hasta: date) -> int:
    """Días hábiles (lunes a viernes) entre dos fechas, sin contar festivos."""
    if hasta <= desde:
        return 0
    n, d = 0, desde
    while d < hasta:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return n


def sumar_habiles(desde: date, dias: int) -> date:
    d, n = desde, 0
    while n < dias:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return d


def _fecha(valor: object) -> date | None:
    if valor in (None, ""):
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()[:10]
    try:
        return date.fromisoformat(texto)
    except ValueError:
        return None


def clasificar(fila: dict) -> str:
    """En qué etapa está esta glosa.

    Se mira la DESCRIPCIÓN de la decisión, no el código: SIIFA usa GTL002 para
    una glosa levantada, GRE003 para una reiterada y DRE003 para una
    devolución reiterada, y esa lista puede crecer. La palabra «levantada» o
    «reiterada» en el texto es lo estable.
    """
    respondida = str(fila.get("tiene_respuesta", "")).strip().upper() == "SI"
    if not respondida:
        return SIN_RESPONDER

    decision = str(fila.get("descripcion_reiteracion") or "").strip().lower()
    codigo_decision = str(fila.get("codigo_reiteracion") or "").strip()
    if not decision and not codigo_decision:
        if str(fila.get("codigo_respuesta") or "").strip().upper() in CODIGOS_ACEPTA:
            return ACEPTADA_HOSPITAL
        return ESPERANDO_EPS

    # Una glosa levantada PARCIALMENTE deja un resto vivo que el hospital
    # todavía puede subsanar: no se puede dar por ganada.
    if "levantada" in decision and "parcial" not in decision:
        return LEVANTADA
    if not decision and codigo_decision.upper() in CODIGOS_LEVANTADA:
        return LEVANTADA

    codigo_subsanacion = str(fila.get("codigo_reiteracion_respuesta") or "").strip().upper()
    if codigo_subsanacion in CODIGOS_ACEPTA:
        # El hospital aceptó en la subsanación: tampoco hay nada que decidir.
        return ACEPTADA_HOSPITAL
    subsanada = bool(codigo_subsanacion)
    if not subsanada:
        # Una DEVOLUCIÓN reiterada no tiene etapa de subsanación: el art. 6
        # de la Res. 2284/2023 termina ahí el trámite, y la API no tiene
        # puerta para responderla. Meterla en la etapa 4 inventaba un plazo
        # de 7 días que no existe.
        if _es_devolucion(fila):
            return DEV_REITERADA
        return POR_SUBSANAR
    return SUBSANADA


def _es_devolucion(fila: dict) -> bool:
    return str(fila.get("tipo_seguimiento") or "").strip().upper().startswith("DEVOL")


def fecha_base(fila: dict, etapa: str) -> date | None:
    """Desde cuándo corre el plazo de la etapa en que está la glosa."""
    if etapa == SIN_RESPONDER:
        return _fecha(fila.get("fecha_formulacion"))
    if etapa == SUBSANADA:
        # Los 5 días de la decisión final corren desde la SUBSANACIÓN, y esa
        # fecha no viene en el informe. Usar la de la primera respuesta daba
        # «VENCIDA» sobre una subsanación cargada esa misma mañana —y una mora
        # inventada de la EPS es un reclamo que no se puede sostener—.
        return None
    if etapa == POR_SUBSANAR:
        # Los 7 días del hospital corren desde la REITERACIÓN, y esa fecha
        # tampoco viene en el informe. Contarlos desde la respuesta del
        # hospital daba «VENCIDA» a casi toda reiterada —la EPS tiene 10 días
        # para decidir y el hospital sólo 7—, y una glosa que todavía se puede
        # subsanar se daba por perdida. Mismo error que el de la etapa 5.
        return None
    # De la decisión inicial de la EPS tampoco viene fecha propia, pero ahí sí
    # se puede contar desde la respuesta del hospital: es lo más tarde que
    # pudo haber ocurrido, y por tanto la cuenta más conservadora.
    return _fecha(fila.get("fecha_respuesta"))


def evaluar(filas: list[dict], hoy: date) -> list[dict]:
    """Le pone a cada glosa su etapa, su plazo y su situación."""
    salida = []
    for f in filas:
        etapa = clasificar(f)
        plazo = PLAZO_DE.get(etapa)
        if _es_devolucion(f):
            # El reloj de las devoluciones es el del art. 6: 5/5/5 hábiles.
            if etapa == SIN_RESPONDER:
                plazo = PLAZO_RESPUESTA_DEVOLUCION
            elif etapa == ESPERANDO_EPS:
                plazo = PLAZO_DECISION_DEVOLUCION
        base = fecha_base(f, etapa)
        corridos = vence = None
        futura = etapa == SIN_RESPONDER and base is not None and base > hoy
        if plazo is not None and base is not None and not futura:
            corridos = habiles(base, hoy)
            vence = sumar_habiles(base, plazo)
        if futura:
            # SANITAS registró glosas de Socorro con día y mes invertidos
            # (09-10 y 09-11-2026). SIIFA no deja responder con fecha anterior
            # a la formulación: no es un plazo corriendo, es un error de la EPS.
            situacion = (
                f"Formulada con fecha futura ({base.strftime('%d/%m/%Y')}, error de la EPS): "
                "SIIFA no deja responder antes de esa fecha"
            )
        elif etapa == DEV_REITERADA:
            situacion = (
                "Sin más trámite en SIIFA (art. 6, Res. 2284/2023): "
                "refacturar, nota crédito o conciliación"
            )
        elif etapa == ACEPTADA_HOSPITAL:
            situacion = "Cerrada: el hospital la aceptó, no se pelea más"
        elif plazo is None:
            situacion = "Cerrada"
        elif etapa == SUBSANADA:
            situacion = (
                "Esperando a la EPS (5 días hábiles desde la subsanación; el informe no "
                "trae esa fecha ni la decisión final)"
            )
        elif etapa == POR_SUBSANAR:
            situacion = (
                "Subsanar YA: 7 días hábiles desde la reiteración (el informe no trae la "
                "fecha de la reiteración)"
            )
        elif corridos is None:
            situacion = "Sin fecha para calcular"
        elif corridos > plazo and etapa == ESPERANDO_EPS and _es_devolucion(f):
            situacion = _devolucion_sin_reiterar(f, corridos - plazo)
        elif corridos > plazo:
            situacion = f"VENCIDA hace {corridos - plazo} día(s) hábil(es)"
        else:
            situacion = f"Quedan {plazo - corridos} día(s) hábil(es)"
        salida.append(
            {
                **f,
                "etapa": etapa,
                "le_toca_a": LE_TOCA[etapa],
                "dias_habiles_corridos": corridos if corridos is not None else "",
                "vence": vence.isoformat() if vence else "",
                "situacion": situacion,
            }
        )
    return salida


def _devolucion_sin_reiterar(fila: dict, dias: int) -> str:
    """La EPS dejó pasar sus 5 días sin reiterar una devolución respondida.

    Art. 6.3: la devolución se entiende injustificada —una victoria—, pero
    sólo si el hospital respondió a tiempo (6.2: 5 días hábiles; si no, calló
    y aceptó) y con un código de devolución que no la acepta. Cantar la
    victoria sin mirar eso era afirmar algo que la norma no respalda.
    """
    codigo = str(fila.get("codigo_respuesta") or "").strip().upper()
    if codigo not in CODIGOS_DEV_NO_ACEPTA:
        return (
            f"Respondida con un código que no es de devolución ({codigo or 'sin código'}): "
            "revisar en el portal; no se alega el art. 6.3"
        )
    if codigo != CODIGO_DEV_EXTEMPORANEA:
        # Con RE9501 lo que cuenta es que la EPS devolvió tarde, no cuándo
        # respondió el hospital.
        formulada = _fecha(fila.get("fecha_formulacion"))
        respondida = _fecha(fila.get("fecha_respuesta"))
        if formulada is None or respondida is None:
            return "Sin fechas para saber si el hospital respondió a tiempo: no se alega el 6.3"
        if habiles(formulada, respondida) > PLAZO_RESPUESTA_DEVOLUCION:
            return (
                "Respuesta del hospital registrada fuera de los 5 días del art. 6.2 "
                "(revisar la fecha real en Dinámica): no se alega el 6.3"
            )
    return (
        f"VENCIDA hace {dias} día(s) hábil(es) — la devolución se entiende INJUSTIFICADA (art. 6.3)"
    )


def le_toca_al_hospital(fila: dict) -> bool:
    """Lo que tiene que mover el hospital, en SIIFA o por fuera.

    Las devoluciones reiteradas son «HOSPITAL (fuera de SIIFA)»: comparar con
    «HOSPITAL» a secas las sacaba de la lista de acción y de --solo-accion-hus,
    y el 13-08 eran justo lo único pendiente del hospital ($14.049.088).
    """
    return str(fila.get("le_toca_a") or "").startswith("HOSPITAL")


def resumen(evaluadas: list[dict]) -> list[tuple]:
    """Cuántas y cuánto vale cada etapa, en el orden del trámite.

    El valor se calcula con valor_total(), que sabe que una devolución vale
    una vez por factura aunque tenga mil líneas. Sumar `valor_glosa` a secas
    daba $25.221 millones en la etapa 2 —donde hay $310 millones—.
    """
    agg: dict[str, list] = defaultdict(list)
    for f in evaluadas:
        agg[f["etapa"]].append(f)
    orden = [
        SIN_RESPONDER,
        ESPERANDO_EPS,
        ACEPTADA_HOSPITAL,
        LEVANTADA,
        POR_SUBSANAR,
        DEV_REITERADA,
        SUBSANADA,
        CERRADA,
    ]
    return [
        (
            e,
            LE_TOCA[e],
            len(agg[e]),
            len({str(f.get("numero_factura") or "") for f in agg[e]}),
            valor_total(agg[e]),
            # En las etapas sin fecha en el informe no se sabe si está vencida:
            # un 0 ahí afirmaba «nada vencido» sobre reiteradas de febrero.
            SIN_FECHA
            if e in ETAPAS_SIN_FECHA
            else sum(1 for f in agg[e] if str(f["situacion"]).startswith("VENCIDA")),
        )
        for e in orden
        if e in agg
    ]


SIN_FECHA = "sin fecha"
ETAPAS_SIN_FECHA = {POR_SUBSANAR, SUBSANADA}


def _vencida(f: dict) -> bool:
    return str(f.get("situacion") or "").startswith("VENCIDA")


def _futura(f: dict) -> bool:
    return str(f.get("situacion") or "").startswith("Formulada con fecha futura")


def urgencia(f: dict) -> tuple:
    """Orden de la lista de acción: primero lo que ya se venció, después lo
    que vence antes, y al final lo que no depende de un plazo en SIIFA.

    Ordenar sólo por valor dejaba arriba los renglones de una devolución —cada
    uno trae el valor de la factura entera— y la glosa que vencía mañana
    quedaba fuera de las 25 que se ven en pantalla.
    """
    valor = -a_entero(f.get("valor_glosa"))
    if _vencida(f):
        return (0, "", valor)
    if f["etapa"] == SIN_RESPONDER and not _futura(f):
        return (1, str(f.get("vence") or "9999"), valor)
    if f["etapa"] == POR_SUBSANAR:
        return (2, "", valor)
    if f["etapa"] == DEV_REITERADA:
        return (4, "", valor)
    return (3, "", valor)


def _una_por_devolucion(filas: list[dict]) -> list[tuple[dict, int]]:
    """Para la pantalla: los renglones de una misma devolución en la misma
    situación se muestran una vez, con cuántos son. SIIFA repite la factura en
    cada renglón, y 170 renglones de una devolución tapaban todo lo demás."""
    salida: list[tuple[dict, int]] = []
    vistas: dict[tuple, int] = {}
    for f in filas:
        if not _es_devolucion(f):
            salida.append((f, 1))
            continue
        clave = (str(f.get("numero_factura") or ""), f["etapa"], f["situacion"])
        if clave in vistas:
            fila, n = salida[vistas[clave]]
            salida[vistas[clave]] = (fila, n + 1)
        else:
            vistas[clave] = len(salida)
            salida.append((f, 1))
    return salida


def _facturas(filas: list[dict]) -> int:
    return len({str(f.get("numero_factura") or "") for f in filas})


def _pesos(valor: object) -> str:
    return f"${a_entero(valor):,}".replace(",", ".")


def mostrar(evaluadas: list[dict], hoy: date) -> None:
    print()
    print("=" * 88)
    print(f"ESTADO DEL TRÁMITE DE GLOSAS EN SIIFA — al {hoy.strftime('%d/%m/%Y')}")
    print("=" * 88)
    print()
    print(f"{'Etapa':<45}{'Le toca a':<11}{'Ítems':>7}{'Valor':>17}{'Vencidas':>9}")
    print("-" * 88)
    for etapa, toca, n, _f, v, venc in resumen(evaluadas):
        marca = str(venc) if venc else "-"
        print(f"{etapa:<45}{toca:<11}{n:>7}{_pesos(v):>17}{marca:>9}")
    print("-" * 88)
    # El total se saca de todas juntas y no sumando la columna: si una misma
    # devolución tiene líneas en dos etapas, cada renglón la cuenta entera.
    print(
        f"{'TOTAL (cada devolución una vez)':<56}{len(evaluadas):>7}"
        f"{_pesos(valor_total(evaluadas)):>17}"
    )

    # Lo que le toca al hospital va aparte y de primero: es lo accionable.
    mias = [f for f in evaluadas if le_toca_al_hospital(f)]
    if mias:
        print()
        print("LO QUE LE TOCA AL HOSPITAL")
        print("-" * 88)
        vencidas = [f for f in mias if _vencida(f)]
        if vencidas:
            print(f"  {len(vencidas)} con el plazo VENCIDO — {_pesos(valor_total(vencidas))}")
        por_subsanar = [f for f in mias if f["etapa"] == POR_SUBSANAR]
        if por_subsanar:
            print(
                f"  {len(por_subsanar)} reiteradas por subsanar — "
                f"{_pesos(valor_total(por_subsanar))} — plazo desconocido: el informe "
                "no trae la fecha de la reiteración"
            )
        futuras = [f for f in mias if _futura(f)]
        if futuras:
            print(
                f"  {len(futuras)} con fecha de formulación futura (error de la EPS) — "
                f"{_pesos(valor_total(futuras))}"
            )
        por_fuera = [f for f in mias if f["etapa"] == DEV_REITERADA]
        if por_fuera:
            print(
                f"  {_facturas(por_fuera)} devolución(es) reiterada(s) ({len(por_fuera)} "
                f"renglones) — {_pesos(valor_total(por_fuera))} — por fuera de SIIFA "
                "(refacturar, nota crédito o conciliación)"
            )
        apartadas = {id(f) for f in vencidas + por_subsanar + futuras + por_fuera}
        proximas = [f for f in mias if id(f) not in apartadas]
        if proximas:
            print(f"  {len(proximas)} dentro del plazo — {_pesos(valor_total(proximas))}")
        print()
        print(f"  {'Factura':<13}{'Etapa':<32}{'Valor':>14}  Situación")
        lista = _una_por_devolucion(sorted(mias, key=urgencia))
        for f, n in lista[:25]:
            renglones = f" ({n} renglones)" if n > 1 else ""
            print(
                f"  {str(f.get('numero_factura') or ''):<13}"
                f"{f['etapa'][:31]:<32}"
                f"{_pesos(f.get('valor_glosa')):>14}  {f['situacion']}{renglones}"
            )
        if len(lista) > 25:
            print(f"  ... y {len(lista) - 25} más (están en el Excel).")

    ganadas = [f for f in evaluadas if f["etapa"] == LEVANTADA]
    if ganadas:
        print()
        print("GLOSAS LEVANTADAS (la EPS le dio la razón al hospital)")
        print("-" * 88)
        for f in sorted(ganadas, key=lambda x: -a_entero(x.get("valor_glosa"))):
            print(
                f"  {str(f.get('numero_factura') or ''):<13}"
                f"{str(f.get('codigo_glosa') or ''):<9}"
                f"{_pesos(f.get('valor_glosa')):>14}   {str(f.get('razon_social_eps'))[:34]}"
            )
        print(f"  {'TOTAL RECUPERADO':<22}{_pesos(valor_total(ganadas)):>14}")

    # La EPS también tiene plazos. Si se pasa, es incumplimiento reclamable.
    morosas = [
        f
        for f in evaluadas
        if f["le_toca_a"] == "EPS" and str(f["situacion"]).startswith("VENCIDA")
    ]
    if morosas:
        por_eps: dict[str, list] = defaultdict(list)
        for f in morosas:
            por_eps[str(f.get("razon_social_eps") or "?")[:40]].append(f)
        print()
        print("LA EPS ESTÁ EN MORA (respondimos y no ha decidido dentro de su plazo)")
        print("-" * 88)
        for k, grupo in sorted(por_eps.items(), key=lambda kv: -valor_total(kv[1])):
            print(f"  {k:<44}{len(grupo):>7}{_pesos(valor_total(grupo)):>17}")
    print()


def escribir_xlsx(evaluadas: list[dict], ruta: Path) -> None:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise SystemExit("ERROR: falta openpyxl. py -m pip install openpyxl") from None

    azul = PatternFill("solid", fgColor="1F4E78")
    blanco = Font(bold=True, color="FFFFFF")
    rojo = PatternFill("solid", fgColor="FFC7CE")
    verde = PatternFill("solid", fgColor="C6EFCE")
    ambar = PatternFill("solid", fgColor="FFF2CC")

    wb = Workbook()

    def hoja(nombre: str, filas: list[dict]):
        ws = wb.create_sheet(nombre)
        for c, h in enumerate(COLUMNAS_SALIDA, 1):
            cell = ws.cell(row=1, column=c, value=h)
            cell.fill = azul
            cell.font = blanco
        for r, f in enumerate(filas, start=2):
            for c, h in enumerate(COLUMNAS_SALIDA, 1):
                valor = a_entero(f.get(h)) if h == "valor_glosa" else f.get(h, "")
                cell = ws.cell(row=r, column=c, value=valor)
                cell.alignment = Alignment(vertical="top")
                if h == "valor_glosa":
                    cell.number_format = '"$"#,##0'
            if str(f["situacion"]).startswith("VENCIDA"):
                ws.cell(row=r, column=COLUMNAS_SALIDA.index("situacion") + 1).fill = rojo
            elif f["etapa"] == LEVANTADA:
                ws.cell(row=r, column=COLUMNAS_SALIDA.index("etapa") + 1).fill = verde
            elif le_toca_al_hospital(f):
                ws.cell(row=r, column=COLUMNAS_SALIDA.index("etapa") + 1).fill = ambar
        anchos = {"etapa": 42, "situacion": 30, "razon_social_eps": 32, "numero_factura": 14}
        for c, h in enumerate(COLUMNAS_SALIDA, 1):
            ws.column_dimensions[get_column_letter(c)].width = anchos.get(h, 16)
        ws.freeze_panes = "A2"
        return ws

    ws0 = wb.active
    ws0.title = "RESUMEN"
    encabezado = ["Etapa", "Le toca a", "Ítems", "Facturas", "Valor", "Con plazo vencido"]
    ws0.append(encabezado)
    for c in range(1, len(encabezado) + 1):
        ws0.cell(row=1, column=c).fill = azul
        ws0.cell(row=1, column=c).font = blanco
    for etapa, toca, n, nf, v, venc in resumen(evaluadas):
        ws0.append([etapa, toca, n, nf, v, venc])
        ws0.cell(row=ws0.max_row, column=5).number_format = '"$"#,##0'
        if isinstance(venc, int) and venc:
            ws0.cell(row=ws0.max_row, column=6).fill = rojo
    # Sumar la columna de arriba cuenta dos veces una devolución con líneas en
    # dos etapas: el total va calculado aparte, con la misma regla de siempre.
    facturas = len({str(f.get("numero_factura") or "") for f in evaluadas})
    ws0.append(
        ["TOTAL (cada devolución una vez)", "", len(evaluadas), facturas, valor_total(evaluadas)]
    )
    for c in range(1, 6):
        ws0.cell(row=ws0.max_row, column=c).font = Font(bold=True)
    ws0.cell(row=ws0.max_row, column=5).number_format = '"$"#,##0'
    for col, ancho in (("A", 44), ("B", 12), ("C", 9), ("D", 10), ("E", 18), ("F", 18)):
        ws0.column_dimensions[col].width = ancho

    mias = [f for f in evaluadas if le_toca_al_hospital(f)]
    if mias:
        hoja("ACCION_HOSPITAL", sorted(mias, key=urgencia))
    ganadas = [f for f in evaluadas if f["etapa"] == LEVANTADA]
    if ganadas:
        hoja("LEVANTADAS", sorted(ganadas, key=lambda x: -a_entero(x.get("valor_glosa"))))
    morosas = [
        f
        for f in evaluadas
        if f["le_toca_a"] == "EPS" and str(f["situacion"]).startswith("VENCIDA")
    ]
    if morosas:
        hoja("EPS_EN_MORA", sorted(morosas, key=lambda x: -a_entero(x.get("valor_glosa"))))
    hoja("TODO", evaluadas)

    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(ruta))
    print(f"Informe guardado: {ruta}\n")


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--informe", required=True, help="Informe de siifa_reporte_seguimientos.py.")
    ap.add_argument("--salida", help="Excel de salida (opcional).")
    ap.add_argument(
        "--solo-accion-hus",
        action="store_true",
        help="Deja sólo lo que está esperando al hospital.",
    )
    ap.add_argument("--hoy", help="Fecha de corte (2026-08-13). Por defecto, hoy.")
    perfiles.agregar_argumento(ap)
    args = ap.parse_args()
    ips = perfiles.buscar(args.ips)
    perfiles.anunciar(ips)

    # Se reutiliza el lector del comparador: un solo sitio que sabe leer el
    # informe de seguimientos, para que no se dupliquen las columnas.
    from siifa_novedades import leer_informe

    filas = leer_informe(Path(args.informe))
    perfiles.verificar_informe(ips, filas)
    hoy = date.fromisoformat(args.hoy) if args.hoy else date.today()
    evaluadas = evaluar(filas, hoy)
    if args.solo_accion_hus:
        evaluadas = [f for f in evaluadas if le_toca_al_hospital(f)]

    mostrar(evaluadas, hoy)
    if args.salida:
        escribir_xlsx(evaluadas, Path(args.salida))


if __name__ == "__main__":
    main()
