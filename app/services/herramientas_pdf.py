"""Herramientas PDF del motor: lo de iLovePDF, sin sacar el archivo del hospital.

07-10-2026. Lo pidió Yesid para el Centro de Automatización: «unas
herramientas como las de la página ILOVEPDF». Hoy los soportes —historias
clínicas, epicrisis, con el nombre y el documento del paciente— se suben a un
servicio de terceros en internet para unirlos, partirlos o comprimirlos.
Aquí corre en el propio motor: el archivo se procesa en una carpeta temporal
que se borra al terminar, y no se guarda en ninguna parte.

NO HAY LÓGICA NUEVA DE PDF EN ESTE ARCHIVO. Cada herramienta llama a la misma
función de la caja de herramientas de la Suite Cartera HUS
(`tools/suite_cartera_hus/nucleo/pdf_tools.py`, con sus pruebas), y la
compresión es la de `tools/unir_pdfs_carpetas.py` (`comprimir_pdf`), la que
de verdad baja los escaneos a 150 dpi y solo reemplaza si el resultado abre,
conserva todas las páginas y pesa menos. Aquí solo se recibe, se valida, se
corre y se devuelve.

Agregar una herramienta es agregar una ficha a `CATALOGO`: la pantalla y la
API la recogen solas.
"""

from __future__ import annotations

import importlib
import re
import shutil
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
_SUITE = _TOOLS / "suite_cartera_hus"

# Lo que aguanta una corrida. El motor del HUS corre en un PC con poca
# memoria libre (2,9 GB el 06-10-2026): un PDF de 80 MB ya ocupa varias
# veces eso en memoria mientras se procesa.
MAX_BYTES = 80 * 1024 * 1024
MAX_ARCHIVOS = 60
MAX_PAGINAS = 2000
MAX_PAGINAS_A_IMAGEN = 300  # cada página es una imagen de ~1 MB

EXT_PDF = (".pdf",)
EXT_IMAGEN = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".gif", ".webp")


class ErrorHerramienta(ValueError):
    """Falla que se le puede explicar al auditor tal cual."""


@dataclass(frozen=True)
class OpcionPdf:
    nombre: str
    etiqueta: str
    tipo: str = "texto"  # texto | numero | opcion | clave | lineas
    ayuda: str = ""
    sugerido: str = ""
    obligatorio: bool = False
    opciones: tuple[tuple[str, str], ...] = ()

    def como_dict(self) -> dict[str, Any]:
        return {
            "nombre": self.nombre,
            "etiqueta": self.etiqueta,
            "tipo": self.tipo,
            "ayuda": self.ayuda,
            "sugerido": self.sugerido,
            "obligatorio": self.obligatorio,
            "opciones": [{"valor": v, "texto": t} for v, t in self.opciones],
        }


@dataclass(frozen=True)
class HerramientaPdf:
    id: str
    nombre: str
    icono: str
    que_hace: str
    acepta: tuple[str, ...] = EXT_PDF
    varios: bool = False  # recibe varios archivos
    minimo: int = 1
    opciones: tuple[OpcionPdf, ...] = ()
    # (entradas, carpeta de salida, opciones) → (archivos producidos, mensaje)
    correr: Callable[[list[Path], Path, dict[str, str]], tuple[list[Path], str]] = field(
        repr=False, default=None
    )

    def como_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "nombre": self.nombre,
            "icono": self.icono,
            "que_hace": self.que_hace,
            "acepta": list(self.acepta),
            "varios": self.varios,
            "minimo": self.minimo,
            "opciones": [o.como_dict() for o in self.opciones],
        }


# ─── Las cajas de herramientas que ya existen ────────────────────────────


def _modulo(nombre: str, carpeta: Path):
    ruta = str(carpeta)
    agregado = ruta not in sys.path
    if agregado:
        sys.path.insert(0, ruta)
    try:
        return importlib.import_module(nombre)
    finally:
        if agregado and ruta in sys.path:
            sys.path.remove(ruta)


def _pdf_tools():
    return _modulo("nucleo.pdf_tools", _SUITE)


def _fitz():
    import fitz  # pymupdf, ya está en requirements.txt

    try:
        fitz.TOOLS.mupdf_display_errors(False)
    except Exception:
        pass  # adorno: en las versiones viejas de PyMuPDF no existe: se lee igual
    return fitz


