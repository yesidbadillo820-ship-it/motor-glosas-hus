"""Fase 2 del plan de normativa (MG-36): el mapa de defensa de cada familia de glosa.

Yesid, 02-12-2026: «dale, arranca la fase 2» (TA, SO, AU y los plazos), y el mismo día
«dale, sigue con CO, CL y FA». Los mapas son dato
(`app/services/mapa_de_defensa.py`) y todavía son BORRADOR: no le llegan a la IA hasta
que alguien los valide (P-284). Estas pruebas cuidan tres cosas:

- **Cada artículo que cita un mapa está cargado, rige y dice, letra por letra, lo que
  el mapa le atribuye.** Si alguien cambia el texto del catálogo, la prueba lo dice.
- **Cada hallazgo sobre lo que hoy le dice el motor a la IA apunta a un texto que de
  verdad está en el motor.** Cuando se corrija ese texto (P-288), la prueba avisa para
  que el hallazgo se marque como resuelto: no se queda un hallazgo viejo en el mapa.
- **Ningún mapa le llega a la IA mientras sea borrador.**
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

from app.services import glosa_ia_prompts, glosa_service
from app.services import mapa_de_defensa as M
from app.services.catalogo_glosas import CATALOGO_COMPLETO
from app.services.normativa_completa import _TODAS_LAS_NORMAS as N
from app.services.normativa_completa import rige_el_dia

RAIZ = Path(__file__).resolve().parents[2]
PIEZAS = (
    "que_prueba_la_entidad",
    "defensa_juridica",
    "defensa_administrativa",
    "defensa_clinica",
    "argumentos_de_la_entidad",
    "ratificacion",
    "cuando_conviene_aceptar",
)
CITAS = [
    pytest.param(c, id=f"{fam}-{c['norma']}-{c['articulo']}-{i}")
    for fam, m in M.MAPAS.items()
    for i, c in enumerate(m["defensa_juridica"])
]
HALLAZGOS = [
    pytest.param(h, id=f"{fam}-{i}")
    for fam, m in M.MAPAS.items()
    for i, h in enumerate(m["lo_que_hoy_dice_el_motor"])
]


def _plantillas() -> dict[str, str]:
    datos = json.loads((RAIZ / "data/plantillas_hus_base.json").read_text("utf-8"))
    return {p["codigo_glosa"]: p["argumento"] for p in datos["plantillas"]}


def _fuente(donde: dict) -> str:
    if "prompt" in donde:
        return getattr(glosa_ia_prompts, donde["prompt"])
    if "plantilla" in donde:
        return _plantillas()[donde["plantilla"]]
    if "texto_fijo" in donde:
        return getattr(glosa_service, donde["texto_fijo"])(25, "02-01-2026", "10-03-2026")
    raise AssertionError(f"no sé dónde buscar: {donde}")


# ── 1. Los mapas ───────────────────────────────────────────────────────────
class TestLosMapas:
    def test_van_las_seis_familias_y_los_plazos(self):
        assert list(M.MAPAS) == ["TA", "SO", "AU", "CO", "CL", "FA", "PLAZOS"]

    def test_el_orden_es_el_de_la_plata(self):
        """Medición del 30-09-2026 (`tools\\CONTAR_GLOSAS_POR_FAMILIA.cmd`)."""
        con_plata = [m["plata_30_09"]["valor"] for m in M.MAPAS.values() if m["plata_30_09"]]
        assert con_plata == sorted(con_plata, reverse=True)
        assert con_plata == [314467912, 250865304, 173253459, 40903920, 22264675, 19607695]

    def test_las_seis_son_toda_la_plata_con_codigo(self):
        """El total con código de la medición: 4.691 conceptos y $7.679.439.012, menos los
        1.429 conceptos sin código ($6.858.076.047). Si los mapas no suman eso, un número
        se copió mal."""
        con_plata = [m["plata_30_09"] for m in M.MAPAS.values() if m["plata_30_09"]]
        assert sum(p["valor"] for p in con_plata) == M.PLATA_CON_CODIGO_30_09["valor"]
        assert sum(p["conceptos"] for p in con_plata) == M.PLATA_CON_CODIGO_30_09["conceptos"]
        assert M.PLATA_CON_CODIGO_30_09 == {
            "conceptos": 4691 - 1429,
            "valor": 7679439012 - 6858076047,
        }

    @pytest.mark.parametrize("familia", list(M.MAPAS))
    def test_cada_mapa_trae_sus_piezas(self, familia):
        mapa = M.MAPAS[familia]
        for pieza in PIEZAS:
            assert mapa[pieza], (familia, pieza)
        assert mapa["lo_que_hoy_dice_el_motor"], familia

    @pytest.mark.parametrize("familia", ["TA", "SO", "AU", "CO", "CL", "FA"])
    def test_las_familias_son_del_manual(self, familia):
        assert any(k.startswith(familia) and len(k) > 2 for k in CATALOGO_COMPLETO)

    @pytest.mark.parametrize("familia", list(M.MAPAS))
    def test_todos_son_borrador_mientras_nadie_los_valide(self, familia):
        """P-284: quién valida. Sin respuesta, ninguno se da por validado."""
        assert M.MAPAS[familia]["estado"] == M.BORRADOR
        assert M.MAPAS[familia]["validado_por"] is None

    def test_ningun_mapa_le_llega_a_la_ia(self):
        """Se conecta cuando haya un mapa validado y probado con un caso real (sección 6
        del plan). Hoy ni el prompt ni el servicio de glosas lo usan."""
        for modulo in (glosa_ia_prompts, glosa_service):
            assert "mapa_de_defensa" not in inspect.getsource(modulo), modulo.__name__


# ── 2. La defensa jurídica: artículos literales que rigen ──────────────────
class TestLaDefensaJuridica:
    @pytest.mark.parametrize("cita", CITAS)
    def test_el_articulo_dice_lo_que_el_mapa_le_atribuye(self, cita):
        assert M.la_cita_es_literal(cita), (cita["norma"], cita["articulo"], cita["dice"])

    @pytest.mark.parametrize("cita", CITAS)
    def test_la_norma_rige(self, cita):
        assert rige_el_dia(N[cita["norma"]]), cita["norma"]

    @pytest.mark.parametrize("cita", CITAS)
    def test_dice_para_que_sirve(self, cita):
        assert len(cita["sirve_para"]) > 20

    def test_cada_respuesta_apunta_a_un_articulo_cargado(self):
        for familia, mapa in M.MAPAS.items():
            for argumento in mapa["argumentos_de_la_entidad"]:
                for norma, articulo in argumento["con"]:
                    assert M.texto_de_la_cita(norma, articulo), (familia, norma, articulo)

    def test_un_pedazo_que_el_articulo_no_trae_no_pasa(self):
        falsa = {"norma": "LEY 1438 DE 2011", "articulo": "57", "dice": "treinta (30) días"}
        assert not M.la_cita_es_literal(falsa)

    def test_un_articulo_que_no_esta_cargado_no_pasa(self):
        sin_cargar = {"norma": "LEY 1751 DE 2015", "articulo": "14", "dice": "urgencia"}
        assert not M.la_cita_es_literal(sin_cargar)

    def test_el_mapa_de_au_trae_el_no_podra_formular_glosa(self):
        dice = " ".join(c["dice"] for c in M.MAPAS["AU"]["defensa_juridica"])
        assert "no podrá formular glosa" in dice
        assert "se entenderá como autorizado" in dice

    def test_el_mapa_de_los_plazos_trae_la_aceptacion_tacita(self):
        citas = {(c["norma"], c["articulo"]) for c in M.MAPAS["PLAZOS"]["defensa_juridica"]}
        assert ("DECRETO 780 DE 2016", "2.5.3.4.4.3") in citas

    def test_el_mapa_de_co_dice_quien_paga_pasados_los_topes(self):
        dice = " ".join(
            c["dice"] for c in M.MAPAS["CO"]["defensa_juridica"] if c["articulo"] == "2.6.1.4.2.3"
        )
        assert "serán asumidos por la entidad promotora de salud" in dice

    def test_el_mapa_de_cl_lleva_la_conciliacion_del_art_57(self):
        dice = " ".join(
            c["dice"] for c in M.MAPAS["CL"]["defensa_juridica"] if c["norma"] == "LEY 1438 DE 2011"
        )
        assert "facultad de conciliación o jurisdiccional" in dice

    def test_el_mapa_de_fa_trae_la_tasa_de_los_intereses(self):
        citas = {(c["norma"], c["articulo"]) for c in M.MAPAS["FA"]["defensa_juridica"]}
        assert ("LEY 1438 DE 2011", "56") in citas
        assert ("DECRETO 780 DE 2016", "2.5.3.4.5.7") in citas


# ── 3. Lo que hoy le dice el motor a la IA ─────────────────────────────────
class TestLoQueHoyDiceElMotor:
    @pytest.mark.parametrize("hallazgo", HALLAZGOS)
    def test_el_texto_que_se_revisa_esta_en_el_motor(self, hallazgo):
        """Si falla, alguien cambió ese texto: marque el hallazgo como resuelto o
        actualícelo, y anótelo en la P-288."""
        assert M.esta_en(hallazgo["fragmento"], _fuente(hallazgo["donde"]))

    @pytest.mark.parametrize("hallazgo", HALLAZGOS)
    def test_cada_hallazgo_dice_como_quedo_y_por_que(self, hallazgo):
        assert hallazgo["estado"] in M.ESTADOS
        assert len(hallazgo["que_falta"]) > 20

    def test_los_hallazgos_que_van_a_juridica(self):
        """Los que contradicen el texto verificado, uno por familia como mínimo."""
        sin_sustento = {
            fam
            for fam, m in M.MAPAS.items()
            for h in m["lo_que_hoy_dice_el_motor"]
            if h["estado"] == "SIN_SUSTENTO"
        }
        assert sin_sustento == {"SO", "AU", "PLAZOS", "CL", "FA"}

    def test_la_ficha_de_la_t_121_sigue_diciendo_que_no_trata_de_las_guias(self):
        """El hallazgo del módulo CL se apoya en la ficha verificada. Si alguien la cambia,
        hay que revisar el hallazgo y la pregunta de la P-289."""
        assert (
            "NO trata sobre las Guias de Practica Clinica" in N["SENTENCIA T-121 DE 2015"]["ratio"]
        )

    def test_la_ficha_de_la_res_2335_dice_que_no_es_del_rips(self):
        assert "ni para RIPS" in N["RESOLUCION 2335 DE 2023"]["notas"]


# ── 4. Las preguntas para Jurídica ─────────────────────────────────────────
class TestLasPreguntas:
    @pytest.mark.parametrize("pregunta", M.PREGUNTAS, ids=lambda p: p["texto"][:30])
    def test_cada_una_dice_de_que_mapa_sale(self, pregunta):
        assert pregunta["mapa"] in M.MAPAS
        esperado = "P-289" if pregunta["mapa"] in ("CO", "CL", "FA") else "P-288"
        assert pregunta["registro"] == esperado

    def test_seis_de_la_p_288_y_siete_de_la_p_289(self):
        registros = [p["registro"] for p in M.PREGUNTAS]
        assert registros == ["P-288"] * 6 + ["P-289"] * 7

    def test_cada_mapa_con_un_hallazgo_sin_sustento_tiene_su_pregunta(self):
        for familia, mapa in M.MAPAS.items():
            if any(h["estado"] == "SIN_SUSTENTO" for h in mapa["lo_que_hoy_dice_el_motor"]):
                assert M.preguntas_de([familia]), familia

    def test_solo_las_de_los_mapas_pedidos(self):
        de_co_cl_fa = M.preguntas_de(["CO", "CL", "FA"])
        assert len(de_co_cl_fa) == 7
        assert all(p["texto"] in de_co_cl_fa for p in M.PREGUNTAS if p["registro"] == "P-289")
        assert not any(p["texto"] in de_co_cl_fa for p in M.PREGUNTAS if p["registro"] == "P-288")
