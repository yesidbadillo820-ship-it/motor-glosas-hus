### SaludMía (SAGIS): el JSON de la nota crédito que el portal no toma (10-11)

**Qué pasó.** Yesid subió el paquete de la factura HUS570980 (nota crédito
NCDGH337598, glosa aceptada total, $21.754) y dos fotos del portal SAGIS de
SaludMía, «Respuesta Glosa 1 › 2. Cargue de Archivo .JSON sin etiqueta CUV -
(RIPS Completo)»: «tengo estos problemas con la pagina la cual estoy subiendo
los json y no los agarra». Sale con dos errores:
1. «Error en el contenido del JSON Número de Documento Id es obligatorio.»
2. «Error en el contenido del JSON Usuario Consecutivo: 1, CC…, procedimientos
   consecutivo: 2, no corresponde con la secuencia registrada en el sistema.»

**Lo que se encontró.** En `RIPS/` hay tres JSON.
- **`EnvioDoker_…json`** es el sobre que se le mandó al Ministerio: el RIPS va
  adentro, junto con el XML y el CUV.
  - Arriba no trae `numDocumentoIdObligado`, el NIT del hospital.
  - Muy probable que el error 1 sea haber subido ese archivo o el de
    resultados (`ResultadosDoker_…json`). No se vio cuál subió Yesid.
- **`Rips_NCDGH337598.json`** es el RIPS de la nota. Es igual al que va dentro
  del sobre, y el Ministerio lo validó (CUV, `ResultState: true`).
  - Trae las dos consultas con consecutivo 1 y 2.
  - El único procedimiento (906913) viene con **consecutivo 2**: la lista de
    procedimientos no arranca en 1. Comprobado en el archivo.
  - Eso es lo que reclama el error 2. Que SAGIS pida que cada lista arranque
    en 1 se deduce del mensaje; falta confirmarlo con el portal.
- El Ministerio no lo rechazó: sus avisos son solo notificaciones (RVC017,
  RVC019, RVC051, RVC059).
- No se pudo ver el RIPS de la factura original, que no venía en el zip.

**Lo que se hizo.** Una copia corregida del RIPS de la nota, para que Yesid
la pruebe en SAGIS.
- Cada lista de servicios queda numerada desde 1: el procedimiento 906913 pasa
  de 2 a 1.
- Lo demás está comprobado igual, con el mismo formato compacto.
- La copia no se versiona (trae datos del paciente). Se le entregó por el chat.

**Lo que decide Yesid** (mandamiento 9). La copia ya no es idéntica al RIPS que
el Ministerio validó con el CUV: cambia un consecutivo. Dos caminos:
- **(a) Rápido:** subir la copia a SAGIS, que pide el JSON sin CUV.
- **(b) Del todo limpio:** regenerar el RIPS de la nota en DGH con el
  procedimiento en 1 y volver a validarlo en el Ministerio, para que el CUV
  corresponda.

**La prueba (10-11, más tarde): no sirvió.** Yesid subió la copia: «cargue el
que me envio y sale asi». Sale el mismo error, ahora con «procedimientos
consecutivo: 1, no corresponde con la secuencia registrada en el sistema».
- La suposición de Claude era que cada lista debía arrancar en 1. Era falsa.
- SAGIS compara con lo que tiene registrado de la factura: la numeración del
  RIPS con que se radicó la factura HUS570980.
- El rótulo del portal dice «(RIPS Completo)». Lo más probable es que pida el
  RIPS de toda la factura, con su numeración original, y no solo el de la
  nota. Sin comprobar.
- **Lo que hace falta:** el RIPS original de la factura HUS570980, que no venía
  en el zip. Está entre los soportes de la factura en el servidor de
  radicación (Y:); en la bandeja sale en «Los demás soportes de la factura»,
  con su botón para descargarlo.

**Con el RIPS de la factura (10-11, más tarde).** Yesid mandó
`Rips_HUS570980.json` y el resultado del Ministerio de la factura («esos?»).
Comprobado:
- **El RIPS de la nota conserva la numeración de la factura.** El 906913 es el
  procedimiento 2 en las dos; las consultas, 1 y 2 en las dos. La «corrección»
  a 1 que propuso Claude dejaba el archivo peor: sobra.
- **El de la factura es el RIPS completo.**
  - Trae todos los servicios: 2 consultas, 5 procedimientos, la urgencia y 4
    de otros servicios, cada lista seguida desde 1.
  - Sus valores suman $638.214, lo mismo que SAGIS muestra como «Valor Bruto
    Factura».
  - No trae la etiqueta del CUV: arriba solo tiene NIT, factura, nota (vacía)
    y usuarios.
- **Muy probable** (falta que SAGIS lo tome): lo que pide «JSON sin etiqueta
  CUV - (RIPS Completo)» es ese archivo. Con solo los servicios de la nota, la
  secuencia no casa con la registrada (1 a 5).
