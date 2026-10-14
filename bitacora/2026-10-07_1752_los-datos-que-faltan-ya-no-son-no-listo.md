### Lo que falta completar ya no sale como NO LISTO (07-10, noche)

**Lo que pidió Yesid:** «implementar todas las mejoras necesarias para que ya
se deje de salir respuestas con NO LISTO… que salgan NO LISTO 72 de 78 es
inaceptable».

**Lo que se encontró, medido sin IA y sin gastar un peso:**
- Se corrieron los 58 casos de las dos baterías con una IA de prueba que
  contesta la objeción con las palabras de la entidad.
- Con el código de antes (14adbe56) salían **51 de 58 NO LISTO**. 49 por cosas
  que el auditor completa y 2 (B28 y N26) por la entidad sin identificar, que
  es un defecto y sigue NO LISTO (corregido el 08-10: decía «ninguno por un
  defecto»). Los motivos, contados por caso (un caso puede tener varios):
  - 46 porque el soporte de la causal no está en la carpeta del servidor. En
    la batería el expediente va vacío a propósito.
  - 18 por «el documento le da instrucciones al auditor». Esa frase la ponía
    **el propio motor**: la ficha del contrato escribía «VERIFICAR LA FECHA DEL
    SERVICIO ANTES DE RADICAR» dentro del papel, y otro freno lo leía y lo
    frenaba. El motor se frenaba a sí mismo.
  - 13 de tarifa: el motor exigía una cuenta que él mismo no pudo hacer, por
    no tener un contrato vigente a la fecha del servicio.
  - 2 sin entidad identificada.
- Con el código nuevo, la misma medición da **2 de 58 NO LISTO**: los dos casos
  armados a propósito sin entidad (B28 y N26). Los otros quedan así:
  - 44 salen «listos, con un dato por completar»;
  - 11 salen listos sin pendientes;
  - 1 (B24) el motor lo rechaza a propósito, por fechas al revés (error 422).
  - (08-10: después de la revisión cambian estos números; ver
    `2026-10-08_*_revision-del-no-listo*.md`.)
- Con un escrito que **no** habla de lo que la entidad objeta siguen saliendo
  13 NO LISTO, como debe ser: los frenos de los defectos no se tocaron.
- Se mide con `python tools/medir_bateria_sin_ia.py`, en el PC, sesión
  normal, sin «Ejecutar como administrador». No toca la base ni el .env del
  motor.

**Lo que cambió:**
1. **El veredicto tiene dos listas.**
   - **NO LISTO**: un defecto del escrito.
   - **«✓ LISTO — ANTES DE RADICAR, COMPLETE…»**, en ámbar: falta un dato.
     Son cuatro datos:
     - el soporte que no está en la carpeta;
     - la fecha del servicio en una glosa de tarifa;
     - la cifra de la tarifa cuando el motor no pudo hacer la cuenta;
     - lo que necesita el texto de la factura de compra (el acto de Costos,
       la fecha).
2. **Se quedan como NO LISTO a propósito** (lo decide Yesid si quiere
   moverlos):
   - la glosa pegada es de otra factura, y la entidad sin identificar: hay que
     volver a analizar, no completar;
   - el valor que no se puede leer sin adivinar: decisión de Yesid del 06-10;
   - la ratificación sin respuesta inicial registrada: si nunca se respondió,
     la primera frase del escrito es falsa;
   - lo que el texto de factura de compra no contesta, o afirma sin poderlo
     comprobar.
   - Regla para lo que no esté claro: se queda como defecto.
3. **La ficha del contrato ya no le da órdenes al auditor dentro del papel.**
   Que falta la fecha lo dice el motor en su propio aviso («FALTA LA FECHA DEL
   SERVICIO PARA SABER QUÉ CONTRATO RIGE»), solo en las glosas de tarifa.
4. **El aviso de tarifa cambió.** Antes era rojo: «EL MOTOR HIZO LA CUENTA Y
   EL ESCRITO NO LA MUESTRA». Ahora es ámbar, «COMPLETE LA CUENTA DE TARIFA
   ANTES DE RADICAR», y trae como referencia lo que da el tarifario oficial.
   Qué tarifa rige es plata del hospital: la cifra la pone el auditor.
5. **En la pantalla:**
   - con un dato pendiente, «Marcar respondida» pide confirmar que se
     completó;
   - en el lote, esos conceptos salen «✓ Listo — falta un dato» y no
     impiden marcar la factura (también con confirmación);
   - el piloto automático no radica solo un escrito con un dato pendiente.
