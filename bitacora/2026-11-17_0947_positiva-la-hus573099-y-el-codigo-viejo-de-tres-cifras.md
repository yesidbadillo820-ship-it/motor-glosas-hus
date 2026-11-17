### POSITIVA: la HUS573099 y el código de glosa viejo, de tres cifras (17-11)

**El pedido.** Yesid mandó `HUS573099.pdf`, `SERVICIOS_FACTURADOS_DGH_21.xlsx`
y `OBJECIONES_3.xlsx`: «vamos hacer este de positiva porque cuando lo pase por
dgh no me saco los codigos de la glosa».
- El PDF es la tercera «Notificación de glosa» de POSITIVA, del 11-11-2026,
  radicado 202601112154796: la HUS573099, de $131.291.212, con 477 glosas por
  $66.792.617 (78 páginas).
- El export del DGH trae la HUS0000573099 completa: 694 renglones que suman
  los $131.291.212.
- `OBJECIONES_3.xlsx` es lo que le dio el botón «Objeciones DGH»: los 477
  renglones, pero 369 con el código de glosa (CRNCONOBJ) vacío.

**Por qué salían vacíos.** En esta notificación POSITIVA escribió 369 de las
477 glosas con el código viejo de tres cifras, el de la Res. 3047: «208 -
Tarifas - 08 Ayudas diagnósticas». En las dos facturas anteriores todas venían
con el de seis (TA0801), y el bot solo sabía leer ése.

**Cómo se pasa el viejo al de seis.** La primera cifra es el grupo (2 es
Tarifas, 3 es Soportes) y las otras dos son el concepto, que tiene el mismo
número en el Manual de hoy: 208 es TA08. El final lo pone el Manual Único que
ya usa el motor (`app/services/catalogo_glosas.py`):

| POSITIVA | Quedó | Renglones | Por qué |
|---|---|---|---|
| 202 Tarifas | TA0201 | 12 | el Manual tiene un solo TA02 |
| 208 Tarifas | TA0801 | 228 | el Manual tiene un solo TA08 |
| 229 Tarifas | TA2901 | 19 | el Manual tiene un solo TA29 |
| 308 Soportes | SO0803 | 106 | las 106 dicen «sin interpretación médica» |
| 308 Soportes | SO0801 | 1 | registro 33: «los procedimientos… no están adjuntos» |
| 302 Soportes | SO0201 | 3 | va el del código; están en REVISAR |

- Las otras 108 ya venían con el de seis: TA0601 (63), TA0701 (25), TA2901
  (18), FA0101 (1) y TA0101 (1).
- Para el 308 el Manual tiene tres códigos. «Sin interpretación» va con
  SO0803 porque así lo codifica la propia POSITIVA cuando escribe el de seis
  (en la HUS575880, 3 de 3), y es lo que dice el Manual de ese código.
- Si el número y el nombre del grupo no coinciden, o el Manual no tiene ese
  concepto, el renglón sale sin código y con aviso. No se inventa.

**Lo que se entregó** (en el chat, no en el repositorio):
- `OBJECIONES_POSITIVA_11112026.xlsx`, el que se sube:
  - 477 renglones por $66.792.617, igual al «Valor total glosado» del PDF;
  - un consecutivo; tipo 0 (administrativa), porque no trae glosas CL;
  - las fechas van del 17/11/2026, la del cargue (G-01). El del botón traía
    11/11/2026;
  - ningún código de glosa ni de servicio vacío. `verificar_objeciones_dgh`
    lo dio VERDE, con 0 errores.
- `CRUCE_POSITIVA_11112026.xlsx`, el respaldo, con 20 renglones en REVISAR.
- `OBJECIONES_3.xlsx` era igual, celda por celda, a lo que da el bot sin el
  arreglo: Yesid no le había llenado nada a mano, y no había nada que
  conservar.

**De dónde salió el servicio de cada renglón:**
- 365 llevan el código que nombra POSITIVA, o ese mismo escrito distinto
  (901221 por 901221H, el CUM con ceros de más), o el CUPS de un código propio
  del hospital (905410 es el CUPS del 19975H, la vancomicina);
- 112 traen un código que la factura no tiene en DGH, y se ubicaron por el
  nombre y el valor:

  | POSITIVA | Quedó con | Renglones | Confianza |
  |---|---|---|---|
  | M19275 GLUCOMETRIA | 19992 GLUCOMETRIA | 85 | ALTA |
  | 903822-02 Creatina en Suero | 903895 CREATININA EN SUERO | 21 | 11 ALTA, 10 BAJA (REVISAR) |
  | 960201 INSERCION DE VIA AEREA | 960200 INSERCION DE VIA AEREA… SOD | 2 | ALTA |
  | 871403 TOMOGRAFIA DE MEDIASTINO | 879301 TOMOGRAFIA COMPUTADA DE TORAX | 1 | ALTA, por el valor |
  | 00000VND-30 VASOPRESINA 20 UI | 20096205-1 VASOPRESINA AMPX20UI/1ML | 1 | BAJA, completado (REVISAR) |
  | 20147063 ENSURE CLINICAL | 150116 ENSURE CLINICAL LPC X 500 ML | 1 | BAJA (REVISAR) |
  | 20235946 PROWHEY PLUS | 160152 PROWHEY PLUS SOBRE X 32GR | 1 | BAJA (REVISAR) |

  Las 85 glucometrías y las 21 creatininas de POSITIVA son las 85 y las 21 que
  tiene el DGH.

