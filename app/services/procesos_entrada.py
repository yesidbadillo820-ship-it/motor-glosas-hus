"""Los procesos de la entrada única: quién subió qué, qué se hizo y qué salió (06-11-2026).

Yesid: «Quiero que cada proceso tenga un identificador único y un historial.
Debemos poder conocer: quién cargó el Excel, qué archivo se procesó, qué bots se
ejecutaron, qué reglas se aplicaron, qué errores aparecieron, qué decisiones se
tomaron, quién autorizó, qué se envió, qué evidencia quedó guardada.»

- El proceso: `ProcesoEntradaRecord` (código PRC-AAAAMMDD-xxxxxx, el archivo con
  su huella SHA-256, el estado y el resultado).
- El historial: `audit_log`, tabla «procesos_entrada», un renglón por paso
  (RECIBIDO, PASO, REGLAS, INCIDENCIAS, TERMINADO, ERROR, AUTORIZACION…). Es el
  mismo registro de auditoría de todo el motor.
- La revisión (`entrada_unica.analizar_libro`) corre aparte, en un hilo, y la
  pantalla pregunta cómo va: un libro grande en el PC de cartera no debe dejar
  una conexión esperando (el túnel corta a los 100 s, ver `por_detras.py`).
  Mientras corre, `/sistema/ocupacion` lo cuenta y el autodespliegue no reinicia
  el motor. Si aun así se reinicia, el proceso queda «interrumpido» y se dice.

Nada de aquí envía a una entidad, carga a la bandeja o llama a la IA.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import threading
import time
from datetime import date, timedelta
from io import BytesIO
from typing import Any, Callable, Iterable, Optional

from pathlib import Path

from sqlalchemy.orm import Session

from app.core.logging_utils import logger
from app.core.tz import TZ_BOGOTA, a_utc, ahora_utc
from app.models.db import (
    ROL_COORDINADOR,
    ROL_SUPER_ADMIN,
    AuditLogRecord,
    GlosaRecord,
    ProcesoEntradaRecord,
    SugerenciaRecord,
)
from app.services import bots_hus, buzon, cola_bots, envios_factura
from app.services.entrada_unica import BOT, REGLAS, analizar_libro

TABLA = "procesos_entrada"
EN_CURSO, TERMINADO, ERROR, INTERRUMPIDO = "EN_CURSO", "TERMINADO", "ERROR", "INTERRUMPIDO"
# Un proceso que no corre en este motor y lleva más de esto, se interrumpió.
_GRACIA = timedelta(minutes=2)
# Las decisiones que se pueden anotar en un proceso (por ahora, la autorización
# de cargar a la bandeja). Cada una dice quién y cuándo.
DECISIONES = {
    "IMPORTAR_BANDEJA": "autorizó cargar las glosas a la bandeja (importación de recepción)",
}

# Con qué se abre una sesión de base en el hilo. Las pruebas la cambian.
fabrica_sesion: Optional[Callable[[], Session]] = None
# Los libros que se guardan en el motor (06-11-2026, entrega 2): el robot de MUTUAL
# baja el del proceso para la revisión previa. Se guardan los últimos.
MAX_LIBROS_GUARDADOS = 50


def _carpeta_libros() -> Path:
    return envios_factura.carpeta() / "libros"


def _nombre_del_libro(proceso: ProcesoEntradaRecord) -> str:
    # Con la huella: si la base se reinicia y un número se repite, no se entrega
    # el libro de otro proceso.
    return f"{proceso.id}_{proceso.archivo_sha256[:12]}.xlsx"


def ruta_del_libro(proceso: ProcesoEntradaRecord) -> Optional[Path]:
    ruta = _carpeta_libros() / _nombre_del_libro(proceso)
    return ruta if ruta.is_file() else None


def _guardar_libro(proceso: ProcesoEntradaRecord, contenido: bytes) -> None:
    try:
        carpeta = _carpeta_libros()
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / _nombre_del_libro(proceso)).write_bytes(contenido)
        viejos = sorted(carpeta.glob("*.xlsx"), key=lambda f: f.stat().st_mtime, reverse=True)
        for f in viejos[MAX_LIBROS_GUARDADOS:]:
            f.unlink(missing_ok=True)
    except OSError as e:
        logger.warning(f"[ENTRADA] No se pudo guardar el libro del proceso {proceso.codigo}: {e}")


_cerrojo = threading.Lock()
_corriendo: set[int] = set()


def en_curso() -> int:
    """Cuántos procesos corren ahora (para `/sistema/ocupacion`)."""
    with _cerrojo:
        return len(_corriendo)


def _codigo() -> str:
    return f"PRC-{ahora_utc():%Y%m%d}-{secrets.token_hex(3)}"


def _evento(
    db: Session,
    proceso: ProcesoEntradaRecord,
    accion: str,
    detalle: str,
    email: str = "",
    rol: str = "",
) -> None:
    db.add(
        AuditLogRecord(
            usuario_email=email or proceso.usuario_email,
            usuario_rol=rol or (proceso.usuario_rol or ""),
            accion=accion,
            tabla=TABLA,
            registro_id=proceso.id,
            detalle=detalle[:1000],
        )
    )


def crear(
    db: Session,
    *,
    usuario: Any,
    archivo_nombre: str,
    contenido: bytes,
    tipo_archivo: Optional[str] = None,
) -> ProcesoEntradaRecord:
    """El proceso de un archivo subido. `tipo_archivo` va cuando ya se sabe qué es (el
    ZIP de COOSALUD, CO-32): entonces no se guarda como libro de Cartera."""
    proceso = ProcesoEntradaRecord(
        codigo=_codigo(),
        usuario_email=usuario.email,
        usuario_nombre=getattr(usuario, "nombre", None),
        usuario_rol=getattr(usuario, "rol", None),
        archivo_nombre=(archivo_nombre or "archivo.xlsx")[:300],
        archivo_sha256=hashlib.sha256(contenido).hexdigest(),
        archivo_bytes=len(contenido),
        tipo_archivo=tipo_archivo,
        estado=EN_CURSO,
        paso_actual="Recibido. Abriendo el paquete…"
        if tipo_archivo
        else "Recibido. Leyendo el libro…",
    )
    db.add(proceso)
    db.flush()
    anterior = (
        db.query(ProcesoEntradaRecord)
        .filter(
            ProcesoEntradaRecord.archivo_sha256 == proceso.archivo_sha256,
            ProcesoEntradaRecord.id != proceso.id,
        )
        .order_by(ProcesoEntradaRecord.id.desc())
        .first()
    )
    detalle = f"«{proceso.archivo_nombre}» ({proceso.archivo_bytes:,} bytes, SHA-256 {proceso.archivo_sha256[:12]}…)"
    if anterior:
        detalle += f". Es el mismo archivo del proceso {anterior.codigo}."
    _evento(db, proceso, "RECIBIDO", detalle)
    db.commit()
    db.refresh(proceso)
    if not tipo_archivo:
        _guardar_libro(proceso, contenido)
    return proceso


def _trabajadas(db: Session) -> Callable[[Iterable[tuple[str, str]]], set[tuple[str, str]]]:
    """Las glosas del libro que el motor ya tiene trabajadas, con la misma regla de
    «Importar recepción» (`recepcion_service.glosa_ya_trabajada`). Una consulta por
    cada 500 facturas, no una por glosa."""
    from app.services.recepcion_service import glosa_ya_trabajada

    def consultar(pares: Iterable[tuple[str, str]]) -> set[tuple[str, str]]:
        buscados = set(pares)
        facturas = sorted({f for f, _ in buscados})
        hechas: set[tuple[str, str]] = set()
        for i in range(0, len(facturas), 500):
            trozo = facturas[i : i + 500]
            for g in db.query(GlosaRecord).filter(GlosaRecord.factura.in_(trozo)).all():
                par = ((g.factura or "").strip().upper(), (g.consecutivo_dgh or "").strip())
                if par in buscados and glosa_ya_trabajada(g):
                    hechas.add(par)
        return hechas

    return consultar


def _va_al_buzon(regla: str) -> bool:
    r = REGLAS.get(regla)
    return r.al_buzon if r is not None else True


def retirar_del_buzon_lo_que_no_va(db: Session) -> int:
    """Cierra en el buzón lo abierto de las reglas que ya no van a él (los avisos
    de plazo, P-177). Lo corre el arranque del motor una vez: así, después de
    fusionar, el buzón del PC queda limpio sin esperar a que se suba otro libro.
    Devuelve cuántas cerró."""
    reglas = [r.id for r in REGLAS.values() if not r.al_buzon]
    cerradas = buzon.retirar_reglas(
        db,
        bot=BOT,
        reglas=reglas,
        motivo=(
            "los avisos de plazo ya no van al buzón; se trabajan en Inicio y en "
            "Vencimientos (decisión de Yesid, 10-11-2026, P-177)."
        ),
    )
    if cerradas:
        db.commit()
    return cerradas


def correr(proceso_id: int, contenido: bytes, hoy: Optional[date] = None) -> None:
    """La revisión completa de un proceso. Corre en un hilo, con su propia sesión."""
    from app.database import SessionLocal

    fabrica = fabrica_sesion or SessionLocal
    db = fabrica()
    inicio = time.monotonic()
    with _cerrojo:
        _corriendo.add(proceso_id)
    try:
        proceso = db.get(ProcesoEntradaRecord, proceso_id)
        if proceso is None:
            return
        try:
            analisis = analizar_libro(contenido, hoy=hoy, trabajadas=_trabajadas(db))
            proceso.tipo_archivo = analisis.tipo_archivo
            hojas = (
                "; ".join(f"{h['nombre']}: {h['tipo']} ({h['filas']})" for h in analisis.hojas)
                or "ninguna"
            )
            _evento(
                db,
                proceso,
                "PASO",
                f"Archivo reconocido como {analisis.tipo_archivo}. Hojas: {hojas}.",
            )
            corrieron = [r["id"] for r in analisis.reglas_aplicadas if r["corrio"]]
            con_hallazgos = [
                f"{r['id']} {r['hallazgos']}" for r in analisis.reglas_aplicadas if r["hallazgos"]
            ]
            _evento(
                db,
                proceso,
                "REGLAS",
                f"Corrieron {len(corrieron)} de {len(REGLAS)} reglas. Con hallazgos: "
                + (", ".join(con_hallazgos) or "ninguna")
                + ".",
            )
            for f in analisis.falta:
                _evento(db, proceso, "FALTA", f"{f['dato']}: {f['porque']}")
            proceso.paso_actual = "Llevando las incidencias al buzón…"
            # Los avisos de plazo no van al buzón (P-177): se siguen contando en
            # el resultado y en el reporte (hoja CASOS).
            al_buzon = [h for h in analisis.hallazgos if _va_al_buzon(h.regla)]
            plazos = len(analisis.hallazgos) - len(al_buzon)
            incidencias = buzon.agrupar(al_buzon, REGLAS, BOT)
            resultado = buzon.registrar(
                db,
                incidencias=incidencias,
                bot=BOT,
                reglas_que_corrieron=[r for r in corrieron if _va_al_buzon(r)],
                entidades_revisadas=[e["entidad"] for e in analisis.entidades],
                proceso_id=proceso.id,
                proceso_codigo=proceso.codigo,
                usuario_email=proceso.usuario_email,
                pagina=f"#/entrada?proceso={proceso.id}",
            )
            _evento(
                db,
                proceso,
                "INCIDENCIAS",
                f"Al buzón: {len(incidencias)} incidencia(s) con {len(al_buzon)} caso(s). "
                + (
                    f"Los {plazos} caso(s) de plazo (vencidas, vencen hoy y críticas) no van "
                    "al buzón: se trabajan en Vencimientos. "
                    if plazos
                    else ""
                )
                + f"Nuevas {resultado['nuevas']}, actualizadas {resultado['actualizadas']}, "
                f"reabiertas {resultado['reabiertas']}, verificadas {resultado['verificadas']}.",
            )
            datos = analisis.como_dict()
            datos["incidencias"] = [
                {
                    "id": i,
                    "regla": inc.regla,
                    "titulo": inc.titulo,
                    "categoria": inc.categoria,
                    "gravedad": inc.gravedad,
                    "ocurrencias": len(inc.ocurrencias),
                    "entidades": len(inc.entidades()),
                    "recomendacion": inc.recomendacion,
                }
                for inc, i in zip(incidencias, resultado["ids"])
            ]
            datos["buzon"] = {k: v for k, v in resultado.items() if k != "ids"}
            proceso.resumen_json = json.dumps(datos, ensure_ascii=False, default=str)
            proceso.estado = TERMINADO
            proceso.paso_actual = None
            proceso.terminado_en = ahora_utc()
            proceso.duracion_s = round(time.monotonic() - inicio, 2)
            _evento(db, proceso, "TERMINADO", f"Terminado en {proceso.duracion_s} s.")
            db.commit()
        except Exception as e:  # noqa: BLE001 — se dice y va al buzón, no se traga
            db.rollback()
            logger.error(f"[entrada única] proceso {proceso_id} falló: {e}", exc_info=True)
            proceso = db.get(ProcesoEntradaRecord, proceso_id)
            proceso.estado = ERROR
            proceso.paso_actual = None
            proceso.error = (
                "El motor no pudo terminar la revisión de este archivo. El problema quedó en el buzón "
                f"para corregirlo ({type(e).__name__})."
            )
            proceso.terminado_en = ahora_utc()
            proceso.duracion_s = round(time.monotonic() - inicio, 2)
            _evento(db, proceso, "ERROR", f"{type(e).__name__}: {str(e)[:400]}")
            buzon.registrar(
                db,
                incidencias=[
                    buzon.Incidencia(
                        bot=BOT,
                        regla="ERROR_DEL_MOTOR",
                        titulo="La entrada única falló al revisar un archivo",
                        tipo="MOTOR",
                        categoria="CODIGO",
                        gravedad="ALTA",
                        recomendacion="Hay que corregir el motor: el archivo y el error quedaron en el proceso.",
                        ocurrencias=[
                            {
                                "entidad": "",
                                "factura": "",
                                "consecutivo": "",
                                "valor": 0,
                                "detalle": f"{type(e).__name__}: {str(e)[:300]}",
                                "evidencia": f"proceso {proceso.codigo}, archivo «{proceso.archivo_nombre}»",
                            }
                        ],
                    )
                ],
                bot=BOT,
                reglas_que_corrieron=[],
                entidades_revisadas=[],
                proceso_id=proceso.id,
                proceso_codigo=proceso.codigo,
                usuario_email=proceso.usuario_email,
                pagina=f"#/entrada?proceso={proceso.id}",
            )
            db.commit()
    finally:
        with _cerrojo:
            _corriendo.discard(proceso_id)
        db.close()


def lanzar(proceso_id: int, contenido: bytes) -> None:
    """Corre el proceso en un hilo aparte (la ruta contesta enseguida)."""
    threading.Thread(
        target=correr, args=(proceso_id, contenido), daemon=True, name=f"entrada-{proceso_id}"
    ).start()


# ── Lo que ve la pantalla ──────────────────────────────────────────────────


def puede_ver(usuario: Any, proceso: ProcesoEntradaRecord) -> bool:
    return (
        usuario.rol in (ROL_SUPER_ADMIN, ROL_COORDINADOR) or proceso.usuario_email == usuario.email
    )


def _estado_visible(proceso: ProcesoEntradaRecord) -> str:
    if proceso.estado != EN_CURSO:
        return proceso.estado
    with _cerrojo:
        corre = proceso.id in _corriendo
    creado = proceso.creado_en
    if creado is not None and creado.tzinfo is None:
        from datetime import timezone

        creado = creado.replace(tzinfo=timezone.utc)
    if not corre and creado is not None and ahora_utc() - creado > _GRACIA:
        return INTERRUMPIDO
    return EN_CURSO


def _iso(d) -> Optional[str]:
    """La hora para la pantalla, con su zona. SQLite devuelve la UTC sin zona y el
    navegador la tomaba por la de Bogotá: el historial de «Subir Excel» salía 5
    horas corrido (10-11-2026; el mismo arreglo del 24-10 en la línea de tiempo)."""
    return a_utc(d).isoformat() if d else None


def _base(proceso: ProcesoEntradaRecord) -> dict[str, Any]:
    return {
        "id": proceso.id,
        "codigo": proceso.codigo,
        "creado_en": _iso(proceso.creado_en),
        "terminado_en": _iso(proceso.terminado_en),
        "duracion_s": proceso.duracion_s,
        "usuario_email": proceso.usuario_email,
        "usuario_nombre": proceso.usuario_nombre,
        "archivo_nombre": proceso.archivo_nombre,
        "archivo_bytes": proceso.archivo_bytes,
        "archivo_sha256": proceso.archivo_sha256,
        "tipo_archivo": proceso.tipo_archivo,
        "estado": _estado_visible(proceso),
        "paso_actual": proceso.paso_actual,
        "error": proceso.error,
        "quitado_en": _iso(proceso.quitado_en),
        "quitado_por": proceso.quitado_por,
        "quitado_motivo": proceso.quitado_motivo,
    }


def _primero_de_cada_libro(db: Session, huellas: Iterable[str]) -> dict[str, ProcesoEntradaRecord]:
    """De cada libro (por su huella), el primer proceso que lo subió y que sigue
    en la lista. Con eso se dice cuál es repetido: «un gestor subió tres veces
    la misma información» (Yesid, 17-11-2026)."""
    huellas = sorted({h for h in huellas if h})
    if not huellas:
        return {}
    primeros: dict[str, ProcesoEntradaRecord] = {}
    for p in (
        db.query(ProcesoEntradaRecord)
        .filter(
            ProcesoEntradaRecord.archivo_sha256.in_(huellas),
            ProcesoEntradaRecord.quitado_en.is_(None),
        )
        .order_by(ProcesoEntradaRecord.id.asc())
        .all()
    ):
        primeros.setdefault(p.archivo_sha256, p)
    return primeros


def _mismo_libro_que(
    proceso: ProcesoEntradaRecord, primeros: dict[str, ProcesoEntradaRecord]
) -> Optional[dict[str, Any]]:
    primero = primeros.get(proceso.archivo_sha256)
    if primero is None or primero.id >= proceso.id:
        return None
    return {
        "id": primero.id,
        "codigo": primero.codigo,
        "creado_en": _iso(primero.creado_en),
        "usuario_nombre": primero.usuario_nombre or primero.usuario_email,
    }


def listar(
    db: Session, usuario: Any, limite: int = 20, *, quitados: bool = False
) -> list[dict[str, Any]]:
    """Los procesos que ve el usuario, el más nuevo arriba. `quitados`: los que
    coordinación quitó de la lista, en vez de los que siguen en ella."""
    q = db.query(ProcesoEntradaRecord)
    if usuario.rol not in (ROL_SUPER_ADMIN, ROL_COORDINADOR):
        q = q.filter(ProcesoEntradaRecord.usuario_email == usuario.email)
    q = q.filter(
        ProcesoEntradaRecord.quitado_en.isnot(None)
        if quitados
        else ProcesoEntradaRecord.quitado_en.is_(None)
    )
    filas = q.order_by(ProcesoEntradaRecord.id.desc()).limit(max(1, min(int(limite), 100))).all()
    primeros = _primero_de_cada_libro(db, [p.archivo_sha256 for p in filas])
    salida = []
    for p in filas:
        d = _base(p)
        d["mismo_libro_que"] = _mismo_libro_que(p, primeros)
        try:
            r = json.loads(p.resumen_json) if p.resumen_json else {}
        except ValueError:
            r = {}
        d["resumen"] = {
            k: (r.get("resumen") or {}).get(k)
            for k in (
                "facturas",
                "glosas_en_la_lista",
                "valor_en_la_lista",
                "entidades",
                "hallazgos",
            )
        }
        d["incidencias"] = len(r.get("incidencias") or [])
        salida.append(d)
    return salida


def detalle(db: Session, proceso: ProcesoEntradaRecord) -> dict[str, Any]:
    d = _base(proceso)
    d["mismo_libro_que"] = _mismo_libro_que(
        proceso, _primero_de_cada_libro(db, [proceso.archivo_sha256])
    )
    try:
        r = json.loads(proceso.resumen_json) if proceso.resumen_json else None
    except ValueError:
        r = None
    if r:
        ids = [i["id"] for i in r.get("incidencias") or []]
        estados = (
            {
                s.id: s.estado
                for s in db.query(SugerenciaRecord.id, SugerenciaRecord.estado)
                .filter(SugerenciaRecord.id.in_(ids))
                .all()
            }
            if ids
            else {}
        )
        for i in r.get("incidencias") or []:
            i["estado_en_el_buzon"] = estados.get(i["id"])
        # Los casos uno por uno van en el reporte en Excel y en el buzón; la
        # pantalla del proceso no necesita los miles de renglones.
        r["hallazgos_total"] = len(r.get("hallazgos") or [])
        r.pop("hallazgos", None)
        # Las glosas del libro, una por una, las usa «Cómo va cada entidad»
        # (`avance_del_libro`), que tiene su propia ruta.
        r.pop("glosas_del_libro", None)
        # Los MASIVO para el Ing. que ya salieron de este libro (01-12-2026): cuándo, quién
        # y cuántas facturas, sin la lista (`masivo_del_ing`).
        if r.get("masivos_del_ing"):
            from app.services.masivo_del_ing import masivos_anteriores

            r["masivos_del_ing"] = masivos_anteriores(proceso)
    d["resultado"] = r
    d["historial"] = [
        {
            "en": _iso(e.timestamp),
            "accion": e.accion,
            "detalle": e.detalle,
            "usuario": e.usuario_email,
        }
        for e in db.query(AuditLogRecord)
        .filter(AuditLogRecord.tabla == TABLA, AuditLogRecord.registro_id == proceso.id)
        .order_by(AuditLogRecord.id.asc())
        .all()
    ]
    return d


def registrar_decision(
    db: Session,
    proceso: ProcesoEntradaRecord,
    usuario: Any,
    accion: str,
    nota: str = "",
    datos: Optional[dict] = None,
) -> None:
    """Deja en el historial una decisión o autorización, con quién y cuándo."""
    que = DECISIONES.get(accion)
    if que is None:
        raise ValueError("Esa decisión no existe.")
    extra = ""
    if datos and datos.get("recepcion_import_id"):
        extra = f" Importación de recepción N.° {int(datos['recepcion_import_id'])}."
    if nota:
        extra += f" Nota: {nota.strip()[:300]}"
    _evento(
        db,
        proceso,
        "AUTORIZACION",
        f"{getattr(usuario, 'nombre', None) or usuario.email} {que}.{extra}",
        email=usuario.email,
        rol=usuario.rol,
    )
    db.commit()


# ── El robot de la entidad, desde el proceso (06-11-2026, entrega 2) ─────────
# Yesid: desde «Subir Excel», «Cargar archivos. Seleccionar facturas. Ejecutar la
# revisión previa… Solicitar autorización. Ejecutar el envío autorizado. Guardar
# evidencia». La revisión previa no escribe nada en el portal; el envío es de una
# factura a la vez y solo con la casilla de autorización marcada (G-47, P-174).

# El Chrome del robot: tools\ABRIR_CHROME_ZONASER.cmd lo abre con este puerto.
CDP_DEL_ROBOT = "http://127.0.0.1:9222"
# La carpeta de los PDF de soporte con que se envió la HUS0000554729 el 06-11
# (bitacora/2026-11-06_1030_mutual-ser-06-11-…). Se sugiere; la pantalla la cambia.
SOPORTES_SUGERIDOS = r"D:\USUARIO CARTERA\Downloads"
CODIGO_SUGERIDO = "RE9901"
MAX_FACTURAS_POR_REVISION = 30


class NoSePuede(ValueError):
    """Lo que se pidió no se puede hacer, y por qué (para la pantalla)."""


# ── Quitar un proceso de la lista (17-11-2026) ─────────────────────────────
#
# Yesid, con la lista «Procesos anteriores» y el mismo libro subido cuatro veces:
# «quiero aca colocar la opcion de poder quitar lo que se ha subido y que los
# gestores no puedan ver esta opcion porque como se ve un gestor subio tres veces
# la misma informacion».
#
# Quitar NO borra. El proceso sale de la lista de todos y queda con quién lo
# quitó, cuándo y por qué; su historial sigue en `audit_log` (el mismo registro
# de Auditoría) y coordinación lo puede devolver. No toca las glosas de la
# bandeja ni las incidencias del buzón: otra subida del mismo libro no las
# duplica (`buzon.registrar`), así que quitar la repetida no les quita nada.


def puede_quitar(usuario: Any) -> bool:
    """Coordinación y administración. El gestor no quita ni ve la opción."""
    return getattr(usuario, "rol", None) in (ROL_SUPER_ADMIN, ROL_COORDINADOR)


def cuantos_quitados(db: Session) -> int:
    return (
        db.query(ProcesoEntradaRecord).filter(ProcesoEntradaRecord.quitado_en.isnot(None)).count()
    )


def quitar(
    db: Session, proceso: ProcesoEntradaRecord, usuario: Any, motivo: Optional[str] = None
) -> None:
    if not puede_quitar(usuario):
        raise NoSePuede("Solo coordinación y administración pueden quitar un proceso.")
    if proceso.quitado_en is not None:
        raise NoSePuede(f"El proceso {proceso.codigo} ya estaba quitado.")
    if _estado_visible(proceso) == EN_CURSO:
        raise NoSePuede(
            f"El proceso {proceso.codigo} todavía está revisando el libro. Espere a que termine."
        )
    from app.models.db import EnvioFacturaRecord

    trabajando = [
        e.trabajo_id
        for e in db.query(EnvioFacturaRecord.trabajo_id)
        .filter(EnvioFacturaRecord.proceso_id == proceso.id, EnvioFacturaRecord.en_curso == 1)
        .all()
        if e.trabajo_id
    ]
    if trabajando and envios_factura.trabajos_abiertos(db, trabajando):
        raise NoSePuede(
            f"Un robot está trabajando facturas del proceso {proceso.codigo}. "
            "Espere a que termine para quitarlo."
        )
    motivo = " ".join(str(motivo or "").split())[:300]
    proceso.quitado_en = ahora_utc()
    proceso.quitado_por = _quien(usuario)[:200]
    proceso.quitado_motivo = motivo or None
    _evento(
        db,
        proceso,
        "QUITADO",
        f"{_quien(usuario)} lo quitó de la lista de procesos."
        + (f" Motivo: {motivo}" if motivo else " Sin motivo escrito."),
        email=usuario.email,
        rol=getattr(usuario, "rol", "") or "",
    )
    db.commit()


def devolver(db: Session, proceso: ProcesoEntradaRecord, usuario: Any) -> None:
    if not puede_quitar(usuario):
        raise NoSePuede("Solo coordinación y administración pueden devolver un proceso.")
    if proceso.quitado_en is None:
        raise NoSePuede(f"El proceso {proceso.codigo} no está quitado.")
    proceso.quitado_en = None
    proceso.quitado_por = None
    proceso.quitado_motivo = None
    _evento(
        db,
        proceso,
        "DEVUELTO",
        f"{_quien(usuario)} lo devolvió a la lista de procesos.",
        email=usuario.email,
        rol=getattr(usuario, "rol", "") or "",
    )
    db.commit()


def _no_si_esta_quitado(proceso: ProcesoEntradaRecord) -> None:
    """Un proceso quitado no lanza el robot: ni desde una pestaña que quedó abierta.

    Sin esto, «no se quita el proceso con un robot trabajando» se podía saltar al
    revés: primero se quitaba y después se lanzaba el robot desde él. El estado de
    cada factura en el portal no se pierde: va por factura, no por proceso, y se
    ve igual desde el otro proceso del mismo libro.
    """
    if proceso.quitado_en is not None:
        raise NoSePuede(
            f"El proceso {proceso.codigo} se quitó de la lista, así que desde él no se lanza "
            "el robot. Use el otro proceso de ese libro, o pídale a coordinación que lo devuelva."
        )


def _resultado(proceso: ProcesoEntradaRecord) -> dict[str, Any]:
    try:
        return json.loads(proceso.resumen_json or "{}") or {}
    except ValueError:
        return {}


def entidades_con_robot(proceso: ProcesoEntradaRecord) -> list[dict[str, Any]]:
    """Las entidades del libro con un robot que dice cómo quedó cada factura."""
    return [
        e
        for e in _resultado(proceso).get("entidades") or []
        if (e.get("canal") or {}).get("bot") in envios_factura.BOTS_CON_ESTADO
        and e.get("detalle_facturas")
    ]


def _factura_del_proceso(
    proceso: ProcesoEntradaRecord, factura: str
) -> Optional[tuple[dict[str, Any], str]]:
    canonica = envios_factura.factura_canonica(factura)
    for e in entidades_con_robot(proceso):
        for f in e["detalle_facturas"]:
            if envios_factura.factura_canonica(f["factura"]) == canonica:
                return e, canonica
    return None


def envios(db: Session, proceso: ProcesoEntradaRecord) -> dict[str, Any]:
    """Las facturas de cada entidad con robot, con su estado de hoy en el portal."""
    entidades = entidades_con_robot(proceso)
    facturas = [f["factura"] for e in entidades for f in e["detalle_facturas"]]
    filas = envios_factura.por_facturas(db, facturas)
    abiertos = envios_factura.trabajos_abiertos(db, [f.trabajo_id for f in filas.values()])
    salida = []
    for e in entidades:
        lista = []
        for f in e["detalle_facturas"]:
            fila = filas.get(envios_factura.factura_canonica(f["factura"]))
            lista.append({**f, "envio": envios_factura.como_dict(fila, abiertos) if fila else None})
        salida.append(
            {
                "entidad": e["entidad"],
                "bot": e["canal"]["bot"],
                "bot_nombre": e["canal"].get("bot_nombre") or e["canal"]["bot"],
                "facturas": lista,
            }
        )
    return {
        "entidades": salida,
        "estados": {k: {"nombre": n, "tono": t} for k, (n, t) in envios_factura.ESTADOS.items()},
        "libro_guardado": ruta_del_libro(proceso) is not None,
        "en_curso": any(
            (f.get("envio") or {}).get("en_curso") for e in salida for f in e["facturas"]
        ),
        "sugeridos": {
            "cdp": CDP_DEL_ROBOT,
            "soportes": SOPORTES_SUGERIDOS,
            "codigo": CODIGO_SUGERIDO,
        },
    }


def _ocupadas(db: Session, facturas: list[str]) -> list[str]:
    filas = envios_factura.por_facturas(db, facturas)
    abiertos = envios_factura.trabajos_abiertos(db, [f.trabajo_id for f in filas.values()])
    return [f for f, fila in filas.items() if fila.en_curso and fila.trabajo_id in abiertos]


def _quien(usuario: Any) -> str:
    return getattr(usuario, "nombre", None) or usuario.email


def pedir_revision_previa(
    db: Session,
    proceso: ProcesoEntradaRecord,
    usuario: Any,
    facturas: list[str],
    excel: str = "",
) -> dict[str, Any]:
    """Encola la revisión previa del robot (lee el portal sin llenar ni enviar)."""
    _no_si_esta_quitado(proceso)
    if proceso.estado != TERMINADO:
        raise NoSePuede("La revisión previa se pide cuando el proceso termina.")
    pedidas: list[str] = []
    for f in facturas or []:
        c = envios_factura.factura_canonica(str(f))
        if c and c not in pedidas:
            pedidas.append(c)
    if not pedidas:
        raise NoSePuede("Escoja al menos una factura.")
    if len(pedidas) > MAX_FACTURAS_POR_REVISION:
        raise NoSePuede(
            f"Son {len(pedidas)} facturas: la revisión previa va de a {MAX_FACTURAS_POR_REVISION} "
            "como mucho, para que el portal no la corte."
        )
    entidades: dict[str, dict[str, Any]] = {}
    for f in pedidas:
        hallada = _factura_del_proceso(proceso, f)
        if hallada is None:
            raise NoSePuede(f"La {f} no es de una entidad con robot en este libro.")
        entidades[hallada[0]["entidad"]] = hallada[0]
    if len(entidades) > 1:
        raise NoSePuede("Pida la revisión previa de una entidad a la vez.")
    entidad = next(iter(entidades.values()))
    excel = (excel or "").strip()
    if not excel and ruta_del_libro(proceso) is None:
        raise NoSePuede(
            "El libro de este proceso ya no está guardado en el motor: súbalo otra vez, o "
            "escriba la ruta del Excel de los textos."
        )
    ocupadas = _ocupadas(db, pedidas)
    if ocupadas:
        raise NoSePuede(f"Ya hay un trabajo del robot en curso con {', '.join(ocupadas)}.")
    parametros: dict[str, Any] = {"revisar": True, "cdp": CDP_DEL_ROBOT}
    if len(pedidas) == 1:
        parametros["solo"] = pedidas[0]
    else:
        parametros["facturas"] = ",".join(pedidas)
    if excel:
        parametros["excel"] = excel
    else:
        parametros["proceso"] = proceso.id
    bot = bots_hus.obtener(entidad["canal"]["bot"])
    try:
        trabajo = cola_bots.encolar(
            db,
            bot,
            parametros,
            usuario,
            progreso=f"En cola (revisión previa del proceso {proceso.codigo})",
        )
    except bots_hus.ParametrosInvalidos as e:
        raise NoSePuede(str(e)) from e
    envios_factura.al_encolar(db, trabajo, parametros, usuario, proceso_id=proceso.id)
    _evento(
        db,
        proceso,
        "REVISION_PREVIA",
        f"{_quien(usuario)} pidió la revisión previa en el portal de {len(pedidas)} factura(s) de "
        f"{entidad['entidad']} (trabajo #{trabajo.id}, robot «{bot.nombre}»): {', '.join(pedidas)}. "
        + (
            f"Con el Excel de los textos {excel}."
            if excel
            else "Con el libro de este proceso, que no trae los textos."
        ),
        email=usuario.email,
        rol=usuario.rol,
    )
    db.commit()
    return {"trabajo_id": trabajo.id, "facturas": pedidas, "bot": bot.nombre}


def autorizar_envio(
    db: Session,
    proceso: ProcesoEntradaRecord,
    usuario: Any,
    *,
    factura: str,
    autorizo: bool,
    excel: str,
    sin_nota_de_ajuste: bool = False,
    soportes: str = "",
    codigo: str = CODIGO_SUGERIDO,
) -> dict[str, Any]:
    """Encola el envío de UNA factura, con la autorización de quien lo pide. Queda
    en el historial del proceso y en el de la factura: quién, cuándo y con qué."""
    _no_si_esta_quitado(proceso)
    if not autorizo:
        raise NoSePuede(
            "Marque «Autorizo el envío»: enviar a la entidad necesita su autorización expresa."
        )
    if proceso.estado != TERMINADO:
        raise NoSePuede("El envío se pide cuando el proceso termina.")
    hallada = _factura_del_proceso(proceso, factura)
    if hallada is None:
        raise NoSePuede(f"La {factura} no es de una entidad con robot en este libro.")
    entidad, canonica = hallada
    excel = (excel or "").strip()
    if not excel:
        raise NoSePuede(
            "Escriba la ruta del Excel con los textos de las respuestas, en el PC: el libro de "
            "Cartera no los trae."
        )
    if _ocupadas(db, [canonica]):
        raise NoSePuede(f"Ya hay un trabajo del robot en curso con {canonica}.")
    codigo = (codigo or CODIGO_SUGERIDO).strip()[:20]
    parametros: dict[str, Any] = {
        "excel": excel,
        "solo": canonica,
        "finalizar": True,
        "cdp": CDP_DEL_ROBOT,
        "codigo": codigo,
    }
    soportes = (soportes or "").strip()
    if soportes:
        parametros["soportes"] = soportes
    if sin_nota_de_ajuste:
        parametros["sin_nota_de_ajuste"] = True
    bot = bots_hus.obtener(entidad["canal"]["bot"])
    try:
        trabajo = cola_bots.encolar(
            db, bot, parametros, usuario, progreso=f"En cola (envío autorizado de {canonica})"
        )
    except bots_hus.ParametrosInvalidos as e:
        raise NoSePuede(str(e)) from e
    envios_factura.al_encolar(db, trabajo, parametros, usuario, proceso_id=proceso.id)
    nota = (
        "; si el portal pide la nota de ajuste, «Enviar sin Nota de Ajuste», solo para esta factura"
        if sin_nota_de_ajuste
        else "; sin «Enviar sin Nota de Ajuste»: si el portal pide la nota, el robot no la envía"
    )
    _evento(
        db,
        proceso,
        "AUTORIZACION_ENVIO",
        f"{_quien(usuario)} autorizó enviar la {canonica} a {entidad['entidad']} por el portal "
        f"(trabajo #{trabajo.id}, robot «{bot.nombre}», código {codigo}){nota}. Textos: {excel}. "
        + (f"Soportes: {soportes}." if soportes else "Sin carpeta de soportes."),
        email=usuario.email,
        rol=usuario.rol,
    )
    db.commit()
    return {"trabajo_id": trabajo.id, "factura": canonica, "bot": bot.nombre}


# ── El reporte en Excel ────────────────────────────────────────────────────


def reporte_xlsx(
    proceso: ProcesoEntradaRecord, envios_del_proceso: Optional[dict[str, Any]] = None
) -> bytes:
    """El reporte del proceso para el auditor: resumen, entidades, incidencias,
    cada caso con su evidencia (hoja y fila del libro) y, si hay entidades con
    robot, cómo va cada factura en su portal (`envios`)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    r = json.loads(proceso.resumen_json or "{}")
    wb = Workbook()
    negrita = Font(bold=True)
    relleno = PatternFill("solid", fgColor="DCE6F1")
    plata = '"$" #,##0'

    def hoja(ws, cab: list[str], anchos: list[int]) -> None:
        ws.append(cab)
        for c in ws[1]:
            c.font = negrita
            c.fill = relleno
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for i, w in enumerate(anchos, start=1):
            ws.column_dimensions[chr(64 + i)].width = w
        ws.freeze_panes = "A2"

    ws = wb.active
    ws.title = "RESUMEN"
    res = r.get("resumen") or {}
    venc = res.get("vencimientos") or {}
    hoja(ws, ["DATO", "VALOR"], [38, 90])
    filas = [
        ("Proceso", proceso.codigo),
        ("Archivo", proceso.archivo_nombre),
        ("Huella del archivo (SHA-256)", proceso.archivo_sha256),
        ("Subido por", f"{proceso.usuario_nombre or ''} <{proceso.usuario_email}>"),
        (
            "Fecha (hora de Bogotá)",
            a_utc(proceso.creado_en).astimezone(TZ_BOGOTA).strftime("%d/%m/%Y %H:%M")
            if proceso.creado_en
            else "",
        ),
        ("Fecha de corte de los plazos", r.get("hoy")),
        ("Tipo de archivo", r.get("tipo_archivo")),
        ("Facturas", res.get("facturas")),
        ("Glosas en la lista de Cartera", res.get("glosas_en_la_lista")),
        ("Conceptos de DGH", res.get("conceptos_de_dgh")),
        ("Valor en la lista de Cartera", res.get("valor_en_la_lista")),
        ("Valor en los conceptos de DGH", res.get("valor_en_dgh")),
        ("Entidades", res.get("entidades")),
        ("Vencidas sin trabajar en el motor", venc.get("vencidas", 0)),
        ("Vencen hoy", venc.get("vencen_hoy", 0)),
        (
            f"En el margen crítico ({res.get('umbral_critico_dias')} días hábiles)",
            venc.get("por_vencer", 0),
        ),
        ("Ya trabajadas en el motor", venc.get("trabajadas_en_el_motor", 0)),
        ("Casos encontrados", res.get("hallazgos")),
    ]
    for f in filas:
        ws.append(list(f))
    for f in r.get("falta") or []:
        ws.append([f"FALTA: {f['dato']}", f["porque"]])
    for a in r.get("avisos") or []:
        ws.append(["AVISO", a])
    for fila in ws.iter_rows(min_row=2):
        if isinstance(fila[1].value, float):
            fila[1].number_format = plata
        fila[1].alignment = Alignment(wrap_text=True, vertical="top")

    ws = wb.create_sheet("ENTIDADES")
    hoja(
        ws,
        [
            "ENTIDAD",
            "FACTURAS",
            "GLOSAS",
            "VALOR",
            "VENCIDAS",
            "VENCEN HOY",
            "POR VENCER",
            "CANAL",
            "QUÉ SIGUE",
        ],
        [40, 10, 10, 16, 10, 11, 11, 16, 90],
    )
    for e in r.get("entidades") or []:
        canal = e.get("canal") or {}
        sigue = next(
            (p["como"] for p in e.get("pasos") or [] if p["paso"] == "Responder a la entidad"), ""
        )
        ws.append(
            [
                e["entidad"],
                e["facturas"],
                e["glosas"],
                e["valor"],
                e["vencidas"],
                e["vencen_hoy"],
                e["por_vencer"],
                ("POR CONFIRMAR" if canal.get("por_confirmar") else canal.get("modo") or ""),
                sigue,
            ]
        )
        ws.cell(ws.max_row, 4).number_format = plata

    ws = wb.create_sheet("INCIDENCIAS")
    hoja(
        ws,
        [
            "REGLA",
            "INCIDENCIA",
            "QUIÉN LA ARREGLA",
            "GRAVEDAD",
            "CASOS",
            "ENTIDADES",
            "RECOMENDACIÓN",
        ],
        [24, 50, 16, 10, 8, 10, 80],
    )
    quien = {"ARCHIVO": "El archivo", "HUMANA": "Una persona", "CODIGO": "El motor (código)"}
    for i in r.get("incidencias") or []:
        ws.append(
            [
                i["regla"],
                i["titulo"],
                quien.get(i["categoria"], i["categoria"]),
                i["gravedad"],
                i["ocurrencias"],
                i["entidades"],
                i["recomendacion"],
            ]
        )

    ws = wb.create_sheet("CASOS")
    hoja(
        ws,
        ["REGLA", "ENTIDAD", "FACTURA", "CONSECUTIVO", "VALOR", "QUÉ PASA", "DÓNDE (EVIDENCIA)"],
        [24, 36, 16, 12, 14, 80, 40],
    )
    for h in r.get("hallazgos") or []:
        ws.append(
            [
                h["regla"],
                h["entidad"],
                h["factura"],
                h["consecutivo"],
                h["valor"],
                h["detalle"],
                h["evidencia"],
            ]
        )
        ws.cell(ws.max_row, 5).number_format = plata

    if envios_del_proceso and envios_del_proceso.get("entidades"):
        ws = wb.create_sheet("ENVIOS")
        hoja(
            ws,
            [
                "ENTIDAD",
                "FACTURA",
                "GLOSAS EN LA LISTA",
                "VALOR",
                "VENCE",
                "ESTADO EN EL PORTAL",
                "QUÉ PASA",
                "EVIDENCIA",
                "AUTORIZÓ EL ENVÍO",
                "SIN NOTA DE AJUSTE",
            ],
            [24, 16, 10, 14, 12, 26, 70, 40, 34, 14],
        )
        for e in envios_del_proceso["entidades"]:
            for f in e["facturas"]:
                envio = f.get("envio") or {}
                ws.append(
                    [
                        e["entidad"],
                        f["factura"],
                        f.get("glosas"),
                        f.get("valor"),
                        f.get("vence"),
                        envio.get("nombre") or "Sin revisar en el portal",
                        envio.get("explicacion") or "",
                        ", ".join(envio.get("evidencia") or []),
                        (
                            f"{envio.get('autorizado_por')} ({envio.get('autorizado_en')})"
                            if envio.get("autorizado_por")
                            else ""
                        ),
                        "SÍ" if envio.get("sin_nota_de_ajuste") else "",
                    ]
                )
                ws.cell(ws.max_row, 4).number_format = plata
    salida = BytesIO()
    wb.save(salida)
    return salida.getvalue()
