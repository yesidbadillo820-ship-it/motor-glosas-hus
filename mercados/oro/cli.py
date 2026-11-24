"""Programa de consola del bot del oro.

python -m mercados.oro analizar                 # el informe del día (y la página)
python -m mercados.oro medir                    # ¿funcionan las estrategias de las guías?
python -m mercados.oro riesgo --capital 1000 --riesgo 1 --stop 20
python -m mercados.oro plan --meta 4 --perdida 10 --dias 60
python -m mercados.oro preguntar "¿por qué baja el oro si los bancos centrales compran?"
python -m mercados.oro fuentes                  # los documentos y las fichas
python -m mercados.oro actualizar               # vuelve a bajar todos los datos
python -m mercados.oro exportar                 # la página para el celular
python -m mercados.oro banco                    # más de 1.000 estrategias medidas en el oro
python -m mercados.oro fondeo DON-55-20-intradia-ambos-s2   # el reto de una cuenta de fondeo
python -m mercados.oro videos "D:\\carpeta\\con\\HistData"  # las estrategias de los videos, en minutos

Con ``--csv su_archivo.csv`` se usa el histórico del XAUUSD que usted exporte
de su plataforma (MetaTrader, TradingView…) en vez del futuro de Yahoo.
"""

from __future__ import annotations

import argparse
import os
import webbrowser
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ..datos import ArchivoIlegible
from ..enlace import enlace_celular
from . import (
    ADVERTENCIA,
    analisis,
    banco,
    conocimiento,
    estrategias,
    fondeo,
    ia,
    informe,
    intradia,
    riesgo,
    web,
)
from .fuentes import FuenteCaida, cargar

Salida = Callable[[str], None]

DESTINO_CELULAR = Path("static/oro")


def carpeta_de_salida(ahora: datetime) -> Path:
    """Dónde queda el informe: la convención del auditor (G-46), o su carpeta personal."""
    documentos = Path(r"D:\USUARIO CARTERA\Documents")
    # En hora del PC: a las 8 p. m. de Colombia ya es el día siguiente en UTC.
    nombre = f"ORO {ahora.astimezone():%d-%m-%Y}"
    if os.name == "nt" and documentos.is_dir():
        return documentos / nombre
    return Path.home() / nombre


def _cargar(args, salida: Salida, ahora: datetime):
    salida("Reuniendo los datos (cada fuente avisa al terminar)…")
    try:
        return cargar(
            ahora,
            csv_oro=getattr(args, "csv", None),
            forzar=getattr(args, "actualizar", False),
            sin_red=getattr(args, "sin_red", False),
            decir=salida,
        )
    except (FuenteCaida, ArchivoIlegible, OSError) as error:
        raise SystemExit(f"\nNo se pudo seguir: {error}\n") from error


def _costos(args) -> estrategias.Costos:
    return estrategias.Costos(
        diferencial_usd=getattr(args, "diferencial", 0.30),
        swap_anual_pct=getattr(args, "swap", 2.0),
    )


def _medicion(datos, args) -> dict:
    sp = datos.series.get("sp500")
    desde = estrategias.RANGO_CONFIABLE_DESDE if datos.origen_oro.startswith("Yahoo") else None
    return estrategias.medir_todo(datos.oro, sp.puntos if sp else None, _costos(args), desde)


# ------------------------------------------------------------------ comandos
def cmd_analizar(args, salida: Salida, ahora: datetime) -> int:
    datos = _cargar(args, salida, ahora)
    medicion = _medicion(datos, args)
    foto = analisis.foto(datos, ahora, medicion)
    if args.sin_ia:
        lectura = {"texto": None, "motivo": "se pidió sin IA (--sin-ia)."}
    else:
        salida("Pidiendo la lectura a la IA (Groq, gratis)…")
        lectura = ia.redactar(
            informe.datos_para_ia(foto, medicion),
            informe.fichas_para_ia(informe.fichas_de_la_foto(foto)),
            ia.TAREA_LECTURA,
        )
    salida("")
    salida(informe.texto(foto, lectura))
    if not args.sin_html:
        carpeta = Path(args.salida) if args.salida else carpeta_de_salida(ahora)
        ruta = web.escribir(carpeta / "informe_oro.html", foto, lectura, medicion)
        salida(f"\nPágina del informe: {ruta}")
        if args.abrir:
            webbrowser.open(ruta.resolve().as_uri())
    return 0


