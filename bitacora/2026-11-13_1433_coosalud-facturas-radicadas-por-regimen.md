### COOSALUD: 34 facturas sacadas de radicación, separadas por régimen (13-11)

**Qué pidió Yesid:** con la lista de 34 facturas de COOSALUD (HUS0000561709 a
HUS0000570682) y un pantallazo de una carpeta con «IMG» y «RIPS»: «sacarlas tal
cual estan y como se guardan en las carpetas de radicacion y ojala sacar las
subsidiadas aparte y contributivo aparte», buscando en las carpetas de
`\\Prime\radicacion_2026` que listó, «y me la dejes en documentos».

**Lo que se hizo:** un comando de PowerShell que se pega en el PC, en sesión
normal. Crea y corre un script corto:
`D:\USUARIO CARTERA\Documents\COOSALUD FACTURAS RADICADAS 13-11-2026\sacar_facturas_coosalud.py`.
- No se subió al repositorio porque lleva la lista de facturas adentro.
- Usa las piezas ya probadas de `tools/clasificar_regimen_coosalud.py`: el
  buscador de carpetas de radicación, la lectura del RIPS y el voto del régimen.
  - Ese bot no servía tal cual: saca la factura del servidor de facturación
    electrónica y aplana los soportes, y lo que se pidió fue la copia tal como
    está en radicación.
- **Solo lee** las carpetas de radicación. Copia a Documentos así:
  - la carpeta con el número de la factura se copia entera;
  - lo que está dentro de una carpeta `IMG` o `RIPS` conserva esa carpeta:
    `<régimen>\IMG\HUS…\` y `<régimen>\RIPS\HUS….json`;
  - si la misma factura está en dos sitios, la copia del mes queda con su
    nombre y la otra (por ejemplo, la de «Con inconvenientes») queda como
    «(2)». Ninguna pisa a otra.
- **El régimen** sale del tipoUsuario del RIPS: 04 es subsidiado; 01, 02 y 03
  son contributivo. Si el RIPS no está en radicación, se busca en el servidor de
  facturación electrónica (meses 202606 a 202611).
- Lo que no tiene RIPS queda en `SIN_CLASIFICAR`. Lo que no aparece en ninguna
  carpeta sale en rojo en el Excel como «NO ENCONTRADA».
- Deja el informe `INFORME_FACTURAS_COOSALUD_<fecha>.xlsx`, con un resumen y una
  hoja por factura: régimen, de qué RIPS salió, dónde estaba, a dónde se copió
  y cuántos archivos.

**Comprobado aquí, con carpetas inventadas:** las dos formas en que puede estar
guardada una factura, una factura en dos carpetas, un RIPS con usuarios de los
dos regímenes, un archivo suelto y una carpeta que no existe. También se simuló
el pegado del bloque en PowerShell. **Falta el caso real:** la corrida en el PC.

**Lo que no cuadra:**
- En su lista, la carpeta de septiembre es «9.SEPTIEMBRE 2026 - SOPORTES
  RADICACION». En el registro (G-10) y en la lista del bot de régimen es
  «9.SEPTIEMBRE - SOPORTES RADICACION», sin «2026». El comando busca en las
  dos, y la que no exista sale como «NO accesible».
- A esa misma lista del bot le falta «11. NOVIEMBRE 2026 - SOPORTES
  RADICACION».
- Se recorren también las carpetas que él listó aunque no sean de un mes:
  «Con inconvenientes», «contratos», «Radicacion Digital - Carpeta 2»,
  «recepcion», «Ruta_Hacia», «soportes_mesa», «A4B50F7CA328» y
  «EC36E4D56E0E». La de Radicación Digital trae 2024 y 2025 y puede hacer
  demorar la búsqueda.

**La corrida real (13-11, en el PC):**
- Aparecieron **las 34**: 33 subsidiadas y 1 contributiva (HUS0000563536).
  Ninguna quedó sin régimen ni sin encontrar.
- **La carpeta de septiembre se llama «9.SEPTIEMBRE 2026 - SOPORTES
  RADICACION».** La que no lleva «2026» salió «NO accesible». Es un hecho
  comprobado: G-10 y la lista del bot de régimen están desactualizadas.
- «A4B50F7CA328» y «EC36E4D56E0E» salieron «NO accesible»: o no son carpetas,
  o no se dejan leer.
- En «Radicacion Digital - Carpeta 2» hay una carpeta dañada:
  `…\2025\01. ENERO\EMSSANAR\LILIANA\ENV-205101 ESTA EN DEVOLUCION\ENV-205101-OK`
  («El archivo o directorio está dañado o es ilegible»).
- **28 de las 34 facturas están dos veces en radicación,** en septiembre y en
  octubre. Septiembre dio 84 hallazgos (28 × 3: la carpeta IMG, el RIPS y el
  CUV); octubre, 102 (34 × 3).
  - Se copiaron las dos: la de septiembre con su nombre y la de octubre con
    «(2)».
  - Yesid preguntó por qué salieron repetidas. Se le explicó y se le dio un
    segundo comando que solo lee (`comparar_repetidas.py`): dice, factura por
    factura, si las dos copias son iguales en contenido y de qué envío salió
    cada una.
  - Cuál copia se deja lo decide él.

#### PENDIENTE

- Que Yesid corra la comparación de las repetidas y decida cuál copia se
  deja: la de septiembre o la de octubre.
- Corregir G-10 y la lista `RUTAS_RADICACION_DEFECTO` de
  `tools/clasificar_regimen_coosalud.py`: «9.SEPTIEMBRE 2026 - SOPORTES
  RADICACION» y agregarle noviembre. Va en el siguiente cambio de código.

#### LO QUE SIGUE

- Con la salida del PC: revisar las «NO ENCONTRADAS» y las «SIN_CLASIFICAR».
