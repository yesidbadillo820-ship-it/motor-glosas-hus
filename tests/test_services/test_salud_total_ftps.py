"""«⬆ Subir a Salud Total»: el robot que sube el RTAGLOSA a RESPUESTA_GLOSA (PN-90).

Yesid, 30-11-2026: «pero la idea es que el motor la suba de una vez a filezilla y tome
pantallazo». Ese día ya había escogido «Robot desde la ventana»: sube el TXT por la
conexión segura con la clave guardada en el PC, comprueba que quedó en la carpeta y arma
la evidencia y la carpeta del GI. Primero un piloto y con su orden.

Sin red: el servidor de Salud Total es uno de mentiras (`FtpDePrueba`) que guarda lo que
se sube y contesta SIZE, MDTM y el listado como el de verdad. Se comprueba:
  - sube, y lo da por subido solo si SIZE dice el tamaño del archivo;
  - si el archivo ya está, no lo pisa; el ensayo no sube nada;
  - si el listado falla (como en FileZilla el 30-11: «GnuTLS -110»), igual se comprueba
    con SIZE;
  - la clave no sale en ningún mensaje, y con la huella fijada no se manda a un servidor
    con otro certificado;
  - desde la ventana: deja radicadas las facturas del archivo con el GI y guarda el
    pantallazo y el TXT en la carpeta del GI; sin GI, sin quedar o ya radicada, no toca
    nada;
  - el piloto del 01-12-2026: el servidor de verdad (Microsoft FTP Service) a veces corta
    la conexión de los datos cuando el robot la va a cifrar, y la respuesta de esa falla
    («425») le llega a la orden siguiente en la misma conexión. El robot vuelve a intentar
    si no alcanzó a mandar nada, y comprueba en otra conexión (`_ServidorComoElDel0112`).
"""

from __future__ import annotations

import base64
import ftplib
import hashlib
import io
import ssl
from datetime import datetime

import pytest

from app.models.db import AuditLogRecord
from app.services import salud_total_desde_la_bandeja as st
from app.services import salud_total_ftps as ftps
from app.services.radicacion_eps import ESTADO_GLOSA_RADICADA
from tests.test_services.test_salud_total_desde_la_bandeja import (
    FACTURA,
    NOTIFICACION,
    _la_factura_contestada,
    _usuario,
)


