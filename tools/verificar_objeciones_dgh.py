"""verificar_objeciones_dgh.py — Revisa un OBJECIONES terminado antes de subirlo a DGH.

QUÉ ES
  El archivo de OBJECIONES (recepción) se sube a Dinámica Gerencial (DGH) y el
  cargue es todo o nada: un solo renglón malo tumba el lote entero. Este bot
  revisa el archivo TERMINADO, el que quedó en disco, renglón por renglón,
  contra las reglas fijas del área (CLAUDE.md, «Reglas fijas del archivo de
  OBJECIONES para DGH») y contra la base DGH de SERVICIOS FACTURADOS.

  El consolidado de COOSALUD (`consolidar_coosalud.py`) lo corre solo al final
  de cada lote cuando se le da la base DGH, y dice VERDE o ROJO en pantalla.
  También se corre a mano sobre cualquier OBJECIONES de 16 columnas. Nació el
  09-10-2026: la entrega de ese día se revisó con un guion suelto que no quedó
  en el repositorio, y la siguiente sesión habría tenido que rehacerlo.

QUÉ REVISA (cada punto que falla es un ERROR: el archivo NO se sube)
  - Formato: las 16 columnas del modelo de DGH, en orden, con el tipo de dato
    (texto, fecha, número) y el formato de celda de cada una. Con --modelo,
    además, igual al archivo modelo que mandó el auditor.
  - CDCONSEC: texto, 1..N seguido, un solo consecutivo por factura y cada
    factura en un solo bloque.
  - CRNCXC = HUS + 10 dígitos · CDFECDOC = CROFECOBJ · CROCLAOBJ = 0 ·
    GENUSUARIO4 = '999' · CROVALOBJ número mayor que cero.
  - Regla 1: CTNCENCOS vacía.
  - Regla 2: CROTIPOBJ uno solo por factura y de acuerdo con su CRNCONOBJ
    (0 = ninguno CL · 1 = todos CL · 2 = mezcla).
  - Regla 3: SLNSERPRO lleno y existente en la base DGH de ESA factura. No
    cuentan como existentes los que DGH no acepta: el código que en la base
    trae espacio duro (carácter 160; así cayó el LOTE 01 del 09-10-2026 con el
    37915AV) y los que DGH ya contestó que la cuenta no tiene (--rechazados).
  - Regla 4: CRNCONOBJ limpio (dos letras y cuatro números: TA0801).
  - Con --rechazados: ninguna factura a la que DGH ya contestó «no se
    encontraron servicios seleccionables». Esas no entran por archivo: se
    digitan a mano en DGH (DGH-14). Así cayeron dos veces las mismas 9
    facturas viejas de COOSALUD (22-09 y ERRORES_3).
  - Topes de DGH: por (factura, código del servicio, código de glosa), lo
    objetado no pasa de la suma de Vr_SERVICIO; por factura, no pasa del
    SALDO_FACT. Y lo de todos los códigos de glosa de un servicio, sumado,
    tampoco: DGH devolvió el lote FAMISANAR del 20-NOV con «El TOTAL de
    conceptos objetados al servicio 031102H (9.488.680,00) es mayor que el
    valor del servicio (5.364.200,00)» (25-11-2026). El 23-11 se había dicho
    que dos glosas de códigos distintos cabían, cada una por su lado, y no es
    así.
  - Con varios archivos (un lote por archivo): ninguna factura en dos
    archivos (DGH rechaza la segunda vez que llega).
  AVISOS (no impiden subir, pero hay que mirarlos):
  - SLNSERPRO que en la base DGH viene con un espacio común en el borde.
  - CRDOBSERV de más de 4.000 caracteres (no está comprobado cuánto acepta DGH).

LO QUE NO REVISA (y por qué)
  - Regla 5 (el 100 % de los renglones) y regla 6 (el orden del cruce):
    necesitan el detalle del portal. Las cuadra el consolidado, con las hojas
    NO_INCLUIDOS, VALOR_AJUSTADO, COMPLETADOS y REUBICADOS del REVISAR.
  - El copago: la base DGH no lo trae.

USO (consola normal, sin permisos de administrador)
    py tools\\verificar_objeciones_dgh.py "OBJECIONES LOTE 01.xlsx" "OBJECIONES LOTE 02.xlsx" ^
        --base "D:\\...\\BASE_DGH_COOSALUD_09OCT.xlsx" ^
        --modelo "D:\\...\\OBJECIONES.xlsx" ^
        --rechazados "D:\\...\\ERRORES_LOTE_1.xlsx"

    También acepta una carpeta: revisa todos los OBJECIONES*.xlsx que tenga
    adentro. Sin --base revisa todo menos la regla 3 y los topes. Termina
    diciendo VERDE (0 errores) o ROJO, y devuelve 0 o 1.

DEPENDENCIAS: py -m pip install openpyxl
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))

try:
    import openpyxl
except ImportError:  # pragma: no cover
    print("Falta openpyxl. Instalar con:  py -m pip install openpyxl")
    sys.exit(1)

# El formato de las 16 columnas y los lectores de la base y de los pesos son los
# del consolidado (una sola definición); la revisión de las reglas es propia.
from _cruce_dgh import con_codigo_slnserpro  # noqa: E402
from consolidar_coosalud import (  # noqa: E402
    COLS_OBJECIONES,
    ESPACIO_DURO,
    NO_ACEPTADO_ESPACIO_DURO,
    NO_ACEPTADO_RECHAZO,
    _iterar_base,
    a_numero,
    leer_rechazados_dgh,
)

COLUMNAS = [c for c, _ in COLS_OBJECIONES]
FORMATOS = dict(COLS_OBJECIONES)
_NADA = type(None)
# Tipo de dato de cada columna, como en el modelo OBJECIONES.xlsx de DGH.
TIPOS: dict[str, tuple[type, ...]] = {
    "CDCONSEC": (str,),
    "CDFECDOC": (datetime,),
    "CRNCXC": (str,),
    "CROFECOBJ": (datetime,),
    "CROREFERE": (_NADA,),
    "CROOBSERV": (_NADA,),
    "CROCLAOBJ": (int,),
    "CRNCLAOBJ": (_NADA,),
    "GENUSUARIO4": (str,),
    "CRNCONOBJ": (str,),
    "SLNSERPRO": (str,),
    "IDRIPS": (_NADA,),
    "CTNCENCOS": (_NADA,),
    "CROVALOBJ": (int, float),
    "CRDOBSERV": (str, _NADA),
    "CROTIPOBJ": (int,),
}
RE_CRNCXC = re.compile(r"HUS\d{10}")
RE_CONCEPTO = re.compile(r"[A-Z]{2}\d{4}")
MAX_OBSERVACION = 4000


def clave_factura(v: object) -> str:
    """HUS0000347771 / HUS347771 / 347771 -> HUS347771 (la clave del consolidado)."""
    txt = str(v or "").strip().upper()
    m = re.search(r"HUS0*(\d+)", txt)
    if m:
        return f"HUS{int(m.group(1))}"
    return f"HUS{int(txt)}" if txt.isdigit() else txt


def _codigo_limpio(v: object) -> str:
    txt = str(v).strip().upper() if v is not None else ""
    if re.fullmatch(r"\d+\.0", txt):
        txt = txt[:-2]
    return txt


@dataclass
class IndiceBase:
    """Lo que hace falta saber de la base DGH para revisar un OBJECIONES."""

    codigos: dict[str, set[str]]  # factura -> códigos DGH (limpios)
    valor: dict[tuple[str, str], float]  # (factura, código) -> suma de Vr_SERVICIO
    saldo: dict[str, float]  # factura -> SALDO_FACT
    raros: dict[tuple[str, str], str] = field(default_factory=dict)  # código con espacios
    # (factura, código) que DGH no acepta, con el porqué: espacio duro en la
    # base o rechazado por DGH en un cargue anterior.
    no_aceptados: dict[tuple[str, str], str] = field(default_factory=dict)


def indice_desde_cruces(cruces: dict) -> IndiceBase:
    """El índice, armado con lo que el consolidado ya leyó de la base (sin
    volver a leer un archivo que puede pesar 80 MB)."""
    return IndiceBase(
        codigos={f: set(lineas) for f, lineas in (cruces.get("lineas") or {}).items()},
        valor=dict(cruces.get("valor") or {}),
        saldo=dict(cruces.get("saldo") or {}),
        raros=dict(cruces.get("raros") or {}),
        no_aceptados=dict(cruces.get("no_aceptados") or {}),
    )


def indice_desde_base(path: Path, rechazados: set[tuple[str, str]] | None = None) -> IndiceBase:
    """El índice, leyendo la base DGH por su cuenta (para correrlo a mano).

    El código de cada renglón es SLNSERPRO_SERVICIO o, si viene vacío (los
    medicamentos), CODIGO_MEDICAMENTO: el mismo que va en el OBJECIONES.
    Igual que el consolidado (`cargar_base_dgh`), no cuenta como existente el
    renglón cuyo código trae espacio duro ni el (factura, código) que DGH ya
    rechazó (`rechazados`, con la factura como la da `clave_factura`).
    """
    rechazados = rechazados or set()
    con_espacio_duro: set[tuple[str, str]] = set()
    it = _iterar_base(Path(path))
    enc = con_codigo_slnserpro([str(h or "").strip().upper() for h in next(it, [])])
    pos = {h: i for i, h in enumerate(enc)}
    faltan = [c for c in ("FACTURA", "SLNSERPRO_SERVICIO", "VR_SERVICIO") if c not in pos]
    if faltan:
        raise ValueError(f"'{Path(path).name}' no parece la base DGH: le falta {', '.join(faltan)}")

    def celda(row: list, nombre: str) -> object:
        i = pos.get(nombre)
        return row[i] if i is not None and i < len(row) else None

    ind = IndiceBase(codigos=defaultdict(set), valor=defaultdict(float), saldo={})
    for row in it:
        if not row or all(c is None or str(c).strip() == "" for c in row):
            continue
        fact = clave_factura(celda(row, "FACTURA"))
        crudo = celda(row, "SLNSERPRO_SERVICIO")
        if not _codigo_limpio(crudo):
            crudo = celda(row, "CODIGO_MEDICAMENTO")
        cod = _codigo_limpio(crudo)
        if cod and (fact, cod) in rechazados:
            ind.no_aceptados.setdefault((fact, cod), NO_ACEPTADO_RECHAZO)
        elif cod and isinstance(crudo, str) and ESPACIO_DURO in crudo:
            con_espacio_duro.add((fact, cod))
        elif cod:
            ind.codigos[fact].add(cod)
            ind.valor[(fact, cod)] += a_numero(celda(row, "VR_SERVICIO")) or 0.0
            if isinstance(crudo, str) and crudo != crudo.strip():
                ind.raros.setdefault((fact, cod), repr(crudo))
        s = a_numero(celda(row, "SALDO_FACT"))
        if s is not None:
            ind.saldo[fact] = s
    for fact, cod in con_espacio_duro:
        if cod not in ind.codigos.get(fact, ()):
            ind.no_aceptados.setdefault((fact, cod), NO_ACEPTADO_ESPACIO_DURO)
    return ind


@dataclass
class Resultado:
    archivo: Path
    filas: int = 0
    facturas: int = 0
    valor: float = 0.0
    con_base: bool = False
    errores: Counter = field(default_factory=Counter)
    ejemplos: dict[str, str] = field(default_factory=dict)
    facturas_crncxc: list[str] = field(default_factory=list)  # en el orden del archivo
    avisos: Counter = field(default_factory=Counter)
    ejemplos_avisos: dict[str, str] = field(default_factory=dict)

    def error(self, tipo: str, ejemplo: object) -> None:
        self.errores[tipo] += 1
        self.ejemplos.setdefault(tipo, str(ejemplo))

    def aviso(self, tipo: str, ejemplo: object) -> None:
        self.avisos[tipo] += 1
        self.ejemplos_avisos.setdefault(tipo, str(ejemplo))

    @property
    def verde(self) -> bool:
        return not self.errores

    def veredicto(self) -> str:
        alcance = (
            "formato, consecutivo, reglas 1 a 4 y topes de DGH"
            if self.con_base
            else "formato, consecutivo y reglas 1, 2 y 4; sin base DGH no se revisó "
            "la regla 3 ni los topes"
        )
        if self.verde:
            return f"VERIFICADO {self.archivo.name}: VERDE, 0 errores ({alcance})."
        return (
            f"VERIFICADO {self.archivo.name}: ROJO, {sum(self.errores.values())} "
            f"error(es). NO LO SUBA a DGH ({alcance})."
        )

    def lineas(self) -> list[str]:
        out = [
            self.veredicto(),
            f"  {self.filas} renglones · {self.facturas} facturas · "
            f"${self.valor:,.0f} objetados".replace(",", "."),
        ]
        for tipo, n in self.errores.most_common():
            out.append(f"  ERROR {tipo}: {n} (ej.: {self.ejemplos[tipo]})")
        for tipo, n in self.avisos.most_common():
            out.append(f"  AVISO {tipo}: {n} (ej.: {self.ejemplos_avisos[tipo]})")
        return out


def _leer(path: Path) -> tuple[list, list[list[tuple[object, str]]]]:
    """(encabezados, filas) con (valor, formato) de cada celda."""
    wb = openpyxl.load_workbook(path, read_only=True)
    try:
        ws = wb.worksheets[0]
        filas = []
        enc: list = []
        for i, row in enumerate(ws.iter_rows()):
            celdas = [(c.value, getattr(c, "number_format", "General")) for c in row]
            if i == 0:
                enc = [v for v, _f in celdas]
                continue
            if all(v is None or str(v).strip() == "" for v, _f in celdas):
                continue
            celdas += [(None, "General")] * (len(COLUMNAS) - len(celdas))
            filas.append(celdas)
        return enc, filas
    finally:
        wb.close()


def _espec_del_modelo(modelo: Path) -> tuple[list, dict[str, tuple[type, ...]], dict[str, str]]:
    """Encabezados, tipos y formatos del primer renglón del modelo del auditor."""
    enc, filas = _leer(modelo)
    if not filas:
        raise ValueError(f"el modelo '{modelo.name}' no tiene renglones de ejemplo")
    tipos: dict[str, tuple[type, ...]] = {}
    formatos: dict[str, str] = {}
    for nombre, (v, fmt) in zip(enc, filas[0]):
        t = type(v)
        tipos[nombre] = (int, float) if t in (int, float) else (t,)
        formatos[nombre] = fmt
    return enc, tipos, formatos


def _es_tipo(v: object, tipos: tuple[type, ...]) -> bool:
    if isinstance(v, bool):
        return False
    return isinstance(v, tipos)


def verificar(
    path: Path,
    indice: IndiceBase | None = None,
    modelo: Path | None = None,
    a_mano: set[str] | None = None,
) -> Resultado:
    """Revisa un OBJECIONES terminado. Ver el encabezado del módulo.

    `a_mano`: facturas (con la clave de `clave_factura`) a las que DGH ya
    contestó «no se encontraron servicios seleccionables».
    """
    path = Path(path)
    a_mano = a_mano or set()
    res = Resultado(archivo=path, con_base=indice is not None)
    enc, filas = _leer(path)
    columnas, tipos, formatos = COLUMNAS, TIPOS, FORMATOS
    if modelo is not None:
        columnas, tipos, formatos = _espec_del_modelo(Path(modelo))
        if list(columnas) != COLUMNAS:
            res.error("el modelo no tiene las 16 columnas de DGH", columnas)
            return res
    if [str(h or "").strip() for h in enc] != list(columnas):
        res.error("encabezados distintos a las 16 columnas del modelo", enc)
        return res
    res.filas = len(filas)
    if not filas:
        res.error("archivo sin renglones", path.name)
        return res

    pos = {c: i for i, c in enumerate(columnas)}
    consecutivo_de: dict[str, str] = {}
    secuencia: list[str] = []
    anterior = None
    cl_de: dict[str, set[bool]] = defaultdict(set)
    tipo_de: dict[str, set[object]] = defaultdict(set)
    usado: dict[tuple[str, str, str], float] = defaultdict(float)
    usado_fac: dict[str, float] = defaultdict(float)
    for n, celdas in enumerate(filas, start=2):
        d = {c: celdas[pos[c]][0] for c in columnas}
        donde = f"fila {n}"
        for c in columnas:
            v, fmt = celdas[pos[c]]
            if not _es_tipo(v, tipos[c]):
                res.error(f"{c}: tipo de dato distinto al modelo", f"{donde}: {v!r}")
            if v is not None and fmt != formatos[c]:
                res.error(f"{c}: formato de celda distinto al modelo", f"{donde}: {fmt!r}")
        crncxc = str(d["CRNCXC"] or "")
        fact = clave_factura(crncxc)
        if not RE_CRNCXC.fullmatch(crncxc):
            res.error("CRNCXC no es HUS + 10 dígitos", f"{donde}: {crncxc!r}")
        if fact in a_mano:
            res.error(
                "factura que DGH no deja objetar por archivo («no se encontraron servicios "
                "seleccionables»): va a mano (DGH-14)",
                f"{donde}: {crncxc}",
            )
        conse = str(d["CDCONSEC"] or "")
        if crncxc != anterior:
            secuencia.append(conse)
            anterior = crncxc
        if consecutivo_de.setdefault(crncxc, conse) != conse:
            res.error("una factura con dos CDCONSEC", f"{donde}: {crncxc}")
        if d["CDFECDOC"] != d["CROFECOBJ"]:
            res.error("CDFECDOC distinto de CROFECOBJ", donde)
        if d["CROCLAOBJ"] != 0:
            res.error("CROCLAOBJ distinto de 0", f"{donde}: {d['CROCLAOBJ']!r}")
        if d["GENUSUARIO4"] != "999":
            res.error("GENUSUARIO4 distinto de '999'", f"{donde}: {d['GENUSUARIO4']!r}")
        if d["CTNCENCOS"] not in (None, ""):
            res.error("regla 1: CTNCENCOS con dato", f"{donde}: {d['CTNCENCOS']!r}")
        concepto = str(d["CRNCONOBJ"] or "")
        if not RE_CONCEPTO.fullmatch(concepto):
            res.error("regla 4: CRNCONOBJ no está limpio", f"{donde}: {concepto!r}")
        cl_de[crncxc].add(concepto[:2].upper() == "CL")
        tipo_de[crncxc].add(d["CROTIPOBJ"])
        valor = d["CROVALOBJ"]
        num = float(valor) if _es_tipo(valor, (int, float)) else None
        if num is None or num <= 0:
            res.error("CROVALOBJ vacío, cero o negativo", f"{donde}: {valor!r}")
            num = 0.0
        res.valor += num
        obs = d["CRDOBSERV"]
        if isinstance(obs, str) and len(obs) > MAX_OBSERVACION:
            res.aviso(
                f"CRDOBSERV de más de {MAX_OBSERVACION} caracteres (límite de DGH sin comprobar)",
                f"{donde}: {crncxc}, {len(obs)} caracteres",
            )
        slnserpro = d["SLNSERPRO"]
        cod = _codigo_limpio(slnserpro)
        if not cod:
            res.error("regla 3: SLNSERPRO vacío", f"{donde}: {crncxc}")
            continue
        if indice is None:
            continue
        if (fact, cod) in indice.no_aceptados and cod not in indice.codigos.get(fact, ()):
            res.error(
                "regla 3: SLNSERPRO que DGH no acepta en esa factura",
                f"{donde}: {crncxc} {slnserpro!r} ({indice.no_aceptados[(fact, cod)]})",
            )
        elif fact not in indice.codigos:
            res.error("regla 3: la factura no está en la base DGH", f"{donde}: {crncxc}")
        elif cod not in indice.codigos[fact]:
            res.error(
                "regla 3: SLNSERPRO no existe en la base DGH de esa factura",
                f"{donde}: {crncxc} {slnserpro!r}",
            )
        elif (fact, cod) in indice.raros:
            res.aviso(
                "SLNSERPRO que en la base DGH trae un espacio en el borde (mirar en DGH)",
                f"{donde}: {crncxc} escrito {slnserpro!r}, en la base {indice.raros[(fact, cod)]}",
            )
        usado[(fact, cod, concepto)] += num
        usado_fac[fact] += num

    res.facturas = len(consecutivo_de)
    res.facturas_crncxc = list(consecutivo_de)
    for crncxc, flags in cl_de.items():
        tipos_fac = tipo_de[crncxc]
        esperado = 1 if flags == {True} else 0 if flags == {False} else 2
        if len(tipos_fac) != 1:
            res.error("regla 2: CROTIPOBJ distinto dentro de la factura", crncxc)
        elif next(iter(tipos_fac)) != esperado:
            res.error(
                "regla 2: CROTIPOBJ no corresponde a sus CRNCONOBJ",
                f"{crncxc}: {next(iter(tipos_fac))!r} y debía ser {esperado}",
            )
    if secuencia != [str(i) for i in range(1, len(secuencia) + 1)]:
        malos = [s for i, s in enumerate(secuencia, start=1) if s != str(i)]
        res.error("CDCONSEC no va 1..N seguido, un bloque por factura", malos[:5])
    if indice is not None:
        por_servicio: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
        for (fact, cod, concepto), v in usado.items():
            tope = indice.valor.get((fact, cod))
            por_servicio[(fact, cod)][concepto] = v
            if tope is not None and v > tope + 0.5:
                res.error(
                    "valor objetado mayor al valor del servicio en DGH",
                    f"{fact} {cod} {concepto}: {v:,.0f} > {tope:,.0f}",
                )
        # El total de los códigos, solo si cada uno cabe solo (si no, ya lo
        # dice el error de arriba).
        for (fact, cod), conceptos in por_servicio.items():
            tope = indice.valor.get((fact, cod))
            total = sum(conceptos.values())
            if (
                tope is not None
                and len(conceptos) > 1
                and total > tope + 0.5
                and all(v <= tope + 0.5 for v in conceptos.values())
            ):
                res.error(
                    "el TOTAL de los códigos de glosa de un servicio pasa su valor en DGH",
                    f"{fact} {cod} ({' + '.join(sorted(conceptos))}): {total:,.0f} > {tope:,.0f}",
                )
        for fact, v in usado_fac.items():
            tope = indice.saldo.get(fact)
            if tope is not None and v > tope + 0.5:
                res.error(
                    "valor objetado mayor al saldo de la factura en DGH",
                    f"{fact}: {v:,.0f} > {tope:,.0f}",
                )
    return res


def verificar_varios(
    rutas: list[Path],
    indice: IndiceBase | None = None,
    modelo: Path | None = None,
    a_mano: set[str] | None = None,
) -> list[Resultado]:
    """Revisa varios OBJECIONES (un lote por archivo) y, además, que ninguna
    factura esté en dos de ellos."""
    resultados = []
    primero_en: dict[str, str] = {}
    for ruta in rutas:
        res = verificar(ruta, indice, modelo, a_mano)
        for crncxc in res.facturas_crncxc:
            previo = primero_en.setdefault(clave_factura(crncxc), Path(ruta).name)
            if previo != Path(ruta).name:
                res.error("factura que ya va en otro OBJECIONES", f"{crncxc} (en {previo})")
        resultados.append(res)
    return resultados


def _archivos(entradas: list[str]) -> list[Path]:
    rutas: list[Path] = []
    for e in entradas:
        p = Path(e)
        if p.is_dir():
            rutas += sorted(x for x in p.rglob("OBJECIONES*.xlsx") if not x.name.startswith("~$"))
        else:
            rutas.append(p)
    return rutas


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Revisa OBJECIONES terminados contra las reglas fijas de DGH y la base DGH."
    )
    ap.add_argument("archivos", nargs="+", help="OBJECIONES .xlsx o carpetas que los tengan.")
    ap.add_argument("--base", default=None, help="Base DGH de SERVICIOS FACTURADOS (xlsx/csv).")
    ap.add_argument("--modelo", default=None, help="OBJECIONES.xlsx modelo del auditor.")
    ap.add_argument(
        "--rechazados",
        action="append",
        default=None,
        metavar="ERRORES.xlsx",
        help="Archivo de errores que devolvió DGH (repetible): sus «no tiene asociado el "
        "servicio» cuentan como error de la regla 3, y sus facturas «no se encontraron "
        "servicios seleccionables» no pueden ir en el archivo (van a mano, DGH-14).",
    )
    args = ap.parse_args(argv)

    rutas = _archivos(args.archivos)
    faltan = [str(r) for r in rutas if not r.is_file()]
    if not rutas and all(Path(e).is_dir() for e in args.archivos):
        # La carpeta existe pero no tiene OBJECIONES: el consolidado no lo
        # escribe cuando todo el lote va a mano (--sacar-no-seleccionables).
        print(
            f"En {', '.join(args.archivos)} no hay ningún OBJECIONES para subir. Si el lote "
            "fue todo a mano, mire la hoja A_MANO_EN_DGH del REVISAR."
        )
        return 1
    if not rutas or faltan:
        print(f"ERROR: no encontré los archivos: {', '.join(faltan) or args.archivos}")
        return 1
    rechazados: set[tuple[str, str]] = set()
    a_mano: set[str] = set()
    for r_err in args.rechazados or []:
        try:
            a_mano_este: set[str] = set()
            otros: list[str] = []
            rechazados |= {
                (clave_factura(f), _codigo_limpio(c))
                for f, c in leer_rechazados_dgh(
                    [Path(r_err.strip().strip('"'))], otros, a_mano_este
                )
            }
            a_mano |= {clave_factura(f) for f in a_mano_este}
            if otros:
                # No cambian el veredicto, pero no se callan (revisión del 19-10).
                print(
                    f"AVISO: {Path(r_err).name} trae {len(otros)} error(es) de DGH de otro tipo "
                    f"que este verificador no revisa. Ejemplo: {otros[0][:200]}"
                )
        except (OSError, ValueError) as exc:
            print(f"ERROR: no pude leer el archivo de errores de DGH {r_err}: {exc}")
            return 1
    if rechazados and not args.base:
        print("ERROR: --rechazados necesita --base (la base DGH de esas facturas).")
        return 1
    indice = None
    if args.base:
        print(f"Leyendo la base DGH: {args.base} (puede tardar si pesa mucho)...")
        indice = indice_desde_base(Path(args.base), rechazados)
    resultados = verificar_varios(rutas, indice, Path(args.modelo) if args.modelo else None, a_mano)
    for res in resultados:
        print()
        for linea in res.lineas():
            print(linea)
    total = sum(sum(r.errores.values()) for r in resultados)
    print()
    if total:
        print(f"ROJO: {total} error(es) en {len(resultados)} archivo(s). No se sube.")
        return 1
    print(f"VERDE: 0 errores en {len(resultados)} archivo(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
