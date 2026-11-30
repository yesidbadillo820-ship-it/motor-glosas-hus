"""La cuenta la hace Python, no el modelo.

PRUEBA 4 DE ESTRÉS (01-09-2026) — glosa SO0102, factura HUS0000602741.
ALIANZA MEDELLÍN ANTIOQUIA glosó $1.980.000 diciendo que «NO SE EVIDENCIA
REGISTRO DE ADMINISTRACIÓN» del meropenem facturado por 18 dosis.

El kardex aportado SÍ lo registra — pero de 15 dosis, no de 18. Las dos partes
se equivocan: la premisa de la entidad es falsa, y el hospital facturó tres
dosis que no puede probar. La respuesta correcta es PARCIAL.

La IA leyó bien —escribió «QUINCE (15) DOSIS ADMINISTRADAS Y REGISTRADAS»— y
después recomendó defender el 100 % con RE9901. Sabía el dato y no supo qué
hacer con él.

  $1.980.000 ÷ 18 dosis        = $110.000 por dosis
  15 probadas  × 110.000       = $1.650.000
   3 sin registro × 110.000    =   $330.000

Hasta el 26-11-2026 las tres sin registro se aceptaban, con RE9801. Desde MG-25 y
P-251 (Yesid: «el motor nunca va aceptar nada») el escrito dice cuántas prueban los
soportes, que el hospital verificará las restantes en el registro de administración
y que lo pondrá a disposición de la entidad en la mesa de conciliación. La cuenta en
plata la ve el auditor en el aviso «LO DECIDE EL AUDITOR».
"""

import io

import pytest

from app.services import glosa_service
from app.services.glosa_service import (
    _borrar_documentos_no_aportados,
    _particion_por_dosis,
)

GLOSA = (
    "SO0102 | HUS0000602741 | ALIANZA MEDELLIN ANTIOQUIA EPS SAS\n"
    "FALTA SOPORTE DE LA ATENCION. NO SE EVIDENCIA REGISTRO DE ADMINISTRACION\n"
    "DEL MEDICAMENTO MEROPENEM 1G FACTURADO POR 18 DOSIS. LA HISTORIA CLINICA\n"
    "APORTADA NO REGISTRA LA APLICACION. SE GLOSA EL TOTAL DEL MEDICAMENTO.\n"
    "VALOR FACTURADO: $3.870.000  VALOR GLOSADO: $1.980.000"
)
ARG = "EL KARDEX DETALLA QUINCE (15) DOSIS DE MEROPENEM 1 G ADMINISTRADAS Y REGISTRADAS."
CTX = "═══ DOCUMENTO: kardex_enfermeria.pdf ═══\nx\n═══ DOCUMENTO: factura.pdf ═══\ny"


class TestLaAritmeticaDelCaso:
    def _p(self) -> dict:
        r = _particion_por_dosis(GLOSA, ARG, 1980000.0)
        assert r is not None
        return r

    def test_cuenta_las_dosis_de_cada_lado(self):
        p = self._p()
        assert p["facturadas"] == 18
        assert p["soportadas"] == 15
        assert p["no_soportadas"] == 3

    def test_el_valor_unitario(self):
        assert self._p()["valor_unitario"] == 110000.0

    def test_la_particion_en_plata(self):
        p = self._p()
        assert p["valor_probado"] == 1650000
        assert p["valor_sin_registro"] == 330000

    def test_las_dos_partes_suman_lo_objetado(self):
        """Si no suman, la cuenta del aviso no cuadra con lo objetado."""
        p = self._p()
        assert p["valor_probado"] + p["valor_sin_registro"] == 1980000

    def test_el_parrafo_trae_las_dosis(self):
        p = self._p()["parrafo"]
        for dato in ("15 DOSIS", "18 DOSIS", "3 DOSIS RESTANTES"):
            assert dato in p, dato

    def test_el_parrafo_no_acepta_nada(self):
        """26-11-2026 (MG-25, P-251): verificar y llevar a la mesa de conciliación."""
        p = self._p()["parrafo"]
        assert (
            "EL HOSPITAL VERIFICARÁ EN EL REGISTRO DE ADMINISTRACIÓN LAS 3 DOSIS RESTANTES Y LO "
            "PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN."
        ) in p
        assert "ACEPTA" not in p and "RECONOCE" not in p and "$" not in p
        assert not glosa_service.escrito_que_acepta(p)

    def test_el_parrafo_desmiente_la_premisa_de_la_entidad(self):
        assert "ES CONTRARIA A LO QUE ACREDITAN LOS SOPORTES" in self._p()["parrafo"]

    def test_el_aviso_del_auditor_muestra_la_cuenta(self):
        """La cuenta en plata va en el aviso, no en el papel que se radica."""
        from app.utils.html_a_texto import quitar_cuadros_de_trabajo

        aviso = glosa_service.recuadro_dosis_por_verificar(self._p())
        assert "LOS SOPORTES PRUEBAN 15 DE LAS 18 DOSIS FACTURADAS: LO DECIDE EL AUDITOR" in aviso
        assert "$330.000" in aviso and "$110.000 cada una" in aviso
        assert "desde el motor no se acepta nada (MG-25)" in aviso
        assert quitar_cuadros_de_trabajo("<p>ESCRITO.</p>" + aviso).strip() == "<p>ESCRITO.</p>"

    def test_el_aviso_no_frena_el_escrito(self):
        aviso = glosa_service.recuadro_dosis_por_verificar(self._p())
        assert glosa_service._bloqueos_para_radicar(aviso) == []


