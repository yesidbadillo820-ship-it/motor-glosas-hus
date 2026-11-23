# Guía: `expedientes_adres.py` — el expediente de cada factura del ADRES, sin tocar los originales

Revisa un paquete del ADRES completo y deja, en una **carpeta aparte**, los
archivos finales de cada factura:

```
<resultados>\<RESPONSABLE>\<HUS######>\
    680010079201_HUS######_EPICRIS.pdf   portada + respuesta a glosa + soportes, en el orden del área
    680010079201_HUS######_FACTURA.pdf   factura + detallado + representación gráfica + nota crédito
    680010079201_HUS######_FACTURA.xml   el XML, copiado tal cual
<resultados>\CONTROL_EXPEDIENTES.xlsx        una fila por factura, y el resumen
<resultados>\INVENTARIO_EXPEDIENTES.json     lo que se vio dentro de cada archivo
<resultados>\LEEME - EXPEDIENTES ADRES.txt   qué es la carpeta, las cuentas y lo pendiente
```

Son los mismos tres archivos de una carpeta «…-OK» del paquete (AD-18).

Lo pidió Yesid el 17-11-2026 para el paquete 31112: «sin modificar las carpetas
originales», el resultado «en una carpeta de resultados separada», y «es
preferible dejar una factura pendiente de revisión que generar un PDF con
documentos de otra factura». Ese mismo día precisó tres cosas:

- la respuesta a glosa está en `RTA_ADRES_EVIDENCIAS`, dentro del paquete;
- «esa va en la portada debe ir»: la portada es «1.RESPUESTA A GLOSA»,
  «2.HISTORIA CLINICA», «3.AYUDAS DIAGNOSTICAS»…;
- «quitarle la portada vieja que tienen las carpetas que tienen ok y dejar las
  nuevas con su respuesta y todo»;
- y, cuando vio que los finales estaban en la carpeta de resultados y no en el
  servidor: «necesito que los cambios queden aca», con la ruta de
  `4. SOPORTES`. De ahí sale `--publicar` (más abajo);
- y cuando ya vio los folios nuevos en las carpetas, con los soportes sueltos
  todavía al lado: «cuando ya quede todo okay dejar todo limpio y solo dejar
  los archivos que pedi y eliminar el resto». De ahí sale `--limpiar`.

## En qué se diferencia de `unir_soportes_adres.py`

| | `unir_soportes_adres.py` | `expedientes_adres.py` |
|---|---|---|
| Dónde escribe | Dentro de la carpeta del gestor | Solo en la carpeta de resultados |
| Los soportes | Les cambia el nombre (los numera) | No los toca: solo los lee |
| Cómo sabe qué es cada PDF | Por el nombre | Por el nombre y por lo que trae adentro |
| Un folio que ya unió el gestor | Lo toma por una epicrisis suelta | Lo reconoce por su portada, y le pone la portada nueva con la respuesta |
| Qué entrega además | Un CSV archivo por archivo | El control por factura, con estado y validación |

El bot de siempre sigue sirviendo para una carpeta recién bajada. Este es para
un paquete donde los gestores ya unieron parte de los folios a mano.

## Las carpetas que lee

Se le da la carpeta del paquete y él las busca:

| Carpeta | Qué trae |
|---|---|
| `4. SOPORTES\<RESPONSABLE>\<HUS######…>\` | Lo que juntó cada gestor. La carpeta puede llamarse `HUS461890-OK` |
| `2.FACTURA-XML\` | `680010079201_HUS######_FACTURA.pdf` y su `.xml` |
| `DETALLADOS\` | El detallado sin lo aceptado, en PDF, y el `CUADRE_SIN_ACEPTADO_*.xlsx` |
| `RTA_ADRES_EVIDENCIAS\` | La respuesta a glosa de cada factura: `RTA_ADRES_HUS######.pdf` |

Primero busca la que se llama **exactamente así**. Si no está, la que se llame
parecido (`3. SOPORTES`, `4.FACTURAS CON XML`). Si hay dos parecidas y ninguna
exacta, no adivina: pide que se le diga con `--soportes`, `--facturas-xml`,
`--detallados` o `--respuestas`. A esas opciones se les puede dar la ruta
completa o solo el nombre de la carpeta dentro del paquete
(`--soportes "4. SOPORTES"`).

**Si el paquete tiene carpeta de respuestas, cada folio lleva la suya.** La
factura que no tenga su `RTA_ADRES_HUS######.pdf` queda pendiente. Si el
paquete no tiene esa carpeta, los folios se arman sin la respuesta y la
pantalla lo dice.

