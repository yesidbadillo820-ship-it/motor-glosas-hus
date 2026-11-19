### NUEVA EPS (portal FACTRAMED): robot para contestar las glosas ítem por ítem, primera entrega (19-11)

**Lo que pidió Yesid el 19-11-2026.**
- Subió el paso a paso del portal en pantallazos (`NUEVA_EPS_FACTRAMED.docx`).
- Escribió: «vamos a trabajar con un scritp para subir unas respuestas masivas
  en el portal de nueva eps debemos buscar la factura y contestar item por item».
- Pegó los cinco textos del área (Dianeyda, SINAC).
- Después añadió: «este scrip y comandos se van a aejecutar en otro pc y
  entonces necesitamos todo el paso a paso y de unas vez los comando para
  instalar todo lo necesario».

**Lo que decidió cuando se le preguntó** (registro, sección 5.13):
- NE-01: en cada ítem, la opción «Subsanada (Glosa o devolución no aceptada)».
- NE-02: los textos van tal cual. Incluye la NOTA de la aceptación tácita y la
  Res. 3047 de 2008.
- NE-03: se contestan solo las facturas de una lista que él pasa.
- NE-04: CALIDAD y SEGUIMIENTO A LOS ACUERDOS no se contestan.
- NE-05: el robot corre en otro PC.

**Lo que se hizo.**
- **El robot** es `tools/responder_glosas_nueva_eps.py`, con dos modos que no
  guardan nada en el portal:
  - **reconocer:**
    - entra, atiende el aviso «Confirmo lectura», abre el buscador y busca con
      un agrupador;
    - abre una factura y toma nota de cada pantalla: pantallazos, listas,
      botones, campos y su tope de letras;
    - escoge la opción en UN ítem para ver qué aparece. Lo hace con todo
      envío al portal bloqueado, y después recarga la factura;
    - deja una carpeta para mandarle a Claude. El texto libre de las páginas
      va tapado: letras con x y números con 9.
  - **simulacro:**
    - busca cada factura de la lista y lee sus ítems;
    - arma el Excel del plan, con las hojas RESUMEN, ITEMS, NO_SE_CONTESTAN,
      NO_ENCONTRADAS y TEXTOS;
    - si se corta, el mismo comando sigue donde iba.
  - **piloto y masivo:** todavía se niegan, y lo dicen.
- **Los textos** están en `tools/textos_respuesta_nueva_eps.json`, uno por
  agrupador.
- **Para el otro PC:**
  - `tools/RESPONDER_NUEVA_EPS.cmd`, de doble clic y sesión normal. Instala
    Python 3.12, playwright, openpyxl y el navegador, sin administrador, y
    muestra el menú.
  - `tools/LEEME_robot_nueva_eps.txt`, con el paso a paso y los comandos de
    instalación a mano, el proxy y `setx`.
  - Si faltan las variables, el robot pregunta el usuario y la clave. La
    clave no se guarda.
  - Los cuatro archivos se entregaron también en un ZIP en el chat.
- **Pruebas** (`tests/test_tools/test_responder_glosas_nueva_eps.py`):
  - las que corren sin navegador;
  - las que corren con Chromium de verdad contra un portal de mentiras armado
    como los pantallazos.

**Por qué en otro PC.** Yesid, ese mismo día: «ese pc es el unico donde se abre
esa pagina de nueva eps y deja responder». No se sabe si es por la red de ese
PC o por su Chrome. Si el navegador del robot no abre el portal, la guía trae
dos salidas que usan el Chrome de ese PC: `--canal chrome` y `--cdp`.

**La revisión de cierre se hizo en el chat, sin agentes.** Yesid lo pidió:
«correlo sin agentes desde el chat mismo». Se detuvo la revisión con agentes
antes de que dejara hallazgos. De la revisión en el chat salieron estos
arreglos:
- La sesión se reconoce por el texto de toda la página. Antes era solo el
  texto visible, y con el menú lateral recogido el robot habría creído que no
  entró.
- En la prueba de la opción, el texto se escribe solo en un campo que aparezca
  nuevo, nunca en uno que ya estaba (un «valor aceptado», por ejemplo).
