### «Contrato vigente» de SALUD MIA, y la etiqueta de la vista previa (01-12)

**Qué pidió Yesid.** «Haz esta tarea aquí: “Contrato vigente” de SALUD MIA». La tarea
la dejó Claude como pendiente: en «Analizar glosa» de la HUS0000577180, «Lo que el motor
leyó en la glosa» decía «Contrato vigente: CONTRATOS CSA2025EVE3A005 + SSA2025EVE3A005 ·
Tarifa pactada: SOAT -15 %». Claude creía que esos contratos habían vencido el
31-05-2026.

**Lo que se encontró: para SALUD MIA la pantalla estaba bien.**
- Yesid mandó el 30-11-2026 la malla de contratación del 18-11-2026 («tener presente
  esta informacion»).
- Con ella, los dos contratos de SALUD MÍA van del 01-06-2025 al **31-05-2027**
  (prorrogados), con SOAT −15 % (`app/services/malla_contractual.py`, commit `9834b15c`).
- El «venció el 31-05-2026» salía de la malla vieja, la del 28-07. Con esa se hizo el
  dictamen del 17-11 («CONTRATO CON VIGENCIA TERMINADA»).
- Este chat repitió ese dato viejo en la bitácora del 30-11
  (`2026-11-30_1620_hus0000577180-…`, «Lo que no cuadra · El contrato») y en el chat.
  Queda corregido aquí.

**Lo que eso dañaba: una frase del escrito del FA0101.**
- Decía «DECRETO 2423 DE 1996, ARTÍCULO 47, PARÁGRAFO 2 (MANUAL TARIFARIO SOAT, QUE RIGE
  SUPLETORIAMENTE)». La frase la puso Claude con el dato viejo.
- Con el contrato vigente no es cierta: el SOAT rige porque el contrato lo pacta.
- Quedó «(MANUAL TARIFARIO SOAT)». Pasa por los frenos y queda LISTO.
- Yesid la puso en el motor el 01-12 a las 10:09, con la copia suelta del comando
  («Glosa 11530 · FA0101: LISTO»), antes de enviar el correo.
- Los otros cuatro escritos no dicen nada del contrato.

**Lo que sí estaba mal: la etiqueta de la vista previa.**
- La pantalla decía «Contrato vigente» siempre, fija en `paRenderPreview`.
- Con un contrato terminado, la vista previa recibe «CONTRATO CON VIGENCIA TERMINADA…» y
  «TARIFA NO DETERMINADA…», y la pantalla lo pintaba como «Contrato vigente: CONTRATO CON
  VIGENCIA TERMINADA: 440-DIGSA/DMBUG-2025 (venció 2026-07-30)» y «Tarifa pactada: TARIFA
  NO DETERMINADA…».
- Hoy les pasa al DISPENSARIO MEDICO, AURORA, MESSER, POLICIA NACIONAL ONCOLOGIA y
  SUMIMEDICAL. Es la misma contradicción que el 25-08 se le quitó a la IA.
- Ahora el servidor manda `vigencia_terminada` con el contrato, y la pantalla
  (`paEtiquetasDelContrato`) pone:
  - «Contrato vigente» y «Tarifa pactada», solo si hay un contrato que rige;
  - «Contrato» y «Tarifa», si la vigencia terminó;
  - «Contrato» y «Tarifa aplicada», si no hay contrato.

**Lo que no se cambió.** La vista previa sigue mirando el contrato con la fecha de hoy,
porque todavía no sabe la del servicio. El análisis sí usa la fecha del servicio cuando
la tiene.

**Pruebas.**
- 6 nuevas:
  - `tests/test_frontend/test_la_vista_previa_no_dice_vigente_lo_vencido.py`: la etiqueta,
    corrida con Node;
  - `tests/test_api/test_preview_dice_si_el_contrato_rige.py`: lo que manda el servidor.
- Con el código de antes fallaban las 6.
- La batería salió ROJO la primera vez por `tests/test_frontend/test_panel_lo_que_el_motor_leyo.py`:
  arma el pintor juntando las funciones que usa, y le faltaba la nueva. Se le agregó, con
  un caso más: el contrato terminado ya no se llama vigente en el pintor completo.
- Pasan también 255 vecinas: las de la vista previa, que el JavaScript de la página
  compile, los botones con su manejador, la malla y la vigencia.

#### PENDIENTE

- HUS0000577180: enviar el correo a SALUD MIA, si no ha salido.
- Grabar el papel de esa factura en el juego dorado con `--salida` (regla del 26-10).

#### LO QUE SIGUE

- Nada más de este frente.

#### CHANGELOG

- `app/api/routers/analizar.py`: la vista previa manda `contrato.vigencia_terminada`.
- `static/index.html`: `paEtiquetasDelContrato()` (nueva); `paRenderPreview` la usa.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: «Contrato y tarifa».
- Las dos pruebas de arriba, y `tests/test_frontend/test_panel_lo_que_el_motor_leyo.py` (la función nueva en su pintor, y el caso del contrato terminado).
