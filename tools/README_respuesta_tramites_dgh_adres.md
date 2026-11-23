# Respuesta de trámites en DGH — ADRES / FURIPS

Último paso del ciclo ADRES. Después de objetar en Dinámica Gerencial (DGH) y de
radicar ante la ADRES la respuesta a las glosas, DGH pide registrar la
**respuesta del trámite**. Este bot llena las cuatro columnas del cargue en
**todos** los renglones del export de seguimiento:

| Columna | Qué lleva |
|---|---|
| `AI` FECHA DE CARGUE | la fecha en que se radica la respuesta |
| `AJ` CODIGO RESPUESTA | `RE9901` no se acepta nada · `RE9801` se acepta una parte · `RE9702` se acepta todo |
| `AK` VALOR ACEPTADO | lo que el hospital reconoció, con tope en lo objetado |
| `AL` OBSERVACION | la respuesta radicada, o el porqué de que no haya reconocimiento |

**No deja renglones vacíos.** Un renglón sin las cuatro columnas hace que DGH
rechace el cargue y la glosa se queda sin responder.

**Cada dato va en la columna que dice su encabezado.** El bot busca, a la derecha
de `AH`, los encabezados FECHA DE CARGUE, CODIGO (DE) RESPUESTA, VALOR ACEPTADO y
OBSERVACION. La plantilla del 31112 (18-11-2026) trajo tres, sin la fecha:
`AI` CODIGO DE RESPUESTA, `AJ` VALOR ACEPTADO y `AK` OBSERVACION. Con las letras
fijas de antes, la fecha caía en la columna del código, el código en la del
valor y el valor en la de la observación, y `--revisar` lo daba por bueno porque
revisaba las mismas letras. Ahora:

- si la plantilla no trae FECHA DE CARGUE, no se escribe fecha, y la pantalla lo
  dice;
- si trae algunos encabezados y le falta el código, el valor o la observación, no
  se escribe nada: no se adivina dónde va lo que falta;
- si no trae ninguno, van las cuatro de siempre (`AI` a `AL`);
- `--revisar` lee los encabezados del export y caza lo escrito fuera de esas
  columnas.

> Es el hermano de `respuesta_tramites_dgh.py`, que hace lo mismo para COOSALUD.
> No se deben mezclar: COOSALUD responde por extemporaneidad (`RE9502`) y el
> ADRES por lo que se aceptó de cada servicio.

## Qué hay que tener a la mano

1. **El export de seguimiento de DGH** (la «recepción»): hoja
   `CRRPSEGUIMIENTORECEPCIONOBJECIO`, una fila por concepto/servicio objetado.
2. **El Excel del motor**: pantalla *Glosas ADRES → Exportar Excel* del paquete.
   Trae la respuesta renglón por renglón con su servicio, en la hoja `Hoja1`.
3. *(Opcional)* **La carpeta con los PDF radicados**
   (`RTA_ADRES_HUS405724.pdf`…). Solo se usa para **llenar los renglones que el
   motor dejó sin decidir**. El PDF se imprimió en un momento dado; si el gestor
   decidió después, el motor va más adelante, así que el PDF ya no pisa un
   renglón decidido — eso devolvía la cifra vieja.

> **Exporte el Excel del motor el mismo día que arme el trámite.** El export es
> una foto: si se toma con la mitad de las glosas sin decidir, la mitad del
> trámite sale en cero. (Pasó el 14-09: con el export del 02-09 salían
> $22.051.435 aceptados y con el del mismo día, $26.053.361.)

### Qué columna del Excel del motor se lee

El valor sale de **`VALOR ACEPTADO`** (columna W): es la que trae la plata
renglón por renglón y **la que el auditor filtra y suma en pantalla**. El export
trae también `VALOR ACEPTADO QUE SE DECLARA` (columna AI), que **suma lo mismo**
pero repartido distinto: el total del servicio en un renglón y ceros en los
demás. La AI queda de respaldo por si un export no trajera la W; en ese caso hay
que repartirla de vuelta antes de usarla, porque si no, el renglón que carga el
total solo puede descontar su propio tope y el resto se pierde.

