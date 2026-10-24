"""El Excel que no abre, dicho para el auditor.

POR QUÉ EXISTE (24-10-2026). Un Excel con contraseña, un .xls viejo o una
descarga que quedó a medias, subidos a la mesa de conciliación o a Glosas
ADRES, le decían al auditor «No se pudo leer el archivo: File is not a zip
file». Es el error de Python tal cual: no dice qué tiene el archivo ni qué
hacer con él.

Los tres casos tienen la misma causa: el archivo no es un .xlsx por dentro.
Un .xlsx es un .zip con el libro adentro; un Excel con contraseña se guarda
cifrado en el formato viejo (el del .xls), y por eso openpyxl ve «no es un
zip». Lo que el auditor puede hacer es lo mismo para los tres: abrirlo en
Excel y guardarlo otra vez como .xlsx.

La lógica vive acá, y no en cada ruta, para que el aviso sea el mismo en
todas las pantallas que reciben un Excel.
"""

from __future__ import annotations

import zipfile

from openpyxl.utils.exceptions import InvalidFileException

_NO_ABRE = (
    "{el_archivo} no se puede abrir como Excel (.xlsx). Pasa cuando tiene contraseña, "
    "cuando es un Excel viejo (.xls) o un PDF con nombre de Excel, o cuando la descarga "
    "quedó a medias. Ábralo en Excel, quítele la contraseña si la tiene, guárdelo con "
    "«Guardar como → Libro de Excel (.xlsx)» y súbalo otra vez."
)


def no_abre_como_excel(e: BaseException) -> bool:
    """¿El error dice que el archivo no es un .xlsx por dentro?

    · `zipfile.BadZipFile`: con contraseña, .xls viejo, PDF renombrado o
      descarga a medias.
    · `InvalidFileException` de openpyxl: lo que dice cuando se le da un .xls.
    · El `KeyError` de un .zip que no trae las partes del libro: lo lanza
      zipfile con su frase «There is no item named …». Solo ESE: un KeyError
      del propio motor (una columna que falta en un diccionario) es un error
      del motor, no del archivo, y no se debe disfrazar de archivo dañado.
    """
    if isinstance(e, (zipfile.BadZipFile, InvalidFileException)):
        return True
    return isinstance(e, KeyError) and "There is no item named" in str(e)


def mensaje_al_leer_excel(e: BaseException, nombre: str | None, texto_de_hoy: str) -> str:
    """El aviso para la pantalla cuando falla la lectura de un Excel.

    Si el archivo no abre como .xlsx, dice cuál es, por qué pasa y qué hacer.
    Para cualquier otro error devuelve `texto_de_hoy`, el que ya tenía la
    ruta: esos sí dicen qué encontró el lector (una columna, una hoja).
    """
    if not no_abre_como_excel(e):
        return texto_de_hoy
    nombre = (nombre or "").strip()
    el_archivo = f"El archivo «{nombre}»" if nombre else "El archivo que subió"
    return _NO_ABRE.format(el_archivo=el_archivo)
