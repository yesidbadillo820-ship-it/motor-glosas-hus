### Lo visto de paso: el botón en lo ya radicado y los tiempos de «Re-analizar» (04-12)

**04-12-2026.** Mientras se medía la lentitud de «⚡ Analizar todos» se vieron de paso dos
cosas. Se arreglaron, y de una vez se le sumó al comando de medición lo que hace falta
para saber por qué el motor le pide a la IA escribir otra vez y cuánto pesa el mapa de
folios. Va todo en el mismo PR de la nota de las 08:15.

**1. La tarjeta ya no ofrece «Marcar factura como RESPONDIDA» en lo ya radicado.**

- Qué pasaba: al abrir desde «Mis glosas» una glosa ya radicada en la entidad, la tarjeta
  «Dictamen ya generado» mostraba el botón verde. El motor no deja hacer ese cambio (de
  «radicada en la entidad» no se vuelve a «respondida»), así que el clic terminaba en «No
  se pudo marcar como respondida».
- Por qué: la tarjeta decidía con cinco estados propios. Una glosa radicada sigue con el
  estado «RADICADA» (recibida); lo que la cierra está en otro campo, que la ruta ni
  mandaba.
- Ahora: el motor le dice a la página si dejaría pasar esa glosa a «respondida», con la
  misma regla que usa el botón. Si no, la tarjeta dice dónde está: «Esta glosa está en
  «Radicada en la entidad». Desde ahí el motor no la pasa a RESPONDIDA».
- Lo que no cambia: el aviso de siempre («ya está marcada como…») en lo que ya no ofrecía
  el botón: respondida, conciliada, levantada, ratificada y aceptada.
- **Un error mío, corregido antes de entregar.** Primero usé la regla de «Mis glosas» (la
  del reloj). Esa da por cerrada una glosa aceptada en parte, y a esa el motor sí la deja
  marcar: el botón se habría escondido donde hoy funciona. Lo vi al repasar el cambio. Se
  cambió por la regla del propio botón, y una prueba compara, estado por estado, lo que
  dice el motor con lo que contesta el botón de verdad.

**2. «Re-analizar» deja en el registro cuánto tardó cada parte.**

- «Re-analizar» hace el mismo recorrido de «Analizar»: el índice, los soportes, el mapa
  de folios, la tarifa, la IA y guardar. No dejaba renglón de tiempos, y no se podía
  medir.
- Ahora deja el suyo, y el comando de medición dice cuántos son de «Re-analizar».

**3. El comando dice por qué se le pidió a la IA escribir otra vez.**

- Un análisis puede llamar a la IA hasta cuatro veces para un escrito: la principal,
  hasta dos reintentos por defectos y el refinamiento.
- El motor ya anotaba en el registro qué reglas no pasó el primer escrito. El comando
  ahora las cuenta: en cuántos análisis salió cada una. Son nombres de reglas, sin nada
  de la glosa.
- Para qué sirve: si una regla sale en casi todos los análisis, conviene arreglar lo que
  se le pide a la IA para que el primer escrito ya la cumpla. Eso ahorra una llamada por
  análisis.
- Sale de los análisis que estén en el registro. Del lote de POSITIVA del 01-12 ya no
  sale: ese registro se borró.

**4. El comando dice qué pasó con el mapa de folios.** Leer los folios es otra llamada a
la IA, con los PDF de la factura, y el propio motor avisa que tarda 1 o 2 minutos. El
comando cuenta, de los análisis del registro, quién hizo el mapa, cuántas veces ya estaba
guardado, cuántas no salió y por qué, y cuántas no hacía falta (tarifas y cobertura).

- Por lo que dice el código, sin comprobar en el PC: es lo que más puede pesar en un
  lote. El mapa se pide una vez por cada glosa distinta, y cada vez se le mandan a la IA
  los mismos PDF de la factura.
