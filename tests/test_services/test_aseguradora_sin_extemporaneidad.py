"""A una aseguradora o ARL nunca se le alega extemporaneidad (MG-30).

30-11-2026. Yesid subió al motor la glosa #9445 de SEGUROS COMERCIALES BOLIVAR
S.A. (SOAT) a la factura HUS0000220099: radicada el 19/12/2023 y recibida el
10/11/2026. Salió con el texto fijo de extemporánea, «EXTEMPORÁNEA (724 DÍAS
HÁBILES - LÍMITE: 20)», el código RE9502 y «NO LISTO PARA RADICAR». Él:

    «RECORDAR LA REGLA QUE TENIAMOS QUE PARA ASEGURADORAS NO APLICABA
    EXTEMPORANEADAD DEBEN SALIR COMO TEXTO NORMAL»

Quién cuenta como aseguradora es la misma lista de las ratificadas (DS-13):
compañías de seguros y ARL (lo propuso Claude). La regla se aplica en los seis
lugares que deciden o revisan la extemporaneidad: «Analizar», la importación del
libro de recepción, el texto fijo en lote, el revisor del dictamen, el aviso de
dictamen viejo y la validación antes de radicar.

Contra el código de antes fallaban once (comprobado el 30-11): las dos EPS con
nombre de aseguradora, la de Bolívar y la ARL guardada como «SURA EPS» en el
texto fijo en lote, los dos revisores, las dos de «Analizar», la importación y
las dos cuentas de días. Las demás son de control: lo que no debía cambiar (las
EPS, el Dispensario, la marca del técnico).
"""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services.glosa_service import _ratificada_va_al_analisis, es_aseguradora_o_arl
from app.services.texto_fijo_detector import (
    clasificar_texto_fijo,
    no_se_le_alega_extemporaneidad,
)

BOLIVAR = "SEGUROS COMERCIALES BOLIVAR S.A. SOAT UVB"
BOLIVAR_GUARDADA = "SEGUROS COMERCIALES BOLIVAR S.A. SOAT - UVT"


# ─── Quién es aseguradora ─────────────────────────────────────────────────