**En `DETALLADOS` tienen que estar los PDF del detallado sin lo aceptado y el
CUADRE.** Son los del ZIP `DETALLADOS_SIN_ACEPTADO_ADRES_31112_13-11-2026.zip`:
la carpeta `DETALLADOS_31112_PDF` y el `CUADRE_SIN_ACEPTADO_31112.xlsx`. Con el
CUADRE el bot comprueba que el detallado sea el vigente. Sin él lo dice en la
fila de cada factura («no se comprobó que el detallado sea el de sin lo
aceptado»).

## Cómo se corre

Sesión normal, sin administrador, con el Python del motor (ya trae lo que
necesita). En el servidor **solo lee**; escribe en la carpeta de `--salida`.

```
cd C:\motor-glosas\repo

REM 1) SIMULACIÓN: mira todo y deja el CONTROL, el INVENTARIO y el LÉAME. No arma nada.
venv\Scripts\python.exe tools\expedientes_adres.py --paquete "\\Prime\servidor_cartera_glosas\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\1-INFORMACION GESTORES\00.00PROYECTO ADRES ADRES\2026\7.PAQUETE 31112*" --salida "D:\USUARIO CARTERA\Documents\ADRES 17-11-2026\EXPEDIENTES_31112"

REM 2) PILOTO: arma tres facturas, una de cada estado.
… el mismo comando, con  --piloto 3 --aplicar

REM 3) TODO el paquete.
… el mismo comando, con  --aplicar

REM 4) Como se corre desde el 17-11-2026: arma, deja los finales en la carpeta
REM    de cada factura y saca de ahí lo demás (lo guarda; no lo borra).
… el mismo comando, con  --aplicar --publicar --limpiar
```

