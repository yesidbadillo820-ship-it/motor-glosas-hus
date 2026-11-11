### Prueba y error de Glosas ADRES (10-11)

**Lo que pidió Yesid el 10-11-2026:** «dale, arregle los cuatro, nombres distintos y
siga con Glosas ADRES». Es el octavo botón de la prueba y error del menú (3 · Enviar).

**Cómo se probó, y su límite.**
- En la copia de prueba, como administración y como gestor.
- Con un paquete ADRES **ficticio** (el 99001): 9 glosas en 2 facturas. Lo arma el
  mismo armador de las pruebas del motor (`tests/test_api/test_glosas_adres.py`) y
  se cargó desde la pantalla, con «Cargar paquete».
- Solo se cargó el reporte del ADRES. No se probaron el archivo de facturas del
  paquete, el Excel de la macro, la bitácora del ajustador ni el reparto.
- Todo quedó en la base de la copia.

**Qué hace.** Reemplaza el Excel con macro del ADRES.
- Se carga el paquete: el reporte de glosas y, si los hay, el archivo de facturas,
  la macro, la bitácora del ajustador de detallados y el reparto del área.
- La lista de facturas a auditar muestra, de cada una:
  - las glosas y el valor;
  - el avance;
  - el estado.

  Los filtros son Pendientes, En proceso y Cerradas.
- Al abrir una factura salen:
  - sus cifras: glosas, valor glosado, aceptado y lo que sigue glosado;
  - las glosas, con lo que propone el sistema y la decisión del auditor («LA
    DECISIÓN ES SUYA, EL SISTEMA SOLO PROPONE»);
  - el valor aceptado, la observación técnica, el área y el centro de costos;
  - las causales que se repiten, para responderlas juntas;
  - el reparto de la causal 4506 entre FACTURACIÓN y PERTINENCIA;
  - el PDF de evidencia y «Terminar factura».
- **«Exportar Excel»** baja el paquete con 7 hojas: cómo leerlo, resumen, por qué
  nos glosan, por área y centro, por gestor, facturas y la Hoja1. La Hoja1 lleva las
  26 columnas de la macro sin tocarlas, y 12 del motor al final.
- **«PDF de todas (ZIP)»**: un PDF de evidencia por factura.

**Nota: 8 de 10. Se queda:** guía bien el trabajo de cada factura y explica lo que no
muestra.

**La prueba:**
- **Abre en 0,82 s.** Sin paquetes dice claro: «Todavía no hay ningún paquete
  cargado. Use "Cargar paquete" con el reporte del ADRES».
- **El paquete se cargó en 0,18 s:** «Paquete 99001: 9 glosas en 2 facturas».
- **La lista sale con 2 facturas, 7 glosas y $ 1.325.600.** Las 2 glosas totales no
  se cuentan como glosas a responder, y se avisa: «+1 de glosa total».
- **La factura abre en 0,05 s y explica lo que no muestra:**
  - el renglón de GLOSA TOTAL, que no se responde uno por uno ($ 12.000), con
    «Ver esos renglones»;
  - que no tiene detallado cargado, y por qué puede ser;
  - las 2 glosas de doble área (4506), con los botones para repartirlas.
- **Una factura que no existe:** «La factura HUS0000000999 no está en ningún paquete
  cargado».
- **El Excel** bajó en 0,17 s (23 KB) y **el ZIP** en 0,2 s, con un PDF por factura.
- **El gestor** ve y trabaja igual.
- **Sin errores** en la página.

**Lo que no cuadra:**
1. **La misma factura dice dos valores glosados.**
   - En la lista, HUS352890 dice $ 590.400: todo lo que glosó el ADRES, incluida la
     glosa total. Así lo dice el motor: «es la cifra que hay que defender y la que
     se compara con la oficial» (`listar_facturas` en
     `app/services/preauditoria_adres.py`).
   - Al abrirla, la tarjeta dice «VALOR GLOSADO $ 578.400 según el ADRES»: sin los
     $ 12.000 de la glosa total.
   - **Arreglo que propongo:** la tarjeta muestra la misma cifra de la lista, y
     debajo «de esto, $ 12.000 son de glosa total».
