"""El guion especial de la IA, y la cláusula anti-rebatimiento inventada entera.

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
   «ESTA RESPUESTA SE EMITE BAJO».

Arreglo:

- El guion especial se convierte en guion normal donde entra el texto de la
  IA (`_con_guiones_normales`): el escrito principal, el texto refinado de la
  auto-crítica y las secciones de las glosas de varios códigos.
- «Anti-rebatimiento» es jerga del propio motor (así llama las instrucciones
  que le da a la IA). La oración que la usa se va ENTERA con la limpieza de la
  frase «respuesta definitiva», que es la misma familia de frase y ya sabe
  dónde termina una oración (miles, «ART. 12», siglas) y no se lleva la
  petición.

La primera versión de este arreglo (un prefijo en la expresión) la tumbó la
revisión corta del mismo día: tomaba el punto de «$85.000» como fin de
oración («EL VALOR OBJETADO DE $85.») y se llevaba la petición cuando no
empezaba con «SE SOLICITA». Esos casos quedan abajo.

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


class TestLaClausulaInventadaSaleEntera:
    def test_el_gl_4643(self):
        limpio = _limpio(ARGUMENTO_4643)
        assert "REBATIMIENTO" not in limpio
        assert "ESTA RESPUESTA SE EMITE BAJO" not in limpio
        assert "REABRIR LA PRESENTE DECISIÓN" not in limpio
        assert limpio.endswith("PLAN DE SERVICIOS MILITAR. " + CIERRE)

    @pytest.mark.parametrize(
        "oracion",
        [
            # GL-131 (25-08): sin número, sin guion, al comienzo de la oración.
            "LA CLÁUSULA ANTIREBATIMIENTO DEL CONTRATO ESTABLECE QUE CUALQUIER IMPUGNACIÓN "
            "SIN FUNDAMENTO SERÁ IMPROCEDENTE.",
            # FOMAG (junio): numerada, con raya.
            "CLÁUSULA 7 — ANTI-REBATIMIENTO: LA ENTIDAD NO PODRÁ REABRIR LA DISCUSIÓN.",
            # Dos papeles reales de FAMISANAR del juego dorado.
            "ADEMÁS, EL CONTRATO DE AFILIACIÓN ESTABLECE QUE QUEDA PROHIBIDA CUALQUIER GLOSA "
            f"QUE CONTRAVENGA LA NORMATIVA VIGENTE Y LA CLÁUSULA ANTI{G}REBATIMIENTO.",
            f"ESTA DISPOSICIÓN ES PREVENTIVA Y ANTI{G}REBATIMIENTO.",
            # Con un conector y su coma antes; y la grafía de la RAE.
            "ASIMISMO, ESTA RESPUESTA SE EMITE BAJO LA CLÁUSULA ANTI-REBATIMIENTO DEL CONTRATO.",
            "LA CLÁUSULA ANTIRREBATIMIENTO DEL CONTRATO LO IMPIDE.",
        ],
    )
    def test_la_oracion_se_va_entera(self, oracion):
        texto = f"EL SERVICIO SE PRESTÓ. {oracion} {CIERRE}"
        assert _limpio(texto) == f"EL SERVICIO SE PRESTÓ. {CIERRE}"

    def test_dos_oraciones_seguidas(self):
        texto = (
            f"EL MATERIAL SE USÓ. ESTA RESPUESTA SE EMITE BAJO LA CLÁUSULA ANTI{G}REBATIMIENTO. "
            f"ADEMÁS, SE AMPARA EN LA CLÁUSULA ANTI{G}REBATIMIENTO DEL CONTRATO. {CIERRE}"
        )
        assert _limpio(texto) == f"EL MATERIAL SE USÓ. {CIERRE}"

    @pytest.mark.parametrize(
        "oracion,resto_falso",
        [
            # Lo que la primera versión dejaba en el papel (revisión corta):
            (
                "EL VALOR OBJETADO DE $85.000 QUEDA CUBIERTO POR LA CLÁUSULA ANTI-REBATIMIENTO.",
                "$85.",
            ),
            ("LA POLICLIOXANONA 3.0 ESTÁ AMPARADA POR LA CLÁUSULA ANTI-REBATIMIENTO.", "3."),
            ("EL CONTRATO NO. 440 INCLUYE LA CLÁUSULA ANTI-REBATIMIENTO.", "CONTRATO NO."),
        ],
    )
    def test_el_punto_de_una_cifra_no_es_fin_de_oracion(self, oracion, resto_falso):
        limpio = _limpio(f"LA HISTORIA LO MUESTRA. {oracion} {CIERRE}")
        assert limpio == f"LA HISTORIA LO MUESTRA. {CIERRE}"
        assert resto_falso not in limpio

    def test_la_peticion_no_se_toca(self):
        """Si la cláusula va en la cola de la petición, la petición se queda con su
        objeto y se va solo la cláusula."""
        texto = (
            "EL SERVICIO SE PRESTÓ. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602 CONFORME "
            "A LA CLÁUSULA ANTI-REBATIMIENTO DEL CONTRATO."
        )
        assert _limpio(texto) == (
            "EL SERVICIO SE PRESTÓ. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602."
        )

    def test_la_peticion_que_no_empieza_con_se_solicita(self):
        """La primera versión dejaba el escrito sin petición (revisión corta)."""
        texto = (
            "LA HISTORIA LO MUESTRA. POR LO EXPUESTO, LA ESE HUS SOLICITA EL LEVANTAMIENTO DE "
            f"LA GLOSA AU0602 CONFORME A LA CLÁUSULA ANTI{G}REBATIMIENTO DEL CONTRATO."
        )
        limpio = _limpio(texto)
        assert "LA ESE HUS SOLICITA EL LEVANTAMIENTO DE LA GLOSA AU0602" in limpio
        assert "REBATIMIENTO" not in limpio

    def test_la_oracion_larga_no_se_va_entera(self):
        """Más de 300 letras llevan argumento adentro: se quita desde «LA
        CLÁUSULA», como antes, y el argumento de fondo se queda."""
        fondo = (
            "LA IPS DEJA CONSTANCIA DE QUE EL MATERIAL FUE PRESCRITO POR EL CIRUJANO TRATANTE "
            "EN LA NOTA OPERATORIA DEL DÍA, QUE LA HOJA DE GASTO QUIRÚRGICO REGISTRA UNA SOLA "
            "UNIDAD, QUE EL REGISTRO DE ENFERMERÍA DESCRIBE SU USO EN EL CIERRE DE LA HERIDA Y "
            "QUE LA EPICRISIS LO RELACIONA CON EL PROCEDIMIENTO PRACTICADO, TODO LO CUAL CONSTA "
            "EN LOS SOPORTES APORTADOS CON LA FACTURA"
        )
        texto = (
            f"EL SERVICIO SE PRESTÓ. {fondo}, Y LA CLÁUSULA ANTI-REBATIMIENTO LO RESPALDA. {CIERRE}"
        )
        limpio = _limpio(texto)
        assert fondo in limpio
        assert "REBATIMIENTO" not in limpio
        assert CIERRE in limpio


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
        "2025. EL MATERIAL SE USÓ EN LA CIRUGÍA SEGÚN LA NOTA OPERATORIA. ESTA RESPUESTA SE "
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
    assert "SEGÚN LA NOTA OPERATORIA" in argumento  # sí es el texto refinado
    assert "REBATIMIENTO" not in argumento
    assert PETICION in argumento
