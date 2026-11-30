"""unir_actas_conciliacion.py — Junta en UN solo Excel las actas de conciliación.

El caso real (03-11-2026): 130 actas bajadas del portal, cada una en su propia
carpeta (`RAD 1024 DE 2025`, `RAD 1098 DE 2024`…), todas con el mismo formato
de la Secretaría: varios renglones de encabezado (las bandas de colores, las
subbandas y la fila con los nombres de columna, que arranca en `CONSECUTIVO`) y
debajo una fila por factura. Revisarlas de a una no es trabajo: se necesita una
sola tabla con las 130.

QUÉ HACE
--------
- Recorre la carpeta raíz y sus subcarpetas y toma los Excel que encuentre.
- Copia el encabezado COMPLETO del primer acta tal cual viene —colores, celdas
  combinadas, anchos de columna y alto de los renglones— y le antepone tres
  columnas: `RADICADO`, `ARCHIVO` y `FILA_ORIGEN`, para que cualquier renglón
  del consolidado se pueda devolver al acta y a la fila de la que salió.
- Apila debajo las filas de datos de todas las actas, con los valores TAL CUAL
  vienen: los montos siguen siendo números y las fechas siguen siendo fechas,
  así que el resultado se puede sumar y filtrar de una.
- Deja una hoja `ORIGEN` que dice, por acta, cuántas filas aportó y entre qué
  renglones del consolidado quedaron.

NO suma, NO borra filas y NO cambia un solo valor. El consolidado es un espejo
de las 130 actas, no una interpretación de ellas.

LO QUE NO SE DEJA PASAR EN SILENCIO
-----------------------------------
- **Un acta con otras columnas no se apila.** Si los nombres de columna o la
  cantidad de columnas no son los del primer acta, apilarla correría los datos
  y dañaría los números: queda en la hoja `REVISAR` diciendo exactamente qué le
  difiere. Con `--forzar` se apila igual, bajo responsabilidad de quien lo pida.
- **Las fórmulas sin resultado guardado se cuentan y se avisan.** Si el acta
  trae una casilla con fórmula y Excel no dejó guardado su resultado, esa
  casilla sale vacía: no se inventa el número, se reporta cuántas y en qué
  archivos.
- **Las filas cuyo `CONSECUTIVO` no es un número** (un renglón de TOTAL, por
  ejemplo) se apilan igual —no se borra nada— pero se avisa cuántas hubo y en
  qué actas, para que el auditor decida si las quiere en la suma.

USO (PC de cartera, sesión normal, sin administrador)::

    cd C:\\motor-glosas\\repo
    py tools\\unir_actas_conciliacion.py "D:\\USUARIO CARTERA\\Documents\\ACTAS_130\\130 actas"
    py tools\\unir_actas_conciliacion.py "...\\130 actas" --simulacro   # solo revisar
    py tools\\unir_actas_conciliacion.py "...\\130 actas" --salida "D:\\...\\TODO.xlsx"

Sin `--salida`, el consolidado queda en la propia carpeta raíz como
`ACTAS_UNIDAS_<DDMMAAAA>.xlsx`. Guárdalo SIEMPRE fuera del repositorio.

Requiere openpyxl (el repo ya fija openpyxl==3.1.5).
"""

from __future__ import annotations

import argparse
import re
import sys
from copy import copy
from datetime import date
from pathlib import Path

#: La celda que marca dónde arranca la fila con los nombres de columna.
ANCLA = "CONSECUTIVO"

#: Columnas de rastreo que se anteponen al encabezado del acta.
COLUMNAS_RASTREO = ("RADICADO", "ARCHIVO", "FILA_ORIGEN")
DESPLAZAMIENTO = len(COLUMNAS_RASTREO)

#: Hasta qué renglón se busca el encabezado y la primera fila de datos.
MAX_FILAS_ENCABEZADO = 40

EXTENSIONES = (".xlsx", ".xlsm")


def _openpyxl():
    try:
        import openpyxl

        return openpyxl
    except ImportError:
        sys.stderr.write(
            "\nERROR: falta openpyxl (el componente que lee Excel).\n"
            "       Instálalo con:  py -m pip install openpyxl\n\n"
        )
        sys.exit(2)


