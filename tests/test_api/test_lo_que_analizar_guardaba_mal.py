"""Lo que «Analizar glosa» guardaba mal (prueba y error del 11-11-2026, puntos 3 a 8).

Nota: `bitacora/2026-11-11_1734_prueba-y-error-de-analizar-glosa-a-fondo.md`.
Yesid, 12-11-2026: «dale, arregle todos y siga con el siguiente botón».

  3. Lo que un gestor analizaba a mano quedaba guardado sin gestor.
  4. Con la IA caída, «Refinar» decía que refinó y no cambiaba nada.
  5. Una glosa de dos códigos quedaba «respondida» con uno solo contestado y
     con el valor de uno solo.
  6. El valor aceptado se leía con manga ancha («5mil» → $ 5).
  7. Las fechas en el futuro pasaban.
  8. Los PDF que no servían se ignoraban sin avisar.

Corre el motor de verdad, con la IA reemplazada por un texto fijo.
"""

from __future__ import annotations

import asyncio
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_bogota, ahora_utc
from app.database import Base, get_db
from app.models.db import AuditLogRecord, DictamenVersionRecord, GlosaRecord, UsuarioRecord

FACTURA = "HUS0000990077"
TEXTO = (
    "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - Valor objetado: $ 804.000 - SIN AUTORIZACION"
)
TEXTO_2C = "TA0801 TARIFA Valor objetado: $ 96.000 - SO0801 SOPORTE Valor objetado: $ 384.000"
ARGUMENTO = (
    "LA ESE HUS NO ACEPTA LA GLOSA AU0601 PORQUE EL SERVICIO SE PRESTÓ CON LA "
    "AUTORIZACIÓN NÚMERO 123 VIGENTE. SE SOLICITA EL LEVANTAMIENTO TOTAL."
)


@pytest.fixture
def db_session():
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


@pytest.fixture
def entrar(db_session, monkeypatch):
    """`entrar(rol)` devuelve el cliente con la sesión de una persona de ese rol."""
    from app.api.deps import get_auditor_o_superior, get_usuario_actual
    from app.api.routers import analizar as am
    import app.api.routers.glosas as glosas_mod
    from app.main import app
    from app.services import resultados_analisis as res
    from app.services.glosa_service import GlosaService

    async def _ia(self, system, user, eps="", codigo="", **kw):
        return (f"<argumento>{ARGUMENTO}</argumento>", "prueba/fija")

    async def _sin_cupo():
        return None

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    res._vaciar_para_pruebas()
    clientes = []

    def _entrar(rol="AUDITOR", correo="gestor.prueba@ejemplo.test", nombre="Gestor De Prueba"):
        usuario = UsuarioRecord(id=7, email=correo, nombre=nombre, rol=rol, activo=1)
        app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
        app.dependency_overrides[glosas_mod._consumir_cupo_ia] = _sin_cupo
        app.dependency_overrides[am.get_glosa_service] = lambda: GlosaService(
            groq_api_key=None, anthropic_api_key=None
        )
        c = TestClient(app)
        c.__enter__()
        clientes.append(c)
        return c

    yield _entrar
    for c in clientes:
        c.__exit__(None, None, None)
    app.dependency_overrides.clear()
    res._vaciar_para_pruebas()


def _datos(**campos):
    datos = dict(
        eps="COOSALUD",
        etapa="RESPUESTA",
        valor_aceptado="0",
        tabla_excel=TEXTO,
        numero_factura=FACTURA,
        modo_respuesta="defender",
    )
    datos.update(campos)
    return datos


def _glosas(db_session):
    db_session.expire_all()
    return db_session.query(GlosaRecord).order_by(GlosaRecord.id).all()


# ─── 6 · El valor aceptado ────────────────────────────────────────────────


