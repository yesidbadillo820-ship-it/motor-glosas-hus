# La línea base de las glosas

Esta carpeta guarda la **foto del «antes»** del Motor de Glosas. Es el frente F0 del
plan único de trabajo del 01-12-2026, y cada frente del plan se mide contra ella:
- F4 suma sus filas contra el total del CSV;
- F14 pone el antes y el después de los siete indicadores.

Lo pidió Yesid: «Se congela una vez y no se vuelve a correr hasta la fecha de
comparación; si hay que medir antes, se guarda con otro nombre y se dice que es medición
intermedia».

## Qué hay (cuando se congele)

| Archivo | Qué es |
|---|---|
| `linea_base_glosas_<desde>_a_<hasta>.csv` | Las cifras. Lleva un renglón por indicador, por renglón de las cinco consultas, por cuadre y por comprobación. Va separado por «;». |
| `linea_base_glosas_<desde>_a_<hasta>.json` | Lo mismo. Además trae la fecha de corte, el rango, el total de registros, las consultas tal como se corrieron, las diferencias con el plan y la huella del CSV. |
| `linea_base_glosas_<desde>_a_<hasta>.sha256` | La huella de los dos archivos. `sha256sum -c` comprueba que nadie los tocó. |

Mientras no estén esos tres archivos, la línea base **no está congelada**. Una medición
intermedia se llama `medicion_intermedia_glosas_…` y lleva la hora del corte en el
nombre. Su JSON dice «intermedia».

## De dónde salen las cifras

- **Las cinco consultas del plan (Parte V), literales:**
  - A, causal × pagador;
  - B, estado y decisión del pagador;
  - C, cumplimiento del plazo;
  - D, devoluciones;
  - E, el gate.
- **Solo cambian tres cosas:**
  - el rango, que va con `--desde` y `--hasta`;
  - la D cuenta la devolución con '1', 'S' o 'Y' (`app/api/routers/glosas_stats.py:2249`);
  - la E cuenta los rechazos con los estados del motor de hoy, «RECHAZADO_PRE» y «RECHAZADO_POST» (`app/services/quality_gate/orchestrator.py:64`).
- **Las anuladas quedan fuera de todo.** Cada consulta se corre otra vez solo con ellas y se resta, así la consulta no se toca.

| # | Indicador | Sale de |
|---|---|---|
| 1 | Respondidas en plazo: en_plazo / (en_plazo + tarde + vencidas_sin_dictamen) | Consulta C |
| 2 | Glosas vencidas sin dictamen | Consulta C |
| 3 | Ítems con evidencia citada: verificados / ítems | Consulta E y `conceptos_glosa`. Hoy da cero, y ese cero es la línea base de F2 y F6 |
| 4 | Tasa de ratificación: decision_eps ratificada / respondidas | Consulta B |
| 5 | Valor recuperado: recuperado / objetado | Consulta A |
| 6 | Peso de las devoluciones: devoluciones / total | Consulta D |
| 7 | Causas raíz identificadas | El informe de F4. Aquí sale «pendiente del informe de causa raíz (F4)», no en cero |

## Los tres cuadres y las dos comprobaciones

1. **Contra el informe de Gestión**, con el mismo rango y el mismo corte. Si no coincide,
   se muestran las dos cifras y la diferencia, y no se guarda nada.
2. **Dentro de la base, por glosa:** los ítems de cada glosa contra su valor. Da cuántas
   cuadran, cuántas no (con su número y la diferencia) y cuántas no tienen ítems. Se
   informa, no se corrige: es la primera tarea de F2.
3. **Los plazos cierran:** en plazo, tarde, vencidas y las sin `fecha_vencimiento` suman
   el total. Las sin fecha van con su número: el reloj de F1 no las puede vigilar.

Las comprobaciones son las de F0: contra `SELECT COUNT(*)` de toda la tabla y contra
`CONTAR_GLOSAS_POR_FAMILIA.cmd --dias 365`.

## Cómo se congela (una sola vez)

1. Fusionar el PR y correr el autodespliegue (lo hace Yesid).
2. En el PC del motor, PowerShell normal, sin administrador:

   ```
   cd C:\motor-glosas\repo
   .\tools\LINEA_BASE_GLOSAS.cmd
   .\tools\CONTAR_GLOSAS_POR_FAMILIA.cmd --dias 365
   ```

   El primero es el **ensayo**. Muestra las siete cifras, los tres cuadres y las dos
   comprobaciones, y no guarda nada. El segundo es la otra cuenta: su total de conceptos
   y de pesos tiene que ser igual al de la comprobación 2.
3. Antes de congelar, Yesid contesta P-284 a P-287 del registro: las copias ocultas, la
   hora de la carga, el montón que le falta al cuadre 3 y qué es «respondidas». Con eso
   resuelto y todo cuadrando, se congela fuera del repositorio, porque el autodespliegue
   deja la copia del PC igual a GitHub:

   ```
   .\tools\LINEA_BASE_GLOSAS.cmd --congelar --salida "D:\USUARIO CARTERA\Documents\LINEA BASE GLOSAS"
   ```

   Al final, la pantalla comprueba la huella de los dos archivos, como `sha256sum -c`.
4. Los tres archivos se suben al chat. Claude los revisa (que no traigan ningún dato
   personal y que la huella coincida) y los deja en esta carpeta.
