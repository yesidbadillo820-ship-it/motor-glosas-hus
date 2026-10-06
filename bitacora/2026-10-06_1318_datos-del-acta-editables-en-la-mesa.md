### Los datos del acta (NIT, razón social, número, fecha y periodo) se escriben en la mesa (06-10)

**Qué mandó Yesid:** el Excel y el PDF del acta 14, ya con la parte 3
desplegada: «así se ve al momento ya».

**Lo que se vio:**
- El acta ya sale con la cara de la 868: logos, franja azul, 21 columnas,
  TOTAL y espacio de firmas.
- Pero el encabezado salía **en blanco**: NIT, razón social, fecha, número
  de acta y periodo. La mesa se abrió con la hoja de S.O.S., que no trae
  esos datos, y no se escribieron en la pantalla al abrirla.
- Una vez abierta la mesa **no había dónde escribirlos**.

**Lo que se hizo:**
- **Sección «🧾 Datos del acta»** en la mesa, con las cinco casillas:
  - cada cambio se guarda solo;
  - lo que falta se dice en ámbar («falta: NIT, razón social…»);
  - se puede también con la mesa cerrada, porque no cambia ninguna cifra.
- **Antes de descargar** (el acta completa, el PDF o el Excel optimizado),
  si falta algún dato, el motor pregunta si se descarga así. Decide el
  gestor: puede que lo llene a mano.
- La ruta nueva es `PUT /conciliaciones/mesa/{id}/encabezado`, y la mesa
  dice qué le falta (`faltan_en_el_acta`).

**Comprobado:** con la mesa como la del acta 14 (sin NIT ni entidad), los
datos escritos después salen en el Excel (D7, H7, V7, F9) y en el PDF. La
foto de la pantalla muestra la sección. Pruebas nuevas: 8; las de la mesa,
129 verdes.

**Lo que también se vio en el acta 14, para que decida Yesid:** los
renglones 5 a 9 salen como RATIFICADOS ($426.500), aunque nadie escribió
nada en ellos. Es la fórmula del modelo 2026 (ratificado = por conciliar −
acepta − levanta), que se escogió el 06-10 («automático, como el modelo»).
La mesa avisa al cerrar cuántos renglones quedan sin decidir.

#### PENDIENTE

- **Decisión de Yesid:** en el acta, ¿un renglón sin decidir debe salir
  como ratificado (lo que hace hoy, como el modelo) o como pendiente, con el
  ratificado en cero?

#### LO QUE SIGUE

- Desplegar: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin «Ejecutar como administrador»).

#### CHANGELOG

## Sesión 06-oct-2026 — Los datos del acta se escriben en la mesa

- **`mesa_conciliacion.py`.** Nuevas `faltan_en_el_acta(mesa)` y
  `guardar_encabezado(db, mesa_id, datos)`.
- **Rutas.** Nueva `PUT /conciliaciones/mesa/{id}/encabezado`, con
  `EncabezadoMesaIn` validado por Pydantic: largo de cada casilla y fecha
  AAAA-MM-DD. `_mesa_json` agrega `faltan_en_el_acta`.
- **Pantalla:**
  - sección `#mesa-datos-acta` con `mesaPintarDatosActa` y
    `mesaGuardarDatosActa`;
  - `mesaAvisarDatosQueFaltan()` en las tres descargas.
- **Pruebas y documentación:**
  - `TestLosDatosDelActa` y `TestLaPantallaPideLosDatosDelActa` en
    `tests/test_api/test_mesa_conciliacion.py`;
  - la regla nueva en `docs/CONCILIACION_MESA_Y_ACTA.md`.