class TestQuienEsAseguradora:
    @pytest.mark.parametrize(
        "nombre",
        [
            BOLIVAR,
            BOLIVAR_GUARDADA,
            "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB",
            "LA PREVISORA S A COMPAÑIA DE SEGUROS SOAT UVB",
            "AXA COLPATRIA SEGUROS S.A.",
            "POSITIVA COMPAÑIA DE SEGUROS S.A.",
            "U220371 - SEGUROS DE VIDA SURAMERICANA S.A.   ARL",
            "SEGUROS GENERALES SURAMERICANA S. A. SOAT UVB",
        ],
    )
    def test_companias_de_seguros_y_arl(self, nombre):
        assert es_aseguradora_o_arl(nombre), nombre

    @pytest.mark.parametrize(
        "nombre",
        [
            "FAMISANAR EPS",
            "C220018 - NUEVA E.P.S. S.A. - SUBSIDIADO",
            "C260043 - ENTIDAD PROMOTORA DE SALUD FAMISANAR S A S CONTRIBUTIVO",
            "COOSALUD EPS",
            "SALUD TOTAL",
            "SURA EPS",
        ],
    )
    def test_las_eps_no(self, nombre):
        assert not es_aseguradora_o_arl(nombre), nombre

    @pytest.mark.parametrize("nombre", ["EPS SURAMERICANA S.A.", "SALUD BOLIVAR EPS SAS"])
    def test_una_eps_con_nombre_de_aseguradora_sigue_siendo_eps(self, nombre):
        """SURAMERICANA y BOLIVAR están en la lista. Antes del 30-11 estas dos
        EPS contaban como aseguradoras: perdían la extemporaneidad y su
        ratificada se iba al análisis."""
        assert not es_aseguradora_o_arl(nombre)
        assert not _ratificada_va_al_analisis(nombre)

    @pytest.mark.parametrize(
        "nombre",
        [
            "ASOCIACION MUTUAL SER EMPRESA SOLIDARIA DE SALUD ESS",
            "ASOCIACION MUTUAL EMPRESA SOLIDARIA DE SALUD DE NARIÑO E.S.S. EMSSANAR E.S.S.",
        ],
    )
    def test_una_empresa_solidaria_de_salud_es_eps(self, nombre):
        """30-11-2026, la lista de la base del PC: dos glosas de MUTUAL SER EPS
        salieron entre las 41 de aseguradoras. Su razón social lleva SOLIDARIA,
        la palabra de Aseguradora Solidaria. Una ESS es una EPS del régimen
        subsidiado: se le alega la extemporaneidad como a cualquier EPS."""
        assert not es_aseguradora_o_arl(nombre)
        assert not es_aseguradora_o_arl("MUTUAL SER EPS", nombre)
        assert not _ratificada_va_al_analisis(nombre)

    def test_aseguradora_solidaria_sigue_siendo_aseguradora(self):
        for nombre in (
            "ASEGURADORA SOLIDARIA DE COLOMBIA",
            "ASEGURADORA SOLIDARIA SOAT UVB",
            "ASEGURADORA SOLIDARIA SEGUROS",
        ):
            assert es_aseguradora_o_arl(nombre), nombre

    @pytest.mark.parametrize(
        "nombre",
        [
            "U220311 - DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA",
            "FOMAG - FIDUPREVISORA",
            "REGIONAL DE ASEGURAMIENTO EN SALUD N°5 POLICIA NACIONAL",
        ],
    )
    def test_el_dispensario_el_magisterio_y_la_policia_no(self, nombre):
        assert not es_aseguradora_o_arl(nombre), nombre

    def test_basta_con_que_uno_de_los_nombres_lo_sea(self):
        """Una ARL importada antes del 17-11 pudo quedar guardada como «SURA
        EPS»; el tercero de la factura dice quién es."""
        assert es_aseguradora_o_arl("SURA EPS", "U220371 - SEGUROS DE VIDA SURAMERICANA S.A. ARL")
        assert not es_aseguradora_o_arl("", None)
        assert not es_aseguradora_o_arl()


# ─── El texto fijo en lote ────────────────────────────────────────────────


def _glosa(**kw):
    base = dict(
        id=1,
        eps="COOSALUD EPS",
        tercero_nombre="",
        factura="HUS0000220099",
        estado="PENDIENTE",
        workflow_state="RADICADA",
        radicado_info="",
        referencia="",
        nota_workflow="",
        tipo_glosa_excel="",
        observacion_tecnico="",
        dias_radicacion_dgh=706,
        fecha_radicacion_factura=None,
        fecha_documento_dgh=None,
        fecha_recepcion=None,
        dictamen="",
        modelo_ia="",
        codigo_respuesta=None,
        decision_eps=None,
        fecha_decision_eps=None,
        etapa="",
        etapa_recepcion="",
    )
    base.update(kw)
    return SimpleNamespace(**base)


