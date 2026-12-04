"""
Servicio de workflow para glosas médicas.
Implementa state machine: RADICADA → RESPONDIDA → RATIFICADA → CONCILIADA/LEVANTADA/ESCALADA_SNS
"""

from enum import Enum
from typing import Optional, List
from dataclasses import dataclass

from app.core.logging_utils import logger


class EstadoGlosa(str, Enum):
    RADICADA = "RADICADA"
    RESPONDIDA = "RESPONDIDA"
    RATIFICADA = "RATIFICADA"
    CONCILIADA = "CONCILIADA"
    LEVANTADA = "LEVANTADA"
    ESCALADA_SNS = "ESCALADA_SNS"
    ACEPTADA = "ACEPTADA"
    PARCIALMENTE_ACEPTADA = "PARCIALMENTE_ACEPTADA"


@dataclass
class TransicionWorkflow:
    desde: str
    hacia: str
    accion: str
    requiere_nota: bool = False


TRANSICIONES_PERMITIDAS = [
    # Flujo normal
    TransicionWorkflow("RADICADA", "RESPONDIDA", "Responder glosa"),
    # V3 Pilar 1: la respuesta queda RADICADA EN EL PORTAL DE LA EPS. A partir
    # de aquí la pelota es del pagador: se detiene el reloj interno del
    # hospital y empieza el reloj pasivo que mide a la EPS
    # (ver docs/ARQUITECTURA_V3_PILAR1_RPA.md).
    TransicionWorkflow("RESPONDIDA", "RADICADA_EN_EPS", "Radicada en el portal de la EPS"),
    TransicionWorkflow("RADICADA_EN_EPS", "RATIFICADA", "EPS ratifica glosa"),
    TransicionWorkflow("RADICADA_EN_EPS", "LEVANTADA", "EPS retira glosa"),
    TransicionWorkflow("RADICADA_EN_EPS", "CONCILIADA", "Conciliación exitosa"),
    TransicionWorkflow("RESPONDIDA", "RATIFICADA", "EPS ratifica glosa"),
    TransicionWorkflow("RESPONDIDA", "LEVANTADA", "EPS retira glosa"),
    TransicionWorkflow("RESPONDIDA", "CONCILIADA", "Conciliación exitosa"),
    TransicionWorkflow("RATIFICADA", "CONCILIADA", "Conciliación exitosa"),
    TransicionWorkflow("RATIFICADA", "LEVANTADA", "EPS retira glosa"),
    TransicionWorkflow("RATIFICADA", "ESCALADA_SNS", "Escalar a Superintendencia"),
    TransicionWorkflow("CONCILIADA", "LEVANTADA", "Confirmar levantamiento"),
    # Desde estados iniciales no-RADICADA al haber respondido (permiten
    # marcar como respondida aunque la glosa venga importada con estado
    # EXTEMPORANEA o RATIFICADA desde recepción):
    TransicionWorkflow("EXTEMPORANEA", "RESPONDIDA", "Responder glosa extemporánea"),
    TransicionWorkflow("RATIFICADA", "RESPONDIDA", "Responder glosa ratificada"),
    # Desde BORRADOR / EN_REVISION (estados internos del workflow de aprobacion
    # de dictamenes) tambien se permite marcar como respondida directamente.
    TransicionWorkflow("BORRADOR", "RESPONDIDA", "Marcar como respondida"),
    TransicionWorkflow("EN_REVISION", "RESPONDIDA", "Marcar como respondida"),
    TransicionWorkflow("APROBADA", "RESPONDIDA", "Marcar como respondida"),
]