La primera línea de la pantalla dice `Expedientes del ADRES · versión
20-11-2026-H`. Si dice otra, el PC todavía no tiene esta versión: se corre
`C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal).

Al terminar, la pantalla trae:
- las cuentas, con el número adelante;
- las facturas **pendientes**, una por una, con su motivo completo;
- los **avisos** agrupados (cuántas facturas y cuáles).

Con pegar la pantalla en el chat basta para saber qué pasó, sin abrir el Excel.

El asterisco en `7.PAQUETE 31112*` es a propósito: el nombre de esa carpeta
lleva dos espacios seguidos, que al copiar y pegar se pierden.

La primera vez tiene que abrir todos los PDF del servidor: puede tardar varios
minutos, y va mostrando en qué factura va. Las corridas siguientes no vuelven a
abrir los que no cambiaron.

| Opción | Para qué |
|---|---|
| `--paquete` | La carpeta del paquete (acepta `*`) |
| `--salida` | La carpeta de resultados. Tiene que quedar **fuera** del paquete |
| `--aplicar` | Armar de verdad. Sin esto solo simula |
| `--publicar` | Además, dejar los finales en la carpeta de cada factura, dentro de `4. SOPORTES`. Va con `--aplicar` |
| `--limpiar` | Además, dejar en la carpeta de cada factura completa **solo** sus finales. Lo demás se guarda aparte; no se borra. Va con `--aplicar --publicar` |
| `--piloto N` | Armar solo N facturas, una de cada estado mientras alcance |
| `--solo HUS1,HUS2` | Armar solo esas facturas. El control sigue trayendo todo el paquete |
| `--respuestas` | La carpeta de las respuestas a glosa, si no es `RTA_ADRES_EVIDENCIAS` |
| `--notas` | Carpeta con las notas crédito en PDF |
| `--cuadre` | El `CUADRE_SIN_ACEPTADO`, si no está dentro de `DETALLADOS` |
| `--anuladas` | El Excel con la hoja de facturas anuladas, si no es el `ReporteGlosasReclamPJ…` de la carpeta `SOPORTES` del paquete |
| `--prefijo` | El código del prestador, si los archivos no lo traen en el nombre |

Se puede correr las veces que haga falta, y se puede cortar: lo ya mirado y lo
ya armado no se pierden. Lo que ya está armado y no cambió no se arma otra vez;
se vuelve a comprobar.

## Dejar los finales en la carpeta de los gestores (`--publicar`)

Sin `--publicar` el bot no escribe nada en el paquete: los finales quedan solo
en la carpeta de resultados. Con `--publicar`, además:

- los finales **comprobados** de cada factura se copian a su carpeta de
  `4. SOPORTES` (la misma del gestor: `CAROLINA\HUS461890-OK\`);
- cada archivo se copia con otro nombre, se compara con el de la carpeta de
  resultados y solo entonces toma su nombre;
- el archivo que había con ese nombre **no se borra**: pasa a una carpeta
  hermana de `4. SOPORTES`, llamada `4. SOPORTES - ANTERIOR <fecha>`, con la
  misma carpeta y el mismo nombre. Si ahí ya hay uno, el nuevo queda como
  «nombre (2)»: lo guardado nunca se pisa;
- los demás archivos de la carpeta (los soportes sueltos, los apuntes) no se
  tocan;
- de una factura pendiente se publica el folio que sí quedó armado y
  comprobado (ver «Cada folio por su lado»). El otro sigue como lo dejó el
  gestor. Si no se armó ninguno, no se publica nada;
- con `--piloto` o `--solo`, solo se publican esas.

Si se corre otra vez, lo que ya quedó igual no se vuelve a copiar ni a guardar.
La factura sale entonces en estado 1 (completa), porque su carpeta ya tiene el
folio con la portada nueva.

Si un archivo está abierto en un visor, Windows no deja reemplazarlo: esa
factura no se publica, el archivo del gestor queda en su sitio y el control lo
dice. Se cierra el visor y se corre otra vez. Pasa lo mismo con la «Vista
previa» del Explorador de Windows: mientras muestra un PDF, lo tiene ocupado.

Para devolver una carpeta a como estaba: se pasan a mano los archivos de
`4. SOPORTES - ANTERIOR <fecha>` a su carpeta, encima de los nuevos.

En la corrida siguiente, el bot no confunde la carpeta de lo anterior con la de
soportes (versión `20-11-2026-H`). Antes sí lo hacía cuando la de soportes no se
llamaba exactamente `4. SOPORTES`. En el 31126 se llama `4.SOPORTES RADICA
INICIAL`, y la corrida de las demás facturas, después del piloto, se frenaba con
«hay 2 carpetas que pueden ser «4. SOPORTES»». Con una versión anterior se le
da la carpeta con `--soportes`.

## Dejar la carpeta solo con los finales (`--limpiar`)

Lo pidió Yesid el 17-11-2026: «cuando ya quede todo okay dejar todo limpio y
solo dejar los archivos que pedi y eliminar el resto». Con `--limpiar`, en la
carpeta de cada factura quedan solo:

- `…_EPICRIS.pdf`
- `…_FACTURA.pdf`
- `…_FACTURA.xml`
- y el `…_FACOSTE.pdf` con su `.xml`, en las que tienen factura del proveedor.

Lo demás —los soportes sueltos, que ya están dentro de los folios; las notas
sueltas; los apuntes— **no se borra**: pasa a `4. SOPORTES - ANTERIOR <fecha>`,
con su misma carpeta y su mismo nombre. (Eso lo propuso Claude: el pedido decía
«eliminar», y el de la mañana, «No eliminar archivos». Así el que borra es el
auditor, de una sola vez y cuando ya revisó.)

- **Solo se limpia la factura COMPLETA**: los dos folios armados y comprobados,
  y ya puestos en su carpeta. Una pendiente queda como estaba.
- Antes de sacar nada, mira que los finales de la carpeta sean los comprobados.
  Si alguno no lo es, no saca nada y lo avisa.
- Primero decide todo lo que sale y después lo mueve. Solo sale lo que está en
  la carpeta de esa factura.
- Nunca pisa lo que ya hay en la carpeta de lo anterior: el segundo queda como
  «nombre (2)».
- Las subcarpetas que quedan vacías se quitan. La carpeta de la factura no.
- Si un archivo está abierto, se queda donde está y el control lo dice: se
  cierra y se corre otra vez.
- Sirve para lo ya publicado: si los finales quedaron en una corrida anterior,
  la corrida con `--limpiar` los comprueba de nuevo y limpia.

La hoja **LIMPIEZA** del control dice, archivo por archivo, dónde estaba y
dónde quedó guardado. El `LEEME` de la carpeta de resultados lo cuenta también.

Para borrar de una vez lo que salió (no tiene vuelta atrás; en el servidor no
hay papelera):

```
Remove-Item -Path "…\7.PAQUETE 31112*\4. SOPORTES - ANTERIOR 17-11-2026" -Recurse -Force
```

**Antes de borrar `4. SOPORTES - ANTERIOR <fecha>`**: ahí queda también lo que
no entró a ningún folio (una nota suelta que no es la del folio, un XML que no
es el de la factura). Esos salen en los avisos del control. Lo demás de esa
carpeta ya está dentro de los folios.

## Los cinco estados

Así llega cada factura (columna «Estado inicial»):

| Estado | Qué quiere decir | Qué hace el bot |
|---|---|---|
| 1 COMPLETO | Folio con la portada nueva y su respuesta, folio de la factura con el detallado vigente, y XML | Copia los tres igual |
| 2 UNIFICADO SIN PORTADA (O CON LA VIEJA) | Los soportes ya están unidos en un PDF. O trae la portada vieja —la de PDFsam, sin la respuesta—, o no trae ninguna | Con la portada vieja: saca de ella dónde empieza cada soporte, la quita y pone la nueva, con la respuesta. Sin portada: lo arma desde los soportes sueltos si siguen en la carpeta; si no, queda pendiente |
| 3 SOPORTES SEPARADOS | Los soportes están sueltos | Los une en su orden, con la respuesta y la portada |
| 4 FALTA FACTURA O DETALLADO | El folio de los soportes ya está como debe; falta el de la factura | Trae la factura y el detallado de sus carpetas y arma el folio |
| 5 INCOMPLETO O CON INCONSISTENCIAS | Sin carpeta de soportes, un PDF dañado, un XML de otra factura, una hoja de otro paciente… | No arma nada. Queda pendiente, con el motivo |

El «Estado final» es uno de tres:

- **COMPLETO**: sus tres archivos están en resultados y pasaron la comprobación.
- **LISTA PARA ARMAR**: no tiene nada pendiente; se arma al correr con `--aplicar`.
- **PENDIENTE**: algo no se pudo asegurar. **No se le arma nada** y no se le
  deja carpeta en resultados: así, toda carpeta de resultados es de una
  factura completa.

## Cómo decide

**La portada.** Es la que mostró Yesid el 17-11-2026: un renglón por soporte,
numerado de seguido, con su línea y su página.

```
1.RESPUESTA A GLOSA ______________________ 2
2.HISTORIA CLINICA _______________________ 3
3.AYUDAS DIAGNOSTICAS ____________________ 5
```

Tiene las mismas medidas de la carátula de `unir_soportes_adres.py` (hay una
prueba que las compara, palabra por palabra).

**El orden de los soportes.** El de la hoja del área: respuesta a glosa,
epicrisis, historia clínica, ayudas diagnósticas, medicamentos, notas de
enfermería, insumos y otros. Cada grupo es un renglón. El grupo de cada archivo
sale de su nombre (`2 HISTORIA CLINICA.pdf`, `HC.pdf`, `EPI.pdf`, `OTROS.pdf`).
Los números que el gestor le haya puesto a sus archivos no se conservan: «6
OTROS» pasa a ser el renglón que le toque («3.OTROS»).

**El folio que ya unió el gestor.** Un PDF que abre con un índice es un folio
ya unido. El bot reconoce los dos índices: el de PDFsam («2 HISTORIA CLINICA
____ 2») y el nuevo. Una hoja que solo dice «Página 1 de 2» no pasa por índice.
- **Con la portada vieja** (las carpetas «…-OK» del 31112): de ese índice saca
  en qué página empieza cada soporte. Arma el folio nuevo con la respuesta a
  glosa de primera, esos mismos soportes en su orden, y la portada nueva. La
  hoja de la portada vieja no entra. El PDF del gestor no se toca.
- **Con la portada nueva y todo en su sitio**: se copia igual.
- Los soportes que estén sueltos en la carpeta y no vinieran en ese folio
  también entran, y queda el aviso con sus nombres.

**La respuesta a glosa.** Es el `RTA_ADRES_HUS######.pdf` de la carpeta de
respuestas. Va de primera y es el renglón 1 de la portada. Si hay dos
respuestas distintas para la misma factura (en la carpeta de respuestas, en la
del gestor o dentro de su folio), no se escoge: la factura queda pendiente.

