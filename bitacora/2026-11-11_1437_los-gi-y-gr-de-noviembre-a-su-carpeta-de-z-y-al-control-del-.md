### Los GI y GR de noviembre: a su carpeta de Z: y al control del mes (11-11)

**Lo que pidió Yesid.** Subió el control del mes (`11_NOVIEMBRE.xlsx`) y la entrega
del día (`GLOSAS_Y_DEVOLUCIONES_11_NOVIEMBRE.xlsx`) y pidió dos cosas:
1. dejar las respuestas que ya tienen GI en la carpeta de noviembre de Z:, cada una
   en su entidad: «todo eso se le hizo gi y demas y necesito dejarlas en la ruta»
   `Z:\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\0-INFORMACION COORDINACION\0. GESTION ENTIDADES\2. TRAMITE DE GLOSAS\2026\RESPUESTA GLOSAS (GI-GR-DEV)\11. NOVIEMBRE\<ENTIDAD>`;
2. «llenar el archivo de 11 de noviembre colocandole este gi a las facturas que
   correspondan solo con las mias no mas no de los otros gestores».

Lo trabajó Claude solo, desde el chat (G-38). Es del frente de respuestas por
correo (OT-10).

**Lo que se encontró** (comprobado en los dos Excel y en la bitácora):
- Los consecutivos de Yesid de noviembre anotados en la bitácora son siete, con 49
  facturas: GR-33-2275 (SANITAS, ratificada), GR-33-2276 (UIS, ratificada),
  GI-33-5663 (CLINICA CHICAMOCHA), GI-33-5664 (SANITAS), GI-33-5665 y GI-33-5678
  (FAMISANAR) y GI-33-5679 (MUTUAL SER). No hay otros en la rama principal ni en
  las 40 ramas sin fusionar más recientes.
- **Ninguna de esas facturas está en el `11_NOVIEMBRE.xlsx`.** Se buscaron las 19
  que la bitácora nombra y las 2 de Chicamocha que se conocen, en las tres hojas.
  En ese archivo, las de YESID PEREZ son las 808 de COOSALUD de la entrega del
  11-11, sin GI. Los renglones de FAMISANAR y MUTUAL que trae son de KAREN ORTIZ y
  MARICELA ROJAS. *Es deducción de Claude, sin comprobar:* los renglones de las 49
  deben estar en el control de octubre, porque esas glosas se entregaron en
  octubre.
- En ese control nadie ha puesto GI en la hoja INICIAL. En RATIFICADA hay un
  renglón lleno (`GR-25-2289-2026`, fecha, «CORREO», «OK DGH») y en DEVOLUCIONES
  tres («PLATAFORMA»): ese es el modelo de cómo se llena.
- MUTUAL SER no tiene carpeta entre las 15 de noviembre que escribió Yesid.
- El 06-11 el GI-33-5679 (MUTUAL) no se había enviado: tenía entre corchetes el
  destino y quién firma. El GI-33-5678 se entregó como
  `RESPUESTA GLOSAS FAMISANAR GI-33-5678-2026.zip`, sin el nombre de quien firma.

