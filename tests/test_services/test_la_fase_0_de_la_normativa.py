"""Fase 0 del plan de normativa (MG-36, 01-12-2026): el catálogo, verificado y corregido.

Yesid, 01-12-2026: «dale, arranca la fase 0». Lo que se comprobó ese día contra la
fuente oficial (normograma de la Supersalud, Diario Oficial, Cancillería) está en
`docs/PLAN_NORMATIVA_DEL_MOTOR.md` y en la bitácora del día:

- el estado de una norma, como dato: suspendida, derogada, revocada o compilada;
- las normas de 2024 a 2026 que faltaban, con su encabezado literal;
- los artículos que el motor le daba a la IA como «texto literal» y no lo eran;
- las notas de trabajo de una revisión vieja que salían como «para qué sirve».

Las pruebas que dependen del día fijan la fecha: la suspensión de la Circular 030
termina el 28-02-2027 y la prueba no debe romperse ese día.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone

import pytest

from app.services import biblioteca_normas as b
from app.services.citation_verifier import verificar_citas
from app.services.normativa_completa import (
    _TODAS_LAS_NORMAS as N,
    estado_de_la_norma,
    normas_relevantes_para_codigo,
)


@pytest.fixture
def hoy_1_de_diciembre(monkeypatch):
    """El día de la verificación: 01-12-2026."""
    monkeypatch.setattr(
        "app.core.tz.ahora_bogota", lambda: datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
    )


@pytest.fixture
def hoy_1_de_marzo_de_2027(monkeypatch):
    """Un día después de que termina la suspensión de la Circular 030."""
    monkeypatch.setattr(
        "app.core.tz.ahora_bogota", lambda: datetime(2027, 3, 1, 9, 0, tzinfo=timezone.utc)
    )


def _derogadas(texto: str, **kw) -> list[dict]:
    return [i for i in verificar_citas(texto, **kw)["issues"] if i["tipo"] == "NORMA_DEROGADA"]


# ── 1. El estado de una norma, como dato ──────────────────────────────────
class TestElEstadoComoDato:
    def test_la_circular_030_esta_suspendida_hasta_el_28_de_febrero(self):
        est = estado_de_la_norma(N["CIRCULAR 030 DE 2013"], hoy=date(2026, 12, 1))
        assert est["estado"] == "suspendida"
        assert est["desde"] == date(2026, 10, 22) and est["hasta"] == date(2027, 2, 28)
        assert "Conjunta 34" in est["por"] and "compromisos de pago" in est["por"]

    def test_el_ultimo_dia_sigue_suspendida(self):
        est = estado_de_la_norma(N["CIRCULAR 030 DE 2013"], hoy=date(2027, 2, 28))
        assert est["estado"] == "suspendida"

    def test_pasada_la_fecha_vuelve_a_regir_sola(self):
        est = estado_de_la_norma(N["CIRCULAR 030 DE 2013"], hoy=date(2027, 3, 1))
        assert est["estado"] == "vigente"

    def test_la_1563_esta_suspendida_hasta_el_14_de_febrero(self):
        est = estado_de_la_norma(N["RESOLUCION 1563 DE 2026"], hoy=date(2026, 12, 1))
        assert est["estado"] == "suspendida" and est["hasta"] == date(2027, 2, 14)
        assert "1852" in est["por"]

    def test_la_1732_esta_revocada(self):
        est = estado_de_la_norma(N["RESOLUCION 1732 DE 2026"])
        assert est["estado"] == "revocada" and est["desde"] == date(2026, 9, 8)
        assert "2080" in est["por"]

    def test_la_2275_sigue_derogada(self):
        est = estado_de_la_norma(N["RESOLUCION 2275 DE 2023"])
        assert est["estado"] == "derogada" and est["desde"] == date(2026, 5, 14)

    def test_el_4747_esta_compilado_y_su_vigente_no_cambia(self):
        ficha = N["DECRETO 4747 DE 2007"]
        # Qué se cita en su lugar lo decide Jurídica (P-285): por eso sigue en True.
        assert ficha["vigente"] is True
        est = estado_de_la_norma(ficha)
        assert est["estado"] == "compilada" and "4.1.1" in est["en"]
        assert ficha["articulos_compilados"]["11"] == "2.5.3.1.1"
        assert ficha["articulos_compilados"]["21"] == "2.5.3.4.10"
        assert ficha["articulos_no_compilados"] == ["13", "23"]

    def test_el_887_esta_compilado_en_el_2_5_3_6_1(self):
        est = estado_de_la_norma(N["DECRETO 887 DE 2001"])
        assert est["estado"] == "compilada" and "2.5.3.6.1" in est["en"]

    def test_una_sentencia_no_tiene_estado(self):
        assert estado_de_la_norma(N["SENTENCIA T-760 DE 2008"])["estado"] == "sin_dato"

    def test_sin_ficha_no_revienta(self):
        assert estado_de_la_norma(None)["estado"] == "sin_dato"
        assert estado_de_la_norma({})["estado"] == "sin_dato"

    def test_una_fecha_mal_escrita_no_revienta(self):
        ficha = {"vigente": True, "estado": "suspendida", "suspendida_hasta": "pronto"}
        est = estado_de_la_norma(ficha, hoy=date(2026, 12, 1))
        assert est["estado"] == "suspendida" and est["hasta"] is None


# ── 2. El revisor de citas ────────────────────────────────────────────────
class TestElRevisorDeCitas:
    def test_avisa_la_circular_suspendida_en_media(self, hoy_1_de_diciembre):
        [aviso] = _derogadas("CONFORME A LA CIRCULAR 030 DE 2013, LA ENTIDAD DEBE CONCILIAR.")
        assert aviso["severidad"] == "MEDIA"
        assert "suspendida hasta el 28-02-2027" in aviso["detalle"]

    def test_si_el_escrito_ya_dice_que_esta_suspendida_no_avisa(self, hoy_1_de_diciembre):
        texto = "LA CIRCULAR 030 DE 2013, HOY SUSPENDIDA, PREVÉ LAS MESAS DE SANEAMIENTO."
        assert _derogadas(texto) == []

    def test_pasada_la_suspension_no_avisa(self, hoy_1_de_marzo_de_2027):
        assert _derogadas("CONFORME A LA CIRCULAR 030 DE 2013, LA ENTIDAD DEBE CONCILIAR.") == []

    def test_la_revocada_con_la_atencion_despues_es_grave(self):
        [aviso] = _derogadas(
            "SEGÚN LA RESOLUCIÓN 1732 DE 2026 EL SERVICIO ESTÁ HABILITADO.",
            primer_dia_del_servicio="2026-10-15",
        )
        assert aviso["severidad"] == "ALTA" and "revocó" in aviso["detalle"]

    @pytest.mark.parametrize(
        ("dia", "severidad"), [("2026-04-19", "MEDIA"), ("2026-04-20", "ALTA")]
    )
    def test_el_listado_de_exclusiones_viejo(self, dia, severidad):
        [aviso] = _derogadas(
            "LA RESOLUCIÓN 641 DE 2024 NO EXCLUYE EL SERVICIO.", primer_dia_del_servicio=dia
        )
        assert aviso["severidad"] == severidad and "695" in aviso["detalle"]

    @pytest.mark.parametrize(
        ("dia", "severidad"), [("2026-11-05", "MEDIA"), ("2026-11-06", "ALTA")]
    )
    def test_la_740_rige_hasta_el_5_de_noviembre(self, dia, severidad):
        [aviso] = _derogadas(
            "SEGÚN LA RESOLUCIÓN 740 DE 2024 LA ENTIDAD DEBE PAGAR.", primer_dia_del_servicio=dia
        )
        assert aviso["severidad"] == severidad and "1816" in aviso["detalle"]

    @pytest.mark.parametrize(
        "cita",
        [
            "RESOLUCIÓN 695 DE 2026",
            "RESOLUCIÓN 1816 DE 2026",
            "RESOLUCIÓN 948 DE 2026",
            "RESOLUCIÓN 1888 DE 2025",
            "DECRETO 228 DE 2025",
            "LEY 2015 DE 2020",
        ],
    )
    def test_las_vigentes_nuevas_pasan_limpio(self, cita, hoy_1_de_diciembre):
        reporte = verificar_citas(f"CONFORME A LA {cita}, EL HOSPITAL CUMPLIÓ.")
        assert [i for i in reporte["issues"] if i["tipo"].startswith("NORMA_")] == []

    def test_la_2641_no_se_confunde_con_la_641(self):
        """«2641» contiene «641»: la de la CUPS no debe tomar la ficha de las exclusiones."""
        avisos = _derogadas(
            "SEGÚN LA RESOLUCIÓN 2641 DE 2024 EL CÓDIGO EXISTE.",
            primer_dia_del_servicio="2026-06-01",
        )
        assert avisos and all("695" not in a["detalle"] for a in avisos)
        assert any("2706" in a["detalle"] for a in avisos)


# ── 3. Las normas que faltaban, verificadas ───────────────────────────────
NUEVAS = (
    "LEY 2015 DE 2020",
    "DECRETO 228 DE 2025",
    "RESOLUCION 220 DE 2024",
    "RESOLUCION 627 DE 2024",
    "RESOLUCION 636 DE 2024",
    "RESOLUCION 1884 DE 2024",
    "RESOLUCION 1886 DE 2024",
    "RESOLUCION 227 DE 2024",
    "RESOLUCION 740 DE 2024",
    "RESOLUCION 641 DE 2024",
    "RESOLUCION 695 DE 2026",
    "RESOLUCION 1442 DE 2024",
    "RESOLUCION 067 DE 2025",
    "RESOLUCION 1888 DE 2025",
    "RESOLUCION 1799 DE 2026",
    "RESOLUCION 1816 DE 2026",
    "RESOLUCION 1809 DE 2026",
    "RESOLUCION 2493 DE 2026",
    "RESOLUCION 1732 DE 2026",
    "RESOLUCION 2080 DE 2026",
    "RESOLUCION 1563 DE 2026",
    "RESOLUCION 1852 DE 2026",
    "CIRCULAR 034 DE 2026",
)


class TestLasNormasQueFaltaban:
    @pytest.mark.parametrize("clave", NUEVAS)
    def test_estan_y_dicen_de_donde_salieron(self, clave):
        ficha = N[clave]
        assert ficha["verificada"].startswith("01-12-2026"), clave
        assert ficha["titulo"] and ficha["notas"], clave

    @pytest.mark.parametrize("clave", NUEVAS)
    def test_no_traen_articulos_inventados(self, clave):
        """En la Fase 0 entraron sin artículos. Los que tienen ahora los cargó la Fase 1,
        literales y cotejados, y la ficha lo dice (test_la_fase_1_de_la_normativa.py)."""
        if N[clave].get("articulos"):
            assert "(Fase 1, MG-36)" in N[clave]["verificada"], clave

    @pytest.mark.parametrize(
        ("clave", "desde", "por"),
        [
            ("RESOLUCION 1884 DE 2024", "2026-05-14", "948"),
            ("RESOLUCION 740 DE 2024", "2026-11-06", "1816"),
            ("RESOLUCION 641 DE 2024", "2026-04-20", "695"),
            ("RESOLUCION 1732 DE 2026", "2026-09-08", "2080"),
        ],
    )
    def test_las_que_ya_no_rigen_dicen_por_cual_y_desde_cuando(self, clave, desde, por):
        ficha = N[clave]
        assert ficha["vigente"] is False
        assert ficha["derogada_desde"] == desde and por in ficha["derogada_por"]

    def test_el_epigrafe_es_el_literal(self):
        assert N["RESOLUCION 2080 DE 2026"]["titulo"] == (
            "Por la cual se revoca la Resolución número 1732 de 2026"
        )
        assert N["RESOLUCION 227 DE 2024"]["titulo"].endswith("para la vigencia 2023")

    def test_el_catalogo_crecio_con_lo_verificado(self):
        verificadas = sum(1 for f in N.values() if isinstance(f, dict) and f.get("verificada"))
        assert len(N) >= 177 and verificadas >= 132


# ── 4. Los textos que no eran literales ───────────────────────────────────
def _art(clave: str, numero: str) -> dict:
    return N[clave]["articulos"][numero]


class TestLosTextosLiteralesCorregidos:
    def test_4747_art11_dice_posponer_la_atencion_inicial(self):
        texto = _art("DECRETO 4747 DE 2007", "11")["texto"]
        assert "posponer la atención inicial de urgencias" in texto
        assert "negar la atención" not in texto

    def test_4747_art23_ya_no_esta_cortado(self):
        texto = _art("DECRETO 4747 DE 2007", "23")["texto"]
        assert "registro conjunto de trazabilidad de la factura" in texto

    def test_1751_art2_dice_el_acceso_a(self):
        assert "Comprende el acceso a los servicios" in _art("LEY 1751 DE 2015", "2")["texto"]

    def test_1751_art15_trae_los_criterios_completos(self):
        texto = _art("LEY 1751 DE 2015", "15")["texto"]
        assert "no relacionado con la recuperación o mantenimiento de la capacidad" in texto
        assert "seguridad y eficacia clínica;" in texto

    def test_1438_art126_es_el_de_la_ley(self):
        art = _art("LEY 1438 DE 2011", "126")
        assert art["texto"].startswith("Adiciónense los literales e), f) y g)")
        assert "devoluciones o glosas a las facturas" in art["texto"]
        assert "Ley 1949 de 2019" in art["aplicacion"]

    def test_1122_art13_trae_la_condicion_del_subsidiado(self):
        texto = _art("LEY 1122 DE 2007", "13")["texto"]
        assert "treinta días (30) siguientes" in texto
        assert "siempre y cuando haya recibido los recursos del ente territorial" in texto

    def test_1164_art26_es_el_vigente(self):
        assert _art("LEY 1164 DE 2007", "26")["texto"].startswith("Es el conjunto de acciones")

    def test_887_es_el_del_decreto(self):
        texto = _art("DECRETO 887 DE 2001", "1")["texto"]
        assert texto.startswith("El artículo 1o. del Decreto 2423 de 1996, quedará así")
        assert "Compilado en el Decreto 780" not in texto

    def test_871_sin_la_coma_de_mas(self):
        texto = N["CODIGO DE COMERCIO - ARTICULO 871"]["texto"]
        assert "de buena fe y, en consecuencia" in texto
        assert N["CODIGO DE COMERCIO - ARTICULO 871"]["verificada"]
        assert N["CODIGO CIVIL - ARTICULO 1602"]["verificada"]

    def test_4725_el_35_ya_no_arrastra_otros_articulos(self):
        arts = N["DECRETO 4725 DE 2005"]["articulos"]
        assert "corpus confundió" not in arts["art_35"]["texto"]
        assert arts["art_35"]["texto"].endswith("facilitados por el fabricante.")
        assert arts["art_31"]["texto"].startswith("Los registros sanitarios")
        assert arts["art_32"]["texto"].startswith("Las renovaciones")

    def test_1885_tiene_su_articulo_1_y_sin_el_sic_adentro(self):
        arts = N["RESOLUCION 1885 DE 2024"]["articulos"]
        # La resolución tiene tres artículos; el 2 y el 3 los cargó la Fase 1.
        assert list(arts) == ["1", "2", "3"]
        assert "[sic" not in arts["1"]["texto"]
        assert "aplacarse los términos del artículo 57" in arts["1"]["texto"]

    def test_la_circular_047_dice_su_asunto_y_de_donde_sale_la_uvb(self):
        ficha = N["CIRCULAR 047 DE 2025"]
        assert ficha["titulo"].startswith("Indexación de Tarifas del Manual de Régimen Tarifario")
        assert "3488 de 2025" in ficha["notas"] and "12.110" in ficha["notas"]


# ── 5. Las notas de trabajo, fuera de «para qué sirve» ───────────────────
_NOTA_DE_REVISOR = re.compile(
    r"(?i)refutar|otro revisor|fui yo mismo|para guardarlos aparte|el corpus (confundi|est[aá] mal)"
)


class TestNotasDeTrabajoFueraDeLaAplicacion:
    def test_ningun_texto_ni_aplicacion_trae_notas_de_revisor(self):
        for clave, ficha in N.items():
            for numero, art in (ficha.get("articulos") or {}).items():
                for campo in ("texto", "aplicacion", "titulo"):
                    valor = str((art or {}).get(campo) or "")
                    assert not _NOTA_DE_REVISOR.search(valor), (clave, numero, campo)

    def test_las_notas_se_guardaron_aparte(self):
        guardadas = sum(
            1
            for ficha in N.values()
            for art in (ficha.get("articulos") or {}).values()
            if (art or {}).get("nota_de_verificacion")
        )
        assert guardadas >= 18

    def test_la_biblioteca_no_las_muestra_como_para_que_sirve(self):
        ficha = b._ficha("LEY 80 DE 1993", N["LEY 80 DE 1993"], "23")
        assert not _NOTA_DE_REVISOR.search(ficha["aplicacion"])


# ── 6. Las familias IN y ME, y la biblioteca ──────────────────────────────
class TestLasFamiliasINyME:
    @pytest.mark.parametrize("codigo", ["IN0101", "ME0101"])
    def test_reciben_el_plan_de_beneficios_vigente(self, codigo):
        normas = normas_relevantes_para_codigo(codigo)
        assert "RESOLUCION 5269 DE 2017" not in normas
        assert "RESOLUCION 2765 DE 2025" in normas


class TestLaBiblioteca:
    def test_la_suspendida_se_dice_en_ambar(self, hoy_1_de_diciembre):
        est = b.estado_de(N["CIRCULAR 030 DE 2013"])
        assert est["vigente"] is None and est["estado"] == "Suspendida"
        assert "hasta el 28-02-2027" in est["derogada"]

    def test_la_compilada_tambien(self):
        est = b.estado_de(N["DECRETO 4747 DE 2007"])
        assert est["vigente"] is None and est["estado"] == "Compilada en otra norma"
        assert "Decreto 780 de 2016" in est["derogada"]

    def test_la_revocada_se_dice_como_no_vigente(self):
        est = b.estado_de(N["RESOLUCION 1732 DE 2026"])
        assert est["vigente"] is False and "revocó" in est["derogada"]
