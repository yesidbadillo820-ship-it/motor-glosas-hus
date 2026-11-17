### ADRES 31112: cada folio por su lado, la página pieza por pieza y la limpieza de las carpetas (17-11)

**Lo que pasó el 17-11-2026 por la tarde.** Con la versión `17-11-2026-C`
Yesid corrió el paquete entero con `--aplicar --publicar`.
- **33 de las 37 facturas quedaron completas, comprobadas página por página y
  con sus finales en su carpeta de `4. SOPORTES`.** Lo que reemplazaron está en
  `4. SOPORTES - ANTERIOR 17-11-2026`.
- Quedaron 4 pendientes: HUS461890, HUS461969, HUS464163 y HUS465872.

**Lo que Yesid vio.** Abrió `HUS461890-OK` y `HUS461969-OK` y las encontró con
la portada vieja: dijo que no se había corregido nada, después de cinco horas
esperando. Eran justo dos de las cuatro pendientes. Estaban pendientes por su
folio de la factura, y por esa regla tampoco se les había armado el de los
soportes. Después, mirando dos de las que sí quedaron (HUS462319 y HUS462496),
con el folio nuevo y los soportes sueltos todavía al lado, pidió: **«cuando ya
quede todo okay dejar todo limpio y solo dejar los archivos que pedi y eliminar
el resto»**.

**Lo que se hizo** (`tools/expedientes_adres.py`, versión `17-11-2026-D`).

1. **Cada folio va por su lado.** El expediente tiene dos lados: el folio de
   los soportes y el de la factura (con su XML). Si uno tiene algo pendiente,
   el otro se arma, se comprueba y se publica igual. La factura sigue PENDIENTE
   hasta tener los dos, y el control dice cuál quedó («ARMADO SOLO LOS
   SOPORTES»). Con esto, a la HUS461890 y a la HUS464163 les queda la portada
   nueva aunque su factura siga pendiente.
2. **La página se comprueba por lo que es.** La HUS465872 no pasaba por 36
   páginas salteadas de una historia clínica de 415, y la HUS461969 por una
   hoja con un resaltado hecho a mano: la página armada «dice lo mismo, pero no
   se ve igual». Cuando el dibujo de control no sale idéntico, ahora se compara
   la página pieza por pieza: lo que dibuja, sus imágenes y letras, su tamaño,
   su grupo y sus notas. Si todo es lo del original, pasa, y queda anotado. Si
   algo cambia, no pasa, y el motivo dice qué pieza.
3. **La limpieza (`--limpiar`).** En la carpeta de cada factura COMPLETA quedan
   solo sus finales: `…_EPICRIS.pdf`, `…_FACTURA.pdf`, `…_FACTURA.xml` y, donde
   hay, el `FACOSTE`. Lo demás no se borra: pasa a `4. SOPORTES - ANTERIOR
   <fecha>`, con su misma carpeta y su mismo nombre. El control trae una hoja
   LIMPIEZA con cada archivo que salió y dónde quedó. Una factura pendiente no
   se limpia. Sirve para las 33 ya publicadas: la corrida las comprueba otra
   vez y las limpia.
4. **El LEEME y las cuentas dicen lo que se hizo en el servidor.** El LEEME
   decía «no se movió, renombró ni cambió ninguno», que con `--publicar` ya no
   era cierto. Ahora dice cuántas se publicaron, cuántas se limpiaron y dónde
   quedó lo que salió.

**Un defecto que se encontró antes de entregar.** En las pruebas de la
limpieza salió esto: publicado un folio con una página comprobada pieza por
pieza, a la corrida siguiente el soporte suelto parecía no estar adentro —por
esa sola página— y volvía a entrar. La historia clínica quedaba dos veces. Se
arregló en la causa: para saber si un soporte ya está en un folio armado por el
bot, la página que no aparece por su dibujo se busca pieza por pieza. Tiene su
prueba, y otra que comprueba que un soporte nuevo de verdad sí entra.

**Lo que NO está comprobado.**
- **Que la HUS461969 y la HUS465872 pasen con esta versión.** Sus PDF solo
  están en el servidor. En laboratorio las mismas clases de página (imágenes,
  resaltados, firmas) se copian idénticas, y no se pudo reproducir el caso. Si
  no pasan, la pantalla ya dice qué pieza cambia.
- **Por qué esas páginas no se ven igual.** No se supo. Hay dos sospechas sin
  comprobar: que el dibujo de una imagen dependa de lo que el programa dibujó
  antes, o un perfil de color del archivo original.
- La limpieza se probó con paquetes de laboratorio armados como los de verdad
  (carpeta «…-OK», folio del gestor, soportes sueltos, nota suelta). En el
  servidor todavía no ha corrido: por eso va primero con una sola factura.

Verificación completa del repositorio: se anota el resultado en el PR.

#### PENDIENTE

