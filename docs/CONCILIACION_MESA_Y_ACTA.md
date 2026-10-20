# Conciliación con la EPS: la mesa y el acta

Pestaña **Conciliación** del Motor de Glosas. Actualizado el 06-10-2026.

## Qué es

Es el camino para conciliar glosas con una entidad (EPS, ARL, Dispensario),
desde la hoja de trabajo hasta el acta firmada. Tiene tres pasos:

1. **Armar el acta.** Se sube la hoja de trabajo que el área le pide al
   ingeniero (o un acta ya empezada). Basta con ese solo archivo.
2. **Trabajar la mesa en pantalla.** Se va renglón por renglón con la
   entidad. Cada cambio se guarda solo, así que si se cierra el navegador la
   mesa queda donde iba.
3. **Descargar el acta** en Excel, en el formato oficial
   (`plantillas/ACTA_SINAC_2026.xlsx`), o **en PDF para firmar**, con la cara
   del acta N° 868.

## El formato del acta

Es el **MODELO_ACTA_2026** que pasó Yesid el 06-10-2026, guardado en `.xlsx`
como él lo pidió («que no sea en xlsm sino en xlsx»). Al guardarlo se le
quitaron tres cosas: el renglón de ejemplo (10.000 / 1.000 / 9.000), el «º»
suelto del pie y el 0 escrito a mano en el total de VALOR ACEPTA IPS. Todo lo
demás está igual: los logos, las 21 columnas, las fórmulas y las cuatro
firmas.

Una prueba (`tests/test_services/test_la_plantilla_del_acta_esta_en_blanco.py`)
impide subir una plantilla que traiga datos de otra mesa.

## De dónde sale cada columna del acta

| Columna del acta | De dónde sale |
|---|---|
| ITEM, NUMERO FACTURA, FECHA FACTURA, COD GLOSA, TIPIFICACION, VALOR FACTURA | La hoja del ingeniero |
| TIPO DE GLOSA (ADM - MIX - MED) | La hoja («TIPO GLOSA ADM-MIX-MED»). Si viene vacía, se deduce de la tipificación; la pertinencia la decide el médico |
| DESCRIPCION GLOSA | La hoja: «MOTIVO GLOSA INICIAL», y si no viene, «CONCEPTO DE GLOSA INICIAL» |
| VALOR GLOSA INICIAL | La hoja: «VALOR DE LA GLOSA INICIAL» |
| VALOR ACEPTADO EN GLOSA INICIAL | La hoja: «VALOR ACEPTADO EN TRAMITE INICIAL» o, en la de NUEVA EPS, «VALOR ACEPTADO POR IPS EN RTA TRAMITE GLOSA INICIAL» |
| VALOR PENDIENTE POR CONCILIAR | Glosa inicial − aceptado en trámite. Es lo que entra a la mesa |
| VALOR ACEPTA IPS, VALOR LEVANTA ENTIDAD | Lo que se escribe en la mesa |
| VALOR RATIFICADO | Fórmula del modelo: pendiente por conciliar − acepta − levanta |
| DESCRIPCION DE CONCILIACION | La frase que arma el motor con el concepto que se escribe en la mesa (ver «La frase del acta») |
| OBSERVACION NOTA CREDITO | La misma frase, solo cuando el hospital acepta algo (como en el acta N° 868) |
| ABOGADO ASIGNADO | La hoja: «ABOGADO ASIGNADO (ACTUALIZADO)» |
| CENTRO DE COSTO, CUENTA CONTABLE | El DGH que guarda el motor y el catálogo de contabilidad. Si no se sabe, se escribe **N/A** (no se inventa) |
| VALOR REFACTURAR | Lo que se escribe en la mesa |

La **ENTIDAD** y el **NIT** de la hoja llenan el encabezado del acta cuando
el auditor no los escribió en la pantalla. Lo que se escribe en la pantalla
manda sobre lo que trae la hoja.

