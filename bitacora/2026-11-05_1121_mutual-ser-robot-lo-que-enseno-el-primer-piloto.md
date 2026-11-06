### MUTUAL SER: lo que enseñó el primer piloto del robot de Zona Ser (05-11)

Después de fusionar el #1081, Yesid corrió el robot desde la pantalla de Bots
del motor (agente PCSINAC07), con su Chrome abierto en el puerto 9222.

**Lo que pasó, corrida por corrida (la tarjeta «Responder glosas MUTUAL SER»):**

| Hora | Qué salió | Por qué | ¿Tocó el portal? |
|---|---|---|---|
| 10:55 | Usó la ficha «Radicar respuestas en Mutual Ser (autónomo)», que es otro robot. Se detuvo por su regla del piloto de 1 | Esa ficha cierra respuestas ya cargadas desde la bandeja del motor; no era esta | No |
| 11:03 | «el Excel no tiene columnas factura y detalle» | Puso el libro «PORTAL Y TEXTOS», que es para leer, y no el MASIVO | No |
| 11:08 | «Permission denied: D:\…\Documents\MUTUAL» | Puso una carpeta donde va el archivo | No |
| 11:12 | «No such file: D:\…\MUTUAL\MASIVO…» | La ruta era la del ejemplo; el archivo estaba en Descargas | No |
| 11:16 | «ni SUBSANAR GLOSA ni RESPONDER GLOSA están habilitados» | **Error del robot:** revisaba el botón apenas aparecía, y el portal lo pinta apagado mientras carga la factura | Abrió la factura, no escribió nada |

**Lo que se arregló:**
- **El botón.** El robot espera hasta 20 segundos a que «RESPONDER GLOSA» o
  «SUBSANAR GLOSA» se habilite. Si no se habilita, dice cómo estaba cada uno:
  apagado o no está.
- **La tarjeta.** El registro termina con el motivo de cada factura en error. La
  tarjeta muestra solo la última línea, y «ERROR: 1» no decía nada.
- **«Excel de respuestas».** Si es una carpeta, si no existe el archivo o si es
  el libro «PORTAL Y TEXTOS», el robot lo dice con palabras claras.
- **«Dónde guardar el reporte».** Si es una carpeta, el CSV se guarda adentro.

**Lo que confirmó el volcado de «explorar» del portal de verdad** (HUS554729,
antes de RESPONDER GLOSA):
- las 16 columnas tienen los nombres que busca el robot, más una 17.ª vacía;
- la sub-fila de la glosa tiene 17 celdas y no viene corrida;
- el código (TA2901) está en la celda 10;
- el campo del valor está en la 12 y es el primero de la fila;
- el de la observación está en la 14: es de solo lectura y tiene su botón;
- el soporte tiene 3 botones en la 15;
- «CÓDIGO RESPUESTA DE GLOSA GENERAL» es un botón (en la pantalla no hay ninguna
  lista desplegable).

Falta ver qué abre ese botón: el volcado se tomó antes.

**El segundo piloto, ya con el #1083 (11:54, corrida #14 en la tarjeta).** Se
corrió con la HUS554729, «máximo de ítems» 1, sin «ENVIAR» y con los PDF de
Descargas. **Salió bien:**
- abrió la factura en la respuesta inicial;
- encontró 49 ítems y 49 glosas, todos en una sola página;
- llenó la glosa 1 (TA2901) con su texto, valor 0 y el PDF, en 20 segundos;
- terminó en LLENADO_SIN_ENVIAR.

En total fueron 4,2 minutos, de los cuales 3 minutos y medio se fueron en abrir
los 49 ítems (unos 4 segundos cada uno). En ese rato la tarjeta no dice nada
(mandamiento 6).
- En el piloto los abre todos aunque llene uno solo.
- Para la factura entera se calculan unos 20 minutos: 3½ de abrir y unos 20
  segundos por glosa.

Antes se le dijo a Yesid que la factura tenía 8 ítems, por un error al leer el
volcado: eran 8 avisos «Tecnología hijas incompletas». Ya se le corrigió.

