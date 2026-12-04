"""El análisis de la glosa lee el RIPS también del servidor de facturación electrónica.

04-12-2026 (P-309). Yesid corrió la medición en el PC con las grabaciones del 01-12: de
239 análisis, en 154 el motor le pidió a la IA escribir otra vez por
`afirma_el_contrato_sin_fecha`. Esa regla solo salta cuando a la factura le falta la
fecha del servicio, que es la del RIPS (P-45, Yesid, 28-10-2026).

El análisis buscaba el RIPS en un solo sitio, el expediente de radicación. Y Yesid ya
había dicho el 03-11-2026 de dónde se lee (G-10 de docs/DECISIONES_DEL_AUDITOR.md):
«serian que escaneara los rips de esta ruta», la del servidor de facturación electrónica
(\\\\172.16.32.83\\factura_electronica_net22), donde cada factura tiene su carpeta con el
RIPS. La ficha de la Bandeja lo leía de allá desde ese día; el análisis, no.

Ahora: primero el expediente de radicación, probando cada RIPS que tenga. Si ninguno da
la fecha, el servidor de facturación electrónica. Los servidores de aquí son carpetas de
juguete, con datos inventados.
"""

from __future__ import annotations

import json
import threading
import time
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

import app.services.soportes_autodiscovery_service as sas
from app.services import rips_fechas_atencion as rfa
from app.services import rips_localizador as loc
from app.services.glosa_service import (
    _fecha_del_servicio,
    _fechas_del_rips,
    _nota_de_la_fecha_del_rips,
)

FACTURA = "HUS0000990555"
OTRA = "HUS0000990777"
# La factura es de septiembre, se radicó en octubre y la glosa llegó en noviembre.
RADICACION = date(2026, 10, 15)
RECEPCION = date(2026, 11, 20)
MESES = ["202610", "202609", "202608", "202611", "202607"]


def _un_rips(factura: str = FACTURA, ingreso: str = "2026-09-12 07:30") -> str:
    """Un RIPS de juguete, con una hospitalización."""
    return json.dumps(
        {
            "numFactura": factura,
            "usuarios": [
                {
                    "tipoDocumentoIdentificacion": "CC",
                    "numDocumentoIdentificacion": "1",
                    "codSexo": "F",
                    "servicios": {
                        "hospitalizacion": [
                            {"fechaInicioAtencion": ingreso, "fechaEgreso": "2026-09-14 10:00"}
                        ]
                    },
                }
            ],
        }
    )


def _en_facturacion(raiz: Path, factura: str = FACTURA, mes: str = "202609", **mas) -> Path:
    """Deja el RIPS de la factura en su carpeta del servidor de facturación electrónica."""
    carpeta = raiz / mes / "FACTURAS_SALUD" / factura / "RIPS"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"Rips_{factura}.json"
    ruta.write_text(_un_rips(mas.pop("del_rips", factura), **mas), encoding="utf-8")
    return ruta


class _Indice:
    """El índice del servidor de radicación: lo que tiene de cada factura."""

    def __init__(self, soportes: dict[str, list[dict]]):
        self.soportes = soportes

    def lookup(self, factura, auto_rebuild=True):
        assert auto_rebuild is False, "no se reconstruye el índice por una fecha"
        return self.soportes.get(factura, [])


@pytest.fixture(autouse=True)
def _sin_memoria(monkeypatch):
    """Cada prueba empieza sin nada leído y sin servidores a medio caer."""
    rfa._olvidar_lo_leido()
    monkeypatch.delenv("FE_ROOT", raising=False)
    monkeypatch.delenv("FACTURACION_ELECTRONICA_ROOT", raising=False)
    monkeypatch.setattr(loc, "_raiz_configurada", lambda: None)
    yield
    rfa._olvidar_lo_leido()


@pytest.fixture
def facturacion(tmp_path, monkeypatch) -> Path:
    """El servidor de facturación electrónica, configurado y vacío."""
    raiz = tmp_path / "factura_electronica_net22"
    raiz.mkdir()
    monkeypatch.setenv("FACTURACION_ELECTRONICA_ROOT", str(raiz))
    return raiz


