### SIIFA — el ISABU entra como quinta IPS de los bots (24-11)

**Lo que pidió el auditor:** «tenemos un nuevo cliente y necesito mirar que
tiene pendiente es del isabu».

**Lo que se hizo.** Los bots de SIIFA solo conocían 4 IPS (HUS, Socorro, Girón
y Guane). Con cualquier otra contestan «No conozco la IPS», y la guarda de
identidad compara el NIT del usuario de SIIFA con el del perfil antes de bajar
o escribir nada. Por eso se agregó el ISABU como perfil nuevo:
- **Datos:** clave `ISABU` y NIT **800084206**. Lo dicen igual dos fuentes: el
  REPS (datos.gov.co, corte 12-03-2026) y la ficha de la Suite Cartera
  (`tools/suite_cartera_hus/config/entidades.json`).
- **Razón social:** la del REPS, «EMPRESA SOCIAL DEL ESTADO INSTITUTO DE SALUD
  DE BUCARAMANGA». Falta confirmarla con la columna `razon_social_emisor` de su
  primer informe de SIIFA, que es la que ve la EPS.
- **Carpeta:** `D:\USUARIO CARTERA\Documents\SIIFA\ISABU`.
- **El bot de doble clic** `CARGAR_SIIFA.cmd` trae la opción [5] ISABU.
- **Prueba nueva:** toda IPS que esté en `siifa_perfiles.py` tiene que salir en
  el menú del bot. Se comprobó que falla con el menú de antes, el que no tenía
  el ISABU.
- **Guías:** la tabla de IPS de `docs/CONTEXTO_SIIFA.md` y la de
  `tools/README_siifa.md` ya traen el ISABU.

Se le dieron al auditor los comandos de lo que sigue. Las claves de SIIFA del
ISABU las pone él en su PC (`setx SIIFA_USER_ISABU` y
`setx SIIFA_PASSWORD_ISABU`); nunca pasan por el chat ni por el repositorio.

**El primer informe (24-11, 12:13 a 13:08).** El PR #1268 se fusionó y el PC
tomó el cambio. El auditor guardó las claves del ISABU, y el ingreso a SIIFA
salió bien. Lo que mostró:
- **SIIFA dice que el ISABU tiene 54.586 seguimientos sin responder.** Es su
  propio conteo, en la primera página de la consulta completa
  (`--sin-respuesta`, 5.459 páginas de a 10).
- **Todos se formularon en 2026:** los 12 meses de 2025 salieron vacíos, y
  enero de 2026 tiene 1.188. El filtro de fechas del informe cuenta desde la
  formulación.
- **A ese paso no termina:**
  - La consulta completa se cortó a los pocos minutos. En las primeras páginas
    iba a 5 a 15 segundos por página de 10.
  - El bot pasó entonces a bajar mes por mes, y con filtro de fechas SIIFA
    tardó unos 55 segundos por consulta, aun en los meses vacíos. El límite de
    espera del bot es de 60 segundos, así que hubo muchas fallas por tiempo.
  - Cuando se le cae un mes, lo parte en dos y bota lo que ya llevaba de ese
    mes: perdió 230 registros de enero.
  - A ese ritmo, los 54.586 tardarían unas 90 horas.
