### Glosas aceptadas de OCTUBRE 2026, en el formato oficial GFI-CAR-FO-18 (19-11)

**Qué pidió Yesid:** subió el «GFI-CAR-FO-18_FORMATO_GLOSAS_ACEPTADAS_POR_NOTAS_CREDITO_OCT_2026.xlsx»
y la «CIRCULARIZACIÓN DE GLOSAS 2026». Su pedido: «hacer el mismo trabajo que hemos
echo con las aceptaciones del acta por item y todo lo demas». Es el trabajo de cada
mes, con `tools/completar_tramite_glosas_aceptadas.py`:
- un párrafo por cada glosa aceptada del acta;
- el gestor del acta;
- la columna de novedades;
- el reporte REVISAR;
- una revisión hecha aparte.

**Lo nuevo de este mes: el formato cambió.** Ya no es el consolidado interno, sino el
GFI-CAR-FO-18 (hoja «FORMATO»):
- El encabezado viene en dos renglones, 6 y 7.
- La respuesta es la columna W, «RESPUESTA A LA GLOSA INICIAL Y/O ACTA».
- No hay columna de tipo.
- La herramienta se detenía: buscaba «RESPUESTA TRAMITE».
- Se le enseñó el formato. Lo de los meses anteriores sigue igual: las 35 pruebas que
  ya había pasan sin cambios.

**El resultado:**
- **139 filas:**
  - 78 de acta, con «NO. ACTA 895» y la respuesta vacía;
  - 61 de trámite, con el consecutivo de DGH y la respuesta ya escrita, que no se tocaron.
- **Las 78 de acta quedaron con respuesta.**
  - El número y la fecha del acta ya venían puestos y no se cambiaron.
  - 74 tomaron el texto de la circularización.
  - 4 lo tomaron de la observación de la propia nota (ver PENDIENTE).
- **Gestor en 74 filas:** Dianeyda Quintero Ropero 53, Iván Arciniegas 12, Andrés
  Cepeda 5, Johan Acuña 2 e Irma Janeth Ríos 2. Va en la columna AZ, y las novedades
  en la BA.
  - En este formato oficial van al final: insertar una columna en el medio correría
    todo el análisis de responsabilidad.
  - Lo propuso Claude, y se le dijo a Yesid en una línea.
- **Lo aceptado en el acta es igual a lo que acredita la nota en las 74 de 74**
  que salen de la circularización.
- **Lo ratificado se quitó solo**, aplicando la regla de septiembre («que solo vaya
  lo que se acepta»).
  - Fue en la fila 71, HUS0000344052, acta 904: tres líneas «EN CONCILIACION SE
    RATIFICA GLOSA POR…», de $96.838, $604.574 y $8.399.
  - Esa plata no la acredita la nota ($773.717).
  - Las tres líneas quitadas quedaron escritas en la novedad de esa fila.

**Comprobado:**
- Una revisión aparte rehízo las 74 respuestas leyendo la circularización a mano,
  sin la herramienta, y **coinciden letra por letra**.
- El archivo se comparó celda por celda contra el original. Solo cambiaron:
  - la W (78 celdas);
  - la AZ y la BA, que son nuevas.
- Siguen iguales:
  - las fórmulas (la Q es `=+O8-P8`);
  - el logo, los anchos y el formato condicional.
- Se pierden la configuración de la impresora y la cadena de cálculo, que Excel
  rehace solo.

**Entregado por chat:**
- «GFI-CAR-FO-18_FORMATO_GLOSAS_ACEPTADAS_POR_NOTAS_CREDITO_OCT_2026 - DILIGENCIADO.xlsx»;
- «… - REVISAR.csv», con 66 avisos.

#### PENDIENTE

- **Actas 896 y 914: no están en la circularización** (ni en GENERAL ni en
  CONCILIACIONES REALIZADAS). Las 4 facturas tomaron la respuesta de la observación
  de la nota y quedaron sin gestor. Hay que pedir que las suban, como pasó en agosto
  con la 858:
  - acta 896: HUS0000527174, HUS0000488897 y HUS0000388481;
  - acta 914: HUS0000429538.
- **Acta 899 con dos fechas en el mismo archivo.**
  - La circularización la registra el 22/10/2026.
  - La fila 70 dice 22/10, y la observación de su nota también.
  - Las otras 52 filas de esa acta (de la 78 a la 129) dicen 14/10/2026.
  - No se cambiaron: la fecha la confirma el área.
- **Acta 895, HUS0000471110:** la fila y la nota dicen 24/09/2026, y la
  circularización, 02/10/2026.
- **Acta 898, errores de digitación del texto**; la plata de la nota cuadra:
  - HUS0000445807: el texto dice $1.061.964 y el valor es $1.061.963;
  - HUS0000501530: el texto dice $10.548 y el valor es $10.584.

#### LO QUE SIGUE

- Lo que quedó de septiembre para la herramienta:
  - redondear los centavos de la novedad;
  - mostrar también en el Excel las fechas que no cuadran (hoy van solo al CSV);
  - avisar una glosa aceptada en dos actas.
- Lo de la línea ratificada y la fila de trámite vacía ya quedó hecho.

#### CHANGELOG

- `tools/completar_tramite_glosas_aceptadas.py`:
  - alias del GFI-CAR-FO-18 en `COLUMNAS_BD`;
  - encabezado en dos renglones (`_mapear_encabezados`, `localizar_hoja_y_encabezados`);
  - `encabezado_en_dos_renglones` y `_columna_nueva_al_final`, para el gestor y la
    novedad al final, combinadas en 6:7 y con el estilo del encabezado;
  - `RE_NUM_TRAMITE`: sin columna de tipo, el consecutivo de DGH es trámite y nunca
    se lee como acta (195911 daría la 1959);
  - la fila de trámite no se trabaja ni con la respuesta vacía, y va al CSV;
  - `sin_lo_ratificado()` y su aviso en la novedad.
- `tests/test_tools/test_completar_tramite_glosas_aceptadas.py`: 11 pruebas nuevas con
  el formato real de octubre y facturas inventadas. Fallan con la herramienta de antes.
- `tools/GLOSAS_ACEPTADAS_COMO_USAR.md` y la tabla de estado de
  `docs/HANDOVER_TRAMITE_GLOSAS_ACEPTADAS.md`.