- **Correr la versión D en el PC**, primero con una factura y después todo.
- **HUS461890:** el PDF de `2.FACTURA-XML` trae en la página 2 la
  representación gráfica de la HUS461980. Alguien tiene que poner ahí el PDF
  correcto. Mientras tanto queda solo con el folio de los soportes.
- **HUS464163:** en su carpeta está suelta `265326.pdf`, una nota crédito que
  nombra la HUS258036, y el folio del gestor no trae nota. Falta que Yesid
  diga si es la nota de esta factura.
- **El FACOSTE:** Yesid escribió «aca coloco el facoste en el mismo de la
  factura», con la foto de un folio de la versión B. Se entendió como un
  reclamo y desde la C va en su propio archivo. Falta que diga si lo quiere
  dentro del folio.
- **Cuatro folios publicados llevan soportes de más, para mirar:** HUS467077,
  HUS468465, HUS463165 y HUS465590. Además de lo del folio del gestor entraron
  los soportes sueltos de la carpeta (`…_HC 1.pdf`, `…_DX 1.pdf`), porque sus
  páginas no estaban en ese folio. Si son copias impresas de hojas que ya
  estaban, quedaron dos veces. Sale en los avisos del control.
- **HUS468889:** `CRRPNota.pdf` es la nota de la HUS267378 y el folio del
  gestor trae la de la HUS252051. Entró la del folio.
- La HUS461861 y la HUS462372 traen la nota de la misma factura vieja
  (HUS312780).
- La HUS461922 solo está en la carpeta de facturas: no se trabajó.
- **La carpeta `4. SOPORTES - ANTERIOR 17-11-2026` la borra Yesid** cuando dé
  todo por bueno. Ahí queda también lo que no entró a ningún folio (la nota
  suelta de la HUS468889, los XML que no son de la factura).
- Si una página de la factura (no de los soportes) se comprueba pieza por
  pieza, a la corrida siguiente ese folio se arma otra vez, igual. No cambia lo
  que lleva; el «estado inicial» de esa factura sale 4. Falta enseñarle al bot
  a reconocerlo.
- **Falta un candado más contra lo repetido.** Si un soporte suelto está en
  parte dentro de un folio que armó el bot (unas páginas sí y otras no), hoy
  entra entero y queda el aviso. Debería quedar pendiente para que alguien lo
  mire. No se alcanzó a meter en esta tanda.
- El diagnóstico `diagnostico_folio.py` que se le mandó a Yesid no se corrió.
- En esta sesión salieron cuatro PR del mismo bot (#1175, #1177, #1179 y
  este). G-44 pide uno por sesión: cada uno salió porque el anterior, ya en el
  PC, mostró algo que solo se ve con los archivos de verdad.

#### LO QUE SIGUE

1. Yesid fusiona el PR y corre `autodeploy_motor_local.cmd YA`. La primera
   línea del bot debe decir `versión 17-11-2026-D`.
2. Una factura de las ya publicadas, con `--solo HUS462496 --aplicar
   --publicar --limpiar`. Debe decir «quedó limpia», y en su carpeta deben
   quedar tres archivos.
3. Todo el paquete, con `--aplicar --publicar --limpiar`.
4. Pega la pantalla: ahí se ve si pasaron la HUS461969 y la HUS465872.

#### CHANGELOG

- `tools/expedientes_adres.py` (`VERSION = "17-11-2026-D"`):
  - cada pendiente lleva su lado (`LADO_SOPORTES`, `LADO_FACTURA`,
    `LADO_TODO`); `Expediente.pendientes_de()`, `lista_de()`, `del_lado()`;
    `asentar()` arma, comprueba y deja cada lado por separado; `publicar()`
    pasa lo que haya; `_un_solo_folio()` y `_validacion()` lo dicen;
  - `partes_de_la_pagina()`, `_huella_de_objeto()`, `_con_huellas()` y
    `las_mismas_por_contenido()`: la página pieza por pieza, dentro de
    `comprobar_folio()`;
  - `_dentro_de()` con `_estan_pieza_por_pieza()`: lo mismo al decidir si un
    soporte suelto ya está en un folio que armó el bot;
  - `limpiar()` y la opción `--limpiar` (pide `--publicar`): primero decide
    todo lo que sale y después lo mueve; comprueba antes que los finales de la
    carpeta sean los comprobados;
  - el control: columna «Archivos sacados de su carpeta», hoja `LIMPIEZA` y
    dos cuentas nuevas en el resumen;
  - `_lo_hecho_en_el_servidor()`: el párrafo del LEEME.
- `tests/test_tools/test_expedientes_adres.py`: de 159 a 178 pruebas.
- `tools/README_expedientes_adres.md` y `docs/DECISIONES_DEL_AUDITOR.md`
  (AD-24: la limpieza que pidió Yesid; lo que propuso Claude; lo del FACOSTE
  sin resolver).
