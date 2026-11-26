"""Pre-auditoría de paquetes de glosas del ADRES.

Trae al sistema lo que hasta ahora vivía en un Excel con macro: el reporte de
glosas del ADRES ítem por ítem, ya clasificado, con el centro de costos
propuesto y con una sugerencia de respuesta para cada glosa. Así el gestor
escribe un número de factura y tiene todo al frente, sin abrir un solo Excel.

Las reglas (clasificación por causal, centro de costos, sugerencia, texto de
respuesta) **no se reescriben acá**: son las mismas de
`tools/preauditar_glosas_adres.py`, ya verificadas contra las 4.619 filas que
el equipo había llenado a mano. Este módulo solo las conecta con la base.
"""

from __future__ import annotations

import csv
import io
import json
import math
import sys
import tempfile
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.logging_utils import logger
from app.utils.moneda import parse_valor_cop
from app.utils.salida_de_bot import mensaje_de_salida
from app.models.db import (
    FacturaAdresRecord,
    GlosaAdresRecord,
    ItemDetalladoAdresRecord,
    PaqueteAdresRecord,
)

# Los scripts de tools/ son la fuente única de las reglas: se importan por ruta
# para no tener dos copias del criterio.
_TOOLS = Path(__file__).resolve().parents[2] / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

from ajustar_detallado_glosas import (  # noqa: E402
    _fila_encabezado,
    _leer_filas,
    _mapear_columnas,
    normalizar_factura,
)
from glosas_adres_por_factura import (  # noqa: E402
    aceptado_sin_duplicar,
    aceptado_topado_por_servicio,
    items_reales,
    leer_oficiales,
    marcar_conteo,
    marcar_conteo_por_servicio,
    tope_del_item,
)
from preauditar_glosas_adres import (  # noqa: E402
    CATALOGO_CENTROS_COSTOS,
    CAUSALES_DE_DOS_AREAS,
    COLUMNAS_APOYO,  # noqa: F401 — se reexportan para el Excel de Glosas ADRES
    COLUMNAS_MACRO,  # noqa: F401
    DECISIONES,
    TEXTO_EXTEMPORANEA,
    FilaMacro,
    aprender_decisiones,
    armar_texto_respuesta,
    centro_de_costos,
    centro_oficial,
    clasificar,
    codigo_numerico,
    leer_macro,
    leer_reporte,
    necesita_asignacion,
    preauditar,
    reparto_de_area,
    sugerir,
    trabajo_ya_hecho,
)

__all__ = [
    "CATALOGO_CENTROS_COSTOS",
    "CAUSALES_DE_DOS_AREAS",
    "DECISIONES",
    "TEXTO_EXTEMPORANEA",
    "aprender_decisiones",
    "armar_texto_respuesta",
    "cantidad_en_discusion",
    "asignar_area",
    "catalogo_centros",
    "centro_de_costos",
    "centro_oficial",
    "clasificar",
    "codigo_numerico",
    "cambiar_estado_factura",
    "consultar_factura",
    "glosa_dict",
    "listar_facturas",
    "guardar_decision",
    "importar_bitacora",
    "importar_cifras_oficiales",
    "importar_reporte",
    "items_repetidos",
    "recalcular_conteo",
    "revisar_topes_del_renglon",
    "sugerir",
    "texto_respuesta_factura",
]


# ─── Importar ────────────────────────────────────────────────────────────────


def importar_reporte(
    db: Session,
    contenido: bytes,
    *,
    nombre_archivo: str,
    importado_por: str,
    paquete: str | None = None,
    macro: bytes | None = None,
    facturas: bytes | None = None,
    reemplazar: bool = True,
) -> PaqueteAdresRecord:
    """Carga el `ReporteGlosasReclamPAQUETE` y lo deja pre-auditado en la base.

    Si ya había un cargue del mismo paquete, `reemplazar` borra el anterior
    para no duplicar filas — pero **conserva las decisiones ya tomadas**, que
    se vuelven a aplicar sobre las filas nuevas.

    `macro` es el Excel con el que el equipo venía trabajando: de ahí salen el
    reparto gestor/médico, la clasificación afinada y lo que ya habían escrito.

    `facturas` es el archivo `FACTURAS PAQUETE NNNNN_NN FACTURAS.xlsx`. Conviene
    mandarlo: trae la **cifra oficial** de glosa por factura, que es la única
    buena — el reporte por ítem repite renglones y suma de más.
    """
    filas = _leer_temporal(contenido, ".xlsx", lambda p: leer_reporte(p, paquete=paquete))
    if not filas:
        raise ValueError("El reporte no trajo ninguna fila glosada.")

    numero = paquete or (filas[0].paquete or "").strip()

    # Lo que el equipo ya decidió: primero lo que hay en la base, y si mandan el
    # Excel de la macro, también lo que venían llevando ahí.
    decididas = _decisiones_previas(db, numero)
    # También antes de borrar: qué facturas ya estaban cerradas.
    estados = _estados_previos(db, numero)
    aprendidas = _aprender_de_la_base(decididas)
    tabla_clasificacion = None
    reparto: dict[str, tuple[str, str]] = {}
    hecho: dict[tuple, list[dict]] = {}
    catalogo: list[str] = list(CATALOGO_CENTROS_COSTOS)
    if macro:
        aprendida_clasif, reparto, centros, filas_macro = _leer_temporal(macro, ".xlsm", leer_macro)
        # El catálogo de la macro manda: puede haber cambiado el plan de cuentas.
        if centros:
            catalogo = centros
        tabla_clasificacion = aprendida_clasif or None
        hecho = trabajo_ya_hecho(filas_macro)
        de_la_macro = aprender_decisiones(filas_macro)
        aprendidas = {**de_la_macro, **aprendidas}  # la base manda sobre el Excel

    resumen = preauditar(
        filas,
        tabla_clasificacion=tabla_clasificacion,
        reparto=reparto,
        aprendidas=aprendidas,
        hecho=hecho,
    )

    # El reporte abre una fila por causal del mismo ítem. Se conservan todas
    # (el gestor decide causal por causal) pero solo una cuenta para la plata.
    # 25-11-2026: el servicio se reconoce aunque sus renglones vengan
    # salteados (HUS314460). Una factura que ya estaba CERRADA se marca con la
    # regla vieja, la de los renglones seguidos: así se respondió y se radicó.
    por_factura_filas: dict[str, list] = {}
    for f in resumen.filas:
        por_factura_filas.setdefault(normalizar_factura(f.factura), []).append(f)
    cuenta: dict[int, bool] = {}
    for clave_factura, grupo in por_factura_filas.items():
        if _estaba_cerrada(estados.get(clave_factura)):
            marcas = marcar_conteo(grupo)
        else:
            marcas = marcar_conteo_por_servicio(
                [
                    _clave_item(
                        clave_factura, f.codigo, f.valor_glosado, f.consecutivo, f.descripcion
                    )
                    for f in grupo
                ],
                [f.codigo_numerico for f in grupo],
            )
        for f, marca in zip(grupo, marcas, strict=True):
            cuenta[id(f)] = marca

    # La cifra oficial por factura, si mandaron el archivo de facturas.
    oficiales: dict[str, float] = {}
    if facturas:
        try:
            oficiales = _leer_temporal(facturas, ".xlsx", leer_oficiales)
        except Exception as e:  # noqa: BLE001 - sin esto se sigue, solo sin verificar
            logger.warning("No se pudo leer el archivo de facturas del paquete: %s", e)

    if reemplazar:
        _borrar_paquete(db, numero)

    registro = PaqueteAdresRecord(
        numero_paquete=numero,
        archivo=nombre_archivo,
        importado_por=importado_por,
        total_filas=len(resumen.filas),
        total_facturas=resumen.facturas,
        # La plata del paquete: sin contar dos veces el mismo ítem, y si vino
        # el archivo oficial, la de ese archivo, que es la que manda.
        valor_glosado=(
            round(sum(oficiales.values()), 2)
            if oficiales
            else sum(f.valor_glosado for f in resumen.filas if cuenta.get(id(f), True))
        ),
        catalogo_centros=json.dumps(catalogo, ensure_ascii=False),
    )
    db.add(registro)
    db.flush()

    rescatadas = 0
    consumidas: dict[tuple, int] = {}
    for f in resumen.filas:
        clave_factura = normalizar_factura(f.factura)
        fila = GlosaAdresRecord(
            paquete_id=registro.id,
            factura_clave=clave_factura,
            factura=f.factura,
            radicacion=f.radicacion,
            cod_habilitacion=f.cod_habilitacion,
            doc_victima=f.doc_victima,
            consecutivo=f.consecutivo,
            tipo_elemento=f.tipo_elemento,
            codigo=f.codigo,
            descripcion=f.descripcion,
            causal_codigo=f.codigo_numerico,
            causal_texto=f.descripcion_glosa,
            anotacion=f.anotacion,
            cant_reclamada=f.cant_reclamada,
            valor_reclamado=f.valor_reclamado,
            cant_aprobada=f.cant_aprobada,
            valor_aprobado=f.valor_aprobado,
            valor_glosado=f.valor_glosado,
            clasificacion=f.clasificacion,
            centro_costos=centro_oficial(f.centro_costos, catalogo),
            gestor=f.gestor,
            medico=f.medico,
            sugerencia=f.sugerencia,
            confianza=f.confianza,
            motivo=f.motivo,
            decision=(f.observacion or "").strip() or None,
            observacion_tecnico=f.observacion_tecnico or None,
            cantidad_aceptada=f.cantidad_aceptada or None,
            valor_aceptado=f.valor_aceptado or 0,
        )
        # Sin causal propia, esta fila es el desglose de una GLOSA TOTAL: el
        # ADRES glosó la reclamación entera por el FURIPS. No se responde ítem
        # por ítem, así que la pantalla no la muestra.
        fila.glosa_total = not f.codigo_numerico
        fila.cuenta_valor = cuenta.get(id(f), True)
        # Causales que trabajan dos áreas (la 4506): el bot no las clasifica
        # solo, las marca para que un SUPER ADMIN las reparta.
        if necesita_asignacion(f.codigo_numerico):
            area, motivo_area = reparto_de_area(f.codigo_numerico, f.tipo_elemento, f.descripcion)
            fila.requiere_asignacion = True
            fila.area_sugerida = area
            fila.motivo_area = motivo_area
        if fila.decision:
            fila.decidido_por = "(venía en la macro)"
            rescatadas += 1
        # Devolverle al equipo lo que ya había decidido para esa misma glosa.
        clave = (clave_factura, (f.codigo or "").strip().upper(), round(f.valor_glosado, 2))
        previas = decididas.get(clave)
        if previas:
            n = consumidas.get(clave, 0)
            consumidas[clave] = n + 1
            previa = previas[n] if n < len(previas) else previas[-1]
            if previa["decision"]:
                fila.decision = previa["decision"]
                fila.observacion_tecnico = previa["observacion_tecnico"]
                fila.cantidad_aceptada = previa["cantidad_aceptada"]
                fila.valor_aceptado = previa["valor_aceptado"]
                fila.decidido_por = previa["decidido_por"]
                fila.decidido_en = previa["decidido_en"]
            if previa["gestor"]:
                fila.gestor = previa["gestor"]
            if previa["medico"]:
                fila.medico = previa["medico"]
            # El área que repartió el super admin queda firme.
            if previa["area_asignada_por"]:
                fila.clasificacion = previa["clasificacion"]
                fila.area_asignada_por = previa["area_asignada_por"]
                fila.area_asignada_en = previa["area_asignada_en"]
                fila.requiere_asignacion = False
            # El centro de costos escrito a mano también.
            if previa["centro_costos_por"]:
                fila.centro_costos = previa["centro_costos"]
                fila.centro_costos_por = previa["centro_costos_por"]
            rescatadas += 1
        db.add(fila)

    # La lista de facturas a auditar, que es lo primero que ve el gestor.
    # Si una factura ya estaba cerrada en un cargue anterior, sigue cerrada.
    vistas: set[str] = set()
    for f in resumen.filas:
        clave = normalizar_factura(f.factura)
        if clave in vistas:
            continue
        vistas.add(clave)
        antes = estados.get(clave, {})
        db.add(
            FacturaAdresRecord(
                paquete_id=registro.id,
                factura_clave=clave,
                factura=f.factura,
                radicacion=f.radicacion,
                doc_victima=f.doc_victima,
                gestor=f.gestor,
                medico=f.medico,
                valor_glosado_oficial=oficiales.get(clave),
                estado=antes.get("estado") or "PENDIENTE",
                cerrada_por=antes.get("cerrada_por"),
                cerrada_en=antes.get("cerrada_en"),
                reabierta_por=antes.get("reabierta_por"),
                reabierta_en=antes.get("reabierta_en"),
                nota=antes.get("nota"),
            )
        )

    db.commit()
    logger.info(
        "Paquete ADRES %s importado: %d filas, %d facturas, %d decisión(es) conservada(s)",
        numero,
        len(resumen.filas),
        resumen.facturas,
        rescatadas,
    )
    return registro


