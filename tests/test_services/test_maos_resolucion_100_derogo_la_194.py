"""El motor estaba cotizando con un anexo derogado hace seis meses.

CÓMO SE ENCONTRÓ (17-09-2026). El Dispensario Médico glosó el 25 % de cinco
dispositivos de la factura HUS0000548636 y HUS0000548638 diciendo «NO
SOPORTADO CON FACTURA DE COMPRA». Al buscar el precio para contestarle, el
módulo de material de osteosíntesis respondía con el Anexo 09 de la
**Resolución 194 del 15 de mayo de 2025** — que el ARTÍCULO SEGUNDO de la
**Resolución 100 del 6 de marzo de 2026** derogó expresamente.

LO QUE COSTABA. De 1.115 códigos presentes en los dos anexos, 1.106 subieron
de precio y 9 bajaron:

  · Los que subieron hacían que el dictamen pidiera de menos. Hasta
    $1.160.400 en un solo ítem (FMO001051, BISAGRA ESTÁNDAR).
  · Los que bajaron son el problema serio. La PLACA LCP ANGOSTA CONVENCIONAL
    DE 4.5 MM estaba en $2.601.900 y el acto en firme dice $189.200. Un
    dictamen que citara ese número le entregaba a la entidad, firmado por el
    hospital, un cobro de $2.412.700 por encima de su propia tarifa.

POR QUÉ SE GUARDAN LAS DOS. Una factura se defiende con la tarifa que regía
el día del servicio. Una atención de enero de 2026 se sostiene con la 194;
una de agosto, con la 100. Por eso `buscar()` recibe la fecha, y por eso
borrar el anexo viejo habría sido un error.
"""

from __future__ import annotations

from datetime import date

from app.services import maos

# Los cinco renglones reales de la glosa del Dispensario del 09-09-2026, con
# el valor que el hospital facturó (el objetado es el 25 % de esto).
GLOSA_DMBUG_090926: tuple[tuple[str, int, int], ...] = (
    ("FMO01718", 5_339_200, 1_334_800),  # PUNTA DE RADIOFRECUENCIA
    ("FMO01720", 3_183_700, 795_925),  # CUCHILLA DE SHAVER
    ("FMO00487", 349_000, 87_250),  # TORNILLO CORTICAL AUTORROSCANTE 2.7 MM
    ("FMO01702", 36_300, 9_075),  # CLAVO DE KIRSCHNER DOBLE PUNTA 1,0 MM
)

FECHA_FACTURA = "11/08/2026"


def test_hoy_manda_la_100_no_la_194_que_esta_derogada():
    res = maos.resolucion_vigente()
    assert "100 de 2026" in res["numero"], (
        "El acto en firme es la Resolución 100 de 2026. Si el motor contesta "
        f"con {res['numero']}, está citando un anexo derogado."
    )
    assert res["derogada"] is False
    assert maos.RES_194_2025["derogada"] is True


def test_una_atencion_anterior_se_defiende_con_el_anexo_que_regia_ese_dia():
    # La 100 quedó en firme el 7 de marzo de 2026. Antes de eso mandaba la 194.
    assert "194 de 2025" in maos.resolucion_vigente("2026-01-15")["numero"]
    assert "194 de 2025" in maos.resolucion_vigente(date(2026, 3, 6))["numero"]
    assert "100 de 2026" in maos.resolucion_vigente(date(2026, 3, 7))["numero"]
    assert "100 de 2026" in maos.resolucion_vigente(FECHA_FACTURA)["numero"]


def test_el_precio_del_anexo_es_exactamente_el_que_se_facturo():
    """La defensa más fuerte: lo que llaman sobrecosto es el acto, al peso."""
    for codigo, facturado, objetado in GLOSA_DMBUG_090926:
        ficha = maos.buscar(codigo, FECHA_FACTURA)
        assert ficha is not None, f"{codigo} no está en el Anexo 09 vigente"
        assert ficha["precio"] == facturado, (
            f"{codigo}: el anexo dice ${ficha['precio']:,} y la factura cobró ${facturado:,}"
        )
        assert round(facturado * 0.25) == objetado, (
            f"{codigo}: el 25 % de ${facturado:,} no da ${objetado:,}"
        )


def test_no_se_cotiza_por_encima_de_la_tarifa_propia():
    """Los nueve códigos que BAJARON: el peor error posible en un dictamen.

    Pedir de menos cuesta plata. Pedir de más, con la tarifa del hospital
    delante, es confesar el sobrecosto que la entidad alega.
    """
    bajaron = [
        c
        for c in maos._catalogo_de(maos.RES_100_2026["archivo"])
        if (cmp := maos.comparar_actos(c)) and cmp["estado"] == "bajó"
    ]
    assert bajaron, "Si ya no baja ninguno, revisá que los dos anexos sigan cargados"
    for codigo in bajaron:
        cmp = maos.comparar_actos(codigo)
        vigente = maos.buscar(codigo, FECHA_FACTURA)
        assert vigente["precio"] == cmp["precio_res100"], (
            f"{codigo}: para una factura de 2026 el motor debe contestar "
            f"${cmp['precio_res100']:,} (Res. 100), no ${cmp['precio_res194']:,} "
            "(Res. 194, derogada)"
        )
        assert vigente["precio"] < cmp["precio_res194"]


def test_la_placa_de_45_es_el_caso_que_lo_enseño():
    cmp = maos.comparar_actos("FMO00552")
    assert cmp["precio_res194"] == 2_601_900
    assert cmp["precio_res100"] == 189_200
    assert cmp["diferencia"] == -2_412_700
    assert cmp["estado"] == "bajó"


