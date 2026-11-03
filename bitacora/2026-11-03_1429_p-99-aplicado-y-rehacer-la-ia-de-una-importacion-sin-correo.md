### P-99 aplicado y rehacer la IA de una importación sin correo (03-11)

**P-99.** Yesid: «dale, aplica la propuesta del P-99».

Con un contrato «SOAT −X %» (FAMISANAR, COOSALUD…), el párrafo del material de
osteosíntesis (Anexo 9 de la Res. 100 de 2026, con el art. 87 del Decreto
2423) ya no sale NO LISTO por «contradice el contrato». Sale LISTO con un aviso
en ámbar: «⚠ CONFIRME QUE EL CONTRATO NO LE PONE PRECIO PROPIO AL MATERIAL DE
OSTEOSÍNTESIS». Es un dato que el gestor confirma en el contrato, no un defecto
del escrito.

Fuera del material de osteosíntesis el freno sigue igual: citar el art. 87
teniendo tarifa pactada sigue contradiciendo el contrato. Quedó anotado como
resuelto en P-99, en las decisiones.

**Rehacer la IA sin correo.** Yesid: «quiero rehacer estas glosas pero que no
les llegue al correo a ningun gestor» y «no voy a poner a re analizar 360
facturas una por una».

En «Importar recepción», cada importación tiene ahora el botón **«🔁 Rehacer la
IA (sin correo)»**:
- primero dice cuántas glosas va a rehacer y cuánto tarda; después pide
  confirmar;
- vuelve a escribir solo las que escribió el lote y nadie ha tocado;
- no rehace las que tienen una decisión (aceptado, código de respuesta, nota
  crédito, radicadas), ni las que un gestor trabajó (tienen versiones
  guardadas por una persona), ni las que esperan soportes o al gestor;
- las de más de $2 millones, por la directiva del coordinador de mayo de
  2026, se hacen en Analizar;
- antes de reescribir, guarda el escrito de hoy de cada glosa en sus versiones;
- **nunca manda correo**: ni el resumen ni el Excel-respuesta;
- solo lo pueden lanzar coordinación o el administrador, y queda en la
  auditoría (`REHACER_IA_RECEPCION`).

#### PENDIENTE

- **Probarlo en el PC** con la importación #17 (03-11), después de fusionar.
- Las 52 glosas de más de $2 millones de esa importación siguen en Analizar,
  una por una, por la regla del coordinador. Si Yesid quiere que el lote
  también les haga un borrador, es una decisión suya: cambia esa directiva.

#### CHANGELOG

- `app/services/glosa_service.py`: `_RE_HABLA_DEL_ANEXO_9` y
  `confirmar_el_precio_del_material`. `_contradice_la_ficha_contractual` ya no
  marca el art. 87 cuando el escrito habla del Anexo 9.
- `app/services/marcas_de_bloqueo.py`: la marca nueva, como dato que completa
  el gestor (`MOTIVOS_QUE_SON_DATOS`).
- `app/services/auto_responder_service.py`: `procesar_glosa_id(rehacer=)` y
  `procesar_lote(rehacer=)`.
- `app/services/lotes_recepcion.py`: `glosas_por_rehacer`, `rehacer_ia` y
  `ACCION_ANTES_DE_REHACER`.
- `app/api/routers/glosas.py`: `GET` y `POST
  /glosas/importar-recepcion/{id}/rehacer-ia`.
- `static/importar-recepcion.html`: el botón y `rehacerIA`.
- Pruebas: `test_p99_el_anexo_9_con_contrato_soat.py` (5) y
  `test_rehacer_la_ia_sin_correo.py` (5).
- `docs/DECISIONES_DEL_AUDITOR.md`: P-99 resuelta.
