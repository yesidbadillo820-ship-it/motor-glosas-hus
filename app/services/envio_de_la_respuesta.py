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


def nombre_del_adjunto(glosa: Any) -> str:
    """El PDF va con el número de la factura por nombre (P-160), como en la ventana
    (`adjuntoDelCorreo`)."""
    return f"{getattr(glosa, 'factura', None) or 'respuesta'}.pdf"


@dataclass
class Correo:
    desde: str
    para: list[str]
    asunto: str
    texto: str
    adjunto: str
    pdf: bytes = field(repr=False)
    message_id: str
    #: El correo tal cual sale, en el formato de los .eml. Se arma una sola vez: lo
    #: que se le entrega a Gmail y lo que se guarda en SOPORTES son los mismos bytes.
    eml: bytes = field(repr=False)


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
) -> Correo:
    """El correo de la entidad con sus datos puestos y el PDF pegado.

    `glosado` y `aceptado`: los de la carátula del PDF que se pega
    (`respuesta_del_concepto.valores_del_papel`). Sin ellos, los de la glosa."""
    factura = getattr(glosa, "factura", None) or ""
    if glosado is None:
        glosado = getattr(glosa, "valor_objetado", 0)
    if aceptado is None:
        aceptado = getattr(glosa, "valor_aceptado", 0)
    asunto = con_los_datos(cr.get("asunto", ""), gi, factura, glosado, aceptado)
    texto = con_los_datos(cr.get("texto", ""), gi, factura, glosado, aceptado)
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
    adjunto = nombre_del_adjunto(glosa)
    mensaje.add_attachment(pdf, maintype="application", subtype="pdf", filename=adjunto)
    return Correo(
        desde=desde,
        para=para,
        asunto=asunto,
        texto=texto,
        adjunto=adjunto,
        pdf=pdf,
        message_id=message_id,
        eml=mensaje.as_bytes(policy=_politica(asunto, desde, para)),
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
                pass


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
    filas = [
        ["Entidad", p(entidad)],
        ["Factura", p(factura)],
        ["Consecutivo", p(gi)],
        ["De", p(correo.desde)],
        ["Para", p("; ".join(correo.para))],
        ["Fecha y hora", p(hora.strftime("%d/%m/%Y %H:%M:%S") + " (hora de Colombia)")],
        ["Asunto", p(correo.asunto)],
        ["Identificador del mensaje", p(correo.message_id)],
        ["Lo que contestó Gmail al recibirlo", p(respuesta)],
        ["Envió", p(f"{usuario}, con el Motor de Glosas")],
    ]
    adjuntos = [
        ["Adjunto", "Tamaño", "Huella SHA-256"],
        [
            p(correo.adjunto),
            p(f"{len(correo.pdf):,} bytes".replace(",", ".")),
            p(huella(correo.pdf), tenue),
        ],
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
) -> ResultadoDelEnvio:
    """Envía la respuesta de la glosa a su entidad (o la prueba al mismo buzón), guarda
    la evidencia y, si es de verdad, la deja radicada con el GI y arma su carpeta.

    Levanta `NoSeEnvia` (y sus hijas) con el mensaje para el gestor, y
    `carpeta_del_gi.DatoMalo` si el GI no tiene la forma de un GI."""
    from app.core.tz import ahora_utc
    from app.services import carpeta_del_gi as cg
    from app.services import veredicto_guardado
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA
    from app.services.bandeja_glosas import _entidad, correo_de_la_glosa
    from app.services.pdf_radicable import pdf_radicable
    from app.services.radicacion_eps import dejar_radicada, esta_radicada_ante_la_entidad

    entidad = _entidad(glosa) or glosa.eps or "la entidad"
    cr = correo_de_la_glosa(glosa)
    if not cr:
        raise NoSeEnvia(
            f"{entidad} no se contesta por correo: el motor solo envía a las entidades de la "
            "plantilla de correo (P-160).",
            motivo="SIN_CORREO",
        )
    entidad = cr.get("entidad") or entidad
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
    gi = cg.consecutivo_valido(consecutivo)

    if not prueba:
        if (glosa.workflow_state or "").upper() == ESTADO_CUARENTENA:
            raise NoSeEnvia(
                "Es un borrador del piloto automático y nadie lo ha liberado: revíselo y "
                "libérelo primero («Liberar»). Sin ese clic no sale a la entidad.",
                motivo="BORRADOR",
            )
        if veredicto_guardado.leer(glosa).get("estado") == veredicto_guardado.NO_LISTO:
            raise NoSeEnvia(
                "El escrito está NO LISTO PARA RADICAR: arréglelo antes de enviarlo a la "
                "entidad. La prueba al buzón sí se puede.",
                motivo="NO_LISTO",
            )
        if not reenviar:
            if esta_radicada_ante_la_entidad(glosa):
                raise NoSeEnvia(
                    f"Ya está radicada ante {entidad} (N° {glosa.numero_radicado or 'sin número'}). "
                    "Si de verdad hay que mandarle el correo otra vez, confirme el reenvío.",
                    motivo="YA_RADICADA",
                )
            antes = envio_anterior(db, glosa.id)
            if antes is not None:
                cuando = (
                    _en_colombia(antes.timestamp).strftime("%d/%m/%Y %H:%M")
                    if antes.timestamp
                    else "antes"
                )
                raise NoSeEnvia(
                    f"Ya se le envió este correo a {entidad} el {cuando} ({antes.usuario_email}). "
                    "Si de verdad hay que mandarlo otra vez, confirme el reenvío.",
                    motivo="YA_ENVIADO",
                )

    hecho = pdf_radicable(db, glosa, elaborado=(usuario.nombre or usuario.email or ""))
    if hecho is None:
        raise NoSeEnvia(
            "La glosa no tiene respuesta en el motor: no hay PDF que enviar. Contéstela primero.",
            motivo="SIN_PDF",
        )
    pdf, _ = hecho
    # 26-11-2026 (HUS0000577566): las cifras del correo son las de la carátula del PDF
    # que va pegado, no las de la ficha de la glosa.
    from app.services.respuesta_del_concepto import valores_del_papel

    valores = valores_del_papel(db, glosa)
    correo = armar_el_correo(
        cr,
        glosa,
        gi,
        pdf,
        b.desde,
        prueba=prueba,
        glosado=valores.objetado,
        aceptado=valores.aceptado,
    )
    contexto = "prueba" if prueba else "respuesta-glosa"
    try:
        respuesta = entregar(correo, b, contexto_ssl=contexto_ssl)
    except EnvioDudoso as e:
        _anotar_en_envios(db, correo.para, correo.asunto, contexto, False, e.mensaje)
        if not prueba:
            _anotar_en_auditoria(
                db, usuario, glosa, ACCION_DUDOSA, correo.message_id,
                f"{correo.asunto} | Para: {'; '.join(correo.para)} | {e.mensaje}",
            )  # fmt: skip
        raise
    except NoSeEnvia as e:
        _anotar_en_envios(db, correo.para, correo.asunto, contexto, False, e.mensaje)
        raise

    enviado_en = ahora_utc()
    factura = glosa.factura or ""
    constancia = constancia_del_envio(
        correo,
        entidad=entidad,
        factura=factura,
        gi=gi,
        respuesta=respuesta,
        enviado_en=enviado_en,
        usuario=usuario.nombre or usuario.email,
        prueba=prueba,
    )
    _anotar_en_envios(db, correo.para, correo.asunto, contexto, True)
    _anotar_en_auditoria(
        db,
        usuario,
        glosa,
        ACCION_PRUEBA if prueba else ACCION_REAL,
        correo.message_id,
        f"{'Prueba al buzón' if prueba else 'A ' + entidad}: {correo.asunto} | Para: "
        f"{'; '.join(correo.para)} | Desde: {correo.desde} | Gmail: {respuesta} | "
        f"Adjunto: {correo.adjunto} (SHA-256 {huella(pdf)})",
    )
    sufijo = "prueba-" if prueba else ""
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
        nombre_constancia=f"constancia-{sufijo}envio-correo-{factura}.pdf",
        eml=correo.eml,
        nombre_eml=f"correo-{sufijo}enviado-{factura}.eml",
        pdf=pdf,
        nombre_pdf=correo.adjunto,
    )
    logger.info(
        f"Glosa {glosa.id}: {'prueba' if prueba else 'respuesta'} enviada por correo a "
        f"{'; '.join(correo.para)} ({correo.message_id}) por {usuario.email}"
    )
    if prueba:
        return resultado

    # Desde aquí el correo ya salió: nada de lo que siga puede tumbar la respuesta,
    # porque el gestor necesita la constancia y no debe volver a enviarlo.
    hora = _en_colombia(enviado_en)
    try:
        dejar_radicada(
            db,
            glosa,
            usuario,
            gi,
            f"Enviado por el motor desde {correo.desde} a {entidad} el "
            f"{hora.strftime('%d/%m/%Y')} a las {hora.strftime('%H:%M')}. Asunto: "
            f"{correo.asunto}. Identificador del mensaje: {correo.message_id}",
        )
    except Exception as e:  # noqa: BLE001 — el correo salió; se dice qué falta
        logger.exception(f"Glosa {glosa.id}: el correo salió pero no quedó radicada")
        db.rollback()
        resultado.aviso_carpeta = (
            f"El correo sí salió, pero la glosa no quedó radicada ({type(e).__name__}). "
            f"Márquela radicada a mano con el número {gi} y suba la constancia que se descargó."
        )
        return resultado
    try:
        try:
            filas = cg.filas_del_gi(db, gi, glosa)
        except Exception:  # noqa: BLE001 — la evidencia vale más que el resumen (MG-27)
            logger.exception(f"Glosa {glosa.id}: el resumen de la carátula de {gi} no se armó")
            db.rollback()
            filas = None
        carpeta = cg.agregar_a_la_carpeta(
            gi,
            factura,
            [
                (resultado.nombre_constancia, constancia),
                (resultado.nombre_eml, resultado.eml),
                (resultado.nombre_pdf, pdf),
            ],
            resumen=filas,
        )
        resultado.carpeta = carpeta
        from app.repositories.audit_repository import AuditRepository

        AuditRepository(db).registrar(
            usuario_email=usuario.email,
            usuario_rol=usuario.rol,
            accion="CARPETA_GI",
            tabla="historial",
            registro_id=glosa.id,
            campo="consecutivo_gi",
            valor_anterior=None,
            valor_nuevo=gi,
            detalle=(
                f"{gi}: {len(carpeta.guardados)} archivo(s) de {factura} en {carpeta.carpeta}; "
                f"{gi}.pdf con {carpeta.hojas} hoja(s). Del envío por correo {correo.message_id}."
            ),
        )
    except Exception as e:  # noqa: BLE001 — el correo salió y quedó radicada
        logger.warning(f"Glosa {glosa.id}: la carpeta de {gi} no se armó después del envío: {e!r}")
        if isinstance(e, OSError):
            explicacion = cg.explicar_error_de_disco(e)
        elif isinstance(e, cg.NoSeArmoElPDF):
            explicacion = (
                f"los archivos quedaron en SOPORTES de {gi}, pero el PDF del GI no se armó "
                f"({e.causa})."
            )
        else:
            explicacion = f"{type(e).__name__}: {str(e)[:200]}."
        resultado.aviso_carpeta = (
            "El correo sí salió y la glosa quedó radicada, pero la carpeta del GI no se armó: "
            f"{explicacion} Ármela con «Carpeta del GI», con la constancia que se descargó."
        )
    return resultado