> La única diferencia real entre las dos columnas, medida sobre el paquete
> 31078, son **$389.100 en un solo renglón**: la AI topa cada renglón en lo
> glosado y la W no. En la HUS413877 el gestor homologó una ayuda diagnóstica y
> declaró $551.400 sobre una glosa de $162.300. El bot **no topa ahí a
> propósito**: el tope que de verdad manda es lo objetado en DGH, y topar dos
> veces escondería el descuadre en vez de informarlo.

### El sobrante vuelve a su renglón

La ADRES y DGH no siempre parten el cobro igual. Caso real de la HUS405724: la
ADRES glosó el catéter **cinco veces de $5.100** —y aceptó las cinco, $25.500—
mientras DGH lo cargó en **cuatro líneas**: $5.100, $5.100, $10.200 y $5.100,
que también suman $25.500. El cruce es de a uno, así que ponía $5.100 en cada
línea y dejaba la quinta respuesta colgando, aunque la de $10.200 tenía hueco
justo para ella: el trámite declaraba $99.800 donde el motor declaraba $104.900.

Por eso hay un pase final de **derrame**: todo sobrante se vierte en los
renglones **del mismo grupo de servicio** (misma factura, mismo código, mismo
valor glosado) que todavía tengan hueco. Nunca por encima de lo objetado de cada
renglón, nunca entre servicios distintos, y nunca sobre un renglón que dice «NO
SE ACEPTA» —esos no pertenecen a ningún grupo—, para que el texto no quede
contradiciendo al valor.

### El cuadre por factura

Al final el bot imprime el control que antes se hacía a mano —filtrar la factura
en los dos Excel y comparar las dos sumas de la barra de estado—:

```
   cuadre contra el motor (lo que el hospital declara aceptado):
   · facturas que cuadran exacto . 78 de 81
   · declarado por el motor ......     $29.676.761
   · colocado en el trámite ......     $28.465.861
   · sin colocar .................      $1.210.900
```

Y lista una por una las que no cuadran. **Un descuadre no siempre es un error**,
por eso avisa en vez de hacer fallar la corrida: cuando la ADRES glosa el mismo
servicio dos veces con causales distintas, o el gestor homologa un servicio y
declara más de lo glosado, esa plata **no tiene dónde descontarse en DGH** y es
correcto que quede fuera. Lo que sí es un error —escribir MÁS de lo que el motor
declara— lo caza `--revisar` y hace fallar.

## Cómo se usa

Doble clic en **`RESPUESTA TRAMITES DGH ADRES.cmd`** y arrastrar los archivos, o
por consola:

```
py tools/respuesta_tramites_dgh_adres.py RECEPCION.xlsx RTA_GLOSA_ADRES_PAQ_31078.xlsx SALIDA.xlsx ^
   --fecha-cargue 14/09/2026 --radicado 31078 --pdfs "D:\...\EVIDENCIAS" --revisar
```

### El piloto de una factura (G-31)

Antes del cargue de todo el paquete se sube una factura. `--solo` deja en el
libro solo esa factura, y `--sin` todas las demás, para subirlas después de que
el piloto salga bien. Cada libro sale del mismo export, con las filas seguidas
desde la 2, porque una fila vacía en medio puede cortar la lectura del cargue. El
rango de la hoja y el del filtro quedan ajustados, y `--revisar` compara cada
libro con su parte del export.

```
py tools/respuesta_tramites_dgh_adres.py RECEPCION.xlsx RTA.xlsx PILOTO.xlsx --solo HUS461980 --radicado 31112 --revisar
py tools/respuesta_tramites_dgh_adres.py RECEPCION.xlsx RTA.xlsx RESTO.xlsx --sin HUS461980 --radicado 31112 --revisar
```

Un libro con celdas combinadas, formatos condicionales, listas o vínculos no se
recorta: no se adivina cómo moverlos.

## El problema que resuelve

DGH y la ADRES **no llaman igual a los servicios**. DGH usa su código interno
(`FMQ0114`) y la ADRES el del INVIMA o el CUPS (`2016DM-0000215-R2`); encima una
glosa de la ADRES puede venir partida en varios renglones de la cuenta por
cobrar. Lo único que sí viaja igual es el **texto de la glosa**: al objetar en
DGH el auditor pegó en «Observaciones» la causal y la anotación tal como las
escribió la ADRES. Ese texto es la huella que permite el amarre.

## Cómo se decide cada renglón

