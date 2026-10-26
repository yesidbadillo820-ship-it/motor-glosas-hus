"""El texto con que se despide un bot de consola, listo para la pantalla.

24-10-2026. Los bots de `tools/` nacieron para la consola: cuando no
reconocen un archivo se despiden con `raise SystemExit("ERROR: …")`. La
pantalla los corre dentro del mismo proceso del motor, y SystemExit no es un
error común —no lo atrapa un `except Exception`—: un Excel del VCO con un
título cambiado, o un reporte del ADRES con otro encabezado, apagaba el motor
para todos los que estuvieran trabajando (se comprobó con uvicorn: la
petición devuelve 500 y el proceso termina).

Cada servicio que llama un bot atrapa el SystemExit y lo convierte en su
propio error, el que su ruta ya contesta con un 400. Acá vive solo el texto,
para que se arme igual en todas partes. Los bots no se tocan: por consola
siguen diciendo lo mismo.
"""

from __future__ import annotations

__all__ = ["SIN_MOTIVO", "mensaje_de_salida"]

_PREFIJO = "ERROR:"

# Algunos bots salen con un número (`SystemExit(2)`) y dejan el motivo solo en
# su registro: la pantalla no puede quedar con un «2» por todo mensaje.
SIN_MOTIVO = (
    "No se pudo leer el archivo y el programa no dijo por qué. Revise que sea el "
    "archivo que pide esta pantalla y que no le hayan cambiado los títulos de las "
    "columnas; si lo es, avísele a soporte para que mire el registro del motor."
)


def mensaje_de_salida(
    exc: SystemExit, *, rutas: dict[str, str] | None = None, que_hacer: str = ""
) -> str:
    """El mensaje del bot, sin lo que en la pantalla sobra.

    - Sin el «ERROR: » del principio, que en la consola sirve y acá no.
    - Con las rutas temporales del servidor (`rutas`: ruta → cómo la reconoce
      el auditor) cambiadas por lo que el auditor subió: la carpeta temporal
      no le dice nada. Va primero la ruta completa y después el nombre suelto.
    - Con `que_hacer` al final, porque el bot dice qué pasó pero no siempre
      qué tiene que hacer el auditor.
    """
    codigo = exc.code
    if not isinstance(codigo, str) or not codigo.strip():
        return SIN_MOTIVO
    texto = codigo.strip()
    if texto.upper().startswith(_PREFIJO):
        texto = texto[len(_PREFIJO) :].lstrip()
    for ruta, nombre in (rutas or {}).items():
        if ruta:
            texto = texto.replace(ruta, nombre)
    texto = texto[:1].upper() + texto[1:]
    if not que_hacer:
        return texto
    # El de VCO termina en la lista de encabezados, sin punto.
    if not texto.endswith((".", ":", "!", "?")):
        texto += "."
    return f"{texto} {que_hacer}"
