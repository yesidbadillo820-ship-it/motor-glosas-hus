### COOSALUD radicación de noviembre: ¿están las facturas en \\prime? (18-12)

**18-12-2026.** Yesid volvió a la radicación de facturas de COOSALUD, la de facturas y no la de
glosas (sección 2.7 de `docs/DECISIONES_DEL_AUDITOR.md`). Subió `Radicacion_coosalud_noviembre.xlsx`
y pidió: «primero necesito identificar si todas esas facturas estan en
\\prime\RADICACION_2026\11. NOVIEMBRE 2026 - SOPORTES RADICACION\COOSALUD».

- **El Excel** es la radicación de DGH:
  - 2.914 facturas distintas, sin repetidas, de la HUS571446 a la HUS586054;
  - 304 consecutivos de radicación, todos «Radicado_Entidad» a COOSALUD;
  - radicadas del 06 al 10-11-2026, por $10.279.990.220;
  - 2.902 tienen la fecha de la cuenta por cobrar en octubre de 2026 y 12 en noviembre.
- **La nube no ve `\\prime`**, así que se le dio un programa que corre en el PC:
  `cruce_prime_coosalud_noviembre.py`, versión 2026-12-18. Se le mandó por el chat, y el comando
  lo copia a la carpeta de salida antes de correrlo.
  - **Solo lee `\\prime`.** Recorre la carpeta COOSALUD de noviembre, también las rutas de más de
    260 letras, y va diciendo cuántas carpetas lleva.
  - **Lo que dice de cada factura del Excel:**
    - si tiene su carpeta HUSnnn, en qué gestora y en qué ENV;
    - si está en la carpeta ENV de su consecutivo;
    - si está en dos o más carpetas;
    - qué archivos tiene: FEV, XML, RIPS, CUV y acuse;
    - si no tiene carpeta, si por lo menos está la carpeta del ENV de su consecutivo.
  - **También saca** las carpetas de factura que no están en el Excel y los consecutivos que no
    tienen carpeta ENV.
  - **Lo que deja**, en `D:\USUARIO CARTERA\Documents\RADICACION COOSALUD NOVIEMBRE 18-12-2026`
    (G-46):
    - `FACTURAS_EN_PRIME_COOSALUD_NOVIEMBRE_<fecha>.xlsx`, con las hojas RESUMEN, TODAS,
      NO_ESTAN, EN_DOS_O_MAS y SOLO_EN_PRIME;
    - el inventario de `\\prime` en CSV;
    - `RESUMEN_PARA_EL_CHAT_PRIME_COOSALUD_<fecha>.txt`.
  - **Que el ENV sea el consecutivo de DGH es una suposición de Claude**, sin comprobar: la
    columna lo mide, y la corrida de verdad lo dirá.
- **Se probó** con el Excel de verdad y unas carpetas inventadas: con su carpeta, en dos carpetas,
  con otro ENV, con solo el acuse en DESCARGAS DE ACUSE, sin nada y una carpeta que no está en el
  Excel. Todas salieron como debían. El programa es solo ASCII y se revisó con Python 3.11.
- **Privacidad:** el Excel de Yesid y el programa quedaron en el espacio de trabajo de la sesión.
  No van al repositorio, porque trabajan con datos reales de un solo auditor (ítem 10).

**La corrida en el PC (18-12, 15:22).** Yesid la corrió y subió lo que salió.
- **No encontró el Excel.** En el PC se llama `Radicacion coosalud noviembre.xlsx`, con espacios,
  y está en la misma carpeta COOSALUD, no en Descargas. Así que sacó solo el inventario de
  `\\prime`: 3.844 carpetas, 31.028 archivos y 2.924 carpetas de factura, en 19 segundos y sin
  errores.
- **El cruce se hizo en la nube**, con ese inventario y el Excel que Yesid había subido. Se usó
  el mismo programa, con un lector del inventario. Del inventario salen 3.842 carpetas: las 2 que
  faltan están vacías. Las carpetas de factura son las mismas 2.924.
