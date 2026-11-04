"""
importar_ficha_excel — Carga el Excel maestro «RADICAR FACTURAS ENTIDADES.xlsx» en
la ficha de entidades, SIN CONTRASEÑAS.

Lo pidió Yesid el 04-11-2026 (RF-01 y RF-02 de docs/DECISIONES_DEL_AUDITOR.md):
el Excel es el insumo principal del ecosistema de radicación de facturas, y
«Avanza con el primer PR para cargar el Excel como ficha de entidades sin las
claves».

Qué deja:
  config/entidades.json               → lo que se guarda en el repositorio: por
      entidad, el canal y la dirección para radicar, cartera, devoluciones y
      glosas. Sin contraseñas: ni los campos de clave ni la clave escrita dentro
      de un texto («… CONTRASEÑA: xxxx»), que se cambia por
      «[en el archivo local de claves]».
  config/entidades.credenciales.json  → archivo LOCAL que no se versiona
      (.gitignore). Guarda las contraseñas y el texto completo de las celdas que
      traían una clave. La Suite lo une con la ficha al abrir
      (nucleo.registro._fusionar_credenciales), así que en el PC se ve todo.

Los usuarios de portal se quedan en la ficha, como estaban (RF-02: «DEJALAS»).

Uso:
    python herramientas/importar_ficha_excel.py "RUTA\\RADICAR FACTURAS ENTIDADES.xlsx"
        Escribe la ficha y el archivo local de claves.

    python herramientas/importar_ficha_excel.py "RUTA\\...xlsx" --solo-credenciales
        Solo actualiza el archivo local de claves. Es el que se corre en el PC
        de cartera, donde la ficha llega con el motor y no se toca a mano.

Si el Excel cambia de columnas, el script se detiene y dice cuál no encontró:
no adivina dónde quedó cada dato.
"""

import argparse
import datetime
import json
import os
import re
import shutil
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from nucleo.registro import CAMPOS_SECRETOS  # noqa: E402

RUTA_FICHA = os.path.join(BASE, "config", "entidades.json")
RUTA_CREDENCIALES = os.path.join(BASE, "config", "entidades.credenciales.json")
HOJA = "CONSOLIDADO"
ORIGEN = "RADICAR_FACTURAS_ENTIDADES.xlsx"

# Columna del Excel (desde 0) de cada campo de la ficha. Se sacó cruzando el
# Excel del 04-11-2026 con la ficha del 10-07-2026 (123 entidades con el mismo
# NIT): cada campo coincidía con su columna. Al lado, lo que tiene que decir el
# encabezado (fila de «NIT | EMPRESAS») para que se acepte el archivo.
COLUMNAS = {
    "radicacion": {
        "link": (2, "LINK"),
        "usuario": (3, "USUARIO"),
        "contrasena": (4, "CONTRASE"),
        "telefono": (5, "TEL"),
        "correo": (6, "CORREO"),
        "contacto": (7, "NOMBRE"),
        "cargo": (8, "CARGO"),
    },
    "cartera": {
        "link": (9, "LINK"),
        "usuario": (10, "USUARIO"),
        "clave": (11, "CLAVE"),
    },
    "devoluciones": {
        "medio": (12, "PLATAFORMA"),
        "link_direccion": (13, "LINK"),
        "credenciales": (14, "USUARIO"),
        "manual": (15, "MANUAL"),
        "medio_contacto": (16, "MEDIO"),
        "nombre_contacto": (17, "NOMBRE"),
        "observaciones": (18, "OBSERVACION"),
        "ciudad": (19, "CIUDAD"),
    },
    "glosas": {
        "medio": (21, "PLATAFORMA"),
        "link_direccion": (22, "LINK"),
        "credenciales": (23, "USUARIO"),
        "manual": (24, "MANUAL"),
        "medio_contacto": (25, "MEDIO"),
        "nombre_contacto": (26, "NOMBRE"),
        "observaciones": (27, "OBSERVACION"),
        "ciudad": (28, "CIUDAD"),
    },
}

# La clave escrita dentro de un texto: desde la palabra hasta el fin de la línea
# o el siguiente «;» o «|». Se tapa de más antes que de menos: el texto completo
# queda en el archivo local.
_RE_CLAVE_ESCRITA = re.compile(
    r"\b(CONTRASE[ÑN]AS?|CLAVES?|PASSWORD|PWD)\b(\s*[:=]?\s*)[^\n;|]*", re.IGNORECASE
)
TAPADO = "[en el archivo local de claves]"

