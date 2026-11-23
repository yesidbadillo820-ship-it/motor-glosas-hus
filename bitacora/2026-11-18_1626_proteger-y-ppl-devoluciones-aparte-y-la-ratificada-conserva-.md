### PROTEGER y PPL, devoluciones aparte y la ratificada conserva todo (18-11)

Siguió de las seis respuestas de Yesid del 18-11. Tres ya estaban hechas (la IA de
pago, las ratificadas cerradas y el registro). Aquí van las otras tres, hechas en el
motor.

**1. PROTEGER y PPL ya no salen «Por confirmar» (OT-13).**

- **PROTEGER** es la que antes se llamaba CAJACOPI. La pantalla «Radicar respuestas»
  muestra el canal de la ficha de su NIT y, debajo, la nota: «PROTEGER es el nombre
  de hoy de «CAJACOPI EPS S.A.S.»: es la misma entidad».
- **PPL** se guía por el NIT del pagador. La pantalla muestra la ficha de ese NIT y lo
  dice. A una glosa de PPL **no se le ofrece el robot de FOMAG**: se radica a mano.

**2. Las devoluciones no son glosas (PN-45).** Con el libro real del 17-11:

- La hoja DEVOLUCIONES trae 26 facturas. El motor la leía como hoja de glosas: sacaba
  26 avisos rojos «fechas VENCE/RECEPCION inválidas» y dejaba 26 conceptos sueltos.
- Ahora la reconoce: **26 devoluciones** (DE1601: 16, DE5601: 10), por $115.898.768
  en facturas devueltas. Cero avisos rojos y cero conceptos sueltos.
- **No entran a la bandeja** ni se les arma respuesta de glosa. El resultado de la
  importación dice cuántas son, con su causal, su entidad y su vencimiento.
- Las filas de la hoja de glosas marcadas «S» en «DEVOLUCION S/N» (30 en ese libro)
  **entran como glosas**, porque vienen en la hoja de glosas, y el resultado lo avisa.

**3. Al llegar ratificada, de la primera etapa se conserva todo (MC-24).**

- La hoja RATIFICADA del libro real trae 11 columnas. No trae la fecha en que se
  radicó la factura, ni el radicado, ni el tipo de glosa, ni el médico, ni los días.
- Antes, ese vacío borraba esos datos de la glosa. **Ya no se borran.**
- Lo que sí cambia (la recepción, el valor, lo aceptado, el código) queda anotado en
  el historial, junto al escrito de la primera respuesta. La mesa de conciliación lo
  muestra.
- **El cuidado:** con la fecha de radicación guardada y la recepción de la
  ratificación, la cuenta de días daba una extemporaneidad que no era. El 17-11 eso
  escribió RE9502 («aceptación tácita») en una glosa que llegó a los 7 días. Ahora la
  fecha se guarda y se muestra, pero **no entra a la cuenta del plazo** de una
  ratificada. Por eso «F. Radicación» sale vacía al abrirla en «Analizar».

**Cómo se comprobó lo de la ratificada.**

- Con las 160 glosas iniciales del libro real del 17-11, y una hoja de ratificadas
  armada con el encabezado del real para esas mismas 160:
  - **antes:** de 160 con fecha de radicación quedaban 0; de 160 con tipo de glosa,
    0; de 10 con radicado, 0; de 15 con médico, 0;
  - **ahora:** quedan las 160, las 160, los 10 y los 15, iguales a como estaban.
- Con esas fechas guardadas, las 160 darían más de 20 días hábiles (de 24 a 747). La
  regla nueva no cuenta ninguna, y el texto fijo en lote las trata a todas como
  ratificadas, también si el gestor ya las marcó respondidas.
- Se quitó la regla un momento y las pruebas fallaron (6): sí la vigilan.
- **Límite, dicho claro:** la hoja de ratificadas de esa prueba se armó aquí. No tengo
  un libro real en el que una glosa ya importada vuelva ratificada.

