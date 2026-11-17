### Re-analizar una glosa ratificada, y las glosas que llegan calificadas (17-11)

**Lo que dijo Yesid el 17-11-2026,** al ver lo que salió del recorrido paso a paso
(nota `2026-11-17_1344_…`): «dale, arregle lo de P-221 y deje P-219 asi».

**P-219 queda como está.** La glosa que el motor contesta sola al importar llega
LISTO o NO LISTO, y «Radicar respuestas por entidad» la cuenta como «calificada
LISTO». Nada se radica solo. No hubo cambio de código: solo quedó anotado como decisión.

**P-221, lo que pasaba.** Es el paso 8 del recorrido: «si llega de nuevo se arma la
respuesta de ratificacion».
- La glosa que llega ratificada queda con la respuesta de ratificada del área: se
  mantiene la respuesta inicial y se pide la conciliación (RE9901).
- Pero si el gestor la abría en «Analizar» y oprimía la flecha, el motor la rehacía
  como «Respuesta a glosa», y ese texto se cambiaba por una defensa de respuesta
  inicial. Lo mismo pasaba con «Regenerar» en lote.
- La ficha de la bandeja invitaba a hacerlo: «Vuelva a analizarlo…».

**Por qué.** La importación de recepción le guarda a toda glosa la etapa «RESPUESTA A
GLOSA», también a las que llegan por la hoja de ratificadas. Y «Re-analizar» leía esa
etapa guardada.

**Cómo quedó.**
- «Re-analizar» y el lote rehacen como **Ratificación** la glosa que la entidad
  ratificó. Sale la respuesta de ratificada del área, **sin llamar a la IA**. Con las
  aseguradoras el motor analiza el motivo, como ya estaba decidido (25-08-2026).
- En «Analizar», la pastilla dice **«Etapa: Ratificación»** antes de oprimir la flecha.
- No se cambió nada guardado: solo con qué etapa se le pide el escrito al motor. Por
  eso vale también para las ratificadas que ya estaban en el motor.
- «Auditoría previa», el diagnóstico interno del panel «Reanalizar», sigue igual que
  antes: lo escribe la IA y no es una respuesta.

**Cuándo sabe el motor que es una ratificada.** Con cualquiera de estos tres datos,
que ya guardaba:
1. el estado de la glosa es RATIFICADA;
2. la entidad dejó ese veredicto;
3. la glosa entró por la hoja de ratificadas.

El tercero es el que importa cuando el gestor la marca respondida: el estado pasa a
RESPONDIDA y sigue siendo la respuesta a una ratificación. Yesid aprobó «la glosa cuyo
estado es RATIFICADA»; los otros dos datos los propuso Claude para tapar ese caso, y
así quedó anotado en el registro (PN-41).

**Cómo se comprobó.**
- **Por la ruta de verdad del motor:** glosa defendida → llega ratificada →
  «Re-analizar» → respuesta de ratificada, RE9901, cero llamadas a la IA. Después,
  marcada respondida y re-analizada otra vez: lo mismo.
- **En el navegador,** con el motor de prueba de la cadena: la pastilla «Etapa:
  Ratificación», la pregunta del valor aceptado, la confirmación y el escrito final.
- **30 pruebas nuevas:** 19 de la regla, 7 de las rutas («Re-analizar», la marcada
  respondida, lo que la glosa le dice a la pantalla, la que no está ratificada, el
  lote, la aseguradora y el diagnóstico) y 4 de la pantalla. Corridas contra el motor
  de antes, fallan 10.
- **Sin comprobar con lo real:** falta verlo en el PC con una ratificada de verdad.

**La revisión en contra,** buscando dónde se rompe antes de subir.
- Aceptar, aceptar una parte o cambiar el valor de una ratificada: el motor lo sigue
  negando, como antes («ya tiene la decisión de la EPS: lo aceptado no se cambia»).
- La ratificada de una aseguradora: la flecha llama a la IA y sale como ratificada.
- «Auditoría previa»: con el primer arreglo salía el texto de ratificada bajo el
  título «Diagnóstico neutral», y el gestor se quedaba sin diagnóstico. Se dejó como
  estaba antes de hoy. Lo propuso Claude, y así quedó anotado en PN-41.
- Las otras puertas por donde el motor rehace un escrito (el contestado automático de
  la importación, «Rehacer la IA» y «Retomar la IA» de un lote): ninguna toma una
  ratificada. Leído en el código, sin cambios.
- La batería completa frenó una vez: la prueba que cuenta los datos de la glosa que
  abre la pantalla esperaba 36 y ahora son 37. Se puso al día, con la llave nueva.

**Visto de paso, sin tocar** (anotado en P-93).
- Una glosa que entra por primera vez por la hoja de ratificadas queda diciendo «se
  mantiene la respuesta dada en trámite de la glosa inicial», y el motor no tiene esa
  respuesta. El aviso «NO HAY RESPUESTA INICIAL REGISTRADA» no sale ahí, ni antes ni
  después de este arreglo (comprobado por la ruta de «Re-analizar»).
- Esa misma glosa queda sin código de respuesta guardado hasta que se re-analiza; ahí
  queda RE9901.

**Lo que se comprobó de paso sobre P-93** (sigue pendiente). Si la fecha de radicación
de la factura se conservara en una ratificada, el texto fijo en lote le pondría
«extemporánea» a la que ya está marcada respondida (36 días hábiles en la prueba). Con
la fecha borrada, como queda hoy, no la toca. Quedó anotado en P-93.

#### PENDIENTE

- **En el PC (Yesid):** abrir una glosa ratificada de verdad en «Analizar», ver que la
  pastilla diga «Etapa: Ratificación» y que la flecha deje la respuesta de ratificada.
- **Que Yesid decida:** P-220 (¿la ratificada sin respuesta radicada sale en
  «Abiertas»?) y P-93 (qué se conserva de la primera respuesta al ratificarse).
- El resto del recorrido en el PC: pasos 3 a 11, con el guion del chat.
- El Word de la guía no se regeneró.

#### LO QUE SIGUE

- Lo que mande Yesid del PC, paso por paso.
- La fase 3 de «Radicación y plazos».

#### CHANGELOG

- `app/services/glosa_ratificada.py` (nuevo): `es_ratificada` y `etapa_para_rehacer`.
- `app/api/routers/glosas.py`: «Re-analizar» y el lote usan esa regla; la glosa que
  abre la pantalla trae `etapa_al_reanalizar`. «Auditoría previa» va con la etapa
  guardada (`solo_diagnostico`).
- `app/models/schemas.py`: `etapa_al_reanalizar` en `GlosaExpedienteOut`.
- `static/index.html`: `paEsRatificacion` y la pastilla de la etapa.
- Guía (3.5 y la fila de la versión) y registro (PN-41; P-219, P-221 y P-93).
- Pruebas nuevas: `tests/test_services/test_glosa_ratificada.py` (19), 7 en
  `tests/test_api/test_revision_f_reimportar_recepcion.py` y 4 en
  `tests/test_frontend/test_lo_que_salio_al_recorrer_la_cadena.py`.
- Dos pruebas viejas de la pantalla se pusieron al día, porque la etapa que se ve
  ahora la dice el motor: `tests/test_frontend/test_analizar_como_claude.py` y el
  arnés de `tests/test_frontend/test_revision_c_pantalla.py`.
- `tests/test_api/test_contratos_de_respuesta.py`: el contrato de la glosa tiene 37
  datos, y `etapa_al_reanalizar` entra en los que lee la pantalla.
