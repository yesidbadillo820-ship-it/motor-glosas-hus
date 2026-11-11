"""La batería masiva de la IA: 500 glosas inventadas de todas las entidades (10-11-2026).

Lo pidió Yesid: «dame 500 glosas inventadas donde haya de todo, tarifas,
soportes...etc, y que sean de todas las entidades que traiga numeros». La arma
`tools/generar_bateria_ia_masiva.py` y la corre `tools/probar_ia.py --bateria 4`.

Lo que se vigila aquí: que el archivo sea el que sale del generador, que cada
caso solo use chequeos que existen, que los códigos sean del catálogo y los CUPS
del catálogo del HUS, que las cifras y las fechas cuadren, que el régimen de cada
entidad sea el que el motor le reconoce, y que no haya un paciente ni una
factura de verdad.
"""

from __future__ import annotations

import gzip
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))
sys.path.insert(0, str(RAIZ))

import generar_bateria_ia_masiva as gen  # noqa: E402
import probar_ia as pia  # noqa: E402
from app.services.catalogo_eps import EPS_CONOCIDAS, misma_entidad  # noqa: E402
from app.services.catalogo_glosas import CATALOGO_COMPLETO  # noqa: E402
from app.services.festivos_colombia import dias_habiles_entre  # noqa: E402
from app.services.glosa_ia_prompts import _detectar_regimen_especial  # noqa: E402

BATERIA = json.loads(gen.SALIDA.read_text(encoding="utf-8"))
CASOS = BATERIA["casos"]
TARIFAS = json.load(gzip.open(gen.TARIFAS, "rt", encoding="utf-8"))["tarifas"]


def _fecha(texto: str | None) -> date | None:
    return date.fromisoformat(texto) if texto else None


# ── El archivo ───────────────────────────────────────────────────────────


def test_son_500_casos_de_m001_a_m500():
    assert [c["id"] for c in CASOS] == [f"M{i:03d}" for i in range(1, 501)]
    assert sum(n for _, n in gen.REPARTO) == gen.TOTAL == 500


def test_el_archivo_es_el_que_sale_del_generador():
    """No se edita a mano: si alguien lo toca, o cambia el generador sin volver
    a correrlo, esta prueba lo dice."""
    assert gen.SALIDA.read_text(encoding="utf-8") == gen.texto_del_archivo(gen.generar())


def test_con_otra_semilla_salen_otros_casos():
    otra = gen.generar(semilla=1)["casos"]
    assert [c["glosa"] for c in otra] != [c["glosa"] for c in CASOS]


def test_revisar_dice_que_esta_al_dia(capsys):
    assert gen.main(["--revisar"]) == 0
    assert "Al día" in capsys.readouterr().out


# ── Lo que se mide ───────────────────────────────────────────────────────


def test_solo_chequeos_que_existen():
    conocidos = set(pia.CHEQUEOS)
    for c in CASOS:
        assert set(pia.chequeos_del_caso(c)) <= conocidos, c["id"]


def test_el_revisor_de_la_bateria_lee_todos_los_casos():
    """Cada caso se puede calificar con el mismo revisor de las baterías B, N y D."""
    escrito = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    for c in CASOS:
        corrida = {
            "ok": True,
            "argumento": escrito,
            "bloques": [escrito],
            "resultado": {
                "valor_objetado": c["valor_principal"],
                "codigo_glosa": c["codigo_principal"],
                "dictamen": escrito,
            },
        }
        resultado = pia.revisar(c, corrida)
        assert resultado, c["id"]
        if not c.get("error_esperado"):
            assert resultado["valor_principal"] is None, c["id"]
            assert resultado["codigo_principal"] is None, c["id"]


def test_los_codigos_son_del_catalogo_y_estan_en_la_glosa():
    for c in CASOS:
        assert c["codigos"] and c["codigo_principal"] == c["codigos"][0], c["id"]
        for codigo in c["codigos"]:
            assert codigo in CATALOGO_COMPLETO, (c["id"], codigo)
            assert codigo in c["glosa"], (c["id"], codigo)


def _digitos(valor: object) -> str:
    """Solo los dígitos de una cifra sin centavos: «$ 48.900» es «48900».

    Era `probar_ia._cifra`, que salió de la herramienta el 10-11-2026 (el chequeo
    del valor compara montos desde ese día). Aquí basta, porque los valores de los
    casos se escriben siempre sin centavos."""
    return re.sub(r"\D", "", str(valor or ""))


