"""El aviso «LA GLOSA SUPERA EL VALOR FACTURADO» no cruza los códigos de una glosa
(30-11-2026).

Caso real. La glosa de SALUD MIA de la factura HUS0000577180 (glosa #9451 del motor)
trae nueve conceptos en el mismo texto: FA0101 por $ 438.400, SO5801 por $ 353.463,
FA0802 por $ 202.775, cinco SO0801 de $ 4.700 y CL0701 por $ 25.880. La factura es de
$ 12.159.875, según el portal de la entidad. El aviso dijo: «La entidad objeta $438.400
sobre una factura de $202.775: son $235.625 por encima de lo cobrado». Era falso.

La causa: «FACTURADO POR» es una de las etiquetas del valor facturado
(`_ETIQUETAS_FACTURADO`). En esa glosa cae en la observación de la patología, «el
estudio básico de útero facturado por $202.775». Con varios códigos, esa cifra es la
de un renglón, y el motor la comparaba con lo objetado en otro (la estancia).

Ahora, con varios códigos, cada renglón se compara con sus propias cifras
(`multi_codigo.renglones_de_la_glosa`):
- en la glosa importada del DGH, cada «CONCEPTO n» es un renglón;
- en las demás, cada código va desde su aparición hasta la del siguiente;
- el encabezado (lo de antes del primer código) es de la factura entera y se compara
  con sus propias cifras.
Las dos cifras se leen del mismo renglón, nunca de dos. Un renglón sin las dos no se
compara: no se adivina. Con un solo código, como siempre (el caso SUMIMEDICAL SO0202
de OT-002 sigue avisando).

Lo que ya no sale: el valor de la factura del encabezado contra lo objetado en un
renglón. Con la glosa entera salía de casualidad; si aparece un caso real, se agrega.

Lo mismo con el dato que recibe la IA cuando un servicio se facturó en $ 0 (P-183):
con varios códigos, solo cuenta el renglón del código que se contesta.

Las glosas son inventadas, con la forma de la de SALUD MIA, sin pacientes.
"""

from __future__ import annotations


from app.services.glosa_service import (
    GlosaService,
    _facturado_y_objetado,
    codigos_de_glosa,
    dato_del_servicio_facturado_en_cero,
    renglon_que_supera_lo_facturado,
)
from app.services.multi_codigo import renglones_de_la_glosa
from tests.test_services.test_bateria_9c39ebc3_cobrodoble import _motor
from tests.el_analisis import fuente_del_analisis

AVISO = "LA GLOSA SUPERA EL VALOR FACTURADO"
DATO_EN_CERO = "LA GLOSA OBJETA PLATA DE UN SERVICIO QUE ELLA MISMA TRAE FACTURADO EN $ 0"

