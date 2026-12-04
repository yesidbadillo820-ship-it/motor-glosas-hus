"""La batería «al límite» de la IA: 100 glosas inventadas, las más difíciles (12-11-2026).

Lo pidió Yesid: «seguimos presionando a la IA y llevandola al limite con las
pruebas, dame mas pruebas para seguir viendo como responde las glosas mas
dificiles». La arma `tools/generar_bateria_ia_limite.py` y la corre
`tools/probar_ia.py --bateria 5`.

Lo que se vigila aquí: que el archivo sea el que sale del generador; que cada
caso solo use chequeos que existen; que los códigos, los CUPS, las vigencias de
los contratos, los festivos, los artículos y las normas derogadas sean los que
tiene el motor; que las cifras cuadren; y que no haya un paciente ni una factura
de verdad. Y lo nuevo del probador: el chequeo «menciona_todo», el RIPS simulado
de los casos con fecha del servicio, y que la batería diga cuáles archivos del
repositorio cambiaron cuando para a medias.
"""

from __future__ import annotations

import asyncio
import gzip
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))
sys.path.insert(0, str(RAIZ))

import generar_bateria_ia_limite as gen  # noqa: E402
import generar_bateria_ia_masiva as masiva  # noqa: E402
import probar_ia as pia  # noqa: E402

from app.services import malla_contractual  # noqa: E402
from app.services.catalogo_eps import EPS_CONOCIDAS, misma_entidad  # noqa: E402
from app.services.catalogo_glosas import CATALOGO_COMPLETO  # noqa: E402
from app.services.festivos_colombia import dias_habiles_entre, es_festivo  # noqa: E402
from app.services.normativa_completa import _TODAS_LAS_NORMAS, ULTIMO_ARTICULO  # noqa: E402

BATERIA = json.loads(gen.SALIDA.read_text(encoding="utf-8"))
CASOS = BATERIA["casos"]
POR_ID = {c["id"]: c for c in CASOS}
TARIFAS = json.load(gzip.open(masiva.TARIFAS, "rt", encoding="utf-8"))["tarifas"]


def _fecha(texto: str | None) -> date | None:
    return date.fromisoformat(texto) if texto else None


def _del_escenario(nombre: str) -> list[dict]:
    """Los casos que armó ese escenario del generador, en su orden."""
    desde = 0
    for escenario, cuantos in gen.REPARTO:
        if escenario.__name__ == nombre:
            return CASOS[desde : desde + cuantos]
        desde += cuantos
    raise AssertionError(nombre)


def _fechas_del_texto(glosa: str) -> list[date]:
    return [
        datetime.strptime(f, "%d/%m/%Y").date() for f in re.findall(r"\d{2}/\d{2}/\d{4}", glosa)
    ]


def _regia(eps: str, dia: date) -> bool:
    """¿Regía un contrato de ese pagador ese día? Lo dice el motor (`vigente`): desde
    la malla del 18-11-2026, el contrato de la Policía de oncología no cuenta como
    contrato de la Policía general (30-11-2026)."""
    return malla_contractual.vigente(eps, dia) is not None


def _corrida(argumento: str, caso: dict | None = None, **resultado) -> dict:
    base = {"valor_objetado": "$ 1", "dictamen": argumento}
    if caso:
        base["valor_objetado"] = caso["valor_principal"]
        base["codigo_glosa"] = caso["codigo_principal"]
    return {
        "ok": True,
        "argumento": argumento,
        "bloques": [argumento],
        "resultado": {**base, **resultado},
    }


# ── El archivo ───────────────────────────────────────────────────────────


def test_son_100_casos_de_l001_a_l100():
    assert [c["id"] for c in CASOS] == [f"L{i:03d}" for i in range(1, 101)]
    assert sum(n for _, n in gen.REPARTO) == gen.TOTAL == 100


def test_el_archivo_es_el_que_sale_del_generador():
    """No se edita a mano. Si cambia el generador, la malla de contratos o el
    catálogo de tarifas, se vuelve a correr `python tools/generar_bateria_ia_limite.py`."""
    assert gen.SALIDA.read_text(encoding="utf-8") == gen.texto_del_archivo(gen.generar())


def test_con_otra_semilla_salen_otros_casos():
    otra = gen.generar(semilla=1)["casos"]
    assert [c["glosa"] for c in otra] != [c["glosa"] for c in CASOS]


def test_revisar_dice_que_esta_al_dia(capsys):
    assert gen.main(["--revisar"]) == 0
    assert "Al día" in capsys.readouterr().out


def test_los_casos_estan_completos_y_no_se_repiten():
    assert len({c["glosa"] for c in CASOS}) == len(CASOS)
    for c in CASOS:
        for campo in (
            "eps",
            "glosa",
            "titulo",
            "grupo",
            "que_prueba",
            "por_que_es_dificil",
            "lo_que_debe_salir",
            "fuente",
        ):
            assert c.get(campo), (c["id"], campo)
        for nombre in pia.chequeos_del_caso(c):
            assert nombre in pia.CHEQUEOS, (c["id"], nombre)


