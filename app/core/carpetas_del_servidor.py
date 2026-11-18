r"""Preguntar por una carpeta del servidor sin que el motor se caiga.

18-11-2026. El PC del motor perdió la entrada a `\\Prime` y Windows le contestaba
«El nombre de la cuenta destino es incorrecto» (error 1396) a todo lo que el
motor pedía de allá. Tres pantallas lo mostraron de tres maneras:

- «Contratos y tarifas» lo dijo bien: «El motor no alcanza la carpeta… Windows
  contestó: El nombre de la cuenta destino es incorrecto».
- «Soportes» contestó «El motor tuvo un error inesperado».
- La ficha de la bandeja mostró el error crudo, con su código y la ruta.

La causa de las dos últimas es una sola: `Path.exists()` (y `is_dir()`,
`is_file()`) NO contesta «no» cuando Windows devuelve un error de red o de
cuenta. Solo calla ante «no existe»; con cualquier otro error, lanza. El motor
del PC corre con Python 3.12, donde eso sigue siendo así.

Aquí queda una sola forma de preguntar (`mirar`) y una sola forma de decir por
qué no se pudo (`motivo`), para que todas las pantallas lo digan igual.

El mismo día salió lo que sigue de ahí: «no se pudo mirar» no es «no hay». Lo
que iba a concluir algo de una carpeta que no se dejó mirar (que a una factura
le falta el RIPS, que no tiene archivos) no lo concluye: lanza `SinServidor`.
"""

from __future__ import annotations

import os
import stat
from typing import Any, Iterable, NamedTuple, Optional

# «No existe ese archivo o esa carpeta» (2 y 3). Los demás «no encontrado» de
# Windows son de red: «No se ha encontrado la ruta de acceso de la red» (53),
# «No se encuentra el nombre de red» (67). Esos sí se le dicen al auditor.
_WINDOWS_NO_EXISTE = (2, 3)


class Mirada(NamedTuple):
    """Lo que se supo de una ruta. `error` es lo que contestó el sistema, o None."""

    existe: bool
    es_carpeta: bool
    es_archivo: bool
    error: Optional[OSError]

    @property
    def motivo(self) -> str:
        """Por qué no se alcanza, en una frase para el auditor. «» si no hay nada
        que decir (se alcanza, o sencillamente no existe)."""
        return motivo(self.error)


_NADA = Mirada(False, False, False, None)


def mirar(ruta: Any) -> Mirada:
    """¿Existe esa ruta? ¿Es una carpeta o un archivo? Nunca lanza.

    Es un solo viaje al servidor, igual que `Path.exists()`. Si el sistema
    contesta con un error, se devuelve en `error` en vez de lanzarlo.
    """
    if not ruta:
        return _NADA
    try:
        st = os.stat(ruta)
    except OSError as e:
        return Mirada(False, False, False, e)
    except ValueError:  # una ruta que no se puede escribir (un carácter nulo)
        return _NADA
    return Mirada(True, stat.S_ISDIR(st.st_mode), stat.S_ISREG(st.st_mode), None)


def _no_existe_y_nada_mas(e: OSError) -> bool:
    """True si el error es «no existe», sin nada de red de por medio. Cuenta
    también «un tramo de la ruta no es una carpeta», como hace `Path.exists()`."""
    if not isinstance(e, (FileNotFoundError, NotADirectoryError)):
        return False
    codigo = getattr(e, "winerror", None)
    return codigo is None or codigo in _WINDOWS_NO_EXISTE


def motivo(e: Optional[BaseException]) -> str:
    """Lo que contestó el sistema al abrir una carpeta, en una frase (o «»).

    - Sin permiso: se dice que la cuenta del motor no tiene permiso.
    - «No existe»: no se dice nada más; quien llama ya dijo que no la alcanza.
    - Cualquier otro error (de red, de cuenta): lo que contestó Windows, que es
      lo que sistemas necesita oír. Solo el mensaje: sin el código ni la ruta.
    """
    if isinstance(e, SinServidor):
        return str(e)  # ya es la frase para el auditor
    if isinstance(e, PermissionError):
        return "La cuenta con la que corre el motor no tiene permiso sobre esa carpeta."
    if isinstance(e, OSError) and not _no_existe_y_nada_mas(e):
        dicho = str(e.strerror or "").strip().rstrip(".")
        return f"Windows contestó: {dicho or e}."
    return ""


