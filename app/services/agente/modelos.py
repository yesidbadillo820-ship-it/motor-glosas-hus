"""Los contratos del agente (secciones 10.4 y 13 del prompt maestro, 17-12-2026).

Son lo que el agente le devuelve al auditor y a los demás módulos. En la Fase 0 se usa
`Falta` para decir qué impide preparar la respuesta (el índice de soportes, la factura
sin soportes); `Argumento` y `ResultadoAgente` son el contrato de las fases siguientes y
quedan aquí desde ya para que nadie los cambie sin capa de compatibilidad.

Sin datos de pacientes: ids, conteos, tipos de soporte y frases para Cartera.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class Falta(BaseModel):
    """Lo que hace falta para responder, dicho para Cartera."""

    tipo: Literal["soporte", "dato", "autorizacion", "contrato", "norma", "aclaracion"]
    descripcion: str
    bloquea: bool
    donde_conseguirlo: str


class Argumento(BaseModel):
    """Un argumento de la defensa, con su evidencia y lo que diría la EPS (Fase 2)."""

    tesis: str
    eje: Literal["tecnico", "juridico", "contractual", "administrativo", "clinico", "facturacion"]
    fuerza: Literal["alta", "media", "baja"]
    evidencia_ids: list[int] = Field(default_factory=list)
    riesgo: Literal["bajo", "medio", "alto"]
    contraargumento_eps: str
    respuesta_al_contraargumento: str


class ResultadoAgente(BaseModel):
    """La respuesta estable del agente (sección 13)."""

    trabajo_id: Optional[int] = None
    glosa_id: int
    estado: str
    procedencia: Optional[str] = None
    veredicto: Optional[str] = None
    confianza: Optional[float] = None
    riesgo: str = ""
    resumen: str = ""
    argumentos: list[Argumento] = Field(default_factory=list)
    faltantes: list[Falta] = Field(default_factory=list)
    soportes: dict = Field(default_factory=dict)
    verificacion: dict = Field(default_factory=dict)
    borrador_listo: bool = False
    puede_radicar: bool = False
    siguiente_paso: str = ""
    pasos: list[dict] = Field(default_factory=list)
    mensaje: str = ""