class TestElTextoFijoEnLote:
    def test_la_de_bolivar_no_va_con_el_texto_de_extemporanea(self):
        """El libro del 17-11 la traía con 706 días: «⚡ Preparar el día» le
        habría puesto el texto fijo de extemporánea y RE9502."""
        g = _glosa(eps=BOLIVAR_GUARDADA)
        assert clasificar_texto_fijo(g) is None
        assert no_se_le_alega_extemporaneidad(g)

    def test_una_eps_con_706_dias_sigue_siendo_extemporanea(self):
        clase = clasificar_texto_fijo(_glosa(eps="COOSALUD EPS"))
        assert clase is not None and clase["tipo"] == "EXTEMPORANEA"

    def test_el_dispensario_sigue_siendo_extemporaneo(self):
        clase = clasificar_texto_fijo(_glosa(eps="DISPENSARIO MEDICO BUCARAMANGA"))
        assert clase is not None and clase["tipo"] == "EXTEMPORANEA"

    def test_la_arl_guardada_como_sura_eps_se_reconoce_por_el_tercero(self):
        g = _glosa(eps="SURA EPS", tercero_nombre="SEGUROS DE VIDA SURAMERICANA S.A. ARL")
        assert clasificar_texto_fijo(g) is None

    def test_mutual_ser_con_su_razon_social_sigue_siendo_extemporanea(self):
        """El caso de la lista del PC: la entidad guardada es «MUTUAL SER EPS» y
        el tercero de la factura, su razón social completa."""
        g = _glosa(
            eps="MUTUAL SER EPS",
            tercero_nombre="ASOCIACION MUTUAL SER EMPRESA SOLIDARIA DE SALUD ESS",
        )
        assert not no_se_le_alega_extemporaneidad(g)
        clase = clasificar_texto_fijo(g)
        assert clase is not None and clase["tipo"] == "EXTEMPORANEA"

    def test_la_marca_del_tecnico_sigue_valiendo(self):
        g = _glosa(observacion_tecnico="NO APLICAR EXTEMPORANEIDAD - FOMAG")
        assert no_se_le_alega_extemporaneidad(g)
        assert clasificar_texto_fijo(g) is None


# ─── El revisor del dictamen y el aviso de dictamen viejo ─────────────────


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


_TEXTO_NORMAL = (
    "<p>ESE HUS NO ACEPTA LA GLOSA FA0101 A LA FACTURA HUS0000220099. LA NOTA "
    "CRÉDITO 258828 ES DE SANEAMIENTO DE CARTERA, NO UNA ACEPTACIÓN DE GLOSA. SE "
    "SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA Y EL PAGO DE $54.825.</p>"
)


def _registro(eps: str) -> GlosaRecord:
    return GlosaRecord(
        eps=eps,
        factura="HUS0000220099",
        codigo_glosa="FA0101",
        codigo_respuesta="RE9901",
        valor_objetado=54825.0,
        dias_radicacion_dgh=706,
        dictamen=_TEXTO_NORMAL,
        estado="BORRADOR",
    )


class TestLosRevisores:
    def test_el_aviso_de_dictamen_viejo_no_le_pide_el_texto_de_extemporanea(self, db_session):
        from app.services.dictamen_stale import motivo_stale

        motivo = motivo_stale(_registro(BOLIVAR_GUARDADA), db_session)
        assert not motivo or "extemporánea" not in motivo.lower()

    def test_a_una_eps_si_se_lo_pide(self, db_session):
        from app.services.dictamen_stale import motivo_stale

        motivo = motivo_stale(_registro("COOSALUD EPS"), db_session)
        assert motivo and "extemporánea" in motivo.lower()

    def test_el_revisor_no_marca_extemporanea_sin_texto_canonico(self, db_session):
        from app.services.auditor_dictamen import auditar_dictamen

        titulos = [
            h["titulo"] for h in auditar_dictamen(_registro(BOLIVAR), db_session)["hallazgos"]
        ]
        assert "Extemporánea sin texto canónico" not in titulos

    def test_a_una_eps_si_la_marca(self, db_session):
        from app.services.auditor_dictamen import auditar_dictamen

        titulos = [
            h["titulo"]
            for h in auditar_dictamen(_registro("COOSALUD EPS"), db_session)["hallazgos"]
        ]
        assert "Extemporánea sin texto canónico" in titulos


# ─── «Analizar glosa», con el caso real ───────────────────────────────────

TEXTO_BOLIVAR = (
    "FA0101 - FACTURACION - FACTURA EXCEDE LOS TOPES AUTORIZADOS. - Valor objetado: "
    "$ 54.825 - Mediante NC 258828 la IPS acepta glosa parcial a la factura "
    "HUS0000220099 por valor de 9.675, se aplica, se reitera excedente bajo el mismo "
    "concepto, no cubierto por auditoria de campo además reclamo prescrito."
)
ARGUMENTO = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 A LA FACTURA HUS0000220099. LA NOTA CRÉDITO "
    "258828 ES DE SANEAMIENTO DE CARTERA Y NO UNA ACEPTACIÓN DE GLOSA. SE SOLICITA EL "
    "LEVANTAMIENTO TOTAL DE LA GLOSA Y EL PAGO DE $54.825."
)


