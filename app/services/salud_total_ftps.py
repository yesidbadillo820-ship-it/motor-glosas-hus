"""«⬆ Subir a Salud Total»: el RTAGLOSA a RESPUESTA_GLOSA por FTP con TLS (PN-90).

Yesid, 30-11-2026, después de subir con FileZilla el archivo de la HUS0000566818 y la
HUS0000568783: «pero la idea es que el motor la suba de una vez a filezilla y tome
pantallazo». Ese mismo día ya había escogido, a «¿Quién sube el archivo a la carpeta
RESPUESTA_GLOSA de Salud Total?», «Robot desde la ventana»: «Marcar radicada» arma el
TXT con lo de la Bandeja, lo sube por la conexión segura con la clave guardada en el PC,
comprueba que quedó en la carpeta y arma la evidencia y la carpeta del GI. Primero un
piloto y con su orden.

Lo que hace `subir_y_radicar`, desde la ventana de «Marcar radicada»:
1. Arma el archivo con la notificación y lo contestado en la Bandeja, igual que
   «⬇ Descargar el archivo» (`salud_total_desde_la_bandeja.armar`).
2. Entra al FTP de Salud Total con el servidor, el usuario y la clave del usuario de
   Windows del PC (SALUDTOTAL_FTP_HOST, SALUDTOTAL_FTP_USER, SALUDTOTAL_FTP_PASSWORD),
   como la clave de FOMAG. El motor nunca la escribe, ni en la base ni en la pantalla.
3. Mira si el archivo ya está en la carpeta. Si está, no lo pisa: para y lo dice.
4. Lo sube, y comprueba con el comando SIZE del servidor que tiene el tamaño del
   archivo. Esa respuesta no necesita el listado de la carpeta, que el 30-11-2026
   falló en FileZilla justo después de una transferencia completa («GnuTLS -110: The
   TLS connection was non-properly terminated»). Si el tamaño no cuadra, no queda
   por subido y nada queda radicado.
5. Arma el pantallazo: la imagen de lo que contestó el servidor (la carpeta, el
   archivo, los dos tamaños, la hora y la huella).
6. Deja radicadas con el GI las facturas que van en el archivo, y guarda en la carpeta
   del GI el pantallazo y el TXT que se subió, como el envío por correo (P-258).

El ensayo (`ensayo=True`, «🔌 Probar la conexión») entra, abre la carpeta y la lee,
pero no sube nada ni toca la base: sirve para probar la clave antes del piloto.

El piloto (01-12-2026, con la orden de Yesid) mostró cómo es el servidor de verdad:
Microsoft FTP Service con TLS 1.2, que a veces cierra la conexión de los datos cuando el
robot la va a cifrar («425 Cannot open data connection»; pasó 2 de 4 veces). Por eso:
- si la corta antes de recibir nada, el robot vuelve a intentar en una conexión nueva,
  como FileZilla (`INTENTOS`); si alcanzó a mandar algo, no lo repite;
- la comprobación (SIZE, MDTM y el listado) va en otra conexión: en la que tuvo el corte,
  la respuesta de la falla le llega a la orden siguiente y todo queda corrido (a las 08:58
  el «550» que salió en el listado era la respuesta a MDTM);
- si el listado se corta, se vuelve a pedir una vez en otra conexión.
"""

from __future__ import annotations

import base64
import ftplib
import hashlib
import io
import os
import re
import ssl
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Optional

from app.core.logging_utils import logger

#: La carpeta del servidor, del pantallazo de FileZilla del 30-11-2026
#: («Sitio remoto: /FactElectronica/900006037/RESPUESTA_GLOSA»). Se puede cambiar con
#: SALUDTOTAL_FTP_CARPETA.
CARPETA_POR_DEFECTO = "/FactElectronica/900006037/RESPUESTA_GLOSA"

#: Cuánto se espera al servidor en cada paso.
SEGUNDOS = 40

#: Cuántos renglones del listado van en el pantallazo.
RENGLONES_DEL_LISTADO = 40

ACCION = "SUBIR_A_SALUD_TOTAL"

#: Cuántas veces se intenta subir el archivo si Salud Total corta la conexión de los
#: datos antes de recibir nada (01-12-2026: la cortó 2 de 4 veces).
INTENTOS = 3
#: Segundos entre un intento y otro.
PAUSA = 3.0

# Las variables del usuario de Windows del PC, como FOMAG_USER y FOMAG_PASSWORD.
V_HOST = "SALUDTOTAL_FTP_HOST"
V_USUARIO = "SALUDTOTAL_FTP_USER"
V_CLAVE = "SALUDTOTAL_FTP_PASSWORD"
V_PUERTO = "SALUDTOTAL_FTP_PORT"
V_CARPETA = "SALUDTOTAL_FTP_CARPETA"
V_IMPLICITO = "SALUDTOTAL_FTP_IMPLICITO"
V_HUELLA = "SALUDTOTAL_FTP_HUELLA"

COMO_SE_GUARDA = (
    "En este PC no están guardados el servidor, el usuario y la clave del FTP de Salud "
    "Total (SALUDTOTAL_FTP_HOST, SALUDTOTAL_FTP_USER y SALUDTOTAL_FTP_PASSWORD, en el "
    "usuario de Windows que corre el motor). Guárdelos con el comando de "
    "docs/SALUD_TOTAL_DESDE_LA_BANDEJA.md (PowerShell normal, sin administrador) y vuelva "
    "a intentarlo. Mientras tanto, baje el archivo y súbalo con FileZilla."
)

