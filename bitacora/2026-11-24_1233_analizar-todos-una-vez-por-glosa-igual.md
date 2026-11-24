### «Analizar todos» analiza una sola vez cada glosa igual (24-11) (Claude Code)

**La decisión (MG-24).** Yesid, en el cuadro de preguntas del chat, a «¿Cómo quiere
que el motor responda los renglones con la misma glosa?»: «Una vez por glosa igual
(Recomendado)». Después, al ver lo que tardaba todo: «la idea es no quedarme aca es
sacar todo».

**Por qué.** La HUS0000574344 tardó 10 minutos en 3 conceptos. Con el libro del
17-11, las 15 facturas son unos 2.000 renglones (unas 100 horas) y unos 445 grupos
(unas 22 horas):

| Factura | Renglones | Análisis con grupo |
|---|---|---|
| SANITAS | 40 | 1 |
| SEGUROS DEL ESTADO | 136 | 1 |
| FAMISANAR contributivo | 44 | 15 |
| FAMISANAR subsidiado | 66 | 25 |
| POSITIVA | 330 | 154 |
| SALUD TOTAL contributivo | 1.328 | 203 |
| SALUD TOTAL subsidiado | 29 | 28 |
| MUNDIAL | 4 | 1 |
| PROTEGER | 3 | 1 |

**Cómo quedó:**
- **Qué es la misma glosa.** El mismo libro, el mismo código y la misma observación
  de la entidad; en las de tarifa (TA), también el mismo servicio. Un renglón sin
  código o sin observación, o que no va en «⚖ Defender», va solo. La regla está
  escrita igual en la pantalla (`_loteLlaveDelGrupo`) y en el servidor
  (`llave_del_grupo`), y el servidor la vuelve a mirar.
- **El análisis.** «⚡ Analizar todos» analiza un renglón por grupo con el texto del
  grupo: «LA MISMA GLOSA EN 3 RENGLONES DE LA FACTURA: CUPS … ; CUPS …» y el valor
  objetado de todos. El aviso de antes dice cuántos análisis serán.
- **La copia.** Al terminar, el servidor (`/analizar/copiar-al-grupo`) le pasa la
  respuesta a los demás renglones, sin otra llamada a la IA.
  - Cada renglón queda con su propia glosa oculta, con su plata (lo objetado de su
    renglón; lo aceptado, 0 al defender).
  - El renglón que se analizó vuelve a la plata de su renglón.
  - No se toca el renglón con la decisión de la entidad o con nota crédito: sale
    en la lista roja con el motivo.
  - Una aceptación parcial no se reparte.
  - Cada copia queda en el registro de actividad («Le pasó a este renglón la
    respuesta de otro renglón con la misma glosa») con el número de su glosa de
    origen.
- **El tablero.** Cada renglón sale con su estado. Si falla el renglón analizado o
  la copia, los de su grupo van a la lista roja con el motivo. «Seguir con los que
  faltan» los vuelve a juntar.
- **El PDF.** La glosa del libro y el consolidado del lote llevan una hoja por
  grupo, con la suma de sus renglones. Solo se juntan los renglones que se copiaron
  de verdad: dos aceptaciones iguales hechas por separado van cada una en su hoja.
  La portada ya no dice que falta un renglón que se contestó con su grupo.
- **«Refinar».** Refinar el escrito del renglón analizado (en el lote o en la
  bandeja) pasa el cambio a los renglones que tenían su mismo escrito. El que se
  volvió a analizar solo no se pisa.
- La guía (2.4) lo explica.

**Comprobado:**
- `tests/test_services/test_la_misma_glosa_se_contesta_una_vez.py`: pasan sus 21
  pruebas. El renglón analizado se guarda por el camino de verdad
  (`_persistir_y_responder`) y con el texto del grupo.
  - Con el PDF por grupo apagado fallan 3.
  - Sin devolverle la plata al renglón analizado falla 1.
  - Sin cubrir los renglones del grupo en el consolidado falla 1.
- `tests/test_frontend/test_analizar_todos_una_vez_por_glosa.py`: 16 pruebas con
  las funciones de verdad de la pantalla en Node. Más las 15 del tablero de
  siempre.

#### PENDIENTE
- Probarlo con una factura de verdad. La primera grande es FAMISANAR (vence el
  27-11).
- Si una copia falla por la red, el renglón analizado queda con el valor del
  grupo hasta que se vuelva a copiar con «Seguir con los que faltan».

#### LO QUE SIGUE
- Que Yesid fusione el PR, corra `tools\autodeploy_motor_local.cmd YA` y dé
  «⚡ Analizar todos» en las FAMISANAR, SANITAS y SEGUROS DEL ESTADO.

#### CHANGELOG
- `app/services/respuesta_del_concepto.py`:
  - `llave_del_grupo` y `copiar_al_grupo`;
  - `_origen_de_cada_copia`, `copias_de_un_origen` y `pasar_el_cambio_a_los_gemelos`;
  - una hoja por grupo en `papel_de_la_glosa_del_libro` y `hojas_del_consolidado`;
  - `faltantes_del_consolidado` cubre el grupo.
- `app/api/routers/analizar.py`: `POST /analizar/copiar-al-grupo`.
- `app/api/routers/glosas.py`: «Refinar» pasa el cambio al grupo y responde
  `gemelos`.
- `app/models/schemas.py`: `CopiaAlGrupoIn`, `RenglonCopiado`, `RenglonSaltado`,
  `CopiaAlGrupoOut`.
- `app/services/registro_actividad.py`: el nombre de `RESPUESTA_DEL_GRUPO`.
- `static/index.html`:
  - `_loteLlaveDelGrupo`, `_loteAgrupar`, `_textoDelGrupo` y `_loteCopiarAlGrupo`;
  - los cambios en `_correrLote`, `responderTodosLosConceptos`,
    `procesarConceptosSecuencial` y `aplicarRefinarLote`.
- Pruebas: las dos de arriba, y `test_el_lote_como_tablero.py` con las piezas
  nuevas.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (2.4).
