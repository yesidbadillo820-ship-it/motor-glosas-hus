# Guía: `organizar_objeciones_adres_base.py` — BASE codificada del ADRES → OBJECIONES de DGH

Toma la **BASE_PARA_GLOSAS_CODIFICADA** del ADRES (las glosas ya con el código
del Manual Único puesto por el área) y entrega los dos archivos del lote.

---

## 1) Cuál de los dos bots del ADRES usar

| Si el archivo que le pasaron es… | Use |
|---|---|
| El Excel **«ADRES DANIEL»** crudo: `Cod Elemento`, `CODIGO NUMERICO`, `Valor Glosado`, `VALOR ACEPTADO`, y el auditor clasificando renglón por renglón | `organizar_objeciones_adres.py` |
| La **BASE_PARA_GLOSAS_CODIFICADA**: cuatro columnas y el código ya en TA0201 / SO6101 / CL0801 | **este bot** |

Son la misma glosa en dos momentos distintos: la BASE es lo mismo, ya
codificado.

---

## 2) Qué archivos necesita

| Parámetro | Archivo | Para qué |
|---|---|---|
| `--base` | `BASE_PARA_GLOSAS_CODIFICADA.xlsx` | La fuente: una fila por glosa |
| `--dgh` | `SERVICIOS_FACTURADOS_DGH.xlsx` (hoja `DGDATATABLE`) | Los servicios que DGH tiene facturados en cada factura. **Sin esto no se puede llenar `SLNSERPRO`** |
| `--manual-soat` | `MANUAL_SOAT_UVB.xlsx` | Traduce el código del hospital al del tarifario SOAT (`SERVICIO IPS` ↔ `CODIGO_SOAT`) |
| `--valor-glosado` | `VALOR_GLOSADO_ADRES_POR_FACTURA.xlsx` | Cuánto debe sumar cada factura. **Sin esto el archivo no cuadra con lo que reporta el ADRES** |
| `--homologador` | `01. Homologador Gold Standard CUPS a SOAT 2026.xlsx` | Respaldo del manual: **sólo tapa los códigos que el manual no trae** (2.586). Donde los dos hablan, manda el manual |
| `--errores` | Los archivos de errores que ya devolvió DGH | La memoria: lo que aceptó y lo que rechazó. **Páselos todos, siempre** |
| `--errores-al-grabar` | Los errores al GRABAR (hoja `VALIDACIONIMPORTACION`) **y** el archivo que se había subido | Lo que cada servicio vale de verdad en DGH, que a veces es unos pesos menos que en el export. Van de a par; se puede repetir |
| `--saldos` | `SALDOS_ADRES_DGH.xlsx` | Opcional. Para avisar si el ADRES objeta más de lo que la factura tiene de saldo |
| `--salida` | Carpeta destino | Ahí quedan los dos archivos |

La BASE trae cuatro columnas:

    FACTURA | CODIGO | VALOR GLOSA | OBSERVACION

---

## 3) De dónde sale el código del servicio (`SLNSERPRO`)

**Va el código SOAT que la glosa nombra** — 39145, 21102, 39143… La BASE no
trae columna de servicio: el código viene metido en el texto de la observación,
y de ahí lo saca el bot.

    4302- La reclamación presenta mayor valor en consulta
    -Procedimientos-39145-Consulta de urgencias. . POR VALOR $100
                     ╰──┬──╯
                  esto es lo que va en SLNSERPRO

**Ojo, que esto costó un cargue entero.** Para las cuentas del ADRES, DGH tiene
los servicios registrados por el **tarifario SOAT**, no por el CUPS del
hospital. Si en esa celda va el CUPS —`890793` la consulta de urgencias,
`873313` la radiografía de pierna—, DGH rechaza **todas** las filas con:

    cuenta por cobrar (HUS0000405315), servicio (890793):
    la cuenta por cobrar no tiene asociado el servicio.

