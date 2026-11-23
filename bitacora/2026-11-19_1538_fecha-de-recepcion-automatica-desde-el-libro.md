### fecha de recepción automática desde el libro (19-11)

Después del piloto de la fecha real (GL-1722 quedó con 20-08-2026), Yesid pidió: «quitar
lo de las fechas mejor que no sea obligatorio colocarla en su lugar como yo subo el
excel ya deberia leer la fecha y traerla automaticamente». Quedó como PN-60, y cambia
PN-51 y PN-55 de la mañana.

**Lo que cambió.**
- **«Analizar glosa»** ya no exige la fecha de recepción. Si viene vacía, el motor la
  busca en el libro de recepción que ya se subió, por la factura (las reglas de PN-53),
  antes de escribir: así el escrito también puede decir si la entidad glosó tarde. En
  «Revise» dice de dónde salió la fecha, o por qué la glosa quedó sin fecha. La escrita
  a mano manda, y la del libro no cambia la que la glosa ya tenía.
- **La «Importación masiva»** ya no frena sin la fecha del lote. La vista previa dice
  para cuántas filas la encontró en el libro; al procesar, cada fila sin fecha la toma
  de ahí. «Reintentar» tampoco frena.
- **Al subir un libro de recepción**, al terminar la carga el motor les pone la fecha a
  las glosas que seguían sin ella y ya la encuentran. El resultado dice cuántas. Así las
  163 que faltaban del piloto la reciben con el próximo libro, sin correr `--arreglar`.
- Cada fecha que pone el motor queda en «Auditoría», con la glosa del libro de donde
  salió.

**Dos cuidados en el camino.**
- Si el análisis reutiliza una glosa que ya tenía su fecha (la misma glosa del libro, o
  una analizada antes con la fecha escrita), el motor no la cambia ni dice que la tomó
  del libro. Se comprobó con una prueba que vuelve a analizar la misma glosa.
- La primera batería salió ROJA: la búsqueda iba antes de que el motor leyera la factura
  del texto cuando el campo «N° Factura» va vacío, y el resultado cambiaba según se
  escribiera o no. Ahora va después. La factura que el motor lee de un rótulo y no está
  confirmada (puede ser la OTRA, la de una FA2702) no se usa para buscar.

**Cómo se comprobó.** Pruebas nuevas: 17 de la búsqueda para una glosa, 12 de
«Analizar», 9 de la Importación masiva, 3 de la carga del libro y 13 de las pantallas.
Las pruebas de PN-51 y PN-55 se reescribieron, porque la regla cambió, y se pusieron al
día tres que la suponían (la guía, el lote y el forense). Sin comprobar con lo real: en
el PC se verá con el próximo análisis sin fecha y el próximo libro.

#### PENDIENTE

- **Hecho en el PC (19-11, tarde):** el #1214 quedó fusionado y puesto. Las 164 de la
  lista ya tienen su fecha: sin fecha bajaron de 3.085 a 2.921, y la plata de
  $ 894.428.983 a $ 723.269.383. La diferencia, $ 171.159.600, es justo la de las 164.
  Quedan 2.892 sin número de factura y 29 sin glosa del libro de su factura (esas 29 la
  reciben solas cuando se suba su libro).
- P-233 (las 2.892 glosas sin número de factura) sigue abierta: sin factura, el libro no
  les sirve.
- Si el Excel de la Importación masiva trae una columna de fecha de recepción por fila,
  el motor todavía no la lee (solo la del formulario y la del libro). Falta saber en qué
  columna viene.

#### LO QUE SIGUE

- Lo que diga Yesid del PC con el cambio puesto.

#### CHANGELOG

- `app/services/fecha_de_recepcion_del_libro.py`: `fecha_para` (una glosa, una consulta
  de su factura), `_del_libro(db, factura=)`, `nota_de_la_fecha`, `TOMADA_DEL_LIBRO`,
  `QUEDA_SIN_FECHA` y `regla` en `poner_fechas`.
- `app/api/routers/analizar.py`: fuera `falta_la_fecha_de_recepcion` y su interruptor;
  `buscar_la_fecha_en_el_libro` antes de la IA y `avisar_de_la_fecha` después de
  guardar; `_persistir_y_responder(fecha_del_libro=)` no pisa la fecha que la fila
  tenía.
- `app/api/routers/glosas.py`: fuera el freno de la masiva (vista previa, procesar y
  reintentar); `fechas_del_libro_para_el_lote` y su aviso; cada fila toma la del libro;
  la carga del libro corre `poner_fechas` y lo dice en el resumen.
- `static/index.html` y `static/importar-recepcion.html`: sin lo obligatorio y con los
  avisos nuevos.
- Pruebas: `test_la_fecha_de_recepcion_sale_del_libro.py`,
  `test_la_fecha_de_recepcion_no_se_pide.py`,
  `test_importacion_masiva_sin_fecha_la_toma_del_libro.py`,
  `test_subir_el_libro_pone_las_fechas.py` y las dos de pantalla (renombradas desde las
  de PN-51 y PN-55). `tests/conftest.py` sin el interruptor
  `ANALIZAR_PIDE_FECHA_DE_RECEPCION`.
- Registro (PN-60, notas en PN-51 y PN-55, «Ya no se hace») y guía (3.5, 4.8, 4.21).
