### FAMISANAR: DGH suma los códigos de un servicio (25-11)

**El pedido.** Yesid subió a DGH el OBJECIONES del lote del 20-NOV, el que se
le entregó corregido ese mismo día, y DGH lo devolvió. Mandó `errores_3.xlsx`:
«me salieron estos errores pero como lo mismo que los otros corrigelo sin
quitar servicios».

**Lo que dijo DGH.** Todo era de la HUS0000582643 (documento 10):
- **6 mensajes de copago:** «El VALOR OBJECION no puede ser mayor al valor del
  servicio» ($2.655, $2.124, $2.832, $1.700, $6.196 y $7.968). El paciente
  pagó el 11,5 %.
- **2 mensajes de la rizotomía:** «El TOTAL de conceptos objetados al servicio
  031102H (9.488.680,00) es mayor que el valor del servicio (5.364.200,00)».
  - FAMISANAR glosó la RIZOTOMIA dos veces por $4.744.340, una con CL2301 y
    otra con SO2301. Su mismo texto dice que reconoce $619.860 y objeta
    $4.744.340.
  - Esto quiere decir que **DGH suma los códigos de un servicio**. El 23-11 se
    le dijo a Yesid que DGH medía cada glosa por separado, y por eso escogió
    «Dejar las dos glosas». Fue un error de Claude, y se le dijo.

**Lo que decidió Yesid:**
1. Sobre la rizotomía (pregunta con opciones): «Una, con la nota
   (Recomendado)». Queda la CL2301 por $4.744.340, con la nota «también está
   glosado por otro código (SO2301 $4.744.340), pero no se encuentra
   facturada la cantidad necesaria», y la SO2301 sale.
2. Con el primer archivo, que daba $15.199.228: «la glosa es por 19 y me da un
   archivo por 15». El archivo tiene que dar lo que glosó FAMISANAR.

**Lo que se hizo:**
- **El copago**, como en los otros lotes. El botón, con el archivo de errores
  en la casilla 3:
  - pone el tope en 10 renglones;
  - completa los $5.542 que no caben en un insumo que FAMISANAR no glosó
    (FMQ0089).
- **La rizotomía:** la SO2301 sale, y lo suyo se completa en la misma
  factura, como el copago:
  - $619.860 en la misma rizotomía, hasta lo que vale;
  - $2.990.855 en las tomografías 879201;
  - $775.968 en la estancia 129A02H;
  - $357.657 en la tomografía 879205.

  Por el copago van a lo mínimo que paga FAMISANAR (88,5 %). La CL2301 y la
  SO2301 quedan cada una por sus $4.744.340.
- **En el motor** (lo propuso Claude, falta que Yesid lo confirme):
  - La regla de los dobles (DGH-19) vale también con otro código por el mismo
    valor, cuando entre todos pasan lo facturado. Queda el primero del archivo
    y salen los demás hasta que quepa.
  - Lo que sale se completa:
    - primero en el mismo servicio, hasta su valor completo, porque así mide
      DGH el total;
    - después en el servicio de más cupo de la factura, también
      procedimientos y estancias, porque en los insumos no cabe;
    - con copago, a lo mínimo que paga la EPS. Si no hay mensajes de DGH, se
      usa el porcentaje más bajo.

    Va en BAJA a REVISAR como «COMPLETADO POR LA GLOSA REPETIDA».
  - Con valores distintos no se adivina cuál bajar: se avisa.
  - `verificar_objeciones_dgh` da ROJO cuando la suma de los códigos de un
    servicio pasa lo que vale, como DGH.
  - Los avisos de la pantalla ya no dicen que «cada glosa cabe sola».
  - El mensaje «El TOTAL de conceptos…» del archivo de errores se reconoce, y
    la pantalla dice si ya quedó dentro.
  - La pantalla no cuenta los «COMPLETADO POR LA GLOSA REPETIDA» como de la
    regla 3, igual que los del copago.
- Con los lotes del 11 y del 18-NOV no cambia nada: salen iguales, con y sin
  el archivo de errores.

