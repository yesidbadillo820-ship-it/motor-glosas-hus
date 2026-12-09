### Las respuestas de Yesid al informe de decisiones pendientes (09-12)

Yesid contestó el mismo día, grupo por grupo, el informe de decisiones pendientes que se le
entregó en Word (`INFORME_DECISIONES_PENDIENTES_09122026.docx`: 196 puntos en siete
grupos). Su mensaje quedó tal cual en el registro, como **G-73**
(`docs/DECISIONES_DEL_AUDITOR.md`, sección 1.4).

**Lo que se hizo con sus respuestas:**

- **El registro.** Cada uno de los 190 puntos de la sección 7 que iban en el informe lleva
  al pie lo que se decidió, con «(G-73)»:
  - A, los 8 para hoy, con sus palabras;
  - B, «confirmo todas»: 57 confirmados. 19 de ellos todavía no estaban aplicados, y dicen
    «Falta hacerlo»;
  - C, 14 que se pasan a cada área;
  - D, 11 cerrados;
  - R, 54 que hace Claude;
  - E, 40 con la propuesta, y sus siete ajustes;
  - F, 12 que esperan.
- **Los 41 puntos que ya tenían respuesta** en otra forma (o en la malla del 18-11) llevan
  la marca «Ya respondida»: P-06 y P-31 los respondió la malla.
- **Lo nuevo que queda como regla:** la IA de pago (Anthropic) tiene un tope de **US$ 50 al
  mes** mientras la bandera del quality gate siga encendida (P-295).
- **El tablero (PROYECTO.md).** La lista «Bloqueado: espera una decisión de Yesid» pasó a
  «Decidido por Yesid el 09-12-2026», con lo que falta construir y lo que espera a otros.
- **P-264, hecho en este mismo cambio.** Antes, un correo con las direcciones de la ficha de
  Cartera salía si el gestor decía que las había revisado. Ahora no sale nada con ellas: el
  motor contesta «Cartera todavía no las ha revisado… No se manda nada como está (P-264)», y
  las dos pantallas («Marcar radicada» en la Bandeja y «Radicar respuestas por entidad»)
  muestran el botón de verdad apagado, con ese motivo. La prueba al buzón sí se puede. Hoy
  son ASMET SALUD, COMPENSAR, CAPITAL SALUD, COMFACHOCO, PONAL, SOS y SSS; SANITAS ya tenía
  sus direcciones del correo de verdad del 03-11 (PN-92). Cuando Cartera confirme las de una,
  se pasan a la plantilla del correo (`app/data/correo_de_respuesta_de_glosas.json`), como
  las de FAMISANAR.

**Lo que decidió en lo que pesa** (el resto está en G-73):

- **P-295:** la c). El gate sigue revisando y solo el caso de verdad difícil va a Claude
  (PN-44). Mientras se construye, la bandera sigue encendida, con el tope de US$ 50 al mes, y
  la medición tiene que decir en qué glosa salió cada cita frenada.
- **P-309:** volver a medir con lo desplegado hoy. Si el gate se queda, el primer arreglo es
  varios análisis a la vez.
- **P-264:** Cartera revisa las ocho direcciones antes del primer envío real, y no se manda
  nada «como está».
- **P-262:** listar las 117 de Horus con el robot (solo lee) y cruzarlas con el motor.
- **P-44:** FOMAG −15 %, como la malla (MG-13). Contratación lo confirma por escrito con el
  Acta 012, y el freno sigue hasta esa confirmación.
- **P-199:**
  - (1) él pone clave nueva hoy a las seis cuentas y desactiva las que no se usan;
  - (4) quitar el escritorio remoto y la llave de larga duración.
- **P-74:** a) y b). La HUS0000356346 se contesta como anulada (nota crédito 171248).
- **P-284:** primero el abogado de SINAC y después Jurídica del HUS, con P-285, P-288 y
  P-290 en el mismo envío. Lo clínico, a la médica auditora.

#### PENDIENTE

Todo lo que hay que construir lleva su prueba y va en PR en borrador.

- **De A:**
  - P-295: el gate sin mandar a Claude lo que no es difícil, el tope de US$ 50 y la cita por
    glosa en la medición;
  - P-262: una lectura que cruce el listado de Horus con el motor;
  - P-199 (4).
- **De B, los 19 que no estaban aplicados:** P-11, P-12, P-160, P-182, P-184, P-192, P-198,
  P-201, P-242, P-252, P-254, P-266, P-268, P-269, P-270, P-271, P-275, P-305 y P-159.
- **Los 54 de R.**
- **Los de E con obra:** entre ellos P-04, P-09, P-16, P-19, P-39, P-43, P-48, P-50, P-60,
  P-81, P-83, P-158, P-178, P-185, P-210, P-218, P-260 y P-263.
- **Lo de otras personas, que se le arma a Yesid para que lo mande:**
  - el oficio a Contratación (P-44 y P-274);
  - el envío al abogado de SINAC y a Jurídica (P-284, con P-23, P-47, P-68, P-142, P-285,
    P-288 y P-290);
  - lo de Costos (P-24, después de buscarlo en las resoluciones del HUS), Facturación
    (P-33), el área de Cartera (P-05, P-22 y P-35) y SANITAS (P-21);
  - la lista de las 690 que se le pide a Cartera (P-233);
  - la pregunta a quien sube a Salud Total (P-273);
  - el CD de la Clínica (P-230).
- **En el PC (comandos para Yesid, de solo lectura):**
  - `--tope 45000` (P-307);
  - `DIAGNOSTICO_RATIFICADAS` (P-154);
  - el conteo de los papeles con recuadros (P-210);
  - el listado de PENDIENTES de Horus (P-262);
  - volver a medir los tiempos (P-309).

#### LO QUE SIGUE

1. Lo de A, en ese orden: P-199 (4), P-295 y P-262 (la P-264 ya quedó en este cambio).
2. Los oficios para cada área.
3. Los de B que faltan, y después R y E, por lotes pequeños, cada uno con su PR en
   borrador.

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`:
  - G-73, con el mensaje de Yesid tal cual;
  - la marca «(G-73)» al pie de 190 puntos de la sección 7;
  - la marca «Ya respondida» en 41.
- `PROYECTO.md`: «Bloqueado: espera una decisión de Yesid» → «Decidido por Yesid el
  09-12-2026».
- P-264:
  - `app/services/envio_de_la_respuesta.py` (`_enviar`): con `por_confirmar` (el correo
    armado con la ficha) y sin ser prueba, `NoSeEnvia` («DIRECCIONES_POR_CONFIRMAR»),
    aunque llegue `confirmo_direcciones`;
  - `static/v2/v2-bandeja.js` y `static/v2/v2-radicacion.js`: `sinRevisar` apaga el botón
    de verdad y pone el motivo; se quitó el aviso «deLaFicha» de la ventana de
    confirmación, que ya no se alcanza;
  - pruebas: `test_el_correo_de_todas_las_entidades.py` (ni confirmadas salen; el paquete
    tampoco; la prueba sí), `test_marcar_radicada_por_su_canal.py` y
    `test_el_motor_envia_la_respuesta.py`;
  - `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: el renglón «Por correo».
