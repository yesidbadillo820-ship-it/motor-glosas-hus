"""`tools/pegar_escritos_en_el_motor.py`: los escritos de una factura, de una vez.

30-11-2026 (HUS0000566818, SALUD TOTAL). Yesid: «EN LUGAR DE YO COLOCARLE ESE ESCRITO A
MANO LO PUEDES COLOCAR DIRECTAMENTE EN EL MOTOR CON UN CODIGO DE UNA VEZ». La herramienta
guarda cada escrito como «✍ Corregir a mano» (`app/services/escrito_a_mano.py`): frenos,
renglones gemelos (MG-24), «Auditoría» y versión.

Factura inventada: ninguna cifra, nombre ni texto es de un paciente.
"""

from __future__ import annotations

import asyncio
import importlib
import json
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routers import analizar as router_analizar
from app.database import Base
from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord
from app.models.schemas import GlosaInput, GlosaResult
from app.services import respuesta_del_concepto as rdc
from app.services import ubicacion_soportes as U
from app.services import veredicto_guardado as vg
from app.services.escrito_del_dictamen import escrito_del_dictamen

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ / "tools") not in sys.path:
    sys.path.insert(0, str(RAIZ / "tools"))
herramienta = importlib.import_module("pegar_escritos_en_el_motor")

FACTURA = "HUS0000990088"
ENTIDAD = "EPS DE PRUEBA S.A.S."
USUARIO = SimpleNamespace(id=7, email="gestor@prueba.local", nombre="GESTOR", rol="AUDITOR")
OBS = "SE SOLICITA EL SOPORTE DEL TOPE DE LA COBERTURA"

CONCEPTOS = [
    # código, CUPS, servicio, valor, observación de la entidad
    ("SO3601", "890201", "CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL", 50000.0, OBS),
    ("SO3601", "903841", "GLUCOSA EN SUERO", 10000.0, OBS),
    ("FA0601", "902210", "HEMOGRAMA", 20000.0, "INSUMOS INCLUIDOS EN LA ESTANCIA"),
    ("SO3601", "903895", "CREATININA EN SUERO", 15000.0, OBS),
]