@pytest.fixture()
def db():
    """La misma base en memoria de `test_salud_total_desde_la_bandeja.py`."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.database import Base

    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    ses = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    yield ses
    ses.close()


@pytest.fixture()
def como(db):
    """Un cliente de la API con la base de arriba y el usuario que se diga."""
    from fastapi.testclient import TestClient

    from app.api.deps import get_usuario_actual
    from app.database import get_db
    from app.main import app

    quien = {"u": None}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: quien["u"]

    def _como(usuario):
        quien["u"] = usuario
        return TestClient(app)

    try:
        yield _como
    finally:
        app.dependency_overrides.clear()


CARPETA = "/FactElectronica/900006037/RESPUESTA_GLOSA"
NOMBRE = "RTAGLOSA_900006037_30112026_1.txt"
CLAVE = "clave-que-no-se-ve"
CONEXION = ftps.Conexion(host="ftp.prueba.test", usuario="usuario-prueba", clave=CLAVE)
GI = "GI-33-9999-2026"
#: Lo que contestó Python en el PC de cartera el 01-12-2026 cuando Salud Total cortó.
CORTE_AL_CIFRAR = ssl.SSLEOFError(
    8, "[SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1000)"
)


@pytest.fixture(autouse=True)
def _sin_pausa(monkeypatch):
    """Entre un intento y otro el robot espera unos segundos; aquí no."""
    monkeypatch.setattr(ftps, "PAUSA", 0)


class FtpDePrueba:
    """El servidor de Salud Total, de mentiras: guarda lo que se sube y contesta SIZE."""

    def __init__(
        self,
        archivos: dict | None = None,
        *,
        carpeta: str = CARPETA,
        recorta: int = 0,
        sin_listado: bool = False,
        falla_al_subir: Exception | None = None,
        cortes_antes: int = 0,
    ) -> None:
        self.archivos = dict(archivos or {})
        self.carpeta = carpeta
        self.recorta = recorta
        self.sin_listado = sin_listado
        self.falla_al_subir = falla_al_subir
        #: Cuántas subidas corta antes de recibir nada, como el de verdad el 01-12.
        self.cortes_antes = cortes_antes
        self.comandos: list[str] = []
        self.subidos: list[str] = []
        self.cerrado = False

    def cwd(self, ruta):
        self.comandos.append(f"CWD {ruta}")
        if ruta != self.carpeta:
            raise ftplib.error_perm("550 The system cannot find the path specified.")

    def voidcmd(self, cmd):
        self.comandos.append(cmd)
        return "200 Type set to I."

    def size(self, nombre):
        self.comandos.append(f"SIZE {nombre}")
        if nombre not in self.archivos:
            raise ftplib.error_perm("550 The system cannot find the file specified.")
        return len(self.archivos[nombre])

    def sendcmd(self, cmd):
        self.comandos.append(cmd)
        if cmd.startswith("MDTM ") and cmd[5:] in self.archivos:
            return "213 20261130221012"
        raise ftplib.error_perm("550 The system cannot find the file specified.")

    def storbinary(self, cmd, fp):
        self.comandos.append(cmd)
        if self.cortes_antes:
            self.cortes_antes -= 1
            raise CORTE_AL_CIFRAR
        datos = fp.read()
        if self.falla_al_subir:
            raise self.falla_al_subir
        nombre = cmd.split(" ", 1)[1]
        self.archivos[nombre] = datos[: len(datos) - self.recorta] if self.recorta else datos
        self.subidos.append(nombre)
        return "226 Transfer complete."

    def retrlines(self, cmd, callback):
        self.comandos.append(cmd)
        if self.sin_listado:
            raise ftplib.error_perm("550 The network connection was aborted by the local system.")
        for nombre, datos in self.archivos.items():
            callback(f"11-30-26  05:10PM  {len(datos):>12} {nombre}")
        return "226 Transfer complete."

    def quit(self):
        self.cerrado = True
        return "221 Goodbye."

    def close(self):
        self.cerrado = True


def _subir(fake, contenido=b"NumeroRad|...\n1|2", nombre=NOMBRE, **kw):
    return ftps.subir(
        contenido,
        nombre,
        conexion=kw.pop("conexion", CONEXION),
        conectar=lambda _c: fake,
        ahora=datetime(2026, 11, 30, 17, 10),
        **kw,
    )


# ── Subir y comprobar ─────────────────────────────────────────────────────


def test_sube_y_lo_comprueba_con_el_tamano_del_servidor():
    fake = FtpDePrueba()
    c = _subir(fake, b"abc")
    assert c.quedo and not c.ensayo
    assert fake.archivos[NOMBRE] == b"abc"
    assert f"STOR {NOMBRE}" in fake.comandos and f"CWD {CARPETA}" in fake.comandos
    assert (c.bytes_archivo, c.bytes_servidor) == (3, 3)
    assert c.huella_archivo == hashlib.sha256(b"abc").hexdigest()
    assert c.respuesta_servidor == "226 Transfer complete."
    # MDTM viene en UTC: 22:10:12 en el servidor son las 17:10:12 en Colombia.
    assert c.hora_servidor == "30/11/2026 17:10:12 (hora de Colombia)"
    assert any(NOMBRE in r for r in c.listado)
    assert fake.cerrado


def test_si_el_archivo_ya_esta_no_lo_pisa():
    fake = FtpDePrueba({NOMBRE: b"el de la manana"})
    with pytest.raises(ftps.NoSeSubio) as e:
        _subir(fake, b"otro")
    assert e.value.motivo == "YA_ESTA" and e.value.codigo_http == 409
    assert "no lo pisa" in e.value.mensaje and "P-273" in e.value.mensaje
    assert fake.subidos == [] and fake.archivos[NOMBRE] == b"el de la manana"


def test_el_ensayo_entra_y_lee_la_carpeta_pero_no_sube_nada():
    fake = FtpDePrueba({"OTRO.txt": b"x"})
    c = _subir(fake, b"", ensayo=True)
    assert c.ensayo and not c.quedo and not c.ya_estaba
    assert fake.subidos == [] and not any(x.startswith("STOR") for x in fake.comandos)
    assert c.listado == ["11-30-26  05:10PM             1 OTRO.txt"]


def test_si_el_tamano_no_cuadra_no_queda_por_subido():
    fake = FtpDePrueba(recorta=1)
    c = _subir(fake, b"abcdef")
    assert not c.quedo and c.bytes_servidor == 5


def test_si_el_listado_falla_igual_se_comprueba_con_size():
    """El 30-11-2026 FileZilla subió el archivo y no pudo listar la carpeta («GnuTLS
    -110», «550 The network connection was aborted»). SIZE no necesita el listado."""
    fake = FtpDePrueba(sin_listado=True)
    c = _subir(fake, b"abc")
    assert c.quedo and c.listado == []
    assert "550 The network connection was aborted" in c.listado_fallo


def test_un_corte_al_subir_queda_por_lo_que_diga_el_servidor():
    fake = FtpDePrueba(falla_al_subir=ConnectionResetError("se cortó"))
    c = _subir(fake, b"abc")
    assert not c.quedo and c.bytes_servidor is None
    assert c.respuesta_servidor.startswith("ConnectionResetError")


def test_la_clave_mala_lo_dice_sin_mostrar_la_clave():
    def conectar(_c):
        raise ftplib.error_perm(f"530 User cannot log in. ({CLAVE})")

    with pytest.raises(ftps.NoSeSubio) as e:
        ftps.subir(b"abc", NOMBRE, conexion=CONEXION, conectar=conectar)
    assert e.value.motivo == "CLAVE" and "FileZilla" in e.value.mensaje
    assert CLAVE not in e.value.mensaje and "•••" in e.value.mensaje


def test_sin_conexion_lo_dice():
    def conectar(_c):
        raise TimeoutError("timed out")

    with pytest.raises(ftps.NoSeSubio) as e:
        ftps.subir(b"abc", NOMBRE, conexion=CONEXION, conectar=conectar)
    assert e.value.motivo == "SIN_CONEXION" and "ftp.prueba.test:21" in e.value.mensaje


def test_la_carpeta_que_no_existe():
    fake = FtpDePrueba(carpeta="/OTRA")
    with pytest.raises(ftps.NoSeSubio) as e:
        _subir(fake, b"abc")
    assert e.value.motivo == "CARPETA" and fake.subidos == []


def test_un_nombre_que_no_es_rtaglosa_no_se_sube():
    def conectar(_c):
        raise AssertionError("no debía entrar al servidor")

    for malo in ("../RTAGLOSA_900006037_30112026_1.txt", "otra_cosa.txt", ""):
        with pytest.raises(ftps.NoSeSubio) as e:
            ftps.subir(b"abc", malo, conexion=CONEXION, conectar=conectar)
        assert e.value.motivo == "NOMBRE"


# ── Los cortes del servidor de verdad (piloto del 01-12-2026) ─────────────


class _ServidorComoElDel0112:
    """El de Salud Total el 01-12-2026 (Microsoft FTP Service, TLS 1.2): a veces cierra
    la conexión de los datos cuando el robot la va a cifrar. La respuesta de esa falla
    («425 Cannot open data connection.») queda pendiente en la conexión de control y le
    llega a la orden que siga en esa misma conexión. Cada `conectar` es una conexión
    nueva; las tres comparten la carpeta."""

    def __init__(self, *, cortes_al_subir: int = 0, cortes_al_listar: int = 0) -> None:
        self.archivos: dict[str, bytes] = {}
        self.cortes = {"STOR": cortes_al_subir, "LIST": cortes_al_listar}
        self.conexiones = 0
        self.stor = 0

    def conectar(self, _c):
        self.conexiones += 1
        return _ConexionComoLaDel0112(self)


class _ConexionComoLaDel0112:
    def __init__(self, servidor: _ServidorComoElDel0112) -> None:
        self.s = servidor
        self.pendiente = ""

    def _antes(self) -> None:
        """La respuesta que quedó pendiente le llega a esta orden (la deja corrida)."""
        if self.pendiente:
            pendiente, self.pendiente = self.pendiente, ""
            raise ftplib.error_temp(pendiente)

    def _corta(self, orden: str) -> None:
        if self.s.cortes[orden] > 0:
            self.s.cortes[orden] -= 1
            self.pendiente = "425 Cannot open data connection."
            raise CORTE_AL_CIFRAR

    def cwd(self, ruta):
        self._antes()
        return "250 CWD command successful."

    def voidcmd(self, cmd):
        self._antes()
        return "200 Type set to I."

    def size(self, nombre):
        self._antes()
        if nombre not in self.s.archivos:
            raise ftplib.error_perm("550 The system cannot find the file specified. ")
        return len(self.s.archivos[nombre])

    def sendcmd(self, cmd):
        self._antes()
        if cmd.startswith("MDTM ") and cmd[5:] in self.s.archivos:
            return "213 20261201141536"
        raise ftplib.error_perm("550 The system cannot find the file specified. ")

    def storbinary(self, cmd, fp):
        self._antes()
        self.s.stor += 1
        self._corta("STOR")
        self.s.archivos[cmd.split(" ", 1)[1]] = fp.read()
        return "226 Transfer complete."

    def retrlines(self, cmd, callback):
        self._antes()
        self._corta("LIST")
        for nombre, datos in self.s.archivos.items():
            callback(f"12-01-26  09:15AM  {len(datos):>12} {nombre}")
        return "226 Transfer complete."

    def quit(self):
        self._antes()
        return "221 Goodbye."

    def close(self):
        pass


def _subir_al_del_0112(servidor, contenido=b"NumeroRad|...\n1|2", **kw):
    return ftps.subir(
        contenido,
        NOMBRE,
        conexion=CONEXION,
        conectar=servidor.conectar,
        ahora=datetime(2026, 12, 1, 9, 15),
        **kw,
    )


def test_si_corta_al_cifrar_los_datos_vuelve_a_intentar_y_comprueba_en_otra_conexion():
    """Lo del 01-12-2026: a las 08:58 el robot no volvió a intentar y, por seguir en la
    misma conexión, el «425» de la falla le llegó al TYPE de SIZE y el «550» de MDTM al
    listado. Ahora repite el intento y comprueba en otra conexión: todo cuadra."""
    servidor = _ServidorComoElDel0112(cortes_al_subir=1, cortes_al_listar=1)
    c = _subir_al_del_0112(servidor, b"abc")
    assert c.quedo and (c.bytes_archivo, c.bytes_servidor) == (3, 3)
    assert c.intentos == 2 and len(c.cortes) == 1
    assert c.cortes[0].startswith("SSLEOFError") and "UNEXPECTED_EOF" in c.cortes[0]
    assert c.respuesta_servidor == "226 Transfer complete."
    assert c.hora_servidor == "01/12/2026 09:15:36 (hora de Colombia)"
    # El listado también se cortó; se volvió a pedir en otra conexión y salió.
    assert c.listado_fallo == "" and any(NOMBRE in r for r in c.listado)
    # Dos intentos, la comprobación y el listado de nuevo: cuatro conexiones.
    assert servidor.stor == 2 and servidor.conexiones == 4
    assert servidor.archivos[NOMBRE] == b"abc"


def test_si_corta_todas_las_veces_para_y_no_queda_nada():
    servidor = _ServidorComoElDel0112(cortes_al_subir=99)
    c = _subir_al_del_0112(servidor, b"abc")
    assert not c.quedo and c.todo_fueron_cortes
    assert c.intentos == ftps.INTENTOS == len(c.cortes) == servidor.stor
    assert c.bytes_servidor is None and servidor.archivos == {}


def test_si_ya_habia_mandado_parte_del_archivo_no_lo_repite():
    """Un corte con el archivo a medio camino no se repite: lo que vale es lo que el
    servidor diga después, para no mandar uno incompleto encima de otro."""
    fake = FtpDePrueba(falla_al_subir=ConnectionResetError("se cortó"))
    c = _subir(fake, b"abc")
    assert c.intentos == 1 and c.cortes == [] and not c.todo_fueron_cortes
    assert [x for x in fake.comandos if x.startswith("STOR")] == [f"STOR {NOMBRE}"]


def test_un_no_definitivo_del_servidor_no_se_repite():
    """Un 5xx (permisos, el archivo) no es un corte: no se insiste."""
    fake = FtpDePrueba()

    def niega(cmd, fp):
        fake.comandos.append(cmd)
        raise ftplib.error_perm("550 Access is denied.")

    fake.storbinary = niega
    c = _subir(fake, b"abc")
    assert c.intentos == 1 and c.cortes == [] and not c.quedo
    assert c.respuesta_servidor == "error_perm: 550 Access is denied."


def test_si_el_archivo_aparece_despues_de_un_corte_no_lo_pisa():
    """Si después de un corte el archivo ya está (lo dejó el intento anterior), no se
    sube encima: se comprueba lo que hay."""
    fake = FtpDePrueba(cortes_antes=1)
    original = fake.storbinary

    def corta_y_deja(cmd, fp):
        if fake.cortes_antes:
            fake.archivos[NOMBRE] = b"ab"  # el servidor guardó un pedazo
        return original(cmd, fp)

    fake.storbinary = corta_y_deja
    c = _subir(fake, b"abc")
    assert c.intentos == 2 and len(c.cortes) == 1
    assert not c.quedo and c.bytes_servidor == 2 and fake.subidos == []


def test_el_archivo_vacio_que_deja_un_corte_si_se_reemplaza():
    """Hay servidores que crean el archivo con el STOR aunque corten antes de recibir
    nada (el de Salud Total no lo hizo el 01-12). Ese vacío es del corte: se reemplaza."""
    fake = FtpDePrueba(cortes_antes=1)
    original = fake.storbinary

    def corta_y_deja_vacio(cmd, fp):
        if fake.cortes_antes:
            fake.archivos[NOMBRE] = b""
        return original(cmd, fp)

    fake.storbinary = corta_y_deja_vacio
    c = _subir(fake, b"abc")
    assert c.quedo and c.intentos == 2 and len(c.cortes) == 1
    assert fake.archivos[NOMBRE] == b"abc"


def test_un_archivo_vacio_de_antes_no_es_una_respuesta_y_se_reemplaza():
    fake = FtpDePrueba({NOMBRE: b""})
    c = _subir(fake, b"abc")
    assert c.quedo and c.intentos == 1 and fake.archivos[NOMBRE] == b"abc"
    ensayo = _subir(FtpDePrueba({NOMBRE: b""}), b"", ensayo=True)
    assert not ensayo.ya_estaba and ensayo.bytes_servidor == 0


def test_si_corta_siempre_y_deja_un_vacio_tambien_fueron_cortes():
    fake = FtpDePrueba(cortes_antes=99)
    original = fake.storbinary

    def corta_y_deja_vacio(cmd, fp):
        fake.archivos[NOMBRE] = b""
        return original(cmd, fp)

    fake.storbinary = corta_y_deja_vacio
    c = _subir(fake, b"abc")
    assert not c.quedo and c.todo_fueron_cortes
    assert c.bytes_servidor == 0 and c.intentos == ftps.INTENTOS == len(c.cortes)


def test_el_ensayo_vuelve_a_pedir_el_listado_si_se_corta():
    servidor = _ServidorComoElDel0112(cortes_al_listar=1)
    servidor.archivos["OTRO.txt"] = b"x"
    c = _subir_al_del_0112(servidor, b"", ensayo=True)
    assert c.ensayo and c.intentos == 0 and servidor.stor == 0
    assert c.listado_fallo == "" and c.listado == ["12-01-26  09:15AM             1 OTRO.txt"]
    assert servidor.conexiones == 2


def test_si_el_listado_se_corta_dos_veces_queda_el_aviso_y_vale_size():
    servidor = _ServidorComoElDel0112(cortes_al_listar=2)
    c = _subir_al_del_0112(servidor, b"abc")
    assert c.quedo and c.listado == []
    assert c.listado_fallo.startswith("SSLEOFError")


def test_si_no_puede_volver_a_entrar_para_comprobar_no_lo_da_por_subido():
    entradas = {"n": 0}
    fake = FtpDePrueba()

    def conectar(_c):
        entradas["n"] += 1
        if entradas["n"] > 1:
            raise TimeoutError("timed out")
        return fake

    c = ftps.subir(b"abc", NOMBRE, conexion=CONEXION, conectar=conectar)
    assert fake.subidos == [NOMBRE] and not c.quedo and c.bytes_servidor is None
    assert c.listado_fallo.startswith("No se pudo volver a entrar para comprobarlo")


# ── La conexión guardada en el PC ─────────────────────────────────────────


def _sin_variables(monkeypatch):
    for v in (ftps.V_HOST, ftps.V_USUARIO, ftps.V_CLAVE, ftps.V_PUERTO, ftps.V_CARPETA):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.delenv(ftps.V_IMPLICITO, raising=False)
    monkeypatch.delenv(ftps.V_HUELLA, raising=False)


def test_la_conexion_sale_del_usuario_de_windows(monkeypatch):
    _sin_variables(monkeypatch)
    monkeypatch.setenv(ftps.V_HOST, "ftps://transaccional.prueba.test:21/")
    monkeypatch.setenv(ftps.V_USUARIO, "usuario-prueba")
    monkeypatch.setenv(ftps.V_CLAVE, CLAVE)
    c = ftps.conexion_del_pc()
    assert (c.host, c.puerto, c.carpeta, c.implicito) == (
        "transaccional.prueba.test",
        21,
        CARPETA,
        False,
    )
    assert CLAVE not in repr(c)
    monkeypatch.setenv(ftps.V_HOST, "transaccional.prueba.test")
    monkeypatch.setenv(ftps.V_IMPLICITO, "1")
    assert ftps.conexion_del_pc().puerto == 990
    monkeypatch.setenv(ftps.V_HUELLA, "AA:" * 31 + "AA")
    assert ftps.conexion_del_pc().huella == "aa" * 32


def test_sin_la_clave_dice_como_guardarla(monkeypatch):
    _sin_variables(monkeypatch)
    with pytest.raises(ftps.NoSeSubio) as e:
        ftps.conexion_del_pc()
    assert e.value.motivo == "SIN_CLAVE" and e.value.codigo_http == 409
    assert "docs/SALUD_TOTAL_DESDE_LA_BANDEJA.md" in e.value.mensaje
    assert "FileZilla" in e.value.mensaje


def test_un_puerto_o_una_huella_mal_escritos(monkeypatch):
    _sin_variables(monkeypatch)
    monkeypatch.setenv(ftps.V_HOST, "transaccional.prueba.test")
    monkeypatch.setenv(ftps.V_USUARIO, "usuario-prueba")
    monkeypatch.setenv(ftps.V_CLAVE, CLAVE)
    monkeypatch.setenv(ftps.V_PUERTO, "veintiuno")
    with pytest.raises(ftps.NoSeSubio) as e:
        ftps.conexion_del_pc()
    assert e.value.motivo == "CONFIGURACION"
    monkeypatch.delenv(ftps.V_PUERTO)
    monkeypatch.setenv(ftps.V_HUELLA, "abc123")
    with pytest.raises(ftps.NoSeSubio) as e:
        ftps.conexion_del_pc()
    assert e.value.motivo == "CONFIGURACION"


# ── El TLS ────────────────────────────────────────────────────────────────


class _SocketDePrueba:
    def __init__(self, certificado: bytes) -> None:
        self.certificado = certificado

    def getpeercert(self, binary_form=False):
        return self.certificado


class _FabricaDePrueba:
    """Un FTP_TLS de mentiras que anota en qué orden se le pidió cada cosa."""

    def __init__(self, certificado: bytes) -> None:
        self.certificado = certificado
        self.pasos: list[str] = []
        self.sock = None

    def __call__(self, **kw):
        self.kw = kw
        return self

    def connect(self, host, puerto, timeout=None):
        self.pasos.append("connect")

    def auth(self):
        self.pasos.append("auth")
        self.sock = _SocketDePrueba(self.certificado)

    def login(self, usuario, clave):
        self.pasos.append("login")

    def prot_p(self):
        self.pasos.append("prot_p")

    def close(self):
        self.pasos.append("close")


def test_la_huella_se_mira_antes_de_mandar_la_clave():
    fabrica = _FabricaDePrueba(b"el certificado de verdad")
    huella = hashlib.sha256(b"el certificado de verdad").hexdigest()
    con_huella = ftps.Conexion(host="ftp.prueba.test", usuario="u", clave=CLAVE, huella=huella)
    ftps._conectar(con_huella, fabrica=fabrica)
    assert fabrica.pasos == ["connect", "auth", "login", "prot_p"]

    otra = _FabricaDePrueba(b"otro certificado")
    with pytest.raises(ftps.NoSeSubio) as e:
        ftps._conectar(con_huella, fabrica=otra)
    assert e.value.motivo == "CERTIFICADO"
    assert "login" not in otra.pasos


def test_sin_huella_windows_revisa_el_certificado():
    fabrica = _FabricaDePrueba(b"x")
    ftps._conectar(CONEXION, fabrica=fabrica)
    contexto = fabrica.kw["context"]
    assert contexto.verify_mode == ssl.CERT_REQUIRED and contexto.check_hostname


class _ContextoDePrueba:
    def wrap_socket(self, sock, server_hostname=None, session=None):
        return ("envuelto", sock, server_hostname)


def test_el_implicito_envuelve_el_socket_desde_que_se_conecta():
    implicito = ftps.FTPDeSaludTotal(implicito=True, context=_ContextoDePrueba())
    implicito.host = "ftp.prueba.test"
    implicito.sock = "crudo"
    assert implicito.sock == ("envuelto", "crudo", "ftp.prueba.test")
    explicito = ftps.FTPDeSaludTotal(context=_ContextoDePrueba())
    explicito.sock = "crudo"
    assert explicito.sock == "crudo"


def test_si_el_servidor_no_cierra_bien_el_tls_no_se_cae():
    class _MalCerrado:
        def unwrap(self):
            raise ssl.SSLEOFError("EOF occurred in violation of protocol")

    ftps.FTPDeSaludTotal.cerrar_datos(_MalCerrado())
    ftps.FTPDeSaludTotal.cerrar_datos(object())  # un socket sin TLS: nada que cerrar


# ── El pantallazo ─────────────────────────────────────────────────────────


def test_el_pantallazo_es_una_imagen_con_lo_que_dijo_el_servidor():
    from PIL import Image

    c = _subir(FtpDePrueba(sin_listado=True), b"abc")
    png = ftps.pantallazo(c, gi=GI, facturas=[FACTURA], quien="Prueba")
    assert png.startswith(b"\x89PNG")
    img = Image.open(io.BytesIO(png))
    assert img.width == 1500 and img.height > 400
    ensayo = ftps.pantallazo(_subir(FtpDePrueba(), b"", ensayo=True))
    assert ensayo.startswith(b"\x89PNG")


# ── Desde la ventana ──────────────────────────────────────────────────────


@pytest.fixture()
def servidor(monkeypatch, tmp_path):
    fake = FtpDePrueba()
    monkeypatch.setattr(ftps, "_conectar", lambda _c: fake)
    monkeypatch.setattr(ftps, "conexion_del_pc", lambda: CONEXION)
    monkeypatch.setenv("CARPETA_DE_LOS_GI", str(tmp_path))
    fake.raiz = tmp_path
    return fake


def _pedir(cliente, glosa_id, *, notificacion=NOTIFICACION, **data):
    archivos = (
        {"notificacion": ("Detalle.txt", notificacion, "text/plain")} if notificacion else None
    )
    return cliente.post(f"/glosas/{glosa_id}/salud-total/subir", files=archivos, data=data)


def test_sube_deja_radicadas_las_facturas_y_arma_la_carpeta_del_gi(db, como, servidor):
    libro = _la_factura_contestada(db)
    esperado = st.el_archivo(st.armar(db, NOTIFICACION)["respuestas"])
    r = _pedir(como(_usuario()), libro.id, consecutivo=GI)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["quedo"] and not d["ensayo"] and d["consecutivo"] == GI
    assert d["radicadas"] == [FACTURA] and d["facturas"] == [FACTURA]
    assert base64.b64decode(d["pantallazo_png"]).startswith(b"\x89PNG")
    assert servidor.archivos[d["nombre"]] == esperado
    db.refresh(libro)
    assert libro.workflow_state == ESTADO_GLOSA_RADICADA and libro.numero_radicado == GI
    assert "comprobado con SIZE" in (libro.radicado_observacion or "")
    soportes = servidor.raiz / GI / "SOPORTES"
    guardados = sorted(p.suffix for p in soportes.iterdir())
    assert guardados == [".png", ".txt"]
    (txt,) = [p for p in soportes.iterdir() if p.suffix == ".txt"]
    assert txt.read_bytes() == esperado
    assert d["carpeta"].endswith(GI) and not d["aviso"]
    assert db.query(AuditLogRecord).filter(AuditLogRecord.accion == ftps.ACCION).count() == 1


def test_el_ensayo_no_sube_nada_ni_toca_la_base(db, como, servidor):
    libro = _la_factura_contestada(db)
    r = _pedir(como(_usuario()), libro.id, notificacion=None, ensayo="true")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ensayo"] and not d["quedo"] and d["constancia"]["carpeta"] == CARPETA
    assert servidor.subidos == []
    db.refresh(libro)
    assert libro.workflow_state != ESTADO_GLOSA_RADICADA


def test_sin_el_gi_no_sube(db, como, servidor):
    libro = _la_factura_contestada(db)
    r = _pedir(como(_usuario()), libro.id)
    assert r.status_code == 400 and "GI" in r.text
    assert servidor.subidos == []


def test_si_ya_esta_en_el_servidor_no_sube_ni_radica(db, como, servidor):
    libro = _la_factura_contestada(db)
    servidor.archivos[st.nombre_del_archivo(False)] = b"el de la manana"
    r = _pedir(como(_usuario()), libro.id, consecutivo=GI)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "YA_ESTA"
    db.refresh(libro)
    assert libro.workflow_state != ESTADO_GLOSA_RADICADA


def test_si_no_quedo_no_radica_y_muestra_lo_que_dijo_el_servidor(db, como, servidor):
    libro = _la_factura_contestada(db)
    servidor.recorta = 5
    r = _pedir(como(_usuario()), libro.id, consecutivo=GI)
    assert r.status_code == 502
    detalle = r.json()["detail"]
    assert detalle["motivo"] == "NO_QUEDO" and "FileZilla" in detalle["mensaje"]
    assert base64.b64decode(detalle["pantallazo_png"]).startswith(b"\x89PNG")
    db.refresh(libro)
    assert libro.workflow_state != ESTADO_GLOSA_RADICADA


def test_la_que_ya_esta_radicada_no_se_vuelve_a_subir(db, como, servidor):
    libro = _la_factura_contestada(db)
    libro.workflow_state = ESTADO_GLOSA_RADICADA
    libro.numero_radicado = "GI-33-1111-2026"
    db.commit()
    r = _pedir(como(_usuario()), libro.id, consecutivo=GI)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "YA_RADICADA"
    assert servidor.subidos == []


def test_si_salud_total_corta_una_vez_sube_al_segundo_intento_y_lo_anota(db, como, servidor):
    libro = _la_factura_contestada(db)
    servidor.cortes_antes = 1
    r = _pedir(como(_usuario()), libro.id, consecutivo=GI)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["quedo"] and d["radicadas"] == [FACTURA]
    assert d["constancia"]["intentos"] == 2 and len(d["constancia"]["cortes"]) == 1
    assert d["constancia"]["cortes"][0].startswith("SSLEOFError")
    db.refresh(libro)
    assert libro.workflow_state == ESTADO_GLOSA_RADICADA
    assert "Quedó al intento 2" in (libro.radicado_observacion or "")


def test_si_salud_total_corta_todas_las_veces_la_ventana_lo_dice(db, como, servidor):
    libro = _la_factura_contestada(db)
    servidor.cortes_antes = 99
    r = _pedir(como(_usuario()), libro.id, consecutivo=GI)
    assert r.status_code == 502
    detalle = r.json()["detail"]
    assert detalle["motivo"] == "NO_QUEDO"
    assert f"las {ftps.INTENTOS} veces" in detalle["mensaje"]
    assert "no se subió nada" in detalle["mensaje"] and "FileZilla" in detalle["mensaje"]
    assert servidor.subidos == []
    db.refresh(libro)
    assert libro.workflow_state != ESTADO_GLOSA_RADICADA


def test_una_glosa_de_otra_entidad_no_sube_a_salud_total(db, como, servidor):
    libro = _la_factura_contestada(db)
    libro.eps = "FAMISANAR EPS"
    db.commit()
    r = _pedir(como(_usuario()), libro.id, consecutivo=GI)
    assert r.status_code == 400
    assert servidor.subidos == []