CABECERA_LOCAL = (
    "Contraseñas de los portales — ARCHIVO LOCAL, NO SE SUBE AL REPOSITORIO. "
    "La Suite lo une con entidades.json al abrir (emparejando por NIT o, si el NIT "
    "falta o se repite, por nombre). Lo escribe herramientas/importar_ficha_excel.py."
)


class ExcelDistinto(Exception):
    """El Excel no tiene la forma que se conoce: no se adivina."""


def _texto(valor):
    if valor is None:
        return ""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).strip()


def _sin_tildes(texto):
    return (
        texto.upper()
        .replace("Á", "A")
        .replace("É", "E")
        .replace("Í", "I")
        .replace("Ó", "O")
        .replace("Ú", "U")
    )


def tiene_clave_escrita(texto):
    return bool(_RE_CLAVE_ESCRITA.search(texto or ""))


def sin_claves(texto):
    """El texto con la clave escrita tapada (lo demás queda igual)."""
    return _RE_CLAVE_ESCRITA.sub(lambda m: m.group(1) + (m.group(2) or ": ") + TAPADO, texto or "")


def _filas(ruta_excel):
    import openpyxl

    libro = openpyxl.load_workbook(ruta_excel, read_only=True, data_only=True)
    if HOJA not in libro.sheetnames:
        raise ExcelDistinto(f"El Excel no tiene la hoja «{HOJA}» (tiene: {libro.sheetnames}).")
    filas = [list(f) for f in libro[HOJA].iter_rows(values_only=True)]
    libro.close()
    return filas


def _cabecera(filas):
    """El índice de la fila de encabezados («NIT | EMPRESAS»)."""
    for i, fila in enumerate(filas[:10]):
        celdas = [_sin_tildes(_texto(c)) for c in fila[:2]]
        if len(celdas) == 2 and "NIT" in celdas[0] and "EMPRESA" in celdas[1]:
            return i
    raise ExcelDistinto("No se encontró la fila de encabezados «NIT | EMPRESAS».")


def _revisar_columnas(encabezado):
    faltan = []
    for seccion, campos in COLUMNAS.items():
        for campo, (col, palabra) in campos.items():
            dice = _sin_tildes(_texto(encabezado[col] if col < len(encabezado) else ""))
            if palabra not in dice:
                faltan.append(f"{seccion}.{campo}: columna {col + 1} dice «{dice}»")
    if faltan:
        raise ExcelDistinto(
            "Las columnas no son las de siempre; no se adivina dónde quedó cada dato:\n  "
            + "\n  ".join(faltan)
        )


def estado_de(entidad):
    """La misma regla de la ficha del 10-07: portal de radicación → OPERATIVA;
    solo correo → POR_ARMAR; nada → SIN_DATOS."""
    if entidad["radicacion"].get("link"):
        return "OPERATIVA"
    if entidad["radicacion"].get("correo"):
        return "POR_ARMAR"
    return "SIN_DATOS"


def leer_excel(ruta_excel):
    """(entidades sin contraseñas, claves por entidad) a partir del Excel."""
    filas = _filas(ruta_excel)
    i = _cabecera(filas)
    _revisar_columnas(filas[i])
    secretos_de_campo = {f"{s}.{c}" for s, c in CAMPOS_SECRETOS}
    entidades, claves = [], []
    for fila in filas[i + 1 :]:
        nombre = _texto(fila[1] if len(fila) > 1 else "")
        if not nombre:
            continue
        entidad = {"nit": _texto(fila[0]), "nombre": nombre}
        local = {}
        for seccion, campos in COLUMNAS.items():
            entidad[seccion] = {}
            for campo, (col, _) in campos.items():
                valor = _texto(fila[col] if col < len(fila) else "")
                clave = f"{seccion}.{campo}"
                if clave in secretos_de_campo:
                    if valor:
                        local[clave] = valor
                    valor = ""
                elif campo != "usuario" and tiene_clave_escrita(valor):
                    local[clave] = valor
                    valor = sin_claves(valor)
                entidad[seccion][campo] = valor
        entidad["estado_radicacion"] = estado_de(entidad)
        entidades.append(entidad)
        claves.append(local)
    # NIT repetido (FAMISANAR PLATAFORMA y FAMISANAR FTP, 04-11-2026): la Suite
    # se queda con la primera por NIT, así que esas se emparejan por nombre.
    vistos = {}
    for e in entidades:
        if e["nit"]:
            vistos[e["nit"]] = vistos.get(e["nit"], 0) + 1
    salida_claves = []
    for e, local in zip(entidades, claves):
        if not local:
            continue
        nit = e["nit"] if e["nit"] and vistos.get(e["nit"]) == 1 else ""
        salida_claves.append({"nit": nit, "nombre": e["nombre"], **local})
    entidades.sort(key=lambda e: e["nombre"])
    return entidades, salida_claves