class TestElValorAceptado:
    @pytest.mark.parametrize(
        "escrito",
        ["5mil", "cinco mil", "1e4", "-5000", "5000 pesos", "5.000.00.0", "0,5", "$", "abc"],
    )
    def test_lo_que_no_es_un_numero_claro_se_pregunta_y_no_se_guarda(
        self, entrar, db_session, escrito
    ):
        r = entrar().post("/analizar", data=_datos(valor_aceptado=escrito))
        assert r.status_code == 422, r.text
        assert "valor aceptado" in r.json()["detail"].lower()
        assert _glosas(db_session) == []

    @pytest.mark.parametrize("escrito", ["0", "", "no", "N/A", "ninguno", "cero", "$ 0"])
    def test_cero_y_sus_maneras_de_decirlo_son_defender(self, entrar, db_session, escrito):
        r = entrar().post("/analizar", data=_datos(valor_aceptado=escrito))
        assert r.status_code == 200, r.text
        (g,) = _glosas(db_session)
        assert float(g.valor_aceptado or 0) == 0.0

    @pytest.mark.parametrize(
        "escrito,pesos",
        [("5000", 5000.0), ("5.000", 5000.0), ("5,000", 5000.0), ("$ 5.000", 5000.0)],
    )
    def test_un_numero_claro_se_guarda_tal_cual(self, entrar, db_session, escrito, pesos):
        r = entrar().post("/analizar", data=_datos(valor_aceptado=escrito))
        assert r.status_code == 200, r.text
        (g,) = _glosas(db_session)
        assert float(g.valor_aceptado) == pesos
        assert g.estado == "PARCIALMENTE_ACEPTADA"

    def test_el_validador_solo(self):
        from app.api.routers.analizar import valor_aceptado_que_no_se_entiende as v

        assert v("1.234.567,89") is None and v(None) is None and v("   ") is None
        assert "número claro" in v("5mil")
        assert "menos de un peso" in v("0,5")


# ─── 7 · Las fechas en el futuro ──────────────────────────────────────────


class TestLasFechasEnElFuturo:
    def test_el_caso_de_la_prueba_ya_no_es_una_extemporanea(self, entrar, db_session):
        r = entrar().post(
            "/analizar",
            data=_datos(fecha_radicacion="2099-01-10", fecha_recepcion="2099-03-20"),
        )
        assert r.status_code == 422, r.text
        assert "futuro" in r.json()["detail"] and "10/01/2099" in r.json()["detail"]
        assert _glosas(db_session) == []

    def test_solo_la_recepcion_en_el_futuro(self, entrar, db_session):
        manana = (ahora_bogota().date() + timedelta(days=1)).isoformat()
        r = entrar().post(
            "/analizar", data=_datos(fecha_radicacion="2026-01-02", fecha_recepcion=manana)
        )
        assert r.status_code == 422, r.text
        assert "recepción de la glosa" in r.json()["detail"]

    def test_hoy_si_se_acepta(self, entrar, db_session):
        hoy = ahora_bogota().date().isoformat()
        r = entrar().post("/analizar", data=_datos(fecha_radicacion=hoy, fecha_recepcion=hoy))
        assert r.status_code == 200, r.text

    def test_el_validador_solo(self):
        from app.api.routers.analizar import fecha_que_esta_en_el_futuro as f

        hoy = date(2026, 11, 12)
        assert f(None, None, hoy=hoy) is None
        assert f(date(2026, 11, 12), date(2026, 11, 12), hoy=hoy) is None
        assert "radicación de la factura (13/11/2026)" in f(date(2026, 11, 13), None, hoy=hoy)


# ─── 3 · De quién queda la glosa ──────────────────────────────────────────


class TestDeQuienQuedaLaGlosa:
    def test_la_que_analiza_un_gestor_queda_a_su_nombre(self, entrar, db_session):
        r = entrar("AUDITOR").post("/analizar", data=_datos())
        assert r.status_code == 200, r.text
        (g,) = _glosas(db_session)
        assert g.auditor_email == "gestor.prueba@ejemplo.test"
        assert g.gestor_nombre == "Gestor De Prueba"

    @pytest.mark.parametrize("rol", ["COORDINADOR", "SUPER_ADMIN"])
    def test_la_de_coordinacion_o_administracion_sigue_sin_gestor(self, entrar, db_session, rol):
        r = entrar(rol).post("/analizar", data=_datos())
        assert r.status_code == 200, r.text
        (g,) = _glosas(db_session)
        assert not g.auditor_email and not g.gestor_nombre
        assert g.responsable == "gestor.prueba@ejemplo.test"

    def test_la_que_ya_tenia_gestor_no_cambia_de_manos(self, entrar, db_session):
        db_session.add(
            GlosaRecord(
                eps="COOSALUD",
                paciente="N/A",
                codigo_glosa="AU0601",
                valor_objetado=804_000,
                valor_aceptado=0,
                etapa="RESPUESTA",
                estado="RADICADA",
                factura=FACTURA,
                cups_servicio="890201",
                texto_glosa_original=TEXTO,
                auditor_email="otra.persona@ejemplo.test",
                gestor_nombre="Otra Persona",
                creado_en=ahora_utc(),
            )
        )
        db_session.commit()
        r = entrar("AUDITOR").post("/analizar", data=_datos())
        assert r.status_code == 200, r.text
        (g,) = _glosas(db_session)
        assert (g.auditor_email, g.gestor_nombre) == ("otra.persona@ejemplo.test", "Otra Persona")