@pytest.fixture
def radicacion(tmp_path, monkeypatch):
    """El servidor de radicación. Devuelve cómo ponerle archivos a una factura."""
    carpeta = tmp_path / "radicacion_2026"
    carpeta.mkdir()
    soportes: dict[str, list[dict]] = {}
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice(soportes))

    def poner(nombre: str, contenido: str, factura: str = FACTURA) -> Path:
        ruta = carpeta / nombre
        ruta.write_text(contenido, encoding="utf-8")
        soportes.setdefault(factura, []).append(
            {"tipo": "rips", "ruta": str(ruta), "nombre_archivo": nombre}
        )
        return ruta

    return poner


def _anotar_las_busquedas(monkeypatch) -> list[str]:
    """Las facturas que se buscaron en el servidor de facturación electrónica.

    Se anotan en vez de fallar ahí mismo: la búsqueda corre en otro hilo, y un fallo
    allá no le llega a la prueba."""
    buscadas: list[str] = []
    de_verdad = loc.localizar_en

    def anotando(factura, periodos, raiz=None):
        buscadas.append(factura)
        return de_verdad(factura, periodos, raiz)

    monkeypatch.setattr(loc, "localizar_en", anotando)
    return buscadas


# ── Los meses donde buscar la carpeta de la factura ───────────────────────


class TestLosMesesDondeBuscar:
    def test_hacia_atras_desde_la_radicacion_y_la_recepcion(self):
        assert loc.periodos_donde_buscar(RADICACION, RECEPCION) == MESES

    def test_con_una_sola_fecha(self):
        assert loc.periodos_donde_buscar(RADICACION) == ["202610", "202609", "202608", "202611"]
        assert loc.periodos_donde_buscar(None, RECEPCION) == [
            "202610",
            "202609",
            "202608",
            "202611",
            "202607",
        ]

    def test_sin_fechas_no_hay_donde_buscar(self):
        assert loc.periodos_donde_buscar() == []
        assert loc.periodos_donde_buscar(None, None) == []
        assert loc.periodos_donde_buscar("no es una fecha", "") == []

    def test_cruza_el_ano(self):
        assert loc.periodos_donde_buscar(date(2026, 1, 10)) == [
            "202601",
            "202512",
            "202511",
            "202602",
        ]

    def test_las_fechas_pueden_venir_como_texto_o_con_hora(self):
        assert loc.periodos_donde_buscar("2026-10-15", datetime(2026, 11, 20, 8, 0)) == MESES

    def test_la_ficha_de_la_bandeja_usa_la_misma_regla(self):
        """Una sola regla para la ficha y para el análisis: la de la ficha no se copió."""
        from app.services.bandeja_glosas import periodos_de_la_glosa

        glosa = SimpleNamespace(fecha_radicacion_factura=RADICACION, fecha_recepcion=RECEPCION)
        assert periodos_de_la_glosa(glosa) == MESES
        assert periodos_de_la_glosa(SimpleNamespace()) == []


# ── Ir directo a la carpeta de la factura, en esos meses ──────────────────