#### PENDIENTE

- **P-227, la decide Yesid:** las 30 filas marcadas «S» de la hoja INICIAL del 17-11
  (29 del Dispensario y 1 de BOLÍVAR) son glosas de tarifas en DGH y no están en la
  hoja DEVOLUCIONES. ¿Qué marca esa «S»? Inicio y el informe de Y: las siguen
  contando como devolución; no se tocó.
- **Las devoluciones no tienen pantalla propia.** Hoy el motor las cuenta y las
  avisa, nada más. Si Cartera quiere trabajarlas en el motor, es un trabajo aparte.
- De P-93 sigue sin contestar: si una inicial ya contestada que llega en la hoja de
  ratificadas es la ratificación o es la misma glosa. Mientras tanto se hace como
  antes: pasa a RATIFICADA y lo aceptado queda en $0 (ahora anotado en el historial).
- **En el PC:** falta ver una ratificada real después de fusionar: abrirla en la
  bandeja (debe mostrar la radicación de la factura) y en «Analizar» (la «F.
  Radicación» debe salir vacía).
- P-226 (la IA de pago cuando la factura no tiene soportes guardados) sigue abierta.

#### LO QUE SIGUE

- En el PC, después de fusionar:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal, sin bots
  corriendo), y subir el libro del día por «Importar recepción».
- Seguir el recorrido de los pasos 3 a 11 con las 15 facturas de Yesid.

#### CHANGELOG

- `app/services/radicacion_entidades.py`: `_SE_LLAMA_HOY`, `_ya_confirmada` y la
  `nota` de la ficha; `app/services/entrada_unica.py` la pasa en el canal;
  `static/v2/v2-radicacion.js` la pinta debajo de «Ficha:».
- `app/services/recepcion_service.py`:
  - PN-45: la hoja DEVOLUCIONES (`DEVOLUCION_COLS`, `_procesar_filas_devoluciones`),
    las causales DE de la hoja D (`es_concepto_de_devolucion`) y los dos avisos del
    resumen (`aviso_de_devoluciones`, `aviso_de_marcadas_en_glosas`);
  - MC-24: `SE_CONSERVA_AL_RATIFICAR`, `_se_conserva_al_ratificar` y la nota del
    historial con la recepción inicial, el valor objetado y lo aceptado.
- `static/importar-recepcion.html`: `htmlDevoluciones`.
- `app/services/glosa_ratificada.py`: `la_recepcion_es_de_la_ratificacion` y
  `radicacion_para_el_plazo`. La usan «Re-analizar», «Auditoría previa» y el lote
  (`app/api/routers/glosas.py`), y la pantalla (`paRadicacionParaElPlazo` en
  `static/index.html`, con el campo nuevo `radicacion_para_el_plazo` de la ruta).
- `app/services/texto_fijo_detector.py`: `_es_ratificada` usa la misma regla de
  «Re-analizar» (PN-41).
- `app/services/dictamen_stale.py` y `app/services/auditor_dictamen.py`: el aviso de
  «extemporánea sin su texto» no sale en una glosa ratificada.
- Guía (3.5, 3.7, 3.10 y 4.13) y registro (OT-13, PN-45 y MC-24 hechos; P-227).
- Pruebas nuevas:
  - `tests/test_services/test_las_devoluciones_no_son_glosas.py` (27);
  - `tests/test_frontend/test_importar_recepcion_dice_las_devoluciones.py` (10);
  - `tests/test_api/test_al_ratificar_se_conserva_todo.py` (19);
  - `tests/test_frontend/test_analizar_no_cuenta_el_plazo_de_la_ratificada.py` (8);
  - y las que se pusieron al día en `test_la_ficha_sale_por_el_nit.py`,
    `test_radicar_respuestas_dice_la_duda_de_la_ficha.py`,
    `test_lo_que_faltaba_de_la_cadena.py` y `test_revision_f_reimportar_recepcion.py`.
