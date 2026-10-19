### MASIVO del LOTE 03 de COOSALUD para el Ing. Nelson (19-10)

Sigue a `bitacora/2026-10-19_1033_lote-04-coosalud-…`, donde quedó que el
LOTE 03 entró a DGH como las recepciones 196260 a 196270 y que para el MASIVO
faltaban el export de SEGUIMIENTO y la radicación del hospital.

**Lo que mandó Yesid:**
- el export de SEGUIMIENTO de esas recepciones (`RECEPCIONES_DE_OBJECIONES.xlsx`,
  34 columnas): 11 facturas, 486 ítems, $50.360.041;
- la orden de sacar la radicación de la BD de Cartera: «REVISAR ACA EN ESTE
  ARCHIVO QUE FECHA LLEVAN "Z:\SERVIDOR GLOSAS\F\RECEPCIÓN DE GLOSAS (NO
  ELIMINAR CARPETA)\BD GLOSAS Y RADICACION A SEPT 2026.xlsx"». Las 11 no están
  en la hoja GLOSAS_Y_DEVOLUCIONES del 13-10.

**Cómo se sacó la radicación.** Él corrió `sacar_de_bd_radicacion.py`, un
script que se le mandó por el chat (no está en el repositorio). Copia a un CSV
los renglones de la BD donde aparece alguna de las 155 facturas pendientes.
- Las 11 del LOTE 03 salieron en la hoja BD RADICACION. El renglón que sirve
  es el que tiene en FACTURA esa misma factura y NIT 900226715.
- Las radicaciones van del 22-04 al 14-05-2025.
- Con eso se armó `RADICACION HOSPITAL LOTE 03 (BD Cartera).xlsx`, que dice
  el renglón de cada una.

Ojo con el script. Tomaba la columna «Valor Factura» como si fuera el número de
la factura:
- para la HUS365100 trajo 3 renglones de otras entidades que tenían ese valor;
- para la HUS520200 trajo un renglón de 2021 de COOSALUD con otra factura.

Se corrigió en la noche, y la versión corregida se le mandó a Yesid con la
entrega v2. La que él tenía, la de la tarde, sigue con el error. Para el LOTE
03 no cambió nada: ahí se filtró a mano por la columna FACTURA.

**MASIVO v1 (tarde, ya reemplazado).** Contaba los días hasta la fecha de cada
glosa en VCO, «porque la BD no trae la recepción», y le daba de 329 a 354 días.
- Un verificador aparte no le encontró discrepancias.
- Una revisión en contra hecha después (36 revisores, cada hallazgo con 3
  escépticos) mostró que eso no es CO-04: la regla de Yesid cuenta hasta la
  recepción, y la de este paquete se conoce. Es el 09-10-2026, la FECHA
  RECEPCION de las otras 379 en la hoja del 13-10.
- Contar hasta la glosa dejaba además 208 ítems, de 7 facturas, con glosas de
  dos fechas juntas. Así venían ya en el OBJECIONES, y el número se contó con
  la misma regla del bot. En 47 de ellos, los días del texto no eran los de
  su glosa propia.
- El LEEME v1 decía «47 ítems» y «DGH junta», y las dos cosas estaban mal.

**MASIVO v2 (noche, el que va).** `MASIVO COOSALUD 19102026.xlsx`, mismo nombre.
- A la hoja de radicación se le agregó la FECHA RECEPCION 09-10-2026, la del
  paquete. Esa fecha la tomó Claude, y queda en el P-82 hasta que Yesid la
  confirme.
- Ahora cada factura tiene un solo número de días, de 344 a 359. Todo va
  RE9502, con aceptado 0 y fecha 19/10/2026.
- Dos verificadores ciegos lo dieron sin discrepancias. Lo que encontró la
  segunda revisión en contra (31 revisores) fueron frases del LEEME y de los
  documentos, y se corrigieron antes de entregar.
- Va con dos correos para el Ing. Nelson (CO-30):
  - el de siempre, si no le había mandado nada;
  - otro, por si ya le había mandado el v1, que dice que este lo reemplaza
    y le pide avisar si ya lo cargó.
- También va un LEEME nuevo y el script corregido.
- Entre el v1 y el v2, el código, los ítems y los valores son iguales. Solo
  cambia el número de días del texto; la fecha de radicación es la misma.

