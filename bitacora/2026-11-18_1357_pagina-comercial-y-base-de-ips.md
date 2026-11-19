### Página de venta, correo y base de IPS para ofrecer el servicio de SIIFA por cuenta propia (18-11)

**Lo que pidió el auditor:** «una pagina de presentacion bien dinamica y
estrategicamente comercial con el fin de mostrarle a las otras ips de los
beneficios de trabajar con nosotros», aclarando que «nosotros» es él, en lo
personal. Pidió también un correo y una base de los correos de IPS y EPS para
enviarlo.

**Lo que se entregó** (nada de esto va al repositorio):
- **La página**, publicada como Artifact privado en
  https://claude.ai/artifact/L6xaCswbutoRiS3RzF1rZs. El archivo fuente es
  `glosas-a-tiempo.html`, en la carpeta de trabajo del chat. Trae:
  - el reloj de la glosa (15 días hábiles);
  - las cinco etapas del trámite, con sus plazos a escala;
  - una calculadora del valor en riesgo, con datos de ejemplo;
  - cómo se trabaja, en seis pasos;
  - el caso real del 17-11, sin nombrar a las clínicas;
  - lo que recibe la IPS, las preguntas frecuentes y el contacto.

  Todas las cifras salen de las verificaciones en SIIFA: 4.409 respuestas en
  octubre y noviembre (2.721 + 661 + 1.016 + 11), 1.016 en una mañana y 460
  constancias. Las normas salen de `docs/CONTEXTO_SIIFA.md`. Faltan el
  apellido, el WhatsApp y el correo; están en un solo bloque del archivo.
- **El correo**, con tres opciones de asunto y un segundo correo de
  seguimiento. Se dio en el chat.
- **La base**, `BASE_IPS_SANTANDER_REPS.xlsx`, con 652 IPS de Santander. Sale
  del REPS del Ministerio de Salud, publicado en datos.gov.co (conjunto
  c36g-9fc2), con corte al 12-03-2026 y bajado el 18-11. Lleva una fila por
  IPS y deja por fuera a los profesionales independientes.
  - Prioridad A son las 81 ESE públicas; B, las 74 privadas con 3 o más sedes;
    C, las demás. La prioridad la propuso Claude.
  - Las 4 IPS clientes (HUS, Socorro, Girón y Guane) quedan al final,
    resaltadas, para no escribirles en frío.
  - Correos: 253 de dominio propio, 387 gratuitos (pueden ser de una persona)
    y 12 que no parecen válidos.
  - La hoja LEEME explica qué es la base y cómo usarla según la Ley 1581 de
    2012: escribir en tandas pequeñas, decir quién escribe y ofrecer cómo dejar
    de recibir correos.

**Lo que no se hizo, y por qué:**
- **No van correos de EPS.** No hay una fuente pública de sus áreas
  comerciales: lo que publican es el correo de notificaciones judiciales, que
  no es para vender. Además, a las EPS es a las que se les contestan las
  glosas de las IPS clientes, y ofrecerles el servicio crearía un conflicto de
  intereses.
- **El REPS no trae el correo del «área comercial»** de las IPS. Trae el que
  cada una registró para su habilitación.

**Se le avisó al auditor:**
- Las cifras de la página salen del trabajo para el HUS y las 3 clínicas.
  Tiene que confirmar que puede usarlas, y que su contrato le permite ofrecer
  el servicio por su cuenta.
- El «diagnóstico sin costo» y el cobro «por ítem o mensual» los propuso
  Claude; él decide si se quedan.
- La página es privada hasta que él la comparta desde el menú Compartir.

**El auditor no quedó contento con la página (18-11):** «esa pagina se ve muy
fea dame mejor un promt para pedirselo a» Google Stitch. Se le dio en el chat
un prompt para Stitch, en modo web, con:
- el estilo: azul marino, verde de «verificado» y ámbar de «por vencer»;
- las 12 secciones con sus textos y las mismas cifras verificadas;
- la regla de no inventar testimonios, logos, premios ni cifras;
- prompts cortos para irla ajustando.

