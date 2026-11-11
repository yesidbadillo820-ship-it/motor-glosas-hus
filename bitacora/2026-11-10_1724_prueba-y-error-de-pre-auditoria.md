### Prueba y error de Pre-auditoría (10-11)

**Lo que pidió Yesid el 10-11-2026:** «dale, arregle los tres y siga». Los tres eran
los de Radicación y plazos; lo que sigue en el menú es Pre-auditoría (5 · Facturas
nuevas), el undécimo botón de la prueba y error.

**Cómo se probó, y su límite.**
- En la copia de prueba, en su página (`/preauditoria`), como administración y como
  gestor.
- Con los dos reportes de Dinámica Gerencial **ficticios**, armados con los mismos
  encabezados del real:
  - Radicación de Cuentas: 9 facturas en 3 envíos, una de ellas anulada;
  - Formato Facturación Electrónica: 4 facturas.
- **El recorrido completo:** fuentes → 5 oficios → envíos → auditar → 3 oficios de
  devolución → subsanación → tope de 3 devoluciones → consolidado → estadísticas →
  los dos Excel.
- **Después, con volumen ficticio para medir la velocidad:**
  - 190.000 facturas en Radicación y 36.000 en el consolidado, que son los tamaños
    que nombra el propio módulo;
  - 1.500 oficios. Este número es un supuesto (24 facturas por oficio).
- **Lo que no se pudo probar:**
  - las facturas del ADRES (fechas de atención del RIPS, plazo y su Excel): la copia
    no tiene el servidor de soportes;
  - los reportes reales del DGH.
- Al terminar, la copia quedó como estaba.

**Qué hace.** Es la revisión de las facturas antes de radicarlas:
- **Fuentes:** se suben los dos reportes del DGH. De ahí salen el envío, la entidad,
  el valor y si la factura tiene factura electrónica. También la lista de facturas
  que Facturación aún no ha enviado (12 días hábiles).
- **Oficios y envíos:** se registra el oficio recibido con su fecha y se escriben sus
  números de envío; el motor trae las facturas de cada envío. Un semáforo cuenta 3
  días hábiles para auditar.
- **Auditar:** cada factura se radica o se devuelve con su observación. Sin factura
  electrónica solo se puede devolver. Máximo 3 devoluciones.
- **Oficio de devolución:** el PDF con las devueltas y su consecutivo.
- **Consolidado y estadísticas**, con dos Excel: el consolidado y el informe de
  gestión.

**Nota: 8 de 10. Se queda.** El recorrido completo funciona y la pantalla explica
cada cosa que hace. Pierde por tres cosas: la caja de Facturación Electrónica recibe
el reporte equivocado y apaga la regla de la casa, hay cifras que no cuadran entre
sí, y con muchos oficios se pone lenta.

**La prueba:**
- **Abre en 0,12 s**, sin errores en la página en ningún paso. Con el volumen
  ficticio, las tarjetas de arriba tardan 1,1 s.
- **Fuentes:**
  - «Leídas 9 · 8 nuevas», y dice que descartó la radicación anulada;
  - al volver a subir el mismo archivo: «0 nuevas · 8 sin cambio»;
  - un Excel que no es el reporte, o un archivo que no es Excel: lo dice claro.
- **Facturas que Facturación no ha enviado:** 8; 2 ya pasaron de 12 días hábiles,
  por $ 790.000.
- **Oficios y envíos:**
  - el envío que no existe: «no está en la Radicación cargada»;
  - «Trae 4 factura(s): 4 nuevas…» antes de cargar, y «Cargado: 4 nuevas»;
  - el oficio repetido y el envío repetido no entran dos veces.
- **Auditar:**
  - devolver sin observación no deja: «es el texto que sale en el oficio»;
  - sin factura electrónica, «radicar» sale apagado y dice por qué;
  - la excepción de coordinación pide el motivo y queda en el historial.
- **Oficio de devolución:**
  - DEV-PRE-AUD-0089-2026 con 2 facturas, por $ 476.800;
  - el PDF trae la observación completa y numerada (PA-01), con la fecha de la
    factura bien;
  - un consecutivo repetido lo rechaza.
