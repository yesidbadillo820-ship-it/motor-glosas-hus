### Los conceptos repetidos van juntos en el texto de la glosa (01-12)

**El pedido.** Yesid: «HAZ LO DE JUNTAR LOS CONCEPTOS REPETIDOS». Había quedado anotado al
revisar las glosas de Mundial (`bitacora/2026-12-01_0846_mundial-…`). El texto de la glosa
que arma la importación del Excel de recepción se cortaba en 30.000 letras: la GL-7063 de
MUNDIAL tiene 129 conceptos, la GL-7071 tiene 50 y la GL-8045 de AXA, 84.

**Por qué importaba.** Con el texto cortado:

- la IA no veía los últimos conceptos;
- el motor dejaba de leer el texto por bloques (`multi_codigo`): no repartía el valor ni la
  sección de cada causal, y volvía a la lectura que el 03-11 hizo contestar un TA0301 de
  $1.779 como una osteosíntesis de $507.420.

Y se encontró un error más. El motor recibe el texto en MAYÚSCULAS, y la marca de corte
«[... truncado]» se buscaba en minúsculas. Por eso, con una glosa cortada, repartía la plata
por causal como si estuviera completa.

**Lo que se cambió.**

- **Los renglones con la misma glosa van en un solo bloque.** Es la regla de «⚡ Analizar
  todos» que Yesid decidió en MG-24, la misma función (`llave_del_grupo`):
  - el mismo código y la misma observación;
  - en las de tarifa, también el mismo servicio;
  - el renglón sin servicio, sin valor o sin observación va solo.

  El bloque dice «Renglones con esta misma glosa: N», trae cada servicio con su propio
  valor, el total y la observación una sola vez. Un concepto solo queda exactamente como
  antes.
- **Si aun así no cabe**, se corta entre bloques (ya no a la mitad de una observación) y
  dice cuántos conceptos faltan. La marca de corte se reconoce también en MAYÚSCULAS.
- **Los que leen el texto siguen viendo cada renglón con su valor:**
  - la factura de compra (`factura_de_compra.renglones_del_lote`);
  - el aviso de «objeta más de lo facturado» (`glosa_service`): mide cada renglón, no el
    total del bloque;
  - el servicio del renglón (`parsers_glosa`), sin el valor pegado al nombre. Varios
    renglones del mismo servicio (los días de una estancia) son ese servicio.
- **Un cambio que se nota en las glosas de un solo bloque:** cuando todos sus conceptos
  tienen la misma glosa, el motor ahora reconoce la observación como lo que objeta la
  entidad, igual que en «Analizar todos». Se la muestra a la IA para que la conteste, y el
  freno de «no contesta lo que la entidad objeta» la revisa.
- **Comando nuevo: `tools/recomponer_texto_de_conceptos.py`.** Rehace el texto de las
  glosas que ya estaban en la base. Sin `--aplicar` solo lee. Solo toca el texto que armó
  la importación, nunca el escrito a mano, y no cambia el escrito: para eso la glosa se
  vuelve a analizar.

**Cómo se probó.**

- `tests/test_services/test_los_conceptos_repetidos_van_juntos.py`, con 18 casos: el
  bloque, la regla de MG-24, cada lector, la glosa grande y el corte.
- `tests/test_tools/test_recomponer_texto_de_conceptos.py`, con 5 casos.
- Una glosa armada con la forma de la GL-7063 (129 conceptos, datos inventados), con el
  código de antes y el de ahora:

  | | Letras | ¿Cortada? | Bloques |
  |---|---|---|---|
  | Antes | 30.015 | sí, faltaban 19 conceptos | 110 |
  | Ahora | 16.993 | no | 33 |

  Con el código de antes, el reparto por causal salía igual, aunque la glosa estaba
  cortada.
- Las 5.560 pruebas de los archivos que usan esos lectores pasan.
- El resultado del semáforo queda en el PR.

**Fusionado el 01-12 en el PR #1345.**

**La lista del PC, en modo de solo lectura (01-12).** Yesid corrió
`recomponer_texto_de_conceptos.py` sin `--aplicar` y pegó el final de la lista:

- 707 glosas tenían el texto cortado;
- con los conceptos juntos quedaban enteras 338. Las de ADRES, AXA y SEGUROS DEL ESTADO
  bajaban de 30.015 letras a entre 5.000 y 13.000;
- seguían cortadas 369, las que traen muchas observaciones distintas (FAMISANAR, MUTUAL
  SER, POSITIVA, MUNDIAL).

Y destapó un defecto del cambio. La GL-9455 de SALUD TOTAL (HUS0000566818: 1.328
conceptos, casi todos con la misma SO3601) quedaba con 224 letras: solo el encabezado y la
marca de corte, sin un solo concepto. Ese único bloque no cabía en 30.000 letras y el
motor no escribía nada; antes, al menos, tenía 30.000 letras de texto. También la GL-10113
pasaba del tope por la línea de la marca (30.033 letras). Se le dijo que no corriera
`--aplicar`, y no se aplicó nada.