def cmd_medir(args, salida: Salida, ahora: datetime) -> int:
    datos = _cargar(args, salida, ahora)
    medicion = _medicion(datos, args)
    salida("")
    salida(informe.texto_medicion(medicion))
    salida(ADVERTENCIA)
    return 0


def cmd_riesgo(args, salida: Salida, ahora: datetime) -> int:
    precio = args.precio
    datos = None
    if precio is None:
        datos = _cargar(args, salida, ahora)
        precio = datos.oro[-1].cierre
        salida(
            f"Precio usado: el cierre del {datos.oro[-1].fecha:%d-%m-%Y}, {informe.numero(precio)} USD."
        )
    try:
        p = riesgo.tamano_posicion(
            args.capital, args.riesgo, args.stop, precio, args.apalancamiento, args.onzas_lote
        )
    except ValueError as error:
        raise SystemExit(str(error)) from error
    n = informe.numero
    salida("")
    salida(
        f"Capital {n(args.capital)} USD · riesgo {n(args.riesgo, 1)} % ({n(args.capital * args.riesgo / 100)} USD) · stop a {n(args.stop)} USD del precio"
    )
    if p.lotes <= 0:
        minimo = riesgo.PASO_LOTE * args.onzas_lote * args.stop
        salida(
            "Con esos datos no alcanza ni para el lote mínimo (0,01 = "
            f"{n(riesgo.PASO_LOTE * args.onzas_lote, 0)} onza): con ese lote y ese stop arriesgaría "
            f"{n(minimo)} USD, el {n(100 * minimo / args.capital, 1)} % de su capital, más de lo que "
            "usted fijó. El stop es muy ancho para ese capital."
        )
        salida("\n" + ADVERTENCIA)
        return 0
    salida(f"  Lotes                    {n(p.lotes)}  ({n(p.onzas, 0)} onzas)")
    salida(
        f"  Valor que controla       {n(p.valor_controlado)} USD  ({n(p.apalancamiento_real, 1)} veces su capital)"
    )
    salida(
        f"  Margen con 1:{args.apalancamiento:g}         {n(p.margen)} USD"
        + ("" if p.alcanza_el_margen else "  ← NO le alcanza el capital")
    )
    salida(
        f"  Si toca el stop pierde   {n(p.perdida_si_toca_el_stop)} USD ({n(p.pct_del_capital_en_riesgo, 2)} %)"
    )
    salida(f"  Cada dólar del oro vale  {n(p.usd_por_cada_dolar_del_oro)} USD")
    salida(
        f"  Le borra la cuenta       un movimiento de {n(p.movimiento_que_borra_la_cuenta_usd)} USD en contra "
        f"({n(p.movimiento_que_borra_la_cuenta_pct)} %), si no hubiera stop o hubiera un hueco"
    )
    if datos:
        s = riesgo.stop_por_atr(datos.oro)
        if s and args.stop < s["atr"]:
            salida(
                f"\n  Ojo: el oro se mueve en promedio {n(s['atr'])} USD por sesión (ATR). Un stop de "
                f"{n(args.stop)} USD es menor que eso: lo más probable es que salte por puro ruido."
            )
    salida("\n" + ADVERTENCIA)
    return 0


def cmd_plan(args, salida: Salida, ahora: datetime) -> int:
    try:
        e = riesgo.evaluar_plan(args.meta, args.perdida, args.dias, args.capital)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    n = informe.numero
    salida(
        f"Plan: ganar {n(args.meta, 1)} % diario, perder como máximo {n(args.perdida, 1)} % en un día malo, {args.dias} días."
    )
    salida(
        f"  Para quedar igual hay que acertar el {n(e['aciertos_para_quedar_igual_pct'], 1)} % de los días"
    )
    salida(f"    (sin interés compuesto, el {n(e['aciertos_sin_compuesto_pct'], 1)} %).")
    salida(
        f"  Si acierta TODOS los días, {n(args.capital)} USD se vuelven {n(e['capital_si_acierta_todos'])} USD."
    )
    salida(
        f"  Sostenido un año (252 días), la cuenta se multiplicaría por {n(e['veces_en_un_anio'], 0)}."
    )
    salida(
        f"  {e['dias_seguidos_perdiendo_que_borran_la_mitad']} días malos seguidos se llevan la mitad de la cuenta."
    )
    if args.pips is not None and args.lotes is not None:
        salida(f"\n  {n(args.pips, 0)} pips con {n(args.lotes)} lotes dejan:")
        for valor in (0.01, 0.10):
            salida(
                f"    {n(riesgo.resultado_en_pips(args.pips, args.lotes, valor))} USD si el pip vale {n(valor)} USD por onza"
            )
    salida("\nFicha R07: el plan de la tesis de la UIDE (4 % diario, tope 10 %) da 72,9 %.")
    salida(ADVERTENCIA)
    return 0


