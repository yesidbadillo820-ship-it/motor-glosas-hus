### Los GI de Yesid al control y a las carpetas del servidor: noviembre y diciembre (17-12)

**Fecha:** 17-12-2026.

**Lo que pidió Yesid.** Subió los controles del servidor `11_NOVIEMBRE.xlsx` y
`12_DICIEMBRE.xlsx` y pidió «gestionar y subir mi trabajo pendiente el de YESID solamente
el mio que me ayudes a colocar los GI-GR que me hagan falta en las carpetas y en los
exceles». La información está en Descargas y en Documentos de su PC. El destino son los dos
controles y las carpetas `11. NOVIEMBRE` y `12. DICIEMBRE` de `RESPUESTA GLOSAS
(GI-GR-DEV)` en el servidor. Esta vez pidió dejarlo en el servidor, no en una copia: quedó
en OT-10, con sus palabras.

**Lo que se encontró en los dos controles** (comprobado en los archivos que subió):
- **Noviembre, hoja INICIAL:** 895 filas a nombre de YESID PEREZ, ninguna con GI. La copia
  llena del 09-12 (881 facturas) nunca se pasó al control del servidor.
- RATIFICADA y DEVOLUCIONES de noviembre no tienen filas suyas.
- **Diciembre:** ninguna fila suya en ninguna hoja. Ahí no hay nada que llenar.
- Las 895: 808 de COOSALUD (entrega del 11-11), 58 del Dispensario (11-11), 14 del 17-11,
  2 del 24-11 y 13 del 30-11.
- La lista de COOSALUD y la del Dispensario cuadran con la bitácora: 808, y 56 por
  $ 8.679.242.
- El control de noviembre trae un vínculo a `D:\USUARIO CARTERA\Downloads\TRAMITE 16
  DIC.xlsx`, en dos fórmulas de RATIFICADA (P74 y P75). No es de sus filas y no se toca.

**Lo que se entregó: `MIS_GI_PENDIENTES.py`** (versión 2026-12-17.1; la 2026-12-17.2 está
más abajo). Va en el chat y no en
el repositorio, porque trae las facturas reales. Se guarda en Descargas y se corre con el
Python del motor, con la sesión normal, sin administrador. El ensayo no escribe nada en el
servidor.

Qué mira, solo leyendo:
- los dos controles del servidor (por Z: o por el nombre de red largo, G-73);
- lo que consta en la bitácora, GI por GI y con su fuente;
- la base del motor (`glosas.db`), en solo lectura y sin leer el paciente;
- Documentos y Descargas: las carpetas GI-33, los pantallazos de VCO y del SIMED, la copia
  del 09-12 y su registro «GI - GR - DEV»;
- las carpetas de noviembre y diciembre del servidor.

