"""El registro de herramientas del agente, y las de lectura (17-12-2026, Fase 1 del
agente; sección 7 del prompt maestro).

Cada herramienta dice qué hace, qué efecto tiene y cuánto puede tardar:

- `lectura`: no cambia nada. Se puede reintentar.
- `borrador`: deja cosas en la sesión sin guardarlas (el re-análisis en modo borrador).
  No se reintenta: la IA cuesta.
- `escritura`: guarda. Hay una sola, `guardar_borrador`, y el ejecutor solo la corre si el
  orquestador lo permite.

El agente solo corre lo que está aquí (`ejecutor.py`). Lo que el agente no puede hacer
nunca (sección 7.7: enviar correos, radicar sin aprobación, dejar la glosa RESPONDIDA,
cerrar o reasignar glosas, escribir en los servidores, leer claves) no tiene herramienta:
`registrar` se niega a registrar esos nombres.

Las herramientas de lectura leen de los servicios del motor; no consultan tablas por su
cuenta cuando ya hay un servicio. Lo que devuelven puede traer textos de la glosa; lo que
se GUARDA de cada paso es su resumen (`resumir`), con códigos y conteos, sin textos.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from typing import Any, Callable, Literal, Optional

from app.services.agente.modelos import ConceptoLeido, FacturaLeida, GlosaLeida, MotivoEps

Efecto = Literal["lectura", "borrador", "escritura"]

#: Nombres que nunca se registran (sección 7.7 del prompt maestro).
PROHIBIDAS = frozenset(
    {
        "enviar_correo",
        "enviar_mensaje",
        "radicar",
        "radicar_sin_aprobacion",
        "marcar_respondida",
        "marcar_enviada",
        "cambiar_estado",
        "cerrar_glosa",
        "borrar_glosa",
        "reasignar_glosa",
        "escribir_en_servidor",
        "leer_claves",
    }
)


def _sin_resumen(_resultado: Any) -> dict:
    return {}


def _argumentos_sin_texto(argumentos: dict) -> dict:
    """Los argumentos que se pueden guardar: números, sí/no y textos cortos."""
    salida = {}
    for clave, valor in (argumentos or {}).items():
        if isinstance(valor, (int, float, bool)) or valor is None:
            salida[clave] = valor
        elif isinstance(valor, str) and len(valor) <= 40:
            salida[clave] = valor
        else:
            salida[clave] = f"<{type(valor).__name__}>"
    return salida


@dataclass(frozen=True)
class Herramienta:
    nombre: str
    descripcion: str
    funcion: Callable[..., Any]
    efecto: Efecto = "lectura"
    #: Segundos; solo vale para las herramientas asíncronas (las de la base corren en el
    #: hilo de la sesión, que no se puede cortar a la mitad).
    tiempo_max_s: Optional[float] = None
    #: Cuántas veces más se intenta si falla. Solo las de lectura.
    reintentos: int = 0
    resumir: Callable[[Any], dict] = field(default=_sin_resumen)
    resumir_argumentos: Callable[[dict], dict] = field(default=_argumentos_sin_texto)

    @property
    def asincrona(self) -> bool:
        return inspect.iscoroutinefunction(self.funcion)


REGISTRO: dict[str, Herramienta] = {}


def _quien(funcion: Callable[..., Any]) -> tuple[str, str]:
    """El módulo y el nombre de la función: volver a cargar un módulo vuelve a registrar
    la misma herramienta, y eso no es pisarla."""
    return (getattr(funcion, "__module__", ""), getattr(funcion, "__qualname__", ""))


def registrar(herramienta: Herramienta) -> Herramienta:
    """Agrega la herramienta al registro. Un nombre prohibido no se registra nunca; el
    mismo nombre con otra función tampoco (no se pisa una herramienta en silencio)."""
    if herramienta.nombre in PROHIBIDAS:
        raise ValueError(f"«{herramienta.nombre}» no puede ser una herramienta del agente.")
    anterior = REGISTRO.get(herramienta.nombre)
    if anterior is not None and _quien(anterior.funcion) != _quien(herramienta.funcion):
        raise ValueError(f"La herramienta «{herramienta.nombre}» ya está registrada.")
    REGISTRO[herramienta.nombre] = herramienta
    return herramienta


@dataclass
class Contexto:
    """Con qué trabaja cada herramienta: la sesión, la glosa ya cargada y verificada por
    el orquestador, quién pidió el trabajo y el trabajo. `memoria` evita leer dos veces lo
    mismo en un trabajo (los conceptos, por ejemplo)."""

    db: Any
    glosa: Any
    usuario: Any
    trabajo_id: Optional[int] = None
    memoria: dict = field(default_factory=dict)


# ─── Lectura de la glosa y de la factura ─────────────────────────────────────────


def _numero(valor: Any) -> float:
    try:
        return float(valor or 0)
    except (TypeError, ValueError):
        return 0.0


def _conceptos(ctx: Contexto) -> list:
    """Los conceptos de la glosa, una sola consulta por trabajo."""
    if "conceptos" not in ctx.memoria:
        from app.models.db import ConceptoGlosaRecord

        ctx.memoria["conceptos"] = (
            ctx.db.query(ConceptoGlosaRecord)
            .filter(ConceptoGlosaRecord.glosa_id == ctx.glosa.id)
            .order_by(ConceptoGlosaRecord.id)
            .all()
        )
    return ctx.memoria["conceptos"]


def _codigo(valor: Optional[str]) -> str:
    return (valor or "").strip().upper()


def leer_glosa(ctx: Contexto) -> GlosaLeida:
    """La glosa, sin el paciente ni el escrito: códigos, familia, estado, fechas y plata."""
    from app.services import catalogo_glosas
    from app.services.detector_requiere_soportes import sin_dictamen_real

    g = ctx.glosa
    conceptos = _conceptos(ctx)
    causales = list(
        dict.fromkeys(
            c for c in [_codigo(g.codigo_glosa)] + [_codigo(x.codigo_glosa) for x in conceptos] if c
        )
    )
    texto = (g.texto_glosa_original or "").strip()
    observaciones = [(x.observacion_eps or "").strip() for x in conceptos]
    largo_texto = len(texto) + sum(len(o) for o in observaciones)
    escrito = (g.dictamen or "").strip()
    return GlosaLeida(
        glosa_id=g.id,
        factura=g.factura,
        entidad=g.eps,
        codigo_glosa=_codigo(g.codigo_glosa) or None,
        causales=causales,
        familia=catalogo_glosas.pertenece_a_tipo(causales[0]) if causales else "",
        estado=g.estado,
        workflow_state=g.workflow_state,
        etapa=g.etapa,
        fecha_recepcion=g.fecha_recepcion,
        fecha_radicacion_factura=g.fecha_radicacion_factura,
        valor_objetado=_numero(g.valor_objetado),
        valor_aceptado=_numero(g.valor_aceptado),
        codigo_respuesta=g.codigo_respuesta,
        tiene_texto_de_la_glosa=largo_texto > 0,
        largo_texto_de_la_glosa=largo_texto,
        tiene_escrito_real=not sin_dictamen_real(escrito),
        largo_escrito=len(escrito),
    )


def _resumen_glosa(g: GlosaLeida) -> dict:
    return {
        "causales": g.causales[:20],
        "familia": g.familia,
        "estado": g.estado,
        "workflow": g.workflow_state,
        "valor_objetado": g.valor_objetado,
        "tiene_texto": g.tiene_texto_de_la_glosa,
        "tiene_escrito_real": g.tiene_escrito_real,
    }


def leer_factura(ctx: Contexto) -> FacturaLeida:
    """Los servicios glosados de la factura, de los conceptos que ya tiene el motor. Lo que
    el motor no tiene aquí (las fechas de atención, las cantidades, el régimen) se dice en
    `sin_dato`; no se inventa."""
    g = ctx.glosa
    conceptos = [
        ConceptoLeido(
            codigo_glosa=_codigo(c.codigo_glosa) or None,
            cups=(c.cups_codigo or "").strip() or None,
            servicio=(c.cups_descripcion or "").strip()[:120] or None,
            valor_objetado=_numero(c.valor_objetado),
            tiene_observacion=bool((c.observacion_eps or "").strip()),
        )
        for c in _conceptos(ctx)
    ]
    sin_dato = ["las fechas de atención", "las cantidades", "el régimen"]
    if not conceptos:
        sin_dato.insert(0, "los servicios glosados (la glosa no tiene conceptos)")
    valor_factura = _numero(g.valor_factura) or None
    if valor_factura is None:
        sin_dato.append("el valor de la factura")
    return FacturaLeida(
        factura=g.factura,
        conceptos=conceptos,
        total_objetado_conceptos=round(sum(c.valor_objetado for c in conceptos), 2),
        valor_factura=valor_factura,
        tercero_nit=(g.tercero_nit or "").strip() or None,
        sin_dato=sin_dato,
    )


def _resumen_factura(f: FacturaLeida) -> dict:
    return {
        "conceptos": len(f.conceptos),
        "total_objetado": f.total_objetado_conceptos,
        "sin_dato": len(f.sin_dato),
    }


def analizar_motivo_eps(ctx: Contexto) -> MotivoEps:
    """Lo que alega la entidad, con las reglas de `analizador_motivo_eps` (sin IA): sobre el
    texto de la glosa y las observaciones de sus conceptos."""
    from app.services.analizador_motivo_eps import extraer_puntos_eps

    partes = [(ctx.glosa.texto_glosa_original or "").strip()] + [
        (c.observacion_eps or "").strip() for c in _conceptos(ctx)
    ]
    puntos = extraer_puntos_eps("\n".join(p for p in partes if p)) or {}
    return MotivoEps(
        motivo_principal=str(puntos.get("motivo_principal") or "")[:1000],
        valor_reconocido=str(puntos.get("valor_reconocido") or "") or None,
        descuento_aplicado=str(puntos.get("descuento_aplicado") or ""),
        soportes_faltantes=[str(s) for s in (puntos.get("soportes_faltantes") or [])][:20],
        cups_alternativo=str(puntos.get("cups_alternativo") or ""),
        exige_devolucion=bool(puntos.get("exige_devolucion")),
        normas_citadas_eps=[str(n) for n in (puntos.get("normas_citadas_eps") or [])][:20],
    )


def _resumen_motivo(m: MotivoEps) -> dict:
    return {
        "tiene_motivo": bool(m.motivo_principal),
        "valor_reconocido": bool(m.valor_reconocido),
        "soportes_faltantes": len(m.soportes_faltantes),
        "normas_citadas": len(m.normas_citadas_eps),
        "exige_devolucion": m.exige_devolucion,
    }


# ─── La redacción y la verificación del borrador ─────────────────────────────────

#: Lo más que puede tardar el re-análisis completo del motor (lee los soportes del
#: servidor, que pueden tardar minutos, y llama a la IA). Si se pasa, se corta: el
#: borrador a medias no se guarda.
TIEMPO_MAX_REDACTAR_S = 900.0


async def redactar_dictamen(ctx: Contexto, plan: str = "") -> dict:
    """El análisis completo del motor en modo borrador (`_reanalizar_impl`): deja el
    escrito en la fila de la sesión, sin guardarlo ni dejar la glosa RESPONDIDA.

    Fase 7: con el tono configurado (`config.tono()`) y con `plan`, lo que el agente ya
    comprobó (`argumentos.para_el_redactor`), que va al pedido a la IA."""
    from app.api.routers.glosas import ReanalizarRequest, _reanalizar_impl
    from app.services.agente import config

    peticion = ReanalizarRequest(tono=config.tono(), modo_respuesta=config.MODO_RESPUESTA)
    resultado = await _reanalizar_impl(
        ctx.glosa.id,
        peticion,
        ctx.db,
        ctx.usuario,
        modo_borrador=True,
        plan_del_agente=(plan or "").strip() or None,
    )
    return resultado if isinstance(resultado, dict) else {}


def _resumen_redaccion(r: dict) -> dict:
    return {
        "soportes_leidos": r.get("soportes_leidos"),
        "soportes_en_el_indice": r.get("soportes_en_el_indice"),
        "avisos": len(r.get("avisos") or []),
        "modelo": str(r.get("modelo_ia") or "")[:60],
        "tono": str(r.get("tono") or "")[:20],
    }


def _motivos_en_palabras(motivos, paciente) -> list[str]:
    """Los motivos del NO LISTO para la ventana: cortos, sin rutas del servidor y sin el
    nombre del paciente (si un motivo lo nombra, se dice que está en la ficha).

    18-12-2026, primer lote real (Dispensario): la ventana decía «NO LISTO (1 motivo)» y
    no cuál. Solo los usa la revisión en vivo (`verificador.revisar_ahora` con
    `con_motivos`): el texto de un motivo puede citar el escrito, y no se guarda en el
    trabajo (A4 de la Fase 0)."""
    from app.services.agente.privacidad import nombra_al_paciente, sin_rutas

    salida: list[str] = []
    for m in list(motivos or []):
        if len(salida) >= 5:
            break
        texto = sin_rutas(str(m or "")).strip()[:240]
        if not texto:
            continue
        if nombra_al_paciente(texto, paciente):
            texto = "Un motivo nombra al paciente: véalo en la ficha de la glosa."
        salida.append(texto)
    return salida


def validar_dictamen(ctx: Contexto) -> dict:
    """La calificación del borrador que está en la fila: el veredicto del motor (LISTO o
    NO_LISTO, con sus frenos), el sello de la evidencia y la lista de chequeo previa a
    radicar (`validador_dictamen`). No cambia nada."""
    from app.services import validador_dictamen, veredicto_guardado

    g = ctx.glosa
    leido = veredicto_guardado.leer(g) or {}
    sello = _json_o_nada(getattr(g, "veredicto_sello", None))
    try:
        lista = validador_dictamen.evaluar_dictamen(
            g.dictamen or "",
            codigo_glosa=g.codigo_glosa or "",
            codigo_respuesta=g.codigo_respuesta,
            eps=g.eps or "",
        )
    except Exception:  # noqa: BLE001 — la lista de chequeo es un dato más, no un freno
        lista = {}
    soportes = leido.get("soportes_citados")
    citas = []
    if isinstance(soportes, dict):
        citas = [c for c in soportes.get("citas") or [] if isinstance(c, dict)]
    return {
        "veredicto": str(leido.get("estado") or veredicto_guardado.SIN_CALIFICAR),
        "motivos": len(leido.get("motivos") or []),
        "faltan": [str(f)[:200] for f in (leido.get("faltan") or [])][:10],
        "sello": (sello or {}).get("estado") if isinstance(sello, dict) else None,
        "puntaje": lista.get("score"),
        "chequeo": lista.get("veredicto"),
        "citas": [
            {
                "documento": str(c.get("documento") or "")[:120],
                "pagina": c.get("pagina"),
                "hallado": bool(c.get("hallado") and c.get("archivo") and c.get("pagina")),
            }
            for c in citas
        ][:30],
    }


def _json_o_nada(texto: Any) -> Any:
    import json

    if not texto:
        return None
    try:
        return json.loads(texto)
    except (TypeError, ValueError):
        return None


def _resumen_validacion(v: dict) -> dict:
    return {
        "veredicto": v.get("veredicto"),
        "motivos": v.get("motivos"),
        "sello": v.get("sello"),
        "puntaje": v.get("puntaje"),
        "citas": len(v.get("citas") or []),
    }


for _h in (
    Herramienta(
        nombre="leer_glosa",
        descripcion="La glosa: códigos, familia, estado, fechas y plata, sin el paciente.",
        funcion=leer_glosa,
        reintentos=1,
        resumir=_resumen_glosa,
    ),
    Herramienta(
        nombre="leer_factura",
        descripcion="Los servicios glosados de la factura y lo que el motor no tiene.",
        funcion=leer_factura,
        reintentos=1,
        resumir=_resumen_factura,
    ),
    Herramienta(
        nombre="analizar_motivo_eps",
        descripcion="Lo que alega la entidad, leído con reglas y sin IA.",
        funcion=analizar_motivo_eps,
        resumir=_resumen_motivo,
    ),
    Herramienta(
        nombre="redactar_dictamen",
        descripcion="El análisis completo del motor en modo borrador, sin guardar.",
        funcion=redactar_dictamen,
        efecto="borrador",
        tiempo_max_s=TIEMPO_MAX_REDACTAR_S,
        resumir=_resumen_redaccion,
    ),
    Herramienta(
        nombre="validar_dictamen",
        descripcion="La calificación del borrador: veredicto, sello y lista de chequeo.",
        funcion=validar_dictamen,
        resumir=_resumen_validacion,
    ),
):
    registrar(_h)
