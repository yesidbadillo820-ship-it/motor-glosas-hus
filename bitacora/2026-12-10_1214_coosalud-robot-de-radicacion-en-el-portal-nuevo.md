### coosalud: robot de radicacion en el portal nuevo (10-12)

Este archivo junta las cinco partes del frente del 10-12-2026, en orden. Lo pendiente,
lo que sigue y el detalle técnico van al final, una sola vez, como pide
`tools/juntar_bitacora.py`.

**Qué pidió Yesid.** El 10-12-2026, urgente y para ese mismo día, pidió un robot
que radique los soportes factura por factura en el portal nuevo de COOSALUD
(`ctamedicas.coosalud.com`, que no es el de glosas VCO) y que baje el PDF del
acuse. Mandó:
- su prueba manual: HUS587764, con el acuse RAD-33917_20261210_112403;
- el manual con 14 pantallazos;
- las carpetas de `\\prime\RADICACION_2026\12. DICIEMBRE  2026 - SOPORTES RADICACION\COOSALUD`:
  KARIN, LILIANA, SOFIA y FACTURAS DEVUELTAS. Ojo: la ruta lleva dos espacios.

**Qué se hizo.**
- **El robot.** `tools/radicar_coosalud_portal.py`, con su lanzador
  `tools/RADICAR_COOSALUD.cmd` (sesión normal, sin administrador) y la guía
  `tools/LEEME_radicar_coosalud.txt`. Por cada factura hace esto:
  - busca en «Mis facturas» que no esté ya radicada;
  - la carga como en la prueba de Yesid: XML, JSON de RIPS, CUV y los PDF
    tipificados;
  - comprueba que el portal la vea completa, la envía y espera el resultado;
  - baja el acuse y lo anota todo en `REGISTRO_RADICACION.csv`.
- **El menú del robot:** revisar carpetas, simulacro, piloto y masivo (factura
  por factura o un envío por ENV), solo bajar acuses y organizar acuses.
- **Dónde quedan los acuses (CO-35).** Primero dijo que en la carpeta de cada ENV,
  «ASI COMO EN EL PANTALLAZASO». Más tarde: «podemos dejar las descargas en una
  carpeta … COOSALUD\DESCARGAS DE ACUSE Y LUEGO LAS ORGANIZAMOS». Así quedó: el
  robot los baja todos a `DESCARGAS DE ACUSE`, y la opción 6 los copia a la
  carpeta de su ENV. No borra ni pisa nada.
- **Se probó contra una réplica del portal.** La réplica
  (`tests/test_tools/replica_portal_coosalud.py`) se armó con la guía pública
  del portal y los pantallazos. La prueba completa siguió el orden en que se va a
  usar, con 14 facturas en carpetas como las de `\\prime`:
  - el simulacro;
  - el piloto y el masivo: 6 radicadas con su acuse, 1 rechazada con el motivo
    del portal, 1 lenta que quedó con el acuse pendiente, y 1 que ya estaba
    radicada y no se volvió a mandar;
  - 3 en REVISAR: un PDF sin tipificar, una sin CUV y una copia sin FEV_;
  - una segunda corrida, que bajó el acuse que faltaba sin reenviar nada;
  - organizar, que copió los 8 acuses a su ENV.
- **La falla que se encontró y se arregló.** El navegador se cerraba solo al bajar
  el acuse cuando su perfil guardaba una descarga de la corrida anterior, que es
  justo lo que deja el simulacro. Ahora el robot borra esa lista antes de abrir
  (la sesión no se toca). Si el navegador se cae, lo abre otra vez, hasta 3
  veces, y repite la factura buscándola primero en el portal.
- **Entrega.** `RADICAR_COOSALUD.zip` en el chat, para descomprimir en
  `D:\USUARIO CARTERA\Documents\RADICACION COOSALUD 10-12-2026`.

**Lo comprobado y lo que faltaba comprobar.** Todo lo de arriba se comprobó contra
la réplica. Los botones y textos del portal real salían del manual y de la guía; la
primera prueba real fue el SIMULACRO en el PC (parte siguiente).

#### 10-12-2026, tarde — lo que salió en las primeras corridas reales

**La opción 1 (REVISAR CARPETAS) sobre el servidor de verdad** contó 4.430 facturas:
- 2 ya con su acuse;
- 3.755 listas para enviar;
- 673 a REVISAR.

En la muestra de 25 que mostró la pantalla, la mayoría solo tenía la extensión en
mayúscula (`CRC_900006037_HUS590704.PDF`). Los demás motivos sí necesitan una persona:
- falta el XML o el CUV;
- el NIT mal escrito (`FEV_9000060347_HUS587651.pdf`);
- un espacio (`FEV_900006037_ HUS591133.pdf`);
- un guion bajo de más (`HEV_900006037_HUS589094_.pdf`);
- un número de factura mal copiado (`FEV_900006037_HUS5900693.pdf`);
- una carpeta HUS590692 con los archivos de HUS590642.

**La opción 2 (SIMULACRO) se cayó en el portal real.** La búsqueda de HUS587764 sí
funcionó: salió radicada, con RAD-33917_20261210_112403. Pero el clic en «Ver» esperó
30 segundos y paró el robot. En el portal real, el número de la factura es un enlace
que se estira sobre toda la fila con una capa invisible; el «Ver» queda debajo y no
recibe el clic. El mismo clic se usaba después de enviar, para bajar el acuse.

Arreglos, con sus pruebas:
- El detalle se abre yendo a la dirección del enlace de la factura (`/facturas/<id>`),
  tanto en «Mis facturas» como en el resumen del envío. Si una capa tapa un botón, el
  clic se le manda directo al botón.
- El simulacro ya no se cae si el acuse de prueba falla: lo dice, saca la foto y sigue.
  Un error inesperado termina con un aviso claro, no con la pantalla de Python.
- Un soporte `.PDF`, `.XML` o `.JSON` en mayúscula se sube como una copia con la
  extensión en minúscula (`tmp\renombrados`); en `\\prime` no se cambia nada. Ya no
  manda la factura a REVISAR. Lo propuso Claude; el portal pide
  `PREFIJO_900006037_FACTURA.pdf`.
- La réplica ahora tiene la misma fila del portal real: un `<th scope="row">` con el
  enlace estirado, y el «Ver» como texto. Con la réplica nueva, el robot de antes se
  cae con el mismo mensaje del portal real (`... subtree intercepts pointer events`).
  Se comprobó corriéndolo. El de ahora pasa las 46 pruebas.

**Dos de las tres mejoras que pidió Yesid** («listo implementa las tres mejoras ya»):
- **Las huellas del acuse.** El acuse trae, en «ARCHIVOS RECIBIDOS», la huella SHA-256
  de cada archivo que recibió el portal. El robot la compara con la del archivo de la
  carpeta y anota en el registro HUELLAS IGUALES o HUELLAS DISTINTAS, con el archivo
  que cambió, el que no llegó o el que no está en la carpeta. Se probó con el acuse de
  verdad de HUS587764: salen sus 7 archivos con su huella completa. La opción 6
  (ORGANIZAR) también las compara, en la columna Huellas.
- **El Excel de «Mis facturas».** El robot baja el Excel del botón «Descargar Excel»
  y manda sin buscar una por una las facturas que no aparecen ahí. Solo se fía del
  Excel si trae todas las facturas que el registro ya sabe que están en el portal, y
  la de prueba. Si no las trae, sigue buscando cada factura. Lo que el robot ya mandó
  alguna vez se busca siempre, y el Excel se vuelve a bajar cada 20 minutos.
- `RADICAR_COOSALUD.cmd` instala pypdf y openpyxl. Sin ellos el robot igual corre: no
  compara huellas y busca cada factura.
- Lo de las huellas y el Excel se probó en la réplica (55 pruebas). Se entregó
  `RADICAR_COOSALUD_v2.zip`. La tercera mejora, la tarjeta en la página Robots del
  motor (CO-32), sigue pendiente.

#### 10-12-2026, tarde — v3 (4 ventanas) y v4 (notas en las carpetas y el atasco en «Enviar paquete»)

**Lo que se hizo.**
- **Excel para el equipo.** Yesid pidió un Excel con las facturas que el robot deja en
  REVISAR. Se hizo `tools/lista_revisar_coosalud.py`, que arma REVISAR_COOSALUD_*.xlsx con
  una hoja por gestor y, para cada factura, qué hay que hacer.
- **v3: varias ventanas a la vez.** Yesid preguntó: «ya esta corriendo como hago lo mismo
  en otras 4 pestañas mas?».
  - Cada carpeta ENV tiene su ventana fija, que sale de su nombre.
  - Un candado no deja abrir dos ventanas con el mismo número.
  - Antes de cada envío, la ventana lee lo que mandaron las otras.
  - Las 4 ventanas radicaron de verdad: el portal sí acepta 4 sesiones a la vez.
- **Lo que no cuadró: las notas en el nombre de las carpetas.** El equipo escribe notas
  en el nombre de las carpetas ENV, y la v3 no las leía. Con la consulta que corrió Yesid
  sobre el registro (`ENVIADAS_DE_CARPETAS_CON_NOTA.csv`), 18 facturas salieron de
  carpetas con nota:
  - **`KARIN\ENV-239690-VENCE 7-12-dev. la factura-sacar del envio`, 9:**
    HUS587756 (RAD-42738), HUS587767 (RAD-42854), HUS587769 (RAD-43212),
    HUS588668 (RAD-44680), HUS588680 (RAD-44989), HUS588685 (RAD-45025),
    HUS588710 (RAD-45079) y HUS588714 (RAD-45133). HUS588142 quedó con el acuse pendiente.
  - **`ENV-239802-V`, 3:** HUS588164 (RAD-44215), HUS588263 (RAD-44217) y HUS589478
    (acuse pendiente).
  - **`ENV-239798-V`, 6:** HUS587528 (RAD-44986), HUS587532 (RAD-45033), HUS588433
    (acuse pendiente), HUS589077 (RAD-45421), HUS589155 (RAD-45427) y HUS589192
    (RAD-45549).
  - Según la guía del portal, un envío no se puede retirar. La mesa de ayuda es
    solutec@coosalud.com. Se le ofreció a Yesid un oficio, y no lo ha pedido.
- **v4, con sus pruebas:**
  - **Notas.** La nota que dice que no va (SACAR, NO ENVIAR, ANULAR…) no se manda nunca.
    Cualquier otra se pregunta una vez y queda en `NOTAS_AUTORIZADAS.txt` (CO-37, lo
    propuso Claude).
  - **Carpeta que cambió.** Justo antes de mandar, si la carpeta se movió, se renombró o
    perdió un archivo, la factura no se manda.
  - **Atasco en «Enviar paquete».** Yesid mandó el pantallazo de HUS587651 con el aviso
    rojo «No se pudo preparar el paquete: un archivo elegido ya no se puede leer» y dijo
    «se esta quedando en el boton de enviar el paquete».
    - La causa está comprobada en el código: las ventanas usaban la misma carpeta
      `salida\tmp`, y cada una borra `tmp\renombrados` antes de su paquete. Así borraba
      la copia `.pdf` que otra ventana ya había escogido.
    - El robot no leía el aviso y esperaba hasta 20 minutos.
    - Que HUS587651 tenga un `.PDF` en mayúscula no se comprobó; es lo más probable.
    - Ahora cada ventana tiene su `tmp`. El robot lee el aviso al momento, busca la factura
      en el portal y la vuelve a mandar una vez. Si falla otra vez, queda en ERROR sin
      enviar.