# ─── 5 · La glosa de dos códigos ──────────────────────────────────────────


class TestLaGlosaDeDosCodigos:
    def test_no_guarda_la_suma_de_las_causales(self, entrar, db_session):
        """El 12-11 se probó guardar la suma ($ 480.000) y se quitó el mismo día.

        Las causales de un mismo servicio se pisan: en una glosa de verdad
        (GL-4966, `test_las_corridas_gl4961_a_gl4966.py`) la suma habría guardado
        $ 355.977 en un renglón de $ 157.659. Sin total escrito se guarda lo que
        lee el motor, como antes, y qué hacer con eso lo decide el auditor.
        """
        r = entrar().post("/analizar", data=_datos(tabla_excel=TEXTO_2C))
        assert r.status_code == 200, r.text
        (g,) = _glosas(db_session)
        assert float(g.valor_objetado) == 384_000.0

    def test_tres_causales_sobre_el_mismo_servicio_valen_lo_que_dice_el_renglon(
        self, entrar, db_session
    ):
        """La forma de la GL-4966, con cifras inventadas: el renglón dice el valor."""
        renglon = (
            "COOSALUD ENTIDAD PROMOTORA DE SALUD S.A. \tCL0801\tLos cargos por apoyo "
            "diagnóstico no son pertinentes\t906231\tEXAMEN FICTICIO\t 200.000,00 \t"
            '"TA2901 MAYOR VALOR COBRADO EN SERVICIO (906231-EXAMEN FICTICIO)$50000\n'
            "SO3401 GLOSA POR SOPORTE. LA EPICRISIS NO REGISTRA EL EGRESO. - SO3401$200000\n"
            'CL0801 GLOSA POR CALIDAD. 1 UNIDAD GLOSADA DE 1 FACTURADA. - CL0801$200000"'
        )
        r = entrar().post("/analizar", data=_datos(tabla_excel=renglon))
        assert r.status_code == 200, r.text
        (g,) = _glosas(db_session)
        assert float(g.valor_objetado) == 200_000.0

    def test_con_el_total_escrito_sigue_siendo_ese_total(self, entrar, db_session):
        texto = TEXTO_2C + " - TOTAL OBJETADO: $ 480.000"
        r = entrar().post("/analizar", data=_datos(tabla_excel=texto))
        assert r.status_code == 200, r.text
        (g,) = _glosas(db_session)
        assert float(g.valor_objetado) == 480_000.0

    def test_un_codigo_sin_contestar_no_deja_la_glosa_respondida(
        self, entrar, db_session, monkeypatch
    ):
        from app.services import multi_codigo

        async def _falla(**kw):
            return "", list(kw["codigos"])

        monkeypatch.setattr(multi_codigo, "generar_secciones_adicionales", _falla)
        r = entrar().post("/analizar", data=_datos(tabla_excel=TEXTO_2C))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["bloqueado_para_radicar"] is True
        assert any("sin contestar" in m for m in d["motivos_bloqueo"])
        (g,) = _glosas(db_session)
        assert g.estado == "EN_REVISION"
        assert "SO0801" in g.dictamen and "responder manualmente" in g.dictamen

    def test_con_los_dos_contestados_si_queda_respondida(self, entrar, db_session):
        r = entrar().post("/analizar", data=_datos(tabla_excel=TEXTO_2C))
        assert r.status_code == 200, r.text
        (g,) = _glosas(db_session)
        assert g.estado == "RESPONDIDA"

    def test_la_frase_del_aviso_y_la_del_freno_son_la_misma(self):
        """Si alguien cambia el aviso, el freno tiene que cambiar con él."""
        from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO
        from app.services.multi_codigo import (
            FRASE_DE_CODIGO_SIN_CONTESTAR,
            construir_nota_fallidos_html,
            quedo_un_codigo_sin_contestar,
        )

        nota = construir_nota_fallidos_html(["FA0701"])
        assert quedo_un_codigo_sin_contestar(nota)
        assert not quedo_un_codigo_sin_contestar("<p>un escrito completo</p>")
        marcas = [marca for marca, _ in MARCAS_DE_BLOQUEO]
        assert FRASE_DE_CODIGO_SIN_CONTESTAR.upper() in marcas
        assert any(marca in nota.upper() for marca in marcas)