def normalizar(valor) -> str:
    """Texto comparable: sin espacios de más, sin saltos de línea, en mayúsculas."""
    if valor is None:
        return ""
    return " ".join(str(valor).split()).upper()


def es_numero(valor) -> bool:
    """¿La celda del CONSECUTIVO trae un número (1, 2, 3…) y no un texto?"""
    if isinstance(valor, bool):
        return False
    if isinstance(valor, (int, float)):
        return True
    if isinstance(valor, str):
        return valor.strip().isdigit()
    return False


def ultima_columna_con_algo(filas: list[tuple]) -> int:
    """La última columna (base 1) que tiene algo en alguna de esas filas."""
    ultima = 0
    for fila in filas:
        for i in range(len(fila) - 1, ultima - 1, -1):
            if normalizar(fila[i]):
                ultima = max(ultima, i + 1)
                break
    return ultima


def fila_vacia(fila: tuple) -> bool:
    return not any(normalizar(v) for v in fila)


class ActaMalFormada(ValueError):
    """El archivo no tiene la forma de un acta (no se encontró CONSECUTIVO)."""


def localizar(filas: list[tuple]) -> tuple[int, int, int | None]:
    """Devuelve (fila_titulos, col_consecutivo, fila_primer_dato), base 1.

    `fila_primer_dato` es None cuando el acta no trae ninguna factura: es un
    caso válido (acta vacía) y se reporta, no se descarta en silencio.
    """
    titulos = columna = None
    for i, fila in enumerate(filas[:MAX_FILAS_ENCABEZADO]):
        for j, valor in enumerate(fila):
            if normalizar(valor) == ANCLA:
                titulos, columna = i + 1, j + 1
                break
        if titulos:
            break
    if titulos is None:
        raise ActaMalFormada(
            f"no se encontró la columna «{ANCLA}» en los primeros {MAX_FILAS_ENCABEZADO} renglones"
        )

    for i in range(titulos, min(len(filas), MAX_FILAS_ENCABEZADO)):
        fila = filas[i]
        if columna - 1 < len(fila) and es_numero(fila[columna - 1]):
            return titulos, columna, i + 1
    return titulos, columna, None


def firma(filas: list[tuple], titulos: int, primer_dato: int | None, n_cols: int) -> tuple:
    """Lo que tiene que coincidir para que las columnas queden alineadas.

    Son la fila de los nombres de columna y las subfilas que vengan debajo de
    ella (las de `OBJECION GENERAL / OBJECION ESPECIFICA`, por ejemplo). Las
    bandas de colores de más arriba no se comparan: son decoración y no mueven
    ninguna columna de su sitio.
    """
    fin = (primer_dato - 1) if primer_dato else titulos
    bloque = []
    for i in range(titulos - 1, fin):
        fila = filas[i] if i < len(filas) else ()
        bloque.append(tuple(normalizar(fila[j]) if j < len(fila) else "" for j in range(n_cols)))
    return tuple(bloque)


def diferencias(esperada: tuple, hallada: tuple) -> list[str]:
    """En español llano: qué le cambió a esta acta respecto del primer acta."""
    if len(esperada) != len(hallada):
        return [
            f"el encabezado tiene {len(hallada)} renglón(es) y el del primer acta tiene {len(esperada)}"
        ]
    avisos = []
    for n, (fila_e, fila_h) in enumerate(zip(esperada, hallada), start=1):
        for j, (e, h) in enumerate(zip(fila_e, fila_h), start=1):
            if e != h:
                avisos.append(
                    f"renglón {n}, columna {j}: dice «{h or '(vacía)'}» y debería decir «{e or '(vacía)'}»"
                )
                if len(avisos) >= 5:
                    return avisos + ["(y posiblemente más)"]
    return avisos


def leer_filas(openpyxl, ruta: Path, con_formulas: bool = False) -> list[tuple]:
    """Las filas de la hoja del acta. Con `con_formulas`, el texto de la fórmula."""
    wb = openpyxl.load_workbook(ruta, data_only=not con_formulas, read_only=True)
    try:
        for nombre in wb.sheetnames:
            ws = wb[nombre]
            filas = [tuple(f) for f in ws.iter_rows(values_only=True)]
            if any(normalizar(v) == ANCLA for fila in filas[:MAX_FILAS_ENCABEZADO] for v in fila):
                return filas
        # Ninguna hoja tiene el ancla: se devuelve la primera para que el
        # diagnóstico diga lo que realmente pasa.
        ws = wb[wb.sheetnames[0]]
        return [tuple(f) for f in ws.iter_rows(values_only=True)]
    finally:
        wb.close()


