### Tarifa propia HUS: rige el catálogo institucional en los 4 CUPS (09-10)

**La decisión de Yesid (09-10):** en los CUPS 890202, 890302, 890402 y 908859
rige la tarifa del catálogo institucional (TARIFAS_HUS).

**Lo que pasaba:**
- Con un CUPS sin sufijo, el buscador probaba primero las variantes de
  subespecialidad (H1, H2…) de la tabla escrita a mano, y después el
  catálogo.
- Así, para «consulta de primera vez por otras especialidades» le entregaba
  a la IA y al texto fijo la tarifa de electrofisiología.

**Lo que cambió:**
- Con un CUPS sin sufijo, primero el catálogo institucional. Si alguien
  escribe el código exacto («890202H1»), se le sigue dando ese.
- Se comparó con el buscador viejo en los 2.669 códigos de las dos fuentes.
  **Cambian exactamente los 4:**

| CUPS | Antes | Ahora |
|---|---|---|
| 890202 | 890202H1 · $109.000 | 890202H · $254.500 |
| 890302 | 890302H1 · $109.000 | 890302H · $254.500 |
| 890402 | 890402H1 · $109.000 | 890402H · $103.900 |
| 908859 | 908859H2 · $1.252.500 | 908859H · $1.330.700 |

- La tabla escrita a mano y el catálogo no se contradicen en ningún otro
  código: de los 84 escritos a mano, 54 están en los dos con el mismo valor y
  30 solo a mano.

**Lo que no cuadraba, y que se arregló:**
- **890302.** La fila del catálogo es copia de la del 890202: dice «CONSULTA
  DE PRIMERA VEZ POR OTRAS ESPECIALIDADES», con el mismo valor.
  - El texto fijo que se radica habría dicho que el hospital tarifa una
    consulta de control como de primera vez.
  - Ahora el motor nombra ese CUPS con su descripción oficial: «CONSULTA DE
    CONTROL O DE SEGUIMIENTO POR OTRAS ESPECIALIDADES MÉDICAS».
  - **El valor ($254.500) no se tocó.** Se parece al de otras consultas de
    control del catálogo, pero no está comprobado: Cartera debe revisar la
    fila en TARIFAS_HUS.xlsx.
  - Una prueba revisa que ninguna consulta de control del catálogo salga
    como de primera vez. Hoy, solo el 890302 lo hacía.
- **Pre-auditoría.** Con el catálogo, el 890402 facturado a $109.000 (la
  tarifa de electrofisiología de la misma resolución) habría salido como
  BLOQUEO por sobrecobro.
  - El RIPS no trae el sufijo para saber cuál de las dos aplica.
  - Ahora no se bloquea lo que cabe dentro de esas tarifas oficiales.
  - Con un contrato manda el contrato, como antes.
- **El generador del catálogo** se quedaba con la primera fila de cada CUPS
  sin avisar. Ahora tiene un modo de solo lectura:
  `python tools/generar_tarifas_propias_hus_json.py --revisar RUTA\TARIFAS_HUS.xlsx 890302`.
  Lista:
  - los CUPS repetidos con código, valor o descripción distinta;
  - lo que hay hoy en el catálogo;
  - las filas de los CUPS que se le pidan.
  Con una opción mal puesta ya no regenera el catálogo; antes lo hacía y
  borraba la Res. 283.

**Revisión en contra:**
- 2 revisores y un verificador por hallazgo.
- Se confirmaron y se arreglaron, cada uno con su prueba:
  - la descripción del 890302 en el texto fijo;
  - el formato de pesos que cambiaba las comas del texto;
  - el bloqueo en la pre-auditoría (el verificador lo dejó como decisión; se
    arregló porque no cambia la decisión de Yesid: la defensa sigue usando
    el catálogo);
  - y tres endurecimientos de `--revisar`.

**Control local VERDE** (17.305 pruebas). El control se puso ROJO una vez: el
modo `--revisar` traía su propio formateador de pesos y ya existía
`_dinero.a_texto`. Se usa ese.

**Visto y no tocado (para un cambio aparte):**
- `DESCRIPCIONES_CUPS_2025` (app/services/homologador_cups.py, «catálogo
  curado de ~158 códigos») contradice la tabla oficial CUPS en **55 de 108**
  códigos comparables. Ejemplos:
  - 883101 dice «TAC de cráneo simple» y es RESONANCIA MAGNÉTICA DE CEREBRO;
  - 890202 y 890402 dicen «electrofisiología».
  Lo usan la pre-auditoría y el buscador de CUPS, y muestran nombres de
  servicio equivocados. El arreglo es que usen la tabla oficial.
- **La malla de contratos del motor es del 28-07-2026, y varios contratos ya
  vencieron:**
  - NUEVA EPS (31-03-2026);
  - COMPENSAR (03-04-2026);
  - COOSALUD subsidiado (30-04-2026);
  - SALUD MÍA (31-05-2026);
  - PPL, POLICÍA y SUMIMEDICAL (julio-agosto);
  - AURORA (31-08-2026).
  En el share hay carpetas de ASMET SALUD, PRECIMED y SECRETARÍA DE SANTANDER
  que la malla no tiene. Yesid pasó la ruta de «7. CONTRATOS Y MINUTAS».

#### PENDIENTE

- **Yesid, en sesión normal: el inventario de contratos** (comando en el
  chat del 09-10). Lista solo nombres, tamaños y fechas; no abre ningún
  archivo y no entra a «17. SOPORTES TRAMITE INICIAL». Deja
  `C:\motor-glosas\inventario_coordinacion.csv`. Con eso se ve qué contratos
  y otrosíes nuevos hay para poner la malla al día.
- **Cartera:** revisar la fila del 890302 en TARIFAS_HUS.xlsx (descripción y
  valor). Si me mandan el Excel, corro el `--revisar` y sale la lista completa
  de los CUPS repetidos.
- **Decisión de Yesid que sigue abierta:** ¿quién escribe la cuenta de la
  tarifa institucional del HUS, el motor o nadie? Es la causa de fondo de los
  5 NO LISTO de tarifa (bitácora del 08-10).

#### LO QUE SIGUE

- Con el inventario: cruzar los contratos del share contra la malla y pedir
  los documentos de los que vencieron o faltan.
- La pre-auditoría y el buscador de CUPS, con la descripción oficial (cambio
  aparte).

#### CHANGELOG

- `app/services/tarifas_oficiales.py`:
  - `buscar_tarifa_propia_hus`: el catálogo antes que H1/H2/H3, y la
    descripción oficial para `_DESCRIPCION_DE_OTRO_CUPS`;
  - `valores_de_subespecialidad` (nueva).
- `app/services/preauditoria_reglas_duras.py`: `regla_topes_tarifarios` no
  bloquea lo que cabe en las tarifas de subespecialidad del catálogo.
- `tools/generar_tarifas_propias_hus_json.py`: modo `--revisar`
  (`_filas_de_las_hojas`, `revisar`, `_imprimir_revision`) y la línea de
  comandos que no regenera con una opción desconocida.
- Pruebas:
  - `test_tarifas_oficiales.py` (el catálogo antes y la descripción);
  - `test_preauditoria_falsos_positivos.py` (la subespecialidad);
  - `tests/test_tools/test_revisar_catalogo_tarifas.py` (nueva).