**Lo que se entregó** (en el chat):
- `OBJECIONES_FAMISANAR_20112026.xlsx`, completo para volver a subir: 11
  facturas, 303 renglones, $19.943.568, igual a FAMISANAR factura por factura.
  - Sale VERDE en el verificador.
  - Va con `CRUCE_FAMISANAR_20112026.xlsx`, con 30 renglones en REVISAR.
  - Sin el archivo de errores, el botón da también $19.943.568, con las
    tomografías al 77 %.
- `OBJECIONES_FAMISANAR_19112026.xlsx` otra vez: 6 facturas, 76 renglones,
  $6.277.000, igual a FAMISANAR. Sale VERDE.
  - La SO0801 de las EMISIONES OTOACÚSTICAS y del TAMIZAJE NEONATAL, y la
    SO0201 de la CONSULTA DE URGENCIAS ($474.800), se completaron en la
    estancia 129A02H de la HUS0000583140.
  - El que se le mandó el 23-11 lo habría devuelto DGH igual.
  - Va con `CRUCE_FAMISANAR_19112026.xlsx`.
- En el chat se le habían mandado antes dos versiones que ya no sirven: el
  20-NOV por $15.199.228 y el 19-NOV por $5.802.200.

**El cargue pasó.** Yesid subió el OBJECIONES del 20-NOV de 303 renglones y
mandó el archivo: «esta paso sin errores». Es el mismo que se le entregó, celda
por celda. DGH recibió:
- lo completado en las tomografías y la estancia;
- el copago al 88,5 %;
- el POTASIO del IUM;
- la estancia que había caído en el catéter.

#### PENDIENTE
- Saber si el lote del 19-NOV ya se había subido. Si no, va el de hoy.
- Que Yesid confirme lo que propuso Claude:
  - la regla para todo servicio glosado así, no solo la rizotomía;
  - completar también en procedimientos y estancias.

#### LO QUE SIGUE
- En el PC de cartera, el arreglo llega solo cuando se fusione el PR. Si se
  necesita ya: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin bots corriendo).

#### CHANGELOG
- `tools/_topes_dgh.py`:
  - `aplicar_dobles(..., repetidos=)` → `_con_otro_codigo()`: el paso 2, la
    misma glosa con otro código;
  - `completar_los_dobles()`: lo de la glosa que sale, en la misma factura;
  - `RE_TOTAL_DGH` y `avisos_del_total()`: el mensaje del total de los
    códigos;
  - `aviso_de_los_dobles(..., completado=)`: el texto cubre los dos casos y
    dice si el archivo da el total.
- `tools/organizar_objeciones_famisanar.py`:
  - `ajustar_lo_que_dgh_no_deja()`: los dobles, el copago y lo completado, en
    ese orden;
  - `AVISO_DOBLE_GLOSA` (modo `--completar`) ya no dice que cada causal cabe
    sola.
- `tools/_cruce_dgh.py`: `avisos_de_valor()` dice que DGH suma los códigos.
- `tools/verificar_objeciones_dgh.py`: error «el TOTAL de los códigos de glosa
  de un servicio pasa su valor en DGH».
- `static/index.html`: `objLoQueFaltaDelServicio` no cuenta lo completado por
  la glosa repetida.
- Pruebas:
  - `test_topes_dgh.py`: dos cambiadas (decían «cada una cabe») y doce nuevas;
  - `test_cruce_dgh.py`: una cambiada;
  - `test_verificar_objeciones_dgh.py`: una cambiada y una nueva;
  - `test_famisanar_el_lote_del_20_nov.py`: la rizotomía de punta a punta, con
    un archivo de errores como el de DGH;
  - `test_objeciones_sube_los_errores_de_dgh.py`: la pantalla.
- Registro (`docs/DECISIONES_DEL_AUDITOR.md`): DGH-14, DGH-19, P-161 y «Ya no
  se hace».
- Guías: `docs/OBJECIONES_DGH_WEB.md` y
  `tools/README_organizar_objeciones_famisanar.md`.