#: «RTAGLOSA_900006037_30112026_1.txt»: el nombre que arma `nombre_del_archivo`.
_NOMBRE_VALIDO = re.compile(r"^RTAGLOSA_\d{6,12}_\d{8}_\d{1,3}\.txt$")


class NoSeSubio(Exception):
    """No se subió (o no se comprobó que quedó): se dice por qué y qué hacer.

    `pantallazo`: la imagen de lo que alcanzó a contestar el servidor, si la hay."""

    def __init__(
        self,
        mensaje: str,
        motivo: str = "NO_SE_SUBIO",
        codigo_http: int = 502,
        pantallazo: bytes = b"",
    ) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.motivo = motivo
        self.codigo_http = codigo_http
        self.pantallazo = pantallazo

    @property
    def pantallazo_b64(self) -> str:
        return base64.b64encode(self.pantallazo).decode("ascii") if self.pantallazo else ""


# ─── Los datos de la conexión ────────────────────────────────────────────────


def _variable(nombre: str) -> str:
    """La variable del entorno o, en Windows, la del usuario guardada en el registro.

    El motor pudo arrancar antes de que se guardara la clave: entonces no la trae en
    su entorno, pero Windows sí la tiene (como el robot de FOMAG)."""
    valor = (os.environ.get(nombre) or "").strip()
    if valor or os.name != "nt":
        return valor
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as llave:
            guardado, _ = winreg.QueryValueEx(llave, nombre)
        return str(guardado or "").strip()
    except OSError:
        return ""


@dataclass(frozen=True)
class Conexion:
    """Con qué se entra al FTP. La clave no sale en el `repr` ni en ningún mensaje."""

    host: str
    usuario: str
    clave: str = field(repr=False)
    puerto: int = 21
    carpeta: str = CARPETA_POR_DEFECTO
    implicito: bool = False
    #: La huella SHA-256 del certificado del servidor, si se fijó (SALUDTOTAL_FTP_HUELLA).
    huella: str = ""

    @property
    def servidor(self) -> str:
        return f"{self.host}:{self.puerto}"


def huella_limpia(texto: str) -> str:
    """«AA:BB:…» o «aabb…» → «aabb…»: como la muestra FileZilla o como la copia uno."""
    return re.sub(r"[^0-9a-f]", "", (texto or "").lower())


def conexion_del_pc() -> Conexion:
    """La conexión guardada en el usuario de Windows del PC, o `NoSeSubio` con cómo
    guardarla."""
    host = _variable(V_HOST)
    usuario = _variable(V_USUARIO)
    clave = _variable(V_CLAVE)
    if not (host and usuario and clave):
        raise NoSeSubio(COMO_SE_GUARDA, "SIN_CLAVE", 409)
    host = re.sub(r"^[a-z]+://", "", host.strip(), flags=re.IGNORECASE).strip().strip("/")
    implicito = _variable(V_IMPLICITO).lower() in ("1", "si", "sí", "true")
    texto_puerto = _variable(V_PUERTO)
    if re.search(r":\d+$", host):
        host, del_host = host.rsplit(":", 1)
        texto_puerto = texto_puerto or del_host
    try:
        puerto = int(texto_puerto) if texto_puerto else (990 if implicito else 21)
    except ValueError:
        puerto = 0
    if not 0 < puerto < 65536:
        raise NoSeSubio(
            f"{V_PUERTO} no es un puerto («{texto_puerto}»). Déjelo vacío: FileZilla usa el 21.",
            "CONFIGURACION",
            409,
        )
    carpeta = (_variable(V_CARPETA) or CARPETA_POR_DEFECTO).replace("\\", "/").strip()
    if ".." in carpeta.split("/"):
        raise NoSeSubio(f"La carpeta «{carpeta}» no es válida.", "CONFIGURACION", 409)
    huella = huella_limpia(_variable(V_HUELLA))
    if huella and len(huella) != 64:
        raise NoSeSubio(
            f"{V_HUELLA} debe ser la huella SHA-256 del certificado (64 letras y números, "
            "como la muestra FileZilla). Revise la que guardó.",
            "CONFIGURACION",
            409,
        )
    return Conexion(
        host=host,
        usuario=usuario,
        clave=clave,
        puerto=puerto,
        carpeta=carpeta,
        implicito=implicito,
        huella=huella,
    )


# ─── El FTP con TLS ──────────────────────────────────────────────────────────


