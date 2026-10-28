"""Tres regresiones de los arreglos de la prueba a mano del 28-10-2026, y un recorte.

Los arreglos de la prueba a mano de Yesid del 28-10 (commits 4d774da8, a67d6d6a,
a11c2daf y 7265bf21) se pasaron por el motor completo con los 78 escritos reales
de la batería del 28-10 (294d4772, IA groq/openai/gpt-oss-120b), calificados a
mano, y con variantes armadas a propósito. Salieron tres cosas que dañaban
escritos buenos, cada una comprobada con el motor entero:

1. El revisor de lo que se le atribuye a la norma entera partía lo atribuido en
   cada «Y» y juzgaba sola la cola. «LA RESOLUCIÓN 2284 … ESTABLECE EL
   PROCEDIMIENTO DE GLOSAS Y RECLAMACIONES» (N18 vuelta 1, 9 de 10 a mano, el
   mejor de los tres) quedaba NO LISTO porque «RECLAMACIONES» no está en el texto
   oficial. Ahora la cola que no es otra cosa que la norma hace (un sustantivo o
   un adjetivo de la misma lista, o el segundo verbo de la misma oración) se
   juzga con su núcleo, que es la regla que la función ya declaraba: «basta una
   palabra de la norma para no acusar».

2. El corrector de palabras mal escritas generaba unas 4.200 erratas a una letra
   de distancia de su vocabulario, y cambiaba palabras que existen: «LA ENTIDAD
   HA RESTADO» por «PRESTADO», «OBERTURA» por «COBERTURA». Volvió a ser una lista
   fija, de erratas que se vieron de verdad, cada una con dónde se vio.

3. El freno del cobro doble (MG-01) dejaba NO LISTO la fórmula que pide MG-01:
   «EL HOSPITAL VERIFICARÁ LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS EN SUS
   REGISTROS Y, SI NO SE ACREDITA…, RECONOCERÁ EL VALOR». El «SI» estaba dentro
   del tramo y solo se miraba delante de su comienzo.

4. El aviso de MG-12 cortaba la frase en mitad de la cifra («…ES $25…»).

Una segunda verificación, sobre el commit que arregló lo anterior (37004611),
encontró lo que ese arreglo dañaba o dejaba pasar:

5. El freno del cobro doble tomó para todas sus formas la lista de condicionales
   del freno del hecho sin la historia clínica, con 200 letras de ventana: «CUANDO
   EN REALIDAD NO EXISTE DUPLICIDAD», «AUN CUANDO…», «EN EL EVENTO DE ATENCIÓN…»
   o un «VERIFIQUE SI…» lejano salían LISTO. Las formas de siempre volvieron a lo
   del 30-09; solo la que niega al final del tramo mira el condicional que abre la
   cláusula de la negación.
6. Esa lista compartida le sumó «EN EL EVENTO DE…» al freno del hecho sin la
   historia clínica, y en ARL «el evento» es el accidente. Se quitó (está en
   test_bateria_b5dd_hecho_sin_hc.py).
7. El revisor de citas dejaba pasar «Y PROSCRIBE…», «Y DESAUTORIZA…», «Y SE OPONE
   A…» y «Y A SU VEZ RECHAZA…», y la Circular 030 con «errores formales» en otras
   formas: el caso 1 tal cual, «EN LA FACTURACIÓN», el N24-1.
8. El corrector cambiaba «APRECIACIÓN SUJETIVA AL MARGEN» por «SUJETA AL MARGEN».

Las glosas de la batería y de la prueba a mano son inventadas: ningún paciente.
"""

from __future__ import annotations

import asyncio

import pytest

# ── Escritos reales de la batería del 28-10 (bateria_2810/bateria.json) ──────

