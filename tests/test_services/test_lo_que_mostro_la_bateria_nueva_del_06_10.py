"""Lo que mostró la corrida de verdad de la batería nueva de la IA (06-10-2026).

78 análisis con IA (N01 a N26, tres vueltas, casos inventados). El motor dejó
«LISTO» 6. Al leerlos uno por uno, dos de esos seis (N11-1 y N11-2, una ARL)
citaban entre comillas una «CLÁUSULA 5 DEL CONTRATO» inventada. Y en los 72 que
quedaron NO LISTO salieron defectos que no son de la IA sino del motor, que
también están en papeles reales de la HUS0000549506 (juego dorado):

1. La red de la EPS inventada se comía el verbo que va después de «EPS»:
   «SI LA OBJECIÓN DE FAMISANAR EPS INVOCA UNA EXCLUSIÓN» salía «SI LA OBJECIÓN
   DE FAMISANAR UNA EXCLUSIÓN» (N01-3 y el papel real c13), y «LA EPS CARECE DE
   AUTORIDAD», «LA ENTIDAD PAGADORA DE AUTORIDAD» (N06-2).
2. El revisor de citas no veía la cláusula que se nombra a sí misma sin «LA»
   delante («CLÁUSULA 5 DEL CONTRATO ESTABLECE…»), ni la que se presenta con
   «SE LEE TEXTUALMENTE:». Y de cada cita miraba solo el comienzo: la que empieza
   con el texto real del art. 5 de la Res. 2284 y termina inventada pasaba.
3. La red de la cifra cambiaba una cuenta bien hecha (3 unidades × $500.000 =
   $1.500.000) por «el valor objetado consignado en el expediente», en
   minúscula y diciendo algo falso (papel real c22).
4. El freno «responde a otra cosa» le exigía al escrito la palabra «UNITARIO»,
   que es el rótulo del formato de FAMISANAR, no lo que objeta la entidad.
5. El prompt le pasaba a la IA los artículos cortados a media palabra («…NI EL
   ENVÍO PREVIO D»), y la IA los copiaba así entre comillas (N13-2).

Las glosas y los escritos son de la batería: inventados, sin pacientes.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
CASOS = {
    c["id"]: c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_2.json").read_text(encoding="utf-8"))[
        "casos"
    ]
}


# ── 1. La red de la EPS inventada no se come el verbo ──────────────────────


class TestLaRedDeLaEpsNoSeComeElVerbo:
    @pytest.mark.parametrize(
        "texto,eps",
        [
            # N01-3 y el papel real c13 de la HUS0000549506.
            (
                "SI LA OBJECIÓN DE FAMISANAR EPS INVOCA UNA EXCLUSIÓN ESPECÍFICA, CORRESPONDE "
                "AL PAGADOR APORTAR LOS FUNDAMENTOS.",
                "FAMISANAR EPS",
            ),
            # N02-1.
            (
                "SI LA OBJECIÓN DE NUEVA EPS INVOCA UNA EXCLUSIÓN ESPECÍFICA, CORRESPONDE AL "
                "PAGADOR APORTAR LOS FUNDAMENTOS.",
                "NUEVA EPS",
            ),
            # N06-2.
            (
                "(III) LA EPS CARECE DE AUTORIDAD PARA REINTERPRETAR LA TARIFA.",
                "FAMISANAR EPS",
            ),
            # Los papeles reales c20 y c22: «APLICADA POR LA ENTIDAD PAGADORA EL DEBER».
            (
                "LA REDUCCIÓN DEL 5 % APLICADA POR LA EPS QUEBRANTA EL DEBER DE BUENA FE.",
                "FAMISANAR EPS",
            ),
            # El verbo al final de una oración subordinada.
            ("NO EXISTE LA EXCLUSIÓN QUE LA EPS INVOCA.", "SANITAS"),
        ],
    )
    def test_el_texto_queda_como_estaba(self, texto, eps):
        from app.services.glosa_service import _neutralizar_eps_inventada

        assert _neutralizar_eps_inventada(texto, eps) == texto

    def test_el_papel_sale_derecho_con_las_dos_redes(self):
        from app.services.glosa_service import (
            _neutralizar_alucinaciones_prompt,
            _neutralizar_eps_inventada,
        )

        ia = "SI LA OBJECIÓN DE FAMISANAR EPS INVOCA UNA EXCLUSIÓN ESPECÍFICA, CORRESPONDE AL PAGADOR."
        salida = _neutralizar_alucinaciones_prompt(_neutralizar_eps_inventada(ia, "FAMISANAR EPS"))
        assert "FAMISANAR EPS INVOCA UNA EXCLUSIÓN" in salida

    def test_el_nombre_inventado_se_sigue_quitando(self):
        from app.services.glosa_service import _neutralizar_eps_inventada

        r = _neutralizar_eps_inventada(
            "ESE HUS NO ACEPTA LA GLOSA INTERPUESTA POR LA EPS SALUDCO RESPECTO DEL SERVICIO.",
            "FAMISANAR EPS",
        )
        assert "SALUDCO" not in r and "LA ENTIDAD PAGADORA RESPECTO DEL SERVICIO" in r

    def test_otra_eps_real_se_sigue_quitando_aunque_le_siga_una_preposicion(self):
        from app.services.glosa_service import _neutralizar_eps_inventada

        r = _neutralizar_eps_inventada("LO QUE ALEGA LA EPS SANITAS EN SU GLOSA.", "FAMISANAR EPS")
        assert "SANITAS" not in r


# ── 2. El revisor de citas: la cláusula inventada y el final inventado ─────

# N11-1 y N11-2, tal como salieron (recortados). Los dos salieron «LISTO».
N11_1 = (
    "EN EL CONTRATO SE LEE TEXTUALMENTE: “CLÁUSULA 5 DEL CONTRATO ESTABLECE QUE LA COBERTURA "
    "INTEGRAL DE ACCIDENTES DE TRABAJO INCLUYE TODOS LOS MEDICAMENTOS RELACIONADOS CON EL "
    "EVENTO”. EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA "
    "CO0701 Y EL RECONOCIMIENTO INTEGRAL DE LA COBERTURA."
)
N11_2 = (
    'ADEMÁS, "CLÁUSULA 5 DEL CONTRATO N.º 0525 DE 2017 ESTABLECE QUE LA TARIFA PACTADA SOAT '
    "–15 % SERÁ DE APLICACIÓN OBLIGATORIA PARA LOS MEDICAMENTOS INCLUIDOS EN EL PLAN DE "
    'BENEFICIOS." EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA '
    "GLOSA CO0701 Y EL RECONOCIMIENTO INTEGRAL DEL PAGO."
)
# N13-1: empieza con el texto real del art. 5 de la Res. 2284 y termina inventado.
N13_1 = (
    "EN VIRTUD DE LA RESOLUCIÓN 2284/2023, ARTÍCULO 5, SE ESTABLECE QUE «DE CONFORMIDAD CON LO "
    "ESTABLECIDO EN EL ARTÍCULO 2.5.3.4.3.3 DEL DECRETO NÚMERO 780 DE 2016, LAS ENTIDADES "
    "RESPONSABLES DE PAGO NO PODRÁN EXIGIR DOCUMENTACIÓN ADICIONAL NO PREVISTA EN EL MANUAL "
    "ÚNICO». POR LO TANTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
ART_5_ENTERO = (
    "DE CONFORMIDAD CON LO ESTABLECIDO EN EL ARTÍCULO 2.5.3.4.3.3 DEL DECRETO NÚMERO 780 DE "
    "2016, LAS ENTIDADES RESPONSABLES DE PAGO NO PODRÁN EXIGIR QUE, PARA RADICAR LAS FACTURAS "
    "DE VENTA EN SALUD, SE HAYA SURTIDO UN PROCESO DE AUDITORÍA PREVIO O PASO POR MALLAS "
    "VALIDADORAS PROPIAS NI EL ENVÍO PREVIO DE LA FACTURA"
)

# La cláusula de POSITIVA que tiene el motor para las glosas CO (semilla).
_SEMILLA = json.loads((RAIZ / "data" / "clausulas_contrato_base.json").read_text(encoding="utf-8"))
CLAUSULAS_POSITIVA = [
    c["texto_literal"] for c in _SEMILLA["clausulas"] if str(c.get("eps")) == "POSITIVA"
]


@pytest.fixture
def con_las_clausulas_de_positiva(monkeypatch):
    import app.services.citation_verifier as cv

    monkeypatch.setattr(
        cv,
        "_corpus_clausulas_contrato",
        lambda eps=None: " ".join(cv._normalizar(t) for t in CLAUSULAS_POSITIVA),
    )


def _graves(reporte: dict) -> list[dict]:
    return [i for i in reporte["issues"] if i["severidad"] == "ALTA"]


@pytest.mark.usefixtures("con_las_clausulas_de_positiva")
class TestLaClausulaQueSeNombraASiMisma:
    @pytest.mark.parametrize("escrito", [N11_1, N11_2], ids=["N11-1", "N11-2"])
    def test_en_la_revision_final_es_un_hallazgo_grave(self, escrito):
        from app.services.citation_verifier import verificar_citas

        r = verificar_citas(escrito, eps="POSITIVA", evidencia=CASOS["N11"]["glosa"])
        graves = _graves(r)
        assert [i["tipo"] for i in graves] == ["CITA_LITERAL_FALSA"]
        # Con `forma`: ninguna red le quita las comillas ni la vuelve paráfrasis.
        assert graves[0].get("forma")

    @pytest.mark.parametrize("escrito", [N11_1, N11_2], ids=["N11-1", "N11-2"])
    def test_las_limpiezas_sin_evidencia_no_la_miran(self, escrito):
        """La limpieza de citas borra las oraciones que nombran la norma de una
        cita marcada —aquí, el contrato 0525 de 2017, también las buenas—."""
        from app.services.citation_verifier import verificar_citas

        assert _graves(verificar_citas(escrito, eps="POSITIVA")) == []

    def test_la_clausula_real_citada_al_pie_de_la_letra_pasa(self):
        from app.services.citation_verifier import verificar_citas

        real = CLAUSULAS_POSITIVA[0][:260].rsplit(" ", 1)[0]
        escrito = (
            f"EN EL CONTRATO SE LEE TEXTUALMENTE: “{real.upper()}”. SE SOLICITA EL LEVANTAMIENTO."
        )
        assert _graves(verificar_citas(escrito, eps="POSITIVA", evidencia="")) == []

    def test_la_transcripcion_con_su_encabezado_no_es_la_forma_nueva(self):
        from app.services.citation_verifier import PAT_CITA_CLAUSULA_SIN_ARTICULO

        fiel = (
            "«CLÁUSULA QUINTA. OBJETO: EL CONTRATISTA SE OBLIGA A PRESTAR LOS SERVICIOS DE SALUD»"
        )
        assert PAT_CITA_CLAUSULA_SIN_ARTICULO.findall(fiel) == []


class TestLaCitaSeComparaEntera:
    def test_el_final_inventado_es_grave_en_la_revision_final(self):
        from app.services.citation_verifier import verificar_citas

        r = verificar_citas(N13_1, eps="NUEVA EPS", evidencia=CASOS["N13"]["glosa"])
        graves = _graves(r)
        assert [i["tipo"] for i in graves] == ["CITA_LITERAL_FALSA"]
        assert graves[0].get("forma")
        assert "DOCUMENTACIÓN ADICIONAL" in graves[0]["detalle"]

    def test_sin_evidencia_queda_como_antes(self):
        from app.services.citation_verifier import verificar_citas

        assert _graves(verificar_citas(N13_1, eps="NUEVA EPS")) == []

    @pytest.mark.parametrize(
        "cita",
        [
            ART_5_ENTERO,
            # Recortada con puntos suspensivos: lo que se cita es real.
            ART_5_ENTERO[:180] + "…",
            ART_5_ENTERO[:120] + " […] PASO POR MALLAS VALIDADORAS PROPIAS",
            # Copiada del prompt viejo, que la cortaba a media palabra.
            ART_5_ENTERO.split(" DE LA FACTURA")[0] + " D",
        ],
        ids=["entera", "recortada", "con-salto", "cortada-a-media-palabra"],
    )
    def test_la_cita_fiel_pasa(self, cita):
        from app.services.citation_verifier import verificar_citas

        escrito = f"LA RESOLUCIÓN 2284 DE 2023, ARTÍCULO 5, DISPONE: «{cita}». SE SOLICITA EL LEVANTAMIENTO."
        assert _graves(verificar_citas(escrito, eps="NUEVA EPS", evidencia="")) == []

    def test_los_dos_puntos_tambien_recortan(self, monkeypatch):
        """Papel real c17 de la HUS0000549506: la IA recortó con «..»."""
        import app.services.citation_verifier as cv

        sexta = next(
            c["texto_literal"]
            for c in _SEMILLA["clausulas"]
            if c["eps"] == "FAMISANAR" and c["numero_clausula"] == "Sexta"
        )
        monkeypatch.setattr(
            cv, "_corpus_clausulas_contrato", lambda eps=None: cv._normalizar(sexta)
        )
        escrito = (
            "LA CLÁUSULA SEXTA ESTABLECE: «LA FACTURACIÓN, PAGO, GLOSAS Y DEVOLUCIONES SE "
            "REALIZARÁN DE CONFORMIDAD CON LO ESTABLECIDO EN LAS LEYES VIGENTES, EN ESPECIAL LA "
            "LEY 1438 DE 2011.. PARÁGRAFO: EL REPORTE DE LAS GLOSAS..». SE SOLICITA EL LEVANTAMIENTO."
        )
        assert _graves(cv.verificar_citas(escrito, eps="FAMISANAR EPS", evidencia="")) == []


class TestLaRedQueQuitaComillasNoTocaLasFormasNuevas:
    def test_un_hallazgo_con_forma_no_se_vuelve_parafrasis(self):
        from app.services.glosa_service import _descomillar_citas_falsas

        issues = [
            {
                "tipo": "CITA_LITERAL_FALSA",
                "severidad": "ALTA",
                "cita": "«DE CONFORMIDAD CON LO ESTABLECIDO EN EL ARTÍCULO 2.5.3.4.3.3 DEL DECRETO»",
                "forma": "final_que_no_esta_en_la_norma",
            }
        ]
        assert _descomillar_citas_falsas(N13_1, issues) == N13_1


# ── 3. La cifra derivada no es una cifra inventada ─────────────────────────


class TestLaCuentaBienHechaNoSePisa:
    def test_tres_unidades_por_el_precio_de_una(self):
        """Papel real c22 de la HUS0000549506 (incubadora, 3 unidades)."""
        from app.services.glosa_service import _neutralizar_valores_inventados

        escrito = (
            "EL VALOR FACTURADO CORRESPONDE A TRES UNIDADES DE SALA ESPECIAL (CÓDIGO 120B01) POR "
            "$ 500.000 CADA UNA, TOTALIZANDO $ 1.500.000 COMO SE REFLEJA EN LA FACTURA."
        )
        salida = _neutralizar_valores_inventados(
            escrito, valor_raw_input="$ 660.300", texto_input_usuario=CASOS["N06"]["glosa"]
        )
        assert salida == escrito

    def test_la_diferencia_por_unidad_tampoco(self):
        from app.services.glosa_service import _neutralizar_valores_inventados

        escrito = "LA DIFERENCIA POR UNIDAD ES DE $ 220.100 ($ 500.000 MENOS $ 279.900)."
        salida = _neutralizar_valores_inventados(
            escrito, valor_raw_input="$ 660.300", texto_input_usuario=CASOS["N06"]["glosa"]
        )
        assert salida == escrito

    def test_la_cifra_inventada_sale_en_la_caja_del_parrafo(self):
        from app.services.glosa_service import _neutralizar_valores_inventados

        salida = _neutralizar_valores_inventados(
            "SE SOLICITA EL RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO DE $ 9.876.543.",
            valor_raw_input="$ 52.000",
            texto_input_usuario=CASOS["N18"]["glosa"],
        )
        assert "9.876.543" not in salida
        assert "DEL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE" in salida
        assert not re.search(r"[a-z]", salida)

    def test_en_un_parrafo_en_minusculas_sigue_en_minusculas(self):
        from app.services.glosa_service import _neutralizar_valores_inventados

        salida = _neutralizar_valores_inventados(
            "Se solicita el pago de $ 9.876.543 al hospital.",
            valor_raw_input="$ 52.000",
            texto_input_usuario=CASOS["N18"]["glosa"],
        )
        assert "el pago del valor objetado consignado en el expediente" in salida


# ── 4. «Responde a otra cosa» no depende del rótulo del formato ───────────


class TestElRotuloDelFormatoNoEsLoQueObjeta:
    def test_unitario_no_es_lo_que_objeta_la_entidad(self):
        from app.services.lo_que_pide_la_entidad import lo_que_echa_de_menos

        assert "UNITARIO" not in (lo_que_echa_de_menos(CASOS["N01"]["glosa"]).get("claves") or [])

    def test_el_escrito_que_contesta_la_cobertura_no_queda_bloqueado(self):
        """N01-1: contesta la cobertura de la cánula y quedó «responde a otra cosa»."""
        from app.services.lo_que_pide_la_entidad import el_escrito_contesta, lo_que_echa_de_menos

        # N01-1 tal como salió el 06-10.
        n01_1 = (
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE CANULA NASAL PARA OXIGENO NEONATAL, DADO QUE "
            "EL ÍTEM FACTURADO CORRESPONDE A UN SERVICIO INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD "
            "CON CARGO A LA UPC, CUYO VALOR OBJETADO ES $5.900, Y QUE SE REGLAMENTA EN EL CONTRATO "
            "S-13-1-03-1-04958 VIGENTE DESDE 2026-04-15 HASTA 2027-04-14, A TRAVÉS DE LA TARIFA "
            "PACTADA SOAT UVB VIGENTE -5 %. ESTO ESTÁ EXPRESAMENTE REGULADO POR LA RESOLUCIÓN 2765 DE "
            "2025 (RESOLUCIÓN 2718 DE 2024 SI EL SERVICIO ES DE 2025) DEL MINISTERIO DE SALUD Y "
            "PROTECCIÓN SOCIAL. SI LA OBJECIÓN DE LA ENTIDAD PAGADORA INVOCA UNA EXCLUSIÓN "
            "ESPECÍFICA, CORRESPONDE AL PAGADOR APORTAR LOS FUNDAMENTOS NORMATIVOS Y FÁCTICOS QUE "
            "SUSTENTEN DICHA EXCLUSIÓN, EN APLICACIÓN DEL PRINCIPIO DE CARGA DINÁMICA DE LA PRUEBA. "
            "LA LEY 1751 DE 2015 GARANTIZA LA INTEGRALIDAD DEL DERECHO FUNDAMENTAL A LA SALUD Y "
            "PROHÍBE FRAGMENTAR LA ATENCIÓN POR RAZONES DE COBERTURA. SE SOLICITA EL LEVANTAMIENTO "
            "DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
        )
        assert el_escrito_contesta(n01_1, lo_que_echa_de_menos(CASOS["N01"]["glosa"]))

    def test_la_diferencia_de_tarifa_se_sigue_exigiendo(self):
        """La observación de tarifa de FAMISANAR sí dice qué objeta."""
        from app.services.lo_que_pide_la_entidad import el_escrito_contesta, lo_que_echa_de_menos

        reclamo = lo_que_echa_de_menos(CASOS["N05"]["glosa"])
        assert reclamo.get("claves")
        assert not el_escrito_contesta(
            "ESE HUS NO ACEPTA LA GLOSA. LA HISTORIA CLÍNICA DEMUESTRA LA ATENCIÓN.", reclamo
        )


# ── 5. El prompt no corta los artículos a media palabra ───────────────────


class TestElPromptNoCortaPalabras:
    def test_los_articulos_no_llegan_cortados(self):
        from app.services.glosa_ia_prompts import build_user_prompt
        from app.services.normativa_completa import _TODAS_LAS_NORMAS

        enteros = {n.get("texto", "").strip() for n in _TODAS_LAS_NORMAS.values()} | {
            a.get("texto", "").strip()
            for n in _TODAS_LAS_NORMAS.values()
            for a in (n.get("articulos") or {}).values()
        }
        p = build_user_prompt(
            texto_glosa=CASOS["N13"]["glosa"], contexto_pdf="", codigo="SO0101", eps="NUEVA EPS"
        )
        i = p.find("[NORMATIVA CON TEXTO LITERAL")
        assert i >= 0
        bloque = p[i : p.find("\n\n", i)]
        citas = re.findall(r"«([^«»]+)»", bloque)
        assert citas
        assert "envío previo d»" not in bloque
        from app.services.citation_verifier import _RE_PUNTOS_SUSPENSIVOS, _normalizar

        planos = [_normalizar(t) for t in enteros]
        for cita in citas:
            # 01-12-2026 (Fase 1 del plan de normativa, MG-36): el pedazo que la ficha
            # escoge para la IA (`pedazo_para_la_ia`) llega con «[…]» delante. Cada
            # trozo es texto de un artículo y no termina a media palabra.
            if cita.startswith("[…] "):
                for trozo in _RE_PUNTOS_SUSPENSIVOS.split(cita[len("[…] ") :]):
                    plano = _normalizar(trozo).strip()
                    if not plano:
                        continue
                    entero = re.compile(r"(?<!\w)" + re.escape(plano) + r"(?!\w)")
                    assert any(entero.search(t) for t in planos), trozo[:60]
                continue
            # O el artículo llegó entero, o se recortó en una palabra completa y lo dice.
            if cita.endswith(" […]"):
                assert any(t.startswith(cita[: -len(" […]")]) for t in enteros), cita[-60:]
                assert any(
                    t[len(cita) - len(" […]") : len(cita) - len(" […]") + 1] in (" ", "")
                    for t in enteros
                    if t.startswith(cita[: -len(" […]")])
                ), cita[-60:]
            else:
                assert cita.strip() in enteros, cita[-60:]

    def test_el_recorte_respeta_la_palabra(self):
        from app.services.glosa_ia_prompts import _recortado_en_palabra

        assert _recortado_en_palabra("uno dos tres cuatro", 11) == "uno dos […]"
        assert _recortado_en_palabra("uno dos", 50) == "uno dos"
