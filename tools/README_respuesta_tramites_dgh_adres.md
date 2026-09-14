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

El valor sale de **`VALOR ACEPTADO QUE SE DECLARA`** (columna AI), no de
`VALOR ACEPTADO` (columna W). La W tiene dos problemas: repite la cifra en
**cada** renglón de un servicio cobrado varias veces —cuatro catéteres de
$5.100 salen con $5.100 cada uno— y **no está topada**: en la HUS413877
declaraba $551.400 aceptados sobre una glosa de $162.300. La AI viene
consolidada en un solo renglón del grupo y topada en lo glosado.

Como la AI deja el total en un renglón y ceros en los demás, el bot **la
reparte de vuelta** entre los renglones del grupo (misma factura, mismo código,
mismo valor glosado), topando cada uno en lo suyo. Sin ese reparto el primer
renglón solo podría descontar su propio tope y el resto de la plata se perdería.
Si el Excel es viejo y no trae la columna AI, se cae a la W.

## Cómo se usa

Doble clic en **`RESPUESTA TRAMITES DGH ADRES.cmd`** y arrastrar los archivos, o
por consola:

```
py tools/respuesta_tramites_dgh_adres.py RECEPCION.xlsx RTA_GLOSA_ADRES_PAQ_31078.xlsx SALIDA.xlsx ^
   --fecha-cargue 14/09/2026 --radicado 31078 --pdfs "D:\...\EVIDENCIAS" --revisar
```

## El problema que resuelve

DGH y la ADRES **no llaman igual a los servicios**. DGH usa su código interno
(`FMQ0114`) y la ADRES el del INVIMA o el CUPS (`2016DM-0000215-R2`); encima una
glosa de la ADRES puede venir partida en varios renglones de la cuenta por
cobrar. Lo único que sí viaja igual es el **texto de la glosa**: al objetar en
DGH el auditor pegó en «Observaciones» la causal y la anotación tal como las
escribió la ADRES. Ese texto es la huella que permite el amarre.

## Cómo se decide cada renglón

En este orden, parando en el primero que resuelva:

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
   sostiene completa y la observación lo dice con todas sus letras.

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

1. Abrir el archivo y mirar `AI` a `AL`: ningún renglón vacío.
2. Revisar el resumen que imprime el bot: cuánto se aceptó y de dónde salió cada
   respuesta.
3. **Piloto de una factura** antes del cargue masivo.