# N18, vuelta 1: 9 de 10 en la calificación a mano, RETOQUE_MENOR. Salía LISTO
# antes de a11c2daf y NO LISTO después, solo por «Y RECLAMACIONES».
N18_1 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR FAMISANAR "
    "EPS, RESPECTO DEL SERVICIO DE CONSULTA DE CONTROL POR ESPECIALISTA CON CUPS 890302, POR "
    "VALOR OBJETADO DE $ 52.000, DADO QUE LA ENTIDAD ALEGÓ FACTURACIÓN DE DOS CONSULTAS EL "
    "MISMO DÍA CON UNA ÚNICA NOTA DE EVOLUCIÓN, SITUACIÓN QUE EL HOSPITAL VERIFICARÁ EN SUS "
    "REGISTROS Y, DE CONFIRMARSE UN DOBLE COBRO, RECONOCERÁ EL VALOR CORRESPONDIENTE. DE "
    "CONFORMIDAD CON LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD Y PROTECCIÓN SOCIAL, QUE "
    "ESTABLECE EL PROCEDIMIENTO DE GLOSAS Y RECLAMACIONES, Y CON LA RESOLUCIÓN 1995 DE 1999 QUE "
    "DEFINE LA HISTORIA CLÍNICA COMO DOCUMENTO PRIVADO Y OBLIGATORIO, ASÍ COMO EL PRINCIPIO DE "
    "BUENA FE ESTABLECIDO EN EL CÓDIGO DE COMERCIO ART. 871, SE REAFIRMA QUE EL SERVICIO "
    "FACTURADO ES LEGÍTIMO Y QUE EL HOSPITAL PONDRÁ A DISPOSICIÓN DE LA ENTIDAD LOS SOPORTES "
    "RELEVANTES PARA VALIDAR LA PRESTACIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
GLOSA_N18 = (
    "FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DIA CON EL MISMO "
    "PROFESIONAL Y SOLO HAY UNA NOTA DE EVOLUCION - CUPS 890302 - CONSULTA DE CONTROL POR "
    "ESPECIALISTA - Valor objetado: $ 52.000"
)
# N14, vuelta 2: RETOQUE_MENOR (8). Este sí sigue NO LISTO, y no es una alarma en
# falso: la 2284 (considerandos y artículos 1 a 13) no dice en ninguna parte que
# la entidad deba demostrar la inconsistencia. La calificación a mano lo anotó
# como defecto («el corpus no lo trae»). Si eso debe dejar el escrito NO LISTO o
# solo avisar es una pregunta abierta para Yesid (docs/DECISIONES_DEL_AUDITOR.md,
# sección 7).
N14_2_LO_ATRIBUIDO = (
    "EN VIRTUD DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD Y PROTECCIÓN SOCIAL, QUE "
    "ESTABLECE LAS CAUSALES DE GLOSA Y EXIGE QUE LA ENTIDAD DEMUESTRE LA INCONSISTENCIA, Y DE LA "
    "RESOLUCIÓN 1995 DE 1999 ART. 1, QUE DEFINE LA HISTORIA CLÍNICA COMO DOCUMENTO PRIVADO Y "
    "PRUEBA IDÓNEA, SE OFRECE EL RIPS (CAMPO DE FINALIDAD) PARA SU VERIFICACIÓN."
)


def _atribuciones_falsas(texto: str, norma: str = "2284") -> list[dict]:
    from app.services.citation_verifier import verificar_citas

    r = verificar_citas(texto, eps="FAMISANAR EPS")
    return [
        i for i in r["issues"] if i["tipo"] == "ATRIBUCION_FALSA" and norma in (i["cita"] or "")
    ]


# ═══════════════════════════════════════════════════════════════════════
#  1 · El revisor de citas juzga la cola de una lista con su núcleo
# ═══════════════════════════════════════════════════════════════════════


