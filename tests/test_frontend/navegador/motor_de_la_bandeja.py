"""Motor de prueba para la bandeja en el navegador (F-07, fase F0, 20-11-2026).

Levanta el motor de verdad, como `motor_de_prueba.py`, con:
- una base vacía en la carpeta que se le pase (nada del PC, ningún paciente real),
- sin claves de IA (la bandeja no la llama),
- un gestor y un coordinador de prueba, con una clave al azar que queda en
  `clave.txt`, junto a la base. La clave se escribe al final: es la señal de que
  todo quedó listo;
- glosas inventadas para recorrer la bandeja por su dirección:
  - 70 de COOSALUD, causal TA, vencidas (recibidas en 2020), del gestor: dan
    tres páginas de 30;
  - 8 de SANITAS, causal SO, recibidas hoy, del gestor: 3 «listas para
    radicar» y 2 «no listas»;
  - los NIT son inventados (900000001-1 y 900000002-1), para buscar por NIT;
  - 5 de NUEVA EPS de otra persona: solo las ve «Todas». Su nombre no se
    parece al del gestor: hasta el 20-11-2026, «Mis glosas» y la bandeja
    contaban como suyas las glosas cuyo gestor contenía el comienzo de su
    correo, y con «OTRA GESTORA» le salían a «gestor@…». Desde PN-70 la regla
    es estricta (`GlosaRepository._condiciones_de_gestor`);
- con `BANDEJA_CON_BORRADORES=1` en el entorno, además, cuatro borradores del
  piloto automático de FAMISANAR (PN-80, 23-11-2026): uno del gestor con su
  escrito y lo que decidió el piloto, dos del gestor que detuvo el corte del OCR
  (uno sin escrito y otro con el escrito que tenía de antes) y uno de la otra
  persona. Sin la variable no se crean, y las cifras de las demás pruebas no
  cambian.

Lo usa `tests/test_frontend/test_la_bandeja_recuerda_donde_estaba.py`. Se corre así:

    python tests/test_frontend/navegador/motor_de_la_bandeja.py <carpeta> <puerto>
"""

import os
import secrets
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
CARPETA = Path(sys.argv[1])
PUERTO = int(sys.argv[2])
CARPETA.mkdir(parents=True, exist_ok=True)

os.environ.update(
    {
        "DATABASE_URL": f"sqlite:///{(CARPETA / 'motor_de_la_bandeja.db').as_posix()}",
        "DISABLE_SCHEDULERS": "1",
        "SECRET_KEY": secrets.token_hex(32),
        "GLOSA_GRABAR_GLOSAS": "0",
        "AUTO_PILOT_ENABLED": "0",
    }
)
for _clave in (
    "GROQ_API_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "GEMINI_API_KEY_DICTAMEN",
    "SMTP_USER",
    "SMTP_PASSWORD",
):
    os.environ.pop(_clave, None)
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)

from app.core import config as _config  # noqa: E402

_config.Settings.model_config["env_file"] = None
_config.get_settings.cache_clear()

import app.services.soportes_autodiscovery_service as sas  # noqa: E402


class _SinSoportes:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


sas.get_indexer = lambda: _SinSoportes()

from app.main import app  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402

Base.metadata.create_all(bind=engine)

from app.auth import get_password_hash  # noqa: E402
from app.core.tz import ahora_utc  # noqa: E402
from app.models.db import AutoPilotBitacoraRecord, GlosaRecord, UsuarioRecord  # noqa: E402

GESTOR = ("GESTOR DE PRUEBA", "gestor@prueba.local")
db = SessionLocal()
clave = secrets.token_urlsafe(12)
for nombre, email, rol in (
    (GESTOR[0], GESTOR[1], "AUDITOR"),
    ("COORDINADOR DE PRUEBA", "coordinador@prueba.local", "COORDINADOR"),
):
    u = db.query(UsuarioRecord).filter_by(email=email).first()
    if u is None:
        u = UsuarioRecord(nombre=nombre, email=email, rol=rol, activo=1)
        db.add(u)
    u.password_hash = get_password_hash(clave)
    u.must_change_password = 0