class TestLocalizarEnEsosMeses:
    def test_la_encuentra_en_el_mes_de_la_factura(self, facturacion):
        ruta = _en_facturacion(facturacion)
        ubicado = loc.localizar_en(FACTURA, MESES)
        assert ubicado.encontrado and ubicado.ruta == str(ruta)
        assert ubicado.carpeta_factura == str(ruta.parent.parent)

    def test_el_orden_de_los_meses_manda(self, facturacion):
        _en_facturacion(facturacion, mes="202609")
        primera = _en_facturacion(facturacion, mes="202610")
        assert loc.localizar_en(FACTURA, MESES).ruta == str(primera)

    def test_el_rips_suelto_en_la_carpeta_y_sin_los_ceros(self, facturacion):
        carpeta = facturacion / "202609" / "FACTURAS_SALUD" / "HUS990555"
        carpeta.mkdir(parents=True)
        (carpeta / "rips_HUS990555.json").write_text(_un_rips(), encoding="utf-8")
        assert loc.localizar_en(FACTURA, MESES).encontrado

    def test_en_un_mes_que_no_se_pidio_no_la_busca(self, facturacion):
        _en_facturacion(facturacion, mes="202606")
        ubicado = loc.localizar_en(FACTURA, MESES)
        assert not ubicado.encontrado
        assert f"No se encontró el RIPS de {FACTURA}" in ubicado.problema
        assert "202610, 202609, 202608, 202611, 202607" in ubicado.problema

    def test_la_carpeta_sin_rips_no_es_un_hallazgo(self, facturacion):
        carpeta = facturacion / "202609" / "FACTURAS_SALUD" / FACTURA
        carpeta.mkdir(parents=True)
        (carpeta / "fv09000060370002600990555.pdf").write_bytes(b"%PDF")
        assert not loc.localizar_en(FACTURA, MESES).encontrado

    def test_sin_meses_dice_que_faltan_las_fechas(self, facturacion):
        ubicado = loc.localizar_en(FACTURA, [])
        assert not ubicado.encontrado and "faltan la fecha de radicación" in ubicado.problema

    def test_sin_configurar_no_se_inventa_una_ruta(self):
        assert "No está configurado" in loc.localizar_en(FACTURA, MESES).problema

    def test_si_no_se_puede_llegar_al_servidor_lo_dice(self, tmp_path):
        ubicado = loc.localizar_en(FACTURA, MESES, raiz=str(tmp_path / "no_existe"))
        assert "No se puede llegar al servidor" in ubicado.problema

    def test_una_carpeta_que_no_existe_cuesta_una_sola_pregunta(self, facturacion, monkeypatch):
        """El gestor está esperando: no se mira dentro de una carpeta que no está."""
        _en_facturacion(facturacion, mes="202607")
        miradas: list[Path] = []
        de_verdad = loc._rips_en

        def contando(carpeta):
            miradas.append(carpeta)
            return de_verdad(carpeta)

        monkeypatch.setattr(loc, "_rips_en", contando)
        assert loc.localizar_en(FACTURA, MESES).encontrado
        assert miradas == [facturacion / "202607" / "FACTURAS_SALUD" / FACTURA]

    def test_localizar_sigue_diciendo_lo_mismo(self, facturacion, tmp_path):
        """`localizar` (el del ADRES) no cambió: mismo hallazgo y mismos motivos."""
        ruta = _en_facturacion(facturacion)
        assert loc.localizar(FACTURA, "2026-09-20").ruta == str(ruta)
        assert "no tiene fecha" in loc.localizar(FACTURA, None).problema
        no_esta = str(tmp_path / "no_existe")
        assert "No se puede llegar" in loc.localizar(FACTURA, "2026-09-20", raiz=no_esta).problema


# ── El análisis busca en los dos servidores ───────────────────────────────