@pytest.fixture
def analizar(db_session, monkeypatch):
    """`analizar(eps)` corre «Analizar glosa» con las fechas de la #9445 y la IA
    reemplazada por un texto fijo. Devuelve la respuesta y los avisos que
    recibió la IA (vacío si no se la llamó)."""
    from app.api.deps import get_auditor_o_superior, get_usuario_actual
    from app.api.routers import analizar as am
    import app.api.routers.glosas as glosas_mod
    from app.main import app
    from app.services import resultados_analisis as res
    from app.services.glosa_service import GlosaService

    prompts: list[str] = []

    async def _ia(self, system, user, eps="", codigo="", **kw):
        prompts.append(user)
        return (f"<argumento>{ARGUMENTO}</argumento>", "prueba/fija")

    async def _sin_cupo():
        return None

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    res._vaciar_para_pruebas()
    usuario = UsuarioRecord(
        id=7, email="gestor.prueba@ejemplo.test", nombre="Gestor De Prueba", rol="AUDITOR", activo=1
    )
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
    app.dependency_overrides[glosas_mod._consumir_cupo_ia] = _sin_cupo
    app.dependency_overrides[am.get_glosa_service] = lambda: GlosaService(
        groq_api_key=None, anthropic_api_key=None
    )
    cliente = TestClient(app)
    cliente.__enter__()

    def _analizar(eps: str):
        prompts.clear()
        r = cliente.post(
            "/analizar",
            data=dict(
                eps=eps,
                etapa="RESPUESTA",
                valor_aceptado="0",
                tabla_excel=TEXTO_BOLIVAR,
                numero_factura="HUS0000220099",
                modo_respuesta="defender",
                fecha_radicacion="2023-12-19",
                fecha_recepcion="2026-11-10",
            ),
        )
        assert r.status_code == 200, r.text
        return r.json(), list(prompts)

    yield _analizar
    cliente.__exit__(None, None, None)
    app.dependency_overrides.clear()
    res._vaciar_para_pruebas()


def _guardada(db_session) -> GlosaRecord:
    db_session.expire_all()
    (g,) = db_session.query(GlosaRecord).all()
    return g


class TestAnalizarGlosa:
    def test_la_9445_de_bolivar_sale_como_texto_normal(self, analizar, db_session):
        d, prompts = analizar(BOLIVAR)
        assert d["mensaje_tiempo"] == (
            "ASEGURADORA: NO SE LE ALEGA EXTEMPORANEIDAD (707 DÍAS HÁBILES)"
        )
        assert "NO ACEPTA GLOSA EXTEMPORANEA" not in d["dictamen"].upper()
        g = _guardada(db_session)
        assert g.codigo_respuesta != "RE9502"
        assert g.estado != "EXTEMPORANEA"
        # La escribió la IA, y sin los días: con ellos hablaría de plazos.
        assert prompts, "la glosa de una aseguradora tiene que ir al análisis"
        assert "Tiempo transcurrido: Sin datos de fechas" in prompts[0]

    def test_la_misma_glosa_de_una_eps_sigue_siendo_extemporanea(self, analizar, db_session):
        d, _ = analizar("COOSALUD EPS")
        assert d["mensaje_tiempo"].startswith("EXTEMPORÁNEA (707 DÍAS HÁBILES")
        assert _guardada(db_session).codigo_respuesta == "RE9502"
        # El número va escrito en el oficio que recibe la entidad.
        assert "724" not in d["dictamen"]


# ─── La importación del libro de recepción ────────────────────────────────


