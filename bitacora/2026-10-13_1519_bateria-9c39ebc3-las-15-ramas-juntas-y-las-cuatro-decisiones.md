### Batería 9c39ebc3: las 15 ramas juntas y las cuatro decisiones de Yesid (13-10)

**De dónde sale.** Yesid corrió la batería de prueba de la IA con el código
9c39ebc3 (`BATERIA_IA_20261013_b2.xlsx`, 78 escritos). Quedaron 5 NO LISTO de
verdad:
- N01-3, N02-2 y N02-3 no nombraban lo que objeta la entidad;
- N08-1 afirmaba soportes que la IA no recibió;
- N19-1 traía una cita que no se podía comprobar.

Además salían LISTO escritos que no se podían radicar. Se revisó cada escrito
contra el prompt con que se escribió, y casi siempre la causa estaba en lo que el
motor le decía a la IA, no en la IA.

**Cómo se trabajó.**
- Los arreglos que no necesitaban decisión los hicieron 15 grupos a la vez, cada
  uno en su rama y con pruebas que fallaban con el código de antes.
- Las cuatro preguntas que sí la necesitaban se le hicieron a Yesid. Sus
  respuestas ya están aplicadas, y anotadas en el registro de decisiones
  (`docs/DECISIONES_DEL_AUDITOR.md`, sección 5.6, MG-01 a MG-08). Esa sección es
  nueva: las decisiones del motor del 30-09, 05-10, 08-10 y 09-10 tampoco estaban
  ahí.
- Al juntar las ramas quedaron seis cabos sueltos, y se arreglaron en un commit
  aparte.

**Las cuatro respuestas de Yesid (13-10), textuales:**
1. Cobro doble: «Sí, NO LISTO».
2. RIPS no leído: «Sí, también el RIPS».
3. Documento que la norma sí exige: «Quitar el empuje y frenar».
4. Art. 168: «Una sola regla».

**Lo que cambia en los escritos:**
- **Cobro doble (MG-01).** Decir que la EPS no probó la duplicidad, o que la
  carga de la prueba es de ella, ya cuenta como negar el cobro doble. Hay segundo
  intento con la fórmula del 30-09 y, si la IA insiste, NO LISTO. En cantidades
  pasa lo mismo con «la carga de la prueba recae en la EPS».
- **RIPS (MG-03).** Lo que el escrito afirma del RIPS sin haberlo leído queda NO
  LISTO. En la causal SO61 (campos del RIPS) el motor ahora sí le pasa el RIPS a
  la IA.
- **Documento que el Anexo 1 sí exige (MG-04).** El motor ya no le da a la IA el
  argumento de «no exigible» para ese documento. Si lo escribe, hay segundo
  intento y después NO LISTO.
- **Art. 168 (MG-05).** El prompt y la red deciden con una sola regla. Cuenta
  lo que escribe la entidad, no el nombre de la causal copiado del Manual.
- **Contrato (MG-06).** Donde el BLOQUE 1 dice que no regía contrato, ya no le
  llega a la IA por otro lado: ni en las cláusulas, ni en el banco de respuestas,
  ni en las causales adicionales. La tarifa institucional va rotulada «de
  referencia, no pactada». Pasaba en N16, N17 y N25; en N25 iba contra DS-09.
- **Plantillas del banco.**
  - Cada plantilla TA va solo a la glosa que habla de lo suyo.
  - El párrafo «FRENTE A LA GLOSA…» nombra lo que objeta la entidad (N01, N02).
  - El ejemplo de la «autorización tácita» ya no se sirve.
- **Normas.**
  - El motor dejó de describirle mal varias normas a la IA (los art. 56 y 57,
    «plena prueba», el silencio favorable).
  - A la Policía, al FOMAG y al PPL les llegan sus propias obligaciones.
- **Norma derogada.** Con la atención posterior a la derogatoria, el escrito
  queda NO LISTO, y el revisor también mira la tabla de soportes. Ojo: con el
  RIPS en el servidor van a subir los NO LISTO por esta causa.
- **Formato DGH (es plata).** En una glosa con varios códigos, el archivo perdía
  las respuestas de los códigos secundarios. Ya no las pierde.
- **Chat del gestor.** Ya no le dice al auditor que el silencio de la EPS levanta
  la glosa. Ahora dice lo mismo que MG-07: conciliación y, si hace falta, la
  Superintendencia.
- **Avisos.** Hay ocho avisos falsos menos y varias lecturas que fallaban ya
  leen bien.
- **La batería.** Cuenta el cobro doble con el mismo patrón que el motor. Antes
  daba «ok» en los tres N18 que el motor ya frena.

**Control y revisión.** _(se completa al cerrar)_

#### PENDIENTE

- **Preguntas para Yesid:** P-42 a P-52 del registro de decisiones (sección 7,
  «Motor de Glosas»), con la pregunta lista y lo que se hace mientras tanto.
- **Lo que solo dirá la IA de verdad:** si nombra el producto en N01 y N02, si
  usa la fórmula en N18 y N19, y si deja de afirmar soportes y el RIPS.

#### LO QUE SIGUE

- **Yesid**, cuando fusione el PR:
  1. Bajar el código al PC, en PowerShell con la sesión normal: `cd C:\motor-glosas\repo`
     y luego `.\tools\autodeploy_motor_local.cmd YA`.
  2. Correr la batería, también con la sesión normal y desde
     `C:\motor-glosas\repo`: `.\tools\PROBAR_IA_NUEVA.cmd`.
  3. Mandar el Excel.
- Con el Excel: contar los NO LISTO y separar los aciertos de los que frenan un
  escrito bueno.

#### CHANGELOG

_(se completa al cerrar)_
