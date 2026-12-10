### Auditoría, Fase 2, etapa 5: el final de analizar en su función, y las pruebas que leen el análisis completo (10-12)

Yesid, el 10-12: «trabaja dia y noche sin parar que los PR los hago yo y los comando y
cosas despues las ejecuto pero completame todo a mas tarde el sabado a las 6: pm». Es la
quinta etapa de partir `analizar` sin cambiar lo que hace (Fase 2 de su auditoría). Sale
de la rama de la etapa 4 (#1500).

Lo que se hizo:

- **La etapa 5.** Son los últimos 233 renglones de `analizar`, los que siguen a los
  retoques del texto final. Se mudaron tal cual a `GlosaService._armar_el_resultado`.
  Hacen esto:
  - lo que deja el escrito NO LISTO y, aparte, lo que falta completar antes de radicar;
  - el riesgo, la confianza, el piloto y el porcentaje, sin contradecir al bloqueo;
  - los avisos del valor objetado que el escrito no dice y del código SOAT de la entidad;
  - la nota de la fecha del RIPS, primero entre lo que corrigió el motor;
  - el resultado que devuelve `analizar`;
  - liberar la memoria que dejó el análisis;
  - el registro de uso en PostHog, que lleva solo métricas.

  Comparados renglón por renglón con el original: idénticos. `analizar` pasa de 8.961 a
  8.771 renglones.
- **La llamada se revisó con el árbol de Python:** entran 38 valores, cada argumento es la
  variable del mismo nombre y ningún parámetro se quedó sin el suyo. Tres que `analizar`
  leía con `locals().get` se pasan igual, con `locals().get`.
- **Un defecto de las pruebas, arreglado de raíz.** 26 archivos de pruebas leen el texto
  de `analizar` para comprobar algo del código: que una red se llame, que algo ya no esté,
  que una cosa vaya antes que otra. Las de «esto ya no está» pasaban solas cuando el
  código se mudaba a una etapa, sin mirar nada. Si un arreglo viejo se deshacía dentro de
  una etapa, nadie se enteraba. Ahora las 26 leen el análisis completo
  (`tests/el_analisis.py`): `analizar` con cada etapa puesta donde se la llama. Las tres que
  se habían acomodado a mano en las etapas 4 y 5 volvieron a como estaban antes de la Fase
  2. Se comprobó con un daño: un arreglo viejo deshecho dentro de la etapa, y la prueba lo
  notó.
- **Dos pruebas nuevas, de cosas que ninguna prueba cuidaba:**
  - el registro de uso: lo que registra (extemporánea, ratificación, soportes, modo de la
    respuesta…) y su regla, nunca texto del paciente ni del escrito;
  - el porcentaje que ve el auditor. Un daño a propósito lo destapó: con el porcentaje en
    0 al llegar a la etapa, ninguna de las 12.645 pruebas de la red falló. Ahora una prueba
    lo cuida, y ese daño se nota.
- **La etapa 5 se rearmó** sobre el último commit de la etapa 4 (el de las cifras, la
  batería y el piso). La primera versión salía de uno anterior, y en GitHub habría chocado
  con él.
- **La red de la etapa:** 459 archivos, 12.644 pruebas, pasan.
- **Los daños a propósito:** Se dañó a propósito, uno por uno, 14 de los 36 valores que `analizar` le pasa a la etapa: los 10 primeros de la lista y los 4 más arriesgados (los tres que algún camino no crea y el tipo de glosa), cambiados por lo que llegaría si se perdieran en el camino. La red notó 13. El que no notó, el porcentaje en 0, destapó un hueco: ninguna prueba cuidaba el porcentaje que ve el auditor. Se agregó la prueba (arriba), y con ella ese daño se nota. Los otros 22 no se corrieron: cada uno tarda hasta 12 minutos, y se le dio prioridad a la cadena de etapas.
- **La batería completa:** La batería completa, VERDE: 39.496 pruebas pasan y 112 se saltan, en 28 min 41 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,12 % (el piso de la Fase 1.3 sigue en 87,80 %).

#### PENDIENTE

- Las etapas 6 a 14 de la Fase 2, ya mudadas y comprobadas en ramas locales: falta, a cada
  una, su red, sus daños, su batería, sus textos y su PR.

#### LO QUE SIGUE

- La etapa 6: las redes del final, sobre el escrito ya escrito.

#### CHANGELOG

- `app/services/glosa_service.py`: nuevo `_armar_el_resultado` (la etapa 5). `analizar`
  termina con `return self._armar_el_resultado(...)`.
- `tests/el_analisis.py`: nuevo. El código del análisis completo, con cada etapa en su
  sitio, y sus funciones como árboles para la prueba de las redes.
- 26 archivos de `tests/test_services/` leen el análisis completo (`fuente_del_analisis()` o `arboles_del_analisis()`);
  `test_cadena_de_redes_finales.py`, con `arboles_del_analisis()`. Volvieron a como estaban
  antes de la Fase 2 `test_subobjeciones_en_todos_los_caminos.py`, `test_ronda20_fixes.py`
  y `test_lo_que_salio_en_la_segunda_corrida.py`.
- `tests/test_services/test_la_etapa_5_de_analizar_registra_su_uso.py`: nueva (6 pruebas).
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3k, las etapas 4 y 5 en la lista de
  arriba y el punto 7 de la sección 4.
- `PROYECTO.md`: la Fase 2 con la etapa 5.