**La hoja solo se lee en sus hojas visibles.** La plantilla del ingeniero
llegó con hojas ocultas que tenían glosas reales de Nueva EPS. Leerlas habría
abierto una mesa con las glosas de otra entidad.

**La nota crédito que la factura ya tiene** («CONCEPTO DE NOTA CREDITO» y
«VALOR NC» de la hoja) no va al acta: se muestra en la mesa. Ver «Lo que ya
se aceptó antes».

## Reglas de la mesa

- **Lo que ya se aceptó antes** (13-10-2026). Con la hoja de NUEVA EPS, la
  mesa abrió con lo aceptado en cero: el motor no conocía el título «VALOR
  ACEPTADO POR IPS EN RTA TRAMITE GLOSA INICIAL», y el gestor podía volver a
  aceptar 21 renglones ($6.434.158). Ahora la mesa muestra dos cosas en
  ámbar:
  - **Aceptado glosa inicial**, en su propia columna. Lo *Por conciliar* ya
    lo descuenta.
  - **La nota crédito de la factura**, en la columna Nota crédito, con su
    valor. En la hoja es de la factura y se repite en cada renglón; por
    decisión de Yesid se muestra en todos los renglones de esa factura. En
    esa hoja, 83 de 300 facturas tenían nota, y en 62 venía de un acta
    anterior, no de la glosa inicial.

  El filtro «Solo los que ya tienen algo aceptado o nota crédito» los junta.
- **«Por conciliar» se puede escribir** (13-10-2026), de $0 a lo glosado.
  Lo glosado no cambia: lo que no entra a la mesa queda como *aceptado en la
  glosa inicial*, para que el acta siga cuadrando (glosa = aceptado en la
  glosa inicial + por conciliar; columnas M y T). Si el renglón ya estaba
  decidido, el ratificado y la frase se recalculan. La casilla queda marcada
  «escrito a mano» y «Completar con la hoja» ya no la cambia; si la hoja
  dice otro aceptado, «Completar» lo avisa en una lista. No se deja pasar
  de lo glosado, ni un valor negativo, ni nada que no esté escrito limpio en
  pesos («25.100», «$ 25.100,50»): «1O0.000» o «189.945,00.» se habrían leído
  como otro valor, y la diferencia habría pasado a «aceptado».
- **Completar una mesa ya abierta.** El botón «Completar con la hoja de
  trabajo» vuelve a leer la hoja y llena lo aceptado en la glosa inicial, la
  nota crédito, el abogado y el código de glosa que falten. Solo llena: no
  borra nada de lo decidido, y un valor que la hoja trae en cero o en blanco
  no borra lo que la mesa ya tenía. Se sube la hoja de trabajo; si se sube
  el acta, dice «ese archivo es un acta» y no toca nada.
  - si cambia lo aceptado en la glosa inicial de un renglón ya decidido, el
    ratificado se vuelve a calcular y la frase se rehace;
  - si lo aceptado y lo levantado ya suman más de lo que queda por
    conciliar, el renglón sale en una lista para revisar, porque puede ser
    algo que se iba a aceptar dos veces.

  Los renglones se emparejan por factura, código y valor glosado.