- **Resultado:**
  - **2.910 de las 2.914 tienen su carpeta**: KARIN 1.026, LILIANA 977 y SOFIA 907. Las 2.910 están
    en la carpeta ENV de su consecutivo, y los 304 consecutivos tienen su carpeta ENV. Queda
    comprobado que el número del ENV es el consecutivo de radicación de DGH.
  - **4 no tienen carpeta** ($8.848.272): HUS579214, HUS579398, HUS580286 y HUS581331, las 4 del
    consecutivo 238293. Su carpeta `SOFIA\ENV-238293-ok-c-dgh` solo trae `Thumbs.db` y
    `Vco - Cuentas Médicas.pdf`, sin IMG ni RIPS.
  - **14 están dos veces**, todas en `LILIANA\ENV-238594-OKDGH`. En `IMG\HUSnnn` solo está el XML,
    y en `Nueva carpeta\HUSnnn` están los 7 archivos. Esa carpeta del ENV trae además un
    `Acta Radicacion RAD-80_20241011_145952.pdf`, que es de 2024.
  - **3 tienen la FEV con el nombre mal escrito:**
    - `FEV _900006037_HUS573434.pdf`;
    - `FEV900006037_HUS577751.pdf`;
    - `FEV-900006037_HUS579475.pdf`.

    El robot lo corrige (CO-38).
  - **A la HUS581247 le falta el XML, y a la HUS581442 el CUV.**
  - Ninguna tiene acuse en `\\prime`, y no hay carpetas de factura que no estén en el Excel.
- **Lo que se entregó:** `FACTURAS_EN_PRIME_COOSALUD_NOVIEMBRE_20261218_152638.xlsx`, con la hoja
  ARREGLAR al principio (las 23, con qué pasa y qué hacer). Las demás hojas son RESUMEN, TODAS,
  NO_ESTAN, EN_DOS_O_MAS y SOLO_EN_PRIME.

**El Excel sencillo (18-12).** Yesid pidió «un resumen de las que si estan y de la que no estan y
de lo que se evidencio pero de forma mas sencilla». Se entregó
`RESUMEN_FACTURAS_PRIME_COOSALUD_NOVIEMBRE_18122026.xlsx`, armado con el mismo cruce y sin volver a
leer `\\prime`. Trae cuatro hojas:
- **RESUMEN:**
  - tres cifras grandes: el total, 2.914 por $10.279.990.220; las que sí están, 2.910 por
    $10.271.141.948; y las que no están, 4 por $8.848.272;
  - lo que se evidenció: 2.891 completas, 19 por arreglar y 4 que no están;
  - una tabla por gestora: KARIN 1.026, LILIANA 977 y SOFIA 911, con sus 4 que no están;
  - cómo se revisó.
- **NO_ESTAN**, **POR_ARREGLAR** y **SI_ESTAN**, con pocas columnas: factura, consecutivo (ENV),
  valor, gestora, lo que se evidenció y qué hacer.
- «Completa» quiere decir una sola carpeta, en su ENV, con FEV, XML, RIPS y CUV. Esa regla la
  propuso Claude, y no mira los archivos por dentro.

**El robot, listo para noviembre (18-12).** Yesid pidió «preparar el bot para que radique todas
estas las que estan okay». No hizo falta cambiar el código. El robot de COOSALUD (v9) recibe la
carpeta con `--carpeta` y la salida con `--salida`, y el modo TODO se las pasa a sus otras
ventanas. Se le dio el comando, con la carpeta de noviembre y la salida
`D:\USUARIO CARTERA\Documents\RADICACION COOSALUD NOVIEMBRE 18-12-2026`, para no mezclar el
registro con el de diciembre. Con las funciones del robot se comprobó cómo lee noviembre:
- **Las notas de las carpetas ENV.** Todas tienen nota:
  - `OK-C-DGH`: KARIN y SOFIA, 1.933 carpetas;
  - `OKDGH`: LILIANA, 977;
  - `OKDGH / Nueva carpeta`: las 14 repetidas.

  Ninguna dice que no va, así que el robot pregunta una vez al arrancar cuáles van (CO-37). Se le
  dijo a Yesid que marque las dos primeras y no la de «Nueva carpeta». Qué quiere decir «OK-C»
  sigue sin contestar (P-318).
- **Las 3 FEV con el nombre mal escrito:** `corregir_nombre` las deja en
  `FEV_900006037_HUSnnn.pdf` (CO-38), y quedan en `CORRECCIONES_EN_PRIME*.csv` (opción 8 para
  deshacer).
- **Lo demás queda en REVISAR, sin enviarse:**
  - la copia de IMG de las 14 repetidas: «no tiene ningún PDF de soporte tipificado»;
  - la HUS581247: «falta el XML»;
  - la HUS581442: «falta el CUV».

  Las 4 sin carpeta el robot no las ve.
- **Los acuses** se bajan a `...\11. NOVIEMBRE 2026 - SOPORTES RADICACION\COOSALUD\DESCARGAS DE
  ACUSE` y pasan a la carpeta de cada ENV (CO-43).
- **El tiempo:** al ritmo de diciembre, unas 400 por hora con 4 ventanas, las cerca de 2.894
  tardan unas 7 a 8 horas.

