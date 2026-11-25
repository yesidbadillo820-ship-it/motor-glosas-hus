### FAMISANAR: DGH suma los códigos de un servicio (25-11)

**El pedido.** Yesid subió a DGH el OBJECIONES del lote del 20-NOV, el que se
le entregó corregido ese mismo día, y DGH lo devolvió. Mandó `errores_3.xlsx`:
«me salieron estos errores pero como lo mismo que los otros corrigelo sin
quitar servicios».

**Lo que dijo DGH.** Todo era de la HUS0000582643 (documento 10):
- **6 de copago:** «El VALOR OBJECION no puede ser mayor al valor del
  servicio» ($2.655, $2.124, $2.832, $1.700, $6.196 y $7.968). El paciente
  pagó el 11,5 %.
- **2 de la rizotomía:** «El TOTAL de conceptos objetados al servicio 031102H
  (9.488.680,00) es mayor que el valor del servicio (5.364.200,00)».
  - FAMISANAR glosó la RIZOTOMIA dos veces por $4.744.340, una con CL2301 y
    otra con SO2301. Su mismo texto dice que reconoce $619.860 y objeta
    $4.744.340.
  - Esto quiere decir que **DGH suma los códigos de un servicio**. El 23-11 se
    le dijo a Yesid que DGH medía cada glosa por separado, y por eso escogió
    «Dejar las dos glosas». Fue un error de Claude, y se le dijo.

**Lo que se hizo:**
- **El copago**, como en los otros lotes: el botón, con el archivo de errores
  en la casilla 3, pone el tope en 10 renglones y completa los $5.542 que no
  caben en un insumo que FAMISANAR no glosó (FMQ0089). Esa factura no pierde
  nada por el copago.
- **La rizotomía.** Se le preguntó y escogió «Una, con la nota (Recomendado)»:
  - queda la CL2301 por $4.744.340, con la nota «también está glosado por otro
    código (SO2301 $4.744.340), pero no se encuentra facturada la cantidad
    necesaria»;
  - la SO2301 sale y va a REVISAR como «NO VA EN EL OBJECIONES».
- **En el motor** (lo propuso Claude, falta que Yesid lo confirme):
  - la regla de los dobles (DGH-19) vale también con otro código por el mismo
    valor, cuando entre todos pasan lo facturado: queda el primero del archivo
    y salen los demás hasta que quepa;
  - con valores distintos no se adivina cuál bajar: se avisa;
  - `verificar_objeciones_dgh` da ROJO cuando la suma de los códigos de un
    servicio pasa lo que vale, como DGH;
  - el aviso de la pantalla ya no dice que «cada glosa cabe sola»;
  - el mensaje «El TOTAL de conceptos…» del archivo de errores se reconoce: la
    pantalla dice si ya quedó dentro de lo que vale el servicio.
- Con los lotes del 11 y del 18-NOV no cambia nada.

**Lo que se entregó** (en el chat):
- `OBJECIONES_FAMISANAR_20112026.xlsx`, completo para volver a subir: 11
  facturas, 299 renglones, $15.199.228. Sale VERDE en el verificador. Va con
  `CRUCE_FAMISANAR_20112026.xlsx`.
  - Queda $4.744.340 por debajo de la lista de FAMISANAR, que cuenta la
    rizotomía dos veces.
  - Los topes del copago son los mismos de antes de sacar la SO2301.
- `OBJECIONES_FAMISANAR_19112026.xlsx` otra vez, con la misma regla: 6
  facturas, 74 renglones, $5.802.200. Sale VERDE.
  - Salen la SO0801 de las EMISIONES OTOACÚSTICAS y del TAMIZAJE NEONATAL, y la
    SO0201 de la CONSULTA DE URGENCIAS de la HUS0000583140: $474.800.
  - El que se le mandó el 23-11 lo habría devuelto DGH igual.
  - Va con `CRUCE_FAMISANAR_19112026.xlsx`.

#### PENDIENTE
- El resultado del nuevo cargue del 20-NOV en DGH.
- Saber si el lote del 19-NOV ya se había subido. Si no, va el de hoy.
- Que Yesid confirme lo que propuso Claude: la regla para todo servicio
  glosado así, no solo la rizotomía.

#### LO QUE SIGUE
- En el PC de cartera, el arreglo llega solo cuando se fusione el PR. Si se
  necesita ya: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin bots corriendo).

#### CHANGELOG
- `tools/_topes_dgh.py`:
  - `aplicar_dobles()` → `_con_otro_codigo()`: el paso 2, la misma glosa con
    otro código;
  - `RE_TOTAL_DGH` y `avisos_del_total()`: el mensaje del total de los
    códigos;
  - `aviso_de_los_dobles()`: el texto cubre los dos casos.
- `tools/organizar_objeciones_famisanar.py`:
  - `ajustar_lo_que_dgh_no_deja()` usa `avisos_del_total()`;
  - `AVISO_DOBLE_GLOSA` (modo `--completar`) ya no dice que cada causal cabe
    sola.
- `tools/_cruce_dgh.py`: `avisos_de_valor()` dice que DGH suma los códigos.
- `tools/verificar_objeciones_dgh.py`: error «el TOTAL de los códigos de glosa
  de un servicio pasa su valor en DGH».
- Pruebas:
  - `test_topes_dgh.py`: dos cambiadas (decían lo de «cada una cabe») y cinco
    nuevas;
  - `test_cruce_dgh.py`: una cambiada;
  - `test_verificar_objeciones_dgh.py`: una cambiada y una nueva;
  - `test_famisanar_el_lote_del_20_nov.py`: la rizotomía de punta a punta, con
    un archivo de errores como el de DGH.
- Registro (`docs/DECISIONES_DEL_AUDITOR.md`): DGH-14, DGH-19, P-161 y «Ya no
  se hace».
- Guías: `docs/OBJECIONES_DGH_WEB.md` y
  `tools/README_organizar_objeciones_famisanar.md`.
