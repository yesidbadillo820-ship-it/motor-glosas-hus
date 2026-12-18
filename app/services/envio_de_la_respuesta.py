"""El motor envía la respuesta de glosa desde el buzón del hospital (P-258, 26-11-2026).

Yesid, 26-11-2026: «si yo le dijera al motor de glosas que se conecte a una cuenta de
gmail en este caso la del hus glosasydevoluciones@hus.gov.co y que desde hay prepare el
correo lo envie y saque ella misma la evidencia de que se envio se podria hacer, asi no
necesitamos que un gestor lo envie el motor lo hace el mismo». Y el mismo día: «pero
por ahora solo nos vamos a enfocar en que envie la respuesta de la glosa».

Con un clic del gestor en «Marcar radicada» (la ventana de PN-84):

1. arma el correo de la entidad (`app/data/correo_de_respuesta_de_glosas.json`, P-160)
   con el GI, la factura y los valores. Usa el mismo molde de la pantalla
   (`V2.correoConLosDatos`) y le pega el PDF radicable con el nombre de la factura;
2. se lo entrega a Gmail. Desde el 26-11-2026 (PN-86, Yesid: «B. No activarla», la
   verificación en dos pasos del buzón) lo hace con la autorización de Google que se da
   una sola vez (`tools/autorizar_correo_glosas.py`), con el permiso de solo enviar. La
   contraseña de aplicación del .env (`GLOSAS_CORREO_USUARIO`, `GLOSAS_CORREO_CLAVE`,
   PN-85) sirve para un buzón que sí tenga la verificación;
3. guarda la evidencia: el correo tal cual salió (.eml) y una constancia en PDF con la
   fecha, los destinatarios, el identificador del mensaje, lo que contestó Gmail y la
   huella de cada adjunto;
4. deja la glosa radicada con el GI (P-257) y arma la carpeta del GI con la
   constancia, el .eml y el PDF que se mandó.

PN-87 (26-11-2026). Yesid: «cuando son de la misma entidad y las respondo el mismo dia
les coloco el mismo GI», y «haga las dos mejoras». Desde «Radicar respuestas por
entidad», `enviar_el_paquete` manda UN correo con todas las facturas del GI y un PDF por
factura, como el del 06-11 (GI-33-5678-2026). Cada factura queda radicada con el GI, y
la carpeta del GI las guarda todas y arma su PDF una sola vez.

La prueba (`prueba=True`) va al mismo buzón, con «[PRUEBA]» en el asunto, y no toca la
glosa. El envío a la entidad solo sale con `GLOSAS_CORREO_MODO=real`, que se pone
después del piloto y con la orden de Yesid. Es la regla de los bots que salen del
hospital: corren con su piloto y con su orden.

Lo que la constancia NO dice es que el correo LLEGÓ. Gmail lo recibe para entregarlo; si
una dirección no existe, el rebote llega después al buzón. Así lo dice la constancia,
como en `EnvioCorreoRecord`: prometer entrega sería mentir.
"""

from __future__ import annotations

import base64
import hashlib
import json
import smtplib
import ssl
import time
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from email.message import EmailMessage
from email.policy import SMTP as POLITICA_SMTP
from email.utils import formatdate, make_msgid
from pathlib import Path
from typing import Any, Optional
from xml.sax.saxutils import escape

import httpx

from sqlalchemy.orm import Session

from app.core.logging_utils import logger
from app.services.tramos import _NO_EXISTE

MODO_PRUEBA = "prueba"
MODO_REAL = "real"

ACCION_REAL = "ENVIO_CORREO_RESPUESTA"
ACCION_PRUEBA = "ENVIO_CORREO_PRUEBA"
#: Gmail recibió el correo, pero su respuesta no llegó: puede que haya salido.
ACCION_DUDOSA = "ENVIO_CORREO_DUDOSO"

PREFIJO_PRUEBA = "[PRUEBA] "
AVISO_DE_PRUEBA = (
    "PRUEBA DEL MOTOR DE GLOSAS. Este correo no se le envió a {entidad}: llegó solo a "
    "este buzón. En el envío de verdad iría a: {para}.\n\n"
)

#: PN-87: cuántas facturas lleva como mucho un correo. El del 06-11 (GI-33-5678-2026)
#: llevó cinco. Con más, se mandan dos correos con el mismo GI.
TOPE_DEL_PAQUETE = 30
#: Gmail recibe hasta 25 MB por correo, y los adjuntos crecen un tercio al codificarse.
PESO_MAXIMO = 18 * 1024 * 1024
#: PN-92 (30-11-2026): el tipo del Excel que va pegado al correo de SANITAS.
TIPO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
#: Lo que frena una factura y se arregla confirmando el reenvío.
_SE_PUEDE_REENVIAR = ("YA_RADICADA", "YA_ENVIADO")


# ─── Lo que sale mal: cada caso con lo que el gestor tiene que hacer ─────────


class NoSeEnvia(Exception):
    """No se envía: falta un dato, un permiso o una condición. No salió nada."""

    codigo_http = 409

    def __init__(self, mensaje: str, motivo: str = "NO_SE_ENVIA", **extra: Any) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.motivo = motivo
        self.extra = extra


class GmailNoLoRecibio(NoSeEnvia):
    """El servidor del buzón no recibió el correo (red, clave, direcciones). No salió nada."""

    codigo_http = 502


class EnvioDudoso(NoSeEnvia):
    """El correo se le entregó a Gmail, pero no llegó su respuesta: puede que haya salido."""

    codigo_http = 502


# ─── El buzón ────────────────────────────────────────────────────────────────


#: Lo único que el motor le pide a Google (PN-86): enviar correos. No puede leer el buzón.
ALCANCE_ENVIAR = "https://www.googleapis.com/auth/gmail.send"
URL_TOKEN = "https://oauth2.googleapis.com/token"
URL_ENVIAR = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
NOMBRE_DE_LA_AUTORIZACION = "gmail_glosas.json"
BOT_DE_LA_AUTORIZACION = r"tools\AUTORIZAR_CORREO_GLOSAS.cmd"


@dataclass(frozen=True)
class AutorizacionDeGoogle:
    """El permiso que dio el buzón para que el motor envíe (PN-86). Lo escribe, una
    sola vez, `tools/autorizar_correo_glosas.py`."""

    cuenta: str
    client_id: str
    client_secret: str = field(repr=False)
    refresh_token: str = field(repr=False)
    token_uri: str = URL_TOKEN
    enviar_uri: str = URL_ENVIAR


def ruta_de_la_autorizacion() -> Path:
    """`GLOSAS_CORREO_CREDENCIALES` si se configuró; si no, al lado del repositorio:
    en el PC de cartera, `C:\\motor-glosas\\gmail_glosas.json`. Fuera del repositorio,
    para que el autodespliegue no la toque y nunca se suba."""
    from app.core.config import get_settings

    propia = (get_settings().glosas_correo_credenciales or "").strip()
    if propia:
        return Path(propia)
    return Path(__file__).resolve().parents[3] / NOMBRE_DE_LA_AUTORIZACION


def _direccion_permitida(url: str) -> bool:
    """Solo Google por https, o el propio equipo (las pruebas)."""
    return url.startswith("https://") or url.startswith("http://127.0.0.1:")


def leer_la_autorizacion(ruta: Optional[Path] = None) -> Optional[AutorizacionDeGoogle]:
    """La autorización guardada, o None si no hay o está incompleta."""
    ruta = ruta or ruta_de_la_autorizacion()
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(datos, dict) or not all(
        str(datos.get(k) or "").strip()
        for k in ("cuenta", "client_id", "client_secret", "refresh_token")
    ):
        return None
    token_uri = str(datos.get("token_uri") or URL_TOKEN)
    enviar_uri = str(datos.get("enviar_uri") or URL_ENVIAR)
    if not (_direccion_permitida(token_uri) and _direccion_permitida(enviar_uri)):
        logger.warning(f"La autorización de {ruta} trae direcciones que no son de Google")
        return None
    return AutorizacionDeGoogle(
        cuenta=str(datos["cuenta"]).strip(),
        client_id=str(datos["client_id"]).strip(),
        client_secret=str(datos["client_secret"]).strip(),
        refresh_token=str(datos["refresh_token"]).strip(),
        token_uri=token_uri,
        enviar_uri=enviar_uri,
    )


@dataclass(frozen=True)
class Buzon:
    usuario: str
    clave: str = field(repr=False)
    modo: str = MODO_PRUEBA
    servidor: str = "smtp.gmail.com"
    puerto: int = 587
    #: PN-86: si está, el motor envía con la autorización de Google y no con la clave.
    google: Optional[AutorizacionDeGoogle] = None

    @property
    def metodo(self) -> str:
        """«google» (PN-86), «clave» (la contraseña de aplicación, PN-85) o «»."""
        if self.google is not None:
            return "google"
        return "clave" if (self.usuario and self.clave) else ""

    @property
    def desde(self) -> str:
        return self.google.cuenta if self.google is not None else self.usuario

    @property
    def configurado(self) -> bool:
        return bool(self.metodo)

    @property
    def envia_a_la_entidad(self) -> bool:
        return self.configurado and self.modo == MODO_REAL


def el_buzon() -> Buzon:
    """El buzón del PC: la autorización de Google (PN-86) o la clave del .env (PN-85).
    Sin ninguna de las dos, no está configurado y nada se envía."""
    from app.core.config import get_settings

    s = get_settings()
    modo = (s.glosas_correo_modo or "").strip().lower()
    return Buzon(
        usuario=(s.glosas_correo_usuario or "").strip(),
        clave=s.glosas_correo_clave or "",
        modo=MODO_REAL if modo == MODO_REAL else MODO_PRUEBA,
        servidor=(s.glosas_correo_servidor or "smtp.gmail.com").strip(),
        puerto=int(s.glosas_correo_puerto or 587),
        google=leer_la_autorizacion(),
    )