- **Se le dijo que lo parara con Ctrl+C.** El bot guarda lo bajado aparte,
  como informe incompleto, sin pisar nada. Otra forma de bajarlo, sin tocar el
  código, la propuso Claude:
  - por tipo, primero devoluciones y después glosas;
  - sin fechas, con tandas de 100;
  - lo grande, de noche, cuando SIIFA contesta mejor según el propio bot.

  Que `--tipo` filtre de verdad en SIIFA no está comprobado. La primera
  página lo muestra: si vuelve a decir 54.586, no filtró.

  **Resultado (15:05):** `--tipo` sí filtra. SIIFA da **51.983 devoluciones
  sin responder** (520 páginas de a 100). Las glosas serían, por resta, unas
  2.603; falta confirmarlo con su propio informe. Sin fechas y de a 100, cada
  página tardó entre 16 y 18 segundos. Con fechas y de a 10 se tardaba 45 a 60
  segundos por página. A ese ritmo, las devoluciones son unas 2 horas y media,
  y las glosas, unos 10 minutos.

  **Las devoluciones terminaron a las 21:47 del 24-11, completas:**
  `PENDIENTES_DEV_24NOV.xlsx`, con 51.983 filas. El bot comparó el total con el
  de SIIFA: «SIIFA dice que hay 51983 seguimientos; el informe trae 51983».
  - En algún momento de la tarde la consulta completa se cortó y el bot pasó
    a mes por mes. De noche SIIFA contestaba mucho más rápido: unos 15
    segundos por página de 100.
  - Lo ya bajado se volvió a bajar: se quitaron 42.500 repetidos. Es la falla
    anotada abajo: el bot no retoma donde iba.
  - Por formulación, en lo que mostró la pantalla: mayo, 2.349; junio, 29;
    julio, 110; agosto, 75; septiembre, 29; octubre, 5; noviembre, 16. Por
    resta, unas 49.370 son de enero a abril.
- **Las ratificadas se dejan para después.** El informe desde enero bajaría
  otra vez los 54.586. Antes hay que ver cuántos tienen respuesta: el
  diagnóstico da el total del ISABU, y a ese total se le restan los 54.586.

**El Excel del ISABU (25-11).** El auditor subió `PENDIENTES_DEV_24NOV.xlsx` y
`PENDIENTES_GLOSA_24NOV.xlsx` y pidió: «vamos a unir la informacion en un solo
excel». Lo que mostraron:
- **Las glosas son 2.603 en SIIFA.** Confirma la resta del 24-11.
- **SIIFA trae lo mismo muchas veces, cada vez con su propio ID:**
  - devoluciones: 51.983 registros, que son **597 devoluciones distintas en
    560 facturas**, por $115.025.039 (el valor de cada factura una vez). Hay
    devoluciones repetidas hasta 170 veces; casi todas son de SANITAS, subidas
    otra vez en 49 días distintos, sobre todo en junio;
  - glosas: 2.603 registros, que son 1.777 distintas;
  - se tuvieron por iguales las que coinciden en tipo, EPS, factura, causal,
    valor con centavos y texto de la EPS, sin contar mayúsculas ni espacios.
    La fecha de formulación de cada grupo es una sola.
- **El valor de las glosas va de $404.365.162, sin repetir, a $464.549.784,
  contando los repetidos.** Algunos repetidos del mismo día pueden ser ítems
  distintos de la factura con igual valor y texto, y SIIFA no trae el servicio
  para distinguirlos. De los 542 grupos de glosas con repetidos, 378 se
  subieron en días distintos y 164 solo el mismo día.
- **Todo está vencido contando desde la formulación.** Las devoluciones se
  volvieron a subir hasta el 22-11; contado desde esa última vez, vencen el
  27-11.
- **La EPS ya marcó algunas en alguno de sus registros:** levantadas, 40
  glosas y 163 devoluciones; reiteradas, 37 glosas y 46 devoluciones.
- **El ID de las devoluciones viene en `id_seguimiento_factura_glosa`**, y
  `id_seguimiento_factura_devolucion` llega vacío. No estorba: el bot de
  cargue usa ese mismo ID para responder una devolución.
- **La razón social en SIIFA es «INSTITUTO DE SALUD DE BUCARAMANGA E.S.E.
  ISABU»,** no la del REPS. Se corrigió el perfil (ver CHANGELOG).

**Lo que se entregó:** `SIIFA_PENDIENTE_ISABU_25NOV.xlsx`, fuera del
repositorio, con tres hojas:
- RESUMEN: lo que hay, por EPS, las causales que más se repiten, por mes y
  cómo responder;
- POR_RESPONDER: 2.374 filas, una por cada glosa o devolución distinta, con el
  motivo de la EPS, cuántas veces está en SIIFA, lo que ya dijo la EPS y las
  tres columnas amarillas para responder;
- REGISTROS_SIIFA: los 54.586 registros, cada uno con su ID y unido a su fila
  por el N.º.

