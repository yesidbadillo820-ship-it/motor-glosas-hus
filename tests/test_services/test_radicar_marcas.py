"""Radicar facturas, paso 3: Radicar (04-11-2026, RF-10; lo propuso Claude, RF-12).

Yesid, 04-11-2026 (RF-10): «El radicador a mano por ahora, que el motor arme la
lista». El paso 2 deja una carpeta por factura LISTA; aquí el radicador ve
por dónde se radica, los paquetes armados, y marca lo que ya subió: la fecha y
el número de radicado. La marca no reemplaza al DGH ni a Y: (RF-07): sale
«según el radicador» hasta que el informe de Y: la vea radicada.

Carpetas inventadas en una temporal y una base de datos en memoria.
"""

from __future__ import annotations

import json
import zipfile
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import RadicacionFacturaMarcaRecord as Marca
from app.services import armar_paquete as ap
from app.services import radicar_facturas as rf
from app.services import radicar_marcas as rm

HOY = date(2026, 11, 4)


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    yield s
    s.close()


def _paquete(base: Path, entidad: str, dia: str, factura: str, **extra) -> Path:
    """Una carpeta armada por el paso 2, con su `_ARMADO.json`."""
    c = base / ap.sanitizar(entidad) / dia / factura
    c.mkdir(parents=True)
    (c / f"{factura}.pdf").write_text("%PDF", encoding="utf-8")
    m = {
        "factura": factura,
        "entidad": entidad,
        "valor": 100000.0,
        "f_factura": "2026-10-01",
        "carpeta": str(c),
        "estado": ap.ARMADA,
        "armado_en": f"{dia}T10:00:00",
        "zip_net22": f"{factura}.zip",
        "archivos": [{"nombre": f"{factura}.pdf", "origen": "ZIP de net22", "bytes": 4}],
        "faltantes": [],
        "notas": [],
    } | extra
    (c / ap.MANIFIESTO).write_text(json.dumps(m), encoding="utf-8")
    return c


@pytest.fixture
def base(tmp_path):
    b = tmp_path / "RADICACION"
    _paquete(b, "COOSALUD", "2026-11-03", "HUS571114")
    _paquete(b, "COOSALUD", "2026-11-04", "HUS571115", valor=250000.0)
    _paquete(
        b,
        "COOSALUD",
        "2026-11-04",
        "HUS571116",
        estado=ap.REVISAR,
        notas=["REVISAR: HUS571116.pdf viene en el ZIP de net22 y en Y: con distinto contenido"],
    )
    return b


def _informe(filas=(), radicadas=None) -> dict:
    c = {"generado_en": "2026-11-04T16:00:00", "filas": [{"factura": f} for f in filas]}
    if radicadas is not None:
        c["radicadas"] = radicadas
    return c


