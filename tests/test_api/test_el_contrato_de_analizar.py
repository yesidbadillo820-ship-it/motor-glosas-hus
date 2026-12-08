"""El contrato de «analizar» no cambia sin que se note (Fase 1.2 de la auditoría, 07-12-2026).

Yesid auditó el motor el 07-12-2026 (`docs/AUDITORIA_DEL_MOTOR_07122026.md`). El punto 1.2
de su plan: «Congelar lo que entra y lo que sale de analizar en una estructura explícita»,
y se comprueba así: «Cualquier cambio de contrato rompe una prueba, no producción».

Esta prueba compara el contrato de hoy con el guardado en
`tests/golden/contrato_de_analizar.json`, en sus dos partes (las explica
`tools/contrato_de_analizar.py`):

- lo declarado en el código: el formulario de las dos rutas de «analizar», `GlosaInput`,
  la firma de `GlosaService.analizar` y `GlosaResult`;
- la forma de la respuesta de verdad, en siete análisis de ensayo, con la IA reemplazada
  por un texto fijo.

Comprueba también lo que el contrato guardado no ve por sí solo: que cada campo que la
pantalla le manda a «Analizar» lo reciba la ruta. FastAPI no da error con un campo que no
conoce: lo bota, y el análisis sale como si el gestor no lo hubiera escrito.

Los análisis de ensayo no tocan nada del equipo donde corren. La carpeta de soportes del
hospital (`config/soportes_root.txt`, en el PC) se cambia por una vacía, y van apagadas las
banderas que cambian el camino del análisis: el quality gate y los campos estructurados.
Así la forma sale igual en el contenedor y en el PC.

Cuando el cambio es a propósito: `python tools/contrato_de_analizar.py --grabar`.
"""

from __future__ import annotations

import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Optional

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import UsuarioRecord

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import contrato_de_analizar as cda  # noqa: E402

GRABAR = os.environ.get(cda.VARIABLE_PARA_GRABAR) == "1"

# Las banderas que cambian el camino del análisis, y con él la forma de la respuesta. En la
# prueba van apagadas, como vienen en el código, aunque el equipo las tenga encendidas.
BANDERAS_APAGADAS = (
    "QUALITY_GATE_ENABLED",
    "GLOSA_CAMPOS_ESTRUCTURADOS",
    "GLOSA_MULTIMODAL_AUTO",
    "GLOSA_AUDITOR_FORENSE_PREPASS",
)

_TEXTO_TA = "TA0801 - TARIFA - CUPS 890201 - CONSULTA - Valor objetado: $ 96.000"

# Los análisis de ensayo. Cada uno pasa por un camino distinto del motor: la IA, el texto
# fijo de aceptar, la aceptación parcial, la auditoría previa, sin factura. Las facturas
# son inventadas (HUS0000999…): no existen en ningún servidor.
CASOS: dict[str, dict[str, Any]] = {
    "una tarifa que se defiende": dict(
        eps="COOSALUD",
        etapa="RESPUESTA",
        valor_aceptado="0",
        tabla_excel=_TEXTO_TA,
        numero_factura="HUS0000999201",
        modo_respuesta="defender",
    ),
    "un soporte que se defiende": dict(
        eps="FAMISANAR",
        etapa="INICIAL",
        valor_aceptado="0",
        tabla_excel="SO0101 - FALTA EPICRISIS - Valor objetado: $ 250.000",
        numero_factura="HUS0000999202",
        modo_respuesta="defender",
    ),
    "una tarifa que se acepta entera": dict(
        eps="COOSALUD",
        etapa="RESPUESTA",
        valor_aceptado="0",
        tabla_excel=_TEXTO_TA,
        numero_factura="HUS0000999203",
        modo_respuesta="aceptar_total",
    ),
    "una tarifa que se acepta en parte": dict(
        eps="COOSALUD",
        etapa="RESPUESTA",
        valor_aceptado="40000",
        tabla_excel=_TEXTO_TA,
        numero_factura="HUS0000999204",
        modo_respuesta="aceptar_parcial",
        valor_aceptado_parcial="40000",
    ),
    "una auditoría previa": dict(
        eps="COOSALUD",
        etapa="RESPUESTA",
        valor_aceptado="0",
        tabla_excel=_TEXTO_TA,
        numero_factura="HUS0000999205",
        modo_respuesta="auditoria_previa",
    ),
    "una glosa sin número de factura": dict(
        eps="COOSALUD",
        etapa="RESPUESTA",
        valor_aceptado="0",
        tabla_excel=_TEXTO_TA,
        modo_respuesta="defender",
    ),
}
CASO_ASINCRONO = "por el camino de la pantalla (asíncrono)"
TODOS_LOS_CASOS = [*CASOS, CASO_ASINCRONO]

