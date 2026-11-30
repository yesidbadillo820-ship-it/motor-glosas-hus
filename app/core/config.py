import logging
import warnings
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings


# 20-08-2026. Acá decía `"env_file": ".env"` — una ruta RELATIVA, que Pydantic
# resuelve contra la carpeta desde la que se arrancó el proceso, no contra la
# del repositorio. Si el motor arranca desde otra carpeta, el .env no se
# encuentra y TODA la configuración cae a sus valores por defecto **en
# silencio**: sin claves de IA, sin correo, sin nada. Y no hay ningún aviso,
# porque «no encontré el archivo» y «el archivo está vacío» se ven igual.
#
# Que en este repositorio ya exista `config/soportes_root.txt`, leído por ruta
# absoluta y con un comentario explicando que las variables de entorno no
# sobrevivían al vigilante, dice que esta clase de problema ya había mordido
# antes por otro lado.
#
# Anclarlo a la raíz del repositorio lo vuelve independiente de desde dónde se
# arranque el motor.
# Arrancar desde una carpeta que trae SU PROPIO .env es un caso legítimo —así
# corren las pruebas y así puede correr una segunda instancia—, y eso se
# respeta: manda el de la carpeta actual. La raíz del repositorio es el
# respaldo para cuando ahí no hay ninguno, que es justo el caso que estaba
# roto.
# 20-08-2026. El valor por defecto era `sqlite:///./glosas.db` — una ruta
# RELATIVA, o sea relativa a la carpeta desde la que se arrancó cada motor.
#
# El panel de Diagnóstico del PC de cartera destapó lo que eso significa: había
# DOS motores corriendo (puerto 8080 y puerto 8000). Arrancados desde carpetas
# distintas, cada uno escribe en SU PROPIA base de datos. El auditor vio las
# glosas pasar de 62 a 35 y el historial de importaciones reiniciarse: no se
# había perdido nada, estaba en la otra base.
#
# Trabajar sobre una base mientras se cree estar viendo la otra es de lo peor
# que le puede pasar a un área de cartera: se responde una glosa que en «la»
# base sigue pendiente, y nadie se entera hasta que vence.
#
# Se ancla a la raíz del repositorio. PERO si ya existe una base en la carpeta
# actual y NO en la raíz, se respeta la que existe: cambiarle la base a un
# despliegue en marcha le escondería sus datos, que es exactamente el daño que
# esto viene a evitar.
def _ruta_de_la_base() -> str:
    raiz = Path(__file__).resolve().parent.parent.parent
    en_la_raiz = raiz / "glosas.db"
    local = Path.cwd() / "glosas.db"
    if local.is_file() and not en_la_raiz.is_file() and local != en_la_raiz:
        logging.getLogger("motor_glosas").warning(
            "[CONFIG] La base de datos está en %s, fuera de la carpeta del "
            "repositorio. Se respeta para no esconder datos, pero conviene "
            "moverla a %s: con dos motores corriendo desde carpetas distintas, "
            "cada uno escribiría en una base diferente.",
            local,
            en_la_raiz,
        )
        return f"sqlite:///{local.as_posix()}"
    return f"sqlite:///{en_la_raiz.as_posix()}"


_RUTA_BD_POR_DEFECTO = _ruta_de_la_base()


def _ruta_del_env() -> str:
    local = Path.cwd() / ".env"
    if local.is_file():
        return str(local)
    return str(Path(__file__).resolve().parent.parent.parent / ".env")


_RUTA_ENV = _ruta_del_env()


logger = logging.getLogger("motor_glosas")

_DEFAULT_SECRET = "dev-only-secret-key-change-in-production"
_UNCONFIGURED_ADMIN_PASSWORD = "CHANGEME_SET_ADMIN_PASSWORD_ENV_VAR"