- **La frase del acta se arma sola** (13-10-2026). En *Texto de la
  conciliación* se escribe solo el concepto. El motor arma la frase en
  mayúsculas, con el valor de *Acepta IPS*:

  | Lo que se decide | La frase |
  |---|---|
  | El hospital acepta todo lo por conciliar | `EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR EL VALOR DE $3.000 POR CONCEPTO DE, <CONCEPTO>.` |
  | Acepta una parte | `… ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR CONCEPTO DE, <CONCEPTO>.` |
  | Acepta una parte y la EPS levanta el resto | la de arriba y `EPS LEVANTA LA DIFERENCIA POR EL VALOR DE $1.000.` |
  | Acepta, la EPS levanta una parte y queda algo ratificado | la de arriba con `EPS LEVANTA GLOSA POR EL VALOR DE …` |
  | El hospital no acepta nada y la EPS levanta | `EN CONCILIACION EPS LEVANTA GLOSA` (la casilla no se deja escribir) |
  | El hospital no acepta nada, la EPS no levanta nada: todo ratificado | `EN CONCILIACION SE RATIFICA GLOSA, SIN ACUERDO ENTRE LAS PARTES` (la casilla no se deja escribir) |
  | Nada aceptado, levantado ni ratificado | lo escrito, en mayúsculas |

  Las reglas son estas:
  - **TOTAL** quiere decir todo lo que está por conciliar, aunque en la
    glosa inicial ya se hubiera aceptado una parte.
  - Si cambia el valor, la frase se rehace con el mismo concepto.
  - Si se acepta sin escribir concepto, la frase sale sin él y la casilla
    avisa «falta escribir el concepto».
  - Un texto que ya empieza por «EN CONCILIACION» se respeta tal cual. Una
    frase del motor retocada a mano (sin el punto final, con tilde) se
    sigue reconociendo y se rehace.
  - Un texto escrito antes del 13-10-2026, o traído de un acta empezada, se
    respeta como está: no se vuelve el concepto, porque la frase saldría con
    dos valores. La casilla avisa «texto escrito a mano: revise el valor»;
    al escribir el concepto, la frase sale sola.
  - La revisión del acta marca «aceptada sin concepto» el renglón aceptado
    cuya frase no dice por qué, y «la frase no cuadra con los valores»
    cuando dice que no se acepta nada y el renglón acepta (o al revés), como
    pasa con un acta cambiada en Excel.
  - **La frase que se ve y la que sale en el acta se arma siempre con los
    valores de hoy**; lo guardado solo da el concepto. Así un renglón
    decidido antes, o un acta cambiada en Excel y vuelta a subir, nunca sale
    con una frase que contradiga las cifras. Un texto escrito a mano se
    respeta cuando el hospital acepta algo; si el renglón queda levantado o
    ratificado, la frase fija lo tapa pero no lo borra.
  - La frase de «SE RATIFICA» va solo cuando lo ratificado cubre todo lo por
    conciliar; un ratificado parcial deja plata por decidir.
- **Los códigos del manual anterior** (208, 545…), que la hoja trae en tres
  números, se escriben tal cual. Si el renglón no trae tipificación, el aviso
  dice que el código es del manual anterior y que hay que escribirla a mano.
  En la hoja de NUEVA EPS (13-10-2026), eso bajó los renglones en ámbar de
  1.135 a 160.

- **La columna «Motivo de la glosa»** (antes decía «Servicio») muestra el
  motivo que escribió la EPS. El buscador también busca ahí.
- **Eliminar una mesa** (13-10-2026). El botón «Eliminar esta mesa» la quita
  de la lista; no se borra nada. Queda guardada con quién la eliminó y
  cuándo (también en la auditoría), y en «Mesas eliminadas» se recupera
  como estaba: abierta, o cerrada si se había cerrado. Mientras está eliminada no se abre, no se
  edita y no se descarga; no sirve de antecedente para la sugerencia del
  motor ni propone sus firmantes. Lo que una mesa cerrada ya enseñó al
  cerrarse (la tipificación que decidió una persona) se conserva.
- **Los datos del acta** (NIT, razón social, número de acta, fecha y
  periodo) se escriben en la mesa, en «Datos del acta», también después de
  abrirla. Lo que falte sale en ámbar, y antes de descargar el Excel o el
  PDF el motor avisa qué casillas saldrán en blanco. Pasó con el acta 14
  (06-10-2026): la hoja de S.O.S. no trae esos datos y no había dónde
  escribirlos.
- **El ratificado se calcula solo.** En la mesa solo se escriben *Acepta IPS*
  y *Levanta EPS*; lo que queda es el ratificado. El botón «Ratifica todo»
  sigue existiendo.