**Las tres rechazadas de diciembre (18-12).** Yesid pegó tres páginas del portal y pidió «sumarle
estas tres que estan rechazadas y verificar como corregirlas y sibirlas». Ninguna está en
noviembre. Lo que dicen las páginas:
- **HUS589650 ya está radicada**: intento 53591, RAD-53591_20261210_145122 (10-12, 14:51),
  pendiente de auditoría. El rechazo, el intento 53629, un minuto después, fue el paquete de la
  **HUS589652**, con sus archivos HUS589652.xml, HUS589652.json, CUV y PDF. El portal leyó en el XML
  la HUS589650 y en el RIPS la HUS589652. Lo que hay que corregir es el XML de la HUS589652.
- **HUS605003 no está radicada**: intento 431914 (14-12, 19:50). Se cargó con
  `Rips_HUS605002.json`, que es el RIPS de la HUS605002. Hay que cargarla con su propio RIPS.
  Claude supone que se cargó a mano: el robot busca el RIPS por el número del nombre o de adentro,
  y no tomaría ese. No está comprobado.
- **HUS606832, nada que corregir:** el intento 541425 (16-12) quiso responder la devolución
  DEV-81983 de la HUS585908 con el paquete de la HUS606832. El portal pide la misma factura, o
  refacturar. La HUS606832 ya está radicada: el 202175, del 11-12, y el 540332, del 16-12, están
  pendientes de auditoría. El 540331, también del 16-12, fue devuelto, y su devolución se respondió
  el 17-12. La devolución de la HUS585908 se respondió el 17-12 (747557, pendiente de auditoría).
  Ojo: la HUS606832 tiene tres radicaciones.
- **El robot hoy no vuelve a mandar lo que el portal rechazó.** `solo_acuse` da RECHAZADA y no
  sigue, aunque se use `--reintentar-rechazadas`: esa opción solo cambia la lista local.
- Se le dio `revisar_rechazadas.py`, que solo lee. Usa `buscar_facturas`, `armar_factura` y
  `que_es_por_dentro` del robot, y dice de qué factura es por dentro cada XML, RIPS y CUV de esas
  carpetas. También muestra los archivos que por dentro son de esas facturas y están en otra
  carpeta. Se probó con carpetas inventadas: encontró el XML cambiado y el RIPS sin número en el
  nombre.

**El portal cambió y el robot pasó a la versión 10 (18-12, de 16:49 a 17:21).** El primer piloto
se quedó quieto: dejó la HUS572179 en REVISAR («el boton Enviar paquete no se habilito») y la
HUS572539 en ERROR («no veo la sede»), y no se envió nada. En esa corrida quedaron 64 en REVISAR y
1 en ERROR. El diagnóstico (`diagnostico_cargar_paquete.py`, que no radica nada; Yesid subió
`DIAGNOSTICO_PORTAL_20261218_170141`) mostró dos cambios:
- el botón «Enviar paquete» ahora se llama **«Radicar facturas»**, y manda aunque haya avisos de
  soportes («los avisos de soportes no lo detienen»);
- en cada página sale la ventana **«Recibe los avisos por mensaje de texto»**, con el celular y una
  casilla para autorizar. Tapa la página, y con ella el robot no veía la sede. Yesid: «ahora al
  inicio me sale algo asi para que tambien adates el bot para que lo quite», y luego «cada vez que
  sale o entra sale ese boton».

Lo que hace la versión 10 (commits 882683f1 y 155e4e81, en la rama, sin PR):
- oprime «Radicar facturas» (o «Enviar paquete», si el portal vuelve atrás);
- le da «Más tarde» a la ventana del celular cada vez que sale. Un guion dentro del navegador del
  robot la quita apenas aparece, en cualquier página. Nunca oprime «Guardar» ni marca la casilla;
- si «Revisa las facturas» muestra avisos de soportes, no oprime «Radicar facturas»: la factura
  queda en REVISAR (CO-38);
- lee el RIPS también en `RIPS\RIPS` (las 14 del LILIANA\ENV-237345);
- con `--reintentar-rechazadas`, vuelve a mandar una rechazada solo si su carpeta cambió desde el
  rechazo (Yesid: «Adaptar el robot»).

Se probó contra la página real del diagnóstico: lee 1 factura para enviar, 0 pendientes y ningún
aviso. También con una copia de la ventana del celular: la quita al abrir la página, a los
3 segundos y al cambiar de pantalla, y nunca oprime «Guardar». Pasaron las 197 pruebas del robot.
**Falta la batería completa.**

A Yesid se le mandaron `radicar_coosalud_portal.py` y `lista_revisar_coosalud.py`, para correrlos
desde `D:\USUARIO CARTERA\Documents\RADICACION COOSALUD NOVIEMBRE 18-12-2026\ROBOT_V10`, fuera del
repositorio, con `--modo todo --reintentar-revisar`. La opción `--reintentar-revisar` hace falta
porque las 64 de REVISAR de la primera corrida se frenaron por el cambio del portal, no por sus
carpetas.

