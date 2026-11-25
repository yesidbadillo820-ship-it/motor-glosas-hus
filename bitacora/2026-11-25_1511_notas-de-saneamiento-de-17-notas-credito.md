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

**Resultado (25-11, 15:32, corrida de Yesid en el PC).** Tardó unos 17
minutos. Revisó 10 meses, de 202602 a 202611; el 202602 tiene 24.141 carpetas y
el 202607, 16.407. Las 17 notas estaban en el servidor, entre 202602 y 202607.
En esas 17 facturas hay 27 notas. Mandó el `cache.zip` y el Excel.

- **2 tienen su nota de saneamiento del Acuerdo 020**, las dos del 29-07-2026:
  - 308845 (DGH 250751, HUS309211): la 330490, por $643.800;
  - 309183 (DGH 251064, HUS263047): la 330088, por $688.500.
- **La 313040 (DGH 36262) es una nota débito**: reversa un pago aplicado con
  la TR 27027. Su factura, la HUS389134, tiene una nota que dice «saneamiento»:
  la 295007 del 12-02-2026, por $50.319. Pero es de la depuración de cartera con
  COOSALUD (reunión del 20-10-2025) y es anterior a la nota débito; no es del
  Acuerdo 020.
- **Las otras 14 no tienen nota de saneamiento en el servidor:**
  - 5 anulan la factura: 302065 (para refacturar a NUEVA EPS), 312560, 312454,
    309677 y 310827. Si hubo saneamiento, sería en la factura que reemplazó a
    cada una, y la nota no dice cuál es;
  - la 310493 (DGH 35824) también es nota débito: reversa la NC 248571 del
    DGH. Las dos de número DGH corto son las notas débito;
  - 8 son glosas aceptadas en actas o trámites de objeción: 308171 y 307943
    (acta 453, ASMET SALUD), 309429 y 309527 (acta 786), 310708, 310995 y
    310846 (trámites 178501, 178773 y 178682) y 311203 (acta 709). La 311203
    reemplaza a las NC 302004 y 302005, que se reversaron el 22-06-2026 con las
    notas débito 311200 y 311201 por falta de CUV.

Se le devolvió su Excel con una hoja nueva, «RESUMEN», al principio: una fila
por nota, con si tiene nota de saneamiento y lo que dice la nota. Verde, las 2
del Acuerdo 020; ámbar, la 313040. Sus hojas no se tocaron.

**El PDF de las 17.** Yesid, al ver el resultado: «pero no importa dame los pdf
de las otras asi no tengan». Se le dio un bloque de PowerShell que copia el PDF
de las 17 notas a `…\NOTAS SANEAMIENTO 25-11-2026\PDF DE LAS 17 NOTAS\`, con el
nombre `NC_<nota>_HUS<factura>.pdf` (DS-23), o `ND_…` para las dos notas débito.

Corrió el bloque: quedaron los 17 PDF. En la carpeta apareció además un
`NC_312454_HUS357338.zip`, que el bloque no hace (solo copia PDF); se le
preguntó si lo puso él.

Después escribió: «aca no estan las de saneamiento». Estaban en la otra carpeta,
`NOTAS DE SANEAMIENTO`. Se le dio otro bloque que copia las 3 a
`PDF DE LAS 17 NOTAS`, cada una al lado de su nota:
`NC_308845_HUS309211_SANEAMIENTO_330490.pdf`,
`NC_309183_HUS263047_SANEAMIENTO_330088.pdf` y
`ND_313040_HUS389134_SANEAMIENTO_COOSALUD_295007.pdf`.

**La búsqueda estaba mal planteada (25-11, tarde).** Yesid mandó la foto del
cuadro de donde salió la lista («esas mismas son estas mismas facturas»), con
las columnas FACTURA ANULADA, VALOR RECLAMADO, NO. NOTA CREDITO DIAN y NO. NOTA
CREDITO DGH:

- **en la columna de la nota DIAN está el número de la misma factura** en 16 de
  las 17 filas (HUS312560 dice «312560»). En la de la HUS307998 dice 302065;
- es el cuadro del anexo 31124, y son las mismas 17 filas que la nota del 24-11
  ya había encontrado así: 16 con el número de la factura, y la fila 9 con la
  302065, que es la 322065. Las celdas tienen el triángulo rojo del comentario
  que les puso ese chat, con la nota correcta;
- por eso la primera búsqueda encontró notas de **otras** facturas que por
  casualidad tienen ese número. Las 2 «de saneamiento» de la primera vuelta
  (330490 y 330088) son de la HUS309211 y la HUS263047, no de estas facturas;
- la columna DGH parece sacada de esas mismas notas equivocadas: sus números
  van con ellas, y las dos cortas son las dos notas débito.

Se le dio un segundo bloque que busca por la FACTURA ANULADA en 202607, y si
falta en 202608 y 202606. Compara el valor de cada nota con el VALOR RECLAMADO
del cuadro y copia los PDF a `PDF SANEAMIENTO DE LAS 17 FACTURAS\` como
`NC_<nota>_HUS<factura>.pdf`. Se probó contra un servidor armado con la nota
equivocada 312560 al lado, y no la tomó. La carpeta `PDF DE LAS 17 NOTAS` tiene
notas de otras facturas: se le dijo que no las use.

#### PENDIENTE

- Que Yesid corra el segundo bloque, unos 3 minutos, y mande el resultado.
- Si necesita el saneamiento de las 5 facturas anuladas, hace falta saber qué
  factura reemplazó a cada una; la nota no lo dice.

#### LO QUE SIGUE

- Nada más de este pedido, salvo lo que diga Yesid de lo de arriba.
- *Lo propuso Claude:* es la segunda vez que se pide leer notas del servidor
  (la primera fue el 31124). Ya vale la pena pasar el script a `tools/`, como un
  modo de `tools/extraer_notas_credito.py`, con sus pruebas. Falta que Yesid
  diga si lo quiere.

#### CHANGELOG

Sin cambios de código en el repositorio. El script se entregó en el chat.