class TestCuandoNoHayParticionQueHacer:
    def test_si_coinciden_no_se_reparte(self):
        arg = "EL KARDEX DETALLA 18 DOSIS ADMINISTRADAS Y REGISTRADAS."
        assert _particion_por_dosis(GLOSA, arg, 1980000.0) is None

    def test_mas_soportadas_que_facturadas_es_para_mirar_a_mano(self):
        arg = "EL KARDEX DETALLA 25 DOSIS ADMINISTRADAS Y REGISTRADAS."
        assert _particion_por_dosis(GLOSA, arg, 1980000.0) is None

    def test_si_la_glosa_no_habla_de_dosis_no_aplica(self):
        g = "SO0102 FALTA LA EPICRISIS DEL EGRESO. SE GLOSA EL TOTAL."
        assert _particion_por_dosis(g, ARG, 1980000.0) is None

    def test_si_el_escrito_no_dice_cuantas_estan_soportadas_no_se_inventa(self):
        arg = "EL KARDEX ACREDITA LA ADMINISTRACION DEL MEDICAMENTO."
        assert _particion_por_dosis(GLOSA, arg, 1980000.0) is None

    @pytest.mark.parametrize("valor", [0.0, -1.0])
    def test_sin_valor_objetado_no_se_reparte_nada(self, valor: float):
        assert _particion_por_dosis(GLOSA, ARG, valor) is None

    def test_textos_vacios_no_rompen(self):
        assert _particion_por_dosis("", ARG, 100.0) is None
        assert _particion_por_dosis(GLOSA, "", 100.0) is None


class TestElMotorYaNoAceptaLasDosisSinRegistro:
    """Hasta el 26-11-2026 la partición ponía RE9801 y aceptaba las dosis sin
    registro (`ACEPTAR_PARCIAL`). Desde MG-25 no pone plata ni cambia el código."""

    MOTOR = io.open("app/services/glosa_service.py", encoding="utf-8").read()

    def _bloque(self) -> str:
        ini = self.MOTOR.index("_part = _particion_por_dosis(")
        return self.MOTOR[ini : self.MOTOR.index("[PARTICION-DOSIS] no aplicada", ini)]

    def test_no_cambia_el_codigo_ni_acepta(self):
        bloque = self._bloque()
        # Entre comillas: el código, no los comentarios que cuentan cómo era.
        assert '"RE9801"' not in bloque
        assert '"ACEPTAR_PARCIAL"' not in bloque
        assert 'accion_ia = "REVISAR"' in bloque
        assert "valor_aceptar_ia = 0.0" in bloque

    def test_lo_hace_despues_del_refinamiento(self):
        """Antes del refinamiento, el pase de la IA se lo llevaría por delante."""
        i_part = self.MOTOR.index("[PARTICION-DOSIS]")
        i_ref = self.MOTOR.index("arg_ia = _arg_refinado")
        assert i_ref < i_part

    def test_no_se_duplica_si_ya_estaba(self):
        assert "MARCA_DEL_PARRAFO_DE_DOSIS not in arg_ia.upper()" in self._bloque()

    def test_el_gestor_ve_la_cuenta(self):
        assert "recuadro_dosis_por_verificar(_dosis_por_ver)" in self.MOTOR

    def test_nunca_tumba_el_dictamen(self):
        assert "[PARTICION-DOSIS] no aplicada" in self.MOTOR


class TestElDocumentoQueNadieAporto:
    def test_lo_saca_de_la_enumeracion(self):
        a = "EL EXPEDIENTE INCLUYE LA HISTORIA CLINICA INTEGRAL, EL KARDEX Y LA FACTURA."
        limpio, fuera = _borrar_documentos_no_aportados(a, CTX)
        assert "HISTORIA CLINICA" not in limpio
        assert "EL KARDEX Y LA FACTURA" in limpio
        assert fuera == ["historia clínica"]

    def test_si_se_aporto_no_se_toca(self):
        a = "EL EXPEDIENTE INCLUYE LA HISTORIA CLINICA INTEGRAL, EL KARDEX Y LA FACTURA."
        ctx = CTX + "\n═══ DOCUMENTO: historia_clinica.pdf ═══\nz"
        assert _borrar_documentos_no_aportados(a, ctx)[1] == []

    def test_la_mencion_juridica_general_se_respeta(self):
        """«La historia clínica es prueba documental idónea» es legítimo."""
        a = "LA HISTORIA CLINICA ES PRUEBA DOCUMENTAL IDONEA SEGUN LA RES. 1995/1999."
        assert _borrar_documentos_no_aportados(a, CTX)[0] == a

    @pytest.mark.parametrize("doc", ["LA EPICRISIS", "LA ORDEN MEDICA"])
    def test_tambien_vigila_epicrisis_y_orden_medica(self, doc: str):
        a = f"EL EXPEDIENTE INCLUYE {doc}, EL KARDEX Y LA FACTURA."
        assert _borrar_documentos_no_aportados(a, CTX)[1] != []

    def test_argumento_vacio_no_rompe(self):
        assert _borrar_documentos_no_aportados("", CTX) == ("", [])


