# -*- coding: utf-8 -*-
"""carpeta_gi_gr.py - Arma la carpeta de un GI o un GR y la deja en su ruta de Z:.

Pasos 7 y 9 del recorrido que pidio Yesid el 13-11-2026: «alistamos la carpeta
GI que contenga y la dejamos en la ruta correspondiente» y «se arma la carpeta
de GR y se deja en su respectiva ruta». Las reglas son las de OT-10 en
docs/DECISIONES_DEL_AUDITOR.md.

Que hace, en este orden:
  1. ARMA la carpeta en Documentos\\<consecutivo>\\ (en el PC de cartera,
     D:\\USUARIO CARTERA\\Documents; en otro PC, los Documentos de quien lo corre;
     o donde diga --carpeta-local):
       SOPORTES\\HUS<numero>.pdf  el tramite de objecion del DGH de cada factura,
                                  con el nombre corto (OT-10)
       el oficio del GI o del GR   el Word y el PDF que se le den con --oficio
       <consecutivo>_SOPORTES.pdf  los tramites de SOPORTES en un solo PDF, con el
                                   formato del GI-33-5738-2026: caratula y, al pie
                                   de cada hoja, el GI y la factura (G-53, 23-11-2026)
       ARMADO <consecutivo>.txt    que entro, de donde salio y que falta
     Busca los tramites en Descargas y en Documentos (o donde diga --buscar-en):
     un PDF cuyo nombre trae la factura (HUS0000554729.pdf, HUS554729.pdf...).
     Si una factura tiene dos PDF distintos, toma el de la carpeta que trae mas
     de las facturas pedidas; si no hay como saber, no escoge y lo dice.
  2. Con --copiar, la DEJA en Z: (la ruta que dio Yesid el 11-11):
       ...\\RESPUESTA GLOSAS (GI-GR-DEV)\\<mes>\\<entidad>\\[subcarpeta]\\<consecutivo>
     A esa carpeta llega por la letra Z:, y si este PC no la tiene, por el nombre
     de red en su forma larga, \\\\?\\UNC\\Prime\\servidor_cartera_glosas (P-12,
     G-73): escrita \\\\Prime\\..., la ruta de un pantallazo dentro de SOPORTES llega
     a 261 letras, Windows no pasa de 259 y el bot no lo ve. Con --raiz-z se le
     dice donde esta en este PC (una ruta \\\\Prime\\... tambien se lee larga).
     En COOSALUD la regla es la del GI-33-5595-2026: el mes del cierre en VCO,
     COOSALUD, RESPUESTA GLOSA INICIAL y el GI con su SOPORTES (--mes del cierre).
     La subcarpeta «RESPUESTA GLOSA INICIAL» o «GLOSA RESPUESTA RATIFICADA» se
     usa solo si esa entidad ya la usa. En Z: solo se agrega: lo que ya esta no
     se reemplaza ni se borra. Al final vuelve a leer lo copiado y dice si quedo
     completo. La carpeta del mes no la crea: si no esta, lo dice.
  3. Con --control, llena una COPIA del control del mes: el consecutivo en la
     hoja INICIAL (GI) o RATIFICADA (GR), solo en las filas de esas facturas, del
     responsable, y solo si la celda esta vacia. El control no se toca: la copia
     queda en Documentos, para pasar las celdas a mano (DS-21).

Con --ensayo no escribe nada en ninguna parte: dice lo que haria.

Sale con 0 si todo quedo; con 1 si falta algo (un tramite que no se hallo o que
no se pudo escoger, o algo que no quedo igual en Z:); con 2 si los datos estan mal.

USO (PowerShell, sesion normal, sin administrador):
    cd C:\\motor-glosas\\repo
    py tools\\carpeta_gi_gr.py --consecutivo GI-33-5679-2026 --entidad "MUTUAL SER" `
        --facturas HUS0000554729 HUS0000555612 --oficio "D:\\...\\GI-33-5679-2026.docx" --ensayo
    y cuando lo que dice este bien, lo mismo sin --ensayo y con --copiar.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from armar_gi_notificacion import (  # noqa: E402
    SALTAR,
    forma_larga,
    normal,
    numero,
    numeros_exactos,
    vacia,
)

# Las carpetas del PC de cartera (G-10). En otro PC no existen, y se usan las de
# quien corre el bot (13-11-2026, Yesid: «la ruta Z: es mi ruta pero capaz en
# otro pc sea diferente»).
LOCAL_DEFECTO = Path(r"D:\USUARIO CARTERA\Documents")
BUSCAR_DEFECTO = (Path(r"D:\USUARIO CARTERA\Downloads"), Path(r"D:\USUARIO CARTERA\Documents"))
# La carpeta de las respuestas: primero por la letra Z:, y si no está, por el nombre
# de red en su forma larga (P-12, Yesid el 09-12-2026, G-73: «los bots entran por
# Z:\ (o por \\?\UNC\ si no está la letra)»). Antes iba primero por \\Prime\..., y
# con esa forma los pantallazos de SOPORTES de un GI de octubre pasaban las 259
# letras de Windows. Es la carpeta que lee el motor
# (app/services/respuestas_glosa_enviadas.py, BASE_POR_DEFECTO, que también la abre
# en su forma larga): una prueba cuida que no se separen.
_RESPUESTAS = (
    r"\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\0-INFORMACION COORDINACION"
    r"\0. GESTION ENTIDADES\2. TRAMITE DE GLOSAS\{anio}\RESPUESTA GLOSAS (GI-GR-DEV)"
)
RAICES_Z = (
    ("por la letra Z: de este PC", "Z:"),
    (
        "por el nombre de red en su forma larga, que sirve en cualquier PC",
        r"\\?\UNC\Prime\servidor_cartera_glosas",
    ),
)
MESES = (
    "ENERO",
    "FEBRERO",
    "MARZO",
    "ABRIL",
    "MAYO",
    "JUNIO",
    "JULIO",
    "AGOSTO",
    "SEPTIEMBRE",
    "OCTUBRE",
    "NOVIEMBRE",
    "DICIEMBRE",
)
RE_CONSECUTIVO = re.compile(r"^(G[IR])-\d+-\d+-\d{4}$", re.IGNORECASE)
RE_FACTURA_EN_NOMBRE = re.compile(r"HUS0*(\d+)", re.IGNORECASE)
# En la hoja del control, la columna del consecutivo (OT-10, 11-11-2026).
COLUMNA_ESPERADA = {"INICIAL": "T", "RATIFICADA": "L"}


class Problema(Exception):
    """Algo que impide seguir; el texto es para el auditor."""


@dataclass
class Informe:
    renglones: list[str] = field(default_factory=list)
    falta_algo: bool = False

    def decir(self, texto: str = "") -> None:
        print(texto)
        self.renglones.append(texto)

    def problema(self, texto: str) -> None:
        self.falta_algo = True
        self.decir(texto)


def tipo_de(consecutivo: str) -> str:
    """GI = respuesta a la glosa inicial; GR = a la ratificada."""
    return consecutivo[:2].upper()


def leer_facturas(valores: list[str]) -> list[str]:
    """Los numeros de las facturas pedidas (sin HUS ni ceros), sin repetir."""
    nums: list[str] = []
    for valor in valores:
        for pedazo in re.split(r"[\s,;]+", str(valor or "")):
            if not pedazo:
                continue
            num = numero(pedazo) or (str(int(pedazo)) if pedazo.isdigit() else None)
            if num is None:
                raise Problema(f"«{pedazo}» no parece una factura (HUS0000554729).")
            if num not in nums:
                nums.append(num)
    if not nums:
        raise Problema("No se dio ninguna factura.")
    return nums


def carpetas_de_este_pc() -> tuple[Path | None, list[Path]]:
    """(donde se arma, donde se buscan los tramites) cuando no se dice nada.

    En el PC de cartera, las de G-10, como siempre. En otro PC, los Documentos y
    las Descargas de quien corre el bot."""
    if LOCAL_DEFECTO.is_dir():
        return LOCAL_DEFECTO, [p for p in BUSCAR_DEFECTO if p.is_dir()]
    casa = Path.home()
    documentos = casa / "Documents"
    buscar = [p for p in (casa / "Downloads", documentos) if p.is_dir()]
    return (documentos if documentos.is_dir() else None), buscar


def raiz_de_respuestas(anio: int) -> tuple[Path, str]:
    """(la carpeta RESPUESTA GLOSAS (GI-GR-DEV) del año, por donde se llego)."""
    probadas = [(como, Path(base + _RESPUESTAS.format(anio=anio))) for como, base in RAICES_Z]
    for como, raiz in probadas:
        if raiz.is_dir():
            return raiz, como
    raise Problema(
        f"No se encontro la carpeta de respuestas de {anio}: se busco en "
        + " y en ".join(str(r) for _, r in probadas)
        + ". Si en este PC la carpeta compartida tiene otra letra, escriba esa carpeta en "
        "«Carpeta de respuestas en este PC» (--raiz-z)."
    )


def huella(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def _dentro(ruta: Path, carpeta: Path) -> bool:
    try:
        ruta.resolve().relative_to(carpeta.resolve())
        return True
    except (ValueError, OSError):
        return False


def buscar_tramites(nums: list[str], carpetas: list[Path], excluir: Path) -> dict[str, list[Path]]:
    """Un recorrido: los PDF cuyo nombre trae alguna de las facturas pedidas."""
    pedidas = set(nums)
    hallados: dict[str, list[Path]] = {}
    vistos: set[Path] = set()
    for raiz in carpetas:
        if not raiz.is_dir():
            continue
        for base, subcarpetas, archivos in os.walk(raiz):
            base_p = Path(base)
            if _dentro(base_p, excluir):
                subcarpetas[:] = []
                continue
            subcarpetas[:] = [s for s in subcarpetas if s not in SALTAR]
            for nombre in archivos:
                if not nombre.lower().endswith(".pdf"):
                    continue
                ruta = base_p / nombre
                try:
                    clave = ruta.resolve()
                except OSError:
                    continue  # adorno: un archivo que no se deja ubicar se salta
                if clave in vistos:
                    continue
                vistos.add(clave)
                for m in RE_FACTURA_EN_NOMBRE.finditer(nombre):
                    if m.group(1) in pedidas:
                        hallados.setdefault(m.group(1), []).append(ruta)
    return hallados


def elegir_tramites(
    nums: list[str], hallados: dict[str, list[Path]]
) -> tuple[dict[str, Path], dict[str, list[Path]], list[str]]:
    """(elegidos, dudas, faltan). Dos PDF iguales no son duda. Si son distintos,
    manda la carpeta que trae mas de las facturas pedidas (11-11-2026)."""
    puntaje: dict[Path, int] = {}
    for num, rutas in hallados.items():
        for carpeta in {r.parent for r in rutas}:
            puntaje[carpeta] = puntaje.get(carpeta, 0) + 1
    elegidos: dict[str, Path] = {}
    dudas: dict[str, list[Path]] = {}
    faltan: list[str] = []
    for num in nums:
        rutas = hallados.get(num, [])
        if not rutas:
            faltan.append(num)
            continue
        por_contenido: dict[str, Path] = {}
        for r in sorted(rutas, key=lambda p: (-puntaje.get(p.parent, 0), str(p))):
            por_contenido.setdefault(huella(r), r)
        if len(por_contenido) == 1:
            elegidos[num] = next(iter(por_contenido.values()))
            continue
        candidatos = list(por_contenido.values())
        mejor = max(puntaje.get(r.parent, 0) for r in candidatos)
        en_la_mejor = [r for r in candidatos if puntaje.get(r.parent, 0) == mejor]
        if len(en_la_mejor) == 1:
            elegidos[num] = en_la_mejor[0]
        else:
            dudas[num] = candidatos
    return elegidos, dudas, faltan


def armar(
    consecutivo: str,
    nums: list[str],
    buscar_en: list[Path],
    oficios: list[Path],
    local: Path,
    ensayo: bool,
    inf: Informe,
) -> tuple[Path, dict[Path, Path]]:
    """(carpeta, plan). El plan dice qué va a tener la carpeta (ruta dentro de
    ella -> archivo de donde se lee): en ensayo no se copia nada, y así el paso
    de Z: puede decir igual lo que haría."""
    destino = local / consecutivo
    soportes = destino / "SOPORTES"
    inf.decir(f"1. CARPETA EN DOCUMENTOS: {destino}")
    ya: set[str] = set()
    if soportes.is_dir():
        for p in soportes.iterdir():
            m = RE_FACTURA_EN_NOMBRE.fullmatch(p.stem)
            if p.suffix.lower() == ".pdf" and m:
                ya.add(m.group(1))
    pendientes = [n for n in nums if n not in ya]
    plan: dict[Path, Path] = {}
    if destino.is_dir():
        for p in destino.rglob("*"):
            if p.is_file() and not p.name.upper().startswith("ARMADO "):
                plan[p.relative_to(destino)] = p
    hallados = buscar_tramites(pendientes, buscar_en, destino)
    elegidos, dudas, faltan = elegir_tramites(pendientes, hallados)
    for num in nums:
        corto = f"HUS{num}.pdf"
        if num in ya:
            inf.decir(f"   {corto}: ya estaba en SOPORTES")
        elif num in elegidos:
            inf.decir(f"   {corto}: de {elegidos[num]}")
            plan[Path("SOPORTES") / corto] = elegidos[num]
            if not ensayo:
                soportes.mkdir(parents=True, exist_ok=True)
                shutil.copy2(elegidos[num], soportes / corto)
                plan[Path("SOPORTES") / corto] = soportes / corto
        elif num in dudas:
            inf.problema(f"   {corto}: NO SE ESCOGIO, hay {len(dudas[num])} PDF distintos:")
            for r in dudas[num]:
                inf.decir(f"      {r}")
        else:
            inf.problema(f"   {corto}: NO SE HALLO el tramite del DGH")
    if not oficios:
        inf.decir("   Oficio: no se dio --oficio; la carpeta lleva solo SOPORTES.")
    for oficio in oficios:
        if not oficio.is_file():
            inf.problema(f"   Oficio: NO EXISTE {oficio}")
            continue
        dest = destino / oficio.name
        if dest.exists() and huella(dest) != huella(oficio):
            inf.problema(
                f"   Oficio: ya hay otro {oficio.name} distinto en la carpeta; no se reemplazo"
            )
            continue
        inf.decir(f"   Oficio: {oficio.name}")
        plan[Path(oficio.name)] = oficio
        if not ensayo:
            destino.mkdir(parents=True, exist_ok=True)
            shutil.copy2(oficio, dest)
            plan[Path(oficio.name)] = dest
    return destino, plan


def armar_pdf_de_soportes(
    consecutivo: str,
    nums: list[str],
    destino: Path,
    plan: dict[Path, Path],
    ensayo: bool,
    inf: Informe,
) -> None:
    """G-53 (Yesid, 23-11-2026: «que todos los GI que saquemos ya sean por comandos o
    por el motor [...] tenga asi este mismo formato»). El GI que arma el motor lleva
    también los trámites de SOPORTES en un solo PDF, como el GI-33-5738-2026:
    carátula y, al pie de cada hoja, el GI y la factura. Se llama
    `<consecutivo>_SOPORTES.pdf`, para no chocar con el PDF del oficio (lo escogió
    Yesid ese día). Va en el orden de las facturas pedidas. Entra al plan, así que
    con --copiar también llega a Z:."""
    nombre = f"{consecutivo}_SOPORTES.pdf"
    tramites = [
        (f"HUS{num}", plan[Path("SOPORTES") / f"HUS{num}.pdf"])
        for num in nums
        if Path("SOPORTES") / f"HUS{num}.pdf" in plan
    ]
    if not tramites:
        inf.decir(f"   {nombre}: no se arma, SOPORTES no tiene tramites")
        return
    if ensayo:
        inf.decir(
            f"   {nombre}: se armaria con {len(tramites)} tramites, con caratula y el GI "
            "y la factura al pie"
        )
        return
    try:
        from evidencias_a_pdf import consolidar_pdfs

        hojas, dentro, dañados = consolidar_pdfs(tramites, destino / nombre, consecutivo)
    except ImportError as e:
        inf.problema(
            f"   {nombre}: NO SE ARMO: a este Python le falta {e.name} "
            "(pip install -r requirements.txt)"
        )
        return
    except Exception as e:  # noqa: BLE001 — este PDF es un extra: el robot sigue con Z:
        motivo = str(e).split("\n")[0][:100] or type(e).__name__
        inf.problema(
            f"   {nombre}: NO SE ARMO ({motivo}). La carpeta queda sin ese PDF; lo demas sigue"
        )
        return
    for ruta, error in dañados:
        inf.problema(f"   {nombre}: {ruta.name}: {error}")
    if hojas:
        inf.decir(
            f"   {nombre}: {dentro} tramites, {hojas} folios, "
            "con caratula y el GI y la factura al pie"
        )
        plan[Path(nombre)] = destino / nombre


def _subcarpetas(carpeta: Path) -> list[Path]:
    try:
        return sorted(d for d in carpeta.iterdir() if d.is_dir())
    except OSError:
        return []


def _es_sub_de(nombre: str, tipo: str) -> bool:
    n = normal(nombre)
    palabra = "INICIAL" if tipo == "GI" else "RATIFICADA"
    return palabra in n and "RESPUESTA" in n


def ruta_en_z(
    raiz_z: Path, mes: int, entidad: str, tipo: str, consecutivo: str, inf: Informe
) -> tuple[Path, list[Path]]:
    """(destino del consecutivo, carpetas que habria que crear). No crea nada."""
    if not raiz_z.is_dir():
        raise Problema(f"No se ve la carpeta de las respuestas en Z: {raiz_z}")
    nombre_mes = MESES[mes - 1]
    meses = [d for d in _subcarpetas(raiz_z) if nombre_mes in normal(d.name)]
    if not meses:
        raise Problema(
            f"En Z: no esta la carpeta de {nombre_mes} dentro de {raiz_z}. No se crea sola: "
            "creela con el nombre que use coordinacion y vuelva a correr."
        )
    if len(meses) > 1:
        raise Problema(
            f"Hay {len(meses)} carpetas de {nombre_mes}: " + ", ".join(d.name for d in meses)
        )
    carpeta_mes = meses[0]
    crear: list[Path] = []
    clave = normal(entidad)
    propias = [d for d in _subcarpetas(carpeta_mes) if normal(d.name) == clave]
    if len(propias) > 1:
        raise Problema(f"En {carpeta_mes.name} hay varias carpetas de {entidad}.")
    parecidas = [
        d.name
        for d in _subcarpetas(carpeta_mes)
        if normal(d.name) != clave and (clave in normal(d.name) or normal(d.name) in clave)
    ]
    if propias:
        carpeta_ent = propias[0]
    elif parecidas:
        # «MUTUAL SER» contra «MUTUAL SER EPS»: no se crea otra casi igual.
        raise Problema(
            f"En {carpeta_mes.name} no hay una carpeta que se llame «{entidad}», pero hay "
            + ", ".join(f"«{n}»" for n in parecidas)
            + ". Si es una de esas, escriba el nombre tal cual en --entidad: no se crea otra parecida."
        )
    else:
        # Con el nombre que ya usa esa entidad en otros meses (11-11-2026).
        de_otros = [
            e
            for m in _subcarpetas(raiz_z)
            if m != carpeta_mes
            for e in _subcarpetas(m)
            if normal(e.name) == clave
        ]
        nombre = de_otros[-1].name if de_otros else entidad.strip()
        carpeta_ent = carpeta_mes / nombre
        crear.append(carpeta_ent)
        inf.decir(f"   La entidad no tiene carpeta en {carpeta_mes.name}: se crea «{nombre}».")
    # La subcarpeta solo si esa entidad ya la usa (en este mes o en otro).
    subs_aqui = [d for d in _subcarpetas(carpeta_ent) if _es_sub_de(d.name, tipo)]
    if len(subs_aqui) > 1:
        raise Problema(f"{carpeta_ent} tiene varias subcarpetas para {tipo}.")
    if subs_aqui:
        base = subs_aqui[0]
    else:
        usadas = [
            s.name
            for m in _subcarpetas(raiz_z)
            for e in _subcarpetas(m)
            if normal(e.name) == clave
            for s in _subcarpetas(e)
            if _es_sub_de(s.name, tipo)
        ]
        if usadas:
            base = carpeta_ent / usadas[-1]
            crear.append(base)
        else:
            base = carpeta_ent
    return base / consecutivo, crear


def copiar_a_z(
    plan: dict[Path, Path], destino: Path, crear: list[Path], ensayo: bool, inf: Informe
) -> None:
    """Solo agrega. Lo que ya esta igual se deja; lo distinto no se reemplaza."""
    inf.decir(f"   Queda en: {destino}")
    if not plan:
        inf.problema("   No hay nada que copiar: la carpeta no tiene ni soportes ni oficio.")
        return
    nuevos = iguales = 0
    for rel, p in sorted(plan.items()):
        d = destino / rel
        if d.exists():
            if huella(d) == huella(p):
                iguales += 1
            else:
                inf.problema(f"   {rel}: YA EXISTE DISTINTO en Z:; no se reemplazo")
            continue
        nuevos += 1
        if not ensayo:
            for c in crear:
                c.mkdir(parents=True, exist_ok=True)
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, d)
    inf.decir(f"   {nuevos} archivo(s) nuevo(s), {iguales} ya estaban iguales")
    if ensayo:
        return
    malos = [rel for rel, p in sorted(plan.items()) if not _igual(p, destino / rel)]
    if malos:
        inf.problema("   NO QUEDO COMPLETO EN Z:: " + ", ".join(str(m) for m in malos))
    else:
        inf.decir("   YA ESTA COMPLETO EN Z: (se volvio a leer cada archivo)")


def _igual(a: Path, b: Path) -> bool:
    try:
        return b.is_file() and huella(a) == huella(b)
    except OSError:
        return False


def _columna(cols: dict[str, int], *nombres: str, empieza: str = "", menos: str = "") -> int | None:
    for n in nombres:
        if n in cols:
            return cols[n]
    if empieza:
        for nombre, c in cols.items():
            if nombre.startswith(empieza) and nombre != menos:
                return c
    return None


# Cuántas facturas se nombran en el informe del control, una por renglón.
_DETALLE_MAXIMO = 30


def llenar_control(
    control: Path,
    tipo: str,
    consecutivo: str,
    nums: list[str],
    responsable: str,
    local: Path,
    ensayo: bool,
    inf: Informe,
) -> None:
    hoja_nombre = "INICIAL" if tipo == "GI" else "RATIFICADA"
    inf.decir(f"3. CONTROL: {control} (hoja {hoja_nombre})")
    if not control.is_file():
        inf.problema("   NO EXISTE el control")
        return
    wb = openpyxl.load_workbook(control)
    hojas = [h for h in wb.sheetnames if normal(h) == hoja_nombre]
    if not hojas:
        inf.problema(f"   El control no tiene hoja {hoja_nombre}")
        return
    ws = wb[hojas[0]]
    cols = {normal(c.value): c.column for c in ws[1] if c.value is not None}
    c_fac = _columna(cols, "NUMERO DE FACTURA", "FACTURA")
    c_resp = _columna(cols, "RESPONSABLE", "GESTOR")
    c_cons = _columna(
        cols,
        "CONSECUTIVO GI" if tipo == "GI" else "CONSECUTIVO GR",
        empieza="CONSECUTIVO G",
        menos="CONSECUTIVO DGH",
    )
    if c_fac is None or c_cons is None:
        inf.problema("   No se hallaron las columnas de la factura y del consecutivo")
        return
    letra = openpyxl.utils.get_column_letter(c_cons)
    if letra != COLUMNA_ESPERADA[hoja_nombre]:
        inf.decir(
            f"   Ojo: el consecutivo esta en la columna {letra}, no en la {COLUMNA_ESPERADA[hoja_nombre]}."
        )
    pedidas = set(nums)
    vistas: set[str] = set()
    llenadas = 0
    # P-197 (Yesid, 09-12-2026, G-73): lo que otro ya llenó se queda como está (las
    # tres de MUTUAL con el GI-19-5650-2026), y las de otro gestor no se tocan (OT-10).
    # El informe dice cuáles son y qué traen, no solo cuántas.
    ya_tenian: list[tuple[str, str]] = []
    de_otro: list[tuple[str, str, str]] = []
    for r in range(2, ws.max_row + 1):
        num = numero(ws.cell(r, c_fac).value)
        if num not in pedidas:
            continue
        vistas.add(num)
        dueno = str(ws.cell(r, c_resp).value or "").strip() if c_resp else ""
        if c_resp and responsable and responsable.upper() not in dueno.upper():
            actual = ws.cell(r, c_cons).value
            de_otro.append(
                (num, dueno or "sin responsable", "" if vacia(actual) else str(actual).strip())
            )
            continue
        celda = ws.cell(r, c_cons)
        if vacia(celda.value):
            celda.value = consecutivo
            llenadas += 1
        else:
            ya_tenian.append((num, str(celda.value).strip()))
    inf.decir(f"   {llenadas} fila(s) llenadas con {consecutivo}")
    if ya_tenian:
        inf.decir(f"   {len(ya_tenian)} ya tenian algo en el consecutivo: se dejaron como estaban")
        for num, valor in ya_tenian[:_DETALLE_MAXIMO]:
            inf.decir(f"     HUS{num}: ya trae {valor}")
    if de_otro:
        inf.decir(f"   {len(de_otro)} son de otro responsable: no se tocaron")
        for num, dueno, actual in de_otro[:_DETALLE_MAXIMO]:
            trae = f" (ya trae {actual})" if actual else ""
            inf.decir(f"     HUS{num}: a nombre de {dueno}{trae}")
    no_estan = [n for n in nums if n not in vistas]
    if no_estan:
        inf.decir("   No estan en esa hoja: " + ", ".join(f"HUS{n}" for n in no_estan))
    salida = local / f"{control.stem}_{consecutivo}.xlsx"
    if ensayo or not llenadas:
        return
    local.mkdir(parents=True, exist_ok=True)
    with numeros_exactos():
        wb.save(salida)
    inf.decir(f"   Copia llena: {salida} (el control no se toco)")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--consecutivo", required=True, help="GI-33-5679-2026 o GR-19-2236-2026, tal cual"
    )
    ap.add_argument("--entidad", required=True, help="como se llama su carpeta en Z: (MUTUAL SER)")
    ap.add_argument("--facturas", nargs="+", required=True, help="HUS0000554729 HUS0000555612 ...")
    ap.add_argument(
        "--oficio", type=Path, action="append", default=[], help="el Word y el PDF del GI o GR"
    )
    ap.add_argument(
        "--buscar-en",
        type=Path,
        action="append",
        default=[],
        help="donde estan los tramites del DGH",
    )
    ap.add_argument("--mes", type=int, help="mes de la respuesta (1 a 12); si no, el de hoy")
    ap.add_argument("--anio", type=int, help="año de la respuesta; si no, el de hoy")
    ap.add_argument("--control", type=Path, help="el control del mes (11 NOVIEMBRE.xlsx)")
    ap.add_argument("--responsable", default="YESID")
    ap.add_argument("--copiar", action="store_true", help="dejarla en Z:")
    ap.add_argument("--ensayo", action="store_true", help="no escribe nada: dice lo que haria")
    ap.add_argument(
        "--carpeta-local", type=Path, help="donde se arma; si no, en Documentos de este PC"
    )
    ap.add_argument(
        "--raiz-z",
        type=Path,
        help="la carpeta RESPUESTA GLOSAS (GI-GR-DEV) del año, si en este PC no se halla sola",
    )
    a = ap.parse_args(argv)

    consecutivo = a.consecutivo.strip().upper()
    if not RE_CONSECUTIVO.match(consecutivo):
        ap.error(f"«{a.consecutivo}» no es un GI ni un GR (GI-33-5679-2026)")
    hoy = date.today()
    mes = a.mes or hoy.month
    if not 1 <= mes <= 12:
        ap.error("--mes va de 1 a 12")
    anio = a.anio or hoy.year
    tipo = tipo_de(consecutivo)
    inf = Informe()
    try:
        nums = leer_facturas(a.facturas)
    except Problema as e:
        ap.error(str(e))
    inf.decir(
        f"{'ENSAYO: no se escribe nada. ' if a.ensayo else ''}{consecutivo} ({tipo}) de {a.entidad}"
    )
    inf.decir(f"Facturas: {len(nums)}")
    carpeta_local, buscar_en = a.carpeta_local, list(a.buscar_en)
    if carpeta_local is None or not buscar_en:
        local_pc, buscar_pc = carpetas_de_este_pc()
        carpeta_local = carpeta_local or local_pc
        buscar_en = buscar_en or buscar_pc
    if carpeta_local is None:
        inf.problema(
            "No se hallo la carpeta Documentos en este PC: escriba en «Dónde dejar la "
            "carpeta armada» (--carpeta-local) en que carpeta armarla."
        )
        return 1
    if not buscar_en:
        inf.decir(
            "No se hallaron Descargas ni Documentos en este PC: diga donde estan los "
            "tramites del DGH (--buscar-en)."
        )
    local, plan = armar(consecutivo, nums, buscar_en, a.oficio, carpeta_local, a.ensayo, inf)
    armar_pdf_de_soportes(consecutivo, nums, local, plan, a.ensayo, inf)
    if a.copiar:
        inf.decir("2. EN Z:")
        try:
            if a.raiz_z:
                raiz_z = forma_larga(a.raiz_z)
                como = "la que se escribio en «Carpeta de respuestas en este PC»"
            else:
                raiz_z, como = raiz_de_respuestas(anio)
            inf.decir(f"   Carpeta de respuestas: {raiz_z} ({como})")
            destino, crear = ruta_en_z(raiz_z, mes, a.entidad, tipo, consecutivo, inf)
            copiar_a_z(plan, destino, crear, a.ensayo, inf)
        except Problema as e:
            inf.problema(f"   {e}")
    if a.control:
        llenar_control(
            a.control, tipo, consecutivo, nums, a.responsable, carpeta_local, a.ensayo, inf
        )
    inf.decir("")
    inf.decir("FALTA ALGO: mire los renglones de arriba." if inf.falta_algo else "LISTO.")
    if not a.ensayo and local.is_dir():
        (local / f"ARMADO {consecutivo}.txt").write_text(
            f"{datetime.now():%d/%m/%Y %H:%M}\n" + "\n".join(inf.renglones) + "\n",
            encoding="utf-8-sig",
        )
    return 1 if inf.falta_algo else 0


if __name__ == "__main__":
    sys.exit(main())