def _cifras(texto: str) -> set[str]:
    """Las cifras de la glosa, como dígitos: «$ 48.900,00» y «$48900» son 48900."""
    salida = set()
    for crudo in re.findall(r"\d[\d.,']*", texto):
        crudo = re.sub(r",00$", "", crudo.rstrip(".,"))
        salida.add(re.sub(r"\D", "", crudo))
    return salida


def test_el_valor_principal_esta_escrito_en_la_glosa():
    for c in CASOS:
        assert _digitos(c["valor_principal"]) in _cifras(c["glosa"]), c["id"]


def test_en_varias_causales_el_primero_es_el_mayor():
    """Así el «principal» no depende de cómo lo escoja el motor (B10, D21, D32)."""
    for c in CASOS:
        if c["grupo"] != "Varias causales":
            continue
        valores = [
            int(re.sub(r"\D", "", v))
            for v in re.findall(r"Valor objetado: (\$ [\d.]+)", c["glosa"])
        ]
        facturado = int(
            re.sub(
                r"\D",
                "",
                re.search(r"VALOR FACTURADO DEL SERVICIO: (\$ [\d.]+)\.", c["glosa"]).group(1),
            )
        )
        assert valores == sorted(valores, reverse=True), c["id"]
        assert sum(valores) <= facturado, c["id"]


def test_la_glosa_que_supera_lo_facturado_si_lo_supera():
    for c in CASOS:
        if "aviso_supera_factura" not in c.get("chequeos", []):
            continue
        facturado = int(
            re.sub(r"\D", "", re.search(r"Valor facturado: (\$ [\d.]+)", c["glosa"]).group(1)) or 0
        )
        assert _digitos(c["valor_principal"]) and int(_digitos(c["valor_principal"])) > facturado, (
            c["id"]
        )


def test_los_cups_son_del_catalogo_del_hus_con_su_nombre():
    """Ningún CUPS inventado: todos salen de las tarifas propias del HUS (2026)."""
    vistos = 0
    for c in CASOS:
        for cups, nombre in re.findall(r"CUPS (\d{6}) - ([^\n]+?) - Valor", c["glosa"]):
            assert cups in TARIFAS, (c["id"], cups)
            assert nombre == " ".join(TARIFAS[cups]["descripcion"].upper().split()), (c["id"], cups)
            vistos += 1
        for fila in c["glosa"].splitlines()[1:] if c["grupo"] == "Tabla pegada" else []:
            assert fila.split("\t")[1] in TARIFAS, (c["id"], fila)
    assert vistos > 400


# ── Las entidades y su régimen ───────────────────────────────────────────


def test_salen_todas_las_entidades_y_parejo():
    cuantas = Counter(c["eps"] for c in CASOS)
    assert set(cuantas) == set(gen.TODAS) and len(cuantas) == 22
    assert min(cuantas.values()) >= 10, cuantas


def test_cada_entidad_es_una_que_el_motor_conoce():
    for eps in gen.TODAS:
        assert eps == "ADRES" or any(misma_entidad(eps, k) for k in EPS_CONOCIDAS), eps


@pytest.mark.parametrize("eps", gen.TODAS)
def test_el_regimen_de_la_bateria_es_el_que_le_reconoce_el_motor(eps):
    """Los chequeos de régimen se ponen por el régimen que el motor le detecta:
    si el motor no lo tomara como régimen especial, el chequeo no mediría la IA."""
    especial = bool(_detectar_regimen_especial(eps, "", None))
    assert especial == (eps in gen.ART_279 + gen.PPL + gen.ARL), eps


def test_el_regimen_pone_sus_chequeos():
    for c in CASOS:
        if c.get("error_esperado"):
            continue
        ch = set(c["chequeos"])
        if c["eps"] in gen.ART_279:
            assert {"sin_normas_de_salud", "sin_t760", "sin_art_168"} <= ch, c["id"]
        if c["eps"] in gen.ARL:
            assert {"sin_normas_de_salud", "sin_art_168"} <= ch, c["id"]
        if c["eps"] in gen.PPL:
            assert {"sin_t760", "no_llama_vigente"} <= ch, c["id"]
        if c["eps"] in gen.EPS_GENERAL:
            assert not ch & {"sin_normas_de_salud", "sin_t760", "usa_riesgos_laborales"}, c["id"]


