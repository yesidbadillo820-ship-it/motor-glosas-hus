"""Los contratos del agente (secciones 10.4 y 13 del prompt maestro, 17-12-2026).

Son lo que el agente le devuelve al auditor y a los demás módulos. En la Fase 0 se usa
`Falta` para decir qué impide preparar la respuesta (el índice de soportes, la factura
sin soportes); `Argumento` y `ResultadoAgente` son el contrato de las fases siguientes y
quedan aquí desde ya para que nadie los cambie sin capa de compatibilidad.

Sin datos de pacientes: ids, conteos, tipos de soporte y frases para Cartera.
"""

from __future__ import annotations

from datetime import date, datetime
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
    #: Fase 1 (criterio de salida: «devuelve resumen, faltantes, evidencia y borrador
    #: verificado»): las pruebas del trabajo, sin datos del paciente.
    evidencia: list[dict] = Field(default_factory=list)
    #: Fase 2: el examen de la glosa, punto por punto (sección 9).
    criterios: list[dict] = Field(default_factory=list)
    #: Fase 3: lo que falta, numerado y como pregunta, para contestarlo en
    #: `POST /agente/trabajos/{id}/responder-faltantes`.
    cuestionario: list[dict] = Field(default_factory=list)


# ─── Fase 1: lo que leen las herramientas, el plan y la evidencia ────────────────


class ConceptoLeido(BaseModel):
    """Un concepto (renglón) de la glosa, sin la observación de la entidad."""

    codigo_glosa: Optional[str] = None
    cups: Optional[str] = None
    servicio: Optional[str] = None
    valor_objetado: float = 0.0
    tiene_observacion: bool = False


class GlosaLeida(BaseModel):
    """Lo que el agente necesita de la glosa (herramienta `leer_glosa`). Sin el nombre del
    paciente ni el escrito: del escrito solo dice si es real y cuánto mide."""

    glosa_id: int
    factura: Optional[str] = None
    entidad: Optional[str] = None
    codigo_glosa: Optional[str] = None
    causales: list[str] = Field(default_factory=list)
    familia: str = ""
    estado: Optional[str] = None
    workflow_state: Optional[str] = None
    etapa: Optional[str] = None
    fecha_recepcion: Optional[datetime] = None
    fecha_radicacion_factura: Optional[datetime] = None
    valor_objetado: float = 0.0
    valor_aceptado: float = 0.0
    codigo_respuesta: Optional[str] = None
    tiene_texto_de_la_glosa: bool = False
    largo_texto_de_la_glosa: int = 0
    tiene_escrito_real: bool = False
    largo_escrito: int = 0


class FacturaLeida(BaseModel):
    """Los servicios glosados de la factura (herramienta `leer_factura`), de los conceptos
    que el motor ya tiene. Lo que el motor no tiene se dice en `sin_dato`."""

    factura: Optional[str] = None
    conceptos: list[ConceptoLeido] = Field(default_factory=list)
    total_objetado_conceptos: float = 0.0
    valor_factura: Optional[float] = None
    tercero_nit: Optional[str] = None
    sin_dato: list[str] = Field(default_factory=list)


class MotivoEps(BaseModel):
    """Lo que alega la entidad, leído con reglas y sin IA (`analizador_motivo_eps`)."""

    motivo_principal: str = ""
    #: Tal como lo escribe la entidad («$45.000»): el analizador no lo convierte.
    valor_reconocido: Optional[str] = None
    descuento_aplicado: str = ""
    soportes_faltantes: list[str] = Field(default_factory=list)
    cups_alternativo: str = ""
    exige_devolucion: bool = False
    normas_citadas_eps: list[str] = Field(default_factory=list)


class PasoPlan(BaseModel):
    """Una herramienta que el plan va a correr, y por qué."""

    herramienta: str
    motivo: str


class Plan(BaseModel):
    """El plan del trabajo (`planificador.armar_plan`): determinista, sin IA."""

    familia: str = ""
    causales: list[str] = Field(default_factory=list)
    soportes_que_pide: list[str] = Field(default_factory=list)
    soportes_presentes: list[str] = Field(default_factory=list)
    pasos: list[PasoPlan] = Field(default_factory=list)
    faltantes: list[Falta] = Field(default_factory=list)
    datos_suficientes: bool = True


TipoEvidencia = Literal[
    "soporte", "norma", "contrato", "tarifa", "precedente", "calculo", "hecho_glosa"
]


class Evidencia(BaseModel):
    """Una prueba con su fuente (sección 5.4). `cita_textual` va sin datos del paciente y
    con 500 letras como mucho; el documento va por su tipo, nunca por el nombre del
    archivo."""

    tipo: TipoEvidencia
    fuente: str = Field(min_length=1, max_length=200)
    referencia: Optional[str] = Field(default=None, max_length=200)
    pagina: Optional[int] = None
    articulo: Optional[str] = Field(default=None, max_length=100)
    cita_textual: Optional[str] = Field(default=None, max_length=500)
    afirmacion_que_sustenta: str = Field(default="", max_length=500)
    vigente_hasta: Optional[date] = None
    verificada: bool = False


# ─── Fase 2: la procedencia de la glosa ──────────────────────────────────────────

#: Los desenlaces de la sección 9 del prompt maestro.
EstadoProcedencia = Literal[
    "GLOSA_IMPROCEDENTE",
    "GLOSA_PROCEDENTE_TOTAL",
    "GLOSA_PROCEDENTE_PARCIAL",
    "FALTAN_SOPORTES",
    "REQUIERE_REVISION_HUMANA",
    "DATOS_INSUFICIENTES",
]


class CriterioProcedencia(BaseModel):
    """Un punto del examen de la glosa (sección 9): qué se miró y para quién juega."""

    criterio: Literal[
        "identificacion",
        "oportunidad",
        "contractual",
        "soporte_documental",
        "pertinencia_clinica",
        "tarifa",
        "precedentes",
    ]
    resultado: Literal["a_favor_hus", "a_favor_eps", "revisar", "sin_dato", "no_aplica"]
    detalle: str
    evidencia_ids: list[int] = Field(default_factory=list)


class Procedencia(BaseModel):
    """El veredicto de procedencia, con su porqué (`procedencia.evaluar`). Lo dice el
    agente; no decide nada: aceptar o no es de una persona (MG-25)."""

    estado: EstadoProcedencia
    motivo: str
    criterios: list[CriterioProcedencia] = Field(default_factory=list)