**Los 20 de REVISAR:**
- 3, los registros 18, 19 y 20: el 302 en un procedimiento (¿SO0201 o SO0301?);
- 4, los registros 132, 159, 181 y 227: POSITIVA los nombra con el CUPS del
  examen corriente (calcio, cloro, potasio, sodio), pero el valor es el del
  examen arterial, que en DGH tiene código propio (19177G, 19224G, 19792G,
  19891G) y está una sola vez en la factura;
- 10 creatininas, los registros 323 a 332: la glosa es la diferencia de tarifa
  ($2.959) y el nombre viene distinto («Creatina»);
- 3 medicamentos y nutriciones: la vasopresina (registro 383), el ENSURE (385)
  y el PROWHEY (389).

**Comprobado aparte**, con otro lector del PDF (`pdftotext`): los 477
registros, uno por uno, tienen el mismo código, el mismo servicio, el mismo
valor y las mismas palabras, en el mismo orden. Contra el DGH, ningún servicio
lleva objetado más de lo facturado: ni en la suma, ni renglón por renglón, ni
por servicio y causal. Con el bot corregido, los OBJECIONES de la HUS575460 y
de la HUS575880 salen iguales a los entregados el 10-11.

**Dos arreglos más del bot, que salieron de este lote:**
- Cuando el código que nombra POSITIVA lo tienen dos servicios de la factura
  (el CUPS 903603 es del CALCIO AUTOMATIZADO y del CALCIO ARTERIAL), el bot
  mandaba todos esos renglones a REVISAR: aquí eran 92. Ahora manda solo los
  dudosos, que fueron 4.
- La VASOPRESINA «20 UI» no cruzó, porque la factura la tiene dos veces con
  códigos distintos, y al completar quedó en el CATÉTER INTRAVENOSO «20»: los
  unía el número. Ahora se completa por las palabras del nombre, después por
  el valor y después por la cantidad que dice la observación. Quedó en la
  vasopresina que trae cantidad 12.

#### PENDIENTE
- **P-213**, que Yesid confirme:
  - el SO0803 de las 106 glosas «sin interpretación»;
  - los registros 18, 19 y 20: SO0201 (el del código 302) o SO0301 (honorarios
    en procedimientos);
  - que, si la observación no dice cuál, vaya el 01.
- **P-180**: los códigos de la tabla de arriba, y el resultado de los tres
  cargues de POSITIVA. Todavía no se sabe cómo le fue a ninguno en DGH.
- El potasio arterial está en el export como `19792G ` (con un espacio al
  final) y el archivo lo lleva sin el espacio (fila 182). Si DGH contesta en
  ese renglón «la cuenta por cobrar no tiene asociado el servicio», es por eso.
- OT-12 sigue marcado «lo propuso Claude».

#### LO QUE SIGUE
- Si DGH devuelve errores, se ajusta el bot con ese archivo y se entrega otra
  vez el archivo COMPLETO (DGH-01).
- Si el cargue se hace otro día, se corre otra vez con esa fecha (`--fecha`).
- El grupo 8 del código viejo (devoluciones) no se pasa: el bot avisa y deja
  el renglón sin código. No ha llegado ninguno.

#### CHANGELOG
- **`tools/organizar_objeciones_positiva.py`**:
  - `codigo_del_viejo`: pasa el código de tres cifras al de seis, con el
    Manual del repositorio; avisa en el lote cuántos fueron con cada código y
    manda a REVISAR el que nombra dos conceptos. Sin el Manual no pone ninguno;
  - `_por_el_codigo`: el código que tienen varios servicios va a REVISAR solo
    cuando queda el que no escribió POSITIVA, o cuando el cruce dudó;
  - `_completar`: por las palabras del nombre (sin números sueltos ni
    presentación), el valor y la cantidad de la observación.
- **`tests/test_tools/test_organizar_objeciones_positiva.py`**: de 66 a 87
  pruebas. Con el bot de antes fallan 23. Lo nuevo se dañó a propósito de 19
  maneras y cada una rompe al menos una prueba.
- **`docs/DECISIONES_DEL_AUDITOR.md`**: OT-12 (lo nuevo, «lo propuso Claude»),
  P-180 (la tercera factura) y P-213 (nuevo).
- **`docs/OBJECIONES_DGH_WEB.md`**: el renglón de POSITIVA nombra el código
  viejo.
- **`docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`**: el tamaño del bot.