class FTPDeSaludTotal(ftplib.FTP_TLS):
    """FTP con TLS, como el de FileZilla, con tres ajustes:

    - el modo implícito (puerto 990), si se pide;
    - la conexión de datos reusa la sesión TLS de la de control: hay servidores que
      lo exigen y, si no, no dejan ni listar ni subir;
    - si el servidor cierra una conexión de datos sin el aviso de TLS, la
      transferencia no se cae por eso: lo que vale es la respuesta del servidor
      («226») y, después, el tamaño que dice SIZE. Es el error que mostró FileZilla
      el 30-11-2026 al listar la carpeta («GnuTLS -110»)."""

    def __init__(self, *, implicito: bool = False, **kwargs: Any) -> None:
        self._implicito = implicito
        self._sock = None
        super().__init__(**kwargs)

    # En el implícito, el socket se envuelve en TLS desde que se conecta.
    @property
    def sock(self):  # type: ignore[override]
        return self._sock

    @sock.setter
    def sock(self, valor) -> None:
        if valor is not None and self._implicito and not isinstance(valor, ssl.SSLSocket):
            valor = self.context.wrap_socket(valor, server_hostname=self.host)
        self._sock = valor

    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            sesion = getattr(self.sock, "session", None)
            conn = self.context.wrap_socket(conn, server_hostname=self.host, session=sesion)
        return conn, size

    @staticmethod
    def cerrar_datos(conn: Any) -> None:
        """Cierra el TLS de la conexión de datos sin caerse si el servidor no lo cierra
        bien: lo que vale es su respuesta en la conexión de control."""
        if hasattr(conn, "unwrap"):
            try:
                conn.unwrap()
            except (ssl.SSLError, OSError):
                pass  # adorno: el servidor cerró sin el aviso de TLS; manda su «226»

    def storbinary(self, cmd, fp, blocksize=8192, callback=None, rest=None):
        self.voidcmd("TYPE I")
        with self.transfercmd(cmd, rest) as conn:
            while True:
                bloque = fp.read(blocksize)
                if not bloque:
                    break
                conn.sendall(bloque)
                if callback:
                    callback(bloque)
            self.cerrar_datos(conn)
        return self.voidresp()

    def retrlines(self, cmd, callback=None):
        if callback is None:
            callback = ftplib.print_line
        self.sendcmd("TYPE A")
        with self.transfercmd(cmd) as conn:
            fp = conn.makefile("r", encoding=self.encoding)
            try:
                while True:
                    try:
                        linea = fp.readline(self.maxline + 1)
                    except (ssl.SSLError, OSError):
                        break  # el servidor cortó el listado sin el aviso de TLS
                    if not linea:
                        break
                    callback(linea.rstrip("\r\n"))
            finally:
                fp.close()
            self.cerrar_datos(conn)
        return self.voidresp()


def _conectar(c: Conexion, *, fabrica: Optional[Callable[..., Any]] = None) -> Any:
    """Entra al servidor: TLS primero, la huella del certificado si se fijó, y solo
    después el usuario y la clave. Los datos también van cifrados (PROT P)."""
    contexto = ssl.create_default_context()
    if c.huella:
        # El certificado se reconoce por su huella, no por quién lo firmó.
        contexto.check_hostname = False
        contexto.verify_mode = ssl.CERT_NONE
    ftp = (fabrica or FTPDeSaludTotal)(implicito=c.implicito, context=contexto, timeout=SEGUNDOS)
    ftp.connect(c.host, c.puerto, timeout=SEGUNDOS)
    if not c.implicito:
        ftp.auth()
    if c.huella:
        der = ftp.sock.getpeercert(binary_form=True) or b""
        if hashlib.sha256(der).hexdigest() != c.huella:
            try:
                ftp.close()
            except Exception:  # noqa: BLE001 — adorno: ya se va a decir que no
                pass
            raise NoSeSubio(
                f"El certificado de {c.host} no es el que se guardó en {V_HUELLA}: el motor "
                "no le manda la clave a un servidor que no reconoce. Si Salud Total cambió "
                "el certificado, FileZilla lo va a avisar: compare la huella con Cartera.",
                "CERTIFICADO",
                502,
            )
    ftp.login(c.usuario, c.clave)
    ftp.prot_p()
    return ftp


# ─── Subir y comprobar ───────────────────────────────────────────────────────


@dataclass
class Constancia:
    """Lo que hizo el motor en el servidor y lo que el servidor contestó."""

    servidor: str
    carpeta: str
    nombre: str
    bytes_archivo: int
    huella_archivo: str
    ensayo: bool
    cuando: datetime
    ya_estaba: bool = False
    bytes_servidor: Optional[int] = None
    hora_servidor: str = ""
    respuesta_servidor: str = ""
    listado: list[str] = field(default_factory=list)
    listado_fallo: str = ""
    #: Cuántas veces se intentó subir (0 en el ensayo).
    intentos: int = 0
    #: Lo que dijo cada intento que el servidor cortó antes de recibir el archivo.
    cortes: list[str] = field(default_factory=list)

    @property
    def quedo(self) -> bool:
        """Quedó en el servidor: no es el ensayo y el servidor dice el mismo tamaño."""
        return (not self.ensayo) and self.bytes_servidor == self.bytes_archivo

    @property
    def todo_fueron_cortes(self) -> bool:
        """Salud Total cortó todos los intentos antes de recibir nada: no se subió (a lo
        sumo quedó el archivo vacío que crean algunos servidores con el STOR)."""
        return (
            not self.ensayo
            and self.bytes_servidor in (None, 0)
            and self.intentos > 0
            and len(self.cortes) == self.intentos
        )

    def para_la_ventana(self) -> dict:
        return {
            "servidor": self.servidor,
            "carpeta": self.carpeta,
            "nombre": self.nombre,
            "bytes_archivo": self.bytes_archivo,
            "bytes_servidor": self.bytes_servidor,
            "hora_servidor": self.hora_servidor,
            "huella_archivo": self.huella_archivo,
            "ya_estaba": self.ya_estaba,
            "respuesta_servidor": self.respuesta_servidor,
            "listado": list(self.listado),
            "listado_fallo": self.listado_fallo,
            "intentos": self.intentos,
            "cortes": list(self.cortes),
        }


def _ahora_en_colombia() -> datetime:
    from app.core.tz import ahora_bogota

    return ahora_bogota()


