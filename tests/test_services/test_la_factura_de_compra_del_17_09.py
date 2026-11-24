"""La glosa del Dispensario por «factura de compra» la contesta el motor con el texto del 17-09.

GL-4675, 29-09-2026. HUS0000541440, SO4201, la microguía FMQ6276 por
$6.390.700. La entidad escribió:

    «SE OBJETA MATERIAL DE PROCEDIMIENTO NO SE EVIDENCIA FRA DE COMPRA Y
     COTIZACION AVALADA POR SANIDAD MILITAR PARA SU RESPECTIVO COBRO.»

El texto que gana esa glosa existía desde el 17-09 en el bot
RESPONDER_OSTEOSINTESIS: la factura de compra no es un soporte exigible
(Anexo Técnico 1 de la Resolución 1885 de 2024 y art. 21 del Decreto 4747 de
2007), y en un FMO del Anexo No. 9, además, el precio de la Resolución 100 de
2026. Yesid decidió el 28-09 que esta glosa se contesta con él. El motor de la
pantalla no lo tenía: escribió la IA, que dijo que la factura de compra y la
cotización «HAN SIDO ENTREGADOS EN LOS CATORCE SOPORTES LISTADOS», y salió con
81 % ENVIAR. Yesid: «no salió lo que ya le había pasado».

Los textos de la entidad son los de la pantalla. No llevan datos del paciente.
"""

from __future__ import annotations

import csv
import os
from datetime import date, datetime

import pytest

from app.services import factura_de_compra as fdc

# ── El renglón, como lo arma la caja de conceptos ─────────────────────
# El valor lo escribe Intl.NumberFormat('es-CO'): «$» + espacio duro.
OBS_SANIDAD = (
    "SE OBJETA MATERIAL DE PROCEDIMIENTO NO SE EVIDENCIA FRA DE COMPRA Y COTIZACION "
    "AVALADA POR SANIDAD MILITAR PARA SU RESPECTIVO COBRO."
)
SO4201 = "SO4201 - Existe ausencia total, parcial o inconsistencia de la lista de precios - "
GL4675 = (
    SO4201 + 'CUPS FMQ6276 - MICROGUÍA CON PUNTA 0,10 - 14 REGULAR 0.014" X 200 CM - '
    "Valor objetado: $ 6.390.700 - " + OBS_SANIDAD
)
COIL = (
    SO4201 + "CUPS FMQ6476 - COIL MODELO TARGET 360 ULTRA 2MM HASTA5MM X 3CMHASTA15XCM - "
    "SOFT 2MM HASTA14MM X 4CMHASTA30CM - ESTÁNDAR 11MM HASTA15MM X 30CM HASTA40CM-NANO "
    "1MM HASTA 4MM X 1CM HASTA 15 CM - Valor objetado: $ 6.898.700 - " + OBS_SANIDAD
)
SO0601 = (
    "SO0601 - Existe ausencia total, parcial o inconsistencia en los soportes de cobro que "
    "evidencian los dispositivos médicos empleados en procedimientos quirúrgicos ó "
    "intervencionistas que sean motivo de cobro adicional - "
)
FMO01718 = (
    SO0601 + "CUPS FMO01718 - PUNTA DE RADIOFRECUENCIA - Valor objetado: $ 1.334.800 - "
    "SE GLOSA EL 25 PORCIENTO DISPOSITIVO MEDICO  NO SOPORTADO CON FACTURA DE COMPRA"
)
FMQ5120 = (
    SO4201 + "CUPS FMQ5120 - RECARGA LINEAL CORTANTE X 75/80MM PARA VARIOS TIPOS DE TEJIDO "
    "REF SR75 - Valor objetado: $ 695.760 - SE OBJETA INSUMO MEDICOQUIRURGICO SIN "
    "SOPORTE DE FACTURA DE COMPRA NO RECONOCIBLE CON SOBRECOSTO EN ATENCION SIN CONTRATO "
    "SIN AUTORIZACION PARA EL VALOR FACTURADO  SE OBJETA EL 30% DE SU PRECIO FACTURADO"
)

ART_21 = (
    "LA ENTIDAD RESPONSABLE DEL PAGO NO PODRÁ EXIGIR SOPORTES ADICIONALES A LOS DEFINIDOS "
    "PARA EL EFECTO POR EL MINISTERIO DE LA PROTECCIÓN SOCIAL"
)

# Los 14 soportes que el índice del servidor tiene para la HUS0000541440
# (la relación de soportes de la pantalla de la GL-4675).
SOPORTES_541440 = [
    ("factura_electronica", "FEV_900006037_HUS541440.pdf"),
    ("historia_clinica", "HEV_900006037_HUS541440.pdf"),
    ("rips", "RIPS_900006037_HUS541440.json"),
    ("comprobante_recibido_cobro", "CRC_900006037_HUS541440.pdf"),
    ("xml_cufe", "XML_900006037_HUS541440.xml"),
    ("cuv", "CUV_900006037_HUS541440.json"),
    ("otro", "DQX_900006037_HUS541440.pdf"),
    ("epicrisis", "EPI_900006037_HUS541440.pdf"),
    ("hoja_administracion_medicamentos", "HAM_900006037_HUS541440.pdf"),
    ("hoja_atencion_urgencias", "HAU_900006037_HUS541440.pdf"),
    ("otros_procedimientos", "OPF_900006037_HUS541440.pdf"),
    ("pde", "PDE_900006037_HUS541440.pdf"),
    ("pdx", "PDX_900006037_HUS541440.pdf"),
    ("otro", "RAN_900006037_HUS541440.pdf"),
]


class _Indice:
    def __init__(self, soportes=None):
        self.soportes = SOPORTES_541440 if soportes is None else soportes

    def lookup(self, numero_factura):
        return [{"tipo": t, "nombre_archivo": n} for t, n in self.soportes]

    def stats(self):
        return {}


@pytest.fixture
def indice(monkeypatch):
    import app.services.soportes_autodiscovery_service as sas

    idx = _Indice()
    monkeypatch.setattr(sas, "get_indexer", lambda: idx)
    return idx


# ── El renglón de la caja ─────────────────────────────────────────────
class TestElRenglonDeLaCaja:
    def test_el_servicio_con_guiones_adentro_sale_entero(self):
        r = fdc.renglon_de_la_caja(GL4675)
        assert r == {
            "causal": "SO4201",
            "codigo": "FMQ6276",
            "descripcion": 'MICROGUÍA CON PUNTA 0,10 - 14 REGULAR 0.014" X 200 CM',
            "observacion": OBS_SANIDAD.rstrip("."),
            "objetado": 6_390_700,
        }

    def test_el_coil_con_cuatro_guiones_tambien(self):
        r = fdc.renglon_de_la_caja(COIL)
        assert r["codigo"] == "FMQ6476"
        assert r["descripcion"].startswith("COIL MODELO TARGET 360")
        assert r["descripcion"].endswith("NANO 1MM HASTA 4MM X 1CM HASTA 15 CM")
        assert r["objetado"] == 6_898_700

    def test_un_texto_pegado_a_mano_no_se_parte(self):
        """Sin el orden de la caja no se sabe qué es el servicio: no se adivina."""
        assert fdc.renglon_de_la_caja("SO4201 NO SE EVIDENCIA FRA DE COMPRA") is None
        assert fdc.renglon_de_la_caja("") is None