def contar_formulas_sin_valor(
    openpyxl, ruta: Path, desde: int, n_cols: int, valores: list[tuple]
) -> int:
    """Casillas con fórmula que el archivo guardó SIN su resultado.

    Son las que salen vacías en el consolidado. No se inventa el número: se
    cuenta y se avisa (regla del proyecto: no inventar).
    """
    try:
        formulas = leer_filas(openpyxl, ruta, con_formulas=True)
    except Exception:
        return 0
    sin_valor = 0
    for i in range(desde - 1, len(valores)):
        fila_v = valores[i]
        fila_f = formulas[i] if i < len(formulas) else ()
        for j in range(min(n_cols, len(fila_f))):
            f = fila_f[j]
            if isinstance(f, str) and f.startswith("="):
                if j >= len(fila_v) or fila_v[j] is None:
                    sin_valor += 1
    return sin_valor


def radicado_de(ruta: Path, raiz: Path) -> str:
    """El radicado es el nombre de la carpeta del acta; si está suelta, el archivo."""
    if ruta.parent == raiz:
        return ruta.stem
    return ruta.parent.name


#: `RAD 1098 DE 2024`, `RAD 4186 DE2025`: el número del radicado y su año.
_RADICADO = re.compile(r"(\d+)\D+(\d{4})\s*$")


def clave_orden(ruta: Path, raiz: Path) -> tuple:
    """Ordena las actas por AÑO y luego por NÚMERO de radicado.

    El orden alfabético a secas pone `RAD 1024 DE 2025` antes que
    `RAD 105 DE 2025`, que no es como se lee un paquete de actas. Así el
    consolidado queda en el mismo orden que el PDF de las actas —2024 antes
    que 2025 y, dentro de cada año, por número— y los dos se pueden revisar
    uno al lado del otro. Lo que no tenga forma de radicado va al final, por
    nombre.
    """
    nombre = radicado_de(ruta, raiz)
    m = _RADICADO.search(nombre)
    if m:
        return (0, int(m.group(2)), int(m.group(1)), nombre.lower(), ruta.name.lower())
    return (1, 0, 0, nombre.lower(), ruta.name.lower())


def listar_excels(raiz: Path) -> list[Path]:
    """Los Excel de la raíz y sus subcarpetas, sin los temporales de Excel."""
    encontrados = [
        p
        for p in raiz.rglob("*")
        if p.is_file() and p.suffix.lower() in EXTENSIONES and not p.name.startswith("~$")
    ]
    return sorted(encontrados, key=lambda p: clave_orden(p, raiz))


class Acta:
    """Un acta leída: su encabezado localizado y sus filas de datos."""

    def __init__(self, ruta: Path, raiz: Path, filas: list[tuple]):
        self.ruta = ruta
        self.radicado = radicado_de(ruta, raiz)
        self.filas = filas
        self.titulos, self.col_consecutivo, self.primer_dato = localizar(filas)
        cabecera = filas[: (self.primer_dato - 1) if self.primer_dato else self.titulos]
        self.datos: list[tuple[int, tuple]] = []
        if self.primer_dato:
            for i in range(self.primer_dato - 1, len(filas)):
                if not fila_vacia(filas[i]):
                    self.datos.append((i + 1, filas[i]))
        self.n_cols = max(
            ultima_columna_con_algo(cabecera),
            ultima_columna_con_algo([f for _, f in self.datos]),
        )

    def sin_numero(self) -> list[int]:
        """Filas cuyo CONSECUTIVO no es un número (TOTAL, notas al pie…)."""
        j = self.col_consecutivo - 1
        return [n for n, fila in self.datos if not (j < len(fila) and es_numero(fila[j]))]