**Lo que se entregó** (en el chat, no en el repositorio):
- `dejar_gi_noviembre_v2.py`, un programa que solo usa lo que trae Python. Se
  corre con la sesión normal, sin administrador:
  `cd C:\motor-glosas\repo` y
  `py "D:\USUARIO CARTERA\Downloads\dejar_gi_noviembre_v2.py"`.
  - Busca en Documentos, Descargas y el Escritorio las carpetas de los siete
    consecutivos, sueltas o dentro de un `.zip`.
  - Mira cómo está noviembre en Z: y decide dónde va cada una. Si la entidad usa
    «GLOSA RESPUESTA RATIFICADA» o «RESPUESTA GLOSA INICIAL», la pone ahí; si no
    lo dice noviembre, mira los meses anteriores. Para MUTUAL SER propone crear
    la carpeta con el nombre que tuvo el mes anterior.
  - Sin `--copiar` no copia nada: deja `PLAN E INVENTARIO.txt` y
    `PARA SUBIR AL CHAT.zip` en `D:\USUARIO CARTERA\Documents\GI NOVIEMBRE 11-11-2026\`.
    El ZIP trae también una copia de los Excel de control de los meses, leída de
    Z: sin tocarlos.
  - Con `--copiar` solo agrega: no borra ni reemplaza nada en Z:, no escribe por
    fuera de noviembre y vuelve a leer de Z: cada archivo para comprobar que
    quedó igual al del PC.
  - Si de un consecutivo hay copias distintas (las versiones v4 y v5 del ZIP del
    03-11, por ejemplo), no escoge: propone la más nueva y espera
    `--la-mas-nueva` o `--usar` (G-13).
  - No copia las carpetas «NO VA A Z», el LEEME ni el borrador del correo.
  - Avisa si un oficio en Word trae datos entre corchetes.
- La primera versión (`dejar_gi_noviembre.py`) se mandó unos minutos antes y se
  reemplazó: no encontraba un ZIP llamado como el consecutivo.

**Cómo se probó.** Con un PC y un Z: de ensayo, 22 situaciones, todas bien:
- el piloto no toca nada;
- nunca se toca el PC ni nada de Z: por fuera de noviembre;
- un archivo que ya está en Z: no se reemplaza, aunque esté distinto;
- dos oficios del mismo tamaño y distinto contenido se ven como distintos (la
  primera prueba mostró que no, y se corrigió comparando el contenido);
- una copia que se corta no deja un archivo a medias;
- dos carpetas de la misma entidad, el consecutivo ya puesto en otro sitio y una
  ruta demasiado larga se avisan y no se adivinan.

**El piloto en el PC real (11-11, tarde).** Yesid lo corrió y pegó la pantalla.
Revisó 31.707 carpetas y no copió nada.
- Encontró 6 de los 7. El GI-33-5679 (MUTUAL) no está como carpeta.
- De 5 hay copias distintas en el PC: GI-33-5663, 5664 y 5665, GR-33-2275 y
  GR-33-2276. La propuesta, por ser la más nueva, es la de
  `D:\USUARIO CARTERA\Documents\RESPUESTAS GLOSAS 03-11-2026\11. NOVIEMBRE\<ENTIDAD>\…`.
- El GI-33-5678 tiene una sola copia: el ZIP del 06-11 descomprimido en
  Descargas. Su Word todavía dice «[Nombre de quien firma] [Cargo]».
- El programa leyó de Z: que las entidades guardan dentro de «RESPUESTA GLOSA
  INICIAL» y «RESPUESTA GLOSA RATIFICADA», y ahí propone dejar cada
  consecutivo. Para MUTUAL SER propone `MUTUAL SER\RESPUESTA GLOSA INICIAL`.
- En el PC no había ningún `.zip` de respuestas: solo carpetas.
- En el PC hay carpetas de 23 consecutivos del gestor 33. Falta ver en el plan
  si alguno más es de noviembre.
- **No se le dijo que copiara todavía.** Desde el chat no se ve qué archivos
  trae cada copia: eso está en `PLAN E INVENTARIO.txt`, que viene en el ZIP. El
  programa no saca de Z: lo que ya copió, así que primero se mira.

**El ZIP del piloto (11-11, 15:00).** Yesid subió `PARA SUBIR AL CHAT.zip`, con el
plan y los once controles del año. Lo que mostró:
- **Las dos copias de los cinco del 03-11.** Una está en
  `Documents\RESPUESTAS GLOSAS 03-11-2026 - VERSION ANTERIOR 162814` (trae los
  Word, los Excel «RESPUESTAS PARA DGH» y los MASIVO) y la otra en
  `Documents\RESPUESTAS GLOSAS 03-11-2026`, que es la final: los trámites con
  nombre corto en SOPORTES, el de UIS, y los Word en «TRABAJO (no va a Z)». La
  propuesta del programa era la final.
- **Cinco ya tienen carpeta en Z:.** En noviembre están GI-33-5663 (CLINICA
  CHICAMOCHA), GI-33-5664 y GR-33-2275 (SANITAS), GI-33-5665 (FAMISANAR) y
  GR-33-2276 (UIS), cada una dentro de «RESPUESTA GLOSA INICIAL» o «RESPUESTA
  GLOSA RATIFICADA». El plan solo lista carpetas: no dice si adentro tienen
  los archivos. Faltan en Z: el GI-33-5678 y el GI-33-5679.
- **GI-33-5678 (FAMISANAR).** Su carpeta trae el Word, el PDF y cinco trámites.
  El Word dice «[Nombre de quien firma] [Cargo]». El PDF es de tres minutos
  después y desde el chat no se puede leer.
- **GI-33-5679 (MUTUAL).** No tiene carpeta. En Descargas están el Word y el
  PDF del 06-11; el Word tiene cuatro datos entre corchetes. En
  `Documents\MUTUAL SER 06-11-2026\EVIDENCIA` solo la 572544 tiene el PDF de
  cierre.
- En el PC no hay ningún otro consecutivo del 33 con fecha de noviembre.

**El control: las 49 facturas están en octubre.** Se buscaron en los once
controles. Están en `10 OCTUBRE.xlsx`, incluidas las que se le entregaron el
03-11; en `11 NOVIEMBRE.xlsx` no está ninguna.
- Los valores suman lo mismo que la bitácora, consecutivo por consecutivo y en
  total: 49 facturas, $128.721.554,98.
- Se le entregaron `10 OCTUBRE_GI.xlsx` (la copia, con 46 celdas llenas) y
  `10 OCTUBRE_GI_CONTROL.xlsx` (el LEAME, los renglones por consecutivo y la
  lista celda por celda). La copia se comparó con el original: de 77.068
  celdas cambian esas 46 y ninguna otra.

| Consecutivo | Hoja y columna | Filas | A nombre de |
|---|---|---|---|
| GI-33-5663-2026 | INICIAL, T | 1487 a 1516 | Yesid Pérez |
| GI-33-5664-2026 | INICIAL, T | 1077 | Yesid Pérez |
| GI-33-5665-2026 | INICIAL, T | 1076, 1081 a 1083 | Yesid Pérez |
| GI-33-5678-2026 | INICIAL, T | 1087 a 1091 | Karen Ortiz |
| GI-33-5679-2026 | INICIAL, T | 1078, 1079 y 1085 | Karen Ortiz |
| GR-33-2275-2026 | RATIFICADA, L | 82 y 83 | Yesid Pérez |
| GR-33-2276-2026 | RATIFICADA, L | 84 | Yesid Pérez |

- **No se tocaron** tres de MUTUAL (572027, 572544 y 572525, filas 945, 946 y
  951): ya traen `GI-19-5650-2026`, del 28-10 por PLATAFORMA.
- **Once están a nombre de Karen Ortiz** (las de FAMISANAR del 5678 y las de
  MUTUAL). Se llenaron las ocho vacías porque el consecutivo es de Yesid. Si
  van o no lo decide él (P-197).
- No se puso fecha ni medio de notificación: no hay comprobante de los envíos.
- El control de Z: es un libro compartido, con vistas de varios usuarios. No
  se reemplaza: él pasa las celdas.

**La versión 3 del programa** (`dejar_gi_noviembre_v3.py`). Cambió por lo que
mostró el plan:
- si la carpeta ya está en Z: y lo que tiene no es igual a la copia del PC, no
  le agrega nada (antes agregaba lo que faltara, y podía mezclar dos
  versiones). Con `--completar` sí agrega, sin reemplazar;
- si el Word del oficio tiene datos entre corchetes, ese consecutivo no se
  copia hasta que él lo ordene con `--con-corchetes`;
- se probó además con el caso real: los nombres de carpetas y archivos del plan
  de su PC, con Z: en cuatro estados (con la versión final, con la final y un
  archivo más, con las carpetas vacías y con la versión anterior). En ninguno
  se cambia algo que ya estuviera en Z:.

**La versión 3 en el PC real (11-11, 15:30).** Yesid la corrió con `--copiar
--la-mas-nueva`, pegó la pantalla y subió el ZIP. **No copió nada y en Z: no
cambió nada** (lo dice el registro `COPIA 11-11-2026 153002.txt`).

| Consecutivo | Lo que dijo | Qué significa |
|---|---|---|
| GI-33-5663 (Chicamocha) | YA ESTA COMPLETO EN Z: | Los 32 archivos de Z: son iguales a los del PC |
| GI-33-5664, GI-33-5665, GR-33-2275, GR-33-2276 | REVISE LOS AVISOS | No falta ningún archivo. En cada una, el PDF del oficio que está en Z: no es el mismo del PC; lo demás es igual |
| GI-33-5678 (FAMISANAR) | EL OFICIO TIENE DATOS SIN LLENAR | No se copió: el Word dice «[Nombre de quien firma] [Cargo]» |
| GI-33-5679 (MUTUAL) | NO ESTA EN EL PC | Sigue en borrador y sin carpeta |

- *Es deducción de Claude, sin comprobar:* en Z: están los oficios que Yesid
  firmó o cambió después. El de la GR-33-2275 no cambió en el PC desde la
  versión anterior y aun así el de Z: es otro, así que no es una versión vieja
  del chat. El programa no los tocó.
- Defecto del programa que se vio: la pantalla dice «REVISE LOS AVISOS» pero no
  muestra los avisos; hay que abrir el plan. Si se vuelve un bot, el resumen
  debe decir cuál archivo no coincide.

**El control de Z:, a las 15:26.** El ZIP trajo otra copia de `10 OCTUBRE.xlsx`,
modificada a las 15:26. Se comparó con la de las 14:50:
- **Las 46 celdas del consecutivo ya están en Z:**, las mismas de la lista,
  incluidas las ocho que están a nombre de Karen Ortiz. Las tres de MUTUAL con
  `GI-19-5650-2026` siguen igual.
- **Las fechas de notificación no las puso Claude.** En 41 de las 46 quedó la
  misma fecha de vencimiento del renglón. Tres bloques no cuadran con lo que
  hay anotado:
  - Chicamocha (30): 21/10/2026, que es anterior a la fecha de entrega del
    mismo renglón (03/11/2026) y al día en que se armó el GI (03-11);
  - GI-33-5678: 05/11/2026 por CORREO; los archivos del oficio son del 06-11;
  - GI-33-5679: 03/11/2026 por PLATAFORMA; según la nota de MUTUAL del 06-11,
    la 555612 se envió el 05-11, la 554729 el 06-11 y la 569939 no se había
    enviado.

  No hay comprobantes en el chat, así que no se sabe la fecha real (G-48). Se
  le dijo en una frase; lo decide él.
- Falta el medio en 35 renglones (Chicamocha, GI-33-5664 y GI-33-5665).
- En seis renglones de MUTUAL de Karen Ortiz que no son de sus consecutivos
  (filas 1084, 1286, 1318 y 1336 a 1338) apareció «PLATAFORMA», sin GI ni
  fecha. Puede ser un arrastre del filtro o lo pudo poner ella: no se sabe.
- Sus 390 de COOSALUD de octubre quedaron con fecha 29/10/2026 y PLATAFORMA,
  sin GI. El número lo da él (CO-31).

**El GI-33-5678, otra vez (11-11, tarde).** Yesid corrió `--copiar --solo
GI-33-5678-2026` sin completar el Word. El programa no copió: «EL OFICIO TIENE
DATOS SIN LLENAR». Se le dieron los dos caminos: copiarlo como está, con
`--con-corchetes`, o escribir el nombre y el cargo en el Word, rehacer el PDF y
correr la misma línea. El nombre y el cargo de quien firma los GI siguen sin
estar en ningún registro.

**Consulta: ¿le hizo GI a la HUS0000561939 (FAMISANAR)?** No, según lo que se
puede ver desde el chat:
- en el control de octubre de Z: (copia de las 15:26) está en la fila 1080 de
  INICIAL, a nombre de KAREN ORTIZ: entregada el 26/10/2026, objeción DGH
  196379, $8.643.973, vence el 04/11/2026, glosa mixta, profesional LEIDY
  SANGUINO. El consecutivo, la fecha y el medio están vacíos;
- no está en el GI-33-5665 ni en el GI-33-5678, que son sus dos de FAMISANAR
  (se miró la lista de la bitácora y los trámites de SOPORTES de su PC);
- no aparece en la bitácora de ningún chat;
- de las 53 de FAMISANAR entregadas el 26/10, solo dos siguen sin GI: esta y la
  HUS0000567316 (fila 1086, $1.242.792, vence el 05/11/2026). Las dos son
  mixtas, de Karen Ortiz y con Leidy Sanguino.

Desde el chat no se ve DGH ni el correo: no se sabe si la objeción 196379 ya
tiene trámite de respuesta.

**La carpeta del GI-33-5679 de MUTUAL (11-11, tarde).** Yesid pidió: «necesito
sacar la carpeta de mutual del GI-5679 para subirlo a la carpeta de los GI».
Los archivos están en su PC, así que se le entregó `armar_gi_5679.py` (en el
chat, no en el repositorio):
- arma `D:\USUARIO CARTERA\Documents\GI-33-5679-2026\` con el oficio (el Word
  y el PDF que están sueltos en Descargas) y, en SOPORTES, el trámite de
  objeción de DGH de cada una de las seis facturas, con el nombre corto
  (`HUS554729.pdf`). El trámite es el mismo PDF que se le da al robot de MUTUAL
  en «Carpeta con los PDF de soporte» (`docs/CONTEXTO_MUTUAL_SER.md`);
- si el trámite de una factura está en varias carpetas, toma el de la carpeta
  que trae más de las seis; si no hay cómo saber, no escoge;
- no reemplaza nada, no toca los archivos de donde copia y no sube nada a Z:.
  La subida se hace después con `dejar_gi_noviembre_v3.py --copiar --solo
  GI-33-5679-2026`;
- deja `ARMADO GI-33-5679.txt`, que dice además cómo firman los oficios en Word
  del 03-11 y cómo guardó MUTUAL SER el otro gestor en octubre (solo lee Z:).

Se probó con carpetas de ensayo, en cinco situaciones, y de punta a punta con
la subida: la carpeta llega a `11. NOVIEMBRE\MUTUAL SER\RESPUESTA GLOSA
INICIAL\GI-33-5679-2026`. No ha corrido en el PC real.

Lo que sigue sin resolver del oficio: el Word de Descargas (06-11) tiene entre
corchetes el NIT, el destino, el nombre y el cargo de quien firma. La evidencia
del envío en el portal no va en la carpeta; en el PC solo se vio la de la
572544.

**El GI-33-5679 ya está en Z: (11-11, tarde).** Yesid corrió los dos pasos y
pegó la pantalla:
- `armar_gi_5679.py` dijo «ARMADA COMPLETA»: el oficio (Word y PDF) y los seis
  trámites. Los seis salieron de `D:\USUARIO CARTERA\Downloads`, escogidos por
  el nombre del archivo (`HUS0000554729.pdf`…). *Sin comprobar:* que esos PDF
  sean el trámite de objeción de DGH; desde el chat no se pueden abrir. Se le
  pidió mirar uno;
- `dejar_gi_noviembre_v3.py --copiar --solo GI-33-5679-2026 --con-corchetes`
  copió 8 archivos a `11. NOVIEMBRE\MUTUAL SER\RESPUESTA GLOSA
  INICIAL\GI-33-5679-2026`, sin problemas, y al volver a leerlos de Z: dijo «YA
  ESTA COMPLETO EN Z:». Creó la carpeta de la entidad, que no existía en
  noviembre;
- el oficio subió con los cuatro datos entre corchetes: lo ordenó él con
  `--con-corchetes`.

Con esto, de los siete consecutivos hay seis en Z:. Falta el GI-33-5678.

**Para la segunda parte** quedó listo, en el chat, el llenador del control. Se
probó sobre el `11_NOVIEMBRE.xlsx` real con un mapa de prueba: de 30.228 celdas
cambian solo las pedidas. Sigue DS-21: no toca el original, deja `_GI.xlsx` y
`_GI_CONTROL.xlsx`, no escribe sobre una celda que ya trae algo y no pone fecha
ni medio de notificación sin evidencia (G-48).

#### PENDIENTE

- El GI-33-5678: completar el oficio (nombre y cargo de quien firma) y
  copiarlo con `--copiar --solo GI-33-5678-2026`; o copiarlo como está, con
  `--con-corchetes`. Lo decide Yesid.
- El GI-33-5679 de MUTUAL ya está en Z:. Falta que Yesid confirme que los seis
  PDF de SOPORTES son los trámites de DGH, y completar el oficio: en Z: quedó
  con cuatro datos entre corchetes y, cuando se complete, el Word y el PDF se
  cambian allá a mano.
- En el control de Z:: que Yesid revise las fechas de notificación de los tres
  bloques, ponga el medio que falta y mire los seis renglones de MUTUAL de
  Karen Ortiz que quedaron con «PLATAFORMA».
- P-197: qué pasa con las tres de MUTUAL que ya tenían `GI-19-5650-2026`.
- Las 390 de COOSALUD de octubre y las 808 del 11-11 no tienen GI: el número lo
  da Yesid (CO-31).
- Lo de la batería masiva sigue como estaba: falta la tanda 4 y las respuestas a
  P-185, P-186 y P-71.

#### LO QUE SIGUE

1. Resolver el oficio del GI-33-5678 y copiarlo a Z:.
2. Terminar el GI-33-5679 y copiarlo.
3. Si este trabajo se repite cada mes, proponerle a Yesid volver el programa y
   el llenador del control un bot del repositorio, con sus pruebas, y con el
   resumen de pantalla diciendo qué archivo no coincide. Hoy viven solo en el
   chat.

#### CHANGELOG

- Sin cambios de código en el repositorio.
- `docs/DECISIONES_DEL_AUDITOR.md`: nota del 11-11 en OT-10 con la ruta real de
  las respuestas y la regla del control («solo con las mias»).
- Registro: P-197 (las facturas a nombre de otro gestor) y, en OT-10, dónde
  están los renglones en el control. Los dos van marcados como de Claude.
- Entregables en el chat, que no van al repositorio:
  `dejar_gi_noviembre_v3.py`, `10 OCTUBRE_GI.xlsx` y
  `10 OCTUBRE_GI_CONTROL.xlsx`.
- 12-11-2026: el pendiente del control se anotó aquí como P-190. Quedó en P-197, porque otro
  chat tomó el P-190 para «7 · Informes» y ya estaba fusionado.
