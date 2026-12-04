"""Lo que está por vencer en el motor, cómo va su escrito y por dónde se radica (solo lee).

Yesid, 04-12-2026: «dígame cómo estamos de facturas próximas a vencer y cómo está en el
motor para radicarlas desde allá», y «pero solo las mías, las de Yesid» (G-70). Desde la
nube no se ve el motor del PC. Este comando saca la lista allá, para pegarla en el chat.

CUÁLES SALEN: las que siguen contra el reloj, con la regla de Vencimientos: ni radicadas en
la entidad ni resueltas. La respondida que todavía no se radica sí sale: su plazo corre.

QUÉ DICE de cada una:
- los días hábiles que le quedan. MANDA LA CUENTA DEL MOTOR: 15 desde la recepción del
  DGH, con los festivos. El VENCE del libro de Cartera sale como MARGEN: es la fecha para
  radicar (P-293, Yesid, 02-12-2026: «Manda el DGH. El 9/12 queda como margen»). Si las
  dos fechas se llevan más de 3 días hábiles, lo avisa: una recepción está mal;
- cómo va su escrito (sin escrito, LISTO, NO LISTO, sin calificar o cambió después de
  calificarlo) y cuántos renglones tienen ya su respuesta;
- por dónde se radica desde «Marcar radicada»: con el correo del motor, con el robot, con
  el archivo de Salud Total, o a mano en el portal.

Es la misma cuenta de la Bandeja y de Vencimientos (`app/services/por_vencer.py`).

LO VENCIDO se cuenta todo, por entidad. En detalle salen las que vencieron en los últimos
10 días hábiles; si una entidad tiene muchas, salen juntas en un renglón, para que no
tapen a las demás. (El primer caso real, el 04-12-2026: 4.401 glosas contra el reloj de un
gestor, casi todas de COOSALUD, que se contesta en VCO.)

CON --gestor salen solo las de esa persona. Lo escrito se busca en el GESTOR del libro de
Cartera, en el nombre del usuario del motor y en su correo, y el informe dice a quiénes
incluyó. Si un pedazo de nombre coincide con dos personas, lo avisa.

CON --factura dice cómo está en el motor cada factura que se le escriba, aunque ya no
esté contra el reloj: si sigue corriendo, si ya está radicada (la fecha, el GI, por dónde
salió y si la evidencia está en el disco, con la cuenta del control de envíos), si quedó
cerrada de otra manera, o si no está en el motor. Sirve para las facturas «sin constancia
de radicación» del plan de trabajo del 04-12-2026.

QUÉ NO HACE: no cambia nada. La base se abre en solo lectura. No saca el nombre del
paciente ni su documento: facturas, entidades, valores y fechas.

Uso, en el PC del motor, PowerShell normal, sin administrador:
    cd C:\\motor-glosas\\repo
    .\\tools\\POR_VENCER.cmd --gestor YESID
        Las de ese gestor: lo que vence en 10 días hábiles o menos, y lo que venció en
        los últimos 10.
    .\\tools\\POR_VENCER.cmd --gestor YESID --dias 5 --atras 3
    .\\tools\\POR_VENCER.cmd --gestor YESID --entidad COOSALUD
        Solo las de esa entidad, una por una.
    .\\tools\\POR_VENCER.cmd --gestor YESID --hoy 2026-12-09
        Cómo se vería ese día.
    .\\tools\\POR_VENCER.cmd
        Las de todos los gestores.
    .\\tools\\POR_VENCER.cmd --gestor YESID --salida "D:\\USUARIO CARTERA\\Documents\\POR VENCER.txt"
    .\\tools\\POR_VENCER.cmd --factura HUS0000570942 HUS0000573099
        Cómo está cada una de esas en el motor. Van separadas por un espacio o una coma.
"""

from __future__ import annotations

import argparse
import re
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

#: Con más vencidas que estas, las de una entidad salen juntas en un renglón.
MUCHAS_DE_UNA_ENTIDAD = 6
#: Cuántas entidades salen en la cuenta de todo lo vencido.
ENTIDADES_EN_LA_CUENTA = 8