Qué deja: `Documentos\MIS GI PENDIENTES <fecha>\`, con «PLAN MIS GI.xlsx» (hojas LEAME,
CELDAS, CARPETAS, MOTOR, EN EL PC, SU REGISTRO y CONTROLES), el registro de la corrida y
«PARA SUBIR AL CHAT.zip».

Qué hace con `--aplicar` (primero con `--piloto`, que es una factura y una carpeta):
- **En el control.** Guarda una copia en RESPALDO y escribe solo las celdas vacías de sus
  filas: el GI, la fecha y el medio. Lo escribe directo en la hoja, sin rehacer el libro,
  y compara el libro entero antes de reemplazar el del servidor. No lo toca si alguien lo
  tiene abierto, si cambió mientras tanto, si es un libro compartido o si la hoja está
  protegida.
- **En las carpetas.** Copia las que faltan a `<mes>\<entidad>\[subcarpeta]\<GI>`, solo
  agregando, y al final vuelve a leer cada archivo. Antes mira si el GI ya está en ese mes.
  No sube:
  - una carpeta con un Word con datos entre corchetes;
  - una carpeta que trae facturas de otro GI;
  - cuando hay copias distintas en el PC, hasta que Yesid escoja (G-13).

Las reglas de cada factura:
- el GI se escribe si lo dicen la bitácora, «Marcar radicada» del motor o la copia del
  09-12. Si lo dicen solo una carpeta o su registro, queda POR CONFIRMAR;
- si dos fuentes dan GI distintos, NO CUADRA y no se escribe;
- la fecha y el medio, solo con constancia (DS-21, G-48). La fecha se toma, en este orden,
  de la bitácora, del motor, del pantallazo, de la copia del 09-12 o de su registro;
- la HUS0000582761 y la HUS0000583503 van con el GI-33-5796 (ver abajo, «El GI-33-5796»);
- la HUS0000585876 (FOMAG) salía NO CUADRA si el motor la tenía con el GI-33-5881. En el
  ensayo real la base del motor no trajo ningún GI suyo, así que va con el GI-33-5883.

**El GI-33-5796 (17-12, más tarde).** La versión 2026-12-17.1 dejaba en duda las dos del
Dispensario del 30-11. El 09-12 Yesid las había puesto en el GI-33-5796, pero el 16-12, a
la 583503 se le dio el GI-33-5881 para el SIMED, y la 582761 no se había radicado el 17-12.
Se le preguntó, con opciones, y contestó: «El 5796 sí se usó». Quedó en OT-10.

Se le mandó la versión 2026-12-17.2:
- en el control, las dos llevan el GI-33-5796 aunque otra fuente diga el 5881. Lo que dijo
  Yesid manda (CLAUDE.md), y la fila lo avisa;
- la fecha de esas dos sale de su registro. El pantallazo del SIMED no se usa, porque
  puede ser del envío con el 5881;
- con eso, la bitácora da el GI de 883 de las 895: las 881 de la copia del 09-12 (que ya
  traía las dos del 5796), la ASMET (GI-33-5826) y la de CABILDOS (GI-33-5829). La FOMAG
  585876 (GI-33-5883) entra cuando se corrija el GI en el motor: 884. Las 11 restantes
  siguen sin GI conocido.

**El ensayo en el PC (17-12, 09:56, versión 2026-12-17.2).** Yesid lo corrió y subió el ZIP,
el plan y el registro:
- entró al servidor por `\\Prime` (ese PC no tiene la Z:);
- revisó 18.205 carpetas de Documentos y Descargas: 38 consecutivos suyos en carpetas, 13
  en ZIP y pantallazos de 4.662 facturas;
- encontró la copia del 09-12 (`Downloads\11_NOVIEMBRE_GI.xlsx`, 881 facturas) y no
  encontró su registro «GI - GR - DEV»;
- la base del motor no trajo ningún GI suyo. *Sin comprobar:* puede que el motor use otra
  base y no la de la carpeta del repositorio;
- en el control: 884 LISTO, 3 POR CONFIRMAR y 8 SIN GI. Las 884 cuadran fuente por fuente.
  Las dos de COOSALUD sin cierre (559276 y 570220) ya tienen su pantallazo de VCO, del 11-11.

Lo que mostró la revisión del plan, y se arregló en la versión 2026-12-17.3:
- **Una carpeta iba a la entidad equivocada.** El GI-33-5808 (Dispensario de Bucaramanga)
  iba a «DISPENSARIO NIVEL II BOGOTA», la única de diciembre con la palabra DISPENSARIO.
  - Ahora una carpeta no sirve si trae una palabra que la empresa de la factura no trae:
    SOAT, ARL, BOGOTA, NIVEL, BGA (que es Bucaramanga) y otras.
  - Así, el 5808 va a «DISPENSARIO MEDICO BGA», que se crea en diciembre con el nombre de
    noviembre. El GI-33-5780 de MUNDIAL va a «COMPAÑIA MUNDIAL SOAT» y no a la de ARL.
- **La 572027 de MUTUAL salía POR CONFIRMAR con el GI-33-5679**, que es de octubre, por otra
  glosa. Ahora una carpeta o un renglón del registro de antes de la glosa no cuenta.
- Los GI que ya estaban en el servidor con otra versión del oficio (5664, 5665, GR 2275 y
  GR 2276, del 11-11) salían VARIAS COPIAS. Ahora dicen «YA ESTA, CON OTRA VERSION» y no se
  tocan.
- `--la-mas-nueva` y `--completar` se pueden pedir para un solo GI.
- El piloto escoge una carpeta cuya entidad ya existe en el servidor.
- En pantalla sale a dónde va cada carpeta, y el plan trae la hoja SERVIDOR, con las
  carpetas de octubre a diciembre.

Lo que contestó Yesid con opciones, y quedó en OT-10:
- GI-33-5882: la 585335 y la 580254 de FAMISANAR salieron «el 16-12 por correo»;
- GI-33-5751 (PROTEGER): se sube la copia más nueva;
- GI-33-5738 (Dispensario): se completa en el servidor con los 56 pantallazos;
- GI-33-5783 (SALUD MIA, a nombre de Karen): no se sube.

Con eso quedan para escribir 886 de las 895. Las 9 sin GI son:
- SURA 574652;
- las dos parciales del Dispensario (574667 y 574679);
- CAPRESOCA 580908 y SANITAS 585496;
- FAMISANAR 578311 y MUTUAL SER 572027;
- SALUD MIA 586304 y 586319.

Las carpetas que no están en su PC son las de los GI-33-5781, 5782, 5794, 5795 y 5796.

**El piloto en el servidor real (17-12, 10:23, versión 2026-12-17.3).** Yesid lo corrió con
`--aplicar --piloto --la-mas-nueva GI-33-5751-2026 --completar GI-33-5738-2026` y pegó la
pantalla:
- en el control de noviembre escribió 3 celdas: la fila 222 (HUS0000561967), GI-33-5738,
  23/11/2026, PLATAFORMA. Guardó antes la copia en RESPALDO y comprobó el archivo del
  servidor;
- subió la carpeta del GI-33-5780 a `11. NOVIEMBRE\COMPAÑIA MUNDIAL SOAT\RESPUESTA GLOSA
  INICIAL`, y al volver a leerla quedó completa;
- en la decisión: 886 LISTO y 9 SIN GI, como se esperaba;
- los destinos que mostró están bien, salvo uno. El GI-33-5808 iba a crear
  `12. DICIEMBRE\DISPENSARIO MEDICO`: diciembre no tiene la del Dispensario de Bucaramanga,
  y la versión 3 tomaba el nombre que más se repite en los otros meses. La regla de OT-10
  es crearla con el nombre del mes anterior, que en noviembre es «DISPENSARIO MEDICO BGA»
  (ahí está el GI-33-5738).

Se le mandó la versión 2026-12-17.4, que toma el nombre del mes anterior más cercano. Si ya
existe en diciembre una carpeta del Dispensario que sirva, la usa.

Yesid subió después el ZIP del piloto, con la hoja SERVIDOR: las 80 carpetas de entidad de
octubre a diciembre. Se simuló la versión 4 sobre esos nombres:
- las carpetas que se crean quedan con el nombre del mes anterior: «COOSALUD» en noviembre
  (octubre), «SALUD TOTAL EPS» en noviembre (octubre), «DISPENSARIO MEDICO BGA» en diciembre
  (noviembre), «ASMETSALUD» y «DUSAKAWI» en diciembre (octubre);
- con la versión 3 habrían sido «SALUD TOTAL», «DISPENSARIO MEDICO» y «ASMET SALUD», que
  no son los de los meses recientes;
- las demás van a carpetas que ya existen, todas en «RESPUESTA GLOSA INICIAL».

*Corrección (17-12, más tarde):* lo de Salud Total estaba mal. En noviembre ya había carpeta
de Salud Total, escrita junta, «SALUDTOTAL». Las versiones 3 y 4 buscaban «SALUD TOTAL» con
espacio y no la veían, así que las dos creaban otra al lado. La revisión de la simulación
tampoco lo vio. Ver «La corrida completa», abajo.

**Cómo se probó** (aquí, con un PC y un servidor armados a propósito y los dos controles
reales que subió):
- el ensayo no toca nada;
- el piloto cambió 3 celdas de una fila y una carpeta;
- la corrida completa cambió 2.635 celdas, todas de YESID PEREZ, en T, U o V y antes vacías;
- la segunda corrida no cambió nada: el archivo quedó con la misma huella;
- LibreOffice abre el libro y lee la fecha como fecha;
- con la hoja protegida o con un libro compartido no escribe;
- con el aviso «~$» de Excel dice quién lo tiene abierto y no escribe;
- una copia del 09-12 que contradice un GI sale NO CUADRA;
- con la versión 2026-12-17.3, en un servidor con la forma del real, el piloto escribió una
  factura y subió la carpeta del GI-33-5780 a «COMPAÑIA MUNDIAL SOAT». La corrida completa
  dejó 886 facturas con GI y cada carpeta en su entidad, sin tocar la de Bogotá. La segunda
  corrida no cambió nada.

**Comprobado con el caso real** (el piloto y la corrida completa del 17-12): el PC real,
el servidor real por `\\Prime` y Windows, con las rutas largas `\\?\` y el reemplazo del
control en la red.

**La corrida completa (17-12, 10:32).** Yesid la corrió con
`--aplicar --la-mas-nueva GI-33-5751-2026 --completar GI-33-5738-2026` y pegó la pantalla.
La corrió con la **versión 2026-12-17.3** (la pantalla dice «version 2026-12-17.3»): la 4
no la había bajado. Subió el ZIP de esa corrida (`PLAN MIS GI.xlsx` y el registro de las
10:32), y la revisión se hizo sobre ese plan:
- **En el control de noviembre** escribió 2.655 celdas en 885 facturas: el GI, la fecha y el
  medio de cada una. Con la del piloto son **886 facturas con GI**. Guardó antes la copia en
  `Documentos\MIS GI PENDIENTES 17-12-2026\RESPALDO\11 NOVIEMBRE (antes) 17-12-2026
  103254.xlsx`. Las 9 SIN GI siguen igual.
- De dónde salió la fecha y el medio de las 886, según el plan:
  - de la bitácora en 876 (incluida la del piloto);
  - del pantallazo de VCO del 11-11 en las 2 de COOSALUD que no tenían cierre;
  - de la copia del 09-12 en 8: una de cada GI-33-5780, 5781, 5782, 5785, 5794 y 5795, y las 2
    del 5796. En esa copia la fecha es la de su registro, como se dijo el 09-12.
- **Subió 13 carpetas** y volvió a leer cada archivo: 5701 (807 archivos), 5738 (56, que
  completan la que ya estaba), 5751, 5755, 5766, 5784, 5785, 5803, 5808, 5826, 5829, 5882 y
  5883. Con la 5780 del piloto son 14.
- **Lo que quedó mal: la carpeta del GI-33-5784-2026** (SALUD TOTAL, 2 facturas). Quedó en
  `11. NOVIEMBRE\SALUD TOTAL\RESPUESTA GLOSA INICIAL`, una carpeta que creó el programa al
  lado de la que ya tenía la entidad, «SALUDTOTAL». Es el error de arriba («Corrección»).
- Las de diciembre que creó quedaron con los nombres de la versión 3:
  - «DISPENSARIO MEDICO» (5808). En noviembre se llama «DISPENSARIO MEDICO BGA»;
  - «ASMET SALUD» (5826). En octubre se llama «ASMETSALUD».

  Son las únicas de esas entidades en diciembre, así que no hay otra con la que se
  confundan. No se tocan: la regla del nombre del mes anterior la propuso Claude y no está
  confirmada (OT-10, 11-11).
- **La carpeta del GI-33-5701 (COOSALUD)** trae archivos con el número de 806 facturas, y en
  el control ese GI tiene 808. Faltan 2. Puede que sean la 559276 y la 570220, las dos que
  no tenían cierre el 09-12; *sin comprobar*: el plan no lista los nombres de los archivos.

Lo que se le entregó en el chat:
- **`ARREGLAR_CARPETA_5784.py`.** El ensayo solo lee y dice tres cosas:
  - si el control del servidor sigue con las 886;
  - qué facturas no tienen archivo en cada una de las 14 carpetas;
  - qué va a hacer con la del 5784.

  Con `--aplicar` copia la carpeta del 5784 a `11. NOVIEMBRE\SALUDTOTAL\RESPUESTA GLOSA
  INICIAL`, vuelve a leer cada archivo y solo entonces borra la repetida «SALUD TOTAL». No la
  toca si alguien puso algo más ahí, o si en «SALUDTOTAL» ya hay un 5784 con otros archivos.
  Se probó en un servidor armado con la forma del real, con el control real lleno con el
  plan, en 9 casos. Entre ellos:
  - el ensayo no cambia nada;
  - con otra cosa en la repetida, no la toca;
  - si una corrida anterior se cortó, termina;
  - una celda cambiada en el control se nota.
- **`MIS_GI_PENDIENTES.py` versión 2026-12-17.5**, que reconoce una carpeta de la entidad con
  las palabras pegadas. Con los 80 nombres reales del servidor, de octubre a diciembre, el
  único cambio que trae es el de Salud Total en noviembre: ahora va a «SALUDTOTAL». Las
  cuatro pruebas de siempre siguen igual.

Por qué corrió la versión 3: el mensaje con la 4 salió hacia las 10:32 (el commit de la
bitácora es de las 10:32:10) y la corrida empezó a las 10:32:38. No le había llegado.

**El arreglo de la carpeta del 5784 (17-12, 10:57).** Yesid corrió el ensayo y después
`--aplicar`, y pegó la pantalla:
- el control del servidor, leído de nuevo, sigue con las **886 de 886** facturas con su GI,
  su fecha y su medio;
- **13 de las 14 carpetas** traen un archivo por cada factura de su GI. La del GI-33-5701
  tiene 807 archivos y le faltan la **HUS0000559276** y la **HUS0000570220**;
- la carpeta del GI-33-5784 se copió a `11. NOVIEMBRE\SALUDTOTAL\RESPUESTA GLOSA INICIAL`.
  Antes se comprobó que sus 4 archivos eran iguales a los del PC. Se volvió a leer cada uno
  y se borró la repetida «SALUD TOTAL». En noviembre queda una sola carpeta de Salud Total.

Las dos de COOSALUD son las mismas que quedaron abiertas el 11-11 (nota
`2026-11-09_1431_…`):
- esa noche la 559276 no tenía ningún rastro;
- la 570220 dio error en VCO: el portal no ofrecía el código RE9502.

La nota decía que, cuando se cerraran, se volviera a correr el bot del GI para que
entraran a SOPORTES y al PDF. No se corrió. El 17-12, el programa les encontró en el PC un
pantallazo de cierre de VCO con fecha del 11-11, y de ahí salió la fecha del control. Para
ver dónde estaban se le dio un comando que solo busca, con el Python del motor.

**Lo que mostró la búsqueda (17-12, hacia las 11:20).**
- Los dos pantallazos están en
  `Documentos\_AGRUPADO\10_FACTURACION_SOPORTES\CIERRES VCO 09-11-2026\`:
  - `HUS559276_cierre.png`, del 11-11 a las 16:30;
  - `HUS570220_cierre.png`, del 11-11 a las 16:34.

  El bot del GI había armado la carpeta a las 16:21: por eso no entraron a SOPORTES.
- El robot de VCO solo guarda `HUS…_cierre.png` cuando el portal muestra «¡Usted ha cerrado
  una cuenta!». Se miró en el código del 11-11 y en el de hoy, y `radicar_glosas_coosalud.py`
  usa la misma función. De ahí se dedujo que las dos se cerraron en VCO el 11-11 y que la
  fecha del control está bien. *Para la 570220 eso no quedó probado: ver «Lo que mostraron
  los pantallazos», más abajo.*
- También salieron:
  - los reportes `reporte_559276_1111.csv` (16:37) y `reporte_570220_1111.csv`, y
    `log_570220_1111.txt` (16:50), en `_AGRUPADO\02_COOSALUD\CONSOLIDADOS COOSALUD
    09-11-2026\`;
  - en Descargas, `COMANDOS VCO HUS559276 Y HUS570220.txt`, del 04-12. Nunca se corrió:
    no hay reportes que terminen en `_0412`. Tampoco hacía falta.

  El punto 4 de la nota del 04-12 («Contestar en VCO la HUS559276 y la HUS570220») quedó
  hecho desde el 11-11, según esos pantallazos. *No se ve desde aquí* qué código llevó la
  570220. El 11-11 el portal no ofrecía el RE9502, y ese código lo escoge Yesid (P-09).
- La carpeta del GI-33-5701 en su PC tiene 807 archivos: el PDF y, en SOPORTES, los
  pantallazos con el nombre del robot (`HUS357770_cierre.png`).

Se le dio el paso para completarla:
- copiar los dos pantallazos a SOPORTES de esa carpeta, con `Copy-Item`, que deja la fecha
  del archivo;
- subir solo esos dos con `MIS_GI_PENDIENTES.py --aplicar --sin-control --solo
  GI-33-5701-2026 --completar GI-33-5701-2026`. El plan se guarda en `--salida "...\MIS GI
  PENDIENTES 17-12-2026\COMPLETAR GI-33-5701"`, para no pisar el de las 10:32.