class TestElAnalisisBuscaEnLosDosServidores:
    def test_sin_rips_en_radicacion_lo_lee_de_facturacion_electronica(
        self, radicacion, facturacion
    ):
        ruta = _en_facturacion(facturacion)
        fechas = rfa.fechas_del_expediente(FACTURA, MESES)
        assert fechas.fecha_ingreso == datetime(2026, 9, 12, 7, 30)
        assert fechas.archivo == ruta.name
        assert fechas.origen == rfa.DE_FACTURACION_ELECTRONICA

    def test_si_radicacion_da_la_fecha_no_se_va_al_otro_servidor(
        self, radicacion, facturacion, monkeypatch
    ):
        radicacion("Rips_HUS990555.json", _un_rips(ingreso="2026-09-10 06:00"))
        _en_facturacion(facturacion)
        buscadas = _anotar_las_busquedas(monkeypatch)
        fechas = rfa.fechas_del_expediente(FACTURA, MESES)
        assert fechas.fecha_ingreso == datetime(2026, 9, 10, 6, 0)
        assert fechas.origen == "" and buscadas == []

    def test_el_json_de_radicacion_que_no_es_el_rips_no_tapa_al_de_alla(
        self, radicacion, facturacion
    ):
        radicacion("HUS990555.json", json.dumps({"otra": "cosa"}))
        _en_facturacion(facturacion)
        fechas = rfa.fechas_del_expediente(FACTURA, MESES)
        assert fechas.fecha_ingreso == datetime(2026, 9, 12, 7, 30)
        assert fechas.origen == rfa.DE_FACTURACION_ELECTRONICA

    def test_en_radicacion_se_prueba_cada_rips_y_no_solo_el_primero(self, radicacion, monkeypatch):
        """El índice toma por RIPS cualquier `.json` que no sea el CUV. Antes se abría
        solo el primero por nombre, y la factura quedaba sin fecha con el RIPS al lado."""
        radicacion("Anexo_HUS990555.json", json.dumps({"otra": "cosa"}))
        radicacion("Otro_HUS990555.json", _un_rips(factura=OTRA))
        bueno = radicacion("Rips_HUS990555.json", _un_rips())
        buscadas = _anotar_las_busquedas(monkeypatch)
        fechas = rfa.fechas_del_expediente(FACTURA, MESES)
        assert fechas.fecha_ingreso == datetime(2026, 9, 12, 7, 30)
        assert fechas.archivo == bueno.name and fechas.origen == ""
        assert buscadas == []

    def test_si_ninguno_da_la_fecha_queda_lo_que_dijo_el_primero(self, radicacion, facturacion):
        radicacion("Anexo_HUS990555.json", json.dumps({"otra": "cosa"}))
        radicacion("Otro_HUS990555.json", _un_rips(factura=OTRA))
        fechas = rfa.fechas_del_expediente(FACTURA, MESES)
        assert fechas.fecha_ingreso is None
        assert fechas.archivo == "Anexo_HUS990555.json" and "no es un RIPS" in fechas.problema

    def test_el_rips_de_alla_que_es_de_otra_factura_no_da_fecha(self, radicacion, facturacion):
        _en_facturacion(facturacion, del_rips=OTRA)
        fechas = rfa.fechas_del_expediente(FACTURA, MESES)
        assert fechas.fecha_ingreso is None
        assert OTRA in fechas.problema and fechas.origen == rfa.DE_FACTURACION_ELECTRONICA

    def test_el_de_alla_sin_fecha_no_reemplaza_lo_que_dijo_radicacion(
        self, radicacion, facturacion
    ):
        radicacion("HUS990555.json", json.dumps({"otra": "cosa"}))
        _en_facturacion(facturacion, del_rips=OTRA)
        fechas = rfa.fechas_del_expediente(FACTURA, MESES)
        assert fechas.fecha_ingreso is None
        assert fechas.archivo == "HUS990555.json" and fechas.origen == ""

    def test_sin_rips_en_ninguna_parte_no_hay_fecha(self, radicacion, facturacion):
        assert rfa.fechas_del_expediente(FACTURA, MESES) is None

    def test_sin_meses_no_se_busca_alla(self, radicacion, facturacion, monkeypatch):
        """Sin fechas en el formulario no se sabe en qué mes buscar: como antes."""
        _en_facturacion(facturacion)
        buscadas = _anotar_las_busquedas(monkeypatch)
        assert rfa.fechas_del_expediente(FACTURA) is None
        rfa._olvidar_lo_leido()
        assert rfa.fechas_del_expediente(FACTURA, []) is None
        assert buscadas == []

    def test_sin_el_servidor_configurado_todo_sigue_como_antes(self, radicacion, monkeypatch):
        buscadas = _anotar_las_busquedas(monkeypatch)
        assert rfa.fechas_del_expediente(FACTURA, MESES) is None
        assert buscadas == []  # ni se pregunta
        assert FACTURA in rfa._recientes  # y se recuerda, como siempre

    def test_si_el_indice_falla_todavia_queda_el_otro_servidor(self, facturacion, monkeypatch):
        def caido():
            raise RuntimeError("sin índice")

        monkeypatch.setattr(sas, "get_indexer", caido)
        _en_facturacion(facturacion)
        assert rfa.fechas_del_expediente(FACTURA, MESES).fecha_ingreso is not None
        assert rfa.fechas_del_expediente(OTRA, MESES) is None


