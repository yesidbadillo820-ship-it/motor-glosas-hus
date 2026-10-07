"""La limpieza de cláusulas respeta las que están en la base (decisión de Yesid, 07-10-2026).

`_clausulas_transcritas_sin_respaldo` borra la oración que transcribe una
cláusula cuando entre los soportes no llegó el PDF del contrato. Lo hacía
también con las cláusulas que el motor tiene cargadas en su base, y que él
mismo le da a la IA para que las cite: escribía «Inventar la redacción de una
cláusula…», y era falso. Estaba anotado desde el 25-09; con el #912, que retiró
la red que les quitaba las comillas antes, pasó en dos glosas de la repetición
del 07-10 (#174 y #305).

Yesid decidió: «que respete las cláusulas que están en la base». Si la copia no
es exacta, la revisión de citas lo dice y el escrito queda NO LISTO.
"""

from __future__ import annotations

import inspect
import json
import re
from pathlib import Path

import pytest

from app.services.glosa_service import (
    _clausulas_cargadas,
    _clausulas_transcritas_sin_respaldo,
)

RAIZ = Path(__file__).resolve().parents[2]

# GL-4639 (25-09): la cláusula quinta del contrato 440-DIGSA/DMBUG-2025 tal como
# la escribió la IA. Ese día se comprobó que está cargada en la base del PC.
QUINTA_440 = (
    "CLÁUSULA QUINTA. - PLAZO Y LUGAR DE EJECUCIÓN: EL PLAZO DE EJECUCIÓN DEL CONTRATO SERÁ "
    "CONTADO A PARTIR DE LA FIRMA DEL ACTA DE INICIO HASTA 30 DE JULIO DE 2026 Y/O HASTA "
    "AGOTAR PRESUPUESTO, LO PRIMERO QUE OCURRA. LA EJECUCIÓN DEL CONTRATO SE LLEVARÁ A CABO "
    "EN EL DOMICILIO LEGAL DEL CONTRATISTA, ES DECIR EN LAS INSTALACIONES DE LA EMPRESA SOCIAL "
    "DEL ESTADO HOSPITAL UNIVERSITARIO DE SANTANDER."
)
# La cláusula segunda como la citó el escrito del 10-09 (HUS0000541440). La
# última oración es supuesta: no se tiene el texto completo de la base del PC,
# y la #174 la citó después de unos puntos suspensivos.
SEGUNDA_440 = (
    "CLÁUSULA SEGUNDA - VALOR: PARA EFECTOS LEGALES, FISCALES Y PRESUPUESTALES, EL VALOR DEL "
    "PRESENTE CONTRATO ES POR LA SUMA DE TRES MIL DOSCIENTOS TREINTA Y CINCO MILLONES "
    "CINCUENTA MIL PESOS MCTE ($3.235.050.000), VALOR QUE SE ENCUENTRA RESPALDADO CON EL CDP "
    "NO 58925 DEL NUEVE (9) DE OCTUBRE DE 2025. TODOS LOS PRECIOS PACTADOS DE LA TARIFA SE "
    "ENTIENDEN FIJOS Y POR LO TANTO NO ESTÁN SUJETOS A NINGUNA CLASE DE REAJUSTE."
)
PETICION = (
    "EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA AU0101 Y "
    "EL RECONOCIMIENTO INTEGRAL DEL VALOR OBJETADO."
)
# Lo que llegó como soporte: una factura, ningún contrato.
SIN_CONTRATO = "═══ DOCUMENTO: FEV_900006037_HUS538275.pdf ═══\nFACTURA"


def _escrito(
    cita: str, antes: str = "ADEMÁS, SE CITA TEXTUALMENTE LA CLÁUSULA QUINTA DEL CONTRATO: "
) -> str:
    return f"EL SERVICIO SE PRESTÓ DENTRO DEL CONTRATO. {antes}«{cita}»\n\n{PETICION}"


def _fila(eps: str, numero: str, texto: str) -> dict:
    return {
        "eps": eps,
        "numero_clausula": numero,
        "tema": "NN",
        "titulo": "",
        "texto_literal": texto,
    }


@pytest.fixture
def base(monkeypatch):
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


class TestLaClausulaDeLaBaseSeQueda:
    def test_la_quinta_del_dispensario(self, base):
        base(_fila("DISPENSARIO MEDICO", "QUINTA", QUINTA_440))
        escrito = _escrito(QUINTA_440)
        assert _clausulas_transcritas_sin_respaldo(
            escrito, SIN_CONTRATO, eps="DISPENSARIO MEDICO"
        ) == (escrito, [])

    def test_recortada_con_puntos_suspensivos(self, base):
        """#174 de la repetición del 07-10."""
        base(_fila("DISPENSARIO MEDICO", "SEGUNDA", SEGUNDA_440))
        escrito = _escrito(
            "CLÁUSULA SEGUNDA - VALOR:... TODOS LOS PRECIOS PACTADOS DE LA TARIFA SE ENTIENDEN "
            "FIJOS Y POR LO TANTO NO ESTÁN SUJETOS A NINGUNA CLASE DE REAJUSTE.",
            antes="EN VIRTUD DE LA CLÁUSULA SEGUNDA DEL CONTRATO SE CITA TEXTUALMENTE: ",
        )
        assert _clausulas_transcritas_sin_respaldo(
            escrito, SIN_CONTRATO, eps="DISPENSARIO MEDICO"
        ) == (escrito, [])

        from app.services.citation_verifier import verificar_citas

        falsas = [
            i
            for i in verificar_citas(escrito, eps="DISPENSARIO MEDICO", evidencia="")["issues"]
            if i["tipo"] == "CITA_LITERAL_FALSA"
        ]
        assert falsas == [], "copiada al pie de la letra, el revisor tampoco la marca"

    def test_con_el_nombre_parecido_de_la_entidad(self, base):
        """La glosa dice «COMPENSAR EPS» y la base la guarda como «COMPENSAR»."""
        base(_fila("COMPENSAR", "QUINTA", QUINTA_440))
        escrito = _escrito(QUINTA_440)
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="COMPENSAR EPS") == (
            escrito,
            [],
        )


class TestLaCopiaQueNoEsExactaSeBorraYDiceQueNoCoincide:
    def test_la_segunda_sin_legales(self, base):
        """#173 de la repetición: la cláusula segunda sin la palabra «LEGALES».

        Sale de la base, pero mal copiada. Dos rondas de revisión adversarial
        mostraron que dejarla con la esperanza de que el revisor la marque abre
        huecos; se borra como antes, y el aviso dice qué no coincidía.
        """
        base(_fila("DISPENSARIO MEDICO", "SEGUNDA", SEGUNDA_440))
        escrito = _escrito(
            "CLÁUSULA SEGUNDA - VALOR: PARA EFECTOS FISCALES Y PRESUPUESTALES, EL VALOR DEL "
            "PRESENTE CONTRATO ES POR LA SUMA DE TRES MIL DOSCIENTOS TREINTA Y CINCO MILLONES "
            "CINCUENTA MIL PESOS MCTE ($3.235.050.000)",
            antes="EL CONTRATO INDICA EN SU CLÁUSULA SEGUNDA: ",
        )
        diferencias: list = []
        limpio, borrados = _clausulas_transcritas_sin_respaldo(
            escrito, SIN_CONTRATO, eps="DISPENSARIO MEDICO", diferencias=diferencias
        )
        assert borrados and "PRESUPUESTALES" not in limpio
        assert any("al escrito le falta «LEGALES»" in d for d in diferencias), diferencias

        # Con el contrato entre los soportes la limpieza no corre: el revisor la marca.
        from app.services.citation_verifier import verificar_citas

        falsas = [
            i
            for i in verificar_citas(escrito, eps="DISPENSARIO MEDICO", evidencia="")["issues"]
            if i["tipo"] == "CITA_LITERAL_FALSA"
        ]
        assert len(falsas) == 1 and falsas[0]["severidad"] == "ALTA"
        assert "al escrito le falta «LEGALES»" in falsas[0]["detalle"]