# Con la forma de la de SALUD MIA: la cifra «facturado por» es la de la patología.
SALUD_MIA = (
    "FA0101 INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE $ 438.400 "
    "EL CARGO POR ESTANCIA U OBSERVACION DE URGENCIAS PRESENTA DIFERENCIA CON LAS CANTIDADES "
    "FACTURADAS. SE IDENTIFICAN TRES DIAS FACTURADOS COMO INTERNACION DE ADULTOS DE ALTA "
    "COMPLEJIDAD Y EL EXPEDIENTE REGISTRA A LA PACIENTE EN URGENCIAS GINECOOBSTETRICAS.\n"
    "FA0802 ESTUDIO DE COLORACION BASICA EN ESPECIMEN DE RECONOCIMIENTO $ 202.775 "
    "SE FACTURAN SEPARADAMENTE APOYOS DIAGNOSTICOS INCLUIDOS UNO EN EL OTRO. SE GLOSA EL "
    "ESTUDIO BASICO DE UTERO FACTURADO POR $202.775 QUE ESTA COMPRENDIDO EN EL ESTUDIO DE "
    "UTERO CON EVALUACION DE MARGENES.\n"
    "SO5801 ABLACION U OCLUSION DE TROMPA DE FALOPIO BILATERAL POR LAPAROTOMIA $ 353.463 "
    "EXISTE AUSENCIA O INCONSISTENCIA EN LOS SOPORTES QUE EVIDENCIAN EL PROCEDIMIENTO."
)
# El exceso de verdad, dentro del mismo código: tiene que seguir avisando.
EXCESO_EN_EL_PRIMERO = (
    "SO0202 FALTA DE SOPORTE DEL PROCEDIMIENTO. VALOR FACTURADO: $ 1.500.000. "
    "VALOR GLOSADO: $ 1.850.000.\n"
    "TA0201 DIFERENCIA EN EL VALOR PACTADO DE LA CONSULTA. VALOR GLOSADO: $ 100.000."
)
# El facturado de un código y lo objetado de otro: hoy salía «$100.000 sobre $50.000».
EXCESO_SOLO_EN_EL_OTRO = (
    "TA0201 DIFERENCIA EN EL VALOR PACTADO DE LA CONSULTA. VALOR GLOSADO: $ 100.000.\n"
    "SO0202 FALTA DE SOPORTE DEL PROCEDIMIENTO. VALOR FACTURADO: $ 50.000. "
    "VALOR GLOSADO: $ 90.000."
)
# El servicio en $ 0 es del segundo código, no del que se contesta (el FA0803, que
# pasa por la IA como las de la tanda 2, M101 y M116).
EN_CERO_EN_EL_OTRO = (
    "FA0803 EL ESTUDIO ESTA INCLUIDO EN EL PAQUETE DE LA MISMA CUENTA. "
    "VALOR GLOSADO: $ 100.000.\n"
    "SO0202 FALTA EL RESULTADO DEL EXAMEN. VALOR FACTURADO: $ 0. VALOR OBJETADO: $ 47.800."
)
SUMIMEDICAL = "SO0202 FALTA DE SOPORTE. VALOR FACTURADO $1.500.000. VALOR GLOSADO $1.850.000."
# El encabezado con las cifras de la factura entera, como el de SAGIS.
ENCABEZADO = (
    "FACTURA HUS0000577180. VALOR DE LA FACTURA: $ 12.159.875. VALOR DE LA GLOSA: $ 1.044.018."
)
# La entidad objeta más que la factura entera: eso lo dice el encabezado solo.
EXCESO_EN_EL_ENCABEZADO = (
    "FACTURA HUS0000900003. VALOR FACTURADO: $ 500.000. VALOR GLOSADO: $ 600.000.\n"
    "TA0201 DIFERENCIA EN EL VALOR PACTADO DE LA CONSULTA $ 300.000.\n"
    "SO0202 FALTA DE SOPORTE DEL PROCEDIMIENTO $ 300.000."
)
# La glosa importada del DGH (`componer_texto_desde_conceptos`): la observación
# repite el código, y el facturado y lo objetado del SO0202 quedan a los dos lados.
LOTE = (
    "[CONCEPTOS GLOSADOS — DETALLE DGH] Factura HUS0000900002 — 2 concepto(s) "
    "objetado(s) por la EPS:\n\n"
    "CONCEPTO 1: SO0202 — FALTA DE SOPORTE\n"
    "Valor objetado: $ 90.000\n"
    "Observación EPS: SO0202 FALTA EL SOPORTE DEL PROCEDIMIENTO. VALOR FACTURADO: $ 50.000\n\n"
    "CONCEPTO 2: TA0201 — TARIFA\n"
    "Valor objetado: $ 100.000\n"
    "Observación EPS: TA0201 DIFERENCIA EN EL VALOR PACTADO DE LA CONSULTA."
)


# ── La causa, con el motor real ─────────────────────────────────────────────


def test_en_la_glosa_entera_el_facturado_es_el_de_la_patologia():
    """Así salía el aviso falso: la cifra es de un renglón, no de la factura."""
    assert codigos_de_glosa(SALUD_MIA) == ["FA0101", "FA0802", "SO5801"]
    assert _facturado_y_objetado(SALUD_MIA)[0] == 202775.0
    assert GlosaService._extraer_valor(SALUD_MIA) == "$ 438.400"


def test_cada_codigo_con_su_renglon():
    renglones = renglones_de_la_glosa(SALUD_MIA, ["FA0101", "FA0802", "SO5801"])
    assert [c for c, _p in renglones] == ["FA0101", "FA0802", "SO5801"]
    assert "FACTURADO POR $202.775" in renglones[1][1]
    assert "FACTURADO POR" not in renglones[0][1] + renglones[2][1]


