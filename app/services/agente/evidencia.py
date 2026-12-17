"""La evidencia del agente: cada prueba con su fuente, validada antes de guardarla
(17-12-2026, Fase 1 del agente; sección 5.4 del prompt maestro).

Una prueba entra solo si:
- su tipo es uno de los de la sección 5.4 y dice de dónde salió (`fuente`);
- su cita tiene 500 letras o menos;
- no nombra al paciente, no trae rutas del servidor ni nombres de archivo: el documento
  va por su tipo («la historia clínica») y su página.

Lo que no pasa no se guarda, y queda contado en `rechazadas` con el motivo (sin el texto).
Como los pasos, la evidencia se junta en memoria y pasa a la sesión con `volcar`, justo
antes del commit del orquestador.

Qué produce cada parte del trabajo (Fase 1; las fases 2 y 3 agregan norma, contrato,
tarifa y precedente):
- `de_la_glosa`: lo que objeta la entidad y por cuánto (hecho_glosa), y si los conceptos
  suman lo que dice la glosa (calculo).
- `de_los_soportes`: qué tipos de documento tiene la factura en el servidor (soporte).
- `de_las_citas`: lo que el escrito cita de los soportes, con página, y si el motor lo
  halló en el PDF (soporte, verificada o no).
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import ValidationError

from app.services.agente.modelos import Evidencia, FacturaLeida, GlosaLeida
from app.services.agente.privacidad import nombra_al_paciente, tiene_ruta_o_archivo


def _pesos(valor: float) -> str:
    return "$ " + f"{float(valor or 0):,.0f}".replace(",", ".")


def por_que_no(evidencia: Evidencia, paciente: Optional[str]) -> Optional[str]:
    """El motivo para NO guardar la prueba, o None si se puede guardar."""
    textos = " ".join(
        t
        for t in (
            evidencia.fuente,
            evidencia.referencia or "",
            evidencia.articulo or "",
            evidencia.cita_textual or "",
            evidencia.afirmacion_que_sustenta,
        )
        if t
    )
    if nombra_al_paciente(textos, paciente):
        return "nombra_al_paciente"
    if tiene_ruta_o_archivo(textos):
        return "ruta_o_archivo"
    return None


class Registro:
    """Las pruebas de UN trabajo."""

    def __init__(self, paciente: Optional[str] = None) -> None:
        self._paciente = paciente
        self.items: list[Evidencia] = []
        self.rechazadas: list[str] = []
        self._volcadas = 0

    def agregar(self, **campos: Any) -> Optional[Evidencia]:
        try:
            evidencia = Evidencia(**campos)
        except ValidationError:
            self.rechazadas.append("formato")
            return None
        motivo = por_que_no(evidencia, self._paciente)
        if motivo:
            self.rechazadas.append(motivo)
            return None
        self.items.append(evidencia)
        return evidencia

    def volcar(self, db, trabajo_id: Optional[int]) -> int:
        """Pasa a la sesión las pruebas que todavía no están en ella. No guarda."""
        from app.models.db import AgenteEvidenciaRecord

        nuevas = self.items[self._volcadas :]
        for e in nuevas:
            datos = e.model_dump()
            datos["verificada"] = 1 if datos.get("verificada") else 0
            db.add(AgenteEvidenciaRecord(trabajo_id=trabajo_id, **datos))
        self._volcadas = len(self.items)
        return len(nuevas)

    def para_la_respuesta(self) -> list[dict]:
        return [e.model_dump(mode="json") for e in self.items]


# ─── Lo que produce cada parte del trabajo ───────────────────────────────────────


def de_la_glosa(registro: Registro, glosa: GlosaLeida, factura: FacturaLeida) -> None:
    referencia = f"glosa:{glosa.glosa_id}"
    if glosa.causales:
        registro.agregar(
            tipo="hecho_glosa",
            fuente="La glosa registrada en el motor",
            referencia=referencia,
            afirmacion_que_sustenta=(
                f"La entidad objeta {', '.join(glosa.causales[:10])} por "
                f"{_pesos(glosa.valor_objetado)}."
            ),
            verificada=True,
        )
    if factura.conceptos:
        cuadra = abs(factura.total_objetado_conceptos - glosa.valor_objetado) <= 1
        registro.agregar(
            tipo="calculo",
            fuente="Los conceptos de la glosa en el motor",
            referencia=referencia,
            afirmacion_que_sustenta=(
                f"Los {len(factura.conceptos)} conceptos objetados suman "
                f"{_pesos(factura.total_objetado_conceptos)}; la glosa dice "
                f"{_pesos(glosa.valor_objetado)}: "
                + ("cuadran." if cuadra else "NO cuadran; revise cuál es el valor objetado.")
            ),
            verificada=True,
        )


def de_los_soportes(registro: Registro, revision: dict) -> None:
    from app.services.bandeja_glosas import nombre_del_tipo

    for tipo in revision.get("tipos") or []:
        registro.agregar(
            tipo="soporte",
            fuente="El índice de soportes del motor (servidor de radicación)",
            referencia=f"tipo:{tipo}"[:200],
            afirmacion_que_sustenta=(
                f"La factura tiene {nombre_del_tipo(tipo)} en el servidor de radicación."
            ),
            verificada=True,
        )


def de_las_citas(registro: Registro, validacion: dict) -> None:
    for cita in validacion.get("citas") or []:
        documento = str(cita.get("documento") or "un soporte").strip() or "un soporte"
        pagina = cita.get("pagina") if isinstance(cita.get("pagina"), int) else None
        hallada = bool(cita.get("hallado"))
        donde = f", página {pagina}," if pagina else ""
        registro.agregar(
            tipo="soporte",
            fuente=f"Cita del escrito: {documento}"[:200],
            referencia="cita_del_escrito",
            pagina=pagina,
            afirmacion_que_sustenta=(
                f"El escrito cita {documento}{donde} y el motor lo halló en el PDF radicado."
                if hallada
                else f"El escrito cita {documento}{donde} pero el motor no lo halló en los "
                "PDF radicados."
            )[:500],
            verificada=hallada,
        )
