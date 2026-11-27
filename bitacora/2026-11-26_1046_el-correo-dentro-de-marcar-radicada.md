### El correo dentro de «Marcar radicada» (26-11) (Claude Code)

Yesid, con la ventana de «Marcar radicada» de la HUS0000577566 (FAMISANAR): «no lo veo
que arma un correo que deje el correo listo para copiarlo y pegarlo luego que pida la
evidencia de que se envio el correo y con eso arma el GI con la evidencia del envio del
correo a la entidad». El correo estaba en otra pantalla («Radicar respuestas por
entidad»), y la ventana pedía un «N° de radicado» que FAMISANAR no da por correo.

**Lo que quedó hecho (rama `claude/fix-import-audit-issues-xRJw7`, PN-84):**

- **Si la entidad se contesta por correo, la ventana va en tres pasos.** Hoy es
  FAMISANAR; las entidades de correo están en `app/data/correo_de_respuesta_de_glosas.json`.
  1. El GI que dio el gestor.
  2. El correo listo para copiar: para, asunto y texto con el GI, la factura y los
     valores, cada uno con su botón «Copiar», y «Bajar el PDF» (`HUS….pdf`).
  3. La evidencia del envío (el pantallazo o el correo guardado), obligatoria.
- **Con eso:**
  - queda radicada, con el GI como número (por correo la entidad no da uno: P-257);
  - la observación dice «Enviado por correo a FAMISANAR el … Asunto: …», si el
    gestor no escribe otra;
  - se arma la carpeta del GI con la evidencia y el PDF que se mandó, sin pedirlo.
- **Las demás entidades siguen con la ventana de siempre.**
- **Un solo molde del correo** para esta ventana y para «Radicar respuestas por
  entidad» (`V2.correoConLosDatos`).
- **Dos errores que encontró la prueba en el navegador, ya corregidos:**
  - el GI escrito en minúscula llegaba así a la radicación y a la carpeta;
  - el PDF de una glosa sin conceptos se guardaba como
    `respuesta_glosa_HUS…_84.pdf`. Ahora va como `HUS….pdf`, el nombre que pide
    FAMISANAR (P-160).

**La pregunta de Yesid: que el motor envíe el correo solo.** Yesid: «si yo le dijera al
motor de glosas que se conecte a una cuenta de gmail en este caso la del hus
glosasydevoluciones@hus.gov.co y que desde hay prepare el correo lo envie y saque ella
misma la evidencia de que se envio se podria hacer». Se puede, si ese buzón es de Google:
- el motor se conecta con la API de Gmail, con una autorización que se hace una vez en el
  PC de cartera;
- envía el correo y guarda como evidencia el correo enviado tal cual (.eml) y una
  constancia en PDF.

Falta que sistemas del HUS lo autorice y que Yesid decida si el gestor da un clic antes de
enviar. Queda en P-258, con el piloto primero.

#### PENDIENTE
- P-258: la respuesta de sistemas del HUS y la decisión de Yesid. Con eso se arma el
  envío desde el motor, con su piloto.
- P-257: que Yesid confirme el GI como número de la radicación por correo. Mientras
  tanto, la ventana lo hace así.

#### LO QUE SIGUE
- Que Yesid lo pruebe con la HUS0000577566 cuando se fusione el PR.

#### CHANGELOG
- `app/services/bandeja_glosas.py`: `correo_de_la_glosa`; la ficha trae `correo_de_respuesta`.
- `app/api/routers/bandeja_glosas.py`: `CorreoDeRespuestaOut` en `FichaOut`.
- `static/v2/v2-base.js`: `V2.correoConLosDatos`. `static/v2/v2-radicacion.js` lo usa.
- `static/v2/v2-bandeja.js`: `pasosDelCorreo`, `lasPartesDelCorreo`,
  `prenderElCorreoParaRadicar`, `conElPdfDeLaRespuesta`, `adjuntoDelCorreo` y
  `bajarElPdf`. Además, el GI en mayúsculas en `datosDelGI`. `static/v2/v2.css`: la
  casilla.
- Pruebas: `tests/test_frontend/test_marcar_radicada_por_correo.py` (nueva); ajustes en
  `test_la_bandeja_pregunta_antes_del_pdf_no_listo.py` y
  `test_el_correo_de_famisanar_y_su_paquete.py`.
