"""El guion especial de la IA, y la cláusula anti-rebatimiento inventada.

25-09-2026, AU0602 de la factura HUS0000538275 (GL-4643, tercera corrida del
lote). El escrito cerró con una cláusula que no existe en ningún contrato:

    «ESTA RESPUESTA SE EMITE BAJO LA CLÁUSULA ANTI‑REBATIMIENTO ESTABLECIDA EN
    EL ARTÍCULO 12 DEL CONTRATO, PROHIBIENDO CUALQUIER INTENTO DE REABRIR LA
    PRESENTE DECISIÓN.»

La limpieza de esa cláusula inventada existe desde junio (FOMAG) y agosto
(GL-131). No la vio porque la IA escribió el guion Unicode 2011 («guion que no
parte renglón»), y la limpieza solo conoce el guion normal. Reproducido letra
por letra con el texto de la pantalla:

1. Con el guion especial, la limpieza no hacía nada.
2. Con el guion normal, quitaba desde «LA CLÁUSULA» y dejaba colgando
   «ESTA RESPUESTA SE EMITE BAJO»; a mitad de oración, además, se comía el
   punto y pegaba dos oraciones.

Arreglo:

- El guion especial se convierte en guion normal donde entra el texto de la
  IA (`_con_guiones_normales`): el escrito principal, el texto refinado de la
  auto-crítica y las secciones de las glosas de varios códigos.
- La limpieza de la cláusula va en dos formas, con las palabras que se le
  pegan antes («ESTA RESPUESTA SE EMITE BAJO», «CONFORME A», «EN VIRTUD
  DE»…) escritas al pie de la letra: al comienzo de la oración se va hasta
  su punto; a mitad de oración se va desde la coma o la «Y» que la une, y el
  punto se queda.

La revisión corta tumbó dos intentos del mismo día de quitar la oración
entera: un comienzo de oración cualquiera tomaba el punto de «$85.000» como
fin de oración («EL VALOR OBJETADO DE $85.»), y sumar la cláusula a la frase
«respuesta definitiva» se llevaba la petición y volvía a dejar pasar la frase
definitiva. Esos casos quedan abajo.

La causa de fondo no se arregla aquí: el propio motor le pide a la IA
«cláusulas anti-rebatimiento» (el prompt, la calibración y la auto-crítica).

El texto del GL-4643 es el del papel que salió en la pantalla, no el crudo de
la caché: se usa como si fuera lo que escribió la IA. El nombre del paciente
no aparece en el argumento.
"""

from __future__ import annotations

import pytest

from app.services.glosa_service import _con_guiones_normales, _neutralizar_frases_absurdas

G = "‑"  # el guion que escribió la IA