- Se entregó `RADICAR_COOSALUD_v4.zip`. Las huellas SHA-256 están en el mensaje del chat.

**v4 en el portal real (10-12-2026, desde las 14:25 más o menos).** Yesid lo corrió en 4
ventanas, y cada una toma carpetas ENV distintas (239903, 239872, 239905 y 239841).

Lo que mostraba su pantalla hacia las 14:33:
- Las 4 listas suman 4.078 facturas por mandar (981, 1.073, 1.040 y 984). En ese momento
  iban 71 hechas y faltaban 4.007.
- El promedio por factura en cada ventana era de 35, 43, 25 y 62 segundos. Juntando las
  71, salen 36 segundos por factura en cada ventana, o sea unas 400 por hora entre las
  4. Con ese ritmo, terminarían en unas 10 u 11 horas.
- De las 12 que se ven con resultado, 10 quedaron RADICADAS y todas las que muestran la
  comparación de huellas salieron HUELLAS IGUALES. Las otras 2 (HUS591509 y HUS587602)
  quedaron con el acuse pendiente: el portal no terminó de validarlas en los 90 segundos
  que espera el robot.
- No volvió a salir el aviso «No se pudo preparar el paquete».

#### 10-12-2026, noche — v5: no quedarse pegado en «Enviar paquete», corregir en \\prime y dejarlo solo de noche

**Qué pasó.** Con el v4 corriendo en 4 ventanas, Yesid dijo que el robot se seguía quedando
pegado en «Enviar paquete». Su pantallazo de las 3:07 p. m. mostró la causa:
- al primer clic, el portal pasa al paso 2 con los archivos en «Subido»;
- muestra el recuadro «Avisos de soportes: Estas facturas tienen avisos en sus soportes.
  Puedes enviarlas así…»;
- y espera un segundo clic.

El robot esperaba 20 minutos sin verlo.

**Lo que pidió Yesid, con sus palabras** (todo el 10-12-2026):
- «revisar los avisos y corregirlos ejemplo si tienen .PDF pasarlo a .pdf si tiene
  920000_xxxx_xxxx pasarlo a 900006037_xxxx_xxx osea corregir todos los errores que
  salgan».
- Sobre una frase de Claude que decía «sin tocar nada en \prime»: «si que los corrija tan
  en //prime y de paso buscar todas las inconsistencias ejemplo si salen HUSxxxx.pdf
  quitarlas».
- «mirar que los pdf que se estan enviando si sean los de esa factura … colocaron un
  hus56454.xml pero dentro de ese viene es la hus54541 entonces revisar eso tambien».
- «la idea es que sin necesidad que yo lo este vigilando lo pueda dejar trabajando todo
  la noche y que me haga un excelente trabajo».
- Pegó el texto completo de la página «Cargar paquete». Ahí está la frase fija «Los
  avisos de soportes no impiden enviar». El robot no la confunde con el recuadro.

**Qué hace el v5:**
- **El recuadro de avisos.** Lo lee al momento y no manda la factura. La deja en REVISAR
  con el texto del aviso.
  - Tampoco acepta la pregunta del navegador si habla de avisos.
  - Si el aviso sale en un paquete de varias facturas, las manda una por una.
  - Con la réplica, el aviso se ve en 3 segundos. Antes eran 20 minutos.
- **«Enviar paquete».** Mira la página y lo que el navegador le manda al portal.
  - Si en 90 segundos no pasa nada y no salió nada, lo repite una vez.
  - Si no se sabe si salió, espera 20 segundos y la busca en el portal. Solo la vuelve a
    mandar si no está.
- **Nombres en \\prime.** Los corrige antes de mandar:
  - .PDF → .pdf;
  - el NIT con dígito o con otro número → 900006037;
  - minúsculas, espacios, «(1)», doble .pdf y el NIT que falta.
  - Lo que no se entiende sin adivinar no se toca y queda en REVISAR: un nombre sin
    prefijo, un prefijo que no está en la lista o el número de otra factura.
- **Copias.** Quita las copias HUSnnn.pdf cuando la factura tiene su FEV_, y los
  repetidos idénticos.
  - Lo quitado no se borra: queda en `QUITADOS_DE_PRIME`, en la carpeta de salida.
  - Cada cambio queda en `CORRECCIONES_EN_PRIME*.csv`. La opción 8 lo deshace.
  - No se toca lo que ya tiene acuse ni las carpetas con una nota de que no van.
- **Por dentro.** Antes de mandar, mira el número de la factura dentro del XML, el RIPS
  y el CUV, que cada PDF abra, y que el PDF no hable de otra factura.
  - Así se caza el caso de la HUS589652, que traía el XML de la HUS589650.
- **Opción 7 «CORREGIR LAS CARPETAS».** Corrige sin abrir el portal y deja
  `INCONSISTENCIAS_<fecha>.csv`.
- **Para la noche:**
  - el PC no se suspende mientras el robot trabaja;
  - tres errores seguidos ya no lo paran: espera 5, 15 y 30 minutos, y sigue;
  - si el portal cierra la sesión, espera hasta 14 horas a que alguien entre;
  - si Excel tiene abierto el registro, el renglón se escribe en un CSV aparte que todos
    leen;
  - al terminar, hace una ronda final: baja los acuses pendientes y repite una vez lo que
    falló;
  - el piloto ya no para si la primera factura queda en REVISAR sin mandarse.
- **El Excel de «Mis facturas».** Ya no lo tumba lo que otra ventana acaba de radicar.
  - Esa era la causa de las búsquedas lentas, una por una, con «Sin resultados».
  - Ahora solo cuenta lo radicado hace más de 5 minutos.
- Se entregó `RADICAR_COOSALUD_v5.zip` (el robot del commit a19cc35b). Yesid lo instaló en
  la carpeta de D: y lo corre desde ahí con `.\RADICAR_COOSALUD.cmd`: en
  `C:\motor-glosas\repo` todavía no está, porque el PR no se ha fusionado.

#### 10-12-2026, noche — el v5 en el portal real y el informe de las facturas con archivos de otra factura

**El v5 en el portal real.** Yesid pegó la salida de sus 4 ventanas: la 1 hizo el piloto
(HUS597631, RAD-63891) y las otras tres el masivo, con 924, 914 y 855 facturas por
mandar. Lo que se vio en esa salida:
- Ya no se quedó pegado en «Enviar paquete». Los avisos de soportes (faltan PDX, DQX o
  HAU) se leyeron al momento y esas facturas quedaron en REVISAR sin mandarse.
- HUS589652 no se mandó: trae el XML de HUS589650. HUS590747 tampoco: su PDE habla de
  HUS590774.
- Las huellas que se compararon salieron todas HUELLAS IGUALES.
- Muchas quedaron «ENVIADA - ACUSE PENDIENTE», porque el robot espera 30 segundos la
  validación de cada envío. Esos acuses los baja en la ronda final.
- HUS592145 salió «NO ESTA EN EL PORTAL» y no se volvió a mandar. Así está hecho: ya se
  había mandado antes y el portal no la muestra, así que queda en REVISAR para no
  mandarla dos veces.
- HUS592327 está en dos carpetas: `SOFIA\ENV-240566` (incompleta) y `KARIN\ENV-240388-`
  (radicada, RAD-64455).
- Números de factura mal copiados en los nombres: HUS60058 por HUS600058, HUS5919415,
  HUS565401 por HUS595401, HUS595851 por HUS598551, HUS602988 por HUS602989, y archivos de
  HUS603288 dentro de la carpeta de HUS603303.

**El informe.** Yesid pidió: «sacame un informe de las que estan mal que dentro de sus
archivos tienen otra factura». Se hizo `tools/informe_otra_factura_coosalud.py`.
- Solo lee: no cambia nada en `\\prime` ni en el registro, y se puede correr con las 4
  ventanas trabajando.
- Mira todas las carpetas de factura, también las ya radicadas, porque del v1 al v4 el
  robot no miraba por dentro. Busca el número de otra factura en tres partes:
  - dentro del XML, el RIPS y el CUV;
  - en el nombre de los PDF. A esos los lee, para decir si por dentro son de su factura
    (solo el nombre está mal) o de la otra;
  - dentro de los PDF que el robot encontró al mandar. Los vuelve a leer: si el equipo
    ya los corrigió, no salen.
- Deja el Word con el membrete de SINAC (habilidad oficios-sinac), con una tabla por
  gestor y qué hacer con cada archivo, y el detalle en un CSV. Lo que ya se mandó al
  portal con el archivo de otra factura sale marcado «Ya se mandó»: el portal no deja
  retirar un envío, así que qué hacer con esas lo decide el auditor.
- Se probó con datos armados como los de `\\prime` (6 pruebas) y con la copia del robot
  v5 que Yesid tiene instalada: funciona con ella, así que basta con bajar este solo
  archivo. El Word se miró pasado a PDF. En la primera versión, la tabla de cinco
  columnas partía palabras («Estad o», «HUS595 401»), porque el nombre del PDF no se
  puede partir y no dejaba espacio. Quedó en cuatro columnas, y una prueba comprueba que
  ninguna palabra se parta.
- Contra las carpetas reales todavía no se ha corrido: lo corre Yesid con el comando del
  chat.

**La batería salió en ROJO** (39.915 pruebas bien y 2 mal, 25 minutos):
- Este archivo de bitácora tenía la sección PENDIENTE cuatro veces, y `juntar_bitacora.py`
  no lo puede pasar a `BITACORA.md`. Quedó con una sola sección de cada una, al final.
- El robot y la lista de REVISAR tenían 31 errores que se tragaban en silencio (un
  `except` que no decía nada).
  - 8 ahora avisan en la pantalla: 7 en el robot y 1 en la lista. Entre ellos, si
    Windows no deja que el PC siga despierto, el robot lo dice, porque eso importa
    para dejarlo solo de noche.
  - Los otros 23 llevan escrita la razón por la que no hace falta avisar.
  - No cambia lo que hace el robot: no hay que volver a instalar el v5.

#### 10-12-2026, noche — el informe corrido sobre las carpetas reales (16:45)

**Lo que salió.** Yesid lo corrió en el PC y mandó el Word
(`INFORME_OTRA_FACTURA_COOSALUD_10122026_1645.docx`). Revisó 4.432 carpetas y encontró
26 facturas con 37 archivos de otra factura. Ninguna se había mandado al portal con el
archivo malo. Los totales del Word cuadran entre sí:
- por dónde está: 15 en el XML, 17 en el nombre del PDF y 5 dentro del PDF;
- por gestor: KARIN 8 facturas, LILIANA 7 y SOFIA 11.

