"""Las glosas sin ningún ítem y por dónde entró cada una (F2 del plan único, PU-32.5).

Lo que se cuida:
  · son las mismas glosas que la línea base de F0 cuenta en el cuadre 2 («sin ningún
    ítem»): las del rango que cuentan, sin copias ocultas ni anuladas;
  · cada una va en el primer grupo cuya señal trae, y la fila trae las señales;
  · la base se abre en solo lectura: el archivo queda igual;
  · ningún nombre, cédula, factura ni correo sale en los archivos;
  · sin --guardar no se guarda nada.

Las facturas, los nombres y los valores son de juguete.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import glosas_sin_items as gsi  # noqa: E402
import linea_base_glosas as lbg  # noqa: E402

from app.database import Base  # noqa: E402
from app.models.db import ConceptoGlosaRecord, GlosaRecord  # noqa: E402

DESDE, HASTA = "2026-01-01", "2026-11-30"
PERSONALES = ("PACIENTE DE PRUEBA", "HUS0000990801", "gestor@hus.test", "1098765432")


def _glosa(**campos) -> GlosaRecord:
    datos = dict(
        eps="EPS DE PRUEBA",
        paciente="PACIENTE DE PRUEBA 1098765432",
        factura="HUS0000990801",
        auditor_email="gestor@hus.test",
        codigo_glosa="SO0101",
        valor_objetado=100000,
        estado="RADICADA",
        creado_en=datetime(2026, 3, 2, 15, tzinfo=timezone.utc),
        fecha_recepcion=datetime(2026, 3, 2),
    )
    datos.update(campos)
    return GlosaRecord(**datos)


@pytest.fixture
def base(tmp_path) -> tuple[str, dict[str, int]]:
    ruta = tmp_path / "motor_de_prueba.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    g = {
        "con_items": _glosa(),
        "devolucion": _glosa(es_devolucion="S", consecutivo_dgh="198001"),
        "con_dgh": _glosa(consecutivo_dgh="198002", etapa_recepcion="GLOSAS"),
        "de_la_hoja": _glosa(etapa_recepcion="RESPUESTA"),
        "del_tecnico": _glosa(tecnico_recepcion="TÉCNICO DE PRUEBA"),
        "texto_suelto": _glosa(
            texto_glosa_original="SO0101 falta la epicrisis", dictamen="<p>x</p>"
        ),
        "sin_senal": _glosa(eps="  "),
        # Fuera: las que no cuentan y las de otro rango.
        "oculta": _glosa(estado="DUPLICADA_OCULTA"),
        "anulada": _glosa(estado="ANULADA"),
        "otro_anio": _glosa(
            creado_en=datetime(2025, 6, 2, 15, tzinfo=timezone.utc),
            fecha_recepcion=datetime(2025, 6, 2),
        ),
    }
    s.add_all(g.values())
    s.flush()
    s.add(
        ConceptoGlosaRecord(
            glosa_id=g["con_items"].id, factura="HUS0000990801", codigo_glosa="SO0101"
        )
    )
    s.commit()
    ids = {k: v.id for k, v in g.items()}
    s.close()
    motor.dispose()
    return f"sqlite:///{ruta.as_posix()}", ids


def _leer(url: str) -> list[gsi.GlosaSinItems]:
    motor = lbg.abrir_en_lectura(url)
    try:
        with Session(motor) as db:
            return gsi.leer(db, date.fromisoformat(DESDE), date.fromisoformat(HASTA))
    finally:
        motor.dispose()


def test_cada_glosa_va_en_su_grupo(base):
    url, ids = base
    por_id = {g.glosa: g for g in _leer(url)}
    assert set(por_id) == {
        ids[k]
        for k in ("devolucion", "con_dgh", "de_la_hoja", "del_tecnico", "texto_suelto", "sin_senal")
    }
    assert por_id[ids["devolucion"]].grupo == gsi.DEVOLUCION
    assert por_id[ids["con_dgh"]].grupo == gsi.RECEPCION_DGH
    assert por_id[ids["de_la_hoja"]].grupo == gsi.RECEPCION_LIBRO
    assert por_id[ids["del_tecnico"]].grupo == gsi.RECEPCION_LIBRO
    assert por_id[ids["texto_suelto"]].grupo == gsi.TEXTO_SUELTO
    assert por_id[ids["sin_senal"]].grupo == gsi.SIN_SENAL
    # La fila trae las señales, una por una.
    dgh = por_id[ids["con_dgh"]]
    assert (dgh.con_consecutivo_dgh, dgh.hoja_de_recepcion) == (True, "GLOSAS")
    assert por_id[ids["texto_suelto"]].con_escrito is True
    assert por_id[ids["sin_senal"]].pagador == "SIN ENTIDAD"


def test_son_las_mismas_del_cuadre_2_de_la_linea_base(base):
    """Con la misma base y el mismo rango, la lista «sin ningún ítem» de F0."""
    url, _ = base
    motor = lbg.abrir_en_lectura(url)
    try:
        with Session(motor) as db:
            linea = lbg.contar(
                db,
                date.fromisoformat(DESDE),
                date.fromisoformat(HASTA),
                base="prueba",
                base_corta="prueba",
                corte=datetime(2026, 11, 30, 18, tzinfo=timezone.utc),
            )
    finally:
        motor.dispose()
    (cuadre_2,) = [c for c in linea.cuadres if c.nombre.startswith("Dentro de la base")]
    de_la_linea_base = {glosa for glosa, _ in cuadre_2.listas["sin ningún ítem"]}
    assert {g.glosa for g in _leer(url)} == de_la_linea_base


def test_guarda_sin_datos_personales_y_sin_tocar_la_base(base, tmp_path):
    url, _ = base
    ruta = Path(url.removeprefix("sqlite:///"))
    huella_antes = hashlib.sha256(ruta.read_bytes()).hexdigest()
    salida = tmp_path / "salida"
    codigo = gsi.main(
        ["--desde", DESDE, "--hasta", HASTA, "--guardar", "--salida", str(salida)], url=url
    )
    assert codigo == lbg.SALE_BIEN
    assert hashlib.sha256(ruta.read_bytes()).hexdigest() == huella_antes  # solo lectura
    (archivo_csv,) = salida.glob("*.csv")
    (archivo_json,) = salida.glob("*.json")
    texto_csv = archivo_csv.read_bytes().decode("utf-8-sig")
    texto_json = archivo_json.read_text(encoding="utf-8")
    for dato in PERSONALES:
        assert dato not in texto_csv and dato not in texto_json, dato
    filas = list(csv.DictReader(io.StringIO(texto_csv), delimiter=";"))
    assert len(filas) == 6
    assert {f["grupo"] for f in filas} == set(gsi.GRUPOS)
    info = json.loads(texto_json)
    assert info["total"] == 6
    assert info["en_la_linea_base"]["glosas"] == gsi.EN_LA_LINEA_BASE
    assert {g["grupo"]: g["glosas"] for g in info["por_grupo"]}[gsi.RECEPCION_LIBRO] == 2


def test_sin_guardar_no_deja_nada(base, tmp_path, capsys):
    url, _ = base
    salida = tmp_path / "no_se_crea"
    assert gsi.main(["--desde", DESDE, "--hasta", HASTA, "--salida", str(salida)], url=url) == 0
    assert not salida.exists()
    assert "No se guardó nada" in capsys.readouterr().out


def test_el_rango_al_reves_no_corre(base, capsys):
    url, _ = base
    assert gsi.main(["--desde", HASTA, "--hasta", DESDE], url=url) == lbg.SALE_SIN_BASE
    assert "va antes de --desde" in capsys.readouterr().out


def test_sin_base_lo_dice(tmp_path, capsys):
    url = f"sqlite:///{(tmp_path / 'no_existe.db').as_posix()}"
    assert gsi.main([], url=url) == lbg.SALE_SIN_BASE
    assert "No está la base del motor" in capsys.readouterr().out


def test_el_lanzador_dice_con_que_permisos_y_tiene_finales_de_windows():
    cmd = (RAIZ / "tools" / "GLOSAS_SIN_ITEMS.cmd").read_bytes()
    assert b"\r\n" in cmd and b"\n" not in cmd.replace(b"\r\n", b"")
    texto = cmd.decode("ascii")
    assert 'NO hace falta "ejecutar como administrador"' in texto
    assert "tools\\glosas_sin_items.py %*" in texto
