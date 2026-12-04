### POR_VENCER con el caso real del PC: lo que mostró y lo que se corrigió (04-12)

**04-12-2026.** Yesid fusionó el #1416 a las 11:10, desplegó y corrió
`.\tools\POR_VENCER.cmd --gestor YESID`. Fue el primer caso real del comando. Después
preguntó: «para cuando estan las que me hacen falta?».

**1. Lo que mostró el PC** (11:15 a. m.):

- «Entran las de: YESID PEREZ (4401)». Solo su nombre, como se pidió (G-70).
- **4.401 glosas contra el reloj a su nombre.** El comando leyó 400 y dejó 4.001 «vencidas
  hace más tiempo» sin leer. De las 388 vencidas que leyó, 381 eran de COOSALUD: se
  contestan en VCO y en el motor nunca se cierran (P-300).
- **Sus 12 por vencer** ($ 123.609.462, 1.276 renglones del DGH): ninguna está
  contestada. Diez no tienen escrito. ASMET (HUS0000565486) y Cabildos (HUS0000566059)
  tienen un escrito LISTO, pero ningún renglón con respuesta propia.

| Factura | Entidad | Valor | Renglones | Margen de Cartera | Vence por el motor |
|---|---|---|---|---|---|
| HUS0000565486 | ASMET SALUD | $ 166.600 | 5 | 11/12 | 15/12 |
| HUS0000566059 | Cabildos (DUSAKAWI) | $ 140.500 | 13 | 11/12 | 15/12 |
| HUS0000580908 | CAPRESOCA | $ 3.418.907 | 42 | 11/12 | 15/12 |
| HUS0000580254 | FAMISANAR | $ 13.576.765 | 136 | 11/12 | 15/12 |
| HUS0000585876 | FOMAG | $ 89.900 | 1 | 11/12 | 15/12 |
| HUS0000582761 | Dispensario | $ 8.832.193 | 36 | 14/12 | 16/12 |
| HUS0000583503 | Dispensario | $ 8.879.920 | 13 | 14/12 | 16/12 |
| HUS0000585335 | FAMISANAR | $ 15.385.676 | 124 | 14/12 | 16/12 |
| HUS0000585496 | SANITAS | $ 18.992.698 | 22 | 14/12 | 16/12 |
| HUS0000578311 | FAMISANAR | $ 47.875.403 | 882 | 15/12 | 17/12 |
| HUS0000586304 | SALUD MIA | $ 3.397.900 | 1 | 15/12 | 17/12 |
| HUS0000586319 | SALUD MIA | $ 2.853.000 | 1 | 15/12 | 17/12 |

- **Las que ya estaban encima:**

| Factura | Entidad | Valor | Vence por el motor | Cómo va en el motor |
|---|---|---|---|---|
| HUS0000576726 | FAMISANAR | $ 87.100 | 04/12 (ese día) | LISTO, marcada respondida, 6 de 6 renglones. Sin radicar |
| HUS0000570942 | SEGUROS DEL ESTADO | $ 12.654.362 | 03/12 | LISTO, 136 de 136 renglones |
| HUS0000573099 | POSITIVA | $ 66.792.617 | 03/12 | NO LISTO, 173 de 330 renglones |
| HUS0000577048 | PPL (Fiduprevisora) | $ 4.791.295 | 02/12 | LISTO, marcada respondida. Ya está contestada en SIAIS («ppl ya quedo», 01-12) |
| HUS0000220099 | BOLÍVAR SOAT | $ 54.825 | 02/12 | LISTO, marcada respondida |

  Ninguna está marcada radicada en el motor.
- **MUTUAL SER HUS0000572027** ($ 3.986.934): Cartera dice 03/12 y el motor 16/12. Entre
  las dos fechas van 8 días hábiles; en las demás son 2. Una de las dos fechas de
  recepción está mal. (En el chat se le dijo «9»: son 8, porque el 8 de diciembre es
  festivo.)
- **No salieron** SANITAS HUS0000570465, MUNDIAL HUS0000570786 ni la del Dispensario
  HUS0000568991: en el motor ya no están contra el reloj a su nombre.
- Entre las 373 vencidas que no se listaron quedó tapada una que no es de COOSALUD: se
  radica a mano en un portal.

**2. Un error mío, que el caso real destapó.** El comando ordenaba por la fecha de Cartera
y llamó «ya vencida hace 2 días» a la FAMISANAR HUS0000576726, a la que el motor le daba
plazo hasta ese mismo día. Yesid ya lo había decidido el 02-12 (P-293): «Manda el DGH. El
9/12 [del libro] queda como margen: la respuesta se radica antes de esa fecha». Propuse
«manda el que venza primero» sin mirar esa decisión. Se le avisó en el chat, y se corrigió.

**3. Lo que se corrigió en el comando:**

- **Manda la fecha del motor,** y el VENCE de Cartera sale como margen: «hoy · vence 04/12
  · margen de Cartera 02/12, ya pasó». Una factura con el margen en los días pedidos
  entra, aunque al motor le queden más. Arriba dice cuántas tienen el margen ya pasado.
- **Si las dos fechas se llevan más de 3 días hábiles,** el renglón lleva un «OJO», como
  en MUTUAL SER.
- **Lo vencido se cuenta todo,** por entidad, en una consulta: ya no depende de cuántas
  alcance a leer.
- **En detalle salen las que vencieron en los últimos 10 días hábiles** (`--atras`). Las
  de más atrás solo se cuentan.