def lo_que_ve_la_pantalla(buzon: Optional[Buzon] = None) -> dict:
    """Para la ventana: si el motor puede enviar, desde qué buzón y en qué modo.
    Nunca la clave ni la autorización."""
    b = buzon or el_buzon()
    return {"configurado": b.configurado, "desde": b.desde or None, "modo": b.modo}


# ─── El correo, con el mismo molde de la pantalla ────────────────────────────


def pesos(valor: Any) -> str:
    """Como `V2.num` de la pantalla: es-CO, sin decimales y el ,5 hacia arriba
    (435000 → «435.000»; 1234567,5 → «1.234.568»)."""
    try:
        n = Decimal(str(valor if valor not in (None, "") else 0))
    except (InvalidOperation, ValueError):
        n = Decimal(0)
    if not n.is_finite():
        n = Decimal(0)
    entero = int(n.quantize(Decimal(1), rounding=ROUND_HALF_UP))
    return f"{entero:,}".replace(",", ".")


def con_los_datos(plantilla: str, gi: str, facturas: str, glosado: Any, aceptado: Any) -> str:
    """El molde de `V2.correoConLosDatos` (static/v2/v2-base.js), letra por letra:
    lo que el gestor ve en la ventana es lo que sale."""
    return (
        str(plantilla or "")
        .replace("{gi}", gi or "GI-__-____-2026")
        .replace("{facturas}", facturas or "[sin facturas]")
        .replace("{glosado}", "$ " + pesos(glosado or 0))
        .replace("{aceptado}", "$ " + pesos(aceptado or 0))
    )


def el_texto(cr: dict, cuantas: int) -> str:
    """El texto de la plantilla. Con una sola factura, el que la nombra en singular, si
    la plantilla lo trae (`texto_una_factura`): «de la factura HUS…» y no «de las
    facturas HUS…». Lo pidió Yesid el 09-12-2026 (P-269, G-73). Es el mismo de
    `V2.textoDelCorreo` (static/v2/v2-base.js): lo que ve el gestor es lo que sale."""
    if cuantas == 1 and cr.get("texto_una_factura"):
        return str(cr["texto_una_factura"])
    return str(cr.get("texto", "") or "")


def nombre_del_adjunto(glosa: Any, plantilla: str = "", gi: str = "") -> str:
    """El PDF va con el número de la factura por nombre (P-160), como en la ventana
    (`adjuntoDelCorreo`). Si la plantilla de la entidad dice otro nombre
    (`nombre_del_pdf`), va ese: SANITAS lo recibe con el GI, «GI-33-5664-2026.pdf»
    (PN-92)."""
    factura = getattr(glosa, "factura", None) or "respuesta"
    if plantilla and gi:
        return plantilla.replace("{gi}", gi).replace("{factura}", factura)
    return f"{factura}.pdf"


def las_facturas(facturas: list[str]) -> str:
    """Como `lasFacturas` de «Radicar respuestas por entidad» (static/v2/v2-radicacion.js):
    sin repetir, separadas por coma y la última con «y». Lo que el gestor ve en la
    pantalla es lo que sale en el correo."""
    vistas: list[str] = []
    for f in facturas:
        if f and f not in vistas:
            vistas.append(f)
    return "".join(vistas) if len(vistas) < 2 else ", ".join(vistas[:-1]) + " y " + vistas[-1]


@dataclass
class Correo:
    desde: str
    para: list[str]
    asunto: str
    texto: str
    #: El primer adjunto (con una factura, el único).
    adjunto: str
    pdf: bytes = field(repr=False)
    message_id: str
    #: El correo tal cual sale, en el formato de los .eml. Se arma una sola vez: lo
    #: que se le entrega a Gmail y lo que se guarda en SOPORTES son los mismos bytes.
    eml: bytes = field(repr=False)
    #: Todos los adjuntos, (nombre, PDF), en el orden de las facturas (PN-87).
    adjuntos: list[tuple[str, bytes]] = field(default_factory=list, repr=False)
    #: Lo que va pegado además de los PDF, (nombre, datos, tipo): el Excel lleno de
    #: SANITAS (PN-92).
    otros: list[tuple[str, bytes, str]] = field(default_factory=list, repr=False)


def _politica(asunto: str, desde: str, para: list[str]):
    """Cómo se escriben los encabezados. Con la regla de 78 letras por renglón, Python
    pasa un asunto de 70 a 77 letras entero al renglón de abajo, y el programa de correo
    lo muestra con un espacio adelante (« [PRUEBA] NOTIFICACION…»). Si los encabezados
    son ASCII, van en un solo renglón (el estándar permite hasta 998). Con tildes se
    deja la regla de siempre: así cada palabra codificada no pasa de 75 letras."""
    if all(t.isascii() for t in (asunto, desde, *para)):
        return POLITICA_SMTP.clone(max_line_length=998)
    return POLITICA_SMTP


def armar_el_correo(
    cr: dict,
    glosa: Any,
    gi: str,
    pdf: bytes,
    desde: str,
    *,
    prueba: bool,
    ahora: Optional[datetime] = None,
    glosado: Optional[float] = None,
    aceptado: Optional[float] = None,
    otros: Optional[list[tuple[str, bytes, str]]] = None,
) -> Correo:
    """El correo de la entidad con sus datos puestos y el PDF pegado.

    `glosado` y `aceptado`: los de la carátula del PDF que se pega
    (`respuesta_del_concepto.valores_del_papel`). Sin ellos, los de la glosa.
    `otros`: lo que va pegado además del PDF (el Excel de SANITAS, PN-92)."""
    if glosado is None:
        glosado = getattr(glosa, "valor_objetado", 0)
    if aceptado is None:
        aceptado = getattr(glosa, "valor_aceptado", 0)
    return _armar(
        cr,
        getattr(glosa, "factura", None) or "",
        [(nombre_del_adjunto(glosa, str(cr.get("nombre_del_pdf") or ""), gi), pdf)],
        gi,
        desde,
        prueba=prueba,
        ahora=ahora,
        glosado=glosado,
        aceptado=aceptado,
        otros=otros,
        cuantas=1,
    )


def armar_el_correo_del_paquete(
    cr: dict,
    piezas: list[tuple[str, bytes]],
    gi: str,
    desde: str,
    *,
    prueba: bool,
    glosado: float,
    aceptado: float,
    ahora: Optional[datetime] = None,
    otros: Optional[list[tuple[str, bytes, str]]] = None,
) -> Correo:
    """El correo de varias facturas con el mismo GI (PN-87), como el del 06-11
    (GI-33-5678-2026): las facturas en el texto, las cifras sumadas y un PDF por factura
    con el número de la factura por nombre (P-160). `piezas` son (factura, PDF).

    Si una factura viene dos veces (dos glosas suyas), el texto la nombra una vez y su
    segundo PDF va como «HUS… (2).pdf».

    `otros` (17-12-2026): lo que va pegado además de los PDF, como en el correo de una
    factura. Es el Excel de SANITAS lleno con todas las facturas del correo. Con varias
    facturas, cada PDF lleva el número de su factura: dos no pueden llamarse como el GI."""
    adjuntos: list[tuple[str, bytes]] = []
    cuantas: dict[str, int] = {}
    for factura, pdf in piezas:
        base = factura or "respuesta"
        cuantas[base] = cuantas.get(base, 0) + 1
        n = cuantas[base]
        adjuntos.append((f"{base}.pdf" if n == 1 else f"{base} ({n}).pdf", pdf))
    return _armar(
        cr,
        las_facturas([f for f, _ in piezas]),
        adjuntos,
        gi,
        desde,
        prueba=prueba,
        ahora=ahora,
        glosado=glosado,
        aceptado=aceptado,
        otros=otros,
        cuantas=len(cuantas),
    )


def _armar(
    cr: dict,
    facturas: str,
    adjuntos: list[tuple[str, bytes]],
    gi: str,
    desde: str,
    *,
    prueba: bool,
    ahora: Optional[datetime],
    glosado: Any,
    aceptado: Any,
    otros: Optional[list[tuple[str, bytes, str]]] = None,
    cuantas: int = 0,
) -> Correo:
    otros = list(otros or [])
    asunto = con_los_datos(cr.get("asunto", ""), gi, facturas, glosado, aceptado)
    texto = con_los_datos(el_texto(cr, cuantas), gi, facturas, glosado, aceptado)
    de_la_entidad = [p.strip() for p in (cr.get("para") or []) if p and str(p).strip()]
    if not de_la_entidad:
        raise NoSeEnvia(
            f"La plantilla de correo de {cr.get('entidad') or 'la entidad'} no dice a quién "
            "enviarlo (app/data/correo_de_respuesta_de_glosas.json).",
            motivo="SIN_DESTINATARIOS",
        )
    if prueba:
        para = [desde]
        asunto = PREFIJO_PRUEBA + asunto
        texto = (
            AVISO_DE_PRUEBA.format(
                entidad=cr.get("entidad") or "la entidad", para="; ".join(de_la_entidad)
            )
            + texto
        )
    else:
        para = de_la_entidad

    mensaje = EmailMessage()
    mensaje["From"] = desde
    mensaje["To"] = ", ".join(para)
    mensaje["Subject"] = asunto
    # La fecha y el identificador: un servidor endurecido rechaza lo que llega sin ellos
    # (`email_service._enviar_sync`, 25-08-2026). El identificador es la llave para
    # encontrar el correo en «Enviados» y en la constancia.
    mensaje["Date"] = formatdate(ahora.timestamp() if ahora else None, localtime=True)
    message_id = make_msgid(domain=desde.split("@")[-1] if "@" in desde else None)
    mensaje["Message-ID"] = message_id
    # quoted-printable: sale en 7 bits por cualquier servidor, con las tildes intactas.
    mensaje.set_content(texto, cte="quoted-printable")
    for nombre, datos in adjuntos:
        mensaje.add_attachment(datos, maintype="application", subtype="pdf", filename=nombre)
    for nombre, datos, tipo in otros:
        principal, _, sub = tipo.partition("/")
        mensaje.add_attachment(datos, maintype=principal, subtype=sub, filename=nombre)
    return Correo(
        desde=desde,
        para=para,
        asunto=asunto,
        texto=texto,
        adjunto=adjuntos[0][0],
        pdf=adjuntos[0][1],
        message_id=message_id,
        eml=mensaje.as_bytes(policy=_politica(asunto, desde, para)),
        adjuntos=list(adjuntos),
        otros=otros,
    )