- El bloqueo de envíos va en la pestaña y en todo el navegador, y el robot no
  deja trabajar a los *service workers*. Con el bloqueo solo en el navegador,
  el portal de mentiras alcanzaba a contestar primero: lo cazó una prueba.
- Al cerrar un cartel, el robot no oprime nunca «Guardar» ni «Enviar»: solo
  «Cancelar» o un botón de enterado (OK, Aceptar…).
- La pestaña «2. Glosas» se busca por su texto exacto y fuera del menú, para
  no oprimir «Respuesta Masiva Glosas».
- Si el plan quedó abierto en Excel, se guarda con otro nombre.
- Si alguna factura terminó en error, el simulacro devuelve 1.
- winget instala Python con `--scope user`, sin administrador.

**Dos defectos que salieron con el portal de mentiras, ya arreglados.**
1. Al juntar el texto de las celdas, el número del ítem quedaba pegado al
   código («1AU0101»). El código no se reconocía y todo salía «sin regla».
2. Cuando el portal contesta «Debe seleccionar un código», la tabla se queda
   con las facturas de la búsqueda anterior. El robot las tomaba como
   resultado nuevo. Ahora, si la tabla no cambió, no la lee. Además cierra
   el cartel y, si el cartel pregunta algo, cancela.

**La primera prueba en el otro PC y la versión B, «entrar a mano» (19-11, tarde).**

**Lo que pasó.** Yesid corrió el lanzador en el otro PC:
- la instalación salió bien: playwright 1.65.2 y Chromium, con la salida en
  `D:\USUARIO CARTERA\Documents\NUEVA EPS 19-11-2026\RECONOCIMIENTO`;
- la entrada falló. El portal contestó «Usuario o contraseña inválidos, o
  usuario inactivo».

Él lo atribuyó al navegador: «solo desde esta cuenta se puede acceder a ese
portal porque el abrio otro chrome pero no paso». La evidencia dice otra cosa.
- El usuario que se escribió tenía una letra de más frente al del pantallazo 1
  del Word.
- En ese pantallazo los campos se ven del color con que Chrome los llena solo:
  en su perfil, la clave la pone Chrome. Esto lo dedujo Claude.

**Lo que se hizo (versión 19-11-2026-B).**
- `--entrar-a-mano`, que es lo que usa ahora el lanzador:
  - la persona entra al portal en la misma ventana del robot;
  - el robot no pide ni escribe claves;
  - espera hasta 5 minutos y sigue solo.
- Si la entrada automática falla y la ventana está a la vista, el robot no se
  cierra: espera a que se corrija en la ventana. Nunca reintenta solo.
- El error de la entrada dice solo lo que contestó el portal, sin el cartel
  amarillo de los RIPS que tiene pegado.
- La guía explica cómo ver la clave guardada en el Chrome donde sí abre
  (`chrome://password-manager/passwords`).
- Tres pruebas más, con la página de entrada copiada de la de verdad: el cartel
  y el mensaje. En total 62 pruebas.

**El reconocimiento del 19-11 (11:43) y la versión C: el piloto y el masivo ya guardan.**
Yesid corrió «Reconocer» con la versión B en el otro PC. Mandó la carpeta y la
lista de facturas que hay que trabajar: 1.189, sin repetidas.

Lo que mostró el portal:
- El buscador exige agrupador y código. Sin código contesta «Debe seleccionar
  el agrupador y el codigo que desea buscar». Con AU0101 trajo exactamente
  1.000 facturas, que parece un tope.
- La factura HUS564579 tiene 225 ítems: 224 de TARIFAS y 1 de AUTORIZACIONES.
- Al escoger «Subsanada…» se abre la ventana «Justificar respuesta», con
  «Justificación» (máximo 500 letras), «Valor justificado» (obligatorio, de 0
  a lo glosado), «Soporte» (PDF, no obligatorio) y «Guardar».
- «Guardar» llama a `/Auditoria/GuardarRespuestaGlosa`. Si sale bien, el ítem
  queda con «Respuesta a glosa: 999».