def cmd_preguntar(args, salida: Salida, ahora: datetime) -> int:
    pregunta = " ".join(args.pregunta).strip()
    if not pregunta:
        raise SystemExit("Escriba la pregunta entre comillas.")
    datos = _cargar(args, salida, ahora)
    medicion = _medicion(datos, args)
    foto = analisis.foto(datos, ahora, medicion)
    encontradas = [f.id for f in conocimiento.buscar(pregunta, 8)]
    ids = encontradas + ["F09", "F10"]
    if args.sin_ia:
        respuesta = {"texto": None, "motivo": "se pidió sin IA (--sin-ia)."}
    else:
        salida("Preguntándole a la IA (Groq, gratis)…")
        respuesta = ia.redactar(
            informe.datos_para_ia(foto, medicion),
            informe.fichas_para_ia(ids, con_comprobacion=True),
            f"PREGUNTA DE USTED: {pregunta}\nResponda en un máximo de 200 palabras.",
        )
    salida("")
    if respuesta.get("texto"):
        salida(informe.para_consola(respuesta["texto"]))
        for q in (respuesta.get("guardia") or {}).get("quitadas", []):
            salida(f"  (la guardia borró una frase: {q['motivo']})")
    else:
        salida(
            f"Sin IA ({respuesta.get('motivo')}). Esto es lo que dicen las fichas que tocan su pregunta:"
        )
        for i in encontradas or ["F10", "F09"]:
            f = conocimiento.por_id(i)
            if f:
                salida(f"\n[{f.id}] {f.afirmacion}\n     — {f.cita} ({f.tipo})")
    salida("\n" + ADVERTENCIA)
    return 0


def cmd_fuentes(args, salida: Salida, ahora: datetime) -> int:
    salida("LOS DOCUMENTOS QUE VINIERON CON EL PEDIDO")
    for d in conocimiento.documentos():
        salida(f"\n  {d['archivo']}\n    {d['que_es']}\n    Ojo: {d['ojo']}")
    salida("\nLAS FICHAS (una afirmación cada una, con su fuente)")
    tipos = conocimiento.cargar_todo()["tipos"]
    for f in conocimiento.fichas():
        if args.tema and f.tema != args.tema:
            continue
        salida(f"\n  [{f.id}] {f.afirmacion}\n    {f.cita} · {tipos[f.tipo].split('.')[0]}")
        if f.comprobacion:
            salida(f"    Comprobación: {f.comprobacion}")
    problemas = conocimiento.revisar()
    salida(
        "\n" + ("La base de conocimiento está completa." if not problemas else "\n".join(problemas))
    )
    return 1 if problemas else 0


def cmd_actualizar(args, salida: Salida, ahora: datetime) -> int:
    args.actualizar = True
    datos = _cargar(args, salida, ahora)
    salida(
        f"\nListo: {len(datos.oro)} sesiones del oro, {len(datos.series)} series y {len(datos.cot)} semanas de la CFTC."
    )
    for a in datos.avisos:
        salida(f"  · {a}")
    for f in datos.faltantes:
        salida(f"  ✗ {f}")
    return 0


def cmd_exportar(args, salida: Salida, ahora: datetime) -> int:
    datos = _cargar(args, salida, ahora)
    medicion = _medicion(datos, args)
    foto = analisis.foto(datos, ahora, medicion)
    lectura = {"texto": None, "motivo": "la página del celular usa la lectura por reglas."}
    destino = Path(args.salida) if args.salida else DESTINO_CELULAR
    indice = web.exportar(destino, foto, lectura, medicion)
    salida(f"Página lista: {indice}")
    enlace = enlace_celular(destino)
    if enlace:
        salida(f"\nPara abrirla en el celular, copie este enlace:\n  {enlace}")
    else:
        salida(
            "\nEsa carpeta no la publica el motor: ábrala en el PC con doble clic sobre index.html."
        )
    return 0


