from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
)
from sqlalchemy.orm import deferred
from sqlalchemy.sql import func, text
from app.database import Base


ROL_SUPER_ADMIN = "SUPER_ADMIN"
ROL_COORDINADOR = "COORDINADOR"
ROL_AUDITOR = "AUDITOR"
ROL_VIEWER = "VIEWER"


class GlosaRecord(Base):
    __tablename__ = "historial"

    id = Column(Integer, primary_key=True, index=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    eps = Column(String, nullable=False, index=True)
    paciente = Column(String)
    factura = Column(String(50), default="N/A")
    numero_radicado = Column(String(50))
    codigo_glosa = Column(String, index=True)
    valor_objetado = Column(Float, default=0.0)
    valor_aceptado = Column(Float, default=0.0)
    etapa = Column(String)
    estado = Column(String, index=True)
    dictamen = Column(Text)
    # Timestamp del último guardado del dictamen. Se usa para detectar
    # dictámenes stale tras cargar tarifas/contratos nuevos: si una tarifa
    # relevante se cargó después de `dictamen_generado_en`, la UI marca
    # el dictamen como obsoleto y sugiere re-analizar.
    dictamen_generado_en = Column(DateTime(timezone=True))
    dias_restantes = Column(Integer, default=0)
    modelo_ia = Column(String(100))
    workflow_state = Column(String(50), default="RADICADA")
    score = Column(Float, default=0.0)
    # 09-09-2026. OJO: `score` de arriba NO es la «Confianza» que el auditor ve
    # en pantalla. `score` es la fórmula vieja de probabilidad de éxito
    # (`_calcular_score`: 99 si es extemporánea, 92 ratificación, 90 urgencia,
    # 75 tarifa, 85 el resto, +5 con PDF). La Confianza es otra cosa: los siete
    # factores de `confidence_scorer.calcular_confianza` —cláusula, precedente,
    # soportes, citas, cálculo…— y hasta hoy se calculaba, se mostraba y se
    # botaba.
    #
    # Por eso, con 397 glosas analizadas, la pregunta que el área necesitaba
    # responder —«¿un modelo de IA da mejor Confianza que otro?»— no se podía
    # contestar con datos: el número no estaba guardado en ninguna parte. Se
    # guarda de 0 a 100 (no de 0 a 1) para que se lea igual que en pantalla.
    confianza_score = Column(Float)
    # «alto» | «medio» | «bajo» — el nivel que acompaña al número.
    confianza_nivel = Column(String(10))
    prioridad = Column(String(50), default="NORMAL")
    responsable = Column(String(200))
    fecha_vencimiento = Column(DateTime(timezone=True))
    request_id = Column(String(50))
    nota_workflow = Column(String(500))

    auditor_email = Column(String(200))
    decision_eps = Column(String(50))
    fecha_decision_eps = Column(DateTime(timezone=True))
    valor_recuperado = Column(Float, default=0.0)
    observacion_eps = Column(Text)

    # Campos de importación desde recepción
    gestor_nombre = Column(String(200), index=True)
    fecha_radicacion_factura = Column(DateTime(timezone=True))
    fecha_documento_dgh = Column(DateTime(timezone=True))
    fecha_recepcion = Column(DateTime(timezone=True))
    fecha_entrega = Column(DateTime(timezone=True))
    consecutivo_dgh = Column(String(50), index=True)
    es_devolucion = Column(String(1))
    radicado_info = Column(String(200))
    referencia = Column(String(300))
    observacion_tecnico = Column(Text)
    tipo_glosa_excel = Column(String(50))
    profesional_medico = Column(String(200))
    # Por cuál hoja de la recepción entró la glosa: «INICIAL» o «RATIFICADA».
    # Solo la escribe la importación, cuando le pone a la glosa sus campos de
    # respuesta. Así, al volver a subir la hoja R, «es la misma etapa» se decide
    # con esto y no con el `estado`, que el gestor y la EPS cambian después
    # (séptima revisión en contra, 20-10-2026). Las glosas que ya estaban en la
    # base quedan en blanco: de ellas no se anotó y no se inventa hacia atrás.
    etapa_recepcion = Column(String(20), nullable=True)

    # Campos para historial detallado (vista IPS estilo Excel)
    texto_glosa_original = Column(Text)  # tabla_excel o input original del formulario
    codigo_respuesta = Column(String(20))  # RE9901, RE9502, RE9801, RE9702, RE9602
    cups_servicio = Column(String(50))  # CUPS extraído del servicio glosado
    servicio_descripcion = Column(String(400))  # Descripción del servicio/procedimiento
    concepto_glosa = Column(Text)  # Descripción oficial del código de glosa

    # Metadatos adicionales del Excel de recepción (hojas INICIAL/RATIFICADA/I/R)
    eps_codigo = Column(String(20), index=True)  # "U220181", "C230051", ...
    tecnico_recepcion = Column(String(200))  # TECNICO QUE RECEPCIONO
    fecha_objecion_eps = Column(DateTime(timezone=True))  # FechaObjecion (hoja I/R)
    saldo_factura = Column(Float, default=0.0)  # FacturaCartera.Saldo (hoja I/R)
    valor_factura = Column(Float, default=0.0)  # FacturaCartera.Valor (hoja I/R)
    tercero_nit = Column(String(30))  # FacturaCartera.Tercero.Documento (hoja I/R)
    # Nombre comercial corto de la entidad pagadora (FacturaCartera.Tercero.
    # NombreCompletoNA). Mas corto y limpio que el plan EPS, ej.
    # "DISPENSARIO MEDICO BUCARAMANGA" vs el plan
    # "U220311 - DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANG".
    # Se usa en la UI de conceptos y en el texto del dictamen.
    tercero_nombre = Column(String(300))
    # Días hábiles entre FECHA RADICACION y FECHA DOCUMENTO DGH (excluye
    # sábados, domingos y festivos). Clave para detectar extemporaneidad:
    # si > 20 días hábiles, la EPS glosó fuera de término (Art. 57 Ley 1438/2011).
    dias_radicacion_dgh = Column(Integer, default=0)

    # Evidencia de radicación ante la entidad (POST /glosas/{id}/marcar-radicada).
    # `numero_radicado` (arriba) guarda el número que asigna la EPS; estos
    # campos registran CUÁNDO y QUIÉN dejó constancia, para auditoría.
    radicado_en = Column(DateTime(timezone=True), nullable=True)
    radicado_por = Column(String(200), nullable=True)
    radicado_observacion = Column(Text, nullable=True)

    # Nota crédito asociada cuando la glosa se acepta (parcial o total).
    # El gestor la captura desde "Mis glosas respondidas".
    numero_nota_credito = Column(String(60), nullable=True, index=True)
    fecha_nota_credito = Column(DateTime(timezone=True), nullable=True)
    valor_nota_credito = Column(Float, default=0.0)
    nota_credito_observacion = Column(Text, nullable=True)

    # El veredicto del motor sobre el escrito (29-10-2026, plan de la página
    # nueva, paso 3.1). Hasta hoy el LISTO / NO LISTO solo existía mientras se
    # analizaba (bitácora del 06-10: «el motor no guarda si el escrito salió NO
    # LISTO»). Se guarda al analizar, re-analizar y en el lote, junto con la
    # huella del escrito que se calificó: si después el escrito cambia por
    # cualquier camino (a mano, una versión, el texto fijo), la huella ya no
    # coincide y la pantalla dice que hay que volver a calificarlo, en vez de
    # mostrar un LISTO viejo. Es un dato: no cambia ningún escrito.
    veredicto_radicar = Column(String(12), nullable=True)  # LISTO o NO_LISTO
    veredicto_motivos = Column(Text, nullable=True)  # JSON: los motivos del NO LISTO
    veredicto_faltan = Column(Text, nullable=True)  # JSON: lo que se completa antes de radicar
    veredicto_soportes = Column(Text, nullable=True)  # JSON: SoportesCitados (MP-13)
    veredicto_en = Column(DateTime(timezone=True), nullable=True)
    veredicto_huella = Column(String(64), nullable=True)  # sha256 del escrito calificado
    # 30-10-2026: cómo se calificó. Vacío = al analizar (con todo lo que el
    # motor leyó); «LOTE_SIN_IA» = después, sobre el escrito guardado, sin IA
    # y sin los PDF (`veredicto_guardado.calificar_sin_ia`).
    veredicto_origen = Column(String(20), nullable=True)
    # 23-11-2026 (PN-82). El concepto de la glosa del libro que contesta esta
    # glosa (`conceptos_glosa.id`). Lo pone «Analizar» cuando se responde un
    # concepto de la factura. Yesid: «el motor debe reconocer la factura no
    # duplicarla y siempre dejar el concepto mas reciente». Con esto, analizar
    # el mismo concepto otra vez reescribe esta misma glosa, y su escrito pasa
    # al concepto. La glosa queda oculta: la que cuenta es la del libro
    # (`app/services/respuesta_del_concepto.py`). Las viejas quedan vacías.
    responde_concepto_id = Column(Integer, nullable=True)
    # F2 (02-12-2026, PU-32). JSON: el sello de la evidencia del escrito
    # calificado (`veredicto_guardado.sello_de_la_evidencia`): VERIFICADO,
    # NO_VERIFICADO o REFUTADO, el motivo y los soportes hallados. Pasa a su
    # concepto con la huella del veredicto. Las viejas quedan vacías.
    veredicto_sello = Column(Text, nullable=True)

    __table_args__ = (
        Index("ix_historial_alertas", "dias_restantes", "estado"),
        Index("ix_historial_auditor", "auditor_email"),
        Index("ix_historial_decision", "decision_eps"),
        # Auditoría jun-2026 P2 #10 — caminos calientes sin índice:
        # /historial ordena por creado_en, "responder por factura" filtra
        # por factura y el tablero de workflow por workflow_state. Para
        # tablas pre-existentes los crea el lifespan (CREATE INDEX IF NOT
        # EXISTS sobre _INDICES_HISTORIAL en app/main.py).
        Index("ix_historial_creado_en", "creado_en"),
        # 11-11-2026: el mes de las cuentas (Gestión, Mando, Tablero y el
        # encabezado, que lo pide cada 30 s) va por la fecha de llegada.
        Index("ix_historial_fecha_recepcion", "fecha_recepcion"),
        Index("ix_historial_factura", "factura"),
        Index("ix_historial_workflow_state", "workflow_state"),
        # 24-10-2026, inventario con evidencia. El seguimiento del lote masivo
        # busca por número de radicado cada 2 s mientras espera, y sin índice
        # recorría toda la tabla. Y el aviso de «factura ya cargada» de
        # Analizar compara upper(trim(factura)): con la función sobre la
        # columna, ix_historial_factura no sirve, y hace falta el de la misma
        # expresión. El lifespan crea los dos en las bases que ya existen.
        Index("ix_historial_numero_radicado", "numero_radicado"),
        # 23-11-2026 (PN-82): cada análisis de un concepto busca por aquí la
        # glosa que ya lo contesta.
        Index("ix_historial_responde_concepto", "responde_concepto_id"),
        Index("ix_historial_factura_norm", func.upper(func.trim(factura))),
        # 23-11-2026 (T4.2 del encargo): el orden de la bandeja. La lista ordena
        # por (fecha base vacía), fecha base, id DESC (`bandeja_glosas.lista`),
        # y sin un índice con esas MISMAS tres partes SQLite ordenaba toda la
        # tabla en cada página («USE TEMP B-TREE FOR ORDER BY»). Si una parte
        # no coincide, la base no lo usa. El lifespan lo crea en las bases que
        # ya existen (SQL_INDICE_ORDEN_BANDEJA en app/main.py).
        Index(
            "ix_glosa_orden_bandeja",
            func.coalesce(fecha_recepcion, fecha_radicacion_factura).is_(None),
            func.coalesce(fecha_recepcion, fecha_radicacion_factura),
            id.desc(),
        ),
        # 12-11-2026 (PN-35, prueba y error de «Papelera»): que el número de
        # una glosa borrada no lo tome otra. Sin esto, SQLite le da a la glosa
        # nueva «el más alto que haya, más uno»: si se borra la última, la
        # siguiente toma su número, y con él sus notas privadas, sus hilos de
        # comentarios y sus renglones del registro, que la nombran por número.
        # Esto vale para las bases que se crean de aquí en adelante. La del PC
        # ya existe: se convierte a mano, con ensayo y copia de seguridad
        # (`tools/glosas_sin_reusar_numeros.py`), cuando Yesid lo ordene.
        {"sqlite_autoincrement": True},
    )


class ConceptoGlosaRecord(Base):
    """Detalle de concepto-por-concepto de una glosa.

    Una glosa (GlosaRecord) suele agrupar N conceptos (N servicios/CUPS
    glosados). Los importadores del Excel de recepción cargan esta tabla
    desde las hojas 'I' (Glosa_Inicial) y 'R' (Glosa_Ratificada) del DGH.
    """

    __tablename__ = "conceptos_glosa"

    id = Column(Integer, primary_key=True, index=True)
    glosa_id = Column(
        Integer, ForeignKey("historial.id", ondelete="CASCADE"), index=True, nullable=False
    )

    # Identificadores del DGH (idempotencia)
    oid_dgh = Column(String(50), index=True)  # ListadoConceptos.Oid (único por concepto)
    consecutivo_dgh = Column(
        String(50), index=True
    )  # mismo CONSECUTIVO DGH que la glosa (denormalizado)
    factura = Column(String(50), index=True)  # denormalizado para joins rápidos

    # Código de glosa + motivo canónico
    codigo_glosa = Column(String(20), index=True)  # TA0801, FA0603, TA0201, ...
    # Ronda 50 (Bug #4): código interno del DGH/Syscafe (ej. "423", "223"
    # cuando Excel del DGH no trae el canónico Res. 2284/2023). Se guarda
    # al importar si viene y se usa al exportar en el campo
    # 'ListadoConceptos.ConceptoObjecion.Codigo' del formato DGH.
    codigo_syscafe = Column(String(20), index=True)
    nombre_glosa = Column(Text)  # ConceptoObjecion.Nombre ("Los cargos por apoyo diagnóstico...")

    # Servicio/CUPS glosado
    cups_codigo = Column(String(50))  # 906625, FMQ0163-1, 39143A-10
    cups_descripcion = Column(Text)  # "GONADOTROPINA CORIONICA SUBUNIDAD BETA..."
    centro_costo = Column(String(200))  # "734005 - LABORATORIO - INMUNOLOGIA"

    # Valor y observaciones de la EPS para ESTE concepto específico
    valor_objetado = Column(Float, default=0.0)  # ListadoConceptos.ValorObjecion
    observacion_eps = Column(Text)  # ListadoConceptos.Observaciones (motivo fino de la EPS)

    # Respuesta del auditor (se llena cuando analiza el concepto)
    dictamen_html = Column(Text)
    score = Column(Float)
    respondido_en = Column(DateTime(timezone=True))
    respondido_por = Column(String(200))
    # F2 (02-12-2026, PU-32): el sello de la evidencia del escrito de este ítem,
    # sin IA (`veredicto_guardado.sellar_el_concepto`). Con la huella del escrito
    # que se calificó: si el escrito cambia después, el sello ya no vale. Los
    # ítems de antes de F2 quedan vacíos, «sin sello».
    sello_evidencia = Column(String(16), nullable=True)  # VERIFICADO | NO_VERIFICADO | REFUTADO
    sello_motivo = Column(Text, nullable=True)
    sello_soportes = Column(Text, nullable=True)  # JSON: documento, archivo y página
    sello_huella = Column(String(64), nullable=True)
    sello_en = Column(DateTime(timezone=True), nullable=True)

    creado_en = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_concepto_glosa", "glosa_id", "codigo_glosa"),
        Index("ix_concepto_oid", "oid_dgh"),
    )


class PlantillaRecord(Base):
    __tablename__ = "plantillas"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(200), nullable=False)
    codigo = Column(String(20))
    tipo = Column(String(50))
    eps = Column(String(200))
    plantilla = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    activa = Column(Integer, default=1)