class TestLaColaSeJuzgaConSuNucleo:
    def test_n18_vuelta_1_no_se_acusa(self):
        assert _atribuciones_falsas(N18_1) == []

    @pytest.mark.parametrize(
        "frase",
        [
            # Art. 4: «son taxativas, por lo que no se podrán crear, eliminar o
            # modificar las allí dispuestas».
            "LA RESOLUCIÓN 2284 DE 2023, QUE ESTABLECE QUE LAS CAUSALES DE GLOSA SON TAXATIVAS Y "
            "NO ADMITEN INTERPRETACIÓN EXTENSIVA,",
            "LA RESOLUCIÓN 2284 DE 2023, QUE ESTABLECE QUE LAS CAUSALES SON TAXATIVAS E "
            "INMODIFICABLES,",
            "LA RESOLUCIÓN 2284 DE 2023, QUE ESTABLECE QUE LAS CAUSALES DE GLOSA SON TAXATIVAS Y "
            "NO PUEDEN AMPLIARSE,",
            # Art. 4, parágrafo: «identificar las causas específicas de glosas».
            "LA RESOLUCIÓN 2284 DE 2023, QUE EXIGE UNA GLOSA ESPECÍFICA Y MOTIVADA,",
            # Art. 4, parágrafo: «sin que les sea permitido aplicar o aceptar
            # porcentajes globales de glosa».
            "LA RESOLUCIÓN 2284 DE 2023, QUE PROHÍBE LAS GLOSAS GLOBALES Y GENÉRICAS,",
            "LA RESOLUCIÓN 2284 DE 2023, QUE REGULA EL TRÁMITE DE GLOSAS Y CONCILIACIÓN,",
            "LA RESOLUCIÓN 2284 DE 2023, QUE ESTABLECE EL PROCEDIMIENTO DE GLOSAS Y RECLAMACIONES,",
            # Las de antes, que ya pasaban, siguen pasando.
            "LA RESOLUCIÓN 2284 DE 2023, QUE DEFINE LAS CAUSALES DE GLOSA COMO TAXATIVAS Y OBLIGA "
            "A PAGAR INTERESES MORATORIOS POR LAS GLOSAS INFUNDADAS,",
            "LA RESOLUCIÓN 2284 DE 2023, QUE ADOPTA EL MANUAL ÚNICO Y LO HACE OBLIGATORIO PARA "
            "LAS PARTES,",
            # El art. 4 en singular (segunda verificación del 28-10): «ADMITE» no
            # entró en la lista de verbos por esto.
            "LA RESOLUCIÓN 2284 DE 2023, QUE ESTABLECE QUE LA LISTA DE CAUSALES ES TAXATIVA Y NO "
            "ADMITE INTERPRETACIÓN EXTENSIVA,",
        ],
    )
    def test_lo_que_trata_la_2284_dicho_en_lista_no_se_acusa(self, frase):
        texto = "ESE HUS NO ACEPTA LA GLOSA. CONFORME A " + frase + " SE SOLICITA EL LEVANTAMIENTO."
        assert _atribuciones_falsas(texto) == []

    @pytest.mark.parametrize(
        "frase,lo_acusado",
        [
            # Caso 3 de la prueba a mano: otra cosa que la norma «hace».
            (
                "LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, QUE ESTABLECE LOS CRITERIOS DE "
                "GLOSA Y RECHAZA LA SUPRESIÓN DE SERVICIOS SIN PRUEBA DE DUPLICIDAD,",
                "SUPRESIÓN DE SERVICIOS SIN PRUEBA DE DUPLICIDAD",
            ),
            # Batería b5dd0fd1, N10-1 y N10-3.
            (
                "LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, QUE ESTABLECE LOS CÓDIGOS "
                "TAXATIVOS DE GLOSA Y REQUIERE PRUEBA DE EXCLUSIÓN,",
                "PRUEBA DE EXCLUSIÓN",
            ),
            (
                "LA RESOLUCIÓN 2284/2023, QUE ESTABLECE LAS CAUSALES DE GLOSA Y EXIGE PRUEBA DE "
                "EXCLUSIÓN DE COBERTURA,",
                "PRUEBA DE EXCLUSIÓN DE COBERTURA",
            ),
            # Otra materia con su propio artículo («Y LA …»): se juzga sola.
            (
                "LA RESOLUCIÓN 2284 DE 2023 DEL MINISTERIO DE SALUD, QUE REGULA EL PROCEDIMIENTO "
                "DE GLOSAS Y LA COBERTURA DEL PLAN DE BENEFICIOS,",
                "COBERTURA DEL PLAN DE BENEFICIOS",
            ),
            # «Y QUE …»: otra cosa que la norma establecería.
            (
                "LA RESOLUCIÓN 2284 DE 2023, QUE ESTABLECE QUE LAS CAUSALES SON TAXATIVAS Y QUE LA "
                "EPS DEBE PROBAR LA DUPLICIDAD,",
                "DUPLICIDAD",
            ),
            # Segunda verificación del 28-10: el caso 3 con otro verbo de lo que
            # hace una norma, o con «A SU VEZ» o «SE» delante.
            *(
                (
                    "LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, QUE ESTABLECE LOS CRITERIOS "
                    f"DE GLOSA Y {verbo} LA SUPRESIÓN DE SERVICIOS SIN PRUEBA DE DUPLICIDAD,",
                    "SUPRESIÓN DE SERVICIOS SIN PRUEBA DE DUPLICIDAD",
                )
                for verbo in ("A SU VEZ RECHAZA", "SE OPONE A", "PROSCRIBE", "DESAUTORIZA")
            ),
        ],
    )
    def test_lo_que_la_norma_haria_ademas_se_sigue_acusando(self, frase, lo_acusado):
        texto = "ESE HUS NO ACEPTA LA GLOSA. CONFORME A " + frase + " SE SOLICITA EL LEVANTAMIENTO."
        hallazgos = _atribuciones_falsas(texto)
        assert len(hallazgos) == 1, hallazgos
        assert hallazgos[0]["severidad"] == "ALTA"
        assert lo_acusado in hallazgos[0]["detalle"]

    def test_la_030_con_errores_formales_se_sigue_acusando(self):
        texto = (
            "ESE HUS NO ACEPTA LA GLOSA. LA CIRCULAR 030 DE 2013, QUE ESTABLECE QUE LOS ERRORES "
            "FORMALES SON SUBSANABLES, IMPIDE ESTA GLOSA. SE SOLICITA EL LEVANTAMIENTO."
        )
        assert len(_atribuciones_falsas(texto, "030")) == 1

    def test_la_030_no_se_salva_con_lo_que_va_detras_de_la_y(self):
        """La cola nunca rescata al núcleo: la batería del 28-10 (N19-3) escribió
        «… QUE DISPONE QUE LOS ERRORES FORMLES SON SUBSANABLES Y NO IMPONEN RECHAZO
        DE FACTURACIÓN»; «LOS ERRORES … SON SUBSANABLES» se juzga solo."""
        texto = (
            "ESE HUS NO ACEPTA LA GLOSA. DE ACUERDO CON LA CIRCULAR 030/2013, QUE DISPONE QUE LOS "
            "ERRORES FORMALES SON SUBSANABLES Y NO IMPONEN RECHAZO DE FACTURACIÓN, SE SOLICITA EL "
            "LEVANTAMIENTO."
        )
        assert len(_atribuciones_falsas(texto, "030")) == 1

    @pytest.mark.parametrize(
        "frase",
        [
            # El caso 1 de la prueba a mano, tal cual (con la errata de la IA).
            "EN APLICACIÓN DE LA CIRCULAR 030/2013, LOS ERRORES FORMLES EN LA PRESENTACIÓN DE "
            "SOPORTES SON SUBSANABLES.",
            "SEGÚN LA CIRCULAR 030/2013 LOS ERRORES FORMALES NO SON CAUSAL DE GLOSA.",
            # «FACTURACIÓN» sí está en la 030: con la regla general no se acusaba.
            "LA CIRCULAR 030 DE 2013, QUE ESTABLECE QUE LOS ERRORES FORMALES EN LA FACTURACIÓN "
            "SON SUBSANABLES, RESPALDA ESTA RESPUESTA.",
            # Batería del 28-10, N24-1 y N19-1, tal cual.
            "ASÍ COMO LA CIRCULAR 030/2013 QUE ESTABLECE LA SUBSANABILIDAD DE ERRORES FORMLES EN "
            "LA FACTURACIÓN, SE RECHAZA LA IMPUGNACIÓN POR INEXISTENCIA DE EPICRISIS.",
            "Y DE ACUERDO CON LA CIRCULAR 030/2013, QUE DISPONE QUE LOS ERRORES FORMLES SON "
            "SUBSANABLES SIN IMPONER SANCIONES ADICIONALES, SE SOLICITA EL LEVANTAMIENTO.",
        ],
    )
    def test_la_030_con_errores_formales_se_acusa_en_cualquier_forma(self, frase):
        texto = "ESE HUS NO ACEPTA LA GLOSA. " + frase + " SE SOLICITA EL LEVANTAMIENTO."
        hallazgos = _atribuciones_falsas(texto, "030")
        assert len(hallazgos) == 1, hallazgos
        assert hallazgos[0]["severidad"] == "ALTA"
        assert "no trae ni una vez" in hallazgos[0]["detalle"]

    @pytest.mark.parametrize(
        "frase",
        [
            # Lo que la 030 sí trata, o lo que no se le atribuye a ella.
            "CONFORME A LA CIRCULAR 030 DE 2013, LA DEPURACIÓN DE CARTERA SE HACE EN MESAS DE "
            "ACLARACIÓN.",
            "LA CIRCULAR 030 DE 2013, QUE ESTABLECE EL PROCEDIMIENTO FORMAL DE ACLARACIÓN DE "
            "CUENTAS, SE APLICA.",
            "CONFORME A LA CIRCULAR 030/2013, Y AL DECRETO 4747 DE 2007, LOS ERRORES FORMALES SON "
            "SUBSANABLES.",
            "LA ENTIDAD AFIRMA QUE, SEGÚN LA CIRCULAR 030/2013, LOS ERRORES FORMALES NO SON "
            "SUBSANABLES.",
        ],
    )
    def test_lo_que_la_030_si_trata_o_no_se_le_atribuye_no_se_acusa(self, frase):
        texto = "ESE HUS NO ACEPTA LA GLOSA. " + frase + " SE SOLICITA EL LEVANTAMIENTO."
        assert _atribuciones_falsas(texto, "030") == []

    def test_lo_que_no_dice_la_030_se_comprueba_contra_su_texto(self):
        """El dato: cada raíz de «lo_que_no_dice» falta de verdad en el texto oficial."""
        import json
        import unicodedata
        from pathlib import Path

        import app.services.normativa_completa as nc

        ruta = Path(nc.__file__).resolve().parent.parent / "data" / "materias_de_las_normas.json"
        normas = json.loads(ruta.read_text(encoding="utf-8"))["normas"]
        con_dato = {k: v for k, v in normas.items() if v.get("lo_que_no_dice")}
        assert "CIRCULAR 030 DE 2013" in con_dato
        for clave, norma in con_dato.items():
            llano = "".join(
                c
                for c in unicodedata.normalize("NFKD", norma["texto"].lower())
                if not unicodedata.combining(c)
            )
            raices = [r for grupo in norma["lo_que_no_dice"]["raices"] for r in grupo]
            assert raices, clave
            for raiz in raices:
                assert raiz == raiz.lower() and raiz not in llano, (clave, raiz)
        assert nc._TODAS_LAS_NORMAS["CIRCULAR 030 DE 2013"]["materias_verificadas"]["no_dice"]

    def test_n14_vuelta_2_sigue_acusado_porque_la_2284_no_lo_dice(self):
        hallazgos = _atribuciones_falsas(N14_2_LO_ATRIBUIDO)
        assert len(hallazgos) == 1, hallazgos
        assert "QUE LA ENTIDAD DEMUESTRE LA INCONSISTENCIA" in hallazgos[0]["detalle"]


