### FAMISANAR subsidiado HUS0000576192, enviada, y lo que salió (27-11) (Claude Code)

Yesid, 27-11-2026: «terminemos las que teniamos pendiente ayer de una vez». Ese día vencían
tres de las 15 del 17-11: FAMISANAR subsidiado HUS0000576192, FOMAG HUS0000580849 y SURA ARL
HUS0000574652.

**La HUS0000576192 ($ 1.095.900, 66 renglones), enviada:**
- **La medición sin IA** (`tools/medir_el_libro_sin_ia.py --facturas HUS0000576192
  HUS0000580849 HUS0000574652 --con-expediente`). Yesid la corrió en el PC y subió el Excel. Las
  respuestas son 31, porque los renglones con la misma glosa van juntos. El motor contesta solo
  23 y deja 8 para la IA. La IA no cuesta nada en la medición, y así se supo qué mirar antes de
  analizar.
- **El análisis de verdad, con el motor ya al día** (P-251 y P-256 fusionados): las 31 salieron
  LISTO. Ocho escritos de la IA no se podían radicar así:
  - seis de cobertura (jeringas de 5 y 10 ml, tramadol, furosemida en ampolla, solución salina y
    enoxaparina) eran genéricos. Uno nombraba al paciente, otro decía que los soportes
    «confirman» algo que nadie leyó, y otro citaba un «catálogo de materiales de la UPC» que no
    existe;
  - el ionograma no citaba el anexo;
  - la Rx de tórax decía «conforme a la tarifa pactada» con $ 100 de más. Además decía que la
    entidad aplicó «un código SOAT diferente», cosa que la glosa no dice, y que la entidad no
    identificaba la tarifa, cuando sí la identificó.
- **Los 8 se corrigieron con «✍ Corregir a mano».** Fue la primera vez con una factura de
  verdad, y funcionó: «El escrito pasó los frenos: LISTO PARA RADICAR».
  - Los seis de cobertura llevan el texto fijo del motor (G-60), sacado con su misma función
    (`cobertura_pbs.escrito`). Es el mismo que el motor puso a los demás renglones de cada
    producto; solo cambia el valor.
  - El ionograma: el **Anexo 3 de la Res. 2765 de 2025** trae la subcategoría **90.3.6.05
    IONOGRAMA [CLORO SODIO POTASIO Y BICARBONATO O CALCIO]**, en la página 128. El **artículo 6**
    dice que lo de los Anexos 2 y 3 se financia con la UPC. Se leyó en el PDF oficial del
    Ministerio. El artículo va sin comillas en el escrito, porque el motor todavía no lo tiene
    en su biblioteca.
  - La Rx de tórax defiende toda la glosa, como lo decidió Yesid el 26-11.
  - Una trampa de la pantalla: Yesid pegó primero el texto en el cuadro de «Refinar», no en el
    de «Corregir a mano». El motor contestó «El escrito no cambió», y no se perdió nada.
- **El PDF que se envió (70 hojas), revisado completo.** Las 31 respuestas cuadran: el valor de
  la tabla, el del escrito y el del pago son el mismo. La suma da $ 1.095.900, igual que la
  carátula, con $ 0 aceptados.
- **Enviada el 27-11 a las 09:05** desde glosasydevoluciones@hus.gov.co, con «Enviar a
  FAMISANAR». Yesid usó el GI de ayer, **GI-33-5755-2026**. La carpeta del GI quedó con las dos
  facturas: 108 hojas, la carátula y 107 folios. La 576192 lleva 71 y la 577566 lleva 36, cada
  una con su constancia. Suman $ 1.618.909 objetados y $ 0 aceptados.
- **El `.env` del PC ya no tiene `GLOSAS_CORREO_CLAVE=`.** Yesid lo quitó con el comando que le
  dio Claude, y el resultado fue «Quitada». Era una clave escrita a la vista, y el motor entra
  con la autorización de Google.

#### PENDIENTE
- **El rebote:** «El mensaje se ha bloqueado» para notificacion.glosas@famisanar.com.co. Las
  otras tres direcciones no rebotaron, y una de ellas es respuestaglosas@, la de radicación.
  Faltan dos cosas:
  - el texto técnico del rebote;
  - saber si el correo de ayer (HUS0000577566) también rebotó.

  Quitar esa dirección de la lista (`app/data/correo_de_respuesta_de_glosas.json`), o pedirle a
  FAMISANAR que reciba los correos del hospital, lo decide Yesid.
- **Rx de tórax:** FAMISANAR paga $ 104.300, que es justo el 95 % de lo facturado ($ 109.800).
  Si los $ 109.700 del anexo son el SOAT pleno y el −5 % va encima, la entidad tendría razón.
  Lo mira Yesid en el anexo del contrato. El escrito ya salió.
- **Bilirrubina:** se facturó el 903809S2 «total», y el contrato tiene el 903809 «total y
  directa». Falta que Yesid diga qué se hizo.
- **Para el motor (próximo cambio):**
  - por qué seis renglones solos de cobertura se fueron a la IA, cuando el mismo producto con
    otros renglones sale con el texto fijo. Con los primeros 500 caracteres de la observación,
    los dos salen con texto fijo, y la medición corta ahí. Hace falta la observación completa,
    que sale de una consulta de solo lectura a `conceptos_glosa` en el PC;
  - el PDF radicable deja 6 hojas casi en blanco: la línea de los correos se pasa sola a otra
    hoja;
  - después de «Corregir a mano», el «Fundamento normativo» y la pestaña «Por qué este
    veredicto» siguen siendo los del análisis anterior;
  - ayudas en «Corregir a mano»: avisar si el texto largo quedó en el cuadro de «Refinar», y
    que el aviso rojo se borre al escribir;
  - el texto del correo dice «las glosas iniciales de las facturas … de cada factura» aunque
    vaya una sola factura. Es el texto del correo del 06-11, que llevaba cinco. Para una sola,
    Claude propone el singular; lo decide Yesid;
  - **#54, los anexos 2 y 3 de la Res. 2765 como datos del motor.** El PDF oficial ya se leyó:
    el Anexo 2 va en el texto desde el renglón 6672 y el Anexo 3 desde el 9843. El artículo 6
    va a la biblioteca de normas.

#### LO QUE SIGUE
- FOMAG HUS0000580849 ($ 117.300, TA0201 del 890282 frente al acuerdo 79206): la IA. Hay que
  analizarla en el motor y revisar el escrito. Ojo con P-44: no está confirmado si FOMAG paga el
  SOAT −15 % o el −20 %.
- SURA ARL HUS0000574652 (vencía el 27-11): se contesta desde el chat (PRI-28) con la respuesta de
  las médicas (MG-26).
