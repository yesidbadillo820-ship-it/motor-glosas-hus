"""glosas_sin_reusar_numeros.py — Que el número de una glosa borrada no lo tome otra.

12-11-2026 (PN-35, punto 4 de la prueba y error de «Papelera»).

QUÉ ARREGLA. Hoy la base le da a cada glosa nueva «el número más alto que haya,
más uno». Si se borra la última glosa que entró, la que llegue después toma ese
mismo número, y con él quedan apuntando a la glosa nueva las notas privadas, los
comentarios, las tareas y los renglones del registro de la vieja. Después de
esta herramienta la base recuerda el número más alto que dio alguna vez y nunca
vuelve a dar uno ya usado.

CÓMO LO HACE. Rehace la tabla de las glosas con el procedimiento que da SQLite,
todo de una sola vez: si algo no cuadra, se deshace y la base queda igual. Antes
de dar el cambio por bueno comprueba que las glosas son las mismas (cuántas y su
contenido entero), que las columnas y los índices quedaron iguales, que no se
rompió ninguna llave y que la tabla quedó sana. El detalle está en
`app/services/glosas_sin_reusar_numeros.py`.

SOLO LEE, salvo que se le pase --ensayo o --aplicar. Muestra solo cuentas: ni
facturas, ni nombres, ni correos.

USO  (PowerShell, desde C:\\motor-glosas\\repo, con la sesión normal del auditor)

Los pasos se corren DE A UNO, leyendo lo que dice cada uno antes de seguir. No
se pegan los tres juntos.

  Paso 1. Mirar cómo está. No cambia nada; tarda unos segundos.

      .\\venv\\Scripts\\python.exe tools\\glosas_sin_reusar_numeros.py

  Paso 2. Ensayo: hace todo sobre una COPIA y la revisa. La base no se toca.
  Necesita libre en el disco lo que pesa la base. Se puede correr con el motor
  abierto y con gente trabajando. Dice cuánto tardaría la de verdad.

      .\\venv\\Scripts\\python.exe tools\\glosas_sin_reusar_numeros.py --ensayo

  Paso 3. De verdad: deja una copia de seguridad y convierte la base. Solo si
  el ensayo dijo «EL ENSAYO SALIÓ BIEN».

      .\\venv\\Scripts\\python.exe tools\\glosas_sin_reusar_numeros.py --aplicar

  Si en el disco de la base no cabe la copia, se le da otra carpeta:

      .\\venv\\Scripts\\python.exe tools\\glosas_sin_reusar_numeros.py --ensayo --carpeta "D:\\otra\\carpeta"

EL PASO 3 Y EL MOTOR. No hace falta cerrar el motor (en el PC su vigilante lo
revive solo). La herramienta le pregunta al motor si hay gente trabajando —la
misma pregunta que hace el autodespliegue antes de reiniciarlo— y, si la hay, no
hace nada: se corre en un rato quieto. Antes de empezar pide escribir la palabra
CONVERTIR. Mientras convierte, el motor no puede guardar: espera y después
sigue. El ensayo dice cuántos segundos dura eso.

Permisos: sesión normal del auditor. No necesita ser administrador.

Después de --aplicar queda al lado de la base (o en --carpeta) un archivo
«…antes-de-no-reusar-numeros-AAAAMMDD-HHMMSS…»: es la copia de seguridad. Cuando
se vea que el motor sigue trabajando bien, se puede borrar. Si la base no llegó
a convertirse, la herramienta borra esa copia ella misma.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import urllib.request
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ANCHO = 74
#: El puerto del motor de producción en el PC: el mismo que mira el autodespliegue.
PUERTO_DEL_MOTOR = 8080
#: Lo que dice debajo del título, para reconocerla en el PC.
VERSION = "versión que se puede correr con el motor abierto"
#: Lo que hay que escribir para que --aplicar empiece.
PALABRA = "CONVERTIR"
#: Desde cuántos MB se avisa que el diario de la base quedó sin vaciar.
DIARIO_QUE_SE_AVISA = 50
#: Lo que el motor espera para guardar cuando la base está ocupada (`app/database.py`).
ESPERA_DEL_MOTOR = 30


def _n(valor: float) -> str:
    return f"{valor:,.0f}".replace(",", ".")


def _mostrar(e) -> None:
    print("=" * ANCHO)
    print("  El número de las glosas: ¿lo puede tomar otra?")
    # Para saber, antes de correr nada, que el PC ya tiene el arreglo del 12-11
    # por la tarde: la versión de antes no terminaba con el motor escribiendo.
    print(f"  ({VERSION})")
    print("=" * ANCHO)
    print(f"  Glosas en la base ........................ {_n(e.glosas)}")
    print(f"  Número más alto que hay hoy .............. {_n(e.numero_mas_alto)}")
    print("  Más alto que la papelera o el registro")
    print(f"    ya nombran (de glosas borradas) ........ {_n(e.marca)}")
    print(f"  Número que tomaría la próxima glosa ...... {_n(e.siguiente)}")
    print(f"  La base pesa ............................. {_n(e.pesa_mb)} MB")
    print(f"  Libre en ese disco ....................... {_n(e.libre_mb)} MB")
    print()
    if e.ya_no_reusa:
        print("  YA ESTÁ: la base no vuelve a dar un número usado. No hay nada que hacer.")
    else:
        print("  HOY SÍ SE REUSAN: si se borra la última glosa, la siguiente toma su número.")
        if e.tomaria_uno_usado:
            print("  OJO: la próxima glosa tomaría un número que ya fue de una glosa borrada.")
        if e.impedimentos:
            print()
            print("  NO SE PUEDE CONVERTIR con esta herramienta, porque:")
            for motivo in e.impedimentos:
                print(f"    - {motivo}")
            print("  Mande esta pantalla al chat.")
        else:
            print("  Se puede convertir. Primero --ensayo; si sale bien, --aplicar.")
            if not e.cabe_la_copia:
                print("  OJO: en ese disco NO cabe la copia. Use --carpeta con otra carpeta.")
    print("=" * ANCHO)


def _ocupacion_del_motor(puerto: int) -> Optional[dict]:
    """Lo que el motor contesta a «¿hay alguien trabajando?». None si no contesta.

    Es la pregunta que hace el autodespliegue antes de reiniciarlo
    (`GET /sistema/ocupacion`): no pide sesión y no dice quién ni qué hace.
    """
    try:
        direccion = f"http://127.0.0.1:{puerto}/sistema/ocupacion"
        # Sin proxy: es este mismo equipo. Con el proxy de la red, la pregunta
        # saldría hacia afuera, no llegaría, y un motor abierto parecería cerrado.
        directo = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with directo.open(direccion, timeout=5) as respuesta:
            dato = json.loads(respuesta.read().decode("utf-8"))
        return dato if isinstance(dato, dict) else None
    except Exception:  # noqa: BLE001 — no contesta: el motor está cerrado
        return None


def _por_que_no_ahora(ocupacion: Optional[dict]) -> str:
    """Por qué no conviene convertir en este momento. Vacío si se puede."""
    if not ocupacion:
        return ""
    corriendo = int(ocupacion.get("analisis_en_curso") or 0)
    if corriendo:
        return f"El motor tiene {corriendo} trabajo(s) corriendo (un análisis, una importación)."
    if ocupacion.get("hay_gente_trabajando"):
        hace = int(ocupacion.get("segundos_inactivo") or 0)
        return f"Hay gente trabajando en el motor: alguien hizo algo hace {hace} s."
    return ""


def _ensayar(s, ruta: Path, carpeta: Optional[Path]) -> int:
    print("  ENSAYO sobre una copia. La base de verdad no se toca.")
    r = s.ensayar(ruta, print, carpeta)
    print()
    print(f"  EL ENSAYO SALIÓ BIEN en {r.segundos} s: {_n(r.glosas)} glosas, todas iguales.")
    print(f"  La próxima glosa tomaría el número {_n(r.siguiente)}.")
    print(f"  La base de verdad estaría ocupada unos {r.segundos_ocupada} s. En ese rato el")
    print(f"  motor no puede guardar: espera (hasta {ESPERA_DEL_MOTOR} s) y después sigue.")
    if r.segundos_ocupada > ESPERA_DEL_MOTOR * 0.6:
        print("  OJO: es casi lo que el motor espera, o más. Hágalo cuando no haya nadie.")
    print(f"  La base de verdad crecería unos {_n(r.crece_mb)} MB: la tabla se escribe entera")
    print("  de nuevo. El espacio de la vieja queda libre adentro y se vuelve a usar.")
    print("  La copia del ensayo ya se borró. La base de verdad sigue como estaba.")
    print("  Para hacerlo de verdad, en un rato quieto: corra lo mismo con --aplicar.")
    return 0


def _aplicar(s, ruta: Path, carpeta: Optional[Path], puerto: Optional[int]) -> int:
    print("  DE VERDAD.")
    if puerto is None:
        print("  Con --base no se le pregunta al motor si hay gente trabajando.")
    else:
        ocupacion = _ocupacion_del_motor(puerto)
        motivo = _por_que_no_ahora(ocupacion)
        if motivo:
            print()
            print(f"  NO SE HIZO. {motivo}")
            print("  Espere a un rato quieto (el almuerzo, el final de la tarde) y vuelva a")
            print("  correr este paso. La base quedó como estaba.")
            return 1
        if ocupacion is None:
            print(f"  El motor no contesta en el puerto {puerto}: está cerrado.")
        else:
            quieto = _n(ocupacion.get("segundos_inactivo") or 0)
            print(f"  El motor está abierto y quieto: lleva {quieto} s sin que nadie haga nada.")
    print("  Mientras se convierte, el motor no puede guardar: espera y después sigue.")
    print(f"  Para seguir escriba {PALABRA} y Enter. Con cualquier otra cosa no se hace nada.")
    try:
        dicho = input("  > ")
    except EOFError:
        dicho = ""
    if dicho.strip() != PALABRA:
        print()
        print("  NO SE HIZO: no se escribió la palabra. La base quedó como estaba.")
        return 1

    def _que_siga_quieto() -> None:
        if puerto is None:
            return
        motivo = _por_que_no_ahora(_ocupacion_del_motor(puerto))
        if motivo:
            raise s.NoSePuede(
                motivo + " Entró mientras se hacía la copia. Espere a un rato quieto y "
                "vuelva a correr este paso."
            )

    print("  Primero la copia de seguridad.")
    r = s.aplicar(ruta, print, carpeta, antes_de_convertir=_que_siga_quieto)
    print()
    print(f"  LISTO en {r.segundos} s: {_n(r.glosas)} glosas, todas iguales.")
    print(f"  La base estuvo ocupada {r.segundos_ocupada} s y creció {_n(r.crece_mb)} MB.")
    if r.diario_mb >= DIARIO_QUE_SE_AVISA:
        print(f"  De eso, {_n(r.diario_mb)} MB están en un archivo temporal al lado de la base (el")
        print("  que termina en -wal): alguien estaba leyendo y no se pudo vaciar. Se borra")
        print("  solo la próxima vez que el motor se reinicie.")
    print(f"  La próxima glosa tomará el número {_n(r.siguiente)}, y ninguno usado antes.")
    print(f"  Copia de seguridad: {r.copia}")
    print("  Cuando vea que el motor trabaja bien, esa copia se puede borrar.")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Que el número de una glosa borrada no lo tome otra. Sin opciones, solo lee."
    )
    p.add_argument("--ensayo", action="store_true", help="hacerlo sobre una copia; no toca la base")
    p.add_argument(
        "--aplicar", action="store_true", help="convertir la base, con copia de seguridad"
    )
    p.add_argument(
        "--carpeta", default="", help="dónde dejar la copia (por defecto, junto a la base)"
    )
    p.add_argument(
        "--base", default="", help="ruta del archivo de la base (por defecto, la del motor)"
    )
    p.add_argument(
        "--puerto",
        type=int,
        default=None,
        help=f"puerto del motor al que se le pregunta si hay gente (por defecto, {PUERTO_DEL_MOTOR})",
    )
    a = p.parse_args(argv)
    if a.ensayo and a.aplicar:
        print("Escoja una: --ensayo o --aplicar.")
        return 2
    try:
        sys.stdout.reconfigure(errors="replace")  # la consola de Windows no tiene todas las letras
    except (AttributeError, ValueError):
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes

    from app.services import glosas_sin_reusar_numeros as s

    try:
        if a.base:
            ruta = Path(a.base)
            # Una base que no es la del motor: no hay a quién preguntarle, salvo
            # que se diga en qué puerto está el motor que la usa.
            puerto = a.puerto
        else:
            from app.core.config import get_settings

            ruta = s.ruta_de_la_base(get_settings().database_url)
            puerto = a.puerto or PUERTO_DEL_MOTOR
        carpeta = Path(a.carpeta) if a.carpeta else None
        if carpeta and not carpeta.is_dir():
            print(f"No existe la carpeta {carpeta}.")
            return 2
        estado = s.mirar(ruta)
        _mostrar(estado)
        if not (a.ensayo or a.aplicar):
            return 0
        if estado.ya_no_reusa:
            return 0
        if estado.impedimentos:
            return 1
        print()
        if a.ensayo:
            return _ensayar(s, ruta, carpeta)
        return _aplicar(s, ruta, carpeta, puerto)
    except s.NoSePuede as e:
        print()
        print(f"  NO SE HIZO. {e}")
        print("  La base quedó como estaba.")
        return 1
    except sqlite3.Error as e:
        print()
        print(f"  NO SE TERMINÓ. La base contestó: {e}")
        if "full" in str(e).lower():
            print("  Se llenó el disco. Libere espacio, o dé otra carpeta con --carpeta.")
        if a.aplicar:
            print("  Todo va de una sola vez: si no alcanzó a terminar, la base quedó como")
            print("  estaba. Compruébelo corriendo el paso 1, y mande esta pantalla al chat.")
        else:
            print("  La base de verdad no se tocó. Mande esta pantalla al chat.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