# ── Décima revisión en contra (20-10-2026): la defensa total que desglosa ──
# El motor tomaba la PRIMERA cifra «N DOSIS … ADMINISTRADAS» del escrito. Cuando
# la IA defiende el 100 % y cuenta el kardex por día, por servicio o por la
# posología, esa primera cifra es un pedazo (3, 2, 1) y no el total probado: el
# papel salía «SE DEMUESTRAN 3 DOSIS … ACEPTA PARCIALMENTE … $1.650.000» con
# RE9801, cuando el mismo escrito decía que las 18 estaban registradas.
#
# Las listas de abajo son de la undécima revisión en contra (20-10-2026), con
# los textos de su sonda (scratchpad arreglos_j/dosis/rev, probe1.py y probe2.py).

# Defensas totales cuyas propias cifras explican las 18 dosis facturadas: por
# servicio (2 + 16), por día (3 × 6 días) o como frecuencia sin cuenta.
DEFENSA_TOTAL_QUE_CUADRA = [
    pytest.param(
        "EN EL KARDEX CONSTAN DOS (2) DOSIS APLICADAS EN URGENCIAS Y DIECISÉIS (16) EN "
        "HOSPITALIZACIÓN, CON HORA Y FIRMA.",
        id="letras-y-cifra-sin-repetir-el-verbo",
    ),
    pytest.param(
        "EN EL KARDEX CONSTAN DOS (2) DOSIS APLICADAS EN URGENCIAS, CUATRO (4) EN UCI Y DOCE "
        "(12) EN HOSPITALIZACIÓN.",
        id="letras-y-cifra-con-coma",
    ),
    pytest.param(
        "EN EL KARDEX DE ENFERMERÍA CONSTAN 2 DOSIS APLICADAS EN URGENCIAS Y LAS 16 RESTANTES "
        "EN HOSPITALIZACIÓN, PARA LAS 18 DOSIS FACTURADAS, CON HORA Y FIRMA.",
        id="las-16-restantes",
    ),
    pytest.param(
        "EL KARDEX REGISTRA 2 DOSIS ADMINISTRADAS EN URGENCIAS Y OTRAS 16 EN HOSPITALIZACIÓN.",
        id="y-otras-16",
    ),
    pytest.param(
        "EL KARDEX REGISTRA 2 DOSIS ADMINISTRADAS EN URGENCIAS, MIENTRAS QUE 16 FUERON "
        "ADMINISTRADAS EN HOSPITALIZACIÓN.",
        id="mientras-que-16",
    ),
    pytest.param(
        "EL KARDEX REGISTRA 2 DOSIS ADMINISTRADAS EN URGENCIAS (LAS OTRAS 16 EN HOSPITALIZACIÓN).",
        id="las-otras-16-entre-parentesis",
    ),
    pytest.param(
        "EL KARDEX EVIDENCIA LAS 18 DOSIS FACTURADAS, INCLUIDAS 2 DOSIS ADMINISTRADAS EN "
        "URGENCIAS.",
        id="las-18-incluidas-2",
    ),
    pytest.param(
        "EL KARDEX DE ENFERMERÍA REGISTRA TRES (3) DOSIS ADMINISTRADAS EN CADA UNO DE LOS SEIS "
        "(6) DÍAS DE ESTANCIA, LO QUE CORRESPONDE A LAS 18 DOSIS FACTURADAS, CON HORA Y FIRMA.",
        id="en-cada-uno-de-los-seis-dias",
    ),
    pytest.param(
        "EL KARDEX DE ENFERMERÍA REGISTRA 3 DOSIS ADMINISTRADAS POR CADA DÍA DE ESTANCIA, PARA "
        "UN TOTAL DE 18 DOSIS, CON HORA Y FIRMA.",
        id="por-cada-dia",
    ),
    pytest.param(
        "EL KARDEX REGISTRA 3 DOSIS ADMINISTRADAS A DIARIO DURANTE 6 DÍAS, QUE SUMAN LAS 18 "
        "FACTURADAS.",
        id="a-diario",
    ),
    pytest.param(
        "EL KARDEX REGISTRA 3 DOSIS ADMINISTRADAS EN 24 HORAS DURANTE 6 DÍAS, PARA LAS 18 "
        "FACTURADAS.",
        id="en-24-horas",
    ),
    pytest.param(
        "EL KARDEX REGISTRA UNA (1) DOSIS ADMINISTRADA DIARIA DE ENOXAPARINA DURANTE LA ESTANCIA.",
        id="una-diaria-en-singular",
    ),
    pytest.param(
        "EL KARDEX REGISTRA 1 DOSIS ADMINISTRADA DIARIA DURANTE 18 DÍAS, CON HORA Y FIRMA.",
        id="diaria-durante-18-dias",
    ),
    pytest.param(
        "EL KARDEX REGISTRA 3 DOSIS ADMINISTRADAS/DÍA DURANTE 6 DÍAS.",
        id="por-dia-con-barra",
    ),
    pytest.param(
        "EL KARDEX REGISTRA 1 DOSIS ADMINISTRADA C/8H DURANTE 6 DÍAS.",
        id="c-8h-durante-6-dias",
    ),
    pytest.param(
        "EL KARDEX REGISTRA 1 DOSIS ADMINISTRADA CON INTERVALO DE 8 HORAS.",
        id="con-intervalo-de-8-horas",
    ),
    pytest.param(
        "EL KARDEX REGISTRA 1 DOSIS APLICADA EN CADA TURNO DE ENFERMERÍA.",
        id="en-cada-turno",
    ),
    pytest.param(
        "EL KARDEX REGISTRA 1 DOSIS APLICADA EN LA MAÑANA, 1 EN LA TARDE Y 1 EN LA NOCHE, "
        "DURANTE 6 DÍAS.",
        id="manana-tarde-y-noche-durante-6-dias",
    ),
    pytest.param(
        "SE EVIDENCIAN 3 DOSIS APLICADAS DURANTE CADA UNO DE LOS 6 DÍAS DE TRATAMIENTO.",
        id="durante-cada-uno-de-los-6-dias",
    ),
    pytest.param(
        "SE EVIDENCIAN 2 DOSIS APLICADAS EN URGENCIAS. LAS 16 RESTANTES SE APLICARON EN "
        "HOSPITALIZACIÓN.",
        id="las-16-restantes-en-otra-oracion",
    ),
]

