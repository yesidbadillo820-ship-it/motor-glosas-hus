"""Lo que mostró la repetición de las glosas grabadas del 07-10-2026, y dos decisiones.

Yesid repitió en el PC, sin IA, las 205 glosas reales grabadas desde el 01-10
(`tools\\REPETIR_GLOSAS_GRABADAS.cmd`). Salieron dos defectos del motor:

1. #226 (Dispensario, TA0801): el párrafo del «acuerdo de voluntades» entraba
   en el lugar de la petición y se llevaba la comilla que cerraba la cita de la
   oración anterior («…SOAT VIGENTE.” EN ESE ORDEN DE IDEAS…»). La cita quedaba
   abierta, la red de comillas sin pareja la borraba y el revisor de citas
   dejaba de ver una cláusula inventada.
2. 146 de los 150 bloqueos nuevos eran «falta la fecha del servicio», 143 de
   ellos del Dispensario. La importación masiva recibe las fechas del lote y no
   se las pasaba al motor: cada fila se analizaba sin fecha.

Y dos decisiones de Yesid del mismo día:

3. La cita falsa ya no se vuelve paráfrasis: queda NO LISTO (la prueba de
   punta a punta está en `test_estres_ronda2_fixes.py`).
4. La ratificación de una glosa de tarifa trae la cuenta del motor: el texto
   fijo salía siempre NO LISTO (N20 de la batería nueva).
"""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

# ── 1. La comilla de cierre se queda con su oración ───────────────────────

# La forma del #226, sin datos del paciente.
ANTES_DE_LA_PETICION = (
    "EL ARTÍCULO 57 DE LA LEY 1438 DE 2011 DISPONE EL PLAZO DE DIEZ (10) DÍAS HÁBILES PARA LA "
    "RESPUESTA A REQUERIMIENTOS DE GLOSAS. “EL CONTRATO ESTABLECE QUE LA TARIFA APLICABLE SERÁ "
    "LA CONTENIDA EN EL MANUAL TARIFARIO SOAT VIGENTE.” EN ESE ORDEN DE IDEAS, SE SOLICITA "
    "RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA Y EL RECONOCIMIENTO INTEGRO."
)


class TestElParrafoDelAcuerdoNoSeComeLaComilla:
    def test_la_cita_sigue_cerrada(self):
        from app.services.acuerdo_de_voluntades import con_el_parrafo

        salida = con_el_parrafo(ANTES_DE_LA_PETICION)
        assert "SOAT VIGENTE.” " in salida
        assert salida.count("“") == salida.count("”") == 1

    def test_la_peticion_vieja_se_cambia_por_la_del_area(self):
        from app.services.acuerdo_de_voluntades import TEXTO, con_el_parrafo

        salida = con_el_parrafo(ANTES_DE_LA_PETICION)
        assert "EN ESE ORDEN DE IDEAS" not in salida
        assert salida.endswith(TEXTO)

    def test_y_el_revisor_de_citas_la_sigue_viendo(self):
        from app.services.acuerdo_de_voluntades import con_el_parrafo
        from app.services.citation_verifier import verificar_citas

        r = verificar_citas(con_el_parrafo(ANTES_DE_LA_PETICION).upper(), eps="DISPENSARIO MEDICO")
        assert any(
            i["tipo"] == "CITA_LITERAL_FALSA" and "EL CONTRATO ESTABLECE" in i["cita"]
            for i in r["issues"]
        )

    def test_tambien_un_parentesis(self):
        from app.services.acuerdo_de_voluntades import con_el_parrafo

        salida = con_el_parrafo(
            "SE APORTA LA LIQUIDACIÓN (VER EL ANEXO 1.) EN ESE ORDEN DE IDEAS, SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA."
        )
        assert "(VER EL ANEXO 1.) " in salida


# ── 2. Las fechas del lote le llegan al motor ─────────────────────────────

FILA = (
    "DISPENSARIO MEDICO\tHUS0000999701\t16.209\tTA0201\tMAYOR VALOR\t890302\t"
    "CONSULTA DE CONTROL\tse liquida a la tarifa del contrato"
)


@pytest.fixture
def base_en_memoria():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.database import Base

    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    sesiones = sessionmaker(bind=motor)
    try:
        yield sesiones
    finally:
        motor.dispose()