def _macro(datos) -> dict:
    return {k: datos.series[k].puntos for k in ("tasa_real", "dolar") if k in datos.series}


def cmd_banco(args, salida: Salida, ahora: datetime) -> int:
    datos = _cargar(args, salida, ahora)
    variantes = banco.todas()
    salida(
        f"\nMidiendo {informe.numero(len(variantes), 0)} variantes de {len(banco.FAMILIAS)} familias "
        "con la historia real del oro (unos 15 segundos por serie)…"
    )
    costos = _costos(args)
    m = banco.Mercado(datos.oro, _macro(datos))
    filas = banco.correr(m, variantes, costos, avisar=salida)
    resumen = banco.calificar(filas)
    # «Más del 60 %»: con cuánto apalancamiento lo habrían dado las de mayor ventaja, y a qué costo.
    por_id = {v.id: v for v in variantes}
    p0, p1 = banco._indices(m, banco.PRUEBA)
    for f in sorted(filas, key=lambda x: -x["prueba"]["t"])[:5]:
        if p1 >= p0:
            sim = banco.simular(m, por_id[f["id"]].armar(m), costos, p0)
            f["apalancamiento_60"] = banco.apalancamiento_para(m, sim, p0, p1)
    azar = []
    if args.azar:
        salida("\nAhora lo mismo con las velas barajadas, para ver cuánto da la pura suerte…")
        azar = banco.al_azar(datos.oro, _macro(datos), variantes, args.azar, costos, avisar=salida)
    carpeta = Path(args.salida) if args.salida else carpeta_de_salida(ahora)
    ruta = informe.csv_del_banco(carpeta / "banco_oro.csv", filas)
    salida("")
    salida(informe.texto_banco(resumen, filas, azar))
    salida(f"\nTodas las variantes, una por fila (se abre con Excel): {ruta}")
    salida("\n" + ADVERTENCIA)
    return 0


def cmd_fondeo(args, salida: Salida, ahora: datetime) -> int:
    por_id = {v.id.lower(): v for v in banco.todas()}
    v = por_id.get(args.variante.lower())
    if v is None:
        parecidas = [x.id for k, x in por_id.items() if args.variante.lower() in k][:10]
        raise SystemExit(
            f"No hay una variante «{args.variante}». "
            + (
                f"Parecidas: {', '.join(parecidas)}"
                if parecidas
                else "Vea los nombres con: python -m mercados.oro banco"
            )
        )
    datos = _cargar(args, salida, ahora)
    base = fondeo.ReglasFondeo(
        meta_fase1=args.meta,
        meta_fase2=args.fase2,
        perdida_diaria=args.diaria,
        perdida_total=args.total,
        dias_minimos=args.dias_minimos,
    )
    resultados = []
    comprobacion = None
    for nombre, velas in (("real", datos.oro), ("al azar", banco.barajar(datos.oro, 1))):
        m = banco.Mercado(velas, _macro(datos))
        sim = banco.simular(m, v.armar(m), _costos(args), m.indice(banco.PRUEBA[0]))
        desde = m.indice(banco.COMPROBACION[0])
        hasta = max(desde, m.indice(m.fechas[-1] - timedelta(days=365)))
        if comprobacion is None:
            comprobacion = banco.resumen(m, sim, desde, m.n - 1)
        for riesgo_pct in args.riesgo:
            for plazo in (None, (args.plazo1, args.plazo2)):
                reglas = replace(
                    base,
                    riesgo=riesgo_pct,
                    sesiones_fase1=plazo[0] if plazo else None,
                    sesiones_fase2=plazo[1] if plazo else None,
                )
                r = fondeo.reto(m, sim, desde, hasta, reglas)
                resultados.append({"datos": nombre, "riesgo": riesgo_pct, "plazo": plazo, **r})
    salida("")
    salida(informe.texto_fondeo(v, resultados, base, comprobacion))
    return 0