**Lo que reclamó Yesid (05-11, después del piloto):** «no quiero aplicar 750 PR
solo para poder corregir algo y si eso es así con una sola entidad que serán las
100 que faltan y después otra vez para radicar a las entidades».
- **Los números de la ficha de entidades** (`tools/suite_cartera_hus/config/entidades.json`,
  sacada de RADICAR_FACTURAS_ENTIDADES.xlsx, campo `glosas.medio`), sobre 146
  entidades:
  - 34 responden glosas por PLATAFORMA, 10 por CORREO y 1 por correo y en
    físico; a 101 la ficha no les dice el medio;
  - las 34 de plataforma usan 32 sitios distintos, y solo activa-it.net se
    repite;
  - MUTUAL SER sale sin medio y con un enlace de SharePoint, no con Zona Ser.
- **Lo que le propuso Claude** (falta que Yesid diga que sí; no es decisión
  suya todavía):
  1. un PR por entidad cuando el robot quede probado con el portal de verdad,
     y no uno por cada falla;
  2. calibrar los robots con la sesión local del PC, que sí ve el portal, en
     lugar de que él tome fotos para la sesión de la nube;
  3. robot solo para las entidades de mucho volumen; para las demás, la hoja
     «PORTAL Y TEXTOS» del motor y el cargue a mano. Igual para radicar.

**La factura entera (foto de las 13:07).** El robot llenó valor 0 y la
observación de cada glosa, pero **no subió los PDF**.
- La glosa 1 tiene los tres íconos del soporte en azul: tiene PDF, que es el que
  subió Yesid a mano antes del piloto.
- Las demás tienen el ojo y la X en gris y la nube en rojo: falta el soporte. La
  fila padre sale con X roja.
- Al principio se le dijo a Yesid que lo más probable era que la corrida
  hubiera salido sin la carpeta de soportes. **Era falso.** El registro de la
  corrida #15 (13:03 a 13:17) dice «Glosas a responder: 49 — a llenar: 49 (con
  soporte PDF)» y pone ✓ en las 49 glosas, pero en el portal los PDF no quedaron
  (foto de las 13:19).
- Entonces **el robot intenta subir el PDF, la subida falla y él no se da
  cuenta.** `_subir_soporte` ataja con `contextlib.suppress` el GUARDAR, el
  aviso «exitosa» y el cierre de la ventana, y nunca mira si el soporte quedó.
- Las glosas salen cada 14,5 segundos, muy parejo. Eso cuadra con: clic en
  GUARDAR, 12 segundos esperando el aviso «exitosa» sin que llegue, y seguir.
  Es una deducción por los tiempos, no algo comprobado.
- Para no adivinar, se le pidió a Yesid correr tres veces «explorar» en la
  glosa 2, mientras sube los PDF a mano: con la ventana del soporte abierta, con
  el PDF elegido antes de GUARDAR, y después de GUARDAR.
- Las dos facturas que vencen hoy se terminan así: los PDF a mano, y el robot
  sin carpeta de soportes, solo para el valor y el texto.
- En la corrida #15, abrir los 49 ítems tardó 66 segundos; en el piloto habían
  sido 3½ minutos.
- El «1–98 de 98» del portal son las 49 glosas más sus 49 sub-filas abiertas.
- El piloto **no demostró** la subida del soporte: el PDF de la glosa 1 ya
  estaba.

**El arreglo de los PDF (13:40).** La copia de la pantalla de las pruebas ahora
hace lo mismo que el portal según los volcados de las 13:23 y 13:26: «ver» y
«limpiar» apagados mientras no hay PDF, la ventana del soporte que aparece al
pulsar la nube, EXAMINAR que pasa a GUARDAR, y un archivo que tarda en leerse.
- Con esa copia, **el robot de antes repitió la falla de las 13:05**: ✓ en las 3
  glosas y 0 PDF guardados.
- El nuevo:
  - espera 1,5 segundos antes de GUARDAR;
  - comprueba que «ver» se encienda;
  - si no se enciende, lo intenta otra vez, y si tampoco, se detiene con el
    aviso del portal;
  - no vuelve a subir el PDF a una glosa que ya lo tiene;
  - en la primera subida de cada factura deja foto y HTML de cada paso.
