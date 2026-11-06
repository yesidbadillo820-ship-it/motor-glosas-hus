### MUTUAL SER: estado de cada factura y las tres nuevas (06-11)

Yesid, 06-11-2026: «vamos con mutual que es lo que me preocupa y hoy ya me
pasaron mas HUS0000572027 HUS0000572544 HUS0000572525». Antes había pedido
resolver de raíz por qué el robot no encuentra la HUS0000554729, sin cambiar
código hasta tener la evidencia, y aclarar el estado de la 554729, la 569939 y
la 513550. El GI de MUTUAL lo dio él: GI-33-5679-2026.

**Estado de cada factura al mediodía del 06-11.** Sale de las notas del 05-11
(`…0842_mutual-ser-3-facturas…` y `…1121_mutual-ser-robot…`) y del export de
SEGUIMIENTO que Yesid pegó el 05-11. El vencimiento son 15 días hábiles desde
la fecha de la objeción, con los festivos del motor
(`app/services/festivos_colombia.py`).

| Factura | Objeción DGH | Glosa | Vence | Respuesta | Portal Zona Ser |
|---|---|---|---|---|---|
| HUS0000555612 | 196362 | 35 conceptos, $3.691.302 (TA2901, TA0201) | 05-11 | Elaborada el 05-11 | Enviada el 05-11 (foto del aviso verde) |
| HUS0000554729 | 196361 | 67 conceptos, $7.883.928 (TA2901, TA0201) | 05-11, ya vencida | Elaborada el 05-11 | **Enviada el 06-11, 11:11**, con el robot y el cierre a mano |
| HUS0000569939 | 196384 | 2 conceptos, $132.149 (TA2901, TA0201) | **06-11, hoy** | Elaborada el 05-11 | No enviada |
| HUS0000513550 | 196383 | Glosa total: 49 FA1305 «no se encuentra habilitado», $6.745.100 | **06-11, hoy** | No trabajada | — |
| HUS0000562049 | 196552 | 31 conceptos, $9.648.404 (TA0201, TA2901, FA1305) | 11-11 | No trabajada | — |
| HUS0000572027, HUS0000572544, HUS0000572525 | — | Sin datos todavía (por la tarde llegaron: ver abajo) | — | — | — |

- **La 562049** venía en el export del 05-11, pero Yesid no la ha nombrado.
- **La 513550** objeta por «no habilitado» los 49 renglones de la factura:
  internación adultos de alta complejidad, consulta de urgencias, laboratorio
  (el 902210, por ejemplo), banco de sangre y también medicamentos (omeprazol,
  hierro sacarosa). El catálogo del motor describe la FA1305 de otro modo
  (`app/services/catalogo_glosas.py:187`, cobertura diferente), así que el
  texto se arma con lo que dice la glosa de MUTUAL.
  - Defenderla pide el soporte de la habilitación en el REPS de esos
    servicios. Desde la nube no se puede comprobar si el HUS los tiene
    habilitados.
  - Si se defiende o se acepta lo decide Yesid.

**La causa del robot (HUS0000554729).** No se cambió código. Lo que muestran
las corridas #31 a #34 del 05-11:
- el robot trabaja en el Chrome que tiene el puerto 9222, y ese Chrome mostraba
  la página de error;
- en la #31, Yesid miraba otro Chrome con la factura bien abierta;
- en la #33, el Chrome nuevo no tomó el puerto, porque el viejo seguía vivo.

Lo más probable es que el robot no esté mirando la ventana que Yesid ve. Está
sin comprobar. Para comprobarlo se le dieron los pasos con el robot del #1089:
- cerrar todos los Chrome y abrir uno solo con el puerto 9222 y un perfil
  limpio en `D:\USUARIO CARTERA\Documents\ZONASER CHROME 06-11`;
- preguntarle a Windows qué proceso tiene el puerto, con qué perfil, y qué
  pestañas ve el robot;
- correr el robot con la 554729, sin ENVIAR.

