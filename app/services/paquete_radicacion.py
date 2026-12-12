"""«Preparar paquete de radicación» (17-11-2026, RF-17).

Yesid, 17-11-2026: «Cuando seleccione una factura o un grupo de facturas, debe
poder solicitar: Preparar paquete de radicación». El motor debe localizar los
documentos, ver cuáles existen, cuáles faltan y cuáles están mal nombrados,
clasificarlos, comprobar que son de la factura, buscar duplicados, organizarlos
«conforme a la estructura exigida», generar «un ZIP descargable cuando
corresponda», «un índice de documentos» y «un informe de validación». Con tres
condiciones: «No debe marcar como completo un paquete que tenga documentos
obligatorios pendientes», «Tampoco debe modificar ni eliminar los archivos
originales» y «No inventes estructuras documentales. Revisa primero los
instructivos».

No es una herramienta nueva para lo que ya existía:
- la revisión, documento por documento, es `asistente_radicacion.detalle`;
- la copia organizada, sin tocar los originales, es
  `armar_paquete.armar_factura` (el paso 2 de «Radicar facturas nuevas»): la
  misma carpeta `<ENTIDAD>\\<fecha>\\HUS…`, que después se ve en el paso 3;
- lo que pide cada entidad sale de `app/data/instructivos_radicacion.json`: lo
  que dicen los instructivos de las radicadoras, con el renglón del que sale.

Lo que este módulo agrega, siempre sobre la COPIA:
1. deja por fuera lo que se comprobó que no va (el repetido y el archivo que
   dice ser de otra factura), y lo anota con su motivo;
2. corrige la forma del nombre de los soportes que ya traen su abreviatura del
   Anexo Técnico 2, y aplica lo que el instructivo de la entidad dice con todas
   las letras: cómo se llama el PDF de la factura, las extensiones en minúscula
   y el nombre del comprimido;
3. vuelve a revisar la carpeta ya organizada (VERIFICAR): el estado del paquete
   sale de lo que quedó en ella, no de lo que había en Y:;
4. escribe la validación y el índice (original → organizado) en un Excel, y
   arma el comprimido cuando al paquete no le falta nada obligatorio.

Nada se envía a ninguna entidad.
"""

from __future__ import annotations

import io
import json
import logging
import os
import re
import tempfile
import threading
import time
import zipfile
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Callable, Iterable, Optional

from app.core import carpetas_del_servidor
from app.services import armar_paquete as ap
from app.services import asistente_radicacion as asi
from app.services import informe_radicacion_y as inf
from app.services import radicar_facturas as rf
from app.services.tramos import _NO_EXISTE

logger = logging.getLogger("motor_glosas.paquete_radicacion")

ARCHIVO_DE_REGLAS = Path(__file__).resolve().parents[1] / "data" / "instructivos_radicacion.json"
#: Los comprimidos van aparte de la carpeta de cada factura, en la del día.
CARPETA_ZIP = "ZIP"
PREFIJO_VALIDACION = "VALIDACION_"
#: Cuántas facturas se preparan de una vez.
TOPE_FACTURAS = 100
#: Lo más que pesa un «bajar todo».
TOPE_LOTE = 500 * 1024 * 1024
#: La factura de la que no se armó nada, con su porqué.
NO_SE_PREPARO = "NO SE PREPARÓ"
#: Cómo se hizo: se copió de Y:, o se revisó la carpeta que ya estaba.
ARMADO_DE_Y = "ARMADO DE Y:"
REVISADO_COMO_ESTABA = "REVISADO COMO ESTABA"
#: Las abreviaturas con que se nombra el PDF de la factura (`inf.CONVENCIONES`
#: y las que piden los instructivos).
_FACTURA_PDF = ("FEV", "FVS", "FAC", "FV", "FDE")
#: Lo que no es un soporte: se carga aparte en casi todos los portales.
_NO_SON_SOPORTES = {"XML", "RIPS", "RIPS TXT", "CUV", "COMPRIMIDO"}
SIN_REGLA = (
    "Esta entidad no tiene instructivo cargado en el motor: el paquete es la carpeta de la "
    "factura, con los nombres del Anexo Técnico 2."
)
A_MANO = "Agregado a mano en la carpeta del paquete"


# ── Lo que pide cada entidad ────────────────────────────────────────────────