**Cómo se reparten, según lo que hay que hacer:**
- **Poner el XML bueno (15 facturas).** El XML trae otra factura por dentro. Ocho parecen
  una tecla mal puesta al bajarlo, entre ellas HUS597098→597089, HUS598825→588825 y
  HUS598831→588831. Las HUS600157 y HUS600158 traen las dos el XML de la HUS600262.
  Diez de las 15 están «Sin enviar», así que se pueden corregir antes de que llegue el robot.
- **Corregir solo el nombre (11 archivos de 4 facturas).**
  - HUS591415: el FEV dice HUS5919415.
  - HUS600058: dice HUS60058.
  - HUS595401: 5 archivos dicen HUS565401.
  - HUS598551: 3 dicen HUS595851.

  En cada una, un PDF con el mismo nombre equivocado trae por dentro el número bueno.
- **Para una persona (6 archivos de 2 facturas).**
  - HUS602989: el HAU y el OPF se llaman HUS602988, que es la factura de al lado.
  - HUS603303: el CRC, el **FEV**, el OPF y el PDE se llaman HUS603288 y no se pudieron
    leer. Es la más delicada, porque el FEV es la factura misma.
- **El PDE habla de otra factura (5, todas de KARIN).**
  - HUS593881 habla de HUS5993881 y HUS595268 de HUS5952668. Parecen el mismo número
    con un dígito de más, escrito mal por dentro.
  - HUS590747 habla de HUS590774, con dos cifras volteadas.
  - HUS599259 y HUS599258, que son seguidas, hablan de HUS575387 y HUS579706.

  El robot no manda un PDF que habla de otra factura (CO-38). Si de verdad es de su
  factura, renombrar no lo arregla, y hoy no hay cómo autorizarlo.

**Lo que no cuadró y se corrigió en el informe.** El «Qué hacer» se quedaba corto en dos
casos:
- al PDF con otro número en el nombre y sin número por dentro, solo le decía «si es de
  esta factura, corregir el nombre». Faltaba «si es de la otra, cambiarlo»: así quedó
  el HAU de la HUS602989;
- al PDF que habla de otra factura, solo le decía «si es de la otra, cambiarlo». Faltaba
  «si es de esta factura, lo decide el auditor (el robot no lo manda así)»: así quedaron
  los 5 PDE.

Las dos salidas quedaron escritas, con su prueba. Se comprobó que la prueba nueva falla
con el código de antes.

**Lo que no se pudo comprobar.** La HUS589652, que tenía el XML de la HUS589650, ya no sale
en el informe. Se supone que el equipo la corrigió, pero desde la nube no se puede ver.
Yesid tiene el comando para mirarla en el registro.

#### 11-12-2026, mañana — el portal cambió un letrero, y la v6 arregla sola los nombres

**Por qué no mandaba nada esa mañana.** Yesid: «hoy amanecesio quedandose en enviar
paquete no envia se queda hay». Desde las 08:16 las 4 ventanas dejaban en REVISAR cada
factura que cargaban, con «el portal dice None factura(s) completa(s) y deberian ser 1».
Su pantallazo lo explica: en el recuadro «Envío» el portal ya no dice «Facturas
completas», sino **«Facturas para enviar»**. También cambió la ayuda: antes el botón se
habilitaba cuando «al menos una factura está completa», y ahora cuando «trae su XML». El
robot buscaba el letrero viejo, no encontraba el número y esperaba los 2 minutos de tope
en cada factura. No se mandó nada mal: las que quedaron en REVISAR por esto están bien
por fuera, y el robot las vuelve a mandar en la corrida siguiente.
- El arreglo: el robot lee los dos letreros. Si el portal lo cambia otra vez, ya no dice
  «None»: dice que no ve el número de «Facturas para enviar» y que manden la foto.
- Se le pasó primero ese arreglo solo (en su propio commit), con el piloto en una ventana
  antes de abrir las otras 3: si cambió algo más en el resumen del envío, se ve en el
  piloto.

**La v6: lo que el robot arregla solo (CO-39).** Yesid, ese mismo día: «necesito que el
robot me mire esa por tipificacvion y demas y me las renombre me las deje listas para
enviar». Lo que salió en REVISAR esa mañana, y lo que hace ahora la v6:
- **El prefijo con las letras en otro orden** (`OFP_900006037_HUS592855.pdf`,
  `PED_900006037_HUS601345.pdf`, `PED_90000603_HUS601343.pdf`) se corrige: OPF, PDE y el
  NIT completo. En la lista del portal no hay dos prefijos con las mismas letras, y hay una
  prueba que lo comprueba.
- **`TAB_900006037_HUS592253.PDF`** no se cambia: con una letra distinta no se sabe si es
  TAP. Queda en REVISAR hasta que Yesid diga (P-319).
- **El PDF que es la factura y no se llama FEV_** pasa a `FEV_900006037_HUSnnn.pdf`.
  Salieron estos casos:
  - `HUS601282.pdf` y `HUS597577.pdf`, sin FEV_;
  - `fv09000060370002600635276.pdf`, en la HUS601641: es el nombre que le pone la DIAN;
  - `HUS599093.pdf` en la carpeta HUS599053, `HUS594869.pdf` en la HUS594896 y
    `HUS59721.pdf` en la HUS594721.

  Solo pasa si por dentro trae el número de esa factura y el CUFE (o «factura electrónica
  de venta»), y no dice «nota crédito» ni «nota débito». Si por dentro es otra factura, lo
  dice; si está escaneado, sigue en REVISAR y dice por qué.
- **El XML, el RIPS y el CUV con otro nombre.** El `ad0900….xml` de la DIAN, el
  `ResultadosMSPS_HUSnnn_…_CUV.json` del Ministerio y el `HUSnnn_RIPS.json` se reconocen
  por dentro. Varias facturas de la mañana decían «falta el XML» junto al PDF con el
  número cambiado; si su XML tiene el mismo error en el nombre, ahora se encuentra.
- **El CUV en PDF** (`CUV_900006037_HUS600120.pdf`): si está el JSON, el PDF se quita.
- **Lo que de verdad falta no se inventa.** Las 15 de LILIANA `ENV-241076`, sin RIPS ni
  CUV, y las de SOFIA sin CUV siguen en REVISAR si los archivos no están en ninguna
  parte con otro nombre.

**Lo que no se ha comprobado con un caso real (mandamiento 12).** Las pruebas usan PDF
armados con el texto «FACTURA ELECTRONICA DE VENTA No. HUSnnn» y «CUFE». No se ha visto
cómo sale el texto de una factura real del HUS. Si el número sale partido o el CUFE
no sale, la v6 no la tipifica y la deja en REVISAR, como antes: el error posible es no
arreglarla, nunca tipificar mal.

**El piloto que paró en la sexta (08:48).** Yesid: «se quedo y no envio mas». El robot no
estaba pegado. El piloto dejaba pasar hasta 5 facturas que no se mandaban, y paraba en la
sexta. Esa mañana, en la ventana 1:
- 5 de las 6 primeras traían «Avisos de soportes». Al darle «Enviar paquete», el portal
  decía que faltaba el DQX (descripción quirúrgica) en HUS589652 y HUS590762, el PDX
  (resultado de apoyo diagnóstico) en HUS595546 y HUS590776, y el HAU (hoja de urgencias)
  en HUS600017.
- La otra, HUS590747, tiene un PDE que habla de la HUS590774.

Por la regla de Yesid del 10-12 (CO-38), ninguna de esas se manda, así que no había nada
que cuidar con el tope. Ahora el piloto sigue hasta la primera que el portal reciba, y
cada 10 sin mandar avisa que sigue buscando. Lo propuso Claude, como arreglo del robot:
no cambia ninguna regla de Yesid. Queda por ver si el portal empezó a exigir esos
soportes en más facturas que el 10-12. Eso lo dirá el `INCONSISTENCIAS` o el registro de
la primera corrida completa.

**La revisión de la v6 contra la corrida real (09:30).** Antes de guardarla en GitHub se
revisó la v6 entera. Se revisaron cinco cosas:
- los renombres en `\\prime`;
- lo que lee por dentro;
- que nada tumbe la corrida;
- lo que quedó en REVISAR esa mañana;
- las pruebas.

Lo que salió:
- **Los renombres están bien.** Nunca pisan un archivo, aguantan el cambio de solo
  mayúsculas, lo quitado se copia entero antes de borrarlo, y la opción 8 lo devuelve
  todo.
- **Dos facturas que la v6 debía dejar listas y no dejó.** La HUS599053
  (`HUS599093.pdf`) y la HUS601641 (`fv0900….pdf` de la DIAN) ya tenían su `FEV_`. La
  v6 solo miraba por dentro el PDF de más cuando la factura no tenía `FEV_`; con `FEV_`,
  solo quitaba la copia idéntica byte a byte. Por eso quedaban en REVISAR sin pista.
  Ahora, si los dos son esa factura por dentro, el de más se quita (reversible). Si no,
  REVISAR dice por qué. La prueba de la v6 con la HUS599093 armaba la carpeta sin
  `FEV_`, y por eso no lo vio: la carpeta real sí la tenía.
- **Cuatro cosas que la v6 podía tomar por la factura, o por sus archivos, sin serlo:**
  - el RIPS o el CUV de una nota crédito (traen `numFactura`, más `tipoNota` y
    `numNota`);
  - un XML que no es la factura, como el acuse ApplicationResponse de la DIAN o el
    AttachedDocument de una nota, que nombran la factura en un `<ID>`;
  - un PDF que nombra varias facturas;
  - el CUV del Ministerio impreso.

  Ninguna se vio en la corrida real. Ahora quedan en REVISAR con su porqué.

Hay 13 pruebas nuevas, y 12 fallan con la v6 de antes de la revisión. La que pasa con las
dos es la que comprueba que el XML de la DIAN y el Invoice sí se siguen aceptando.

**El letrero nuevo ya se vio en el portal real.** En la corrida de las 08:45, el robot
leyó «Facturas para enviar» y llegó hasta «Enviar paquete», que es donde salieron los
avisos de soportes. El robot solo le da a ese botón si el número del letrero cuadra; antes
del arreglo, se quedaba en «Cargar paquete». Falta ver una factura radicada con el
letrero nuevo: esa mañana, el piloto no llegó a mandar ninguna.

El PR de la rama (v1 a v5) se fusionó a las 08:20, antes de que subiera el arreglo del
letrero. El letrero, la v6 y el piloto van en el PR #1508, en borrador, desde una rama nueva
sobre `motor-glosas`: `claude/radicar-coosalud-179699834026908`. La rama de ayer no se
pudo reescribir. Mientras tanto, la copia de `C:\motor-glosas\repo` es la v5, que no lee
el letrero nuevo. Por eso el robot se sigue corriendo desde la carpeta de D:.

