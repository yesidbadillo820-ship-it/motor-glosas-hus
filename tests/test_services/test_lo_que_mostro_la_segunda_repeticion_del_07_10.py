"""Lo que mostró la segunda repetición de las glosas grabadas (07-10-2026).

Yesid repitió en el PC, sin IA, las 205 glosas grabadas desde el 01-10, ya con
el #909 y el #912 (código 7ad5999f). Como el #912 retiró la red que les quitaba
las comillas a las citas que el revisor no encontraba (decisión de Yesid: «que
quede NO LISTO»), salieron 59 citas marcadas como falsas que antes quedaban
convertidas en paráfrasis. Leídas una por una:

- Unas 45 son inventadas de verdad («EL VALOR DE LA TARIFA SE DETERMINA CON
  BASE EN EL SALARIO MÍNIMO LEGAL VIGENTE»…). Quedan NO LISTO: es lo decidido.
- Dos son verdaderas y salían falsas (#275 y #285): el art. 168 de la Ley 100
  recortado con «…». La huella que toma el revisor (los primeros 60 caracteres
  y un pedazo del medio) juntaba los dos trozos, que en la ley no van seguidos.
- Otras son casi literales: el art. 87 del Decreto 2423 con «UNA» donde la
  norma dice «ALGUNA» (#157), la cláusula segunda del contrato del Dispensario
  sin la palabra «LEGALES» (#173). Están bien marcadas —una cita literal se
  copia igual—, pero el aviso decía «puede ser una cita inventada» y el
  auditor tenía que ir a buscar la norma para saber qué cambiaba. Ahora el
  aviso dice hasta dónde coincide y qué dice ahí la norma o el contrato.

Y dos cosas que se arreglan con el mismo cambio:
- El revisor buscaba las cláusulas con el nombre exacto de la entidad, y el
  prompt con el nombre parecido (Ronda 23: la glosa dice «COMPENSAR» y la
  cláusula está guardada como «COMPENSAR EPS»). La IA citaba al pie de la letra
  una cláusula que el revisor no veía.
- La repetición no decía el porqué de cada hallazgo nuevo, y tapaba el número
  del artículo del Decreto 780 («ARTÍCULO <NÚMERO>») y la palabra «soportes»
  cuando el campo del paciente decía «VER SOPORTES».
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]

# #275 (PROTEGER EPS, AU0101). La cita y lo que sigue, tal como salieron en la
# repetición; el renglón de arriba no salió en el informe y se escribe aquí.
ART_168_RECORTADO = (
    "CONFORME AL ARTÍCULO 168 DE LA LEY 100 DE 1993:\n"
    "«LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA… SU PRESTACIÓN NO REQUIERE "
    "CONTRATO NI ORDEN PREVIA», EL ARTÍCULO 23 DEL DECRETO 4747 DE 2007 ESTABLECE QUE LA "
    "VERIFICACIÓN DE DERECHOS ES PROCEDIMIENTO POSTERIOR Y NO PUEDE SER CAUSA DE NEGATIVA DE "
    "PAGO."
)
# #157 (DISPENSARIO, TA0801). El informe la cortó en «LA INSTIT»; se completa
# con la palabra que sigue en la norma.
ART_87_CON_UNA = (
    "EN VIRTUD DE LO ANTERIOR, SE FUNDAMENTA EN EL DECRETO 2423 DE 1996, QUE ESTABLECE QUE "
    "“POR LAS CIRCUNSTANCIAS DE ORDEN TECNOLÓGICO, CUANDO UNA INSTITUCIÓN PRESTADORA DE "
    "SERVICIOS DE SALUD REALICE UN PROCEDIMIENTO QUE NO SE ENCUENTRE DEFINIDO… SE RECONOCERÁ "
    "POR LA TARIFA QUE TENGA DEFINIDA LA INSTITUCIÓN”."
)
# La cláusula segunda del contrato 440-DIGSA/DMBUG-2025 como la citó el
# escrito del 10-09 (HUS0000541440, `test_clausula_citada_sin_retoques.py`).
CLAUSULA_SEGUNDA_440 = (
    "CLÁUSULA SEGUNDA - VALOR: PARA EFECTOS LEGALES, FISCALES Y PRESUPUESTALES, EL VALOR DEL "
    "PRESENTE CONTRATO ES POR LA SUMA DE TRES MIL DOSCIENTOS TREINTA Y CINCO MILLONES "
    "CINCUENTA MIL PESOS MCTE ($3.235.050.000), VALOR QUE SE ENCUENTRA RESPALDADO CON EL CDP "
    "NO 58925 DEL NUEVE (9) DE OCTUBRE DE 2025 POR CINCUENTA MIL PESOS M/CTE ($50.000), Y TRES "
    "MIL DOSCIENTOS TREINTA Y CINCO MILLONES DE PESOS M/CTE ($3.235.000.000)."
)
# #173 (DISPENSARIO, FA0201), tal como salió: sin «LEGALES,».
SEGUNDA_SIN_LEGALES = (
    "EL CONTRATO INDICA:\n«CLÁUSULA SEGUNDA - VALOR:\nPARA EFECTOS FISCALES Y PRESUPUESTALES, "
    "EL VALOR DEL PRESENTE CONTRATO ES POR LA SUMA DE TRES MIL DOSCIENTOS TREINTA Y CINCO "
    "MILLONES CINCUENTA MIL PESOS MCTE ($3.235.050.000)»."
)
# #189 (DISPENSARIO, TA0201): inventada de punta a punta.
INVENTADA = (
    "LA NORMA DISPONE: «EL VALOR DE LA TARIFA SE DETERMINA CON BASE EN EL SALARIO MÍNIMO "
    "LEGAL VIGENTE». SE SOLICITA EL LEVANTAMIENTO."
)

_SEMILLA = json.loads((RAIZ / "data" / "clausulas_contrato_base.json").read_text(encoding="utf-8"))
ACUERDO_COMPENSAR = next(
    c["texto_literal"] for c in _SEMILLA["clausulas"] if c["eps"] == "COMPENSAR EPS"
)


def _falsas(escrito: str, eps: str = "PROTEGER EPS", **k) -> list[dict]:
    from app.services.citation_verifier import verificar_citas

    r = verificar_citas(escrito, eps=eps, **k)
    return [i for i in r["issues"] if i["tipo"] == "CITA_LITERAL_FALSA"]


@pytest.fixture
def base_de_clausulas(monkeypatch):
    """Una base de prueba con las cláusulas que se le pasen, como en el PC."""
    import app.database as database
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.models.db import ClausulaContrato

    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    database.Base.metadata.create_all(motor)
    Sesion = sessionmaker(bind=motor)
    monkeypatch.setattr(database, "SessionLocal", Sesion)

    def cargar(*filas: dict) -> None:
        s = Sesion()
        for f in filas:
            s.add(ClausulaContrato(**f))
        s.commit()
        s.close()

    yield cargar
    motor.dispose()


class TestLosPuntosSuspensivosNoSeJuntan:
    @pytest.mark.parametrize("evidencia", [None, ""], ids=["sin-evidencia", "revision-final"])
    def test_el_art_168_recortado_es_verdadero(self, evidencia):
        assert _falsas(ART_168_RECORTADO, evidencia=evidencia) == []

    def test_con_el_primer_trozo_corto_tambien(self):
        escrito = (
            "LA LEY 100 DE 1993 DISPONE QUE LA ATENCIÓN DE URGENCIAS SE PRESTA «A TODAS LAS "
            "PERSONAS… SU PRESTACIÓN NO REQUIERE CONTRATO NI ORDEN PREVIA»."
        )
        assert _falsas(escrito, evidencia="") == []

    @pytest.mark.parametrize("evidencia", [None, ""], ids=["sin-evidencia", "revision-final"])
    def test_un_final_inventado_despues_de_los_puntos_sigue_marcado(self, evidencia):
        """Corto y todo, «SIN AUTORIZACIÓN PREVIA» no está en el art. 168."""
        escrito = (
            "EL ARTÍCULO 168 DE LA LEY 100 DE 1993 DISPONE: «LA ATENCIÓN INICIAL DE URGENCIAS "
            "DEBE SER PRESTADA… SIN AUTORIZACIÓN PREVIA»."
        )
        assert len(_falsas(escrito, evidencia=evidencia)) == 1

    def test_un_trozo_inventado_en_medio_sigue_marcado(self):
        escrito = (
            "EL ARTÍCULO 168 DE LA LEY 100 DE 1993 DISPONE: «LA ATENCIÓN INICIAL DE URGENCIAS "
            "DEBE SER PRESTADA… EN TODO CASO LA EPS DEBERÁ PAGARLA… SU PRESTACIÓN NO REQUIERE "
            "CONTRATO NI ORDEN PREVIA»."
        )
        falsas = _falsas(escrito)
        assert len(falsas) == 1
        assert "EN TODO CASO LA EPS" in falsas[0]["detalle"]


class TestElAvisoDiceDondeSeAparta:
    def test_el_art_87_con_una_palabra_cambiada(self):
        falsas = _falsas(ART_87_CON_UNA, eps="DISPENSARIO MEDICO", evidencia="")
        assert len(falsas) == 1
        detalle = falsas[0]["detalle"]
        assert "art. 87 del DECRETO 2423 DE 1996" in detalle
        assert "el escrito dice «UNA» donde la norma dice «ALGUNA»" in detalle
        assert "inventada" not in detalle

    def test_la_clausula_sin_una_palabra(self, base_de_clausulas):
        base_de_clausulas(
            {
                "eps": "DISPENSARIO MEDICO",
                "numero_clausula": "SEGUNDA",
                "tema": "TA",
                "titulo": "VALOR",
                "texto_literal": CLAUSULA_SEGUNDA_440,
            }
        )
        falsas = _falsas(SEGUNDA_SIN_LEGALES, eps="DISPENSARIO MEDICO", evidencia="")
        assert len(falsas) == 1
        detalle = falsas[0]["detalle"]
        assert "cláusula SEGUNDA del contrato" in detalle
        assert "al escrito le falta «LEGALES»" in detalle

    def test_la_clausula_copiada_igual_pasa(self, base_de_clausulas):
        base_de_clausulas(
            {
                "eps": "DISPENSARIO MEDICO",
                "numero_clausula": "SEGUNDA",
                "tema": "TA",
                "titulo": "VALOR",
                "texto_literal": CLAUSULA_SEGUNDA_440,
            }
        )
        fiel = SEGUNDA_SIN_LEGALES.replace("EFECTOS FISCALES", "EFECTOS LEGALES, FISCALES")
        assert _falsas(fiel, eps="DISPENSARIO MEDICO", evidencia="") == []

    def test_el_final_inventado_dice_lo_que_dice_la_norma(self):
        """N13-1 de la batería del 06-10: el art. 5 de la Res. 2284 con otro final."""
        escrito = (
            "EN VIRTUD DE LA RESOLUCIÓN 2284/2023, ARTÍCULO 5, SE ESTABLECE QUE «DE CONFORMIDAD "
            "CON LO ESTABLECIDO EN EL ARTÍCULO 2.5.3.4.3.3 DEL DECRETO NÚMERO 780 DE 2016, LAS "
            "ENTIDADES RESPONSABLES DE PAGO NO PODRÁN EXIGIR DOCUMENTACIÓN ADICIONAL NO PREVISTA "
            "EN EL MANUAL ÚNICO». POR LO TANTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        falsas = _falsas(escrito, eps="NUEVA EPS", evidencia="")
        assert len(falsas) == 1
        detalle = falsas[0]["detalle"]
        assert "art. 5 de la RESOLUCION 2284 DE 2023" in detalle
        assert "«DOCUMENTACIÓN ADICIONAL" in detalle
        assert "«QUE, PARA RADICAR LAS FACTURAS" in detalle

    @pytest.mark.parametrize(
        "cita",
        [
            # B09-3 y B07-1 de las baterías: el comienzo es el nombre del sistema.
            "EL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD GARANTIZA LA ATENCIÓN INTEGRAL A "
            "LOS AFILIADOS",
            # Juego dorado, 549506 c15: paráfrasis entre comillas.
            "EL DERECHO FUNDAMENTAL A LA SALUD ES GARANTIZADO POR EL ARTÍCULO 2 DE LA LEY "
            "1751/2015",
        ],
        ids=["nombre-del-sistema", "parafrasis"],
    )
    def test_un_comienzo_de_cajon_no_dice_de_donde_salio(self, cita):
        """Coinciden siete u ocho palabras con una norma, pero son las de su
        nombre o su primera frase: no se puede decir que la cita la copió."""
        falsas = _falsas(f"LA NORMA DISPONE: «{cita}».", eps="NUEVA EPS", evidencia="")
        assert len(falsas) == 1
        assert "inventada" in falsas[0]["detalle"]

    @pytest.mark.parametrize("evidencia", [None, ""], ids=["sin-evidencia", "revision-final"])
    def test_la_inventada_no_dice_que_coincide(self, evidencia):
        falsas = _falsas(INVENTADA, eps="DISPENSARIO MEDICO", evidencia=evidencia)
        assert len(falsas) == 1
        assert "coincide" not in falsas[0]["detalle"]
        assert "inventada" in falsas[0]["detalle"]


class TestLasClausulasSeBuscanComoLasBuscaElPrompt:
    ESCRITO = (
        "EL ACUERDO TARIFARIO DISPONE: «"
        + ACUERDO_COMPENSAR[:260].rsplit(" ", 1)[0].upper()
        + "». SE SOLICITA EL LEVANTAMIENTO."
    )
    FILA = {
        "eps": "COMPENSAR EPS",
        "numero_clausula": "Acuerdo Tarifario 2025",
        "tema": "TA",
        "titulo": "Tarifa pactada COMPENSAR",
        "texto_literal": ACUERDO_COMPENSAR,
    }

    def test_la_glosa_dice_compensar_y_la_clausula_esta_como_compensar_eps(self, base_de_clausulas):
        from app.services.glosa_ia_prompts import get_clausulas_para_glosa

        base_de_clausulas(self.FILA)
        # El prompt se la da a la IA…
        assert get_clausulas_para_glosa("COMPENSAR", "TA0201")
        # …y el revisor la encuentra.
        assert _falsas(self.ESCRITO, eps="COMPENSAR", evidencia="") == []

    def test_la_de_otra_entidad_no_cuenta(self, base_de_clausulas):
        base_de_clausulas(self.FILA)
        assert len(_falsas(self.ESCRITO, eps="FAMISANAR", evidencia="")) == 1

    @pytest.mark.parametrize(
        "pedida, guardadas, sale",
        [
            ("COMPENSAR", ["COMPENSAR EPS", "FAMISANAR"], "COMPENSAR EPS"),
            ("AURORA", ["SEGUROS DE VIDA AURORA S.A."], "SEGUROS DE VIDA AURORA S.A."),
            ("FAMISANAR EPS", ["FAMISANAR"], "FAMISANAR"),
            ("COMPENSAR EPS", ["COMPENSAR EPS", "COMPENSAR"], "COMPENSAR EPS"),
            ("NUEVA EPS", ["COMPENSAR EPS"], "NUEVA EPS"),
        ],
    )
    def test_la_regla_del_nombre(self, pedida, guardadas, sale):
        from app.services.citation_verifier import eps_de_las_clausulas

        assert eps_de_las_clausulas(pedida, guardadas) == sale


class TestLaRepeticionDiceElPorQue:
    @staticmethod
    def _r():
        from app.services import repeticion_glosas as rep

        return rep.Repeticion(
            glosa_id=157,
            factura="",
            codigo="TA0801",
            eps="DISPENSARIO MEDICO",
            grabada_el="2026-10-05",
            version_grabada="abc",
            estado="",
        )

    def test_el_hallazgo_nuevo_trae_su_explicacion(self):
        from app.services import repeticion_glosas as rep

        hallazgo = {
            "severidad": "ALTA",
            "tipo": "CITA_LITERAL_FALSA",
            "cita": "«POR LAS CIRCUNSTANCIAS…»",
            "detalle": "La cita coincide con el art. 87 del DECRETO 2423 DE 1996 hasta «…CUANDO».",
        }
        viejo = {"dictamen": "<p>A.</p>", "verificacion_citas": {"issues": []}}
        nuevo = {"dictamen": "<p>A.</p>", "verificacion_citas": {"issues": [hallazgo]}}
        informe = rep.resumen([rep.comparar(viejo, nuevo, self._r())], "abc")
        renglones = informe.splitlines()
        i = next(n for n, x in enumerate(renglones) if "hallazgo nuevo del verificador" in x)
        assert "art. 87 del DECRETO 2423 DE 1996" in renglones[i + 1]

    def test_el_numero_del_articulo_no_se_tapa(self):
        from app.services.repeticion_glosas import sin_paciente

        texto = sin_paciente(
            "EL ARTÍCULO 2.5.3.4.3.3 DEL DECRETO 780 DE 2016. CC 1.098.765.432.", ["N/A"]
        )
        assert "2.5.3.4.3.3" in texto
        assert "1.098.765.432" not in texto

    @pytest.mark.parametrize("campo", ["VER SOPORTES", "SEGÚN SOPORTES", "VER ANEXOS"])
    def test_un_campo_del_paciente_sin_nombre_no_tapa_palabras(self, campo):
        from app.services.repeticion_glosas import sin_paciente

        texto = sin_paciente("NO ESTUVIERA ENTRE LOS SOPORTES NI EN LOS ANEXOS", [campo])
        assert texto == "NO ESTUVIERA ENTRE LOS SOPORTES NI EN LOS ANEXOS"
