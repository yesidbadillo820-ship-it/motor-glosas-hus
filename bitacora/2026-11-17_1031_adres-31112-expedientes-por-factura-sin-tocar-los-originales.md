### ADRES 31112: el expediente de cada factura, sin tocar los originales (17-11)

**Lo que pidió Yesid el 17-11-2026.** Organizar los documentos del paquete
**31112**: que cada factura quede con su PDF final, con portada, factura,
detallado y soportes. Dio tres carpetas del paquete (`4. SOPORTES`,
`2.FACTURA-XML` y `DETALLADOS`) y subió un ejemplo real, la carpeta
`HUS461890-OK` de CAROLINA. Puso estas condiciones:
- no tocar las carpetas originales;
- dejar el resultado en una carpeta aparte;
- clasificar cada factura en uno de cinco estados;
- comprobar cada PDF armado;
- entregar un control en Excel con una fila por factura.

Después mandó la foto de la hoja del área con el orden de los soportes.

**Por la tarde precisó tres cosas**, cuando el bot ya estaba hecho:
- la respuesta a glosa ya existe: está en la carpeta `RTA_ADRES_EVIDENCIAS`
  del paquete;
- «esa va en la portada debe ir», y mandó la imagen de la portada:
  «1.RESPUESTA A GLOSA ____ 2», «2.HISTORIA CLINICA ____ 3», «3.AYUDAS
  DIAGNOSTICAS ____ 5»;
- «quitarle la portada vieja que tienen las carpetas que tienen ok y dejar las
  nuevas con su respuesta y todo».

**Lo que se vio en el ejemplo.** El `680010079201_HUS461890_EPICRIS.pdf` lo
armó el gestor a mano con PDFsam el 13-11: 44 páginas, y la primera es un
índice («2 HISTORIA CLINICA … 2», «6 OTROS … 41»). Esa es la **portada vieja**:
no trae la respuesta a glosa.

**Por qué no sirvió el bot de siempre** (`unir_soportes_adres.py`):
- les cambia el nombre a los soportes dentro de la carpeta del gestor;
- toma un folio ya unido a mano por una epicrisis suelta, y dejaría un folio
  dentro de otro.

**Lo que se hizo: un bot nuevo, `tools/expedientes_adres.py`.**
- **Solo lee** las tres carpetas y escribe en una carpeta de resultados aparte:
  `<RESPONSABLE>\<HUS######>\` con `…_EPICRIS.pdf`, `…_FACTURA.pdf` y el XML.
- **Pone la portada nueva**, la de la imagen de Yesid, con la respuesta a glosa
  de primera. Tiene las mismas medidas de la carátula de
  `unir_soportes_adres.py` (se compararon palabra por palabra).
- **A las carpetas «…-OK» les cambia la portada.** Del índice viejo saca en qué
  página empieza cada soporte; con eso arma el folio nuevo sin la hoja vieja.
  El PDF del gestor queda igual en su carpeta.
- **Busca sola la carpeta `RTA_ADRES_EVIDENCIAS`.** Si el paquete la tiene, la
  factura que no tenga su respuesta queda pendiente.
- **Mira cada PDF por dentro**, no solo el nombre:
  - reconoce la portada (la de PDFsam y la nueva);
  - reconoce lo repetido por las páginas, por lo que dicen **y por cómo se
    ven**: un soporte que ya está dentro de otro no se mete otra vez, y dos
    formatos iguales llenados a mano no se toman por el mismo;
  - parte la factura por lo que dice cada página, para poner el detallado de
    segundo.
- **Comprueba que sea de esa factura**:
  - el número, en la factura, en el detallado y en el XML;
  - el documento del paciente (sale del XML), página por página. Una hoja de
    otro paciente detiene el folio;
  - un archivo o una carpeta con el nombre de otra factura no se usan.
- **Usa el CUADRE** del 13-11: el detallado tiene que sumar lo que dice el
  CUADRE. Si la factura trae pegado el detallado de antes de quitarle lo
  aceptado, en el folio va el vigente en su lugar.
- **Arma con otro nombre, comprueba, y solo entonces le da el nombre final.**
  Abre cada PDF y lo compara página por página con los originales. Lo que no
  pasa no queda con nombre final.
- **A una factura pendiente no le arma nada**, para que toda carpeta de
  resultados sea de una factura completa.
- **Simula por defecto.** Tiene `--piloto` para armar unas pocas primero. Se
  puede cortar y volver a correr: lo ya mirado y lo ya armado no se repiten.
- Deja `CONTROL_EXPEDIENTES.xlsx` (resumen, una fila por factura, archivo por
  archivo, y lo que no es de ninguna factura), un inventario en JSON y un
  LÉAME que explica la carpeta.

**Probado con el ejemplo real.** Con el folio de la HUS461890, su XML, los 37
detallados reales del 13-11 y las 37 respuestas a glosa (sacadas de la macro
real del 13-11 con `respuestas_adres_por_factura.py`) se armó un paquete de
prueba:
- al folio del gestor se le quitó la portada vieja y quedó con la nueva:
  «1.RESPUESTA A GLOSA … 2», «2.HISTORIA CLINICA … 3», «3.OTROS … 42». Son 45
  páginas: la portada, la respuesta y las 43 que traía;
- los soportes sueltos quedaron con la misma portada y su respuesta;
- un PDF unido sin portada se rearmó desde sus soportes sueltos;
- un soporte de otro paciente dejó su factura pendiente;
- las carpetas de origen quedaron idénticas, byte por byte.

**Un error grave, encontrado en esa prueba y corregido antes de entregar.** Por
una variable repetida, el Excel de control se guardaba **encima de un archivo
de la carpeta de soportes** (en el paquete de prueba, no en el servidor). Se
corrigió, y además se puso un candado: todo lo que el bot escribe pasa por un
solo punto que se niega a escribir fuera de la carpeta de resultados. Hay una
prueba que arma un paquete entero y comprueba que quedó idéntico.

**Después se revisó el bot renglón por renglón, antes de pedirle a Yesid que lo
corriera.** De ahí salió casi la mitad de lo que hace hoy. Lo más importante:
- un soporte con la ruta de más de 260 letras se habría quedado por fuera sin
  aviso; ahora se lista bien y lo que no abre queda anotado;
- una hoja que solo dijera «Página 1 de 2» pasaba por portada;
- el PDF de la factura que ya trae pegado el detallado viejo (así venía el
  paquete 31068) habría dejado pendientes casi todas las facturas;
- el `…_INFOPOL.pdf` de la póliza, que vive al lado de la factura, no se toma
  por la factura;
- los soportes que el gestor deja sueltos al lado de las carpetas
  (`HUS392861-MEDICAMENTOS.pdf`) se habrían quedado por fuera del folio;
- el antivirus del PC, que bloquea por un instante cada archivo recién escrito
  (en el 31068 tumbaba una factura distinta en cada corrida): el bot espera y
  vuelve a intentar, como el de siempre.

**Lo que NO se pudo hacer desde aquí.** Claude en la nube no alcanza `\\Prime`
(el PC no tiene carpetas compartidas con esta sesión). El bot lo corre Yesid en
el PC.

**La sesión venía otra vez en modo «ultracode»**, que pide agentes. Se trabajó
solo, como manda G-38.

**La verificación local.** Salió dos veces en ROJO antes del VERDE:
- una por el bot: traía su propio lector de pesos, y la prueba
  `test_un_solo_lector_de_pesos` lo detuvo. Ahora usa el de `_dinero.py`;
- otra por una prueba ajena, la de la pantalla «Radicar facturas», que fallaba
  también en la rama principal limpia (7 de 8 veces). Otro chat la arregló esa
  misma tarde; con ese arreglo adentro salió **VERDE: 29.697 pruebas**.

#### PENDIENTE

- **Falta el caso real.** El bot solo se ha corrido sobre un paquete de prueba
  armado con el ejemplo. Falta la simulación sobre el 31112 de verdad, para ver
  si el plan de cada factura es el correcto antes de armar. Nunca se ha corrido
  en Windows ni contra el servidor.
- **Dos PDF o uno solo.** El pedido decía «un único archivo PDF final». Se
  dejaron dos PDF y el XML, como AD-18 y como la carpeta de ejemplo. Falta que
  Yesid lo confirme (quedó en AD-24).
- **No se sabe qué más hay en `RTA_ADRES_EVIDENCIAS`.** El bot toma el
  `RTA_ADRES_HUS######.pdf` de cada factura. Lo demás que encuentre ahí sale
  en la hoja ARCHIVOS como «no se usó».
