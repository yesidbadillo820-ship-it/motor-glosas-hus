# Quitarle al detallado lo que ya se aceptó (`descontar_aceptado_detallado.py`)

Cuando el equipo termina de responder las glosas en la macro, algunos ítems
quedan como **SE ACEPTA** con un **VALOR ACEPTADO**: esa plata el hospital ya
no la está reclamando. Este bot **se la quita al detallado de cada factura** y
vuelve a cuadrar los totales, para que lo que se radica sea exactamente lo que
se sigue reclamando.

Trabaja sobre los Excel **por factura** (los que salen del ajustador o de
`glosas_adres_por_factura.py`) y sobre la **macro de respuesta** del paquete.

---

## Cómo se usa

```
py tools\descontar_aceptado_detallado.py ^
    --detallados "D:\...\EXCEL_POR_FACTURA_31068" ^
    --macro      "D:\...\RTA GLOSA ADRES PAQ 31068 - ok ok.xlsx" ^
    --salida     "D:\...\POR_FACTURA_31068_SIN_ACEPTADO" ^
    --bitacora   "D:\...\DESCUENTOS_31068.csv"
```

Requiere una sola vez: `py -m pip install openpyxl`

| Opción | Para qué |
|---|---|
| `--detallados` | La carpeta (o el patrón) con un Excel por factura. |
| `--macro` | El Excel de la macro, con la columna **VALOR ACEPTADO**. |
| `--salida` | Carpeta donde deja los archivos ya descontados. Los originales **no se tocan**. |
| `--bitacora` | CSV con una línea por servicio descontado. Muy recomendado. |

---

## Qué hace exactamente

1. **De la macro se queda solo con lo aceptado.** Únicamente las filas con
   VALOR ACEPTADO mayor que cero. Y descarta —avisando— dos clases de fila que
   no se pueden usar:
   - las que dicen **SE OBJETA** o **SE SUBSANA** en la observación: ese
     servicio se sigue reclamando completo, así que no puede tocar el
     detallado. Si además trae valor aceptado, la macro se está contradiciendo
     y el auditor tiene que verlo;
   - aquellas donde el **valor aceptado es mayor que el valor reclamado** de la
     misma fila. Eso es imposible —no se puede aceptar más de lo que se cobró—
     y pasa cuando la columna del Excel quedó corrida un renglón.
2. **Cruza contra el detallado.** No por código a secas: el detallado usa el
   código del hospital (`FMQ0046`) y la macro el del ADRES
   (`2016DM-0000315-R2`). Se usa el mismo motor de rondas del ajustador —
   código → descripción → cantidad y valor → valor — con emparejamiento único,
   para que dos servicios no se roben el mismo descuento.
3. **Le baja la plata al renglón.** Si lo aceptado son **unidades enteras** y
   queda al menos una, le baja la **cantidad** y deja el precio unitario como
   está; si no, conserva la cantidad y recalcula el unitario.
4. **Si el renglón es desglose de una cirugía, también le baja al procedimiento**
   que lo contiene: es ese el que va al subtotal.
5. **Recalcula el subtotal, el total de la orden y el total en letras.**
6. **Lo que ya venía descontado no se vuelve a descontar.**
7. **Lo que no cruza se informa, no se adivina.** Queda en la bitácora.

El formato del detallado no se toca: celdas combinadas, anchos, bordes y
formato de moneda quedan igual.

### Ejemplo (factura HUS352890 del paquete 31068)

```
ANTES    39145 CONSULTA DE URGENCIAS   1,00   $85.800  →  VR ENT  $85.800
         FMQ0046 VENDA DE GASA         5,00    $9.400  →  VR ENT  $47.000
         SUBTOTAL $132.800

En la macro, la consulta quedó SE ACEPTA con VALOR ACEPTADO $2.400.

DESPUÉS  39145 CONSULTA DE URGENCIAS   1,00   $83.400  →  VR ENT  $83.400
         FMQ0046 VENDA DE GASA         5,00    $9.400  →  VR ENT  $47.000
         SUBTOTAL $130.400
```

---

