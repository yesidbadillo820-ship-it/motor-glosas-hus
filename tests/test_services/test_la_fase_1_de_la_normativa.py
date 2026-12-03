"""Fase 1 del plan de normativa (MG-36, 01-12-2026): las fichas del nivel A y lo que recibe la IA.

Yesid, 01-12-2026: «dale, arranca la fase 1». Lo que se hizo:

- **Las fichas.** 71 artículos de 20 normas, con su texto literal sacado del normograma
  de la Supersalud y cotejado, su título, «para qué sirve» y, donde aplica, las familias
  de glosa para las que se le dan a la IA (`familias`) y el pedazo literal que la IA
  recibe cuando lo que importa no está al comienzo (`pedazo_para_la_ia`).
- **La conexión.** A la IA le llegan, de cada norma, los artículos de la familia de la
  glosa (`articulos_para_la_familia`), y no se le da una norma que no regía el primer
  día de la atención (`rige_el_dia`). A la AU se le suma la Res. 2335 de 2023, y a CO,
  IN y ME el plan de beneficios de 2025 (Res. 2718 de 2024) junto al de 2026.
- **El revisor de citas.** Al cargar un artículo se apagaba el aviso «no verificable», y
  la paráfrasis falsa de ese artículo pasaba callada (papel c08 de la 549506). Ahora lo
  que la cita le atribuye se compara con el texto del artículo.

Las pruebas que dependen del día fijan la fecha.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from app.services.citation_verifier import _RE_PUNTOS_SUSPENSIVOS, _normalizar, verificar_citas
from app.services.glosa_ia_prompts import build_user_prompt
from app.services.normativa_completa import (
    _TODAS_LAS_NORMAS as N,
    articulos_para_la_familia,
    normas_relevantes_para_codigo,
    rige_el_dia,
)

RAIZ = Path(__file__).resolve().parents[2]

#: Las normas que la Fase 1 cargó, con sus artículos y el último artículo de cada una.
FASE_1 = {
    "RESOLUCION 2284 DE 2023": ([str(i) for i in range(1, 14)], 13),
    "RESOLUCION 1885 DE 2024": (["2", "3"], 3),
    "RESOLUCION 627 DE 2024": (["1", "2"], 2),
    "RESOLUCION 636 DE 2024": (["1", "2", "3"], 3),
    "RESOLUCION 1886 DE 2024": (["1", "2", "3", "4"], 4),
    "RESOLUCION 2335 DE 2023": (["6", "7", "8", "9", "10", "19", "20", "21"], 21),
    "RESOLUCION 948 DE 2026": (["1", "4", "8", "15", "23"], 23),
    "LEY 2015 DE 2020": (["1", "2", "16"], 16),
    "RESOLUCION 1442 DE 2024": (["1", "3", "4"], 4),
    "DECRETO 228 DE 2025": (["2", "3"], 3),
    "RESOLUCION 1888 DE 2025": (["1", "6", "7"], 7),
    "RESOLUCION 1799 DE 2026": (["1", "4", "5"], 5),
    "RESOLUCION 1816 DE 2026": (["1", "14", "46", "60"], 60),
    "RESOLUCION 740 DE 2024": (["1", "53"], 53),
    "RESOLUCION 641 DE 2024": (["1", "2", "3"], 3),
    "RESOLUCION 067 DE 2025": (["1", "27"], 27),
    "RESOLUCION 227 DE 2024": (["1", "2", "3"], 3),
    "RESOLUCION 2493 DE 2026": (["1", "2"], 2),
    "RESOLUCION 1884 DE 2024": (["2", "3"], 3),
    "RESOLUCION 2718 DE 2024": (["3", "14", "113"], 113),
}
# 01-12-2026 (el Decreto 780 y la Ley 100): con la SA, seguimiento de acuerdos, que
# también es del Manual Único (el catálogo de glosas tiene 9 códigos SA). El art. 168
# de la Ley 100 lleva todas las familias.
FAMILIAS_DE_GLOSA = {"FA", "TA", "SO", "AU", "CO", "CL", "SA", "PE", "IN", "ME", "DE"}


@pytest.fixture
def hoy_1_de_diciembre(monkeypatch):
    monkeypatch.setattr(
        "app.core.tz.ahora_bogota", lambda: datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
    )


def _bloque(codigo: str, glosa: str, dia=None, eps: str = "NUEVA EPS") -> str:
    p = build_user_prompt(
        texto_glosa=glosa, contexto_pdf="", codigo=codigo, eps=eps, primer_dia_del_servicio=dia
    )
    i = p.find("[NORMATIVA CON TEXTO LITERAL")
    return p[i : p.find("\n\n", i)] if i >= 0 else ""


def _es_texto_del_articulo(pedazo: str, texto: str) -> bool:
    """Cada trozo del pedazo (partido en los «(…)») está en el texto, entero y en orden."""
    plano, desde = _normalizar(texto), 0
    for trozo in _RE_PUNTOS_SUSPENSIVOS.split(pedazo):
        t = _normalizar(trozo).strip()
        if not t:
            continue
        m = re.compile(r"(?<!\w)" + re.escape(t) + r"(?!\w)").search(plano, desde)
        if not m:
            return False
        desde = m.end()
    return True


# ── 1. Las fichas ──────────────────────────────────────────────────────────
class TestLasFichas:
    @pytest.mark.parametrize("clave", sorted(FASE_1))
    def test_cada_norma_dice_de_donde_salieron_sus_articulos(self, clave):
        arts, ultimo = FASE_1[clave]
        ficha = N[clave]
        assert "(Fase 1, MG-36)" in ficha["verificada"], clave
        assert set(arts) <= set(ficha["articulos"]), clave
        assert ficha["ultimo_articulo"] == ultimo, clave
        assert "normograma.supersalud.gov.co" in ficha["ultimo_articulo_fuente"], clave

    @pytest.mark.parametrize("clave", sorted(FASE_1))
    def test_completos_solo_si_estan_todos(self, clave):
        ficha = N[clave]
        todos = all(str(i) in ficha["articulos"] for i in range(1, ficha["ultimo_articulo"] + 1))
        assert bool(ficha.get("articulos_completos")) == todos, clave

    @pytest.mark.parametrize("clave", sorted(FASE_1))
    def test_cada_articulo_trae_texto_titulo_y_para_que_sirve(self, clave):
        for num in FASE_1[clave][0]:
            art = N[clave]["articulos"][num]
            assert art["texto"] and "\n" not in art["texto"], (clave, num)
            assert art["titulo"] and art["aplicacion"] and art["keywords"], (clave, num)
            # Las notas del editor del normograma no son texto de la norma.
            assert not re.search(r"Notas de Vigencia|Concordancias|Publ[íi]quese", art["texto"])

    def test_los_pedazos_son_texto_literal_de_su_articulo(self):
        vistos = 0
        for clave, ficha in N.items():
            for num, art in (ficha.get("articulos") or {}).items():
                if art.get("pedazo_para_la_ia"):
                    vistos += 1
                    assert _es_texto_del_articulo(art["pedazo_para_la_ia"], art["texto"]), (
                        clave,
                        num,
                    )
        assert vistos >= 6  # 2284 arts. 3, 4 y 6; 2335 arts. 8 y 9; 2718 art. 3

    def test_las_familias_son_de_la_res_2284(self):
        for clave, ficha in N.items():
            for num, art in (ficha.get("articulos") or {}).items():
                assert set(art.get("familias") or ()) <= FAMILIAS_DE_GLOSA, (clave, num)

    def test_lo_que_dice_cada_articulo_clave(self):
        r2284 = N["RESOLUCION 2284 DE 2023"]["articulos"]
        assert "no podrán exigir soportes adicionales" in r2284["3"]["texto"]
        assert "son taxativas" in r2284["4"]["texto"]
        assert "intereses moratorios" in r2284["4"]["texto"]
        assert "porcentajes globales de glosa" in r2284["4"]["texto"]
        assert "cinco (5) días hábiles" in r2284["6"]["texto"]
        assert "1o de febrero de 2025" in r2284["12"]["texto"]
        r2335 = N["RESOLUCION 2335 DE 2023"]["articulos"]
        assert "no podrá formular glosa a la factura" in r2335["8"]["texto"]
        assert "sin que esta pueda glosar la factura" in r2335["9"]["texto"]
        assert "sesenta (60) días calendario" in r2335["10"]["texto"]
        assert "a partir del 1 de abril de 2026" in r2335["20"]["texto"]
        assert (
            "veintidós (22) días hábiles" in N["RESOLUCION 948 DE 2026"]["articulos"]["15"]["texto"]
        )
        assert "36" in N["RESOLUCION 1442 DE 2024"]["articulos"]["3"]["texto"]

    def test_el_art_5_de_la_2284_quedo_completo(self):
        """Le faltaba la última oración, la de la auditoría contratada con un tercero."""
        texto = N["RESOLUCION 2284 DE 2023"]["articulos"]["5"]["texto"]
        assert "prácticas dilatorias no autorizadas" in texto
        assert texto.endswith("sin que haya lugar a exigir condiciones o requisitos adicionales.")

    def test_desde_cuando_se_aplican_los_planes_y_las_autorizaciones(self):
        assert N["RESOLUCION 2765 DE 2025"]["rige_desde"] == "2026-01-01"
        assert N["RESOLUCION 2718 DE 2024"]["rige_desde"] == "2025-01-01"
        assert N["RESOLUCION 2718 DE 2024"]["derogada_desde"] == "2026-01-01"
        assert N["RESOLUCION 2335 DE 2023"]["rige_desde"] == "2025-02-01"
        assert "grupo 1" in N["RESOLUCION 2335 DE 2023"]["rige_desde_por"]


# ── 2. rige_el_dia ─────────────────────────────────────────────────────────
class TestRigeElDia:
    def test_la_norma_que_aun_no_se_aplicaba(self):
        assert not rige_el_dia(N["RESOLUCION 2765 DE 2025"], date(2025, 12, 31))
        assert rige_el_dia(N["RESOLUCION 2765 DE 2025"], date(2026, 1, 1))

    def test_la_derogada_rige_hasta_el_dia_anterior(self):
        assert rige_el_dia(N["RESOLUCION 2718 DE 2024"], date(2025, 12, 31))
        assert not rige_el_dia(N["RESOLUCION 2718 DE 2024"], date(2026, 1, 1))

    def test_derogada_sin_fecha_no_rige(self):
        assert not rige_el_dia({"vigente": False}, date(2020, 1, 1))

    def test_sin_dato_se_da_por_vigente(self):
        assert rige_el_dia({}, date(2001, 1, 1))
        assert rige_el_dia(None, date(2001, 1, 1))

    def test_acepta_fecha_con_hora_y_texto(self):
        assert rige_el_dia(N["RESOLUCION 2718 DE 2024"], datetime(2025, 6, 1, 8, 0))
        assert rige_el_dia(N["RESOLUCION 2718 DE 2024"], "2025-06-01")

    def test_sin_dia_mira_hoy(self, hoy_1_de_diciembre):
        assert rige_el_dia(N["RESOLUCION 2765 DE 2025"])
        assert not rige_el_dia(N["RESOLUCION 2718 DE 2024"])


# ── 3. articulos_para_la_familia ───────────────────────────────────────────
class TestArticulosParaLaFamilia:
    def test_sin_familias_en_la_ficha_van_todos_en_su_orden(self):
        arts = list(N["LEY 1751 DE 2015"]["articulos"].items())
        assert articulos_para_la_familia(arts, "CO0101") == arts

    def test_van_los_de_la_familia_y_primero_el_propio(self):
        arts = list(N["RESOLUCION 2284 DE 2023"]["articulos"].items())
        assert [k for k, _ in articulos_para_la_familia(arts, "SO0101")] == ["3", "4"]
        assert [k for k, _ in articulos_para_la_familia(arts, "FA0201")] == ["4"]
        assert [k for k, _ in articulos_para_la_familia(arts, "DE5001")] == ["5", "6", "4"]

    def test_el_que_viene_al_caso_va_adelante_una_sola_vez(self):
        arts = list(N["RESOLUCION 2284 DE 2023"]["articulos"].items())
        r = [k for k, _ in articulos_para_la_familia(arts, "SO0201", primero={"5"})]
        assert r == ["5", "3", "4"]


# ── 4. Lo que recibe la IA ─────────────────────────────────────────────────
_AU = "SERVICIO PRESTADO SIN AUTORIZACION DE LA EPS. NO SE EVIDENCIA SOLICITUD."
_CO = "MEDICAMENTO NO INCLUIDO EN EL PLAN DE BENEFICIOS"


class TestLoQueRecibeLaIA:
    def test_la_au_recibe_lo_que_dicen_los_arts_8_y_9_de_la_2335(self):
        b = _bloque("AU0101", _AU, date(2026, 3, 10))
        assert "Art. 8 Resolucion 2335" in b and "Art. 9 Resolucion 2335" in b
        assert "no podrá formular glosa a la factura" in b
        assert "sin que esta pueda glosar la factura" in b

    def test_la_au_de_antes_del_grupo_1_no_la_recibe(self):
        assert "2335" not in _bloque("AU0101", _AU, date(2024, 11, 10))

    def test_la_so_recibe_los_arts_3_y_4_de_la_2284(self):
        b = _bloque("SO0101", "FALTA SOPORTE DE LA FACTURA: NO ADJUNTA HISTORIA CLINICA")
        assert "Art. 3 Resolución 2284 de 2023" in b and "Art. 4 Resolución 2284 de 2023" in b
        assert "no podrán exigir soportes adicionales" in b
        assert "son taxativas" in b

    def test_la_fa_recibe_el_art_4(self):
        b = _bloque("FA0201", "SE GLOSA LA ESTANCIA COBRADA DOS VECES")
        assert "Art. 4 Resolución 2284 de 2023" in b
        assert "Art. 3 Resolución 2284" not in b and "Art. 1 Resolución 2284" not in b

    def test_la_devolucion_recibe_los_arts_5_y_6(self):
        b = _bloque("DE5001", "SE DEVUELVE LA FACTURA POR NO HABER PASADO POR LA MALLA VALIDADORA")
        assert "Art. 5 Resolución 2284 de 2023" in b and "Art. 6 Resolución 2284 de 2023" in b

    def test_el_art_5_va_primero_si_la_glosa_habla_de_radicacion(self):
        b = _bloque(
            "SO0201",
            "SE DEVUELVE LA CUENTA: PARA RADICAR LA FACTURA DEBE SURTIR ANTES LA AUDITORIA PREVIA",
        )
        assert b.index("Art. 5 Resolución 2284") < b.index("Art. 3 Resolución 2284")

    def test_el_plan_de_beneficios_es_el_del_ano_de_la_atencion(self):
        de_2025 = _bloque("CO0101", _CO, date(2025, 6, 1))
        assert "Resolución 2718 de 2024" in de_2025 and "2765" not in de_2025
        assert "1. Integralidad." in de_2025
        de_2026 = _bloque("CO0101", _CO, date(2026, 2, 1))
        assert "2765" in de_2026 and "2718" not in de_2026

    def test_sin_fecha_el_plan_de_hoy(self, hoy_1_de_diciembre):
        b = _bloque("CO0101", _CO)
        assert "2765" in b and "2718" not in b

    def test_a_la_arl_no_le_llega_ningun_plan_de_beneficios(self):
        assert "RESOLUCION 2718 DE 2024" in normas_relevantes_para_codigo("CO0101")
        b = _bloque("CO0101", _CO, date(2025, 6, 1), eps="POSITIVA COMPAÑIA DE SEGUROS ARL")
        assert "2718" not in b and "2765" not in b


# ── 5. El revisor de citas, con los artículos cargados ─────────────────────
def _no_verificables(texto: str) -> list[dict]:
    return [
        i
        for i in verificar_citas(texto, evidencia="")["issues"]
        if i["tipo"] == "ARTICULO_NO_VERIFICABLE"
    ]


class TestElRevisorConLosArticulosCargados:
    def test_el_papel_c08_sigue_marcado(self):
        """«RESOLUCIÓN 2284/2023, ARTÍCULO 1, QUE DELIMITA LOS CRITERIOS DE EXCLUSIÓN»:
        el art. 1 es el objeto de la resolución. Antes se marcaba por no estar cargado."""
        casos = json.loads((RAIZ / "tests/golden/casos_glosas.json").read_text("utf-8"))
        c08 = next(c for c in casos["papeles_reales"] if c["id"].startswith("real_549506_c08"))
        marcados = [i for i in _no_verificables(c08["texto"]) if "2284" in i["cita"]]
        assert len(marcados) == 1 and marcados[0]["severidad"] == "BAJA"
        assert "DELIMITA LOS CRITERIOS DE EXCLUSIÓN" in marcados[0]["detalle"]

    def test_la_atribucion_que_si_es_del_articulo_no_se_marca(self):
        texto = "EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, QUE REGULA EL TRÁMITE DE GLOSAS, ES CLARO."
        assert not _no_verificables(texto)

    def test_lo_que_dice_el_escrito_no_se_le_atribuye_al_articulo(self):
        texto = "(ART. 2 LEY 1751 DE 2015) SE REAFIRMA QUE LA COBERTURA ES INTEGRAL."
        assert not _no_verificables(texto)
        assert not _no_verificables("LEY 1438 DE 2011, ARTÍCULO 57, SE REAFIRMA LA LEGITIMIDAD.")

    def test_lo_que_va_entre_comillas_lo_mira_la_cita_literal(self):
        texto = (
            'EL ART. 57 LEY 1438 DE 2011, QUE ESTABLECE: "LA CARGA DE LA PRUEBA ES DEL PAGADOR".'
        )
        assert not _no_verificables(texto)

    def test_la_paráfrasis_falsa_de_un_articulo_cargado_se_marca(self):
        texto = (
            "EL DECRETO 4747 DE 2007 ARTÍCULO 20 EXIGE DEMOSTRACIÓN PROBATORIA DE NEXO CAUSAL, "
            "CARGA QUE CORRESPONDE A LA ENTIDAD."
        )
        [aviso] = _no_verificables(texto)
        assert aviso["severidad"] == "BAJA" and "NEXO CAUSAL" in aviso["detalle"].upper()

    def test_la_plantilla_de_radicacion_ya_no_sale_como_cita_falsa(self):
        """La plantilla FA-G02 transcribe los 22 días hábiles: es el texto del art. 15 de
        la Res. 948 de 2026. Sin ese artículo cargado salía como cita literal falsa."""
        plantillas = json.loads((RAIZ / "data/plantillas_hus_base.json").read_text("utf-8"))
        arg = next(
            p["argumento"] for p in plantillas["plantillas"] if "22 DÍAS HÁBILES" in p["titulo"]
        )
        tipos = {i["tipo"] for i in verificar_citas(arg, evidencia="")["issues"]}
        assert "CITA_LITERAL_FALSA" not in tipos
        # Sigue avisando que cita la Res. 2275 de 2023, derogada por la 948 (P-285).
        assert "NORMA_DEROGADA" in tipos
