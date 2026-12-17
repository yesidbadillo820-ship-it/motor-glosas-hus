# Plan del piloto: agente de bandeja

## Objetivo

Pasar el motor de ejecutar solo reglas fijas a un agente de IA enfocado en
salud, aprovechando el conocimiento que ya tiene el motor. El primer piloto
es acotado:

> Tomar una glosa abierta de la bandeja, revisar los soportes de su factura y
> dejar la respuesta escrita lista para revisión humana.

El agente no envía correos, no radica respuestas y no marca glosas como
respondidas. La decisión final siempre queda en manos de una persona.

## Punto de partida

El motor ya tiene las piezas necesarias:

- **Análisis completo con IA:** `app/api/routers/analizar.py` y
  `app/api/routers/glosas.py` (`_reanalizar_impl`) leen los soportes del
  servidor, usan contratos, tarifas, normas, precedentes y verifican el escrito.
- **Revisión de soportes:** `bandeja_glosas.soportes_de_la_glosa` lista los
  documentos de la factura, cuáles exige la causal y cuáles no se han podido
  leer.
- **Borradores para revisión humana:** `auto_pilot_worker` ya define el estado
  `PENDIENTE_APROBACION_HUMANA` y la bitácora inmutable
  `AutoPilotBitacoraRecord`. La máquina nunca escribe `RESPONDIDA`.
- **Herramientas del asistente:** `asistente_maestro.py` ya expone consultas de
  soportes, expediente, normas, contratos y tarifas.

El piloto no reemplaza nada de eso: lo orquesta de forma controlada.

## Qué se construye en esta primera entrega

1. Servicio `app/services/agente_bandeja.py`:
   - `tomar_de_la_bandeja`: elige la siguiente glosa abierta de la bandeja del
     usuario, sin las que ya están esperando aprobación humana y sin las que ya
     tienen decisión de la entidad.
   - `revisar_soportes`: resume cuántos soportes hay, cuántos exige la causal,
     cuántos cita el escrito y si el índice de soportes está a medio construir.
   - `preparar_glosa`: ejecuta el análisis completo del motor sobre esa misma
     glosa, revisa los soportes, verifica que el escrito sea real y deja la
     glosa en `PENDIENTE_APROBACION_HUMANA` con una nota clara.
2. Rutas nuevas en `app/api/routers/agente_bandeja.py`:
   - `POST /agente/bandeja/siguiente`: toma la siguiente glosa y la prepara.
   - `POST /agente/bandeja/preparar/{glosa_id}`: prepara una glosa específica.
   - Las dos corren siempre por detrás (trabajo pesado): contestan `202` con
     `trabajo_id` y el resultado se recoge con `GET /por-detras/{trabajo_id}`
     y `GET /por-detras/{trabajo_id}/respuesta`. Así el túnel no corta el
     análisis con IA real.
3. Registro en la bitácora de decisiones del piloto y en la auditoría:
   - quién lo corrió, qué glosa, qué soportes revisó, qué modelo escribió y si
     quedó lista o no;
   - nunca se guardan nombres de pacientes en la bitácora.

## Reglas de seguridad del piloto

- El agente solo puede dejar la glosa en `PENDIENTE_APROBACION_HUMANA`.
- Nunca escribe `RESPONDIDA`, `ENVIADA` ni radica ante la EPS.
- No envía correos.
- No corre si el índice de soportes está a medio construir.
- Si el análisis no produce un escrito real (por ejemplo, solo un letrero de
  «requiere soportes»), no la deja en aprobación humana: informa el motivo.
- No toca glosas cerradas ni glosas con decisión de la entidad.
- Todo fallo se registra y deja la glosa como estaba.

## Flujo del piloto

1. Tomar una glosa abierta de la bandeja del usuario.
2. Revisar los soportes de la factura en el índice del motor.
3. Rehacer el escrito con el mismo motor completo de «Analizar glosa»,
   incluyendo la lectura de soportes.
4. Verificar que el escrito sea real y haya quedado calificado.
5. Dejar la glosa en la bandeja de aprobación humana, con el escrito y el
   resumen de lo revisado.
6. Mostrar en la respuesta los pasos y el motivo si no quedó lista.

## Cómo se mide

- Una glosa de prueba en la bandeja termina en la lista de borradores para
  aprobación humana.
- El escrito quedó generado y calificado por el motor.
- La bitácora muestra la decisión con el actor, el modelo y los soportes.
- La glosa no queda marcada como respondida ni se envía nada.
- El reporte de la respuesta dice cuántos soportes había, cuántos se leyeron y
  qué avisos dio el motor.

## Siguientes pasos, después del piloto

1. Probar el piloto con una glosa real en el PC de cartera y medir tiempos y
   calidad del escrito. La guía paso a paso está en
   `docs/GUIA_PRUEBA_PILOTO_AGENTE_BANDEJA.md`.
2. Agregar una pantalla sencilla para lanzar el piloto y ver el resultado.
3. Convertir más funciones del motor en herramientas del agente (correo listo,
   radicación, pagos, conciliación) y ampliar de a un flujo a la vez.
4. Medir cada flujo contra el proceso manual antes de darle más autonomía.