# ─── La entrega a Gmail ──────────────────────────────────────────────────────


def _texto(respuesta: Any) -> str:
    if isinstance(respuesta, bytes):
        return respuesta.decode("utf-8", "replace")
    return str(respuesta or "")


def entregar_a_gmail(
    correo: Correo,
    buzon: Buzon,
    *,
    contexto_ssl: Optional[ssl.SSLContext] = None,
    espera: Optional[float] = None,
) -> str:
    """Le entrega el correo al servidor del buzón y devuelve lo que contestó al
    recibirlo («250 2.0.0 OK … gsmtp»).

    Todo o nada: si Gmail no acepta una de las direcciones, se cancela antes de
    mandar el correo y no le llega a ninguna. La clave nunca va en un mensaje de error.
    """
    from app.core.config import espera_maxima
    from app.services.email_service import clave_para_el_servidor

    datos = correo.eml
    espera = espera or espera_maxima(45)
    servidor = f"{buzon.servidor}:{buzon.puerto}"
    try:
        conexion = smtplib.SMTP(buzon.servidor, buzon.puerto, timeout=espera)
    except (OSError, smtplib.SMTPException) as e:
        raise GmailNoLoRecibio(
            f"El motor no pudo conectarse con el servidor del buzón ({servidor}, "
            f"{type(e).__name__}). No salió nada: revise la red del PC y vuelva a intentar.",
            motivo="SIN_CONEXION",
        ) from e
    try:
        try:
            conexion.ehlo()
            conexion.starttls(context=contexto_ssl or ssl.create_default_context())
            conexion.ehlo()
            conexion.login(buzon.usuario, clave_para_el_servidor(buzon.clave))
        except smtplib.SMTPAuthenticationError as e:
            raise GmailNoLoRecibio(
                f"Gmail no aceptó la clave del buzón {buzon.usuario}. Tiene que ser una "
                "contraseña de aplicación de Google (16 letras), no la clave normal: se "
                "saca en myaccount.google.com/apppasswords y va en GLOSAS_CORREO_CLAVE del "
                ".env. No salió nada.",
                motivo="CLAVE_RECHAZADA",
            ) from e
        except (OSError, smtplib.SMTPException) as e:
            raise GmailNoLoRecibio(
                f"El servidor del buzón ({servidor}) cortó la conexión antes de recibir el "
                f"correo ({type(e).__name__}). No salió nada: vuelva a intentar.",
                motivo="SIN_CONEXION",
            ) from e

        try:
            codigo, respuesta = conexion.mail(correo.desde)
            if codigo != 250:
                raise GmailNoLoRecibio(
                    f"Gmail no aceptó el remitente {correo.desde} ({codigo} "
                    f"{_texto(respuesta)}). No salió nada.",
                    motivo="REMITENTE",
                )
            rechazados: dict[str, str] = {}
            for direccion in correo.para:
                codigo, respuesta = conexion.rcpt(direccion)
                if codigo not in (250, 251):
                    rechazados[direccion] = f"{codigo} {_texto(respuesta)}"
            if rechazados:
                conexion.rset()
                raise GmailNoLoRecibio(
                    "Gmail no aceptó estas direcciones: "
                    + "; ".join(f"{d} ({r})" for d, r in rechazados.items())
                    + ". No salió nada, tampoco a las demás. Revise las direcciones de la "
                    "entidad en app/data/correo_de_respuesta_de_glosas.json.",
                    motivo="DIRECCIONES",
                )
        except NoSeEnvia:
            raise
        except (OSError, smtplib.SMTPException) as e:
            raise GmailNoLoRecibio(
                f"El servidor del buzón cortó la conexión antes de recibir el correo "
                f"({type(e).__name__}). No salió nada: vuelva a intentar.",
                motivo="SIN_CONEXION",
            ) from e

        try:
            codigo, respuesta = conexion.data(datos)
        except smtplib.SMTPDataError as e:
            # Gmail no dejó empezar el envío (antes del 354): el correo no salió.
            raise GmailNoLoRecibio(
                f"Gmail no dejó enviar el correo ({e.smtp_code} {_texto(e.smtp_error)}). "
                "No salió nada.",
                motivo="RECHAZADO",
            ) from e
        except (OSError, smtplib.SMTPException) as e:
            raise EnvioDudoso(
                "El correo se le entregó a Gmail, pero su respuesta no llegó "
                f"({type(e).__name__}). Puede que sí haya salido: mire «Enviados» del buzón "
                "antes de volver a enviarlo.",
                motivo="DUDOSO",
            ) from e
        if codigo != 250:
            raise GmailNoLoRecibio(
                f"Gmail no recibió el correo ({codigo} {_texto(respuesta)}). No salió nada.",
                motivo="RECHAZADO",
            )
        return f"{codigo} {_texto(respuesta)}".strip()
    finally:
        try:
            conexion.quit()
        except Exception:  # noqa: BLE001 — el correo ya se decidió; cerrar es secundario
            try:
                conexion.close()
            except Exception:  # noqa: BLE001
                pass  # adorno: cerrar la conexión: el correo ya se decidió


# ─── La entrega con la autorización de Google (PN-86) ────────────────────────

#: El permiso de un rato que da Google con la autorización (dura una hora). Se guarda
#: en memoria por la huella de la autorización, nunca la autorización misma.
_PERMISO_DE_UN_RATO: dict[str, tuple[str, float]] = {}


def _error_de_google(r: httpx.Response) -> str:
    try:
        datos = r.json()
    except ValueError:
        return r.text[:200]
    error = datos.get("error")
    if isinstance(error, dict):
        return str(error.get("message") or error.get("status") or "")[:300]
    return str(datos.get("error_description") or error or "")[:300]


def _permiso_de_un_rato(a: AutorizacionDeGoogle, cliente: httpx.Client) -> str:
    llave = huella(a.refresh_token.encode("utf-8"))[:24]
    guardado = _PERMISO_DE_UN_RATO.get(llave)
    if guardado and guardado[1] > time.time() + 60:
        return guardado[0]
    try:
        r = cliente.post(
            a.token_uri,
            data={
                "grant_type": "refresh_token",
                "client_id": a.client_id,
                "client_secret": a.client_secret,
                "refresh_token": a.refresh_token,
            },
        )
    except httpx.HTTPError as e:
        raise GmailNoLoRecibio(
            f"El motor no pudo conectarse con Google ({type(e).__name__}). No salió nada: "
            "revise la red del PC y vuelva a intentar.",
            motivo="SIN_CONEXION",
        ) from e
    if r.status_code != 200:
        detalle = _error_de_google(r)
        if "invalid_grant" in r.text:
            raise GmailNoLoRecibio(
                f"Google retiró el permiso del motor para enviar desde {a.cuenta} (pasa, por "
                "ejemplo, cuando se cambia la clave del buzón). Vuelva a darlo con "
                f"{BOT_DE_LA_AUTORIZACION}. No salió nada.",
                motivo="AUTORIZACION",
            )
        raise GmailNoLoRecibio(
            f"Google no le dio permiso al motor para enviar ({r.status_code} {detalle}). "
            f"Revise la autorización con {BOT_DE_LA_AUTORIZACION}. No salió nada.",
            motivo="AUTORIZACION",
        )
    datos = r.json()
    permiso = str(datos.get("access_token") or "")
    if not permiso:
        raise GmailNoLoRecibio(
            "Google contestó sin el permiso para enviar. No salió nada: vuelva a intentar.",
            motivo="AUTORIZACION",
        )
    _PERMISO_DE_UN_RATO[llave] = (permiso, time.time() + int(datos.get("expires_in") or 3600))
    return permiso


