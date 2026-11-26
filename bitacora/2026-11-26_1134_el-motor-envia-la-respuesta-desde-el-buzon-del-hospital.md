### El motor envía la respuesta desde el buzón del hospital (26-11) (Claude Code)

Yesid, 26-11-2026: «si yo le dijera al motor de glosas que se conecte a una cuenta de
gmail en este caso la del hus glosasydevoluciones@hus.gov.co y que desde hay prepare el
correo lo envie y saque ella misma la evidencia de que se envio se podria hacer». Y,
después de ver lo del buzón: «pero por ahora solo nos vamos a enfocar en que envie la
respuesta de la glosa». Queda como PN-85 en el registro. La guía para el PC está en
`docs/ENVIO_DEL_CORREO_DESDE_EL_BUZON.md`.

**Lo que quedó hecho (rama `claude/fix-import-audit-issues-xRJw7`; el envío entró con el
PR #1292 y la autorización de Google con el #1294, los dos fusionados el 26-11):**

- **En «Marcar radicada» de FAMISANAR**, si el motor tiene la clave del buzón, el paso
  2 trae dos botones:
  - **«Enviar una prueba al buzón»**: el mismo correo, con «[PRUEBA]» en el asunto, va
    solo a glosasydevoluciones@. La glosa no se toca y se descarga la constancia.
  - **«Enviar a FAMISANAR»**: aparece solo con la orden de Yesid
    (`GLOSAS_CORREO_MODO=real` en el `.env`). Pregunta antes de enviar.
- **Con el envío de verdad, el motor:**
  - envía el correo con el PDF;
  - guarda el correo tal cual salió (`.eml`) y una constancia en PDF con la fecha, los
    destinatarios, el identificador del mensaje, lo que contestó Gmail y la huella del
    PDF;
  - deja la glosa radicada con el GI y arma la carpeta del GI con esas tres cosas.
- **No sale a la entidad:** lo NO LISTO, un borrador del piloto sin liberar, ni lo que
  ya se envió o ya está radicado (a menos que se confirme el reenvío).
- **Todo o nada:** si Gmail no acepta una de las cuatro direcciones, no le llega a
  ninguna. Y la clave nunca viaja sin cifrar.
- **Si el correo ya salió y algo de lo que sigue falla** (la radicación o la carpeta),
  la pantalla lo dice y entrega la constancia igual.
- Copiar y pegar (PN-84) sigue igual para cuando el motor no tenga la clave.

**Lo que pasó en el PC hoy:**
- el buzón es de Google: lo confirmó Yesid con el DNS público y con el buzón abierto;
- la contraseña de aplicación no se pudo crear: la verificación en dos pasos del buzón
  está apagada. Al activarla, quien entre al buzón desde un equipo nuevo tendrá que poner
  el código del celular registrado. Lo deciden Yesid y sistemas;
- en el `.env` quedó guardado algo de 15 caracteres, que no es una contraseña de
  aplicación (tiene 16 letras). Se reemplaza cuando exista la buena.

**Cómo se probó sin Gmail:** un servidor de correo falso que habla como Gmail
(STARTTLS, clave, certificado propio). Se probó en el motor, con 41 pruebas, y en el
navegador, con 5. Lo que recibe el servidor falso es, byte por byte, el `.eml` que queda
en la carpeta. El molde del correo se comparó corriendo el JavaScript de la pantalla
contra el de Python.

**El PR #1289 se fusionó antes de que subiera el envío.** Entró lo de DAN, el PDF y el
correo para copiar. El envío va en un PR aparte, mezclado con lo último de motor-glosas.
La batería salió VERDE sobre esa mezcla: 33.208 pruebas.

**Yesid preguntó si es obligatoria la verificación en dos pasos:** varios gestores usan
el buzón y el número registrado es de sistemas. Se le dieron dos salidas (P-258):
- **A.** Activarla con Authenticator en celulares de Cartera y los códigos de respaldo.
  No cambia el motor.
- **B.** No activarla, y que el motor pida permiso a Google una sola vez. Sistemas lo
  habilita una vez y hay que cambiar cómo el motor entra al buzón.

**Yesid escogió B: «B. No activarla» (PN-86).** Quedó hecho:
- el motor envía con la API de Gmail y la autorización de Google, con el permiso de solo
  enviar (`gmail.send`). No puede leer el buzón;
- la autorización se da una sola vez con `tools/AUTORIZAR_CORREO_GLOSAS.cmd`, en el PC del
  motor y con la sesión normal. Se abre Chrome, se escoge glosasydevoluciones@ y se pulsa
  «Permitir». Queda en `C:\motor-glosas\gmail_glosas.json`, fuera del repositorio, y el
  motor la toma sin reiniciarse;
- si quien acepta no es glosasydevoluciones@, el bot no guarda nada y retira ese permiso;
- si se cambia la clave del buzón, Google retira el permiso: el motor lo dice y se vuelve
  a correr el bot;
- la guía, con los pasos de Google Cloud (el proyecto, la API de Gmail y el ID de cliente
  de escritorio), está en `docs/ENVIO_DEL_CORREO_DESDE_EL_BUZON.md`;
- se probó contra un Google falso: 57 pruebas del envío y 11 del bot.

**El caso real ya encontró un error (26-11, en el PC de cartera).** Al arrastrar el
`client_secret_….json` a la ventana del bot, PowerShell pegó la ruta entre comillas
sencillas. El bot solo quitaba las dobles y dijo «no es el archivo del ID de cliente»,
cuando sí lo era. Ahora quita las dos, y el «& » que a veces pone PowerShell delante. Si
no puede abrir el archivo, lo dice así y no lo confunde con un archivo malo. Tiene su
prueba. Mientras llega el arreglo, se le pasa la ruta con `--cliente "…"`.

**El piloto real (26-11, PC de cartera).**
- 13:01, la autorización: «[OK] Listo: el motor ya puede enviar desde
  glosasydevoluciones@hus.gov.co». Yesid creó el proyecto «Motor de Glosas HUS», habilitó la
  Gmail API y creó el cliente de escritorio, sin tarjeta: la página de la prueba gratis
  de Google Cloud no hacía falta.
- 13:06, «Enviar una prueba al buzón» con la HUS0000577566 (GI-33-5755-2026). Llegó al
  buzón y quedó en «Enviados», con «[PRUEBA]» en el asunto, las cuatro direcciones de
  FAMISANAR nombradas en el texto, la factura, el GI, los valores y `HUS0000577566.pdf`.

**Lo que mostró el piloto: las cifras del correo.** El correo sacaba «Valor glosado» y
«Valor aceptado» de la ficha de la glosa del libro. El PDF pegado los suma concepto por
concepto (MG-27). Si un concepto acepta plata, el correo diría $ 0 y su PDF otra cifra.
Ahora el correo que envía el motor, el que muestra la ventana para copiar y la carátula
del GI salen de la misma cuenta (`respuesta_del_concepto.valores_del_papel`). Tiene su
prueba con una factura de cuatro conceptos y $ 10.000 aceptados en uno.

**El primer envío de verdad (26-11, 13:59, PC de cartera).** Yesid puso
`GLOSAS_CORREO_MODO=real` en el `.env`, reinició el motor y envió la respuesta de la
HUS0000577566 a FAMISANAR con «Enviar a FAMISANAR» (GI-33-5755-2026). El ZIP que bajó el
motor lo comprueba:
- el `.eml` va de glosasydevoluciones@hus.gov.co a las cuatro direcciones de FAMISANAR,
  sin copias. Lleva el asunto con el GI, el texto de la plantilla y «Valor glosado:
  $ 523.009. Valor aceptado: $ 0.», igual que la carátula del PDF;
- el adjunto es `HUS0000577566.pdf` (88.755 bytes), y es el mismo archivo que quedó en
  SOPORTES;
- en la constancia, Gmail contestó «200 OK · Gmail lo recibió con el identificador …
  (SENT)», a las 13:59:45, hora de Colombia;
- `GI-33-5755-2026.pdf` tiene 37 hojas: la carátula (1 factura, $ 523.009 / $ 0 /
  $ 523.009) y 36 folios con el GI y la factura al pie.

**«Radicar respuestas por entidad», con las cifras de la carátula (26-11).** Yesid:
«arregle lo de radicar respuestas por entidad». El correo del paquete sumaba lo de la
ficha de cada glosa lista. Ahora cada glosa del paquete trae `papel`: lo glosado y lo
aceptado de la carátula de su PDF, con la misma cuenta del correo de la Bandeja. La
pantalla suma eso, y la tabla sigue mostrando lo de la ficha. Lo que cuesta, medido:
una consulta para todo el paquete, y 3 por cada glosa que tenga conceptos (unos 1,4 ms
cada una en la prueba). Las que no tienen conceptos no consultan nada más.

**El GI de las facturas del mismo día (PN-87).** Yesid: «cuando son de la misma entidad y
las respondo el mismo dia les coloco el mismo GI para no tener que estar sacando GI a lo
loco». El motor ya lo recibe así. La carpeta del GI junta las facturas, y el freno de los
dos envíos es por factura. Lo siguiente de las 15 facturas del 17-11 es la de FAMISANAR
subsidiado, HUS0000576192, que vence el 27-11: si se responde hoy, lleva el
GI-33-5755-2026.

**Las dos mejoras del GI (PN-87, 26-11).** Yesid: «haga las dos mejoras». Quedó hecho:
- **El GI del día sale escrito.** Si usted ya radicó hoy otra factura de la misma
  entidad, el motor propone ese GI:
  - en «Marcar radicada» por correo lo deja escrito;
  - sin correo, lo ofrece con el botón «Usar el GI-…»;
  - en la caja del correo de «Radicar respuestas por entidad» lo deja escrito.

  Mira solo lo que radicó el mismo usuario, porque cada gestor saca su GI. La entidad es
  la misma por el NIT.
- **Un solo correo con todas las facturas.** En «Radicar respuestas por entidad», la caja
  del correo de FAMISANAR trae «Enviar una prueba al buzón» y, con la orden de Yesid,
  «Enviar a FAMISANAR (N facturas)». Sale un correo con un PDF por factura, como el del
  06-11. Cada factura queda radicada con el GI, y la carpeta del GI se arma una vez con
  todas. Si una no puede salir, no sale nada y el motor dice cuál.
- **Arreglos que salieron al hacerlo:**
  - la carátula del GI no contaba las facturas radicadas con el GI como número. Con el
    mismo GI en dos envíos del mismo día, la segunda carátula podía decir «sin dato» en
    la primera factura;
  - el paquete seguía ofreciendo las facturas ya radicadas ante la entidad. Ya no las
    ofrece.
- Se probó con el servidor de correo falso: 27 pruebas nuevas, y las 142 del envío y la
  carpeta siguen bien.

**La HUS0000576192 (FAMISANAR, 26-11), revisada en la pantalla que pegó Yesid.** Son 66
renglones en 31 escritos. No se radica tal cual:
- **TA0801 Rx de tórax ($ 5.500).** El motor la marcó REVISAR. FAMISANAR calcula
  $ 104.300 con SOAT UVB 2026 −5 %, y la malla dice $ 109.700. Claude planteó aceptar la
  diferencia y Yesid lo corrigió: «el motor nunca va aceptar nada a menos que sea como
  dije las de pertinencia que esas las contestan las doctoras y avances aceptan» (MG-25,
  que ya lo decía). Se defiende entera. Lo que hay que corregir es el escrito: dice
  «conforme a la tarifa pactada» con $ 100 de más, y dice que la entidad no identifica la
  tarifa, cuando sí la identificó. Y el recuadro del motor todavía decía «El motor no
  recomienda defender el 100 %» (P-251, resuelta con esa frase).
- **TA0201 890602 ($ 435.000).** Los $ 522.000 que el escrito toma como valor unitario son
  6 × $ 87.000, y $ 87.000 es lo que reconoce FAMISANAR. Hay que mirar en la factura
  cuántos días se cobraron.
- **TA0801 bilirrubina.** Se facturó 903809S2 (total) y el contrato tiene 903809 (total y
  directa). El motor avisó del cambio de código.
- **CO0801 ionograma.** Escribió la IA sin la fila del plan: faltan los anexos 2 y 3 de la
  Res. 2765 (pendiente #54).
- **Seis renglones de cobertura** (jeringas, tramadol, furosemida, solución salina y
  enoxaparina) salieron con el texto genérico de la IA. El mismo producto, en otros
  renglones de la misma factura, salió con el texto fijo del motor. Con el texto que se
  ve en pantalla, el motor sí arma el texto fijo, así que la diferencia está en la parte
  del texto que la pantalla corta. Se le pidió a Yesid el «Texto de la glosa» del
  concepto 23 (tramadol, $ 900).

#### PENDIENTE
- Borrar del `.env` el renglón `GLOSAS_CORREO_CLAVE=` que se guardó el 26-11: no sirve, y
  es una clave escrita a la vista.
- HUS0000576192: el «Texto de la glosa» del concepto 23, para ver por qué seis renglones
  de cobertura no salieron con el texto fijo; y lo que Yesid vea en la factura del 890602
  (cuántos días) y de la bilirrubina.
- P-251 (resuelta el 26-11 con MG-25): quitar del motor los recuadros y textos que todavía
  proponen aceptar («El motor no recomienda defender el 100 %», «RECONOCE ESE VALOR» del
  cobro doble y «DECIDA SI ACEPTA LA DIFERENCIA CON EL SOAT EN UVB»). Sobre la oración
  del cobro doble, Yesid respondió: «si quítelo también, no se acepta nada». Va en el PR
  que sigue a este.
- El primer correo de varias facturas: el piloto con «Enviar una prueba al buzón» desde
  «Radicar respuestas por entidad», cuando el PR esté fusionado.

#### LO QUE SIGUE
- Con el PR fusionado: la prueba al buzón del correo de varias facturas de FAMISANAR.
- Las siguientes de las 15: FOMAG HUS0000580849 y SURA ARL HUS0000574652.

#### CHANGELOG
- `app/services/envio_de_la_respuesta.py` (nuevo): arma el correo, lo entrega a Gmail,
  hace la constancia y deja la glosa radicada con su carpeta del GI.
- `app/services/pdf_radicable.py` (nuevo): el PDF radicable, que antes vivía en el router
  de glosas como `_pdf_radicable`.
- `app/services/radicacion_eps.py`: `dejar_radicada`, que antes estaba dentro de la ruta
  `marcar-radicada`. La usan la ruta y el envío.
- `app/api/routers/glosas.py`: `POST /glosas/{id}/enviar-correo`.
- `app/core/config.py`: `GLOSAS_CORREO_USUARIO`, `GLOSAS_CORREO_CLAVE`, `GLOSAS_CORREO_MODO`,
  `GLOSAS_CORREO_SERVIDOR` y `GLOSAS_CORREO_PUERTO`.
- `app/services/bandeja_glosas.py` y `app/api/routers/bandeja_glosas.py`: la ficha dice
  si el motor envía, desde qué buzón y en qué modo (`motor`), nunca la clave.
- `static/v2/v2-bandeja.js` (`envioDelMotor`, `prenderElEnvioDelMotor`,
  `enviarDesdeElMotor`) y `static/v2/v2.css`.
- `app/data/correo_de_respuesta_de_glosas.json`: la descripción.
- Pruebas: `tests/correo_falso.py`, `tests/test_services/test_el_motor_envia_la_respuesta.py`,
  `tests/test_frontend/test_el_motor_envia_el_correo.py`, y la glosa de FAMISANAR
  respondida en `tests/test_frontend/navegador/motor_de_la_bandeja.py`
  (`BANDEJA_CON_CORREO`).
- Docs: `docs/ENVIO_DEL_CORREO_DESDE_EL_BUZON.md`; PN-85 y P-258 en el registro.
- PN-86: `envio_de_la_respuesta.py` (`AutorizacionDeGoogle`, `leer_la_autorizacion`,
  `entregar_por_google`, `entregar`), `tools/autorizar_correo_glosas.py`,
  `tools/AUTORIZAR_CORREO_GLOSAS.cmd`, `GLOSAS_CORREO_CREDENCIALES` en `config.py`,
  `gmail_glosas.json` y `client_secret_*.json` en `.gitignore`, el Google falso en
  `tests/correo_falso.py` y `tests/test_tools/test_autorizar_correo_glosas.py`.
- PN-87:
  - `app/services/gi_del_dia.py` (nuevo): `gi_del_dia` y `gi_del_dia_de_la_glosa`;
  - `app/api/routers/bandeja_glosas.py`: `GET /bandeja-glosas/{id}/gi-del-dia`;
  - `app/services/radicacion_entidades.py`: el lote trae `gi_del_dia`, deja fuera lo ya
    radicado y la plantilla del correo dice si el motor envía (`motor`);
  - `app/services/envio_de_la_respuesta.py`: `enviar_el_paquete`, `_enviar` para una o
    varias facturas, `armar_el_correo_del_paquete`, `las_facturas`, `lo_que_baja` (las
    cabeceras que comparten las dos rutas), `Correo.adjuntos` y la constancia con todos
    los adjuntos;
  - `app/services/carpeta_del_gi.py`: `agregar_a_la_carpeta(..., armar_pdf=False)`,
    `armar_la_carpeta`, y `filas_del_gi` cuenta también las radicadas con el GI como
    número;
  - `app/services/bandeja_glosas.py`: `correo_de_la_glosa(..., con_el_motor=False)`;
  - `app/api/routers/radicacion.py`: `POST /radicacion/entidades/enviar-correo`;
  - `static/v2/v2-radicacion.js` (`envioDelMotorHtml`, `enviarElCorreo`, `losAdjuntos`,
    el GI del día) y `static/v2/v2-bandeja.js` (`proponerElGiDeHoy`);
  - pruebas: `tests/test_services/test_un_correo_por_gi.py` (27) y el ajuste de
    `tests/test_api/test_el_correo_de_famisanar_y_su_paquete.py`;
  - docs: `docs/ENVIO_DEL_CORREO_DESDE_EL_BUZON.md`, la sección 4.13 de
    `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` y PN-87 en el registro.
