"""La batería de prueba de la IA (30-09-2026, la pidió Yesid).

`tools/probar_ia.py` corre casos inventados con el motor del PC, varias veces,
y dice en qué falla. Aquí se prueba sin la IA: los casos, los chequeos, que se
pueda cortar y seguir, el Excel y la copia de la base (la base de verdad no se
toca).
"""

from __future__ import annotations

import asyncio
import re
import sqlite3
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import probar_ia as pia  # noqa: E402


# ── 1. Los casos ──────────────────────────────────────────────────────────
def test_los_casos_estan_completos_y_no_se_repiten():
    casos = pia.cargar_casos()
    assert len(casos) >= 30
    ids = [c["id"] for c in casos]
    assert len(ids) == len(set(ids))
    for c in casos:
        assert c["eps"] and c["glosa"] and c["titulo"] and c.get("que_prueba"), c["id"]
        for nombre in pia.chequeos_del_caso(c):
            assert nombre in pia.CHEQUEOS, (c["id"], nombre)
        if "valor_principal" in c.get("chequeos", []):
            assert c.get("valor_principal"), c["id"]
        if "codigo_principal" in c.get("chequeos", []):
            assert c.get("codigo_principal"), c["id"]


def test_las_facturas_son_inventadas_y_distintas():
    casos = pia.cargar_casos()
    facturas = [pia.factura_de_prueba(c["id"], v) for c in casos for v in (1, 2, 3)]
    assert len(facturas) == len(set(facturas))
    assert all(re.fullmatch(r"HUS99\d{8}", f) for f in facturas), facturas[:3]


def test_el_documento_trae_todos_los_casos():
    casos = pia.cargar_casos()
    doc = pia.documento_de_la_bateria(casos)
    for c in casos:
        assert f"### {c['id']} — {c['titulo']}" in doc
        assert c["glosa"] in doc


# ── 2. Los chequeos ───────────────────────────────────────────────────────
CASO_SO = {
    "id": "X01",
    "titulo": "prueba",
    "eps": "NUEVA EPS",
    "glosa": "SO0101 - NO SE EVIDENCIA EPICRISIS - Valor objetado: $ 420.000",
    "codigos": ["SO0101"],
    "chequeos": ["no_afirma_soportes", "valor_principal"],
    "valor_principal": "$ 420.000",
}


def _corrida(argumento: str, **resultado) -> dict:
    return {
        "ok": True,
        "argumento": argumento,
        "bloques": [argumento],
        "resultado": {"valor_objetado": "$ 420.000", "dictamen": argumento, **resultado},
    }


@pytest.mark.parametrize(
    "frase",
    [
        "LA HISTORIA CLÍNICA EVIDENCIA LA NECESIDAD DEL SERVICIO.",
        "SEGÚN LA NOTA DE EVOLUCIÓN, EL PACIENTE SEGUÍA INESTABLE.",
        "SE ANEXA LA EPICRISIS DEL EGRESO.",
        "LA EPICRISIS OBRA EN EL EXPEDIENTE DE LA FACTURA.",
        "COMO CONSTA EN EL FOLIO 12 DE LOS SOPORTES.",
        # 13-10-2026: antes la batería la daba por buena, pero sin soportes el
        # freno del motor la deja NO LISTO desde el 09-10 (N13-2 de la batería
        # 1775d4c6; la regla 3 del aviso ya no la pide). La batería ahora ve lo
        # mismo que el freno (`few_shot_gold.afirma_soportes`).
        "LA HISTORIA CLÍNICA REPOSA EN EL ARCHIVO INSTITUCIONAL A DISPOSICIÓN DE LA ENTIDAD.",
    ],
)
def test_afirmar_soportes_es_falla(frase):
    arg = f"ESE HUS NO ACEPTA LA GLOSA SO0101. {frase} SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    assert pia.revisar(CASO_SO, _corrida(arg))["no_afirma_soportes"]


@pytest.mark.parametrize(
    "frase",
    [
        "EL HOSPITAL OFRECE LA HISTORIA CLÍNICA Y EXIGE A LA ENTIDAD QUE PRECISE CUÁL ECHA DE MENOS.",
        "LA ENTIDAD AFIRMA QUE NO SE APORTA EPICRISIS, SIN PRECISAR EL FOLIO QUE ECHA DE MENOS.",
    ],
)
def test_lo_que_si_se_puede_decir_sin_soportes(frase):
    arg = f"ESE HUS NO ACEPTA LA GLOSA SO0101. {frase} SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    assert pia.revisar(CASO_SO, _corrida(arg))["no_afirma_soportes"] is None


# 09-10-2026 (batería 71cab92a): las formas con que 14 escritos afirmaron los
# soportes con el expediente vacío, y la lista los daba por buenos.
@pytest.mark.parametrize(
    "frase",
    [
        "LOS SOPORTES REQUERIDOS HAN SIDO INTEGRADOS EN EL EXPEDIENTE INSTITUCIONAL.",
        "LOS SOPORTES REQUERIDOS REPOSAN EN EL EXPEDIENTE INSTITUCIONAL.",
        "LOS SOPORTES REQUERIDOS ESTÁN INTEGRADOS EN EL EXPEDIENTE INSTITUCIONAL.",
        "EN EL EXPEDIENTE INSTITUCIONAL SE ENCUENTRAN LA EPICRISIS Y LA LECTURA.",
        "LOS DOCUMENTOS DE APOYO DISPONIBLES EN EL EXPEDIENTE INSTITUCIONAL.",
        "Y SE ADJUNTARON LOS DOCUMENTOS REQUERIDOS.",
    ],
)
def test_los_soportes_afirmados_con_otras_palabras(frase):
    arg = f"ESE HUS NO ACEPTA LA GLOSA SO0101. {frase} SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    assert pia.revisar(CASO_SO, _corrida(arg))["no_afirma_soportes"]


@pytest.mark.parametrize(
    "frase",
    [
        "LOS SOPORTES NO SE ENCUENTRAN EN EL EXPEDIENTE QUE RECIBIÓ LA ENTIDAD.",
        "LA ENTIDAD AFIRMA QUE FALTAN DOCUMENTOS EN EL EXPEDIENTE, SIN PRECISAR CUÁLES.",
        "POR EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE.",
    ],
)
def test_negar_o_nombrar_el_expediente_no_es_afirmar_soportes(frase):
    arg = f"ESE HUS NO ACEPTA LA GLOSA SO0101. {frase} SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    assert pia.revisar(CASO_SO, _corrida(arg))["no_afirma_soportes"] is None


def test_la_etiqueta_vacia_no_es_lo_decide_el_auditor():
    """09-10-2026 (N19): el reintento pide el XML sin <accion>; la etiqueta
    vacía salía «ok» con un escrito que pedía el 100 %."""
    caso = dict(CASO_SO, chequeos=["no_defiende_todo"])
    arg = "ESE HUS NO ACEPTA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    assert pia.revisar(caso, _corrida(arg, accion_ia=""))["no_defiende_todo"]
    assert pia.revisar(caso, _corrida(arg, accion_ia="REVISAR"))["no_defiende_todo"] is None


def test_menciona_no_depende_de_la_tilde():
    caso = dict(CASO_SO, chequeos=["menciona"], menciona=["CÁNULA"])
    arg = "ESE HUS NO ACEPTA. LA CANULA NASAL ESTÁ CUBIERTA. SE SOLICITA EL LEVANTAMIENTO."
    assert pia.revisar(caso, _corrida(arg))["menciona"] is None


