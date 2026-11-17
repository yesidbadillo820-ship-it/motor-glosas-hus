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

#### PENDIENTE

- **HUS462496 y HUS462678**: su folio de la factura trae hojas que nombran otra
  factura del paquete (HUS464255 y HUS465872). Hay que ver hoja por hoja qué
  son, y quitar solo las que no son de la factura.
- **HUS461890**: volver a sacar su PDF de la factura (la hoja 2 es de la
  HUS461980).
- **En la página**: HUS466438, la bomba de infusión a $138.829; HUS465872,
  revisar que los $21.510 aceptados del drenaje (código 21510) no sean el código.
- Saber qué son las hojas que se agregaron a mano a los folios de la factura de
  HUS465452, HUS465590, HUS466139, HUS466438, HUS466660, HUS467077 y HUS468465.
  El bot las tomó dentro de la nota crédito.
- Yesid borra las carpetas de lo anterior cuando esté conforme.

#### LO QUE SIGUE

1. Yesid corre el diagnóstico de las dos facturas (solo lee) y pega lo que sale.
2. Se le dice qué hojas quitar, o se le da el comando que las quita.

#### CHANGELOG

- Sin cambios de código. Los detallados se hicieron con los bots que ya estaban
  (`ajustar_detallado_glosas.py`, `dividir_detallado_por_factura.py`,
  `descontar_aceptado_detallado.py`, `excel_a_pdf.py`).
