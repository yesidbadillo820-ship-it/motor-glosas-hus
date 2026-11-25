### FAMISANAR ×2 del 17-11, y cómo se manda su correo (25-11) (Claude Code)

**Las dos de la lista del 17-11** (`bitacora/2026-11-24_0819_las-15-facturas-del-17-11-una-por-una.md`)
vencen el **27-11**:

| | Factura | Valor | Renglones |
|---|---|---|---|
| Contributivo | HUS0000577566 | $ 523.009 | 44 (CO0701 ×35, CO0601 ×5 y 3 códigos más) |
| Subsidiado | HUS0000576192 | $ 1.095.900 | 66 (CO0701 ×41, CO0601 ×20 y 3 códigos más) |

- Entre las dos son unos 40 grupos de glosas iguales (MG-24).
- Los de cobertura los escribe el motor con la fila del plan de beneficios (G-60).
  Los otros van a la IA, con el dato del motor (P-253).
- Cálculo sin medir en estas dos: unos 6 grupos a la IA, a unos 3 minutos cada uno
  (lo que tardó PROTEGER).

**Cómo se manda el correo: la foto de Yesid del 25-11** (el correo del 06-11,
GI-33-5678-2026, con cinco facturas). Corrige lo que decía P-160:
- sale de `glosashus09@sinacsc.com` y no de `radicadevoluciones@`;
- va a cuatro direcciones: `respuestaglosas@`, `auditoriactasintra@`,
  `respaldo.glosas@` y `notificacion.glosas@famisanar.com.co`;
- el asunto es «NOTIFICACION RESPUESTA GLOSA INICIAL FAMISANAR <GI>»;
- el texto lleva las facturas, el GI y «Valor glosado: $ … Valor aceptado: $ 0.»;
- se adjunta un PDF por factura con el número de la factura por nombre, sin .zip y
  sin el oficio.

Quedó en el registro, en P-160 (y una línea en PRI-26). Desde MG-27, el PDF es el del
motor.

**El correo de estas dos, listo salvo el GI** (se lo dejé a Yesid en el chat):
- el valor glosado es $ 1.618.909 (523.009 + 1.095.900), y el aceptado $ 0 (MG-25);
- se confirma con la carátula de cada PDF.

