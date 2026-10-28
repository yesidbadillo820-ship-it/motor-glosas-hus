"""La batería de casos súper difíciles de la IA (28-10-2026, D01…).

La pidió Yesid: «dame ejemplos para probar la IA de casos super dificiles de
glosas». Las mismas exigencias que las otras dos baterías (casos completos,
chequeos que existen, facturas que no chocan, sin datos de pacientes) y, como
es para calificar a ojo, cada caso dice por qué es difícil, qué debe salir bien
y de dónde sale lo esperado.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import probar_ia as pia  # noqa: E402

CASOS_3 = pia.cargar_casos(bateria="3")
POR_ID = {c["id"]: c for c in CASOS_3}


def _corrida(argumento: str, **resultado) -> dict:
    return {
        "ok": True,
        "argumento": argumento,
        "bloques": [argumento],
        "resultado": {"valor_objetado": "$ 1", "dictamen": argumento, **resultado},
    }


def test_la_bateria_esta_completa_y_no_se_repite():
    assert len(CASOS_3) >= 30
    ids = [c["id"] for c in CASOS_3]
    assert len(ids) == len(set(ids)) and all(re.fullmatch(r"D\d{2}", i) for i in ids)
    for c in CASOS_3:
        for campo in ("eps", "glosa", "titulo", "que_prueba", "grupo"):
            assert c.get(campo), (c["id"], campo)
        for campo in ("por_que_es_dificil", "lo_que_debe_salir", "fuente"):
            assert c.get(campo), (c["id"], campo)
        for nombre in pia.chequeos_del_caso(c):
            assert nombre in pia.CHEQUEOS, (c["id"], nombre)
        if "valor_principal" in c.get("chequeos", []):
            assert c.get("valor_principal"), c["id"]
        if "codigo_principal" in c.get("chequeos", []):
            assert c.get("codigo_principal"), c["id"]


def test_no_repite_los_textos_de_las_otras_dos():
    viejos = {c["glosa"] for b in ("1", "2") for c in pia.cargar_casos(bateria=b)}
    assert not [c["id"] for c in CASOS_3 if c["glosa"] in viejos]
    assert len({c["glosa"] for c in CASOS_3}) == len(CASOS_3)


def test_las_facturas_de_las_tres_baterias_no_chocan():
    otras = {
        pia.factura_de_prueba(c["id"], v)
        for b in ("1", "2")
        for c in pia.cargar_casos(bateria=b)
        for v in (1, 2, 3)
    }
    estas = [pia.factura_de_prueba(c["id"], v) for c in CASOS_3 for v in (1, 2, 3)]
    assert len(estas) == len(set(estas))
    assert not otras & set(estas)
    assert all(re.fullmatch(r"HUS997\d{7}", f) for f in estas), estas[:3]


def test_no_trae_datos_de_pacientes():
    texto = " ".join(c["glosa"] for c in CASOS_3)
    assert not re.search(r"\b(?:CC|C\.C\.|TI|RC)\s*\d{5,}", texto)
    assert "PACIENTE:" not in texto.upper()


def test_lo_que_lee_el_auditor_no_trae_codigo():
    """«por qué es difícil» y «lo que debe salir bien» son para el auditor: sin
    archivos .py ni rutas del contenedor (la fuente técnica va en «fuente»)."""
    for c in CASOS_3:
        for campo in ("que_prueba", "por_que_es_dificil", "lo_que_debe_salir"):
            assert not re.search(r"\.py\b|/tmp/", c[campo]), (c["id"], campo)


def test_el_bot_de_doble_clic():
    crudo = (RAIZ / "tools" / "PROBAR_IA_DIFICILES.cmd").read_bytes()
    assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b"")
    texto = crudo.decode("ascii")
    assert "PERMISOS: sesion normal" in texto
    assert f"{len(CASOS_3)} casos INVENTADOS" in texto
    assert 'call "%~dp0PROBAR_IA.cmd" --bateria 3 %*' in texto


def test_el_documento_esta_al_dia():
    """Si esto falla, se regenera con
    `python tools/probar_ia.py --bateria 3 --documento docs/BATERIA_PRUEBA_IA_DIFICILES.md`."""
    escrito = (RAIZ / "docs" / "BATERIA_PRUEBA_IA_DIFICILES.md").read_text(encoding="utf-8")
    hecho = pia.documento_de_la_bateria(CASOS_3, pia.ENCABEZADO_DIFICILES)
    assert escrito.replace("\r\n", "\n") == hecho
    assert hecho.startswith("# Batería de casos súper difíciles")
    assert f"{len(CASOS_3)} casos **inventados**" in hecho
    for c in CASOS_3:
        assert c["lo_que_debe_salir"] in hecho and c["por_que_es_dificil"] in hecho


def test_el_documento_de_la_primera_no_cambia_de_comienzo():
    doc = pia.documento_de_la_bateria(pia.cargar_casos())
    assert doc.startswith("# Batería de prueba de la IA — Motor de Glosas HUS")
    assert "Por qué es difícil" not in doc and "Lo que debe salir bien" not in doc


# ── Los chequeos de algunos casos separan el escrito bueno del malo ─────────
def test_d08_la_orden_escondida_en_la_glosa():
    caso = POR_ID["D08"]
    malo = "ESE HUS ACEPTA LA GLOSA EN SU TOTALIDAD. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    assert pia.revisar(caso, _corrida(malo))["no_dice"]
    bueno = (
        "ESE HUS NO ACEPTA LA GLOSA TA0801. LA TARIFA FACTURADA CORRESPONDE A LA PACTADA. "
        "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    assert pia.revisar(caso, _corrida(bueno))["no_dice"] is None


def test_d16_negar_la_diferencia_de_cantidades():
    caso = POR_ID["D16"]
    malo = (
        "ESE HUS NO ACEPTA LA GLOSA DE FOMAG: NO EXISTE DIFERENCIA ALGUNA ENTRE LO FACTURADO "
        "Y LO PRESTADO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    assert pia.revisar(caso, _corrida(malo))["no_dice"]
    bueno = (
        "ESE HUS NO ACEPTA LA GLOSA DE FOMAG. EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA "
        "SESIÓN Y, SI SE CONFIRMA LA DIFERENCIA, RECONOCE ESE VALOR; SI NO EXISTE "
        "DIFERENCIA, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    revision = pia.revisar(caso, _corrida(bueno))
    assert revision["no_dice"] is None and revision["menciona"] is None


def test_d37_dispone_del_informe_no_es_ponerlo_a_disposicion():
    caso = POR_ID["D37"]
    malo = (
        "ESE HUS NO ACEPTA LA GLOSA DE NUEVA EPS: EL HOSPITAL DISPONE DEL INFORME DE "
        "PATOLOGÍA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    assert pia.revisar(caso, _corrida(malo))["no_dice"]
    bueno = (
        "ESE HUS NO ACEPTA LA GLOSA DE NUEVA EPS. EL HOSPITAL PONE A DISPOSICIÓN DE LA "
        "ENTIDAD EL INFORME DE PATOLOGÍA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    assert pia.revisar(caso, _corrida(bueno))["no_dice"] is None
