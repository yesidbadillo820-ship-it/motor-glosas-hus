### Las 130 mallas de conciliación de la Secretaría de Salud de Santander, unidas en el acta (19-10)

Yesid pidió, con sus palabras: «necesito unir todos estos 130 exceles y
llevarlos a la hoja de trabajo que estamos manejando nosotros y ahora después
de esto dejar un trabajo para el área de conciliación del motor y colocarle
algo para cuando sea así y envíen un trabajo de estos él abra una mesa de
trabajo, rellene los datos y deje lista el acta solo para descargar».

**Qué son esas mallas.**
- Están en `D:\USUARIO CARTERA\Downloads\130 ACTAS PARA FIRMA`, en dos carpetas:
  `RESPUESTA PARA ACTA OK 30 MALLAS` y `RESPUESTA PARA ACTA OK 100 MALLAS`.
- Hay una carpeta por radicado de la Secretaría, por ejemplo
  `RAD 1024 DE 2025 ok`. Cada una trae un PDF y un Excel `…_RTA MIA HUS.xlsx`.
- El Excel es la malla de la Secretaría: por cada factura dice, para cada
  bloque de glosa (base de datos, médica, odontológica y financiera), cuánto
  aceptó la IPS, cuánto aceptó la Secretaría (lo que levanta) y cuánto quedó
  sin conciliar.
- Las 130 tienen exactamente la misma forma: se comprobaron 29 rótulos en
  cada una.
- No traen datos de segunda ni de última instancia.

**Lo que se entregó (primera parte, ya):** el acta de la Secretaría llena.
- Los datos salieron de las 130 mallas, que Yesid subió en
  `MALLAS_SSD_130.zip` (1,7 MB), y del acta de la mesa
  (`ACTA Nº SIN NUMERO ESE HUS - SECRETARIA DE SALUD DE SANTANDER.xlsx`,
  142 renglones, 130 facturas).
- **Cuadra al peso.** Cada factura suma lo mismo en la malla y en el acta:
  $14.361.737 en total, con diferencia de $0 en las 130.
- **El resultado:**
  - la Secretaría levanta **$14.309.237** en 141 renglones;
  - el HUS acepta **$52.500** en un renglón (HUS0000363391, FA0602,
    «IPS ACEPTA GLOSA POR INSUMO NO FACTURABLE»);
  - ratificado: $0.
- **11 facturas** tienen 2 o 3 glosas en el acta que la malla suma en un solo
  bloque. En las 11 la Secretaría levanta el 100 %, así que no hubo que
  repartir nada.
- **El acta se armó con el código de la mesa del motor** (abrir la mesa,
  guardar cada renglón, exportar el Excel). La frase de cada renglón sale con
  las reglas MC-01 a MC-07, y el motor la vuelve a leer sin problema.
- **RADICADO / ACTA ENTIDAD:** va el radicado de cada malla (celda B5), por
  ejemplo 20250000001024 = RAD 1024 DE 2025.
- **El concepto del renglón aceptado se recortó, y esto lo propuso Claude:**
  la malla dice «IPS ACEPTA GLOSA POR INSUMO NO FACTURABLE». Se quitó
  «IPS ACEPTA GLOSA POR» para que la frase no lo repita. Queda: «… ACEPTA
  GLOSA TOTAL POR EL VALOR DE $52.500 POR CONCEPTO DE, INSUMO NO
  FACTURABLE.»
- **Respaldo:** `CRUCE_MALLAS_SSD_19102026.xlsx`, con la hoja LEEME y la hoja
  CRUCE (los 142 renglones y de qué malla salió cada uno). No lleva datos del
  paciente.
- **No se inventó nada:** el número de acta, la fecha de la conciliación, el
  periodo y las firmas no vienen en las mallas. Los pone Yesid en el motor.

**Lo que contestó Yesid (19-10):**
- **Renglón 1:** «el renglón 1 va levantado, como dice la malla». Queda como
  en el acta entregada.
