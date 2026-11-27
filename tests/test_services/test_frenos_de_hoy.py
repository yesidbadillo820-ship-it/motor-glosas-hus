"""Nada sale a la entidad con un escrito que hoy no pase los frenos (27-11-2026).

El caso: la FOMAG HUS0000580849. Su escrito se calificó «LISTO» el 17-11 con los
frenos de ese día. Con los de hoy sale NO LISTO: dice que la entidad pidió un
documento que su glosa no pide (MG-29), y cita entre comillas una frase del Acta 012
que no está en el corpus. La Bandeja seguía diciendo «Listo para radicar», y el robot
y el correo lo habrían mandado. Yesid: «los gestores que van a trabajar como van a
saber que efectivamente el escrito esta mal».

Se prueba con el escrito de verdad (sin datos del paciente) y con el corregido:

1. `lo_que_frena` encuentra lo que el de antes no pasa, y deja pasar el corregido;
2. el libro de radicación (el robot) no lo toma, y dice por qué;
3. el correo no sale;
4. la glosa queda NO LISTO en la Bandeja, con el motivo, sin tocar el texto;
5. si la revisión se cae, no se frena a ciegas.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord, RadicacionEpsRecord
from app.services import frenos_de_hoy as fdh
from app.services import radicacion_eps as svc
from app.services import veredicto_guardado as vg

TEXTO_GLOSA = (
    "TA0201 - Consulta, interconsulta o atención domiciliaria: el cargo presenta diferencias "
    "con los valores pactados o establecidos por la norma - 890282H CONSULTA DE PRIMERA VEZ "
    "POR ESPECIALISTA EN OTORRINOLARINGOLOGIA - El valor del servicio radicado 890282 con un "
    "valor de 117300 no corresponde con el acuerdo de voluntades 79206 - Valor objetado: $ 117.300"
)

#: El escrito del 17-11 de la HUS0000580849, como lo pegó Yesid (solo el escrito).
EL_DEL_17_11 = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE TARIFAS, INTERPUESTA POR FOMAG, "
    "RESPECTO DEL SERVICIO DE CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN OTORRINOLARINGOLOGIA, "
    "POR VALOR OBJETADO DE $117.300, FACTURADO CON CUPS 890282H EN LA FACTURA HUS0000580849, "
    "DE ACUERDO CON LA TARIFA PACTADA SOAT -15%, TARIFAS INSTITUCIONALES, TARIFAS ESPECIALES "
    "AMBULATORIOS. LA AFIRMACION DE LA AUDITORIA DE QUE EL CARGO POR CONSULTA NO SE AJUSTA A "
    "LOS VALORES PACTADOS NO SE SUSTENTA: PRIMERO, EL MONTO FACTURADO CORRESPONDE EXACTAMENTE "
    "A LA TARIFA ESTABLECIDA EN EL ACTA DE NEGOCIACIÓN TARIFARIA NO. 012, QUE APLICABA UN "
    "DESCUENTO DEL 15% SOBRE EL VALOR SOAT, RESULTANDO EN $117.300; SEGUNDO, EL DOCUMENTO "
    "REQUERIDO POR LA EPS, LA FACTURA ELECTRÓNICA DE VENTA ARCHIVO "
    "FEV_900006037_HUS580849.PDF, SE ENCUENTRA ADJUNTO AL EXPEDIENTE, CUMPLIENDO CON EL "
    "REQUERIMIENTO DE SOPORTES; TERCERO, NO SE HA PRESENTADO NINGUNA PRUEBA DE QUE EL VALOR "
    "RECONOCIDO POR LA EPS SEA EL CORRECTO NI DE QUE FALTEN DOCUMENTOS ADICIONALES. EN VIRTUD "
    "DEL PRINCIPIO DE PACTA SUNT SERVANDA Y DE LA BUENA FE CONTRACTUAL, EL CONTRATO ES "
    "VINCULANTE. «CONFORME AL ACTA DE NEGOCIACIÓN TARIFARIA NO. 012 ENTRE LA E.S.E. HOSPITAL "
    "UNIVERSITARIO DE SANTANDER Y EL FOMAG (FIDUPREVISORA S.A.), LA MODALIDAD DE CONTRATACIÓN "
    "ES POR TARIFAS SOAT ‘SMDLV’ MENOS VEINTE POR CIENTO (SOAT SMDLV − 20%) PARA LOS CUPS "
    "HOMOLOGADOS…». SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)

#: El corregido del 27-11 (pasó los frenos de «Corregir a mano»).
EL_CORREGIDO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 INTERPUESTA POR FOMAG A LA FACTURA HUS0000580849, POR "
    "VALOR OBJETADO DE $ 117.300, RESPECTO DE LA CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN "
    "OTORRINOLARINGOLOGÍA (CUPS 890282; CÓDIGO PROPIO DEL HUS 890282H).\n\n"
    "LA ENTIDAD OBSERVA QUE EL VALOR DEL SERVICIO 890282, POR $ 117.300, NO CORRESPONDE CON EL "
    "ACUERDO DE VOLUNTADES 79206. LA CAUSAL TA0201 ES POR DIFERENCIA ENTRE EL VALOR COBRADO Y EL "
    "PACTADO; SIN EMBARGO, LA ENTIDAD OBJETA EL 100 % DEL SERVICIO SIN INDICAR EL VALOR QUE "
    "RECONOCE, NI LA TARIFA O LA CLÁUSULA DEL ACUERDO QUE APLICA, NI LA CUENTA CON QUE LO "
    "OBTIENE. LA CONSULTA SE PRESTÓ Y LA ENTIDAD NO LA CUESTIONA: UNA GLOSA POR DIFERENCIA DE "
    "TARIFA RECAE SOBRE LA DIFERENCIA, NO SOBRE EL VALOR TOTAL DEL SERVICIO PRESTADO.\n\n"
    "EL ACUERDO DE VOLUNTADES OBLIGA A LAS DOS PARTES (CÓDIGO CIVIL, ARTÍCULO 1602) Y SE EJECUTA "
    "DE BUENA FE (CÓDIGO DE COMERCIO, ARTÍCULO 871). POR ESO SE SOLICITA A LA ENTIDAD EL "
    "DESGLOSE DE LOS $ 117.300 OBJETADOS: EL VALOR QUE RECONOCE, LA TARIFA Y LA CLÁUSULA DEL "
    "ACUERDO EN QUE SE APOYA, Y LA DIFERENCIA QUE OBJETA.\n\n"
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y, EN SU DEFECTO, LA MESA DE CONCILIACIÓN ENTRE "
    "LAS PARTES PARA REVISAR EL VALOR DEL SERVICIO."
)


def _dictamen(escrito: str) -> str:
    """El dictamen como lo arma el motor: el título y el escrito en su <div>."""
    return (
        '<div class="dictamen"><b>ARGUMENTACIÓN JURÍDICA</b>'
        '<div style="font-size:12px;line-height:1.9;color:#334155;white-space:pre-wrap;">'
        f"{escrito}</div></div>"
    )


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    try:
        yield s
    finally:
        s.close()
        eng.dispose()


def _calificada_listo(g: GlosaRecord) -> None:
    """Como la dejó el análisis del 17-11: LISTO, con la huella de su escrito."""
    g.veredicto_radicar = vg.LISTO
    g.veredicto_motivos = "[]"
    g.veredicto_faltan = "[]"
    g.veredicto_huella = vg.huella(g.dictamen)
    g.veredicto_en = datetime(2026, 11, 17, 21, 32, tzinfo=timezone.utc)
    g.veredicto_origen = "ANALISIS"


def _la_hus0000580849(db, escrito: str, *, por_conceptos: bool) -> GlosaRecord:
    """La glosa del libro de FOMAG, contestada en el concepto (PN-82) o en ella misma."""
    libro = GlosaRecord(
        eps="FOMAG",
        factura="HUS0000580849",
        codigo_glosa="TA0201",
        etapa="INICIAL",
        valor_objetado=117300.0,
        estado="RESPONDIDA",
        workflow_state="RESPONDIDA",
        texto_glosa_original=TEXTO_GLOSA,
        cups_servicio="890282H",
        servicio_descripcion="CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN OTORRINOLARINGOLOGIA",
        codigo_respuesta="RE9901",
        dictamen=None if por_conceptos else _dictamen(escrito),
    )
    db.add(libro)
    db.commit()
    if not por_conceptos:
        _calificada_listo(libro)
        db.commit()
        return libro
    c = ConceptoGlosaRecord(
        glosa_id=libro.id,
        factura=libro.factura,
        codigo_glosa="TA0201",
        cups_codigo="890282H",
        cups_descripcion="CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN OTORRINOLARINGOLOGIA",
        valor_objetado=117300.0,
        observacion_eps="El valor del servicio radicado 890282 con un valor de 117300 no corresponde con el acuerdo de voluntades 79206",
        dictamen_html=_dictamen(escrito),
        respondido_en=datetime(2026, 11, 17, 21, 32, tzinfo=timezone.utc),
    )
    db.add(c)
    db.commit()
    copia = GlosaRecord(
        eps="FOMAG",
        factura=libro.factura,
        codigo_glosa="TA0201",
        valor_objetado=117300.0,
        codigo_respuesta="RE9901",
        texto_glosa_original=TEXTO_GLOSA,
        cups_servicio="890282H",
        servicio_descripcion="CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN OTORRINOLARINGOLOGIA",
        dictamen=_dictamen(escrito),
        workflow_state="DUPLICADA_OCULTA",
        responde_concepto_id=c.id,
    )
    db.add(copia)
    db.commit()
    _calificada_listo(copia)
    db.commit()
    return libro


def _copia(db, libro):
    c = db.query(ConceptoGlosaRecord).filter_by(glosa_id=libro.id).one()
    return db.query(GlosaRecord).filter_by(responde_concepto_id=c.id).one()


class TestLoQueFrena:
    @pytest.mark.parametrize("por_conceptos", [True, False], ids=["por-conceptos", "en-la-glosa"])
    def test_el_escrito_del_17_11_no_pasa_los_frenos_de_hoy(self, db, por_conceptos):
        libro = _la_hus0000580849(db, EL_DEL_17_11, por_conceptos=por_conceptos)
        encontrado = fdh.lo_que_frena(db, libro)
        assert encontrado.frena
        assert "documento" in encontrado.motivo.lower()
        if por_conceptos:
            assert encontrado.motivo.startswith("Concepto 1 (TA0201): ")

    @pytest.mark.parametrize("por_conceptos", [True, False], ids=["por-conceptos", "en-la-glosa"])
    def test_el_corregido_pasa(self, db, por_conceptos):
        libro = _la_hus0000580849(db, EL_CORREGIDO, por_conceptos=por_conceptos)
        assert not fdh.lo_que_frena(db, libro).frena

    def test_sin_escrito_no_hay_nada_que_frenar(self, db):
        libro = GlosaRecord(eps="FOMAG", factura="HUS1", codigo_glosa="TA0201", dictamen=None)
        db.add(libro)
        db.commit()
        assert not fdh.lo_que_frena(db, libro).frena

    def test_si_la_revision_se_cae_no_se_frena_a_ciegas(self, db, monkeypatch):
        libro = _la_hus0000580849(db, EL_DEL_17_11, por_conceptos=False)

        def se_cae(*a, **kw):
            raise RuntimeError("el corpus no cargó")

        monkeypatch.setattr("app.services.escrito_cambiado.revisar", se_cae)
        assert not fdh.lo_que_frena(db, libro).frena


class TestNoSale:
    def test_el_robot_no_la_toma_y_la_bandeja_dice_no_listo(self, db):
        libro = _la_hus0000580849(db, EL_DEL_17_11, por_conceptos=True)
        assert vg.leer(libro)["estado"] in (vg.LISTO, vg.SIN_CALIFICAR)
        parte = svc.encolar(db, [libro.id])
        assert parte["encoladas"] == 0
        motivo = parte["rechazadas"][0]["motivo"]
        assert motivo.startswith("El escrito no pasa los frenos de hoy: Concepto 1 (TA0201): ")
        assert "Corregir a mano" in motivo
        assert db.query(RadicacionEpsRecord).count() == 0
        # La Bandeja ya no dice «Listo para radicar»: el concepto y la factura, NO LISTO.
        db.expire_all()
        copia = _copia(db, libro)
        leido = vg.leer(copia)
        assert leido["estado"] == vg.NO_LISTO and copia.veredicto_origen == fdh.ORIGEN
        assert any("documento" in m.lower() for m in leido["motivos"])
        assert vg.leer(db.get(GlosaRecord, libro.id))["estado"] == vg.NO_LISTO
        # El texto no se tocó.
        assert copia.dictamen == _dictamen(EL_DEL_17_11)

    def test_corregida_entra_a_la_cola(self, db):
        libro = _la_hus0000580849(db, EL_CORREGIDO, por_conceptos=True)
        assert svc.encolar(db, [libro.id])["encoladas"] == 1

    def test_el_correo_tampoco_sale(self, db):
        from app.services import envio_de_la_respuesta as er

        libro = _la_hus0000580849(db, EL_DEL_17_11, por_conceptos=False)
        libro.eps = "FAMISANAR EPS"  # el correo es de las entidades que contestan así
        db.commit()
        motivo, mensaje, corto = er._lo_que_la_frena(db, libro, "FAMISANAR", reenviar=False)
        assert motivo == "NO_LISTO" and corto == "el escrito no pasa los frenos de hoy"
        assert "La prueba al buzón sí se puede." in mensaje
        db.expire_all()
        g = db.get(GlosaRecord, libro.id)
        assert vg.leer(g)["estado"] == vg.NO_LISTO
        assert json.loads(g.veredicto_motivos)

    def test_ni_reenviandolo(self, db):
        from app.services import envio_de_la_respuesta as er

        libro = _la_hus0000580849(db, EL_DEL_17_11, por_conceptos=False)
        frena = er._lo_que_la_frena(db, libro, "FOMAG", reenviar=True)
        assert frena is not None and frena[0] == "NO_LISTO"

    def test_no_reescribe_un_no_listo_que_ya_estaba(self, db):
        libro = _la_hus0000580849(db, EL_DEL_17_11, por_conceptos=False)
        encontrado = fdh.lo_que_frena(db, libro)
        assert fdh.guardar_no_listo(db, libro, encontrado) is True
        assert fdh.guardar_no_listo(db, libro, encontrado) is False


class TestLaHerramientaQueRecalifica:
    """`tools/recalificar_con_los_frenos_de_hoy.py`: que la Bandeja diga la verdad desde
    ya, sin esperar a que alguien intente enviar."""

    def _herramienta(self, db, monkeypatch, tmp_path, *args):
        import importlib
        import sys

        raiz = __import__("pathlib").Path(__file__).resolve().parents[2]
        if str(raiz / "tools") not in sys.path:
            sys.path.insert(0, str(raiz / "tools"))
        herramienta = importlib.import_module("recalificar_con_los_frenos_de_hoy")
        monkeypatch.setattr("app.database.SessionLocal", lambda: db)
        monkeypatch.setattr(db, "close", lambda: None)
        lista = tmp_path / "lista.xlsx"
        codigo = herramienta.main([*args, "--lista", str(lista)])
        return codigo, lista

    def test_sin_opciones_solo_lee_y_deja_la_lista(self, db, monkeypatch, tmp_path, capsys):
        from openpyxl import load_workbook

        mala = _la_hus0000580849(db, EL_DEL_17_11, por_conceptos=False)
        codigo, lista = self._herramienta(db, monkeypatch, tmp_path)
        assert codigo == 0 and "No pasan hoy: 1" in capsys.readouterr().out
        filas = list(load_workbook(lista).active.iter_rows(values_only=True))
        assert filas[1][:4] == (f"GL-{mala.id}", "HUS0000580849", "FOMAG", "TA0201")
        assert filas[1][5] == "17-11-2026" and "documento" in filas[1][6].lower()
        db.expire_all()
        assert vg.leer(db.get(GlosaRecord, mala.id))["estado"] == vg.LISTO  # no cambió nada

    def test_el_piloto_cambia_una_sola_y_queda_en_auditoria(self, db, monkeypatch, tmp_path):
        from app.models.db import AuditLogRecord

        una = _la_hus0000580849(db, EL_DEL_17_11, por_conceptos=False)
        otra = _la_hus0000580849(db, EL_DEL_17_11, por_conceptos=False)
        otra.factura = "HUS0000580850"
        db.commit()
        codigo, _ = self._herramienta(db, monkeypatch, tmp_path, "--piloto")
        assert codigo == 0
        db.expire_all()
        estados = {
            g.id: vg.leer(g)["estado"]
            for g in (db.get(GlosaRecord, una.id), db.get(GlosaRecord, otra.id))
        }
        assert sorted(estados.values()) == [vg.LISTO, vg.NO_LISTO]
        nota = db.query(AuditLogRecord).filter_by(accion="RECALIFICAR_FRENOS_DE_HOY").one()
        assert nota.valor_anterior == "LISTO" and nota.valor_nuevo == "NO_LISTO"
        assert "HUS00005808" in nota.detalle

    def test_aplicar_no_toca_la_corregida_ni_el_texto(self, db, monkeypatch, tmp_path):
        mala = _la_hus0000580849(db, EL_DEL_17_11, por_conceptos=True)
        buena = _la_hus0000580849(db, EL_CORREGIDO, por_conceptos=True)
        buena.factura = "HUS0000580851"
        db.commit()
        codigo, _ = self._herramienta(db, monkeypatch, tmp_path, "--aplicar")
        assert codigo == 0
        db.expire_all()
        assert vg.leer(db.get(GlosaRecord, mala.id))["estado"] == vg.NO_LISTO
        assert vg.leer(db.get(GlosaRecord, buena.id))["estado"] != vg.NO_LISTO
        assert _copia(db, mala).dictamen == _dictamen(EL_DEL_17_11)

    def test_las_dos_opciones_a_la_vez_no_hacen_nada(self, db, monkeypatch, tmp_path, capsys):
        codigo, _ = self._herramienta(db, monkeypatch, tmp_path, "--piloto", "--aplicar")
        assert codigo == 2 and "No se cambió nada" in capsys.readouterr().out
