### NUEVA EPS: el resumen de cinco hojas con tabla dinámica (03-12)

**Qué pidió Yesid.** Ya con el consolidado final en la mano (versión I, hecho en el PC a
las 4:09 p. m.): «ayudame a consolidar la informacion de ese excel que sea mas entendible
y sin tantas hojas ojala con una buena tabla dinamica echa por power bi usa algun plugin
o algo que tengas de excel para hacerlo mucho mejor y a tus preguntas toma la mejor
decision».

**Qué se le entregó.** `RESUMEN_CERTIFICADOS_NUEVA_EPS_03122026.xlsx`, armado aquí con su
consolidado de las 4:09 p. m. Son cinco hojas en vez de once:

- **RESUMEN:** las cifras principales, qué pasó con cada lote, el valor radicado por mes
  con su gráfica, lo que hay que tener en cuenta y cómo leer el archivo. Cada cifra es
  una fórmula sobre las otras hojas: al hacer clic se ve de dónde sale.
- **TABLA DINÁMICA:** los lotes, las facturas y el valor por mes. Es una tabla dinámica
  de Excel: se le mueven los campos y se filtra por el estado del lote o por quien radicó.
- **LOTES:** un renglón por lote, con el estado en que quedó, sus cifras, cómo se sabe y
  el enlace al PDF del certificado.
- **FACTURAS:** lo que se pidió desde el comienzo: lote, número de radicado, número de
  factura y valor radicado.
- **PENDIENTES:** las facturas que ningún certificado trae como radicadas.

**En qué quedó cada lote** (los 7.671 del consolidado de las 4:09 p. m.):

| Estado | Lotes |
|---|---|
| Radicado | 7.373 |
| Radicado en parte | 66 |
| Notas de ajuste | 3 |
| Vacío: repetido de otro lote | 193 |
| Vacío: coincide con varios lotes | 11 |
| No radicado: quedó en otro lote | 23 |
| Sin radicar | 2 |

Las cifras son las mismas del consolidado: 77.785 facturas radicadas, $ 339.421.754.551,25
y 43 facturas sin radicar en ningún lote ($ 24.123.605,00). Y los dos totales: en 172
lotes el certificado suma más que el «Total Facturado» de Mis Radicaciones
($ 896.985.671,25) y en 66 suma menos ($ 17.213.575,00).

**Cómo se comprobó.**
- Las 103 fórmulas del RESUMEN se recalcularon con LibreOffice: ninguna da error, y dan
  lo mismo que la cuenta que queda guardada en el archivo.
- El archivo se validó contra el formato oficial de Excel. Ahí salió un defecto: la
  librería le escribía a la tabla dinámica un dato que el formato no admite. Se quitó, y
  hay una prueba para que no vuelva.
- LibreOffice abrió la tabla dinámica y la calculó por su cuenta, con los mismos números.
- El resumen que arma el bot se comparó hoja por hoja con el que se le envió: es igual.
  Solo cambia la redacción de «cómo se sabe» en 59 lotes que dejaron una sola factura
  sin radicar («1 como NO RADICADA. Esa quedó radicada en el lote…»).
- Las 280 pruebas del robot, el consolidado y el resumen pasan, 26 de ellas con un
  navegador de verdad contra el portal de pruebas. La batería completa del repositorio
  dio VERDE sobre el commit 37491106: 37.101 pruebas pasaron, 218 se saltaron y ninguna
  falló, en 13 min 27 s.
- **Sin comprobar:** aquí no hay Excel. Que Excel la abra sin ningún aviso lo dirá Yesid
  al abrirla.

**Lo que decidió Claude, porque Yesid dijo «a tus preguntas toma la mejor decision».**
Eran las cuatro preguntas que estaban abiertas (P-304):
- *Las 43 facturas sin radicar:* van una por una en la hoja PENDIENTES, y el RESUMEN las
  resalta. Volver a radicarlas le toca al hospital.
- *Los 238 lotes con dos totales:* el valor radicado es el que suma el certificado, y la
  diferencia queda por lote en la hoja LOTES. A NUEVA EPS no se le escribe nada mientras
  Yesid no lo pida.
- *Las notas de ajuste:* siguen aparte, sin sumar en el valor radicado. Van al final del
  RESUMEN.
- *La «liquidación» de todos los lotes:* no se baja. Son 7.671 descargas más, horas de
  robot por cuenta, y el certificado ya se comprobó contra el registro del portal.

**Power BI.** Desde aquí no se puede armar un archivo de Power BI. Lo que se hizo: la
tabla dinámica es de Excel, y las hojas LOTES, FACTURAS y PENDIENTES van como tablas con
nombre (Lotes, Facturas y Pendientes), que es lo que Power BI busca al cargar un Excel.

**Quedó fijo en el bot.** Cada vez que se arme el consolidado sale también el resumen,
en la misma carpeta y sin correr nada aparte: al final de cada corrida del robot y con
la opción 4 del lanzador. Si el resumen falla, el consolidado queda como estaba y la
pantalla lo avisa.

**Un descuido que se alcanzó a corregir antes del PR.** Primero se conectó el resumen
solo al programa del consolidado. El robot arma el consolidado por su lado, y por ahí
(que es por donde lo usa Yesid) el resumen no salía. Se vio al revisar quién más llama
al consolidado; ahora lo arman los dos, y hay una prueba de cada camino.

#### PENDIENTE

- Que Yesid abra el resumen en Excel y diga si la tabla dinámica abre sin avisos.
- Las 43 facturas sin radicar en ningún lote ($ 24.123.605,00): radicarlas otra vez. Son
  39 de los lotes 718245 y 718393, del 2 de diciembre de 2026, y 4 de los lotes 250151,
  256458, 668465 y 718562.
- Sigue de antes: el archivo `MAPA_RESUMEN_NUEVA_EPS.zip` que quedó en Descargas, y ver
  qué baja el «registro de información transaccional» en un lote vacío.

#### LO QUE SIGUE

- Si Yesid quiere otra vista en la tabla dinámica, o más columnas en LOTES, se cambia en
  el bot y sale igual en todos los resúmenes.

#### CHANGELOG

- `tools/resumen_certificados_nueva_eps.py` (nuevo, versión 03-12-2026-A):
  - `leer_consolidado` busca las columnas por su título, no por la posición;
  - `escribir_resumen` arma las cinco hojas, la tabla dinámica y la gráfica;
  - `poner_valores` deja guardado junto a cada fórmula cuánto da, para que el archivo
    se vea bien en la «Vista protegida» de Excel;
  - `ConsolidadoIlegible` cuando el Excel no es el consolidado o es de una versión
    anterior.
- `tools/consolidar_certificados_nueva_eps.py` (versión 03-12-2026-J): `armar_el_resumen`
  al terminar, y `_guardar_libro` acepta un retoque del archivo antes de dejarlo con su
  nombre.
- `tools/descargar_certificados_nueva_eps.py` (versión 03-12-2026-G): `consolidar_al_final`
  también arma el resumen, y la guía que deja en la carpeta lo nombra.
- `tools/LEEME_certificados_nueva_eps.txt`: la sección «EL RESUMEN».
- `tests/test_tools/test_resumen_certificados_nueva_eps.py`: 51 pruebas. El consolidado
  de prueba lo escribe el consolidado de verdad, con los lotes reales 23852, 23866,
  23897 y 24293. Una de ellas le pide a LibreOffice las cuentas de las fórmulas.