class TestSeRecuerdaLoLeido:
    def _contando(self, monkeypatch) -> list[str]:
        buscadas: list[str] = []
        de_verdad = loc.localizar_en

        def contando(factura, periodos, raiz=None):
            buscadas.append(factura)
            return de_verdad(factura, periodos, raiz)

        monkeypatch.setattr(loc, "localizar_en", contando)
        return buscadas

    def test_un_mismo_analisis_va_al_servidor_una_sola_vez(
        self, radicacion, facturacion, monkeypatch
    ):
        _en_facturacion(facturacion)
        buscadas = self._contando(monkeypatch)
        for _ in range(5):  # el análisis pregunta la fecha hasta cinco veces
            assert rfa.fechas_del_expediente(FACTURA, MESES).fecha_ingreso.day == 12
        assert buscadas == [FACTURA]

    def test_que_no_este_tambien_se_recuerda(self, radicacion, facturacion, monkeypatch):
        """En «Analizar todos» la misma factura pregunta en cada glosa."""
        buscadas = self._contando(monkeypatch)
        for _ in range(5):
            assert rfa.fechas_del_expediente(FACTURA, MESES) is None
        assert buscadas == [FACTURA]

    def test_pasado_el_rato_se_vuelve_a_buscar(self, radicacion, facturacion, monkeypatch):
        buscadas = self._contando(monkeypatch)
        assert rfa.fechas_del_expediente(FACTURA, MESES) is None
        monkeypatch.setattr(rfa, "VIGENCIA_S", 0.0)
        _en_facturacion(facturacion)  # facturación lo dejó después
        assert rfa.fechas_del_expediente(FACTURA, MESES).fecha_ingreso is not None
        assert buscadas == [FACTURA, FACTURA]


# ── Un servidor que no responde no deja el análisis esperando ─────────────


class TestUnServidorQueNoResponde:
    @pytest.fixture
    def colgado(self, monkeypatch, facturacion):
        """El servidor de facturación electrónica no contesta."""
        suelta = threading.Event()
        buscadas: list[str] = []

        def no_contesta(factura, periodos, raiz=None):
            buscadas.append(factura)
            suelta.wait(30)
            return loc.RipsUbicado(problema="tarde")

        monkeypatch.setattr(loc, "localizar_en", no_contesta)
        monkeypatch.setattr(rfa, "ESPERA_MAXIMA_S", 0.2)
        yield buscadas
        suelta.set()

    def test_no_congela_el_motor(self, radicacion, colgado):
        inicio = time.monotonic()
        assert rfa.fechas_del_expediente(FACTURA, MESES) is None  # como antes: sin fecha
        assert time.monotonic() - inicio < 2
        # Y no queda recordado como «no está»: la pregunta no tuvo respuesta.
        assert FACTURA not in rfa._recientes

    def test_no_se_espera_otra_vez_por_la_misma_ni_por_otra_factura(self, radicacion, colgado):
        assert rfa.fechas_del_expediente(FACTURA, MESES) is None
        inicio = time.monotonic()
        assert rfa.fechas_del_expediente(FACTURA, MESES) is None
        assert rfa.fechas_del_expediente(OTRA, MESES) is None
        assert time.monotonic() - inicio < 0.1
        assert colgado == [FACTURA]  # a ese servidor no se le volvió a preguntar

    def test_las_facturas_con_rips_en_radicacion_siguen_teniendo_fecha(self, radicacion, colgado):
        """Cada servidor tiene su corte: que uno no responda no deja sin fecha a las
        facturas del otro."""
        radicacion("Rips_HUS990777.json", _un_rips(factura=OTRA), factura=OTRA)
        assert rfa.fechas_del_expediente(FACTURA, MESES) is None
        assert rfa.fechas_del_expediente(OTRA, MESES).fecha_ingreso is not None

    def test_cuando_vuelve_se_le_pregunta_otra_vez(self, radicacion, colgado, monkeypatch):
        assert rfa.fechas_del_expediente(FACTURA, MESES) is None
        monkeypatch.setattr(rfa, "VIGENCIA_S", 0.0)  # pasó el rato del corte
        monkeypatch.setattr(loc, "localizar_en", lambda f, p, raiz=None: loc.RipsUbicado())
        assert rfa.fechas_del_expediente(FACTURA, MESES) is None
        # No quedó recordado como «no está»: la pregunta anterior no tuvo respuesta.
        assert colgado == [FACTURA]

    def test_si_radicacion_no_responde_todavia_se_pregunta_alla(
        self, radicacion, facturacion, monkeypatch
    ):
        radicacion("Rips_HUS990555.json", _un_rips(ingreso="2026-09-10 06:00"))
        _en_facturacion(facturacion)
        suelta = threading.Event()
        leer = rfa._leer

        def radicacion_colgada(ruta):
            if "radicacion_2026" in ruta:
                suelta.wait(30)
            return leer(ruta)

        monkeypatch.setattr(rfa, "_leer", radicacion_colgada)
        monkeypatch.setattr(rfa, "ESPERA_MAXIMA_S", 0.2)
        try:
            fechas = rfa.fechas_del_expediente(FACTURA, MESES)
            assert fechas.fecha_ingreso == datetime(2026, 9, 12, 7, 30)
            assert fechas.origen == rfa.DE_FACTURACION_ELECTRONICA
            # Y con la fecha en la mano se recuerda: no vuelve a esperar a nadie.
            inicio = time.monotonic()
            assert rfa.fechas_del_expediente(FACTURA, MESES) is fechas
            assert time.monotonic() - inicio < 0.1
        finally:
            suelta.set()

    def test_los_dos_caidos_no_se_recuerda_nada(self, radicacion, colgado, monkeypatch):
        radicacion("Rips_HUS990555.json", _un_rips())
        suelta = threading.Event()

        def cuelga(ruta):
            suelta.wait(30)
            return rfa.FechasAtencion()

        monkeypatch.setattr(rfa, "_leer", cuelga)
        try:
            inicio = time.monotonic()
            assert rfa.fechas_del_expediente(FACTURA, MESES) is None
            assert time.monotonic() - inicio < 2
            assert FACTURA not in rfa._recientes
            inicio = time.monotonic()
            assert rfa.fechas_del_expediente(FACTURA, MESES) is None
            assert time.monotonic() - inicio < 0.1
        finally:
            suelta.set()

    def test_el_buscador_que_revienta_deja_la_factura_sin_fecha_y_lo_dice(
        self, radicacion, facturacion, monkeypatch, caplog
    ):
        def revienta(*a, **k):
            raise OSError("la red")

        monkeypatch.setattr(loc, "localizar_en", revienta)
        with caplog.at_level("WARNING"):
            assert rfa.fechas_del_expediente(FACTURA, MESES) is None
        assert (
            f"No se pudo buscar el RIPS de {FACTURA} en el servidor de facturación electrónica"
            in caplog.text
        )


