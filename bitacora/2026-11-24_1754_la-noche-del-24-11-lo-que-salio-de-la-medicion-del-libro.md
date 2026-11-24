### La noche del 24-11: lo que salió de la medición del libro (Claude Code)

**El encargo.** Yesid, al salir: «trabaja toda la noche… no pares y tienes permiso
para todo confio en tus decisiones», y «trabaja en todo el MOTOR COMO TAL revisa
codigo por codigo y que salga todo bien» (G-61). Antes había contestado cómo se
defienden las causales que más piden la IA (G-60). Todo va en el PR #1277, en
borrador, con su batería. No se fusiona sin él.

**La medición del libro del 17-11** (la corrió en el PC con el #1276, y subió
`MEDICION_DEL_LIBRO_20261124_1711.xlsx`):
- 1.164 grupos, 3.543 renglones, $ 511.595.529, en 8 minutos y sin errores;
- el motor solo contesta 275 grupos (26 % de los renglones);
- 889 grupos necesitan la IA (74 %).
- Tres causales de dos entidades son casi la mitad de la IA, porque repiten el
  mismo texto en todos los renglones:
  - SALUD TOTAL SO3601 (tope SOAT): 181 grupos de una sola factura, la
    HUS0000566818, por $ 170,9 millones;
  - FAMISANAR CO0701 y CO0601 (cobertura): 239 grupos.
- Sin contar los de la IA de mentira, el motor deja 5 grupos NO LISTO por su
  cuenta.

**Lo que se hizo:**
1. **El robot de GENESIS, v1** (G-59). Radica una glosa por corrida y pide
   escribir GUARDAR antes de guardar. El detalle está en
   `bitacora/2026-11-24_1633_…`.
2. **«Analizar todos» ya no separa la misma objeción por la cifra que la
   entidad le pega al final** («…FACTURA TOPE SOAT$47800»).
   - Pegada a la palabra, la cifra se quita siempre.
   - Con espacio, se quita solo si es el valor del renglón.
   - Con el Excel, el libro pasa de 889 a 679 análisis con la IA (210 menos), y
     la SO3601 de SALUD TOTAL queda en un solo grupo.
3. **La factura de compra del Dispensario** (los 4 dispositivos de osteosíntesis
   de la HUS0000574715). Ya salen en un solo escrito del motor, con el precio del
   Anexo 9 de cada código (DS-10). Tres causas:
   - la descripción oficial de la SO0601 (229 letras) pasaba el tope de 160 y se
     leía como otra objeción;
   - «material para cirugía» no se reconocía como la misma frase;
   - el texto del grupo no se entendía. Ahora lleva cada servicio con su valor.

   Lo que queda en la medición sin expediente es la fecha del servicio, que en el
   PC sale del RIPS (DS-15).
4. **La biblioteca de normas del motor**, con el texto de los escaneos firmados:
   - el Acuerdo 03 de 2018 (sus 8 artículos);
   - la Resolución 054 de 2026 (los arts. 36, 38 y 41; termina en el 41);
   - la 283 de 2026 (los arts. 37 y 40; termina en el 40);
   - el Decreto 887 de 2001, art. 1.

   El escrito de quemados pasa ahora el control con sus 11 citas verificadas; la
   HUS0000574344 salía con 57 % de confianza.
5. **La pantalla dice lo mismo que el papel:**
   - en quemados, el recuadro «Lo que el motor leyó» dice la tarifa del Acuerdo
     03 y no «SOAT PLENO»;
   - el panel de soportes ya no muestra «xml_cufe», «pde» ni «otro».
6. **Un error real en el código:** el análisis en segundo plano se lanzaba sin
   guardar la tarea, y podía perderse a mitad de camino (RUF006). Ahora se guarda
   hasta que termina.
7. La medición deja en el Excel el escrito que armó el motor, para ver por qué
   sale NO LISTO sin abrir la factura.

**Lo que se revisó y se dejó a propósito:**
- las 46 funciones dentro de ciclos que usan la variable del ciclo: se llaman en
  la misma vuelta;
- los 7 `open` en funciones asíncronas, que leen archivos chicos.

#### PENDIENTE
- **Cobertura de FAMISANAR (CO0701 y CO0601).** Yesid pidió «revisar en
  normativa que todo tenga la cobertura». El motor no tiene los listados oficiales
  del plan de beneficios: el Anexo 1 de la Res. 2765 de 2025, que es el de la UPC
  de 2026, ni el de exclusiones. Sin ellos, cada «está incluido» sería inventado.
  Hay que cargar esos listados primero.
- **El tope SOAT de SALUD TOTAL con las cifras.** Las cifras que relaciona la
  propia entidad apuntan a que el tope sí se agotó:
  - la factura del HUS de $ 35.009.352 pasa el tope de 2025 (701,68 UVT ×
    $ 49.799 = $ 34.942.962);
  - para afirmarlo hace falta el año del accidente y a quién se le facturó cada
    cuenta (aseguradora SOAT o ADRES), y eso está en los soportes de Y:.

  Se hace con la factura real en el PC.
- **El TA0601 de Mundial ($ 28, jeringa, FMQ).** El texto fijo de «TA sin
  contrato» dice «SOAT PLENA» de un insumo, y el control lo frena bien. El
  precio de los insumos lo fija un acto de la Gerencia (Acuerdo 03, art. 1,
  parágrafo segundo) que el motor no tiene. Qué se contesta lo decide Yesid.
- `test_seed_clausulas_al_arranque.py` falla cuando se corre solo, también en
  `motor-glosas` limpio. Dentro de la batería completa pasa. Ya estaba así: hay
  que hacerla independiente del orden.

#### LO QUE SIGUE
- Yesid revisa y fusiona el #1277 si la batería da VERDE, y corre el
  autodespliegue.
- El piloto de GENESIS con una glosa de un solo servicio.
- Volver a correr la medición del libro con el #1277 para ver la diferencia.

#### CHANGELOG
- `tools/responder_glosas_genesis.py` (v1, `--radicar`) y
  `tests/test_tools/genesis_de_prueba.html`.
- `app/services/respuesta_del_concepto.py`: `_sin_el_valor_del_renglon`,
  `sin_la_cifra_pegada`; `static/index.html`: `_loteObservacion` y
  `_textoDelGrupo`, con cada servicio y su valor.
- `app/services/factura_de_compra.py`: `renglones_del_grupo`, la descripción
  hasta 400 letras y «material para cirugía».
- `tools/medir_el_libro_sin_ia.py`: el texto del grupo igual al de la pantalla, y
  la columna «Escrito del motor».
- `app/services/normativa_completa.py`: Acuerdo 003/2018, Res. 054/2026 (arts. y
  título), Res. 283/2026, Decreto 887/2001.
- `app/api/routers/analizar.py`:
  - el recuadro de quemados;
  - `_nombre_del_soporte`;
  - `lanzar_en_fondo`.
- `app/services/bandeja_glosas.py`: `nombre_del_tipo`.
- `app/services/soat_pleno_reconocido.py`: `TARIFA_DE_QUEMADOS_EN_LA_PANTALLA`.
- Pruebas nuevas:
  - `test_la_factura_de_compra_del_grupo.py`;
  - `test_las_normas_del_hus_en_la_biblioteca.py`;
  - `test_preview_de_quemados_dice_la_tarifa_del_escrito.py`;
  - `test_el_analisis_en_fondo_no_se_pierde.py`;
  - los casos nuevos de agrupación (servidor y pantalla).
- `docs/DECISIONES_DEL_AUDITOR.md`: G-60 y G-61.
