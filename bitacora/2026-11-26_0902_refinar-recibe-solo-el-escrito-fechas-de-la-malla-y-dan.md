### «Refinar» recibe solo el escrito, las fechas del contrato salen de la malla, y DAN (26-11) (Claude Code)

Sale de la segunda corrida de la HUS0000577566 (FAMISANAR contributivo, glosa #9456),
la del 26-11 con el motor nuevo. Yesid pegó la pantalla después de corregir con
«Refinar» la vigencia del TA0201 (concepto 42).

**Lo que se vio en esa pantalla:**

1. **El TA0201 quedó con 14-04-2027, pero con cuatro renglones de más** antes de «ESE HUS
   NO ACEPTA LA GLOSA TA0201…»: el nombre del servicio, el número del contrato, el valor
   pactado y «ARTICULO 871 CODIGO DE COMERCIO; ARTICULO 1602 CODIGO CIVIL». La IA los
   agregó al refinar: en la pantalla de antes no estaban. Iban a salir en el PDF.
   - La instrucción era reemplazar el argumento «palabra por palabra, sin agregar ni
     quitar nada».
   - La causa: «Refinar» le mandaba a la IA el dictamen entero pasado a texto. El corte
     por «ARGUMENTACIÓN JURÍDICA» solo valía en los primeros 500 caracteres. En las de
     tarifa va antes el recuadro «Tarifa pactada encontrada», que es más largo, y la IA
     lo tomó como parte del escrito.
   - Para hoy, Yesid lo corrigió con un segundo «Refinar», con el texto que se le dejó
     en el chat: borrar esos cuatro renglones y nada más. **Salió peor.** La IA
     reescribió el escrito entero:
     - quitó el contrato y su vigencia, el desglose que se le pide a la entidad y «el
       pago de los $ 435.000 objetados»;
     - agregó que los $ 87.000 reconocidos «no cuentan con fundamento en el contrato
       ni en la historia clínica».

     El escrito siguió LISTO, y la nota seguía diciendo «sin IA». Se le dijo que no lo
     mande así: con este PR fusionado, se vuelve a analizar el concepto 42 y el motor
     lo escribe solo, con el 14-04-2027. Claude propuso «Corregir a mano» sin IA y los
     frenos de MG-29 sobre lo que devuelve «Refinar» (P-256).
2. **El 15-04-2027 salía de la base del PC.** El renglón del anexo de FAMISANAR cargado
   allí dice «Vigencia hasta: 2027-04-15». El contrato firmado y la malla dicen
   14-04-2027.
3. **Los dos TA0801 se contradecían en la misma pantalla.** El escrito decía, bien, que
   lo facturado es igual a lo pactado ($ 204.300 y $ 103.500). El recuadro «Lo que usted
   va a auditar» decía «Facturado: no se pudo leer», y el de la tarifa, «NO se puede
   afirmar que la glosa sea injustificada sin esa cifra». La causa: el motor bota lo
   facturado cuando pasa de 50 veces lo objetado, para no creerle a un total de factura
   mal leído, y $ 204.300 contra $ 100 son 2.043 veces. La primera consulta, la del
   escrito, no conoce lo objetado y no lo botaba.

**Lo que quedó hecho (rama `claude/fix-import-audit-issues-xRJw7`):**

1. **«Refinar» le manda a la IA solo el escrito,** el mismo bloque que después cambia.
   Con el motor anterior, la prueba muestra que la IA recibía «📋 Tarifa pactada
   encontrada en el contrato · CUPS… Contrato…». Si la IA reescribe un texto fijo del
   área, la nota del pie deja de decir «sin IA» y dice «refinado con IA». Esa nota no
   sale en el PDF.
2. **Las fechas del contrato las pone la malla** cuando tiene ese mismo contrato (MG-13,
   «Manda la malla», 26-10). Si la malla no lo tiene, quedan las del anexo. El número
   tiene que ser el mismo: un pedazo no basta.
3. **Lo facturado que trae la glosa ya no se bota cuando cuadra:** cuando lo facturado
   menos lo reconocido, por un número entero de unidades, da lo objetado. El recuadro,
   el cuadro de la tarifa y el escrito dicen ahora lo mismo. Un total de factura mal
   leído se sigue botando.
4. **DAN:** Yesid lo quiere «mas amigable mas tierno, claro que de cuerpo completo».
   Claude le mandó un boceto original, con los seis estados y el cuerpo completo en la
   barra de arriba, donde hoy solo se le ve la cabeza. Sigue siendo el robot verde y
   azul de SINAC. El motor no se tocó: espera su visto bueno (P-255).

**26-11, tercera corrida, con el PR #1288 fusionado y desplegado.** Yesid volvió a
correr el lote de la HUS0000577566:
- el TA0201 salió escrito por el motor, sin IA, «CON VIGENCIA DEL 15-04-2026 AL
  14-04-2027», con el desglose y el pago de los $ 435.000;
- los dos TA0801 dicen en el recuadro lo mismo que el escrito (facturado = pactado,
  $ 103.500 y $ 204.300).

Las tres correcciones quedaron probadas con el caso real.

**El PDF que bajó para radicar (35 hojas)** está bien: la carátula cuadra (15 conceptos,
44 renglones, $ 523.009 no aceptados) y no lleva ningún recuadro interno. Tenía tres
detalles de forma, que ya se arreglaron en el motor para las próximas, con prueba
(`test_el_papel_lleva_el_nombre_entero_de_la_entidad.py`):
- en cada hoja, el nombre de la entidad se cortaba a 90 caracteres: «…TOMA DE POSESIO»;
- en la carátula, el mismo nombre se salía del cuadro;
- la tabla de soportes llamaba «Soporte de procedimientos» al OPF y «Soporte de
  diagnóstico» al PDX. Ahora dicen «Orden o prescripción facultativa» y «Resultado de
  los procedimientos de apoyo diagnóstico», como en la pantalla.

**«Marcar radicada» cuando se manda por correo.** FAMISANAR no da número de radicado
por correo, y en la ventana el campo es obligatorio. Claude propuso poner el GI del
correo, que es lo que identifica el envío en el asunto. Si FAMISANAR contesta con un
número, va en la observación (P-257, lo decide Yesid).

**Visto de paso, sin tocar:**
- algunas hojas del PDF quedan casi en blanco: la carátula pasa a una segunda hoja con
  un solo renglón, y en algunos conceptos el renglón final de los correos cae solo en la
  hoja siguiente;
- La tarjeta del ionograma (CO0801) dice «Concepto 41/44» arriba y «Quedó… en su
  concepto 15 de 44» abajo. Ya estaba anotado el 25-11: el servidor y la lista ordenan
  distinto.
- En la tabla de soportes del PDF, el OPF (orden o prescripción facultativa) sale como
  «Soporte de procedimientos», y el recuadro de la pantalla lo llama bien.

#### PENDIENTE
- **FAMISANAR, por Yesid:**
  - el concepto 42 no se manda como quedó del segundo «Refinar»: con el PR fusionado,
    se vuelve a analizar ese concepto (el motor lo escribe con el 14-04-2027);
  - el PDF, el correo con el GI, «Marcar radicada» y «Carpeta del GI»;
  - el CO0801 (ionograma), que sigue siendo decisión suya.
- **Para que la corrida quede bien sin «Refinar»:** fusionar el PR de este cambio, y
  corregir en la base del PC la vigencia del anexo de FAMISANAR (14-04-2027). Esto
  último ya no cambia el escrito, porque las fechas las pone la malla.
- La subsidiado HUS0000576192 (66 renglones), sin analizar.
- DAN: el visto bueno del boceto, o lo que quiera cambiarle (P-255).
- Que decida P-256: «Corregir a mano» sin IA, y los frenos sobre lo que devuelve
  «Refinar».
- Batería del cambio: VERDE, 33.131 pruebas (26-11-2026).
- Sigue la tarea 54 (anexos 2 y 3 de la Res. 2765 para las CO de procedimientos y
  laboratorio), con aviso del costo antes.

#### LO QUE SIGUE
- Radicar FAMISANAR hoy.
- Con el visto bueno de DAN: pasarlo a `static/glosin.js` y ajustar su prueba.

#### CHANGELOG
- `app/services/escrito_del_dictamen.py` (nuevo): `escrito_del_dictamen`,
  `cambiar_el_escrito` y la nota «refinado con IA».
- `app/services/glosa_service.py`: `refinar_dictamen` le manda a la IA el escrito.
- `app/api/routers/glosas.py`: «Refinar» cambia el escrito con `cambiar_el_escrito`.
- `app/services/malla_contractual.py`: `contrato_por_numero`.
- `app/services/generador/tarifas.py`: `cuenta_de_tarifa` toma de la malla las fechas
  del contrato.
- `app/services/tarifa_lookup_service.py`: `_cuadra_por_unidades`; la regla de las 50
  veces no bota lo facturado que cuadra.
- `app/services/dictamen_pdf.py`: la entidad entera en cada hoja (tope de 200 en vez de
  90) y, en la carátula, como Paragraph para que baje de renglón.
- `app/services/glosa_service.py` (`_MARCO_LEGAL_SOPORTE`): los nombres del OPF y del
  PDX, los mismos de `anexos_soportes._COMO_SE_LLAMA`.
- Pruebas nuevas: `test_refinar_recibe_solo_el_escrito.py`,
  `test_la_vigencia_del_contrato_sale_de_la_malla.py`,
  `test_lo_facturado_que_cuadra_con_la_glosa.py`.