**La OBSERVACION es la respuesta del motor, tal cual** (columna U del Excel del
motor). Lo pidió Yesid el 18-11-2026: «el excel que me dio no tiene las mismas
respuestas que le dimos en el portal del motor». El bot escribe un texto suyo
solo donde el motor no tiene respuesta.

En este orden, parando en el primero que resuelva:

0. **Las glosas que nombra la observación de DGH.** Al objetar, el auditor pega
   una línea por glosa del ADRES, con «código$valor» al final
   (`…-Procedimientos-39005$371300`). Si esas glosas suman lo del renglón, el
   renglón ES esas glosas: lleva sus respuestas tal cual, una tras otra y
   separadas por « || ». En el 31112, la NASOSINUSCOPIA de $775.100 de la
   HUS462027 eran los honorarios ($431.100) y la sala ($344.000), y llevaba la
   respuesta de una sola. Si dos respuestas tienen el mismo código y valor (el
   mismo examen glosado por la 4010 y por la 3209), manda la causal que dice la
   línea. Si la lista no suma lo del renglón, no se usa: las terapias del 31112
   traen en cada renglón las 19 sesiones.
1. **Amarre directo.** El renglón se casa con la respuesta radicada de la misma
   factura, puntuando texto de la glosa (+100), causal (+40), valor (+30),
   servicio (+25) y código (+15). Sin una prueba fuerte —el texto, la causal o el
   servicio— no se casa: coincidir solo en plata no prueba nada, hay cientos de
   renglones de $5.100.
2. **Cirugía bajo código SOAT.** El renglón no trae causal porque la cirugía se
   objetó bajo un solo código; su propia observación dice en qué códigos de la
   ADRES venía desglosada y de ahí salen las respuestas.
3. **Reparto.** Una misma glosa de la ADRES quedó partida en varios renglones de
   DGH (la ADRES glosa $209.100 de radiografías y la cuenta los tiene en tres
   líneas de $69.700). Se le pone a cada uno la respuesta de esa glosa y se
   reparte el valor aceptado **sin repetirlo**.
4. **Sin reconocimiento.** Causales de reclamación completa (2102, 2103, 2010,
   3122): la ADRES glosó el FURIPS entero, no servicio por servicio, así que esas
   glosas no tienen respuesta de un solo renglón. Revisada la respuesta radicada
   no hay un peso reconocido sobre ellas: no se acepta nada, la objeción se
   sostiene completa y la observación lo dice con todas sus letras. Si el gestor
   ya contestó la glosa de la reclamación, cada servicio lleva esa respuesta tal
   cual («2103-SE SUBSANA-… PARA LA VALIDACION DEL FURIPS»), sin texto del bot.

   **El renglón que no trae la causal de la ADRES no se da por cirugía.** Solo se
   escribe «Cirugía objetada bajo el código SOAT» cuando la observación de DGH lo
   dice o enumera los códigos en que la ADRES la desglosó, como en el 31078. Si
   no, la observación empieza con lo que dice la de DGH. En el 31112 eran 108
   sesiones de terapia física de una glosa 2103 y una glosa ratificada, y salían
   como «cirugía» (18-11-2026).

## Las reglas de plata

`--revisar` vuelve a leer el archivo escrito y comprueba que:

- ningún renglón acepta más de lo que objetó (tope `ListadoConceptos.ValorObjecion`);
- una aceptación de la ADRES se aplica **una sola vez** aunque toque varios renglones;
- el código concuerda con el valor (0 → `RE9901`, todo → `RE9702`, parte → `RE9801`);
- las columnas `A..AH` del export quedan **intactas**;
- el libro conserva `mc:Ignorable` y todas sus partes.

## Por qué no se guarda con openpyxl

El export de DGH trae `mc:Ignorable="x14ac xr xr2 xr3"` y su tabla de textos
compartidos. Al guardarlo con openpyxl se pierden las dos cosas y **Excel lo abre
diciendo «[Reparado]»**. Por eso la hoja se reescribe como texto por dentro del
zip, dejando igual todo lo demás: es también lo que garantiza que `A..AH` no se
mueva ni un byte.

## Antes de subirlo

1. Abrir el archivo y mirar las columnas de la respuesta (las que dice la
   pantalla): ningún renglón vacío.
2. Revisar el resumen que imprime el bot: cuánto se aceptó y de dónde salió cada
   respuesta.
3. **Piloto de una factura** antes del cargue masivo (`--solo`, y después
   `--sin`).