Yesid fusionó el PR #1508 el 11-12 a las 11:16. Cuando el autodespliegue lo baje (o con
`autodeploy_motor_local.cmd YA`), el robot se corre desde
`C:\motor-glosas\repo\tools\RADICAR_COOSALUD.cmd`, con la sesión normal. El registro, las
fotos y el perfil del navegador siguen en la carpeta de D: (CO-35): el robot los busca ahí
aunque se corra desde el repositorio.

#### 11-12-2026, tarde — la corrida leída: el Excel de los archivos malos por dentro

Yesid subió el ZIP de la corrida: los 4 registros, las 4 `CORRECCIONES_EN_PRIME`, 14
«Mis facturas» y su robot. Pidió: «sacame el excel de los errores delos archivos interns
vienen mal solo que sea de lo que esta mal por que su archivo en su interior este mal nada
de tipificaciones ya que eso lo arregla el bot». Después: «y los otros 400 casos por
revisar de que son?».

**Lo que dicen los registros** (del 10-12 a las 13:34 al 11-12 a las 09:48; el último
renglón de cada factura):
- 4.458 facturas: 4.030 RADICADA y 428 en REVISAR.
- En «Mis facturas» de las 09:27 hay 4.018. De ellas, 22 las devolvió COOSALUD: 21 por
  DE1601 (el usuario no estaba afiliado en la fecha) y 1 por DE5601 (se presentó
  después de los 22 días hábiles). Ninguna se devolvió por un archivo.

**Las 428 en REVISAR, por qué:**
- **63 con un archivo malo por dentro (67 archivos).** Son las del Excel
  `ERRORES_INTERNOS_COOSALUD_11122026.xlsx` (RESUMEN, TODAS y una hoja por gestora):
  - 48 PDE o HEV que nombran otra factura;
  - 8 PDE con el número de su propia factura mal escrito: le sobra o le falta una cifra;
  - 2 PDE cruzados entre la HUS589490 y la HUS589491;
  - 5 FEV que son la factura de otra;
  - 4 CUV que dicen que el Ministerio no validó el RIPS.

  Ojo: 32 de esos PDE son de facturas nuevas (HUS606xxx, carpetas ENV-241580 a
  ENV-241596) y nombran una factura anterior (HUS585908 a HUS587469). De esas
  anteriores, el robot ya radicó 16. Puede ser el mismo trámite para las dos facturas:
  eso lo decide Yesid.
- **337 con aviso del portal: falta un soporte que el portal exige.** DQX en 167, PDX en
  127, HAU en 63, HEV en 33 y HAM en 3; una factura puede pedir dos. En las 337, ese
  soporte no estaba entre los archivos que se subieron.
- **19 sin el RIPS, el XML o el CUV**, que no aparecieron ni con otro nombre.
- **8 con un nombre que el robot no se atrevió a arreglar:**
  - `TAB_` (P-319) y `PD_`;
  - los tres soportes de la HUS595401, con el número HUS565401;
  - cinco PDF de más en carpetas que ya tienen su `FEV_`: HUS594896, HUS597051,
    HUS599053, HUS595109 y HUS601641.

  Esos cinco son el caso que arregla la revisión de la v6 (09:30). El robot del ZIP era
  el primer v6 (d8e78b40, 180.740 bytes). El revisado (183.905) entró con la fusión del
  PR #1508.
- **1, la HUS600428:** el robot de antes del arreglo no leyó el contador del portal. No
  es de archivos.

La HUS589652 ya no tiene el XML de otra factura: el 11-12 llegó hasta los avisos (le
falta el DQX).

**Lo que arregló el robot en `\\prime`:** 1.722 cambios en 1.253 facturas.
- El 10-12, con la v5: 834 copias sin tipificar quitadas, 648 extensiones, 20 NIT, 1
  con la extensión y el NIT, y 17 nombres con separadores.
- El 11-12, con la v6:
  - 68 XML y 65 CUV que tenían otro nombre, reconocidos por dentro;
  - 2 FEV tipificadas por dentro;
  - 3 prefijos con las letras en otro orden;
  - 1 CUV en PDF quitado;
  - 19 copias, 43 extensiones y 1 nombre con separadores.

Caso real (mandamiento 12): la HUS601282 (`HUS601282.pdf`, tipificada FEV por dentro) y
la HUS592855 (OFP → OPF) se radicaron después del arreglo. Con eso se comprobó que la
factura real del HUS trae el número y el CUFE como los lee la v6.

El Excel salió de un script de un solo uso, hecho en el chat y fuera del repositorio. Lee
los registros, no las carpetas: lo que el equipo corrigió después de las 09:48 del 11-12
no se ve ahí.

**Después, todo en un solo Excel (CO-40).** Yesid pidió «pasame el inofrme con esas que
no tienen el soporte y el sistemea lo pide». Claude armó un Excel y un Word con el
membrete, y él corrigió: «no en word saca el informe de todos estos errores en excel». El
Word no se entregó. Se entregó `REVISAR_COOSALUD_11122026.xlsx`, que reemplaza al de los
archivos malos por dentro (ese quedó como su hoja ARCHIVO MALO):
- RESUMEN: el tipo de error por gestora. KARIN tiene 93, LILIANA 171 y SOFIA 164, que
  suman las 428. También van las 22 devueltas;
- TODAS (una fila por factura) y una hoja por gestora, con «Qué hacer» y el enlace a la
  carpeta del ENV;
- una hoja por tipo de error:
  - ARCHIVO MALO (67 archivos);
  - FALTA SOPORTE (337), con una columna por soporte y el enlace a la foto del aviso;
  - FALTA RIPS-XML-CUV (19);
  - NOMBRES Y OTROS (9);
- DEVUELTAS: las 22 del portal, con el código, el motivo, la fecha y el plazo para
  responder que da el portal.

Se comprobó contra los archivos del ZIP, sin el script que lo armó:
- las 428 son las mismas del registro, y las de cada hoja de tipo son las de TODAS;
- en ninguna de las 337 se subió el soporte que pide el aviso;
- las 22 devueltas son las de «Mis facturas», y ninguna está en REVISAR.

De paso se encontró que la decisión MC-25 (el acta de conciliación va en el Excel de
actas, no en Word) ya no estaba en `docs/DECISIONES_DEL_AUDITOR.md`. La había borrado la
fusión `101c11d6` del 30-11, aunque la habilidad `oficios-sinac` la sigue citando. Se
repuso tal como se escribió el 27-11. Esa fusión quitó otros 12 renglones, y se
revisaron uno por uno. Siguen en el registro, pero con otro número (MG-26 es MG-30 y
P-255 es P-275), con otra ruta (`docs/historico/`) o reemplazados por algo más nuevo (lo
de GENESIS del 25-11). Solo se había perdido la MC-25.

**Lo interno lo arregla el equipo (CO-41).** Con el Excel en la mano, Yesid dijo: «todos
los errores que ya sean cosas internas elequipo las pide y lasarregla y volvemos a
cargarlas». Con eso se cerraron P-320 (los 32 PDE que nombran una factura anterior) y
P-321 (los 8 PDE con el número mal escrito): no se mandan así ni con una lista de PDF
autorizados. El equipo consigue el documento bueno, y la factura se vuelve a cargar.

Para volver a cargarlas, el robot no necesita ningún cambio. Se revisó en el código
(`resumen_local` y `procesar_paquete`): toda factura que quedó en REVISAR se vuelve a
mirar en cada corrida. Si quedó bien, sale; si no, vuelve a REVISAR con el motivo. Se
puede correr sobre COOSALUD completo o sobre la carpeta de una gestora o de un ENV.

Lo que cuesta volver a probar una que sigue mal se midió en los 4 registros del ZIP:
- una con aviso del portal tarda 16 segundos (la mitad de los intentos tardó entre 11 y
  32 s);
- una con un archivo malo por dentro tarda 1 segundo, porque se ve antes de subir nada.

En la corrida del 10 y 11-12, 235 de las 339 que tuvieron aviso se probaron más de una
vez, siempre con el mismo aviso. Si se vuelve a correr con las 337 sin arreglar, con el
promedio (21 s) son unas 2 horas de ventana, o unos 30 minutos con 4 ventanas. Primero se
le dijo a Yesid 22 minutos, con la mediana, y se corrigió al pasarle los comandos.

**Los comandos para volver a cargarlas.** Yesid: «pasame los comandos para corrr
nuevamente el bot para que radique lo que ya estan corrigiendo». Se le pasaron, desde
`C:\motor-glosas\repo` y en sesión normal:
- comprobar el tamaño del robot, o correr el autodespliegue con `YA`. Se le dijo que
  debía pesar 183.905 bytes, y en el PC son 188.237 (ver abajo);
- cerrar las ventanas del robot que sigan abiertas, también las de la copia vieja de D:;
- abrir la ventana 1 con la opción 3, que hace el piloto, y las ventanas 2, 3 y 4 después
  de que la 1 diga «PILOTO BIEN»;
- al terminar, correr la opción 6 y `lista_revisar_coosalud.py`, que da la lista de lo que
  falta.

Si todas están arregladas, son unos 40 minutos con 4 ventanas: una radicada tarda 22 s en
promedio. A eso se suma el arranque.

Yesid midió el robot y le salió 188.237 bytes, antes y después del `YA`. Está bien: es el
revisado (`d6a6aa35`). Claude le había dicho 183.905, que es lo que pesa en GitHub, y se
equivocó. En el PC, Git le pone a cada renglón el fin de renglón de Windows, que lleva un
carácter más. El robot tiene 4.332 renglones: 183.905 + 4.332 = 188.237. Las copias que
se pasan por el chat no cambian: la de D: que vino en el ZIP pesaba 180.740, lo mismo que
el primer v6 en GitHub.

Para la próxima: un `.py` de `C:\motor-glosas\repo` pesa lo de GitHub más un byte por
renglón. `.gitattributes` solo fija el fin de renglón de Windows para los `.cmd`, `.bat` y
`.ps1`, y a los `.py` se lo pone Git en el PC.

#### 11-12-2026, tarde — v7: todo en un solo comando, y no para hasta que no queda nada

Yesid: «ayudame a mejorar ese bot y que hago todos esos paso en un solo comando o algo
que permita que vaya mas rapido pero con un buen trabajo», y «que no se detenga [...]
si salen errores pues sigue a la otra pero apenas ternima vuelva otra vez a leer todo
hasta que ya todo salga okay». Quedó anotado como CO-42.

**Lo que hace ahora.** Un doble clic en `tools\RADICAR_COOSALUD_TODO.cmd` (o la opción 0
del menú), en sesión normal:
1. corrige las carpetas en `\\prime` (lo de la opción 7);
2. hace el piloto de 1 factura y pregunta S o N (G-31);
3. si son más de 30 facturas, abre las otras ventanas (una por cada 30, hasta 4), de a
   una: abre la siguiente cuando Yesid ya entró al portal en la anterior. Cada una entra
   con la clave y el código del correo que escribe él (CO-34), trabaja sus carpetas ENV
   y se cierra sola al terminar;
