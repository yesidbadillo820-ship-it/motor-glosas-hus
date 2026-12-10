### G-73 grupo E, lote 5: GENESIS (PROTEGER) radica desde la ventana de «Marcar radicada» (09-12)

Del grupo E del informe, Yesid escribió el 09-12-2026: «E: de acuerdo con la propuesta
de cada una». Para P-263 la propuesta era «Se construye, como el de Horus». Este lote lo
hace. Rama `opencode/g73-grupo-e-lote-5`, PR en borrador contra `motor-glosas`.

**Lo que había.** El robot de consola (`tools/responder_glosas_genesis.py --radicar`)
radicó la NG-454-68001 el 25-11, pero había que darle a mano la NG, el CUV y el .json, y
preguntaba en la consola antes de guardar. La ventana de una glosa de PROTEGER decía
«falta conectarlo» y pedía el pantallazo.

**Lo que hay ahora.** La ventana de una glosa de PROTEGER trae **«🧪 Ensayo sin guardar»**
y **«🤖 Radicar en GENESIS (PROTEGER)»**, como la de Horus. El robot nuevo
(`tools/radicar_glosas_genesis.py`) usa las piezas del portal del de consola y no pide
nada a mano:
- **la NG:** abre el detalle de cada NG pendiente de «Notificación Glosa» hasta encontrar
  la factura. Antes borra lo que haya quedado en «Buscar en la tabla» y pide la lista
  entera, porque GENESIS la muestra por páginas. Si la factura sale en dos NG, dos veces
  en la misma, o en ninguna, no escoge;
- **el CUV y el .json:** los busca el motor en la misma carpeta, primero en el servidor
  de radicación y, si no están, en net22. Qué es cada archivo lo dice su nombre, porque el
  índice de soportes toma por RIPS también el `ResultadosDoker_….json`. Si hay dos, o no
  están, el motor dice qué encontró y el robot la deja para una persona;
- **el escrito y lo aceptado:** de los renglones del motor, sin el «$» (lo borra
  GENESIS). Si los conceptos traen escritos distintos, va a una persona: GENESIS tiene
  una sola casilla por servicio;
- **antes de escribir:** GENESIS tiene que traer un solo servicio, y su VALOR GLOSA tiene
  que ser lo objetado en el motor. Es el mismo cuidado de Horus, que empareja código y
  valor;
- **el GUARDAR:** lo autoriza la ventana del motor. Contesta las dos preguntas de GENESIS
  como en el piloto, y queda radicada si la NG sale de pendientes; si no, queda dudosa,
  con «✔ Sí quedó» y «✖ No quedó».

El robot no tiene la clave. Usa el Chrome que una persona abre con
`tools\ABRIR_CHROME_GENESIS.cmd`, donde entró con su usuario. Si algo falla antes de
guardar, toma la foto y recarga la página, para que el formulario lleno no quede en el
Chrome de la persona.

**En el libro de radicación.** PROTEGER (el nombre que diga PROTEGER) es GENESIS, nace
«para el robot» y tiene su bot (`genesis-radicar`). La de PROTEGER que entró al libro
antes de hoy quedó sin portal: al pedirla la ventana, toma el de hoy. Las pantallas de
«Radicar respuestas», POR_VENCER y la ficha del pagador dicen «con el robot del motor».
La dirección del portal (genesis.protegereps.com) y el aviso de P-252 siguen como estaban.

**Lo que no cuadraba.** La de PROTEGER cuyo nombre no dice PROTEGER (por ejemplo
«CAJACOPI EPS S.A.S.») la reconoce la ficha por el NIT, pero el libro toma el portal por
el nombre. Esa no la toma el robot, y la ventana lo dice con el nombre que trae.
«CAJACOPI» solo no se tomó como PROTEGER: también se llama así la caja de compensación.

#### PENDIENTE
- **El ensayo y el piloto en el PC**, con la orden de Yesid: «🧪 Ensayo sin guardar» con
  la glosa de una factura de PROTEGER que esté pendiente en GENESIS, y después el piloto
  de 1.
