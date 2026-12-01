### Robot para re-analizar las 39 glosas de aseguradora (30-11)

**El pedido.** Yesid corrió en el PC la lista de solo lectura. Salieron 39 glosas de
aseguradora que seguían como EXTEMPORANEA, con el texto fijo de extemporánea (RE9502)
que les puso la importación antes de MG-30. Suman $188.905.942: AXA Colpatria 20,
Mundial 10, Bolívar 3, La Previsora 2, Sura SOAT 2, Positiva 1 y Sura ARL 1. Escribió:
«ARMA EL ROBOT DE LOTE PARA REANALIZAR LAS 39».

**El robot.** Es `tools/reanalizar_aseguradoras_extemporaneas.py`. Con cada glosa hace
lo mismo que el botón «🧠 Re-analizar con IA», porque llama a la misma función del motor
(`_reanalizar_impl`):

- rehace el escrito con las fechas guardadas y lee los soportes del servidor;
- defiende el 100 % (MG-25);
- guarda la versión y deja el registro en «Auditoría» (REANALIZAR_GLOSA);
- deja el LISTO o NO LISTO del motor.

Tiene tres modos:

- **sin opciones, solo lee.** No llama a la IA. Dice cuántas son, qué hace con cada una
  y deja la lista en Excel;
- **`--piloto`** hace una sola: la #9445 si está pendiente, u otra con `--glosa`;
- **`--aplicar`** hace todas las pendientes.

**Lo que no toca:**

- las que ya se radicaron (tienen fecha de «Marcar radicada»): queda el escrito que se
  mandó;
- las que tienen la decisión de la entidad (levantada, ratificada o conciliada) o nota
  crédito;
- las que no son de aseguradora: las EPS, y Mutual Ser y las demás Empresas Solidarias
  de Salud.

Esas salen en la lista con el motivo, para que el auditor decida.

**Cómo avisa y cómo retoma** (mandamiento 6):

- dice en qué glosa va, cuando espera el índice del servidor de soportes y cuando lee
  los soportes;
- guarda el Excel después de cada glosa, en Documentos, con la hora en el nombre;
- si se corta, se vuelve a correr igual: las que ya se re-analizaron quedan RESPONDIDA y
  no vuelven a salir;
- si la IA falla 3 veces seguidas, para solo;
- una falla que no es de la IA no lo para: se anota y sigue con la siguiente.

Deja en pantalla solo los avisos de problemas; con `--detalle` muestra también el
registro técnico del motor.

**Un arreglo que hacía falta para esto y para el botón.** Re-analizar dejaba la glosa en
EXTEMPORANEA aunque el escrito nuevo ya no fuera de extemporánea. Así, la #9445
re-analizada a mano habría seguido diciendo «EXTEMPORANEA» en la bandeja, con un escrito
normal y RE9901. Desde ahora, si la glosa estaba EXTEMPORANEA y el escrito nuevo trae otro
código, queda RESPONDIDA, como cualquier defensa (`_estado_tras_reanalizar`). Si sale
otra vez con el texto de extemporánea (una EPS), sigue EXTEMPORANEA.

**Cómo se probó.** Con `tests/test_tools/test_reanalizar_aseguradoras_extemporaneas.py`
(22 casos):

- cuáles toma y cuáles no toca;
- que sin opciones no llama a la IA;
- que el piloto hace una sola;
- que `--aplicar` no toca las radicadas ni las de decisión o nota;
- que si se vuelve a correr no repite;
- que tres fallas de la IA lo paran, también cuando el motor avisa con su propio error
  («ninguna IA respondió»), y que una glosa sin datos o una falla de otra clase no.

Dos de los casos corren el motor de verdad, con la IA reemplazada por un texto fijo:

- la #9445, con sus fechas y su texto, queda RESPONDIDA, con un escrito normal y sin
  RE9502;
- una EPS extemporánea re-analizada sigue EXTEMPORANEA y con RE9502.

Sin el arreglo del estado, la de la #9445 y las de `_estado_tras_reanalizar` fallaban, y
se vio. También se corrió en una base de prueba en modo de solo lectura: deja fuera a
Mutual Ser y dice cuál está radicada.

La primera corrida del semáforo dio ROJO por una sola prueba,
`test_no_hay_otro_lector_de_pesos`: el robot tenía su propio formateador de pesos
para la pantalla. Ahora usa el de siempre, `_dinero.a_texto`. La corrida final, sobre
la rama ya unida con `motor-glosas`, dio VERDE: pasan 34.550 pruebas y se saltan 193.