# ─── 4 · «Refinar» sin IA ─────────────────────────────────────────────────


class TestRefinarSinIA:
    def _analizada(self, entrar, db_session):
        c = entrar()
        assert c.post("/analizar", data=_datos()).status_code == 200
        (g,) = _glosas(db_session)
        return c, g

    def _rastro(self, db_session, gid):
        db_session.expire_all()
        return (
            db_session.query(DictamenVersionRecord)
            .filter(DictamenVersionRecord.glosa_id == gid)
            .count(),
            db_session.query(AuditLogRecord)
            .filter(AuditLogRecord.registro_id == gid, AuditLogRecord.accion == "REFINAR_IA")
            .count(),
        )

    def test_sin_ia_lo_dice_y_no_guarda_ni_anota(self, entrar, db_session, monkeypatch):
        from app.services.glosa_service import GlosaService

        c, g = self._analizada(entrar, db_session)
        escrito, antes = g.dictamen, self._rastro(db_session, g.id)
        # Sin el reemplazo de la IA: el motor de la prueba no tiene ninguna clave.
        monkeypatch.undo()
        assert not GlosaService(groq_api_key=None, anthropic_api_key=None).groq
        r = c.post(f"/glosas/{g.id}/refinar", json={"mensaje": "más corto", "guardar": True})
        assert r.status_code == 503, r.text
        assert "No se refinó ni se guardó nada" in r.json()["detail"]
        db_session.expire_all()
        assert db_session.get(GlosaRecord, g.id).dictamen == escrito
        assert self._rastro(db_session, g.id) == antes

    def test_si_la_ia_devuelve_lo_mismo_tampoco_guarda(self, entrar, db_session, monkeypatch):
        from app.services.glosa_service import GlosaService

        c, g = self._analizada(entrar, db_session)
        antes = self._rastro(db_session, g.id)

        async def _lo_mismo(self, dictamen_actual_html, mensaje_usuario, eps="", codigo=""):
            return ARGUMENTO

        monkeypatch.setattr(GlosaService, "refinar_dictamen", _lo_mismo)
        r = c.post(f"/glosas/{g.id}/refinar", json={"mensaje": "más corto", "guardar": True})
        assert r.status_code == 409, r.text
        assert "mismo texto" in r.json()["detail"]
        assert self._rastro(db_session, g.id) == antes

    def test_si_cambia_el_texto_se_guarda_como_antes(self, entrar, db_session, monkeypatch):
        from app.services.glosa_service import GlosaService

        c, g = self._analizada(entrar, db_session)
        versiones, anotadas = self._rastro(db_session, g.id)

        async def _otro(self, dictamen_actual_html, mensaje_usuario, eps="", codigo=""):
            return "LA ESE HUS NO ACEPTA LA GLOSA. TEXTO MÁS CORTO."

        monkeypatch.setattr(GlosaService, "refinar_dictamen", _otro)
        r = c.post(f"/glosas/{g.id}/refinar", json={"mensaje": "más corto", "guardar": True})
        assert r.status_code == 200, r.text
        assert self._rastro(db_session, g.id) == (versiones + 1, anotadas + 1)


# ─── 8 · Los PDF que no se leyeron ────────────────────────────────────────