def _sin_clave(texto: Any, c: Conexion) -> str:
    """Un mensaje del servidor, sin la clave por si la repite (no debería)."""
    t = str(texto or "").strip()
    return t.replace(c.clave, "•••") if c.clave else t


def _tamano(ftp: Any, nombre: str) -> Optional[int]:
    """El tamaño que dice el servidor (SIZE), o None si el archivo no está."""
    try:
        ftp.voidcmd("TYPE I")
        tamano = ftp.size(nombre)
    except (ftplib.Error, OSError, EOFError, ValueError):
        return None
    return int(tamano) if tamano is not None else None


def _hora(ftp: Any, nombre: str) -> str:
    """La hora del archivo en el servidor (MDTM, en UTC), en hora de Colombia."""
    try:
        respuesta = str(ftp.sendcmd(f"MDTM {nombre}") or "")
    except (ftplib.Error, OSError, EOFError):
        return ""
    m = re.match(r"^213\s+(\d{14})", respuesta)
    if not m:
        return ""
    from app.core.tz import TZ_BOGOTA

    utc = datetime.strptime(m.group(1), "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    return utc.astimezone(TZ_BOGOTA).strftime("%d/%m/%Y %H:%M:%S") + " (hora de Colombia)"


def _leer_la_carpeta(ftp: Any, constancia: Constancia) -> Optional[BaseException]:
    """El listado de la carpeta para el pantallazo. Si el servidor no deja leerlo, se
    anota por qué: la prueba de que quedó es SIZE, no el listado. Devuelve el error, si
    lo hubo, para volver a pedirlo en otra conexión cuando fue un corte."""
    renglones: list[str] = []
    falla: Optional[BaseException] = None
    try:
        ftp.retrlines("LIST", renglones.append)
    except (ftplib.Error, OSError, EOFError) as e:
        constancia.listado_fallo = f"{type(e).__name__}: {e}"[:300]
        falla = e
    del_archivo = [r for r in renglones if constancia.nombre in r]
    otros = [r for r in renglones if constancia.nombre not in r]
    cabe = max(0, RENGLONES_DEL_LISTADO - len(del_archivo))
    constancia.listado = otros[-cabe:] + del_archivo if cabe else del_archivo
    return falla


def _es_un_corte(e: BaseException) -> bool:
    """El servidor cortó la conexión, o dijo que no la pudo abrir (un 4xx, como el «425
    Cannot open data connection»): eso se puede repetir. Un 5xx es un no definitivo
    (permisos, carpeta, el archivo) y no se repite."""
    return isinstance(e, (OSError, EOFError, ftplib.error_temp))


def _cerrar(ftp: Any) -> None:
    try:
        ftp.quit()
    except Exception:  # noqa: BLE001 — adorno: la sesión ya terminó su trabajo
        try:
            ftp.close()
        except Exception:  # noqa: BLE001 — adorno: la conexión ya se perdió; no hay más que cerrar
            pass


@contextmanager
def _sesion(c: Conexion, entrar: Callable[[Conexion], Any]):
    """Una conexión con la carpeta ya abierta, que se cierra al salir. Si no se puede
    entrar, se dice como lo entiende el auditor: la clave, el certificado, la red o la
    carpeta."""
    try:
        ftp = entrar(c)
    except NoSeSubio:
        raise
    except ftplib.error_perm as e:
        raise NoSeSubio(
            f"El servidor de Salud Total ({c.host}) no aceptó el usuario o la clave que "
            f"están guardados en el PC (contestó «{_sin_clave(e, c)}»). Revise que con esos "
            "mismos datos entre FileZilla; si cambió la clave, vuelva a guardarla.",
            "CLAVE",
            502,
        ) from e
    except ssl.SSLCertVerificationError as e:
        raise NoSeSubio(
            f"Windows no reconoce el certificado de {c.host} "
            f"({getattr(e, 'verify_message', '') or e}). Si FileZilla le mostró "
            f"«Certificado desconocido», copie de ahí la huella SHA-256 y guárdela en "
            f"{V_HUELLA}.",
            "CERTIFICADO",
            502,
        ) from e
    except (OSError, EOFError, ftplib.Error) as e:
        raise NoSeSubio(
            f"No se pudo entrar al servidor de Salud Total ({c.servidor}): "
            f"{type(e).__name__}: {_sin_clave(e, c)}. Revise que FileZilla sí entre desde "
            "este PC; si entra, avise con la hora.",
            "SIN_CONEXION",
            502,
        ) from e
    try:
        try:
            ftp.cwd(c.carpeta)
        except (ftplib.Error, OSError, EOFError) as e:
            raise NoSeSubio(
                f"En el servidor no se pudo abrir la carpeta {c.carpeta} ({_sin_clave(e, c)}).",
                "CARPETA",
                502,
            ) from e
        yield ftp
    finally:
        _cerrar(ftp)


def _volver_a_leer(c: Conexion, entrar: Callable[[Conexion], Any], constancia: Constancia) -> None:
    """Pide el listado otra vez, en otra conexión: en la que tuvo el corte, la respuesta
    de la falla le llega a la orden siguiente. Si tampoco se deja, queda el primer error."""
    primero = constancia.listado_fallo
    try:
        with _sesion(c, entrar) as ftp:
            constancia.listado_fallo = ""
            _leer_la_carpeta(ftp, constancia)
    except NoSeSubio:
        constancia.listado_fallo = primero


def subir(
    contenido: bytes,
    nombre: str,
    *,
    conexion: Optional[Conexion] = None,
    ensayo: bool = False,
    conectar: Optional[Callable[[Conexion], Any]] = None,
    ahora: Optional[datetime] = None,
) -> Constancia:
    """Sube `contenido` como `nombre` a la carpeta del FTP de Salud Total y comprueba con
    SIZE, en otra conexión, que quedó. Con `ensayo`, solo entra, abre la carpeta y la lee.

    Si el servidor corta la conexión de los datos antes de recibir nada, vuelve a
    intentar hasta `INTENTOS` veces, cada una en una conexión nueva (01-12-2026). Si
    alcanzó a mandar algo, no lo repite: lo que vale es lo que el servidor diga."""
    if not _NOMBRE_VALIDO.match(nombre or ""):
        raise NoSeSubio(f"«{nombre}» no es el nombre de un RTAGLOSA.", "NOMBRE", 400)
    if not ensayo and not contenido:
        raise NoSeSubio("El archivo está vacío: no se sube.", "VACIO", 400)
    c = conexion or conexion_del_pc()
    constancia = Constancia(
        servidor=c.servidor,
        carpeta=c.carpeta,
        nombre=nombre,
        bytes_archivo=len(contenido or b""),
        huella_archivo=hashlib.sha256(contenido or b"").hexdigest(),
        ensayo=ensayo,
        cuando=ahora or _ahora_en_colombia(),
    )
    entrar = conectar or _conectar
    if ensayo:
        with _sesion(c, entrar) as ftp:
            previo = _tamano(ftp, nombre)
            # Uno vacío no es una respuesta: la subida lo reemplaza (abajo).
            constancia.ya_estaba = bool(previo)
            constancia.bytes_servidor = previo
            if previo is not None:
                constancia.hora_servidor = _hora(ftp, nombre)
            falla = _leer_la_carpeta(ftp, constancia)
        if falla is not None and _es_un_corte(falla):
            _volver_a_leer(c, entrar, constancia)
        return constancia

    for intento in range(1, INTENTOS + 1):
        constancia.intentos = intento
        otra_vez = False
        with _sesion(c, entrar) as ftp:
            previo = _tamano(ftp, nombre)
            if previo:
                if intento == 1:
                    constancia.ya_estaba = True
                    raise NoSeSubio(
                        f"En {c.carpeta} ya hay un archivo {nombre} ({_miles(previo)} bytes): el "
                        "motor no lo pisa. Si es el que se subió hoy, ya está en Salud Total; si "
                        "es otro, el nuevo necesita otro número al final (P-273): pregunte en "
                        "Cartera.",
                        "YA_ESTA",
                        409,
                    )
                break  # apareció con algo después de un corte: se mira abajo y no se pisa
            # Si está vacío (0 bytes), no es una respuesta: lo dejó un corte (hay servidores
            # que crean el archivo con el STOR aunque no reciban nada) y se reemplaza.
            fuente = io.BytesIO(contenido)
            try:
                constancia.respuesta_servidor = str(ftp.storbinary(f"STOR {nombre}", fuente) or "")
            except (ftplib.Error, OSError, EOFError) as e:
                # Pudo quedar a medias: lo que vale es lo que el servidor diga después.
                constancia.respuesta_servidor = f"{type(e).__name__}: {_sin_clave(e, c)}"[:300]
                if fuente.tell() == 0 and _es_un_corte(e):
                    constancia.cortes.append(constancia.respuesta_servidor)
                    otra_vez = intento < INTENTOS
        if not otra_vez:
            break
        logger.warning(
            f"Salud Total FTP: el servidor cortó el intento {intento} de subir {nombre} antes de "
            f"recibirlo ({constancia.respuesta_servidor}); se vuelve a intentar"
        )
        time.sleep(PAUSA)

    # La comprobación va en otra conexión: después de un corte, en la que se usó para
    # subir la respuesta de la falla («425 Cannot open data connection.») le llega a la
    # orden siguiente, y SIZE, MDTM y el listado quedan corridos (01-12-2026, 08:58).
    try:
        with _sesion(c, entrar) as ftp:
            constancia.bytes_servidor = _tamano(ftp, nombre)
            if constancia.bytes_servidor is not None:
                constancia.hora_servidor = _hora(ftp, nombre)
            falla = _leer_la_carpeta(ftp, constancia)
    except NoSeSubio as e:
        constancia.listado_fallo = f"No se pudo volver a entrar para comprobarlo: {e.mensaje}"[:300]
        return constancia
    if falla is not None and _es_un_corte(falla):
        _volver_a_leer(c, entrar, constancia)
    return constancia


# ─── El pantallazo ───────────────────────────────────────────────────────────


def _letra(tamano: int, mono: bool = False):
    from PIL import ImageFont

    candidatas = (
        ("consola.ttf", "cour.ttf", "DejaVuSansMono.ttf", "LiberationMono-Regular.ttf")
        if mono
        else ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf")
    )
    for nombre in candidatas:
        try:
            return ImageFont.truetype(nombre, tamano)
        except OSError:
            continue  # adorno: esa letra no está en este PC; se prueba la siguiente
    try:
        return ImageFont.load_default(size=tamano)
    except TypeError:  # Pillow viejo: la letra de siempre, sin tamaño
        return ImageFont.load_default()


def _miles(n: Optional[int]) -> str:
    return "—" if n is None else f"{n:,}".replace(",", ".")


def _partir(texto: str, ancho: int) -> list[str]:
    salida: list[str] = []
    for parrafo in str(texto or "").split("\n"):
        linea = ""
        for palabra in parrafo.split(" "):
            nueva = f"{linea} {palabra}".strip()
            if len(nueva) > ancho and linea:
                salida.append(linea)
                linea = palabra
            else:
                linea = nueva
        salida.append(linea)
    return salida


def pantallazo(
    constancia: Constancia,
    *,
    gi: str = "",
    facturas: Iterable[str] = (),
    quien: str = "",
) -> bytes:
    """La imagen (PNG) de lo que contestó el servidor: el pantallazo de la carpeta del GI.

    No es una captura de FileZilla: es lo que dijo el servidor de Salud Total cuando el
    motor volvió a mirar la carpeta, con los dos tamaños y la huella del archivo."""
    from PIL import Image, ImageDraw

    titulo, cuerpo, mono, chica = _letra(26), _letra(19), _letra(16, mono=True), _letra(15)
    ancho, margen = 1500, 36
    if constancia.ensayo:
        estado, color = "ENSAYO: entró al servidor y leyó la carpeta. No subió nada.", "#1d4ed8"
    elif constancia.quedo:
        estado, color = (
            "QUEDÓ EN EL SERVIDOR: el tamaño que dice Salud Total es el del archivo.",
            "#15803d",
        )
    else:
        estado, color = (
            "NO SE COMPROBÓ: el servidor no muestra el archivo con su tamaño.",
            "#b91c1c",
        )
    cuando = constancia.cuando.strftime("%d/%m/%Y %H:%M")
    datos = [
        ("Servidor", constancia.servidor + " (FTP con TLS)"),
        ("Carpeta", constancia.carpeta),
        ("Archivo", constancia.nombre),
        ("Tamaño del archivo del motor", _miles(constancia.bytes_archivo) + " bytes"),
        (
            "Tamaño que dice el servidor (SIZE)",
            _miles(constancia.bytes_servidor)
            + " bytes"
            + (
                "  ·  coinciden"
                if constancia.bytes_servidor == constancia.bytes_archivo
                and constancia.bytes_servidor is not None
                else ""
            ),
        ),
        ("Hora del archivo en el servidor (MDTM)", constancia.hora_servidor or "—"),
        ("Respuesta del servidor al subir", constancia.respuesta_servidor or "—"),
        ("Huella SHA-256 del archivo", constancia.huella_archivo),
    ]
    if constancia.cortes:
        n = len(constancia.cortes)
        datos.append(
            (
                "Intentos",
                f"{constancia.intentos} · Salud Total cortó la conexión de los datos {n} "
                f"{'vez' if n == 1 else 'veces'} antes de recibir el archivo",
            )
        )
    if gi:
        datos.append(("GI", gi))
    lista = ", ".join(f for f in facturas if f)
    if lista:
        datos.append(("Facturas del archivo", lista))
    if quien:
        datos.append(("Lo hizo", quien))
    listado = constancia.listado or []
    aviso_listado = (
        f"El servidor no dejó leer el listado ({constancia.listado_fallo}). El tamaño se "
        "comprobó con SIZE, que no lo necesita."
        if constancia.listado_fallo
        else ("" if listado else "La carpeta no trae renglones en el listado.")
    )
    renglones_aviso = _partir(aviso_listado, 150) if aviso_listado else []
    alto = 90 + 64 + len(datos) * 34 + 50 + 30 + (len(listado) + len(renglones_aviso)) * 24 + 90
    img = Image.new("RGB", (ancho, alto), "#ffffff")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, ancho, 70], fill="#1f2937")
    d.text(
        (margen, 20), "Salud Total · servidor FTP · RESPUESTA_GLOSA", font=titulo, fill="#ffffff"
    )
    d.text(
        (ancho - margen - 420, 26), f"{cuando} · Motor de Glosas HUS", font=chica, fill="#d1d5db"
    )
    y = 90
    d.rectangle([margen, y, ancho - margen, y + 46], fill=color)
    d.text((margen + 16, y + 12), estado, font=cuerpo, fill="#ffffff")
    y += 64
    for clave, valor in datos:
        d.text((margen, y), clave, font=cuerpo, fill="#374151")
        d.text((margen + 430, y), str(valor), font=cuerpo, fill="#111827")
        y += 34
    y += 16
    d.line([margen, y, ancho - margen, y], fill="#d1d5db", width=1)
    y += 14
    d.text(
        (margen, y), "Lo que hay en la carpeta (leído por el motor):", font=cuerpo, fill="#374151"
    )
    y += 36
    for renglon in listado:
        if constancia.nombre in renglon:
            d.rectangle([margen - 6, y - 2, ancho - margen, y + 21], fill="#fef08a")
        d.text((margen, y), renglon[:160], font=mono, fill="#111827")
        y += 24
    for renglon in renglones_aviso:
        d.text((margen, y), renglon, font=chica, fill="#92400e")
        y += 24
    y += 20
    d.text(
        (margen, y),
        "Constancia del Motor de Glosas: lo que contestó el servidor de Salud Total al volver a "
        "mirar la carpeta. El motor no guarda la clave ni la muestra.",
        font=chica,
        fill="#6b7280",
    )
    salida = io.BytesIO()
    img.save(salida, format="PNG", optimize=True)
    return salida.getvalue()