# ═══════════════════════════════════════════════════════════════════════
#  2 · El corrector de palabras: una lista fija, nada generado
# ═══════════════════════════════════════════════════════════════════════


def _corregir(texto: str):
    from app.services.palabras_mal_escritas import corregir_palabras_mal_escritas

    return corregir_palabras_mal_escritas(texto)


@pytest.mark.parametrize(
    "texto",
    [
        # Las cinco que el corrector generado cambiaba (verificación del 28-10).
        "LA ENTIDAD HA RESTADO $ 5.000 DEL VALOR FACTURADO.",  # → «PRESTADO»
        "SE SOLICITA QUE LA ENTIDAD EVOLUCIONE SU CRITERIO.",  # → «EVOLUCIONES»
        "DISPON DE LOS SOPORTES.",  # → «DISPONE»
        "LA OBERTURA DEL TRÁMITE.",  # → «COBERTURA»
        "LOS DERECHOS FORALES.",  # → «FORMALES»
        # Las que tampoco son erratas: palabras de verdad, a una letra de otra.
        "LA FORMA DEL ESCRITO Y EL HOSPITAL SOPORTA LA CARGA.",
        "LA CIRCULAR QUE CIRCULA Y LA RESPUESTA REPUESTA.",
        # Una errata que nadie vio en un escrito real no se adivina.
        "LOS SOPROTES DE LA FACTRUA.",
        # «SUJETIVA» que quería decir «SUBJETIVA» (segunda verificación del 28-10).
        "LA GLOSA OBEDECE A UNA APRECIACIÓN SUJETIVA AL MARGEN DE LA NORMA.",
        "UNA VALORACIÓN SUJETIVA A JUICIO DEL AUDITOR.",
    ],
)
def test_lo_que_existe_o_no_esta_en_la_lista_no_cambia(texto):
    assert _corregir(texto) == (texto, [])