Así se cayó el cargue del **02-09-2026**: las 41 filas, una por una. El
`MANUAL_SOAT_UVB` traduce entre los dos mundos (`SERVICIO IPS` ↔ `CODIGO_SOAT`)
y sirve para entender la equivalencia, pero **el archivo lleva el SOAT**.

### El ADRES manda la observación en DOS formas

Las dos hay que leerlas, porque los dos paquetes siguen llegando.

**Forma A** (paquete 31073): el servicio va en la mitad y el texto cierra con
el valor.

    … -Procedimientos-39145-Consulta de urgencias. . POR VALOR $100
       ╰────┬───────╯ ╰─┬─╯ ╰────────┬──────────╯
           tipo       código      descripción

**Forma B** (paquete del 21-09): al revés — el nombre primero y el código de
último, sin el valor al final.

    SE GLOSA--Terapia física, sesión-Procedimientos-29112
               ╰──────┬──────────╯ ╰────┬───────╯ ╰─┬─╯
                  descripción          tipo       código

La forma B se ancla en el **tipo de elemento**, que es un vocabulario cerrado
—`Procedimientos`, `Medicamentos`, `Dispositivos Médicos`, `Material de
Osteosíntesis`, `Insumo`, `No incluido manual tarifario`, `Reclamacion`— y no
en contar guiones: los códigos de medicamento son registros INVIMA con guión
adentro (`1982214-2`, `39007-02`) y contarlos de atrás para adelante los
partiría en dos.

**Hay elementos que el ADRES manda SIN código**, y no es un error del bot: el
tarifario SOAT no codifica dispositivos médicos, insumos ni material de
osteosíntesis. En el paquete del 21-09 fueron **547 de 1.650 glosas**. El
nombre sí se rescata, que es con lo que el auditor los ubica.

### Qué pasa entonces con el cruce contra el DGH

El bot sigue cruzando la glosa contra el export de servicios facturados, pero
ya **no** para llenar la celda: para mostrarle al auditor **a qué renglón
facturado apunta cada glosa** en el archivo de cruce, y para los avisos. Por eso
`--dgh` sigue valiendo la pena aunque no decida nada.

### Los cuatro escalones: ninguna celda sale vacía

DGH rechaza el archivo entero si `SLNSERPRO` viene en blanco, así que el bot
baja escalón por escalón hasta llenarla. **Ninguno inventa un código: todos
salen de esa misma factura.**

| # | De dónde sale el código | A quién le toca |
|---|---|---|
| 1 | **El código SOAT que la propia glosa nombra** | Las glosas de tarifa y de ayuda diagnóstica: `39145`, `21102` |
| 2 | **El renglón que el cruce encontró en el DGH de esa factura**, traducido al SOAT si el manual lo traduce | Los dispositivos, insumos y osteosíntesis que el ADRES manda sin código, pero con nombre |
| 3 | **El único código SOAT que nombran las otras glosas de esa factura** | Las causales de la reclamación entera, cuando la factura nombra uno solo |
| 4 | **El renglón de esa factura que mejor encaja**: palabras compartidas (2 puntos) y valor exacto (1 punto); si nada puntea, el de más peso | Lo que ningún escalón resolvió |

El escalón 4 es el que cierra el archivo. Ahí caen dos cosas de verdad:

- **El dispositivo que cada uno llama distinto.** El ADRES lo escribe con el
  nombre del proveedor —«CAUCHO SUCCION 3M X 6.4 MM. REF LM-86-300»— y el
  hospital con el suyo —«TUBO SILICONADO PARA SUCCION SIN CANULA DE YANKAUER»—.
  El nombre no cruza, pero el valor sí: los dos renglones son de **$37.800**.
- **La causal que va por la reclamación entera** («formulario incompleto»,
  «inconsistencia entre el formulario y los soportes»), que es por el total de
  la cuenta y no por un servicio. Ahí manda el renglón de más peso.

Dos glosas no se amontonan en el mismo renglón mientras quede otro libre.
**Todo lo que llena el escalón 4 queda marcado en `REVISAR`** para que el
auditor lo confirme antes de subir.