# Lo que se va grabando, cuando se graba (`--grabar`). Lo escribe al final `_grabar_al_final`.
_GRABADAS: dict[str, Any] = {}


def _guardado() -> dict[str, Any]:
    if not cda.ARCHIVO.exists():
        pytest.fail(
            f"No existe {cda.ARCHIVO.relative_to(RAIZ)}. Se arma con: {cda.COMO_SE_REGRABA}"
        )
    return cda.leer()


@pytest.fixture(scope="module", autouse=True)
def _grabar_al_final():
    if GRABAR and os.environ.get("PYTEST_XDIST_WORKER"):
        pytest.fail(
            "El contrato se graba en un solo proceso: corra " + cda.COMO_SE_REGRABA,
            pytrace=False,
        )
    yield
    if GRABAR and set(_GRABADAS) == set(TODOS_LOS_CASOS):
        cda.escribir(cda.contrato_declarado(), {k: _GRABADAS[k] for k in TODOS_LOS_CASOS})


# ── El motor de verdad, con la IA reemplazada y sin tocar el equipo ─────────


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
def client(db_session, monkeypatch, tmp_path):
    from app.api import routers as _r  # noqa: F401
    from app.api.deps import (
        get_auditor_o_superior,
        get_coordinador_o_admin_no_gestor,
        get_no_gestor,
        get_usuario_actual,
    )
    from app.api.routers import analizar as am
    import app.api.routers.glosas as glosas_mod
    from app.main import app
    from app.services import resultados_analisis as res
    from app.services import soportes_autodiscovery_service as sas
    from app.services.glosa_service import GlosaService

    # La carpeta de soportes, vacía: ni la del hospital (config/soportes_root.txt en el
    # PC) ni la del motor. Y un índice nuevo, que la use.
    vacia = tmp_path / "soportes_vacios"
    vacia.mkdir()
    monkeypatch.setattr(sas, "_raiz_configurada", lambda: None)
    monkeypatch.setenv("SOPORTES_ROOT", str(vacia))
    monkeypatch.setenv("SOPORTES_LOCAL_ROOT", str(vacia))
    # El índice, propio y vacío: otras pruebas del mismo proceso arman índices de juguete
    # en el archivo común, y uno podría traer una de estas facturas.
    monkeypatch.setenv("SOPORTES_INDICE_RUTA", str(tmp_path / "soportes_indice.json"))
    monkeypatch.setattr(sas, "_indexer_singleton", None)
    for bandera in BANDERAS_APAGADAS:
        monkeypatch.delenv(bandera, raising=False)

    async def _ia(self, system, user, eps="", codigo="", **kw):
        return (
            "<argumento>LA ESE HUS NO ACEPTA LA GLOSA PORQUE EL SERVICIO SE PRESTÓ CON LA "
            "AUTORIZACIÓN NÚMERO 123 VIGENTE. SE SOLICITA EL LEVANTAMIENTO TOTAL.</argumento>",
            "prueba/fija",
        )

    async def _sin_cupo():
        return None

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    usuario = UsuarioRecord(id=1, email="gestor@hus.gov.co", nombre="G", rol="ADMIN", activo=1)
    res._vaciar_para_pruebas()
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
    app.dependency_overrides[get_coordinador_o_admin_no_gestor] = lambda: usuario
    app.dependency_overrides[get_no_gestor] = lambda: usuario
    app.dependency_overrides[glosas_mod._consumir_cupo_ia] = _sin_cupo
    app.dependency_overrides[am.get_glosa_service] = lambda: GlosaService(
        groq_api_key=None, anthropic_api_key=None
    )
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()
        res._vaciar_para_pruebas()


def _esperar_el_resultado(client, trace_id: str, segundos: float = 60.0) -> dict[str, Any]:
    fin = time.time() + segundos
    ultimo: dict[str, Any] = {}
    while time.time() < fin:
        r = client.get(f"/analizar/resultado/{trace_id}")
        assert r.status_code == 200, r.text
        ultimo = r.json()
        if ultimo.get("estado") != "en_curso":
            return ultimo
        time.sleep(0.05)
    pytest.fail(f"el análisis asíncrono no terminó en {segundos:.0f} s: {ultimo}")


