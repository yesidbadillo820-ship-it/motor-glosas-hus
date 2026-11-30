# El motor envía la respuesta desde el buzón del hospital (PN-85, PN-86)

**Qué es.** En «Marcar radicada» de una glosa cuya entidad se contesta por correo (hoy
FAMISANAR), el motor puede enviar él mismo el correo de la respuesta desde
**glosasydevoluciones@hus.gov.co**, con el PDF, y guardar la evidencia del envío.

Lo pidió Yesid el 26-11-2026: «si yo le dijera al motor de glosas que se conecte a una
cuenta de gmail en este caso la del hus glosasydevoluciones@hus.gov.co y que desde hay
prepare el correo lo envie y saque ella misma la evidencia de que se envio […] el motor lo
hace el mismo». Y el mismo día: «por ahora solo nos vamos a enfocar en que envie la
respuesta de la glosa».

**Cómo entra al buzón.** Con la autorización de Google, dada una sola vez desde el PC del
motor (PN-86). Yesid escogió no activar la verificación en dos pasos del buzón («B. No
activarla»), porque lo usan varios gestores y el celular registrado es de sistemas. El
permiso que se da es solo para **enviar**: el motor no puede leer el buzón.

Las decisiones están en `docs/DECISIONES_DEL_AUDITOR.md`: PN-85 (el envío), PN-86 (la
autorización de Google) y P-258 (lo que falta confirmar).

## Lo que hace, con un clic

1. Arma el correo de la entidad que está en `app/data/correo_de_respuesta_de_glosas.json`:
   a quién va, el asunto con el GI y el texto con la factura y los valores. Es el mismo
   correo que muestra la ventana para copiar.
2. Le pega el PDF radicable, con el número de la factura por nombre (`HUS….pdf`).
3. Se lo entrega a Gmail, que lo deja en «Enviados» del buzón.
4. Guarda la evidencia:
   - el correo tal cual se le entregó a Gmail, como `.eml` (se abre con Outlook o con
     cualquier programa de correo);
   - una **constancia en PDF**: fecha y hora, de quién y para quién, el asunto, el
     identificador del mensaje, lo que contestó Gmail y la huella SHA-256 del PDF que se
     mandó.
5. Deja la glosa **radicada**, con el GI como número (P-257), y arma la **carpeta del
   GI** con la constancia, el `.eml` y el PDF, como las del Dispensario.

Copiar el correo y enviarlo a mano sigue igual, con el paso 3 de la ventana.

## Lo que hace falta (una sola vez)

### 1. La aplicación del motor en Google Cloud (con la cuenta del buzón)

Se hace en Chrome, con el buzón glosasydevoluciones@hus.gov.co abierto (perfil
«Trabajo»). Si en algún paso Google dice que no tiene permiso, ese paso lo habilita
sistemas, una vez. Si se pierde en la página, mande el pantallazo.

1. Entre a https://console.cloud.google.com/
2. Arriba, en el selector de proyectos: **«Proyecto nuevo»**, con el nombre «Motor de
   Glosas HUS», y **«Crear»**.
3. Con ese proyecto escogido: **«APIs y servicios» → «Biblioteca»**. Busque **«Gmail
   API»** y pulse **«Habilitar»**.
4. **La pantalla de consentimiento.** En la versión nueva de la consola se llama «Google
   Auth Platform»; en la vieja, «Pantalla de consentimiento de OAuth».
   - Nombre de la app: «Motor de Glosas HUS».
   - Correo de asistencia: glosasydevoluciones@hus.gov.co.
   - Público o tipo de usuario: **«Interno»**.
   - Si «Interno» no aparece, escoja «Externo» y después pulse **«Publicar la app»**. Al
     autorizar, Google mostrará «Google no verificó esta app»: se pulsa «Configuración
     avanzada» y luego «Ir a Motor de Glosas HUS», una sola vez.