ARGUMENTO_4643 = (
    "ESE HUS NO ACEPTA LA GLOSA AU0602 POR CONCEPTO DE DISPOSITIVOS MÉDICOS NO AUTORIZADOS "
    "SOBRE EL CÓDIGO FMQ0429, INTERPUESTA POR DISPENSARIO MEDICO, RESPECTO DEL PROCEDIMIENTO "
    "DE IMPLANTE DE DISPOSITIVO FACTURADO POR $85.000, DADO QUE LA DOCUMENTACIÓN PRESENTADA "
    "CORROBORA LA LEGITIMIDAD DEL MATERIAL Y NO EXISTE VÍNCULO CON LOS ELEMENTOS RESTRINGIDOS "
    "POR EL CONTRATO. LA AFIRMACION DE LA AUDITORIA DE QUE EL DISPOSITIVO UTILIZADO NO ESTÁ "
    "AUTORIZADO NO SE AJUSTA A LA REALIDAD CLÍNICA, PUES EL MATERIAL CUMPLE CON LOS "
    "REQUISITOS DE CALIDAD ESTABLECIDOS EN EL CATÁLOGO NACIONAL, LA HISTORIA CLÍNICA MUESTRA "
    "LA PRESCRIPCIÓN POR EL MÉDICO TRATANTE Y LOS RESULTADOS DE LABORATORIO CONFIRMAN SU "
    "COMPATIBILIDAD CON EL PACIENTE. “CLÁUSULA QUINTA Y SEXTA: EL ÁMBITO DE EJECUCIÓN Y LA "
    f"VIGENCIA HASTA EL 30 DE JULIO DE 2026” DEL CONTRATO 440{G}DIGSA/DMBUG{G}2025 RESPALDA "
    "LA PRESTACIÓN DEL SERVICIO DENTRO DEL PERIODO CONTRACTUAL. ADEMÁS, LA RESOLUCIÓN "
    "2284/2023 DEL MINISTERIO DE SALUD, ART. 1, DISPONE QUE SÓLO SE GLOSAN DISPOSITIVOS NO "
    "AUTORIZADOS; EL DECRETO 1795 DE 2000, ART. 5, RECONOCE LA POLICLIOXANONA 3.0 COMO "
    "MATERIAL AUTORIZADO; Y EL ACUERDO 002 DE 2001, ART. 3, ESTABLECE SU INCLUSIÓN EN EL "
    f"PLAN DE SERVICIOS MILITAR. ESTA RESPUESTA SE EMITE BAJO LA CLÁUSULA ANTI{G}REBATIMIENTO "
    "ESTABLECIDA EN EL ARTÍCULO 12 DEL CONTRATO, PROHIBIENDO CUALQUIER INTENTO DE REABRIR LA "
    "PRESENTE DECISIÓN. EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO "
    "DE LA GLOSA AU0602 Y EL RECONOCIMIENTO INTEGRAL."
)
PETICION = "SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA AU0602"
CIERRE = f"EN ESE ORDEN DE IDEAS, {PETICION} Y EL RECONOCIMIENTO INTEGRAL."
AU0602 = (
    "AU0602 - Los dispositivos médicos que vienen relacionados o justificados en los soportes "
    "de la factura de venta en salud no corresponden a los autorizados, sin la debida "
    "justificación - CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF "
    "PDP683G - Valor objetado: $ 85.000 - POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES "
    "DEL PROCEDIMIENTO LA SUTURA"
)


def _limpio(texto: str) -> str:
    return _neutralizar_frases_absurdas(_con_guiones_normales(texto))


class TestElGuionEspecial:
    def test_el_2010_y_el_2011_quedan_como_guion_normal(self):
        assert _con_guiones_normales(f"ANTI{G}REBATIMIENTO 440‐DIGSA") == (
            "ANTI-REBATIMIENTO 440-DIGSA"
        )

    def test_las_rayas_no_se_tocan(self):
        texto = "CLÁUSULA 7 — ANTI-REBATIMIENTO – FOLIO 3"
        assert _con_guiones_normales(texto) == texto

    @pytest.mark.parametrize("vacio", ["", None])
    def test_sin_texto(self, vacio):
        assert _con_guiones_normales(vacio) == vacio

    def test_las_secciones_de_varios_codigos_tambien(self):
        """La sección de un código adicional entra por otro lado (revisión corta)."""
        from app.services.multi_codigo import _sanitizar_argumento

        seccion = _sanitizar_argumento(
            f"EL CONTRATO 440{G}DIGSA/DMBUG{G}2025 RIGE LA RELACIÓN.",
            eps="DISPENSARIO MEDICO",
            es_ratificacion=False,
            es_extemporanea=False,
            codigo="SO3401",
        )
        assert G not in seccion
        assert "440-DIGSA/DMBUG-2025" in seccion


