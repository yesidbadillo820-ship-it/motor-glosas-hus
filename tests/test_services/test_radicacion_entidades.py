"""R1 de la radicación ante entidades (03-11-2026): preparar, sin enviar nada.

Yesid, 03-11-2026, con una pantalla de Stitch: «le podriamos implementar una
pagina para que se pueda radicar a las diferentes entidades asi nos toque ir
haciendo paso a paso como lo hemos echo con dispensario y coosalud», y después
«dale, arranca con la R1».

La R1 no envía nada. Por entidad dice qué hay abierto y qué está listo, cuál
vence primero, por dónde se radica (la ficha de entidades de la Suite, sin
usuarios ni claves) y cómo va el libro de radicación que ya existe (V3 · Pilar
1). El canal real: portal con robot (COOSALUD, SIMED, Mutual Ser), portal con
persona (FOMAG, DGH, NUEVA EPS), correo o físico. Nada de «API v4» ni
«hash SHA-256» de la maqueta: ninguna EPS recibe así.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import GlosaRecord, RadicacionEpsRecord, UsuarioRecord
from app.services import radicacion_entidades as re_

COORD = UsuarioRecord(id=1, email="coord@hus.gov.co", nombre="Coord", rol="COORDINADOR", activo=1)


class TestElCanal:
    def test_famisanar_por_correo(self):
        c = re_.canal_de("ENTIDAD PROMOTORA DE SALUD FAMISANAR SAS EN INTERVENCION")
        assert c["modo"] == "CORREO"
        assert "respuestaglosas@famisanar.com.co" in (c["direccion"] + c["correo"])

    def test_coosalud_con_robot(self):
        assert re_.canal_de("COOSALUD EPS S.A.")["modo"] == "ROBOT"

    def test_nueva_eps_con_persona(self):
        assert re_.canal_de("NUEVA EPS")["modo"] == "PERSONA"

    def test_sin_ficha_lo_dice(self):
        c = re_.canal_de("ENTIDAD QUE NO EXISTE EN NINGUNA PARTE")
        assert c["modo"] == "SIN_DEFINIR" and c["ficha"] is None

    def test_nunca_lleva_usuarios_ni_claves(self):
        for nombre in (
            "ADMINISTRADORA DE LOS RECURSOS DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD",
            "COOSALUD EPS",
        ):
            c = re_.canal_de(nombre)
            assert not ({"usuario", "contrasena", "credenciales", "clave"} & set(c))
            assert "ECAT900006037" not in str(c)

    def test_ningun_texto_de_la_ficha_nombra_un_usuario_o_una_clave(self):
        """04-11-2026: en 8 entidades las observaciones de glosas traían
        renglones con el usuario y la clave del portal, y salían en
        `/radicacion/entidades`. Se revisan las 146 fichas, fuera de las
        direcciones web («…/user/login» es una dirección, no una clave)."""
        fichas = re_._ficha()
        assert len(fichas) > 100
        for f in fichas:
            for nombre in ("canal_de", "canal_de_radicacion"):
                canal = getattr(re_, nombre)(f["nombre"])
                for campo, valor in canal.items():
                    fuera = re_._RE_DIRECCION.sub(" ", str(valor or ""))
                    assert not re_._RE_CREDENCIAL.search(fuera), (nombre, campo, f["nombre"])


class TestSinClaves:
    """La ficha puede traer el usuario y la clave en el mismo texto que la
    dirección o las observaciones. Nada de eso sale. Ficha inventada."""

    @pytest.fixture
    def ficha(self, tmp_path, monkeypatch):
        import json

        archivo = tmp_path / "entidades.json"
        archivo.write_text(
            json.dumps(
                {
                    "entidades": [
                        {
                            "nombre": "ENTIDAD INVENTADA DE PRUEBA",
                            "estado_radicacion": "OPERATIVA",
                            "radicacion": {
                                "link": "USUARIO: pepito\nhttps://pepito:x9Kq@portal.inventada.co/radicar?usuario=pepito&clave=x9Kq",
                                "usuario": "pepito",
                                "contrasena": "x9Kq",
                                "correo": "radicacion@inventada.co",
                                "contacto": "Ana Pérez\nClave del portal: x9Kq",
                                "telefono": "6076000000",
                            },
                            "glosas": {
                                "medio": "PLATAFORMA",
                                "link_direccion": "https://glosas.inventada.co/user/login\nUSUARIO WEB : pepito\nCONTRASEÑA: x9Kq",
                                "medio_contacto": "glosas@inventada.co",
                                "observaciones": "Se responde en 15 días.\nuser: pepito / pass: x9Kq",
                                "credenciales": "pepito x9Kq",
                            },
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(re_, "FICHA", archivo)
        re_._ficha.cache_clear()
        yield
        re_._ficha.cache_clear()

    def test_el_canal_de_glosas(self, ficha):
        c = re_.canal_de("ENTIDAD INVENTADA DE PRUEBA")
        assert "pepito" not in str(c) and "x9Kq" not in str(c)
        assert c["direccion"] == "https://glosas.inventada.co/user/login"
        assert c["observaciones"] == "Se responde en 15 días."

    def test_el_canal_de_radicacion(self, ficha):
        c = re_.canal_de_radicacion("ENTIDAD INVENTADA DE PRUEBA")
        assert "pepito" not in str(c) and "x9Kq" not in str(c)
        assert c["link"] == "https://portal.inventada.co/radicar"
        assert c["contacto"] == "Ana Pérez"
        assert c["correo"] == "radicacion@inventada.co" and c["estado"] == "OPERATIVA"

    def test_sin_ficha(self, ficha):
        c = re_.canal_de_radicacion("NADIE QUE EXISTA EN NINGUNA PARTE")
        assert c["ficha"] is None and c["link"] == ""


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()

    def g(i, eps, ver=None, vence=(2026, 11, 13), estado="RESPONDIDA", valor=100000):
        return GlosaRecord(
            id=i,
            eps=eps,
            factura=f"HUS{i:07d}",
            codigo_glosa="SO4201",
            valor_objetado=valor,
            estado=estado,
            veredicto_radicar=ver,
            fecha_vencimiento=datetime(*vence),
            dictamen="<p>escrito</p>",
            creado_en=datetime(2026, 11, 3),
        )

    s.add_all(
        [
            g(1, "ENTIDAD PROMOTORA DE SALUD FAMISANAR SAS", "LISTO", (2026, 11, 13)),
            g(2, "ENTIDAD PROMOTORA DE SALUD FAMISANAR SAS", "NO_LISTO", (2026, 11, 5)),
            g(3, "COOSALUD EPS S.A.", "LISTO"),
            g(4, "COOSALUD EPS S.A.", "LISTO", estado="ACEPTADA"),  # cerrada
        ]
    )
    s.add(
        RadicacionEpsRecord(
            glosa_id=3, portal="COOSALUD", estado="PENDIENTE", clave_idempotencia="prueba-3"
        )
    )
    s.commit()
    yield s
    s.close()


class TestElResumen:
    def test_por_entidad(self, db):
        r = {e["entidad"]: e for e in re_.resumen(db, COORD, "todas")}
        fam = next(v for k, v in r.items() if "FAMISANAR" in k.upper())
        assert fam["abiertas"] == 2 and fam["listas"] == 1 and fam["valor_listas"] == 100000
        assert fam["vence_primero"].startswith("2026-11-05")
        assert fam["canal"]["modo"] == "CORREO"
        coo = next(v for k, v in r.items() if "COOSALUD" in k.upper())
        assert coo["abiertas"] == 1  # la aceptada está cerrada
        assert coo["en_el_libro"] == {"PENDIENTE": 1}

    def test_el_lote_de_una_entidad(self, db):
        lote = re_.lote(db, COORD, "FAMISANAR", "todas")
        assert [g["id"] for g in lote["glosas"]] == [2, 1]  # la que vence primero arriba
        assert lote["glosas"][1]["veredicto"] == "LISTO"
        assert lote["canal"]["modo"] == "CORREO"


class TestElLoteTraeTodasLasCalificadasListo:
    """10-11-2026 (Yesid: «dale, arregle los cuatro»). El detalle trae las primeras
    500 glosas por vencimiento, y lo LISTO de más abajo no entraba al paquete ni al
    libro: en la copia de prueba, 18 en el resumen y 10 en el paquete."""

    def test_lo_listo_pasa_del_tope(self, db, monkeypatch):
        monkeypatch.setattr(re_, "TOPE_DEL_LOTE", 1)
        lote = re_.lote(db, COORD, "FAMISANAR", "todas")
        assert [g["id"] for g in lote["glosas"]] == [2]  # la tabla, con el tope
        assert [g["id"] for g in lote["listas"]] == [1]  # la LISTO, aunque no quepa

    def test_lo_que_ya_esta_en_el_libro_no_va(self, db):
        lote = re_.lote(db, COORD, "COOSALUD", "todas")
        assert [g["id"] for g in lote["glosas"]] == [3]  # la 4 está cerrada
        assert lote["glosas"][0]["en_el_libro"] == "PENDIENTE"
        assert lote["listas"] == []

    def test_el_resumen_y_el_detalle_cuentan_lo_mismo(self, db, monkeypatch):
        monkeypatch.setattr(re_, "TOPE_DEL_LOTE", 1)
        r = {e["entidad"]: e for e in re_.resumen(db, COORD, "todas")}
        fam = next(v for k, v in r.items() if "FAMISANAR" in k.upper())
        assert fam["listas"] == len(re_.lote(db, COORD, "FAMISANAR", "todas")["listas"]) == 1


def test_la_api_dice_lo_mismo_y_pide_sesion(db):
    from fastapi.testclient import TestClient

    from app.api.deps import get_usuario_actual
    from app.database import get_db
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: COORD
    try:
        c = TestClient(app)
        r = c.get("/radicacion/entidades").json()["entidades"]
        assert {e["canal"]["modo"] for e in r} == {"CORREO", "ROBOT"}
        lote = c.get("/radicacion/entidades/lote", params={"entidad": "FAMISANAR"}).json()
        assert [g["id"] for g in lote["glosas"]] == [2, 1]
        assert "contrasena" not in str(r) and "credenciales" not in str(r)
    finally:
        app.dependency_overrides.clear()
