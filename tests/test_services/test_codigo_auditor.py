"""El código interno de un usuario (para el PDF que se entrega a Facturación).

23-09-2026, pedido de Yesid: en el PDF del oficio de devolución no debe salir
el nombre real del auditor, sino su código interno (el prefijo del correo,
ej. "glosashus15"). Este módulo solo lee `UsuarioRecord`, no inventa nada.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.db import Base, UsuarioRecord
from app.services.codigo_auditor import codigo_de_usuario, codigo_desde_nombre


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


def _usuario(nombre, email):
    return UsuarioRecord(nombre=nombre, email=email, password_hash="x", rol="AUDITOR", activo=1)


class TestCodigoDeUsuario:
    def test_el_codigo_es_el_prefijo_del_correo(self):
        u = _usuario("ELIAS CARVAJAL", "glosashus15@sinacsc.com")
        assert codigo_de_usuario(u) == "glosashus15"

    def test_sin_correo_se_cae_al_nombre(self):
        u = _usuario("ELIAS CARVAJAL", "")
        assert codigo_de_usuario(u) == "ELIAS CARVAJAL"

    def test_sin_nada_no_revienta(self):
        u = _usuario("", "")
        assert codigo_de_usuario(u) == "SIN CODIGO"


class TestCodigoDesdeNombre:
    """Para los oficios generados ANTES de este cambio: solo guardaron el
    nombre, así que el PDF reconstruye el código buscándolo en Usuarios."""

    def test_un_solo_usuario_con_ese_nombre_da_su_codigo(self, db_session):
        db_session.add(_usuario("ELIAS CARVAJAL", "glosashus15@sinacsc.com"))
        db_session.commit()
        assert codigo_desde_nombre(db_session, "ELIAS CARVAJAL") == "glosashus15"

    def test_no_distingue_mayusculas_ni_espacios_de_mas(self, db_session):
        db_session.add(_usuario("Yesid Perez", "glosashus09@sinacsc.com"))
        db_session.commit()
        assert codigo_desde_nombre(db_session, "YESID PEREZ") == "glosashus09"

    def test_nombre_que_no_existe_da_none(self, db_session):
        assert codigo_desde_nombre(db_session, "NADIE CON ESTE NOMBRE") is None

    def test_nombre_vacio_da_none(self, db_session):
        assert codigo_desde_nombre(db_session, "") is None

    def test_nombre_compartido_por_varios_no_adivina(self, db_session):
        """Caso real: el EQUIPO ASEGURADORAS comparte el mismo nombre entre
        4 correos. No hay forma de saber cuál lo generó — mejor no adivinar
        (podría mostrar el código de OTRA persona) que devolver None."""
        for correo in (
            "glosashus12@sinacsc.com",
            "devoluciones02@sinacsc.com",
            "glosashus10@sinacsc.com",
        ):
            db_session.add(_usuario("A_A_A_A (EQUIPO ASEGURADORAS)", correo))
        db_session.commit()
        assert codigo_desde_nombre(db_session, "A_A_A_A (EQUIPO ASEGURADORAS)") is None
