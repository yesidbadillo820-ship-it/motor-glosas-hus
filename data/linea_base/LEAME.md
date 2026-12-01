# La línea base de las glosas

Esta carpeta guarda la **foto del «antes»** del Motor de Glosas. Es el frente F0 del
plan único de trabajo del 01-12-2026, y cada frente del plan se mide contra ella:
- F4 suma sus filas contra el total del CSV;
- F14 pone el antes y el después de los siete indicadores.

Lo pidió Yesid: «Se congela una vez y no se vuelve a correr», y «no se vuelve a correr
hasta la fecha de comparación; si hay que medir antes, se guarda con otro nombre y se
dice que es medición intermedia».

## Qué hay (cuando se congele)

| Archivo | Qué es |
|---|---|
| `linea_base_glosas_<desde>_a_<hasta>.csv` | Las cifras: un renglón por indicador, por grupo, por cuadre y por comprobación. Va separado por «;». |
| `linea_base_glosas_<desde>_a_<hasta>.json` | Lo mismo, más la fecha de corte, el rango, el total de registros, cómo se cuenta cada cifra y la huella del CSV. |
| `linea_base_glosas_<desde>_a_<hasta>.sha256` | La huella de los dos archivos. `sha256sum -c` comprueba que nadie los tocó. |

Mientras no estén esos tres archivos, la línea base **no está congelada**. Una medición
intermedia se llama `medicion_intermedia_glosas_…`, lleva la hora del corte en el nombre,
y su JSON dice que no es la línea base.

## Las siete cifras (plan único, Parte V, sección 17)

| # | Indicador | Fórmula | Sale de |
|---|---|---|---|
| 1 | Respondidas en plazo | en_plazo / (en_plazo + tarde + vencidas_sin_dictamen) | Consulta C |
| 2 | Glosas vencidas sin dictamen | conteo | Consulta C |
| 3 | Ítems con evidencia citada | verificados / ítems del dictamen | F2: hasta entonces, 0 % |
| 4 | Tasa de ratificación | decision_eps ratificada / respondidas | Consulta B |
| 5 | Valor recuperado | recuperado / objetado | Consulta A |
| 6 | Peso de las devoluciones | devoluciones / total | Consulta D |
| 7 | Causas raíz identificadas | top 3 con área | El informe de F4. Aquí sale «sin cifra todavía», no en cero |

Cómo cuenta cada consulta lo propuso Claude con las cuentas que el motor ya tiene
(P-283). La consulta de casos es la del informe de «Gestión»: el período va por la fecha
de llegada, y no entran las copias ocultas ni las anuladas. El plazo es el de
Vencimientos: 15 días hábiles, con festivos. La devolución se reconoce por su causal.

## Los tres cuadres y las dos comprobaciones

Los cuadres son los del plan:
1. el total por pagador es igual al informe de Gestión;
2. la suma de los ítems (los conceptos) es igual al total de las glosas;
3. el estado de cada glosa cierra con su fecha.

Las comprobaciones son las de F0: contra `SELECT COUNT(*)` de toda la tabla y contra
`CONTAR_GLOSAS_POR_FAMILIA.cmd --dias 365`. Si uno solo no da, no se guarda nada.

Las reglas del programa:
- solo agregados, sin nombres, cédulas, facturas ni correos;
- la base se abre en solo lectura.

## Cómo se congela (una sola vez)

1. Fusionar el PR y correr el autodespliegue (lo hace Yesid).
2. En el PC del motor, PowerShell normal, sin administrador:

   ```
   cd C:\motor-glosas\repo
   .\tools\LINEA_BASE_GLOSAS.cmd
   .\tools\CONTAR_GLOSAS_POR_FAMILIA.cmd --dias 365
   ```

   El primero es el **ensayo**: muestra las siete cifras, los tres cuadres y las dos
   comprobaciones, y no guarda nada. El segundo es la otra cuenta. Su total de conceptos
   y de pesos tiene que ser igual al de la comprobación 2.
3. Con P-283 resuelta y todo cuadrando, se congela fuera del repositorio, porque el
   autodespliegue deja la copia del PC igual a GitHub:

   ```
   .\tools\LINEA_BASE_GLOSAS.cmd --congelar --salida "D:\USUARIO CARTERA\Documents\LINEA BASE GLOSAS"
   ```

   Al final la pantalla comprueba la huella de los dos archivos, como `sha256sum -c`.
4. Los tres archivos se suben al chat. Claude los revisa (que no traigan ningún dato
   personal y que la huella coincida) y los deja en esta carpeta.