**Fusionado el 30-11 en el PR #1332.** El CI de GitHub salió rojo, pero ninguno de sus
8 trabajos arrancó: la cuenta tiene un pago fallido, y `motor-glosas` estaba rojo igual.
Quedó explicado en un comentario del PR.

**La corrida en el PC (30-11, 17:01).** Yesid corrió `--aplicar` y subió el Excel
`REANALIZAR_ASEGURADORAS_30112026_1701.xlsx`:

- re-analizó las 38 que quedaban sin una sola falla, en 36 minutos (2.143 segundos);
- las 38 quedaron RESPONDIDA y ya sin el texto de extemporánea: 34 con RE9901 y 4 con
  RE9602, glosa injustificada al 100 % (GL-7552, GL-8048, GL-8049 y GL-9892). El arreglo
  del estado funcionó con datos reales;
- la #9445 no entró porque ya no estaba como EXTEMPORANEA. Las 38 suman $188.851.117: el
  total de las 39 menos los $54.825 de la #9445.

Cómo quedaron:

| Veredicto | Glosas | Valor |
|---|---|---|
| LISTO | 21 | $127.959.277 |
| LISTO, con «antes de radicar, complete: falta el soporte de la causal» | 3 | $14.660.171 |
| NO LISTO | 14 | $46.231.669 |

- **Las 3 LISTO con soporte faltante** son GL-8053, GL-9904 y GL-9906. Ese motivo solo
  sale cuando el escrito trae el aviso «NO RADICAR TODAVÍA», así que hay que adjuntar el
  soporte antes de radicar.
- **Mundial sale mal:** 9 de sus 10 glosas salieron NO LISTO; solo la GL-6859 salió LISTO.
  De AXA Colpatria, 18 de 20 salieron LISTO. No se sabe todavía si es por el texto que
  llegó de Mundial o por el motor.
- **Los motivos de los 14 NO LISTO:**
  - 6 dan por cierto un dato que el motor no pudo confirmar;
  - 4 no contestan lo que objeta la entidad;
  - 2 nombran un contrato que el motor no tiene con esa entidad;
  - 2 nombran un código que no está en la glosa;
  - 2 traen citas con hallazgos GRAVES;
  - 1 contradice el contrato cargado;
  - 1 habla de la vigencia o la tarifa sin la fecha del servicio;
  - 1 trae una cifra SOAT que no salió ni de la glosa ni del motor.
- **Columnas vacías:** CÓDIGO DE GLOSA y CÓDIGO ANTES salieron vacías en las 38. No es una
  falla del robot. Esas glosas entraron por la recepción de Cartera, que guarda el tipo de
  glosa pero no la causal, y la importación les dejó el texto fijo sin guardarles código de
  respuesta (`recepcion_service`, rama EXTEMPORANEA).
- **Un defecto del Excel del robot:** la columna «POR QUÉ NO ESTÁ LISTO» junta los defectos
  con lo que falta completar. Por eso las 3 LISTO dicen ahí «Falta el soporte…».

**Costo y tiempo.** Cada glosa es una llamada a la IA, igual que el botón, con la IA que
tenga el motor configurada. Tarda de 20 segundos a 2 minutos por glosa, y la primera puede
tardar más mientras el servidor de soportes arma su índice. Para las 39 hay que calcular
cerca de una hora.

#### PENDIENTE

- Que Yesid trabaje en el motor las 17 que no están para radicar: las 14 NO LISTO y las 3
  LISTO con el aviso «NO RADICAR TODAVÍA». Después, que radique las 21 LISTO.
- Ninguna de las 38 tenía fecha de «Marcar radicada». Hay que confirmar que ninguna se
  contestó ya por fuera del motor con el texto de extemporánea, por ejemplo en el Excel de
  respuesta.
- Averiguar por qué Mundial sale NO LISTO en 9 de 10. Para eso hay que mirar el texto de
  una de sus glosas; la más grande es la GL-7063.
- En el Excel del robot, separar «por qué no está listo» de «antes de radicar, complete»,
  como lo hace la ficha del motor.

#### LO QUE SIGUE

- La causa de Mundial, con el texto de la GL-7063.

#### CHANGELOG

- Nuevo: `tools/reanalizar_aseguradoras_extemporaneas.py`.
- `app/api/routers/glosas.py`: `_estado_tras_reanalizar` recibe el código nuevo; la
  EXTEMPORANEA que ya no lo es queda RESPONDIDA.
- `docs/DECISIONES_DEL_AUDITOR.md`: en MG-30, el robot y el estado tras re-analizar.
- Prueba nueva: `tests/test_tools/test_reanalizar_aseguradoras_extemporaneas.py`.