class TestAlComienzoDeLaOracion:
    def test_el_gl_4643(self):
        limpio = _limpio(ARGUMENTO_4643)
        assert "REBATIMIENTO" not in limpio
        assert "ESTA RESPUESTA SE EMITE BAJO" not in limpio
        assert "REABRIR LA PRESENTE DECISIÓN" not in limpio
        assert limpio.endswith("PLAN DE SERVICIOS MILITAR. " + CIERRE)

    @pytest.mark.parametrize(
        "oracion",
        [
            # GL-131 (25-08): sin número y sin guion.
            "LA CLÁUSULA ANTIREBATIMIENTO DEL CONTRATO ESTABLECE QUE CUALQUIER IMPUGNACIÓN "
            "SIN FUNDAMENTO SERÁ IMPROCEDENTE.",
            # FOMAG (junio): numerada, con raya.
            "CLÁUSULA 7 — ANTI-REBATIMIENTO: LA ENTIDAD NO PODRÁ REABRIR LA DISCUSIÓN.",
            # Con un conector y su coma antes.
            "ASIMISMO, ESTA RESPUESTA SE EMITE BAJO LA CLÁUSULA ANTI-REBATIMIENTO DEL CONTRATO.",
            # La grafía de la RAE.
            "LA CLÁUSULA ANTIRREBATIMIENTO DEL CONTRATO LO IMPIDE.",
        ],
    )
    def test_la_oracion_se_va_entera(self, oracion):
        texto = f"EL SERVICIO SE PRESTÓ. {oracion} {CIERRE}"
        assert _limpio(texto) == f"EL SERVICIO SE PRESTÓ. {CIERRE}"

    def test_dos_oraciones_seguidas(self):
        texto = (
            f"EL MATERIAL SE USÓ. ESTA RESPUESTA SE EMITE BAJO LA CLÁUSULA ANTI{G}REBATIMIENTO. "
            f"LA CLÁUSULA ANTI{G}REBATIMIENTO DEL CONTRATO LO IMPIDE. {CIERRE}"
        )
        assert _limpio(texto) == f"EL MATERIAL SE USÓ. {CIERRE}"


class TestAMitadDeOracion:
    @pytest.mark.parametrize(
        "antes,oracion",
        [
            # Papel real de FAMISANAR del juego dorado: se pegaban dos oraciones.
            (
                "ADEMÁS, EL CONTRATO DE AFILIACIÓN ESTABLECE QUE QUEDA PROHIBIDA CUALQUIER "
                "GLOSA QUE CONTRAVENGA LA NORMATIVA VIGENTE",
                f"ADEMÁS, EL CONTRATO DE AFILIACIÓN ESTABLECE QUE QUEDA PROHIBIDA CUALQUIER "
                f"GLOSA QUE CONTRAVENGA LA NORMATIVA VIGENTE Y LA CLÁUSULA ANTI{G}REBATIMIENTO.",
            ),
            # Lo de fondo se queda (revisión corta).
            (
                "EL PACIENTE INGRESÓ POR URGENCIAS CON TRAUMA ABIERTO",
                "EL PACIENTE INGRESÓ POR URGENCIAS CON TRAUMA ABIERTO, Y LA CLÁUSULA "
                "ANTI-REBATIMIENTO LO AMPARA.",
            ),
            (
                "EL MATERIAL LO PRESCRIBIÓ EL CIRUJANO, CONFORME AL ART. 5 DEL DECRETO 1795 DE 2000",
                "EL MATERIAL LO PRESCRIBIÓ EL CIRUJANO, CONFORME AL ART. 5 DEL DECRETO 1795 DE "
                "2000, Y LA CLÁUSULA ANTI-REBATIMIENTO LO RESPALDA.",
            ),
        ],
    )
    def test_se_va_desde_la_union_y_el_punto_se_queda(self, antes, oracion):
        texto = f"LA HISTORIA LO MUESTRA. {oracion} ESTAS NORMAS LO RESPALDAN. {CIERRE}"
        assert _limpio(texto) == (
            f"LA HISTORIA LO MUESTRA. {antes}. ESTAS NORMAS LO RESPALDAN. {CIERRE}"
        )

    @pytest.mark.parametrize(
        "oracion,cifra",
        [
            (
                "EL VALOR OBJETADO DE $85.000 QUEDA CUBIERTO POR LA CLÁUSULA ANTI-REBATIMIENTO.",
                "$85.000",
            ),
            ("LA POLICLIOXANONA 3.0 ESTÁ AMPARADA POR LA CLÁUSULA ANTI-REBATIMIENTO.", "3.0"),
            ("EL CONTRATO NO. 440 INCLUYE LA CLÁUSULA ANTI-REBATIMIENTO.", "NO. 440"),
        ],
    )
    def test_el_punto_de_una_cifra_no_corta(self, oracion, cifra):
        """La primera versión dejaba «EL VALOR OBJETADO DE $85.» (revisión corta).
        La cifra queda entera y la oración siguiente no se pega."""
        limpio = _limpio(f"LA HISTORIA LO MUESTRA. {oracion} {CIERRE}")
        assert cifra in limpio
        assert "REBATIMIENTO" not in limpio
        assert limpio.endswith(f". {CIERRE}")

    def test_el_rotulo_en_plural_del_banco_no_se_toca(self):
        """Las cláusulas del banco del motor son argumento de fondo: si la IA las
        presenta con su rótulo en plural, no se borran (revisión corta)."""
        oracion = (
            "EN APLICACIÓN DE LAS CLÁUSULAS ANTI-REBATIMIENTO, LA HISTORIA CLÍNICA, CON EL VALOR "
            "PROBATORIO QUE LE CONFIERE LA RESOLUCIÓN 1995 DE 1999, DOCUMENTA LA INDICACIÓN "
            "CLÍNICA."
        )
        texto = f"EL SERVICIO SE PRESTÓ. {oracion} {CIERRE}"
        assert _limpio(texto) == texto