def _forma_del_caso(client, caso: str) -> dict[str, Any]:
    """Corre el caso y devuelve la forma de lo que respondió cada ruta."""
    if caso == CASO_ASINCRONO:
        datos = dict(CASOS["una tarifa que se defiende"], numero_factura="HUS0000999206")
        datos["trace_id"] = "contrato-de-analizar-asincrono"
        r = client.post("/analizar/async", data=datos)
        assert r.status_code == 202, r.text
        fin = _esperar_el_resultado(client, r.json()["trace_id"])
        assert fin.get("estado") == "listo", fin
        return {
            "POST /analizar/async": cda.forma(r.json()),
            "GET /analizar/resultado/{trace_id}": cda.forma(fin),
        }
    r = client.post("/analizar", data=CASOS[caso])
    assert r.status_code == 200, f"el caso «{caso}» respondió {r.status_code}: {r.text[:300]}"
    return {"POST /analizar": cda.forma(r.json())}


# ── Lo que se compara ───────────────────────────────────────────────────────


def test_lo_declarado_no_cambio():
    """El formulario de las dos rutas, `GlosaInput`, la firma del servicio y `GlosaResult`."""
    if GRABAR:
        return  # lo graba `_grabar_al_final`
    cambios = cda.diferencias(_guardado()["declarado"], cda.contrato_declarado())
    assert not cambios, cda.explicar(cambios, "lo declarado en el código")


@pytest.mark.parametrize("caso", TODOS_LOS_CASOS)
def test_la_respuesta_de_verdad_no_cambio(client, caso):
    """La forma de la respuesta real: las llaves de cada recuadro y de qué clase son."""
    ahora = _forma_del_caso(client, caso)
    if GRABAR:
        _GRABADAS[caso] = ahora
        return
    guardadas = _guardado()["respuestas"]
    assert caso in guardadas, (
        f"El caso «{caso}» no está en el contrato guardado: {cda.COMO_SE_REGRABA}"
    )
    cambios = cda.diferencias(guardadas[caso], ahora)
    assert not cambios, cda.explicar(cambios, f"la respuesta de «{caso}»")


def test_lo_que_manda_la_pantalla_lo_recibe_la_ruta():
    """Cada campo que el botón «Analizar» de la pantalla le manda a `/analizar/async`
    tiene que estar en el formulario de la ruta. FastAPI bota en silencio el que no
    conoce: el análisis saldría como si el gestor no lo hubiera escrito."""
    html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8", errors="ignore")
    envio = html.index("_enviarAnalisis(fd)")
    envio = html.index("_enviarAnalisis(fd)", envio + 1)  # la primera es la definición
    inicio = html.rindex("new FormData()", 0, envio)
    mandados = set(re.findall(r"fd\.append\(\s*'([a-z_]+)'", html[inicio:envio]))
    assert {"eps", "tabla_excel", "numero_factura", "concepto_id", "archivos"} <= mandados, (
        f"no se halló el formulario de «Analizar» en static/index.html: {sorted(mandados)}"
    )
    from app.main import app

    recibidos = set(cda.ruta(app, "/analizar/async")["formulario"])
    assert mandados <= recibidos, (
        "La pantalla manda campos que /analizar/async no recibe (se pierden sin aviso): "
        f"{sorted(mandados - recibidos)}"
    )


# ── Lo que guarda el archivo ────────────────────────────────────────────────


class TestElArchivoGuardado:
    @pytest.fixture(autouse=True)
    def _no_mientras_se_graba(self):
        if GRABAR:
            pytest.skip("se está grabando el contrato: el archivo se escribe al final")

    def test_dice_que_es_y_como_se_regraba(self):
        g = _guardado()
        assert "Fase 1.2" in g["_que_es"]
        assert g["_como_se_regraba"] == cda.COMO_SE_REGRABA

    def test_tiene_todos_los_casos(self):
        assert set(_guardado()["respuestas"]) == set(TODOS_LOS_CASOS)

    def test_guarda_el_limite_del_texto_de_la_glosa(self):
        """Un ejemplo de lo que se cuida: si alguien baja el largo máximo del texto de la
        glosa, las glosas largas empiezan a salir con error 422."""
        campos = _guardado()["declarado"]["modelos"]["GlosaInput"]["campos"]
        assert campos["tabla_excel"]["limites"]["max_length"] == 50_000
        assert campos["tabla_excel"]["obligatorio"] is True

    def test_las_respuestas_no_guardan_valores(self):
        """Solo la forma: ni el texto del escrito ni una cifra. Lo que cambia por los
        datos lo cuida el juego dorado, y así el archivo no lleva nada de un paciente."""
        clases = {cda.TEXTO, cda.NUMERO, cda.SI_O_NO, cda.NULO, cda.LISTA_VACIA}

        def hojas(x):
            if isinstance(x, dict):
                for v in x.values():
                    yield from hojas(v)
            else:
                yield x

        for hoja in hojas(_guardado()["respuestas"]):
            assert set(hoja.split(" o ")) <= clases, f"no es una clase: {hoja!r}"