class TestLosPaquetesArmados:
    def test_uno_por_factura_de_esa_entidad(self, base):
        ps = {p["factura"]: p for p in rm.paquetes_armados("COOSALUD", base)}
        assert set(ps) == {"HUS571114", "HUS571115", "HUS571116"}
        assert ps["HUS571114"]["paquete"] == "2026-11-03\\HUS571114"
        assert ps["HUS571114"]["n_archivos"] == 1
        assert ps["HUS571116"]["estado_paquete"] == ap.REVISAR
        assert ps["HUS571116"]["revisar"] and ps["HUS571114"]["revisar"] == []
        assert "carpeta" not in ps["HUS571114"]

    def test_si_se_armo_dos_veces_vale_la_mas_nueva(self, base):
        _paquete(base, "COOSALUD", "2026-11-05", "HUS571114", valor=1.0)
        p = next(x for x in rm.paquetes_armados("COOSALUD", base) if x["factura"] == "HUS571114")
        assert p["armado"] == "2026-11-05" and p["valor"] == 1.0

    def test_no_lee_lo_que_quedo_a_medias_ni_otra_entidad_ni_el_piloto(self, base):
        """La carpeta `PILOTO` es la del piloto único de antes del 17-11-2026:
        se sigue sin mirar. Los pilotos de ahora van en la carpeta de cada
        entidad, marcados (`test_los_pilotos_de_todas_las_entidades.py`)."""
        (base / "COOSALUD" / "2026-11-04" / "HUS571117.armando").mkdir()
        (base / "COOSALUD" / "2026-11-04" / "HUS571118").mkdir()  # sin _ARMADO.json
        (base / "COOSALUD" / "notas").mkdir()  # no es una fecha
        _paquete(base, "NUEVA EPS", "2026-11-04", "HUS600000")
        _paquete(base / "PILOTO", "COOSALUD", "2026-11-04", "HUS9999999")
        assert {p["factura"] for p in rm.paquetes_armados("COOSALUD", base)} == {
            "HUS571114",
            "HUS571115",
            "HUS571116",
        }
        assert rm.paquetes_armados("PILOTO", base) == []

    def test_sin_carpeta_o_sin_entidad_no_hay_nada(self, tmp_path):
        assert rm.paquetes_armados("COOSALUD", tmp_path / "no-existe") == []
        assert rm.paquetes_armados("", tmp_path) == []

    def test_lee_lo_que_arma_el_paso_2(self, tmp_path, db):
        """De punta a punta: lo que deja `armar_paquete.armar` se ve aquí."""
        net22 = tmp_path / "net22"
        carpeta = net22 / "pdf" / "2026" / "10" / "01" / "HUS571114"
        carpeta.mkdir(parents=True)
        with zipfile.ZipFile(carpeta / "HUS571114.zip", "w") as z:
            z.writestr("HUS571114.pdf", "%PDF")
        contenido = {
            "generado_en": "2026-11-04T15:41:00",
            "filas": [
                {
                    "factura": "HUS571114",
                    "entidad": "COOSALUD",
                    "mes": "2026-11",
                    "estado": rf.LISTA,
                    "valor": 100.0,
                    "f_factura": "2026-10-01",
                    "archivos": [],
                }
            ],
        }
        destino = tmp_path / "RADICACION"
        ap.armar(
            "COOSALUD",
            "2026-11",
            hoy=HOY,
            destino=destino,
            raiz_net22=str(net22),
            contenido=contenido,
        )
        v = rm.vista(db, "COOSALUD", contenido=contenido, base=destino)
        assert [f["factura"] for f in v["filas"]] == ["HUS571114"]
        assert v["filas"][0]["situacion"] == rm.POR_RADICAR
        assert v["filas"][0]["informe"]["estado"] == rm.POR_RADICAR


class TestLaVista:
    def test_por_radicar_marcada_confirmada_y_solo_en_el_informe(self, base, db):
        rm.marcar(db, "COOSALUD", ["HUS571114", "HUS571115"], HOY, "RAD-1", quien="r@hus", hoy=HOY,
                  base=base)  # fmt: skip
        informe = _informe(
            filas=["HUS571114"],
            radicadas={
                "571115": {"por_que": "el DGH tiene la fecha de radicación", "f_radicacion": "2026-11-04"},
                "571116": {"por_que": "está en la carpeta de la entidad", "f_radicacion": None},
            },
        )  # fmt: skip
        v = rm.vista(db, "COOSALUD", contenido=informe, base=base)
        sit = {f["factura"]: f["situacion"] for f in v["filas"]}
        assert sit == {
            "HUS571114": rm.MARCADA,
            "HUS571115": rm.CONFIRMADA,
            "HUS571116": rm.SOLO_INFORME,
        }
        t = v["totales"]
        assert (t["paquetes"], t["por_radicar"], t["marcadas"], t["confirmadas"]) == (3, 0, 1, 1)
        assert t["solo_informe"] == 1 and v["informe_confirma"] is True
        f = next(x for x in v["filas"] if x["factura"] == "HUS571115")
        assert f["marca"]["radicado"] == "RAD-1" and f["marca"]["marcada_por"] == "r@hus"
        assert f["informe"]["por_que"].startswith("el DGH")

    def test_las_por_radicar_van_primero_con_su_valor(self, base, db):
        rm.marcar(db, "COOSALUD", ["HUS571114"], HOY, hoy=HOY, base=base)
        v = rm.vista(db, "COOSALUD", contenido=_informe(radicadas={}), base=base)
        assert [f["factura"] for f in v["filas"]] == ["HUS571115", "HUS571116", "HUS571114"]
        assert v["totales"]["por_radicar"] == 2
        assert v["totales"]["valor_por_radicar"] == 350000.0

    def test_un_informe_viejo_no_confirma_nada(self, base, db):
        """Un informe de antes de este paso no guardaba las radicadas."""
        v = rm.vista(db, "COOSALUD", contenido=_informe(filas=["HUS571114"]), base=base)
        assert v["informe_confirma"] is False
        assert {f["informe"]["estado"] for f in v["filas"]} == {rm.POR_RADICAR, "SIN DATO"}

    def test_sin_informe(self, base, db):
        v = rm.vista(db, "COOSALUD", contenido={}, base=base)
        assert v["hay_informe"] is False and v["totales"]["paquetes"] == 3
        assert {f["informe"]["estado"] for f in v["filas"]} == {"SIN INFORME"}

    def test_dice_por_donde_se_radica_sin_usuario_ni_clave(self, base, db):
        v = rm.vista(db, "COOSALUD", contenido={}, base=base)
        c = v["canal"]
        assert c["ficha"] and "COOSALUD" in c["ficha"]
        assert c["link"].startswith("https://")
        assert not ({"usuario", "contrasena", "clave", "credenciales"} & set(c))

    def test_sin_paquetes(self, tmp_path, db):
        v = rm.vista(db, "COOSALUD", contenido={}, base=tmp_path)
        assert v["filas"] == [] and v["totales"]["paquetes"] == 0


