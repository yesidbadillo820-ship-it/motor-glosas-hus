### Pre-auditoría: seis arreglos más, de la segunda revisión del ADRES (29-10)

**De dónde salió:** después de fusionar «el ADRES sin tope de cargas» (#995) y
sus cuatro arreglos (#1033), se hizo una segunda revisión aparte desde cuatro
frentes: los arreglos, dos cargas a la vez, la pantalla y el resto del motor.
Cada hallazgo lo revisaron dos verificadores: uno lo reprodujo y el otro miró
si se llega a él con los botones de la pantalla.
- **Cinco quedaron confirmados por los dos y tres de los dudosos se
  arreglaron.**
- **Solo dos los causaron los cambios de hoy:** el de la nota equivocada
  (punto 6) y el aviso del envío mezclado (punto 7). Los demás venían de
  antes, pero el paquete del ADRES, que vuelve una y otra vez, cae justo en
  ellos.

**Lo que se arregló:**

1. **Quitar una carga no devolvía el cupo de devoluciones.**
   - Caso: la factura se devuelve en un oficio y coordinación la quita (con
     la papelera, la ✕ del envío o eliminando el oficio) antes de generar el
     oficio de devolución.
   - El contador de devoluciones no bajaba: una factura devuelta 3 veces
     volvía BLOQUEADA con solo 2 devoluciones en su historial, y ya no se
     dejaba devolver nunca más.
   - Ahora descuenta esa devolución, igual que «Dejar pendiente».
2. **La vista previa y el Excel le ponían plazo VENCIDO a una SUBSANADA.**
   - Decían «siguen sin radicar» de las facturas radicadas tras subsanar,
     justo las del paquete del ADRES.
   - Ahora cuentan como radicadas («ya radicada»).
3. **El resultado de la carga de un envío no se veía.**
   - El motor lo escribía y enseguida volvía a pintar la ventana del oficio
     con el recuadro vacío.
   - Así se perdían «Cargado: N nuevas…» y las alertas de devoluciones.
   - Ahora el resultado queda a la vista.
4. **Al quitar con la papelera una factura del ADRES que venía radicada,** el
   aviso decía «volvió a su estado devuelto anterior», y había quedado
   radicada tras subsanar. Ahora dice el estado real.
5. **La factura que sigue pendiente en otro oficio** decía «resuélvala allá y
   después vuelva a escribir el envío aquí». Volver a escribirlo responde «ya
   fue cargado en este oficio». Ahora dice que coordinación tiene que quitar
   el envío de este oficio (✕) y volver a escribirlo.
6. **Corrección de una nota de esta misma mañana.** La nota
   `2026-10-29_1047_…` decía que las 60 facturas del caso real tenían 0
   devoluciones, y eso no estaba comprobado. Según la consulta de Yesid, la
   mayoría tiene 1 o 2. Se corrigió ahí mismo, y también en la descripción de
   la prueba.
7. **Coherencia del envío mezclado.** El aviso «trae también facturas de otra
   entidad» ahora mira las mismas filas que la regla del tope, sin las
   rezagadas.
8. **La vista previa ya no anuncia** «van a volver a entrar» de facturas del
   ADRES cuando la carga se va a rechazar (el envío ya está cargado aquí, o
   es un envío mezclado que llegó al tope).

**Lo que no se arregló, y por qué:** en PostgreSQL, dos recargas que no mueven
ninguna factura podían pasar las dos el recuento. El motor del HUS corre en
SQLite, ningún flujo real llega ahí y venía de antes.

**Comprobado:**
- 7 pruebas nuevas del servicio, 1 ampliada y 3 nuevas de la pantalla, que
  corren la función real de la página con node.
- Todas fallan con el código anterior y pasan con el nuevo.

**Ojo, lo que no cuadró en el trabajo:** la copia de trabajo de la primera
revisión se borró mientras sus verificadores todavía la usaban, porque se creyó
que esa revisión ya había muerto. Ellos la rehicieron y terminaron bien, pero
antes de borrar una copia hay que confirmar que nada la está usando
(mandamiento 2).

#### PENDIENTE

- Que Yesid cargue los 60 envíos del ADRES con el motor actualizado y
  confirme. Sigue siendo la prueba con el caso real.
- Que confirme o cambie la regla del envío mezclado (AD-15, marcada «lo
  propuso Claude»).

#### LO QUE SIGUE

- Después de fusionar, actualizar el motor con
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal,
  sin «Ejecutar como administrador», sin bots corriendo).

#### CHANGELOG

- `app/services/preauditoria_service.py`:
  - `_deshacer_facturas` descuenta `num_devoluciones` si la devolución se hizo
    en ese oficio;
  - en `preview_envio`, `dictamen_plazo` toma `SUBSANADA` como radicada;
  - `quitar_factura` devuelve `estado` y `estado_en_palabras`;
  - `_filas_vigentes`, nueva, la usan `envio_sin_tope_de_cargas` y
    `_facturas_de_otra_entidad`;
  - `_donde_quedo` cambia el texto de la factura pendiente en otro oficio.
- `app/services/preauditoria_excel.py`: en `_reunir`, la `SUBSANADA` cuenta
  como radicada para el plazo.
- `static/preauditoria.html`:
  - `commitEnvio` espera a `abrirOficio` y vuelve a escribir el resultado;
  - `quitarFactura` muestra el estado real;
  - `previewEnvio` usa la condición `bloqueado` para el anuncio del ADRES.
- Pruebas:
  - `tests/test_api/test_preauditoria.py`: clase `TestLaSegundaRevisionDelAdres`,
    `test_la_radicada_tras_subsanar_tampoco` y una prueba ampliada en
    `TestOficioQueYaCumplio`;
  - `tests/test_frontend/test_vista_previa_del_envio.py`: tres pruebas nuevas.
