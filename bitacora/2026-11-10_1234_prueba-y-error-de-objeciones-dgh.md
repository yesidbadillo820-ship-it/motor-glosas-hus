### Prueba y error de Objeciones DGH (10-11)

**Lo que pidió Yesid el 10-11-2026:** «dale, arregle la nota y siga con Objeciones
DGH». Es el sexto botón de la prueba y error del menú (3 · Enviar).

**Cómo se probó, y su límite.**
- En la copia de prueba, como administración, con archivos **ficticios**: glosas de
  FAMISANAR y del Dispensario armadas a propósito, y un export del DGH de esas mismas
  facturas.
- **Nada se subió a DGH.** La pantalla solo arma los dos Excel. Aquí se bajaron y se
  revisaron celda por celda.
- No se probó con un lote real de una entidad: eso solo se ve en el PC.

**Qué hace.** Arma el archivo de OBJECIONES que se carga en Dinámica Gerencial.
- Se suben dos archivos:
  - las glosas que mandó la entidad: un Excel, o los PDF de EMSSANAR y de SEGUROS
    MUNDIAL;
  - el export de servicios facturados del DGH.
- Reconoce sola la entidad entre 15, o se escoge, y pide la fecha de la objeción.
- Cruza cada objeción con un servicio de esa factura en el DGH. Usa los mismos bots
  que se corren por consola.
- Antes de bajar nada muestra el resumen:
  - las objeciones, las facturas y el valor;
  - cuántas cruzaron con confianza alta, media, baja o sin cruce;
  - si se cumplen las reglas del área;
  - los avisos del lote: valor en cero, doble glosa, más de 300 facturas;
  - lo que hay que revisar y el detalle por factura.
- Bajan los dos archivos de siempre, o los dos juntos en un ZIP:
  - `OBJECIONES_<ENTIDAD>_<DDMMAAAA>.xlsx`, el que se sube, de 16 columnas;
  - `CRUCE_<ENTIDAD>_<DDMMAAAA>.xlsx`, el respaldo, con las hojas CRUCE, REVISAR y
    RESUMEN.

**Nota: 7 de 10. Se queda:** es la única forma de armar el archivo de DGH desde la
página, y aplica casi todas las reglas del área. No le doy más por los dos defectos de
abajo: el primero deja pasar un archivo que DGH devuelve.

**La prueba:**
- **Abre en 0,85 s** dentro de la página nueva, sin errores. El botón «Armar el
  archivo» no se prende sin los dos archivos.
- **Arma en 0,2 a 0,3 s.** FAMISANAR: 5 objeciones de 3 facturas por $ 47.500.
  Dispensario: 2 objeciones por $ 21.500.
- **Los archivos que bajaron** (los tres botones funcionan, también el ZIP):
  - las 16 columnas, en el orden del modelo (DGH-03);
  - el 100 % de los renglones, y la suma es la misma de la entidad (DGH-08);
  - CTNCENCOS vacía en todos (DGH-04);
  - el tipo por factura: la que mezcla CL con administrativas quedó en 2 (DGH-05);
  - el código de glosa limpio: «TA08 01 TARIFAS-…» quedó `TA0801` (DGH-07);
  - '999' como texto, el consecutivo por factura y la fecha corta.
- **Lo que no cruza va a revisar, con su motivo.** En FAMISANAR, la glosa que empataba
  con dos servicios del mismo valor se completó con uno de la misma factura y quedó
  marcada «COMPLETADO (regla 3) … confirmar antes de subir» (DGH-06).
- **El archivo equivocado** da un aviso claro: «No reconozco de qué entidad es este
  archivo», con los encabezados que leyó.
- **El gestor y la coordinación pueden usarla.** Nadie puede bajar el archivo que armó
  otro.

