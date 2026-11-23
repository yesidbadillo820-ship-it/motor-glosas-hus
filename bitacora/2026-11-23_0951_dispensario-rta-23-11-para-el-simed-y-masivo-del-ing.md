### Dispensario: lote DISPENSARIO_RTA_23112026 para el SIMED y el masivo del Ing. (23-11)

**Qué llegó.** Yesid subió `ENTREGA_GLOSAS_YESID.xlsx` y los trámites que ya
hicieron las médicas en 4 facturas (export `CRRPTRAMITEOBJECION`). Pidió cuatro
cosas:
1. la respuesta de cada glosa;
2. el Excel del trámite de objeción para que el Ing. lo suba masivo a DGH;
3. los comandos para subirlas al SIMED con su evidencia, para el GI;
4. sacar del masivo las facturas que las médicas contestaron, total o
   parcialmente: «esas toca manualmente».

**Cómo es el lote.**
- La entrega la hizo Cartera el 11-11. Trae Hoja1 (el control de Cartera) y
  detallado (el export de SEGUIMIENTO del DGH, 34 columnas, con el Oid).
- 58 facturas, 148 glosas y **$27.826.655**. Cuadra al peso entre las dos
  hojas.
- Son del Dispensario y las glosas son del 04 y el 05-11. **Vencen el 24-11
  (55 facturas) y el 25-11 (3)**.
- Códigos:
  - TA0801 (72), TA0201 (34) y TA0101 (13);
  - TA5801 (6), TA5701 (4), FA2301 (3), CL0101 (3) y CL0201 (3);
  - SO4201, TA2301, TA0601 y TA0301 (2 cada uno), FA0201 y CL0801 (1 cada
    uno).
- La mayoría de las tarifas dicen «SE RECONOCE SEGÚN ACTA DE RECONOCIMIENTO
  DEL GASTO A TARIFAS DEL CONTRATO 440 PARA ATENCIONES SIN RESPALDO
  PRESUPUESTAL». Otras dicen «EXCEDE VALOR PACTADO EN CONTRATO VF 440 DE 2025
  EL CUAL SE ENCUENTRA VIGENTE». Son servicios de septiembre y octubre, así
  que los escritos no nombran el contrato (DS-09).

**Las 4 de las médicas** (usuario LPDC). Todas las CL del lote están en ellas.
- Contestadas completas, con el trámite confirmado:
  - HUS0000580939: 3 CL0201, RE9901;
  - HUS0000568489: FA0201 y CL0801, RE9901.
- A medias, «Registrado» sin confirmar:
  - HUS0000574667: contestaron solo la CL0101 y aceptan $852.962; faltan 14
    conceptos de tarifas;
  - HUS0000574679: contestaron las 2 FA2301 y las 2 CL0101 y aceptan
    $426.481; faltan 2 TA0101.

Se anotó como DS-28 con su frase. Lo propuso Claude y se le avisa por P-171:
- las completas suben al SIMED con el texto de la médica (DS-27);
- las parciales esperan a que el trámite se complete y se confirme, y a la
  nota de lo aceptado;
- los 16 textos que faltan van en la hoja PARA DGH A MANO.

**Las respuestas.** Salieron de `gen_lote.py`, sin el contrato. Se revisó cada
tipo contra lo que dice la glosa, y se arreglaron tres cosas:
- **«CONTRATO VF 440».** El generador ya reconocía «CONTRATO 440» como valor
  de otro documento, pero no esta forma. Ahora sí: 127 escritos de tarifas
  contestan que un valor tomado de otro documento no desconoce la tarifa del
  año. Es un arreglo del generador, con su prueba.
- **Los trocares «reutilizables»** (HUS0000576393, $1.095.599). La entidad
  reconoce «la tercera parte». Ahora se contesta que la objeción no prueba que
  sean reutilizables ni dice de dónde sale esa parte. No se afirma que sean de
  un solo uso, porque nadie lo cotejó. También es un arreglo del generador,
  con su prueba.
