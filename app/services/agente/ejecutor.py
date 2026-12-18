"""El ejecutor del agente: corre las herramientas del registro y anota cada paso
(17-12-2026, Fase 1 del agente; secciones 3.12, 3.13 y 5.3 del prompt maestro).

Reglas:

- Solo corre herramientas registradas (`herramientas.REGISTRO`). Una que no está, no
  corre: queda anotada como `negado`.
- La de escritura (`guardar_borrador`) solo corre si el orquestador la permitió.
- Cada trabajo tiene un tope de pasos (`config.TOPE_PASOS`): sin bucles sin fin.
- Las herramientas asíncronas tienen su tiempo máximo; las de la base corren en el hilo
  de la sesión, que no se puede cortar a la mitad.
- Las de lectura se reintentan si fallan; la del borrador y la de escritura, no (la IA
  cuesta, y escribir dos veces no es lo mismo que escribir una).
- Cada paso guarda la huella y un resumen de sus argumentos, el resumen de lo que salió
  (códigos y conteos, sin textos), el estado, cuánto tardó y el tipo del error. Los pasos
  se juntan en memoria y se pasan a la sesión con `volcar`, justo antes de cada commit
  del orquestador: así un rollback del borrador no se lleva los pasos ya anotados.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from typing import Any, Optional

from app.core.cuenta_de_tokens import contar_tokens, de_la_cuenta
from app.services.agente import config, herramientas
from app.services.agente.privacidad import sin_rutas


class HerramientaNoRegistrada(Exception):
    """El agente pidió una herramienta que no existe en el registro."""


class HerramientaNoPermitida(Exception):
    """El agente pidió escribir sin que el orquestador lo permitiera."""


class TopeDePasos(Exception):
    """El trabajo llegó a su tope de pasos."""


def _json_acotado(datos: Any, tope: int) -> str:
    texto = json.dumps(datos, ensure_ascii=False, default=str, sort_keys=True)
    if len(texto) <= tope:
        return texto
    return json.dumps({"recortado": True, "largo": len(texto)})


def _huella(argumentos: dict) -> str:
    canonico = json.dumps(argumentos or {}, ensure_ascii=False, default=str, sort_keys=True)
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def _mensaje(exc: BaseException) -> str:
    """El error dicho sin rutas ni nombres de archivo. De un HTTPException, su detalle
    (lo escribió el motor para el auditor); de lo demás, solo el tipo (hallazgo A7)."""
    from fastapi import HTTPException

    if isinstance(exc, HTTPException):
        return sin_rutas(str(exc.detail))[:500]
    return type(exc).__name__


class Ejecutor:
    """Corre las herramientas de UN trabajo y lleva sus pasos."""

    def __init__(
        self,
        contexto: herramientas.Contexto,
        *,
        tope: int = config.TOPE_PASOS,
        permitir_escritura: bool = False,
    ) -> None:
        self.contexto = contexto
        self.tope = tope
        self.permitir_escritura = permitir_escritura
        self.pasos: list[dict] = []
        self._volcados = 0

    async def correr(self, nombre: str, **argumentos: Any) -> Any:
        """Corre la herramienta `nombre` y devuelve lo que salió, o lanza su error."""
        herramienta = herramientas.REGISTRO.get(nombre)
        if herramienta is None:
            error = HerramientaNoRegistrada(f"«{nombre}» no es una herramienta del agente.")
            self._anotar(nombre, None, argumentos, "negado", 0.0, error=error)
            raise error
        if herramienta.efecto == "escritura" and not self.permitir_escritura:
            error = HerramientaNoPermitida(f"«{nombre}» escribe, y este trabajo no puede.")
            self._anotar(nombre, herramienta, argumentos, "negado", 0.0, error=error)
            raise error
        if len(self.pasos) >= self.tope:
            error = TopeDePasos(f"El trabajo llegó a su tope de {self.tope} pasos.")
            self._anotar(nombre, herramienta, argumentos, "negado", 0.0, error=error)
            raise error

        intentos = 1 + (herramienta.reintentos if herramienta.efecto == "lectura" else 0)
        for intento in range(1, intentos + 1):
            inicio = time.monotonic()
            # Fase 7: los tokens de Claude que gasta el paso (sección 3.13). Solo el del
            # borrador llama a la IA; los demás quedan sin cuenta, como antes.
            with contar_tokens() as cuenta:
                try:
                    resultado = await self._llamar(herramienta, argumentos)
                except asyncio.TimeoutError as exc:
                    self._anotar(
                        nombre, herramienta, argumentos, "tiempo", inicio, error=exc, cuenta=cuenta
                    )
                    raise
                except Exception as exc:  # noqa: BLE001 — se anota y se reintenta o se lanza
                    self._anotar(
                        nombre, herramienta, argumentos, "error", inicio, error=exc, cuenta=cuenta
                    )
                    if intento < intentos and len(self.pasos) < self.tope:
                        continue
                    raise
            self._anotar(
                nombre, herramienta, argumentos, "ok", inicio, resultado=resultado, cuenta=cuenta
            )
            return resultado
        raise AssertionError("inalcanzable")  # pragma: no cover

    async def _llamar(self, herramienta: herramientas.Herramienta, argumentos: dict) -> Any:
        if herramienta.asincrona:
            corrutina = herramienta.funcion(self.contexto, **argumentos)
            if herramienta.tiempo_max_s:
                return await asyncio.wait_for(corrutina, herramienta.tiempo_max_s)
            return await corrutina
        return herramienta.funcion(self.contexto, **argumentos)

    def _anotar(
        self,
        nombre: str,
        herramienta: Optional[herramientas.Herramienta],
        argumentos: dict,
        estado: str,
        inicio: float,
        *,
        resultado: Any = None,
        error: Optional[BaseException] = None,
        cuenta: Optional[dict] = None,
    ) -> None:
        tokens_entrada, tokens_salida = de_la_cuenta(cuenta or {})
        resumir_args = (
            herramienta.resumir_argumentos if herramienta else herramientas._argumentos_sin_texto
        )
        resumen = None
        if error is None and herramienta is not None:
            try:
                resumen = _json_acotado(herramienta.resumir(resultado), 2000)
            except Exception:  # noqa: BLE001 — sin resumen, el paso igual queda
                resumen = None
        self.pasos.append(
            {
                "orden": len(self.pasos) + 1,
                "herramienta": nombre[:60],
                "argumentos_hash": _huella(argumentos),
                "argumentos_resumen": _json_acotado(resumir_args(argumentos), 500),
                "resultado_resumen": resumen,
                "estado": estado,
                "duracion_ms": int((time.monotonic() - inicio) * 1000) if inicio else 0,
                "tokens_entrada": tokens_entrada,
                "tokens_salida": tokens_salida,
                "error_codigo": type(error).__name__[:60] if error is not None else None,
                "error_mensaje": _mensaje(error) if error is not None else None,
            }
        )

    def volcar(self, db) -> int:
        """Pasa a la sesión los pasos que todavía no están en ella. No guarda: el commit es
        del orquestador. Devuelve cuántos pasó."""
        from app.models.db import AgentePasoRecord

        nuevos = self.pasos[self._volcados :]
        for paso in nuevos:
            db.add(AgentePasoRecord(trabajo_id=self.contexto.trabajo_id, **paso))
        self._volcados = len(self.pasos)
        return len(nuevos)

    def para_la_respuesta(self) -> list[dict]:
        """Los pasos, cortos, para el resultado del auditor (sección 13: `pasos`)."""
        return [
            {
                "orden": p["orden"],
                "herramienta": p["herramienta"],
                "estado": p["estado"],
                "duracion_ms": p["duracion_ms"],
            }
            for p in self.pasos
        ]
