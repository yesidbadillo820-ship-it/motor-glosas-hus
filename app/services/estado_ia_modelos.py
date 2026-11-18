"""Qué inteligencia artificial está escribiendo hoy, para la pantalla.

19-10-2026. La pantalla necesita saber si la redacción automática está lista,
sin que el gestor tenga que entender de proveedores ni de modelos (decisión del
06-10-2026: qué proveedor está activo es cosa del administrador). Por eso hay
dos niveles en la misma respuesta:

  · `estado` y `mensaje`: para todos. El mensaje nunca nombra al proveedor ni
    al modelo.
  · `detalle`: solo para el administrador (rol SUPER_ADMIN, el mismo que ya ve
    el chip del proveedor en la barra de arriba). Trae la cadena de modelos de
    Groq, lo que se descartó y por qué, y en qué quedó la comprobación en vivo.

Nada de esto llama a una IA: se arma con la configuración y con lo que ya sabe
`app/services/modelos_groq.py`. Claude y Gemini se muestran con lo que dice la
configuración, sin pedirles nada (G-24: no se gasta en IA de pago).
"""

from __future__ import annotations

import re

from typing import Any, Literal, Optional

from pydantic import BaseModel

from app.models.db import ROL_SUPER_ADMIN
from app.services import modelos_groq

EstadoIA = Literal["LISTA", "CON_PROBLEMAS", "SIN_IA"]
Verificacion = Literal["EN_VIVO", "SIN_VERIFICAR", "FALLO"]

# Lo que lee el gestor. Sin nombres de proveedor ni de modelo, de usted.
MENSAJES: dict[str, str] = {
    "LISTA": (
        "La redacción automática está lista. El motor escoge solo la mejor opción "
        "disponible; usted no tiene que hacer nada."
    ),
    "CON_PROBLEMAS": (
        "La redacción automática tiene problemas en este momento. Si un análisis no "
        "sale, vuelva a intentarlo en unos minutos o avise a administración."
    ),
    "SIN_IA": (
        "La redacción automática no está configurada en este equipo. Avise a administración."
    ),
}


class ModeloCorto(BaseModel):
    id: str
    nombre: str


class ModeloEnCadena(BaseModel):
    id: str
    nombre: str
    rol: Literal["principal", "respaldo"]
    disponible: Optional[bool] = None
    motivo: Optional[str] = None


class ModeloDescartado(BaseModel):
    id: str
    motivo: str


class ProveedorDePago(BaseModel):
    nombre: str
    estado: str


class DetalleIAModelos(BaseModel):
    proveedor: Literal["Groq"] = "Groq"
    escribe_hoy: Optional[ModeloCorto] = None
    cadena: list[ModeloEnCadena]
    descartados: list[ModeloDescartado]
    verificacion: Verificacion
    verificado_en: Optional[str] = None
    aviso: Optional[str] = None
    de_pago: list[ProveedorDePago]
    # 17-11-2026: ¿el administrador puede pedir «IA de pago» para un análisis?
    # Sí cuando hay clave de Anthropic. La pantalla apaga la opción si no.
    pago_disponible: bool = False


class EstadoIAModelos(BaseModel):
    automatico: bool = True
    estado: EstadoIA
    mensaje: str
    es_admin: bool
    detalle: Optional[DetalleIAModelos] = None


def es_admin(rol: Optional[str]) -> bool:
    """El mismo criterio de la pantalla para el chip del proveedor."""
    return (rol or "").strip().upper() == ROL_SUPER_ADMIN


def _configurados(cfg: Any) -> list[str]:
    return [
        getattr(cfg, "groq_model", "") or "",
        getattr(cfg, "groq_model_fallback_1", "") or "",
        getattr(cfg, "groq_model_fallback_2", "") or "",
        getattr(cfg, "groq_model_fallback_3", "") or "",
    ]


def _primario(cfg: Any) -> str:
    """El proveedor que escribe primero, normalizado como en GlosaService."""
    primario = (getattr(cfg, "primary_ai", "") or "groq").strip().lower()
    return "groq" if primario == "openrouter" else primario


def _de_pago(cfg: Any) -> list[ProveedorDePago]:
    """Claude y Gemini, según la configuración. No se les pregunta nada."""
    primario = _primario(cfg)
    if not getattr(cfg, "anthropic_api_key", ""):
        claude = "Apagado: sin clave. No se paga IA (decisión del 30-09)."
    elif primario == "anthropic":
        claude = "Encendido: tiene clave y es el que escribe primero. Cada análisis cuesta."
    else:
        # También escribe PRIMERO los casos complejos (R-CEREBRO #5: $10
        # millones o más, varios códigos, tutela…), no solo de respaldo. Lo
        # decidió Yesid el 19-10: «P-76 - se van pero si no pasan a grok» (MP-05).
        # Y sigue entrando de respaldo en cualquier caso si Groq no responde
        # (`_agregar_fallbacks`): el texto no puede esconder ese gasto.
        claude = (
            "Con clave: escribe primero los casos complejos ($10 millones o más, varios "
            "códigos, tutela…); si no contesta, pasan a Groq. Además entra de respaldo si "
            "Groq no responde, en cualquier caso. Eso cuesta: es la excepción al «no se "
            "paga IA» del 30-09 que dejó Yesid el 19-10."
        )
    if not getattr(cfg, "gemini_api_key", ""):
        gemini = "Apagado: sin clave."
    elif primario == "gemini":
        gemini = "Encendido: tiene clave y es el que escribe primero; también lee PDF escaneados."
    else:
        gemini = "Con clave: lee los PDF escaneados y entra de último respaldo si los demás fallan."
    return [
        ProveedorDePago(nombre="Claude (Anthropic)", estado=claude),
        ProveedorDePago(nombre="Gemini (Google)", estado=gemini),
    ]


