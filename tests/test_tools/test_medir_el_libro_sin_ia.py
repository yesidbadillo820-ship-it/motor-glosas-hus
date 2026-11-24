"""El libro de glosas entero por el motor, sin la IA (24-11-2026).

Yesid, después de un día entero con una sola glosa (PROTEGER): «Si para contestar
una glosa nos estamos demorando todo este tiempo, ¿qué va a pasar cuando tengamos
que procesar 1.000 glosas…? Necesito que identifiques los errores, propongas
mejoras y hagas que esto funcione.»

`tools/medir_el_libro_sin_ia.py` pasa el libro completo por el motor con la IA
apagada y dice, grupo por grupo, si el motor lo contesta solo, si necesita la IA o
si queda NO LISTO y por qué. Ninguna frase de estas pruebas es de un paciente.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import medir_el_libro_sin_ia as mel  # noqa: E402

OBS_PROTEGER = (
    "TA0101= SE OBJTETA MAYOR VALOR COBRADO ESTANCIA INTERNACION EN UNIDAD DE CUIDADO "
    "INTERMEDIO PEDIATRICO ; IPS FACTURA 3 DIAS $ 4.661.400 , ( IPS NO RED SIN LEGALIZACION "
    "DE SERVICIOS CONTRADOS) EL VALOR SE RECONOCERA DE ACUERDO AL MANUAL TARIFARIO UVB PLENO "
    "POR VALOR DE $ 1.216.300 SE GLOSA LA DIFERENCIA $ 1.012.500"
)


def _renglon(id_, codigo="TA0101", obs=OBS_PROTEGER, cups="106M02", valor=337500.0, glosa_id=1):
    return SimpleNamespace(
        id=id_,
        glosa_id=glosa_id,
        codigo_glosa=codigo,
        nombre_glosa="El cargo por estancias u observación de urgencias",
        cups_codigo=cups,
        cups_descripcion="INTERNACIÓN EN UNIDAD DE CUIDADO INTERMEDIO PEDIÁTRICO PACIENTE QUEMADO",
        valor_objetado=valor,
        observacion_eps=obs,
    )


class TestLosGruposSonLosDeAnalizarTodos:
    def test_los_tres_renglones_de_proteger_son_un_grupo(self):
        grupos = mel.agrupar([_renglon(1), _renglon(2), _renglon(3)])
        assert len(grupos) == 1
        primero, gemelos = grupos[0]
        assert primero.id == 1 and [g.id for g in gemelos] == [2, 3]

    def test_otro_servicio_otra_observacion_o_sin_observacion_van_aparte(self):
        grupos = mel.agrupar(
            [
                _renglon(1),
                _renglon(2, cups="107M02"),  # TA: otro servicio, otra tarifa
                _renglon(3, obs="OTRA OBSERVACION"),
                _renglon(4, obs=""),  # sin observación: va solo
                _renglon(5),
            ]
        )
        assert [(p.id, [g.id for g in gs]) for p, gs in grupos] == [
            (1, [5]),
            (2, []),
            (3, []),
            (4, []),
        ]


class TestElTextoEsElDeLaPantalla:
    def test_el_de_un_renglon(self):
        assert mel.texto_del_concepto(_renglon(1)) == " - ".join(
            [
                "TA0101",
                "El cargo por estancias u observación de urgencias",
                "CUPS 106M02",
                "INTERNACIÓN EN UNIDAD DE CUIDADO INTERMEDIO PEDIÁTRICO PACIENTE QUEMADO",
                "Valor objetado: $ 337.500",
                OBS_PROTEGER,
            ]
        )

    def test_el_del_grupo_es_el_de_textoDelGrupo(self, tmp_path):
        """La función de verdad de static/index.html, corrida con Node."""
        if not shutil.which("node"):  # pragma: no cover
            pytest.skip("node no está instalado en este entorno")
        pagina = (RAIZ / "static" / "index.html").read_text(encoding="utf-8", errors="ignore")
        i = pagina.index("function _textoDelGrupo(")
        prof, k = 0, pagina.index("{", i)
        while k < len(pagina):
            prof += {"{": 1, "}": -1}.get(pagina[k], 0)
            if prof == 0:
                break
            k += 1
        funcion = pagina[i : k + 1]
        renglones = [_renglon(1), _renglon(2), _renglon(3, cups="106M03")]
        datos = [
            {
                "codigo_glosa": r.codigo_glosa,
                "nombre_glosa": r.nombre_glosa,
                "cups": r.cups_codigo,
                "servicio": r.cups_descripcion,
                "valor_objetado": r.valor_objetado,
                "observacion_eps": r.observacion_eps,
            }
            for r in renglones
        ]
        guion = tmp_path / "grupo.js"
        guion.write_text(
            "function fmtCOP(v){ return '$ ' + Math.round(v).toString()"
            ".replace(/\\B(?=(\\d{3})+(?!\\d))/g, '.'); }\n"
            + funcion
            + f"\nvar d = {json.dumps(datos, ensure_ascii=False)};\n"
            "console.log(JSON.stringify(_textoDelGrupo(d[0], d.slice(1))));\n",
            encoding="utf-8",
        )
        r = subprocess.run(["node", str(guion)], capture_output=True, encoding="utf-8", check=False)
        assert r.returncode == 0, r.stderr[:500]
        assert json.loads(r.stdout) == mel.texto_del_grupo(renglones[0], renglones[1:])


def _fila(camino, veredicto="LISTO", codigo="TA0101", entidad="PROTEGER", renglones=3, motivos=()):
    return {
        "factura": "HUS0000000001",
        "entidad": entidad,
        "codigo": codigo,
        "renglones": renglones,
        "valor": 1000.0 * renglones,
        "servicio": "",
        "observacion": "OBSERVACION",
        "camino": camino,
        "modelo": "texto_fijo" if camino == "MOTOR" else "falsa/contesta",
        "veredicto": veredicto,
        "motivos": list(motivos),
        "faltan": [],
        "segundos": 0.5,
    }


class TestElMapa:
    def test_las_cuentas(self):
        filas = [
            _fila("MOTOR"),
            _fila("MOTOR", "NO LISTO", motivos=["Falta la tarifa"]),
            _fila("IA", codigo="CL0801", entidad="SURA", renglones=2),
            _fila("IA", codigo="CL0801", entidad="SURA", renglones=5),
            _fila("ERROR"),
        ]
        c = mel.cuentas(filas)
        assert (c["grupos"], c["grupos_motor"], c["grupos_ia"], c["errores"]) == (5, 2, 2, 1)
        assert (c["renglones_motor"], c["renglones_ia"]) == (6, 7)
        assert (c["motor_listo"], c["motor_no_listo"]) == (1, 1)

    def test_lo_que_necesita_la_ia_va_de_mayor_a_menor(self):
        hojas = mel.tablas_del_mapa(
            [
                _fila("IA", codigo="SO2101", entidad="SANITAS", renglones=1),
                _fila("IA", codigo="CL0801", entidad="SURA", renglones=2),
                _fila("IA", codigo="CL0801", entidad="SURA", renglones=5),
            ]
        )
        necesitan = hojas["NECESITAN LA IA"]
        assert necesitan[1][0] == "CL0801" and necesitan[1][4] == 7
        assert necesitan[2][0] == "SO2101"

    def test_lo_que_frena_el_motor_por_motivo(self):
        hojas = mel.tablas_del_mapa(
            [
                _fila("MOTOR", "NO LISTO", motivos=["Falta la tarifa"]),
                _fila("MOTOR", "NO LISTO", motivos=["Falta la tarifa"], renglones=4),
                _fila("IA", "NO LISTO", motivos=["Lo escribió la IA falsa"]),
            ]
        )
        no_listo = hojas["NO LISTO DEL MOTOR"]
        assert no_listo[1][:3] == ["Falta la tarifa", 2, 7]
        # Lo que frena con la IA falsa no es del motor: no cuenta.
        assert all("IA falsa" not in r[0] for r in no_listo[1:])


ARMAR_LA_BASE = r"""
import datetime as dt, os, sys
os.environ["DATABASE_URL"] = "sqlite:///" + sys.argv[1]
os.environ["DISABLE_SCHEDULERS"] = "1"
sys.path.insert(0, sys.argv[2])
from app.core import config as _c
_c.Settings.model_config["env_file"] = None
_c.get_settings.cache_clear()
import app.database as database
from app.models.db import Base, ConceptoGlosaRecord, GlosaRecord, UsuarioRecord
Base.metadata.create_all(bind=database.engine)
db = database.SessionLocal()
db.add(UsuarioRecord(email="medicion@prueba.local", nombre="Medición", rol="AUDITOR", activo=1))
obs = sys.argv[3]
g = GlosaRecord(eps="PROTEGER EPS S.A.S. SUBSIDIADO", factura="HUS0000574344", etapa="INICIAL",
    estado="PENDIENTE", codigo_glosa="TA0101", valor_objetado=1012500.0,
    fecha_radicacion_factura=dt.datetime(2026, 10, 17), fecha_recepcion=dt.datetime(2026, 11, 7),
    creado_en=dt.datetime(2026, 11, 17, 9, 0))