Esas opciones están desde la versión 1, así que sirve la versión 3 o la 5. Se probó aquí, con
la carpeta en la misma ruta que en su PC:
- el plan sale SE COMPLETA;
- copia los 2 y los vuelve a leer;
- el resto del servidor y el control quedan iguales;
- otra corrida dice YA ESTA.

El PDF del GI en el servidor sigue con 806 páginas.

**La subida de los dos pantallazos (17-12, 11:15).** Yesid copió los dos a SOPORTES y corrió
la subida. La pantalla dice «version 2026-12-17.5», así que ya tiene la versión 5 en
Descargas. Lo que salió:
- el control sigue con 886 facturas con consecutivo: 886 YA ESTA LLENA y 9 SIN GI;
- el GI-33-5701 salió SE COMPLETA, con «2 copiados; se volvio a leer cada archivo»;
- la carpeta del servidor queda con el PDF (806 páginas) y los pantallazos de las 808
  facturas.

**Lo que mostraron los pantallazos.** Yesid pegó en el chat las dos imágenes. La primera
trae datos del paciente, que no se copian aquí.
- `HUS559276_cierre.png`: el aviso «¡Usted ha cerrado una cuenta!» sobre la cuenta, con
  sus 2 glosas en RESPONDIDA, de $ 254.500 y $ 43.010. Suman $ 297.510, como en la nota del
  11-11. **Cerrada el 11-11 a las 16:30: comprobado.**
- `HUS570220_cierre.png`: **no muestra el aviso.** Muestra la Bolsa de respuesta cargando
  y sin filas. La tomó el robot: la página tiene la misma medida que la otra.
  - El robot del 11-11 (versión `4c20a5f3`) solo guarda ese archivo cuando ve el aviso a
    la vista. El aviso salió, pero el pantallazo cogió la página siguiente.
  - El reporte de las 16:50 pesa 131 bytes. Con el formato de ese robot, la única fila de
    ese tamaño es «NO_EN_BOLSA … no está ni en la Bolsa ni En Pausa (¿ya cerrada?)». Lo
    mismo da el de la 559276, de las 16:37.
  - Pero ese robot también dice NO_EN_BOLSA si la lista no muestra la fila en 60
    segundos, aunque sea porque no cargó.
  - *Muy probable, sin comprobar en el portal:* que la 570220 se cerró a las 16:34. Lo
    decide VCO: si la HUS570220 sale en la Bolsa o en En Pausa, sigue abierta.
- Ese pantallazo quedó en SOPORTES del GI-33-5701, en el PC y en el servidor. Si Yesid
  confirma en VCO, un pantallazo de allá puede ir al lado o en su lugar: lo decide él.

**Lo que decidió Yesid de la 570220 (17-12).** Se le propuso buscarla en VCO, y contestó:
«DEJALE ESTE GI-33-5701». La HUS0000570220 sigue en el GI-33-5701-2026, con lo que ya tiene
en el control (11/11/2026, PLATAFORMA), y su pantallazo queda en SOPORTES. No se buscó en
VCO, así que el cierre de esa factura queda como muy probable y sin comprobar en el portal.
Quedó en OT-10, con sus palabras.

**Las 5 carpetas que no están en su PC (17-12, tarde).** Yesid escogió «Armar las 5
carpetas». Son estas:

| GI | Entidad | Factura | Valor | En el control |
|---|---|---|---|---|
| GI-33-5781-2026 | BOLÍVAR SOAT | HUS0000220099 | $ 54.825 | 30/11/2026 PLATAFORMA |
| GI-33-5782-2026 | PPL (Fiduprevisora) | HUS0000577048 | $ 4.791.295 | 30/11/2026 PLATAFORMA |
| GI-33-5794-2026 | POSITIVA | HUS0000573099 | $ 66.792.617 | 01/12/2026 PLATAFORMA |
| GI-33-5795-2026 | SEGUROS DEL ESTADO SOAT | HUS0000570942 | $ 12.654.362 | 01/12/2026 PLATAFORMA |
| GI-33-5796-2026 | Dispensario | HUS0000582761 y HUS0000583503 | $ 8.832.193 y $ 8.879.920 | 01/12/2026 PLATAFORMA |

Las fechas y el medio de las seis facturas salieron de la copia del 09-12, o sea de su
registro.