**Lo repetido.** Se reconoce por las páginas, no por el nombre: por lo que
dicen **y por cómo se ven**. Un soporte cuyas páginas ya están todas dentro de
otro PDF de la carpeta no se vuelve a meter. Dos formatos iguales llenados a
mano dicen lo mismo pero no se ven iguales: entran los dos, y queda el aviso.

**El folio unido sin portada.** Es el PDF que se llama como el folio
(`…_EPICRIS`, `…_SOPORTES`) y que salió de un programa de unir, o que trae
adentro dos o más de los soportes sueltos. Un `…_EPICRIS.pdf` que salió del
sistema es la epicrisis: así viene nombrada desde la radicación.

**El folio de la factura.** Queda: factura, **detallado**, y lo demás
(representación gráfica, nota crédito) en el orden en que viene.
- Si en `DETALLADOS` hay un `CUADRE_SIN_ACEPTADO`, el detallado tiene que sumar
  lo que dice el CUADRE: el de antes de quitarle lo aceptado no entra.
- Si la factura **ya trae pegado** un detallado:
  - y suma lo del CUADRE, se deja ese y no se le agrega otro;
  - y no es el vigente, **en su lugar va el vigente** (igual que en el bot de
    siempre: «el archivo aparte manda»). Queda anotado en las observaciones.