def cmd_videos(args, salida: Salida, ahora: datetime) -> int:
    salida("Leyendo el histórico de minutos…")
    try:
        m1 = intradia.leer(args.archivo)
    except (ArchivoIlegible, OSError) as error:
        raise SystemExit(f"\nNo se pudo leer el histórico: {error}\n") from error
    salida(
        f"Leídas {informe.numero(len(m1), 0)} velas de {informe._minutos(m1.paso)}, "
        f"del {m1.desde:%d-%m-%Y} al {m1.hasta:%d-%m-%Y}."
    )
    for aviso in m1.avisos:
        salida("  " + aviso)
    if m1.paso > 15 * 60:
        raise SystemExit(
            "\nLas reglas de los videos son de 1 y de 15 minutos: hace falta un histórico de velas de "
            "15 minutos o menos (lo ideal, de 1 minuto).\n"
        )
    if m1.paso > 60:
        salida(
            f"  Ojo: las reglas son de 1 minuto; con velas de {informe.numero(m1.paso / 60, 0)} minutos solo "
            "se aproximan."
        )
    salida("Con 17 años de velas de 1 minuto tarda unos 4 minutos; cada paso avisa al terminar.")
    resultado = intradia.medir(
        m1,
        costo=args.diferencial,
        series_al_azar=args.azar,
        solo=args.solo,
        avisar=salida,
        swap_anual_pct=args.swap,
    )
    carpeta = Path(args.salida) if args.salida else carpeta_de_salida(ahora)
    lecturas = informe.csv_videos(carpeta / "videos_oro.csv", resultado["filas"])
    operaciones = informe.csv_operaciones_videos(
        carpeta / "videos_oro_operaciones.csv", resultado["filas"]
    )
    salida("")
    salida(informe.texto_videos(resultado))
    salida(f"\nLas lecturas, una por fila (se abre con Excel): {lecturas}")
    salida(f"Cada operación, para revisarla en el gráfico: {operaciones}")
    salida("\n" + ADVERTENCIA)
    return 0