_FALLA_QUE_NO_DEJA_ESCRIBIR = re.compile(
    r"401|403|authentication|permission|invalid[ _-]?api[ _-]?key|"
    r"connect|connection|timeout|timed out|name resolution|getaddrinfo",
    re.IGNORECASE,
)


def _falla_que_no_deja_escribir(error: str) -> bool:
    """La consulta en vivo falló por la clave o por la red: tampoco va a escribir."""
    return bool(_FALLA_QUE_NO_DEJA_ESCRIBIR.search(error or ""))


def armar_estado(rol: Optional[str], cfg: Any = None) -> EstadoIAModelos:
    """La respuesta de GET /sistema/ia-modelos."""
    if cfg is None:
        from app.core.config import get_settings

        cfg = get_settings()

    vivo = modelos_groq.estado()
    activos: Optional[dict[str, bool]] = (
        vivo["activos"] if vivo["verificacion"] == "EN_VIVO" else None
    )
    res = modelos_groq.resolver(_configurados(cfg))
    hay_clave = bool(getattr(cfg, "groq_api_key", ""))

    if not hay_clave:
        estado: str = "SIN_IA"
    elif activos is not None and not any(activos.get(m) for m in res.cadena):
        estado = "CON_PROBLEMAS"
    elif vivo["verificacion"] == "FALLO" and _falla_que_no_deja_escribir(vivo.get("error") or ""):
        # 19-10-2026 (revisión en contra): una clave rechazada o sin conexión
        # con Groq quiere decir que ningún análisis va a salir; antes decía
        # «lista». Groq es el único que escribe mientras Anthropic esté cortado.
        estado = "CON_PROBLEMAS"
    else:
        estado = "LISTA"

    admin = es_admin(rol)
    respuesta = EstadoIAModelos(estado=estado, mensaje=MENSAJES[estado], es_admin=admin)
    if not admin:
        return respuesta

    cadena: list[ModeloEnCadena] = []
    for i, modelo in enumerate(res.cadena):
        disp = modelos_groq.disponible(modelo, activos)
        motivo: Optional[str] = None
        if disp is False:
            motivo = "Groq no lo tiene activo en la lista en vivo."
        elif modelo in res.agregados:
            motivo = "Lo puso el motor en lugar de lo descartado de la configuración."
        cadena.append(
            ModeloEnCadena(
                id=modelo,
                nombre=modelos_groq.nombre_de(modelo),
                rol="principal" if i == 0 else "respaldo",
                disponible=disp,
                motivo=motivo,
            )
        )

    avisos: list[str] = []
    primario = _primario(cfg)
    escribe: Optional[ModeloCorto] = None
    if hay_clave:
        primero = next((m for m in cadena if m.disponible is not False), None)
        if primario in ("anthropic", "gemini") and (getattr(cfg, f"{primario}_api_key", "") or ""):
            avisos.append(
                f"PRIMARY_AI={primario}: hoy escribe primero "
                f"{'Claude' if primario == 'anthropic' else 'Gemini'}; Groq queda de respaldo."
            )
        elif primero is not None:
            escribe = ModeloCorto(id=primero.id, nombre=primero.nombre)
    else:
        avisos.append("No hay GROQ_API_KEY en el .env del servidor.")

    if vivo["verificacion"] == "FALLO":
        avisos.append(
            f"No se pudo consultar la lista en vivo de Groq ({vivo['error']}); "
            "se usa la lista del código."
        )
    elif vivo["verificacion"] == "SIN_VERIFICAR" and hay_clave:
        avisos.append("Todavía no se ha consultado la lista en vivo de Groq; se usa la del código.")
    retirados = [m for m, _ in res.descartados if m in modelos_groq.RETIRADOS]
    inactivos = [m for m, _ in res.descartados if m not in modelos_groq.RETIRADOS]
    if retirados:
        avisos.append(
            f"El .env del servidor pide modelos que Groq retiró ({', '.join(retirados)}); "
            "se pueden borrar esos renglones."
        )
    if inactivos:
        avisos.append(
            f"Groq ya no tiene activo(s): {', '.join(inactivos)}. Conviene revisar el "
            "catálogo (app/services/modelos_groq.py)."
        )
    if estado == "CON_PROBLEMAS":
        avisos.append("Groq dice que ningún modelo de la cadena está activo.")

    respuesta.detalle = DetalleIAModelos(
        escribe_hoy=escribe,
        cadena=cadena,
        descartados=[ModeloDescartado(id=m, motivo=mot) for m, mot in res.descartados],
        verificacion=vivo["verificacion"],
        verificado_en=vivo["verificado_en"],
        aviso=" ".join(avisos) or None,
        de_pago=_de_pago(cfg),
        pago_disponible=bool(getattr(cfg, "anthropic_api_key", "")),
    )
    return respuesta
