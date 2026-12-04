"""En qué se va el tiempo de «Analizar» y de «⚡ Analizar todos» (solo lee el registro).

El 01-12-2026 «⚡ Analizar todos» iba a 1,6 minutos por análisis en la factura de POSITIVA
(163 análisis para 330 renglones) y no alcanzó a terminar antes de las 5. Para arreglarlo
bien hay que saber en qué se va ese tiempo, y eso solo está en el registro del motor del
PC (`data\\servidor.log`).

Qué lee:
- Los renglones `[TIEMPOS] …` que cada análisis deja desde el 03-12-2026
  (`app/services/tiempos_del_analisis.py`): lo que tardó cada parte, exacto.
- Los análisis de antes los reconstruye con los renglones que el motor ya escribía
  («Análisis solicitado», «Soportes auto-detectados inyectados», «Auditor forense»,
  «Análisis completado»). Así se ve el antes y el después, mientras el registro viejo
  siga ahí (el arranque del motor lo borra cuando pasa de 5 MB).
- Las llamadas a la IA (`[GROQ-CALL]`, `[ANTHROPIC-CALL]`): cuántas por análisis, cuánto
  tardó cada una y qué modelo contestó.

Qué NO hace: no abre la base, no llama a la IA, no cambia nada. Del registro no saca
facturas, pacientes ni correos: solo segundos, cuentas y el número de la glosa (GL-…) de
las más lentas.

Uso, en el PC del motor, PowerShell normal, sin administrador:
    cd C:\\motor-glosas\\repo
    .\\tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd
    .\\tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --dias 2
    .\\tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --salida "D:\\USUARIO CARTERA\\Documents\\tiempos.txt"
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Optional

RAIZ = Path(__file__).resolve().parents[1]
REGISTROS_POR_DEFECTO = (
    RAIZ / "data" / "servidor.log",
    RAIZ / "data" / "servidor.alterno.log",
)
DIAS_POR_DEFECTO = 7
BOGOTA = timezone(timedelta(hours=-5))

MARCA = "[TIEMPOS]"
# Las mismas partes de `app/services/tiempos_del_analisis.py`, con lo que significan. Se
# repiten aquí para que la herramienta corra sola, sin las librerías del motor; una
# prueba comprueba que las dos listas digan lo mismo.
TRAMOS: dict[str, str] = {
    "revisar": "revisar la glosa antes de leer nada",
    "subidos": "leer los PDF que subió el gestor",
    "indice": "esperar el índice de los soportes",
    "soportes": "leer los soportes de la factura en el servidor",
    "folios": "el mapa de folios (otra llamada a la IA)",
    "tarifa": "buscar el contrato, los ejemplos y la tarifa",
    "ia": "escribir el escrito (la IA y los frenos del motor)",
    "guardar": "guardar la glosa y armar la respuesta",
}
_PAR = re.compile(r"\b([a-zñ_]+)=(\d+(?:\.\d+)?)s\b")
_LLAMADA = re.compile(r"\[(GROQ|ANTHROPIC)-CALL\] model=(\S+) latency_ms=(\d+)")


@dataclass
class Analisis:
    """Un análisis, como quedó en el registro."""

    pedido: str
    inicio: Optional[datetime] = None
    soportes_listos: Optional[datetime] = None
    folios_listos: Optional[datetime] = None
    ia_lista: Optional[datetime] = None
    glosa: Optional[int] = None
    exactos: Optional[dict[str, float]] = None
    llamadas: list[tuple[str, int]] = field(default_factory=list)

    @property
    def tiempos(self) -> Optional[dict[str, float]]:
        """Lo que tardó cada parte: lo del renglón `[TIEMPOS]` o, en los de antes, lo que
        se puede reconstruir (sin «guardar», que no dejaba renglón)."""
        if self.exactos:
            return self.exactos
        if not (self.inicio and self.ia_lista) or self.ia_lista < self.inicio:
            return None
        partes: dict[str, float] = {}
        ultima = self.inicio
        if self.soportes_listos and self.soportes_listos >= ultima:
            partes["soportes"] = (self.soportes_listos - ultima).total_seconds()
            ultima = self.soportes_listos
        if self.folios_listos and self.folios_listos >= ultima:
            partes["folios"] = (self.folios_listos - ultima).total_seconds()
            ultima = self.folios_listos
        partes["ia"] = (self.ia_lista - ultima).total_seconds()
        partes["total"] = (self.ia_lista - self.inicio).total_seconds()
        return partes


def _momento(texto: str) -> Optional[datetime]:
    try:
        momento = datetime.fromisoformat(str(texto))
    except ValueError:
        return None
    return momento if momento.tzinfo else momento.replace(tzinfo=timezone.utc)


def leer_registro(renglones: Iterable[str], desde: Optional[datetime] = None) -> list[Analisis]:
    """Los análisis que hay en esos renglones del registro, en el orden en que empezaron.

    Lo que no es un renglón del motor (un aviso de Windows, un renglón cortado) se salta.
    """
    por_pedido: dict[str, Analisis] = {}
    for renglon in renglones:
        renglon = renglon.strip()
        if not renglon.startswith("{"):
            continue
        try:
            dato = json.loads(renglon)
        except ValueError:
            continue  # adorno: un renglón cortado no es de un análisis; el informe sale con los demás
        if not isinstance(dato, dict):
            continue
        pedido = str(dato.get("request_id") or "").strip()
        mensaje = str(dato.get("message") or "")
        momento = _momento(dato.get("timestamp") or "")
        if not pedido or momento is None or (desde and momento < desde):
            continue
        a = por_pedido.setdefault(pedido, Analisis(pedido=pedido))
        if isinstance(dato.get("glosa_id"), int):
            a.glosa = dato["glosa_id"]
        if "Análisis solicitado por" in mensaje:
            a.inicio = a.inicio or momento
        elif "Soportes auto-detectados inyectados" in mensaje:
            a.soportes_listos = momento
        elif "Auditor forense pre-pass" in mensaje:
            a.folios_listos = momento
        elif "Análisis completado" in mensaje:
            a.ia_lista = momento
        elif MARCA in mensaje:
            pares = {n: float(v) for n, v in _PAR.findall(mensaje.split(MARCA, 1)[1])}
            if "total" in pares:
                a.exactos = pares
                a.inicio = a.inicio or momento - timedelta(seconds=pares["total"])
        llamada = _LLAMADA.search(mensaje)
        if llamada:
            a.llamadas.append(
                (f"{llamada.group(1).lower()}/{llamada.group(2)}", int(llamada.group(3)))
            )
    con_tiempos = [a for a in por_pedido.values() if a.tiempos]
    return sorted(con_tiempos, key=lambda a: a.inicio or datetime.min.replace(tzinfo=timezone.utc))


# ── Cómo se dice ──────────────────────────────────────────────────────────


def _coma(numero: str) -> str:
    return numero.replace(".", ",")


def _duracion(segundos: float) -> str:
    """«38,2 s», «2 min 10 s», «1 h 5 min»."""
    if segundos < 60:
        return _coma(f"{segundos:.1f} s")
    minutos, resto = divmod(int(round(segundos)), 60)
    if minutos < 60:
        return f"{minutos} min {resto} s"
    horas, minutos = divmod(minutos, 60)
    return f"{horas} h {minutos} min"


def _hora(momento: Optional[datetime]) -> str:
    return momento.astimezone(BOGOTA).strftime("%d/%m/%Y %H:%M") if momento else "sin hora"


def _bloque(titulo: str, analisis: list[Analisis], nota: str = "") -> list[str]:
    if not analisis:
        return [f"{titulo}: ninguno en el registro."]
    totales = [a.tiempos["total"] for a in analisis]
    suma = sum(totales)
    salida = [
        f"{titulo}: {len(analisis)} análisis, del {_hora(analisis[0].inicio)} al "
        f"{_hora(analisis[-1].inicio)}" + (f" ({nota})" if nota else ""),
        f"   Cada análisis tardó {_duracion(statistics.mean(totales))} en promedio. La mitad "
        f"tardó menos de {_duracion(statistics.median(totales))}, y el más largo, "
        f"{_duracion(max(totales))}. Entre todos: {_duracion(suma)}.",
        "   En qué se fue el tiempo:",
    ]
    por_tramo = Counter()
    for a in analisis:
        for nombre, segundos in a.tiempos.items():
            if nombre != "total":
                por_tramo[nombre] += segundos
    for nombre, segundos in por_tramo.most_common():
        parte = _coma(f"{100 * segundos / suma if suma else 0:5.1f}")
        salida.append(
            f"     {parte} %  {_duracion(segundos / len(analisis)):>12} por análisis  "
            f"· {TRAMOS.get(nombre, nombre)}"
        )
    llamadas = [x for a in analisis for x in a.llamadas]
    if llamadas:
        modelos = Counter(modelo for modelo, _ms in llamadas)
        salida.append(
            "   Llamadas a la IA para escribir: "
            + _coma(f"{len(llamadas) / len(analisis):.1f}")
            + " por análisis"
            f"; cada una tardó {_duracion(statistics.mean(ms for _m, ms in llamadas) / 1000)} "
            "en promedio."
        )
        salida.append("     " + " · ".join(f"{m}: {n}" for m, n in modelos.most_common(6)))
    else:
        salida.append(
            "   Llamadas a la IA: el registro no trae ninguna con su duración para estos análisis."
        )
    lentos = sorted(analisis, key=lambda a: a.tiempos["total"], reverse=True)[:5]
    salida.append("   Los más lentos:")
    for a in lentos:
        partes = ", ".join(
            f"{n} {_duracion(s)}"
            for n, s in sorted(a.tiempos.items(), key=lambda par: -par[1])
            if n != "total" and s >= 1
        )
        glosa = f"GL-{a.glosa}" if a.glosa else "sin número"
        salida.append(
            f"     {_duracion(a.tiempos['total']):>12}  {glosa:<10} {_hora(a.inicio)}  ({partes})"
        )
    return salida


def informe(analisis: list[Analisis], de_donde: str = "") -> str:
    """El informe completo, en renglones para leer o pegar en el chat."""
    exactos = [a for a in analisis if a.exactos]
    de_antes = [a for a in analisis if not a.exactos]
    salida = ["EN QUÉ SE VA EL TIEMPO DE «ANALIZAR» (horas de Bogotá)"]
    if de_donde:
        salida.append(f"Registro: {de_donde}")
    salida.append("")
    if not analisis:
        salida += [
            "No hay ningún análisis en el registro para esos días.",
            "El arranque del motor borra el registro cuando pasa de 5 MB: analice una glosa y",
            "vuelva a correr este comando.",
        ]
        return "\n".join(salida)
    salida += _bloque("A) CON EL RENGLÓN DE TIEMPOS (desde el cambio del 03-12-2026)", exactos)
    salida.append("")
    salida += _bloque(
        "B) DE ANTES, reconstruidos del registro",
        de_antes,
        nota="sin lo que tarda guardar, que no dejaba renglón",
    )
    if exactos and de_antes:
        antes = statistics.mean(a.tiempos["total"] for a in de_antes)
        ahora = statistics.mean(a.tiempos["total"] for a in exactos)
        salida += [
            "",
            f"ANTES Y DESPUÉS: {_duracion(antes)} por análisis antes, {_duracion(ahora)} ahora.",
            "   Ojo: no son las mismas glosas. Sirve de guía, no de prueba.",
        ]
    return "\n".join(salida)


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(
        description="En qué se va el tiempo de «Analizar»: solo lee el registro del motor."
    )
    p.add_argument(
        "--registro",
        action="append",
        type=Path,
        help="el registro del motor (por defecto, data\\servidor.log del repositorio)",
    )
    p.add_argument("--dias", type=int, default=DIAS_POR_DEFECTO, help="cuántos días hacia atrás")
    p.add_argument("--salida", type=Path, help="un archivo de texto donde dejar el informe")
    args = p.parse_args(argv)

    registros = args.registro or [r for r in REGISTROS_POR_DEFECTO if r.exists()]
    if not registros:
        print("No se encuentra el registro del motor (data\\servidor.log).")
        print("Corra este comando en el PC del motor, desde C:\\motor-glosas\\repo,")
        print('o dígale dónde está:  --registro "D:\\...\\servidor.log"')
        return 2
    desde = datetime.now(timezone.utc) - timedelta(days=max(args.dias, 1))
    analisis: list[Analisis] = []
    for ruta in registros:
        if not ruta.exists():
            print(f"No existe: {ruta}")
            return 2
        with ruta.open("r", encoding="utf-8", errors="replace") as archivo:
            analisis += leer_registro(archivo, desde)
    analisis.sort(key=lambda a: a.inicio or datetime.min.replace(tzinfo=timezone.utc))
    texto = informe(analisis, " · ".join(str(r) for r in registros))
    print(texto)
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(texto + "\n", encoding="utf-8")
        print(f"\nQuedó en: {args.salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