- **La palabra de la frase:** «EPS LEVANTA». Ya estaba decidido en MC-15, y
  no se le debió volver a preguntar.
- **Número de acta, fecha, periodo y firmas:** «ya los pongo».
- Quedó anotado en `docs/DECISIONES_DEL_AUDITOR.md` como MC-18.

**La segunda parte, ya en el motor: las mallas llenan la mesa (19-10).**
- **Dónde:** en Conciliación → «Armar el acta (antes de la mesa)» hay una
  casilla 3, «Trabajo de conciliación de la entidad». Ahí se sube la carpeta
  de las mallas, varios Excel o un .zip. De una carpeta solo se suben los
  Excel: los PDF se quedan en el PC.
- **Cómo:** con la hoja de trabajo o el acta en la casilla 1, «Abrir mesa en
  pantalla» abre la mesa ya llena y lista para descargar.
- **En una mesa que ya está abierta,** el botón «Completar con las mallas de
  la entidad» hace lo mismo.
- **Qué hace el motor:**
  - lee cada malla por los títulos de sus columnas, no por la letra;
  - cruza cada glosa con su renglón por factura y valor;
  - escribe como si el gestor lo hubiera escrito en la pantalla, con las
    frases de siempre.
- **Lo que no hace solo, y lo deja en el parte:**
  - no pisa lo que una persona ya decidió;
  - no adivina entre dos renglones del mismo valor;
  - no reparte una malla que parte la plata entre aceptado y levantado;
  - no usa datos de segunda o última instancia;
  - no escribe cuando no cuadra con lo aceptado en la glosa inicial.
- **Comprobado con el caso real.** Las 130 mallas contra el acta de 142
  renglones: se llenan los 142, sin nada para revisar, con $52.500 aceptados
  y $14.309.237 levantados. Renglón por renglón (valores, frase y radicado)
  da lo mismo que el acta entregada en la primera parte: **0 diferencias**.
- **Cómo se construyó:** con un equipo de agentes que construyó, dos que lo
  revisaron buscando fallas (encontraron 17) y uno que las corrigió.
- **Dos reglas que corregí al probar con las mallas reales.** La primera
  versión solo llenaba 102 de los 142 renglones:
  - **18 iban a revisar por el código.** Las mallas escriben el código del
    manual anterior con su propia clasificación («6 08 - AYUDAS…» donde la
    hoja dice CL0801). Ahora, si la factura tiene una sola glosa de ese
    valor, es esa, y el parte dice el código de la malla.
  - **22 renglones (11 facturas) quedaban sin llenar.** La malla junta 2 o 3
    glosas en un solo bloque. Si la entidad mandó todo a una sola casilla
    (aquí, todo levantado), cada renglón va completo a esa casilla; si parte
    la plata, no se reparte solo.
- **La verificación completa salió VERDE:** 20.725 pruebas pasan y 81 se
  saltan. Hay 121 pruebas nuevas.

**Segundo lote: 194 facturas de migrantes (20-10).** Yesid mandó la hoja de
trabajo `HOJA_DE_TRABAJO_SECRETARIA_DE_SALUD_JHON_-MIGRANTES_194_.xlsm`
(201 renglones, $375.831.679 glosados) y 19 carpetas de radicados de 2022 a
2024 en `D:\USUARIO CARTERA\Downloads\194 facturas`. Subió las 32 mallas en
`MALLAS_SSD_194.zip` (1,9 MB). Diez de esos archivos eran actas por radicado
(ACTA_875 a ACTA_884, vacías) o tarifas de SOPORTES: no son mallas y no se
usaron.
- **La primera corrida con el motor fusionado llenaba 172 de 201.** Estas
  mallas más viejas traen cuatro diferencias, y se corrigieron en el motor:
  - **El radicado va dentro del rótulo**, en la misma casilla: «Radicado:
    2023P000000636 PART2 Lote: …».
  - **Lo que la IPS aceptó al responder la glosa (BQ) va dentro de su
    «VALOR ACEPTADO IPS».** Se descuenta lo aceptado en la glosa inicial de
    la hoja. Antes, 26 renglones iban a revisar sin necesidad.
  - **La observación trae la historia de las respuestas.** El veredicto se
    toma solo de la primera frase.
  - **El concepto de la frase** se arma con los tramos «IPS ACEPTA…». Antes
    había frases de más de mil letras.
