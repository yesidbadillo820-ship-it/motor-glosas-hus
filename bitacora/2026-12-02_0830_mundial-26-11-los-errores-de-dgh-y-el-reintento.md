### MUNDIAL 26-11: los errores de DGH y el reintento (02-12)

Yesid subió a DGH el OBJECIONES de MUNDIAL del 26-11 (`OBJECIONES_2.xlsx`).
Era el que se le entregó el 01-12, con los 15 servicios que faltaban llenos
por él. DGH lo devolvió con `ERRORES_1.xlsx`: 32 renglones con «la cuenta por
cobrar no tiene asociado el servicio». Como DGH no guarda nada si hay errores,
se arma otra vez el archivo completo (DGH-01).

- **Los 15 servicios que llenó Yesid pasaron todos.**
- **El código SOAT funciona en MUNDIAL.** DGH lo aceptó en 96 renglones (38
  códigos distintos) y lo rechazó en uno solo: la glucosa 19490. Era lo que
  faltaba confirmar en P-124.
- **28 rechazos son de las dos facturas «MED»** (27 en la HUS0000584292 y 1 en
  la HUS0000576100), en códigos que Claude había tomado de otras facturas del
  export.
  - La cuenta de DGH sí tiene los códigos reales, y aceptó 13 de los de
    Claude.
  - Pero en 11 productos la variante no era la de esa cuenta: dipirona,
    diclofenaco, paracetamol, solución salina de 500 y de 250, jeringas de 10
    y de 20, enoxaparina, metoclopramida, extensión de anestesia y el clavo de
    Kirschner.
  - El export no dice cuál es la buena: el código sale de DGH.
- **4 rechazos eran celdas que había puesto el bot**, no Yesid. Se
  corrigieron con el servicio de esa misma factura que tiene el mismo nombre y
  el mismo valor en el export:
  - el oxígeno, V03AN01;
  - los electrodos, FMQ0952;
  - la glucosa y unos «otros conceptos» de $5.800, la glucometría 903883.
- **El primer reintento salió mal:** dejaba 28 celdas vacías y en amarillo,
  para que Yesid pusiera el código. Él lo devolvió: «dejo todo vacio e hizo todo
  mal revisa bien lo que ya antes se a manejado porque este archivo esta muy
  mal». Tenía razón: DGH-06 no deja ninguna vacía, y OT-06 dice cómo se
  completa. Quedó anotado en DGH-06.
- **Se entregó el reintento completo:** `OBJECIONES_SEGUROS MUNDIAL_26112026.xlsx`
  sobre el `OBJECIONES_2` de Yesid. Tiene 240 renglones y $25.949.602, ninguna
  celda vacía, y solo cambian esas 32 celdas de SLNSERPRO.
  - El paracetamol de $25.900 de las filas 156 y 180 va con el 20025495-3,
    que DGH aceptó en la fila 174. Queda con $290.800 de los $336.700 que trae
    la factura.
  - Los otros 25 de la HUS0000584292 van con el oxígeno V03AN01, un
    medicamento de esa factura que vale $349.800 y no tenía nada objetado.
    Queda con $338.256.
  - El clavo de la HUS0000576100 va con la placa FMO00976, que DGH aceptó.
    Queda con $2.027.459 de $3.754.600.
  - Todo va en REVISAR (hoja REVISAR del CRUCE), y ningún código pasa su tope.
  - Que se pueda completar así lo mostró el mismo cargue: en la 584292, DGH
    aceptó $17.400 en la glucometría, aunque MUNDIAL reclamó una sola de
    $5.800. El tope de cada servicio es el de la factura.
  - Las fechas siguen en 26/11/2026, como en su archivo.
- **Los 4 defectos del bot, arreglados** (Yesid, 02-12-2026: «dale, arregla
  los 4 defectos del bot»). El próximo lote de MUNDIAL ya no los repite:
  - el oxígeno (V03AN01) cuenta como medicamento;
  - «p/e.c.g» se busca como «ECG», sin letras sueltas;
  - «OTROS CONCEPTOS» se busca primero entre los servicios, por el valor;
  - la glucometría va con su CUPS 903883, y no con el SOAT 19490.

  Con los tres lotes reales de MUNDIAL, el 11-11 y el 19-11 salen iguales, y
  en el 26-11 cambian solo esas 4 celdas, a lo mismo que se puso a mano en el
  reintento.
