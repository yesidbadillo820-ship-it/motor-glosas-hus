### GENESIS: la NG-454 quedó guardada y el robot no radicó dos veces (25-11) (Claude Code)

**El primer caso real del robot de GENESIS** (PROTEGER, NG-454-68001, HUS0000574344,
GI-33-5751-2026, PRI-18) **quedó guardado en el portal el 25-11-2026 a las 12:01 p. m.**

**Lo que pasó, en orden:**
1. **11:06.** El robot llenó el formulario. GENESIS le borró el «$» al escrito, el robot
   lo vio y paró antes de pedir GUARDAR. A las 11:07 se oprimió GUARDAR a mano y salió la
   pregunta del correo. Ese intento no guardó: a las 12:00 la NG seguía pendiente.
2. **12:00.** Se corrió otra vez el robot, con el escrito sin signos («PESOS»). El
   formulario quedó con el texto completo, el CUV y los vistos verdes del .zip y del
   .json. Al guardar, GENESIS preguntó **«Confirmar ¿Guardar gestion realizada?»**
   (Continuar / Cancelar), mostró «Guardando Soporte…» y terminó en **«No existen glosas
   para mostrar»**. Lo muestran las tres fotos de Yesid.
3. **13:05.** Ya fusionado el PR #1283 y desplegado en el PC, se corrió el robot nuevo con
   el escrito original. Puso «PESOS» solo y dijo en una línea: «La NG-454-68001 no está en
   la lista de glosas pendientes de GENESIS». No abrió el formulario. **No hubo doble
   radicación.** El .zip de esa corrida (`…_130550.zip`) no se subió a ningún lado.

**Lo que se aprendió de GENESIS:**
- **No da número de radicado** al guardar. Para «Marcar radicada» se propuso la NG como
  identificador del portal (PRI-15), con una observación.
- **Antes de guardar hace una pregunta que el robot no conocía:** «¿Guardar gestion
  realizada?» (Continuar). El robot solo conocía la del correo («¿Desea actualizar su
  correo…?», a la que contesta Cancelar).
- **Después de guardar sale «No existen glosas para mostrar» (OK).** Es la señal de que
  la NG ya no tiene glosas pendientes.

#### PENDIENTE
- **Que Yesid confirme** si el «Continuar» lo oprimió él a mano. Si fue así, el robot
  contesta solo las dos preguntas, el Continuar y el OK. Esa respuesta la dio Yesid en
  persona, después de escribir GUARDAR: es lo que él ya autorizó.
- **«Marcar radicada» en el motor**, con estos datos:
  - Nº de radicado: NG-454-68001;
  - el GI: GI-33-5751-2026;
  - las fotos y el .zip de la corrida de las 12:00;
  - el PDF consolidado.

  Después, revisar el `GI-33-5751-2026.pdf` contra G-53. Con eso se cierra PRI-18.

#### LO QUE SIGUE
- La parte 1 de /prime.
- En el mismo PR van dos arreglos:
  - las dos preguntas de GENESIS en el robot;
  - el ejemplo del campo del GI en «Marcar radicada», que hoy es un GI de verdad.

#### CHANGELOG
- `docs/DECISIONES_DEL_AUDITOR.md`: PRI-18, con lo que pasó a las 12:01 y a la 1:05.
