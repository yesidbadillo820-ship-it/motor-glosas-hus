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

**Lo que falta probar con datos reales.** Las observaciones del diagnóstico venían
recortadas a 300 letras, así que el tamaño real de la GL-7063 no se sabe hasta correr el
comando en el PC.

#### PENDIENTE

- Fusionar el PR y actualizar el motor del PC. Después, en PowerShell, desde
  `C:\motor-glosas\repo`, en sesión normal y sin administrador:
  1. `.\venv\Scripts\python.exe tools\recomponer_texto_de_conceptos.py`, que solo lee y
     dice cuáles están cortadas, cuántas letras quedarían y si alguna sigue cortada;
  2. el piloto con `--glosa 7063 --aplicar`, y mirar el texto de la glosa en el motor;
  3. `--aplicar` con las demás.
- Volver a analizar las que se rehagan, empezando por la GL-7063. Cada una es una llamada a
  la IA.

#### LO QUE SIGUE

- Si con los datos reales alguna glosa sigue cortada, decidir si se sube el tope de 30.000
  letras (el campo admite 50.000).

#### CHANGELOG

- `app/services/recepcion_service.py`: `componer_texto_desde_conceptos` junta los
  renglones con la misma glosa (`_grupos_de_la_misma_glosa`, `_llave_del_bloque`,
  `_bloque_del_texto`) y corta entre bloques.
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
  «Analizar todos» (#1342), que se fusionó antes. Antes, el MG-32 de Mundial se renumeró a
  MG-33 porque chocó con el MG-32 de la respuesta de DGH (#1340).
