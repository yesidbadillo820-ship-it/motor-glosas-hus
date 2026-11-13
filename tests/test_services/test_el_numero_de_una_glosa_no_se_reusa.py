"""El número de una glosa borrada no lo vuelve a tomar otra.

12-11-2026 (PN-35), punto 4 de la prueba y error de «Papelera». La base le daba
a la glosa nueva «el número más alto que haya, más uno»: borrada la última, la
siguiente tomaba su número, y con él las notas privadas, los comentarios y los
renglones del registro de la vieja, que la nombran por número.

Las bases nuevas ya nacen sin reusar (lo declara el modelo). La del PC ya
existe y se convierte a mano, con ensayo sobre una copia y copia de seguridad
(`tools/glosas_sin_reusar_numeros.py`). Aquí se prueba esa conversión sobre una
base armada como la del PC: la tabla de las glosas completa, con sus 17
índices, hecha a la manera de antes, y con lo que cuelga de ella.
"""

from __future__ import annotations

import hashlib
import http.server
import json
import sqlite3
import threading
import time
from pathlib import Path

import pytest
from sqlalchemy import MetaData, create_engine
from sqlalchemy.dialects import sqlite as dialecto_sqlite
from sqlalchemy.orm import sessionmaker
from sqlalchemy.schema import CreateIndex, CreateTable

from app.database import Base
from app.models.db import GlosaRecord
from app.services import glosas_sin_reusar_numeros as s

RAIZ = Path(__file__).resolve().parents[2]
CUANTAS = 40


def _silencio(_texto: str) -> None:
    pass


