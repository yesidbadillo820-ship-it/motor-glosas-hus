"""Lo que se sube por la página no se guarda en el servidor del hospital.

11-11-2026, prueba y error de «6 · Consultar» (puntos 1, 2, 8 y 9).

LO QUE PASABA. Dos botones guardaban archivos dentro de la carpeta oficial de
soportes, que en el PC es `\\\\Prime\\radicacion_2026`:

- «Subir paquete .zip», de Soportes: en la raíz, al lado de los meses, o dentro
  del mes y la entidad que se escribiera en «Subcarpeta»;
- «Subir PDF del contrato», de Contratos y tarifas: en una carpeta `contratos`
  de esa misma carpeta. Yesid listó el servidor ese día y ahí estaba, con
  fecha del 24-08-2026. Ese botón, además, mandaba el contrato completo a la
  IA sin dar antes la cuenta (MG-13 dice que eso va después).

LO QUE CUIDAN ESTAS PRUEBAS, con carpetas de mentira:

- lo subido cae en la carpeta propia del motor, nunca en la del servidor;
- igual aparece al buscar, y de una vez, sin rehacer el índice;
- el índice que el PC ya tiene guardado sigue sirviendo (rehacerlo son horas);
- el ZIP dice en claro qué guardó, qué renombró y qué no, y por qué;
- la dirección que contesta sin sesión no dice rutas ni cuentas;
- la lectura de cláusulas con IA está apagada.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import UsuarioRecord
from app.services import soportes_autodiscovery_service as svc

PDF = b"%PDF-1.4\n% soporte de prueba\n"


def _zip(archivos: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for nombre, contenido in archivos.items():
            z.writestr(nombre, contenido)
    return buf.getvalue()


def _todo_lo_de(carpeta: Path) -> list[str]:
    return sorted(str(p.relative_to(carpeta)) for p in carpeta.rglob("*") if p.is_file())


@pytest.fixture
def carpetas(tmp_path, monkeypatch):
    """El servidor del hospital (de mentira, con una factura ya radicada) y la
    carpeta propia del motor, como quedan en el PC de cartera."""
    servidor = tmp_path / "radicacion_2026"
    mes = servidor / "10. OCTUBRE 2026 - SOPORTES RADICACION" / "EPS FICTICIA" / "ENV-9001"
    mes.mkdir(parents=True)
    (mes / "FEV_900006037_HUS900001.pdf").write_bytes(PDF)
    propia = tmp_path / "repo" / "data" / "soportes"
    monkeypatch.setattr(svc, "_raiz_configurada", lambda: str(servidor))
    monkeypatch.delenv("SOPORTES_ROOT", raising=False)
    monkeypatch.setenv("SOPORTES_LOCAL_ROOT", str(propia))
    monkeypatch.setenv("SOPORTES_INDICE_RUTA", str(tmp_path / "soportes_indice.json"))
    monkeypatch.delenv("CONTRATOS_PDF_ROOT", raising=False)
    monkeypatch.delenv("CONTRATOS_CLAUSULAS_IA", raising=False)
    monkeypatch.setattr(svc, "_indexer_singleton", None)
    return {"servidor": servidor, "propia": propia, "tmp": tmp_path}


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _cliente(db_session, rol: str):
    from app.api.deps import get_usuario_actual
    from app.main import app

    usuario = UsuarioRecord(id=1, email="prueba@ejemplo.test", nombre="P", rol=rol, activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    return TestClient(app)


@pytest.fixture
def gestor(carpetas, db_session):
    from app.main import app

    with _cliente(db_session, "AUDITOR") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def coordinacion(carpetas, db_session):
    from app.main import app

    with _cliente(db_session, "COORDINADOR") as c:
        yield c
    app.dependency_overrides.clear()


def _subir(cliente, contenido: bytes, nombre="soportes.zip", subcarpeta: str | None = None):
    datos = {"subcarpeta": subcarpeta} if subcarpeta else {}
    return cliente.post(
        "/soportes-auto/upload-zip",
        files={"file": (nombre, contenido, "application/zip")},
        data=datos,
    )


# ─── 1. Dónde cae ────────────────────────────────────────────────────────────


class TestLaCarpetaDeLoSubido:
    def test_con_el_servidor_configurado_es_la_del_motor(self, carpetas):
        assert svc.carpeta_de_lo_subido() == str(carpetas["propia"])
        assert svc.raiz_de_soportes() == str(carpetas["servidor"])

    def test_sin_la_variable_tampoco_es_el_servidor(self, carpetas, monkeypatch):
        """El vigilante que revive el motor puede arrancarlo sin las variables:
        con el servidor configurado, lo subido va a `data/soportes` del
        repositorio, nunca al servidor."""
        monkeypatch.delenv("SOPORTES_LOCAL_ROOT", raising=False)
        destino = Path(svc.carpeta_de_lo_subido())
        assert destino.parts[-2:] == ("data", "soportes")
        assert str(carpetas["servidor"]) not in str(destino)

    def test_sin_servidor_configurado_es_la_misma_del_indice(self, carpetas, monkeypatch):
        monkeypatch.setattr(svc, "_raiz_configurada", lambda: None)
        monkeypatch.delenv("SOPORTES_LOCAL_ROOT", raising=False)
        monkeypatch.setenv("SOPORTES_ROOT", str(carpetas["tmp"] / "unica"))
        assert svc.carpeta_de_lo_subido() == svc.raiz_de_soportes()

    def test_el_pdf_del_contrato_va_al_lado_no_al_servidor(self, carpetas):
        from app.api.routers.contratos import carpeta_de_los_pdf

        destino = Path(carpeta_de_los_pdf())
        assert destino == carpetas["propia"].parent / "contratos"
        assert str(carpetas["servidor"]) not in str(destino)


class TestElZipNoTocaElServidor:
    def test_cae_en_la_carpeta_del_motor(self, gestor, carpetas):
        antes = _todo_lo_de(carpetas["servidor"])
        r = _subir(gestor, _zip({"FEV_900006037_HUS900050.pdf": PDF}))
        assert r.status_code == 200, r.text
        assert r.json()["guardados"] == 1
        assert _todo_lo_de(carpetas["servidor"]) == antes, "se escribió en el servidor"
        assert _todo_lo_de(carpetas["propia"]) == ["FEV_900006037_HUS900050.pdf"]

    def test_la_subcarpeta_tampoco_lo_lleva_al_servidor(self, gestor, carpetas):
        """Con «Subcarpeta» el gestor lo dejaba dentro del mes y la entidad que
        escribiera, en el servidor. Ahora esa carpeta se crea en la del motor."""
        antes = _todo_lo_de(carpetas["servidor"])
        sub = "10. OCTUBRE 2026 - SOPORTES RADICACION/EPS FICTICIA"
        r = _subir(gestor, _zip({"HEV_900006037_HUS900051.pdf": PDF}), subcarpeta=sub)
        assert r.status_code == 200, r.text
        assert _todo_lo_de(carpetas["servidor"]) == antes
        assert (carpetas["propia"] / sub / "HEV_900006037_HUS900051.pdf").is_file()

    def test_una_subcarpeta_que_se_sale_se_rechaza(self, gestor, carpetas):
        r = _subir(gestor, _zip({"FEV_HUS900052.pdf": PDF}), subcarpeta="../../afuera")
        assert r.status_code == 400
        assert "subcarpeta" in r.json()["detail"].lower()
        assert not (carpetas["tmp"] / "afuera").exists()


# ─── 2. Y aparece al buscar ──────────────────────────────────────────────────


class TestLoSubidoSeEncuentra:
    def test_de_una_vez_sin_rehacer_el_indice(self, gestor, carpetas):
        svc.get_indexer().rebuild()
        r = _subir(gestor, _zip({"FEV_900006037_HUS900050.pdf": PDF}))
        assert r.json()["a_la_vista"] == 1
        assert r.json()["facturas"] == ["HUS900050"]
        encontrados = gestor.get("/soportes-auto/factura/HUS900050").json()
        assert [s["nombre_archivo"] for s in encontrados["soportes"]] == [
            "FEV_900006037_HUS900050.pdf"
        ]

    def test_al_rehacer_el_indice_siguen_ahi_junto_con_los_del_servidor(self, gestor, carpetas):
        _subir(gestor, _zip({"FEV_900006037_HUS900050.pdf": PDF}))
        indexador = svc.SoportesIndexer()
        indexador.rebuild()
        assert indexador.lookup("HUS900050"), "lo subido no se indexó"
        assert indexador.lookup("HUS900001"), "se perdió lo del servidor"
        # Y cada uno sabe de qué carpeta salió.
        rutas = {
            s["nombre_archivo"]: s["ruta"]
            for f in ("HUS900050", "HUS900001")
            for s in indexador.lookup(f)
        }
        assert rutas["FEV_900006037_HUS900050.pdf"].startswith(str(carpetas["propia"]))
        assert rutas["FEV_900006037_HUS900001.pdf"].startswith(str(carpetas["servidor"]))

    def test_subir_lo_mismo_dos_veces_no_lo_duplica(self, gestor, carpetas):
        svc.get_indexer().rebuild()
        contenido = _zip({"FEV_900006037_HUS900050.pdf": PDF})
        _subir(gestor, contenido)
        segunda = _subir(gestor, contenido).json()
        assert segunda["guardados"] == 0 and segunda["ignorados_iguales"] == 1
        assert len(gestor.get("/soportes-auto/factura/HUS900050").json()["soportes"]) == 1

    def test_despues_de_un_reinicio_del_motor_sigue_a_la_vista(self, gestor, carpetas):
        """El motor se reinicia varias veces al día (el autodespliegue). Al
        volver carga el índice guardado, que es el del último recorrido: lo
        subido después tiene que seguir apareciendo, sin esperar a la madrugada."""
        svc.get_indexer().rebuild()  # el recorrido de anoche: queda guardado
        _subir(gestor, _zip({"FEV_900006037_HUS900050.pdf": PDF}))  # se sube hoy
        guardado = json.loads(Path(carpetas["tmp"] / "soportes_indice.json").read_text("utf-8"))
        assert "900050" not in guardado["indice"], "la prueba supone que no se guardó"

        reiniciado = svc.SoportesIndexer()  # el motor vuelve a arrancar
        assert reiniciado._cargado_de_disco is True
        assert [e.nombre_archivo for e in reiniciado._indice["900050"]] == [
            "FEV_900006037_HUS900050.pdf"
        ]
        assert "900001" in reiniciado._indice, "se perdió lo del servidor"
        # Y no se duplica si se vuelve a mirar la carpeta.
        assert reiniciado._releer_lo_subido() == 0

    def test_un_archivo_a_medio_escribir_no_entra(self, carpetas):
        svc.SoportesIndexer().rebuild()
        carpetas["propia"].mkdir(parents=True, exist_ok=True)
        (carpetas["propia"] / "FEV_900006037_HUS900070.pdf.tmp").write_bytes(PDF)
        reiniciado = svc.SoportesIndexer()
        assert "900070" not in reiniciado._indice

    def test_el_indice_guardado_del_pc_sigue_sirviendo(self, carpetas):
        """Rehacer el índice del servidor de verdad son horas (473.581 archivos
        por la red). El archivo guardado lleva la carpeta del servidor en
        «raiz»: eso no cambió, así que un motor nuevo lo carga tal cual."""
        primero = svc.SoportesIndexer()
        primero.rebuild()
        guardado = json.loads(Path(carpetas["tmp"] / "soportes_indice.json").read_text("utf-8"))
        assert guardado["raiz"] == str(carpetas["servidor"])
        segundo = svc.SoportesIndexer()
        segundo._cargar_de_disco()
        assert segundo._cargado_de_disco is True, "el índice guardado se tomó por ajeno"
        assert "900001" in segundo._indice


# ─── 3. El ZIP dice qué pasó ─────────────────────────────────────────────────


class TestElZipDiceQuePaso:
    def test_la_factura_en_la_carpeta_se_le_pone_al_nombre(self, gestor, carpetas):
        """La pantalla vieja recomendaba `FACTURA_HUS487233/FEV.pdf`: el motor
        decía «guardado» y el archivo no aparecía nunca, porque el índice
        reconoce la factura por el NOMBRE del archivo."""
        r = _subir(gestor, _zip({"FACTURA_HUS900060/FEV.pdf": PDF})).json()
        assert r["guardados"] == 1
        assert r["renombrados"] == [
            {"rel": "FACTURA_HUS900060/FEV.pdf", "quedo": "FEV_HUS900060.pdf"}
        ]
        assert (carpetas["propia"] / "FACTURA_HUS900060" / "FEV_HUS900060.pdf").is_file()
        assert gestor.get("/soportes-auto/factura/HUS900060").json()["total"] == 1

    def test_sin_factura_en_ninguna_parte_no_se_guarda_y_dice_por_que(self, gestor, carpetas):
        r = _subir(gestor, _zip({"documentos/epicrisis.pdf": PDF, "FEV_HUS900061.pdf": PDF})).json()
        assert r["guardados"] == 1
        (rechazo,) = r["rechazados"]
        assert rechazo["motivo"] == "sin_factura"
        assert "de qué factura es" in rechazo["por_que"]
        assert not (carpetas["propia"] / "documentos").exists()

    def test_los_rechazos_van_en_palabras(self, gestor):
        r = _subir(gestor, _zip({"FEV_HUS900062.exe": b"MZ", "FEV_HUS900062.pdf": PDF})).json()
        (rechazo,) = r["rechazados"]
        assert rechazo["motivo"] == "extension_no_permitida"
        assert rechazo["por_que"].startswith("ese tipo de archivo no se guarda")

    def test_un_zip_vacio_no_dice_extraccion_completa(self, gestor):
        """Contestaba «✅ Extraccion completa: 0 guardados»."""
        r = _subir(gestor, _zip({}))
        assert r.status_code == 400
        assert r.json()["detail"] == "El ZIP no trae ningún archivo."

    def test_un_archivo_que_no_es_zip(self, gestor):
        r = _subir(gestor, b"esto no es un zip, es un texto cualquiera de prueba")
        assert r.status_code == 400
        assert "no es un ZIP" in r.json()["detail"]

    def test_otra_extension_se_rechaza_antes_de_leerlo(self, gestor):
        r = _subir(gestor, _zip({"FEV_HUS900063.pdf": PDF}), nombre="soportes.rar")
        assert r.status_code == 400 and ".zip" in r.json()["detail"]

    def test_no_deja_salirse_con_el_nombre_de_adentro(self, gestor, carpetas):
        r = _subir(gestor, _zip({"../../FEV_HUS900064.pdf": PDF})).json()
        assert r["guardados"] == 0
        assert r["rechazados"][0]["motivo"] == "path_invalido"
        assert not (carpetas["tmp"] / "FEV_HUS900064.pdf").exists()

    def test_el_de_solo_consulta_no_sube(self, carpetas, db_session):
        from app.main import app

        with _cliente(db_session, "VIEWER") as c:
            r = _subir(c, _zip({"FEV_HUS900065.pdf": PDF}))
        app.dependency_overrides.clear()
        assert r.status_code == 403
        assert not carpetas["propia"].exists() or _todo_lo_de(carpetas["propia"]) == []


# ─── 4. Abrir el archivo que se pidió ────────────────────────────────────────


class TestAbrirElArchivo:
    def test_una_factura_radicada_en_dos_envios_abre_el_del_envio_pedido(self, gestor, carpetas):
        otro = (
            carpetas["servidor"]
            / "11. NOVIEMBRE 2026 - SOPORTES RADICACION"
            / "EPS FICTICIA"
            / "ENV-9002"
        )
        otro.mkdir(parents=True)
        (otro / "FEV_900006037_HUS900001.pdf").write_bytes(PDF + b"segundo envio")
        svc.get_indexer().rebuild()
        soportes = gestor.get("/soportes-auto/factura/HUS900001").json()["soportes"]
        assert {s["env"] for s in soportes} == {"ENV-9001", "ENV-9002"}
        r = gestor.get(
            "/soportes-auto/archivo",
            params={
                "factura": "HUS900001",
                "nombre": "FEV_900006037_HUS900001.pdf",
                "env": "ENV-9002",
            },
        )
        assert r.status_code == 200 and r.content.endswith(b"segundo envio")
        r = gestor.get(
            "/soportes-auto/archivo",
            params={
                "factura": "HUS900001",
                "nombre": "FEV_900006037_HUS900001.pdf",
                "env": "ENV-9001",
            },
        )
        assert r.status_code == 200 and r.content == PDF

    def test_un_envio_que_no_existe_no_abre_otro(self, gestor, carpetas):
        svc.get_indexer().rebuild()
        r = gestor.get(
            "/soportes-auto/archivo",
            params={
                "factura": "HUS900001",
                "nombre": "FEV_900006037_HUS900001.pdf",
                "env": "ENV-0000",
            },
        )
        assert r.status_code == 404

    def test_la_ruta_no_viene_de_afuera(self, gestor, carpetas):
        svc.get_indexer().rebuild()
        r = gestor.get(
            "/soportes-auto/archivo", params={"factura": "HUS900001", "nombre": "../../etc/passwd"}
        )
        assert r.status_code == 400


# ─── 5. La dirección que contesta sin sesión ─────────────────────────────────


class TestLoQueSeVeSinEntrar:
    def test_no_dice_la_ruta_ni_las_cuentas(self, carpetas):
        from app.main import app

        svc.get_indexer().rebuild()
        with TestClient(app) as c:
            r = c.get("/soportes-auto/healthz")
        assert r.status_code == 200
        assert r.json() == {"status": "ok", "razones_degradacion": []}
        assert "radicacion_2026" not in r.text and str(carpetas["tmp"]) not in r.text

    def test_con_la_carpeta_caida_dice_que_hay_problema_y_nada_mas(self, carpetas, monkeypatch):
        from app.main import app

        # Una carpeta que no se puede ni crear: su «carpeta» de arriba es un archivo.
        tapon = carpetas["tmp"] / "tapon"
        tapon.write_text("no soy una carpeta", encoding="utf-8")
        monkeypatch.setattr(svc, "_raiz_configurada", lambda: str(tapon / "radicacion_caida"))
        monkeypatch.setattr(svc, "_indexer_singleton", None)
        with TestClient(app) as c:
            r = c.get("/soportes-auto/healthz")
        assert r.status_code == 503
        cuerpo = r.json()["detail"]
        assert cuerpo["status"] == "degraded"
        assert "carpeta_no_accesible" in cuerpo["razones_degradacion"]
        assert "radicacion_caida" not in r.text and str(carpetas["tmp"]) not in r.text

    def test_el_detalle_si_pide_sesion(self, carpetas):
        from app.main import app

        with TestClient(app) as c:
            assert c.get("/soportes-auto/stats").status_code in (401, 403)

    def test_quien_entro_si_ve_las_dos_carpetas(self, gestor, carpetas):
        s = gestor.get("/soportes-auto/stats").json()
        assert s["raiz"] == str(carpetas["servidor"])
        assert s["carpeta_de_lo_subido"] == str(carpetas["propia"])


# ─── 6. La IA de las cláusulas, apagada ──────────────────────────────────────


class TestLasClausulasConIaEstanApagadas:
    def test_subir_el_pdf_no_guarda_ni_llama_a_la_ia(self, coordinacion, carpetas, monkeypatch):
        """MG-13 (26-10-2026): la IA para las cláusulas va después, solo sobre
        los contratos confirmados y con la cuenta exacta antes."""
        from app.api.routers import contratos

        r = coordinacion.post(
            "/contratos/EPS FICTICIA UNO/pdf",
            files={"file": ("contrato.pdf", PDF * 80, "application/pdf")},
        )
        assert r.status_code == 409, r.text
        assert r.json()["detail"] == contratos.MENSAJE_CLAUSULAS_APAGADAS
        assert "apagada" in r.json()["detail"] and "cuenta" in r.json()["detail"]
        assert not (carpetas["propia"].parent / "contratos").exists()
        assert not (carpetas["servidor"] / "contratos").exists()

    def test_el_gestor_sigue_sin_poder_ni_intentarlo(self, gestor):
        r = gestor.post(
            "/contratos/EPS FICTICIA UNO/pdf",
            files={"file": ("contrato.pdf", PDF * 80, "application/pdf")},
        )
        assert r.status_code == 403

    def test_solo_se_enciende_a_proposito(self, monkeypatch):
        from app.api.routers.contratos import clausulas_con_ia_encendidas

        monkeypatch.delenv("CONTRATOS_CLAUSULAS_IA", raising=False)
        assert clausulas_con_ia_encendidas() is False
        for valor in ("0", "no", "", "false"):
            monkeypatch.setenv("CONTRATOS_CLAUSULAS_IA", valor)
            assert clausulas_con_ia_encendidas() is False
        monkeypatch.setenv("CONTRATOS_CLAUSULAS_IA", "1")
        assert clausulas_con_ia_encendidas() is True
