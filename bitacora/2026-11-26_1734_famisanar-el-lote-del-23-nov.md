### FAMISANAR 23-NOV: DGH devolvió 180 errores, y el archivo bueno (26-11)

**El pedido.** Yesid mandó `FAMISANAR_23_NOV.xlsx`, el OBJECIONES que subió,
el archivo de errores de DGH y `SERVICIOS_FACTURADOS_DGH.xlsx`: «vamos ahora a
trabajar este de famisanar recuerda todo lo que hemos hablado».
- El lote: 54 facturas, 1.707 glosas, $118.953.242.
- El OBJECIONES subido (el del botón, con fecha 23/11) traía 1.676 renglones
  por $116.165.523. No tenía nada llenado a mano: todos sus códigos eran el
  CUPS del export.
- DGH lo devolvió con 180 errores, de 30 facturas: 178 «la cuenta por cobrar
  no tiene asociado el servicio» y 2 «el servicio existe en la cuenta por
  cobrar, pero no se encontraron servicios seleccionables».

**Lo que se encontró:**
1. **La columna del código cambió de nombre.** El export trae «SERVICIOS SGH»
   (con S), un nombre que el lector no conocía. Se fue por el CUPS y escribió
   897011 donde el DGH tiene 897011S1, y 5DSA01 donde tiene 5DSA01S1. Los
   insumos y los medicamentos pasaron, porque su código es el mismo en las dos
   columnas. El botón solo avisaba, y el aviso se perdió entre los demás.
   - Los 2 «no seleccionables» eran las MONITORIAS FETALES de la HUS0000583500,
     también con el código pelado (897011).
2. **El mismo servicio con dos códigos en el DGH.** En la HUS0000580615:
   - la APLICACION DE CRIOPRECIPITADOS está dos veces con 912003S1 y una con
     912005S1. FAMISANAR la glosó seis veces («F3 G3»: mandó cada renglón dos
     veces), y el cruce las puso todas en el 912005S1. La regla de los dobles
     dejaba una;
   - la AMINOTRANSFERASAS está cuatro veces con 903866S1 y una con 903867S1, y
     pasaba lo mismo.
3. **El código que nombra FAMISANAR.** En la HUS0000580254 FAMISANAR glosó
   tres DICLOFENACO con su código U19934768-18, que la factura tiene tres
   veces. El cruce los puso en el 32375-3, porque el nombre se parecía más, y
   la regla de los dobles los sacó.
4. **Dos servicios glosados por más de lo que valen** (DGH los devuelve al
   grabar):
   - la METILPREDNISOLONA de la HUS0000582560: $564.869 con SO0701 sobre
     $538.288 (8 unidades facturadas, 9 glosadas);
   - la sala de yesos de la HUS0000578870: CO0601 por $100.300 y TA0501 por
     $100, sobre $100.300.
5. **La HUS0000583743 no cabe.** FAMISANAR glosó $9.755.080 (la RIZOTOMIA dos
   veces, con CL2301 y CO2301) y la factura entera vale $7.558.661, que es su
   saldo. El archivo la carga completa. Los $2.196.419 de más no caben en
   ningún servicio (DGH-12).

**Lo que se arregló en el motor:**
- **DGH-13:** el lector conoce «SERVICIOS SGH», y el botón se para si el export
  no trae la columna del código, en vez de escribir el CUPS. Por consola sigue
  el aviso.
- **DGH-19, por servicio** (lo propuso Claude). Antes de contar los dobles, lo
  que sobra de un código pasa:
  - al código que nombra la entidad en su texto, si la factura lo tiene con
    renglones libres de ese valor;
  - si no, al mismo servicio con otro código (el mismo nombre en el DGH).

  Lo que sigue sobrando con la misma glosa sale, como el 23-11.
- **DGH-09, el tope por lo facturado** (cómo se hace lo propuso Claude). El
  bot de FAMISANAR lo pone también sin el archivo de errores:
  - lo que pasa lo facturado de un servicio baja, del último renglón hacia
    atrás;
  - un renglón que quedaría en cero sale entero;
  - lo bajado se completa en otro servicio de la factura
    («COMPLETADO POR EL TOPE DEL SERVICIO», en BAJA a REVISAR).
- No se tocó el motor común del cruce (`_cruce_dgh.py`, DGH-17): solo el
  nombre de la columna.
- Con los lotes del 11, 18, 19 y 20-NOV no cambia nada: salen iguales,
  renglón por renglón, con y sin el archivo de errores.

**Lo que se entregó** (en el chat):
- `OBJECIONES_FAMISANAR_23112026.xlsx`, completo para volver a subir (DGH-01):
  54 facturas, 1.681 renglones, $116.302.523, fechas del 26/11/2026 (G-01).
  - VERDE en `verificar_objeciones_dgh` con el export.
  - Ninguno de los 178 códigos que DGH rechazó sigue en el archivo.
  - Con el archivo de errores, el verificador marca la HUS0000583500 por el
    «no seleccionables». Va en el archivo porque ahora lleva el código bueno.
- `CRUCE_FAMISANAR_23112026.xlsx`, con 313 renglones en REVISAR.
- La diferencia con FAMISANAR ($2.650.719) es NO CUADRA:
  - $2.196.419 de la HUS0000583743, que no caben en la factura;
  - $454.300 que FAMISANAR repitió con el mismo código: los CRIOPRECIPITADOS
    y los GLOBULOS ROJOS de la HUS0000580615 ($429.800) y siete soluciones
    salinas ($24.500).

#### PENDIENTE
- El resultado del nuevo cargue en DGH:
  - si la HUS0000583500 vuelve con «no seleccionables», se hace a mano
    (DGH-14);
  - si alguna de las 15 facturas con copago vuelve con «El VALOR OBJECION no
    puede ser mayor…», se arma otra vez con ese archivo en la casilla 3.
- Que Yesid confirme lo que propuso Claude: los dobles por servicio y el tope
  por lo facturado.
- Los renglones que FAMISANAR repitió con el mismo código salen y no se
  completan (DGH-19 del 23-11). Lo de otro código sí se completa (25-11).

#### LO QUE SIGUE
- En el PC de cartera, el arreglo llega solo cuando se fusione el PR. Si se
  necesita ya: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin bots corriendo).

#### CHANGELOG
- `tools/_cruce_dgh.py`: «SERVICIOS SGH» en `COLUMNAS_DGH_SERVICIOS`;
  `leer_servicios_dgh(..., exigir_codigo=)` se para sin la columna del código.
- `app/services/objeciones_dgh_service.py`: el botón lee el export con
  `exigir_codigo=True`.
- `tools/_topes_dgh.py`:
  - `_repartir_entre_hermanos()`, el paso 0 de `aplicar_dobles`;
  - `topar_al_facturado()` y `aviso_del_tope()`;
  - `completar_los_dobles()` completa también lo que bajó el tope (`_por`
    «tope»), con su texto y su aviso.
- `tools/organizar_objeciones_famisanar.py`: `ajustar_lo_que_dgh_no_deja()`
  pone el tope por lo facturado después del copago, y completa lo de los
  dobles y lo del tope.
- `static/index.html`: `objLoQueFaltaDelServicio` no cuenta «COMPLETADO POR EL
  TOPE DEL SERVICIO» como de la regla 3.
- Pruebas: `tests/test_tools/test_famisanar_el_lote_del_23_nov.py` (13,
  nueva). Con el bot de antes fallan 10.
- Registro (`docs/DECISIONES_DEL_AUDITOR.md`): DGH-09, DGH-13 y DGH-19.