def _estados_previos(db: Session, numero_paquete: str) -> dict[str, dict]:
    """Cómo iba cada factura antes de recargar el paquete."""
    if not numero_paquete:
        return {}
    ids = [
        p[0]
        for p in db.query(PaqueteAdresRecord.id)
        .filter(PaqueteAdresRecord.numero_paquete == numero_paquete)
        .all()
    ]
    if not ids:
        return {}
    salida: dict[str, dict] = {}
    for f in db.query(FacturaAdresRecord).filter(FacturaAdresRecord.paquete_id.in_(ids)).all():
        salida[f.factura_clave] = {
            "estado": f.estado,
            "cerrada_por": f.cerrada_por,
            "cerrada_en": f.cerrada_en,
            "reabierta_por": f.reabierta_por,
            "reabierta_en": f.reabierta_en,
            "nota": f.nota,
        }
    return salida


def _estaba_cerrada(estado_previo: dict | None) -> bool:
    """¿La factura estaba CERRADA antes de recargar el paquete?"""
    return (((estado_previo or {}).get("estado")) or "").strip().upper() == "CERRADA"


def _leer_temporal(contenido: bytes, sufijo: str, leer):
    """Los lectores de tools/ trabajan sobre rutas; el web recibe bytes."""
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=sufijo, delete=False) as fh:
        fh.write(contenido)
        tmp = Path(fh.name)
    try:
        return leer(tmp)
    except SystemExit as exc:
        # 24-10-2026. Los lectores de `preauditar_glosas_adres.py` nacieron
        # para la consola: si no reconocen el encabezado se despiden con
        # SystemExit, que pasaba de largo por la ruta y apagaba el motor para
        # todos. Ahora es el ValueError que la ruta contesta con un 400.
        raise ValueError(
            mensaje_de_salida(
                exc,
                rutas={str(tmp): "el archivo que subió", tmp.name: "el archivo que subió"},
                que_hacer=(
                    "Revise que sea el archivo que pide la pantalla, sin cambiarle los "
                    "títulos de las columnas, y vuelva a cargarlo."
                ),
            )
        ) from exc
    finally:
        tmp.unlink(missing_ok=True)


def _decisiones_previas(db: Session, numero_paquete: str) -> dict[tuple, list[dict]]:
    """Decisiones ya tomadas para ese paquete, indexadas por glosa."""
    if not numero_paquete:
        return {}
    paquetes = (
        db.query(PaqueteAdresRecord.id)
        .filter(PaqueteAdresRecord.numero_paquete == numero_paquete)
        .all()
    )
    ids = [p[0] for p in paquetes]
    if not ids:
        return {}
    salida: dict[tuple, list[dict]] = {}
    # Se rescata todo lo que tenga trabajo humano encima: la decisión del
    # gestor, el área que repartió el super admin o el centro de costos que
    # alguien corrigió a mano. Nada de eso se puede perder al recargar.
    filas = (
        db.query(GlosaAdresRecord)
        .filter(GlosaAdresRecord.paquete_id.in_(ids))
        .filter(
            GlosaAdresRecord.decision.isnot(None)
            | GlosaAdresRecord.area_asignada_por.isnot(None)
            | GlosaAdresRecord.centro_costos_por.isnot(None)
        )
        .all()
    )
    for f in filas:
        clave = (f.factura_clave, (f.codigo or "").strip().upper(), round(f.valor_glosado or 0, 2))
        salida.setdefault(clave, []).append(
            {
                "decision": f.decision,
                "observacion_tecnico": f.observacion_tecnico,
                "cantidad_aceptada": f.cantidad_aceptada,
                "valor_aceptado": f.valor_aceptado,
                "decidido_por": f.decidido_por,
                "decidido_en": f.decidido_en,
                "gestor": f.gestor,
                "medico": f.medico,
                "causal": f.causal_codigo,
                "clasificacion": f.clasificacion,
                "area_asignada_por": f.area_asignada_por,
                "area_asignada_en": f.area_asignada_en,
                "centro_costos": f.centro_costos,
                "centro_costos_por": f.centro_costos_por,
            }
        )
    return salida


def _aprender_de_la_base(decididas: dict[tuple, list[dict]]) -> dict[str, tuple[str, int, int]]:
    """El criterio del equipo por causal, sacado de lo que ya decidió."""
    plano = [
        {
            "Descripción Glosa": (p["causal"] or "") + "-",
            "OBSERVACION (SE ACEPTA - SE OBJETA -  SE SUBSANA )": p["decision"],
        }
        for previas in decididas.values()
        for p in previas
    ]
    return aprender_decisiones(plano)


def _borrar_paquete(db: Session, numero_paquete: str) -> None:
    if not numero_paquete:
        return
    ids = [
        p[0]
        for p in db.query(PaqueteAdresRecord.id)
        .filter(PaqueteAdresRecord.numero_paquete == numero_paquete)
        .all()
    ]
    if not ids:
        return
    db.query(GlosaAdresRecord).filter(GlosaAdresRecord.paquete_id.in_(ids)).delete(
        synchronize_session=False
    )
    db.query(ItemDetalladoAdresRecord).filter(ItemDetalladoAdresRecord.paquete_id.in_(ids)).delete(
        synchronize_session=False
    )
    db.query(FacturaAdresRecord).filter(FacturaAdresRecord.paquete_id.in_(ids)).delete(
        synchronize_session=False
    )
    db.query(PaqueteAdresRecord).filter(PaqueteAdresRecord.id.in_(ids)).delete(
        synchronize_session=False
    )
    db.flush()


def _filas_de_bitacora(texto: str) -> list[dict]:
    """Las filas de la bitácora, con los títulos en mayúscula y sin espacios.

    24-10-2026, inventario con evidencia: el lector pedía el CSV separado por
    «;» y la columna escrita «FACTURA» tal cual. Con la bitácora guardada con
    comas, con el título en minúscula o con solo el título, cargaba 0
    renglones, la pantalla no decía nada y el detallado que el paquete ya
    tenía quedaba borrado. Ahora se mira el título ANTES de borrar nada: se
    acepta «;», «,» o tabulador, y si no están FACTURA y ACCION se dice qué
    títulos llegaron.
    """
    if "\x00" in texto[:4096] or texto.startswith("PK"):
        raise ValueError(
            "La bitácora debe ser el CSV del ajustador de detallados y llegó otro "
            "archivo (¿un Excel?). Ábrala en Excel y guárdela como «CSV (delimitado "
            "por comas)», o suba el CSV tal como lo dejó el ajustador."
        )
    primera = next((ln for ln in texto.splitlines() if ln.strip()), "")
    if not primera:
        raise ValueError("La bitácora llegó sin renglones.")
    for separador in (";", ",", "\t"):
        titulos = [t.strip().strip('"').strip().upper() for t in primera.split(separador)]
        if "FACTURA" in titulos and "ACCION" in titulos:
            break
    else:
        leidos = ", ".join(t for t in (x.strip().strip('"') for x in primera.split(";")) if t)
        raise ValueError(
            "La bitácora no trae las columnas FACTURA y ACCION (títulos leídos: "
            f"{leidos[:300] or 'ninguno'}). Revise que sea el CSV del ajustador de "
            "detallados."
        )
    # El texto entero, no renglón por renglón: una OBSERVACION entre comillas
    # puede traer un salto de línea.
    con_datos = (
        f for f in csv.reader(io.StringIO(texto), delimiter=separador) if any(c.strip() for c in f)
    )
    next(con_datos, None)  # los títulos
    filas = [dict(zip(titulos, fila)) for fila in con_datos]
    if not filas:
        raise ValueError("La bitácora solo trae los títulos, sin ningún renglón del detallado.")
    return filas


def importar_bitacora(db: Session, contenido: bytes, *, paquete_id: int) -> int:
    """Carga la bitácora del ajustador de detallados (el CSV ítem por ítem).

    Lanza ValueError, sin borrar el detallado anterior, si el archivo no es la
    bitácora (ver `_filas_de_bitacora`).
    """
    texto = contenido.decode("utf-8-sig", errors="replace")
    try:
        filas = _filas_de_bitacora(texto)
    except ValueError as e:
        # Revisión en contra del 24-10-2026: la pantalla carga primero el
        # reporte, que ya borra el detallado del paquete, y después la
        # bitácora. Decir «el detallado no se tocó» era falso en ese camino:
        # se dice lo que de verdad hay en la base.
        tiene = (
            db.query(ItemDetalladoAdresRecord)
            .filter(ItemDetalladoAdresRecord.paquete_id == paquete_id)
            .count()
        )
        sigue = (
            f"El detallado que ya tenía el paquete ({tiene} "
            f"{'renglón' if tiene == 1 else 'renglones'}) no se tocó."
            if tiene
            else "El paquete quedó sin detallado: suba la bitácora correcta."
        )
        raise ValueError(f"{e} {sigue}") from e
    db.query(ItemDetalladoAdresRecord).filter(
        ItemDetalladoAdresRecord.paquete_id == paquete_id
    ).delete(synchronize_session=False)

    def num(v):
        """Lee un valor en pesos de la bitácora con el lector único del repo.

        19-08-2026. Antes hacía `float(str(v).replace(",", "."))`. Eso sirve
        para el CSV tal como lo escribe el ajustador (93340.00), pero si el
        auditor abre esa bitácora en Excel y la guarda, Excel la reescribe al
        formato colombiano y entonces:
            "93.340"       ->    93.34   (mil veces menos)
            "1.589.100,00" ->     0.0    (¡en silencio!, por el except)
        Y esos valores son el glosado/reclamado/aprobado de cada ítem del
        detallado. `parse_valor_cop` entiende los dos formatos y deja igual el
        que ya funcionaba."""
        return parse_valor_cop(v)

    n = 0
    for fila in filas:
        factura = (fila.get("FACTURA") or "").strip()
        accion = (fila.get("ACCION") or "").strip()
        if not factura or accion in ("ELIMINADA", ""):
            continue
        db.add(
            ItemDetalladoAdresRecord(
                paquete_id=paquete_id,
                factura_clave=normalizar_factura(factura),
                factura=factura,
                grupo=(fila.get("GRUPO") or "").strip(),
                codigo=(fila.get("CODIGO") or "").strip(),
                nombre=(fila.get("NOMBRE") or "").strip(),
                cantidad=num(fila.get("CANT_ORIGINAL")),
                valor_facturado=num(fila.get("VR_ENT_ORIGINAL")),
                valor_reclamado=num(fila.get("VALOR_RECLAMADO")),
                valor_aprobado=num(fila.get("VALOR_APROBADO")),
                valor_glosado=num(fila.get("VALOR_GLOSADO")),
                accion=accion,
                cantidad_nueva=num(fila.get("CANT_NUEVA")),
                valor_nuevo=num(fila.get("VR_ENT_NUEVO")),
                cruce_por=(fila.get("CRUCE_POR") or "").strip(),
                tipo_renglon=(fila.get("TIPO_RENGLON") or "").strip(),
                causales=(fila.get("CAUSALES_GLOSA") or "").strip(),
                observacion=(fila.get("OBSERVACION") or "").strip(),
            )
        )
        n += 1
    db.commit()
    logger.info("Bitácora del paquete %s: %d ítem(s) del detallado", paquete_id, n)
    return n