- Los tres envíos que se atajaron no eran guardados: eran lecturas de la
  página (`Servicios/Index`, `ListarSoportes`) y el revisor de la sesión
  (`Account/Autenticado`). El «puede que guarde solo» fue una falsa alarma.
- Una lista con un valor distinto de 999 abre «Confirmar glosa», que ACEPTA la
  glosa. Las SO3701 piden el «ID de entrega» de MIPRES.

**Lo que decidió Yesid** (NE-06 y NE-07):
- los textos van sin la NOTA de la aceptación tácita, y AUTORIZACIONES en su
  versión corta de 496 letras;
- el «Valor justificado» es el valor glosado completo de cada ítem.

**Lo que se hizo (versión 19-11-2026-C).**
- `--piloto`: una factura (`--solo`) y, por defecto, un ítem. En cada ítem que
  se contesta el robot:
  - escoge 999, y solo si la lista lo trae con ese valor;
  - comprueba que se abrió «Justificar respuesta»;
  - escribe el texto y el valor, los vuelve a leer y oprime «Guardar»;
  - espera a que el ítem diga «Respuesta a glosa:»;
  - al final recarga la factura y cuenta lo guardado contra el portal.
  Si todo quedó, deja `piloto_ok.json`.
- `--masivo`: toda la lista, solo con el `piloto_ok.json` del mismo día.
  - Retoma donde iba y no toca lo ya respondido.
  - Tres ítems seguidos sin guardar lo detienen.
  - Deja un pantallazo por factura y el Excel con RESUMEN, ITEMS,
    NO_SE_CONTESTAN y NO_ENCONTRADAS.
- Los textos de 500 letras quedaron en el JSON, y un texto que no quepa ni se
  guarda ni se recorta.
- El lanzador suma las opciones 3 (piloto) y 4 (masivo), y la guía los pasos 6
  y 7.
- La lista de las 1.189 facturas va en un TXT dentro del ZIP. No se sube al
  repositorio.
- Las pruebas pasan de 62 a 70. El portal de mentiras ahora copia la ventana de
  verdad y guarda en el servidor. Destaparon dos cosas, ya arregladas:
  - la errata del portal: el enlace dice `RespustaGlosa`;
  - un segundo aviso de error igual al primero no se reconocía. Ahora se
    marcan los avisos que ya están antes de guardar.
- `verificar.sh` de la versión B había salido ROJO por esta misma nota (dos
  PENDIENTE). Se arregló en la #1201.
- `verificar.sh` de la versión C salió VERDE: 31.004 pruebas pasaron, en 12
  minutos. Yesid fusionó la #1204 a las 17:24, cuando la verificación iba en el
  17%; el resultado llegó después. El CI de GitHub salió rojo sin correr: ningún
  trabajo tuvo máquina, igual que en la rama principal.

**La versión D (19-11, 1 pm): la lista vencía ese día.** Yesid: «ayudame que
eso se me vence hoy y debemos dejarlas cargadas». La versión C no alcanzaba:
1.189 facturas, algunas de 225 ítems, a uno o dos segundos por ítem más unos
nueve por factura. Lo que cambió lo propuso Claude; la forma de contestar es la
misma (NE-01, NE-06, NE-07):
- **Guardado rápido (`--guardar rapido`, el de siempre desde la D).**
  - Hace lo mismo que una persona, dentro de la página: escoge «Subsanada…»
    (solo con el valor 999), el portal arma su ventana «Justificar
    respuesta», el robot la llena y la envía como el botón «Guardar».
  - No espera las animaciones ni mueve el ratón.
  - El portal recibe lo mismo que cuando una persona oprime «Guardar»: la marca
    de la página, el texto, el valor y el soporte vacío.
  - Medido contra el portal de mentiras con las pausas de verdad: 0,10 s por
    ítem, contra 0,70 s de la C, y la factura de 40 ítems en 9,5 s en vez de
    28,8 s. En el portal de verdad hay que sumarle lo que tarde FACTRAMED en
    contestar.
