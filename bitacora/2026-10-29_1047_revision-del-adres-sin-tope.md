### Pre-auditoría: cuatro arreglos que salieron de revisar «el ADRES sin tope de cargas» (29-10)

**De dónde salió:** el cambio que deja cargar el envío del ADRES sin el tope
de 3 oficios (PR #995, nota `2026-10-29_1020_adres-sin-tope-de-cargas-por-envio.md`)
se revisó aparte, buscando en qué se podía romper. Salieron cuatro detalles,
todos de gravedad baja. Cada uno se reprodujo con una prueba antes de
arreglarlo.

**Lo que se arregló:**

1. **Dos personas cargando el mismo envío en dos oficios en el mismo
   momento.** El recuento que frenaba a la segunda solo miraba el tope, y el
   ADRES ya no tiene. La factura entraba dos veces con la misma ronda, y el
   primer oficio quedaba con un reingreso fantasma que no dejaba eliminarlo.
   - Ahora la segunda carga se detiene, para cualquier entidad, y el aviso
     dice «Otra carga del envío … entró al mismo tiempo en otro oficio».
   - Antes eso solo pasaba en la última carga permitida.

2. **Una fila vieja de otra entidad le ponía el tope al paquete del ADRES.**
   - Cuando facturación saca una factura de un envío, su fila vieja se queda
     en la fuente y el motor no la deja borrar.
   - Si esa factura era de otra entidad, el envío del ADRES volvía a tener
     tope de 3, para siempre y sin explicación.
   - Ahora esas filas rezagadas no cuentan para decidir si el envío es del
     ADRES. Las marca así el mismo motor: son las del aviso «quedó de un
     cargue anterior de la Radicación».
   - Si el envío de verdad trae facturas de otra entidad, el aviso las nombra:
     «El envío del ADRES no tiene tope, pero este trae también facturas de
     otra entidad: …».
   - La regla del envío mezclado la propuso Claude y sigue pendiente de que
     Yesid la confirme.

3. **Al quitar una carga, una factura SUBSANADA volvía como RADICADA.**
   - Caso: se quitaba la 4.ª carga (con la papelera o eliminando el oficio).
   - Le pasaba a una factura SUBSANADA con 0 devoluciones (radicada en cada
     vuelta del paquete, AD-15): el motor decidía el estado por las
     devoluciones. *Corregido el mismo 29-10:* aquí decía que las 60 del caso
     real tenían 0 devoluciones, y eso no estaba comprobado. Según la consulta
     de Yesid, la mayoría tiene 1 o 2, y a esas no les pasaba.
   - Ahora vuelven al estado que quedó grabado en su historial.
   - El defecto venía de antes y pasaba también con la 2.ª y la 3.ª carga.

4. **La vista previa decía «cargarlo aquí no moverá ninguna factura»** cuando
   la recarga traía una factura que facturación agregó al envío, y la carga sí
   la escribía. Ahora dice «entrarán N factura(s) para auditarse».

**Comprobado:**
- Tres pruebas nuevas del servicio, una ampliada y cinco de la pantalla. Las
  que tocan los arreglos fallan con el código anterior.
- La de las dos cargas a la vez usa una base en archivo, con dos conexiones
  de verdad, como en el PC de cartera.

**Lo que no se alcanzó a revisar:** la revisión tenía tres partes. Terminó la
de la carga, que es la de estos cuatro arreglos. Las de la pantalla y el
resto del motor se cortaron cuando el chat se reinició, y no se volvieron a
lanzar.

#### PENDIENTE

- Que Yesid vuelva a cargar los 60 envíos del ADRES y confirme. Sigue siendo
  la prueba con el caso real.
- Que confirme o cambie la regla del envío mezclado (sección AD-15 de
  `docs/DECISIONES_DEL_AUDITOR.md`, marcada «lo propuso Claude»).

#### LO QUE SIGUE

- Después de fusionar, actualizar el motor con
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal,
  sin «Ejecutar como administrador», sin bots corriendo).

#### CHANGELOG

- `app/services/preauditoria_service.py`:
  - `envio_sin_tope_de_cargas` ya no cuenta las filas de
    `facturas_de_fuente_rezagada`;
  - `_facturas_de_otra_entidad`, nueva: el aviso de tope y la vista previa
    (`facturas_de_otra_entidad`) nombran las facturas de la otra entidad;
  - `escribir_envio`: el recuento dentro de la transacción se detiene si
    `total_cargas > len(cargas) + 1`, para todas las entidades;
  - `_deshacer_facturas`: una que venía radicada vuelve con el
    `estado_resultante` de su evento.
- `static/preauditoria.html`, `previewEnvio`: cuenta las `nuevas` en el aviso
  de recarga y explica el tope del envío mezclado.
- Pruebas:
  - `tests/test_api/test_preauditoria.py`: tres nuevas en
    `TestElAdresNoTieneTopeDeCargas`, y una ampliada;
  - `tests/test_frontend/test_vista_previa_del_envio.py`, nuevo.
- `docs/DECISIONES_DEL_AUDITOR.md`: nota en la sub-decisión de AD-15.
