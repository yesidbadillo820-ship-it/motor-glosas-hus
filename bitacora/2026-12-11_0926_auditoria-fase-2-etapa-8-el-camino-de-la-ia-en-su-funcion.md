### Auditoría, Fase 2, etapa 8: el camino de la IA, en su función (10 y 11-12)

Sigue la orden de Yesid del 10-12: «trabaja dia y noche sin parar que los PR los hago yo …
completame todo a mas tarde el sabado a las 6: pm». Es la etapa 8 de partir `analizar`
sin cambiar lo que hace (Fase 2 de su auditoría). Sale de la rama de la etapa 7.

Lo que se hizo:

- **La etapa 8.** La rama `else` del `if argumento_fijo:` (4.076 renglones), con solo un nivel menos de sangría: todo lo que pasa cuando el escrito lo escribe la IA (lo que se le manda, la llamada, la revisión de lo que devuelve y sus correcciones). Se mudó tal cual a `GlosaService._el_camino_de_la_ia`, con sus comentarios
  y en el mismo orden. Comparado con el original: idéntico. `analizar` pasa de
  5.695 a 1.750 renglones.
- **Las trampas.** Entran 64 valores (16 como `_NO_EXISTE` cuando ese camino no los crea) y salen 47 (14 solo en algunos caminos: `analizar` guarda solo los que existen). Las 178 sentencias y los 1.197 comentarios, idénticos. Detalle en `docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección
  3n.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó. La etapa entró en
  `tests/el_analisis.py`, y las 47 que leen el texto del motor pasan.
- **Un arreglo de la etapa 6, que viaja en esta.** La red del soporte que el anexo sí
  exige pregunta si existe `_documento_precisado` para saber si escribió la IA. Desde la
  etapa 6 le llegaba siempre, aunque fuera vacío, así que con una glosa SO y el escrito de la
  plantilla o de la abstención la red corría, y antes no. Ahora le llega como «no existe» y
  la pregunta vuelve a dar lo de antes. Una prueba nueva no deja que vuelva a pasar. Lo vio
  Claude al partir las etapas por dentro (Fase 2b). En el PC no cambió ningún resultado (se
  comprobó con el motor completo): la plantilla no corre, y el texto fijo de la abstención
  no trae las frases que busca esa red. La etapa 6 ya está fusionada (#1503), y el arreglo
  llega con esta.
- **Los daños a propósito:** Se dañó a propósito, uno por uno, una muestra de 8 de los 64 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 4 de 8. No notó `_ficha_vig`, `_parr_tar`, `ctx_oficial`, `documentos_a_la_vista`: ninguna prueba recorre un camino donde ese valor cambie el escrito. La mudanza lo pasa igual (comprobado con el árbol de Python), pero queda dicho que ninguna prueba lo cuida.
- **La batería completa:** La batería completa, VERDE: 39.497 pruebas pasan y 112 se saltan, en 26 min 4 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,32 %, y el piso de la Fase 1.3 subió de 87,80 % a 88,00 %.

#### PENDIENTE

- Las etapas que siguen, hasta la 14, ya mudadas en ramas locales: a cada una le falta su
  batería, sus textos y su PR.

#### LO QUE SIGUE

- La etapa 9: elegir el camino.

#### CHANGELOG

- `app/services/glosa_service.py`: nuevo `_el_camino_de_la_ia` (la etapa 8). `analizar` la llama en
  el mismo punto.
- `tests/el_analisis.py`: la etapa 8 en `ETAPAS_DE_ANALIZAR`.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3n.
- `PROYECTO.md`: la Fase 2 con la etapa 8.
- `tests/test_services/test_lo_que_se_pregunta_si_existe.py`: nueva (el arreglo de la etapa 6).