# ── Que la comparación sí ve los cambios (sin depender del archivo) ─────────


class _Antes(BaseModel):
    factura: Optional[str] = Field(default=None, max_length=50)
    valor: float = 0.0

    @field_validator("factura")
    @classmethod
    def limpiar(cls, v):
        return v


class _Renombrado(BaseModel):
    numero_factura: Optional[str] = Field(default=None, max_length=50)
    valor: float = 0.0

    @field_validator("numero_factura")
    @classmethod
    def limpiar(cls, v):
        return v


class _OtroLimite(BaseModel):
    factura: Optional[str] = Field(default=None, max_length=20)
    valor: str = "0"

    @field_validator("factura")
    @classmethod
    def limpiar(cls, v):
        return v


class TestLaComparacionVeLosCambios:
    def test_un_campo_con_otro_nombre(self):
        cambios = cda.diferencias(cda.modelo(_Antes), cda.modelo(_Renombrado))
        texto = "\n".join(cambios)
        assert "campos.factura: ya no está" in texto
        assert "campos.numero_factura: es nuevo" in texto

    def test_otro_limite_y_otro_tipo(self):
        cambios = cda.diferencias(cda.modelo(_Antes), cda.modelo(_OtroLimite))
        texto = "\n".join(cambios)
        assert "campos.factura.limites.max_length: era 50, ahora es 20" in texto
        assert "campos.valor.tipo: era «float», ahora es «str»" in texto

    def test_una_llave_de_un_recuadro(self):
        antes = cda.forma({"confianza": {"score": 0.9, "nivel": "ALTO"}})
        ahora = cda.forma({"confianza": {"puntaje": 0.9, "nivel": "ALTO"}})
        texto = "\n".join(cda.diferencias(antes, ahora))
        assert "confianza.score: ya no está" in texto
        assert "confianza.puntaje: es nuevo" in texto

    def test_un_numero_que_llega_como_texto(self):
        antes = cda.forma({"dias_restantes": 12})
        ahora = cda.forma({"dias_restantes": "12"})
        assert cda.diferencias(antes, ahora) == ["dias_restantes: era «número», ahora es «texto»"]

    def test_una_lista_vacia_no_es_un_cambio(self):
        """Vacía no dice qué lleva: no se puede comparar, y no se acusa."""
        llena = cda.forma({"faltan": ["la epicrisis"]})
        vacia = cda.forma({"faltan": []})
        assert cda.diferencias(llena, vacia) == []
        assert cda.diferencias(vacia, llena) == []

    def test_nulo_no_es_lo_mismo_que_un_recuadro(self):
        antes = cda.forma({"evidencia_tarifa": {"cups": "890201"}})
        ahora = cda.forma({"evidencia_tarifa": None})
        assert cda.diferencias(antes, ahora)

    def test_los_elementos_de_una_lista_juntan_sus_llaves(self):
        f = cda.forma({"citas": [{"documento": "x"}, {"documento": "y", "pagina": 3}]})
        assert f == {"citas": {cda.CADA_UNO: {"documento": cda.TEXTO, "pagina": cda.NUMERO}}}

    def test_el_mensaje_dice_como_regrabar(self):
        mensaje = cda.explicar(["campos.factura: ya no está"], "lo declarado")
        assert cda.COMO_SE_REGRABA in mensaje
        assert "campos.factura: ya no está" in mensaje


class TestElTipoSaleIgualEnCualquierPython:
    @pytest.mark.parametrize(
        "anotacion, texto",
        [
            (Optional[str], "Optional[str]"),
            (str | None, "Optional[str]"),
            (list[int], "list[int]"),
            (Optional[list[str]], "Optional[list[str]]"),
            (list[tuple[str, bytes]], "list[tuple[str, bytes]]"),
            (dict, "dict"),
            (type(None), "None"),
            ("Optional[ list[str] ]", "Optional[ list[str] ]"),
        ],
    )
    def test_tipo(self, anotacion, texto):
        assert cda.tipo(anotacion) == texto


def test_el_formulario_sabe_que_es_obligatorio():
    """Los campos sin valor por defecto (`Form(...)`) son obligatorios; los demás llevan
    el suyo. Se mira en la ruta de verdad."""
    from app.main import app

    formulario = cda.ruta(app, "/analizar")["formulario"]
    assert formulario["eps"] == {"clase": "campo", "tipo": "str", "obligatorio": True}
    assert formulario["tono"]["por_defecto"] == "conciliador"
    assert formulario["archivos"]["clase"] == "archivo"
    assert "db" not in formulario and "current_user" not in formulario
