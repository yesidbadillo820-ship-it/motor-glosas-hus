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
- No hubo «NO ENCONTRADAS» ni «SIN_CLASIFICAR».

**La comparación (13-11, en el PC):** de las 28 repetidas, **26 son idénticas**
archivo por archivo (carpeta IMG, RIPS y CUV) y **2 son distintas**:
HUS0000563350 y HUS0000566256. El detalle quedó en
`COMPARACION_REPETIDAS_13-11-2026_1455.xlsx`, en la misma carpeta de Documentos.

**La limpieza (tercer comando, `limpiar_repetidas.py`):**
- Antes de mover, vuelve a comparar archivo por archivo; no se fía del Excel.
- **En las iguales:** mueve la copia «(2)» a la carpeta de al lado,
  `COOSALUD FACTURAS RADICADAS 13-11-2026 - COPIAS REPETIDAS (SE PUEDEN BORRAR)`,
  con un `LEAME.txt`. **No borra nada**, y se deshace devolviendo las cosas a
  su sitio.
- **En las distintas:** no las toca. Dice qué archivo sobra o cambió (tamaño,
  páginas, fecha y envío de cada copia) y qué dato cambió en el RIPS y el CUV.
  - Del RIPS solo muestra el valor de los datos administrativos (valor,
    código, autorización, fechas de atención, CUV).
  - Lo del paciente (documento, nacimiento, diagnóstico…) sale como «cambió»,
    sin el valor.
- Dice cuántas tienen el mismo número de envío en septiembre y en octubre. Con
  eso se sabe si es el mismo envío guardado dos veces o una factura radicada
  dos veces.
- Deja `LIMPIEZA_REPETIDAS_<fecha>.xlsx`, con lo que movió y a dónde.
- Si una factura tiene un PDF abierto, no se mueve: lo avisa, y basta con
  volverlo a correr. Corrido otra vez, no repite nada.
- **Comprobado aquí, con carpetas inventadas:**
  - una factura igual y dos distintas: un PDF de más, un PDF con más páginas,
    un RIPS con un valor cambiado y un renglón de más, y un CUV nuevo;
  - un archivo bloqueado, que la segunda corrida termina de mover;
  - una tercera corrida, que no hace nada;
  - un `Thumbs.db` de Windows, que no cuenta como diferencia;
  - el pegado del bloque en PowerShell.
- **La corrida real (13-11, 15:13, en el PC):**
  - Se apartaron las 26 iguales.
  - **28 de 28 tienen el mismo número de envío** en septiembre y en octubre
    (235293, 235604, 235524…). No son dos radicaciones: son los mismos envíos
    guardados en las dos carpetas. Que se hayan copiado a octubre al radicarlos,
    entre el 30-09 y el 01-10, es lo más probable, sin comprobar.
  - **HUS0000563350** (envío 235293): solo cambia el nombre de dos archivos. En
    septiembre se llaman `HUS63350.pdf` y `HUS63350.xml`, con el número mal
    escrito (le falta el 5); en octubre, `HUS563350.pdf` y `.xml`. Tienen el
    mismo tamaño (222 KB y 156 KB), las mismas 8 páginas y la misma fecha
    (15/09 10:51). El RIPS y el CUV son iguales. **En la carpeta de radicación
    de septiembre** (`\\Prime`) la factura sigue con el nombre mal escrito.
  - **HUS0000566256** (envío 235758): la de octubre trae además
    `PDE_900006037_HUS566256.pdf` (27 páginas, 2.501 KB, del 01/10 08:49). El
    PDE es la «Evidencia del envío del trámite respectivo» de la Res. 2284/2023
    (`app/services/informe_radicacion_y.py`); en el HUS ahí suele ir la
    autorización. Lo demás es igual.

**Para dejar una sola copia de esas 2 (cuarto comando, `dejar_la_de_octubre.py`):**
- Lo propuso Claude: en las dos, la de octubre trae todo lo de septiembre, más
  el nombre corregido o el PDE. Lo decide Yesid, y lo decide al correrlo.
- Primero comprueba **por contenido** (la huella de cada archivo, no el nombre)
  que todo lo de septiembre esté en octubre; si falta algo, no toca esa factura.
- Si está todo:
  - aparta la de septiembre en la carpeta de al lado, con «(septiembre)» en el
    nombre, y lo anota en el `LEAME.txt`;
  - a la de octubre le quita el «(2)».
- Al final dice cuántas «(2)» quedan y deja `DEJAR_LA_DE_OCTUBRE_<fecha>.xlsx`.
- **Comprobado aquí:** el caso de los nombres mal escritos, el del PDE de más,
  uno al que le falta un archivo (no lo toca), un archivo bloqueado a la mitad
  (la segunda corrida termina), una corrida de más y el pegado en PowerShell.
- **La corrida real (13-11, 15:22, en el PC):** Yesid la corrió, y con eso
  escogió la copia de octubre de las dos.
  - HUS0000563350: por la huella, `HUS63350.pdf` y `HUS63350.xml` de
    septiembre son el mismo archivo que `HUS563350.pdf` y `HUS563350.xml` de
    octubre. Solo cambiaba el nombre.
  - HUS0000566256: se quedó la de octubre, con el PDE (2.501 KB).
  - «Copias con «(2)» que quedan en la carpeta: ninguna». **Queda una sola
    copia de cada una de las 34 facturas** (33 subsidiadas y 1 contributiva).
  - Lo apartado está en `COOSALUD FACTURAS RADICADAS 13-11-2026 - COPIAS
    REPETIDAS (SE PUEDEN BORRAR)`, con su `LEAME.txt`. Yesid la puede borrar
    cuando quiera.

#### PENDIENTE

- Avisar en radicación (lo decide Yesid) que, en la carpeta de septiembre de
  `\\Prime`, la HUS0000563350 tiene dos archivos con el número mal escrito.
- **Lo que no cuadra:** `tools/asistente_conciliacion_dispensario.py` llama al
  PDE «Descripcion / detalle de prestacion», y el resto del motor lo llama
  «Evidencia del envío del trámite respectivo», como la Res. 2284/2023.
  Revisarlo cuando se toque ese bot.

#### LO QUE SIGUE

- Nada más en este frente. Si se vuelven a sacar facturas de radicación,
  avisar desde el principio que una factura puede estar en dos meses (el mismo
  envío guardado en septiembre y en octubre), para que no sorprendan las «(2)».

#### CHANGELOG

- `tools/clasificar_regimen_coosalud.py` → `RUTAS_RADICACION_DEFECTO`:
  - septiembre pasa a `\\Prime\radicacion_2026\9.SEPTIEMBRE 2026 - SOPORTES RADICACION`;
  - se agrega `\\Prime\radicacion_2026\11. NOVIEMBRE 2026 - SOPORTES RADICACION`.
  - Prueba: `test_las_rutas_por_defecto_traen_los_meses_como_se_llaman_hoy`,
    que falla con la lista vieja.
- `docs/DECISIONES_DEL_AUDITOR.md` → G-10: los mismos dos nombres, con la
  fecha y de dónde salen.
- Los servicios del motor (`soportes_autodiscovery_service.py`,
  `informe_radicacion_y.py`) no se tocaron: reconocen la carpeta de
  septiembre con año y sin año.
- Los tres scripts del PC (`sacar_facturas_coosalud.py`,
  `comparar_repetidas.py`, `limpiar_repetidas.py`) no se suben: llevan la
  lista de facturas o son de una sola vez. Quedan guardados en la carpeta de
  Documentos donde corrieron.