class TestMarcar:
    def test_marca_solo_las_que_tienen_paquete(self, base, db):
        r = rm.marcar(db, "COOSALUD", ["HUS571114", "HUS999"], HOY, "RAD-9", "subida al portal",
                      "r@hus", hoy=HOY, base=base)  # fmt: skip
        assert r["marcadas"] == ["HUS571114"]
        assert r["rechazadas"][0]["factura"] == "HUS999"
        assert "paso 2" in r["rechazadas"][0]["motivo"]
        m = db.query(Marca).one()
        assert (m.factura, m.clave, m.radicado, m.observacion) == (
            "HUS571114",
            "571114",
            "RAD-9",
            "subida al portal",
        )
        assert m.paquete == "COOSALUD\\2026-11-03\\HUS571114"
        assert m.fecha_radicacion == HOY and m.marcada_por == "r@hus"

    def test_con_ceros_es_la_misma_factura(self, base, db):
        r = rm.marcar(db, "COOSALUD", ["HUS0571114", "HUS571114"], HOY, hoy=HOY, base=base)
        assert r["marcadas"] == ["HUS571114"]
        assert db.query(Marca).count() == 1

    def test_lo_que_no_es_un_numero_de_factura_lo_dice(self, base, db):
        r = rm.marcar(db, "COOSALUD", ["HUS000", "factura"], HOY, hoy=HOY, base=base)
        assert r["marcadas"] == []
        assert [x["motivo"] for x in r["rechazadas"]] == ["no es un número de factura"] * 2

    def test_la_que_ya_tiene_marca_no_se_marca_otra_vez(self, base, db):
        rm.marcar(db, "COOSALUD", ["HUS571114"], HOY, quien="a@hus", hoy=HOY, base=base)
        r = rm.marcar(db, "COOSALUD", ["HUS571114"], HOY, quien="b@hus", hoy=HOY, base=base)
        assert r["marcadas"] == []
        assert "04/11/2026" in r["ya_estaban"][0]["motivo"]
        assert "a@hus" in r["ya_estaban"][0]["motivo"]

    def test_la_fecha_no_puede_ser_de_mañana_ni_de_antes_de_la_factura(self, base, db):
        with pytest.raises(rm.MarcaInvalida, match="después de hoy"):
            rm.marcar(db, "COOSALUD", ["HUS571114"], date(2026, 11, 5), hoy=HOY, base=base)
        r = rm.marcar(db, "COOSALUD", ["HUS571114"], date(2026, 9, 30), hoy=HOY, base=base)
        assert r["marcadas"] == [] and "antes de la factura" in r["rechazadas"][0]["motivo"]
        with pytest.raises(rm.MarcaInvalida):
            rm.marcar(db, "COOSALUD", ["HUS571114"], date(1999, 1, 1), hoy=HOY, base=base)
        assert db.query(Marca).count() == 0

    def test_sin_entidad_sin_facturas_o_demasiadas(self, base, db):
        with pytest.raises(rm.MarcaInvalida):
            rm.marcar(db, "", ["HUS571114"], HOY, hoy=HOY, base=base)
        with pytest.raises(rm.MarcaInvalida):
            rm.marcar(db, "COOSALUD", [], HOY, hoy=HOY, base=base)
        with pytest.raises(rm.MarcaInvalida, match="500"):
            rm.marcar(db, "COOSALUD", ["HUS1"] * 501, HOY, hoy=HOY, base=base)

    def test_la_base_no_deja_dos_marcas_vivas_de_la_misma_factura(self, db):
        """Si dos personas marcan a la vez, la segunda no entra."""
        db.add(Marca(factura="HUS1", clave="1", entidad="X", fecha_radicacion=HOY))
        db.commit()
        db.add(Marca(factura="HUS1", clave="1", entidad="X", fecha_radicacion=HOY))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    def test_si_otro_la_marco_al_mismo_tiempo_no_se_marca_ninguna(self, base, db, monkeypatch):
        rm.marcar(db, "COOSALUD", ["HUS571114"], HOY, hoy=HOY, base=base)
        # Como si la consulta se hubiera hecho justo antes de que el otro marcara.
        monkeypatch.setattr(rm, "marcas_vivas", lambda _db, _claves: {})
        with pytest.raises(rm.MarcaInvalida, match="al mismo tiempo"):
            rm.marcar(db, "COOSALUD", ["HUS571115", "HUS571114"], HOY, hoy=HOY, base=base)
        assert db.query(Marca).count() == 1