def _huella_del_archivo(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _definicion_de_antes() -> list[str]:
    """La tabla de las glosas como la tiene el PC: sin AUTOINCREMENT."""
    vieja = GlosaRecord.__table__.to_metadata(MetaData())
    vieja.dialect_options["sqlite"]["autoincrement"] = False
    dialecto = dialecto_sqlite.dialect()
    sentencias = [str(CreateTable(vieja).compile(dialect=dialecto))]
    sentencias += [
        str(CreateIndex(i).compile(dialect=dialecto))
        for i in sorted(vieja.indexes, key=lambda i: i.name)
    ]
    return sentencias


@pytest.fixture
def vieja(tmp_path) -> Path:
    """Una base como la del PC: las glosas a la manera de antes, y lo demás igual."""
    ruta = tmp_path / "motor.db"
    con = sqlite3.connect(ruta)
    for sentencia in _definicion_de_antes():
        con.execute(sentencia)
    con.commit()
    con.close()
    motor = create_engine(f"sqlite:///{ruta}")
    Base.metadata.create_all(motor)  # las demás tablas; `historial` ya existe y no la toca
    motor.dispose()
    con = sqlite3.connect(ruta)
    assert (
        "AUTOINCREMENT"
        not in con.execute("select sql from sqlite_master where name='historial'")
        .fetchone()[0]
        .upper()
    )
    # Como en el PC, con los meses la tabla gana columnas con ALTER TABLE.
    con.execute("ALTER TABLE historial ADD COLUMN columna_de_despues VARCHAR(20) DEFAULT 'x'")
    for n in range(1, CUANTAS + 1):
        con.execute(
            "insert into historial (eps, paciente, factura, codigo_glosa, valor_objetado, estado, "
            "dictamen, radicado_en) values (?,?,?,?,?,?,?,?)",
            (
                f"ENTIDAD FICTICIA {n % 3}",
                f"PACIENTE FICTICIO {n}",
                f"HUS00099{n:05d}",
                "TA0201" if n % 2 else None,
                1000.5 * n,
                "PENDIENTE",
                "<p>ESE HUS NO ACEPTA GLOSA ñandú «x»</p>" * (n % 4),
                "2026-11-05 15:30:00" if n % 5 == 0 else None,
            ),
        )
        con.execute(
            "insert into conceptos_glosa (glosa_id, factura, valor_objetado) values (?,?,?)",
            (n, f"HUS00099{n:05d}", 10.0 * n),
        )
    con.execute(
        "insert into dictamen_versiones (glosa_id, dictamen_html) values (?,?)", (3, "<p>v1</p>")
    )
    con.commit()
    con.close()
    return ruta


def _todo(ruta: Path) -> dict:
    """Lo que no puede cambiar: los renglones de cada tabla y los índices."""
    con = sqlite3.connect(ruta)
    try:
        tablas = [
            f[0]
            for f in con.execute(
                "select name from sqlite_master where type='table' and name not like 'sqlite_%' order by 1"
            )
        ]
        return {
            "filas": {t: con.execute(f'select * from "{t}" order by 1').fetchall() for t in tablas},
            "indices": con.execute(
                "select name, tbl_name, sql from sqlite_master where type='index' order by 1"
            ).fetchall(),
            "columnas": [f[1:] for f in con.execute("pragma table_info(historial)")],
        }
    finally:
        con.close()


def _borra_la_ultima_y_entra_otra(ruta: Path) -> tuple[int, int]:
    con = sqlite3.connect(ruta)
    try:
        ultima = con.execute("select max(id) from historial").fetchone()[0]
        con.execute("delete from historial where id = ?", (ultima,))
        con.execute("insert into historial (eps) values ('ENTIDAD NUEVA')")
        con.commit()
        return ultima, con.execute("select max(id) from historial").fetchone()[0]
    finally:
        con.close()


# ─── El defecto, y la base nueva ───────────────────────────────────────────


class TestElDefecto:
    def test_la_base_de_antes_le_da_a_otra_el_numero_de_la_borrada(self, vieja):
        ultima, nueva = _borra_la_ultima_y_entra_otra(vieja)
        assert nueva == ultima == CUANTAS

    def test_la_base_que_se_crea_hoy_ya_no(self, tmp_path):
        ruta = tmp_path / "nueva.db"
        motor = create_engine(f"sqlite:///{ruta}")
        Base.metadata.create_all(motor)
        with sessionmaker(bind=motor)() as db:
            for n in range(3):
                db.add(GlosaRecord(eps="ENTIDAD FICTICIA", factura=f"HUS{n}"))
            db.commit()
            ultima = db.query(GlosaRecord).order_by(GlosaRecord.id.desc()).first()
            numero = ultima.id
            db.delete(ultima)
            db.commit()
            otra = GlosaRecord(eps="ENTIDAD FICTICIA", factura="HUS-OTRA")
            db.add(otra)
            db.commit()
            assert otra.id == numero + 1
        motor.dispose()
        assert s.mirar(ruta).ya_no_reusa

    def test_el_modelo_lo_declara(self):
        assert GlosaRecord.__table__.dialect_options["sqlite"]["autoincrement"] is True


# ─── Mirar ─────────────────────────────────────────────────────────────────


class TestMirar:
    def test_dice_como_esta_y_no_cambia_nada(self, vieja):
        antes = _huella_del_archivo(vieja)
        e = s.mirar(vieja)
        assert (e.ya_no_reusa, e.glosas, e.numero_mas_alto, e.siguiente) == (
            False,
            CUANTAS,
            CUANTAS,
            CUANTAS + 1,
        )
        assert e.impedimentos == []
        assert e.pesa_mb > 0 and e.libre_mb > 0 and e.cabe_la_copia
        assert not e.tomaria_uno_usado
        assert _huella_del_archivo(vieja) == antes

    def test_avisa_si_la_proxima_tomaria_un_numero_ya_usado(self, vieja):
        """Se borró la última y está en la papelera: su número es el que sigue."""
        con = sqlite3.connect(vieja)
        con.execute("delete from historial where id = ?", (CUANTAS,))
        con.execute(
            "insert into glosas_eliminadas (glosa_id_original, snapshot_json) values (?, '{}')",
            (CUANTAS,),
        )
        con.commit()
        con.close()
        e = s.mirar(vieja)
        assert (e.numero_mas_alto, e.marca, e.siguiente) == (CUANTAS - 1, CUANTAS, CUANTAS)
        assert e.tomaria_uno_usado

    def test_la_marca_tambien_sale_del_registro(self, vieja):
        con = sqlite3.connect(vieja)
        con.executemany(
            "insert into audit_log (usuario_email, accion, tabla, registro_id) values ('x', ?, ?, ?)",
            [
                ("ELIMINAR_GLOSA", "historial", 77),
                ("RESTAURAR_GLOSA", "glosas", 91),
                ("ACTUALIZAR", "historial", 5000),  # no es un borrado: no cuenta
                ("ELIMINAR_GLOSA", "usuarios", 9000),  # no es de glosas: no cuenta
            ],
        )
        con.commit()
        con.close()
        assert s.mirar(vieja).marca == 91

    def test_no_muestra_nada_de_las_glosas(self, vieja):
        texto = repr(s.mirar(vieja))
        assert "FICTICI" not in texto and "HUS00099" not in texto

    def test_si_no_esta_el_archivo(self, tmp_path):
        with pytest.raises(s.NoSePuede, match="No encuentro el archivo"):
            s.mirar(tmp_path / "no-esta.db")


class TestLaRutaDeLaBase:
    def test_de_la_direccion_a_la_ruta(self):
        assert s.ruta_de_la_base("sqlite:///C:/motor/data/motor.db") == Path(
            "C:/motor/data/motor.db"
        )
        assert s.ruta_de_la_base("sqlite:////var/datos/motor.db") == Path("/var/datos/motor.db")

    @pytest.mark.parametrize(
        "url", ["postgresql://u@h/base", "", "sqlite:///:memory:", "sqlite://"]
    )
    def test_lo_que_no_sirve(self, url):
        with pytest.raises(s.NoSePuede):
            s.ruta_de_la_base(url)


# ─── El ensayo ─────────────────────────────────────────────────────────────


class TestElEnsayo:
    def test_no_toca_la_base(self, vieja):
        antes = _huella_del_archivo(vieja)
        r = s.ensayar(vieja, _silencio)
        assert r.hecho and r.glosas == CUANTAS and r.siguiente == CUANTAS + 1
        assert _huella_del_archivo(vieja) == antes
        assert not s.mirar(vieja).ya_no_reusa

    def test_no_deja_la_copia_tirada(self, vieja):
        s.ensayar(vieja, _silencio)
        assert sorted(p.name for p in vieja.parent.iterdir()) == ["motor.db"]

    def test_la_copia_puede_ir_a_otra_carpeta(self, vieja, tmp_path):
        otra = tmp_path / "otra"
        otra.mkdir()
        assert s.ensayar(vieja, _silencio, otra).hecho
        assert list(otra.iterdir()) == []

    def test_avisa_que_sigue_vivo(self, vieja):
        dicho: list[str] = []
        s.ensayar(vieja, dicho.append)
        junto = " ".join(dicho)
        assert "copiando… 100 %" in junto
        assert f"Copiando {CUANTAS} glosas" in junto
        assert "Revisando la base entera" in junto

    def test_si_no_cabe_la_copia_no_empieza(self, vieja, monkeypatch):
        import collections

        Uso = collections.namedtuple("Uso", "total used free")
        monkeypatch.setattr(s.shutil, "disk_usage", lambda _c: Uso(10**9, 10**9, 1024))
        antes = _huella_del_archivo(vieja)
        with pytest.raises(s.NoSePuede, match="No cabe la copia"):
            s.ensayar(vieja, _silencio)
        assert _huella_del_archivo(vieja) == antes


# ─── De verdad ─────────────────────────────────────────────────────────────


class TestAplicar:
    def test_no_cambia_ni_un_dato(self, vieja):
        antes = _todo(vieja)
        r = s.aplicar(vieja, _silencio)
        despues = _todo(vieja)
        assert r.hecho and not r.ya_estaba and r.glosas == CUANTAS
        assert despues["filas"] == antes["filas"]
        assert despues["indices"] == antes["indices"]
        assert len(antes["indices"]) >= 17
        # Las columnas, iguales; solo la llave pasa a decir que es obligatoria,
        # que ya lo era.
        assert [c[0] for c in despues["columnas"]] == [c[0] for c in antes["columnas"]]
        assert [c[1:] for c in despues["columnas"][1:]] == [c[1:] for c in antes["columnas"][1:]]

    def test_ya_no_reusa(self, vieja):
        s.aplicar(vieja, _silencio)
        assert s.mirar(vieja).ya_no_reusa
        ultima, nueva = _borra_la_ultima_y_entra_otra(vieja)
        assert nueva == ultima + 1

    def test_tampoco_toma_un_numero_que_la_papelera_ya_nombra(self, vieja):
        """La última ya se había borrado antes de convertir: su número no se da."""
        con = sqlite3.connect(vieja)
        con.execute("delete from historial where id = ?", (CUANTAS,))
        con.execute(
            "insert into glosas_eliminadas (glosa_id_original, snapshot_json) values (?, '{}')",
            (CUANTAS,),
        )
        con.commit()
        con.close()
        r = s.aplicar(vieja, _silencio)
        assert r.numero_mas_alto == CUANTAS - 1 and r.siguiente == CUANTAS + 1
        con = sqlite3.connect(vieja)
        con.execute("insert into historial (eps) values ('ENTIDAD NUEVA')")
        con.commit()
        assert con.execute("select max(id) from historial").fetchone()[0] == CUANTAS + 1
        con.close()

    def test_deja_una_copia_de_seguridad_entera(self, vieja):
        antes = _todo(vieja)
        r = s.aplicar(vieja, _silencio)
        copia = Path(r.copia)
        assert copia.is_file() and copia.parent == vieja.parent
        assert "antes-de-no-reusar-numeros-" in copia.name
        assert _todo(copia) == antes
        assert not s.mirar(copia).ya_no_reusa  # la copia es la base de antes

    def test_la_segunda_vez_no_hace_nada(self, vieja):
        s.aplicar(vieja, _silencio)
        huella = _huella_del_archivo(vieja)
        archivos = sorted(p.name for p in vieja.parent.iterdir())
        r = s.aplicar(vieja, _silencio)
        assert r.ya_estaba and not r.hecho and r.copia is None
        assert _huella_del_archivo(vieja) == huella
        assert sorted(p.name for p in vieja.parent.iterdir()) == archivos

    def test_lo_que_cuelga_sigue_atado_a_su_glosa(self, vieja):
        s.aplicar(vieja, _silencio)
        con = sqlite3.connect(vieja)
        con.execute("PRAGMA foreign_keys = ON")
        assert con.execute("pragma foreign_key_check").fetchall() == []
        assert (
            con.execute("select count(*) from conceptos_glosa where glosa_id = 3").fetchone()[0]
            == 1
        )
        con.execute("delete from historial where id = 3")  # la base borra en cadena, como antes
        assert (
            con.execute("select count(*) from conceptos_glosa where glosa_id = 3").fetchone()[0]
            == 0
        )
        assert (
            con.execute("select count(*) from dictamen_versiones where glosa_id = 3").fetchone()[0]
            == 0
        )
        with pytest.raises(sqlite3.IntegrityError):  # y no deja colgar de una glosa que no existe
            con.execute("insert into conceptos_glosa (glosa_id) values (99999)")
        con.close()

    def test_el_motor_sigue_trabajando_sobre_la_base_convertida(self, vieja):
        s.aplicar(vieja, _silencio)
        motor = create_engine(f"sqlite:///{vieja}")
        with sessionmaker(bind=motor)() as db:
            assert db.query(GlosaRecord).count() == CUANTAS
            nueva = GlosaRecord(eps="ENTIDAD FICTICIA", factura="HUS-NUEVA")
            db.add(nueva)
            db.commit()
            assert nueva.id == CUANTAS + 1
            # Restaurar con su mismo número (lo que hace la papelera) sigue valiendo.
            db.delete(db.get(GlosaRecord, 7))
            db.commit()
            db.add(GlosaRecord(id=7, eps="ENTIDAD FICTICIA", factura="HUS-VUELVE"))
            db.commit()
            assert db.get(GlosaRecord, 7).factura == "HUS-VUELVE"
            otra = GlosaRecord(eps="ENTIDAD FICTICIA", factura="HUS-OTRA")
            db.add(otra)
            db.commit()
            assert otra.id == CUANTAS + 2
        motor.dispose()

    def test_un_disparador_de_la_tabla_se_conserva(self, vieja):
        con = sqlite3.connect(vieja)
        con.execute("create table bitacora_x (n integer)")
        con.execute(
            "create trigger tr_x after insert on historial begin insert into bitacora_x values (new.id); end"
        )
        con.commit()
        con.close()
        assert s.aplicar(vieja, _silencio).hecho
        con = sqlite3.connect(vieja)
        con.execute("insert into historial (eps) values ('ENTIDAD NUEVA')")
        assert con.execute("select n from bitacora_x").fetchall() == [(CUANTAS + 1,)]
        con.close()

    def test_una_base_sin_glosas(self, tmp_path):
        ruta = tmp_path / "vacia.db"
        con = sqlite3.connect(ruta)
        for sentencia in _definicion_de_antes():
            con.execute(sentencia)
        con.commit()
        con.close()
        r = s.aplicar(ruta, _silencio)
        assert r.hecho and r.glosas == 0 and r.siguiente == 1


# ─── Cuando se niega ───────────────────────────────────────────────────────


class TestSeNiega:
    @pytest.mark.parametrize(
        "sentencia, dice",
        [
            (
                "create view v_x as select id, eps from historial",
                "La vista «v_x» nombra a la tabla",
            ),
            (
                "create trigger tr_y after insert on conceptos_glosa begin "
                "update historial set estado = estado where id = new.glosa_id; end",
                "El disparador «tr_y» nombra a la tabla",
            ),
            ("create table historial__sin_reusar (id integer)", "de un intento anterior"),
        ],
    )
    def test_con_algo_que_no_sabe_copiar(self, vieja, sentencia, dice):
        con = sqlite3.connect(vieja)
        con.execute(sentencia)
        con.commit()
        con.close()
        antes = _huella_del_archivo(vieja)
        assert any(dice in motivo for motivo in s.mirar(vieja).impedimentos)
        with pytest.raises(s.NoSePuede, match="No se convierte"):
            s.aplicar(vieja, _silencio)
        with pytest.raises(s.NoSePuede, match="No se convierte"):
            s.ensayar(vieja, _silencio)
        assert _huella_del_archivo(vieja) == antes
        assert sorted(p.name for p in vieja.parent.iterdir()) == ["motor.db"]

    @pytest.mark.parametrize(
        "columna, dice",
        [
            ("codigo VARCHAR UNIQUE", "UNIQUE"),
            ("valor FLOAT CHECK (valor >= 0)", "CHECK"),
            ("otra INTEGER REFERENCES otra_tabla (id)", "llave hacia otra tabla"),
            ("nombre VARCHAR COLLATE NOCASE", "COLLATE"),
        ],
    )
    def test_con_una_tabla_hecha_de_otra_manera(self, tmp_path, columna, dice):
        ruta = tmp_path / "rara.db"
        con = sqlite3.connect(ruta)
        con.execute("create table otra_tabla (id integer primary key)")
        con.execute(
            f"create table historial (id INTEGER NOT NULL, eps VARCHAR, {columna}, PRIMARY KEY (id))"
        )
        con.commit()
        con.close()
        assert any(dice in motivo for motivo in s.mirar(ruta).impedimentos)
        with pytest.raises(s.NoSePuede):
            s.aplicar(ruta, _silencio)

    def test_con_una_llave_que_no_es_un_numero(self, tmp_path):
        ruta = tmp_path / "rara.db"
        con = sqlite3.connect(ruta)
        con.execute("create table historial (id VARCHAR NOT NULL, eps VARCHAR, PRIMARY KEY (id))")
        con.commit()
        con.close()
        assert any("llave de la tabla" in motivo for motivo in s.mirar(ruta).impedimentos)

    def test_sin_la_tabla(self, tmp_path):
        ruta = tmp_path / "otra.db"
        con = sqlite3.connect(ruta)
        con.execute("create table x (id integer)")
        con.commit()
        con.close()
        assert s.mirar(ruta).impedimentos == ["La base no tiene la tabla «historial»."]


# ─── Si algo falla a la mitad ──────────────────────────────────────────────


class TestSiAlgoFalla:
    def test_la_base_queda_como_estaba(self, vieja, monkeypatch):
        """Un índice que no se puede volver a crear: todo se deshace."""
        antes = _todo(vieja)
        de_verdad = s._indices

        def _uno_malo(con, tabla=s.TABLA):
            indices = dict(de_verdad(con, tabla))
            if "ix_historial_eps" in indices:
                indices["ix_historial_eps"] = (
                    "CREATE INDEX ix_historial_eps ON historial (no_existe)"
                )
            return indices

        monkeypatch.setattr(s, "_indices", _uno_malo)
        con = s._abrir(vieja)
        with pytest.raises(sqlite3.OperationalError):
            s.convertir(con, _silencio)
        assert con.execute("PRAGMA foreign_keys").fetchone()[0] == 1  # quedan encendidas
        con.close()
        monkeypatch.undo()
        assert _todo(vieja) == antes
        e = s.mirar(vieja)
        assert not e.ya_no_reusa and e.impedimentos == []

    def test_si_la_copia_no_queda_igual_no_cambia_nada(self, vieja, monkeypatch):
        antes = _todo(vieja)
        de_verdad = s._huella
        veces = {"n": 0}

        def _distinta(con, tabla, columnas):
            veces["n"] += 1
            cuantos, huella = de_verdad(con, tabla, columnas)
            return (cuantos, "otra") if veces["n"] == 2 else (cuantos, huella)

        monkeypatch.setattr(s, "_huella", _distinta)
        con = s._abrir(vieja)
        with pytest.raises(s.NoSePuede, match="La copia no quedó igual"):
            s.convertir(con, _silencio)
        con.close()
        monkeypatch.undo()
        assert _todo(vieja) == antes

    def test_la_huella_nota_un_solo_dato_distinto(self, vieja):
        con = s._abrir(vieja)
        columnas = [c["name"] for c in s._columnas(con)]
        antes = s._huella(con, s.TABLA, columnas)
        con.execute("update historial set valor_objetado = valor_objetado + 0.01 where id = 17")
        assert s._huella(con, s.TABLA, columnas) != antes
        assert s._huella(con, s.TABLA, columnas)[0] == antes[0]
        con.close()

    def test_si_la_base_esta_ocupada_lo_dice(self, vieja):
        otro = sqlite3.connect(vieja)
        otro.isolation_level = None
        otro.execute("BEGIN IMMEDIATE")  # el motor escribiendo
        try:
            con = s._abrir(vieja, espera=0.2)
            with pytest.raises(s.NoSePuede, match="La base está ocupada"):
                s.convertir(con, _silencio)
            assert con.execute("PRAGMA foreign_keys").fetchone()[0] == 1
            con.close()
        finally:
            otro.execute("ROLLBACK")
            otro.close()
        assert not s.mirar(vieja).ya_no_reusa


# ─── La herramienta ────────────────────────────────────────────────────────


class TestLaHerramienta:
    @pytest.fixture
    def herramienta(self):
        from tools import glosas_sin_reusar_numeros

        return glosas_sin_reusar_numeros

    def test_se_explica_sola(self, herramienta):
        texto = herramienta.__doc__
        for parte in (
            "QUÉ ARREGLA",
            "USO",
            "--ensayo",
            "--aplicar",
            "Permisos",
            "copia de seguridad",
        ):
            assert parte in texto, parte
        assert "C:\\motor-glosas\\repo" in texto

    def test_sin_opciones_solo_lee(self, herramienta, vieja, capsys):
        antes = _huella_del_archivo(vieja)
        assert herramienta.main(["--base", str(vieja)]) == 0
        salida = capsys.readouterr().out
        assert "HOY SÍ SE REUSAN" in salida and "Primero --ensayo" in salida
        assert _huella_del_archivo(vieja) == antes

    def test_no_muestra_datos_de_las_glosas(self, herramienta, vieja, capsys):
        herramienta.main(["--base", str(vieja), "--ensayo"])
        salida = capsys.readouterr().out
        assert "FICTICI" not in salida and "HUS00099" not in salida

    def test_el_ensayo(self, herramienta, vieja, capsys):
        antes = _huella_del_archivo(vieja)
        assert herramienta.main(["--base", str(vieja), "--ensayo"]) == 0
        salida = capsys.readouterr().out
        assert "EL ENSAYO SALIÓ BIEN" in salida and "sigue como estaba" in salida
        assert _huella_del_archivo(vieja) == antes

    def test_de_verdad_y_despues_dice_que_ya_esta(self, herramienta, vieja, capsys, monkeypatch):
        monkeypatch.setattr("builtins.input", lambda _texto="": "CONVERTIR")
        assert herramienta.main(["--base", str(vieja), "--aplicar"]) == 0
        salida = capsys.readouterr().out
        assert "LISTO en" in salida and "Copia de seguridad:" in salida
        assert herramienta.main(["--base", str(vieja), "--aplicar"]) == 0
        assert "YA ESTÁ" in capsys.readouterr().out

    def test_las_dos_a_la_vez_no(self, herramienta, vieja, capsys):
        assert herramienta.main(["--base", str(vieja), "--ensayo", "--aplicar"]) == 2

    def test_si_no_se_puede_lo_dice_y_no_toca(self, herramienta, vieja, capsys):
        con = sqlite3.connect(vieja)
        con.execute("create view v_x as select id from historial")
        con.commit()
        con.close()
        antes = _huella_del_archivo(vieja)
        assert herramienta.main(["--base", str(vieja), "--aplicar"]) == 1
        salida = capsys.readouterr().out
        assert "NO SE PUEDE CONVERTIR" in salida and "La vista «v_x»" in salida
        assert _huella_del_archivo(vieja) == antes

    def test_una_carpeta_que_no_existe(self, herramienta, vieja, tmp_path, capsys):
        assert (
            herramienta.main(["--base", str(vieja), "--ensayo", "--carpeta", str(tmp_path / "no")])
            == 2
        )

    def test_una_base_que_no_esta(self, herramienta, tmp_path, capsys):
        assert herramienta.main(["--base", str(tmp_path / "no.db")]) == 1
        assert "NO SE HIZO" in capsys.readouterr().out


# ─── Con el motor abierto, que es como vive el PC (12-11-2026, tarde) ──────
#
# La primera versión se probó solo con el motor apagado. Ya fusionada, se probó
# con otro programa escribiendo en la base y el ensayo no terminó: 60 segundos
# dando vueltas en el 27 %, sin decir nada. Y el paso 3 pedía «motor cerrado»,
# cuando en el PC al motor lo revive su vigilante.

TOPE = 30  # segundos: lo que se le da a algo para terminar antes de darlo por colgado


class _Escritor:
    """Otro programa guardando en la base sin parar, como el motor trabajando."""

    def __init__(self, ruta: Path):
        self.ruta = ruta
        self.bien = 0
        self.mal: list[str] = []
        self._parar = threading.Event()
        self._hilo = threading.Thread(target=self._escribir, daemon=True)

    def _escribir(self) -> None:
        con = sqlite3.connect(self.ruta, timeout=30)  # lo que espera el motor para guardar
        con.execute("create table if not exists _latido (n integer primary key, x integer)")
        con.commit()
        while not self._parar.is_set():
            try:
                con.execute("insert into _latido (x) values (1)")
                con.commit()
                self.bien += 1
            except sqlite3.Error as e:
                self.mal.append(str(e))
                con.rollback()
            time.sleep(0.001)
        con.close()

    def __enter__(self) -> "_Escritor":
        self._hilo.start()
        limite = time.time() + 10
        while not self.bien and time.time() < limite:
            time.sleep(0.01)
        assert self.bien, "el escritor de la prueba no alcanzó a escribir"
        return self

    def __exit__(self, *_a) -> None:
        self._parar.set()
        self._hilo.join(timeout=TOPE)


def _con_tope(funcion, *args, **kwargs):
    """Corre algo aparte y, si no termina a tiempo, lo da por colgado."""
    salio: dict = {}

    def _correr() -> None:
        try:
            salio["bien"] = funcion(*args, **kwargs)
        except BaseException as e:  # noqa: BLE001 — se vuelve a lanzar abajo
            salio["mal"] = e

    hilo = threading.Thread(target=_correr, daemon=True)
    hilo.start()
    hilo.join(timeout=TOPE)
    assert not hilo.is_alive(), f"no terminó en {TOPE} s: se quedó dando vueltas"
    if "mal" in salio:
        raise salio["mal"]
    return salio["bien"]


def _las_glosas(ruta: Path) -> list:
    con = sqlite3.connect(ruta)
    try:
        return con.execute("select * from historial order by id").fetchall()
    finally:
        con.close()


def _hasta_que(condicion, tope: float = 10.0) -> bool:
    """Espera a que algo pase, sin apostar a que pase en un tiempo fijo."""
    limite = time.time() + tope
    while time.time() < limite:
        if condicion():
            return True
        time.sleep(0.01)
    return bool(condicion())


def _que_la_copia_lea_con(monkeypatch, clase) -> None:
    """Hace que la copia lea la base con una conexión de la clase dada."""
    abrir = s._abrir

    def _abrir(ruta, **k):
        if not k.get("solo_leer"):
            return abrir(ruta, **k)
        con = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True, factory=clase)
        con.isolation_level = None
        con.row_factory = sqlite3.Row
        return con

    monkeypatch.setattr(s, "_abrir", _abrir)