# ─── Desde la ventana: subir y dejar radicado ────────────────────────────────


@dataclass
class Subida:
    """Lo que la ventana muestra después de «⬆ Subir a Salud Total» o del ensayo."""

    ensayo: bool
    nombre: str
    registros: int
    facturas: list[str]
    constancia: Optional[Constancia]
    pantallazo: bytes
    consecutivo: str = ""
    radicadas: list[str] = field(default_factory=list)
    carpeta: str = ""
    aviso: str = ""

    def para_la_ventana(self) -> dict:
        return {
            "ensayo": self.ensayo,
            "quedo": bool(self.constancia and self.constancia.quedo),
            "nombre": self.nombre,
            "registros": self.registros,
            "facturas": list(self.facturas),
            "consecutivo": self.consecutivo,
            "radicadas": list(self.radicadas),
            "carpeta": self.carpeta,
            "aviso": self.aviso,
            "constancia": self.constancia.para_la_ventana() if self.constancia else None,
            "pantallazo_png": base64.b64encode(self.pantallazo).decode("ascii")
            if self.pantallazo
            else "",
        }


def _auditar(db: Any, usuario: Any, glosa: Any, detalle: str, valor: str = "") -> None:
    from app.repositories.audit_repository import AuditRepository

    AuditRepository(db).registrar(
        usuario_email=usuario.email,
        usuario_rol=getattr(usuario, "rol", "") or "",
        accion=ACCION,
        tabla="historial",
        registro_id=glosa.id,
        campo="numero_radicado",
        valor_anterior=None,
        valor_nuevo=valor or None,
        detalle=detalle[:2000],
    )


