### SALUD MIA: por correo cuando la plataforma no deja (30-11)

**Qué pidió Yesid.** Mandó cuatro cosas:
- las fotos del portal SAGIS de SALUD MIA: la HUS577180 en «Respuesta Glosa 1»,
  notificada el 10-11, por $1.044.018, con el envío de respuesta del 2026/11/27 en
  rojo;
- el correo del 30-01-2026 con que se le mandó a SALUD MIA el GI-33-4385-2026;
- lo que dice el motor de la glosa #9451 de esa factura.

Sus palabras: «NECESITO EMPEZAR HACER ESTA DE SALUD MIA (…) ENVIAR CORREO PORQUE NO
DEJA RESPONDER POR LA ENTIDAD COLOCAR LA OPCION EN EL MOTOR DE GLOSAS DE ENVIO POR
CORREO».

**Lo que ya había.** El motor arma el correo listo y pide la evidencia del envío en
«Marcar radicada» (PN-84), y puede enviarlo desde el buzón del hospital (PN-85). Pero
solo para las entidades que se contestan por correo: FAMISANAR, SANITAS y las de la
ficha que dicen «por correo». La ficha de SALUD MIA dice «PLATAFORMA» (SAGIS).

**Qué se hizo:**
- **La plantilla de SALUD MIA** en `app/data/correo_de_respuesta_de_glosas.json` es el
  correo del 30-01, tal cual:
  - va a edwinmelgarejo@saludmia.org y glosasydevoluciones@saludmia.org;
  - el asunto es «NOTIFICACIÓN DE RESPUESTA GLOSA FUNDACION SALUD MIA EPS <GI>»;
  - el texto lleva «Se hace el envío por éste medio ya que no fue posible ingresar la
    factura a la plataforma de la EPS».
- **La plantilla queda como opción.** El campo `solo_si_la_plataforma_no_deja` dice
  dónde se contesta («su plataforma SAGIS»), y SALUD MIA no se vuelve una entidad «por
  correo».
- **En «Marcar radicada»** la ventana de SALUD MIA sale como siempre, con el número que
  da la plataforma.
  - Trae el botón «La plataforma no deja: enviarla por correo», que la cambia a la del
    correo: el GI, el correo listo (o el envío desde el buzón) y la evidencia.
  - Otro botón, «Sí se pudo en la plataforma», la devuelve.
  - La observación de la radicación dice «La plataforma no dejó responder. Enviado por
    correo a SALUD MIA…».
- **El PDF** va con la factura y «_RTA GLOSA» por nombre (`HUS0000577180_RTA
  GLOSA.pdf`), como el del 30-01.
- **«Radicar respuestas por entidad»** muestra el correo de SALUD MIA con el aviso de
  que es solo para cuando la plataforma no deja.
- **En el registro de decisiones** quedó como PN-93. Lo que propuso Claude va marcado:
  que sea una opción, el nombre del PDF y que la plantilla sea la de la glosa inicial.

**Pruebas:** `tests/test_frontend/test_salud_mia_por_correo_si_la_plataforma_no_deja.py`,
con 14 pruebas.
- En el motor: la plantilla, por el NIT y por el nombre, el modelo de la ventana, el
  nombre del PDF, que FAMISANAR y SANITAS siguen igual y la radicación por entidad.
- En el código de las dos pantallas.
- En el navegador, contra el motor de prueba, con una glosa inventada de SALUD MIA.
  Ahí se comprobó la ventana de siempre con el botón, el cambio al correo, la vuelta,
  el asunto con el GI, el PDF y la radicación.

**Lo que no cuadra en el dictamen de la HUS0000577180 (se le avisó a Yesid; no se
corrigió):**
- **FA0101 ($438.400):** dice «dos días completos de atención, lo que corresponde a
  los tres días facturados». Se contradice, y cita una «página 69» de autorización que
  hay que ver en el PDF.
- **SO0801 (cinco glucometrías de $4.700):** dice «por valor objetado del valor
  objetado consignado en el expediente», sin el valor. Tampoco dice dónde están los
  resultados que la entidad no encontró.
- **SO5801 ($353.463):** el motor no halló en los PDF la «descripción quirúrgica de las
  páginas 3 y 4» que cita la IA. Además, la entidad dice que se hizo salpingectomía y
  se facturó oclusión de trompas (662201), y el escrito no contesta eso.
- **FA0802 ($202.775):** atribuye a la Res. 2284 de 2023 y al Decreto 4747 de 2007
  cosas que hay que comprobar antes de radicar.
- **CL0701 ($25.880):** en las CL va la respuesta de la médica (MG-26). La entidad
  pregunta por dos dosis de enoxaparina con 5 minutos de diferencia, y el escrito no
  lo contesta.
- **El aviso «LA GLOSA SUPERA EL VALOR FACTURADO» es falso.** La factura es de
  $12.159.875. El motor comparó lo objetado en la estancia ($438.400) con el valor
  facturado de la patología ($202.775). Se dejó como tarea aparte.
- **El contrato:** el motor dice que los dos de SALUD MIA vencieron el 31-05-2026, y el
  servicio es de octubre. Falta saber si hay uno nuevo.
- **Lo que sí cuadra:** los 9 conceptos suman $1.044.018, el valor de la glosa en
  SAGIS.
- **El plazo:** vence el 2-12-2026. Son 15 días hábiles desde el 10-11 (Ley 1438 de
  2011, art. 57), con los festivos del 2 y el 16 de noviembre.

**Otra cosa que no cuadra.** La ficha de SALUD MIA en
`tools/suite_cartera_hus/config/entidades.json`, que está en el repositorio, trae el
usuario del portal en el bloque de radicación. La regla dice que no se suben usuarios
ni claves. No se tocó.

#### PENDIENTE

- El caso real: cuando se fusione y el PC se actualice, enviar la HUS0000577180 por
  «Marcar radicada» → «La plataforma no deja: enviarla por correo», ya con el dictamen
  corregido, y mirar que el correo y la carpeta del GI salgan bien.
- Que Yesid confirme lo que propuso Claude en PN-93.
- El aviso falso de «LA GLOSA SUPERA EL VALOR FACTURADO» en las glosas de varios
  conceptos (tarea aparte).

#### LO QUE SIGUE

- Corregir el dictamen de la HUS0000577180 y enviarlo antes del 2-12.

#### CHANGELOG

- `app/data/correo_de_respuesta_de_glosas.json`: la plantilla de SALUD MIA, con
  `solo_si_la_plataforma_no_deja` y `nombre_del_pdf` «{factura}_RTA GLOSA.pdf».
- `app/services/radicacion_entidades.py`:
  - `correo_de_respuesta` devuelve `opcional` y `plataforma`;
  - `_correo_del_canal` da el correo también a las entidades de plataforma que lo
    tienen como opción.
- `app/api/routers/bandeja_glosas.py`: `CorreoDeRespuestaOut` con `opcional` y
  `plataforma`.
- `static/v2/v2-bandeja.js`: en `marcarRadicada`, `siNoDeja`, los botones
  `data-por-correo` y `data-en-la-plataforma` y la observación.
- `static/v2/v2-radicacion.js`: `conCorreo` y el aviso de `correoHtml`.
- `tests/test_frontend/navegador/motor_de_la_bandeja.py`: `BANDEJA_CON_SALUD_MIA`.
- `tests/test_api/test_el_correo_de_famisanar_y_su_paquete.py`: el campo nuevo entre
  los permitidos y el renglón nuevo de la pantalla.