5. **El ID de cliente.** Entre a «Credenciales» (en la versión nueva, «Clientes») y pulse
   **«Crear credenciales» → «ID de cliente de OAuth»**.
   - Tipo de aplicación: **«App de escritorio»**.
   - Nombre: «Motor de Glosas PC cartera».
   - Pulse «Crear» y después **«Descargar JSON»**. Queda en Descargas, con un nombre que
     empieza por `client_secret_`.

### 2. La autorización, en el PC del motor

Doble clic, con la **sesión normal** (sin administrador), en:

```
C:\motor-glosas\repo\tools\AUTORIZAR_CORREO_GLOSAS.cmd
```

1. Cuando lo pida, arrastre a la ventana el `client_secret_….json` y pulse Enter.
2. Se abre Chrome. Escoja **glosasydevoluciones@hus.gov.co** y pulse **«Permitir»**. Si
   aparece una casilla de enviar correo en su nombre, déjela marcada.
3. La ventana dice **«[OK] Listo: el motor ya puede enviar desde
   glosasydevoluciones@hus.gov.co»**.

Lo que queda es la autorización en `C:\motor-glosas\gmail_glosas.json`, fuera del
repositorio. No se comparte, no se sube y no sale en la pantalla. El motor la toma solo,
sin reiniciarse.

Si quien acepta en Chrome no es glosasydevoluciones@hus.gov.co, el bot no guarda nada y
retira ese permiso.

### 3. Lo que se guardó en el `.env` el 26-11

Ese día se guardó en el `.env` un renglón `GLOSAS_CORREO_CLAVE=…` que no es una
contraseña de aplicación. Con la autorización de Google no hace falta, y es mejor que no
quede ahí una clave escrita a la vista. En PowerShell, sesión normal:

```
notepad C:\motor-glosas\repo\.env
```

Borre el renglón que empieza por `GLOSAS_CORREO_CLAVE=`, guarde y cierre. El renglón
`GLOSAS_CORREO_USUARIO=glosasydevoluciones@hus.gov.co` puede quedarse: el motor comprueba
que sea la misma cuenta de la autorización.

## El piloto (antes de enviarle nada a una entidad)

Mientras el `.env` no diga otra cosa, el motor **solo envía pruebas**.

1. En la Bandeja, abra una glosa de FAMISANAR y presione «Marcar radicada».
2. Escriba el GI y presione **«Enviar una prueba al buzón»**.
3. En glosasydevoluciones@hus.gov.co debe llegar el correo con «[PRUEBA]» en el asunto,
   con el texto y el PDF. Se descarga la constancia de la prueba y la glosa no se toca.
4. Si todo está bien, **Yesid da la orden**: se agrega al `.env` este renglón y se
   reinicia el motor (ver abajo):

   ```
   GLOSAS_CORREO_MODO=real
   ```

**Reiniciar el motor para que lea el `.env`.** El autodespliegue lo reinicia cada vez que
se fusiona un PR con código. Si hace falta antes: PowerShell, sesión normal, y si dice
«Acceso denegado», como administrador. Esto cierra el motor de producción (puerto
8080), y su vigilante lo vuelve a prender en menos de un minuto:

```
cd C:\motor-glosas\repo
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'uvicorn app.main:app' -and $_.CommandLine -match '--port\s+8080' } | ForEach-Object { Stop-Process -Id $_.ProcessId }
```

## El envío de verdad

Con `GLOSAS_CORREO_MODO=real`, la ventana trae también **«Enviar a FAMISANAR»**. Antes
de enviar, pregunta: «Un correo enviado no se puede devolver». Si se acepta, el motor
envía, deja la glosa radicada, arma la carpeta del GI y descarga su ZIP.

No sale a la entidad:
- lo que está **NO LISTO PARA RADICAR** (la prueba al buzón sí se puede);
- un **borrador del piloto automático** que nadie ha liberado;
- lo que **ya se envió o ya está radicado**, a menos que se confirme el reenvío.

### Las demás entidades que se contestan por correo (27-11-2026, G-63)