- El motivo de un mapa que no salió solo se repite cuando es la lista de proveedores que
  el motor arma con palabras fijas («Anthropic: sin conexión; Gemini: sin saldo»).
  Cualquier otro error queda como «otro motivo», porque podría traer el nombre de un
  archivo.

**5. El comando ya no se cae si las grabaciones no se dejan leer.** Si el archivo está
ocupado o dañado, el informe sale con lo del registro y dice el error. Y mientras lee
las grabaciones avisa «Leyendo las grabaciones del motor…», para que la pantalla no se
quede muda.

**6. Una prueba del resumen de NUEVA EPS dejaba la batería en ROJO.** Es de otro chat
(#1410). Buscaba un texto exacto dentro del Excel, y ese texto cambia según el equipo
tenga o no una librería que el repositorio no pide (lxml). En este equipo no está, y la
batería completa salió en ROJO por esa sola prueba. El Excel estaba bien las dos veces.
Se cambió la prueba para que lea el Excel en vez de buscar el texto: comprueba lo mismo
y pasa en los dos equipos. El programa del resumen no se tocó.

**Cómo se probó:**

- 65 pruebas nuevas: 27 del comando, 32 de la tarjeta y del expediente, 5 de
  «Re-analizar» y 1 del contrato del expediente.
- Se deshizo cada arreglo, de diecinueve maneras, y las pruebas lo notaron las diecinueve
  veces.
- Dos pruebas vecinas se pusieron al día: la del contrato del expediente (ahora son 42
  campos) y la que abre la tarjeta en la página.
- La batería completa, al cierre.
- **Sin comprobar:** en el PC. Falta abrir una glosa ya radicada desde «Mis glosas» y ver
  que la tarjeta no ofrece el botón.

#### PENDIENTE
- **En el PC, después de fusionar:**
  - abrir desde «Mis glosas» una glosa ya radicada: la tarjeta debe decir «Esta glosa
    está en «Radicada en la entidad»», sin el botón verde;
  - con la próxima factura de varias glosas, darle «⚡ Analizar todos» y correr
    `.\tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd`: el bloque A trae cada parte y por qué se
    pidió escribir otra vez.
- **Visto de paso, sin tocar:** la tarjeta tampoco ofrece el botón en una glosa
  «RATIFICADA», y el motor sí deja pasarla a «RESPONDIDA». Así estaba desde antes. Si es
  a propósito o no, lo dice Yesid.

#### LO QUE SIGUE
- Con el bloque C del lote de POSITIVA, escoger el arreglo de velocidad (P-309).

#### CHANGELOG
- `app/services/workflow_service.py`: `WorkflowService.estado_actual`, que usan
  `transicionar` y el expediente.
- `app/api/routers/glosas.py`: el expediente (`GET /glosas/{id}`) trae
  `puede_marcarse_respondida` y `estado_del_flujo`; `_reanalizar_impl` y
  `_soportes_para_rehacer` marcan el cronómetro y dejan el renglón
  `Re-análisis [TIEMPOS] …`.
- `app/models/schemas.py`: `GlosaExpedienteOut.puede_marcarse_respondida` y
  `.estado_del_flujo`.
- `static/index.html`: `_avisoEnVezDeMarcarRespondida`, que usa la tarjeta «Dictamen ya
  generado».
- `tools/medir_tiempos_de_analizar.py`: los de «Re-analizar», las reglas que pidieron
  escribir otra vez, el mapa de folios, el error de las grabaciones y el aviso de que
  está leyendo.
- `docs/TIEMPOS_DE_ANALIZAR.md`.
- `tests/test_tools/test_resumen_certificados_nueva_eps.py`: la prueba de la tabla
  dinámica lee `xl/workbook.xml` como XML.
- Pruebas: `test_la_tarjeta_no_ofrece_marcar_lo_ya_radicado.py`,
  `test_reanalizar_deja_sus_tiempos.py` y más en `test_medir_tiempos_de_analizar.py`.