- **El bloqueo de la HUS0000572961** (FA2301, $2.062.104).
  - El generador lo mandaba a la plantilla de tarifas, porque el encabezado
    del concepto en el DGH dice «PRESENTAN DIFERENCIAS».
  - La glosa pide aclarar el código: se facturó 053103H BLOQUEO PLEXO
    LUMBOSACRO, y según la entidad la HC describe el nervio supraescapular.
  - Se escribió un texto solo para este lote. Dice que la objeción reconoce
    que el procedimiento se hizo, y que el concepto FA2301 es de cantidades.
    No niega lo que dice la HC.
  - Queda en la hoja CONFRONTAR CON LA HC. Si el código está errado, decide
    Yesid (DS-05).
  - La causa en el generador quedó propuesta como tarea aparte.

Además:
- La HUS0000574679 (parcial) trae 2 TA0101 con «mediana complejidad» y «en
  contrato tenemos un valor de 398.580». Se les agregó la respuesta a las dos
  cosas, solo en este lote.
- **Extemporáneas:** la HUS0000561967 (27 días hábiles) y la HUS0000562421
  (26), radicadas el 24 y el 25-09 y glosadas el 04-11.
  - Van con RE9502 y el texto fijo, como hace el motor al importar la
    recepción, y como CO-04 en COOSALUD.
  - Que eso valga para el Dispensario quedó preguntado en P-239.
  - Las dos tienen la «S» de devolución, y van como glosa (PN-73).
- Las 2 SO4201 de insumos FMQ van con la plantilla de lista de precios, como
  el 26-10, y quedan en PARA CONFIRMAR. El texto del 17-09 avisa que la
  Res. 1885 de 2024 (2.8.8) sí exige la lista. Falta el acto de Costos (P-24).
- Los textos de las médicas van tal cual, sin el «_x000d_».

**El paquete** (`DISPENSARIO_RTA_23112026.zip`). Se armó en el chat y no está
en el repositorio, porque trae datos reales.
- `RESPUESTAS_DISPENSARIO_RTA_23112026.xlsx`, para el robot del SIMED:
  - 56 facturas, 127 objeciones y $8.679.242, todo aceptado en 0;
  - 120 con RE9901, 2 con RE9502 y 5 con el texto de las médicas;
  - hojas CONFRONTAR CON LA HC, PARA CONFIRMAR, CONTROL (las 148) y RESUMEN.
- `RESPUESTAS_DISPENSARIO_RTA_23112026_PARCIALES.xlsx`: las 2 parciales, con
  21 objeciones, $19.147.413 objetados y $1.279.443 aceptados. Trae la hoja
  PARA DGH A MANO, con los 16 textos, su Oid y el trámite.
- `MASIVO DISPENSARIO 23112026.xlsx`, para el Ing. Nelson:
  - la hoja `CRRPSEGUIMIENTORECEPCIONOBJECIO`, con las 34 columnas tal cual y
    las 4 del cargue;
  - 54 facturas, 122 conceptos y $8.184.887;
  - RE9901 en 120 y RE9502 en 2, todo aceptado en 0, y FECHA DE CARGUE
    23/11/2026;
  - se armó con las funciones de `masivo_tramites_dgh.py`, y su comprobación
    dio limpio;
  - va con el correo.
- El LEEME, con los comandos:
  - desempacar;
  - el piloto con la HUS0000570228 ($4.526) y `--todas --sin-soportes`;
  - la segunda pasada;
  - el PDF de evidencias, y el de GI, que pide el número al correrlo;
  - lo de las parciales;
  - el correo.
- El lector del robot del SIMED leyó:
  - el principal: 56 facturas, 127 objeciones y $8.679.242;
  - el de parciales: 2 facturas, 21 objeciones, $19.147.413 objetados y
    $1.279.443 aceptados.

  En los dos, la numeración va de 1 a N, no hay textos vacíos ni con «x000» y
  el más largo tiene 2.064 caracteres.

