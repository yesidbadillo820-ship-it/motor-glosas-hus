"""El motor envía la respuesta de glosa desde el buzón del hospital (P-258, 26-11-2026).

Yesid, 26-11-2026: «si yo le dijera al motor de glosas que se conecte a una cuenta de
gmail en este caso la del hus glosasydevoluciones@hus.gov.co y que desde hay prepare el
correo lo envie y saque ella misma la evidencia de que se envio se podria hacer». Y el
mismo día: «pero por ahora solo nos vamos a enfocar en que envie la respuesta de la
glosa».

Se prueba contra un servidor de correo falso que habla como Gmail (STARTTLS, clave y
certificado propio, `tests/correo_falso.py`): nada sale de este equipo. Las glosas y
los valores son inventados; las direcciones de FAMISANAR son las de la plantilla real
(`app/data/correo_de_respuesta_de_glosas.json`, P-160).
"""

from __future__ import annotations

import email
import email.policy
import hashlib
import io
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pdfplumber
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import AuditLogRecord, EnvioCorreoRecord, GlosaRecord, UsuarioRecord
from app.services import envio_de_la_respuesta as er
from app.services.radicacion_entidades import correo_de_respuesta
from tests.correo_falso import CLAVE, USUARIO, ServidorDeCorreoFalso, puerto_cerrado

RAIZ = Path(__file__).resolve().parents[2]
GI = "GI-33-5800-2026"
FACTURA = "HUS0000999901"
DESDE_DEL_HOSPITAL = "glosasydevoluciones@hus.gov.co"
FAMISANAR = correo_de_respuesta(["FAMISANAR EPS"], ["830003564-7"])
PARA_FAMISANAR = [
    "respuestaglosas@famisanar.com.co",
    "auditoriactasintra@famisanar.com.co",
    "respaldo.glosas@famisanar.com.co",
    "notificacion.glosas@famisanar.com.co",
]
ESCRITO = (
    "<p>ESE HUS NO ACEPTA LA GLOSA. La tarifa facturada es la pactada en el contrato y "
    "el servicio se prestó conforme a la orden médica.</p>"
)


def _glosa_simple(**kw):
    datos = dict(factura=FACTURA, valor_objetado=523009, valor_aceptado=0)
    datos.update(kw)
    return SimpleNamespace(**datos)


def _partes(datos: bytes):
    # Como lo lee un programa de correo: con los encabezados largos ya desdoblados.
    m = email.message_from_bytes(datos, policy=email.policy.default)
    texto = adjunto = nombre = None
    for parte in m.walk():
        if parte.get_content_type() == "text/plain":
            texto = parte.get_payload(decode=True).decode("utf-8")
        if parte.get_filename():
            nombre, adjunto = parte.get_filename(), parte.get_payload(decode=True)
    return m, texto, nombre, adjunto


def _texto_pdf(datos: bytes) -> str:
    with pdfplumber.open(io.BytesIO(datos)) as doc:
        return "\n".join(p.extract_text() or "" for p in doc.pages)


# ═══════════════════════════════════════════════════════════════════════
#  1 · El molde es el de la pantalla
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.parametrize(
    "valor,esperado",
    [
        (0, "0"),
        (999, "999"),
        (1234, "1.234"),
        (435000, "435.000"),
        (523009.0, "523.009"),
        (1234567.5, "1.234.568"),
        (-5000, "-5.000"),
        (None, "0"),
        ("no es un número", "0"),
    ],
)
def test_los_pesos_salen_como_en_la_pantalla(valor, esperado):
    assert er.pesos(valor) == esperado


def test_el_molde_es_el_de_la_pantalla():
    base = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
    # Los mismos valores por omisión en los dos lados.
    assert "join(gi || 'GI-__-____-2026')" in base
    assert "join(facturas || '[sin facturas]')" in base
    assert er.con_los_datos("{gi} {facturas} {glosado} {aceptado}", "", "", None, None) == (
        "GI-__-____-2026 [sin facturas] $ 0 $ 0"
    )


def test_el_texto_de_una_factura_es_el_mismo_en_el_navegador():
    """P-269 (G-73, 09-12-2026): con una sola factura, el texto en singular, si la
    plantilla lo trae. La pantalla (`V2.textoDelCorreo`) escoge el mismo que el motor."""
    node = shutil.which("node")
    if not node:
        pytest.skip("no hay node en este equipo")
    import json

    from app.services.radicacion_entidades import correo_de_respuesta

    sanitas = correo_de_respuesta(["SANITAS"], ["800251440"])
    base = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
    i = base.index("V2.textoDelCorreo = function")
    funcion = base[i : base.index("};", i) + 2]
    casos = [[FAMISANAR, 1], [FAMISANAR, 2], [FAMISANAR, 0], [sanitas, 1]]
    guion = (
        "var V2 = {};" + funcion + "var casos = JSON.parse(process.argv[1]);"
        "console.log(JSON.stringify(casos.map(function (c) {"
        " return V2.textoDelCorreo(c[0], c[1]); })));"
    )
    salida = subprocess.run(
        [node, "-e", guion, json.dumps(casos)], capture_output=True, text=True, check=True
    )
    del_navegador = json.loads(salida.stdout)
    assert del_navegador == [er.el_texto(cr, n) for cr, n in casos]
    assert "de la factura {facturas}" in del_navegador[0]
    assert "de las facturas {facturas}" in del_navegador[1] == del_navegador[2]
    assert del_navegador[3] == sanitas["texto"], "sin texto en singular, el de siempre"


