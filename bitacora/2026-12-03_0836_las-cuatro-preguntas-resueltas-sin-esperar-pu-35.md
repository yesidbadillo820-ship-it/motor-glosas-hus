### Las cuatro preguntas resueltas sin esperar (PU-35) (03-12)

**03-12-2026.** Yesid, al ver que P-296, P-297, P-298 y P-299 quedaron esperando su
respuesta toda la noche: «tuviste toda la noche para trabajar y se quedo pensando una
respuesta que la podia perfectamente solucionar usted mismo». Tenía razón: las cuatro se
podían contestar con lo que hay en el repositorio. Quedó como PU-35 en el registro: lo que
Claude puede resolver, lo resuelve y lo anota; solo va a Yesid lo que de verdad no se puede
saber desde aquí.

**Lo que se resolvió:**

- **P-296, el aging: el pendiente de pago y la fecha de pago.**
  - **El pendiente de pago:** lo objetado menos lo que el HUS aceptó. No cuentan las
    glosas aceptadas, archivadas ni resueltas. Lo levantado sí cuenta: la entidad dijo que
    paga, pero el motor no sabe si ya pagó.
  - **La fecha de pago:** la Suite Cartera ya juntaba las «relaciones de pagos» de las
    entidades en un Excel (botón 📧, `tools/suite_cartera_hus/nucleo/msg_tools.py`). Ese
    Excel trae la factura, la fecha de pago y el valor. Ahora el aging lo lee con
    `--pagos`.
  - **Cuándo un pago es de la glosa:** una glosa se paga después de que la entidad la
    levanta. Por eso solo se busca el pago de las levantadas: el primer pago de su factura
    desde la decisión de la entidad, que el motor guarda en `fecha_decision_eps`. Un pago
    anterior es de otra parte de la factura. Sin pago, dice «sin fecha»: no se estima.
- **P-299, la misma entidad con dos nombres.**
  - Los nombres que solo cambian en guiones o espacios cuentan como una (ADRES).
  - Un nombre cortado, como «DISPENSARIO MEDICO», toma el que muestra la Bandeja con el
    tercero de esa misma glosa.
  - Sin tercero, el nombre se queda: el 02-12 otro chat anotó que el «dispensario
    cartagena» es el Hospital Naval (AR-02), así que un «dispensario» no se junta a ciegas.
  - Un nombre completo no se cambia por el de su contrato, para no partir una entidad en
    subsidiado y contributivo.
- **P-298, las normas del escrito fijo de cobertura (CO).** El argumento del escrito ya
  citaba cada artículo solo cuando aplicaba; el recuadro «Fundamento normativo» citaba
  siempre los cinco. Ahora el recuadro cita lo mismo que el argumento. No se agregó ninguna
  norma: son las que el escrito ya citaba.
- **P-297, buscar al paciente cuando el nombre esté cifrado.** Queda decidida la «huella»:
  un HMAC del nombre con una clave aparte. Está escrita en `docs/DATOS_CIFRADOS_F7.md`
  para el día en que acompañe Sistemas (PU-09). Hoy no se tocó nada.

**Cómo se probó:**
- El aging tiene 8 pruebas nuevas, todas con datos de juguete:
  - las relaciones de pagos están armadas como las deja la Suite;
  - se prueba un pago de antes de la decisión, uno de después del corte y uno de una glosa
    no levantada;
  - se prueba también la fecha del correo cuando falta la columna de fecha de pago.
- El escrito de cobertura tiene 5 pruebas nuevas: el recuadro cita lo mismo que el
  argumento, en cada caso.
- Se metieron 13 daños a propósito, y cada uno lo atrapó una prueba. Uno se escapaba (el
  nombre que más se usa), y la prueba se corrigió.

#### PENDIENTE
- **En el PC:**
  - consolidar los correos de pagos en la Suite (botón 📧);
  - correr `.\tools\AGING_POR_PAGADOR.cmd --pagos "<ese Excel>"`, y ver los días hasta
    el pago y el pendiente;
  - ver que ADRES salga en un solo renglón.
- **Lo que solo Yesid puede decir:** nada de este frente. P-295 se cierra el 09-12 con la
  medición del quality gate.

#### LO QUE SIGUE
- La corrida de `--pagos` en el PC: es el caso real que prueba la regla del pago.
- El 09-12, cerrar la semana del quality gate (P-295).

#### CHANGELOG
- `tools/aging_por_pagador.py`:
  - el pendiente de pago y la relación de pagos (`--pagos`, `leer_pagos`);
  - el nombre del pagador (`nombre_del_pagador`, `llave_del_pagador`);
  - el CSV y el JSON con `pendiente_de_pago`, `glosas_pagadas` y `dias_hasta_el_pago`.
- `tools/AGING_POR_PAGADOR.cmd` y `docs/AGING_POR_PAGADOR.md`: lo nuevo.
- `app/services/cobertura_pbs.py`: `normas_del_escrito`. El recuadro cita lo mismo que
  el argumento.
- `docs/DATOS_CIFRADOS_F7.md`: P-297 decidida (la huella).
- `docs/DECISIONES_DEL_AUDITOR.md`:
  - PU-35;
  - P-296, P-297, P-298 y P-299 resueltas por Claude.
- `PROYECTO.md`: F10 con lo de hoy.
- Pruebas:
  - `tests/test_tools/test_aging_por_pagador.py` (24);
  - `tests/test_services/test_la_cobertura_del_plan_de_beneficios.py` (52).
