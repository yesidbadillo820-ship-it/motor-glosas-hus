### Agente de IA, Fase 6: responder una entidad completa (18-12)

Lo pidió Yesid el 18-12 en la mañana (G-81): que el gestor escoja la entidad, suba el
Excel que mandó (SANITAS) y el motor haga todo, sin ir factura por factura «como nos paso
ayer con salud mia». Va encima de la Fase 5. Lo que cambia para el área:

- **En la pantalla «Agente de IA» hay un recuadro nuevo: «Responder una entidad
  completa».**
  1. Se escoge la entidad. La lista trae las que tienen glosas abiertas y SANITAS siempre,
     porque las glosas del libro de SANITAS no cuentan como abiertas y su lote sale de su
     Excel.
  2. Si la entidad contesta con su Excel (hoy SANITAS, `900006037.xlsx`), se sube el que
     mandó. Si falta, el motor lo dice y no sigue.
  3. «Armar el lote» no gasta IA ni cambia ninguna glosa. Muestra cada factura con su
     estado (lista, NO LISTO con el motivo, sin escrito, sin calificar, ya radicada) y en
     ámbar las facturas del Excel que no están en la Bandeja del gestor.
  4. «Preparar con el agente» dice antes cuántas glosas pasan por la IA y cuánto cuestan
     más o menos en dólares (el promedio de lo que costó cada glosa con Claude en los
     últimos 30 días), y cómo va el mes contra el tope. Corre por detrás, dice cuántas
     lleva y, si se corta o se oprime «Detener», la próxima vez sigue donde iba. Lo que
     ya tiene escrito no gasta IA.
  5. «Enviar a la entidad», con el GI del día y un solo clic: el correo con el Excel lleno
     y un PDF por factura, las facturas radicadas con ese GI y el ZIP del GI descargado.
     «Enviar una prueba al buzón» manda lo mismo al buzón del hospital sin liberar ni
     radicar nada.
- **El clic manda exactamente lo que el gestor vio.** Si un escrito cambió, si una glosa
  se radicó o quedó lista después de armar el tablero, si algo no es del gestor o si el
  verificador frena un borrador del agente, no sale nada y la pantalla pide «Actualizar».
- **Los borradores del agente se liberan con ese mismo clic**, con la aprobación de la
  Fase 4 anotada (quién, cuándo, qué huella).
- **El lote no se pierde.** Debajo de la entidad salen los últimos lotes (coordinación ve
  los de todos, con quién los armó). Si el gestor se va a otra pantalla mientras el agente
  prepara, al volver le aparece abierto su último lote sin enviar. Antes, al terminar,
  habría salido un aviso de error sin sentido, porque la sección ya no estaba en pantalla.

- **El robot de la barra se cambió por «Responder una entidad completa».** Yesid, con la
  captura de «Mis glosas» (9:04 a. m.): «quisiera que se quitara ese boton y mejor quede
  ese de responder una entidad completa». El robot de «Lo urgente de hoy» (el del «99+» y
  el anillo rojo) ya no está en la barra de arriba de las pantallas de siempre; en su lugar
  va ese botón, que abre «Agente de IA». Consulta no lo ve. «Lo urgente de hoy» se sigue
  abriendo con la tecla A y desde el buscador de acciones (Ctrl K).

Lo propuso Claude y se lo dijo a Yesid: el envío es un clic del gestor, nunca solo; y las
NO LISTO y las sin calificar solo van si el gestor marca «Incluir las NO LISTO» («Enviar
igual», G-79). Si Yesid quiere que salga sin ese clic, se cambia.

De paso, en la misma pantalla: los avisos de «listo» salen en verde (usaban un tipo que
no tenía color) y las cifras de las tablas van alineadas a la derecha (usaban una clase
que no existía).

Comprobado en un navegador con datos inventados (escritorio y celular de 390 px): la
página no se sale de lado y la tabla se desliza dentro de su recuadro.

#### PENDIENTE

- Usarla con un lote real en el PC, cuando las fases estén fusionadas: primero «Enviar
  una prueba al buzón» con un lote de SANITAS.
