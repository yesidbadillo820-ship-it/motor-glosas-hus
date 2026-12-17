### SIMED: el PDF sube de verdad y el robot retoma; renglones iguales en su lugar; FOMAG sin ventana (17-12)

**El #1545 quedó fusionado y VERDE.** Yesid lo fusionó a las 9:08. La batería del mismo
árbol: 41.060 pruebas pasan, 111 se saltan, 29 min 42 s, y la cobertura de
`glosa_service.py` queda en 88,59 %.

**HUS0000583503 (Dispensario) en el SIMED:**
- **Ensayo (trabajo #75, 9:13): bien.** «Con la plata hay 2 maneras de repartir…; una sola
  va en el orden del motor». Las 16 objeciones tienen su respuesta. Quedó «Listo para el
  piloto».
- **Radicación (trabajo #76, 9:18): dudosa.**
  - En la objeción #1 el robot escribió el escrito y puso el PDF en «Soportes».
  - Al segundo oprimió «Iniciar subida». El botón no se dejó oprimir en 5 segundos.
  - Aun así oprimió «Confirmar», y después se detuvo.
  - La #1 pudo quedar contestada sin el PDF. Las demás no se tocaron y la factura no se
    envió: el robot no llegó al botón verde.

**Por qué.** El robot de las notas (`cargar_soportes_simed.py`) sube bien en ese mismo
cargador del SIMED, el de jQuery, porque espera cada paso:
1. que el cargador esté;
2. que el archivo salga en su lista («template-upload»);
3. que quede subido («template-download»).

El de las respuestas ponía el archivo y oprimía «Iniciar subida» al segundo. Si el
cargador todavía no escuchaba, el archivo no entraba a la lista y el botón seguía apagado.

En una prueba con un cargador de mentira, en un navegador de verdad, que tarda un poco
en arrancar, la subida de antes da el mismo mensaje del trabajo #76: «Iniciar subida no
se dejó oprimir: Locator.click: Timeout 5000ms exceeded». No es la prueba del SIMED real:
esa sale del próximo ensayo, que ahora sí toca el cargador.

**Lo que se arregló (`tools/radicar_glosas_simed.py`):**
- **El PDF sube de verdad.** `subir_el_pdf` hace lo mismo que el robot de las notas:
  - busca el campo de archivos dentro del cargador, no el primero de la página;
  - espera a ver el PDF en la lista y, si no sale, vacía el campo y lo pone otra vez. Si
    se vuelve a poner el mismo archivo sin vaciar el campo, el navegador no avisa del
    cambio; con Horus pasó lo mismo;
  - oprime «Iniciar subida» y espera hasta verlo subido;
  - si el SIMED no lo acepta, lo dice con lo que muestra el cargador.
- **Sin el PDF no se confirma.** Si el PDF no sube, la ventana de la objeción se cierra sin
  «Confirmar», queda un pantallazo (`…_SIN_PDF_<n>.png`) y el motivo dice lo que mostraba
  el cargador.
- **El aviso al motor va justo antes del primer «Confirmar»**, que es lo primero que queda
  guardado en el SIMED: lo subido queda «Activo» solo con él. Si el PDF de la primera
  objeción no sube, la glosa vuelve a la cola y no queda «dudosa».
- **El robot retoma donde quedó.** Si el SIMED ya tiene una objeción contestada con el
  escrito del motor y $ 0 aceptado, no la vuelve a escribir. Le sube el PDF si le falta, la
  confirma y sigue con las demás. Si tiene otro escrito o plata aceptada, no escribe
  encima: la mira una persona. Antes se detenía con cualquier contestada.
- **El ensayo prueba el cargador.** Pone el PDF en «Soportes» hasta verlo en la lista, sin
  oprimir «Iniciar subida», y deja el pantallazo `…_ENSAYO_PDF`. Las contestadas del
  motor las abre para revisarlas y no las cuenta como guardadas por el ensayo.

**Renglones del mismo valor, uno a uno (lo decidió Claude, por G-75).** La HUS0000582761
tiene 36 renglones. Si dos valen lo mismo con escritos distintos y el SIMED muestra las
mismas objeciones, el robot se detenía. Ahora cada objeción va con el renglón de su lugar,
pero solo si toda la plata cuadra en el orden del motor. Ese orden es el del detalle del
DGH, que es el del SIMED, como en las partes de la 583503. Si un solo valor no cuadra en su
lugar, no adivina, y el motivo trae las dos listas.

**FOMAG sin ventana (G-76).** Yesid, mirando el robot del SIMED: «este bot no genera una
pestaña de navegacion adicional esto se podria implementar para las demas entiidades».
- El de Horus abría siempre su ventana. Ahora trabaja sin ella mientras Horus conserve la
  sesión del perfil del robot. Si el navegador sin ventana no arranca, abre la ventana como
  antes, en vez de fallar.
- Si Horus pide entrar de nuevo, se abre la ventana para el «No soy un robot».
- SIMED, DUSAKAWI, COOSALUD, MUTUAL SER y NUEVA EPS ya trabajaban sin ventana.
- GENESIS usa la pestaña del Chrome donde entra la persona, y no abre otra.

**Cómo se probó.**
- 10 pruebas del cargador en un navegador de verdad: el que tarda, el campo de más, el ya
  «Activo», el que no acepta el archivo, el que no termina y la reproducción del trabajo #76.
- 15 pruebas nuevas del robot con el SIMED imitado:
  - 7 de radicar: el PDF que no sube, el aviso y retomar las contestadas;
  - 3 del ensayo con el cargador;
  - 5 de las objeciones uno a uno.
- 6 nuevas de la sesión de Horus sin ventana. Una es la del navegador sin ventana que no arranca: entonces abre la ventana, como antes.
- Pasan 62 del SIMED y 120 entre FOMAG, el cargador y el botón sin letrero.

#### PENDIENTE

- **HUS0000583503:**
  1. Yesid mira en el SIMED la objeción #1: si quedó contestada y si en «Soportes» tiene
     el PDF.
  2. En la ventana de «Marcar radicada» oprime **«No quedó»**: la factura no se envió.
  3. Con este PR fusionado y el autodespliegue: el ensayo (ahora prueba el cargador) y
     «🤖 Radicar en SIMED» con el GI-33-5881-2026. El robot retoma desde la #1.
- La salida del `--aplicar` de `corregir_el_gi.py` para la HUS0000585876.
- Ver con un ensayo de FOMAG que Horus deja trabajar sin ventana con la sesión guardada.

#### LO QUE SIGUE

- HUS0000582761: volver a analizar el CL0101 con la entidad DISPENSARIO MEDICO
  BUCARAMANGA, pegar los escritos, el ensayo y radicar en SIMED.
- #241 (la tarifa del contrato 440 en servicios de octubre de la 583503): sin la fecha del
  servicio el motor no aparta la fila del contrato. Mirar por qué no leyó la fecha.

#### CHANGELOG

- `tools/radicar_glosas_simed.py`:
  - nuevos `subir_el_pdf`, `NoSubioElPdf`, `_el_cargador`, `ESPERA_DEL_CARGADOR`,
    `ESPERA_DE_LA_COLA` y `ESPERA_DE_LA_SUBIDA`, con los lectores de la cola de
    `cargar_soportes_simed`;
  - nuevos `lo_que_tiene_el_simed`, `es_la_del_motor`, `_abrir_la_contestada` y
    `_sin_el_pdf`;
  - `radicar()`: el aviso antes de `confirmar_modal`, retoma las contestadas y no confirma
    sin el PDF;
  - `ensayar(…, pdf)`: prueba el cargador sin «Iniciar subida» y revisa las contestadas;
  - `emparejar()`: ya no se detiene por las contestadas, y `_en_su_lugar` resuelve los
    renglones del mismo valor cuando toda la plata cuadra en el orden del motor.
- `tools/radicar_glosas_fomag.py`: `_abrir_el_perfil`, `_ya_tiene_la_sesion` y
  `abrir_sesion` sin ventana, con la ventana si Horus pide entrar o con `--con-cabeza`.
- Docs:
  - `docs/CONTEXTO_DISPENSARIO_GLOSAS.md`: cómo empareja y cuándo se detiene;
  - `tools/README_radicar_glosas_fomag.md`: la sección 3, sin ventana;
  - `docs/DECISIONES_DEL_AUDITOR.md`: G-76.
- Pruebas:
  - `tests/test_tools/test_simed_sube_el_pdf.py` (nuevo, 10);
  - `tests/test_tools/test_radicar_glosas_simed_escribe.py`: el SIMED imitado sube con
    `subir_el_pdf`; 15 pruebas nuevas;
  - `tests/test_tools/test_radicar_glosas_fomag.py`: `TestLaSesion` con 6 pruebas nuevas.
