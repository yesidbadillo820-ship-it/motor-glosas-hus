"""POST /consultas/soportes — la ruta de las preguntas a los PDF (P-80, MP-09).

La ruta solo recibe, valida y responde; la lectura y la comprobación las
prueba `tests/test_services/test_consulta_soportes.py`. Acá se corre la ruta
de verdad (con la IA y el servidor de radicación simulados) y se fija:
  · multipart con y sin archivos, y la factura sola con el servidor;
  · lo subido va primero y se le suma lo del servidor; los repetidos se
    quitan por contenido, y dos archivos distintos con el mismo nombre se
    leen los dos, con rótulos distintos (revisión del 19-10);
  · los campos nuevos de la respuesta (para_revisar, contexto de la cita,
    puesto del archivo subido) pasan por el modelo de la ruta;
  · 422 claro sin pregunta, sin archivos ni factura, o con más de 10 PDF;
  · los mismos topes que /analizar (10 PDF, 15 MB, firma %PDF);
  · el rol (auditor o superior) y el cupo de IA;
  · el registro de acceso a datos del paciente, SIN la pregunta;
  · el modelo de IA solo le llega al administrador (decisión del 06-10);
  · no se guarda nada en Mis glosas.
"""

from __future__ import annotations

import asyncio
import json
from io import BytesIO

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.api.routers.consulta_soportes as ruta
from app.database import Base, get_db
from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord

FACTURA = "HUS0000538275"
PREGUNTA = "¿En dónde dice que a JOSEFINA ARDILA le hicieron el procedimiento y qué médico?"
CITA = "Se realiza colecistectomía laparoscópica sin complicaciones"


def _pdf(paginas: list[list[str]]) -> bytes:
    try:
        from reportlab.pdfgen import canvas
    except ImportError:  # pragma: no cover
        pytest.skip("reportlab no instalado")
    buf = BytesIO()
    c = canvas.Canvas(buf)
    for lineas in paginas:
        y = 800
        for linea in lineas:
            c.drawString(40, y, linea)
            y -= 15
        c.showPage()
    c.save()
    return buf.getvalue()


RELLENO = [f"Nota de enfermeria: signos vitales estables renglon {i}" for i in range(30)]
QX = [
    "DESCRIPCION QUIRURGICA",
    "Fecha: 12/07/2026",
    "Cirujano: DR. JUAN CARLOS PEREZ GOMEZ",
    "Se realiza colecistectomia laparoscopica sin complicaciones.",
]


def _historia(qx: list[str] = QX) -> bytes:
    paginas = [RELLENO[:] for _ in range(10)]
    paginas[5] = qx
    return _pdf(paginas)