- **Subsanación:** el envío vuelve en otro oficio y entran solo las devueltas
  («carga 2 de 3»). Dice, factura por factura, por qué no entran las demás.
- **Tope:** a la tercera devolución la factura queda «BLOQUEADA LIMITE»; solo
  coordinación puede autorizar una más.
- **El gestor:**
  - no ve los botones de borrar ni la zona de administración;
  - deshace su auditoría, no la de otra persona;
  - por detrás, el motor le niega borrar un oficio.

**Lo que no cuadra:**
1. **La caja de «Formato Facturación Electrónica» recibe el reporte de Radicación, y
   todas las facturas quedan «con factura electrónica».**
   - Las dos cajas están una al lado de la otra y los dos archivos salen del DGH.
   - En la prueba se subió, a propósito, el de Radicación en la caja 2:
     - contestó «Leídas 9 · 5 nuevas · 4 actualizadas», sin ningún aviso;
     - «Facturas con Facturación Electrónica» pasó de 4 a 9;
     - las cuatro facturas que estaban en «Correo F.E.: NO» pasaron a «SI».
   - Con eso se apaga la regla de la casa: sin factura electrónica, solo se
     devuelve.
   - **No se arregla subiendo el archivo bueno:** siguieron las 9 en «SI». Desde la
     pantalla solo se quita con «Borrar todos los datos», que borra todo.
   - **Por qué pasa:** a la caja 2 le basta que el Excel traiga una columna de
     factura, y acepta «CxC.Factura», que es la del reporte de Radicación.
   - **Arreglo que propongo:** que la caja 2 solo reciba un Excel con las columnas
     propias del Formato F.E. (la fecha del correo o el CUFE). Si llega el otro, que
     diga «ese es el reporte de Radicación: va en la caja 1». Al revés ya funciona:
     la caja 1 rechaza el Formato F.E.
   - **Para mirar en el PC**, en «Fuentes»:
     - si «Facturas con Facturación Electrónica» es casi igual a «Facturas en
       Radicación», o
     - si en «Último archivo de Facturación Electrónica» sale el nombre del reporte
       de Radicación,

     ya pasó alguna vez. Las filas que entraron así se pueden reconocer: quedan sin
     CUFE, sin fecha de correo y con el nombre del archivo con que entraron.
2. **La «Fecha factura» de «Facturas que Facturación aún no ha enviado» sale un día
   antes.**
   - Las facturas del 1 de octubre salen «30/09/2026», y las del 3 de noviembre,
     «02/11/2026».
   - Los días hábiles sí están bien contados (26 y 5), y el oficio de devolución
     trae la fecha correcta.
   - Es solo lo que pinta esa tabla: el motor manda la fecha sin hora y el navegador
     la corre a la hora de Colombia.
   - **Arreglo que propongo:** que la tabla pinte la fecha tal como viene.
3. **Las tarjetas de arriba no se actualizan mientras se trabaja.**
   - Son «Facturas en la pre-auditoría», «Pendientes de auditar», «Listas para
     radicar», «Devueltas», «Sin radicar por Facturación» y el semáforo. Se leen una
     sola vez, al abrir la página.
   - En la prueba se subieron las fuentes, se crearon 5 oficios y se auditaron 8
     facturas, y arriba seguía todo en 0. Al recargar la página salieron bien.
   - **Arreglo que propongo:** que se vuelvan a leer después de lo que las cambia:
     subir una fuente, cargar un envío, auditar y generar un oficio de devolución.
4. **Un oficio que se quedó sin facturas sale «COMPLETADO» en un lado y «VENCIDO» en
   otro.**
   - Pasa cuando todas sus facturas se devolvieron y volvieron a entrar en otro
     oficio.
   - En «Oficios y envíos» sale COMPLETADO, y el filtro «VENCIDO» no lo trae.
   - En las tarjetas de arriba y en «Estadísticas» cuenta como VENCIDO: decían
     «Vencidos 1 · Completados 1», y la pestaña mostraba dos completados y ningún
     vencido.
   - **Arreglo que propongo:** una sola regla en los tres sitios, la de la pestaña:
     ese oficio ya cumplió.
