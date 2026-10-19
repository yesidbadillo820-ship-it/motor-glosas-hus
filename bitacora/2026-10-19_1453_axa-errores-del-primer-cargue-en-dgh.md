### AXA: los errores del primer cargue en DGH y la segunda revisión del bot (19-10)

**Lo que pasó.** Yesid subió a DGH el `OBJECIONES_AXA_19102026.xlsx` (172
renglones, $23.595.888, con la fecha cambiada por él al 08-10). DGH devolvió
54 errores (`errorres_axa.xlsx`). Ninguno era de valor. Eran de dos clases:

- **Los 19 renglones de procedimientos** (capsulorrafia, neurolisis,
  reconstrucción vascular, TAC, RX, laboratorios, urgencias, interconsultas)
  llevaban el código del DGH (831207A, 042313, 383802A, 879910, 890426…). DGH
  contestó «la cuenta por cobrar no tiene asociado el servicio» en todos. La
  cuenta de AXA tiene los procedimientos por el código SOAT, igual que la del
  ADRES. Era lo que estaba pendiente en P-80, y el cargue lo resolvió.
- **35 renglones de medicamentos y materiales.** El código sí está en el export
  del DGH de la factura, pero DGH dice que no está en la cuenta de AXA (11) o
  que no se puede escoger (24). La factura vale $36.749.788 para AXA y el export
  suma $42.741.986: esos servicios parecen ser de la parte que no le toca a AXA.
  No se comprobó.

Los medicamentos, materiales y OPF que sí están en la cuenta pasaron con el
código del DGH.

**Lo que se entregó** (sin preguntar, porque el cargue ya había dicho qué
servía): `OBJECIONES_AXA_19102026.xlsx` corregido y completo (DGH-01), y su
`CRUCE_AXA_19102026.xlsx`.

- **133 renglones y $23.595.888: cuadra.** Antes eran 172 renglones. Ahora cada
  procedimiento va en un solo renglón, y salieron los códigos rechazados.
- **Los procedimientos van con el código SOAT que nombra AXA** (39118, 39105,
  14330, 21722, 39140…), cada uno con su valor. Así se acabó también la duda de
  las 2 interconsultas: el SOAT 39140 va en un solo renglón.
- **Ningún código rechazado.** Todos los demás códigos son de los que DGH
  aceptó en ese cargue, y ninguno lleva más de lo que DGH ya aceptó, salvo la
  placa FMO00974. La placa pasa de $1.535.702 a $2.375.204, y en el export
  vale $4.110.700. Si el próximo cargue contesta «El VALOR OBJECION no puede
  ser mayor…», es ese renglón.
- **Las fechas son las del 08-10** que Yesid había puesto.

**El segundo cargue (la noche del mismo día).** Yesid subió el archivo
corregido y DGH devolvió 8 errores (`errores_axaa.xlsx`). Pasaron 125 de los
133 renglones, incluidos todos los procedimientos con su código SOAT.

Los 8 rechazados son los **honorarios por grupo quirúrgico**: 39118, 39105,
39106, 39119, 39304, 39215, 39124 y 39111. En el manual SOAT se llaman
«Grupo 07», «Grupo 13» y así. En la cuenta de AXA, cada cirugía es un solo
servicio, el del código del procedimiento, y esos honorarios son partes de él.
DGH sí aceptó el código del procedimiento de esas mismas cirugías:

| Cirugía | Código del procedimiento | Honorarios que van con él |
|---|---|---|
| Capsulorrafia | 14330 | 39118, 39105 |
| Neurolisis | 13881 | 39106, 39119 |
| Reconstrucción vascular | 5160 | 39304, 39215, 39124, 39111 |

Se entregó otra vez el archivo completo. Sólo cambian 8 celdas: el código de
esos 8 renglones, que ahora es el del procedimiento de su cirugía. Cada renglón
de AXA se conserva con su valor. Lo que queda en cada código suma lo que vale
esa cirugía en el DGH:

- 14330: $380.400;
- 13881: $441.700;
- 5160: $4.074.200.

Sigue en 133 renglones y $23.595.888. Si el tercer cargue contesta «El VALOR
OBJECION no puede ser mayor…» en uno de esos tres códigos, la cuenta no tiene
la cirugía entera ahí.

**Cómo quedó el bot** (`tools/organizar_objeciones_axa.py`). Ya no se corrige a
mano, como pide DGH-14.