# ─── Reparto del trabajo: quién audita cada factura ──────────────────────────

# El área reparte el paquete en una tabla de tres columnas y la manda así:
#
#     FACTURA      PROFESIONAL        TECNICO
#     HUS405724    JEFE LAURA         OSCAR
#     HUS406048    SIN PERTINENCIA    CAROLINA
#
# El TÉCNICO es el gestor de cuentas y el PROFESIONAL la médica auditora.
# «SIN PERTINENCIA» no es una persona: es la anotación del área para decir que
# esa factura no tiene glosas de pertinencia, así que no lleva médica. Se
# guarda tal cual está escrito —es el dato del área— pero no cuenta como
# profesional en el conteo que devuelve esta función.
ALIAS_REPARTO: dict[str, tuple[str, ...]] = {
    "factura": ("FACTURA", "NUMERO FACTURA", "NRO FACTURA"),
    "gestor": ("TECNICO", "GESTOR", "AUDITOR", "RESPONSABLE"),
    "medico": ("PROFESIONAL", "MEDICO"),
}
SIN_MEDICO = "SIN PERTINENCIA"


def _filas_del_archivo(contenido: bytes, nombre_archivo: str) -> list[list]:
    """Las filas de un xlsx/csv que llega por la web, con el lector del repo."""
    sufijo = Path(nombre_archivo or "").suffix.lower()
    if sufijo not in (".xlsx", ".xlsm", ".csv", ".txt"):
        sufijo = ".xlsx"
    with tempfile.NamedTemporaryFile(suffix=sufijo, delete=False) as tmp:
        tmp.write(contenido)
        ruta = Path(tmp.name)
    try:
        return _leer_filas(ruta)
    finally:
        ruta.unlink(missing_ok=True)


def leer_reparto_de_archivo(
    contenido: bytes, nombre_archivo: str = ""
) -> dict[str, tuple[str, str]]:
    """`{clave de factura: (gestor, médico)}` a partir del archivo del área."""
    filas = _filas_del_archivo(contenido, nombre_archivo)
    idx = _fila_encabezado(filas, ALIAS_REPARTO, minimo=2)
    if idx < 0:
        raise ValueError(
            "No reconocí el encabezado. El archivo debe traer una fila con FACTURA y, al "
            "lado, TECNICO (o GESTOR) y PROFESIONAL (o MEDICO)."
        )
    cols = _mapear_columnas(filas[idx], ALIAS_REPARTO)
    if "factura" not in cols or "gestor" not in cols:
        raise ValueError("El archivo tiene que traer al menos las columnas FACTURA y TECNICO.")

    def val(fila: list, campo: str) -> str:
        j = cols.get(campo, -1)
        if not (0 <= j < len(fila)) or fila[j] is None:
            return ""
        return str(fila[j]).strip()

    reparto: dict[str, tuple[str, str]] = {}
    for fila in filas[idx + 1 :]:
        clave = normalizar_factura(val(fila, "factura"))
        if not clave or clave == "0":
            continue
        reparto[clave] = (val(fila, "gestor"), val(fila, "medico"))
    return reparto


def importar_reparto(
    db: Session, contenido: bytes, *, paquete_id: int, nombre_archivo: str = ""
) -> dict:
    """Pone quién audita cada factura del paquete: técnico (gestor) y médica.

    POR QUÉ EXISTE (02-09-2026). La columna GESTOR del informe sale de la macro,
    y en los paquetes 31078 y 31073 viene vacía: las 81 facturas del 31078
    salían «(sin gestor asignado)». El área sí tiene el reparto hecho, en su
    propia tabla de FACTURA / PROFESIONAL / TÉCNICO, pero no había por dónde
    subirlo. Esto lo sube.

    Solo escribe lo que el archivo trae: una celda vacía **no borra** lo que ya
    estaba. Devuelve el detalle de lo que cambió y de lo que quedó por fuera,
    para que nada pase inadvertido.
    """
    reparto = leer_reparto_de_archivo(contenido, nombre_archivo)
    if not reparto:
        raise ValueError("El archivo no trae ninguna factura.")

    fichas = db.query(FacturaAdresRecord).filter(FacturaAdresRecord.paquete_id == paquete_id).all()
    en_el_paquete = {f.factura_clave for f in fichas}

    facturas_tocadas = 0
    for f in fichas:
        gestor, medico = reparto.get(f.factura_clave, ("", ""))
        cambio = False
        if gestor and f.gestor != gestor:
            f.gestor = gestor
            cambio = True
        if medico and f.medico != medico:
            f.medico = medico
            cambio = True
        facturas_tocadas += 1 if cambio else 0

    # Los renglones llevan el mismo reparto de su factura: así la hoja POR
    # GESTOR del informe y el filtro por gestor de la pantalla reparten de
    # verdad, sin tener que mirar la ficha una por una.
    glosas_tocadas = 0
    for g in db.query(GlosaAdresRecord).filter(GlosaAdresRecord.paquete_id == paquete_id).all():
        gestor, medico = reparto.get(g.factura_clave, ("", ""))
        cambio = False
        if gestor and g.gestor != gestor:
            g.gestor = gestor
            cambio = True
        if medico and g.medico != medico:
            g.medico = medico
            cambio = True
        glosas_tocadas += 1 if cambio else 0

    db.commit()

    sin_asignar = sorted(en_el_paquete - set(reparto))
    sobran = sorted(set(reparto) - en_el_paquete)
    gestores = sorted({g for g, _ in reparto.values() if g})
    medicos = sorted({m for _, m in reparto.values() if m and m.upper() != SIN_MEDICO})
    logger.info(
        "Reparto del paquete %s: %d factura(s) y %d glosa(s) actualizadas; "
        "%d sin asignación, %d del archivo no están en el paquete",
        paquete_id,
        facturas_tocadas,
        glosas_tocadas,
        len(sin_asignar),
        len(sobran),
    )
    return {
        "en_el_archivo": len(reparto),
        "facturas_actualizadas": facturas_tocadas,
        "glosas_actualizadas": glosas_tocadas,
        "sin_asignar": sin_asignar,
        "no_estan_en_el_paquete": sobran,
        "gestores": gestores,
        "medicos": medicos,
        "sin_pertinencia": sum(1 for _, m in reparto.values() if m and m.upper() == SIN_MEDICO),
    }


# ─── La plata que cuenta y la cifra oficial del ADRES ────────────────────────


def recalcular_conteo(
    db: Session, *, paquete_id: int | None = None, factura_clave: str | None = None
) -> int:
    """Pone al día la marca `cuenta_valor` de las facturas que siguen abiertas.

    25-11-2026. La marca se guarda al cargar el paquete, así que los que ya
    estaban cargados la tienen con la regla vieja, la de los renglones
    seguidos: a la HUS314460 le contaba tres CLENOX de más. Esto la vuelve a
    sacar con `marcar_conteo_por_servicio` sin recargar nada (recargar borra el
    detallado y le cambia el número al paquete).

    Las facturas CERRADAS no se tocan: conservan la cifra con la que se
    respondieron (15-09-2026). Devuelve cuántos renglones cambiaron. No hace
    commit: eso le toca a quien la llama.
    """
    # Las sesiones del motor no escriben solas antes de consultar (autoflush
    # apagado): una factura recién reabierta se leería todavía CERRADA.
    db.flush()
    if not paquete_id:
        # Al arrancar se recorre la base entera: un paquete a la vez, para no
        # tener todos los renglones en memoria.
        return sum(
            recalcular_conteo(db, paquete_id=p, factura_clave=factura_clave)
            for (p,) in db.query(PaqueteAdresRecord.id).order_by(PaqueteAdresRecord.id).all()
        )
    qf = db.query(FacturaAdresRecord.factura_clave, FacturaAdresRecord.estado).filter(
        FacturaAdresRecord.paquete_id == paquete_id
    )
    qg = db.query(
        GlosaAdresRecord.id,
        GlosaAdresRecord.factura_clave,
        GlosaAdresRecord.codigo,
        GlosaAdresRecord.valor_glosado,
        GlosaAdresRecord.consecutivo,
        GlosaAdresRecord.descripcion,
        GlosaAdresRecord.causal_codigo,
        GlosaAdresRecord.cuenta_valor,
    ).filter(GlosaAdresRecord.paquete_id == paquete_id)
    if factura_clave:
        qf = qf.filter(FacturaAdresRecord.factura_clave == factura_clave)
        qg = qg.filter(GlosaAdresRecord.factura_clave == factura_clave)
    cerradas = {c for c, estado in qf.all() if (estado or "").strip().upper() == "CERRADA"}
    if cerradas:  # un paquete viejo, todo cerrado, no carga ni un renglón
        qg = qg.filter(GlosaAdresRecord.factura_clave.notin_(sorted(cerradas)))
    grupos: dict[str, list] = defaultdict(list)
    for fila in qg.order_by(GlosaAdresRecord.id).all():
        grupos[fila.factura_clave].append(fila)

    cambian: dict[bool, list[int]] = {True: [], False: []}
    for clave_factura, filas in grupos.items():
        marcas = marcar_conteo_por_servicio(
            [
                _clave_item(clave_factura, f.codigo, f.valor_glosado, f.consecutivo, f.descripcion)
                for f in filas
            ],
            [f.causal_codigo for f in filas],
        )
        for f, marca in zip(filas, marcas, strict=True):
            # Sin marca guardada cuenta, como dice la columna (DEFAULT 1).
            if marca != (True if f.cuenta_valor is None else bool(f.cuenta_valor)):
                cambian[marca].append(f.id)

    for marca, ids in cambian.items():
        for i in range(0, len(ids), 500):
            for g in db.query(GlosaAdresRecord).filter(GlosaAdresRecord.id.in_(ids[i : i + 500])):
                g.cuenta_valor = marca
    db.flush()
    return len(cambian[True]) + len(cambian[False])


def importar_cifras_oficiales(db: Session, contenido: bytes, *, paquete_id: int) -> dict:
    """La glosa del ADRES por factura, sin volver a cargar el paquete.

    25-11-2026, paquete 31142. Lo que había entrado con el paquete como cifra
    oficial era la suma del mismo reporte, con los renglones repetidos: a la
    HUS314460 le ponía $1.923.804,50, y el ADRES le glosó $1.126.808,50
    (Yesid: «deberian ser 1.126.808,50»). La cifra del ADRES está en el
    «Reporte detalle reclamaciones» del portal (Reclamaciones → Reportes Lupa
    al giro), que se lee igual que el archivo de facturas del paquete.

    Solo cambian las facturas que vienen en el archivo. Las demás se quedan con
    la que tenían: el detalle de pagos del ADRES no trae las facturas glosadas
    completas, porque a esas no les pagó nada. De paso se ponen al día las
    marcas de lo que cuenta (`recalcular_conteo`), para que la comparación sea
    contra la regla de hoy.
    """
    paquete = db.get(PaqueteAdresRecord, paquete_id)
    if paquete is None:
        raise LookupError(f"No existe el paquete {paquete_id}")
    oficiales = _leer_temporal(contenido, ".xlsx", leer_oficiales)
    if not oficiales:
        raise ValueError(
            "El archivo no trae una columna de factura y una de valor glosado. Use el "
            "«Reporte detalle reclamaciones» del portal del ADRES (Reclamaciones → Reportes "
            "Lupa al giro) o el archivo de facturas del paquete, sin cambiarles los títulos."
        )
    fichas = db.query(FacturaAdresRecord).filter(FacturaAdresRecord.paquete_id == paquete_id).all()
    con_cifra = [f for f in fichas if f.factura_clave in oficiales]
    if not con_cifra:
        raise ValueError(
            f"Ninguna factura del archivo es del paquete {paquete.numero_paquete}. "
            "Revise que sea el archivo de ese paquete."
        )
    for f in con_cifra:
        f.valor_glosado_oficial = oficiales[f.factura_clave]
    renglones = recalcular_conteo(db, paquete_id=paquete_id)

    lista = listar_facturas(db, paquete_id=paquete_id, limite=len(fichas) + 1)
    # La plata del paquete: la del ADRES donde se sabe; donde no, la del detalle.
    paquete.valor_glosado = round(
        sum(
            x["valor_glosado"] if x["valor_glosado_oficial"] is None else x["valor_glosado_oficial"]
            for x in lista
        ),
        2,
    )
    db.commit()
    en_el_paquete = {f.factura_clave for f in fichas}
    no_cuadran = [x["factura"] for x in lista if x["cuadra"] is False]
    logger.info(
        "Cifra oficial del paquete %s: %d factura(s) con cifra, %d sin ella, %d no cuadran",
        paquete.numero_paquete,
        len(con_cifra),
        len(fichas) - len(con_cifra),
        len(no_cuadran),
    )
    return {
        "paquete": paquete.numero_paquete,
        "en_el_archivo": len(oficiales),
        "facturas_con_cifra": len(con_cifra),
        "facturas_sin_cifra": sorted(f.factura for f in fichas if f.factura_clave not in oficiales),
        "no_estan_en_el_paquete": len(set(oficiales) - en_el_paquete),
        "cuadran": sum(1 for x in lista if x["cuadra"] is True),
        "no_cuadran": no_cuadran,
        "renglones_recalculados": renglones,
        "valor_glosado": paquete.valor_glosado,
    }


