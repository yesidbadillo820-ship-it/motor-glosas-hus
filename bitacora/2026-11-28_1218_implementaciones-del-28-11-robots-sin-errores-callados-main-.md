### Implementaciones del 28-11: los robots ya no callan errores, main.py partido y el contador de copias (28-11) (Claude Code)

Yesid fusionó el #1309 a las 11:36 del 28-11-2026 y pidió: «Sigue con todas las
implementaciones requeridas». Se hizo en la rama `opencode/implementaciones-28-11`:

- **Ningún robot calla un error que toque una radicación, un estado o la plata.** La
  guardia de los errores callados marcaba en `tools/` 87 sitios así. Quedaron todos
  revisados. Ninguno cambia lo que hace el robot.
  - **Ahora avisan 20**, porque daban un resultado malo sin decirlo:
    - el robot de radicación sacaba más bajo el total de la factura si un valor del
      RIPS no era un número;
    - la clasificación de COOSALUD decía «sin RIPS» o «no aparece en el share» cuando
      el archivo estaba pero no se dejaba leer, y la carpeta del cargue quedaba sin su
      RIPS sin decirlo;
    - en SIIFA, un renglón sin su número de seguimiento podía responderse dos veces,
      quedarse sin verificar o no salir en el informe;
    - la revisión de los nombres de las entidades (la del 14-09) dejaba de correr si no
      podía leer los nombres del motor;
    - el bot de estados del ADRES podía seguir desde un avance viejo, el mismo día;
    - un ZIP de COOSALUD podía dejar una base DGH vieja con la fecha de hoy, como si
      fuera la más nueva;
    - el buscador de GI decía «no figura» sin haber mirado una carpeta que no abrió;
    - la auditoría de devoluciones perdía lo ya leído y la próxima corrida tardaba;
    - la auditoría documental decía «no se encontró la lista de facturas» cuando la
      lista estaba y no se dejaba leer;
    - la revisión del catálogo de tarifas propias decía «no está» de cada código
      cuando lo que pasaba era que el catálogo no se dejó leer.
  - **Los otros 67 llevan escrita su razón:** probar la codificación siguiente,
    cerrar el navegador, saltar una carpeta que se revisa después. Entre ellos están
    los 17 del robot que sube soportes al SIMED, porque quien los llama ya dice el
    error («No encontré un campo editable…», «no tiene una fila libre…»).
  - **Uno de esos 67 además avisa desde afuera:** la verificación del Dispensario no
    cruzaba un RIPS que estaba y no se dejaba leer, y no lo decía. Ahora sale en sus
    alertas: «El RIPS (…) no se dejó leer: no se cruzó con la factura ni con el
    paciente».
  - **Lo que queda en la lista de la guardia:** 253 sin razón, todos de los que, por
    su nombre, no tocan radicación, estado ni plata. La lista solo baja.
  - **Corrección de lo que dijo el #1309.** Decía «34 con su razón y quedan 354 sin
    revisar». El formateador del código partía en tres renglones 13 de esas razones, y
    el medidor no las veía. Ya las ve, y la cuenta buena de ese día era 340.