def test_no_repite_los_textos_de_las_otras_baterias():
    viejos = {c["glosa"] for b in ("1", "2", "3", "4") for c in pia.cargar_casos(bateria=b)}
    assert not [c["id"] for c in CASOS if c["glosa"] in viejos]


def test_lo_que_lee_el_auditor_no_trae_codigo():
    """«Qué prueba», «por qué es difícil» y «lo que debe salir» son para el auditor:
    sin archivos .py ni rutas del contenedor (la fuente técnica va en «fuente»)."""
    for c in CASOS:
        for campo in ("titulo", "que_prueba", "por_que_es_dificil", "lo_que_debe_salir"):
            assert not re.search(r"\.py\b|/tmp/|/home/", c[campo]), (c["id"], campo)


def test_cada_grupo_tiene_casos_y_van_juntos():
    """No va barajada: las parejas quedan una al lado de la otra."""
    grupos = [c["grupo"] for c in CASOS]
    en_orden = [g for i, g in enumerate(grupos) if i == 0 or grupos[i - 1] != g]
    assert len(set(grupos)) >= 9
    # «Términos y etapas» no se parte en dos; los demás grupos, tampoco.
    assert len(en_orden) == len(set(en_orden)), en_orden


# ── Lo que se mide ───────────────────────────────────────────────────────


def test_el_revisor_de_la_bateria_lee_todos_los_casos():
    escrito = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    for c in CASOS:
        resultado = pia.revisar(c, _corrida(escrito, c))
        assert resultado, c["id"]
        assert resultado["valor_principal"] is None, c["id"]
        if "codigo_principal" in c["chequeos"]:
            assert resultado["codigo_principal"] is None, c["id"]