def entregar_por_google(
    correo: Correo,
    a: AutorizacionDeGoogle,
    *,
    espera: Optional[float] = None,
) -> str:
    """Le entrega el correo a Gmail con la autorización de Google y devuelve lo que
    contestó al recibirlo (el identificador del mensaje en Gmail).

    El correo es el mismo .eml: lo que se guarda es lo que se le entregó a Gmail. Gmail
    lo deja en «Enviados» del buzón. La autorización nunca va en un mensaje de error."""
    from app.core.config import espera_maxima

    espera = espera or espera_maxima(45)
    cuerpo = {"raw": base64.urlsafe_b64encode(correo.eml).decode("ascii")}
    with httpx.Client(timeout=espera) as cliente:
        for intento in (1, 2):
            permiso = _permiso_de_un_rato(a, cliente)
            try:
                r = cliente.post(
                    a.enviar_uri, json=cuerpo, headers={"Authorization": f"Bearer {permiso}"}
                )
            except (httpx.ConnectError, httpx.ConnectTimeout) as e:
                raise GmailNoLoRecibio(
                    f"El motor no pudo conectarse con Gmail ({type(e).__name__}). No salió "
                    "nada: revise la red del PC y vuelva a intentar.",
                    motivo="SIN_CONEXION",
                ) from e
            except httpx.HTTPError as e:
                raise EnvioDudoso(
                    "El correo se le entregó a Gmail, pero su respuesta no llegó "
                    f"({type(e).__name__}). Puede que sí haya salido: mire «Enviados» del "
                    "buzón antes de volver a enviarlo.",
                    motivo="DUDOSO",
                ) from e
            if r.status_code == 401 and intento == 1:
                # El permiso de un rato se venció antes de tiempo: se pide otro una vez.
                _PERMISO_DE_UN_RATO.pop(huella(a.refresh_token.encode("utf-8"))[:24], None)
                continue
            break
    if r.status_code == 200:
        datos = r.json()
        etiquetas = ", ".join(datos.get("labelIds") or [])
        return f"200 OK · Gmail lo recibió con el identificador {datos.get('id', '?')}" + (
            f" ({etiquetas})" if etiquetas else ""
        )
    detalle = _error_de_google(r)
    if r.status_code >= 500:
        raise EnvioDudoso(
            f"Gmail tuvo un problema al recibir el correo ({r.status_code} {detalle}). Puede "
            "que sí haya salido: mire «Enviados» del buzón antes de volver a enviarlo.",
            motivo="DUDOSO",
        )
    if r.status_code in (401, 403):
        raise GmailNoLoRecibio(
            f"Gmail no deja que el motor envíe desde {a.cuenta} ({r.status_code} {detalle}). "
            "Revise que la API de Gmail esté activada en el proyecto de Google y vuelva a dar "
            f"el permiso con {BOT_DE_LA_AUTORIZACION}. No salió nada.",
            motivo="PERMISO",
        )
    raise GmailNoLoRecibio(
        f"Gmail no recibió el correo ({r.status_code} {detalle}). No salió nada.",
        motivo="RECHAZADO",
    )


def entregar(correo: Correo, buzon: Buzon, *, contexto_ssl: Optional[ssl.SSLContext] = None) -> str:
    """Por la autorización de Google (PN-86) o por la contraseña de aplicación (PN-85)."""
    if buzon.google is not None:
        return entregar_por_google(correo, buzon.google)
    return entregar_a_gmail(correo, buzon, contexto_ssl=contexto_ssl)


# ─── La constancia ───────────────────────────────────────────────────────────