- **Un renglón está «sin decidir»** mientras no tenga nada aceptado, nada
  levantado y ningún texto. En el Excel, la fórmula del modelo muestra esos
  renglones como ratificados enteros. Por eso, al cerrar la mesa, el motor
  avisa cuántos quedan sin decidir. En la hoja REVISION del Excel optimizado
  ese valor va aparte, como pendiente.
- **El filtro** que está encima de la tabla deja ver una factura a la vez,
  buscar por código o servicio, y mostrar solo lo que falta decidir. Solo
  esconde renglones en la pantalla: no cambia nada de lo guardado.
- **Las firmas** se escriben debajo de la tabla. Son cuatro: técnico de
  glosas y auditor médico (arriba, como en la 868) y dos por la entidad
  (abajo). Si nadie de la entidad firma, el acta impresa termina en las
  firmas del hospital. Los nombres de quienes ya han firmado se pueden
  escoger de una lista.
- **La sugerencia del motor** (aceptar o no) es solo eso, una sugerencia con
  sus razones. Quien decide es el gestor.
- **Ver los soportes ahí mismo.** En el panel «Gestionar», cada soporte de
  la factura tiene un botón «👁 Ver» que lo abre en un visor grande, sin
  salir de la mesa:
  - los PDF y las imágenes se ven en pantalla;
  - los JSON y XML se ven como texto ordenado;
  - los ZIP se descargan;
  - con las flechas se pasa al siguiente y con Esc se cierra.

  Usa la ruta `/soportes-auto/archivo`. Esa ruta solo sirve archivos que el
  índice conoce para **esa** factura, y cada apertura queda en la auditoría,
  porque es historia clínica. Lo que se sube en la mesa también se ve
  desde ahí.

## El Excel que sale

- Tiene el tamaño exacto del acta, sin filas vacías, con la fila TOTAL y las
  sumas en el encabezado.
- **Se abre al 100 %.** El modelo traía 40 % y todo se veía diminuto (acta
  11, 06-10-2026); se pasó a 75 %, que servía con la letra 17 del modelo.
  Con los renglones en Arial 10, al 75 % quedaban en 7,5 puntos: desde el
  14-10-2026 se abre al 100 %.
- Quedan fijas las filas de los títulos y las columnas hasta la factura, y
  la fecha va como día/mes/año.
- **Los renglones van en MAYÚSCULAS y Arial 10** (Yesid, 13-10-2026),
  incluida la fila TOTAL. El encabezado, los títulos de las columnas y las
  firmas quedan con la letra del modelo (Bookman).
- **El encabezado y el pie, a la escala de los renglones** (14-10-2026, acta
  899 de CHICAMOCHA: «la parte del encabezado sale demasiado grande
  impidiendo que sea legible su lectura»). El modelo se dibujó para
  renglones en 17: título en 34, rótulos en 16 y 17, 470 puntos hasta la
  tabla, que quedan fijos al bajar. Todo se achica en la proporción 10/17:
  - el título queda en 20 y los rótulos y los títulos de la tabla en 10;
  - el alto hasta la tabla baja de 470 a unos 235 puntos, y la fila de los
    títulos de la tabla toma el alto justo para que se lean;
  - los logos se achican sin deformarse;
  - en el pie, «Esta acta presta mérito…» queda en 14, y los rótulos y los
    datos de las firmas en 10, todos en la misma letra (antes el nombre
    salía en Bookman 16 y el cargo y el correo en Calibri 11).
- **Sin «_X000D_».** Es el retorno de carro que Excel deja en los textos que
  traen salto de línea. Excel lo esconde, pero en MAYÚSCULAS ya no lo
  reconoce y lo mostraba («…DE LA UNIDAD DE_X000D_» en el acta 899). Se
  quita al leer la hoja o el acta, al escribir el acta y en la pantalla de
  la mesa.