def _sin_lo_nuevo(documentos: list[dict]) -> list[dict]:
    return [{k: d[k] for k in ("archivo", "paginas", "origen")} for d in documentos]


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def ia(monkeypatch):
    """La IA simulada: contesta el hallazgo de la página 6 del archivo que se
    le haya mostrado (subido o del servidor)."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk-prueba")
    from app.services import modelos_groq

    monkeypatch.setattr(modelos_groq, "cadena", lambda c: ["openai/gpt-oss-120b"])
    llamadas: list[dict] = []

    async def _post(self, url, **k):
        llamadas.append(k["json"])
        usuario = k["json"]["messages"][1]["content"]
        archivo = usuario.split("=== ARCHIVO ", 1)[1].split(" — PÁG", 1)[0]
        contenido = json.dumps(
            {
                "encontrado": True,
                "respuesta": "x",
                "hallazgos": [
                    {
                        "archivo": archivo,
                        "pagina": 6,
                        "fecha": "12/07/2026",
                        "medico": "DR. JUAN CARLOS PEREZ GOMEZ",
                        "cita": CITA,
                    }
                ],
            }
        )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": contenido}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", _post)
    return llamadas


@pytest.fixture
def servidor(tmp_path, monkeypatch):
    """El servidor de radicación con la historia clínica de la factura."""
    import app.services.soportes_autodiscovery_service as sas

    hc = tmp_path / "HEV_900006037_HUS538275.pdf"
    hc.write_bytes(_historia())
    soportes = [{"ruta": str(hc), "tipo": "historia_clinica", "nombre_archivo": hc.name}]

    class _Indice:
        def lookup(self, factura, auto_rebuild=True):
            return list(soportes) if "538275" in factura else []

    async def _caliente(al_esperar=None):
        return False

    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _caliente)
    return hc


def _cliente(db_session, rol: str):
    from app.api.deps import get_usuario_actual
    from app.core.rate_limit import limiter
    from app.main import app
    from app.services import rate_limit_ia

    usuario = UsuarioRecord(id=7, email=f"p80-{rol.lower()}@hus.com", rol=rol, activo=1)
    rate_limit_ia._REGISTRO.pop(f"user:{usuario.email}", None)
    try:
        limiter.reset()
    except Exception:  # pragma: no cover - según la versión de slowapi
        pass
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    return TestClient(app), app


@pytest.fixture
def auditor(db_session):
    c, app = _cliente(db_session, "AUDITOR")
    yield c
    app.dependency_overrides.clear()


@pytest.fixture
def admin(db_session):
    c, app = _cliente(db_session, "SUPER_ADMIN")
    yield c
    app.dependency_overrides.clear()


def _enviar(cliente, pregunta=PREGUNTA, factura=None, archivos=()):
    data = {"pregunta": pregunta}
    if factura:
        data["factura"] = factura
    files = [("archivos", (n, d, "application/pdf")) for n, d in archivos]
    return cliente.post("/consultas/soportes", data=data, files=files or None)


class TestLaRuta:
    def test_con_un_pdf_subido_contesta(self, auditor, ia):
        r = _enviar(auditor, archivos=[("HC_subida.pdf", _historia())])
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["encontrado"] is True
        assert d["hallazgos"][0]["pagina"] == 6
        assert d["hallazgos"][0]["origen"] == "subido"
        assert _sin_lo_nuevo(d["documentos"]) == [
            {"archivo": "HC_subida.pdf", "paginas": 10, "origen": "subido"}
        ]
        assert d["documentos"][0]["posicion_subido"] == 0
        assert d["documentos"][0]["paginas_leidas"] == 10
        assert d["hallazgos"][0]["contexto_antes"].endswith("PEREZ GOMEZ")

    def test_al_auditor_no_le_llega_el_modelo(self, auditor, ia):
        d = _enviar(auditor, archivos=[("HC.pdf", _historia())]).json()
        assert "modelo" not in d
        assert "gpt-oss" not in json.dumps(d) and "groq" not in json.dumps(d).lower()

    def test_al_administrador_si(self, admin, ia):
        d = _enviar(admin, archivos=[("HC.pdf", _historia())]).json()
        assert d["modelo"] == "groq/openai/gpt-oss-120b"

    def test_con_la_factura_sola_lee_el_servidor(self, auditor, ia, servidor):
        r = _enviar(auditor, factura=FACTURA)
        assert r.status_code == 200, r.text
        d = r.json()
        assert _sin_lo_nuevo(d["documentos"]) == [
            {"archivo": servidor.name, "paginas": 10, "origen": "servidor"}
        ]
        assert d["documentos"][0]["posicion_subido"] is None
        assert d["hallazgos"][0]["origen"] == "servidor"
        assert d["soportes_indexados"] == 1
        assert d["factura"] == FACTURA

    def test_lo_subido_va_primero_y_se_suma_al_servidor(self, auditor, ia, servidor):
        d = _enviar(
            auditor, factura=FACTURA, archivos=[("ORDEN.pdf", _pdf([["Orden medica"] * 3]))]
        ).json()
        assert [(x["archivo"], x["origen"]) for x in d["documentos"]] == [
            ("ORDEN.pdf", "subido"),
            (servidor.name, "servidor"),
        ]

    def test_no_repite_el_que_ya_vino_subido(self, auditor, ia, servidor):
        """El mismo archivo (mismo contenido) subido y en el servidor se lee
        una vez, el subido, y el otro se dice."""
        d = _enviar(
            auditor, factura=FACTURA, archivos=[(servidor.name, servidor.read_bytes())]
        ).json()
        assert [(x["archivo"], x["origen"]) for x in d["documentos"]] == [(servidor.name, "subido")]
        assert any(
            o["nombre_archivo"] == servidor.name and "mismo contenido" in o["motivo"]
            for o in d["soportes_omitidos"]
        )

    def test_dos_subidos_con_el_mismo_nombre_se_leen_los_dos(self, auditor, ia):
        """Antes el segundo «HC.pdf» se botaba en silencio, aunque fuera otro
        archivo, y la respuesta era «No aparece»."""
        orden = _pdf([["Orden medica: valoracion por medicina interna"] * 3])
        d = _enviar(auditor, archivos=[("HC.pdf", orden), ("HC.pdf", _historia())]).json()
        assert [(x["archivo"], x["posicion_subido"]) for x in d["documentos"]] == [
            ("HC.pdf", 0),
            ("HC.pdf (2)", 1),
        ]
        assert d["estado"] == "encontrado"
        h = d["hallazgos"][0]
        assert (h["archivo"], h["nombre_archivo"], h["posicion_subido"]) == (
            "HC.pdf (2)",
            "HC.pdf",
            1,
        )

    def test_la_cita_con_un_no_justo_antes_llega_para_revisar(self, auditor, ia):
        qx = QX[:3] + ["NO Se realiza colecistectomia laparoscopica sin complicaciones."]
        d = _enviar(auditor, archivos=[("HC.pdf", _historia(qx))]).json()
        assert d["estado"] == "para_revisar" and d["encontrado"] is False
        assert d["hallazgos"] == []
        x = d["para_revisar"][0]
        assert x["contexto_antes"].endswith("NO") and "«NO»" in x["motivo"]
        assert x["cita"] == "Se realiza colecistectomia laparoscopica sin complicaciones"

    def test_la_factura_sin_soportes_no_revienta(self, auditor, ia, servidor):
        r = _enviar(auditor, factura="HUS0000000001")
        assert r.status_code == 200
        d = r.json()
        assert d["estado"] == "sin_respuesta" and ia == []
        assert "no tiene soportes" in d["aviso"]

    def test_no_guarda_nada_en_mis_glosas(self, auditor, ia, db_session):
        _enviar(auditor, archivos=[("HC.pdf", _historia())])
        assert db_session.query(GlosaRecord).count() == 0


class TestLoQueNoSePuede:
    def test_sin_archivos_ni_factura_es_422(self, auditor, ia):
        r = _enviar(auditor)
        assert r.status_code == 422
        assert "hace falta un PDF o el número de la factura" in r.json()["detail"]
        assert ia == []

    @pytest.mark.parametrize("pregunta", ["", "¿y?", "x" * 1001])
    def test_la_pregunta_de_5_a_1000(self, auditor, ia, pregunta):
        r = _enviar(auditor, pregunta=pregunta, archivos=[("HC.pdf", _historia())])
        assert r.status_code == 422
        assert "al menos 5 letras" in r.json()["detail"]

    def test_mas_de_10_archivos_es_422(self, auditor, ia):
        pdf = _pdf([["uno"]])
        r = _enviar(auditor, archivos=[(f"{i}.pdf", pdf) for i in range(11)])
        assert r.status_code == 422
        assert "hasta 10 PDF" in r.json()["detail"]

    def test_los_mismos_topes_que_analizar(self):
        from app.api.routers import analizar

        assert ruta.MAX_ARCHIVOS == analizar.MAX_ARCHIVOS == 10
        assert ruta.MAX_BYTES_PDF == analizar.MAX_BYTES_PDF == 15_000_000

    def test_lo_que_no_es_pdf_o_pesa_mucho_se_omite_y_se_dice(self, auditor, ia, monkeypatch):
        monkeypatch.setattr(ruta, "MAX_BYTES_PDF", 50_000)
        r = _enviar(
            auditor,
            archivos=[
                ("HC.pdf", _historia()),
                ("foto.jpg", b"\xff\xd8\xff" + b"0" * 2000),
                ("enorme.pdf", b"%PDF-1.4\n" + b"0" * 60_000),
            ],
        )
        assert r.status_code == 200, r.text
        omitidos = {o["nombre_archivo"]: o["motivo"] for o in r.json()["soportes_omitidos"]}
        assert omitidos == {"foto.jpg": "no es un PDF", "enorme.pdf": "pesa más de 15 MB"}

    def test_solo_archivos_que_no_sirven_y_sin_factura_es_422(self, auditor, ia):
        r = _enviar(auditor, archivos=[("foto.jpg", b"\xff\xd8\xff" + b"0" * 2000)])
        assert r.status_code == 422
        assert "foto.jpg: no es un PDF" in r.json()["detail"]

    def test_un_lector_no_puede(self, db_session, ia):
        c, app = _cliente(db_session, "VIEWER")
        try:
            r = _enviar(c, archivos=[("HC.pdf", _historia())])
        finally:
            app.dependency_overrides.clear()
        assert r.status_code == 403
        assert ia == []

    def test_gasta_cupo_de_ia_como_las_demas(self, auditor, ia, monkeypatch):
        from app.services import rate_limit_ia

        monkeypatch.setattr(rate_limit_ia, "LIMITE_MINUTO_USUARIO", 0)
        r = _enviar(auditor, archivos=[("HC.pdf", _historia())])
        assert r.status_code == 429
        assert ia == []


@pytest.fixture
def ia_que_no(monkeypatch):
    """La IA simulada que no encuentra nada, y lo que vio."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk-prueba")
    from app.services import modelos_groq

    monkeypatch.setattr(modelos_groq, "cadena", lambda c: ["openai/gpt-oss-120b"])
    vistos: list[str] = []

    async def _post(self, url, **k):
        vistos.append(k["json"]["messages"][1]["content"])
        contenido = json.dumps({"encontrado": False, "respuesta": "no", "hallazgos": []})
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": contenido}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", _post)
    return vistos


