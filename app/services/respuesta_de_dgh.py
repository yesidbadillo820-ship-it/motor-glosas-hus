"""La respuesta de la médica, traída del trámite de DGH a cada renglón de la factura.

01-12-2026. Yesid, con la HUS0000577048 de PPL: «colocaque reescribir ditamen con
soporte de DGH o algo asi no crees? y quita refinar mejor». En las glosas CL la
respuesta la da la médica en su trámite de DGH (MG-26), y hasta hoy se llevaba al
motor con un archivo que armaba Claude y un comando (`pegar_escritos_en_el_motor.py`).

Aquí el gestor sube el export del trámite de DGH (hoja `CRRPTRAMITEOBJECION`, el que
baja DGH con «Exportar») y el motor pone el texto de la médica en el escrito de cada
renglón de la factura, con el mismo código de «Corregir a mano» (`escrito_a_mano`):
pasa por los frenos y queda LISTO o NO LISTO con el motivo, su versión y su renglón en
«Auditoría». El texto va tal cual; solo se le quita el «_x000D_» que deja Excel.

CÓMO EMPAREJA. Cada renglón del trámite va con el renglón de la factura que tiene el
mismo código de glosa y el mismo valor objetado. Si dos renglones del motor quedan
iguales en eso, desempata el nombre del servicio. Si aun así hay más de uno y el
trámite les da textos distintos, no adivina: los deja para revisar.

NO PEGA, y dice por qué:
- un trámite que no está «Confirmado» en DGH (la médica todavía puede cambiarlo);
- un renglón donde la médica aceptó plata (eso se hace con «Aceptar parcial»);
- un renglón donde la médica respondió con un código distinto al del motor;
- un renglón del motor sin escrito («Analizar» primero), cerrado o ya radicado.

Sin `aplicar` solo dice lo que haría: es el ensayo que la pantalla muestra antes de
guardar.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from typing import Any, Optional

#: Las columnas del export del trámite de DGH (`CRRPTRAMITEOBJECION`).
COL_FACTURA = "RecepcionObjecion.FacturaCartera.Factura"
COL_ESTADO = "EstadoActual"
COL_TRAMITE = "Consecutivo"
COL_CODIGO = "ListadoConceptos.DetalleRecepcionObjecion.ConceptoObjecion.Codigo"
COL_SERVICIO = "ListadoConceptos.DetalleRecepcionObjecion.ServicioProductoFactura.Descripcion"
COL_VALOR = "ListadoConceptos.DetalleRecepcionObjecion.ValorObjecion"
COL_RESPUESTA = "ListadoConceptos.ConceptoObjecion.Codigo"
COL_ACEPTADO = "ListadoConceptos.ValorAceptado"
COL_TEXTO = "ListadoConceptos.Observaciones"
OBLIGATORIAS = (COL_FACTURA, COL_CODIGO, COL_VALOR, COL_TEXTO)

QUIEN_POR_DEFECTO = "respuesta-de-dgh"


class TramiteInvalido(ValueError):
    """El archivo no es un export del trámite de DGH que se pueda leer."""


@dataclass
class RenglonTramite:
    """Un concepto del trámite de DGH, con la respuesta de la médica."""

    fila: int
    factura: str
    codigo: str
    valor: int
    servicio: str = ""
    estado: str = ""
    tramite: str = ""
    codigo_respuesta: str = ""
    valor_aceptado: int = 0
    texto: str = ""


@dataclass
class Resultado:
    """Lo que pasó (o pasaría) con un renglón del trámite."""

    renglon: RenglonTramite
    que_hace: str  # "pega", "revisa", "nada" o "no se toca"
    motivo: str = ""
    concepto_id: Optional[int] = None
    glosa_id: Optional[int] = None
    antes: str = ""
    despues: str = ""
    motivos_despues: list = field(default_factory=list)
    guardado: Optional[dict] = None  # lo que devuelve «Corregir a mano», para la pantalla

    def como_dict(self) -> dict:
        r = self.renglon
        return {
            "fila": r.fila,
            "codigo": r.codigo,
            "valor_objetado": r.valor,
            "servicio": r.servicio,
            "codigo_respuesta": r.codigo_respuesta,
            "caracteres": len(r.texto),
            "que_hace": self.que_hace,
            "motivo": self.motivo,
            "concepto_id": self.concepto_id,
            "glosa_id": self.glosa_id,
            "antes": self.antes,
            "despues": self.despues,
            "motivos_despues": list(self.motivos_despues[:3]),
            "guardado": self.guardado,
        }


def _limpio(texto: Any) -> str:
    from app.services.recepcion_service import sin_marcas_de_excel

    return sin_marcas_de_excel(texto)


def _pesos(valor: Any) -> int:
    from app.utils.moneda import parse_valor_cop

    try:
        return int(round(float(parse_valor_cop(valor) or 0)))
    except (TypeError, ValueError):
        return 0


def factura_corta(texto: Any) -> str:
    """«HUS0000577048» o «HUS577048» → «HUS577048», para comparar."""
    m = re.search(r"([A-Z]{2,4})\s*0*(\d+)", str(texto or "").upper())
    return f"{m.group(1)}{m.group(2)}" if m else ""


def _nombre(texto: Any) -> str:
    """El nombre del servicio para comparar: mayúsculas, sin tildes ni signos."""
    import unicodedata

    t = unicodedata.normalize("NFKD", str(texto or "").upper())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^A-Z0-9]+", " ", t).strip()


def leer_el_tramite(contenido: bytes) -> list[RenglonTramite]:
    """Los renglones del export del trámite de DGH. `TramiteInvalido` si no lo es."""
    import openpyxl

    try:
        libro = openpyxl.load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    except Exception as e:  # noqa: BLE001 — se dice qué pasó, abajo
        raise TramiteInvalido(
            "No se pudo abrir el archivo como Excel. Suba el export del trámite de DGH (.xlsx)."
        ) from e
    try:
        for hoja in libro.worksheets:
            filas = hoja.iter_rows(values_only=True)
            for n_enc, encabezado in enumerate(filas, start=1):
                nombres = [str(c or "").strip() for c in encabezado]
                if all(c in nombres for c in OBLIGATORIAS):
                    break
                if n_enc >= 5:
                    encabezado = None
                    break
            else:
                encabezado = None
            if not encabezado:
                continue
            ix = {c: i for i, c in enumerate(nombres)}

            def dato(fila: tuple, col: str) -> Any:
                i = ix.get(col)
                return fila[i] if i is not None and i < len(fila) else None

            renglones = []
            for n, fila in enumerate(filas, start=n_enc + 1):
                codigo = _limpio(dato(fila, COL_CODIGO)).upper()
                factura = _limpio(dato(fila, COL_FACTURA)).upper()
                if not codigo or not factura:
                    continue
                renglones.append(
                    RenglonTramite(
                        fila=n,
                        factura=factura,
                        codigo=codigo,
                        valor=_pesos(dato(fila, COL_VALOR)),
                        servicio=_limpio(dato(fila, COL_SERVICIO)),
                        estado=_limpio(dato(fila, COL_ESTADO)),
                        tramite=_limpio(dato(fila, COL_TRAMITE)),
                        codigo_respuesta=_limpio(dato(fila, COL_RESPUESTA)).upper(),
                        valor_aceptado=_pesos(dato(fila, COL_ACEPTADO)),
                        texto=_limpio(dato(fila, COL_TEXTO)),
                    )
                )
            if not renglones:
                raise TramiteInvalido("El trámite de DGH no trae ningún concepto.")
            return renglones
    finally:
        libro.close()
    raise TramiteInvalido(
        "Ese Excel no es el export del trámite de DGH: le faltan las columnas "
        + ", ".join(f"«{c}»" for c in OBLIGATORIAS)
        + ". Bájelo de DGH desde el trámite de objeción, con «Exportar»."
    )


def _por_que_no_el_renglon(r: RenglonTramite) -> str:
    if r.estado and r.estado.strip().upper() != "CONFIRMADO":
        return (
            f"el trámite de DGH está «{r.estado}», no «Confirmado»: la médica todavía "
            "puede cambiarlo"
        )
    if len(r.texto) < 20:
        return "la médica no escribió respuesta en este concepto"
    if r.valor_aceptado > 0:
        from app.services.dictamen_pdf import formatear_cop

        return (
            f"la médica aceptó {formatear_cop(r.valor_aceptado)}: eso se hace en el motor "
            "con «Aceptar parcial», no se pega"
        )
    return ""


def emparejar(renglones: list[RenglonTramite], conceptos: list) -> list[tuple]:
    """Cada renglón del trámite con su concepto del motor: [(renglon, concepto|None,
    motivo)]. El motivo dice por qué no se emparejó."""
    usados: set[int] = set()
    salida: list[tuple] = []
    por_llave: dict[tuple, list] = {}
    for c in conceptos:
        llave = (str(c.codigo_glosa or "").strip().upper(), _pesos(c.valor_objetado))
        por_llave.setdefault(llave, []).append(c)
    textos_por_llave: dict[tuple, set] = {}
    for r in renglones:
        textos_por_llave.setdefault((r.codigo, r.valor), set()).add(r.texto)
    for r in renglones:
        candidatos = [c for c in por_llave.get((r.codigo, r.valor), []) if c.id not in usados]
        if len(candidatos) > 1:
            mismo = [c for c in candidatos if _nombre(c.cups_descripcion) == _nombre(r.servicio)]
            if mismo:
                candidatos = mismo
        if not candidatos:
            salida.append(
                (r, None, "la factura no tiene en el motor un renglón con ese código y valor")
            )
            continue
        if len(candidatos) > 1 and len(textos_por_llave[(r.codigo, r.valor)]) > 1:
            salida.append(
                (
                    r,
                    None,
                    "hay varios renglones con ese código, valor y servicio, y el trámite les "
                    "da textos distintos: no se adivina cuál es cuál",
                )
            )
            continue
        c = candidatos[0]
        usados.add(c.id)
        salida.append((r, c, ""))
    return salida


def _veredicto(glosa: Any) -> str:
    from app.services import veredicto_guardado as vg

    estado = str(getattr(glosa, "veredicto_radicar", "") or "")
    return {vg.LISTO: "LISTO", vg.NO_LISTO: "NO LISTO"}.get(estado, "SIN CALIFICAR")


def _por_que_no_la_glosa(glosa: Any) -> str:
    from app.services import respuesta_del_concepto as rdc

    cerrado = rdc._lo_cerrado(glosa)
    if cerrado:
        return cerrado
    if (getattr(glosa, "workflow_state", "") or "").upper() == "RADICADA_EN_EPS" or getattr(
        glosa, "radicado_en", None
    ):
        return "ya se radicó ante la entidad"
    return ""


def traer(
    db: Any,
    glosa_id: int,
    contenido: bytes,
    *,
    aplicar: bool,
    quien: str = QUIEN_POR_DEFECTO,
    rol: str = "",
) -> dict:
    """Pone en el escrito de cada renglón de la factura la respuesta de la médica del
    trámite de DGH (`contenido`, el Excel). `glosa_id` es cualquier glosa de la factura
    (la del libro o la de un renglón). Sin `aplicar` no guarda nada."""
    from app.models.db import ConceptoGlosaRecord, GlosaRecord
    from app.services import escrito_a_mano as eam
    from app.services import escrito_cambiado as ec
    from app.services import respuesta_del_concepto as rdc
    from app.services.codigo_de_respuesta import para_el_portal
    from app.services.detector_requiere_soportes import sin_dictamen_real

    glosa = db.get(GlosaRecord, glosa_id)
    if glosa is None:
        raise LookupError("Glosa no encontrada")
    libro_id = glosa.id
    if getattr(glosa, "responde_concepto_id", None):
        concepto = db.get(ConceptoGlosaRecord, glosa.responde_concepto_id)
        if concepto is not None:
            libro_id = concepto.glosa_id
    libro = db.get(GlosaRecord, libro_id)
    factura = factura_corta(getattr(libro, "factura", "") or getattr(glosa, "factura", ""))

    renglones = leer_el_tramite(contenido)
    de_otra = sorted({r.factura for r in renglones if factura_corta(r.factura) != factura})
    renglones = [r for r in renglones if factura_corta(r.factura) == factura]
    if not renglones:
        raise TramiteInvalido(
            f"El trámite no trae conceptos de la factura {libro.factura if libro else ''}"
            + (f" (trae: {', '.join(de_otra[:5])})" if de_otra else "")
            + ". Suba el trámite de esta factura."
        )

    conceptos = (
        db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == libro_id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )
    copias = rdc.copias_de(db, conceptos)
    resultados: list[Resultado] = []
    for r, concepto, motivo in emparejar(renglones, conceptos):
        res = Resultado(r, "no se toca", motivo, concepto.id if concepto else None)
        resultados.append(res)
        if concepto is None:
            continue
        res.motivo = _por_que_no_el_renglon(r)
        if res.motivo:
            continue
        g = copias.get(concepto.id)
        if g is None or sin_dictamen_real(getattr(g, "dictamen", None)):
            res.motivo = "el renglón no tiene un escrito todavía: use «Analizar» primero"
            continue
        res.glosa_id, res.antes = g.id, _veredicto(g)
        res.motivo = _por_que_no_la_glosa(g)
        if res.motivo:
            continue
        codigo_motor = para_el_portal(getattr(g, "codigo_respuesta", ""), g.dictamen)
        if r.codigo_respuesta and codigo_motor and r.codigo_respuesta != codigo_motor:
            res.motivo = (
                f"la médica respondió {r.codigo_respuesta} y el motor tiene {codigo_motor}: "
                "decida cuál va antes de pegar"
            )
            continue
        try:
            nuevo, que_cambio = eam.dictamen_con_el_escrito(g.dictamen, r.texto)
            res.que_hace = "pega"
        except eam.NoSeGuardo as e:
            if e.mensaje != eam.NO_CAMBIO:
                res.motivo = e.mensaje
                continue
            nuevo, que_cambio, res.que_hace = g.dictamen, "el escrito", "revisa"
        # La respuesta de la médica es de una persona (17-12-2026, el aviso de la entidad).
        revision = ec.revisar(g, nuevo, dictamen_anterior=g.dictamen, de_una_persona=True)
        res.despues = "NO LISTO" if revision.bloqueado else "LISTO"
        res.motivos_despues = list(revision.motivos)
        if (
            res.que_hace == "revisa"
            and revision.dictamen == g.dictamen
            and res.despues == res.antes
        ):
            res.que_hace, res.motivo = "nada", "ya tenía la respuesta de la médica"
            continue
        if not aplicar:
            continue
        guardado = eam.guardar(
            db,
            g,
            nuevo,
            que_cambio=(
                f"{que_cambio} con la respuesta de la médica del trámite de DGH"
                + (f" N.º {r.tramite}" if r.tramite else "")
            ),
            quien=quien,
            rol=rol,
            gemelos=False,
        )
        res.guardado = guardado
        res.despues = "NO LISTO" if guardado.get("bloqueado_para_radicar") else "LISTO"
        res.motivos_despues = list(guardado.get("motivos_bloqueo") or [])

    pegan = [x for x in resultados if x.que_hace in ("pega", "revisa")]
    con_tramite = {x.concepto_id for x in resultados if x.concepto_id}
    return {
        "factura": getattr(libro, "factura", "") or "",
        "glosa_del_libro": libro_id,
        "aplicado": bool(aplicar),
        "tramites": sorted({r.tramite for r in renglones if r.tramite}),
        "renglones": [x.como_dict() for x in resultados],
        "se_pegan": len(pegan),
        "no_listos": sum(1 for x in pegan if x.despues == "NO LISTO"),
        "no_se_tocan": sum(1 for x in resultados if x.que_hace == "no se toca"),
        "de_otras_facturas": de_otra,
        # Los renglones de la factura que este trámite no trae: quedan como están.
        "renglones_sin_tramite": sum(1 for c in conceptos if c.id not in con_tramite),
    }
