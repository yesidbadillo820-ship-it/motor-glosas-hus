### SIIFA: lo pendiente por responder y lo ratificado, un Excel por entidad (09-12)

**Lo que pidió el auditor:** «hazme los informes en excel de lo que esta
pendiente por dar respuesta y las ratificadas para mandarlas a las 5 entidades
que tenemos». Subió un zip con lo que bajó ese día: lo sin responder de
Socorro, Girón, Guane y el ISABU, y el informe completo y las ratificadas de
Girón y Guane.

**Lo que mostró SIIFA el 09-12.** No hay ninguna glosa sin responder; todo son
devoluciones.

| Entidad | Registros | Facturas | Valor | Ratificadas |
|---|---|---|---|---|
| Socorro | 211 | 208 | $96.824.924 | Sin revisar |
| Girón | 42 | 21 | $4.691.111 | Ninguna |
| Guane | 83 | 58 | $6.594.147 | 4 glosas ($11.227) |
| ISABU | 384 | 187 | $122.012.823 | Sin revisar |

- **Socorro bajó de 308 a 211.** De las 299 que SANITAS subió el 22-11
  quedan 106, y siguen las 9 viejas. Las otras 193 ya tienen respuesta, y no
  se cargaron desde este chat. Llegaron 96 nuevas después del 25-11, 82 de
  ellas el 08-12. Son 195 de SANITAS, 14 de MUTUAL SER y 2 de SURA.
- **Girón subió de 3 a 42.** Siguen las 3 de SANITAS del 22-11 y llegaron 39:
  38 de MUTUAL SER y 1 de EPS SURA.
- **Guane subió de 40 a 83.** Siguen las 40 del 22-11 y llegaron 43: 42 de
  MUTUAL SER y 1 de SANITAS.
  - **Tiene 4 glosas ratificadas por subsanar:** las de la factura GUAN29664
    de EPS SURA, por $11.227. Se respondieron con RE9602 el 24-09-2026.
- **Girón no tiene nada por subsanar:** 89 glosas levantadas y 5 ya
  subsanadas.
- **ISABU: las 380 nuevas del 07-12 no se cargaron.** De las 384 pendientes,
  379 son de ese archivo; solo entró el piloto. Las otras 5 llegaron el 07 y
  el 08-12 (4 de SANITAS y 1 de MUTUAL SER).
  - Las tres hojas pequeñas sí entraron completas: de los 51.983 registros
    del 24-11 no queda ninguno pendiente.
  - **Hoy el ISABU tiene 54.587 respuestas en SIIFA, no 54.966.** El Word, el
    Excel resumido y la cuenta de cobro dicen 54.966, por lo que el auditor
    había dicho el 07-12. Con cargar las 379 quedan en 54.966. Se le dijo, y
    se le dio otra vez el comando.

**Lo que se entregó:** `SIIFA_PENDIENTE_<ENTIDAD>_09DIC.xlsx` de Socorro,
Girón, Guane y el ISABU, con el formato del 24-11. No van al repositorio;
quedan en la carpeta de trabajo del chat. Cada uno trae cuatro hojas:
- **RESUMEN:** lo pendiente por EPS, lo ratificado y cómo responder (los
  códigos de SIIFA, el límite de 1.500 caracteres y los plazos).
- **POR_RESPONDER:** un renglón por cada devolución distinta, con la causal,
  lo que escribió la EPS, las fechas, el plazo y tres columnas amarillas para
  el código, el texto y la fecha.
- **RATIFICADAS:** lo que la EPS reiteró y falta subsanar.
- **REGISTROS_SIIFA:** los números de seguimiento de cada registro. La misma
  devolución está varias veces en SIIFA, y con esta hoja la respuesta se
  carga en todos, aunque el chat ya no tenga los archivos.

