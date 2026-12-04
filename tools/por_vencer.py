"""Lo que está por vencer en el motor, cómo va su escrito y por dónde se radica (solo lee).

Yesid, 04-12-2026: «dígame cómo estamos de facturas próximas a vencer y cómo está en el
motor para radicarlas desde allá», y «pero solo las mías, las de Yesid» (G-70). Desde la
nube no se ve el motor del PC. Este comando saca la lista allá, para pegarla en el chat.

CUÁLES SALEN: las que siguen contra el reloj, con la regla de Vencimientos: ni radicadas en
la entidad ni resueltas. La respondida que todavía no se radica sí sale: su plazo corre.

QUÉ DICE de cada una:
- los días hábiles que le quedan según el motor (15 desde la recepción, con los
  festivos), y el VENCE del libro de Cartera cuando la glosa lo trae. Manda el que venza
  primero;
- cómo va su escrito (sin escrito, LISTO, NO LISTO, sin calificar o cambió después de
  calificarlo) y cuántos renglones tienen ya su respuesta;
- por dónde se radica desde «Marcar radicada»: con el correo del motor, con el robot, con
  el archivo de Salud Total, o a mano en el portal.

Es la misma cuenta de la Bandeja y de Vencimientos (`app/services/por_vencer.py`).

CON --gestor salen solo las de esa persona. Lo escrito se busca en el GESTOR del libro de
Cartera, en el nombre del usuario del motor y en su correo, y el informe dice a quiénes
incluyó. Si un pedazo de nombre coincide con dos personas, lo avisa.

QUÉ NO HACE: no cambia nada. La base se abre en solo lectura. No saca el nombre del
paciente ni su documento: facturas, entidades, valores y fechas.

Uso, en el PC del motor, PowerShell normal, sin administrador:
    cd C:\\motor-glosas\\repo
    .\\tools\\POR_VENCER.cmd --gestor YESID
        Las de ese gestor: lo vencido y lo que vence en 10 días hábiles o menos.
    .\\tools\\POR_VENCER.cmd --gestor YESID --dias 5
    .\\tools\\POR_VENCER.cmd --gestor YESID --hoy 2026-12-09
        Cómo se vería ese día.
    .\\tools\\POR_VENCER.cmd
        Las de todos los gestores.
    .\\tools\\POR_VENCER.cmd --gestor YESID --salida "D:\\USUARIO CARTERA\\Documents\\POR VENCER.txt"
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Optional

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import linea_base_glosas as lb  # noqa: E402 — la base del motor, en solo lectura

SALE_BIEN = 0
SALE_SIN_BASE = 2
SALE_SIN_ESE_GESTOR = 3

#: Cuántas de las ya vencidas se listan, si no se pide otra cosa.
VENCIDAS_POR_DEFECTO = 15

YA_VENCIDAS = "YA VENCIDAS"
TRAMOS = (
    ("VENCEN HOY", lambda d: d == 0),
    ("EN 1 A 3 DÍAS HÁBILES", lambda d: 1 <= d <= 3),
    ("EN 4 DÍAS HÁBILES O MÁS", lambda d: d >= 4),
    (YA_VENCIDAS, lambda d: d < 0),
)
_SIN_VENCIDAS = tuple(t for t, _ in TRAMOS if t != YA_VENCIDAS)


def _dia(texto: str) -> date:
    """El día que se escribió: AAAA-MM-DD, o DD-MM-AAAA, con guiones o con barras. El año
    va con sus cuatro cifras: «04-12-26» no se adivina."""
    partes = texto.strip().replace("/", "-").split("-")
    try:
        if len(partes) != 3 or 4 not in (len(partes[0]), len(partes[2])):
            raise ValueError(texto)
        a, b, c = (int(p) for p in partes)
        return date(a, b, c) if len(partes[0]) == 4 else date(c, b, a)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"«{texto}» no es una fecha: escríbala AAAA-MM-DD"
        ) from None


def _pesos(valor: float) -> str:
    return "$ " + f"{valor:,.0f}".replace(",", ".")


def _fecha(d: Optional[date], anio: Optional[int] = None) -> str:
    """El día y el mes; con el año cuando no es el de hoy."""
    if not d:
        return "sin fecha"
    return d.strftime("%d/%m") if anio in (None, d.year) else d.strftime("%d/%m/%Y")


def _dias(n: Optional[int]) -> str:
    if n is None:
        return "sin plazo"
    if n < 0:
        return f"vencida hace {-n} d"
    return "hoy" if n == 0 else f"{n} d"


def _cuando(f, anio: Optional[int] = None) -> str:
    """Los días que mandan y la fecha de cada cuenta, la del motor y la de Cartera."""
    vence = "venció" if (f.manda or 0) < 0 else "vence"
    del_motor, de_cartera = _fecha(f.vence, anio), _fecha(f.vence_cartera, anio)
    if f.vence and f.vence_cartera and f.vence != f.vence_cartera:
        primera, segunda = (
            (f"{de_cartera} por Cartera", f"{del_motor} por el motor")
            if f.manda_cartera
            else (f"{del_motor} por el motor", f"{de_cartera} por Cartera")
        )
        return f"{_dias(f.manda)} · {vence} {primera}, {segunda}"
    if f.vence:
        return f"{_dias(f.manda)} · {vence} {del_motor}"
    if f.vence_cartera:
        return f"{_dias(f.manda)} · {vence} {de_cartera} (Cartera)"
    return f"{_dias(f.manda)} · sin fecha: es el plazo guardado"


def _renglon(f, con_gestor: bool, anio: Optional[int] = None) -> str:
    renglones = (
        f"{f.contestados} de {f.renglones} renglones contestados"
        if f.renglones
        else "sin renglones del DGH"
    )
    escrito = f.escrito + (" · marcada respondida" if f.respondida else "")
    de_quien = f" · {f.gestor}" if con_gestor else ""
    return (
        f"  {_cuando(f, anio)} · {f.factura} · {f.entidad} · {_pesos(f.valor)}{de_quien}\n"
        f"      escrito: {escrito} · {renglones}\n"
        f"      sale por: {f.canal}"
    )


def _cuenta(filas: list) -> str:
    return f"{len(filas)} · {_pesos(sum(f.valor for f in filas))}" if filas else "0"


def en_pantalla(info: dict, base: str = "", vencidas: int = VENCIDAS_POR_DEFECTO) -> str:
    """El informe, en renglones para leer o pegar en el chat."""
    filas = info["filas"]
    de_quien = f"gestor «{info['gestor']}»" if info["gestor"] else "todos los gestores"
    salida = [f"LO QUE ESTÁ POR VENCER · {de_quien} · hoy {info['hoy'].strftime('%d/%m/%Y')}"]
    if base:
        salida.append(f"Base (solo lectura): {base}")
    if info["gestor"] and not info["entran"]:
        salida.append(
            f"No hay facturas contra el reloj de un gestor que contenga «{info['gestor']}». "
            "No se listó nada."
        )
        if info["gestores"]:
            salida.append("Los que sí tienen:")
            salida += [f"   {nombre}: {n}" for nombre, n in info["gestores"]]
        return "\n".join(salida)
    if info["entran"]:
        salida.append("Entran las de: " + " · ".join(f"{n} ({c})" for n, c in info["entran"]) + ".")
        if len(info["entran"]) > 1:
            salida.append(
                f"OJO: «{info['gestor']}» coincide con {len(info['entran'])} gestores. Si no "
                "son la misma persona, escriba el nombre completo entre comillas."
            )
    por_tramo = {t: [f for f in filas if es(f.manda)] for t, es in TRAMOS}
    salida.append(
        f"Contra el reloj (sin radicar ni resolver): {info['en_juego']}. Vencidas o a "
        f"{info['dias']} días hábiles o menos: {_cuenta(filas)}."
    )
    salida += [
        f"   {t.capitalize()}: {_cuenta(por_tramo[t])}" for t in (YA_VENCIDAS,) + _SIN_VENCIDAS
    ]
    if info["sin_mirar"]:
        salida.append(
            f"   OJO: hay {info['sin_mirar']} más, vencidas hace más tiempo, que no se leyeron. "
            "Con --tope se leen más."
        )
    salida.append(
        "Los días son hábiles, con los festivos. Cuenta el motor (15 desde la recepción); "
        "si el libro de Cartera trae su VENCE y es antes, manda ese."
    )
    if not filas:
        salida.append("No hay nada vencido ni por vencer en ese plazo.")
    con_gestor, anio = not info["gestor"], info["hoy"].year
    for titulo, _ in TRAMOS:
        suyas = por_tramo[titulo]
        if not suyas:
            continue
        salida += ["", f"{titulo}: {_cuenta(suyas)}"]
        if titulo == YA_VENCIDAS:
            # Las que vencieron hace menos, primero: son las que más se alcanzan a salvar.
            suyas = sorted(suyas, key=lambda f: (-f.manda, f.entidad, f.factura))
            sobran = len(suyas) - max(0, vencidas)
            suyas = suyas[: max(0, vencidas)]
            salida += [_renglon(f, con_gestor, anio) for f in suyas]
            if sobran > 0:
                salida.append(
                    f"  … y {sobran} más, vencidas hace más tiempo. Con --vencidas "
                    f"{len(por_tramo[titulo])} salen todas."
                )
        else:
            salida += [_renglon(f, con_gestor, anio) for f in suyas]
    if filas:
        con_boton = [f for f in filas if f.desde_la_bandeja]
        a_mano = [f for f in filas if not f.desde_la_bandeja]
        escritos = Counter(f.escrito for f in filas)
        canales = Counter(f.canal for f in filas)
        salida += [
            "",
            "RESUMEN",
            f"  Salen con un botón de «Marcar radicada»: {_cuenta(con_boton)}",
            f"  Se radican a mano o por fuera de la ventana: {_cuenta(a_mano)}",
            "  Cómo va el escrito: " + " · ".join(f"{e}: {n}" for e, n in escritos.most_common()),
            "  Por dónde salen:",
        ]
        salida += [f"     {n} · {canal}" for canal, n in canales.most_common()]
    return "\n".join(salida)


def main(argv: Optional[list[str]] = None, *, url: Optional[str] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    from app.services import por_vencer as pv

    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--gestor", default="", help="solo las de ese gestor (parte del nombre)")
    parser.add_argument(
        "--dias", type=int, default=pv.DIAS_POR_DEFECTO, help="hasta cuántos días hábiles"
    )
    parser.add_argument("--hoy", type=_dia, help="otro día como «hoy», AAAA-MM-DD")
    parser.add_argument(
        "--vencidas",
        type=int,
        default=VENCIDAS_POR_DEFECTO,
        help="cuántas de las ya vencidas se listan",
    )
    parser.add_argument(
        "--tope", type=int, default=pv.TOPE_POR_DEFECTO, help="cuántas se leen como mucho"
    )
    parser.add_argument("--salida", type=Path, help="un archivo de texto donde dejar el informe")
    args = parser.parse_args(argv)

    try:
        url = url or lb.url_de_la_base()
        base = lb.describir_base(url)
        print(f"Leyendo en solo lectura: {base}…", file=sys.stderr, flush=True)
        motor = lb.abrir_en_lectura(url)
        from sqlalchemy.orm import Session

        try:
            with Session(motor) as db:
                info = pv.lo_que_esta_por_vencer(
                    db, dias=args.dias, gestor=args.gestor, tope=args.tope, hoy=args.hoy
                )
        finally:
            motor.dispose()
    except lb.SinBase as e:
        print(f"\n{e}")
        return SALE_SIN_BASE
    except Exception as e:  # noqa: BLE001 — la base caída o ilegible se dice en claro
        print(f"\nNo se pudo leer la base: {type(e).__name__}: {e}")
        return SALE_SIN_BASE
    texto = en_pantalla(info, base, args.vencidas)
    print(texto)
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(texto + "\n", encoding="utf-8")
        print(f"\nQuedó en: {args.salida}")
    return SALE_SIN_ESE_GESTOR if info["gestor"] and not info["entran"] else SALE_BIEN


if __name__ == "__main__":
    raise SystemExit(main())