def _glosa(factura, eps, codigo, recibida, email=GESTOR[1], gestor=GESTOR[0], **kw):
    db.add(
        GlosaRecord(
            eps=eps,
            paciente="PACIENTE DE PRUEBA",
            factura=factura,
            codigo_glosa=codigo,
            valor_objetado=100000,
            valor_aceptado=0,
            etapa="RESPUESTA",
            estado="PENDIENTE",
            creado_en=ahora_utc(),
            fecha_recepcion=recibida,
            auditor_email=email,
            gestor_nombre=gestor,
            **kw,
        )
    )


hoy = datetime.now()
for i in range(1, 71):
    _glosa(
        f"HUS0000910{i:03d}", "COOSALUD", "TA0201", datetime(2020, 1, 2), tercero_nit="900000001-1"
    )
for i in range(1, 9):
    veredicto = "LISTO" if i <= 3 else "NO_LISTO" if i <= 5 else None
    _glosa(
        f"HUS0000920{i:03d}",
        "SANITAS",
        "SO0101",
        hoy,
        veredicto_radicar=veredicto,
        tercero_nit="900000002-1",
    )
for i in range(1, 6):
    _glosa(
        f"HUS0000930{i:03d}",
        "NUEVA EPS",
        "TA0801",
        hoy,
        email="otra@prueba.local",
        gestor="OTRA PERSONA DE PRUEBA",
    )
db.commit()
if os.environ.get("BANDEJA_CON_BORRADORES") == "1":
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA

    for factura, email, gestor, kw in (
        (
            "HUS0000940001",
            GESTOR[1],
            GESTOR[0],
            {"dictamen": "<p>ESE HUS NO ACEPTA LA GLOSA: la tarifa es la del contrato.</p>"},
        ),
        (
            "HUS0000940002",
            GESTOR[1],
            GESTOR[0],
            {"nota_workflow": "ERROR_OCR: el OCR se cortó en la página 3 de la epicrisis"},
        ),
        (
            "HUS0000940003",
            "otra@prueba.local",
            "OTRA PERSONA DE PRUEBA",
            {"dictamen": "<p>ESE HUS NO ACEPTA LA GLOSA: el soporte está en la historia.</p>"},
        ),
        (
            "HUS0000940004",
            GESTOR[1],
            GESTOR[0],
            {
                "dictamen": "<p>ESE HUS NO ACEPTA LA GLOSA: el escrito de antes del corte.</p>",
                "nota_workflow": "ERROR_OCR: el OCR se cortó al volver a analizarla",
            },
        ),
    ):
        _glosa(
            factura,
            "FAMISANAR",
            "TA0801",
            hoy,
            email=email,
            gestor=gestor,
            workflow_state=ESTADO_CUARENTENA,
            modelo_ia="groq/llama-3.3-70b-versatile",
            **kw,
        )
    db.commit()
    # Lo que decidió el piloto: solo los dos que dejó él (no los del OCR).
    for g in db.query(GlosaRecord).filter(
        GlosaRecord.factura.in_(["HUS0000940001", "HUS0000940003"])
    ):
        db.add(
            AutoPilotBitacoraRecord(
                glosa_id=g.id,
                decision="CANDIDATA",
                regla_aplicada="Confianza 93% · valor bajo · riesgo BAJO",
                confianza=0.93,
                riesgo="BAJO",
                soportes_analizados="[]",
                actor="auto-pilot",
                modelo_utilizado="groq/llama-3.3-70b-versatile",
            )
        )
    db.commit()
if os.environ.get("BANDEJA_CON_CORREO") == "1":
    # P-258 (26-11-2026): una de FAMISANAR ya respondida, con escrito, para que el
    # motor la envíe por correo al servidor falso de la prueba
    # (`test_el_motor_envia_el_correo.py`).
    _glosa(
        "HUS0000950001",
        "FAMISANAR",
        "TA0201",
        hoy,
        workflow_state="RESPONDIDA",
        dictamen="<p>ESE HUS NO ACEPTA LA GLOSA: la tarifa facturada es la pactada.</p>",
        tercero_nit="830003564-7",
    )
    db.commit()