- Un Excel de SANITAS con más de 30 facturas no cabe en un correo y hoy no sale (lo dice
  el mensaje). No ha llegado ninguno así; si llega, se decide cómo partirlo.
- Las entidades que no contestan por correo (portal, robot, físico) quedan con los
  escritos preparados y se radican en «Radicar respuestas»: el lote todavía no maneja su
  robot.
- Siguen las decisiones de Yesid de las fases anteriores: reparaciones automáticas
  (P-342) y modo completo (P-341).

El 18-12 motor-glosas ya tenía su propia P-340 («El informe que pide va primero», #1556),
y la pregunta de las reparaciones del agente, anotada después en la rama de la Fase 3, se
llamaba igual. Pasó a P-342 en esa rama y subió por merge a las fases 4, 5 y 6. Las
bitácoras de las fases 3 a 5 la siguen nombrando P-340.

#### LO QUE SIGUE

- La batería de la Fase 6 y su PR cuando salga VERDE (G-77).
- Con el primer lote real: medir cuánto se demora el lote completo frente a factura por
  factura, y si el costo estimado se parece al real.

#### CHANGELOG

- `app/services/agente/lote_por_entidad.py` (nuevo): armar (con el Excel de SANITAS o
  con lo abierto de la entidad), `entidades`, el tablero, el costo de la IA, preparar
  por detrás (reanudable, con `detener`), cancelar y enviar (revisión de todo antes,
  liberación con la aprobación de la Fase 4 y `enviar_el_paquete` en tramos de 30).
- `app/api/routers/agente_lotes_por_entidad.py` (nuevo): `/agente/lotes-por-entidad`
  (armar, lista, `entidades`, tablero, `preparar`, `detener`, `cancelar`, `enviar`);
  registrado en `app/arranque/rutas.py`; `preparar` en `RUTAS_SIEMPRE_POR_DETRAS`
  (`app/core/por_detras.py`).
- `app/models/db.py` + migración `agente_lotes_entidad_18122026`: la tabla
  `agente_lotes_por_entidad` (se llama así para no confundirse con el «agente de lotes»
  de `tools/agente_lotes.py`).
- `app/services/envio_de_la_respuesta.py`: `enviar_el_paquete` recibe `excel` y
  `aunque_no_listo` y se los pasa a `_enviar`.
- `static/v2/v2-agente.js` y `static/v2/v2.css`: el recuadro, el tablero y el envío, los
  últimos lotes (`cargarMisLotes`, `abrirLote`) y la guarda de `pintarLote` cuando la
  sección ya no está; avisos de «listo» en verde (`ok`) y cifras con `v2-num`.
- `static/index.html`: el botón `hdr-lote-entidad-btn` («Responder una entidad completa»,
  `irAResponderEntidad` con `EMBEBIDA.ir('/#/agente')`) en el lugar de `hdr-asistente-btn`;
  sus estilos; `mostrarBotonLoteEntidad` (consulta no lo ve); en el buscador de acciones,
  «Responder una entidad completa» (`noConsulta`) y «Lo urgente de hoy».
  `static/tema-navidad.css` y las pruebas de los disfraces y de la página única miran el
  botón nuevo donde miraban el robot.
- El tablero busca el último trabajo del agente de todas sus glosas en una sola consulta
  (`_ultimos_trabajos`), no una por glosa (pilar 3); `mis_lotes` trae `creado_por`.
- Pruebas: `tests/test_services/test_agente_fase6_lote_por_entidad.py` (27, contra el
  servidor de correo falso; una cuenta las consultas del tablero) y la prueba de guardia
  de la Fase 1, que ahora deja al lote usar el envío del motor.
- Docs: `docs/PLAN_AGENTE_BANDEJA.md` (Fase 6), `docs/GUIA_PRUEBA_PILOTO_AGENTE_BANDEJA.md`
  (sección 9), `PROYECTO.md` y G-81 en `docs/DECISIONES_DEL_AUDITOR.md`.