@pytest.fixture
def viva(vieja) -> Path:
    """La base como la tiene el motor: con su diario (WAL) y de varios pasos de copia."""
    con = sqlite3.connect(vieja)
    assert con.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    con.execute("create table _relleno (n integer primary key, x blob)")
    for _ in range(6):  # 24 MB: más de las 5.000 páginas de un paso de la copia vieja
        con.execute("insert into _relleno (x) values (zeroblob(4194304))")
    con.commit()
    con.close()
    return vieja


class TestConElMotorEscribiendo:
    def test_la_copia_no_vuelve_a_empezar_cuando_otro_guarda(self, viva, tmp_path, monkeypatch):
        """Entre un paso de la copia y el siguiente, el motor guarda algo. Siempre.

        Por pasos, SQLite volvía a empezar la copia cada vez, y no terminaba
        nunca. Aquí no se deja al azar: se guarda algo después de CADA paso.
        """
        de_verdad = sqlite3.Connection.backup
        pasos: list[int] = []
        el_motor = sqlite3.connect(viva, timeout=30)
        el_motor.execute("create table _latido (n integer primary key, x integer)")
        el_motor.commit()

        class ConElMotorGuardando(sqlite3.Connection):
            def backup(self, destino, *, pages=-1, progress=None, **k):
                def _despues_de_cada_paso(estado, faltan, total):
                    pasos.append(faltan)
                    if len(pasos) > 40:
                        raise RuntimeError("la copia volvió a empezar 40 veces: no termina")
                    el_motor.execute("insert into _latido (x) values (1)")
                    el_motor.commit()
                    if progress:
                        progress(estado, faltan, total)

                return de_verdad(self, destino, pages=pages, progress=_despues_de_cada_paso, **k)

        _que_la_copia_lea_con(monkeypatch, ConElMotorGuardando)
        destino = tmp_path / "copia.db"
        s._copiar(viva, destino, _silencio)
        el_motor.close()
        assert pasos == [0]  # un solo paso, y al terminarlo no quedó nada por copiar
        con = sqlite3.connect(destino)
        assert con.execute("select count(*) from historial").fetchone()[0] == CUANTAS
        assert con.execute("pragma integrity_check").fetchone()[0] == "ok"
        con.close()

    def test_la_copia_termina_aunque_otro_escriba_sin_parar(self, viva, tmp_path):
        destino = tmp_path / "copia.db"
        with _Escritor(viva) as otro:
            _con_tope(s._copiar, viva, destino, _silencio)
        assert otro.mal == []
        con = sqlite3.connect(destino)
        assert con.execute("select count(*) from historial").fetchone()[0] == CUANTAS
        assert con.execute("pragma integrity_check").fetchone()[0] == "ok"
        con.close()

    def test_mientras_se_copia_el_otro_sigue_guardando(self, viva, tmp_path):
        with _Escritor(viva) as otro:
            antes = otro.bien
            _con_tope(s._copiar, viva, tmp_path / "copia.db", _silencio)
            assert _hasta_que(lambda: otro.bien > antes)
        assert otro.mal == []

    def test_el_ensayo_sale_bien(self, viva):
        with _Escritor(viva) as otro:
            r = _con_tope(s.ensayar, viva, _silencio)
        assert r.hecho and r.glosas == CUANTAS
        assert otro.mal == []
        assert not s.mirar(viva).ya_no_reusa  # la de verdad no se tocó
        assert not list(viva.parent.glob("*ensayo*"))

    def test_de_verdad_tambien_y_al_otro_no_le_falla_nada(self, viva):
        antes = _las_glosas(viva)
        with _Escritor(viva) as otro:
            r = _con_tope(s.aplicar, viva, _silencio)
            escritas = otro.bien
            assert _hasta_que(lambda: otro.bien > escritas)  # y después sigue guardando
        assert r.hecho and otro.mal == []
        assert _las_glosas(viva) == antes
        assert s.mirar(viva).ya_no_reusa
        ultima, nueva = _borra_la_ultima_y_entra_otra(viva)
        assert nueva == ultima + 1

    def test_una_conexion_abierta_de_antes_sigue_sirviendo(self, viva):
        """Las del motor ya están abiertas cuando la tabla se rehace."""
        del_motor = sqlite3.connect(viva, timeout=30)
        assert del_motor.execute("select count(*) from historial").fetchone()[0] == CUANTAS
        s.aplicar(viva, _silencio)
        assert del_motor.execute("select count(*) from historial").fetchone()[0] == CUANTAS
        ultima = del_motor.execute("select max(id) from historial").fetchone()[0]
        del_motor.execute("delete from historial where id = ?", (ultima,))
        del_motor.execute("insert into historial (eps) values ('ENTIDAD NUEVA')")
        del_motor.commit()
        assert del_motor.execute("select max(id) from historial").fetchone()[0] == ultima + 1
        del_motor.close()

    def test_una_sesion_del_motor_abierta_de_antes_tambien(self, viva):
        motor = create_engine(f"sqlite:///{viva}")
        with sessionmaker(bind=motor)() as db:
            assert db.query(GlosaRecord).count() == CUANTAS
            assert db.get(GlosaRecord, 7).factura == "HUS0009900007"
            db.commit()
            s.aplicar(viva, _silencio)
            db.expire_all()
            assert db.query(GlosaRecord).count() == CUANTAS
            assert db.get(GlosaRecord, 7).factura == "HUS0009900007"
            db.delete(db.get(GlosaRecord, CUANTAS))
            db.commit()
            nueva = GlosaRecord(eps="ENTIDAD FICTICIA", factura="HUS-NUEVA")
            db.add(nueva)
            db.commit()
            assert nueva.id == CUANTAS + 1
        motor.dispose()

    def test_la_copia_dice_que_sigue_viva(self, viva, tmp_path, monkeypatch):
        """De un solo paso no hay porcentaje: avisa cada tanto cuánto lleva."""
        monkeypatch.setattr(s, "CADA_CUANTO_AVISA", 0.01)
        de_verdad = sqlite3.Connection.backup
        dicho: list[str] = []

        class Lenta(sqlite3.Connection):
            def backup(self, *a, **k):
                time.sleep(0.2)  # una base grande en un disco lento
                return de_verdad(self, *a, **k)

        _que_la_copia_lea_con(monkeypatch, Lenta)
        s._copiar(viva, tmp_path / "copia.db", dicho.append)
        assert any("sigue copiando… van" in d and "MB" in d for d in dicho)
        # Y lo último que dice es que terminó: el aviso de «sigue» ya se calló.
        assert dicho[-1].strip() == "copiando… 100 %"


