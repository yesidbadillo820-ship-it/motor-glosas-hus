# Salud Total desde la Bandeja

**Qué es.** El archivo de respuesta de SALUD TOTAL (`RTAGLOSA_900006037_….txt`), armado
con lo que se contestó en la Bandeja. Antes salía de la pantalla «Salud Total», que
contestaba cada registro con una plantilla y no con la respuesta de la Bandeja.

Lo pidió Yesid el 30-11-2026: «la idea es que todo quede y que lo puedan hacer desde la
bandeja como ya hemos echo tdo». Las tres decisiones de ese día están en
`docs/DECISIONES_DEL_AUDITOR.md`, PN-90.

## Cómo se usa

1. En la Bandeja, se contesta la factura de SALUD TOTAL como cualquier otra, con
   «Analizar todos»: una respuesta por cada grupo de renglones con el mismo código y la
   misma observación (MG-24).
2. Se abre «Marcar radicada» de esa glosa. Aparece **«El archivo para Salud Total»**.
3. Se sube la notificación que mandó Salud Total: el `…Detalle.txt` del ZIP.
4. **«🔎 Revisar qué va»** dice, factura por factura de la notificación:
   - ✅ si va en el archivo, con cuántos registros salen de la Bandeja y cuántos en $ 0
     con la respuesta de siempre;
   - ❌ si no va, con el primer registro que falta y por qué;
   - y en «Lo que dice el archivo», cada respuesta distinta en sus 500 letras, para
     leerla antes de subirla.
5. Con el GI escrito abajo, **«⬆ Subir a Salud Total»** lo sube solo a
   `RESPUESTA_GLOSA`, comprueba que quedó, deja radicadas las facturas del archivo
   con ese GI y guarda el pantallazo y el TXT en la carpeta del GI (el robot, abajo).
6. Si se prefiere a mano: **«⬇ Descargar el archivo»** baja el RTAGLOSA, se sube con
   FileZilla y en la misma ventana se deja el GI y el pantallazo (en PNG) como
   evidencia.

## Qué lleva cada registro

| Columna | De dónde sale |
|---|---|
| NumeroRad, factura, NUMREG, servicio, valor | La notificación, tal cual. |
| ValorAceptadoIPS | Lo que aceptó la respuesta de su grupo: $ 0 si no acepta, el valor del registro si acepta todo. Una aceptación parcial no se reparte: esa factura no va. |
| Código de respuesta | El de la respuesta de su grupo en la Bandeja (RE9901, RE9602…). |
| ConceptoRespuesta | El texto de ese código. |
| Observación IPS | La **versión corta** del escrito del grupo: hasta 500 letras, con lo esencial (no acepta, por qué y la norma), copiado del escrito. No lleva la plata del grupo ni los correos. La respuesta larga queda en la Bandeja y en el PDF. |

**Cómo se encuentra el grupo de un registro.** Por el código de glosa y la observación de
la entidad. La notificación trae el código de 4 letras (SO36) y la observación limpia, y
el libro trae el código de 6 letras (SO3601) y la observación con el valor pegado al
final («…TOPE SOAT$47800»). Si la notificación no trae observación, se compara el texto
del motivo.

**Lo que no se adivina.** Una factura no va en el archivo, y la ventana dice por qué, si
uno de sus registros:
- no tiene respuesta en la Bandeja;
- tiene renglones con respuestas distintas, y ni el valor ni el servicio dicen cuál es la
  suya;
- es de una factura que no está en la Bandeja o está asignada a otro gestor (PN-65).

Una glosa sin contestar en el archivo es una glosa aceptada. Por eso, antes de dejarla
por fuera sin decirlo, la factura entera no va.

**Los registros en $ 0 no van (PN-94).** Salud Total manda registros sin plata
objetada: el 30-11 fueron 182 en la HUS0000566818 y 9 en la HUS0000568783. Yesid, ese
día: «CUANDO VAYAN GLOSAS POR 0 ESAS SE DEBEN QUITAR PORQUE QUIERE DECIR QUE ESE ITEM
NO SE GLOSO». El motor los quita del archivo y la ventana dice cuántos quitó. Antes
iban con la respuesta de siempre de la pantalla de Salud Total (lo había propuesto
Claude), y así se envió el archivo de ese día. Una factura con todos sus registros en
$ 0 no va: no tiene glosa que contestar.

## SANITAS: su Excel, lleno con lo de la Bandeja (PN-91)

SANITAS se contesta por correo, respondiendo el Excel que ella manda
(`900006037.xlsx`, hoja «Glosa», 66 columnas). Lo pidió Yesid el 30-11-2026: «este mismo
sistema se podria implementar con sanitas que es por correo y toca reponder el excel que
ellos envian».

1. Se contesta la factura en la Bandeja, como cualquier otra.
2. En «Marcar radicada» de esa glosa aparece **«El Excel para SANITAS»**. Se sube el
   Excel que mandó SANITAS.