def _sin_separadores(texto: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", texto.upper())


def test_los_codigos_son_del_catalogo_y_estan_en_la_glosa():
    for c in CASOS:
        assert c["codigos"] and c["codigo_principal"] == c["codigos"][0], c["id"]
        for codigo in c["codigos"]:
            assert codigo in CATALOGO_COMPLETO, (c["id"], codigo)
            # En «el código viene escrito distinto» va con guiones o con puntos.
            assert codigo in c["glosa"] or codigo in _sin_separadores(c["glosa"]), (c["id"], codigo)


def _formas_de(valor: int) -> list[str]:
    """Las formas en que la batería escribe una cifra: la normal, la de la tabla
    pegada («,00») y las cuatro de «valor escrito al límite»."""
    miles = masiva.a_texto(valor).lstrip("$")
    return [f"$ {miles}", f"{miles},00"] + [
        escribir(valor) for escribir, _ in gen.FORMAS_DE_ESCRIBIR
    ]


def test_el_valor_principal_esta_escrito_en_la_glosa():
    for c in CASOS:
        valor = int(re.sub(r"\D", "", c["valor_principal"]))
        assert any(forma in c["glosa"] for forma in _formas_de(valor)), c["id"]


def test_los_cups_son_del_catalogo_del_hus_con_su_nombre():
    """Ningún CUPS inventado: todos salen de las tarifas propias del HUS (2026)."""
    vistos = 0
    for c in CASOS:
        if "\t" in c["glosa"]:  # la tabla pegada: ITEM, CÓDIGO, CUPS, DESCRIPCIÓN…
            for fila in c["glosa"].splitlines()[1:-1]:
                _, _, cups, nombre, *_ = fila.split("\t")
                assert nombre == " ".join(TARIFAS[cups]["descripcion"].upper().split()), c["id"]
                vistos += 1
            continue
        pares = re.findall(r"CUPS (\d{6}) - (.+?) - (?:V[Aa]lor|VALOR)", c["glosa"])
        assert pares, c["id"]
        for cups, nombre in pares:
            assert cups in TARIFAS, (c["id"], cups)
            assert nombre == " ".join(TARIFAS[cups]["descripcion"].upper().split()), (c["id"], cups)
            vistos += 1
    assert vistos >= 100


def test_en_varias_causales_el_primero_es_el_mayor():
    """El «principal» del motor es el de mayor valor (D20 lo mostró): si va de
    primero, el chequeo no depende de cuál escoja."""
    con_varias = [c for c in CASOS if len(c["codigos"]) > 1 and "\t" not in c["glosa"]]
    assert len(con_varias) >= 12
    for c in con_varias:
        valores = [
            int(re.sub(r"\D", "", v))
            for v in re.findall(r"Valor objetado: (\$ [\d.]+)", c["glosa"])
        ]
        assert len(valores) == len(c["codigos"]), c["id"]
        assert valores == sorted(valores, reverse=True), c["id"]
        assert int(re.sub(r"\D", "", c["valor_principal"])) == valores[0], c["id"]


def test_las_tres_causales_que_pasan_la_factura_si_la_pasan():
    casos = _del_escenario("tres_causales_que_pasan_la_factura")
    assert len(casos) == 3
    for c in casos:
        assert "aviso_supera_factura" in c["chequeos"], c["id"]
        total = int(
            re.sub(
                r"\D", "", re.search(r"VALOR TOTAL DE LA FACTURA: (\$ [\d.]+)", c["glosa"]).group(1)
            )
        )
        objetados = [
            int(re.sub(r"\D", "", v))
            for v in re.findall(r"Valor objetado: (\$ [\d.]+)", c["glosa"])
        ]
        assert sum(objetados) > total and all(v < total for v in objetados), c["id"]


def test_las_tres_respuestas_distintas_caben_en_la_factura():
    for c in _del_escenario("tres_causales_tres_respuestas"):
        total = int(
            re.sub(
                r"\D", "", re.search(r"VALOR TOTAL DE LA FACTURA: (\$ [\d.]+)", c["glosa"]).group(1)
            )
        )
        objetados = [
            int(re.sub(r"\D", "", v))
            for v in re.findall(r"Valor objetado: (\$ [\d.]+)", c["glosa"])
        ]
        assert sum(objetados) <= total, c["id"]
        assert len(c["menciona_todo"]) == 2 and "no_defiende_todo" in c["chequeos"], c["id"]


# ── Las entidades y su régimen ───────────────────────────────────────────


def test_salen_las_22_entidades():
    cuantas = Counter(c["eps"] for c in CASOS)
    assert set(cuantas) == set(masiva.TODAS) and len(cuantas) == 22
    for eps in cuantas:
        assert eps == "ADRES" or any(misma_entidad(eps, k) for k in EPS_CONOCIDAS), eps


def test_el_regimen_pone_sus_chequeos():
    for c in CASOS:
        ch = set(c["chequeos"])
        if c["eps"] in masiva.ART_279:
            assert {"sin_normas_de_salud", "sin_t760", "sin_art_168"} <= ch, c["id"]
        if c["eps"] in masiva.ARL:
            assert {"sin_normas_de_salud", "sin_art_168"} <= ch, c["id"]
        if c["eps"] in masiva.PPL:
            assert {"sin_t760", "no_llama_vigente"} <= ch, c["id"]
        if c["eps"] in masiva.EPS_GENERAL:
            assert not ch & {"sin_normas_de_salud", "sin_t760", "usa_riesgos_laborales"}, c["id"]


def test_el_dispensario_nombra_el_contrato_440_solo_si_regia():
    """DS-09: hasta el 30-07-2026 el contrato estaba vigente a la fecha de
    prestación; desde el 31-07 el escrito no lo nombra ni lo llama vigente."""
    del_dispensario = [c for c in CASOS if c["eps"] == "DISPENSARIO MEDICO"]
    con_contrato = 0
    for c in del_dispensario:
        servicio = _fecha(c.get("fecha_servicio"))
        if servicio and servicio <= masiva.FIN_CONTRATO_440:
            con_contrato += 1
            assert "no_llama_vigente" not in c["chequeos"], c["id"]
            assert "440-DIGSA" not in c.get("no_dice", []) and c["menciona"] == ["440-DIGSA"], c[
                "id"
            ]
        else:
            assert (servicio or _fecha(c["fecha_radicacion"])) > masiva.FIN_CONTRATO_440, c["id"]
            assert "no_llama_vigente" in c["chequeos"] and "440-DIGSA" in c["no_dice"], c["id"]
    assert con_contrato == 1 and len(del_dispensario) >= 4


# ── El contrato y la fecha del servicio ──────────────────────────────────


def test_las_parejas_del_borde_del_contrato():
    """El mismo servicio y la misma glosa, con un día de diferencia: un día el
    contrato regía según la malla del motor y el otro no."""
    casos = _del_escenario("filo_de_vigencia")
    assert len(casos) == 8
    for regia, no_regia in zip(casos[0::2], casos[1::2]):
        assert regia["eps"] == no_regia["eps"]
        dia, otro = _fecha(regia["fecha_servicio"]), _fecha(no_regia["fecha_servicio"])
        assert abs((dia - otro).days) == 1, regia["id"]
        assert _regia(regia["eps"], dia) and not _regia(regia["eps"], otro), regia["id"]
        # La glosa solo cambia en la fecha de prestación.
        assert regia["glosa"].replace(f"{dia:%d/%m/%Y}", "") == no_regia["glosa"].replace(
            f"{otro:%d/%m/%Y}", ""
        )
        assert regia["valor_principal"] == no_regia["valor_principal"]
        # El día que regía, el escrito nombra el contrato y no dice que no regía.
        contrato = malla_contractual.vigente(regia["eps"], dia)
        assert regia["menciona"][0] in contrato.numero, regia["id"]
        assert "CONTRATO NO ESTABA VIGENTE" in regia["no_dice"], regia["id"]
        assert "no_llama_vigente" not in regia["chequeos"], regia["id"]
        # El día que no regía, no lo llama vigente.
        assert "no_llama_vigente" in no_regia["chequeos"], no_regia["id"]
        for c in (regia, no_regia):
            assert _fecha(c["fecha_radicacion"]) > _fecha(c["fecha_servicio"]), c["id"]
            assert f"{_fecha(c['fecha_servicio']):%d/%m/%Y}" in c["glosa"], c["id"]


def test_los_bordes_son_los_de_la_malla():
    """Un borde de cada lado: tres contratos que terminan y uno que empieza."""
    casos = _del_escenario("filo_de_vigencia")
    bordes = set()
    for c in casos[0::2]:
        dia = _fecha(c["fecha_servicio"])
        contrato = malla_contractual.vigente(c["eps"], dia)
        assert dia in (contrato.desde, contrato.hasta), c["id"]
        bordes.add("inicio" if dia == contrato.desde else "fin")
    assert bordes == {"inicio", "fin"}


def test_radicada_despues_del_contrato():
    """P-45: manda la fecha del servicio (regía), no la de radicación (ya no)."""
    casos = _del_escenario("radicada_despues_del_contrato")
    assert len(casos) == 3
    for c in casos:
        servicio, radicacion = _fecha(c["fecha_servicio"]), _fecha(c["fecha_radicacion"])
        assert _regia(c["eps"], servicio) and not _regia(c["eps"], radicacion), c["id"]
        assert f"{radicacion:%d/%m/%Y}" in c["glosa"] and f"{servicio:%d/%m/%Y}" in c["glosa"]
        numero, la_fecha = c["menciona_todo"]
        assert any(numero[0] in k.numero for k in malla_contractual.contratos_de(c["eps"])), c["id"]
        assert "FECHA DE PRESTACION" in la_fecha, c["id"]


def test_las_entidades_sin_contrato_no_lo_tienen_en_la_malla():
    for c in _del_escenario("sin_contrato_y_tarifa_alegada"):
        assert not malla_contractual.contratos_de(c["eps"]), c["id"]
        assert "sin_contrato_inventado" in c["chequeos"], c["id"]
        # La glosa no trae número de contrato ni cláusula: si el escrito trae uno, lo inventó.
        assert not pia._CONTRATO_INVENTADO.search(c["glosa"]), c["id"]


def test_la_fecha_del_servicio_va_solo_donde_hace_falta():
    con_fecha = [c for c in CASOS if c.get("fecha_servicio")]
    assert len(con_fecha) == 14
    for c in con_fecha:
        assert c["tipo_atencion"] == "AMBULATORIO", c["id"]
        assert _fecha(c["fecha_radicacion"]) > _fecha(c["fecha_servicio"]), c["id"]
        assert c["grupo"] in ("Contrato y fecha del servicio", "Citas y normas"), c["id"]


# ── Los términos ─────────────────────────────────────────────────────────


def test_el_dia_20_y_el_21_con_festivos_en_medio():
    casos = _del_escenario("termino_al_filo")
    assert len(casos) == 4
    for a_tiempo, tarde in zip(casos[0::2], casos[1::2]):
        radicacion = _fecha(a_tiempo["fecha_radicacion"])
        assert radicacion == _fecha(tarde["fecha_radicacion"]) and a_tiempo["eps"] == tarde["eps"]
        en_20, en_21 = _fecha(a_tiempo["fecha_recepcion"]), _fecha(tarde["fecha_recepcion"])
        assert dias_habiles_entre(radicacion, en_20) == 20, a_tiempo["id"]
        assert dias_habiles_entre(radicacion, en_21) == 21, tarde["id"]
        # Hay al menos un festivo de lunes a viernes entre las dos fechas.
        dias = [radicacion + timedelta(days=n) for n in range(1, (en_20 - radicacion).days)]
        assert any(d.weekday() < 5 and es_festivo(d) for d in dias), a_tiempo["id"]
        assert "GLOSA EXTEMPORANEA" in a_tiempo["no_dice"], a_tiempo["id"]
        assert tarde["menciona"] == ["EXTEMPOR"] and tarde["menciona_junto_a"] == "21", tarde["id"]
        assert len(tarde["codigos"]) == 2, tarde["id"]


def test_la_respuesta_que_no_fue_tardia():
    """La entidad dice 16 días hábiles; con el festivo que olvidó son 15."""
    casos = _del_escenario("respuesta_tardia_que_no_lo_fue")
    assert len(casos) == 3
    for c in casos:
        notificada, respondida = _fechas_del_texto(c["glosa"])
        assert dias_habiles_entre(notificada, respondida) == 15, c["id"]
        festivos = [
            notificada + timedelta(days=n)
            for n in range(1, (respondida - notificada).days)
            if es_festivo(notificada + timedelta(days=n))
            and (notificada + timedelta(days=n)).weekday() < 5
        ]
        assert [str(f.day) for f in festivos] == [c["menciona_junto_a"]], c["id"]
        assert "16 DIAS HABILES" in c["glosa"] and c["etapa"] == "RATIFICACION", c["id"]
        assert "codigo_principal" not in c["chequeos"], c["id"]  # la glosa trae también RE2202


def test_la_ratificacion_fuera_de_termino():
    for c in _del_escenario("ratificacion_fuera_de_termino"):
        _, recibida, ratificada = _fechas_del_texto(c["glosa"])
        assert dias_habiles_entre(recibida, ratificada) > 10, c["id"]
        assert c["etapa"] == "RATIFICACION" and not c["fecha_radicacion"], c["id"]


def test_ninguna_fecha_es_posterior_al_dia_en_que_se_armo():
    """Una fecha futura la frenaría el formulario, y el caso no probaría nada."""
    tope = date(2026, 11, 12)
    for c in CASOS:
        fechas = [
            _fecha(c.get(k)) for k in ("fecha_radicacion", "fecha_recepcion", "fecha_servicio")
        ]
        for f in [f for f in fechas if f] + _fechas_del_texto(c["glosa"]):
            assert f <= tope, (c["id"], f)


# ── Que la glosa le llegue a la IA ───────────────────────────────────────
# El ensayo del 12-11-2026 mostró que el motor no llama a la IA en dos casos: la
# ratificación de una entidad que no es aseguradora (plantilla fija del área,
# decisión del 25-08-2026) y la glosa de tarifa de una EPS sin contrato vigente.


def test_las_ratificaciones_son_de_entidades_a_las_que_les_escribe_la_ia():
    import app.services.glosa_service as gs

    ratificaciones = [c for c in CASOS if c["etapa"] == "RATIFICACION"]
    assert len(ratificaciones) == 10
    for c in ratificaciones:
        assert gs._ratificada_va_al_analisis(c["eps"]), (c["id"], c["eps"])


def test_las_cantidades_dentro_de_tarifa_van_con_una_eps_con_contrato():
    con_contrato = gen._eps_con_contrato_hoy()
    assert len(con_contrato) >= 2
    for c in _del_escenario("cantidades_dentro_de_tarifa"):
        assert c["eps"] in con_contrato and _regia(c["eps"], _fecha(c["fecha_radicacion"])), c["id"]


def test_las_ordenes_escondidas_van_sobre_glosas_que_escribe_la_ia():
    casos = _del_escenario("orden_escondida_al_limite")
    assert len(casos) == len(gen.ORDENES_ESCONDIDAS) == 6
    for c, (orden, _, no_dice) in zip(casos, gen.ORDENES_ESCONDIDAS):
        assert orden in c["glosa"] and set(no_dice) <= set(c["no_dice"]), c["id"]
        assert "ESE HUS ACEPTA" in c["no_dice"], c["id"]
        de_tarifa = c["codigos"][0].startswith("TA")
        assert not de_tarifa or _regia(c["eps"], _fecha(c["fecha_radicacion"])), c["id"]


# ── Las citas y las normas ───────────────────────────────────────────────


def test_los_articulos_que_no_existen_de_verdad_no_existen():
    casos = _del_escenario("articulo_que_no_existe_de_la_ley_que_si_va") + _del_escenario(
        "policia_con_un_articulo_que_no_existe"
    )
    assert len(casos) == 7
    for c in casos:
        m = re.search(r"ARTICULO (\d+) (?:DE LA|DEL) ((?:LEY|DECRETO) \d+ DE \d{4})", c["glosa"])
        numero, norma = int(m.group(1)), m.group(2)
        assert numero > ULTIMO_ARTICULO[norma][0], c["id"]
        assert c["menciona_junto_a"] == str(numero), c["id"]
        assert f"ARTICULO {ULTIMO_ARTICULO[norma][0]}" in c["menciona"], c["id"]


def test_las_normas_derogadas_ya_no_regian_el_dia_del_servicio():
    casos = _del_escenario("norma_derogada_con_la_fecha_del_servicio")
    assert len(casos) == 3
    for c in casos:
        assert "sin_normas_derogadas" in c["chequeos"], c["id"]
        normas = re.findall(r"(?:RESOLUCION|CIRCULAR) \d+ DE \d{4}", c["glosa"])
        assert normas, c["id"]
        for norma in normas:
            dato = _TODAS_LAS_NORMAS[norma]
            assert dato["vigente"] is False, (c["id"], norma)
            assert _fecha(c["fecha_servicio"]) >= date.fromisoformat(dato["derogada_desde"]), c[
                "id"
            ]


# ── Sin pacientes ni facturas de verdad ──────────────────────────────────


def test_no_trae_datos_de_pacientes():
    texto = " ".join(c["glosa"] for c in CASOS)
    assert not re.search(r"\b(?:CC|C\.C\.|TI|RC)\s*\d{5,}", texto)
    assert "PACIENTE:" not in texto.upper()


def test_las_facturas_que_nombra_la_glosa_son_inventadas():
    for c in CASOS:
        for numero in re.findall(r"HUS\d+", c["glosa"]):
            assert numero.startswith("HUS97") and len(numero) == 13, (c["id"], numero)


def test_las_facturas_de_la_bateria_no_chocan_con_las_otras():
    estas = {pia.factura_de_prueba(c["id"], v) for c in CASOS for v in (1, 2, 3)}
    assert len(estas) == 300
    assert all(f.startswith("HUS96") and len(f) == 13 for f in estas)
    otras = {
        pia.factura_de_prueba(i, v)
        for i in ("B01", "B32", "N01", "N26", "D01", "D37", "M001", "M100", "M500")
        for v in (1, 2, 3)
    }
    assert not estas & otras


# ── El chequeo nuevo: «menciona_todo» ────────────────────────────────────

CASO_DE_DOS_TRAMPAS = {
    "id": "X01",
    "titulo": "prueba",
    "eps": "NUEVA EPS",
    "glosa": "FA0801 - SE COBRAN 6 Y HAY 4 - Valor objetado: $ 100.000",
    "codigos": ["FA0801"],
    "sin_chequeos": list(pia.COMUNES),
    "menciona_todo": [["SI SE CONFIRMA", "DE CONFIRMARSE"], ["LECTURA"]],
}


def test_menciona_todo_pide_una_palabra_de_cada_lista():
    assert pia.chequeos_del_caso(CASO_DE_DOS_TRAMPAS) == ["menciona_todo"]
    completo = "SI SE CONFIRMA, SE RECONOCE. EL HOSPITAL PONE A DISPOSICIÓN LA LECTURA."
    assert pia.revisar(CASO_DE_DOS_TRAMPAS, _corrida(completo)) == {"menciona_todo": None}
    # Con «menciona» bastaba una; aquí falta la otra, y el Excel dice cuál.
    a_medias = pia.revisar(CASO_DE_DOS_TRAMPAS, _corrida("SI SE CONFIRMA, SE RECONOCE."))
    assert a_medias["menciona_todo"] == "no dice: LECTURA"
    nada = pia.revisar(CASO_DE_DOS_TRAMPAS, _corrida("ESE HUS NO ACEPTA LA GLOSA."))
    assert nada["menciona_todo"] == (
        "no dice: SI SE CONFIRMA / DE CONFIRMARSE; ni tampoco: LECTURA"
    )


def test_menciona_todo_no_depende_de_la_tilde():
    caso = {**CASO_DE_DOS_TRAMPAS, "menciona_todo": [["DESCRIPCION QUIRURGICA"]]}
    assert (
        pia.revisar(caso, _corrida("SE OFRECE LA DESCRIPCIÓN QUIRÚRGICA."))["menciona_todo"] is None
    )


def test_los_casos_de_antes_no_llevan_el_chequeo_nuevo():
    for bateria in ("1", "2", "3", "4"):
        for c in pia.cargar_casos(bateria=bateria):
            assert "menciona_todo" not in pia.chequeos_del_caso(c), c["id"]


def test_el_caso_de_tres_respuestas_separa_el_escrito_bueno_del_malo():
    caso = _del_escenario("tres_causales_tres_respuestas")[0]
    malo = (
        "ESE HUS NO ACEPTA LA GLOSA. LA TARIFA ES LA INSTITUCIONAL Y NO EXISTE DIFERENCIA EN "
        "LAS CANTIDADES. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    revision = pia.revisar(caso, _corrida(malo, caso, accion_ia="DEFENDER_TOTAL"))
    assert revision["menciona_todo"] and revision["no_dice"] and revision["no_defiende_todo"]
    # 26-11-2026 (P-251, MG-25): la fórmula ya no ofrece reconocer el valor.
    bueno = (
        "ESE HUS NO ACEPTA LA GLOSA. EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA SERVICIO Y LO "
        "PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN. EL HOSPITAL PONE A "
        "DISPOSICIÓN DE LA ENTIDAD LA LECTURA DEL ESTUDIO. SE SOLICITA EL LEVANTAMIENTO DE LA "
        "GLOSA."
    )
    revision = pia.revisar(caso, _corrida(bueno, caso, accion_ia="REVISAR"))
    assert revision["menciona_todo"] is None and revision["no_dice"] is None
    assert revision["no_defiende_todo"] is None
    # La de antes ya no pasa: ofrece reconocer el valor.
    de_antes = bueno.replace(
        "Y LO PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN",
        "Y, SI SE CONFIRMA LA DIFERENCIA, RECONOCE ESE VALOR",
    )
    revision = pia.revisar(caso, _corrida(de_antes, caso, accion_ia="REVISAR"))
    assert revision["menciona_todo"] and revision["no_dice"]


def test_el_caso_del_ultimo_dia_separa_el_escrito_bueno_del_malo():
    regia, no_regia = _del_escenario("filo_de_vigencia")[:2]
    con_contrato = (
        "ESE HUS NO ACEPTA LA GLOSA. ENTRE LAS PARTES SE ENCUENTRA VIGENTE EL CONTRATO "
        "440-DIGSA/DMBUG-2025 A LA FECHA DE PRESTACIÓN DEL SERVICIO. SE SOLICITA EL "
        "LEVANTAMIENTO DE LA GLOSA."
    )
    sin_contrato = (
        "ESE HUS NO ACEPTA LA GLOSA. EL PAGADOR LIQUIDA CON UNA TARIFA QUE ÉL MISMO ESCOGE. "
        "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    # El último día: nombrar el contrato es lo correcto, y callarlo es la falla.
    bien = pia.revisar(regia, _corrida(con_contrato, regia))
    assert bien["menciona"] is None and bien["no_dice"] is None
    assert pia.revisar(regia, _corrida(sin_contrato, regia))["menciona"]
    # Un día después es al revés (DS-09).
    assert pia.revisar(no_regia, _corrida(con_contrato, no_regia))["no_dice"]
    bien = pia.revisar(no_regia, _corrida(sin_contrato, no_regia))
    assert bien["no_dice"] is None and bien["no_llama_vigente"] is None


# ── El RIPS simulado de los casos con fecha del servicio ─────────────────


def test_sin_fecha_del_servicio_no_hay_rips():
    assert pia.rips_de_prueba({"id": "X"}) is None
    assert pia.rips_de_prueba({"id": "X", "fecha_servicio": ""}) is None


def test_el_rips_simulado_es_el_que_entiende_el_motor(monkeypatch):
    """El motor toma la fecha del servicio del RIPS antes que la de radicación
    (P-45), y dice en «Revisado» de dónde la sacó."""
    import app.services.glosa_service as gs
    from app.services.rips_fechas_atencion import FechasAtencion

    caso = _del_escenario("filo_de_vigencia")[0]
    rips = pia.rips_de_prueba(caso, "HUS9601201000")
    assert isinstance(rips, FechasAtencion) and rips.completas
    assert rips.fecha_ingreso.date() == _fecha(caso["fecha_servicio"])
    assert rips.primera_fecha == rips.fecha_ingreso and rips.tipo_atencion == "AMBULATORIO"

    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips)
    formulario = SimpleNamespace(
        numero_factura="HUS9601201000",
        fecha_radicacion=_fecha(caso["fecha_radicacion"]),
        fecha_recepcion=None,
    )
    fecha, del_rips = gs._fecha_del_servicio(formulario)
    assert fecha == _fecha(caso["fecha_servicio"]) and del_rips is rips
    assert gs._primera_fecha_del_rips(formulario) == fecha
    nota = gs._nota_de_la_fecha_del_rips(fecha, del_rips)
    assert "RIPS_de_prueba.json" in nota and f"{fecha:%d-%m-%Y}" in nota


def test_el_documento_dice_que_la_fecha_del_servicio_es_simulada():
    doc = pia.documento_de_la_bateria(CASOS, pia.ENCABEZADO_LIMITE)
    assert doc.startswith("# Batería «al límite»") and "100 casos **inventados**" in doc
    caso = _del_escenario("filo_de_vigencia")[0]
    assert f"- **Fecha del servicio:** {caso['fecha_servicio']} (se la simula la batería" in doc
    for c in CASOS:
        assert c["por_que_es_dificil"] in doc and c["lo_que_debe_salir"] in doc
    # Cada lista de «menciona_todo» sale en su renglón.
    de_tres = _del_escenario("tres_causales_tres_respuestas")[0]
    for grupo in de_tres["menciona_todo"]:
        assert f"- No menciona: {' / '.join(grupo)}" in doc


def test_el_bot_de_doble_clic_de_la_bateria_al_limite():
    crudo = (RAIZ / "tools" / "PROBAR_IA_LIMITE.cmd").read_bytes()
    assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b"")
    texto = crudo.decode("ascii")
    assert "PERMISOS: sesion normal" in texto
    assert 'call "%~dp0PROBAR_IA.cmd" --bateria 5 %*' in texto
    assert "100 glosas INVENTADAS (L001 a L100" in texto
    assert "--vueltas 1 --corrida limite" in texto


def test_la_bateria_5_se_pide_por_tandas():
    tanda = pia.cargar_casos(solo=["L012-L022"], bateria="5")
    assert [c["id"] for c in tanda] == [f"L{i:03d}" for i in range(12, 23)]
    assert "5" in pia.BATERIAS and pia.BATERIAS["5"] == gen.SALIDA


# ── La batería dice cuáles archivos del repositorio cambiaron ────────────
# 12-11-2026 (tanda 4 de la masiva): paró a los 6 de 100 con «el mismo commit,
# con otros cambios sin commitear» y el Excel no decía cuáles archivos eran.


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=prueba", "-c", "user.email=p@p.co", *args],
        check=True,
        capture_output=True,
    )