class _ConTrampa(sqlite3.Connection):
    """Una conexión que deja hacer algo justo antes de tomar la base."""

    trampa = None
    enferma = False

    def execute(self, sql, *args):
        if sql == "BEGIN IMMEDIATE" and self.trampa:
            trampa, self.trampa = self.trampa, None
            trampa()
        if sql == "PRAGMA integrity_check" and self.enferma:
            return super().execute("select 'row 3 missing from index ix_historial_eps'")
        return super().execute(sql, *args)


def _abrir_con_trampa(ruta: Path, trampa=None, enferma: bool = False) -> _ConTrampa:
    con = sqlite3.connect(ruta, factory=_ConTrampa)
    con.isolation_level = None
    con.row_factory = sqlite3.Row
    con.trampa, con.enferma = trampa, enferma
    return con


class TestLoQueSeSabeDeLaTablaSeLeeConLaBaseTomada:
    """Entre mirar la tabla y tomar la base, el motor pudo cambiar algo."""

    def test_una_columna_que_llega_justo_antes_no_se_pierde(self, vieja):
        def _el_motor_arranca_con_version_nueva() -> None:
            otro = sqlite3.connect(vieja)
            otro.execute("ALTER TABLE historial ADD COLUMN llego_tarde VARCHAR(20) DEFAULT 'x'")
            otro.execute("update historial set llego_tarde = 'dato' where id = 5")
            otro.commit()
            otro.close()

        con = _abrir_con_trampa(vieja, _el_motor_arranca_con_version_nueva)
        assert s.convertir(con, _silencio).hecho
        con.close()
        con = sqlite3.connect(vieja)
        assert con.execute("select llego_tarde from historial where id = 5").fetchone()[0] == "dato"
        assert (
            con.execute("select count(*) from historial where llego_tarde = 'x'").fetchone()[0]
            == CUANTAS - 1
        )
        con.close()

    def test_una_glosa_borrada_justo_antes_tampoco_presta_su_numero(self, vieja):
        def _alguien_elimina_la_ultima() -> None:
            otro = sqlite3.connect(vieja)
            otro.execute("delete from historial where id = ?", (CUANTAS,))
            otro.execute(
                "insert into glosas_eliminadas (glosa_id_original, snapshot_json) values (?, '{}')",
                (CUANTAS,),
            )
            otro.commit()
            otro.close()

        con = _abrir_con_trampa(vieja, _alguien_elimina_la_ultima)
        r = s.convertir(con, _silencio)
        con.close()
        assert r.numero_mas_alto == CUANTAS - 1 and r.siguiente == CUANTAS + 1
        con = sqlite3.connect(vieja)
        con.execute("insert into historial (eps) values ('ENTIDAD NUEVA')")
        con.commit()
        assert con.execute("select max(id) from historial").fetchone()[0] == CUANTAS + 1
        con.close()

    def test_si_otra_corrida_la_convirtio_justo_antes_no_hace_nada(self, vieja):
        def _otra_corrida() -> None:
            otra = s._abrir(vieja)
            s.convertir(otra, _silencio)
            otra.close()

        con = _abrir_con_trampa(vieja, _otra_corrida)
        with pytest.raises(s.NoSePuede, match="otra corrida"):
            s.convertir(con, _silencio)
        con.close()
        assert s.mirar(vieja).ya_no_reusa
        assert len(_las_glosas(vieja)) == CUANTAS