def test_el_molde_da_lo_mismo_que_el_navegador():
    """El JavaScript de la pantalla, corrido de verdad, contra el de Python."""
    node = shutil.which("node")
    if not node:
        pytest.skip("no hay node en este equipo")
    base = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
    i = base.index("V2.correoConLosDatos = function")
    funcion = base[i : base.index("};", i) + 2]
    guion = (
        "var V2 = {}; var window = {SDS_FMT: {num: function (v) { var n = Number(v);"
        " if (v === null || v === undefined || v === '' || isNaN(n)) return '0';"
        " return n.toLocaleString('es-CO', { maximumFractionDigits: 0 }); }}};"
        "var SDS_FMT = window.SDS_FMT;"
        "V2.num = function (v) { return window.SDS_FMT.num(v); };"
        + funcion
        + "var casos = JSON.parse(process.argv[1]);"
        "console.log(JSON.stringify(casos.map(function (c) {"
        " return V2.correoConLosDatos(c[0], c[1], c[2], c[3], c[4]); })));"
    )
    casos = [
        [FAMISANAR["texto"], GI, FACTURA, 523009, 0],
        [FAMISANAR["asunto"], "", "", 0, 0],
        ["{glosado}|{aceptado}", GI, FACTURA, 1234567.5, 435000],
        ["{facturas}", GI, "HUS1, HUS2 y HUS3", 999, 1234],
    ]
    import json

    salida = subprocess.run(
        [node, "-e", guion, json.dumps(casos)], capture_output=True, text=True, timeout=60
    )
    assert salida.returncode == 0, salida.stderr
    del_navegador = json.loads(salida.stdout)
    de_python = [er.con_los_datos(*c) for c in casos]
    assert del_navegador == de_python


# ═══════════════════════════════════════════════════════════════════════
#  2 · El correo
# ═══════════════════════════════════════════════════════════════════════


def test_el_correo_de_verdad_va_a_la_entidad_con_el_pdf():
    pdf = b"%PDF-1.4 la respuesta de prueba"
    c = er.armar_el_correo(FAMISANAR, _glosa_simple(), GI, pdf, DESDE_DEL_HOSPITAL, prueba=False)
    m, texto, nombre, adjunto = _partes(c.eml)
    assert c.para == PARA_FAMISANAR
    assert m["From"] == DESDE_DEL_HOSPITAL
    assert [x.strip() for x in m["To"].split(",")] == PARA_FAMISANAR
    assert m["Cc"] is None and m["Bcc"] is None
    assert m["Subject"] == "NOTIFICACION RESPUESTA GLOSA INICIAL FAMISANAR " + GI
    assert m["Date"] and m["Message-ID"].endswith("@hus.gov.co>")
    assert m["Message-ID"] == c.message_id
    assert "Señores FAMISANAR EPS" in texto
    # P-269 (G-73, 09-12-2026): con una sola factura, en singular.
    assert f"de la factura {FACTURA} ({GI}), con su trámite de objeción." in texto
    assert "Valor glosado: $ 523.009. Valor aceptado: $ 0." in texto
    assert (nombre, adjunto) == (f"{FACTURA}.pdf", pdf)


def test_la_prueba_va_solo_al_buzon():
    c = er.armar_el_correo(FAMISANAR, _glosa_simple(), GI, b"%PDF", DESDE_DEL_HOSPITAL, prueba=True)
    m, texto, _, _ = _partes(c.eml)
    assert c.para == [DESDE_DEL_HOSPITAL]
    assert m["To"] == DESDE_DEL_HOSPITAL
    assert m["Subject"].startswith("[PRUEBA] NOTIFICACION RESPUESTA GLOSA INICIAL FAMISANAR")
    assert texto.startswith("PRUEBA DEL MOTOR DE GLOSAS. Este correo no se le envió a FAMISANAR")
    # Las direcciones de la entidad solo se nombran en el texto: no reciben nada.
    assert all(d in texto for d in PARA_FAMISANAR)
    assert not any(d in (m["To"] or "") for d in PARA_FAMISANAR)