class TestLaPeticion:
    @pytest.mark.parametrize(
        "peticion",
        [
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602",
            # Las que la primera versión borraba enteras (revisión corta):
            "POR LO EXPUESTO, LA ESE HUS SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602",
            "POR LO EXPUESTO, LA ESE HUS SOLICITA EL PAGO ÍNTEGRO DEL VALOR OBJETADO",
            "SE SOLICITA A SEGUROS DE VIDA AURORA S.A. EL LEVANTAMIENTO DE LA GLOSA AU0602",
        ],
    )
    @pytest.mark.parametrize("union", ["CONFORME A", "EN VIRTUD DE", "AL AMPARO DE"])
    def test_se_queda_entera_y_con_su_punto(self, peticion, union):
        texto = (
            f"EL SERVICIO SE PRESTÓ. {peticion} {union} LA CLÁUSULA ANTI{G}REBATIMIENTO DEL "
            "CONTRATO."
        )
        assert _limpio(texto) == f"EL SERVICIO SE PRESTÓ. {peticion}."

    def test_la_frase_definitiva_sigue_saliendo(self):
        """La segunda versión la dejaba pasar cuando la petición traía la cláusula."""
        texto = (
            "EL SERVICIO SE PRESTÓ. ADEMÁS, EL CONTRATO ESTABLECE QUE LA PRESENTE RESPUESTA ES "
            "DEFINITIVA Y NO ADMITE NUEVA OBJECIÓN, LO QUE HACE PROCEDENTE EL LEVANTAMIENTO DE LA "
            f"GLOSA. {PETICION} CONFORME A LA CLÁUSULA ANTI-REBATIMIENTO DEL CONTRATO."
        )
        assert _limpio(texto) == f"EL SERVICIO SE PRESTÓ. {PETICION}."