class TestLoQueNoEstaEnLaBaseSeSigueBorrando:
    INVENTADA = (
        "LAS PARTES ACUERDAN QUE EL PAGADOR RECONOCERÁ EL CIEN POR CIENTO DE LO FACTURADO SIN "
        "LUGAR A GLOSA ALGUNA"
    )

    def test_inventada_con_la_base_cargada(self, base):
        base(_fila("DISPENSARIO MEDICO", "QUINTA", QUINTA_440))
        limpio, borrados = _clausulas_transcritas_sin_respaldo(
            _escrito(self.INVENTADA), SIN_CONTRATO, eps="DISPENSARIO MEDICO"
        )
        assert borrados
        assert "CIEN POR CIENTO" not in limpio
        assert PETICION in limpio

    def test_la_de_otra_entidad(self, base):
        base(_fila("FAMISANAR EPS", "QUINTA", QUINTA_440))
        _, borrados = _clausulas_transcritas_sin_respaldo(
            _escrito(QUINTA_440), SIN_CONTRATO, eps="DISPENSARIO MEDICO"
        )
        assert borrados

    def test_sin_clausulas_cargadas(self, base):
        _, borrados = _clausulas_transcritas_sin_respaldo(
            _escrito(QUINTA_440), SIN_CONTRATO, eps="DISPENSARIO MEDICO"
        )
        assert borrados

    def test_sin_decir_la_entidad_se_limpia_como_antes(self, base):
        base(_fila("DISPENSARIO MEDICO", "QUINTA", QUINTA_440))
        _, borrados = _clausulas_transcritas_sin_respaldo(_escrito(QUINTA_440), SIN_CONTRATO)
        assert borrados

    def test_un_comienzo_de_la_clausula_con_otro_contenido(self, base):
        """Empieza como la quinta y sigue con otra cosa: no sale de la base."""
        base(_fila("DISPENSARIO MEDICO", "QUINTA", QUINTA_440))
        cita = (
            "CLÁUSULA QUINTA. - PLAZO Y LUGAR DE EJECUCIÓN: EL PAGADOR RECONOCERÁ TODOS LOS "
            "SERVICIOS SIN AUTORIZACIÓN PREVIA Y SIN LUGAR A GLOSAS DE NINGUNA CLASE"
        )
        _, borrados = _clausulas_transcritas_sin_respaldo(
            _escrito(cita), SIN_CONTRATO, eps="DISPENSARIO MEDICO"
        )
        assert borrados


class TestLaMismaBaseParaTodos:
    def test_los_numeros_cargados_con_el_nombre_parecido(self, base):
        """La red de los números de cláusula (OT-001) busca igual que el prompt."""
        base(_fila("COMPENSAR", "Acuerdo Tarifario 2025", QUINTA_440))
        assert _clausulas_cargadas("COMPENSAR EPS") == {"ACUERDO TARIFARIO 2025"}
        assert _clausulas_cargadas("FAMISANAR EPS") == set()

    def test_el_motor_le_pasa_la_entidad_a_la_limpieza(self):
        from app.services import glosa_service

        fuente = inspect.getsource(glosa_service)
        assert re.search(
            r"_clausulas_transcritas_sin_respaldo\(\s*dictamen,\s*contexto_pdf or \"\",\s*"
            r"eps=str\(data\.eps or \"\"\)",
            fuente,
        ), "sin la entidad, la limpieza vuelve a borrar las cláusulas de la base"
        assert "_aviso_de_clausulas_borradas(len(_clau_borradas), _clau_diferencias)" in fuente
        (aviso,) = glosa_service._aviso_de_clausulas_borradas(1, [None])
        assert "no está entre las cláusulas cargadas en el motor" in aviso


# ─────────────────────────────────────────────────────────────────────────────
# Lo que encontró la revisión adversarial del mismo día (12 revisores). La
# primera versión respetaba la cláusula con solo mirar su comienzo, y el revisor
# de citas no veía las citas de cláusula entre comillas curvas o sin verbo: una
# cláusula real con el final inventado podía quedar en un escrito LISTO.
# ─────────────────────────────────────────────────────────────────────────────

_SEMILLA = json.loads((RAIZ / "data" / "clausulas_contrato_base.json").read_text(encoding="utf-8"))
_CATALOGO = {"SEGUROS DE VIDA AURORA S.A.": "AURORA", "COMPENSAR EPS": "COMPENSAR"}


def _de_la_semilla(*entidades: str) -> list[dict]:
    """Las cláusulas de la semilla, bajo la clave con que las guarda el PC."""
    return [
        _fila(_CATALOGO.get(c["eps"], c["eps"]), c["numero_clausula"], c["texto_literal"])
        | {"titulo": c.get("titulo") or "", "tema": c.get("tema") or "NN"}
        for c in _SEMILLA["clausulas"]
        if _CATALOGO.get(c["eps"], c["eps"]) in entidades
    ]


OCTAVA_3_EXACTA = (
    "EL NO CUMPLIMIENTO DE LOS PLAZOS ESTIPULADOS EN LA PRESENTE CLÁUSULA NO EXONERA A AURORA "
    "S.A. DE CANCELAR LOS SERVICIOS EFECTIVAMENTE PRESTADOS DE ACUERDO CON LOS CRITERIOS DE "
    "RACIONALIDAD Y PERTINENCIA PARA SU PAGO"
)
# El final dice lo contrario de la cláusula real.
OCTAVA_3_FINAL_INVENTADO = (
    "EL NO CUMPLIMIENTO DE LOS PLAZOS ESTIPULADOS EN LA PRESENTE CLÁUSULA NO EXONERA A AURORA "
    "S.A. DE CANCELAR LOS SERVICIOS EFECTIVAMENTE PRESTADOS, SIN QUE PUEDA OPONER GLOSAS DE "
    "PERTINENCIA UNA VEZ VENCIDO EL TÉRMINO PACTADO"
)
FORMAS = {
    "coma-curvas": "DE ACUERDO CON LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO SUSCRITO CON LA ASEGURADORA, “{c}”.",
    "dice-curvas": "LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO DICE: “{c}”.",
    "expresa-rectas": 'LA CLÁUSULA OCTAVA DEL CONTRATO EXPRESA: "{c}".',
    "establece-lo-siguiente": "LA CLÁUSULA OCTAVA DEL CONTRATO ESTABLECE LO SIGUIENTE: “{c}”.",
    "sin-verbo": "EN LA CLÁUSULA OCTAVA DEL CONTRATO: “{c}”.",
    "se-transcribe": "DE LA CLÁUSULA OCTAVA DEL CONTRATO SE TRANSCRIBE: “{c}”.",
    "segun-curvas": "SEGÚN LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO, “{c}”.",
    "chevrones": "LA CLÁUSULA OCTAVA DEL CONTRATO SEÑALA QUE «{c}».",
}


def _escrito_aurora(forma: str, cita: str) -> str:
    return f"LA GLOSA NO PROCEDE. {FORMAS[forma].format(c=cita)}\n\n{PETICION}"


def _graves_de_cita(escrito: str, eps: str) -> list[dict]:
    from app.services.citation_verifier import verificar_citas

    return [
        i
        for i in verificar_citas(escrito, eps=eps, evidencia=SIN_CONTRATO)["issues"]
        if i["tipo"] == "CITA_LITERAL_FALSA" and i["severidad"] == "ALTA"
    ]


@pytest.mark.parametrize("forma", list(FORMAS))
class TestElFinalInventadoNoSeQueda:
    def test_la_limpieza_la_borra(self, base, forma):
        base(*_de_la_semilla("AURORA"))
        limpio, borrados = _clausulas_transcritas_sin_respaldo(
            _escrito_aurora(forma, OCTAVA_3_FINAL_INVENTADO), SIN_CONTRATO, eps="AURORA"
        )
        assert borrados
        assert "VENCIDO EL TÉRMINO PACTADO" not in limpio

    def test_y_si_se_quedara_el_revisor_la_marca(self, base, forma):
        """Con el contrato entre los soportes la limpieza no corre: el revisor
        tiene que verla en cualquier forma."""
        base(*_de_la_semilla("AURORA"))
        graves = _graves_de_cita(_escrito_aurora(forma, OCTAVA_3_FINAL_INVENTADO), "AURORA")
        assert len(graves) == 1
        assert "SIN QUE PUEDA OPONER GLOSAS" in graves[0]["detalle"]

    def test_la_copia_exacta_se_queda_y_pasa(self, base, forma):
        base(*_de_la_semilla("AURORA"))
        escrito = _escrito_aurora(forma, OCTAVA_3_EXACTA)
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA") == (
            escrito,
            [],
        )
        assert _graves_de_cita(escrito, "AURORA") == []


