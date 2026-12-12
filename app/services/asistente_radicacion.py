"""«Radicación y plazos» como asistente de trabajo (17-11-2026, RF-16).

Yesid, 17-11-2026: «El sistema informa lo que está mal, pero no ayuda
suficientemente a solucionarlo. Por ejemplo, puede indicar que existen miles de
facturas con soportes mal nombrados, pero el gestor no encuentra fácilmente
cuáles son esas facturas, qué documentos están mal, dónde están ubicados ni qué
debe hacer para corregirlos». Y el camino que pidió: «DETECTAR → EXPLICAR →
MOSTRAR → PROPONER → CORREGIR → PREPARAR → VERIFICAR».

Hasta ese día la pantalla recibía solo cifras (`informe_radicacion_y.
para_la_pantalla`) y las facturas de cada cifra estaban únicamente en el Excel.

Qué hace este módulo:
- `guardar`: al terminar el informe de lo radicado en Y:, deja factura por
  factura lo que el informe YA calculó, en una base pequeña al lado del Excel
  (`asistente.sqlite`). No vuelve a recorrer el servidor.
- `hallazgos`: cada cosa que el informe encontró, dicha en una frase, con
  cuántas facturas son, por qué importa, qué se puede hacer y dónde se buscó.
- `facturas`: las facturas de un hallazgo, con filtros y por páginas; `excel`,
  para bajarlas.
- `detalle`: una factura, documento por documento, leída AHORA de sus carpetas:
  cómo se llama cada archivo, cómo se debería llamar, dónde está y por qué
  quedó marcado; qué le falta y dónde se buscó.

Qué NO hace: no trae reglas documentales propias. Los nombres se revisan con
`informe_radicacion_y.revisar_nombre` (Anexo Técnico 2 de la Res. 2284 de
2023); lo obligatorio, con `_obligatorios`; de quién es cada archivo, con
`archivos_de_la_factura`; la evidencia del envío, con `evidencia_radicacion`.
Lo único nuevo es PROPONER un nombre, y va marcado como propuesta: nada se
renombra, se mueve ni se borra en Y:.

La disciplina de siempre: Python encuentra el hecho. Lo que no se pudo
comprobar se dice («no se pudo abrir», «no se sabe»); nunca se da por bueno.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
import sqlite3
import zipfile
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional

from app.core import carpetas_del_servidor
from app.services import evidencia_radicacion as ev
from app.services import informe_radicacion_y as inf
from app.services import radicar_facturas as rf
from app.services.tramos import _NO_EXISTE

logger = logging.getLogger("motor_glosas.asistente_radicacion")

ARCHIVO = "asistente.sqlite"
#: Cambia cuando cambian las tablas: una base de otra versión no se lee.
VERSION = "1"
TAM_PAGINA = 50
TOPE_PAGINA = 200
TOPE_EXCEL = 60000
#: Cuántas entidades se ofrecen para escoger. Las demás se buscan por el nombre.
TOPE_ENTIDADES = 60
#: Un XML, un RIPS o un CUV de más de esto no se abre para comprobar la factura.
TOPE_LECTURA = 8 * 1024 * 1024
#: Dos archivos del mismo peso se comparan por dentro solo si pesan menos.
TOPE_COMPARAR = 64 * 1024 * 1024
#: Cuántos PDF se abren por dentro en una revisión: cada uno viaja por la red.
TOPE_PDF = 12

# ── Los hallazgos ────────────────────────────────────────────────────────────

LISTA = "LISTA"
PENDIENTE_INCOMPLETA = "PENDIENTE_INCOMPLETA"
PENDIENTE_VENCIDA = "PENDIENTE_VENCIDA"
PENDIENTE_SIN_FECHA = "PENDIENTE_SIN_FECHA"
CON_INCONVENIENTES = "CON_INCONVENIENTES"
SIN_EVIDENCIA = "SIN_EVIDENCIA"
POR_ACLARAR = "POR_ACLARAR"
SOLO_ERROR = "SOLO_ERROR"
MAL_NOMBRADOS = "MAL_NOMBRADOS"
SIN_LLEGAR = "SIN_LLEGAR"
FALTA_EN_NET22 = "FALTA_EN_NET22"
RADICADA_SIN_OBLIGATORIOS = "RADICADA_SIN_OBLIGATORIOS"
RADICADA_TARDE = "RADICADA_TARDE"
FUERA_DE_CARPETAS = "FUERA_DE_CARPETAS"

#: Los grupos, en el orden en que salen: primero lo que se puede resolver.
GRUPOS = (
    ("hacer", "Se puede resolver ya"),
    ("decidir", "Necesita una decisión suya"),
    ("revisar", "Para revisar"),
    ("esperar", "Depende de Facturación"),
    ("saber", "Para saber"),
)

_DE_FACTURACION = "la carpeta de Facturación de cada mes («1. COMPARTIDA»), en Y:"
_DE_Y = "las carpetas de mes de Y: (las de cada entidad y la de Facturación)"
_DEL_ENVIO = "la carpeta de cada envío, en Y:, con sus subcarpetas"
_DE_NET22 = "el servidor de Facturación (net22), en los meses del informe"


@dataclass(frozen=True)
class Hallazgo:
    grupo: str
    corto: str
    una: str
    varias: str
    que_pasa: str
    que_hacer: str
    donde: str


CATALOGO: dict[str, Hallazgo] = {
    LISTA: Hallazgo(
        "hacer",
        "Lista para radicar",
        "Hay 1 factura lista para radicar",
        "Hay {n} facturas listas para radicar",
        "Están en la carpeta de Facturación, traen el XML, el RIPS y el CUV, sus nombres "
        "cumplen y no han pasado 22 días hábiles desde la factura. El motor no mira los "
        "soportes médicos ni lo que pide cada entidad.",
        "Arme su paquete en «Radicar facturas nuevas» y radíquelas antes de que se venza el plazo.",
        _DE_FACTURACION,
    ),
    PENDIENTE_INCOMPLETA: Hallazgo(
        "hacer",
        "Por radicar: le falta algo",
        "Hay 1 factura por radicar a la que le falta algo",
        "Hay {n} facturas por radicar a las que les falta algo",
        "Están a tiempo, pero les falta el XML, el RIPS o el CUV, o tienen soportes con un "
        "nombre que no cumple la norma.",
        "Abra cada una: dice qué documento falta, cuál está mal nombrado y cómo se debería llamar.",
        _DE_FACTURACION,
    ),
    PENDIENTE_VENCIDA: Hallazgo(
        "decidir",
        "Sin radicar: pasó los 22 días hábiles",
        "Hay 1 factura sin radicar que ya pasó los 22 días hábiles",
        "Hay {n} facturas sin radicar que ya pasaron los 22 días hábiles",
        "Siguen en la carpeta de Facturación y ya pasaron 22 días hábiles desde la factura: "
        "la entidad las puede devolver por la causal DE56.",
        "Qué se hace con cada una lo decide usted con Facturación: el motor no lo decide.",
        _DE_FACTURACION,
    ),
    PENDIENTE_SIN_FECHA: Hallazgo(
        "decidir",
        "Sin radicar: no se sabe la fecha",
        "Hay 1 factura sin radicar de la que no se sabe la fecha",
        "Hay {n} facturas sin radicar de las que no se sabe la fecha",
        "Están en la carpeta de Facturación, pero ni el DGH ni el XML de net22 traen su "
        "fecha: no se puede decir si están a tiempo.",
        "Confirme la fecha de cada una antes de radicarla. Mire el mes de su carpeta: si es "
        "de hace meses, lo más seguro es que el plazo ya pasó.",
        _DE_FACTURACION,
    ),
    CON_INCONVENIENTES: Hallazgo(
        "decidir",
        "En «Con inconvenientes»",
        "Hay 1 factura en «Con inconvenientes»",
        "Hay {n} facturas en «Con inconvenientes»",
        "Les falta un soporte médico (así lo definió Cartera el 04-11-2026). No están radicadas.",
        "Consiga el soporte que falta. Cuando pasen a su carpeta de mes vuelven a salir por "
        "radicar.",
        "la carpeta «Con inconvenientes», en Y:",
    ),
    SIN_EVIDENCIA: Hallazgo(
        "revisar",
        "Radicada sin evidencia",
        "Hay 1 factura radicada sin la evidencia de que se subió",
        "Hay {n} facturas radicadas sin la evidencia de que se subieron",
        "Su envío dice «OK», pero en su carpeta no hay pantallazo, certificado, acta ni "
        "correo de la radicación.",
        "Busque la evidencia y déjela en la carpeta del envío: sin ella no hay cómo probar "
        "la fecha de radicación.",
        _DEL_ENVIO,
    ),
    POR_ACLARAR: Hallazgo(
        "revisar",
        "Radicada: evidencia por aclarar",
        "Hay 1 factura radicada con una evidencia que no se entiende",
        "Hay {n} facturas radicadas con una evidencia que no se entiende",
        "Su envío trae un archivo que puede ser la evidencia, pero el nombre no dice qué es.",
        "Abra la factura: dice cuál es ese archivo. Si es la evidencia, póngale un nombre "
        "que lo diga.",
        _DEL_ENVIO,
    ),
    SOLO_ERROR: Hallazgo(
        "revisar",
        "Radicada: solo hay un ERROR",
        "Hay 1 factura cuyo envío solo trae un pantallazo de ERROR",
        "Hay {n} facturas cuyo envío solo trae un pantallazo de ERROR",
        "La carpeta dice «OK», pero lo único que hay es un archivo de ERROR: puede que la "
        "carga haya fallado.",
        "Confirme en el portal de la entidad si quedaron radicadas.",
        _DEL_ENVIO,
    ),
    MAL_NOMBRADOS: Hallazgo(
        "revisar",
        "Soportes mal nombrados",
        "Hay 1 factura con soportes mal nombrados",
        "Hay {n} facturas con soportes mal nombrados",
        "Uno o más de sus soportes no se llaman como pide el Anexo Técnico 2 de la Res. "
        "2284 de 2023: ABREVIATURA_NIT_FACTURA.pdf.",
        "Abra la factura: verá el nombre de hoy y el que debería tener. Las que faltan por "
        "radicar se corrigen antes de enviar; las ya radicadas se enviaron así.",
        _DE_Y,
    ),
    SIN_LLEGAR: Hallazgo(
        "esperar",
        "Expedida, sin carpeta en Y:",
        "Hay 1 factura expedida que todavía no tiene carpeta en Y:",
        "Hay {n} facturas expedidas que todavía no tienen carpeta en Y:",
        "El servidor de Facturación las tiene expedidas, pero nadie ha dejado sus soportes "
        "en Y: y el DGH no las tiene radicadas.",
        "Pídale los soportes a Facturación, empezando por las que todavía están a tiempo.",
        _DE_NET22 + ", cruzado con " + _DE_Y,
    ),
    FALTA_EN_NET22: Hallazgo(
        "esperar",
        "Le falta algo en net22",
        "Hay 1 factura expedida a la que le falta algo en el servidor de Facturación",
        "Hay {n} facturas expedidas a las que les falta algo en el servidor de Facturación",
        "Todavía no tienen disponible en la ubicación revisada el RIPS, el resultado del "
        "validador (CUV), el ZIP o un documento de la DIAN.",
        "Es de Facturación: pásele el listado.",
        _DE_NET22,
    ),
    RADICADA_SIN_OBLIGATORIOS: Hallazgo(
        "saber",
        "Radicada sin XML, RIPS o CUV en Y:",
        "1 factura radicada no tiene en Y: el XML, el RIPS o el CUV",
        "{n} facturas radicadas no tienen en Y: el XML, el RIPS o el CUV",
        "Ya se radicaron. En su carpeta de Y: no está alguno de los tres documentos que la "
        "norma exige siempre.",
        "Téngalo presente si la entidad las glosa o las devuelve por soportes: aquí está "
        "cuál no se guardó.",
        _DE_Y,
    ),
    RADICADA_TARDE: Hallazgo(
        "saber",
        "Radicada después de los 22 días",
        "1 factura se radicó después de los 22 días hábiles",
        "{n} facturas se radicaron después de los 22 días hábiles",
        "Entre la fecha de la factura y la de radicación del DGH pasaron más de 22 días "
        "hábiles: la entidad las puede devolver por la causal DE56.",
        "Téngalo presente si llega la devolución.",
        "la radicación de cuentas del DGH",
    ),
    FUERA_DE_CARPETAS: Hallazgo(
        "saber",
        "En una carpeta de manejo interno",
        "1 factura está en una carpeta de manejo interno y el DGH no la tiene radicada",
        "{n} facturas están en carpetas de manejo interno y el DGH no las tiene radicadas",
        "No están en ninguna carpeta de mes. Estar en una carpeta de manejo interno no las "
        "vuelve radicadas (Cartera, 04-11-2026).",
        "Casi todas son viejas. Si busca una de este año, escriba su número.",
        "las carpetas de la raíz de Y: que no son de un mes",
    ),
}

#: Cómo se le dice a cada estado del informe.
ESTADOS = {
    inf.ESTADO_RADICADA: "Radicada",
    inf.ESTADO_PENDIENTE: "Por radicar (en la carpeta de Facturación)",
    inf.ESTADO_CON_INCONVENIENTES: "En «Con inconvenientes»",
    inf.ESTADO_FUERA_DE_CARPETAS: "En una carpeta de manejo interno",
    inf.ESTADO_SIN_LLEGAR: "Expedida, sin carpeta en Y:",
}
_RADICADA_SIN_CARPETA = f"{inf.ESTADO_RADICADA} (sin carpeta en Y:)"
ESTADOS[_RADICADA_SIN_CARPETA] = "Radicada, sin carpeta en Y:"

A_TIEMPO = "Todavía a tiempo"
YA_PASARON = "Ya pasaron los 22 días hábiles"
SIN_FECHA = "Sin la fecha de la factura"
COMPLETA = "Tiene el XML, el RIPS y el CUV"
INCOMPLETA = "Le falta algo o tiene nombres mal"
NOMBRES_MAL = "Nombres que no cumplen"


def _hallazgos_de(x: dict, sin_llegar: bool) -> list[str]:
    """Los hallazgos de una fila del informe. Sale de lo que el informe ya
    calculó (el estado, el veredicto, lo que falta): aquí no se decide nada."""
    salida: list[str] = []
    if sin_llegar:
        if x.get("estado") == inf.ESTADO_SIN_LLEGAR:
            salida.append(SIN_LLEGAR)
    else:
        estado = x.get("estado_radicacion") or ""
        dias = x.get("dias_desde_factura")
        if estado == inf.ESTADO_PENDIENTE:
            if x.get("veredicto") == inf.LISTA_PARA_RADICAR:
                salida.append(LISTA)
            elif dias is not None and dias > inf.PLAZO_DIAS_HABILES:
                salida.append(PENDIENTE_VENCIDA)
            elif dias is None:
                salida.append(PENDIENTE_SIN_FECHA)
            else:
                salida.append(PENDIENTE_INCOMPLETA)
        elif estado == inf.ESTADO_CON_INCONVENIENTES:
            salida.append(CON_INCONVENIENTES)
        elif estado == inf.ESTADO_FUERA_DE_CARPETAS:
            salida.append(FUERA_DE_CARPETAS)
        elif estado == inf.ESTADO_RADICADA:
            evidencia = x.get("evidencia") or ""
            if evidencia == ev.SIN_EVIDENCIA:
                salida.append(SIN_EVIDENCIA)
            elif evidencia == ev.POR_ACLARAR:
                salida.append(POR_ACLARAR)
            elif evidencia == ev.SOLO_ERROR:
                salida.append(SOLO_ERROR)
            if x.get("faltan"):
                salida.append(RADICADA_SIN_OBLIGATORIOS)
            if x.get("fuera_de_plazo") == "SÍ":
                salida.append(RADICADA_TARDE)
        if x.get("n_no_cumple"):
            salida.append(MAL_NOMBRADOS)
    # El mismo universo de «Les falta en net22» de las cifras (`_recorrido`):
    # las expedidas que llegaron a una carpeta de mes y las que no han llegado.
    if x.get("falta_en_net22") and (sin_llegar or x.get("en_periodo")):
        salida.append(FALTA_EN_NET22)
    return salida


def _partes(texto: Any) -> list[str]:
    return [p.strip() for p in str(texto or "").split(", ") if p.strip()]


def _mayuscula(texto: str) -> str:
    return texto[:1].upper() + texto[1:]


def _desglose_de(x: dict, hallazgo: str, raiz: str, motivos: Iterable[str]) -> list[str]:
    """En qué se parte un hallazgo, para pasar de «6.300 facturas» a «6.129 sin
    el RIPS». Sale de los mismos campos del informe."""
    if hallazgo == FALTA_EN_NET22:
        return [_mayuscula(p) for p in _partes(x.get("falta_en_net22"))]
    if hallazgo == SIN_LLEGAR:
        dias = x.get("dias_desde_factura")
        if dias is None:
            return [SIN_FECHA]
        return [YA_PASARON if dias > inf.PLAZO_DIAS_HABILES else A_TIEMPO]
    if hallazgo == MAL_NOMBRADOS:
        return sorted(set(motivos))
    if hallazgo in (PENDIENTE_INCOMPLETA, RADICADA_SIN_OBLIGATORIOS):
        salida = [f"Falta: {p}" for p in _partes(x.get("faltan"))]
        if hallazgo == PENDIENTE_INCOMPLETA and x.get("n_no_cumple"):
            salida.append(NOMBRES_MAL)
        return salida
    if hallazgo in (PENDIENTE_VENCIDA, PENDIENTE_SIN_FECHA):
        return [INCOMPLETA if x.get("faltan") or x.get("n_no_cumple") else COMPLETA]
    if hallazgo == FUERA_DE_CARPETAS:
        # En cuál carpeta de manejo interno está, con su primera subcarpeta
        # («Radicacion Digital - Carpeta 2\\12. MALLAS SSS»): esa subcarpeta ya
        # no sale como entidad, pero sirve para saber dónde buscar.
        partes = inf._relativas(os.path.join(str(x.get("carpeta") or ""), "x"), raiz)
        partes = [p for p in partes[:2] if not inf._RE_FACTURA.search(p)]
        return ["\\".join(partes)] if partes else []
    return []


# ── Guardar lo que el informe calculó ────────────────────────────────────────

_TABLAS = ("meta", "factura", "hallazgo", "detalle", "archivo")
_ESQUEMA = (
    "CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT)",
    "CREATE TABLE factura (clave TEXT PRIMARY KEY, orden INTEGER, factura TEXT, entidad TEXT, "
    "busca TEXT, nit TEXT, mes TEXT, quien TEXT, envio TEXT, valor REAL, f_factura TEXT, "
    "f_radicacion TEXT, estado TEXT, por_que TEXT, veredicto TEXT, dias INTEGER, "
    "dias_radicacion INTEGER, faltan TEXT, notas TEXT, no_cumplen INTEGER, "
    "observaciones INTEGER, archivos INTEGER, evidencia TEXT, evidencia_archivo TEXT, "
    "falta_net22 TEXT, carpeta TEXT)",
    "CREATE TABLE hallazgo (codigo TEXT, clave TEXT, PRIMARY KEY (codigo, clave)) WITHOUT ROWID",
    "CREATE TABLE detalle (codigo TEXT, que TEXT, clave TEXT, PRIMARY KEY (codigo, que, clave)) "
    "WITHOUT ROWID",
    "CREATE TABLE archivo (clave TEXT, nombre TEXT, codigo TEXT, estado TEXT, detalle TEXT, "
    "carpeta TEXT)",
    "CREATE INDEX archivo_clave ON archivo (clave)",
)
_COLUMNAS_FACTURA = 26


def ruta() -> Path:
    return inf.carpeta_informes() / ARCHIVO


def _iso(v: Any) -> Optional[str]:
    d = rf._a_fecha(v)
    return d.isoformat() if d else None


def _para_buscar(texto: str) -> str:
    return inf._sin_tildes(texto or "").upper()


def _filas(datos: dict) -> Iterable[tuple[dict, bool]]:
    for x in list(datos.get("facturas") or []) + list(datos.get("fuera_del_periodo") or []):
        if x.get("estado_radicacion"):
            yield x, False
    for x in datos.get("sin_llegar_a_y") or []:
        if x.get("estado"):
            yield x, True


def guardar(datos: dict, destino: Optional[Path] = None) -> int:
    """Deja en disco, factura por factura, lo que el informe acaba de calcular.
    Devuelve cuántas facturas guardó.

    Todo va en una sola transacción: quien esté leyendo sigue viendo la base
    anterior, entera, hasta que la nueva queda completa."""
    destino = destino or ruta()
    destino.parent.mkdir(parents=True, exist_ok=True)
    resumen = datos.get("resumen") or {}
    indice = resumen.get("indice") or {}
    raiz = str(indice.get("raiz") or "")
    filas = list(_filas(datos))
    crudas = [rf._cruda(x, (x.get("entidad") or "(sin entidad)").strip()) for x, _s in filas]
    # Un solo nombre por entidad, con la misma regla de «Radicar facturas nuevas».
    unicos, _alias = rf._un_solo_nombre(crudas)
    motivos: dict[str, list[str]] = {}
    archivos = []
    for t in datos.get("tipificacion") or []:
        clave = inf.clave_factura(t.get("factura"))
        if not clave:
            continue
        archivos.append(
            (
                clave,
                str(t.get("archivo") or ""),
                str(t.get("codigo") or ""),
                str(t.get("estado") or ""),
                str(t.get("detalle") or ""),
                str(t.get("carpeta") or ""),
            )
        )
        if t.get("estado") == inf.ESTADO_NO_CUMPLE:
            motivos.setdefault(clave, []).extend(inf._motivo_corto(t).split("; "))
    facturas, hallazgos, detalles = [], [], []
    vistas: set[str] = set()
    for (x, sin_llegar), cruda, entidad in zip(filas, crudas, unicos):
        clave = inf.clave_factura(x.get("factura"))
        if not clave or clave in vistas:
            continue
        vistas.add(clave)
        f_factura = x.get("f_factura") or x.get("f_expedicion")
        mes = rf.mes_clave("" if sin_llegar else x.get("mes", ""), f_factura)
        expedida = str(x.get("mes_expedicion") or "")
        if mes == rf.SIN_MES and re.fullmatch(r"\d{6}", expedida):
            mes = f"{expedida[:4]}-{expedida[4:]}"
        valor = x.get("valor") if x.get("valor") is not None else x.get("valor_xml")
        # Lo que solo traen las facturas con carpeta en Y:.
        y = {} if sin_llegar else x
        facturas.append(
            (
                clave,
                int(clave),
                str(x.get("factura") or f"HUS{clave}"),
                entidad,
                _para_buscar(entidad),
                cruda["nit"],
                mes,
                str(y.get("quien") or ""),
                str(y.get("envios") or ""),
                float(valor) if valor is not None else None,
                _iso(f_factura),
                _iso(x.get("f_radicacion")),
                str(x.get("estado") if sin_llegar else x.get("estado_radicacion")),
                str(y.get("por_que_estado") or ""),
                str(x.get("veredicto") or ""),
                x.get("dias_desde_factura"),
                y.get("dias_habiles"),
                str(y.get("faltan") or ""),
                str(y.get("obligatorios_nota") or ""),
                int(y.get("n_no_cumple") or 0),
                int(y.get("n_observacion") or 0),
                int(y.get("n_archivos") or 0),
                str(y.get("evidencia") or ""),
                str(y.get("evidencia_archivo") or ""),
                str(x.get("falta_en_net22") or ""),
                str(x.get("carpeta_net22") if sin_llegar else x.get("carpeta") or ""),
            )
        )
        for h in _hallazgos_de(x, sin_llegar):
            hallazgos.append((h, clave))
            for que in _desglose_de(x, h, raiz, motivos.get(clave, ())):
                detalles.append((h, que, clave))
    construido = indice.get("construido_en_epoch")
    net22 = resumen.get("net22") or {}
    meta = {
        "version": VERSION,
        "generado_en": datetime.now().isoformat(timespec="seconds"),
        "raiz": raiz,
        "revisar_carpetas": "1" if resumen.get("revisar_carpetas", True) else "0",
        "indice_construido": (
            datetime.fromtimestamp(construido).isoformat(timespec="seconds") if construido else ""
        ),
        "net22_leida": "1" if net22.get("leida") else "0",
        "net22_motivo": str(net22.get("motivo") or ""),
    }
    signos = ",".join("?" * _COLUMNAS_FACTURA)
    with closing(sqlite3.connect(str(destino), timeout=30, isolation_level=None)) as con:
        con.execute("BEGIN IMMEDIATE")
        try:
            for tabla in _TABLAS:
                con.execute(f"DROP TABLE IF EXISTS {tabla}")
            for sentencia in _ESQUEMA:
                con.execute(sentencia)
            con.executemany(f"INSERT INTO factura VALUES ({signos})", facturas)
            con.executemany("INSERT OR IGNORE INTO hallazgo VALUES (?,?)", hallazgos)
            con.executemany("INSERT OR IGNORE INTO detalle VALUES (?,?,?)", detalles)
            con.executemany("INSERT INTO archivo VALUES (?,?,?,?,?,?)", archivos)
            con.executemany("INSERT INTO meta VALUES (?,?)", list(meta.items()))
            con.execute("COMMIT")
        except BaseException:
            con.execute("ROLLBACK")
            raise
    return len(facturas)


# ── Leer ─────────────────────────────────────────────────────────────────────


def _abrir(origen: Optional[Path] = None) -> Optional[sqlite3.Connection]:
    """La base guardada, solo para leer. None si todavía no hay ninguna o si es
    de una versión anterior (se vuelve a armar con «Actualizar el informe»)."""
    origen = origen or ruta()
    if not origen.is_file():
        return None
    try:
        con = sqlite3.connect(origen.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
    except sqlite3.Error:
        logger.warning("[ASISTENTE] no se pudo abrir %s", origen, exc_info=True)
        return None
    try:
        con.row_factory = sqlite3.Row
        fila = con.execute("SELECT v FROM meta WHERE k = 'version'").fetchone()
    except sqlite3.Error:
        logger.warning("[ASISTENTE] %s no es una base que se pueda leer", origen, exc_info=True)
        fila = None
    if not fila or fila["v"] != VERSION:
        con.close()
        return None
    return con


def _meta(con: sqlite3.Connection) -> dict[str, str]:
    return {r["k"]: r["v"] for r in con.execute("SELECT k, v FROM meta")}


def _frase(codigo: str, n: int) -> str:
    h = CATALOGO[codigo]
    return h.una if n == 1 else h.varias.format(n=inf._es(n))


_SIN_INFORME: dict = {
    "generado_en": None,
    "informe_dias": None,
    "indice_construido": None,
    "avisos": [],
}


def _del_informe(meta: dict[str, str]) -> dict:
    """De cuándo es lo que se muestra y qué no se alcanzó a mirar."""
    generado = meta.get("generado_en") or None
    avisos = []
    if meta.get("revisar_carpetas") == "0":
        avisos.append(
            "Este informe se armó sin abrir las carpetas: los nombres de los soportes y la "
            "evidencia de cada envío no se revisaron."
        )
    if meta.get("net22_leida") != "1":
        avisos.append(
            "No se leyó el servidor de Facturación (net22): no se sabe qué facturas faltan "
            "por llegar a Y:. " + (meta.get("net22_motivo") or "")
        )
    return {
        "generado_en": generado,
        "informe_dias": rf.dias_del_informe({"generado_en": generado}),
        "indice_construido": meta.get("indice_construido") or None,
        "avisos": [a.strip() for a in avisos],
    }


def hallazgos(origen: Optional[Path] = None) -> dict:
    """Lo que el último informe encontró, dicho para trabajar: primero lo que
    se puede resolver, y cada cosa con cuántas facturas son."""
    con = _abrir(origen)
    if con is None:
        return {"hay": False, "grupos": [], "facturas_del_informe": 0} | _SIN_INFORME
    with closing(con):
        meta = _meta(con)
        cuentas = {
            r["codigo"]: (r["n"], r["valor"] or 0.0)
            for r in con.execute(
                "SELECT h.codigo, COUNT(*) AS n, SUM(f.valor) AS valor FROM hallazgo h "
                "JOIN factura f USING (clave) GROUP BY h.codigo"
            )
        }
        desglose: dict[str, list[dict]] = {}
        for r in con.execute(
            "SELECT codigo, que, COUNT(*) AS n FROM detalle GROUP BY codigo, que "
            "ORDER BY codigo, n DESC, que"
        ):
            desglose.setdefault(r["codigo"], []).append({"que": r["que"], "facturas": r["n"]})
        total = con.execute("SELECT COUNT(*) FROM factura").fetchone()[0]
    grupos = []
    for g, titulo in GRUPOS:
        suyos = [
            {
                "codigo": codigo,
                "frase": _frase(codigo, cuentas[codigo][0]),
                "corto": h.corto,
                "facturas": cuentas[codigo][0],
                "valor": float(cuentas[codigo][1]),
                "que_pasa": h.que_pasa,
                "que_hacer": h.que_hacer,
                "donde_se_busco": h.donde,
                "desglose": desglose.get(codigo, [])[:8],
            }
            for codigo, h in CATALOGO.items()
            if h.grupo == g and cuentas.get(codigo, (0,))[0]
        ]
        if suyos:
            grupos.append({"grupo": g, "titulo": titulo, "hallazgos": suyos})
    return {"hay": True, "grupos": grupos, "facturas_del_informe": total} | _del_informe(meta)


#: Las listas de lo que el informe todavía tiene sin radicar. En ellas importa
#: saber cuáles marcó ya el radicador en el paso 3 de «Radicar facturas nuevas»:
#: el informe no las ve radicadas hasta que el DGH las reciba (17-11-2026).
SIN_RADICAR = frozenset({LISTA, PENDIENTE_INCOMPLETA, PENDIENTE_VENCIDA, PENDIENTE_SIN_FECHA})


def marcadas_por_lista(claves: Iterable[str], origen: Optional[Path] = None) -> dict[str, int]:
    """De esas facturas (por su clave), cuántas hay en cada lista de lo que
    falta por radicar. Se pregunta de a 500, para que sirva con miles."""
    claves = sorted({str(c) for c in claves if c})
    if not claves:
        return {}
    con = _abrir(origen)
    if con is None:
        return {}
    cuenta: dict[str, int] = {}
    codigos = sorted(SIN_RADICAR)
    with closing(con):
        for i in range(0, len(claves), 500):
            trozo = claves[i : i + 500]
            for r in con.execute(
                "SELECT codigo, COUNT(*) AS n FROM hallazgo WHERE codigo IN "
                f"({','.join('?' * len(codigos))}) AND clave IN ({','.join('?' * len(trozo))}) "
                "GROUP BY codigo",
                [*codigos, *trozo],
            ):
                cuenta[r["codigo"]] = cuenta.get(r["codigo"], 0) + r["n"]
    return cuenta


@dataclass(frozen=True)
class Filtros:
    """Lo que se puede escoger en la lista de un hallazgo."""

    entidad: str = ""
    mes: str = ""
    quien: str = ""
    estado: str = ""
    que: str = ""
    buscar: str = ""


_RE_NUMERO = re.compile(r"^\s*(?:HUS)?[\s-]*0*(\d+)\s*$", re.IGNORECASE)


def _donde(hallazgo: str, f: Filtros, sin: str = "") -> tuple[str, list]:
    """El filtro en SQL. `sin`: el campo que no se aplica, para contar las
    opciones de ese mismo campo con los demás filtros puestos."""
    partes, valores = ["h.codigo = ?"], [hallazgo]
    for campo in ("entidad", "mes", "quien", "estado"):
        valor = getattr(f, campo).strip()
        if valor and campo != sin:
            partes.append(f"f.{campo} = ?")
            valores.append(valor)
    if f.que.strip() and sin != "que":
        partes.append(
            "EXISTS (SELECT 1 FROM detalle d WHERE d.codigo = h.codigo AND d.clave = h.clave "
            "AND d.que = ?)"
        )
        valores.append(f.que.strip())
    texto = f.buscar.strip()
    if texto:
        numero = _RE_NUMERO.match(texto)
        if numero:
            partes.append("f.clave LIKE ?")
            valores.append(f"%{numero.group(1)}%")
        else:
            partes.append("f.busca LIKE ?")
            valores.append(f"%{_para_buscar(texto)}%")
    return " AND ".join(partes), valores


#: Lo que no se pasa a minúscula al escribir el veredicto del informe en frase.
_SIGLAS = (
    ("xml", "XML"),
    ("rips", "RIPS"),
    ("cuv", "CUV"),
    ("de56", "DE56"),
    ("dgh", "DGH"),
    ("dian", "DIAN"),
    ("pdf", "PDF"),
    ("zip", "ZIP"),
    ("y:", "Y:"),
    ("anexo técnico 2", "Anexo Técnico 2"),
    ("«con inconvenientes»", "«Con inconvenientes»"),
)


def _soportes_con_el_nombre_mal(n: int) -> str:
    return "1 soporte con el nombre mal" if n == 1 else f"{n} soportes con el nombre mal"


def en_frase(veredicto: str) -> str:
    """El veredicto del informe («PASARON 52 DÍAS HÁBILES DESDE LA FACTURA: …;
    2 NOMBRE(S) QUE NO CUMPLEN…») escrito como una frase, para leerlo en una
    lista. Dice lo mismo: solo cambian las mayúsculas y «2 nombre(s)»."""
    partes = []
    for parte in (p.strip() for p in str(veredicto or "").split(";")):
        if not parte:
            continue
        nombres = re.fullmatch(r"(\d+) NOMBRE\(S\) QUE NO CUMPLEN EL ANEXO TÉCNICO 2", parte)
        if nombres:
            partes.append(_soportes_con_el_nombre_mal(int(nombres.group(1))).capitalize())
            continue
        parte = parte[:1].upper() + parte[1:].lower()
        # Después de un punto, mayúscula.
        parte = re.sub(r"(\. )([a-záéíóúñ])", lambda m: m.group(1) + m.group(2).upper(), parte)
        for baja, alta in _SIGLAS:
            parte = re.sub(rf"(?<![\wáéíóúñ]){re.escape(baja)}(?![\wáéíóúñ])", alta, parte)
        partes.append(parte)
    return "; ".join(partes)


def _que_tiene(r: sqlite3.Row) -> str:
    """Lo que le pasa a esa factura, en una línea: lo que dijo el informe."""
    partes = []
    if r["veredicto"]:
        partes.append(en_frase(r["veredicto"]))
    else:
        if r["faltan"]:
            partes.append(f"Le falta: {r['faltan']}")
        if r["no_cumplen"]:
            partes.append(_soportes_con_el_nombre_mal(r["no_cumplen"]))
    if r["evidencia"] and r["evidencia"] != ev.CON_EVIDENCIA:
        partes.append(
            f"Evidencia del envío: {r['evidencia'].lower()}"
            + (f" ({r['evidencia_archivo']})" if r["evidencia_archivo"] else "")
        )
    if r["falta_net22"] and "NET22" not in (r["veredicto"] or "").upper():
        partes.append(f"En net22 le falta: {r['falta_net22']}")
    return "; ".join(partes)


def _fila(r: sqlite3.Row) -> dict:
    return {
        "factura": r["factura"],
        "entidad": r["entidad"],
        "mes": r["mes"],
        "mes_texto": rf.mes_texto(r["mes"]),
        "quien": r["quien"],
        "envio": r["envio"],
        "valor": r["valor"],
        "f_factura": r["f_factura"],
        "f_radicacion": r["f_radicacion"],
        "estado": r["estado"],
        "estado_texto": ESTADOS.get(r["estado"], r["estado"]),
        "dias": r["dias"],
        "que_tiene": _que_tiene(r),
    }


_DESDE = "FROM hallazgo h JOIN factura f USING (clave) WHERE "
#: Lo más viejo primero (lo que más urge); lo radicado, por envío.
_ORDEN = "ORDER BY (f.dias IS NULL), f.dias DESC, f.envio, f.orden"


def _opciones(con, hallazgo: str, f: Filtros, campo: str, tope: int = 0) -> list[sqlite3.Row]:
    filtro, valores = _donde(hallazgo, f, sin=campo)
    return con.execute(
        f"SELECT f.{campo} AS nombre, COUNT(*) AS n {_DESDE}{filtro} AND f.{campo} <> '' "
        f"GROUP BY f.{campo} ORDER BY n DESC, nombre" + (f" LIMIT {int(tope)}" if tope else ""),
        valores,
    ).fetchall()


def facturas(
    hallazgo: str,
    filtros: Optional[Filtros] = None,
    pagina: int = 1,
    tam: int = TAM_PAGINA,
    origen: Optional[Path] = None,
) -> dict:
    """Las facturas de un hallazgo, por páginas, con lo que se puede escoger."""
    if hallazgo not in CATALOGO:
        raise ValueError("Ese hallazgo no existe.")
    f = filtros or Filtros()
    tam = max(1, min(int(tam or TAM_PAGINA), TOPE_PAGINA))
    pagina = max(1, int(pagina or 1))
    h = CATALOGO[hallazgo]
    salida: dict = {
        "hay": False,
        "hallazgo": hallazgo,
        "grupo": h.grupo,
        "frase": "",
        "que_pasa": h.que_pasa,
        "que_hacer": h.que_hacer,
        "donde_se_busco": h.donde,
        "pagina": pagina,
        "tam": tam,
        "total": 0,
        "valor": 0.0,
        "todas": 0,
        "filas": [],
        "entidades": [],
        "mas_entidades": 0,
        "meses": [],
        "quienes": [],
        "estados": [],
        "desglose": [],
    }
    con = _abrir(origen)
    if con is None:
        return salida | _SIN_INFORME
    with closing(con):
        filtro, valores = _donde(hallazgo, f)
        total, valor = con.execute(
            f"SELECT COUNT(*), SUM(f.valor) {_DESDE}{filtro}", valores
        ).fetchone()
        filas = con.execute(
            f"SELECT f.* {_DESDE}{filtro} {_ORDEN} LIMIT ? OFFSET ?",
            [*valores, tam, (pagina - 1) * tam],
        ).fetchall()
        entidades = _opciones(con, hallazgo, f, "entidad")
        meses = _opciones(con, hallazgo, f, "mes")
        quienes = _opciones(con, hallazgo, f, "quien")
        estados = _opciones(con, hallazgo, f, "estado")
        f_que, v_que = _donde(hallazgo, f, sin="que")
        desglose = con.execute(
            "SELECT d.que AS que, COUNT(*) AS n FROM hallazgo h JOIN factura f USING (clave) "
            "JOIN detalle d ON d.codigo = h.codigo AND d.clave = h.clave "
            f"WHERE {f_que} GROUP BY d.que ORDER BY n DESC, que",
            v_que,
        ).fetchall()
        todas = con.execute(
            "SELECT COUNT(*) FROM hallazgo WHERE codigo = ?", (hallazgo,)
        ).fetchone()[0]
        meta = _meta(con)
    return (
        salida
        | {
            "hay": True,
            "frase": _frase(hallazgo, todas) if todas else "",
            "total": total,
            "valor": float(valor or 0),
            "todas": todas,
            "filas": [_fila(r) for r in filas],
            "entidades": [
                {"nombre": r["nombre"], "facturas": r["n"]} for r in entidades[:TOPE_ENTIDADES]
            ],
            "mas_entidades": max(0, len(entidades) - TOPE_ENTIDADES),
            # El mes más reciente primero; «Sin mes», al final.
            "meses": sorted(
                (
                    {"clave": r["nombre"], "texto": rf.mes_texto(r["nombre"]), "facturas": r["n"]}
                    for r in meses
                ),
                key=lambda m: (m["clave"] != rf.SIN_MES, m["clave"]),
                reverse=True,
            ),
            "quienes": [{"nombre": r["nombre"], "facturas": r["n"]} for r in quienes],
            "estados": [
                {
                    "clave": r["nombre"],
                    "texto": ESTADOS.get(r["nombre"], r["nombre"]),
                    "facturas": r["n"],
                }
                for r in estados
            ],
            "desglose": [{"que": r["que"], "facturas": r["n"]} for r in desglose],
        }
        | _del_informe(meta)
    )


# ── El listado de un hallazgo, en Excel ──────────────────────────────────────

#: Los hallazgos en los que importa cada documento: su Excel trae la hoja
#: DOCUMENTOS, con el nombre de hoy y el que debería tener.
_CON_DOCUMENTOS = {MAL_NOMBRADOS, PENDIENTE_INCOMPLETA, PENDIENTE_VENCIDA, PENDIENTE_SIN_FECHA}


def _en_palabras(f: Filtros) -> str:
    partes = []
    if f.entidad:
        partes.append(f"entidad: {f.entidad}")
    if f.mes:
        partes.append(f"mes: {rf.mes_texto(f.mes)}")
    if f.quien:
        partes.append(f"quién radicó: {f.quien}")
    if f.estado:
        partes.append(f"estado: {ESTADOS.get(f.estado, f.estado)}")
    if f.que:
        partes.append(f"solo: {f.que}")
    if f.buscar:
        partes.append(f"que digan «{f.buscar}»")
    return "; ".join(partes) or "todas, sin filtros"


def excel(
    hallazgo: str, filtros: Optional[Filtros] = None, origen: Optional[Path] = None
) -> tuple[bytes, str]:
    """El listado de un hallazgo en un Excel que se explica solo, y su nombre."""
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Font, PatternFill

    if hallazgo not in CATALOGO:
        raise ValueError("Ese hallazgo no existe.")
    f = filtros or Filtros()
    con = _abrir(origen)
    if con is None:
        raise ValueError("Todavía no hay un informe guardado: actualice el informe.")
    with closing(con):
        meta = _meta(con)
        filtro, valores = _donde(hallazgo, f)
        total = con.execute(f"SELECT COUNT(*) {_DESDE}{filtro}", valores).fetchone()[0]
        filas = con.execute(
            f"SELECT f.* {_DESDE}{filtro} ORDER BY f.entidad, f.orden LIMIT ?",
            [*valores, TOPE_EXCEL],
        ).fetchall()
        documentos = []
        if hallazgo in _CON_DOCUMENTOS:
            documentos = con.execute(
                "SELECT f.factura, f.entidad, a.* FROM hallazgo h "
                "JOIN factura f USING (clave) JOIN archivo a ON a.clave = f.clave "
                f"WHERE {filtro} ORDER BY f.entidad, f.orden, a.nombre LIMIT ?",
                [*valores, TOPE_EXCEL],
            ).fetchall()
    h = CATALOGO[hallazgo]
    libro = Workbook(write_only=True)

    def encabezado(hoja, titulos: list[str], anchos: list[int]) -> None:
        for i, ancho in enumerate(anchos):
            hoja.column_dimensions[chr(ord("A") + i)].width = ancho
        hoja.freeze_panes = "A2"
        celdas = []
        for titulo in titulos:
            c = WriteOnlyCell(hoja, value=titulo)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F3A5F")
            c.alignment = Alignment(wrap_text=True, vertical="center")
            celdas.append(c)
        hoja.append(celdas)

    def con_formato(hoja, valor, formato: str):
        c = WriteOnlyCell(hoja, value=valor)
        c.number_format = formato
        return c

    hoja = libro.create_sheet("FACTURAS")
    encabezado(
        hoja,
        [
            "N°",
            "Factura",
            "Entidad",
            "Mes",
            "Estado",
            "Quién radicó (carpeta)",
            "Envío",
            "Fecha de la factura",
            "Fecha de radicación (DGH)",
            "Días hábiles desde la factura",
            "Valor",
            "Qué tiene",
            "Dónde está",
        ],
        [6, 16, 40, 18, 30, 24, 14, 13, 14, 12, 15, 70, 70],
    )
    for i, r in enumerate(filas, 1):
        hoja.append(
            [
                i,
                r["factura"],
                r["entidad"],
                rf.mes_texto(r["mes"]),
                ESTADOS.get(r["estado"], r["estado"]),
                r["quien"],
                r["envio"],
                con_formato(hoja, rf._a_fecha(r["f_factura"]), "DD/MM/YYYY"),
                con_formato(hoja, rf._a_fecha(r["f_radicacion"]), "DD/MM/YYYY"),
                r["dias"],
                con_formato(hoja, r["valor"], "#,##0"),
                _que_tiene(r),
                r["carpeta"],
            ]
        )
    if documentos:
        hoja = libro.create_sheet("DOCUMENTOS")
        encabezado(
            hoja,
            [
                "Factura",
                "Entidad",
                "Archivo (como se llama hoy)",
                "Qué es",
                "Estado",
                "Por qué",
                "Cómo se debería llamar",
                "De dónde sale ese nombre",
                "Carpeta",
            ],
            [16, 36, 44, 14, 24, 70, 40, 50, 70],
        )
        for d in documentos:
            esperado, como = nombre_esperado(
                d["nombre"], inf.Revision(d["codigo"], d["estado"], d["detalle"]), d["clave"]
            )
            hoja.append(
                [
                    d["factura"],
                    d["entidad"],
                    d["nombre"],
                    d["codigo"],
                    d["estado"],
                    d["detalle"],
                    esperado,
                    como,
                    d["carpeta"],
                ]
            )
    leame = libro.create_sheet("LEAME")
    leame.column_dimensions["A"].width = 150
    for linea in (
        f"Qué es: {_frase(hallazgo, total)}.",
        f"Qué pasa: {h.que_pasa}",
        f"Qué se puede hacer: {h.que_hacer}",
        f"Dónde se buscó: {h.donde}.",
        f"Qué trae este archivo: {_en_palabras(f)}."
        + (
            f" Son {inf._es(total)} y aquí van las primeras {inf._es(TOPE_EXCEL)}."
            if total > len(filas)
            else ""
        ),
        f"De dónde sale: del informe de lo radicado en Y: del {meta.get('generado_en', '—')} "
        "(página del motor → «Radicación y plazos» → «Actualizar el informe»).",
        "Hoja FACTURAS: una fila por factura. «Qué tiene» es lo que encontró el informe.",
        "Hoja DOCUMENTOS (si viene): un renglón por soporte con reparo. «Cómo se debería llamar» "
        "es una propuesta: el archivo de Y: no se tocó.",
        "Nada de esto se envió a ninguna entidad.",
    ):
        leame.append([linea])
    salida = io.BytesIO()
    libro.save(salida)
    dia = str(meta.get("generado_en") or "")[:10]
    return salida.getvalue(), f"FACTURAS_{hallazgo}{'_' + dia if dia else ''}.xlsx"


# ── El detalle de una factura: documento por documento ───────────────────────

VALIDADO = "VALIDADO"
CON_OBSERVACION = "CON OBSERVACIÓN"
MAL_NOMBRADO = "MAL NOMBRADO"
DUPLICADO = "DUPLICADO"
REVISION_HUMANA = "REVISIÓN HUMANA"
ESTADOS_DE_DOCUMENTO = (VALIDADO, CON_OBSERVACION, MAL_NOMBRADO, DUPLICADO, REVISION_HUMANA)
_RANGO = {VALIDADO: 0, CON_OBSERVACION: 1, MAL_NOMBRADO: 2, REVISION_HUMANA: 3}

ENCONTRADO = "ENCONTRADO"
DENTRO_DEL_ZIP = "DENTRO DEL ZIP"
VER_LA_NOTA = "VER LA NOTA"
ES_DE_OTRA_FACTURA = "ES DE OTRA FACTURA"
FALTA = "FALTA"
#: No se encontró, pero tampoco se pudo mirar su carpeta: no se sabe si falta.
SIN_MIRAR = "NO SE PUDO MIRAR"

PAQUETE_COMPLETO = "COMPLETO"
PAQUETE_INCOMPLETO = "INCOMPLETO"
PAQUETE_PARA_REVISAR = "PARA REVISAR"
#: En Y: no hay ningún archivo con el número de la factura: no hay qué revisar.
PAQUETE_SIN_ARCHIVOS = "SIN ARCHIVOS EN Y:"
#: El sistema no dejó abrir una carpeta de la factura (18-11-2026: el servidor
#: no contestaba). No es «incompleto»: de lo que no se miró no se concluye nada.
PAQUETE_SIN_MIRAR = "NO SE PUDO REVISAR"
#: Lo que se dice de un archivo de una carpeta que no se dejó abrir.
NO_SE_ABRIO = "No se abrió: el motor no alcanza su carpeta en este momento."

#: El orden importa: lo más preciso primero («RESUMEN DE HISTORIA CLINICA» es
#: la epicrisis, no la historia).
_ORDEN_DE_LAS_PISTAS = ("DQX", "RAN", "HAM", "OPF", "PDX", "EPI", "HEV")
#: Los PDF que el nombre no deja reconocer: son los que se pueden abrir para
#: mirar el título de su primera página.
_SIN_RECONOCER = ("SIN CÓDIGO", "FACTURA?")


def _terminos_por_abreviatura() -> dict[str, tuple[str, ...]]:
    """Las palabras que delatan cada documento, por su abreviatura del Anexo 2.

    No se inventa ninguna: son los títulos que el motor ya usa para ubicar un
    documento dentro de un PDF (`ubicacion_soportes.DOCUMENTOS_DE_LA_PANTALLA`),
    con el archivo propio de cada uno (`ARCHIVOS_PROPIOS_DE_LA_PANTALLA`). El
    registro de anestesia no tenía archivo propio allá: su abreviatura es la
    del Anexo Técnico 2 (RAN, «Registro de anestesia»)."""
    from app.services import ubicacion_soportes as us

    propios = dict(us.ARCHIVOS_PROPIOS_DE_LA_PANTALLA) | {"EL RÉCORD DE ANESTESIA": ("RAN",)}
    salida: dict[str, tuple[str, ...]] = {}
    for documento, abreviaturas in propios.items():
        terminos = tuple(us._sin_tildes(t) for t in us.DOCUMENTOS_DE_LA_PANTALLA[documento])
        for abreviatura in abreviaturas:
            salida[abreviatura] = terminos
    return salida


def abreviatura_que_sugiere(texto: str) -> tuple[str, str]:
    """(abreviatura, la palabra que la delata) de un nombre de archivo o del
    texto de una página, o («», «»). Es una PISTA: quien decide es una persona."""
    plano = re.sub(r"[_\-.]+", " ", inf._sin_tildes(texto or "").upper())
    plano = re.sub(r"\s+", " ", plano)
    terminos = _terminos_por_abreviatura()
    for abreviatura in _ORDEN_DE_LAS_PISTAS:
        for termino in terminos.get(abreviatura, ()):
            if termino in plano:
                return abreviatura, termino
    return "", ""


def nombre_esperado(nombre: str, revision: "inf.Revision", clave: str) -> tuple[str, str]:
    """(el nombre que debería tener, de dónde sale). «» si no se puede proponer.

    Solo para los soportes que el Anexo Técnico 2 nombra con abreviatura:
    `ABREVIATURA_NIT_FACTURA.pdf`. El XML, el RIPS, el CUV y la nomenclatura del
    ADRES no tienen un nombre de la norma: no se les propone ninguno. Tampoco al
    PDF que se llama solo con el número de la factura: está por decidir si es la
    factura o la historia clínica (P-170)."""
    ext = os.path.splitext(nombre)[1].lower()
    bueno = f"_{inf.NIT_HUS}_HUS{clave}.pdf"
    if revision.codigo in inf.CODIGOS_ANEXO_2:
        if revision.estado == inf.ESTADO_CUMPLE:
            return "", ""
        if ext != ".pdf":
            return "", "Hay que pasarlo a PDF: cambiarle el nombre no basta."
        return revision.codigo + bueno, "La abreviatura es la que ya trae: se corrige la forma."
    if revision.codigo == "SIN CÓDIGO" and ext == ".pdf":
        abreviatura, termino = abreviatura_que_sugiere(os.path.splitext(nombre)[0])
        if abreviatura:
            return (
                abreviatura + bueno,
                f"Propuesta: el nombre dice «{termino}» "
                f"({inf.CODIGOS_ANEXO_2[abreviatura]}). Ábralo para confirmarlo.",
            )
    return "", ""


def _estado_del_documento(revision: "inf.Revision") -> str:
    if revision.estado == inf.ESTADO_NO_CUMPLE:
        return MAL_NOMBRADO
    if revision.estado == inf.ESTADO_OBSERVACION or revision.codigo == "FACTURA?":
        return CON_OBSERVACION
    return VALIDADO


def _relativa(ruta_abs: str, raiz: str) -> str:
    """La carpeta como se ve desde la raíz de Y:, para leerla en la pantalla."""
    partes = inf._relativas(os.path.join(ruta_abs, "x"), raiz) if raiz else []
    return "\\".join(partes) if partes else ruta_abs


def _mas(frase: str, otra: str) -> str:
    """Junta dos frases: la primera termina en punto antes de seguir."""
    frase, otra = frase.strip(), otra.strip()
    if not frase or not otra:
        return frase or otra
    return f"{frase if frase[-1] in '.:;?!' else frase + '.'} {otra}"


def _numeros_en(texto: str) -> set[str]:
    return {m.group(1) for m in inf._RE_FACTURA.finditer(texto or "")}


def _leer_pequeno(ruta_abs: str) -> Optional[bytes]:
    try:
        if os.path.getsize(ruta_abs) > TOPE_LECTURA:
            return None
        with open(ruta_abs, "rb") as f:
            return f.read()
    except OSError:
        return None


_CLAVES_DE_FACTURA = ("numfactura", "numerofactura", "num_factura", "numero_factura")


def comprobar_rips_o_cuv(datos: Optional[bytes], clave: str) -> tuple[str, str]:
    """¿El RIPS o el CUV es de esta factura? Se mira ADENTRO, no el nombre.

    Devuelve («SÍ» | «NO» | «», explicación). «» es «no se pudo saber»: nunca se
    da por bueno lo que no se leyó. Primero el campo del número de la factura
    (`numFactura` en el RIPS de la Res. 948 de 2026 y en el resultado del
    validador); si no está, cualquier número de factura que traiga el texto."""
    if datos is None:
        return "", "No se pudo abrir para comprobar de qué factura es."
    texto = datos.decode("utf-8-sig", errors="replace")
    try:
        obj = json.loads(texto)
    except ValueError:
        obj = None
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in _CLAVES_DE_FACTURA and str(v or "").strip():
                if inf.clave_factura(v) == clave:
                    return "SÍ", f"Adentro dice que es de la factura {v}."
                return "NO", f"Adentro dice que es de la factura {v}, no de la HUS{clave}."
    numeros = _numeros_en(texto[:400000])
    if clave in numeros:
        return "SÍ", "Adentro nombra esta factura."
    if numeros:
        otra = sorted(numeros, key=int)[0]
        return "NO", f"Adentro nombra la factura HUS{otra} y no la HUS{clave}."
    return "", "Adentro no nombra ninguna factura: no se pudo comprobar de cuál es."


def comprobar_xml(ruta_abs: str, clave: str) -> tuple[str, str]:
    """¿El XML es el de esta factura? Lo lee el mismo lector de net22
    (`net22_facturas.cabecera_de_la_factura`): el número, la fecha y el total."""
    from app.services.net22_facturas import cabecera_de_la_factura

    cab = cabecera_de_la_factura(ruta_abs)
    if cab.get("error") or not cab.get("numero"):
        return "", "No se pudo leer el número de la factura dentro del XML."
    numero = str(cab["numero"])
    datos = f"factura {numero}" + (f" del {cab['fecha']}" if cab.get("fecha") else "")
    if cab.get("valor") is not None:
        datos += f", por {inf._pesos(cab['valor'])}"
    if inf.clave_factura(numero) == clave:
        return "SÍ", f"Adentro dice: {datos}."
    return "NO", f"Adentro dice: {datos}. No es la HUS{clave}."


def _dentro_del_zip(ruta_abs: str) -> tuple[Optional[list[tuple[str, int]]], str]:
    """Lo que trae un ZIP, sin descomprimirlo. (None, por qué) si no se abre."""
    try:
        with zipfile.ZipFile(ruta_abs) as z:
            miembros = [i for i in z.infolist() if not i.is_dir()]
            if any(i.flag_bits & 0x1 for i in miembros):
                return None, "Está cifrado: no se puede ver lo que trae."
            return [(os.path.basename(i.filename), i.file_size) for i in miembros], ""
    except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError, ValueError):
        return None, "No se pudo abrir (está dañado o no es un ZIP)."


def _huella(ruta_abs: str) -> Optional[str]:
    try:
        h = hashlib.sha1()
        with open(ruta_abs, "rb") as f:
            for bloque in iter(lambda: f.read(1024 * 1024), b""):
                h.update(bloque)
        return h.hexdigest()
    except OSError:
        return None


def _marcar_duplicados(documentos: list[dict]) -> None:
    """Dos archivos de la MISMA carpeta con el mismo contenido: el segundo es
    un duplicado. Se comparan por dentro solo los que pesan lo mismo. La misma
    factura en dos carpetas (la de Facturación y la de la entidad) no es un
    duplicado: es la copia que queda al radicar."""
    por_peso: dict[tuple[str, int], list[dict]] = {}
    for d in documentos:
        if d["tamano"]:
            por_peso.setdefault((d["carpeta"], d["tamano"]), []).append(d)
    for (_carpeta, peso), grupo in por_peso.items():
        if len(grupo) < 2:
            continue
        if peso > TOPE_COMPARAR:
            for d in grupo[1:]:
                d["estado"] = REVISION_HUMANA
                d["por_que"] = _mas(
                    d["por_que"],
                    f"Pesa lo mismo que {grupo[0]['nombre']}: puede ser el mismo documento. No "
                    "se compararon por dentro porque son muy grandes.",
                )
            continue
        vistos: dict[str, dict] = {}
        # El que se queda es el mejor nombrado; el repetido, el otro.
        for d in sorted(grupo, key=lambda d: (_RANGO.get(d["estado"], 9), d["nombre"])):
            huella = _huella(d["ruta"])
            if huella is None:
                continue
            if huella in vistos:
                # A un repetido no se le propone nombre: sobra.
                d["estado"], d["nombre_esperado"], d["como_se_propone"] = DUPLICADO, "", ""
                d["por_que"] = _mas(
                    d["por_que"],
                    f"Tiene el mismo contenido de {vistos[huella]['nombre']} (se compararon por "
                    "dentro).",
                )
            else:
                vistos[huella] = d


def _lo_guardado(
    clave: str, ajenos: Iterable[str], origen: Optional[Path]
) -> tuple[Optional[dict], dict[str, str], list[str], set[str]]:
    """Lo que el informe guardado sabe de la factura: (su fila, de cuándo es el
    informe, sus hallazgos, cuáles de los números `ajenos` son otras facturas
    del informe). Todo vacío si no hay informe."""
    con = _abrir(origen)
    if con is None:
        return None, {}, [], set()
    with closing(con):
        r = con.execute("SELECT * FROM factura WHERE clave = ?", (clave,)).fetchone()
        suyos = [
            x["codigo"]
            for x in con.execute("SELECT codigo FROM hallazgo WHERE clave = ?", (clave,))
        ]
        ajenos = [n for n in ajenos if n]
        signos = ",".join("?" * len(ajenos))
        conocidas = (
            {
                x["clave"]
                for x in con.execute(f"SELECT clave FROM factura WHERE clave IN ({signos})", ajenos)
            }
            if ajenos
            else set()
        )
        return (dict(r) if r else None), _meta(con), suyos, conocidas


def entidad_y_nit(numero: str, origen: Optional[Path] = None) -> tuple[str, str]:
    """(la entidad, su NIT) de una factura, según el informe guardado. («», «»)
    si no hay informe o la factura no está en él. El NIT no sale a la pantalla:
    es para escoger el instructivo de la entidad al preparar el paquete."""
    con = _abrir(origen)
    if con is None:
        return "", ""
    with closing(con):
        r = con.execute(
            "SELECT entidad, nit FROM factura WHERE clave = ?", (inf.clave_factura(numero),)
        ).fetchone()
    return (r["entidad"] or "", r["nit"] or "") if r else ("", "")


def _evidencia_de_los_envios(
    carpetas: list[str], listados: dict, clave: str, raiz: str, principal: str
) -> list[dict]:
    """Lo que hay en la carpeta de cada envío de la factura, visto ahora, con
    la misma regla del informe (`evidencia_radicacion`). Solo de lo radicado:
    los envíos que dicen «OK» y, de una factura radicada, el de su carpeta
    principal (`principal`, el que miró el informe). A un envío sin radicar no
    se le pregunta por la evidencia de que se subió."""
    del_informe = ev.carpeta_del_envio(principal) if principal else None
    salida = []
    for envio in sorted({e for e in (ev.carpeta_del_envio(c) for c in carpetas) if e}):
        if not (ev.dice_ok(envio) or envio == del_informe):
            continue
        base = {"carpeta": _relativa(envio, raiz), "ruta": envio, "dice_ok": ev.dice_ok(envio)}
        nombres, ilegibles = ev.listar_envios(
            [envio], listados, hilos=1, es_del_sistema=inf.es_del_sistema
        )
        if envio in ilegibles:
            salida.append(
                base
                | {
                    "estado": ev.NO_SE_PUDO_LEER,
                    "archivo": "",
                    "evidencias": [],
                    "errores": [],
                    "dudosos": [],
                    "nota": ilegibles[envio],
                }
            )
            continue
        suyos = nombres.get(envio, [])
        numeros = {clave}
        for n in suyos:
            numeros |= ev.numeros_de_factura(n)
        v = ev.veredicto_del_envio(suyos, ev.numero_del_envio(envio), numeros)
        salida.append(
            base
            | {
                "estado": v.estado,
                "archivo": v.archivo,
                "evidencias": v.evidencias[:20],
                "errores": v.errores[:20],
                "dudosos": v.dudosos[:20],
                "nota": (
                    "" if ev.dice_ok(envio) else "El nombre de la carpeta del envío no dice «OK»."
                ),
            }
        )
    return salida


#: El título que lleva la representación gráfica de la factura electrónica.
_TITULO_DE_LA_FACTURA = "FACTURA ELECTRONICA DE VENTA"


def _mirar_pdf(ruta_abs: str, tamano: int) -> tuple[str, str]:
    """(abreviatura que sugiere la primera página, explicación). Solo dice lo
    que leyó: el título que encontró, o que no pudo leer. El texto de la página
    trae datos del paciente: no se guarda ni se devuelve."""
    from app.services import ubicacion_soportes as us

    if tamano > us.TOPE_KB * 1024:
        return "", "Pesa más de 15 MB: no se abrió para mirar qué es."
    try:
        with open(ruta_abs, "rb") as f:
            datos = f.read()
    except OSError:
        return "", "No se pudo abrir para mirar qué es."
    paginas = us.paginas_planas(datos)
    if not any(p.strip() for p in paginas):
        return "", "No tiene texto que se pueda leer (es una imagen escaneada): hay que abrirlo."
    abreviatura, termino = abreviatura_que_sugiere(paginas[0])
    if abreviatura:
        return abreviatura, f"La primera página dice «{termino}»."
    if _TITULO_DE_LA_FACTURA in paginas[0]:
        # La factura no tiene abreviatura en la norma: se dice, no se propone nombre.
        return "", f"La primera página dice «{_TITULO_DE_LA_FACTURA}»."
    return "", "La primera página no trae el título de ningún documento que el motor conozca."


def _aviso_sin_mirar(sin_mirar: dict[str, str], carpetas: list[str]) -> str:
    """La frase para el auditor cuando el sistema no dejó abrir una carpeta de
    la factura, con lo que contestó. «» si se abrieron todas."""
    if not sin_mirar:
        return ""
    if len(carpetas) == 1:
        cuales = "la carpeta de esta factura"
    elif len(sin_mirar) == len(carpetas):
        cuales = "las carpetas de esta factura"
    else:
        cuales = f"{len(sin_mirar)} de las {len(carpetas)} carpetas de esta factura"
    dicho = sorted(sin_mirar.values())[0]
    return f"El motor no pudo abrir {cuales} en el servidor de soportes. {dicho}"


def _en_net22(guardada: Optional[dict]) -> Optional[dict]:
    """Lo que tiene la factura en el servidor de Facturación. De una factura
    que no ha llegado a Y: se mira su carpeta de net22 AHORA; de las demás, lo
    que dijo el informe."""
    if not guardada:
        return None
    sin_carpeta_en_y = guardada["estado"] in (inf.ESTADO_SIN_LLEGAR, _RADICADA_SIN_CARPETA)
    if sin_carpeta_en_y and guardada["carpeta"]:
        from app.services import net22_facturas as n22

        revision = n22.revisar_carpeta(guardada["carpeta"])
        if revision.get("error"):
            return {
                "carpeta": guardada["carpeta"],
                "mirado_ahora": False,
                "falta": _partes(guardada["falta_net22"]),
                "nota": f"No se pudo abrir su carpeta de net22 ({revision['error']}): esto es lo "
                "que dijo el informe.",
            }
        # Los ZIP de `net22\pdf` no se miran aquí: lo que el informe dijo de ellos.
        revision["en_pdf"] = None
        falta = n22.faltan(revision)
        falta += [p for p in _partes(guardada["falta_net22"]) if "net22\\pdf" in p]
        return {
            "carpeta": guardada["carpeta"],
            "mirado_ahora": True,
            "falta": falta,
            "nota": "",
        }
    if not guardada["falta_net22"]:
        return None
    return {
        "carpeta": "",
        "mirado_ahora": False,
        "falta": _partes(guardada["falta_net22"]),
        "nota": "Según el informe guardado.",
    }


#: Lo que `_detalle_lo_obligatorio_y_lo_pendiente` le devuelve a `detalle`.
_SALIDAS_DE_DETALLE_2 = (
    "aviso_sin_mirar",
    "cuenta",
    "faltantes",
    "notas",
    "obligatorios",
    "pendiente",
    "estado_paquete",
)


def _detalle_lo_obligatorio_y_lo_pendiente(
    *,
    carpetas,
    documentos,
    en_zip,
    es_una_copia,
    guardada,
    nombres,
    raiz,
    revisiones,
    sin_mirar,
    zip_sin_abrir,
) -> dict:
    """El detalle de una factura, 2 de 2: lo que la norma exige siempre (XML, RIPS y CUV),
    lo que falta, lo de otra factura y lo que queda pendiente.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `detalle`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `detalle` lee después.
    """
    # Lo que la norma exige siempre: el XML, el RIPS y el CUV (`_obligatorios`).
    txt_envio = ""
    if guardada and not es_una_copia:
        m = re.search(r"RIPS en TXT del envío \(formato viejo\): ([^;]+)", guardada["notas"] or "")
        txt_envio = m.group(1).strip() if m else ""
    faltan, notas = inf._obligatorios(revisiones, nombres, set(en_zip), zip_sin_abrir, txt_envio)
    donde_se_busco = (
        "En " + "; ".join(_relativa(c, raiz) for c in carpetas)
        if carpetas
        else "El índice de soportes no tiene ningún archivo con el número de esta factura"
    )
    if en_zip:
        donde_se_busco += ", y dentro de " + ", ".join(sorted(set(en_zip.values())))
    donde_se_busco += "."
    obligatorios = []
    for que, codigo in (("XML de la factura", "XML"), ("RIPS", "RIPS"), ("CUV", "CUV")):
        sueltos = [d for d in documentos if d["tipo"] == codigo]
        en_txt = [d for d in documentos if d["tipo"] == "RIPS TXT"] if codigo == "RIPS" else []
        if que in faltan and sin_mirar:
            estado_o, archivo_o = SIN_MIRAR, ""
            texto = "No se sabe si está: el motor no pudo abrir la carpeta de la factura." + (
                f" Puede estar dentro de {', '.join(sorted(zip_sin_abrir))}, que no se abrió."
                if zip_sin_abrir
                else ""
            )
        elif que in faltan:
            estado_o, archivo_o = FALTA, ""
            texto = "No está en las carpetas de la factura." + (
                f" Puede estar dentro de {', '.join(sorted(zip_sin_abrir))}, que no se pudo abrir."
                if zip_sin_abrir
                else ""
            )
        elif sueltos:
            estado_o, archivo_o, texto = ENCONTRADO, sueltos[0]["nombre"], ""
            if all(d["contenido_de_esta_factura"] == "NO" for d in sueltos):
                # Hay un archivo, pero no es el de esta factura: no cuenta.
                estado_o = ES_DE_OTRA_FACTURA
                texto = "Hay un archivo, pero adentro dice que es de otra factura."
        elif codigo in en_zip:
            estado_o, archivo_o, texto = DENTRO_DEL_ZIP, en_zip[codigo], "Dentro del comprimido."
        elif en_txt:
            estado_o, archivo_o = ENCONTRADO, en_txt[0]["nombre"]
            texto = "Está en TXT, el formato viejo: hoy el RIPS va en JSON con su CUV."
        else:
            estado_o, archivo_o = VER_LA_NOTA, ""
            texto = next((n for n in notas if re.search(rf"\b{codigo}\b", n)), "")
        obligatorios.append(
            {"que": que, "estado": estado_o, "archivo": archivo_o, "detalle": texto}
        )
    faltantes = [
        {
            "que": o["que"],
            "por_que": "La norma lo exige siempre: la factura en XML, el RIPS y el CUV.",
            "detalle": o["detalle"],
            "donde_se_busco": donde_se_busco,
        }
        for o in obligatorios
        if o["estado"] == FALTA
    ]
    de_otra_factura = [o["que"] for o in obligatorios if o["estado"] == ES_DE_OTRA_FACTURA]
    if not documentos:
        # Sin ningún archivo en Y: no hay qué revisar: se dice eso, y no «falta
        # el XML, el RIPS y el CUV» de una factura que todavía no ha llegado.
        obligatorios, faltantes = [], []

    cuenta = {e: sum(1 for d in documentos if d["estado"] == e) for e in ESTADOS_DE_DOCUMENTO}
    aviso_sin_mirar = _aviso_sin_mirar(sin_mirar, carpetas)
    pendiente = []
    if aviso_sin_mirar:
        pendiente.append(
            f"{aviso_sin_mirar} Lo que se ve aquí sale de lo que el motor ya conocía: no se "
            "abrieron los archivos y no se puede decir qué falta. Vuelva a leerla cuando el "
            "servidor conteste."
        )
    if not documentos:
        pendiente.append("En Y: no hay ningún archivo con el número de esta factura.")
    if faltantes:
        pendiente.append("Le falta: " + ", ".join(x["que"] for x in faltantes) + ".")
    if de_otra_factura:
        pendiente.append(
            "El archivo de " + ", ".join(de_otra_factura) + " dice adentro que es de otra factura."
        )
    # Lo que no falta pero tampoco está como hoy se exige (el RIPS en TXT, del
    # formato viejo, y por eso sin CUV): no es «completo», lo decide una persona.
    por_la_nota = [o for o in obligatorios if o["estado"] == VER_LA_NOTA and o["detalle"]]
    pendiente += [f"{o['que']}: {o['detalle']}." for o in por_la_nota]
    for estado_d, uno, varios in (
        (MAL_NOMBRADO, "1 soporte mal nombrado.", "{n} soportes mal nombrados."),
        (
            REVISION_HUMANA,
            "1 documento que alguien tiene que mirar.",
            "{n} documentos que alguien tiene que mirar.",
        ),
        (DUPLICADO, "1 documento repetido.", "{n} documentos repetidos."),
    ):
        if cuenta[estado_d]:
            pendiente.append(uno if cuenta[estado_d] == 1 else varios.format(n=cuenta[estado_d]))
    if not documentos:
        estado_paquete = PAQUETE_SIN_ARCHIVOS
    elif sin_mirar:
        estado_paquete = PAQUETE_SIN_MIRAR
    elif faltantes or de_otra_factura:
        estado_paquete = PAQUETE_INCOMPLETO
    elif cuenta[MAL_NOMBRADO] or cuenta[REVISION_HUMANA] or cuenta[DUPLICADO] or por_la_nota:
        estado_paquete = PAQUETE_PARA_REVISAR
    else:
        estado_paquete = PAQUETE_COMPLETO
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_DETALLE_2}


#: Lo que `_detalle_los_documentos_uno_por_uno` le devuelve a `detalle`.
_SALIDAS_DE_DETALLE_1 = (
    "documentos",
    "en_zip",
    "nombres",
    "revisiones",
    "zip_sin_abrir",
)


def _detalle_los_documentos_uno_por_uno(
    *,
    clave,
    conocidas,
    mios,
    mirar_pdf,
    nombres_validos,
    raiz,
    sin_mirar,
    a=_NO_EXISTE,
    carpeta=_NO_EXISTE,
) -> dict:
    """El detalle de una factura, 1 de 2: cada documento de sus carpetas, uno por uno (lo que
    es, si se lee, si está en un zip) y los repetidos.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `detalle`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `detalle` lee después.
    """
    # Lo que no existía en `detalle` tampoco existe aquí.
    if a is _NO_EXISTE:
        del a
    if carpeta is _NO_EXISTE:
        del carpeta
    documentos: list[dict] = []
    revisiones: list = []
    nombres: list[str] = []
    en_zip: dict[str, str] = {}
    zip_sin_abrir: list[str] = []
    mirados = 0
    for a in sorted(mios.values(), key=lambda x: (os.path.dirname(x.ruta), x.nombre.upper())):
        carpeta = os.path.dirname(a.ruta)
        # El nombre se juzga contra ESTA factura. Si el archivo está en la
        # carpeta de otra (…\HUS910013\OPF_…_HUS910003.pdf), lo que está mal es
        # el sitio, no el nombre: se dice eso, y no se propone renombrarlo.
        r = inf.revisar_nombre(a.nombre, clave, a.tamano)
        revisiones.append(r)
        nombres.append(a.nombre)
        esperado, como = nombre_esperado(a.nombre, r, clave)
        estado = _estado_del_documento(r)
        duena = inf._factura_de_carpeta(carpeta)
        # P-170, sin decidir: el informe dice de este «probablemente la
        # factura», y para las glosas el auditor decidió que es la historia
        # clínica (MG-18). Aquí no se afirma ninguna de las dos.
        por_que = (
            "PDF con solo el número de la factura: puede ser la factura o la historia "
            "clínica. Ábralo para ver cuál es."
            if r.codigo == "FACTURA?"
            else r.detalle
        )
        tipo, que_es = r.codigo, ""
        if nombres_validos and a.nombre in nombres_validos:
            tipo, que_es = "FACTURA", "Factura en PDF"
            estado, por_que, esperado, como = VALIDADO, nombres_validos[a.nombre], "", ""
        contenido = ""
        pista = ""
        adentro: list[dict] = []
        # De una carpeta que no se dejó mirar no se abre nada: cada intento
        # fallaría igual (y con la red caída, después de esperar).
        cerrada = carpeta in sin_mirar
        # El XML, el RIPS y el CUV se validan por dentro, no por el nombre.
        if r.codigo in ("XML", "RIPS", "CUV"):
            if cerrada:
                contenido, explicacion = "", NO_SE_ABRIO
            elif r.codigo == "XML":
                contenido, explicacion = comprobar_xml(a.ruta, clave)
            else:
                contenido, explicacion = comprobar_rips_o_cuv(_leer_pequeno(a.ruta), clave)
            por_que = _mas(por_que, explicacion)
            if contenido == "NO":
                estado = REVISION_HUMANA
            elif contenido == "":
                estado = CON_OBSERVACION
        # Para «Preparar paquete»: lo que está en la carpeta de otra factura se
        # copia con aviso, y lo que trae el número de otra factura no se copia.
        en_carpeta_de = f"HUS{duena}" if duena and duena != clave else ""
        nombre_de_otra = ""
        if duena and duena != clave:
            estado = REVISION_HUMANA
            por_que = _mas(
                por_que,
                f"Está guardado en la carpeta de la HUS{duena}, no en la de esta factura: "
                "confirme de cuál es.",
            )
        otros = _numeros_en(a.nombre) - {clave}
        if otros and estado != REVISION_HUMANA:
            de_otra = sorted(otros & conocidas, key=int)
            if de_otra:
                nombre_de_otra = f"HUS{de_otra[0]}"
                estado = REVISION_HUMANA
                por_que = _mas(
                    por_que,
                    f"El nombre trae el número de la HUS{', HUS'.join(de_otra)}, que es otra "
                    "factura del informe: puede ser un archivo de ella guardado aquí por error.",
                )
            elif r.estado != inf.ESTADO_NO_CUMPLE:
                estado = REVISION_HUMANA
                por_que = _mas(
                    por_que,
                    f"El nombre trae otro número (HUS{', HUS'.join(sorted(otros, key=int))}) y "
                    "está en la carpeta de esta factura: confirme de cuál es.",
                )
        if r.codigo == "COMPRIMIDO" and a.nombre.lower().endswith(".zip"):
            lista, problema = (None, NO_SE_ABRIO) if cerrada else _dentro_del_zip(a.ruta)
            if lista is None:
                zip_sin_abrir.append(a.nombre)
                # El que no se abrió por el servidor no es para que alguien lo
                # mire: es para volver a leer cuando el servidor conteste.
                peor = CON_OBSERVACION if cerrada else REVISION_HUMANA
                estado = max(estado, peor, key=lambda e: _RANGO.get(e, 0))
                por_que = _mas(por_que, problema)
            else:
                for nombre_z, tamano_z in lista:
                    rz = inf.revisar_nombre(nombre_z, clave, tamano_z)
                    if rz.codigo in inf._OBLIGATORIOS_EN_ZIP:
                        en_zip.setdefault(
                            "RIPS" if rz.codigo == "RIPS TXT" else rz.codigo, a.nombre
                        )
                    adentro.append(
                        {
                            "nombre": nombre_z,
                            "tipo": rz.codigo,
                            "estado": _estado_del_documento(rz),
                            "por_que": rz.detalle,
                            "tamano": tamano_z,
                        }
                    )
                por_que = _mas(
                    por_que,
                    f"Trae {inf._es(len(lista))} "
                    + ("archivo." if len(lista) == 1 else "archivos."),
                )
        elif r.codigo == "COMPRIMIDO":
            estado = CON_OBSERVACION
            por_que = _mas(
                por_que, "No es un .zip: el motor no puede ver lo que trae sin descomprimirlo."
            )
        if mirar_pdf and r.codigo in _SIN_RECONOCER and a.nombre.lower().endswith(".pdf"):
            mirados += 0 if cerrada else 1
            if cerrada:
                sugiere, pista = "", NO_SE_ABRIO
            elif mirados > TOPE_PDF:
                sugiere, pista = "", f"No se abrió: se miran por dentro los primeros {TOPE_PDF}."
            else:
                sugiere, pista = _mirar_pdf(a.ruta, a.tamano)
            if sugiere and r.codigo == "SIN CÓDIGO":
                esperado = f"{sugiere}_{inf.NIT_HUS}_HUS{clave}.pdf"
                como = (
                    f"Propuesta por el contenido: {pista[:-1]} "
                    f"({inf.CODIGOS_ANEXO_2[sugiere]}). Ábralo para confirmarlo."
                )
        if estado == MAL_NOMBRADO and not esperado and como:
            por_que, como = _mas(por_que, como), ""
        documentos.append(
            {
                "nombre": a.nombre,
                "tipo": tipo,
                "que_es": que_es
                or inf.CODIGOS_ANEXO_2.get(r.codigo)
                or inf.CONVENCIONES.get(r.codigo)
                or "",
                "estado": estado,
                "por_que": por_que.strip(),
                "nombre_esperado": esperado,
                "como_se_propone": como,
                "carpeta": _relativa(carpeta, raiz),
                "ruta": a.ruta,
                "tamano": a.tamano,
                "contenido_de_esta_factura": contenido,
                "pista_por_contenido": pista,
                "adentro": adentro,
                "en_carpeta_de": en_carpeta_de,
                "nombre_de_otra": nombre_de_otra,
            }
        )
    _marcar_duplicados([d for d in documentos if os.path.dirname(d["ruta"]) not in sin_mirar])
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_DETALLE_1}


def detalle(
    numero: str,
    indexer=None,
    origen: Optional[Path] = None,
    mirar_pdf: bool = False,
    nombres_validos: Optional[dict[str, str]] = None,
    es_una_copia: bool = False,
) -> dict:
    """Una factura, documento por documento, leída AHORA de sus carpetas de Y:
    (no del informe guardado: puede que ya la hayan corregido).

    `indexer`: el índice de soportes del motor, que dice en qué carpetas hay
    archivos con el número de la factura. `mirar_pdf`: abrir además los PDF que
    el nombre no deja reconocer, para ver qué título trae su primera página
    (tarda más: cada PDF viaja por la red). `nombres_validos`: la factura en
    PDF de un paquete ya organizado, con el porqué de que su nombre se dé por
    bueno (lo pide el instructivo de la entidad, o salió del ZIP de la
    factura). `es_una_copia`: lo que se revisa es el paquete ya organizado y
    no las carpetas de Y:; entonces solo cuenta lo que está en él (un RIPS en
    TXT que esté en la carpeta del envío no está en el paquete) y no se mira
    la evidencia del envío ni net22. Los dos los usa `paquete_radicacion`."""
    clave = inf.clave_factura(numero)
    if not clave:
        raise ValueError(f"«{numero}» no es un número de factura.")
    if indexer is None:
        from app.services.soportes_autodiscovery_service import get_indexer

        indexer = get_indexer()
    avisos: list[str] = []
    entradas = indexer.lookup(clave, auto_rebuild=False)
    if getattr(indexer, "_construyendo", False):
        avisos.append(
            "El motor está recorriendo Y: en este momento: puede que todavía no estén todos "
            "los archivos de esta factura."
        )
    carpetas = sorted({os.path.dirname(e["ruta"]) for e in entradas})
    # Las que el SISTEMA no dejó mirar (el servidor no contesta, o sin permiso),
    # con lo que contestó. De ellas se muestra lo que tenía el índice, sin abrir
    # nada y sin concluir que algo falta: «no se pudo mirar» no es «no hay».
    sin_mirar: dict[str, str] = {}
    listados, ilegibles = (
        inf.listar_carpetas(carpetas, hilos=4, sin_mirar=sin_mirar) if carpetas else ({}, {})
    )
    del_indice = [
        inf.Archivo(e["ruta"], e["nombre_archivo"], int(e.get("tamano_kb") or 0) * 1024)
        for e in entradas
    ]

    def listado_de(carpeta: str) -> list:
        # Una carpeta que no se pudo leer: lo que el índice tenía de ella.
        if carpeta in listados:
            return listados[carpeta]
        return [a for a in del_indice if os.path.dirname(a.ruta) == carpeta]

    def facturas_en(carpeta: str) -> int:
        numeros = {clave}
        for a in listado_de(carpeta):
            numeros |= _numeros_en(a.nombre)
        return len(numeros)

    # Lo que está en la carpeta propia de la factura (…\HUS576677) es de ella
    # aunque el nombre traiga otro número: así se ve el archivo mal numerado.
    ajenos: dict[str, str] = {}
    for carpeta in carpetas:
        if inf._factura_de_carpeta(carpeta) == clave:
            for a in listado_de(carpeta):
                for n in _numeros_en(a.nombre) - {clave}:
                    ajenos[n] = clave
    guardada, meta, suyos, conocidas = _lo_guardado(clave, ajenos, origen)
    raiz = str(getattr(indexer, "raiz", "") or meta.get("raiz") or "")
    for carpeta, motivo in sorted(ilegibles.items()):
        avisos.append(f"No se pudo leer la carpeta {_relativa(carpeta, raiz)}: {motivo}")
    if not carpetas and raiz:
        # Sin carpetas que listar no se nota que el servidor no contesta: se
        # pregunta por la de soportes, para que «no hay archivos» no se lea
        # como algo visto hoy.
        dicho = carpetas_del_servidor.mirar(raiz).motivo
        if dicho:
            avisos.append(
                f"El motor no alcanza el servidor de soportes en este momento. {dicho} Lo que "
                "se dice aquí es lo que sabía de su último recorrido."
            )
    mios, _sin_numero = inf.archivos_de_la_factura(clave, carpetas, listado_de, facturas_en, ajenos)

    # Fase 2b: movido tal cual a `_detalle_los_documentos_uno_por_uno`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _detalle_1 = _detalle_los_documentos_uno_por_uno(
        clave=clave,
        conocidas=conocidas,
        mios=mios,
        mirar_pdf=mirar_pdf,
        nombres_validos=nombres_validos,
        raiz=raiz,
        sin_mirar=sin_mirar,
        a=locals().get("a", _NO_EXISTE),
        carpeta=locals().get("carpeta", _NO_EXISTE),
    )
    documentos = _detalle_1["documentos"]
    en_zip = _detalle_1["en_zip"]
    nombres = _detalle_1["nombres"]
    revisiones = _detalle_1["revisiones"]
    zip_sin_abrir = _detalle_1["zip_sin_abrir"]

    # Fase 2b: movido tal cual a `_detalle_lo_obligatorio_y_lo_pendiente`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _detalle_2 = _detalle_lo_obligatorio_y_lo_pendiente(
        carpetas=carpetas,
        documentos=documentos,
        en_zip=en_zip,
        es_una_copia=es_una_copia,
        guardada=guardada,
        nombres=nombres,
        raiz=raiz,
        revisiones=revisiones,
        sin_mirar=sin_mirar,
        zip_sin_abrir=zip_sin_abrir,
    )
    aviso_sin_mirar = _detalle_2["aviso_sin_mirar"]
    cuenta = _detalle_2["cuenta"]
    faltantes = _detalle_2["faltantes"]
    notas = _detalle_2["notas"]
    obligatorios = _detalle_2["obligatorios"]
    pendiente = _detalle_2["pendiente"]
    if _detalle_2["estado_paquete"] is not _NO_EXISTE:
        estado_paquete = _detalle_2["estado_paquete"]

    del_informe = None
    if guardada:
        del_informe = {
            "entidad": guardada["entidad"],
            "mes_texto": rf.mes_texto(guardada["mes"]),
            "quien": guardada["quien"],
            "envio": guardada["envio"],
            "valor": guardada["valor"],
            "f_factura": guardada["f_factura"],
            "f_radicacion": guardada["f_radicacion"],
            "estado": guardada["estado"],
            "estado_texto": ESTADOS.get(guardada["estado"], guardada["estado"]),
            "por_que": guardada["por_que"],
            "veredicto": guardada["veredicto"],
            "dias": guardada["dias"],
            "evidencia": guardada["evidencia"],
            "generado_en": meta.get("generado_en"),
            "hallazgos": [
                {"codigo": c, "corto": CATALOGO[c].corto, "grupo": CATALOGO[c].grupo}
                for c in suyos
                if c in CATALOGO
            ],
        }
    # La carpeta del envío que el informe miró, si la factura está radicada.
    principal = (
        guardada["carpeta"] if guardada and guardada["estado"] == inf.ESTADO_RADICADA else ""
    )
    return {
        "factura": f"HUS{clave}",
        "leido_en": datetime.now().isoformat(timespec="seconds"),
        "del_informe": del_informe,
        "carpetas": [
            {
                "carpeta": _relativa(c, raiz),
                "ruta": c,
                "archivos": sum(1 for a in mios.values() if os.path.dirname(a.ruta) == c),
            }
            for c in carpetas
        ],
        "obligatorios": obligatorios,
        "documentos": documentos,
        "faltantes": faltantes,
        "notas": notas,
        "envios": (
            []
            if es_una_copia
            else _evidencia_de_los_envios(carpetas, listados, clave, raiz, principal)
        ),
        "net22": None if es_una_copia else _en_net22(guardada),
        "cuenta": {
            "documentos": len(documentos),
            "validados": cuenta[VALIDADO],
            "con_observacion": cuenta[CON_OBSERVACION],
            "mal_nombrados": cuenta[MAL_NOMBRADO],
            "duplicados": cuenta[DUPLICADO],
            "revision_humana": cuenta[REVISION_HUMANA],
            "faltantes": len(faltantes),
        },
        "paquete": {"estado": estado_paquete, "pendiente": pendiente},
        # «» si se abrieron todas sus carpetas; si no, por qué no (18-11-2026).
        "sin_mirar": aviso_sin_mirar,
        "pdf_mirados": bool(mirar_pdf),
        "pdf_sin_reconocer": sum(
            1
            for d in documentos
            if d["tipo"] in _SIN_RECONOCER and d["nombre"].lower().endswith(".pdf")
        ),
        "avisos": avisos,
    }
