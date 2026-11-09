"""La herramienta que encuentra a quién le quedó la contraseña del primer día.

El arreglo de `deps.py` frena a quien esté marcado con `must_change_password`.
Pero eso no alcanza para los usuarios que YA existían: si alguno entró alguna
vez y el motor le quitó la marca sin exigirle el cambio —que es exactamente lo
que pasaba—, hoy sigue con una contraseña deducible de su correo y el arreglo
no lo toca.

Esta herramienta los encuentra comparando, no adivinando.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import pytest  # noqa: E402

from tools.revisar_claves_iniciales import _clave_de_la_regla_vieja, main  # noqa: E402


@pytest.fixture(autouse=True)
def _con_las_tablas():
    """La revisión lee la tabla de usuarios de la base de prueba. Hasta el
    09-11-2026 esa tabla la creaba otra prueba que corriera antes: este archivo
    solo, o de primero en su proceso, fallaba con «no such table: usuarios»."""
    from app.database import engine
    from app.models.db import Base

    Base.metadata.create_all(bind=engine)
    yield


class TestLaReglaVieja:
    def test_es_el_correo_sin_la_arroba(self):
        assert _clave_de_la_regla_vieja("glosashus04@sinacsc.com") == "glosashus04"

    def test_aguanta_un_correo_raro(self):
        assert _clave_de_la_regla_vieja("") == ""
        assert _clave_de_la_regla_vieja("sinarroba") == "sinarroba"


class TestNoCambiaNadaSiNoSeLoPiden:
    def test_sin_marcar_no_toca_la_base(self, capsys):
        """Correrla sin `--marcar` tiene que ser inofensivo: el auditor la
        corre para mirar, no para cambiar."""
        from app.database import SessionLocal
        from app.models.db import UsuarioRecord

        db = SessionLocal()
        antes = {u.email: u.must_change_password for u in db.query(UsuarioRecord).all()}
        db.close()

        main([])

        db = SessionLocal()
        despues = {u.email: u.must_change_password for u in db.query(UsuarioRecord).all()}
        db.close()
        assert antes == despues, "la revisión sin --marcar cambió la base"

    def test_dice_lo_que_encontro(self, capsys):
        main([])
        salida = capsys.readouterr().out
        assert "Usuarios revisados" in salida
        assert "SIN marcar" in salida

    def test_nunca_escribe_una_contraseña(self):
        """La garantía de fondo, leída del código: esta herramienta NO tiene
        por qué tocar `password_hash`. Si algún día lo hiciera, dejaría de ser
        una revisión y pasaría a ser un cambio masivo de claves."""
        import ast

        import tools.revisar_claves_iniciales as mod

        arbol = ast.parse(Path(mod.__file__).read_text(encoding="utf-8"))
        asignados = {
            n.attr
            for n in ast.walk(arbol)
            if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store)
        }
        assert "password_hash" not in asignados, (
            "la revisión está escribiendo contraseñas: eso no es revisar"
        )
        assert "must_change_password" in asignados, "entonces --marcar no hace nada"


class TestLasMarcadasNoEstanCerradas:
    """09-11-2026. La revisión decía «el motor ya los frena» de las cuentas
    marcadas con la clave del primer día, y «No hay nadie en riesgo» si no
    había sin marcar. Pero cambiar la clave solo pide la clave actual: quien
    sepa el correo entra con la regla vieja y pone una suya. Esas cuentas se
    nombran, y se dice cómo cerrarlas."""

    CORREO = "cuenta.vieja.prueba@ejemplo.test"

    def _con_una_cuenta_marcada(self):
        from app.auth import get_password_hash
        from app.database import SessionLocal
        from app.models.db import UsuarioRecord

        db = SessionLocal()
        db.query(UsuarioRecord).filter(UsuarioRecord.email == self.CORREO).delete()
        db.add(
            UsuarioRecord(
                nombre="Cuenta vieja de prueba",
                email=self.CORREO,
                password_hash=get_password_hash(_clave_de_la_regla_vieja(self.CORREO)),
                rol="AUDITOR",
                activo=1,
                must_change_password=1,
            )
        )
        db.commit()
        db.close()

    def _quitarla(self):
        from app.database import SessionLocal
        from app.models.db import UsuarioRecord

        db = SessionLocal()
        db.query(UsuarioRecord).filter(UsuarioRecord.email == self.CORREO).delete()
        db.commit()
        db.close()

    def test_nombra_la_cuenta_y_dice_como_cerrarla(self, capsys):
        self._con_una_cuenta_marcada()
        try:
            codigo = main([])
        finally:
            self._quitarla()
        salida = capsys.readouterr().out
        assert self.CORREO in salida, "no dice cuál es la cuenta marcada"
        assert "se pueden tomar" in salida
        assert "Pass" in salida, "no dice cómo cerrarla"
        assert "No hay nadie en riesgo" not in salida
        assert "el motor ya los frena" not in salida
        assert codigo == 1, "con cuentas por cerrar, la revisión no termina en 0"

    def test_sin_cuentas_viejas_sigue_diciendo_que_no_hay_riesgo(self, capsys):
        self._quitarla()
        codigo = main([])
        salida = capsys.readouterr().out
        if "Marcadas, pero todavía" not in salida and "En riesgo:" not in salida:
            assert "No hay nadie en riesgo" in salida
            assert codigo == 0


class TestMarcarNoRompeNada:
    def test_marcar_no_cambia_ninguna_contraseña(self):
        """Lo importante: marcar NO le cambia la clave a nadie ni lo saca de
        la sesión. Solo le pide una nueva la próxima vez que entre."""
        from app.database import SessionLocal
        from app.models.db import UsuarioRecord

        db = SessionLocal()
        hashes_antes = {u.email: u.password_hash for u in db.query(UsuarioRecord).all()}
        marcas_antes = {u.email: u.must_change_password for u in db.query(UsuarioRecord).all()}
        db.close()

        main(["--marcar"])

        db = SessionLocal()
        usuarios = db.query(UsuarioRecord).all()
        hashes_despues = {u.email: u.password_hash for u in usuarios}
        # Se restaura lo que la prueba haya podido marcar.
        for u in usuarios:
            u.must_change_password = marcas_antes.get(u.email, u.must_change_password)
        db.commit()
        db.close()

        assert hashes_antes == hashes_despues, "le cambió la contraseña a alguien"
