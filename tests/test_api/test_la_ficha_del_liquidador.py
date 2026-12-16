"""Las rutas nuevas del liquidador: la ficha y el grupo quirúrgico (27-10-2026)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_usuario_actual
from app.models.db import UsuarioRecord
from app.models.liquidador import FichaLiquidador, LiquidacionGrupo
from app.services import tarifas_oficiales as TO


@pytest.fixture
def client():
    from app.main import app

    usuario = UsuarioRecord(id=1, email="a@hus.com", rol="AUDITOR", activo=1, nombre="A")
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def anonimo():
    from app.main import app

    app.dependency_overrides.clear()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def sin_tabla_2025(monkeypatch):
    """Mandamiento 12: la lógica, con la tabla de 2025 ausente."""
    monkeypatch.setattr(TO, "_RUTA_SOAT_2025", "/no/existe/soat_uvb_2025.json.gz")
    TO.olvidar_catalogos_soat()
    yield
    TO.olvidar_catalogos_soat()


@pytest.fixture
def un_codigo_2025_sin_comprobar(monkeypatch):
    """La tabla 2025 está, pero un código quedó «sin_comprobar»: no es verificada."""
    TO.olvidar_catalogos_soat()
    tabla = {c: dict(f) for c, f in TO.tarifas_soat_2025().items()}
    tabla["39145"]["comprobacion"] = "sin_comprobar"
    monkeypatch.setattr(TO, "_CACHE_SOAT_2025", tabla)
    monkeypatch.setattr(TO, "_CACHE_SOAT_2025_TUPLAS", None)
    yield
    TO.olvidar_catalogos_soat()


def _anio(lista, anio):
    return next(x for x in lista if x["anio"] == anio)


def _buscar(client, **params):
    r = client.get("/tarifa-liquidador/buscar", params=params)
    assert r.status_code == 200, r.text
    return r.json()


class TestLaFicha:
    def test_responde_con_su_modelo(self, client):
        r = client.get("/tarifa-liquidador/ficha")
        assert r.status_code == 200
        d = FichaLiquidador.model_validate(r.json())
        assert [a.anio for a in d.anios] == [2026, 2025]
        assert d.anios[0].uvb_texto == "$12.110"
        assert d.anios[1].uvb_texto == "$11.552"

    def test_sin_sesion_no(self, anonimo):
        assert anonimo.get("/tarifa-liquidador/ficha").status_code == 401

    def test_el_ejemplo_y_los_topes(self, client):
        d = client.get("/tarifa-liquidador/ficha").json()
        assert _anio(d["ejemplo"]["valores"], 2026)["valor_pesos"] == 90_100
        # 2025: el valor impreso en la Circular 025 (decisión de Yesid del 27-10-2026).
        assert _anio(d["ejemplo"]["valores"], 2025)["valor_pesos"] == 85_900
        assert _anio(d["ejemplo"]["valores"], 2025)["valor_formula"] == 85_800
        tope = d["topes"]["filas"][0]
        assert _anio(tope["valores"], 2026)["pesos_texto"] == "$36.749.788,32"

    def test_los_grupos_para_el_selector(self, client):
        d = client.get("/tarifa-liquidador/ficha").json()
        assert len(d["grupos_quirurgicos"]) == 16
        assert d["grupos_quirurgicos"][0] == {
            "grupo": "2",
            "etiqueta": "Grupo 02",
            "especial": False,
        }


class TestElGrupo:
    def test_grupo_08_con_menos_5(self, client):
        r = client.get("/tarifa-liquidador/grupo?grupo=08&pct=-5")
        assert r.status_code == 200
        d = LiquidacionGrupo.model_validate(r.json())
        a26 = next(a for a in d.por_anio if a.anio == 2026)
        assert a26.total_pesos == 2_072_200  # cesárea, valor real FAMISANAR
        assert len(a26.lineas) == 5 and all(ln.disponible for ln in a26.lineas)
        a25 = next(a for a in d.por_anio if a.anio == 2025)
        # 2025: la suma de lo impreso con el −5 % en cada línea (decisión del 27-10-2026).
        assert a25.estado == "difiere_de_la_circular" and a25.total_pesos == 1_976_800
        assert a25.total_pesos == sum(ln.valor_pesos for ln in a25.lineas)
        assert a25.total_con_la_uvb == 1_976_700
        assert all(ln.valor_circular_con_porcentaje == ln.valor_pesos for ln in a25.lineas)

    def test_la_apendicectomia_de_2025(self, client):
        """Grupo 07 (471102): al 0 % $1.893.200; a −16 % $1.590.400."""
        d = client.get("/tarifa-liquidador/grupo?grupo=07&anio=2025").json()
        assert _anio(d["por_anio"], 2025)["total_pesos"] == 1_893_200
        d = client.get("/tarifa-liquidador/grupo?grupo=07&anio=2025&pct=-16").json()
        a25 = _anio(d["por_anio"], 2025)
        assert a25["total_pesos"] == 1_590_400
        assert a25["total_pesos"] == sum(ln["valor_pesos"] for ln in a25["lineas"])

    def test_la_norma_es_el_nombre_de_la_circular(self, client):
        d = client.get("/tarifa-liquidador/grupo?grupo=08").json()
        assert _anio(d["por_anio"], 2025)["norma"] == (
            "Manual Tarifario SOAT 2025 (Circular 025 de 2024)"
        )
        assert _anio(d["por_anio"], 2026)["norma"] == (
            "Manual Tarifario SOAT 2026 (Circular 047 de 2025)"
        )

    def test_grupo_02_sin_ayudantia(self, client):
        d = client.get("/tarifa-liquidador/grupo?grupo=02").json()
        a26 = _anio(d["por_anio"], 2026)
        ayud = next(x for x in a26["lineas"] if x["concepto"] == "Ayudantía quirúrgica")
        assert ayud["disponible"] is False and ayud["valor_pesos"] is None

    @pytest.mark.parametrize("malo", ["14", "1", "abc", "24"])
    def test_un_grupo_que_no_existe(self, client, malo):
        r = client.get(f"/tarifa-liquidador/grupo?grupo={malo}")
        assert r.status_code == 422
        assert "02 a 13" in r.json()["detail"]

    def test_un_anio_sin_tabla_no_da_cifra(self, client):
        d = client.get("/tarifa-liquidador/grupo?grupo=08&anio=2024").json()
        a24 = _anio(d["por_anio"], 2024)
        assert a24["estado"] == "no_verificado" and a24["total_pesos"] is None
        assert d["advertencia"]

    def test_el_aviso_de_un_anio_sin_tabla_no_dice_que_se_calculo(self, client):
        """27-10-2026: el aviso decía «los valores se calcularon con $12.110 (UVB)…»
        y para 2024 no se calculó ninguna cifra."""
        aviso = client.get("/tarifa-liquidador/grupo?grupo=08&anio=2024").json()["advertencia"]
        assert "2024" in aviso
        assert "calcul" not in aviso.lower()
        assert "sin cifra" in aviso

    def test_sin_la_tabla_2025_el_grupo_2025_va_sin_cifra(self, client, sin_tabla_2025):
        d = client.get("/tarifa-liquidador/grupo?grupo=08&anio=2025").json()
        a25 = _anio(d["por_anio"], 2025)
        assert a25["estado"] == "no_verificado" and a25["total_pesos"] is None
        aviso = d["advertencia"]
        assert "calcul" not in aviso.lower() and "se liquidaron" not in aviso
        assert "no está cargada y verificada" in aviso
        assert _anio(d["por_anio"], 2026)["total_pesos"] == 2_181_300

    def test_sin_sesion_no(self, anonimo):
        assert anonimo.get("/tarifa-liquidador/grupo?grupo=08").status_code == 401


class TestBuscarPoneLosDosAnios:
    def test_la_39145_trae_2025_al_lado(self, client):
        d = client.get("/tarifa-liquidador/buscar?q=39145&modalidad=SOAT").json()
        assert d["anios_comparados"] == [2026, 2025]
        fila = next(r for r in d["resultados"] if r["codigo"] == "39145")
        assert fila["valor_pesos"] == 90_100 and fila["catalogo"] == "SOAT_2026"
        v25 = _anio(fila["por_anio"], 2025)
        assert v25["valor_pesos"] == v25["valor_circular"] == 85_900
        assert v25["valor_formula"] == 85_800
        assert v25["estado"] == "difiere_de_la_circular"

    def test_pedido_2025_liquida_con_la_tabla_2025(self, client):
        d = client.get("/tarifa-liquidador/buscar?q=39145&modalidad=SOAT&anio=2025").json()
        assert d["uvb_vigente"] == 11_552
        assert d["anios_comparados"] == [2025, 2026]
        fila = next(r for r in d["resultados"] if r["codigo"] == "39145")
        # El valor impreso (decisión de Yesid del 27-10-2026); la cuenta, al lado.
        assert fila["factor_uvb"] == 7.43 and fila["valor_pesos"] == 85_900
        assert fila["valor_formula"] == 85_800
        assert fila["estado"] == "difiere_de_la_circular"
        assert "la cuenta con la UVB da $85.800" in fila["formula"]
        assert fila["catalogo"] == "SOAT_2025"
        # 27-10-2026: el nombre de la circular, no la clave interna «CIRCULAR_025_2024».
        assert "Circular 025 de 2024" in fila["norma"] and "CIRCULAR_" not in fila["norma"]

    def test_la_cirugia_trae_su_total_de_cada_anio(self, client):
        d = client.get("/tarifa-liquidador/buscar?q=471102&pct=-5").json()
        cir = next(r for r in d["resultados"] if r["catalogo"] == "CIRUGIA_POR_GRUPO")
        assert _anio(cir["por_anio"], 2026)["valor_pesos"] == 1_885_300
        # 2025: la suma de lo impreso, con el −5 % en cada línea.
        assert _anio(cir["por_anio"], 2025)["estado"] == "difiere_de_la_circular"
        assert _anio(cir["por_anio"], 2025)["valor_pesos"] == 1_798_500

    def test_la_cirugia_de_2025_con_porcentaje(self, client):
        """471102 a −16 % en 2025: las líneas impresas con el % suman $1.590.400."""
        d = _buscar(client, q="471102", modalidad="SOAT", anio=2025, pct=-16)
        cir = next(r for r in d["resultados"] if r["catalogo"] == "CIRUGIA_POR_GRUPO")
        assert cir["valor_pesos"] == 1_590_400
        assert cir["estado"] == "difiere_de_la_circular"
        assert cir["valor_pesos"] == sum(ln["valor_pesos"] for ln in cir["desglose"])
        for ln in cir["desglose"]:
            assert ln["valor_circular_con_porcentaje"] == ln["valor_pesos"]
            assert ln["valor_formula"] is not None
        assert _anio(cir["por_anio"], 2025)["valor_pesos"] == 1_590_400

    def test_el_39145_de_2025_con_porcentaje(self, client):
        d = _buscar(client, q="39145", modalidad="SOAT", anio=2025, pct=-5)
        fila = next(r for r in d["resultados"] if r["codigo"] == "39145")
        assert fila["valor_pesos"] == 81_600 and fila["valor_formula"] == 81_500

    def test_el_19646_de_2025_con_el_valor_impreso(self, client):
        d = _buscar(client, q="19646", modalidad="SOAT", anio=2025)
        fila = next(r for r in d["resultados"] if r["codigo"] == "19646")
        assert fila["valor_pesos"] == 8_300 and fila["factor_uvb"] is None
        assert "no se puede leer" in fila["formula"]
        a26 = _anio(fila["por_anio"], 2026)
        assert a26["valor_pesos"] == 8_700  # 0,718 × $12.110 = $8.694,98 → $8.700

    def test_el_21403_por_el_cups_877871(self, client):
        """El CUPS 877871 (uretrografía retrógrada) llega al 21403 (el «24,2»)."""
        d = _buscar(client, q="877871", modalidad="SOAT", anio=2026)
        fila = next(r for r in d["resultados"] if r["codigo"] == "21403")
        assert fila["valor_pesos"] == 192_500
        assert _anio(fila["por_anio"], 2025)["valor_pesos"] == 183_700

    def test_el_877831_no_sale_con_el_21403(self, client):
        """Decisión de Yesid del 28-10-2026 (P-123): la ureterografía 877831 no es la
        uretrografía del 21403. Sale sin tarifa SOAT de base, con la razón, y la fila del
        21403 no aparece por ese CUPS."""
        for anio in (2026, 2025):
            d = _buscar(client, q="877831", modalidad="SOAT", anio=anio, pct=-5)
            assert not [r for r in d["resultados"] if r["codigo"] == "21403"], d["resultados"]
            fila = next(r for r in d["resultados"] if r["codigo"] == "877831")
            assert fila["valor_pesos"] is None and fila["modalidad"] == "SIN_TARIFA_LOCAL"
            assert "28-10-2026" in fila["formula"] and "21403" in fila["formula"]
            # No es una tarifa: no se cuenta como «resultado con tarifa».
            assert d["total_resultados"] == 0

    def test_las_claves_de_siempre_siguen(self, client):
        d = client.get("/tarifa-liquidador/buscar?q=39145&modalidad=SOAT").json()
        for clave in ("advertencia", "query", "modalidad", "uvb_vigente", "smdlv_vigente",
                      "total_resultados", "total_mostrados", "resultados"):  # fmt: skip
            assert clave in d

    def test_el_19547_se_encuentra(self, client):
        d = client.get("/tarifa-liquidador/buscar?q=19547&modalidad=SOAT").json()
        assert any(r["codigo"] == "19547" for r in d["resultados"])


class TestElSmdlvDelAnio:
    """Contrato con la pantalla (27-10-2026): `smdlv_propio` dice si el SMDLV es de
    ese año. `smdlv_vigente` se queda por compatibilidad (con 2025 trae el de 2026)."""

    def test_2026_tiene_smdlv_propio(self, client):
        d = _buscar(client, q="39145", modalidad="SOAT", anio=2026)
        assert (
            d["smdlv_propio"] is True and d["smdlv_vigente"] == 58_364
        )  # P-100: Decreto 1469 de 2025 / 30

    def test_2025_no_tiene_smdlv_propio(self, client):
        d = _buscar(client, q="39145", modalidad="SOAT", anio=2025)
        assert d["smdlv_propio"] is False
        assert "smdlv_vigente" in d

    def test_info_unidades_tambien(self, client):
        assert client.get("/tarifa-liquidador/info-unidades?anio=2026").json()["smdlv_propio"]
        d = client.get("/tarifa-liquidador/info-unidades?anio=2025").json()
        assert d["smdlv_propio"] is False

    def test_el_respaldo_sin_tarifa_local_tambien(self, client):
        d = _buscar(client, q="901040", modalidad="SOAT", anio=2025)
        assert d["total_fallback_cups"] >= 1
        for fila in d["resultados"]:
            assert fila["smdlv_propio"] is False


class TestLasPropiasDeUnAnioSinSmdlv:
    """27-10-2026, revisión en contra: con Año = 2025 las 84 propias con factor se
    recalculaban con el SMDLV aproximado (908859H2: $1.252.700 = 21,46 × $58.375),
    una cifra que no es la oficial de 2026 ni la de ninguna resolución."""

    def test_sale_el_valor_oficial_de_2026_como_referencia(self, client):
        d = _buscar(client, q="908859H2", modalidad="PROPIA", anio=2025)
        fila = next(r for r in d["resultados"] if r["codigo"] == "908859H2")
        assert fila["valor_pesos"] == 1_252_500  # Res. 124 de 2026
        assert fila["anio_del_valor"] == 2026
        assert "referencia" in fila["formula"] and "2026" in fila["formula"]
        assert "58.375" not in fila["formula"] and "58.364" not in fila["formula"]

    def test_2026_sigue_igual(self, client):
        d = _buscar(client, q="908859H2", modalidad="PROPIA", anio=2026)
        fila = next(r for r in d["resultados"] if r["codigo"] == "908859H2")
        assert fila["valor_pesos"] == 1_252_500 and fila["anio_del_valor"] == 2026

    def test_el_aviso_dice_lo_que_se_hace(self, client):
        aviso = _buscar(client, q="908859H2", modalidad="PROPIA", anio=2025)["advertencia"]
        assert "valor oficial de 2026" in aviso
        assert "no se recalculan" in aviso

    def test_sin_valor_oficial_no_se_inventa(self, client):
        """La liquidación manual de una propia de 2025: sin SMDLV de 2025, sin cifra."""
        r = client.post(
            "/tarifa-liquidador/liquidar-manual",
            json={"factor": 3.94, "modalidad": "PROPIA", "anio": 2025},
        )
        assert r.status_code == 200
        d = r.json()
        assert d["valor_pesos"] is None and d["smdlv_propio"] is False
        assert "2025" in d["formula"]

    def test_la_manual_de_2026_sigue_igual(self, client):
        r = client.post(
            "/tarifa-liquidador/liquidar-manual", json={"factor": 3.94, "modalidad": "PROPIA"}
        )
        assert r.json()["valor_pesos"] == 230_000


class TestLaCircularDelAnio:
    """Una sola relación año → circular (27-10-2026): la cirugía de 2025 salía
    rotulada «Manual SOAT 2026» con cifras de la Circular 025."""

    def test_la_cirugia_de_2025_cita_la_circular_025(self, client):
        d = _buscar(client, q="471102", modalidad="SOAT", anio=2025, pct=-5)
        cir = next(r for r in d["resultados"] if r["catalogo"] == "CIRUGIA_POR_GRUPO")
        assert "2025" in cir["norma"] and "Circular 025 de 2024" in cir["norma"]
        assert "2026" not in cir["norma"]
        assert "Circular 025 de 2024" in cir["formula"]

    def test_la_cirugia_de_2026_cita_la_047(self, client):
        d = _buscar(client, q="471102", modalidad="SOAT", pct=-5)
        cir = next(r for r in d["resultados"] if r["catalogo"] == "CIRUGIA_POR_GRUPO")
        assert "Manual Tarifario SOAT 2026" in cir["norma"]
        assert "Circular 047 de 2025" in cir["norma"]

    def test_info_unidades_de_2025(self, client):
        d = client.get("/tarifa-liquidador/info-unidades?anio=2025").json()
        assert "Circular Externa 025" in d["marco_soat"] and "047" not in d["marco_soat"]
        assert "UVB 2025 = $11.552" in d["marco_soat"]
        assert "SMDLV 2025" not in d["marco_propias_hus"].replace("SMDLV de 2025", "")

    def test_info_unidades_de_2025_sin_la_tabla_lo_dice(self, client, sin_tabla_2025):
        d = client.get("/tarifa-liquidador/info-unidades?anio=2025").json()
        assert d["total_codigos_soat"] == 0 and d["tabla_cargada"] is False
        assert "no está cargada y verificada" in d["marco_soat"]
        assert client.get("/tarifa-liquidador/info-unidades?anio=2026").json()["tabla_cargada"]

    def test_info_unidades_de_un_anio_sin_uvb_no_la_inventa(self, client):
        d = client.get("/tarifa-liquidador/info-unidades?anio=2024").json()
        assert "UVB 2024 = $12.110" not in d["marco_soat"]
        assert "2024" in d["marco_soat"]

    def test_el_respaldo_sin_tarifa_local_cita_la_del_anio(self, client):
        d = _buscar(client, q="901040", modalidad="SOAT", anio=2025)
        for fila in d["resultados"]:
            assert "Circular 025 de 2024" in fila["formula"]
            assert "Consulte" in fila["formula"]


class TestBuscarSinLaTabla2025:
    """27-10-2026, revisión en contra: sin la tabla 2025 la 39145 salía «Sin
    resultados» y la cirugía en $0, con el aviso «se liquidaron con su propia tabla»."""

    def test_el_codigo_sale_sin_cifra_y_dice_no_verificado(self, client, sin_tabla_2025):
        d = _buscar(client, q="39145", modalidad="SOAT", anio=2025)
        fila = next(r for r in d["resultados"] if r["codigo"] == "39145")
        assert fila["valor_pesos"] is None and fila["estado"] == "no_verificado"
        assert _anio(fila["por_anio"], 2025)["estado"] == "no_verificado"
        assert _anio(fila["por_anio"], 2026)["valor_pesos"] == 90_100
        assert "no está cargada y verificada" in fila["formula"]

    def test_el_aviso_no_dice_que_se_liquido(self, client, sin_tabla_2025):
        aviso = _buscar(client, q="39145", modalidad="SOAT", anio=2025)["advertencia"]
        assert "se liquidaron con su propia tabla" not in aviso
        assert "no está cargada y verificada" in aviso

    def test_la_cirugia_no_sale_en_cero(self, client, sin_tabla_2025):
        d = _buscar(client, q="471102", modalidad="SOAT", anio=2025, pct=-5)
        cir = next(r for r in d["resultados"] if r["catalogo"] == "CIRUGIA_POR_GRUPO")
        assert cir["valor_pesos"] is None and cir["valor_pesos"] != 0
        assert _anio(cir["por_anio"], 2025)["estado"] == "no_verificado"
        assert _anio(cir["por_anio"], 2026)["valor_pesos"] == 1_885_300

    def test_un_codigo_sin_comprobar_es_lo_mismo(self, client, un_codigo_2025_sin_comprobar):
        d = _buscar(client, q="39145", modalidad="SOAT", anio=2025)
        fila = next(r for r in d["resultados"] if r["codigo"] == "39145")
        assert fila["valor_pesos"] is None and fila["estado"] == "no_verificado"
        assert "se liquidaron con su propia tabla" not in d["advertencia"]

    def test_con_la_tabla_2026_no_cambia(self, client, sin_tabla_2025):
        d = _buscar(client, q="39145", modalidad="SOAT", anio=2026)
        fila = next(r for r in d["resultados"] if r["codigo"] == "39145")
        assert fila["valor_pesos"] == 90_100 and d["advertencia"] is None


class TestLaCirugiaYElGrupoDanLoMismo:
    def test_los_totales_de_cada_anio(self, client):
        """471102 es del grupo 07: la búsqueda y «Grupo quirúrgico» salen de lo mismo."""
        d = _buscar(client, q="471102", modalidad="SOAT", pct=-5)
        cir = next(r for r in d["resultados"] if r["catalogo"] == "CIRUGIA_POR_GRUPO")
        g = client.get("/tarifa-liquidador/grupo?grupo=07&pct=-5").json()
        for a in (2026, 2025):
            assert (
                _anio(cir["por_anio"], a)["valor_pesos"] == _anio(g["por_anio"], a)["total_pesos"]
            )
            assert _anio(cir["por_anio"], a)["estado"] == _anio(g["por_anio"], a)["estado"]


class TestLosTextosDeLasRespuestas:
    """Lo mismo que se exige a la ficha, en /grupo, /info-unidades y /buscar: el área de
    Cartera no lee proveedores, rutas de programa ni claves internas («CIRCULAR_025_2024»),
    ni la pregunta «cuál se cobra» de 2025, que Yesid ya contestó el 27-10-2026."""

    PROHIBIDO = (
        "Claude",
        "app/",
        ".py",
        ".json.gz",
        "P-1",
        "CIRCULAR_0",
        "$100 a $200",
        "Cuál se cobra",
        "calcula con la fórmula",
    )

    def _textos(self, valor):
        if isinstance(valor, dict):
            for v in valor.values():
                yield from self._textos(v)
        elif isinstance(valor, (list, tuple)):
            for v in valor:
                yield from self._textos(v)
        elif isinstance(valor, str):
            yield valor

    def _fallas(self, respuesta):
        return [(p, t[:90]) for t in self._textos(respuesta) for p in self.PROHIBIDO if p in t]

    @pytest.mark.parametrize("grupo", ["02", "07", "08", "12", "20"])
    @pytest.mark.parametrize("anio,pct", [(2026, 0), (2025, 0), (2025, -16), (2024, -5)])
    def test_grupo(self, client, grupo, anio, pct):
        d = client.get(f"/tarifa-liquidador/grupo?grupo={grupo}&anio={anio}&pct={pct}").json()
        assert not self._fallas(d)

    @pytest.mark.parametrize("anio", [2024, 2025, 2026])
    def test_info_unidades(self, client, anio):
        assert not self._fallas(client.get(f"/tarifa-liquidador/info-unidades?anio={anio}").json())

    def test_info_unidades_sin_la_tabla_2025(self, client, sin_tabla_2025):
        assert not self._fallas(client.get("/tarifa-liquidador/info-unidades?anio=2025").json())

    @pytest.mark.parametrize("q", ["39145", "471102", "906223", "19646", "877871", "901040"])
    @pytest.mark.parametrize("anio", [2025, 2026])
    def test_buscar(self, client, q, anio):
        assert not self._fallas(_buscar(client, q=q, anio=anio, pct=-5))