db.add(g); db.flush()
for _ in range(3):
    db.add(ConceptoGlosaRecord(glosa_id=g.id, factura=g.factura, codigo_glosa="TA0101",
        nombre_glosa="El cargo por estancias u observación de urgencias",
        cups_codigo="106M02",
        cups_descripcion="INTERNACIÓN EN UNIDAD DE CUIDADO INTERMEDIO PEDIÁTRICO PACIENTE QUEMADO",
        valor_objetado=337500.0, observacion_eps=obs))
g2 = GlosaRecord(eps="SURA EPS", factura="HUS0000574652", etapa="INICIAL", estado="PENDIENTE",
    codigo_glosa="CL0801", valor_objetado=53400.0,
    fecha_radicacion_factura=dt.datetime(2026, 10, 20), fecha_recepcion=dt.datetime(2026, 11, 10),
    creado_en=dt.datetime(2026, 11, 17, 9, 5))
db.add(g2); db.flush()
for _ in range(2):
    db.add(ConceptoGlosaRecord(glosa_id=g2.id, factura=g2.factura, codigo_glosa="CL0801",
        nombre_glosa="Apoyo diagnóstico no es pertinente", cups_codigo="906915",
        cups_descripcion="VDRL", valor_objetado=26700.0,
        observacion_eps="DICHA PRUEBA NO HACE PARTE DEL TAMIZAJE ESTANDAR"))