**Revisión independiente del Excel (25-11).** Un script aparte, que no usa el
que armó el archivo, lo recalculó todo desde los dos informes de SIIFA:
- cada ID está una vez;
- cada renglón coincide con su registro;
- las filas, las veces y las fechas cuadran;
- los totales del resumen salen de los informes.

La primera versión ya se le había enviado al auditor, y la revisión le
encontró dos fallas:
- **Recortaba los centavos.** 89 glosas los traen; eran $38 en total. Pasa
  también en la hoja RESUMEN de `siifa_reporte_seguimientos.py`, que da
  $464.549.746 para las glosas, cuando la suma exacta es $464.549.784.
- **Partía en dos filas una misma glosa:** la de la factura ISFE7186964
  (TA0201, $34.241), cuyo texto la EPS subió con otras mayúsculas o espacios.

Se corrigieron las dos y se le envió la segunda versión, que pasó la revisión
completa sin problemas: 1.777 glosas y 597 devoluciones, 2.374 por responder,
$519.390.201 sin repetir.

**El diagnóstico del ISABU (25-11, 10:01):** «el hospital tiene 54587 registros», y
54.586 estaban sin respuesta el 24-11. **En SIIFA el ISABU no ha respondido nada,
o a lo sumo un registro** (la diferencia puede ser uno que llegó después). Sin
respuesta no hay ratificadas que bajar. Lo más cercano son las 37 glosas y las 46
devoluciones que la EPS ya marcó como reiteradas en alguno de sus registros, y esas
ya están en el Excel. Que el ISABU les haya respondido por fuera de SIIFA es una
suposición, sin comprobar.

#### PENDIENTE
- Que el ISABU llene POR_RESPONDER. Al cargar, cada respuesta va a todos sus
  registros: son 54.586 respuestas a SIIFA, que línea por línea toman horas.
  Antes de un cargue así, mirar la puerta `Respuesta/Masivo` de las
  devoluciones, que existe y nunca se ha usado, y correr un piloto. Tampoco se
  sabe si responder un registro cierra sus repetidos.
- Arreglar de raíz el paso a «mes por mes». Con las devoluciones volvió a
  pasar y bajó dos veces 42.500 registros. Hay que lograr tres cosas:
  - que una falla por tiempo achique la tanda en vez de pasar a meses;
  - que no bote lo ya bajado de un mes que se parte;
  - que se pueda retomar donde quedó.
- El correo y la dirección del ISABU, para la frase de contacto de sus
  respuestas. Hoy el campo `contacto` va vacío, como en las otras clínicas.
- La hoja RESUMEN de `siifa_reporte_seguimientos.py` recorta los centavos del
  valor: en las glosas del ISABU da $38 menos. Es poco, pero esa cifra se le
  muestra al auditor.

#### LO QUE SIGUE
- Con el primer informe, sacar lo pendiente del ISABU por EPS y por
  vencimiento, en el mismo formato de las otras IPS: un Excel con el motivo de
  la EPS y las columnas para responder.

#### CHANGELOG
- `tools/siifa_perfiles.py`: perfil `ISABU` (NIT 800084206). En la
  documentación, «CUATRO prestadores» pasa a «CINCO».
- `tools/CARGAR_SIIFA.cmd`: opción [5] ISABU, con los finales de línea CRLF de
  siempre.
- `tests/test_tools/test_siifa_perfiles.py`: el ISABU en el conjunto de IPS y
  con su NIT. Entra también en las dos pruebas que impiden que la respuesta o
  la subsanación de otra IPS diga que la firma el HUS.
- `tests/test_tools/test_cargar_siifa_cmd.py`: nueva
  `test_el_menu_ofrece_todas_las_ips_configuradas`.
- `docs/CONTEXTO_SIIFA.md` y `tools/README_siifa.md`: la tabla con el ISABU.
- 25-11: `tools/siifa_perfiles.py`, `nombre_legal` del ISABU = «INSTITUTO DE
  SALUD DE BUCARAMANGA E.S.E. ISABU», la razón social que trae SIIFA. Antes
  tenía la del REPS. Su prueba en `test_siifa_perfiles.py`.