4. si una factura falla, sigue con la otra. Al final de cada vuelta copia los acuses a su
   ENV (opción 6), deja la lista REVISAR en Excel para el equipo (CO-40) y un ZIP,
   `CORRIDA_COOSALUD.zip`, en la carpeta de salida, para mandárselo a Claude;
5. vuelve a leer todas las carpetas a los 2 minutos (5 si no avanzó nada): manda lo que
   el equipo corrigió y repite lo que falló. Para cuando no queda nada por enviar, ni
   acuses por bajar, ni carpetas por corregir («TODO LISTO»), o con Ctrl+C.

**Lo que no se manda no se repite mientras su carpeta siga igual.** El 11-12 hubo 574
intentos con «Avisos de soportes», de unos 20 segundos cada uno, siempre con el mismo
aviso. Ahora, cuando una factura no se manda por un problema de su carpeta (el aviso o
un archivo de otra factura), el robot anota la huella de la carpeta en
`HUELLAS_DE_REVISAR.csv`: el nombre, el tamaño y la fecha de cada archivo de la carpeta
de la factura y de los que se suben (el XML, el RIPS y el CUV de la carpeta RIPS). En la
corrida siguiente, si la huella es la misma, no la intenta; en cuanto el equipo pone,
quita, cambia o renombra un archivo, va sola. Las de los avisos de antes de la v7, que
no tienen huella, cuentan igual si se subieron los mismos archivos y ninguno se puso o
cambió después. En la lista REVISAR salen con «La carpeta sigue igual que el …». Para
intentarlas igual: `--reintentar-revisar`. Esto lo propuso Claude (P-322), y lo de antes
en LO QUE SIGUE queda hecho: el riesgo que se anotó ahí (que el equipo arregle el RIPS y
no el soporte) no pasa, porque la huella también mira el RIPS, el XML y el CUV.

**Un error que se arregló antes de entregarlo.** En la primera versión, desde la vuelta 2
las rechazadas por el portal no se volvían a leer, y se salían de la lista REVISAR. Ahora
solo se dejan de leer las que ya tienen su acuse.

**Probado** con la réplica del portal y navegadores de verdad (sin portal real):
- la que tuvo avisos no se intenta en la corrida siguiente (ni se abre el portal); con
  `--reintentar-revisar` sí, y cuando el equipo pone el soporte, se radica;
- modo TODO en una ventana: la vuelta 1 radica la lista y deja una sin CUV y otra con
  avisos; entre vueltas «el equipo» las corrige, y el robot las manda en la 2 y en la 3,
  sin intentar en la 2 la que seguía igual. Termina con «TODO LISTO»;
- modo TODO en dos ventanas, con otro robot de verdad en la segunda (otro proceso, como
  en el PC): la 1 hace el piloto, abre la 2 y la espera; la 2 manda lo de su ENV sin
  otro piloto; ninguna factura va dos veces, y la rechazada sale en la lista REVISAR.

**Yesid lo aprobó.** Lo que eligió Claude para el modo TODO (una ventana por cada 30
facturas, las esperas de 2 y 5 minutos, el ZIP en la carpeta de salida y no repetir la
que sigue igual): «si me sirve asi» (11-12-2026). P-322 queda resuelta en CO-42.

**Cuándo fusionar.** Yesid preguntó «lo fusiono?» mientras corría la verificación. Se le
dijo que no todavía: primero la verificación en VERDE, y que termine la corrida del robot
que tenga abierta. El autodespliegue solo espera a la gente que está usando la página
del motor (`/sistema/ocupacion`), no a los robots: a los 5 minutos de fusionar cambia los
archivos del robot, y un `.cmd` que Windows está leyendo puede fallar si le cambian el
archivo por debajo.

**Se fusionó a las 17:11, y la verificación salió en ROJO por una prueba.** Yesid: «pero
necesito rapido». Fusionó el PR #1514 a las 17:11, con la verificación al 61 %. GitHub no
corrió sus revisiones (por lo del pago de la cuenta), y así el autodespliegue lo aplica
igual. La verificación terminó a los 22 minutos, en ROJO por una sola prueba de 40.132:
`test_cada_cmd_y_bat_tiene_pausa`, porque `RADICAR_COOSALUD_TODO.cmd` no tenía su propia
pausa. Eso no cambiaba lo que Yesid iba a correr: ese archivo solo llama a
`RADICAR_COOSALUD.cmd`, y ese sí espera antes de cerrarse. Lo que quedaba sin cubrir era
el caso en que `RADICAR_COOSALUD.cmd` no estuviera junto a él: la ventana se cerraba sin
decir nada. Ahora lo dice y espera. Antes de entregar se habían corrido tres pruebas de
los `.cmd`, y esa no estaba entre ellas. Con un `.cmd` nuevo se corren todas las que
revisan los bots de Windows (`tests/test_tools/test_los_bots_*.py` y las demás de la
lista del CHANGELOG).

#### 14-12-2026, mañana — el informe de todos los errores, y cada acuse solo en su ENV (v8)

Yesid pidió dos cosas. La primera: «sacame el informe de todos los errores que se tuvieron
desde un inicio todo esos errores de tipificacion, todo desde que empezamos con eso». La
segunda: «necesito organizar los "[…]\COOSALUD\DESCARGAS DE ACUSE" en sus respectivas
carpetas como se habia acordado, dejandolos solo asi». De ejemplo mandó
`KARIN\ENV-239688-`, con sus dos acuses, IMG y RIPS. Lo del informe quedó al final de
CO-40, y lo de los acuses como CO-43.

**El informe de errores, en Excel (CO-40).** Sale de lo que el robot dejó en la carpeta de
salida. Yesid lo mandó en `ERRORES_COOSALUD_PARA_CLAUDE.zip`:
- los 8 registros (`REGISTRO_RADICACION*.csv`);
- las correcciones en `\\prime` (`CORRECCIONES_EN_PRIME*.csv`);
- el Excel de «Mis facturas» del 12-12 a las 11:37.

Los registros van del 10-12 a las 12:35 al 11-12 a las 17:25: 12.502 renglones, de 4.638
facturas. Se le entregó en el chat `INFORME_ERRORES_COOSALUD_14122026.xlsx`, con cinco
hojas:
- RESUMEN;
- ERRORES: 4.021 filas, una por cada error de cada factura, con qué hacer;
- TIPIFICACIÓN: los 1.942 nombres que el robot arregló solo;
- DEVUELTAS: 23;
- SIN RADICAR AL CORTE: 439.

Lo que mostró:
- 1.813 facturas tuvieron algún error. En 1.349 ya está todo resuelto, y 464 tienen algo
  pendiente.
- Por grupo, en facturas, con las que siguen sin resolver entre paréntesis:

  | Grupo | Facturas | Sin resolver |
  |---|---|---|
  | Tipificación | 1.482 | 90 |
  | Falta el XML, el RIPS o el CUV | 163 | 54 |
  | Archivo que por dentro es de otra factura | 117 | 71 |
  | CUV rechazado por el Ministerio | 4 | 1 |
  | Soporte que pide el portal | 359 | 351 |
  | El portal o el robot | 29 | 20 |
  | Acuse | 4 | 2 |
  | Devueltas por COOSALUD | 23 | 23 |

  De las devueltas, 22 son DE1601 (no afiliado) y 1 es DE5601 (fuera del plazo).
- En la tipificación, lo que más salió:
  - la copia de la factura con solo el número: 860, y el robot las quitó todas a
    `QUITADOS_DE_PRIME`;
  - PDF sin tipificar: 563, de las que 80 siguen sin resolver;
  - `.PDF` en mayúscula: 540;
  - XML con otro nombre: 153;
  - RIPS o CUV con otro nombre: 150.
- Sin radicar al corte quedaron 439: LILIANA 183, SOFIA 157 y KARIN 99.
- Ningún mensaje del registro quedó sin clasificar.
- Se comprobó aparte, con los archivos tal como llegaron y sin pasar por el programa:
  - de las 4.638 facturas, la última vez quedaron 4.199 RADICADA y 439 en REVISAR;
  - «Mis facturas» trae 4.201: 4.178 pendientes de auditoría y 23 devueltas;
  - los 1.942 renglones de TIPIFICACIÓN son los de las correcciones (498 + 598 + 479 +
    367).
- Lo que se haya corregido o radicado después del corte no sale. Para tenerlo al día, se
  vuelve a sacar con el programa nuevo (abajo).

**Los acuses, cada uno solo en su ENV (CO-43).** La v8 todavía no estaba fusionada. Por eso
se le dieron a Yesid cuatro bloques de PowerShell, para correr en sesión normal:
- el 1 deja el programa `mover_acuses_al_env.py` en la carpeta de salida de D: y revisa
  sin cambiar nada;
- el 2 pasa los acuses;
- el 3 deshace;
- el 4 junta en un ZIP lo que hay que mandarle a Claude.

Corrió el 1 y el 2 a las 08:44:
- los 4.199 acuses de DESCARGAS ya estaban iguales en su ENV, con la misma huella SHA-256,
  porque la v7 los había copiado. Se quitaron de DESCARGAS, y el respaldo quedó en
  `D:\USUARIO CARTERA\Documents\RADICACION COOSALUD 10-12-2026\ACUSES_QUITADOS_DE_DESCARGAS_14122026_084422`;
- en DESCARGAS quedó un solo archivo, `Thumbs.db`. No es un acuse: Windows lo hace para
  mostrar las miniaturas;
- lo hecho quedó en `MOVER_ACUSES_14122026_084422.csv`, en la misma carpeta de salida.
  Para deshacer, se corre el bloque 3: llama al mismo programa con `--deshacer` y esa
  lista.

Ese programa no va al repositorio: lo mismo lo hace ahora la v8 del robot.

**La v8 del robot: el acuse pasa a su ENV.** La opción 6 (ORGANIZAR ACUSES), y el modo TODO
al final de cada vuelta, ya no copian el acuse: lo pasan a su ENV, y sale de DESCARGAS. Si
en el ENV ya está igual, el de DESCARGAS va a `ACUSES_QUITADOS_DE_DESCARGAS`, en la
carpeta de salida. En DESCARGAS solo se queda lo que hay que revisar:
- si en el ENV hay otro acuse distinto;
- si la factura no tiene carpeta;
- si la factura está en dos ENV y el registro no dice cuál.

Nunca pisa un archivo. Si el servidor no deja mover, copia, compara la huella y solo
entonces quita el de DESCARGAS. Si no lo puede quitar, lo dice. Probado con carpetas de
prueba, incluidos el servidor que no deja renombrar y el archivo que no se deja borrar. En
`\\prime` no se ha probado: lo dirá la próxima corrida.