VENCEN_HOY = "VENCEN HOY"
DE_1_A_3 = "EN 1 A 3 DÍAS HÁBILES"
DE_4_O_MAS = "EN 4 DÍAS HÁBILES O MÁS"
POR_VENCER = (
    (VENCEN_HOY, lambda d: d == 0),
    (DE_1_A_3, lambda d: 1 <= d <= 3),
    (DE_4_O_MAS, lambda d: d >= 4),
)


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


def _miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _pesos(valor: float) -> str:
    return "$ " + _miles(round(valor))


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
    """Los días que mandan (los del motor) y su fecha; y aparte el margen de Cartera."""
    vence = "venció" if (f.manda or 0) < 0 else "vence"
    if f.vence is None and f.vence_cartera is None:
        return f"{_dias(f.manda)} · sin fecha: es el plazo guardado"
    if f.vence is None:
        return (
            f"{_dias(f.manda)} · {vence} {_fecha(f.vence_cartera, anio)} por Cartera "
            "(el motor no tiene su fecha de recepción)"
        )
    texto = f"{_dias(f.manda)} · {vence} {_fecha(f.vence, anio)}"
    if f.vence_cartera and f.vence_cartera != f.vence:
        texto += f" · margen de Cartera {_fecha(f.vence_cartera, anio)}"
        if f.margen_pasado:
            texto += ", ya pasó"
    if f.fechas_lejos:
        texto += f" · OJO: las dos fechas se llevan {f.separacion} días hábiles"
    return texto