Yesid: «no solo fomag quiere que todas las entidades quden como proteger». Además de
FAMISANAR, que está en la plantilla (`app/data/correo_de_respuesta_de_glosas.json`), el
correo sale a ASMET SALUD, COMPENSAR, CAPITAL SALUD, COMFACHOCO, PONAL, SANITAS, SOS y
SSS, con las direcciones del bloque de glosas de su ficha de Cartera y el texto del
correo de FAMISANAR del 06-11, sin «iniciales». Como ningún correo enviado ha confirmado
esas direcciones (P-264):
- cada una va con su casilla, y el motor solo les escribe a las marcadas, nunca a una
  que no esté en la ficha (`a_quienes`);
- el envío de verdad pide confirmar que se revisaron (`confirmo_direcciones`); la prueba
  al buzón no.

PROTEGER no va por correo, aunque su ficha lo diga: se contesta en GENESIS (P-252).
SALUD TOTAL tampoco: su ficha dice FileZilla y su instructivo, un envío con tres
carpetas (P-218).

## Varias facturas con el mismo GI, en un solo correo (PN-87)

Yesid, 26-11-2026: «cuando son de la misma entidad y las respondo el mismo dia les coloco
el mismo GI para no tener que estar sacando GI a lo loco». Y luego: «haga las dos
mejoras».

**1. El GI del día sale escrito.** Si usted ya radicó hoy otra factura de la misma
entidad, el motor propone ese GI:
- en «Marcar radicada», por correo, lo deja escrito en el paso 1. Si no es por correo, lo
  ofrece con el botón «Usar el GI-…»;
- en «Radicar respuestas por entidad», lo deja escrito en el GI del correo;
- debajo dice de qué factura salió, y se puede cambiar.

El motor mira solo lo que radicó **usted**, hoy, hora de Colombia: cada gestor saca su
GI. La entidad es la misma por el NIT, así que la contributiva y la subsidiada de
FAMISANAR cuentan como una. A una ratificada se le propone un GR.

**2. Un solo correo con todas las facturas.** En «Radicar respuestas por entidad»
(pestaña «Por entidad»), abra la entidad. La caja del correo trae:
- **«Enviar una prueba al buzón»**: el correo, con «[PRUEBA]», llega solo a
  glosasydevoluciones@. No se radica nada;
- **«Enviar a FAMISANAR (N facturas)»**: aparece solo con `GLOSAS_CORREO_MODO=real`.

El correo es como el del 06-11 (GI-33-5678-2026):
- el asunto con el GI;
- en el texto, las facturas separadas por coma y la última con «y», y lo glosado y lo
  aceptado sumados de las carátulas de los PDF;
- **un PDF por factura**, con el número de la factura por nombre, sin ZIP y sin el oficio
  GI.

Con el envío de verdad, **cada factura queda radicada con el GI**. La carpeta del GI
guarda la constancia y el `.eml` una sola vez, y el PDF de cada factura, y su PDF se arma
una sola vez con todas, con su carátula.

Lleva las calificadas LISTO de la entidad que no están en el libro ni radicadas. Si una
no puede salir (NO LISTO, un borrador del piloto, otra entidad, sin respuesta en el
motor, ya enviada), **no sale nada** y el motor dice cuál y por qué. Un correo lleva hasta
30 facturas y unos 18 MB de PDF, porque Gmail recibe hasta 25 MB. Con más, se mandan dos
correos con el mismo GI.

## Si algo falla

| Lo que dice la ventana | Qué pasó y qué hacer |
|---|---|
| «El motor todavía no tiene permiso para enviar desde el buzón» | Falta la autorización (paso 2). |
| «Google retiró el permiso del motor…» | Pasa si se cambia la clave del buzón o si alguien quitó el permiso. Vuelva a correr `AUTORIZAR_CORREO_GLOSAS.cmd`. No salió nada. |
| «Gmail no deja que el motor envíe…» | La API de Gmail no está habilitada en el proyecto (paso 1.3), o el permiso es de otra cuenta. No salió nada. |
| «La autorización de Google es de …, pero GLOSAS_CORREO_USUARIO dice …» | La autorización se dio con otra cuenta. Vuelva a darla con glosasydevoluciones@ o corrija el `.env`. |
| «El motor no pudo conectarse con Google / Gmail» | Problema de red del PC. No salió nada: vuelva a intentar. |
| «Puede que sí haya salido» | Gmail recibió el correo pero no alcanzó a contestar. Mire «Enviados» del buzón antes de volver a enviarlo. |
| «El correo sí salió, pero…» | El correo salió. Lo que dice después es lo que falta: la radicación o la carpeta del GI. |

