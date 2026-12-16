### lo pendiente del 15-12 lo decide Claude (G-75) (15-12)

**15-12-2026.** Yesid preguntó «QUE TENEMOS PENDIENTE». Claude le listó lo que esperaba su
palabra, y él contestó: «TODOS ESTOS CAMBIOS USTED MISMA LOS PUEDE DECIDIR E INCLUSO TOMAR
UNA MEJOR OPCION DE LA QUE YO TOMARIA ENTONCES CONTINUA CON LOS TRABAJOS». Quedó como
**G-75** en `docs/DECISIONES_DEL_AUDITOR.md`. Cada decisión de abajo dice «lo decidió Claude,
por G-75». Rama `opencode/pendientes-del-15-12`, sobre `motor-glosas` 3243a2664 (el #1529).

Lo que se decidió y se hizo:

1. **La página pública ya descuenta los festivos** (`static/glosas-a-tiempo.html`).
   - El simulador de plazos contaba de lunes a viernes y le pedía al visitante que sumara
     el festivo a mano. Con una glosa del 4 de diciembre de 2026, decía que vencía el 25 de
     diciembre, que es Navidad. El plazo de verdad vence el 29, porque el 8 y el 25 son
     festivos.
   - Ahora cuenta con la misma fórmula del motor (`app/services/festivos_colombia.py`). La
     prueba compara la página con el motor en cada uno de los 1.096 días de 2026 a 2028, y
     dan igual, con Semana Santa y los lunes festivos.
   - De paso salió un error que nadie había visto: el aviso «Le quedan N días hábiles»
     contaba desde la notificación, no desde hoy. A una glosa de hace una semana también le
     decía «Le quedan 15». Ahora cuenta desde hoy. El último día dice «Hoy vence el plazo» y
     el penúltimo, «Le queda 1 día hábil».
   - Las cinco pruebas nuevas fallan con la página de antes.
2. **El motor avisa cuando el año nuevo no tiene su salario mínimo o su UVB** (P-326).
   - Las cifras de 2027 todavía no han salido, y no se inventan.
   - Desde el 1 de enero, mientras falten, la franja amarilla de arriba de la página dice:
     «Falta cargar en el motor el salario mínimo (SMLMV) y la UVB de 2027. Mientras tanto,
     revise a mano toda liquidación de servicios de 2027.»
   - Inicio, en la página nueva, lo dice en un recuadro.
   - El aviso se quita solo el día que se cargan las dos cifras en `app/services/uvb.py`.
   - Quién las carga: Claude, apenas salgan el decreto y la resolución, cada una con su
     número y su fecha, como se hizo con las de 2026.
   - La prueba fija la fecha, así que no se vence sola.
3. **pypdf queda declarado** en `requirements-dev.txt`, en la versión 7.3.1, la que pasó la
   batería del 14-12. Sin él, las 17 pruebas del bot de notas crédito del ADRES se saltaban
   solas y la batería decía VERDE sin haberlas corrido.
4. **Lo que quedaba por decidir de la auditoría de Yesid** (P-311, en el registro, en
   `PROYECTO.md` y en la sección 4 de `docs/AUDITORIA_DEL_MOTOR_07122026.md`):
   - el plan va a la par de F14, y lo que falta medir (4.2) se mide en la misma visita al PC;
   - SQLite o PostgreSQL: se queda SQLite, salvo que con los datos de verdad la Bandeja, el
     tablero o la búsqueda tarden más de 2 segundos, o que el registro muestre «database is
     locked»;
   - la página vieja: se retira una pantalla solo si el mapa de uso de 30 días dice que
     nadie la usó y la página nueva tiene la suya. Va una por PR, y mientras tanto no se
     borra nada;
   - la CSP: se enciende pantalla por pantalla, cuando cada una se toque por otra razón.
     Bloquea de verdad cuando una sesión de prueba en el PC con `CSP_SOLO_AVISAR=1` dé cero
     avisos.
5. **El tablero al día:** la Fase 2b quedó marcada como hecha, porque sus cuatro partes se
   fusionaron el 14-12 (#1518 a #1521).

**Batería VERDE** (`bash scripts/verificar.sh` en 86f4e489d): 40.619 pruebas pasan y 110 se
saltan, en 31 min 25 s. El juego dorado pasa 347 de 347, y la cobertura de
`glosa_service.py` quedó en 88,62 %, con el piso en 88,30 %.

#### PENDIENTE

- **Cargar el salario mínimo y la UVB de 2027 cuando salgan** (P-326, ya decidido: lo hace
  Claude). Van del decreto y de la resolución del Ministerio de Hacienda, con su número y su
  fecha, en `SMLMV_POR_VIGENCIA`, `UVB_POR_VIGENCIA` y sus `FUENTE_…`.
  - Hay que ver también si sale una circular SOAT nueva para 2027.
  - Mientras tanto el motor lo avisa solo.
- **La lista de festivos del motor (`FERIADOS_CO`) llega hasta 2028.** No se tocó: la usan
  varias partes del motor y sirve hasta ese año. Antes de 2029 se saca de la fórmula, igual
  que la página pública.
- **En el PC:** el autodespliegue, la prueba de los topes de las descargas y la medición 4.2
  (con F14, en la misma visita).
- Fusionar el PR de esta rama (lo fusiona Yesid).

#### LO QUE SIGUE

- Con los números de 4.2, aplicar la regla de SQLite o PostgreSQL y anotarlo en P-311.
- Con el mapa de uso de 30 días (F8), armar la lista de las pantallas viejas que se pueden
  retirar, una por PR.

#### CHANGELOG

- `static/glosas-a-tiempo.html`:
  - la fórmula de los festivos (`pascua`, `alLunes`, `festivos`) y `esHabil` sin festivos;
  - lo que queda se cuenta desde hoy, con «Hoy vence el plazo» y «Le queda 1 día hábil»;
  - la ayuda ya no pide sumar el festivo a mano.
- `tests/test_frontend/test_la_landing_glosas_a_tiempo.py`:
  - el plazo del 4-12-2026 es el 29;
  - los 1.096 días de 2026 a 2028 contra `festivos_colombia`;
  - lo que queda a una glosa de hace una semana;
  - el último y el penúltimo día, con el reloj del navegador fijo en el 29-12-2026;
  - la ayuda.
- `app/services/uvb.py`: `cifras_que_faltan`, `aviso_de_las_cifras_del_anio` y
  `cifras_del_anio`.
- `app/api/routers/health.py`:
  - `GET /health` junta en `banner` el aviso de capacitación y el de las cifras del año;
  - `GET /health/detail` trae `cifras_del_anio`.
- `static/v2/v2-inicio.js`: el recuadro `#ini-sin-cifras`.
- `tests/test_api/test_el_motor_avisa_las_cifras_del_anio_que_le_faltan.py`: prueba nueva,
  con fechas fijas.
- `requirements-dev.txt`: `pypdf==7.3.1`.
- `docs/DECISIONES_DEL_AUDITOR.md`: G-75, y lo resuelto en P-311 y P-326.
- `PROYECTO.md`: la Fase 2b marcada, y las reglas de G-75 en las fases 3, 4 y 5 y al
  comienzo de la auditoría.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: cómo quedó cada punto de la sección 4.