def test_el_asunto_largo_no_queda_con_un_espacio_adelante():
    """Con «[PRUEBA] » el asunto de FAMISANAR pasa de 70 letras: no se parte."""
    c = er.armar_el_correo(FAMISANAR, _glosa_simple(), GI, b"%PDF", DESDE_DEL_HOSPITAL, prueba=True)
    assert b"\r\nSubject: [PRUEBA] NOTIFICACION" in c.eml
    con_tildes = dict(
        FAMISANAR, asunto="NOTIFICACIÓN RESPUESTA GLOSA INICIAL FAMISANAR {gi} ÚLTIMA"
    )
    c = er.armar_el_correo(
        con_tildes, _glosa_simple(), GI, b"%PDF", DESDE_DEL_HOSPITAL, prueba=True
    )
    m, _, _, _ = _partes(c.eml)
    assert (
        m["Subject"] == "[PRUEBA] NOTIFICACIÓN RESPUESTA GLOSA INICIAL FAMISANAR " + GI + " ÚLTIMA"
    )
    assert all(len(r) <= 78 for r in c.eml.split(b"\r\n\r\n")[0].split(b"\r\n"))


def test_el_correo_sale_en_siete_bits():
    """quoted-printable: pasa por cualquier servidor con las tildes intactas."""
    c = er.armar_el_correo(
        FAMISANAR, _glosa_simple(), GI, b"%PDF", DESDE_DEL_HOSPITAL, prueba=False
    )
    assert max(c.eml) < 128
    assert b"\r\n" in c.eml


def test_sin_direcciones_no_se_arma():
    sin = dict(FAMISANAR, para=[])
    with pytest.raises(er.NoSeEnvia) as e:
        er.armar_el_correo(sin, _glosa_simple(), GI, b"%PDF", DESDE_DEL_HOSPITAL, prueba=False)
    assert e.value.motivo == "SIN_DESTINATARIOS"


# ═══════════════════════════════════════════════════════════════════════
#  3 · La entrega, contra el servidor falso
# ═══════════════════════════════════════════════════════════════════════


def _correo(prueba=False):
    return er.armar_el_correo(
        FAMISANAR, _glosa_simple(), GI, b"%PDF-1.4 prueba", USUARIO, prueba=prueba
    )


def _buzon(puerto, clave=CLAVE, modo="real"):
    return er.Buzon(usuario=USUARIO, clave=clave, modo=modo, servidor="127.0.0.1", puerto=puerto)


def test_entrega_con_tls_y_clave(tmp_path):
    c = _correo()
    with ServidorDeCorreoFalso(tmp_path) as s:
        respuesta = er.entregar_a_gmail(c, _buzon(s.puerto), contexto_ssl=s.contexto_ssl())
    assert respuesta == "250 2.0.0 OK 1764170000 prueba-del-motor - gsmtp"
    assert len(s.recibidos) == 1
    assert s.recibidos[0]["para"] == PARA_FAMISANAR
    assert s.recibidos[0]["datos"] == c.eml, "lo que se guarda es lo que salió"


def test_la_clave_mala_no_manda_nada_y_no_se_muestra(tmp_path):
    with ServidorDeCorreoFalso(tmp_path) as s:
        with pytest.raises(er.GmailNoLoRecibio) as e:
            er.entregar_a_gmail(
                _correo(), _buzon(s.puerto, clave="claveequivocada1"), contexto_ssl=s.contexto_ssl()
            )
    assert e.value.motivo == "CLAVE_RECHAZADA"
    assert "contraseña de aplicación" in e.value.mensaje
    assert "claveequivocada1" not in e.value.mensaje
    assert s.recibidos == []


def test_sin_conexion_no_sale_nada():
    with pytest.raises(er.GmailNoLoRecibio) as e:
        er.entregar_a_gmail(_correo(), _buzon(puerto_cerrado()), espera=5)
    assert e.value.motivo == "SIN_CONEXION"
    assert "No salió nada" in e.value.mensaje


def test_una_direccion_rechazada_no_sale_a_ninguna(tmp_path):
    with ServidorDeCorreoFalso(tmp_path, rechazar=(PARA_FAMISANAR[2],)) as s:
        with pytest.raises(er.GmailNoLoRecibio) as e:
            er.entregar_a_gmail(_correo(), _buzon(s.puerto), contexto_ssl=s.contexto_ssl())
    assert e.value.motivo == "DIRECCIONES"
    assert PARA_FAMISANAR[2] in e.value.mensaje
    assert s.recibidos == [] and s.cancelados == 1


def test_si_gmail_no_contesta_despues_de_recibir_es_dudoso(tmp_path):
    with ServidorDeCorreoFalso(tmp_path, cortar_en_data=True) as s:
        with pytest.raises(er.EnvioDudoso) as e:
            er.entregar_a_gmail(_correo(), _buzon(s.puerto), contexto_ssl=s.contexto_ssl())
    assert e.value.motivo == "DUDOSO"
    assert "Enviados" in e.value.mensaje


def test_sin_cifrado_la_clave_no_sale(tmp_path):
    with ServidorDeCorreoFalso(tmp_path, con_tls=False) as s:
        with pytest.raises(er.GmailNoLoRecibio):
            er.entregar_a_gmail(_correo(), _buzon(s.puerto), contexto_ssl=s.contexto_ssl())
    assert s.intentos_de_clave == [] and s.recibidos == []


