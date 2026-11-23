### ADRES 31112: los detallados de las 6 que estaban en proceso y las 19 con aceptado (17-11)

**Lo que pidió Yesid el 17-11-2026, por la tarde.** Subió el export del motor
del día (`RTA_GLOSA_ADRES_PAQ_31112_17-11-2026.xlsx`) y escribió: «HUS462678 -
HUS465452 de estos mas los otros dos el detallado quedo mal TIENEN EL MISMO
valor de factura no puede ser por que tienen aceptacion». Después: «solo tomar
en cuenta las que se aceptaron y trabajar sobre estos detallados que todo
concuerde», «si es necesario volver hacerlos y dejarlos alla», y pasó la lista
de las 19 facturas con aceptado.

**Lo que pasaba.** El 13-11 seis facturas estaban EN PROCESO en la página, y por
su orden su detallado quedó con el valor completo (AD-07). El 17-11 ya estaban
CERRADAS, con lo aceptado decidido: HUS462496 ($401.300), HUS462678 ($131.073),
HUS463426 ($24.200), HUS465452 ($2.900), HUS465872 ($31.790) y HUS468782
($191.300). En total, $782.563.

**Lo que se hizo, aquí, con los archivos que ya estaban en la sesión.**
- Se volvieron a sacar los detallados del 12-11 de las 19, con el export de DGH
  y el reporte del ADRES (`1.NOTIFICACION ADRES`). Dan el mismo total que el
  12-11, al peso.
- Se les quitó lo aceptado con el export del 17-11:
  - las 6 bajan exactamente lo aceptado (35 servicios, todos cruzados);
  - las otras 13 dan lo mismo que el 13-11, al peso;
  - la HUS466438 dio $1 más: la página dice ahora $138.828 en la bomba de
    infusión. Se dejó en $138.829, que fue lo que escogió Yesid el 13-11 (el
    ADRES reconoce $629.471 de $768.300).
- PDF en hoja carta, con LibreOffice. El bot de expedientes lee en los 19 el
  mismo total que dice el CUADRE.
- CUADRE nuevo: las 6 quedan CERRADA (17-11) y la hoja REVISAR lleva lo de la
  bomba y lo del drenaje de la HUS465872.
- Se entregaron dos zip: primero las 6 y después las 19, porque Yesid preguntó
  «pase 19 y solo me da 6?». El comando cambia en el servidor solo las 6; las
  otras 13 que están allá ya dicen lo mismo.

**En el PC** (salida pegada por Yesid):
- los 6 PDF quedaron en `DETALLADOS`, y los de antes en
  `DETALLADOS - ANTERIOR 17-11-2026`;
- el CUADRE nuevo quedó en `D:\USUARIO CARTERA\Documents\ADRES 17-11-2026`, y el
  de antes como `CUADRE_SIN_ACEPTADO_31112 (13-11).xlsx`;
- el bot de expedientes: **34 de 37 completas y limpias**, ninguna sin la nota
  crédito de su anulada, y la HUS464163 ya completa.

**Lo que salió mal.** El paso de devolver el folio de la factura de la HUS462496
y la HUS462678 no se hizo: PowerShell no pudo mover el archivo porque la ruta
pasaba de 260 letras (la de la carpeta de lo anterior, con «CAMBIADO A MANO - »
en el nombre). No se movió nada. Además, ese paso puede no ser lo correcto: en
la corrida se vio que a varios folios de la factura les agregaron hojas a mano
(son de una a dos hojas más que en la corrida de las 3:50). Si en esas dos
también agregaron la nota de lo aceptado, devolver el folio de antes la quitaría.

**Cómo se cerraron la HUS462678 y la HUS462496.** Se miraron hoja por hoja con
un comando que solo lee:
- **HUS462678**: la hoja 18 de su folio de la factura nombraba solo la
  HUS465872. Se separó con un comando probado antes en laboratorio: el folio
  quedó con 17 hojas (el de 18 se guardó en la carpeta de lo anterior), y la
  hoja pasó suelta a la carpeta de la HUS465872. El bot armó la HUS462678 con
  su detallado nuevo (109 + 17 págs.). En la HUS465872 esa hoja ya estaba: no
  la repitió y sacó la suelta.
- **HUS462496**: la hoja 18 era **su** nota crédito N° 277294, por $401.300, lo
  aceptado. Nombra la HUS464255 dentro del texto de una respuesta a glosa. El
  bot la frenaba porque, dentro del folio del gestor, una hoja que nombra otra
  factura del paquete deja la factura pendiente. Suelta en la carpeta sí entra,
  porque también nombra esta factura. Se separó como archivo suelto y el bot la
  puso al final del folio (244 + 18 págs.).

**Resultado: 36 de 37 completas, comprobadas y limpias.** Solo falta la
HUS461890.

**Lo que dijo Yesid** cuando se le dejó «lo que no depende del bot»: «pues de
quien mas no me ponga hacer algo que usted hizo mal». Lo que Claude puede
hacer o preparar no se le pasa a él; el comando que falló (la ruta de más de
260 letras) era de Claude.

#### PENDIENTE

- **HUS461890**: su representación gráfica de la DIAN, la buena. La que está en
  `2.FACTURA-XML` (y en el folio del gestor) trae en la hoja 2 la de la
  HUS461980. Sale del sistema de facturación del hospital.
- **Arreglo en el bot (causa de lo de la HUS462496)**: dentro del folio del
  gestor, una hoja de nota que nombra esta factura y además otra del paquete es
  un documento de esta factura que menciona otra: debe pasar con aviso, como
  pasa la suelta. Solo la hoja que nombra otra factura y no esta debe frenar.
- **El bot se arma de nuevo en resultados** cuando el folio publicado es la
  fuente de la nota: la corrida siguiente lo ve «cambiado» y lo cuenta como
  «lista para armar» aunque en el servidor ya esté igual. Una corrida completa
  más lo pone al día. Falta que no pase.
- **En la página**: HUS466438, la bomba a $138.829; HUS465872, revisar los
  $21.510 del drenaje. Están en la hoja REVISAR del CUADRE.
- Yesid borra las carpetas de lo anterior cuando esté conforme.

#### LO QUE SIGUE

1. Una corrida completa más para que el control diga 36 completas.
2. Cuando llegue la representación gráfica buena de la HUS461890, la misma
   corrida la deja completa.

#### CHANGELOG

- Sin cambios de código. Los detallados se hicieron con los bots que ya estaban
  (`ajustar_detallado_glosas.py`, `dividir_detallado_por_factura.py`,
  `descontar_aceptado_detallado.py`, `excel_a_pdf.py`). Las dos hojas se
  separaron con comandos de una sola vez, que usan las funciones del bot
  (`leer`, `ruta_larga`, `_sin_pisar`, `mirar_pdf`) y comprueban que cada hoja
  quede igual antes de reemplazar nada.