# Defensas totales que el motor no sabe leer sin adivinar: no se parten, pero
# quedan en duda (NO LISTO, sin plata), no LISTO callado.
DEFENSA_TOTAL_QUE_NO_SE_LEE = [
    pytest.param(
        "EL PRIMER DÍA SE EVIDENCIAN 2 DOSIS ADMINISTRADAS, Y DEL SEGUNDO AL SEXTO DÍA LAS 16 "
        "RESTANTES.",
        id="primer-dia-y-las-16-restantes-sin-lugar",
    ),
    pytest.param(
        "LA PRIMERA DE LAS 18 DOSIS FACTURADAS FUE ADMINISTRADA EL 02/08. SE EVIDENCIAN 6 DOSIS "
        "ADMINISTRADAS EN UCI Y EL RESTO EN HOSPITALIZACIÓN.",
        id="6-en-uci-y-el-resto",
    ),
    pytest.param(
        "LAS DIECIOCHO (18) DOSIS FACTURADAS SE ENCUENTRAN REGISTRADAS EN EL KARDEX. EN "
        "URGENCIAS CONSTAN 2 DOSIS APLICADAS ANTES DEL TRASLADO A PISO.",
        id="el-total-sin-verbo-y-una-parte",
    ),
]

# La CL0101 de 14 dosis de ceftriaxona: 2 al día durante 7 días.
GLOSA_14 = (
    "CL0101 | HUS0000602746 | SANITAS EPS\n"
    "NO PERTINENTE EL USO DE CEFTRIAXONA 1 G POR 14 DOSIS.\n"
    "VALOR GLOSADO: $420.000"
)
DEFENSA_TOTAL_DE_14_DOSIS = [
    pytest.param(
        "CON DOS (2) DOSIS DE 1 G ADMINISTRADAS C/12 H DURANTE 7 DÍAS.",
        id="c-12-h",
    ),
    pytest.param(
        "CON DOS (2) DOSIS DE 1 G ADMINISTRADAS CADA DOCE HORAS DURANTE 7 DÍAS.",
        id="cada-doce-horas-en-letras",
    ),
    pytest.param(
        "CON DOS (2) DOSIS DE 1 G ADMINISTRADAS DOS VECES AL DÍA DURANTE 7 DÍAS.",
        id="dos-veces-al-dia",
    ),
    pytest.param(
        "CON DOS (2) DOSIS DE 1 G ADMINISTRADAS EN EL DÍA DURANTE 7 DÍAS.",
        id="en-el-dia",
    ),
    pytest.param(
        "CON 2 DOSIS ADMINISTRADAS DIARIAMENTE POR 7 DÍAS.",
        id="diariamente-por-7-dias",
    ),
    pytest.param(
        "SE EVIDENCIAN 2 DOSIS ADMINISTRADAS DURANTE CADA UNO DE LOS 7 DÍAS.",
        id="durante-cada-uno-de-los-7-dias",
    ),
]