def test_un_certificado_que_no_es_de_confianza_no_recibe_la_clave(tmp_path):
    """Sin el certificado del servidor falso en la lista de confianza, no se entra."""
    with ServidorDeCorreoFalso(tmp_path) as s:
        with pytest.raises(er.GmailNoLoRecibio):
            er.entregar_a_gmail(_correo(), _buzon(s.puerto), espera=10)
    assert s.intentos_de_clave == [] and s.recibidos == []


# ═══════════════════════════════════════════════════════════════════════
#  4 · La constancia
# ═══════════════════════════════════════════════════════════════════════


def test_la_constancia_dice_lo_que_paso():
    from app.core.tz import ahora_utc

    pdf = b"%PDF-1.4 la respuesta"
    c = er.armar_el_correo(FAMISANAR, _glosa_simple(), GI, pdf, DESDE_DEL_HOSPITAL, prueba=False)
    texto = _texto_pdf(
        er.constancia_del_envio(
            c, entidad="FAMISANAR", factura=FACTURA, gi=GI, respuesta="250 2.0.0 OK 1 x - gsmtp",
            enviado_en=ahora_utc(), usuario="GESTOR DE PRUEBA", prueba=False,
        )
    )  # fmt: skip
    plano = re.sub(r"\s+", "", texto)
    assert "CONSTANCIA DE ENVÍO POR CORREO ELECTRÓNICO" in texto
    for dato in ("FAMISANAR", FACTURA, GI, DESDE_DEL_HOSPITAL, "250 2.0.0 OK", "hora de Colombia"):
        assert dato in texto, dato
    assert re.sub(r"\s+", "", c.message_id) in plano
    assert hashlib.sha256(pdf).hexdigest() in plano
    assert "rebote" in texto


def test_la_constancia_de_la_prueba_dice_que_no_fue_a_la_entidad():
    from app.core.tz import ahora_utc

    c = er.armar_el_correo(FAMISANAR, _glosa_simple(), GI, b"%PDF", DESDE_DEL_HOSPITAL, prueba=True)
    texto = _texto_pdf(
        er.constancia_del_envio(
            c, entidad="FAMISANAR", factura=FACTURA, gi=GI, respuesta="250 OK",
            enviado_en=ahora_utc(), usuario="GESTOR", prueba=True,
        )
    )  # fmt: skip
    assert "PRUEBA" in texto and "NO SE LE ENVIÓ A LA ENTIDAD" in texto


# ═══════════════════════════════════════════════════════════════════════
#  5 · El envío completo, por la ruta del motor
# ═══════════════════════════════════════════════════════════════════════

YO = UsuarioRecord(id=7, email="gestor@prueba.local", nombre="GESTOR DE PRUEBA", rol="AUDITOR", activo=1)  # fmt: skip


@pytest.fixture
def db():
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    ses = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    yield ses
    ses.close()


def _nueva_glosa(db, **kw) -> GlosaRecord:
    datos = dict(
        eps="FAMISANAR EPS",
        tercero_nombre="EPS FAMISANAR S.A.S.",
        tercero_nit="830003564-7",
        factura=FACTURA,
        codigo_glosa="TA0201",
        valor_objetado=523009,
        valor_aceptado=0,
        etapa="INICIAL",
        estado="RESPONDIDA",
        workflow_state="RESPONDIDA",
        dictamen=ESCRITO,
        auditor_email=YO.email,
    )
    datos.update(kw)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


@pytest.fixture
def glosa(db):
    return _nueva_glosa(db)


@pytest.fixture
def correo(tmp_path, monkeypatch):
    """El servidor falso, el buzón apuntando a él y la carpeta de los GI de la prueba."""
    with _servidor(tmp_path) as s:
        monkeypatch.setenv("SSL_CERT_FILE", str(s.ruta_certificado))
        monkeypatch.setenv("CARPETA_DE_LOS_GI", str(tmp_path / "carpetas_gi"))
        s.modo = "real"
        monkeypatch.setattr(
            er, "el_buzon", lambda: er.Buzon(USUARIO, CLAVE, s.modo, "127.0.0.1", s.puerto)
        )
        yield s


def _servidor(tmp_path):
    carpeta = tmp_path / "servidor_de_correo"
    carpeta.mkdir(exist_ok=True)
    return ServidorDeCorreoFalso(carpeta)


@pytest.fixture
def client(db):
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: YO
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _enviar(client, glosa_id, **cuerpo):
    datos = {"consecutivo": GI}
    datos.update(cuerpo)
    return client.post(f"/glosas/{glosa_id}/enviar-correo", json=datos)


def _acciones(db, glosa_id) -> list[str]:
    return [
        a.accion
        for a in db.query(AuditLogRecord)
        .filter(AuditLogRecord.registro_id == glosa_id)
        .order_by(AuditLogRecord.id)
    ]


def test_sin_la_clave_del_buzon_no_sale_nada(client, glosa, monkeypatch):
    monkeypatch.setattr(er, "el_buzon", lambda: er.Buzon("", "", "real"))
    r = _enviar(client, glosa.id, prueba=True)
    assert r.status_code == 409
    assert r.json()["detail"]["motivo"] == "SIN_BUZON"
    assert "AUTORIZAR_CORREO_GLOSAS" in r.json()["detail"]["mensaje"]