**Lo que falta para las 5 entidades:**
- **El HUS completo:** no venía en el zip. Se le dieron los comandos.
- **Las ratificadas de Socorro y del ISABU:** falta su informe completo.
  - En el Excel de Socorro la hoja dice que está sin revisar.
  - En el del ISABU va una lista provisional, sacada del informe del 24-11:
    37 glosas y 46 devoluciones que la EPS ya había reiterado, con la
    respuesta que se cargó el 07-12. Va marcada como por confirmar.

**Se corrigió un comando.** En la mañana se le había pasado la bajada
completa de Socorro para las ratificadas. Por OT-14, Socorro se baja por
fecha: se le dio el comando por fecha, y para el ISABU solo las glosas, que
es lo que se puede subsanar en SIIFA.

**Cómo se comprobó.** Un script aparte volvió a leer cada Excel y lo comparó
con el informe de SIIFA:
- los números de seguimiento son los mismos, sin repetir ni faltar;
- los registros, las facturas y el valor dan lo mismo que la hoja RESUMEN de
  SIIFA en las cuatro entidades;
- las columnas amarillas van vacías y el texto de la EPS va sin la marca
  «_x000D_».

Los plazos y las etapas salen de `tools/siifa_estado_tramite.py`, el valor de
`siifa_novedades.valor_total` y el grupo de cada respuesta de
`tools/siifa_preparar_respuestas.py`.

**Se rehicieron con la presentación del bot (09-12).** El auditor mostró la
hoja RESUMEN de su `RATIFICADAS_SOCORRO_09DIC.xlsx` y la de su
`PENDIENTES_SOCORRO_09DIC.xlsx`, y pidió: «pero que salgan asi con estos
datos porque asi no se ven bien». Los cuatro Excel se volvieron a sacar, con
el mismo nombre:
- **La hoja RESUMEN son esas dos tablas, tal cual:** por etapa (Etapa, Le toca
  a, Ítems, Facturas, Valor, Con plazo vencido) y por EPS (EPS, Tipo,
  Renglones, Facturas, Sin respuesta, Valor). Con el encabezado azul del bot,
  sin bordes ni celdas combinadas.
- Las cifras salen de las mismas funciones del bot. Se compararon celda por
  celda con sus archivos: la tabla por EPS es idéntica en las cuatro, y la
  tabla por etapa es idéntica en Girón y Guane.
- **POR_RESPONDER ahora lleva un renglón por registro de SIIFA,** con su
  número de seguimiento, como las hojas del bot. Si una devolución está
  varias veces, basta llenar una copia.
- Las instrucciones pasaron a una hoja aparte, COMO_RESPONDER. Ya no va la
  hoja REGISTROS_SIIFA: los números están en POR_RESPONDER.
- **Socorro tiene 4 devoluciones reiteradas, por $5.386.612.** El dato sale de
  la pantalla del auditor: 215 ítems, 212 facturas y $102.211.536 en total. El
  detalle de esas 4 no está en el Excel, porque su `RATIFICADAS_SOCORRO` no
  ha llegado al chat. Se le pidió.

#### PENDIENTE
- ISABU: cargar las 379 que no entraron el 07-12, y responder las 5 nuevas.
- El HUS: sus pendientes y sus ratificadas, para armar su Excel.
- Socorro: el archivo `RATIFICADAS_SOCORRO_09DIC.xlsx`, para poner el detalle
  de sus 4 devoluciones reiteradas.
- ISABU: el informe de sus glosas, para confirmar las ratificadas.
- Guane: la subsanación de las 4 glosas de GUAN29664.
- Que las entidades devuelvan su Excel lleno, y armar el cargue de cada una.
- Pasar a una herramienta del repositorio, con sus pruebas, el armado de este
  Excel por entidad. Hoy vive en la carpeta de trabajo del chat, y el del
  24-11 ya se perdió una vez.

#### LO QUE SIGUE
- Con el Excel lleno de cada entidad: repartir cada respuesta a todos sus
  registros, revisar el archivo y correr el piloto.