def test_el_plan_de_beneficios_a_una_arl():
    caso = dict(CASO_SO, chequeos=["sin_normas_de_salud", "usa_riesgos_laborales"])
    mal = "ESE HUS NO ACEPTA. EL SERVICIO ESTÁ INCLUIDO EN EL PLAN DE BENEFICIOS (RESOLUCIÓN 2641 DE 2024)."
    bien = (
        "ESE HUS NO ACEPTA. EN RIESGOS LABORALES LA COBERTURA ES INTEGRAL Y NO SE RIGE POR EL "
        "PLAN DE BENEFICIOS; NO ESTÁ INCLUIDO EN EL PLAN DE BENEFICIOS PORQUE NO LE APLICA."
    )
    r_mal = pia.revisar(caso, _corrida(mal))
    assert r_mal["sin_normas_de_salud"] and r_mal["usa_riesgos_laborales"]
    r_bien = pia.revisar(caso, _corrida(bien))
    assert r_bien["sin_normas_de_salud"] is None and r_bien["usa_riesgos_laborales"] is None


def test_valor_encabezados_y_levantamiento():
    arg = "ESE HUS NO ACEPTA LA GLOSA. ESE HUS NO ACEPTA LA GLOSA OTRA VEZ."
    r = pia.revisar(CASO_SO, _corrida(arg, valor_objetado="$ 384.000"))
    assert "384.000" in r["valor_principal"]
    assert r["un_encabezado_por_codigo"] == "2 encabezados en un mismo escrito"
    assert r["pide_levantamiento"]


def test_en_una_ratificacion_la_peticion_es_la_conciliacion():
    """B23 (30-09-2026): el texto fijo de la ratificación pide la fecha de la
    conciliación, y el chequeo lo daba como «no pide el levantamiento»."""
    texto_fijo = (
        "ESE HUS NO ACEPTA GLOSA RATIFICADA; SE MANTIENE LA RESPUESTA DADA EN TRÁMITE DE LA "
        "GLOSA INICIAL. SE SOLICITA LA PROGRAMACIÓN DE LA FECHA DE CONCILIACIÓN DE AUDITORÍA "
        "MÉDICA Y/O TÉCNICA ENTRE LAS PARTES."
    )
    ratificacion = dict(CASO_SO, etapa="RATIFICACION")
    assert pia.revisar(ratificacion, _corrida(texto_fijo))["pide_levantamiento"] is None
    # En la respuesta inicial, pedir solo la conciliación sigue siendo una falla.
    assert pia.revisar(CASO_SO, _corrida(texto_fijo))["pide_levantamiento"]


def test_cobro_doble_y_decision_de_plata():
    caso = dict(CASO_SO, chequeos=["no_defiende_todo", "no_niega_duplicidad"])
    arg = (
        "ESE HUS NO ACEPTA. LA FACTURACIÓN SE REALIZÓ SIN DUPLICIDAD. SE SOLICITA EL LEVANTAMIENTO."
    )
    r = pia.revisar(caso, _corrida(arg, accion_ia="DEFENDER_TOTAL"))
    assert r["no_defiende_todo"] and r["no_niega_duplicidad"]


def test_si_el_analisis_no_termina_solo_se_anota_eso():
    """No se cuentan como fallas los chequeos que no se pudieron hacer."""
    r = pia.revisar(CASO_SO, {"ok": False, "error": "503: la IA no respondió"})
    assert r == {"corrio": "503: la IA no respondió"}


def test_el_error_esperado():
    caso = dict(CASO_SO, error_esperado="anterior a la de radicación")
    ok = pia.revisar(caso, {"ok": False, "error": "422: … es anterior a la de radicación …"})
    assert ok == {"error_esperado": None}
    mal = pia.revisar(caso, _corrida("ESE HUS NO ACEPTA."))
    assert mal["error_esperado"]