- **La auditoría del 27-11 (#1307) viene en este PR.** Seguía en borrador, sin
  fusionar, y después del #1309 chocaba con `motor-glosas` en dos archivos. Se trajo
  aquí y se resolvió el choque: en la ventana de «Marcar radicada» queda el mensaje
  nuevo de «la tiene que radicar una persona» (se puede volver a oprimir «Radicar»), y
  la dudosa se resuelve con «Sí quedó» o «No quedó», como dejó el #1309. Si se fusiona
  este PR, el #1307 ya no hace falta.
- **F1: `app/main.py` partido en piezas, sin cambiar lo que hace.** Tenía 2.438
  renglones y era el archivo que más tocaban las sesiones a la vez; quedó con 164. Lo
  demás pasó a `app/arranque/`, tal cual: el arranque, las semillas, los índices, las
  capas de cada petición y las rutas. Cómo se comprobó:
  - cada pieza movida, comparada con la de antes por la máquina: idéntica;
  - el motor de antes y el de ahora montan lo mismo: 1.005 rutas en el mismo orden, 8
    capas en el mismo orden, 5 manejadores de errores y el mismo arranque;
  - los dos, arrancados contra una base vacía, dejan lo mismo: 65 tablas, 269 índices,
    las mismas columnas, 29 cláusulas, 13 contratos, 53 plantillas y 25 cuentas.
  - **Lo que encontró una prueba, y se arregló antes del commit:** dos renglones
    buscaban la carpeta `data/` a partir de dónde está su propio archivo. Al moverlos,
    buscaban en `app/data/`, y en una base nueva no se sembraban ni las cláusulas ni el
    banco HUS (0 cláusulas en vez de 29). La comparación del código no podía verlo,
    porque el renglón era idéntico. Una prueba nueva cuida que no vuelva a pasar.
- **Un contador de las copias viejas de la caja de conceptos, solo leyendo.** Era lo
  pendiente de la bitácora del 23-11 (16:30). `tools/copias_de_la_caja_de_conceptos.py`
  cuenta las glosas que «Analizar» creó aparte desde la caja «Conceptos vinculados a
  esta factura» antes del 23-11 y que nadie ha vuelto a analizar. Siguen contando doble
  en la plata en juego. De cada una dice qué le pasaría con las reglas de hoy:
  - se oculta la próxima vez que se analice su concepto;
  - es gemela (como las dos VDRL de la HUS0000574652);
  - o no se sabe de cuál concepto es.
  Deja la lista en Excel en Documentos. No cambia nada: ocultarlas de una vez es una
  decisión de Yesid, y quedó como P-267.
- **La batería dio ROJO la primera vez, y se arregló.** Fallaron 3 de 34.307 pruebas.
  - **Qué pasó:** cuatro bots de doble clic llevan su motor de Python dentro del `.cmd`
    (el auditor copia solo el `.cmd` al PC), y al escribir las razones de los errores
    callados se cambió el `.py` sin poner al día la copia: `ANEXAR_NOTAS_CREDITO.cmd`,
    `AUDITAR_DEV_EPS.cmd`, `BUSCAR_FACTURA.cmd` y `UNIR_PDFS.cmd`. En el PC habrían
    seguido con el código de antes.
  - **El cuarto no lo vio la batería:** la prueba de `ANEXAR_NOTAS_CREDITO.cmd` se salta
    en un equipo sin pypdf, como este.
  - **El arreglo:** los cuatro se pusieron al día. Antes se comprobó que la forma de
    armarlos reproduce exacto, byte por byte, los que ya estaban fusionados.
  - **La causa:** nada miraba todos los bots a la vez. Ahora hay una prueba que mira los
    16, sin necesitar nada aparte, y un comando que dice cuáles están desfasados y los
    pone al día: `python tools/embeber_py_en_cmd.py` (en el repositorio de trabajo, no en
    `C:\motor-glosas\repo`). Con los bots desfasados, la prueba nueva falla en los cuatro.
- **La batería entera dio VERDE** sobre `9b653e37` (todo lo de arriba): 34.282 pruebas
  pasan, 59 se saltan y ninguna falla; el formato, los errores y el juego dorado también
  pasan. Las pruebas tardaron 20 minutos. Con `pypdf` puesto aparte (aquí no está), pasan
  además las 256 de los bots de notas crédito y de soportes del ADRES, que aquí se saltan.
  Todo va en un solo PR.

#### PENDIENTE
- **Correr el contador en el PC, solo leyendo** (sesión normal, sin administrador):
  `cd C:\motor-glosas\repo` y `venv\Scripts\python.exe tools\copias_de_la_caja_de_conceptos.py`.
  La lista queda en Documentos (`COPIAS_DE_LA_CAJA_DE_CONCEPTOS_<fecha>.xlsx`). Con eso,
  Yesid decide P-267.
- **Lo decide Yesid:**
  - P-267 (ocultar de una vez las copias que el contador marca «Se oculta»);
  - P-266, PN-88 (lo que propuso Claude), P-261 a P-264 y G-62;
  - los estados viejos de éxito «OK_SIN_DIALOGO» y «TERMINADA_SIN_CARTEL».
- **El #1307 queda abierto, en borrador.** Si se fusiona este PR, se puede cerrar sin
  fusionar: su contenido ya va aquí. Lo cierra Yesid.
- **Cambiar la clave de Horus**, que quedó escrita en el chat el 27-11, y **borrar del
  `.env` del PC el renglón `GLOSAS_CORREO_CLAVE=`** (bitácora del 26-11, 11:34). Lo hace
  Yesid; aquí las claves no se leen.
- **Los 253 errores callados que quedan en la guardia**, de a poco: ninguno toca, por
  su nombre, radicación, estado ni plata.
- **Algo que no cuadra, de antes:** `PDF_A_CMD_EN_CARPETA.cmd` lleva su motor
  (`pdf_a_cmd_en_carpeta.py`) solo adentro; ese `.py` nunca estuvo aparte en el
  repositorio. Si el bot no logra preparar su motor, su aviso pide «copiar también
  pdf_a_cmd_en_carpeta.py junto a este .cmd», y ese archivo no existe. No se tocó.

#### LO QUE SIGUE
- Yesid revisa y fusiona el PR de `opencode/implementaciones-28-11`. Después, en el
  PC: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal, sin
  bots corriendo). El motor arranca igual que siempre: F1 no cambia lo que hace.