# ── Lo que el motor escribe ───────────────────────────────────────────
class TestLaMicroguiaDeLaGL4675:
    def _r(self):
        return fdc.respuesta_para_el_motor(GL4675, date(2026, 7, 10), "HUS0000541440")

    def test_sale_el_texto_del_17_09(self, indice):
        r = self._r()
        assert r["tipo"] == "FUERA DEL ANEXO"
        arg = r["argumento"]
        assert arg.startswith("SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA.")
        assert 'MICROGUÍA CON PUNTA 0,10 - 14 REGULAR 0.014" X 200 CM (FMQ6276)' in arg
        assert "EL NUMERAL 2.8 DEL LISTADO DE SOPORTES DE COBRO" in arg
        assert "RESOLUCIÓN 1885 DE 2024" in arg
        assert "EL ARTÍCULO 21 DEL DECRETO 4747 DE 2007 DISPONE QUE «" + ART_21 + "»" in arg
        assert "[ANEXAR EL ACTO ADMINISTRATIVO DEL ÁREA DE COSTOS" in arg
        assert arg.endswith("SE SOLICITA LA CONCILIACIÓN Y EL PAGO DE $6.390.700 RETENIDOS.")

    def test_contesta_tambien_la_cotizacion(self, indice):
        """La entidad pidió las dos cosas; el escrito del 17-09 nombraba una."""
        arg = self._r()["argumento"]
        assert (
            "SOPORTADO CON LA FACTURA DE COMPRA DEL PROVEEDOR NI CON UNA COTIZACIÓN AVALADA." in arg
        )
        assert "NI LA FACTURA DE COMPRA DEL PROVEEDOR NI LA COTIZACIÓN FIGURAN ENTRE ELLOS" in arg

    def test_la_microguia_no_se_ampara_en_el_anexo_09(self, indice):
        """No es osteosíntesis: la entidad tiene el anexo desde marzo y le basta abrirlo."""
        arg = self._r()["argumento"].upper()
        assert "ANEXO NO. 9" not in arg
        assert "RESOLUCIÓN NO. 100" not in arg
        assert "OSTEOSÍNTESIS" not in arg

    def test_lo_que_falta_para_radicar_esta_dicho(self, indice):
        r = self._r()
        faltan = " ".join(r["faltan"])
        assert "Costos" in faltan and "corchete" in faltan
        assert "descripción quirúrgica registra el dispositivo" in faltan
        # El expediente sí tiene la DQX y la epicrisis que nombra el escrito.
        assert "no está" not in faltan
        assert r["confirmar"] == []

    def test_el_panel_deja_de_pedir_lo_que_el_escrito_contesta(self, indice):
        assert self._r()["no_exigibles"] == [
            fdc.NO_EXIGIBLE_FACTURA,
            fdc.NO_EXIGIBLE_COTIZACION,
        ]

    def test_sin_la_descripcion_quirurgica_en_el_expediente_lo_dice(self, indice):
        indice.soportes = [s for s in SOPORTES_541440 if not s[1].startswith("DQX_")]
        faltan = " ".join(self._r()["faltan"])
        assert "no está la descripción quirúrgica" in faltan

    def test_sin_indice_no_afirma_que_esten(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas

        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([]))
        faltan = " ".join(self._r()["faltan"])
        assert "No se pudo consultar el expediente" in faltan


class TestElTextoSeSostiene:
    """Lo que el escrito afirma de la norma, contra la fuente que tiene el motor."""

    def test_ni_la_factura_de_compra_ni_la_cotizacion_estan_en_el_anexo(self):
        from app.services.anexos_soportes import anexo_cargado, todos_los_soportes_del_anexo

        assert anexo_cargado()
        for doc in todos_los_soportes_del_anexo():
            assert "compra" not in doc.lower(), doc
            assert "cotiz" not in doc.lower(), doc

    def test_la_lista_que_cita_existe_con_ese_nombre(self):
        from app.services.anexos_soportes import soportes_exigidos

        lista = soportes_exigidos("Servicios de internación o procedimientos quirúrgicos")
        assert lista, "el escrito cita entre comillas el nombre de esta lista"
        # La lista de precios sí es exigible: por eso el FMQ queda NO LISTO.
        assert any("lista de precios" in x.lower() for x in lista)

    def test_el_articulo_21_va_literal(self):
        from app.services.normativa_completa import DECRETOS

        texto = DECRETOS["DECRETO 4747 DE 2007"]["articulos"]["21"]["texto"]
        assert ART_21 in texto.upper()


# ── Osteosíntesis del Anexo No. 9: con su resolución y todo ───────────
class TestElMaterialDeOsteosintesis:
    def test_sale_con_la_resolucion_100_y_el_argumento_de_la_factura(self, indice):
        r = fdc.respuesta_para_el_motor(FMO01718, "2026-08-11", "HUS0000548636")
        assert r["tipo"] == "TARIFA LISTADA"
        arg = r["argumento"]
        assert "EL VALOR FACTURADO, $5.339.200, ES EXACTAMENTE EL PRECIO" in arg
        assert "RESOLUCIÓN NO. 100 DEL 6 DE MARZO DE 2026" in arg.upper()
        assert "10 DE MARZO DE 2026" in arg
        assert "EL NUMERAL 2.8 DEL LISTADO DE SOPORTES DE COBRO" in arg
        assert ART_21 in arg
        assert "ARTÍCULO 87 DEL DECRETO 2423 DE 1996" in arg
        assert r["faltan"] == [] and r["confirmar"] == []

    def test_con_dos_unidades_no_se_afirma_exactamente(self, indice):
        """$174.500 son 25 % de DOS tornillos: «EXACTAMENTE EL PRECIO» ya no es cierto."""
        dos = FMO01718.replace(
            "FMO01718 - PUNTA DE RADIOFRECUENCIA", "FMO00487 - TORNILLO"
        ).replace("1.334.800", "174.500")
        r = fdc.respuesta_para_el_motor(dos, "2026-08-11", None)
        assert r["tipo"] == "TARIFA LISTADA"
        assert r["confirmar"] and "cantidad" in r["confirmar"][0]

    def test_sin_porcentaje_el_valor_tiene_que_ser_el_del_anexo(self, indice):
        entero = FMO01718.replace("SE GLOSA EL 25 PORCIENTO", "SE GLOSA")
        r = fdc.respuesta_para_el_motor(entero, "2026-08-11", None)
        assert r["confirmar"] and "no es el precio del anexo" in r["confirmar"][0]


