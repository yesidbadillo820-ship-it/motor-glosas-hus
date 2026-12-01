### piloto del robot de Salud Total y los reintentos (01-12)

**01-12-2026.** Se hizo el piloto del robot que sube el RTAGLOSA a Salud Total (PN-90).
Fue con la HUS0000566818 y la HUS0000568783, con la orden de Yesid: «hagamos la prueba
con esta misma no imprta si vuelve enviar el txt yo lo quito despues ojala que lo suba
bien porque igual el otro lo van a devolver entonces mejor de una vez enviar el que no
vaya con servicios en [0] glosado».

**Lo que se mandó.** Es el mismo archivo del 30-11, sin los 191 registros en $ 0
(PN-94): `RTAGLOSA_900006037_01122026_1.txt`, de 259 registros y 201.900 bytes.
- HUS0000566818: 229 registros, por $ 177.638.251.
- HUS0000568783: 30 registros, por $ 4.860.390.

Lleva las dos facturas, como el del 30-11, porque Salud Total va a devolver ese archivo
entero. La 566818 ya estaba radicada con el GI-33-5784-2026, y el botón no vuelve a
subir lo radicado. Por eso se subió con la misma función del robot desde PowerShell,
sin tocar la radicación del 30-11.

**Cómo salió.**
- **08:58: no subió nada.** El servidor de Salud Total es Microsoft FTP Service con
  TLS 1.2. Cortó la conexión de los datos justo cuando el robot la iba a cifrar
  (`SSLEOFError`). Después de eso, como el robot siguió en la misma conexión, las
  respuestas quedaron corridas: el «550» que salió en el listado era la respuesta a
  la pregunta por la hora del archivo. El archivo no quedó en la carpeta.
- **09:15: QUEDÓ**, con una versión que reintenta como FileZilla. Subió al primer
  intento, y Salud Total confirmó 201.900 bytes (SIZE) en una conexión nueva, con
  hora 09:15:36. El pantallazo está en
  `D:\USUARIO CARTERA\Documents\PRUEBAS PILOTOS\SALUD TOTAL\01-12-2026\PANTALLAZO_RTAGLOSA_900006037_01122026_1_091619.png`.
- **Ese día el servidor cortó la conexión de los datos en 2 de las 4 conexiones**, y
  después contestó «425 Cannot open data connection». No tiene que ver con la clave
  ni con el archivo, y se arregla volviendo a intentar.

**Lo que se dejó en el motor (este PR).** El botón «⬆ Subir a Salud Total» ahora:
- vuelve a intentar si Salud Total corta antes de recibir nada (hasta 3 veces);
- comprueba el archivo en otra conexión;
- si el listado se corta, lo vuelve a pedir;
- dice en el pantallazo, en la ventana y en la observación de la radicación cuántas
  veces cortó.

Si corta las 3 veces, no sube nada, no radica nada y lo dice. Se probó con pruebas
nuevas, una de ellas hecha a imagen de la falla de ese día. También se probó contra
un FTP con TLS de verdad que corta la conexión.

**Otras cosas que se vieron ese día** (Yesid pegó la página de la glosa #9455):
- **Los 1.328 renglones de la caja de conceptos de la 566818 son los del DGH**, uno
  por cada cobro. Salud Total los agrupa por servicio en 411 registros, y el archivo
  del 30-11 los contestó todos: por ejemplo, las 121 terapias respiratorias van en un
  solo registro de $ 5.432.900.
- **No cuadran por $ 288.300.** El Detalle de Salud Total de la 566818 suma
  $ 177.638.251 y el DGH dice $ 177.349.951. Se contestó todo lo que notificó la
  entidad; la diferencia es para conciliarla con Cartera.
- **Dos letreros de la pantalla están mal:**
  - dice «CUPS 198351», pero 198351 es el consecutivo del DGH;
  - en las glosas #9455 y #9454 sigue diciendo «requiere soportes» y «Vence en 9 días»
    aunque ya están radicadas o listas.

#### PENDIENTE
- **Yesid, ya mismo:** «Marcar radicada» de la HUS0000568783 con estos datos:
  - N° de radicado: GI-33-5784-2026, porque Salud Total no da número;
  - fecha 30/11/2026: vencía ese día y ese día se mandó;
  - GI-33-5784-2026, con el pantallazo de las 09:16 y el TXT.
  El pantallazo de las 08:58 no sirve.
- Si el RTAGLOSA del 30-11 sigue en la carpeta (FileZilla F5), Yesid dijo que lo
  quita. Estar pendiente de si Salud Total devuelve el del 30-11 o procesa los dos.
- Los $ 288.300 de diferencia entre el Detalle de Salud Total y el DGH de la
  HUS0000566818: conciliarlos con Cartera.
- Los dos letreros: «CUPS» con el consecutivo del DGH, y «requiere soportes» o
  «Vence en…» en glosas ya radicadas.
- Lo propuso Claude y falta que lo confirme Yesid:
  - el número de la radicación es el GI;
  - el robot no pisa un archivo con contenido;
  - la prueba de que quedó es SIZE.
  El piloto mostró que SIZE sirve y que el listado no es de fiar.
- P-273, el número del final del archivo, sigue abierto.

#### LO QUE SIGUE
- Fusionar este PR y correr `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`.
- Con la próxima factura de Salud Total que no esté radicada, hacer la primera
  subida de punta a punta con el botón:
  1. el Detalle;
  2. «🔎 Revisar qué va»;
  3. el GI;
  4. «⬆ Subir a Salud Total».

#### CHANGELOG
- `app/services/salud_total_ftps.py`:
  - `subir()` reintenta hasta `INTENTOS` = 3 veces, con `PAUSA` = 3 s, cuando el STOR
    falla antes de leer un byte del archivo (`fuente.tell() == 0`) con OSError,
    EOFError o `ftplib.error_temp`;
  - un 5xx o un corte a mitad no se repite;
  - cada intento y la comprobación van en una conexión nueva (`_sesion`, un context
    manager con los mismos errores de entrada de antes);
  - si el LIST se corta, se pide de nuevo una vez en otra conexión (`_volver_a_leer`);
  - un archivo de 0 bytes con el mismo nombre se reemplaza; uno con contenido sigue
    dando YA_ESTA;
  - `Constancia` gana `intentos`, `cortes` y `todo_fueron_cortes`;
  - el pantallazo trae una fila «Intentos» cuando hubo cortes;
  - la observación de la radicación dice «Quedó al intento N»;
  - NO_QUEDO trae su propio mensaje cuando todos los intentos fueron cortes.
- `app/models/schemas.py`: `ConstanciaDelFtpOut` gana `intentos` y `cortes`.
- `static/v2/v2-bandeja.js`: la ventana avisa que el motor reintenta y dice al cuántos
  subió.
- `docs/SALUD_TOTAL_DESDE_LA_BANDEJA.md`: cómo salió el piloto y lo que hace el robot
  ahora.
- Pruebas:
  - `tests/test_services/test_salud_total_ftps.py`: 13 nuevas, entre ellas
    `_ServidorComoElDel0112`, que deja pendiente el «425» como el servidor de verdad;
  - `tests/test_frontend/test_salud_total_en_marcar_radicada.py`: 1 nueva.