# ------------------------------------------------------------------ armado
def _comunes(p: argparse.ArgumentParser, con_ia: bool = False) -> None:
    p.add_argument(
        "--csv", help="su histórico del XAUUSD (MetaTrader, TradingView…) en vez de Yahoo"
    )
    p.add_argument("--sin-red", action="store_true", help="trabajar solo con las copias guardadas")
    p.add_argument(
        "--actualizar", action="store_true", help="volver a bajar aunque la copia esté vigente"
    )
    if con_ia:
        p.add_argument("--sin-ia", action="store_true", help="no usar la IA: lectura por reglas")


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m mercados.oro",
        description="Bot de análisis del oro. " + ADVERTENCIA.replace("\n", " "),
    )
    sub = parser.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("analizar", help="el informe del día")
    _comunes(p, con_ia=True)
    p.add_argument("--salida", help="carpeta donde dejar la página del informe")
    p.add_argument("--sin-html", action="store_true", help="solo la consola")
    p.add_argument("--abrir", action="store_true", help="abrir la página al terminar")
    p.add_argument(
        "--diferencial", type=float, default=0.30, help="USD por onza (por defecto 0,30)"
    )
    p.add_argument("--swap", type=float, default=2.0, help="%% al año en compras (por defecto 2)")

    p = sub.add_parser("medir", help="¿funcionan las estrategias de las guías?")
    _comunes(p)
    p.add_argument("--diferencial", type=float, default=0.30)
    p.add_argument("--swap", type=float, default=2.0)

    p = sub.add_parser("riesgo", help="cuántos lotes y cuánto se arriesga")
    _comunes(p)
    p.add_argument("--capital", type=float, required=True, help="USD en la cuenta")
    p.add_argument(
        "--riesgo", type=float, default=1.0, help="%% del capital que acepta perder (por defecto 1)"
    )
    p.add_argument("--stop", type=float, required=True, help="distancia del stop, en USD por onza")
    p.add_argument("--precio", type=float, help="precio del oro (si no, el último cierre)")
    p.add_argument("--apalancamiento", type=float, default=100.0)
    p.add_argument("--onzas-lote", type=float, default=riesgo.ONZAS_POR_LOTE, dest="onzas_lote")

    p = sub.add_parser("plan", help="evaluar un plan de «X %% diario»")
    p.add_argument("--meta", type=float, required=True, help="%% que se quiere ganar cada día")
    p.add_argument("--perdida", type=float, required=True, help="%% máximo de pérdida en un día")
    p.add_argument("--dias", type=int, default=60)
    p.add_argument("--capital", type=float, default=200.0)
    p.add_argument("--pips", type=float)
    p.add_argument("--lotes", type=float)

    p = sub.add_parser("preguntar", help="hacerle una pregunta al bot")
    _comunes(p, con_ia=True)
    p.add_argument("pregunta", nargs="+")

    p = sub.add_parser("fuentes", help="los documentos y las fichas")
    p.add_argument("--tema", choices=sorted({f.tema for f in conocimiento.fichas()}))

    p = sub.add_parser("actualizar", help="volver a bajar todos los datos")
    _comunes(p)

    p = sub.add_parser("exportar", help="la página para el celular")
    _comunes(p)
    p.add_argument("--salida", help=f"carpeta (por defecto {DESTINO_CELULAR})")

    p = sub.add_parser("banco", help="más de 1.000 estrategias de profesionales, medidas en el oro")
    _comunes(p)
    p.add_argument("--salida", help="carpeta donde dejar el CSV con todas las variantes")
    p.add_argument(
        "--azar",
        type=int,
        default=3,
        help="series al azar para comparar (por defecto 3; 0 = ninguna)",
    )
    p.add_argument("--diferencial", type=float, default=0.30)
    p.add_argument("--swap", type=float, default=2.0)

    p = sub.add_parser("fondeo", help="¿con qué probabilidad pasa una variante el reto de fondeo?")
    _comunes(p)
    p.add_argument("variante", help="el nombre de la variante, como sale en el banco")
    p.add_argument(
        "--riesgo",
        type=float,
        nargs="+",
        default=[0.5, 1.0, 2.0],
        help="%% del saldo por operación",
    )
    p.add_argument("--meta", type=float, default=10.0, help="%% de la fase 1 (por defecto 10)")
    p.add_argument("--fase2", type=float, default=5.0, help="%% de la fase 2 (0 = una sola fase)")
    p.add_argument("--diaria", type=float, default=5.0, help="pérdida máxima en un día, %%")
    p.add_argument("--total", type=float, default=10.0, help="pérdida máxima total, %%")
    p.add_argument("--dias-minimos", type=int, default=4, dest="dias_minimos")
    p.add_argument(
        "--plazo1", type=int, default=21, help="sesiones de la fase 1 en el escenario con plazo"
    )
    p.add_argument(
        "--plazo2", type=int, default=42, help="sesiones de la fase 2 en el escenario con plazo"
    )
    p.add_argument("--diferencial", type=float, default=0.30)
    p.add_argument("--swap", type=float, default=2.0)

    p = sub.add_parser(
        "videos", help="las estrategias de los videos (ICT, scalping, caída rápida), en minutos"
    )
    p.add_argument(
        "archivo",
        help="el histórico de 1 minuto del XAUUSD: un CSV de MetaTrader o la carpeta con los de HistData",
    )
    p.add_argument("--solo", choices=sorted(intradia.FAMILIAS), help="solo un video")
    p.add_argument(
        "--azar",
        type=int,
        default=3,
        help="series barajadas para comparar (por defecto 3; 0 = ninguna)",
    )
    p.add_argument("--salida", help="carpeta donde dejar los CSV")
    p.add_argument(
        "--diferencial", type=float, default=0.30, help="USD por onza (por defecto 0,30)"
    )
    p.add_argument("--swap", type=float, default=2.0, help="%% al año en compras (por defecto 2)")
    return parser


COMANDOS = {
    "analizar": cmd_analizar,
    "medir": cmd_medir,
    "riesgo": cmd_riesgo,
    "plan": cmd_plan,
    "preguntar": cmd_preguntar,
    "fuentes": cmd_fuentes,
    "actualizar": cmd_actualizar,
    "exportar": cmd_exportar,
    "banco": cmd_banco,
    "fondeo": cmd_fondeo,
    "videos": cmd_videos,
}


def main(
    argv: Sequence[str] | None = None, salida: Salida = print, ahora: datetime | None = None
) -> int:
    args = construir_parser().parse_args(argv)
    return COMANDOS[args.comando](args, salida, ahora or datetime.now(UTC))