def _mudo(_mensaje: str) -> None:
    """Las funciones de la caja narran a la consola de la Suite; aquí no."""


# ─── Ayudas ──────────────────────────────────────────────────────────────


def _paginas(texto: str, total: int, etiqueta: str = "Páginas") -> list[int]:
    """«1-3, 5, 8-» → [0, 1, 2, 4, 7, …] en el orden escrito, validado."""
    limpio = (texto or "").replace(" ", "")
    if not limpio:
        raise ErrorHerramienta(f"Escriba las páginas en «{etiqueta}» (ej. 1-3, 5).")
    if not re.fullmatch(r"(\d*-?\d*)(,\d*-?\d*)*", limpio) or limpio in ("-", ","):
        raise ErrorHerramienta(f"«{texto}» no se entiende. Escríbalo así: 1-3, 5, 8-")
    fuera = []
    for trozo in limpio.split(","):
        for n in re.findall(r"\d+", trozo):
            if not 1 <= int(n) <= total:
                fuera.append(n)
    if fuera:
        raise ErrorHerramienta(
            f"El PDF tiene {total} página(s): no existe la página {', '.join(fuera)}."
        )
    idx = _pdf_tools().parse_paginas(limpio, total)
    if not idx:
        raise ErrorHerramienta(f"No quedó ninguna página válida en «{texto}».")
    return idx


def _numero(opciones: dict, nombre: str, defecto: float, minimo: float, maximo: float) -> float:
    crudo = str(opciones.get(nombre) or "").strip().replace(",", ".")
    if not crudo:
        return defecto
    try:
        valor = float(crudo)
    except ValueError:
        raise ErrorHerramienta(f"«{crudo}» no es un número.")
    if not minimo <= valor <= maximo:
        raise ErrorHerramienta(f"El valor debe estar entre {minimo:g} y {maximo:g}.")
    return valor


def _paginas_de(ruta: Path) -> int:
    fitz = _fitz()
    with fitz.open(str(ruta)) as doc:
        return doc.page_count


def _como_pdf(ruta: Path, carpeta: Path) -> Path:
    """Una imagen se vuelve un PDF de una página; un PDF queda igual."""
    if ruta.suffix.lower() in EXT_PDF:
        return ruta
    destino = carpeta / (ruta.stem + "_imagen.pdf")
    _pdf_tools().imagenes_a_pdf([str(ruta)], str(destino), log=_mudo)
    return destino


