# El motor envía la respuesta desde el buzón del hospital (PN-85)

**Qué es.** En «Marcar radicada» de una glosa cuya entidad se contesta por correo (hoy
FAMISANAR), el motor puede enviar él mismo el correo de la respuesta desde
**glosasydevoluciones@hus.gov.co**, con el PDF, y guardar la evidencia del envío.

Lo pidió Yesid el 26-11-2026: «si yo le dijera al motor de glosas que se conecte a una
cuenta de gmail en este caso la del hus glosasydevoluciones@hus.gov.co y que desde hay
prepare el correo lo envie y saque ella misma la evidencia de que se envio […] el motor lo
hace el mismo». Y el mismo día: «por ahora solo nos vamos a enfocar en que envie la
respuesta de la glosa».

Las decisiones están en `docs/DECISIONES_DEL_AUDITOR.md`, en PN-85 (lo hecho) y P-258 (lo
que falta confirmar).

## Lo que hace, con un clic

1. Arma el correo de la entidad que está en `app/data/correo_de_respuesta_de_glosas.json`:
   a quién va, el asunto con el GI y el texto con la factura y los valores. Es el mismo
   correo que muestra la ventana para copiar.
2. Le pega el PDF radicable, con el número de la factura por nombre (`HUS….pdf`).
3. Lo envía desde el buzón del hospital (Gmail).
4. Guarda la evidencia:
   - el correo tal cual salió, como `.eml` (se abre con Outlook o con cualquier programa
     de correo);
   - una **constancia en PDF**: fecha y hora, de quién y para quién, el asunto, el
     identificador del mensaje, lo que contestó Gmail al recibirlo y la huella SHA-256
     del PDF que se mandó.
5. Deja la glosa **radicada**, con el GI como número (P-257), y arma la **carpeta del
   GI** con la constancia, el `.eml` y el PDF, como las del Dispensario.

Copiar el correo y enviarlo a mano sigue igual, con el paso 3 de la ventana.

## Lo que hace falta en el PC (una sola vez)

1. **Activar la verificación en dos pasos del buzón.** Se hace en
   https://myaccount.google.com/signinoptions/two-step-verification, con el buzón
   abierto. Antes, Yesid y sistemas deciden qué celular queda registrado, porque desde
   ahí quien entre al buzón desde un equipo nuevo tendrá que poner el código que llega a
   ese celular.
2. **Crear la contraseña de aplicación** en https://myaccount.google.com/apppasswords.
   Se llama «Motor de glosas». Google muestra 16 letras. **No se pegan en el chat.**
   - Si la página dice «La opción de configuración que buscas no está disponible», falta
     el paso 1. Si ya está activa y sigue sin aparecer, la tiene bloqueada sistemas.
3. **Guardarla en el `.env` del motor.** PowerShell, sesión normal, sin administrador:

   ```
   notepad C:\motor-glosas\repo\.env
   ```

   Al final del archivo van estos dos renglones: la clave, con sus 16 letras juntas y
   sin espacios.

   ```
   GLOSAS_CORREO_USUARIO=glosasydevoluciones@hus.gov.co
   GLOSAS_CORREO_CLAVE=las16letrasjuntas
   ```

   Si ya están, se cambia lo que va después del `=` y no se agregan otra vez.
4. **El motor lee el `.env` cuando arranca.** El autodespliegue lo reinicia cada vez que
   se fusiona un PR con código. Si hace falta antes: PowerShell, sesión normal; si dice
   «Acceso denegado», como administrador. Esto cierra el motor de producción (puerto
   8080), y su vigilante lo vuelve a prender en menos de un minuto:

   ```
   cd C:\motor-glosas\repo
   Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'uvicorn app.main:app' -and $_.CommandLine -match '--port\s+8080' } | ForEach-Object { Stop-Process -Id $_.ProcessId }
   ```

## El piloto (antes de enviarle nada a una entidad)

Mientras el `.env` no diga otra cosa, el motor **solo envía pruebas**.

1. En la Bandeja, abra una glosa de FAMISANAR y presione «Marcar radicada».
2. Escriba el GI y presione **«Enviar una prueba al buzón»**.
3. En glosasydevoluciones@hus.gov.co debe llegar el correo con «[PRUEBA]» en el asunto,
   con el texto y el PDF. Se descarga la constancia de la prueba. La glosa no se toca.
4. Si todo está bien, **Yesid da la orden** y se agrega al `.env` este renglón, y se
   reinicia el motor (paso 4 de arriba):

   ```
   GLOSAS_CORREO_MODO=real
   ```

## El envío de verdad

Con `GLOSAS_CORREO_MODO=real`, la ventana trae también **«Enviar a FAMISANAR»**. Antes
de enviar, pregunta: «Un correo enviado no se puede devolver». Si se acepta, el motor
envía, deja la glosa radicada, arma la carpeta del GI y descarga su ZIP.

No sale a la entidad:
- lo que está **NO LISTO PARA RADICAR** (la prueba al buzón sí se puede);
- un **borrador del piloto automático** que nadie ha liberado;
- lo que **ya se envió o ya está radicado**, a menos que se confirme el reenvío.

## Si algo falla

| Lo que dice la ventana | Qué pasó y qué hacer |
|---|---|
| «El motor todavía no tiene la clave del buzón» | Falta el paso 3. |
| «Gmail no aceptó la clave del buzón» | La clave no es una contraseña de aplicación, o se borró en Google. Saque otra (paso 2). No salió nada. |
| «El motor no pudo conectarse con el servidor del buzón» | Problema de red del PC. No salió nada: vuelva a intentar. |
| «Gmail no aceptó estas direcciones» | Una dirección de la entidad está mal. No le llegó a ninguna. |
| «Puede que sí haya salido» | Gmail recibió el correo pero no alcanzó a contestar. Mire «Enviados» del buzón antes de volver a enviarlo. |
| «El correo sí salió, pero…» | El correo salió. Lo que dice después es lo que falta: la radicación o la carpeta del GI. |

**Lo que la constancia no dice:** que el correo llegó. Gmail lo recibe para entregarlo.
Si una dirección no existe, el aviso de rebote llega después al buzón.

## Para quien mantenga el código

- Servicio: `app/services/envio_de_la_respuesta.py`. Ahí se arma el correo con el molde
  de `V2.correoConLosDatos`, se entrega a Gmail (todo o nada, STARTTLS obligatorio) y se
  hace la constancia.
- Ruta: `POST /glosas/{id}/enviar-correo` (`app/api/routers/glosas.py`). Devuelve la
  constancia (prueba) o el ZIP de la carpeta del GI, con las cabeceras `X-Correo-*`.
- Ventana: `envioDelMotor` y `prenderElEnvioDelMotor` en `static/v2/v2-bandeja.js`.
- Configuración (`app/core/config.py`): `GLOSAS_CORREO_USUARIO`, `GLOSAS_CORREO_CLAVE`,
  `GLOSAS_CORREO_MODO` (`prueba` o `real`), `GLOSAS_CORREO_SERVIDOR` y
  `GLOSAS_CORREO_PUERTO` (por omisión `smtp.gmail.com`, 587).
- Pruebas: `tests/test_services/test_el_motor_envia_la_respuesta.py` y
  `tests/test_frontend/test_el_motor_envia_el_correo.py`. Usan un servidor de correo
  falso (`tests/correo_falso.py`) que habla como Gmail, con certificado propio.
