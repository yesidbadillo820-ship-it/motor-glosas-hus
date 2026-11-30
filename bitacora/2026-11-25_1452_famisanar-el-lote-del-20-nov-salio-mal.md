### FAMISANAR: el lote del 20-NOV salió mal del botón (25-11)

**El pedido.** Yesid mandó `OBJECIONES_6.xlsx` (lo que le dio el botón),
`SERVICIOS_FACTURADOS_DGH_24.xlsx` y `FAMISANAR_20_NOV.xlsx`: «famisanar me
sigue saliendo mal ayudame con esta».
- El lote son 11 facturas, 299 glosas, $19.943.568.
- El OBJECIONES del botón traía 298 renglones por $19.939.768, y
  `verificar_objeciones_dgh` lo daba ROJO: dos servicios glosados por más de
  lo que tienen facturado.
- El archivo que subió era exactamente lo que dio el botón: no traía nada
  llenado a mano.

**Lo que se encontró:**
1. **El POTASIO CLORURO de la HUS0000583234.** El DGH lo tiene con dos códigos:
   - el 211363-3, 4 ampollas por $15.200;
   - el 1P1061681002100, 3 ampollas por $11.400 (un renglón de 1 y otro de 2).

   FAMISANAR glosó 4 ampollas del RPT (su código U211363-03, que es el
   211363-3) y dos renglones del de SICMAFARMA (VND-000494), de $3.800 y
   $7.600, que son del 1P1061681002100.
   - El botón no reconocía el 1P1061681002100 como medicamento. Es un código
     IUM: una cifra, una letra y 13 cifras, distinto del CUM («211363-3»).
   - Por eso los dos del SICMAFARMA se completaron en el 211363-3, que ya
     estaba glosado entero. Quedaban $22.800 en un servicio de $15.200.
   - Después la regla de los dobles sacó uno de $3.800. Por eso faltaban
     $3.800.
2. **La estancia de la HUS0000581682.** «SE OBJETA ESTANCIA DEL 22 OCT POR
   INOPORTUNIDAD EN REALIZACION DE RMN», CL0101 por $438.400, cayó en el
   CATETER INTRAVENOSO 22, de $5.800: el cruce la tomó por el «22» de la
   fecha. Era un día de la INTERNACION 129A02H ($438.400 por día; la factura
   tiene 3).

Lo demás del lote estaba bien. Los dudosos de REVISAR se miraron uno por uno:
el electrodo, la PCR y el hemograma, la penicilina y la rizotomía.

**Lo que se arregló en el motor** (lo propuso Claude, falta que Yesid lo
confirme):
- El código IUM cuenta como medicamento, igual que el CUM.
- Un cruce débil (BAJA) que cae en un servicio de otra clase de la que dice el
  código de glosa no vale, si la factura tiene servicios de esa clase. El
  renglón se completa con uno de su clase, y REVISAR dice qué cruce se
  descartó. Un cruce ALTA o MEDIA no se toca.
- La FA0102 es de consulta, y la FA0105 no dice clase: las dos glosan lo
  «incluido en la estancia», no la estancia. Sin esto, la regla de arriba
  habría movido la GLUCOMETRIA de la FA0105 del lote del 11-NOV a la
  habitación.
- Vale igual al volver a cruzar un OBJECIONES ya armado (`--completar
  --recruzar`). Con el del botón, esa estancia seguía en el catéter.
- No se tocó el motor común del cruce (`_cruce_dgh.py`, DGH-17): el arreglo va
  en el bot de FAMISANAR.
- Con los lotes del 11, del 18 y del 19-NOV no cambia nada: salen iguales,
  con y sin el archivo de errores.

**Lo que se entregó** (en el chat):
- `OBJECIONES_FAMISANAR_20112026.xlsx`: 11 facturas, 299 renglones,
  $19.943.568, igual a FAMISANAR factura por factura.
  - Lleva fechas del 25/11/2026 (G-01). El botón había puesto el 20/11.
  - Sale VERDE en el verificador.
- `CRUCE_FAMISANAR_20112026.xlsx`, con las tres hojas de siempre y 15
  renglones en REVISAR.

**Dos avisos que quedan:**
- La HUS0000581569 y la HUS0000582643 tienen copago ($197.900 y $378.700). Si
  DGH devuelve el cargue con «El VALOR OBJECION no puede ser mayor al valor del
  servicio», se arma otra vez con el archivo de errores en la casilla 3.
- En la HUS0000582643, FAMISANAR glosó la RIZOTOMIA ($5.364.200) por CL2301 y
  por SO2301, $4.744.340 cada una. Iban las dos, porque así quedó el 23-11
  (DGH-19). *Ese mismo día DGH devolvió el cargue por esto: suma los códigos
  de un servicio. Se corrigió en
  `bitacora/2026-11-25_1520_famisanar-dgh-suma-los-codigos-de-un-servicio.md`.*

#### PENDIENTE
- ~~El resultado del cargue en DGH de este lote.~~ Pasó sin errores el mismo
  día, después de corregir los errores de DGH (ver
  `bitacora/2026-11-25_1520_famisanar-dgh-suma-los-codigos-de-un-servicio.md`).
- Que Yesid confirme lo que propuso Claude: la clase de la glosa también contra
  el cruce débil, el IUM como medicamento, y la FA0102 y la FA0105.
- Las clases todavía no conocen otros códigos de los exports: las vendas y
  máscaras (QX0065, AG01004) no cuentan como dispositivo, y los alimentos
  (ENSURE 150101, PROWHEY 160150) no cuentan como medicamento o APME. No
  apareció ninguno en un lote de FAMISANAR. Se mira cuando aparezca uno.

#### LO QUE SIGUE
- En el PC de cartera, el arreglo llega solo cuando se fusione el PR. Si se
  necesita ya: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin bots corriendo).

#### CHANGELOG
- `tools/organizar_objeciones_famisanar.py`:
  - `_RE_IUM` y `es_de_la_clase(..., "medicamento")`: CUM o IUM;
  - `_CLASE_POR_CODIGO`: FA0102 → consulta, FA0105 → sin clase;
  - `cruce_contra_la_clase()`: el cruce BAJA de otra clase no vale;
  - `construir_registros()` y `completar_objeciones_armadas()` lo descartan,
    completan y anotan en la traza «el cruce débil daba «…» (…), que no es de
    … como dice la glosa …» (`nota_del_cruce_descartado()`,
    `_anotar_descartados()`). Con `--recruzar`, lo que traía la celda se queda
    solo si es de la clase;
  - `_linea_de()`: el renglón del DGH de un código (lo usa `_codigo_del_dgh`).
- Pruebas: `tests/test_tools/test_famisanar_el_lote_del_20_nov.py` (20,
  nueva). Con el bot de antes fallan 11 de las 18 primeras. Las dos de punta
  a punta fallan igual que el lote real: un renglón de menos y la estancia en
  el catéter.
- Guías: `tools/README_organizar_objeciones_famisanar.md` (3 ter) y
  `docs/DECISIONES_DEL_AUDITOR.md` (OT-11).