@pytest.mark.parametrize(
    "mal,bien",
    [
        ("LOS ERRORES FORMLES", "LOS ERRORES FORMALES"),
        ("los errores formles", "los errores formales"),
        ("SON SUBSANBLES", "SON SUBSANABLES"),
        ("LA PRESENTACON DE SOPORTES", "LA PRESENTACIÓN DE SOPORTES"),
        ("LA RESOLUCON 2284", "LA RESOLUCIÓN 2284"),
        ("LA TARIFA SULETORIA SOAT PLENO", "LA TARIFA SUPLETORIA SOAT PLENO"),
        ("LA ALEGACIÓN DE INPERTINENCIA", "LA ALEGACIÓN DE IMPERTINENCIA"),
        ("NO CORRESPONDENTES A LOS AUTORIZADOS", "NO CORRESPONDIENTES A LOS AUTORIZADOS"),
        ("EL MANUAL ÚNICO DE GLosas", "EL MANUAL ÚNICO DE GLOSAS"),
    ],
)
def test_las_erratas_que_se_vieron_se_corrigen(mal, bien):
    texto, cambios = _corregir(mal)
    assert texto == bien
    assert len(cambios) == 1


def test_sujetiva_sin_la_a_no_se_adivina():
    """La palabra podía ser «SUBJETIVA»: no se adivina."""
    assert _corregir("UNA APRECIACIÓN SUJETIVA.") == ("UNA APRECIACIÓN SUJETIVA.", [])