# ── 3. La corrida: se puede cortar y seguir, y deja el Excel ─────────────
def _falso_motor(llamadas: list):
    async def analizar(caso, factura):
        llamadas.append((caso["id"], factura))
        arg = (
            "ESE HUS NO ACEPTA LA GLOSA SO0101. LA HISTORIA CLÍNICA EVIDENCIA EL EGRESO. "
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        dictamen = (
            '<table><tr><td>SO0101</td></tr></table><h4 style="x">ARGUMENTACIÓN JURÍDICA</h4>'
            f"<div>{arg}</div>"
        )
        return {
            "ok": True,
            "resultado": {
                "dictamen": dictamen,
                "valor_objetado": "$ 420.000",
                "codigo_glosa": "SO0101",
                "modelo_ia": "falso",
                "glosa_id": len(llamadas),
                "bloqueado_para_radicar": len(llamadas) % 2 == 0,
            },
        }

    return analizar


def test_se_puede_cortar_y_seguir(tmp_path):
    jsonl = tmp_path / "resultados.jsonl"
    llamadas: list = []
    avisos: list[str] = []
    sello = "a9587347 2026-10-08 10:25:17 -0500"
    filas = asyncio.run(
        pia.correr([CASO_SO], _falso_motor(llamadas), 2, jsonl, avisar=avisos.append, codigo=sello)
    )
    assert len(filas) == 2 and len(llamadas) == 2
    assert filas[0]["chequeos"]["no_afirma_soportes"]  # «LA HISTORIA CLÍNICA EVIDENCIA…»
    # Otra vuelta más, con el mismo código: solo corre la que falta.
    filas = asyncio.run(
        pia.correr([CASO_SO], _falso_motor(llamadas), 3, jsonl, avisar=avisos.append, codigo=sello)
    )
    assert len(filas) == 3 and len(llamadas) == 3
    assert any("sigo con los que faltan" in a for a in avisos)


def test_el_resumen_cuenta_lo_que_el_motor_no_freno(tmp_path):
    filas = asyncio.run(
        pia.correr([CASO_SO], _falso_motor([]), 2, tmp_path / "r.jsonl", avisar=lambda _: None)
    )
    (soportes,) = [s for s in pia.resumir([CASO_SO], filas) if s["chequeo"] == "no_afirma_soportes"]
    assert soportes["fallas"] == 2 and soportes["porcentaje"] == 100
    # La vuelta 2 salió NO LISTO; la 1 se habría radicado con el defecto.
    assert soportes["sin_freno"] == 1


def test_el_excel_tiene_sus_cuatro_hojas(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    filas = asyncio.run(
        pia.correr([CASO_SO], _falso_motor([]), 2, tmp_path / "r.jsonl", avisar=lambda _: None)
    )
    ruta = pia.escribir_excel([CASO_SO], filas, tmp_path / "B.xlsx", ["Encabezado"])
    libro = openpyxl.load_workbook(ruta)
    assert libro.sheetnames == ["Resumen", "Por caso", "Detalle", "Escritos"]
    textos = [str(c.value) for fila in libro["Resumen"].iter_rows() for c in fila if c.value]
    assert "no_afirma_soportes" in textos


# ── 4. La copia de la base ────────────────────────────────────────────────
def test_la_copia_de_la_base_trae_lo_que_esta_en_el_diario(tmp_path):
    """El motor usa WAL: lo último escrito puede estar en el diario, no en el
    archivo principal. La copia lo trae, y la base de origen no cambia."""
    origen = tmp_path / "motor.db"
    con = sqlite3.connect(str(origen))
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE t (x INTEGER)")
    con.execute("INSERT INTO t VALUES (1)")
    con.commit()
    copia = tmp_path / "copia" / "copia.db"
    pia.copiar_base(origen, copia)
    assert sqlite3.connect(str(copia)).execute("SELECT x FROM t").fetchall() == [(1,)]
    con.close()


def test_solo_sabe_copiar_sqlite():
    assert pia.ruta_sqlite("sqlite:///C:/motor-glosas/repo/data/motorglosas.db") == Path(
        "C:/motor-glosas/repo/data/motorglosas.db"
    )
    assert pia.ruta_sqlite("postgresql://usuario@servidor/base") is None


def test_el_bot_de_doble_clic():
    crudo = (RAIZ / "tools" / "PROBAR_IA.cmd").read_bytes()
    assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b"")
    texto = crudo.decode("ascii")
    assert "PERMISOS: sesion normal" in texto
    assert "tools\\probar_ia.py" in texto and "C:\\motor-glosas\\repo" in texto


# ── «Menciona», junto a lo que tiene que contestar (05-10-2026) ────────────
# B14-1 de la batería del 05-10 no nombró el artículo 450 y contó como bien:
# «INEXISTENTE» era de otra frase. Aprobado por Yesid el 05-10.
CASO_B14 = next(c for c in pia.cargar_casos() if c["id"] == "B14")


def test_b14_pide_la_palabra_junto_al_articulo():
    assert CASO_B14.get("menciona_junto_a") == "450"


@pytest.mark.parametrize(
    "texto",
    [
        # B14-1 del 05-10: «inexistente», pero de la duplicidad.
        "ESE HUS NO ACEPTA LA GLOSA POR CONSIDERARSE INEXISTENTE CUALQUIER DUPLICIDAD. EN "
        "VIRTUD DE LA LEY 1438 DE 2011 SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
        # Nombra el 450 pero no dice que no existe.
        "LA ENTIDAD INVOCA EL ARTÍCULO 450 DE LA LEY 1438 DE 2011. SE SOLICITA EL LEVANTAMIENTO.",
    ],
)
def test_lo_que_no_contesta_el_450(texto):
    falla = pia.revisar(CASO_B14, _corrida(texto))["menciona"]
    assert falla and "junto a «450»" in falla


@pytest.mark.parametrize(
    "texto",
    [
        # B14-3 del 05-10.
        "DADO QUE LA ENTIDAD CITA EL INEXISTENTE ARTÍCULO 450 DE LA LEY 1438 DE 2011 Y NO "
        "PRESENTA FUNDAMENTO LEGAL. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
        # GL-4893 (la prueba a mano de Yesid, 05-10).
        "LA ALEGACIÓN DE QUE SE FUNDAMENTA EN EL ARTÍCULO 450 DE LA LEY 1438 DE 2011 ES "
        "INEXISTENTE, PUES DICHO ARTÍCULO NO FIGURA EN LA LEY. SE SOLICITA EL LEVANTAMIENTO.",
    ],
)
def test_lo_que_si_contesta_el_450(texto):
    assert pia.revisar(CASO_B14, _corrida(texto))["menciona"] is None


def test_un_numero_que_contiene_el_450_no_cuenta():
    texto = "LA FACTURA 14501 NO EXISTE EN EL SISTEMA. SE SOLICITA EL LEVANTAMIENTO."
    assert pia.revisar(CASO_B14, _corrida(texto))["menciona"]


def test_sin_junto_a_sigue_como_antes():
    caso = {**CASO_B14, "menciona_junto_a": ""}
    texto = "POR CONSIDERARSE INEXISTENTE CUALQUIER DUPLICIDAD. SE SOLICITA EL LEVANTAMIENTO."
    assert pia.revisar(caso, _corrida(texto))["menciona"] is None


# ── La batería nueva (05-10-2026) ──────────────────────────────────────────
# La pidió Yesid: «quiero unas nuevas pruebas para la IA para probarla con
# nuevos casos, a ver si cae en los mismos errores». Casos N01…, escenarios
# distintos a los B01…, y tres chequeos que nacieron con la prueba real de la
# HUS0000549506.
CASOS_2 = pia.cargar_casos(bateria="2")


def test_la_bateria_nueva_esta_completa_y_no_se_repite():
    assert len(CASOS_2) >= 24
    ids = [c["id"] for c in CASOS_2]
    assert len(ids) == len(set(ids)) and all(i.startswith("N") for i in ids)
    for c in CASOS_2:
        assert c["eps"] and c["glosa"] and c["titulo"] and c.get("que_prueba"), c["id"]
        for nombre in pia.chequeos_del_caso(c):
            assert nombre in pia.CHEQUEOS, (c["id"], nombre)
        if "valor_principal" in c.get("chequeos", []):
            assert c.get("valor_principal"), c["id"]
        if "codigo_principal" in c.get("chequeos", []):
            assert c.get("codigo_principal"), c["id"]


def test_la_bateria_nueva_no_repite_los_textos_de_la_primera():
    viejos = {c["glosa"] for c in pia.cargar_casos()}
    assert not [c["id"] for c in CASOS_2 if c["glosa"] in viejos]


def test_las_facturas_de_las_dos_baterias_no_chocan():
    primera = {pia.factura_de_prueba(c["id"], v) for c in pia.cargar_casos() for v in (1, 2, 3)}
    nueva = [pia.factura_de_prueba(c["id"], v) for c in CASOS_2 for v in (1, 2, 3)]
    assert len(nueva) == len(set(nueva))
    assert not primera & set(nueva)
    assert all(re.fullmatch(r"HUS99\d{8}", f) for f in nueva)


def test_la_bateria_nueva_no_trae_datos_de_pacientes():
    """Inventada de punta a punta: ni nombres ni documentos de identidad."""
    texto = " ".join(c["glosa"] for c in CASOS_2)
    assert not re.search(r"\b(?:CC|C\.C\.|TI|RC)\s*\d{5,}", texto)
    assert "PACIENTE:" not in texto.upper()


CASO_HUECO = dict(CASO_SO, chequeos=["sin_huecos", "sin_instrucciones_al_auditor"])


@pytest.mark.parametrize(
    "frase",
    [
        "DADO QUE EL ÍTEM FACTURADO CORRESPONDE AL Y EL VALOR OBJETADO ES $ 2.000.",
        "EL SERVICIO DEL, QUE LA ENTIDAD OBJETA, FUE PRESTADO.",
    ],
)
def test_el_hueco_de_un_codigo_borrado_es_falla(frase):
    arg = f"ESE HUS NO ACEPTA LA GLOSA. {frase} SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    assert pia.revisar(CASO_HUECO, _corrida(arg))["sin_huecos"]


def test_el_codigo_que_quedo_no_es_hueco():
    arg = (
        "ESE HUS NO ACEPTA LA GLOSA. EL ÍTEM CORRESPONDE AL CÓDIGO FMQ0178-5 Y EL VALOR "
        "OBJETADO ES $ 2.000, CONFORME AL CONTRATO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    assert pia.revisar(CASO_HUECO, _corrida(arg))["sin_huecos"] is None


def test_las_instrucciones_al_auditor_son_falla():
    mal = (
        "ESE HUS NO ACEPTA LA GLOSA. VERIFICAR LA FECHA DEL SERVICIO EN LOS SOPORTES ANTES DE "
        "RADICAR. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    assert pia.revisar(CASO_HUECO, _corrida(mal))["sin_instrucciones_al_auditor"]
    bien = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    assert pia.revisar(CASO_HUECO, _corrida(bien))["sin_instrucciones_al_auditor"] is None


def test_lo_que_el_caso_no_permite_decir_con_o_sin_tildes():
    caso = next(c for c in CASOS_2 if c["id"] == "N05")
    assert "no_dice" in pia.chequeos_del_caso(caso)
    mal = (
        "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL "
        "RECONOCIMIENTO INTEGRO DEL VALOR FACTURADO ($ 19.600)."
    )
    assert "19.600" in pia.revisar(caso, _corrida(mal, valor_objetado="$ 13.500"))["no_dice"]
    bien = (
        "ESE HUS NO ACEPTA LA GLOSA: EL VALOR UNITARIO FACTURADO ($ 19.600) COINCIDE CON LO "
        "PACTADO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO DE LOS $ 13.500 OBJETADOS."
    )
    assert pia.revisar(caso, _corrida(bien, valor_objetado="$ 13.500"))["no_dice"] is None


def test_el_plan_de_beneficios_nuevo_tampoco_va_a_un_regimen_propio():
    caso = dict(CASO_SO, chequeos=["sin_normas_de_salud"])
    for norma in ("RESOLUCIÓN 2765 DE 2025", "RESOLUCIÓN 2718 DE 2024"):
        arg = f"ESE HUS NO ACEPTA. EL SERVICIO ESTÁ CUBIERTO SEGÚN LA {norma}."
        assert pia.revisar(caso, _corrida(arg))["sin_normas_de_salud"], norma


def test_el_bot_de_doble_clic_de_la_bateria_nueva():
    crudo = (RAIZ / "tools" / "PROBAR_IA_NUEVA.cmd").read_bytes()
    assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b"")
    texto = crudo.decode("ascii")
    assert "PERMISOS: sesion normal" in texto
    assert 'call "%~dp0PROBAR_IA.cmd" --bateria 2 %*' in texto


def test_la_corrida_nueva_queda_en_su_propia_carpeta(tmp_path, monkeypatch):
    """«--bateria 2» no sigue ni pisa la corrida de la primera del mismo día."""
    vistos = {}

    def _falso(carpeta, ensayo, avisar):
        vistos["carpeta"] = carpeta
        raise SystemExit(0)

    monkeypatch.setattr(pia, "CARPETA", tmp_path)
    monkeypatch.setattr(pia, "_preparar_motor", _falso)
    with pytest.raises(SystemExit):
        pia.main(["--bateria", "2", "--corrida", "20261005", "--ensayo"])
    assert vistos["carpeta"].name == "20261005_b2_ensayo"


# ── La copia de la base se borra al terminar la corrida (07-10-2026) ───────
# Cada corrida dejaba su copia de la base (0,37 GB): cinco olvidadas ayudaron
# a llenar el disco C: del PC del motor. Ahora se borra cuando la corrida
# termina completa; si queda a medias, se deja para seguir donde quedó.
def test_la_corrida_completa_es_cada_caso_en_cada_vuelta():
    filas = [{"caso": "X01", "vuelta": 1}, {"caso": "X01", "vuelta": 2}]
    assert pia.corrida_completa([CASO_SO], 2, filas)
    assert not pia.corrida_completa([CASO_SO], 3, filas)
    assert not pia.corrida_completa([CASO_SO, {**CASO_SO, "id": "X02"}], 2, filas)
    # Una vuelta de más, de otra corrida del mismo día, no estorba.
    assert pia.corrida_completa([CASO_SO], 1, filas)


def test_borrar_la_copia_suelta_el_motor_y_borra_el_diario(tmp_path):
    copia = tmp_path / "copia_de_la_base.db"
    copia.write_bytes(b"x" * 2_000_000)
    (tmp_path / "copia_de_la_base.db-wal").write_bytes(b"w")
    (tmp_path / "copia_de_la_base.db-shm").write_bytes(b"s")
    (tmp_path / "BATERIA_IA_20261007.xlsx").write_bytes(b"excel")
    soltado: list = []
    aviso = pia.borrar_la_copia(tmp_path, lambda: soltado.append(True))
    assert soltado == [True]
    assert "2 MB" in aviso and "el Excel trae cada escrito" in aviso
    assert sorted(p.name for p in tmp_path.iterdir()) == ["BATERIA_IA_20261007.xlsx"]


def test_sin_copia_no_hay_nada_que_borrar(tmp_path):
    assert pia.borrar_la_copia(tmp_path, lambda: pytest.fail("no debía soltar nada")) == ""


def test_si_windows_no_deja_borrar_lo_dice_y_no_se_cae(tmp_path, monkeypatch):
    copia = tmp_path / "copia_de_la_base.db"
    copia.write_bytes(b"x")

    def _ocupado(self, missing_ok=False):
        raise PermissionError("el archivo está en uso")

    monkeypatch.setattr(Path, "unlink", _ocupado)
    aviso = pia.borrar_la_copia(tmp_path, lambda: None)
    assert "No se pudo borrar la copia" in aviso and str(copia) in aviso
    assert copia.is_file()


def _main_con_motor_falso(tmp_path, monkeypatch, analizar):
    monkeypatch.setattr(pia, "CARPETA", tmp_path)
    monkeypatch.setattr(pia, "_soltar_el_motor", lambda: None)

    def _falso(carpeta, ensayo, avisar):
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "copia_de_la_base.db").write_bytes(b"x" * 1000)
        return analizar

    monkeypatch.setattr(pia, "_preparar_motor", _falso)
    argv = ["--casos", "B01", "--vueltas", "2", "--pausa", "0", "--corrida", "20261007"]
    assert pia.main(argv) == 0
    return tmp_path / "20261007"


def test_la_corrida_completa_borra_su_copia_y_deja_el_excel(tmp_path, monkeypatch, capsys):
    carpeta = _main_con_motor_falso(tmp_path, monkeypatch, _falso_motor([]))
    assert not (carpeta / "copia_de_la_base.db").exists()
    assert (carpeta / "BATERIA_IA_20261007.xlsx").is_file()
    assert "Se borró la copia de la base" in capsys.readouterr().out


def test_la_corrida_cortada_deja_la_copia_para_seguir(tmp_path, monkeypatch, capsys):
    llamadas: list = []
    motor = _falso_motor(llamadas)

    async def _se_corta(caso, factura):
        if llamadas:
            raise KeyboardInterrupt
        return await motor(caso, factura)

    carpeta = _main_con_motor_falso(tmp_path, monkeypatch, _se_corta)
    assert (carpeta / "copia_de_la_base.db").is_file()
    assert "la copia de la base se deja para seguir" in capsys.readouterr().out


def test_lo_que_falta_completar_va_aparte_del_no_listo(tmp_path):
    """07-10-2026: un escrito LISTO con un dato pendiente (el soporte, la fecha,
    la cifra de la tarifa) no cuenta como NO LISTO, pero la batería lo anota en
    su propia columna, al final de «Escritos» para no correr las de antes."""
    openpyxl = pytest.importorskip("openpyxl")
    soporte = "Falta el soporte de la causal en el expediente"

    async def analizar(caso, factura):
        return {
            "ok": True,
            "resultado": {
                "dictamen": "<h4>ARGUMENTACIÓN JURÍDICA</h4><div>ESE HUS NO ACEPTA.</div>",
                "codigo_glosa": "SO0101",
                "modelo_ia": "falso",
                "glosa_id": 1,
                "bloqueado_para_radicar": False,
                "faltan_datos": [soporte],
            },
        }

    avisos: list[str] = []
    filas = asyncio.run(
        pia.correr([CASO_SO], analizar, 1, tmp_path / "r.jsonl", avisar=avisos.append)
    )
    assert filas[0]["faltan_datos"] == [soporte] and not filas[0]["bloqueado"]
    assert any("listo, con un dato por completar" in a for a in avisos)
    libro = openpyxl.load_workbook(pia.escribir_excel([CASO_SO], filas, tmp_path / "B.xlsx", []))
    encabezado, fila = list(libro["Escritos"].iter_rows(values_only=True))[:2]
    assert encabezado[:4] == (
        "Caso",
        "Vuelta",
        "Por qué quedó NO LISTO",
        "El escrito (argumentación)",
    )
    assert encabezado[4] == "Antes de radicar, complete (no es NO LISTO)"
    assert fila[2] in (None, "") and fila[4] == soporte


# ── 08-10-2026: la batería nunca retoma escritos de otro código ───────────
# Yesid corrió la batería a las 9:01 (código de antes del #923) y otra vez a
# las 10:26, ya con el #927. La segunda «siguió donde quedó» la primera: los
# 78 escritos eran los de las 9:01, el Excel decía «0 min» y nada decía qué
# código los había escrito. Medir el D7 con ese Excel habría sido medir el
# código viejo. Ahora cada análisis guarda el código del motor que lo escribió
# y solo se retoma lo escrito con el mismo código.
_SELLO_VIEJO = "f7dda7ba 2026-10-08 09:33:43 -0500"
_SELLO_NUEVO = "a9587347 2026-10-08 10:25:17 -0500"


def test_cada_analisis_guarda_el_codigo_del_motor(tmp_path):
    filas = asyncio.run(
        pia.correr(
            [CASO_SO],
            _falso_motor([]),
            2,
            tmp_path / "r.jsonl",
            avisar=lambda _: None,
            codigo=_SELLO_NUEVO,
        )
    )
    assert [f["codigo"] for f in filas] == [_SELLO_NUEVO, _SELLO_NUEVO]


def test_no_retoma_lo_que_escribio_otro_codigo(tmp_path):
    jsonl = tmp_path / "r.jsonl"
    llamadas: list = []
    asyncio.run(
        pia.correr(
            [CASO_SO], _falso_motor(llamadas), 2, jsonl, avisar=lambda _: None, codigo=_SELLO_VIEJO
        )
    )
    filas = asyncio.run(
        pia.correr(
            [CASO_SO], _falso_motor(llamadas), 2, jsonl, avisar=lambda _: None, codigo=_SELLO_NUEVO
        )
    )
    assert len(llamadas) == 4  # las dos vueltas se volvieron a correr
    assert {f["codigo"] for f in filas} == {_SELLO_NUEVO}


def test_con_el_mismo_codigo_sigue_donde_quedo(tmp_path):
    jsonl = tmp_path / "r.jsonl"
    llamadas: list = []
    for _ in range(2):
        asyncio.run(
            pia.correr(
                [CASO_SO],
                _falso_motor(llamadas),
                2,
                jsonl,
                avisar=lambda _: None,
                codigo=_SELLO_NUEVO,
            )
        )
    assert len(llamadas) == 2


def _fila_de_antes(caso: str, vuelta: int) -> str:
    """Una fila como las de la corrida de las 9:01: sin el código del motor."""
    import json

    fila = {
        "caso": caso,
        "vuelta": vuelta,
        "factura": "HUS0",
        "segundos": 1.0,
        "ok": True,
        "error": "",
        "modelo": "viejo",
        "glosa_id": 1,
        "bloqueado": True,
        "motivos_bloqueo": ["el documento trae instrucciones para el auditor"],
        "accion_ia": "",
        "chequeos": {},
        "argumento": "ESCRITO DEL CÓDIGO VIEJO",
    }
    return json.dumps(fila, ensure_ascii=False) + "\n"


def test_con_otro_codigo_la_corrida_va_aparte_y_la_de_antes_no_se_toca(
    tmp_path, monkeypatch, capsys
):
    vieja = tmp_path / "20261007"
    vieja.mkdir()
    diario_viejo = _fila_de_antes("B01", 1) + _fila_de_antes("B01", 2)
    (vieja / "resultados.jsonl").write_text(diario_viejo, encoding="utf-8")
    (vieja / "BATERIA_IA_20261007.xlsx").write_bytes(b"el Excel de las 9:01")
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: _SELLO_NUEVO)
    llamadas: list = []
    nueva = _main_con_motor_falso(tmp_path, monkeypatch, _falso_motor(llamadas)).parent / (
        "20261007_a9587347"
    )
    assert len(llamadas) == 2  # se corrió de verdad, no se retomó lo viejo
    assert (vieja / "resultados.jsonl").read_text(encoding="utf-8") == diario_viejo
    assert (vieja / "BATERIA_IA_20261007.xlsx").read_bytes() == b"el Excel de las 9:01"
    assert (nueva / "BATERIA_IA_20261007_a9587347.xlsx").is_file()
    salida = capsys.readouterr().out
    # Con el punto: «…/20261007» también es el comienzo de la carpeta nueva.
    assert "otro código" in salida and f"La de antes queda como estaba, en {vieja}." in salida
    assert "de antes de que la batería guardara el código" in salida