**Los errores de la primera corrida (ERRORES.csv, 63 renglones).** Yesid: «CORRIGE LOS QUE SE
PUEDEN TIPIFICAR Y LOS QUE SEAN POR AUSENCIA DE SOPORTES O MAL ESTRUTURADOS DENTRO DE LOS MISMO
DEJARLOS PARA QUE LOS GESTORES LO CORRIJAN», y luego «lo tipificado que lo arregle el bot». Se
entregó `PARA_LAS_GESTORAS_COOSALUD_NOVIEMBRE_18122026.xlsx`:
- **34 facturas para las gestoras**, por $ 291.697.888 (KARIN 3, LILIANA 21 y SOFIA 10). Son los
  63 renglones más las 4 sin carpeta, que el robot no ve;
- **33 sin ellas:** 14 con el RIPS en `RIPS\RIPS`, que la versión 10 ya lee, y 19 con el nombre de
  un PDF mal escrito: 15 con el número de la factura mal escrito y 4 con el prefijo dañado. Esas
  19 las corrige la próxima versión del robot.

**El informe de la tarde.** Yesid pidió un informe con la hora y el trabajo de la tarde. Se le
entregó `INFORME_ACTIVIDADES_TARDE_18122026.docx`, con el membrete de SINAC: de 15:12 a 17:21.
Las horas salen del registro del chat y de los commits.

#### PENDIENTE

- **Yesid:** correr el robot versión 10 sobre noviembre con el comando del chat (PowerShell,
  sesión normal, sin administrador):
  - en la pregunta de las notas, marcar OK-C-DGH y OKDGH, no la de «Nueva carpeta»;
  - decir S después del piloto solo si esa factura quedó radicada;
  - entrar al portal en cada ventana;
  - mandar la foto de lo que sale después de oprimir «Radicar facturas», que todavía no se ha
    visto (el paso 3, «Envía y valida»);
  - al final, subir `CORRIDA_COOSALUD.zip` de la salida de noviembre.
- **Yesid:** correr `revisar_rechazadas.py` (comando del chat) y pegar lo que sale. Con eso se
  corrige el XML de la HUS589652 y el RIPS de la HUS605003, y el robot las vuelve a mandar con
  `--reintentar-rechazadas`.
- **Las gestoras:** arreglar sus 34 facturas, con el Excel `PARA_LAS_GESTORAS_…`. Ahí están:
  - las 4 del ENV-238293, que no tienen carpeta;
  - las 14 del ENV-238594, que deben quedar con una sola carpeta;
  - el XML de la HUS581247 y el CUV de la HUS581442.
- **Yesid:** llenar el nombre y el cargo de quien firma en el informe de la tarde.

#### LO QUE SIGUE

- **El PR de la versión 10 (G-77):**
  - que el robot corrija los nombres de PDF mal escritos (las 19);
  - la réplica del portal con la ventana del celular y el botón «Radicar facturas», y sus pruebas;
  - la batería completa en VERDE.

  Regla para el número mal escrito (*lo propuso Claude, sin confirmar*): se renombra solo si por
  dentro se confirma que es de esa factura, o si el número no puede ser real (otra cantidad de
  dígitos). Si no se confirma, sigue en REVISAR.
- Si Yesid lo pide, buscar las 4 en las demás carpetas de `\\prime\RADICACION_2026`, por si
  quedaron en otro mes.
- Si el programa del cruce se vuelve a correr, el Excel se le pasa desde la carpeta COOSALUD:
  `Radicacion coosalud noviembre.xlsx`.

#### CHANGELOG

- `tools/radicar_coosalud_portal.py`, versión 10 (882683f1 y 155e4e81):
  - `RE_BOTON_ENVIAR` («Enviar paquete» o «Radicar facturas»), `_boton_nuevo` y la revisión de
    avisos antes de oprimirlo (CO-38);
  - `RE_AVISO_CELULAR`, `RE_MAS_TARDE`, `cerrar_aviso_celular`, y `JS_QUITAR_CELULAR` con
    `quitar_aviso_celular_siempre` (`add_init_script` en `abrir_navegador`);
  - `RE_AYUDA_FIJA` sin los renglones de la ventana del celular;
  - `captura` guarda también el `.html`;
  - `RIPS\RIPS` en `buscar_rips` y `buscar_rips_por_dentro`;
  - `rechazada_sin_cambios` y `--reintentar-rechazadas`.

  Las pruebas nuevas van con el PR.
- `docs/DECISIONES_DEL_AUDITOR.md`: CO-46.