- **Menos esperas por factura.** El aviso «Confirmo lectura» solo salió al
  entrar (reconocimiento): ya revisado, no se espera en cada página. Además se
  revisa más seguido si los ítems ya se quietaron.
- **El masivo en varias ventanas (`--parte K/N`, opción 5 del lanzador).**
  - Cada ventana contesta su pedazo de la lista y lleva su propio avance y su
    Excel.
  - Lo que otra ventana o corrida del día ya respondió no se vuelve a abrir.
  - La primera ventana anota de paso las facturas de las demás, para que no
    vuelvan a recorrer el buscador.
  - No se sabe si el portal deja dos sesiones del mismo usuario. Si saca a una,
    esa ventana se detiene diciendo que se cerró la sesión.
- **El piloto pasa a tres ítems, y cada forma de guardar pide su piloto del
  día.** El piloto_ok.json de la C no deja arrancar el masivo rápido.
- **Sesión cerrada.** Si el portal muestra la página de entrada, el robot se
  detiene y no da nada por guardado:
  - lo caza al abrir la factura y al recargarla, y eso está probado;
  - si el guardado llega desviado a otra página, también lo marca, pero esto
    solo se puede ver contra el portal de verdad.

#### PENDIENTE
- **El piloto de la versión D en el otro PC** (opción 3, tres ítems de una
  factura de la lista; HUS568960 sale en la primera búsqueda) y revisar en el
  portal que digan «Respuesta a glosa: 999» con el texto completo. Con eso, el
  masivo rápido, en una o varias ventanas.
- **Ver si el portal deja varias sesiones del mismo usuario.** Si al entrar con
  la segunda ventana se detiene la primera, se sigue con una sola.
- **Juntar los Excel de las partes** cuando termine el masivo: cada ventana deja
  el suyo (`RESPUESTAS_NUEVA_EPS_<fecha>_parteKdeN.xlsx`).
- **Las SO3701 se contestan a mano:** piden el «ID de entrega» de MIPRES.
- **Las facturas detrás del tope de 1.000 por código** pueden salir en
  NO_ENCONTRADAS. En la muestra del reconocimiento (60 de las 1.000 de AU0101,
  de HUS479293 a HUS572612), 24 están en la lista: el tope no deja por fuera
  solo las nuevas. Si salen muchas, se busca otra forma de ubicarlas.
- **«Respuesta Masiva Glosas» puede servir más que el ítem por ítem.** Si
  acepta un archivo, quizá baste con armarlo desde el simulacro. El
  reconocimiento toma nota de esa pantalla sin tocarla.

#### LO QUE SIGUE
- Piloto D en el otro PC y, si sale bien, el masivo rápido con
  `facturas_nueva_eps_19-11-2026.txt`, en 2 o 3 ventanas si el portal lo deja.
  Vence el 19-11-2026.

#### CHANGELOG
- `tools/responder_glosas_nueva_eps.py` (nuevo, versión 19-11-2026-A).
  Playwright sync, con el import protegido para que las pruebas corran sin él.
  - Modos: `--reconocer`, `--simulacro`, `--piloto` y `--masivo` (los dos
    últimos se niegan con código 2).
  - Listas: `--lista` (.xlsx o .txt), `--facturas`, `--solo`, `--hoja`.
  - Otras banderas: `--salida`, `--con-cabeza`, `--cdp`, `--canal` y `--lento`.
  - Bloqueo de red: `page.route` más `context.route` abortan todo lo que no
    sea GET durante la prueba de la opción. El contexto se abre con
    `service_workers="block"`.
  - Avisos del navegador: acepta los alert y los beforeunload; cancela los
    confirm y los prompt.
  - Tabla: con el API de DataTables (todo en una página, o página por página
    si el servidor pagina), y sin él con el botón «Siguiente».
  - «Tabla quieta»: tres lecturas iguales del contador de cambios y sin
    «Procesando».
  - Índice factura → «Responder»: por agrupador y, si hace falta o la tabla
    llega a 1.000, código por código.