class TestLaBaseOcupadaPocoTiempo:
    """Con la base tomada el motor no puede guardar: adentro va solo lo necesario."""

    def test_la_base_entera_se_revisa_antes_de_tomarla(self, vieja):
        dicho: list[str] = []
        con = _abrir_con_trampa(vieja, lambda: dicho.append("SE TOMA LA BASE"))
        s.convertir(con, dicho.append)
        con.close()
        se_toma = dicho.index("SE TOMA LA BASE")
        assert any("Revisando la base entera" in d for d in dicho[:se_toma])
        assert not any("Revisando la base entera" in d for d in dicho[se_toma:])

    def test_si_la_base_no_esta_sana_no_se_convierte(self, vieja):
        antes = _todo(vieja)
        con = _abrir_con_trampa(vieja, enferma=True)
        with pytest.raises(s.NoSePuede, match="no está sana"):
            s.convertir(con, _silencio)
        con.close()
        assert _todo(vieja) == antes
        assert not s.mirar(vieja).ya_no_reusa

    def test_la_revision_de_la_base_entera_dice_que_sigue(self, vieja, monkeypatch):
        """Es una sola orden que en el PC tarda minutos: no puede ser una pantalla muda."""
        monkeypatch.setattr(s, "CADA_CUANTO_AVISA", 0.01)

        class Lenta(sqlite3.Connection):
            def execute(self, sql, *args):
                if sql == "PRAGMA integrity_check":
                    time.sleep(0.2)  # 870 MB en el disco del PC
                return super().execute(sql, *args)

        con = sqlite3.connect(vieja, factory=Lenta)
        con.isolation_level = None
        con.row_factory = sqlite3.Row
        dicho: list[str] = []
        s.convertir(con, dicho.append)
        con.close()
        assert any("sigue revisando… van" in d for d in dicho)

    def test_dice_cuanto_la_tuvo_ocupada(self, vieja):
        r = s.aplicar(vieja, _silencio)
        assert 0 <= r.segundos_ocupada <= r.segundos

    def test_el_ensayo_tambien_lo_mide(self, vieja):
        r = s.ensayar(vieja, _silencio)
        assert 0 <= r.segundos_ocupada <= r.segundos