## Lo más delicado: los renglones sin número

Una cirugía se imprime así: un renglón **con número de consecutivo** (el
procedimiento, con su valor total) y debajo, **sin número**, el desglose de ese
valor — cirujano, anestesiólogo, ayudantía, derechos de sala, materiales. Ese
desglose **no vuelve a sumar**: ya está dentro del procedimiento.

Pero cuando al paciente le hicieron **varias cirugías**, debajo del mismo
procedimiento se imprimen los honorarios de todas, y **los de la segunda en
adelante sí suman**, porque no están dentro de ningún renglón.

El bot lo resuelve acumulando: los primeros renglones sin número se van sumando
hasta completar exactamente el valor del procedimiento que tienen encima —ese
es su desglose y no cuenta—; **lo que siga después es cirugía aparte y sí
cuenta**. Y el subtotal **nunca se recalcula desde cero**: se toma el que ya
trae el archivo, que es el bueno, y solo se le resta lo descontado.

**La comprobación de cierre.** Antes de guardar, el bot se pregunta: «la suma de
los renglones que doy por buenos, ¿reproduce el subtotal que trae el archivo?».
Si no lo reproduce, es que esa factura no se entendió: entonces solo descuenta
los servicios **numerados** —que siempre suman— y deja el aviso
**REVISAR A MANO** en la bitácora. Nunca escribe un subtotal que no pueda
justificar. En el paquete 31068 el modelo cuadra en **318 de las 320** facturas.

### Los dos errores que enseñaron esta regla

- **Recalcular el subtotal desde cero** daba **$106 millones de menos**, porque
  en 50 facturas los honorarios sí suman aparte.
- **Decidir de una sola vez para toda la factura** dejó la **HUS388262** con el
  subtotal **$1.400.050 por encima** de lo que correspondía: tenía dos
  osteosíntesis, y el bot dio por «informativos» los honorarios de la segunda,
  que sí sumaban. Esa factura alcanzó a entregarse mal antes de detectarse.

El contador de servicios de la fila del subtotal **se conserva tal como venía**:
este bot cambia valores, nunca borra renglones, así que no tiene por qué
moverlo.

---

## Lo que enseñó el paquete 31078 (16-09-2026)

### La macro ya no es una sola hoja

El Excel que hoy exporta el motor trae primero las hojas de lectura —CÓMO LEER,
RESUMEN, POR QUÉ NOS GLOSAN, POR ÁREA Y CENTRO, POR GESTOR, FACTURAS— y el
detalle renglón por renglón queda de última, en **Hoja1**. El bot tomaba la
primera hoja a ciegas, no encontraba ni una factura y contestaba, tan tranquilo,
que **no había nada que descontar**. Ahora busca la hoja que de verdad trae
facturas del hospital.

### El segundo modelo del subtotal

Hay facturas donde el sistema imprime el CUPS de la cirugía **como dato**, con
su tarifa de referencia, y lo que de verdad cobra son los renglones de abajo. Ahí
el que no suma es el **procedimiento**, justo al revés del modelo de siempre. Se
nota en que su valor no es la suma de lo que trae debajo. El bot prueba los dos
modelos y se queda con el que **reproduce exacto** el subtotal del archivo.

En la **HUS411830** eso valía $105.400 que se le quitaban a los honorarios y no
bajaban de ninguna parte del total.

### Lo aceptado en el desglose también le baja al procedimiento

Cuando el hospital acepta plata de un renglón que **no suma** —los honorarios
del cirujano dentro de una cirugía—, bajarle el valor a ese renglón no basta:
esa plata también está dentro del procedimiento que lo tiene encima, que es el
que va al subtotal. Si no se le baja también al procedimiento, el detallado **le
sigue cobrando a la ADRES algo que el hospital ya aceptó**.

Solo se hace cuando el modelo **reproduce** el subtotal del archivo. Si el
subtotal no se pudo explicar, no se toca nada de esto y queda el aviso de
revisar a mano: nunca se escribe un total que no se pueda justificar.

En la **HUS455655** eran $12.900 repartidos entre cirujano, anestesiólogo,
ayudantía, derechos de sala y materiales de dos cirugías.