- **El tope de cada variante, arreglado** (Yesid, 02-12-2026: «arregla lo del
  catéter FMQ0112 en el bot»). El bot le daba el catéter FMQ0112 a dos
  renglones de la HUS0000554611, y eso pasaba lo cobrado ($23.200 contra
  $11.600).
  - Ahora, si la variante que cruzó ya no tiene cupo, pasa a otra del mismo
    nombre y precio que sí tenga, primero la que ya usa el lote, y el renglón
    va a REVISAR.
  - Con los tres lotes reales, solo cambia la fila 122 del 26-11, al FMQ0114,
    que es lo que DGH aceptó. El aviso de tope del lote ya no sale.
- **El aviso del SOAT, al día** (Yesid, 02-12-2026: «arregla el aviso de
  primer cargue de MUNDIAL»). Ya no dice que es el primer cargue ni que se
  corra otra vez si DGH lo rechaza. Ahora dice que DGH aceptó el SOAT en el
  cargue del 26-11 (96 renglones), y que el verificador de OBJECIONES marca
  esos renglones en ROJO porque el export trae el CUPS, y que eso es lo
  normal.

#### PENDIENTE

- Subir el reintento completo. El oxígeno V03AN01 todavía no ha pasado en
  una cuenta de MUNDIAL. Si DGH dice que la 584292 no lo tiene asociado, esos
  25 renglones se pasan a la habitación 38134, que DGH ya aceptó en esa factura
  y tiene $1.507.600 libres.
- El bot sigue poniendo MED en las facturas «MED» (P-124). No se le enseña a
  homologarlas con otras facturas: el cargue mostró que la variante no se
  adivina.

#### LO QUE SIGUE

- Con la respuesta de DGH al reintento: confirmar el V03AN01 y cerrar el lote.

#### CHANGELOG

- `tools/organizar_objeciones_mundial.py`:
  - `es_suministro`: un código ATC (`_RE_ATC`) es un medicamento;
  - `_para_cruzar`: junta las siglas con puntos y quita «p/» y «c/» antes de
    buscar el nombre (lo usan `_cruzar_suministro` y `_completar`);
  - `_completar`: «00014 OTROS CONCEPTOS» no puntúa por sus palabras;
  - `construir_filas`: «00014» busca por el valor primero entre los servicios;
    la glucometría (`_es_glucometria`) va con `GLUCOMETRIA` (903883), sin el
    aviso de «procedimiento con el código del DGH»;
  - `codigo_soat`: si lo único homologado al SOAT en la factura es la
    glucometría, devuelve 903883 con `MOTIVO_GLUCOMETRIA`; `avisos_del_lote`
    no la cuenta como SOAT;
  - `lineas_para_verificar` y `topes_del_lote` no miden la glucometría como un
    SOAT: su tope es el del export.
  - `_variante_con_cupo` y el registro de lo objetado por código en
    `construir_filas`: lo objetado a un medicamento o insumo no pasa lo que se
    cobró por él (DGH-09).
  - `avisos_del_lote`: el aviso del SOAT dice que DGH lo aceptó y que el
    verificador los marca en ROJO por el CUPS del export.
- `tests/test_tools/test_organizar_objeciones_mundial.py`:
  `TestLoQueRechazoDgh02_12`: una prueba por defecto, otra que confirma que
  la glucosa de laboratorio sigue con el SOAT, y otra del tope de la
  glucometría. Con el código de antes fallan las 4 primeras.
  `TestElTopeDeCadaVariante`, 3 pruebas: el segundo catéter (con el código de
  antes falla), la que no tiene otra variante con cupo, y otro producto del
  mismo precio que no es variante.
  `TestElAvisoDelSoat`: el aviso ya no dice que es el primer cargue (con el
  código de antes falla).