**El GI y lo que siguió (23-11, tarde).**
- Yesid dio el GI: «el GI es GI-33-5738-2026». Va tal cual (DS-20).
- Se le dio el comando que arma la carpeta del GI, como en DS-21:
  - `D:\USUARIO CARTERA\Documents\GI-33-5738-2026\SOPORTES\`, con los
    pantallazos de cierre de las facturas del reporte del robot;
  - el PDF `GI-33-5738-2026.pdf`, con carátula y el GI al pie de cada hoja.
- No se le dio `armar_gi_notificacion.py`. Ese bot le pone el GI a todas las
  filas de Yesid del Dispensario que tienen el GI vacío en el control del mes,
  y le habría puesto el 5738 a las de los lotes del 11, 13 y 19-11, que siguen
  sin GI. Se le ofreció agregarle un filtro por lista de facturas.
- Corrió el comando del GI antes que el robot, y falló porque la carpeta del
  lote no existía. Se le dio el orden: desempacar, piloto y todas, segunda
  pasada y al final el GI. El paquete ya quedó desempacado en
  `D:\USUARIO CARTERA\Documents\DISPENSARIO_RTA_23112026\`, con sus 5
  archivos.
- La batería local completa salió **VERDE** sobre fe049a4c: 31.779 pasan, 153
  saltadas y 0 fallas, más 297 del juego dorado. Vale para el #1236, el #1237
  y el #1238. GitHub no corrió nada: ningún trabajo tuvo máquina.

**El cargue en el SIMED (23-11, 10:22 a 10:57): las 56 enviadas.**
- El piloto (HUS0000570228) salió OK, y el masivo tardó 21,6 minutos:
  - 50 OK;
  - 1 NO_PENDIENTE: el piloto, que ya se había enviado;
  - 5 OBJECION_NO_CUADRA: HUS0000570851, HUS0000570858, HUS0000573903,
    HUS0000573876 y HUS0000573454.
- La HUS0000580939, con 3 glosas del mismo valor, subió en el orden previsto:
  la #3 llevó el texto del cuidado intrahospitalario.
- **Por qué no cuadraron las 5.** El DGH juntó en un solo concepto varias
  glosas iguales que el SIMED tiene por separado. En el export, la
  observación de ese concepto trae el texto una vez por cada glosa, cada copia
  con su «$valor», y las copias suman lo del concepto. Lo confirmaron las
  fotos de la grilla, valor por valor, y el «Total Glosas» de cada factura:
  - HUS570851: 2 de $11.526;
  - HUS570858: 6 de $11.526;
  - HUS573903: 2 de $296.092, y las otras 9 corridas un lugar (la #11, en la
    página 2, es la de $440.032);
  - HUS573876: 4 de $8.527;
  - HUS573454: 2 de $9.731.

  En el 19-11 pasó lo mismo en 3 de las 4 (la HUS0000569406, la 569738 y la
  570020).
- `RESPUESTAS_DISPENSARIO_RTA_23112026_SEGUN_SIMED.xlsx`: 28 objeciones, por
  $1.918.687. Cada objeción del SIMED lleva el texto de la del DGH de donde
  sale su valor (como el 11-11 y el 19-11; lo propuso Claude). Son glosas de
  tarifas, sin cifras, así que el texto sirve igual para cada parte.
- Con ese Excel, el piloto (HUS0000570851) salió OK y las otras 4 también. El
  robot se saltó la #1 de la HUS0000573876 y la de la HUS0000573454, que ya
  estaban respondidas. Cada factura dejó su pantallazo de cierre.
- No hizo falta la segunda pasada: lo único que quedaba abierto eran esas 5.

**La carpeta del GI, armada (23-11).** Yesid corrió el comando y salió:
«Con pantallazo de cierre: 56 de 56» y «OK: 56 paginas ->
D:\USUARIO CARTERA\Documents\GI-33-5738-2026\GI-33-5738-2026.pdf, con el
codigo GI-33-5738-2026 al pie y caratula».
- En `GI-33-5738-2026\SOPORTES\` quedó el pantallazo de cierre de cada factura.
  Es el más reciente de cada una: para las 5 que no cuadraban, el de la corrida
  «según el SIMED»; para la piloto, el de su corrida.
- El GI no quedó escrito en el control del mes de Cartera. Para eso hace falta
  `armar_gi_notificacion.py` con un filtro por lista de facturas, que se le
  ofreció.
- Después pidió dejar los 56 pantallazos con el nombre corto: «necesito de
  estas quitarles el numero al final que solo quede el prefijo y numero de
  factura».
  - Se le dio el comando que los renombra de `HUS570247_20261123_102904.png`
    a `HUS570247.png` y corrige igual `lista_evidencias.txt`. Si ya existe un
    archivo con el nombre nuevo, no lo pisa y lo avisa.
  - Uno ya venía a medias, `HUS570052_20261123.png`, sin la hora: queda igual
    que los demás.
  - El PDF no se rehace: su pie toma el número de factura del nombre, y es el
    mismo.
  - Si es para todos los GI quedó como P-242.

**Una sola respuesta para las 16 TA que faltan en el DGH (23-11).** Yesid
preguntó qué quedaba para subir a mano al DGH. Se le dieron los 16 conceptos
de tarifas de los trámites 197431 (HUS0000574667, 14) y 197469 (HUS0000574679,
2), todos con RE9901 y aceptado 0. Luego pidió: «dame una sola respuesta para
estas TA… para dar una respuesta masiva».
- Se le dio un texto de 1.967 caracteres, sin factura ni código, para pegarlo
  igual en los 16.
- Está armado solo con frases de las plantillas que ya tenían esos conceptos:
  - TARIFA: la tarifa institucional, y el valor tomado de otro documento;
  - la de SOAT sin contrato: «sustituirla… por el esquema SOAT carece de
    título»;
  - PROC_INDEPENDIENTE: el 50 % «por la misma vía» de las TA5801;
  - la de complejidad: la «mediana complejidad» de las dos TA0101 de la
    HUS0000574679.
- No lleva cifras (DS-08) ni nombra el contrato 440 (DS-09).
- Queda por preguntarle si el Excel de PARCIALES para el SIMED debe llevar
  este mismo texto en esas filas, para que diga lo mismo que el DGH. Hoy
  lleva el texto propio de cada concepto.

El texto:

> ESE HUS NO ACEPTA LA GLOSA DE TARIFAS APLICADA POR LA DIRECCIÓN DE SANIDAD DEL EJÉRCITO – DISPENSARIO MÉDICO DE BUCARAMANGA. EL VALOR FACTURADO CORRESPONDE A LA TARIFA INSTITUCIONAL PROPIA DE LA ESE HOSPITAL UNIVERSITARIO DE SANTANDER, ADOPTADA MEDIANTE EL ACTO ADMINISTRATIVO TARIFARIO INSTITUCIONAL VIGENTE A LA FECHA DE CADA PRESTACIÓN (RESOLUCIONES HUS 054 Y 124 DE 2026, O LA RESOLUCIÓN QUE CORRESPONDA A DICHA FECHA), Y NO A UN MAYOR VALOR COBRADO. LA ENTIDAD PAGADORA SUSTITUYE ESA TARIFA POR UN VALOR QUE ELLA MISMA ESCOGE Y LO APLICA DE MANERA UNILATERAL, SIN TÍTULO QUE LA HABILITE PARA FIJAR EL VALOR DE LAS ATENCIONES PRESTADAS NI PARA DESCONTAR DIFERENCIA ALGUNA SOBRE LO FACTURADO; Y CORRESPONDE A QUIEN OBJETA MOTIVAR Y SOPORTAR EL VALOR QUE PRETENDE APLICAR (RESOLUCIÓN 2284 DE 2023), LO QUE LA OBJECIÓN NO HACE. LIQUIDAR CON UN VALOR TOMADO DE OTRO DOCUMENTO —UN ANEXO, UNA PROPUESTA, UN ACUERDO DE TARIFAS O UN ACTA PROPIA— O CON EL ESQUEMA SOAT NO LA HABILITA PARA DESCONOCER LA TARIFA INSTITUCIONAL VIGENTE A LA FECHA DE LA PRESTACIÓN, QUE SE ACTUALIZA POR ACTO ADMINISTRATIVO EN CADA ANUALIDAD. SI LA OBJECIÓN RECONOCE SOLO UN PORCENTAJE DE UN PROCEDIMIENTO REALIZADO POR LA MISMA VÍA, CADA PROCEDIMIENTO FACTURADO ES UN ACTO ASISTENCIAL CON CUPS PROPIO QUE LA TARIFA INSTITUCIONAL LIQUIDA POR RENGLÓN SEPARADO. Y SI RECONOCE LA ESTANCIA EN UNA COMPLEJIDAD INFERIOR, EL HUS ESTÁ HABILITADO COMO INSTITUCIÓN DE ALTA COMPLEJIDAD PARA PRESTAR EL SERVICIO EN EL NIVEL FACTURADO, Y LA OBJECIÓN NO SEÑALA EL CRITERIO CLÍNICO NI EL SOPORTE PARA RECONOCERLO EN UN NIVEL INFERIOR. EN CONSECUENCIA, NO PROCEDE EL DESCUENTO DE LA DIFERENCIA GLOSADA, Y SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO. DE PERSISTIR DIFERENCIAS, LA ESE HUS MANIFIESTA SU DISPOSICIÓN A MESA DE CONCILIACIÓN DE GLOSAS (ART. 23, DECRETO 4747 DE 2007; LEY 1438 DE 2011, ART. 57). COMUNICACIONES: CARTERA@HUS.GOV.CO, GLOSASYDEVOLUCIONES@HUS.GOV.CO.

#### PENDIENTE

- Que mire la HUS0000572961 (CONFRONTAR CON LA HC): ya se subió defendida.
- Que mande el masivo al Ing. Nelson. Si lo sube otro día, se rehace completo
  con esa fecha (G-01).
- **P-239:** la extemporánea en el Dispensario.
- Las 2 parciales:
  - completar y confirmar los trámites 197431 y 197469 en el DGH;
  - las notas de lo aceptado ($852.962 y $426.481);
  - con su número, el robot con el Excel de PARCIALES y `--pantalla rta-glosa`;
  - el Excel de PARCIALES se rehízo ese mismo 23-11 con la numeración del
    SIMED: la HUS0000574667 pasó de 15 a 19 objeciones (ver
    `bitacora/2026-11-23_1115_…`).
- Lo que sigue abierto de los lotes del 11, 13 y 19-11 (ver sus notas).

#### LO QUE SIGUE

- Que `gen_lote.py` reparta de una vez lo que el DGH juntó, con los «$valor»
  de las copias de la observación. Así el Excel sale en el orden del SIMED, y
  se ahorra la vuelta de OBJECION_NO_CUADRA. Se hizo el mismo 23-11
  (`bitacora/2026-11-23_1115_…`).

#### CHANGELOG

- `tools/glosas_dispensario/glosa_motor.py`:
  - `_VALOR_DE_OTRA_VIGENCIA` y `_NEGADO` aceptan «CONTRATO VF 440»;
  - `_REUTILIZABLE`, `RESPUESTA_REUTILIZABLE` y `alega_reutilizable()`.
    `_argumento()` agrega esa respuesta a la plantilla TARIFA_DISPOSITIVO,
    en los dos modos.
- `tests/test_tools/test_lote_dispensario_sin_contrato.py`: 5 pruebas nuevas,
  con las glosas tal como llegaron. Sin el arreglo fallan 3.
- `docs/DECISIONES_DEL_AUDITOR.md`: DS-28 (frase de Yesid) y P-239.
- `docs/CONTEXTO_DISPENSARIO_GLOSAS.md`: los dos ajustes y el punto 11.
