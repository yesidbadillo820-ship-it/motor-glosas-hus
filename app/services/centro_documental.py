"""Centro Documental: todos los documentos de un expediente, organizados solos.

EL PROBLEMA. Los documentos de una glosa viven regados: los soportes de la
factura en el share del hospital, el dictamen y sus versiones en el
sistema, el PDF radicable en un botón, las actas de conciliación en otra
pantalla y el paquete de evidencia legal en un endpoint que casi nadie
recuerda. Encontrar «todo lo de esta factura» era una búsqueda manual.

Acá el expediente arma su carpeta solo: cada documento con su tipo, de
dónde sale, y CÓMO obtenerlo — un enlace del sistema cuando se descarga
desde acá, o la ruta del share cuando vive en el disco del hospital (esos
no se sirven por la web: son historia clínica, y se abren desde el equipo
del hospital como siempre).

Sin tablas nuevas: el catálogo se arma leyendo lo que ya existe. Agregar
una fuente documental nueva es agregar una función acá.
"""

from __future__ import annotations

from typing import Any

from app.core.logging_utils import logger


def _doc(
    tipo: str,
    nombre: str,
    origen: str,
    url: str | None = None,
    ruta: str | None = None,
    fecha: str | None = None,
    nota: str | None = None,
) -> dict[str, Any]:
    return {
        "tipo": tipo,
        "nombre": nombre,
        "origen": origen,  # sistema | share
        "url": url,  # descargable desde la aplicación
        "ruta": ruta,  # vive en el share del hospital
        "fecha": fecha,
        "nota": nota,
    }


def _mesas_de(gid: int, db) -> list[dict[str, Any]]:
    """Las mesas de conciliación en las que estuvo la glosa (sin las borradas).

    24-10-2026, inventario con evidencia: desde el 06-10 se concilia en la
    mesa, y la carpeta solo leía la tabla vieja. El acta de la mesa es de toda
    la audiencia y una grande tarda en armarse, así que no se baja desde acá:
    se dice en qué mesa está y qué quedó en el renglón de esta glosa.
    """
    from app.models.db import MESA_ELIMINADA, MesaConciliacionRecord, MesaLineaRecord
    from app.services.mesa_conciliacion import pesos_del_texto, sin_decidir

    filas = (
        db.query(MesaLineaRecord, MesaConciliacionRecord)
        .join(MesaConciliacionRecord, MesaConciliacionRecord.id == MesaLineaRecord.mesa_id)
        .filter(MesaLineaRecord.glosa_id == gid)
        .filter(MesaConciliacionRecord.estado != MESA_ELIMINADA)
        .order_by(MesaConciliacionRecord.id.desc())
        .all()
    )
    docs = []
    for linea, mesa in filas:
        fecha = mesa.fecha_conciliacion
        # 24-10-2026, revisión en contra: el renglón que nadie decidió se leía
        # «ratificado $0». Se dice como lo dice la mesa, con lo pendiente; en
        # el acta sale ratificado por la fórmula del modelo (P-57 sin decidir).
        if sin_decidir(linea):
            renglon = (
                f"sin decidir · pendiente {pesos_del_texto(linea.pendiente or 0)} (en el acta "
                "sale como ratificado, por la fórmula del modelo)"
            )
        else:
            renglon = (
                f"acepta IPS {pesos_del_texto(linea.acepta_ips or 0)}, "
                f"levanta EPS {pesos_del_texto(linea.levanta_entidad or 0)}, ratificado "
                f"{pesos_del_texto(linea.ratificado or 0)}"
            )
        docs.append(
            _doc(
                "MESA DE CONCILIACIÓN",
                f"Mesa #{mesa.id} · acta {mesa.numero_acta or 'sin número'}",
                "sistema",
                fecha=fecha.replace(tzinfo=None).isoformat() if fecha else None,
                nota=(
                    f"{'Cerrada' if mesa.estado == 'CERRADA' else 'Abierta'}. En el renglón "
                    f"de esta glosa: {renglon}. El acta completa se baja "
                    "desde Conciliación, en esa mesa."
                ),
            )
        )
    return docs