# Parciales verdaderas (15 de 18) que la décima dejó de partir y salían LISTO
# con RE9901, sin aviso.
PARCIAL_VERDADERA_DE_LA_UNDECIMA = [
    pytest.param(
        "EL KARDEX DETALLA QUINCE (15) DOSIS DE MEROPENEM 1 G IV CADA 8 HORAS ADMINISTRADAS Y "
        "REGISTRADAS.",
        id="la-frecuencia-de-la-orden-entre-la-cifra-y-el-verbo",
    ),
    pytest.param(
        "EL KARDEX DETALLA QUINCE (15) DOSIS DE MEROPENEM 1 G ADMINISTRADAS Y REGISTRADAS; NO SE "
        "EVIDENCIAN 3 DOSIS ADMINISTRADAS EL ÚLTIMO DÍA.",
        id="las-que-faltan-con-el-verbo",
    ),
    pytest.param(
        "DE ACUERDO CON LA ORDEN MÉDICA DE MEROPENEM 1 G IV CADA 8 HORAS SE EVIDENCIAN 15 DOSIS "
        "ADMINISTRADAS Y REGISTRADAS.",
        id="la-orden-cada-8-horas-antes-de-la-cifra",
    ),
    pytest.param(
        "EN LA HOJA DE ADMINISTRACIÓN DILIGENCIADA POR TURNO SE EVIDENCIAN 15 DOSIS "
        "ADMINISTRADAS Y REGISTRADAS.",
        id="la-hoja-por-turno-antes-de-la-cifra",
    ),
    pytest.param(
        "EN LA HOJA DE MEDICAMENTOS POR DÍA SE EVIDENCIAN 15 DOSIS ADMINISTRADAS.",
        id="la-hoja-por-dia-antes-de-la-cifra",
    ),
    pytest.param(
        "SE EVIDENCIAN QUINCE (15) DOSIS ADMINISTRADAS Y REGISTRADAS; NO OBSTANTE, NO SE "
        "ENCUENTRAN 3 DOSIS REGISTRADAS EN EL KARDEX.",
        id="no-se-encuentran-3",
    ),
    pytest.param(
        "SE EVIDENCIAN 15 DOSIS ADMINISTRADAS, Y 3 EN LAS QUE NO HAY REGISTRO.",
        id="y-3-en-las-que-no-hay-registro",
    ),
    pytest.param(
        "SE EVIDENCIAN 15 DOSIS ADMINISTRADAS, 5 EN URGENCIAS Y 10 EN HOSPITALIZACIÓN.",
        id="el-desglose-suma-las-15",
    ),
    pytest.param(
        "SE EVIDENCIAN QUINCE (15) DOSIS ADMINISTRADAS Y REGISTRADAS. POR TANTO, ES FALSO QUE NO "
        "EXISTA REGISTRO DE LAS 18 DOSIS ADMINISTRADAS.",
        id="la-cita-de-la-glosa-con-las-18",
    ),
    pytest.param(
        "SE EVIDENCIAN 15 DOSIS ADMINISTRADAS; FALTA EL REGISTRO DE 3 DOSIS, CORRESPONDIENTES "
        "AL ÚLTIMO DÍA.",
        id="falta-el-registro-de-3",
    ),
    pytest.param(
        "SE EVIDENCIAN 15 DOSIS ADMINISTRADAS. LAS 3 RESTANTES NO FUERON APLICADAS POR ORDEN "
        "MÉDICA.",
        id="las-3-restantes-no-aplicadas-en-otra-oracion",
    ),
    pytest.param(
        "SE EVIDENCIAN 15 DOSIS ADMINISTRADAS DURANTE LOS 6 DÍAS DE ESTANCIA.",
        id="durante-los-6-dias",
    ),
    pytest.param(
        "ESE HUS NO ACEPTA LA GLOSA PORQUE EL KARDEX DETALLA 15 DOSIS ADMINISTRADAS.",
        id="el-no-de-la-primera-frase-no-niega-la-cifra",
    ),
    pytest.param(
        "LA ENTIDAD GLOSÓ LAS 18 DOSIS. SIN EMBARGO, EL KARDEX REGISTRA 15 DOSIS ADMINISTRADAS.",
        id="las-18-que-glosa-la-entidad-en-otra-oracion",
    ),
]