- En el PC, después de fusionar: correr el contador (arriba) y mandar las cuentas.

#### CHANGELOG
- **Errores callados de `tools/` (87):**
  - avisos nuevos en `radicar_facturacion` (`_sumar_valores`, `[VALOR]`),
    `clasificar_regimen_coosalud` (observaciones de los RIPS que no se dejan leer y
    aviso de la carpeta del share), `responder_glosas_siifa` (`ids_ya_procesados`),
    `siifa_verificar_cargue`, `siifa_informe_del_cargue`, `sanear_veredictos`
    (`nombres_canonicos`), `estado_reclamaciones_adres` (`borrar_avance`),
    `organizar_cargue_masivo_coosalud`, `motor_verificacion_dispensario`,
    `buscar_gi_facturas`, `auditar_devoluciones_eps` (`_Cache.guardar`),
    `auditoria_documental/relacionar` y `generar_tarifas_propias_hus_json`
    (`catalogo_ilegible`);
  - 67 razones (`# adorno:`) en 36 archivos, en la primera línea del cuerpo para que
    el formateador no parta el `except`;
  - `tools/radiografia_errores.py`: `_razon_de_adorno` lee la razón aunque el
    formateador parta el `except` en tres renglones;
  - `tests/test_calidad/errores_tragados_conocidos.json` rehecha;
  - pruebas: `tests/test_tools/test_los_robots_avisan_lo_que_saltan.py` (33; contra el
    código de antes fallan 32) y una más en `test_radiografia_errores.py`.
- **#1307 traído:** unión con `origin/claude/fix-import-audit-issues-xRJw7`;
  resueltos `static/v2/v2-bandeja.js` (`comoVaElRobot`) y `docs/DECISIONES_DEL_AUDITOR.md`.
- **F1:** `app/arranque/` (nuevo): `ciclo.py` (`lifespan`, `_RAIZ_DEL_MOTOR`),
  `semillas.py`, `indices.py`, `capas.py` (`instalar_capas`) y `rutas.py`
  (`incluir_rutas`). `app/main.py` arma la aplicación y sigue entregando los nombres
  de siempre. `tests/codigo_del_arranque.py` (nuevo): las 19 pruebas que leían el texto
  de `app/main.py` leen el arranque entero. Nueva:
  `tests/test_api/test_el_arranque_partido.py`. `tools/sanear_veredictos.py`: la
  referencia a `main.py:115`, al día.
- **El contador:** `app/services/copias_de_la_caja_de_conceptos.py` (nuevo, solo lee)
  y `tools/copias_de_la_caja_de_conceptos.py` (nuevo). Pruebas:
  `tests/test_services/test_copias_de_la_caja_de_conceptos.py` (10).
- **Los bots con el motor adentro:** `tools/ANEXAR_NOTAS_CREDITO.cmd`,
  `tools/AUDITAR_DEV_EPS.cmd`, `tools/BUSCAR_FACTURA.cmd` y `tools/UNIR_PDFS.cmd` al día
  con su `.py`. `tools/embeber_py_en_cmd.py` (nuevo: `PARES`, `armar`, `desfasados`,
  `escribir`). Prueba: `tests/test_tools/test_los_bots_cmd_llevan_su_motor_al_dia.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-267. `PROYECTO.md`: al día.