**La contributivo (HUS0000577566, glosa #9456), antes de volver a analizar.** Yesid
mandó la pantalla a las 4:00 p. m. del 25-11 y lanzó «⚡ Analizar todos (44)».
- Los 44 renglones de la pantalla suman $ 523.009, lo mismo que el libro:
  - CO0601: 5 renglones, $ 14.781;
  - CO0701: 35 renglones, $ 21.628;
  - CO0801: 1, $ 51.300;
  - TA0201: 1, $ 435.000;
  - TA0801: 2, $ 300.
- Son 15 productos o servicios distintos, así que deberían ser unas 15 hojas.
- **El escrito viejo de la glosa (17-11) estaba mal:**
  - todos los códigos decían «$ 435.000», que es el valor del TA0201;
  - el CO0601 hablaba de «cuidado intrahospitalario por medicina especializada»
    para una jeringa (FMQ0177);
  - el TA0801 hablaba de la atención diaria del especialista (890602S1) y no de
    los anticuerpos antinucleares ni de la ecografía;
  - el CO0701 y el CO0801 citaban la cláusula del contrato sobre el correo de las
    glosas, que no tiene que ver con la cobertura.
- El PDF toma las respuestas de los conceptos si son más nuevas que ese escrito
  (`manda_lo_de_los_conceptos`). Si alguien vuelve a analizar la glosa entera
  (la flecha o «Re-analizar con IA»), vuelve el escrito de todos los códigos
  juntos. Por eso, lo que haya que arreglar se arregla concepto por concepto.

**El lote de la contributivo (25-11, de 4:00 a 4:15 p. m.).** «Lote terminado: 44 de
44 con dictamen, 43 listos, 1 no listo». Salieron 15 escritos para los 44 renglones
(MG-24):
- **12 los escribió el motor, sin la IA:**
  - las tres jeringas (CO0601), con los arts. 14 y 53 y el parágrafo del 40;
  - siete medicamentos (CO0701), cada uno con su fila del Anexo 1: albendazol 45,
    calcio + vitamina D 196, furosemida 505, hidroclorotiazida 542, prednisona 899,
    omeprazol 1134 (A02BC) y espironolactona 1151 (C03DA). Las revisé contra
    `app/data/pbs_res2765_2025_anexo1.json` y están bien;
  - los dos TA0801: lo facturado es igual a lo pactado en el anexo firmado. Las
    diferencias de $ 200 y $ 100 son el redondeo de la UVB −5 %.
- **3 los escribió la IA:**
  - el bicarbonato: es genérico y no nombra la fila 974, «formas no
    efervescentes», que la ampolla cumple;
  - el ionograma (CO0801): es genérico, porque el motor no tiene el anexo de
    procedimientos;
  - el TA0201, $ 435.000: **NO LISTO**. Copió entre comillas la cláusula del
    contrato sobre «la facturación, pago, glosas y devoluciones», que nombra las
    Res. 3047 de 2008, 4331 de 2012 y 2275 de 2023, derogadas para un servicio del
    10-09-2026. Trae además un «TERCERO, EL DOCUMENTO SOLICITADO…» que no pidió nadie,
    y dice que FAMISANAR aplicó el código SOAT 39130. *Comprobado después (17:49):*
    el 39130 se lo dio el motor a la IA, en la homologación CUPS → SOAT; es el SOAT
    del mismo servicio. Lo falso era atribuírselo a la entidad.
- **Lo que se comprobó:**
  - la tarifa de $ 609.600 sale del anexo firmado, decisión del 28-10;
  - RE9901 es el código correcto, porque está dentro de términos (7 días hábiles);
  - el recuadro de la tarifa no llega al PDF (`quitar_cuadros_de_trabajo`).
- Lo que se le dijo a Yesid: «Refinar» el TA0201, y el bicarbonato si quiere.
  Después, el PDF desde la Bandeja.

#### PENDIENTE
- *25-11, 17:49:* lo del motor de abajo (tareas 52 y 53, «Marcar radicada», el nombre
  del PDF) quedó hecho en el PR unificado:
  `bitacora/2026-11-25_1749_el-motor-frena-solo-y-dice-como-se-manda-el-correo-de-famisa.md`.
- El «Refinar» del TA0201 y el PDF de la contributivo. Después, la subsidiado
  (HUS0000576192, 66 renglones).
- **Para el motor, en el próximo PR:**
  - no darle a la IA la cláusula de trámite del contrato (tarea 52);
  - que el motor afirme la fila «no efervescentes» (tarea 53);
  - más grande, y con aviso del costo antes: cargar los anexos de procedimientos
    y de laboratorio (tarea 54).
- Detalle menor: la tarjeta de cada escrito dice «Quedó… en su concepto N de 44»
  con el orden del servidor, y la lista de la izquierda usa otro. El ionograma es
  el 41 en la lista y el 15 en la tarjeta.
- **«Marcar radicada» deja la glosa como si no la hubiera contestado nadie.**
  - Lo que se vio: la #9449 (PROTEGER, radicada el 25-11) sale «crítica» en «Lo
    urgente de hoy».
  - La causa: el botón le pone `workflow_state = "RADICADA"`, que es lo que pone la
    importación a una glosa recibida. El robot de radicación pone
    `RADICADA_EN_EPS`, que el reloj de plazos sí da por cerrada
    (`motor_vencimientos.ESTADOS_CERRADOS`).
  - Va en el próximo PR, después de revisar las ratificadas, la reapertura y el
    botón de «Carpeta del GI».
- El GI de las dos (lo da el gestor; el motor no lo inventa).
- Decidir si el PDF del motor baja ya con el nombre `HUS0000…pdf`, como va en el
  correo. Hoy baja como `respuesta-consolidada-HUS0000….pdf`.
- **FOMAG** HUS0000580849 (1 renglón, $ 117.300) también vence el 27-11. Claude
  propuso hacerla apenas termine FAMISANAR.
- **SURA ARL** HUS0000574652 ($ 263.500) vence el 27-11. Yesid la dejó para después
  (PRI-27): si no va por el motor, hay que contestarla por fuera antes.

#### LO QUE SIGUE
- FAMISANAR: analizar, revisar, el PDF, el correo, «Marcar radicada» y «Carpeta del
  GI».