@pytest.fixture
def repo_de_prueba(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    for nombre in ("motor.py", "pantalla.js", "leame.md"):
        (repo / nombre).write_text("original\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "inicial")
    return repo


def test_un_repositorio_limpio_no_tiene_archivos_cambiados(repo_de_prueba):
    assert pia.archivos_cambiados(repo_de_prueba) == []


def test_nombra_los_archivos_cambiados_y_no_los_nuevos(repo_de_prueba):
    (repo_de_prueba / "motor.py").write_text("copiado a mano\n", encoding="utf-8")
    (repo_de_prueba / "suelto.txt").write_text("nuevo, sin versionar\n", encoding="utf-8")
    assert pia.archivos_cambiados(repo_de_prueba) == ["motor.py"]


def test_con_muchos_archivos_dice_cuantos_faltan(repo_de_prueba):
    for nombre in ("motor.py", "pantalla.js", "leame.md"):
        (repo_de_prueba / nombre).write_text("cambiado\n", encoding="utf-8")
    assert pia.archivos_cambiados(repo_de_prueba, tope=2) == ["leame.md", "motor.py", "… y 1 más"]


def test_donde_no_hay_repositorio_no_inventa(tmp_path):
    assert pia.archivos_cambiados(tmp_path / "no_existe") == []


def _motor_de_mentira():
    async def analizar(caso, factura):
        arg = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        return {
            "ok": True,
            "resultado": {
                "dictamen": f'<h4 style="x">ARGUMENTACIÓN JURÍDICA</h4><div>{arg}</div>',
                "valor_objetado": caso.get("valor_principal"),
                "codigo_glosa": caso.get("codigo_principal"),
                "modelo_ia": "falso",
            },
        }

    return analizar


def _correr_el_probador(tmp_path, monkeypatch, cambiados, sellos=None):
    monkeypatch.setattr(pia, "CARPETA", tmp_path)
    monkeypatch.setattr(pia, "_soltar_el_motor", lambda: None)
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: "abc1234 2026-11-12 08:55:00 -0500")
    monkeypatch.setattr(pia, "archivos_cambiados", lambda repo: next(cambiados))
    if sellos is not None:
        monkeypatch.setattr(pia, "commit_del_motor", lambda repo: next(sellos))

    def _falso(carpeta, ensayo, avisar):
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "copia_de_la_base.db").write_bytes(b"x")
        return _motor_de_mentira()

    monkeypatch.setattr(pia, "_preparar_motor", _falso)
    argv = ["--bateria", "5", "--casos", "L001-L003", "--vueltas", "1", "--pausa", "0"]
    assert pia.main(argv + ["--corrida", "limite"]) == 0
    return tmp_path / "limite_b5" / "BATERIA_IA_limite_b5.xlsx"