def copiar_encabezado(openpyxl, plantilla: Path, hasta: int, n_cols: int, destino) -> None:
    """Pone en `destino` el encabezado del acta plantilla, corrido a la derecha.

    Se copia celda por celda con su letra, su color, su borde, su alineación y
    su formato de número; después las celdas combinadas, los anchos de columna
    y el alto de los renglones. Lo que ve el auditor es el mismo encabezado de
    siempre, con las tres columnas de rastreo delante.
    """
    from openpyxl.utils import column_index_from_string, get_column_letter

    wb = openpyxl.load_workbook(plantilla, data_only=True)
    try:
        hoja = None
        for nombre in wb.sheetnames:
            ws = wb[nombre]
            for fila in ws.iter_rows(min_row=1, max_row=min(ws.max_row, MAX_FILAS_ENCABEZADO)):
                if any(normalizar(c.value) == ANCLA for c in fila):
                    hoja = ws
                    break
            if hoja:
                break
        ws = hoja or wb[wb.sheetnames[0]]

        for fila in ws.iter_rows(min_row=1, max_row=hasta, min_col=1, max_col=n_cols):
            for celda in fila:
                nueva = destino.cell(celda.row, celda.column + DESPLAZAMIENTO, celda.value)
                if celda.has_style:
                    nueva.font = copy(celda.font)
                    nueva.fill = copy(celda.fill)
                    nueva.border = copy(celda.border)
                    nueva.alignment = copy(celda.alignment)
                    nueva.number_format = celda.number_format
                    nueva.protection = copy(celda.protection)

        for rango in ws.merged_cells.ranges:
            if rango.max_row <= hasta and rango.min_col <= n_cols:
                destino.merge_cells(
                    start_row=rango.min_row,
                    start_column=rango.min_col + DESPLAZAMIENTO,
                    end_row=rango.max_row,
                    end_column=min(rango.max_col, n_cols) + DESPLAZAMIENTO,
                )

        for letra, dim in ws.column_dimensions.items():
            try:
                indice = column_index_from_string(letra)
            except ValueError:
                continue  # adorno: una columna sin letra válida se salta: solo se pierde su ancho
            if indice <= n_cols and dim.width:
                destino.column_dimensions[
                    get_column_letter(indice + DESPLAZAMIENTO)
                ].width = dim.width

        for numero, dim in ws.row_dimensions.items():
            if numero <= hasta and dim.height:
                destino.row_dimensions[numero].height = dim.height
    finally:
        wb.close()


def _rotular_rastreo(hoja, fila_titulos: int, hasta: int) -> None:
    """Escribe RADICADO / ARCHIVO / FILA_ORIGEN con la pinta del encabezado."""
    modelo = hoja.cell(fila_titulos, DESPLAZAMIENTO + 1)
    for i, titulo in enumerate(COLUMNAS_RASTREO, start=1):
        celda = hoja.cell(fila_titulos, i, titulo)
        if modelo.has_style:
            celda.font = copy(modelo.font)
            celda.fill = copy(modelo.fill)
            celda.border = copy(modelo.border)
            celda.alignment = copy(modelo.alignment)
        if hasta > fila_titulos:
            hoja.merge_cells(start_row=fila_titulos, start_column=i, end_row=hasta, end_column=i)
    hoja.column_dimensions["A"].width = 20
    hoja.column_dimensions["B"].width = 34
    hoja.column_dimensions["C"].width = 13


def _hoja_origen(libro, aportes: list[tuple[str, str, int, int, int]]) -> None:
    from openpyxl.styles import Font

    hoja = libro.create_sheet("ORIGEN")
    hoja.append(["RADICADO", "ARCHIVO", "FILAS", "DESDE", "HASTA"])
    for celda in hoja[1]:
        celda.font = Font(bold=True)
    for fila in aportes:
        hoja.append(list(fila))
    hoja.column_dimensions["A"].width = 22
    hoja.column_dimensions["B"].width = 46
    hoja.freeze_panes = "A2"


def _hoja_revisar(libro, pendientes: list[tuple[str, str, str]]) -> None:
    from openpyxl.styles import Font

    hoja = libro.create_sheet("REVISAR")
    hoja.append(["RADICADO", "ARCHIVO", "QUÉ PASÓ"])
    for celda in hoja[1]:
        celda.font = Font(bold=True)
    for fila in pendientes:
        hoja.append(list(fila))
    hoja.column_dimensions["A"].width = 22
    hoja.column_dimensions["B"].width = 46
    hoja.column_dimensions["C"].width = 110
    hoja.freeze_panes = "A2"