class TestNoDejaCopiasTiradas:
    def test_un_ensayo_que_se_corto_no_estorba_al_siguiente(self, vieja):
        copia = vieja.parent / "motor.ensayo-no-reusar-numeros.db"
        copia.write_bytes(b"lo que dejo una corrida cortada")
        Path(str(copia) + "-journal").write_bytes(b"su diario")
        Path(str(copia) + "-wal").write_bytes(b"")
        assert s.ensayar(vieja, _silencio).hecho
        assert sorted(p.name for p in vieja.parent.iterdir()) == ["motor.db"]

    def test_si_la_base_esta_ocupada_no_queda_la_copia_de_seguridad(self, vieja):
        otro = sqlite3.connect(vieja)
        otro.isolation_level = None
        otro.execute("BEGIN IMMEDIATE")  # el motor guardando
        try:
            with pytest.raises(s.NoSePuede, match="La base está ocupada"):
                s.aplicar(vieja, _silencio, espera=0.2)
        finally:
            otro.execute("ROLLBACK")
            otro.close()
        assert sorted(p.name for p in vieja.parent.iterdir()) == ["motor.db"]
        assert not s.mirar(vieja).ya_no_reusa

    def test_si_entra_alguien_mientras_se_copia_no_convierte(self, vieja):
        visto: list[bool] = []

        def _entro_alguien() -> None:
            visto.append(any("antes-de-no-reusar" in p.name for p in vieja.parent.iterdir()))
            raise s.NoSePuede("Hay gente trabajando en el motor.")

        antes = _todo(vieja)
        with pytest.raises(s.NoSePuede, match="Hay gente trabajando"):
            s.aplicar(vieja, _silencio, antes_de_convertir=_entro_alguien)
        assert visto == [True]  # se pregunta con la copia ya hecha
        assert _todo(vieja) == antes
        assert sorted(p.name for p in vieja.parent.iterdir()) == ["motor.db"]

    def test_si_se_convirtio_la_copia_se_queda_aunque_algo_falle_despues(self, vieja, monkeypatch):
        de_verdad = s.convertir

        def _convierte_y_despues_falla(con, avisar=print):
            de_verdad(con, avisar)
            raise RuntimeError("se cayó la ventana al final")

        monkeypatch.setattr(s, "convertir", _convierte_y_despues_falla)
        with pytest.raises(RuntimeError):
            s.aplicar(vieja, _silencio)
        monkeypatch.undo()
        assert s.mirar(vieja).ya_no_reusa
        assert len(list(vieja.parent.glob("*antes-de-no-reusar-numeros-*"))) == 1


def _con_escritos_largos(ruta: Path) -> None:
    """Le pone 4 MB de texto a las glosas, para que rehacer la tabla se note en el disco."""
    con = sqlite3.connect(ruta)
    con.execute("update historial set dictamen = ?", ("x" * 100_000,))
    con.commit()
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    con.close()