- **Resultado:**
  - 190 renglones llenos y 10 que ya estaban aceptados completos en la glosa
    inicial;
  - 1 sin malla: HUS0000043232, código 849, una devolución de 2021;
  - ninguno para revisar;
  - el HUS acepta $98.721.591, la Secretaría levanta $116.504.670 y queda
    ratificado $151.533.026. Cuadra al peso con las mallas.
- **El lote de 130 sigue dando 0 diferencias** con los cambios.
- **Lo entregado:** el acta y `CRUCE_MALLAS_SSD_194_20102026.xlsx`, con LEEME
  y CRUCE.
- **Lo que queda para Yesid:**
  - 6 renglones con aceptación cuya observación no dice qué aceptó la IPS
    (ítems 25, 111, 117, 143, 170 y 177): «falta concepto»;
  - HUS0000290350: la malla dice $639.500 aceptados al responder y la hoja
    $1.639.500; vale lo de la hoja;
  - 2 renglones (13 y 178) donde la Secretaría levanta una parte y ratifica
    otra, sin aceptación del HUS. Por la regla de la mesa (MC-03), la frase
    dice solo «EN CONCILIACION EPS LEVANTA GLOSA».

#### PENDIENTE

- Que Yesid confirme lo que propuso Claude en MC-18: no pisar solo lo ya
  decidido en la mesa, y el recorte del concepto.
- **Lote de 194:**
  - si las actas van por radicado (ACTA_875 a ACTA_884) o una sola para las
    194 (se entregó una sola, como la hoja);
  - la frase de los renglones 13 y 178 (levanta una parte y ratifica otra).

#### LO QUE SIGUE

- **Después de fusionar y desplegar,** Yesid sube la carpeta `130 ACTAS PARA
  FIRMA` en la casilla 3, con el acta en la casilla 1. La mesa debe abrir con
  $52.500 aceptados y $14.309.237 levantados, sin nada para revisar. Así se
  comprueba en su PC (mandamiento 12).
- **El arrastre de una carpeta a la casilla 3** no se pudo probar con un
  navegador en el contenedor. Los botones «Escoger carpeta» y «Escoger
  archivos» son el camino seguro.

#### CHANGELOG

- `app/services/mallas_conciliacion_entidad.py` (nuevo):
  - `leer_mallas`: Excel y .zip, con topes contra el zip bomba y uno solo
    para todo el envío;
  - `ubicar_columnas`: por los rótulos de las filas 8 a 11;
  - `aplicar_a_mesa`: cruce por factura, valor y código, que no adivina;
    reparte la malla que junta glosas solo cuando todo va a una casilla;
    escribe con `mesa_conciliacion.guardar_linea`;
  - `concepto_de_la_observacion`: quita «EN CONCILIACION» e «IPS ACEPTA GLOSA
    POR».
- `app/api/routers/conciliacion.py`:
  - campo opcional `mallas` en `POST /conciliacion/mesa/abrir`;
  - ruta nueva `POST /conciliacion/mesa/{id}/completar-con-mallas`;
  - la lectura corre en otro hilo.
- `static/index.html`:
  - casilla 3 en «Armar el acta», con carpeta, archivos y arrastre;
  - botón «Completar con las mallas de la entidad» en la mesa;
  - el parte con `fmtCOP` y las listas de lo que no cruzó.
- `docs/CONCILIACION_MESA_Y_ACTA.md`: la sección «Las mallas de la entidad
  (Secretaría de Salud)».
- Pruebas:
  - `tests/test_services/test_mallas_conciliacion_entidad.py`, con mallas
    sintéticas de la misma forma de la real y datos inventados;
  - `tests/test_api/test_mesa_completar_con_mallas.py`.
