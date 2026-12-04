"""Lo que mostró la tanda 2 de la batería masiva de la IA (10-11-2026).

La corrió Yesid en el PC del motor: M101 a M200, una vuelta, código ddcbb500, Groq
de principal. Quedó a medias (36 de 100) porque el código del motor cambió en plena
corrida. En esos 36 ningún análisis llegó vacío, y el Excel
(`BATERIA_IA_masiva_b4_ddcbb500.xlsx`) dejó cinco defectos del motor con causa
clara. Estas pruebas los dejan fijos:

1. **La tabla pegada de Excel con encabezado** (M136; venía de D11, del 28-10): el
   motor tomaba la primera cifra de la fila, que es lo FACTURADO, y no la de la
   columna VALOR GLOSADO.
2. **El aviso «LA GLOSA SUPERA EL VALOR FACTURADO» no salió** (M128): la glosa
   decía «EL VALOR UNITARIO FACTURADO NO CORRESPONDE…», sin cifra, y el motor creyó
   que lo facturado era un precio unitario.
3. **El freno de cantidades no vio «LA ENTIDAD NO HA PROPORCIONADO PRUEBAS QUE
   CONFIRMEN ESE DESVIACIÓN»** (M125): es cargarle la prueba a la entidad (MG-01).
4. **A la IA nadie le decía que el servicio se facturó en $ 0** (M101 y M116): el
   aviso le salía al auditor, y el escrito discutía otra cosa (P-183).
5. **Con varias causales, cada sección recibía como «valor total» el de la primera
   causal** (M070, M113 y M130), y el escrito quedaba NO LISTO por una cifra que
   estaba bien: la glosa abre con «VALOR FACTURADO DEL SERVICIO: $…», y esa cifra
   bloqueaba el reparto.

De paso, «Valor objetado: COP 1.660.900» (M143) se leía como $ 0.00.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services import glosa_service as gs
from app.services.multi_codigo import valores_por_codigo
from app.utils.tabla_pegada import filas_de_la_tabla_pegada
from tests.test_services.escritos_de_la_tanda_1 import glosa_de
from tests.test_services.escritos_de_la_tanda_2 import ESCRITOS
from tests.test_services.test_bateria_9c39ebc3_cobrodoble import _motor

RAIZ = Path(__file__).resolve().parents[2]
_CASOS_3 = {
    c["id"]: c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_3.json").read_text("utf-8"))["casos"]
}
_CASOS_4 = {
    c["id"]: c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_4.json").read_text("utf-8"))["casos"]
}
_D11 = _CASOS_3["D11"]["glosa"]
_ENCABEZADO = "CODIGO GLOSA\tCUPS\tDESCRIPCION\tVALOR FACTURADO\tVALOR GLOSADO\tOBSERVACION"
_FILA = "TA0801\t871112\tRADIOGRAFIA ESTERNON\t 63.200,00 \t 9.100,00 \tMAYOR VALOR COBRADO"
_ESCRITO = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."


def _pesos(valor: str) -> float:
    from app.utils.moneda import parse_valor_cop

    return float(parse_valor_cop(valor) or 0)


# ── 1. La tabla pegada de Excel con encabezado ──────────────────────────────


class TestLaTablaPegadaConEncabezado:
    def test_la_fila_de_m136(self):
        filas = filas_de_la_tabla_pegada(glosa_de("M136"))
        assert filas is not None and len(filas) == 1
        assert filas[0]["glosado"] == "9.100,00"
        assert filas[0]["facturado"] == "63.200,00"

    def test_las_dos_filas_de_d11(self):
        filas = filas_de_la_tabla_pegada(_D11)
        assert [(f["facturado"], f["glosado"]) for f in filas] == [
            ("626.400,00", "46.400,00"),
            ("196.600,00", "196.600,00"),
        ]

    @pytest.mark.parametrize(
        "titulo",
        ["VALOR GLOSADO", "VALOR OBJETADO", "VR GLOSADO", "VLR. OBJETADO", "GLOSADO"]
        + ["VALOR TOTAL GLOSADO", "VALOR GLOSA", "VALOR DE LA GLOSA", "valor glosado"],
    )
    def test_los_titulos_de_la_columna_de_lo_glosado(self, titulo):
        texto = f"CODIGO\tVALOR FACTURADO\t{titulo}\nTA0801\t63.200\t9.100"
        assert filas_de_la_tabla_pegada(texto)[0]["glosado"] == "9.100"

    @pytest.mark.parametrize("cifra", ["9.100,00", "$ 9.100", "$9.100,00", "9100", "1.234.567,89"])
    def test_las_formas_de_la_cifra(self, cifra):
        texto = f"CODIGO\tVALOR GLOSADO\nTA0801\t{cifra}"
        assert filas_de_la_tabla_pegada(texto)[0]["glosado"] == cifra.lstrip("$").strip()

    def test_la_columna_de_lo_glosado_puede_ir_primero(self):
        texto = "CODIGO\tVALOR GLOSADO\tVALOR FACTURADO\nTA0801\t9.100,00\t63.200,00"
        fila = filas_de_la_tabla_pegada(texto)[0]
        assert (fila["glosado"], fila["facturado"]) == ("9.100,00", "63.200,00")

    def test_la_fila_de_totales_no_cuenta(self):
        texto = _D11 + "\nTOTAL\t\t\t 823.000,00 \t 243.000,00 \t"
        assert len(filas_de_la_tabla_pegada(texto)) == 2

    def test_el_texto_que_va_antes_de_la_tabla_no_estorba(self):
        texto = "GLOSA DE COMPENSAR A LA FACTURA HUS1\n" + _ENCABEZADO + "\n" + _FILA
        assert filas_de_la_tabla_pegada(texto)[0]["glosado"] == "9.100,00"

    @pytest.mark.parametrize(
        "texto",
        [
            "",
            None,
            "TA0801 - TARIFA - Valor objetado: $ 9.100",  # no es una tabla
            _FILA,  # una fila sin encabezado
            "CODIGO GLOSA\tCUPS\tVALOR\nTA0801\t871112\t9.100,00",  # no dice «glosado»
            # dos columnas de lo glosado: no se sabe cuál
            "CODIGO\tVALOR GLOSADO\tVALOR OBJETADO\nTA0801\t9.100,00\t9.100,00",
            # una fila sin su cifra en esa columna
            _ENCABEZADO + "\n" + _FILA + "\nSO0803\t881302\tECOGRAFIA\t 196.600,00 \tPENDIENTE\t",
            # una fila más corta que el encabezado
            _ENCABEZADO + "\nTA0801\t871112\tRADIOGRAFIA",
            _ENCABEZADO,  # el encabezado solo
        ],
    )
    def test_si_no_es_esa_tabla_no_se_adivina(self, texto):
        assert filas_de_la_tabla_pegada(texto) is None

    def test_codigo_glosa_no_es_la_columna_de_lo_glosado(self):
        """«CODIGO GLOSA» trae la palabra, pero no es una columna de plata."""
        assert filas_de_la_tabla_pegada("CODIGO GLOSA\tCUPS\nTA0801\t871112") is None


class TestElValorDeLaTablaEsLoGlosado:
    def test_m136_lee_lo_glosado_y_no_lo_facturado(self):
        assert _pesos(gs.GlosaService._extraer_valor(glosa_de("M136"))) == 9100

    def test_d11_lee_lo_glosado_del_codigo_principal(self):
        assert gs.GlosaService._extraer_valor(_D11) == "$ 46.400,00"

    def test_los_diez_casos_de_tabla_de_la_bateria(self):
        tablas = [c for c in _CASOS_4.values() if c["grupo"] == "Tabla pegada"]
        assert len(tablas) == 10
        for c in tablas:
            leido = gs.GlosaService._extraer_valor(c["glosa"])
            assert _pesos(leido) == _pesos(c["valor_principal"]), c["id"]

    def test_los_500_casos_de_la_bateria_leen_su_valor(self):
        """Con el lector solo, sin el resto del motor: ninguno queda mal."""
        malos = [
            c["id"]
            for c in _CASOS_4.values()
            if _pesos(gs.GlosaService._extraer_valor(c["glosa"])) != _pesos(c["valor_principal"])
        ]
        assert malos == []

    def test_la_fila_sin_encabezado_sigue_igual(self):
        """Una sola celda de plata en la fila: es esa (GL-4966, 06-10)."""
        fila = "TA0801\t882298\tECOGRAFIA\t36.402\tMAYOR VALOR"
        assert gs.GlosaService._extraer_valor(fila) == "$ 36.402"

    def test_m136_con_el_motor_completo(self, monkeypatch):
        caso = _CASOS_4["M136"]
        r, _ = _motor(
            monkeypatch,
            caso["glosa"],
            [_ESCRITO],
            eps=caso["eps"],
            fecha_radicacion=caso["fecha_radicacion"],
        )
        assert r.codigo_glosa == "TA0801"
        assert _pesos(r.valor_objetado) == 9100
        assert "63.200" not in r.valor_objetado

    def test_cop_entre_el_rotulo_y_la_cifra(self):
        assert _pesos(gs.GlosaService._extraer_valor(glosa_de("M143"))) == 1660900
        assert gs.GlosaService._extraer_valor("TA0801 - VALOR GLOSADO: COP 250.000") == "$ 250.000"


class TestCadaCodigoDeLaTablaConSuValor:
    def test_d11(self):
        assert valores_por_codigo(_D11, ["TA0801", "SO0803"]) == {
            "TA0801": "$ 46.400,00",
            "SO0803": "$ 196.600,00",
        }

    def test_el_mismo_codigo_en_dos_filas_se_suma(self):
        texto = (
            _ENCABEZADO
            + "\nSO4201\t871112\tRADIOGRAFIA\t 100.000,00 \t 100.000,00 \tSIN SOPORTE"
            + "\nSO4201\t881302\tECOGRAFIA\t 50.000,50 \t 50.000,50 \tSIN SOPORTE"
            + "\nFA0701\t19928\tJERINGA\t 3.000,00 \t 1.000,00 \tCANTIDAD"
        )
        assert valores_por_codigo(texto, ["SO4201", "FA0701"]) == {
            "SO4201": "$ 150.000,50",
            "FA0701": "$ 1.000,00",
        }

    def test_una_fila_sin_codigo_no_se_reparte(self):
        texto = _D11 + "\n\t881302\tOTRO SERVICIO\t 10.000,00 \t 10.000,00 \tSIN CODIGO"
        assert valores_por_codigo(texto, ["TA0801", "SO0803"]) == {}

    def test_un_codigo_que_no_esta_en_ninguna_fila_no_se_reparte(self):
        assert valores_por_codigo(_D11, ["TA0801", "SO0803", "AU0802"]) == {}

    def test_los_casos_de_tabla_de_la_bateria_con_varios_codigos(self):
        for c in _CASOS_4.values():
            if c["grupo"] == "Tabla pegada" and len(c["codigos"]) > 1:
                reparto = valores_por_codigo(c["glosa"], c["codigos"])
                assert set(reparto) == set(c["codigos"]), c["id"]
                assert _pesos(reparto[c["codigo_principal"]]) == _pesos(c["valor_principal"])


# ── 2. El aviso de la glosa más grande que lo facturado ─────────────────────


class TestElFacturadoUnitarioQueNoEsElUnico:
    def test_m128_trae_el_facturado_a_secas_con_su_cifra(self):
        glosa = glosa_de("M128")
        assert "VALOR UNITARIO FACTURADO" in glosa and "Valor facturado: $ 254.500" in glosa
        assert not gs._el_facturado_es_de_una_sola_unidad(glosa)
        assert gs._facturado_y_objetado(glosa) == (254500.0, 397000.0)

    @pytest.mark.parametrize(
        "glosa",
        [
            # 15-09-2026, FAMISANAR, la jeringa de la HUS0000549506.
            "VALOR UNITARIO FACTURADO POR IPS $1.000. SE OBJETA $2.000",
            # 14-10-2026, N06, la incubadora.
            "SE OBJETA DIFERENCIA DE $ 660300 DE 3 UNIDAD(ES). VALOR UNITARIO CONTRATADO "
            "279,900. VALOR UNITARIO FACTURADO POR IPS $ 500,000",
            "VALOR FACTURADO POR UNIDAD: $ 1.000 - VALOR OBJETADO: $ 2.000",
        ],
    )
    def test_el_precio_de_una_unidad_sigue_sin_compararse(self, glosa):
        assert gs._el_facturado_es_de_una_sola_unidad(glosa)
        assert gs._facturado_y_objetado(glosa)[0] == 0.0

    def test_con_el_total_declarado_tampoco_es_de_una_unidad(self):
        glosa = "VALOR UNITARIO FACTURADO $1.000. VALOR TOTAL FACTURADO $2.000. SE OBJETA $3.000"
        assert not gs._el_facturado_es_de_una_sola_unidad(glosa)

    def test_m128_con_el_motor_completo_trae_el_aviso(self, monkeypatch):
        caso = _CASOS_4["M128"]
        r, _ = _motor(
            monkeypatch,
            caso["glosa"],
            [_ESCRITO],
            eps=caso["eps"],
            fecha_radicacion=caso["fecha_radicacion"],
        )
        assert "LA GLOSA SUPERA EL VALOR FACTURADO" in r.dictamen
        i = r.dictamen.index("LA GLOSA SUPERA EL VALOR FACTURADO")
        recuadro = r.dictamen[i : i + 600]
        assert "$397.000" in recuadro and "$254.500" in recuadro and "$142.500" in recuadro

    def test_los_casos_de_la_bateria_donde_la_glosa_supera_lo_facturado(self):
        """Los 20 casos del grupo: el lector ve las dos cifras y la regla se cumple."""
        casos = [
            c for c in _CASOS_4.values() if "aviso_supera_factura" in (c.get("chequeos") or [])
        ]
        assert len(casos) >= 20
        for c in casos:
            facturado, objetado = gs._facturado_y_objetado(c["glosa"])
            assert gs._excede_lo_facturado(
                facturado, objetado
            ) or gs._objeta_lo_que_se_facturo_en_cero(c["glosa"], objetado), c["id"]


# ── 3. El freno de cantidades: cargarle la prueba a la entidad ──────────────


def _en_el_dictamen(escrito: str) -> str:
    return f"<p>{escrito}</p>"


class TestCargarleLaPruebaALaEntidadEsNegar:
    def test_el_escrito_de_m125_niega_la_diferencia(self):
        escrito = ESCRITOS["M125"]
        assert "LA ENTIDAD NO HA PROPORCIONADO PRUEBAS QUE CONFIRMEN ESE DESVIACIÓN" in escrito
        assert gs._niega_la_diferencia(_en_el_dictamen(escrito))

    @pytest.mark.parametrize(
        "frase",
        [
            "LA ENTIDAD NO HA PROPORCIONADO PRUEBAS QUE CONFIRMEN ESE DESVIACIÓN",
            "LA EPS NO HA ACREDITADO LA DIFERENCIA DE CANTIDADES",
            "LA ENTIDAD PAGADORA NO HA ALLEGADO SOPORTE DE LA DISCREPANCIA",
            "LA ENTIDAD NO HA ADJUNTADO PRUEBA DE LA DIFERENCIA EN LAS CANTIDADES",
            "LA EPS NO HA SUMINISTRADO EVIDENCIA DE LA DIFERENCIA",
            "LA ENTIDAD NO ACREDITÓ LA DIFERENCIA DE CANTIDADES",
            "LA EPS NO PROPORCIONÓ PRUEBA DEL SOBRECOBRO",
            "LA ENTIDAD NO HA ACREDITADO EL DESFASE",
            "LA ENTIDAD NO HA DEMOSTRADO LA SOBREFACTURACIÓN",
            "LA ENTIDAD DEBE ACREDITAR LA DIFERENCIA DE CANTIDADES",
            "LA EPS DEBE ALLEGAR LAS PRUEBAS DE LA DISCREPANCIA",
        ],
    )
    def test_cada_forma_de_cargarle_la_prueba(self, frase):
        assert gs._niega_la_diferencia(_en_el_dictamen(frase + "."))

    @pytest.mark.parametrize(
        "frase",
        [
            # Los verbos nuevos, hablando de otra cosa (revisión del 13-10, R5-06).
            "LA ENTIDAD NO HA PROPORCIONADO LA TARIFA PACTADA QUE INVOCA",
            "LA EPS NO HA ACREDITADO LA EXCLUSIÓN DEL PLAN DE BENEFICIOS",
            "LA ENTIDAD NO HA ADJUNTADO EL CONCEPTO DEL PAR ACADÉMICO",
            "LA ENTIDAD PAGADORA NO HA ALLEGADO LA CLÁUSULA DEL TOPE",
            # La fórmula aprobada, con las palabras nuevas del tema.
            "EL HOSPITAL VERIFICARÁ EL REGISTRO Y, SI SE CONFIRMA LA DESVIACIÓN, RECONOCE ESE VALOR",
        ],
    )
    def test_lo_que_no_es_negar_la_diferencia(self, frase):
        assert not gs._niega_la_diferencia(_en_el_dictamen(frase + "."))

    def test_en_el_cobro_doble_tambien(self):
        frase = "LA ENTIDAD NO HA PROPORCIONADO PRUEBAS DE LA DUPLICIDAD."
        assert gs.donde_niega_la_duplicidad(frase) is not None
        assert gs.donde_niega_la_duplicidad("LA EPS NO HA PROPORCIONADO LA TARIFA.") is None

    def test_m125_con_el_motor_pide_el_segundo_intento_y_si_insiste_queda_no_listo(
        self, monkeypatch
    ):
        caso = _CASOS_4["M125"]
        r, recibido = _motor(
            monkeypatch,
            caso["glosa"],
            [ESCRITOS["M125"]],
            eps=caso["eps"],
            fecha_radicacion=caso["fecha_radicacion"],
        )
        assert len(recibido) == 2, "se le pide a la IA el segundo intento"
        assert (
            "y lo pondrá a disposición de la entidad en la mesa de conciliación" in recibido[1][1]
        )
        assert r.accion_ia == "REVISAR"
        assert r.bloqueado_para_radicar
        assert "Niega la diferencia de cantidades que precisa la entidad" in " ".join(
            r.motivos_bloqueo or []
        )

    def test_m125_con_la_formula_en_el_segundo_intento_queda_listo(self, monkeypatch):
        caso = _CASOS_4["M125"]
        formula = (
            "ESE HUS NO ACEPTA LA GLOSA FA0201 DE PLANO. EL HOSPITAL VERIFICARÁ EL REGISTRO DEL "
            "SERVICIO Y, SI SE CONFIRMA LA DIFERENCIA, RECONOCE ESE VALOR. SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA EN LO QUE NO CORRESPONDA."
        )
        r, recibido = _motor(
            monkeypatch,
            caso["glosa"],
            [ESCRITOS["M125"], formula],
            eps=caso["eps"],
            fecha_radicacion=caso["fecha_radicacion"],
        )
        assert len(recibido) == 2
        assert "Niega" not in " ".join(r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"


# ── 4. El servicio facturado en $ 0, también a la IA ────────────────────────


class TestElServicioFacturadoEnCeroTambienALaIA:
    @pytest.mark.parametrize("caso,cifra", [("M101", "$ 181.100"), ("M116", "$ 32.400")])
    def test_el_dato_trae_las_dos_cifras(self, caso, cifra):
        dato = gs.dato_del_servicio_facturado_en_cero(glosa_de(caso), cifra)
        assert "FACTURADO EN $ 0" in dato
        assert cifra in dato
        assert "no la tienes a la vista" in dato

    def test_sin_el_valor_del_formulario_lo_lee_de_la_glosa(self):
        assert "$ 181.100" in gs.dato_del_servicio_facturado_en_cero(glosa_de("M101"))

    @pytest.mark.parametrize(
        "glosa",
        [
            "",
            # el facturado no es cero
            "FA5703 - INCLUIDO - Valor facturado: $ 47.800 - Valor objetado: $ 47.800",
            # la glosa no dice cuánto se facturó
            "FA5703 - INCLUIDO EN EL PAQUETE - Valor objetado: $ 47.800",
            # facturado en cero y objetado en cero: no hay plata que discutir
            "FA5703 - INCLUIDO - Valor facturado: $ 0 - Valor objetado: $ 0",
            # dos servicios, uno en cero y otro no: no se sabe a cuál va lo objetado
            "FA5703 - TERAPIA - Valor facturado: $ 47.800 - INSUMO - Valor facturado: $ 0 - "
            "Valor objetado: $ 47.800",
        ],
    )
    def test_sin_el_cero_no_hay_dato(self, glosa):
        assert gs.dato_del_servicio_facturado_en_cero(glosa) == ""

    @pytest.mark.parametrize("caso", ["M101", "M116"])
    def test_a_la_ia_le_llega_el_dato_y_al_auditor_el_aviso(self, monkeypatch, caso):
        c = _CASOS_4[caso]
        r, recibido = _motor(
            monkeypatch,
            c["glosa"],
            [ESCRITOS[caso]],
            eps=c["eps"],
            fecha_radicacion=c["fecha_radicacion"],
        )
        system, _user = recibido[0]
        assert "TRAE FACTURADO EN $ 0" in system
        assert c["valor_principal"] in system
        assert "LA GLOSA SUPERA EL VALOR FACTURADO" in r.dictamen

    def test_sin_el_cero_a_la_ia_no_le_llega(self, monkeypatch):
        c = _CASOS_4["M101"]
        glosa = c["glosa"].replace("Valor facturado: $ 0 ", "Valor facturado: $ 181.100 ")
        assert "Valor facturado: $ 181.100" in glosa
        _r, recibido = _motor(
            monkeypatch,
            glosa,
            [ESCRITOS["M101"]],
            eps=c["eps"],
            fecha_radicacion=c["fecha_radicacion"],
        )
        assert "FACTURADO EN $ 0" not in recibido[0][0]

    def test_con_valor_aceptado_manda_el_auditor(self, monkeypatch):
        """En la aceptación parcial no se le dice nada a la IA: ya decidió el auditor."""
        c = _CASOS_4["M101"]
        _r, recibido = _motor(
            monkeypatch,
            c["glosa"],
            [ESCRITOS["M101"]],
            valor_aceptado="1000",
            eps=c["eps"],
            fecha_radicacion=c["fecha_radicacion"],
        )
        assert all("FACTURADO EN $ 0" not in system for system, _u in recibido)


# ── 5. Con varias causales, cada una con su valor ───────────────────────────


class TestCadaCausalConSuValor:
    @pytest.mark.parametrize("caso", ["M070", "M113", "M130", "M132"])
    def test_el_facturado_que_abre_la_glosa_no_bloquea_el_reparto(self, caso):
        c = _CASOS_4[caso]
        assert c["glosa"].startswith("VALOR FACTURADO DEL SERVICIO: $ ")
        reparto = valores_por_codigo(c["glosa"], c["codigos"])
        assert list(reparto) == c["codigos"]
        assert reparto[c["codigo_principal"]] == c["valor_principal"]

    def test_los_valores_de_m113(self):
        c = _CASOS_4["M113"]
        assert valores_por_codigo(c["glosa"], c["codigos"]) == {
            "AU0802": "$ 21.700",
            "CL0801": "$ 19.000",
            "SO0803": "$ 9.600",
        }

    def test_las_35_glosas_de_varias_causales_de_la_bateria_se_reparten(self):
        varias = [c for c in _CASOS_4.values() if len(c["codigos"]) > 1]
        assert len(varias) >= 30
        sin_reparto = [c["id"] for c in varias if not valores_por_codigo(c["glosa"], c["codigos"])]
        assert sin_reparto == []

    @pytest.mark.parametrize(
        "glosa",
        [
            # Una cifra sin rótulo antes del primer código: puede ser el total (10-09).
            "$ 500.000. TA0801 TARIFA $ 100.000. SO0801 SOPORTE $ 80.000",
            "VALOR GLOSADO $ 180.000. TA0801 TARIFA $ 100.000. SO0801 SOPORTE $ 80.000",
            "VALOR A PAGAR: $ 500.000. TA0801 TARIFA $ 100.000. SO0801 SOPORTE $ 80.000",
        ],
    )
    def test_una_cifra_que_no_es_lo_facturado_sigue_bloqueando(self, glosa):
        assert valores_por_codigo(glosa, ["TA0801", "SO0801"]) == {}

    def test_m113_cada_seccion_recibe_su_valor_y_no_queda_no_listo_por_la_cifra(self, monkeypatch):
        """El primer bloque de verdad de M113 nombra las tres causales, cada una con su
        valor. Con el reparto hecho, ninguna de esas cifras es «otra cifra»."""
        c = _CASOS_4["M113"]
        escrito = ESCRITOS["M113"]
        assert "POR VALOR OBJETADO DE $19.000" in escrito and "$9.600" in escrito
        r, recibido = _motor(
            monkeypatch,
            c["glosa"],
            [escrito],
            eps=c["eps"],
            fecha_radicacion=c["fecha_radicacion"],
        )
        todo = "\n".join(system + "\n" + user for system, user in recibido)
        # A la IA se le dice que el valor es el de su código, no el «total de la glosa».
        assert "El valor objetado de ESTE código es $ 21.700" in todo
        assert "corresponde a la GLOSA COMPLETA" not in todo
        assert "El valor que dice el escrito no es el valor objetado" not in (
            r.motivos_bloqueo or []
        )
        assert "LA CIFRA DEL ESCRITO NO ES LA DE LA GLOSA" not in r.dictamen