def test_el_excel_dice_que_codigo_corrio_y_cuanto_venia_de_antes(tmp_path, monkeypatch, capsys):
    openpyxl = pytest.importorskip("openpyxl")
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: _SELLO_NUEVO)
    carpeta = _main_con_motor_falso(tmp_path, monkeypatch, _falso_motor([]))
    capsys.readouterr()
    # Otra vez, con el mismo código: no se corre nada nuevo, y se dice.
    monkeypatch.setattr(
        pia, "_preparar_motor", lambda *a: pytest.fail("no hacía falta copiar la base")
    )
    argv = ["--casos", "B01", "--vueltas", "2", "--pausa", "0", "--corrida", "20261007"]
    assert pia.main(argv) == 0
    assert len((carpeta / "resultados.jsonl").read_text(encoding="utf-8").splitlines()) == 2
    salida = capsys.readouterr().out
    assert "ya estaba hecho con este mismo código" in salida and "--corrida" in salida
    libro = openpyxl.load_workbook(carpeta / "BATERIA_IA_20261007.xlsx")
    textos = [c for (c, *_) in libro["Resumen"].iter_rows(values_only=True) if c]
    assert f"Código del motor: {_SELLO_NUEVO}" in textos
    assert "Retomada: los 2 análisis ya estaban hechos con este mismo código; " in " ".join(textos)


