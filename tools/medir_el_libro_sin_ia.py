"""medir_el_libro_sin_ia.py — El libro de glosas entero por el motor, sin la IA (24-11-2026).

Yesid, 24-11-2026, después de un día entero con una sola glosa (PROTEGER,
HUS0000574344): «Si para contestar una glosa nos estamos demorando todo este
tiempo, ¿qué va a pasar cuando tengamos que procesar 1.000 glosas de diferentes
entidades, cada una con criterios, contratos y condiciones distintas? … Necesito
que identifiques los errores, propongas mejoras y hagas que esto funcione.»

Ir factura por factura con la IA de verdad no escala: 10 minutos por 3 renglones,
y cada error se descubre al bajar el PDF. Esta herramienta mide el libro COMPLETO
de una vez, gratis y en minutos, y dice dónde está el trabajo.

QUÉ HACE
--------
  1. Copia la base del motor (no la toca: la lee con la copia de seguridad de
     SQLite, que sirve con el motor corriendo).
  2. Toma las glosas del libro que se le digan (por facturas, por el día en que
     se cargaron o por entidad) y sus renglones.
  3. Los junta como «⚡ Analizar todos» (MG-24: la misma glosa del libro, el mismo
     código y la misma observación; en las de tarifa, el mismo servicio), con el
     mismo texto que arma la pantalla.
  4. Pasa cada grupo por el mismo camino de «Analizar glosa» (`_analizar_impl`),
     con la IA APAGADA: una IA falsa que solo repite la objeción
     (`medir_bateria_sin_ia.texto_falso`, variante «contesta»).
  5. Anota de cada grupo:
       - CAMINO: si el motor lo contestó solo (texto fijo con los datos del
         caso) o si necesitó la IA;
       - el VEREDICTO del motor: LISTO, LISTO con un dato que falta, o NO
         LISTO y por qué;
       - cuánto tardó.
  6. Deja un Excel con el mapa:
       - RESUMEN: cuántos grupos, renglones y plata salen solos y cuántos
         necesitan la IA;
       - NECESITAN LA IA: por causal y entidad, de mayor a menor. Cada renglón
         es una respuesta armada con datos por construir, que sirve para todas
         las glosas de ese tipo;
       - NO LISTO DEL MOTOR: lo que el motor frena aunque no escriba la IA, por
         motivo. Son datos o reglas que faltan;
       - POR ENTIDAD y GRUPOS (el detalle).

  Con la IA falsa, el veredicto de un grupo que va a la IA no dice nada de la
  calidad (el texto es de mentira): lo que importa de esos es que van a la IA.
  El de un grupo que el motor contesta solo sí es el de verdad.

QUÉ NO TOCA
-----------
  · No llama a ninguna IA y apaga la red del proceso (lo de `medir_bateria_sin_ia`).
  · No toca la base del motor: trabaja sobre la copia, en la carpeta de salida.
  · No graba glosas ni resultados (GLOSA_GRABAR_GLOSAS=0,
    RESULTADOS_ANALISIS_EN_DISCO=0) y no escribe .pyc en el repositorio.
  · Sin --con-expediente no lee los soportes de Y: (el expediente sale vacío, como
    en la batería). Con --con-expediente usa el índice del PC: es más lento.
  · El Excel no lleva el nombre de ningún paciente.

USO (PowerShell en C:\\motor-glosas\\repo, sesión normal, sin administrador)
--------------------------------------------------------------------------
  venv\\Scripts\\python.exe tools\\medir_el_libro_sin_ia.py --cargadas-el 2026-11-17
  venv\\Scripts\\python.exe tools\\medir_el_libro_sin_ia.py --facturas HUS0000574344 HUS0000574652
  venv\\Scripts\\python.exe tools\\medir_el_libro_sin_ia.py --cargadas-el 2026-11-17 --entidad PROTEGER

  La salida va a D:\\USUARIO CARTERA\\Documents\\MEDICION_DEL_LIBRO (o a la carpeta
  temporal, si esa no existe), nunca dentro del repositorio. Se cambia con --salida.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # ni un .pyc dentro del repositorio

import argparse  # noqa: E402
import asyncio  # noqa: E402
import collections  # noqa: E402
import datetime as dt  # noqa: E402
import os  # noqa: E402
import sqlite3  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

_DOCUMENTOS_DEL_PC = Path(r"D:\USUARIO CARTERA\Documents")
MAXIMO_DE_SERVICIOS_EN_EL_TEXTO = 60  # el MAX de `_textoDelGrupo` en static/index.html


def salida_por_defecto() -> Path:
    if _DOCUMENTOS_DEL_PC.is_dir():
        return _DOCUMENTOS_DEL_PC / "MEDICION_DEL_LIBRO"
    return Path(tempfile.gettempdir()) / "medicion_del_libro"


# ─────────────────────────────────────────────────────────────────────────
# El texto de la pantalla (static/index.html), en Python
# ─────────────────────────────────────────────────────────────────────────
def pesos(valor: Any) -> str:
    """Como `fmtCOP` de la pantalla: «$ 1.012.500». Es el formato del papel."""
    from app.services.dictamen_pdf import formatear_cop

    return formatear_cop(valor)


def texto_del_concepto(c: Any) -> str:
    """El texto de un renglón, como `cargarConceptoDeFactura` en la pantalla."""
    partes = [
        getattr(c, "codigo_glosa", None),
        getattr(c, "nombre_glosa", None),
        f"CUPS {c.cups_codigo}" if getattr(c, "cups_codigo", None) else None,
        getattr(c, "cups_descripcion", None),
        f"Valor objetado: {pesos(c.valor_objetado)}"
        if (getattr(c, "valor_objetado", 0) or 0) > 0
        else None,
        getattr(c, "observacion_eps", None),
    ]
    return " - ".join(str(p) for p in partes if p and str(p).strip())


def texto_del_grupo(primero: Any, gemelos: list) -> str:
    """El texto de un grupo, como `_textoDelGrupo` en la pantalla (MG-24)."""
    from app.services.respuesta_del_concepto import sin_la_cifra_pegada

    todos = [primero, *gemelos]
    total = sum(float(getattr(x, "valor_objetado", 0) or 0) for x in todos)
    valor_de: dict[str, float] = {}  # cada servicio con su valor, en orden
    for x in todos:
        cups = getattr(x, "cups_codigo", None)
        s = (
            (f"CUPS {cups} " if cups else "") + (getattr(x, "cups_descripcion", None) or "")
        ).strip()
        if s:
            valor_de[s] = valor_de.get(s, 0.0) + float(getattr(x, "valor_objetado", 0) or 0)
    servicios = list(valor_de)
    lista = "; ".join(
        f"{s} ({pesos(valor_de[s])})" if valor_de[s] > 0 else s
        for s in servicios[:MAXIMO_DE_SERVICIOS_EN_EL_TEXTO]
    )
    if len(servicios) > MAXIMO_DE_SERVICIOS_EN_EL_TEXTO:
        lista += f"; y {len(servicios) - MAXIMO_DE_SERVICIOS_EN_EL_TEXTO} servicios más"
    observacion = getattr(primero, "observacion_eps", None)
    partes = [
        getattr(primero, "codigo_glosa", None),
        getattr(primero, "nombre_glosa", None),
        f"LA MISMA GLOSA EN {len(todos)} RENGLONES DE LA FACTURA" + (f": {lista}" if lista else ""),
        f"Valor objetado: {pesos(total)}" if total > 0 else None,
        sin_la_cifra_pegada(observacion) if observacion else None,
    ]
    return " - ".join(str(p) for p in partes if p and str(p).strip())


def agrupar(conceptos: list) -> list[tuple[Any, list]]:
    """Los grupos de «⚡ Analizar todos»: (el que se analiza, sus gemelos), en el
    orden de la factura. La llave es la del servidor (`llave_del_grupo`)."""
    from app.services.respuesta_del_concepto import llave_del_grupo

    grupos: dict[tuple, tuple[Any, list]] = {}
    salida: list[tuple[Any, list]] = []
    for c in conceptos:
        llave = llave_del_grupo(c)
        if llave[0] != "SOLO" and llave in grupos:
            grupos[llave][1].append(c)
            continue
        par = (c, [])
        if llave[0] != "SOLO":
            grupos[llave] = par
        salida.append(par)
    return salida


# ─────────────────────────────────────────────────────────────────────────
# Lo que se anota de cada grupo
# ─────────────────────────────────────────────────────────────────────────
def veredicto(resultado: dict) -> str:
    if resultado.get("bloqueado_para_radicar"):
        return "NO LISTO"
    if resultado.get("faltan_datos"):
        return "LISTO, falta un dato"
    return "LISTO"


def familia(codigo: str) -> str:
    return (codigo or "")[:2].upper() or "—"


def cuentas(filas: list[dict]) -> dict:
    """Las cuentas del RESUMEN."""
    total = len(filas)
    solos = [f for f in filas if f["camino"] == "MOTOR"]
    ia = [f for f in filas if f["camino"] == "IA"]
    errores = [f for f in filas if f["camino"] == "ERROR"]

    def _suma(xs: list[dict], k: str) -> float:
        return sum(float(x.get(k) or 0) for x in xs)

    return {
        "grupos": total,
        "renglones": int(_suma(filas, "renglones")),
        "valor": _suma(filas, "valor"),
        "grupos_motor": len(solos),
        "renglones_motor": int(_suma(solos, "renglones")),
        "valor_motor": _suma(solos, "valor"),
        "grupos_ia": len(ia),
        "renglones_ia": int(_suma(ia, "renglones")),
        "valor_ia": _suma(ia, "valor"),
        "errores": len(errores),
        "motor_listo": sum(1 for f in solos if f["veredicto"] == "LISTO"),
        "motor_listo_dato": sum(1 for f in solos if f["veredicto"] == "LISTO, falta un dato"),
        "motor_no_listo": sum(1 for f in solos if f["veredicto"] == "NO LISTO"),
        "segundos": round(_suma(filas, "segundos"), 1),
    }


def tablas_del_mapa(filas: list[dict]) -> dict[str, list[list]]:
    """Las hojas del Excel, como listas de renglones (la primera es el encabezado)."""
    c = cuentas(filas)

    def _pct(a: float, b: float) -> str:
        return f"{(100 * a / b):.0f} %" if b else "—"

    resumen = [
        ["Qué", "Grupos", "Renglones", "Valor objetado", "% de los renglones"],
        ["Todo lo medido", c["grupos"], c["renglones"], c["valor"], "100 %"],
        [
            "Lo contesta el motor solo (sin la IA)",
            c["grupos_motor"],
            c["renglones_motor"],
            c["valor_motor"],
            _pct(c["renglones_motor"], c["renglones"]),
        ],
        [
            "Necesita la IA",
            c["grupos_ia"],
            c["renglones_ia"],
            c["valor_ia"],
            _pct(c["renglones_ia"], c["renglones"]),
        ],
        ["Error al analizar", c["errores"], "", "", ""],
        ["", "", "", "", ""],
        ["De lo que contesta el motor solo:", "", "", "", ""],
        ["  LISTO", c["motor_listo"], "", "", ""],
        ["  LISTO, falta un dato", c["motor_listo_dato"], "", "", ""],
        ["  NO LISTO", c["motor_no_listo"], "", "", ""],
        ["", "", "", "", ""],
        ["Tiempo total (segundos)", c["segundos"], "", "", ""],
    ]

    # Lo que necesita la IA, por causal y entidad: lo que hay que construir.
    por_causal: dict[tuple, dict] = collections.defaultdict(
        lambda: {"grupos": 0, "renglones": 0, "valor": 0.0, "facturas": set(), "ejemplo": ""}
    )
    for f in filas:
        if f["camino"] != "IA":
            continue
        d = por_causal[(f["codigo"], f["entidad"])]
        d["grupos"] += 1
        d["renglones"] += f["renglones"]
        d["valor"] += f["valor"]
        d["facturas"].add(f["factura"])
        if not d["ejemplo"]:
            d["ejemplo"] = f["observacion"][:220]
    necesitan = [
        [
            "Código",
            "Causal",
            "Entidad",
            "Grupos",
            "Renglones",
            "Valor",
            "Facturas",
            "Ejemplo de la observación",
        ]
    ]
    for (codigo, entidad), d in sorted(
        por_causal.items(), key=lambda kv: (-kv[1]["renglones"], -kv[1]["valor"])
    ):
        necesitan.append(
            [
                codigo,
                _causal(codigo),
                entidad,
                d["grupos"],
                d["renglones"],
                d["valor"],
                len(d["facturas"]),
                d["ejemplo"],
            ]
        )

    # Lo que el motor frena aunque no escriba la IA.
    por_motivo: dict[str, dict] = collections.defaultdict(
        lambda: {"grupos": 0, "renglones": 0, "valor": 0.0, "codigos": collections.Counter()}
    )
    for f in filas:
        if f["camino"] != "MOTOR" or f["veredicto"] != "NO LISTO":
            continue
        for m in f["motivos"] or ["(sin motivo anotado)"]:
            d = por_motivo[m]
            d["grupos"] += 1
            d["renglones"] += f["renglones"]
            d["valor"] += f["valor"]
            d["codigos"][f["codigo"]] += 1
    no_listo = [["Motivo", "Grupos", "Renglones", "Valor", "Códigos"]]
    for motivo, d in sorted(por_motivo.items(), key=lambda kv: -kv[1]["renglones"]):
        no_listo.append(
            [
                motivo,
                d["grupos"],
                d["renglones"],
                d["valor"],
                ", ".join(f"{k} ({n})" for k, n in d["codigos"].most_common(6)),
            ]
        )

    por_entidad: dict[str, dict] = collections.defaultdict(
        lambda: {"grupos": 0, "renglones": 0, "valor": 0.0, "motor": 0, "ia": 0, "no_listo": 0}
    )
    for f in filas:
        d = por_entidad[f["entidad"]]
        d["grupos"] += 1
        d["renglones"] += f["renglones"]
        d["valor"] += f["valor"]
        d["motor"] += f["camino"] == "MOTOR"
        d["ia"] += f["camino"] == "IA"
        d["no_listo"] += f["camino"] == "MOTOR" and f["veredicto"] == "NO LISTO"
    entidades = [
        [
            "Entidad",
            "Grupos",
            "Renglones",
            "Valor",
            "Los contesta el motor",
            "Necesitan la IA",
            "NO LISTO del motor",
        ]
    ]
    for entidad, d in sorted(por_entidad.items(), key=lambda kv: -kv[1]["renglones"]):
        entidades.append(
            [entidad, d["grupos"], d["renglones"], d["valor"], d["motor"], d["ia"], d["no_listo"]]
        )

    grupos = [
        [
            "Factura",
            "Entidad",
            "Código",
            "Causal",
            "Renglones",
            "Valor",
            "Camino",
            "Cómo lo contestó",
            "Veredicto",
            "Motivos (NO LISTO)",
            "Datos que faltan",
            "Segundos",
            "Servicio",
            "Observación de la entidad",
            "Escrito del motor (sin la IA)",
        ]
    ]
    for f in filas:
        grupos.append(
            [
                f["factura"],
                f["entidad"],
                f["codigo"],
                _causal(f["codigo"]),
                f["renglones"],
                f["valor"],
                f["camino"],
                f["modelo"],
                f["veredicto"],
                "; ".join(f["motivos"]),
                "; ".join(f["faltan"]),
                f["segundos"],
                f["servicio"],
                f["observacion"][:500],
                # 24-11-2026: lo que escribió el motor, para ver por qué sale NO LISTO
                # sin abrir la factura. Lo de la IA de mentira no se muestra.
                (f.get("escrito") or "")[:3000] if f["camino"] == "MOTOR" else "",
            ]
        )
    return {
        "RESUMEN": resumen,
        "NECESITAN LA IA": necesitan,
        "NO LISTO DEL MOTOR": no_listo,
        "POR ENTIDAD": entidades,
        "GRUPOS": grupos,
    }


def escrito_plano(r: dict) -> str:
    """El escrito del resultado en texto plano (el argumento, sin las marcas)."""
    for clave in ("argumento", "dictamen_texto"):
        if r.get(clave):
            return str(r[clave])
    html = str(r.get("dictamen") or "")
    if not html:
        return ""
    try:
        from app.utils.html_a_texto import dictamen_a_texto_plano

        return dictamen_a_texto_plano(html)
    except Exception:  # noqa: BLE001 — sin conversor, el texto sin etiquetas
        import re as _re

        return _re.sub(r"<[^>]+>", " ", html)


def _causal(codigo: str) -> str:
    try:
        from app.services.catalogo_glosas import CATALOGO_COMPLETO

        return CATALOGO_COMPLETO.get((codigo or "").strip().upper(), "")
    except Exception:  # noqa: BLE001 — sin catálogo, sin descripción
        return ""


def escribir_excel(filas: list[dict], ruta: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    libro = Workbook()
    libro.remove(libro.active)
    for nombre, renglones in tablas_del_mapa(filas).items():
        hoja = libro.create_sheet(nombre[:31])
        for r in renglones:
            hoja.append(r)
        for celda in hoja[1]:
            celda.font = Font(bold=True, color="FFFFFF")
            celda.fill = PatternFill("solid", fgColor="0B3D91")
            celda.alignment = Alignment(wrap_text=True, vertical="center")
        for columna in hoja.columns:
            letra = columna[0].column_letter
            largo = max(len(str(c.value or "")) for c in columna[:200])
            hoja.column_dimensions[letra].width = min(max(10, largo + 2), 60)
            for c in columna[1:]:
                if isinstance(c.value, float):
                    c.number_format = '"$" #,##0'
        hoja.freeze_panes = "A2"
    libro.save(ruta)


# ─────────────────────────────────────────────────────────────────────────
# La copia de la base y las glosas del libro
# ─────────────────────────────────────────────────────────────────────────
def base_del_motor(repo: Path, indicada: str) -> Path:
    if indicada:
        return Path(indicada).resolve()
    for candidata in (repo / "data" / "motorglosas.db", repo / "glosas.db"):
        if candidata.is_file():
            return candidata.resolve()
    raise SystemExit(
        "No encontré la base del motor (data\\motorglosas.db ni glosas.db). Pásela con --base."
    )


def archivo_de_la_base(url: str) -> Path:
    """De `sqlite:///C:/…/motor.db` al archivo."""
    return Path(url.replace("sqlite:///", "", 1)).resolve()


def copiar_la_base(origen: Path, destino: Path) -> None:
    """Copia consistente aunque el motor esté escribiendo (copia de seguridad de SQLite)."""
    for sufijo in ("", "-wal", "-shm", "-journal"):
        Path(str(destino) + sufijo).unlink(missing_ok=True)
    fuente = sqlite3.connect(f"file:{origen.as_posix()}?mode=ro", uri=True)
    copia = sqlite3.connect(str(destino))
    try:
        fuente.backup(copia)
    finally:
        copia.close()
        fuente.close()


def glosas_del_libro(db: Any, args: argparse.Namespace) -> list:
    """Las glosas del libro que se miden: las que tienen renglones, sin las copias
    ocultas (PN-82)."""
    from app.models.db import ConceptoGlosaRecord, GlosaRecord

    q = db.query(GlosaRecord).filter(
        GlosaRecord.id.in_(db.query(ConceptoGlosaRecord.glosa_id).distinct())
    )
    q = q.filter((GlosaRecord.estado.is_(None)) | (GlosaRecord.estado != "DUPLICADA_OCULTA"))
    if args.facturas:
        q = q.filter(GlosaRecord.factura.in_([f.strip().upper() for f in args.facturas]))
    if args.cargadas_el:
        dia = dt.date.fromisoformat(args.cargadas_el)
        q = q.filter(
            GlosaRecord.creado_en >= dt.datetime.combine(dia, dt.time.min),
            GlosaRecord.creado_en < dt.datetime.combine(dia + dt.timedelta(days=1), dt.time.min),
        )
    glosas = q.order_by(GlosaRecord.factura, GlosaRecord.id).all()
    if args.entidad:
        aguja = args.entidad.strip().upper()
        glosas = [g for g in glosas if aguja in (g.eps or "").upper()]
    return glosas[: args.maximo] if args.maximo else glosas


def _fecha(valor: Any) -> str | None:
    if not valor:
        return None
    return valor.date().isoformat() if hasattr(valor, "date") else str(valor)[:10]


# ─────────────────────────────────────────────────────────────────────────
# La corrida
# ─────────────────────────────────────────────────────────────────────────
def correr(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    salida = Path(args.salida).resolve()
    if salida == repo or repo in salida.parents:
        raise SystemExit("La salida no puede quedar dentro del repositorio.")
    salida.mkdir(parents=True, exist_ok=True)
    origen = base_del_motor(repo, args.base)
    copia = salida / "copia_de_la_base.db"
    print(f"Copiando la base del motor ({origen}) a {copia} …", flush=True)
    copiar_la_base(origen, copia)

    os.chdir(repo)
    sys.path.insert(0, str(repo))
    sys.path.insert(0, str(repo / "tools"))
    import medir_bateria_sin_ia as mb  # la IA falsa, la red apagada, el entorno

    foto_antes = mb.archivos_del_repo(repo)
    intentos_de_red: list[str] = []
    mb.preparar_entorno(copia)
    mb.apagar_la_red(intentos_de_red)

    from app.core import config as _config

    _config.Settings.model_config["env_file"] = None  # ni el .env del motor
    _config.get_settings.cache_clear()
    if "app.database" in sys.modules:
        raise SystemExit("La base del motor ya estaba abierta: no se corre nada.")
    import app.database as database

    usada = archivo_de_la_base(str(database.engine.url))
    if usada != copia.resolve():
        raise SystemExit(f"El motor no quedó apuntando a la copia ({usada}).")

    import app.main as app_main

    async def _arrancar() -> None:
        async with app_main.lifespan(app_main.app):
            pass

    asyncio.run(_arrancar())

    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.api.routers.analizar import _analizar_impl, get_glosa_service
    from app.models.db import ConceptoGlosaRecord, UsuarioRecord
    from app.services.repeticion_glosas import bloquear_la_ia
    from fastapi import HTTPException

    if not args.con_expediente:

        class _SinSoportes:
            def lookup(self, factura, auto_rebuild=True):  # noqa: ANN001
                return []

            def stats(self):
                return {}

        sas.get_indexer = lambda: _SinSoportes()
        gs._fechas_del_rips = lambda data: None  # noqa: ARG005

    caso_actual: dict = {}
    llamadas: list[str] = []

    async def _ia_falsa(self, system, user, eps="", codigo="", **k):  # noqa: ANN001, ARG001
        llamadas.append(codigo)
        texto = mb.texto_falso("contesta", codigo, system, user, caso_actual)
        return f"<paciente>N/A</paciente><argumento>{texto}</argumento>", "falsa/contesta"

    gs.GlosaService._llamar_ia = _ia_falsa
    bloqueadas: list[str] = []
    servicio = get_glosa_service()
    bloquear_la_ia(servicio, bloqueadas)

    db = database.SessionLocal()
    try:
        glosas = glosas_del_libro(db, args)
        usuario = (
            db.query(UsuarioRecord)
            .filter(UsuarioRecord.activo == 1)
            .order_by(UsuarioRecord.id)
            .first()
        )
        if usuario is None:
            raise SystemExit("La copia de la base no tiene ningún usuario activo.")
        usuario_id = usuario.id
        trabajos = []
        for g in glosas:
            conceptos = (
                db.query(ConceptoGlosaRecord)
                .filter(ConceptoGlosaRecord.glosa_id == g.id)
                .order_by(ConceptoGlosaRecord.id)
                .all()
            )
            for primero, gemelos in agrupar(conceptos):
                todos = [primero, *gemelos]
                trabajos.append(
                    {
                        "factura": g.factura or "",
                        "entidad": g.eps or "",
                        "etapa": g.etapa or "INICIAL",
                        "radicacion": _fecha(getattr(g, "fecha_radicacion_factura", None)),
                        "recepcion": _fecha(getattr(g, "fecha_recepcion", None)),
                        "codigo": (primero.codigo_glosa or "").strip().upper(),
                        "renglones": len(todos),
                        "valor": float(sum(float(x.valor_objetado or 0) for x in todos)),
                        "servicio": " / ".join(
                            dict.fromkeys(
                                " ".join(p for p in (x.cups_codigo, x.cups_descripcion) if p)
                                for x in todos
                            )
                        )[:300],
                        "observacion": (primero.observacion_eps or "").strip(),
                        "texto": texto_del_grupo(primero, gemelos)
                        if gemelos
                        else texto_del_concepto(primero),
                    }
                )
    finally:
        db.close()

    print(
        f"{len(glosas)} glosa(s) del libro, {len(trabajos)} grupo(s) para analizar, "
        f"sin la IA{' y con el expediente' if args.con_expediente else ''}.",
        flush=True,
    )

    async def _uno(t: dict) -> dict:
        db = database.SessionLocal()
        try:
            yo = db.get(UsuarioRecord, usuario_id)
            r = await _analizar_impl(
                eps=t["entidad"],
                etapa=t["etapa"],
                fecha_radicacion=t["radicacion"],
                fecha_recepcion=t["recepcion"],
                valor_aceptado="0",
                tabla_excel=t["texto"],
                numero_factura=t["factura"],
                numero_radicado=None,
                tono="conciliador",
                modo_respuesta="defender",
                valor_aceptado_parcial=0.0,
                usar_pdf_nativo_soportes=False,
                trace_id=None,
                archivos=None,
                db=db,
                service=servicio,
                current_user=yo,
            )
            return {
                "ok": True,
                "r": r.model_dump(mode="json") if hasattr(r, "model_dump") else dict(r),
            }
        except HTTPException as e:
            return {"ok": False, "error": f"{e.status_code}: {e.detail}"}
        except Exception as e:  # noqa: BLE001 — cada grupo se informa
            return {"ok": False, "error": f"{type(e).__name__}: {e}"[:400]}
        finally:
            db.close()

    async def _todos() -> list[dict]:
        filas = []
        for n, t in enumerate(trabajos, 1):
            caso_actual.clear()
            caso_actual.update({"glosa": t["texto"], "codigo_principal": t["codigo"]})
            antes = len(llamadas)
            inicio = time.monotonic()
            corrida = await _uno(t)
            seg = round(time.monotonic() - inicio, 1)
            r = corrida.get("r") or {}
            usa_ia = len(llamadas) > antes
            fila = {
                **{
                    k: t[k]
                    for k in (
                        "factura",
                        "entidad",
                        "codigo",
                        "renglones",
                        "valor",
                        "servicio",
                        "observacion",
                    )
                },
                "camino": "ERROR" if not corrida.get("ok") else ("IA" if usa_ia else "MOTOR"),
                "modelo": corrida.get("error") or (r.get("modelo_ia") or ""),
                "veredicto": veredicto(r) if corrida.get("ok") else "ERROR",
                "motivos": [str(m) for m in (r.get("motivos_bloqueo") or [])],
                "faltan": [str(m) for m in (r.get("faltan_datos") or [])],
                "segundos": seg,
                "escrito": escrito_plano(r),
            }
            filas.append(fila)
            print(
                f"[{n}/{len(trabajos)}] {t['factura']} {t['codigo']} ×{t['renglones']} · "
                f"{fila['camino']} · {fila['veredicto']} · {seg:.1f} s"
                + (f" · {'; '.join(fila['motivos'])[:140]}" if fila["motivos"] else ""),
                flush=True,
            )
        return filas

    filas = asyncio.run(_todos())
    database.engine.dispose()

    ahora = dt.datetime.now().strftime("%Y%m%d_%H%M")
    excel = salida / f"MEDICION_DEL_LIBRO_{ahora}.xlsx"
    escribir_excel(filas, excel)
    c = cuentas(filas)
    print()
    print(
        f"Lo contesta el motor solo: {c['grupos_motor']} de {c['grupos']} grupos "
        f"({c['renglones_motor']} de {c['renglones']} renglones). "
        f"Necesitan la IA: {c['grupos_ia']} grupos. Errores: {c['errores']}."
    )
    print(
        f"De lo que contesta el motor solo: {c['motor_listo']} LISTO, "
        f"{c['motor_listo_dato']} LISTO con un dato que falta, {c['motor_no_listo']} NO LISTO."
    )
    print(f"El mapa quedó en: {excel}")
    if intentos_de_red or bloqueadas:
        print(
            f"[OJO] Intentos de salir a la red: {len(intentos_de_red) + len(bloqueadas)} (bloqueados)."
        )
    cambiados = sorted(p for p, tt in mb.archivos_del_repo(repo).items() if foto_antes.get(p) != tt)
    if cambiados:
        print(f"[OJO] cambiaron {len(cambiados)} archivo(s) del repositorio: {cambiados[:5]}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--facturas", nargs="*", default=[], help="HUS0000574344 HUS0000574652 …")
    p.add_argument(
        "--cargadas-el", default="", help="AAAA-MM-DD: las glosas que se cargaron ese día"
    )
    p.add_argument("--entidad", default="", help="solo las de esta entidad (parte del nombre)")
    p.add_argument("--maximo", type=int, default=0, help="como mucho estas glosas del libro")
    p.add_argument(
        "--con-expediente", action="store_true", help="usar los soportes de Y: (más lento)"
    )
    p.add_argument(
        "--base", default="", help="la base del motor (por defecto data\\motorglosas.db)"
    )
    p.add_argument("--repo", default=os.getcwd(), help="raíz del repositorio del motor")
    p.add_argument("--salida", default=str(salida_por_defecto()))
    args = p.parse_args(argv)
    if not (args.facturas or args.cargadas_el or args.entidad):
        p.error("Diga qué medir: --facturas, --cargadas-el o --entidad.")
    return correr(args)


if __name__ == "__main__":
    raise SystemExit(main())