class DictamenVersionRecord(Base):
    """Snapshot del dictamen cada vez que se refina/regenera.
    Permite ver el historial y restaurar una versión anterior."""

    __tablename__ = "dictamen_versiones"

    id = Column(Integer, primary_key=True, index=True)
    glosa_id = Column(Integer, ForeignKey("historial.id", ondelete="CASCADE"), index=True)
    dictamen_html = Column(Text, nullable=False)
    accion = Column(String(50))  # CREAR | REFINAR | REGENERAR | RESTAURAR
    mensaje_refinar = Column(Text)  # instrucción cuando fue REFINAR
    autor_email = Column(String(200))
    creado_en = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("ix_dictamen_ver_glosa", "glosa_id", "creado_en"),)


class GlosaEliminadaRecord(Base):
    """Papelera: glosas eliminadas con soft-delete. Se pueden restaurar
    dentro de 30 días. Después se purgan permanentemente."""

    __tablename__ = "glosas_eliminadas"

    id = Column(Integer, primary_key=True, index=True)
    glosa_id_original = Column(Integer, index=True)
    snapshot_json = Column(Text, nullable=False)  # dump JSON del GlosaRecord
    # 12-11-2026: lo que la base borra junto con la glosa (conceptos, versiones
    # del escrito, comentarios, conciliación y sus adjuntos), para devolverlo al
    # restaurar. Puede pesar: solo se lee cuando se restaura (`deferred`), no al
    # listar la papelera. La arma y la lee `app/services/papelera.py`.
    colgaba_json = deferred(Column(Text, nullable=True))
    eliminado_por = Column(String(200))
    eliminado_en = Column(DateTime(timezone=True), server_default=func.now())
    motivo = Column(String(300))


class PushSubscriptionRecord(Base):
    """Suscripciones Web Push por usuario (para notificaciones al navegador)."""

    __tablename__ = "push_subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    usuario_email = Column(String(200), index=True)
    endpoint = Column(Text, nullable=False, unique=True)
    p256dh = Column(Text, nullable=False)
    auth = Column(Text, nullable=False)
    user_agent = Column(String(500))
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    ultima_usada_en = Column(DateTime(timezone=True))


class AdjuntoConciliacionRecord(Base):
    """Screenshots/evidencia adjunta a una conciliación."""

    __tablename__ = "adjuntos_conciliacion"

    id = Column(Integer, primary_key=True, index=True)
    conciliacion_id = Column(
        Integer, ForeignKey("conciliaciones.id", ondelete="CASCADE"), index=True
    )
    nombre = Column(String(300))
    mime_type = Column(String(100))
    tamano_bytes = Column(Integer)
    contenido_b64 = Column(Text, nullable=False)  # base64 del archivo
    subido_por = Column(String(200))
    subido_en = Column(DateTime(timezone=True), server_default=func.now())


class ComentarioGlosaRecord(Base):
    """Hilo de comentarios por glosa para discusión interna del equipo."""

    __tablename__ = "comentarios_glosa"

    id = Column(Integer, primary_key=True, index=True)
    glosa_id = Column(Integer, ForeignKey("historial.id", ondelete="CASCADE"), index=True)
    autor_email = Column(String(200), index=True)
    autor_nombre = Column(String(200))
    autor_rol = Column(String(50))
    texto = Column(Text, nullable=False)
    mencion = Column(String(200))  # email de quien se menciona con @
    resuelto = Column(Integer, default=0)
    resuelto_por = Column(String(200))
    resuelto_en = Column(DateTime(timezone=True))
    creado_en = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("ix_comentarios_glosa", "glosa_id", "creado_en"),)


class SoporteMesaRecord(Base):
    """Un soporte que el auditor sube DESDE la mesa, en plena audiencia.

    Va aparte del indexador del hospital a propósito. Aquel recorre el share
    y solo LEE lo que ya estaba archivado; su índice se reconstruye entero
    cada tantas horas, así que un archivo que se meta ahí a mano puede
    desaparecer en la siguiente pasada. Lo que se sube en una mesa es
    evidencia de esa mesa y no se puede perder: queda registrada con quién la
    subió y cuándo, que es lo que después se cita en el acta.

    EL ARCHIVO VA A DISCO, NO A LA BASE. Los escaneos que maneja cartera
    pesan entre 25 y 40 MB. Guardarlos como base64 en SQLite los inflaba un
    33% y, peor, obligaba a cargarlos enteros en memoria para cualquier cosa
    —hasta para LISTARLOS—. El contenedor del hospital corre con 640 MB de
    tope y el compose ya documenta que el OOM killer mató procesos antes:
    listar diez soportes de 40 MB lo habría tumbado en plena audiencia.
    Ahora solo se guardan los datos del archivo, y el archivo vive en
    `/data/soportes_mesa/`, en el mismo volumen persistente que la base.

    Se guarda por FACTURA, no por renglón: una factura con doce glosas
    comparte sus soportes, y obligar a subir el mismo PDF doce veces en una
    audiencia es tiempo que no hay.
    """

    __tablename__ = "soportes_mesa"

    id = Column(Integer, primary_key=True, index=True)
    mesa_id = Column(Integer, ForeignKey("mesas_conciliacion.id", ondelete="CASCADE"), index=True)
    # Sin `index=True` acá: el índice compuesto de abajo ya cubre la búsqueda
    # que de verdad se hace (los soportes de UNA factura de UNA mesa), y dos
    # índices sobre lo mismo solo cuestan escrituras.
    factura = Column(String(50))
    nombre = Column(String(300))
    mime_type = Column(String(100))
    tamano_bytes = Column(Integer)
    # Dónde quedó el archivo, relativo a la carpeta de soportes de mesa.
    ruta_relativa = Column(String(400))
    # Para saber si el archivo se dañó o alguien lo cambió por fuera. Un
    # soporte alterado no sirve como evidencia, y peor: engaña.
    sha256 = Column(String(64))
    # Los soportes subidos ANTES de pasar a disco (08-09-2026) viven acá.
    # Se siguen leyendo para no perder nada de lo ya cargado; los nuevos
    # nunca lo usan.
    contenido_b64 = Column(Text)
    nota = Column(String(500))  # para qué sirve este soporte, en la mesa
    subido_por = Column(String(200))
    subido_en = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("ix_soportes_mesa_por_factura", "mesa_id", "factura"),)


class PlantillaGoldRecord(Base):
    """Argumentos técnico-jurídicos que ganaron (EPS levantó la glosa).

    Se usan como few-shot examples al llamar a la IA para nuevas glosas
    del mismo (EPS, código) — mejoran calidad con el tiempo.
    """

    __tablename__ = "plantillas_gold"

    id = Column(Integer, primary_key=True, index=True)
    eps = Column(String(200), index=True)
    codigo_glosa = Column(String(20), index=True)
    tipo = Column(String(50))
    titulo = Column(String(200))
    argumento = Column(Text, nullable=False)
    glosa_origen_id = Column(Integer)  # ID de GlosaRecord que ganó
    valor_recuperado = Column(Float, default=0.0)
    usos = Column(Integer, default=0)
    creado_por = Column(String(200))
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    ultima_uso_en = Column(DateTime(timezone=True))
    notas = Column(Text)
    activa = Column(Integer, default=1)

    __table_args__ = (Index("ix_plantilla_gold_lookup", "eps", "codigo_glosa", "activa"),)


class ContratoRecord(Base):
    __tablename__ = "contratos"
    eps = Column(String, primary_key=True, index=True)
    detalles = Column(String)
    # Ruta absoluta al PDF del contrato vigente (en /data/contratos/...).
    # Se sobreescribe cuando se sube uno nuevo — solo guardamos el vigente.
    pdf_path = Column(String(500), nullable=True)
    pdf_subido_en = Column(DateTime(timezone=True), nullable=True)

    # Metadatos enriquecidos para argumentación contractual de alto nivel
    # (auditoría 10-jun-2026: la "otra IA" cita NIT, número de proceso SECOP,
    # fecha exacta, plazo y anexos específicos — el sistema HUS no los tenía
    # disponibles para el prompt y producía dictámenes genéricos).
    # Se llenan al parsear el PDF del contrato o al cargarlo desde el panel
    # admin. Todos opcionales — el inyector degrada elegantemente si faltan.
    numero_contrato = Column(String(120), nullable=True)
    nit_eps = Column(String(40), nullable=True)
    nit_ips = Column(String(40), nullable=True)
    razon_social_eps = Column(String(300), nullable=True)
    razon_social_ips = Column(String(300), nullable=True)
    numero_proceso_secop = Column(String(120), nullable=True)
    secop_url = Column(String(500), nullable=True)
    fecha_suscripcion = Column(DateTime(timezone=True), nullable=True)
    fecha_inicio = Column(DateTime(timezone=True), nullable=True)
    fecha_fin = Column(DateTime(timezone=True), nullable=True)
    objeto_contractual = Column(Text, nullable=True)
    anexos_descripcion = Column(Text, nullable=True)  # JSON: lista de anexos
    modalidades_tarifarias = Column(
        Text, nullable=True
    )  # JSON: ["TARIFA PROPIA ESE", "SOAT UVB", ...]


class ContratoShareConfirmadoRecord(Base):
    """Un documento del share que el coordinador confirmó como contrato, otrosí
    o tarifario vigente de un pagador (MG-13, 26-10-2026).

    El motor solo PROPONE cuál es (app/services/contratos_share.py); hasta que
    alguien lo confirma, ese documento no entra al dictamen. Quitar una
    confirmación no borra el renglón: queda con activo=0, para saber quién y
    cuándo lo había confirmado.
    """

    __tablename__ = "contratos_share_confirmados"

    id = Column(Integer, primary_key=True)
    pagador = Column(String(120), nullable=False, index=True)
    rol = Column(String(20), nullable=False)  # contrato | otrosi | tarifario
    ruta_relativa = Column(String(600), nullable=False)
    nombre = Column(String(300), nullable=False)
    confirmado_por = Column(String(200), nullable=False)
    confirmado_en = Column(DateTime(timezone=True), server_default=func.now())
    activo = Column(Integer, default=1, nullable=False)
    quitado_por = Column(String(200), nullable=True)
    quitado_en = Column(DateTime(timezone=True), nullable=True)

    # Un documento no puede estar confirmado dos veces a la vez para el mismo
    # papel: un doble clic dejaba dos filas activas y «Quitar» quitaba una sola
    # (revisión en contra del 26-10). Las quitadas sí se repiten.
    __table_args__ = (
        Index(
            "ux_contrato_share_activo",
            "pagador",
            "rol",
            "ruta_relativa",
            unique=True,
            sqlite_where=text("activo = 1"),
            postgresql_where=text("activo = 1"),
        ),
    )


class ClausulaContrato(Base):
    """Cláusulas extraídas del PDF del contrato de cada EPS.

    El motor de glosas las inyecta como contexto al prompt IA cuando
    analiza una glosa de la EPS correspondiente. Permite que el dictamen
    cite literalmente la cláusula contractual aplicable, lo que hace la
    defensa mucho más fuerte (la EPS firmó el documento del que se cita).

    El campo `tema` matchea con `codigo_glosa[:2]` (ej: TA, SO, AU, CO,
    NN, FA) para filtrar solo cláusulas relevantes al tipo de objeción.
    """

    __tablename__ = "clausulas_contrato"

    id = Column(Integer, primary_key=True, index=True)
    eps = Column(
        String, ForeignKey("contratos.eps", ondelete="CASCADE"), index=True, nullable=False
    )
    numero_clausula = Column(String(80))
    tema = Column(String(20), index=True)
    titulo = Column(String(300))
    texto_literal = Column(Text)
    pagina = Column(Integer, nullable=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now())


class UsuarioRecord(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String)
    email = Column(String, unique=True, index=True)
    password_hash = Column(String)
    rol = Column(String(50), default=ROL_AUDITOR)
    activo = Column(Integer, default=1)
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    # 2FA TOTP (obligatorio para SUPER_ADMIN cuando está configurado)
    totp_secret = Column(String(64))
    totp_activo = Column(Integer, default=0)
    # Forzar cambio de password en primer login (1=debe cambiar, 0=ok)
    must_change_password = Column(Integer, default=0, nullable=False, server_default="0")
    # Timestamp del último cambio de password (para auditoría)
    password_changed_at = Column(DateTime(timezone=True))
    # 07-12-2026 (Fase 3.3 de la auditoría de Yesid): la «vuelta» de las sesiones de la
    # cuenta. Cada token de entrada lleva la vuelta con que se emitió (`ses`); cerrar
    # sesión o cambiar la clave la sube, y todos los tokens anteriores dejan de servir
    # (`app/auth.py`, `token_sigue_vigente`). Antes, cerrar sesión solo borraba el token
    # del navegador, y cambiar la clave no botaba las sesiones abiertas.
    version_de_sesion = Column(Integer, default=0, nullable=False, server_default="0")
    # 01-12-2026 (PN-96): cuándo pidió una clave nueva con «¿Olvidó su clave?»
    # de la entrada. Lo ve administración en Usuarios; se borra al ponerle o
    # cambiar la clave (app/services/clave_olvidada.py).
    clave_pedida_en = Column(DateTime(timezone=True), nullable=True)
    # Equipo al que pertenece el usuario (para compartir bandeja entre varios
    # correos del mismo equipo, ej. EQUIPO_ASEGURADORAS con 4 emails). Si
    # está seteado, las vistas "Mis glosas" e "Historial" agrupan por equipo.
    equipo = Column(String(50), index=True, nullable=True)
    # RustDesk ID — para acceso remoto a la PC del gestor desde la UI
    # admin. El usuario configura el ID de su instalación RustDesk
    # (ej. "123456789") y un coordinador puede tomar control vía link
    # rustdesk://?id=XXX. Opcional, no afecta nada si está vacío.
    rustdesk_id = Column(String(40), nullable=True)
    # Etiqueta libre para el equipo (ej. "PC HUS oficina 3", "Laptop casa")
    rustdesk_etiqueta = Column(String(120), nullable=True)
    # Delegación temporal (vacaciones / licencia). Si vacaciones_desde
    # <= ahora <= vacaciones_hasta y delega_a_email está seteado, las
    # asignaciones automáticas se redirigen al delegado y la UI marca
    # el badge "Vacaciones" en perfil/cards.
    vacaciones_desde = Column(DateTime(timezone=True), nullable=True)
    vacaciones_hasta = Column(DateTime(timezone=True), nullable=True)
    delega_a_email = Column(String(200), nullable=True)
    vacaciones_motivo = Column(String(200), nullable=True)


class AuditLogRecord(Base):
    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    usuario_email = Column(String(200), index=True)
    usuario_rol = Column(String(50))
    accion = Column(String(100))
    tabla = Column(String(100))
    registro_id = Column(Integer, nullable=True)
    campo = Column(String(100), nullable=True)
    valor_anterior = Column(Text, nullable=True)
    valor_nuevo = Column(Text, nullable=True)
    detalle = Column(Text, nullable=True)
    ip = Column(String(50), nullable=True)

    __table_args__ = (Index("ix_audit_usuario_fecha", "usuario_email", "timestamp"),)


