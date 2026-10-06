### Repaso de los bots de `tools/`: primer lote de arreglos, cada uno con su prueba (06-10)

**Qué pidió Yesid:** «quiero que le des un repaso a estos archivos, me ayudes
a mejorarlos, optimizarlos y subirles el nivel… corregir y demás», con la
lista completa de `C:\motor-glosas\repo\tools\` (unas 312 entradas).

**Cómo se trabajó.** Primero una revisión de todo lo que se puede revisar sin
gastar de más; después se arreglaron solo las fallas comprobadas, cada una con
una prueba que falla con el código de antes. No se reescribió nada que
funcione (regla del repo).

**Lo que se revisó en los 341 archivos de la carpeta (todos):**
- Los 192 programas de Python compilan, y no tienen errores con las reglas de
  GitHub.
- No hay contraseñas escritas en el código.
- Los 68 bots de doble clic (`.cmd` y `.bat`) llaman a archivos que existen.
- Las librerías opcionales (lectura de escaneados, Word, Excel por
  automatización) están protegidas: si faltan, el bot sigue sin esa parte.
- **11 archivos de la lista están solo en el PC de Yesid, no en el
  repositorio**, así que no se revisaron:
  - `consolidar.py`, `cruzar_cups_rechazados_dgh.py`,
    `revisar_aceptado_adres.py` y `REVISAR_ACEPTADO.cmd`;
  - `BUSCAR_CONSECUTIVO_GI.ps1`;
  - los datos `AUDITORIA_PAQUETE_31078_CUPS_CORREGIDO.xlsx`,
    `PAQUETE_31078_CUPS_CORREGIDO.xlsx` y los tres `FACTURAS YA
    OBJETADAS_RESPUESTAS` (.csv y dos .md);
  - `__pycache__`, que es la copia que Python arma solo y no se revisa.

**Lo que se arregló.** Yesid fusionó el PR #884 a los dos minutos de abierto,
con los arreglos 1, 3 y 4. El 2 y el 5 se subieron a la rama después: van en
el PR siguiente, el de esta nota.
1. **Objeciones del Dispensario: el valor salía diez veces más grande** (PR #884).
   - Pasaba con una celda con decimales: 29.159,4 salía 291.594, y 1.365,5
     salía 13.655.
   - Un «$ 16.600» escrito como texto tumbaba el bot con todo el lote.
   - Ahora usa el lector común de pesos, como los demás bots.
2. **El renglón «TOTAL» del pie del Excel entraba como una objeción** (PR
   siguiente), con «TOTAL» por factura, en **diez bots**: CAJACOPI, CAPITAL,
   MUTUAL, NORSALUD, SANITAS, VCO, Dispensario, FAMISANAR, SAVIA y SALUD TOTAL.
   - En la prueba, el total salía $6.500 en vez de $3.000, y el DGH habría
     rechazado el archivo entero.
   - Además, una fila con valor pero **sin número de factura** se saltaba sin
     avisar en siete de ellos, y en los otros tres entraba con la factura
     vacía.
   - Ahora el TOTAL no entra, y la pantalla dice cuánto trae y **si cuadra**
     con la suma de las objeciones, con la diferencia exacta. Así se habría
     visto lo de MUTUAL del 24-09 sin sumar a mano.
   - La fila sin factura se dice en pantalla, con su fila y su valor.
   - Y una regla nueva (la 4) revisa que todo renglón lleve su número de
     factura.
   - No cambia ningún valor ni quita ninguna objeción real. Es lo que habían
     encontrado los revisores del 06-10, comprobado ahora en los diez bots.
3. **`EXPLORAR_RIPS_ADRES.ps1` no corría** con «Ejecutar con PowerShell»
   (PR #884).
   - La raya larga «—» de un texto se volvía una comilla que lo cerraba antes
     de tiempo, porque el archivo estaba guardado sin BOM.
   - Se comprobó con PowerShell de verdad.
   - `organizar_trabajos_bots.ps1` escribía sus LEEME con «espaÃ±ol».
   - Los dos quedaron guardados con BOM.
4. **Los 12 `.bat` no tenían la regla de finales de línea de Windows**, que sí
   tienen los `.cmd`. Ya la tienen (PR #884).
5. **Tres bots del ciclo COOSALUD se cerraban sin dejar ver el error** (PR
   siguiente): «CORREGIR ERRORES DGH», «RESPUESTA TRAMITES DGH» y «HACER TODO
   COOSALUD».
   - Ahora dicen si falta Python y esperan.
   - Instalan openpyxl la primera vez.
   - Muestran entero un error inesperado.

**Comprobado:** cada arreglo con su prueba, que falla con el código de antes.
Son 79 pruebas nuevas en total. Las 1.182 pruebas de los bots de objeciones
siguen pasando. El gate local completo se corre sobre el estado final antes de
pedir la fusión, y su resultado queda en el PR. **Todo con
archivos armados a propósito:** falta un lote real de cualquiera de las diez
entidades que traiga su renglón de TOTAL (mandamiento 12).

#### PENDIENTE

- **Los 11 archivos que están solo en el PC:** si se quieren revisar, hay que
  subirlos al chat.
- **Lo que queda de lo que encontraron los revisores del 06-10**, para
  decisión de Yesid:
  - solo se lee la hoja activa del Excel; si la glosa está en otra pestaña se
    pierde;
  - MUTUAL: si una «*GCM» con código FA o TA tampoco se junta nunca;
  - EMSSANAR: la pantalla no muestra el «NO CUADRA» que sí dice la consola, y
    un segundo PDF de la misma factura se descarta sin aviso.
- **Una factura en celda combinada** hoy se avisa y no entra. Tomar la
  factura de la fila de arriba sería adivinar lo que el auditor ve; si el
  área lo quiere así, decirlo.
- **El repaso a fondo, programa por programa**, de las ~96.000 líneas de
  Python y ~13.000 de bots de Windows. Es caro: hay que leerlas todas. Se le
  propuso a Yesid por partes, empezando por los bots que manejan plata.

#### LO QUE SIGUE

- Fusionar el PR siguiente (arreglos 2 y 5). No toca la base de datos. El PC
  lo baja solo; para
  hacerlo al momento, con la sesión normal:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`.