if os.environ.get("BANDEJA_CON_SALUD_MIA") == "1":
    # 30-11-2026: una de SALUD MIA ya respondida, con escrito. SALUD MIA se contesta en su
    # plataforma, y su correo es para cuando la plataforma no deja
    # (`test_salud_mia_por_correo_si_la_plataforma_no_deja.py`).
    _glosa(
        "HUS0000980001",
        "FUNDACION SALUD MIA EPS CONTRIBUTIVO",
        "FA0101",
        hoy,
        workflow_state="RESPONDIDA",
        dictamen="<p>ESE HUS NO ACEPTA LA GLOSA FA0101: la estancia facturada es la que se prestó.</p>",
        tercero_nit="900914254",
    )
    db.commit()
if os.environ.get("BANDEJA_PAQUETE_FAMISANAR") == "1":
    # PN-87 (26-11-2026): dos de FAMISANAR calificadas LISTO, con escrito, para el correo
    # de varias facturas de «Radicar respuestas por entidad», y una que el gestor ya
    # radicó hoy con un GI, que la pantalla propone (`test_el_correo_de_varias_facturas.py`).
    _escrito = "<p>ESE HUS NO ACEPTA LA GLOSA: la tarifa facturada es la pactada.</p>"
    for _factura in ("HUS0000960001", "HUS0000960002"):
        _glosa(
            _factura,
            "FAMISANAR",
            "TA0201",
            hoy,
            veredicto_radicar="LISTO",
            dictamen=_escrito,
            tercero_nit="830003564-7",
        )
    _glosa(
        "HUS0000960009",
        "FAMISANAR",
        "TA0201",
        hoy,
        veredicto_radicar="LISTO",
        dictamen=_escrito,
        tercero_nit="830003564-7",
        workflow_state="RADICADA_EN_EPS",
        numero_radicado="GI-33-5802-2026",
        radicado_por=GESTOR[1],
        radicado_en=ahora_utc(),
    )
    db.commit()