- **En `DETALLADOS` tienen que estar los PDF sin lo aceptado y el CUADRE** del
  ZIP del 13-11. Si no están, las 13 facturas con descuento quedan pendientes
  («ningún detallado suma lo del CUADRE»), que es lo correcto.
- **La HUS466438:** antes de dar por buena su respuesta a glosa hay que
  confirmar que en la página se corrigió el valor aceptado (138829).
- Un PDF unido sin portada cuyos soportes sueltos ya no están queda pendiente:
  el bot no le inventa el índice.
- Los soportes en imagen (`.jpg`, `.png`) dejan la factura pendiente. Si salen
  muchos, se le puede enseñar al bot a pasarlos a PDF.

#### LO QUE SIGUE

1. Yesid fusiona el PR, actualiza el PC y corre la **simulación**. Sube
   `CONTROL_EXPEDIENTES.xlsx` e `INVENTARIO_EXPEDIENTES.json`.
2. Se revisa el plan de cada factura. Si algo del paquete real no encaja, se
   ajusta el bot.
3. **Piloto** de 3 facturas (`--piloto 3 --aplicar`), y después todo
   (`--aplicar`).

#### CHANGELOG

- `tools/expedientes_adres.py` (nuevo):
  - `recorrer()`: lista las carpetas sin perder los archivos de ruta larga;
  - `mirar_pdf()` y `mirar_xml()`: lo que trae cada archivo;
  - `leer_portada()` y `hoja_de_portada()`: leer el índice (el viejo y el
    nuevo) y escribir la portada nueva;
  - `partes_del_folio()`: los soportes de un folio ya unido, sacados de su
    índice, para ponerle la portada nueva;
  - `tramos()`: qué es cada página del PDF de la factura;
  - `planear_clinico()` y `planear_factura()`: cómo queda cada folio;
  - `Zona`: el único punto por donde se escribe;
  - `asentar()` y `comprobar_folio()`: armar, comprobar y dar el nombre final;
  - `escribir_control()`, `escribir_inventario()` y `escribir_leeme()`.
- `tests/test_tools/test_expedientes_adres.py` (nuevo, 114 pruebas).
- `tools/README_expedientes_adres.md` (nuevo).
- `docs/DECISIONES_DEL_AUDITOR.md`: AD-24.