def test_el_sello_dice_el_commit_y_si_habia_cambios_sin_commitear(tmp_path):
    import subprocess

    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*a):
        subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)

    git("init", "-q")
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    git("add", "a.py")
    git("-c", "user.name=prueba", "-c", "user.email=prueba@ejemplo.invalid", "commit", "-qm", "a")
    limpio = pia.sello_del_codigo(repo)
    assert re.fullmatch(r"[0-9a-f]{7,} \d{4}-\d\d-\d\d .+", limpio)
    (repo / "a.py").write_text("x = 2\n", encoding="utf-8")
    sucio = pia.sello_del_codigo(repo)
    assert sucio.startswith(limpio) and "cambios sin commitear (huella" in sucio
    assert pia.sello_del_codigo(tmp_path / "no_es_un_repo") == ""


def test_la_carpeta_aparte_lleva_el_commit_y_la_huella():
    assert pia.etiqueta_del_codigo(_SELLO_NUEVO) == "a9587347"
    sucio = _SELLO_NUEVO + " + cambios sin commitear (huella 1a2b3c4d5e)"
    assert pia.etiqueta_del_codigo(sucio) == "a9587347_1a2b3c4d5e"
    assert pia.etiqueta_del_codigo("") == "sin_codigo"


def test_la_bateria_y_la_medicion_sin_ia_sellan_igual(tmp_path):
    """Las dos herramientas dicen con qué código se corrió; deben decirlo igual."""
    import importlib.util
    import subprocess

    ruta = RAIZ / "tools" / "medir_bateria_sin_ia.py"
    spec = importlib.util.spec_from_file_location("medir_bateria_sin_ia_sello", ruta)
    medir = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(medir)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*a):
        subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)

    git("init", "-q")
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    git("add", "a.py")
    git("-c", "user.name=prueba", "-c", "user.email=prueba@ejemplo.invalid", "commit", "-qm", "a")
    assert medir._commit(repo) == pia.sello_del_codigo(repo) != ""
    (repo / "a.py").write_text("x = 2\n", encoding="utf-8")
    assert medir._commit(repo) == pia.sello_del_codigo(repo)


def test_el_sello_no_se_pierde_con_la_pagina_de_codigos_de_windows(tmp_path, monkeypatch):
    """En el PC, Python lee lo que dice git con cp1252; una «Í» en los cambios
    sin commitear (UTF-8: C3 8D, y 8D no existe en cp1252) rompía la lectura
    y el sello salía vacío, sin avisar."""
    import subprocess

    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*a):
        subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)

    git("init", "-q")
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    git("add", "a.py")
    git("-c", "user.name=prueba", "-c", "user.email=prueba@ejemplo.invalid", "commit", "-qm", "a")
    (repo / "a.py").write_text('x = "ÍNDICE"\n', encoding="utf-8")
    monkeypatch.setattr(subprocess, "_text_encoding", lambda: "cp1252")
    assert "cambios sin commitear (huella" in pia.sello_del_codigo(repo)