def test_la_prueba_va_al_buzon_y_no_toca_la_glosa(client, db, glosa, correo):
    r = _enviar(client, glosa.id, prueba=True)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["x-correo-prueba"] == "1"
    assert "CONSTANCIA DE ENVÍO DE PRUEBA" in _texto_pdf(r.content)
    assert [x["para"] for x in correo.recibidos] == [[USUARIO]]
    db.refresh(glosa)
    assert glosa.workflow_state == "RESPONDIDA" and glosa.numero_radicado is None
    assert _acciones(db, glosa.id) == [er.ACCION_PRUEBA]
    fila = db.query(EnvioCorreoRecord).one()
    assert (fila.contexto, fila.aceptado, fila.destinatario) == ("prueba", True, USUARIO)


def test_a_la_entidad_solo_con_la_orden(client, db, glosa, correo):
    correo.modo = "prueba"
    r = _enviar(client, glosa.id)
    assert r.status_code == 409
    assert r.json()["detail"]["motivo"] == "SOLO_PRUEBAS"
    assert correo.recibidos == []
    db.refresh(glosa)
    assert glosa.workflow_state == "RESPONDIDA"


def test_de_verdad_envia_radica_y_arma_la_carpeta(client, db, glosa, correo, tmp_path):
    r = _enviar(client, glosa.id)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip"
    # Le llegó a FAMISANAR, a sus cuatro direcciones, una sola vez.
    assert [x["para"] for x in correo.recibidos] == [PARA_FAMISANAR]
    enviado = correo.recibidos[0]["datos"]
    m, texto, nombre, adjunto = _partes(enviado)
    assert m["Subject"] == "NOTIFICACION RESPUESTA GLOSA INICIAL FAMISANAR " + GI
    assert nombre == f"{FACTURA}.pdf" and adjunto.startswith(b"%PDF")
    from urllib.parse import unquote

    assert unquote(r.headers["x-correo-message-id"]) == m["Message-ID"]
    # Quedó radicada con el GI y la observación del envío.
    db.refresh(glosa)
    assert glosa.workflow_state == "RADICADA_EN_EPS"
    assert glosa.numero_radicado == GI
    assert glosa.radicado_observacion.startswith(
        f"Enviado por el motor desde {USUARIO} a FAMISANAR el "
    )
    assert m["Message-ID"] in glosa.radicado_observacion
    assert _acciones(db, glosa.id) == [er.ACCION_REAL, "MARCAR_RADICADA", "CARPETA_GI"]
    # La carpeta del GI: la constancia, el correo tal cual salió y el PDF que se mandó.
    carpeta = tmp_path / "carpetas_gi" / GI
    soportes = sorted((carpeta / "SOPORTES").iterdir())
    nombres = [p.name for p in soportes]
    assert len(nombres) == 3, nombres
    eml = next(p for p in soportes if p.suffix == ".eml")
    assert eml.read_bytes() == enviado
    assert any(n.endswith(f"constancia-envio-correo-{FACTURA}.pdf") for n in nombres)
    assert any(n.endswith(f"{FACTURA}.pdf") and "constancia" not in n for n in nombres)
    assert (carpeta / f"{GI}.pdf").is_file()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert f"{GI}/{GI}.pdf" in z.namelist()
    fila = db.query(EnvioCorreoRecord).one()
    assert (fila.contexto, fila.aceptado) == ("respuesta-glosa", True)


def test_no_se_envia_dos_veces_sin_confirmar(client, db, glosa, correo):
    assert _enviar(client, glosa.id).status_code == 200
    otra = _enviar(client, glosa.id)
    assert otra.status_code == 409 and otra.json()["detail"]["motivo"] == "YA_RADICADA"
    # Aunque alguien la saque de radicada, el envío anterior está en la auditoría.
    glosa.workflow_state = "RESPONDIDA"
    db.commit()
    otra = _enviar(client, glosa.id)
    assert otra.status_code == 409 and otra.json()["detail"]["motivo"] == "YA_ENVIADO"
    assert len(correo.recibidos) == 1
    # Con el reenvío confirmado, sale otra vez.
    assert _enviar(client, glosa.id, reenviar=True).status_code == 200
    assert len(correo.recibidos) == 2


def test_no_listo_no_sale_a_la_entidad_pero_la_prueba_si(client, db, correo):
    from app.services.veredicto_guardado import huella

    g = _nueva_glosa(db, veredicto_radicar="NO_LISTO", veredicto_huella=huella(ESCRITO))
    r = _enviar(client, g.id)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "NO_LISTO"
    assert _enviar(client, g.id, prueba=True).status_code == 200
    assert [x["para"] for x in correo.recibidos] == [[USUARIO]]


def test_el_borrador_del_piloto_no_sale_sin_liberarlo(client, db, correo):
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA

    g = _nueva_glosa(db, workflow_state=ESTADO_CUARENTENA)
    r = _enviar(client, g.id)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "BORRADOR"
    assert correo.recibidos == []


