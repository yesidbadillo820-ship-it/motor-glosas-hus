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
import re

import pytest

from app.services.glosa_service import (
    _clausulas_cargadas,
    _clausulas_transcritas_sin_respaldo,
)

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


class TestLaCopiaQueNoEsExactaSeQuedaYElRevisorLaMarca:
    def test_la_segunda_sin_legales(self, base):
        """#173 de la repetición: la cláusula segunda sin la palabra «LEGALES».

        No es invento: salió de la base, mal copiada. Se queda en el escrito, y
        el revisor dice qué le falta y deja el escrito NO LISTO.
        """
        base(_fila("DISPENSARIO MEDICO", "SEGUNDA", SEGUNDA_440))
        escrito = _escrito(
            "CLÁUSULA SEGUNDA - VALOR: PARA EFECTOS FISCALES Y PRESUPUESTALES, EL VALOR DEL "
            "PRESENTE CONTRATO ES POR LA SUMA DE TRES MIL DOSCIENTOS TREINTA Y CINCO MILLONES "
            "CINCUENTA MIL PESOS MCTE ($3.235.050.000)",
            antes="EL CONTRATO INDICA EN SU CLÁUSULA SEGUNDA: ",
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
        assert "no está entre las cargadas en el motor" in fuente