def documentos_de(glosa, db) -> dict[str, Any]:
    """La carpeta del expediente: agrupada, con enlaces o rutas reales."""
    from app.models.db import DictamenVersionRecord

    gid = glosa.id
    grupos: list[dict[str, Any]] = []

    # ── 1. La respuesta del hospital ──
    docs: list[dict] = []
    if glosa.dictamen:
        docs.append(
            _doc(
                "RESPUESTA RADICABLE",
                f"dictamen-glosa-{gid}.pdf",
                "sistema",
                url=f"/glosas/{gid}/dictamen.pdf",
                nota="El PDF formal que se radica ante la entidad.",
            )
        )
        docs.append(
            _doc(
                "DICTAMEN EN TEXTO",
                f"dictamen-glosa-{gid}.md",
                "sistema",
                url=f"/glosas/{gid}/dictamen.md",
                nota="Para pegar en portales que piden texto.",
            )
        )
    try:
        versiones = (
            db.query(DictamenVersionRecord).filter(DictamenVersionRecord.glosa_id == gid).count()
        )
    except Exception:
        versiones = 0
    if versiones:
        docs.append(
            _doc(
                "HISTORIAL DE VERSIONES",
                f"{versiones} versión(es) del dictamen",
                "sistema",
                nota="Cada refinamiento quedó guardado; se consultan en la glosa.",
            )
        )
    if docs:
        grupos.append({"nombre": "Respuesta del hospital", "documentos": docs})

    # ── 2. Actas de conciliación ──
    try:
        from app.repositories.conciliacion_repository import ConciliacionRepository

        actas = []
        for c in ConciliacionRepository(db).listar_por_glosa(gid):
            actas.append(
                _doc(
                    "ACTA DE CONCILIACIÓN",
                    # 24-10-2026: se bajaba como «Acta 710», sin extensión, y
                    # Windows preguntaba con qué abrirlo. La ruta devuelve una
                    # página HTML para imprimir, no un PDF.
                    f"acta-conciliacion-{c.acta_numero or c.id}.html",
                    "sistema",
                    url=f"/conciliaciones/{c.id}/pdf",
                    fecha=c.fecha_audiencia.isoformat() if c.fecha_audiencia else None,
                    nota=(
                        f"{c.resultado or 'sin resultado registrado'}. Se abre en el "
                        "navegador; para tenerla en PDF: Ctrl+P → Guardar como PDF."
                    ),
                )
            )
        actas.extend(_mesas_de(gid, db))
        if actas:
            grupos.append({"nombre": "Conciliación", "documentos": actas})
    except Exception:
        logger.warning("[DOCUMENTAL] actas no disponibles", exc_info=True)

    # ── 3. Evidencia legal ──
    grupos.append(
        {
            "nombre": "Evidencia legal",
            "documentos": [
                _doc(
                    "PAQUETE DE EVIDENCIA",
                    f"paquete-evidencia-glosa-{gid}.json",
                    "sistema",
                    url=f"/glosas/{gid}/paquete-evidencia.json",
                    nota=(
                        "Dictamen con su huella digital, versiones, auditoría y "
                        "línea de tiempo: lo que se entrega a jurídica o a la "
                        "contraparte en una disputa."
                    ),
                )
            ],
        }
    )

    # ── 4. Soportes de la factura (share del hospital) ──
    try:
        if glosa.factura:
            from app.services.soportes_autodiscovery_service import get_indexer

            soportes = []
            for s in (get_indexer().lookup(glosa.factura, auto_rebuild=False) or [])[:40]:
                soportes.append(
                    _doc(
                        s.get("tipo_codigo") or "SOPORTE",
                        s.get("nombre_archivo") or "",
                        "share",
                        ruta=s.get("ruta"),
                        nota="Vive en el share del hospital: se abre desde el equipo del HUS.",
                    )
                )
            if soportes:
                grupos.append(
                    {
                        "nombre": f"Soportes de la factura {glosa.factura}",
                        "documentos": soportes,
                    }
                )
    except Exception:
        logger.warning("[DOCUMENTAL] indexer de soportes no disponible", exc_info=True)

    total = sum(len(g["documentos"]) for g in grupos)
    return {
        "glosa_id": gid,
        "factura": glosa.factura,
        "total_documentos": total,
        "grupos": grupos,
    }