- El detallado pegado termina en la hoja de su «VALOR TOTAL ORDEN DE
  SERVICIO». Lo que siga sin marca no se quita ni se mueve.

**Que sea de esa factura.** Se comprueba con lo que hay adentro:
- el número, en el PDF de la factura, en el detallado y en el XML;
- el documento del paciente (sale del XML), **página por página**. Una hoja que
  nombra a otro paciente del paquete y no al de la factura detiene el folio;
- un soporte que nombra otra factura del paquete y no esta, tampoco entra;
- un archivo cuyo nombre dice otra factura, o una carpeta de otra factura
  metida dentro, no se usan.

**El folio de la factura, como lo arman los gestores.** En el 31112 cada
gestor armó su `…_FACTURA.pdf` así: la factura, el detallado, la representación
gráfica y, de última, **la nota crédito de la factura anterior** (la que se
anuló para volver a facturar). Esa nota nombra la factura vieja y no la nueva.
El folio nuevo queda igual, con el detallado vigente:

1. la factura y la representación gráfica salen del PDF de `2.FACTURA-XML`;
2. el detallado es el vigente, el de la carpeta `DETALLADOS`;
3. la nota crédito sale del folio que ya había armado el gestor: desde su
   primera hoja de nota hasta el final.

Lo que frena la factura:
- una hoja de la nota del folio nombra **otra factura de este mismo paquete y
  no esta**: es de esa otra factura (el motivo dice qué hoja). Una hoja que
  nombra esta factura **y además** otra del paquete sí entra, con aviso: es un
  documento de esta que menciona la otra (versión `17-11-2026-G`; así es la
  nota de lo aceptado de la HUS462496, que copia la respuesta a una glosa que
  habla de la HUS464255);
- hay una nota crédito suelta de otra factura y el folio del gestor no trae
  ninguna nota: no hay cómo saber que sea de esta.

Lo que solo avisa: una nota suelta que no es la que el gestor dejó en su folio.
No entra. Si la nota suelta es la misma del folio, no se repite.

**De cuál factura tiene que ser la nota: la hoja de anuladas** (versión
`17-11-2026-F`). El área deja en la carpeta `SOPORTES` del paquete (no en
`4. SOPORTES`) el `ReporteGlosasReclamPJ_PAQUETE ….xlsx`, con una hoja
«NUEVA - ANTIU»: cada factura nueva con la factura anulada que reemplaza. El
bot la busca solo; si está en otro sitio, se le da con `--anuladas`. La
pantalla dice al comienzo si la encontró («Anuladas   : …»). Con ella:

| La nota crédito… | Qué pasa |
|---|---|
| del folio del gestor es la de su anulada | Entra, y las observaciones lo dicen |
| del folio del gestor es de otra anulada | **No entra.** Si la suya está suelta en la carpeta, va la suya; si no, el folio va sin nota y se avisa. El folio viejo queda en la carpeta de lo anterior |
| suelta en la carpeta es la de su anulada | Entra al final del folio, aunque el gestor no la haya metido en su folio |
| suelta es de otra factura | No entra, y se avisa. Ya no deja la factura pendiente |
| no está en ninguna parte | El folio va sin ella. Se avisa y se cuenta en «Sin la nota crédito de su factura anulada» |

Lo mostró el cruce del 17-11-2026 en el 31112: en 31 facturas la nota del
folio era la de su anulada; la HUS464163 tenía la suya suelta y quedaba
pendiente; la HUS462372 llevaba la de la anulada de la HUS461861; y tres folios
no traían nota. Sin la hoja, todo sigue como antes.

**Una hoja de otra factura dentro de la factura.** Se mira hoja por hoja. Si el
PDF de la factura trae una hoja que nombra otra factura de este paquete y no
esta, la factura queda pendiente. Pasó de verdad: la HUS461890 traía la
representación gráfica de la HUS461980, que es el mismo número con dos cifras
cambiadas de sitio.