2. **Con un filtro puesto, los contadores mienten.**
   - Se pasó HUS311371 a CERRADA en la copia. Sin filtro dice bien: «Todas (2) ·
     Pendientes (1) · Cerradas (1)».
   - Con el filtro «Pendientes» dice «Todas (1) · Cerradas (0)»; con «Cerradas»,
     «Todas (1) · Pendientes (0)». Cuenta sobre la lista ya filtrada
     (`gaPintarLista`).
   - **Arreglo que propongo:** contar sobre todas las facturas del paquete, sin el
     filtro.
3. **Arriba salen las pestañas viejas «⚡ Mando · 📊 Tablero · 📄 Glosas ADRES».**
   - En el menú nuevo, Mando y Tablero son de «7 · Informes». Desde aquí funcionan
     como atajo: «Mando» lleva a `#/mando`, sin errores.
   - La guía (3.6) dice que son «las tres pestañas de este grupo», y en el menú nuevo
     no lo son.
   - **Arreglo que propongo:** quitarlas dentro de la página nueva, porque el menú
     ya lleva a Informes, y corregir la guía.

#### Arreglado el mismo día

Yesid: «dale, arregle los tres y siga con Conciliaciones».

1. **La tarjeta dice la misma cifra de la lista:** «VALOR GLOSADO $ 590.400 según el
   ADRES · incluye $ 12.000 de glosa total».
   - El resumen de la factura trae un dato nuevo, `valor_glosado_adres`: todo lo que
     glosó el ADRES, sumado igual que en la lista.
   - El de siempre (`valor_glosado`, sin la glosa total) sigue igual, como lo pide
     su prueba.
2. **Los contadores cuentan todas las facturas del paquete**, con o sin filtro: con
   «Pendientes» dice «Todas (2) · Pendientes (1) · Cerradas (1)».
   - **De paso, en el mismo filtro:** si el estado escogido no tenía facturas, la
     lista quedaba vacía y sin los botones, y «Ver todas las facturas» no quitaba el
     filtro. No había cómo volver sin recargar la página.
   - Ahora los botones siguen ahí, y dice «No hay facturas en estado EN PROCESO.
     Oprima «Todas» para verlas todas». «Ver todas las facturas» quita el filtro.
3. **Las pestañas viejas ya no salen dentro de la página nueva**: ni en Glosas ADRES
   ni en Mando y Tablero, donde repetían las pestañas de «7 · Informes». En la página
   vieja siguen como antes.

- **Comprobado en vivo**, en la copia de prueba, con el paquete ficticio y sin
  errores.
- **La guía (3.6)**:
  - ya no habla de esas pestañas;
  - dice qué cuentan los filtros y qué cifra muestra la tarjeta;
  - dice que «Ver todas las facturas» quita el filtro.

#### PENDIENTE

- Nada de esta pantalla.

#### LO QUE SIGUE

- El siguiente botón del menú: **Conciliaciones** (4 · Cerrar).

#### CHANGELOG

- **La evaluación** no cambió código. **Los arreglos del mismo día:**
  - `app/services/preauditoria_adres.py`: `consultar_factura` trae
    `valor_glosado_adres` en el resumen.
  - `static/index.html`:
    - `gaValorGlosadoAdres` y `gaNotaValorGlosado`, nuevas: la tarjeta;
    - `gaConteoEstados`, nueva, y `GA_LISTA_TODAS`: los contadores sobre todas las
      facturas;
    - `gaCargarLista` pide también la lista sin filtro;
    - `gaPintarLista` no pierde los botones;
    - `gaVolverALista` quita el filtro;
    - `pintarRepTabbars` no pinta dentro de la página nueva.
  - **Pruebas:**
    - `tests/test_frontend/test_lo_que_salio_en_la_prueba_de_glosas_adres.py`,
      nueva;
    - `tests/test_api/test_glosas_adres.py`: la tarjeta dice lo mismo que la lista;
    - `tests/test_frontend/test_glosas_adres_cantidades.py`: su banco de pruebas
      trae las dos funciones nuevas que usa `gaPintar`.
  - **Documentos:** `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.6).
- Lo que se usó para probar está en el scratchpad de la sesión, no en el
  repositorio: `adres/probar_adres.js`, `contadores.js`, `pestana_mando.js`,
  `verificar_arreglos.js`, el paquete ficticio `ADRES_FICTICIO_99001.xlsx` y las
  capturas.