---

## 3.sexies) El archivo se arma desde los servicios que DGH tiene glosados

**El cambio de fondo del 22-09-2026, y el que hizo que cuadraran los
servicios y no sólo la plata.** Se venía partiendo de la glosa del ADRES y
buscándole un servicio donde colgarla. Es al revés: DGH lleva la cuenta por
cobrar servicio por servicio, y la objeción se le pone a **cada servicio que
él ya tiene glosado, por el valor que ese servicio vale**.

Lo enseñó la `HUS0000462678`:

| | |
|---|---|
| Renglones que DGH tiene glosados | **88** por **$16.024.268** |
| Lo que el ADRES reporta glosado | **$16.024.171** — $97 de diferencia |
| Glosas que traía el detalle del ADRES | **111** por **$18.933.217** |

**No sobra plata: sobran causales.** El mismo servicio viene glosado por
varias —el hemocultivo `19514` seis veces en el ADRES y tres en DGH— y
sumarlas todas es objetar la misma plata dos y tres veces. De ahí salían los
$2,9 millones de más y los mensajes de «el VALOR OBJECION no puede ser mayor
al valor del servicio».

Anclando en DGH **todo cuadra solo**: cada servicio queda con su valor exacto,
así que ningún renglón se pasa, ninguna suma se pasa, y el código es el que la
cuenta tiene porque sale de ella.

### Cómo se empareja

A cada renglón del DGH se le busca su glosa en la BASE, y una glosa se usa una
sola vez:

1. **Por código**, contra el del tarifario: el export trae el CUPS del hospital
   (`873122` la radiografía de antebrazo) y el manual lo traduce al que DGH
   muestra (`21101`), que es el que la glosa nombra.
2. **Por nombre y valor**, para los dispositivos y medicamentos que el ADRES
   manda sin código: «COLLAR CERVICAL PARA INMOVILIZACION TALLA S» ↔
   `FMQ0319-S`.
3. **Sólo por valor**, de último recurso.

El renglón del DGH al que ninguna glosa le corresponde **no se objeta**: el
ADRES no lo glosó.

### El segundo paso, para no dejar plata por fuera

Si con lo emparejado no se llega a lo que el ADRES reporta glosado, se siguen
objetando servicios del DGH —de mayor a menor— con las glosas que quedaron sin
usar. La plata que el ADRES reporta es real; lo que falla es que su detalle no
siempre nombra el servicio de forma que se pueda emparejar. En la
`HUS0000462534` el primer paso sólo resolvía 2 de 6 renglones y faltaban $8
millones. Todo lo que entra por este segundo paso queda marcado en `REVISAR`.

### Lo que falta para que sea exacto

La columna **`IDRIPS` sigue vacía** porque el export de servicios facturados no
la trae. Es el `Id RIPS` de la pantalla de glosas de DGH —`44593`, `44958` y
`45323` para los tres hemocultivos— y es lo que distingue un renglón de otro
cuando el mismo servicio va varias veces. **Si se consigue ese export** (con
`Tipo · Id RIPS · Servicio · Valor Servicio`), el emparejamiento deja de
depender de nombres.

Con `--desde-la-base` se arma como antes, sólo para comparar.

---

## 3.septies) El valor que DGH dijo al grabar manda sobre el del export

El cargue del 22-09-2026 dejó **9 facturas por fuera** (DGH rechaza la factura
entera si una sola fila falla). Una de las causas se pudo probar con lo que DGH
ya había contestado antes, y el bot la corrige solo.

En la `HUS0000466660` la bomba de infusión `FMQ0158` vale **$82.236** en el
export y **$82.234** en DGH. El archivo la objetó por $82.236 —$2 de más— y
DGH tumbó la factura. DGH lo había dicho el 22-09 al grabar:

    El VALOR OBJECION no puede ser mayor al valor del servicio (82.234,00).

