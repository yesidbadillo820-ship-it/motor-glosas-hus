### El candado del 85 % ya no bloquea el escrito corregido a mano (30-11) (Claude Code)

La HUS0000570465 de SANITAS (SO3601, $ 21.488.164, vencía el 30-11). Yesid corrigió el
escrito con «✍ Corregir a mano». El motor lo dejó «✓ LISTO PARA RADICAR» y el control de
calidad le dio 100/100. Aun así, en «Analizar glosa», «Marcar RESPONDIDA» salió gris:
«La confianza de la IA (50 %) no supera el umbral del 85 %. Corrija el dictamen
(re-analizar o editar) y vuelva a intentar». Ya lo había corregido. Ese día la marcó
desde la Bandeja, donde ese candado no existe.

**Por qué pasaba:** esa «confianza» no mide el escrito. Sale de la probabilidad de que
la entidad ratifique (su historial con la causal), de las plantillas guardadas y del
largo del dictamen. Cuando el motor la clasifica «REVISAR», vale 50 % fijo; en
«CASI LISTA», nunca pasa de 75 %. Por eso corregir el escrito no la movía, aunque el
aviso pedía justo eso.

**Y estaba al revés en las de más riesgo:** cuando el motor clasifica la glosa
«INTERVENIR», la cifra es 30 % más la probabilidad de que la entidad ratifique. Con una
probabilidad del 55 % o más, pasaba del 85 % y el botón se dejaba oprimir. Se dejaban
marcar justo las que el candado del 03-09 quería frenar.

**Lo que se hizo:**
- Si el gestor corrigió el escrito a mano y los frenos del motor lo dejaron LISTO, esa
  confianza ya no bloquea «Marcar respondida». Se mira el escrito de esa glosa; en la
  glosa del libro, el de cada uno de sus conceptos, que todos deben estar corregidos a
  mano y LISTOS. Los hallazgos graves del control de calidad y la zona roja siguen
  bloqueando igual.
- «INTERVENIR» bloquea por sí mismo, sin mirar la cifra.
- El aviso dice cómo se desbloquea: «Corríjalo con «✍ Corregir a mano»…». Volver a
  analizar no siempre basta.
- La confianza no se tocó: es la misma cifra de siempre, en todas las pantallas.

#### PENDIENTE
- La Bandeja no tiene este candado: allí «Marcar respondida» solo avisa si el escrito
  está NO LISTO. Las dos pantallas siguen distintas. Si Yesid quiere que sean iguales,
  lo decide él (lo propuso Claude).
- El hueco del freno que mostró esta misma factura: «LOS DEMÁS DOCUMENTOS ADJUNTOS
  CONFIRMAN … EL AGOTAMIENTO DE COBERTURA» (el verbo antes del documento) pasa sin
  marcarse.

#### LO QUE SIGUE
- Arreglar ese hueco del freno, con su prueba.

#### CHANGELOG
- `app/services/respuesta_del_concepto.py`: `corregido_a_mano_y_listo(db, glosa)`.
- `app/api/routers/autopilot.py`: `GET /autopilot/glosa/{id}` devuelve
  `corregido_a_mano_y_listo`. Si no se puede mirar, sale `False` y el candado sigue
  como estaba.
- `static/index.html`: `_bloqueosEstadoFinal` (la confianza no bloquea lo corregido a
  mano y LISTO; «INTERVENIR» bloquea) y el texto del aviso.
- Pruebas: `tests/test_services/test_el_candado_del_85_con_el_escrito_a_mano.py` (13).
  Con la página de antes fallan 4.
- `tests/test_api/test_reanalizar_por_detras.py`: la primera batería salió ROJA por
  `test_dice_que_esta_esperando_la_lista_de_soportes`, que no tiene que ver con este
  cambio. Con el equipo cargado, la consulta alcanzaba a ver el aviso siguiente («El
  motor está leyendo los soportes…») y la prueba lo tomaba por error. Se repitió a
  propósito con el procesador ocupado y salió ese mismo aviso. Ahora la prueba mira el
  aviso de la lista por un lado y acepta el siguiente: con carga pasó 6 de 6 veces.