def test_el_encabezado_va_aparte_y_sin_codigo():
    texto = ENCABEZADO + "\n" + SALUD_MIA
    renglones = renglones_de_la_glosa(texto, codigos_de_glosa(texto))
    assert renglones[0] == ("", ENCABEZADO)
    assert [c for c, _p in renglones[1:]] == ["FA0101", "FA0802", "SO5801"]


def test_en_la_glosa_importada_cada_concepto_es_un_renglon():
    """Por apariciones, el SO0202 quedaría partido en dos: la observación lo repite."""
    renglones = renglones_de_la_glosa(LOTE, ["SO0202", "TA0201"])
    assert [c for c, _p in renglones] == ["", "SO0202", "TA0201"]
    so = renglones[1][1].upper()
    assert "VALOR OBJETADO: $ 90.000" in so and "VALOR FACTURADO: $ 50.000" in so


# ── La regla de cada renglón ────────────────────────────────────────────────


class TestCadaRenglonConSusCifras:
    def test_la_de_salud_mia_no_avisa(self):
        assert renglon_que_supera_lo_facturado(SALUD_MIA, codigos_de_glosa(SALUD_MIA)) is None

    def test_el_exceso_dentro_del_mismo_codigo_si_avisa(self):
        r = renglon_que_supera_lo_facturado(EXCESO_EN_EL_PRIMERO, ["SO0202", "TA0201"])
        assert r == {"codigo": "SO0202", "facturado": 1500000.0, "objetado": 1850000.0}

    def test_no_compara_el_facturado_de_uno_con_lo_objetado_de_otro(self):
        r = renglon_que_supera_lo_facturado(EXCESO_SOLO_EN_EL_OTRO, ["TA0201", "SO0202"])
        assert r == {"codigo": "SO0202", "facturado": 50000.0, "objetado": 90000.0}

    def test_el_servicio_en_cero_de_un_renglon(self):
        r = renglon_que_supera_lo_facturado(EN_CERO_EN_EL_OTRO, ["FA0803", "SO0202"])
        assert r == {"codigo": "SO0202", "facturado": 0.0, "objetado": 47800.0}

    def test_el_encabezado_con_las_cifras_de_la_factura(self):
        texto = ENCABEZADO + "\n" + SALUD_MIA
        assert renglon_que_supera_lo_facturado(texto, codigos_de_glosa(texto)) is None
        r = renglon_que_supera_lo_facturado(EXCESO_EN_EL_ENCABEZADO, ["TA0201", "SO0202"])
        assert r == {"codigo": "", "facturado": 500000.0, "objetado": 600000.0}

    def test_en_la_glosa_importada(self):
        r = renglon_que_supera_lo_facturado(LOTE, ["SO0202", "TA0201"])
        assert r == {"codigo": "SO0202", "facturado": 50000.0, "objetado": 90000.0}

    def test_aguanta_lo_vacio(self):
        for texto, codigos in (("", []), (None, None), ("SIN CODIGOS", ["TA0201"])):
            assert renglon_que_supera_lo_facturado(texto, codigos) is None


class TestElDatoDeLaIa:
    def test_con_la_glosa_entera_le_llegaba_el_cero_de_otro_codigo(self):
        """La causa: sin los códigos, el cero del SO0202 cuenta para el FA0803."""
        assert DATO_EN_CERO in dato_del_servicio_facturado_en_cero(EN_CERO_EN_EL_OTRO, "$ 100.000")

    def test_con_varios_codigos_solo_cuenta_el_que_se_contesta(self):
        cods = ["FA0803", "SO0202"]
        assert (
            dato_del_servicio_facturado_en_cero(EN_CERO_EN_EL_OTRO, "$ 100.000", cods, "FA0803")
            == ""
        )
        dato = dato_del_servicio_facturado_en_cero(EN_CERO_EN_EL_OTRO, "", cods, "SO0202")
        assert DATO_EN_CERO in dato and "$ 47.800" in dato

    def test_con_un_solo_codigo_como_siempre(self):
        texto = "SO0202 FALTA EL RESULTADO. VALOR FACTURADO: $ 0. VALOR OBJETADO: $ 47.800."
        assert DATO_EN_CERO in dato_del_servicio_facturado_en_cero(texto, "$ 47.800")
        assert DATO_EN_CERO in dato_del_servicio_facturado_en_cero(
            texto, "$ 47.800", ["SO0202"], "SO0202"
        )

    def test_si_el_texto_ya_es_el_pedazo_del_codigo_como_siempre(self):
        """Con reparto seguro, la IA lee solo el pedazo del código (`texto_ia`)."""
        pedazo = "SO0202 FALTA EL RESULTADO DEL EXAMEN. VALOR FACTURADO: $ 0."
        dato = dato_del_servicio_facturado_en_cero(
            pedazo, "$ 47.800", ["FA0803", "SO0202"], "SO0202"
        )
        assert DATO_EN_CERO in dato and "$ 47.800" in dato