Lo que lleva cada carpeta, según `tools/carpeta_gi_gr.py`:
- el oficio del GI, en Word y PDF, que se le da con `--oficio`;
- en SOPORTES, el trámite de DGH de cada factura. El bot lo busca solo en Descargas y
  Documentos: un PDF con el número de la factura en el nombre. Si halla dos distintos para
  una factura, no escoge y lo dice. El motor también guarda su respuesta como
  `HUS0000…pdf`, así que pueden chocar.

El programa de la mañana no las vio porque busca carpetas y ZIP con el nombre del GI, no
archivos sueltos. Se le dio una búsqueda que solo lee: los archivos con alguna de las seis
facturas o de los cinco GI en el nombre. Mira en:
- Documentos y Descargas de `D:\USUARIO CARTERA`;
- Documentos y Escritorio de `C:\Users\cartera`, donde el robot de SIAIS deja sus
  pantallazos (`PPL SIAIS`);
- las dos carpetas de los robots del repositorio.

Lo que dice la bitácora de cada una:
- **BOLÍVAR 220099:** la respuesta (RE9901, $ 0 aceptado) se armó en el chat el 30-11
  (nota `2026-11-30_1400_…`). Ese día Yesid mandó los cuatro PDF del DGH: RECP, NC,
  TRAMITE y DEV.
- **PPL 577048:** se contestó en SIAIS, con el robot, el **01-12**:
  - 8:36, el CL0101 de $ 1.315.200;
  - 10:45, los 4 CL0801;
  - 10:51, el CL0101 de $ 2.027.620.

  Se adjuntó `HUS0000577048.pdf`, de 11 páginas (notas `2026-12-01_1054_…` y `_1124_…`).
  El 30-11 el robot apenas se estaba armando, y su primer ensayo fue el 01-12 a las 8:02
  (`2026-11-30_1747_…`).
- **POSITIVA 573099:** el 01-12 se le dio `RESPUESTAS_POSITIVA_HUS0000573099.xlsx` para su
  portal: 330 renglones, RE9901. Los soportes van cifrados con el programa de POSITIVA
  (`2026-12-03_1000_…`).
- **SEGUROS DEL ESTADO 570942:** el 01-12 se le dieron los escritos A y B para el portal
  SIS (`2026-12-01_1602_…`). El 03-12 no se sabía si se había radicado.
- **Las del Dispensario:** el 04-12 seguían en «por vencer» en el motor. El 16-12, la 583503
  se mandó por SIMED con el GI-33-5881. Yesid dijo el 17-12 que el 5796 sí se usó (OT-10).
- La nota del 09-12 (`2026-12-09_1029_…`, lista B) las pone todas como «ya radicadas por
  fuera del motor y sin marcar».

**Lo que no cuadra: la fecha de la PPL.** En el control quedó 30/11/2026, que es la fecha
de su registro. Según la bitácora, SIAIS la recibió el 01-12. Esa celda se escribió hoy, y
corregirla es cambiar una celda llena (P-197): lo decide Yesid. Se le propondrá con lo que
muestre la búsqueda.

**Lo que mostró la búsqueda (17-12, tarde): 49 archivos.**
- **De ningún GI hay oficio:** ningún archivo trae «GI-33-5781», 5782, 5794, 5795 ni 5796
  en el nombre.
- **5781, BOLÍVAR 220099.** En Descargas, del 30-11:
  - los cuatro PDF del DGH (DEV, NC, RECP y TRAMITE);
  - `HUS220099_PRG_2.pdf` (14:27). No se sabe qué es.

  No hay constancia del envío a Bolívar.
- **5782, PPL 577048.** En `C:\Users\cartera\Documents\PPL SIAIS` y en `D:\USUARIO
  CARTERA\Documents\PPL SIAIS 01-12-2026` están el PDF que se adjuntó
  (`HUS0000577048.pdf`) y siete reportes CSV del robot de SIAIS. Todos son del 01-12, de
  las 8:02 a las 10:51. También hay cuatro pantallazos del «reporte», de las 11:31 a las
  13:04: dos dicen en el nombre «SIN_LA_FACTURA», y el de las 11:31 trae otra factura.
  **Queda confirmado que la PPL se notificó el 01-12.**
- **5794, POSITIVA 573099.** En Descargas:
  - `RESPUESTAS_POSITIVA_HUS0000573099.xlsx` (01-12, 16:40);
  - los soportes `EPI_`, `HEV_` y `PDX_900006037_HUS573099.pdf` (01-12, 16:47 y 16:48);
  - `ESTADO DE GLOSA INICIAL HUS573099.pdf` (02-12, 10:27), que parece salir del portal.
- **5795, SEGUROS DEL ESTADO 570942.** En Descargas hay seis copias iguales de
  `HUS0000570942 (n).pdf`, de 7.829 bytes (01-12, 15:29), y una de 0 bytes (15:53). No hay
  constancia del envío a SIS.
- **5796, Dispensario.**
  - La respuesta del motor de las dos facturas es del 16-12: `HUS0000582761.pdf` y
    `HUS0000583503.pdf`, más sus escritos.
  - La 583503 se radicó en SIMED **el 17-12 a las 9:58**, con el GI-33-5881. Lo dicen el
    pantallazo y el PDF que están en `Documentos\GI-33-5881-2026\SOPORTES`.
  - **De la 582761 no hay ningún envío.**
  - No hay nada del 01-12 de ninguna de las dos. Si la 582761 no se mandó, ya pasó su
    fecha: el 14-12 según Cartera y el 16-12 según el motor.

**Su registro, y «actualiza el Excel con estos GI» (17-12, tarde).** Yesid no contestó lo
de la 582761. Subió su registro (`GI - GR - DEV.xlsx`, hojas GI, GR y DEV) y pidió «POR EL
MOMENTO ENTONCES ACTUALIZA EL EXCEL CON ESTOS GI SOLO LOS DE YESID NO MAS LOS DEMAS DEJALOS
TAL CUAL». Quedó en OT-10. El registro trae gestor, fecha, consecutivo y entidad, **pero no
la factura**. Lo que salió del cruce con el control de noviembre (hecho aquí, con el plan
de las 10:32):
- **Los 19 GI suyos que van en el control de noviembre ya están**, en sus 886 facturas y
  solo en sus filas: 5701, 5738, 5751, 5755, 5766, 5780, 5781, 5782, 5784, 5785, 5794,
  5795, 5796, 5803, 5808, 5826, 5829, 5882 y 5883. No hay nada que agregar.
- Los demás GI suyos (código 33) desde octubre no van en noviembre:
  - el 5595, y los del 03-11 y el 06-11 (5663, 5664, 5665, 5678, 5679 y los GR 2275 y
    2276), van en el control de octubre;
  - el 5783 es la de SALUD MIA que quedó a nombre de Karen, y se dejó así;
  - **el 5881** (Dispensario, 16-12) es el de la 583503, según su carpeta: SIMED, 17-12 a
    las 9:58. En el control esa factura tiene el 5796, porque Yesid dijo que el 5796 sí se
    usó.
- Cinco GI tienen en el control otra fecha que en el registro:

  | GI | Control (día en que se notificó) | Registro (día en que se sacó el GI) |
  |---|---|---|
  | 5751 | 25-11, GENESIS | 24-11 |
  | 5755 | 27-11, correo | 26-11 |
  | 5808 | 01-12, SIMED | 04-12 |
  | 5829 | 10-12, SIE | 09-12 |
  | 5883 | 17-12, Horus | 16-12 |

  No es error: el control lleva el día del aviso a la entidad, con su constancia (DS-21).
- **Las 9 que siguen sin GI** no tienen ninguno en el registro:
  - no hay GI suyo de SURA ni de CAPRESOCA;
  - de MUTUAL solo está el 5679, de antes de esa glosa;
  - los de SANITAS (5785), SALUD MIA (5783), FAMISANAR (5803 y 5882) y el Dispensario ya
    son de otras facturas.

  La FAMISANAR 578311 podría haber ido con el 5882, pero eso no consta. **Suman
  $ 99.935.755, y según el control vencían entre el 24-11 y el 15-12.** Si no se
  contestaron, ya están vencidas.

**Las dos correcciones (17-12, tarde).** Se le preguntó si cambiar la 583503 al GI-33-5881
(17/12) y la PPL al 01/12, y contestó «Sí, cambie las dos». Quedó en OT-10. Lo que cambia
en la hoja INICIAL de `11 NOVIEMBRE.xlsx`, solo en sus filas:

| Factura | Celda | Antes | Después |
|---|---|---|---|
| HUS0000583503 | T1719 (CONSECUTIVO GI) | GI-33-5796-2026 | GI-33-5881-2026 |
| HUS0000583503 | U1719 (FECHA NOTIFICACION) | 01/12/2026 | 17/12/2026 |
| HUS0000577048 | U1287 (FECHA NOTIFICACION) | 30/11/2026 | 01/12/2026 |

El medio (PLATAFORMA) no cambia, y la 582761 se queda con el GI-33-5796. Se le entregó
`CORREGIR_583503_Y_577048.py`:
- antes de escribir mira que esas celdas tengan lo de antes; si alguien las cambió, no
  toca nada;
- no escribe si el control está abierto, si es un libro compartido o si la hoja está
  protegida;
- guarda una copia en RESPALDO, cambia solo esas tres celdas en el XML de la hoja y compara
  el libro entero;
- reemplaza el del servidor y lo vuelve a leer.

El programa `MIS_GI_PENDIENTES.py` no sirve para esto: a propósito no escribe sobre una celda
llena (P-197).

**Cómo se probó.** Se armó una réplica del control: el original de la mañana más las 886
facturas (2.658 celdas), escritas con la misma función del programa de las 10:32. Sobre
ella:
- el ensayo no cambia nada;
- `--aplicar` cambia exactamente esas tres celdas en todo el libro, y LibreOffice lee las
  fechas: la 583503 con el GI-33-5881 y el 17/12, la 577048 con el 01/12, y la 582761
  igual;
- otra corrida dice YA ESTABA;
- con el GI de la 583503 cambiado por otra persona, con el aviso «~$» de Excel o con la
  hoja protegida, no toca nada.

**La carpeta del GI-33-5881.** Con la 583503 en el 5881, `MIS_GI_PENDIENTES.py` toma el GI
del control y ya sube esa carpeta (`Documentos\GI-33-5881-2026`, 6 archivos). Simulado con
las carpetas que dejó la corrida de las 10:32, va a `12. DICIEMBRE\DISPENSARIO
MEDICO\RESPUESTA GLOSA INICIAL\GI-33-5881-2026`, junto al 5808. Se le dio el comando con
`--aplicar --sin-control --solo GI-33-5881-2026`.

**Cómo se arman (G-58 y G-59, sin preguntar).**
- En la Bandeja nueva, «Marcar radicada» de cada factura pide el radicado, la fecha, el GI
  y la evidencia, y el motor arma `Documentos\<GI>` con SOPORTES y el `<GI>.pdf` con
  carátula.
- Así se hicieron las carpetas que sí existen, como la del GI-33-5881. El bot
  `carpeta_gi_gr.py` no sirve aquí: pide el oficio y los trámites del DGH.
- La evidencia admite PNG, JPG, PDF, ZIP, Word, Excel, TXT, JSON, XML, MSG y EML. **No
  admite CSV**: los reportes de SIAIS se suben en un ZIP.
- Después, las carpetas se suben al servidor con `MIS_GI_PENDIENTES.py --aplicar
  --sin-control --solo …`. Para el mes cuenta la fecha del control: si la PPL pasa a
  01/12, su carpeta va a diciembre.

**18-12-2026: «Seguir con los GI».**

*Por qué no corrió la corrección del 17-12.* A las 12:57 `CORREGIR_583503_Y_577048.py` dijo
«No se ve la carpeta RESPUESTA GLOSAS (GI-GR-DEV) de 2026 ni por Z: ni por \\Prime». El PC
no veía el servidor en ese momento, y no se tocó nada. Ese mismo día, el servidor de
soportes contestaba «Expiró la contraseña para esta cuenta» (bitácora 2026-12-17_1642). Si
Windows pide la clave de Z:, puede ser lo mismo, y la renueva Sistemas.

*Lo que hicieron otras sesiones el 17-12 con sus facturas* (bitácoras 1116, 1424, 1509 y
1642):
- **HUS0000582761 (Dispensario):** el robot la radicó en el SIMED a las 2:57 p. m. con el
  GI-33-5881-2026, con «Radicar igual». A las 11 a. m. seguía pendiente en el SIMED, así que
  con el GI-33-5796 no salió nada.
- **HUS0000578311 (FAMISANAR):** salió por correo desde el motor a las 14:01 con el
  GI-33-5882-2026, con «Enviar igual».
- **HUS0000585496 (SANITAS):** salió por correo a las 4:32 p. m. con el GI-33-5785-2026,
  junto con la HUS0000581265. Yesid pidió ese GI: «que salga con ese mismo».
- Cada vez que se radica una factura con un GI, el motor rehace `<GI>.pdf` y aparta el de
  antes como `<GI> (anterior AAAAMMDD HHMMSS).pdf` (`carpeta_del_gi.armar_el_pdf`). Así
  quedaron las carpetas 5881, 5882 y 5785 del PC.

*La decisión.* Se le preguntó si la 582761 pasaba en el control al GI-33-5881 con 17/12.
Escogió «Sí, al 5881 del 17-12». Quedó en OT-10. Con eso, el GI-33-5796 queda sin ninguna
factura en el control de noviembre.

*`CORREGIR_CONTROL_NOVIEMBRE.py`, versión 2026-12-18.1.* Reemplaza a
`CORREGIR_583503_Y_577048.py` y hace todo en una sola pasada: 11 celdas en 5 filas suyas de
la hoja INICIAL.

| Factura | Fila | Celdas | Antes | Después |
|---|---|---|---|---|
| HUS0000583503 | 1719 | T y U | GI-33-5796-2026, 01/12/2026 | GI-33-5881-2026, 17/12/2026 |
| HUS0000582761 | 1718 | T y U | GI-33-5796-2026, 01/12/2026 | GI-33-5881-2026, 17/12/2026 |
| HUS0000577048 | 1287 | U | 30/11/2026 | 01/12/2026 |
| HUS0000578311 | 1726 | T, U y V | vacías | GI-33-5882-2026, 17/12/2026, CORREO |
| HUS0000585496 | 1724 | T, U y V | vacías | GI-33-5785-2026, 17/12/2026, CORREO |

- Las dos últimas van en celdas vacías, con la constancia del correo (DS-21), y caben en su
  orden «ACTUALIZA EL EXCEL CON ESTOS GI SOLO LOS DE YESID».
- Si una celda no dice lo esperado (lo de «Antes», o vacía), no escribe nada y dice cuál.
  Si ya dice lo nuevo, la deja.
- La fecha que va en una celda vacía toma el formato de fecha de la columna, para que no se
  vea como un número.
- Mantiene lo demás de la versión anterior: el respaldo, el libro entero comparado celda por
  celda y la relectura al final.
- Si no ve el servidor, ahora dice qué hacer: entrar a Z: desde el Explorador y poner la
  clave si la pide.
- **Pruebas** sobre la réplica del control de las 10:32, 10 casos:
  - el ensayo no cambia nada;
  - `--aplicar` cambia exactamente esas 11 celdas en todo el libro, y LibreOffice lee las
    cinco filas con sus fechas;
  - la segunda corrida dice YA ESTABA;
  - no toca nada si otra persona cambió el GI de la 583503 o escribió otro GI en la 578311;
  - con el mismo GI ya escrito, completa lo que falta;
  - agrega en su puesto la celda que no está en el XML;
  - no toca nada con el control abierto o con la hoja protegida;
  - sin red, sale con 2 y dice qué hacer.

*`MIS_GI_PENDIENTES.py`, versión 2026-12-18.1.* Revisando su código para subir las carpetas
5881, 5882 y 5785 salieron tres fallas. Ninguna había dañado nada todavía:
- **La 5785 iba a quedar repetida.** El bot buscaba la carpeta del GI solo en el mes de sus
  fechas. Las del 17-12 pesaban más, así que la habría creado otra vez en diciembre, aunque
  ya está en noviembre desde las 10:32. Ahora busca el GI en noviembre y en diciembre, y si
  ya tiene carpeta, la completa ahí.
- **La 5882 y la 5785 no iban a subir.** El `<GI>.pdf` del servidor ya no es igual al del
  PC, porque el motor lo rehízo, y el bot no reemplaza archivos distintos: decía «DISTINTA
  EN EL SERVIDOR». Ahora, con `--completar <GI>`, si el PDF del servidor es idéntico a uno de
  los `(anterior …)` que apartó el motor en el PC, en el servidor se aparta con ese mismo
  nombre y sube el nuevo. No se borra nada. Primero copia el nuevo a un temporal: si algo
  falla, el de antes vuelve a su nombre. Si el PDF del servidor no es ninguno de esos, sigue
  sin tocarse.