class TestSinContrato:
    def test_un_fmq_lleva_ademas_el_parrafo_de_cartera(self, indice):
        from app.services import acuerdo_de_voluntades

        arg = fdc.respuesta_para_el_motor(FMQ5120, "2026-08-11", None)["argumento"]
        assert arg.endswith(acuerdo_de_voluntades.TEXTO.upper())

    def test_sin_un_contrato_conocido_no_va(self, indice):
        """24-11-2026 — decisión de Yesid (UISALUD): el párrafo de Cartera sale solo
        si la malla o coordinación tienen un contrato con la entidad."""
        from app.services import acuerdo_de_voluntades

        uis = fdc.respuesta_para_el_motor(
            FMQ5120, "2026-08-11", None, eps="UNIVERSIDAD INDUSTRIAL DE SANTANDER UISALUD"
        )["argumento"]
        assert "ADICIONES PRESUPUESTALES" not in uis
        dispensario = fdc.respuesta_para_el_motor(
            FMQ5120, "2026-08-11", None, eps="DISPENSARIO MEDICO"
        )["argumento"]
        assert dispensario.endswith(acuerdo_de_voluntades.TEXTO.upper())

    def test_el_material_del_anexo_no(self, indice):
        """Excepción del área: la osteosíntesis se defiende con el precio."""
        con = FMO01718 + " SIN CONTRATO"
        arg = fdc.respuesta_para_el_motor(con, "2026-08-11", None)["argumento"]
        assert "ACUERDO DE VOLUNTADES" not in arg


class TestCuandoNoLeToca:
    def test_sin_factura_de_compra_en_la_observacion(self):
        otra = GL4675.replace(OBS_SANIDAD, "SE OBJETA AUSENCIA DE LISTA DE PRECIOS.")
        assert fdc.respuesta_para_el_motor(otra, "2026-07-10") is None

    def test_si_la_nombra_pero_no_la_echa_de_menos(self):
        """El escrito diría «por no encontrarlo soportado con la factura de compra»."""
        for obs in (
            "SE ANEXA FACTURA DE COMPRA PERO EL VALOR FACTURADO LA SUPERA.",
            "EL VALOR COBRADO SUPERA EL DE LA FACTURA DE COMPRA.",
            "NO SE EVIDENCIA AUTORIZACION. SE ADJUNTA FACTURA DE COMPRA.",
        ):
            assert fdc.respuesta_para_el_motor(GL4675.replace(OBS_SANIDAD, obs), None) is None, obs

    def test_la_cotizacion_solo_si_la_echa_de_menos(self, indice):
        obs = "SE ANEXA COTIZACION PERO NO SE EVIDENCIA FRA DE COMPRA."
        arg = fdc.respuesta_para_el_motor(GL4675.replace(OBS_SANIDAD, obs), None)["argumento"]
        assert "COTIZACIÓN AVALADA" not in arg
        assert "NI LA COTIZACIÓN" not in arg

    def test_una_causal_que_no_es_de_soportes(self):
        ta = GL4675.replace("SO4201 - ", "TA0201 - ")
        assert fdc.respuesta_para_el_motor(ta, "2026-07-10") is None

    def test_un_servicio_anterior_al_anexo_de_la_1885(self, indice):
        r = fdc.respuesta_para_el_motor(GL4675, date(2026, 3, 20))
        assert r["argumento"] == ""
        assert "Resolución 3047 de 2008" in r["nota"] and "antes de radicar" in r["nota"]

    def test_sin_fecha_se_usa(self, indice):
        """Las glosas de este contrato son de servicios de 2026; la fecha que falta se avisa aparte."""
        assert fdc.respuesta_para_el_motor(GL4675, None)["argumento"]


# ── Un solo texto: el bot y el motor ──────────────────────────────────
def test_el_bot_y_el_motor_escriben_con_el_mismo_texto():
    from tools.glosas_dispensario import respuestas_osteosintesis as bot

    assert bot.redactar is fdc.redactar
    assert bot.SOPORTES_QUIRURGICOS is fdc.SOPORTES_QUIRURGICOS


def test_el_bot_contesta_el_lote_del_17_09_como_antes():
    """Las 11 respuestas del lote de ese día, al carácter (sin cotización en ninguna)."""
    from tools.glosas_dispensario import respuestas_osteosintesis as bot

    fixture = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "fixtures",
        "glosas_dmbug_osteosintesis_16092026.tsv",
    )
    for fila in bot.leer_export(fixture):
        texto = bot.redactar(bot.clasificar(fila))
        assert "COTIZACIÓN AVALADA" not in texto
        assert "NI LA COTIZACIÓN" not in texto


def test_el_panel_nombra_lo_mismo_que_el_catalogo():
    from app.services.catalogo_glosas import soporte_que_el_motor_no_ve

    pide = soporte_que_el_motor_no_ve("SO4201")
    assert fdc.NO_EXIGIBLE_FACTURA in pide
    assert fdc.NO_EXIGIBLE_COTIZACION in pide


def test_la_dqx_cuenta_como_descripcion_quirurgica(indice):
    tipos = fdc.tipos_del_expediente("HUS0000541440")
    assert {"descripcion_quirurgica", "epicrisis"} <= tipos
    assert fdc.tipos_del_expediente("") is None


# ── El revisor de citas ───────────────────────────────────────────────
class TestElRevisorDeCitas:
    def test_el_nombre_de_la_lista_del_anexo_no_es_una_cita_inventada(self):
        from app.services.citation_verifier import verificar_citas

        texto = (
            "EL NUMERAL 2.8 DEL LISTADO DE SOPORTES DE COBRO DEL ANEXO TÉCNICO No. 1 DE LA "
            "RESOLUCIÓN 1885 DE 2024 —«SERVICIOS DE INTERNACIÓN O PROCEDIMIENTOS "
            "QUIRÚRGICOS»— ENUMERA DE MANERA TAXATIVA LOS SOPORTES DE COBRO EXIGIBLES."
        )
        issues = verificar_citas(texto, eps="DISPENSARIO MEDICO").get("issues") or []
        assert not [i for i in issues if i.get("tipo") == "CITA_LITERAL_FALSA"], issues

    def test_una_cita_armada_con_dos_renglones_del_anexo_cae(self):
        """Revisión del 29-09: pegados, dos renglones del anexo pasaban por una cita."""
        from app.services.citation_verifier import verificar_citas

        texto = (
            "LA RESOLUCIÓN 1885 DE 2024 DISPONE QUE «NO EXIGE: FACTURA DE VENTA EN SALUD, "
            "COPIA DE LA HOJA DE ATENCIÓN DE URGENCIAS O EPICRISIS, SEGÚN APLIQUE, NI "
            "SOPORTE ALGUNO PARA MATERIAL QUIRÚRGICO»."
        )
        issues = verificar_citas(texto, eps="DISPENSARIO MEDICO").get("issues") or []
        assert [i for i in issues if i.get("tipo") == "CITA_LITERAL_FALSA"]

    def test_una_cita_inventada_a_la_misma_resolucion_sigue_cayendo(self):
        from app.services.citation_verifier import verificar_citas

        texto = (
            "LA RESOLUCIÓN 1885 DE 2024 DISPONE QUE «LAS ENTIDADES RESPONSABLES DE PAGO "
            "DEBERÁN PAGAR TODA FACTURA EN UN PLAZO MÁXIMO DE TRES DÍAS HÁBILES»."
        )
        issues = verificar_citas(texto, eps="DISPENSARIO MEDICO").get("issues") or []
        assert [i for i in issues if i.get("tipo") == "CITA_LITERAL_FALSA"]


