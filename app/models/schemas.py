from __future__ import annotations
from typing import Optional
from datetime import date
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.utils.moneda import parse_valor_cop

# ── Entrada ───────────────────────────────────────────────────────────────────


class GlosaInput(BaseModel):
    eps: str = Field(..., min_length=2, max_length=100)
    etapa: str = Field(..., min_length=3)
    fecha_radicacion: Optional[date] = None
    fecha_recepcion: Optional[date] = None

    @field_validator("fecha_radicacion", "fecha_recepcion", mode="before")
    @classmethod
    def parse_fecha_vacia(cls, v):
        if v == "" or v is None:
            return None
        return v

    valor_aceptado: str = Field(default="0")
    # R55 P1: max_length para evitar payloads abusivos (50KB es 5x más
    # de lo que ocupa una glosa real bien detallada).
    tabla_excel: str = Field(
        ..., min_length=3, max_length=50_000, description="Texto copiado de la glosa en Excel"
    )
    # NUEVOS: campos exigidos por Resolución 3047/2008 para trazabilidad
    numero_factura: Optional[str] = Field(
        default=None, max_length=50, description="Número de factura objetada"
    )

    @field_validator("numero_factura", mode="before")
    @classmethod
    def factura_sin_numero_es_vacia(cls, v):
        """Una factura sin un solo número no es factura: va como vacía («»), igual que
        el campo sin llenar. El campo en blanco se deja como venía.

        07-12-2026. El 01-12 un análisis de FAMISANAR llegó con «HUS» en el campo, y
        el motor buscó el RIPS de la factura «HUS» (`MEDIR_TIEMPOS_DE_ANALIZAR --rips`
        en el PC). Vacía, la ruta la rescata del texto de la glosa."""
        if isinstance(v, str) and v.strip() and not any(c.isdigit() for c in v):
            return ""
        return v

    numero_radicado: Optional[str] = Field(
        default=None, max_length=50, description="Número de radicado de la glosa"
    )
    # 20-10-2026 (cuarta revisión en contra, p75). Lo pone solo la ruta
    # /analizar: el campo «N° Factura» venía vacío y la factura salió de un
    # rótulo del texto («FACTURA 538275»), no de la celda de la fila. Puede ser
    # la que la entidad nombra en la observación, y el escrito queda NO LISTO
    # hasta que el auditor la escriba en el campo.
    factura_por_confirmar: bool = Field(
        default=False,
        description="La factura salió del texto de la glosa y el auditor no la ha confirmado",
    )
    # Tono de la respuesta: conciliador (default), neutral o firme
    tono: Optional[str] = Field(
        default="conciliador",
        max_length=20,
        description="Tono de la respuesta: conciliador | neutral | firme",
    )
    # Modo de respuesta por concepto:
    #   "defender"          → argumento IA completo (default)
    #   "aceptar_total"     → RE9702, sin IA, plantilla corta
    #   "aceptar_parcial"   → RE9801, argumento IA sobre la diferencia + aceptacion parcial
    #   "auditoria_previa"  → R59: la IA NO redacta dictamen, da diagnóstico
    #                         neutral (hallazgos, riesgos, recomendación) para
    #                         que el gestor decida qué hacer.
    modo_respuesta: Optional[str] = Field(
        default="defender",
        max_length=30,
        description="defender | aceptar_total | aceptar_parcial | auditoria_previa",
    )
    # Para aceptar_parcial: valor que se acepta (el resto se defiende)
    valor_aceptado_parcial: Optional[float] = Field(
        default=0.0,
        ge=0,
        description="Valor COP aceptado por el prestador (solo aplica en aceptar_parcial)",
    )
    # Multi-modal soportes (Tier 1 #5): cuando True, los PDFs adjuntos
    # se envían binarios directos a Claude (soporte nativo Messages API)
    # en lugar de pre-procesarse con pdfplumber/OCR. Más caro en tokens
    # (~3-5x) pero mucho más preciso para PDFs con tablas complejas,
    # escaneos con OCR incrustado o fonts no estándar — equivalente al
    # patrón ya validado en /contratos/{eps}/pdf.
    usar_pdf_nativo_soportes: Optional[bool] = Field(
        default=False, description="Lectura PDF avanzada de soportes (más caro, más preciso)"
    )
    # 18-12-2026 (Fase 7 del agente): lo que el agente ya comprobó con las fuentes del
    # motor, para el pedido a la IA. Solo lo llena el agente (`_reanalizar_impl`).
    plan_del_agente: Optional[str] = Field(
        default=None,
        max_length=4000,
        description="Plan de la defensa que comprobó el agente (solo lo usa el agente)",
    )

    @field_validator("etapa")
    @classmethod
    def etapa_uppercase(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("eps")
    @classmethod
    def eps_uppercase(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("valor_aceptado")
    @classmethod
    def valor_solo_numeros(cls, v: str) -> str:
        # Normaliza a forma canónica COP re-parseable. El patrón anterior
        # re.sub(r"[^\d]") convertía "7.700,00" en "770000" (100× — auditoría
        # jun-2026 P0 #1). parse_valor_cop entiende puntos=miles, coma=decimal.
        valor = parse_valor_cop(v)
        if valor == int(valor):
            return str(int(valor))
        # Decimales reales: conservarlos con coma (formato colombiano) para
        # que cualquier re-parse con parse_valor_cop devuelva el mismo valor.
        return f"{valor:.2f}".replace(".", ",")

    # R55 P1: validators de enumeración para tono y modo_respuesta.
    # Si el cliente envía un valor desconocido, fallback al default
    # silenciosamente (no romper la request, solo prevenir injection).
    @field_validator("tono", mode="before")
    @classmethod
    def tono_valido(cls, v):
        if not v:
            return "conciliador"
        v_norm = str(v).strip().lower()
        if v_norm in ("conciliador", "neutral", "firme"):
            return v_norm
        return "conciliador"

    @field_validator("modo_respuesta", mode="before")
    @classmethod
    def modo_valido(cls, v):
        if not v:
            return "defender"
        v_norm = str(v).strip().lower()
        if v_norm in ("defender", "aceptar_total", "aceptar_parcial", "auditoria_previa"):
            return v_norm
        return "defender"

    @model_validator(mode="after")
    def fechas_coherentes(self) -> GlosaInput:
        # 30-09-2026 (caso 3 de la prueba del auditor): el mensaje sale tal cual
        # en la pantalla, así que va en sus palabras y con las dos fechas.
        if self.fecha_radicacion and self.fecha_recepcion:
            if self.fecha_recepcion < self.fecha_radicacion:
                raise ValueError(
                    "La fecha de recepción de la glosa "
                    f"({self.fecha_recepcion:%d/%m/%Y}) es anterior a la de radicación "
                    f"de la factura ({self.fecha_radicacion:%d/%m/%Y}): la entidad no "
                    "pudo glosar una factura antes de recibirla. Revise F. Radicación y "
                    "F. Recepción."
                )
        return self


class ContratoInput(BaseModel):
    eps: str = Field(..., min_length=2, max_length=100)
    detalles: str = Field(..., min_length=10)

    @field_validator("eps")
    @classmethod
    def eps_uppercase(cls, v: str) -> str:
        return v.strip().upper()


class PDFRequest(BaseModel):
    eps: str
    resumen: str
    dictamen: str
    codigo: Optional[str] = "N/A"
    valor: Optional[str] = "N/A"


# ── Salida ────────────────────────────────────────────────────────────────────


class GlosaGuardadaSinFactura(BaseModel):
    """La otra glosa guardada SIN factura con el mismo código, etapa, CUPS y
    texto que la que se acaba de analizar (20-10-2026, segunda vuelta de la
    sexta revisión en contra). No se juntó con ella: puede ser otra glosa y no
    se le pisa la plata. Si es la misma, lo glosado sale doble; la pantalla lo
    dice y el gestor decide."""

    id: int
    estado: Optional[str] = None
    valor_objetado: float = 0.0
    valor_aceptado: float = 0.0
    codigo_respuesta: Optional[str] = None


class GlosaDelLibro(BaseModel):
    """Dónde quedó la respuesta de un concepto (23-11-2026, PN-82): en la glosa
    del libro de la factura, que es la que sale en la bandeja, una sola vez."""

    id: int
    factura: str = ""
    concepto: int = 0  # cuál de sus conceptos es (1, 2, 3…)
    de: int = 0  # cuántos conceptos tiene
    contestados: int = 0  # cuántos ya tienen respuesta
    ocultas: list[int] = []  # las glosas que salían aparte y se ocultaron


class CopiaAlGrupoIn(BaseModel):
    """«Analizar todos» una vez por glosa igual (MG-24, 24-11-2026): la glosa que
    contestó el primer renglón del grupo y los demás renglones del grupo."""

    glosa_id: int
    conceptos: list[int] = Field(min_length=1, max_length=5000)


class RenglonCopiado(BaseModel):
    concepto_id: int
    glosa_id: int  # la glosa oculta que lo contesta: va al PDF consolidado del lote


class RenglonSaltado(BaseModel):
    concepto_id: int
    motivo: str


class CopiaAlGrupoOut(BaseModel):
    """Los renglones que quedaron con la respuesta del grupo y los que no, con el
    motivo."""

    copiados: list[RenglonCopiado] = []
    saltados: list[RenglonSaltado] = []


class PistaDelSoporte(BaseModel):
    """Dónde PUEDE estar un soporte que el motor no nombró (MP-13).

    28-10-2026. Yesid, «Solo lo seguro»: la epicrisis que solo está como hoja
    dentro del HEV no se nombra en el escrito ni quita el «NO RADICAR»; sale en la
    pantalla como pista para que él la revise. Son las páginas del HEV que traen
    la palabra, sin adivinar si es el título o una nota que la nombra.
    """

    archivo: str  # el nombre real del HEV en Y:, tal cual
    paginas: list[int] = Field(default_factory=list)  # las del PDF, desde 1 (hasta 5)


class SoporteCitado(BaseModel):
    """Un soporte que pide la glosa y dónde lo halló el motor (P-117 / MP-13).

    27-10-2026. Yesid: «sí, también quiero que la pantalla nombre el archivo y la
    página». Lo arma `ubicacion_soportes.ubicar_para_la_pantalla` con los PDF
    radicados de la factura en Y: (no con lo subido con el «+»).
    """

    documento: str  # «LA DESCRIPCIÓN QUIRÚRGICA»
    # 28-10-2026: el tipo con que el índice de soportes clasifica el archivo de ese
    # documento («epicrisis», «historia_clinica»…), o None si el índice no tiene
    # uno. Con él la pantalla sabe si lo citado es lo que exige la causal.
    tipo: Optional[str] = None
    hallado: bool
    archivo: Optional[str] = None  # el nombre real del archivo en Y:, tal cual
    pagina: Optional[int] = Field(default=None, ge=1)  # la página del PDF, desde 1
    como_se_hallo: Optional[str] = None  # «Título «EPICRISIS» en esa página»
    oracion: str  # la que va en el escrito (la de P-117 o la de MG-02)
    # 28-10-2026: solo si no se halló (hoy, la epicrisis que solo está en el HEV).
    pista: Optional[PistaDelSoporte] = None


class SoportesCitados(BaseModel):
    """Lo que el escrito cita de los soportes, para el bloque «Lo que el escrito
    cita» de la pantalla. No va en el papel: es de trabajo interno."""

    pdf_en_el_servidor: int = 0
    pdf_leidos: int = 0
    pdf_sin_texto: int = 0
    # El índice armándose, el tope de tiempo o de archivos, el servidor caído.
    motivo: Optional[str] = None
    citas: list[SoporteCitado] = Field(default_factory=list)


class EscritoParaCopiarEntrada(BaseModel):
    """El dictamen que está en pantalla, tal como lo pintó la página."""

    dictamen_html: str = Field(default="", max_length=3_000_000)


class EscritoParaCopiar(BaseModel):
    """El escrito en texto, sin los avisos que son para el gestor (12-11-2026)."""

    texto: str
    # True cuando al dictamen se le quitó algo que no es para la entidad.
    se_quitaron_avisos: bool = False


class GlosaResult(BaseModel):
    tipo: str
    resumen: str
    dictamen: str
    codigo_glosa: str
    valor_objetado: str
    # 30-09-2026 — en una glosa de varios códigos, `valor_objetado` es el del
    # código principal (el que discute su escrito) y este, el de la glosa
    # entera, como se guardaba antes. None cuando son el mismo.
    valor_objetado_glosa: Optional[str] = None
    paciente: str
    mensaje_tiempo: str
    color_tiempo: str
    # Etapa del ciclo de vida de la glosa (Caso J, 02-09-2026): "INICIAL",
    # "RATIFICACION" o "CONCILIACION". La pantalla muestra un badge cuando no
    # es inicial, para que el gestor sepa que el motor ajustó la defensa
    # procesal (no responde una segunda instancia como si fuera el día uno).
    etapa_procesal: Optional[str] = "INICIAL"
    factura: Optional[str] = "N/A"
    autorizacion: Optional[str] = "N/A"
    # CORRECCIÓN: era int, pero _calcular_score retorna float
    score: float = Field(default=0.0, ge=0.0, le=100.0)
    dias_restantes: int = Field(default=0, ge=0)
    modelo_ia: Optional[str] = None
    # Indicador de riesgo de ratificación (0-100, más bajo = más probable levantamiento)
    riesgo_ratificacion: Optional[dict] = None
    # ID en BD (llenado por main.py después de persistir) — permite refinar/gold
    glosa_id: Optional[int] = None
    # R-cerebro #8: decisión autónoma de la IA sobre la glosa.
    # Valores posibles: DEFENDER_TOTAL | ACEPTAR_PARCIAL | ACEPTAR_TOTAL | REVISAR
    accion_ia: Optional[str] = None
    valor_aceptar_ia: Optional[float] = None
    valor_defender_ia: Optional[float] = None
    # Verificación de citas legales (citation_verifier) y score de
    # confianza (confidence_scorer) — calculados post-dictamen para que
    # la UI pueda mostrar warnings y badge de calidad. Opcionales para
    # no romper consumidores que no los esperan.
    verificacion_citas: Optional[dict] = None
    # 31-08-2026 — LO QUE LA MÁQUINA CORRIGIÓ, A LA VISTA.
    # El motor ya arregla solo lo que la IA escribe mal: quita códigos citados
    # como CUPS que no existen, le pone la fecha de derogatoria a una norma
    # muerta, corrige el artículo. Todo eso pasaba EN SILENCIO: el dictamen
    # salía limpio y nadie sabía que se le habían quitado tres cosas.
    # Enseñarlo no cuesta trabajo nuevo —ya está hecho por dentro— y sirve
    # para dos cosas: el gestor le cree al motor porque ve que revisa, y
    # aprende qué mirar cuando revise a mano.
    correcciones: Optional[list[str]] = None
    confianza: Optional[dict] = None
    # Decisión auto-pilot v2 (Yesid mayo 2026): si confianza >= 0.90 y
    # no es "caso difícil" (>= 5M COP + multi-conceptos), el sistema
    # propone AUTO_ENVIABLE. El gestor decide si activa el envío
    # automático global. Por defecto, cada caso requiere revisión.
    auto_pilot: Optional[dict] = None
    # Mejora #3 (jun-2026): salida estructurada incremental. Bloque de los
    # 6 campos críticos que el LLM confirmó (eps_efectiva, servicio_objetado,
    # contrato_citado, clausulas_respondidas, sancion_rechazada,
    # subconceptos_refutados) ya cruzados contra los valores deterministas,
    # más telemetría de divergencias. None cuando el flag está OFF o el LLM
    # no emitió el bloque (degradación elegante). Opcional para no romper
    # consumidores que no lo esperan.
    campos_estructurados: Optional[dict] = None
    # 09-09-2026 — LA EVIDENCIA, COMO DATO Y NO COMO TEXTO.
    # Pedido de Yesid: «que cuando analicen una glosa vean qué van a auditar, y
    # si es por tarifas que aparezca el Excel de la tarifa pactada y el valor».
    #
    # El motor YA cruzaba la factura contra las 19.051 filas del catálogo de
    # tarifas pactadas — pero el resultado se pegaba como HTML DENTRO del
    # dictamen. Eso tiene dos problemas: la pantalla no puede pintarlo como
    # una tabla de verdad, y ese cuadro termina metido en el escrito que se
    # radica ante la entidad, donde no pinta nada.
    #
    # Acá va el mismo dato, estructurado: la fila exacta del catálogo (CUPS,
    # descripción, valor pactado, contrato, vigencia y de qué archivo salió),
    # más las cifras del caso y la diferencia. `None` cuando la glosa no es de
    # tarifas o el CUPS no está en el catálogo — que también es información:
    # significa que el motor no tuvo con qué comparar.
    evidencia_tarifa: Optional[dict] = None
    # 09-09-2026 — LA OTRA MITAD DE «QUE VEAN QUÉ VAN A AUDITAR».
    # Pedido de Yesid junto con el de tarifas; se entregó primero el tarifario
    # y este quedó pendiente. Mismo problema y misma solución: el motor YA
    # sabía qué soportes exige cada causal, qué hay en el expediente del
    # servidor de radicación y qué PDF se adjuntaron en este análisis — pero
    # todo eso se horneaba como HTML DENTRO del dictamen. La pantalla no podía
    # pintarlo como una lista de verdad.
    #
    # Va lo mismo, estructurado: lo que la causal PIDE, lo que HAY, lo que se
    # ADJUNTÓ y —lo que de verdad importa— lo que FALTA. `None` cuando no hay
    # número de factura o el índice no pudo consultarse: en este motor «no se
    # sabe» no es «no hay», y presentar un expediente vacío que nadie miró es
    # justo lo que hace que la entidad ratifique.
    evidencia_soportes: Optional[dict] = None
    # 27-10-2026 (MP-13) — dónde está cada soporte que pide la glosa: el archivo y
    # la página que el escrito nombra, o lo que no se halló y el escrito ofrece.
    # None cuando la glosa no pide documentos, no hay factura o no se pasó por la
    # rama de la IA (el texto fijo no cambia).
    soportes_citados: Optional[SoportesCitados] = None
    # 08-09-2026 — EL SELLO Y EL «⛔ NO RADICAR» NO PUEDEN CONVIVIR.
    # En la prueba de cinco casos, cuatro dictámenes salieron con el sello
    # verde «VALIDADO POR QUALITY GATE» y, dos renglones abajo, «⛔ NO RADICAR
    # TODAVÍA». Un sello junto a una prohibición no significa nada y enseña a
    # ignorar los dos. El motor ya sabía que estaba bloqueando —lo escribía en
    # el texto— pero no se lo decía a la pantalla. Ahora lo dice, y por qué.
    bloqueado_para_radicar: Optional[bool] = None
    motivos_bloqueo: Optional[list[str]] = None
    # 07-10-2026 — Lo que el auditor completa antes de radicar y que NO es un
    # defecto del escrito: el soporte que no está en la carpeta del servidor,
    # la fecha del servicio, la cifra de la tarifa
    # (`marcas_de_bloqueo.MOTIVOS_QUE_SON_DATOS`). Con esto y sin
    # `motivos_bloqueo`, la pantalla dice «LISTO — antes de radicar, complete».
    faltan_datos: Optional[list[str]] = None
    # 25-09-2026 — La fecha del servicio que el motor tomó del RIPS del
    # expediente porque el formulario no traía ninguna. None si vino del
    # formulario o si no hubo. La constancia contractual del expediente usa
    # esta misma: no vuelve a leer el share ni puede salir con otra fecha.
    fecha_servicio_rips: Optional[date] = None
    # 29-09-2026 (GL-4675) — Lo que la entidad pidió y el escrito contesta que
    # NO es un soporte exigible (la factura de compra, la cotización), con las
    # mismas palabras del panel de soportes. El panel deja de decir
    # «búsquelos y anéxelos» de eso, que es lo contrario de lo que se radica.
    # None cuando el escrito no lo contesta así.
    no_exigibles_contestados: Optional[list[str]] = None
    # 20-10-2026 (segunda vuelta de la sexta revisión en contra) — la otra
    # glosa guardada sin factura con el mismo texto, que este análisis no
    # reutilizó (`analizar.glosa_sin_factura_del_mismo_texto`). None si no hay.
    glosa_sin_factura_del_mismo_texto: Optional[GlosaGuardadaSinFactura] = None
    # 23-11-2026 (PN-82): si este análisis contestó un concepto de la glosa del
    # libro, cuál glosa y cuál concepto. La pantalla lo dice. None si no.
    glosa_del_libro: Optional[GlosaDelLibro] = None
    # 02-12-2026: el paciente que ya tenía la glosa guardada (la ficha), cuando los
    # soportes no lo nombran. La cabecera decía «Paciente: no identificado en los
    # soportes» con el nombre en la ficha. Solo si quien analiza puede ver al paciente
    # (`bandeja_glosas.puede_ver_paciente`). None si no.
    paciente_de_la_ficha: Optional[str] = None


class GlosaHistorialItem(BaseModel):
    """Una fila de la tabla de Historial.

    13-08-2026. Este esquema existía desde hacía meses declarando DIEZ campos
    mientras la ruta devolvía VEINTIUNO, y nunca se había enchufado. Si
    alguien lo hubiera hecho —que es justo lo que pedía la Fase 2— la tabla
    habría perdido once columnas de golpe: la factura, el dictamen, la
    entidad, el CUPS, el servicio, la observación… y sin dar error, porque un
    `response_model` filtra en silencio.

    Ahora describe lo que la ruta devuelve de verdad, campo por campo. Las
    diecinueve llaves que el JavaScript lee están todas, y hay una prueba que
    lo comprueba.

    Casi todo va Optional porque casi todo puede venir vacío: una glosa recién
    creada no tiene dictamen, ni código de respuesta, ni fecha de entrega.
    Declararlos estrictos haría que la fila reventara con un 500 en vez de
    mostrarse.
    """

    id: int
    fecha: Optional[str] = None
    fecha_recepcion: Optional[str] = None
    fecha_entrega: Optional[str] = None
    # `entidad` es el pagador ya resuelto; `eps` es el valor crudo que se
    # conserva por compatibilidad con lo que ya leía la pantalla.
    entidad: Optional[str] = None
    eps: Optional[str] = None
    paciente: Optional[str] = None
    factura: Optional[str] = None
    codigo_glosa: Optional[str] = None
    concepto_glosa: Optional[str] = None
    cups: Optional[str] = None
    servicio: Optional[str] = None
    valor_objetado: Optional[float] = None
    valor_aceptado: Optional[float] = None
    glosa_original: Optional[str] = None
    codigo_respuesta: Optional[str] = None
    observacion: Optional[str] = None
    etapa: Optional[str] = None
    estado: Optional[str] = None
    dictamen: Optional[str] = None
    dias_restantes: Optional[int] = None
    creado_en: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class AnalyticsResult(BaseModel):
    """Las cifras del mes del encabezado y del Tablero.

    11-11-2026: `valor_recuperado_mes` es lo que las entidades levantaron (antes
    era lo glosado menos lo aceptado, y una glosa sin contestar contaba como
    recuperada). La cuenta es la de la pantalla Gestión."""

    glosas_mes: int
    valor_objetado_mes: float
    valor_recuperado_mes: float
    valor_aceptado_mes: float = 0.0
    # Recuperado sobre lo ya decidido (recuperado más aceptado), en pesos. Sin
    # nada decidido no hay porcentaje: va vacío, no 0 ni 100.
    efectividad_pct: Optional[float] = None
    # El nombre de antes. Lleva la efectividad, o 0 si no la hay, para quien
    # todavía lo lea; la pantalla usa `efectividad_pct`.
    tasa_exito_pct: float = 0.0


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    nombre: str
    rol: Optional[str] = None
    # True si el usuario debe cambiar su password antes de operar
    must_change_password: Optional[bool] = False


class PedidoDeClaveNueva(BaseModel):
    """«¿Olvidó su clave?» de la entrada (PN-96)."""

    correo: str = Field(..., min_length=3, max_length=200)


class RespuestaPedidoDeClave(BaseModel):
    """Siempre la misma, exista o no el correo (app/services/clave_olvidada.py)."""

    mensaje: str


class PedidoDeClavePendiente(BaseModel):
    id: int
    nombre: str
    email: str
    pedida_en: str


class PedidosDeClave(BaseModel):
    """Los pedidos de clave nueva sin atender, para administración (PN-96)."""

    pendientes: list[PedidoDeClavePendiente]


class CambiarPasswordRequest(BaseModel):
    password_actual: str = Field(..., min_length=1, max_length=200)
    password_nueva: str = Field(
        ..., min_length=8, max_length=200, description="Mínimo 8 caracteres"
    )
    password_nueva_confirmacion: str = Field(..., min_length=8, max_length=200)


# ─────────────────────────────────────────────────────────────────────────
# Contratos de respuesta — Fase 2 del programa de mejora (13-08-2026)
#
# Por qué existen. De las 595 rutas del motor, solo 8 declaraban qué
# devuelven. Las demás sueltan un diccionario y nada garantiza que el campo
# que el JavaScript lee siga ahí mañana: cuando desaparece, la pantalla no da
# error, se queda callada. Es la misma familia de fallo que dejó la pantalla
# «Salud Total» tres meses devolviendo «Not Found».
#
# Estos esquemas describen lo que las rutas devuelven HOY, campo por campo,
# leído del código. No se inventó ninguno ni se cambió ningún nombre: si un
# campo se llama `creado_en` y viaja como texto ISO, así queda.
#
# Todos los campos que hoy pueden venir vacíos van Optional. Poner un tipo
# estricto donde la base admite nulos haría que la ruta reventara con un 500
# en vez de responder — el remedio sería peor que la enfermedad.
# ─────────────────────────────────────────────────────────────────────────


class TarifaContratadaOut(BaseModel):
    """Una tarifa pactada. Alimenta la tabla de Gestión → Tarifas."""

    id: int
    eps: str
    contrato_numero: Optional[str] = None
    codigo_cups: str
    codigo_ips: Optional[str] = None
    descripcion: Optional[str] = None
    valor_pactado: float
    modalidad: Optional[str] = None
    tipo_tarifa: str = "VALOR_FIJO"
    factor_ajuste: float = 0.0
    fuente_archivo: Optional[str] = None
    # Fechas en texto ISO: así las manda la ruta y así las lee la pantalla.
    vigencia_desde: Optional[str] = None
    vigencia_hasta: Optional[str] = None
    creado_en: Optional[str] = None
    creado_por: Optional[str] = None
    activa: bool = True

    model_config = ConfigDict(from_attributes=True)


class TarifasPorEps(BaseModel):
    eps: str
    cantidad: int


class TarifasStatsOut(BaseModel):
    """Resumen del catálogo de tarifas cargado."""

    total_activas: int
    por_eps: list[TarifasPorEps] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ConciliacionOut(BaseModel):
    """Un acta de conciliación. Alimenta la tabla de Conciliaciones."""

    id: int
    glosa_id: Optional[int] = None
    creado_por: Optional[str] = None
    creado_en: Optional[str] = None
    fecha_audiencia: Optional[str] = None
    lugar: Optional[str] = None
    participantes_hus: Optional[str] = None
    participantes_eps: Optional[str] = None
    resultado: Optional[str] = None
    valor_conciliado: Optional[float] = None
    observaciones: Optional[str] = None
    siguiente_paso: Optional[str] = None
    acta_numero: Optional[str] = None
    # Trámite bilateral (contra-respuesta de la EPS y postura del hospital).
    contra_respuesta_eps: Optional[str] = None
    fecha_contra_respuesta_eps: Optional[str] = None
    postura_hus: Optional[str] = None
    fecha_acta: Optional[str] = None
    valor_ratificado_hus: float = 0.0
    estado_bilateral: str = "PROGRAMADA"

    model_config = ConfigDict(from_attributes=True)


class ConciliacionesPagina(BaseModel):
    """Una página de conciliaciones. La pantalla lee estas cinco llaves."""

    items: list[ConciliacionOut] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    per_page: int = 50
    pages: int = 0

    model_config = ConfigDict(from_attributes=True)


class SaludTotalGlosaOut(BaseModel):
    """Una fila de la vista previa de Salud Total.

    Los nombres NO son de estilo Python a propósito: son los de la
    notificación de la entidad, y la pantalla los lee así.
    """

    NumeroRad: str = ""
    PrefijoFac: str = ""
    NumeroFac: str = ""
    NUMREG: str = ""
    NombreServicio: str = ""
    ValorGlosaTotalxServ: float = 0.0
    CodMotvGlosaGeneral: str = ""
    CodMotvGlosaEspc: str = ""
    ValorAceptadoIPS: float = 0.0
    Codigo_Respuesta_a_glosas: str = ""
    ConceptoRespuesta: str = ""
    Observacion_IPS: str = ""
    TipoRespuesta: Optional[str] = None
    DiasTranscurridos: int = 0
    SinFechaRecepcion: bool = False


class SaludTotalPreviewOut(BaseModel):
    """Lo que pinta la pantalla «Salud Total» antes de descargar."""

    total_registros: int
    total_glosado: float
    total_aceptado: float
    total_rechazado: float
    # Avisa que no hay con qué contar el plazo del Art. 57 de la Ley
    # 1438/2011: sin fecha de recepción no se alega extemporaneidad.
    sin_fecha_recepcion: bool = False
    # 13-11-2026 (PN-37): la fecha de recepción que se puso es posterior a la de
    # la glosa, así que no sirve para contar el plazo; y la fecha de la glosa
    # (día/mes/año), para decírselo a la persona.
    fecha_recepcion_posterior: bool = False
    fecha_de_la_glosa: Optional[str] = None
    # A cuántas respuestas se les recortó el final para caber en las 500 letras.
    observaciones_recortadas: int = 0
    glosas: list[SaludTotalGlosaOut] = Field(default_factory=list)


class ValidacionAdresEstadoOut(BaseModel):
    """Cómo va una validación FURIPS. La pantalla pregunta cada 3 segundos."""

    estado: str
    mensaje: str = ""
    progreso: int = 0
    total: int = 0
    facturas: int = 0


class ValidacionAdresIniciadaOut(BaseModel):
    """Respuesta al subir los soportes: el identificador del trabajo."""

    trabajo_id: str
    archivos: int
    estado: str = "EN_COLA"
    # Los que se subieron y no se tuvieron en cuenta, por su extensión
    # (11-11-2026): antes se descartaban sin avisar.
    descartados: list[str] = []


class HallazgoFurOut(BaseModel):
    """Un hallazgo de la revisión del FUR: dónde, qué pasa y cómo se arregla."""

    donde: str
    que: str
    como: str = ""
    nivel: str = "ERROR"  # ERROR o AVISO


class RevisionFurOut(BaseModel):
    """La revisión del Excel del FUR y del FUR de servicios (09-12-2026,
    `app/services/prevalidador_fur.py`)."""

    veredicto: str  # SIN_REPAROS, CON_ADVERTENCIAS o CON_ERRORES
    titulo: str
    factura: str = ""
    nit: str = ""
    servicios: int = 0
    valor: float = 0.0
    errores: int = 0
    avisos: int = 0
    fur: list[HallazgoFurOut] = []
    ser: list[HallazgoFurOut] = []
    cruce: list[HallazgoFurOut] = []
    revisado: list[str] = []
    no_revisado: list[str] = []


class ContratoOut(BaseModel):
    """Un contrato del banco contractual.

    Hoy la ruta declara `List[dict]`, que no dice nada: describir los campos
    es lo que permite que una prueba note si uno desaparece.
    """

    id: int
    eps: str
    numero_contrato: Optional[str] = None
    modalidad: Optional[str] = None
    vigencia_desde: Optional[str] = None
    vigencia_hasta: Optional[str] = None
    activo: Optional[bool] = None

    model_config = ConfigDict(from_attributes=True)


class GlosaExpedienteOut(BaseModel):
    """El expediente de una glosa: lo que se ve al abrirla.

    13-08-2026. La ruta devuelve 36 campos y no declaraba ninguno. Acá van
    todos, con el mismo nombre y el mismo tipo con que salen hoy.

    Casi todo Optional, y no por descuido: una glosa recién importada no
    tiene dictamen, ni radicado, ni decisión de la EPS, ni nota crédito. Esos
    campos se llenan a medida que avanza el trámite, y el expediente tiene
    que poder mostrarse desde el primer día.
    """

    id: int
    eps: Optional[str] = None
    paciente: Optional[str] = None
    codigo_glosa: Optional[str] = None
    valor_objetado: Optional[float] = None
    valor_aceptado: Optional[float] = None
    etapa: Optional[str] = None
    #: La etapa con que «Re-analizar» rehace el escrito: la guardada, o
    #: RATIFICACION si la entidad ya ratificó la glosa (P-221, 17-11-2026).
    etapa_al_reanalizar: Optional[str] = None
    estado: Optional[str] = None
    #: Si el motor deja pasarla a RESPONDIDA desde donde está: lo mismo que
    #: contestaría el botón «Marcar factura como RESPONDIDA». La tarjeta de «Analizar»
    #: no lo ofrece cuando es False (04-12-2026: lo ofrecía en una glosa ya radicada
    #: en la entidad, y el clic terminaba en un error).
    puede_marcarse_respondida: Optional[bool] = None
    #: Dónde está la glosa en el flujo de trabajo, escrito para leerlo («Radicada en
    #: la entidad»). El estado solo no lo dice: una radicada sigue en «RADICADA».
    estado_del_flujo: Optional[str] = None
    factura: Optional[str] = None
    creado_en: Optional[str] = None
    dias_restantes: Optional[int] = None

    # Dictamen y su frescura: `stale` avisa que la glosa cambió después de
    # generarlo, y el motivo dice qué cambió.
    dictamen: Optional[str] = None
    dictamen_generado_en: Optional[str] = None
    dictamen_stale: Optional[bool] = None
    dictamen_stale_motivo: Optional[str] = None
    #: El escrito que muestra la ficha de la Bandeja cuando no es el de la glosa
    #: misma: el de sus conceptos, o su última versión guardada. `escrito_fuente`
    #: dice cuál; vacío, «Analizar» pinta `dictamen` (01-12-2026).
    escrito_guardado: Optional[str] = None
    escrito_fuente: Optional[str] = None

    # Radicación y trazabilidad con Dinámica Gerencial.
    numero_radicado: Optional[str] = None
    consecutivo_dgh: Optional[str] = None
    gestor_nombre: Optional[str] = None
    fecha_radicacion_factura: Optional[str] = None
    #: La radicación de la factura que cuenta el plazo en «Analizar»: la misma
    #: de arriba, o nada si la glosa pasó por la hoja de ratificadas (MC-24,
    #: 18-11-2026: su fecha se conserva, pero no mide el plazo).
    radicacion_para_el_plazo: Optional[str] = None
    fecha_documento_dgh: Optional[str] = None
    fecha_recepcion: Optional[str] = None
    fecha_entrega: Optional[str] = None
    fecha_vencimiento: Optional[str] = None
    # Texto, como lo guarda la base (`historial.radicado_info`) y lo escribe la
    # importación de recepción. Declarado como dict, GET /glosas/{id} daba 500
    # con cualquier glosa que lo trajera lleno (29-10-2026).
    radicado_info: Optional[str] = None
    referencia: Optional[str] = None
    observacion_tecnico: Optional[str] = None
    tipo_glosa_excel: Optional[str] = None
    profesional_medico: Optional[str] = None

    # Qué decidió la EPS y cuánto se recuperó.
    decision_eps: Optional[str] = None
    fecha_decision_eps: Optional[str] = None
    valor_recuperado: Optional[float] = None
    observacion_eps: Optional[str] = None

    # Nota crédito, cuando la glosa se acepta.
    numero_nota_credito: Optional[str] = None
    fecha_nota_credito: Optional[str] = None
    valor_nota_credito: Optional[float] = None
    nota_credito_observacion: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class RespuestasGuardadasIn(BaseModel):
    """Los conceptos de la factura que «Analizar todos» va a responder (01-12-2026)."""

    conceptos: list[int] = Field(..., min_length=1, max_length=5000)


class RespuestaGuardadaOut(BaseModel):
    """Lo que ya tiene contestado un concepto: «Analizar todos» lo trae como está, sin
    IA (01-12-2026). `de_una_persona`: la escribió la médica o el gestor a mano.
    `calificado_ahora`: el veredicto no estaba guardado y se sacó ahora, sin IA."""

    concepto_id: int
    glosa_id: int
    de_una_persona: bool
    veredicto: str
    calificado_ahora: bool = False
    motivos: list[str] = []
    faltan: list[str] = []
    valor_aceptado: float = 0.0
    dictamen_html: str


class RespuestasGuardadasOut(BaseModel):
    respuestas: list[RespuestaGuardadaOut]


# ── «Marcar radicada» envía la respuesta por el canal de la entidad (27-11-2026) ──
# Yesid: «no solo fomag quiere que todas las entidades quden como proteger». Lo que la
# ventana necesita para lanzar el robot del portal desde ahí mismo
# (`app/services/robot_desde_la_ventana.py`) y para decir el canal de cada entidad.


class LibroDelRobotOut(BaseModel):
    """La fila del libro de radicación de la glosa."""

    id: int
    estado: str = ""
    radicado_numero: str = ""
    ultimo_error: str = ""
    radicado_en: Optional[str] = None


class CorridaDelRobotOut(BaseModel):
    """La última corrida del robot que pidió la ventana para la glosa."""

    id: int
    estado: str = ""
    progreso: str = ""
    error: str = ""
    ensayo: bool = False
    gi: str = ""
    creado_en: Optional[str] = None
    terminado_en: Optional[str] = None


class CarpetaDelRobotOut(BaseModel):
    gi: str = ""
    detalle: str = ""


class ComoVaElRobotOut(BaseModel):
    hay_un_pc: bool = False
    radicada: bool = False
    numero_radicado: str = ""
    libro: Optional[LibroDelRobotOut] = None
    corrida: Optional[CorridaDelRobotOut] = None
    carpeta: Optional[CarpetaDelRobotOut] = None


class RobotDeLaVentanaOut(BaseModel):
    """El robot que radica la glosa desde la ventana (donde escribe la respuesta)."""

    portal: str
    nombre: str
    bot_id: str
    ensayo: bool = True
    persona: str = ""
    #: 27-11-2026: lo que falta para radicar (el libro solo radica lo RESPONDIDA).
    estado: str = ""
    falta: str = ""
    puede_marcar_respondida: bool = False
    como_va: Optional[ComoVaElRobotOut] = None


class PedidoAlRobotOut(BaseModel):
    trabajo_id: int
    ensayo: bool = False
    gi: str = ""
    portal: str
    nombre: str
    como_va: ComoVaElRobotOut


class CanalDeLaVentanaOut(BaseModel):
    """Por dónde se le contesta a la entidad, para la ventana de «Marcar radicada».

    `modo`: CORREO, ROBOT, PERSONA, PORTAL, FISICO o SIN_DEFINIR (`canal_de`).
    `texto`: lo que la ventana le dice a la persona cuando el motor no lo envía solo."""

    modo: str = "SIN_DEFINIR"
    portal: str = ""
    medio: str = ""
    direccion: str = ""
    ficha: Optional[str] = None
    aviso: str = ""
    texto: str = ""
    robot: Optional[RobotDeLaVentanaOut] = None
    # 30-11-2026 (PN-90): SALUD TOTAL se contesta con el archivo RTAGLOSA, que la
    # ventana arma con lo contestado en la Bandeja (`salud_total_desde_la_bandeja`).
    salud_total: bool = False
    # 30-11-2026 (PN-91): SANITAS se contesta llenando su Excel (900006037.xlsx) con lo
    # contestado en la Bandeja (`sanitas_desde_la_bandeja`).
    sanitas: bool = False


class ProblemaDelRegistroOut(BaseModel):
    """Un registro de la notificación de Salud Total que no tiene respuesta segura."""

    numreg: str = ""
    codigo: str = ""
    servicio: str = ""
    valor: float = 0.0
    motivo: str = ""


class GrupoDelArchivoOut(BaseModel):
    """Una respuesta distinta del archivo de Salud Total: la que leen sus registros."""

    codigo_glosa: str = ""
    codigo_respuesta: str = ""
    observacion: str = ""
    letras: int = 0
    de_la_plantilla: bool = False
    registros: int = 0
    valor: float = 0.0
    aceptado: float = 0.0


class FacturaDelArchivoOut(BaseModel):
    """Una factura de la notificación de Salud Total y lo que el archivo dice de ella."""

    factura: str
    numero: str
    glosa_id: Optional[int] = None
    radicado_salud_total: str = ""
    registros: int = 0
    valor: float = 0.0
    de_la_bandeja: int = 0
    en_cero_con_plantilla: int = 0
    # PN-94: los registros en $ 0 no van (no son glosa).
    en_cero_fuera: int = 0
    solo_en_cero: bool = False
    aceptado: float = 0.0
    completa: bool = False
    incluida: bool = False
    problemas: list[ProblemaDelRegistroOut] = []
    cuantos_problemas: int = 0
    grupos: list[GrupoDelArchivoOut] = []


class FacturaDelExcelDeSanitasOut(BaseModel):
    """Una factura del Excel de SANITAS y lo que el motor le pone (PN-91)."""

    factura: str
    numero: str
    glosa_id: Optional[int] = None
    registros: int = 0
    valor: float = 0.0
    de_la_bandeja: int = 0
    ya_traian_respuesta: int = 0
    aceptado: float = 0.0
    completa: bool = False
    incluida: bool = False
    problemas: list[ProblemaDelRegistroOut] = []
    cuantos_problemas: int = 0
    grupos: list[GrupoDelArchivoOut] = []


class ExcelDeSanitasOut(BaseModel):
    """Lo que la ventana de «Marcar radicada» muestra antes de bajar el Excel de SANITAS
    lleno (PN-91)."""

    nombre: str
    registros: int = 0
    trae_esta_factura: bool = False
    renglones: int = 0
    llenados: int = 0
    ya_traian_respuesta: int = 0
    facturas: list[FacturaDelExcelDeSanitasOut] = []
    avisos: list[str] = []


class ArchivoDeSaludTotalOut(BaseModel):
    """Lo que la ventana de «Marcar radicada» muestra antes de bajar el archivo de
    Salud Total (PN-90): factura por factura, qué va y qué falta."""

    nombre: str
    registros: int = 0
    trae_esta_factura: bool = False
    facturas: list[FacturaDelArchivoOut] = []
    avisos: list[str] = []


class ConstanciaDelFtpOut(BaseModel):
    """Lo que contestó el servidor de Salud Total al subir el RTAGLOSA (PN-90)."""

    servidor: str
    carpeta: str
    nombre: str
    bytes_archivo: int
    bytes_servidor: Optional[int] = None
    hora_servidor: str = ""
    huella_archivo: str = ""
    ya_estaba: bool = False
    respuesta_servidor: str = ""
    listado: list[str] = []
    listado_fallo: str = ""
    # 01-12-2026: cuántas veces se intentó y qué dijo cada corte antes de recibir el archivo.
    intentos: int = 0
    cortes: list[str] = []


class SubidaASaludTotalOut(BaseModel):
    """«⬆ Subir a Salud Total» (o el ensayo) desde «Marcar radicada» (PN-90): si quedó en
    el servidor, qué facturas quedaron radicadas con el GI, la carpeta del GI y el
    pantallazo en PNG (base64)."""

    ensayo: bool
    quedo: bool
    nombre: str
    registros: int = 0
    facturas: list[str] = []
    consecutivo: str = ""
    radicadas: list[str] = []
    carpeta: str = ""
    aviso: str = ""
    constancia: Optional[ConstanciaDelFtpOut] = None
    pantallazo_png: str = ""


class GrupoDelAvanceOut(BaseModel):
    """Un grupo de «Cómo va cada entidad» (`avance_del_libro.GRUPOS`)."""

    clave: str
    nombre: str
    explicacion: str


class AvanceDeLaEntidadOut(BaseModel):
    """Las glosas de una entidad del libro, por grupo: cuántas y cuánta plata del libro.
    El total del libro va con la entidad «TOTAL»."""

    entidad: str
    glosas: int
    valor: float
    cuentas: dict[str, int]
    valores: dict[str, float]


class AvanceDelLibroOut(BaseModel):
    """«Cómo va cada entidad» de un proceso de «Subir Excel», contado en la base en el
    momento (01-12-2026). Sin el libro guardado: `disponible` False y `motivo`."""

    disponible: bool
    motivo: Optional[str] = None
    contado_en: Optional[str] = None
    grupos: list[GrupoDelAvanceOut] = []
    entidades: list[AvanceDeLaEntidadOut] = []
    total: Optional[AvanceDeLaEntidadOut] = None
    en_el_motor: int = 0