3. **«🔎 Revisar qué va»** dice, factura por factura, si se llena y, si no, cuál renglón
   falta y por qué.
4. **«⬇ Descargar el archivo»** baja el mismo Excel, con el mismo nombre, con tres
   columnas llenas:

| Columna | Qué lleva |
|---|---|
| ACEPTA | Lo aceptado del renglón, como número: 0 si no se acepta. |
| NO_ACEPTA | Lo glosado del renglón menos lo aceptado, como número. |
| OBSERVACIONES_RESPUESTA_GLOSA | El escrito entero del grupo, en un solo renglón: el mismo del PDF. |

5. **El correo** (PN-92, el del 03-11-2026, GI-33-5664-2026): asunto «SANITAS_NOTIFICACIÓN
   RESPUESTA A GLOSA INICIAL <GI>», a glosas@colsanitas.com,
   glosascuentasmedicas@colsanitas.com y recepcionfecm@fe.epssanitas.com, con el Excel
   lleno y el PDF con el GI por nombre (`GI-….pdf`).
   - Si el motor envía el correo («Enviar a SANITAS»), vuelve a llenar el Excel que se
     subió con lo que dice la Bandeja en ese momento y lo pega solo. No sale nada sin
     el Excel, si es de otra factura, si trae facturas de más o si un renglón no tiene
     una respuesta segura. El Excel que salió queda en la carpeta del GI.
   - Si lo envía usted, baje el Excel y adjúntelo con el PDF, y deje aquí el GI y la
     evidencia del envío.

**El escrito NO LISTO no va en el archivo** (PN-92): si el escrito de la factura no
puede salir a la entidad (NO LISTO, borrador del piloto o frenos de hoy), ni el Excel de
SANITAS ni el archivo de Salud Total se llenan, y la ventana dice el motivo. Es la misma
regla del envío por correo y del robot.

Así venía el que Yesid mandó respondido (HUS557819, 70 renglones). Con ese Excel en
blanco y un libro simulado, el motor lo devolvió igual: 0 celdas distintas.

**Lo que no se toca:** ningún renglón, ningún valor y nada de lo que ya esté escrito en
esas tres columnas. **Lo que no se adivina:** si un renglón no tiene una respuesta
segura, el Excel no se llena, ni siquiera en parte, y la ventana dice cuál falta.

## El robot: «⬆ Subir a Salud Total» (PN-90)

Yesid, 30-11-2026: «pero la idea es que el motor la suba de una vez a filezilla y tome
pantallazo». Ese día ya había escogido «Robot desde la ventana».

**Lo que hace**, en la ventana de «Marcar radicada» de una glosa de SALUD TOTAL:

1. Arma el RTAGLOSA con la notificación y la Bandeja, igual que «⬇ Descargar».
2. Entra al FTP de Salud Total por FTP con TLS (el «FTP explícito sobre TLS» de
   FileZilla), con los datos guardados en el usuario de Windows del PC.
3. Abre `/FactElectronica/900006037/RESPUESTA_GLOSA` (la carpeta del pantallazo de
   FileZilla del 30-11) y mira si el archivo ya está. **Si está, no lo pisa**: para y
   lo dice.
4. Lo sube y comprueba con el comando SIZE del servidor que tiene el tamaño del
   archivo. Esa respuesta no necesita el listado de la carpeta, que el 30-11 falló en
   FileZilla después de una transferencia completa («GnuTLS -110»). Si el tamaño no
   cuadra, no lo da por subido y nada queda radicado.
5. Arma el **pantallazo**: la imagen de lo que contestó el servidor, con la carpeta,
   el archivo, los dos tamaños, la hora y la huella SHA-256.
6. Deja radicadas con el GI todas las facturas que van en el archivo, y guarda el
   pantallazo y el TXT en la carpeta del GI, como el envío por correo (P-258).

**«🔌 Probar la conexión»** entra, abre la carpeta y la lee, pero no sube nada ni
toca la base. Es el primer paso del piloto.

**Los datos de la conexión.** Van en el usuario de Windows que corre el motor, como
la clave de FOMAG. Nunca en el chat, en un archivo del repositorio ni en la base. En
PowerShell normal, sin administrador, con el servidor y el usuario que usa FileZilla:

```powershell
cd C:\motor-glosas\repo
[Environment]::SetEnvironmentVariable("SALUDTOTAL_FTP_HOST", "<el servidor de FileZilla>", "User")
[Environment]::SetEnvironmentVariable("SALUDTOTAL_FTP_USER", "<el usuario de FileZilla>", "User")
$s = Read-Host "Clave del FTP de Salud Total (no se ve al escribirla)" -AsSecureString
$b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
[Environment]::SetEnvironmentVariable("SALUDTOTAL_FTP_PASSWORD", [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b), "User")
[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b); Remove-Variable s, b
if ([Environment]::GetEnvironmentVariable("SALUDTOTAL_FTP_PASSWORD", "User")) { "Clave guardada" } else { "No quedo guardada" }
```