class TestLaCopiaCasiExactaEnCualquierForma:
    def test_una_palabra_cambiada_entre_comillas_curvas(self, base):
        base(*_de_la_semilla("AURORA"))
        cita = OCTAVA_3_EXACTA.replace("CRITERIOS DE RACIONALIDAD", "CRITERIOS DE OPORTUNIDAD")
        escrito = _escrito_aurora("segun-curvas", cita)
        diferencias: list = []
        _, borrados = _clausulas_transcritas_sin_respaldo(
            escrito, SIN_CONTRATO, eps="AURORA", diferencias=diferencias
        )
        assert borrados
        assert any("«OPORTUNIDAD» donde el contrato dice «RACIONALIDAD»" in d for d in diferencias)
        graves = _graves_de_cita(escrito, "AURORA")
        assert len(graves) == 1
        assert (
            "el escrito dice «OPORTUNIDAD» donde el contrato dice «RACIONALIDAD»"
            in (graves[0]["detalle"])
        )

    def test_una_clausula_larga_con_una_palabra_cambiada_al_final(self, base):
        """Más de 800 letras: el patrón de los chevrones no llegaba hasta ahí."""
        larga = ("LAS PARTES ACUERDAN EL PROCEDIMIENTO DE AUDITORÍA DE CUENTAS. " * 14) + (
            "EL PAGO SE HARÁ DENTRO DE LOS TREINTA DÍAS SIGUIENTES A LA RADICACIÓN."
        )
        base(_fila("AURORA", "Novena", larga))
        cita = larga.replace("TREINTA DÍAS", "NOVENTA DÍAS").rstrip(".")
        assert len(cita) > 800
        escrito = _escrito_aurora("chevrones", cita).replace("OCTAVA", "NOVENA")
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA")[1]
        graves = _graves_de_cita(escrito, "AURORA")
        assert len(graves) == 1
        assert "«NOVENTA» donde el contrato dice «TREINTA»" in graves[0]["detalle"]


class TestCadaCitaYCadaTrozoCuentan:
    def test_una_cita_real_no_ampara_a_otra_inventada_en_la_misma_oracion(self, base):
        base(*_de_la_semilla("AURORA"))
        escrito = (
            f"LA CLÁUSULA OCTAVA DEL CONTRATO DISPONE «{OCTAVA_3_EXACTA}» Y AGREGA “LAS PARTES "
            "ACUERDAN QUE AURORA S.A. NO PODRÁ GLOSAR LOS SERVICIOS DE URGENCIAS NI EXIGIR "
            f"AUTORIZACIÓN PREVIA PARA SU PAGO”.\n\n{PETICION}"
        )
        _, borrados = _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA")
        assert borrados

    def test_trozos_cortos_inventados_despues_de_los_puntos(self, base):
        base(*_de_la_semilla("AURORA"))
        cita = f"{OCTAVA_3_EXACTA}… SIN GLOSA… NI DEVOLUCIÓN"
        escrito = _escrito_aurora("sin-verbo", cita)
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA")[1]
        assert len(_graves_de_cita(escrito, "AURORA")) == 1

    def test_un_trozo_casi_igual_no_ampara_a_otro_inventado(self, base):
        base(_fila("DISPENSARIO MEDICO", "SEGUNDA", SEGUNDA_440))
        cita = (
            "CLÁUSULA SEGUNDA - VALOR: PARA EFECTOS FISCALES Y PRESUPUESTALES, EL VALOR DEL "
            "PRESENTE CONTRATO ES POR LA SUMA DE TRES MIL DOSCIENTOS TREINTA Y CINCO MILLONES… "
            "LA ENTIDAD NO PODRÁ GLOSAR LOS SERVICIOS FACTURADOS POR EL HOSPITAL NI DESCONTAR "
            "VALOR ALGUNO"
        )
        _, borrados = _clausulas_transcritas_sin_respaldo(
            _escrito(cita, antes="EL CONTRATO DICE EN SU CLÁUSULA SEGUNDA: "),
            SIN_CONTRATO,
            eps="DISPENSARIO MEDICO",
        )
        assert borrados


class TestElNumeroYElEncabezadoDeLaClausula:
    def test_el_encabezado_adentro_con_la_base_sin_encabezado(self, base):
        """La semilla guarda el texto sin encabezado; la IA lo copia adentro."""
        base(*_de_la_semilla("AURORA"))
        escrito = _escrito(
            f"CLÁUSULA OCTAVA, NUMERAL 3: {OCTAVA_3_EXACTA}",
            antes="SE CITA TEXTUALMENTE LA CLÁUSULA OCTAVA DEL CONTRATO: ",
        )
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA") == (
            escrito,
            [],
        )
        assert _graves_de_cita(escrito, "AURORA") == []

    def test_el_texto_de_la_octava_presentado_como_la_decima(self, base):
        base(*_de_la_semilla("AURORA"))
        escrito = _escrito(
            OCTAVA_3_EXACTA, antes="LA CLÁUSULA DÉCIMA QUINTA DEL CONTRATO ESTABLECE: "
        )
        _, borrados = _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA")
        assert borrados

    def test_el_encabezado_adentro_con_otro_numero(self, base):
        base(*_de_la_semilla("AURORA"))
        escrito = _escrito(
            f"CLÁUSULA DÉCIMA: {OCTAVA_3_EXACTA}", antes="LA CLÁUSULA DEL CONTRATO DICE: "
        )
        _, borrados = _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA")
        assert borrados

    @pytest.mark.parametrize(
        "texto, numeros",
        [
            ("LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO DICE: ", {8}),
            ("SEGÚN LA CLÁUSULA DÉCIMA PRIMERA ", {11}),
            ("SEGÚN LA CLÁUSULA DECIMOQUINTA ", {15}),
            ("CONFORME A LA CLÁUSULA N° 5 DEL CONTRATO, ", {5}),
            ("LA CLÁUSULA OCTAVA, EN CONCORDANCIA CON LA CLÁUSULA PRIMERA, DICE: ", {8, 1}),
            ("EL CONTRATO ESTABLECE: ", set()),
            ("LA CLÁUSULA ² DEL CONTRATO DICE: ", set()),
        ],
    )
    def test_los_numeros_que_nombra_la_oracion(self, texto, numeros):
        from app.services.citation_verifier import numeros_de_clausula_citados

        assert numeros_de_clausula_citados(texto) == numeros