- **El nombre del archivo** (14-10-2026), como manda la gestión documental
  de SINAC: «ACTA Nº 899 ESE HUS - CHICAMOCHA.xlsx», y igual el PDF; el
  optimizado termina en «- OPTIMIZADA». Solo el símbolo «Nº». La entidad se
  escribe en «Datos del acta» → «Entidad en el nombre del archivo»; si se
  deja en blanco, va la razón social sin «S.A.», «S.A.S.» ni «LTDA». La
  mesa muestra cómo saldrá el nombre. «Armar y descargar acta» usa el mismo
  nombre. Lo que se escriba delante del número («N° 899», «# 899») se quita
  al guardarlo: el «Nº» lo pone el acta.
- **Cada renglón tiene el alto que pide su texto** («que todo se pueda ver
  bien», 06-10-2026). Si un texto no cabe ni en el renglón más alto que
  permite Excel (409 puntos), la letra de ESA celda baja, hasta un mínimo
  de 8; las demás siguen en 10. En el acta de NUEVA EPS (1.299 renglones)
  bajaron 116 motivos de la EPS de 1.200 a 3.100 letras.
- **Excel no debe pedir «recuperar contenido».** Pasaba en todas las actas
  descargadas desde el 06-10. La causa era que, al quitar los paneles
  inmovilizados del modelo viejo, quedaba una selección apuntando a un panel
  que ya no existía. Hoy, antes de guardar, `sin_selecciones_huerfanas()`
  revisa todas las hojas, y la prueba `TestElActaNoSaleReparada` lo
  comprueba sin necesidad de Excel.

## El PDF para firmar

Tiene la cara del acta N° 868 (el pie de cada hoja dice «Acta Nº …», con el
símbolo de SINAC):
- los dos logos del modelo;
- el título en la franja azul;
- el encabezado con NIT, razón social, fecha, número de acta, periodo,
  cantidad de facturas y los cinco valores;
- la tabla de 21 columnas, con los títulos repetidos en cada hoja;
- la fila TOTAL, las observaciones y el mérito ejecutivo;
- las firmas, con la entidad de cada una encima.

**Se arma leyendo el mismo Excel del acta**, así que los dos traen siempre
las mismas cifras.

En la 868 el texto largo se cortaba en la celda; en este PDF se ve
completo. Las columnas de texto se reparten el ancho según cuánto trae cada
una, y un renglón más alto que una hoja se parte en dos. Sale de la mesa
(«Descargar acta en PDF») y de «Acta de la mesa (Excel)» («Acta firmable
(PDF)»).

## Las mallas de la entidad (Secretaría de Salud)

Hay entidades que no concilian renglón por renglón en la mesa: mandan su
trabajo ya hecho. La **Secretaría de Salud de Santander** manda una
«malla» por radicado: un Excel (hoja «Hoja1») dentro de una carpeta
«RAD 0000 DE 2025 ok», con el PDF al lado. El 19-10-2026 llegaron 130.
Yesid pidió que, cuando llegue un trabajo así, el motor «abra una mesa de
trabajo, rellene los datos y deje lista el acta solo para descargar».

**Qué se sube.** En «Armar el acta», la **casilla 3 · Trabajo de
conciliación de la entidad**: varios Excel, la carpeta entera (botón
«Escoger carpeta», o arrastrándola a la casilla) o un .zip con las carpetas.
De la carpeta solo se suben los Excel: los PDF no hacen falta. Con la hoja de
trabajo en la casilla 1, **«Abrir mesa en pantalla»** abre la mesa **ya
llena**, y de ahí se descarga el acta. Los botones «Ver qué sale» y «Armar y
descargar acta» no usan las mallas: con mallas escogidas, «Armar y descargar
acta» no descarga y lo dice (el acta saldría sin lo que concilió la entidad);
para bajar el acta sin la conciliación, primero se quitan las mallas. Si la
mesa ya estaba abierta, el botón **«Completar con las mallas de la
entidad»** (junto a «Completar con la hoja de trabajo») hace lo mismo.

**Qué lee el motor de cada malla.** Todas las hojas visibles que tengan forma de
malla (un libro puede traer una por radicado). En cada una, cada renglón con
número de factura —si la factura está en una celda combinada con la fila de
arriba, se toma la de arriba— y en él cada bloque que tenga glosa: base de
datos, médica, odontológica y financiera. De cada uno:

| Lo que se lee | De dónde (formato de 2025) |
|---|---|
| Factura | PREFIJO + FACTURA (N y O): «HUS0000900001» |
| Radicado de la entidad | La casilla al lado de «RADICADO:» (B5), sin «.0». Solo esa: si está vacía, no se busca más a la derecha y se avisa |
| Código de glosa | El comienzo de la OBJECION GENERAL: «FA06 03 - …» → FA0603; «3 02 - …» → 302 (manual anterior, no se traduce) |
| Valor glosado | SUB TOTAL GLOSA de ese bloque (AR, AX, BD, BJ) |
| Acepta el hospital | VALOR ACEPTADO IPS de su conciliación (BT, BX, CB, CF) |
| Levanta la entidad | VALOR ACEPTADO SSS (BU, BY, CC, CG) |
| Ratificado | Lo que queda: glosado − acepta IPS − acepta SSS. Se calcula, no se lee: la casilla «sin conciliar» es una fórmula que a veces llega sin valor |
| Concepto | La OBSERVACION de la conciliación (BS, BW, CA, CE). Si empieza por «EN CONCILIACION», se le quita ese comienzo: si no, la mesa la tomaría como texto escrito a mano y el acta no diría lo que acepta el hospital |
| Respuesta de la IPS | VALOR ACEPTADO POR LA IPS y VALOR NO ACEPTADO (BQ y BR, fila 8). Si BQ trae algo, ese renglón va a revisar |

Las columnas **se buscan por sus títulos**, no por la letra: si la malla trae
una columna de más, los valores no se corren a la casilla de al lado.

**Cómo llega a la mesa.** Cada glosa de la malla busca su renglón por la
factura y el valor glosado y, cuando los dos lo traen, por el código. El
código del manual anterior cruza con el que la hoja de trabajo le pone con la
familia («302 … SOPORTES» con «SO0302») solo si la malla escribe la
tipificación al final de la objeción y es la de esa familia: los dígitos solos
no bastan («302» y «TA0302» no son la misma glosa). Se decide mirando todos
los renglones de la mesa a la vez, así que el resultado es el mismo en
cualquier orden en que se suban los archivos. Se escribe igual que si el gestor lo
hubiera escrito en la pantalla: el ratificado y la frase salen con las reglas
de la mesa (MC-01 a MC-07) y con la palabra de la entidad de «Datos del acta».
La Secretaría no es EPS ni aseguradora, así que la frase dice «EPS», como en
las demás entidades (MC-15). La observación de la malla queda como concepto:
sale en la frase cuando el hospital acepta algo. Si empieza por «IPS ACEPTA
GLOSA POR», eso se quita, porque la frase ya lo dice: «IPS ACEPTA GLOSA POR
INSUMO NO FACTURABLE» sale «… POR CONCEPTO DE, INSUMO NO FACTURABLE.» (MC-18).

**El código no estorba cuando no hay con qué confundirse.** Las mallas de la
Secretaría escriben el código del manual anterior y con su propia
clasificación («6 08 - AYUDAS…» donde la hoja dice CL0801; en el caso real,
21 de 131 glosas). Si la factura tiene **una sola** glosa de ese valor en la
mesa, es esa, y el parte dice el código de la malla. El código solo sirve
para escoger entre dos renglones del mismo valor. El radicado de la malla va a
la columna «RADICADO / ACTA ENTIDAD» del acta, solo si estaba vacía.

**Lo que no pisa.** Un renglón que ya tiene algo decidido en la mesa no se
cambia. Si la malla dice lo mismo, cuenta como «ya estaba igual»; si dice
otra cosa, sale en la lista con las dos cifras, para que una persona decida.

**Lo que deja para revisar** (no lo escribe solo y lo dice en el parte, con
lo que decidió la entidad a la vista: acepta, levanta y sin conciliar):
- la glosa no se puede ubicar en **un** renglón: dos renglones de la misma
  factura con el mismo valor y un código que no los distingue (o que no es
  el de ninguno de los dos). Una glosa de la malla **sin código** con dos
  renglones posibles no se ubica nunca por descarte;
- un renglón de la mesa al que le sirven dos glosas de las mallas: no es de
  ninguna;
- lo que entra a la mesa (glosa − aceptado en la glosa inicial) no cuadra
  con lo que la malla reparte;
- la malla trae valores de **segunda o última instancia** (no se sabe cuál
  manda), valores negativos, más aceptado que glosado, un «sin conciliar»
  escrito a mano que no cuadra, o la conciliación de esa glosa **en blanco**
  (sin observación y sin valores: no se da por ratificada);
- la observación dice que la entidad **LEVANTA** o que la IPS **ACEPTA**,
  pero la casilla de ese valor está en $0 (las mallas traen 0 escrito en
  todas las casillas: sin esta regla, «SSS LEVANTA GLOSA» con los valores en
  0 salía como RATIFICADA toda la glosa);
- la IPS ya había aceptado algo al responder la glosa (BQ): hay que
  confirmar lo aceptado en la glosa inicial de la mesa;
- la misma glosa en dos archivos con cifras distintas, o con las mismas
  cifras pero con un aviso en una de las copias (con las mismas cifras y sin
  avisos, se toma una vez).

**Cuando la malla junta glosas.** A veces la malla trae una sola glosa por
una factura que en la mesa tiene dos o tres (caso real: 11 de las 130
mallas; la glosa de la malla es la suma exacta de esos renglones). Si la
entidad mandó **todo a una sola casilla** (todo levantado, todo aceptado o
todo sin conciliar), no hay nada que repartir: cada renglón va completo a
esa casilla, y el parte muestra la suma («ítem 63 TA0201 $45.900 + ítem 64
TA0801 $67.800 = $113.700»). En el caso real, las 11 venían levantadas al
100 %. **Si la malla parte la plata** (acepta una parte y levanta el resto),
repartirla entre los renglones es una decisión de plata: no se llena y va al
parte para una persona. Tampoco se llena si alguno de esos renglones ya
tiene algo decidido, si hay aceptado en la glosa inicial o si los mismos
renglones también suman otra glosa de las mallas.

**Las mallas de 2022 a 2024 (lote de 194 facturas, 20-10-2026).** Tienen la
misma forma, con cuatro diferencias que el motor ya entiende:
- **El radicado va en la misma casilla del rótulo:** «Radicado:
  2023P000000636 PART2     Lote: OG000020165».
- **Lo que la IPS aceptó al responder la glosa (BQ) va dentro de su «VALOR
  ACEPTADO IPS»:** la malla reparte toda la glosa. A la mesa entra solo lo
  que falta, así que se descuenta lo aceptado en la glosa inicial de la hoja.
  Ejemplo real: glosa $27.500, ya aceptado $21.900; la malla dice IPS $21.900
  y SSS $5.600, y la mesa queda con $5.600 levantados.
  - Si la glosa ya se aceptó entera en la glosa inicial, no hay nada que
    conciliar: el parte la cuenta aparte.
  - Si la malla dice que la IPS aceptó algo al responder y la hoja no trae
    nada aceptado en la glosa inicial de esa factura, no se escribe: va a
    revisar, para que no se vuelva RATIFICADO lo que ya se aceptó.
  - Si la malla y la hoja dicen cifras distintas de lo aceptado al responder,
    en la mesa vale lo de la hoja (con ella cierra la suma) y el parte lo
    avisa.
- **La observación trae la historia de las respuestas** («RESPUESTA MEDICA:
  …», «// 2DA RESPUESTA …»). El veredicto de la entidad es la primera frase,
  y solo esa se compara con las casillas. El valor que esa frase menciona no
  se compara: es el de un ítem del bloque, no el total.
- **El concepto de la frase** se arma con los tramos «IPS ACEPTA GLOSA …»
  de la observación, la primera oración de cada uno, separados por «;». Si
  la observación no dice qué aceptó la IPS, el concepto queda vacío y la
  mesa marca «falta concepto»: no se inventa.

Con eso, el lote de 194 queda así: 190 renglones llenos, 10 que ya estaban
aceptados completos en la glosa inicial y 1 sin malla (una devolución de
2021). Ninguno queda para revisar, y las cifras dan al peso con las mallas.

**Comprobado con el caso real.** Las 130 mallas de la Secretaría contra el
acta de 142 renglones (19-10-2026): se llenan los 142, sin nada para revisar,
con $52.500 aceptados y $14.309.237 levantados. Renglón por renglón da lo
mismo que el acta que se le entregó a Yesid ese día, armada aparte.

**Lo que se avisa al leer** (sin escribir nada): una fila con glosa y sin
número de factura; una malla sin el radicado en B5; una casilla de segunda o
última instancia con un texto que no se lee como pesos; un valor glosado que
no se puede leer.

**El parte.** Al terminar se ve cuántos renglones se llenaron, cuánto acepta
el hospital, cuánto levanta la entidad y cuánto queda ratificado; cómo
quedó toda la mesa; y las listas de lo que hay que revisar, lo que ya estaba
decidido, las glosas de las mallas sin renglón en la mesa, las repetidas,
los renglones de la mesa que ninguna malla trae y los archivos que no se
leyeron (con el motivo: un Excel viejo .xls se pide guardarlo como .xlsx).
Cada lista muestra 15 a la vista y el resto en «Ver las N restantes». El
radicado de la malla solo se escribe en los renglones que se llenaron (o que
ya estaban igual), no en los que van a revisar ni en los que decidió una
persona.

**Límites.** Un .zip de hasta 100 MB, 2.000 archivos y 300 MB desinflado;
cada Excel de hasta 30 MB; y todo lo que se sube de una vez (los Excel
sueltos más lo que traen los .zip ya desinflados), hasta 300 MB. Más grande,
se sube en partes. Las mallas se leen aparte, sin frenar al resto del motor
mientras tanto. Una mesa cerrada no se toca.

## Dónde está el código

- `app/services/acta_conciliacion_armar.py`: lee la hoja y escribe el acta
  sobre el modelo.
- `app/services/acta_conciliacion_excel.py`: lee un acta, la revisa y la
  optimiza.
- `app/services/mesa_conciliacion.py`: la mesa (guardar, ratificado
  automático, la frase del acta —`texto_de_la_conciliacion`,
  `texto_del_acta`—, «Por conciliar» a mano —`_leer_por_conciliar`—,
  eliminar y restaurar, firmas, `a_pdf`).
- `app/services/acta_conciliacion_pdf.py`: el PDF con la cara del acta 868.
- `app/services/mallas_conciliacion_entidad.py`: las mallas de la entidad
  (`leer_mallas`, `ubicar_columnas`, `aplicar_a_mesa`). Rutas
  `POST /mesa/{id}/completar-con-mallas` y el campo `mallas` de
  `POST /mesa/abrir`.
- `app/api/routers/conciliacion.py`: las rutas `/conciliaciones/mesa/…`
  (entre ellas `DELETE /mesa/{id}` y `POST /mesa/{id}/restaurar`) y
  `/conciliaciones/acta-excel/…`.
- `static/index.html`: la pantalla (busque `mesaPintar` y `mesaVisorMostrar`).

## Lo que falta

- Probar con una **hoja del ingeniero ya llena**: la que llegó venía vacía.
