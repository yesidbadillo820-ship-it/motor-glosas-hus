### Mundial: el contrato de accidentes personales y las columnas del Excel del robot (01-12)

**El pedido.** En el Excel del robot de las aseguradoras (MG-30, corrida del 30-11 a las
17:01), 9 de las 10 glosas de COMPAÑIA MUNDIAL DE SEGUROS salieron NO LISTO. De AXA
Colpatria, solo 2 de 20. Yesid: «ARREGLA LO DE MUNDIAL Y LA COLUMNA DEL EXCEL».

**Lo que mostró la base del PC.** Yesid corrió un comando de solo lectura y subió el archivo
`DIAGNOSTICO_MUNDIAL_01122026_0838.txt`. Trae, de cada glosa, los conceptos y los avisos
que el motor dejó en el escrito. El archivo no se guardó en el repositorio: uno de los
avisos copia el nombre y el documento de un paciente.

- **Por qué Mundial sale peor.** Sus glosas traen de 6 a 9 causales distintas por factura,
  mezcladas: médicas (CL), de tarifa (TA), de facturación (FA), de cobertura (CO) y de
  soportes (SO). La GL-7063 tiene 129 conceptos. Las dos de AXA que se miraron usan una
  sola causal, CO4601, en todos sus conceptos (84 y 11). Un escrito que tiene que
  contestar 9 causales a la vez se queda corto más fácil, y ahí el motor lo frena.
- **Dos errores del motor:**
  - **GL-8041** (Mundial «ACCIDENTES PERSONALES»). El motor le daba el contrato de la ARL de
    Mundial (SOAT UVB −3 %). El escrito decía, con razón, que no hay contrato, y el freno
    lo marcó por «contradecir el contrato cargado». A AURORA le pasaba lo mismo: la glosa
    de accidentes personales salía con el número del contrato de ARL (GID ARL 0090), y no
    con el suyo (GID AP 0090).
  - **GL-7552.** El escrito repetía la causal de tarifa del Manual Único de Glosas («los
    soportes de cobro presentan diferencias con los valores pactados o establecidos por
    la norma»). El freno lo tomó por un contrato que no existe.
- **Lo demás son fallas reales del escrito**, y el motor las frenó bien:
  - **GL-7063 y GL-7065:** no contestan lo que objeta Mundial en los días de estancia, la
    «falta de oportunidad en la definición de conducta».
  - **GL-7066:** Mundial reconoció la resonancia de cráneo (31303) y no la angiorresonancia
    (31306). El escrito no discute ese cambio.
  - **GL-7064, GL-9890 y GL-9900:** la IA escribió ubicaciones de soportes que no están en
    los PDF radicados en Y:.
  - **GL-7071:** dice «DE ACUERDO CON EL CONTRATO SIN CONTRATO PACTADO VIGENTE», y le
    atribuye a Mundial un código (890435) que la glosa no trae.
  - **GL-8041:** también le atribuye a Mundial un código (38132) que la glosa no trae.
  - **GL-7552:** además no habla del material de osteosíntesis, trae una cifra SOAT que no
    salió de la glosa y le falta la factura electrónica.

  Por eso, aun con los dos arreglos, la GL-8041 y la GL-7552 siguen NO LISTO.

**Lo que se cambió.**

- **Malla contractual.** Si el nombre del pagador dice su línea (ARL o ACCIDENTES
  PERSONALES), no cae en un contrato que dice ser solo de la otra. Sigue valiendo un
  contrato que no dice su línea, o uno que dice cubrir las dos, como el de POSITIVA. Es
  la misma regla que tiene el SOAT desde el 31-08-2026.
- **Freno del «contrato que el motor no conoce».** La frase «pactados o establecidos por
  la norma», que es la de la causal, ya no cuenta como afirmar un contrato. «EL VALOR
  PACTADO EN EL CONTRATO» sigue frenado.
- **Excel del robot.**
  - «POR QUÉ NO ESTÁ LISTO» lleva solo los defectos. Lo que falta completar va en la
    columna nueva «ANTES DE RADICAR, COMPLETE».
  - «CÓDIGO DE GLOSA» trae los códigos de los conceptos cuando la glosa no lo guarda,
    como pasa con las que entran por la recepción de Cartera.

**Cómo se probó.**

- `tests/test_services/test_mundial_accidentes_personales_y_la_causal_de_tarifa.py`, con
  23 casos. 15 fallaban con el código de antes, y se vio.
- En `tests/test_tools/test_reanalizar_aseguradoras_extemporaneas.py`, 4 casos nuevos del
  Excel, que también fallaban antes. Son 26 en total.
- Las 799 pruebas de contratos y de la malla siguen pasando.
- El resultado del semáforo queda en el PR.

#### PENDIENTE

- El PR #1339 ya está fusionado (01-12; semáforo VERDE con 34.677 pruebas, y el CI de
  GitHub también pasó). Falta actualizar el motor del PC (`autodeploy_motor_local.cmd YA`)
  y re-analizar la GL-8041, para que salga sin el contrato de la ARL. Sigue NO LISTO por el
  código 38132, y eso se corrige a mano.
- Las 9 de Mundial necesitan trabajo del auditor:
  - en las de argumento clínico (GL-7063, GL-7065 y GL-7066), el de la médica auditora;
  - en las de ubicaciones (GL-7064, GL-9890 y GL-9900), el archivo y la página reales.
- El texto de las glosas muy grandes se corta en 30.000 letras: la GL-7063 (129 conceptos),
  la GL-7071 (50) y la GL-8045 de AXA (84). Los conceptos del final no quedan en el texto de
  la glosa. *Lo propuso Claude:* juntar en ese texto los conceptos que repiten código y
  observación. No se hizo: cambia el texto que leen varios lectores del motor, y hay que
  probarlo con casos reales.

#### LO QUE SIGUE

- Que Yesid decida si se hace lo de juntar los conceptos repetidos de las glosas grandes.

#### CHANGELOG

- `app/services/malla_contractual.py`: `_linea` y `_lineas_del_contrato`. `contratos_de`
  deja fuera el contrato de la otra línea.
- `app/services/contrato_sin_fecha.py`: `_LA_CAUSAL_DE_TARIFA_DETRAS`, en `_no_lo_afirma`.
- `tools/reanalizar_aseguradoras_extemporaneas.py`: `codigos_de_la_glosa`, y las columnas
  «POR QUÉ NO ESTÁ LISTO» y «ANTES DE RADICAR, COMPLETE» por aparte.
- Pruebas: `tests/test_services/test_mundial_accidentes_personales_y_la_causal_de_tarifa.py`
  (nueva) y 4 casos en `tests/test_tools/test_reanalizar_aseguradoras_extemporaneas.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-32.
- La prueba de las fechas al revés del tablero
  (`tests/test_api/test_tablero_cuenta_como_gestion.py`) fallaba el día 1 de cada mes, con
  cualquier código: su «hasta» era el día 1 del mes, igual a hoy. El 01-12 tenía en ROJO el
  semáforo de esta rama y el de `motor-glosas`. Aquí se arregló con «ayer». Otra sesión la
  arregló a la vez, con «mañana», en el PR #1337, que se fusionó primero. Al unir la rama
  quedó la del #1337, para no tener dos arreglos de la misma prueba.