Esa hoja (`VALIDACIONIMPORTACION`) no trae la factura, sólo el `Documento`
(el `CDCONSEC`), así que se le pasa al bot **junto con el archivo que se
subió**: `--errores-al-grabar ERRORES_2.xlsx OBJECIONES_que_se_subio.xlsx`. El
bot busca en la factura el renglón que vale **un poco más** (hasta $100) y le
pone el valor de DGH. Si dos renglones podrían ser, no adivina: avisa y no toca
ninguno. Nunca sube un valor —objetar de menos DGH no lo rechaza—.

**Los códigos que Excel guardó como número.** El manual trae 6.080 códigos
del hospital como número, y un número no tiene cero adelante: el bloqueo
simpático `053114` está como `53114`. El bot ahora los registra también con el
cero (el CUPS tiene seis cifras), así que el manual manda sobre 435 códigos que
antes tapaba el homologador.

**El código: cuando DGH rechaza la traducción del manual, va el de la glosa.**
La respuesta de DGH al cargue del 24-09 (pantalla «Validación Proceso
Importación») rechazó cuatro filas, todas con «la cuenta por cobrar no tiene
asociado el servicio»:

| Factura | Renglón | El manual dice | La glosa nombra | DGH ya había aceptado |
|---|---|---|---|---|
| `HUS0000467077` | ecografía `881701` (×2) | `31122` | `31108` | `31108`, en esa misma cuenta (21-09) |
| `HUS0000462496` | catéter yugular `389102` | `37504` | `9185` | `9185`, en la `HUS0000468465` |
| `HUS0000463165` | catéter yugular `389102` | `37504` | `9185` | `9185`, en la `HUS0000468465` |

Así que ahora, **sólo cuando DGH ya rechazó la traducción en esa cuenta**
(`--errores`), va el código que nombra la glosa si DGH lo aceptó —en esa cuenta,
o si no en otra—. Sin ese rechazo la traducción no se toca: en la
`HUS0000465872` la misma ecografía entró con `31122`. (Por eso la primera
versión de la regla, que cambiaba el código con sólo ver el de la glosa
aceptado, se había quitado: cambiaba dos facturas que ya habían entrado.)
El renglón queda con ese código para que el cupo y las comprobaciones lo
cuenten igual, y en `REVISAR` sale qué rechazó DGH.

La pantalla de DGH se puede pasar al bot copiando el archivo que se subió y
agregándole la columna `MensajeValidacion` con el mensaje de cada fila
rechazada (DGH cuenta las filas como Excel: el encabezado es la fila 1).

---

## 3.quinquies) Ningún servicio carga más plata de la que vale

**La tercera cosa que DGH comprueba**, y la que tumbó el cargue del
**22-09-2026** con 49 mensajes:

    El VALOR OBJECION no puede ser mayor al valor del servicio (72.000,00).
    El TOTAL de conceptos objetados al servicio 35102 es mayor que el valor
    del servicio.

Son **dos reglas**: ningún renglón objeta más de lo que vale su servicio, y la
suma de los renglones que caen sobre el mismo servicio tampoco. El export del
DGH trae ese valor —`Vr_SERVICIO`— y los importes que DGH reclamó coinciden con
él uno a uno, así que es el cupo bueno. Antes el bot colgaba la glosa del
servicio que mejor encajaba **por nombre**, sin mirar si la plata cabía: en la
`HUS0000462372` había $409.500 colgados de un servicio de $72.000.

`repartir_por_capacidad()` reparte por cupo, factura por factura:

1. **Primero las glosas que nombran su servicio.** Si el cupo alcanza, ahí se
   quedan: ésa es la verdad del ADRES y no se mueve.
2. **Después las demás, de mayor a menor**, al servicio con cupo que mejor
   encaje — y entre los que caben, **al que menos cupo le sobre**, para que los
   renglones grandes queden libres para las glosas grandes (con «el de más
   cupo» había que partir 326 renglones; así, 86).
3. **Lo que no cabe en ningún servicio suelto se reparte entre varios.** Les
   pasa a las causales de la reclamación entera, que son por el total de la
   cuenta. **La plata y la causal no cambian**: los pedazos suman exactamente
   lo mismo, y todos quedan marcados en `REVISAR`.