### El detallado que ya venía trabajado

Algunos detallados llegan con el trabajo hecho a mano: el gestor ya le bajó al
renglón lo que el hospital aceptó. Volver a bajárselo lo dejaría **cobrando de
menos**, y eso es plata del hospital que se pierde sin que nadie lo note.

Se reconoce por el **valor unitario**: quien descuenta a mano le baja el
unitario, y lo que le bajó —por la cantidad del renglón— da exactamente lo
aceptado. Mirar solo el total no sirve: la **HUS413200** trae una sola ampolla de
IOBITRIDOL ($103.000) de las dos que la ADRES reclama ($206.000) y acepta una;
ahí «lo que tiene más lo aceptado» también da el reclamado y el renglón **no**
estaba tocado.

Se pide además que cantidad × unitario dé el valor del renglón: si no cuadra, no
lo descontó nadie, es el sistema el que imprime un unitario que no corresponde
(**HUS408311**).

En el 31078 llegaron así la **HUS407676** ($71.600), la **HUS409911** ($2.500) y
un renglón de la **HUS410035** ($690).

### La tarifa no se inventa

Repartir el descuento en el unitario imprimía tarifas que no existen: en la
**HUS407819**, de 19 Ensure a $13.700 se aceptaron 5, y el detallado salía con
`19 x $10.094,74` en vez de `14 x $13.700`. Eso se presta para una **glosa nueva
por tarifa** sobre un renglón que estaba bien. Ahora, cuando lo aceptado son
unidades enteras y queda al menos una, baja la **cantidad** y el unitario queda
intacto. Si el renglón queda en cero se conserva la cantidad y el unitario va a
cero, que es como lo dejan los gestores.

### Una letra no puede perder la plata

`HUMIFICADOR DE BAJO FLUJO` (ADRES) y `HUMIDIFICADOR DE BAJO FLUJO` (hospital)
son el mismo insumo con un error de dedo. Las rondas por código, descripción y
valor no los juntaban y esos $13.200 se quedaban sin descontar. Hay una última
ronda por **parecido casi total** (92%), que solo cruza si la pareja es única de
los dos lados, para no cruzar por descarte dos servicios distintos.

---

## Lo que enseñó el paquete 31112 (13-11-2026)

### El laboratorio arterial tiene el mismo código

El hospital cobra el sodio (`19891`, $40.500) y el sodio arterial (`19891G`,
$41.900), y el ADRES los reclama los dos como «19891 - Sodio». En la
**HUS463165** el ADRES glosó el arterial por mayor valor («se reconoce el valor
de 40500») y el hospital aceptó los $1.400. El cruce por código se iba al sodio
normal, que ya vale la tarifa, y el bot lo daba por «ya descontado»: los
**$5.300** de sodio, potasio, cloruro y calcio no salían de ninguna parte.

Ahora, si el renglón cruzado por código no trae el valor que reclama la fila, y
hay **un único** renglón libre con el mismo código más una letra que sí lo trae,
lo aceptado sale de ese. En la bitácora queda `CRUCE_POR = codigo-variante`.

### La cirugía que nombra el ADRES

Los componentes de una cirugía (cirujano, sala, materiales) valen lo mismo en
todas las del mismo grupo. La **HUS462534** traía una rizotomía (1501) y dos
bloqueos simpáticos (1503), todos del grupo 12. El hospital aceptó los
componentes de **uno de los bloqueos** ($1.744.100), y el cruce por cantidad y
valor se los quitaba a la rizotomía, la única con una unidad de cada uno. El
total daba igual, pero el detallado mostraba quitada la cirugía que no era.

El ADRES lo dice en la anotación (columna P de la macro): «(HONORARIOS CIRUJANO
GRUPO 12 - **1503** - BLOQUEOS SIMPÁTICOS POR REGIONES)». Ahora el bot la lee: si
el renglón cruzado no cuelga de ese procedimiento, lo aceptado pasa al
**único** componente libre con el mismo código que sí cuelga de él. El bloqueo
queda en 1 con sus componentes, y la rizotomía, entera. En la bitácora queda
`CRUCE_POR = procedimiento-de-la-anotacion`.