class TestLasFechasDelLote:
    def test_el_lote_las_pone_en_cada_fila(self, base_en_memoria, monkeypatch):
        import app.api.routers.glosas as rg
        from fastapi.testclient import TestClient

        from app.api.deps import get_auditor_o_superior, get_coordinador_o_admin_no_gestor
        from app.database import get_db
        from app.main import app
        from app.models.db import UsuarioRecord

        filas: list[dict] = []

        async def _fila(fila_data, *a, **k):
            filas.append(dict(fila_data))

        monkeypatch.setattr(rg, "_procesar_fila_en_background", _fila)
        sesion = base_en_memoria()
        # Desde el 20-11-2026 (PN-63) la Importación masiva es de coordinación.
        usuario = UsuarioRecord(
            id=1, email="prueba@prueba.local", nombre="P", rol="COORDINADOR", activo=1
        )
        app.dependency_overrides[get_db] = lambda: iter([sesion]).__next__()
        app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
        app.dependency_overrides[get_coordinador_o_admin_no_gestor] = lambda: usuario
        try:
            with TestClient(app) as cliente:
                r = cliente.post(
                    "/glosas/importar-masiva",
                    json={
                        "texto_excel": FILA,
                        "eps": "DISPENSARIO MEDICO",
                        "fecha_radicacion": "2026-09-15",
                        "fecha_recepcion": "2026-10-01",
                    },
                )
        finally:
            app.dependency_overrides.clear()
            sesion.close()
        assert r.status_code == 200, r.text
        assert len(filas) == 1
        assert filas[0]["fecha_radicacion"] == "2026-09-15"
        assert filas[0]["fecha_recepcion"] == "2026-10-01"

    @pytest.mark.asyncio
    async def test_y_la_fila_se_analiza_y_se_guarda_con_ellas(self, base_en_memoria, monkeypatch):
        import app.api.routers.glosas as rg
        import app.services.tarifa_lookup_service as tls
        from app.models.db import GlosaRecord

        recibido: list = []

        class _Servicio:
            def __init__(self, **k):
                pass

            async def analizar(self, data, *a, **k):
                recibido.append(data)
                return SimpleNamespace(
                    codigo_glosa="TA0201",
                    dictamen="<p>ESCRITO</p>",
                    dias_restantes=10,
                    modelo_ia="stub",
                    score=50.0,
                )

        monkeypatch.setattr(rg, "GlosaService", _Servicio)
        monkeypatch.setattr(rg, "SessionLocal", base_en_memoria)
        monkeypatch.setattr(tls, "pre_lookup_tarifa", lambda **k: None)
        fila = rg._parsear_filas_excel(FILA)[0]
        fila["fecha_radicacion"] = "2026-09-15"
        fila["fecha_recepcion"] = "2026-10-01"

        await rg._procesar_fila_en_background(fila, "BATCH-prueba", "prueba", "DISPENSARIO MEDICO")

        assert [(d.fecha_radicacion, d.fecha_recepcion) for d in recibido] == [
            (date(2026, 9, 15), date(2026, 10, 1))
        ]
        sesion = base_en_memoria()
        try:
            glosa = sesion.query(GlosaRecord).one()
            assert glosa.fecha_recepcion is not None
            assert glosa.fecha_recepcion.date() == date(2026, 10, 1)
        finally:
            sesion.close()

    @pytest.mark.asyncio
    async def test_sin_fechas_en_el_lote_sigue_como_antes(self, base_en_memoria, monkeypatch):
        import app.api.routers.glosas as rg
        import app.services.tarifa_lookup_service as tls

        recibido: list = []

        class _Servicio:
            def __init__(self, **k):
                pass

            async def analizar(self, data, *a, **k):
                recibido.append(data)
                return SimpleNamespace(
                    codigo_glosa="TA0201",
                    dictamen="<p>X</p>",
                    dias_restantes=0,
                    modelo_ia="stub",
                    score=0.0,
                )

        monkeypatch.setattr(rg, "GlosaService", _Servicio)
        monkeypatch.setattr(rg, "SessionLocal", base_en_memoria)
        monkeypatch.setattr(tls, "pre_lookup_tarifa", lambda **k: None)
        await rg._procesar_fila_en_background(
            rg._parsear_filas_excel(FILA)[0], "BATCH-prueba", "prueba", "DISPENSARIO MEDICO"
        )
        assert [(d.fecha_radicacion, d.fecha_recepcion) for d in recibido] == [(None, None)]


# ── 4. La ratificación de tarifa trae la cuenta del motor ─────────────────

# N20 de la batería nueva, con la creatinina del anexo de COOSALUD.
RATIFICADA_TA = (
    "TA0201 - SE RATIFICA LA GLOSA: LA TARIFA APLICADA CORRESPONDE AL CONTRATO VIGENTE Y SE CITA "
    "A CONCILIACION - CUPS 903895 - CREATININA EN SUERO - VALOR OBJETADO: $ 6.300"
)