# ── La red que decía que había quitado la causal ──────────────────────
def test_sin_la_causal_en_el_cuerpo_la_red_no_toca_el_escrito():
    """La sangría del HTML hacía creer que se había quitado algo."""
    from app.services.glosa_service import _quitar_causal_propia_del_cuerpo

    html = (
        "<table>\n            <tr>\n                <td>SO4201</td>\n            </tr>\n"
        "</table>\n        <div>SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA.</div>"
    )
    assert _quitar_causal_propia_del_cuerpo(html, "SO4201") == html
    # Y la que de verdad está, se sigue quitando.
    assert "SO4201" not in _quitar_causal_propia_del_cuerpo(
        "EL PROCEDIMIENTO FACTURADO (código SO4201) SE PRESTÓ.", "SO4201"
    )


# ── El motor completo ─────────────────────────────────────────────────
async def _motor(
    monkeypatch,
    glosa: str,
    eps: str = "DISPENSARIO MEDICO",
    fecha=None,
    respuesta=None,
    sin_rips=False,
    **extra,
):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services.rips_fechas_atencion import FechasAtencion

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    # La fecha que la GL-4675 tomó del RIPS del expediente (10-07-2026).
    rips = FechasAtencion(
        factura="HUS0000541440",
        fecha_ingreso=fecha or datetime(2026, 7, 10),
        tipo_atencion="HOSPITALIZACION",
        archivo="RIPS_900006037_HUS541440.json",
    )
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None if sin_rips else rips)
    llamadas: list[str] = []

    # Lo que contestó la IA en la GL-4675, salvo que la prueba traiga otra cosa.
    texto_ia = respuesta or (
        "ESE HUS NO ACEPTA LA GLOSA. LA FRA DE COMPRA Y LA COTIZACIÓN HAN SIDO "
        "ENTREGADOS EN LOS CATORCE SOPORTES LISTADOS. SE SOLICITA EL LEVANTAMIENTO DE "
        "LA GLOSA."
    )

    async def fake(self, system, user, eps="", codigo="", **k):
        llamadas.append(system)
        return f"<paciente>N/A</paciente><argumento>{texto_ia}</argumento>", "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000541440",
        **extra,
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return resultado, llamadas


@pytest.mark.asyncio
async def test_el_motor_escribe_la_gl4675_sin_la_ia(monkeypatch):
    resultado, llamadas = await _motor(monkeypatch, GL4675)
    assert not llamadas, "la IA no tiene nada que escribir: el texto está aprobado"
    assert resultado.modelo_ia == "texto_fijo"
    dictamen = resultado.dictamen or ""
    assert "EL NUMERAL 2.8 DEL LISTADO DE SOPORTES DE COBRO" in dictamen
    assert ART_21 in dictamen
    # La cita del nombre de la lista sale como la escribió el 17-09.
    assert "—«SERVICIOS DE INTERNACIÓN O PROCEDIMIENTOS QUIRÚRGICOS»—" in dictamen
    assert "HAN SIDO ENTREGADOS" not in dictamen
    assert resultado.no_exigibles_contestados == [
        fdc.NO_EXIGIBLE_FACTURA,
        fdc.NO_EXIGIBLE_COTIZACION,
    ]


@pytest.mark.asyncio
async def test_la_gl4675_queda_no_lista_hasta_el_acto_de_costos(monkeypatch):
    """Sigue NO LISTO por el corchete [ANEXAR EL ACTO…] que el escrito lleva adentro.

    Desde el 07-10, que falte el acto de Costos es además un dato pendiente
    (`faltan_datos`), con su propia marca: antes salía como «Falta el soporte
    de la causal».
    """
    resultado, _ = await _motor(monkeypatch, GL4675)
    assert resultado.bloqueado_para_radicar
    assert "El escrito trae anotaciones del prompt o marcas sin llenar" in (
        resultado.motivos_bloqueo or []
    )
    assert "Falta un dato que necesita el texto de la factura de compra" in (
        resultado.faltan_datos or []
    )
    assert "⚠ FALTA UN DATO PARA EL TEXTO DE FACTURA DE COMPRA: No es material del Anexo 09" in (
        resultado.dictamen or ""
    )
    correcciones = resultado.correcciones or []
    assert any("texto del 17-09" in c and "sin la IA" in c for c in correcciones)
    assert any(c.startswith("OJO") and "antes de radicar" in c for c in correcciones)
    # Ya no dice que quitó una causal que el escrito nunca tuvo.
    assert not any("El escrito presentaba el código de la glosa" in c for c in correcciones)
    if resultado.confianza:
        assert resultado.confianza["recomendacion"] != "ENVIAR"
    if resultado.auto_pilot:
        assert not resultado.auto_pilot["auto_enviable"]


@pytest.mark.asyncio
async def test_lo_que_se_radica_lleva_el_texto_entero(monkeypatch):
    """La celda del Excel radicable (`excel_radicable._texto_para_la_entidad`).

    El corchete va a la vista a propósito: nadie lo radica sin verlo. (Que la
    celda también lleve los recuadros «⛔» de un escrito NO LISTO pasa con
    todos, no solo con este: está anotado en la bitácora.)
    """
    from app.services.excel_radicable import _texto_para_la_entidad

    resultado, _ = await _motor(monkeypatch, GL4675)
    texto = _texto_para_la_entidad(resultado.dictamen or "")
    assert "EL NUMERAL 2.8 DEL LISTADO DE SOPORTES DE COBRO" in texto
    assert ART_21 in texto
    assert "[ANEXAR EL ACTO ADMINISTRATIVO DEL ÁREA DE COSTOS" in texto


@pytest.mark.asyncio
async def test_la_osteosintesis_del_anexo_sale_lista(monkeypatch):
    resultado, llamadas = await _motor(monkeypatch, FMO01718, fecha=datetime(2026, 8, 11))
    assert not llamadas
    dictamen = resultado.dictamen or ""
    assert "RESOLUCIÓN NO. 100 DEL 6 DE MARZO DE 2026" in dictamen.upper()
    assert "EL NUMERAL 2.8 DEL LISTADO DE SOPORTES DE COBRO" in dictamen
    assert not resultado.bloqueado_para_radicar, resultado.motivos_bloqueo


@pytest.mark.asyncio
async def test_con_otra_cantidad_la_osteosintesis_queda_no_lista(monkeypatch):
    dos = FMO01718.replace("FMO01718 - PUNTA DE RADIOFRECUENCIA", "FMO00487 - TORNILLO").replace(
        "1.334.800", "174.500"
    )
    resultado, _ = await _motor(monkeypatch, dos, fecha=datetime(2026, 8, 11))
    assert resultado.bloqueado_para_radicar
    assert "El escrito da por cierto un dato que el motor no pudo confirmar" in (
        resultado.motivos_bloqueo or []
    )