@pytest.mark.parametrize(
    "frase",
    [
        "CON TARIFA SUJETIVA AL MANUAL SOAT PLENO",
        "EL ARTÍCULO 1602 DEL CÓDIGO CIVIL, QUE DISCUERNE «TODO CONTRATO»",
    ],
)
def test_lo_que_obliga_a_escoger_la_palabra_no_se_toca(frase):
    """P-137 (MG-16, 28-10-2026): el corrector solo arregla erratas que no dejan
    duda. «SUJETIVA» podía ser «SUJETA» o «SUBJETIVA», y «DISCUERNE», «DISPONE» o
    «DISCIERNE»: escoger cambia lo que dice el escrito que se radica."""
    assert _corregir(frase) == (frase, [])


def test_la_lista_es_fija_y_cada_errata_dice_donde_se_vio():
    from app.services import palabras_mal_escritas as pm

    assert not hasattr(pm, "_variantes")
    assert len(pm._ERRATAS_VISTAS) < 40
    for errata, (arreglo, donde) in pm._ERRATAS_VISTAS.items():
        assert errata.isupper() and arreglo and len(donde) > 10, errata


# ═══════════════════════════════════════════════════════════════════════
#  3 · El freno del cobro doble: el condicional dentro del tramo cuenta
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.parametrize(
    "texto",
    [
        # La fórmula que pide MG-01, tal como la reporta la verificación del 28-10.
        "EL HOSPITAL VERIFICARÁ LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS EN SUS REGISTROS Y, SI "
        "NO SE ACREDITA UNA NOTA DE EVOLUCIÓN POR CADA UNA, RECONOCERÁ EL VALOR CORRESPONDIENTE.",
        "LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS SERÁ REVISADA CONTRA LA HISTORIA CLÍNICA Y, EN "
        "CASO DE QUE NO SE PRUEBA LA SEGUNDA, EL HOSPITAL RECONOCERÁ EL VALOR.",
        "EL HOSPITAL CONTRASTARÁ LA ALEGADA FACTURACIÓN DE DOS CONSULTAS CON LAS NOTAS: SI NO SE "
        "EVIDENCIA LA SEGUNDA, RECONOCERÁ EL VALOR.",
        "EL HOSPITAL REVISARÁ LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS Y, CUANDO NO SE ACREDITA "
        "LA SEGUNDA NOTA, RECONOCERÁ EL VALOR.",
        "EL HOSPITAL REVISARÁ LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS Y, EN EL EVENTO EN QUE NO SE "
        "DEMUESTRA LA SEGUNDA, RECONOCERÁ EL VALOR.",
        "EL HOSPITAL REVISARÁ LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS Y, DE CONFIRMARSE QUE NO SE "
        "ACREDITA LA SEGUNDA, RECONOCERÁ EL VALOR.",
    ],
)
def test_lo_condicionado_dentro_del_tramo_no_niega(texto):
    from app.services.glosa_service import donde_niega_la_duplicidad

    assert donde_niega_la_duplicidad(texto) is None