# Lo que no se lee sin adivinar: (escrito, la cifra que nombra el aviso).
DUDAS = [
    pytest.param(
        "EL KARDEX DETALLA 15 DOSIS ADMINISTRADAS CADA 8 HORAS, CON HORA Y FIRMA.",
        15,
        id="15-administradas-cada-8-horas",
    ),
    pytest.param(
        "EL KARDEX DETALLA 15 DOSIS ADMINISTRADAS EN HOSPITALIZACIÓN; EN TOTAL CONSTAN 18 DOSIS "
        "ADMINISTRADAS Y REGISTRADAS.",
        15,
        id="15-y-un-total-de-18",
    ),
    pytest.param(
        "SE EVIDENCIAN 15 DOSIS ADMINISTRADAS Y 2 DOSIS SIN REGISTRO.",
        15,
        id="lo-que-falta-no-cuadra",
    ),
    pytest.param(
        "SE EVIDENCIAN 15 DOSIS ADMINISTRADAS Y LAS 3 RESTANTES FUERON SUSPENDIDAS.",
        15,
        id="las-3-restantes-suspendidas-en-la-misma-oracion",
    ),
    # «Suspendidas» o «diligenciadas en la hoja de piso»: sin una lista de verbos
    # no se sabe si el resto se aplicó. La parcial verdadera queda en duda; la
    # defensa total, también, en vez de partirse con el pedazo.
    pytest.param(
        "SE EVIDENCIAN 15 DOSIS ADMINISTRADAS. LAS 3 RESTANTES FUERON SUSPENDIDAS POR ORDEN "
        "MÉDICA.",
        15,
        id="las-3-restantes-suspendidas-en-otra-oracion",
    ),
    pytest.param(
        "SE EVIDENCIAN 2 DOSIS APLICADAS EN URGENCIAS; LAS 16 RESTANTES SE DILIGENCIARON EN LA "
        "HOJA DE PISO.",
        2,
        id="las-16-restantes-diligenciadas-en-otra-oracion",
    ),
    pytest.param(
        "SE EVIDENCIAN 2 DOSIS APLICADAS EN URGENCIAS. LAS OTRAS 16 QUEDARON CONSIGNADAS EN LA "
        "HOJA DE PISO.",
        2,
        id="las-otras-16-consignadas-en-otra-oracion",
    ),
    pytest.param(
        "EN URGENCIAS CONSTAN 2 DOSIS ADMINISTRADAS; EL RESTO, EN HOSPITALIZACIÓN.",
        2,
        id="el-resto-en-otra-oracion",
    ),
    pytest.param(
        "EL PRIMER DÍA SE EVIDENCIAN 3 DOSIS ADMINISTRADAS, IGUAL QUE LOS CINCO DÍAS SIGUIENTES.",
        3,
        id="igual-que-los-dias-siguientes",
    ),
    # Una cifra que cuenta otra cosa no suma dosis (antes «15 + 3 AUXILIARES»
    # daba las 18 y salía LISTO callado), pero tampoco deja partir.
    pytest.param(
        "SE EVIDENCIAN 15 DOSIS ADMINISTRADAS POR 3 AUXILIARES DE ENFERMERÍA.",
        15,
        id="3-auxiliares-no-son-3-dosis",
    ),
    pytest.param(
        "EL KARDEX REGISTRA 3 DOSIS ADMINISTRADAS POR DÍA DURANTE 5 DÍAS.",
        3,
        id="3-por-dia-durante-5-dias",
    ),
    pytest.param(
        "NO SE EVIDENCIAN 3 DOSIS ADMINISTRADAS EL ÚLTIMO DÍA.",
        3,
        id="solo-nombra-las-que-faltan",
    ),
    pytest.param(
        "CADA TURNO DE ENFERMERÍA DEJA 1 DOSIS REGISTRADA CON HORA Y FIRMA; EN TOTAL CONSTAN "
        "LAS 18 DOSIS FACTURADAS.",
        1,
        id="cada-turno-antes-de-la-cifra-y-el-total",
    ),
    pytest.param(
        "EL PRIMER DÍA SE EVIDENCIAN 2 DOSIS ADMINISTRADAS, Y DEL SEGUNDO AL SEXTO DÍA LAS 16 "
        "RESTANTES.",
        2,
        id="primer-dia-y-las-16-restantes-sin-lugar",
    ),
    pytest.param(
        "LA PRIMERA DE LAS 18 DOSIS FACTURADAS FUE ADMINISTRADA EL 02/08. SE EVIDENCIAN 6 DOSIS "
        "ADMINISTRADAS EN UCI Y EL RESTO EN HOSPITALIZACIÓN.",
        6,
        id="6-en-uci-y-el-resto",
    ),
    pytest.param(
        "LAS DIECIOCHO (18) DOSIS FACTURADAS SE ENCUENTRAN REGISTRADAS EN EL KARDEX. EN "
        "URGENCIAS CONSTAN 2 DOSIS APLICADAS ANTES DEL TRASLADO A PISO.",
        2,
        id="el-total-sin-verbo-y-una-parte",
    ),
]


