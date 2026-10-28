### SIIFA HUS — el pendiente del 23-10 cruzado con lo que el hospital respondió en Dinámica (28-10)

**Lo que pidió el auditor:** «ya llego para cargar el del hus». Mandó
`PENDIENTES_23OCT.xlsx`. Trae la hoja SEGUIMIENTOS, con lo que SIIFA tenía
sin responder del HUS el 23-10: 214 renglones, 78 facturas, $52.666.629.
Trae también cuatro hojas de Dinámica con los trámites de objeción de esas
facturas: glosa inicial, glosa total, devoluciones y ratificada. Son 1.268
renglones, todos «Confirmado».

**El cruce** sigue la misma regla del HUS del 28-09:
- por factura y causal, primero el servicio de Dinámica con el mismo valor,
  uno a uno;
- si no, la suma de la causal, dentro de un mismo trámite;
- si ni así cuadra, no se sube.

Se usa la respuesta a la glosa inicial o total, no la de la ratificada. El
código, el texto y la fecha son los de Dinámica; la fecha es el día en que el
hospital respondió.

Lo propuso Claude, y queda dicho en la columna MOTIVO de cada renglón donde
aplica:
- **$1 de diferencia por redondeo se acepta.** Solo pasa en la factura
  HUS524626 de SANITAS.
- **Un texto de más de 1.500 caracteres se corta por el medio** («[...]») y
  conserva entera la petición final.

**Revisión independiente, en dos vueltas.** Primero tres revisores (el cruce,
las reglas de SIIFA y lo que falta) y después uno sobre la versión corregida.
Encontraron:
- **89 de 150 textos traían «_x000D_»**, que es como Excel guarda el salto de
  línea. Así habrían llegado a SIIFA, que no deja corregirlos. Se limpiaron en
  el archivo, y se arregló de raíz en el bot de cargue (ver CHANGELOG). Puede
  que el cargue del HUS del 28-09 haya subido textos con esa marca: está por
  revisar en el informe de SIIFA.
- **12 recortes perdían la petición** («SE SOLICITA … EL LEVANTAMIENTO»).
  Ahora el corte va por el medio.
- **76 renglones son de tandas que la EPS subió tarde a SIIFA**, entre 33 y
  151 días hábiles después de formularlas. Son 58 de Salud Mía, 16 de EPS SURA
  de marzo, 1 devolución de la AIC y 1 de FAMISANAR. OT-08 manda apartarlas
  sin código y preguntar. Se apartaron, y se le preguntó al auditor. El límite
  de 20 días hábiles lo propuso Claude.
- **3 textos no cuadran con su código** y quedaron aparte:
  - 33267943 dice «ACEPTA NO ACEPTA»;
  - 33868927 va como aceptación total de $5.830, pero el texto dice $5.300;
  - 31330670 es una aceptación parcial que, recortada, no dice qué se acepta.
- **Las fechas de SIIFA vienen en hora UTC.** Ahora se cuentan en hora de
  Colombia.
- **La devolución HUS477424 tiene dos respuestas en Dinámica:** la del 13-03,
  que es la que coincide con SIIFA, y otra del 21-08. La nota lo dice.
- **2 de las «sin respuesta» sí tienen respuesta en Dinámica**, con otra causal
  y para el mismo servicio: HUS465912 FA0502 y SO6101, que vencen el 29-10. La
  nota lo dice; no se suben solas.
- **Las 37 de FAMISANAR sin respuesta del 28-09 siguen todas sin escribir.**

**Lo que decidió el auditor (28-10)**, en cuatro preguntas con opciones:
- **Las 76 subidas tarde:** «Como en Dinámica», con el código, el texto y la
  fecha de Dinámica. Quedó en OT-08.
- **Las 9 de FAMISANAR con 19 y 20 días hábiles:** «Sí, van con las 71».
- **33267943:** «Corregir el texto». Ahora empieza «ESE HUS NO ACEPTA GLOSA».
- **33868927:** «RE9702 y texto a $5.830».

La 31330670, una aceptación parcial, sigue aparte: el auditor la redacta.

| Hoja | Renglones | Facturas | Valor | Qué se hace |
|---|---|---|---|---|
| RESPUESTAS | 149 | 56 | $41.501.534 | Se cargan (piloto 32376726) |
| DECIDE_TEXTO | 1 | 1 | $642.537 | La redacta el auditor (31330670) |
| NO_CUADRA | 1 | 1 | $227.200 | Decide el auditor |
| SIN_RESPUESTA_EN_DGH | 63 | 24 | $10.295.358 | Hay que escribirlas |

En RESPUESTAS van 101 con RE9901, 32 con RE9502 (el hospital alegó en Dinámica
que eran extemporáneas), 9 con RE9702, 5 con RE9801 y las 2 devoluciones con
RE9601. Se comparó la versión final con la que se revisó dos veces: solo
cambian los 2 textos que corrigió el auditor. El archivo
(`CARGAR_HUS_28OCT.xlsx`) no va al repositorio: queda en la carpeta de trabajo
del chat.

**Lo que no cuadraba en el informe de pendientes.** La hoja RESUMEN decía «Es
TODO lo que SIIFA tiene registrado de la IPS (respondido y sin responder)»,
aunque el informe se bajó con `--sin-respuesta` y traía solo lo pendiente. Se
arregló: ahora la nota dice qué trae el informe de verdad.

#### PENDIENTE
- Cargar las 149 (piloto 32376726 primero) y verificarlas.
- 31330670 (Salud Mía, RE9801, $642.537): que el auditor redacte el texto,
  diciendo qué se acepta y cuánto ($119.966 de $642.537).
- NO_CUADRA: HUS465912 (TA2301, $227.200; en Dinámica, $814.461).
- Las 63 sin respuesta en Dinámica. Las 2 de HUS465912 vencen el 29-10.
- Revisar si el cargue del HUS del 28-09 subió textos con «_x000D_».

#### LO QUE SIGUE
- Con las verificaciones, el Word del cargue.

#### CHANGELOG
- `tools/siifa_reporte_seguimientos.py`: nueva `alcance()`, que arma la nota
  de la hoja RESUMEN según lo que trae el informe: solo lo pendiente o todo,
  de una factura o de unas fechas. `escribir_xlsx()` recibe esa nota, y
  `main()` se la pasa. Dos pruebas nuevas, que fallan con el código anterior.
- `tools/responder_glosas_siifa.py`: nueva `limpiar_observacion()`.
  `leer_excel()` la pasa por cada texto antes de mandarlo, así que
  «_x000D_» y los saltos de línea se vuelven un espacio. Es la misma
  limpieza de `siifa_redactar_respuestas._limpiar`. Dos pruebas nuevas en
  `tests/test_tools/test_responder_glosas_siifa.py`, que fallan con el código
  anterior.
- `tools/README_siifa.md`: dice que el bot limpia el texto.