def subir_y_radicar(
    db: Any,
    glosa: Any,
    usuario: Any,
    notificacion: Optional[bytes],
    consecutivo: Optional[str],
    *,
    ensayo: bool = False,
    facturas: Optional[list[str]] = None,
    conexion: Optional[Conexion] = None,
    conectar: Optional[Callable[[Conexion], Any]] = None,
) -> Subida:
    """«⬆ Subir a Salud Total» (o «🔌 Probar la conexión», con `ensayo`) desde la ventana
    de «Marcar radicada» de `glosa`."""
    from app.models.db import GlosaRecord
    from app.services import carpeta_del_gi as cg
    from app.services import salud_total_desde_la_bandeja as st
    from app.services.radicacion_eps import dejar_radicada, esta_radicada_ante_la_entidad

    respuestas: list[dict] = []
    incluidas: list[dict] = []
    if notificacion:
        salida = st.armar(db, notificacion, facturas=facturas, usuario=usuario)
        respuestas = salida["respuestas"]
        incluidas = [f for f in salida["facturas"] if f.get("incluida")]
    nombre = st.nombre_del_archivo(st.es_ratificada(glosa))
    nombradas = [str(f.get("factura") or "") for f in incluidas]
    contenido = st.el_archivo(respuestas) if respuestas else b""

    gi = ""
    glosas: list[Any] = []
    if not ensayo:
        if not respuestas:
            raise NoSeSubio(
                "Ninguna factura de la notificación está completa: mire en «🔎 Revisar qué "
                "va» qué falta. No se subió nada.",
                "SIN_ARCHIVO",
                409,
            )
        gi = cg.consecutivo_valido(consecutivo)
        ids = [f.get("glosa_id") for f in incluidas if f.get("glosa_id")]
        if glosa.id not in ids:
            raise NoSeSubio(
                f"La {glosa.factura} no va en el archivo (mire en «🔎 Revisar qué va» qué le "
                "falta). Súbalo desde una factura que sí vaya, o contéstela primero.",
                "NO_TRAE_ESTA",
                409,
            )
        glosas = [glosa] + [
            g for g in (db.get(GlosaRecord, i) for i in ids) if g and g.id != glosa.id
        ]
        ya = [g for g in glosas if esta_radicada_ante_la_entidad(g)]
        if ya:
            raise NoSeSubio(
                "Ya están radicadas ante la entidad: "
                + ", ".join(f"{g.factura} ({g.numero_radicado or 'sin número'})" for g in ya)
                + ". No se vuelve a subir el archivo: si hay que corregir, hágalo con Cartera.",
                "YA_RADICADA",
                409,
            )

    constancia = subir(contenido, nombre, conexion=conexion, ensayo=ensayo, conectar=conectar)
    quien = getattr(usuario, "nombre", "") or getattr(usuario, "email", "")
    png = pantallazo(constancia, gi=gi, facturas=nombradas, quien=quien)
    if ensayo:
        logger.info(
            f"Salud Total FTP: ensayo de {getattr(usuario, 'email', '')} en {constancia.servidor}"
            f"{constancia.carpeta} ({len(constancia.listado)} renglón(es) en la carpeta)"
        )
        return Subida(
            ensayo=True,
            nombre=nombre,
            registros=len(respuestas),
            facturas=nombradas,
            constancia=constancia,
            pantallazo=png,
        )
    if not constancia.quedo:
        logger.warning(
            f"Salud Total FTP: {nombre} no se comprobó en {constancia.servidor}{constancia.carpeta}: "
            f"el servidor dice {constancia.bytes_servidor} bytes y el archivo tiene "
            f"{constancia.bytes_archivo} ({constancia.respuesta_servidor})"
        )
        if constancia.todo_fueron_cortes:
            mensaje = (
                f"Salud Total cortó la conexión de los datos las {constancia.intentos} veces, "
                "antes de recibir el archivo: no se subió nada y nada quedó radicado. Vuelva a "
                "intentarlo en unos minutos; si sigue igual, súbalo con FileZilla."
            )
            if constancia.bytes_servidor == 0:
                mensaje += (
                    f" En la carpeta quedó un {nombre} vacío: el próximo intento lo reemplaza."
                )
        else:
            mensaje = (
                f"El archivo se mandó, pero al volver a mirar la carpeta el servidor dice "
                f"{'que no está' if constancia.bytes_servidor is None else _miles(constancia.bytes_servidor) + ' bytes'}"
                f" (el archivo tiene {_miles(constancia.bytes_archivo)}). No se da por subido y "
                "nada quedó radicado: mírelo en FileZilla antes de volver a intentarlo."
            )
        raise NoSeSubio(mensaje, "NO_QUEDO", 502, pantallazo=png)

    hora = _ahora_en_colombia()
    observacion = (
        f"Subido por el motor a Salud Total ({constancia.servidor}{constancia.carpeta}) el "
        f"{hora.strftime('%d/%m/%Y')} a las {hora.strftime('%H:%M')}: {nombre}, "
        f"{_miles(constancia.bytes_archivo)} bytes, comprobado con SIZE del servidor; "
        f"SHA-256 {constancia.huella_archivo}. Facturas del archivo: {', '.join(nombradas)} ({gi})."
    )
    if constancia.cortes:
        observacion += (
            f" Quedó al intento {constancia.intentos}: Salud Total cortó la conexión de los "
            f"datos {len(constancia.cortes)} vez/veces antes de recibirlo."
        )
    radicadas: list[str] = []
    sin_radicar: list[str] = []
    for g in glosas:
        try:
            dejar_radicada(db, g, usuario, gi, observacion)
            _auditar(db, usuario, g, observacion, gi)
            radicadas.append(g.factura or f"glosa {g.id}")
        except Exception:  # noqa: BLE001 — el archivo ya está en Salud Total; se dice qué falta
            logger.exception(f"Glosa {g.id}: el archivo se subió pero no quedó radicada")
            db.rollback()
            sin_radicar.append(g.factura or f"glosa {g.id}")
    resultado = Subida(
        ensayo=False,
        nombre=nombre,
        registros=len(respuestas),
        facturas=nombradas,
        constancia=constancia,
        pantallazo=png,
        consecutivo=gi,
        radicadas=radicadas,
    )
    logger.info(
        f"Salud Total FTP: {nombre} subido y comprobado en {constancia.servidor}{constancia.carpeta} "
        f"por {getattr(usuario, 'email', '')}; radicadas con {gi}: {', '.join(radicadas)}"
    )
    if sin_radicar:
        resultado.aviso = (
            f"El archivo sí quedó en Salud Total, pero estas facturas no quedaron radicadas: "
            f"{', '.join(sin_radicar)}. Márquelas radicadas a mano con el {gi} y adjunte el "
            "pantallazo."
        )
        return resultado

    # Desde aquí el archivo ya está en Salud Total y las facturas radicadas: nada de lo
    # que siga puede tumbar la respuesta (como el correo, P-258).
    try:
        try:
            filas = cg.filas_del_gi(db, gi, glosa)
        except Exception:  # noqa: BLE001 — la evidencia vale más que el resumen (MG-27)
            logger.exception(f"Glosa {glosa.id}: el resumen de la carátula de {gi} no se armó")
            db.rollback()
            filas = None
        parte = cg.agregar_a_la_carpeta(
            gi,
            glosa.factura or "",
            [(f"PANTALLAZO_FTP_SALUD_TOTAL_{gi}.png", png), (nombre, contenido)],
            armar_pdf=False,
        )
        carpeta = cg.armar_la_carpeta(
            gi,
            resumen=filas,
            guardados=parte.guardados,
            ya_estaban=parte.ya_estaban,
            fuera_del_pdf=parte.fuera_del_pdf,
        )
        resultado.carpeta = str(carpeta.carpeta)
        from app.repositories.audit_repository import AuditRepository

        for g in glosas:
            AuditRepository(db).registrar(
                usuario_email=usuario.email,
                usuario_rol=getattr(usuario, "rol", "") or "",
                accion="CARPETA_GI",
                tabla="historial",
                registro_id=g.id,
                campo="consecutivo_gi",
                valor_anterior=None,
                valor_nuevo=gi,
                detalle=(
                    f"{gi}: {len(carpeta.guardados)} archivo(s) de {', '.join(nombradas)} en "
                    f"{carpeta.carpeta}; {gi}.pdf con {carpeta.hojas} hoja(s). De la subida del "
                    f"RTAGLOSA a Salud Total ({nombre})."
                ),
            )
    except Exception as e:  # noqa: BLE001 — el archivo ya está en Salud Total
        logger.warning(f"Glosa {glosa.id}: la carpeta de {gi} no se armó después de subir: {e!r}")
        db.rollback()
        if isinstance(e, OSError):
            explicacion = cg.explicar_error_de_disco(e)
        elif isinstance(e, cg.NoSeArmoElPDF):
            explicacion = (
                f"los archivos quedaron en SOPORTES de {gi}, pero el PDF del GI no se armó "
                f"({e.causa})."
            )
        else:
            explicacion = f"{type(e).__name__}: {e}"
        resultado.aviso = (
            f"El archivo quedó en Salud Total y las facturas radicadas, pero la carpeta del GI "
            f"no se armó ({explicacion}). Bájese el pantallazo de aquí y súbalo en «Marcar "
            "radicada» con el mismo GI."
        )
    return resultado
