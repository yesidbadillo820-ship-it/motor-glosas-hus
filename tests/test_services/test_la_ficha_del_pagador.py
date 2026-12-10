"""La ficha del pagador (F3 del plan único, 02-12-2026).

El plan: «un endpoint de lectura y una tarjeta con qué exige esa entidad:
formato, soportes, canal, plazo y cláusula, con el archivo de donde salió cada
dato. Entidad sin perfil dice «sin ficha», no tarjeta vacía ni error.»

Lo que se cuida aquí, sobre `perfil_pagador.ficha`:
  · los cinco campos salen en el orden del plan, y cada renglón dice su archivo;
  · la entidad que ningún registro conoce dice «Sin ficha» y dónde se buscó;
  · el plazo es el del reloj de F1, sin un segundo número;
  · los soportes y el perfil de cada entidad son los que usa
    `tools/radicar_facturacion.py`, el robot que radica las facturas;
  · nunca sale un usuario ni una clave de la ficha de entidades;
  · la ficha que se llama «… - Por filezilla» no dice «por correo»;
  · el correo de la plantilla manda sobre el de la ficha;
  · el contrato es el de la malla en la fecha que se pasa, y lo dice;
  · las cláusulas cargadas y lo que confirmó coordinación dicen su archivo;
  · un registro que falla no tumba la ficha: su campo lo dice.

Las entidades, los NIT y los contratos son los reales del motor (la ficha de
Cartera, la plantilla de correos, la malla). Lo inventado lleva «DE PRUEBA».
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import ClausulaContrato, ContratoRecord, ContratoShareConfirmadoRecord
from app.services import malla_contractual as mc
from app.services import perfil_pagador as pp
from app.services import radicacion_entidades as re_

RAIZ = Path(__file__).resolve().parents[2]
UN_DIA = date(2026, 11, 3)


def _ficha(entidad, nit="", otros=(), **kw):
    kw.setdefault("dia", UN_DIA)
    kw.setdefault("dia_es", "radicacion")
    return pp.ficha(entidad, nit, list(otros), **kw)


def _campo(ficha: dict, clave: str) -> dict:
    return next(c for c in ficha["campos"] if c["clave"] == clave)


def _textos(ficha: dict, clave: str) -> list[str]:
    return [r["texto"] for r in _campo(ficha, clave)["renglones"]]


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


class TestLosCincoCampos:
    def test_salen_en_el_orden_del_plan_y_cada_dato_dice_su_archivo(self):
        f = _ficha("FAMISANAR EPS", "830003564", ["FAMISANAR"], pagador_de_la_malla="FAMISANAR")
        assert f["con_ficha"] is True and f["sin_ficha"] is None
        assert [c["clave"] for c in f["campos"]] == [
            "formato",
            "soportes",
            "canal",
            "plazo",
            "clausula",
        ]
        for campo in f["campos"]:
            assert campo["renglones"], campo["clave"]
            for r in campo["renglones"]:
                assert r["texto"].strip() and r["archivo"].strip(), (campo["clave"], r)
        assert f["nit"] == "830003564"
        assert f["revisados"] == list(pp.REGISTROS)

    def test_cada_archivo_nombrado_existe_en_el_repositorio(self):
        """«Con el archivo de donde salió cada dato»: si el archivo se llama
        distinto, la ficha mandaría a buscar algo que no existe."""
        for archivo in (
            pp.ARCHIVO_FICHA_DE_ENTIDADES,
            pp.ARCHIVO_CORREO_DE_RESPUESTA,
            pp.ARCHIVO_PERFILES_DE_RADICACION,
            pp.ARCHIVO_PERFILES_DE_LOTE,
            pp.ARCHIVO_PORTALES,
            pp.ARCHIVO_CANAL,
            pp.ARCHIVO_MALLA,
            pp.ARCHIVO_CLAUSULAS_BASE,
            *pp.ARCHIVO_DE_CADA_PLAZO.values(),
        ):
            assert (RAIZ / archivo).is_file(), archivo
        assert re_.FICHA == RAIZ / pp.ARCHIVO_FICHA_DE_ENTIDADES
        assert re_.CORREOS_DE_RESPUESTA == RAIZ / pp.ARCHIVO_CORREO_DE_RESPUESTA


class TestSinFicha:
    def test_la_entidad_que_nadie_conoce_dice_sin_ficha(self):
        f = _ficha("ENTIDAD DE PRUEBA QUE NO EXISTE S.A.S.", "", [], db=None)
        assert f["con_ficha"] is False
        assert f["sin_ficha"].startswith("Sin ficha")
        assert "ENTIDAD DE PRUEBA QUE NO EXISTE S.A.S." in f["sin_ficha"]
        assert f["campos"] == [] and f["avisos"] == []
        assert f["revisados"] == list(pp.REGISTROS)

    def test_sin_ningun_nombre_tambien_dice_sin_ficha(self):
        f = pp.ficha("", "", [])
        assert f["con_ficha"] is False and f["sin_ficha"].startswith("Sin ficha")


class TestElPlazo:
    def test_son_los_del_reloj_y_dicen_de_donde_sale_cada_numero(self):
        from app.services.plazo_radicacion import PLAZO_DIAS_HABILES
        from app.services.vencimiento_dinamico import DIAS_HABILES_PARA_CONTESTAR

        f = _ficha("COOSALUD EPS S.A.", "", ["COOSALUD"], pagador_de_la_malla="COOSALUD")
        radicar, responder = _campo(f, "plazo")["renglones"]
        assert f"{PLAZO_DIAS_HABILES} días hábiles" in radicar["texto"]
        assert radicar["archivo"] == "app/services/plazo_radicacion.py"
        assert radicar["detalle"] == "Res. 948 de 2026, art. 15"
        assert f"{DIAS_HABILES_PARA_CONTESTAR} días hábiles" in responder["texto"]
        assert responder["archivo"] == "app/services/vencimiento_dinamico.py"
        assert responder["detalle"] == "Ley 1438 de 2011, art. 57"
        assert all("todas las entidades" in r["texto"] for r in (radicar, responder))


def _lo_que_dice_la_herramienta(nombres: list[str]) -> dict:
    """Lo que resuelve `tools/radicar_facturacion.py` para cada nombre, en otro
    proceso: al importarse, la herramienta mete `tools/adres` en el camino de
    Python, y eso no debe quedar en el proceso de las pruebas."""
    codigo = (
        "import json, sys\n"
        f"sys.path.insert(0, {str(RAIZ / 'tools')!r})\n"
        "import radicar_facturacion as rf\n"
        "cfg = rf.cargar_perfiles(None)\n"
        "nombres = json.loads(sys.stdin.read())\n"
        "salida = {}\n"
        "for n in nombres:\n"
        "    p = rf.resolver_entidad(n, cfg)\n"
        "    if p is None:\n"
        "        salida[n] = None\n"
        "        continue\n"
        "    base = set(cfg.soportes_base)\n"
        "    if not p.cuv_obligatorio:\n"
        "        base.discard('CUV')\n"
        "    base |= set(p.soportes_extra)\n"
        "    salida[n] = {'id': p.id, 'obligatorios': sorted(base)}\n"
        "print(json.dumps(salida))\n"
    )
    r = subprocess.run(
        [sys.executable, "-c", codigo],
        input=json.dumps(nombres),
        capture_output=True,
        text=True,
        cwd=str(RAIZ),
        timeout=60,
        check=True,
    )
    return json.loads(r.stdout.strip().splitlines()[-1])


class TestLosSoportes:
    def test_la_entidad_y_sus_obligatorios_son_los_del_robot_de_radicacion(self):
        datos = json.loads((RAIZ / pp.ARCHIVO_PERFILES_DE_RADICACION).read_text(encoding="utf-8"))
        nombres = []
        for e in datos["entidades"]:
            nombres += [e["nombre"], *e.get("alias", [])]
        nombres += [
            "U220311 - DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANG",
            "FAMISANAR EPS SUBSIDIADO",
            "COOSALUD EPS S.A.",
            "ENTIDAD DE PRUEBA QUE NO EXISTE",
        ]
        herramienta = _lo_que_dice_la_herramienta(nombres)
        for nombre in nombres:
            perfil = pp._perfil_de_radicacion([nombre])
            esperado = herramienta[nombre]
            if esperado is None:
                assert perfil is None, nombre
                continue
            assert perfil is not None and perfil["id"] == esperado["id"], nombre
            f = _ficha(nombre)
            primero = _textos(f, "soportes")[0]
            assert primero.startswith("Obligatorios para radicar la factura: "), nombre
            for codigo in esperado["obligatorios"]:
                assert codigo in primero, (nombre, codigo)
            if "CUV" not in esperado["obligatorios"]:
                assert "CUV" not in primero and "No exige el CUV." in _textos(f, "soportes")

    def test_cada_codigo_lleva_el_nombre_del_anexo_2(self):
        f = _ficha("COOSALUD EPS S.A.", "", ["COOSALUD"], pagador_de_la_malla="COOSALUD")
        textos = " ".join(_textos(f, "soportes"))
        assert "EPI (Epicrisis)" in textos
        assert "CUV (Código Único de Validación del RIPS)" in textos

    def test_sin_perfil_de_radicacion_lo_dice(self):
        f = _ficha("PROTEGER EPS", "901543211", [])
        soportes = _campo(f, "soportes")
        assert soportes["renglones"] == []
        assert soportes["sin_dato"] == "No está en los perfiles de radicación de facturas."


@pytest.fixture
def ficha_con_claves(tmp_path, monkeypatch):
    """Una ficha de entidades inventada, con usuarios y claves escritos en todos
    los campos donde de verdad han aparecido (bitácora del 04-11 y del 19-11)."""
    archivo = tmp_path / "entidades.json"
    archivo.write_text(
        json.dumps(
            {
                "origen": "PRUEBA.xlsx",
                "actualizado": "2026-12-02",
                "entidades": [
                    {
                        "nit": "900000001",
                        "nombre": "ENTIDAD DE PRUEBA CON CLAVES S.A.S.",
                        "radicacion": {
                            "link": "https://pepito:secreta1@radicar.prueba.co/?usuario=pepito",
                            "usuario": "pepito",
                            "contrasena": "secreta1",
                        },
                        "cartera": {"usuario": "pepito", "clave": "secreta2", "link": ""},
                        "devoluciones": {"credenciales": "pepito / secreta3"},
                        "glosas": {
                            "medio": "PLATAFORMA",
                            "link_direccion": "https://pepito:secreta4@glosas.prueba.co/entrar?clave=secreta5",
                            "credenciales": "USUARIO pepito CLAVE secreta6",
                            "medio_contacto": "glosas@prueba.co",
                            "observaciones": "USUARIO: pepito\nCONTRASEÑA: secreta7",
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(re_, "FICHA", archivo)
    re_._ficha.cache_clear()
    pp._de_donde_la_ficha_de_entidades.cache_clear()
    yield
    re_._ficha.cache_clear()
    pp._de_donde_la_ficha_de_entidades.cache_clear()


class TestSinClaves:
    def test_ni_usuarios_ni_claves_salen_en_la_ficha(self, ficha_con_claves):
        f = _ficha("ENTIDAD DE PRUEBA CON CLAVES S.A.S.", "900000001")
        assert f["con_ficha"] is True
        todo = json.dumps(f, ensure_ascii=False)
        for secreto in ("pepito", "secreta"):
            assert secreto not in todo, secreto
        assert "Dirección: https://glosas.prueba.co/entrar" in _textos(f, "canal")
        assert "de PRUEBA.xlsx, al 2026-12-02" in _campo(f, "canal")["renglones"][0]["detalle"]

    def test_en_ninguna_entidad_real_el_canal_nombra_un_usuario_o_una_clave(self):
        """Las 146 fichas de Cartera: el canal solo muestra el medio, la dirección
        web limpia y los correos. Se miran las palabras, sin abrir ningún valor."""
        datos = json.loads(re_.FICHA.read_text(encoding="utf-8"))
        nombres = [
            (str(e.get("nombre") or ""), str(e.get("nit") or "")) for e in datos["entidades"]
        ]
        del datos
        for nombre, nit in nombres:
            f = _ficha(nombre, nit)
            if not f["con_ficha"]:
                continue
            for r in _campo(f, "canal")["renglones"]:
                # Como `radicacion_entidades._sin_credenciales`: «…/user/login» es
                # una dirección, no una clave. Se mira el texto sin direcciones.
                texto = re_._RE_DIRECCION.sub(" ", r["texto"])
                texto = re_._RE_UN_CORREO.sub(" ", texto)
                assert not re_._RE_CREDENCIAL.search(texto), nombre


class TestElCanal:
    def test_la_ficha_por_filezilla_no_dice_por_correo(self):
        """SALUD TOTAL: la ficha dice «CORREO Y EN FISICO» y se llama «… - Por
        filezilla». El motor no le arma el correo: la tarjeta no puede decir
        «Por correo» ni darle direcciones."""
        f = _ficha("SALUD TOTAL EPS S.A.", "", ["SALUD TOTAL"], pagador_de_la_malla="SALUD TOTAL")
        canal = _textos(f, "canal")
        assert canal[0].startswith("Por FTP, no por correo")
        assert not any(t.startswith(("Por correo", "A: ")) for t in canal)
        assert _campo(f, "canal")["renglones"][0]["archivo"] == pp.ARCHIVO_CANAL

    def test_el_correo_de_la_plantilla_manda_sobre_el_de_la_ficha(self):
        plantilla = json.loads(re_.CORREOS_DE_RESPUESTA.read_text(encoding="utf-8"))
        (famisanar,) = [e for e in plantilla["entidades"] if e["entidad"] == "FAMISANAR"]
        f = _ficha("FAMISANAR EPS", "830003564", ["FAMISANAR"], pagador_de_la_malla="FAMISANAR")
        a = next(r for r in _campo(f, "canal")["renglones"] if r["texto"].startswith("A: "))
        assert a["archivo"] == pp.ARCHIVO_CORREO_DE_RESPUESTA
        for correo in famisanar["para"]:
            assert correo in a["texto"]
        # La ficha de FAMISANAR se llama «… - FTP FILEZILLA», pero su correo lo
        # confirmó el enviado el 06-11: no hay aviso de FTP.
        assert not any("FTP" in x for x in f["avisos"])
        assert not any(t.startswith("Por FTP") for t in _textos(f, "canal"))

    def test_el_portal_con_robot_lo_dice(self):
        f = _ficha("COOSALUD EPS S.A.", "", ["COOSALUD"], pagador_de_la_malla="COOSALUD")
        primero = _campo(f, "canal")["renglones"][0]
        assert primero["texto"] == "En el portal COOSALUD, con el robot del motor."
        assert primero["archivo"] == pp.ARCHIVO_PORTALES

    def test_proteger_se_contesta_en_genesis_y_la_ficha_ya_lo_dice(self):
        """Desde el 09-12-2026 (P-252, G-73) la ficha dice «PLATAFORMA»: el renglón sale
        de la ficha y no hay aviso de que diga otra cosa."""
        f = _ficha("PROTEGER EPS", "901543211", [])
        primero = _campo(f, "canal")["renglones"][0]
        # Desde el 09-12-2026 (P-263) con el robot del motor, como FOMAG.
        assert primero["texto"] == "En el portal GENESIS, con el robot del motor."
        assert primero["archivo"] == pp.ARCHIVO_PORTALES
        assert not any("P-252" in a for a in f["avisos"])


class TestElFormato:
    def test_la_respuesta_por_correo_sale_de_la_plantilla(self):
        f = _ficha("FAMISANAR EPS", "830003564", ["FAMISANAR"], pagador_de_la_malla="FAMISANAR")
        respuesta = _campo(f, "formato")["renglones"][0]
        assert respuesta["texto"].startswith("La respuesta, por correo: Un PDF por factura")
        assert respuesta["archivo"] == pp.ARCHIVO_CORREO_DE_RESPUESTA

    def test_la_respuesta_en_lote_dice_el_robot_y_la_hoja(self):
        f = _ficha("COOSALUD EPS S.A.", "", ["COOSALUD"], pagador_de_la_malla="COOSALUD")
        lote = next(r for r in _campo(f, "formato")["renglones"] if "en lote" in r["texto"])
        assert "responder_glosas_coosalud.py" in lote["texto"] and "«BASE»" in lote["texto"]
        assert lote["archivo"] == pp.ARCHIVO_PERFILES_DE_LOTE

    def test_el_dispensario_lleva_la_factura_corta(self):
        f = _ficha(
            "DISPENSARIO MEDICO BUCARAMANGA",
            "",
            ["U220311 - DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANG"],
            pagador_de_la_malla="DISPENSARIO MEDICO",
        )
        factura = next(r for r in _campo(f, "formato")["renglones"] if "La factura" in r["texto"])
        assert "una carpeta por factura" in factura["texto"]
        assert "factura corta" in factura["texto"]
        lote = next(r for r in _campo(f, "formato")["renglones"] if "en lote" in r["texto"])
        assert "responder_glosas_simed.py" in lote["texto"]


class TestLaClausula:
    def test_el_contrato_es_el_de_la_malla_en_esa_fecha(self):
        for dia in (date(2026, 3, 1), UN_DIA):
            f = _ficha(
                "FAMISANAR EPS",
                "830003564",
                ["FAMISANAR"],
                pagador_de_la_malla="FAMISANAR",
                dia=dia,
            )
            primero = _campo(f, "clausula")["renglones"][0]
            vig = mc.vigente("FAMISANAR", dia)
            if vig is None:
                assert primero["texto"].startswith("La malla no trae un contrato vigente")
            else:
                assert vig.numero in primero["texto"]
            assert primero["archivo"] == pp.ARCHIVO_MALLA

    def test_dice_con_que_fecha_se_miro_y_que_no_es_la_del_servicio(self):
        f = _ficha("FAMISANAR EPS", "830003564", ["FAMISANAR"], pagador_de_la_malla="FAMISANAR")
        detalle = _campo(f, "clausula")["renglones"][0]["detalle"]
        assert "03/11/2026, la fecha de radicación de la factura" in detalle
        assert "no es la fecha del servicio, P-45" in detalle

    def test_la_entidad_que_no_esta_en_la_malla_lo_dice(self):
        f = _ficha("SALUD TOTAL EPS S.A.", "", ["SALUD TOTAL"], pagador_de_la_malla="SALUD TOTAL")
        assert _textos(f, "clausula")[0] == (
            "La malla de contratación no trae contratos con esta entidad."
        )

    def test_las_clausulas_cargadas_dicen_de_que_archivo_salen(self, db):
        semilla = json.loads((RAIZ / pp.ARCHIVO_CLAUSULAS_BASE).read_text(encoding="utf-8"))
        (sembrada, *_) = [c for c in semilla["clausulas"] if c["eps"] == "FAMISANAR"]
        db.add(ContratoRecord(eps="FAMISANAR", pdf_path="/data/contratos/FAMISANAR_PRUEBA.pdf"))
        db.add(
            ClausulaContrato(
                eps="FAMISANAR",
                numero_clausula=sembrada["numero_clausula"],
                tema=sembrada["tema"],
                titulo=sembrada["titulo"],
                texto_literal=sembrada["texto_literal"],
            )
        )
        db.add(
            ClausulaContrato(
                eps="FAMISANAR",
                numero_clausula="Décima de prueba",
                tema="NN",
                titulo="Trámite de glosas de prueba",
                texto_literal="Texto de prueba de la cláusula.",
                pagina=9,
            )
        )
        db.commit()
        f = _ficha(
            "FAMISANAR EPS", "830003564", ["FAMISANAR"], pagador_de_la_malla="FAMISANAR", db=db
        )
        renglones = _campo(f, "clausula")["renglones"]
        subida = next(r for r in renglones if "Décima de prueba" in r["texto"])
        assert (
            subida["texto"] == "Cláusula Décima de prueba: Trámite de glosas de prueba (página 9)."
        )
        assert subida["archivo"] == "FAMISANAR_PRUEBA.pdf"
        de_la_semilla = next(r for r in renglones if sembrada["numero_clausula"] in r["texto"])
        assert de_la_semilla["archivo"] == pp.ARCHIVO_CLAUSULAS_BASE

    def test_lo_que_confirmo_coordinacion_dice_su_archivo(self, db):
        vig = mc.vigente("FAMISANAR", UN_DIA)
        assert vig is not None
        db.add(
            ContratoShareConfirmadoRecord(
                pagador=vig.pagador,
                rol="contrato",
                ruta_relativa="7. CONTRATOS Y MINUTAS/FAMISANAR/CONTRATO DE PRUEBA.pdf",
                nombre="CONTRATO DE PRUEBA.pdf",
                confirmado_por="coordinacion.prueba@hus.gov.co",
                activo=1,
            )
        )
        db.commit()
        f = _ficha(
            "FAMISANAR EPS", "830003564", ["FAMISANAR"], pagador_de_la_malla="FAMISANAR", db=db
        )
        confirmado = next(
            r for r in _campo(f, "clausula")["renglones"] if "confirmado" in r["texto"]
        )
        assert (
            confirmado["texto"] == "Contrato confirmado por coordinación: CONTRATO DE PRUEBA.pdf."
        )
        assert confirmado["archivo"] == "7. CONTRATOS Y MINUTAS/FAMISANAR/CONTRATO DE PRUEBA.pdf"


class TestUnRegistroQueFalla:
    def test_no_tumba_la_ficha_y_su_campo_lo_dice(self, monkeypatch):
        def falla(*_a, **_k):
            raise RuntimeError("la malla de prueba no abre")

        monkeypatch.setattr(pp, "_clausula", falla)
        f = _ficha("COOSALUD EPS S.A.", "", ["COOSALUD"], pagador_de_la_malla="COOSALUD")
        assert f["con_ficha"] is True
        clausula = _campo(f, "clausula")
        assert clausula["renglones"] == []
        assert clausula["sin_dato"].startswith("No se pudo leer la malla de contratación")
        assert _campo(f, "canal")["renglones"]  # lo demás llegó

    def test_si_falla_todo_lo_dice_y_no_dice_sin_ficha(self, monkeypatch):
        def falla(*_a, **_k):
            raise RuntimeError("todo cae")

        for nombre in ("_canal", "_perfil_de_radicacion", "_formato", "_clausula", "_plazo"):
            monkeypatch.setattr(pp, nombre, falla)
        monkeypatch.setattr(re_, "correo_de_respuesta", falla)
        f = _ficha("COOSALUD EPS S.A.", "", ["COOSALUD"])
        assert f["con_ficha"] is False
        assert f["sin_ficha"].startswith("No se pudo leer la ficha de «COOSALUD EPS S.A.»")
        assert "Sin ficha" not in f["sin_ficha"]