@pytest.mark.asyncio
async def test_otra_entidad_tambien_lleva_el_texto(monkeypatch):
    """La decisión del 28-09 era para el Dispensario. Yesid, 03-11-2026: «en las
    glosas de todas las entidades no solo de una»."""
    resultado, llamadas = await _motor(monkeypatch, GL4675, eps="NUEVA EPS")
    assert not llamadas
    assert resultado.modelo_ia == "texto_fijo"
    assert resultado.no_exigibles_contestados == [
        fdc.NO_EXIGIBLE_FACTURA,
        fdc.NO_EXIGIBLE_COTIZACION,
    ]


@pytest.mark.asyncio
async def test_una_aceptacion_no_usa_el_texto(monkeypatch):
    resultado, _ = await _motor(monkeypatch, GL4675, modo_respuesta="aceptar_total")
    assert "EL NUMERAL 2.8" not in (resultado.dictamen or "")
    assert resultado.no_exigibles_contestados is None


@pytest.mark.asyncio
async def test_una_extemporanea_no_usa_el_texto(monkeypatch):
    resultado, _ = await _motor(
        monkeypatch,
        GL4675,
        fecha_radicacion=date(2026, 5, 4),
        fecha_recepcion=date(2026, 8, 20),
    )
    assert "EL NUMERAL 2.8" not in (resultado.dictamen or "")


@pytest.mark.asyncio
async def test_antes_de_abril_de_2026_lo_dice_y_escribe_la_ia(monkeypatch):
    resultado, llamadas = await _motor(monkeypatch, GL4675, fecha=datetime(2026, 3, 16))
    assert llamadas
    assert any("Resolución 3047 de 2008" in c for c in resultado.correcciones or [])


# ── El panel de soportes ──────────────────────────────────────────────
def test_el_panel_ya_no_pide_lo_que_el_escrito_contesta(indice):
    from app.api.routers.analizar import _evidencia_de_los_soportes

    ev = _evidencia_de_los_soportes(
        None,
        "HUS0000541440",
        "SO4201",
        None,
        no_exigibles=[fdc.NO_EXIGIBLE_FACTURA, fdc.NO_EXIGIBLE_COTIZACION],
    )
    assert ev["pide_y_no_lo_veo"] == ["la lista de precios pactada (anexo tarifario del contrato)"]
    assert ev["no_exigibles_contestados"] == [fdc.NO_EXIGIBLE_FACTURA, fdc.NO_EXIGIBLE_COTIZACION]
    # Sin el texto del 17-09, el panel pide los tres como antes.
    ev = _evidencia_de_los_soportes(None, "HUS0000541440", "SO4201", None)
    assert len(ev["pide_y_no_lo_veo"]) == 3
    assert ev["no_exigibles_contestados"] == []