class TestLaTerceraRevision:
    """Lo que encontró la tercera revisión corta (25-09-2026), con el guion
    especial, que es como lo escribe la IA."""

    @pytest.mark.parametrize(
        "oracion,queda",
        [
            # La cláusula abre la oración de la petición: el papel se quedaba
            # sin petición y nada avisaba.
            (
                f"CONFORME A LA CLÁUSULA ANTI{G}REBATIMIENTO, LA ESE HUS SOLICITA EL "
                "LEVANTAMIENTO DE LA GLOSA TA0801.",
                "LA ESE HUS SOLICITA EL LEVANTAMIENTO DE LA GLOSA TA0801.",
            ),
            (
                f"EN VIRTUD DE LA CLÁUSULA ANTI{G}REBATIMIENTO, SE SOLICITA EL PAGO ÍNTEGRO DEL "
                "VALOR OBJETADO.",
                "SE SOLICITA EL PAGO ÍNTEGRO DEL VALOR OBJETADO.",
            ),
            (
                f"ADEMÁS, CONFORME A LA CLÁUSULA ANTI{G}REBATIMIENTO DEL CONTRATO, SE SOLICITA A "
                "LA ENTIDAD EL RECONOCIMIENTO Y PAGO DEL VALOR OBJETADO.",
                "SE SOLICITA A LA ENTIDAD EL RECONOCIMIENTO Y PAGO DEL VALOR OBJETADO.",
            ),
        ],
    )
    def test_la_clausula_antes_de_la_peticion(self, oracion, queda):
        assert _limpio(f"LA HISTORIA LO MUESTRA. {oracion}") == (f"LA HISTORIA LO MUESTRA. {queda}")

    def test_lo_que_se_pide_despues_de_la_clausula_se_queda(self):
        texto = (
            f"LA HISTORIA LO MUESTRA. {PETICION}, CONFORME A LA CLÁUSULA ANTI{G}REBATIMIENTO, "
            "Y EL PAGO DE $85.000."
        )
        assert _limpio(texto) == f"LA HISTORIA LO MUESTRA. {PETICION}, Y EL PAGO DE $85.000."

    @pytest.mark.parametrize(
        "cola",
        [
            "ESTABLECIDA EN EL ART. 12 DEL CONTRATO, PROHIBIENDO CUALQUIER INTENTO DE REABRIR "
            "LA PRESENTE DECISIÓN.",
            "DEL CONTRATO NO. 440, PROHIBIENDO CUALQUIER INTENTO DE REABRIR LA PRESENTE DECISIÓN.",
            "DEL CONTRATO, POR LO QUE EL VALOR DE $85.000 NO PODRÁ SER OBJETADO NUEVAMENTE.",
        ],
    )
    def test_el_punto_de_una_abreviatura_despues_de_la_clausula(self, cola):
        """Quedaba «12 DEL CONTRATO, PROHIBIENDO…» suelto en el papel."""
        texto = (
            f"LA HISTORIA LO MUESTRA. ESTA RESPUESTA SE EMITE BAJO LA CLÁUSULA "
            f"ANTI{G}REBATIMIENTO {cola} {CIERRE}"
        )
        assert _limpio(texto) == f"LA HISTORIA LO MUESTRA. {CIERRE}"

    def test_la_solicitud_de_autorizacion_no_es_la_peticion(self):
        """«SOLICITUD» es común en las glosas AU: no frena el corte."""
        texto = (
            f"LA HISTORIA LO MUESTRA. LA CLÁUSULA ANTI{G}REBATIMIENTO SOBRE LA SOLICITUD DE "
            f"AUTORIZACIÓN IMPIDE REABRIR LA GLOSA. {CIERRE}"
        )
        assert _limpio(texto) == f"LA HISTORIA LO MUESTRA. {CIERRE}"

    def test_a_mitad_de_oracion_y_en_la_peticion_con_art(self):
        texto = (
            "LA HISTORIA LO MUESTRA. EL MATERIAL LO PRESCRIBIÓ EL CIRUJANO, Y LA CLÁUSULA "
            f"ANTI{G}REBATIMIENTO DEL ART. 12 DEL CONTRATO LO RESPALDA. {PETICION} CONFORME A "
            f"LA CLÁUSULA ANTI{G}REBATIMIENTO DEL ART. 12 DEL CONTRATO."
        )
        assert _limpio(texto) == (
            f"LA HISTORIA LO MUESTRA. EL MATERIAL LO PRESCRIBIÓ EL CIRUJANO. {PETICION}."
        )

    @pytest.mark.parametrize(
        "antes,union",
        [
            ("EL DECRETO 1795 LO RECONOCE", "; "),
            ("EL DECRETO 1795 LO RECONOCE", "; Y "),
            ("EL CONTRATO DISPONE", ": "),
            ("LO RESPALDA LA LEY 100", " O "),
        ],
    )
    def test_otras_uniones_no_dejan_signos_sueltos(self, antes, union):
        """Quedaba «;.» o «:.» en el papel."""
        texto = (
            f"LA HISTORIA LO MUESTRA. {antes}{union}LA CLÁUSULA ANTI{G}REBATIMIENTO DEL "
            f"CONTRATO IMPIDE SU DESCONOCIMIENTO. {CIERRE}"
        )
        assert _limpio(texto) == f"LA HISTORIA LO MUESTRA. {antes}. {CIERRE}"

    def test_despues_de_una_peticion_sin_la_forma_completa(self):
        """«SOLICITAMOS…» sin «SE SOLICITA»: quedaba «..» en el papel."""
        texto = (
            "LA EPICRISIS OBRA EN LOS SOPORTES. POR LO ANTERIOR, SOLICITAMOS EL LEVANTAMIENTO "
            f"DE LA GLOSA SO3401. LA CLÁUSULA ANTI{G}REBATIMIENTO DEL CONTRATO LO IMPIDE. EL "
            "PRESTADOR APORTÓ TODOS LOS SOPORTES."
        )
        limpio = _limpio(texto)
        assert ".." not in limpio
        assert "REBATIMIENTO" not in limpio
        assert limpio.endswith("DE LA GLOSA SO3401. EL PRESTADOR APORTÓ TODOS LOS SOPORTES.")

    @pytest.mark.parametrize(
        "antes",
        [
            "LA HISTORIA LO MUESTRA.\n\n",  # un párrafo aparte
            "EL CONTRATO DICE “LO PACTADO.” ",  # tras una cita que cierra con su punto
        ],
    )
    def test_otros_comienzos_de_oracion(self, antes):
        """Sin esos comienzos, la forma de mitad de oración dejaba un «.» suelto."""
        texto = (
            f"{antes}ESTA RESPUESTA SE EMITE BAJO LA CLÁUSULA ANTI{G}REBATIMIENTO DEL "
            f"CONTRATO. {CIERRE}"
        )
        # (Al comienzo del párrafo queda un espacio: no se ve en el papel.)
        assert _limpio(texto).replace("\n ", "\n") == f"{antes}{CIERRE}"