**Lo que no cuadra:**
1. **Dice «✓ Reglas verificadas» con la celda del servicio vacía.**
   - En las dos pruebas quedó un renglón sin SLNSERPRO:
     - en FAMISANAR, el de una factura que no está en el export del DGH;
     - en el Dispensario, uno que no cruzó. Su bot todavía no completa la celda
       (DGH-06).
   - DGH devuelve el archivo con esa celda en blanco (regla 3 de `CLAUDE.md`). Pero
     la revisión de las reglas (`verificar_reglas` en `tools/_cruce_dgh.py`) no mira
     si quedó vacía, y la pantalla lo pinta en verde.
   - El dato sí está, pero abajo: «Sin código: 1» en la tabla por factura, y el
     renglón en «Para revisar».
   - La guía (3.8) dice que el motor aplica y comprueba «ninguna celda vacía» en cada
     archivo. Hoy no es así.
   - **Arreglo que propongo:** que la revisión cuente las celdas vacías como regla
     incumplida, en rojo y con sus facturas: «complételas con la hoja REVISAR antes de
     subir». Es una validación sobre el archivo terminado: no cambia ningún bot, ni la
     regla de ponerle el completado a cada bot con su próximo lote real (DGH-06).
2. **Después de las 7 p. m. propone la fecha de mañana.**
   - La toma en hora UTC. A las 8:30 p. m. de Bogotá propuso el 11-11 cuando era el
     10-11.
   - Esa fecha va en CDFECDOC, en CROFECOBJ y en el nombre de los dos archivos, y debe
     ser la del cargue (G-01).
   - Se arregla tomando la fecha de Bogotá.
3. **La frase de abajo de los botones no es cierta para todas las entidades.** Dice:
   «los que no cruzaron van con la celda del servicio vacía para completarlos a mano».
   - Según el registro (DGH-06), seis de las entidades de esta pantalla ya completan
     esa celda con un servicio de la misma factura: FAMISANAR, ADRES, NORSALUD,
     FAMILIAR, AXA y SEGUROS MUNDIAL. Lo de FAMISANAR se vio en la prueba.
   - En la prueba, de los tres que no cruzaron, solo uno quedó vacío.
   - Debería decir cuántos van vacíos de verdad.
4. **Tres mensajes hablan de «vos»:** «Elegí la entidad a mano», «volvé a subir los
   archivos» y «si lo tenés… Subiste». Es menor.

**De paso:**
- La nota de `CLAUDE.md` sobre la regla 3 está atrasada. Dice que solo la cumplen el
  ADRES y COOSALUD. Según DGH-06 del registro, ya la cumplen también NORSALUD,
  FAMILIAR, AXA, SEGUROS MUNDIAL y FAMISANAR.
- Lo armado se guarda media hora en la memoria del motor. Si el autodespliegue lo
  reinicia en medio, hay que volver a armarlo. Es menor: tarda menos de un segundo.

#### Arreglado el mismo día

Yesid: «dale, arregle los cuatro y lo del paciente».

1. **La celda del servicio vacía es una regla incumplida.**
   - La revisión de las reglas (`verificar_reglas`, la que usan la pantalla y los 15
     bots de consola) cuenta ahora los renglones sin SLNSERPRO.
   - En la pantalla sale en rojo, con sus facturas: «SLNSERPRO: 1 renglón(es) sin el
     código del servicio (facturas …). El DGH devuelve el archivo con esa celda vacía:
     complételos con la hoja REVISAR del respaldo antes de subirlo».
   - Solo revisa: no completa nada ni cambia ningún bot. El renglón sigue en el
     archivo (el 100 % de los renglones). Completar la celda en cada bot sigue la
     regla de DGH-06: con su próximo lote real.
   - Por la consola cambia el aviso. El bot del ADRES devuelve error solo si queda
     una celda vacía, lo que pasa con `--dejar-vacias` (por defecto las completa).
2. **La fecha que propone es la de Bogotá**, también de noche: a las 8:30 p. m. del
   10-11 propone el 10-11. Si la fecha llega vacía, el motor pone también la de
   Bogotá, y no la del servidor.
3. **La frase de abajo de los botones dice lo que de verdad pasó.** En la prueba de
   FAMISANAR: «El archivo lleva los 5 renglones. 1 va sin el código del servicio
   (SLNSERPRO): el DGH devuelve el archivo así; complételo antes de subirlo. 2 se
   completaron con un servicio de la misma factura: confírmelos. Están en «Para
   revisar» y en la hoja REVISAR del respaldo». Si todos llevan su servicio, lo dice.
4. **Los mensajes hablan de «usted».** Eran cuatro, no tres: «Escoja la entidad a
   mano», «vuelva a subir los archivos», «si lo tiene… Subió» y «Subió N archivos:
   deje uno».