- **La entidad que tiene más de 6 vencidas va en un renglón,** con cuántas son, cuánta
  plata, entre qué fechas vencieron, cómo van sus escritos y por dónde salen. Así COOSALUD
  no tapa a las demás. Con `--entidad COOSALUD` o con `--todas` salen una por una.
- **El resumen del final es solo de lo que está por vencer,** con los renglones que
  faltan.
- Se quitó `--vencidas` (cuántas listar), que ya no hace falta.
- Con el gestor y la entidad a la vez, «contra el reloj» cuenta lo de los dos, no todo lo
  del gestor.

**4. La respuesta a «¿para cuándo están las que me hacen falta?».** Se le dio la tabla de
arriba: para el viernes 11 (el margen), 5 facturas y 197 renglones; para el lunes 14, 4 y
195; para el martes 15, 3 y 884. Y lo que le debía Claude: el PR de la medición (#1420) y
este.

- *Lo calculó Claude, sin medir:* al ritmo del 01-12 (1 min 34 s por análisis), y si cada
  renglón fuera una glosa distinta, las del viernes serían unas 5 horas y la de 882
  renglones unas 23. Debería ser menos: el motor analiza una sola vez las glosas iguales
  y ya no relee los soportes. Se le recomendó dejar corriendo «⚡ Analizar todos» de la
  HUS0000578311 cuanto antes.

**Cómo se probó:**

- 26 pruebas más (con las que había, 107). Varias repiten el caso real con datos
  inventados: la que vence hoy con el margen pasado, las dos fechas a 8 días hábiles, y
  una entidad con muchas vencidas.
- Lo vencido se comparó otra vez con la cuenta de Inicio y de Vencimientos: da lo mismo,
  en número y en plata.
- Se deshizo cada regla corregida, de 28 maneras, y las pruebas lo notaron las 28.
- Se armó una base de 1.600 glosas parecida a la del PC, y el informe salió en 3 segundos.
- **La batería completa salió en ROJO la primera vez (12:15), por una sola prueba, y
  tenía razón.** Es la guardia del plazo vivo (P-305): fuera de los tres archivos que
  hacen la cuenta del plazo, nadie puede nombrar el número de días guardado, porque ese
  número se queda quieto. El informe lo nombraba para dejar entrar la glosa vieja que no
  tiene ni fecha ni número. Se arregló de raíz: esa condición pasó a `bandeja_glosas`,
  junto a la cuenta (`sin_plazo_que_contar`), con su prueba. El informe hace lo mismo.
- La batería completa se volvió a correr después del arreglo. El resultado va en el PR.
- **Sin comprobar:** la versión corregida en el PC.

#### PENDIENTE
- **Yesid, con sus facturas:**
  - enviar la FAMISANAR HUS0000576726 (está lista). Antes, leer a mano su TA0801 de $ 100;
  - radicar, o marcar radicadas si ya lo están: SEGUROS DEL ESTADO HUS0000570942, POSITIVA
    HUS0000573099, PPL HUS0000577048 y BOLÍVAR HUS0000220099;
  - analizar las 12 por vencer. La HUS0000578311, de 882 renglones, es la más larga;
  - mirar en el DGH la fecha de recepción de la MUTUAL SER HUS0000572027.
- **En el PC, después de fusionar** (PowerShell normal, sin administrador):
  - `cd C:\motor-glosas\repo`
  - `.\tools\autodeploy_motor_local.cmd YA`
  - `.\tools\POR_VENCER.cmd --gestor YESID`
  - pegar en el chat lo que salga. La FAMISANAR debe salir en «VENCEN HOY» (si se corre
    el 04-12), COOSALUD en un renglón, y la que estaba tapada, a la vista.
- **Las 4.389 vencidas a nombre de Yesid, casi todas de COOSALUD.** Es la P-300: mientras
  la respuesta de VCO no se anote en la Bandeja, esas glosas seguirán saliendo como
  vencidas en el motor, en Inicio y en Vencimientos.
- **Lo propuso Claude y falta que Yesid lo confirme (P-310):** los 10 días hábiles hacia
  atrás, y que más de 6 vencidas de una entidad vayan en un renglón.

#### LO QUE SIGUE
- Con la salida nueva, ir factura por factura con las de Yesid.
- La medición de «⚡ Analizar todos» (PR #1420), para saber por qué la IA escribe dos
  veces.

#### CHANGELOG
- `app/services/por_vencer.py`: `PorVencer.manda` es la cuenta del motor; `primero`,
  `margen_pasado`, `fechas_lejos` y `separacion`; `todo_lo_vencido`; los parámetros `atras`
  y `entidad`; el tope por defecto pasa a 3.000.
- `tools/por_vencer.py`: las cuentas de arriba, el margen de Cartera, el aviso de las dos
  fechas, lo vencido por entidad, `--atras`, `--entidad` y `--todas`. Se quitó `--vencidas`.
- `app/services/bandeja_glosas.py`: `sin_plazo_que_contar()`, la condición de la glosa sin
  fecha base ni número guardado.
- `tools/POR_VENCER.cmd` y `docs/POR_VENCER.md`.
- Pruebas: `tests/test_services/test_por_vencer.py` y `tests/test_tools/test_por_vencer.py`.
- `docs/DECISIONES_DEL_AUDITOR.md` (P-310) y `PROYECTO.md`.