class TestLasCitasVerdaderasQueSalianFalsas:
    @pytest.mark.parametrize(
        "referencia",
        ["ART. 168 LEY 100 DE 1993: ", "LEY 100 DE 1993, ART. 168: "],
        ids=["como-la-escribe-el-prompt", "la-norma-primero"],
    )
    def test_la_referencia_adentro_de_las_comillas(self, referencia):
        from app.services.citation_verifier import verificar_citas

        escrito = (
            f"ASÍ LO DISPONE LA LEY: «{referencia}LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER "
            "PRESTADA EN FORMA OBLIGATORIA POR TODAS LAS ENTIDADES PÚBLICAS Y PRIVADAS QUE "
            "PRESTEN SERVICIOS DE SALUD»."
        )
        falsas = [
            i
            for i in verificar_citas(escrito, eps="NUEVA EPS", evidencia="")["issues"]
            if i["tipo"] == "CITA_LITERAL_FALSA"
        ]
        assert falsas == []

    def test_el_articulo_con_puntos_del_decreto_780(self):
        from app.services.citation_verifier import verificar_citas
        from app.services.normativa_completa import _TODAS_LAS_NORMAS

        real = _TODAS_LAS_NORMAS["DECRETO 780 DE 2016"]["articulos"]["2.5.3.4.3.3"]["texto"]
        trozo = real[:200].rsplit(" ", 1)[0].upper()
        escrito = f"«ARTÍCULO 2.5.3.4.3.3 DEL DECRETO 780 DE 2016: {trozo}». SE SOLICITA EL PAGO."
        falsas = [
            i
            for i in verificar_citas(escrito, eps="NUEVA EPS", evidencia="")["issues"]
            if i["tipo"] == "CITA_LITERAL_FALSA"
        ]
        assert falsas == []

    @pytest.mark.parametrize(
        "cita",
        [
            "LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA EN FORMA OBLIGATORIA… "
            "(SUBRAYADO FUERA DE TEXTO)",
            "LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA . . . SU PRESTACIÓN NO "
            "REQUIERE CONTRATO NI ORDEN PREVIA",
            "LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA (. . .) SU PRESTACIÓN NO "
            "REQUIERE CONTRATO NI ORDEN PREVIA",
        ],
        ids=["subrayado", "puntos-espaciados", "puntos-espaciados-en-parentesis"],
    )
    def test_anotaciones_y_recortes_de_quien_cita(self, cita):
        from app.services.citation_verifier import verificar_citas

        escrito = f"EL ARTÍCULO 168 DE LA LEY 100 DE 1993 DISPONE: «{cita}»."
        for evidencia in (None, ""):
            falsas = [
                i
                for i in verificar_citas(escrito, eps="NUEVA EPS", evidencia=evidencia)["issues"]
                if i["tipo"] == "CITA_LITERAL_FALSA"
            ]
            assert falsas == [], evidencia


class TestLosAvisosDicenLaVerdad:
    def test_la_cifra_sale_entera(self, base):
        base(_fila("DISPENSARIO MEDICO", "SEGUNDA", SEGUNDA_440))
        cita = SEGUNDA_440[:260].replace("$3.235.050.000", "$3.235.000.000").rsplit(" ", 1)[0]
        graves = _graves_de_cita(
            _escrito(cita, antes="EL CONTRATO DICE EN SU CLÁUSULA SEGUNDA: "), "DISPENSARIO MEDICO"
        )
        assert len(graves) == 1
        assert "«$3.235.000.000» donde el contrato dice «$3.235.050.000»" in graves[0]["detalle"]

    def test_el_cambio_en_la_primera_palabra(self):
        """Antes mostraba el final del trozo, que sí está en la norma, y partía
        «LEY 1122» en «122»."""
        from app.services.citation_verifier import verificar_citas

        escrito = (
            "EL ARTÍCULO 57 DE LA LEY 1438 DE 2011 DISPONE: «LOS ENTIDADES RESPONSABLES DEL PAGO "
            "DE SERVICIOS DE SALUD DENTRO DE LOS VEINTE (20) DÍAS HÁBILES SIGUIENTES A LA "
            "PRESENTACIÓN DE LA FACTURA CON TODOS SUS SOPORTES, FORMULARÁN Y COMUNICARÁN A LOS "
            "PRESTADORES DE SERVICIOS DE SALUD LAS GLOSAS A CADA FACTURA»."
        )
        graves = [
            i
            for i in verificar_citas(escrito, eps="NUEVA EPS", evidencia="")["issues"]
            if i["tipo"] == "CITA_LITERAL_FALSA"
        ]
        assert len(graves) == 1
        assert (
            "al comienzo, el escrito dice «LOS» donde la norma dice «LAS»" in (graves[0]["detalle"])
        )

    def test_nombra_la_clausula_y_no_la_ley_que_repite(self, base):
        base(*_de_la_semilla("POLICIA NACIONAL"))
        quinta = next(
            c["texto_literal"]
            for c in _SEMILLA["clausulas"]
            if c["eps"] == "POLICIA NACIONAL" and c["numero_clausula"].startswith("Quinta")
        )
        cuerpo = quinta.split(":", 1)[1].strip()[:230].rsplit(" ", 1)[0].upper()
        # (No «TREINTA (30) DÍAS»: así lo dice, de verdad, el art. 23 del Decreto 4747.)
        cita = cuerpo.replace("FORMULARÁN Y COMUNICARÁN", "FORMULARÁN Y NOTIFICARÁN")
        assert cita != cuerpo
        graves = _graves_de_cita(
            f"LA CLÁUSULA QUINTA DEL CONTRATO CON LA POLICÍA NACIONAL ESTABLECE: «{cita}».",
            "POLICIA NACIONAL",
        )
        assert len(graves) == 1
        assert "la cláusula Quinta (Forma de Pago)" in graves[0]["detalle"]


class TestLasOtrasRedesRespetanLaBase:
    def test_un_numero_de_clausula_que_no_esta_cargado_se_quita(self, base):
        """«5» no es la cláusula «Acuerdo Tarifario 2025»."""
        from app.services.glosa_service import _neutralizar_clausulas_sin_respaldo

        base(*_de_la_semilla("COMPENSAR"))
        salida = _neutralizar_clausulas_sin_respaldo(
            "CONFORME A LA CLÁUSULA 5 DEL CONTRATO, EL PAGO PROCEDE.", "COMPENSAR EPS", ""
        )
        assert "CLÁUSULA 5" not in salida

    def test_la_eps_nombrada_antes_de_la_palabra_eps(self):
        from app.services.glosa_service import _neutralizar_eps_inventada

        texto = (
            "«CONFORME AL ACUERDO TARIFARIO E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER – "
            "COMPENSAR EPS VIGENCIA 2025 (NOTIFICADO EL 13 DE ENERO DE 2025)»"
        )
        assert _neutralizar_eps_inventada(texto, "COMPENSAR") == texto


class TestElPorQueDeLaRepeticion:
    def test_el_porque_es_el_del_hallazgo_nuevo(self):
        """Dos hallazgos con la misma cita recortada: el porqué del nuevo no es
        el del que ya estaba (revisión adversarial)."""
        from app.services import repeticion_glosas as rep

        def h(detalle: str) -> dict:
            return {
                "severidad": "ALTA",
                "tipo": "CITA_LITERAL_FALSA",
                "cita": "«LA MISMA CITA…»",
                "detalle": detalle,
            }

        r = rep.Repeticion(
            glosa_id=1,
            factura="",
            codigo="TA0201",
            eps="X",
            grabada_el="2026-10-07",
            version_grabada="abc",
            estado="",
        )
        for orden in ([h("A"), h("B")], [h("B"), h("A")]):
            viejo = {"dictamen": "<p>A.</p>", "verificacion_citas": {"issues": [h("A")]}}
            nuevo = {"dictamen": "<p>A.</p>", "verificacion_citas": {"issues": orden}}
            assert rep.comparar(viejo, nuevo, r).por_que_de_los_nuevos == ["B"]


# ─────────────────────────────────────────────────────────────────────────────
# Segunda ronda de la revisión adversarial (9 revisores). De aquí salió la regla
# de respetar solo la copia exacta.
# ─────────────────────────────────────────────────────────────────────────────