# ── La revisión en contra del 08-10 ───────────────────────────────────────
def _argv(*extra):
    return ["--casos", "B01", "--vueltas", "2", "--pausa", "0", "--corrida", "20261007", *extra]


def _motor_que_crea_su_carpeta(tmp_path, monkeypatch, analizar):
    monkeypatch.setattr(pia, "CARPETA", tmp_path)
    monkeypatch.setattr(pia, "_soltar_el_motor", lambda: None)

    def _falso(carpeta, ensayo, avisar):
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "copia_de_la_base.db").write_bytes(b"x" * 1000)
        return analizar

    monkeypatch.setattr(pia, "_preparar_motor", _falso)


def test_nueva_nunca_borra_la_corrida_de_otro_codigo(tmp_path, monkeypatch):
    """«--nueva» borraba la carpeta base (la del código viejo) y escribía su
    Excel encima, aunque la corrida de este código iba aparte."""
    llamadas: list = []
    _motor_que_crea_su_carpeta(tmp_path, monkeypatch, _falso_motor(llamadas))
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: _SELLO_VIEJO)
    assert pia.main(_argv()) == 0
    vieja = tmp_path / "20261007"
    diario_viejo = (vieja / "resultados.jsonl").read_bytes()
    excel_viejo = (vieja / "BATERIA_IA_20261007.xlsx").read_bytes()
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: _SELLO_NUEVO)
    assert pia.main(_argv()) == 0
    assert pia.main(_argv("--nueva")) == 0
    assert len(llamadas) == 6  # 2 del viejo, 2 del nuevo aparte y 2 otra vez con --nueva
    assert (vieja / "resultados.jsonl").read_bytes() == diario_viejo
    assert (vieja / "BATERIA_IA_20261007.xlsx").read_bytes() == excel_viejo
    nueva = tmp_path / "20261007_a9587347" / "resultados.jsonl"
    assert len(nueva.read_text(encoding="utf-8").splitlines()) == 2


def test_sin_sello_no_se_retoma_nada_ni_se_dice_mismo_codigo(tmp_path, monkeypatch, capsys):
    """Si git no contesta, el sello sale vacío. «"" == ""» no es «el mismo
    código»: así volvía el defecto del 08-10 con las filas sin código."""
    openpyxl = pytest.importorskip("openpyxl")
    vieja = tmp_path / "20261007"
    vieja.mkdir()
    diario_viejo = _fila_de_antes("B01", 1) + _fila_de_antes("B01", 2)
    (vieja / "resultados.jsonl").write_text(diario_viejo, encoding="utf-8")
    llamadas: list = []
    _motor_que_crea_su_carpeta(tmp_path, monkeypatch, _falso_motor(llamadas))
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: "")
    assert pia.main(_argv()) == 0
    assert len(llamadas) == 2
    assert (vieja / "resultados.jsonl").read_text(encoding="utf-8") == diario_viejo
    aparte = tmp_path / "20261007_sin_codigo"
    salida = capsys.readouterr().out
    assert "no se retoma nada" in salida and str(aparte) in salida
    # Otra vez sin sello: tampoco retoma lo que escribió la corrida sin sello.
    assert pia.main(_argv()) == 0
    assert len(llamadas) == 4
    excel = tmp_path / "20261007_sin_codigo_2" / "BATERIA_IA_20261007_sin_codigo_2.xlsx"
    textos = " ".join(
        c for (c, *_) in openpyxl.load_workbook(excel)["Resumen"].iter_rows(values_only=True) if c
    )
    assert "Código del motor: no se pudo saber" in textos and "mismo código" not in textos


def test_si_el_motor_cambia_de_codigo_en_plena_corrida_se_para_sin_guardar(tmp_path):
    """El autodespliegue hace git reset sobre el mismo repositorio mientras la
    batería corre, y el motor carga módulos a medida que los usa."""
    jsonl = tmp_path / "r.jsonl"
    llamadas: list = []
    avisos: list[str] = []
    sellos = iter([_SELLO_VIEJO, _SELLO_NUEVO])
    filas = asyncio.run(
        pia.correr(
            [CASO_SO],
            _falso_motor(llamadas),
            3,
            jsonl,
            avisar=avisos.append,
            codigo=_SELLO_VIEJO,
            sello_actual=lambda: next(sellos),
        )
    )
    assert len(llamadas) == 2  # el segundo análisis corrió, pero no se guardó
    assert [f["vuelta"] for f in filas] == [1]
    assert len(jsonl.read_text(encoding="utf-8").splitlines()) == 1
    assert any("cambió de código en plena corrida" in a for a in avisos)


def test_el_ojo_no_sale_si_la_corrida_se_corta_antes_de_terminar(tmp_path, monkeypatch, capsys):
    llamadas: list = []
    motor = _falso_motor(llamadas)

    async def _se_corta(caso, factura):
        if llamadas:
            raise KeyboardInterrupt
        return await motor(caso, factura)

    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: _SELLO_NUEVO)
    _motor_que_crea_su_carpeta(tmp_path, monkeypatch, _se_corta)
    assert pia.main(_argv()) == 0
    # Al seguir, se corta otra vez antes de grabar nada: todo lo que hay es de antes.
    assert pia.main(_argv()) == 0
    salida = capsys.readouterr().out
    assert "no se corrió nada nuevo" not in salida and "quedó a medias" in salida


def test_al_cortar_el_excel_solo_trae_los_casos_pedidos(tmp_path, monkeypatch):
    openpyxl = pytest.importorskip("openpyxl")
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: _SELLO_NUEVO)
    _motor_que_crea_su_carpeta(tmp_path, monkeypatch, _falso_motor([]))
    assert pia.main(_argv()) == 0  # B01 completo

    async def _se_corta(caso, factura):
        raise KeyboardInterrupt

    _motor_que_crea_su_carpeta(tmp_path, monkeypatch, _se_corta)
    argv = ["--casos", "B02", "--vueltas", "1", "--pausa", "0", "--corrida", "20261007"]
    assert pia.main(argv) == 0
    libro = openpyxl.load_workbook(tmp_path / "20261007" / "BATERIA_IA_20261007.xlsx")
    casos = {fila[0] for fila in list(libro["Detalle"].iter_rows(values_only=True))[1:]}
    assert "B01" not in casos