if os.environ.get("BANDEJA_CON_CANALES") == "1":
    # 27-11-2026 («no solo fomag quiere que todas las entidades quden como proteger»):
    # una de FOMAG con su concepto contestado, lista para el robot de Horus desde la
    # ventana; una de SEGUROS DEL ESTADO (portal sin robot) y una de PROTEGER (GENESIS,
    # con su robot desde el 09-12-2026, P-263).
    # Los números quedan en canales.json (`test_marcar_radicada_por_su_canal.py`).
    import json

    from app.models.db import ConceptoGlosaRecord

    # El de `tests/test_api/test_robot_de_fomag_en_el_motor.py`: pasa los frenos de hoy.
    _escrito = (
        "<div><p>ESE HUS NO ACEPTA LA GLOSA TA0201 por $ 117.300. El servicio se prestó y "
        "la entidad no dice qué valor reconoce ni cómo lo calculó; una glosa de tarifa "
        "solo puede recaer sobre la diferencia.</p><p>Se solicita el levantamiento total "
        "y, en su defecto, la mesa de conciliación.</p></div>"
    )
    _glosa("HUS0000970001", "FOMAG", "TA0201", hoy, workflow_state="RESPONDIDA")
    _glosa("HUS0000970002", "SEGUROS DEL ESTADO S.A.", "CO4601", hoy)
    _glosa("HUS0000970003", "PROTEGER EPS", "TA0101", hoy, tercero_nit="901543211")
    # 30-11-2026 (PN-92): SANITAS ya tiene su plantilla, confirmada con el correo del
    # 03-11, y ASMET SALUD desde el 09-12 (PN-98, el correo del 05-10). El correo con las
    # direcciones de la ficha se prueba con CAPITAL SALUD.
    _glosa("HUS0000970007", "CAPITAL SALUD EPS-S", "TA0201", hoy, tercero_nit="900298372")
    # La del ensayo del 27-11 (HUS0000580849): en BORRADOR, con su escrito. La ventana
    # tiene que decir que falta marcarla respondida, y dejar hacerlo ahí mismo.
    _glosa(
        "HUS0000970004",
        "FOMAG",
        "TA0201",
        hoy,
        workflow_state="BORRADOR",
        dictamen="<p>ESE HUS NO ACEPTA LA GLOSA TA0201: el servicio se prestó.</p>",
    )
    db.commit()
    _fomag = db.query(GlosaRecord).filter_by(factura="HUS0000970001").one()
    _fomag.etapa = "INICIAL"
    _fomag.valor_objetado = 117300
    _c = ConceptoGlosaRecord(
        glosa_id=_fomag.id,
        factura=_fomag.factura,
        codigo_glosa="TA0201",
        cups_codigo="890282H",
        cups_descripcion="CONSULTA DE PRIMERA VEZ POR ESPECIALISTA",
        valor_objetado=117300,
        dictamen_html=_escrito,
        respondido_en=ahora_utc(),
    )
    db.add(_c)
    db.commit()
    db.add(
        GlosaRecord(
            eps="FOMAG",
            factura=_fomag.factura,
            codigo_glosa="TA0201",
            valor_objetado=117300,
            valor_aceptado=0,
            codigo_respuesta="RE9901",
            dictamen=_escrito,
            workflow_state="DUPLICADA_OCULTA",
            responde_concepto_id=_c.id,
        )
    )
    db.commit()

    def _id(factura):
        return db.query(GlosaRecord).filter_by(factura=factura).order_by(GlosaRecord.id).first().id

    # 28-11-2026 (G-63): dos de FOMAG que el robot dejó dudosas (envió y Horus no
    # confirmó). La ventana trae «Sí quedó» y «No quedó», para no tener que ir a
    # «Radicar respuestas»: una se resuelve con cada botón.
    from app.models.db import RadicacionEpsRecord

    for _f in ("HUS0000970005", "HUS0000970006"):
        _glosa(_f, "FOMAG", "TA0201", hoy, workflow_state="RESPONDIDA", dictamen=_escrito)
    db.commit()
    for _f in ("HUS0000970005", "HUS0000970006"):
        db.add(
            RadicacionEpsRecord(
                glosa_id=_id(_f),
                clave_idempotencia=f"prueba-dudosa-{_f}",
                eps="FOMAG",
                portal="FOMAG",
                estado="VERIFICAR_MANUAL",
                intentos=1,
                ultimo_error=(
                    "Se envió y no se pudo confirmar: Horus no dijo «Respuesta guardada "
                    "con éxito» después del ✓."
                ),
            )
        )
    db.commit()

    # 04-12-2026 (HUS0000568991): una del Dispensario que el robot del SIMED encontró ya
    # contestada y dejó para una persona, y una de FOMAG que nadie ha tocado.
    _glosa(
        "HUS0000970008",
        "DISPENSARIO MEDICO BUCARAMANGA",
        "TA0801",
        hoy,
        workflow_state="RESPONDIDA",
        dictamen=_escrito,
    )
    _glosa("HUS0000970009", "FOMAG", "TA0201", hoy, workflow_state="RESPONDIDA", dictamen=_escrito)
    db.commit()
    db.add(
        RadicacionEpsRecord(
            glosa_id=_id("HUS0000970008"),
            clave_idempotencia="prueba-ya-contestada-HUS0000970008",
            eps="DISPENSARIO MEDICO BUCARAMANGA",
            portal="SIMED",
            estado="HUMANO_REQUERIDO",
            intentos=1,
            ultimo_error=(
                "La factura no está pendiente en el SIMED (Factura 970008 no está en "
                "pendientes (¿ya finalizada?).). Puede que ya se haya enviado: mírela en el "
                "SIMED."
            ),
        )
    )
    db.commit()

    (CARPETA / "canales.json").write_text(
        json.dumps(
            {
                "fomag": _fomag.id,
                "seguros": _id("HUS0000970002"),
                "proteger": _id("HUS0000970003"),
                "fomag_borrador": _id("HUS0000970004"),
                "dudosa_no": _id("HUS0000970005"),
                "dudosa_si": _id("HUS0000970006"),
                "simed_ya_contestada": _id("HUS0000970008"),
                "fomag_sin_tocar": _id("HUS0000970009"),
                "sanitas": _id("HUS0000920001"),
                "ficha": _id("HUS0000970007"),
            }
        ),
        encoding="utf-8",
    )
db.close()
# La clave se escribe al final: es la señal de que todo quedó listo.
(CARPETA / "clave.txt").write_text(clave, encoding="utf-8")

import uvicorn  # noqa: E402

uvicorn.run(app, host="127.0.0.1", port=PUERTO, log_level="warning")
