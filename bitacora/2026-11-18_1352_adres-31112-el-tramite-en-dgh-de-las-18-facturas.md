### ADRES 31112: el trámite en DGH de las 18 facturas sin aceptado (18-11)

**Lo que pidió Yesid el 18-11-2026.** «necesito sacar ahora el archivo de
objecciones para pasarlo y subirlo a DGH». Subió dos archivos:
- `Document_2.xlsx`: el export de seguimiento de DGH (hoja
  `CRRPSEGUIMIENTORECEPCIONOBJECIO`), con 18 facturas y 140 renglones, todos
  «Confirmado», y las columnas de respuesta vacías;
- `Factura_31112.zip`: el detalle de servicios de DGH de esas mismas 18 facturas.

Es el trámite (la respuesta) de AD-06, no el archivo de OBJECIONES de 16
columnas: las objeciones ya estaban cargadas en DGH desde el 18-09.

**Se entregó** `TRAMITE_DGH_ADRES_31112_18-11-2026.zip`:
- `31112_RECEPCION_TRAMITE_1_PILOTO_HUS461980.xlsx`: el piloto, 1 factura y 1
  renglón. Va primero (G-31);
- `31112_RECEPCION_TRAMITE_2_SIN_EL_PILOTO.xlsx`: las otras 17 facturas, 139
  renglones. Va solo si el piloto sale bien;
- `31112_RECEPCION_TRAMITE.xlsx`: los 140 renglones, lo mismo que los dos juntos;
- el LEEME.

**Las cifras.** Hay 140 de 140 renglones llenos y $25.595.300 objetados. Se
aceptan **$150.244** en un solo renglón (RE9801). Los otros 139 van RE9901, $0:
el motor no acepta nada en estas 18. Se usó el Excel del motor del 17-11, el
mismo de los detallados. AD-07 pide el del mismo día, y así se dejó dicho en el
LEEME.

**Lo que decidió Yesid** (AD-25). La HUS461861 traía, además de la glosa
inicial, una RATIFICADA que metió Johan Daniel Fonce el 13-11 para la nota
crédito de ajuste de la refacturación. Se le preguntó y escogió «Aceptar $150.244
(Recomendado)». Es la diferencia entre la HUS461861 ($1.419.951) y la anulada
HUS312780 ($1.269.707). La observación copia el motivo de la hoja NUEVA - ANTIU y
nombra la nota crédito N° 277403 del 13/11/2026, que cita la respuesta radicada
de la glosa inicial.

**Tres cosas que el bot hacía mal con este paquete.** Las tres se arreglaron,
cada una con pruebas que primero fallaron.
1. **Las columnas.** La plantilla trajo tres columnas de respuesta (AI CODIGO DE
   RESPUESTA, AJ VALOR ACEPTADO, AK OBSERVACION), sin FECHA DE CARGUE. El bot las
   escribía con letras fijas: la fecha quedaba en la columna del código, el
   código en la del valor y el valor en la de la observación. Y `--revisar` lo
   daba por bueno. Ahora cada dato va donde dice su encabezado, y `--revisar`
   caza lo escrito fuera de su columna.
2. **Las «cirugías» que no eran.** Al renglón de DGH sin la causal del ADRES, el
   bot le escribía «Cirugía objetada bajo el código SOAT», como en el 31078. Aquí
   eran 108 sesiones de terapia física de cinco facturas que el ADRES glosó por
   la 2103 del FURIPS, y la ratificada. Ahora solo dice «cirugía» si la
   observación de DGH lo dice. Los renglones de la 2103 traen la respuesta que se
   le dio al ADRES («2103-SE SUBSANA… AJUSTE… PARA LA VALIDACION DEL FURIPS»).
3. **El piloto.** Se agregaron `--solo` y `--sin`. Cada libro sale del mismo
   export, con las filas seguidas y los rangos ajustados.

**Cómo se comprobó.** El bot con `--revisar` dio sin quejas los tres libros.
LibreOffice y openpyxl los abren con sus 37 columnas, las filas seguidas y las
celdas en orden. El piloto más lo que sigue da el completo renglón por renglón.
La tabla del LEEME cuadra con el archivo en las 18 facturas.

**Lo que no está comprobado.** Que DGH reciba la plantilla sin FECHA DE CARGUE.
Eso lo dice el piloto.

**Una prueba que fallaba a veces, y no por este cambio.** La primera verificación
completa salió ROJA por `test_cuando_toca_escribir`, del contador de pantallas.
La prueba miraba justo en el borde del minuto: con el reloj de esa corrida,
(970,83 + 60) − 970,83 da 59,999999999999886 y no 60. Fallaba en uno de cada
cincuenta relojes. Ahora fija ese reloj y mira un segundo después del minuto. La
de antes, con el mismo reloj, falla siempre, y la nueva pasa.

#### PENDIENTE

- **Subir el piloto** (HUS461980) y, si DGH lo recibe bien, el de las 17.
- **HUS461861:** el saldo en DGH ya está en $1.269.707. Si al subir, DGH dice
  que la nota 277403 ya está aplicada, la ratificada va RE9901, $0, y el archivo
  se rehace.
- **Las 19 facturas con aceptado** ($9.308.307 según el motor) no venían en este
  export de DGH. Si también hay que subirles el trámite, falta su export.
- En el zip `Factura_31112`, el archivo `HUS461890.xlsx` trae los datos de la
  HUS461861. Para el trámite no hizo falta.
- Sigue lo de ayer: la corrida de la versión G en el PC y la representación
  gráfica de la HUS461890.

#### LO QUE SIGUE

1. Yesid sube el piloto y dice qué contestó DGH.
2. Con eso, el de las 17, o el arreglo que haga falta.

#### CHANGELOG

- `tools/respuesta_tramites_dgh_adres.py`:
  - `Destino`, `leer_destino()` e `indice_columna()`: las columnas de la
    respuesta, por su encabezado; `escribir()` y `revisar()` las usan, y
    `revisar()` caza lo escrito fuera de ellas y el valor que no es número;
  - `es_cirugia_bajo_soat()` y `primera_linea()`: el paso 4 de `decidir()` ya no
    da por cirugía el renglón sin causal, y trae la respuesta radicada a la glosa
    de la reclamación completa;
  - `recortar()` y las opciones `--solo` y `--sin`: el piloto (G-31); `main()`
    pasa a `_correr()`.
- `tests/test_tools/test_respuesta_tramites_dgh_adres.py`: 13 pruebas nuevas en
  `TestLaPlantillaSinFechaDeCargue`, `TestElRenglonSinCausalNoEsUnaCirugia` y
  `TestElPilotoDeUnaFactura`.
- `tools/README_respuesta_tramites_dgh_adres.md` y
  `tools/RESPUESTA TRAMITES DGH ADRES.cmd`.
- `docs/DECISIONES_DEL_AUDITOR.md`: AD-25.
- `tests/test_services/test_uso_pantallas.py`: `test_cuando_toca_escribir` fija
  el reloj y mira un segundo después del minuto, no en el borde.