def huella(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _en_colombia(cuando: datetime) -> datetime:
    """La hora de Colombia. Una hora sin zona (la que devuelve SQLite) es UTC."""
    from app.core.tz import TZ_BOGOTA, a_utc

    return a_utc(cuando).astimezone(TZ_BOGOTA)


def constancia_del_envio(
    correo: Correo,
    *,
    entidad: str,
    factura: str,
    gi: str,
    respuesta: str,
    enviado_en: datetime,
    usuario: str,
    prueba: bool,
) -> bytes:
    """La constancia del envío en PDF: lo que el gestor guardaba como pantallazo, con
    lo que sirve para comprobarlo (el identificador del mensaje, lo que contestó Gmail
    y la huella de cada adjunto)."""
    import io

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    estilos = getSampleStyleSheet()
    normal = ParagraphStyle("c", parent=estilos["Normal"], fontSize=9.5, leading=12.5)
    tenue = ParagraphStyle("t", parent=normal, fontSize=8.5, leading=11, textColor=colors.grey)
    titulo = ParagraphStyle("h", parent=estilos["Title"], fontSize=14, leading=18)

    def p(texto: str, estilo: ParagraphStyle = normal) -> Paragraph:
        return Paragraph(escape(texto).replace("\n", "<br/>"), estilo)

    hora = _en_colombia(enviado_en)
    # PN-87: el correo de varias facturas lleva un PDF por factura.
    piezas = correo.adjuntos or [(correo.adjunto, correo.pdf)]
    filas = [
        ["Entidad", p(entidad)],
        ["Facturas" if len(piezas) > 1 else "Factura", p(factura)],
        ["Consecutivo", p(gi)],
        ["De", p(correo.desde)],
        ["Para", p("; ".join(correo.para))],
        ["Fecha y hora", p(hora.strftime("%d/%m/%Y %H:%M:%S") + " (hora de Colombia)")],
        ["Asunto", p(correo.asunto)],
        ["Identificador del mensaje", p(correo.message_id)],
        ["Lo que contestó Gmail al recibirlo", p(respuesta)],
        ["Envió", p(f"{usuario}, con el Motor de Glosas")],
    ]
    # PN-92: también lo que va pegado además de los PDF (el Excel de SANITAS).
    adjuntos = [["Adjunto", "Tamaño", "Huella SHA-256"]] + [
        [p(nombre), p(f"{len(datos):,} bytes".replace(",", ".")), p(huella(datos), tenue)]
        for nombre, datos in [*piezas, *((n, d) for n, d, _ in correo.otros)]
    ]
    estilo_tabla = TableStyle(
        [
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9aa5b1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef2f6")),
        ]
    )
    cabecera_adjuntos = TableStyle(
        [
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9aa5b1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f6")),
        ]
    )
    nombre = (
        "CONSTANCIA DE ENVÍO DE PRUEBA (NO SE LE ENVIÓ A LA ENTIDAD)"
        if prueba
        else "CONSTANCIA DE ENVÍO POR CORREO ELECTRÓNICO"
    )
    historia = [
        p(nombre, titulo),
        p("E.S.E. Hospital Universitario de Santander · Respuesta de glosa", tenue),
        Spacer(1, 0.35 * cm),
        Table(filas, colWidths=[5.0 * cm, 12.4 * cm], style=estilo_tabla),
        Spacer(1, 0.35 * cm),
        Table(adjuntos, colWidths=[5.0 * cm, 3.0 * cm, 9.4 * cm], style=cabecera_adjuntos),
        Spacer(1, 0.45 * cm),
        p("Texto del correo", ParagraphStyle("s", parent=normal, fontName="Helvetica-Bold")),
        Spacer(1, 0.15 * cm),
        p(correo.texto),
        Spacer(1, 0.5 * cm),
        p(
            "El motor generó esta constancia en el momento del envío. El correo completo, tal "
            "como salió, queda en SOPORTES como .eml y en «Enviados» del buzón. La constancia "
            "dice que Gmail recibió el correo para entregarlo; si alguna dirección no existe, "
            "el aviso de rebote llega después al buzón.",
            tenue,
        ),
    ]
    salida = io.BytesIO()
    SimpleDocTemplate(
        salida,
        pagesize=letter,
        leftMargin=2.1 * cm,
        rightMargin=2.1 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=nombre.title(),
        author="Motor de Glosas HUS",
    ).build(historia)
    return salida.getvalue()


# ─── El envío completo ───────────────────────────────────────────────────────


@dataclass
class ResultadoDelEnvio:
    prueba: bool
    consecutivo: str
    entidad: str
    desde: str
    para: list[str]
    asunto: str
    message_id: str
    respuesta: str
    enviado_en: datetime
    constancia: bytes = field(repr=False)
    nombre_constancia: str = ""
    eml: bytes = field(default=b"", repr=False)
    nombre_eml: str = ""
    pdf: bytes = field(default=b"", repr=False)
    nombre_pdf: str = ""
    carpeta: Any = None
    aviso_carpeta: str = ""
    #: PN-87: las facturas del correo y sus PDF (nombre, PDF), en orden.
    facturas: list[str] = field(default_factory=list)
    pdfs: list[tuple[str, bytes]] = field(default_factory=list, repr=False)


def envio_anterior(db: Session, glosa_id: int):
    """El último envío de verdad (o dudoso) de esta glosa, o None."""
    from app.models.db import AuditLogRecord

    return (
        db.query(AuditLogRecord)
        .filter(AuditLogRecord.tabla == "historial")
        .filter(AuditLogRecord.registro_id == glosa_id)
        .filter(AuditLogRecord.accion.in_((ACCION_REAL, ACCION_DUDOSA)))
        .order_by(AuditLogRecord.id.desc())
        .first()
    )


def _anotar_en_envios(
    db: Session, para: list[str], asunto: str, contexto: str, aceptado: bool, error: str = ""
) -> None:
    """La fila de «Correos enviados» (`EnvioCorreoRecord`). Nunca tumba un envío."""
    try:
        from app.models.db import EnvioCorreoRecord

        db.add(
            EnvioCorreoRecord(
                destinatario="; ".join(para)[:200],
                asunto=(asunto or "")[:300],
                contexto=contexto,
                aceptado=bool(aceptado),
                error=(error or "")[:2000] or None,
            )
        )
        db.commit()
    except Exception as e:  # noqa: BLE001 — el registro es secundario
        db.rollback()
        logger.warning(f"No se pudo anotar el envío de la respuesta en «Correos enviados»: {e}")


def _anotar_en_auditoria(
    db: Session, usuario: Any, glosa: Any, accion: str, valor: str, detalle: str
) -> None:
    from app.repositories.audit_repository import AuditRepository

    AuditRepository(db).registrar(
        usuario_email=usuario.email,
        usuario_rol=usuario.rol,
        accion=accion,
        tabla="historial",
        registro_id=glosa.id,
        campo="message_id",
        valor_anterior=None,
        valor_nuevo=valor,
        detalle=detalle[:4000],
    )


def enviar_la_respuesta(
    db: Session,
    glosa: Any,
    usuario: Any,
    consecutivo: str,
    *,
    prueba: bool,
    reenviar: bool = False,
    buzon: Optional[Buzon] = None,
    contexto_ssl: Optional[ssl.SSLContext] = None,
    para: Optional[list[str]] = None,
    confirmo_direcciones: bool = False,
    excel: Optional[bytes] = None,
    aunque_no_listo: bool = False,
) -> ResultadoDelEnvio:
    """Envía la respuesta de la glosa a su entidad (o la prueba al mismo buzón), guarda
    la evidencia y, si es de verdad, la deja radicada con el GI y arma su carpeta.

    `aunque_no_listo` (G-79, 17-12-2026): el gestor decidió enviarla aunque el escrito
    esté NO LISTO PARA RADICAR. Salta solo ese freno; lo demás sigue igual, y la
    radicación y la auditoría dicen que se envió así por decisión suya.

    `para`: las direcciones que el gestor dejó marcadas (`a_quienes`); sin ellas, todas.
    `confirmo_direcciones`: el gestor revisó las de un correo armado con la ficha. Desde
    el 09-12-2026 (P-264) ya no destraba el envío real: esas no salen hasta que Cartera
    las confirme y pasen a la plantilla del correo.
    `excel`: el Excel que mandó la entidad, si su plantilla lo pide (SANITAS, PN-92):
    el motor lo llena con lo de la Bandeja y lo pega al correo.

    17-12-2026 (HUS0000585496): si el Excel de la entidad trae otras facturas que están en
    la Bandeja, salen todas en el mismo correo, con el mismo GI (`_con_las_otras_del_excel`).

    Levanta `NoSeEnvia` (y sus hijas) con el mensaje para el gestor, y
    `carpeta_del_gi.DatoMalo` si el GI no tiene la forma de un GI."""
    return _enviar(
        db,
        _con_las_otras_del_excel(db, glosa, excel, usuario),
        usuario,
        consecutivo,
        prueba=prueba,
        reenviar=reenviar,
        buzon=buzon,
        contexto_ssl=contexto_ssl,
        para=para,
        confirmo_direcciones=confirmo_direcciones,
        excel=excel,
        aunque_no_listo=aunque_no_listo,
    )


def lo_que_frena_el_escrito(db: Session, glosa: Any) -> Optional[str]:
    """Por qué el escrito de esta glosa todavía no puede salir a la entidad, dicho
    corto, o None si puede salir.

    Es la regla del envío por correo y del robot (`_lo_que_la_frena`): el borrador del
    piloto automático sin liberar, el escrito NO LISTO PARA RADICAR o el que no pasa
    los frenos de hoy. Pero no guarda nada, porque la usan «Revisar qué va» del archivo
    de Salud Total y del Excel de SANITAS, que solo leen (PN-92, 30-11-2026: la
    HUS0000570465 dejaba bajar el Excel con un escrito NO LISTO)."""
    from app.services import veredicto_guardado
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA
    from app.services.frenos_de_hoy import lo_que_frena

    if (getattr(glosa, "workflow_state", "") or "").upper() == ESTADO_CUARENTENA:
        return "es un borrador del piloto automático sin liberar: libérelo primero («Liberar»)"
    dicho = veredicto_guardado.leer(glosa)
    if dicho.get("estado") == veredicto_guardado.NO_LISTO:
        # El primer motivo dice qué falta («Concepto 2 (SO3601): todavía no tiene
        # respuesta.»), para que la ventana no diga solo «NO LISTO».
        motivo = next(
            (str(m).strip().rstrip(".") for m in dicho.get("motivos") or [] if str(m).strip()),
            "",
        )
        return (
            "el escrito está NO LISTO PARA RADICAR"
            + (f" ({motivo})" if motivo else "")
            + ": corríjalo en la Bandeja"
        )
    encontrado = lo_que_frena(db, glosa)
    if encontrado.frena:
        return (
            f"el escrito no pasa los frenos de hoy ({encontrado.motivo}): corríjalo en la Bandeja"
        )
    return None


def _el_excel_de_la_entidad(
    db: Session,
    cr: dict,
    glosas: list[Any],
    excel: Optional[bytes],
    usuario: Any,
    *,
    prueba: bool,
    aunque_no_listo: bool = False,
) -> list[tuple[str, bytes, str]]:
    """Lo que va pegado al correo además del PDF: el Excel de la entidad, lleno.

    PN-92 (30-11-2026). Yesid: «asi se envian los correos a sanitas y sus remitentes»,
    con el correo del 03-11-2026 (GI-33-5664-2026): a SANITAS le va su Excel
    (900006037.xlsx) lleno con la respuesta, y el PDF. El motor lo vuelve a llenar aquí,
    en el momento de enviar, con lo que dice la Bandeja ahora
    (`sanitas_desde_la_bandeja`). No sale a medias: sin el Excel, con otra factura, con
    facturas de más o con un renglón sin respuesta segura, no sale nada y se dice por
    qué. En la prueba al buzón el escrito NO LISTO no frena, como en el resto del envío.

    17-12-2026 (HUS0000585496): las facturas del correo son las del Excel, una o varias
    (`_con_las_otras_del_excel`). Y con `aunque_no_listo` (G-79), el escrito NO LISTO
    tampoco frena el Excel: el gestor decidió enviarlo así. Un renglón sin respuesta sí
    frena, porque lo que no se contesta la entidad lo da por aceptado."""
    nombre = str(cr.get("excel") or "")
    if not nombre:
        return []
    entidad = cr.get("entidad") or "la entidad"
    if not excel:
        raise NoSeEnvia(
            f"{entidad} recibe la respuesta con su Excel lleno: suba el que mandó ({nombre}) "
            f"en «El Excel para {entidad}», en «Marcar radicada», y vuelva a enviar. No salió "
            "nada.",
            motivo="SIN_EXCEL",
        )
    from app.services import salud_total_desde_la_bandeja as st
    from app.services import sanitas_desde_la_bandeja as sn

    try:
        salida = sn.armar(db, excel, usuario=usuario, frenar=not (prueba or aunque_no_listo))
    except sn.ExcelMalo as e:
        raise NoSeEnvia(f"{e} No salió nada.", motivo="EXCEL_MALO") from e
    en_el_excel = {f["numero"] for f in salida["facturas"]}
    del_correo = {st.numero_de_factura(getattr(g, "factura", "") or ""): g for g in glosas}
    fuera = [g.factura or f"glosa {g.id}" for n, g in del_correo.items() if n not in en_el_excel]
    if fuera:
        raise NoSeEnvia(
            f"Ese Excel no trae {las_facturas(fuera)}: revise que sea el que mandó {entidad} "
            "para esta factura. No salió nada.",
            motivo="EXCEL_DE_OTRA_FACTURA",
        )
    # La factura del Excel que ya trae todas sus respuestas (la HUS581265, con lo de DGH)
    # va en el Excel como vino: no tiene que ir en el correo ni estar en la Bandeja.
    otras = sorted(
        f["factura"]
        for f in salida["facturas"]
        if f["numero"] not in del_correo and f["ya_traian_respuesta"] < f["registros"]
    )
    if otras:
        raise NoSeEnvia(
            f"Ese Excel trae también {las_facturas(otras)}, que no va(n) en este correo: "
            "importe y conteste esa(s) factura(s) en la Bandeja y vuelva a enviar; las del "
            "mismo Excel salen juntas, con el mismo GI. No salió nada.",
            motivo="EXCEL_CON_OTRAS",
        )
    if salida["excel"] is None:
        la = next(
            (f for f in salida["facturas"] if f.get("cuantos_problemas")), salida["facturas"][0]
        )
        primero = (la.get("problemas") or [{}])[0].get("motivo") or ""
        raise NoSeEnvia(
            f"El Excel no se llenó: la {la.get('factura')} tiene "
            f"{la.get('cuantos_problemas') or 'algún'} renglón(es) sin una respuesta segura"
            + (f" ({primero})" if primero else "")
            + ". Arréglelo en la Bandeja y vuelva a enviar. No salió nada.",
            motivo="EXCEL_A_MEDIAS",
        )
    return [(nombre, salida["excel"], TIPO_XLSX)]


def _con_las_otras_del_excel(db: Session, glosa: Any, excel: Optional[bytes], usuario: Any) -> list:
    """Las facturas que salen en el correo: la de la ventana y las demás del Excel de la
    entidad, si su plantilla lo pide (SANITAS).

    17-12-2026 (HUS0000585496). El 900006037.xlsx de SANITAS trae dos facturas, la
    HUS585496 y la HUS581265, y el motor no lo mandaba: «Bájelo lleno y envíe el correo
    usted». Yesid no acepta el camino a mano. Ahora las facturas del mismo Excel van en
    UN correo, con el mismo GI, un PDF por factura y el Excel lleno de todas, como el
    paquete de PN-87. Cada una pasa sus propios frenos (`_enviar`). La que no está en la
    Bandeja, o es de otro gestor, no se agrega: `_el_excel_de_la_entidad` dice cuál falta.

    La que está en la Bandeja se agrega aunque sus renglones ya vengan contestados en el
    Excel: sale con su PDF y queda radicada con el mismo GI, y sus renglones van como
    vinieron. Así salieron el 17-12-2026 la HUS0000581265 y la HUS0000585496 (GI-33-5785-
    2026). La que NO está en la Bandeja solo puede ir si el Excel ya trae todas sus
    respuestas (la contestada en DGH, `sanitas_con_la_respuesta_de_dgh`): va en el Excel,
    sin PDF."""
    if not excel:
        return [glosa]
    from app.services import asignacion_de_facturas
    from app.services import salud_total_desde_la_bandeja as st
    from app.services import sanitas_desde_la_bandeja as sn
    from app.services.bandeja_glosas import correo_de_la_glosa

    cr = correo_de_la_glosa(glosa, con_el_motor=False) or {}
    if not cr.get("excel"):
        return [glosa]
    try:
        numeros = sn.facturas_del_excel(excel)
    except sn.ExcelMalo:
        return [glosa]  # `_el_excel_de_la_entidad` dice por qué no sirve
    propio = st.numero_de_factura(getattr(glosa, "factura", "") or "")
    if propio not in numeros:
        return [glosa]
    glosas = [glosa]
    for numero in numeros:
        if numero == propio:
            continue
        libro = st.glosa_del_libro(db, numero, sn.es_de_sanitas)
        if libro is None or libro.id == glosa.id:
            continue
        if usuario is not None and not asignacion_de_facturas.es_suya(usuario, libro):
            continue
        glosas.append(libro)
    return glosas


def a_quienes(cr: dict, elegidas: Optional[list[str]]) -> list[str]:
    """27-11-2026: las direcciones del correo, de las que el gestor dejó marcadas.

    El correo armado con la ficha de Cartera (`origen` «FICHA») trae todas las de su
    bloque de glosas, y alguna puede ser de una persona o vieja: la ventana deja
    desmarcarla. Nunca se le escribe a una que no esté en la plantilla o en la ficha:
    la pantalla escoge, no agrega. Sin `elegidas`, todas."""
    todas = [str(p).strip() for p in (cr.get("para") or []) if p and str(p).strip()]
    if elegidas is None:
        return todas
    pedidas = {str(p).strip().lower() for p in elegidas if p and str(p).strip()}
    ajenas = sorted(pedidas - {p.lower() for p in todas})
    if ajenas:
        raise NoSeEnvia(
            f"{'; '.join(ajenas)} no {'es' if len(ajenas) == 1 else 'son'} de las direcciones de "
            f"{cr.get('entidad') or 'la entidad'}: el motor solo escribe a las de la plantilla "
            "o de la ficha de Cartera. No salió nada.",
            motivo="DIRECCION_AJENA",
        )
    quedan = [p for p in todas if p.lower() in pedidas]
    if not quedan:
        raise NoSeEnvia(
            "No quedó marcada ninguna dirección: marque por lo menos una. No salió nada.",
            motivo="SIN_DESTINATARIOS",
        )
    return quedan


def enviar_el_paquete(
    db: Session,
    glosas: list[Any],
    usuario: Any,
    consecutivo: str,
    *,
    prueba: bool,
    reenviar: bool = False,
    buzon: Optional[Buzon] = None,
    contexto_ssl: Optional[ssl.SSLContext] = None,
    para: Optional[list[str]] = None,
    confirmo_direcciones: bool = False,
    excel: Optional[bytes] = None,
    aunque_no_listo: bool = False,
) -> ResultadoDelEnvio:
    """PN-87: UN correo con las facturas del mismo GI y un PDF por factura, como el del
    06-11 (GI-33-5678-2026). Todas tienen que ser de la misma entidad y pasar los mismos
    frenos del envío de una. Si una no pasa, no sale nada y se dice cuál y por qué.

    Las facturas van en el orden en que llegan: el de la pantalla, para que el texto
    del correo sea el mismo que vio el gestor.

    18-12-2026 (Fase 6 del agente, G-81): el lote de una entidad sale por aquí, con el
    Excel que mandó la entidad (SANITAS: se llena con la Bandeja al enviar, como en
    «Marcar radicada») y, si el gestor lo decidió, con las NO LISTO (`aunque_no_listo`,
    G-79)."""
    unicas = list({g.id: g for g in glosas}.values())
    if not unicas:
        raise NoSeEnvia("No hay facturas que enviar.", motivo="SIN_FACTURAS")
    if len(unicas) > TOPE_DEL_PAQUETE:
        raise NoSeEnvia(
            f"Son {len(unicas)} facturas y un correo lleva hasta {TOPE_DEL_PAQUETE}. No salió "
            "nada: envíelas en dos correos, con el mismo GI.",
            motivo="MUCHAS",
        )
    return _enviar(
        db,
        unicas,
        usuario,
        consecutivo,
        prueba=prueba,
        reenviar=reenviar,
        buzon=buzon,
        contexto_ssl=contexto_ssl,
        para=para,
        confirmo_direcciones=confirmo_direcciones,
        excel=excel,
        aunque_no_listo=aunque_no_listo,
    )


def _el_buzon_listo(buzon: Optional[Buzon], prueba: bool) -> Buzon:
    b = buzon or el_buzon()
    if not b.configurado:
        raise NoSeEnvia(
            "El motor todavía no tiene permiso para enviar desde el buzón: falta la "
            f"autorización de Google ({BOT_DE_LA_AUTORIZACION}, PN-86). Mientras tanto, "
            "copie el correo y envíelo usted.",
            motivo="SIN_BUZON",
        )
    if b.google is not None and b.usuario and b.usuario.lower() != b.google.cuenta.lower():
        raise NoSeEnvia(
            f"La autorización de Google es de {b.google.cuenta}, pero GLOSAS_CORREO_USUARIO "
            f"del .env dice {b.usuario}. Vuelva a dar el permiso con la cuenta correcta "
            f"({BOT_DE_LA_AUTORIZACION}) o corrija el .env. No salió nada.",
            motivo="OTRA_CUENTA",
        )
    if not prueba and not b.envia_a_la_entidad:
        raise NoSeEnvia(
            "El envío a la entidad todavía no está activado: primero va el piloto con "
            "«Enviar una prueba», y después la orden de Yesid (P-258). Mientras tanto, copie "
            "el correo y envíelo usted.",
            motivo="SOLO_PRUEBAS",
        )
    return b


def _lo_que_la_frena(
    db: Session, glosa: Any, entidad: str, reenviar: bool, aunque_no_listo: bool = False
) -> Optional[tuple[str, str, str]]:
    """Por qué esta glosa no sale a la entidad: (motivo, el mensaje de cuando es una
    sola, lo corto para la lista del paquete). None si sale.

    Con `aunque_no_listo` (G-79) no frena el escrito NO LISTO: lo decidió el gestor. El
    borrador sin liberar, lo ya radicado y lo ya enviado siguen frenando."""
    from app.services import veredicto_guardado
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA
    from app.services.radicacion_eps import esta_radicada_ante_la_entidad

    if (glosa.workflow_state or "").upper() == ESTADO_CUARENTENA:
        return (
            "BORRADOR",
            "Es un borrador del piloto automático y nadie lo ha liberado: revíselo y "
            "libérelo primero («Liberar»). Sin ese clic no sale a la entidad.",
            "es un borrador del piloto automático sin liberar",
        )
    no_listo = veredicto_guardado.leer(glosa).get("estado") == veredicto_guardado.NO_LISTO
    if no_listo and not aunque_no_listo:
        return (
            "NO_LISTO",
            "El escrito está NO LISTO PARA RADICAR: arréglelo antes de enviarlo a la "
            "entidad, o envíelo igual si usted así lo decide. La prueba al buzón sí se puede.",
            "el escrito está NO LISTO PARA RADICAR",
        )
    # 27-11-2026 (FOMAG HUS0000580849): el LISTO guardado puede ser de los frenos de otro
    # día. Antes de salir, el escrito vuelve a pasar por los de hoy, sin IA
    # (`frenos_de_hoy`), y si no pasa queda NO LISTO en la Bandeja, con el motivo.
    from app.services.frenos_de_hoy import motivo_para_no_enviar

    hoy = None if aunque_no_listo else motivo_para_no_enviar(db, glosa)
    if hoy:
        return (
            "NO_LISTO",
            f"{hoy} La prueba al buzón sí se puede.",
            "el escrito no pasa los frenos de hoy",
        )
    if reenviar:
        return None
    if esta_radicada_ante_la_entidad(glosa):
        numero = glosa.numero_radicado or "sin número"
        return (
            "YA_RADICADA",
            f"Ya está radicada ante {entidad} (N° {numero}). Si de verdad hay que mandarle "
            "el correo otra vez, confirme el reenvío.",
            f"ya está radicada (N° {numero})",
        )
    antes = envio_anterior(db, glosa.id)
    if antes is not None:
        cuando = (
            _en_colombia(antes.timestamp).strftime("%d/%m/%Y %H:%M") if antes.timestamp else "antes"
        )
        return (
            "YA_ENVIADO",
            f"Ya se le envió este correo a {entidad} el {cuando} ({antes.usuario_email}). "
            "Si de verdad hay que mandarlo otra vez, confirme el reenvío.",
            f"ya se le envió el {cuando} ({antes.usuario_email})",
        )
    return None


def _el_freno_del_paquete(frenos: list[tuple[Any, tuple[str, str, str]]]) -> NoSeEnvia:
    """Lo que frena el correo de varias facturas, con cada factura y su motivo. Si todo
    es «ya se envió» o «ya está radicada», se puede confirmar el reenvío."""
    lista = "; ".join(f"{g.factura or f'glosa {g.id}'} {corto}" for g, (_, _, corto) in frenos)
    motivos = [motivo for _, (motivo, _, _) in frenos]
    if all(m in _SE_PUEDE_REENVIAR for m in motivos):
        return NoSeEnvia(
            f"No salió nada. {lista}. Si de verdad hay que mandarle otra vez el correo con "
            "todas las facturas, confirme el reenvío.",
            motivo="YA_ENVIADO" if "YA_ENVIADO" in motivos else "YA_RADICADA",
        )
    return NoSeEnvia(
        f"No salió nada: {lista}. Arregle eso en la Bandeja y vuelva a enviar el correo. "
        "La prueba al buzón sí se puede.",
        motivo=next(m for m in motivos if m not in _SE_PUEDE_REENVIAR),
    )


def _mb(peso: int) -> str:
    return f"{peso / (1024 * 1024):.1f}".replace(".", ",")


#: Lo que `_enviar_el_correo_y_su_constancia` le devuelve a `_enviar`.
_SALIDAS_DE_ENVIAR_1 = (
    "constancia",
    "enviado_en",
    "nombradas",
    "resultado",
    "correo",
    "e",
    "g",
)


def _enviar_el_correo_y_su_constancia(
    *,
    ahora_utc,
    b,
    contexto_ssl,
    cr,
    db,
    entidad,
    gi,
    glosas,
    otros,
    piezas,
    primera,
    prueba,
    una,
    usuario,
    valores_del_papel,
    g=_NO_EXISTE,
) -> dict:
    """Enviar la respuesta por correo, 1 de 1: el peso de los adjuntos, los valores del
    papel, el envío, la constancia y el resultado.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `_enviar`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `_enviar` lee después.
    """
    # Lo que no existía en `_enviar` tampoco existe aquí.
    if g is _NO_EXISTE:
        del g
    peso = sum(len(pdf) for _, pdf in piezas) + sum(len(datos) for _, datos, _ in otros)
    if peso > PESO_MAXIMO:
        raise NoSeEnvia(
            f"{'El PDF pesa' if una else f'Los {len(piezas)} PDF pesan'} {_mb(peso)} MB, y "
            f"Gmail recibe hasta 25 MB por correo (unos {_mb(PESO_MAXIMO)} MB de adjuntos). No "
            "salió nada" + (": envíelo en dos correos, con el mismo GI." if not una else "."),
            motivo="PESADO",
        )
    # 26-11-2026 (HUS0000577566): las cifras del correo son las de la carátula del PDF
    # que va pegado, no las de la ficha de la glosa. Con varias facturas, su suma.
    valores = [valores_del_papel(db, g) for g in glosas]
    if una:
        correo = armar_el_correo(
            cr,
            primera,
            gi,
            piezas[0][1],
            b.desde,
            prueba=prueba,
            glosado=valores[0].objetado,
            aceptado=valores[0].aceptado,
            otros=otros,
        )
    else:
        correo = armar_el_correo_del_paquete(
            cr,
            piezas,
            gi,
            b.desde,
            prueba=prueba,
            glosado=sum(v.objetado for v in valores),
            aceptado=sum(v.aceptado for v in valores),
            otros=otros,
        )
    facturas = [g.factura or "" for g in glosas]
    nombradas = las_facturas(facturas)
    contexto = "prueba" if prueba else "respuesta-glosa"
    try:
        respuesta = entregar(correo, b, contexto_ssl=contexto_ssl)
    except EnvioDudoso as e:
        _anotar_en_envios(db, correo.para, correo.asunto, contexto, False, e.mensaje)
        if not prueba:
            for g in glosas:
                _anotar_en_auditoria(
                    db, usuario, g, ACCION_DUDOSA, correo.message_id,
                    f"{correo.asunto} | Para: {'; '.join(correo.para)} | {e.mensaje}",
                )  # fmt: skip
        raise
    except NoSeEnvia as e:
        _anotar_en_envios(db, correo.para, correo.asunto, contexto, False, e.mensaje)
        raise

    enviado_en = ahora_utc()
    constancia = constancia_del_envio(
        correo,
        entidad=entidad,
        factura=nombradas,
        gi=gi,
        respuesta=respuesta,
        enviado_en=enviado_en,
        usuario=usuario.nombre or usuario.email,
        prueba=prueba,
    )
    _anotar_en_envios(db, correo.para, correo.asunto, contexto, True)
    # Una anotación por factura: el freno de los dos envíos es por factura (PN-87).
    paquete = "" if una else f" | En un solo correo con {len(glosas)} facturas: {nombradas}"
    # PN-92: el Excel que se pegó también queda con su huella.
    con_el_excel = "".join(
        f" | Adjunto: {nombre} (SHA-256 {huella(datos)})" for nombre, datos, _ in correo.otros
    )
    for g, (nombre, pdf) in zip(glosas, correo.adjuntos):
        _anotar_en_auditoria(
            db,
            usuario,
            g,
            ACCION_PRUEBA if prueba else ACCION_REAL,
            correo.message_id,
            f"{'Prueba al buzón' if prueba else 'A ' + entidad}: {correo.asunto} | Para: "
            f"{'; '.join(correo.para)} | Desde: {correo.desde} | Gmail: {respuesta} | "
            f"Adjunto: {nombre} (SHA-256 {huella(pdf)}){con_el_excel}{paquete}",
        )
    sufijo = "prueba-" if prueba else ""
    marca = (primera.factura or "") if una else gi
    resultado = ResultadoDelEnvio(
        prueba=prueba,
        consecutivo=gi,
        entidad=entidad,
        desde=correo.desde,
        para=correo.para,
        asunto=correo.asunto,
        message_id=correo.message_id,
        respuesta=respuesta,
        enviado_en=enviado_en,
        constancia=constancia,
        nombre_constancia=f"constancia-{sufijo}envio-correo-{marca}.pdf",
        eml=correo.eml,
        nombre_eml=f"correo-{sufijo}enviado-{marca}.eml",
        pdf=correo.pdf,
        nombre_pdf=correo.adjunto,
        facturas=facturas,
        pdfs=list(correo.adjuntos),
    )
    logger.info(
        f"Glosa(s) {', '.join(str(g.id) for g in glosas)}: "
        f"{'prueba' if prueba else 'respuesta'} enviada por correo a "
        f"{'; '.join(correo.para)} ({correo.message_id}) por {usuario.email}"
    )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ENVIAR_1}