En los dos casos, si hay dos candidatos, no se adivina: se queda el cruce de
siempre.

---

## La bitácora (lo que hay que revisar)

Una línea por servicio descontado, con separador `;` para que Excel la abra
directo:

| Columna | Qué dice |
|---|---|
| FACTURA / ESTADO | El número y si quedó AJUSTADA, SIN_ACEPTADO o ERROR. |
| SUBTOTAL_ANTES / SUBTOTAL_DESPUES | El valor de la factura antes y después. |
| DESCONTADO | Lo que se le quitó en total. |
| ACEPTADO_EN_LA_MACRO | Lo que dice la macro que se aceptó. |
| **CUADRA** | **SI** o **NO**: compara las dos anteriores. |
| CODIGO / SERVICIO | El renglón tocado. |
| VR_ENT_ANTES / ACEPTADO / VR_ENT_DESPUES | La cuenta del renglón. |
| CRUCE_POR | Por dónde cruzó (código, descripción, valor…). |
| CAUSALES | Las causales de glosa de ese ítem. |
| AVISOS | Lo que no cruzó o lo que hay que revisar. |

**Filtre por CUADRA = NO.** Son las facturas donde el descuento no coincide con
la macro: o el servicio aceptado no está en el detallado, o el aceptado es
mayor que el valor del servicio (ahí el bot descuenta hasta cero, nunca deja
valores negativos, y lo avisa).

Un Excel dañado no tumba el lote: esa factura queda en ERROR y las demás siguen.

Y si la macro le acepta plata a una factura que **no tiene detallado** en la
carpeta, esa factura igual sale en la bitácora con estado **SIN_DETALLADO** y
su valor: esa plata se seguiría reclamando sin que nadie se entere.

---

## Resultado del paquete 31068 (18-08-2026)

| | |
|---|---|
| 320 facturas, valor antes | **$714.332.224** |
| Menos lo aceptado | **$88.870.607** |
| **TOTAL FINAL que sigue reclamando el hospital** | **$625.461.617** |

Para mirar antes de radicar: **12 facturas con CUADRA = NO** ($2.747.060),
**2 con REVISAR A MANO** (HUS384132 y HUS392442), **1 con OJO CON LA MACRO**
(HUS396996, la fila corrida) y **2 SIN_DETALLADO** (HUS367368 y HUS394817, por
$12.800).

### La fila corrida de la HUS396996

Una fila de la macro —una sola en 4.619— dice **SE OBJETA** y aun así trae
**$758.700 aceptados** sobre un servicio de **$73.500**. La columna VALOR
ACEPTADO quedó corrida un renglón: ese valor es el del tórax de la fila
siguiente. Sin las dos guardas, el bot borraba del detallado una radiografía de
mano que el hospital **sigue reclamando**. Ahora la salta y avisa. **Esa factura
hay que revisarla completa**: por el mismo corrimiento, al tórax se le descontó
$7.800 cuando el equipo lo aceptó por $758.700.


---

## El bot de doble clic

`tools\DETALLADOS SIN ACEPTADO Y PDF.cmd` hace los dos pasos seguidos, sin
escribir comandos: pide la **carpeta con un Excel por factura** y el **Excel de
respuesta del motor**, y deja al lado de la carpeta:

| Qué | Dónde |
|---|---|
| Los Excel ya descontados | `<carpeta>_SIN_ACEPTADO` |
| Un PDF por factura | `<carpeta>_PDF` |
| La bitácora del descuento | `<carpeta>_DESCUENTOS.csv` |

Se corre con la **sesión normal del auditor**, sin permisos de administrador.
Instala `openpyxl` solo la primera vez. Para el PDF usa el Excel del equipo y,
si no hay, LibreOffice.

> Si LibreOffice está instalado a pedazos, la conversión falla con
> «source file could not be loaded», que parece un archivo dañado y no lo es:
> falta el módulo **Calc**. Se arregla reinstalando LibreOffice completo.