def test_una_entidad_que_no_se_contesta_por_correo(client, db, correo):
    g = _nueva_glosa(db, eps="NUEVA EPS", tercero_nombre="NUEVA EPS S.A.", tercero_nit="900156264")
    r = _enviar(client, g.id, prueba=True)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "SIN_CORREO"


def test_un_gi_mal_escrito_no_pasa(client, glosa, correo):
    r = _enviar(client, glosa.id, consecutivo="33-5800", prueba=True)
    assert r.status_code == 400
    assert correo.recibidos == []


def test_sin_respuesta_no_hay_pdf_que_enviar(client, db, correo):
    g = _nueva_glosa(db, dictamen=None)
    r = _enviar(client, g.id, prueba=True)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "SIN_PDF"


def test_si_gmail_no_responde_la_glosa_no_queda_radicada(client, db, glosa, monkeypatch):
    monkeypatch.setattr(
        er, "el_buzon", lambda: er.Buzon(USUARIO, CLAVE, "real", "127.0.0.1", puerto_cerrado())
    )
    r = _enviar(client, glosa.id)
    assert r.status_code == 502
    assert r.json()["detail"]["motivo"] == "SIN_CONEXION"
    db.refresh(glosa)
    assert glosa.workflow_state == "RESPONDIDA" and glosa.numero_radicado is None
    assert er.ACCION_REAL not in _acciones(db, glosa.id)
    fila = db.query(EnvioCorreoRecord).one()
    assert fila.aceptado is False and "No salió nada" in fila.error


def test_el_gestor_de_otra_glosa_no_puede(client, db, correo):
    g = _nueva_glosa(db, auditor_email="otra@prueba.local")
    assert _enviar(client, g.id, prueba=True).status_code == 403
    assert correo.recibidos == []


def test_la_ficha_dice_si_el_motor_envia_sin_mostrar_la_clave(client, glosa, correo):
    r = client.get(f"/bandeja-glosas/{glosa.id}")
    assert r.status_code == 200, r.text
    motor = r.json()["correo_de_respuesta"]["motor"]
    assert motor == {"configurado": True, "desde": USUARIO, "modo": "real"}
    assert CLAVE not in r.text


# ═══════════════════════════════════════════════════════════════════════
#  5b · Con la autorización de Google (PN-86, Yesid: «B. No activarla»)
# ═══════════════════════════════════════════════════════════════════════

from tests.correo_falso import (  # noqa: E402
    CLIENTE_ID,
    CLIENTE_SECRETO,
    PERMISO_DE_UN_RATO,
    PERMISO_DURADERO,
    ServidorDeGoogleFalso,
)

CUENTA_DEL_HOSPITAL = "glosasydevoluciones@hus.gov.co"


@pytest.fixture(autouse=True)
def _sin_permisos_de_otra_prueba():
    er._PERMISO_DE_UN_RATO.clear()
    yield
    er._PERMISO_DE_UN_RATO.clear()


def _autorizacion(g, permiso=PERMISO_DURADERO, cuenta=CUENTA_DEL_HOSPITAL):
    return er.AutorizacionDeGoogle(
        cuenta=cuenta,
        client_id=CLIENTE_ID,
        client_secret=CLIENTE_SECRETO,
        refresh_token=permiso,
        token_uri=g.url_token,
        enviar_uri=g.url_enviar,
    )


@pytest.fixture
def google(monkeypatch, tmp_path):
    with ServidorDeGoogleFalso() as g:
        monkeypatch.setenv("CARPETA_DE_LOS_GI", str(tmp_path / "carpetas_gi"))
        g.modo = "real"
        monkeypatch.setattr(
            er, "el_buzon", lambda: er.Buzon("", "", g.modo, google=_autorizacion(g))
        )
        yield g


def _correo_del_hospital(prueba=False):
    return er.armar_el_correo(
        FAMISANAR, _glosa_simple(), GI, b"%PDF-1.4 prueba", CUENTA_DEL_HOSPITAL, prueba=prueba
    )


def test_google_recibe_el_mismo_correo_que_se_guarda():
    with ServidorDeGoogleFalso() as g:
        c = _correo_del_hospital()
        respuesta = er.entregar_por_google(c, _autorizacion(g))
    assert respuesta == "200 OK · Gmail lo recibió con el identificador 18c0prueba (SENT)"
    assert g.enviados == [c.eml]
    m, _, _, _ = _partes(g.enviados[0])
    assert [x.strip() for x in m["To"].split(",")] == PARA_FAMISANAR


def test_el_permiso_de_un_rato_se_pide_una_vez_por_hora():
    with ServidorDeGoogleFalso() as g:
        a = _autorizacion(g)
        er.entregar_por_google(_correo_del_hospital(), a)
        er.entregar_por_google(_correo_del_hospital(), a)
    assert g.pedidos_de_permiso == 1 and len(g.enviados) == 2