ESCRITO_IA = (
    "ESE HUS NO ACEPTA LA GLOSA SO3601 POR CONCEPTO DE SOPORTES, INTERPUESTA A LA FACTURA "
    "HUS0000990088. LOS SOPORTES ESTÁN EN EL EXPEDIENTE. SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA."
)
ESCRITO_NUEVO = (
    "ESE HUS NO ACEPTA LA GLOSA SO3601 POR CONCEPTO DE SOPORTES, INTERPUESTA A LA FACTURA "
    "HUS0000990088. EL TRÁMITE SE RADICÓ ANTE LA ENTIDAD Y CONSTA EN LA EVIDENCIA DEL ENVÍO. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
FRASE_DE_LA_IA = "LA HISTORIA CLÍNICA ESTÁ EN EL ARCHIVO HEV_900006037_HUS990088.PDF, PÁGINA 9."


def _dictamen(escrito: str, *cola: str) -> str:
    """Con el <div> del escrito que cambian «Refinar» y «Corregir a mano»."""
    return (
        '<div class="dictamen"><b>ARGUMENTACIÓN JURÍDICA</b>'
        '<div style="font-size:12px;line-height:1.9;color:#334155;white-space:pre-wrap;">'
        f"{escrito}</div></div>" + "".join(cola)
    )


def _pesos(v: float) -> str:
    return f"$ {int(v):,}".replace(",", ".")


@pytest.fixture()
def db():
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    ses = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    yield ses
    ses.close()


def _libro(db) -> GlosaRecord:
    g = GlosaRecord(
        eps=ENTIDAD,
        tercero_nombre=ENTIDAD,
        factura=FACTURA,
        numero_radicado="199001",
        codigo_glosa="SO3601",
        valor_objetado=95000.0,
        etapa="INICIAL",
        estado="RADICADA",
        workflow_state="RADICADA",
        fecha_recepcion=datetime(2026, 11, 9),
    )
    db.add(g)
    db.commit()
    for cod, cups, serv, valor, obs in CONCEPTOS:
        db.add(
            ConceptoGlosaRecord(
                glosa_id=g.id,
                factura=FACTURA,
                codigo_glosa=cod,
                nombre_glosa="Soportes",
                cups_codigo=cups,
                cups_descripcion=serv,
                valor_objetado=valor,
                observacion_eps=obs,
            )
        )
    db.commit()
    return g


def _conceptos(db, libro) -> list:
    return (
        db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == libro.id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )


def _analizar(db, concepto, dictamen: str, valor: float) -> GlosaRecord:
    """El camino de guardado de verdad, como lo llama `/analizar`."""
    resultado = GlosaResult(
        tipo="RESPUESTA RE9901",
        resumen="defensa",
        dictamen=dictamen,
        codigo_glosa=concepto.codigo_glosa,
        valor_objetado=_pesos(valor),
        paciente="",
        mensaje_tiempo="",
        color_tiempo="",
        verificacion_citas={"verificado": True, "total_citas": 0, "issues": []},
    )
    texto = f"{concepto.codigo_glosa} - Soportes - Valor objetado: {_pesos(valor)} - {OBS}"
    data = GlosaInput(
        eps=ENTIDAD, etapa="INICIAL", tabla_excel=texto, numero_factura=FACTURA, valor_aceptado="0"
    )
    r = asyncio.run(
        router_analizar._persistir_y_responder(
            db, resultado, ENTIDAD, "INICIAL", "0", texto, "", FACTURA, None, data, USUARIO,
            "prueba-pegar", concepto_id=str(concepto.id),
        )
    )  # fmt: skip
    return db.get(GlosaRecord, r.glosa_id)


@pytest.fixture()
def factura(db):
    """El renglón 1 se analiza por el grupo SO3601 (1, 2 y 4) y se copia a sus gemelos."""
    libro = _libro(db)
    c1, c2, c3, c4 = _conceptos(db, libro)
    origen = _analizar(db, c1, _dictamen(ESCRITO_IA), 75000)
    rdc.copiar_al_grupo(db, origen, [c2.id, c4.id], quien=USUARIO.email)
    return SimpleNamespace(libro=libro, origen=origen, c=(c1, c2, c3, c4))


def _respuestas(db, factura) -> list:
    """Las glosas que contestan los renglones SO3601, en el orden de los renglones."""
    c1, c2, _c3, c4 = factura.c
    copias = rdc.copias_de(db, [c1, c2, c4])
    return [copias[c.id] for c in (c1, c2, c4)]


def _datos(texto: str = ESCRITO_NUEVO, **mas) -> dict:
    return {
        "factura": FACTURA,
        "glosa": None,
        "escritos": [{"codigo": "SO3601", "texto": texto, "observacion": ""}],
        **mas,
    }


class TestElEnsayo:
    def test_dice_que_pega_y_no_guarda_nada(self, db, factura):
        resultados, saltados = herramienta.pegar(db, _datos(), aplicar=False)
        assert [r.que_hace for r in resultados] == ["pega"]
        assert len(resultados[0].grupo.glosas) == 3
        assert resultados[0].despues == "LISTO"
        assert saltados == []
        for g in _respuestas(db, factura):
            db.refresh(g)
            assert ESCRITO_IA in g.dictamen


class TestAplicar:
    def test_pega_en_el_grupo_y_en_sus_gemelos(self, db, factura):
        resultados, _ = herramienta.pegar(db, _datos(), aplicar=True)
        assert resultados[0].despues == "LISTO"
        for g in _respuestas(db, factura):
            db.refresh(g)
            assert escrito_del_dictamen(g.dictamen).strip() == ESCRITO_NUEVO
            assert g.veredicto_radicar == vg.LISTO
            assert g.veredicto_origen == "A_MANO"

    def test_el_renglon_de_otro_codigo_no_se_toca(self, db, factura):
        c3 = factura.c[2]
        antes = rdc.copias_de(db, [c3]).get(c3.id)
        herramienta.pegar(db, _datos(), aplicar=True)
        despues = rdc.copias_de(db, [c3]).get(c3.id)
        assert (antes.dictamen if antes else None) == (despues.dictamen if despues else None)

    def test_queda_en_auditoria_como_corregido_a_mano(self, db, factura):
        herramienta.pegar(db, _datos(), aplicar=True)
        renglones = (
            db.query(AuditLogRecord).filter(AuditLogRecord.accion == "CORREGIR_A_MANO").all()
        )
        assert renglones
        assert all(r.usuario_email == herramienta.QUIEN for r in renglones)

    def test_el_del_grupo_que_no_es_copia_registrada_tambien_queda(self, db):
        # El renglón 4 se analizó aparte con el mismo escrito: no es copia del renglón 1,
        # y el botón no lo alcanza. La herramienta lo copia como «Analizar todos».
        libro = _libro(db)
        c1, c2, _c3, c4 = _conceptos(db, libro)
        origen = _analizar(db, c1, _dictamen(ESCRITO_IA), 60000)
        rdc.copiar_al_grupo(db, origen, [c2.id], quien=USUARIO.email)
        aparte = _analizar(db, c4, _dictamen(ESCRITO_IA), 15000)
        assert aparte.dictamen == db.get(GlosaRecord, origen.id).dictamen
        resultados, _ = herramienta.pegar(db, _datos(), aplicar=True)
        assert len(resultados) == 1 and len(resultados[0].grupo.glosas) == 3
        copias = rdc.copias_de(db, [c1, c2, c4])
        for c in (c1, c2, c4):
            db.refresh(copias[c.id])
            assert escrito_del_dictamen(copias[c.id].dictamen).strip() == ESCRITO_NUEVO


class TestElMismoEscrito:
    def test_vuelve_a_revisar_y_quita_el_aviso_viejo(self, db, factura):
        # Como la HUS0000566818: el escrito ya es el de la mano, pero el aviso de la
        # frase que la IA escribió y el motor no halló se quedó pegado, y está NO LISTO.
        aviso = "\n\n" + U.aviso_de_ubicaciones([{"frase": FRASE_DE_LA_IA}])
        for g in _respuestas(db, factura):
            g.dictamen = _dictamen(ESCRITO_NUEVO, aviso)
            g.veredicto_radicar = vg.NO_LISTO
        db.commit()
        resultados, _ = herramienta.pegar(db, _datos(), aplicar=True)
        assert [r.que_hace for r in resultados] == ["revisa"]
        assert resultados[0].antes == "NO LISTO"
        assert resultados[0].despues == "LISTO"
        for g in _respuestas(db, factura):
            db.refresh(g)
            assert "CONFIRME ESTE DATO" not in g.dictamen
            assert g.veredicto_radicar == vg.LISTO

        detalle = (
            db.query(AuditLogRecord)
            .filter(AuditLogRecord.accion == "CORREGIR_A_MANO")
            .order_by(AuditLogRecord.id.desc())
            .first()
            .detalle
        )
        assert "era el mismo: se volvió a pasar por los frenos" in detalle

    def test_si_ya_estaba_bien_no_hace_nada(self, db, factura):
        herramienta.pegar(db, _datos(), aplicar=True)
        resultados, _ = herramienta.pegar(db, _datos(), aplicar=True)
        assert [r.que_hace for r in resultados] == ["nada"]


class TestLoQueNoSeToca:
    def test_un_grupo_con_un_renglon_con_la_decision_de_la_entidad(self, db, factura):
        g = _respuestas(db, factura)[1]
        g.decision_eps = "LEVANTADA"
        db.commit()
        resultados, saltados = herramienta.pegar(db, _datos(), aplicar=True)
        assert resultados == []
        assert len(saltados) == 3
        assert all("decisión de la entidad" in s["motivo"] for s in saltados)
        for g in _respuestas(db, factura):
            db.refresh(g)
            assert ESCRITO_IA in g.dictamen

    def test_el_que_acepto_plata(self, db, factura):
        g = _respuestas(db, factura)[0]
        g.valor_aceptado = 50000.0
        db.commit()
        resultados, saltados = herramienta.pegar(db, _datos(), aplicar=False)
        assert resultados == []
        assert any("aceptó plata" in s["motivo"] for s in saltados)

    def test_el_renglon_sin_escrito(self, db):
        libro = _libro(db)
        resultados, saltados = herramienta.pegar(db, _datos(), aplicar=False)
        assert resultados == []
        assert len(saltados) == 3
        assert all("Analizar" in s["motivo"] for s in saltados)
        assert libro.id

    def test_un_codigo_que_la_factura_no_tiene(self, db, factura):
        datos = _datos()
        datos["escritos"][0]["codigo"] = "TA0201"
        resultados, saltados = herramienta.pegar(db, datos, aplicar=False)
        assert resultados == []
        assert saltados and "no tiene renglones con ese código" in saltados[0]["motivo"]


class TestLaGlosaDelLibro:
    def test_con_dos_glosas_del_libro_no_adivina(self, db, factura):
        _libro(db)
        with pytest.raises(ValueError, match="2 glosas del libro"):
            herramienta.pegar(db, _datos(), aplicar=False)

    def test_con_la_glosa_dicha_escoge_esa(self, db, factura):
        _libro(db)
        resultados, _ = herramienta.pegar(db, _datos(glosa=factura.libro.id), aplicar=False)
        assert [r.que_hace for r in resultados] == ["pega"]

    def test_una_glosa_que_no_es_de_la_factura(self, db, factura):
        with pytest.raises(ValueError, match="no es una glosa del libro"):
            herramienta.pegar(db, _datos(glosa=factura.origen.id), aplicar=False)


class TestElArchivo:
    def _escribir(self, tmp_path, datos) -> Path:
        ruta = tmp_path / "escritos.json"
        ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
        return ruta

    def test_lee_la_factura_y_los_escritos(self, tmp_path):
        ruta = self._escribir(
            tmp_path,
            {"factura": "hus0000990088", "glosa": "9455", "escritos": [{"codigo": "so3601", "texto": ESCRITO_NUEVO}]},
        )  # fmt: skip
        datos = herramienta.leer_el_archivo(ruta)
        assert datos["factura"] == "HUS0000990088"
        assert datos["glosa"] == 9455
        assert datos["escritos"][0]["codigo"] == "SO3601"

    @pytest.mark.parametrize(
        "datos, error",
        [
            ({"escritos": [{"codigo": "SO3601", "texto": ESCRITO_NUEVO}]}, "factura"),
            ({"factura": FACTURA, "escritos": []}, "escritos"),
            ({"factura": FACTURA, "escritos": [{"codigo": "SO3601", "texto": "corto"}]}, "20 letras"),
            ({"factura": FACTURA, "glosa": "x", "escritos": [{"codigo": "SO3601", "texto": ESCRITO_NUEVO}]}, "número"),
        ],
    )  # fmt: skip
    def test_lo_que_esta_mal_se_dice(self, tmp_path, datos, error):
        with pytest.raises(ValueError, match=error):
            herramienta.leer_el_archivo(self._escribir(tmp_path, datos))

    def test_el_ensayo_desde_la_consola(self, tmp_path, db, factura, monkeypatch, capsys):
        import app.database

        monkeypatch.setattr(app.database, "SessionLocal", lambda: db)
        ruta = self._escribir(
            tmp_path,
            {"factura": FACTURA, "escritos": [{"codigo": "SO3601", "texto": ESCRITO_NUEVO}]},
        )
        assert herramienta.main([str(ruta)]) == 0
        salida = capsys.readouterr().out
        assert "ENSAYO, no se guardó nada" in salida
        assert "pega el escrito" in salida
        assert "--aplicar" in salida


# ── Lo que acepta la médica en una CL (MG-25 y MG-26, 30-11-2026) ─────────────────────
#
# Caso real: HUS0000577180 (SALUD MIA), CL0701 por $ 12.940. La médica acepta una parte en
# DGH y su texto va tal cual (MG-26), con «Valor aceptado» puesto en el motor (MG-25). El
# comando no tocaba la glosa que aceptó plata, así que ese texto había que pegarlo a mano.
# Los textos de abajo son inventados.

OBS_CL = "LOS CARGOS POR MEDICAMENTOS NO SON PERTINENTES"
ESCRITO_CL_IA = (
    "ESE HUS NO ACEPTA LA GLOSA CL0701 POR CONCEPTO DE PERTINENCIA, INTERPUESTA A LA FACTURA "
    "HUS0000990088. LA HISTORIA CLÍNICA JUSTIFICA LA PROFILAXIS. SE SOLICITA EL LEVANTAMIENTO "
    "DE LA GLOSA."
)
LA_DE_LA_MEDICA = (
    "ESE HUS ACEPTA GLOSA $ 12.940 DEL MEDICAMENTO: LA ORDEN MÉDICA INDICA UNA AMPOLLA DIARIA "
    "Y SE APLICARON DOS DE LAS TRES FACTURADAS."
)
LA_QUE_ACEPTA_TODO = (
    "ESE HUS ACEPTA GLOSA TOTAL POR $ 38.820 DEL MEDICAMENTO: LA ORDEN MÉDICA NO LO INDICABA "
    "EN ESOS DÍAS."
)


def _cl(db, libro, valor: float) -> ConceptoGlosaRecord:
    c = ConceptoGlosaRecord(
        glosa_id=libro.id,
        factura=FACTURA,
        codigo_glosa="CL0701",
        nombre_glosa="Pertinencia",
        cups_codigo="19950452-1",
        cups_descripcion="MEDICAMENTO DE PRUEBA AMPOLLA",
        valor_objetado=valor,
        observacion_eps=OBS_CL,
    )
    db.add(c)
    db.commit()
    return c


@pytest.fixture()
def una_cl(db):
    """Un renglón CL0701 solo, ya analizado en defensa."""
    libro = _libro(db)
    cl = _cl(db, libro, 25880.0)
    return SimpleNamespace(
        libro=libro, cl=cl, respuesta=_analizar(db, cl, _dictamen(ESCRITO_CL_IA), 25880)
    )


@pytest.fixture()
def dos_cl(db):
    """Dos renglones CL0701 con la misma observación: un grupo de MG-24."""
    libro = _libro(db)
    c1, c2 = _cl(db, libro, 25880.0), _cl(db, libro, 12940.0)
    origen = _analizar(db, c1, _dictamen(ESCRITO_CL_IA), 38820)
    rdc.copiar_al_grupo(db, origen, [c2.id], quien=USUARIO.email)
    copia = rdc.copias_de(db, [c2])[c2.id]
    return SimpleNamespace(
        libro=libro, c=(c1, c2), respuestas=(db.get(GlosaRecord, origen.id), copia)
    )


def _aceptar(db, glosa, valor: float) -> None:
    """Lo que deja «◐ Aceptar parcial» en el motor: el valor aceptado de la glosa."""
    glosa.valor_aceptado = valor
    db.commit()


def _datos_cl(texto: str = LA_DE_LA_MEDICA, **escrito) -> dict:
    return {
        "factura": FACTURA,
        "glosa": None,
        "escritos": [{"codigo": "CL0701", "texto": texto, "observacion": "", **escrito}],
    }


def _escrito(db, glosa) -> str:
    db.refresh(glosa)
    return escrito_del_dictamen(glosa.dictamen).strip()


class TestLoQueAceptaLaMedica:
    def test_con_ese_valor_aceptado_en_el_motor_se_pega(self, db, una_cl):
        _aceptar(db, una_cl.respuesta, 12940.0)
        resultados, saltados = herramienta.pegar(
            db, _datos_cl(valor_aceptado=12940.0), aplicar=True
        )
        assert saltados == []
        assert [r.que_hace for r in resultados] == ["pega"]
        assert resultados[0].despues == "LISTO", resultados[0].motivos
        assert _escrito(db, una_cl.respuesta) == LA_DE_LA_MEDICA
        assert una_cl.respuesta.valor_aceptado == 12940.0

    def test_el_ensayo_dice_que_pega_y_no_guarda(self, db, una_cl):
        _aceptar(db, una_cl.respuesta, 12940.0)
        resultados, _ = herramienta.pegar(db, _datos_cl(valor_aceptado=12940.0), aplicar=False)
        assert [r.que_hace for r in resultados] == ["pega"]
        assert resultados[0].despues == "LISTO"
        assert _escrito(db, una_cl.respuesta) == ESCRITO_CL_IA

    def test_sin_la_aceptacion_en_el_motor_no_se_toca(self, db, una_cl):
        resultados, saltados = herramienta.pegar(
            db, _datos_cl(valor_aceptado=12940.0), aplicar=True
        )
        assert resultados == []
        assert len(saltados) == 1
        assert "Primero «◐ Aceptar parcial» por $12.940" in saltados[0]["motivo"]
        assert "tiene aceptado $0" in saltados[0]["motivo"]
        assert _escrito(db, una_cl.respuesta) == ESCRITO_CL_IA

    def test_con_otro_valor_aceptado_no_se_toca(self, db, una_cl):
        _aceptar(db, una_cl.respuesta, 25880.0)
        resultados, saltados = herramienta.pegar(
            db, _datos_cl(valor_aceptado=12940.0), aplicar=True
        )
        assert resultados == []
        assert "tiene aceptado $25.880" in saltados[0]["motivo"]
        assert _escrito(db, una_cl.respuesta) == ESCRITO_CL_IA

    def test_sin_el_valor_en_el_archivo_no_se_toca_y_dice_por_que(self, db, una_cl):
        _aceptar(db, una_cl.respuesta, 12940.0)
        resultados, saltados = herramienta.pegar(db, _datos_cl(), aplicar=True)
        assert resultados == []
        assert "aceptó plata" in saltados[0]["motivo"]
        assert "valor_aceptado" in saltados[0]["motivo"]
        assert _escrito(db, una_cl.respuesta) == ESCRITO_CL_IA

    def test_un_grupo_con_una_aceptacion_parcial_no_se_toca(self, db, dos_cl):
        # Una aceptación parcial no pasa a los gemelos (`copiar_al_grupo`): si el comando
        # siguiera, guardaría el primero y pararía con un error en la mitad.
        origen, copia = dos_cl.respuestas
        _aceptar(db, origen, 5000.0)
        resultados, saltados = herramienta.pegar(db, _datos_cl(valor_aceptado=5000.0), aplicar=True)
        assert resultados == []
        assert len(saltados) == 2
        assert all("cada renglón se contesta solo" in s["motivo"] for s in saltados)
        assert _escrito(db, origen) == ESCRITO_CL_IA
        assert _escrito(db, copia) == ESCRITO_CL_IA
        assert copia.valor_aceptado == 0

    def test_un_grupo_aceptado_del_todo_se_pega_en_los_dos(self, db, dos_cl):
        origen, copia = dos_cl.respuestas
        _aceptar(db, origen, 25880.0)
        _aceptar(db, copia, 12940.0)
        resultados, saltados = herramienta.pegar(
            db, _datos_cl(LA_QUE_ACEPTA_TODO, valor_aceptado=38820.0), aplicar=True
        )
        assert saltados == []
        assert [r.que_hace for r in resultados] == ["pega"]
        assert len(resultados[0].grupo.glosas) == 2
        for g, valor in ((origen, 25880.0), (copia, 12940.0)):
            assert _escrito(db, g) == LA_QUE_ACEPTA_TODO
            assert g.valor_aceptado == valor


class TestElArchivoConLoQueAcepta:
    def _leer(self, tmp_path, escrito: dict) -> dict:
        ruta = tmp_path / "escritos.json"
        ruta.write_text(
            json.dumps({"factura": FACTURA, "escritos": [escrito]}, ensure_ascii=False),
            encoding="utf-8",
        )
        return herramienta.leer_el_archivo(ruta)

    def test_lee_el_valor_aceptado_en_pesos(self, tmp_path):
        datos = self._leer(
            tmp_path, {"codigo": "cl0701", "valor_aceptado": "12.940", "texto": LA_DE_LA_MEDICA}
        )
        assert datos["escritos"][0]["valor_aceptado"] == 12940.0

    def test_sin_el_valor_es_de_defensa(self, tmp_path):
        datos = self._leer(tmp_path, {"codigo": "CL0701", "texto": ESCRITO_CL_IA})
        assert datos["escritos"][0]["valor_aceptado"] is None

    @pytest.mark.parametrize(
        "escrito, error",
        [
            ({"codigo": "SO3601", "valor_aceptado": 5000, "texto": ESCRITO_NUEVO}, "pertinencia"),
            ({"codigo": "CL0701", "valor_aceptado": 0, "texto": LA_DE_LA_MEDICA}, "mayor que cero"),
            ({"codigo": "CL0701", "valor_aceptado": "pendiente", "texto": LA_DE_LA_MEDICA}, "mayor que cero"),
        ],
    )  # fmt: skip
    def test_lo_que_esta_mal_se_dice(self, tmp_path, escrito, error):
        with pytest.raises(ValueError, match=error):
            self._leer(tmp_path, escrito)