class TestLoQueOcupaEnElDisco:
    """El disco del PC anda justo: lo que la conversión ocupa se dice, y no deja de más."""

    def test_el_diario_de_la_base_queda_en_cero(self, viva):
        """Con el motor abierto el diario no se borra solo: hay que dejarlo en cero."""
        _con_escritos_largos(viva)
        del_motor = sqlite3.connect(viva, timeout=30)  # abierta, como las del motor
        assert del_motor.execute("select count(*) from historial").fetchall() == [(CUANTAS,)]
        s.aplicar(viva, _silencio)
        assert Path(str(viva) + "-wal").stat().st_size == 0
        assert del_motor.execute("select count(*) from historial").fetchall() == [(CUANTAS,)]
        del_motor.close()

    def test_dice_cuanto_crecio_la_base(self, viva):
        _con_escritos_largos(viva)
        pesaba = viva.stat().st_size
        r = s.aplicar(viva, _silencio)
        assert 3.0 <= r.crece_mb <= 8.0
        assert abs((viva.stat().st_size - pesaba) / s.MB - r.crece_mb) < 0.2

    def test_el_ensayo_lo_mide_sin_que_la_de_verdad_crezca(self, viva):
        _con_escritos_largos(viva)
        pesaba = viva.stat().st_size
        r = s.ensayar(viva, _silencio)
        assert 3.0 <= r.crece_mb <= 8.0
        assert viva.stat().st_size == pesaba

    def test_si_alguien_esta_leyendo_el_diario_no_se_puede_vaciar_y_se_dice(self, viva):
        _con_escritos_largos(viva)
        lector = sqlite3.connect(viva, timeout=30)
        lector.isolation_level = None
        lector.execute("BEGIN")  # un informe largo del motor, a la mitad
        assert lector.execute("select count(*) from historial").fetchall() == [(CUANTAS,)]
        r = s.aplicar(viva, _silencio, espera=0.2)
        assert r.hecho and r.diario_mb >= 3.0
        assert abs(Path(str(viva) + "-wal").stat().st_size / s.MB - r.diario_mb) < 0.2
        # El que estaba leyendo sigue viendo lo suyo, y al terminar ve la tabla nueva.
        assert lector.execute("select count(*) from historial").fetchall() == [(CUANTAS,)]
        lector.execute("COMMIT")
        assert lector.execute("select count(*) from historial").fetchall() == [(CUANTAS,)]
        lector.close()
        assert s.mirar(viva).ya_no_reusa

    def test_si_se_pudo_vaciar_no_queda_nada_en_el_diario(self, viva):
        _con_escritos_largos(viva)
        assert s.aplicar(viva, _silencio).diario_mb == 0

    def test_si_ya_estaba_convertida_no_crece(self, viva):
        s.aplicar(viva, _silencio)
        r = s.aplicar(viva, _silencio)
        assert r.ya_estaba and r.crece_mb == 0


QUIETO = {"hay_gente_trabajando": False, "segundos_inactivo": 400, "analisis_en_curso": 0}
CON_GENTE = {"hay_gente_trabajando": True, "segundos_inactivo": 12, "analisis_en_curso": 0}
ANALIZANDO = {"hay_gente_trabajando": True, "segundos_inactivo": 300, "analisis_en_curso": 2}


def _no_debia(*_a, **_k):
    raise AssertionError("esto no se debía preguntar")


class TestElPasoTresPregunta:
    """--aplicar no convierte apenas se corre: mira si hay gente y pide una palabra."""

    @pytest.fixture
    def herramienta(self):
        from tools import glosas_sin_reusar_numeros

        return glosas_sin_reusar_numeros

    @pytest.fixture
    def de_verdad(self, vieja):
        return ["--base", str(vieja), "--puerto", "8080", "--aplicar"]

    def _escribe(self, monkeypatch, palabra: str) -> None:
        monkeypatch.setattr("builtins.input", lambda _texto="": palabra)

    def _como_estaba(self, vieja: Path, antes: str) -> None:
        assert _huella_del_archivo(vieja) == antes
        assert sorted(p.name for p in vieja.parent.iterdir()) == ["motor.db"]

    @pytest.mark.parametrize("palabra", ["", "si", "convertir", "CONVERTIR YA", "s"])
    def test_sin_la_palabra_exacta_no_hace_nada(
        self, herramienta, vieja, capsys, monkeypatch, palabra
    ):
        antes = _huella_del_archivo(vieja)
        self._escribe(monkeypatch, palabra)
        assert herramienta.main(["--base", str(vieja), "--aplicar"]) == 1
        assert "no se escribió la palabra" in capsys.readouterr().out
        self._como_estaba(vieja, antes)

    def test_con_la_palabra_convierte(self, herramienta, vieja, capsys, monkeypatch):
        self._escribe(monkeypatch, "  CONVERTIR ")
        assert herramienta.main(["--base", str(vieja), "--aplicar"]) == 0
        salida = capsys.readouterr().out
        assert "escriba CONVERTIR" in salida and "LISTO en" in salida
        assert "La base estuvo ocupada" in salida
        assert s.mirar(vieja).ya_no_reusa

    def test_pegar_los_tres_pasos_juntos_no_convierte(self, herramienta, vieja, monkeypatch):
        """Lo que lee como respuesta es el renglón que venga detrás, no la palabra."""
        antes = _huella_del_archivo(vieja)
        self._escribe(monkeypatch, ".\\venv\\Scripts\\python.exe tools\\otra_cosa.py")
        assert herramienta.main(["--base", str(vieja), "--aplicar"]) == 1
        self._como_estaba(vieja, antes)

    def test_si_nadie_puede_contestar_no_hace_nada(self, herramienta, vieja, monkeypatch):
        def _sin_teclado(_texto=""):
            raise EOFError

        antes = _huella_del_archivo(vieja)
        monkeypatch.setattr("builtins.input", _sin_teclado)
        assert herramienta.main(["--base", str(vieja), "--aplicar"]) == 1
        self._como_estaba(vieja, antes)

    @pytest.mark.parametrize(
        "ocupacion,dice",
        [(CON_GENTE, "alguien hizo algo hace 12 s"), (ANALIZANDO, "2 trabajo(s) corriendo")],
    )
    def test_con_gente_trabajando_no_hace_nada_y_ni_pregunta(
        self, herramienta, vieja, de_verdad, capsys, monkeypatch, ocupacion, dice
    ):
        antes = _huella_del_archivo(vieja)
        monkeypatch.setattr(herramienta, "_ocupacion_del_motor", lambda _p: ocupacion)
        monkeypatch.setattr("builtins.input", _no_debia)
        assert herramienta.main(de_verdad) == 1
        salida = capsys.readouterr().out
        assert "NO SE HIZO" in salida and dice in salida and "rato quieto" in salida
        self._como_estaba(vieja, antes)

    def test_con_el_motor_abierto_y_quieto_convierte(
        self, herramienta, vieja, de_verdad, capsys, monkeypatch
    ):
        monkeypatch.setattr(herramienta, "_ocupacion_del_motor", lambda _p: QUIETO)
        self._escribe(monkeypatch, "CONVERTIR")
        assert herramienta.main(de_verdad) == 0
        assert "abierto y quieto: lleva 400 s" in capsys.readouterr().out
        assert s.mirar(vieja).ya_no_reusa

    def test_con_el_motor_cerrado_tambien(self, herramienta, vieja, de_verdad, capsys, monkeypatch):
        monkeypatch.setattr(herramienta, "_ocupacion_del_motor", lambda _p: None)
        self._escribe(monkeypatch, "CONVERTIR")
        assert herramienta.main(de_verdad) == 0
        assert "no contesta en el puerto 8080: está cerrado" in capsys.readouterr().out
        assert s.mirar(vieja).ya_no_reusa

    def test_si_entra_alguien_mientras_copia_no_convierte(
        self, herramienta, vieja, de_verdad, capsys, monkeypatch
    ):
        antes = _huella_del_archivo(vieja)
        contesta = iter([QUIETO, CON_GENTE])
        monkeypatch.setattr(herramienta, "_ocupacion_del_motor", lambda _p: next(contesta))
        self._escribe(monkeypatch, "CONVERTIR")
        assert herramienta.main(de_verdad) == 1
        salida = capsys.readouterr().out
        assert "NO SE HIZO" in salida and "Entró mientras se hacía la copia" in salida
        self._como_estaba(vieja, antes)

    def test_la_base_del_motor_pregunta_en_el_puerto_de_produccion(
        self, herramienta, vieja, capsys, monkeypatch
    ):
        preguntado: list[int] = []

        def _contesta(puerto):
            preguntado.append(puerto)
            return CON_GENTE

        monkeypatch.setattr(s, "ruta_de_la_base", lambda _url: vieja)
        monkeypatch.setattr(herramienta, "_ocupacion_del_motor", _contesta)
        monkeypatch.setattr("builtins.input", _no_debia)
        assert herramienta.main(["--aplicar"]) == 1
        assert preguntado == [8080]

    def test_con_otra_base_no_hay_a_quien_preguntarle(
        self, herramienta, vieja, capsys, monkeypatch
    ):
        monkeypatch.setattr(herramienta, "_ocupacion_del_motor", _no_debia)
        self._escribe(monkeypatch, "CONVERTIR")
        assert herramienta.main(["--base", str(vieja), "--aplicar"]) == 0
        assert "Con --base no se le pregunta al motor" in capsys.readouterr().out

    def test_el_ensayo_no_pregunta_nada_y_dice_cuanto_tardaria(
        self, herramienta, vieja, capsys, monkeypatch
    ):
        monkeypatch.setattr(herramienta, "_ocupacion_del_motor", _no_debia)
        monkeypatch.setattr("builtins.input", _no_debia)
        assert herramienta.main(["--base", str(vieja), "--puerto", "8080", "--ensayo"]) == 0
        salida = capsys.readouterr().out
        assert "estaría ocupada unos" in salida and "espera (hasta 30 s)" in salida
        assert "crecería unos" in salida and "se vuelve a usar" in salida
        assert "en un rato quieto" in salida and "cierre el motor" not in salida

    def test_el_ensayo_avisa_si_la_tendria_ocupada_demasiado(
        self, herramienta, vieja, capsys, monkeypatch
    ):
        def _lento(ruta, avisar=print, carpeta=None):
            return s.Resultado(hecho=True, glosas=CUANTAS, segundos=60.0, segundos_ocupada=25.0)

        monkeypatch.setattr(s, "ensayar", _lento)
        assert herramienta.main(["--base", str(vieja), "--ensayo"]) == 0
        assert "Hágalo cuando no haya nadie" in capsys.readouterr().out

    def test_avisa_si_quedo_un_archivo_temporal_grande(
        self, herramienta, vieja, capsys, monkeypatch
    ):
        def _con_el_diario_lleno(ruta, avisar=print, carpeta=None, **_k):
            return s.Resultado(hecho=True, glosas=CUANTAS, crece_mb=420.0, diario_mb=300.0)

        monkeypatch.setattr(s, "aplicar", _con_el_diario_lleno)
        self._escribe(monkeypatch, "CONVERTIR")
        assert herramienta.main(["--base", str(vieja), "--aplicar"]) == 0
        salida = capsys.readouterr().out
        assert "creció 420 MB" in salida and "300 MB están en un archivo temporal" in salida
        assert "se reinicie" in salida

    def test_si_la_base_falla_en_el_ensayo_lo_dice_en_claro(
        self, herramienta, vieja, capsys, monkeypatch
    ):
        def _se_lleno(*_a, **_k):
            raise sqlite3.OperationalError("database or disk is full")

        monkeypatch.setattr(s, "ensayar", _se_lleno)
        assert herramienta.main(["--base", str(vieja), "--ensayo"]) == 1
        salida = capsys.readouterr().out
        assert "NO SE TERMINÓ" in salida and "Se llenó el disco" in salida
        assert "La base de verdad no se tocó" in salida

    def test_si_la_base_falla_de_verdad_manda_a_mirar_como_quedo(
        self, herramienta, vieja, capsys, monkeypatch
    ):
        def _falla(*_a, **_k):
            raise sqlite3.OperationalError("disk I/O error")

        monkeypatch.setattr(s, "aplicar", _falla)
        self._escribe(monkeypatch, "CONVERTIR")
        assert herramienta.main(["--base", str(vieja), "--aplicar"]) == 1
        salida = capsys.readouterr().out
        assert "NO SE TERMINÓ" in salida and "disk I/O error" in salida
        assert "Compruébelo corriendo el paso 1" in salida and "Se llenó el disco" not in salida

    def test_el_paso_uno_dice_que_version_es(self, herramienta, vieja, capsys):
        """En el PC se mira antes de correr el ensayo: la de antes no terminaba."""
        assert herramienta.main(["--base", str(vieja)]) == 0
        assert "(versión que se puede correr con el motor abierto)" in capsys.readouterr().out

    def test_que_cuenta_como_gente_trabajando(self, herramienta):
        assert herramienta._por_que_no_ahora(None) == ""
        assert herramienta._por_que_no_ahora(QUIETO) == ""
        assert "hace 12 s" in herramienta._por_que_no_ahora(CON_GENTE)
        assert "2 trabajo(s)" in herramienta._por_que_no_ahora(ANALIZANDO)

    def test_la_guia_trae_los_pasos_separados(self, herramienta):
        texto = herramienta.__doc__
        for parte in ("DE A UNO", "Paso 1", "Paso 2", "Paso 3", "CONVERTIR", "PowerShell"):
            assert parte in texto, parte
        assert "No hace falta cerrar el motor" in texto
        assert ".\\venv\\Scripts\\python.exe tools\\glosas_sin_reusar_numeros.py --aplicar" in texto
        # «::» es comentario del cmd; PowerShell lo toma como una orden y da error.
        assert not [r for r in texto.splitlines() if r.strip().startswith("::")]


