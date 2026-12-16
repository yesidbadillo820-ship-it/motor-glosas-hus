### E3 del lote: radicar por entidad la lista pegada (16-12) (Claude Code)

Yesid, el 16-12-2026, pidió que el motor «lea el excel, identifique el problema de cada glosa,
encuentre la solución y radique por lote». El E1 deja pegar la lista de facturas en la Bandeja,
y el E2 la analiza de una vez. Con este E3, esa misma lista se radica por entidad.

**Lo que se hizo:**
- **«Radicar estas por entidad»** en la franja de la lista pegada de la Bandeja, para quien
  puede radicar. Abre «Radicar respuestas por entidad» con solo las facturas de esa lista.
- **Arriba de esa pantalla dice «Solo las facturas de la lista pegada en la Bandeja (N)»**.
  Cada entidad cuenta y trae solo lo de esas facturas: la tabla, el paquete de PDF, el correo,
  el libro de radicación y «Ya las radiqué». Así, el correo de FAMISANAR no se lleva una
  factura LISTO de otro día que no estaba en la lista.
- **«Ver todas las facturas»** quita la lista y deja la pantalla como siempre.
- **Si ninguna factura de la lista tiene glosas abiertas**, la pantalla lo dice: puede que ya
  estén radicadas o cerradas.
- **Lo pegado que no trae ninguna factura no muestra nada.** Mostrar todo sería ofrecer radicar
  lo que no se pidió.
- **La guía de uso dice cómo se usa** (4.13 y la fila de «Pegar facturas»).

No se duplicó nada: «Radicar respuestas por entidad» usa la misma lectura de la lista y el mismo
filtro de la Bandeja (`facturas_de_la_lista` y `_de_las_facturas` del E1). Los frenos de
siempre siguen igual: el gestor ve solo lo suyo, y lo NO LISTO, lo ya radicado o lo que no tiene
respuesta no sale. Lo propuso y lo hizo Claude (G-75).

#### PENDIENTE

- **Probarlo en el PC** con la lista de las facturas por vencer: «Pegar facturas», luego
  «Analizar estas N» y luego «Radicar estas por entidad». Hay que ver que cada entidad muestre
  solo las de la lista (E4).

#### LO QUE SIGUE

- **E4: medir con las facturas reales.** Cuánto tarda cada una y cuántas quedan LISTO sin
  tocar nada.

#### CHANGELOG

- `app/services/radicacion_entidades.py`: `_de_la_lista(q, facturas)`. `resumen` y `lote`
  reciben `facturas`, la lista pegada como texto.
- `app/api/routers/radicacion.py`: el parámetro `facturas` en `/radicacion/entidades` y en
  `/entidades/lote`, hasta 300 facturas.
- `static/v2/v2-radicacion.js`: `mostrar(cont, params)` lee `facturas` de la dirección;
  `conLaLista` la manda al resumen y al detalle; la franja de arriba y el vacío propio.
- `static/v2/v2-bandeja.js`: el botón «Radicar estas por entidad» (`#bj-lote-radicar`).
- Pruebas: `tests/test_api/test_la_lista_pegada_se_radica_por_entidad.py`.