class ConciliacionRecord(Base):
    __tablename__ = "conciliaciones"

    id = Column(Integer, primary_key=True, index=True)
    glosa_id = Column(Integer, ForeignKey("historial.id", ondelete="CASCADE"), index=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    creado_por = Column(String(200))
    fecha_audiencia = Column(DateTime(timezone=True))
    lugar = Column(String(300))
    participantes_hus = Column(Text)
    participantes_eps = Column(Text)
    resultado = Column(String(50))
    valor_conciliado = Column(Float, default=0.0)
    observaciones = Column(Text)
    siguiente_paso = Column(String(200))
    acta_numero = Column(String(100))

    # Trazabilidad bilateral (ciclo completo con EPS)
    contra_respuesta_eps = Column(Text)  # Texto de la respuesta de la EPS antes de conciliar
    fecha_contra_respuesta_eps = Column(DateTime(timezone=True))
    postura_hus = Column(Text)  # Posición final de HUS para la audiencia
    fecha_acta = Column(DateTime(timezone=True))  # Fecha en que se firmó el acta
    valor_ratificado_hus = Column(Float, default=0.0)  # Valor que HUS defendió
    estado_bilateral = Column(String(40), default="PROGRAMADA")
    # Estados: PROGRAMADA → EPS_RESPONDIO → AUDIENCIA_REALIZADA → ACTA_FIRMADA → CERRADA

    __table_args__ = (Index("ix_conciliacion_glosa", "glosa_id"),)


class TarifaContratadaRecord(Base):
    """Catálogo de tarifas pactadas por contrato con cada EPS.

    Carga masiva por CSV desde el panel admin /tarifas. El motor de glosas
    consulta esta tabla cuando una glosa es por TARIFAS (TA*) para decidir
    si el valor facturado coincide con lo pactado. Si coincide → glosa
    no procede. Si hay diferencia → evaluar.

    No aplica a aseguradoras SOAT (Mundial, Bolívar, etc) ni a EPS sin
    contrato (Sanitas, etc); esas siguen con lógica actual.
    """

    __tablename__ = "tarifas_contratadas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    eps = Column(String(200), nullable=False, index=True)  # Ej: "FAMISANAR EPS"
    contrato_numero = Column(String(100))  # Ej: "S-13-1-03-1-04958"
    codigo_cups = Column(String(30), nullable=False, index=True)  # Ej: "890202" / "FMQ6296"
    # Ronda 45: código interno IPS (ej. '39147B-18' del HUS) para que cuando
    # la EPS glose con el código viejo podamos homologarlo al CUPS oficial
    # (Res. 2641/2025). El parser Excel llena este campo cuando hay columna
    # 'CODIGO IPS'/'CODIGO PROPIO'.
    codigo_ips = Column(String(30), index=True)
    descripcion = Column(Text)  # "CONSULTA DE PRIMERA VEZ..."
    valor_pactado = Column(Float, nullable=False, default=0.0)  # COP (solo tipo VALOR_FIJO)
    modalidad = Column(
        String(80)
    )  # "SOAT UVB VIGENTE" / "MEDICAMENTOS" / "SUMINISTROS CARDIOVASCULAR"
    # Tipo de tarifa: VALOR_FIJO (medicamentos/suministros) | SOAT_PORCENTAJE (servicios CUPS pactados como % sobre SOAT)
    tipo_tarifa = Column(String(30), nullable=False, default="VALOR_FIJO", index=True)
    # Factor de ajuste sobre SOAT vigente. Solo aplica si tipo_tarifa=SOAT_PORCENTAJE.
    # Ej: -5 → SOAT × 0.95; 0 → SOAT plano; +10 → SOAT × 1.10
    factor_ajuste = Column(Float, default=0.0)
    fuente_archivo = Column(String(300))  # "famisanar_2026.xlsx"
    vigencia_desde = Column(DateTime(timezone=True))
    vigencia_hasta = Column(DateTime(timezone=True))
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    creado_por = Column(String(200))  # email del COORDINADOR/SUPER_ADMIN
    activa = Column(Integer, default=1, nullable=False)  # 1=activa, 0=archivada

    __table_args__ = (Index("ix_tarifa_eps_cups", "eps", "codigo_cups", "activa"),)


class AICacheRecord(Base):
    """Caché persistente de respuestas de IA (Groq / Anthropic).

    Evita pagar tokens dos veces por el mismo análisis (mismo EPS + código +
    system + user prompt). Sobrevive a reinicios/deploys de Render.

    Estrategia:
      - Clave SHA256 calculada sobre (primary_ai|modelo|eps|codigo|system|user)
      - TTL por defecto 30 días (se purga al acceder si creado_en + 30d < now)
      - hit_count: cuántas veces se reutilizó esta respuesta (métrica ahorro)
    """

    __tablename__ = "ai_cache"

    id = Column(Integer, primary_key=True, autoincrement=True)
    clave = Column(String(64), unique=True, nullable=False, index=True)  # SHA256 hex
    modelo = Column(String(80))  # "groq/llama-3.3..." | "anthropic/..."
    respuesta = Column(Text, nullable=False)
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    ultimo_hit = Column(DateTime(timezone=True), server_default=func.now())
    hit_count = Column(Integer, default=0, nullable=False)

    __table_args__ = (Index("ix_aicache_clave_creado", "clave", "creado_en"),)


class AICallRecord(Base):
    """Historial de cada llamada a Anthropic / Groq con métricas (R55 P2).

    Permite calcular costo total del día/semana/mes, latencia p50/p95,
    cache hit rate efectivo, identificar glosas que dispararon Opus por
    error, etc. — sin depender de parsear logs externos.

    Granularidad: 1 fila por call al LLM. En una glosa puede haber
    múltiples filas (LLM principal + retry + check riesgo). El campo
    glosa_id (nullable) permite trazar de vuelta cuando aplica.
    """

    __tablename__ = "ai_calls"

    id = Column(Integer, primary_key=True, autoincrement=True)
    proveedor = Column(String(20), nullable=False)  # 'anthropic' | 'groq'
    modelo = Column(String(80), nullable=False)  # 'claude-sonnet-4-6' | 'llama-3.3-70b'
    latency_ms = Column(Integer, default=0, nullable=False)
    input_tokens = Column(Integer, default=0, nullable=False)
    cache_creation_input_tokens = Column(Integer, default=0, nullable=False)
    cache_read_input_tokens = Column(Integer, default=0, nullable=False)
    output_tokens = Column(Integer, default=0, nullable=False)
    # Costo USD almacenado pre-calculado (Float es suficiente — los valores
    # típicos están entre $0.0001 y $0.10 por call).
    cost_usd = Column(Float, default=0.0, nullable=False)
    # Trazabilidad opcional
    glosa_id = Column(Integer, nullable=True, index=True)
    user_email = Column(String(200), nullable=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    __table_args__ = (Index("ix_aicalls_proveedor_creado", "proveedor", "creado_en"),)


class TareaDiariaRecord(Base):
    """Checklist de tareas diarias del gestor.

    Independiente del motor de glosas: cada usuario gestiona su
    propia lista (responder glosa X, preparar informe, ir a la
    reunión, etc.). El día al que pertenece la tarea se guarda
    en `fecha_para` para poder filtrar "lo de hoy".
    """

    __tablename__ = "tareas_diarias"

    id = Column(Integer, primary_key=True, autoincrement=True)
    usuario_email = Column(String(200), nullable=False, index=True)
    titulo = Column(String(200), nullable=False)
    descripcion = Column(Text, nullable=True)
    # ALTA | MEDIA | BAJA
    prioridad = Column(String(10), default="MEDIA", nullable=False)
    # Fecha lógica (ISO date, el día al que pertenece la tarea).
    # Sin time-zone: es local, lo que importa es "hoy/mañana".
    fecha_para = Column(String(10), nullable=False, index=True)
    completada = Column(Integer, default=0, nullable=False, index=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    completada_en = Column(DateTime(timezone=True), nullable=True)
    # Vínculo opcional con una glosa (si la tarea es "responder GLS-...")
    glosa_id = Column(Integer, nullable=True)


class SugerenciaRecord(Base):
    """R369: feedback in-app de gestores (bugs, ideas, mejoras).

    Tabla simple para que cualquier usuario reporte fallos o
    sugerencias sin salir del sistema. Admin puede triagear
    desde /admin/sugerencias.
    """

    __tablename__ = "sugerencias"

    id = Column(Integer, primary_key=True, autoincrement=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    autor_email = Column(String(200), index=True)
    autor_nombre = Column(String(200), nullable=True)
    autor_rol = Column(String(50), nullable=True)
    # tipo: BUG | IDEA | MEJORA | OTRO
    tipo = Column(String(20), default="OTRO", nullable=False, index=True)
    titulo = Column(String(200), nullable=False)
    descripcion = Column(Text, nullable=False)
    # Contexto opcional (página visitada, glosa relacionada)
    pagina = Column(String(120), nullable=True)
    glosa_id = Column(Integer, nullable=True)
    # Estado del triage por admin
    estado = Column(String(20), default="ABIERTA", nullable=False, index=True)
    # ABIERTA | EN_REVISION | RESUELTA | DESCARTADA | VERIFICADA
    resuelto_en = Column(DateTime(timezone=True), nullable=True)
    resuelto_por = Column(String(200), nullable=True)
    nota_admin = Column(Text, nullable=True)
    # 06-11-2026, la entrada única (`app/services/buzon.py`). Yesid: «Cada bot
    # debe poder reportar sus hallazgos utilizando una estructura común» y «No
    # quiero 30 incidencias separadas cuando todas tienen una misma causa
    # raíz». Una incidencia (tipo INCIDENCIA, origen BOT) es UN grupo: la misma
    # regla en la misma entidad. `huella` la identifica entre corridas, y
    # `detalle_json` trae cada factura con su evidencia. Lo que reporta una
    # persona (BUG, IDEA…) sigue igual y deja estos campos vacíos. Las columnas
    # se agregan solas a una base vieja (`app/main.py`, lista de migraciones).
    origen = Column(String(20), nullable=True)  # HUMANO | BOT
    categoria = Column(String(20), nullable=True)  # ARCHIVO | HUMANA | CODIGO
    gravedad = Column(String(10), nullable=True)  # ALTA | MEDIA | BAJA
    entidad = Column(String(200), nullable=True)
    factura = Column(String(50), nullable=True)  # solo si es una sola
    proceso_id = Column(Integer, nullable=True)  # el último que la vio
    bot = Column(String(80), nullable=True)  # quién la detectó
    regla = Column(String(60), nullable=True)
    huella = Column(String(40), nullable=True, index=True)
    ocurrencias = Column(Integer, default=1)
    detalle_json = Column(Text, nullable=True)
    recomendacion = Column(Text, nullable=True)
    ultima_vez = Column(DateTime(timezone=True), nullable=True)
    verificado_en = Column(DateTime(timezone=True), nullable=True)
    # 1 = tarea técnica de mejora (Yesid: «pasar de una incidencia a una tarea
    # técnica de mejora, con seguimiento de su solución y verificación»).
    # Entero y no booleano: así la columna se agrega igual en SQLite y Postgres.
    es_tarea = Column(Integer, default=0)


class EnvioCorreoRecord(Base):
    """Cada intento de envío de correo del motor (20-08-2026).

    POR QUÉ EXISTE. Yesid configuró el correo y preguntó: «¿cómo miro eso
    acá?». Hasta ahora no se podía: cada correo salía y no quedaba ni rastro
    en el portal. Para saber si algo se había enviado había que entrar a la
    bandeja de Gmail de la cuenta que envía, que es justo lo que un auditor
    no debería tener que hacer.

    OJO CON LO QUE ESTO SIGNIFICA, que no es poco: acá queda si el servidor de
    correo ACEPTÓ el mensaje. Que después LLEGUE al buzón del gestor es otra
    cosa — si la dirección no existe, el rebote llega minutos más tarde a la
    cuenta que envía y NO se ve desde acá. Esa distinción se dice en pantalla:
    prometer entrega sería mentir.
    """

    __tablename__ = "envios_correo"

    id = Column(Integer, primary_key=True, index=True)
    destinatario = Column(String(200), index=True, nullable=False)
    asunto = Column(String(300), nullable=True)
    # De dónde salió: "recepcion", "prueba", "alertas", "excel-recepcion"…
    contexto = Column(String(60), index=True, nullable=True)
    aceptado = Column(Boolean, default=False, nullable=False)
    error = Column(Text, nullable=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class ProcesoEntradaRecord(Base):
    """Un archivo subido a la entrada única (06-11-2026).

    Yesid: «Quiero que cada proceso tenga un identificador único y un historial.
    Debemos poder conocer: quién cargó el Excel, qué archivo se procesó, qué bots
    se ejecutaron, qué reglas se aplicaron, qué errores aparecieron, qué
    decisiones se tomaron, quién autorizó…». Aquí van el quién, el qué y el
    resultado. El historial paso a paso va en `audit_log` (tabla
    «procesos_entrada», `registro_id` = este id): se reutiliza el registro de
    auditoría del motor en vez de inventar otro. Se guarda la huella del archivo
    (SHA-256) para saber si dos procesos leyeron el mismo, y desde la entrega 2 el
    archivo mismo, en `data/entrada_unica/libros` (los últimos 50): el robot de
    MUTUAL lo baja para la revisión previa.
    """

    __tablename__ = "procesos_entrada"

    id = Column(Integer, primary_key=True, index=True)
    codigo = Column(String(40), unique=True, index=True, nullable=False)  # PRC-…
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    usuario_email = Column(String(200), index=True, nullable=False)
    usuario_nombre = Column(String(200), nullable=True)
    usuario_rol = Column(String(50), nullable=True)
    archivo_nombre = Column(String(300), nullable=False)
    archivo_sha256 = Column(String(64), index=True, nullable=False)
    archivo_bytes = Column(Integer, default=0)
    tipo_archivo = Column(String(40), nullable=True)
    # EN_CURSO | TERMINADO | ERROR (INTERRUMPIDO se dice al leer: ver
    # app/services/procesos_entrada.py)
    estado = Column(String(20), default="EN_CURSO", index=True, nullable=False)
    paso_actual = Column(String(200), nullable=True)
    resumen_json = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    terminado_en = Column(DateTime(timezone=True), nullable=True)
    duracion_s = Column(Float, nullable=True)
    # 17-11-2026 (Yesid: «quiero aca colocar la opcion de poder quitar lo que se
    # ha subido y que los gestores no puedan ver esta opcion»). El proceso que
    # coordinación quita de la lista NO se borra: queda con quién, cuándo y por
    # qué, sigue en el historial y se puede devolver.
    quitado_en = Column(DateTime(timezone=True), nullable=True)
    quitado_por = Column(String(200), nullable=True)
    quitado_motivo = Column(String(300), nullable=True)


class EnvioFacturaRecord(Base):
    """Cómo va cada factura en el portal de su entidad (06-11-2026, entrega 2).

    Yesid: el sistema debe distinguir «Preparado, En revisión, Pendiente de
    autorización, En ejecución, Enviado, Enviado parcialmente, Bloqueado por el
    portal, Error, Pendiente de comprobación», y «No declares enviada una factura
    sin evidencia verificable». Una fila por factura con su estado de hoy; la
    historia de cada cambio va en `audit_log` (tabla «envios_factura»). La llenan
    la cola de bots (al encolar y al terminar) y lo que el robot le dice al motor
    (`app/services/envios_factura.py`). Por ahora, el robot de MUTUAL SER.
    """

    __tablename__ = "envios_factura"

    id = Column(Integer, primary_key=True, index=True)
    entidad = Column(String(200), index=True, nullable=False)
    factura = Column(String(40), unique=True, index=True, nullable=False)
    estado = Column(String(40), index=True, nullable=False)
    # Cómo estaba antes de que la cola la tomara (para volver ahí si se cancela).
    estado_anterior = Column(String(40), nullable=True)
    explicacion = Column(Text, nullable=True)
    detalle = Column(Text, nullable=True)  # lo que dijo el robot
    bot_id = Column(String(80), nullable=True)
    trabajo_id = Column(Integer, index=True, nullable=True)
    # 1 mientras el trabajo de la cola no ha dicho cómo le fue a esta factura.
    en_curso = Column(Integer, default=0, nullable=False)
    proceso_id = Column(Integer, index=True, nullable=True)
    glosas = Column(Integer, default=0)
    llenadas = Column(Integer, default=0)
    bloqueadas = Column(Integer, default=0)
    valor = Column(Float, default=0.0)
    evidencia_json = Column(Text, nullable=True)  # las rutas en el PC
    evidencia_archivo = Column(String(500), nullable=True)  # la copia en el motor
    enviada_en = Column(DateTime(timezone=True), nullable=True)  # con el aviso del portal
    autorizado_por = Column(String(200), nullable=True)
    autorizado_en = Column(DateTime(timezone=True), nullable=True)
    sin_nota_de_ajuste = Column(Integer, default=0)
    sin_nota_json = Column(Text, nullable=True)  # usuario de Windows y hora, del robot
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    actualizado_en = Column(DateTime(timezone=True), nullable=True)


class LoteImportacionRecord(Base):
    """Histórico de lotes de Importación Masiva (IM Fase 1.3).

    Cada lote del flujo /glosas/importar-masiva genera 1 registro.
    Permite:
      - Tracking en vivo del progreso (polling /lote/{id}/status)
      - Historial paginado /lotes
      - Forensia ("¿quién subió este lote, cuántas glosas creó?")
      - Auditoría SuperSalud (compliance Habeas Data)
    """

    __tablename__ = "lotes_importacion"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(String(40), index=True, nullable=False, unique=True)
    usuario_email = Column(String(200), index=True, nullable=False)
    total_filas = Column(Integer, default=0, nullable=False)
    procesadas = Column(Integer, default=0, nullable=False)
    exitosas = Column(Integer, default=0, nullable=False)
    fallidas = Column(Integer, default=0, nullable=False)
    costo_estimado_usd = Column(Float, default=0.0)
    costo_real_usd = Column(Float, default=0.0)  # se actualiza por fila
    estado = Column(String(20), default="PROCESANDO", index=True)
    # PROCESANDO | COMPLETO | CANCELADO | ERROR
    iniciado_en = Column(DateTime(timezone=True), server_default=func.now())
    terminado_en = Column(DateTime(timezone=True), nullable=True)
    # JSON serializado: {eps: count}
    eps_detectadas = Column(Text, nullable=True)
    # Lista de IDs de glosas creadas (JSON array)
    glosas_creadas_ids = Column(Text, nullable=True)
    # Hash sha256 del texto_excel — para detectar lotes duplicados
    texto_hash = Column(String(64), index=True, nullable=True)
    # Si gestor_asignado_id != NULL, las glosas se asignan a ese usuario
    gestor_asignado_id = Column(Integer, nullable=True, index=True)
    # Errores por fila (JSON array de {fila, error}) — capped a 100
    errores = Column(Text, nullable=True)


class ImportacionRecepcionRecord(Base):
    """Histórico de importaciones de recepción (Excel subido por el
    equipo de recepción vía /glosas/importar-recepcion).

    Guarda la ruta al Excel original en disco (/data/recepcion) y los
    IDs de glosas creadas/actualizadas, para poder regenerar y descargar
    el Excel-respuesta anotado desde la app en cualquier momento — no
    solo cuando llega por correo. Sirve además de respaldo si el envío
    SMTP falla.
    """

    __tablename__ = "importaciones_recepcion"

    id = Column(Integer, primary_key=True, index=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    usuario_email = Column(String(200), index=True, nullable=False)
    archivo_nombre = Column(String(300), nullable=True)
    ruta_original = Column(String(500), nullable=True)
    total_glosas = Column(Integer, default=0, nullable=False)
    # JSON array con los IDs de glosas creadas/actualizadas del lote
    glosa_ids = Column(Text, nullable=True)
    estado = Column(String(20), default="LISTO", index=True)
    # LISTO | SIN_ARCHIVO | ERROR


class NotaPrivadaRecord(Base):
    """Notas privadas por glosa, una por gestor.

    Cada gestor puede dejar notas asociadas a una glosa que SOLO el
    ve. Util para recordatorios personales: "preguntar a Mario sobre
    esta", "esperar respuesta tecnica del Dr. Lopez", "pendiente
    confirmar dosis con HC".

    Diferente de ComentarioGlosaRecord (publico, todos los
    auditores ven). El indice unico (glosa_id + autor_email)
    asegura una sola nota por par.
    """

    __tablename__ = "notas_privadas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    glosa_id = Column(Integer, index=True, nullable=False)
    autor_email = Column(String(200), index=True, nullable=False)
    contenido = Column(Text, nullable=False)
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("ix_nota_privada_unico", "glosa_id", "autor_email", unique=True),)


class PresetFiltroRecord(Base):
    """Presets de filtros guardados por usuario para Mis Glosas /
    Historial. Permite que cada gestor configure sus filtros
    favoritos (EPS X + estado Y + ordenado por valor) y los reutilice
    con un click. Tambien soporta presets compartidos (visibilidad
    EQUIPO o GLOBAL) cuando un coordinador comparte un filtro util.
    """

    __tablename__ = "preset_filtros"

    id = Column(Integer, primary_key=True, autoincrement=True)
    usuario_email = Column(String(200), index=True, nullable=False)
    nombre = Column(String(80), nullable=False)
    # JSON serializado con los filtros: {eps, estado, valor_min,
    # valor_max, orden, etc.}. Sin esquema rigido — el frontend
    # serializa lo que necesita y el backend lo guarda como blob.
    filtros = Column(Text, nullable=False)
    # PRIVADO (solo el dueno) | EQUIPO (todos los del mismo equipo) |
    # GLOBAL (todos los usuarios). Default PRIVADO.
    visibilidad = Column(String(20), default="PRIVADO", nullable=False)
    icono = Column(String(8), nullable=True)  # emoji opcional
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    ultimo_uso = Column(DateTime(timezone=True), nullable=True)
    uso_count = Column(Integer, default=0, nullable=False)

    __table_args__ = (Index("ix_preset_usuario", "usuario_email", "creado_en"),)


class ComentarioThreadRecord(Base):
    """Comentarios threaded por seccion del dictamen.

    Cada comentario asociado a un (glosa_id, seccion). seccion es un
    label libre del frontend ("intro", "argumento", "conclusion") o
    un anchor de un parrafo especifico ("p:5"). parent_id permite
    respuestas anidadas estilo Linear/GitHub.
    """

    __tablename__ = "comentarios_thread"

    id = Column(Integer, primary_key=True, autoincrement=True)
    glosa_id = Column(Integer, index=True, nullable=False)
    seccion = Column(String(50), index=True, nullable=False)
    parent_id = Column(Integer, nullable=True, index=True)
    autor_email = Column(String(200), nullable=False)
    contenido = Column(Text, nullable=False)
    resuelto = Column(Integer, default=0, nullable=False)
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now())


class WebhookRecord(Base):
    """Webhooks salientes configurables. Cuando ocurre un evento
    cuyo nombre coincide con `eventos` (CSV), se envia un POST al
    `url` con el payload del evento. Util para integrar con Slack,
    Teams, n8n, Zapier, etc.

    Solo COORDINADOR/SUPER_ADMIN puede crear/borrar.
    """

    __tablename__ = "webhooks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nombre = Column(String(100), nullable=False)
    url = Column(String(800), nullable=False)
    secret = Column(String(64), nullable=True)  # HMAC firma opcional
    eventos = Column(String(500), nullable=False)  # CSV: "DECISION_EPS,CREAR,..."
    activo = Column(Integer, default=1, nullable=False)
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    creado_por = Column(String(200))
    ultimo_disparo = Column(DateTime(timezone=True), nullable=True)
    ultimo_status = Column(String(20), nullable=True)
    disparos_total = Column(Integer, default=0, nullable=False)
    disparos_fallidos = Column(Integer, default=0, nullable=False)


class ChatConversacionRecord(Base):
    """Conversacion del Asistente Maestro IA (chat persistente).

    Cada usuario tiene N conversaciones, cada una con M mensajes.
    Sirve para volver a una sesion anterior y continuar el contexto.
    """

    __tablename__ = "chat_conversaciones"

    id = Column(Integer, primary_key=True, autoincrement=True)
    usuario_email = Column(String(200), index=True, nullable=False)
    titulo = Column(String(200), nullable=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    ultimo_mensaje_en = Column(DateTime(timezone=True), server_default=func.now())
    archivado = Column(Integer, default=0, nullable=False)


class ChatMensajeRecord(Base):
    """Mensaje individual de una conversacion. Rol = user|assistant."""

    __tablename__ = "chat_mensajes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    conversacion_id = Column(Integer, index=True, nullable=False)
    rol = Column(String(20), nullable=False)  # user | assistant | tool_use | tool_result
    contenido = Column(Text, nullable=False)
    metadata_json = Column(Text, nullable=True)  # tool_use info, tokens, etc
    creado_en = Column(DateTime(timezone=True), server_default=func.now())


class SnippetRecord(Base):
    """Snippets / abreviaciones expandibles del usuario.

    Cada gestor define atajos como '/ratif' -> texto fijo de 200
    palabras. Al escribir el atajo en cualquier textarea grande
    (con clase .snippet-enabled), se expande automaticamente.

    Visibilidad similar a presets: PRIVADO (default) | EQUIPO | GLOBAL.
    Los GLOBAL los crea el coordinador y todos los usan (plantillas
    institucionales).
    """

    __tablename__ = "snippets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    usuario_email = Column(String(200), index=True, nullable=False)
    atajo = Column(String(50), nullable=False)
    contenido = Column(Text, nullable=False)
    descripcion = Column(String(200), nullable=True)
    visibilidad = Column(String(20), default="PRIVADO", nullable=False)
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    uso_count = Column(Integer, default=0, nullable=False)
    ultimo_uso = Column(DateTime(timezone=True), nullable=True)


class RutaFacturaRecord(Base):
    """Mapeo factura HUS -> ruta de la carpeta de soportes en el share
    local del HUS (ej. Y:\\FEBRERO 2026 - SOPORTES RADICACION CARPETA
    2\\DISPENSARIO\\VANESSA\\ENV-221979-C\\HUS466775).

    El gestor sube un CSV/XLSX con dos columnas (factura, ruta) y la
    UI consulta esta tabla cuando va a auditar una factura. El
    browser del gestor (que SI tiene visibilidad de Y:) descarga los
    PDFs del servidor HTTP local y los sube al motor para auditarlos
    con Claude.

    El motor en cloud no necesita acceso al share — solo necesita el
    string de la ruta para que el frontend pueda construir la URL.
    """

    __tablename__ = "rutas_factura"

    factura_hus = Column(String(50), primary_key=True)
    ruta_carpeta = Column(String(800), nullable=False)
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now())
    importado_por = Column(String(200), nullable=True)
    # Metadatos extra opcionales (eps, mes, ambiente) deserializados de
    # las columnas de la fuente original. JSON blob.
    meta = Column(Text, nullable=True)


class QualityGateRunRecord(Base):
    """Registro de cada ejecución del Quality Gate.

    Plan de Transformación Ola 1 — observabilidad del pipeline determinístico.
    Cada vez que el orchestrator procesa un dictamen, se guarda una fila aquí
    para que el coordinador pueda ver métricas reales:
      - tasa de aprobación
      - cuántas regeneraciones se necesitan en promedio
      - qué modelo aprueba más
      - razones de rechazo más comunes
    """

    __tablename__ = "quality_gate_runs"

    id = Column(Integer, primary_key=True, index=True)
    # NOTA: GlosaRecord usa __tablename__ "historial" — no agregamos FK para
    # evitar problemas de orden de creación en tests. Soft-link por id.
    glosa_id = Column(Integer, nullable=True, index=True)
    estado = Column(String(30), nullable=False, index=True)
    # APROBADO | RECHAZADO_PRE | ESCALAR_HUMANO | PENDIENTE
    score_final = Column(Integer, default=0)
    modelo_final = Column(String(40), nullable=True)
    n_intentos = Column(Integer, default=1)
    n_regeneraciones = Column(Integer, default=0)
    razones_rechazo = Column(Text, nullable=True)  # JSON blob
    pre_aprobado = Column(Integer, default=1)
    tiempo_ms = Column(Integer, nullable=True)
    eps = Column(String(120), nullable=True)
    codigo_glosa = Column(String(20), nullable=True, index=True)
    familia_codigo = Column(String(5), nullable=True)
    es_ratificacion = Column(Integer, default=0)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    creado_por = Column(String(200), nullable=True)


class EntidadCredencialRecord(Base):
    """Vault de credenciales de plataformas EPS/entidades (jun-2026).

    Importado del Excel maestro "RADICAR FACTURAS ENTIDADES" (hoja
    CONSOLIDADO). Cada entidad genera hasta 3 registros: uno por bloque
    (RADICACION | CARTERA | DEVOLUCIONES). Los campos sensibles
    (usuario, contraseña, teléfono, correo) se guardan SOLO cifrados
    con Fernet (app/services/credenciales_vault.py, clave en env
    CRED_VAULT_KEY) — nunca en claro. El link de la plataforma y los
    datos de contacto institucionales son públicos dentro del equipo
    y van en claro para que /credenciales/buscar funcione sin clave.
    """

    __tablename__ = "entidad_credenciales"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nit = Column(String(30), index=True, nullable=False)
    empresa = Column(String(300), index=True, nullable=False)
    bloque = Column(String(20), nullable=False)  # RADICACION | CARTERA | DEVOLUCIONES
    link_plataforma = Column(Text, nullable=True)  # no secreto
    usuario_cifrado = Column(Text, nullable=True)  # token Fernet
    password_cifrado = Column(Text, nullable=True)  # token Fernet
    telefono_cifrado = Column(Text, nullable=True)  # token Fernet
    correo_cifrado = Column(Text, nullable=True)  # token Fernet
    nombre_contacto = Column(String(300), nullable=True)
    cargo = Column(String(200), nullable=True)
    manual_radicacion = Column(Text, nullable=True)  # instrucciones, no secreto
    medio_contacto = Column(String(300), nullable=True)
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    actualizado_por = Column(String(200), nullable=True)

    __table_args__ = (
        # Clave de upsert del importador: una credencial por entidad y bloque.
        Index("ix_entidad_cred_nit_bloque", "nit", "bloque", unique=True),
    )


class CredencialAccesoLog(Base):
    """Auditoría de acceso al vault de credenciales.

    Cada IMPORTAR (carga del Excel) y cada REVELAR (descifrado de
    usuario/contraseña, con motivo obligatorio) deja fila aquí.
    LISTAR queda reservado para consumidores automáticos futuros
    (worker de radicación) — /buscar no lo registra para no inundar.
    """

    __tablename__ = "credencial_acceso_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    credencial_id = Column(Integer, index=True, nullable=True)  # NULL en IMPORTAR
    usuario_email = Column(String(200), index=True, nullable=False)
    accion = Column(String(20), nullable=False)  # REVELAR | IMPORTAR | LISTAR
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    motivo = Column(Text, nullable=True)


# ─── Paquetes de glosas del ADRES ────────────────────────────────────────────
#
# El ADRES glosa por "paquete": un lote de reclamaciones con su reporte de
# glosas ítem por ítem. Antes eso vivía en un Excel con macro que el equipo
# llenaba a mano; estas tres tablas lo traen al sistema para que el gestor
# escriba un número de factura y tenga todo al frente.


class PaqueteAdresRecord(Base):
    """Un cargue del reporte de glosas del ADRES."""

    __tablename__ = "paquetes_adres"

    id = Column(Integer, primary_key=True, autoincrement=True)
    numero_paquete = Column(String(30), index=True)
    archivo = Column(String(300))
    importado_en = Column(DateTime(timezone=True), server_default=func.now())
    importado_por = Column(String(200))
    total_filas = Column(Integer, default=0)
    total_facturas = Column(Integer, default=0)
    valor_glosado = Column(Float, default=0.0)
    nota = Column(Text)
    # Catálogo de centros de costos del hospital (JSON). Sale de la hoja oculta
    # de la macro; si no mandan macro, se guarda el catálogo que trae el bot.
    catalogo_centros = Column(Text)


class GlosaAdresRecord(Base):
    """Una glosa del ADRES sobre un ítem de una factura.

    Las 16 primeras columnas son el reporte tal cual; las que siguen son el
    trabajo: lo que el bot dedujo (clasificación, centro de costos, sugerencia)
    y lo que decide el gestor (aceptar/objetar/subsanar y su valor).
    """

    __tablename__ = "glosas_adres"

    id = Column(Integer, primary_key=True, autoincrement=True)
    paquete_id = Column(Integer, index=True, nullable=False)
    # Clave normalizada (sin el HUS ni los ceros) para buscar por factura.
    factura_clave = Column(String(30), index=True, nullable=False)
    factura = Column(String(50), nullable=False)
    radicacion = Column(String(50))
    cod_habilitacion = Column(String(30))
    doc_victima = Column(String(50))
    consecutivo = Column(String(20))
    tipo_elemento = Column(String(60))
    codigo = Column(String(60), index=True)
    descripcion = Column(Text)
    causal_codigo = Column(String(10), index=True)
    causal_texto = Column(Text)
    anotacion = Column(Text)
    cant_reclamada = Column(Float, default=0.0)
    valor_reclamado = Column(Float, default=0.0)
    cant_aprobada = Column(Float, default=0.0)
    valor_aprobado = Column(Float, default=0.0)
    valor_glosado = Column(Float, default=0.0)
    # Lo que dedujo el bot
    clasificacion = Column(String(60), index=True)
    centro_costos = Column(String(80))
    # Quién puso el centro de costos a mano (vacío = lo propuso el bot). Sirve
    # para no volver a pisarlo cuando se recarga el paquete.
    centro_costos_por = Column(String(200))
    gestor = Column(String(120), index=True)
    medico = Column(String(120))
    sugerencia = Column(String(20))
    confianza = Column(String(20))
    motivo = Column(Text)
    estado_detallado = Column(String(30))
    # Renglón de una GLOSA TOTAL: el ADRES glosó la reclamación entera por el
    # FURIPS y el reporte lista los ítems por debajo, pero sin causal propia.
    # No se responden uno por uno, así que la pantalla no los muestra.
    glosa_total = Column(Boolean, default=False, index=True)
    # El reporte del ADRES abre UNA FILA POR CADA CAUSAL del mismo ítem. Las
    # filas se conservan todas (el gestor decide causal por causal), pero solo
    # una de cada ítem cuenta para la plata: si no, la glosa sale al doble o al
    # triple. En el paquete 31078 la suma cruda daba $585M contra $297M reales.
    cuenta_valor = Column(Boolean, default=True, index=True)
    # Causales que trabajan dos áreas (hoy la 4506): los gestores por
    # FACTURACION y las médicas por PERTINENCIA. Quién la toma depende de qué
    # se glosó, así que la reparte un SUPER ADMIN — el bot solo sugiere.
    requiere_asignacion = Column(Boolean, default=False, index=True)
    area_sugerida = Column(String(60))
    motivo_area = Column(Text)
    area_asignada_por = Column(String(200))
    area_asignada_en = Column(DateTime(timezone=True))
    # Lo que decide el gestor
    decision = Column(String(20), index=True)  # SE ACEPTA | SE OBJETA | SE SUBSANA
    observacion_tecnico = Column(Text)
    cantidad_aceptada = Column(String(20))
    valor_aceptado = Column(Float, default=0.0)
    decidido_por = Column(String(200))
    decidido_en = Column(DateTime(timezone=True))

    __table_args__ = (Index("ix_glosas_adres_paq_factura", "paquete_id", "factura_clave"),)


class FacturaAdresRecord(Base):
    """Estado de auditoría de una factura del paquete.

    Sirve para la lista que ve el gestor al abrir la pantalla («qué me falta»)
    y para poder **cerrar** una factura cuando termina y **reabrirla** si
    después hay que corregir algo.
    """

    __tablename__ = "facturas_adres"

    id = Column(Integer, primary_key=True, autoincrement=True)
    paquete_id = Column(Integer, index=True, nullable=False)
    factura_clave = Column(String(30), index=True, nullable=False)
    factura = Column(String(50), nullable=False)
    radicacion = Column(String(50))
    doc_victima = Column(String(50))
    gestor = Column(String(120), index=True)
    medico = Column(String(120))
    # PENDIENTE | EN PROCESO | CERRADA
    estado = Column(String(20), default="PENDIENTE", index=True)
    # Lo que el ADRES dice que tiene glosado esta factura, del archivo de
    # facturas del paquete. Es la única cifra oficial: el reporte por ítem
    # repite renglones. Vacío = no se cargó ese archivo.
    valor_glosado_oficial = Column(Float)
    cerrada_por = Column(String(200))
    cerrada_en = Column(DateTime(timezone=True))
    reabierta_por = Column(String(200))
    reabierta_en = Column(DateTime(timezone=True))
    nota = Column(Text)

    __table_args__ = (Index("ix_facturas_adres_paq_clave", "paquete_id", "factura_clave"),)


class ItemDetalladoAdresRecord(Base):
    """Un renglón del detallado de la factura, ya cruzado con el reporte.

    Sale de la bitácora del ajustador: dice de cada servicio si el ADRES lo
    pagó, si sigue glosado o si quedó a medias.
    """

    __tablename__ = "items_detallado_adres"

    id = Column(Integer, primary_key=True, autoincrement=True)
    paquete_id = Column(Integer, index=True, nullable=False)
    factura_clave = Column(String(30), index=True, nullable=False)
    factura = Column(String(50))
    grupo = Column(String(120))
    codigo = Column(String(60))
    nombre = Column(Text)
    cantidad = Column(Float, default=0.0)
    valor_facturado = Column(Float, default=0.0)
    valor_reclamado = Column(Float, default=0.0)
    valor_aprobado = Column(Float, default=0.0)
    valor_glosado = Column(Float, default=0.0)
    accion = Column(String(30), index=True)  # QUITADO | AJUSTADO | CONSERVADO | SIN_CRUCE | …
    cantidad_nueva = Column(Float, default=0.0)
    valor_nuevo = Column(Float, default=0.0)
    cruce_por = Column(String(30))
    tipo_renglon = Column(String(20))  # ITEM | DESGLOSE
    causales = Column(Text)
    observacion = Column(Text)

    __table_args__ = (Index("ix_items_det_adres_paq_factura", "paquete_id", "factura_clave"),)


# ============================================================
# PRE-AUDITORÍA SINAC — recepción de oficios de Facturación,
# auditoría de soportes y oficios de devolución (DEV-PRE-AUD).
# ============================================================


class EgresoRipsRecord(Base):
    """La fecha de egreso de una factura, leída del RIPS y guardada.

    22-09-2026. El Excel del consolidado muestra los meses transcurridos desde
    el egreso (lo pidió Yesid, y es el reloj de la prescripción). Esa fecha
    vive en el RIPS del servidor de facturación electrónica: leerla en vivo
    para miles de filas tardaría más de lo que aguanta la conexión del motor.
    Acá se guarda la primera lectura y las siguientes salen al instante.

    También se guardan las lecturas FALLIDAS (`problema` dice por qué), para
    no gastar el tiempo de cada export volviendo a buscar un RIPS que no
    está; a la semana se reintenta, por si ya lo subieron.
    """

    __tablename__ = "preaud_egresos_rips"

    id = Column(Integer, primary_key=True, index=True)
    factura = Column(String(30), nullable=False, unique=True, index=True)
    fecha_egreso = Column(DateTime(timezone=True), nullable=True)
    # El RIPS no traía fecha de salida y se dedujo de la última atención (se
    # puede quedar corta: caso HUS559324). La pantalla y el Excel lo dicen.
    egreso_deducido = Column(Boolean, default=False, nullable=False)
    archivo = Column(String(400), nullable=True)
    problema = Column(String(300), nullable=True)
    leido_en = Column(DateTime(timezone=True), nullable=False)


class OficioRecepcionRecord(Base):
    """Oficio radicado por Facturación que entrega facturas a pre-auditoría.

    El plazo para auditar es de 3 días hábiles, contados a partir del día
    siguiente al recibo del oficio (semáforo verde/amarillo/rojo/vencido).
    """

    __tablename__ = "preaud_oficios_recepcion"

    id = Column(Integer, primary_key=True, index=True)
    numero_radicado = Column(String(60), nullable=False)  # ej. FHUS-AS-I00768-26
    fecha_recibido = Column(DateTime(timezone=True), nullable=False, index=True)  # con hora
    observaciones = Column(Text, nullable=True)
    archivo_dgh = Column(String(300), nullable=True)  # Excel del consecutivo DGH importado
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    creado_por = Column(String(200), nullable=True)

    __table_args__ = (Index("ix_preaud_oficio_radicado", "numero_radicado", unique=True),)


# ---------- FUENTES: las alimenta el auditor subiendo Excel (upsert) ----------


class RadicacionCuentaRecord(Base):
    """FUENTE 1 — RADICACIÓN DE CUENTAS (reporte de DGH).

    Dice, por factura, en qué ENVÍO (consecutivo de radicación) va, cuándo se
    recibió el documento, el valor, el NIT y la entidad. El auditor la alimenta
    subiendo el Excel; al re-subir se ACTUALIZA fila por fila (upsert por
    factura) y nunca se duplica: la última carga es la verdad vigente. El
    consolidado toma de aquí F_RECIBIDO, F_FACTURA, VALOR, NIT y ENTIDAD.
    """

    __tablename__ = "preaud_fuente_radicacion"

    id = Column(Integer, primary_key=True, index=True)
    factura = Column(String(30), nullable=False, index=True)  # identidad de la fuente
    envio = Column(String(30), nullable=False, index=True)
    f_recibido = Column(DateTime(timezone=True), nullable=True)  # Radicacion.FechaDocumento
    f_factura = Column(DateTime(timezone=True), nullable=True)  # CxC.Fecha
    valor = Column(Float, default=0.0, nullable=False)  # CxC.Valor
    nit = Column(String(30), nullable=True, index=True)  # Tercero.Documento
    entidad = Column(String(300), nullable=True)  # Tercero.NombreCompletoNA
    estado_radicacion = Column(String(40), nullable=True)  # Radicado_Entidad, etc.
    fuente_archivo = Column(String(300), nullable=True)
    importado_por = Column(String(200), nullable=True)
    importado_en = Column(DateTime(timezone=True), server_default=func.now())
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        # DEDUP / upsert: una sola fila vigente por factura.
        Index("ix_preaud_rad_factura", "factura", unique=True),
        # Cruce: traer todas las facturas de un envío.
        Index("ix_preaud_rad_envio", "envio"),
    )


class DgReportRecord(Base):
    """FUENTE 2 — DGREPORT (facturas con correo de factura electrónica).

    Dice, por factura, si salió el correo de F.E. Se alimenta subiendo el
    DGReport. Upsert por factura. El consolidado marca CORREO F.E. = SI si la
    factura está aquí, NO si no está.
    """

    __tablename__ = "preaud_fuente_dgreport"

    id = Column(Integer, primary_key=True, index=True)
    factura = Column(String(30), nullable=False)
    correo_fe = Column(String(2), default="SI", nullable=False)  # SI | NO
    fecha_correo = Column(DateTime(timezone=True), nullable=True)
    numero_fe = Column(String(80), nullable=True)  # CUFE / nº de F.E. si viene
    fuente_archivo = Column(String(300), nullable=True)
    importado_por = Column(String(200), nullable=True)
    importado_en = Column(DateTime(timezone=True), server_default=func.now())
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (Index("ix_preaud_dgreport_factura", "factura", unique=True),)


class EnvioCargadoRecord(Base):
    """Ledger de cada ENVÍO ya volcado al consolidado (dedup del punto 3).

    Al escribir un envío se inserta aquí; si ya existe PARA ESE OFICIO
    (único por envío + oficio), se responde "El envío ya fue cargado" y NO
    se recrean facturas. El mismo envío SÍ puede cargarse en oficios
    posteriores — hasta MAX_OFICIOS_POR_ENVIO en total, salvo el del ADRES,
    que no tiene tope (29-10-2026) — porque facturación reenvía las
    subsanaciones con el mismo número de envío (caso real 30-07-2026); la
    recarga solo reingresa las facturas devueltas.
    """

    __tablename__ = "preaud_envios_cargados"

    id = Column(Integer, primary_key=True, index=True)
    envio = Column(String(30), nullable=False)
    oficio_id = Column(
        Integer, ForeignKey("preaud_oficios_recepcion.id"), index=True, nullable=True
    )
    total_facturas = Column(Integer, default=0, nullable=False)
    nuevas = Column(Integer, default=0, nullable=False)
    reingresos = Column(Integer, default=0, nullable=False)
    cargado_por = Column(String(200), nullable=True)
    cargado_en = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("ix_preaud_envio_cargado", "envio", "oficio_id", unique=True),)


# ---------- CONSOLIDADO: la factura canónica (una sola fila por factura) ------


class FacturaPreauditoriaRecord(Base):
    """La FACTURA como entidad CANÓNICA: UNA sola fila por número de factura,
    aunque reingrese varias veces (subsanaciones).

    Guarda solo el ESTADO del proceso de pre-auditoría. Los datos descriptivos
    (F_FACTURA, VALOR, NIT, ENTIDAD, CORREO F.E.) NO se copian aquí: se resuelven
    por JOIN a las fuentes al leer, de modo que corregir un Excel se refleja solo
    (auto-sync, punto 5). F_RECIBIDO se toma del oficio actual.

    num_devoluciones / num_subsanacion son un caché del historial de eventos,
    mantenido en la misma transacción del evento.
    """

    __tablename__ = "preaud_facturas"

    id = Column(Integer, primary_key=True, index=True)
    factura = Column(String(30), nullable=False)  # identidad canónica

    # Posición actual dentro del proceso (cambian al reingresar)
    envio_actual = Column(String(30), index=True, nullable=True)
    oficio_actual_id = Column(
        Integer, ForeignKey("preaud_oficios_recepcion.id"), index=True, nullable=True
    )
    oficio_fhus = Column(String(60), index=True, nullable=True)  # radicado FHUS actual
    f_recibido = Column(DateTime(timezone=True), nullable=True)  # del oficio actual

    # Estado del proceso
    estado = Column(String(25), default="NUEVA", nullable=False, index=True)
    # NUEVA | RADICADA | DEVUELTA_PEND_SUBSANACION | EN_SUBSANACION | SUBSANADA
    # | NUEVAMENTE_DEVUELTA | BLOQUEADA_LIMITE
    resultado_actual = Column(
        String(15), default="PENDIENTE", index=True
    )  # PENDIENTE | RADICAR | DEVUELTA
    ronda_actual = Column(Integer, default=1, nullable=False)  # 1=primera; 2+=subsanación
    num_subsanacion = Column(Integer, default=0, nullable=False)  # 0,1,2,3 = ronda_actual-1
    num_devoluciones = Column(Integer, default=0, nullable=False)  # veces devuelta (tope 3)
    # Devoluciones EXTRA autorizadas por coordinación por encima del tope de 3
    # (excepción puntual y con testigo). El tope efectivo es 3 + este número.
    # Caso 07-09-2026: HUS315614 necesitó una cuarta devolución autorizada.
    # server_default="0": el DDL lleva DEFAULT 0, así los INSERT crudos que
    # omiten la columna (importador de consolidado, comparar acta) no fallan.
    devoluciones_extra = Column(Integer, default=0, server_default="0", nullable=False)
    # Excepción a la regla «sin factura electrónica no se radica», autorizada
    # por coordinación para ESTA factura: guarda el motivo (vacío = sin
    # excepción). Quién y cuándo quedan en el historial. Caso 13-10-2026:
    # Yesid pidió dejar pasar HUS0000400825 y HUS0000573099.
    excepcion_fe = Column(Text, nullable=True)
    pendiente_subsanacion = Column(Integer, default=0, nullable=False)  # 0/1

    # Última auditoría
    auditor = Column(String(120), index=True, nullable=True)
    fecha_auditoria = Column(DateTime(timezone=True), nullable=True)
    motivo_ultima_devolucion = Column(Text, nullable=True)
    observaciones = Column(Text, nullable=True)
    oficio_devolucion_id = Column(
        Integer, ForeignKey("preaud_oficios_devolucion.id"), index=True, nullable=True
    )

    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    creado_por = Column(String(200), nullable=True)
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        # DEDUP canónico (punto 4): una sola factura por número.
        Index("ix_preaud_fact_canonica", "factura", unique=True),
        Index("ix_preaud_fact_envio", "envio_actual"),
        Index("ix_preaud_fact_estado_auditor", "estado", "auditor"),
    )


class FacturaEventoRecord(Base):
    """Historial INMUTABLE de la vida de una factura en pre-auditoría (punto 5).

    Una fila por transición; nunca se actualiza, solo se inserta. Conserva un
    SNAPSHOT de los valores de la fuente EN EL MOMENTO del evento (fidelidad
    legal: el oficio de devolución muestra el valor de ese día).
    """

    __tablename__ = "preaud_factura_eventos"

    id = Column(Integer, primary_key=True, index=True)
    factura_id = Column(
        Integer,
        ForeignKey("preaud_facturas.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    factura = Column(String(30), index=True, nullable=False)  # denormalizado

    tipo_evento = Column(String(30), index=True, nullable=False)
    # ESCRITA | RADICADA | DEVUELTA | REINGRESO | SUBSANADA
    # | NUEVAMENTE_DEVUELTA | REVERTIDA
    subsanacion_num = Column(Integer, default=0, nullable=False)  # ronda del evento
    ronda = Column(Integer, default=1, nullable=False)
    estado_resultante = Column(String(25), nullable=True)

    envio = Column(String(30), nullable=True)
    oficio_id = Column(
        Integer, ForeignKey("preaud_oficios_recepcion.id"), index=True, nullable=True
    )
    oficio_fhus = Column(String(60), nullable=True)
    f_recibido = Column(DateTime(timezone=True), nullable=True)
    resultado = Column(String(15), nullable=True)
    auditor = Column(String(120), index=True, nullable=True)
    # 23-09-2026, caso real: un mismo nombre ("EDGAR SILVA") puede pertenecer
    # a DOS cuentas a la vez (`carterahus02`, `devoluciones1`) — igual que ya
    # pasaba con "A_A_A_A (EQUIPO ASEGURADORAS)". Reconstruir el código DESDE
    # el nombre, después del hecho, no puede distinguir cuál de las dos fue:
    # por diseño se niega a adivinar y el PDF cae al nombre tal cual. Este
    # campo se llena al momento del evento, cuando sí se sabe con certeza qué
    # cuenta decidió — sin reconstrucción, sin ambigüedad posible.
    auditor_codigo = Column(String(80), nullable=True)
    motivo = Column(Text, nullable=True)
    # Lo que escribió el auditor al decidir. A diferencia del motivo (que solo
    # aplica a las devoluciones), la observación se guarda también cuando la
    # factura se radica, y queda visible en el historial.
    observaciones = Column(Text, nullable=True)
    oficio_devolucion_id = Column(
        Integer, ForeignKey("preaud_oficios_devolucion.id"), index=True, nullable=True
    )

    # Snapshot de la fuente al momento del evento
    valor_snapshot = Column(Float, default=0.0)
    nit_snapshot = Column(String(30), nullable=True)
    entidad_snapshot = Column(String(300), nullable=True)
    correo_fe_snapshot = Column(String(2), nullable=True)
    fecha_factura_snapshot = Column(DateTime(timezone=True), nullable=True)

    creado_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    creado_por = Column(String(200), nullable=True)

    __table_args__ = (
        Index("ix_preaud_evt_factura_ts", "factura_id", "creado_en"),
        Index("ix_preaud_evt_tipo", "tipo_evento"),
        Index("ix_preaud_evt_oficio_dev", "oficio_devolucion_id"),
    )


class OficioDevolucionRecord(Base):
    """Oficio de devolución con consecutivo SINAC (DEV-PRE-AUD-####-AAAA).

    Agrupa las facturas devueltas de un oficio de recepción; el PDF se
    genera con logo y bloque de firmas para entregar a Facturación.
    """

    __tablename__ = "preaud_oficios_devolucion"

    id = Column(Integer, primary_key=True, index=True)
    consecutivo = Column(String(40), nullable=False)  # DEV-PRE-AUD-0007-2026
    anio = Column(Integer, index=True, nullable=False)
    numero = Column(Integer, nullable=False)  # parte numérica del consecutivo
    oficio_recepcion_id = Column(
        Integer, ForeignKey("preaud_oficios_recepcion.id"), index=True, nullable=True
    )
    fecha_generado = Column(DateTime(timezone=True), server_default=func.now())
    generado_por = Column(String(200), nullable=True)
    # El código interno (prefijo del correo, ej. "glosashus15") de quien lo
    # generó — 23-09-2026, pedido de Yesid: el PDF que se entrega a
    # Facturación no debe llevar el nombre real del auditor, solo su código.
    # Se guarda aparte de `generado_por` (el nombre) porque ese campo sigue
    # usándose tal cual en el resto de pantallas ("de resto como está queda
    # bien"); solo el PDF lee esta columna. Nula en los oficios de antes de
    # este cambio — el PDF la reconstruye por nombre como respaldo.
    generado_por_codigo = Column(String(80), nullable=True)
    total_facturas = Column(Integer, default=0, nullable=False)
    total_valor = Column(Float, default=0.0, nullable=False)

    __table_args__ = (
        Index("ix_preaud_dev_consecutivo", "consecutivo", unique=True),
        Index("ix_preaud_dev_anio_numero", "anio", "numero", unique=True),
    )


# ─── Lotes de portal (Fase 1 de la app unificada, jul-2026) ──────────────────
# Un "lote" es un Excel consolidado de glosas de un pagador (COOSALUD por
# ahora) que el auditor sube a la app. La app lo parsea, crea una fila por
# factura y encola una tarea que el agente local (tools/agente_lotes.py,
# corriendo en el PC del hospital con acceso a los portales) reclama,
# ejecuta con el bot Playwright y reporta de vuelta factura por factura.

LOTE_ESTADO_EN_COLA = "EN_COLA"
LOTE_ESTADO_EN_PROCESO = "EN_PROCESO"
LOTE_ESTADO_COMPLETADO = "COMPLETADO"
LOTE_ESTADO_COMPLETADO_CON_PENDIENTES = "COMPLETADO_CON_PENDIENTES"
LOTE_ESTADO_ERROR = "ERROR"

TAREA_ESTADO_PENDIENTE = "PENDIENTE"
TAREA_ESTADO_RECLAMADA = "RECLAMADA"
TAREA_ESTADO_COMPLETADA = "COMPLETADA"
TAREA_ESTADO_ERROR = "ERROR"

FACTURA_LOTE_ESTADO_PENDIENTE = "PENDIENTE"
# Estados terminales de éxito que reporta el bot COOSALUD en su CSV
# (columna "estado" de --reporte). Cualquier otro valor cuenta como
# pendiente/fallo al calcular el estado final del lote.
FACTURA_LOTE_ESTADOS_EXITO = {
    "OK",
    "OK_CALIDAD_ABIERTA",
    "OK_SIN_DIALOGO",
    "YA_PROCESADA",
    "SOLO_CALIDAD",
    "TERMINADA_SIN_CARTEL",
}


class LoteRecord(Base):
    """Un Excel consolidado subido para respuesta masiva en un portal."""

    __tablename__ = "lotes"

    id = Column(Integer, primary_key=True, index=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    creado_por = Column(String(200), nullable=False)
    pagador = Column(String(50), nullable=False, index=True)  # COOSALUD, SIMED, ...
    nombre_archivo = Column(String(300), nullable=False)
    hoja = Column(String(100), default="BASE")
    incluir_calidad = Column(Integer, default=0)
    estado = Column(String(50), default=LOTE_ESTADO_EN_COLA, index=True)
    total_facturas = Column(Integer, default=0)
    total_glosas = Column(Integer, default=0)
    total_calidad = Column(Integer, default=0)  # glosas CALIDAD excluidas
    # El Excel original tal como se subió: el agente local lo descarga de
    # aquí para correr el bot — el PC del hospital no comparte disco con
    # el servidor de la app.
    excel_archivo = Column(LargeBinary, nullable=False)
    resumen = Column(Text, nullable=True)  # JSON: conteo de estados al cierre
    # Piloto (07-10-2026): la única factura que el robot sube en este lote.
    # Vacía = todas las del Excel. La regla del repo pide un piloto de una
    # factura antes de cualquier cargue masivo con un robot.
    solo_factura = Column(String(60), nullable=True)
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class FacturaLoteRecord(Base):
    """Estado por factura dentro de un lote (el semáforo de la UI)."""

    __tablename__ = "facturas_lote"

    id = Column(Integer, primary_key=True, index=True)
    lote_id = Column(
        Integer, ForeignKey("lotes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    factura = Column(String(50), nullable=False, index=True)
    grupos = Column(Integer, default=0)  # grupos de respuesta (cod+obs)
    glosas = Column(Integer, default=0)  # ids de glosa a responder
    calidad = Column(Integer, default=0)  # glosas CALIDAD excluidas
    requiere_soporte = Column(Integer, default=0)
    estado = Column(String(50), default=FACTURA_LOTE_ESTADO_PENDIENTE, index=True)
    detalle = Column(Text, nullable=True)  # motivo textual del bot (RECHAZADA: ...)
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (Index("ix_facturas_lote_lote_factura", "lote_id", "factura", unique=True),)


class TareaLoteRecord(Base):
    """Cola de trabajos para el agente local (una tarea por corrida de bot)."""

    __tablename__ = "tareas_lote"

    id = Column(Integer, primary_key=True, index=True)
    lote_id = Column(
        Integer, ForeignKey("lotes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tipo = Column(String(50), default="RESPONDER_COOSALUD", nullable=False)
    estado = Column(String(50), default=TAREA_ESTADO_PENDIENTE, index=True)
    agente = Column(String(200), nullable=True)  # hostname del PC que la reclamó
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    reclamada_en = Column(DateTime(timezone=True), nullable=True)
    terminada_en = Column(DateTime(timezone=True), nullable=True)
    error = Column(Text, nullable=True)
    resultado = Column(Text, nullable=True)  # JSON: resumen que reportó el agente


class TrabajoBotRecord(Base):
    """Cola universal de trabajos para los bots del PC del HUS.

    La plataforma encola (quién pidió qué bot con qué parámetros); el
    agente del PC reclama, corre y reporta. Es la generalización de
    TareaLoteRecord para TODOS los bots, no solo los de lotes.
    """

    __tablename__ = "trabajos_bot"

    id = Column(Integer, primary_key=True, index=True)
    bot_id = Column(String(80), index=True, nullable=False)
    estado = Column(
        String(30), default="PENDIENTE", index=True
    )  # PENDIENTE/RECLAMADO/TERMINADO/ERROR
    parametros = Column(Text)  # JSON con lo que el auditor escribió
    pedido_por = Column(String(200))
    equipo = Column(String(200))  # hostname del PC que lo reclamó
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    reclamado_en = Column(DateTime(timezone=True))
    terminado_en = Column(DateTime(timezone=True))
    error = Column(Text)
    registro = Column(Text)  # salida/resumen que reportó el agente
    progreso = Column(Text)  # último avance reportado ("factura 12 de 40…")
    cancelado_por = Column(String(200))


class AgentePCRecord(Base):
    """El latido de cada agente de bots: qué PC está conectado y desde cuándo.

    Sin esto la pantalla no podía distinguir «el bot está en cola» de «no hay
    ningún PC escuchando»: los 31 bots del PC decían «nunca ha corrido» y
    nadie sabía por qué. Cada consulta del agente (cada 10 s) toca su fila.
    """

    __tablename__ = "agentes_pc"

    id = Column(Integer, primary_key=True, index=True)
    equipo = Column(String(200), unique=True, index=True, nullable=False)
    version = Column(String(40))  # versión del agente (vieja = hay que reabrirlo)
    primera_consulta = Column(DateTime(timezone=True), server_default=func.now())
    ultima_consulta = Column(DateTime(timezone=True))


class AutoPilotBitacoraRecord(Base):
    """Bitácora INMUTABLE del Auto-Pilot (V2, Pilar 2, 03-09-2026).

    Cada decisión de la máquina —y cada liberación humana— es una fila NUEVA.
    Aquí no se edita ni se borra nada: el servicio solo inserta, y así queda
    auditable quién decidió qué, con cuánta confianza y mirando qué soportes.
    """

    __tablename__ = "auto_pilot_bitacora"

    id = Column(Integer, primary_key=True, index=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    glosa_id = Column(Integer, index=True)
    # CANDIDATA / RECHAZADA / LIBERADA_POR_HUMANO
    decision = Column(String(40), index=True)
    # La regla de negocio que produjo la decisión, en palabras.
    regla_aplicada = Column(Text)
    # Confianza matemática del evaluador (0-1). Nula si no se llegó a calcular.
    confianza = Column(Float)
    riesgo = Column(String(20))
    # JSON con los identificadores de lo que la evaluación tuvo a la vista.
    soportes_analizados = Column(Text)
    # "auto-pilot" para la máquina; el correo del gestor cuando libera.
    actor = Column(String(120), index=True)
    # Trazabilidad del fallback (03-09-2026): el modelo que produjo el
    # dictamen sobre el que se decidió — Claude (Anthropic) o el fallback
    # de Groq, tal como quedó en historial.modelo_ia al generarlo.
    modelo_utilizado = Column(String(100))


class AgenteTrabajoRecord(Base):
    """Un trabajo del agente de IA sobre una glosa (17-12-2026, Fase 0 del agente).

    Yesid lo pidió el 17-12-2026 con el «PROMPT MAESTRO — AGENTE DE IA DEL MOTOR DE
    GLOSAS HUS» y la auditoría del piloto (PR #1547). Aquí vive el estado del TRABAJO del
    agente (`app/services/agente/estado.py`); el de la glosa sigue en `historial`: un
    solo origen de verdad para cada cosa.

    Hallazgo A10 de la auditoría: el candado del piloto vivía en la memoria de un solo
    proceso. Ahora una glosa no puede tener dos trabajos activos a la vez, ni desde dos
    procesos: lo asegura el índice único parcial `ux_agente_trabajos_glosa_activa`, sobre
    los trabajos con `activo = 1`.

    Sin datos de pacientes: solo ids, conteos, tipos de soporte y mensajes saneados.
    """

    __tablename__ = "agente_trabajos"
    __table_args__ = (
        Index("ix_agente_trabajos_glosa_id", "glosa_id"),
        Index("ix_agente_trabajos_estado", "estado"),
        Index(
            "ux_agente_trabajos_glosa_activa",
            "glosa_id",
            unique=True,
            sqlite_where=text("activo = 1"),
            postgresql_where=text("activo = 1"),
        ),
        # Fase 7 (18-12-2026): una clave de idempotencia por persona y pedido.
        Index(
            "ux_agente_trabajos_clave",
            "usuario_id",
            "clave_idempotencia",
            unique=True,
            sqlite_where=text("clave_idempotencia IS NOT NULL"),
            postgresql_where=text("clave_idempotencia IS NOT NULL"),
        ),
    )

    id = Column(Integer, primary_key=True)
    glosa_id = Column(Integer, nullable=False)
    usuario_id = Column(Integer)
    usuario_email = Column(String(200))
    # piloto | asistido | completo (`app/services/agente/config.py`).
    modo = Column(String(20), nullable=False, server_default="asistido")
    # `EstadoTrabajo` de `app/services/agente/estado.py`.
    estado = Column(String(40), nullable=False, server_default="RECIBIDO")
    # 1 mientras el trabajo corre; 0 cuando terminó, como sea que haya terminado.
    activo = Column(Integer, nullable=False, server_default="1")
    # El retrato de la glosa antes de tocarla (`app/services/agente/huella.py`).
    estado_glosa_previo = Column(String(50))
    workflow_previo = Column(String(50))
    nota_workflow_previo = Column(Text)
    huella_inicial = Column(String(64))
    actualizado_en_glosa = Column(DateTime(timezone=True))
    # Resúmenes, sin datos de pacientes.
    plan_json = Column(Text)
    resultado_json = Column(Text)
    confianza = Column(Float)
    riesgo = Column(String(10))
    iniciado_en = Column(DateTime(timezone=True), server_default=func.now())
    terminado_en = Column(DateTime(timezone=True))
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now())
    error_codigo = Column(String(60))
    error_mensaje = Column(String(500))
    # La aprobación humana (Fase 4): nunca el token en claro, solo su huella.
    aprobado_por = Column(String(200))
    aprobado_en = Column(DateTime(timezone=True))
    aprobacion_token_hash = Column(String(64))
    aprobacion_payload_hash = Column(String(64))
    # Fase 7 (18-12-2026): la clave con que la pantalla pidió el trabajo (cabecera
    # `Idempotency-Key`). Repetir el mismo pedido con la misma clave devuelve este
    # trabajo, no crea otro (sección 18 del prompt maestro). Va de última porque la
    # migración la agrega al final de la tabla.
    clave_idempotencia = Column(String(100))


class AgentePasoRecord(Base):
    """Un paso de un trabajo del agente: qué herramienta corrió, con qué, qué salió y cuánto
    tardó (17-12-2026, Fase 1 del agente, sección 5.3 del prompt maestro).

    Lo escribe `app/services/agente/ejecutor.py`, que solo corre herramientas registradas.
    Sin datos de pacientes: los argumentos van como huella y resumen (ids y códigos), y el
    resultado como conteos.
    """

    __tablename__ = "agente_pasos"
    __table_args__ = (Index("ix_agente_pasos_trabajo_id", "trabajo_id"),)

    id = Column(Integer, primary_key=True)
    trabajo_id = Column(Integer, nullable=False)
    orden = Column(Integer, nullable=False)
    herramienta = Column(String(60), nullable=False)
    argumentos_hash = Column(String(64))
    argumentos_resumen = Column(String(500))
    resultado_resumen = Column(Text)
    # ok | error | tiempo | negado
    estado = Column(String(20), nullable=False)
    duracion_ms = Column(Integer)
    tokens_entrada = Column(Integer)
    tokens_salida = Column(Integer)
    error_codigo = Column(String(60))
    error_mensaje = Column(String(500))
    creado_en = Column(DateTime(timezone=True), server_default=func.now())


class AgenteEvidenciaRecord(Base):
    """Una prueba que el agente encontró, con su fuente (17-12-2026, Fase 1 del agente,
    sección 5.4 del prompt maestro).

    La valida `app/services/agente/evidencia.py`: tipo conocido, fuente dicha, cita de
    máximo 500 letras y sin el nombre del paciente. Ningún nombre de archivo: el documento
    va por su tipo y su página.
    """

    __tablename__ = "agente_evidencias"
    __table_args__ = (Index("ix_agente_evidencias_trabajo_id", "trabajo_id"),)

    id = Column(Integer, primary_key=True)
    trabajo_id = Column(Integer, nullable=False)
    # soporte | norma | contrato | tarifa | precedente | calculo | hecho_glosa
    tipo = Column(String(20), nullable=False)
    fuente = Column(String(200), nullable=False)
    referencia = Column(String(200))
    pagina = Column(Integer)
    articulo = Column(String(100))
    cita_textual = Column(String(500))
    afirmacion_que_sustenta = Column(String(500))
    vigente_hasta = Column(Date)
    verificada = Column(Integer, nullable=False, server_default="0")
    creado_en = Column(DateTime(timezone=True), server_default=func.now())


class AgenteAprobacionRecord(Base):
    """Una aprobación (o un rechazo) de una persona sobre un trabajo del agente
    (17-12-2026, Fase 4 del agente, sección 5.5 del prompt maestro).

    La crea `app/services/agente/aprobacion.py`. El token se le entrega una sola vez a
    quien aprueba y aquí queda solo su huella (`token_hash`); vence en pocos minutos, sirve
    una vez y está atado a la huella del contenido exacto que se aprobó (`payload_hash`):
    si el escrito cambia en una letra, la aprobación ya no sirve.

    `estado`: aprobada (con su token vivo), usada, rechazada. Sin datos de pacientes.
    """

    __tablename__ = "agente_aprobaciones"
    __table_args__ = (
        Index("ix_agente_aprobaciones_trabajo_id", "trabajo_id"),
        Index("ux_agente_aprobaciones_token_hash", "token_hash", unique=True),
    )

    id = Column(Integer, primary_key=True)
    trabajo_id = Column(Integer, nullable=False)
    glosa_id = Column(Integer, nullable=False)
    # liberar_borrador | radicar | enviar_correo
    accion = Column(String(30), nullable=False)
    # aprobada | usada | rechazada
    estado = Column(String(20), nullable=False, server_default="aprobada")
    aprobado_por = Column(String(200))
    rol = Column(String(50))
    aprobado_en = Column(DateTime(timezone=True), server_default=func.now())
    payload_hash = Column(String(64))
    token_hash = Column(String(64))
    expira_en = Column(DateTime(timezone=True))
    usada_en = Column(DateTime(timezone=True))
    # Cuántos bloqueos del verificador había a la vista al aprobar.
    con_bloqueos = Column(Integer, nullable=False, server_default="0")
    # 1 si la persona aprobó con «Aprobar igual» (G-79): sigue aunque el verificador o los
    # frenos de calidad del libro de radicación frenen el escrito.
    igual = Column(Integer, nullable=False, server_default="0")
    motivo_rechazo = Column(String(500))
    # Qué pasó al usarla: liberada, en el libro de radicación, no disponible…
    resultado = Column(String(500))


class AgenteLotePorEntidadRecord(Base):
    """Un lote del agente: las glosas de una entidad que se responden de una vez
    (18-12-2026, Fase 6 del agente, G-81).

    Lo crea `app/services/agente/lote_por_entidad.py`: el gestor escoge la entidad y, si la entidad
    contesta con su Excel (SANITAS), lo sube; el agente prepara las glosas una detrás de
    otra y anota cada una en `avance_json`, así que si el motor se reinicia el lote sigue
    donde iba; el envío es UN clic del gestor con el GI.

    `estado`: ARMADO, PREPARANDO, PREPARADO, ENVIADO, CANCELADO. El Excel de la entidad
    se guarda solo hasta el envío (después queda en la carpeta del GI) y se borra al
    enviar o cancelar. Sin datos de pacientes en el avance.
    """

    __tablename__ = "agente_lotes_por_entidad"
    __table_args__ = (Index("ix_agente_lotes_por_entidad_creado_por", "creado_por"),)

    id = Column(Integer, primary_key=True)
    entidad = Column(String(200), nullable=False)
    creado_por = Column(String(200), nullable=False)
    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    actualizado_en = Column(DateTime(timezone=True))
    estado = Column(String(20), nullable=False, server_default="ARMADO")
    # Las glosas del lote, en orden: JSON [id, ...].
    glosa_ids_json = Column(Text, nullable=False, server_default="[]")
    # Lo que pasó con cada una al prepararla: JSON {"id": {"estado": ..., "trabajo_id": ...}}.
    avance_json = Column(Text, nullable=False, server_default="{}")
    excel_nombre = Column(String(200))
    # El Excel que mandó la entidad, tal como se subió (se lee solo al enviar).
    excel = deferred(Column(LargeBinary))
    gi = Column(String(40))
    enviado_en = Column(DateTime(timezone=True))
    resultado = Column(String(1000))


# ══════════════════════════════════════════════════════════════════════════
#  V3 · PILAR 1 — LIBRO DE RADICACIÓN EN LOS PORTALES DE LAS EPS
#  (arquitectura aprobada: docs/ARQUITECTURA_V3_PILAR1_RPA.md)
# ══════════════════════════════════════════════════════════════════════════

# Los estados del libro. El orden cuenta la historia de una radicación.
RAD_PENDIENTE = "PENDIENTE"
RAD_RECLAMADA = "RECLAMADA"
# Se pulsó «radicar» y NO se alcanzó a leer el comprobante: no se sabe si
# quedó. Desde aquí está PROHIBIDO reintentar solo (ver radicacion_eps.py).
RAD_EN_PORTAL_SIN_CONFIRMAR = "EN_PORTAL_SIN_CONFIRMAR"
RAD_RADICADA = "RADICADA"
RAD_VERIFICAR_MANUAL = "VERIFICAR_MANUAL"
RAD_FALLIDA = "FALLIDA"
RAD_HUMANO_REQUERIDO = "HUMANO_REQUERIDO"

# Estados en los que la fila sigue "viva": mientras exista una así para una
# glosa, no se puede encolar otra. Es lo que impide radicar dos veces.
RAD_ESTADOS_VIVOS = (
    RAD_PENDIENTE,
    RAD_RECLAMADA,
    RAD_EN_PORTAL_SIN_CONFIRMAR,
    RAD_RADICADA,
    RAD_VERIFICAR_MANUAL,
    RAD_HUMANO_REQUERIDO,
)


class RadicacionEpsRecord(Base):
    """Una fila por glosa que se va a radicar en el portal de su EPS.

    Se INSERTA y se le cambia el estado; la evidencia (radicado, comprobante,
    hash) NO se edita una vez escrita — misma doctrina que la bitácora del
    Auto-Pilot: lo que pasó, pasó, y queda escrito.

    `TrabajoBotRecord` es por CORRIDA del bot; esta tabla es por GLOSA. Sin
    ella no se puede responder «¿esta factura quedó radicada?» sin ponerse a
    interpretar texto libre.
    """

    __tablename__ = "radicaciones_eps"

    id = Column(Integer, primary_key=True, index=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    glosa_id = Column(Integer, index=True, nullable=False)
    # «eps|factura|codigo|etapa». ÚNICO: la base impide físicamente dos
    # radicaciones vivas de la misma glosa aunque falle la lógica de arriba.
    clave_idempotencia = Column(String(200), unique=True, nullable=False)
    trabajo_bot_id = Column(Integer, index=True)

    eps = Column(String(200), index=True)
    portal = Column(String(60))  # COOSALUD, SIMED, MUTUAL_SER…

    estado = Column(String(40), default=RAD_PENDIENTE, index=True)
    intentos = Column(Integer, default=0)
    ultimo_error = Column(Text)

    # ── La evidencia. Se escribe una vez. ──
    radicado_numero = Column(String(120))
    comprobante_ruta = Column(String(500))
    comprobante_sha256 = Column(String(64))

    radicado_en = Column(DateTime(timezone=True))
    verificado_en = Column(DateTime(timezone=True))
    verificado_por = Column(String(200))
    # "radicador-rpa" para el bot; el correo de la persona cuando confirma.
    actor = Column(String(120), index=True)

    __table_args__ = (Index("ix_radicaciones_eps_estado_eps", "estado", "eps"),)


# ══════════════════════════════════════════════════════════════════════════
#  V3 · PILAR 2 — PRE-AUDITORÍA CONCURRENTE (antes de timbrar la factura)
#  (arquitectura: docs/ARQUITECTURA_V3_PILAR2_PREAUDITORIA.md)
# ══════════════════════════════════════════════════════════════════════════

# El dictamen de la pre-auditoría. Tres estados y nada más: o la factura
# sale, o sale con reparo, o no sale.
PA_APROBADO = "APROBADO"
PA_ADVERTENCIA = "ADVERTENCIA"
PA_BLOQUEO = "BLOQUEO"

# Qué debe hacer el facturador con el dictamen. Va en el contrato de salida
# para que el HIS no tenga que interpretar el estado por su cuenta.
PA_ACCION_TIMBRAR = "TIMBRAR"
PA_ACCION_REVISAR = "REVISAR_ANTES_DE_TIMBRAR"
PA_ACCION_CORREGIR = "CORREGIR_ANTES_DE_TIMBRAR"


class PreAuditoriaEventoRecord(Base):
    """Una fila por CADA evaluación que pide el HIS antes de timbrar.

    Es un libro de eventos, no un estado: la fila se inserta y no se toca
    más. Sirve para tres preguntas que hoy nadie puede responder:

      · «¿esta factura pasó por la pre-auditoría, y qué le dijimos?»
      · «¿cuánta plata evitamos que se glosara este mes?»
      · «¿el facturador timbró a pesar del bloqueo?» (se cruza con la
        factura real cuando llega la glosa).

    Se guarda el payload que mandó el HIS TAL CUAL llegó. Si mañana una
    regla resulta equivocada, se puede repetir la evaluación sobre los
    mismos datos sin depender de que el HIS los conserve.
    """

    __tablename__ = "pre_auditoria_eventos"

    id = Column(Integer, primary_key=True, index=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    # Identificación de lo evaluado. La factura puede venir provisional
    # (aún no se timbra), por eso NO es única.
    factura = Column(String(50), index=True)
    eps = Column(String(200), index=True)
    # Huella del payload: mismo contenido → misma huella. Permite ver que
    # el HIS reintentó la misma factura sin cambiar nada.
    huella_payload = Column(String(64), index=True)

    # ── El dictamen ──
    estado = Column(String(20), index=True)  # APROBADO / ADVERTENCIA / BLOQUEO
    recomendacion_accion = Column(String(40))
    valor_en_riesgo = Column(Float, default=0.0)
    valor_factura = Column(Float, default=0.0)
    total_alertas = Column(Integer, default=0)

    # ── Lo que se tuvo a la vista y lo que se produjo (JSON en texto) ──
    payload_base = Column(Text)
    alertas = Column(Text)

    # ── Trazabilidad de la cadena ──
    # OK / OMITIDO_SIN_IA / OMITIDO_POR_TIEMPO / TIMEOUT / ERROR
    cruce_clinico_estado = Column(String(30), index=True)
    modelo_utilizado = Column(String(100))
    duracion_ms = Column(Integer, default=0)
    duracion_reglas_ms = Column(Integer, default=0)
    duracion_ia_ms = Column(Integer, default=0)

    # Quién pidió la evaluación: "his" cuando entra por token de máquina,
    # el correo del usuario cuando la dispara una persona desde la pantalla.
    actor = Column(String(120), index=True)

    __table_args__ = (Index("ix_pre_auditoria_estado_creado", "estado", "creado_en"),)


# ══════════════════════════════════════════════════════════════════════════
#  MEMORIA DE TIPIFICACIÓN PARA LAS MESAS DE CONCILIACIÓN
# ══════════════════════════════════════════════════════════════════════════


class ConciliacionTipificacionRecord(Base):
    """Qué era cada glosa, para no volver a preguntarlo.

    «Estas facturas son las mismas que trabajamos acá siempre», dijo el
    auditor, y tiene razón: las cuentas vuelven mesa tras mesa. La
    tipificación (TARIFAS, SOPORTES, PERTINENCIA, FACTURACIÓN) sale sola del
    código de glosa, pero el TIPO —administrativa, mixta o médica— no: en las
    de pertinencia lo decide un médico auditor mirando el caso.

    Acá queda escrito lo que decidió, por factura y código. La próxima vez que
    esa glosa aparezca en un acta, el armador ya lo sabe y no la marca. Con el
    tiempo, hasta las de pertinencia se llenan solas.

    Se guarda también lo que el motor dedujo, para poder mirar después en qué
    se equivocó la deducción y en qué no.
    """

    __tablename__ = "conciliacion_tipificacion"

    id = Column(Integer, primary_key=True, index=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    actualizado_en = Column(DateTime(timezone=True), onupdate=func.now())

    # La llave: la factura en dígitos (sin prefijo ni ceros) y el código.
    factura_clave = Column(String(30), index=True, nullable=False)
    cod_glosa = Column(String(12), index=True, nullable=False)

    # TARIFAS / SOPORTES / PERTINENCIA / FACTURACION — se deduce del código.
    tipificacion = Column(String(30))
    # ADMINISTRATIVA / MIXTA / MEDICO — lo que decidió una persona.
    tipo_glosa = Column(String(30), index=True)

    # Lo que el motor había deducido solo, para poder auditar la deducción.
    tipo_deducido = Column(String(30))
    # Quién lo decidió y en qué acta.
    definido_por = Column(String(200))
    numero_acta = Column(String(60), index=True)

    __table_args__ = (
        Index("ix_conciliacion_tipif_llave", "factura_clave", "cod_glosa", unique=True),
    )


# ══════════════════════════════════════════════════════════════════════════
#  LA MESA DE CONCILIACIÓN: EL ACTA VIVE EN EL MOTOR MIENTRAS SE TRABAJA
# ══════════════════════════════════════════════════════════════════════════

MESA_ABIERTA = "ABIERTA"
MESA_CERRADA = "CERRADA"
# Una mesa que alguien quitó de la lista (13-10-2026, Yesid: «quiero tener la
# opción para eliminar actas que ya he subido»). No se borra nada: queda
# guardada con quién y cuándo, y se puede recuperar.
MESA_ELIMINADA = "ELIMINADA"


class MesaConciliacionRecord(Base):
    """Un acta de conciliación en curso.

    POR QUÉ EXISTE. Una audiencia con la EPS dura horas y se trabaja renglón
    por renglón. Antes el acta se bajaba en Excel y se llenaba por fuera: si
    se cerraba el archivo sin guardar, o dos personas lo abrían a la vez, el
    trabajo de la mesa se perdía o se pisaba.

    Ahora el acta se arma y **se queda acá**. Se trabaja en pantalla, cada
    cambio queda escrito, y el Excel se genera al final, con lo conciliado.
    Si se cierra el navegador o se va la luz, la mesa está donde se dejó.
    """

    __tablename__ = "mesas_conciliacion"

    id = Column(Integer, primary_key=True, index=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    actualizado_en = Column(DateTime(timezone=True), onupdate=func.now())

    # ── El encabezado del acta, que escribe el auditor ──
    nit = Column(String(30))
    razon_social = Column(String(300))
    numero_acta = Column(String(60), index=True)
    periodo = Column(String(60))
    fecha_conciliacion = Column(DateTime(timezone=True))

    estado = Column(String(20), default=MESA_ABIERTA, index=True)
    creado_por = Column(String(200), index=True)
    cerrado_en = Column(DateTime(timezone=True))
    cerrado_por = Column(String(200))

    # Cuántas facturas traía la lista, para poder decir «de 63 facturas, 50
    # tenían glosas» sin recalcularlo cada vez.
    facturas_en_lista = Column(Integer, default=0)

    # Quién firma el acta (06-10-2026): una lista JSON de cuatro
    # {nombre, cargo, correo}, en el orden de las casillas del modelo 2026:
    # técnico de glosas, auditor médico y dos por la entidad.
    firmas = Column(Text)

    # Quién la eliminó y cuándo (ver MESA_ELIMINADA).
    eliminada_en = Column(DateTime(timezone=True))
    eliminada_por = Column(String(200))

    # La entidad como va en el nombre del archivo, según la gestión
    # documental de SINAC: «ACTA Nº 859 ESE HUS - PREVISORA.pdf» (14-10-2026).
    # Vacío: la razón social sin «S.A.», «S.A.S.» ni «LTDA».
    nombre_corto = Column(String(80))

    # EPS o ASEGURADORA (19-10-2026, MC-15): la palabra de la frase del acta
    # («EN CONCILIACION ASEGURADORA LEVANTA GLOSA»). Vacío: la que sugiere la
    # razón social (`mesa_conciliacion.tipo_de_entidad`).
    tipo_entidad = Column(String(20))


# Las columnas que se agregaron a la mesa después de creada la tabla
# (06-10-2026, modelo de acta 2026). `create_all()` no agrega columnas a una
# tabla que ya existe: el arranque (`app/main.py`) las agrega con ALTER TABLE
# a partir de esta lista, y `tests/test_models/test_migracion_mesa_2026.py`
# comprueba que con ellas la base vieja vuelve a funcionar.
COLUMNAS_NUEVAS_MESA: dict[str, list[tuple[str, str]]] = {
    "mesas_conciliacion": [
        ("firmas", "TEXT"),
        # 13-10-2026: eliminar una mesa sin borrarla.
        ("eliminada_en", "TIMESTAMP WITH TIME ZONE"),
        ("eliminada_por", "VARCHAR(200)"),
        # 14-10-2026: la entidad en el nombre del archivo del acta.
        ("nombre_corto", "VARCHAR(80)"),
        # 19-10-2026: EPS o ASEGURADORA en la frase del acta (MC-15).
        ("tipo_entidad", "VARCHAR(20)"),
    ],
    "mesa_conciliacion_lineas": [
        ("valor_aceptado_tramite", "FLOAT DEFAULT 0"),
        ("abogado", "VARCHAR(200)"),
        ("valor_refacturar", "FLOAT DEFAULT 0"),
        # 13-10-2026: la nota crédito que la factura ya tiene, y el concepto
        # que el gestor escribe para armar el texto de la conciliación.
        ("nota_credito_previa", "TEXT"),
        ("valor_nc_previa", "FLOAT DEFAULT 0"),
        ("concepto_conciliacion", "TEXT"),
        # 13-10-2026: «Por conciliar» escrito a mano en la mesa. «Completar
        # con la hoja» no lo vuelve a cambiar.
        ("por_conciliar_a_mano", "INTEGER DEFAULT 0"),
        # 23-10-2026: lo demás que trae la hoja de trabajo, solo para consulta
        # (ratificación, saldo, fechas…). MC-20 y MC-21.
        ("datos_consulta", "TEXT"),
    ],
}


class MesaLineaRecord(Base):
    """Un renglón del acta: una glosa de una factura.

    Guarda las tres cosas que conviven en una línea y que tienen dueños
    distintos: lo que trajo el archivo de la EPS (no se toca), lo que se
    decide en la mesa (los valores y el texto) y lo contable (centro de
    costo, cuenta y concepto de la nota crédito).
    """

    __tablename__ = "mesa_conciliacion_lineas"

    id = Column(Integer, primary_key=True, index=True)
    mesa_id = Column(Integer, index=True, nullable=False)
    orden = Column(Integer, default=0)

    # La glosa del motor a la que corresponde este renglón, si la tenemos.
    # Los renglones vienen del archivo de la EPS, no del historial, así que
    # puede estar vacía: hay facturas que la EPS glosa y que el motor nunca
    # recibió. Cuando está, abre la puerta al historial, a los comentarios
    # del equipo y a los soportes que ya se le cargaron.
    glosa_id = Column(Integer, index=True)

    # ── Lo que vino del archivo de la EPS ──
    item = Column(String(10))
    radicado = Column(String(60))
    factura = Column(String(50), index=True)
    factura_clave = Column(String(30), index=True)
    fecha_factura = Column(String(20))
    cod_glosa = Column(String(12), index=True)
    descripcion = Column(Text)
    valor_factura = Column(Float, default=0.0)
    glosa_inicial = Column(Float, default=0.0)

    # ── Lo que se deduce, y lo que decide una persona ──
    tipificacion = Column(String(30))
    tipo_glosa = Column(String(30))
    # Por qué esta línea necesita a alguien. Vacío si salió completa.
    aviso = Column(Text)

    # Lo que el hospital ya aceptó al responder la glosa inicial (la hoja
    # del ingeniero lo trae): no vuelve a la mesa. Y el abogado asignado.
    valor_aceptado_tramite = Column(Float, default=0.0)
    # 1 si una persona escribió «Por conciliar» en la mesa (13-10-2026). Lo
    # glosado no cambia: lo que no entra a la mesa queda como aceptado en la
    # glosa inicial, para que el acta siga cuadrando (glosa = aceptado + por
    # conciliar). «Completar con la hoja» no lo pisa.
    por_conciliar_a_mano = Column(Integer, default=0)
    abogado = Column(String(200))
    # La nota crédito que la FACTURA ya tiene según la hoja de trabajo (texto
    # y valor). La hoja la repite en cada renglón de la factura. Puede venir
    # de la glosa inicial o de un acta anterior (13-10-2026): se muestra para
    # que no se acepte dos veces lo mismo, y no va al acta.
    nota_credito_previa = Column(Text)
    valor_nc_previa = Column(Float, default=0.0)
    # Lo demás de la hoja de trabajo, como JSON {título: valor}: SOLO para
    # consulta en la mesa. No entra en ninguna cuenta ni va al acta (23-10-2026).
    datos_consulta = Column(Text)

    # ── Lo que se escribe EN la mesa ──
    acepta_ips = Column(Float, default=0.0)
    levanta_entidad = Column(Float, default=0.0)
    # Lo ratificado se calcula solo, como en el modelo 2026: lo que entró a
    # la mesa menos lo que acepta la IPS y lo que levanta la EPS.
    ratificado = Column(Float, default=0.0)
    texto_conciliacion = Column(Text)
    # Lo que el gestor escribió como «por concepto de…». El texto de la
    # conciliación se arma con él y con los valores (13-10-2026), y se vuelve
    # a armar si los valores cambian: por eso se guarda aparte.
    concepto_conciliacion = Column(Text)
    valor_refacturar = Column(Float, default=0.0)

    # ── Lo contable, para la nota crédito ──
    centro_costo = Column(String(200))
    cuenta_contable = Column(String(30))
    concepto_nota = Column(String(10))

    actualizado_en = Column(DateTime(timezone=True), onupdate=func.now())
    actualizado_por = Column(String(200))

    __table_args__ = (Index("ix_mesa_lineas_mesa_orden", "mesa_id", "orden"),)

    @property
    def por_conciliar(self) -> float:
        """Lo que entra a la mesa: la glosa menos lo ya aceptado en trámite."""
        return round(
            max((self.glosa_inicial or 0.0) - (self.valor_aceptado_tramite or 0.0), 0.0), 2
        )

    @property
    def pendiente(self) -> float:
        """Lo que queda por repartir en la mesa."""
        return round(
            self.por_conciliar
            - (self.acepta_ips or 0.0)
            - (self.levanta_entidad or 0.0)
            - (self.ratificado or 0.0),
            2,
        )


# ═══════════════════════════════════════════════════════════════════════
# CALENDARIO DE CONCILIACIONES (29-10-2026)
#
# Yesid, 29-10-2026: «colocar un calendario en conciliaciones pero grande
# dinamico donde coloquen los datos de la conciliacion y hasta el link para no
# perder nada», y «se van armando mes a mes cada vez que sale una
# concilicion». Plan: docs/PLAN_NUEVO_ESQUEMA_PAGINA.md, etapa 2.
#
# Hasta ahora las mesas se anotaban en un Excel con una hoja por mes
# (CRONOGRAMA_DE_CONCILIACIONES_2026.xlsx): un renglón «ENTIDAD - tipo -
# responsable» por mesa, sin hora, enlace, valor, estado ni acta.
#
# Una mesa programada NO es el acta (`mesas_conciliacion`): el acta nace el
# día de la mesa, cuando se carga la hoja de trabajo, y muchas mesas del
# cronograma (SOAT, cartera, devoluciones) nunca pasan por ella. Por eso esta
# tabla es aparte y se une al acta con `mesa_id` cuando la hay.
# ═══════════════════════════════════════════════════════════════════════

#: Los tipos del cronograma (P-146, lo propuso Claude): los seis que trae el
#: Excel de 2026 y «OTRO». Vacío quiere decir «sin tipo escrito».
AGENDA_TIPOS: tuple[str, ...] = (
    "GLOSAS",
    "SOAT",
    "CARTERA",
    "DEVOLUCIONES",
    "COVID",
    "CIRCULAR_030",
    "OTRO",
)
#: Los estados de una mesa programada (P-146, lo propuso Claude).
AGENDA_ESTADOS: tuple[str, ...] = ("PROGRAMADA", "REALIZADA", "REPROGRAMADA", "CANCELADA")


class AgendaConciliacionRecord(Base):
    """Una mesa de conciliación anotada en el calendario."""

    __tablename__ = "agenda_conciliaciones"

    id = Column(Integer, primary_key=True, index=True)
    # La fecha va como texto «AAAA-MM-DD», y las horas como «HH:MM». Así no
    # se corren de día con la zona horaria: la medianoche de Greenwich todavía
    # es el día anterior en Bogotá.
    fecha = Column(String(10), nullable=False, index=True)
    hora_inicio = Column(String(5))
    hora_fin = Column(String(5))
    entidad = Column(String(300), nullable=False, index=True)
    nit = Column(String(30))
    tipo = Column(String(20), index=True)
    responsable = Column(String(200), index=True)
    modalidad = Column(String(20))  # VIRTUAL o PRESENCIAL
    enlace = Column(String(1000))  # solo http:// o https://
    lugar = Column(String(300))
    valor = Column(Float)  # lo que se va a conciliar, si se sabe
    estado = Column(String(20), default="PROGRAMADA", index=True)
    notas = Column(Text)
    # El acta de esta mesa (`mesas_conciliacion.id`), cuando ya se armó.
    mesa_id = Column(Integer, index=True)

    # De dónde salió: «MANUAL» (anotada en la pantalla) o «EXCEL» (cargada del
    # cronograma), con la hoja y la celda y el renglón tal como estaba escrito.
    origen = Column(String(20), default="MANUAL")
    origen_detalle = Column(String(300))
    texto_original = Column(Text)
    # Para que cargar el mismo Excel dos veces no duplique nada.
    clave_importacion = Column(String(64), index=True)
    # Lo dudoso (P-148): sin tipo, sin fecha en la celda, una entidad que no
    # está en el catálogo… Entra igual, marcado, con el motivo.
    revisar = Column(Integer, default=0)
    revisar_motivo = Column(Text)

    creado_en = Column(DateTime(timezone=True), server_default=func.now())
    creado_por = Column(String(200))
    actualizado_en = Column(DateTime(timezone=True), onupdate=func.now())
    actualizado_por = Column(String(200))
    # Quitar no borra (como MC-09): la mesa sale del calendario y se recupera.
    eliminada_en = Column(DateTime(timezone=True))
    eliminada_por = Column(String(200))

    __table_args__ = (Index("ix_agenda_fecha_viva", "fecha", "eliminada_en"),)


class AgendaNotaMesRecord(Base):
    """Las «Notas» de un mes del calendario (el cuadro que trae cada hoja
    del cronograma de Excel)."""

    __tablename__ = "agenda_notas_mes"

    id = Column(Integer, primary_key=True, index=True)
    anio = Column(Integer, nullable=False)
    mes = Column(Integer, nullable=False)
    texto = Column(Text)
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    actualizado_por = Column(String(200))

    __table_args__ = (Index("ux_agenda_nota_mes", "anio", "mes", unique=True),)


class RadicacionFacturaMarcaRecord(Base):
    """Radicar facturas, paso 3: la factura que el radicador ya subió a la
    entidad (04-11-2026, RF-10: «El radicador a mano por ahora»).

    La pone el radicador desde la pantalla, sobre un paquete armado en el paso
    2: la fecha, el número de radicado o comprobante del portal y una nota. No
    reemplaza al DGH ni a la carpeta de la entidad en Y: (RF-07): la pantalla la
    muestra como «radicada según el radicador» hasta que el informe de Y: lo
    confirme. Quitar no borra: queda quién y cuándo.
    """

    __tablename__ = "radicacion_facturas_marcas"

    id = Column(Integer, primary_key=True, index=True)
    factura = Column(String(30), nullable=False)
    clave = Column(String(20), nullable=False, index=True)  # los dígitos, sin ceros
    entidad = Column(String(300), nullable=False)
    paquete = Column(String(300))  # «COOSALUD/2026-11-04/HUS571114»
    fecha_radicacion = Column(Date, nullable=False)
    radicado = Column(String(120))  # número de radicado o comprobante del portal
    observacion = Column(String(500))
    marcada_por = Column(String(200))
    marcada_en = Column(DateTime(timezone=True), server_default=func.now())
    quitada_en = Column(DateTime(timezone=True))
    quitada_por = Column(String(200))
    motivo_quitada = Column(String(300))

    # Una sola marca viva por factura: si dos personas la marcan a la vez, la
    # segunda no entra (radicar_marcas.marcar se lo dice).
    __table_args__ = (
        Index(
            "ux_radicacion_marca_viva",
            "clave",
            unique=True,
            sqlite_where=text("quitada_en IS NULL"),
            postgresql_where=text("quitada_en IS NULL"),
        ),
    )


class UsoPantallaRecord(Base):
    """Cuántas veces se abrió cada pantalla de la página, por día y por rol
    (09-11-2026, PN-26).

    Yesid aprobó el menú por etapas y «todas las demas implementaciones»; una
    de ellas era medir qué pantalla abre cada rol, para decidir con datos qué
    baja a «En prueba». El contador de «¿Qué está lento?» se borra al
    reiniciar; este se guarda. No lleva quién: solo el rol.
    """

    __tablename__ = "uso_pantallas"

    id = Column(Integer, primary_key=True, index=True)
    fecha = Column(Date, nullable=False)
    pantalla = Column(String(60), nullable=False)  # «bandeja», «mis-glosas»…
    rol = Column(String(20), nullable=False)  # AUDITOR, COORDINADOR, SUPER_ADMIN, VIEWER
    veces = Column(Integer, nullable=False, default=0)

    # Un renglón por día, pantalla y rol: abrir otra vez solo suma.
    __table_args__ = (Index("ux_uso_pantalla_dia_rol", "fecha", "pantalla", "rol", unique=True),)


class UsoRutaRecord(Base):
    """Cuántas veces se llamó cada ruta del motor, por día (F8 del plan único, 02-12-2026).

    El plan: «las rutas ordenadas por uso real: cuántas veces se llamó en 30 días y cuáles
    nunca». Hasta hoy nada lo guardaba: el cronómetro de las peticiones vive en memoria y se
    borra al reiniciar. Lleva la plantilla de la ruta (`/glosas/{glosa_id}`), nunca el número
    ni un dato de la glosa, y no lleva quién. Lo llena `app/services/uso_rutas.py`.
    """

    __tablename__ = "uso_rutas"

    id = Column(Integer, primary_key=True, index=True)
    fecha = Column(Date, nullable=False)  # el día, en hora de Bogotá
    metodo = Column(String(10), nullable=False)  # GET, POST…
    ruta = Column(String(250), nullable=False)  # la plantilla, sin datos
    veces = Column(Integer, nullable=False, default=0)

    # Un renglón por día y ruta: llamarla otra vez solo suma.
    __table_args__ = (Index("ux_uso_ruta_dia", "fecha", "metodo", "ruta", unique=True),)