# ── De la glosa del formulario al RIPS ────────────────────────────────────


def _del_formulario(**mas) -> SimpleNamespace:
    return SimpleNamespace(
        **{
            "numero_factura": FACTURA,
            "fecha_radicacion": RADICACION,
            "fecha_recepcion": RECEPCION,
            **mas,
        }
    )


class TestDeLaGlosaAlRips:
    def test_los_meses_salen_de_las_fechas_del_formulario(self, radicacion, monkeypatch):
        pedido: list = []

        def anotando(factura, periodos=None):
            pedido.append((factura, periodos))

        monkeypatch.setattr(rfa, "fechas_del_expediente", anotando)
        _fechas_del_rips(_del_formulario())
        _fechas_del_rips(_del_formulario(fecha_radicacion=None, fecha_recepcion=None))
        _fechas_del_rips(_del_formulario(fecha_recepcion=None))
        _fechas_del_rips(_del_formulario(fecha_radicacion=None, fecha_recepcion=date(2027, 3, 1)))
        assert pedido == [
            (FACTURA, MESES),
            (FACTURA, []),
            (FACTURA, ["202610", "202609", "202608", "202611"]),
            (FACTURA, ["202702", "202701", "202612", "202703", "202611"]),
        ]

    def test_la_fecha_del_servicio_es_la_del_rips_de_alla(self, radicacion, facturacion):
        """Y es cierta: salió del RIPS, no del formulario (P-45)."""
        _en_facturacion(facturacion)
        fecha, rips = _fecha_del_servicio(_del_formulario())
        assert fecha == date(2026, 9, 12)
        assert rips is not None and rips.origen == rfa.DE_FACTURACION_ELECTRONICA

    def test_sin_rips_en_ninguna_parte_sigue_la_del_formulario(self, radicacion, facturacion):
        """Como antes: la del formulario escoge el contrato, y no es cierta."""
        assert _fecha_del_servicio(_del_formulario()) == (RADICACION, None)

    def test_la_nota_dice_de_cual_servidor_salio(self, radicacion, facturacion):
        ruta = _en_facturacion(facturacion)
        fecha, rips = _fecha_del_servicio(_del_formulario())
        nota = _nota_de_la_fecha_del_rips(fecha, rips)
        assert nota.startswith(
            "La fecha del servicio la tomé del RIPS de la factura, en el servidor de "
            "facturación electrónica: la de ingreso a hospitalización "
            f"({ruta.name}, 12-09-2026)."
        )

    def test_la_nota_del_expediente_no_cambio(self, radicacion):
        radicacion("Rips_HUS990555.json", _un_rips())
        fecha, rips = _fecha_del_servicio(_del_formulario())
        nota = _nota_de_la_fecha_del_rips(fecha, rips)
        assert nota.startswith(
            "La fecha del servicio la tomé del RIPS del expediente: la de ingreso a "
            "hospitalización (Rips_HUS990555.json, 12-09-2026)."
        )