Si exporta el código de Stitch, se le pueden poner aquí sus datos y revisar
los textos.

**La página con el diseño de Stitch (18-11).** El auditor exportó el diseño
de Google Stitch (`stitch_landing_page_auditor_a_siifa.zip`) y pidió además
«imagenes asi bien de marketing» y más color. Se publicó en el mismo enlace,
como versión 2.

Stitch había inventado cosas, y se quitaron:
- un teléfono `+57 300 000 0000` y un correo `yesid.auditoria@siifa.co`, que
  parece del Ministerio;
- «comprobante ministerial» y «radicación»: la constancia en PDF es la que
  arma el verificador con la consulta a la API, no un documento del
  Ministerio;
- «SIIFA bloquea la factura» y «sin derecho a reclamo posterior», que ninguna
  norma dice;
- «Cero glosas en firme», «Validación sintáctica 100 %», «paquetes de
  contingencia», «SIIFA Activo», «En línea · API MinSalud» y un «© 2024».

El Tailwind quedó fijo en la versión 3.4.17. No hay fotos: el visor bloquea
las imágenes de internet y no hay licencia para fotos de stock. Se usaron
ilustraciones propias (el tablero, la constancia en PDF, un chat de WhatsApp,
íconos de Excel, PDF y Word) y color. También tiene movimiento:
- el reloj de 15 días;
- las cifras que cuentan;
- la cinta de causales;
- el caso real que se ilumina en orden;
- el botón flotante de WhatsApp.

**La persona y el dominio.** El auditor pidió que la persona de la página sea
«Daniela Alejandra Vega Parra - Ing. software y programacion», y que el correo
sea corporativo, en el dominio del motor (`iaglosassinac.help`).
- La página quedó en plural, con Daniela como contacto. No se le puso
  experiencia que no se conoce.
- El nombre «Glosas a tiempo» lo propuso Claude.
- El correo queda como `[correo]@iaglosassinac.help` hasta que se cree el
  buzón.
- El correo para las IPS se rehízo con Daniela como remitente.

**El archivo HTML (18-11).** El auditor pidió «el glosas a tiempo en html».
Se le entregó `glosas-a-tiempo.html`, completo en un solo archivo. Trae lo
mismo que la página publicada, más la descripción y el ícono para cuando se
comparta el enlace. Se abrió en un navegador de prueba: carga sin errores y no
se desborda a lo ancho. Para verse bien necesita internet, porque los estilos
y las letras vienen de afuera.

También preguntó por proveedores de correo gratis. Se le recomendó el plan
gratis de Zoho Mail. Cloudflare Email Routing solo recibe y reenvía, y no se
puede usar al tiempo con Zoho.

**El correo corporativo: Cloudflare + Brevo (18-11).** El auditor escogió
recibir con Cloudflare Email Routing, que reenvía a un Gmail, y enviar desde
ese Gmail («Enviar como») por el servidor de Brevo. Se le dieron los pasos.

Lo que hay que cuidar:
- los registros de DKIM de Brevo en Cloudflare van con la nube gris (solo
  DNS);
- un solo registro SPF, el que pone Cloudflare;
- un solo DMARC, el que pide Brevo.

Se le avisó que Brevo tiene una política estricta contra el spam y puede
suspender la cuenta si se escribe en frío. Si pasa, el respaldo es el plan
gratis de Zoho.

**El correo y el WhatsApp quedaron puestos (18-11).**
- **Recibir:** Cloudflare Email Routing recibe en `mercadeo@iaglosassinac.help`
  y lo reenvía al Gmail del auditor. La prueba llegó.
- **Brevo:** el dominio quedó autentificado. La autorización automática con
  Cloudflare creó los registros, aunque Brevo devolvió una página de error
  (una dirección interna suya). Se revisó la lista de registros: el DKIM con
  nube gris, un solo SPF, un solo DMARC y el túnel del motor intacto. Se creó
  la clave SMTP «Gmail mercadeo».