class TestUnaDefensaTotalQueDesglosaNoSeParte:
    @pytest.mark.parametrize(
        "arg",
        [
            pytest.param(
                "EL KARDEX REGISTRA 3 DOSIS ADMINISTRADAS POR DÍA DURANTE 6 DÍAS, PARA UN "
                "TOTAL DE 18 DOSIS ADMINISTRADAS.",
                id="por-dia-y-despues-el-total",
            ),
            pytest.param(
                "EL KARDEX DE ENFERMERÍA APORTADO REGISTRA LA ADMINISTRACIÓN DE LAS 18 DOSIS "
                "FACTURADAS DE MEROPENEM 1 G, A RAZÓN DE 3 DOSIS ADMINISTRADAS POR DÍA DURANTE "
                "6 DÍAS, CADA UNA CON HORA Y FIRMA DE LA ENFERMERA.",
                id="el-total-y-despues-por-dia",
            ),
            pytest.param(
                "EN EL KARDEX DE ENFERMERÍA CONSTAN 2 DOSIS APLICADAS EN URGENCIAS Y 16 EN "
                "HOSPITALIZACIÓN, PARA LAS 18 DOSIS FACTURADAS, CON HORA Y FIRMA.",
                id="por-servicio",
            ),
            pytest.param(
                "CONSTAN 2 DOSIS APLICADAS EN URGENCIAS Y 16 DOSIS APLICADAS EN HOSPITALIZACIÓN.",
                id="dos-cifras-con-el-verbo",
            ),
            pytest.param(
                "EL KARDEX DOCUMENTA TRES (3) DOSIS APLICADAS DIARIAMENTE ENTRE EL 02 Y EL 07 "
                "DE AGOSTO, QUE SUMAN LAS 18 FACTURADAS.",
                id="aplicadas-diariamente",
            ),
            pytest.param(
                "EL KARDEX DEJA 1 DOSIS REGISTRADA POR TURNO, CON HORA Y FIRMA; EN TOTAL "
                "CONSTAN LAS 18 DOSIS FACTURADAS.",
                id="registrada-por-turno",
            ),
            pytest.param(
                "CADA TURNO DE ENFERMERÍA DEJA 1 DOSIS REGISTRADA CON HORA Y FIRMA; EN TOTAL "
                "CONSTAN LAS 18 DOSIS FACTURADAS.",
                id="cada-turno-antes-de-la-cifra",
            ),
            pytest.param(
                "SE FORMULÓ COMO PROFILAXIS, CON 1 DOSIS DE 40 MG ADMINISTRADA CADA 24 HORAS "
                "DURANTE LA ESTANCIA.",
                id="cada-24-horas",
            ),
            pytest.param(
                "SE FORMULÓ POR NEUMONÍA, CON 2 DOSIS DE 1 G ADMINISTRADAS CADA 12 HORAS "
                "DURANTE 7 DÍAS.",
                id="cada-12-horas",
            ),
            pytest.param(
                "EL KARDEX DETALLA 15 DOSIS ADMINISTRADAS EN HOSPITALIZACIÓN; EN TOTAL CONSTAN "
                "18 DOSIS ADMINISTRADAS Y REGISTRADAS.",
                id="otra-cifra-igual-a-las-facturadas",
            ),
            pytest.param(
                "EL KARDEX REGISTRA 3 DOSIS ADMINISTRADAS Y REGISTRADAS POR DÍA.",
                id="dos-verbos-y-por-dia",
            ),
            pytest.param(
                "EL KARDEX REGISTRA 3 DOSIS DE MEROPENEM AL DÍA ADMINISTRADAS CON HORA Y FIRMA.",
                id="al-dia-entre-la-cifra-y-el-verbo",
            ),
            pytest.param(
                "EL KARDEX REGISTRA 1 DOSIS DE 1 G ADMINISTRADA CADA 8H DURANTE LA ESTANCIA.",
                id="cada-8h",
            ),
            pytest.param(
                "EL KARDEX REGISTRA 1 DOSIS ADMINISTRADA CADA OCHO (8) HORAS.",
                id="cada-ocho-horas-en-letras",
            ),
            pytest.param(
                "CONSTAN 2 DOSIS APLICADAS EN URGENCIAS, 4 EN UCI Y 12 EN HOSPITALIZACIÓN.",
                id="tres-servicios",
            ),
        ],
    )
    def test_no_hay_particion(self, arg: str):
        assert _particion_por_dosis(GLOSA, arg, 1980000.0) is None

    # Undécima revisión en contra (20-10-2026): las redacciones vecinas, que la
    # lista de frases de la décima dejaba pasar.
    @pytest.mark.parametrize("arg", DEFENSA_TOTAL_QUE_CUADRA + DEFENSA_TOTAL_QUE_NO_SE_LEE)
    def test_las_redacciones_vecinas_tampoco_se_parten(self, arg: str):
        assert _particion_por_dosis(GLOSA, arg, 1980000.0) is None

    @pytest.mark.parametrize("arg", DEFENSA_TOTAL_DE_14_DOSIS)
    def test_la_posologia_de_la_cl0101_tampoco_se_parte(self, arg: str):
        assert _particion_por_dosis(GLOSA_14, arg, 420000.0) is None