**El arreglo (PR #1350, fusionado el 01-12).**

- Si la glosa no cabe entera, los bloques que juntan muchos renglones llevan los primeros
  40 servicios y una línea «… y N renglones más con esta misma glosa, por $X». Ese bloque
  ya no se lee renglón por renglón (no se adivina), pero el total, la causal y la
  observación siguen ahí, y el reparto por causal sale con el total.
- Si aun así ni el primer bloque cabe, va cortado, nunca vacío.
- La marca de corte cuenta dentro del tope: el texto ya no pasa de 30.000 letras.
- Pruebas nuevas, en `test_los_conceptos_repetidos_van_juntos.py`:
  - un bloque de 1.140 renglones con la misma glosa, como el de SALUD TOTAL;
  - que nunca pasa del tope;
  - que el primer bloque que no cabe va cortado y no vacío.

  Las dos primeras fallaban con el código fusionado, y se vio.
- Antes de fusionar: el semáforo completo (`bash scripts/verificar.sh`) en VERDE, con
  34.793 pruebas, y los 8 chequeos de GitHub en verde.

**La lectura en el PC (03-12).** Yesid actualizó el motor y corrió
`recomponer_texto_de_conceptos.py` solo para leer:
- la **GL-9455** de SALUD TOTAL (HUS0000566818) ya no queda vacía: sus 1.328 conceptos
  van en 7 bloques y el texto queda entero, en 25.408 letras;
- se rehacen **707 de 707** glosas, y **365** siguen cortadas después;
- unas 500 de las 707 son de COOSALUD (contadas a mano en la lista). Eso abrió el frente
  `bitacora/2026-12-03_0847_coosalud-en-el-motor-…` (P-300).

**El piloto en el PC (03-12).** Yesid corrió el paso 3, `--glosa 9455 --aplicar`, y pegó la
salida: «Se rehacen 1 de 1 … Listo: 1 glosa(s) con el texto nuevo.» Salió bien.

#### PENDIENTE

- Los pasos 1, 2 y 3 (el piloto de la GL-9455) ya se hicieron el 03-12 (arriba). Falta,
  en PowerShell, desde `C:\motor-glosas\repo`, en sesión normal, sin administrador y sin
  bots corriendo, el paso 4: `--aplicar` con las demás. Solo cambia el texto importado:
  no toca el escrito, el código ni el veredicto, y no llama a la IA.
- Volver a analizar las que se rehagan, empezando por las de Mundial. Cada una es una
  llamada a la IA. **Las de COOSALUD (unas 500) no:** se contestan en VCO con la planilla
  del paquete, y analizarlas otra vez sería gastar IA para nada (P-300). Quedan unas 200;
  con «IA de pago», la guía cuenta entre US$ 0,30 y US$ 1 por glosa.

#### LO QUE SIGUE

- Las que sigan cortadas después del arreglo: decidir si se sube el tope de 30.000 letras.
  El campo admite 50.000, pero cada análisis de esas glosas grandes le manda más texto a
  la IA, y eso cuesta más. Lo decide Yesid.

#### CHANGELOG

- `app/services/recepcion_service.py`: `componer_texto_desde_conceptos` junta los
  renglones con la misma glosa (`_grupos_de_la_misma_glosa`, `_llave_del_bloque`,
  `_bloque_del_texto`) y corta entre bloques. Con el arreglo (#1350): `_con_el_tope` y
  `_SERVICIOS_POR_BLOQUE_SI_NO_CABE`.
- `app/services/respuesta_del_concepto.py`: `observacion_sin_el_valor_del_renglon`.
- `app/utils/parsers_glosa.py`: `RENGLONES_CON_LA_MISMA_GLOSA`, `renglones_del_bloque`,
  `sin_los_valores_de_los_renglones`; `_RENGLON_DEL_LOTE` sin el valor;
  `_servicio_del_renglon_del_concepto` con renglones iguales.
- `app/services/factura_de_compra.py`: `renglones_del_lote` lee los bloques que juntan
  renglones; la marca de corte, en MAYÚSCULAS también.
- `app/services/glosa_service.py`: `_cada_renglon_con_sus_cifras` mide cada renglón del
  bloque.
- `app/services/multi_codigo.py`: la marca de corte, en MAYÚSCULAS también.
- Nuevo: `tools/recomponer_texto_de_conceptos.py`.
- Pruebas nuevas: `tests/test_services/test_los_conceptos_repetidos_van_juntos.py` y
  `tests/test_tools/test_recomponer_texto_de_conceptos.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-35. Se escribió como MG-34 y chocó con el MG-34 de
  «Analizar todos» (#1342), que se fusionó antes.
