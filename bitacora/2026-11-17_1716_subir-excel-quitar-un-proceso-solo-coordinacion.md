### Subir Excel: coordinación puede quitar un proceso subido de más (17-11)

Yesid, el 17-11-2026, con la lista «Procesos anteriores» de «Subir Excel» y el mismo
libro del día subido cuatro veces: «quiero aca colocar la opcion de poder quitar lo
que se ha subido y que los gestores no puedan ver esta opcion porque como se ve un
gestor subio tres veces la misma informacion».

**Lo que quedó:**
- **Botón «Quitar» en cada proceso, solo para coordinación y administración.** El
  gestor no lo ve. Si llama la ruta a mano, el motor le contesta que no puede.
- **Quitar no borra.** El proceso sale de la lista de todos y queda en «procesos
  quitados», con quién lo quitó, cuándo y por qué. Su resultado, su reporte en
  Excel y su historial siguen guardados. Con «Devolver» vuelve a la lista.
- **No toca las glosas de la bandeja ni las incidencias del buzón.** Otra subida
  del mismo libro no duplica el buzón, así que quitar la repetida no le quita nada.
- La ventana pregunta antes, dice qué pasa y qué no, y deja escribir el motivo. Si
  el libro es repetido, el motivo ya viene escrito.
- No se quita el proceso que todavía revisa el libro, ni el que tiene un robot
  trabajando sus facturas.
- Desde un proceso quitado no se lanza el robot, ni por una pestaña que quedó
  abierta. La pantalla no ofrece los botones y dice por qué. Cómo va cada factura
  en el portal se sigue viendo: eso va por factura, no por proceso.

**La causa de las tres subidas: nada le avisaba al gestor.** El motor ya sabía que
era el mismo archivo (lo anotaba en el historial), pero no lo decía en pantalla.
Ahora:
- al terminar de subirlo dice «Este mismo libro ya se había subido», con el
  proceso, la fecha y quién lo subió;
- en la lista, el renglón dice «Mismo libro que PRC-…».

Cómo se comprobó: 55 pruebas nuevas y, en el navegador, con el motor de prueba y el
libro de las 15 facturas: un gestor lo subió tres veces, coordinación quitó dos,
miró los quitados y devolvió uno. La base del motor de prueba ya existía y recibió
sola las tres columnas nuevas al arrancar, como pasará en el PC.

Lo del robot se probó con el libro de prueba de MUTUAL (dos facturas inventadas),
porque en las 15 no hay ninguna de MUTUAL: el gestor dejó abierto un proceso,
coordinación lo quitó, y al pedir la revisión previa desde esa pestaña el motor
contestó que el proceso se había quitado y no puso nada en la cola. Al recargar, la
pantalla ya no ofreció los botones del robot.

Al medir en el navegador salió un error mío que las pruebas no veían: la columna del
botón llevaba una clase que ya usaban las tarjetas de «Qué sigue», y el botón se
salía de la tabla. Quedó con clase propia, cabe a 1280 y a 1366 de ancho, y en
pantallas más angostas se queda pegado a la derecha.

#### PENDIENTE

- Probarlo en el PC con la lista de verdad: quitar las subidas repetidas del 17-11.
- Si alguien sube un libro equivocado y se quita el proceso, sus incidencias siguen
  abiertas en el buzón: se cierran allá, a mano. Lo propone Claude: que al quitar
  se retiren las que solo reportó ese proceso. Lo decide Yesid.

#### LO QUE SIGUE

- En el PC: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión
  normal, sin bots corriendo), abrir «Subir Excel» con la cuenta de coordinación y
  quitar las tres subidas repetidas.

#### CHANGELOG

- `app/models/db.py`: `ProcesoEntradaRecord.quitado_en`, `quitado_por` y
  `quitado_motivo`. `app/main.py`: las tres en la lista de columnas que el arranque
  agrega a una base que ya existe.
- `app/services/procesos_entrada.py`: `puede_quitar`, `quitar`, `devolver`,
  `cuantos_quitados`; `listar(…, quitados=)`; `mismo_libro_que` en la lista y en el
  detalle (`_primero_de_cada_libro`, por la huella SHA-256 del archivo);
  `_no_si_esta_quitado` en la revisión previa y en el envío autorizado.
- `app/api/routers/entrada_unica.py`: `POST /entrada-unica/procesos/{id}/quitar` y
  `/devolver` (coordinación), y `GET /entrada-unica/procesos?quitados=true`. La
  lista trae `puede_quitar` y `quitados`.
- `static/v2/v2-entrada.js`: `procesoFilaHtml`, `procesosTablaHtml`,
  `procesosPieHtml`, `avisoMismoLibroHtml`, `avisoQuitadoHtml`, `quitarProceso` y
  `devolverProceso`; `pintarEnvios` no ofrece el robot en un proceso quitado.
  `static/v2/v2.css`: `.v2-estado-aviso`, `.eu-col-boton`, `.eu-archivo`.
- Pruebas: `tests/test_api/test_quitar_un_proceso_de_subir_excel.py` (26) y
  `tests/test_frontend/test_subir_excel_quitar_un_proceso.py` (29).