El motor los lee del registro de Windows, así que no hay que reiniciarlo. Si se
necesitan, hay tres más: `SALUDTOTAL_FTP_PORT` (si no es el 21),
`SALUDTOTAL_FTP_CARPETA` (si cambia la carpeta) y `SALUDTOTAL_FTP_IMPLICITO=1` (TLS
implícito, puerto 990). Y si Windows no reconoce el certificado del servidor y
FileZilla mostró «Certificado desconocido», se guarda su huella SHA-256 en
`SALUDTOTAL_FTP_HUELLA`: el motor solo manda la clave a un servidor con esa huella.

**El piloto**, con la orden de Yesid:

1. Guardar los datos con el comando de arriba.
2. «🔌 Probar la conexión» y mirar el pantallazo: debe salir la carpeta con lo que
   hay.
3. Una factura de verdad: «🔎 Revisar qué va», el GI y «⬆ Subir a Salud Total».
   Comprobar en FileZilla (F5) que el archivo está con su tamaño.

**Cómo salió el piloto (01-12-2026).** Se hizo con la HUS0000566818 y la HUS0000568783,
volviendo a mandar el archivo del 30-11 sin los registros en $ 0 (PN-94), por orden de
Yesid: `RTAGLOSA_900006037_01122026_1.txt`, 259 registros y 201.900 bytes. Como la
566818 ya estaba radicada, se subió con la misma función del robot desde PowerShell.
- A las 08:58 no subió nada. El servidor de Salud Total es *Microsoft FTP Service* con
  TLS 1.2, y cortó la conexión de los datos justo cuando el robot la iba a cifrar
  (`SSLEOFError`, y después «425 Cannot open data connection»). Como el robot siguió en
  esa misma conexión, las respuestas quedaron corridas: el «550» que salió en el
  listado era la respuesta a la pregunta por la hora del archivo (MDTM).
- A las 09:15 subió al primer intento, con SIZE de 201.900 bytes en una conexión
  nueva. El listado se volvió a cortar; ese día pasó en 2 de las 4 conexiones de datos.

Desde entonces el robot hace lo mismo que FileZilla:
- Si Salud Total corta la conexión de los datos **antes de recibir nada**, vuelve a
  intentar en una conexión nueva, hasta 3 veces, con unos segundos entre una y otra.
  Si alcanzó a mandar algo, no lo repite: lo que vale es lo que diga el servidor.
- La comprobación (SIZE, la hora y el listado) va **en otra conexión**.
- Si el listado se corta, lo vuelve a pedir una vez en otra conexión.
- El pantallazo y la observación de la radicación dicen cuántas veces cortó.
- Si corta las 3 veces, no sube nada, no radica nada y la ventana lo dice.
- Un archivo vacío (0 bytes) con el mismo nombre no es una respuesta: se reemplaza.
  Un archivo con contenido nunca se pisa.

## Lo que falta

- **El piloto del robot**, con la orden de Yesid (los pasos de arriba).
- **P-273**: qué significa el número del final del nombre (`_1`). La pantalla de Salud
  Total pone `_1` a la extemporánea o de fondo, `_2` a la ratificada y `_3` a lo demás,
  y dos archivos del mismo día se llaman igual.
- **SANITAS con varias facturas del mismo GI:** el paquete de «Radicar respuestas por
  entidad» todavía no tiene dónde subir el Excel, así que el motor no lo envía. Cada
  factura sale desde su «Marcar radicada», o el correo se manda a mano.

## El código

- `app/services/salud_total_desde_la_bandeja.py`: la versión corta, el cruce de cada
  registro con su grupo y el archivo.
- `app/services/sanitas_desde_la_bandeja.py`: el Excel de SANITAS, con el mismo cruce.
- `POST /glosas/{id}/salud-total/archivo` y `POST /glosas/{id}/sanitas/excel`
  (`app/api/routers/glosas.py`): revisan o, con `?descargar=1`, bajan el archivo. No
  escriben nada en la base.
- `app/services/salud_total_ftps.py` y `POST /glosas/{id}/salud-total/subir`: el robot
  que sube el RTAGLOSA y el ensayo (`ensayo`). Pruebas en
  `tests/test_services/test_salud_total_ftps.py`, con un servidor de mentiras; el
  30-11 también se probó contra un FTP con TLS de verdad, montado en el contenedor.
- La ventana: `ARCHIVO_DE_LA_ENTIDAD`, `pasosDelArchivo` y `prenderElArchivo` en
  `static/v2/v2-bandeja.js`, los mismos para las dos entidades.
- Pruebas: `tests/test_services/test_salud_total_desde_la_bandeja.py`,
  `tests/test_services/test_sanitas_desde_la_bandeja.py` y
  `tests/test_frontend/test_salud_total_en_marcar_radicada.py`.