def _glosado_para_mostrar(detalle: float, oficial: float | None) -> float:
    """La glosa de la factura que se le muestra al gestor.

    Si el ADRES ya dio su cifra y el detalle cuadra con ella, va la del ADRES,
    con sus centavos: el detalle no trae los renglones de menos de un peso
    (`leer_reporte`), y en la HUS314460 la pantalla diría $1.126.808 donde el
    ADRES dice $1.126.808,50. Si no cuadra, va el detalle, que es lo que el
    gestor tiene enfrente, y el aviso de descuadre dice la otra cifra.
    """
    if oficial is not None and abs(detalle - oficial) < 1:
        return oficial
    return detalle


# ─── Evidencia de todo el paquete, de una sola pasada ────────────────────────


def datos_evidencia_del_paquete(
    db: Session, paquete_id: int, *, estado: str | None = None
) -> list[dict]:
    """Lo que necesita el PDF de evidencia, de todas las facturas del paquete.

    POR QUÉ EXISTE (02-09-2026). Para el ZIP con un PDF por factura. Llamar a
    `consultar_factura` en un bucle son cinco consultas por factura —405 en el
    paquete 31078—; esto lo arma con **tres consultas en total** y con las
    mismas reglas de plata: la glosa total no se responde ítem por ítem y lo
    aceptado se consolida por servicio, con tope en lo glosado.
    """
    fichas = (
        db.query(FacturaAdresRecord)
        .filter(FacturaAdresRecord.paquete_id == paquete_id)
        .order_by(FacturaAdresRecord.factura)
        .all()
    )
    if estado:
        limpio = estado.strip().upper()
        fichas = [f for f in fichas if (f.estado or "PENDIENTE").upper() == limpio]
    if not fichas:
        return []

    glosas = (
        db.query(GlosaAdresRecord)
        .filter(GlosaAdresRecord.paquete_id == paquete_id)
        .order_by(GlosaAdresRecord.factura, GlosaAdresRecord.id)
        .all()
    )
    por_factura: dict[str, list[GlosaAdresRecord]] = defaultdict(list)
    for g in glosas:
        por_factura[g.factura_clave].append(g)

    salida = []
    for f in fichas:
        todas = por_factura.get(f.factura_clave, [])
        if not todas:
            continue
        totales = [g for g in todas if g.glosa_total]
        propias = [g for g in todas if not g.glosa_total]
        decididas = [g for g in propias if g.decision]
        salida.append(
            {
                "factura": f.factura,
                "radicacion": f.radicacion or (todas[0].radicacion if todas else ""),
                "documento_paciente": f.doc_victima or (todas[0].doc_victima if todas else ""),
                "estado": f.estado or "PENDIENTE",
                "glosas": [glosa_dict(g) for g in propias],
                "resumen": {
                    "glosas": len(propias),
                    "decididas": len(decididas),
                    "pendientes": len(propias) - len(decididas),
                    "valor_glosado": sum((g.valor_glosado or 0) for g in propias if g.cuenta_valor),
                    "valor_aceptado": aceptado_consolidado(propias, cerrada=esta_cerrada(f)),
                    "glosas_totales_ocultas": len(totales),
                    "valor_glosas_totales": sum(
                        (g.valor_glosado or 0) for g in totales if g.cuenta_valor
                    ),
                },
            }
        )
    return salida


# ─── Consultar ───────────────────────────────────────────────────────────────


def paquetes_de_factura(db: Session, numero: str) -> list[dict]:
    """En qué paquete(s) está esa factura, con sus glosas y su plata.

    POR QUÉ EXISTE (31-08-2026). El ADRES puede glosar la misma factura en más
    de un paquete. La pantalla trabaja sobre el paquete que el auditor tiene
    escogido arriba, así que al buscar una factura de otro paquete respondía
    «no está en ningún paquete cargado» — y era mentira: sí estaba, en otro.
    Con esto la pantalla puede decir dónde está y llevarlo allá, y la ficha
    puede avisar cuando la misma factura está glosada en dos paquetes.
    """
    clave = normalizar_factura(numero)
    filas = (
        db.query(
            GlosaAdresRecord.paquete_id,
            GlosaAdresRecord.factura,
            GlosaAdresRecord.glosa_total,
            GlosaAdresRecord.cuenta_valor,
            GlosaAdresRecord.valor_glosado,
            GlosaAdresRecord.decision,
            PaqueteAdresRecord.numero_paquete,
        )
        .join(PaqueteAdresRecord, PaqueteAdresRecord.id == GlosaAdresRecord.paquete_id)
        .filter(GlosaAdresRecord.factura_clave == clave)
        .all()
    )
    resumen: dict[int, dict] = {}
    for paquete_id, factura, total, cuenta, glosado, decision, numero_paquete in filas:
        d = resumen.setdefault(
            paquete_id,
            {
                "paquete_id": paquete_id,
                "paquete": numero_paquete or "",
                "factura": factura,
                "glosas": 0,
                "pendientes": 0,
                "valor_glosado": 0.0,
                "glosas_totales_ocultas": 0,
            },
        )
        if cuenta:  # el mismo ítem con varias causales cuenta una sola vez
            d["valor_glosado"] += glosado or 0
        if total:
            d["glosas_totales_ocultas"] += 1
            continue
        d["glosas"] += 1
        if not (decision or "").strip():
            d["pendientes"] += 1
    return sorted(resumen.values(), key=lambda d: -d["paquete_id"])


def consultar_factura(
    db: Session,
    numero: str,
    *,
    paquete_id: int | None = None,
    incluir_totales: bool = False,
) -> dict:
    """Todo lo que el sistema sabe de esa factura, listo para la pantalla.

    Por defecto **no se muestran las glosas totales**: son el desglose de una
    reclamación glosada entera por el FURIPS, no traen causal propia y no se
    responden ítem por ítem. Se cuentan aparte para que nada desaparezca en
    silencio, y con `incluir_totales` se pueden ver.
    """
    clave = normalizar_factura(numero)
    q = db.query(GlosaAdresRecord).filter(GlosaAdresRecord.factura_clave == clave)
    if paquete_id:
        q = q.filter(GlosaAdresRecord.paquete_id == paquete_id)
    todas = q.order_by(GlosaAdresRecord.id).all()
    if not todas:
        return {"encontrada": False, "factura": numero, "glosas": [], "items": []}
    totales = [g for g in todas if g.glosa_total]
    glosas = todas if incluir_totales else [g for g in todas if not g.glosa_total]

    q2 = db.query(ItemDetalladoAdresRecord).filter(ItemDetalladoAdresRecord.factura_clave == clave)
    if paquete_id:
        q2 = q2.filter(ItemDetalladoAdresRecord.paquete_id == paquete_id)
    items = q2.order_by(ItemDetalladoAdresRecord.id).all()

    primera = todas[0]
    paquete = db.get(PaqueteAdresRecord, primera.paquete_id)
    # El ADRES puede glosar la misma factura en más de un paquete: si pasa, hay
    # que decirlo, porque el trabajo del otro paquete no se ve desde acá.
    otros = [p for p in paquetes_de_factura(db, clave) if p["paquete_id"] != primera.paquete_id]
    ficha = (
        db.query(FacturaAdresRecord)
        .filter(FacturaAdresRecord.paquete_id == primera.paquete_id)
        .filter(FacturaAdresRecord.factura_clave == clave)
        .first()
    )
    # Una factura CERRADA ya se respondió y se radicó: sus cifras se conservan
    # tal como se calcularon ese día (pedido de Yesid, 15-09-2026).
    cerrada = esta_cerrada(ficha)
    decididas = [g for g in glosas if g.decision]
    sigue_glosado = sum(
        (i.valor_nuevo or 0) for i in items if i.accion in ("CONSERVADO", "AJUSTADO")
    )

    return {
        "encontrada": True,
        "factura": primera.factura,
        "factura_clave": clave,
        "paquete": {
            "id": paquete.id if paquete else None,
            "numero": paquete.numero_paquete if paquete else "",
            "importado_en": paquete.importado_en.isoformat()
            if paquete and paquete.importado_en
            else None,
        },
        "radicacion": primera.radicacion,
        "documento_paciente": primera.doc_victima,
        "gestor": primera.gestor,
        "medico": primera.medico,
        "resumen": {
            "glosas": len(glosas),
            "decididas": len(decididas),
            "pendientes": len(glosas) - len(decididas),
            # Solo los renglones que cuentan: el mismo ítem con varias causales
            # sale varias veces y su plata es una sola.
            "valor_glosado": sum((g.valor_glosado or 0) for g in glosas if g.cuenta_valor),
            # 10-11-2026: todo lo que glosó el ADRES en la factura, incluidas las
            # glosas totales: la misma cifra de la lista de facturas
            # (`listar_facturas`). La tarjeta decía «según el ADRES» con la cifra
            # sin la glosa total ($ 578.400 contra $ 590.400 en la lista).
            # 25-11-2026: si el ADRES ya dio su cifra y el detalle cuadra, la del
            # ADRES con sus centavos (HUS314460: $1.126.808,50).
            "valor_glosado_adres": _glosado_para_mostrar(
                sum((g.valor_glosado or 0) for g in todas if g.cuenta_valor),
                ficha.valor_glosado_oficial if ficha else None,
            ),
            "valor_aceptado": aceptado_consolidado(glosas, cerrada=cerrada),
            "valor_reclamado": sum((g.valor_reclamado or 0) for g in glosas if g.cuenta_valor),
            "items_detallado": len(items),
            "sigue_glosado_detallado": sigue_glosado,
            "por_asignar": sum(1 for g in glosas if g.requiere_asignacion),
            "sin_centro_costos": sum(1 for g in glosas if not (g.centro_costos or "").strip()),
            # Las glosas totales no se muestran, pero se dicen: nada desaparece
            # en silencio.
            "glosas_totales_ocultas": len(totales),
            "valor_glosas_totales": sum((g.valor_glosado or 0) for g in totales if g.cuenta_valor),
        },
        "valor_glosado_oficial": ficha.valor_glosado_oficial if ficha else None,
        "aviso_descuadre": _aviso_descuadre(ficha, todas),
        # Los servicios que el reporte del ADRES trae en más de un renglón.
        # Se calcula acá y no en la pantalla para que el aviso agrupe con la
        # MISMA clave con la que se consolida la plata: dos criterios distintos
        # serían dos verdades distintas en la misma pantalla.
        "items_repetidos": items_repetidos(glosas, cerrada=cerrada),
        "estado": ficha.estado if ficha else "PENDIENTE",
        "cerrada_por": ficha.cerrada_por if ficha else None,
        "cerrada_en": ficha.cerrada_en.isoformat() if ficha and ficha.cerrada_en else None,
        "reabierta_por": ficha.reabierta_por if ficha else None,
        "nota": ficha.nota if ficha else None,
        "aviso_glosas_totales": (
            (
                f"{len(totales)} renglón(es) de esta factura no se muestran porque "
                f"corresponden a una GLOSA TOTAL: el ADRES glosó la reclamación entera por el "
                f"FURIPS y esos renglones no traen causal propia, así que no se responden uno "
                f"por uno ("
                f"{_pesos(sum((g.valor_glosado or 0) for g in totales if g.cuenta_valor))})."
            )
            if totales
            else ""
        ),
        # Si no hay detallado, se dice por qué y se sigue mostrando todo lo que
        # sí se tiene del reporte del ADRES. No se deja al gestor sin nada.
        "aviso_detallado": (
            ""
            if items
            else (
                "Esta factura no tiene detallado cargado. Puede ser que no viniera en los "
                "lotes que se importaron, o que aún no se haya subido la bitácora del "
                "ajustador de detallados. Abajo está todo lo que sí trae el reporte del ADRES."
            )
        ),
        "otros_paquetes": otros,
        "aviso_otros_paquetes": (
            (
                "Ojo: esta factura también tiene glosas en "
                + ", ".join(
                    f"el paquete {p['paquete'] or p['paquete_id']} "
                    f"({p['glosas']} glosa(s), {_pesos(p['valor_glosado'])})"
                    for p in otros
                )
                + ". Lo que se responda acá no cubre esas: hay que trabajarlas en su paquete."
            )
            if otros
            else ""
        ),
        "catalogo_centros": catalogo_centros(db, primera.paquete_id),
        "glosas": [glosa_dict(g) for g in glosas],
        "items": [_item_dict(i) for i in items],
        "por_clasificacion": _agrupar(glosas),
    }