**La causa, con la evidencia que ya había (06-11, mediodía).** Yesid: «lo unico
que necesito es que ese bendito bot de mutual ser empiece a funcionar … sigue el
pinche plan». No hay ningún PC enlazado a la sesión (`list_computer_folders`
vacío), así que se trabajó con lo que él subió el 05-11.
- **La página de error es el cortafuegos de MUTUAL.** En el HTML que guardó el
  robot (`HUS0000554729_error.html`, dos veces) sale «Codigo del Evento
  20000051», y en la documentación de Fortinet (FortiWeb, referencia de mensajes
  de registro 7.0.2 y 7.4.0) el 20000051 es «Known Bots Detection violation».
- **Los números lo confirman:** los «Código de error» de las corridas subían
  con cada intento (004493249913 → 004494049850 → 004494091030 → 004494106144),
  que es lo que hace el número de mensaje de un cortafuegos.
- **Lo que lo disparaba:**
  - las versiones del robot hasta el #1086 cargaban directo la dirección de la
    lista, y Yesid vio que al recargarla sale el error y que por el menú no;
  - el modo sin `--cdp` abre el Chromium oculto de Playwright, cuyo nombre lleva
    «HeadlessChrome», que el cortafuegos reconoce como robot.
- **Por qué no la encontraba:**
  - el Chrome del puerto 9222 quedó marcado y seguía mostrando el error;
  - Yesid trabajaba en otro Chrome, que estaba bien (#31 y #33).
- **Sin comprobar:** cuánto tiempo dura la marca sobre un Chrome.

**El arreglo** (mínimo, en el robot y su lanzador; el portal no se puede cambiar):
- `tools\ABRIR_CHROME_ZONASER.cmd`, de doble clic:
  - avisa y cierra todos los Chrome;
  - abre uno solo con el puerto 9222 y un perfil limpio en `D:` (G-46);
  - comprueba que el robot lo ve y dice qué hacer: entrar a mano, abrir la lista
    por el menú y no recargarla.
- **El robot no arranca sin `--cdp`:** sale con el mensaje que explica el
  bloqueo, y la casilla de la página ya viene llena con `http://127.0.0.1:9222`
  y es obligatoria.
- **Ante la página de error**, el robot dice que es el cortafuegos, que recargar
  no sirve, y que hay que abrir un Chrome limpio con el lanzador.
- Se quitaron del robot las rutas viejas de `C:\temp-notas`.
- **Pruebas:** 4 nuevas (el robot sin `--cdp`, el mensaje, el lanzador y la
  casilla de la página). Las del robot, las de la página de los bots y las de los
  `.cmd` pasan: 71.

**Fusionado y probado.** El arreglo, el tema de Navidad y el borrado de las
carpetas fueron en el PR #1090, que Yesid fusionó a las 15:55 del 06-11.
- La batería local sobre ese mismo código (`b490cb14`) salió **VERDE**: 25.212
  pruebas en 13 min 59 s.
- Los avisos rojos de GitHub en el PR no eran del código: cada trabajo terminó
  en 3 segundos, sin máquina asignada (`runner_id 0`) y sin registro. Se
  relanzaron una vez.

**HUS0000554729 ENVIADA (06-11, 11:11). El robot funcionó.**
- **Los pasos de Yesid:**
  - `autodeploy_motor_local.cmd YA`, y `Test-Path` dio `True`;
  - el Chrome limpio con `ABRIR_CHROME_ZONASER.cmd`;
  - la lista abierta por el menú;
  - el trabajo #35 desde la página, con `--solo HUS0000554729 --cdp
    http://127.0.0.1:9222`, el MASIVO del 05-11 y `--soportes D:\USUARIO
    CARTERA\Downloads`.
- **El registro del robot:**
  - «Pestañas del portal en ese Chrome: 1 (lista)»;
  - «Pantalla al empezar: lista»;
  - «Detalle de HUS554729 abierto (respuesta inicial)»;
  - 49 ítems abiertos y 49 glosas llenadas (TA0201: 23, TA2901: 26);
  - «PDF de soporte: 46 subidos y comprobados en el portal; 3 ya lo tenían»;
  - LLENADO_SIN_ENVIAR, en 7,5 minutos. Esta vez no salió la página de error.
- **El cierre lo hizo Yesid a mano, con fotos:** RE9901 SUBSANADA TOTAL, ENVIAR
  RESPUESTA DE GLOSA y Sí. Salió «Respuesta de glosa enviada a mutualser», y
  los campos quedaron apagados. Esa foto es la evidencia (G-30).
- **Lo que no cuadra, sin efecto en el valor:**
  - el portal trae 49 glosas y el export de DGH 67 renglones;
  - el total es el mismo: el portal dice «VALOR TOTAL GLOSADO $7.883.928», que
    es la suma del export;
  - DGH parte en más renglones algunos de los mismos conceptos.
- **Lo que abre «CÓDIGO RESPUESTA DE GLOSA GENERAL»** quedó visto: una lista con
  RE9602 INJUSTIFICADA y RE9901 SUBSANADA TOTAL. Ya está en CONTEXTO_MUTUAL_SER
  §6b.

**El robot cierra solo y deja la evidencia en PDF (06-11, mediodía).**
- **Lo que pidió Yesid:** «la idea es que "Lo que hizo usted" es lo que tu hagas
  completo y saques el pantallazo y luego lo conviertas en pdf».
- **Lo que ya había:** el robot sabía elegir el código y enviar
  (`finalizar_factura`, con «ENVIAR al terminar»), pero no esperaba el aviso del
  portal ni dejaba el PDF.
- **Lo que hace ahora:**
  - después del Sí, espera hasta 30 segundos el aviso «Respuesta de glosa
    enviada»;
  - con el aviso a la vista, guarda `<factura>_cierre.png` y el mismo pantallazo
    en `<factura>_cierre.pdf`. El pie del PDF dice la factura, el código y la
    hora;
  - si el aviso no sale, la factura queda en ERROR y no se da por enviada.
- **El PDF** se arma sin programas aparte: el pantallazo va como JPEG dentro del
  PDF, porque en el PC no se sabe si el Python del agente tiene reportlab o Pillow.
- **La carpeta por defecto** es `D:\USUARIO CARTERA\Documents\MUTUAL SER
  <dd-mm-aaaa>\EVIDENCIA` (G-46). Antes iba a `EVIDENCIA_MUTUALSER`, dentro de la
  carpeta del agente.
- **La copia falsa del portal en las pruebas** ya cierra como el real: pide
  confirmar con Sí o No y muestra el aviso. 3 pruebas nuevas.
- **El primer envío automático** se hace con la HUS0000569939 (2 glosas), como
  piloto.
- Batería sobre `8a38c6c4`: VERDE, 25.215 pruebas.

**HUS0000569939, corrida #36 (06-11, 11:33): llena y sin enviar.**
- **El registro:**
  - «Pantalla al empezar: lista»;
  - «Detalle de HUS569939 abierto (respuesta inicial)»;
  - 2 glosas llenadas (TA0201: 1, TA2901: 1);
  - «PDF de soporte: 2 subidos y comprobados en el portal»;
  - LLENADO_SIN_ENVIAR, en 0,2 minutos.
- **Por qué no envió:** la casilla «ENVIAR al terminar» no estaba marcada, y sin
  ella el robot solo llena. Además, en el PC estaba todavía el robot del #1090,
  sin la espera del aviso ni el PDF.
- **Yesid:** «pero no corrio todo no quizo seguir los pasos de las fotos que le
  pase».
- **Lo que se encontró al revisar el cierre contra sus fotos:**
  - en el portal, el código se escoge en dos clics: el botón «CÓDIGO RESPUESTA
    DE GLOSA GENERAL» se vuelve una lista cerrada, con el aviso «Sr. Prestador
    por favor seleccione una opción», y hay que abrirla para ver RE9602 y
    RE9901;
  - el volcado real de la HUS555612 en edición (05-11) tiene solo ese botón;
  - la copia falsa del portal en las pruebas mostraba la lista con un solo clic;
  - el robot pulsaba el botón, esperaba 4 segundos la opción y, como no salía,
    pulsaba Escape antes de abrir la lista. No se sabe qué hace el portal con
    Escape: si vuelve a dejar el botón, el robot no encuentra el código.
- **Se reprodujo:** con la copia del portal en dos clics, y con Escape que la
  vuelve botón, el robot de antes falla en 4 pruebas. Con la lista que se queda
  abierta, pasaba.
- **El arreglo:** el robot hace los mismos pasos que Yesid: botón, abrir la
  lista y la opción. Si la lista muestra otro código (RE9602), se detiene antes
  de enviar. Pasa con la lista como «button» y como «combobox», y con Escape o
  sin él.
- **La 569939 quedó llena en el portal.** Antes de correrla otra vez con
  «ENVIAR al terminar», se pulsa VOLVER para que el robot empiece desde la
  lista, como en las corridas #35 y #36. Desde la factura en edición no se ha
  probado.
- Yesid fusionó el #1091 a las 11:53. Lo fusionado es idéntico a `7339da02`, y
  la batería sobre ese commit salió VERDE, con 25.217 pruebas.

**HUS0000569939, corrida #37 (06-11, 11:55): no encontró la factura en la lista.**
- **El registro:**
  - «Pestañas del portal en ese Chrome: 1 (lista)»;
  - «Pantalla al empezar: lista»;
  - «Buscando HUS569939 en la lista…»;
  - 90 segundos después: «no encontré HUS569939 en la lista de facturas del
    portal».
- **Las fotos de Yesid:**
  - la lista estaba vacía, «0–0 de 0»;
  - él abrió el panel «Cuentas médicas glosadas», escribió HUS569939 en
    «Factura» y pulsó CONSULTAR;
  - salió la fila: «1 Total», radicada el 14/10/2026, $268.300, glosa del
    15/10/2026.
- **La causa:** al volver de la factura con VOLVER, que fue lo que se le
  indicó, Zona Ser deja la lista vacía hasta CONSULTAR. El robot solo buscaba en
  las filas que se ven y no usaba el filtro. Lo mismo le habría pasado en una
  corrida de varias facturas, desde la segunda, porque pasa de una a otra con
  VOLVER.
- **Lo inmediato:** con la lista como quedó en su foto, el robot ve la factura
  y puede seguir sin más cambios.
- **El arreglo:** si el robot no ve la factura en 5 segundos, abre el panel si
  está cerrado, la escribe en «Factura» y pulsa CONSULTAR. Si la lista ya la
  muestra, no consulta nada.
  - Con la copia de la lista vacía, el robot de antes falla 2 pruebas.
  - Con el arreglo pasan las 64 del robot y de la página.

**Las tres nuevas (06-11, por la tarde): borradores listos.**
- **De dónde salen los datos.** Yesid subió `GLOSAS_Y_DEVOLUCIONES_20_OCTUBRE.xlsx`:
  «seguimos pendientes esas y estas». Su hoja «I» es el export de SEGUIMIENTO de DGH,
  con 34 columnas, y trae los 79 conceptos de las tres.
- **Lo que trae cada una:**

  | Factura | Objeción DGH | Conceptos | Valor | Códigos | Vencía (PN-24) |
  |---|---|---:|---:|---|---|
  | HUS0000572027 | 196125 | 32 | $3.986.934 (glosa total) | AU0201 14, AU0601 10, AU0801 3, AU0701 3, AU0101 1, AU5801 1 | 03-11 |
  | HUS0000572544 | 196127 | 10 | $2.461.814, de $3.367.900 | AU0201 6, AU0101 3, TA2901 1 | 03-11 |
  | HUS0000572525 | 196252 | 37 | $2.617.850 (glosa total) | AU0201 17, AU0701 14, AU0601 5, AU0101 1 | 04-11 |

  - Los valores cuadran con el VALOR GLOSA de la hoja INICIAL.
  - Cartera las entregó el 20-10 (gestora Karen Ortiz).
- **El plazo:** están vencidas. Son 15 días hábiles desde la recepción, con los
  festivos del 12-10 y el 02-11. La hoja INICIAL de Cartera decía 29-10 y 30-10.
  Yesid: «Si se responden aunque estén vencidas. - si».
- **Lo que dice MUTUAL.** Todas son glosas de autorización:
  - en la 572027 y la 572544: «El número 863800091728 [o …743] para facturar no
    está procesado»;
  - en la 572525: «El número para facturar incluido en el RIPS no corresponde a la
    persona atendida», junto con «no se encuentra dentro del contrato número
    20352» o «la tarifa facturada no coincide»;
  - la 572544 trae además una TA2901.
  - Por los servicios, la 572027 es un parto por cesárea que entró por urgencias,
    y la 572544 parece la del recién nacido (UCI intermedio neonatal).
  - **Algunos servicios están glosados dos veces**: «también glosado como TA2901».
- **Los textos.** Van con RE9901 y valor aceptado $0, una respuesta general por
  tipo, como el 05-11:
  - **AU (MG-10):** no niegan el hecho. Señalan que la glosa no muestra la
    diferencia con lo autorizado que describe la causal, ponen la historia
    clínica a disposición y dicen que ese trámite no exime del pago.
  - **El art. 168 de la Ley 100 no se cita:** MUTUAL no nombra la urgencia (MG-05).
  - **La parte del contrato 20352 y la TA2901** son las del 05-11, con las frases
    fijas de MG-06.
  - **Si un servicio se glosó dos veces**, el texto dice que un mismo valor no
    puede descontarse dos veces.
  - **El cierre** es el de MG-07.
  - **Las causales** van con el nombre corto del catálogo del motor, porque el del
    Manual no cabe: el texto más largo da 997 caracteres de los 1.000 del portal.
  - **Cada factura y código lleva un solo texto**: son 13, como lo pide el robot.
- **Se comprobó:**
  - el MASIVO, con `tools/masivo_tramites_dgh.py` (`comprobar`), sin quejas;
  - el lector del robot (`leer_excel_respuestas` y `plan_de_respuesta`) acepta
    las tres, con un texto por código y sin motivo para dejarlas quietas.
- **Lo entregado**, en el chat y fuera del repositorio:
  - `MASIVO MUTUAL SER 06112026.xlsx`;
  - `RESPUESTAS MUTUAL SER 06112026 - PORTAL Y TEXTOS.xlsx` (LEAME y PORTAL ZONA SER);
  - el correo para el Ing. Nelson.

  El script que los arma está en el scratchpad del chat:
  `mutual_06-11/armar_respuestas_0611.py`.

**Las tres nuevas en el portal, corrida en consola (06-11, 14:04).**
- **Lo que funcionó:**
  - el filtro «Factura», en las tres;
  - la respuesta inicial abierta y todos sus ítems expandidos.
- **Lo que falló:** «Falló el llenado de la glosa 1: Locator.click: Timeout
  30000ms» en las tres. No se envió ni se guardó nada.
- **La causa, en el volcado que mandó Yesid** (las fotos y el HTML de cada error):
  - cada servicio trae en el portal la glosa AU, por su valor total, y muchos
    además una TA0201 o TA2901;
  - «VALOR GLOSA ACTUAL» da $7.455.142 sobre $3.986.934 facturados en la 572027 y
    $5.656.292 sobre $3.367.900 en la 572544;
  - las AU traen la casilla del valor apagada y «Glosa por subsanar por nota de
    ajuste»: no se contestan con texto;
  - las TA son las editables y obligatorias;
  - la primera glosa de cada factura era una AU apagada, y el robot esperó a que
    se encendiera.
- **No cuadra con DGH:** las TA del portal casi no están en DGH, porque Cartera
  registró las AU. En la 572544, DGH tiene $2.461.814 y el portal glosa los
  $3.367.900 de la factura.
- **El arreglo:**
  - el robot salta la glosa con la casilla apagada y anota el aviso del portal;
  - si no hay ninguna que se deje llenar, lo dice y no envía;
  - con el robot de antes, las 2 pruebas nuevas fallan con el mismo «Timeout»
    de la corrida; ahora pasan las 66.
- **Los textos de las TA, para el robot:** `TEXTOS ROBOT MUTUAL SER
  06112026.xlsx`, con una fila por factura y código.
  - Lleva las AU del MASIVO, por si alguna viniera abierta.
  - Lleva TA0201 y TA2901 con los textos de tarifa del 05-11 (MG-06), más «ESTOS
    SERVICIOS SE GLOSAN TAMBIÉN POR AUTORIZACIÓN (AU) POR SU VALOR TOTAL: UN MISMO
    VALOR NO PUEDE DESCONTARSE DOS VECES».
  - La TA2901 de la 572544 es la misma del MASIVO.
  - El texto más largo da 997 caracteres, y el lector del robot acepta las tres.
- **Las AU quedan para la nota de ajuste.** Eso lo hace facturación, fuera del
  robot. Quedan quietas en el portal.
- El #1093 se fusionó. Su batería, sobre `0fcea809`, salió VERDE con 25.260
  pruebas.

**Segunda corrida en consola (06-11, 14:25), con `TEXTOS ROBOT…xlsx`.**
- **En la 572027 hizo todo hasta ENVIAR:**
  - saltó las 31 AU, con «Glosa por subsanar por nota de ajuste»;
  - llenó las 27 TA y subió 27 PDF, comprobados en el portal;
  - eligió RE9901, y la lista quedó en «RE9901 SUBSANADA TOTAL».
- **No vio el aviso verde:** «no se da por enviada»; la foto quedó en
  `HUS0000572027_sin_confirmacion.png`.
- La 572525 y la 572544 salieron en ERROR con «la pestaña no está en la lista…»:
  el robot no encontró VOLVER.
- **La causa probable:** el robot buscaba la ventana «¿Está seguro…?» una sola vez,
  a 1,5 s de pulsar ENVIAR. Con 58 glosas, la ventana salió después y quedó abierta:
  nadie le dio Sí, y encima de la página tapaba el VOLVER. La foto lo dirá.
- **Reproducido:** con la ventana a 3 s en la copia del portal, el robot de antes da
  el mismo «no se da por enviada».
- **El arreglo:** el robot espera hasta 15 s la ventana y le da Sí cuando sale. Pasan
  las 67 pruebas.
- **Lo que se le pidió a Yesid:**
  - si la ventana sigue abierta, darle Sí a mano y tomar el pantallazo del aviso;
  - mandar la foto `_sin_confirmacion.png`;
  - no volver a correr la 572027 hasta saber si quedó enviada.
- **El código tardó 31 s en elegirse:** el camino del botón no lo encontró y lo
  eligió el camino de respaldo, con la lista de verdad. Funciona, solo que más
  lento.
- El #1094 se fusionó. Su batería, sobre `698ee143`, salió VERDE.

**La ventana de la nota de ajuste (06-11, 14:48; foto de Yesid).**
- **No era «¿Está seguro…?».** Con glosas AU por subsanar, el portal muestra
  «Recuerde cargar la nota de ajuste para completar el envío de respuesta a la
  EPS», con «Cargar Nota de Ajuste», «Enviar sin Nota de Ajuste» y «Cancelar».
- El robot no escogió ninguna, y está bien: es una decisión.
- La corrida de las 14:48 de la 572525 y la 572544 falló porque esa ventana
  seguía abierta sobre la 572027.
- **Yesid: «enviar sin nota de ajuste».** Se toma como su autorización para la
  572027, la 572525 y la 572544. La 572027 la cierra él a mano en esa ventana.
- **El robot ahora:**
  - con `--sin-nota-de-ajuste` (la casilla de la tarjeta) escoge «Enviar sin Nota
    de Ajuste» y lo anota;
  - sin eso, cancela la ventana, toma la foto `<factura>_pide_nota_de_ajuste.png`,
    deja la factura sin enviar y sigue con la próxima.
- **La revisión previa** (`--revisar`): lee cada glosa sin llenar ni enviar
  (tecnología, código, valor, si se puede llenar o está bloqueada y si tiene texto)
  y, con el MASIVO, compara DGH y el portal por código. Deja todo en
  `revision_mutualser.csv`.
- **Pruebas:**
  - con el robot de antes, las 3 pruebas de la nota de ajuste fallan;
  - la prueba de la revisión pasa;
  - en total pasan las 71 del robot y de la página.

#### PENDIENTE

- **De Yesid:**
  - la nota de ajuste de las AU de las tres (facturación);
  - el visto bueno a los textos de las tres nuevas;
  - si antes de enviar alguien del HUS procesa en Zona Ser los números para
    facturar 863800091728 y 863800091743, o corrige el número del RIPS de la
    572525. Con eso la glosa queda subsanada y el texto se puede ajustar para
    decirlo;
  - si va la 562049;
  - qué se hace con la 513550 (vence hoy);
  - si la 555612, enviada el 05-11, va también en el GI-33-5679-2026.
- **La 569939 vence hoy.** Está llena en el portal y falta el cierre. Al
  fusionar el PR: VOLVER en el Chrome, y otra vez el robot con «ENVIAR al
  terminar». Si el robot no llega al aviso, se cierra a mano (código, ENVIAR,
  Sí) antes de que termine el día.

#### LO QUE SIGUE

- **Las tres nuevas, con el visto bueno:**
  1. el Ing. Nelson carga el MASIVO en DGH; si lo carga otro día, se rehace con
     esa fecha;
  2. el PDF de trámite de cada factura va a `D:\USUARIO CARTERA\Downloads`;
  3. el robot, con «ENVIAR al terminar», una factura a la vez;
  4. el GI-33-5679-2026 de MUTUAL.
- Al fusionarse el PR de la sesión y llegar al PC:
  1. doble clic en `tools\ABRIR_CHROME_ZONASER.cmd`;
  2. entrar a Zona Ser y abrir la lista por el menú;
  3. el robot, con el piloto de la 554729 sin ENVIAR.

  Si aun así sale la página de error en ese Chrome limpio, queda demostrado que
  el bloqueo no depende del robot: es del cortafuegos de MUTUAL (su soporte, con
  el código de error que muestra).

#### CHANGELOG

- `tools/ABRIR_CHROME_ZONASER.cmd` (nuevo, CRLF): un solo Chrome con el puerto 9222
  y un perfil limpio en `D:\USUARIO CARTERA\Documents\ZONASER CHROME`.
- `tools/responder_glosas_mutual_ser.py`:
  - sin `--cdp` ni `--con-cabeza`, `main` sale con `_MENSAJE_SIN_CDP`;
  - `_MENSAJE_PAGINA_DE_ERROR` explica el cortafuegos;
  - el mensaje de «no pude conectarme» remite al lanzador;
  - la ayuda, sin `C:\temp-notas`.
- `app/services/bots_hus.py`: la casilla «Chrome del auditor ya abierto» es
  obligatoria y viene con `http://127.0.0.1:9222`, y el aviso de riesgo nombra el
  lanzador.
- `tests/test_tools/test_responder_glosas_mutual_ser.py`: 4 pruebas nuevas.
- `docs/CONTEXTO_MUTUAL_SER.md` §6b: el cortafuegos y el lanzador.
- 06-11, tarde, `tools/responder_glosas_mutual_ser.py`:
  - `_elegir_por_boton` abre la lista del código si la opción no sale en
    1 segundo (`_la_lista_del_codigo`, `_opcion_del_codigo`);
  - `_comprobar_el_codigo_elegido` se detiene si la lista queda en otro código.
- La copia del portal en las pruebas elige el código en dos clics, como el real,
  y Escape la vuelve botón. 2 pruebas nuevas: el código por botón y lista, y que
  con otro código no envía.
- 06-11, después de la #37, `tools/responder_glosas_mutual_ser.py`:
  - `buscar_en_la_grilla` mira la lista 5 segundos (`ESPERA_ANTES_DEL_FILTRO_S`)
    y, si no ve la factura, llama a `_consultar_por_factura` (el campo
    «Factura» y CONSULTAR);
  - el mensaje de «no encontré» dice que también se consultó con el filtro.
- Pruebas: `_LISTA_VACIA_CON_FILTRO`, como la de las fotos, y 3 pruebas nuevas.