- **Gmail «Enviar como»:** se llenó con el servidor y el usuario de Brevo.
  Falta confirmar el código y probar que llegue con SPF, DKIM y DMARC en PASS.
- La página (versión 4) y `glosas-a-tiempo.html` ya llevan
  `mercadeo@iaglosassinac.help` y el WhatsApp del servicio. Los botones abren
  el chat de WhatsApp con un mensaje listo. Se comprobó en un navegador de
  prueba.

**El logo y el correo visual (19-11).** El auditor mandó un correo de
DaviPlata y pidió «configurar mi correo asi como en la foto para que sea algo
mas interactivo mas visual y llamativo», y «de paso crear un logo para glosas
a tiempo». Se le entregó `glosas-a-tiempo-marca-y-correo.zip`, con un LEEME de
pasos. Nada de esto va al repositorio.
- **El logo**, propuesto por Claude: un cronómetro blanco con el chulo de
  «verificado», sobre un cuadro redondeado en degradado de verde a azul. El
  punto ámbar de las 12 es lo que está por vencer. El nombre va en azul
  marino y verde. Sale en horizontal, en vertical, para fondo oscuro, solo el
  ícono, en vector (SVG), como foto de perfil y para la firma.
- **El correo visual**, en un HTML que se pega en Gmail y se guarda como
  plantilla. Trae:
  - una portada en degradado;
  - la gráfica de los cinco plazos del trámite, con los dos turnos de la IPS
    resaltados (Ley 1438 de 2011, art. 57, y Res. 1962 de 2025);
  - tres tarjetas con lo que se hace y las mismas cifras de la página;
  - tres botones para contestar con un toque cuántas glosas reciben al mes, y
    el botón del diagnóstico. Todos abren WhatsApp con el mensaje ya escrito.

  No lleva imágenes: para eso tendrían que estar en internet, y todavía no
  hay dónde. El reloj del encabezado está dibujado con el mismo correo. Se
  revisó en un navegador, en computador y en celular, y también sin los
  estilos que Gmail quita al pegar. **Dentro de Gmail no se ha probado.**
- **La firma de Gmail** con el logo, para las respuestas. También van los
  pasos para que salga el logo redondo junto al nombre, como el de DaviPlata:
  crear una cuenta de Google con mercadeo@ y ponerle el logo de foto.

Se le avisó que un correo con mucho diseño puede caer en «Promociones», como
el de DaviPlata, y que en ese caso conviene el de texto para el primer
contacto.

**Cambio de nombre (19-11).** El auditor pidió: «vamos a modificar el nombre
que salga daniela vega y ingenieria de software y datos». Ahora dice «Daniela
Vega» y, debajo, «Ingeniería de software y datos», como lo escribió él (no
«Ingeniera»). Se cambió en:
- la página, en el mismo enlace (versión 5);
- `glosas-a-tiempo.html`;
- el correo visual, cuyo saludo dice «Soy Daniela Vega, de Ingeniería de
  software y datos»;
- la firma de Gmail y el LEEME.

El correo de texto del 18-11 se dio solo en el chat, así que su firma se
cambia a mano.

#### PENDIENTE
- Confirmar el «Enviar como» de Gmail y la prueba con SPF, DKIM y DMARC en PASS.
- Probar el correo visual con 2 o 3 cuentas de Gmail conocidas: cómo se ve y
  en qué pestaña cae.
- Qué hace Daniela en el servicio, si se quiere una presentación más completa.
- Que el auditor confirme si se pueden usar las cifras, y si se quedan el
  diagnóstico sin costo y la forma de cobro.

#### LO QUE SIGUE
- Subir la página y el logo al dominio (Cloudflare Pages, gratis). Así la
  página tiene dirección propia y el correo puede llevar el logo como imagen.
- Poner el logo nuevo en la página: encabezado e ícono de la pestaña.
- Si quiere ampliar la base, se hace con la misma fuente para otros
  departamentos (Norte de Santander, Boyacá, Cesar…).