**El programa del informe.** `tools/informe_errores_coosalud.py` saca el mismo Excel de la
carpeta de salida del robot. Solo lee: no toca `\\prime` ni el portal. Corrido aquí con el
ZIP de Yesid, da lo mismo que el Excel entregado: las 4 hojas de datos, igual renglón por
renglón; en el RESUMEN, los mismos renglones, aunque los que empatan pueden salir en otro
orden. En el PC, cuando se fusione, en sesión normal y sin administrador:
`cd C:\motor-glosas\repo` y luego `py -3 tools\informe_errores_coosalud.py`. Deja
`INFORME_ERRORES_COOSALUD_<ddmmaaaa>.xlsx` en
`D:\USUARIO CARTERA\Documents\RADICACION COOSALUD 10-12-2026`.

**La verificación salió en ROJO por una prueba de la papelera, que no era de este
cambio.** Fue la prueba que comprueba que la lista de la papelera trae el motivo, la hora
de Bogotá y quién borró. Ponía como fecha de borrado el 12-11-2026, fija, y la papelera
muestra solo lo de los últimos 30 días, contados desde hoy. El 12-12-2026 a las 18:05
(hora UTC) la fecha quedó por fuera y la prueba empezó a fallar sola, con cualquier
cambio. También falla en la rama principal sin este cambio. Desde ese momento, cualquier
verificación completa, la de cualquier chat o la de OpenCode, sale en ROJO hasta que se
fusione el arreglo. Se arregló la prueba, no la papelera: para la papelera, «hoy» queda
fijo en el día siguiente al borrado, y la prueba comprueba lo mismo de antes.

En la segunda corrida, ya con ese arreglo, falló otra prueba que tampoco era de este
cambio: una del robot de Mutual Ser, que en la primera corrida había pasado. Sola pasó 8
de 8 veces, y con la máquina cargada también 8 de 8: falla de vez en cuando, sin que
cambie el código. No se tocó ese robot, que trabaja en el portal real, ni se apagó la
prueba. A Yesid se le dejó la tarea aparte «Arreglar la prueba inestable del robot de
Mutual Ser», con la evidencia. La tercera corrida salió en VERDE.

