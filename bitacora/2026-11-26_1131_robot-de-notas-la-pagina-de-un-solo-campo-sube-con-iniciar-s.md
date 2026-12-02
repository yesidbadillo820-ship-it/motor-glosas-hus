### Robot de notas: la página de un solo campo sube con «Iniciar subida» (26-11)

**Lo que pasó (26-11-2026, 11:21).** El piloto de la nota 338135 en el portal de
la Armada (HUS551353, acta 920):
- entró, encontró la factura, escribió 338135 en «Nota Credito Conciliacion» y
  la guardó;
- en el log, antes de confirmar la ventanita de soportes: «(subida tardó >25s,
  continuando igual)»;
- al botón verde, el portal dijo: «Información pendiente por cargar soportes
  obligatorios correspondientes a la NC. CUV, NC, XML». No subió ningún
  soporte.

La foto de Yesid muestra la «Glosas Factura» de la Armada con un solo campo para
la nota y su botón «Soportes NC». Es la página de antes: el SIMED del
Dispensario la cambió por una tabla el 09-11.

**La causa, comprobada en el código.** `ingresar_nota_y_subir()` tenía tres
caminos, y solo dos estaban al día:
- la tabla (desde el 09-11) y la respuesta de glosa (desde el 14-10) suben con
  `subir_y_esperar_los_tres()`. Esa función pulsa «Iniciar subida», espera ver
  los tres «Activo» y, al confirmar, mira si sale el «RESULTADO DE ERRORES»;
- la página de un solo campo seguía con el código de antes:
  - metía los tres en la ventanita, donde se quedan en cola hasta «Iniciar
    subida»;
  - esperaba 25 s el nombre «NC_338135_». Las carpetas con el NCDGH (DS-23)
    traen «NC_NCDGH338135_HUS551353.pdf», así que nunca lo veía;
  - y confirmaba sin pulsar «Iniciar subida».

Que la ventanita de la Armada deje los soportes en cola hasta «Iniciar subida»
es lo más probable, pero no está visto. Es el mismo programa del SIMED, y el
portal dijo que faltaban los tres. Se le pidió a Yesid la foto de la ventanita.

**El arreglo.** La página de un solo campo sube igual que la tabla:
`subir_y_esperar_los_tres()`, Confirmar de la ventanita y
`_revisar_errores_al_confirmar()`. Se quitaron la espera de 25 s y la búsqueda
del nombre.

**El aviso de la clave.** En el mismo piloto, el robot dijo «No encontré
guardados el usuario y la clave», pero solo pidió el usuario: la clave estaba
guardada y sí se usó. Ahora dice cuál falta. `_lo_que_falta_guardado()` arma el
aviso.

**Cómo se probó.**
- 7 pruebas nuevas:
  - 5 de la página de un solo campo, con una ventanita de prueba que deja lo
    agregado en cola hasta «Iniciar subida», como la de verdad;
  - 2 del aviso: falta solo el usuario, o solo la clave.
- La prueba al revés: con el código de antes, las 7 fallan.
- Las 130 pruebas del robot pasan: la tabla, la respuesta de glosa, la
  Armada, las YA_PROCESADA falsas, la ventanita tarde y los estados.
- No está probado contra el portal (mandamiento 12). Lo prueba la próxima nota
  de la Armada, o esta misma si no se termina a mano.
- **Semáforo completo** (`bash scripts/verificar.sh`, en el commit 91f7ecd0):
  VERDE, con 33.043 pruebas que pasaron y 177 saltadas, en 17 minutos.

Entró con el PR #1291, que Yesid fusionó el 26-11 a las 11:35, mientras el
semáforo seguía corriendo. Terminó en verde. El CI de GitHub no corrió, otra vez
por falta de minutos, y se dejó dicho una vez en el PR.

**Lo que hay que decidir con el portal.** En la página de un solo campo el robot
escribe el número solo (338135), como en las actas 858 y 869 del SIMED. La
tabla y la respuesta de glosa piden el completo (NCDGH338135), porque el portal
lo compara con el Ministerio al subir el CUV. Si en la Armada sale «no
corresponde con el reportado ante el Ministerio», hay que cambiar
`numero_para_el_portal()` para esa página. Se le dijo a Yesid que, en la prueba
a mano, si sale ese aviso, escriba NCDGH338135.

#### PENDIENTE

- La foto de la ventanita de soportes de la Armada, y el resultado de la 338135
  a mano: si pidió el número completo o no.
- Si pide el número completo, cambiarlo en `numero_para_el_portal()` para la
  página de un solo campo, con su prueba.
- El piloto con el robot arreglado, en la próxima nota de la Armada.

#### LO QUE SIGUE

- Con la foto y el resultado de Yesid, confirmar el arreglo o ajustarlo.

#### CHANGELOG

- `tools/cargar_soportes_simed.py`:
  - `ingresar_nota_y_subir()`: la página de un solo campo usa
    `subir_y_esperar_los_tres()`, `_confirmar_modal_soportes()` y
    `_revisar_errores_al_confirmar()`, como la respuesta de glosa. Se quitó
    la espera de 25 s por «NC_<número>_»;
  - `_lo_que_falta_guardado()`: el aviso antes de preguntar dice si falta el
    usuario, la clave o los dos;
  - el resumen de la pasada 1, arriba del archivo, dice «Iniciar subida» y
    «Activo».
- `tests/test_tools/test_simed_pagina_vieja_sube_con_iniciar.py`: nuevo, con 5
  pruebas.
- `tests/test_tools/test_simed_portal_armada.py`: 2 pruebas del aviso.
- `tools/README_cargar_soportes_simed.md`: «El piloto del 26-11-2026» y «El
  aviso de la clave», en la sección de la Armada.
- `docs/CONTEXTO_DISPENSARIO_NOTAS.md`: la página de antes sube igual que la
  tabla, y el síntoma «No quedaron «Activo»» en lugar del de «Subida lista
  (después de 1s)».