- **Los PDF `(anterior …)` se iban a subir**, entre ellos el del 5881 que nombraba la factura
  de FOMAG. Ahora no se suben.

Otros cambios:
- Una carpeta no sube si trae una factura de sus filas que en el control no tiene ese GI, de
  otro GI o sin GI resuelto. Antes solo miraba las de otro GI. Las facturas de otras
  personas no cuentan: la 581265 va en la carpeta del 5785.
- Para el mes manda la fecha que ya tiene el control.
- El GI pedido con `--solo` que ninguna fila tiene sale «SIN FACTURAS EN EL CONTROL»; antes
  no salía.
- Con `--solo`, en pantalla sale el porqué de cada carpeta.
- En lo que trae de la bitácora (CONOCIDO):
  - la 582761 y la 583503 van con el GI-33-5881 (17-12, PLATAFORMA);
  - la PPL va con 01/12 y PLATAFORMA;
  - la 578311 va con el 5882 y la 585496 con el 5785, las dos con 17/12 y CORREO.

**Pruebas del bot.**
- Con el control ya corregido y las tres carpetas como quedaron el 17-12:
  - la 5881 sale NUEVA en diciembre, con 5 archivos y sin los `(anterior …)`;
  - la 5882 y la 5785 salen INCOMPLETA, y la 5785 en noviembre;
  - con `--completar` quedan completas, cada PDF viejo apartado con su nombre, y en diciembre
    no aparece ninguna 5785;
  - la segunda corrida dice YA ESTA.
- Con el control sin corregir, la 5881 sale SIN FACTURAS EN EL CONTROL y no sube.
- Si alguien editó el PDF del servidor, sale DISTINTA y no lo toca.
- Si el nombre del apartado ya existe, no aparta nada.
- Si la red se cae en el último paso, el PDF de antes vuelve.
- Los casos del 17-12 dan lo mismo que con la versión 5, salvo lo que cambió a propósito:
  - 880 LISTO y 7 SIN GI;
  - la PPL con 01/12;
  - el 5796 ya no sale;
  - en el PC de ensayo, la 5881 con la factura de FOMAG no sube.

*Lo que no cuadra, para que lo sepa Yesid.* La HUS0000581265 de SANITAS está en el control a
nombre de MARICELA ROJAS, con el GI-25-5864-2026 del 14-12 por correo. El 17-12 salió otra vez
en el correo del GI-33-5785. No se tocó, porque no es de sus filas. Puede que SANITAS haya
recibido dos respuestas para esa factura.

**La corrección del control, en el PC (18-12, 11:07).** Yesid corrió
`CORREGIR_CONTROL_NOVIEMBRE.py`, primero el ensayo y después con `--aplicar`. Entró por
\\Prime y dijo «LISTO: 11 celda(s) cambiadas y nada mas; se volvio a leer el control».
Las 11 celdas son las de la tabla de arriba, y el respaldo del control de antes quedó en
`Documentos\MIS GI PENDIENTES 18-12-2026\RESPALDO\11 NOVIEMBRE (antes de corregir) 18-12-2026
110726.xlsx`.

**Un error del bot que no se había visto: leía otra base del motor.** En la misma pantalla,
`COMPARAR_LA_BASE.cmd` mostró que la base del motor es `data\motorglosas.db`.
`MIS_GI_PENDIENTES.py` leía `glosas.db`, en la raíz del repositorio:
- esa base es vieja y está vacía; según `tools/contar_glosas_por_familia.py`, en el PC hay
  un `glosas.db` de 0 bytes;
- por eso la corrida del 17-12 a las 10:32 dijo «0 glosas con un consecutivo suyo (-33-)»;
- lo radicado con «Marcar radicada» nunca contó como evidencia, y el bot siguió sin avisar.

Lo que se escribió esa mañana salió de las otras fuentes: la bitácora, la copia del 09-12,
los pantallazos y las carpetas.

Lo que cambia en la versión 2026-12-18.2:
- lee `data\motorglosas.db`; si no está, `glosas.db` solo si no está vacía. Dice en pantalla
  cuál leyó, y con `--base` se le puede dar otra;
- lo que el motor radicó antes de la FECHA NOTIFICACION OBJECIÓN de esa fila no cuenta, porque
  es de otra glosa. Es la misma regla que ya tenían las carpetas y el registro. Así, la 572027
  de MUTUAL no toma el GI-33-5679 del 06-11, que es de octubre.

Las pruebas pasaron igual que antes:
- en el PC de ensayo, la base viva en `data\motorglosas.db` y un `glosas.db` vacío en la raíz;
- leyó 10 glosas con GI suyo;
- la 572027 siguió SIN GI;
- los casos del 17-12 dieron lo mismo.

En el PC, al correr el bot, la sección «2. La base del motor» debe decir
`C:\motor-glosas\repo\data\motorglosas.db`, con más de 0 glosas.

**Las tres carpetas, en el servidor (18-12, de 11:14 a 11:21).** Yesid corrió lo que seguía,
antes de que le llegara la versión .2 del bot:
- `tools\rearmar_el_pdf_del_gi.py --gi GI-33-5881-2026`:
  - la carátula nombra 2 facturas, la 582761 y la 583503;
  - SOPORTES tiene 4 archivos, el pantallazo y el PDF de cada una;
  - con `--aplicar` quedó `GI-33-5881-2026.pdf` de 77 hojas, y el de antes se apartó como
    `GI-33-5881-2026 (anterior 20261218 111429).pdf`.
- `MIS_GI_PENDIENTES.py` 2026-12-18.1, primero el ensayo y después con `--aplicar --sin-control
  --solo GI-33-5881-2026 GI-33-5882-2026 GI-33-5785-2026 --completar GI-33-5882-2026
  GI-33-5785-2026`. Salió como en las pruebas:
  - la **5785** se completó donde estaba, en `11. NOVIEMBRE\SANITAS\RESPUESTA GLOSA INICIAL`:
    6 archivos, y el PDF viejo apartado como «GI-33-5785-2026 (anterior 20261217 163225).pdf»;
  - la **5881** quedó nueva en `12. DICIEMBRE\DISPENSARIO MEDICO\RESPUESTA GLOSA INICIAL`, con
    5 archivos y sin los `(anterior …)`;
  - la **5882** se completó en `12. DICIEMBRE\FAMISANAR\RESPUESTA GLOSA INICIAL`: 4 archivos, y
    el PDF viejo apartado como «GI-33-5882-2026 (anterior 20261217 140143).pdf»;
  - en las tres dijo «YA ESTA COMPLETA EN EL SERVIDOR … se volvio a leer cada archivo».

  Esa versión leía la base vacía («0 glosas»). Para estas tres no cambió nada, porque el bot
  las decide con el control, que ya estaba corregido.
- La sección 4 dijo 888 YA ESTA LLENA, 5 SIN GI y **2 POR CONFIRMAR**. POR CONFIRMAR quiere decir
  que el GI sale solo de una carpeta del PC, sin la constancia. Ayer, a las 10:32, eran 9 SIN
  GI y ninguna POR CONFIRMAR: dos de las 7 que quedan aparecen ahora en una carpeta. Falta ver
  cuáles, con el plan de la versión .2, que además lee el motor.

**El ensayo completo de las 11:32 (18-12), todavía con la versión .1.**
- Todas las carpetas de sus GI que están en el PC ya están en el servidor. Las únicas que
  faltan son las 4 que no están en el PC: 5781 (noviembre), 5782, 5794 y 5795 (diciembre).
- Las 5664, 5665, GR 2275 y GR 2276 siguen «YA ESTA, CON OTRA VERSION», como el 17-12, y no
  se tocan.
- Siguen las 2 POR CONFIRMAR, y el plan de la versión .2 todavía no se ha corrido. Lo más
  probable es que el navegador haya guardado la .2 como `MIS_GI_PENDIENTES (1).py`, sin
  reemplazar la .1. Se le dio un comando que busca la .2 en Descargas, la deja con el nombre
  de siempre y corre el ensayo.

**El ensayo con la versión .2 (18-12, 11:43).** Yesid bajó otra vez la .2 y subió al chat
`PARA SUBIR AL CHAT.zip`, que trae el plan y el registro de la corrida.
- El bot leyó `C:\motor-glosas\repo\data\motorglosas.db`: **22 glosas con un GI suyo**. La
  base vacía de antes daba 0.
- **Las 2 POR CONFIRMAR eran las de SALUD MIA**, la HUS0000586304 ($ 3.397.900) y la
  HUS0000586319 ($ 2.853.000). El motor las tiene radicadas el 17-12 por correo con el
  GI-33-5783-2026, y con eso salen LISTO: GI-33-5783-2026, 17/12/2026, CORREO.
