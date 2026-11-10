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

#### PENDIENTE

- **Para Yesid:** si se arreglan:
  - la revisión de reglas que no ve la celda del servicio vacía, con la frase de
    abajo de los botones;
  - la fecha que propone después de las 7 p. m.;
  - los tres mensajes en «vos».
- Sigue pendiente lo de Analizar: que no le borre el paciente a la glosa guardada
  (`bitacora/2026-11-10_1150_prueba-y-error-de-analizar-glosa.md`).

#### LO QUE SIGUE

- El siguiente botón del menú: **Radicar respuestas a glosas** (3 · Enviar), con sus
  pestañas.

#### CHANGELOG

- Sin cambios de código: es una evaluación.
- Lo que se usó para probar está en el scratchpad de la sesión, no en el repositorio:
  `objeciones/armar_archivos.py` (los archivos ficticios), `probar_objeciones.js` y
  los archivos que bajaron.