- **Lo que no está probado (mandamiento 12):** que la causa en el portal sea la
  prisa. Si es otra, el robot se detiene en la primera glosa con las fotos y el
  aviso del portal, y no deja 48 glosas con un ✓ falso.

**La HUS555612 (corrida #16, 13:48).** Después de fusionar el #1084, el piloto de
la 555612 no encontró la factura: «waiting for get_by_text("HUS555612")», 90
segundos, y se cayó sin tocar nada.
- **La causa:** el robot buscaba la factura solo en la primera página de la lista
  del portal.
- **El arreglo:**
  - si la pestaña ya muestra «Factura HUS555612», sigue desde ahí;
  - si no, busca página por página con «Ir a la página siguiente»;
  - si no aparece en ninguna, pide abrirla a mano y volver a correr el robot.
- **Ojo:** el robot usa la pestaña del auditor. Si Yesid estaba subiendo a mano los
  PDF de la 554729, el robot lo sacó a la lista. Lo que ya decía «Carga de archivo
  exitosa» queda guardado, pero falta confirmar que el valor y el texto sigan.
- **La batería del #1084** (sobre `9f68b6f0`) se lanzó antes de que Yesid lo
  fusionara a las 13:42, antes de que dijera VERDE.

**El arreglo de los PDF, probado en el portal de verdad (corrida #18, 14:21,
HUS555612; mandamiento 12).** Con el #1084 y el #1085 fusionados, la factura se
escribió con sus ceros (`HUS0000555612`) y se corrió con «máximo de ítems» 1, sin
ENVIAR y con la carpeta de Descargas.
- **Salió bien.** El robot:
  - abrió 1 de los 23 ítems;
  - llenó la glosa 1 (TA2901) y subió el PDF al primer intento;
  - la tarjeta dijo «PDF de soporte: 1 subidos y comprobados en el portal».

  En la foto de Yesid, la glosa 1 queda con los tres íconos en azul y la fila con
  el chulo verde. En total fueron 12 segundos; el piloto de la mañana había
  tardado 4,2 minutos.
- **Lo que esto dice de la causa:** con la pausa de 1,5 segundos antes de GUARDAR,
  el PDF quedó al primer intento. La deducción de la prisa queda respaldada por
  un caso real.
- **Lo que no quedó claro:** el registro dice «Buscando HUS555612 en la grilla…»,
  no «ya está abierta». O Yesid no la tenía abierta, o `ya_esta_abierta` no
  reconoce el encabezado del portal. Se revisa con `dbg_soporte_1_abierta.html`,
  que trae la pantalla completa y queda en `EVIDENCIA_MUTUALSER`.

**HUS555612 ENVIADA (05-11, tarde).** En la foto de Yesid sale el aviso verde
«Respuesta de glosa enviada a mutualser», y la tabla muestra «1–46 de 46»: 23
glosas con sus 23 sub-filas.
- Todas las glosas quedaron con $0, el texto y el PDF (el ojo en azul).
- El cierre lo hizo Yesid a mano: CÓDIGO RESPUESTA DE GLOSA GENERAL y ENVIAR. No
  mandó foto de lo que abre el botón del código.
- **Después de enviar, el portal apaga** RESPONDER GLOSA, ENVIAR y ACEPTAR GLOSA
  TOTAL. También apaga la nube y «limpiar»; el ojo sigue en azul. Si el robot
  vuelve a esa factura, la da por contestada y no la toca.
- **Falta confirmar con Yesid:** que la HUS554729, que vencía hoy, también quedó
  enviada.

**HUS554729: SIN ENVIAR, y perdió lo que no tenía PDF (fotos de la tarde).**
La tabla muestra «1–52 de 52», es decir 49 ítems y 3 sub-filas abiertas.
RESPONDER GLOSA está encendido y ENVIAR apagado.
- **Lo que quedó:** las glosas 1, 2 y 3, las que tienen PDF (subidos a mano), con
  $0, texto y PDF en azul.
- **Lo que se perdió:** de la 4 en adelante, las glosas están vacías: valor con X
  roja, observación en rojo y soporte apagado. El valor y el texto que puso la
  corrida #15 (13:05 a 13:17) ya no están.
- **Lo que se ve:** a las 13:48 el robot se llevó la pestaña a la lista para
  buscar la 555612. Al parecer, el portal guarda cada fila solo cuando se sube su
  PDF; el valor y el texto sin PDF se pierden al salir de la factura sin enviar.
  Es una deducción por lo que se ve en las fotos, no algo comprobado.
- **Regla de trabajo, propuesta de Claude:** no se corre el robot en otra factura
  mientras haya una a medio llenar sin enviar.
- **La salida:** correr el robot nuevo en la 554729, entera y sin ENVIAR. Llena
  las glosas vacías con su PDF y no le vuelve a subir el PDF a las que ya lo
  tienen. Después, Yesid la cierra a mano.

**Corrida #21 (14:50): no encontró la HUS554729 en la lista, y ahí estaba.** El
robot esperó 30 segundos y pidió abrirla a mano. En la foto de Yesid, la lista
(«14 Total», 40 filas por página) muestra la HUS554729 en la fila 6.
- **Dos causas posibles, sin comprobar:**
  - `.first` cae en una copia escondida del número que deja el portal;
  - la lista tardó más de los 30 segundos que dejó el #1085 (antes eran 90).
- **El arreglo cubre las dos:**
  - se toma el primer elemento **visible**, en la lista y en `ya_esta_abierta`;
  - la primera página vuelve a esperar 90 segundos;
  - si falla, además de la foto queda la página (`<factura>_error.html`), para
    ver la causa.
- **Viaja en el mismo PR** lo de la corrida #17: la factura se acepta con o sin
  los ceros, y si no hay ninguna, se dice cuáles trae el Excel.

**Las baterías de la tarde.** Yesid fusionó el #1084 y el #1086 antes de que
terminara la batería. En los dos casos la batería probó exactamente el código
que se fusionó, y salió VERDE:
- #1084, sobre `9f68b6f0`: 25.205 pruebas, 13 min;
- #1085, sobre `2a50fa5d`: 25.208, 12 min 50 s, y se fusionó después del VERDE;
- #1086, sobre `108472cb`: 25.211, 13 min 10 s.
- #1087, sobre `b3937ba0`: 25.215, 13 min 11 s. También se fusionó antes del
  VERDE.
- #1088, sobre `0781512a`: 25.216, 13 min 27 s. También se fusionó antes del
  VERDE (16:34).

**La causa de verdad de «no encontré HUS554729» (corridas #22 y #23, 15:07 y
15:20).** Yesid subió la foto y la página que guarda ahora el robot cuando falla
(`HUS0000554729_error.png` y `.html`).
- **El robot no estaba en la lista:** estaba en la **página de error del portal
  de Mutual Ser**, «Se ha presentado un problema, Intente nuevamente en un
  momento», con «Codigo del Evento: 20000051» y la dirección de la lista. Los
  códigos de error fueron 004492930312 y 004493249913.
- **Por qué:** sale cuando el robot recarga a la fuerza la dirección de la lista
  (`page.goto(PORTAL_MODULO)`). Esa recarga funcionó a las 11:54, a las 13:03 y a
  las 14:21, esta última recién abierto Chrome. Falló a las 13:48, 14:50, 15:07 y
  15:20. Entrando por el menú, a mano, la lista carga bien.
- **Las dos ideas anteriores eran falsas:** ni la copia escondida ni la pestaña
  equivocada. El #1085 y el #1086 no le hacen daño a nada, pero no eran la causa
  de esta falla. La de la corrida #16, a las 13:48, seguramente fue la misma.
- **Lo que sí sirve, comprobado en el volcado `dbg_soporte_3_guardado.html` de la
  HUS555612:** el portal pone el encabezado como `<p class="_subtitle_…">Factura
  HUS555612</p>`, así que `ya_esta_abierta` la reconoce. Si Yesid abre la factura
  a mano, el robot sigue desde ahí y no recarga nada.
- **La lista tiene un filtro** («Cuentas médicas glosadas» → Factura, Número de
  recibo, Contrato, estados… y CONSULTAR). Sirve para buscar una factura sin
  pasar páginas.

**Corrida #24 (15:30) y la lista de pestañas.** Otra vez «Buscando HUS554729 en
la grilla…» y la página de error. Yesid pegó lo que muestra
`http://127.0.0.1:9222/json`: **una sola pestaña del portal** («Zonaserv»); las
otras dos son partes del propio Chrome.
- **La idea de «otra pestaña» era falsa.** El robot sí trabaja en la pestaña de
  Yesid.
- **Lo más probable:** al arrancar la corrida, la pestaña estaba en la lista y no
  en el detalle, y el robot recargó.
- **El arreglo de fondo (15:40), en un solo PR:**
  - el robot no recarga la lista: si está en la lista busca ahí mismo, y si está en
    otra factura usa VOLVER;
  - con la página de error se detiene y lo dice con esas palabras;
  - al empezar dice qué pantalla encontró;
  - `ya_esta_abierta` mira además el texto de la pantalla.

**Corridas #25 y #26 (15:43 y 15:52): otra vez «no encontré HUS554729».**
- **#25** corrió con el robot de antes: el autodespliegue todavía no había
  llegado.
- **#26** ya con el #1087, dijo «Pantalla al empezar: otra», y no era otra: era
  la página de error que dejó la #25.
- **Por qué no la reconoció:** la frase «Se ha presentado un problema» va
  **dentro de la imagen de fondo**. Con «otra», el #1087 todavía cargaba la
  dirección de la lista, y volvió a caer en el error.
- **El arreglo (15:58), para el próximo PR de Mutual Ser:**
  - la página de error se reconoce por el texto que sí trae («Codigo del Evento»,
    «comuniquese con el area de soporte»);
  - el robot **nunca** carga la dirección de la lista: en una pantalla que no sea
    la lista ni una factura, se detiene y pide entrar por el menú;
  - al empezar espera hasta 10 segundos a que la pantalla se reconozca.
- **Lo que se le dijo a Yesid:** dejar la lista a la vista (él la tenía filtrada
  con la HUS554729) y correr.
- **La batería** sobre `e7fd9243` salió VERDE: 25.216 pruebas, 13 min 13 s. El
  cambio queda en la rama, sin PR, para ir junto con el cierre por el código.

**Corrida #27 (16:27): otra vez «Pantalla al empezar: otra».** Seguía instalado
el #1087.
- **Lo más probable:** la pestaña estaba en la página de error, que el #1087 no
  reconoce, o se había vencido la sesión del portal. El robot recargó y cayó en
  el error.
- **Lo que se agregó (16:35):** cuando la pantalla es «otra» o «error», el
  registro dice la dirección y las primeras 160 letras de lo que se ve, para no
  tener que pedirle fotos a Yesid.

**Corrida #31 (17:05), ya con el #1088: dos Chrome.** La línea nueva del registro
contestó lo que faltaba saber.
- **Lo que vio el robot:** «Pantalla al empezar: error», con lo que se veía: «Si el
  problema persiste, comuniquese con el area de soporte… Codigo de error:
  004494049850», en la dirección de la lista. Se detuvo sin recargar, en 0,0
  minutos.
- **Lo que veía Yesid en el mismo minuto** (foto de las 17:06): la HUS554729 bien
  abierta, en **otra ventana de Chrome**. En la barra de tareas hay dos íconos de
  Chrome.
- **Lo que pasa:** el robot trabaja en el Chrome del puerto 9222 y Yesid miraba
  otro. Lo más probable es que el portal haya bloqueado la sesión del Chrome del
  robot por las recargas de la tarde, mientras la del otro Chrome sigue bien. Es
  una deducción, sin comprobar.
- **La salida que se le dio:**
  - cerrar el Chrome del robot y abrirlo con una carpeta nueva
    (`zonaser-chrome2`), para empezar con la sesión limpia;
  - entrar por el menú y abrir la factura en esa ventana;
  - usar solo ese Chrome para Zona Ser.

**Corrida #33 (17:17): el Chrome nuevo no tomó el puerto 9222.** Yesid abrió el
Chrome con la carpeta nueva (`zonaser-chrome2`; la foto muestra el aviso «Continúa
por donde lo dejaste» de un perfil nuevo), entró y abrió la HUS554729. El robot
siguió viendo la página de error, ahora con el código 004494091030.
- **Lo más probable:** el Chrome viejo (`zonaser-chrome`) seguía vivo por detrás y
  tenía el puerto 9222. El nuevo abrió sin poder tomarlo, así que el robot seguía
  conectado al viejo.
- **La salida que se le dio:**
  - `Stop-Process -Name chrome -Force` (cierra todos los Chrome);
  - abrir solo el del comando, entrar y abrir la factura en esa ventana.
- **Para el próximo PR de Mutual Ser:** que el robot diga a qué Chrome se conectó,
  por ejemplo la carpeta del perfil, para no adivinar.

**Corrida #34 (17:21): otra vez la página de error, con un código nuevo
(004494106144).** Yesid, harto: «ya he hecho mil veces todo lo que me has dicho y nos
quedamos acá varados».
- **Lo seguro:** el código cambió entre la #33 y la #34. La página de error se
  volvió a cargar en el Chrome del robot entre las dos corridas, y el robot ya no
  recarga.
- **Lo más probable:** en ese Chrome hay más de una pestaña del portal, por ejemplo
  una restaurada al reabrirlo, y el robot toma la primera.
- **Se le dijo:** cerrar todas las pestañas menos la de la factura y correr una
  vez más. Si vuelve el error, se para el robot por hoy y la HUS554729 se termina a
  mano con el libro «PORTAL Y TEXTOS».
- **El arreglo (17:30), para el próximo PR:** `elegir_pestana`.
  - Entre las pestañas del portal prefiere la que muestra el detalle, luego la
    lista, y la página de error de última.
  - Dice en el registro cuántas vio y qué mostraba cada una, y pone al frente la
    que usa.

#### PENDIENTE

- **Confirmar `ya_esta_abierta` contra el encabezado del portal**
  (`dbg_soporte_1_abierta.html`).
- **El próximo PR de Mutual Ser, uno solo:**
  - buscar con el filtro «Factura» de la lista en vez de pasar páginas (falta
    el volcado de ese filtro);
  - el cierre con el botón del código, cuando haya foto de lo que abre.
- **Ver qué abre «CÓDIGO RESPUESTA DE GLOSA GENERAL».** Mientras tanto, el cierre
  se hace a mano: el robot llena y Yesid elige RE9901 y envía.
- **La carpeta de evidencias del robot** (`EVIDENCIA_MUTUALSER`) queda, por
  defecto, en la carpeta desde donde corre el agente. Si es la del repositorio,
  el autodespliegue la borra (G-46). Hay que ponerle una ruta en D:.
- **Una factura por corrida mientras el cierre sea a mano.** Al pasar a otra
  factura, el robot sale de la pantalla, y no se sabe si el portal guarda lo que
  no se ha enviado.

#### CHANGELOG

- `tools/responder_glosas_mutual_ser.py`:
  - `etapa_de_la_pantalla` espera el botón habilitado;
  - `ruta_del_reporte` y `lineas_finales_de_error`;
  - mensajes claros en `leer_excel_respuestas`.
- `tests/test_tools/test_responder_glosas_mutual_ser.py`: 7 pruebas más, dos de
  ellas en el navegador (el botón que tarda en encenderse y el que no se
  enciende).
- `tools/RENOMBRAR_RIPS_CUV.cmd` (llegó con el #1082): `echo (se revisan…^):`
  pasa a `echo ^(se revisan…^):`. Por ese renglón, la batería sobre la base al
  día salió ROJO, con 1 falla en `test_ningun_bot_cierra_su_bloque_con_un_parentesis_de_texto`
  y 25.198 que pasaron. En el PC no debía fallar: dentro de un `echo`, CMD lee el
  `(` como texto, y el `)` que cierra el bloque ya iba escapado (no se probó en
  Windows). Aun así, la regla del repo pide escapar los dos.
- `tools/responder_glosas_mutual_ser.py`, los PDF de soporte (13:40):
  - `PAUSA_ANTES_DE_GUARDAR_MS` (1,5 s) y `ESPERA_DEL_SOPORTE_S`;
  - `soporte_cargado`, `_aviso_del_portal`, `_volcar_paso`, `_intentar_subida` y
    `subir_y_comprobar` (respuesta inicial); `_subir_soporte` sigue igual para la
    subsanación, con la pausa;
  - `responder_items`: abre solo los ítems del piloto, avisa cada 10 ítems
    abiertos y resume los PDF («subidos y comprobados» o «ya lo tenían»);
  - `procesar_factura`: con carpeta de soportes y sin el PDF de la factura, no la
    toca; el aviso del final dice «ENVIAR al terminar» y no «--finalizar»;
  - `main`: avisa al empezar si no hay carpeta de soportes.
- `app/services/bots_hus.py`: ayuda del campo «Carpeta con los PDF de soporte».
- `docs/CONTEXTO_MUTUAL_SER.md` §6b: el PDF de soporte en la respuesta inicial.
- `tests/test_tools/test_responder_glosas_mutual_ser.py`: la copia de la pantalla
  con la ventana del soporte como la del portal, y 6 pruebas más (la pausa, sin
  pausa, el rechazo, el PDF que ya estaba, el piloto que abre solo lo suyo y la
  factura sin su PDF).
- `tools/responder_glosas_mutual_ser.py`, abrir la factura (13:50):
  `ya_esta_abierta`, `buscar_en_la_grilla` (con `ESPERA_GRILLA_PRIMERA_S` y
  `ESPERA_GRILLA_OTRAS_S`) y `_abrir_factura`, que usa las dos.
- `tests/test_tools/test_responder_glosas_mutual_ser.py`: 3 pruebas más (la
  factura en la segunda página, la que no está en ninguna y la que ya está
  abierta).
- `docs/CONTEXTO_MUTUAL_SER.md` §6b: cómo abre cada factura.
- `tools/responder_glosas_mutual_ser.py`, la factura que no aparece (14:55):
  - `_visible` y `_esperar_visible`, usados por `ya_esta_abierta` y
    `buscar_en_la_grilla`;
  - `ESPERA_GRILLA_PRIMERA_S` vuelve a 90 s;
  - `<factura>_error.html` junto a la foto del error;
  - `_seleccionar_facturas` compara con `normalizar_factura`, y el aviso de
    «no hay facturas» dice cuáles trae el Excel.
- `tests/test_tools/test_responder_glosas_mutual_ser.py`: 3 pruebas más (la copia
  escondida en la lista, la copia escondida del encabezado y la factura sin los
  ceros).
- `tools/responder_glosas_mutual_ser.py`, sin recargar la lista (15:40):
  - `_PAGINA_DE_ERROR`, `_texto_de_la_pantalla` y `que_pantalla_es`;
  - `ya_esta_abierta` mira también el texto de la pantalla;
  - `_abrir_factura` no recarga si está en la lista, usa VOLVER si está en otra
    factura y se detiene con `_MENSAJE_PAGINA_DE_ERROR` en la página de error.
- `tests/test_tools/test_responder_glosas_mutual_ser.py`: 4 pruebas más (qué
  pantalla es, la lista sin recargar, la página de error y VOLVER). La lista falsa
  ahora abre el detalle al hacer clic.
- `docs/CONTEXTO_MUTUAL_SER.md` §6b: cómo abre cada factura, sin recargar.
- `tools/responder_glosas_mutual_ser.py`, la página de error de verdad (15:58):
  - `_PAGINA_DE_ERROR` busca «Codigo del Evento» y «comuniquese con el area de
    soporte»;
  - `que_pantalla_es` puede esperar (`ESPERA_PANTALLA_S`);
  - `_abrir_factura` ya no carga la dirección de la lista: fuera de la lista y de
    una factura, se detiene con `_MENSAJE_SIN_LISTA`.
- `tests/test_tools/test_responder_glosas_mutual_ser.py`:
  - la página de error falsa ahora es como la de verdad, con la frase en la
    imagen;
  - una prueba más: fuera de la lista se detiene sin recargar;
  - la de «no está en ninguna página» arranca en la lista.
- `_abrir_factura` (16:35): con «otra» o «error», el registro dice la dirección y
  lo que se ve.
- `elegir_pestana` (17:30), con una prueba de tres pestañas: error, lista y
  detalle.