class WorkflowService:
    """Gestiona transiciones de estado de glosas."""

    @staticmethod
    def obtener_transiciones_validas(estado_actual: str) -> List[TransicionWorkflow]:
        """Retorna las transiciones válidas desde el estado actual."""
        return [t for t in TRANSICIONES_PERMITIDAS if t.desde == estado_actual]

    @staticmethod
    def puede_transicionar(desde: str, hacia: str) -> bool:
        """Verifica si una transición es válida."""
        return any(t.desde == desde and t.hacia == hacia for t in TRANSICIONES_PERMITIDAS)

    @staticmethod
    def estado_actual(glosa) -> str:
        """Desde qué estado se mueve la glosa: el del flujo de trabajo, o su estado si
        el flujo está vacío. Lo usan `transicionar` y el expediente (04-12-2026), para
        que la pantalla no ofrezca un cambio que aquí se va a rechazar."""
        return getattr(glosa, "workflow_state", None) or getattr(glosa, "estado", "RADICADA")

    @staticmethod
    def transicionar(
        glosa,
        nuevo_estado: str,
        db=None,
        nota: Optional[str] = None,
        responsable: Optional[str] = None,
    ) -> tuple[bool, str]:
        """
        Ejecuta una transición de estado.

        Returns:
            tuple: (exito: bool, mensaje: str)
        """
        estado_actual = WorkflowService.estado_actual(glosa)

        if not WorkflowService.puede_transicionar(estado_actual, nuevo_estado):
            transiciones = WorkflowService.obtener_transiciones_validas(estado_actual)
            disponibles = [t.hacia for t in transiciones]
            return False, (
                f"No se puede cambiar de {estado_actual} a {nuevo_estado}. "
                f"Estados disponibles: {disponibles}"
            )

        try:
            glosa.workflow_state = nuevo_estado
            glosa.estado = nuevo_estado

            if nota:
                glosa.nota_workflow = nota[:500] if hasattr(glosa, "nota_workflow") else None

            if responsable and hasattr(glosa, "responsable"):
                glosa.responsable = responsable

            if db:
                db.commit()
                db.refresh(glosa)

            logger.info(
                f"Workflow: {estado_actual} → {nuevo_estado} | glosa_id={getattr(glosa, 'id', 'N/A')}"
            )

            return True, f"Glosa actualizada a {nuevo_estado}"

        except Exception as e:
            if db:
                db.rollback()
            logger.error(f"Workflow error: {e}")
            return False, f"Error al actualizar estado: {str(e)}"

    @staticmethod
    def es_terminal(estado: str) -> bool:
        """Indica si el estado es terminal (no hay más transiciones)."""
        return estado in ["LEVANTADA", "CONCILIADA", "ESCALADA_SNS"]

    @staticmethod
    def requiere_accion(estado: str) -> dict:
        """Retorna información sobre acciones requeridas según estado."""
        acciones = {
            "RADICADA": {
                "mensaje": "Glosa recibida - pendiente de análisis",
                "urgencia": "alta",
                "siguiente": ["RESPONDIDA"],
            },
            "RESPONDIDA": {
                "mensaje": "Respuesta enviada - esperando decisión EPS",
                "urgencia": "media",
                "siguiente": ["RATIFICADA", "LEVANTADA", "CONCILIADA"],
            },
            "RATIFICADA": {
                "mensaje": "EPS ratifica glosa - requiere conciliación o escalamiento",
                "urgencia": "alta",
                "siguiente": ["CONCILIADA", "LEVANTADA", "ESCALADA_SNS"],
            },
            "CONCILIADA": {
                "mensaje": "En conciliación - programar audiencia",
                "urgencia": "alta",
                "siguiente": ["LEVANTADA"],
            },
            "LEVANTADA": {
                "mensaje": "Glosa levantada - caso cerrado",
                "urgencia": "baja",
                "siguiente": [],
            },
            "ESCALADA_SNS": {
                "mensaje": "Escalado a Superintendencia Nacional de Salud",
                "urgencia": "alta",
                "siguiente": [],
            },
        }
        return acciones.get(
            estado, {"mensaje": "Estado desconocido", "urgencia": "baja", "siguiente": []}
        )