**La factura del proveedor (`FACOSTE`).** El `…_FACOSTE.pdf` y el
`…_FACOSTE.xml` son la factura del proveedor del material de osteosíntesis. No
entran a ningún folio: se copian tal cual, con su mismo nombre, a la carpeta
final de la factura. (Lo propuso Claude por el nombre que les ponen los
gestores, que es el de un archivo propio; falta que Yesid lo confirme.)

**Los otros XML de la carpeta.** Al lado del XML de la factura puede haber
otros que no lo son. El bot abre cada uno y dice qué es: el documento (factura,
nota crédito, nota débito o respuesta), su número, quién lo expidió (nombre y
NIT) y sobre qué factura es. Ninguno se copia al expediente. Y no todos son un
error:

| El XML es… | Qué pasa |
|---|---|
| la nota crédito o débito **de esta factura** | Se anota en las observaciones. Si no está su PDF, avisa que el folio va sin la nota |
| una respuesta **sobre esta factura** (la validación de la DIAN, un acuse de recibo) | Se anota y se sigue |
| una nota o una respuesta **sobre otra factura** del hospital | La factura queda pendiente: la carpeta está revuelta |
| el documento de **otra empresa** (la factura del proveedor que el gestor dejó de soporte) | Avisa con el nombre y el NIT, y se sigue |
| otra factura **del mismo hospital**, o uno que no dice quién lo expidió | La factura queda pendiente |

El XML de la factura es siempre una factura: una respuesta de la DIAN que solo
la nombra no pasa por ella.

**Los otros PDF de la carpeta de facturas.** Un PDF que nombra la factura y no
es la factura, el detallado, la representación gráfica ni una nota no entra a
ningún folio, y **se avisa** con lo que parece ser, para que alguien lo mire.
El único que no se avisa es el `…_INFOPOL.pdf` de la póliza, que siempre está.
Una representación gráfica o una nota crédito que nombra otra factura deja la
factura pendiente.

**Los soportes sueltos.** En la carpeta del gestor suelen quedar soportes al
lado de las carpetas, sin meter (`HUS392861-MEDICAMENTOS.pdf`). Si el nombre
dice la factura y están con el mismo responsable, se toman como de esa factura
y queda anotado. Una factura que solo tiene soportes sueltos también se arma.
Si el archivo está con **otro** responsable, no se usa y la factura queda
pendiente.

**Lo que no es PDF.** Una imagen (`.jpg`, `.png`…) deja la factura pendiente:
hay que pasarla a PDF. Un Word u otro archivo queda en las observaciones.

## Cómo arma y comprueba

1. Escribe cada archivo con otro nombre (`….armando`).
2. Lo abre y revisa:
   - que abra y tenga las páginas que debía tener;
   - que la portada esté y diga lo planeado;
   - que las páginas sean las de los originales, **una por una y en su orden**
     (por lo que dicen y por cómo se ven);
   - que el folio de la factura nombre esa factura y traiga el detallado;
   - que el XML copiado sea idéntico al original.
3. Solo lo que pasa recibe su nombre final. Lo que no pasa no queda con nombre
   final, y la factura sale como «NO PASÓ».

**Cada folio por su lado** (desde la versión `17-11-2026-D`). El expediente
tiene dos lados: el folio de los soportes (`…_EPICRIS.pdf`) y el de la factura
(`…_FACTURA.pdf` con su XML y el `FACOSTE`). Si uno tiene algo pendiente, el
otro se arma, se comprueba y se publica igual. La factura sigue PENDIENTE hasta
tener los dos, y el control dice cuál quedó: «ARMADO SOLO LOS SOPORTES» o
«ARMADO SOLO LA FACTURA». Antes, una factura pendiente por su factura se
quedaba también con la portada vieja en los soportes: Yesid abrió dos de esas
carpetas y, con razón, no vio ningún cambio.

Cuando una página no es la del original, el motivo dice cuáles son, de qué
archivo salieron y qué les pasa: «dicen lo mismo, pero no se ven igual» o «no
dicen lo mismo».

**El piloto del 17-11-2026.** Las tres primeras facturas que se armaron en el
PC de cartera no pasaron esta comprobación, y el bot no dejó ningún archivo. La
causa que se reprodujo en laboratorio: al copiar una página a un PDF nuevo no
se copiaba su «grupo de transparencia», un dato de la página que dice en qué
colores se dibuja y se mezcla. Lo traen todas las páginas de los PDF que salen
de Word, de Excel o de un navegador, y sin él hasta el texto negro queda
dibujado apenas distinto. Desde la versión `17-11-2026-B` el bot copia ese dato
con cada página, y con su perfil de color si lo trae: la página armada queda
igual a la original. El armado de esa tarde lo confirmó: con ese arreglo pasaron
20 facturas de las 23 que se intentaron.