class TestLaPreguntaAlMotor:
    """La misma que hace el autodespliegue: GET /sistema/ocupacion, sin sesión."""

    @pytest.fixture
    def herramienta(self):
        from tools import glosas_sin_reusar_numeros

        return glosas_sin_reusar_numeros

    @pytest.fixture
    def un_motor(self):
        pedido: list[str] = []
        contesta = {"cuerpo": json.dumps(CON_GENTE).encode()}

        class Motor(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802 — así lo pide http.server
                pedido.append(self.path)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(contesta["cuerpo"])

            def log_message(self, *_a):
                pass

        servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Motor)
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        yield servidor.server_address[1], pedido, contesta
        servidor.shutdown()
        servidor.server_close()

    def test_le_pregunta_al_motor_y_entiende_lo_que_contesta(self, herramienta, un_motor):
        puerto, pedido, _contesta = un_motor
        assert herramienta._ocupacion_del_motor(puerto) == CON_GENTE
        assert pedido == ["/sistema/ocupacion"]

    def test_no_sale_por_el_proxy_de_la_red(self, herramienta, un_motor, monkeypatch):
        """Con proxy la pregunta saldría del equipo, y un motor abierto parecería cerrado."""
        puerto, _pedido, _contesta = un_motor
        for variable in ("http_proxy", "HTTP_PROXY"):
            monkeypatch.setenv(variable, "http://127.0.0.1:9")  # un proxy que no existe
        for variable in ("no_proxy", "NO_PROXY"):
            monkeypatch.delenv(variable, raising=False)
        assert herramienta._ocupacion_del_motor(puerto) == CON_GENTE

    def test_si_contesta_otra_cosa_es_como_si_no_estuviera(self, herramienta, un_motor):
        puerto, _pedido, contesta = un_motor
        contesta["cuerpo"] = b"<html>otra pagina</html>"
        assert herramienta._ocupacion_del_motor(puerto) is None
        contesta["cuerpo"] = b"[1, 2]"
        assert herramienta._ocupacion_del_motor(puerto) is None

    def test_si_el_motor_esta_cerrado(self, herramienta, un_motor):
        puerto, _pedido, _contesta = un_motor
        libre = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), http.server.BaseHTTPRequestHandler
        )
        cerrado = libre.server_address[1]
        libre.server_close()
        assert herramienta._ocupacion_del_motor(cerrado) is None

    def test_la_ruta_del_motor_contesta_lo_que_la_herramienta_lee(self):
        """Si la ruta cambiara de nombres, la herramienta dejaría de ver a la gente."""
        from app.api.routers import sistema

        dato = sistema.ocupacion()
        for clave in ("hay_gente_trabajando", "segundos_inactivo", "analisis_en_curso"):
            assert clave in dato, clave
