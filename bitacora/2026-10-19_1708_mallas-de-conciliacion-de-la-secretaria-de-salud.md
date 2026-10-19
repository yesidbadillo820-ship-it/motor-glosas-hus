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

#### PENDIENTE

- Que Yesid confirme lo que propuso Claude en MC-18: no pisar solo lo ya
  decidido en la mesa, y el recorte del concepto.

#### LO QUE SIGUE

- **Segunda parte, en construcción:** en Conciliación, subir las mallas (una
  carpeta, varios Excel o un .zip). El motor abre la mesa, la llena y deja el
  acta lista para descargar. Se va a probar contra estas 130 mallas reales: el
  resultado tiene que ser el mismo que el del acta entregada hoy.

#### CHANGELOG

- Sin cambios de código todavía (la primera parte se hizo con un guion de
  trabajo fuera del repositorio, sobre una copia del código de la mesa).