@pytest.mark.parametrize(
    "texto",
    [
        # Caso 3 de la prueba a mano, tal cual.
        "DADO QUE LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS EL MISMO DÍA CON UN SOLO INFORME NO SE "
        "CORROBORA EN LOS DOCUMENTOS PRESENTADOS Y, POR LO TANTO, NO CONFIGURA DUPLICIDAD NI "
        "INCONSISTENCIA.",
        "LA ALEGADA FACTURACIÓN DE DOS CONSULTAS NO SE ACREDITA EN LOS REGISTROS DEL HOSPITAL.",
        # «SI BIEN» no es condicional.
        "SI BIEN LA ENTIDAD LO AFIRMA, LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS NO SE DEMUESTRA.",
        # Segunda verificación del 28-10 (37004611 los dejaba pasar): nada de esto
        # está en condicional, y MG-01 solo exceptúa lo condicionado.
        "ESE HUS NO ACEPTA LA GLOSA FA0201 POR VALOR OBJETADO DE $ 52.000, DADO QUE LA ENTIDAD "
        "ALEGA DOS CONSULTAS EL MISMO DÍA CUANDO EN REALIDAD NO EXISTE DUPLICIDAD ALGUNA.",
        "PUES AUN CUANDO LA ENTIDAD ALEGA DOS CONSULTAS EL MISMO DÍA NO EXISTE DUPLICIDAD.",
        "DADO QUE EN EL EVENTO DE ATENCIÓN DEL PACIENTE NO EXISTE DUPLICIDAD.",
        "CUANDO SE REVISAN LOS REGISTROS DEL HOSPITAL NO SE EVIDENCIA DUPLICIDAD ALGUNA EN LA "
        "FACTURACIÓN DE LAS CONSULTAS.",
        "SE SOLICITA A LA ENTIDAD QUE VERIFIQUE SI LAS DOS CONSULTAS FUERON PRESTADAS POR EL "
        "MISMO PROFESIONAL EN LA MISMA FECHA Y HORA DE ATENCIÓN PUES EN LOS REGISTROS DEL "
        "HOSPITAL NO EXISTE DUPLICIDAD.",
        # Repite la glosa con «CUANDO» o «SIEMPRE QUE» pegados: no abren una cláusula.
        "DADO QUE LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS EL MISMO DÍA CUANDO SOLO HAY UNA NOTA "
        "DE EVOLUCIÓN NO SE CORROBORA EN LOS DOCUMENTOS PRESENTADOS.",
        "LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS, QUE LA ENTIDAD OBJETA SIEMPRE QUE HAY UNA SOLA "
        "NOTA DE EVOLUCIÓN NO SE CORROBORA EN LOS REGISTROS.",
    ],
)
def test_lo_que_niega_sin_condicion_sigue_frenando(texto):
    from app.services.glosa_service import donde_niega_la_duplicidad

    assert donde_niega_la_duplicidad(texto) is not None


# ═══════════════════════════════════════════════════════════════════════
#  4 · El aviso de MG-12 no parte una cifra ni una palabra
# ═══════════════════════════════════════════════════════════════════════

ESCRITO_CASO_6 = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE DIFERENCIA EN EL VALOR DE LA CONSULTA, "
    "INTERPUESTA POR FAMISANAR EPS, RESPECTO DEL SERVICIO DE CONSULTA DE PRIMERA VEZ POR "
    "MEDICINA ESPECIALIZADA, CUPS 890202, POR VALOR OBJETADO DE $85.000. DADO QUE EL VALOR "
    "PACTADO EN EL CONTRATO S-13-1-03-1-04958 ES $254.500, CORRESPONDE A LA TARIFA PROPIA DEL "
    "ANEXO TARIFARIO 2026, Y EL TRÁMITE SE REALIZÓ EN 0 DÍAS HÁBILES DENTRO DEL PLAZO, LA "
    "RECLAMACIÓN ES IMPROCEDENTE. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _sin_puntos_suspensivos(frase: str) -> str:
    return frase.strip("…").strip()


def test_el_aviso_del_caso_6_lleva_la_cifra_entera():
    from app.services.contrato_sin_fecha import afirmaciones_del_contrato

    frases = afirmaciones_del_contrato(ESCRITO_CASO_6, eps="FAMISANAR EPS")
    assert frases
    assert any("$254.500" in f for f in frases), frases
    assert not any("$25…" in f for f in frases), frases


