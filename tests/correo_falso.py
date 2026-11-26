"""Un servidor de correo de mentiras, para probar el envío del motor sin Gmail (P-258).

Habla el mismo protocolo que Gmail en el puerto 587: saluda, ofrece STARTTLS, después
pide la clave (AUTH PLAIN) y recibe el correo. Lo que recibe queda en `recibidos`, con
sus bytes, para que la prueba lea exactamente lo que salió.

- `rechazar`: direcciones que no acepta (para probar el «todo o nada»);
- `cortar_en_data`: cierra la conexión después de recibir el correo y antes de
  contestar (para probar el envío dudoso);
- `con_tls=False`: no ofrece STARTTLS y pide la clave a la vista (para probar que
  el motor no la manda sin cifrar).

El certificado es propio y vale para 127.0.0.1. Quien envía tiene que confiar en él:
en la misma prueba, con `contexto_ssl()`; en un motor aparte, con `SSL_CERT_FILE`
apuntando a `ruta_certificado`. Nada sale de este equipo.
"""

from __future__ import annotations

import base64
import datetime as dt
import ipaddress
import socket
import socketserver
import ssl
import threading
from pathlib import Path

USUARIO = "buzon@prueba.local"
CLAVE = "abcdefghijklmnop"
RESPUESTA_DATA = "2.0.0 OK 1764170000 prueba-del-motor - gsmtp"


def _certificado(carpeta: Path) -> tuple[Path, Path]:
    """Un certificado propio (CA y servidor a la vez) para 127.0.0.1 y localhost."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    llave = ec.generate_private_key(ec.SECP256R1())
    nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    ahora = dt.datetime.now(dt.timezone.utc)
    publica = llave.public_key()
    cert = (
        x509.CertificateBuilder()
        .subject_name(nombre)
        .issuer_name(nombre)
        .public_key(publica)
        .serial_number(x509.random_serial_number())
        .not_valid_before(ahora - dt.timedelta(days=1))
        .not_valid_after(ahora + dt.timedelta(days=2))
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
            ),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(publica), critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(publica), critical=False)
        .sign(llave, hashes.SHA256())
    )
    ruta_cert = carpeta / "correo_falso_cert.pem"
    ruta_llave = carpeta / "correo_falso_llave.pem"
    ruta_cert.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    ruta_llave.write_bytes(
        llave.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    return ruta_cert, ruta_llave


class _Conversacion(socketserver.StreamRequestHandler):
    servidor_falso: "ServidorDeCorreoFalso"

    def _escribir(self, linea: str) -> None:
        self.wfile.write((linea + "\r\n").encode("ascii"))
        self.wfile.flush()

    def _cambiar_a_tls(self) -> None:
        conexion = self.servidor_falso.contexto_servidor.wrap_socket(self.request, server_side=True)
        self.request = conexion
        self.rfile = conexion.makefile("rb")
        self.wfile = conexion.makefile("wb")

    def handle(self) -> None:  # noqa: C901 — el protocolo, renglón por renglón
        falso = self.servidor_falso
        tls = autenticado = False
        remitente = None
        para: list[str] = []
        self._escribir("220 prueba.local ESMTP servidor de correo falso")
        while True:
            crudo = self.rfile.readline()
            if not crudo:
                return
            linea = crudo.decode("utf-8", "replace").rstrip("\r\n")
            orden = linea.upper()
            if orden.startswith(("EHLO", "HELO")):
                self._escribir("250-prueba.local")
                if tls or not falso.con_tls:
                    self._escribir("250-AUTH PLAIN LOGIN")
                else:
                    self._escribir("250-STARTTLS")
                self._escribir("250 8BITMIME")
            elif orden == "STARTTLS":
                self._escribir("220 2.0.0 Listo para TLS")
                self._cambiar_a_tls()
                tls = True
            elif orden.startswith("AUTH PLAIN"):
                partes = linea.split(" ", 2)
                datos = base64.b64decode(partes[2]) if len(partes) > 2 else b""
                _, usuario, clave = (datos.split(b"\0") + [b"", b""])[:3]
                falso.intentos_de_clave.append(usuario.decode())
                if usuario.decode() == falso.usuario and clave.decode() == falso.clave:
                    autenticado = True
                    self._escribir("235 2.7.0 Accepted")
                else:
                    self._escribir("535 5.7.8 Username and Password not accepted")
            elif orden.startswith("MAIL FROM:"):
                if not autenticado:
                    self._escribir("530 5.7.0 Authentication Required")
                    continue
                remitente = linea[10:].strip().strip("<>").split(">")[0]
                para = []
                self._escribir("250 2.1.0 OK")
            elif orden.startswith("RCPT TO:"):
                direccion = linea[8:].strip().strip("<>").split(">")[0]
                if direccion in falso.rechazar:
                    self._escribir("550 5.1.1 La direccion no existe")
                else:
                    para.append(direccion)
                    self._escribir("250 2.1.5 OK")
            elif orden == "DATA":
                self._escribir("354 Go ahead")
                renglones = []
                while True:
                    r = self.rfile.readline()
                    if not r or r == b".\r\n":
                        break
                    renglones.append(r[1:] if r.startswith(b"..") else r)
                if falso.cortar_en_data:
                    return
                falso.recibidos.append(
                    {"de": remitente, "para": list(para), "datos": b"".join(renglones)}
                )
                self._escribir("250 " + RESPUESTA_DATA)
            elif orden == "RSET":
                remitente, para = None, []
                falso.cancelados += 1
                self._escribir("250 2.1.5 Flushed")
            elif orden == "NOOP":
                self._escribir("250 2.0.0 OK")
            elif orden == "QUIT":
                self._escribir("221 2.0.0 closing connection")
                return
            else:
                self._escribir("502 5.5.1 Unrecognized command")


class ServidorDeCorreoFalso:
    """Uso: `with ServidorDeCorreoFalso(tmp_path) as s:` … `s.puerto`, `s.recibidos`."""

    def __init__(
        self,
        carpeta: Path,
        *,
        usuario: str = USUARIO,
        clave: str = CLAVE,
        rechazar: tuple[str, ...] = (),
        cortar_en_data: bool = False,
        con_tls: bool = True,
    ) -> None:
        self.usuario = usuario
        self.clave = clave
        self.rechazar = set(rechazar)
        self.cortar_en_data = cortar_en_data
        self.con_tls = con_tls
        self.recibidos: list[dict] = []
        self.intentos_de_clave: list[str] = []
        self.cancelados = 0
        self.ruta_certificado, ruta_llave = _certificado(Path(carpeta))
        self.contexto_servidor = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.contexto_servidor.load_cert_chain(str(self.ruta_certificado), str(ruta_llave))
        falso = self

        class _Manejador(_Conversacion):
            servidor_falso = falso

        class _Servidor(socketserver.ThreadingTCPServer):
            daemon_threads = True
            allow_reuse_address = True

        self._servidor = _Servidor(("127.0.0.1", 0), _Manejador)
        self.puerto = self._servidor.server_address[1]
        self._hilo = threading.Thread(target=self._servidor.serve_forever, daemon=True)

    def contexto_ssl(self) -> ssl.SSLContext:
        """El contexto de quien envía, confiando en el certificado de este servidor."""
        return ssl.create_default_context(cafile=str(self.ruta_certificado))

    def __enter__(self) -> "ServidorDeCorreoFalso":
        self._hilo.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._servidor.shutdown()
        self._servidor.server_close()


def puerto_cerrado() -> int:
    """Un puerto donde no escucha nadie (para probar «sin conexión»)."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    puerto = s.getsockname()[1]
    s.close()
    return puerto