def procesar(
    raiz: Path,
    salida: Path,
    simulacro: bool,
    forzar: bool,
    revisar_formulas: bool,
) -> int:
    openpyxl = _openpyxl()

    archivos = [p for p in listar_excels(raiz) if p.resolve() != salida.resolve()]
    print("=" * 70)
    print("  UNIR ACTAS DE CONCILIACIÓN — un solo Excel con todas")
    print("=" * 70)
    print(f"  Carpeta: {raiz}")
    print(f"  Actas encontradas: {len(archivos)}")
    print(f"  Modo: {'SIMULACRO (no escribe nada)' if simulacro else 'real'}")
    print("-" * 70)
    if not archivos:
        print("  No se encontró ningún Excel en esa carpeta ni en sus subcarpetas.")
        print("=" * 70)
        return 1

    actas: list[Acta] = []
    pendientes: list[tuple[str, str, str]] = []
    for ruta in archivos:
        try:
            acta = Acta(ruta, raiz, leer_filas(openpyxl, ruta))
        except ActaMalFormada as exc:
            pendientes.append((radicado_de(ruta, raiz), ruta.name, str(exc)))
            print(f"  ✗  {radicado_de(ruta, raiz)}: {exc}")
            continue
        except Exception as exc:  # archivo dañado o protegido: se reporta y se sigue
            pendientes.append(
                (radicado_de(ruta, raiz), ruta.name, f"no se pudo abrir ({type(exc).__name__})")
            )
            print(f"  ✗  {radicado_de(ruta, raiz)}: no se pudo abrir ({type(exc).__name__})")
            continue
        actas.append(acta)

    con_datos = [a for a in actas if a.datos]
    if not con_datos:
        print("-" * 70)
        print("  Ninguna de las actas tiene filas de datos: no hay nada que unir.")
        print("=" * 70)
        return 1

    plantilla = con_datos[0]
    n_cols = plantilla.n_cols
    fin_encabezado = plantilla.primer_dato - 1
    esperada = firma(plantilla.filas, plantilla.titulos, plantilla.primer_dato, n_cols)
    print(
        f"  Acta modelo: {plantilla.radicado} — {fin_encabezado} renglón(es) de encabezado, {n_cols} columnas."
    )
    print("-" * 70)

    aportes: list[tuple[str, str, int, int, int]] = []
    renglones: list[tuple[str, str, int, tuple]] = []
    formulas_vacias = 0
    actas_con_formulas: list[str] = []
    sin_numero_total = 0
    fila_destino = fin_encabezado

    for acta in actas:
        if not acta.datos:
            pendientes.append(
                (acta.radicado, acta.ruta.name, "el acta no trae ninguna fila de datos")
            )
            print(f"  ·  {acta.radicado}: sin filas de datos")
            continue

        propia = firma(acta.filas, acta.titulos, acta.primer_dato, n_cols)
        motivos = []
        if acta.n_cols != n_cols:
            motivos.append(f"tiene {acta.n_cols} columnas y el acta modelo tiene {n_cols}")
        motivos += diferencias(esperada, propia)
        if motivos and not forzar:
            texto = "; ".join(motivos)
            pendientes.append((acta.radicado, acta.ruta.name, f"NO se apiló — {texto}"))
            print(f"  ✗  {acta.radicado}: NO se apila — {motivos[0]}")
            continue
        if motivos and forzar:
            pendientes.append(
                (
                    acta.radicado,
                    acta.ruta.name,
                    f"se apiló con --forzar pese a: {'; '.join(motivos)}",
                )
            )
            print(f"  !  {acta.radicado}: se apila con --forzar pese a {motivos[0]}")

        desde = fila_destino + 1
        for numero, fila in acta.datos:
            valores = tuple(fila[j] if j < len(fila) else None for j in range(n_cols))
            renglones.append((acta.radicado, acta.ruta.name, numero, valores))
            fila_destino += 1
        aportes.append((acta.radicado, acta.ruta.name, len(acta.datos), desde, fila_destino))

        raras = acta.sin_numero()
        if raras:
            sin_numero_total += len(raras)
            pendientes.append(
                (
                    acta.radicado,
                    acta.ruta.name,
                    f"{len(raras)} fila(s) sin número de consecutivo (renglón {', '.join(map(str, raras[:8]))}"
                    f"{'…' if len(raras) > 8 else ''}) — se apilaron igual; revise si deben sumar",
                )
            )

        if revisar_formulas:
            vacias = contar_formulas_sin_valor(
                openpyxl, acta.ruta, acta.primer_dato, n_cols, acta.filas
            )
            if vacias:
                formulas_vacias += vacias
                actas_con_formulas.append(acta.radicado)
                pendientes.append(
                    (
                        acta.radicado,
                        acta.ruta.name,
                        f"{vacias} casilla(s) con fórmula que el archivo guardó SIN resultado: "
                        "salen vacías en el consolidado (ábrala en Excel y guárdela para que queden)",
                    )
                )

        print(f"  ✓  {acta.radicado}: {len(acta.datos)} fila(s)")

    print("-" * 70)
    print(f"  Resumen: {len(aportes)} acta(s) apiladas, {len(renglones)} fila(s) en total.")
    if sin_numero_total:
        print(
            f"           {sin_numero_total} fila(s) sin número de consecutivo (ver hoja REVISAR)."
        )
    if formulas_vacias:
        print(f"           {formulas_vacias} casilla(s) con fórmula sin resultado guardado, en")
        print(
            f"           {len(actas_con_formulas)} acta(s): salen VACÍAS. No se inventa el número."
        )
    if pendientes:
        print(f"           {len(pendientes)} aviso(s) en la hoja REVISAR.")

    if simulacro:
        print("           SIMULACRO: no se escribió ningún archivo.")
        print("=" * 70)
        return 0

    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.title = "ACTAS"
    copiar_encabezado(openpyxl, plantilla.ruta, fin_encabezado, n_cols, hoja)
    _rotular_rastreo(hoja, plantilla.titulos, fin_encabezado)

    fila = fin_encabezado
    for radicado, archivo, numero, valores in renglones:
        fila += 1
        hoja.cell(fila, 1, radicado)
        hoja.cell(fila, 2, archivo)
        hoja.cell(fila, 3, numero)
        for j, valor in enumerate(valores, start=DESPLAZAMIENTO + 1):
            if valor is not None:
                hoja.cell(fila, j, valor)
    hoja.freeze_panes = hoja.cell(fin_encabezado + 1, DESPLAZAMIENTO + 1)

    _hoja_origen(libro, aportes)
    if pendientes:
        _hoja_revisar(libro, pendientes)

    tmp = salida.with_suffix(salida.suffix + ".tmp")
    libro.save(tmp)
    tmp.replace(salida)
    print(f"           Listo: {salida}")
    print("=" * 70)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Junta en un solo Excel las actas de conciliación de una carpeta.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("raiz", help="Carpeta con las actas (se recorren sus subcarpetas).")
    parser.add_argument(
        "--salida",
        default=None,
        help="Archivo de salida. Por defecto, ACTAS_UNIDAS_<DDMMAAAA>.xlsx en la carpeta raíz.",
    )
    parser.add_argument(
        "--simulacro",
        "--dry-run",
        action="store_true",
        help="Solo revisar y reportar: no escribe ningún archivo.",
    )
    parser.add_argument(
        "--forzar",
        action="store_true",
        help="Apilar también las actas cuyo encabezado no coincide con el del acta modelo. "
        "OJO: si las columnas no son las mismas, los datos quedan corridos.",
    )
    parser.add_argument(
        "--sin-revisar-formulas",
        action="store_true",
        help="No revisar si hay fórmulas guardadas sin resultado (es la revisión que hace "
        "que cada acta se lea dos veces; quitarla acelera la corrida).",
    )
    args = parser.parse_args(argv)

    raiz = Path(args.raiz).expanduser().resolve()
    if not raiz.is_dir():
        sys.stderr.write(f"ERROR: no existe la carpeta: {raiz}\n")
        return 2

    if args.salida:
        salida = Path(args.salida).expanduser().resolve()
        salida.parent.mkdir(parents=True, exist_ok=True)
    else:
        salida = raiz / f"ACTAS_UNIDAS_{date.today().strftime('%d%m%Y')}.xlsx"

    return procesar(
        raiz=raiz,
        salida=salida,
        simulacro=args.simulacro,
        forzar=args.forzar,
        revisar_formulas=not args.sin_revisar_formulas,
    )


if __name__ == "__main__":
    raise SystemExit(main())
