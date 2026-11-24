### La bandeja medida con la base real (23-11) (Claude Code)

**Qué se hizo.** Yesid corrió en el PC la herramienta del cierre (#1252, P-246), sobre
una COPIA de la base, el 23-11-2026 a las 15:05:
- `tools/medir_bandeja.py --copiar-de "C:\motor-glosas\repo\data\motorglosas.db"`;
- la herramienta abrió la base viva solo para leer, midió la copia y la borró al final
  («La copia se borró»);
- no salió ningún dato de paciente.

**De dónde salen los números:** del archivo
`D:\USUARIO CARTERA\Documents\medicion_bandeja\medicion_bandeja_20261123_150436.json`,
en el PC, y de la salida que Yesid pegó en el chat. Son 9.532 glosas, medidas en
PCSINAC07 (AMD64, 8 núcleos).

**La consulta de la lista, sola** (la mediana de 50, sobre la misma copia):

| Consulta | Sin índice | Con índice |
|---|---|---|
| Abiertas, página 1 | 67,08 ms | 0,36 ms |
| Abiertas, página 20 | 103,79 ms | 6,04 ms |
| Todas, página 1 | 78,61 ms | 0,92 ms |
| Todas, página 100 | 66,94 ms | 22,28 ms |

Sin el índice, el plan decía `SCAN historial | USE TEMP B-TREE FOR ORDER BY`. Con él dice
`SCAN historial USING INDEX ix_glosa_orden_bandeja`. Con la base real el índice pesa
mucho más que con los datos inventados de la nube: la página 1 pasa de 67 ms a 0,36 ms,
186 veces más rápida.

**Las consultas completas al motor**, como las pide la pantalla (la mediana de 5, con el
código de hoy: índice y caché):

| Consulta | Mediana | La primera vez (en frío) |
|---|---|---|
| Resumen | 8,2 ms | 721,6 ms |
| Lista, página 1 | 108,5 ms | 119,0 ms |
| Lista con «HUS» | 119,1 ms | 120,7 ms |
| Lista, página 20 | 112,6 ms | 123,0 ms |

**Lo que dicen los números:**
- **El resumen:** solo la primera vez cuenta todo, unos 0,7 s en frío. Después sale de la
  caché, en 8 ms, cada vez que se cambia un filtro o se vuelve a la pantalla. Lo que no se
  midió es el resumen sin caché en caliente. La herramienta mide el código de hoy, que ya
  tiene la caché.
- **La lista completa tarda unos 110 ms por página.** Con el índice, la consulta que
  ordena ya cuesta menos de 1 ms. Los otros ~105 ms están en otra parte de la petición.
  Lo más probable es el conteo del total y lo que se arma de cada fila, pero eso **no se
  ha medido**. Hoy no es un problema (es una décima de segundo), y es por donde se sigue
  si la bandeja tiene que ir más rápido.
- **Paginación por llave (T4.4): no se justifica.** La página 100 de «Todas» tarda 22 ms
  con el índice.
- **Lo más probable** es que la copia ya trajera el índice, porque el motor lo crea al
  arrancar después del #1249. La pista: las dos páginas de la lista tardan lo mismo
  (108 y 113 ms) aunque sin índice su consulta sola es muy distinta. El campo
  `la_base_ya_tenia_el_indice` del archivo JSON lo confirma.

#### PENDIENTE
- Nada de lo que se pidió. Si se quiere bajar la lista completa de 110 ms, primero hay que
  medir en qué se van esos ~105 ms.

#### LO QUE SIGUE
- La primera factura en vivo: HUS0000574652, SURA ARL, $263.500. Su hoja dice que vence
  el 27-11; el motor, con PN-24, da el 1-12.
- Los pasos 2 y 3 del agente (PN-80).