def _info() -> dict:
    """Una tarifa de valor fijo del anexo de COOSALUD (la de las pruebas del 30-09).

    Es del contrato del contributivo (68001C00060340-24): desde la malla del
    18-11-2026 los dos contratos de COOSALUD rigen en septiembre, y el motor solo
    hace la cuenta con el del régimen que diga el nombre. Por eso estas pruebas van a
    «COOSALUD CONTRIBUTIVO» (30-11-2026)."""
    return {
        "encontrada": True,
        "tarifa_verificada": True,
        "facturado_asumido": False,
        "valor_facturado": 0.0,
        "valor_reconocido": 0.0,
        "valor_pactado_calc": 17000.0,
        "tarifa": {
            "codigo_cups": "903895",
            "descripcion": "CREATININA EN SUERO",
            "contrato_numero": "68001C00060340-24",
            "valor_pactado": 17000.0,
            "tipo_tarifa": "VALOR_FIJO",
            "fuente_archivo": "coosalud_anexo1.xlsx",
            "vigencia_desde": "2024-05-01",
            "vigencia_hasta": "2027-04-30",
        },
    }


class TestLaRatificacionConLaCuenta:
    def test_trae_la_cuenta_antes_de_pedir_la_conciliacion(self):
        from app.services.glosa_service import TEXTO_RATIFICADA, _ratificacion_con_la_cuenta

        texto = _ratificacion_con_la_cuenta(
            RATIFICADA_TA,
            "TA0201",
            eps="COOSALUD CONTRIBUTIVO",
            fecha_servicio=date(2026, 9, 15),
            info_tarifa=_info(),
            valor_objetado="$ 6.300",
        )
        assert texto != TEXTO_RATIFICADA
        assert texto.startswith("ESE HUS NO ACEPTA GLOSA RATIFICADA; SE MANTIENE LA RESPUESTA")
        assert "$ 17.000" in texto
        assert texto.index("EN CUANTO A LA OBJECIÓN TARIFARIA") < texto.index(
            "SE SOLICITA LA PROGRAMACIÓN"
        )
        # 09-10-2026: la NOTA del silencio positivo se quitó (aprobado por Yesid).
        assert texto.endswith("CARRERA 33 NO. 28-126.")

    def test_el_freno_de_la_cuenta_ya_no_la_para(self):
        from app.services.glosa_service import (
            _la_liquidacion_calculada_no_aparece,
            _ratificacion_con_la_cuenta,
        )

        texto = _ratificacion_con_la_cuenta(
            RATIFICADA_TA,
            "TA0201",
            eps="COOSALUD CONTRIBUTIVO",
            fecha_servicio=date(2026, 9, 15),
            info_tarifa=_info(),
            valor_objetado="$ 6.300",
        )
        assert _la_liquidacion_calculada_no_aparece(texto, RATIFICADA_TA, "TA0201") == ""

    @pytest.mark.parametrize(
        "cambios",
        [
            {"fecha_servicio": None},  # sin la fecha del servicio no hay cuenta comprobada
            {"info_tarifa": None},  # sin el anexo, tampoco
            {"codigo": "SO0201"},  # solo en tarifas
        ],
        ids=["sin-fecha", "sin-anexo", "otra-causal"],
    )
    def test_sin_cuenta_comprobada_queda_el_texto_del_area(self, cambios):
        from app.services.glosa_service import TEXTO_RATIFICADA, _ratificacion_con_la_cuenta

        datos = {
            "codigo": "TA0201",
            "fecha_servicio": date(2026, 9, 15),
            "info_tarifa": _info(),
        }
        datos.update(cambios)
        texto = _ratificacion_con_la_cuenta(
            RATIFICADA_TA,
            datos["codigo"],
            eps="COOSALUD CONTRIBUTIVO",
            fecha_servicio=datos["fecha_servicio"],
            info_tarifa=datos["info_tarifa"],
            valor_objetado="$ 6.300",
        )
        assert texto == TEXTO_RATIFICADA


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


@pytest.mark.asyncio
async def test_el_motor_completo_ya_no_la_frena_por_la_cuenta(monkeypatch):
    """La ratificación de tarifa sale con la cuenta, sin llamar a la IA, y sin el
    bloqueo «el motor liquidó el CUPS y el escrito no exhibe ninguna de esas
    cifras» que la dejaba siempre NO LISTO (N20)."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    llamadas: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append(user)
        return "<argumento>NO DEBERÍA LLAMARSE</argumento>", "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps="COOSALUD CONTRIBUTIVO",
        etapa="RATIFICACION",
        tabla_excel=RATIFICADA_TA,
        valor_aceptado="0",
        numero_factura="HUS0000999920",
        fecha_radicacion="2026-09-15",
    )
    r = await gs.GlosaService(groq_api_key=None).analizar(
        data, contratos_db={}, info_tarifa=_info()
    )
    escrito = gs._solo_texto_argumento(r.dictamen)
    assert llamadas == []
    assert "$ 17.000" in escrito
    motivos = gs._bloqueos_para_radicar(r.dictamen, r.verificacion_citas)
    assert "El motor liquidó el CUPS y el escrito no exhibe ninguna de esas cifras" not in motivos