def _llave(entrada):
    nit = str(entrada.get("nit") or "").strip()
    return ("NIT", nit) if nit else ("NOMBRE", str(entrada.get("nombre") or "").strip().upper())


def unir_claves(anteriores, nuevas, nombres_del_excel):
    """Las claves del Excel reemplazan las de su entidad; las de entidades que
    ya no están en el Excel se conservan (no se borra lo que no se vio)."""
    nuevas_llaves = {_llave(e) for e in nuevas}
    del_excel = {n.strip().upper() for n in nombres_del_excel}
    conservadas = [
        e
        for e in anteriores
        if _llave(e) not in nuevas_llaves
        and str(e.get("nombre") or "").strip().upper() not in del_excel
    ]
    return conservadas + list(nuevas)


def escribir(ruta_excel, ruta_ficha, ruta_credenciales, solo_credenciales=False, fecha=None):
    entidades, claves = leer_excel(ruta_excel)
    anteriores = []
    if os.path.exists(ruta_credenciales):
        try:
            with open(ruta_credenciales, "r", encoding="utf-8") as f:
                anteriores = json.load(f).get("credenciales", [])
        except (ValueError, OSError):
            anteriores = []
        shutil.copy2(ruta_credenciales, ruta_credenciales + ".bak")
    todas = unir_claves(anteriores, claves, [e["nombre"] for e in entidades])
    with open(ruta_credenciales, "w", encoding="utf-8") as f:
        json.dump(
            {"_LEAME": CABECERA_LOCAL, "credenciales": todas}, f, ensure_ascii=False, indent=1
        )
    if not solo_credenciales:
        ficha = {
            "origen": ORIGEN,
            "actualizado": fecha or datetime.date.today().isoformat(),
            "entidades": entidades,
        }
        with open(ruta_ficha, "w", encoding="utf-8") as f:
            json.dump(ficha, f, ensure_ascii=False, indent=1)
            f.write("\n")
    return entidades, claves


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("excel", help="Ruta del Excel RADICAR FACTURAS ENTIDADES.xlsx")
    p.add_argument("--ficha", default=RUTA_FICHA, help="entidades.json que se escribe.")
    p.add_argument("--credenciales", default=RUTA_CREDENCIALES, help="Archivo local de claves.")
    p.add_argument(
        "--solo-credenciales",
        action="store_true",
        help="Solo el archivo local de claves (en el PC de cartera).",
    )
    p.add_argument("--fecha", default=None, help="Fecha AAAA-MM-DD de la ficha (def.: hoy).")
    a = p.parse_args(argv)
    if not os.path.exists(a.excel):
        print(f"[X] No existe el Excel: {a.excel}")
        return 1
    try:
        entidades, claves = escribir(a.excel, a.ficha, a.credenciales, a.solo_credenciales, a.fecha)
    except ExcelDistinto as e:
        print(f"[X] {e}")
        return 2
    estados = {}
    for e in entidades:
        estados[e["estado_radicacion"]] = estados.get(e["estado_radicacion"], 0) + 1
    print(f"[OK] {len(entidades)} entidades leídas de «{os.path.basename(a.excel)}».")
    print(f"     Por estado de radicación: {estados}")
    print(f"     Entidades con claves (van al archivo local): {len(claves)}")
    if a.solo_credenciales:
        print(f"     Solo se actualizó el archivo local: {a.credenciales}")
    else:
        print(f"     Ficha sin contraseñas: {a.ficha}")
        print(f"     Archivo local de claves: {a.credenciales}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