Antes de repartir vale la pena mirar que la plata quepa: en el lote del 22-09,
las 37 facturas objetaban $261,8 millones contra $274,2 facturados, así que
cabía. Si no cupiera, el ADRES estaría objetando más de lo que el hospital
facturó y eso es para reclamárselo, no para acomodarlo.

---

## 3.quater) El veredicto de DGH: lo único que sabe qué tiene cada cuenta

**La regla de 3.ter estaba mal, y el segundo archivo de errores lo demostró.**
Del primero se había concluido que «un código del export del DGH de esa factura
pasa». No pasa: el archivo del **21-09-2026** rechazó **65 códigos que estaban
en ese export**. El export de servicios facturados **no es** la lista de lo que
la cuenta por cobrar tiene.

Y buena parte de esos rechazos eran culpa del bot, no del dato: el paso que
cambia el código escribía **el código del export tal cual, sin traducirlo** con
el `MANUAL_SOAT_UVB`. La prueba está en el mismo archivo:

| Código | Qué es | Veredicto de DGH |
|---|---|---|
| `10A004` | el del hospital | **rechazado** |
| `38134` | su traducción del manual | **aceptado en 9 facturas** |
| `221401` | NASOSINUSCOPIA, el del hospital | **rechazado** |
| `18108` | su traducción del manual | lo que había que escribir |

**En la celda va siempre el código del tarifario, nunca el del hospital.**

### De dónde sale la verdad

Lo único que sabe qué servicios tiene una cuenta por cobrar es **lo que DGH ya
dictaminó**. Por eso el bot ahora lee los archivos de errores con `--errores`:
son el archivo que se subió con una columna más, `MensajeValidacion` —vacía si
lo aceptó, con el motivo si lo rechazó—. De los dos archivos salen **287
códigos aceptados y 124 rechazados**, y el veredicto es del **código**, no del
renglón: en los 1.607 renglones no hay uno solo aceptado en una factura y
rechazado en otra.

Con eso, el bot **nunca vuelve a escribir un código que DGH ya tumbó**. Guarde
todos los archivos de errores y páselos siempre: cada uno es memoria que no se
vuelve a perder.

```powershell
    --errores "D:\ADRES\ERRORES_18-09.xlsx" "D:\ADRES\ERRORES_21-09.xlsx" ^
```

> **Ojo, el manual manda sobre el homologador — pero el homologador tapa sus
> huecos.** Donde los dos dicen cosas distintas —el `814505` es `18235` para el
> `MANUAL_SOAT_UVB` y `13725` para el *Homologador Gold Standard CUPS→SOAT
> 2026*—, vale el manual: de los 124 códigos rechazados, su traducción acierta
> 30 veces y la del homologador ninguna. Lo confirmó el área el 22-09-2026.
>
> Pero el manual tiene huecos, y ahí el homologador sí manda: el `053114` del
> bloqueo simpático **no está en el manual**, y sin su `1503` la
> `HUS0000462534` se quedaba sin cupo para $3.488.200. Son 2.586 códigos que
> el manual no traía. Por eso se pasan los dos archivos.

---

## 3.ter) La comprobación que DGH hace de verdad

**Lo que costó 146 renglones el 18-09-2026.** Veníamos dando por hecho que el
código SOAT que la glosa nombra siempre servía. No es así: DGH sólo acepta un
servicio que **la cuenta por cobrar de esa factura** tenga asociado, y si no lo
tiene rechaza el renglón con

    Consecutivo (7), fila (45), cuenta por cobrar (HUS0000462027),
    servicio (39006): la cuenta por cobrar no tiene asociado el servicio.

Medido sobre los 927 renglones de ese cargue, sin una sola excepción en contra:

| Lo que llevaba el renglón | Aceptados | Rechazados |
|---|---|---|
| Un código del export del DGH **de esa factura** | **408** | 0 |
| Su traducción con el `MANUAL_SOAT_UVB` | **368** | 0 |
| Cualquier otra cosa | 5 | **146** |