- `tools/textos_respuesta_nueva_eps.json` (nuevo).
- `tools/RESPONDER_NUEVA_EPS.cmd` (nuevo, CRLF).
- `tools/LEEME_robot_nueva_eps.txt` (nuevo).
- `tests/test_tools/test_responder_glosas_nueva_eps.py` (nuevo, 59 pruebas). Con
  Chromium pasan las 59. Sin playwright, como en el CI, pasan 48 y se saltan
  las 11 de navegador. Las de navegador son:
  - la entrada y el aviso;
  - la clave mala;
  - el reconocimiento completo: bloqueo, tope de 1.000 letras y esqueleto sin
    datos del paciente;
  - el simulacro, también retomando;
  - el buscador que exige código;
  - la prueba de la opción sin campo nuevo;
  - los tres casos de cerrar carteles;
  - `main()` de punta a punta, que comprueba que ni el usuario ni la clave
    quedan en ningún archivo.
- `docs/DECISIONES_DEL_AUDITOR.md`: sección 5.13, de NE-01 a NE-05.
- Versión 19-11-2026-B:
  - `--entrar-a-mano`, con `esperar_entrada_a_mano()`;
  - `iniciar_sesion(..., a_mano, puede_esperar)`, que espera hasta
    `ESPERA_A_MANO_S` = 300 s;
  - `_aviso_de_la_entrada()` quita el cartel de los RIPS del error;
  - el lanzador usa `--con-cabeza --entrar-a-mano`;
  - 62 pruebas.
- Arreglo del 19-11 (tarde): esta nota tenía dos veces la sección PENDIENTE y
  `test_la_bitacora_no_choca.py` puso ROJO el `verificar.sh` de la versión B.
  Se pasó a una sola de cada sección.
- Versión 19-11-2026-C:
  - `--piloto` y `--masivo` ya guardan;
  - `--max-items` es el tope de ítems del piloto;
  - funciones nuevas: `guardar_item()`, `responder_factura()`, `piloto()`,
    `masivo()` y `escribir_informe_guardado()`;
  - el índice factura → «Responder» se comparte en `indice_facturas.json`;
  - JS nuevos: `JS_ESCOGER_EN_ITEM` (exige el valor 999), `JS_VENTANA`,
    `JS_RESPONDIDOS`, `JS_MARCAR_AVISOS` y `JS_AVISOS_SIN_MARCA`;
  - el conteo sale de `#c-glosas`;
  - `REQUIERE_ID_ENTREGA` para SO3701;
  - el tope de letras (`tope_letras` = 500) va en el JSON de textos;
  - 70 pruebas.
- Versión 19-11-2026-D:
  - `--guardar rapido|ventana` (por defecto `rapido`): `guardar_item_rapido()`
    con `JS_GUARDAR_RAPIDO`. Escoge 999 y avisa el `change`, revisa la ventana
    del portal y la envía con `requestSubmit()`. Reconoce el error por el aviso
    nuevo o porque la respuesta llegó y el ítem no cambió (`performance`,
    `responseStatus`), y el desvío por `redirectEnd`.
  - `--parte K/N`: `leer_parte()`, `facturas_de_la_parte()`; avance
    `avance_masivo_parteKdeN.json`, Excel y registro con `_parteKdeN`;
    `_respondidas_en_otros_avances()`; `construir_indice(..., tambien=)` anota
    de paso las facturas de las otras partes.
  - El masivo pide un `piloto_ok.json` con el mismo `modo_guardar` (sin la
    clave, es de la C: «ventana»). `--max-items` por defecto 3.
  - `_esperar(..., pausa=)`, `PAUSA_RAPIDA_S` = 0,2; `_aviso_de_pagina()` con
    `_AVISO["revisado"]`; la recarga espera dos conteos iguales.
  - `JS_PIDE_CLAVE` y `SESION_CERRADA` al abrir y al recargar la factura.
  - Lanzador: opción 5 (masivo en varias ventanas), 6 salir. Guía: paso 8.
  - El portal de mentiras ahora tiene la marca `__RequestVerificationToken`, el
    soporte `ar`, la ventana que se limpia al guardar, los avisos que no se
    repiten y la sesión que se cierra. Pruebas: de 70 a 121; las del guardado
    corren con las dos formas.