- Con el próximo lote de cualquiera de las diez entidades, mirar en la
  pantalla de Objeciones DGH el aviso del TOTAL («cuadra» o «NO CUADRA»).

#### CHANGELOG

## Sesión 06-oct-2026 — Repaso de `tools/`, primer lote

- **`tools/organizar_objeciones_dispensario.py`**: `_to_int` usa
  `_dinero.a_entero`, y el lector del Excel le pasa el valor crudo de la celda
  (antes, `str(float)` sin el punto).
- **`tools/_cruce_dgh.py`**:
  - `es_renglon_de_total()`, `anotar_omitido()` (con `fila_excel` o
    `renglon`), `_donde()` y `avisos_de_omitidos()` (compara el último TOTAL
    que no es SUBTOTAL con la suma);
  - `verificar_reglas` regla 4: `CRNCXC` con al menos un dígito.
- **Diez bots `organizar_objeciones_*.py`**: sus lectores y armadores reciben
  `omitidos`; en su consola, `main()` imprime los avisos.
  - SANITAS: `verificar_columnas` deja el TOTAL fuera de la muestra.
- **`app/services/objeciones_dgh_service.py`**: `_avisar_omitidos()` en los
  diez armadores.
- **`static/index.html`**: «✓ Reglas verificadas» nombra la regla 4.
- **`.gitattributes`**: `*.bat text eol=crlf`; «GLOSAS ACEPTADAS.bat»
  renormalizado.
- **BOM UTF-8**: `EXPLORAR_RIPS_ADRES.ps1` y `organizar_trabajos_bots.ps1`.
- **Ciclo COOSALUD**:
  - los tres `.bat`: revisan Python, instalan openpyxl y dicen sus permisos;
  - `corregir_errores_dgh.py` y `respuesta_tramites_dgh.py`: `try/except` con
    la traza y la espera de Enter, y `_salir_con_aviso()` al importar.
- **Pruebas nuevas**:
  - `TestElValorDelExcelNoSeInfla` (5);
  - `test_los_bots_de_windows_abren_bien.py` (7);
  - `test_los_bots_no_se_cierran_sin_avisar.py` (13);
  - `test_lo_que_no_es_objecion_no_entra_en_silencio.py` (54).