_ENCABEZADOS = [
    "GESTOR",
    "FECHA DE ENTREGA",
    "FECHA RADICACION",
    "FECHA DOCUMENTO DGH",
    "FECHA RECEPCION",
    "ENTIDAD",
    "FACTURA",
    "CONSECUTIVO DGH",
    "VALOR GLOSA",
    "VENCE",
]


def _libro(filas) -> bytes:
    from io import BytesIO

    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    ws.append(_ENCABEZADOS)
    for f in filas:
        ws.append(f)
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def _fila(entidad: str, factura: str, consecutivo: str) -> list:
    # Las fechas del libro del 17-11 para la HUS0000220099: radicada el
    # 19/12/2023, documento del DGH y recepción del 10/11/2026.
    return [
        "GESTOR PRUEBA",
        "17/11/2026",
        "19/12/2023",
        "10/11/2026",
        "10/11/2026",
        entidad,
        factura,
        consecutivo,
        "54825",
        "01/12/2026",
    ]


class TestLaImportacion:
    def test_la_de_bolivar_entra_para_el_motor_y_la_de_una_eps_extemporanea(self, db_session):
        from app.services.recepcion_service import RecepcionService

        resumen = RecepcionService(db_session).procesar_excel(
            _libro(
                [
                    _fila(
                        "U220087 - SEGUROS COMERCIALES BOLIVAR S.A. SOAT UVB",
                        "HUS0000220099",
                        "198354",
                    ),
                    _fila("C220018 - NUEVA E.P.S. S.A. - SUBSIDIADO", "HUS0000220100", "198355"),
                ]
            )
        )
        assert resumen.creadas == 2, resumen.errores
        por_factura = {g.factura: g for g in db_session.query(GlosaRecord).all()}
        bolivar, eps = por_factura["HUS0000220099"], por_factura["HUS0000220100"]
        assert bolivar.estado == "RADICADA"
        assert "EXTEMPOR" not in (bolivar.dictamen or "").upper()
        assert eps.estado == "EXTEMPORANEA"
        assert resumen.extemporaneas == 1


# ─── Los días del caso real ───────────────────────────────────────────────


class TestLosDiasDelCasoReal:
    """El 30-11 «Analizar» mostró 724 días hábiles del 19/12/2023 al 10/11/2026.
    Son 707: la lista fija de festivos (`FERIADOS_CO`) solo trae de 2025 a
    2028, y los 17 festivos de entre semana del 25/12/2023 y de 2024 se
    contaban como hábiles. El texto fijo en lote ya contaba con el calendario
    calculado; ahora «Analizar» y la importación también."""

    def test_el_calendario_calculado(self):
        from app.services.festivos_colombia import dias_habiles_entre

        assert (
            dias_habiles_entre(datetime(2023, 12, 19).date(), datetime(2026, 11, 10).date()) == 707
        )

    def test_analizar_cuenta_igual(self):
        from app.services.glosa_service import GlosaService

        svc = GlosaService(groq_api_key=None, anthropic_api_key=None)
        assert svc._calcular_dias_habiles("2023-12-19", "2026-11-10") == 707
        # Dentro de 2025-2028 la cuenta no cambia (la lista y el calendario
        # coinciden): el viernes 09-10-2026 al lunes 09-11-2026 son 19.
        assert svc._calcular_dias_habiles("2026-10-09", "2026-11-09") == 19
        assert svc._calcular_dias_habiles("2026-11-10", "2026-11-10") == 0
        assert svc._calcular_dias_habiles("2026-11-10", "2026-11-01") == 0
        assert svc._calcular_dias_habiles("19/12/2023", "2026-11-10") is None

    def test_la_importacion_cuenta_igual(self):
        from app.services.recepcion_service import _dias_habiles

        assert _dias_habiles(datetime(2023, 12, 19), datetime(2026, 11, 10)) == 707
        assert _dias_habiles(datetime(2026, 10, 9), datetime(2026, 11, 9)) == 19
        assert _dias_habiles(datetime(2026, 11, 10), datetime(2026, 11, 1)) == 0