- Ese GI es el mismo de la HUS0000577180, a nombre de Karen, que salió el 01-12. La carpeta
  `Documentos\GI-33-5783-2026` trae las tres facturas, 11 archivos. El plan la sube NUEVA a
  `12. DICIEMBRE\FUNDACION SALUD MIA\RESPUESTA GLOSA INICIAL`.
- El 17-12 Yesid había dicho de esa carpeta «No la suba», cuando solo tenía la de Karen. Se le
  volvió a preguntar y escogió **«Súbala completa»**. Quedó en OT-10.
- **Quedan 5 sin GI**, y de ninguna hay rastro de respuesta: no están en el motor, no tienen
  carpeta en el PC y no aparecen en su registro. Suman $ 26.816.754, y según el control todas
  ya vencieron:

  | Factura | Entidad | Valor | Venció |
  |---|---|---|---|
  | HUS0000574667 | Dispensario | $ 13.103.741 | 24-11 |
  | HUS0000574679 | Dispensario | $ 6.043.672 | 25-11 |
  | HUS0000574652 | SURA | $ 263.500 | 27-11 |
  | HUS0000572027 | MUTUAL SER | $ 3.986.934 | 03-12 |
  | HUS0000580908 | CAPRESOCA | $ 3.418.907 | 11-12 |

  La carpeta del GI-33-5679 de la 572027 es del 06-11, de antes de su glosa (24-11), y no
  cuenta.
- La 582761 y la 583503 avisan que la copia del 09-12 decía 5796. El control dice 5881 y no se
  toca.

**SALUD MIA, en el control y en el servidor (18-12, 11:53).** Yesid corrió
`MIS_GI_PENDIENTES.py --aplicar --solo GI-33-5783-2026`, con la versión .2, y subió el ZIP:
- en el control de noviembre escribió **6 celdas en 2 facturas**:
  - fila 1727, HUS0000586304: GI-33-5783-2026, 17/12/2026, CORREO;
  - fila 1728, HUS0000586319: GI-33-5783-2026, 17/12/2026, CORREO.

  El respaldo del control de antes quedó en `Documentos\MIS GI PENDIENTES
  18-12-2026\RESPALDO\11 NOVIEMBRE (antes) 18-12-2026 115348.xlsx`;
- subió la carpeta **GI-33-5783-2026 completa**, 11 archivos, a `12. DICIEMBRE\FUNDACION SALUD
  MIA\RESPUESTA GLOSA INICIAL`, y la volvió a leer: «YA ESTA COMPLETA EN EL SERVIDOR».

**Cómo queda el control de noviembre:** 890 de sus 895 facturas tienen GI. Faltan las 5 de la
tabla de arriba, de las que no hay rastro de respuesta. Todas las carpetas de sus GI que están
en el PC ya están en el servidor; faltan solo las 4 que no están en el PC (5781, 5782, 5794 y
5795).

**PPL y POSITIVA, primer intento (18-12, 12:07).** Yesid corrió `MIS_GI_PENDIENTES.py
--aplicar --sin-control --solo GI-33-5782-2026 GI-33-5794-2026` y subió el ZIP. Las dos salieron
«NO ESTA EN EL PC» y no se subió nada. En su PC no hay carpeta ni ZIP de esos GI, y el motor
sigue con 22 radicadas con GI suyo, sin la 577048 ni la 573099. Falta el paso de la Bandeja:
«Marcar radicada» con el GI y la evidencia, que es el que arma `Documentos\<GI>`. El control
no cambió: 890 con GI y 5 sin GI.

**PPL y POSITIVA, en el servidor (18-12, 13:24).** Yesid hizo «Marcar radicada» de las dos
en la Bandeja, con el GI como número y la fecha 01/12/2026. El motor quedó con 24 radicadas
con GI suyo. Después corrió `MIS_GI_PENDIENTES.py --aplicar --sin-control --solo
GI-33-5782-2026 GI-33-5794-2026` y subió al chat los dos ZIP de las carpetas y el del plan.
- **GI-33-5782-2026 (PPL), completa.** Quedó nueva en `12. DICIEMBRE\PPL\RESPUESTA GLOSA
  INICIAL`, con 3 archivos, y se volvió a leer cada uno:
  - el `GI-33-5782-2026.pdf`, con la carátula «1 factura, 11 folios». HUS0000577048: objetado
    $ 4.791.295, aceptado $ 0 y no aceptado $ 4.791.295;
  - en SOPORTES, el `HUS0000577048.pdf` y el ZIP con los reportes de SIAIS del 01-12.
- **GI-33-5794-2026 (POSITIVA), incompleta.** Quedó nueva en `12. DICIEMBRE\POSITIVA\RESPUESTA
  GLOSA INICIAL`, pero con un solo archivo: el Excel `RESPUESTAS_POSITIVA_HUS0000573099.xlsx`.
  - No va el `ESTADO DE GLOSA INICIAL HUS573099.pdf`, que es la constancia.
  - Tampoco hay `GI-33-5794-2026.pdf`, porque el Excel no entra en el PDF del GI y no había
    otro archivo.

*De paso, en la misma pantalla (es de otro frente).* El registro del motor muestra que hoy, a
las 9:22 y a las 10:38, se quedó sin conexiones a la base: tenía las 15 ocupadas, y durante
uno o dos minutos devolvió error 500 en muchas pantallas. Las que más las retenían:
- `/notificaciones/badge`, hasta 162 s;
- `/preauditoria/consolidado`, 129 s;
- `/preauditoria/fuentes/resumen`, 65 s.

`COMPARAR_LA_BASE.cmd` dio «IGUAL AL MODELO». No se trabajó aquí: es del chat que vigila las
conexiones.

#### PENDIENTE

- ~~Que Yesid corra el ensayo y suba el ZIP~~: hecho a las 09:56 (arriba).
- ~~El piloto en el servidor real~~: hecho a las 10:23 (arriba).
- ~~La corrida completa~~: hecha a las 10:32, con la versión 3 (arriba).
- ~~Que Yesid corra `ARREGLAR_CARPETA_5784.py`~~: hecho a las 10:57 (arriba).
- ~~La búsqueda de los pantallazos de la HUS0000559276 y la HUS0000570220~~: hecha
  (arriba).
- ~~Que Yesid copie los dos pantallazos a SOPORTES y los suba~~: hecho a las 11:15 (arriba).
- ~~Que Yesid busque la HUS570220 en VCO~~: no hace falta. Él decidió «DEJALE ESTE
  GI-33-5701» (17-12): queda como está.
- El PDF del GI-33-5701 tiene 806 páginas, en el PC y en el servidor. Cambiarlo por uno de
  808 sería reemplazar un archivo del servidor: lo decide Yesid.
- ~~Que reemplace `MIS_GI_PENDIENTES.py` por la versión 2026-12-17.5~~: hecho (la corrida
  de las 11:15 ya es la 5).
- Armar las carpetas de los GI-33-5781, 5782, 5794 y 5795, que no están en su PC. La del
  5796 ya no va: desde el 18-12 no tiene factura. Yesid escogió hacerlas (17-12), y la
  búsqueda ya se hizo (arriba).
  - Se arman con «Marcar radicada» de la Bandeja (G-58).
  - Se suben con `MIS_GI_PENDIENTES.py --aplicar --sin-control --solo …`.
  - PPL y POSITIVA tienen evidencia en su PC. A BOLÍVAR y SEGUROS DEL ESTADO les falta la
    constancia del envío.
- ~~Que Yesid diga si la HUS0000582761 se mandó al SIMED~~: el robot la radicó el 17-12 a
  las 2:57 p. m. con el GI-33-5881, y Yesid escogió «Sí, al 5881 del 17-12» (18-12).
- **Urgente:** las que siguen sin GI. Eran 9; la 578311 y la 585496 ya salieron (17-12).
  Quedan 7: SURA 574652, las dos parciales del Dispensario (574667 y 574679), CAPRESOCA
  580908, MUTUAL SER 572027 y SALUD MIA 586304 y 586319. Su registro no tiene GI para
  ninguna. De las de SALUD MIA, que vencían el 17-12, no hay constancia de envío: la última
  nota (17-12, 4:45 p. m.) dice que faltaba la salida del PC.
- ~~Que Yesid diga si la 583503 pasa al GI-33-5881 y la PPL al 01/12~~: «Sí, cambie las
  dos» (17-12).
