### SIIFA: el cargue se retoma solo, no repite lo ya subido y no pisa el reporte (07-12)

Yesid: «Haz esta tarea aquí: "Arreglar la reanudación del cargue de SIIFA"».
El defecto apareció preparando el cargue de las 51.983 devoluciones del ISABU:
si el cargue se cortaba y había que relanzarlo, el bot podía mandar otra vez
respuestas que ya estaban en SIIFA, y podía borrar el reporte de lo cargado.

**Tres casos reales lo muestran:**
- **ISABU, 07-12-2026.** El reporte del cargue de glosas trae 1.532 renglones:
  1.531 `OK` y la del piloto como `YA_OK_PREVIO`, que quiere decir «no se
  mandó porque ya estaba cargada». Con ese mismo reporte:
  - el bot de cargue habría saltado 1.531 y mandado otra vez la del piloto;
  - el verificador habría comprobado 1.531 y dejado la del piloto sin
    constancia;
  - el informe y el corrector sí contaban las 1.532.
- **Socorro, 18-09-2026.** En el reintento, la glosa del piloto (DHMB1187595)
  salió con «ya tiene un registro previo». Es lo mismo de arriba. Muy
  probable, sin el registro de ese día para confirmarlo.
- **Socorro, 18 y 19-08-2026**, 48.766 respuestas: «una corrida interrumpida
  pisó el reporte del cargue grande y el informe solo veía 1.271 filas».

**Lo que hace ahora el bot (`tools/responder_glosas_siifa.py`):**
- **Lo que una corrida ya saltó, la siguiente también lo salta.** Antes solo
  saltaba lo que decía `OK`.
- **Cada respuesta queda anotada en el reporte apenas sube.** Antes el bot
  escribía por bloques: con cerrar la ventana, lo último que había subido no
  quedaba anotado. Se probó matando el programa a la mitad: con dos
  respuestas ya cargadas, el reporte quedaba en blanco.
- **Nunca borra un reporte.** Si ya hay uno con ese nombre, lo guarda al lado
  con `_anterior_` y la fecha y la hora, por ejemplo
  `reporte_GLOSAS_anterior_20261207_101253.csv`.
- **Si se corta, se lanza otra vez el mismo comando y sigue donde quedó.** Lo
  que el reporte anterior traía cargado no se manda otra vez. Solo lo hace
  cuando es seguro:
  - tiene que ser el mismo archivo, con las filas en el mismo orden. Si el
    reporte es de otro lote, lo guarda y sigue normal. Si trae respuestas de
    este archivo pero las filas ya no van igual, no adivina: avisa y dice con
    qué `--saltar-csv` relanzar;
  - en la subsanación no se salta solo. Una subsanación responde las mismas
    glosas que ya tienen respuesta, y el reporte que había puede ser el de
    esas respuestas: saltarlas dejaría la subsanación sin mandar, con el plazo
    de 7 días hábiles corriendo. Ahí guarda el reporte, avisa y dice cómo
    relanzar.
- **No toca un archivo que no es un reporte.** Con la ruta del Excel de cargue
  escrita por error en `--reporte`, el bot lo dejaba en blanco. Ahora se
  detiene antes de mandar nada.
- **Un `--saltar-csv` que no entiende detiene el cargue.** Un reporte guardado
  desde Excel puede quedar separado por punto y coma: el bot no encontraba la
  columna, no saltaba nada y lo mandaba todo otra vez, sin avisar. Lo mismo si
  el archivo no existe: lo dice antes de mandar nada.
- **Sirve con lo que dejó el bot de antes:** un reporte cortado a media línea
  sirve para seguir, y uno de cero bytes no estorba.

**El verificador (`tools/siifa_verificar_cargue.py`)** ahora también comprueba
lo que venía cargado de una corrida anterior, como la glosa del piloto.

**El doble clic (`tools/CARGAR_SIIFA.cmd`) no se tocó.** Sus opciones 4, 5 y 6
usan siempre los mismos nombres de reporte: al escogerlas otra vez, ahora
siguen donde quedaron en vez de pisar el reporte.

**Cómo se comprobó:**
- 25 pruebas nuevas. Corren el bot entero, como lo lanza el auditor, contra un
  SIIFA de mentira que rechaza lo que le mandan dos veces. Con el bot de antes
  fallaban; ahora pasan.
- Una de ellas mata el programa a la mitad, en otro proceso, sin dejarlo
  cerrar el archivo. Es lo más parecido a cerrar la ventana.