def _pesos(valor) -> str:
    """`$297.117.350` — con punto de miles, como se escribe en Colombia."""
    return "$" + f"{int(round(valor or 0)):,}".replace(",", ".")


def _pesos_exactos(valor) -> str:
    """`$1.126.808,50`: con centavos cuando los hay, como los da el ADRES."""
    v = round(valor or 0, 2)
    if abs(v - round(v)) < 0.005:
        return _pesos(v)
    entero, centavos = f"{v:,.2f}".split(".")
    return "$" + entero.replace(",", ".") + "," + centavos


def _aviso_descuadre(ficha, todas) -> str:
    """Si el detalle no cuadra con lo que dice el ADRES, se dice.

    En el paquete 31078 pasó en 27 de las 81 facturas: el reporte repite
    renglones sin que haya causales distintas que lo expliquen, y son justo las
    de más plata. Responder con esas cifras es responder con valores dobles o
    triples, que el ADRES puede rechazar por inconsistente.
    """
    if ficha is None or ficha.valor_glosado_oficial is None:
        return ""
    detalle = round(sum((g.valor_glosado or 0) for g in todas if g.cuenta_valor), 2)
    oficial = round(ficha.valor_glosado_oficial, 2)
    if abs(detalle - oficial) < 1:
        return ""
    return (
        f"El ADRES dice que esta factura tiene glosado {_pesos_exactos(oficial)}, pero el "
        f"detalle del reporte suma {_pesos(detalle)}. El reporte del ADRES repite renglones. Antes de "
        f"responder esta factura, baje el detalle del portal (Reclamaciones → Reportes Lupa "
        f"al giro)."
    )


def _cantidad_texto(cant: float) -> str:
    """`3` y no `3.0`: la cantidad que se le declara al ADRES es de ítems."""
    return str(int(cant)) if abs(cant - round(cant)) < 0.0001 else str(cant)


def _clave_item(
    factura_clave: str,
    codigo: str | None,
    valor_glosado: float | None,
    consecutivo: str | None = None,
    descripcion: str | None = None,
) -> tuple:
    """Los renglones del MISMO ítem, para juntar lo que el reporte repite.

    Agrupa los renglones que el reporte del ADRES abre por causal sobre un solo
    servicio: misma factura, mismo consecutivo, mismo código, mismo servicio y
    mismo valor glosado.

    **El consecutivo y el nombre del servicio son los que evitan un error caro**
    (15-09-2026). El ADRES numera cada ítem de la reclamación con su
    «Consecutivo Item»: dos aplicaciones distintas del mismo medicamento llevan
    números distintos aunque coincidan en código y precio, y son dos servicios,
    no uno. Y hay renglones que llegan **sin código** —los materiales de
    osteosíntesis, por ejemplo—: sin el nombre del servicio, dos materiales
    distintos del mismo precio caerían en el mismo grupo y al hospital se le
    recortaría plata que sí le corresponde. En la HUS405985 eso serían $2,9
    millones del KIT DE BIOPSIA VERTEBRAL.

    Cuando el reporte no trae consecutivo —que es lo corriente— la clave queda
    igual que antes y no cambia nada.
    """
    return (
        factura_clave,
        str(consecutivo or "").strip(),
        (codigo or "").strip().upper(),
        (descripcion or "").strip().upper(),
        round(valor_glosado or 0, 2),
    )


def _clave_de(g) -> tuple:
    """La clave del ítem de un renglón de la base."""
    return _clave_item(g.factura_clave, g.codigo, g.valor_glosado, g.consecutivo, g.descripcion)


def esta_cerrada(ficha) -> bool:
    """¿Esta factura ya se respondió y se radicó?

    Las cerradas conservan las cifras con que se respondieron: el papel que
    tiene el ADRES y el que tiene el hospital tienen que decir lo mismo.
    """
    return bool(ficha is not None and (ficha.estado or "").strip().upper() == "CERRADA")


def aceptado_consolidado(glosas, *, cerrada: bool = False) -> float:
    """La plata aceptada de una factura, sin declararla dos veces al ADRES.

    19-08-2026. El reporte del ADRES abre un renglón por cada causal del mismo
    ítem, y la pantalla pide una decisión por renglón —así trabaja el gestor—.
    El GLOSADO ya sabía no contar dos veces (`cuenta_valor`); el ACEPTADO no:
    se sumaban todos los renglones.

    Pasaba de verdad. Factura HUS311371, TAC DE CRÁNEO SIMPLE glosado $700.000
    con dos causales (3209 y 3106): aceptando en las dos, el hospital le
    declaraba al ADRES **$1.400.000 aceptados sobre un ítem glosado $700.000**,
    y el KPI de la factura quedaba con el aceptado por encima del glosado.

    El arreglo NO es copiar el filtro `cuenta_valor`: si el gestor objeta el
    renglón que cuenta y acepta el que no cuenta, el aceptado saldría cero —
    otro dictamen falso, al revés. Se consolida por ítem y se pone tope en lo
    que ese servicio vale.

    15-09-2026. El tope pasó a salir de las causales del grupo, porque la marca
    `cuenta_valor` no ve los renglones repetidos cuando el reporte los trae
    salteados. **Con `cerrada=True` se conserva la regla vieja**: una factura ya
    respondida y radicada no puede cambiar de cifra en el sistema, o el papel
    que tiene el ADRES deja de coincidir con el que tiene el hospital.

    Da bien en los cuatro casos:

      · acepta todo en las dos causales   → el valor del ítem, una vez;
      · reparte 300 y 400 entre causales  → 700, la suma;
      · acepta solo en la que no cuenta   → 700, no cero;
      · dos ítems iguales de verdad       → 1.400, no 700.
    """
    if cerrada:
        # Una factura CERRADA ya se respondió y se radicó: su cifra no se
        # vuelve a calcular. Pedido de Yesid el 15-09-2026, con un paquete
        # entero cerrado encima: «lo que ya está en el sistema dejarlo así...
        # la idea es arreglar paquetes subidos que no estén completos».
        return aceptado_sin_duplicar(
            (
                _clave_item(g.factura_clave, g.codigo, g.valor_glosado),
                g.valor_glosado or 0,
                g.valor_aceptado or 0,
                bool(g.cuenta_valor),
            )
            for g in glosas
        )
    return aceptado_topado_por_servicio(
        (
            _clave_de(g),
            g.causal_codigo,
            g.valor_glosado or 0,
            g.valor_aceptado or 0,
        )
        for g in glosas
    )


def items_repetidos(glosas, *, cerrada: bool = False) -> list[dict]:
    """Los servicios que el reporte del ADRES trae en más de un renglón.

    15-09-2026, reportado por Yesid: «hay veces que el ADRES me lo glosa dos
    veces un servicio que yo he facturado una sola vez y si aceptan este precio
    dos veces me saldra este servicio duplicado y aceptado dos veces».

    Caso real, factura HUS405985: el CUPS 19399 (FACTOR RH ANTI D, $104.300)
    viene con la causal 4308 y otra vez con la 3209. El gestor lo tuvo que
    resolver a mano, escribiendo en la observación «ITEM ACEPTADO POR
    PERTINENCIA CON CODIGO GLOSA 3209 ASI: ...». Esto es para que no le toque.

    **Solo avisa, no decide.** Se dejan por fuera los renglones de **glosa
    total**, que la pantalla no muestra: señalar una fila invisible deja al
    gestor buscando algo que no está.

    Los renglones **sin CUPS** —los materiales de osteosíntesis— sí se avisan,
    porque la clave del ítem incluye el nombre del servicio y no los confunde.
    Y tienen que avisarse: en la HUS405985 el KIT DE BIOPSIA VERTEBRAL viene
    dos veces por $2.990.899, veintiocho veces más plata que el FACTOR RH. Si
    el motor le pone tope a esa plata, el gestor tiene que enterarse.
    """
    grupos: dict[tuple, list] = {}
    for g in glosas:
        if g.glosa_total:
            continue
        grupos.setdefault(_clave_de(g), []).append(g)

    avisos: list[dict] = []
    for filas in grupos.values():
        if len(filas) < 2:
            continue
        primera = filas[0]
        causales = []
        for g in filas:
            causal = (g.causal_codigo or "").strip()
            if causal and causal not in causales:
                causales.append(causal)
        servicios = items_reales([g.causal_codigo for g in filas])
        unidad = primera.valor_glosado or 0
        # Se SUMA por causal. Con un diccionario por comprensión, cuando la
        # misma causal viene en dos renglones el segundo pisaba al primero y el
        # aviso mostraba la mitad de la plata que ya hay escrita — justo el
        # número con el que el gestor decide si acepta o no.
        aceptado_por_causal: dict[str, float] = {}
        for g in filas:
            if (g.valor_aceptado or 0) > 0:
                causal = (g.causal_codigo or "").strip()
                aceptado_por_causal[causal] = round(
                    aceptado_por_causal.get(causal, 0) + (g.valor_aceptado or 0), 2
                )
        avisos.append(
            {
                "codigo": primera.codigo,
                "descripcion": primera.descripcion,
                "valor_glosado": unidad,
                "veces": len(filas),
                "causales": causales,
                "servicios": servicios,
                "ids": [g.id for g in filas],
                "aceptado_escrito": round(sum(g.valor_aceptado or 0 for g in filas), 2),
                "aceptado_declarado": aceptado_consolidado(filas, cerrada=cerrada),
                "tope": tope_del_item(
                    [g.valor_glosado for g in filas], [g.causal_codigo for g in filas]
                ),
                "aceptado_por_causal": aceptado_por_causal,
                "texto": _texto_item_repetido(
                    primera, len(filas), causales, servicios, unidad, aceptado_por_causal
                ),
            }
        )
    return sorted(avisos, key=lambda a: (-a["veces"], -(a["valor_glosado"] or 0)))