class TestLosPDFQueNoSeLeyeron:
    def _leer(self, monkeypatch, archivos, limite=None):
        from app.api.routers import analizar as am
        from app.services.pdf_service import PdfService

        async def _texto(self, contenido, **kw):
            return "TEXTO DEL SOPORTE", "texto"

        monkeypatch.setattr(PdfService, "extraer_con_ocr", _texto)
        if limite is not None:
            monkeypatch.setattr(am, "MAX_BYTES_PDF", limite)

        def _archivo(nombre, datos):
            async def read():
                return datos

            return SimpleNamespace(filename=nombre, read=read)

        no_leidos: list[tuple[str, str]] = []
        salida = asyncio.run(
            am._extraer_pdfs([_archivo(n, d) for n, d in archivos], "prueba", no_leidos=no_leidos)
        )
        return salida, dict(no_leidos)

    def test_dice_cual_no_se_leyo_y_por_que(self, monkeypatch):
        (texto, leidos, _), motivos = self._leer(
            monkeypatch,
            [
                ("bueno.pdf", b"%PDF-1.4 bien"),
                ("word.pdf", b"PK\x03\x04 esto no es un pdf"),
                ("vacio.pdf", b""),
                ("grande.pdf", b"%PDF-1.4 " + b"0" * 200),
            ],
            limite=100,
        )
        assert leidos == 1 and "bueno.pdf" in texto
        assert motivos["word.pdf"] == "no es un PDF"
        assert motivos["vacio.pdf"] == "está vacío"
        assert "pesa más de" in motivos["grande.pdf"]
        assert "bueno.pdf" not in motivos

    def test_el_numero_once_tambien_se_avisa(self, monkeypatch):
        (_, leidos, _), motivos = self._leer(
            monkeypatch, [(f"s{i}.pdf", b"%PDF-1.4 bien") for i in range(12)]
        )
        assert leidos == 10
        assert set(motivos) == {"s10.pdf", "s11.pdf"}
        assert "máximo 10" in motivos["s10.pdf"]

    def test_el_aviso_sale_en_revisado(self, entrar, db_session):
        r = entrar().post(
            "/analizar",
            data=_datos(),
            files=[("archivos", ("soporte.pdf", b"PK\x03\x04 no soy un pdf", "application/pdf"))],
        )
        assert r.status_code == 200, r.text
        avisos = " ".join(r.json().get("correcciones") or [])
        assert "No se leyó «soporte.pdf», que usted subió: no es un PDF" in avisos

    def test_sin_archivos_no_hay_aviso(self, entrar, db_session):
        r = entrar().post("/analizar", data=_datos())
        assert r.status_code == 200, r.text
        assert "No se leyó" not in " ".join(r.json().get("correcciones") or [])


# ─── 9 y 15 · Lo que el motor lee del correo y del recuadro ───────────────


class TestLoQueLeeDelCorreoYDelRecuadro:
    def test_el_recuadro_trae_todos_los_codigos(self, entrar):
        r = entrar().post("/analizar/preview", json={"texto": TEXTO_2C})
        assert r.status_code == 200, r.text
        assert r.json()["codigo"] == "TA0801"
        assert r.json()["codigos"] == ["TA0801", "SO0801"]

    def test_con_un_solo_codigo_la_lista_trae_ese(self, entrar):
        r = entrar().post("/analizar/preview", json={"texto": TEXTO})
        assert r.json()["codigos"] == ["AU0601"]

    def test_un_numero_de_factura_no_es_un_cups(self, entrar):
        """«Factura 991012» salía como «CUPS 991012»."""
        texto = "TA0201 Factura 991012 valor objetado $ 25.000 diferencia en la tarifa"
        assert entrar().post("/analizar/preview", json={"texto": texto}).json()["cups"] == ""

    def test_el_cups_de_verdad_se_sigue_leyendo(self, entrar):
        texto = (
            "TA0201 FACTURA N° 991012 - 890201 - CONSULTA DE PRIMERA VEZ - Valor objetado: $ 25.000"
        )
        assert entrar().post("/analizar/preview", json={"texto": texto}).json()["cups"] == "890201"

    @pytest.mark.parametrize(
        "correo,factura,radicado",
        [
            (
                "Factura: HUS0000996003. Radicado: GLS-2026-00123.",
                "HUS0000996003",
                "GLS-2026-00123",
            ),
            (
                "El área de facturación informa: factura No. HUS0000996003, radicado N° 2026-00123",
                "HUS0000996003",
                "2026-00123",
            ),
            ("La glosa de la FV-12345 fue radicada ante la entidad el 05/11/2026", "12345", ""),
            ("Sin número: solo se habla de facturación y de radicación", "", ""),
        ],
    )
    def test_la_factura_y_el_radicado_del_correo(self, entrar, correo, factura, radicado):
        """Tienen que traer una cifra, y al radicado no se le quita el «GLS-»."""
        r = entrar().post("/analizar/extraer-correo", json={"texto_correo": correo + " COOSALUD"})
        assert r.status_code == 200, r.text
        assert r.json()["numero_factura"] == factura
        assert r.json()["numero_radicado"] == radicado