- **Pedir toda la lista de NG** se probó con la copia de GENESIS, no con el portal. Si
  GENESIS no deja, el robot mira la página que se ve y lo dice. El ensayo lo mostrará.
- **Glosas de varios servicios** y **escritos distintos por concepto** siguen yendo a una
  persona (v1, como el robot de consola).

#### LO QUE SIGUE
- La batería de este lote, el push y el PR en borrador.

#### CHANGELOG
- `tools/radicar_glosas_genesis.py` (nuevo): el robot de la cola (`radicador_comun.correr`,
  con `avisa_el_bot`), `buscar_la_ng`, el ensayo que no guarda y recarga, y el freno del
  valor de GENESIS.
- `app/services/cuv_y_rips.py` (nuevo): el CUV y el RIPS de la factura, de la misma
  carpeta, con tope de 15 s para los servidores.
- `app/services/radicacion_eps.py`:
  - GENESIS en `PORTALES_AUTOMATIZABLES` y en `PORTALES_QUE_ESCRIBEN_LA_RESPUESTA`;
  - `PORTALES_QUE_PIDEN_CUV_Y_RIPS`, la pista «PROTEGER» y `BOT_DEL_PORTAL`;
  - `lo_que_lleva_el_robot` lleva `archivos`;
  - `volver_a_mandar_al_robot` le pone el portal de hoy a la fila sin portal.
- `app/services/radicacion_entidades.py` (`canal_de`): con el robot, modo ROBOT, y siguen
  la dirección del portal y el aviso P-252.
- `app/services/robot_desde_la_ventana.py`: el nombre y lo que hace la persona.
- `app/services/bots_hus.py`: el bot `genesis-radicar`, sin «Mostrar el navegador».
- `app/services/bandeja_glosas.py` y `app/services/por_vencer.py`: el texto de la que el
  robot no toma.
- `static/index.html`: PROTEGER (GENESIS) en «Radicar respuestas» y lo que hace el piloto.
- `tests/test_tools/genesis_de_prueba.html`: la variante `?paginado=1`.
- Docs: `tools/README_radicar_glosas_genesis.md` (nuevo), la guía (3.2, «Marcar radicada»),
  la exposición, `docs/POR_VENCER.md` y `docs/ARQUITECTURA_V3_PILAR1_RPA.md`. El registro
  no se toca: P-263 sigue diciendo «Falta hacerlo» hasta que se fusione, como los demás.
- Pruebas nuevas:
  - `tests/test_tools/test_radicar_glosas_genesis.py` (31, con la copia de GENESIS);
  - `tests/test_services/test_cuv_y_rips.py` (29);
  - `tests/test_services/test_genesis_desde_la_ventana.py` (17).
- Pruebas ajustadas (el canal de PROTEGER de antes):
  - `test_marcar_radicada_por_su_canal.py`;
  - `test_el_correo_de_todas_las_entidades.py`;
  - `test_la_ficha_del_pagador.py`;
  - `test_la_ficha_sale_por_el_nit.py`;
  - `test_por_vencer.py`;
  - el conteo de `test_bots_corren_de_verdad.py` (44).
- `tests/test_frontend/test_glosin_el_robotcito.py`: la prueba de DAN acepta también el saludo de
  la madrugada («¡Trabajando temprano», de 0 a 5 de Bogotá). No es de este lote: con solo
  tres saludos, la batería salía ROJA en cualquier rama que corriera a esa hora (le pasó
  a R8 a las 00:0x). El mismo arreglo, idéntico, va en R8, E5 y E6.
- La primera batería completa salió ROJA con 1 falla de este lote: la guardia de
  `test_un_solo_lector_de_pesos.py` encontró que el robot traía su propio lector de
  pesos (`valor_de_genesis`). En tools/ la regla vive en un solo sitio, `_dinero`,
  porque llegaron a convivir diez copias y cuatro estaban mal. Ahora el robot lee con
  `a_entero` y escribe con `a_texto`. `valor_de_genesis` solo decide si la celda trae
  alguna cifra, porque `a_entero` da 0 tanto si no se pudo leer como si vale $0.
