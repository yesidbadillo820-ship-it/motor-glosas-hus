# El reloj de los cinco hitos (F1 del plan único)

**Qué es.** En la ficha de cada glosa, en la Bandeja de la página nueva, el motor muestra
los cinco plazos del trámite de su factura. Debajo de cada plazo dice cómo va, y arriba
pone un solo estado: el del plazo del HUS más urgente que siga abierto.

Lo pidió Yesid en el plan único del 01-12-2026 (F1), y el 02-12-2026 contestó las cinco
dudas antes de arrancar: «sí a las cinco» (registro, PU-30).

## Los cinco plazos

| # | Plazo | De quién | Días hábiles | Empieza con | Se cumple con | Fuente |
|---|---|---|---|---|---|---|
| 1 | Radicar la factura con sus soportes | HUS | 22 | la expedición de la factura | la radicación ante la entidad | Res. 948 de 2026, art. 15 |
| 2 | La entidad formula la glosa | entidad | 20 | la radicación de la factura | la recepción de la glosa | Ley 1438 de 2011, art. 57 |
| 3 | El HUS responde la glosa | HUS | 15 | la recepción de la glosa | la radicación de la respuesta ante la entidad | Ley 1438 de 2011, art. 57 |
| 4 | La entidad decide sobre la respuesta | entidad | 10 | la radicación de la respuesta | la decisión de la entidad | Ley 1438 de 2011, art. 57 |
| 5 | La entidad paga lo levantado | entidad | 5 | el levantamiento | el pago | Ley 1438 de 2011, art. 57 |

**Cómo se cuentan los días.** Se saltan los sábados, los domingos y los festivos de
Colombia (`festivos_colombia.py`), y el día de inicio no cuenta. El último día del plazo
da 0, y el día siguiente da −1. Es la misma cuenta del plazo de siempre
(`vencimiento_dinamico.py`), y una prueba lo comprueba.

**De dónde sale cada número.**
- Los 22 días son los de `plazo_radicacion.py`. Se cotejaron con el texto verificado de la
  Res. 948 de 2026, art. 15: «veintidós (22) días hábiles, contados a partir de la fecha de
  expedición de la factura».
- Los 20 son los de la extemporaneidad (`glosa_service.DIAS_HABILES_LIMITE_EXTEMPORANEA`).
- Los 15 son los de `vencimiento_dinamico.py` (PN-24).
- El 20, el 15 y el 10 están en el texto verificado del art. 57 de la Ley 1438.
- El 5 sale del plan de Yesid. El catálogo del motor corta esa frase del art. 57 con «(…)».

## Lo que decidió Yesid (PU-30, 02-12-2026)

1. **La fecha de la factura** sale de la radicación de cuentas (CxC.Fecha). Si la factura
   no está allí, el plazo 1 dice «Sin fecha de la factura», y no se estima.
2. **La respuesta cuenta con la fecha en que se radicó ante la entidad** (`radicado_en`).
   El dictamen del motor (`dictamen_generado_en`) es un paso interno: no detiene el reloj.
3. **El estado único** es el del plazo del HUS más urgente que siga abierto (radicar o
   responder). Los plazos de la entidad se ven, por ejemplo con «La entidad se pasó del
   plazo», pero no prenden la alarma del HUS: en la pantalla van en gris.
4. **El pago:** el motor no guarda la fecha de pago. El plazo 5 dice «Sin fecha de pago» y
   hasta cuándo tenía la entidad, sin suponer si pagó o no.
5. **El interruptor `RELOJ_CINCO_HITOS` arranca apagado.** Encendido, la ficha muestra el
   reloj. Los correos de aviso no cambian: siguen avisando solo del plazo de responder, a
   10, 5 y 3 días.

## Cómo se enciende en el PC

1. Se agrega esta línea al `.env` del motor, en PowerShell normal y sin administrador. No
   se lee ni se muestra el resto del archivo:

   ```
   cd C:\motor-glosas\repo
   Add-Content -Path .\.env -Value "`r`nRELOJ_CINCO_HITOS=1"
   ```

2. El motor la lee al arrancar (`servidor_motor_local.cmd` carga el `.env` como variables
   de entorno). El autodespliegue solo lo reinicia cuando hay código nuevo. Por eso la
   línea se agrega **antes de fusionar** el PR que trae el reloj: el despliegue de ese PR
   (`tools\autodeploy_motor_local.cmd YA`) arranca el motor ya con la bandera.
3. Para apagarlo se cambia el `1` por `0`, y queda apagado desde el siguiente despliegue.
   `REINICIAR_MOTOR.cmd` no se usa para esto: todavía habla del puerto 8000, y el motor de
   hoy está en el 8080.

## Lo que no hace

- No cambia `evaluar()`, el tablero de Vencimientos ni los correos. Una prueba compara los
  correos con el reloj apagado y encendido.
- No escribe nada en la base: lee las fechas y calcula al abrir la ficha.
- No cita la Res. 948 para lo facturado antes del 14-05-2026: en ese caso dice que la de
  entonces era la Res. 2275 de 2023, que el motor no tiene en texto.

## Dónde está

- La cuenta: `app/services/motor_vencimientos.py`, al final, en `linea_de_tiempo()`. No
  toca la base de datos.
- Las fechas de la factura: `app/services/bandeja_glosas.py`, en `reloj_de_la_factura()`.
  Son dos consultas, y se dejan por fuera las copias ocultas.
- La ruta: `GET /bandeja-glosas/{id}/reloj`, en `app/api/routers/bandeja_glosas.py`.
- La pantalla: `static/v2/v2-bandeja.js`, en `cargarReloj()` y `pintarReloj()`.
- Las pruebas:
  - `tests/test_services/test_reloj_cinco_hitos.py`;
  - `tests/test_api/test_reloj_cinco_hitos_en_la_bandeja.py`;
  - `tests/test_frontend/test_el_reloj_se_ve_en_la_ficha.py`.