Los 88 más repetidos de los rechazados son la **familia quirúrgica**:
honorarios de cirujano (28), de anestesiólogo (21), de ayudantía (20) y
derechos de sala (19). El hospital no los registra como servicio aparte en la
cuenta del ADRES, así que el `39006` de «Honorarios Cirujano Grupo 08» no
existe para DGH por más que el ADRES lo nombre.

Por eso el bot, **después** de los cuatro escalones, comprueba renglón por
renglón que la cuenta tenga el servicio, y el que no lo tenga lo cambia por el
renglón de esa misma factura que mejor encaja (`cambiar_los_que_la_cuenta_no_
tiene()`), marcándolo en `REVISAR` con el código que la glosa nombraba. **La
plata y la causal no se tocan**: sigue siendo la misma objeción por el mismo
valor; lo que cambia es a qué servicio de la cuenta se cuelga.

> **Ojo con los honorarios.** Cuando la factura no ofrece nada equivalente —y
> con los honorarios y los derechos de sala casi nunca ofrece— el servicio que
> queda es un **sustituto** para que DGH acepte el renglón, no el servicio
> real. En `HUS0000462027` la cuenta tiene un solo servicio (`221401
> NASOSINUSCOPIA`) y ahí quedaron las dos glosas. Eso es lo que el auditor
> revisa en `REVISAR` antes de subir.

---

## 3.bis) El cuadre contra lo que el ADRES reporta glosado

El detalle que manda el ADRES **cuenta la misma plata más de una vez**: encima
del renglón por renglón mete una fila por cada causal de reclamación con el
**total del FURIPS**, y varias causales cargan el mismo dinero. En el lote del
21-09 el detalle sumaba **$445.185.555** contra los **$261.806.946** que el
propio ADRES reporta como glosado.

Con `--valor-glosado` el bot deja cada factura sumando **exactamente** lo que
el ADRES reporta. Quita de menos invasivo a más:

1. **Las causales de la reclamación entera**, que repiten el total.
2. **Un grupo de causal completo**, cuando lo que queda da la cifra exacta
   (prueba combinaciones de hasta cuatro códigos de glosa).
3. **El subconjunto más ajustado por encima de la meta** y, de último recurso,
   **ajustar el renglón mayor** para cerrar la diferencia.

Nada se pierde: lo quitado y lo ajustado va al archivo de cruce, en `REVISAR`,
con el motivo. Y como `CROTIPOBJ` es de la factura entera, se vuelve a decidir
con los renglones que quedaron: si el cuadre se llevó los clínicos, la factura
dejó de ser MIXTA.

## 4) Las cuatro reglas fijas del área

Se comprueban con `verificar_reglas()` **sobre el archivo terminado**, en cada
corrida, no de memoria:

1. **`CTNCENCOS` va vacía siempre.** El export del DGH trae el *nombre* del
   centro de costo y la columna es de código. El dato sí se muestra en el
   archivo de cruce, como pista.
2. **`CROTIPOBJ` se decide por FACTURA**, no por renglón: **0 = ADMINISTRATIVA**
   (sólo TA/FA/SO/AU/CO…), **1 = MEDICA** (sólo CL), **2 = MIXTA** (CL junto con
   administrativas).
3. **`SLNSERPRO`: prohibido inventar códigos, ninguna celda vacía, y el
   servicio tiene que existir en la cuenta por cobrar.** Todo código escrito
   sale de esa misma factura, y además **está en el export del DGH de esa
   factura o es su traducción del manual del SOAT** — lo demás DGH lo rechaza
   (ver 3.ter). Se comprueba sobre el archivo terminado.
4. **Los totales cuadran con lo que reportó el ADRES.** Con `--valor-glosado`
   manda la cifra del ADRES: lo que el detalle repite se quita y queda listado
   en `REVISAR`. Sin ese archivo el bot entrega el 100% de los renglones tal
   como vinieron, sin tocar un solo valor.