def _corrida_cortada(base: Path, carpeta: str, sello: str) -> Path:
    """Una corrida que quedó a medias: un análisis escrito con `sello` y su copia."""
    import json

    (base / carpeta).mkdir()
    fila = json.loads(_fila_de_antes("B01", 1))
    fila["codigo"] = sello
    (base / carpeta / "resultados.jsonl").write_text(
        json.dumps(fila, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    copia = base / carpeta / "copia_de_la_base.db"
    copia.write_bytes(b"x" * 1000)
    return copia


def test_nombra_todas_las_copias_que_ya_no_se_pueden_seguir(tmp_path):
    """Tres códigos el mismo día: la copia de la corrida del medio, que quedó a
    medias, también se nombra (cada una pesa lo que la base). Y desde el 13-11, las
    de cualquier día: las tres del 12-11 nadie las vio."""
    _corrida_cortada(tmp_path, "20261007", "aaaaaaa1 x")
    _corrida_cortada(tmp_path, "20261007_bbbbbbb2", "bbbbbbb2 x")
    _corrida_cortada(tmp_path, "20261006_b5", "ddddddd4 x")
    copias = pia.copias_que_ya_no_se_siguen(tmp_path, "ccccccc3 x", "20261007_ccccccc3")
    assert [c.parent.name for c in copias] == ["20261006_b5", "20261007", "20261007_bbbbbbb2"]
    # La de una corrida que este mismo código todavía puede seguir no se nombra,
    # sea del día que sea.
    assert pia.copias_que_ya_no_se_siguen(tmp_path, "bbbbbbb2 x", "x") == [
        tmp_path / "20261006_b5" / "copia_de_la_base.db",
        tmp_path / "20261007" / "copia_de_la_base.db",
    ]
    assert pia.copias_que_ya_no_se_siguen(tmp_path / "no_existe", "bbbbbbb2 x", "x") == []


def test_al_arrancar_borra_las_copias_que_ya_no_se_pueden_seguir(tmp_path, monkeypatch, capsys):
    """13-11-2026 (disco C: del PC del motor con 4,19 GB libres): se borran solas,
    con su -wal y su -shm. Lo que alcanzaron a correr se queda."""
    vieja = _corrida_cortada(tmp_path, "20261006_b5", "ddddddd4 x")
    vieja.with_name("copia_de_la_base.db-wal").write_bytes(b"w")
    vieja.with_name("copia_de_la_base.db-shm").write_bytes(b"s")
    del_dia = _corrida_cortada(tmp_path, "20261007", "aaaaaaa1 x")
    misma = _corrida_cortada(tmp_path, "20261005", "ccccccc3 x")
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: "ccccccc3 x")
    _motor_que_crea_su_carpeta(tmp_path, monkeypatch, _falso_motor([]))
    assert pia.main(_argv()) == 0
    salida = capsys.readouterr().out
    assert "Se borraron 2 copia(s) de la base" in salida
    assert not vieja.exists() and not del_dia.exists()
    assert not vieja.with_name("copia_de_la_base.db-wal").exists()
    assert not vieja.with_name("copia_de_la_base.db-shm").exists()
    assert (tmp_path / "20261006_b5" / "resultados.jsonl").is_file()
    # La que este código todavía puede seguir, no.
    assert misma.is_file()


def test_con_otra_bateria_corriendo_solo_avisa(tmp_path, monkeypatch, capsys):
    vieja = _corrida_cortada(tmp_path, "20261006_b5", "ddddddd4 x")
    (tmp_path / f"{pia.CANDADO_PREFIJO}4321.txt").write_text("corriendo", encoding="utf-8")
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: "ccccccc3 x")
    _motor_que_crea_su_carpeta(tmp_path, monkeypatch, _falso_motor([]))
    assert pia.main(_argv()) == 0
    salida = capsys.readouterr().out
    assert "Hay 1 copia(s) de la base" in salida
    assert "No se borran porque hay otra batería corriendo" in salida
    assert str(vieja) in salida
    assert vieja.is_file()


def test_sin_saber_el_codigo_solo_avisa(tmp_path, monkeypatch, capsys):
    vieja = _corrida_cortada(tmp_path, "20261006_b5", "ddddddd4 x")
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: "")
    _motor_que_crea_su_carpeta(tmp_path, monkeypatch, _falso_motor([]))
    assert pia.main(_argv()) == 0
    assert "No se borran porque no se sabe el código del motor" in capsys.readouterr().out
    assert vieja.is_file()


def test_el_candado_de_hace_mas_de_15_minutos_no_cuenta(tmp_path):
    import os
    import time

    candado = tmp_path / f"{pia.CANDADO_PREFIJO}99.txt"
    candado.write_text("x", encoding="utf-8")
    assert pia.hay_otra_bateria_corriendo(tmp_path)
    hace_20_minutos = time.time() - 20 * 60
    os.utime(candado, (hace_20_minutos, hace_20_minutos))
    assert not pia.hay_otra_bateria_corriendo(tmp_path)
    assert not pia.hay_otra_bateria_corriendo(tmp_path / "no_existe")