def _renglon(f, con_gestor: bool, anio: Optional[int] = None) -> str:
    renglones = (
        f"renglones con respuesta: {f.contestados} de {f.renglones}"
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
    return f"{_miles(len(filas))} · {_pesos(sum(f.valor for f in filas))}" if filas else "0"


def _de_una_entidad(entidad: str, suyas: list, anio: Optional[int]) -> str:
    """Las muchas vencidas de una entidad, juntas en un renglón."""
    fechas = sorted(f.vence or f.vence_cartera for f in suyas if f.vence or f.vence_cartera)
    if not fechas:
        cuando = ""
    elif fechas[0] == fechas[-1]:
        cuando = f" · vencieron el {_fecha(fechas[0], anio)}"
    else:
        cuando = f" · vencieron del {_fecha(fechas[0], anio)} al {_fecha(fechas[-1], anio)}"
    escritos = Counter(f.escrito for f in suyas)
    canales = Counter(f.canal for f in suyas)
    return (
        f"  {entidad}: {_miles(len(suyas))} facturas · "
        f"{_pesos(sum(f.valor for f in suyas))}{cuando}\n"
        f"      escrito: " + " · ".join(f"{e}: {n}" for e, n in escritos.most_common()) + "\n"
        "      sale por: " + " · ".join(c for c, _ in canales.most_common(2)) + "\n"
        "      Para verlas una por una: --entidad con parte de ese nombre."
    )


def _las_vencidas(vencidas: list, con_gestor: bool, anio: int, todas: bool) -> list[str]:
    """Las que vencieron hace poco: primero las entidades con pocas, factura por factura
    (de la que venció hace menos a la que venció hace más); después, en un renglón cada
    una, las entidades que tienen muchas."""
    por_entidad: dict[str, list] = {}
    for f in vencidas:
        por_entidad.setdefault(f.entidad, []).append(f)
    sueltas = [f for f in vencidas if todas or len(por_entidad[f.entidad]) <= MUCHAS_DE_UNA_ENTIDAD]
    salida = [
        _renglon(f, con_gestor, anio)
        for f in sorted(sueltas, key=lambda f: (-f.manda, f.entidad, f.factura))
    ]
    if not todas:
        salida += [
            _de_una_entidad(entidad, suyas, anio)
            for entidad, suyas in sorted(por_entidad.items(), key=lambda par: -len(par[1]))
            if len(suyas) > MUCHAS_DE_UNA_ENTIDAD
        ]
    return salida


def _el_encabezado(info: dict, base: str) -> list[str]:
    de_quien = f"gestor «{info['gestor']}»" if info["gestor"] else "todos los gestores"
    if info.get("entidad"):
        de_quien += f" · entidad «{info['entidad']}»"
    salida = [f"LO QUE ESTÁ POR VENCER · {de_quien} · hoy {info['hoy'].strftime('%d/%m/%Y')}"]
    if base:
        salida.append(f"Base (solo lectura): {base}")
    return salida


def en_pantalla(info: dict, base: str = "", todas: bool = False) -> str:
    """El informe, en renglones para leer o pegar en el chat."""
    filas = info["filas"]
    salida = _el_encabezado(info, base)
    if info["gestor"] and not info["entran"]:
        salida.append(
            f"No hay facturas contra el reloj de un gestor que contenga «{info['gestor']}». "
            "No se listó nada."
        )
        if info["gestores"]:
            salida.append("Los que sí tienen:")
            salida += [f"   {nombre}: {_miles(n)}" for nombre, n in info["gestores"]]
        return "\n".join(salida)
    if info["entran"]:
        salida.append(
            "Entran las de: " + " · ".join(f"{n} ({_miles(c)})" for n, c in info["entran"]) + "."
        )
        if len(info["entran"]) > 1:
            salida.append(
                f"OJO: «{info['gestor']}» coincide con {len(info['entran'])} gestores. Si no "
                "son la misma persona, escriba el nombre completo entre comillas."
            )
    por_vencer = [f for f in filas if f.manda >= 0]
    recientes = [f for f in filas if f.manda < 0]
    todo = info["vencidas"]
    dias, atras = info["dias"], info["atras"]
    salida.append(f"Contra el reloj (sin radicar ni resolver): {_miles(info['en_juego'])}.")
    salida.append(f"   Por vencer, a {dias} días hábiles o menos: {_cuenta(por_vencer)}")
    salida += [
        f"      {titulo.capitalize()}: {_cuenta([f for f in por_vencer if es(f.manda)])}"
        for titulo, es in POR_VENCER
    ]
    pasado = [f for f in por_vencer if f.margen_pasado]
    if pasado:
        salida.append(f"      Con el margen de Cartera ya pasado: {_cuenta(pasado)}")
    if not todo["cuantas"]:
        salida.append("   Ya vencidas: 0")
    else:
        salida.append(f"   Ya vencidas: {_miles(todo['cuantas'])} · {_pesos(todo['valor'])}")
        viejas = max(todo["cuantas"] - len(recientes), 0)
        salida.append(
            f"      En los últimos {atras} días hábiles: {_cuenta(recientes)} (van abajo). "
            f"Hace más tiempo: {_miles(viejas)} (solo se cuentan)."
        )
        primeras = todo["por_entidad"][:ENTIDADES_EN_LA_CUENTA]
        salida.append(
            "      Por entidad: "
            + " · ".join(f"{e}: {_miles(n)} ({_pesos(v)})" for e, n, v in primeras)
        )
        resto = todo["por_entidad"][ENTIDADES_EN_LA_CUENTA:]
        if resto:
            salida.append(
                f"      Y {len(resto)} entidades más, con "
                f"{_miles(sum(n for _, n, _ in resto))} facturas."
            )
    if info["sin_mirar"]:
        salida.append(
            f"   OJO: hay {_miles(info['sin_mirar'])} más que no se leyeron, las vencidas hace "
            "más tiempo. Con --tope se leen más."
        )
    salida.append(
        "Los días son hábiles, con los festivos. Manda la cuenta del motor: 15 desde la "
        "recepción del DGH. El VENCE del libro de Cartera sale como margen: es la fecha "
        "para radicar."
    )
    if not filas:
        salida.append("No hay nada por vencer ni vencido hace poco en ese plazo.")
    con_gestor, anio = not info["gestor"], info["hoy"].year
    for titulo, es in POR_VENCER:
        suyas = [f for f in por_vencer if es(f.manda)]
        if suyas:
            salida += ["", f"{titulo}: {_cuenta(suyas)}"]
            salida += [_renglon(f, con_gestor, anio) for f in suyas]
    if recientes:
        salida += ["", f"YA VENCIDAS, EN LOS ÚLTIMOS {atras} DÍAS HÁBILES: {_cuenta(recientes)}"]
        salida += _las_vencidas(recientes, con_gestor, anio, todas or bool(info.get("entidad")))
    if por_vencer:
        con_boton = [f for f in por_vencer if f.desde_la_bandeja]
        a_mano = [f for f in por_vencer if not f.desde_la_bandeja]
        escritos = Counter(f.escrito for f in por_vencer)
        canales = Counter(f.canal for f in por_vencer)
        salida += [
            "",
            f"RESUMEN DE LO QUE ESTÁ POR VENCER ({_miles(len(por_vencer))})",
            f"  Salen con un botón de «Marcar radicada»: {_cuenta(con_boton)}",
            f"  Se radican a mano o por fuera de la ventana: {_cuenta(a_mano)}",
            "  Cómo va el escrito: " + " · ".join(f"{e}: {n}" for e, n in escritos.most_common()),
            f"  Renglones: {_miles(sum(f.renglones for f in por_vencer))}; con respuesta, "
            f"{_miles(sum(f.contestados for f in por_vencer))}",
            "  Por dónde salen:",
        ]
        salida += [f"     {n} · {canal}" for canal, n in canales.most_common()]
    return "\n".join(salida)


def facturas_escritas(textos: list[str]) -> list[str]:
    """Las facturas de lo que se escribió después de --factura: van separadas por
    espacios, comas o punto y coma, pegadas o en varios pedazos."""
    return [f for texto in textos for f in re.split(r"[\s,;]+", texto or "") if f]


def _la_radicada(e, anio: Optional[int]) -> str:
    """Un renglón del control de envíos: cuándo salió, con qué GI y por dónde. El robot
    de «Subir Excel» envía la factura sin marcar la glosa: de esa se dice «enviada»."""
    verbo = "radicada" if e.glosa is not None else "enviada"
    cuando = f"el {_fecha(e.fecha, anio)}" if e.fecha else "sin fecha guardada"
    gi = e.gi or "sin GI anotado"
    disco = e.esta_en_el_disco()
    evidencia = "sin evidencia anotada" if disco == "—" else f"evidencia en el disco: {disco}"
    del_portal = (
        f" · radicado de la entidad: {e.radicado_de_la_entidad}" if e.radicado_de_la_entidad else ""
    )
    return (
        f"  {verbo} {cuando} · {gi} · {e.canal} · {e.entidad} · {_pesos(e.valor_glosado)}\n"
        f"      {evidencia}{del_portal}"
    )


def de_las_facturas(info: dict, base: str = "") -> str:
    """Cómo está en el motor cada factura pedida, en renglones para leer o pegar en el chat."""
    from app.services import por_vencer as pv

    fichas, anio = info["facturas"], info["hoy"].year
    salida = [f"CÓMO ESTÁ CADA FACTURA EN EL MOTOR · hoy {info['hoy'].strftime('%d/%m/%Y')}"]
    if base:
        salida.append(f"Base (solo lectura): {base}")
    if not fichas:
        salida.append("No se escribió ninguna factura después de --factura.")
        return "\n".join(salida)
    cuentas = Counter(f.situacion for f in fichas)
    salida.append(
        f"Se pidieron {_miles(len(fichas))}: siguen contra el reloj, {cuentas[pv.CONTRA_EL_RELOJ]} · "
        f"ya radicadas, {cuentas[pv.RADICADA]} · cerradas de otra manera, {cuentas[pv.CERRADA]} · "
        f"no están en el motor, {cuentas[pv.NO_ESTA]}."
    )
    salida.append(
        "Los días son hábiles, con los festivos. Manda la cuenta del motor; el VENCE del "
        "libro de Cartera sale como margen. Lo radicado sale del control de envíos."
    )
    titulos = {
        pv.CONTRA_EL_RELOJ: "SIGUE CONTRA EL RELOJ",
        pv.RADICADA: "YA ESTÁ RADICADA",
        pv.CERRADA: "YA NO CORRE",
        pv.NO_ESTA: "NO ESTÁ EN EL MOTOR",
    }
    for ficha in fichas:
        salida += ["", f"{ficha.factura} · {titulos[ficha.situacion]}"]
        salida += [_renglon(f, True, anio) for f in ficha.corren]
        salida += [_la_radicada(e, anio) for e in ficha.radicadas]
        salida += [
            f"  {c.estado or 'sin estado'} · {c.entidad} · {_pesos(c.valor)}"
            for c in ficha.cerradas
        ]
        if ficha.corren and ficha.radicadas:
            salida.append(
                "  OJO: tiene algo radicado y una glosa que sigue contra el reloj. Mire si es "
                "la misma respuesta: si lo es, falta «Marcar radicada» en la Bandeja."
            )
        if ficha.situacion == pv.NO_ESTA and ficha.ocultas:
            salida.append(
                "  Solo tiene copias ocultas de la caja de conceptos "
                f"({_miles(ficha.ocultas)}): no cuentan."
            )
    return "\n".join(salida)


def main(argv: Optional[list[str]] = None, *, url: Optional[str] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    from app.services import por_vencer as pv

    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--gestor", default="", help="solo las de ese gestor (parte del nombre)")
    parser.add_argument("--entidad", default="", help="solo las de esa entidad (parte del nombre)")
    parser.add_argument(
        "--dias", type=int, default=pv.DIAS_POR_DEFECTO, help="hasta cuántos días hábiles"
    )
    parser.add_argument(
        "--atras",
        type=int,
        default=pv.ATRAS_POR_DEFECTO,
        help="de lo vencido, cuántos días hábiles hacia atrás salen en detalle",
    )
    parser.add_argument("--hoy", type=_dia, help="otro día como «hoy», AAAA-MM-DD")
    parser.add_argument(
        "--todas",
        action="store_true",
        help="lo vencido, factura por factura, aunque una entidad tenga muchas",
    )
    parser.add_argument(
        "--tope", type=int, default=pv.TOPE_POR_DEFECTO, help="cuántas se leen como mucho"
    )
    parser.add_argument(
        "--factura",
        nargs="+",
        default=[],
        metavar="HUS…",
        help="cómo está en el motor cada una de esas facturas, aunque ya no corra",
    )
    parser.add_argument("--salida", type=Path, help="un archivo de texto donde dejar el informe")
    args = parser.parse_args(argv)
    pedidas = facturas_escritas(args.factura)

    try:
        url = url or lb.url_de_la_base()
        base = lb.describir_base(url)
        print(f"Leyendo en solo lectura: {base}…", file=sys.stderr, flush=True)
        motor = lb.abrir_en_lectura(url)
        from sqlalchemy.orm import Session

        try:
            with Session(motor) as db:
                if pedidas:
                    info = pv.como_estan(db, pedidas, hoy=args.hoy)
                else:
                    info = pv.lo_que_esta_por_vencer(
                        db,
                        dias=args.dias,
                        atras=args.atras,
                        gestor=args.gestor,
                        entidad=args.entidad,
                        tope=args.tope,
                        hoy=args.hoy,
                    )
        finally:
            motor.dispose()
    except lb.SinBase as e:
        print(f"\n{e}")
        return SALE_SIN_BASE
    except Exception as e:  # noqa: BLE001 — la base caída o ilegible se dice en claro
        print(f"\nNo se pudo leer la base: {type(e).__name__}: {e}")
        return SALE_SIN_BASE
    texto = de_las_facturas(info, base) if pedidas else en_pantalla(info, base, args.todas)
    print(texto)
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(texto + "\n", encoding="utf-8")
        print(f"\nQuedó en: {args.salida}")
    if pedidas:
        return SALE_BIEN
    return SALE_SIN_ESE_GESTOR if info["gestor"] and not info["entran"] else SALE_BIEN


if __name__ == "__main__":
    raise SystemExit(main())