5. **El semáforo de los 3 días hábiles no cuenta los festivos.**
   - Cuenta de lunes a viernes. El resto del motor sí cuenta los festivos: los
     plazos de las glosas y los 12 días de Facturación de esta misma página.
   - Ejemplo: un oficio recibido el viernes 30 de octubre sale «VENCIDO» el jueves
     5 de noviembre. Con el festivo del lunes 2, ese jueves era su tercer día hábil.
   - Viene otro: el lunes 16 de noviembre es festivo. Un oficio que llegue este
     jueves 12 saldrá con límite el martes 17, y su tercer día hábil es el miércoles
     18.
   - La documentación técnica del módulo ya lo tenía anotado como supuesto
     pendiente.
   - **Arreglo que propongo:** que cuente con el mismo calendario de festivos del
     motor.
6. **Con muchos oficios, un clic de auditar se pierde sin aviso.**
   - Con 1.500 oficios, la lista de oficios tarda 1,7 s en llegar, y la pantalla la
     pide otra vez después de cada factura auditada.
   - Mientras llega, el botón de radicar o devolver de la factura siguiente se ve
     prendido, pero el clic no hace nada: ni guarda ni avisa. En la prueba se
     perdió el clic hecho a los 0,3 s de cerrar la factura anterior; repetido
     cuando ya había llegado la lista, sí guardó.
   - **Por qué tarda:** para mostrar 20 oficios, el motor los recorre todos, uno por
     uno.
   - **Arreglo que propongo:** que la lista lea solo los oficios de la página que se
     ve, y que la ventana de auditar deje seguir sin esperarla.
   - Medido con datos ficticios: en el PC depende de cuántos oficios haya.
7. **«Exportar Excel» del consolidado tarda más de un minuto y la pantalla no
   avisa.**
   - Con 36.000 facturas: 75 s. El botón queda igual, sin «Armando…». Quien no vea
     nada vuelve a oprimir, y cada clic arranca otro minuto.
   - El «Informe de gestión» tarda 12 s, también sin aviso.
   - El tiempo se va en darle formato a cada celda, no en leer los datos.
   - **Arreglo que propongo:** el aviso con el botón apagado mientras se arma, y dar
     el formato una sola vez y no celda por celda. El archivo sale igual; cuánto
     baja el tiempo se mide al hacerlo.
8. **Los dos Excel se descargan con el mismo nombre.**
   - El consolidado y el informe de gestión bajan como
     «CONSOLIDADO_PRE_AUDITORIA.xlsx».
   - El motor sí les pone nombres distintos y con la fecha; la pantalla no los usa.
   - **Arreglo que propongo:** que la descarga use el nombre que manda el motor.
9. **Menores:**
   - **La fecha de recibido acepta cualquier fecha.** Un oficio «recibido» el
     15/03/2027 quedó «VERDE · 93d». Después no se puede corregir la fecha, solo el
     número: toca eliminar el oficio y registrarlo otra vez. Propongo que no reciba
     fechas futuras.
   - **«Dejar pendiente» le sale prendido a administración** en una factura que ya
     salió en un oficio de devolución. Al oprimirlo, el motor dice «no se puede
     revertir» y no dice cómo: primero hay que eliminar ese oficio de devolución.
   - **Textos:**
     - «El oficio … ya está registrado (id 1)»;
     - «Oficio generado: … (1 facturas)»;
     - «Sube periódicamente…» y «Debes iniciar sesión» hablan de «tú», y el resto
       de la página, de «usted»;
     - el error de la caja 2 la llama «DGReport» y la pantalla, «Formato Facturación
       Electrónica»;
     - la tarjeta «Sin radicar por Facturación» y su tabla «Facturas que Facturación
       aún no ha enviado» son lo mismo con dos nombres.
   - **En el PDF del oficio de devolución**, el encabezado «F_FACTURA» se parte en
     dos renglones.
   - **En el Excel del consolidado**, la hora de recibido va 5 horas adelantada
     (08:30 a. m. queda como 13:30). La celda solo muestra la fecha, así que se nota
     en lo que se registra después de las 7:00 p. m.: sale con el día siguiente.

