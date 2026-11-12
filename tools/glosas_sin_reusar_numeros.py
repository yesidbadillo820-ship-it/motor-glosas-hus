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
rompió ninguna llave y que la base entera está sana. El detalle está en
`app/services/glosas_sin_reusar_numeros.py`.

SOLO LEE, salvo que se le pase --ensayo o --aplicar. Muestra solo cuentas: ni
facturas, ni nombres, ni correos.

USO  (desde C:\\motor-glosas\\repo, con la sesión normal del auditor)

    :: 1) Mirar cómo está (no cambia nada, tarda unos segundos)
    venv\\Scripts\\python.exe tools\\glosas_sin_reusar_numeros.py

    :: 2) Ensayo: hace todo sobre una COPIA y la revisa. La base no se toca.
    ::    Necesita libre en el disco lo que pesa la base. Tarda unos minutos.
    venv\\Scripts\\python.exe tools\\glosas_sin_reusar_numeros.py --ensayo

    :: 3) De verdad: deja una copia de seguridad y convierte la base.
    ::    Con el motor CERRADO y sin nadie trabajando. Tarda unos minutos.
    venv\\Scripts\\python.exe tools\\glosas_sin_reusar_numeros.py --aplicar

    :: Si en el disco de la base no cabe la copia, se le da otra carpeta:
    venv\\Scripts\\python.exe tools\\glosas_sin_reusar_numeros.py --ensayo --carpeta "D:\\otra\\carpeta"

Permisos: sesión normal del auditor. No necesita ser administrador.

Después de --aplicar queda al lado de la base (o en --carpeta) un archivo
«…antes-de-no-reusar-numeros-AAAAMMDD-HHMMSS…»: es la copia de seguridad. Cuando
se vea que el motor sigue trabajando bien, se puede borrar.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ANCHO = 74


def _n(valor: float) -> str:
    return f"{valor:,.0f}".replace(",", ".")


def _mostrar(e) -> None:
    print("=" * ANCHO)
    print("  El número de las glosas: ¿lo puede tomar otra?")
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
    a = p.parse_args(argv)
    if a.ensayo and a.aplicar:
        print("Escoja una: --ensayo o --aplicar.")
        return 2
    try:
        sys.stdout.reconfigure(errors="replace")  # la consola de Windows no tiene todas las letras
    except (AttributeError, ValueError):
        pass

    from app.services import glosas_sin_reusar_numeros as s

    try:
        if a.base:
            ruta = Path(a.base)
        else:
            from app.core.config import get_settings

            ruta = s.ruta_de_la_base(get_settings().database_url)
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
            print("  ENSAYO sobre una copia. La base de verdad no se toca.")
            r = s.ensayar(ruta, print, carpeta)
            print()
            print(
                f"  EL ENSAYO SALIÓ BIEN en {r.segundos} s: {_n(r.glosas)} glosas, todas iguales."
            )
            print(f"  La próxima glosa tomaría el número {_n(r.siguiente)}.")
            print("  La copia del ensayo ya se borró. La base de verdad sigue como estaba.")
            print("  Para hacerlo de verdad: cierre el motor y corra lo mismo con --aplicar.")
            return 0
        print("  DE VERDAD. Primero la copia de seguridad.")
        r = s.aplicar(ruta, print, carpeta)
        print()
        print(f"  LISTO en {r.segundos} s: {_n(r.glosas)} glosas, todas iguales.")
        print(f"  La próxima glosa tomará el número {_n(r.siguiente)}, y ninguno usado antes.")
        print(f"  Copia de seguridad: {r.copia}")
        print("  Ya puede abrir el motor. Cuando vea que trabaja bien, esa copia se puede borrar.")
        return 0
    except s.NoSePuede as e:
        print()
        print(f"  NO SE HIZO. {e}")
        print("  La base quedó como estaba.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
