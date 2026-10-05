"""Las pruebas nunca usan la base ni el .env del motor (05-10-2026).

En el PC de cartera, `tools/VERIFICAR.cmd` corre desde C:\\motor-glosas\\repo,
donde está el .env del motor: `DATABASE_URL` apunta a la base real
(data/motorglosas.db) y ahí están las claves de la IA, las del correo y la que
firma las sesiones. La configuración lo leía, así que la batería entera
trabajaba sobre la base real: creaba tablas, sembraba usuarios, y una prueba le
cambiaba por unos segundos la clave al primer usuario («claveinicial»), con el
motor publicado en internet.

`tests/conftest.py` ahora le da a cada corrida su propia base temporal y no lee
el .env. La clase `TestComoEnElPC` arma el escenario del PC en una carpeta
temporal —un .env que apunta a una «base de producción» y trae una clave de IA
de mentira— y corre ahí, desde esa carpeta, las pruebas de
`TestDentroDeLaBateria`. La base de producción no puede cambiar ni un byte.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


class TestDentroDeLaBateria:
    def test_la_base_es_la_temporal_de_la_corrida(self):
        from app.core.config import get_settings

        url = get_settings().database_url
        pedida = os.environ.get("MOTOR_PRUEBAS_DATABASE_URL")
        assert url == pedida if pedida else "motor_pruebas_" in url, url

    def test_lo_que_se_escribe_va_a_la_temporal(self):
        from app.database import Base, engine

        Base.metadata.create_all(bind=engine)
        if not os.environ.get("MOTOR_PRUEBAS_DATABASE_URL"):
            assert "motor_pruebas_" in str(engine.url)

    def test_las_claves_del_motor_no_llegan(self):
        from app.core.config import get_settings

        s = get_settings()
        assert s.groq_api_key == ""
        assert s.anthropic_api_key == ""
        assert s.gemini_api_key == ""
        assert s.smtp_password == ""


class TestComoEnElPC:
    def test_con_el_env_del_motor_la_base_real_no_se_toca(self, tmp_path):
        produccion = tmp_path / "data" / "motorglosas.db"
        produccion.parent.mkdir()
        con = sqlite3.connect(produccion)
        con.execute("CREATE TABLE usuarios_de_verdad (email TEXT, clave TEXT)")
        con.execute("INSERT INTO usuarios_de_verdad VALUES ('jefe@hus.gov.co', 'hash-real')")
        con.commit()
        con.close()
        antes = hashlib.sha256(produccion.read_bytes()).hexdigest()
        (tmp_path / ".env").write_text(
            f"DATABASE_URL=sqlite:///{produccion.as_posix()}\n"
            "GROQ_API_KEY=gsk_de_mentira_solo_para_esta_prueba\n",
            encoding="utf-8",
        )
        # Una consola recién abierta, como la de VERIFICAR.cmd: sin lo que la
        # corrida de afuera ya dejó puesto.
        entorno = {
            k: v
            for k, v in os.environ.items()
            if k not in ("DATABASE_URL", "MOTOR_PRUEBAS_DATABASE_URL", "DISABLE_SCHEDULERS")
            and not k.startswith(("PYTEST_", "COV_"))
        }
        p = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider",
                f"{Path(__file__).resolve()}::TestDentroDeLaBateria",
            ],
            cwd=tmp_path,
            env=entorno,
            capture_output=True,
            text=True,
            timeout=600,
        )
        assert p.returncode == 0, (p.stdout + p.stderr)[-3000:]
        assert hashlib.sha256(produccion.read_bytes()).hexdigest() == antes, (
            "la batería escribió en la base del motor"
        )
        assert not produccion.with_name("motorglosas.db-wal").exists()
        tablas = sqlite3.connect(produccion).execute("SELECT name FROM sqlite_master").fetchall()
        assert tablas == [("usuarios_de_verdad",)]