@pytest.mark.asyncio
async def test_el_gl_4643_por_el_motor_completo(monkeypatch):
    """La respuesta de la IA con el guion especial, por el motor completo y la
    última milla: la cláusula inventada no llega al papel y la petición sí."""
    import app.services.dictamen_directo as dd
    import app.services.validador_dictamen as vd
    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService, _quitar_causal_propia_del_cuerpo

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)

    crudo = (
        "<paciente>N/A</paciente>\n"
        "<servicio>POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF PDP683G</servicio>\n"
        f"<contrato>440{G}DIGSA/DMBUG{G}2025</contrato>\n"
        "<tarifa>SOAT PLENO</tarifa>\n"
        "<normas_clave>Resolución 2284/2023; Decreto 1795/2000</normas_clave>\n"
        f"<argumento>\n{ARGUMENTO_4643}\n</argumento>"
    )

    async def fake(self, system, user, eps="", codigo="", **k):
        return (crudo, "groq/openai/gpt-oss-120b")

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="DISPENSARIO MEDICO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=AU0602,
        valor_aceptado="0",
        numero_factura="HUS0000538275",
    )
    r = await GlosaService(groq_api_key=None).analizar(data, contexto_pdf="", contratos_db={})
    final = _quitar_causal_propia_del_cuerpo(r.dictamen, "AU0602")
    assert G not in final
    i = final.index("white-space:pre-wrap;")
    argumento = final[final.index(">", i) + 1 : final.index("</div>", i)]
    assert PETICION in argumento
    assert "REBATIMIENTO" not in argumento
    assert "ESTA RESPUESTA SE EMITE BAJO" not in argumento
    assert "REABRIR LA PRESENTE DECISIÓN" not in argumento