def _texto_item_repetido(primera, veces, causales, servicios, unidad, aceptado_por_causal) -> str:
    """El aviso en español, para que el gestor sepa qué hacer sin preguntar."""
    nombre = (primera.descripcion or primera.codigo or "Este servicio").strip()
    lista = " y ".join(causales) if len(causales) <= 2 else ", ".join(causales)
    ya = ""
    if aceptado_por_causal:
        partes = [f"{_pesos(v)} en la causal {c}" for c, v in sorted(aceptado_por_causal.items())]
        ya = f" Ya hay {' y '.join(partes)}."
    if servicios == 1:
        return (
            f"El ADRES trae {nombre} en {veces} renglones (causales {lista}), pero es UN solo "
            f"servicio de {_pesos(unidad)}. Acéptelo en un solo renglón: el total que se le "
            f"declara al ADRES nunca pasa de {_pesos(unidad)}, pero la carta responde causal "
            f"por causal y ahí sí se vería el valor repetido.{ya}"
        )
    return (
        f"El ADRES trae {nombre} {veces} veces, con las causales {lista}. Por las causales "
        f"parecen {servicios} servicios de {_pesos(unidad)} cada uno, pero el sistema no puede "
        f"saber si de verdad se prestaron {servicios} veces o si el reporte los repitió. "
        f"Revíselo contra el detallado antes de aceptar.{ya}"
    )


def cantidad_glosada(cant_reclamada: float | None, cant_aprobada: float | None) -> float:
    """Cuántos ítems del renglón quedaron glosados: reclamados menos aprobados.

    19-08-2026. El gestor decide sobre CANTIDADES, no solo sobre plata: en el
    paquete 31068 hay 277 renglones donde el ADRES reclamó 3 ítems, aprobó 1 y
    glosó 2 (ej. HUS353885, dispositivo 2022DM-0008875-R1: 3 reclamados, 1
    aprobado, $9.200 glosados). Sin este número el gestor no sabe cuántos
    aceptar y termina declarando la cantidad completa.

    Puede dar CERO con valor glosado mayor que cero: ahí no le glosaron
    cantidad sino tarifa (ej. HUS354131, CUPS 21706: 1 reclamado, 1 aprobado,
    $100 glosados). Cero es la respuesta correcta y la pantalla lo explica.
    """
    return max(0.0, round((cant_reclamada or 0) - (cant_aprobada or 0), 4))


def cantidad_en_discusion(cant_reclamada: float | None, cant_aprobada: float | None) -> float:
    """Cuántos ítems del renglón se pueden aceptar como máximo.

    Es la cantidad glosada; y cuando esa da CERO pero sí hay glosa, la que está
    en discusión es la RECLAMADA, porque ahí no le glosaron cantidad sino
    tarifa. Caso real: HUS405942, causal 4302 — el ADRES reclamó 1 consulta de
    urgencias, aprobó 1 y glosó $100. La cantidad glosada es 0 y la que se
    puede aceptar es 1.

    La regla ya estaba escrita en dos sitios (al aplicar sugerencias y en la
    pantalla). Vive acá una sola vez para que el tope y el autorrelleno no se
    contradigan: si se separan, el sistema escribe un número que él mismo
    rechaza después.
    """
    glosada = cantidad_glosada(cant_reclamada, cant_aprobada)
    return glosada if glosada > 0 else max(0.0, round(cant_reclamada or 0, 4))


def _cantidad_numero(texto: str | None) -> float | None:
    """La cantidad aceptada como número, o `None` si no es un número.

    La casilla es de texto porque la macro del equipo escribía cosas como
    «2 UND» o «SEGÚN ANEXO». Eso se respeta: lo que no se puede leer como
    número no se rechaza, se guarda tal cual.
    """
    limpio = str(texto or "").strip().replace(",", ".")
    if not limpio:
        return None
    try:
        numero = float(limpio)
    except ValueError:
        return None
    # «inf» y «nan» son números para Python pero no son cantidades. Sin esto,
    # escribir «inf» tumbaba el guardado con un error de programador en
    # pantalla, y la regla del repo es que eso no se le muestra al auditor.
    return numero if math.isfinite(numero) else None


def _revisar_milesimas(valor_aceptado: float, valor_glosado: float) -> None:
    """La plata no tiene milésimas: «138.829» casi siempre es un punto de miles.

    13-11-2026, paquete ADRES 31112, HUS466438: el gestor escribió «138.829» en
    el valor aceptado, con el punto de miles de Colombia, y se guardaron
    $138,83. La carta salió «POR VALOR $139» y el detallado iba a quedar con
    centavos. La página ya lee los pesos como se escriben en Colombia; esto es
    la red por si la cifra llega por otro lado.

    Lo que es igual a lo glosado pasa, con la tolerancia del tope: es lo que
    manda la página cuando se acepta todo, aunque el reporte traiga ruido de
    Excel.
    """
    centavos = valor_aceptado * 100
    if abs(centavos - round(centavos)) < 0.01:
        return
    if valor_glosado and abs(valor_aceptado - valor_glosado) <= 0.01:
        return
    mensaje = f"No se entiende el valor aceptado {valor_aceptado:g}: la plata no tiene milésimas."
    milesimas = valor_aceptado * 1000
    if abs(milesimas - round(milesimas)) < 1e-6:
        mensaje += f" Si el punto era de miles, escriba {round(milesimas)}."
    raise ValueError(mensaje)


def revisar_topes_del_renglon(
    *,
    valor_glosado: float | None,
    cant_reclamada: float | None = None,
    cant_aprobada: float | None = None,
    valor_aceptado: float | None = None,
    cantidad_aceptada: str | None = None,
    causal: str | None = None,
) -> None:
    """No se puede aceptar más plata ni más ítems de los que el ADRES glosó.

    15-09-2026, reportado por Yesid con la factura HUS405942: el ADRES glosó
    $100 en la causal 4302 y el gestor pudo escribir 500 en la casilla de
    aceptado. El sistema lo guardó sin decir nada. Aceptar es reconocer plata:
    reconocer más de la que le glosaron descuadra la factura y el descuadre
    aparece mucho después, cuando ya nadie sabe de dónde salió.

    Levanta `ValueError` con el mensaje que va a leer el gestor; el router lo
    convierte en un 400. **Solo mira lo que llega en el guardado**, nunca lo
    que ya está en la base: si mirara lo guardado, una factura con un valor
    viejo por encima del tope quedaría trancada y no se podría ni corregir.
    """
    if valor_aceptado is not None:
        if valor_aceptado < 0:
            raise ValueError("No se puede aceptar un valor negativo.")
        _revisar_milesimas(valor_aceptado, valor_glosado or 0)
        techo = valor_glosado or 0
        # Renglón sin plata glosada: se deja como estaba. Topar en cero
        # cambiaría lo que sale impreso en la carta y en el PDF, y eso no se
        # decide sin el área.
        if techo > 0 and valor_aceptado > techo + 0.01:
            de_la_causal = f" (causal {causal})" if causal else ""
            # El techo se escribe redondeado HACIA ABAJO. Con `_pesos` a secas,
            # un glosado de $100,60 salía como «$101» y el mensaje le pedía al
            # gestor escribir justo la cifra que el sistema le rechaza.
            raise ValueError(
                f"No se puede aceptar {_pesos(valor_aceptado)} en este renglón: el ADRES "
                f"solo le glosó {_pesos(math.floor(techo))}{de_la_causal}. "
                f"Escriba {_pesos(math.floor(techo))} o menos."
            )

    cantidad = _cantidad_numero(cantidad_aceptada)
    if cantidad is None:
        return
    if cantidad < 0:
        raise ValueError("No se puede aceptar una cantidad negativa.")
    tope_cant = cantidad_en_discusion(cant_reclamada, cant_aprobada)
    if tope_cant > 0 and cantidad > tope_cant + 0.0001:
        raise ValueError(
            f"No se pueden aceptar {_cantidad_texto(cantidad)} ítems en este renglón: el "
            f"ADRES solo dejó {_cantidad_texto(tope_cant)} en discusión."
        )


def glosa_dict(g: GlosaAdresRecord) -> dict:
    return {
        "id": g.id,
        "codigo": g.codigo,
        "descripcion": g.descripcion,
        "tipo_elemento": g.tipo_elemento,
        "causal_codigo": g.causal_codigo,
        "causal_texto": g.causal_texto,
        "anotacion": g.anotacion,
        "cant_reclamada": g.cant_reclamada,
        "valor_reclamado": g.valor_reclamado,
        "cant_aprobada": g.cant_aprobada,
        "valor_aprobado": g.valor_aprobado,
        "cant_glosada": cantidad_glosada(g.cant_reclamada, g.cant_aprobada),
        "valor_glosado": g.valor_glosado,
        "clasificacion": g.clasificacion,
        "centro_costos": g.centro_costos,
        "centro_costos_por": g.centro_costos_por,
        "requiere_asignacion": bool(g.requiere_asignacion),
        "area_sugerida": g.area_sugerida,
        "motivo_area": g.motivo_area,
        "areas_posibles": list(CAUSALES_DE_DOS_AREAS.get(g.causal_codigo or "", ())),
        "area_asignada_por": g.area_asignada_por,
        "gestor": g.gestor,
        "medico": g.medico,
        "sugerencia": g.sugerencia,
        "confianza": g.confianza,
        "motivo": g.motivo,
        "estado_detallado": g.estado_detallado,
        "glosa_total": bool(g.glosa_total),
        "cuenta_valor": bool(g.cuenta_valor),
        "decision": g.decision,
        "observacion_tecnico": g.observacion_tecnico,
        "cantidad_aceptada": g.cantidad_aceptada,
        "valor_aceptado": g.valor_aceptado,
        "decidido_por": g.decidido_por,
        "decidido_en": g.decidido_en.isoformat() if g.decidido_en else None,
        "respuesta": _fila_macro(g).rta_glosa_completa,
    }


def _item_dict(i: ItemDetalladoAdresRecord) -> dict:
    return {
        "id": i.id,
        "grupo": i.grupo,
        "codigo": i.codigo,
        "nombre": i.nombre,
        "cantidad": i.cantidad,
        "valor_facturado": i.valor_facturado,
        "valor_glosado": i.valor_glosado,
        "accion": i.accion,
        "cantidad_nueva": i.cantidad_nueva,
        "valor_nuevo": i.valor_nuevo,
        "cruce_por": i.cruce_por,
        "tipo_renglon": i.tipo_renglon,
        "causales": i.causales,
        "observacion": i.observacion,
    }


def _agrupar(glosas: list[GlosaAdresRecord]) -> list[dict]:
    grupos: dict[str, dict] = {}
    for g in glosas:
        clave = g.clasificacion or "SIN CLASIFICAR"
        d = grupos.setdefault(
            clave, {"clasificacion": clave, "glosas": 0, "valor": 0.0, "pendientes": 0}
        )
        d["glosas"] += 1
        d["valor"] += g.valor_glosado or 0
        if not g.decision:
            d["pendientes"] += 1
    return sorted(grupos.values(), key=lambda d: -d["valor"])


def _fila_macro(g: GlosaAdresRecord, *, con_codigo: bool = False) -> FilaMacro:
    """Convierte la fila de la base al modelo que arma el texto de respuesta.

    `con_codigo` copia el CUPS (15-09-2026). Sin él, la carta agrupa los
    renglones por (factura, "", valor glosado) y confunde servicios distintos
    que por casualidad valen lo mismo, declarando de MENOS. Va apagado por
    defecto porque encenderlo cambia la agrupación, y las facturas ya cerradas
    y radicadas conservan las cifras con las que se respondieron.
    """
    return FilaMacro(
        factura=g.factura,
        codigo=(g.codigo or "") if con_codigo else "",
        descripcion=g.descripcion or "",
        descripcion_glosa=g.causal_texto or "",
        valor_glosado=g.valor_glosado or 0,
        codigo_numerico=g.causal_codigo or "",
        observacion=g.decision or "",
        observacion_tecnico=g.observacion_tecnico or "",
        cantidad_aceptada=g.cantidad_aceptada or "",
        valor_aceptado=g.valor_aceptado or 0,
    )