class Settings(BaseSettings):
    # Ronda 30: URL pública para los enlaces de los correos (antes había
    # hosts viejos y contradictorios: onrender.com y fly.dev).
    app_base_url: str = "https://iaglosassinac.help"
    database_url: str = _RUTA_BD_POR_DEFECTO
    secret_key: str = _DEFAULT_SECRET
    algorithm: str = "HS256"
    # 480 min = jornada laboral de 8h. Con 60 min los gestores quedaban en
    # "sesión zombie" a mitad de turno: el panel seguía visible pero todos
    # los fetch devolvían 401 (visto en producción 10-jun-2026 — la página
    # de importar recepción mostraba "No se pudo cargar el historial (401)").
    # Sigue siendo overrideable con ACCESS_TOKEN_EXPIRE_MINUTES en el env.
    access_token_expire_minutes: int = 480
    admin_password: str = _UNCONFIGURED_ADMIN_PASSWORD

    # Llaves de IA
    groq_api_key: str = ""
    anthropic_api_key: str = ""
    # Google Gemini API key — SOLO para OCR/lectura de PDFs escaneados
    # (pdf_service.extraer_con_ocr + cadena multimodal del
    # pdf_fallback_patch). NO genera dictamenes desde jun-2026.
    # Mantenerla configurada: sin ella, todo el OCR de PDFs escaneados
    # cae sobre Anthropic (quema creditos de Claude).
    # Conseguir en: https://aistudio.google.com/apikey
    gemini_api_key: str = ""
    # Proveedor primario de DICTAMENES. Jun-2026 (decision Yesid): la
    # cadena quedo en SOLO Groq (primario, gratis/rapido) + Anthropic
    # (calidad / casos complejos). Gemini y OpenRouter fueron retirados
    # del dictamen — "no las veo trabajando y de pago ya tenemos Claude".
    # Soportado: "groq" | "anthropic". Valores legacy "gemini"/
    # "openrouter" se normalizan a "groq" en GlosaService con un warning.
    # Cadena de fallback automatica:
    #   groq      -> groq -> anthropic
    #   anthropic -> anthropic -> groq
    primary_ai: str = "groq"
    # Modelos Groq para dictámenes. La cadena se aplica en
    # GlosaService._llamar_groq_con_retry: si un modelo falla (429 / error
    # transitorio / retirado) se prueba el siguiente modelo Groq SIN saltar
    # todavía a Anthropic. Se cambian por env: GROQ_MODEL,
    # GROQ_MODEL_FALLBACK_1, GROQ_MODEL_FALLBACK_2, GROQ_MODEL_FALLBACK_3.
    #
    # 19-10-2026: Groq retiró para las claves gratis qwen/qwen3-32b (17-07) y
    # llama-3.3-70b-versatile y llama-3.1-8b-instant (16-08). La cadena era
    # gpt-oss-120b → qwen3-32b → llama-3.3 → llama-3.1: tres muertos detrás
    # de un vivo. Hoy Groq gratis tiene en producción dos modelos de texto:
    #   1. openai/gpt-oss-120b  PRINCIPAL — el que escribe desde el 05-08-2026
    #      (ese día salió llama-4-scout, que era el primario).
    #   2. openai/gpt-oss-20b   RESPALDO — más rápido y con su propio cupo por
    #      minuto: un 429 del principal no lo alcanza.
    # Los respaldos 2 y 3 quedan vacíos: no hay un tercer modelo vigente que
    # no sea de vista previa. Si el .env del PC todavía trae un modelo
    # retirado, no pasa nada: `app/services/modelos_groq.py` lo saca de la
    # cadena (y lo dice una vez en el registro). Ese mismo archivo le pregunta
    # a Groq cada 6 h qué modelos tiene activos, para que la próxima retirada
    # no vuelva a tomar a nadie por sorpresa.
    groq_model: str = "openai/gpt-oss-120b"
    groq_model_fallback_1: str = "openai/gpt-oss-20b"
    groq_model_fallback_2: str = ""
    groq_model_fallback_3: str = ""

    # Modelo del cruce clínico de la PRE-AUDITORÍA CONCURRENTE (V3, Pilar 2).
    # Le responde al facturador mientras espera frente a la pantalla, con un
    # techo duro de pocos segundos. Antes era llama-3.3-70b-versatile, un
    # modelo de una pasada, justamente para no gastar tiempo razonando; Groq
    # lo retiró el 16-08-2026 y desde entonces el cruce daba ERROR siempre.
    # 19-10-2026: el más rápido vigente es gpt-oss-20b (unos 1.000 tokens por
    # segundo). Es razonador, así que la llamada le pide razonar poco
    # (`reasoning_effort: low`) y no devolver el razonamiento — ver
    # app/services/preauditoria_cruce_clinico.py.
    preauditoria_modelo: str = "openai/gpt-oss-20b"
    anthropic_model: str = "claude-sonnet-5"
    # ── Claude por Google Vertex AI (ruta alterna) ───────────────────────
    # 20-10-2026. La red del HUS corta la conexión segura con
    # api.anthropic.com (y con bedrock-runtime de Amazon), pero SÍ alcanza
    # us-east5-…googleapis.com. Google aloja los mismos modelos Claude en
    # Vertex AI. Con IA_RUTA_CLAUDE="vertex", TODAS las llamadas a Claude
    # salen por Vertex (cuenta de Google Cloud del hospital, llave de cuenta
    # de servicio) en vez de por api.anthropic.com. En "directo" —lo de
    # siempre, y el valor por defecto— no cambia absolutamente nada; el
    # contenedor de GitHub y las pruebas corren en "directo".
    #   IA_RUTA_CLAUDE=vertex
    #   VERTEX_PROJECT_ID=<id-del-proyecto>
    #   VERTEX_REGION=us-east5         (la que alcanza la red del PC)
    #   GOOGLE_APPLICATION_CREDENTIALS=C:\motor-glosas\credenciales\vertex.json
    ia_ruta_claude: str = "directo"  # "directo" | "vertex"
    vertex_project_id: str = ""
    vertex_region: str = "us-east5"
    # Nombre del modelo Claude EN VERTEX (los ids de Vertex no llevan prefijo;
    # los con fecha usan @, p. ej. claude-haiku-4-5@20251001). Si queda vacío
    # se reutiliza `anthropic_model`. Se confirma contra lo que aparezca en el
    # Model Garden del proyecto.
    vertex_anthropic_model: str = ""
    # google-auth lee la llave de la cuenta de servicio desde la variable de
    # entorno GOOGLE_APPLICATION_CREDENTIALS (ruta al .json). Se puede fijar
    # acá para que el motor la publique al entorno si no viene ya puesta.
    google_application_credentials: str = ""
    # Modelo Gemini para OCR de PDF escaneados (no escribe dictamenes).
    #
    # 19-08-2026. Tercer modelo que se muere en este archivo: primero
    # gemini-2.0-flash-exp, despues gemini-2.0-flash («404 - is no longer
    # available. Please update»), igual que llama-4-scout en la cadena de
    # Groq. Cada vez, el OCR deja de funcionar en silencio y nadie se entera
    # hasta que un PDF escaneado no se lee.
    #
    # Se usa el ALIAS `gemini-flash-latest`, que Google mantiene apuntando al
    # Flash vigente. Para OCR el modelo exacto da igual; lo que importa es que
    # no se muera. Si alguna vez se necesita fijar uno, poner GEMINI_MODEL en
    # el .env con un nombre de la lista de `?key=...&models`.
    gemini_model: str = "gemini-flash-latest"
    # 10-09-2026 — el modelo con el que Gemini REDACTA dictámenes, aparte del
    # que usa para leer PDFs escaneados. Son tareas distintas: el bueno para
    # un escaneo no tiene por qué ser el bueno para un escrito jurídico, y
    # cambiar uno no puede cambiar el otro sin querer. Solo se usa cuando
    # PRIMARY_AI=gemini.
    gemini_model_dictamen: str = "gemini-flash-latest"
    # 10-09-2026 — LLAVE APARTE PARA LOS DICTÁMENES, opcional.
    #
    # El día que Gemini entró a redactar dictámenes se quedó sin cuota (429)
    # a media tarde, y no por los dictámenes: la MISMA llave la usa el motor
    # para leer PDFs escaneados, que es lo que más consume. Las dos tareas se
    # comen el mismo cupo gratis del día, y la que pierde es la que el
    # auditor está mirando.
    #
    # Si acá se pone una segunda llave gratis de Google, los dictámenes van
    # por ella y el OCR se queda con la primera: dos cupos en vez de uno.
    # Si se deja vacía —lo de hoy— no cambia absolutamente nada.
    gemini_api_key_dictamen: str = ""

    allowed_origins: str = "http://localhost:3000,http://localhost:8000"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587

    @field_validator("smtp_port", "glosas_correo_puerto", mode="before")
    @classmethod
    def _smtp_port_vacio_usa_default(cls, v):
        """Incidente 3-jul-2026: docker-compose inyectó SMTP_PORT="" (string
        vacío) y Pydantic no parsea "" como int → la app moría al importar
        (crash-loop + 502 en producción). Un env vacío = no configurado."""
        if v is None or (isinstance(v, str) and not v.strip()):
            return 587
        return v

    smtp_user: str = ""
    smtp_password: str = ""
    # P-258 (26-11-2026). El buzón desde el que el motor envía la respuesta de glosa
    # a las entidades que se contestan por correo (P-160). Yesid: «que se conecte a
    # una cuenta de gmail en este caso la del hus glosasydevoluciones@hus.gov.co».
    # Es otro buzón que el de SMTP_USER (los avisos del motor a los gestores). La
    # clave es una contraseña de aplicación de Google y vive en el .env del PC,
    # nunca en el repositorio (`app/services/envio_de_la_respuesta.py`).
    glosas_correo_usuario: str = ""
    glosas_correo_clave: str = ""
    # «prueba» (lo que viene): solo pruebas al mismo buzón. «real»: también a la
    # entidad. Se cambia en el .env después del piloto, con la orden de Yesid.
    glosas_correo_modo: str = "prueba"
    glosas_correo_servidor: str = "smtp.gmail.com"
    glosas_correo_puerto: int = 587
    # PN-86 (26-11-2026, Yesid: «B. No activarla»). Sin verificación en dos pasos no
    # hay contraseña de aplicación: el motor envía con la autorización de Google que
    # se da una sola vez (`tools/AUTORIZAR_CORREO_GLOSAS.cmd`). Es la ruta del archivo
    # que deja ese bot; vacía = al lado del repositorio (en el PC de cartera,
    # `C:\motor-glosas\gmail_glosas.json`), para que nunca se suba.
    glosas_correo_credenciales: str = ""
    alertas_email: str = ""
    # 20-08-2026 (pedido de Yesid: «que también les llegue al correo de las
    # doctoras»). Las médicas auditoras reciben el resumen SOLO cuando el lote
    # trae glosas médicas —pertinencia o calidad—, que son las que no se
    # pueden contestar desde cartera sin concepto clínico.
    #
    # Dos maneras de decir quiénes son, y sirve cualquiera:
    #   · MEDICOS_AUDITORES_EMAIL en el .env, separados por coma; o
    #   · el campo «equipo» del usuario en la pantalla de Usuarios, con algo
    #     que diga MEDIC (p. ej. «AUDITORIA MEDICA»).
    # No se adivina por el rol ni por el correo: quién es médico es un dato
    # del hospital, no algo que el sistema pueda deducir.
    medicos_auditores_email: str = ""
    app_name: str = "Motor Glosas HUS"
    app_version: str = "5.5.0"
    banner_capacitacion: str = ""
    # Mejora #3 (jun-2026): salida estructurada incremental. Cuando está
    # ON, el LLM emite — además del envelope XML — un bloque
    # <CAMPOS_ESTRUCTURADOS>{...} con los 6 campos críticos ya validados
    # (eps, servicio, contrato, cláusulas, sanción, sub-conceptos). El
    # motor cruza ese JSON contra los valores DETERMINISTAS y, cuando
    # coinciden, se salta los sanitizers frágiles de ese campo. Default
    # OFF: con el flag apagado el pipeline es byte-idéntico al actual
    # (degradación elegante total). Override por env:
    # GLOSA_CAMPOS_ESTRUCTURADOS=true.
    glosa_campos_estructurados: bool = False
    # 09-09-2026 — LA DOCUMENTACIÓN DE LA API, APAGADA POR DEFECTO.
    # `/docs` y `/redoc` estaban abiertos a cualquiera: publican el mapa
    # completo del motor —cada ruta, cada parámetro, cada forma de dato— sin
    # pedir contraseña. No es una brecha por sí sola (todo lo de adentro sigue
    # exigiendo token), pero es el plano del edificio pegado en la puerta: le
    # ahorra a cualquiera el trabajo de averiguar por dónde entrar.
    #
    # Apagado por defecto, a propósito: lo seguro tiene que ser lo que pasa
    # cuando nadie configura nada. Para verlas en desarrollo, poner
    # DOCS_PUBLICOS=1 en el .env.
    docs_publicos: bool = False

    # Token compartido del agente local de lotes (tools/agente_lotes.py).
    # El agente corre headless en el PC del hospital y no puede usar JWT
    # de usuario (expiran a las 8h): se autentica con este token estático
    # vía header X-Agente-Token. Vacío = endpoints del agente deshabilitados
    # (devuelven 503), así un deploy sin configurar no expone la cola.
    agente_lotes_token: str = ""

    model_config = {
        "env_file": _RUTA_ENV,
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    def get_allowed_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


class ConfiguracionInsegura(RuntimeError):
    """El arranque se aborta: hay una configuración que rompe la seguridad."""


def check_security_config() -> None:
    settings = get_settings()
    # E00: docker-compose inyecta SECRET_KEY: ${SECRET_KEY}; si la variable no
    # está en el .env, llega VACÍA y hasta ahora nadie lo detectaba — se
    # firmaban los tokens de sesión con cadena vacía. Esto no es una
    # advertencia: es motivo para no arrancar.
    clave = (settings.secret_key or "").strip()
    if not clave:
        raise ConfiguracionInsegura(
            "SECRET_KEY está vacía: los tokens de sesión se firmarían con una clave "
            "nula y cualquiera podría falsificarlos. Definí SECRET_KEY en el .env "
            "(mínimo 32 caracteres aleatorios) antes de arrancar."
        )
    if len(clave) < 32 and clave != _DEFAULT_SECRET:
        warnings.warn(
            "ADVERTENCIA DE SEGURIDAD: SECRET_KEY tiene menos de 32 caracteres.",
            stacklevel=2,
        )
    if settings.secret_key == _DEFAULT_SECRET:
        warnings.warn(
            "ADVERTENCIA DE SEGURIDAD: Se esta usando el SECRET_KEY por defecto. "
            "Define la variable de entorno SECRET_KEY con un valor aleatorio seguro "
            "(minimo 32 caracteres) antes de desplegar en produccion.",
            stacklevel=2,
        )
    if settings.admin_password == _UNCONFIGURED_ADMIN_PASSWORD:
        warnings.warn(
            "ADVERTENCIA DE SEGURIDAD: ADMIN_PASSWORD no configurada.",
            stacklevel=2,
        )
    elif settings.admin_password in {"admin", "admin123", "password", "123456"}:
        warnings.warn(
            "ADVERTENCIA DE SEGURIDAD: ADMIN_PASSWORD usa un valor debil conocido.",
            stacklevel=2,
        )


# Claves que el resto del sistema busca en el ENTORNO del proceso, no en
# esta configuración. Sin este puente, un .env perfectamente válido dejaba
# la mitad del sistema a ciegas.
_CLAVES_AL_ENTORNO = (
    ("GROQ_API_KEY", "groq_api_key"),
    ("ANTHROPIC_API_KEY", "anthropic_api_key"),
    ("GEMINI_API_KEY", "gemini_api_key"),
    ("GEMINI_API_KEY_DICTAMEN", "gemini_api_key_dictamen"),
    ("PRIMARY_AI", "primary_ai"),
    # Lo que google-auth busca en el entorno para hablar con Vertex AI.
    ("GOOGLE_APPLICATION_CREDENTIALS", "google_application_credentials"),
)


def _exportar_claves_al_entorno(settings: "Settings") -> None:
    """Publica al entorno del proceso lo que vino del archivo .env.

    Incidente 04-08-2026: pydantic-settings lee el .env hacia la
    configuración pero NO lo exporta a os.environ. El motor de dictámenes
    recibe las claves por inyección y funcionaba, pero el asistente, el
    auditor forense, el extractor de cláusulas, los multi-agentes y el
    diagnóstico de arranque leen os.getenv — y veían todo AUSENTE con un
    .env correcto. El log llegó a decir «groq=AUSENTE» teniendo la clave
    cargada, y eso mandó la búsqueda del problema por el camino errado.

    Nunca pisa una variable que ya venga del entorno real (docker/systemd
    mandan sobre el archivo).
    """
    import os as _os

    for nombre_env, campo in _CLAVES_AL_ENTORNO:
        if _os.environ.get(nombre_env):
            continue
        valor = getattr(settings, campo, "") or ""
        if valor:
            _os.environ[nombre_env] = valor


# ─── El techo de espera contra el túnel ──────────────────────────────────────
#
# El portal se sirve por un túnel que corta la petición alrededor de los 100
# segundos. Cualquier espera más larga que eso es una carrera perdida de
# antemano: el túnel contesta primero con un «Error 502» pelado y el auditor
# no se entera de qué pasó — ni siquiera de que su trabajo se perdió.
#
# 19-08-2026. Un barrido del despliegue real encontró OCHO esperas entre 120 y
# 240 segundos, empezando por la de Groq —que es el camino de TODOS los
# dictámenes y el único proveedor que la red del hospital deja salir—. Se
# arreglan de raíz: acá se decide el techo y ninguna llamada lo pasa.
#
# Se puede ajustar con TUNEL_CORTA_EN_SEGUNDOS si el túnel cambia.
def _corte_del_tunel() -> float:
    import os

    try:
        return max(20.0, float(os.getenv("TUNEL_CORTA_EN_SEGUNDOS", "100")))
    except ValueError:
        return 100.0


def espera_maxima(deseado: float, margen: float = 15.0) -> float:
    """Recorta una espera para que el motor conteste ANTES que el túnel.

    Se deja un margen para que al motor le alcance a armar y enviar su propia
    respuesta —un mensaje que el auditor pueda leer— en vez de que el túnel lo
    atropelle a mitad de camino.
    """
    return max(10.0, min(float(deseado), _corte_del_tunel() - margen))


# Modelos que el proveedor ya retiró: responden 404 y dejan el OCR muerto en
# silencio. Se ignoran aunque el .env los mande, porque un archivo de
# configuración viejo en un PC no puede tumbar una herramienta.
#
# 19-08-2026. El .env del PC de cartera traía `gemini-2.0-flash`, retirado por
# Google. Con Anthropic además bloqueada por la red del hospital, eso dejaba al
# Auditor Forense sin ningún camino: su cadena de respaldo es Anthropic →
# Gemini PDF → Gemini Vision, y los tres estaban caídos. Corregir el .env a
# mano en cada máquina no es una solución; esto sí.
MODELOS_GEMINI_RETIRADOS = frozenset(
    {
        "gemini-2.0-flash",
        "gemini-2.0-flash-exp",
        "gemini-1.5-flash",
        "gemini-1.5-pro",
    }
)

# El alias que Google mantiene apuntando al Flash vigente.
GEMINI_VIVO = "gemini-flash-latest"


def modelo_gemini_vigente(pedido: str | None = None) -> str:
    """El modelo de Gemini que se va a usar de verdad, garantizado vivo.

    Recibe lo que diga la configuración (o None para tomarla) y devuelve eso
    mismo, SALVO que sea un modelo retirado — ahí devuelve el alias vigente y
    lo deja anotado en el registro, para que se vea por qué no se obedeció.
    """
    import logging

    valor = (pedido if pedido is not None else get_settings().gemini_model) or ""
    valor = valor.strip()
    if not valor:
        return GEMINI_VIVO
    if valor in MODELOS_GEMINI_RETIRADOS:
        logging.getLogger("motor_glosas").warning(
            "GEMINI_MODEL pide «%s», que el proveedor ya retiró (404). Se usa «%s». "
            "Corrija la línea GEMINI_MODEL del .env para quitar este aviso.",
            valor,
            GEMINI_VIVO,
        )
        return GEMINI_VIVO
    return valor


def diagnostico_del_env() -> dict:
    """¿Se encontró el archivo de configuración? (20-08-2026)

    La otra mitad del arreglo de la ruta. Anclar bien el `.env` evita que se
    pierda, pero no sirve de nada si cuando falta el motor se calla: «no
    encontré el archivo» y «el archivo está vacío» se ven exactamente igual
    desde afuera, y el auditor termina buscando el problema donde no está.

    Acá queda el dato para que la pantalla de Diagnóstico lo diga.
    """
    ruta = Path(_ruta_del_env())
    existe = ruta.is_file()
    # El descuido clásico: el Bloc de notas guarda «.env» como «.env.txt» y
    # Windows esconde la extensión, así que en el explorador se ve bien.
    # `.env.example` y compañía son archivos del repositorio, no descuidos:
    # señalarlos sería ruido, y un aviso que grita por algo normal enseña a
    # ignorar los avisos.
    _PLANTILLAS = {".env", ".env.example", ".env.sample", ".env.template", ".env.dist"}
    sospechosos = []
    try:
        carpeta = ruta.parent
        if carpeta.is_dir():
            sospechosos = sorted(
                f.name
                for f in carpeta.iterdir()
                if f.is_file()
                and f.name.lower().startswith(".env")
                and f.name.lower() not in _PLANTILLAS
            )
    except OSError:
        sospechosos = []
    return {
        "ruta": str(ruta),
        "existe": existe,
        "archivos_parecidos": sospechosos,
        "aviso": (
            ""
            if existe
            else (
                f"No existe {ruta}. El motor está funcionando SOLO con las variables "
                "del entorno: puede faltarle las claves de IA, el correo y más, sin "
                "que nada lo diga."
                + (
                    f" Ojo: en esa carpeta hay {', '.join(sospechosos)} — el Bloc de "
                    "notas suele guardar «.env» como «.env.txt» y Windows esconde la "
                    "extensión."
                    if sospechosos
                    else ""
                )
            )
        ),
    }


def _leer_configuracion() -> "Settings":
    """Construye la configuración sin que un acento pueda tumbar el portal.

    20-08-2026. El `.env` del PC de cartera quedó con un acento mal codificado
    —en un COMENTARIO, ni siquiera en una clave— y el motor no volvió a
    arrancar. Cloudflare mostraba «Bad gateway · Host Error» y el hospital se
    quedó sin portal, sin una pista de por qué.

    pydantic-settings lee el archivo como UTF-8; un byte de Windows-1252 revienta
    la decodificación y con ella el arranque entero. Un archivo de texto mal
    guardado en una máquina no puede dejar sin trabajar al área de cartera, así
    que si falla se reintenta con la codificación de Windows y, en último caso,
    se arranca solo con las variables del entorno.
    """
    import logging

    _diag = diagnostico_del_env()
    if not _diag["existe"]:
        logging.getLogger("motor_glosas").warning("[CONFIG] %s", _diag["aviso"])

    try:
        return Settings()
    except UnicodeDecodeError as e:
        logging.getLogger("motor_glosas").warning(
            "El .env tiene caracteres que no son UTF-8 (%s). Se reintenta con la "
            "codificación de Windows. Conviene volver a guardarlo como UTF-8.",
            e,
        )
    try:
        return Settings(_env_file=_ruta_del_env(), _env_file_encoding="cp1252")
    except Exception as e:  # noqa: BLE001 - el portal arranca igual
        logging.getLogger("motor_glosas").error(
            "No se pudo leer el .env (%s). El motor arranca SOLO con las variables "
            "del entorno: puede faltarle claves. Revise el archivo.",
            e,
        )
        return Settings(_env_file=None)


@lru_cache()
def get_settings() -> Settings:
    settings = _leer_configuracion()
    _exportar_claves_al_entorno(settings)
    return settings