**Lo que parece raro pero está bien:**
- El semáforo dice «VERDE · 4d» el día que llega el oficio: cuenta ese día y los
  tres hábiles que siguen.
- «Devueltas 1» cuando hubo seis devoluciones: cuenta las que hoy están devueltas.
  Las que volvieron a entrar pasan a pendientes, y después a subsanadas o a
  devueltas otra vez. La historia completa está en el informe de gestión.
- «Sin egreso leído… (ruta del servidor sin configurar)» al ver un envío: es de la
  copia, que no tiene el servidor de soportes.
- Una observación con signos (<, &, comillas) sale tal cual en la pantalla y en el
  PDF.

#### Arreglado el mismo día

Yesid: «dale, arregle los nueve y siga con Radicar facturas nuevas».

1. **La caja 2 ya no recibe el reporte de Radicación.**
   - Contesta «Ese archivo es el reporte de Radicación de Cuentas: va en la caja 1…
     No se cambió nada». Tampoco recibe un Excel que solo traiga la columna de la
     factura, y dice qué encabezados trae.
   - El Formato F.E. sigue entrando, con las variantes de sus títulos.
   - **Si ya había pasado en el PC, «Fuentes» lo avisa** a coordinación y a
     administración (lo propuso Claude):
     - cuántas facturas figuran con factura electrónica sin CUFE y sin fecha de
       correo, con qué archivo entraron, quién lo subió y cuándo;
     - las que trajo el consolidado histórico no cuentan: entraron así a propósito;
     - el motor solo avisa, no quita nada.
2. **La «Fecha factura» sale con su día:** 01/10/2026 y 03/11/2026.
3. **Las tarjetas de arriba se actualizan solas** después de subir una fuente,
   registrar un oficio, cargar o quitar un envío y auditar.
4. **Una sola regla para «COMPLETADO».** El oficio que se quedó sin facturas sale
   completado en la pestaña, en Estadísticas y en las tarjetas. En la copia:
   «Vencidos 0 · Completados 2» en los tres sitios.
5. **El semáforo cuenta los festivos (PA-02).**
   - El oficio del viernes 30 de octubre ya no sale vencido el jueves 5.
   - El que llegue este jueves 12 tiene límite el miércoles 18.
6. **Auditar en fila ya no pierde clics.**
   - La lista de oficios lee solo los de la página: con 1.500 oficios pasó de 1,7 s
     a 0,02 s, y a 0,06 s filtrando por el semáforo.
   - Lo guardado no espera a las listas. Se auditaron tres facturas seguidas y las
     tres quedaron guardadas, cada una en 0,1 s.
   - Las estadísticas pasaron de 1,35 s a 0,32 s con 36.000 facturas, con las
     mismas cifras.
   - **De paso:** la lista de facturas del oficio se queda donde iba. Antes volvía
     arriba después de cada factura (se comprobó en un oficio de 24).
7. **«Exportar Excel» avisa y tarda menos.**
   - El botón dice «Armando el Excel… puede tardar» y queda apagado mientras tanto.
   - Con 36.000 facturas pasó de 75 s a 28 s.
   - El libro sale igual: se comparó con el de antes, celda por celda.
8. **Cada Excel baja con su nombre y la fecha:**
   «CONSOLIDADO_PRE_AUDITORIA_10-11-2026.xlsx» e
   «informe-preauditoria-20261110-1801.xlsx».