def test_si_el_permiso_se_vencio_antes_se_pide_otro_una_vez():
    with ServidorDeGoogleFalso() as g:
        g.vencido_una_vez = True
        er.entregar_por_google(_correo_del_hospital(), _autorizacion(g))
    assert g.pedidos_de_permiso == 2 and len(g.enviados) == 1


def test_si_google_retiro_el_permiso_dice_como_volver_a_darlo():
    with ServidorDeGoogleFalso() as g:
        with pytest.raises(er.GmailNoLoRecibio) as e:
            er.entregar_por_google(_correo_del_hospital(), _autorizacion(g, permiso="retirado"))
    assert e.value.motivo == "AUTORIZACION"
    assert "AUTORIZAR_CORREO_GLOSAS" in e.value.mensaje and "No salió nada" in e.value.mensaje
    assert "retirado" not in e.value.mensaje
    assert g.enviados == []


def test_gmail_sin_permiso_de_enviar():
    with ServidorDeGoogleFalso() as g:
        g.responder_envio = (
            403,
            {"error": {"code": 403, "message": "Gmail API has not been used"}},
        )
        with pytest.raises(er.GmailNoLoRecibio) as e:
            er.entregar_por_google(_correo_del_hospital(), _autorizacion(g))
    assert e.value.motivo == "PERMISO" and "API de Gmail" in e.value.mensaje


def test_gmail_con_un_problema_suyo_es_dudoso():
    with ServidorDeGoogleFalso() as g:
        g.responder_envio = (500, {"error": {"code": 500, "message": "Backend Error"}})
        with pytest.raises(er.EnvioDudoso) as e:
            er.entregar_por_google(_correo_del_hospital(), _autorizacion(g))
    assert "Enviados" in e.value.mensaje


def test_si_gmail_corta_sin_contestar_es_dudoso():
    with ServidorDeGoogleFalso() as g:
        g.cortar_envio = True
        with pytest.raises(er.EnvioDudoso):
            er.entregar_por_google(_correo_del_hospital(), _autorizacion(g))


def test_sin_red_no_sale_nada():
    a = er.AutorizacionDeGoogle(
        cuenta=CUENTA_DEL_HOSPITAL,
        client_id=CLIENTE_ID,
        client_secret=CLIENTE_SECRETO,
        refresh_token=PERMISO_DURADERO,
        token_uri=f"http://127.0.0.1:{puerto_cerrado()}/token",
        enviar_uri=f"http://127.0.0.1:{puerto_cerrado()}/send",
    )
    with pytest.raises(er.GmailNoLoRecibio) as e:
        er.entregar_por_google(_correo_del_hospital(), a, espera=5)
    assert e.value.motivo == "SIN_CONEXION"


def test_la_autorizacion_se_lee_del_archivo_y_nada_mas(tmp_path):
    ruta = tmp_path / "gmail_glosas.json"
    assert er.leer_la_autorizacion(ruta) is None  # no existe
    ruta.write_text("{ no es json", encoding="utf-8")
    assert er.leer_la_autorizacion(ruta) is None
    import json

    completa = {
        "cuenta": CUENTA_DEL_HOSPITAL,
        "client_id": CLIENTE_ID,
        "client_secret": CLIENTE_SECRETO,
        "refresh_token": PERMISO_DURADERO,
    }
    ruta.write_text(json.dumps(dict(completa, refresh_token="")), encoding="utf-8")
    assert er.leer_la_autorizacion(ruta) is None, "incompleta: no está configurado"
    ruta.write_text(
        json.dumps(dict(completa, token_uri="http://otro.sitio/token")), encoding="utf-8"
    )
    assert er.leer_la_autorizacion(ruta) is None, "solo Google por https"
    ruta.write_text(json.dumps(completa), encoding="utf-8")
    a = er.leer_la_autorizacion(ruta)
    assert a.cuenta == CUENTA_DEL_HOSPITAL and a.token_uri == er.URL_TOKEN
    assert PERMISO_DURADERO not in repr(a) and CLIENTE_SECRETO not in repr(a)


def test_la_autorizacion_queda_fuera_del_repositorio():
    """Por omisión, al lado del repositorio: en el PC, C:\\motor-glosas\\gmail_glosas.json."""
    assert er.ruta_de_la_autorizacion() == RAIZ.parent / "gmail_glosas.json"
    import tools.autorizar_correo_glosas as bot

    assert bot.salida_por_omision() == er.ruta_de_la_autorizacion()


def test_con_la_autorizacion_la_prueba_va_al_buzon_del_hospital(client, db, glosa, google):
    r = _enviar(client, glosa.id, prueba=True)
    assert r.status_code == 200, r.text
    m, _, _, _ = _partes(google.enviados[0])
    assert m["From"] == CUENTA_DEL_HOSPITAL and m["To"] == CUENTA_DEL_HOSPITAL
    assert m["Subject"].startswith("[PRUEBA] ")
    db.refresh(glosa)
    assert glosa.workflow_state == "RESPONDIDA"