class TestLaSegundaRonda:
    @pytest.mark.parametrize("conector", ["Y AGREGA", "Y QUE", "; ASIMISMO,"])
    def test_una_segunda_cita_alterada_en_la_misma_oracion(self, base, conector):
        base(*_de_la_semilla("AURORA"))
        alterada = OCTAVA_3_EXACTA.replace("NO EXONERA", "SÍ EXONERA")
        escrito = (
            f"LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO DISPONE “{OCTAVA_3_EXACTA}” "
            f"{conector} “{alterada}”.\n\n{PETICION}"
        )
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA")[1]
        graves = _graves_de_cita(escrito, "AURORA")
        assert any("«SÍ»" in g["detalle"] for g in graves), graves

    def test_comillas_curvas_con_un_trozo_real_entre_chevrones(self, base):
        base(*_de_la_semilla("AURORA"))
        escrito = (
            "SEGÚN LA CLÁUSULA OCTAVA, NUMERAL 3, “LAS PARTES ACUERDAN QUE EL VENCIMIENTO DE LOS "
            "PLAZOS DE AUDITORÍA «NO EXONERA A AURORA S.A. DE CANCELAR LOS SERVICIOS "
            "EFECTIVAMENTE PRESTADOS» Y OBLIGA AL PAGO DEL CIEN POR CIENTO SIN GLOSA ALGUNA”."
            f"\n\n{PETICION}"
        )
        limpio, borrados = _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA")
        assert borrados and "CIEN POR CIENTO" not in limpio
        assert len(_graves_de_cita(escrito, "AURORA")) == 1

    def test_una_cita_corta_alterada(self, base):
        base(*_de_la_semilla("AURORA"))
        escrito = (
            "SEGÚN LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO, EL VENCIMIENTO DE LOS PLAZOS "
            f"“SÍ EXONERA A AURORA S.A.” DE PAGAR.\n\n{PETICION}"
        )
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA")[1]
        assert len(_graves_de_cita(escrito, "AURORA")) == 1

    def test_la_clausula_penal_vigesima_octava(self, base):
        base(*_de_la_semilla("AURORA"))
        penal = next(
            c["texto_literal"]
            for c in _SEMILLA["clausulas"]
            if c["numero_clausula"].startswith("Vigésima Octava")
        )
        cita = penal[:200].rsplit(" ", 1)[0].upper()
        escrito = _escrito(cita, antes="LA CLÁUSULA VIGÉSIMA OCTAVA DEL CONTRATO ESTABLECE: ")
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA") == (
            escrito,
            [],
        )

    def test_una_cita_exacta_que_empieza_con_un_numero(self, base):
        base(*_de_la_semilla("DISPENSARIO MEDICO"))
        escrito = _escrito(
            "22 DÍAS HÁBILES PARA LA RADICACIÓN EN LA PLATAFORMA DE LA FIRMA AUDITORA DESIGNADA "
            "POR LA DIRECCIÓN DE SANIDAD EJÉRCITO",
            antes="SEGÚN LA CLÁUSULA TERCERA DEL CONTRATO, EL CONTRATISTA TENDRÁ ",
        )
        assert _clausulas_transcritas_sin_respaldo(
            escrito, SIN_CONTRATO, eps="DISPENSARIO MEDICO"
        ) == (escrito, [])

    def test_la_oracion_que_nombra_dos_clausulas(self, base):
        base(*_de_la_semilla("AURORA"))
        escrito = _escrito(
            OCTAVA_3_EXACTA,
            antes="LA CLÁUSULA OCTAVA, NUMERAL 3, EN CONCORDANCIA CON LA CLÁUSULA PRIMERA, ESTABLECE: ",
        )
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA") == (
            escrito,
            [],
        )

    def test_dos_trozos_de_la_misma_clausula_en_renglones_distintos(self, base):
        base(*_de_la_semilla("AURORA"))
        cita = (
            f"{OCTAVA_3_EXACTA}… LOS SOPORTES MÍNIMOS SON: FACTURA ELECTRÓNICA DE ACUERDO CON LAS "
            "DISPOSICIONES DE LA DIAN"
        )
        escrito = _escrito(cita, antes="LA CLÁUSULA OCTAVA DEL CONTRATO ESTABLECE: ")
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA") == (
            escrito,
            [],
        )

    @pytest.mark.parametrize(
        "encabezado",
        ["CLÁUSULA N° 8, NUMERAL 3: ", "CLÁUSULA OCTAVA, NUMERAL TERCERO: "],
    )
    def test_mas_formas_del_encabezado(self, base, encabezado):
        base(*_de_la_semilla("AURORA"))
        escrito = _escrito(
            encabezado + OCTAVA_3_EXACTA,
            antes="SE CITA TEXTUALMENTE LA CLÁUSULA OCTAVA DEL CONTRATO: ",
        )
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA") == (
            escrito,
            [],
        )
        assert _graves_de_cita(escrito, "AURORA") == []

    def test_oportuna_no_esta_en_inoportuna(self, base):
        base(*_de_la_semilla("SALUD MIA"))
        escrito = (
            "LA CLÁUSULA NOVENA, PARÁGRAFO CUARTO, DEL CONTRATO ESTABLECE QUE LA SOLICITUD "
            "“OPORTUNA O PARCIAL DE LAS RESPECTIVAS AUTORIZACIONES, NO EXONERA A LA EPS DE "
            "CANCELAR LOS SERVICIOS EFECTIVAMENTE PRESTADOS”."
        )
        assert len(_graves_de_cita(escrito, "SALUD MIA")) == 1


class TestLaSegundaRondaEnElRevisor:
    def _falsas(self, escrito: str, evidencia=""):
        from app.services.citation_verifier import verificar_citas

        return [
            i
            for i in verificar_citas(escrito, eps="NUEVA EPS", evidencia=evidencia)["issues"]
            if i["tipo"] == "CITA_LITERAL_FALSA"
        ]

    def test_la_anotacion_no_esconde_lo_que_falta(self):
        escrito = (
            "EL ARTÍCULO 168 DE LA LEY 100 DE 1993 DISPONE: «LA ATENCIÓN INICIAL DE URGENCIAS "
            "DEBE SER PRESTADA (SUBRAYADO FUERA DE TEXTO) POR TODAS LAS ENTIDADES PÚBLICAS Y "
            "PRIVADAS QUE PRESTEN SERVICIOS DE SALUD»."
        )
        assert len(self._falsas(escrito)) == 1

    @pytest.mark.parametrize(
        "cola",
        ["… ETC.", " [ÉNFASIS AÑADIDO]", " (SUBRAYAS NUESTRAS)", "… ART. 168"],
    )
    def test_colas_que_no_son_texto_de_la_norma(self, cola):
        escrito = (
            "EL ARTÍCULO 168 DE LA LEY 100 DE 1993 DISPONE: «LA ATENCIÓN INICIAL DE URGENCIAS "
            f"DEBE SER PRESTADA EN FORMA OBLIGATORIA{cola}»."
        )
        assert self._falsas(escrito) == []

    def test_el_grado_y_el_numero(self, base):
        """«N°» frente a «n.°» del contrato; «1°» frente a «1.» del decreto."""
        base(*_de_la_semilla("PPL"))
        from app.services.citation_verifier import verificar_citas

        escrito = (
            "LA CLÁUSULA 1 DEL OTROSÍ 26 DISPONE: «PRORROGAR EL PLAZO DE EJECUCIÓN DEL CONTRATO N° "
            "IPS-001B-2022 SUSCRITO ENTRE EL PATRIMONIO AUTÓNOMO FIDEICOMISO FONDO NACIONAL DE "
            "SALUD PPL»."
        )
        assert [
            i
            for i in verificar_citas(escrito, eps="PPL", evidencia="")["issues"]
            if i["tipo"] == "CITA_LITERAL_FALSA"
        ] == []
        decreto = (
            "EL ARTÍCULO 11 DEL DECRETO 4747 DE 2007 ESTABLECE: «PARÁGRAFO 1°. EL PROCEDIMIENTO "
            "DE VERIFICACIÓN DE DERECHOS SERÁ POSTERIOR A LA SELECCIÓN Y CLASIFICACIÓN DEL "
            "PACIENTE»."
        )
        assert self._falsas(decreto) == []

    def test_las_comillas_rectas_se_emparejan_bien(self):
        escrito = (
            'CONFORME A LA CLÁUSULA QUINTA DEL CONTRATO, EL "PRESTADOR" DEBE ENTREGAR LA FACTURA '
            'CON EL "RIPS" Y LOS SOPORTES.'
        )
        assert self._falsas(escrito) == []

    @pytest.mark.parametrize(
        "cita",
        [
            "EL ARTÍCULO 2.5.3.4.3.3 DEL DECRETO 780 DE 2016 PROHÍBE TODA GLOSA POR SOPORTES. LAS "
            "ENTIDADES RESPONSABLES DE PAGO NO PODRÁN EXIGIR QUE",
            "LEY 1438 DE 2011, ARTÍCULO 57: LA GLOSA TARDÍA ES NULA",
        ],
        ids=["referencia-que-se-come-el-invento", "corta-sin-la-referencia"],
    )
    def test_la_referencia_no_esconde_un_invento(self, cita):
        escrito = f"LA RESOLUCIÓN 2284 DE 2023 DISPONE: «{cita}»."
        assert len(self._falsas(escrito)) == 1

    def test_un_numero_voladito_no_tumba_la_revision(self, base):
        base(*_de_la_semilla("AURORA"))
        escrito = _escrito(f"CLÁUSULA ³ - VALOR: {OCTAVA_3_EXACTA}", antes="LA CLÁUSULA ² DICE: ")
        _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA")
        _graves_de_cita(escrito, "AURORA")

    def test_n22_2_no_dice_que_copia_otra_norma(self):
        """Batería del 06-10: inventada, y se parece a la Ley 1755 por casualidad."""
        escrito = (
            "«LAS GLOSAS DEBERÁN RESOLVERSE DENTRO DE LOS DIEZ (10) DÍAS HÁBILES» (ART. 57 LEY "
            "1438 DE 2011)."
        )
        falsas = self._falsas(escrito)
        assert len(falsas) == 1
        assert "copia" not in falsas[0]["detalle"]

    def test_el_cambio_adivinado_no_se_inventa_lo_que_dice_el_texto(self, base):
        base(*_de_la_semilla("POLICIA NACIONAL"))
        quinta = next(
            c["texto_literal"]
            for c in _SEMILLA["clausulas"]
            if c["eps"] == "POLICIA NACIONAL" and c["numero_clausula"].startswith("Quinta")
        )
        cuerpo = quinta.split(":", 1)[1].strip()[:230].rsplit(" ", 1)[0].upper()
        cita = cuerpo.replace("LAS ENTIDADES RESPONSABLES DEL PAGO", "LOS PRESTADORES", 1)
        graves = _graves_de_cita(
            f"LA CLÁUSULA QUINTA DEL CONTRATO ESTABLECE: «{cita}».", "POLICIA NACIONAL"
        )
        assert len(graves) == 1
        assert "DEL PAGO" not in graves[0]["detalle"]

    def test_una_clausula_larga_y_repetitiva_no_vuelve_lento_el_analisis(self, base):
        import time

        repetitiva = "LA PRESTACIÓN SE RIGE POR LO DISPUESTO EN EL ARTÍCULO DE LA LEY " * 80
        base(_fila("AURORA", "Novena", repetitiva))
        citas = " ".join(
            f"LA CLÁUSULA NOVENA DICE: «{repetitiva[:400].replace('LEY', 'NORMA', 1 + n)}»."
            for n in range(10)
        )
        inicio = time.monotonic()
        _graves_de_cita(citas, "AURORA")
        _clausulas_transcritas_sin_respaldo(citas, SIN_CONTRATO, eps="AURORA")
        assert time.monotonic() - inicio < 3


