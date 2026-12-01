### «📋 Respuesta de DGH»: la respuesta de la médica entra desde el motor, y «Refinar» sale (01-12)

**De dónde sale.** Con la HUS0000577048 (PPL), los textos de la médica se pegaron en el
motor el 01-12 con `tools/pegar_escritos_en_el_motor.py` (MG-31): Claude leyó el trámite
de DGH y armó el archivo de escritos. Yesid pidió que eso lo haga el motor solo: «y coloca
de una vez para que desde el mismo motor de glosas se pueda de una vez hacer esto, ya
tenemos las respuestas es dejarlas en el motor y que el mismo motor haga todo esto que
estamos haciendo». Y después: «colocaque reescribir ditamen con soporte de DGH o algo asi
no crees? y quita refinar mejor». Queda como MG-33 en `docs/DECISIONES_DEL_AUDITOR.md` (se anotó primero como
MG-32, que ya tenía la decisión de accidentes personales de Mundial de esa mañana).

**Lo que se hizo.**
- **El botón «📋 Respuesta de DGH»** está donde estaba «Refinar», en los cuatro sitios:
  cada concepto del lote, «Herramientas», la tarjeta «Dictamen ya generado» y la ventana
  del dictamen. «Refinar» ya no se abre desde ninguna parte.
- **Cómo funciona.** El gestor sube el Excel del trámite de DGH de la factura (el que
  baja DGH con «Exportar» desde el trámite de objeción). Primero sale un ensayo: una
  tabla con código, valor, servicio y qué pasa en cada renglón. Nada cambia hasta que
  se oprime «Guardar».
- **Cómo guarda.** Igual que «✍ Corregir a mano»: pasa por los frenos, queda LISTO o NO
  LISTO con su motivo, y deja su versión y su renglón en «Auditoría» («… con la respuesta
  de la médica del trámite de DGH N.º …»).
- **Cómo empareja.** Cada renglón del trámite va al renglón de la factura que tenga el
  mismo código y el mismo valor. Si dos quedan iguales, desempata el nombre del servicio.
  Si tampoco desempata y los textos son distintos, no adivina.
- **Lo que no pega, y la caja dice por qué:**
  - el trámite no está «Confirmado» en DGH;
  - la médica aceptó plata (eso va con «◐ Aceptar parcial», MG-25);
  - la médica respondió con otro código que el del motor;
  - el renglón no tiene escrito todavía (primero «Analizar»);
  - la glosa ya se radicó o está cerrada;
  - el trámite es de otra factura.
- **Los renglones gemelos (MG-24).** Cuando un grupo se analiza una vez y se copia a los
  demás, «Corregir a mano» le pasa el cambio a los gemelos. Aquí no: la médica escribe un
  texto por renglón. Si el trámite traía solo uno de los gemelos, su texto se habría
  copiado a los otros sin que la médica los contestara. Se comprobó con una prueba que
  falla sin el arreglo. Ahora cada renglón recibe solo el suyo, y la caja avisa cuántos
  renglones de la factura no vienen en ese trámite.

**Prueba.**
- 20 pruebas del servicio y la ruta con una factura inventada, y 7 de la pantalla (la
  caja se pinta con node).
- **Con el trámite real** (N.º 197774, HUS0000577048), sobre una copia de la factura en
  memoria con los 6 renglones CL agrupados como gemelos: el ensayo dice «pega» en los 6,
  al guardar quedan LISTO, cada uno con el texto de su renglón, y subirlo otra vez no
  cambia nada.
- En el motor del hospital, la HUS0000577048 ya tiene esos textos (se pegaron con el
  comando). Allá el botón debe decir «Ya la tenía» en los 6.

#### PENDIENTE
- **Probarlo en el motor del hospital** con una factura CL que todavía no tenga la
  respuesta de la médica: el ensayo, revisar la tabla, y después «Guardar».
- **Que el análisis de una CL no gaste IA** cuando ya está la respuesta de la médica.
  Hoy hay que «Analizar» primero, y eso tarda (Yesid: «se echo 5 minutos por item»).
- **Lo que vio Claude en el trámite 197774**, que decide Yesid con la médica: la fecha
  «29/11/2026» del CL0101 de $ 1.315.200, y «N CUENTA».
- «Refinar» sigue en el código, sin botón que lo abra. Se puede borrar después, en un
  cambio aparte.

#### LO QUE SIGUE
- Que el análisis de una glosa CL tome la respuesta de la médica sin pasar por la IA.
- Radicar en SIAIS desde el motor (como la cola de FOMAG), en vez del robot por consola.

#### CHANGELOG
- `app/services/respuesta_de_dgh.py` (nuevo): `leer_el_tramite()`, `emparejar()` y
  `traer(db, glosa_id, contenido, aplicar=…)`. Devuelve qué pasa en cada renglón,
  `se_pegan`, `no_listos`, `no_se_tocan`, `renglones_sin_tramite` y `de_otras_facturas`.
- `app/api/routers/glosas.py`: `POST /glosas/{id}/respuesta-dgh` (archivo `tramite`, campo
  `aplicar`; tope de 5 MB; 400, 404, 413 y 422 con el motivo).
- `app/services/escrito_a_mano.py`: `guardar(…, gemelos=True)`. Con `False` no pasa el
  cambio a los gemelos.
- `static/index.html`: `abrirRespuestaDGH`, `_respuestaDGHEnviar`, `pintarRespuestaDGH`,
  `_respuestaDGHGuardar` y `_respuestaDGHAlDia`. Los cuatro botones de «Refinar» se
  cambiaron por «📋 Respuesta de DGH». En el lote salió también la caja de texto de
  «Refinar».
- Pruebas: `tests/test_services/test_respuesta_de_dgh.py` y
  `tests/test_frontend/test_respuesta_de_dgh_en_pantalla.py` (nuevas), y
  `tests/test_frontend/test_corregir_a_mano_en_pantalla.py`.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: el botón nuevo, y «Refinar» fuera.