**Otros datos para él:**
- La hoja de Cartera da a veces 1 o 2 días menos que el bot. Pasa en 99 de
  las 379 del 13-10: las 87 radicadas en 2025 y 12 radicadas entre el 1 y el
  4 de enero de 2026. Las demás de 2026 cuadran exacto. No cambia ningún
  código.
- DGH guardó 486 ítems de los 490 renglones del OBJECIONES: son 2 menos en
  la HUS366393 y 2 menos en la HUS366738, y el valor cuadra al peso.
- En VCO, 8 de las 11 quedaron con RE9901. Las otras 3 tienen RE9502 en la
  planilla del 14-10, pero con la fecha de la factura como «radicación»
  (07 y 08-04-2025, con 368 y 367 días). En DGH va la de la BD (P-58).

**Arreglos en los bots:**
- `tools/respuesta_tramites_dgh.py` (PR #979, fusionado):
  - se caía al final si la carpeta de `--salida` no existía;
  - con una hoja de solo FACTURA y FECHA RADICACION decía «0 pasan de 20
    días hábiles» y luego sacaba todo RE9502.
- `tools/consolidar_coosalud.py` (el bot de VCO y del OBJECIONES) tenía el
  mismo aviso. Ahora los dos usan el mismo resumen: «N sin días ni FECHA
  RECEPCION en esa hoja: se cuenta… hasta la fecha de cada glosa».

#### PENDIENTE

- Que Yesid mande al Ing. Nelson el MASIVO **v2** con el correo que
  corresponda, y avise cuando quede cargado.
- **P-82:** que confirme la recepción del 09-10 para las 11 y si con otra
  factura que falte en la hoja se hace lo mismo.
- Que reemplace en el PC el `sacar_de_bd_radicacion.py` de la tarde por el
  corregido.
- **P-58:** qué se hace en VCO con las 8 del LOTE 03 que quedaron con RE9901,
  y con la fecha de las 3 con RE9502.
- Lo que seguía abierto del frente:
  - el LOTE 05 (ZIP de VCO de la HUS357770, la HUS364022 y la HUS364044);
  - el P-74 (9 sin servicios, 9 en saldo cero);
  - las 122 devueltas, que necesitan su propia respuesta.

#### LO QUE SIGUE

- Con la confirmación del cargue, anotar el LOTE 03 como cerrado en DGH.
- Si otra factura falta en la hoja GLOSAS_Y_DEVOLUCIONES, pedirle la hoja en
  una línea (CO-04) y ofrecerle sacarla de la BD, como en el LOTE 03, hasta
  que él decida el P-82.

#### CHANGELOG

- PR #979 (fusionado):
  - `tools/respuesta_tramites_dgh.py`:
    - `procesar()` crea la carpeta de la salida;
    - `main()` dice cómo se cuentan las facturas que no traen días.
  - `test_hoja_de_solo_radicacion_cuenta_hasta_cada_glosa_y_lo_dice`, que
    falla con el código anterior.
- Arreglos de la revisión en contra:
  - `tools/consolidar_coosalud.py`: `resumen_hoja_control()`, el resumen de
    la hoja de Cartera que usan los dos bots;
  - `tools/respuesta_tramites_dgh.py`: lo usa, y ya no importa
    `DIAS_HABILES_EPS`;
  - 2 pruebas nuevas:
    - `test_el_resumen_de_la_hoja_separa_las_que_no_traen_dias`;
    - `test_el_consolidado_de_vco_tampoco_dice_cero_con_hoja_de_solo_radicacion`.
      Con el código anterior, el consolidado dice «1 facturas, 0 pasan de 20
      días hábiles».
  - `tools/README_consolidar_coosalud.md` y `docs/CONTEXTO_COOSALUD.md`: qué
    hacer con una factura que no está en la hoja.
  - `docs/DECISIONES_DEL_AUDITOR.md`:
    - CO-04: el renglón de la BD que sirve y los días hasta la recepción del
      paquete, marcados como propuesta de Claude, y lo que ya no se hace;
    - P-58: lo que dicen VCO y DGH de las 11;
    - P-82, nuevo: que Yesid confirme la recepción.
  - `bitacora/2026-10-19_1033_…`: del PENDIENTE se quitó lo que Yesid ya
    mandó, y se dejó lo que sigue faltando: el estado en VCO de las 97 y la
    recepción de las 9 «sin servicios».