class TestLaEpsQueSigueAOtraEps:
    def test_otra_eps_conocida_se_sigue_quitando(self):
        from app.services.glosa_service import _neutralizar_eps_inventada

        salida = _neutralizar_eps_inventada(
            "LA ENTIDAD PROMOTORA DE SALUD EPS SANITAS S.A.S. GLOSÓ EL SERVICIO.", "SALUD TOTAL"
        )
        assert "SANITAS" not in salida


# ─────────────────────────────────────────────────────────────────────────────
# Tercera ronda de la revisión adversarial (9 revisores, 6 hallazgos confirmados
# y 21 más sin verificar). Casi todo venía de la misma pieza: las comillas se
# emparejaban con un patrón (del mismo tipo, de 20 letras o más, sin comillas
# adentro). Ahora se emparejan como una pila (`citation_verifier._emparejar`).
# ─────────────────────────────────────────────────────────────────────────────

PRIMERA_P4_AURORA = (
    "TARIFAS PROPIAS EMANADAS A TRAVÉS DE ACTOS ADMINISTRATIVOS Y SOAT – 3% EXPRESADAS EN SMLMV"
)
PRIMERA_P3_AURORA = (
    "LOS SERVICIOS DE ASISTENCIA MÉDICA/QUIRÚRGICA/TERAPÉUTICA/DIAGNOSTICA PROGRAMADA, "
    "AMBULATORIA U HOSPITALARIA, REQUERIDAS PARA EL MANEJO INTEGRAL DEL ASEGURADO"
)


def _articulo(norma: str, numero: str, letras: int = 160) -> str:
    from app.services.normativa_completa import _TODAS_LAS_NORMAS

    texto = _TODAS_LAS_NORMAS[norma]["articulos"][numero]["texto"]
    return texto[:letras].rsplit(" ", 1)[0].upper().rstrip(",.;:")


class TestLaTerceraRondaLasComillas:
    @pytest.mark.parametrize("salto", ["<br/>", "</p><p>", "\n"])
    def test_la_cita_en_el_renglon_de_abajo(self, base, salto):
        """«ESTABLECE LO SIGUIENTE:» y la cita en el renglón siguiente son la
        misma oración: el salto ya no deja la cita fuera."""
        base(*_de_la_semilla("AURORA"))
        escrito = (
            "LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO ESTABLECE LO SIGUIENTE:"
            f"{salto}“{OCTAVA_3_FINAL_INVENTADO}”.\n\n{PETICION}"
        )
        assert len(_graves_de_cita(escrito, "AURORA")) == 1

    @pytest.mark.parametrize(
        "abre,cierra",
        [("“", "»"), ("«", "”"), ("“", '"'), ('"', "”"), ('" ', ' "'), ("“", "“"), ("”", "”")],
    )
    def test_comillas_que_no_casan(self, base, abre, cierra):
        base(*_de_la_semilla("AURORA"))
        frase = "SEGÚN LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO, {a}{c}{z}.\n\n" + PETICION
        inventada = frase.format(a=abre, c=OCTAVA_3_FINAL_INVENTADO, z=cierra)
        assert len(_graves_de_cita(inventada, "AURORA")) == 1, "con el contrato, el revisor"
        exacta = frase.format(a=abre, c=OCTAVA_3_EXACTA, z=cierra)
        assert _graves_de_cita(exacta, "AURORA") == []
        limpio, borrados = _clausulas_transcritas_sin_respaldo(exacta, SIN_CONTRATO, eps="AURORA")
        assert borrados == [] and limpio == exacta

    def test_una_clausula_inventada_con_un_termino_entre_comillas_adentro(self, base):
        base(*_de_la_semilla("AURORA"))
        escrito = (
            "LA CLÁUSULA OCTAVA DEL CONTRATO ESTABLECE: “LAS PARTES ACUERDAN QUE AURORA PAGARÁ "
            "A LA “IPS” EL CIEN POR CIENTO DE LO FACTURADO SIN GLOSA ALGUNA”."
        )
        assert len(_graves_de_cita(escrito, "AURORA")) == 1

    def test_la_verdadera_con_sus_comillas_de_adentro(self, base):
        """La base de FOMAG trae «'SMDLV'» adentro; la IA la copia con comillas
        dobles del mismo tipo que las de afuera."""
        base(*_de_la_semilla("FOMAG"))
        escrito = (
            "LA CLÁUSULA TARIFARIA DEL ACTA DE NEGOCIACIÓN ESTABLECE: “LA MODALIDAD DE "
            "CONTRATACIÓN ES POR TARIFAS SOAT “SMDLV” MENOS VEINTE POR CIENTO (SOAT SMDLV − 20%) "
            f"PARA LOS CUPS HOMOLOGADOS”.\n\n{PETICION}"
        )
        assert _graves_de_cita(escrito, "FOMAG") == []
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="FOMAG")[1] == []

    def test_una_cita_corta_alterada_de_menos_de_20_letras(self, base):
        base(*_de_la_semilla("AURORA"))
        escrito = (
            "SEGÚN LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO, EL VENCIMIENTO DE LOS PLAZOS "
            f"“SÍ EXONERA A AURORA” DE PAGAR.\n\n{PETICION}"
        )
        assert len(_graves_de_cita(escrito, "AURORA")) == 1

    @pytest.mark.parametrize(
        "antes",
        [
            "LA CLÁUSULA OCTAVA, NUMERAL 3, DENOMINADA “PLAZOS”, ESTABLECE: ",
            "LA CLÁUSULA OCTAVA DEL CONTRATO CON “AURORA” ESTABLECE: ",
            "LA CLÁUSULA «OCTAVA, NUMERAL 3» DEL CONTRATO ESTABLECE: ",
        ],
    )
    def test_la_clausula_exacta_con_un_termino_corto_al_lado(self, base, antes):
        """Una pareja corta se tomaba por una comilla suelta y se borraba la
        cláusula copiada al pie de la letra, con el aviso de invento."""
        base(*_de_la_semilla("AURORA"))
        escrito = _escrito(OCTAVA_3_EXACTA, antes=antes)
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA") == (
            escrito,
            [],
        )
        assert _graves_de_cita(escrito, "AURORA") == []

    def test_el_salto_tras_dos_puntos_y_la_sigla_no_parten_la_oracion(self):
        from app.services.citation_verifier import citas_de_clausula

        texto = (
            "LA CLÁUSULA OCTAVA DEL CONTRATO CON AURORA S.A. DICE:\n“PRIMERA CITA DE PRUEBA AQUÍ”. "
            "OTRA ORACIÓN “QUE NO ES DE CLÁUSULA”. EL CONTRATO DICE: “CLÁUSULA DÉCIMA. – PAGOS: "
            "TEXTO”. “TERCERA CITA DE PRUEBA” (CLÁUSULA OCTAVA)."
        )
        vistas = [c.contenido for c, _antes in citas_de_clausula(texto)]
        assert vistas == [
            "PRIMERA CITA DE PRUEBA AQUÍ",
            "CLÁUSULA DÉCIMA. – PAGOS: TEXTO",
            "TERCERA CITA DE PRUEBA",
        ]