- **Comprobado en vivo**, con los mismos archivos ficticios: las dos pruebas salen
  ahora con la regla incumplida en rojo y la frase con sus números, y a las 8:30
  p. m. propone el 10-11.
- **La guía** (3.8) dice ahora qué hace la pantalla con la celda vacía y qué dice
  debajo de los botones.

**De paso, lo que no cuadra:** otros seis sitios de la página vieja toman la fecha
de hoy en UTC, y después de las 7 p. m. ponen la de mañana:
- el nombre de tres archivos que se bajan: el XLSX de Historial, el Formato DGH y el
  CSV;
- la fecha «hasta» que propone la exportación al ERP;
- las vacaciones propias;
- la «capa de vida».

No los toqué: no eran parte del pedido. Se arreglan con la misma función
(`hoyBogota`).

**Arreglados después.** Yesid: «dale, arregle los seis y siga con Radicar
respuestas».
- Eran diez, no seis. Al buscar con más cuidado salieron tres más del mismo defecto:
  - la fecha «desde» de la exportación al ERP;
  - el caso de ejemplo de Analizar, que ponía la recepción en mañana;
  - el nombre del archivo de la importación masiva.
- El décimo es el «desde» de «Exportar glosas del mes», en el buscador rápido. Ese
  daba bien en Bogotá, pero se armaba igual de frágil.
- Ahora todos usan la fecha de Bogotá: `fechaBogota` y `hoyBogota`. La importación
  masiva es otra página y lleva la misma cuenta escrita en su sitio.
- La fecha y hora de Pre-auditoría ya estaba bien hecha: no se tocó.
- Una prueba nueva revisa que ninguna página del motor vuelva a tomar el día en UTC.

#### PENDIENTE

- **En el PC, con el próximo lote real de una entidad que todavía deja la celda vacía**
  (el Dispensario, por ejemplo): el resumen debe salir en rojo con esas facturas.

#### LO QUE SIGUE

- El siguiente botón del menú: **Radicar respuestas a glosas** (3 · Enviar), con sus
  pestañas.

#### CHANGELOG

- **La evaluación** no cambió código. **Los arreglos del mismo día:**
  - `tools/_cruce_dgh.py`: `verificar_reglas` tiene la regla 5 (ningún SLNSERPRO
    vacío). Una celda con solo espacios cuenta como vacía y no como código inventado.
  - `app/services/objeciones_dgh_service.py`: sin fecha, la de Bogotá
    (`ahora_bogota`); los mensajes en «usted».
  - `app/api/routers/objeciones_dgh.py`: el mensaje del resultado vencido.
  - `static/index.html`:
    - `hoyBogota`, nueva;
    - `objCargar` la usa;
    - `objLoQueFaltaDelServicio`, nueva;
    - el texto de «Reglas verificadas».
  - **Pruebas:**
    - `tests/test_frontend/test_lo_que_salio_en_la_prueba_de_objeciones.py`, nueva;
    - `tests/test_tools/test_cruce_dgh.py`: la celda vacía es regla incumplida (antes
      la prueba decía que no);
    - `tests/test_services/test_objeciones_dgh_service.py`: la factura que no está
      en el DGH, la fecha de noche y la de EMSSANAR;
    - `tests/test_services/test_lo_que_no_es_objecion_no_entra_en_silencio.py`: sus
      renglones de prueba llevan su servicio.
  - **Documentos:** `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.8).
- **Las otras fechas, después:**
  - `static/index.html`: `fechaBogota`, nueva. La usan el saludo del día
    (`iniciarCapaDeVida`), el caso de ejemplo (`cargarCasoEjemplo`), `exportarERP`,
    `cargarVacacionesPropias`, `exportXLSX`, `exportarFormatoDGH`, el CSV y
    «Exportar glosas del mes» (`_spotComandos`).
  - `static/importar-masiva.html`: el nombre del CSV.
  - **Prueba nueva:** `tests/test_frontend/test_la_fecha_de_hoy_es_la_de_bogota.py`.
- Lo que se usó para probar está en el scratchpad de la sesión, no en el repositorio:
  `objeciones/armar_archivos.py` (los archivos ficticios), `probar_objeciones.js` y
  los archivos que bajaron.
