"""La ARL de SURA guardada como «SURA EPS», y lo que Analizar hacía con eso (23-11-2026).

La HUS0000574652 salió escrita a nombre de «SURA EPS». Yesid consultó la base en
el PC esa tarde, solo leyendo, y la glosa #9444 decía:

    eps «SURA EPS» · tercero «SEGUROS DE VIDA SURAMERICANA S.A.» · NIT 890903790
    · plan U220371

Es la ARL. Entró antes del 17-11-2026, cuando la importación del libro cambiaba
a «SURA EPS» todo nombre con «SURA», también «SURAMERICANA». Ese día se arregló
la importación y las glosas que ya estaban siguieron con el nombre malo. La ficha
lo mostraba bien (lo toma del tercero) y «Analizar» usaba el guardado.

Aquí:
  - la herramienta le pone a la glosa el nombre de su tercero, solo cuando el
    tercero es una aseguradora (la regla de la importación), y lo puede deshacer;
  - el motor reconoce «SEGUROS DE VIDA SURAMERICANA» como ARL;
  - «Analizar» escoge la entidad con la regla segura, que no confunde «SURA» con
    «SURAMERICANA»;
  - la etapa RESPUESTA ya no se muestra como «Segunda respuesta».

Los nombres y el NIT son de ENTIDADES, como vienen en el libro. No hay datos de
pacientes.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import AuditLogRecord, GlosaRecord
from app.services import aseguradora_guardada_como_eps as aseg

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
ARL = "SEGUROS DE VIDA SURAMERICANA S.A."
SOAT = "SEGUROS GENERALES SURAMERICANA S.A."
EPS_DE_VERDAD = "EPS SURAMERICANA S.A."


@pytest.fixture()
def db():
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    ses = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    yield ses
    ses.close()


def _glosa(db, *, eps="SURA EPS", tercero=ARL, nit="890903790", factura="HUS0000990002",
           estado="RESPONDIDA", valor=263500.0) -> GlosaRecord:  # fmt: skip
    g = GlosaRecord(
        eps=eps,
        tercero_nombre=tercero,
        tercero_nit=nit,
        eps_codigo="U220371",
        factura=factura,
        codigo_glosa="CL0101",
        valor_objetado=valor,
        estado=estado,
    )
    db.add(g)
    db.commit()
    return g


class TestCualesSon:
    def test_la_arl_guardada_como_sura_eps(self, db):
        g = _glosa(db)
        assert [x.id for x in aseg.candidatas(db)] == [g.id]

    def test_el_soat_del_grupo_tambien(self, db):
        g = _glosa(db, tercero=SOAT, nit="890903407")
        assert [x.id for x in aseg.candidatas(db)] == [g.id]

    def test_la_eps_de_verdad_no(self, db):
        _glosa(db, tercero=EPS_DE_VERDAD, nit="800088702")
        assert aseg.candidatas(db) == []

    def test_sin_tercero_no_se_adivina(self, db):
        _glosa(db, tercero=None, nit=None)
        assert aseg.candidatas(db) == []

    def test_la_que_ya_tiene_su_nombre_no(self, db):
        _glosa(db, eps="SEGUROS DE VIDA SURAMERICANA S.A. ARL")
        assert aseg.candidatas(db) == []


class TestArreglar:
    def test_queda_con_el_nombre_de_su_tercero_y_nada_mas(self, db):
        g = _glosa(db, tercero="  Seguros de Vida   Suramericana S.A. ")
        r = aseg.arreglar(db, quien="prueba")
        db.refresh(g)
        assert r == {"cambiadas": 1, "glosas": [g.id], "quedan": 0}
        assert g.eps == ARL
        assert (g.estado, g.valor_objetado, g.factura) == (
            "RESPONDIDA",
            263500.0,
            "HUS0000990002",
        )

    def test_queda_en_auditoria(self, db):
        g = _glosa(db)
        aseg.arreglar(db, quien="prueba")
        nota = db.query(AuditLogRecord).filter(AuditLogRecord.accion == aseg.ACCION).one()
        assert (nota.registro_id, nota.campo, nota.valor_anterior, nota.valor_nuevo) == (
            g.id,
            "eps",
            "SURA EPS",
            ARL,
        )
        assert "890903790" in nota.detalle

    def test_el_piloto_hace_una_sola(self, db):
        _glosa(db)
        _glosa(db, factura="HUS0000990003")
        r = aseg.arreglar(db, quien="prueba", solo_una=True)
        assert (r["cambiadas"], r["quedan"]) == (1, 1)

    def test_deshacer_la_devuelve(self, db):
        g = _glosa(db)
        aseg.arreglar(db, quien="prueba")
        assert aseg.deshacer(db, quien="prueba") == {"devueltas": 1}
        db.refresh(g)
        assert g.eps == "SURA EPS"

    def test_deshacer_no_pisa_lo_que_se_cambio_despues(self, db):
        g = _glosa(db)
        aseg.arreglar(db, quien="prueba")
        g.eps = "OTRO NOMBRE QUE PUSO ALGUIEN"
        db.commit()
        assert aseg.deshacer(db, quien="prueba") == {"devueltas": 0}

    def test_la_auditoria_lo_dice_en_claro(self):
        from app.services.registro_actividad import NOMBRE_DE_LA_ACCION

        assert "SURA EPS" in NOMBRE_DE_LA_ACCION[aseg.ACCION]
        assert aseg.ACCION_DESHECHA in NOMBRE_DE_LA_ACCION
        assert "RESPUESTA_DEL_CONCEPTO" in NOMBRE_DE_LA_ACCION


def test_el_motor_la_reconoce_como_arl():
    from app.services.glosa_ia_prompts import _es_pagador_arl

    assert _es_pagador_arl(ARL, "")
    assert _es_pagador_arl("SEGUROS DE VIDA SURAMERICANA S.A. ARL", "")
    assert not _es_pagador_arl(SOAT, "")  # el SOAT no es ARL
    assert not _es_pagador_arl("SURA EPS", "")


def test_la_importacion_de_hoy_y_la_herramienta_dicen_lo_mismo():
    """Desde el 17-11 la importación deja el nombre de la aseguradora."""
    from app.services.recepcion_service import _normalizar_eps_canonica

    assert "SURA EPS" not in _normalizar_eps_canonica(
        "U220371 - SEGUROS DE VIDA SURAMERICANA S.A.   ARL"
    )
    assert aseg.es_aseguradora(ARL) and not aseg.es_aseguradora(EPS_DE_VERDAD)


# ── El comando del PC ─────────────────────────────────────────────────────


@pytest.fixture
def comando(db, monkeypatch, capsys, tmp_path):
    import app.database as _database
    from tools import aseguradora_guardada_como_eps as herramienta

    monkeypatch.setattr(_database, "SessionLocal", sessionmaker(bind=db.get_bind()))
    lista = tmp_path / "lista.xlsx"

    def correr(*args):
        codigo = herramienta.main(["--lista", str(lista), *args])
        return codigo, capsys.readouterr().out, lista

    return correr


class TestElComando:
    def test_sin_opciones_solo_lee_y_deja_la_lista(self, db, comando):
        from openpyxl import load_workbook

        g = _glosa(db)
        codigo, salida, lista = comando()
        assert codigo == 0 and "Solo se leyó" in salida
        assert "Glosas con el nombre malo ................ 1  ($ 263.500)" in salida
        db.refresh(g)
        assert g.eps == "SURA EPS"
        fila = list(list(load_workbook(lista).active.iter_rows(values_only=True))[1])
        assert fila[:5] == [f"GL-{g.id}", "HUS0000990002", "SURA EPS", ARL, "890903790"]

    def test_el_piloto_hace_una_y_dice_como_mirarla(self, db, comando):
        g = _glosa(db)
        codigo, salida, _ = comando("--piloto")
        assert codigo == 0
        assert f"Glosa del piloto: GL-{g.id} (factura HUS0000990002), ahora «{ARL}»." in salida
        db.refresh(g)
        assert g.eps == ARL

    def test_dos_opciones_a_la_vez_no_hacen_nada(self, db, comando):
        g = _glosa(db)
        codigo, salida, _ = comando("--piloto", "--arreglar")
        assert codigo == 2 and "No se cambió nada" in salida
        db.refresh(g)
        assert g.eps == "SURA EPS"


# ── La pantalla de Analizar ──────────────────────────────────────────────────


def _script() -> str:
    return "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", PAGINA, re.S))


def _fuente_de(nombre: str) -> str:
    texto = _script()
    m = re.search(r"function " + nombre + r"\([^)]*\)\s*\{", texto)
    assert m, f"no existe la función {nombre}"
    fin = re.search(r"\n\}\n", texto[m.end() :])
    assert fin, f"no se encontró el cierre de {nombre}"
    return texto[m.start() : m.end() + fin.end()]


def _elegir(opciones: list[str], plan: str, corto: str = "") -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = """
%s
var _sel = {
  options: %s.map(function(v){ return {value: v}; }),
  selectedIndex: 0,
  get value(){ return this.options[this.selectedIndex] ? this.options[this.selectedIndex].value : ''; }
};
global.document = { getElementById: function(id){ return id === 'eps-sel' ? _sel : null; } };
seleccionarEntidadEnDesplegable(%s, %s);
console.log(JSON.stringify(_sel.value));
""" % (
        _fuente_de("seleccionarEntidadEnDesplegable"),
        json.dumps(opciones, ensure_ascii=False),
        json.dumps(plan, ensure_ascii=False),
        json.dumps(corto, ensure_ascii=False),
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


class TestLaEntidadEnAnalizar:
    OPCIONES = ["OTRA / SIN DEFINIR", "FAMISANAR EPS", ARL, "SURA", "SURA EPS"]

    def test_la_arl_sale_con_su_nombre(self):
        assert _elegir(self.OPCIONES, ARL) == ARL

    def test_sura_no_se_engancha_dentro_de_suramericana(self):
        """Sin la ARL en la lista, queda sin definir: no se escoge la EPS."""
        opciones = ["OTRA / SIN DEFINIR", "SURA", "SURA EPS"]
        assert _elegir(opciones, ARL) == "OTRA / SIN DEFINIR"

    def test_abrir_una_glosa_usa_esa_misma_regla(self):
        cuerpo = _fuente_de("responderGlosa")
        assert "epsSel.value = 'OTRA / SIN DEFINIR';" in cuerpo
        assert "seleccionarEntidadEnDesplegable(g.eps, g.tercero_nombre);" in cuerpo
        assert "epsUpper.indexOf(optUpper)" not in cuerpo


class TestLaEtapa:
    def test_respuesta_ya_no_dice_segunda_respuesta(self):
        assert "RESPUESTA:'Segunda respuesta'" not in PAGINA
        assert "_op('RESPUESTA', 'Segunda respuesta')" not in PAGINA
        assert "RESPUESTA:'Respuesta a la glosa'" in PAGINA
        assert "_op('RESPUESTA', 'Respuesta a la glosa')" in PAGINA

    def test_el_motor_la_trata_como_la_primera(self):
        from app.services.reglas_casos_fno import clasificar_etapa_procesal

        assert clasificar_etapa_procesal("CL0101 - ESTANCIA", "RESPUESTA") == "INICIAL"