# ── El motor entero (la IA, falsa) ──────────────────────────────────────────

ESCRITO = (
    "ESE HUS NO ACEPTA LA GLOSA. EL SERVICIO SE PRESTO Y CONSTA EN LOS SOPORTES RADICADOS. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _recuadro(dictamen: str) -> str:
    """El recuadro del aviso, hasta su cierre."""
    i = dictamen.index(AVISO)
    return dictamen[i : dictamen.index("</div>", i)]


class TestElDictamen:
    def test_la_de_salud_mia_ya_no_trae_el_aviso_falso(self, monkeypatch):
        r, _ = _motor(monkeypatch, SALUD_MIA, [ESCRITO], eps="FUNDACION SALUD MIA EPS")
        assert AVISO not in r.dictamen

    def test_el_exceso_dentro_del_mismo_codigo_sigue_avisando(self, monkeypatch):
        r, _ = _motor(monkeypatch, EXCESO_EN_EL_PRIMERO, [ESCRITO])
        recuadro = _recuadro(r.dictamen)
        assert "$1.850.000" in recuadro and "$1.500.000" in recuadro and "SO0202" in recuadro

    def test_avisa_con_las_cifras_del_mismo_renglon(self, monkeypatch):
        r, _ = _motor(monkeypatch, EXCESO_SOLO_EN_EL_OTRO, [ESCRITO])
        recuadro = _recuadro(r.dictamen)
        assert "$90.000" in recuadro and "$50.000" in recuadro and "SO0202" in recuadro
        assert "$100.000" not in recuadro

    def test_el_exceso_sobre_la_factura_entera_habla_de_la_factura(self, monkeypatch):
        r, _ = _motor(monkeypatch, EXCESO_EN_EL_ENCABEZADO, [ESCRITO])
        recuadro = _recuadro(r.dictamen)
        assert "La entidad objeta <b>$600.000</b> sobre una factura de <b>$500.000</b>" in recuadro
        assert "causal" not in recuadro

    def test_la_glosa_importada_avisa_con_su_concepto(self, monkeypatch):
        r, _ = _motor(monkeypatch, LOTE, [ESCRITO])
        recuadro = _recuadro(r.dictamen)
        assert "SO0202" in recuadro and "$90.000" in recuadro and "$50.000" in recuadro

    def test_un_solo_codigo_como_siempre(self, monkeypatch):
        r, _ = _motor(monkeypatch, SUMIMEDICAL, [ESCRITO])
        recuadro = _recuadro(r.dictamen)
        assert "$1.850.000" in recuadro and "$1.500.000" in recuadro

    def test_a_la_ia_no_le_llega_el_cero_de_otro_codigo(self, monkeypatch):
        r, recibido = _motor(monkeypatch, EN_CERO_EN_EL_OTRO, [ESCRITO], eps="EMSSANAR")
        assert recibido, "el FA0803 tiene que pasar por la IA"
        system, user = recibido[0]
        assert DATO_EN_CERO not in system + user
        # Al auditor sí le sale, con las cifras del SO0202.
        recuadro = _recuadro(r.dictamen)
        assert "SO0202" in recuadro and "$47.800" in recuadro and "$0" in recuadro


def test_el_dictamen_usa_la_regla_de_cada_renglon():
    src = fuente_del_analisis()
    assert "renglon_que_supera_lo_facturado(texto_base" in src
    assert "dato_del_servicio_facturado_en_cero(" in src
    i = src.index("dato_del_servicio_facturado_en_cero(")
    assert "codigos_detectados" in src[i : i + 300]