def test_el_valor_del_renglon_identifica_el_insumo_cuando_viene_con_el_cups():
    """Renglón 814712 de la factura HUS0000548636, $5.369.500.

    Llegó rotulado con el CUPS del procedimiento («SUTURA DE MENISCO MEDIAL O
    LATERAL, POR ARTROSCOPIA») y glosado como dispositivo médico. Ese valor
    es, una sola vez en todo el anexo, el de las SUTURAS MENISCALES.
    """
    encontrados = maos.precio_por_valor(5_369_500, FECHA_FACTURA)
    assert len(encontrados) == 1, (
        "Si empata más de uno, el motor NO puede elegir: tiene que devolverlos "
        "todos para que el auditor desempate con la descripción quirúrgica."
    )
    assert encontrados[0]["codigo"] == "FMO01684"
    assert encontrados[0]["descripcion"] == "SUTURAS MENISCALES"


def test_por_valor_no_adivina_cuando_no_hay_nada():
    assert maos.precio_por_valor(7) == []
    assert maos.precio_por_valor(0) == []
    assert maos.precio_por_valor("no es plata") == []
    assert maos.precio_por_valor(None) == []


def test_la_defensa_cita_el_acto_vigente_y_la_fecha_del_correo():
    texto = maos.defensa_para("FMO01702", FECHA_FACTURA)
    assert "RESOLUCIÓN No. 100 DEL 6 DE MARZO DE 2026".upper() in texto
    assert "194" not in texto, "No se cita un acto derogado en un escrito que se radica"
    assert "$36.300" in texto
    assert "10 DE MARZO DE 2026" in texto, (
        "La glosa dice «sin lista de precios». La respuesta es la fecha en que se les envió."
    )
    assert "LEVANTAMIENTO TOTAL" in texto


def test_la_defensa_de_una_atencion_vieja_cita_la_resolucion_vieja():
    texto = maos.defensa_para("FMO01702", "2026-01-15")
    assert "RESOLUCIÓN No. 194 DEL 15 DE MAYO DE 2025".upper() in texto
    assert "$35.600" in texto


def test_el_parrafo_no_deja_comas_convertidas_en_puntos():
    texto = maos.defensa_para("FMO01702", FECHA_FACTURA)
    assert "CLAVO DE KIRSCHNER DOBLE PUNTA 1,0 MM" in texto


def test_entre_el_6_y_el_10_de_marzo_el_motor_avisa_en_vez_de_afirmar():
    """La 100 rige «desde el día siguiente a su publicación» y la publicación
    no consta. Lo que consta es el correo del 10 de marzo."""
    assert maos.zona_gris(date(2026, 3, 8)), "Tiene que advertir"
    assert "publicación" in maos.zona_gris(date(2026, 3, 8))
    assert maos.zona_gris(date(2026, 3, 10)) == ""
    assert maos.zona_gris(FECHA_FACTURA) == ""
    assert maos.zona_gris(None) == ""
    assert maos.buscar("FMO01702", date(2026, 3, 8)).get("advertencia")
    assert "advertencia" not in maos.buscar("FMO01702", FECHA_FACTURA)


def test_la_fecha_se_entiende_como_la_escribe_el_dgh():
    assert maos._a_fecha("11/08/2026") == date(2026, 8, 11)
    assert maos._a_fecha("11/08/2026 13:26") == date(2026, 8, 11)
    assert maos._a_fecha("2026-08-11") == date(2026, 8, 11)
    assert maos._a_fecha("2026-08-11T13:26:00") == date(2026, 8, 11)
    assert maos._a_fecha(date(2026, 8, 11)) == date(2026, 8, 11)
    # Lo que no se entiende NO se asume.
    assert maos._a_fecha("") is None
    assert maos._a_fecha("ayer") is None
    assert maos._a_fecha(None) is None
    assert maos._a_fecha(True) is None
    assert maos._a_fecha("31/02/2026") is None


def test_el_anexo_vigente_esta_completo_y_sin_precios_raros():
    cat = maos._catalogo_de(maos.RES_100_2026["archivo"])
    assert len(cat) == 1175, f"El Anexo 09 de la Res. 100 trae 1.175 códigos, no {len(cat)}"
    for cod, f in cat.items():
        assert cod.startswith("FMO"), cod
        assert isinstance(f["precio"], int) and f["precio"] > 0, (cod, f["precio"])
        assert f["descripcion"].strip(), cod
        assert f["grupo"].strip(), cod


def test_la_formula_del_paragrafo_esta_disponible_para_lo_no_listado():
    """Lo que NO está en el anexo tampoco queda sin tarifa: el acto dice cómo."""
    assert "1 – 0.20" in maos.FORMULA_NO_LISTADO["texto"]
    assert "parágrafo" in maos.FORMULA_NO_LISTADO["norma"]
    assert maos.FORMULA_NO_LISTADO in maos.resumen().values()


def test_el_resumen_muestra_el_acto_en_firme_y_deja_ver_el_derogado():
    r = maos.resumen()
    assert r["total_codigos"] == 1175
    assert "100 de 2026" in r["resolucion"]["numero"]
    assert len(r["resoluciones"]) == 2
    assert r["notificacion"]["fecha"] == "2026-03-10"
    assert any("Artroscopia" in g["nombre"] or "ARTROSCOPIA" in g["nombre"] for g in r["grupos"])


def test_un_codigo_que_no_existe_no_inventa_precio():
    assert maos.buscar("FMO99999", FECHA_FACTURA) is None
    assert maos.defensa_para("FMO99999", FECHA_FACTURA) is None
    assert maos.comparar_actos("FMO99999") is None
