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

#### PENDIENTE
- Que Yesid corra «⚡ Analizar todos» en las dos y mande el resultado y los PDF.
  Yo reviso los escritos contra la glosa y la norma.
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