- El `ResultadosDoker_HUS570980_…json` es la respuesta del Ministerio, no el
  RIPS. No se sube: daría otra vez el error 1.

**El RIPS de la factura, subido (10-11, 4:44 p. m.).** Yesid: «subi esa y me
salio asi»: «Error en el contenido del JSON Tipo de Nota es obligatoria».
- Ya no reclama la secuencia: SAGIS acepta la estructura completa.
- Pide `tipoNota`, que en el RIPS de la factura va vacío, igual que `numNota`.
- Se le mandó una copia (`Rips_HUS570980_NC.json`) con `tipoNota: "NC"` y
  `numNota: "NCDGH337598"`. Todo lo demás es idéntico al RIPS de la factura,
  también los valores ($638.214).
- **Ojo con la plata** (mandamiento 9). No se sabe si SAGIS lee los valores de
  ese JSON como el valor de la nota.
  - Antes de «Enviar», Yesid revisa en «Cuentas Médica» que lo aceptado salga
    en $21.754, el valor de la nota.
  - Si sale $638.214, no se envía.

**Con el tipo de nota (10-11, más tarde).** Yesid subió
`Rips_HUS570980_NC.json` y salió otra vez el error de secuencia, ahora con
«procedimientos consecutivo: 1». Ya no reclama el tipo de nota.
- En los tres intentos las consultas (1 y 2) pasan, y el primer procedimiento
  choca, venga con 1 o con 2.
- La numeración de procedimientos que SAGIS tiene registrada no es la del RIPS
  que validó el Ministerio. No se sabe cuál es.
- Claude dejó de suponer. Le pidió a Yesid el RIPS que SAGIS tiene registrado
  (menú «Rips Radicados») o una foto de «Cuentas Médica» con los servicios y
  sus números.

**La numeración de SAGIS (10-11, más tarde).** Yesid pegó la pestaña «Cuentas
Médica». SAGIS lleva los 11 servicios en una sola lista, no por grupo como el
RIPS de DGH:
- 1 a 4: otros servicios (catéteres y sala de observación);
- 5 y 6: las consultas 890701 y 890466 (glosadas);
- 7 a 11: los procedimientos. El 906913 (proteína C reactiva, glosada) es el 8.
- Lo aceptado ya figura: $7.671 + $7.295 + $6.788 = $21.754, que es la nota.
- Al pie salió «Error no manejado: java.lang.NullPointerException». Es de
  SAGIS; no se sabe con qué acción.
- Cabo suelto: en los tres intentos las consultas (1 y 2) pasaron y solo chocó
  el procedimiento.
- Se le mandaron dos pruebas del RIPS de la nota (solo los 3 servicios, valores
  de la nota, tipo NC):
  - **A:** consultas 5 y 6, procedimiento 8 (la lista de SAGIS);
  - **B:** consultas 1 y 2, procedimiento 4 (seguido después de las consultas).

**Las pruebas A y B (10-11, 4:48 p. m.).**
- **La A pasó la revisión de la numeración.** Lo que vale es la lista de
  «Cuentas Médica» (consultas 5 y 6, procedimiento 8).
  - Salió otro error: «La sumatoria de los valores aceptados no corresponde con
    la sumatoria de los valores en el archivo cargado, verifique que los
    consecutivos en pantalla coincidan con los consecutivos en el json cargado».
  - El archivo suma $21.754, lo mismo que «Aceptado IPS» en pantalla.
  - En esa foto el encabezado ya no traía «Valor Bruto Factura», y antes había
    salido el NullPointerException de SAGIS.
  - **Muy probable, sin comprobar:** la pantalla había perdido los datos de la
    factura.
- **La B choca** en «consultas consecutivo: 2». Confirma que la numeración por
  grupo no sirve.
- Se le pidió a Yesid:
  1. volver a entrar a la factura, hasta que salga el encabezado completo;
  2. revisar «Aceptado IPS» en las líneas 5, 6 y 8 y darle «Actualizar»;
  3. subir otra vez la A.

**La A con la pantalla completa (10-11, 4:55 p. m.).** Mismo error de la suma,
con el encabezado completo, «Aceptado IPS» en 7.671, 7.295 y 6.788 y los
dos PDF cargados. La pantalla no era el problema: es el archivo.
- Valor total menos lo aceptado, en cada línea glosada:
  - consulta: 97.671 − 7.671 = 90.000;
  - interconsulta: 94.695 − 7.295 = 87.400;
  - proteína C reactiva: 83.788 − 6.788 = 77.000.

  Son las tarifas SOAT UVB pleno que reconoce la respuesta.
