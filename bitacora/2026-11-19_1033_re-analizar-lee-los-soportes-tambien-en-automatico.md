### «Re-analizar» lee los soportes también en «Automático» (19-11)

Yesid contestó P-228 el 19-11-2026: «si claro debe leer los soportes» (PN-47).

**Lo que cambió.**

- Rehacer el escrito (la flecha, «Re-analizar con IA» y el panel «Reanalizar») lee los
  soportes de la factura igual que «Analizar glosa», con «Automático» y con la IA de
  pago. Hasta hoy, en «Automático» la IA solo sabía cómo se llamaban los archivos.
- Mientras los lee, la tarjeta de espera dice: «El motor está leyendo los soportes de
  la factura para el escrito nuevo. Si tiene que leer los folios de la historia
  clínica, tarda 1 o 2 minutos más».
- Al terminar, la tarjeta «Los soportes de este re-análisis» dice cuántos documentos
  leyó la IA. Ya no nombra la IA de pago.
- **Lo que no debe decir:** con el servidor caído, el índice tiene los documentos pero
  no se abre ninguno. La pantalla habría dicho «el motor no encontró soportes de esta
  factura», y eso es falso. Ahora distingue:
  - si el índice no tiene ninguno, lo dice, y que lo subido hoy entra en el recorrido
    de la madrugada o con «Volver a armar el índice»;
  - si el índice tiene N y no se leyó ninguno: «El motor no leyó ningún soporte de
    esta factura (el índice tiene N documentos)», y debajo el porqué.
- Sin el servidor, «Automático» rehace el escrito igual y lo avisa. Con la IA de pago
  no se lanza (PN-44).
- Si la lectura se corta por la red, la IA no se llama y queda el escrito anterior. El
  mensaje ya no dice «la IA de pago» cuando se usó «Automático».

**El costo, dicho claro.**

- Si la glosa se defiende con la historia clínica (no es de tarifas ni de cobertura),
  el motor lee los folios con el auditor forense: 1 o 2 minutos más y una llamada a la
  IA de Anthropic, que se cobra también con «Automático». Es lo mismo que ya hacía
  «Analizar glosa».
- La misma factura con la misma glosa no se vuelve a cobrar en 14 días.

**Lo que se corrigió de paso.**

- El 18-11 escribí que, al rehacer, lo que no se pudo leer salía en «Revisado». No era
  cierto: en el re-análisis eso no se guarda ni se devuelve. Lo que sí llega es la
  tarjeta «Los soportes de este re-análisis». Se quitó la línea que no hacía nada y se
  corrigió la guía.
- El panel «Reanalizar» del detalle de la glosa también lee los soportes, pero no
  muestra esa tarjeta. Quedó dicho en la guía.

**Cómo se comprobó.**

- Con pruebas armadas:
  - en «Automático» la IA recibe el texto de la historia y de la epicrisis: lee 5 de los
    13 documentos del expediente de prueba, los mismos que con la IA de pago;
  - con el servidor caído el escrito sale, dice que no pudo abrirlos y no dice que no
    hay;
  - si la lectura se corta, la IA no se llama;
  - la nota de espera aparece mientras lee.
- Las pruebas del re-análisis tardan lo mismo que con el código de antes: se corrieron
  las dos versiones para comparar.
- **Límite:** no se ha visto en el PC.

#### PENDIENTE

- En el PC, después de fusionar: rehacer el escrito de una glosa con «Automático» y
  mirar la tarjeta «Los soportes de este re-análisis».
- El panel «Reanalizar» no muestra la tarjeta de los soportes; sí la flecha y
  «Re-analizar con IA».
- P-226 y P-227 siguen abiertas.

#### LO QUE SIGUE

- En el PC, después de fusionar:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal, sin bots
  corriendo).
- Seguir el recorrido de los pasos 3 a 11 con las 15 facturas de Yesid.

#### CHANGELOG

- `app/api/routers/glosas.py`:
  - `_soportes_para_rehacer` ya no mira si es la IA de pago. Devuelve también la cuenta
    del índice (`lookup` sin rearmar) y llama `al_leer_los_soportes()` antes de leer.
    El 503 del corte dice «y la IA no se llamó».
  - `_reanalizar_impl` la pasa y la devuelve en `soportes_en_el_indice`;
    `_correr_reanalisis_en_fondo` anota la nota de la lectura.
  - Se quitó la suma a `resultado.correcciones`, que no llegaba a ningún lado.
- `static/index.html`: `paLoQueLeyoElMotor` usa `soportes_en_el_indice` y ya no nombra
  la IA de pago.
- Guía 3.5. Registro: PN-47 (nueva), P-228 resuelta y nota en PN-44.
- Pruebas: `tests/test_api/test_reanalizar_por_detras.py` (26, antes 22) y
  `tests/test_frontend/test_reanalizar_por_detras_pantalla.py` (49, antes 46).
