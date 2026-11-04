### La consulta de control no lleva orden médica aparte: basta el plan de manejo (MG-19) (04-11)

Viene de la glosa #5119 (COMPAÑIA MUNDIAL SOAT, SO0201). La entidad objetaba la
«orden y/o fórmula médica» de una CONSULTA DE CONTROL O DE SEGUIMIENTO POR
ESPECIALISTA EN NEUROCIRUGIA. El escrito de la IA había defendido una orden
médica aparte y contado lo que contenía («FUE SUSCRITA POR EL MÉDICO
TRATANTE… Y CONTIENE LA IDENTIFICACIÓN…»), sin haberla leído.

Se le preguntó a Yesid si una consulta de control necesita una orden médica
aparte. Contestó: **«basta con el plan de manejo de la consulta anterior»**.
Quedó como **MG-19** en `docs/DECISIONES_DEL_AUDITOR.md`.

**Lo que cambió.** Cuando la entidad objeta la orden o fórmula médica de una
consulta de control o de seguimiento, el motor ahora le da a la IA el argumento
del hospital, junto con lo que reclama la entidad:

- la consulta de control se originó en el plan de manejo de la consulta
  anterior, que hace parte de la historia clínica;
- no se dice que exista una orden médica aparte;
- lo que registra ese plan (la fecha, el especialista, cuándo volver) se
  escribe solo si la IA leyó la historia; si no, el hospital la pone a
  disposición.

No aplica a una consulta de primera vez ni a un procedimiento. Tampoco aplica
si lo que la entidad objeta no es la orden.

#### PENDIENTE

- **Probarlo en el PC con la #5119** («Re-analizar con IA»), cuando el motor se
  actualice. El escrito debe contestar con el plan de manejo de la consulta
  anterior y no con una orden aparte. Con MG-18, la historia clínica
  (`HUS555686.pdf`) ya cuenta como leída.

#### LO QUE SIGUE

- La R2 de la radicación (correo), cuando Yesid decida el buzón, la primera
  entidad y si cada envío se confirma.

#### CHANGELOG

- `app/services/lo_que_pide_la_entidad.py`:
  - nuevo `regla_de_la_consulta_de_control`, con la orden o fórmula médica en
    lo que reclama la entidad y la consulta de control o de seguimiento en el
    servicio del renglón;
  - `instruccion_para_la_ia(reclamo, texto_glosa="")` la suma; sin el texto de
    la glosa queda como antes.
- `app/services/glosa_service.py`: le pasa `texto_ia` a `instruccion_para_la_ia`.
- `tests/test_services/test_el_motor_contesta_lo_que_le_preguntan.py`: la prueba que
  comprueba que la instrucción llega a la IA ahora busca la llamada con el texto
  de la glosa (la primera verificación salió ROJO por eso).
- `tests/test_services/test_la_consulta_de_control_no_lleva_orden.py`: 8 pruebas.
  Las 7 que fallaban ahora pasan, y la de control sigue pasando.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-19.