def _enviar(
    db: Session,
    glosas: list[Any],
    usuario: Any,
    consecutivo: str,
    *,
    prueba: bool,
    reenviar: bool,
    buzon: Optional[Buzon],
    contexto_ssl: Optional[ssl.SSLContext],
    para: Optional[list[str]] = None,
    confirmo_direcciones: bool = False,
    excel: Optional[bytes] = None,
    aunque_no_listo: bool = False,
) -> ResultadoDelEnvio:
    """El envío de una factura (`enviar_la_respuesta`) o de varias con el mismo GI
    (`enviar_el_paquete`, PN-87): un solo correo, una sola constancia y un solo .eml."""
    from app.core.tz import ahora_utc
    from app.services import carpeta_del_gi as cg
    from app.services.bandeja_glosas import _entidad, correo_de_la_glosa
    from app.services.pdf_radicable import pdf_radicable
    from app.services.radicacion_eps import dejar_radicada
    from app.services.respuesta_del_concepto import valores_del_papel

    una = len(glosas) == 1
    primera = glosas[0]
    entidad = _entidad(primera) or primera.eps or "la entidad"
    cr = correo_de_la_glosa(primera, con_el_motor=False)
    if not cr:
        raise NoSeEnvia(
            f"{entidad} no se contesta por correo: el motor solo envía a las entidades de la "
            "plantilla de correo (P-160).",
            motivo="SIN_CORREO",
        )
    entidad = cr.get("entidad") or entidad
    if not una:
        de_otra = [
            g.factura or f"glosa {g.id}"
            for g in glosas[1:]
            if ((correo_de_la_glosa(g, con_el_motor=False) or {}).get("entidad") or "")
            != (cr.get("entidad") or "")
        ]
        if de_otra:
            raise NoSeEnvia(
                f"Un correo va a una sola entidad, y {las_facturas(de_otra)} no "
                f"{'es' if len(de_otra) == 1 else 'son'} de {entidad} o no se "
                f"{'contesta' if len(de_otra) == 1 else 'contestan'} por correo. No salió nada.",
                motivo="ENTIDADES",
            )
    # 27-11-2026: solo a las direcciones que el gestor dejó marcadas.
    # 09-12-2026 (P-264, G-73). Yesid: «Cartera revisa las ocho direcciones antes del primer
    # envío real. No se manda nada "como está".» Las de la ficha de Cartera, que ningún
    # correo ha confirmado, ya no salen aunque el gestor diga que las revisó
    # (`confirmo_direcciones` ya no destraba nada): primero Cartera las confirma y se pasan
    # a la plantilla del correo (app/data/correo_de_respuesta_de_glosas.json), como las de
    # FAMISANAR. La prueba al buzón sí se puede.
    cr = {**cr, "para": a_quienes(cr, para)}
    if not prueba and cr.get("por_confirmar"):
        raise NoSeEnvia(
            f"Las direcciones de {entidad} salen de la ficha de Cartera, y Cartera todavía no "
            "las ha revisado. No se manda nada como está (P-264): cuando Cartera las confirme, "
            "se pasan a la plantilla del correo y ahí sí sale. No salió nada. La prueba al "
            "buzón sí se puede.",
            motivo="DIRECCIONES_POR_CONFIRMAR",
        )
    b = _el_buzon_listo(buzon, prueba)
    gi = cg.consecutivo_valido(consecutivo)

    # G-79: lo que frenaba cada escrito cuando el gestor decidió enviarlo igual.
    sin_listo: dict[int, str] = {}
    if not prueba and aunque_no_listo:
        for g in glosas:
            frena = lo_que_frena_el_escrito(db, g)
            if frena:
                sin_listo[g.id] = frena
    if not prueba:
        frenos = [
            (g, f)
            for g in glosas
            if (f := _lo_que_la_frena(db, g, entidad, reenviar, aunque_no_listo))
        ]
        if frenos and una:
            motivo, mensaje, _ = frenos[0][1]
            raise NoSeEnvia(mensaje, motivo=motivo)
        if frenos:
            raise _el_freno_del_paquete(frenos)
    # PN-92: el Excel de la entidad que lo pide (SANITAS), lleno ahora con la Bandeja.
    otros = _el_excel_de_la_entidad(
        db, cr, glosas, excel, usuario, prueba=prueba, aunque_no_listo=aunque_no_listo
    )

    elaborado = usuario.nombre or usuario.email or ""
    piezas: list[tuple[str, bytes]] = []
    sin_pdf: list[str] = []
    for g in glosas:
        hecho = pdf_radicable(db, g, elaborado=elaborado)
        if hecho is None:
            sin_pdf.append(g.factura or f"glosa {g.id}")
        else:
            piezas.append((g.factura or "", hecho[0]))
    if sin_pdf and una:
        raise NoSeEnvia(
            "La glosa no tiene respuesta en el motor: no hay PDF que enviar. Contéstela primero.",
            motivo="SIN_PDF",
        )
    if sin_pdf:
        raise NoSeEnvia(
            f"{las_facturas(sin_pdf)} no {'tiene' if len(sin_pdf) == 1 else 'tienen'} respuesta "
            "en el motor: no hay PDF que enviar. Contéstela primero. No salió nada.",
            motivo="SIN_PDF",
        )
    # Fase 2b: movido tal cual a `_enviar_el_correo_y_su_constancia`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _enviar_1 = _enviar_el_correo_y_su_constancia(
        ahora_utc=ahora_utc,
        b=b,
        contexto_ssl=contexto_ssl,
        cr=cr,
        db=db,
        entidad=entidad,
        gi=gi,
        glosas=glosas,
        otros=otros,
        piezas=piezas,
        primera=primera,
        prueba=prueba,
        una=una,
        usuario=usuario,
        valores_del_papel=valores_del_papel,
        g=locals().get("g", _NO_EXISTE),
    )
    constancia = _enviar_1["constancia"]
    enviado_en = _enviar_1["enviado_en"]
    nombradas = _enviar_1["nombradas"]
    resultado = _enviar_1["resultado"]
    if _enviar_1["correo"] is not _NO_EXISTE:
        correo = _enviar_1["correo"]
    if _enviar_1["e"] is not _NO_EXISTE:
        e = _enviar_1["e"]
    if _enviar_1["g"] is not _NO_EXISTE:
        g = _enviar_1["g"]
    if prueba:
        return resultado

    # Desde aquí el correo ya salió: nada de lo que siga puede tumbar la respuesta,
    # porque el gestor necesita la constancia y no debe volver a enviarlo.
    hora = _en_colombia(enviado_en)
    cuando = f"el {hora.strftime('%d/%m/%Y')} a las {hora.strftime('%H:%M')}"
    con_cuales = "" if una else f", en un solo correo con las facturas {nombradas} ({gi})"
    observacion = (
        f"Enviado por el motor desde {correo.desde} a {entidad} {cuando}{con_cuales}. "
        f"Asunto: {correo.asunto}. Identificador del mensaje: {correo.message_id}"
    )
    sin_radicar: list[str] = []
    error: Optional[Exception] = None
    for g in glosas:
        try:
            if g.id in sin_listo:
                quien = usuario.nombre or usuario.email or "el gestor"
                dejar_radicada(
                    db,
                    g,
                    usuario,
                    gi,
                    f"{observacion}. Se envió con el escrito NO LISTO PARA RADICAR por "
                    f"decisión de {quien} (G-79): {sin_listo[g.id]}",
                )
                _anotar_en_auditoria(
                    db,
                    usuario,
                    g,
                    "ENVIADA_NO_LISTA_POR_DECISION_DEL_GESTOR",
                    correo.message_id or "",
                    f"Enviada a {entidad} con el GI {gi} aunque el escrito estaba NO LISTO, "
                    f"por decisión de {quien}: {sin_listo[g.id]}",
                )
                continue
            dejar_radicada(db, g, usuario, gi, observacion)
        except Exception as e:  # noqa: BLE001 — el correo salió; se dice qué falta
            logger.exception(f"Glosa {g.id}: el correo salió pero no quedó radicada")
            db.rollback()
            sin_radicar.append(g.factura or f"glosa {g.id}")
            error = error or e
    if sin_radicar:
        tipo = type(error).__name__
        if una:
            resultado.aviso_carpeta = (
                f"El correo sí salió, pero la glosa no quedó radicada ({tipo}). Márquela "
                f"radicada a mano con el número {gi} y suba la constancia que se descargó."
            )
        else:
            resultado.aviso_carpeta = (
                f"El correo sí salió, pero estas facturas no quedaron radicadas ({tipo}): "
                f"{las_facturas(sin_radicar)}. Márquelas radicadas a mano con el número {gi} "
                "y arme la carpeta del GI con la constancia que se descargó."
            )
        return resultado
    try:
        try:
            filas = cg.filas_del_gi(db, gi, primera)
        except Exception:  # noqa: BLE001 — la evidencia vale más que el resumen (MG-27)
            logger.exception(f"Glosa {primera.id}: el resumen de la carátula de {gi} no se armó")
            db.rollback()
            filas = None
        # Lo de cada factura con su nombre en SOPORTES; la constancia y el correo, con la
        # primera. El PDF del GI se arma una sola vez, con todo (PN-87).
        guardados: list[str] = []
        ya_estaban: list[str] = []
        fuera: list[str] = []
        for i, (g, adjunto) in enumerate(zip(glosas, correo.adjuntos)):
            archivos = [adjunto]
            if i == 0:
                archivos = [
                    (resultado.nombre_constancia, constancia),
                    (resultado.nombre_eml, resultado.eml),
                    adjunto,
                    # PN-92: el Excel lleno que se le mandó a la entidad.
                    *((nombre, datos) for nombre, datos, _ in correo.otros),
                ]
            parte = cg.agregar_a_la_carpeta(gi, g.factura or "", archivos, armar_pdf=False)
            guardados += parte.guardados
            ya_estaban += parte.ya_estaban
            fuera += parte.fuera_del_pdf
        carpeta = cg.armar_la_carpeta(
            gi, resumen=filas, guardados=guardados, ya_estaban=ya_estaban, fuera_del_pdf=fuera
        )
        resultado.carpeta = carpeta
        from app.repositories.audit_repository import AuditRepository

        for g in glosas:
            AuditRepository(db).registrar(
                usuario_email=usuario.email,
                usuario_rol=usuario.rol,
                accion="CARPETA_GI",
                tabla="historial",
                registro_id=g.id,
                campo="consecutivo_gi",
                valor_anterior=None,
                valor_nuevo=gi,
                detalle=(
                    f"{gi}: {len(carpeta.guardados)} archivo(s) de {nombradas} en "
                    f"{carpeta.carpeta}; {gi}.pdf con {carpeta.hojas} hoja(s). Del envío por "
                    f"correo {correo.message_id}."
                ),
            )
    except Exception as e:  # noqa: BLE001 — el correo salió y quedó radicada
        logger.warning(
            f"Glosa {primera.id}: la carpeta de {gi} no se armó después del envío: {e!r}"
        )
        if isinstance(e, OSError):
            explicacion = cg.explicar_error_de_disco(e)
        elif isinstance(e, cg.NoSeArmoElPDF):
            explicacion = (
                f"los archivos quedaron en SOPORTES de {gi}, pero el PDF del GI no se armó "
                f"({e.causa})."
            )
        else:
            explicacion = f"{type(e).__name__}: {str(e)[:200]}."
        quedo = (
            "la glosa quedó radicada" if una else f"las {len(glosas)} facturas quedaron radicadas"
        )
        resultado.aviso_carpeta = (
            f"El correo sí salió y {quedo}, pero la carpeta del GI no se armó: "
            f"{explicacion} Ármela con «Carpeta del GI», con la constancia que se descargó."
        )
    return resultado