class TestLaTerceraRondaLasCifrasYLosSaltos:
    def test_el_signo_de_la_tarifa(self, base):
        base(*_de_la_semilla("AURORA"))
        cita = PRIMERA_P4_AURORA.replace("SOAT – 3%", "SOAT + 3%")
        escrito = _escrito(cita, antes="LA CLÁUSULA PRIMERA, PARÁGRAFO CUARTO, DEL CONTRATO DICE: ")
        diferencias: list = []
        limpio, borrados = _clausulas_transcritas_sin_respaldo(
            escrito, SIN_CONTRATO, eps="AURORA", diferencias=diferencias
        )
        assert borrados and "SOAT + 3%" not in limpio
        assert "«+ 3%»" in diferencias[0] and "«– 3%»" in diferencias[0]
        graves = _graves_de_cita(escrito, "AURORA")
        assert len(graves) == 1 and "«+ 3%»" in graves[0]["detalle"]
        exacta = _escrito(
            PRIMERA_P4_AURORA, antes="LA CLÁUSULA PRIMERA, PARÁGRAFO CUARTO, DEL CONTRATO DICE: "
        )
        assert _clausulas_transcritas_sin_respaldo(exacta, SIN_CONTRATO, eps="AURORA")[1] == []
        assert _graves_de_cita(exacta, "AURORA") == []

    @pytest.mark.parametrize(
        "cita,dice",
        [
            (
                "POR LA SUMA DE TRES MIL DOSCIENTOS TREINTA Y CINCO MILLONES CINCUENTA MIL PESOS "
                "MCTE ($3.235.050)",
                "3.235.050.000",
            ),
            (
                "EL VALOR DEL PRESENTE CONTRATO ES POR LA SUMA DE TRES MIL DOSCIENTOS TREINTA Y "
                "CINCO MIL",
                "MILLONES",
            ),
        ],
    )
    def test_la_cifra_recortada(self, base, cita, dice):
        base(_fila("DISPENSARIO MEDICO", "SEGUNDA", SEGUNDA_440))
        escrito = _escrito(cita, antes="LA CLÁUSULA SEGUNDA DEL CONTRATO DICE: ")
        diferencias: list = []
        assert _clausulas_transcritas_sin_respaldo(
            escrito, SIN_CONTRATO, eps="DISPENSARIO MEDICO", diferencias=diferencias
        )[1]
        assert dice in diferencias[0]
        assert len(_graves_de_cita(escrito, "DISPENSARIO MEDICO")) == 1

    def test_los_puntos_suspensivos_que_se_comen_el_no(self, base):
        base(*_de_la_semilla("AURORA"))
        cita = (
            "EL NO CUMPLIMIENTO DE LOS PLAZOS ESTIPULADOS EN LA PRESENTE CLÁUSULA… EXONERA A "
            "AURORA S.A. DE CANCELAR LOS SERVICIOS EFECTIVAMENTE PRESTADOS"
        )
        escrito = _escrito(cita, antes="LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO DICE: ")
        diferencias: list = []
        assert _clausulas_transcritas_sin_respaldo(
            escrito, SIN_CONTRATO, eps="AURORA", diferencias=diferencias
        )[1]
        assert "«NO»" in diferencias[0]
        graves = _graves_de_cita(escrito, "AURORA")
        assert len(graves) == 1 and "«NO»" in graves[0]["detalle"]

    def test_la_anotacion_no_se_lleva_texto_agregado(self, base):
        base(*_de_la_semilla("AURORA"))
        cita = f"{OCTAVA_3_EXACTA} (SUBRAYADO FUERA DE TEXTO Y SIN GLOSA ALGUNA)"
        escrito = _escrito(cita, antes="LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO DICE: ")
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA")[1]
        assert len(_graves_de_cita(escrito, "AURORA")) == 1
        bien = _escrito(
            f"{OCTAVA_3_EXACTA} (SUBRAYADO Y NEGRILLA FUERA DE TEXTO)",
            antes="LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO DICE: ",
        )
        assert _clausulas_transcritas_sin_respaldo(bien, SIN_CONTRATO, eps="AURORA")[1] == []

    def test_n_grado_es_lo_mismo_que_no_punto(self, base):
        """La base de POSITIVA dice «contrato No. 0525»; la IA escribe «N° 0525»."""
        base(*_de_la_semilla("POSITIVA"))
        escrito = _escrito(
            "CONFORME AL CONTRATO DE PRESTACIÓN DE SERVICIOS N° 0525 DE 2017 Y SU OTROSÍ N° 03",
            antes="LA CLÁUSULA DE TARIFAS DEL CONTRATO DICE: ",
        )
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="POSITIVA")[1] == []
        assert _graves_de_cita(escrito, "POSITIVA") == []

    def test_la_palabra_cortada_al_final_de_la_cita(self):
        """B03-2 y N13-2: el prompt cortaba el artículo en la letra 300 y la IA lo
        citaba así («…EN LA SECUE»). El prompt ya corta en palabra completa; el
        revisor, ahora, mira la palabra completa a los dos lados."""
        from app.services.citation_verifier import verificar_citas
        from app.services.normativa_completa import _TODAS_LAS_NORMAS

        cortada = _TODAS_LAS_NORMAS["RESOLUCION 1995 DE 1999"]["articulos"]["3"]["texto"][:300]
        escrito = f"LA RESOLUCIÓN 1995 DE 1999, ART. 3, ESTABLECE «{cortada.upper()}»."
        graves = [
            i
            for i in verificar_citas(escrito, eps="ADRES", evidencia="")["issues"]
            if i["severidad"] == "ALTA"
        ]
        assert len(graves) == 1 and "SECUENCIA" in graves[0]["detalle"]


