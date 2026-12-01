"""La entrada única: el auditor sube el libro de Cartera y el motor lo revisa (06-11-2026).

Yesid, 06-11-2026: «EL AUDITOR SUBE EL EXCEL. EL MOTOR HACE EL TRABAJO. EL BUZÓN
ME ENTREGA LOS PROBLEMAS. YO DECIDO QUÉ REQUIERE AUTORIZACIÓN Y QUÉ MEJORA
IMPLEMENTAR.»

QUÉ ARCHIVO. El libro GLOSAS_Y_DEVOLUCIONES que manda Cartera. En un solo archivo
trae lo que hasta hoy se trabajaba por separado:
- la lista de Cartera (hojas INICIAL y RATIFICADA): factura, entidad,
  consecutivo de DGH, valor de la glosa y vencimiento;
- el export de SEGUIMIENTO de DGH (hojas I, R y D): un renglón por concepto.
Las hojas se reconocen por sus encabezados, no por su nombre, con los mismos
alias de «Importar recepción» (`recepcion_service.COLUMN_ALIASES` y
`CONCEPTO_COLS`): una sola forma de leer el libro en todo el motor.

QUÉ HACE. Lee, cruza la lista con los conceptos y corre las reglas de abajo.
Cada hallazgo dice la factura, la hoja y la fila, para que se pueda comprobar
sin fe ciega (mandamiento 10). Todo es determinista: sin IA, y sin tocar la base.
Lo que hace con la base (el buzón, el historial) está en `procesos_entrada.py`.

LO QUE NO HACE, A PROPÓSITO.
- No carga las glosas a la bandeja. Eso lo hace «Importar recepción», y al
  terminar pone a la IA a responder (cuesta plata) y les manda correos a los
  gestores. Queda como acción que el usuario autoriza (`plan` → AUTORIZACION).
- No cambia ninguna cifra (regla 5 de OBJECIONES): si algo no cuadra, lo dice.
- No revisa todavía las devoluciones (hoja DEVOLUCIONES y sus conceptos DE):
  las cuenta y lo dice en `avisos`. La importación tampoco las carga como
  glosas (`recepcion_service`, PN-45): una devolución no es una glosa.

LAS LECCIONES DE LOS DOS LIBROS REALES (20-10 y 26-10), antes de escribir esto.
- La columna `ValorObjecion` de DGH viene en 0 en todas las filas: no sirve para
  cuadrar. Se cuadra la lista de Cartera contra la suma de los conceptos.
- Cartera calcula VENCE como la recepción + 13 días hábiles (la cuenta del
  motor), en 156 de 158 y en 193 de 193 filas. Las que se salen de la regla de
  su propio libro se avisan (dos, de MUNDIAL SOAT y del Dispensario nivel, el
  20-10); no se dice cuál es la correcta.
- La búsqueda de la ficha de entidades empataba en 39 de 189 nombres reales (NUEVA
  EPS caía en CAPITAL SALUD; MUNDIAL y LA PREVISORA SOAT, en AXA COLPATRIA). Desde
  el 17-11-2026 la ficha sale por el NIT del pagador, que trae el export de DGH
  (`Tercero.Documento`): `radicacion_entidades.buscar_ficha`. Lo que todavía no
  se distingue queda «por confirmar», con el motivo, y va al buzón para que
  Cartera corrija la ficha (regla FICHA_AMBIGUA).
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from io import BytesIO
from typing import Any, Callable, Iterable, Optional

from openpyxl import load_workbook

from app.services.catalogo_glosas import CATALOGO_COMPLETO
from app.services.recepcion_service import (
    COLUMN_ALIASES,
    CONCEPTO_COLS,
    _a_fecha,
    _a_float,
    _mapear_cabeceras,
    _normalizar_eps_canonica,
)
from app.services.vencimiento_dinamico import (
    dias_habiles_entre,
    dias_restantes_hoy,
    umbral_critico,
)

TIPO_LIBRO_CARTERA = "LIBRO_CARTERA"
TIPO_DESCONOCIDO = "DESCONOCIDO"
BOT = "entrada-unica"

# Los encabezados se buscan en las primeras filas: el libro real trae un título
# encima del de INICIAL (como en «Importar recepción»).
_FILAS_PARA_ENCABEZADO = 20
# Tolerancia para cuadrar plata: un peso (los valores llegan con decimales).
_UN_PESO = 1.0
# Lo que se guarda de cada observación como evidencia.
_LARGO_EVIDENCIA = 160


@dataclass(frozen=True)
class Regla:
    """Una revisión del libro. `categoria` dice quién la arregla:
    ARCHIVO (el dato vino mal), HUMANA (alguien decide o completa) o CODIGO (el
    motor necesita un cambio)."""

    id: str
    titulo: str
    tipo: str  # VENCIMIENTO | ARITMETICA | DOCUMENTAL | DATOS | CANAL
    categoria: str  # ARCHIVO | HUMANA | CODIGO
    gravedad: str  # ALTA | MEDIA | BAJA
    recomendacion: str
    # ¿Lo que encuentra va al buzón? Los avisos de plazo no (P-177, 10-11-2026,
    # Yesid: «dale, saque los avisos de plazo del Buzón»): cambian cada día, no
    # tienen una causa que arreglar y ya están en Inicio y en Vencimientos. Se
    # siguen contando en «Subir Excel» y en su reporte.
    al_buzon: bool = True


REGLAS: dict[str, Regla] = {
    r.id: r
    for r in (
        Regla(
            "VENCIDA",
            "Glosas vencidas que el motor no tiene trabajadas",
            "VENCIMIENTO",
            "HUMANA",
            "ALTA",
            "Contéstelas hoy. Si ya se contestaron por fuera del motor, regístrelo en la "
            "bandeja para que no vuelvan a salir.",
            al_buzon=False,
        ),
        Regla(
            "VENCE_HOY",
            "Glosas que vencen hoy",
            "VENCIMIENTO",
            "HUMANA",
            "ALTA",
            "Hoy es el último día hábil: contéstelas antes de terminar la jornada.",
            al_buzon=False,
        ),
        Regla(
            "POR_VENCER",
            "Glosas en el margen crítico de vencimiento",
            "VENCIMIENTO",
            "HUMANA",
            "MEDIA",
            "Están a pocos días hábiles del vencimiento (PN-24): priorícelas.",
            al_buzon=False,
        ),
        Regla(
            "VENCE_FUERA_DE_REGLA",
            "Vencimientos que no siguen la cuenta del resto del libro",
            "ARITMETICA",
            "ARCHIVO",
            "MEDIA",
            "Confirme esa fecha con Cartera antes de planear la respuesta. El motor no "
            "dice cuál es la correcta.",
        ),
        Regla(
            "SIN_CONCEPTOS_DGH",
            "Glosas de la lista de Cartera sin conceptos en DGH",
            "DATOS",
            "HUMANA",
            "ALTA",
            "Sin los conceptos en DGH no se puede armar el MASIVO: pídale a Cartera "
            "(recepción de glosas) que los registre.",
        ),
        Regla(
            "VALOR_NO_CUADRA",
            "El valor de la lista de Cartera no cuadra con los conceptos de DGH",
            "ARITMETICA",
            "ARCHIVO",
            "ALTA",
            "Aclare con Cartera cuál es el valor antes de contestar. El motor no cambia "
            "ninguna cifra.",
        ),
        Regla(
            "CONCEPTOS_SIN_LISTA",
            "Conceptos de DGH sin su glosa en la lista de Cartera",
            "DATOS",
            "ARCHIVO",
            "BAJA",
            "Puede ser una glosa que Cartera todavía no pasó a la lista: confírmelo.",
        ),
        Regla(
            "GLOSA_TOTAL",
            "Glosas por el valor total de la factura",
            "DOCUMENTAL",
            "HUMANA",
            "MEDIA",
            "La entidad objeta toda la factura: revise que cada concepto tenga su propio "
            "sustento antes de defenderla.",
        ),
        Regla(
            "OBJETADO_MAYOR",
            "Lo objetado supera lo facturado",
            "ARITMETICA",
            "ARCHIVO",
            "ALTA",
            "Un mismo valor no puede objetarse dos veces: revise la doble glosa con la "
            "entidad y con Cartera.",
        ),
        Regla(
            "CAUSAL_NO_CONCUERDA",
            "La causal y la observación de la glosa no dicen lo mismo",
            "DOCUMENTAL",
            "HUMANA",
            "ALTA",
            "Decida si se defiende o se acepta: es una decisión del auditor. Para "
            "defenderla hace falta el soporte de lo que dice la observación.",
        ),
        Regla(
            "CODIGO_FUERA_DE_CATALOGO",
            "Códigos de glosa que no están en la Res. 2284",
            "DOCUMENTAL",
            "ARCHIVO",
            "MEDIA",
            "Pídale a la entidad o a Cartera el código correcto: sin él, la respuesta va a ciegas.",
        ),
        Regla(
            "SIN_CODIGO",
            "Conceptos sin código de glosa",
            "DATOS",
            "ARCHIVO",
            "MEDIA",
            "Sin la causal el motor no sabe contra qué defiende: pida el código.",
        ),
        Regla(
            "VALOR_CERO",
            "Conceptos con valor en cero o negativo",
            "ARITMETICA",
            "ARCHIVO",
            "BAJA",
            "Revise con Cartera si el concepto se registró bien en DGH.",
        ),
        Regla(
            "OID_REPETIDO",
            "Conceptos repetidos en el export de DGH",
            "DATOS",
            "ARCHIVO",
            "MEDIA",
            "Saque el export otra vez: un concepto repetido duplica el valor.",
        ),
        Regla(
            "FILA_INCOMPLETA",
            "Filas de la lista sin entidad, consecutivo o vencimiento",
            "DATOS",
            "ARCHIVO",
            "MEDIA",
            "Complete esas filas en el libro: sin esos datos no se puede ni planear ni contestar.",
        ),
        Regla(
            "SIN_CANAL",
            "Entidades sin canal de respuesta en la ficha",
            "CANAL",
            "HUMANA",
            "MEDIA",
            "Complete en la ficha de entidades por dónde se contesta (portal, correo o físico).",
        ),
        Regla(
            "FICHA_AMBIGUA",
            "La ficha de entidades no distingue a la entidad",
            "CANAL",
            # 17-11-2026: era CODIGO («hay que corregir la búsqueda»). La búsqueda ya
            # va por el NIT; lo que queda lo arregla Cartera en la ficha.
            "HUMANA",
            "MEDIA",
            "Revise la ficha de entidades (RADICAR_FACTURAS_ENTIDADES.xlsx): el NIT o el "
            "nombre de esta entidad no deja escoger una sola ficha, o la ficha de ese NIT "
            "tiene otro nombre. Mientras tanto, el canal de esa entidad queda por confirmar.",
        ),
    )
}

# Una causal que no concuerda con su observación: (código, palabra de la
# observación, lo que dice cada una). Solo lo que ya se vio en un caso real:
# la HUS0000513550 de MUTUAL (06-11-2026), 49 FA1305 con «no se encuentra
# habilitado», cuando la FA1305 es «diferente cobertura».
_CAUSALES_QUE_NO_CONCUERDAN: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "FA1305",
        re.compile(r"habilitad", re.IGNORECASE),
        "La FA1305 es «servicio o tecnología de diferente cobertura» y la observación "
        "dice que el servicio no está habilitado (eso se prueba con el REPS).",
    ),
)

# Qué robot del PC contesta en cada portal (app/services/bots_hus.py). El portal
# sale de radicacion_eps.portal_de(), el mismo de «Radicación ante entidades».
_BOT_DEL_PORTAL = {
    "MUTUAL_SER": "mutual-responder",
    "COOSALUD": "coosalud-responder",
    "SIMED": "simed-responder",
    "FOMAG": "fomag-responder",
}


@dataclass
class Hallazgo:
    regla: str
    entidad: str
    factura: str = ""
    consecutivo: str = ""
    valor: float = 0.0
    detalle: str = ""
    evidencia: str = ""


@dataclass
class Analisis:
    tipo_archivo: str
    hoy: str
    hojas: list[dict[str, Any]] = field(default_factory=list)
    resumen: dict[str, Any] = field(default_factory=dict)
    entidades: list[dict[str, Any]] = field(default_factory=list)
    hallazgos: list[Hallazgo] = field(default_factory=list)
    reglas_aplicadas: list[dict[str, Any]] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    # El dato indispensable que falta, con el porqué (Yesid: «Si falta
    # información, el sistema debe solicitar únicamente el dato indispensable,
    # explicando por qué lo necesita»).
    falta: list[dict[str, str]] = field(default_factory=list)
    # Las glosas del libro, una por renglón, agrupadas como en `entidades`:
    # {entidad: [[factura, consecutivo, valor], …]}. Con esto, «Cómo va cada
    # entidad» las busca en la base sin volver a leer el libro (01-12-2026).
    glosas_del_libro: dict[str, list[list[Any]]] = field(default_factory=dict)

    def como_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["hallazgos"] = [asdict(h) for h in self.hallazgos]
        return d


# ── Lectura del libro ──────────────────────────────────────────────────────


def _texto(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def _factura(v: Any) -> str:
    return re.sub(r"\s+", "", _texto(v)).upper()


def _fecha(v: Any) -> Optional[date]:
    d = _a_fecha(v)
    if isinstance(d, datetime):
        return d.date()
    return d if isinstance(d, date) else None


def _fecha_txt(d: Optional[date]) -> str:
    return d.strftime("%d/%m/%Y") if d else "—"


def _pesos(v: float) -> str:
    return "$ " + f"{round(v):,}".replace(",", ".")


def _encabezado(filas: list[tuple], mapa: dict[str, list[str]], minimo: int) -> tuple[int, dict]:
    """La primera fila (base 0) que parezca encabezado con ese mapa de alias."""
    for n, fila in enumerate(filas[:_FILAS_PARA_ENCABEZADO]):
        if not fila or all(c is None or str(c).strip() == "" for c in fila):
            continue
        indices = _mapear_cabeceras(fila, mapa)
        if len(indices) >= minimo:
            return n, indices
    return -1, {}


def _celda(fila: tuple, idx: dict[str, int], campo: str) -> Any:
    j = idx.get(campo)
    if j is None or j >= len(fila):
        return None
    return fila[j]


@dataclass
class _Glosa:
    hoja: str
    fila: int  # la del Excel (base 1)
    etapa: str  # INICIAL | RATIFICADA
    factura: str
    consecutivo: str
    entidad_original: str
    entidad: str
    valor: float
    vence: Optional[date]
    recepcion: Optional[date]
    gestor: str


@dataclass
class _Concepto:
    hoja: str
    fila: int
    factura: str
    consecutivo: str
    entidad: str
    codigo: str
    oid: str
    valor: float
    valor_factura: float
    observacion: str
    # El pagador de la factura en DGH (`FacturaCartera.Tercero`): su NIT y su
    # nombre. Con el NIT sale la ficha de entidades sin adivinar por el nombre.
    nit: str = ""
    tercero: str = ""


# Cuántas facturas de una entidad con robot se guardan en el resultado.
MAX_FACTURAS_POR_ENTIDAD = 300


def _detalle_facturas(
    e: dict[str, Any], conceptos: dict[str, Counter[str]]
) -> list[dict[str, Any]]:
    filas = []
    for factura, f in sorted(
        (e.get("por_factura") or {}).items(), key=lambda x: (x[1]["vence"] or date.max, x[0])
    ):
        codigos = conceptos.get(factura) or Counter()
        filas.append(
            {
                "factura": factura,
                "glosas": f["glosas"],
                "valor": round(f["valor"], 2),
                "vence": f["vence"].isoformat() if f["vence"] else None,
                "etapa": " y ".join(sorted(f["etapas"])),
                "conceptos": sum(codigos.values()),
                "codigos": ", ".join(f"{c} {n}" for c, n in codigos.most_common(6)),
            }
        )
    return filas[:MAX_FACTURAS_POR_ENTIDAD]


def _leer(contenido: bytes) -> tuple[list[dict], list[_Glosa], list[_Concepto], dict[str, int]]:
    """Las hojas del libro, las glosas de la lista y los conceptos de DGH."""
    wb = load_workbook(BytesIO(contenido), read_only=True, data_only=True)
    hojas: list[dict] = []
    glosas: list[_Glosa] = []
    conceptos: list[_Concepto] = []
    otras = {"devoluciones": 0, "conceptos_de_devolucion": 0}
    try:
        for ws in wb.worksheets:
            filas = list(ws.iter_rows(values_only=True))
            n_con, idx_con = _encabezado(filas, CONCEPTO_COLS, 4)
            n_lis, idx_lis = _encabezado(filas, COLUMN_ALIASES, 3)
            if n_con >= 0 and "factura" in idx_con and "concepto_codigo" in idx_con:
                datos = [
                    (n + 1, f)
                    for n, f in enumerate(filas[n_con + 1 :], start=n_con + 1)
                    if f and _factura(_celda(f, idx_con, "factura"))
                ]
                codigos = [_texto(_celda(f, idx_con, "concepto_codigo")).upper() for _, f in datos]
                # Los conceptos de las devoluciones (DE1601, DE5601…) no son glosas.
                de = sum(1 for c in codigos if c.startswith("DE"))
                if datos and de > len(datos) / 2:
                    otras["conceptos_de_devolucion"] += len(datos)
                    hojas.append(
                        {"nombre": ws.title, "tipo": "CONCEPTOS DE DEVOLUCIÓN", "filas": len(datos)}
                    )
                    continue
                for num, f in datos:
                    entidad_o = _texto(_celda(f, idx_con, "eps_nombre"))
                    conceptos.append(
                        _Concepto(
                            hoja=ws.title,
                            fila=num,
                            factura=_factura(_celda(f, idx_con, "factura")),
                            consecutivo=_texto(_celda(f, idx_con, "consecutivo")),
                            entidad=_normalizar_eps_canonica(entidad_o) or "SIN ENTIDAD",
                            codigo=_texto(_celda(f, idx_con, "concepto_codigo")).upper(),
                            oid=_texto(_celda(f, idx_con, "concepto_oid")),
                            valor=_a_float(_celda(f, idx_con, "concepto_valor")),
                            valor_factura=_a_float(_celda(f, idx_con, "valor_factura")),
                            observacion=_texto(_celda(f, idx_con, "concepto_observacion")),
                            nit=re.sub(r"\D", "", _texto(_celda(f, idx_con, "tercero_nit"))),
                            tercero=_texto(_celda(f, idx_con, "tercero_nombre")),
                        )
                    )
                hojas.append({"nombre": ws.title, "tipo": "CONCEPTOS DE DGH", "filas": len(datos)})
                continue
            if n_lis >= 0 and "factura" in idx_lis:
                datos = [
                    (n + 1, f)
                    for n, f in enumerate(filas[n_lis + 1 :], start=n_lis + 1)
                    if f and _factura(_celda(f, idx_lis, "factura"))
                ]
                es_devolucion = "DEVOL" in ws.title.upper() or "valor_glosa" not in idx_lis
                if es_devolucion:
                    otras["devoluciones"] += len(datos)
                    hojas.append({"nombre": ws.title, "tipo": "DEVOLUCIONES", "filas": len(datos)})
                    continue
                etapa = "RATIFICADA" if "RATIF" in ws.title.upper() else "INICIAL"
                for num, f in datos:
                    entidad_o = _texto(_celda(f, idx_lis, "entidad"))
                    glosas.append(
                        _Glosa(
                            hoja=ws.title,
                            fila=num,
                            etapa=etapa,
                            factura=_factura(_celda(f, idx_lis, "factura")),
                            consecutivo=_texto(_celda(f, idx_lis, "consecutivo_dgh")),
                            entidad_original=entidad_o,
                            entidad=_normalizar_eps_canonica(entidad_o) if entidad_o else "",
                            valor=_a_float(_celda(f, idx_lis, "valor_glosa")),
                            vence=_fecha(_celda(f, idx_lis, "vence")),
                            recepcion=_fecha(_celda(f, idx_lis, "fecha_recepcion")),
                            gestor=_texto(_celda(f, idx_lis, "gestor")),
                        )
                    )
                hojas.append(
                    {"nombre": ws.title, "tipo": f"LISTA DE CARTERA ({etapa})", "filas": len(datos)}
                )
                continue
            hojas.append({"nombre": ws.title, "tipo": "NO RECONOCIDA", "filas": len(filas)})
    finally:
        wb.close()
    return hojas, glosas, conceptos, otras


def glosas_del_libro(
    glosas: list[_Glosa], conceptos: list[_Concepto]
) -> dict[str, list[list[Any]]]:
    """Las glosas del libro por entidad, con la misma entidad de `entidades`:
    `{entidad: [[factura, consecutivo, valor], …]}`, un renglón por glosa de la
    lista de Cartera. Sin lista, las de los conceptos de DGH (una por factura y
    consecutivo, con la suma de sus conceptos), como hace `analizar_libro`."""
    salida: dict[str, list[list[Any]]] = {}
    if glosas:
        for g in glosas:
            salida.setdefault(g.entidad or "SIN ENTIDAD", []).append(
                [g.factura, g.consecutivo, round(g.valor, 2)]
            )
        return salida
    juntas: dict[tuple[str, str, str], float] = {}
    for c in conceptos:
        llave = (c.entidad, c.factura, c.consecutivo)
        juntas[llave] = juntas.get(llave, 0.0) + c.valor
    for (entidad, factura, consecutivo), valor in juntas.items():
        salida.setdefault(entidad, []).append([factura, consecutivo, round(valor, 2)])
    return salida


def leer_glosas_del_libro(contenido: bytes) -> dict[str, list[list[Any]]]:
    """`glosas_del_libro` de un libro guardado. Es para los procesos de antes del
    01-12-2026, que no las guardaron: se lee el libro con la misma lectura de la
    revisión (`_leer`), sin volver a correr las reglas ni tocar el buzón."""
    _, glosas, conceptos, _ = _leer(contenido)
    return glosas_del_libro(glosas, conceptos)


# ── El canal de respuesta de cada entidad ──────────────────────────────────


def _canal(entidad: str, nits: Iterable[str] = (), nombres: Iterable[str] = ()) -> dict[str, Any]:
    """Por dónde se contesta, sin usuario ni clave.

    La ficha sale por el NIT del pagador que trae el export de DGH (`nits`, uno
    por factura) y, sin NIT, por el nombre (`nombres`: los del libro y el del
    tercero). Si no se distingue, no se adivina: `por_confirmar`, `candidatas` y
    `motivo` (regla FICHA_AMBIGUA). Todo en `radicacion_entidades.canal_de_un_grupo`.
    """
    from app.services.radicacion_entidades import canal_de_un_grupo

    canal = canal_de_un_grupo(entidad, nits, nombres)
    bot = _BOT_DEL_PORTAL.get(canal.get("portal_rpa") or "")
    canal["bot"] = bot
    if bot:
        from app.services.bots_hus import CATALOGO_BOTS

        canal["bot_nombre"] = next((b.nombre for b in CATALOGO_BOTS if b.id == bot), bot)
    return canal


def _pasos(entidad: str, canal: dict[str, Any], n_glosas: int) -> list[dict[str, str]]:
    """Qué sigue con las glosas de esa entidad. NIVEL: HECHO (lo hizo el motor),
    REVISION (el motor prepara, una persona mira) y AUTORIZACION (no corre sin
    la orden expresa de una persona: cargar, enviar, decidir plata)."""
    pasos = [
        {
            "paso": "Revisar el libro",
            "como": "El motor cruzó la lista de Cartera con los conceptos de DGH y corrió las reglas.",
            "nivel": "HECHO",
        },
        {
            "paso": "Cargar las glosas a la bandeja",
            "como": "Con «Importar a la bandeja», que usa la importación de recepción de siempre. "
            "Al terminar, la IA prepara las respuestas y a cada gestor le llega su Excel.",
            "nivel": "AUTORIZACION",
        },
        {
            "paso": "Responder en DGH",
            "como": "El MASIVO de DGH, con un texto por concepto, lo carga Cartera (Ing. Nelson).",
            "nivel": "AUTORIZACION",
        },
    ]
    modo = canal.get("modo") or "SIN_DEFINIR"
    if canal.get("por_confirmar"):
        como = (
            "La ficha de entidades no deja claro el canal de esta entidad. "
            + (canal.get("motivo") or "")
            + " Confirme por dónde se contesta antes de enviar."
        )
    elif canal.get("bot"):
        # El robot llena; entrar al portal lo hace una persona (captcha o
        # reCAPTCHA: FOMAG, MUTUAL SER). Por eso no se promete autonomía.
        como = (
            f"En el portal, con el robot «{canal.get('bot_nombre')}», después de que una "
            "persona entra al portal. Primero el piloto o la revisión previa, sin enviar; el "
            "envío solo con su autorización, factura por factura."
        )
    elif modo == "CORREO":
        como = (
            "Por correo"
            + (f" a {canal['correo']}" if canal.get("correo") else "")
            + ", con el oficio GI y los soportes."
        )
    elif modo in ("PORTAL", "PERSONA"):
        como = (
            "En el portal de la entidad, a mano"
            + (f" ({canal['medio'].lower()})" if canal.get("medio") else "")
            + "."
        )
    elif modo == "FISICO":
        como = "En físico, en la dirección de la ficha de entidades."
    else:
        como = "La ficha de entidades no dice por dónde se contesta: hay que completarla."
    pasos.append({"paso": "Responder a la entidad", "como": como, "nivel": "AUTORIZACION"})
    pasos.append(
        {
            "paso": "Oficio GI",
            "como": "Con el número que da Yesid (G-19), en Word con el membrete de SINAC.",
            "nivel": "AUTORIZACION",
        }
    )
    return pasos


# ── Las reglas ─────────────────────────────────────────────────────────────


def _dias_del_plazo(g: _Glosa, hoy: date) -> tuple[Optional[int], str]:
    """Los días hábiles que le quedan a la glosa y desde dónde se contaron.

    La regla única de vencimiento (10-11-2026, PN-22 y PN-24), la de
    Vencimientos, Inicio y la bandeja: 15 días hábiles desde la recepción
    (`dias_restantes_hoy`); negativo es vencida. Sin fecha de recepción solo
    queda el VENCE de Cartera, y se dice."""
    if g.recepcion:
        return dias_restantes_hoy(g.recepcion, hoy), f"recibida el {_fecha_txt(g.recepcion)}"
    if g.vence:
        if g.vence >= hoy:
            dias = dias_habiles_entre(hoy, g.vence) or 0
        else:
            dias = -(dias_habiles_entre(g.vence, hoy) or 0)
        return dias, "sin fecha de recepción: se contó con el VENCE de Cartera"
    return None, ""


def _vencimientos(
    glosas: list[_Glosa], hoy: date, trabajadas: set[tuple[str, str]], hallazgos: list[Hallazgo]
) -> dict[str, int]:
    """Lo vencido, lo que vence hoy y lo crítico, con la regla única.

    Hasta el 10-11-2026 se contaba con el VENCE que pone Cartera (13 días
    hábiles desde la recepción): el mismo libro daba 66 vencidas aquí, 81 en
    Recepción y 22 en Vencimientos. Ahora cuenta como Vencimientos, y el VENCE
    de Cartera va en la evidencia de cada caso; VENCE_FUERA_DE_REGLA sigue
    avisando cuando no cuadra con lo que pone Cartera siempre."""
    critico = umbral_critico()
    cuenta = Counter()
    for g in glosas:
        dias, base = _dias_del_plazo(g, hoy)
        if dias is None:
            cuenta["sin_fecha"] += 1
            continue
        if (g.factura, g.consecutivo) in trabajadas:
            cuenta["trabajadas_en_el_motor"] += 1
            continue
        donde = f"hoja {g.hoja}, fila {g.fila}: {base}" + (
            f"; VENCE de Cartera {_fecha_txt(g.vence)}" if g.vence else ""
        )
        if dias < 0:
            cuenta["vencidas"] += 1
            hallazgos.append(
                Hallazgo(
                    "VENCIDA",
                    g.entidad,
                    g.factura,
                    g.consecutivo,
                    g.valor,
                    f"Se venció hace {-dias} día(s) hábil(es): pasaron los 15 días hábiles "
                    "para contestar.",
                    donde,
                )
            )
        elif dias == 0:
            cuenta["vencen_hoy"] += 1
            hallazgos.append(
                Hallazgo(
                    "VENCE_HOY",
                    g.entidad,
                    g.factura,
                    g.consecutivo,
                    g.valor,
                    "Hoy es el último día hábil del plazo.",
                    donde,
                )
            )
        elif dias <= critico:
            cuenta["por_vencer"] += 1
            hallazgos.append(
                Hallazgo(
                    "POR_VENCER",
                    g.entidad,
                    g.factura,
                    g.consecutivo,
                    g.valor,
                    f"Quedan {dias} día(s) hábil(es) del plazo.",
                    donde,
                )
            )
        else:
            cuenta["en_plazo"] += 1
    return dict(cuenta)


def _regla_del_libro(glosas: list[_Glosa], hallazgos: list[Hallazgo]) -> dict[str, Any]:
    """Cuántos días hábiles pone Cartera entre la recepción y VENCE, por etapa (la
    ratificada tiene su propio plazo), y qué filas se salen. Solo si la regla es
    clara: 10 filas o más de esa etapa, y la cuenta más común en el 80 % o más.
    En los libros del 20-10 y del 26-10, las ratificadas son 6 y 9: no alcanzan."""
    reglas: dict[str, Any] = {}
    for etapa in ("INICIAL", "RATIFICADA"):
        pares = [
            (g, dias_habiles_entre(g.recepcion, g.vence))
            for g in glosas
            if g.etapa == etapa and g.recepcion and g.vence
        ]
        pares = [(g, d) for g, d in pares if d is not None]
        if len(pares) < 10:
            continue
        dias, veces = Counter(d for _, d in pares).most_common(1)[0]
        if veces < 0.8 * len(pares):
            continue
        reglas[etapa] = {"dias_habiles": dias, "filas": veces, "de": len(pares)}
        for g, d in pares:
            if d != dias:
                hallazgos.append(
                    Hallazgo(
                        "VENCE_FUERA_DE_REGLA",
                        g.entidad,
                        g.factura,
                        g.consecutivo,
                        g.valor,
                        f"De la recepción ({_fecha_txt(g.recepcion)}) a VENCE ({_fecha_txt(g.vence)}) hay "
                        f"{d} día(s) hábil(es); en {veces} de {len(pares)} filas de la hoja {g.hoja} hay "
                        f"{dias}.",
                        f"hoja {g.hoja}, fila {g.fila}",
                    )
                )
    return reglas


def _cruce(
    glosas: list[_Glosa], conceptos: list[_Concepto], hallazgos: list[Hallazgo]
) -> dict[str, int]:
    """La lista de Cartera contra los conceptos de DGH, por factura y consecutivo."""
    por_glosa: dict[tuple[str, str], list[_Concepto]] = defaultdict(list)
    for c in conceptos:
        por_glosa[(c.factura, c.consecutivo)].append(c)
    en_lista = {(g.factura, g.consecutivo) for g in glosas}
    cuenta = Counter()
    for g in glosas:
        suyos = por_glosa.get((g.factura, g.consecutivo), [])
        if not suyos:
            cuenta["sin_conceptos"] += 1
            hallazgos.append(
                Hallazgo(
                    "SIN_CONCEPTOS_DGH",
                    g.entidad,
                    g.factura,
                    g.consecutivo,
                    g.valor,
                    f"La lista dice {_pesos(g.valor)} con el consecutivo {g.consecutivo or '—'}, y DGH "
                    "no trae ningún concepto con ese consecutivo.",
                    f"hoja {g.hoja}, fila {g.fila}",
                )
            )
            continue
        suma = sum(c.valor for c in suyos)
        if abs(suma - g.valor) > _UN_PESO:
            cuenta["valor_no_cuadra"] += 1
            hallazgos.append(
                Hallazgo(
                    "VALOR_NO_CUADRA",
                    g.entidad,
                    g.factura,
                    g.consecutivo,
                    g.valor,
                    f"La lista dice {_pesos(g.valor)} y los {len(suyos)} conceptos de DGH suman "
                    f"{_pesos(suma)} (diferencia {_pesos(abs(suma - g.valor))}).",
                    f"hoja {g.hoja}, fila {g.fila}; hoja {suyos[0].hoja}, filas "
                    f"{min(c.fila for c in suyos)} a {max(c.fila for c in suyos)}",
                )
            )
    huerfanos: dict[tuple[str, str], list[_Concepto]] = {
        k: v for k, v in por_glosa.items() if k not in en_lista
    }
    if glosas:  # sin lista no hay contra qué decir que sobran
        for (fac, cons), suyos in huerfanos.items():
            cuenta["conceptos_sin_lista"] += len(suyos)
            hallazgos.append(
                Hallazgo(
                    "CONCEPTOS_SIN_LISTA",
                    suyos[0].entidad,
                    fac,
                    cons,
                    sum(c.valor for c in suyos),
                    f"{len(suyos)} concepto(s) de DGH con el consecutivo {cons} no tienen fila en la "
                    "lista de Cartera.",
                    f"hoja {suyos[0].hoja}, filas {min(c.fila for c in suyos)} a {max(c.fila for c in suyos)}",
                )
            )
    return dict(cuenta)


def _conceptos(conceptos: list[_Concepto], hallazgos: list[Hallazgo]) -> dict[str, int]:
    """Lo que se revisa concepto por concepto y factura por factura."""
    cuenta = Counter()
    vistos: Counter[str] = Counter(c.oid for c in conceptos if c.oid)
    por_glosa: dict[tuple[str, str], list[_Concepto]] = defaultdict(list)
    for c in conceptos:
        por_glosa[(c.factura, c.consecutivo)].append(c)
        donde = f"hoja {c.hoja}, fila {c.fila}"
        if not c.codigo:
            cuenta["sin_codigo"] += 1
            hallazgos.append(
                Hallazgo(
                    "SIN_CODIGO",
                    c.entidad,
                    c.factura,
                    c.consecutivo,
                    c.valor,
                    "Concepto sin código de glosa.",
                    donde,
                )
            )
        elif c.codigo not in CATALOGO_COMPLETO:
            cuenta["codigo_fuera_de_catalogo"] += 1
            hallazgos.append(
                Hallazgo(
                    "CODIGO_FUERA_DE_CATALOGO",
                    c.entidad,
                    c.factura,
                    c.consecutivo,
                    c.valor,
                    f"El código {c.codigo} no está en el catálogo de la Res. 2284 del motor.",
                    donde,
                )
            )
        if c.valor <= 0:
            cuenta["valor_cero"] += 1
            hallazgos.append(
                Hallazgo(
                    "VALOR_CERO",
                    c.entidad,
                    c.factura,
                    c.consecutivo,
                    c.valor,
                    f"Valor del concepto: {_pesos(c.valor)}.",
                    donde,
                )
            )
        for codigo, palabra, porque in _CAUSALES_QUE_NO_CONCUERDAN:
            if c.codigo == codigo and palabra.search(c.observacion):
                cuenta["causal_no_concuerda"] += 1
                hallazgos.append(
                    Hallazgo(
                        "CAUSAL_NO_CONCUERDA",
                        c.entidad,
                        c.factura,
                        c.consecutivo,
                        c.valor,
                        porque + f" Observación: «{c.observacion[:_LARGO_EVIDENCIA]}».",
                        donde,
                    )
                )
    for oid, veces in vistos.items():
        if veces > 1:
            repetidos = [c for c in conceptos if c.oid == oid]
            cuenta["oid_repetido"] += veces - 1
            c = repetidos[0]
            hallazgos.append(
                Hallazgo(
                    "OID_REPETIDO",
                    c.entidad,
                    c.factura,
                    c.consecutivo,
                    c.valor,
                    f"El concepto {oid} sale {veces} veces.",
                    "hoja " + c.hoja + ", filas " + ", ".join(str(x.fila) for x in repetidos),
                )
            )
    for (fac, cons), suyos in por_glosa.items():
        facturado = max((c.valor_factura for c in suyos), default=0.0)
        objetado = sum(c.valor for c in suyos)
        if facturado <= 0:
            continue
        donde = f"hoja {suyos[0].hoja}, filas {min(c.fila for c in suyos)} a {max(c.fila for c in suyos)}"
        if objetado > facturado + _UN_PESO:
            cuenta["objetado_mayor"] += 1
            hallazgos.append(
                Hallazgo(
                    "OBJETADO_MAYOR",
                    suyos[0].entidad,
                    fac,
                    cons,
                    objetado,
                    f"Objetado {_pesos(objetado)} sobre una factura de {_pesos(facturado)}.",
                    donde,
                )
            )
        elif objetado >= facturado - _UN_PESO:
            cuenta["glosa_total"] += 1
            hallazgos.append(
                Hallazgo(
                    "GLOSA_TOTAL",
                    suyos[0].entidad,
                    fac,
                    cons,
                    objetado,
                    f"Objetado {_pesos(objetado)}: toda la factura, en {len(suyos)} concepto(s).",
                    donde,
                )
            )
    return dict(cuenta)


def _filas_incompletas(glosas: list[_Glosa], hallazgos: list[Hallazgo]) -> int:
    n = 0
    for g in glosas:
        falta = [
            nombre
            for nombre, vacio in (
                ("entidad", not g.entidad),
                ("consecutivo", not g.consecutivo),
                ("VENCE", not g.vence),
            )
            if vacio
        ]
        if falta:
            n += 1
            hallazgos.append(
                Hallazgo(
                    "FILA_INCOMPLETA",
                    g.entidad or "SIN ENTIDAD",
                    g.factura,
                    g.consecutivo,
                    g.valor,
                    "Le falta: " + ", ".join(falta) + ".",
                    f"hoja {g.hoja}, fila {g.fila}",
                )
            )
    return n


# ── El análisis completo ───────────────────────────────────────────────────


def analizar_libro(
    contenido: bytes,
    *,
    hoy: Optional[date] = None,
    trabajadas: Optional[Callable[[Iterable[tuple[str, str]]], set[tuple[str, str]]]] = None,
) -> Analisis:
    """Revisa el libro de Cartera. `trabajadas` recibe los pares (factura,
    consecutivo) y devuelve los que el motor ya tiene trabajados: esos no salen
    como vencidos. Sin ella (las pruebas, o sin base), ninguno cuenta como
    trabajado, y así se dice en `avisos`."""
    hoy = hoy or date.today()
    analisis = Analisis(tipo_archivo=TIPO_DESCONOCIDO, hoy=hoy.isoformat())
    try:
        hojas, glosas, conceptos, otras = _leer(contenido)
    except Exception as e:  # noqa: BLE001 — un archivo dañado se dice, no revienta
        analisis.falta.append(
            {
                "dato": "Un libro de Excel que se pueda abrir",
                "porque": f"El archivo no se pudo leer como Excel ({type(e).__name__}). Ábralo en Excel, "
                "guárdelo como .xlsx y súbalo otra vez.",
            }
        )
        return analisis
    analisis.hojas = hojas
    if not glosas and not conceptos:
        analisis.falta.append(
            {
                "dato": "El libro GLOSAS_Y_DEVOLUCIONES de Cartera",
                "porque": "No encontré ninguna hoja con la lista de Cartera (FACTURA, ENTIDAD, VENCE…) ni con "
                "los conceptos de DGH (FacturaCartera.Factura, ListadoConceptos…). Sin una de las dos no hay "
                "qué revisar.",
            }
        )
        return analisis
    analisis.tipo_archivo = TIPO_LIBRO_CARTERA
    if not glosas:
        analisis.falta.append(
            {
                "dato": "La hoja INICIAL (la lista de Cartera)",
                "porque": "Trae la fecha de vencimiento y el valor que reporta la entidad: sin ella no se "
                "pueden revisar los plazos ni cuadrar los valores.",
            }
        )
    if not conceptos:
        analisis.falta.append(
            {
                "dato": "La hoja I (el export de SEGUIMIENTO de DGH)",
                "porque": "Trae los conceptos de cada glosa: sin ella no se pueden cuadrar los valores ni armar "
                "el MASIVO de respuesta.",
            }
        )
    if otras["devoluciones"] or otras["conceptos_de_devolucion"]:
        analisis.avisos.append(
            f"El libro trae {otras['devoluciones']} devolución(es) y {otras['conceptos_de_devolucion']} "
            "concepto(s) de devolución. No son glosas: esta entrada no las revisa, y al importar "
            "no entran a la bandeja ni se les arma respuesta de glosa (PN-45)."
        )

    pares = {(g.factura, g.consecutivo) for g in glosas}
    hechas: set[tuple[str, str]] = set()
    if trabajadas is not None:
        hechas = set(trabajadas(sorted(pares)))
    else:
        analisis.avisos.append(
            "No se consultó la bandeja del motor: ninguna glosa se tomó como ya trabajada."
        )

    # Un concepto lleva la entidad de su glosa en la lista de Cartera: DGH la
    # nombra distinto («DISPENSARIO MEDICO BUCARAMANGA MEBUG» contra «DIRECCION DE
    # SANIDAD EJERCITO - DISPENSARIO…») y el buzón no debe mostrar dos nombres.
    entidad_de = {(g.factura, g.consecutivo): g.entidad for g in glosas if g.entidad}
    for c in conceptos:
        c.entidad = entidad_de.get((c.factura, c.consecutivo), c.entidad)
    analisis.glosas_del_libro = glosas_del_libro(glosas, conceptos)

    hallazgos: list[Hallazgo] = []
    venc = _vencimientos(glosas, hoy, hechas, hallazgos)
    regla_libro = _regla_del_libro(glosas, hallazgos)
    cruce = _cruce(glosas, conceptos, hallazgos) if glosas and conceptos else {}
    por_concepto = _conceptos(conceptos, hallazgos)
    incompletas = _filas_incompletas(glosas, hallazgos)

    # Por entidad: lo que hay, el canal y lo que sigue.
    por_entidad: dict[str, dict[str, Any]] = {}
    for g in glosas:
        e = por_entidad.setdefault(
            g.entidad or "SIN ENTIDAD",
            {
                "entidad": g.entidad or "SIN ENTIDAD",
                "nombres_en_el_libro": set(),
                "facturas": set(),
                "glosas": 0,
                "valor": 0.0,
                "vence_primero": None,
            },
        )
        e["nombres_en_el_libro"].add(g.entidad_original)
        e["facturas"].add(g.factura)
        e["glosas"] += 1
        e["valor"] += g.valor
        f = e.setdefault("por_factura", {}).setdefault(
            g.factura, {"glosas": 0, "valor": 0.0, "vence": None, "etapas": set()}
        )
        f["glosas"] += 1
        f["valor"] += g.valor
        f["etapas"].add(g.etapa)
        if g.vence and (f["vence"] is None or g.vence < f["vence"]):
            f["vence"] = g.vence
        if g.vence and (e["vence_primero"] is None or g.vence < e["vence_primero"]):
            e["vence_primero"] = g.vence
    if not glosas:  # solo conceptos: la entidad sale de DGH
        for c in conceptos:
            e = por_entidad.setdefault(
                c.entidad,
                {
                    "entidad": c.entidad,
                    "nombres_en_el_libro": set(),
                    "facturas": set(),
                    "glosas": 0,
                    "valor": 0.0,
                    "vence_primero": None,
                },
            )
            e["facturas"].add(c.factura)
            e["valor"] += c.valor
            f = e.setdefault("por_factura", {}).setdefault(
                c.factura, {"glosas": 0, "valor": 0.0, "vence": None, "etapas": set()}
            )
            f["valor"] += c.valor
    cuenta_hallazgos = Counter((h.entidad, h.regla) for h in hallazgos)
    conceptos_por_factura: dict[str, Counter[str]] = defaultdict(Counter)
    # El pagador de cada factura en DGH: su NIT y su nombre (uno por factura).
    pagador_de: dict[str, tuple[str, str]] = {}
    for c in conceptos:
        conceptos_por_factura[c.factura][c.codigo or "?"] += 1
        if c.nit and c.factura not in pagador_de:
            pagador_de[c.factura] = (c.nit, c.tercero)
    entidades: list[dict[str, Any]] = []
    for nombre, e in sorted(por_entidad.items(), key=lambda x: -x[1]["valor"]):
        pagadores = [pagador_de[f] for f in sorted(e["facturas"]) if f in pagador_de]
        canal = (
            _canal(
                nombre,
                [nit for nit, _ in pagadores],
                [*sorted(e["nombres_en_el_libro"]), *(t for _, t in pagadores if t)],
            )
            if nombre != "SIN ENTIDAD"
            else {"modo": "SIN_DEFINIR", "por_confirmar": False, "candidatas": []}
        )
        if canal.get("por_confirmar"):
            nits_suyos = sorted({nit for nit, _ in pagadores})
            hallazgos.append(
                Hallazgo(
                    "FICHA_AMBIGUA",
                    nombre,
                    detalle=canal.get("motivo") or "",
                    evidencia="ficha de entidades (tools/suite_cartera_hus/config/entidades.json)"
                    + (
                        f"; NIT del pagador en DGH: {', '.join(nits_suyos)}"
                        if nits_suyos
                        else "; el libro no trae el NIT del pagador de esta entidad"
                    ),
                )
            )
        elif nombre != "SIN ENTIDAD" and (canal.get("modo") or "SIN_DEFINIR") == "SIN_DEFINIR":
            hallazgos.append(
                Hallazgo(
                    "SIN_CANAL",
                    nombre,
                    detalle="La ficha de entidades no dice el medio de respuesta de glosas"
                    + (
                        f" (ficha «{canal.get('ficha')}»)."
                        if canal.get("ficha")
                        else " (no está en la ficha)."
                    ),
                    evidencia="ficha de entidades (tools/suite_cartera_hus/config/entidades.json)",
                )
            )
        entidades.append(
            {
                "entidad": nombre,
                "nombres_en_el_libro": sorted(e["nombres_en_el_libro"]),
                "facturas": len(e["facturas"]),
                "glosas": e["glosas"],
                "valor": round(e["valor"], 2),
                "vence_primero": e["vence_primero"].isoformat() if e["vence_primero"] else None,
                "vencidas": cuenta_hallazgos[(nombre, "VENCIDA")],
                "vencen_hoy": cuenta_hallazgos[(nombre, "VENCE_HOY")],
                "por_vencer": cuenta_hallazgos[(nombre, "POR_VENCER")],
                "canal": {
                    k: canal.get(k)
                    for k in (
                        "modo",
                        "medio",
                        "correo",
                        "portal_rpa",
                        "ficha",
                        "bot",
                        "bot_nombre",
                        "por_confirmar",
                        "candidatas",
                        "motivo",
                        "hallada_por",
                        # Lo que Cartera ya confirmó de esa ficha (OT-13).
                        "nota",
                    )
                },
                "pasos": _pasos(nombre, canal, e["glosas"]),
                # Las facturas, una por una, de la entidad que tiene robot en su portal
                # (06-11-2026, entrega 2): la pantalla le pone a cada una su estado.
                "detalle_facturas": _detalle_facturas(e, conceptos_por_factura)
                if canal.get("bot")
                else [],
            }
        )

    analisis.hallazgos = hallazgos
    analisis.entidades = entidades
    por_regla = Counter(h.regla for h in hallazgos)
    # Qué reglas corrieron de verdad: una regla sin datos para mirar no prueba
    # nada, y el buzón no puede dar por verificado lo que no se revisó.
    hay = {
        "lista": bool(glosas),
        "conceptos": bool(conceptos),
        "cruce": bool(glosas and conceptos),
        "regla_libro": bool(regla_libro),
        "entidades": bool(entidades),
    }
    de_que = {
        "VENCIDA": "lista",
        "VENCE_HOY": "lista",
        "POR_VENCER": "lista",
        "FILA_INCOMPLETA": "lista",
        "VENCE_FUERA_DE_REGLA": "regla_libro",
        "SIN_CONCEPTOS_DGH": "cruce",
        "VALOR_NO_CUADRA": "cruce",
        "CONCEPTOS_SIN_LISTA": "cruce",
        "SIN_CANAL": "entidades",
        "FICHA_AMBIGUA": "entidades",
    }
    analisis.reglas_aplicadas = [
        {
            "id": r.id,
            "titulo": r.titulo,
            "categoria": r.categoria,
            "gravedad": r.gravedad,
            "corrio": hay[de_que.get(r.id, "conceptos")],
            "hallazgos": por_regla.get(r.id, 0),
        }
        for r in REGLAS.values()
    ]
    analisis.resumen = {
        "facturas": len({g.factura for g in glosas} | {c.factura for c in conceptos}),
        "glosas_en_la_lista": len(glosas),
        "conceptos_de_dgh": len(conceptos),
        "valor_en_la_lista": round(sum(g.valor for g in glosas), 2),
        "valor_en_dgh": round(sum(c.valor for c in conceptos), 2),
        "entidades": len(entidades),
        "vencimientos": venc,
        "regla_de_vencimiento_del_libro": regla_libro,
        "cruce": cruce,
        "conceptos": por_concepto,
        "filas_incompletas": incompletas,
        "hallazgos": len(hallazgos),
        "umbral_critico_dias": umbral_critico(),
    }
    return analisis
