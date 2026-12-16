### E1 del lote: pegar la lista de facturas en la Bandeja (16-12) (Claude Code)

Yesid, el 16-12-2026, con el Excel de Cartera de las facturas por vencer, pidió que el motor
«lea el excel, identifique el problema de cada glosa, encuentre la solución y radique por
lote». Este es el primer paso (E1): pegar la columna de facturas del Excel en la Bandeja y
ver solo esas.

**Lo que se hizo:**
- **Botón «Pegar facturas» en la Bandeja**, junto a «Bajar la lista».
  - Se pega la columna del Excel tal cual: una factura por renglón, o separadas por coma o
    espacio.
  - Sirven HUS0000585496, HUS585496 o 585496, hasta 300. Lo que no es una factura
    entera (nombres, fechas, valores) no cuenta.
  - La bandeja muestra solo esas facturas, con las pestañas, los filtros y el orden de
    siempre. Las cifras de las pestañas también son las de la lista.
- **Una franja arriba dice qué pasó con cada factura:**
  - cuántas salen en esa pestaña;
  - cuántas están en otra pestaña o con otro filtro, con el botón **Ver en «Todas»**;
  - cuáles no están en la bandeja, con el botón **Copiar las que no están**.
  - **Cambiar la lista** y **Quitar la lista**.
- **La lista queda en la dirección de la página.** Al volver de «Analizar», o con «Atrás»,
  sigue puesta, y el enlace se puede compartir.
- **El gestor sigue viendo solo lo suyo**, aunque pegue una factura de otro: le sale como
  «no está». Coordinación ve todas.
- **La guía de uso tiene la fila del botón nuevo.**

Lo propuso y lo hizo Claude (G-75).

#### PENDIENTE

- **Probarlo en el PC** con el Excel de Cartera de las facturas por vencer: pegar la
  columna y mirar la franja.
- **La copia en Word de la guía** (`docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.docx`) no tiene todavía
  la fila nueva. Se pasa a Word con la próxima versión de la guía, como siempre.

#### LO QUE SIGUE

- **E2: analizar el lote de una vez**, en segundo plano. El botón «Analizar estas N» sobre la
  lista pegada, con avance, y que no repita lo ya analizado.
- **E3: radicar desde el lote, por entidad**, con lo que ya hace «Radicar respuestas por
  entidad».
- **E4: medir con las facturas reales**: cuántas quedan LISTO sin tocar nada.

#### CHANGELOG

- `app/services/bandeja_glosas.py`:
  - `facturas_de_la_lista` lee la lista pegada;
  - `_de_las_facturas` filtra con el índice `ix_historial_factura_norm`, en las tres formas
    en que se guarda la factura;
  - `lo_de_la_lista` dice en qué quedó cada factura.
  - `lista`, `ubicacion`, `resumen` (sin caché si hay lista) y `por_entidad` reciben las
    facturas.
- `app/api/routers/bandeja_glosas.py`:
  - el parámetro `facturas` en `/bandeja-glosas`, `/ubicacion` y `/resumen`, hasta 4.500
    letras;
  - `BandejaOut.lista_pegada`.
- `static/v2/v2-bandeja.js`:
  - `facturasDeLaLista`, la misma lectura del motor, comprobada con Node;
  - `pegarFacturas`, `usarLaLista` y `pintarListaPegada`;
  - `filtros.facturas`, que va en la dirección, en `rutaDeLaLista` (y con ella en la
    ubicación y el CSV) y en las cifras.
- Pruebas:
  - `tests/test_api/test_la_bandeja_con_la_lista_pegada.py` (12), y las 80 vecinas de la Bandeja (1.636) pasan;
  - `tests/test_frontend/test_la_bandeja_con_la_lista_pegada.py` (6).