class SinServidor(OSError):
    """El sistema no dejó mirar una carpeta del servidor, y por eso algo NO se hizo.

    «No se pudo mirar» no es «no hay». Con el servidor sin contestar, el motor
    llegó a decir «le falta el XML, el RIPS y el CUV» y a armar un paquete vacío
    encima del bueno. Quien iba a concluir algo de esas carpetas lanza esto en
    vez de concluirlo. El texto ya es el aviso para el auditor: sin la ruta.
    `dicho` es solo lo que contestó el sistema, para armar otro aviso con eso.
    """

    def __init__(self, aviso: str, dicho: str = ""):
        super().__init__(aviso)
        self.dicho = dicho


def lo_que_impide_mirar(carpetas: Iterable[Any]) -> str:
    """Lo que contestó el sistema de la primera de esas carpetas que no dejó
    mirar, en una frase. «» si las deja mirar todas, o si sencillamente no
    existen. Es un viaje al servidor por carpeta, y se detiene en la primera."""
    for carpeta in carpetas:
        dicho = mirar(carpeta).motivo
        if dicho:
            return dicho
    return ""


def por_que_no_se_lee(e: OSError, si_ya_no_existe: str) -> str:
    """Por qué no se pudo leer una carpeta que el motor conocía, para la lista
    de «carpetas que no se pudieron leer».

    A una ruta de red que no se encuentra Windows le contesta «no encontrado»
    (53, 67), igual que a una carpeta borrada. Antes las dos salían como «ya no
    existe: la renombraron o la movieron»; con el servidor caído eso es falso.
    """
    if isinstance(e, PermissionError):
        return "El motor no tiene permiso para abrirla."
    dicho = motivo(e)
    return f"El motor no la alcanza en este momento. {dicho}" if dicho else si_ya_no_existe


def es_del_servidor(ruta: Any) -> bool:
    r"""True si la ruta es de un servidor de la red (`\\Prime\carpeta\…`)."""
    texto = str(ruta or "")
    if len(texto) < 5 or texto[:2] not in ("\\\\", "//"):
        return False
    # `\\?\C:\…` es un disco local escrito en largo; `\\?\UNC\…` sí es de red.
    if texto[2:4] in ("?\\", "?/", ".\\", "./"):
        return texto[4:8].upper() in ("UNC\\", "UNC/")
    return texto[2] not in ("\\", "/")


def aviso_de(e: BaseException) -> Optional[str]:
    """El aviso para la pantalla cuando un error sin atajar es del servidor.

    Devuelve None si el error no es de una carpeta o un archivo de la red: ese
    sigue saliendo como «error inesperado». El aviso NO nombra la ruta: puede
    salir en una dirección que contesta sin sesión.
    """
    if isinstance(e, SinServidor):
        return str(e)
    if not isinstance(e, OSError):
        return None
    if not (es_del_servidor(e.filename) or es_del_servidor(getattr(e, "filename2", None))):
        return None
    if isinstance(e, PermissionError):
        dicho = "La cuenta con la que corre el motor no tiene permiso sobre esa carpeta."
    else:
        texto = str(e.strerror or "").strip().rstrip(".")
        dicho = f"Windows contestó: {texto}." if texto else "Windows no dijo por qué."
    return (
        "El motor no pudo abrir una carpeta o un archivo del servidor del hospital. "
        f"{dicho} No es algo que usted haya hecho mal. Si pasa en varias pantallas, el PC "
        "del motor perdió la entrada al servidor: avise a sistemas con este aviso."
    )