def test_con_la_autorizacion_envia_radica_y_arma_la_carpeta(client, db, glosa, google, tmp_path):
    r = _enviar(client, glosa.id)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip"
    m, _, nombre, _ = _partes(google.enviados[0])
    assert [x.strip() for x in m["To"].split(",")] == PARA_FAMISANAR
    assert nombre == f"{FACTURA}.pdf"
    db.refresh(glosa)
    assert glosa.workflow_state == "RADICADA_EN_EPS" and glosa.numero_radicado == GI
    assert glosa.radicado_observacion.startswith(
        f"Enviado por el motor desde {CUENTA_DEL_HOSPITAL} a FAMISANAR el "
    )
    soportes = list((tmp_path / "carpetas_gi" / GI / "SOPORTES").iterdir())
    eml = next(p for p in soportes if p.suffix == ".eml")
    assert eml.read_bytes() == google.enviados[0], "lo que se guarda es lo que recibió Gmail"
    texto = _texto_pdf(next(p for p in soportes if "constancia" in p.name).read_bytes())
    assert "Gmail lo recibió con el identificador 18c0prueba" in re.sub(r"\s+", " ", texto)


def test_si_el_env_dice_otra_cuenta_no_sale_nada(client, glosa, google, monkeypatch):
    monkeypatch.setattr(
        er, "el_buzon",
        lambda: er.Buzon("otra@hus.gov.co", "", "real", google=_autorizacion(google)),
    )  # fmt: skip
    r = _enviar(client, glosa.id, prueba=True)
    assert r.status_code == 409 and r.json()["detail"]["motivo"] == "OTRA_CUENTA"
    assert google.enviados == []


def test_la_ficha_dice_desde_que_buzon_sin_mostrar_el_permiso(client, glosa, google):
    r = client.get(f"/bandeja-glosas/{glosa.id}")
    assert r.json()["correo_de_respuesta"]["motor"] == {
        "configurado": True,
        "desde": CUENTA_DEL_HOSPITAL,
        "modo": "real",
    }
    for secreto in (PERMISO_DURADERO, CLIENTE_SECRETO, PERMISO_DE_UN_RATO):
        assert secreto not in r.text


def test_la_autorizacion_manda_sobre_la_clave():
    """Si están las dos, entra con la autorización de Google (PN-86)."""
    with ServidorDeGoogleFalso() as g:
        b = er.Buzon(
            "glosasydevoluciones@hus.gov.co", "clave-vieja", "real", google=_autorizacion(g)
        )
        assert b.metodo == "google" and b.desde == CUENTA_DEL_HOSPITAL
        er.entregar(_correo_del_hospital(), b)
    assert len(g.enviados) == 1


# ═══════════════════════════════════════════════════════════════════════
#  6 · En el código
# ═══════════════════════════════════════════════════════════════════════

ROUTER = (RAIZ / "app" / "api" / "routers" / "glosas.py").read_text(encoding="utf-8")


def _funcion(texto: str, nombre: str) -> str:
    i = texto.index(f"def {nombre}(")
    fin = texto.find("\n@router", i)
    return texto[i : fin if fin > 0 else None]


def test_el_router_solo_recibe_y_responde():
    f = _funcion(ROUTER, "enviar_correo_de_la_respuesta")
    assert "er.enviar_la_respuesta(" in f
    assert "smtplib" not in f and "EmailMessage" not in f


def test_la_pantalla_apaga_el_boton_de_la_entidad_cuando_el_motor_no_lo_envia():
    """Lo NO LISTO, el borrador del piloto y, desde el 09-12-2026 (P-264), las direcciones
    de la ficha de Cartera: el motor contesta 409, y la pantalla lo dice antes del clic, con
    el botón apagado y la prueba al buzón disponible."""
    bandeja = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
    i = bandeja.index("function envioDelMotor(")
    f = bandeja[i : bandeja.index("\n  }\n", i)]
    assert "(noListo || borrador || sinRevisar ? ' disabled' : '')" in f
    assert "=== BORRADOR_DEL_PILOTO" in f
    assert 'data-enviar="prueba"' in f and 'data-enviar="real"' in f


def test_marcar_radicada_y_el_envio_escriben_igual():
    assert "dejar_radicada(" in _funcion(ROUTER, "marcar_radicada")
    servicio = (RAIZ / "app" / "services" / "envio_de_la_respuesta.py").read_text(encoding="utf-8")
    assert "dejar_radicada(" in servicio


def test_la_clave_no_esta_en_el_repositorio():
    """La clave vive en el .env del PC: ni el servicio ni la plantilla la traen."""
    plantilla = (RAIZ / "app" / "data" / "correo_de_respuesta_de_glosas.json").read_text(
        encoding="utf-8"
    )
    import json

    for e in json.loads(plantilla)["entidades"]:
        assert not [k for k in e if re.search(r"clave|password|contrase", k, re.I)], e
    config = (RAIZ / "app" / "core" / "config.py").read_text(encoding="utf-8")
    assert 'glosas_correo_clave: str = ""' in config
    assert 'glosas_correo_modo: str = "prueba"' in config