class TestLaParcialVerdaderaSigueParitiendo:
    """La partición del 01-09 se queda: una sola cifra de dosis probadas, menor
    que las facturadas, dicha como total y no como posología."""

    @pytest.mark.parametrize(
        "arg",
        [
            pytest.param(ARG, id="la-de-la-prueba-4"),
            pytest.param(
                "EL KARDEX DE ENFERMERÍA REGISTRA 15 DOSIS ADMINISTRADAS DE LAS 18 FACTURADAS.",
                id="de-las-18-facturadas",
            ),
            pytest.param(
                "SE EVIDENCIAN 15 DOSIS ADMINISTRADAS Y 3 DOSIS SIN REGISTRO EN EL KARDEX.",
                id="y-las-que-faltan",
            ),
            pytest.param(
                "EL KARDEX DETALLA (15) DOSIS ADMINISTRADAS Y REGISTRADAS, CADA UNA CON HORA Y "
                "FIRMA. LAS 15 DOSIS REGISTRADAS CONSTAN EN EL FOLIO 4.",
                id="la-misma-cifra-dos-veces",
            ),
            pytest.param(
                "EL KARDEX DETALLA 15 DOSIS ADMINISTRADAS Y REGISTRADAS EN LA HOJA DE CONTROL "
                "DIARIO DE MEDICAMENTOS.",
                id="hoja-de-control-diario",
            ),
            pytest.param(
                "EL KARDEX DETALLA 15 DOSIS ADMINISTRADAS ENTRE EL 2 Y EL 7 DE AGOSTO, CON HORA "
                "Y FIRMA EN CADA APLICACIÓN.",
                id="fechas-y-cada-aplicacion",
            ),
            pytest.param(
                "SE EVIDENCIAN 15 DOSIS ADMINISTRADAS EN HOSPITALIZACIÓN Y 3 DOSIS NO "
                "REGISTRADAS EN URGENCIAS.",
                id="las-que-faltan-en-otro-servicio",
            ),
            *PARCIAL_VERDADERA_DE_LA_UNDECIMA,
        ],
    )
    def test_sigue_partiendo_15_de_18(self, arg: str):
        p = _particion_por_dosis(GLOSA, arg, 1980000.0)
        assert p is not None
        assert (p["soportadas"], p["facturadas"], p["valor_sin_registro"]) == (15, 18, 330000)

    @pytest.mark.parametrize("arg", [ARG, *PARCIAL_VERDADERA_DE_LA_UNDECIMA])
    def test_la_parcial_verdadera_no_queda_en_duda(self, arg: str):
        """Parte (y frena con la cifra): no es el aviso de duda."""
        assert glosa_service._dosis_en_duda(GLOSA, arg) is None


# ── Undécima revisión en contra (20-10-2026) ────────────────────────────────
# La décima arregló la defensa total con una lista de frases: cualquier
# redacción vecina se colaba («DIECISÉIS (16) EN HOSPITALIZACIÓN», «LAS 16
# RESTANTES», «EN CADA UNO DE LOS SEIS (6) DÍAS», «C/12 H»), y de paso varias
# parciales verdaderas dejaron de partir y salían LISTO con RE9901 sin aviso.
#
# Ahora la lectura tiene tres salidas, no dos:
# - se parte: una sola cifra de dosis probadas, dicha como total y sin nada más
#   en su oración que la contradiga (lo que falta, si se nombra, cuadra);
# - no se parte, sin aviso: las cifras del propio escrito suman o multiplican
#   exactamente las facturadas (2 + 16, 3 × 6 días), o la cifra es una
#   frecuencia («1 DOSIS CADA 24 HORAS») que no cuenta dosis;
# - duda: todo lo demás. Sin plata, sin RE9801 y NO LISTO, con un aviso que dice
#   qué cifra nombra el escrito frente a las facturadas.


class TestLaDefensaTotalQueCuadraNoDejaDuda:
    """Sale LISTO con RE9901: el escrito mismo explica las 18 (o las 14)."""

    @pytest.mark.parametrize("arg", DEFENSA_TOTAL_QUE_CUADRA)
    def test_sin_particion_y_sin_aviso(self, arg: str):
        assert glosa_service._dosis_en_duda(GLOSA, arg) is None

    @pytest.mark.parametrize("arg", DEFENSA_TOTAL_DE_14_DOSIS)
    def test_la_cl0101_sin_particion_y_sin_aviso(self, arg: str):
        assert glosa_service._dosis_en_duda(GLOSA_14, arg) is None


class TestLoQueNoSeLeeQuedaEnDuda:
    """Ni parte ni sale LISTO callado: NO LISTO, sin plata, con la cifra."""

    @pytest.mark.parametrize("arg,cifra", DUDAS)
    def test_queda_en_duda_con_la_cifra_que_nombra(self, arg: str, cifra: int):
        assert _particion_por_dosis(GLOSA, arg, 1980000.0) is None
        d = glosa_service._dosis_en_duda(GLOSA, arg)
        assert d is not None
        assert (d["facturadas"], d["cifra"]) == (18, cifra)

    def test_sin_dosis_en_la_glosa_no_hay_duda(self):
        g = "SO0102 FALTA LA EPICRISIS DEL EGRESO. SE GLOSA EL TOTAL."
        assert glosa_service._dosis_en_duda(g, "SE EVIDENCIAN 15 DOSIS ADMINISTRADAS.") is None

    def test_sin_cifras_en_el_escrito_no_hay_duda(self):
        arg = "EL KARDEX ACREDITA LA ADMINISTRACIÓN DEL MEDICAMENTO."
        assert glosa_service._dosis_en_duda(GLOSA, arg) is None

    def test_textos_vacios_no_rompen(self):
        assert glosa_service._dosis_en_duda("", ARG) is None
        assert glosa_service._dosis_en_duda(GLOSA, "") is None