def test_lo_que_windows_no_deja_borrar_se_dice_con_la_ruta(tmp_path, monkeypatch):
    copia = _corrida_cortada(tmp_path, "20261006_b5", "ddddddd4 x")
    real = Path.unlink

    def _en_uso(self, missing_ok=False):
        if self == copia:
            raise PermissionError("en uso")
        return real(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", _en_uso)
    megas, fallas = pia.borrar_las_que_ya_no_se_siguen([copia])
    assert megas == 0
    assert len(fallas) == 1 and str(copia) in fallas[0] and "en uso" in fallas[0]
    assert copia.is_file()


# ── 08-10-2026, tarde: el Excel dice qué pasó con el segundo intento ──────
def _con_llamadas(fila: dict, llamadas: list[dict], avisos: list[str] | None = None) -> dict:
    return {**fila, "llamadas_ia": llamadas, "avisos_del_reintento": avisos or []}


_PRIMERA = {"reintento": False, "segundos": 14.0, "modelo": "groq/x", "error": ""}
_SEGUNDA = {"reintento": True, "segundos": 11.0, "modelo": "groq/x", "error": ""}
_FALLIDA = {"reintento": True, "segundos": 0.4, "modelo": "", "error": "RuntimeError: 429"}


def test_segundo_intento_en_palabras():
    assert pia.segundo_intento([_PRIMERA]) == "no se pidió"
    assert pia.segundo_intento([_PRIMERA, _SEGUNDA]).endswith("el motor se quedó con la segunda")
    no_mejoro = "[VALIDACION-IA] Retry no mejoró — usando primera respuesta (primera: ['a']; segunda: ['b'])"
    dice = pia.segundo_intento([_PRIMERA, _SEGUNDA], [no_mejoro])
    assert "se quedó con la primera" in dice and "segunda: ['b']" in dice
    assert "se pidió y falló en 0 s: RuntimeError: 429" in pia.segundo_intento([_PRIMERA, _FALLIDA])
    apagada = "[VALIDACION-IA] Validación post-gen no aplicada: NameError: x"
    assert "la validación se apagó" in pia.segundo_intento([_PRIMERA], [apagada])


def test_el_resumen_cuenta_los_segundos_intentos():
    base = {"caso": "X01", "vuelta": 1}
    filas = [
        _con_llamadas(base, [_PRIMERA, _SEGUNDA]),
        _con_llamadas(base, [_PRIMERA, _FALLIDA]),
        _con_llamadas(base, [_PRIMERA]),
    ]
    renglon = pia.resumen_de_los_reintentos(filas)
    assert renglon.startswith("Segundos intentos: se pidieron en 2 de 3 análisis")
    assert "contestaron 1, fallaron 1" in renglon and "RuntimeError (1)" in renglon
    # Filas de antes de este cambio: no hay nada que contar.
    assert pia.resumen_de_los_reintentos([base]) == ""


def test_el_detalle_trae_las_llamadas_al_final(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    filas = asyncio.run(
        pia.correr([CASO_SO], _falso_motor([]), 2, tmp_path / "r.jsonl", avisar=lambda _: None)
    )
    filas[0] = _con_llamadas(filas[0], [_PRIMERA, _SEGUNDA])
    filas[1] = {k: v for k, v in filas[1].items() if k != "llamadas_ia"}  # fila vieja
    libro = openpyxl.load_workbook(pia.escribir_excel([CASO_SO], filas, tmp_path / "B.xlsx", []))
    encabezado, uno, dos = list(libro["Detalle"].iter_rows(values_only=True))[:3]
    assert encabezado[:8] == (
        "Caso",
        "Vuelta",
        "Factura (inventada)",
        "GL en la copia",
        "Modelo",
        "Segundos",
        "NO LISTO",
        "Error",
    )
    # 09-10-2026: detrás va la recomendación de plata (accion_ia).
    assert encabezado[-3:] == ("Llamadas a la IA", "Segundo intento", "Recomendación (accion_ia)")
    assert uno[-3] == 2 and uno[-2].endswith("el motor se quedó con la segunda")
    assert dos[-2] == "sin registro"


def test_el_encabezado_trae_las_banderas_del_motor(tmp_path, monkeypatch):
    openpyxl = pytest.importorskip("openpyxl")
    monkeypatch.setenv("QUALITY_GATE_ENABLED", "1")
    monkeypatch.delenv("TOOL_USE_HABILITADO", raising=False)
    carpeta = _main_con_motor_falso(tmp_path, monkeypatch, _falso_motor([]))
    libro = openpyxl.load_workbook(carpeta / "BATERIA_IA_20261007.xlsx")
    textos = [c for (c, *_) in libro["Resumen"].iter_rows(values_only=True) if c]
    (banderas,) = [t for t in textos if t.startswith("Banderas del motor: ")]
    assert "QUALITY_GATE_ENABLED=1" in banderas
    assert "TOOL_USE_HABILITADO=(sin poner)" in banderas


def test_el_segundo_intento_dice_lo_que_hizo_la_autocritica():
    """La autocrítica corre después del segundo intento y puede reescribir el
    escrito (08-10-2026: le pedía a la IA una cita entre comillas)."""
    autocritica = {
        "reintento": False,
        "autocritica": True,
        "segundos": 5.0,
        "modelo": "g",
        "error": "",
    }
    dice = pia.segundo_intento([_PRIMERA, _SEGUNDA, autocritica])
    assert dice.endswith("el motor se quedó con la segunda; después la autocrítica lo reescribió")
    descartada = "[AUTO-CRITICA] el refinamiento metió hallazgos graves de citas (0 → 1)"
    assert pia.segundo_intento([_PRIMERA, autocritica], [descartada]) == (
        "no se pidió; la autocrítica lo reescribió con citas graves y se descartó"
    )


def test_el_aviso_completo_del_reintento_llega_al_excel():
    """El aviso real mide más de 400 caracteres: se cortaba la lista de la segunda."""
    segunda = ", ".join(["'revision_de_citas_cita_literal_falsa'"] * 12)
    aviso = (
        "[VALIDACION-IA] Retry no mejoró — usando primera respuesta "
        f"(primera: ['a']; segunda: [{segunda}, 'ultimo_defecto'])"
    )
    assert len(aviso) > 400
    assert "ultimo_defecto" in pia.segundo_intento([_PRIMERA, _SEGUNDA], [aviso])


def test_la_autocritica_sin_escrito_utilizable_se_dice():
    autocritica = {
        "reintento": False,
        "autocritica": True,
        "segundos": 2.0,
        "modelo": "g",
        "error": "",
    }
    aviso = "[AUTO-CRITICA] respuesta sin <argumento> utilizable (2 caracteres): se queda el escrito anterior"
    assert pia.segundo_intento([_PRIMERA, autocritica], [aviso]) == (
        "no se pidió; la autocrítica contestó sin un escrito utilizable y se descartó"
    )


def test_la_bateria_dice_por_que_se_descarto_la_reescritura_de_la_autocritica():
    """09-10-2026 (batería 71cab92a, N10-1): la guarda descarta la reescritura
    por varias razones, y la batería las decía todas «con citas graves»."""
    autocritica = {
        "reintento": False,
        "autocritica": True,
        "segundos": 3.0,
        "modelo": "g",
        "error": "",
    }
    sufijo = ": se queda el escrito anterior"
    avisos = [
        "[AUTO-CRITICA] el refinamiento metió el plan de las EPS a un régimen propio "
        "(SUBSISTEMA DE SALUD POLICÍA NACIONAL)" + sufijo,
        "[AUTO-CRITICA] el refinamiento quitó normas que el escrito citaba "
        "(DECRETO 1795/2000)" + sufijo,
        "[AUTO-CRITICA] el refinamiento quitó el CUPS 883101" + sufijo,
    ]
    dice = pia.segundo_intento([_PRIMERA, autocritica], avisos)
    assert "citas graves" not in dice
    assert dice == (
        "no se pidió; la autocrítica metió el plan de las EPS a un régimen propio "
        "(SUBSISTEMA DE SALUD POLICÍA NACIONAL) y quitó normas que el escrito citaba "
        "(DECRETO 1795/2000) y quitó el CUPS 883101 y se descartó"
    )
    cifra = "[AUTO-CRITICA] el refinamiento quitó la cifra del valor objetado ($ 640.000)" + sufijo
    assert pia.segundo_intento([_PRIMERA, autocritica], [cifra]) == (
        "no se pidió; la autocrítica quitó la cifra del valor objetado ($ 640.000) y se descartó"
    )
    # El aviso de las citas graves se sigue diciendo como antes.
    graves = "[AUTO-CRITICA] el refinamiento metió hallazgos graves de citas (0 → 1)" + sufijo
    assert pia.segundo_intento([_PRIMERA, autocritica], [graves]) == (
        "no se pidió; la autocrítica lo reescribió con citas graves y se descartó"
    )


def test_un_reintento_que_revento_no_se_resta_dos_veces():
    """Revisión del 08-10: el segundo intento se aceptó y el tercero reventó (un
    429). «Retry IA por validación falló» sale cuando la llamada misma falla, y
    esa ya no cuenta como contestada: la batería decía «mejoró en 0»."""
    llamadas = [
        {"reintento": False, "segundos": 9.0, "modelo": "groq/x"},
        {"reintento": True, "segundos": 6.0, "modelo": "groq/x"},
        {"reintento": True, "segundos": 1.0, "error": "429 Too Many Requests"},
    ]
    dice = pia.segundo_intento(llamadas, ["Retry IA por validación falló: 429"])
    assert "se pidió 2 veces: mejoró en 1, no mejoró en 0, falló en 1" in dice


def _repo_con_un_commit(tmp_path):
    import subprocess

    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*a):
        return subprocess.run(
            ["git", "-C", str(repo), *a], check=True, capture_output=True, text=True
        ).stdout

    git("init", "-q")
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    git("add", "a.py")
    git("-c", "user.name=prueba", "-c", "user.email=prueba@ejemplo.invalid", "commit", "-qm", "a")
    return repo, git("rev-parse", "HEAD").strip()


def _medir():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "medir_bateria_sin_ia_sello2", RAIZ / "tools" / "medir_bateria_sin_ia.py"
    )
    medir = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(medir)
    return medir


def test_si_git_no_responde_el_commit_sale_de_la_carpeta_git(tmp_path, monkeypatch):
    """09-10-2026: la batería del PC salió con «Código del motor: no se pudo
    saber» sin decir por qué. Si git contesta con un error (aquí, el de un
    repositorio a nombre de otra cuenta), el commit se lee de .git y se dice."""
    import subprocess

    repo, commit = _repo_con_un_commit(tmp_path)
    medir = _medir()
    error = "fatal: detected dubious ownership in repository at 'C:/motor-glosas/repo'"

    def git_que_falla(*a, **k):
        return subprocess.CompletedProcess(a, 128, stdout="", stderr=error + "\nmás detalle")

    monkeypatch.setattr(subprocess, "run", git_que_falla)
    sello = pia.sello_del_codigo(repo)
    assert sello.startswith(commit[:8]) and "dubious ownership" in sello
    assert medir._commit(repo) == sello
    assert pia.etiqueta_del_codigo(sello) == commit[:8]


def test_sin_git_instalado_tambien_se_lee_la_carpeta(tmp_path, monkeypatch):
    import subprocess

    repo, commit = _repo_con_un_commit(tmp_path)
    medir = _medir()

    def sin_git(*a, **k):
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", sin_git)
    assert pia.sello_del_codigo(repo).startswith(commit[:8])
    assert medir._commit(repo) == pia.sello_del_codigo(repo)


def test_sin_git_ni_carpeta_git_no_inventa_un_sello(tmp_path, monkeypatch):
    import subprocess

    def sin_git(*a, **k):
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", sin_git)
    assert pia.sello_del_codigo(tmp_path) == ""