class TestQuitar:
    def test_quitar_no_borra_y_deja_volver_a_marcar(self, base, db):
        rm.marcar(db, "COOSALUD", ["HUS571114"], HOY, hoy=HOY, base=base)
        m = db.query(Marca).one()
        r = rm.quitar_marca(db, m.id, "c@hus", "Se marcó la que no era")
        assert r == {"id": m.id, "factura": "HUS571114", "quitada": True}
        db.refresh(m)
        assert m.quitada_en is not None and m.quitada_por == "c@hus"
        assert m.motivo_quitada == "Se marcó la que no era"
        v = rm.vista(db, "COOSALUD", contenido={}, base=base)
        assert next(f for f in v["filas"] if f["factura"] == "HUS571114")["marca"] is None
        assert rm.marcar(db, "COOSALUD", ["HUS571114"], HOY, hoy=HOY, base=base)["marcadas"]
        assert db.query(Marca).count() == 2

    def test_dos_veces_o_sin_motivo_o_una_que_no_existe(self, base, db):
        rm.marcar(db, "COOSALUD", ["HUS571114"], HOY, hoy=HOY, base=base)
        m = db.query(Marca).one()
        with pytest.raises(rm.MarcaInvalida):
            rm.quitar_marca(db, m.id, "c@hus", "  ")
        rm.quitar_marca(db, m.id, "c@hus", "error")
        with pytest.raises(rm.MarcaInvalida, match="ya se quitó"):
            rm.quitar_marca(db, m.id, "c@hus", "otra vez")
        with pytest.raises(LookupError):
            rm.quitar_marca(db, 999, "c@hus", "no existe")


def test_el_informe_guarda_las_que_ya_ve_radicadas(tmp_path):
    """El paso 3 confirma la marca con lo que el informe ya ve radicado (RF-07)."""
    datos = {
        "facturas": [
            {
                "factura": "HUS0571114",
                "estado_radicacion": "RADICADA",
                "por_que_estado": "el DGH tiene la fecha de radicación",
                "f_radicacion": date(2026, 11, 4),
            },
            {"factura": "HUS571115", "estado_radicacion": "PENDIENTE", "veredicto": ""},
        ],
        "fuera_del_periodo": [],
        "sin_llegar_a_y": [
            {
                "factura": "HUS571200",
                "estado": "RADICADA (sin carpeta en Y:)",
                "f_radicacion": None,
            },
            {"factura": "HUS571201", "estado": "EXPEDIDA, NO HA LLEGADO A Y:"},
        ],
    }
    r = rf.radicadas_del_informe(datos)
    assert set(r) == {"571114", "571200"}
    assert r["571114"] == {
        "por_que": "el DGH tiene la fecha de radicación",
        "f_radicacion": "2026-11-04",
    }
    destino = tmp_path / "revisar.json"
    rf.guardar(datos, destino)
    guardado = json.loads(destino.read_text(encoding="utf-8"))
    assert set(guardado["radicadas"]) == {"571114", "571200"}
    assert [f["factura"] for f in guardado["filas"]] == ["HUS571115", "HUS571201"]
