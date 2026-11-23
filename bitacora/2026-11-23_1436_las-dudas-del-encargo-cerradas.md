### Las dudas del encargo, cerradas (23-11) (Claude Code)

**Lo que pidió Yesid el 23-11-2026**, con la ficha de la bandeja y el menú de Navidad en
la pantalla: «mejor termina primero todo lo pendiente todo es todo que ya no nos quede
nada en la bolsa de dudas», y al lado de la medición con la base real: «tienes luz verde
para empezar y analisar y corregir todo». Quedó como PN-81 en
`docs/DECISIONES_DEL_AUDITOR.md`, y P-243 a P-246 quedan resueltas.

**Cómo quedó cada duda:**
- **P-246, medir con la base real: autorizada por él.** Se hace con la herramienta nueva
  `tools/medir_bandeja.py --copiar-de`:
  - copia la base con la copia de seguridad de SQLite, abriéndola solo para leer;
  - mide la copia y la borra al final;
  - no muestra datos de pacientes: solo tiempos, cuántas glosas y el plan de la
    consulta.

  Antes de cargar el motor lo apunta a la copia, así que nunca abre la base viva. No
  acepta medir la base del motor ni guardar dentro del repositorio.
- **Las otras tres las escogió Claude, por la delegación** (PN-81). Lo que se veía en su
  pantalla ya funcionaba, y cambiarlo justo antes de trabajar en vivo traía más riesgo
  que ganancia:
  - **P-243:** el botón sigue con los dos nombres. «Responder en Analizar» sale sin
    escrito y «Abrir en Analizar» con escrito: dice lo que va a pasar.
  - **P-244:** los botones repetidos quedan como están. El «Copiar» junto al escrito es
    el que se usa para pegarlo en los portales.
  - **P-245:** la nieve gruesa queda en 10 px. Va en un solo renglón, no toca la letra,
    y la prueba del menú la exige.
- **El Word de pantallazos de COOSALUD queda como está.** No es el PDF del GI: el de
  COOSALUD sale de `armar_gi_notificacion.py`, ya con el formato del 5738.
- **La figura 6 de la guía ya muestra «Zona delicada».** Se tomó del motor de prueba,
  con datos inventados (`docs/guia/README.md`).

**Dos cosas de su pantalla que no son errores, para que no queden como duda:**
- **«Vencidas» (7.313) sale más alto que «Abiertas» (7.007), y está bien.** «Vencidas»
  cuenta también las respondidas sin radicar: es la regla de Vencimientos del 30-10,
  escrita junto a la pestaña en `static/v2/v2-bandeja.js`. «Abiertas» no las cuenta.
- **En la lista de entidades de la barra hay una que se llama «zz».** No es del código:
  sale de una glosa de la base. Puede ser una prueba que quedó. Para verla: en la Bandeja,
  escribir «zz» en la casilla de la entidad.

**Qué se probó:**
- `tests/test_tools/test_medir_bandeja.py`: 5 pruebas nuevas, todas pasan:
  - mide el motor y la lista sola, sin y con el índice;
  - no trae ningún dato de paciente;
  - con `--copiar-de`, la base viva queda igual byte por byte y la copia se borra;
  - no mide la base del motor;
  - no guarda dentro del repositorio.
- A mano, con una base inventada, los cuatro casos: la huella de la base «viva» fue la
  misma antes y después (a83becfb…).
- `test_el_registro_no_repite_numeros.py` sobre el registro con PN-81.

#### PENDIENTE
- **Correr la medición con la base real en el PC**, cuando se fusione este PR y el motor
  se actualice. Yesid pega el resultado y se anota aquí, junto a la de datos inventados.
- **T1.5** (un azul y cuatro tamaños de letra) sigue esperando a que la letra de 15 px
  llegue a las demás pantallas (PN-71). No es una duda: es el orden que él escogió.

#### LO QUE SIGUE
- La medición real, y después la primera factura en vivo: HUS0000574652 (SURA ARL,
  $263.500).
- Los pasos 2 y 3 del agente (PN-80).

#### CHANGELOG
- `tools/medir_bandeja.py` (nueva) y `tests/test_tools/test_medir_bandeja.py` (nueva).
- `docs/DECISIONES_DEL_AUDITOR.md`: PN-81, y P-243 a P-246 resueltas.
- `docs/guia/img/06-bandeja-mas.png` y su nota en `docs/guia/README.md`.
