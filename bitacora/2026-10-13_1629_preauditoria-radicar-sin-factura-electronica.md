### Pre-auditoría: radicar sin factura electrónica, como excepción autorizada (13-10)

**Lo que pidió Yesid:** que Pre-auditoría deje pasar las facturas
**HUS0000400825** y **HUS0000573099** sin pedirles la factura electrónica.

**Por qué no pasaban:** la regla del proceso dice que una factura sin soporte
de facturación electrónica (CORREO F.E. = NO en el Formato de Facturación
Electrónica) **no se puede radicar, solo devolver**. La pantalla deshabilita
el botón «radicar» y el servidor lo rechaza.

**Lo que se hizo:** no se escondieron las dos facturas en el código ni se
tocó la fuente. El Formato F.E. sigue diciendo NO, porque es la verdad. Se
agregó una **excepción por factura**, igual que la «devolución extra» que ya
existía:

- Solo **coordinación o administración** puede autorizarla.
- **Exige escribir el porqué**, y queda en el historial de la factura con el
  nombre de quien la autorizó (evento `EXCEPCION_FE_AUTORIZADA`).
- Vale solo para esa factura: la regla sigue igual para todas las demás.
- En la ficha de la factura aparece el botón **«🔓 Autorizar radicar sin
  F.E.»**, solo para coordinación o administración y solo cuando la factura
  está bloqueada por la F.E. Después de autorizar, la ficha dice «coordinación
  autorizó radicarla (excepción)» con el motivo, y el botón «radicar» se
  habilita.

**La revisión independiente (el mismo día)** encontró dos cosas, que se
corrigieron antes del PR:

- **Deshacer un reingreso dejaba la excepción viva sin testigo.** Si la
  factura reingresa en un oficio, se autoriza allí la excepción y después se
  elimina ese oficio (o se quita la factura de él), el sistema borra los
  eventos de ese oficio, incluido el de la autorización. La excepción seguía
  puesta, así que la factura se podía radicar sin F.E. sin que el historial
  dijera quién lo autorizó. Ahora la excepción sigue al historial: si su
  testigo se borra, la excepción se quita; si se autorizó en un oficio
  anterior, se conserva.
- **El evento no guardaba la cuenta** de quien autorizaba (solo el nombre),
  contra la regla del 23-09-2026. Ahora guarda las dos cosas.

#### PENDIENTE

- **Yesid tiene que autorizar las dos facturas en la pantalla**, cuando el
  cambio llegue al servidor del motor: abrir cada factura en Pre-auditoría,
  clic en «🔓 Autorizar radicar sin F.E.», escribir el motivo y luego
  radicarla. El código no puede hacerlo por él, porque no tiene acceso a la
  base del hospital.
- **Quién ve el botón:** Yesid (SUPER_ADMIN) sí. La cuenta de coordinación de
  cartera (`coordinacioncartera@hus.gov.co`) está como AUDITOR, así que no lo
  ve.
- La excepción no se puede quitar desde la pantalla. Si se autoriza por
  error, la factura igual se puede devolver o dejar pendiente. Y si después
  llega el soporte de F.E., la excepción deja de importar.

- **El mismo defecto ya existía en la «devolución extra»** (07-09-2026): al
  deshacer un reingreso se borra el evento de la autorización pero el cupo
  extra queda. Y ese evento tampoco guarda la cuenta. No se tocó, porque no
  era parte del pedido. Se arregla igual que este, si Yesid lo autoriza.
- El consolidado en Excel muestra la factura RADICADA con CORREO F.E. = NO,
  sin decir que hubo excepción. Solo la hoja HISTORIAL del informe trae el
  evento con el motivo.

#### LO QUE SIGUE

- Autorizar y radicar HUS0000400825 y HUS0000573099.

#### CHANGELOG

- **`app/models/db.py`**: `FacturaPreauditoriaRecord.excepcion_fe` (TEXT), con
  el motivo. Vacío significa sin excepción.
- **`app/main.py`**: migración automática `preaud_facturas.excepcion_fe TEXT`,
  en la misma lista donde está `devoluciones_extra`.
- **`app/services/preauditoria_service.py`**:
  - `tiene_excepcion_fe()`.
  - `auditar_factura()` deja radicar con CORREO F.E. = NO si hay excepción.
  - `autorizar_radicar_sin_fe()` exige el motivo, rechaza con 409 si la
    factura ya tiene F.E. y deja el evento en el historial, con
    `usuario_codigo`.
  - `_excepcion_fe_segun_historial()`: `_deshacer_facturas()` la llama al
    revertir un reingreso, después de borrar los eventos del oficio.
- **`app/api/routers/preauditoria.py`**: `POST
  /preauditoria/facturas/{id}/autorizar-sin-fe` (con
  `get_coordinador_o_admin`, cuerpo `AutorizarSinFeIn`), y `excepcion_fe` en
  la ficha de la factura.
- **`static/preauditoria.html`**: la función `autorizarSinFE()`, el botón (con
  la condición `bloqueadaFE && ES_ADMIN`) y el aviso de excepción autorizada.
- **Pruebas**:
  - `TestExcepcionFacturaElectronica` en `tests/test_api/test_preauditoria.py`
    (11 pruebas): el auditor no puede autorizar, sin motivo no se autoriza, con
    excepción sí se radica, queda el testigo con la cuenta, no se extiende a
    otra factura, no hace falta si ya hay F.E., y deshacer el reingreso
    (eliminar el oficio o quitar la factura) quita la excepción autorizada
    allí y conserva la de un oficio anterior.
  - `tests/test_frontend/test_excepcion_factura_electronica.py` (8 pruebas),
    incluida una que compila el JavaScript de `preauditoria.html` con node.