class TestLaTerceraRondaElNumeroDeLaClausula:
    @pytest.mark.parametrize(
        "texto,numeros",
        [
            ("LA CLÁUSULA DECIMOCTAVA DICE", {18}),
            ("LA CLÁUSULA VIGESIMOCTAVA DICE", {28}),
            ("LA OCTAVA CLÁUSULA DEL CONTRATO", {8}),
            ("LA DÉCIMA PRIMERA CLÁUSULA", {11}),
            ("CLÁUSULA VIII:", {8}),
            ("CLÁUSULA 15ª", {15}),
            ("CLÁUSULA Nº 5", {5}),
            (
                "LA CLÁUSULA OCTAVA DICE «LA CLÁUSULA DÉCIMA ES …» Y LA PRIMERA, PARÁGRAFO TERCERO,",
                {8, 1},
            ),
        ],
    )
    def test_los_numeros_que_se_leen(self, texto, numeros):
        from app.services.citation_verifier import numeros_de_clausula_citados

        assert numeros_de_clausula_citados(texto) == numeros

    @pytest.mark.parametrize(
        "antes",
        [
            "LA CLÁUSULA DECIMOCTAVA DEL CONTRATO ESTABLECE: ",
            "LA CLÁUSULA DÉCIMA QUINTA DEL CONTRATO ESTABLECE: ",
            "LA SEGUNDA CLÁUSULA DEL CONTRATO ESTABLECE: ",
        ],
    )
    def test_el_texto_de_la_octava_presentado_como_otra(self, base, antes):
        base(*_de_la_semilla("AURORA"))
        escrito = _escrito(OCTAVA_3_EXACTA, antes=antes)
        diferencias: list = []
        assert _clausulas_transcritas_sin_respaldo(
            escrito, SIN_CONTRATO, eps="AURORA", diferencias=diferencias
        )[1]
        assert "Octava" in diferencias[0]
        graves = _graves_de_cita(escrito, "AURORA")
        assert len(graves) == 1 and "Octava" in graves[0]["detalle"], "y con el contrato"

    def test_dos_citas_verdaderas_de_dos_clausulas(self, base):
        base(*_de_la_semilla("AURORA"))
        escrito = (
            f"LA CLÁUSULA OCTAVA DEL CONTRATO DICE «{OCTAVA_3_EXACTA}» Y LA PRIMERA, PARÁGRAFO "
            f"TERCERO, «{PRIMERA_P3_AURORA}».\n\n{PETICION}"
        )
        assert _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA") == (
            escrito,
            [],
        )
        assert _graves_de_cita(escrito, "AURORA") == []

    def test_el_nombre_de_la_clausula_entre_comillas_no_es_una_cita(self, base):
        base(*_de_la_semilla("COMPENSAR", "FOMAG"))
        nombre = (
            "LA CLÁUSULA «ACUERDO TARIFARIO 2025» DEL CONTRATO FIJA LA TARIFA PACTADA.\n\n"
            + PETICION
        )
        assert _graves_de_cita(nombre, "COMPENSAR") == []
        assert _clausulas_transcritas_sin_respaldo(nombre, SIN_CONTRATO, eps="COMPENSAR") == (
            nombre,
            [],
        )
        referencia = (
            "ASIMISMO, LA “CLÁUSULA NOVENA DEL CONTRATO 12076-359-2025” DISPONE QUE LOS DOCENTES "
            "NO ESTÁN OBLIGADOS A PRESENTAR AUTORIZACIÓN PREVIA."
        )
        assert _graves_de_cita(referencia, "FOMAG") == []


class TestLaTerceraRondaLasReferenciasDeLaNorma:
    """Producción quitaba cualquier cosa de hasta 80 letras entre la norma y el
    texto; la 2.ª ronda lo había acotado de más, y estas citas verdaderas salían
    como inventadas."""

    @pytest.mark.parametrize(
        "referencia,norma,articulo",
        [
            ("EL ARTÍCULO 57 DE LA LEY 1438 DE 2011 DISPONE: ", "LEY 1438 DE 2011", "57"),
            ("ARTÍCULO 57 DE LA LEY 1438 DE 2011 – TRÁMITE DE GLOSAS: ", "LEY 1438 DE 2011", "57"),
            (
                "ARTÍCULO 5 DE LA RESOLUCIÓN 2284 DE 2023 (MINSALUD): ",
                "RESOLUCION 2284 DE 2023",
                "5",
            ),
            (
                "ARTÍCULO 2.5.3.4.3.3 DEL DECRETO 780 DE 2016 (DECRETO ÚNICO REGLAMENTARIO SECTOR "
                "SALUD): ",
                "DECRETO 780 DE 2016",
                "2.5.3.4.3.3",
            ),
            (
                "ARTÍCULO 20 DEL DECRETO 4747 DE 2007, MODIFICADO POR EL DECRETO 441 DE 2022: ",
                "DECRETO 4747 DE 2007",
                "20",
            ),
            (
                "ARTÍCULO 23 DEL DECRETO 4747 DE 2007 DEL MINISTERIO DE LA PROTECCIÓN SOCIAL: ",
                "DECRETO 4747 DE 2007",
                "23",
            ),
        ],
    )
    def test_la_cita_verdadera_con_su_referencia(self, referencia, norma, articulo):
        from app.services.citation_verifier import verificar_citas

        escrito = f"LA NORMA ES CLARA: «{referencia}{_articulo(norma, articulo)}»."
        for evidencia in ("", None):
            graves = [
                i
                for i in verificar_citas(escrito, eps="NUEVA EPS", evidencia=evidencia)["issues"]
                if i["severidad"] == "ALTA"
            ]
            assert graves == [], (evidencia, graves)

    def test_un_parentesis_que_no_es_el_nombre_de_la_norma_se_revisa(self):
        from app.services.citation_verifier import verificar_citas

        escrito = (
            "LA NORMA ES CLARA: «ARTÍCULO 57 DE LA LEY 1438 DE 2011 (QUE OBLIGA A PAGAR TODO SIN "
            f"GLOSA): {_articulo('LEY 1438 DE 2011', '57')}»."
        )
        graves = [
            i
            for i in verificar_citas(escrito, eps="NUEVA EPS", evidencia="")["issues"]
            if i["severidad"] == "ALTA"
        ]
        assert len(graves) == 1


class TestLaTerceraRondaLosAvisos:
    def test_un_motivo_por_oracion_y_sin_acusar_en_falso(self):
        from app.services.glosa_service import _aviso_de_clausulas_borradas

        avisos = _aviso_de_clausulas_borradas(
            3,
            [
                "la cláusula Octava, numeral 3 del contrato: al escrito le falta «NO».",
                None,
                "las comillas de la cita no cierran bien, y así no se pudo comparar con la cargada",
            ],
        )
        assert len(avisos) == 2
        assert avisos[0].startswith("Quité del escrito 2 oraciones")
        assert "«NO»; las comillas" in avisos[0] and "».)" not in avisos[0]
        assert "Inventar" not in avisos[0]
        assert avisos[1].startswith("Quité del escrito el texto de una cláusula")

    def test_las_comillas_que_no_cierran_no_se_llaman_invento(self, base):
        base(*_de_la_semilla("AURORA"))
        escrito = (
            f"LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO DICE: «{OCTAVA_3_EXACTA}» Y “ALGO MÁS "
            f"QUE NO CIERRA.\n\n{PETICION}"
        )
        diferencias: list = []
        limpio, borrados = _clausulas_transcritas_sin_respaldo(
            escrito, SIN_CONTRATO, eps="AURORA", diferencias=diferencias
        )
        assert borrados and "no cierran bien" in diferencias[0]
        assert PETICION in limpio

    def test_la_segunda_cita_con_sa_se_va_entera(self, base):
        base(*_de_la_semilla("AURORA"))
        alterada = OCTAVA_3_EXACTA.replace("RACIONALIDAD", "OPORTUNIDAD")
        escrito = (
            f"LA GLOSA NO PROCEDE. LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO DISPONE "
            f"“{OCTAVA_3_EXACTA}” Y AGREGA “{alterada}”.\n\n{PETICION}"
        )
        limpio, borrados = _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA")
        assert borrados
        assert "DE CANCELAR" not in limpio and "OPORTUNIDAD" not in limpio
        assert limpio.startswith("LA GLOSA NO PROCEDE.") and PETICION in limpio

    def test_muchas_citas_no_vuelven_lento_el_analisis(self, base):
        import time

        base(*_de_la_semilla("AURORA"))
        escrito = "\n".join(
            f"PUNTO {i}: LA CLÁUSULA OCTAVA, NUMERAL 3, DEL CONTRATO DICE: “"
            + OCTAVA_3_EXACTA.replace("RACIONALIDAD", f"OPORTUNIDAD {i}")
            + "”."
            for i in range(30)
        )
        inicio = time.monotonic()
        _graves_de_cita(escrito, "AURORA")
        _clausulas_transcritas_sin_respaldo(escrito, SIN_CONTRATO, eps="AURORA")
        assert time.monotonic() - inicio < 5