def texto_respuesta_factura(db: Session, numero: str, *, paquete_id: int | None = None) -> str:
    """El texto de respuesta consolidado, igual que el que arma la macro."""
    clave = normalizar_factura(numero)
    q = db.query(GlosaAdresRecord).filter(GlosaAdresRecord.factura_clave == clave)
    if paquete_id:
        q = q.filter(GlosaAdresRecord.paquete_id == paquete_id)
    glosas = q.order_by(GlosaAdresRecord.id).all()
    # Una factura CERRADA conserva la carta con la que se respondió: se arma
    # con el criterio viejo. Las que siguen abiertas usan el arreglo.
    ficha = (
        db.query(FacturaAdresRecord)
        .filter(FacturaAdresRecord.factura_clave == clave)
        .order_by(FacturaAdresRecord.id.desc())
        .first()
        if not paquete_id
        else db.query(FacturaAdresRecord)
        .filter(FacturaAdresRecord.paquete_id == paquete_id)
        .filter(FacturaAdresRecord.factura_clave == clave)
        .first()
    )
    arreglar = not esta_cerrada(ficha)
    return armar_texto_respuesta(
        [_fila_macro(g, con_codigo=arreglar) for g in glosas],
        topar_por_servicio=arreglar,
    )


# ─── Decidir ─────────────────────────────────────────────────────────────────


def guardar_decision(
    db: Session,
    glosa_id: int,
    *,
    decision: str | None,
    observacion_tecnico: str | None = None,
    cantidad_aceptada: str | None = None,
    valor_aceptado: float | None = None,
    centro_costos: str | None = None,
    medico: str | None = None,
    usuario: str = "",
) -> GlosaAdresRecord:
    """Guarda lo que el gestor decidió para una glosa."""
    glosa = db.get(GlosaAdresRecord, glosa_id)
    if glosa is None:
        raise LookupError(f"No existe la glosa {glosa_id}")
    # Antes de escribir nada: no se acepta más de lo que el ADRES glosó en este
    # renglón. Se revisa acá y no en el router para que ningún otro camino se
    # lo salte, y antes de tocar la fila para no dejarla a medio escribir.
    revisar_topes_del_renglon(
        valor_glosado=glosa.valor_glosado,
        cant_reclamada=glosa.cant_reclamada,
        cant_aprobada=glosa.cant_aprobada,
        valor_aceptado=valor_aceptado,
        cantidad_aceptada=cantidad_aceptada,
        causal=glosa.causal_codigo,
    )
    if decision is not None:
        limpia = decision.strip().upper()
        if limpia and limpia not in DECISIONES:
            raise ValueError(f"Decisión no válida: {decision!r}. Use una de {DECISIONES}.")
        glosa.decision = limpia or None
        glosa.decidido_por = usuario
        glosa.decidido_en = datetime.now(UTC)
    if observacion_tecnico is not None:
        glosa.observacion_tecnico = observacion_tecnico
    if cantidad_aceptada is not None:
        glosa.cantidad_aceptada = cantidad_aceptada
    if valor_aceptado is not None:
        glosa.valor_aceptado = valor_aceptado
    if centro_costos is not None:
        glosa.centro_costos = centro_oficial(centro_costos, catalogo_centros(db, glosa.paquete_id))
        glosa.centro_costos_por = usuario
    if medico is not None:
        glosa.medico = medico
    # Apenas alguien toca una glosa, la factura deja de estar pendiente. Una
    # factura ya cerrada NO se reabre sola: eso lo decide el gestor.
    _marcar_en_proceso(db, glosa)
    db.commit()
    db.refresh(glosa)
    return glosa


# ─── Responder varias glosas de la misma causal de una sola vez ─────────────
#
# 21-08-2026, pedido de Yesid: «hay glosas que vienen por 7 ítems y a esos 7
# se les da la misma respuesta, y hoy por hoy lo hacen uno a uno».
#
# En la factura HUS405724 la causal 3209 —«la ayuda diagnóstica no tiene
# justificación»— viene sobre RX de pie y RX de pierna: servicios distintos,
# misma respuesta. Escribirla dos veces es trabajo regalado; con siete, es
# media mañana.
#
# TRES CANDADOS, y ninguno sobra:
#
#  1. Se manda la lista EXPLÍCITA de ids, nunca un filtro. Si el cuerpo fuera
#     {causal: "3209", factura: "..."} el servidor decidiría a qué filas va, y
#     podría alcanzar filas que el gestor nunca vio en pantalla. Se aplica
#     exactamente lo que la persona marcó.
#  2. La causal y la clasificación viajan como testigo de lo que se vio. Cada
#     id tiene que pertenecer a esa causal, a esa clasificación, a la misma
#     factura y al mismo paquete. El que no cumpla NO se escribe y sale en los
#     avisos.
#  3. NO se acepta valor ni cantidad en el lote. La respuesta técnica se puede
#     compartir; la plata no. Cada glosa tiene su propio valor glosado y
#     copiarlo de una a otra sería inventar cifras.


def responder_en_lote(
    db: Session,
    *,
    glosa_ids: list[int],
    observacion_tecnico: str,
    decision: str | None = None,
    causal_codigo: str = "",
    clasificacion: str = "",
    usuario: str = "",
) -> dict:
    """Aplica UNA misma respuesta a varias glosas de la misma causal.

    Devuelve cuántas se aplicaron, cuáles, y por qué se omitió cada una de las
    que no. Nunca falla entera por una fila mala: hace lo que puede y lo
    cuenta.
    """
    if not glosa_ids:
        raise ValueError("No se recibió ninguna glosa.")
    if len(glosa_ids) > 200:
        raise ValueError("Son demasiadas glosas para un solo lote (máximo 200).")

    limpia: str | None = None
    if decision is not None:
        limpia = decision.strip().upper() or None
        if limpia and limpia not in DECISIONES:
            raise ValueError(f"Decisión no válida: {decision!r}. Use una de {DECISIONES}.")

    filas = db.query(GlosaAdresRecord).filter(GlosaAdresRecord.id.in_(list(set(glosa_ids)))).all()
    por_id = {g.id: g for g in filas}

    # El ámbito lo fija la PRIMERA glosa encontrada: todas tienen que ser de su
    # misma factura y su mismo paquete.
    ancla = next((por_id[i] for i in glosa_ids if i in por_id), None)
    if ancla is None:
        raise LookupError("Ninguna de las glosas existe.")

    causal = (causal_codigo or "").strip()
    clasif = (clasificacion or "").strip().upper()

    aplicadas: list[int] = []
    avisos: list[dict] = []

    for gid in glosa_ids:
        g = por_id.get(gid)
        if g is None:
            avisos.append({"glosa_id": gid, "motivo": "no existe"})
            continue
        if g.paquete_id != ancla.paquete_id or g.factura_clave != ancla.factura_clave:
            avisos.append({"glosa_id": gid, "motivo": "es de otra factura"})
            continue
        if causal and (g.causal_codigo or "").strip() != causal:
            avisos.append({"glosa_id": gid, "motivo": f"no es de la causal {causal}"})
            continue
        if clasif and _clasificacion_efectiva(g) != clasif:
            avisos.append({"glosa_id": gid, "motivo": "es de otra clasificación"})
            continue
        if getattr(g, "glosa_total", False):
            avisos.append(
                {"glosa_id": gid, "motivo": "es una glosa total, no se responde por ítem"}
            )
            continue

        g.observacion_tecnico = observacion_tecnico
        if limpia is not None:
            g.decision = limpia
            g.decidido_por = usuario
            g.decidido_en = datetime.now(UTC)
        _marcar_en_proceso(db, g)
        aplicadas.append(gid)

    db.commit()
    return {
        "ok": bool(aplicadas),
        "aplicadas": len(aplicadas),
        "omitidas": len(avisos),
        "ids_aplicadas": aplicadas,
        "avisos": avisos,
    }


def _clasificacion_efectiva(g: GlosaAdresRecord) -> str:
    """La clasificación con la que el gestor VE la glosa en pantalla."""
    if getattr(g, "requiere_asignacion", False):
        return "POR ASIGNAR"
    return (g.clasificacion or "SIN CLASIFICAR").strip().upper()


def causales_repetidas(db: Session, *, paquete_id: int, factura_clave: str) -> list[dict]:
    """Las causales que vienen 2 o más veces en una factura.

    Es lo que alimenta el aviso «esta causal viene 7 veces, ¿misma respuesta
    para todas?». Solo propone: quién entra al lote lo decide el gestor.
    """
    filas = (
        db.query(GlosaAdresRecord)
        .filter(GlosaAdresRecord.paquete_id == paquete_id)
        .filter(GlosaAdresRecord.factura_clave == factura_clave)
        .all()
    )
    grupos: dict[tuple[str, str], dict] = {}
    for g in filas:
        causal = (g.causal_codigo or "").strip()
        if not causal or getattr(g, "glosa_total", False):
            continue
        clave = (causal, _clasificacion_efectiva(g))
        grupo = grupos.setdefault(
            clave,
            {
                "causal_codigo": causal,
                "causal_texto": (g.causal_texto or "").strip(),
                "clasificacion": clave[1],
                "glosas": 0,
                "sin_responder": 0,
                "valor": 0.0,
                "ids": [],
            },
        )
        grupo["glosas"] += 1
        grupo["valor"] += float(g.valor_glosado or 0)
        grupo["ids"].append(g.id)
        if not (g.decision or "").strip():
            grupo["sin_responder"] += 1

    repetidas = [g for g in grupos.values() if g["glosas"] >= 2]
    repetidas.sort(key=lambda g: (-g["glosas"], g["causal_codigo"]))
    return repetidas


def _marcar_en_proceso(db: Session, glosa: GlosaAdresRecord) -> None:
    ficha = (
        db.query(FacturaAdresRecord)
        .filter(FacturaAdresRecord.paquete_id == glosa.paquete_id)
        .filter(FacturaAdresRecord.factura_clave == glosa.factura_clave)
        .first()
    )
    if ficha is not None and ficha.estado == "PENDIENTE":
        ficha.estado = "EN PROCESO"


# ─── La lista de facturas a auditar ──────────────────────────────────────────