**Lo que la constancia no dice:** que el correo llegó. Gmail lo recibe para entregarlo.
Si una dirección no existe, el aviso de rebote llega después al buzón.

## La otra manera de entrar: la contraseña de aplicación (PN-85)

Para un buzón que **sí** tenga la verificación en dos pasos, el motor también puede entrar
con una contraseña de aplicación de Google (`myaccount.google.com/apppasswords`, 16
letras), puesta en el `.env` con `GLOSAS_CORREO_USUARIO` y `GLOSAS_CORREO_CLAVE`. Si están
las dos, manda la autorización de Google. Para glosasydevoluciones@hus.gov.co no aplica,
porque Yesid escogió no activar la verificación (PN-86).

## Para quien mantenga el código

- Servicio: `app/services/envio_de_la_respuesta.py`.
  - Arma el correo con el molde de `V2.correoConLosDatos`.
  - Lo entrega por la API de Gmail con la autorización (`entregar_por_google`, permiso
    `gmail.send`) o por SMTP con la clave (`entregar_a_gmail`: todo o nada, STARTTLS
    obligatorio).
  - Hace la constancia.
- Autorización: `tools/autorizar_correo_glosas.py` y `tools/AUTORIZAR_CORREO_GLOSAS.cmd`.
  Usa PKCE, la vuelta a `127.0.0.1` y verifica la cuenta. Deja la autorización en
  `C:\motor-glosas\gmail_glosas.json`, o en `GLOSAS_CORREO_CREDENCIALES` si se configura.
- Ruta: `POST /glosas/{id}/enviar-correo` (`app/api/routers/glosas.py`). Devuelve la
  constancia (prueba) o el ZIP de la carpeta del GI, con las cabeceras `X-Correo-*`.
- PN-87, el correo de varias facturas: `enviar_el_paquete` (el mismo `_enviar` de una
  factura) y la ruta `POST /radicacion/entidades/enviar-correo`
  (`app/api/routers/radicacion.py`), que solo deja enviar las facturas del gestor
  (PN-65). La carpeta guarda cada factura con `agregar_a_la_carpeta(..., armar_pdf=False)`
  y arma el PDF una vez con `armar_la_carpeta`.
- PN-87, el GI del día: `app/services/gi_del_dia.py`, la ruta
  `GET /bandeja-glosas/{id}/gi-del-dia` y `gi_del_dia` en el lote de
  `radicacion_entidades.lote`.
- Ventana: `envioDelMotor` y `prenderElEnvioDelMotor` en `static/v2/v2-bandeja.js`.
  `proponerElGiDeHoy` en la misma. El correo del paquete: `envioDelMotorHtml`,
  `enviarElCorreo` y `losAdjuntos` en `static/v2/v2-radicacion.js`.
- Configuración (`app/core/config.py`):
  - `GLOSAS_CORREO_MODO`: `prueba` (por omisión) o `real`;
  - `GLOSAS_CORREO_CREDENCIALES`: dónde está la autorización;
  - `GLOSAS_CORREO_USUARIO`, `GLOSAS_CORREO_CLAVE`, `GLOSAS_CORREO_SERVIDOR`,
    `GLOSAS_CORREO_PUERTO`: el camino de la clave.
- Pruebas:
  - `tests/test_services/test_el_motor_envia_la_respuesta.py`;
  - `tests/test_tools/test_autorizar_correo_glosas.py`;
  - `tests/test_frontend/test_el_motor_envia_el_correo.py`;
  - `tests/test_services/test_un_correo_por_gi.py` (PN-87).

  Usan un servidor de correo falso y un Google falso (`tests/correo_falso.py`). Nada sale
  del equipo.