# ── El análisis completo: con el RIPS de allá, el contrato ya se puede afirmar ──

TA0801 = (
    "TA0801 - Los valores facturados presentan diferencias con los pactados - CUPS 902210 "
    "HEMOGRAMA IV - Valor objetado: $ 20.000 - SE OBJETA MAYOR VALOR COBRADO"
)
ARGUMENTO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0801. EL VALOR FACTURADO CORRESPONDE AL SERVICIO PRESTADO. "
    "EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA TA0801."
)


async def _analizar(monkeypatch):
    """El motor completo, con las fechas del formulario; devuelve (prompt del caso, resultado)."""
    import app.services.dictamen_directo as dd
    import app.services.validador_dictamen as vd
    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    capturado: dict = {"user": ""}

    async def fake(self, system, user, eps="", codigo="", **k):
        if "BLOQUE 1: DATOS DEL CASO" in user:
            capturado["user"] = user
        return (f"<argumento>{ARGUMENTO}</argumento>", "groq/openai/gpt-oss-120b")

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="DISPENSARIO MEDICO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=TA0801,
        valor_aceptado="0",
        numero_factura=FACTURA,
        fecha_radicacion=date(2026, 4, 20),
        fecha_recepcion=date(2026, 5, 15),
    )
    r = await GlosaService(groq_api_key=None).analizar(data, contexto_pdf="", contratos_db={})
    return capturado["user"], r


@pytest.mark.asyncio
async def test_sin_rips_en_ninguna_parte_la_ia_recibe_el_aviso_de_la_fecha(
    monkeypatch, radicacion, facturacion
):
    """Lo de antes, y lo que sigue pasando si la factura no tiene RIPS en ningún servidor:
    la fecha del formulario escoge el contrato, y no vale como fecha del servicio."""
    _prompt, r = await _analizar(monkeypatch)
    assert r.fecha_servicio_rips is None
    assert "la tomé del RIPS" not in " ".join(r.correcciones or [])


@pytest.mark.asyncio
async def test_con_el_rips_de_facturacion_electronica_la_fecha_ya_es_la_del_servicio(
    monkeypatch, radicacion, facturacion
):
    ruta = _en_facturacion(facturacion, mes="202604", ingreso="2026-04-02 07:30")
    prompt, r = await _analizar(monkeypatch)
    # La fecha del servicio es la del RIPS, y la constancia del expediente recibe la misma.
    assert r.fecha_servicio_rips == date(2026, 4, 2)
    # A la IA ya no le llega que falte la fecha.
    assert "FALTA LA FECHA DEL SERVICIO" not in prompt
    # Y el gestor ve de dónde salió.
    revisado = " ".join(r.correcciones or [])
    assert "del RIPS de la factura, en el servidor de facturación electrónica" in revisado
    assert ruta.name in revisado and "02-04-2026" in revisado
