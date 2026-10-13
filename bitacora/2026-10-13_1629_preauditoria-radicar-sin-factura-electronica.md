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

#### PENDIENTE

- **Yesid tiene que autorizar las dos facturas en la pantalla**, cuando el
  cambio llegue al servidor del motor: abrir cada factura en Pre-auditoría,
  clic en «🔓 Autorizar radicar sin F.E.», escribir el motivo y luego
  radicarla. El código no puede hacerlo por él, porque no tiene acceso a la
  base del hospital.
- La excepción no se puede quitar desde la pantalla. Si se autoriza por
  error, la factura igual se puede devolver o dejar pendiente. Y si después
  llega el soporte de F.E., la excepción deja de importar.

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
    factura ya tiene F.E. y deja el evento en el historial.
- **`app/api/routers/preauditoria.py`**: `POST
  /preauditoria/facturas/{id}/autorizar-sin-fe` (con
  `get_coordinador_o_admin`, cuerpo `AutorizarSinFeIn`), y `excepcion_fe` en
  la ficha de la factura.
- **`static/preauditoria.html`**: la función `autorizarSinFE()`, el botón (con
  la condición `bloqueadaFE && ES_ADMIN`) y el aviso de excepción autorizada.
- **Pruebas**:
  - `TestExcepcionFacturaElectronica` en `tests/test_api/test_preauditoria.py`
    (7 pruebas): el auditor no puede autorizar, sin motivo no se autoriza, con
    excepción sí se radica, queda el testigo, no se extiende a otra factura y
    no hace falta si ya hay F.E.
  - `tests/test_frontend/test_excepcion_factura_electronica.py` (7 pruebas).
