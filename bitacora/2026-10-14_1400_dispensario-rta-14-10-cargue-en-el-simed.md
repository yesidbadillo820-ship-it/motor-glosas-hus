### Dispensario: cargue en el SIMED del lote DISPENSARIO_RTA_14102026 (14-10)

**Qué es.** El lote que Yesid mandó el 14-10 para subir de una vez: 22
facturas y 44 objeciones ya confirmadas en el DGH ($36.128.174 objetado), con
3 aceptaciones ($2.009.884) y sus 2 notas crédito (NCDGH336132 → HUS557907 y
NCDGH336292 → HUS552402). Lo que llegó, cómo cuadra y lo que se entregó ya
está en `BITACORA.md`, en la entrada «14-10-2026 — Dispensario: 22
respuestas con 2 notas crédito de aceptación». Este archivo sigue el cargue
desde ahí.

**Un error de forma, ya corregido para adelante.** Esa entrada del 14-10 se
escribió a mano en `BITACORA.md` y salió en un PR propio (#959), contra las
dos reglas nuevas de `CLAUDE.md`: no escribir a mano en `BITACORA.md` y no
abrir un PR solo de bitácora. No se movió de ahí, porque moverla ahora es
justo lo que crea conflictos con los otros chats. Desde aquí, todo lo de este
lote va en este archivo y viaja con el siguiente cambio de código.

**Las tres decisiones de Yesid quedaron en el registro**
(`docs/DECISIONES_DEL_AUDITOR.md`, DS-27), con su frase:
- 557404: «Tengo la factura de compra».
- Textos del contrato 440 que chocan con DS-09: «Igual que en el DGH».
- Las 4 CL médicas ya escritas por la médica: «Que las suba el robot».

Si eso vale para todos los lotes que lleguen ya confirmados en el DGH, no lo
dijo él: lo propuso Claude y quedó como pregunta en P-59.

**El robot ya lee el mensaje completo del portal** (PR #958, fusionado). En
el piloto de la HUS555832 solo había leído el título «Información».

#### PENDIENTE

- **Terminar el cargue, en este orden**, y anotar aquí lo que imprima cada
  paso:
  1. Confirmar el piloto de la HUS555832 (`--solo HUS0000555832
     --sin-soportes`). NO_PENDIENTE = quedó enviada; SIN_PENDIENTES con «1 ya
     contestadas» = falta el botón verde.
  2. HUS0000552402 con `--con-cabeza`. Si el portal exige la nota crédito
     para poder enviar, parar y avisar.
  3. HUS0000557907, revisando antes en la grilla que la #1 sea la de $822.030
     (cuidado intermedio) y la #2 la de $1.072.489 (cuidado intensivo).
  4. HUS0000557404 con `--soportes-glosa`, con la factura de compra en
     `SOPORTES\HUS557404.pdf` (un solo PDF).
  5. Todas las demás con `--todas --sin-soportes`, y la segunda pasada.
  6. Las 2 notas con `cargar_soportes_simed.py`, una por una (`--solo 336292`
     y luego `--solo 336132`), revisando antes si las facturas aparecen en
     «Facturas Conciliadas».
- **Canal de la nota.** Es la primera nota crédito que sale de un trámite de
  objeción y no de un acta. Si las facturas no aparecen en «Facturas
  Conciliadas», preguntarle al gestor del Dispensario por dónde la recibe.
- **557404, «SUTURAS MENISCALES» ($5.369.500):** confirmar con el cirujano que
  es el anclaje Corkscrew; la factura de compra que se adjunte tiene que ser
  la de ese anclaje.
- **La clave del SIMED sigue sin cambiarse** (DS-17).

#### LO QUE SIGUE

El paso 1: que Yesid pegue lo que imprime el robot con la HUS555832.

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`: DS-27 (lo que decidió Yesid el 14-10 para
  este lote) y P-59 (si vale para los lotes siguientes; lo propuso Claude).
- Sin cambios de código en este archivo. El arreglo del robot del SIMED
  (`leer_mensaje_portal` en `tools/responder_glosas_simed.py`, con 5 pruebas en
  `tests/test_tools/test_simed_mensaje_portal.py`) ya entró con el PR #958.
