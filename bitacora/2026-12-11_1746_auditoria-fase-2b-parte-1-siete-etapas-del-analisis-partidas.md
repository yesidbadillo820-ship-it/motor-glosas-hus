### Auditoría, Fase 2b, parte 1: siete etapas del análisis, partidas por dentro (10 y 11-12)

Sigue las órdenes de Yesid del 10-12: «sigue y no te detengas, completa todo el plan» y
«completame todo a mas tarde el sabado a las 6: pm». Sale de la rama de la etapa 14. Antes de
empezar se le avisó el costo en el chat, a las 21:40 UTC (mandamiento 4).

Lo que se hizo:

- **Por qué hay una Fase 2b.** La Fase 2 dejó `analizar` en 102 renglones, que era su meta.
  Pero la sección 7 de la auditoría mide otra cosa: «función más grande: menos de 300». Como
  las etapas se mudaron enteras, diez funciones del motor seguían pasando de 300. *Lo
  entendió Claude:* las órdenes de Yesid incluyen esa señal. Si prefiere que espere, los PR
  se quedan en borrador.
- **Siete etapas, partidas en 49 tramos con nombre.** Cada tramo tiene, tal cual, los
  renglones que estaban en la etapa:
  - la entidad y los códigos: de 305 a 241 renglones;
  - las redes del final: de 1.394 a 252, en siete tramos;
  - la revisión de las citas: de 1.984 a 181. Era un solo `try`: cada tramo deja lo que
    alcanzó a crear aunque falle a la mitad, así que el `except` y el resultado ven lo mismo
    que antes. Tres pruebas con tramos de juguete lo comprueban;
  - el camino de la IA: de 4.152 a 267, en 21 tramos. Quedó como coordinador, igual que
    `analizar`;
  - elegir el camino: de 753 a 189, en cuatro tramos;
  - escribir: de 362 a 283;
  - después de escribir: de 409 a 205.
- **Dos funciones más, con tres textos fijos al módulo:** el encabezado de Groq (75
  renglones) y las dos expresiones regulares del art. 168 se armaban igual en cada llamada. Ahora
  viven en el módulo, con su mismo nombre y su mismo valor. Las funciones quedaron en 250 y 271
  renglones.
- **Uno sigue grande:** la revisión del escrito de la IA (1.006 renglones). Tiene ocho
  funciones anidadas, y tres se vuelven a llamar con el escrito reescrito: partirla pide
  revisar una por una que sigan viendo lo mismo. Va en la parte 2.
- **No cambia nada.** A cada etapa se le volvió a poner el cuerpo de sus tramos donde los
  llama, y quedó idéntica a la de antes, sentencia por sentencia, sin perder un comentario. Un
  programa revisó el paso de datos y otro comparó el coordinador con las llamadas escritas.
- **Un error del propio partidor, atajado antes de cualquier commit.** El último tramo del
  camino de la IA se había llevado el `locals()` de la cola, que dentro del tramo ve otra
  cosa. Ahora hay una revisión que no deja pasar un `locals()` suelto.
- **Dos pruebas nuevas:**
  - una mira que cada etapa llame sus tramos en orden y que cada uno reciba lo que pide;
  - otra no deja que ninguna otra función del motor pase de 300 renglones, ni que crezcan
    las que todavía pasan.
- **La batería completa:** VERDE: 39.715 pruebas pasan y 112 se saltan, en 22 min 52 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,63 %, y el piso de la Fase 1.3 subió de 88,10 % a 88,30 %

#### PENDIENTE

- Las dos funciones del motor que todavía pasan de 300 renglones: la revisión del escrito de la
  IA (1.006) y su función anidada (524). Van en la parte 2.
- Fusionar, en orden, los PR de las etapas 4 a 14 y después los de la Fase 2b (los fusiona
  Yesid).

#### LO QUE SIGUE

- La parte 2 de la Fase 2b: la revisión del escrito de la IA, y después las funciones de más
  de 300 renglones de los demás archivos de `app/`.

#### CHANGELOG

- `app/services/glosa_service.py`: 49 métodos nuevos, uno por tramo, con sus tuplas
  `_SALIDAS_DE_*` y sus tablas `_ENTRADAS_DE_*`; `_el_camino_de_la_ia` y
  `_la_revision_de_las_citas` como coordinador; el ayudante `_con_lo_que_alcance`; las otras
  cinco etapas llaman a sus tramos.
- `tests/el_analisis.py`: los 49 tramos en `ETAPAS_DE_ANALIZAR`, y reconoce el tramo que se
  pasa para que otro lo corra.
- `tests/test_services/test_analizar_es_un_coordinador.py`: reconoce la etapa que es a su vez
  coordinador.
- `tests/test_services/test_la_autocritica_no_mete_citas.py` y
  `tests/test_services/test_bateria_b5dd_hecho_sin_hc.py`: el encabezado de Groq se mira en la
  constante del módulo.
- `tests/test_services/test_la_cita_que_no_era_una_cita.py`: pasar el escrito de un tramo a su
  etapa no cuenta como tocarlo.
- `tests/test_services/test_las_etapas_partidas_en_tramos.py` y
  `tests/test_services/test_las_funciones_del_motor_no_pasan_de_300.py`: nuevas.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3u y el punto 8 de la sección 4.
- `PROYECTO.md`: la Fase 2b.
