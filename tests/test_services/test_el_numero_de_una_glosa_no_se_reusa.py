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
import sqlite3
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

    def test_de_verdad_y_despues_dice_que_ya_esta(self, herramienta, vieja, capsys):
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