def lo_que_baja(r: ResultadoDelEnvio) -> tuple[bytes, str, str, dict[str, str]]:
    """Lo que devuelven las rutas del envío: la carpeta del GI en un ZIP (el envío de
    verdad) o la constancia en PDF (la prueba, o si la carpeta no se armó). Lo que pasó
    va en las cabeceras `X-Correo-*`. Devuelve (contenido, nombre, tipo, cabeceras)."""
    from urllib.parse import quote

    from app.services import carpeta_del_gi as cg

    cabeceras = {
        "X-Correo-Prueba": "1" if r.prueba else "0",
        "X-Correo-Para": quote("; ".join(r.para)),
        "X-Correo-Asunto": quote(r.asunto),
        "X-Correo-Message-Id": quote(r.message_id),
        "X-Correo-Respuesta": quote(r.respuesta[:300]),
        "X-Correo-Aviso": quote(r.aviso_carpeta),
        "X-Correo-Facturas": quote(las_facturas(r.facturas)),
    }
    if r.carpeta is not None:
        contenido = cg.zip_de_la_carpeta(r.carpeta.carpeta)
        nombre, tipo = f"{r.consecutivo}.zip", "application/zip"
        cabeceras["X-Carpeta-GI"] = quote(str(r.carpeta.carpeta))
        cabeceras["X-Hojas-GI"] = str(r.carpeta.hojas)
    else:
        contenido, nombre, tipo = r.constancia, r.nombre_constancia, "application/pdf"
    cabeceras["Content-Disposition"] = f'attachment; filename="{nombre}"'
    return contenido, nombre, tipo, cabeceras
