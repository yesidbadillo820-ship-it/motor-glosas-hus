# Constructor de Agentes

> **RETIRADO el 19-08-2026** (commit `7f86c128`). Lo pidió Yesid: «solo funciona con
> Anthropic, quitarlo, porque si no, entonces creditos, no hace nada, entonces para
> que tenerlo». En su base había «Agentes creados: 0», y los dos agentes de prueba
> devolvieron Error 502: el asistente solo habla con Anthropic, y la red del hospital
> corta la salida hacia api.anthropic.com. Se borró el botón, la pantalla, el
> router, el modelo y sus pruebas; `/agente/lotes/` (la cola de los bots) sigue viva.
> Lo que sigue abajo describe el módulo como era, y queda como historia. El agente
> que se está armando desde el 23-11-2026 está en PN-80.

**Qué es.** Menú → Herramientas → **Agentes**. Un agente es una **ficha**,
no código: nombre, misión (qué hace y para qué), instrucciones (cómo debe
trabajar) y las herramientas del sistema que tiene permitidas. Se
construye desde la pantalla en un minuto y corre de inmediato.

## Cómo funciona por dentro

El agente corre con el **mismo motor del asistente maestro**: su misión e
instrucciones se montan encima del sistema base, y las herramientas se
**recortan a las permitidas por su ficha** — un agente de vencimientos no
puede tocar soportes ni contratos si no se le dieron. Por eso un agente
nuevo hereda todo lo que el sistema ya sabe (expediente, malla,
diagnóstico, soportes, tarifas…) sin una línea de código.

## Plantillas de fábrica

- **Vigilante de vencimientos** — corre el diagnóstico, ordena por plata
  en riesgo y dice qué glosas responder primero.
- **Preparador de mesa** — arma el panorama completo de un pagador o una
  factura antes de la audiencia de conciliación.

Un clic llena el formulario; se ajusta y se guarda como propio.

## Trazabilidad y permisos

| Acción | Quién puede | Queda en auditoría |
|---|---|---|
| Ver agentes y plantillas | Cualquier usuario autenticado | — |
| Construir | Auditor o superior | `AGENTE_CREADO` (misión + herramientas) |
| Correr | Auditor o superior (consume cupo IA) | `AGENTE_CORRIDO` (pregunta + herramientas usadas) |
| Retirar | Coordinador o administrador | `AGENTE_RETIRado` — la ficha no se borra |

## API

`GET /agentes` · `POST /agentes` · `POST /agentes/{id}/correr` ·
`DELETE /agentes/{id}`.
