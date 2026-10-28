### Tanda de la batería del 28-10: «dispone de», el artículo que no existe y la entidad sin nombrar (28-10)

**El pedido.** La batería de la IA del 28-10 salió con 73 de 100 puntos en la calificación a mano (bitácora `2026-10-28_1226_…`). Yesid, 28-10-2026: «dale, haz la tanda de la batería». Se hizo directo, sin revisiones de muchos agentes, para cuidar los tokens. Está anotado en DECISIONES, MG-15.

**Lo que cambió.** Cada arreglo solo marca o pide el segundo intento: ninguno reescribe el escrito.
1. **«DISPONE DE» como soporte afirmado.** N24-1 («EL HOSPITAL DISPONE DE LA DOCUMENTACIÓN REQUERIDA EN SUS SISTEMAS») y N24-3 («DISPONE DEL INFORME») salían LISTO sin ningún soporte a la vista. Ahora los frena el mismo freno que ya frenaba «reposa» u «obra en el expediente». «LA NORMA DISPONE QUE…» no cuenta. De los 78 escritos de la batería, frena justo esos dos.
2. **El artículo que no existe.** En N15, la entidad cita el art. 30 de la Ley 1751, y esa ley termina en el 26. El motor ya se lo daba a la IA como dato verificado, pero dos de los tres escritos no lo decían («LA SUPUESTA LIMITACIÓN… CITADA EN EL ARTÍCULO 30… NO SE AJUSTA A LA NORMATIVA»). Ahora:
   - se le pide a la IA un segundo intento con la frase exacta;
   - si insiste, el escrito queda NO LISTO con «⛔ CONFIRME ESTE DATO ANTES DE RADICAR», sin tocarle el texto.

   De los 78 escritos, marca justo N15-1 y N15-3. Se probó con el motor completo y la IA simulada.
3. **La entidad sin nombrar.** El validador del segundo intento ahora pide que el escrito nombre a la entidad, como ya pedía el código. No deja el escrito NO LISTO. De los 78 escritos, falta en 15: los 9 que marcó la calificación y otros 6 que dicen «la entidad pagadora».

   El primer VERIFICAR salió ROJO, con 8 fallas: esa regla pedía sola un segundo intento, y lo pedía siempre en los escritos que copian una plantilla del banco, porque nunca nombran a la entidad. Ahora va en el pedido solo cuando hay otro motivo, como el aviso de «demasiado largo», y no paga una llamada más por sí sola.

   En el mismo VERIFICAR salieron dos errores del freno del artículo inexistente, ya corregidos:
   - no aceptaba la refutación en la oración siguiente («…ESA LEY TERMINA EN EL ARTÍCULO 26»), como sí la acepta la regla de la refutación del 14-10;
   - leía el papel final en HTML sin quitarle las etiquetas.

**Lo que se miró y no se cambió:**
- **El art. 8 de la Ley 1751 en el corpus.** El texto oficial se bajó de la Secretaría del Senado y quedó copiado en DECISIONES, P-140. No se cargó: la plantilla CO-G05 lo cita entre comillas con otras palabras, y el revisor de citas frenaría todos los escritos que la copien. Primero decide Yesid.
- **La tarifa con una cifra que no cuadra (N22, N25).** Los seis escritos afirman el contrato o la tarifa sin la fecha del servicio:
  - en N22 (FAMISANAR, sin ninguna fecha) ya los frena el arreglo del dictamen que entró hoy (#1027, MG-12 con el contrato vigente);
  - N25 (Dispensario) depende de P-45: si la fecha de radicación vale como fecha del servicio.

  Un detector que rehaga la cuenta del escrito no se hizo: tiene mucho riesgo de alarmas falsas. Queda en PENDIENTE.

#### PENDIENTE
- **P-140 (Yesid):** ¿se corrige la cita del art. 8 en la CO-G05 con el texto oficial? Después de eso, cargar el art. 8 al corpus.
- **P-45 (Yesid):** la fecha de radicación como fecha del servicio. De eso depende el N25.
- **La cuenta de la tarifa del escrito contra la del motor**, con fecha y contrato: falta un detector, con casos reales para no dar alarmas falsas.
- **Confirmar con la batería de verdad** que N22 ya sale NO LISTO.
- **Visto, sin tocar:** una red del motor recorta «…ESA LEY ESTATUTARIA SOLO TIENE 26 ARTÍCULOS» a «…SOLO TIENE 26» en el papel final (prueba `test_bateria_b5dd_citas_revision.py`). Por eso el freno final también mira lo que escribió la IA. Falta buscar cuál red es.

#### LO QUE SIGUE
- Fusionar. Después, que Yesid corra `tools\PROBAR_IA_NUEVA.cmd` (PowerShell, sesión normal, desde `C:\motor-glosas\repo`), para medir contra el 73 de 100. La calificación a mano de los 78 cuesta tokens: avisar antes.

#### CHANGELOG
- `app/services/few_shot_gold.py`: «DISPONE DE» en `_RE_AFIRMA_QUE_EL_DOCUMENTO_ESTA`.
- `app/services/citation_verifier.py`: `articulos_que_el_escrito_no_refuta`.
- `app/services/glosa_service.py`: la regla `articulo_que_no_existe` en el segundo intento (`_defectos_que_bloquean`), el freno del final con «CONFIRME ESTE DATO», y `eps=` en las dos llamadas al validador.
- `app/services/validador_dictamen.py`: `_nombra_la_entidad`, la regla `entidad_no_mencionada` y el parámetro `eps`.
- Prueba nueva: `tests/test_services/test_la_tanda_de_la_bateria_28_10.py`, con 29 casos (3 con el motor completo).
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-15 y P-140.