- El procedimiento va con su código SOAT. El tope es lo que AXA dice que se
  cobró por ese código, y el reporte dice qué servicio es en el DGH.
- El honorario o la sala por grupo quirúrgico va con el código del
  procedimiento de su cirugía. Ése es el renglón de AXA con el mismo texto.
  Si AXA no nombra el procedimiento, se usa el que da la homologación oficial
  y el renglón queda en REVISAR. Si tampoco hay, no va en el archivo, y se
  dice.
- Tiene la orden `--errores`. Con ella, el bot lee el archivo de errores de DGH
  y no vuelve a usar en esa factura los códigos que DGH no deja. La plata que
  llevaban se completa en otros medicamentos, materiales u OPF con cupo.

**La segunda revisión independiente** (dos revisores, más 7.100 lotes armados al
azar). La plata y los cupos aguantaron: nunca se pasó un cupo y nunca se perdió
ni se creó un peso. Pero salieron fallas. Se arreglaron todas, cada una con su
prueba, sin que cambiara el archivo de este lote. Solo la hoja REVISAR del
CRUCE tiene 7 avisos más.

- **El código de lo completado.** El resto de los medicamentos que caía en
  materiales o en la placa llevaba TA0701, el código de medicamentos. Ahora
  cada clase lleva su código aprobado: en este lote, TA0601 en los materiales y
  en la placa.
  - Nunca se completa en un procedimiento, ni donde AXA nombró el ítem y dijo
    que no queda glosa (el TRAMADOL 100, el ÁCIDO TRANEXÁMICO).
  - Si la causal no es de la lista aprobada, no se completa.
- **Un ítem que la factura no tiene caía en otro producto, como seguro.**
  - ÁCIDO TRANEXÁMICO caía en el ácido acetilsalicílico; AGUJA ESPINAL, en una
    hipodérmica.
  - LIDOCAÍNA CON epinefrina caía en la SIN epinefrina.
  - SOLUCIÓN SALINA 0,9 % de 250 ML caía en la de 100 ML, y los GUANTES 7 1/2
    en los de 7.

  Ahora se comparan las medidas por su unidad y se miran el SIN y el CON.
  Compartir sólo la primera palabra (ÁCIDO, AGUJA, SONDA…) no basta. Lo que
  no se confirma por el nombre no se carga, y se dice a qué se parece.
- **El ítem sin presentación.** La BUPIVACAÍNA sin más se carga en las dos que
  tiene la factura, como antes, pero ahora va a REVISAR para que se confirme.
- **Los códigos de glosa no se estiran a causales de otra lista.**
  - La causal de trabajo, si viene, manda sola.
  - TA0601 ya no sale para honorarios, derechos de sala o estancia.
  - CL5801 ya no sale para terapias, curaciones, sala, ayudantía ni honorarios.
  - «Incluido en la estancia», «no PBS» o «duplicidad» no son pertinencia ni
    incluido.
- **El texto de AXA cuando no viene la hoja DETALLE.** «DIPIRONA 2.5 G» ya no se
  corta en «DIPIRONA 2», y la lista del Art. 49 ya no se parte dentro de un
  «0,9 %».
- **La lectura.** Un renglón con su código SOAT y un texto que empieza por
  «TOTAL DEL ESTUDIO…» ya no se toma por el pie de TOTAL. Una glosa negativa ya
  no desaparece: queda en REVISAR.
- **Los pedazos de una cirugía** ya no le ganan el servicio a un cruce exacto.
- Dos avisos que decían algo falso quedaron bien escritos.

#### PENDIENTE

- **Que Yesid suba el tercer archivo completo** y confirme P-80: el SOAT en los
  procedimientos, los honorarios por grupo con el procedimiento de su cirugía
  y `--errores`. Lo propuso Claude.
- **La placa FMO00974** quedó con $2.375.204. Es más de lo que DGH aceptó en el
  primer cargue, pero menos que su valor en el export.
- **Para la respuesta a AXA:** los $3.918.343 que AXA glosa de más de lo que el
  DGH tiene en los ítems que nombra van, completados, en otros medicamentos,
  materiales y en las dos OPF.
- **Los 35 servicios que DGH no deja usar** parecen ser de la parte de la
  factura que no le toca a AXA ($42.741.986 en el export contra $36.749.788).
  No se averiguó.

