"""Compila los scripts del oro con el compilador de TradingView, sin mandarle datos personales (04-12-2026).

Yesid, 04-12-2026: «la idea es hacer algo que pase pruebas que con un solo scritp ya estemos seguros de que va a
funcionar». Un script que no compila no sirve, y hasta ese día eso solo se sabía al pegarlo en el editor de
TradingView. Este programa le pasa el script al mismo compilador que usa ese editor y dice los errores y los avisos,
con su renglón.

Antes de mandarlo:

- le quita los comentarios, que llevan nombres y rutas de este repositorio, sin mover los renglones: los números de
  renglón de los errores son los del archivo;
- revisa que en lo que queda (el código y los textos que se ven en el gráfico) no haya datos personales. Si los hay,
  no lo manda.

Con ``--anotar``, si compila sin errores ni avisos, anota la huella del código (sin comentarios) en
``compilados.json``. La prueba ``tests/test_mercados/test_oro_banco_script.py`` compara esa huella con la del
script: si alguien cambia el código y no lo vuelve a compilar, la prueba sale en rojo. Cambiar solo comentarios no
cambia la huella.

Uso, en el contenedor o en un PC con internet (sesión normal, sin permisos de administrador)::

    python -m mercados.oro.tradingview.compilar mercados/oro/tradingview/oro_pro_estrategia.pine --anotar

Termina en 0 si todos compilan sin errores ni avisos, en 1 si alguno no, y en 2 si alguno no se pudo mandar (datos
personales o sin red). No es una recomendación (G-47).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

#: El compilador del editor de TradingView, como invitado (sin cuenta).
URL = (
    "https://pine-facade.tradingview.com/pine-facade/translate_light"
    "?user_name=Guest&pine_id=00000000-0000-0000-0000-000000000000"
)
CARPETA = Path(__file__).resolve().parent
COMPILADOS = CARPETA / "compilados.json"

#: Lo que no puede salir hacia TradingView (en minúsculas): nombres, la entidad, el hospital, el repositorio,
#: correos y enlaces. Va sin comentarios, así que solo se mira el código y sus textos.
DATOS_PERSONALES = (
    r"yesid",
    r"badillo",
    r"motor[-_ ]?glosas",
    r"sinac",
    r"\bhus\b",
    r"hospital",
    r"santander",
    r"bucaramanga",
    r"auditor",
    r"cartera",
    r"github",
    r"claude",
    r"[\w.+-]+@[\w-]+\.[\w.]+",  # un correo
    r"\b\d{7,10}\b",  # una cédula o un teléfono
)


def sin_comentarios(fuente: str) -> str:
    """El script sin comentarios (``// …`` hasta el fin del renglón), con los mismos renglones.

    Deja ``//@version=…`` (el compilador lo necesita) y lo que está dentro de un texto entre comillas, aunque lleve
    ``//``.
    """
    salida: list[str] = []
    i, n = 0, len(fuente)
    comilla = ""
    while i < n:
        ch = fuente[i]
        if comilla:
            salida.append(ch)
            if ch == "\\" and i + 1 < n:
                salida.append(fuente[i + 1])
                i += 2
                continue
            if ch == comilla or ch == "\n":
                comilla = ""
            i += 1
            continue
        if ch in "\"'":
            comilla = ch
            salida.append(ch)
            i += 1
            continue
        if fuente.startswith("//", i):
            fin = fuente.find("\n", i)
            fin = n if fin < 0 else fin
            if fuente.startswith("//@version", i):
                salida.append(fuente[i:fin])
            i = fin
            continue
        salida.append(ch)
        i += 1
    return "".join(salida)


def datos_personales(codigo: str) -> list[str]:
    """Lo que parece un dato personal en el código ya sin comentarios: «renglón N: …». Vacía si no hay."""
    hallados: list[str] = []
    for numero, renglon in enumerate(codigo.splitlines(), start=1):
        if renglon.startswith("//@version"):
            continue
        for patron in DATOS_PERSONALES:
            m = re.search(patron, renglon, re.IGNORECASE)
            if m:
                hallados.append(f"renglón {numero}: «{m.group(0)}»")
    return hallados


def huella(fuente: str) -> str:
    """La huella del código sin comentarios (SHA-256). Cambiar un comentario no la cambia."""
    return hashlib.sha256(sin_comentarios(fuente).encode("utf-8")).hexdigest()


@dataclass
class Resultado:
    """Lo que dijo el compilador de TradingView."""

    compilo: bool
    errores: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    @property
    def limpio(self) -> bool:
        return self.compilo and not self.errores and not self.avisos


def _mensaje(e: dict) -> str:
    texto = str(e.get("message", ""))
    for clave, valor in (e.get("ctx") or {}).items():
        texto = texto.replace("{" + clave + "}", str(valor))
    inicio = e.get("start") or {}
    return f"renglón {inicio.get('line', '?')}:{inicio.get('column', '?')}: {texto}"


def leer_respuesta(respuesta: dict) -> Resultado:
    """La respuesta del compilador: ``success`` y, en ``result``, ``errors2`` y ``warnings2``."""
    res = respuesta.get("result") or {}
    errores = [_mensaje(e) for e in res.get("errors2") or []]
    avisos = [_mensaje(e) for e in res.get("warnings2") or []]
    if not respuesta.get("success") and not errores:
        errores.append(
            str(
                respuesta.get("reason") or respuesta.get("error") or "el compilador no dijo por qué"
            )
        )
    return Resultado(bool(respuesta.get("success")), errores, avisos)


def compilar(fuente: str, timeout: float = 60) -> Resultado:
    """Manda el script, sin comentarios, al compilador de TradingView.

    Lanza ``ValueError`` si en el código quedan datos personales: en ese caso no se manda nada.
    """
    codigo = sin_comentarios(fuente)
    hallados = datos_personales(codigo)
    if hallados:
        raise ValueError("no se manda: parecen datos personales en " + "; ".join(hallados))
    datos = urllib.parse.urlencode({"source": codigo}).encode("utf-8")
    pedido = urllib.request.Request(
        URL, data=datos, headers={"Referer": "https://www.tradingview.com/"}
    )
    with urllib.request.urlopen(pedido, timeout=timeout) as r:
        return leer_respuesta(json.load(r))


def anotar(archivo: Path, fuente: str, cuando: str | None = None) -> None:
    """Anota en ``compilados.json`` la huella del script que compiló sin errores ni avisos."""
    registro = json.loads(COMPILADOS.read_text(encoding="utf-8")) if COMPILADOS.exists() else {}
    registro[archivo.name] = {
        "huella": huella(fuente),
        "compilado": cuando or date.today().isoformat(),
        "errores": 0,
        "avisos": 0,
    }
    COMPILADOS.write_text(
        json.dumps(registro, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compila scripts .pine con el compilador de TradingView."
    )
    parser.add_argument("archivos", nargs="+", type=Path)
    parser.add_argument(
        "--anotar", action="store_true", help="anota la huella de los que compilan limpios"
    )
    args = parser.parse_args(argv)
    peor = 0
    for archivo in args.archivos:
        fuente = archivo.read_text(encoding="utf-8")
        print(f"== {archivo.name}")
        try:
            res = compilar(fuente)
        except ValueError as e:
            print(f"   {e}")
            peor = max(peor, 2)
            continue
        except OSError as e:
            print(f"   no se pudo llegar al compilador de TradingView: {e}")
            peor = max(peor, 2)
            continue
        for m in res.errores:
            print(f"   ERROR {m}")
        for m in res.avisos:
            print(f"   AVISO {m}")
        if res.limpio:
            print("   compila sin errores ni avisos")
            if args.anotar:
                anotar(archivo, fuente)
                print(f"   huella anotada en {COMPILADOS.name}")
        else:
            peor = max(peor, 1)
    return peor


if __name__ == "__main__":
    sys.exit(main())