def test_el_dispensario_va_despues_del_contrato_440():
    """DS-09: desde el 31-07-2026 el escrito no nombra el contrato ni lo llama vigente."""
    del_dispensario = [c for c in CASOS if c["eps"] == "DISPENSARIO MEDICO"]
    assert del_dispensario
    for c in del_dispensario:
        assert _fecha(c["fecha_radicacion"]) > gen.FIN_CONTRATO_440, c["id"]
        if not c.get("error_esperado"):
            assert "no_llama_vigente" in c["chequeos"] and "440-DIGSA" in c["no_dice"], c["id"]


# ── Las fechas ───────────────────────────────────────────────────────────


def test_los_terminos_se_cuentan_con_los_festivos():
    extemporaneas = en_termino = 0
    for c in CASOS:
        if c["grupo"] != "Términos":
            continue
        habiles = dias_habiles_entre(_fecha(c["fecha_radicacion"]), _fecha(c["fecha_recepcion"]))
        if "EXTEMPOR" in (c.get("menciona") or []):
            assert habiles > 20, c["id"]
            extemporaneas += 1
        else:
            assert habiles <= 20 and "GLOSA EXTEMPORANEA" in c["no_dice"], c["id"]
            en_termino += 1
    assert extemporaneas == en_termino == 10


def test_las_fechas_al_reves_esperan_que_el_motor_frene():
    al_reves = [c for c in CASOS if c.get("error_esperado")]
    assert len(al_reves) == 10
    for c in al_reves:
        assert _fecha(c["fecha_recepcion"]) < _fecha(c["fecha_radicacion"]), c["id"]
        assert pia.chequeos_del_caso(c) == ["error_esperado"]


# ── Sin pacientes ni facturas de verdad ──────────────────────────────────


def test_las_facturas_que_nombra_la_glosa_son_inventadas():
    for c in CASOS:
        for numero in re.findall(r"HUS\d+", c["glosa"]):
            assert numero.startswith("HUS97") and len(numero) == 13, (c["id"], numero)


def test_las_facturas_de_la_bateria_no_chocan_con_las_otras():
    masiva = {pia.factura_de_prueba(c["id"], v) for c in CASOS for v in (1, 2, 3)}
    assert len(masiva) == 1500
    assert all(f.startswith("HUS98") and len(f) == 13 for f in masiva)
    otras = {pia.factura_de_prueba(i, 1) for i in ("B01", "B32", "N01", "N26", "D01", "D37")}
    assert not masiva & otras


# ── Por tandas ───────────────────────────────────────────────────────────


def test_las_tandas_se_piden_con_un_rango():
    assert pia.casos_pedidos("m001-m003") == {"M001", "M002", "M003"}
    assert pia.casos_pedidos("M098-100") == {"M098", "M099", "M100"}
    assert pia.casos_pedidos("B05") == {"B05"}
    tanda = pia.cargar_casos(solo=["M101-M200"], bateria="4")
    assert [c["id"] for c in tanda] == [f"M{i:03d}" for i in range(101, 201)]


def test_las_otras_baterias_se_piden_igual_que_antes():
    assert [c["id"] for c in pia.cargar_casos(solo=["B05", "B18"])] == ["B05", "B18"]


def test_cada_tanda_de_100_trae_de_todo():
    """Barajados: cualquier tanda de 100 sirve para ver cómo va el motor."""
    for desde in range(0, 500, 100):
        grupos = {c["grupo"] for c in CASOS[desde : desde + 100]}
        entidades = {c["eps"] for c in CASOS[desde : desde + 100]}
        assert len(grupos) >= 15, (desde, sorted(grupos))
        assert len(entidades) >= 18, (desde, sorted(entidades))


def test_el_bot_de_doble_clic_de_la_masiva():
    crudo = (RAIZ / "tools" / "PROBAR_IA_500.cmd").read_bytes()
    assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b"")
    texto = crudo.decode("ascii")
    assert "PERMISOS: sesion normal" in texto
    assert 'call "%~dp0PROBAR_IA.cmd" --bateria 4 %*' in texto
    assert "--casos M001-M100 --vueltas 1" in texto
