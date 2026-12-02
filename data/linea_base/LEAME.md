# La línea base de las glosas

Esta carpeta guarda la **foto del «antes»** del Motor de Glosas. Es el frente F0 del
plan único de trabajo del 01-12-2026, y cada frente del plan se mide contra ella:
- F4 suma sus filas contra el total del CSV;
- F14 pone el antes y el después de los siete indicadores.

Lo pidió Yesid: «Se congela una vez y no se vuelve a correr hasta la fecha de
comparación; si hay que medir antes, se guarda con otro nombre y se dice que es medición
intermedia».

## Qué hay

La línea base **está congelada**. Yesid la congeló en el PC del motor el 02-12-2026, con
corte a las 8:21 a. m. (hora de Bogotá). La sacó el programa del commit 1dc9fefe, que trae
el mismo `tools/linea_base_glosas.py` del #1368. Son estos tres archivos:

| Archivo | Qué es |
|---|---|
| `linea_base_glosas_2026-01-01_a_2026-12-02.csv` | Las cifras. Lleva un renglón por indicador, por renglón de las consultas, por cuadre, por glosa de las listas y por comprobación. Va separado por «;». |
| `linea_base_glosas_2026-01-01_a_2026-12-02.json` | Lo mismo. Además trae la fecha de corte, el rango, el total de registros, las consultas tal como se corrieron, las diferencias con el plan y la huella del CSV. |
| `linea_base_glosas_2026-01-01_a_2026-12-02.sha256` | La huella de los dos archivos. `sha256sum -c` comprueba que nadie los tocó. |

Se guardan byte a byte: `.gitattributes` les quita el cambio de finales de línea, para que
la huella siga dando OK al bajarlos en Windows. Una medición intermedia se llama
`medicion_intermedia_glosas_…` y lleva la hora del corte en el nombre. Su JSON dice
«intermedia».

## De dónde salen las cifras

Salen de las cinco consultas del plan (Parte V), con lo que Yesid decidió el 01-12-2026
(registro, PU-17 a PU-29):
- **El día de llegada** es el del informe de Gestión: la fecha de recepción tal cual y,
  sin ella, la carga en hora de Bogotá. «Hoy» también es el de Bogotá.
- **Las anuladas y las copias ocultas quedan fuera de todo**, con la condición del motor:
  `informe_gestion.cuentan()`.
- **La C** reparte el plazo en cinco montones, y el dictamen se mira en hora de Bogotá.
- **La B** cuenta como «respondida» lo que el motor ya cuenta así: estado o flujo
  contestado, o `radicado_en` con valor.
- **La D** separa la hoja DEVOLUCIONES (`es_devolucion = '1'`), las marcadas S o Y (son
  glosas, P-227) y, de control, la causal DE.
- **La E** cuenta los estados del motor de hoy, y aparta las corridas sobre copias
  ocultas o anuladas.

| # | Indicador | Sale de |
|---|---|---|
| 1 | Respondidas en plazo: en_plazo / (en_plazo + tarde + vencidas_sin_dictamen) | Consulta C |
| 2 | Glosas vencidas sin dictamen | Consulta C |
| 3 | Ítems con evidencia citada: verificados / ítems | Consulta E y `conceptos_glosa`. 0 % hasta F2, y ese cero es la línea base |
| 4 | Tasa de ratificación: decision_eps ratificada / respondidas | Consulta B |
| 5 | Valor recuperado: recuperado / objetado | Consulta A |
| 6 | Peso de las devoluciones: devoluciones / total | Consulta D, solo la marca '1' |
| 7 | Causas raíz identificadas | El informe de F4. Aquí sale «pendiente del informe de causa raíz (F4)», no en cero |

## Los tres cuadres y las dos comprobaciones

1. **Contra el informe de Gestión**, con el mismo rango y el mismo corte. Dice aparte
   cuántas copias ocultas y anuladas quedaron por fuera. Si no coincide, no se guarda
   nada.
2. **Dentro de la base, por glosa:** los ítems de cada glosa contra su valor. Da dos
   listas, las que no cuadran (con las dos cifras y la diferencia) y las que no tienen
   ítems. Se informa, no se corrige: es la primera tarea de F2.
3. **Los plazos cierran:** los cinco montones suman el total. Las glosas sin fecha de
   vencimiento van con su número, porque el reloj de F1 no las puede vigilar.

Las comprobaciones son las de F0: contra `SELECT COUNT(*)` de toda la tabla y contra
`CONTAR_GLOSAS_POR_FAMILIA.cmd --dias 365`.

## La hora en la fecha de recepción (PU-24)

«De 7.600 glosas de la línea base (01-01-2026 a 02-12-2026), 41 traen hora en
fecha_recepcion (0,54 %): 32 a la 01:00:00, 7 a las 12:00:00, 1 a las 14:00:00 y 1 a las
05:00:00. Son horas de relleno, no momentos de recepción; se leen por el día del
calendario, como el informe de Gestión, y a ninguna se le restan 5 horas.»

La comprobación se hizo el 02-12-2026 sobre la base del PC (`data\motorglosas.db`), abierta
en modo lectura.

## Cómo se congela (una sola vez)

*Ya se hizo, el 02-12-2026. Esto queda para saber cómo se hizo. A las 8:49 a. m. Yesid
volvió a correr `--congelar`, y la herramienta no lo dejó: «Ya hay una línea base
congelada».*

1. Fusionar el PR y correr el autodespliegue (lo hace Yesid). **No se congela con la
   versión del #1364**, que es la vieja.
2. En el PC del motor, PowerShell normal, sin administrador:

   ```
   cd C:\motor-glosas\repo
   .\tools\LINEA_BASE_GLOSAS.cmd
   .\tools\CONTAR_GLOSAS_POR_FAMILIA.cmd --dias 365
   ```

   El primero es el **ensayo**: muestra las siete cifras, los tres cuadres y las dos
   comprobaciones, y no guarda nada. El segundo es la otra cuenta: su total de conceptos
   y de pesos tiene que ser igual al de la comprobación 2.
3. Si todo cuadra, se congela fuera del repositorio, porque el autodespliegue deja la
   copia del PC igual a GitHub:

   ```
   .\tools\LINEA_BASE_GLOSAS.cmd --congelar --salida "D:\USUARIO CARTERA\Documents\LINEA BASE GLOSAS"
   ```

   Al final, la pantalla comprueba la huella de los dos archivos, como `sha256sum -c`.
4. Los tres archivos se suben al chat. Claude los revisa (que no traigan ningún dato
   personal y que la huella coincida) y los deja en esta carpeta.
