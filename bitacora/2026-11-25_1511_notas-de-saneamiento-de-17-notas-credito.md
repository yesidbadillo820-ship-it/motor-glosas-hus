### Notas de saneamiento de 17 notas crédito (25-11)

**El pedido.** Yesid, 25-11-2026: «necesito buscar la nota de saneamiento de
estas notas», con 17 parejas de NO. NOTA CREDITO DIAN y NO. NOTA CREDITO DGH:

| DIAN | DGH | DIAN | DGH | DIAN | DGH |
|---|---|---|---|---|---|
| 302065 | 245164 | 308845 | 250751 | 310846 | 252651 |
| 312560 | 254233 | 309183 | 251064 | 310995 | 252793 |
| 312454 | 254134 | 309429 | 251310 | 311203 | 252955 |
| 309677 | 251551 | 309527 | 251408 | 313040 | 36262 |
| 310708 | 252518 | 310493 | 35824 | | |
| 310827 | 252632 | 308171 | 250085 | | |
| 307943 | 249857 | | | | |

**Qué es «nota de saneamiento».** No está en el registro de decisiones. Se tomó
de la nota del anexo 31124 (24-11): son las notas crédito del 29-07-2026 cuya
observación dice «…AJUSTADO AL SANEAMIENTO DE CARTERA, SEGÚN PLAN DE
MEJORAMIENTO… PROYECTO DE ACUERDO 020 DE JULIO 2026». La 302065 de esta lista
ya salió allá: es de la HUS462231, de una devolución de NUEVA EPS, y el cuadro
del 31124 la tenía por error en lugar de la 322065.

**Cómo se hace.** Claude no ve el servidor de factura electrónica desde la
nube. Se le dio a Yesid un bloque de PowerShell para la sesión normal. El bloque
guarda y corre un script de Python que solo lee
`\\172.16.32.83\factura_electronica_net22\<AAAAMM>\FACTURAS_NOTA\`:

1. ubica cada nota por su número DIAN, del mes más nuevo al más viejo. La
   carpeta puede llamarse `309306` o `NCDGH337521`;
2. lee su XML: la factura, la fecha, el valor, el concepto DIAN y la
   observación;
3. busca las demás notas de esas facturas, desde el mes de la nota más vieja y
   empezando por 202607. Usa el `Rips_<nota>.json` de cada carpeta, que dice la
   factura y pesa poco, y marca «de saneamiento» las que dicen SANEAMIENTO;
4. deja en `D:\USUARIO CARTERA\Documents\NOTAS SANEAMIENTO 25-11-2026\` el
   Excel `NOTAS_SANEAMIENTO_25-11-2026.xlsx`, con las hojas CÓMO LEER, RESULTADO
   y TODAS LAS NOTAS, y la copia de la carpeta de cada nota de saneamiento.
   Guarda lo revisado por mes en `cache\`: si se corta, sigue donde iba.

El número DGH no viene en el XML: se copia de la lista, sin comprobarlo.

**Cómo se probó.** Contra un servidor armado a propósito, con estos casos:

- nota con el XML escapado y nota con el XML en CDATA;
- carpeta `NCDGH…` y carpeta con solo el número;
- la factura escrita «HUS0000462231» en una nota y «HUS462231» en otra;
- una nota débito con el mismo número que la de saneamiento, de otra factura;
- una nota de saneamiento sin RIPS y guardada en latin-1;
- una nota de la lista que ella misma es de saneamiento;
- una nota que no está en el servidor;
- una carpeta sin XML.

Todos salieron bien, y la segunda corrida usó lo guardado. De paso salió un
defecto del propio script, que se corrigió antes de entregarlo: el texto de
ayuda tenía `\<` y con Python 3.12 habría mostrado un aviso de sintaxis.

El script vive solo en este chat y no se subió al repositorio, como el del
31124.

#### PENDIENTE

- **Que Yesid corra el bloque** en el PC y mande el resultado de la pantalla o
  el Excel. Puede tardar entre 5 y 15 minutos: lee el RIPS de unas 30.000
  carpetas de notas en la red.
- Si «nota de saneamiento» quería decir otra cosa (por ejemplo, la nota débito
  que reversa una nota crédito), la hoja TODAS LAS NOTAS trae todas las notas
  de esas facturas, de saneamiento o no.

#### LO QUE SIGUE

- Con el resultado, decir para cada una de las 17 cuál es su nota de saneamiento
  y cuáles no tienen.
- *Lo propuso Claude:* es la segunda vez que se pide leer notas del servidor
  (la primera fue el 31124). Ya vale la pena pasar el script a `tools/`, como un
  modo de `tools/extraer_notas_credito.py`, con sus pruebas. Falta que Yesid
  diga si lo quiere.

#### CHANGELOG

Sin cambios de código en el repositorio. El script se entregó en el chat.