@pytest.mark.parametrize(
    "escrito",
    [
        ESCRITO_CASO_6,
        ESCRITO_CASO_6.replace("$254.500", "$ 254.500"),
        "ESE HUS NO ACEPTA LA GLOSA TA0201. CONFORME A LA TARIFA PACTADA EN EL CONTRATO "
        "S-13-1-03-1-04958 VIGENTE, EL VALOR DE LA CONSULTA DE PRIMERA VEZ POR MEDICINA "
        "ESPECIALIZADA CORRESPONDE A LO FACTURADO. SE SOLICITA EL LEVANTAMIENTO.",
    ],
)
def test_el_recorte_cae_entre_palabras(escrito):
    from app.services.contrato_sin_fecha import afirmaciones_del_contrato

    palabras = set(" ".join(escrito.split()).split())
    for frase in afirmaciones_del_contrato(escrito, eps="FAMISANAR EPS"):
        trozos = _sin_puntos_suspensivos(frase).split()
        # Cada pedazo del aviso es una palabra entera del escrito, y el signo
        # «$» nunca queda solo al final, separado de su cifra.
        assert all(t.rstrip(",;:") in {p.rstrip(",;:") for p in palabras} for t in trozos), frase
        assert trozos[-1] != "$", frase


# ═══════════════════════════════════════════════════════════════════════
#  El motor completo, con el escrito real: N18 vuelta 1 vuelve a LISTO
# ═══════════════════════════════════════════════════════════════════════


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _motor(monkeypatch, eps: str, glosa: str, escrito: str):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        return (
            f"<paciente>N/A</paciente><accion>REVISAR</accion><argumento>{escrito}</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999927",
    )
    return asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))


def test_n18_vuelta_1_por_el_motor_no_queda_no_listo_por_las_citas(monkeypatch):
    r = _motor(monkeypatch, "FAMISANAR EPS", GLOSA_N18, N18_1)
    issues = (r.verificacion_citas or {}).get("issues") or []
    assert not [i for i in issues if i["tipo"] == "ATRIBUCION_FALSA"], issues
    assert not any("citas" in m for m in (r.motivos_bloqueo or [])), r.motivos_bloqueo
    # «DE CONFIRMARSE UN DOBLE COBRO, RECONOCERÁ EL VALOR» es la fórmula de MG-01.
    assert not any("cobro doble" in m for m in (r.motivos_bloqueo or [])), r.motivos_bloqueo


# El motor entero, con la glosa del caso 3: lo que 37004611 dejaba LISTO.
@pytest.mark.parametrize(
    "negacion",
    [
        "DADO QUE LA ENTIDAD ALEGA DOS CONSULTAS EL MISMO DÍA CUANDO EN REALIDAD NO EXISTE "
        "DUPLICIDAD ALGUNA.",
        "DADO QUE LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS EL MISMO DÍA CUANDO SOLO HAY UNA NOTA "
        "DE EVOLUCIÓN NO SE CORROBORA EN LOS DOCUMENTOS PRESENTADOS.",
    ],
    ids=["cuando-en-realidad", "supuesta-con-cuando"],
)
def test_el_cobro_doble_negado_sin_condicion_queda_no_listo_por_el_motor(monkeypatch, negacion):
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR FAMISANAR "
        "EPS, RESPECTO DEL SERVICIO DE CONSULTA DE CONTROL POR ESPECIALISTA, CUPS 890302, POR "
        f"VALOR OBJETADO DE $ 52.000, {negacion} DE ACUERDO CON EL CÓDIGO DE COMERCIO ART. 871, "
        "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    r = _motor(monkeypatch, "FAMISANAR EPS", GLOSA_N18, escrito)
    assert r.bloqueado_para_radicar, r.motivos_bloqueo
    assert any("cobro doble" in m for m in (r.motivos_bloqueo or [])), r.motivos_bloqueo


GLOSA_CASO_1 = (
    "SO0801 - Ausencia o inconsistencia en soportes que evidencian la práctica del apoyo "
    "diagnóstico - NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA - CUPS 902210 - HEMOGRAMA "
    "IV - Valor objetado: $ 23.800"
)


def test_caso_1_tal_cual_por_el_motor_queda_no_listo_por_la_030(monkeypatch):
    """El caso 1 de la prueba a mano salió LISTO con «10 citas · 0 hallazgos»."""
    from tests.test_services.test_prueba_a_mano_2810_citas import ESCRITO_CASO_1

    r = _motor(monkeypatch, "NUEVA EPS", GLOSA_CASO_1, ESCRITO_CASO_1)
    issues = (r.verificacion_citas or {}).get("issues") or []
    falsas = [i for i in issues if i["tipo"] == "ATRIBUCION_FALSA" and "030" in (i["cita"] or "")]
    assert len(falsas) == 1, issues
    assert "ERRORES FORMALES" in falsas[0]["detalle"]  # ya con la errata corregida
    assert r.bloqueado_para_radicar
    assert any("citas" in m for m in (r.motivos_bloqueo or [])), r.motivos_bloqueo