def listar_facturas(
    db: Session,
    *,
    paquete_id: int | None = None,
    estado: str | None = None,
    gestor: str | None = None,
    buscar: str = "",
    limite: int = 400,
) -> list[dict]:
    """Las facturas del paquete con su avance, para la lista de trabajo.

    Es lo primero que ve el gestor al entrar: qué facturas hay, cuántas glosas
    tiene cada una, cuánto le falta y cuáles ya cerró.
    """
    q = db.query(FacturaAdresRecord)
    if paquete_id:
        q = q.filter(FacturaAdresRecord.paquete_id == paquete_id)
    else:
        ultimo = db.query(PaqueteAdresRecord).order_by(PaqueteAdresRecord.id.desc()).first()
        if ultimo is None:
            return []
        q = q.filter(FacturaAdresRecord.paquete_id == ultimo.id)
        paquete_id = ultimo.id
    if estado:
        q = q.filter(FacturaAdresRecord.estado == estado.strip().upper())
    if gestor:
        q = q.filter(FacturaAdresRecord.gestor == gestor)
    texto = (buscar or "").strip()
    if texto:
        q = q.filter(FacturaAdresRecord.factura.ilike(f"%{texto}%"))
    fichas = q.order_by(FacturaAdresRecord.factura).limit(limite).all()
    if not fichas:
        return []

    # Un solo recorrido por las glosas del paquete: la pantalla pide 324
    # facturas de una vez y no puede hacer 324 consultas.
    avance: dict[str, dict] = {}
    filas = (
        db.query(
            GlosaAdresRecord.factura_clave,
            GlosaAdresRecord.glosa_total,
            GlosaAdresRecord.decision,
            GlosaAdresRecord.valor_glosado,
            GlosaAdresRecord.valor_aceptado,
            GlosaAdresRecord.requiere_asignacion,
            GlosaAdresRecord.cuenta_valor,
            GlosaAdresRecord.codigo,
            GlosaAdresRecord.causal_codigo,
            GlosaAdresRecord.consecutivo,
            GlosaAdresRecord.descripcion,
        )
        .filter(GlosaAdresRecord.paquete_id == paquete_id)
        .all()
    )
    # Los renglones aceptados se guardan agrupados por ítem para consolidarlos
    # después: el mismo servicio sale una vez por causal y su plata es una sola.
    aceptados_por_item: dict[str, list] = {}
    for (
        clave,
        total,
        decision,
        glosado,
        aceptado,
        por_asignar,
        cuenta,
        codigo,
        causal,
        consecutivo,
        descripcion,
    ) in filas:
        a = avance.setdefault(
            clave,
            {
                "glosas": 0,
                "decididas": 0,
                "valor_glosado": 0.0,
                "valor_aceptado": 0.0,
                "por_asignar": 0,
                "ocultas": 0,
            },
        )
        # La plata es TODA la que el ADRES glosó en la factura, incluidas las
        # glosas totales: es la cifra que hay que defender y la que se compara
        # con la oficial. Lo que cambia con las totales es que no se responden
        # renglón por renglón, así que no cuentan como glosas a trabajar.
        if cuenta:  # el mismo ítem con varias causales cuenta una sola vez
            a["valor_glosado"] += glosado or 0
        if total:
            a["ocultas"] += 1
            continue
        a["glosas"] += 1
        aceptados_por_item.setdefault(clave, []).append(
            (
                _clave_item(clave, codigo, glosado, consecutivo, descripcion),
                causal,
                glosado or 0,
                aceptado or 0,
                bool(cuenta),
                _clave_item(clave, codigo, glosado),  # la clave vieja, para las cerradas
            )
        )
        if decision:
            a["decididas"] += 1
        if por_asignar:
            a["por_asignar"] += 1

    # Cada factura con su regla: las CERRADAS conservan la cifra con la que se
    # respondieron; las abiertas usan el tope por servicio.
    cerradas = {f.factura_clave for f in fichas if esta_cerrada(f)}
    for clave, renglones in aceptados_por_item.items():
        if clave in cerradas:
            avance[clave]["valor_aceptado"] = aceptado_sin_duplicar(
                (r[5], r[2], r[3], r[4]) for r in renglones
            )
        else:
            avance[clave]["valor_aceptado"] = aceptado_topado_por_servicio(
                (r[0], r[1], r[2], r[3]) for r in renglones
            )

    salida = []
    for f in fichas:
        a = avance.get(f.factura_clave, {})
        glosas = a.get("glosas", 0)
        decididas = a.get("decididas", 0)
        salida.append(
            {
                "factura": f.factura,
                "factura_clave": f.factura_clave,
                "radicacion": f.radicacion,
                "documento_paciente": f.doc_victima,
                "gestor": f.gestor,
                "medico": f.medico,
                "estado": f.estado,
                "cerrada_por": f.cerrada_por,
                "cerrada_en": f.cerrada_en.isoformat() if f.cerrada_en else None,
                "glosas": glosas,
                "decididas": decididas,
                "pendientes": glosas - decididas,
                "por_asignar": a.get("por_asignar", 0),
                "glosas_totales_ocultas": a.get("ocultas", 0),
                "valor_glosado": _glosado_para_mostrar(
                    a.get("valor_glosado", 0.0), f.valor_glosado_oficial
                ),
                "valor_glosado_oficial": f.valor_glosado_oficial,
                "cuadra": (
                    None
                    if f.valor_glosado_oficial is None
                    else abs(a.get("valor_glosado", 0.0) - f.valor_glosado_oficial) < 1
                ),
                "valor_aceptado": a.get("valor_aceptado", 0.0),
                "avance": round(decididas / glosas * 100) if glosas else 100,
            }
        )
    return salida


ESTADOS_FACTURA = ("PENDIENTE", "EN PROCESO", "CERRADA")


def cambiar_estado_factura(
    db: Session,
    factura: str,
    *,
    estado: str,
    paquete_id: int | None = None,
    usuario: str = "",
    nota: str | None = None,
) -> dict:
    """Cierra una factura cuando el gestor termina, o la vuelve a abrir.

    Cerrar **no bloquea nada**: es una marca para saber qué falta. Reabrir deja
    constancia de quién lo hizo, porque encima ya se generó la evidencia.
    """
    limpia = (estado or "").strip().upper()
    if limpia not in ESTADOS_FACTURA:
        raise ValueError(f"Estado no válido: {estado!r}. Use uno de {list(ESTADOS_FACTURA)}.")
    clave = normalizar_factura(factura)
    q = db.query(FacturaAdresRecord).filter(FacturaAdresRecord.factura_clave == clave)
    if paquete_id:
        q = q.filter(FacturaAdresRecord.paquete_id == paquete_id)
    ficha = q.order_by(FacturaAdresRecord.id.desc()).first()
    if ficha is None:
        raise LookupError(f"La factura {factura} no está en ningún paquete cargado.")

    ahora = datetime.now(UTC)
    if limpia == "CERRADA":
        ficha.cerrada_por = usuario
        ficha.cerrada_en = ahora
    elif ficha.estado == "CERRADA":  # la estaban reabriendo
        ficha.reabierta_por = usuario
        ficha.reabierta_en = ahora
    ficha.estado = limpia
    if limpia != "CERRADA":
        # Abierta otra vez, la plata se cuenta con la regla de hoy (25-11-2026).
        recalcular_conteo(db, paquete_id=ficha.paquete_id, factura_clave=ficha.factura_clave)
    if nota is not None:
        ficha.nota = nota
    db.commit()
    db.refresh(ficha)
    return {
        "factura": ficha.factura,
        "estado": ficha.estado,
        "cerrada_por": ficha.cerrada_por,
        "cerrada_en": ficha.cerrada_en.isoformat() if ficha.cerrada_en else None,
        "reabierta_por": ficha.reabierta_por,
        "reabierta_en": ficha.reabierta_en.isoformat() if ficha.reabierta_en else None,
        "nota": ficha.nota,
    }


# ─── Reparto de las causales que trabajan dos áreas (la 4506) ────────────────


def catalogo_centros(db: Session, paquete_id: int | None = None) -> list[str]:
    """El catálogo oficial de centros de costos, para el desplegable."""
    if paquete_id:
        paquete = db.get(PaqueteAdresRecord, paquete_id)
        if paquete and paquete.catalogo_centros:
            try:
                guardado = json.loads(paquete.catalogo_centros)
                if guardado:
                    return list(guardado)
            except (TypeError, ValueError):
                logger.warning("Catálogo de centros ilegible en el paquete %s", paquete_id)
    return list(CATALOGO_CENTROS_COSTOS)


def pendientes_de_asignar(
    db: Session, *, paquete_id: int | None = None, limite: int = 500
) -> list[dict]:
    """Las glosas que esperan a que un super admin les reparta el área."""
    q = db.query(GlosaAdresRecord).filter(GlosaAdresRecord.requiere_asignacion.is_(True))
    if paquete_id:
        q = q.filter(GlosaAdresRecord.paquete_id == paquete_id)
    return [glosa_dict(g) for g in q.order_by(GlosaAdresRecord.id).limit(limite).all()]


def asignar_area(
    db: Session,
    glosa_id: int,
    *,
    area: str,
    usuario: str = "",
    centro_costos: str | None = None,
    medico: str | None = None,
) -> GlosaAdresRecord:
    """El área decide qué área trabaja esta glosa (auditor o superior).

    Hoy aplica a la causal 4506: la misma causal la ven los gestores por
    FACTURACION y las médicas por PERTINENCIA, y quién la toma depende del
    procedimiento y de lo que se glosó.

    Es REVERSIBLE: se puede volver a llamar sobre una glosa ya asignada para
    corregir el área (un error humano no queda en piedra). No borra el trabajo
    de nadie — solo cambia la clasificación y el testigo, y recalcula la
    sugerencia del bot para la nueva área.
    """
    glosa = db.get(GlosaAdresRecord, glosa_id)
    if glosa is None:
        raise LookupError(f"No existe la glosa {glosa_id}")
    opciones = CAUSALES_DE_DOS_AREAS.get(glosa.causal_codigo or "")
    if not opciones:
        raise ValueError(
            f"La causal {glosa.causal_codigo or '(sin causal)'} no se reparte entre áreas."
        )
    limpia = (area or "").strip().upper()
    if limpia not in opciones:
        raise ValueError(f"Área no válida: {area!r}. Use una de {list(opciones)}.")
    glosa.clasificacion = limpia
    glosa.requiere_asignacion = False
    glosa.area_asignada_por = usuario
    glosa.area_asignada_en = datetime.now(UTC)
    # Al cambiar de área cambia lo que se propone: se recalcula la sugerencia.
    glosa.sugerencia, glosa.confianza, glosa.motivo = sugerir(limpia, glosa.causal_codigo or "")
    if centro_costos is not None:
        glosa.centro_costos = centro_oficial(centro_costos, catalogo_centros(db, glosa.paquete_id))
        glosa.centro_costos_por = usuario
    if medico is not None:
        glosa.medico = medico
    db.commit()
    db.refresh(glosa)
    return glosa


def aplicar_sugerencias(
    db: Session,
    *,
    paquete_id: int,
    factura: str | None = None,
    usuario: str = "",
    solo_confianza: str | None = None,
) -> int:
    """Copia las sugerencias del bot a la decisión, sin pisar lo ya decidido."""
    q = db.query(GlosaAdresRecord).filter(GlosaAdresRecord.paquete_id == paquete_id)
    if factura:
        q = q.filter(GlosaAdresRecord.factura_clave == normalizar_factura(factura))
    q = q.filter(GlosaAdresRecord.decision.is_(None))
    q = q.filter(GlosaAdresRecord.sugerencia.isnot(None), GlosaAdresRecord.sugerencia != "")
    if solo_confianza:
        q = q.filter(GlosaAdresRecord.confianza == solo_confianza)
    n = 0
    ahora = datetime.now(UTC)
    pendientes = q.all()
    for glosa in pendientes:
        glosa.decision = glosa.sugerencia
        # Aceptar es reconocer plata: hay que decir CUÁNTA. Este camino solo
        # copiaba la decisión y dejaba el valor en cero, así que la carta al
        # ADRES salía «GLOSA ACEPTADA PARCIAL POR VALOR DE $0» mientras el
        # cuerpo enumeraba las glosas aceptadas por su valor completo. Se llena
        # igual que cuando el gestor acepta de a una desde la pantalla: todo lo
        # glosado del renglón, y la cantidad glosada (no la reclamada).
        # 15-09-2026. Cada renglón se llena con SU valor, también cuando el
        # ADRES repitió el servicio en varias causales. Se intentó dejar el
        # renglón hermano en cero y salió peor: la carta que se radica imprime
        # los renglones sin plata con la plantilla de los objetados, así que
        # quedaba una línea «SE ACEPTA ... POR VALOR DE $104.300» sin cantidad
        # y mal formada. La plata ya no se duplica donde importa —el total que
        # se le declara al ADRES está topado en lo que el servicio vale— y la
        # pantalla le avisa al gestor que el servicio viene repetido.
        if glosa.decision == "SE ACEPTA" and not (glosa.valor_aceptado or 0):
            glosa.valor_aceptado = glosa.valor_glosado or 0
            if not (glosa.cantidad_aceptada or "").strip():
                glosa.cantidad_aceptada = _cantidad_texto(
                    cantidad_en_discusion(glosa.cant_reclamada, glosa.cant_aprobada) or 1
                )
        glosa.decidido_por = usuario
        glosa.decidido_en = ahora
        n += 1
    db.commit()
    return n