- **En el PC, en este orden** (18-12):
  1. ~~entrar a Z: desde el Explorador, para que el PC vea el servidor~~: el 18-12 entró
     por \\Prime;
  2. ~~`CORREGIR_CONTROL_NOVIEMBRE.py`, primero el ensayo y después `--aplicar`~~: hecho a
     las 11:07, LISTO, 11 celdas (arriba);
  3. ~~`tools\rearmar_el_pdf_del_gi.py --gi GI-33-5881-2026`~~: hecho a las 11:14, 2
     facturas y 77 hojas (arriba);
  4. ~~subir las carpetas 5881, 5882 y 5785~~: hecho a las 11:21, las tres completas y
     revisadas (arriba). Lo que sigue de este paso quedó como referencia:
     `MIS_GI_PENDIENTES.py` versión 2026-12-18.2 (no la .1, que lee la base vacía) con
     `--sin-control --solo GI-33-5881-2026
     GI-33-5882-2026 GI-33-5785-2026`. En el ensayo, la 5881 debe salir NUEVA y las otras
     dos INCOMPLETA, la 5785 en noviembre. Después, lo mismo con `--aplicar` y
     `--completar GI-33-5882-2026 GI-33-5785-2026`. Si en la sección 4 las SIN GI son menos
     de 7, el motor trae un GI para alguna: mirarlo antes de cualquier corrida sin
     `--sin-control`.
- ~~La fecha de la PPL HUS0000577048~~: va a 01/12/2026 con la corrección de arriba.
- ~~Que diga qué pasó con el GI-33-5796-2026~~: «El 5796 sí se usó» (17-12). Desde «Sí, cambie
  las dos» va solo en la 582761; la 583503 pasa al GI-33-5881.
- La corrección del GI de la HUS0000585876 en el motor (5881 → 5883), con
  `tools/corregir_el_gi.py`, si el motor todavía la tiene con el 5881. El control y la
  carpeta ya van con el 5883.
- ~~Las 2 POR CONFIRMAR~~: son las de SALUD MIA, con el GI-33-5783. Quedaron en el control
  y en el servidor a las 11:53 (arriba).
- **Las 5 sin GI ($ 26.816.754, vencidas):** que Yesid diga si alguna se contestó por fuera.
  Si no, quedan sin respuesta.
- **Las 4 carpetas que faltan (5781, 5782, 5794 y 5795).** Yesid pidió el 18-12 «Armar PPL y
  POSITIVA», que son las que tienen evidencia. Se arman con **«Marcar radicada» de la Bandeja**
  (G-58), no con «Ya las radiqué» de «Por entidad»:
  - «Ya las radiqué» (`radicar_por_entidad.lo_que_frena`) no deja pasar un escrito NO LISTO, y
    necesita el PDF radicable del escrito. Estas dos se contestaron por fuera del motor;
  - «Marcar radicada» acepta la glosa sin respuesta en el motor, con un motivo (PN-69). Después
    pide el GI y la evidencia (`/glosas/{id}/carpeta-gi`), y arma `Documentos\<GI>`;
  - ni la PPL («… LA PREVISORA S.A. PPL 2024», sin «FOMAG») ni POSITIVA tienen robot en el motor
    (`radicacion_eps._PISTAS_PORTAL`), así que esa ventana no envía nada.

  Qué va en cada una:
  - PPL 577048: GI-33-5782-2026, fecha 01/12/2026. Evidencia: `HUS0000577048.pdf` y los CSV
    de SIAIS, en un ZIP, porque la ventana no recibe CSV;
  - POSITIVA 573099: GI-33-5794-2026, fecha 01/12/2026. Evidencia: `ESTADO DE GLOSA INICIAL
    HUS573099.pdf` y `RESPUESTAS_POSITIVA_HUS0000573099.xlsx`. Si el estado del portal dice
    otra fecha, se avisa antes de seguir, porque el control dice 01/12;
  - en «N° de radicado de la entidad» va el número del portal, si la evidencia lo trae. Si no,
    el GI, como hace el motor con el correo cuando la entidad no da número. Esto lo propuso
    Claude;
  - después se suben con `MIS_GI_PENDIENTES.py --sin-control --solo GI-33-5782-2026
    GI-33-5794-2026`, primero el ensayo.
  - ~~PPL~~: completa en el servidor (13:24).
  - **POSITIVA, por completar:**
    1. ~~abrir el `ESTADO DE GLOSA INICIAL HUS573099.pdf`~~. Yesid lo miró, y a la pregunta
       de si muestra la respuesta del 01-12 contestó «Sí, del 01-12» (18-12). Cuadra con el
       control. Falta agregarlo con «Carpeta del GI» de la ficha (GI-33-5794-2026), que arma
       también el PDF del GI;
    2. subir lo nuevo con `MIS_GI_PENDIENTES.py --aplicar --sin-control --solo
       GI-33-5794-2026 --completar GI-33-5794-2026`;
    3. si el estado del portal dice otra fecha, o no está, decide Yesid.
  - BOLÍVAR y SEGUROS DEL ESTADO no tienen constancia del envío: lo decide Yesid.
- La HUS0000581265 de SANITAS (de MARICELA ROJAS en el control, GI-25-5864 del 14-12) salió
  otra vez el 17-12 en el correo del GI-33-5785. Que Yesid vea si SANITAS recibió dos
  respuestas para esa factura.
- La carpeta del GI-33-5678 sigue esperando el nombre y el cargo de quien firma (11-11).

#### LO QUE SIGUE

1. ~~El arreglo de la carpeta del GI-33-5784~~: hecho a las 10:57.
2. ~~Las 2 facturas del GI-33-5701 sin archivo en la carpeta~~: subidas a las 11:15. La
   HUS570220 queda en el GI-33-5701-2026 por decisión de Yesid.
3. Si el trabajo se repite el mes que viene, volver el programa un bot del repositorio, con
   sus pruebas. Lo que trae de la bitácora (CONOCIDO) iría a un archivo aparte del PC. La
   carpeta de la entidad se buscaría sin mirar los espacios desde el principio.

#### CHANGELOG

- Sin cambios de código en el repositorio.
- `docs/DECISIONES_DEL_AUDITOR.md`: en OT-10, la nota del 17-12 con las palabras de Yesid
  (los GI van directo al control del servidor, «El 5796 sí se usó» y «DEJALE ESTE
  GI-33-5701» para la HUS0000570220) y lo que aplicó Claude, marcado como suyo.
- Entregables en el chat: `MIS_GI_PENDIENTES.py`, versiones 2026-12-17.1 a .5, y
  `ARREGLAR_CARPETA_5784.py`, versión 2026-12-17.1. La copia de trabajo y los ensayos están
  en la carpeta temporal de esta sesión (`gigr_scripts/`, `gigr_arreglo/`, `gigr_prueba/` y
  `gigr_prueba2/`).
- La versión 5 busca la carpeta de la entidad también con las palabras pegadas
  (`_es_de()` en `carpeta_de_la_entidad()`), solo para las claves de dos palabras.
- 18-12: `docs/DECISIONES_DEL_AUDITOR.md`, en OT-10, «Sí, al 5881 del 17-12» para la
  HUS0000582761, y la 578311 y la 585496 en celdas vacías, marcado como lo que aplicó Claude.
- 18-12, entregables en el chat:
  - `CORREGIR_CONTROL_NOVIEMBRE.py`, versión 2026-12-18.1. `CAMBIOS` admite la celda vacía
    (`None`). `cambiar_celda` agrega la celda que no está en el XML y le da a la fecha el
    estilo de fecha de la columna (`_estilo_de_fecha`).
  - `MIS_GI_PENDIENTES.py`, versiones 2026-12-18.1 y .2. La .2 trae `base_del_motor()`,
    `--base`, y en `decidir` el filtro de lo radicado en el motor antes de la glosa
    (`motor_f`). La .1 trae:
    - `planear_carpetas` busca el GI en todos los meses;
    - `CarpetaPC.anteriores`, `PlanCarpeta.apartar` y `_cambiar_el_pdf_del_gi`;
    - `asignada` pasa a ser un conjunto por factura, y las ajenas se miden contra
      `de_sus_filas`;
    - el plan «SIN FACTURAS EN EL CONTROL» y el detalle en pantalla con `--solo`;
    - en el mes manda la fecha del control;
    - lo nuevo de CONOCIDO.
  - Copia de trabajo y pruebas: `gigr_v6/` de la carpeta temporal:
    - `probar_corregir.sh`, `probar_v6.sh` y `armar_ensayo_v6.py`;
    - `regresion/`, con los casos del 17-12 corridos con la versión 5 y con la 6.