9. **Menores:**
   - **La fecha de recibido de un día futuro no entra:** «La fecha de recibido
     (15/03/2027) es futura: revise el día, el mes y el año».
   - **«Dejar pendiente» sale apagado** en la factura que ya salió en un oficio de
     devolución, también para administración, y dice cómo se deshace. El aviso del
     motor dice en cuál oficio salió.
   - **Los textos:** sin «(id 1)»; «1 factura»; «Suba» y «Debe»; «Formato
     Facturación Electrónica» en los avisos; la tarjeta se llama «Sin enviar por
     Facturación».
   - **En el PDF,** «F_FACTURA» sale en un solo renglón.
   - **En el Excel del consolidado,** la fecha de lo que guarda la página sale en
     hora de Colombia. Lo que trajo la importación del consolidado histórico no se
     tocó: esa guardó la fecha del Excel tal cual, y pasarla a hora de Colombia le
     quitaba un día.

- **Comprobado en vivo en la copia:** el recorrido completo otra vez, sin errores
  en la página, y las mediciones con el volumen ficticio.
- **Lo que no se pudo comprobar:** con los reportes reales del DGH. Si la caja 2
  llegara a rechazar un Formato F.E. bueno, el aviso dice qué encabezados trae el
  archivo, y con eso se ajusta.

#### PENDIENTE

- **En el PC, cuando esté fusionado:**
  - abrir «Fuentes» como coordinación o administración: si sale el aviso amarillo,
    mandar la pantalla al chat antes de seguir radicando esas facturas;
  - subir el Formato F.E. real y ver que entra;
  - con los datos reales, cuánto tardan «Oficios y envíos» y «Exportar Excel»;
  - una factura del ADRES, que en la copia no se pudo probar.
- **Que Yesid confirme lo que propuso Claude** (está al lado de PA-02): el aviso de
  «Fuentes», la regla de «COMPLETADO» y la fecha futura.

#### LO QUE SIGUE

- El siguiente botón del menú: **Radicar facturas nuevas** (5 · Facturas nuevas).

#### CHANGELOG

- **El motor:**
  - `app/services/preauditoria_service.py`: `_es_habil` con los festivos;
    `parsear_excel_dgreport` pide una columna propia del Formato F.E.;
    `fe_sin_soporte`; `oficio_completado`, `conteos_por_oficio`,
    `oficios_con_historia` y `semaforos_de_oficios`; los dos avisos de «Dejar
    pendiente».
  - `app/api/routers/preauditoria.py`: la lista de oficios pagina en la base; las
    estadísticas en una consulta; `/fuentes/resumen` trae `dgreport_sin_soporte`;
    la fecha futura y el aviso del oficio repetido.
  - `app/services/preauditoria_excel.py`: el formato de cada columna se arma una
    vez (`_vestir`) y la hora de Colombia (`_hora_de_colombia`, `_del_proceso`).
  - `app/services/oficio_devolucion_pdf.py`: `ANCHO_F_FACTURA_CM`.
- **La pantalla** (`static/preauditoria.html`): `fDia`, `refrescarArriba`,
  `pedirTurno` y `esMiTurno`, `auditar`, `abrirOficio`, `descargarExcel`,
  `nombreDeLaDescarga`, `puedeRevertir`, `avisoFeSinSoporte` y los textos.
- **Pruebas nuevas (93):**
  - `tests/test_api/test_lo_que_salio_en_la_prueba_de_preauditoria.py` (45);
  - `tests/test_services/test_lo_que_salio_en_la_prueba_de_preauditoria_excel.py`
    (11);
  - `tests/test_frontend/test_lo_que_salio_en_la_prueba_de_preauditoria.py` (37).
- **Documentos:** la guía (3.9), `docs/PREAUDITORIA_DOCUMENTACION_TECNICA.md` y el
  registro (PA-02).
- Lo que se usó para probar está en el scratchpad de la sesión, no en el
  repositorio:
  - `preaud/armar_fuentes.py`, los dos reportes ficticios;
  - `preaud/probar_preaud.js`, el recorrido, y `resultado.json`, lo que contestó
    (en `preaud/despues/`, el de después de los arreglos);
  - `preaud/sembrar_volumen.py`, `medir_volumen.js`, `medir_export.js`,
    `ver_scroll.js` y `comparar_excel.py`, las mediciones con volumen;
  - las capturas y los tres PDF de los oficios de devolución.