#### PENDIENTE
- **Yesid:**
  - correr `C:\motor-glosas\repo\tools\RADICAR_COOSALUD_TODO.cmd`, en sesión normal, y
    mandar a Claude el `CORRIDA_COOSALUD.zip` que deja en la carpeta de salida. La v7
    (PR #1514, 11-12 a las 17:11) y el arreglo del lanzador (PR #1516, 14-12 a las 08:10)
    ya están fusionados, y el autodespliegue los aplica solo;
  - correr el robot revisado desde `C:\motor-glosas\repo\tools\RADICAR_COOSALUD.cmd`,
    con el piloto. El PC ya lo tiene: pesa 188.237 bytes, medido el 11-12. El de la
    carpeta de D: es el primer v6 (180.740), y por eso no arregló los cinco PDF de más en
    carpetas con `FEV_` (HUS594896, HUS597051, HUS599053, HUS595109 y HUS601641);
  - pasarle al equipo el Excel `INFORME_ERRORES_COOSALUD_14122026.xlsx`, que reemplaza al
    `REVISAR_COOSALUD_11122026.xlsx` de las 428. Ahí están las 439 sin radicar al corte
    (hoja SIN RADICAR AL CORTE) y, en la hoja ERRORES, qué hacer con cada una. El equipo
    pide y arregla lo suyo (CO-41). Cuando terminen, se vuelve a correr el robot con la
    opción 3, sobre COOSALUD o sobre la carpeta de la gestora;
  - decidir la respuesta a COOSALUD de las 23 devueltas (hoja DEVUELTAS): 22 por no
    afiliado (DE1601) y 1 por fuera del plazo (DE5601), cada una con su plazo;
  - fusionar el PR #1523 de la v8, que tiene la verificación en VERDE desde el 14-12. Se
    fusiona sin ninguna ventana del robot corriendo. De ahí en adelante, el robot pasa los
    acuses a su ENV en vez de copiarlos;
  - decir cuándo se puede borrar el respaldo
    `ACUSES_QUITADOS_DE_DESCARGAS_14122026_084422` de D: (4.199 copias, iguales a las que
    están en cada ENV). Mientras exista, el bloque 3 puede deshacer;
  - decir qué tipo es `TAB_` (P-319);
  - pasarle al equipo el informe de las 16:45 (26 facturas). El informe nuevo, con las dos
    salidas de «Qué hacer», ya está en `C:\motor-glosas\repo\tools`
    (`informe_otra_factura_coosalud.py`);
  - decir si el informe de errores va en Excel para cualquier robot, y no solo para el
    de COOSALUD (CO-40 lo deja como propuesta de Claude);
  - que una persona mire la HUS603303 (su FEV se llama HUS603288) y la HUS602989;
  - decidir qué se hace con las facturas que ya se mandaron con el archivo de otra
    factura; en el informe salen como «Ya se mandó». En el de las 16:45 no salió
    ninguna;
  - mandar el `INCONSISTENCIAS_*.csv` y el resumen de la primera noche;
  - decir qué quieren decir «V» y «OK-C» (P-318);
  - decidir qué se hace con las 9 radicadas de la carpeta «sacar del envio». Se le
    ofreció un oficio para COOSALUD;
  - que el equipo mire la HUS592327, que está en dos carpetas (`SOFIA\ENV-240566` y
    `KARIN\ENV-240388-`, ya radicada);
  - del frente anterior (los PDF sin tipificar, en el archivo de bitácora de las
    10:26): el PASO 2 completo y la LISTA.
- **Claude:**
  - la tarjeta del robot en la página Robots del motor (CO-32);
  - encontrar por qué la prueba del robot de Mutual Ser
    (`test_si_el_portal_no_confirma_el_envio_no_se_da_por_enviada`) falla de vez en cuando
    en la verificación completa, y arreglarlo sin saltar la prueba. Quedó como tarea
    sugerida el 14-12.
- **Sin probar todavía:**
  - la revisión de la v6 (la del PR #1508) contra las carpetas reales: hasta el ZIP del
    11-12, corría el primer v6. El primer v6 ya tipificó por dentro dos facturas reales, y una se
    radicó (HUS601282). Si una factura impresa del HUS trae «Código Único de Validación»
    o el número de otra factura, la revisión la deja en REVISAR («parece el CUV»,
    «nombra también otras facturas»): el error posible es no arreglarla, no mandar algo
    equivocado. Si sale así, se ajusta con ese texto real;
  - una factura radicada con el letrero nuevo. El robot ya lee el número (08:45), pero
    falta ver si cambió algo más en el resumen que sale después de mandar. El piloto lo
    dice;
  - que la sesión del portal dure toda la noche;
  - el candado de las ventanas en Windows: que no deje abrir dos con el mismo número;
  - el informe con `--pdfs` (todos los PDF de las ya mandadas). Sin `--pdfs` ya corrió
    contra las carpetas reales: el de las 16:45;
  - el modo TODO en el PC: las ventanas nuevas de Windows (en las pruebas se abren sin
    ventana), y que la sesión del portal siga viva entre vueltas;
  - la v8 en `\\prime`: que el acuse pase de DESCARGAS a su ENV renombrándolo dentro del
    mismo servidor, y que el de respaldo vaya a D: (copia, compara y quita);
  - `tools/informe_errores_coosalud.py` en el PC. Aquí corrió con el ZIP real.

#### LO QUE SIGUE
- Si se vuelve a pedir el Excel de las REVISAR (en Excel, no en Word: CO-40), meter sus
  hojas en `lista_revisar_coosalud.py`, que mira las carpetas como están y no solo el
  registro: las de cada tipo de error y las DEVUELTAS de «Mis facturas».
- En el informe de las 16:45 no salió nada que no fuera de otra factura (por ejemplo, un
  número de otra cosa dentro de un PDF). Mirarlo otra vez en el próximo.
- Con la salida del robot en el PC, revisar las facturas de carpetas con nota que
  quedaron retenidas.
- Reportar las carpetas de factura con texto de más en el nombre (`HUS123 algo`). Hoy el
  robot no las ve, y nadie se entera.
- Con el primer `INCONSISTENCIAS_*.csv` real, ver qué avisos salen más. Si alguno se
  puede corregir solo, se agrega.
- Con el primer ZIP del modo TODO (`CORRIDA_COOSALUD.zip`), ver cuántas vueltas dio,
  cuánto tardó cada una y cuántas facturas quedaron «con la carpeta igual».
- Con ese mismo ZIP, sacar el informe de errores al día con
  `tools/informe_errores_coosalud.py` y ver cuántas de las 439 se radicaron. Revisar
  también el `ORGANIZAR_ACUSES_*.csv`: lo que quedó en DESCARGAS para revisar, y por qué.

#### CHANGELOG
**Primera versión (mañana del 10-12):**
- `tools/radicar_coosalud_portal.py` (nuevo). Solo ASCII, para que la consola de
  Windows no lo dañe. Hace:
  - el paquete de cada factura, con la clasificación de los PDF y la búsqueda del
    XML, el RIPS y el CUV en la carpeta de la factura, en RIPS, en el ENV y en IMG;
  - la búsqueda previa en «Mis facturas»;
  - el cargue, el envío, la espera del resultado y la descarga del acuse;
  - el registro CSV, reanudable y con varias ventanas;
  - `limpiar_descargas_del_perfil()` y la reapertura del navegador;
  - `organizar_acuses()`;
  - el código de salida 10 para «Salir».
- `tools/RADICAR_COOSALUD.cmd` (nuevo, CRLF). Instala Python, playwright y
  Chromium sin administrador; si Chromium no baja, el robot usa Edge.
- `tools/LEEME_radicar_coosalud.txt` (nuevo).
- `tests/test_tools/replica_portal_coosalud.py` (nuevo). Réplica del portal;
  `arrancar()` la sube en un hilo para las pruebas.
- `tests/test_tools/test_radicar_coosalud_portal.py` (nuevo), con 43 pruebas.
  Una corre con un navegador de verdad contra la réplica y tarda unos 50 s:
  simulacro, piloto con el mismo perfil, segunda corrida y organizar. Falla con
  el código de antes, sin la limpieza del perfil.
- Dos textos viejos corregidos después del primer ZIP: la opción 3 del menú y el aviso
  de un acuse que no se puede guardar decían «la carpeta del ENV», y el acuse va a
  DESCARGAS DE ACUSE.
- `docs/DECISIONES_DEL_AUDITOR.md`: sección 2.7, con CO-34 y CO-35. El CO-33 ya lo
  había tomado otro chat («lo que no entra por plano va a mano en DGH»).

**Primeras corridas reales (tarde del 10-12):** el detalle por la dirección del enlace,
el clic directo al botón tapado, el simulacro que no se cae, las copias en minúscula en
`tmp\renombrados`, las huellas SHA-256 del acuse, el Excel de «Mis facturas», la fila
real en la réplica y pypdf y openpyxl en el `.cmd`. 55 pruebas.

**v3 y v4:**
- **`tools/radicar_coosalud_portal.py`:**
  - v3: `ventana_de()`, `tomar_ventana()`, `Registro.refrescar()` y el promedio sin la
    espera del login.
  - v4, notas: `nota_de_carpeta()`, `nota_no_va()`, `retencion()`, `leer_notas()`,
    `guardar_notas()`, `soltar_notas()`, `preguntar_notas()` y `mostrar_notas()`.
  - v4, carpeta que cambió: `carpeta_cambio()`, que corre en `procesar_paquete()`.
  - v4, atasco: `Portal(..., ventana)` con su `tmp` por ventana, `PaqueteNoSalio`,
    `RE_NO_SALIO`, el aviso en `enviar()` y el reintento único en `procesar_paquete()`.
  - Si todo un lote queda en ERROR, cuenta para «tres errores seguidos».
- **`tools/lista_revisar_coosalud.py`** (nuevo): el Excel de REVISAR, que ya muestra las
  retenidas por nota con su «Qué hacer».
- **`tests/test_tools/replica_portal_coosalud.py`:** el botón «Enviar paquete» lee los
  archivos antes de enviar, como el portal real. Si uno se borró, muestra el mismo aviso
  rojo.
- **Pruebas:** 85 del robot y 4 de la lista. Incluyen los nombres reales de las carpetas,
  el SI escrito a mano que no suelta una nota «sacar», la pregunta que se hace una sola
  vez, la carpeta renombrada, el reintento, el `tmp` por ventana y una corrida con
  navegador de verdad.
- **`tools/LEEME_radicar_coosalud.txt`:** la sección v4.
- **`docs/DECISIONES_DEL_AUDITOR.md`:** CO-36, CO-37 y P-318.

**v5:**
- **`tools/radicar_coosalud_portal.py`:**
  - aviso de soportes y envío:
    - `ConAvisos`, `EnvioDudoso`, `RE_AVISOS`, `RE_AYUDA_FIJA`, `lineas_de_aviso()` y
      `atender_dialogo()`;
    - `enviar()` con `_vigilar_red()` y `_esperar_envio()`;
  - nombres y correcciones:
    - `corregir_nombre()` y `armar_factura()` con `nombres`, `correcciones` y `quitar`;
    - `aplicar_correcciones()`, `deshacer_correcciones()`, `corregir_en_servidor()` e
      `informe_inconsistencias()`;
  - por dentro: `revisar_contenido()`;
  - envío y noche:
    - `procesar_paquete()` y `leer_resultado()`, con `_uno_por_uno()`;
    - `ronda_final()`, `no_dormir()`, `PAUSAS_ERRORES_S`, `ESPERA_SESION_MIN` y el CSV
      aparte del registro;
  - el menú, con las opciones 7, 8 y 9;
  - `--sin-corregir`, y `--espera` vacío (30 s, o 120 s si es un paquete);
  - `TOPE_PAQUETE` 10.
- **`tools/lista_revisar_coosalud.py`:** lo que trae otra factura por dentro, lo que no se
  mandó por los avisos, y ya no lista lo que el robot corrige solo.
- **`tests/test_tools/replica_portal_coosalud.py`:** el recuadro de avisos (el segundo clic
  manda), el clic que el portal no oye y la frase fija de la página.
- **Pruebas:** 120 del robot y 5 de la lista. Las nuevas cubren 17 nombres; corregir,
  quitar y deshacer; el permiso negado al renombrar; la opción 7; el XML, el RIPS, el CUV
  y el PDF de otra factura; el texto fijo que no es aviso; la ronda final; el CSV aparte;
  y, con navegador de verdad, los avisos, el clic perdido y tres errores con su pausa.
- **`tools/LEEME_radicar_coosalud.txt`:** la sección v5.
- **`docs/DECISIONES_DEL_AUDITOR.md`:** CO-38.

**Informe de otra factura y batería (noche del 10-12):**
- **`tools/informe_otra_factura_coosalud.py`** (nuevo). Usa las funciones del robot
  (`armar_factura()`, `revisar_contenido()`, `texto_pdf()`, `leer_registros()`) y la
  habilidad oficios-sinac para el Word.
  - `hallazgos()` junta las tres partes, sin repetir un archivo.
  - `por_el_nombre()` lee el PDF de nombre ajeno.
  - `pdf_sigue_mal()` vuelve a leer lo que el robot encontró.
  - `contenido_informe()` arma el texto del Word.
  - `armar_word()` llama a `armar_oficio.py`; si no lo encuentra, queda solo el CSV.
- **`tests/test_tools/test_informe_otra_factura_coosalud.py`** (nuevo), con 6 pruebas:
  lo que sale y lo que no, que no cambia nada en la carpeta ni en el registro, el CSV sin
  la habilidad, el Word con el membrete, el informe sin hallazgos, los miles con punto, y
  que en las tablas del Word no se parta ninguna palabra.
- **`tools/radicar_coosalud_portal.py`:** 30 de los 31 `except` mudos.
  - 7 avisan: `atender_dialogo()`, `deshacer_correcciones()`, `Portal.ir()`, `no_dormir()`
    y los tres lectores del registro.
  - Los tres lectores avisan con `avisar_una_vez()` (nueva), para que un mismo aviso no
    salga en cada paquete toda la noche.
  - `no_dormir()` toma como falla que Windows conteste 0. Así lo dice la documentación de
    Microsoft de `SetThreadExecutionState`, y la librería wakepy hace la misma
    comprobación con el primer llamado de un hilo nuevo; por eso el aviso no debería salir
    en falso. En Windows no se ha visto.
  - Los otros 23 llevan `# adorno: <razón>`.
  - `tests/test_calidad/test_sin_errores_tragados.py` pasa sin agregar nada a la lista de
    conocidos.
- **`tools/lista_revisar_coosalud.py`:** el `except` mudo 31: si el Excel no se abre solo,
  lo dice.
- **`tools/LEEME_radicar_coosalud.txt`:** la sección del informe.
- **Este archivo:** una sola sección PENDIENTE, LO QUE SIGUE y CHANGELOG. Las partes del
  día van como subtítulos de cuarto nivel en lo hecho.

**El informe después de la corrida real (16:45):**
- **`tools/informe_otra_factura_coosalud.py`:**
  - `hacer_pdf()` (nueva) da las dos salidas del PDF que habla de otra factura, en los dos
    lugares donde sale;
  - `por_el_nombre()` da las dos salidas también al PDF sin número por dentro, no solo al
    que no se puede leer.
- **`tests/test_tools/test_informe_otra_factura_coosalud.py`:** un HEV sin número por
  dentro, y el «Qué hacer» completo de los dos casos. Siguen siendo 6 pruebas.

**El letrero nuevo y la v6 (11-12):**
- **`tools/radicar_coosalud_portal.py`:**
  - `Portal._contadores()` lee «Facturas completas» o «Facturas para enviar». Sin
    ninguno, `_esperar_lectura()` lo dice claro, en vez de «None factura(s)».
  - Va en su propio commit («el robot lee el letrero nuevo»), para dárselo primero a
    Yesid.
  - v6: `prefijo_volteado()` y su uso en `corregir_nombre()`, que ya no confunde el
    prefijo corregido con «prefijo en mayuscula».
  - v6: `parece_factura_por_nombre()`, `factura_por_dentro()` (con `RE_ES_FACTURA` y
    `RE_ES_NOTA`), `es_cuv_en_pdf()`, `iguales()`, `que_es_por_dentro()` (guarda lo que
    lee para no volverlo a leer) y `buscar_rips_por_dentro()`.
  - `armar_factura()`: la factura en PDF a FEV_ y la copia de la FEV con otro número; el
    XML, el RIPS y el CUV por dentro; el CUV en PDF; y el porqué en cada REVISAR.
  - `XML_JSON_MAX` (50 MB): no se lee un XML o un JSON más grande.
  - La cabecera dice lo de la v6.
  - El piloto ya no tiene tope de 5 para las que quedan en REVISAR sin mandarse; cada 10
    lo dice en pantalla.
  - Revisión: en `armar_factura()`, con la `FEV_` ya puesta, el PDF de más que por dentro
    es esta factura se quita si la `FEV_` también lo es (`fev_es_esta`, que se mira una
    sola vez). Si no, queda la pista en REVISAR.
  - Revisión: `factura_por_dentro()` no da «ESTA» si el PDF nombra otras facturas o si es
    el CUV (`RE_ES_CUV`).
  - Revisión: `que_es_por_dentro()` deja de lado el RIPS o el CUV de una nota (`tipoNota`
    o `numNota`) y usa `numero_de_factura_xml()`, que solo acepta un XML cuya raíz es
    AttachedDocument o Invoice y que no trae CreditNote ni DebitNote (`RE_RAIZ_XML`,
    `RE_XML_DE_NOTA`). `numero_en_xml()` queda igual, partido en `leer_xml()` y
    `numero_en_texto_xml()`. También atrapa `RecursionError`.
- **`tests/test_tools/test_radicar_coosalud_portal.py`, el piloto:**
  `TestElPilotoNoParaPorLasQueNoSeMandan`, contra la réplica: 6 con avisos y la séptima
  se radica. Con el tope de antes falla, porque la HUS700039 no se manda.
- **`tests/test_tools/test_radicar_coosalud_portal.py`, la revisión:**
  - `TestV6ConLaFevYaPuesta` (5 pruebas), con las carpetas de la HUS599053 y la
    HUS601641: se quita la copia y la opción 8 la devuelve; si es otra factura o está
    escaneada, lo dice; si la `FEV_` no se puede leer, no se quita nada;
  - `TestV6LoQueNoEsLaFactura` (8 pruebas): el PDF de varias facturas, el CUV impreso,
    el RIPS y el CUV de una nota, el ApplicationResponse, el AttachedDocument de una
    nota, y que el AttachedDocument y el Invoice sí sirven.
- **`tests/test_tools/replica_portal_coosalud.py`:** el recuadro «Envío» con el letrero y
  la ayuda nuevos.
- **`tests/test_tools/test_radicar_coosalud_portal.py`:**
  - `TestContadoresDeCargarPaquete` (4 pruebas): el letrero nuevo, el viejo, sin letrero
    y que la ayuda nueva no es un aviso;
  - `TestV6ArreglaSolo` (20 pruebas), con los nombres de la corrida real. Cubre los
    prefijos, TAB, la factura en PDF, la nota crédito, el escaneado, el número cambiado
    y el de otra factura. También la DIAN en la carpeta y en RIPS, el CUV del Ministerio,
    el RIPS con otro nombre, los dos CUV, el CUV en PDF, la copia igual, y que la opción 8
    deshace todo.
- **`tools/LEEME_radicar_coosalud.txt`:** la sección de la v6.
- **`docs/DECISIONES_DEL_AUDITOR.md`:** CO-39 y P-319.
- **Batería:** `bash scripts/verificar.sh` VERDE con `d6a6aa35`, el último commit con
  código: 40.107 pruebas bien, 99 saltadas y 0 mal, en 30 minutos y 53 segundos.
  Cobertura de `glosa_service.py`: 88,19 % (piso 87,80 %).
- **GitHub:** el letrero, la v6 y el piloto van en el PR #1508, en borrador, desde la rama
  nueva `claude/radicar-coosalud-179699834026908`. La de ayer
  (`claude/radicar-coosalud-17969231359215`) quedó como estaba: el empuje forzado para
  rehacerla no se aceptó, y su PR, el #1506, ya estaba fusionado.

**v7, todo en un solo comando (tarde del 11-12):**
- **`tools/radicar_coosalud_portal.py`** (sigue solo ASCII):
  - `huella_paquete()`, `sin_cambios()`, `leer_huellas()` y `Registro.anotar_huella()`:
    la huella de la carpeta de lo que no se mandó, en `HUELLAS_DE_REVISAR{ventana}.csv`.
    `procesar_paquete()` la anota en los dos casos de «NO se envio» (el contenido y los
    avisos; en los avisos, la huella de antes de cargar). `resumen_local()` tiene el grupo
    nuevo `sin_cambio`, que no va con `--reintentar-revisar`.
  - `Registro.cambiar_ventana()` y `sufijo_ventana()`: la ventana 1 pasa de «1/1» a «1/N».
  - `--modo todo` (opción 0 del menú), con `--ventanas` y `--vueltas`. `preparar()` lee y
    corrige; `correr()` hace las vueltas (`pasada()`), espera a las otras ventanas, y al
    final de cada vuelta `fase_final()`: los acuses nuevos a su ENV
    (`organizar_acuses(solo_nuevos=True)`), la lista REVISAR (solo si cambió) y
    `armar_zip()`. Para con «TODO LISTO» (`lo_que_falta()` en cero), con `--vueltas` o
    con Ctrl+C. Una vuelta que se cae se repite hasta 3 veces.
  - `Orquestador`, `comando_hija()` y `abrir_ventana()`: las ventanas 2 a 4 son el mismo
    robot con `--modo masivo --hija`. Cuentan cómo van en
    `VENTANAS\estado_ventana_{k}de{n}.txt`, y la 1 abre la siguiente cuando la anterior
    entró al portal (o a los 25 minutos). `main()` suelta el candado antes de decir
    «TERMINO».
  - Desde la vuelta 2 solo se dejan de leer las carpetas con su acuse (las rechazadas sí
    se leen, para que sigan en la lista REVISAR).
- **`tools/lista_revisar_coosalud.py`:** `filas_revisar()` recibe las facturas y el
  registro del robot, y las de `sin_cambio` salen con `SIGUE_IGUAL`.
- **`tools/RADICAR_COOSALUD.cmd`:** con el argumento `TODO` corre `--modo todo` sin menú.
  **`tools/RADICAR_COOSALUD_TODO.cmd`** (nuevo, CRLF): el doble clic.
- **`tools/LEEME_radicar_coosalud.txt`:** la sección de la v7 y la opción 0.
- **Pruebas:** en `tests/test_tools/test_radicar_coosalud_portal.py`,
  `TestV7LaCarpetaSigueIgual` (5), `TestV7Ventanas` (14), `TestV7ContraLaReplica` (2) y
  `TestV7DosVentanas` (1, con otro proceso del robot de verdad); en
  `tests/test_tools/test_lista_revisar_coosalud.py`, la de `SIGUE_IGUAL`.
- **`docs/DECISIONES_DEL_AUDITOR.md`:** CO-42 y P-322.
- **Verificación** (`bash scripts/verificar.sh` sobre 1cb174c2; terminó después de la
  fusión): ROJO. Pasaron 40.131, se saltaron 99 y falló 1,
  `test_los_bots_no_se_cierran_sin_avisar.py::…::test_cada_cmd_y_bat_tiene_pausa`:
  `RADICAR_COOSALUD_TODO.cmd` no decía «pause». Tardó 22 min 15 s. La cobertura de
  `glosa_service.py` quedó en 88,42 % (el piso es 88,10 %).

**Arreglo del lanzador TODO (11-12, después de la fusión del #1514; PR #1516, fusionado
por Yesid el 14-12 a las 08:10):**
- **`tools/RADICAR_COOSALUD_TODO.cmd`** (CRLF, solo ASCII): si no encuentra
  `RADICAR_COOSALUD.cmd` junto a él, lo dice y espera (`pause`). Si lo encuentra, lo llama
  con `TODO` como antes y devuelve su código de salida.
- Pruebas de los bots de Windows: `test_los_bots_no_se_cierran_sin_avisar`,
  `test_los_bots_de_windows_abren_bien`, `test_los_bots_cmd_llevan_su_motor_al_dia`,
  `test_no_desplegar_lo_que_esta_en_rojo`, `test_arranque_unificado`,
  `test_el_rojo_que_nadie_corrio`, `test_los_robots_avisan_lo_que_saltan`,
  `test_robots_no_confirmada` y `test_la_red_apagada_deja_arrancar_el_bucle_en_windows`.
  Pasaron 182 y se saltaron 16.
- **Verificación** (`bash scripts/verificar.sh` sobre 9d07b4b9, PR #1516): VERDE.
  Pasaron 40.132 y se saltaron 99, en 21 min 52 s. El juego dorado (347), el formato y
  los errores, bien. La cobertura de `glosa_service.py` quedó en 88,42 % (el piso es
  88,10 %).

**v8 y el informe de errores (14-12):**
- **`tools/radicar_coosalud_portal.py`** (sigue solo ASCII):
  - `mover_sin_pisar()`: en Windows, `os.rename`, que no pisa; en lo demás, `os.link`. Si
    el servidor no deja, copia con `copiar_entero()`, compara la huella y solo entonces
    quita el original. Si el destino ya existe, nunca lo pisa (`FileExistsError`);
  - `guardado_de_descargas()`: el nombre del respaldo, sin pisar (`Acuse_X.pdf`,
    `Acuse_X_2.pdf`…);
  - `pasar_acuse()`: los desenlaces de cada acuse. Son «MOVIDO AL ENV», «QUITADO DE
    DESCARGAS - YA ESTABA IGUAL EN EL ENV», «REVISAR - EN EL ENV HAY OTRO DISTINTO»,
    «COPIADO AL ENV, PERO NO SE PUDO QUITAR DE DESCARGAS», «YA ESTABA IGUAL EN EL ENV, PERO
    NO SE PUDO QUITAR DE DESCARGAS» y «NO SE PUDO MOVER»;
  - `organizar_acuses()` usa `pasar_acuse()`, guarda en `ACUSES_QUITADOS_DE_DESCARGAS` y
    dice cuántos quedan en DESCARGAS para revisar. En el modo TODO (`solo_nuevos`), las
    huellas de los que ya estaban iguales no se vuelven a escribir. Al final llama a
    `olvidar_listados()`;
  - el menú (opciones 0 y 6), el cierre del modo TODO y el encabezado dicen «pasa».
- **`tools/LEEME_radicar_coosalud.txt`:** la sección de la v8, la opción 6 y dónde queda
  cada cosa.
- **`tools/informe_errores_coosalud.py`** (nuevo): el Excel de errores (CO-40) a partir de
  la carpeta de salida. Lee:
  - `REGISTRO_RADICACION*.csv`, `CORRECCIONES_EN_PRIME*.csv` y `ORGANIZAR_ACUSES_*.csv`;
  - el `MIS_FACTURAS_*.xlsx` más nuevo, según la fecha de su nombre.

  Las reglas de cada tipo de error están en `REGLAS`. Lo que no encaja sale al final como
  «MENSAJES SIN CLASIFICAR». Si no hay registros, devuelve 1 y lo dice. Opciones: la
  carpeta, el Excel y `--nota`.
- **Pruebas:**
  - `tests/test_tools/test_informe_errores_coosalud.py` (nueva, 6 pruebas);
  - en `tests/test_tools/test_radicar_coosalud_portal.py`, `TestOrganizarAcuses` (10
    pruebas) con lo de la v8: pasa sin pisar, el mismo tamaño no basta, correrlo dos veces
    no cambia nada, el respaldo no se pisa, el servidor que no deja renombrar, el archivo
    que no se deja quitar y `mover_sin_pisar()`. La de la réplica comprueba que DESCARGAS
    queda sin acuses.
- **Comprobado antes de la batería** (con 4 núcleos): 691 pruebas bien en 1 min 43 s. Son
  las del robot, las del informe y las que barren `tools/`: las de calidad, los errores
  tragados, los robots que avisan, las marcas de trabajo pendiente, los lectores de pesos y
  los pendientes de auditoría.
- **`docs/DECISIONES_DEL_AUDITOR.md`:** CO-43, la nota en CO-35 y lo del 14-12 al final de
  CO-40. En «Ya no se hace» quedó «copiar el acuse y dejar el de DESCARGAS».
- **Verificación** (`bash scripts/verificar.sh` sobre 69282cef): ROJO. Pasaron 40.455, se
  saltaron 99 y falló 1, en 23 minutos:
  `tests/test_api/test_la_papelera_pregunta_antes_y_avisa.py::TestLaLista::test_trae_por_que_cuando_y_quien`.
  `servicio.listar()` filtra `eliminado_en >= ahora_utc() - 30 días`, y la prueba fijaba
  `eliminado_en` en 2026-11-12 18:05:09 UTC. Falla igual sobre `origin/motor-glosas`
  (2c68579f). La cobertura de `glosa_service.py` quedó en 88,58 % (el piso es 88,30 %).
  Formato, errores y el juego dorado (347) salieron bien.
- **`tests/test_api/test_la_papelera_pregunta_antes_y_avisa.py`:** esa prueba fija
  `papelera.ahora_utc` en 2026-11-13 12:00 UTC con `monkeypatch`. Las 60 pruebas del
  archivo pasan. No se tocó `app/`.
- **Verificación sobre d05b24ea, segunda corrida:** ROJO. Pasaron 40.455 y falló 1:
  `tests/test_tools/test_responder_glosas_mutual_ser.py::test_si_el_portal_no_confirma_el_envio_no_se_da_por_enviada`.
  Dijo «no pude seleccionar el código 'RE9901' de la respuesta inicial (no apareció la
  opción)», en `_seleccionar_codigo()` después de `_elegir_por_boton()`. Sobre 69282cef
  había pasado. Corrida sola pasó 8 de 8, y con 6 procesos ocupando los 4 núcleos, 8 de
  8. Quedó como tarea sugerida aparte, sin tocar el robot ni saltar la prueba.
- **Verificación sobre d05b24ea, tercera corrida:** VERDE. Pasaron 40.456 y se saltaron
  99, en 24 min 42 s. El formato, los errores y el juego dorado (347) salieron bien. La
  cobertura de `glosa_service.py` quedó en 88,58 % (el piso es 88,30 %).