def _leer_fixture_tsv():
    ruta = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "fixtures",
        "glosas_dmbug_osteosintesis_16092026.tsv",
    )
    with open(ruta, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def test_las_observaciones_del_17_09_piden_la_factura_de_compra():
    """Las nueve del lote que no son de patología: el motor las toma igual que el bot."""
    piden = [
        f["ListadoConceptos.ServicioProductoFactura.Codigo"]
        for f in _leer_fixture_tsv()
        if fdc.pide_factura_de_compra(f["ListadoConceptos.Observaciones"])
    ]
    assert len(piden) == 9, piden


@pytest.mark.asyncio
async def test_con_un_camino_forzado_gana_el_forzado_y_no_se_anota_el_17_09(monkeypatch):
    """Los casos F, I, L, M, O deciden el dictamen por encima de las ramas de texto."""
    import app.services.glosa_service as gs

    forzado = {
        "arg": (
            "ESE HUS ACEPTA LA GLOSA POR ERROR EN LA FACTURA. REVISADO EL RENGLÓN OBJETADO, "
            "EL VALOR FACTURADO NO CORRESPONDE A LO PRESTADO Y SE RECONOCE EL AJUSTE EN LOS "
            "TÉRMINOS DEL MANUAL ÚNICO DE GLOSAS, DEVOLUCIONES Y RESPUESTAS."
        ),
        "tipo": "ACEPTADA_ERROR_FACTURA",
        "cod": "RE9702",
        "desc": "GLOSA ACEPTADA AL 100% POR EL PRESTADOR",
        "nota": "prueba",
    }
    monkeypatch.setattr(gs._rcf, "dictamen_forzado_por_contradiccion", lambda *a, **k: forzado)
    resultado, _ = await _motor(monkeypatch, GL4675)
    assert "EL NUMERAL 2.8" not in (resultado.dictamen or "")
    assert not any("texto del 17-09" in c for c in resultado.correcciones or [])
    assert resultado.no_exigibles_contestados is None


# ── Lo que encontró la revisión independiente del 29-09 ───────────────
class TestLaNegacionTieneQueCaerSobreLaFactura:
    @pytest.mark.parametrize(
        "obs",
        [
            "SE GLOSA EL 25 PORCIENTO, NO SE EVIDENCIA AUTORIZACION, SE ADJUNTA FACTURA DE COMPRA",
            "SIN AUTORIZACION, VALOR SUPERIOR A LA FACTURA DE COMPRA",
            "SIN IVA SUPERA LA FACTURA DE COMPRA ADJUNTA",
            "FALTA FIRMA EN LA FACTURA DE COMPRA APORTADA",
        ],
    )
    def test_si_niega_otra_cosa_no_toca(self, obs):
        assert not fdc.pide_factura_de_compra(obs)
        assert (
            fdc.respuesta_para_el_motor(
                FMO01718.replace(FMO01718[FMO01718.index("SE GLOSA") :], obs), None
            )
            is None
        )

    @pytest.mark.parametrize(
        "obs",
        [
            "SE OBJETA MATERIAL DE PROCEDIMIENTO NO SE EVIDENCIA FRA DE COMPRA Y COTIZACION",
            "SE GLOSA EL 25 PORCIENTO DISPOSITIVO MEDICO  NO SOPORTADO CON FACTURA DE COMPRA",
            "SE OBJETA INSUMO MEDICOQUIRURGICO SIN SOPORTE DE FACTURA DE COMPRA NO RECONOCIBLE",
            "NO SE EVIDENCIA SOPORTE DE LA FACTURA DE COMPRA",
            "FALTA LA FACTURA DE COMPRA DEL MATERIAL",
        ],
    )
    def test_las_formas_reales_siguen_tocando(self, obs):
        assert fdc.pide_factura_de_compra(obs)

    def test_la_cotizacion_adjunta_no_se_nombra(self):
        assert not fdc.pide_cotizacion("SIN FACTURA DE COMPRA, SE ADJUNTA COTIZACION")
        assert fdc.pide_cotizacion("NO SE EVIDENCIA LA FACTURA DE COMPRA NI LA COTIZACION")


class TestLoQueElTextoNoContesta:
    def test_la_autorizacion_y_la_orden_medica(self):
        obs = (
            "SE GLOSA EL 25 PORCIENTO NO SOPORTADO CON FACTURA DE COMPRA. ADEMAS NO SE "
            "EVIDENCIA AUTORIZACION DEL PROCEDIMIENTO NI ORDEN MEDICA"
        )
        assert fdc.lo_que_el_texto_no_contesta(obs) == [
            "NO SE EVIDENCIA AUTORIZACION DEL PROCEDIMIENTO",
            "ORDEN MEDICA",
        ]

    def test_sin_contrato_lo_contesta_el_texto_si_lleva_su_respuesta(self):
        obs = "SIN SOPORTE DE FACTURA DE COMPRA SIN CONTRATO"
        assert fdc.lo_que_el_texto_no_contesta(obs, contesta_el_contrato=True) == []
        assert fdc.lo_que_el_texto_no_contesta(obs) == ["SIN CONTRATO"]

    def test_lo_de_la_gl4675_esta_contestado(self):
        assert fdc.lo_que_el_texto_no_contesta(OBS_SANIDAD) == []


class TestElPorcentaje:
    def test_con_decimales_no_se_lee_como_entero(self):
        assert (
            fdc.porcentaje_objetado("SE GLOSA EL 12,5% NO SOPORTADO CON FACTURA DE COMPRA") is None
        )

    def test_con_dos_porcentajes_no_se_escoge_uno(self):
        obs = "SE RECONOCE EL 75% Y SE GLOSA EL 25% POR NO SOPORTADO CON FACTURA DE COMPRA"
        assert fdc.porcentaje_objetado(obs) is None

    def test_el_escrito_no_dice_el_valor_entero(self, indice):
        glosa = FMO01718.replace("SE GLOSA EL 25 PORCIENTO", "SE GLOSA EL 12,5%")
        r = fdc.respuesta_para_el_motor(glosa, date(2026, 8, 11))
        assert "OBJETA UNA PARTE DEL VALOR DE" in r["argumento"]
        assert r["confirmar"] and "porcentaje que el motor no pudo leer" in r["confirmar"][0]


class TestLaFechaDelServicio:
    def test_la_radicacion_anterior_a_abril_descarta(self, indice):
        r = fdc.respuesta_para_el_motor(GL4675, None, fecha_limite=date(2026, 3, 30))
        assert r["argumento"] == "" and "la factura se radicó el 30-03-2026" in r["nota"]

    def test_la_radicacion_posterior_no_afirma_nada(self, indice):
        """Radicada en mayo, el servicio pudo ser de marzo: no se sabe, se pide confirmar.

        Va en `confirmar` (NO LISTO), no en `faltan`: si el servicio es de antes
        del 01-04-2026 el texto cita una norma que no regía (revisión del 08-10).
        """
        r = fdc.respuesta_para_el_motor(GL4675, None, fecha_limite=date(2026, 5, 4))
        assert r["argumento"]
        assert any("No se sabe la fecha del servicio" in x for x in r["confirmar"])
        assert not any("No se sabe la fecha del servicio" in x for x in r["faltan"])


@pytest.mark.asyncio
async def test_si_niega_la_autorizacion_y_anexa_la_factura_escribe_la_ia(monkeypatch):
    glosa = FMO01718.replace(
        "SE GLOSA EL 25 PORCIENTO DISPOSITIVO MEDICO  NO SOPORTADO CON FACTURA DE COMPRA",
        "SE GLOSA EL 25 PORCIENTO, NO SE EVIDENCIA AUTORIZACION, SE ADJUNTA FACTURA DE COMPRA",
    )
    resultado, llamadas = await _motor(monkeypatch, glosa, fecha=datetime(2026, 8, 11))
    assert llamadas
    assert resultado.modelo_ia != "texto_fijo"


@pytest.mark.asyncio
async def test_si_objeta_ademas_otra_cosa_queda_no_listo(monkeypatch):
    glosa = FMO01718 + ". ADEMAS NO SE EVIDENCIA AUTORIZACION DEL PROCEDIMIENTO NI ORDEN MEDICA"
    resultado, llamadas = await _motor(monkeypatch, glosa, fecha=datetime(2026, 8, 11))
    assert not llamadas and resultado.modelo_ia == "texto_fijo"
    assert resultado.bloqueado_para_radicar
    assert "Responde a otra cosa: no contesta lo que la entidad objeta" in (
        resultado.motivos_bloqueo or []
    )
    dictamen = (resultado.dictamen or "").upper()
    assert "«NO SE EVIDENCIA AUTORIZACION DEL PROCEDIMIENTO»" in dictamen
    assert "«ORDEN MEDICA»" in dictamen


@pytest.mark.asyncio
async def test_con_fechas_en_el_formulario_manda_la_del_rips(monkeypatch):
    """Radicada el 06-04 y recibida el 20-04, pero atendida el 16-03."""
    resultado, llamadas = await _motor(
        monkeypatch,
        FMO01718,
        fecha=datetime(2026, 3, 16),
        fecha_radicacion=date(2026, 4, 6),
        fecha_recepcion=date(2026, 4, 20),
    )
    assert llamadas, "el anexo de la 1885 no regía el 16-03: escribe la IA"
    assert any("el servicio es del 16-03-2026" in c for c in resultado.correcciones or [])


@pytest.mark.asyncio
async def test_sin_ninguna_fecha_sale_pero_no_listo(monkeypatch):
    """Ni el formulario ni el RIPS: el texto sale, y la fecha se confirma antes.

    El 07-10 se pasó a «dato que falta» y la revisión del 08-10 lo devolvió:
    sin la fecha no se sabe si regía el Anexo Técnico 1 de la 1885, y el texto
    lo afirma. Es algo que puede volver falso el escrito, no solo un dato.
    """
    resultado, llamadas = await _motor(monkeypatch, FMO01718, sin_rips=True)
    assert not llamadas and resultado.modelo_ia == "texto_fijo"
    assert resultado.bloqueado_para_radicar
    assert "El escrito da por cierto un dato que el motor no pudo confirmar" in (
        resultado.motivos_bloqueo or []
    )
    assert "No se sabe la fecha del servicio" in (resultado.dictamen or "")


@pytest.mark.asyncio
async def test_antes_de_abril_con_camino_forzado_no_dice_que_escribio_la_ia(monkeypatch):
    import app.services.glosa_service as gs

    forzado = {
        "arg": (
            "ESE HUS ACEPTA LA GLOSA POR ERROR EN LA FACTURA. REVISADO EL RENGLÓN OBJETADO, "
            "EL VALOR FACTURADO NO CORRESPONDE A LO PRESTADO Y SE RECONOCE EL AJUSTE EN LOS "
            "TÉRMINOS DEL MANUAL ÚNICO DE GLOSAS, DEVOLUCIONES Y RESPUESTAS."
        ),
        "tipo": "ACEPTADA_ERROR_FACTURA",
        "cod": "RE9702",
        "desc": "GLOSA ACEPTADA AL 100% POR EL PRESTADOR",
        "nota": "prueba",
    }
    monkeypatch.setattr(gs._rcf, "dictamen_forzado_por_contradiccion", lambda *a, **k: forzado)
    resultado, _ = await _motor(monkeypatch, GL4675, fecha=datetime(2026, 3, 16))
    assert not any("El escrito lo redactó la IA" in c for c in resultado.correcciones or [])


@pytest.mark.asyncio
async def test_si_el_modulo_falla_escribe_la_ia_y_queda_en_el_registro(monkeypatch, caplog):
    import logging

    import app.services.factura_de_compra as mod

    def _revienta(*a, **k):
        raise RuntimeError("prueba")

    monkeypatch.setattr(mod, "respuesta_para_el_motor", _revienta)
    with caplog.at_level(logging.WARNING, logger="motor_glosas"):
        resultado, llamadas = await _motor(monkeypatch, GL4675)
    assert llamadas
    assert any("[FACTURA-DE-COMPRA] no evaluada" in r.getMessage() for r in caplog.records)


# ── Lo que encontró la segunda revisión del 29-09 ─────────────────────
class TestLasFormasRealesDeEcharlaDeMenos:
    @pytest.mark.parametrize(
        "obs",
        [
            # Real, del Dispensario (tests/test_services/test_recepcion_service.py, FMQ2123).
            "SE GLOSA KIT DE VENTRICULOSTOMIA NO HAY FACTURA DE COMPRA",
            "SE OBJETA POR FALTA DE FACTURA DE COMPRA",
            "NO SE ANEXA LA RESPECTIVA FACTURA DE COMPRA",
            "NO SE EVIDENCIA EN LOS SOPORTES FACTURA DE COMPRA",
            "NO SE EVIDENCIA COTIZACION AVALADA POR SANIDAD MILITAR NI FRA DE COMPRA",
            "FACTURA DE COMPRA NO APORTADA",
            "NO SE EVIDENCIA CONTRATO NI FACTURA DE COMPRA",
            # Real, del Dispensario (HUS0000568235, 26-10-2026).
            "SE OBJETA MAOS SIN EVIDENCIA DE FACTURA DE COMPRA DE CASA COMERCIAL",
        ],
    )
    def test_disparan(self, obs):
        assert fdc.pide_factura_de_compra(obs), obs

    @pytest.mark.parametrize(
        "obs",
        [
            "NO SOPORTADO CON FACTURA DE COMPRA Y/O COTIZACION AVALADA",
            "NO SE EVIDENCIA FACTURA DE COMPRA, NI COTIZACION",
            "NO SE EVIDENCIA FACTURA DE COMPRA DEL PROVEEDOR NI COTIZACION",
            "NO SE EVIDENCIA FACTURA DE COMPRA, ASI COMO COTIZACION AVALADA",
            "NO SE EVIDENCIA COTIZACION AVALADA POR SANIDAD MILITAR NI FRA DE COMPRA",
        ],
    )
    def test_la_cotizacion_pegada_a_la_factura_se_nombra(self, obs):
        """Antes se callaba: el escrito no la nombraba y el recuadro la daba por contestada."""
        assert fdc.pide_cotizacion(obs), obs

    def test_la_busqueda_no_se_atasca(self):
        import time

        inicio = time.perf_counter()
        fdc.pide_factura_de_compra("NO SE EVIDENCIA " + "CON LA " * 80 + "X")
        fdc.pide_cotizacion("SIN " + "CON LA " * 80 + "X")
        assert time.perf_counter() - inicio < 0.5


class TestLoQueVaPegadoALaFactura:
    def test_ni_autorizacion(self):
        assert fdc.lo_que_el_texto_no_contesta(
            "NO SOPORTADO CON FACTURA DE COMPRA NI AUTORIZACION"
        ) == ["AUTORIZACION"]

    def test_con_comas(self):
        assert fdc.lo_que_el_texto_no_contesta(
            "NO SE EVIDENCIA FACTURA DE COMPRA, AUTORIZACION NI ORDEN MEDICA"
        ) == ["AUTORIZACION", "ORDEN MEDICA"]

    def test_lo_que_no_empieza_con_negacion(self):
        faltan = fdc.lo_que_el_texto_no_contesta(
            "NO SOPORTADO CON FACTURA DE COMPRA. CANTIDAD FACTURADA NO PERTINENTE"
        )
        assert faltan and "CANTIDAD" in faltan[0]

    @pytest.mark.parametrize(
        "obs",
        [
            "SIN EMBARGO NO SE EVIDENCIA FACTURA DE COMPRA",
            "SIN PERJUICIO DE LO ANTERIOR, NO SE EVIDENCIA FACTURA DE COMPRA",
            "SIN FACTURA DE COMPRA, SE ADJUNTA COTIZACION",
        ],
    )
    def test_lo_que_no_es_objecion_no_bloquea(self, obs):
        assert fdc.lo_que_el_texto_no_contesta(obs) == [], obs

    def test_el_contrato_sin_el_parrafo_de_cartera_no_se_da_por_contestado(self, indice):
        """«NO SE EVIDENCIA CONTRATO» no lo reconoce el párrafo de Cartera."""
        glosa = GL4675.replace(OBS_SANIDAD, "NO SE EVIDENCIA CONTRATO NI FACTURA DE COMPRA.")
        r = fdc.respuesta_para_el_motor(glosa, date(2026, 7, 10))
        assert r["no_contesta"] == ["NO SE EVIDENCIA CONTRATO"]


def test_el_rabo_de_demostrar_sigue_siendo_un_rabo():
    """«RAR» no es una extensión que haya que cuidar: es el final de DEMOSTRAR."""
    from app.services.glosa_service import _quitar_frase_mutilada

    texto = "SE APORTA EL SERVICIO.RAR LA PERTINENCIA DEL PROCEDIMIENTO. SE SOLICITA EL PAGO."
    assert ".RAR LA PERTINENCIA" not in _quitar_frase_mutilada(texto)


def test_el_valor_que_escribe_la_entidad_sin_los_dos_puntos_es_de_ella():
    """Tercera revisión: con «$» pero sin «:», es la entidad escribiendo su valor.

    La pantalla siempre pone «Valor objetado: $ N» con los dos puntos. Sin ellos,
    descartar la observación entera era perder lo que la entidad objeta.
    """
    from app.services.lo_que_pide_la_entidad import observacion_de_la_entidad

    propia = GL4675.replace(
        "PARA SU RESPECTIVO COBRO.", "PARA SU RESPECTIVO COBRO. VALOR OBJETADO $ 6.390.700"
    )
    obs, _ = observacion_de_la_entidad(propia)
    assert obs.endswith("VALOR OBJETADO $ 6.390.700")


@pytest.mark.asyncio
async def test_lo_que_no_contesta_va_escapado(monkeypatch):
    glosa = FMO01718 + ". ADEMAS NO SE EVIDENCIA <B>AUTORIZACION</B>"
    resultado, _ = await _motor(monkeypatch, glosa, fecha=datetime(2026, 8, 11))
    assert "<B>AUTORIZACION" not in (resultado.dictamen or "")
    assert resultado.bloqueado_para_radicar


# ── Lo que encontró la tercera revisión del 29-09 ─────────────────────
_OBS_FMO = FMO01718[FMO01718.index("SE GLOSA") :]


class TestLaFacturaEstaYNoToca:
    @pytest.mark.parametrize(
        "obs",
        [
            "FALTA FIRMA DE LA FACTURA DE COMPRA",
            "NO SE EVIDENCIA EL NUMERO DE LOTE EN LA FACTURA DE COMPRA ADJUNTA",
            "EL LOTE NO SE EVIDENCIA EN LA FACTURA DE COMPRA",
            "NO SE EVIDENCIA AUTORIZACION SE RECIBE LA FACTURA DE COMPRA",
            "LA FACTURA DE COMPRA NO PRESENTA REGISTRO SANITARIO",
        ],
    )
    def test_no_toca(self, obs):
        assert fdc.respuesta_para_el_motor(FMO01718.replace(_OBS_FMO, obs), None) is None, obs


class TestUnaFormaNoVistaNuncaSaleLista:
    @pytest.mark.parametrize(
        "obs",
        [
            "SE GLOSA EL 25 PORCIENTO NO SOPORTADO CON FACTURA DE COMPRA",
            "SIN SOPORTE DE FACTURA DE COMPRA",
            "NO SE EVIDENCIA FRA DE COMPRA Y COTIZACION AVALADA POR SANIDAD MILITAR",
            "SE GLOSA KIT DE VENTRICULOSTOMIA NO HAY FACTURA DE COMPRA",
        ],
    )
    def test_las_formas_de_los_lotes_reales(self, obs):
        assert fdc.forma_vista(obs), obs

    @pytest.mark.parametrize(
        "obs",
        [
            "SE GLOSA EL 25 PORCIENTO POR FALTA DE FACTURA DE COMPRA",
            "SE GLOSA EL 25 PORCIENTO. NO SE EVIDENCIA CONTRATO Y LA FACTURA DE COMPRA ANEXA SUPERA EL PRECIO",
        ],
    )
    def test_otra_forma_sale_con_confirmar(self, obs, indice):
        r = fdc.respuesta_para_el_motor(FMO01718.replace(_OBS_FMO, obs), date(2026, 8, 11))
        assert any("forma que el motor no ha visto" in c for c in r["confirmar"]), obs


class TestLoQueVaJuntoALaFacturaNoAportada:
    def test_no_aportada_ni_autorizacion(self):
        assert fdc.lo_que_el_texto_no_contesta("FACTURA DE COMPRA NO APORTADA NI AUTORIZACION") == [
            "AUTORIZACION"
        ]

    def test_pegada_sin_conector(self):
        assert fdc.lo_que_el_texto_no_contesta(
            "NO SOPORTADO CON FACTURA DE COMPRA AUTORIZACION"
        ) == ["AUTORIZACION"]


@pytest.mark.asyncio
async def test_una_forma_no_vista_queda_no_lista_en_el_motor(monkeypatch):
    glosa = FMO01718.replace(_OBS_FMO, "SE GLOSA EL 25 PORCIENTO POR FALTA DE FACTURA DE COMPRA")
    resultado, llamadas = await _motor(monkeypatch, glosa, fecha=datetime(2026, 8, 11))
    assert not llamadas and resultado.modelo_ia == "texto_fijo"
    assert resultado.bloqueado_para_radicar
    assert "forma que el motor no ha visto" in (resultado.dictamen or "")


# ── Lo que encontró la cuarta revisión del 29-09 ──────────────────────
class TestSiSobraAlgoNoSaleListo:
    @pytest.mark.parametrize(
        "obs,sobra",
        [
            (
                "SE GLOSA EL 25 PORCIENTO NO SE EVIDENCIA FACTURA DE COMPRA DEL LOTE "
                "IMPLANTADO. SE ANEXA FACTURA DE COMPRA DE OTRO LOTE",
                "LOTE IMPLANTADO",
            ),
            (
                "SE GLOSA EL 25 PORCIENTO AUTORIZACION VENCIDA, NO HAY FACTURA DE COMPRA",
                "AUTORIZACION VENCIDA",
            ),
            (
                "SE GLOSA EL 25 PORCIENTO ORDEN MEDICA ILEGIBLE Y NO SOPORTADO CON FACTURA DE COMPRA",
                "ORDEN MEDICA ILEGIBLE",
            ),
            (
                "SE GLOSA EL 25 PORCIENTO NO SOPORTADO CON FACTURA DE COMPRA. ADEMAS EL MATERIAL "
                "ESTA INCLUIDO EN LOS DERECHOS DE SALA",
                "DERECHOS",
            ),
            (
                "SE GLOSA EL 25 PORCIENTO NO SOPORTADO CON FACTURA DE COMPRA. REGISTRO INVIMA VENCIDO",
                "REGISTRO INVIMA VENCIDO",
            ),
        ],
    )
    def test_lo_que_sobra_pide_confirmar(self, obs, sobra, indice):
        r = fdc.respuesta_para_el_motor(FMO01718.replace(_OBS_FMO, obs), date(2026, 8, 11))
        assert any(sobra in c for c in r["confirmar"]), (obs, r["confirmar"])

    @pytest.mark.parametrize(
        "obs",
        [
            OBS_SANIDAD,
            "SE GLOSA EL 25 PORCIENTO DISPOSITIVO MEDICO  NO SOPORTADO CON FACTURA DE COMPRA",
            "SE GLOSA EL 25 PORCIENTO INSUMOS Y O MATERIAL DE OSTEOSINTESIS  NO SOPORTADO CON "
            "FACTURA DE COMPRA.",
            # HUS0000568235 #5, 26-10-2026 (MAOS = material de osteosíntesis).
            "SE OBJETA MAOS SIN EVIDENCIA DE FACTURA DE COMPRA DE CASA COMERCIAL",
        ],
    )
    def test_en_las_observaciones_reales_no_sobra_nada(self, obs):
        assert fdc.lo_que_sobra(obs) == "", obs

    def test_con_el_nombre_del_servicio_tampoco(self):
        assert (
            fdc.lo_que_sobra(
                "SE GLOSA KIT DE VENTRICULOSTOMIA NO HAY FACTURA DE COMPRA",
                "KIT DE VENTRICULOSTOMIA",
                "FMQ2123",
            )
            == ""
        )


def test_el_bot_avisa_si_la_factura_de_compra_esta():
    """Cuarta revisión: el bot miraba solo «es del lote» y la columna salía vacía."""
    caso = fdc.clasificar_renglon(
        codigo="FMO01718",
        descripcion="PUNTA DE RADIOFRECUENCIA",
        observacion="SE ADJUNTA FACTURA DE COMPRA, SE GLOSA EL 25 PORCIENTO POR SOBRECOSTO",
        causal="SO0601",
        fecha="2026-08-11",
        objetado=1_334_800,
    )
    assert "no dice que falte la factura de compra" in caso["verificar"]


@pytest.mark.asyncio
async def test_lo_que_sobra_deja_el_escrito_no_listo_en_el_motor(monkeypatch):
    glosa = FMO01718.replace(
        _OBS_FMO, "SE GLOSA EL 25 PORCIENTO AUTORIZACION VENCIDA, NO HAY FACTURA DE COMPRA"
    )
    resultado, _ = await _motor(monkeypatch, glosa, fecha=datetime(2026, 8, 11))
    assert resultado.modelo_ia == "texto_fijo"
    assert resultado.bloqueado_para_radicar
    assert "AUTORIZACION VENCIDA" in (resultado.dictamen or "")