@lru_cache(maxsize=1)
def reglas() -> tuple[dict, ...]:
    """Las reglas de los instructivos. Vacío si el archivo no se puede leer:
    entonces ningún paquete lleva reglas de entidad, y la validación lo dice."""
    try:
        datos = json.loads(ARCHIVO_DE_REGLAS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        logger.exception("[PAQUETE] no se pudo leer %s", ARCHIVO_DE_REGLAS)
        return ()
    return tuple(datos.get("entidades") or [])


def regla_de(entidad: str, nit: str = "") -> Optional[dict]:
    """El instructivo de esa entidad: por el NIT; sin NIT, por el nombre exacto.
    Nunca por un nombre parecido: una regla de otra entidad daña el paquete."""
    nit9 = re.sub(r"\D", "", str(nit or ""))[:9]
    if len(nit9) == 9:
        for r in reglas():
            if nit9 in (r.get("nits") or []):
                return r
    clave = inf.clave_entidad(entidad or "")
    if clave:
        for r in reglas():
            if clave in {inf.clave_entidad(n) for n in r.get("nombres") or []}:
                return r
    return None


def _con_numero(texto: str, clave: str) -> str:
    return texto.replace("{numero}", clave).replace("{nit_hus}", inf.NIT_HUS)


def _regla_para_mostrar(regla: Optional[dict], clave: str) -> Optional[dict]:
    if not regla:
        return None
    return {
        "entidad": regla.get("entidad", ""),
        "instructivo": regla.get("instructivo", ""),
        "dice": list(regla.get("dice") or []),
        "a_mano": list(regla.get("a_mano") or []),
        "por_confirmar": [_con_numero(t, clave) for t in regla.get("por_confirmar") or []],
    }


# ── La copia organizada ─────────────────────────────────────────────────────


class _UnaCarpeta:
    """El «índice» de una sola carpeta, para revisar el paquete ya organizado
    con la misma función que revisa la factura en Y: (`asi.detalle`)."""

    _construyendo = False

    def __init__(self, carpeta: Path, raiz: Path):
        self.carpeta, self.raiz = carpeta, raiz

    def lookup(self, _factura: str, auto_rebuild: bool = True) -> list[dict]:
        try:
            return [
                {"ruta": str(p), "nombre_archivo": p.name, "tamano_kb": p.stat().st_size // 1024}
                for p in sorted(self.carpeta.iterdir())
                if p.is_file()
            ]
        except OSError:
            return []


def _revisar_la_copia(
    carpeta: Path, clave: str, origen: Optional[Path], validos: Optional[dict] = None
) -> dict:
    return asi.detalle(
        f"HUS{clave}",
        indexer=_UnaCarpeta(carpeta, carpeta.parent),
        origen=origen,
        nombres_validos=validos,
        es_una_copia=True,
    )


def _renombrar(carpeta: Path, antes: str, despues: str) -> bool:
    """Le cambia el nombre a un archivo de la COPIA. False si el nombre nuevo
    ya lo tiene otro archivo: nunca uno tapa a otro."""
    if antes == despues:
        return True
    origen, destino = carpeta / antes, carpeta / despues
    if destino.exists() and not os.path.samefile(origen, destino):
        return False
    origen.rename(destino)
    return True


def _se_corrige_solo(d: dict, clave: str) -> bool:
    """¿Se le puede corregir el nombre sin que nadie lo confirme? Solo cuando
    la abreviatura del Anexo Técnico 2 ya la trae el archivo y lo que está mal
    es la forma (el NIT, los espacios, el número). Lo que es una pista —por el
    nombre o por el contenido— lo confirma una persona."""
    return (
        d["estado"] == asi.MAL_NOMBRADO
        and d["tipo"] in inf.CODIGOS_ANEXO_2
        and bool(d["nombre_esperado"])
        and not (asi._numeros_en(d["nombre"]) - {clave})
    )


def corregir_nombres(carpeta: Path, documentos: Iterable[dict], clave: str) -> dict:
    """Corrige en la COPIA la forma del nombre de los soportes que ya traen su
    abreviatura. Devuelve `cambios` (antes → después) y `avisos`."""
    cambios: list[dict] = []
    avisos: list[str] = []
    for d in documentos:
        if not _se_corrige_solo(d, clave):
            continue
        if _renombrar(carpeta, d["nombre"], d["nombre_esperado"]):
            cambios.append(
                {
                    "antes": d["nombre"],
                    "despues": d["nombre_esperado"],
                    "por_que": "Anexo Técnico 2 de la Res. 2284 de 2023: el soporte se llama "
                    "ABREVIATURA_NIT_FACTURA.pdf. La abreviatura es la que el archivo ya traía.",
                }
            )
        else:
            avisos.append(
                f"{d['nombre']} debería llamarse {d['nombre_esperado']}, pero ya hay un archivo "
                "con ese nombre. Quedaron los dos: mire cuál sirve."
            )
    return {"cambios": cambios, "avisos": avisos}


def aplicar_regla(carpeta: Path, clave: str, regla: Optional[dict], del_zip: Iterable[str]) -> dict:
    """Aplica en la copia lo que el instructivo dice con todas las letras.

    Devuelve `cambios` (antes → después), `avisos` (lo que no se pudo hacer y
    queda para una persona) y `factura_pdf`: el PDF de la factura, si quedó
    con el nombre que pide la entidad. `del_zip`: los archivos que salieron del
    ZIP de la factura; ahí, `HUS….pdf` es la factura (RF-09)."""
    cambios: list[dict] = []
    avisos: list[str] = []
    factura_pdf = ""
    if not regla:
        return {"cambios": cambios, "avisos": avisos, "factura_pdf": factura_pdf}
    quien = f"Instructivo de {regla['entidad']}"
    if regla.get("extensiones_en_minuscula"):
        for p in sorted(carpeta.iterdir()):
            if not p.is_file() or inf.es_del_sistema(p.name) or p.suffix == p.suffix.lower():
                continue
            nuevo = p.stem + p.suffix.lower()
            if _renombrar(carpeta, p.name, nuevo):
                cambios.append(
                    {
                        "antes": p.name,
                        "despues": nuevo,
                        "por_que": f"{quien}: no recibe extensiones en mayúscula.",
                    }
                )
            else:
                avisos.append(
                    f"{p.name}: la extensión va en minúscula, pero ya hay un {nuevo}. Quedaron "
                    "los dos: mire cuál sirve."
                )
    como = (regla.get("pdf_de_la_factura") or "").strip()
    if como:
        solo = f"HUS{clave}.pdf"
        destino = solo if como == "solo_numero" else f"{como}_{inf.NIT_HUS}_HUS{clave}.pdf"
        del_zip = {str(n).lower() for n in del_zip}
        pdfs = [p.name for p in sorted(carpeta.iterdir()) if p.suffix.lower() == ".pdf"]
        con_abreviatura = [
            n for n in pdfs if "_" in n and n.split("_")[0].strip().upper() in _FACTURA_PDF
        ]
        # La factura: el PDF que trae su abreviatura; si no hay, el HUS….pdf que
        # salió del ZIP de la factura. Un HUS….pdf suelto de Y: no se toca: no
        # se sabe si es la factura o la historia clínica (P-170).
        candidatos = con_abreviatura or [
            n for n in pdfs if n.lower() == solo.lower() and n.lower() in del_zip
        ]
        ya_esta = any(n == destino for n in pdfs)
        if candidatos == [destino]:
            factura_pdf = destino
        elif len(candidatos) == 1:
            if _renombrar(carpeta, candidatos[0], destino):
                factura_pdf = destino
                cambios.append(
                    {
                        "antes": candidatos[0],
                        "despues": destino,
                        "por_que": f"{quien}: así se llama el PDF de la factura.",
                    }
                )
            else:
                avisos.append(
                    f"El PDF de la factura debe llamarse {destino}, pero ya hay otro archivo con "
                    f"ese nombre: {candidatos[0]} quedó como estaba. Mire cuál es la factura."
                )
        elif len(candidatos) > 1:
            avisos.append(
                f"La entidad pide el PDF de la factura como {destino}, y hay {len(candidatos)} "
                f"que parecen la factura ({', '.join(candidatos)}): no se renombró ninguno."
            )
        elif not candidatos and not ya_esta:
            avisos.append(
                f"La entidad pide el PDF de la factura como {destino}. En el paquete no hay uno "
                "que el motor pueda reconocer como la factura: nómbrelo a mano."
            )
    return {"cambios": cambios, "avisos": avisos, "factura_pdf": factura_pdf}


def lo_que_lleva(documentos: Iterable[dict], lleva: str) -> list[str]:
    """Los archivos del paquete que van en el comprimido, según el instructivo:
    «pdf» (solo los soportes en PDF), «soportes» (todo menos el XML, el RIPS y
    el CUV, que se cargan aparte) o «todo»."""
    nombres = []
    for d in documentos:
        if lleva == "pdf" and not d["nombre"].lower().endswith(".pdf"):
            continue
        if lleva == "soportes" and d["tipo"] in _NO_SON_SOPORTES:
            continue
        nombres.append(d["nombre"])
    return sorted(nombres, key=str.upper)


def hacer_zip(carpeta: Path, destino: Path, nombres: Iterable[str]) -> list[str]:
    """Comprime «desde adentro»: los archivos van en la raíz del ZIP, sin la
    carpeta. Devuelve los nombres que metió. Se escribe aparte y se cambia de un
    golpe: nunca queda un ZIP a medias con el nombre bueno."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    provisional = destino.with_name(destino.name + ".armando")
    adentro: list[str] = []
    with zipfile.ZipFile(provisional, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre in nombres:
            ruta = carpeta / nombre
            if ruta.is_file():
                z.write(ruta, nombre)
                adentro.append(nombre)
    os.replace(provisional, destino)
    return adentro


# ── La validación y el índice, en un Excel que se explica solo ──────────────


def _escribir_validacion(ruta: Path, r: dict) -> None:
    """Deja el Excel de un paquete: la validación, el índice de documentos
    (cómo quedó cada archivo y de dónde salió), lo que no se copió y el LEAME."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    libro = Workbook()
    negrita = Font(bold=True)
    arriba = Alignment(wrap_text=True, vertical="top")

    def encabezar(hoja, titulos: list[str], anchos: list[int]) -> None:
        hoja.append(titulos)
        for c in hoja[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F4E79")
            c.alignment = Alignment(wrap_text=True, vertical="center")
        for i, ancho in enumerate(anchos):
            hoja.column_dimensions[chr(ord("A") + i)].width = ancho
        hoja.freeze_panes = "A2"

    hoja = libro.active
    hoja.title = "VALIDACION"
    hoja.column_dimensions["A"].width = 34
    hoja.column_dimensions["B"].width = 120

    def renglon(que: str, valor) -> None:
        hoja.append([que, valor])
        hoja.cell(hoja.max_row, 1).font = negrita
        hoja.cell(hoja.max_row, 1).alignment = arriba
        hoja.cell(hoja.max_row, 2).alignment = arriba

    def titulo(texto: str) -> None:
        hoja.append([])
        hoja.append([texto])
        hoja.cell(hoja.max_row, 1).font = Font(bold=True, color="1F4E79", size=12)

    renglon("Factura", r["factura"])
    renglon("Entidad", r["entidad"])
    renglon("Estado del paquete", r["estado"])
    renglon("Preparado el", r["preparado_en"].replace("T", " "))
    renglon("Lo pidió", r.get("pedido_por") or "")
    renglon("Cómo se hizo", r["como_texto"])
    renglon("Carpeta del paquete", r["carpeta"])
    titulo("Lo que está pendiente")
    for texto in r["pendiente"] or [
        "Nada: tiene el XML, el RIPS y el CUV, y ningún documento quedó para revisar."
    ]:
        renglon("", texto)
    if r["avisos"]:
        titulo("Para tener en cuenta")
        for texto in r["avisos"]:
            renglon("", texto)
    titulo("Lo que la norma exige siempre")
    for o in r["obligatorios"]:
        renglon(o["que"], " · ".join(x for x in (o["estado"], o["archivo"], o["detalle"]) if x))
    titulo("Lo que pide la entidad")
    regla = r.get("instructivo")
    if not regla:
        renglon("", SIN_REGLA)
    else:
        renglon("Instructivo", f"{regla['entidad']} ({regla['instructivo']})")
        for texto in regla["dice"]:
            renglon("Dice", f"«{texto}»")
        for texto in regla["a_mano"]:
            renglon("Se hace a mano", texto)
        for texto in regla["por_confirmar"]:
            renglon("Por confirmar", texto)
    titulo("Lo que el motor cambió en la copia")
    for c in r["cambios"]:
        renglon(c["antes"], f"Quedó como {c['despues']}. {c['por_que']}")
    if not r["cambios"]:
        renglon("", "Ningún nombre: los archivos quedaron como venían.")
    titulo("El comprimido")
    z = r["zip"]
    if z:
        renglon("Archivo", z["nombre"])
        renglon("Trae", f"{len(z['archivos'])} archivo(s): " + ", ".join(z["archivos"]))
        renglon("Cómo se armó", z["nota"])
    else:
        renglon("", r["sin_zip"])
    titulo("Qué no mira el motor")
    renglon(
        "",
        "Cuáles soportes médicos le tocan a esta factura según el servicio que se prestó, ni lo "
        "que dice cada PDF por dentro. Eso lo revisa quien radica.",
    )

    docs = libro.create_sheet("DOCUMENTOS")
    encabezar(
        docs,
        [
            "N°",
            "En el paquete se llama",
            "Qué es",
            "Estado",
            "Por qué",
            "En el origen se llamaba",
            "De dónde salió",
            "Ruta del original",
            "Va en el comprimido",
            "Peso (bytes)",
        ],
        [5, 44, 16, 20, 70, 44, 18, 90, 14, 12],
    )
    for i, d in enumerate(r["documentos"], 1):
        docs.append(
            [
                i,
                d["nombre"],
                d["tipo"],
                d["estado"],
                d["por_que"],
                d["original"],
                d["origen"],
                d["ruta_original"],
                "SÍ" if d["en_el_zip"] else "NO",
                d["tamano"],
            ]
        )
        docs.cell(docs.max_row, 5).alignment = arriba
    fuera = libro.create_sheet("NO_SE_COPIARON")
    encabezar(fuera, ["Archivo", "De dónde", "Por qué no va en el paquete"], [46, 90, 90])
    for x in r["no_copiados"]:
        fuera.append([x["nombre"], x["origen"], x["motivo"]])
    leame = libro.create_sheet("LEAME")
    leame.column_dimensions["A"].width = 140
    for linea in (
        f"Qué es: la validación del paquete de radicación de la factura {r['factura']}.",
        "De dónde sale: de «Radicación y plazos» → «Preparar paquete de radicación», en la "
        "página del Motor de Glosas.",
        "Hoja VALIDACION: el estado del paquete, lo pendiente, lo que la norma exige siempre, "
        "lo que pide la entidad según su instructivo y lo que el motor cambió en la copia.",
        "Hoja DOCUMENTOS: el índice. Cada archivo del paquete, cómo se llamaba en el origen y "
        "en qué ruta está el original.",
        "Hoja NO_SE_COPIARON: lo que se dejó por fuera del paquete, y por qué.",
        "COMPLETO quiere decir que tiene el XML, el RIPS y el CUV de esta factura y que ningún "
        "documento quedó para revisar. No quiere decir que estén todos los soportes médicos: "
        "eso lo mira quien radica.",
        "Los originales no se tocaron: el paquete es una copia. Nada se envió a ninguna entidad.",
        f"Este archivo es del hospital (carpeta «{ap.CARPETA_DEL_MOTOR}»): no se sube a la entidad.",
    ):
        leame.append([linea])
    ruta.parent.mkdir(parents=True, exist_ok=True)
    provisional = ruta.with_name(ruta.name + ".tmp")
    libro.save(provisional)
    os.replace(provisional, ruta)


# ── Preparar el paquete de una factura ──────────────────────────────────────


def nombre_del_paquete(clave: str) -> str:
    return ap.sanitizar(f"HUS{clave}", "SIN_NUMERO")


def _ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _no_se_preparo(base: dict, por_que: str, estado: str = NO_SE_PREPARO) -> dict:
    return base | {
        "estado": estado,
        "pendiente": [por_que],
        "avisos": [],
        "como": "",
        "como_texto": "",
        "carpeta": "",
        "dia": "",
        "zip": None,
        "sin_zip": "",
        "validacion": "",
        "instructivo": None,
        "cambios": [],
        "documentos": [],
        "no_copiados": [],
        "obligatorios": [],
    }


def paquete_de(clave: str, entidad: str, paquetes: ap.Paquetes) -> Optional[tuple[Path, str]]:
    """(carpeta del día, nombre de la carpeta) del paquete más nuevo de esa
    factura, o None. Los armados antes del 10-11-2026, que guardaban lo anotado
    dentro de la carpeta de la factura, no cuentan: se arman de nuevo."""
    for dia in reversed(paquetes.dias_de(entidad)):
        nombres, claves = ap._armados_del_dia(dia)
        if clave not in claves:
            continue
        for nombre in nombres:
            if ap.clave_factura(nombre) == clave and ap._ruta_manifiesto(dia, nombre).is_file():
                return dia, nombre
    return None


def _tocado_a_mano(carpeta: Path, manifiesto: dict, anotado_en: Optional[float] = None) -> bool:
    """¿La carpeta del paquete tiene algo distinto de lo que el motor anotó?
    Un archivo de más, de menos, con otro nombre o con otro peso; una
    subcarpeta; o un archivo guardado después de la última vez que el motor
    anotó el paquete (`anotado_en`: alguien lo cambió por dentro sin cambiarle
    el peso). Ante la duda, sí: un paquete tocado no se vuelve a armar solo.
    Lo que Windows deja en cualquier carpeta (Thumbs.db) no cuenta."""
    anotado = {str(a.get("nombre")): a.get("bytes") for a in manifiesto.get("archivos") or []}
    real: dict[str, int] = {}
    try:
        for p in carpeta.iterdir():
            if p.is_dir():
                return True
            if inf.es_del_sistema(p.name):
                continue
            datos = p.stat()
            if anotado_en is not None and datos.st_mtime > anotado_en + 2:
                return True
            real[p.name] = datos.st_size
    except OSError:
        return True
    if set(anotado) != set(real):
        return True
    return any(peso is not None and peso != real[n] for n, peso in anotado.items())


def _anotado_en(dia: Path, nombre: str) -> Optional[float]:
    """Cuándo escribió el motor por última vez lo anotado de ese paquete."""
    try:
        return ap._ruta_manifiesto(dia, nombre).stat().st_mtime
    except OSError:
        return None


def _por_que_no_va(d: dict) -> str:
    """Por qué un archivo no va en el paquete, o «» si sí va. Solo lo que se
    comprobó: el repetido (se comparó por dentro), el que por dentro dice ser de
    otra factura y el que trae en el nombre el número de otra factura."""
    if d["estado"] == asi.DUPLICADO:
        # De todo el porqué, lo que importa aquí es de cuál es copia.
        cual = d["por_que"][max(0, d["por_que"].find("Tiene el mismo contenido")) :]
        return "Está repetido. " + cual
    if d["contenido_de_esta_factura"] == "NO":
        return "Por dentro dice que es de otra factura. " + d["por_que"]
    if d.get("nombre_de_otra"):
        return (
            f"Por el nombre es de la {d['nombre_de_otra']}, que es otra factura del informe: "
            "puede ser un archivo de ella guardado aquí por error."
        )
    return ""


def _del_informe(informe: dict, hoy: date) -> tuple[list[str], list[str]]:
    """Lo que el informe sabe de la factura y hay que tener a la vista antes de
    radicarla: (lo que pide una decisión, lo que es solo un aviso)."""
    decisiones: list[str] = []
    avisos: list[str] = []
    if informe.get("estado") == inf.ESTADO_RADICADA:
        avisos.append(
            "El informe dice que esta factura ya está radicada"
            + (f" (envío {informe['envio']})" if informe.get("envio") else "")
            + ". Este paquete es una copia nueva: no cambia lo que ya se radicó."
        )
        return decisiones, avisos
    if informe.get("estado") == inf.ESTADO_CON_INCONVENIENTES:
        decisiones.append(
            "Está en «Con inconvenientes»: quiere decir que le falta un soporte médico. "
            "Confírmelo antes de radicarla."
        )
    desde = inf._fecha_de_texto(informe.get("f_factura"))
    if desde is None:
        decisiones.append(
            "No se sabe la fecha de la factura: confirme que no pasaron "
            f"{inf.PLAZO_DIAS_HABILES} días hábiles antes de radicarla."
        )
    else:
        dias = inf._dias_habiles(desde, hoy)
        if dias is not None and dias > inf.PLAZO_DIAS_HABILES:
            decisiones.append(
                f"Pasaron {dias} días hábiles desde la factura ({desde:%d/%m/%Y}): la entidad "
                f"la puede devolver por DE56 (más de {inf.PLAZO_DIAS_HABILES} días hábiles). "
                "Decida si se radica."
            )
    return decisiones, avisos


def _ruta_igual(ruta: object) -> str:
    """La ruta, para compararla con otra: sin depender de si trae barras de un
    lado o del otro, ni (en Windows) de las mayúsculas."""
    return os.path.normcase(os.path.normpath(str(ruta)))


def _quitar(ruta: Path) -> bool:
    """Quita un archivo que el motor mismo dejó. False si no se pudo (lo más
    común: alguien lo tiene abierto): eso no detiene la preparación."""
    try:
        ruta.unlink(missing_ok=True)
        return True
    except OSError as e:
        logger.warning("[PAQUETE] no se pudo quitar %s: %s", ruta, e)
        return False


def _frase(texto: str) -> str:
    texto = str(texto).removeprefix(f"{ap.REVISAR}:").strip()
    texto = texto[:1].upper() + texto[1:]
    return texto if texto[-1:] in ".:;?!" else texto + "."


#: Lo que `_preparar_factura_el_paquete_y_su_indice` le devuelve a `preparar_factura`.
_SALIDAS_DE_PREPARAR_FACTURA_1 = ("resultado",)


def _preparar_factura_el_paquete_y_su_indice(
    *,
    anotados,
    anterior,
    avisos,
    base,
    carpeta,
    carpeta_zip,
    clave,
    de_esta_vez,
    estado,
    final,
    m,
    nombre_zip,
    pedido_por,
    pendiente,
    propios,
    regla,
    regla_zip,
    a=_NO_EXISTE,
    como=_NO_EXISTE,
    como_texto=_NO_EXISTE,
    d=_NO_EXISTE,
    destino_dia=_NO_EXISTE,
    e=_NO_EXISTE,
    nombre=_NO_EXISTE,
) -> dict:
    """Preparar una factura para radicar, 1 de 1: el zip del paquete, el índice de cada
    archivo con su original, la validación y lo anotado del paquete.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `preparar_factura`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `preparar_factura` lee después.
    """
    # Lo que no existía en `preparar_factura` tampoco existe aquí.
    if a is _NO_EXISTE:
        del a
    if como is _NO_EXISTE:
        del como
    if como_texto is _NO_EXISTE:
        del como_texto
    if d is _NO_EXISTE:
        del d
    if destino_dia is _NO_EXISTE:
        del destino_dia
    if e is _NO_EXISTE:
        del e
    if nombre is _NO_EXISTE:
        del nombre
    if anterior and anterior != nombre_zip:
        _quitar(carpeta_zip / Path(anterior).name)
    zip_info, sin_zip, adentro = None, "", []
    if estado in (asi.PAQUETE_COMPLETO, asi.PAQUETE_PARA_REVISAR):
        if regla_zip:
            nota = f"Con el nombre y el contenido que pide {regla['entidad']} en su instructivo."
        elif regla:
            nota = (
                "Es para bajar el paquete: esta entidad no pide un comprimido por factura. Mire "
                "«Se hace a mano»."
            )
        else:
            nota = "Es para bajar el paquete: " + SIN_REGLA[:1].lower() + SIN_REGLA[1:]
        if estado == asi.PAQUETE_PARA_REVISAR:
            nota += " Antes de subirlo, mire lo pendiente."
        lleva = (regla_zip or {}).get("lleva") or "todo"
        try:
            adentro = hacer_zip(
                carpeta, carpeta_zip / nombre_zip, lo_que_lleva(final["documentos"], lleva)
            )
        except OSError as e:
            # Lo más común: alguien tiene abierto el comprimido de la vez pasada.
            logger.warning("[PAQUETE] no se pudo escribir %s: %s", nombre_zip, e)
            sin_zip = (
                f"No se pudo guardar el comprimido {nombre_zip} ({e.strerror or e}). Si lo "
                "tiene abierto, ciérrelo y vuelva a preparar el paquete."
            )
        else:
            zip_info = {
                "nombre": nombre_zip,
                "archivos": adentro,
                "como_lo_pide_la_entidad": bool(regla_zip),
                "nota": nota,
            }
    else:
        sin_zip = (
            "No se armó el comprimido: al paquete le falta algo obligatorio. Cuando lo tenga, "
            "vuelva a prepararlo."
        )
        if not _quitar(carpeta_zip / nombre_zip):
            sin_zip += (
                f" El comprimido de la vez pasada ({nombre_zip}) no se pudo quitar: si lo tiene "
                "abierto, ciérrelo. Ya no vale."
            )
    # 6. El índice: cada archivo del paquete, con su original.
    documentos = []
    for d in final["documentos"]:
        a = anotados.get(d["nombre"])
        cambio = de_esta_vez.get(d["nombre"])
        documentos.append(
            {
                "nombre": d["nombre"],
                "tipo": d["tipo"],
                "que_es": d["que_es"],
                "estado": d["estado"],
                "por_que": d["por_que"],
                "nombre_esperado": d["nombre_esperado"],
                "como_se_propone": d["como_se_propone"],
                "original": (
                    (a.get("antes") or a["nombre"]) if a else (cambio["antes"] if cambio else "")
                ),
                "origen": a.get("origen", "") if a else A_MANO,
                "ruta_original": a.get("de", "") if a else "",
                "en_el_zip": d["nombre"] in adentro,
                "tamano": d["tamano"],
            }
        )
    cambios = [
        {"antes": a["antes"], "despues": a["nombre"], "por_que": a.get("cambio", "")}
        for a in anotados.values()
        if a.get("antes") and a["antes"] != a["nombre"]
    ] + [c for c in de_esta_vez.values() if c["despues"] not in anotados]
    validacion = f"{PREFIJO_VALIDACION}{nombre}.xlsx"
    resultado = base | {
        "estado": estado,
        "pendiente": pendiente,
        "avisos": avisos,
        "como": como,
        "como_texto": como_texto,
        "carpeta": str(carpeta),
        "dia": destino_dia.name,
        "zip": zip_info,
        "sin_zip": sin_zip,
        "validacion": validacion,
        "instructivo": _regla_para_mostrar(regla, clave),
        "cambios": sorted(cambios, key=lambda c: c["despues"].upper()),
        "documentos": documentos,
        "no_copiados": [
            {
                "nombre": str(o.get("nombre") or ""),
                "origen": str(o.get("de") or o.get("origen") or ""),
                "motivo": str(o.get("motivo") or ""),
            }
            for o in m.get("omitidos") or []
        ],
        "obligatorios": final["obligatorios"],
    }
    try:
        _escribir_validacion(destino_dia / ap.CARPETA_DEL_MOTOR / validacion, resultado)
    except OSError as e:
        # Lo más común: alguien la tiene abierta en Excel. El paquete quedó
        # armado; lo que no quedó es su validación en un archivo.
        logger.warning("[PAQUETE] no se pudo escribir %s: %s", validacion, e)
        resultado["avisos"] = avisos + [
            f"No se pudo guardar la validación {validacion} ({e.strerror or e}). Si la tiene "
            "abierta en Excel, ciérrela y vuelva a preparar el paquete."
        ]
        resultado["validacion"] = validacion = ""
    # Lo anotado del paquete dice cómo quedó: así el paso 3 de «Radicar facturas
    # nuevas» no lo muestra como listo si no lo está.
    ap.anotar(
        destino_dia,
        nombre,
        validacion={
            "estado": estado,
            "pendiente": pendiente,
            "avisos": resultado["avisos"],
            "en": base["preparado_en"],
            "por": pedido_por,
            "como": como,
            "archivo": validacion,
            "zip": nombre_zip if zip_info else "",
            "instructivo": (regla or {}).get("id", ""),
        },
        pendiente_de_la_validacion=propios,
    )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_PREPARAR_FACTURA_1}


def preparar_factura(
    numero: str,
    de_nuevo: bool = False,
    marcadas: Iterable[str] = (),
    indexer=None,
    origen: Optional[Path] = None,
    destino: Optional[Path] = None,
    hoy: Optional[date] = None,
    raiz_net22: Optional[str] = None,
    cache: Optional[dict] = None,
    pedido_por: str = "",
    paquetes: Optional[ap.Paquetes] = None,
) -> dict:
    """Prepara el paquete de una factura: la revisa en Y:, arma la copia
    organizada, le corrige lo que se puede corregir, la vuelve a revisar y deja
    la validación y el comprimido. Devuelve lo que quedó.

    Si la factura ya tiene un paquete y alguien le cambió algo a mano, no se
    copia de Y: otra vez: se revisa como está (con `de_nuevo`, sí se arma de
    nuevo). La que el radicador marcó radicada no se toca."""
    clave = inf.clave_factura(numero)
    if not clave:
        raise ValueError(f"«{numero}» no es un número de factura.")
    hoy = hoy or rf.hoy()
    base_destino = destino or ap.carpeta_paquetes()
    raiz_net22 = ap._raiz_net22() if raiz_net22 is None else raiz_net22
    en_y = asi.detalle(f"HUS{clave}", indexer=indexer, origen=origen)
    informe = en_y["del_informe"]
    base = {
        "factura": f"HUS{clave}",
        "clave": clave,
        "entidad": (informe or {}).get("entidad") or "",
        "preparado_en": _ahora(),
        "pedido_por": pedido_por,
    }
    if clave in set(marcadas):
        return _no_se_preparo(
            base,
            "Ya está marcada como radicada en el paso 3 de «Radicar facturas nuevas»: su "
            "paquete no se toca. Si hay que radicarla otra vez, primero quítele la marca.",
        )
    if informe is None:
        return _no_se_preparo(
            base,
            "No está en el último informe: no se sabe de qué entidad es. Oprima «Actualizar el "
            "informe» y vuelva a prepararla.",
        )
    entidad = base["entidad"]
    paquetes = paquetes or ap.Paquetes(base_destino)
    previo = None if de_nuevo else paquete_de(clave, entidad, paquetes)
    anotado = ap.leer_manifiesto(*previo) if previo else None
    # Si lo anotado no se puede leer, no se sabe qué había: ante la duda, el
    # paquete se revisa como está y no se arma encima.
    a_mano = bool(
        previo
        and (
            anotado is None or _tocado_a_mano(previo[0] / previo[1], anotado, _anotado_en(*previo))
        )
    )
    if not a_mano and not en_y["documentos"]:
        # Con los avisos de la lectura: si el motor está recorriendo Y: o no
        # alcanza el servidor, «no hay ningún archivo» es lo que sabía, no lo de hoy.
        return _no_se_preparo(
            base,
            "En Y: no hay ningún archivo con el número de esta factura: no hay con qué armar "
            "el paquete.",
            asi.PAQUETE_SIN_ARCHIVOS,
        ) | {"avisos": list(en_y["avisos"])}
    if not a_mano and en_y["sin_mirar"]:
        # 18-11-2026: con el servidor sin contestar se armaba un paquete vacío,
        # encima del que hubiera de ese día, y decía «en Y: no hay ningún archivo».
        # Con «Armar de nuevo» `previo` va vacío: se pregunta otra vez si tenía.
        tenia = previo or paquete_de(clave, entidad, paquetes)
        return _no_se_preparo(
            base,
            f"{en_y['sin_mirar']} No se armó el paquete"
            + (": el que ya tenía quedó como estaba." if tenia else ".")
            + " Vuelva a prepararlo cuando el servidor conteste.",
        )
    decisiones, avisos = _del_informe(informe, hoy)
    regla = regla_de(entidad, asi.entidad_y_nit(clave, origen)[1])
    if a_mano:
        destino_dia, nombre = previo
        como = REVISADO_COMO_ESTABA
        como_texto = (
            f"Ya estaba armado (carpeta del {destino_dia.name}) y tiene cambios hechos a mano: "
            "se revisó como está, sin volver a copiar de Y:. Para armarlo otra vez desde Y:, y "
            "perder esos cambios, marque «Armar de nuevo»."
        )
    else:
        # 1. La copia organizada: la misma del paso 2 de «Radicar facturas nuevas».
        destino_dia = base_destino / ap.sanitizar(entidad) / hoy.isoformat()
        nombre = nombre_del_paquete(clave)
        como = ARMADO_DE_Y
        como_texto = (
            "Se copió de Y: lo que hay ahora de esta factura. Los originales no se tocaron."
        )
        fuera, rutas = [], []
        for d in en_y["documentos"]:
            motivo = _por_que_no_va(d)
            if motivo:
                fuera.append(
                    {
                        "nombre": d["nombre"],
                        "origen": ap.SUELTO_DE_Y,
                        "motivo": motivo,
                        "de": d["ruta"],
                    }
                )
            else:
                rutas.append(d["ruta"])
        fila = {
            "factura": base["factura"],
            "entidad": entidad,
            "mes": "",
            "valor": informe.get("valor"),
            "f_factura": informe.get("f_factura"),
            "archivos": rutas,
        }
        try:
            ap.armar_factura(fila, destino_dia, raiz_net22, {} if cache is None else cache, True)
        except carpetas_del_servidor.SinServidor as e:
            # El servidor dejó de contestar mientras se copiaba: no quedó nada a medias.
            return _no_se_preparo(base, str(e))
        if fuera:
            ap.anotar(destino_dia, nombre, dejados_fuera=fuera)
    carpeta = destino_dia / nombre
    # 2. Lo que solo se ve con la copia hecha: lo repetido entre carpetas y lo
    #    que venía dentro del ZIP. Solo se quita de una copia recién hecha.
    previa = _revisar_la_copia(carpeta, clave, origen)
    quitados: list[tuple[str, str]] = []
    if not a_mano:
        for d in previa["documentos"]:
            motivo = _por_que_no_va(d)
            if motivo:
                (carpeta / d["nombre"]).unlink(missing_ok=True)
                quitados.append((d["nombre"], motivo))
    # 3. CORREGIR: la forma de los nombres y lo que pide la entidad.
    se_quedan = [d for d in previa["documentos"] if d["nombre"] not in {q[0] for q in quitados}]
    corregidos = corregir_nombres(carpeta, se_quedan, clave)
    m = ap.anotar(destino_dia, nombre, renombres=corregidos["cambios"], quitados=quitados) or {}
    del_zip = [
        a["nombre"]
        for a in m.get("archivos") or []
        if a.get("origen") in (ap.ZIP_DE_Y, ap.ZIP_DE_NET22)
    ]
    hecho = aplicar_regla(carpeta, clave, regla, del_zip)
    m = ap.anotar(destino_dia, nombre, renombres=hecho["cambios"]) or {}
    # La factura en PDF tiene un nombre que el Anexo Técnico 2 no regula: el
    # que le pone Facturación en su ZIP (RF-09) o el que pide la entidad.
    validos: dict[str, str] = {}
    if f"HUS{clave}.pdf".lower() in {n.lower() for n in del_zip}:
        validos[f"HUS{clave}.pdf"] = "La factura en PDF: salió del ZIP de la factura."
    if hecho["factura_pdf"]:
        validos = {
            hecho["factura_pdf"]: "La factura en PDF, con el nombre que pide "
            f"{regla['entidad']} en su instructivo."
        }
    # 4. VERIFICAR: se revisa lo que quedó en la carpeta, no lo que había en Y:.
    final = _revisar_la_copia(carpeta, clave, origen, validos)
    anotados = {a["nombre"]: a for a in m.get("archivos") or []}
    de_esta_vez = {c["despues"]: c for c in corregidos["cambios"] + hecho["cambios"]}
    # Lo que en Y: está en la carpeta de otra factura se copió, pero alguien
    # tiene que confirmar que es de esta: en la copia ya no se nota.
    de_los_copiados = {_ruta_igual(a["de"]) for a in anotados.values() if a.get("de")}
    en_otra_carpeta = [
        f"{d['nombre']}: en Y: está guardado en la carpeta de la {d['en_carpeta_de']}. "
        "Confirme que es de esta factura."
        for d in en_y["documentos"]
        if d.get("en_carpeta_de") and _ruta_igual(d["ruta"]) in de_los_copiados
    ]
    propios = (
        list(final["paquete"]["pendiente"])
        + corregidos["avisos"]
        + hecho["avisos"]
        + en_otra_carpeta
        + decisiones
    )
    del_armado = [
        _frase(x) for x in ap.para_revisar(m) if not str(x).startswith(ap.NOTA_DE_VALIDACION)
    ]
    pendiente = propios + del_armado
    estado = final["paquete"]["estado"]
    if estado == asi.PAQUETE_COMPLETO and pendiente:
        estado = asi.PAQUETE_PARA_REVISAR
    # 5. El comprimido, solo si no le falta nada obligatorio.
    regla_zip = (regla or {}).get("zip")
    nombre_zip = _con_numero(regla_zip["nombre"], clave) if regla_zip else f"PAQUETE_HUS{clave}.zip"
    carpeta_zip = destino_dia / CARPETA_ZIP
    anterior = str(((anotado or {}).get("validacion") or {}).get("zip") or "")
    # Fase 2b: movido tal cual a `_preparar_factura_el_paquete_y_su_indice`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _preparar_factura_1 = _preparar_factura_el_paquete_y_su_indice(
        anotados=anotados,
        anterior=anterior,
        avisos=avisos,
        base=base,
        carpeta=carpeta,
        carpeta_zip=carpeta_zip,
        clave=clave,
        de_esta_vez=de_esta_vez,
        estado=estado,
        final=final,
        m=m,
        nombre_zip=nombre_zip,
        pedido_por=pedido_por,
        pendiente=pendiente,
        propios=propios,
        regla=regla,
        regla_zip=regla_zip,
        a=locals().get("a", _NO_EXISTE),
        como=locals().get("como", _NO_EXISTE),
        como_texto=locals().get("como_texto", _NO_EXISTE),
        d=locals().get("d", _NO_EXISTE),
        destino_dia=locals().get("destino_dia", _NO_EXISTE),
        e=locals().get("e", _NO_EXISTE),
        nombre=locals().get("nombre", _NO_EXISTE),
    )
    resultado = _preparar_factura_1["resultado"]
    return resultado


# ── Varias facturas de una vez ──────────────────────────────────────────────


def preparar(
    numeros: Iterable[str],
    de_nuevo: bool = False,
    marcadas: Iterable[str] = (),
    avance: Callable[[str], None] = lambda _t: None,
    pedido_por: str = "",
    indexer=None,
    origen: Optional[Path] = None,
    destino: Optional[Path] = None,
    hoy: Optional[date] = None,
    raiz_net22: Optional[str] = None,
) -> dict:
    """Prepara el paquete de cada factura, una por una. La que falla no detiene
    a las demás: sale «NO SE PREPARÓ», con su porqué."""
    claves = list(dict.fromkeys(c for c in (inf.clave_factura(n) for n in numeros) if c))
    if not claves:
        raise ValueError("Escoja al menos una factura.")
    if len(claves) > TOPE_FACTURAS:
        raise ValueError(f"Se preparan máximo {TOPE_FACTURAS} facturas de una vez.")
    hoy = hoy or rf.hoy()
    base_destino = destino or ap.carpeta_paquetes()
    raiz_net22 = ap._raiz_net22() if raiz_net22 is None else raiz_net22
    ap.destino_seguro(base_destino, ap._raices_de_origen(raiz_net22))
    paquetes = ap.Paquetes(base_destino)
    marcadas = frozenset(marcadas)
    cache: dict = {}
    facturas: list[dict] = []
    for i, clave in enumerate(claves, 1):
        avance(f"Preparando {i} de {len(claves)}: HUS{clave}…")
        try:
            r = preparar_factura(
                clave,
                de_nuevo,
                marcadas,
                indexer,
                origen,
                base_destino,
                hoy,
                raiz_net22,
                cache,
                pedido_por,
                paquetes,
            )
        except Exception as e:  # noqa: BLE001 — una factura que falla no tumba a las demás
            logger.exception("[PAQUETE] no se pudo preparar la HUS%s", clave)
            r = _no_se_preparo(
                {
                    "factura": f"HUS{clave}",
                    "clave": clave,
                    "entidad": "",
                    "preparado_en": _ahora(),
                    "pedido_por": pedido_por,
                },
                f"No se pudo preparar: {e}",
            )
        facturas.append(r)
    # La lista del día para el radicador (RF-10) trae también estos paquetes.
    avance("Actualizando la lista del día…")
    del_informe = asi.hallazgos(origen).get("generado_en")
    for carpeta_dia, entidad in sorted(
        {(str(Path(r["carpeta"]).parent), r["entidad"]) for r in facturas if r["carpeta"]}
    ):
        try:
            dia = Path(carpeta_dia)
            ap.escribir_lista(dia, entidad, "", ap.paquetes_del_dia(dia), del_informe)
        except Exception:  # noqa: BLE001 — la lista no detiene el resultado
            logger.exception("[PAQUETE] no se pudo actualizar la lista de %s", carpeta_dia)
    cuenta = {
        e: sum(1 for r in facturas if r["estado"] == e)
        for e in (
            asi.PAQUETE_COMPLETO,
            asi.PAQUETE_PARA_REVISAR,
            asi.PAQUETE_INCOMPLETO,
            asi.PAQUETE_SIN_ARCHIVOS,
            NO_SE_PREPARO,
        )
    }
    return {
        "pedidas": len(claves),
        "completos": cuenta[asi.PAQUETE_COMPLETO],
        "para_revisar": cuenta[asi.PAQUETE_PARA_REVISAR],
        "incompletos": cuenta[asi.PAQUETE_INCOMPLETO],
        "sin_archivos": cuenta[asi.PAQUETE_SIN_ARCHIVOS],
        "no_preparadas": cuenta[NO_SE_PREPARO],
        "con_zip": sum(1 for r in facturas if r["zip"]),
        "carpeta": str(base_destino),
        "fecha": hoy.isoformat(),
        "facturas": facturas,
    }


# ── En segundo plano, con su avance ─────────────────────────────────────────

_LOCK = threading.Lock()
_ESTADO: dict = {
    "estado": "LIBRE",
    "avance": "",
    "resultado": None,
    "error": None,
    "inicio": None,
    "fin": None,
    "quien": None,
    "facturas": 0,
    "pedidas": [],
}


def estado_actual() -> dict:
    with _LOCK:
        return {k: v for k, v in _ESTADO.items() if k != "pedidas"}


def ocupado() -> str:
    """Si se está preparando un paquete ahora, quién lo pidió; si no, «»."""
    with _LOCK:
        if _ESTADO["estado"] != "PREPARANDO":
            return ""
        desde = str(_ESTADO.get("inicio") or "")[11:16]
        n = _ESTADO.get("facturas") or 0
        return (
            f"Ahora mismo se está preparando el paquete de {n} "
            + ("factura" if n == 1 else "facturas")
            + f" desde «Radicación y plazos», que pidió {ap.nombre_de(_ESTADO.get('quien'))}"
            + (f" a las {desde}" if desde else "")
        )


def _avance(texto: str) -> None:
    with _LOCK:
        _ESTADO["avance"] = texto


def _trabajar(claves: list[str], quien: str, marcadas: frozenset, de_nuevo: bool) -> None:
    t0 = time.time()
    try:
        resultado = preparar(claves, de_nuevo, marcadas, _avance, quien)
        with _LOCK:
            _ESTADO.update(
                estado="LISTO",
                avance=f"Listo en {round(time.time() - t0)} s",
                resultado=resultado,
                fin=_ahora(),
            )
    except Exception as e:  # noqa: BLE001 — el error se muestra en la pantalla
        logger.exception("[PAQUETE] falló")
        with _LOCK:
            _ESTADO.update(estado="ERROR", avance="", error=str(e), fin=_ahora())
    finally:
        # Pase lo que pase, no queda «preparando» para siempre: mientras diga
        # eso, nadie puede preparar otro paquete ni armar en el paso 2.
        with _LOCK:
            if _ESTADO["estado"] == "PREPARANDO":
                _ESTADO.update(
                    estado="ERROR",
                    avance="",
                    error="La preparación se cortó antes de terminar. Vuelva a intentarlo.",
                    fin=_ahora(),
                )


def iniciar(
    numeros: Iterable[str], quien: str, marcadas: Iterable[str] = (), de_nuevo: bool = False
) -> dict:
    """Arranca la preparación en segundo plano. Un doble clic no arranca dos:
    si ya corre el mismo pedido, devuelve cómo va. Si corre otro —o el «Armar
    paquete» del paso 2, que escribe en la misma carpeta— no arranca y lo dice
    (`armar_paquete.Ocupado`)."""
    claves = list(dict.fromkeys(c for c in (inf.clave_factura(n) for n in numeros) if c))
    if not claves:
        raise ValueError("Escoja al menos una factura.")
    if len(claves) > TOPE_FACTURAS:
        raise ValueError(f"Se preparan máximo {TOPE_FACTURAS} facturas de una vez.")
    with ap.TURNO:
        del_paso_2 = ap.ocupado()
        if del_paso_2:
            raise ap.Ocupado(
                del_paso_2 + ". Este no arrancó: espere a que ese termine y vuelva a oprimir "
                "el botón."
            )
        with _LOCK:
            if _ESTADO["estado"] == "PREPARANDO":
                if _ESTADO.get("pedidas") == claves:
                    return {k: v for k, v in _ESTADO.items() if k != "pedidas"}
                otro = True
            else:
                otro = False
                _ESTADO.update(
                    estado="PREPARANDO",
                    avance="Empezando…",
                    resultado=None,
                    error=None,
                    inicio=_ahora(),
                    fin=None,
                    quien=quien,
                    facturas=len(claves),
                    pedidas=claves,
                )
        if otro:
            raise ap.Ocupado(
                ocupado() + ". El suyo no arrancó: espere a que ese termine y vuelva a "
                "oprimir el botón."
            )
    threading.Thread(
        target=_trabajar, args=(claves, quien, frozenset(marcadas), de_nuevo), daemon=True
    ).start()
    return estado_actual()


# ── Lo que quedó: para mostrarlo y para bajarlo ─────────────────────────────


def ubicar(
    numero: str, origen: Optional[Path] = None, destino: Optional[Path] = None
) -> Optional[dict]:
    """El paquete más nuevo de esa factura, leído de su carpeta (no de la
    memoria del motor: sirve después de reiniciarlo). None si no tiene."""
    clave = inf.clave_factura(numero)
    if not clave:
        raise ValueError(f"«{numero}» no es un número de factura.")
    entidad, _nit = asi.entidad_y_nit(clave, origen)
    if not entidad:
        return None
    previo = paquete_de(clave, entidad, ap.Paquetes(destino or ap.carpeta_paquetes()))
    if previo is None:
        return None
    dia, nombre = previo
    m = ap.leer_manifiesto(dia, nombre) or {}
    v = m.get("validacion") if isinstance(m.get("validacion"), dict) else {}
    zip_ruta = dia / CARPETA_ZIP / Path(str(v.get("zip") or "-")).name
    xlsx = dia / ap.CARPETA_DEL_MOTOR / Path(str(v.get("archivo") or "-")).name
    return {
        "factura": f"HUS{clave}",
        "entidad": entidad,
        "dia": dia.name,
        "carpeta": str(dia / nombre),
        "validado": bool(v),
        "estado": str(v.get("estado") or ""),
        "pendiente": [str(x) for x in v.get("pendiente") or []],
        "avisos": [str(x) for x in v.get("avisos") or []],
        "preparado_en": v.get("en"),
        "pedido_por": str(v.get("por") or ""),
        "zip": zip_ruta if v.get("zip") and zip_ruta.is_file() else None,
        "validacion": xlsx if v.get("archivo") and xlsx.is_file() else None,
    }


def resumen_de(numero: str, origen: Optional[Path] = None, destino: Optional[Path] = None) -> dict:
    """Lo mismo, para la pantalla: los archivos van por su nombre, sin la ruta."""
    u = ubicar(numero, origen, destino)
    if u is None:
        return {"hay": False}
    return (
        {"hay": True}
        | u
        | {
            "zip": u["zip"].name if u["zip"] else "",
            "validacion": u["validacion"].name if u["validacion"] else "",
        }
    )


def informe_del_lote(resultado: dict) -> bytes:
    """El informe de validación de un pedido de varias facturas: una fila por
    factura, con su estado y lo que le quedó pendiente."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    libro = Workbook()
    hoja = libro.active
    hoja.title = "PAQUETES"
    hoja.append(
        [
            "N°",
            "Factura",
            "Entidad",
            "Estado del paquete",
            "Lo pendiente",
            "Para tener en cuenta",
            "Comprimido",
            "Validación",
            "Carpeta",
            "Cómo se hizo",
        ]
    )
    for c in hoja[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E79")
    for i, r in enumerate(resultado.get("facturas") or [], 1):
        hoja.append(
            [
                i,
                r["factura"],
                r["entidad"],
                r["estado"],
                "\n".join(r["pendiente"]),
                "\n".join(r["avisos"]),
                r["zip"]["nombre"] if r["zip"] else r["sin_zip"],
                r["validacion"],
                r["carpeta"],
                r["como_texto"],
            ]
        )
        for col in (5, 6, 10):
            hoja.cell(hoja.max_row, col).alignment = Alignment(wrap_text=True, vertical="top")
    for col, ancho in zip("ABCDEFGHIJ", (5, 16, 36, 20, 80, 60, 30, 30, 70, 60)):
        hoja.column_dimensions[col].width = ancho
    hoja.freeze_panes = "A2"
    leame = libro.create_sheet("LEAME")
    leame.column_dimensions["A"].width = 140
    for linea in (
        "Qué es: el informe de validación de los paquetes de radicación que se prepararon en un "
        "mismo pedido, desde «Radicación y plazos» del Motor de Glosas.",
        f"Cuándo: el {resultado.get('fecha', '')}. Carpeta de los paquetes: "
        f"{resultado.get('carpeta', '')}.",
        "COMPLETO: tiene el XML, el RIPS y el CUV de la factura y ningún documento quedó para "
        "revisar. PARA REVISAR: hay algo que una persona tiene que mirar antes de radicar. "
        "INCOMPLETO: le falta algo obligatorio, y por eso no tiene comprimido.",
        "De cada factura hay una validación aparte (columna «Validación»), con el índice de "
        "sus documentos: cómo quedó cada archivo y de dónde salió.",
        "Los originales no se tocaron. Nada se envió a ninguna entidad.",
    ):
        leame.append([linea])
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def todo_del_lote(resultado: dict) -> Path:
    """Un solo ZIP con lo del último pedido: por entidad, el comprimido de cada
    factura y su validación, y el informe del pedido. Queda en un archivo
    temporal, que borra quien lo entrega."""
    partes: list[tuple[Path, str]] = []
    for r in resultado.get("facturas") or []:
        if not r["carpeta"]:
            continue
        dia = Path(r["carpeta"]).parent
        entidad = ap.sanitizar(r["entidad"])
        if r["zip"]:
            partes.append(
                (dia / CARPETA_ZIP / r["zip"]["nombre"], f"{entidad}/{r['zip']['nombre']}")
            )
        if r["validacion"]:
            partes.append(
                (
                    dia / ap.CARPETA_DEL_MOTOR / r["validacion"],
                    f"{entidad}/{ap.CARPETA_DEL_MOTOR}/{r['validacion']}",
                )
            )
    partes = [(ruta, nombre) for ruta, nombre in partes if ruta.is_file()]
    peso = sum(ruta.stat().st_size for ruta, _n in partes)
    if peso > TOPE_LOTE:
        raise ValueError(
            f"Todo junto pesa {peso // (1024 * 1024)} MB y el tope para bajarlo de una vez es de "
            f"{TOPE_LOTE // (1024 * 1024)} MB. Bájelos factura por factura, o tómelos de la "
            f"carpeta {resultado.get('carpeta', '')}."
        )
    descriptor, temporal = tempfile.mkstemp(prefix="paquetes_", suffix=".zip")
    os.close(descriptor)
    try:
        with zipfile.ZipFile(temporal, "w", zipfile.ZIP_STORED) as z:
            z.writestr(
                "INFORME_DE_VALIDACION.xlsx", informe_del_lote(resultado), zipfile.ZIP_DEFLATED
            )
            for ruta, nombre in partes:
                z.write(ruta, nombre)
    except BaseException:
        Path(temporal).unlink(missing_ok=True)
        raise
    return Path(temporal)