---

## 5) Los avisos (no cambian el archivo, sólo avisan)

| Aviso | Qué encontró |
|---|---|
| **objeta más que el saldo** | La factura tiene menos saldo que lo que el ADRES le glosó. Casi siempre es la misma glosa contada dos veces |
| **objeta más que lo facturado** | La suma de las objeciones de un servicio pasa lo que el hospital facturó en ese renglón |
| **dos objeciones sobre el mismo renglón** | Dos glosas quedaron sobre el mismo `SLNSERPRO`. Puede ser legítimo (una de tarifa y una clínica), pero también es la forma en que se ve un cruce que erró. Las glosas de cien pesos nunca se pasan de lo facturado, así que el aviso de valor no las ve |

Ninguno toca el archivo: la regla del 100% de los renglones manda. Los tres
salen en la consola para que el auditor los reclame.

---

## 6) Cómo se corre

**Se corre con la sesión normal de Windows, sin «ejecutar como administrador».**
Cierre Excel antes (el bot escribe los dos .xlsx).

```powershell
cd C:\motor-glosas\repo
py tools\organizar_objeciones_adres_base.py ^
    --base          "D:\ADRES\BASE_PARA_GLOSAS_CODIFICADA.xlsx" ^
    --dgh           "D:\ADRES\SERVICIOS_FACTURADOS_DGH.xlsx" ^
    --manual-soat   "D:\ADRES\MANUAL_SOAT_UVB.xlsx" ^
    --homologador   "D:\ADRES\HOMOLOGADOR_CUPS_SOAT_2026.xlsx" ^
    --errores       "D:\ADRES\ERRORES_18-09.xlsx" "D:\ADRES\ERRORES_21-09.xlsx" ^
    --errores-al-grabar "D:\ADRES\ERRORES_2.xlsx" "D:\ADRES\OBJECIONES_que_se_subio.xlsx" ^
    --valor-glosado "D:\ADRES\VALOR_GLOSADO_ADRES_POR_FACTURA.xlsx" ^
    --saldos        "D:\ADRES\SALDOS_ADRES_DGH.xlsx" ^
    --salida        "D:\ADRES\OBJECIONES"
```

Instalación, una sola vez:

```powershell
py -m pip install openpyxl
```

---

## 7) Qué entrega

| Archivo | Para qué |
|---|---|
| `OBJECIONES_ADRES_<DDMMAAAA>.xlsx` | **El que se sube a DGH.** Hoja `OBJECIONES`, 16 columnas |
| `CRUCE_ADRES_<DDMMAAAA>.xlsx` | El respaldo del auditor. Hojas `CRUCE` (renglón por renglón: qué decía el ADRES, con qué cruzó y con qué confianza), `REVISAR` (lo que quedó sin cruce, en BAJA o con alerta) y `RESUMEN` |

El bot **devuelve código de error si alguna regla falla**, así que si se
encadena en un `.cmd` la corrida se detiene sola.

**Antes del cargue masivo, el piloto de UNA factura** — y revise en la hoja
`REVISAR` los renglones que el bot completó o repartió: son los que necesitan
ojo humano antes de subir.

---

## 8) Lo que se vio en el lote del 17-09-2026

42 glosas, 28 facturas, **$147.000**. Casi todo son diferencias de cien pesos
(«mayor valor en consulta», «mayor valor en ayuda diagnóstica»).

- **Ninguna celda salió vacía.** 41 renglones llevan el código SOAT que su
  propia glosa nombra —`39145` la consulta de urgencias, `21102` la ayuda
  diagnóstica— y 1 se completó con el `39143` que nombra la otra glosa de su
  factura.
- **`HUS0000464331`**: $143.000 glosados contra $71.500 de saldo. Dos glosas
  `SO6101` por $71.500 cada una sobre una factura con **un solo servicio** de
  $71.500. El aviso de saldo lo marcó; es para reclamárselo al ADRES.
