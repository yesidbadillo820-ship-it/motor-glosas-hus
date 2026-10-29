### Página nueva: Inicio, bandeja, radicación, calendario en Conciliación, pre-auditoría, logos e ingreso (29-10)

**Qué pidió Yesid.** Con la bandeja ya fusionada (PR #1039), miró `/v2` en el
PC y dio cinco puntos («listo vamos por partes»). Después pidió dos cosas
más: los logos de la página de siempre y un ingreso como el de la maqueta.
Quedó todo en `docs/DECISIONES_DEL_AUDITOR.md`, de PN-08 a PN-15, y lo que
falta decidir en P-153 a P-156.

**Lo que se hizo.** Se hizo todo sin agentes y sin gastar en IA. Las fotos se
tomaron con un motor de prueba con datos inventados.

1. **Inicio** («que se salude al gestor y que tenga cosas mas importes»):
   - abre con «Buenas tardes, Yesid»;
   - debajo va «Lo primero de hoy», en orden de urgencia:
     - lo que vence hoy;
     - las mesas de hoy, con «Entrar a la reunión»;
     - los escritos que el motor detuvo;
     - las ratificadas que esperan la mesa;
     - lo que vence en 3 días;
     - lo listo para radicar.

   Cada renglón abre la bandeja ya filtrada. La bandeja tiene la pestaña
   nueva «Ratificadas».
2. **Bandeja:**
   - **El paciente.** La glosa que llegó con «N/A» toma el nombre y el
     documento de la factura (FEV) en Y:, con el lector del bot de
     devoluciones, y lo guarda. Solo lo ve quien ve al paciente.
   - **El escrito.** El de su foto (HUS0000538275) es del 28-09: ese día no
     respondió ninguna IA que lee PDF y salió sin el mapa de folios. Con el
     mapa, el motor ya escribe «según la epicrisis, folio 3, … lo realizó el
     Dr. …». Ahora la ficha avisa cuando un escrito de una causal clínica no
     da ni folio ni página, y ofrece volver a escribirlo en Analizar.
   - **Tarifas y cobertura.** En las glosas que son solo de tarifas (TA) o
     de cobertura (CO), Analizar ya no gasta la lectura de folios y lo dice
     en «Revisado».
   - **Cobertura.** El escrito sabe que el HUS es de tercer y cuarto nivel,
     con un amplio portafolio de servicios. Con la Policía solo dice el
     nivel, sin afirmar qué incluye su plan (MG-11).
3. **Radicación y plazos:**
   - el informe de lo radicado en Y:, que solo salía en Excel, ahora deja
     sus cifras para la pantalla;
   - se ve el recorrido radicadas → glosadas → ratificadas → devueltas;
   - se compara cuánto se glosa y se devuelve con los soportes mal
     nombrados o incompletos, frente a los que van en regla;
   - salen las causales que más llegan y las tablas por entidad, por quién
     radicó y por mes;
   - se arma y se actualiza desde la pantalla, con su avance.
4. **Conciliaciones:**
   - el calendario quedó arriba en la pestaña «Conciliación» de la página
     de siempre, como la maqueta: el mes con una pastilla por mesa, la ficha
     al lado, «+ Agendar mesa», las próximas mesas, las mesas sin acta y las
     cifras del mes;
   - trae todo lo del calendario de `/v2`;
   - «Abrir el acta» la carga en la mesa de abajo, y «Armar el acta» llena
     la entidad, el NIT y la fecha;
   - en `/v2`, «Conciliaciones» abre esa pestaña. El calendario aparte se
     quitó.
5. **Pre-auditoría:**
   - las cifras que mostraba `/v2` pasaron arriba de `/preauditoria`, con
     las tarjetas de la maqueta;
   - el menú de `/v2` abre esa página.
6. **Logos:**
   - el del HUS va en el menú de `/v2`;
   - el de SINAC, al pie del menú y en el ingreso;
   - la marca «SINAC●» va arriba, como en la página de siempre.
7. **Ingreso** («todo plano y sin nada de brillo»):
   - como la maqueta: el panel oscuro con los logos y lo que hace el motor,
     y la tarjeta para entrar, con el ojo de la clave;
   - en Halloween y Navidad se disfraza como el de la página de siempre.

**Lo que no cuadra (visto de paso).**
- **La maqueta de la pre-auditoría no es la de los oficios.** Muestra lotes de
  facturas con hallazgos y «Marcar como corregida». Por eso no se rehízo la
  página (P-156).
- **Los dos logos son difíciles de encajar.** El del HUS (`static/logo.png`)
  trae mucho blanco arriba y abajo. El de SINAC (`static/sinac-logo.png`) es
  muy largo (1429 × 252) y lleva unas franjas a la derecha. No se tocaron los
  archivos: el blanco se recorta con CSS.

#### PENDIENTE
- **Que Yesid mire las fotos de esta tanda y diga si sigue** (PN-03).
- **El caso real en el PC** (mandamiento 12):
  - el nombre del paciente de una glosa del Dispensario, leído de su FEV;
  - volver a escribir la HUS0000538275 en Analizar y ver que salgan el folio,
    el servicio y el médico;
  - armar el informe de lo radicado en Y: desde «Radicación y plazos»;
  - agendar una mesa en «Conciliación» y armar su acta desde la ficha.
- **Lo que decide Yesid:**
  - P-153: guardar el nombre leído;
  - P-154: que el motor aprenda de las ratificadas;
  - P-155: el escrito clínico sin folio, ¿aviso o «No listo»?;
  - P-156: la pre-auditoría como su maqueta.

#### LO QUE SIGUE
- Con el visto bueno de Yesid, P-154. Es su pedido de «bajar el índice de
  ratificación»: que al responder una glosa la IA reciba lo que la misma
  entidad ya ratificó por esa causal.

#### CHANGELOG
- `app/services/bandeja_glosas.py`:
  - `resumen` trae `ratificadas` y `valor_vencidas`;
  - `paciente_de_la_factura` y `completar_el_paciente` leen la FEV con
    `tools/auditar_devoluciones_eps.datos_fev`;
  - `la_prueba_del_escrito` dice si el escrito da folio o página.
- `app/api/routers/bandeja_glosas.py`: `GET /bandeja-glosas/{id}/paciente`,
  `PruebaOut` y los campos nuevos.
- `app/services/catalogo_glosas.py`: `pide_la_prueba_clinica`, con TA y CO
  fuera.
- `app/api/routers/analizar.py`: sin el pre-pase forense en TA y CO, salvo
  PDF subidos a mano; lo dice en «Revisado».
- `app/services/glosa_ia_prompts.py`: en el módulo CO, la regla del nivel de
  complejidad del HUS.
- `app/services/informe_radicacion_y.py`: `para_la_pantalla`,
  `guardar_pantalla` y `leer_pantalla` (`data/informes_radicacion_y/pantalla.json`).
  En el router: `GET /radicacion-y/pantalla`.
- `static/conciliacion-calendario.js` y `.css` (nuevos). `static/index.html`
  los carga en «Conciliación».
- Se quitó `static/v2/v2-calendario.js`, y en `v2.css` las reglas que solo
  usaba ese calendario.
- `static/preauditoria.html`: `#pa-resumen` y `cargarResumenArriba`.
- `static/v2.html`, `v2-base.js`, `v2-inicio.js`, `v2-bandeja.js`,
  `v2-pantallas.js` y `v2.css`:
  - Inicio, ratificadas, paciente y aviso de la prueba;
  - radicación en pantalla;
  - el menú abre la página de siempre en Conciliaciones y Pre-auditoría, y
    `#/calendario` y `#/preauditoria` llevan allá;
  - los logos y el ingreso nuevo.
- Pruebas:
  - nuevas en `test_bandeja_de_glosas.py`: ratificadas, paciente de la FEV
    y aviso de la prueba;
  - nuevas en `test_analizar_usa_el_forense.py` (TA y CO) y
    `test_informe_radicacion_y_api.py` (la pantalla);
  - archivos nuevos `test_el_calendario_vive_en_conciliacion.py` y
    `test_la_preauditoria_en_su_pagina.py`;
  - ajustadas `test_conciliacion_un_solo_camino.py` y
    `test_el_portal_no_llama_rutas_que_no_existen.py`.