@pytest.mark.asyncio
async def test_el_texto_refinado_por_la_auto_critica_tambien(monkeypatch):
    """La auto-crítica le pide a la IA un texto nuevo, que entra por otro lado
    (revisión corta). Se fuerza la auto-crítica y la IA devuelve, al refinar,
    el guion especial y la cláusula inventada."""
    import app.services.dictamen_directo as dd
    import app.services.validador_dictamen as vd
    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService, _quitar_causal_propia_del_cuerpo

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
    # 08-10-2026: el reintento también devuelve la objeción que el escrito no
    # nombra; esta prueba es de la auto-crítica, sin reintentos del validador.
    import app.services.lo_que_pide_la_entidad as lpe

    monkeypatch.setattr(lpe, "el_escrito_contesta", lambda *a, **k: True)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(
        vd,
        "evaluar_dictamen",
        lambda **k: {"score": 40, "checks": [{"nombre": "N", "mensaje": "M", "aprobado": False}]},
    )
    principal = (
        "<argumento>ESE HUS NO ACEPTA LA GLOSA AU0602. EL MATERIAL SE USÓ EN LA CIRUGÍA. "
        f"{CIERRE}</argumento>"
    )
    refinado = (
        f"<argumento>ESE HUS NO ACEPTA LA GLOSA AU0602 SOBRE EL CONTRATO 440{G}DIGSA/DMBUG{G}"
        # 14-10-2026 (batería b5dd0fd1, SM-02): la marca del texto refinado era
        # «SEGÚN LA NOTA OPERATORIA». Sin soportes (contexto_pdf=""), desde ese
        # día una reescritura que dice lo que trae un documento no se queda, y la
        # prueba es del guion y de la cláusula, no de eso: otra marca.
        "2025. EL MATERIAL SE USÓ EN LA CIRUGÍA PROGRAMADA. ESTA RESPUESTA SE "
        f"EMITE BAJO LA CLÁUSULA ANTI{G}REBATIMIENTO ESTABLECIDA EN EL ARTÍCULO 12 DEL "
        f"CONTRATO, PROHIBIENDO CUALQUIER INTENTO DE REABRIR LA PRESENTE DECISIÓN. {CIERRE}"
        "</argumento>"
    )
    refinadas = []

    async def fake(self, system, user, eps="", codigo="", **k):
        refinadas.append(bool(k.get("llamada_corta")))
        return (refinado if k.get("llamada_corta") else principal, "groq/openai/gpt-oss-120b")

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    servicio = GlosaService(groq_api_key=None)
    monkeypatch.setattr(servicio, "groq", object())  # hay proveedor: corre la auto-crítica
    data = GlosaInput(
        eps="DISPENSARIO MEDICO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=AU0602,
        valor_aceptado="0",
        numero_factura="HUS0000538275",
    )
    r = await servicio.analizar(data, contexto_pdf="", contratos_db={})
    assert refinadas == [False, True]
    final = _quitar_causal_propia_del_cuerpo(r.dictamen, "AU0602")
    assert G not in final
    assert "440-DIGSA/DMBUG-2025" in final
    i = final.index("white-space:pre-wrap;")
    argumento = final[final.index(">", i) + 1 : final.index("</div>", i)]
    assert "CIRUGÍA PROGRAMADA" in argumento  # sí es el texto refinado
    assert "REBATIMIENTO" not in argumento
    assert "ESTA RESPUESTA SE EMITE BAJO" not in argumento
    assert PETICION in argumento
