"""Respuestas tipadas del Liquidador de tarifas (ficha y grupo quirúrgico).

27-10-2026. Las arma `app/services/ficha_liquidador.py` y
`app/services/liquidador_cirugias.py`; el router solo las devuelve.
Los estados que puede traer una cifra:
  verificado · difiere_de_la_circular · aproximado · no_verificado · sin_dato ·
  sin_codigo · cargado

«difiere_de_la_circular» (solo 2025): la cifra que se cobra (lo impreso por la Circular
025, con el % del contrato) no es la de la cuenta con la UVB. Se usa el impreso (decisión
de Yesid del 27-10-2026): está en `valor_pesos`, y la cuenta va en `valor_formula`. En el
total de una cirugía de 2025 quiere decir que la suma de lo impreso (`total_pesos`) no es
la cuenta con la suma de las UVB (`total_con_la_uvb`) y que algún componente difiere de la
suya; cada línea dice si ella difiere. Si ningún componente difiere y el total cambia
solo por redondear cada línea a la centena, el total va «verificado» y la nota da las dos
cifras (28-10-2026).
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class TextoConFuente(BaseModel):
    texto: str
    fuente: str
    estado: str = "verificado"


class AnioFicha(BaseModel):
    anio: int
    uvb: Optional[int] = None
    uvb_texto: Optional[str] = None
    uvb_estado: str
    uvb_fuente: Optional[str] = None
    circular: Optional[str] = None
    tabla_cargada: bool
    codigos: int
    uvt: Optional[int] = None
    uvt_texto: Optional[str] = None
    uvt_fuente: Optional[str] = None
    smdlv: Optional[int] = None
    smdlv_texto: Optional[str] = None
    smdlv_estado: str


class Entrada(BaseModel):
    parrafos: list[TextoConFuente]
    aviso_contrato: TextoConFuente
    verificacion: str


class CeldaDato(BaseModel):
    anio: int
    texto: Optional[str] = None
    estado: str
    nota: Optional[str] = None


class FilaDatoClave(BaseModel):
    dato: str
    valores: list[CeldaDato]
    fuente: str


class ValorAnio(BaseModel):
    """La tarifa de un código SOAT en un año (`valor_soat_por_anio`)."""

    anio: int
    uvb: Optional[float] = None
    uvb_texto: Optional[str] = None
    # El valor que se usa: en 2025, el impreso por la Circular 025 (con el %).
    valor_pesos: Optional[int] = None
    # La cuenta con la UVB del año (con el %). En 2026 es igual a `valor_pesos`.
    valor_formula: Optional[int] = None
    valor_circular: Optional[int] = None
    valor_circular_con_porcentaje: Optional[int] = None
    formula: Optional[str] = None
    pagina: Optional[int] = None
    estado: str
    nota: Optional[str] = None


class Ejemplo(BaseModel):
    codigo: str
    rotulo: str
    pagina_2026: int
    valores: list[ValorAnio]


class Paso(BaseModel):
    n: int
    titulo: str
    texto: str
    ejemplo: Optional[str] = None
    fuente: str


class Frecuente(BaseModel):
    categoria: str
    codigo: str
    descripcion: Optional[str] = None
    seccion: Optional[str] = None
    pagina_2026: int
    valores: list[ValorAnio]


class GrupoQuirurgico(BaseModel):
    grupo: str
    etiqueta: str
    especial: bool


class ValorTope(BaseModel):
    anio: int
    uvt_valor: Optional[int] = None
    pesos: Optional[float] = None
    pesos_texto: Optional[str] = None


class FilaTope(BaseModel):
    concepto: str
    uvt: float
    uvt_texto: str
    valores: list[ValorTope]
    fuente: str


class Topes(BaseModel):
    estado: str
    filas: list[FilaTope]
    notas: list[TextoConFuente]


class ErrorFrecuente(BaseModel):
    titulo: str
    texto: str
    fuente: str


class Pregunta(BaseModel):
    pregunta: str
    respuesta: str
    fuente: str


class Conteos(BaseModel):
    soat_2026: int
    soat_2026_integrales: int
    soat_2025: int
    cups_homologados: int
    cups_sin_homologacion: int
    propias_hus: int
    propias_por_tipo: dict[str, int]
    propias_factor_smdlv: int
    # De las 84 con factor SMDLV, cuántas ya están en el catálogo completo, y cuántas
    # tarifas propias distintas hay (27-10-2026: «2.594 más 84» contaba dos veces 63).
    propias_factor_smdlv_en_el_catalogo: int = 0
    propias_distintas: int = 0
    propias_por_niveles_excluidas: int


class Fuente(BaseModel):
    nombre: str
    fecha_norma: str
    que_se_toma: str
    enlace: Optional[str] = None
    verificado_el: str
    verificado_contra: str
    estado: str


class FichaLiquidador(BaseModel):
    generado_el: str
    verificado_el: str
    anio_por_defecto: int
    anios: list[AnioFicha]
    entrada: Entrada
    datos_clave: list[FilaDatoClave]
    ejemplo: Ejemplo
    pasos: list[Paso]
    frecuentes: list[Frecuente]
    grupos_quirurgicos: list[GrupoQuirurgico]
    topes: Topes
    uvb_uvt: list[TextoConFuente]
    errores_frecuentes: list[ErrorFrecuente]
    conteos: Conteos
    incluye: list[TextoConFuente]
    no_incluye: list[TextoConFuente]
    preguntas: list[Pregunta]
    fuentes: list[Fuente]
    pendientes: list[TextoConFuente]


class LineaGrupo(BaseModel):
    concepto: str
    codigo_soat: Optional[str] = None
    uvb: Optional[float] = None
    # En 2025, lo impreso por la Circular 025 con el % del contrato a la centena.
    valor_pesos: Optional[int] = None
    # La cuenta con la UVB del año (con el %).
    valor_formula: Optional[int] = None
    valor_circular: Optional[int] = None
    valor_circular_con_porcentaje: Optional[int] = None
    pagina: Optional[int] = None
    difiere_de_la_circular: bool = False
    disponible: bool
    motivo_no_disponible: Optional[str] = None
    formula: Optional[str] = None


class GrupoDelAnio(BaseModel):
    """Un grupo quirúrgico liquidado con la tabla y la UVB de un año."""

    anio: int
    estado: str
    nota: Optional[str] = None
    norma: Optional[str] = None
    uvb_vigente: Optional[int] = None
    uvb_vigente_texto: Optional[str] = None
    lineas: list[LineaGrupo] = []
    total_uvb: Optional[float] = None
    # En 2025, la suma de las líneas (lo impreso, con el %); en 2026, la suma de las UVB.
    total_pesos: Optional[int] = None
    # La cuenta con la suma de las UVB × la UVB del año (con el %). En 2026 = total_pesos.
    total_con_la_uvb: Optional[int] = None
    total_rotulo: Optional[str] = None
    formula_total: Optional[str] = None
    componentes_faltantes: list[str] = []


class LiquidacionGrupo(BaseModel):
    grupo: str
    etiqueta: str
    grupo_especial: bool
    porcentaje_aplicado: float
    anio: int
    nota: str
    advertencia: Optional[str] = None
    por_anio: list[GrupoDelAnio]


class PorcentajeDelContrato(BaseModel):
    """P-120: el porcentaje SOAT del contrato que la malla da por vigente para una
    entidad en el año del servicio. `pct` es None si no hay un porcentaje que usar."""

    entidad: str
    anio: int
    dia: str
    pct: Optional[float] = None
    contrato: Optional[str] = None
    pagador: Optional[str] = None
    desde: Optional[str] = None
    hasta: Optional[str] = None
    tarifa_texto: Optional[str] = None
    nota: Optional[str] = None