- Se rompió el arreglo a propósito de 21 maneras, de a una, en una copia
  aparte. Alguna prueba notó cada una.
- Ensayo con el reporte real y el archivo real del ISABU, contra el SIIFA de
  mentira:
  - los cuatro que leen el reporte cuentan ahora las mismas 1.532;
  - al lanzar otra vez el mismo comando no se mandó ninguna de las 1.532, y el
    reporte anterior quedó guardado, idéntico al original;
  - la hoja POR_APROBAR, que trae otros números, mandó las 953.
- **El control completo (`bash scripts/verificar.sh`) dio VERDE** sobre el
  commit `2f11d343`, que ya trae la rama principal de hoy: 38.005 pruebas
  pasaron y 222 se saltaron, en 21 minutos.
- **En GitHub, las 8 comprobaciones del PR #1439 salieron en rojo sin correr.**
  Cada una dura 3 segundos y trae la nota «The job was not started because
  recent account payments have failed or your spending limit needs to be
  increased». La rama principal está igual en su último commit. Se dejó dicho
  una vez en el PR.

**Lo que no se probó, o no cubre:**
- **No se ha probado en el PC de cartera, con SIIFA de verdad.** Las pruebas
  corrieron en Linux. Lo de Windows (un reporte abierto en Excel no se deja
  mover) está simulado.
- **En un apagón** pueden faltar en el reporte las respuestas de los últimos
  segundos, que Windows no alcanzó a pasar al disco. Al relanzar se mandan
  otra vez y SIIFA las rechaza con «ya tiene un registro previo», sin daño.
- **Si se corta dos veces seguidas en pocos segundos,** mientras el bot vuelve
  a anotar lo ya cargado, parte se puede mandar otra vez. SIIFA lo rechaza, y
  el primer reporte sigue guardado.

**El PR #1439 lo fusionó Yesid el mismo 07-12, a las 11:06.** El PC de
cartera se actualiza solo. Los cargues que ya estaban corriendo siguen con el
bot de antes hasta terminar; lo que se lance después usa el nuevo. Lo que se
le había indicado para una hoja que se corte sigue sirviendo con los dos:
relanzar con un nombre de reporte nuevo y un `--saltar-csv` por cada reporte
anterior de esa hoja.

#### PENDIENTE
- Probarlo de verdad en el PC, ya fusionado: cortar un cargue con Ctrl+C,
  lanzar otra vez el mismo comando y ver que sigue donde quedó y que aparece
  el `_anterior_`.
- La opción 9 del doble clic verifica las glosas solo con
  `reporte_GLOSAS.csv`. Lo que se arregló en un reintento
  (`reporte_GLOSAS_2.csv`) no entra en esa verificación. Ya era así.
- Las respuestas que SIIFA recibió pero contestó tarde salen como `ERROR` por
  tiempo de espera. Al relanzar salen otra vez como `ERROR`, ahora con «ya
  tiene un registro previo», aunque están cargadas. El informe del cargue ya
  las cuenta como registradas; el bot de cargue todavía no las distingue.

#### LO QUE SIGUE
- El resultado del cargue de las devoluciones del ISABU.

#### CHANGELOG
- `tools/responder_glosas_siifa.py`:
  - `ESTADOS_TERMINALES` incluye `YA_OK_PREVIO`;
  - `renglones_del_reporte()` exige las columnas `estado` e
    `id_seguimiento_factura_glosa` (`NoEsReporte` si no las trae o no se deja
    leer); `ids_cargados()` e `ids_ya_procesados()` leen por ahí;
  - `retomar_reporte()` guarda aparte el reporte que ya había y decide si se
    salta lo que traía (`_es_este_mismo_cargue()`, `_nombre_para_guardar()`);
  - el reporte se abre con `buffering=1`, para que cada renglón baje al
    archivo al escribirse;
  - el detalle de lo saltado dice «ya estaba cargada en una corrida anterior»;
  - `main()` detiene el cargue con un mensaje claro si un `--saltar-csv` no
    existe o no es un reporte.
- `tools/siifa_verificar_cargue.py`: `ids_del_reporte()` cuenta `OK` y
  `YA_OK_PREVIO`.
- Pruebas: 24 en `tests/test_tools/test_responder_glosas_siifa.py` y 1 en
  `tests/test_tools/test_siifa_verificar_cargue.py`.
- Guías: `docs/CARGUE_SIIFA_PASO_A_PASO.md` (pasos 4 y 6),
  `tools/README_siifa.md` (paso 5 y tabla de estados) y
  `docs/CONTEXTO_SIIFA.md` (sección 5).