# Una de otro día: no entra en la medición del 17-11.
g3 = GlosaRecord(eps="SANITAS", factura="HUS0000000003", etapa="INICIAL", estado="PENDIENTE",
    creado_en=dt.datetime(2026, 11, 18, 9, 0))
db.add(g3); db.flush()
db.add(ConceptoGlosaRecord(glosa_id=g3.id, factura=g3.factura, codigo_glosa="SO2101",
    valor_objetado=1000.0, observacion_eps="FALTA SOPORTE"))
db.commit(); db.close()
"""


@pytest.fixture(scope="module")
def corrida(tmp_path_factory):
    """El libro de mentira por la herramienta, de punta a punta (unos segundos)."""
    carpeta = tmp_path_factory.mktemp("libro")
    base = carpeta / "motor.db"
    armado = subprocess.run(
        [sys.executable, "-I", "-c", ARMAR_LA_BASE, str(base), str(RAIZ), OBS_PROTEGER],
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=300,
    )
    assert armado.returncode == 0, armado.stderr[-2000:]
    salida = carpeta / "salida"
    r = subprocess.run(
        [
            sys.executable,
            str(RAIZ / "tools" / "medir_el_libro_sin_ia.py"),
            "--base",
            str(base),
            "--cargadas-el",
            "2026-11-17",
            "--salida",
            str(salida),
            "--repo",
            str(RAIZ),
        ],
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=600,
        cwd=RAIZ,
    )
    assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-2000:])
    excel = sorted(salida.glob("MEDICION_DEL_LIBRO_*.xlsx"))[-1]
    from openpyxl import load_workbook

    libro = load_workbook(excel)
    return {
        "salida": r.stdout,
        "hojas": {h.title: [list(f) for f in h.iter_rows(values_only=True)] for h in libro},
        "base": base,
        "copia": salida / "copia_de_la_base.db",
    }


class TestDePuntaAPunta:
    def test_proteger_la_contesta_el_motor_y_sura_va_a_la_ia(self, corrida):
        grupos = {f[0]: f for f in corrida["hojas"]["GRUPOS"][1:]}
        assert set(grupos) == {"HUS0000574344", "HUS0000574652"}, "solo las del 17-11"
        proteger = grupos["HUS0000574344"]
        assert proteger[4] == 3, "los 3 renglones de PROTEGER son un solo grupo"
        assert proteger[6] == "MOTOR" and proteger[7] == "texto_fijo"
        assert proteger[8] != "NO LISTO"
        assert grupos["HUS0000574652"][6] == "IA"

    def test_el_resumen(self, corrida):
        resumen = {f[0]: f for f in corrida["hojas"]["RESUMEN"]}
        assert resumen["Lo contesta el motor solo (sin la IA)"][1:3] == [1, 3]
        assert resumen["Necesita la IA"][1:3] == [1, 2]
        assert "Lo contesta el motor solo: 1 de 2 grupos" in corrida["salida"]

    def test_no_salio_a_la_red_ni_toco_el_repositorio(self, corrida):
        assert "[OJO]" not in corrida["salida"]

    def test_trabaja_sobre_una_copia(self, corrida):
        assert corrida["copia"].is_file()
        assert corrida["base"].stat().st_size > 0


def test_la_salida_no_puede_quedar_en_el_repositorio():
    with pytest.raises(SystemExit, match="dentro del repositorio"):
        mel.main(["--facturas", "HUS1", "--salida", str(RAIZ / "salida"), "--repo", str(RAIZ)])


def test_hay_que_decir_que_medir(capsys):
    with pytest.raises(SystemExit):
        mel.main([])
    assert "Diga qué medir" in capsys.readouterr().err