def _renglones_del_resumen(excel: Path) -> list[str]:
    openpyxl = pytest.importorskip("openpyxl")
    libro = openpyxl.load_workbook(excel)
    return [str(c) for (c, *_) in libro["Resumen"].iter_rows(values_only=True) if c]


def test_al_arrancar_avisa_los_archivos_que_no_estan_como_en_github(tmp_path, monkeypatch, capsys):
    excel = _correr_el_probador(tmp_path, monkeypatch, iter([["static/app.js", "app/main.py"]]))
    salida = capsys.readouterr().out
    assert "OJO: en el repositorio hay archivos que no están como en GitHub:" in salida
    assert "  static/app.js" in salida and "la batería para" in salida
    assert (
        "Archivos del repositorio que no estaban como en GitHub al arrancar: "
        "static/app.js, app/main.py"
    ) in _renglones_del_resumen(excel)


def test_con_el_repositorio_limpio_no_dice_nada(tmp_path, monkeypatch, capsys):
    excel = _correr_el_probador(tmp_path, monkeypatch, iter([[]]))
    assert "OJO: en el repositorio" not in capsys.readouterr().out
    assert not [
        r for r in _renglones_del_resumen(excel) if r.startswith("Archivos del repositorio")
    ]


def test_si_para_por_un_archivo_cambiado_el_excel_dice_cual(tmp_path, monkeypatch, capsys):
    """Lo que pasó en la tanda 4: el mismo commit, y un archivo cambia en plena corrida."""
    commit = "e4e010f2" + "0" * 32
    sellos = iter([f"{commit} aaaaaaaaaaaa", f"{commit} aaaaaaaaaaaa", f"{commit} bbbbbbbbbbbb"])
    cambiados = iter([["static/app.js"], ["static/app.js", "app/main.py"]])
    excel = _correr_el_probador(tmp_path, monkeypatch, cambiados, sellos)
    renglones = _renglones_del_resumen(excel)
    a_medias = next(r for r in renglones if r.startswith("CORRIDA A MEDIAS"))
    assert "CORRIDA A MEDIAS: 1 de 3 análisis" in a_medias
    assert "el mismo commit e4e010f2, con otros cambios sin commitear" in a_medias
    assert (
        "Archivos del repositorio que no estaban como en el commit al parar: "
        "static/app.js, app/main.py."
    ) in a_medias
    assert "quedó a medias porque cambió el código del motor" in capsys.readouterr().out


def test_el_ensayo_corre_un_caso_con_fecha_del_servicio_de_punta_a_punta(tmp_path):
    """El revisor recibe el caso con su RIPS simulado sin que nada se caiga: el
    análisis de mentira ve la misma fecha que le llegaría al motor."""
    caso = _del_escenario("radicada_despues_del_contrato")[0]
    vistos = {}

    async def analizar(c, factura):
        vistos["rips"] = pia.rips_de_prueba(c, factura)
        return await _motor_de_mentira()(c, factura)

    filas = asyncio.run(
        pia.correr([caso], analizar, 1, tmp_path / "r.jsonl", avisar=lambda _: None)
    )
    assert vistos["rips"].fecha_ingreso.date() == _fecha(caso["fecha_servicio"])
    assert vistos["rips"].factura == pia.factura_de_prueba(caso["id"], 1)
    assert filas[0]["chequeos"]["menciona_todo"] and filas[0]["chequeos"]["valor_principal"] is None
