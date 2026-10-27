### Consulta Normativa y Liquidador de tarifas: lo que se ve cuadra con lo que se calcula (27-10)

**Por qué.** Yesid mandó una captura de la pantalla «Consulta Normativa y Liquidador de Tarifas» y pidió: «vamos a trabajar en este apartado». Un lector revisó la pantalla de punta a punta. Probó el liquidador con el motor levantado, con una base de prueba y sin IA, y encontró defectos de plata en pantalla. Aquí se arregló lo que no pide decisión, porque reutiliza lo que ya usa el dictamen o aplica reglas que Yesid ya tomó. Lo que sí pide decisión quedó en la sección 7 de `docs/DECISIONES_DEL_AUDITOR.md` (P-119 a P-123).

**El liquidador.**
- **La tarifa pactada «SOAT −5 %» salía en $0**, resaltada como «lo que el hospital tiene derecho a cobrar». Ahora se calcula con la tarifa SOAT plena del CUPS y la regla de Yesid del 05-10: la radiografía 873420 de FAMISANAR da $94.900. Si el CUPS no tiene una sola equivalencia SOAT, no se escoge una: la pantalla dice el porcentaje pactado sin cifra. La columna «Factor» dice «SOAT −5 %» y no el código «SOAT_PORCENTAJE».
- **La tarifa de un contrato vencido salía como pactada.** Ahora sale gris, como «CONTRATO VENCIDO», con sus fechas y después de las demás. Con el contrato vencido la tarifa no se llama pactada (MG-06).
- **Las 84 tarifas propias escritas a mano.** Ahora salen con el valor oficial de la Resolución, el mismo que usa el dictamen. Antes 76 se recalculaban con el SMDLV aproximado, con hasta $6.900 de diferencia. Por ejemplo, el 890202H1 daba $108.600 y ahora da $109.000.
- **Otros arreglos de las propias:**
  - la cardioversión salía dos veces, una a $836.200 y otra a $835.900; ahora sale una vez, a $836.200;
  - el 890302 salía con la descripción de otro CUPS;
  - cada fila dice de qué resolución sale: la 054, la 124 o la 283 de 2026.
- **La fórmula escribe la cuenta que se hizo:** «8,25 UVB × $12.110 = $99.907,5 → $99.900; con SOAT −5 %: $99.900 × 95 % = $94.905 → $94.900». La de antes, «(1 + -5.0/100)», rehecha a mano daba $100 de diferencia en 1.475 casos. Ahora va en cada fila, y no solo la de la primera.
- **La cirugía.** La nota ya no dice que el total «es la suma» de las líneas. Las líneas van cada una a la centena y pueden diferir del total en $100 a $200. El total es el del contrato: apendicectomía con −5 %, $1.885.300.
- **La búsqueda por código.** El código se busca por el principio: escribir 21102 ya no trae la iridotomía 121102.
- **La pantalla:**
  - Enter ya busca;
  - con la sesión vencida sale un aviso claro, y no queda «Buscando…» para siempre;
  - dos clics ya no lanzan dos búsquedas;
  - el lector de pantalla anuncia los resultados;
  - dice «se muestran 30» cuando hay más;
  - la UVB y el SMDLV salen del servidor, y el SMDLV dice «aproximado» (P-100);
  - las cifras de arriba son las reales: 2.594 propias de las Res. 054, 124 y 283.

**La biblioteca de normas.**
- **El Art. 56 y el Art. 57 de la Ley 1438 tenían el título equivocado.** El índice decía «Plazo para formular glosas — máximo 30 días calendario» y «Carga dinámica de la prueba — 20 días hábiles». Ahora llevan el título del texto oficial que el motor ya tiene transcrito:
  - el Art. 56 es «Pagos a los prestadores de servicios de salud»;
  - el Art. 57 es «Trámite de glosas»: la entidad formula dentro de 20 días hábiles y el prestador responde dentro de 15.
- **«Art. 57» ya cuenta en la búsqueda.** Antes se botaba el 57, y la pregunta del propio ejemplo devolvía primero el Art. 105.
- **Avisa que la lista no está verificada.** La pantalla ahora dice que la lista no está verificada una por una y que hay que confirmar la norma antes de citarla. El código ya lo decía desde el 26-08; la pantalla no. Retirarla o no es decisión de Yesid (P-119).
- **Se quitaron dos recuadros** («Homologación CUPS» y «Códigos CUPS encontrados») que leían datos que el servidor nunca manda.

**El recuadro «Lo urgente de hoy».**
- **Los días se cuentan hoy,** con la misma regla de Vencimientos y de «Mis glosas». Antes usaba los días guardados el día de la importación: una glosa recibida hace un mes salía tranquila.
- **Usa los mismos estados cerrados que Vencimientos.** Una glosa ya radicada en el portal de la EPS ya no sale como crítica.
- **Los textos:**
  - ya no dice «su tasa cayó a 0,0 %» en un mes que todavía no tiene decisiones;
  - habla de usted (G-16), sin «Cerrá» ni «Atendé»;
  - quitó «SLA», la promesa «se archivan automáticamente», que ningún código cumple, y las rutas internas que le mostraba al auditor;
  - la plata sale con puntos: $10.000.000.

