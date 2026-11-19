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

#### PENDIENTE
- **Armar el paso de guardar con la carpeta RECONOCIMIENTO.** Yesid la corrió
  con la versión B en el otro PC (19-11, 11:43) y la mandó con la lista de
  facturas que hay que trabajar. De ahí sale qué botón se oprime, qué confirma
  y si el portal guarda solo al escoger la opción. Antes de eso no hay piloto
  ni masivo (G-31).
- **El texto de AUTORIZACIONES tiene 1.047 letras.** Si el campo del portal
  admite 1.000, el reconocimiento lo va a decir. Qué hacer en ese caso lo
  decide Yesid: el robot no recorta nada solo.
- **«Respuesta Masiva Glosas» puede servir más que el ítem por ítem.** Si
  acepta un archivo, quizá baste con armarlo desde el simulacro. El
  reconocimiento toma nota de esa pantalla sin tocarla.

#### LO QUE SIGUE
- Con la carpeta RECONOCIMIENTO: escribir el guardado, con el piloto de una
  factura obligatorio, el pantallazo `<factura>_cierre.png` con el aviso del
  portal (G-30) y el masivo solo después del piloto.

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