6. **El papel que sale del hospital no lleva los avisos del motor.** El Excel
   y el PDF radicables los llevaban: «⛔ NO RADICAR TODAVÍA», «LÉALO COMO EL
   AUDITOR…», «RELACIÓN DE SOPORTES — POR VERIFICAR», la cuenta y la fecha.
   - Se comprobó con los 57 dictámenes de la medición: el escrito llega
     entero en todos.
   - Un primer intento borraba el escrito completo cuando el aviso iba en el
     mismo renglón (caso B12). Se encontró antes del commit, se corrigió y
     quedó con su prueba.
7. **La batería de la IA** (`tools/probar_ia.py`) anota aparte lo que falta
   completar: va en una columna nueva, al final de la hoja «Escritos».

**Lo que no se ha comprobado (dicho en voz alta):**
- Todo lo de arriba está medido con IA de prueba.
- Con la IA de verdad, el escrito puede tener defectos propios, y esos siguen
  saliendo NO LISTO.
- Falta correr la batería de verdad en el PC. Se hace con
  `.\tools\PROBAR_IA_NUEVA.cmd`, en sesión normal: unos 25 minutos, con Groq,
  que es gratis.

**Lo que se vio y no se tocó** (sigue llegando al papel de la entidad; lo
decide Yesid):
- «Nota: Generado con asistencia de IA. Verificar antes de radicar ante la
  EPS.», en todos los escritos;
- «COBRO DOBLE SEÑALADO: LO DECIDE EL AUDITOR»;
- «LA GLOSA SUPERA EL VALOR FACTURADO… Verifique los dos montos»;
- «ATENCIÓN: Los códigos … no pudieron procesarse automáticamente»;
- «REVISAR ESTE BLOQUE — escalado por Quality Gate (score=70)».

Aparte de eso, la etiqueta «Revise» de la caja de puntos por revisar tiene
poco contraste: 3,71, cuando el mínimo es 4,5.

#### PENDIENTE

- **Yesid:**
  - correr la batería de verdad en el PC con este código y ver cuántos NO
    LISTO quedan;
  - decir si alguno de los motivos que se quedaron como NO LISTO (punto 2)
    debe pasar a «falta un dato»;
  - decidir si los cinco avisos que siguen llegando al papel de la entidad
    se quitan.
- **El incremento 2:** que el motor escriba el encabezado, los términos, los
  soportes y la petición, y que la IA solo escriba el argumento. Así el prompt
  baja de unos 80.000 caracteres a unos 4.000 a 7.000, y salen las
  contradicciones del prompt (decisión D7). Solo se puede medir con la IA de
  verdad.

#### LO QUE SIGUE

- Con el resultado de la batería de verdad, atacar los defectos reales del
  escrito que sigan saliendo, empezando por el más frecuente.

#### CHANGELOG

- `app/services/marcas_de_bloqueo.py` (nuevo): las marcas de bloqueo (salen de
  `glosa_service`), `MOTIVOS_QUE_SON_DATOS` y `separar_datos_y_defectos`.
- `glosa_service.py`:
  - el veredicto se parte en `motivos_bloqueo` y `faltan_datos`;
  - el piloto se frena con los dos;
  - marcas propias para la factura de compra y para la ratificación;
  - aviso nuevo de la fecha en tarifa;
  - el aviso de tarifa pasa a ámbar.
- `schemas.GlosaResult.faltan_datos`; `analizar._veredicto_de_la_aceptacion`
  usa la misma división.
- `confianza_dictamen`: la confianza solo baja por defectos.
- `glosa_ia_prompts.get_contrato`: la ficha sin «… ANTES DE RADICAR».
- `factura_de_compra`: la fecha que falta va en `faltan`, no en `confirmar`.
- `html_a_texto.quitar_cuadros_de_trabajo`:
  - quita los avisos de texto suelto y los recuadros con las marcas del freno;
  - quita la relación de soportes «por verificar» y la del índice a medio
    armar.
- `static/index.html`:
  - sello ámbar;
  - estado «falta_dato» del lote;
  - confirmación antes de «Marcar respondida».
- `tools/probar_ia.py`: la columna «Antes de radicar, complete».
- `tools/medir_bateria_sin_ia.py` (nuevo).
- Pruebas:
  - `tests/test_services/test_los_datos_que_faltan_no_son_no_listo.py` (44
    nuevas);
  - `tests/test_tools/test_probar_ia.py`: la columna nueva de la batería;
  - 8 pruebas viejas al día, cada una con el porqué.