def _kb(n: int) -> str:
    return f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{max(1, n // 1024)} KB"


# ─── Cada herramienta ────────────────────────────────────────────────────
# Firma común: (entradas, carpeta de salida, opciones) → (archivos, mensaje)


def _unir(entradas, salida, op):
    pdfs = [_como_pdf(p, salida.parent) for p in entradas]
    destino = salida / f"{entradas[0].stem}_UNIDO.pdf"
    _pdf_tools().unir([str(p) for p in pdfs], str(destino), log=_mudo)
    return [destino], f"{len(pdfs)} archivo(s) unidos en uno de {_paginas_de(destino)} página(s)."


def _dividir(entradas, salida, op):
    origen = entradas[0]
    total = _paginas_de(origen)
    rangos = (op.get("rangos") or "").strip()
    if rangos:
        producidos = []
        for trozo in (t for t in rangos.replace(" ", "").split(",") if t):
            idx = _paginas(trozo, total, "Rangos")
            primera, ultima = idx[0] + 1, idx[-1] + 1
            nombre = f"{origen.stem}_p{primera}" + (f"_a_{ultima}" if ultima != primera else "")
            destino = salida / f"{nombre}.pdf"
            _pdf_tools().extraer_paginas(
                str(origen), ",".join(str(n + 1) for n in idx), str(destino), log=_mudo
            )
            producidos.append(destino)
        return producidos, f"{len(producidos)} archivo(s), uno por rango."
    cada = int(_numero(op, "cada", 1, 1, total))
    partes = _pdf_tools().dividir(str(origen), str(salida / "_partes"), cada=cada, log=_mudo)
    producidos = []
    for i, parte in enumerate(partes, 1):
        destino = salida / f"{origen.stem}_parte_{i:03d}.pdf"
        Path(parte).rename(destino)
        producidos.append(destino)
    shutil.rmtree(salida / "_partes", ignore_errors=True)
    return producidos, f"{len(producidos)} archivo(s) de {cada} página(s) cada uno."


_DPI_COMPRESION = {"recomendada": 150, "fuerte": 100, "suave": 200}


def _comprimir(entradas, salida, op):
    unir_pdfs = _modulo("unir_pdfs_carpetas", _TOOLS)
    dpi = _DPI_COMPRESION.get(op.get("nivel") or "recomendada", 150)
    producidos, antes_total, despues_total = [], 0, 0
    for origen in entradas:
        destino = salida / f"{origen.stem}_COMPRIMIDO.pdf"
        shutil.copyfile(origen, destino)
        antes = destino.stat().st_size
        resultado = unir_pdfs.comprimir_pdf(destino, dpi=dpi, calidad=80)
        despues = destino.stat().st_size
        antes_total += antes
        despues_total += despues
        producidos.append(destino)
        del resultado  # None = no hubo ganancia: queda el original intacto
    # Menos de un 5 % o de 50 KB no es una reducción que valga la pena anunciar.
    if antes_total - despues_total < max(antes_total * 0.05, 50 * 1024):
        return producidos, (
            f"Ya estaba liviano ({_kb(antes_total)}): no se pudo reducir más sin perder "
            "calidad. Se devuelve igual."
        )
    ahorro = 100 * (1 - despues_total / antes_total)
    return producidos, f"De {_kb(antes_total)} a {_kb(despues_total)} (−{ahorro:.0f} %)."


def _rotar(entradas, salida, op):
    grados = int(op.get("grados") or 90)
    if grados not in (90, 180, 270):
        raise ErrorHerramienta("El giro debe ser 90, 180 o 270 grados.")
    origen = entradas[0]
    paginas = (op.get("paginas") or "").strip()
    if paginas:
        _paginas(paginas, _paginas_de(origen))  # valida antes de tocar nada
    destino = salida / f"{origen.stem}_ROTADO.pdf"
    _pdf_tools().rotar(str(origen), grados, paginas or None, str(destino), log=_mudo)
    return [destino], "Listo." if not paginas else f"Rotadas las páginas {paginas}."


def _extraer(entradas, salida, op):
    origen = entradas[0]
    idx = _paginas(op.get("paginas"), _paginas_de(origen))
    destino = salida / f"{origen.stem}_PAGINAS.pdf"
    _pdf_tools().extraer_paginas(
        str(origen), ",".join(str(n + 1) for n in idx), str(destino), log=_mudo
    )
    return [destino], f"{len(idx)} página(s) en un PDF nuevo."


def _eliminar(entradas, salida, op):
    origen = entradas[0]
    total = _paginas_de(origen)
    idx = _paginas(op.get("paginas"), total)
    if len(set(idx)) >= total:
        raise ErrorHerramienta("Eso quitaría todas las páginas: revise el rango.")
    destino = salida / f"{origen.stem}_SIN_PAGINAS.pdf"
    _pdf_tools().eliminar_paginas(
        str(origen), ",".join(str(n + 1) for n in idx), str(destino), log=_mudo
    )
    return [destino], f"Quitadas {len(set(idx))} página(s); quedan {total - len(set(idx))}."


def _ordenar(entradas, salida, op):
    origen = entradas[0]
    total = _paginas_de(origen)
    idx = _paginas(op.get("orden"), total, "Nuevo orden")
    faltan = sorted(set(range(total)) - set(idx))
    if faltan and (op.get("faltantes") or "al_final") == "al_final":
        idx = idx + faltan
    destino = salida / f"{origen.stem}_ORDENADO.pdf"
    _pdf_tools().reordenar(str(origen), [n + 1 for n in idx], str(destino), log=_mudo)
    extra = f" Las {len(faltan)} que no nombró van al final." if faltan else ""
    return [destino], f"Páginas en el orden pedido.{extra}"


def _numerar(entradas, salida, op):
    origen = entradas[0]
    inicio = int(_numero(op, "inicio", 1, 1, 100000))
    formato = op.get("formato") or "n_de_total"
    if formato not in _pdf_tools().FORMATOS_NUMERO:
        raise ErrorHerramienta("Formato de numeración no válido.")
    posicion = op.get("posicion") or "abajo_centro"
    if posicion not in _pdf_tools().POSICIONES_NUMERO:
        raise ErrorHerramienta("Posición no válida.")
    destino = salida / f"{origen.stem}_NUMERADO.pdf"
    _pdf_tools().numerar(
        str(origen), str(destino), inicio=inicio, formato=formato, posicion=posicion, log=_mudo
    )
    return [destino], f"Numeradas {_paginas_de(destino)} página(s) desde el {inicio}."


def _marca_agua(entradas, salida, op):
    texto = (op.get("texto") or "").strip()
    if not texto:
        raise ErrorHerramienta("Escriba el texto de la marca de agua.")
    if len(texto) > 60:
        raise ErrorHerramienta("El texto de la marca de agua es muy largo (máximo 60).")
    origen = entradas[0]
    destino = salida / f"{origen.stem}_MARCA.pdf"
    _pdf_tools().marca_agua(str(origen), texto, str(destino), log=_mudo)
    return [destino], f"Marca «{texto}» en todas las páginas."


def _imagenes_a_pdf(entradas, salida, op):
    destino = salida / f"{entradas[0].stem}_IMAGENES.pdf"
    _pdf_tools().imagenes_a_pdf([str(p) for p in entradas], str(destino), log=_mudo)
    return [destino], f"{len(entradas)} imagen(es), una por página."


def _pdf_a_imagenes(entradas, salida, op):
    origen = entradas[0]
    total = _paginas_de(origen)
    if total > MAX_PAGINAS_A_IMAGEN:
        raise ErrorHerramienta(
            f"El PDF tiene {total} páginas: a imagen se pasan hasta {MAX_PAGINAS_A_IMAGEN} "
            "por vez. Sáquele primero las páginas que necesita."
        )
    dpi = int(_numero(op, "dpi", 150, 72, 300))
    rutas = _pdf_tools().pdf_a_imagenes(str(origen), str(salida / "_img"), dpi=dpi, log=_mudo)
    producidos = []
    for i, r in enumerate(rutas, 1):
        destino = salida / f"{origen.stem}_pag_{i:03d}.png"
        Path(r).rename(destino)
        producidos.append(destino)
    shutil.rmtree(salida / "_img", ignore_errors=True)
    return producidos, f"{len(producidos)} imagen(es) PNG a {dpi} dpi."


def _proteger(entradas, salida, op):
    clave = op.get("clave") or ""
    if len(clave) < 4:
        raise ErrorHerramienta("La clave debe tener al menos 4 caracteres.")
    origen = entradas[0]
    destino = salida / f"{origen.stem}_CON_CLAVE.pdf"
    _pdf_tools().proteger(str(origen), clave, str(destino), log=_mudo)
    return [destino], "Protegido con clave (AES-256). Sin la clave no se abre."


def _desbloquear(entradas, salida, op):
    origen = entradas[0]
    destino = salida / f"{origen.stem}_SIN_CLAVE.pdf"
    try:
        _pdf_tools().desbloquear(str(origen), op.get("clave") or "", str(destino), log=_mudo)
    except ValueError as e:
        raise ErrorHerramienta(str(e))
    return [destino], "Listo: el PDF ya abre sin clave."


def _censurar(entradas, salida, op):
    textos = [t.strip() for t in (op.get("textos") or "").splitlines() if t.strip()]
    if not textos:
        raise ErrorHerramienta("Escriba lo que hay que tachar, uno por renglón.")
    origen = entradas[0]
    destino = salida / f"{origen.stem}_CENSURADO.pdf"
    fitz = _fitz()
    with fitz.open(str(origen)) as doc:
        coincidencias = sum(len(p.search_for(t)) for p in doc for t in textos)
    if not coincidencias:
        raise ErrorHerramienta(
            "No se encontró ese texto en el PDF. Si es un escaneo (una foto del "
            "papel), no tiene texto que buscar: esta herramienta no lo ve."
        )
    _pdf_tools().censurar(str(origen), textos, str(destino), log=_mudo)
    return [destino], f"Tachadas {coincidencias} coincidencia(s), borradas de verdad del archivo."


def _reparar(entradas, salida, op):
    origen = entradas[0]
    destino = salida / f"{origen.stem}_REPARADO.pdf"
    _pdf_tools().reparar(str(origen), str(destino), log=_mudo)
    return [destino], "Reescrito: referencias rotas y objetos sobrantes, limpios."


def _a_cmd(entradas, salida, op):
    producidos = []
    for origen in entradas:
        destino = salida / f"{origen.stem}.cmd"
        _pdf_tools().renombrar_extension(str(origen), ".cmd", str(destino), log=_mudo)
        producidos.append(destino)
    return producidos, f"{len(producidos)} archivo(s) con extensión .cmd (mismo contenido)."


_PAGINAS_AYUDA = "Ej. 1-3, 5, 8-  (8- = de la 8 al final)"

CATALOGO: tuple[HerramientaPdf, ...] = (
    HerramientaPdf(
        "unir",
        "Unir PDF",
        "🧷",
        "Junta varios PDF (o fotos) en uno solo, en el orden de la lista.",
        acepta=EXT_PDF + EXT_IMAGEN,
        varios=True,
        minimo=2,
        correr=_unir,
    ),
    HerramientaPdf(
        "dividir",
        "Dividir PDF",
        "✂️",
        "Parte el PDF en varios: cada N páginas, o por los rangos que escriba.",
        opciones=(
            OpcionPdf("cada", "Un archivo cada… páginas", "numero", sugerido="1"),
            OpcionPdf(
                "rangos",
                "…o por rangos",
                ayuda="Ej. 1-3, 4-10: sale un archivo por rango (si lo llena, manda sobre «cada»).",
            ),
        ),
        correr=_dividir,
    ),
    HerramientaPdf(
        "comprimir",
        "Comprimir PDF",
        "🗜️",
        "Baja el peso de los escaneos para que el portal los acepte, sin perder páginas.",
        varios=True,
        opciones=(
            OpcionPdf(
                "nivel",
                "Compresión",
                "opcion",
                sugerido="recomendada",
                opciones=(
                    ("recomendada", "Recomendada (150 dpi: se lee e imprime bien)"),
                    ("fuerte", "Fuerte (100 dpi: más liviano, para portales estrictos)"),
                    ("suave", "Suave (200 dpi: casi igual al original)"),
                ),
            ),
        ),
        correr=_comprimir,
    ),
    HerramientaPdf(
        "rotar",
        "Rotar páginas",
        "🔄",
        "Endereza las páginas escaneadas de lado o al revés.",
        opciones=(
            OpcionPdf(
                "grados",
                "Giro",
                "opcion",
                sugerido="90",
                opciones=(
                    ("90", "90° a la derecha"),
                    ("180", "180° (al revés)"),
                    ("270", "90° a la izquierda"),
                ),
            ),
            OpcionPdf("paginas", "Solo estas páginas", ayuda="Vacío = todas. " + _PAGINAS_AYUDA),
        ),
        correr=_rotar,
    ),
    HerramientaPdf(
        "extraer",
        "Sacar páginas",
        "📑",
        "Hace un PDF nuevo solo con las páginas que escriba.",
        opciones=(OpcionPdf("paginas", "Páginas", obligatorio=True, ayuda=_PAGINAS_AYUDA),),
        correr=_extraer,
    ),
    HerramientaPdf(
        "eliminar",
        "Quitar páginas",
        "🗑️",
        "Borra las páginas que escriba y deja el resto.",
        opciones=(
            OpcionPdf("paginas", "Páginas a quitar", obligatorio=True, ayuda=_PAGINAS_AYUDA),
        ),
        correr=_eliminar,
    ),
    HerramientaPdf(
        "ordenar",
        "Ordenar páginas",
        "🔀",
        "Pone las páginas en el orden que escriba.",
        opciones=(
            OpcionPdf(
                "orden",
                "Nuevo orden",
                obligatorio=True,
                ayuda="Ej. 3, 1, 2, 4-10",
            ),
            OpcionPdf(
                "faltantes",
                "Las que no nombre",
                "opcion",
                sugerido="al_final",
                opciones=(("al_final", "Van al final"), ("quitar", "Se quitan")),
            ),
        ),
        correr=_ordenar,
    ),
    HerramientaPdf(
        "numerar",
        "Numerar / foliar",
        "🔢",
        "Escribe el número en cada página: «1 / 12», «Página 1 de 12» o «Folio 1».",
        opciones=(
            OpcionPdf(
                "formato",
                "Cómo",
                "opcion",
                sugerido="n_de_total",
                opciones=(
                    ("n_de_total", "1 / 12"),
                    ("pagina_n_de_total", "Página 1 de 12"),
                    ("folio_n", "Folio 1"),
                ),
            ),
            OpcionPdf(
                "posicion",
                "Dónde",
                "opcion",
                sugerido="abajo_centro",
                opciones=(
                    ("abajo_centro", "Abajo, al centro"),
                    ("abajo_derecha", "Abajo, a la derecha"),
                    ("arriba_derecha", "Arriba, a la derecha"),
                ),
            ),
            OpcionPdf("inicio", "Empezar en", "numero", sugerido="1"),
        ),
        correr=_numerar,
    ),
    HerramientaPdf(
        "marca_agua",
        "Marca de agua",
        "💧",
        "Estampa un texto en diagonal en todas las páginas (COPIA, RADICADO…).",
        opciones=(OpcionPdf("texto", "Texto", obligatorio=True, sugerido="COPIA"),),
        correr=_marca_agua,
    ),
    HerramientaPdf(
        "imagenes_a_pdf",
        "Imágenes → PDF",
        "🖼️",
        "Convierte fotos o escaneos (JPG, PNG) en un PDF, una por página.",
        acepta=EXT_IMAGEN,
        varios=True,
        correr=_imagenes_a_pdf,
    ),
    HerramientaPdf(
        "pdf_a_imagenes",
        "PDF → imágenes",
        "📷",
        "Saca cada página como imagen PNG (para pegar en un correo o un portal).",
        opciones=(
            OpcionPdf(
                "dpi",
                "Calidad",
                "opcion",
                sugerido="150",
                opciones=(
                    ("100", "Liviana (100 dpi)"),
                    ("150", "Normal (150 dpi)"),
                    ("200", "Alta (200 dpi)"),
                ),
            ),
        ),
        correr=_pdf_a_imagenes,
    ),
    HerramientaPdf(
        "proteger",
        "Ponerle clave",
        "🔒",
        "Protege el PDF con clave para mandarlo por correo. La clave no se guarda.",
        opciones=(OpcionPdf("clave", "Clave", "clave", obligatorio=True),),
        correr=_proteger,
    ),
    HerramientaPdf(
        "desbloquear",
        "Quitar clave",
        "🔓",
        "Quita la clave de un PDF (hay que saberla). La clave no se guarda.",
        opciones=(OpcionPdf("clave", "Clave del PDF", "clave"),),
        correr=_desbloquear,
    ),
    HerramientaPdf(
        "censurar",
        "Tachar datos",
        "⬛",
        "Borra de verdad (no solo tapa) los textos que escriba: un documento, un "
        "nombre. Solo en PDF con texto, no en escaneos.",
        opciones=(
            OpcionPdf(
                "textos",
                "Qué tachar",
                "lineas",
                obligatorio=True,
                ayuda="Uno por renglón. Distingue espacios: escríbalo como aparece.",
            ),
        ),
        correr=_censurar,
    ),
    HerramientaPdf(
        "reparar",
        "Reparar PDF",
        "🩹",
        "Reescribe un PDF que el portal rechaza o que abre con errores.",
        correr=_reparar,
    ),
    HerramientaPdf(
        "a_cmd",
        "PDF → .cmd",
        "🔁",
        "El truco de los portales: el mismo PDF con extensión .cmd.",
        varios=True,
        correr=_a_cmd,
    ),
)

_POR_ID = {h.id: h for h in CATALOGO}


def catalogo() -> list[dict[str, Any]]:
    return [h.como_dict() for h in CATALOGO]


def obtener(herramienta_id: str) -> HerramientaPdf | None:
    return _POR_ID.get(herramienta_id)


# ─── El que corre ────────────────────────────────────────────────────────


@dataclass
class Resultado:
    archivos: list[tuple[str, bytes]]
    mensaje: str
    segundos: float
    paginas_entrada: int


def _nombre_seguro(nombre: str, usados: set[str]) -> str:
    """Solo el nombre (nunca una ruta), sin caracteres raros y sin repetir."""
    base = Path((nombre or "archivo").replace("\\", "/")).name
    base = re.sub(r"[^\w.\- ()áéíóúÁÉÍÓÚñÑ]", "_", base).strip(" .") or "archivo"
    raiz, ext = Path(base).stem[:120], Path(base).suffix.lower()
    candidato, n = f"{raiz}{ext}", 1
    while candidato.lower() in usados:
        n += 1
        candidato = f"{raiz} ({n}){ext}"
    usados.add(candidato.lower())
    return candidato


def info(contenido: bytes) -> dict[str, Any]:
    """Páginas, clave y si trae texto: lo que la pantalla muestra al elegirlo."""
    fitz = _fitz()
    try:
        doc = fitz.open(stream=contenido, filetype="pdf")
    except Exception as e:
        raise ErrorHerramienta(f"No se pudo abrir como PDF: {type(e).__name__}")
    with doc:
        cifrado = bool(doc.needs_pass)
        con_texto = False
        if not cifrado:
            for pagina in doc.pages(0, min(doc.page_count, 3)):
                if pagina.get_text().strip():
                    con_texto = True
                    break
        return {
            "paginas": doc.page_count,
            "cifrado": cifrado,
            "con_texto": con_texto,
            "bytes": len(contenido),
        }


def ejecutar(
    herramienta_id: str, archivos: list[tuple[str, bytes]], opciones: dict[str, str] | None
) -> Resultado:
    """Corre la herramienta en una carpeta temporal que se borra al final."""
    h = obtener(herramienta_id)
    if h is None:
        raise ErrorHerramienta(f"No existe la herramienta «{herramienta_id}».")
    opciones = {str(k): str(v) for k, v in (opciones or {}).items()}
    if not archivos:
        raise ErrorHerramienta("No llegó ningún archivo.")
    if len(archivos) < h.minimo:
        raise ErrorHerramienta(f"«{h.nombre}» necesita al menos {h.minimo} archivos.")
    if not h.varios and len(archivos) > 1:
        raise ErrorHerramienta(f"«{h.nombre}» trabaja con un archivo a la vez.")
    if len(archivos) > MAX_ARCHIVOS:
        raise ErrorHerramienta(f"Máximo {MAX_ARCHIVOS} archivos por vez.")
    total = sum(len(b) for _, b in archivos)
    if total > MAX_BYTES:
        raise ErrorHerramienta(
            f"Entre todos pesan {total / 1048576:.0f} MB y el máximo es {MAX_BYTES // 1048576} MB."
        )
    for nombre, datos in archivos:
        ext = Path(nombre or "").suffix.lower()
        if ext not in h.acepta:
            raise ErrorHerramienta(
                f"«{nombre}»: esta herramienta recibe {', '.join(h.acepta)} y llegó «{ext or 'sin extensión'}»."
            )
        if not datos:
            raise ErrorHerramienta(f"«{nombre}» llegó vacío.")
    for o in h.opciones:
        if o.obligatorio and not (opciones.get(o.nombre) or "").strip():
            raise ErrorHerramienta(f"Falta «{o.etiqueta}».")

    fitz = _fitz()
    inicio = time.monotonic()
    trabajo = Path(tempfile.mkdtemp(prefix="sinac_pdf_"))
    try:
        entrada = trabajo / "entrada"
        salida = trabajo / "salida"
        entrada.mkdir()
        salida.mkdir()
        usados: set[str] = set()
        rutas, paginas = [], 0
        for nombre, datos in archivos:
            ruta = entrada / _nombre_seguro(nombre, usados)
            ruta.write_bytes(datos)
            rutas.append(ruta)
            if ruta.suffix.lower() in EXT_PDF:
                try:
                    with fitz.open(str(ruta)) as doc:
                        if doc.needs_pass and h.id != "desbloquear":
                            raise ErrorHerramienta(
                                f"«{nombre}» tiene clave: quítesela primero con «Quitar clave»."
                            )
                        paginas += doc.page_count
                except ErrorHerramienta:
                    raise
                except Exception:
                    raise ErrorHerramienta(f"«{nombre}» no abre como PDF: puede estar dañado.")
        if paginas > MAX_PAGINAS:
            raise ErrorHerramienta(f"Son {paginas} páginas; el máximo por vez es {MAX_PAGINAS}.")

        try:
            producidos, mensaje = h.correr(rutas, salida, opciones)
        except ErrorHerramienta:
            raise
        except ValueError as e:  # las de la caja ya vienen en español claro
            raise ErrorHerramienta(str(e))
        except Exception as e:
            raise ErrorHerramienta(f"No se pudo procesar: {type(e).__name__}: {e}") from e

        leidos = [(p.name, p.read_bytes()) for p in producidos if p.is_file()]
        if not leidos:
            raise ErrorHerramienta("La herramienta no produjo ningún archivo.")
        return Resultado(
            archivos=leidos,
            mensaje=mensaje,
            segundos=time.monotonic() - inicio,
            paginas_entrada=paginas,
        )
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)