#### LO QUE SIGUE

- Si el tercer cargue devuelve errores, se corre el bot con todos los archivos
  de errores: `--errores errorres_axa.xlsx errores_axaa.xlsx <el nuevo>`.

#### CHANGELOG

- **`tools/organizar_objeciones_axa.py`:**
  - `va_con_codigo_soat()`: el renglón que es un código del tarifario SOAT va
    con su propio código. El tope es lo cobrado (`_servicio_soat()`), y
    `_equivalente_en_el_dgh()` dice en el reporte qué servicio es en el DGH.
  - `leer_rechazados()` y la orden `--errores`: los códigos que DGH contestó
    como «no tiene asociado el servicio» o «no se encontraron servicios
    seleccionables» salen de esa factura. `construir_filas(..., rechazados=)`.
  - `es_tarifa_por_grupo()` (el nombre del manual empieza por «Grupo») y
    `codigos_en_la_cuenta()`: el código SOAT con que la cuenta tiene cada
    procedimiento. Es el suyo, o el del procedimiento de su cirugía. Si no,
    se busca con la homologación (`_cups_a_soat()`), como no seguro.
    `AVISO_EN_LA_CIRUGIA` y `AVISO_SIN_SERVICIO_EN_LA_CUENTA`.
  - `lineas_para_verificar()`: el export más los SOAT de la cuenta, con la
    misma regla, para que `verificar_reglas` no los vea como inventados. Lo
    usan el `main()` y la pantalla.
  - Lo completado, con `_codigo_para_completar()`. Un ítem conserva su código;
    lo demás lleva el de su clase (`_GRUPO_DE_LA_CLASE`, `_CLASES_DEL_CODIGO`)
    con la causa dominante (`_causa_dominante()`, `_causa_del_renglon()`).
    Nunca en un SERVICIO ni en lo `excluidos`. Se quitó `_codigo_dominante()`,
    que caía en TA0701/TA0601.
  - `servicios_del_item()`:
    - `_medidas()` por unidad, con la talla y las fracciones;
    - `_marcas()` SIN/CON y `_otro_producto()`;
    - `_CABEZAS_GENERICAS`, y la regla de la mitad, que ahora pide otra
      palabra o una cifra;
    - lo que no es firme ya no se carga (`AVISO_ITEM_DUDOSO`);
    - `AVISO_VARIAS_PRESENTACIONES`.
  - `codigo_de_glosa()`:
    - con la causal de trabajo sola, si viene;
    - `_NO_ES_LA_CIRUGIA` y `_OTRA_TARIFA`;
    - OSTEOSINTESIS sola ya no es un dispositivo, ni PROCEDIMIENTO sola es una
      cirugía.
  - `causa_del_item()`:
    - «incluido» sólo si es en el procedimiento;
    - `_OTRA_CAUSAL` (estancia, paquete, no PBS, MIPRES, duplicidad).
  - `items_del_texto()`:
    - la puntuación entre cifras no corta el nombre;
    - la referencia de «incluido» es la que escribió AXA.
  - `leer_axa()`: el TOTAL sólo con la factura, o sin código SOAT.
  - La glosa negativa queda como nota (`AVISO_GLOSA_NEGATIVA`), y los pedazos
    van con rango 0,5.
  - Avisos: `AVISO_RECOMPLETADO` dice «otro cruce», y hay uno nuevo,
    `AVISO_NO_CABE_COMPLETAR`.
- **`app/services/objeciones_dgh_service.py`**: `_filas_axa` agrega los SOAT de
  AXA a lo que revisan las reglas.
- **`docs/DECISIONES_DEL_AUDITOR.md`**:
  - P-80, con lo que contestaron los dos cargues;
  - OT-06, cada clase con su código y nunca en un procedimiento;
  - DGH-14, el caso de AXA;
  - dos entradas en «Ya no se hace».
- **Pruebas** en `tests/test_tools/test_organizar_objeciones_axa.py`. Se
  ajustaron las que esperaban el código del DGH en un procedimiento. Las nuevas
  son de los errores de los dos cargues y de cada falla de la segunda revisión: 169 en
  total en ese archivo.
- En `tests/test_services/test_objeciones_dgh_service.py`: el laboratorio de
  punta a punta va con su SOAT y las reglas pasan.