- **Muy probable, sin comprobar:** SAGIS quiere en el JSON el valor que queda
  de cada servicio. Calcula lo aceptado como registrado − archivo y lo compara
  con «Aceptado IPS».
- Se le mandaron dos pruebas:
  - **C:** la nota (3 servicios, 5, 6 y 8) con el valor que queda;
  - **D:** la factura completa, numerada 1 a 11 como SAGIS (otros servicios,
    consultas, procedimientos), tipo NC, con los mismos tres valores. Total
    $616.460: $638.214 − $21.754.

**C y D (10-11, más tarde).** Yesid: «nada pasa». Mandó la misma foto del error
de la suma; se entiende que C y D dieron el mismo error, falta que lo confirme.
- Ya se probaron tres valores: lo aceptado (A), lo que queda (C) y la factura
  completa con lo que queda (D). Con ninguno cuadra la suma.
- Claude dejó de adivinar. Quedó una última prueba con evidencia: el botón
  «Actualizar» dice «Haga [clic] para actualizar el proceso». Puede que lo
  aceptado en pantalla no esté guardado hasta oprimirlo, y que SAGIS compare
  contra cero.
- Si no pasa, preguntarle a SaludMía (mesa de ayuda de SAGIS), con el mensaje
  exacto:
  - qué valor lleva cada servicio (aceptado, el que queda o el completo);
  - si va solo con lo glosado o con la factura completa;
  - si tienen instructivo de ese cargue.

**Con «Actualizar» (10-11, 4:59 p. m.).** Yesid: «nada en ambas sale asi». La A
y la C dan el mismo error de la suma después de «Actualizar». Al oprimirlo se
borraron los dos PDF de soportes: hay que volver a cargarlos.
- Siete intentos. Lo único que pasa es la numeración de «Cuentas Médica» (5, 6
  y 8).
- Claude paró las pruebas a ciegas. Se le pidió a Yesid preguntarle a SaludMía:
  - qué valor lleva cada servicio;
  - si va solo con lo glosado o con la factura completa;
  - si los consecutivos son los de «Cuentas Médica»;
  - si, mientras tanto, puede radicar con los soportes y la nota.
- **La fecha máxima para responder es el 12-11-2026.**

**Las respuestas de Yesid (10-11, más tarde).**
- Qué valor lleva cada servicio: «el aceptado».
- Qué servicios: «servicios glosados».
- Si los consecutivos son los de «Cuentas Médica»: «si».
- Si se puede radicar solo con soportes y nota: «no la deja pasar».

Quedó como OT-13 en `docs/DECISIONES_DEL_AUDITOR.md`. Lo que dice es
exactamente la prueba A, y la A no cuadra la suma: eso es P-182. Se le sugirió
mandarle a SaludMía la prueba A con la foto del error. También, si alguna
respuesta de SaludMía ya pasó en SAGIS, mandar ese JSON, que serviría de
plantilla.

**Los tipos de soporte (10-11, más tarde).** Yesid les puso tipo a los
soportes («NOTA DEBITO PDF» al HUS570980.pdf y «NC TOTAL» a la nota) y volvió a
cargar la A: el mismo error de la suma. Tampoco era eso. Dos cosas que no
cuadran, para que él las revise:
- el HUS570980.pdf es el trámite de objeción, no una nota débito;
- la nota es de $21.754 sobre $638.214: es parcial, no «NC TOTAL».

**La carta para SaludMía (10-11, noche).** Ocho intentos y la suma sigue sin
cuadrar. Claude armó la carta para la mesa de ayuda de SAGIS, en Word con el
membrete de SINAC (habilidad oficios-sinac).
- Lleva la tabla de las líneas 5, 6 y 8 con lo aceptado ($21.754) y el mensaje
  exacto del portal.
- Pide tres cosas: qué suma el validador; un JSON de ejemplo que haya pasado;
  y cómo no perder el término del 12-11.
- Anexo: la prueba A. La carta no se guarda en el repositorio porque el anexo
  lleva datos del paciente; quedó en la carpeta de trabajo del chat.
- Faltan, entre corchetes: quién firma, su cargo y la ciudad de SaludMía.

#### PENDIENTE
- **Antes del 12-11-2026:** mandar la carta y conseguir la respuesta de
  SaludMía (o su instructivo, o un JSON que haya pasado).
- Con esa respuesta:
  - armar el JSON correcto de la HUS570980;
  - anotar la regla en `docs/DECISIONES_DEL_AUDITOR.md` (OT-13), con la frase
    de Yesid;
  - si se repite con más facturas, el bot que arma el RIPS de la nota para
    SAGIS.
- Antes de «Enviar»:
  - volver a cargar los dos PDF de soportes, que «Actualizar» borra;
  - revisar los tipos de soporte;
  - comprobar que lo aceptado siga en $21.754.

#### LO QUE SIGUE
- Lo que conteste SaludMía.