**Las tres que todavía no pasaron** dejaron dos arreglos más (versión
`17-11-2026-C`):
- en una historia clínica de 550 páginas fallaban 36 salteadas: el tope de
  objetos que se copian por cada grupo era de todo el archivo, y se acababa a
  la mitad. Ahora es de cada grupo;
- si una página no queda igual, se hace un **segundo intento** con sus notas y
  sus campos ya fijos en la página (la librería no copia las notas que van
  agrupadas con otra). Solo vale si así la página queda idéntica; si no, la
  factura queda pendiente y el motivo dice qué trae esa página (anotaciones,
  campos, enlaces, capas, grupo).

**La página por lo que es** (versión `17-11-2026-D`). Con la versión C
quedaron dos facturas sin pasar: 36 páginas salteadas de una historia clínica
de 415, y una hoja con un resaltado hecho a mano. En las dos, la página armada
«dice lo mismo, pero no se ve igual» que la original. No se pudo saber por qué
desde aquí: esos PDF solo están en el servidor, y en laboratorio las mismas
clases de página se copian idénticas. Lo que se hizo:

- la comparación de siempre sigue: lo que dice la página y un dibujo pequeño de
  cómo se ve;
- si el dibujo no sale idéntico, se compara **lo que la página es, pieza por
  pieza**: lo que dibuja, sus imágenes y letras, su tamaño y giro, su grupo de
  transparencia y sus notas y resaltados. Si todas las piezas son las del
  original, la página es la misma y pasa. Queda escrito en las observaciones:
  «N página(s) de X se comprobaron pieza por pieza»;
- si alguna pieza cambia, no pasa, y el motivo dice cuál: «[cambia sus notas y
  resaltados]»;
- un archivo con capas no se da por bueno así.

Lo mismo vale al volver a correr: para saber si un soporte suelto ya está
dentro del folio que armó el bot, la página que no aparece por su dibujo se
busca pieza por pieza. Sin eso, a la corrida siguiente ese soporte volvía a
entrar y quedaba repetido. Se encontró en las pruebas, antes de entregar.

**Lo que no está comprobado:** que con esto pasen esas dos facturas. Solo se
sabe al correrlo en el PC. Si no pasan, el motivo ya dice qué pieza cambia.

**El folio que el bot ya armó se reconoce** (versión `17-11-2026-E`). La
primera corrida de verdad sobre folios ya publicados mostró una de las 33 como
«le faltaba la factura o el detallado»: la HUS468465. No le faltaba nada. Su
detallado tiene tres hojas y la última ya no trae la marca del detallado (el
total lo cierra en la segunda). Al releer su propio folio, el bot contaba dos
hojas de detallado y una «de más», y lo armaba otra vez, igual. Ahora compara
el PDF de la carpeta con lo que armaría, hoja por hoja: si es exactamente eso,
es el folio y se copia tal cual.

**Lo que ya está publicado no se vuelve a armar** (versión `17-11-2026-G`).
La nota del folio de la factura sale del folio que está en la carpeta de la
factura, y ese, después de la primera vez, es el que dejó el mismo bot. Antes,
la corrida siguiente lo veía «cambiado»: con `--solo` de otra factura salía
«lista para armar», y si no, se armaba otra vez en resultados; y si una hoja
había pasado pieza por pieza, hasta se volvía a publicar, cada vez. Ahora:
- el folio que armó el bot se reconoce aunque una hoja no salga igual en el
  dibujo de control, si es la misma pieza por pieza (la misma comprobación
  del armado);
- lo que se copia tal cual y ya está igual en resultados está al día, aunque
  la vez anterior se hubiera armado de otra forma.

En el PC de cartera el antivirus abre cada archivo recién escrito y, por un
instante, Windows contesta «Acceso denegado». El bot espera y vuelve a
intentar, igual que el de siempre. Si de verdad está bloqueado —el PDF abierto
en un visor—, esa factura queda pendiente: se cierra el visor y se corre otra
vez.

En la carpeta de resultados quedan dos archivos que empiezan por punto
(`.expedientes_vistos.json` y `.expedientes_escritos.json`). Son la memoria del
bot: lo que ya miró y lo que ya dejó. **No los borre.** Sin el primero vuelve a
abrir todos los PDF; sin el segundo no reconoce como suyo lo que ya armó, y no
lo reemplaza.

## Qué mirar en el `CONTROL_EXPEDIENTES.xlsx`