class TestLoQueNoSeLeyoNoEsNoAparece:
    """Revisión en contra del 19-10, hallazgo 19: la factura con 6 PDF en el
    servidor; la descripción quirúrgica queda de 6.ª («solo caben 5»), la IA
    no la ve y contestaba «No aparece»."""

    @pytest.fixture
    def seis(self, tmp_path, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas

        rell = [f"Evolucion medica: paciente estable, renglon {i}" for i in range(20)]

        def guardar(nombre, tipo, paginas):
            p = tmp_path / nombre
            p.write_bytes(_pdf(paginas))
            return {"ruta": str(p), "tipo": tipo, "nombre_archivo": nombre}

        soportes = [
            guardar("HEV_900006037_HUS538275.pdf", "historia_clinica", [rell, rell]),
            guardar("HAU_900006037_HUS538275.pdf", "hoja_atencion_urgencias", [["TRIAGE II"]]),
            guardar("EPI_900006037_HUS538275.pdf", "epicrisis", [["EPICRISIS"] + rell]),
            guardar("HAM_900006037_HUS538275.pdf", "hoja_administracion_medicamentos", [rell]),
            guardar("FEV_900006037_HUS538275.pdf", "factura_electronica", [["FACTURA"]]),
            guardar("DQX_900006037_HUS538275.pdf", "otro", [QX]),
        ]
        rips = tmp_path / "RIPS_900006037_HUS538275.json"
        rips.write_text("{}", encoding="utf-8")
        soportes.append({"ruta": str(rips), "tipo": "rips", "nombre_archivo": rips.name})

        class _Indice:
            def lookup(self, factura, auto_rebuild=True):
                return list(soportes) if "538275" in factura else []

        async def _caliente(al_esperar=None):
            return False

        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
        monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _caliente)
        return soportes

    def test_el_sexto_soporte_deja_la_respuesta_incompleta(self, auditor, ia_que_no, seis):
        r = _enviar(
            auditor,
            pregunta="¿Dónde dice que se le hizo la colecistectomía, la fecha y el cirujano?",
            factura=FACTURA,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert not any("DQX_" in v for v in ia_que_no)  # la IA no la vio
        assert d["estado"] == "incompleto"
        assert "«DQX_900006037_HUS538275.pdf»: solo caben 5 documentos" in d["respuesta"]
        assert "leyó todas las páginas" not in d["aviso"]
        podia = {o["nombre_archivo"]: o["podia_tenerlo"] for o in d["soportes_omitidos"]}
        assert podia == {
            "DQX_900006037_HUS538275.pdf": True,
            # El RIPS no la deja incompleta.
            "RIPS_900006037_HUS538275.json": False,
        }

    def test_lo_subido_que_no_es_pdf_tambien(self, auditor, ia_que_no):
        r = _enviar(
            auditor,
            archivos=[
                ("EVO.pdf", _pdf([["Evolucion: paciente estable, tolera via oral"]])),
                ("DQX_escaneada.tif", b"II*\x00" + b"0" * 100),
            ],
        )
        d = r.json()
        assert d["estado"] == "incompleto"
        assert d["soportes_omitidos"] == [
            {
                "nombre_archivo": "DQX_escaneada.tif",
                "motivo": "no es un PDF",
                "podia_tenerlo": True,
                # La frase de arriba ya lo nombra (revisión c, hallazgos 7 y 15).
                "en_la_frase": True,
            }
        ]

    def test_el_indice_que_se_esta_abriendo(self, auditor, ia_que_no, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas

        async def _no_alcanza(al_esperar=None):
            # Lo que pasa cuando se acaba la espera del índice que se abre.
            raise asyncio.TimeoutError

        monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _no_alcanza)
        monkeypatch.setattr(sas, "_indexer_singleton", None)
        r = _enviar(
            auditor,
            factura=FACTURA,
            archivos=[("EVO.pdf", _pdf([["Evolucion: paciente estable, tolera via oral"]]))],
        )
        d = r.json()
        assert d["estado"] == "incompleto"
        assert "no se buscaron" in d["servidor_sin_leer"]
        assert d["servidor_sin_leer"] in d["respuesta"]


class TestLosArchivosDeDatosDelServidor:
    """Revisión en contra c del 19-10, hallazgo 10: el resultado del validador
    del Ministerio (ResultadosMSPS_…_CUV.json, en la carpeta de cada factura)
    y el FURIPS plano (.txt) contaban como «podía tenerlo», y la pregunta con
    la historia clínica leída entera salía «incompleto»."""

    @pytest.fixture
    def con_datos(self, tmp_path, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas

        hev = tmp_path / "HEV_900006037_HUS0000538275.pdf"
        hev.write_bytes(_pdf([["Evolucion medica: paciente estable, tolera via oral"]] * 3))
        soportes = [{"ruta": str(hev), "tipo": "historia_clinica", "nombre_archivo": hev.name}]
        for nombre, tipo, datos in (
            ("ResultadosMSPS_HUS0000538275_ID39685_A_CUV.json", "resultados_msps", "{}"),
            ("Rips_HUS0000538275.json", "rips", "{}"),
            ("HUS0000538275_CUV.json", "cuv", "{}"),
            ("FURIPS168001007.txt", "furips", "1|2|3"),
        ):
            p = tmp_path / nombre
            p.write_text(datos, encoding="utf-8")
            soportes.append({"ruta": str(p), "tipo": tipo, "nombre_archivo": nombre})

        class _Indice:
            def lookup(self, factura, auto_rebuild=True):
                return list(soportes) if "538275" in factura else []

        async def _caliente(al_esperar=None):
            return False

        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
        monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _caliente)
        return soportes

    def test_leido_el_hev_entero_es_no_aparece(self, auditor, ia_que_no, con_datos):
        r = _enviar(
            auditor,
            pregunta="¿Dónde dice que se le hizo la colecistectomía, la fecha y el cirujano?",
            factura=FACTURA,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["estado"] == "no_aparece", d["respuesta"]
        assert {o["nombre_archivo"]: o["podia_tenerlo"] for o in d["soportes_omitidos"]} == {
            "ResultadosMSPS_HUS0000538275_ID39685_A_CUV.json": False,
            "Rips_HUS0000538275.json": False,
            "HUS0000538275_CUV.json": False,
            "FURIPS168001007.txt": False,
        }


class TestLaFechaYElMedicoQueNoSeComprobaron:
    """Revisión en contra del 19-10, hallazgo 22: la ruta dice, por campo, si
    la IA no dio la fecha o el médico o si los dio y no están escritos así."""

    def test_pasan_por_el_modelo_de_la_ruta(self, auditor, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "gsk-prueba")
        from app.services import modelos_groq

        monkeypatch.setattr(modelos_groq, "cadena", lambda c: ["openai/gpt-oss-120b"])

        async def _post(self, url, **k):
            contenido = json.dumps(
                {
                    "encontrado": True,
                    "respuesta": "x",
                    "hallazgos": [
                        {
                            "archivo": "HC.pdf",
                            "pagina": 6,
                            "fecha": "12 de julio de 2026",
                            "medico": "Dr. Pérez",
                            "cita": CITA,
                        }
                    ],
                }
            )
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": contenido}}]},
                request=httpx.Request("POST", url),
            )

        monkeypatch.setattr(httpx.AsyncClient, "post", _post)
        d = _enviar(auditor, archivos=[("HC.pdf", _historia())]).json()
        h = d["hallazgos"][0]
        # La fecha, por su valor y como la escribe la página.
        assert h["fecha"] == "12/07/2026" and h["fecha_sin_comprobar"] is False
        # «Dr. Pérez» no alcanza para decir cuál médico: no se pudo comprobar.
        assert h["medico"] == "" and h["medico_sin_comprobar"] is True


class TestElRegistro:
    def test_queda_el_acceso_sin_la_pregunta(self, auditor, ia, servidor, db_session):
        _enviar(auditor, factura=FACTURA, archivos=[("ORDEN.pdf", _pdf([["Orden medica"]]))])
        filas = db_session.query(AuditLogRecord).filter_by(accion="CONSULTA_SOPORTES").all()
        assert len(filas) == 1
        fila = filas[0]
        assert fila.tabla == "soportes_share"
        assert fila.usuario_email == "p80-auditor@hus.com"
        assert fila.detalle == (f"factura={FACTURA} pdfs_subidos=1 del_servidor=1 paginas=11")
        todo = " ".join(str(v) for v in (fila.detalle, fila.valor_nuevo, fila.valor_anterior))
        assert "JOSEFINA" not in todo and "procedimiento" not in todo

    def test_sin_factura_queda_un_guion(self, auditor, ia, db_session):
        _enviar(auditor, archivos=[("HC.pdf", _historia())])
        fila = db_session.query(AuditLogRecord).filter_by(accion="CONSULTA_SOPORTES").one()
        assert fila.detalle == "factura=- pdfs_subidos=1 del_servidor=0 paginas=10"
