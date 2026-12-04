### El motor sube solo el archivo de Salud Total y toma el pantallazo (30-11)

**Lo que pidió Yesid.** Después de subir con FileZilla el RTAGLOSA de la HUS0000566818 y
la HUS0000568783: «pero la idea es que el motor la suba de una vez a filezilla y tome
pantallazo». Era el robot que él mismo había escogido esa mañana para Salud Total
(PN-90, «Robot desde la ventana»), y que había quedado para después, con piloto.

**Lo que se hizo.** En «Marcar radicada» de una glosa de SALUD TOTAL, debajo de «⬇
Descargar el archivo», hay dos botones nuevos:
- **«🔌 Probar la conexión»**: entra al FTP de Salud Total, abre la carpeta
  `/FactElectronica/900006037/RESPUESTA_GLOSA` (la del pantallazo de FileZilla) y
  muestra lo que hay. No sube nada ni toca la base. Es el primer paso del piloto.
- **«⬆ Subir a Salud Total»**, con el GI escrito:
  1. arma el archivo como «⬇ Descargar» y lo sube;
  2. si ya hay un archivo con ese nombre, no lo pisa: para y lo dice;
  3. comprueba con el comando SIZE del servidor que el archivo quedó con su tamaño.
     El listado no sirve de prueba: el de hoy falló en FileZilla después de una
     transferencia completa («GnuTLS -110»). Si el tamaño no cuadra, no queda por
     subido y nada queda radicado;
  4. arma el pantallazo, una imagen de lo que contestó el servidor: la carpeta, el
     archivo, los dos tamaños, la hora y la huella;
  5. deja radicadas con el GI todas las facturas del archivo, y guarda el pantallazo y
     el TXT en la carpeta del GI, como el envío por correo.

Los datos del FTP (servidor, usuario y clave) se guardan en el usuario de Windows del
PC, como la clave de FOMAG. El comando está en `docs/SALUD_TOTAL_DESDE_LA_BANDEJA.md`.
El motor nunca los escribe ni los muestra.

**La aclaración de Yesid sobre los registros en $ 0 (PN-94).** «UNA ACLARACION PARA
SALUD TOTAL CUANDO VAYAN GLOSAS POR 0 ESAS SE DEBEN QUITAR PORQUE QUIERE DECIR QUE ESE
ITEM NO SE GLOSO YO YA LA ENVIE MAL PERO PARA TENERLA EN CUENTA». El archivo de hoy
llevaba 191 registros en $ 0 de 450. Desde ahora el motor los quita (el de «⬇
Descargar» y el del robot), y la ventana dice cuántos quitó. Una factura con todo en
$ 0 no va.

**La carpeta del GI recibe el .txt.** Hoy Yesid metió el pantallazo de FileZilla en
un Word, porque la carpeta no recibía el TXT, y el PDF del GI-33-5784-2026 salió con 0
hojas: el motor no mete documentos de Word en el PDF, solo imágenes y PDF. Ahora la
carpeta también guarda el .txt, que es la respuesta misma de Salud Total. Para el PDF,
el pantallazo tiene que ir como imagen (PNG).

**Prueba.**
- 25 pruebas nuevas (`tests/test_services/test_salud_total_ftps.py`), con un servidor de
  mentiras: la subida, el «no lo pisa», el ensayo, el tamaño que no cuadra, el listado
  que falla, el corte a mitad, la clave mala sin mostrar la clave, la huella del
  certificado y la ruta de la ventana.
- También se probó contra un FTP con TLS de verdad montado en el contenedor (pyftpdlib,
  con TLS obligatorio en el control y en los datos). El archivo de hoy, de 339.986
  bytes, quedó idéntico byte a byte. La segunda vez no lo pisó; con la huella mala no
  mandó la clave; y con la clave mala lo dijo sin mostrarla.
- Falta el caso real, con el servidor de Salud Total: el piloto.

#### PENDIENTE

- **El piloto, con la orden de Yesid:**
  1. guardar los datos del FTP con el comando de la guía;
  2. «🔌 Probar la conexión»;
  3. una factura de verdad con «⬆ Subir a Salud Total»;
  4. comprobar en FileZilla (F5) que el archivo está con su tamaño.
- Lo propuso Claude y falta que lo confirme Yesid (PN-94):
  - el número con que quedan radicadas las facturas es el GI, como en el correo;
  - si el archivo ya está, no se pisa;
  - la prueba de que quedó es SIZE.
- P-273 sigue abierto: si en un día hay que subir dos archivos, el segundo necesita
  otro número al final. El robot no pisa el primero y lo dice.
- La carpeta GI-33-5784-2026 (HUS0000566818) quedó con el pantallazo dentro de un Word
  y el PDF en 0 hojas. Se arregla adjuntando el PNG en «Marcar radicada» de la
  HUS0000568783 con el mismo GI.

#### LO QUE SIGUE

- El piloto del robot con la próxima notificación de Salud Total.

#### CHANGELOG

- `app/services/salud_total_ftps.py` (nuevo):
  - `conexion_del_pc()` lee SALUDTOTAL_FTP_HOST, SALUDTOTAL_FTP_USER y
    SALUDTOTAL_FTP_PASSWORD (más PORT, CARPETA, IMPLICITO y HUELLA) del entorno o del
    registro de Windows;
  - `FTPDeSaludTotal` es FTP_TLS con TLS implícito opcional, reuso de la sesión TLS en
    los datos y tolerancia al cierre sin aviso de TLS;
  - `_conectar()` mira la huella antes de mandar la clave;
  - `subir()` hace SIZE, STOR, SIZE, MDTM y LIST;
  - `pantallazo()` arma el PNG;
  - `subir_y_radicar()` hace lo de la ventana: arma, sube, radica con el GI y arma la
    carpeta del GI.
- `app/api/routers/glosas.py`: `POST /glosas/{id}/salud-total/subir` (con `ensayo`).
  `app/models/schemas.py`: `SubidaASaludTotalOut` y `ConstanciaDelFtpOut`, y
  `en_cero_fuera` y `solo_en_cero` en la factura del archivo.
- `app/services/salud_total_desde_la_bandeja.py`: los registros en $ 0 no van (PN-94).
- `app/services/carpeta_del_gi.py`: `.txt` en SOPORTES.
  `app/services/bandeja_glosas.py`: el texto de la ventana nombra el botón.
- `static/v2/v2-bandeja.js`: los botones «🔌 Probar la conexión» y «⬆ Subir a Salud
  Total», el pantallazo en la ventana, los registros en $ 0 que no van y `.txt` en la
  evidencia.
- `docs/SALUD_TOTAL_DESDE_LA_BANDEJA.md` (el robot, la clave y el piloto) y
  `docs/DECISIONES_DEL_AUDITOR.md` (PN-94).
- Pruebas: `tests/test_services/test_salud_total_ftps.py` (nuevo) y las de
  `test_salud_total_desde_la_bandeja.py` y `test_salud_total_en_marcar_radicada.py`,
  al día con PN-94.