**Comprobado:**
- con pruebas nuevas que fallaban antes del arreglo;
- con las 92 del liquidador y las 20 de la biblioteca;
- con la verificación completa.

No se probó contra la base real del PC. Ahí falta contar cuántas tarifas «SOAT −%» guardadas en $0 hay, y cuántas glosas tienen la fecha vencida.

#### PENDIENTE
Decisiones de Yesid (sección 7, P-119 a P-123):
- **La lista de 132 normas sin verificar.** ¿Se retira y la biblioteca busca en el corpus verificado del dictamen (151 normas, 50 artículos con texto), o se deja con el aviso?
- **Cuál manda para lo pactado:** la tabla de tarifas contratadas, la malla o el contrato confirmado del share. ¿Y una casilla «Entidad» en el liquidador que llene sola el porcentaje del contrato vigente?
- **El SOAT 21106 «Comparativas…»:** al valor de la región se le agrega este. ¿Se muestra sumado (21102 + 21106) o suelto, como hoy? Es plata.
- **Liquidar 2025 y los contratos «SOAT SMLV»** (el Dispensario −20 %). El liquidador solo conoce la UVB de 2026, y faltan las unidades y la tabla oficial de 2025.
- **32 descripciones SOAT** salen mezcladas con la del código vecino por la lectura del escaneo de la Circular 047. Hay que releerlas contra el PDF, y confirmar de qué trata la Circular 030 de 2013.
- **La cirugía:** ¿basta la nota, o prefiere ver las líneas sin redondear para que sumen exacto?

Señalado sin decidir:
- **Una glosa ya vencida cuenta como crítica (0 días) en todo el motor:** el recuadro, Vencimientos y «Mis glosas». El plazo que se cuenta hoy nunca baja de 0, así que una vencida no se distingue de una que vence hoy. Se relaciona con P-95, cuántos días tiene el plazo.
- **Los colores del liquidador** siguen escritos a mano y no usan los de `sinac-ds.css`. En modo oscuro puede leerse mal, pero no se comprobó.

#### LO QUE SIGUE
- **En el PC, con solo lectura,** contar en `tarifas_contratadas`:
  - las filas «SOAT_PORCENTAJE» (antes salían en $0);
  - las filas con la vigencia vencida.
- **Contar las glosas abiertas** que traen fecha de recepción y quedaban mal contadas en «Lo urgente de hoy».
- **Con las respuestas de P-119 y P-120,** pasar la biblioteca al corpus verificado y poner la casilla «Entidad» en el liquidador.

#### CHANGELOG
- `app/api/routers/tarifa_liquidador.py`:
  - nuevas `_tarifa_pactada` (SOAT_PORCENTAJE con `base_soat_2026_de_un_cups` + `pactado_soat`, el vencido como `CONTRATO_VENCIDO`, `factor_texto`), `_cuenta_del_porcentaje`, `_cop`, `_numero` y `_texto_del_porcentaje`;
  - `_liquidar_soat` escribe las dos centenas;
  - `_liquidar_propia` toma el valor oficial de la tupla;
  - `_matchea` busca el código por el principio;
  - las propias del catálogo usan `descripcion_del_catalogo_propio` y `resolucion_del_catalogo_propio`, y no repiten el código IPS de la tabla escrita a mano;
  - la respuesta trae `total_mostrados` y `total_contratos_vencidos`.
- `app/services/tarifas_oficiales.py`: nuevas `descripcion_del_catalogo_propio`, `resolucion_del_catalogo_propio` y `nombre_de_la_resolucion`. `buscar_tarifa_propia_hus` las usa, sin cambiar lo que devuelve.
- `app/services/liquidador_cirugias.py`: la nota y la explicación de arriba del archivo.
- `app/api/routers/consulta_normativa.py`: títulos y palabras clave del Art. 56 y del Art. 57; `_tokens_consulta` arma «art N»; la respuesta trae `aviso`.
- `app/api/routers/usuarios.py` (asistente proactivo):
  - `dias_vivos` y `esta_en_juego`, con `motor_vencimientos.ESTADOS_CERRADOS`, en una sola consulta;
  - la tasa solo se compara con 3 o más decisiones en el mes;
  - los textos.
- `static/index.html`: el liquidador (Enter, 401, `_LIQ_BUSCANDO`, `aria-live`, `factor_texto`, CONTRATO VENCIDO, fórmula por fila, `liq-unidades`, cifras de arriba) y la biblioteca (aviso, sin los dos bloques que nunca llegaban, nombres escapados).
- Pruebas nuevas:
  - `tests/test_api/test_el_liquidador_dice_lo_que_cuesta.py` (10);
  - `test_la_biblioteca_no_contradice_la_ley.py` (4);
  - `test_lo_urgente_de_hoy_habla_claro.py` (4);
  - `tests/test_frontend/test_la_pantalla_del_liquidador.py` (11).