- **RESUMEN**: cuántas facturas hay, cuántas en cada estado, cuántas quedaron
  completas y por qué quedaron las pendientes.
- **CONTROL**: una fila por factura. Filtre «Estado final» = PENDIENTE y lea
  «Motivo por el que quedó pendiente». «OK, CON AVISOS» quiere decir que se
  armó, pero hay algo para mirar en «Observaciones».
- **ARCHIVOS**: cada archivo de la factura —los de la carpeta del gestor y los
  de las otras carpetas—, qué es, qué trae adentro y qué se hizo con él.
- **SIN ASOCIAR**: lo que no es de ninguna factura, o no se pudo abrir.
- **LIMPIEZA** (con `--limpiar`): cada archivo que salió de la carpeta de su
  factura, dónde estaba y dónde quedó guardado.

En la hoja CONTROL, «¿Quedó en la carpeta del gestor?» dice SÍ, NO, SOLO LOS
SOPORTES o SOLO LA FACTURA; y «Archivos sacados de su carpeta», cuántos salieron
con la limpieza.

Si el control está abierto en Excel cuando el bot termina, lo deja al lado con
la hora en el nombre (`CONTROL_EXPEDIENTES_153012.xlsx`).

## Los candados

1. **Arma y comprueba solo en la carpeta de resultados.** Todo lo que arma
   pasa por un solo punto (`Zona`) que se niega a escribir fuera. La carpeta de
   resultados no puede estar dentro del paquete, ni el paquete dentro de ella.
2. **Sin `--publicar`, los originales solo se leen.** Ni se renombran, ni se
   mueven, ni se abren para escribir. Hay una prueba que arma un paquete entero
   y comprueba que quedó idéntico, byte por byte. Con `--publicar` y
   `--limpiar` lo único que hace en el paquete es dejar los finales ya
   comprobados en la carpeta de su factura y pasar lo demás a la carpeta de lo
   anterior. Nunca borra y nunca pisa.
3. **Simula por defecto.** Sin `--aplicar` no arma ningún folio.
4. **En los resultados no pisa lo que no dejó él.** Si alguien cambió un
   archivo de la carpeta de resultados, no lo reemplaza y lo avisa.
5. **Un PDF malo o una carpeta que no abre no tumban el lote.** Quedan
   anotados y sigue con las demás. El control se escribe pase lo que pase.

## Lo que no hace

- **No distingue dos facturas del mismo paciente** por los soportes: el
  documento es el mismo. Ahí manda la carpeta en que el gestor los dejó, y
  queda anotado en las observaciones de las dos.
- **No le inventa la portada a un PDF unido que no trae ningún índice** cuando
  los soportes sueltos ya no están: no hay de dónde saber en qué página
  empieza cada grupo. (Al que trae la portada vieja sí se la cambia: de ella
  sale ese dato.)
- **No mete imágenes ni Word.** Los avisa para que se pasen a PDF.
- **No pasa el detallado de Excel a PDF.** Eso lo hace
  `descontar_aceptado_detallado.py` con `excel_a_pdf.py`.
- **No copia al expediente ningún otro XML** (el de la nota crédito, el de un
  proveedor, una respuesta de la DIAN). El folio lleva el XML de la factura.
- **No arma una página que tenga capas apagadas** (es raro): al copiarla, lo
  apagado se vería. La comprobación la frena y la factura queda pendiente.
- **No borra nada.** Si una factura que ya estaba armada queda pendiente en
  una corrida posterior, sus archivos viejos siguen en resultados y el control
  dice «no lo use».

## Pruebas

`tests/test_tools/test_expedientes_adres.py` (194 pruebas). Arman paquetes de
mentiras con la misma forma de los de verdad y comprueban cada estado, el
orden, lo repetido, la hoja del paciente equivocado, el detallado pegado, el
XML, la segunda corrida, lo que pasa cuando algo falla y que los originales no
cambian. Desde el piloto del 17-11 también: las páginas con transparencias (y
que, sin copiar su grupo, la comprobación frena y dice cuáles), los XML que no
son el de la factura y lo que sale en la pantalla. Y desde el armado entero de
esa tarde: la nota crédito del folio del gestor, el `FACOSTE`, la hoja de otra
factura, el segundo intento y `--publicar` (que no borra, no pisa lo guardado y
no deja nada a medias si un archivo está abierto). Y con la versión D: cada
folio por su lado, la página comprobada pieza por pieza (y que esa página no
haga repetir el soporte en la corrida siguiente) y `--limpiar`, incluida la
escena de las 33 del paquete 31112: publicadas un día y limpiadas después.
